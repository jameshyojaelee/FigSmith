#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 03:
Next-Gen Genome Engineering & Epigenome Editing (1,000 net-new CC0-1.0 Editorial Flat-Scientific icons).

Generates 1,000 scientifically accurate, structurally distinct vector icons across
40 genuinely distinct geometric archetype renderers (prefix `fs_ed_ge3_`) and writes:
  corpus/editorial_scientific/expansion_v3/shard_v3_03.jsonl.zst

Strict quality gates enforced before writing:
  - Exact 1,000 icons, prefix `fs_ed_ge3_`, zero ID collisions
  - 0 `svg_kit.lint_svg_str` errors (zero <text>, gradients, filters, black strokes)
  - Strictly 8..50 SVG primitives per icon
  - Painted bounding box strictly inside [14, 14, 114, 114] (including stroke-width/2)
  - 1,000/1,000 unique comment-stripped SVG hashes
  - 1,000/1,000 unique colorless geometry hashes (no color-only duplicates)
  - 0 trademark leaks (`ingest_common.check_trademark`) and 100% valid visual categories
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

DOMAIN_TITLE = "Next-Gen Genome Engineering & Epigenome Editing"
PREFIX = "fs_ed_ge3_"
TARGET_COUNT = 1000
OUT_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3"
OUT_PATH = OUT_DIR / "shard_v3_03.jsonl.zst"

PALETTE_NAMES: Tuple[str, ...] = (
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
    "muted_ochre": "slate_blue",
    "dusty_plum": "terracotta",
    "lab_graphite": "sage_teal",
}


# ===========================================================================
# Reusable vector geometry helpers (strictly bounded inside [15.5, 112.5])
# ===========================================================================

def clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def poly_d(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if not pts:
        return ""
    head = f"M {fmt(clamp(pts[0][0]))} {fmt(clamp(pts[0][1]))}"
    body = " ".join(f"L {fmt(clamp(x))} {fmt(clamp(y))}" for x, y in pts[1:])
    return f"{head} {body}{' Z' if closed else ''}".strip()


def smooth_blob_d(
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


def bilobed_cas_shell(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    p: Dict[str, str],
    *,
    cleft_depth: float = 0.28,
    tilt: float = 0.0,
    sw: float = 1.4,
) -> List[str]:
    """Editorial flat bilobed nuclease shell (REC lobe top + NUC lobe bottom with DNA cleft)."""
    pts: List[Tuple[float, float]] = []
    n = 16
    rot = math.radians(tilt)
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n):
        th = 2.0 * math.pi * i / n
        # Pinch inward along the horizontal equator (th ~ 0 and pi) to form bilobed channel
        pinch = 1.0 - cleft_depth * (math.cos(th) ** 4)
        asym = 1.0 + 0.08 * math.sin(th)
        lx = rx * pinch * math.cos(th)
        ly = ry * asym * math.sin(th)
        pts.append((clamp(cx + lx * cr - ly * sr), clamp(cy + lx * sr + ly * cr)))
    mids = [
        (0.5 * (pts[i][0] + pts[(i + 1) % n][0]), 0.5 * (pts[i][1] + pts[(i + 1) % n][1]))
        for i in range(n)
    ]
    cmds = [f"M {fmt(mids[-1][0])} {fmt(mids[-1][1])}"]
    for i in range(n):
        cmds.append(f"Q {fmt(pts[i][0])} {fmt(pts[i][1])} {fmt(mids[i][0])} {fmt(mids[i][1])}")
    cmds.append("Z")
    outer = path(" ".join(cmds), fill=p["tint"], stroke=p["stroke"], sw=sw, role="contour")
    # Subtle lobe division crease
    crease = path(
        f"M {fmt(clamp(cx - rx * 0.55))} {fmt(clamp(cy - ry * 0.12))} "
        f"Q {fmt(clamp(cx))} {fmt(clamp(cy + ry * 0.18))} {fmt(clamp(cx + rx * 0.55))} {fmt(clamp(cy - ry * 0.12))}",
        fill="none",
        stroke=p["base"],
        sw=1.0,
        role="detail",
        dash="3 2",
    )
    return [outer, crease]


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
                clamp(x2 - nx * head * 0.85),
                clamp(y2 - ny * head * 0.85),
                clamp(x2 + nx * head * 0.85),
                clamp(y2 + ny * head * 0.85),
                stroke=stroke,
                sw=sw + 0.15,
                role="contour",
            )
        )
    else:
        bx, by = x2 - ux * head, y2 - uy * head
        p1 = (clamp(bx + nx * head * 0.55), clamp(by + ny * head * 0.55))
        p2 = (clamp(bx - nx * head * 0.55), clamp(by - ny * head * 0.55))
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


def cut_triangle(cx: float, cy: float, pointing: str, size: float, fill: str, stroke: str) -> str:
    """Crisp enzymatic cleavage caret (nick or DSB cut marker)."""
    if pointing == "down":
        pts = [(cx - size, cy - size * 1.1), (cx + size, cy - size * 1.1), (cx, cy)]
    elif pointing == "up":
        pts = [(cx - size, cy + size * 1.1), (cx + size, cy + size * 1.1), (cx, cy)]
    elif pointing == "right":
        pts = [(cx - size * 1.1, cy - size), (cx - size * 1.1, cy + size), (cx, cy)]
    else:
        pts = [(cx + size * 1.1, cy - size), (cx + size * 1.1, cy + size), (cx, cy)]
    pts = [(clamp(x), clamp(y)) for x, y in pts]
    return polygon(pts, fill=fill, stroke=stroke, sw=1.0, role="detail")


def base_pair_rungs_path(
    x0: float,
    x1: float,
    y_top: float,
    y_bot: float,
    n: int,
    stroke: str,
    *,
    sw: float = 0.95,
    skip_idx: Sequence[int] = (),
) -> str:
    cmds: List[str] = []
    skip_set = set(skip_idx)
    for i in range(n):
        if i in skip_set:
            continue
        u = (i + 0.5) / max(1, n)
        x = clamp(x0 + u * (x1 - x0))
        cmds.append(f"M {fmt(x)} {fmt(clamp(y_top))} L {fmt(x)} {fmt(clamp(y_bot))}")
    return path(" ".join(cmds), fill="none", stroke=stroke, sw=sw, role="detail")


def dot_batch(pts: Sequence[Tuple[float, float]], r: float, fill: str, stroke: str, sw: float = 0.9) -> str:
    rs, r2s = fmt(r), fmt(2.0 * r)
    cmds = [
        f"M {fmt(clamp(x) - r)} {fmt(clamp(y))} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        for x, y in pts
    ]
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role="detail")


def wavy_rna(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float,
    cycles: float,
    stroke: str,
    *,
    phase: float = 0.0,
    sw: float = 1.3,
    role: str = "contour",
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return ""
    tx, ty = dx / L, dy / L
    nx, ny = -ty, tx
    n = max(12, int(cycles * 12))
    pts: List[Tuple[float, float]] = []
    for i in range(n + 1):
        u = i / n
        off = amp * math.sin(2.0 * math.pi * cycles * u + phase)
        pts.append((clamp(x1 + u * dx + off * nx), clamp(y1 + u * dy + off * ny)))
    return path(poly_d(pts), fill="none", stroke=stroke, sw=sw, role=role)


def stem_loop_path(
    x_base: float,
    y_base: float,
    height: float,
    stem_half_w: float,
    loop_r: float,
    *,
    up: bool = True,
) -> str:
    """Single clean RNA stem-loop hairpin path."""
    sgn = -1.0 if up else 1.0
    y_neck = clamp(y_base + sgn * height)
    y_tip = clamp(y_neck + sgn * loop_r * 1.8)
    xl = clamp(x_base - stem_half_w)
    xr = clamp(x_base + stem_half_w)
    xl2 = clamp(x_base - loop_r)
    xr2 = clamp(x_base + loop_r)
    return (
        f"M {fmt(xl)} {fmt(clamp(y_base))} L {fmt(xl)} {fmt(y_neck)} "
        f"C {fmt(xl2)} {fmt(y_neck)} {fmt(xl2)} {fmt(y_tip)} {fmt(clamp(x_base))} {fmt(y_tip)} "
        f"C {fmt(xr2)} {fmt(y_tip)} {fmt(xr2)} {fmt(y_neck)} {fmt(xr)} {fmt(y_neck)} "
        f"L {fmt(xr)} {fmt(clamp(y_base))}"
    )


def icosahedron_capsid(
    cx: float,
    cy: float,
    r: float,
    p: Dict[str, str],
    *,
    rot_deg: float = -90.0,
    inner_ratio: float = 0.52,
    sw: float = 1.35,
) -> List[str]:
    """Crisp editorial icosahedral AAV/viral capsid (3 primitives: outer hex, inner triangle, facet spokes)."""
    outer = regular_polygon_pts(cx, cy, r, 6, rot_deg=rot_deg)
    outer = [(clamp(x), clamp(y)) for x, y in outer]
    inner = regular_polygon_pts(cx, cy, r * inner_ratio, 3, rot_deg=rot_deg)
    inner = [(clamp(x), clamp(y)) for x, y in inner]
    spoke_cmds: List[str] = []
    for k in range(3):
        ix, iy = inner[k]
        o_a = outer[(2 * k - 1) % 6]
        o_b = outer[(2 * k) % 6]
        o_c = outer[(2 * k + 1) % 6]
        spoke_cmds.append(f"M {fmt(ix)} {fmt(iy)} L {fmt(o_a[0])} {fmt(o_a[1])}")
        spoke_cmds.append(f"M {fmt(ix)} {fmt(iy)} L {fmt(o_b[0])} {fmt(o_b[1])}")
        spoke_cmds.append(f"M {fmt(ix)} {fmt(iy)} L {fmt(o_c[0])} {fmt(o_c[1])}")
    return [
        polygon(outer, fill=p["tint"], stroke=p["stroke"], sw=sw, role="contour"),
        path(" ".join(spoke_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail"),
        polygon(inner, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"),
    ]


def nucleosome_cylinder(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    p: Dict[str, str],
    dna_p: Dict[str, str],
) -> List[str]:
    """Histone octamer core with two DNA gyre wraps (3 primitives)."""
    core = ellipse(clamp(cx), clamp(cy), rx, ry, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour")
    wrap1 = path(
        f"M {fmt(clamp(cx - rx * 1.05))} {fmt(clamp(cy - ry * 0.25))} "
        f"Q {fmt(clamp(cx))} {fmt(clamp(cy + ry * 0.55))} {fmt(clamp(cx + rx * 1.05))} {fmt(clamp(cy - ry * 0.25))}",
        fill="none",
        stroke=dna_p["stroke"],
        sw=1.3,
        role="contour",
    )
    wrap2 = path(
        f"M {fmt(clamp(cx - rx * 1.02))} {fmt(clamp(cy + ry * 0.28))} "
        f"Q {fmt(clamp(cx))} {fmt(clamp(cy + ry * 0.92))} {fmt(clamp(cx + rx * 1.02))} {fmt(clamp(cy + ry * 0.28))}",
        fill="none",
        stroke=dna_p["shade"],
        sw=1.2,
        role="detail",
    )
    return [core, wrap1, wrap2]


def methyl_lollipop(
    x: float,
    y_base: float,
    stem_h: float,
    r: float,
    fill: str,
    stroke: str,
    *,
    up: bool = True,
) -> List[str]:
    sgn = -1.0 if up else 1.0
    yc = clamp(y_base + sgn * stem_h)
    return [
        line(clamp(x), clamp(y_base), clamp(x), yc, stroke=stroke, sw=1.0, role="detail"),
        circle(clamp(x), yc, r, fill=fill, stroke=stroke, sw=1.0, role="detail"),
    ]


def lox_triangle(
    cx: float,
    cy: float,
    w: float,
    h: float,
    pointing: str,
    fill: str,
    stroke: str,
) -> str:
    if pointing == "right":
        pts = [(cx - w * 0.5, cy - h * 0.5), (cx + w * 0.5, cy), (cx - w * 0.5, cy + h * 0.5)]
    else:
        pts = [(cx + w * 0.5, cy - h * 0.5), (cx - w * 0.5, cy), (cx + w * 0.5, cy + h * 0.5)]
    pts = [(clamp(x), clamp(y)) for x, y in pts]
    return polygon(pts, fill=fill, stroke=stroke, sw=1.15, role="contour")


def dashed_circle(
    cx: float, cy: float, r: float, *, fill: str = "none", stroke: str, sw: float = 1.1, dash: str = "3 2"
) -> str:
    cx, cy = clamp(cx), clamp(cy)
    r = min(r, cx - 15.5, 112.5 - cx, cy - 15.5, 112.5 - cy)
    d = (
        f"M {fmt(cx - r)} {fmt(cy)} A {fmt(r)} {fmt(r)} 0 1 0 {fmt(cx + r)} {fmt(cy)} "
        f"A {fmt(r)} {fmt(r)} 0 1 0 {fmt(cx - r)} {fmt(cy)}"
    )
    return path(d, fill=fill, stroke=stroke, sw=sw, role="detail", dash=dash)


# ===========================================================================
# Strict SVG geometry bounds, primitive count & dual-hash verification helpers
# ===========================================================================

_PATH_TOK_RE = re.compile(r"[MmLlHhVvQqTtCcSsAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_ROT_RE = re.compile(r"rotate\(\s*([-+]?\d*\.?\d+)(?:\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+))?\s*\)")
_COLOR_ATTR_RE = re.compile(r'\s+(?:fill|stroke)="[^"]*"')
_HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}")


def _rotate_pt(x: float, y: float, deg: float, ox: float = 0.0, oy: float = 0.0) -> Tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = x - ox, y - oy
    return (ox + dx * c - dy * s, oy + dx * s + dy * c)


def _path_bbox(d: str) -> Tuple[float, float, float, float]:
    tokens = _PATH_TOK_RE.findall(d)
    xs: List[float] = []
    ys: List[float] = []
    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    cmd = ""
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in ("Z", "z"):
                cx, cy = sx, sy
            continue
        if cmd == "M":
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            sx, sy = cx, cy
            xs.append(cx); ys.append(cy)
            cmd = "L"
            i += 2
        elif cmd == "m":
            cx += float(tokens[i]); cy += float(tokens[i + 1])
            sx, sy = cx, cy
            xs.append(cx); ys.append(cy)
            cmd = "l"
            i += 2
        elif cmd == "L":
            cx, cy = float(tokens[i]), float(tokens[i + 1])
            xs.append(cx); ys.append(cy)
            i += 2
        elif cmd == "l":
            cx += float(tokens[i]); cy += float(tokens[i + 1])
            xs.append(cx); ys.append(cy)
            i += 2
        elif cmd == "H":
            cx = float(tokens[i]); xs.append(cx); ys.append(cy); i += 1
        elif cmd == "h":
            cx += float(tokens[i]); xs.append(cx); ys.append(cy); i += 1
        elif cmd == "V":
            cy = float(tokens[i]); xs.append(cx); ys.append(cy); i += 1
        elif cmd == "v":
            cy += float(tokens[i]); xs.append(cx); ys.append(cy); i += 1
        elif cmd == "Q":
            x1, y1, x2, y2 = map(float, tokens[i : i + 4])
            xs.extend([x1, x2]); ys.extend([y1, y2])
            cx, cy = x2, y2
            i += 4
        elif cmd == "q":
            x1, y1, x2, y2 = map(float, tokens[i : i + 4])
            xs.extend([cx + x1, cx + x2]); ys.extend([cy + y1, cy + y2])
            cx += x2; cy += y2
            i += 4
        elif cmd == "T":
            x2, y2 = float(tokens[i]), float(tokens[i + 1])
            xs.append(x2); ys.append(y2)
            cx, cy = x2, y2
            i += 2
        elif cmd == "t":
            cx += float(tokens[i]); cy += float(tokens[i + 1])
            xs.append(cx); ys.append(cy)
            i += 2
        elif cmd == "C":
            x1, y1, x2, y2, x3, y3 = map(float, tokens[i : i + 6])
            xs.extend([x1, x2, x3]); ys.extend([y1, y2, y3])
            cx, cy = x3, y3
            i += 6
        elif cmd == "c":
            x1, y1, x2, y2, x3, y3 = map(float, tokens[i : i + 6])
            xs.extend([cx + x1, cx + x2, cx + x3]); ys.extend([cy + y1, cy + y2, cy + y3])
            cx += x3; cy += y3
            i += 6
        elif cmd == "S":
            x2, y2, x3, y3 = map(float, tokens[i : i + 4])
            xs.extend([x2, x3]); ys.extend([y2, y3])
            cx, cy = x3, y3
            i += 4
        elif cmd == "s":
            x2, y2, x3, y3 = map(float, tokens[i : i + 4])
            xs.extend([cx + x2, cx + x3]); ys.extend([cy + y2, cy + y3])
            cx += x3; cy += y3
            i += 4
        elif cmd == "A":
            rx, ry = abs(float(tokens[i])), abs(float(tokens[i + 1]))
            x, y = float(tokens[i + 5]), float(tokens[i + 6])
            mx, my = 0.5 * (cx + x), 0.5 * (cy + y)
            xs.extend([cx, x, mx - rx, mx + rx])
            ys.extend([cy, y, my - ry, my + ry])
            cx, cy = x, y
            i += 7
        elif cmd == "a":
            rx, ry = abs(float(tokens[i])), abs(float(tokens[i + 1]))
            dx, dy = float(tokens[i + 5]), float(tokens[i + 6])
            nx, ny = cx + dx, cy + dy
            mx, my = 0.5 * (cx + nx), 0.5 * (cy + ny)
            xs.extend([cx, nx, mx - rx, mx + rx])
            ys.extend([cy, ny, my - ry, my + ry])
            cx, cy = nx, ny
            i += 7
        else:
            i += 1
    if not xs:
        return (64.0, 64.0, 64.0, 64.0)
    return (min(xs), min(ys), max(xs), max(ys))


def inspect_svg_geometry(svg_text: str) -> Tuple[int, Tuple[float, float, float, float]]:
    root = ET.fromstring(svg_text)
    min_x, min_y, max_x, max_y = 128.0, 128.0, 0.0, 0.0
    prims = 0
    for el in root.iter():
        tag = kit.local_name(el.tag)
        if tag not in kit.PRIMITIVE_TAGS:
            continue
        prims += 1
        sw = float(el.attrib.get("stroke-width", "0") or 0.0) * 0.5
        tf = el.attrib.get("transform", "")
        rot_m = _ROT_RE.search(tf) if tf else None
        if tag == "circle":
            cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
            bx0, by0, bx1, by1 = cx - r - sw, cy - r - sw, cx + r + sw, cy + r + sw
        elif tag == "ellipse":
            cx, cy, rx, ry = (
                float(el.attrib["cx"]),
                float(el.attrib["cy"]),
                float(el.attrib["rx"]),
                float(el.attrib["ry"]),
            )
            if rot_m:
                ang = math.radians(float(rot_m.group(1)))
                ox = float(rot_m.group(2)) if rot_m.group(2) is not None else 0.0
                oy = float(rot_m.group(3)) if rot_m.group(3) is not None else 0.0
                rcx, rcy = _rotate_pt(cx, cy, float(rot_m.group(1)), ox, oy)
                ex = math.hypot(rx * math.cos(ang), ry * math.sin(ang))
                ey = math.hypot(rx * math.sin(ang), ry * math.cos(ang))
                bx0, by0, bx1, by1 = rcx - ex - sw, rcy - ey - sw, rcx + ex + sw, rcy + ey + sw
            else:
                bx0, by0, bx1, by1 = cx - rx - sw, cy - ry - sw, cx + rx + sw, cy + ry + sw
        elif tag == "rect":
            x, y, w, h = (
                float(el.attrib["x"]),
                float(el.attrib["y"]),
                float(el.attrib["width"]),
                float(el.attrib["height"]),
            )
            corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
            if rot_m:
                deg = float(rot_m.group(1))
                ox = float(rot_m.group(2)) if rot_m.group(2) is not None else 0.0
                oy = float(rot_m.group(3)) if rot_m.group(3) is not None else 0.0
                corners = [_rotate_pt(px, py, deg, ox, oy) for px, py in corners]
            xs = [c[0] for c in corners]
            ys = [c[1] for c in corners]
            bx0, by0, bx1, by1 = min(xs) - sw, min(ys) - sw, max(xs) + sw, max(ys) + sw
        elif tag == "line":
            x1, y1, x2, y2 = (
                float(el.attrib["x1"]),
                float(el.attrib["y1"]),
                float(el.attrib["x2"]),
                float(el.attrib["y2"]),
            )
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
    no_comment = kit.COMMENT_RE.sub("", svg_text).strip()
    h_geom = hashlib.sha256(no_comment.encode("utf-8")).hexdigest()
    colorless = _COLOR_ATTR_RE.sub("", no_comment)
    colorless = _HEX_RE.sub("", colorless).strip()
    h_colorless = hashlib.sha256(colorless.encode("utf-8")).hexdigest()
    return h_geom, h_colorless


# ===========================================================================
# 40 GENUINELY DISTINCT GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================
# Each renderer signature: (p, sec, ter, idx, cfg) -> List[str]
#   p   = primary palette
#   sec = secondary accent palette
#   ter = tertiary palette
#   idx = 0..24 index within the archetype (drives genuine geometric variation)
#   cfg = biological mode / structural flags

# --- 01. Prime Editing Core: nCas9(H840A)-RT + pegRNA PBS/RTT --------------
def arch_01_prime_editor_core(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "pe2")  # pe2, pe3, pe4_mlh1dn, pe6_compact, pe7_la
    y_dna = 54.0 + ((idx % 5) - 2) * 1.3
    rt_rx = 11.0 + (idx % 4) * 1.1
    rt_ry = 8.2 + ((idx // 4) % 3) * 0.8
    bubble_w = 22.0 + (idx % 3) * 2.2
    bx0, bx1 = 64.0 - bubble_w, 64.0 + bubble_w
    phase = (idx * 29) % 360

    # Bilobed nCas9(H840A) shell cradling the R-loop
    els.extend(bilobed_cas_shell(63.0, y_dna - 4.0, 27.5 + (idx % 3) * 0.9, 21.0 + (idx % 2) * 1.1, p, cleft_depth=0.22, tilt=(idx % 5 - 2) * 1.8))

    # Flanking B-DNA helices
    els.extend(bdna_helix(18.0, y_dna, bx0, y_dna, 4.4, 1.35 + (idx % 3) * 0.15, p, phase0_deg=phase, n_rungs=5, sw=1.35))
    els.extend(bdna_helix(bx1, y_dna, 110.0, y_dna, 4.4, 1.35 + (idx % 3) * 0.15, p, phase0_deg=phase + 40, n_rungs=5, sw=1.35))

    # Unwound R-loop target strand (top) and nicked non-target strand (bottom)
    els.append(path(
        f"M {fmt(bx0)} {fmt(y_dna - 3.8)} Q 64 {fmt(y_dna - 13.5)} {fmt(bx1)} {fmt(y_dna - 3.8)}",
        fill="none", stroke=p["stroke"], sw=1.35, role="contour",
    ))
    nick_x = 67.0 + (idx % 5 - 2) * 1.5
    els.append(path(
        f"M {fmt(bx0)} {fmt(y_dna + 3.8)} Q {fmt(bx0 + 10)} {fmt(y_dna + 11.5)} {fmt(nick_x - 2.0)} {fmt(y_dna + 11.0)}",
        fill="none", stroke=p["shade"], sw=1.3, role="contour",
    ))
    els.append(path(
        f"M {fmt(nick_x + 2.5)} {fmt(y_dna + 11.0)} Q {fmt(bx1 - 8)} {fmt(y_dna + 11.5)} {fmt(bx1)} {fmt(y_dna + 3.8)}",
        fill="none", stroke=p["shade"], sw=1.3, role="contour",
    ))
    # H840A nick triangle
    els.append(cut_triangle(nick_x, y_dna + 10.6, "up", 3.3, sec["base"], sec["stroke"]))

    # pegRNA: spacer paired to top strand + scaffold stem-loop + 3' RTT/PBS tail annealing at nick
    els.append(path(
        f"M {fmt(bx0 + 4)} {fmt(y_dna - 7.8)} Q 62 {fmt(y_dna - 11.5)} {fmt(bx1 - 6)} {fmt(y_dna - 7.8)} "
        f"L {fmt(bx1 - 4)} {fmt(y_dna - 19.5)} C {fmt(bx1 - 4)} {fmt(y_dna - 26.5)} {fmt(bx1 + 6)} {fmt(y_dna - 26.5)} "
        f"{fmt(bx1 + 6)} {fmt(y_dna - 19.5)} L {fmt(bx1 + 6)} {fmt(y_dna + 16.0)} "
        f"Q {fmt(nick_x + 4)} {fmt(y_dna + 18.5)} {fmt(nick_x - 8)} {fmt(y_dna + 14.2)}",
        fill="none", stroke=sec["stroke"], sw=1.4, role="contour",
    ))
    # PBS + RTT base-pair ticks between nicked strand and pegRNA 3' extension
    els.append(base_pair_rungs_path(nick_x - 7.5, nick_x + 1.5, y_dna + 11.2, y_dna + 14.8, 4 + (idx % 3), sec["base"], sw=0.95))

    # Tethered RT domain (M-MLV / engineered compact RT)
    rt_cx = 76.0 + (idx % 3) * 1.6
    rt_cy = clamp(y_dna + 34.0, 78.0, 96.0)
    els.append(path(
        f"M {fmt(68.0)} {fmt(y_dna + 16.0)} Q {fmt(73.0)} {fmt(y_dna + 23.0)} {fmt(rt_cx - 4.0)} {fmt(rt_cy - rt_ry + 1.0)}",
        fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="2.5 2",
    ))
    els.append(ellipse(rt_cx, rt_cy, rt_rx, rt_ry, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(circle(rt_cx - 2.5, rt_cy, 3.0 + (idx % 3) * 0.4, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))

    # Mode-specific architectural modules
    if mode == "pe3":
        # Secondary nicking sgRNA complex upstream/downstream
        els.append(cut_triangle(34.0 + (idx % 4) * 2.5, y_dna - 5.2, "down", 3.2, ter["base"], ter["stroke"]))
        els.append(ellipse(32.0 + (idx % 3) * 2.0, y_dna - 19.0, 9.5, 6.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
    elif mode == "pe4_mlh1dn":
        # Dominant-negative MLH1dn subunit blocking MMR
        els.append(rect(22.0, clamp(rt_cy - 7.0, 76.0, 92.0), 21.0, 13.0, rx=4.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(43.5, rt_cy - 0.5, 56.0, rt_cy - 0.5, ter["stroke"], sw=1.1, head=3.2, inhib=True))
    elif mode == "pe7_la":
        # La RNA-binding exonuclease-protection domain tethered to C-terminus of RT
        els.append(polygon(regular_polygon_pts(clamp(rt_cx - rt_rx - 10.5), rt_cy + 1.5, 6.8 + (idx % 3) * 0.5, 6), fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
    elif mode == "pe6_compact":
        # Compact phage-evolved RT active pocket highlight
        els.append(rect(rt_cx - 5.5, rt_cy - 3.5, 11.0, 7.0, rx=3.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.05, role="detail"))
    else:
        # Newly synthesized 3' edited DNA nucleotides highlight dots
        pts = [(nick_x - 6.0 + k * 3.0, y_dna + 14.5) for k in range(3 + (idx % 3))]
        els.append(dot_batch(pts, 1.35, ter["base"], ter["stroke"]))
    return els


# --- 02. Prime Editing 3'-Flap vs 5'-Flap Equilibration & Resolution -------
def arch_02_prime_flap_resolution(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "equil")  # equil, fen1_clip, heteroduplex, ins_loop, del_loop
    y_top = 42.0 + (idx % 4) * 1.5
    y_bot = 86.0 - (idx % 3) * 1.5
    fx0 = 42.0 + (idx % 3) * 1.5
    fx1 = 86.0 - (idx % 3) * 1.5

    # Upper panel: competing 3'-edited flap and 5'-unedited flap on B-DNA
    els.extend(bdna_helix(18.0, y_top, fx0, y_top, 4.0, 1.2 + (idx % 3) * 0.2, p, phase0_deg=idx * 25, n_rungs=4, sw=1.3))
    els.extend(bdna_helix(fx1, y_top, 110.0, y_top, 4.0, 1.2 + (idx % 3) * 0.2, p, phase0_deg=idx * 25 + 60, n_rungs=4, sw=1.3))
    els.append(line(fx0, y_top - 4.0, fx1, y_top - 4.0, stroke=p["stroke"], sw=1.35, role="contour"))

    mid_x = 64.0 + ((idx % 5) - 2) * 1.8
    flap_h = 14.0 + (idx % 4) * 1.4
    # Edited 3' flap (accent color) rising / annealing
    els.append(path(
        f"M {fmt(fx0)} {fmt(y_top + 4.0)} L {fmt(mid_x - 3.0)} {fmt(y_top + 4.0)} "
        f"Q {fmt(mid_x + 4.0)} {fmt(y_top + 4.0 + flap_h)} {fmt(mid_x + 11.0)} {fmt(y_top + 4.0 + flap_h * 0.7)}",
        fill="none", stroke=sec["stroke"], sw=1.55, role="contour",
    ))
    # Unedited 5' flap (muted) peeling away
    els.append(path(
        f"M {fmt(fx1)} {fmt(y_top + 4.0)} L {fmt(mid_x + 3.0)} {fmt(y_top + 4.0)} "
        f"Q {fmt(mid_x - 4.0)} {fmt(y_top + 4.0 + flap_h * 0.9)} {fmt(mid_x - 11.0)} {fmt(y_top + 4.0 + flap_h * 0.65)}",
        fill="none", stroke=p["base"], sw=1.35, role="contour", dash="3 1.5",
    ))
    # Edit beads along 3' flap
    n_edits = 3 + (idx % 3)
    e_pts = [(mid_x - 2.0 + k * 3.4, y_top + 6.5 + k * 1.8) for k in range(n_edits)]
    els.append(dot_batch(e_pts, 1.5, sec["base"], sec["stroke"]))

    if mode == "fen1_clip":
        # FEN1 flap endonuclease wedge clipping the 5' unedited flap
        els.append(polygon(
            [(mid_x - 14.0, y_top + 11.0), (mid_x - 3.0, y_top + 15.0), (mid_x - 12.0, y_top + 22.0)],
            fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour",
        ))
    elif mode == "ins_loop":
        # Insertion bulge on edited strand
        els.append(path(
            f"M {fmt(mid_x - 6)} {fmt(y_top - 4)} C {fmt(mid_x - 4)} {fmt(y_top - 17)} {fmt(mid_x + 4)} {fmt(y_top - 17)} {fmt(mid_x + 6)} {fmt(y_top - 4)}",
            fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour",
        ))
    elif mode == "del_loop":
        # Deletion loop-out on template strand
        els.append(path(
            f"M {fmt(mid_x - 7)} {fmt(y_top - 4)} C {fmt(mid_x - 5)} {fmt(y_top - 16)} {fmt(mid_x + 5)} {fmt(y_top - 16)} {fmt(mid_x + 7)} {fmt(y_top - 4)}",
            fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour",
        ))

    # Transition arrow to resolved duplex
    els.extend(arrow_seg(64.0, y_top + 20.0, 64.0, y_bot - 11.0, p["stroke"], sw=1.3, head=3.8))

    # Lower panel: resolved edited duplex with DNA ligase seal / heteroduplex highlight
    els.extend(bdna_helix(20.0, y_bot, 50.0, y_bot, 4.0, 1.3, p, phase0_deg=idx * 17, n_rungs=4, sw=1.3))
    els.extend(bdna_helix(78.0, y_bot, 108.0, y_bot, 4.0, 1.3, p, phase0_deg=idx * 17 + 45, n_rungs=4, sw=1.3))
    els.append(rect(50.0, y_bot - 4.4, 28.0, 8.8, rx=2.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    els.append(base_pair_rungs_path(52.0, 76.0, y_bot - 3.8, y_bot + 3.8, 5 + (idx % 4), sec["shade"], sw=0.95))
    if mode == "heteroduplex":
        # MMR / ligation seal marker
        els.append(circle(78.0, y_bot + 4.0, 3.6, fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="detail"))
    else:
        els.append(ellipse(50.0, y_bot - 9.5, 5.5 + (idx % 3) * 0.6, 3.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))
    return els


# --- 03. Engineered epegRNA with 3' RNA Pseudoknot Motif -------------------
def arch_03_epegrna_pseudoknot(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "tevopreq1")  # tevopreq1, tmpknot, xrrna, aptamer, circular
    y_base = 76.0 + ((idx % 5) - 2) * 1.4
    sl1_h = 26.0 + (idx % 4) * 2.2
    sl2_h = 18.0 + ((idx // 4) % 3) * 2.2

    # 5' Spacer segment (left horizontal colored ribbon)
    els.append(path(
        f"M 18 {fmt(y_base)} L 38 {fmt(y_base)}",
        fill="none", stroke=p["stroke"], sw=1.6, role="contour",
    ))
    els.append(dot_batch([(21 + k * 4.2, y_base - 3.2) for k in range(4)], 1.25, p["base"], p["stroke"]))

    # Central gRNA scaffold: Repeat:anti-repeat stem-loop + Nexus stem-loop
    els.append(path(stem_loop_path(46.0, y_base, sl1_h, 3.2, 5.8 + (idx % 3) * 0.6, up=True), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(base_pair_rungs_path(43.2, 48.8, y_base - sl1_h + 3.0, y_base - 3.0, 5, p["shade"], sw=0.9))
    els.append(line(49.2, y_base, 59.0, y_base, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path(stem_loop_path(62.5, y_base, sl2_h, 2.8, 4.8 + (idx % 2) * 0.8, up=True), fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))

    # 3' Extension: RTT + PBS + engineered linker
    els.append(path(
        f"M 65.5 {fmt(y_base)} L 76 {fmt(y_base)} Q 80 {fmt(y_base)} 80 {fmt(y_base + 7)} L 80 {fmt(y_base + 14)}",
        fill="none", stroke=sec["stroke"], sw=1.5, role="contour",
    ))
    # RTT/PBS shaded bars along extension
    els.append(rect(67.0, y_base - 3.2, 10.5, 6.4, rx=2.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))

    # Structured 3' Pseudoknot Motif (H-type crossing stems S1 & S2 + protective cap)
    pk_cx = 90.0 + ((idx % 5) - 2) * 2.2
    pk_cy = 50.0 + ((idx // 5) % 5 - 2) * 3.0
    if mode == "tevopreq1":
        # Classic H-type pseudoknot: Stem 1 vertical + Stem 2 tilted + crossing L1/L2 loops
        s1_h = 15.0 + (idx % 5) * 1.8
        s2_h = 10.5 + ((idx + 2) % 4) * 1.8
        els.append(path(stem_loop_path(pk_cx - 4.0, pk_cy + 14.0, s1_h, 2.8, 5.2, up=True), fill=ter["tint"], stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(path(stem_loop_path(pk_cx + 7.0, pk_cy + 14.0, s2_h, 2.5, 4.6, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        # Crossing pseudoknot base-pairing arc (S2 kissing interaction)
        els.append(path(
            f"M {fmt(pk_cx - 4.0)} {fmt(pk_cy - s1_h + 7.5)} C {fmt(pk_cx + 4.0)} {fmt(pk_cy - s1_h - 2.0)} {fmt(pk_cx + 15.0)} {fmt(pk_cy - 4.0)} {fmt(pk_cx + 7.5)} {fmt(pk_cy + 6.5)}",
            fill="none", stroke=ter["stroke"], sw=1.4, role="contour",
        ))
        els.append(line(pk_cx - 1.2, pk_cy - 6.0, pk_cx + 5.0, pk_cy + 1.0, stroke=ter["shade"], sw=1.0, dash="2 1.5"))
        els.append(line(pk_cx - 1.2, pk_cy - 2.0, pk_cx + 5.0, pk_cy + 5.0, stroke=ter["shade"], sw=1.0, dash="2 1.5"))
    elif mode == "tmpknot":
        # Compact tri-helical tmpknot cage
        els.append(polygon(regular_polygon_pts(pk_cx, pk_cy, 11.5 + (idx % 5) * 1.1, 5 + (idx % 3), rot_deg=idx * 18), fill=ter["tint"], stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(circle(pk_cx, pk_cy, 5.2 + (idx % 3) * 0.6, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="detail"))
        els.append(line(pk_cx - 8, pk_cy - 4, pk_cx + 8, pk_cy + 4, stroke=ter["stroke"], sw=1.15))
        els.append(line(pk_cx - 8, pk_cy + 4, pk_cx + 8, pk_cy - 4, stroke=sec["stroke"], sw=1.15))
    elif mode == "xrrna":
        # Flaviviral xrRNA knot ring blocking 5'->3' / 3'->5' exonuclease
        els.append(circle(pk_cx, pk_cy, 10.5 + (idx % 4) * 1.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.4, role="contour"))
        els.append(circle(pk_cx, pk_cy, 4.8 + (idx % 3) * 0.7, fill=WHITE_LUMEN, stroke=ter["shade"], sw=1.1, role="detail"))
        els.append(path(f"M {fmt(pk_cx - 12)} {fmt(pk_cy + 14)} Q {fmt(pk_cx)} {fmt(pk_cy - 2 - (idx % 3) * 3.0)} {fmt(pk_cx + 10)} {fmt(pk_cy - 12)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
    elif mode == "aptamer":
        # Twin MS2/PP7 recruitment hairpins + 3' cap
        ah1 = 13.0 + (idx % 4) * 2.2
        ah2 = 13.0 + ((idx + 2) % 4) * 2.2
        els.append(path(stem_loop_path(pk_cx - 5.0, pk_cy + 14.0, ah1, 2.5, 4.5, up=True), fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
        els.append(path(stem_loop_path(pk_cx + 6.5, pk_cy + 14.0, ah2, 2.5, 4.5, up=True), fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
        els.append(circle(pk_cx - 5.0, pk_cy + 11.0 - ah1, 3.4, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        els.append(circle(pk_cx + 6.5, pk_cy + 11.0 - ah2, 3.4, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    else:
        # Circularized / split epegRNA closed loop with protective knot
        els.append(dashed_circle(pk_cx, pk_cy + 4.0, 11.5 + (idx % 4) * 1.3, fill=ter["tint"], stroke=ter["stroke"], sw=1.3, dash="4 2"))
        els.append(circle(pk_cx, pk_cy + 4.0, 5.2 + (idx % 3) * 0.9, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="detail"))

    # Connect linker into pseudoknot & show blocked exonuclease Pac-Man wedge
    els.append(path(f"M 80 {fmt(y_base + 14)} Q 88 {fmt(y_base + 16)} {fmt(pk_cx - 4)} {fmt(pk_cy + 14)}", fill="none", stroke=ter["stroke"], sw=1.25, role="detail"))
    # Blocked exonuclease shield at bottom-right
    exo_x, exo_y = clamp(pk_cx + 11.0, 92.0, 105.0), clamp(y_base + 14.0, 84.0, 101.0)
    els.append(path(
        f"M {fmt(exo_x)} {fmt(exo_y)} L {fmt(exo_x - 6.5)} {fmt(exo_y - 4.5)} A 7 7 0 1 1 {fmt(exo_x - 6.5)} {fmt(exo_y + 4.5)} Z",
        fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.15, role="contour",
    ))
    els.append(line(exo_x - 9.5, exo_y - 6.0, exo_x - 9.5, exo_y + 6.0, stroke=sec["stroke"], sw=1.4, role="contour"))
    return els


# --- 04. twinPE Dual-pegRNA Large Insertion / Deletion / Inversion ---------
def arch_04_twinpe_dual_pegrna(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "attb_ins")  # attb_ins, large_del, inversion, grand, pedar
    y_dna = 58.0 + ((idx % 5) - 2) * 1.4
    sep = 16.0 + (idx % 4) * 1.8
    lx, rx = 64.0 - sep, 64.0 + sep

    # Opposing Left & Right nCas9-RT complexes
    els.append(ellipse(lx - 6.0, y_dna - 15.0, 14.0 + (idx % 3) * 0.8, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(ellipse(rx + 6.0, y_dna + 15.0, 14.0 + (idx % 3) * 0.8, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Twin RT catalytic lobes
    els.append(circle(lx - 15.0, y_dna - 24.0, 5.2 + (idx % 2) * 0.7, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.append(circle(rx + 15.0, y_dna + 24.0, 5.2 + (idx % 2) * 0.7, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))

    # Flanking B-DNA helices
    els.extend(bdna_helix(18.0, y_dna, lx - 10.0, y_dna, 4.0, 1.15 + (idx % 3) * 0.12, p, phase0_deg=idx * 23, n_rungs=4, sw=1.3))
    els.extend(bdna_helix(rx + 10.0, y_dna, 110.0, y_dna, 4.0, 1.15 + (idx % 3) * 0.12, p, phase0_deg=idx * 23 + 90, n_rungs=4, sw=1.3))

    # Opposing nick triangles
    els.append(cut_triangle(lx - 6.0, y_dna - 4.8, "down", 3.2, sec["base"], sec["stroke"]))
    els.append(cut_triangle(rx + 6.0, y_dna + 4.8, "up", 3.2, sec["base"], sec["stroke"]))

    # Two complementary 3' flaps synthesized inward & hybridizing at center
    ov = 11.0 + (idx % 4) * 1.4
    els.append(path(
        f"M {fmt(lx - 10.0)} {fmt(y_dna - 4.0)} L {fmt(64.0 + ov)} {fmt(y_dna - 4.0)}",
        fill="none", stroke=sec["stroke"], sw=1.5, role="contour",
    ))
    els.append(path(
        f"M {fmt(rx + 10.0)} {fmt(y_dna + 4.0)} L {fmt(64.0 - ov)} {fmt(y_dna + 4.0)}",
        fill="none", stroke=ter["stroke"], sw=1.5, role="contour",
    ))
    # Complementary hybridization rungs between dual 3' flaps
    els.append(base_pair_rungs_path(64.0 - ov + 1.5, 64.0 + ov - 1.5, y_dna - 3.6, y_dna + 3.6, 5 + (idx % 4), sec["shade"], sw=1.0))

    # Mode-specific outcome indicator at bottom
    if mode == "attb_ins":
        # Synthesized attB landing pad cassette box
        els.append(rect(46.0, 94.0, 36.0, 10.0, rx=3.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(lox_triangle(54.0, 99.0, 6.0, 5.5, "right", sec["base"], sec["stroke"]))
        els.append(lox_triangle(74.0, 99.0, 6.0, 5.5, "right", sec["base"], sec["stroke"]))
    elif mode == "large_del":
        # Excised intervening genomic loop floating upward
        els.append(dashed_circle(64.0, 26.0, 8.5 + (idx % 3) * 0.7, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.1))
        els.extend(arrow_seg(64.0, 44.0, 64.0, 36.5, p["shade"], sw=1.1, head=3.0))
    elif mode == "inversion":
        # Bidirectional inversion arc arrows
        els.append(path(f"M 46 {fmt(y_dna + 28)} Q 64 {fmt(y_dna + 38)} 82 {fmt(y_dna + 28)}", fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
        els.append(cut_triangle(82.0, y_dna + 28.0, "right", 3.0, ter["base"], ter["stroke"]))
        els.append(cut_triangle(46.0, y_dna + 28.0, "left", 3.0, ter["base"], ter["stroke"]))
    else:
        # GRAND / PEDAR extended de novo duplex bridge
        els.append(rect(42.0, 94.0, 44.0, 9.5, rx=3.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(base_pair_rungs_path(46.0, 82.0, 95.5, 102.0, 7 + (idx % 3), sec["shade"], sw=0.95))
    return els


# --- 05. PASTE / Serine Integrase attB-attP Recombination ------------------
def arch_05_paste_serine_integrase(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "synapsis")  # synapsis, paste_fusion, attlr_product, orthogonal
    cx, cy = 64.0, 62.0 + ((idx % 5) - 2) * 1.4
    sub_r = 7.2 + (idx % 3) * 0.65

    if mode == "attlr_product":
        # Post-integration genomic locus: bdna -- attL -- Multi-kb Cargo -- attR -- bdna
        y0 = 64.0 + ((idx % 5) - 2) * 2.0
        els.extend(bdna_helix(18.0, y0, 34.0, y0, 4.2, 1.1, p, phase0_deg=idx * 20, n_rungs=4, sw=1.3))
        els.extend(bdna_helix(94.0, y0, 110.0, y0, 4.2, 1.1, p, phase0_deg=idx * 20 + 50, n_rungs=4, sw=1.3))
        # attL hybrid scar (half p + half sec)
        els.append(rect(34.0, y0 - 5.5, 5.5, 11.0, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(rect(39.5, y0 - 5.5, 5.5, 11.0, rx=1.2, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
        # Integrated multi-kb cargo cassette
        els.append(rect(47.0, y0 - 8.5, 34.0, 17.0, rx=3.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.4, role="contour"))
        els.append(rect(51.5, y0 - 4.0, 12.0 + (idx % 4) * 2.0, 8.0, rx=2.0, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
        # attR hybrid scar (half sec + half p)
        els.append(rect(83.0, y0 - 5.5, 5.5, 11.0, rx=1.2, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
        els.append(rect(88.5, y0 - 5.5, 5.5, 11.0, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Serine integrase dissociation arcs above
        els.append(path(f"M 40 {fmt(y0 - 15)} Q 64 {fmt(y0 - 28)} 88 {fmt(y0 - 15)}", fill="none", stroke=p["shade"], sw=1.15, dash="3 2"))
        els.append(circle(64.0, y0 - 22.0, 4.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
    else:
        # Serine integrase tetramer (4 catalytic subunits around central 180-deg rotation axis)
        off = 9.8 + (idx % 4) * 0.7
        for sx, sy, col in (
            (-off, -off * 0.85, p),
            (off, -off * 0.85, sec),
            (-off, off * 0.85, sec),
            (off, off * 0.85, p),
        ):
            els.append(circle(cx + sx, cy + sy, sub_r, fill=col["tint"], stroke=col["stroke"], sw=1.3, role="contour"))
        # Central rotational subunit-exchange axis ring
        els.append(circle(cx, cy, 4.4, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="detail"))
        # Genomic attB DNA bottom track
        els.extend(bdna_helix(18.0, cy + 28.0, 46.0, cy + 22.0, 3.5, 1.1, p, phase0_deg=idx * 19, n_rungs=4, sw=1.25))
        els.extend(bdna_helix(82.0, cy + 22.0, 110.0, cy + 28.0, 3.5, 1.1, p, phase0_deg=idx * 19 + 40, n_rungs=4, sw=1.25))
        els.append(rect(47.0, cy + 18.0, 34.0, 7.5, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Circular donor minicircle bearing attP docking from top
        els.append(ellipse(cx, cy - 26.0, 22.0 + (idx % 3) * 1.6, 11.5, fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
        els.append(rect(cx - 10.0, cy - 18.5, 20.0, 6.2, rx=2.0, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
        if mode == "paste_fusion":
            # Tethered nCas9-RT priming unit delivering attB beacon
            els.append(ellipse(29.0, cy - 10.0, 9.5, 7.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
            els.append(line(38.5, cy - 8.0, cx - off - sub_r + 1.0, cy - off * 0.8, stroke=ter["shade"], sw=1.1, dash="2.5 2"))
        elif mode == "orthogonal":
            # Central dinucleotide pairing diamonds (GT/GA/CA/CT)
            els.append(polygon([(cx - 4, cy), (cx, cy - 4), (cx + 4, cy), (cx, cy + 4)], fill=WHITE_LUMEN, stroke=ter["stroke"], sw=1.0, role="detail"))
            els.append(circle(cx - 24.0, cy, 3.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.05, role="detail"))
            els.append(circle(cx + 24.0, cy, 3.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.05, role="detail"))
    return els


# --- 06. Bridge-RNA / IS110 Programmable Recombinase Synapsis --------------
def arch_06_bridge_rna_is110(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "insertion")  # insertion, excision, inversion, tetramer_core
    cx, cy = 64.0, 64.0 + ((idx % 5) - 2) * 1.2
    dy_dna = 30.0 + (idx % 3) * 1.6

    # Top target DNA (bdna_helix) and Bottom donor DNA (bdna_helix)
    els.extend(bdna_helix(18.0, cy - dy_dna, 48.0, cy - dy_dna, 3.6, 1.15, p, phase0_deg=idx * 21, n_rungs=4, sw=1.25))
    els.extend(bdna_helix(80.0, cy - dy_dna, 110.0, cy - dy_dna, 3.6, 1.15, p, phase0_deg=idx * 21 + 40, n_rungs=4, sw=1.25))
    els.extend(bdna_helix(18.0, cy + dy_dna, 48.0, cy + dy_dna, 3.6, 1.15, sec, phase0_deg=idx * 29, n_rungs=4, sw=1.25))
    els.extend(bdna_helix(80.0, cy + dy_dna, 110.0, cy + dy_dna, 3.6, 1.15, sec, phase0_deg=idx * 29 + 40, n_rungs=4, sw=1.25))

    # IS110 tetrameric recombinase protein backdrop (two asymmetric RuvC/Tnp dimers)
    els.append(ellipse(cx - 17.5, cy, 13.0 + (idx % 3) * 0.7, 19.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(ellipse(cx + 17.5, cy, 13.0 + (idx % 3) * 0.7, 19.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))

    # Bilobed Bridge RNA: Target-Binding Loop (TBL, top) + Donor-Binding Loop (DBL, bottom) + central stem
    loop_rx = 13.5 + (idx % 4) * 0.9
    loop_ry = 8.0 + ((idx // 4) % 3) * 0.7
    els.append(ellipse(cx, cy - 15.0, loop_rx, loop_ry, fill=ter["tint"], stroke=ter["stroke"], sw=1.45, role="contour"))
    els.append(ellipse(cx, cy + 15.0, loop_rx, loop_ry, fill=ter["tint"], stroke=ter["stroke"], sw=1.45, role="contour"))
    # Central Bridge RNA connecting stem
    els.append(rect(cx - 2.6, cy - 7.5, 5.2, 15.0, rx=1.8, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))

    # Base-pairing rungs from TBL -> Target DNA and DBL -> Donor DNA
    els.append(base_pair_rungs_path(cx - 11.0, cx + 11.0, cy - dy_dna + 3.5, cy - 15.0 - loop_ry + 1.0, 5 + (idx % 3), ter["shade"], sw=0.95))
    els.append(base_pair_rungs_path(cx - 11.0, cx + 11.0, cy + 15.0 + loop_ry - 1.0, cy + dy_dna - 3.5, 5 + (idx % 3), ter["shade"], sw=0.95))

    # Central Holliday-junction crossover strands (mode dependent)
    if mode == "inversion":
        els.append(path(f"M 48 {fmt(cy - dy_dna)} C 56 {fmt(cy)} 72 {fmt(cy)} 80 {fmt(cy + dy_dna)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(f"M 48 {fmt(cy + dy_dna)} C 56 {fmt(cy)} 72 {fmt(cy)} 80 {fmt(cy - dy_dna)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
    elif mode == "excision":
        els.append(path(f"M 48 {fmt(cy - dy_dna)} Q 64 {fmt(cy - dy_dna + 9)} 80 {fmt(cy - dy_dna)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(dashed_circle(cx, cy, 7.5 + (idx % 3) * 0.8, fill="none", stroke=sec["stroke"], sw=1.2))
    else:
        els.append(line(48.0, cy - dy_dna, 80.0, cy - dy_dna, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(48.0, cy + dy_dna, 80.0, cy + dy_dna, stroke=sec["stroke"], sw=1.35, role="contour"))
        # Synaptic strand-exchange arrows
        els.extend(arrow_seg(cx - 24.0, cy - 8.0, cx - 24.0, cy + 8.0, ter["stroke"], sw=1.1, head=3.0))
        els.extend(arrow_seg(cx + 24.0, cy + 8.0, cx + 24.0, cy - 8.0, ter["stroke"], sw=1.1, head=3.0))
    return els


# --- 07. Cytosine Base Editor (CBE: nCas9-APOBEC/CDA1 + UGI) ---------------
def arch_07_cbe_deamination(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "be4max")  # be4max, be3, target_aid, narrow_ye1, tadcbe
    y_dna = 64.0 + ((idx % 5) - 2) * 1.4
    bx0, bx1 = 42.0 - (idx % 3) * 1.2, 86.0 + (idx % 3) * 1.2

    # Bilobed nCas9(D10A) shell
    els.extend(bilobed_cas_shell(64.0, y_dna + 2.0, 27.0 + (idx % 3) * 0.8, 22.5, p, cleft_depth=0.2, tilt=((idx % 5) - 2) * 1.5))

    # Flanking B-DNA helices
    els.extend(bdna_helix(18.0, y_dna, bx0, y_dna, 4.3, 1.2 + (idx % 3) * 0.15, p, phase0_deg=idx * 27, n_rungs=4, sw=1.35))
    els.extend(bdna_helix(bx1, y_dna, 110.0, y_dna, 4.3, 1.2 + (idx % 3) * 0.15, p, phase0_deg=idx * 27 + 60, n_rungs=4, sw=1.35))

    # R-loop: exposed ssDNA non-target strand arcing UP into deaminase editing window
    els.append(path(f"M {fmt(bx0)} {fmt(y_dna - 4.0)} Q 64 {fmt(y_dna - 18.0)} {fmt(bx1)} {fmt(y_dna - 4.0)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
    els.append(path(f"M {fmt(bx0)} {fmt(y_dna + 4.0)} Q 64 {fmt(y_dna + 14.0)} {fmt(bx1)} {fmt(y_dna + 4.0)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    # sgRNA paired to bottom target strand + D10A nick
    els.append(path(f"M {fmt(bx0 + 5)} {fmt(y_dna + 9.0)} Q 64 {fmt(y_dna + 16.5)} {fmt(bx1 - 6)} {fmt(y_dna + 9.0)}", fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
    els.append(cut_triangle(54.0 + (idx % 4) * 2.0, y_dna + 10.5, "up", 3.1, p["shade"], p["stroke"]))

    # Deamination window highlight bracket & C->U base conversion node
    win_x = 58.0 + (idx % 5) * 2.2
    win_w = 9.0 if mode == "narrow_ye1" else 14.0 + (idx % 3) * 1.5
    els.append(rect(win_x - win_w * 0.5, y_dna - 15.0, win_w, 6.2, rx=2.4, fill=sec["tint"], stroke=sec["stroke"], sw=1.05, role="detail"))
    els.append(circle(win_x, y_dna - 12.0, 2.7, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))

    # Tethered Cytidine Deaminase domain (APOBEC1 / EvoAPOBEC / PmCDA1 / TadCBE)
    deam_x = 46.0 if mode != "target_aid" else 82.0
    deam_y = clamp(y_dna - 30.0, 25.0, 40.0)
    els.append(path(f"M {fmt(deam_x)} {fmt(deam_y + 7.5)} Q {fmt(0.5 * (deam_x + win_x))} {fmt(deam_y + 13.0)} {fmt(win_x)} {fmt(y_dna - 15.5)}", fill="none", stroke=sec["shade"], sw=1.15, dash="2.5 1.8"))
    els.append(ellipse(deam_x, deam_y, 10.5 + (idx % 3) * 0.8, 7.6, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(circle(deam_x + 3.0, deam_y, 2.6, fill=sec["tint"], stroke=sec["stroke"], sw=0.95, role="detail"))

    # UGI (Uracil Glycosylase Inhibitor) shield module(s): 1x for BE3, 2x tandem for BE4max
    n_ugi = 1 if mode == "be3" else 2
    for k in range(n_ugi):
        ux = 82.0 + k * 12.5 if mode != "target_aid" else 34.0 + k * 12.5
        uy = clamp(y_dna + 31.0 - k * 2.0, 84.0, 100.0)
        els.append(polygon(regular_polygon_pts(ux, uy, 6.4 + (idx % 2) * 0.6, 5, rot_deg=-90), fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
    return els


# --- 08. Adenine Base Editor (ABE: nCas9-TadA8e / ABE7.10 / ABE9) ----------
def arch_08_abe_deamination(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "abe8e")  # abe8e, abe710_dimer, abe9_narrow, inlaid, dual_ac
    y_dna = 66.0 + ((idx % 5) - 2) * 1.4
    bx0, bx1 = 42.0, 86.0

    # nCas9 shell
    els.extend(bilobed_cas_shell(64.0, y_dna, 27.5, 22.0 + (idx % 3) * 0.8, p, cleft_depth=0.22, tilt=((idx % 5) - 2) * 1.6))
    els.extend(bdna_helix(18.0, y_dna, bx0, y_dna, 4.2, 1.2 + (idx % 3) * 0.14, p, phase0_deg=idx * 31, n_rungs=4, sw=1.35))
    els.extend(bdna_helix(bx1, y_dna, 110.0, y_dna, 4.2, 1.2 + (idx % 3) * 0.14, p, phase0_deg=idx * 31 + 70, n_rungs=4, sw=1.35))

    # R-loop strands
    els.append(path(f"M {fmt(bx0)} {fmt(y_dna - 4.0)} Q 64 {fmt(y_dna - 17.5)} {fmt(bx1)} {fmt(y_dna - 4.0)}", fill="none", stroke=sec["stroke"], sw=1.45, role="contour"))
    els.append(path(f"M {fmt(bx0)} {fmt(y_dna + 4.0)} Q 64 {fmt(y_dna + 13.5)} {fmt(bx1)} {fmt(y_dna + 4.0)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M {fmt(bx0 + 6)} {fmt(y_dna + 8.5)} Q 64 {fmt(y_dna + 15.5)} {fmt(bx1 - 6)} {fmt(y_dna + 8.5)}", fill="none", stroke=ter["stroke"], sw=1.25, role="contour"))

    # A -> Inosine (I) -> G purine conversion marker on ssDNA window
    ax = 60.0 + (idx % 5) * 2.0
    els.append(polygon(regular_polygon_pts(ax, y_dna - 11.5, 3.6, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
    els.append(cut_triangle(56.0 + (idx % 4) * 1.8, y_dna + 10.0, "up", 3.0, p["shade"], p["stroke"]))

    # TadA adenosine deaminase architectures
    ty = clamp(y_dna - 32.0, 24.0, 38.0)
    if mode == "abe710_dimer":
        # Heterodimer wtTadA + evolved TadA*7.10
        els.append(ellipse(50.0, ty, 9.2, 6.8, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(68.5, ty, 9.5, 7.2, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(line(59.2, ty, 59.0, ty, stroke=sec["stroke"], sw=1.3))
    elif mode == "inlaid":
        # Domain-inlaid TadA8e inserted directly inside Cas9 REC/PI loop
        els.append(ellipse(64.0, y_dna - 21.0, 11.0 + (idx % 3) * 0.8, 7.2, fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour"))
        els.append(circle(64.0, y_dna - 21.0, 3.2, fill=sec["tint"], stroke=sec["stroke"], sw=0.95, role="detail"))
    elif mode == "dual_ac":
        # Dual A&C base editor (TadA8e left + APOBEC right + UGI)
        els.append(ellipse(46.0, ty, 9.2, 6.8, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(82.0, ty, 9.2, 6.8, fill=ter["base"], stroke=ter["stroke"], sw=1.3, role="contour"))
        els.append(circle(86.0, y_dna + 28.0, 5.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
    else:
        # Monomeric TadA8e / narrow ABE9 with Zn2+ catalytic pocket & V106W notch
        rx = 9.5 if mode == "abe9_narrow" else 11.8 + (idx % 3) * 0.7
        els.append(ellipse(64.0 + (idx % 3 - 1) * 3.0, ty, rx, 7.4, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0 + (idx % 3 - 1) * 3.0, ty, 2.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.0, role="detail"))
        if mode == "abe9_narrow":
            els.append(rect(ax - 4.0, y_dna - 16.0, 8.0, 9.0, rx=2.0, fill="none", stroke=ter["stroke"], sw=1.1, role="detail"))
    return els


# --- 09. Glycosylase Base Editors (CGBE / AYBE / gTBE / DAF-BE) ------------
def arch_09_cgbe_glycosylase_be(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "cgbe")  # cgbe, aybe, gtbe, daf_free
    y_dna = 62.0 + ((idx % 5) - 2) * 1.4
    bx0, bx1 = 42.0, 86.0

    els.extend(bilobed_cas_shell(64.0, y_dna + 3.0, 26.5, 20.5, p, cleft_depth=0.2, tilt=(idx % 3 - 1) * 2.0))
    els.extend(bdna_helix(18.0, y_dna, bx0, y_dna, 4.1, 1.2 + (idx % 3) * 0.14, p, phase0_deg=idx * 23, n_rungs=4, sw=1.3))
    els.extend(bdna_helix(bx1, y_dna, 110.0, y_dna, 4.1, 1.2 + (idx % 3) * 0.14, p, phase0_deg=idx * 23 + 50, n_rungs=4, sw=1.3))

    # R-loop with AP (abasic) site hollow diamond gap on upper ssDNA
    ap_x = 64.0 + ((idx % 5) - 2) * 2.4
    els.append(path(f"M {fmt(bx0)} {fmt(y_dna - 4.0)} Q 54 {fmt(y_dna - 15.0)} {fmt(ap_x - 3.5)} {fmt(y_dna - 13.5)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M {fmt(ap_x + 3.5)} {fmt(y_dna - 13.5)} Q 74 {fmt(y_dna - 15.0)} {fmt(bx1)} {fmt(y_dna - 4.0)}", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
    # Hollow AP-site diamond
    els.append(polygon([(ap_x, y_dna - 17.2), (ap_x + 3.6, y_dna - 13.5), (ap_x, y_dna - 9.8), (ap_x - 3.6, y_dna - 13.5)], fill=WHITE_LUMEN, stroke=ter["stroke"], sw=1.25, role="contour"))
    # Excised nucleobase floating off
    els.append(polygon(regular_polygon_pts(ap_x + 1.5, y_dna - 24.5, 2.8, 5 if mode == "aybe" else 6), fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))

    # Bottom strand
    els.append(path(f"M {fmt(bx0)} {fmt(y_dna + 4.0)} Q 64 {fmt(y_dna + 13.0)} {fmt(bx1)} {fmt(y_dna + 4.0)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # Glycosylase module (UNG / MPG / engineered TDG)
    gly_x = 80.0 + (idx % 3) * 1.4
    gly_y = 31.0 + (idx % 4) * 1.2
    els.append(polygon(regular_polygon_pts(gly_x, gly_y, 9.4 + (idx % 3) * 0.6, 6, rot_deg=15 * (idx % 3)), fill=ter["base"], stroke=ter["stroke"], sw=1.35, role="contour"))
    els.extend(arrow_seg(gly_x - 7.0, gly_y + 6.0, ap_x + 3.0, y_dna - 17.5, ter["stroke"], sw=1.1, head=3.2))

    if mode != "daf_free":
        # Upstream deaminase (rAPOBEC1 for CGBE, TadA8e for AYBE)
        els.append(ellipse(45.0 - (idx % 3) * 1.2, 31.0 + (idx % 3) * 1.5, 9.5, 6.8, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    else:
        # Deaminase-free direct glycosylase excision ring
        els.append(dashed_circle(gly_x, gly_y, 13.0, fill="none", stroke=ter["shade"], sw=1.0))

    # Transversion repair polymerase / Rev1 bypass indicator at bottom
    els.append(rect(46.0, 93.0, 36.0, 10.5, rx=4.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
    els.extend(arrow_seg(52.0, 98.2, 76.0, 98.2, ter["stroke"], sw=1.15, head=3.2))
    return els


# --- 10. Mitochondrial dsDNA Base Editors (DdCBE: TALE Halves + Split DddA)-
def arch_10_ddcbe_mito_tale(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "g1397")  # g1397, g1333, monomeric, zf_ddcbe, hifi
    y_dna = 72.0 + ((idx % 4) - 1.5) * 1.4

    # Curved mitochondrial inner membrane bilayer at top (lipid_bilayer!)
    els.extend(lipid_bilayer(18.0, 110.0, 27.0, 4.2, PALETTES["lab_graphite"], curve=-6.0 + (idx % 3) * 1.5, head_r=1.6, max_heads_per_leaflet=11))

    # Double-stranded mtDNA target (bdna_helix — DddA acts directly on dsDNA without R-loop!)
    els.extend(bdna_helix(18.0, y_dna, 110.0, y_dna, 4.8, 3.0 + (idx % 4) * 0.25, p, phase0_deg=idx * 24, n_rungs=12, sw=1.35))

    # Left and Right TALE repeat arrays (or Zinc-Finger triplets for ZF-DdCBE)
    n_rep = 4 + (idx % 3)
    for side in (-1, 1):
        base_x = 34.0 if side == -1 else 94.0
        for k in range(n_rep):
            rx_k = base_x + side * (k - n_rep * 0.5) * 4.4
            ry_k = y_dna - 15.0 - k * 1.0
            if mode == "zf_ddcbe":
                els.append(circle(clamp(rx_k, 22, 106), clamp(ry_k, 42, 66), 2.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            else:
                els.append(rect(clamp(rx_k - 2.0, 20, 104), clamp(ry_k - 4.0, 42, 64), 4.0, 8.2, rx=1.4, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        # MTS mitochondrial targeting signal flag
        els.append(polygon(
            [(base_x - 3.5, 40.0), (base_x + 3.5, 40.0), (base_x, 45.5)],
            fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail",
        ))

    # Split DddA_tox halves reconstituting over the dsDNA spacing window (14-18 bp)
    gap = 1.6 if mode == "g1397" else (2.4 if mode == "g1333" else 0.0)
    if mode == "monomeric":
        els.append(ellipse(64.0, y_dna - 15.5, 11.5, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
    else:
        # Left N-half and Right C-half interlocking D-shapes
        els.append(path(
            f"M {fmt(64.0 - gap)} {fmt(y_dna - 24.0)} A 9.5 9.5 0 0 0 {fmt(64.0 - gap)} {fmt(y_dna - 7.0)} Z",
            fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour",
        ))
        els.append(path(
            f"M {fmt(64.0 + gap)} {fmt(y_dna - 24.0)} A 9.5 9.5 0 0 1 {fmt(64.0 + gap)} {fmt(y_dna - 7.0)} Z",
            fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour",
        ))

    # UGI shields below mtDNA & dsDNA C->T edit highlight
    els.append(circle(64.0, y_dna, 3.0, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    els.append(rect(44.0, clamp(y_dna + 16.0, 84.0, 96.0), 14.0, 8.0, rx=2.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
    els.append(rect(70.0, clamp(y_dna + 16.0, 84.0, 96.0), 14.0, 8.0, rx=2.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
    return els


# --- 11. Mitochondrial TALED & mitoBE (Circular mtDNA A-to-G / Strand BE) --
def arch_11_taled_mitobe_mito(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "staled")  # staled, mtaled, mitobe_nick, oxphos_map
    cx, cy = 64.0, 75.0 + ((idx % 3) - 1) * 1.2
    r_out = 26.5 + (idx % 4) * 1.0
    r_in = r_out - 4.8

    # Circular double-stranded mtDNA rings (heavy & light strands)
    els.append(circle(cx, cy, r_out, fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(circle(cx, cy, r_in, fill="none", stroke=p["shade"], sw=1.25, role="contour"))

    # Radial base-pair ticks along mtDNA circle
    tick_cmds: List[str] = []
    n_ticks = 16 + (idx % 5)
    for k in range(n_ticks):
        th = 2.0 * math.pi * k / n_ticks + idx * 0.1
        tick_cmds.append(
            f"M {fmt(cx + r_in * math.cos(th))} {fmt(cy + r_in * math.sin(th))} "
            f"L {fmt(cx + r_out * math.cos(th))} {fmt(cy + r_out * math.sin(th))}"
        )
    els.append(path(" ".join(tick_cmds), fill="none", stroke=p["base"], sw=0.9, role="detail"))

    # D-loop / OXPHOS locus highlighted arc at top (drawn as crisp polyline for tight bounds)
    ang0 = math.radians(-125 + (idx % 4) * 5)
    ang1 = math.radians(-55 - (idx % 4) * 5)
    arc_pts = [
        (cx + r_out * math.cos(ang0 + (ang1 - ang0) * j / 12.0), cy + r_out * math.sin(ang0 + (ang1 - ang0) * j / 12.0))
        for j in range(13)
    ]
    els.append(path(poly_d(arc_pts), fill="none", stroke=sec["stroke"], sw=1.7, role="contour"))

    # Left & Right TALE binding blocks flanking the mtDNA editing window
    els.append(rect(cx - 25.0, cy - r_out - 8.5, 13.5, 7.2, rx=2.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(cx + 11.5, cy - r_out - 8.5, 13.5, 7.2, rx=2.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    if mode == "mitobe_nick":
        # Strand-selective TALE-nickase (MutH/Nt.BspD6I) + ssDNA TadA8e/APOBEC
        els.append(cut_triangle(cx - 5.5, cy - r_out + 1.0, "down", 3.2, ter["base"], ter["stroke"]))
        els.append(ellipse(cx + 5.0, cy - r_out - 9.5, 8.0, 5.4, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
    elif mode == "mtaled":
        # Monomeric mTALED: single TALE + full-length dead-DddA + TadA8e
        els.append(ellipse(cx, cy - r_out - 10.5, 10.0, 5.8, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(circle(cx, cy - r_out - 1.5, 3.2, fill=ter["base"], stroke=ter["stroke"], sw=1.05, role="detail"))
    else:
        # Split TALED: dead split-DddA (E1347A) + TadA8e A-to-G effector
        els.append(circle(cx - 4.8, cy - r_out - 5.0, 4.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(circle(cx + 4.8, cy - r_out - 5.0, 4.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(cx, cy - r_out - 14.0, 8.8, 4.8, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))

    # Central heteroplasmy shift pie/donut gauge inside circular mtDNA
    r_pie = 12.0
    els.append(circle(cx, cy + 2.0, r_pie, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
    span_deg = 105.0 + (idx % 7) * 26.0
    pie_pts = [(cx, cy + 2.0)]
    for j in range(13):
        a = math.radians(-90.0 + span_deg * j / 12.0)
        pie_pts.append((cx + r_pie * math.cos(a), cy + 2.0 + r_pie * math.sin(a)))
    els.append(polygon(pie_pts, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
    return els


# --- 12. Base-Editing Activity Window & Bystander Profile Diagram ----------
def arch_12_base_edit_window_kinetics(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "narrow")  # narrow, wide, shifted, dual, rna_ot
    x0, x1 = 20.0, 108.0
    y_axis = 74.0
    y_top = 24.0

    # Axes frame
    els.append(path(f"M {fmt(x0)} {fmt(y_top)} L {fmt(x0)} {fmt(y_axis)} L {fmt(x1)} {fmt(y_axis)}", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))

    # Protospacer 20-nt ruler + 3-nt PAM block beneath x-axis
    els.append(rect(x0, y_axis + 7.0, 68.0, 7.0, rx=1.8, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(rect(x0 + 70.0, y_axis + 7.0, 18.0, 7.0, rx=1.8, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
    # Nucleotide tick grid along protospacer
    els.append(base_pair_rungs_path(x0 + 2.0, x0 + 66.0, y_axis + 7.0, y_axis + 14.0, 10, p["shade"], sw=0.85))
    # DNA backbone underline
    els.append(line(x0, y_axis + 21.0, x1, y_axis + 21.0, stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(line(x0, y_axis + 25.0, x1, y_axis + 25.0, stroke=p["shade"], sw=1.2, role="detail"))

    # Editing window Gaussian activity curve(s)
    center = 0.28 + (idx % 5) * 0.06 if mode != "shifted" else 0.52 + (idx % 4) * 0.05
    sigma = 0.065 if mode == "narrow" else 0.12 + (idx % 3) * 0.02
    peak_h = 38.0 + (idx % 4) * 2.5
    pts: List[Tuple[float, float]] = [(x0 + 2.0, y_axis)]
    for k in range(25):
        u = k / 24.0
        px = x0 + 2.0 + u * 66.0
        g = math.exp(-0.5 * ((u - center) / sigma) ** 2)
        py = y_axis - peak_h * g
        pts.append((px, py))
    pts.append((x0 + 68.0, y_axis))
    els.append(polygon(pts, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))

    # Individual nucleotide editing efficiency bars inside window (target vs bystander)
    bar_x = x0 + 2.0 + center * 66.0
    els.append(rect(clamp(bar_x - 2.6, x0 + 2, x0 + 62), y_axis - peak_h + 2.0, 5.2, peak_h - 2.0, rx=1.2, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    bystander_h = 8.0 + (idx % 5) * 3.8 if mode != "narrow" else 4.5 + (idx % 3) * 1.5
    els.append(rect(clamp(bar_x + 5.0, x0 + 2, x0 + 64), y_axis - bystander_h, 4.6, bystander_h, rx=1.2, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))

    if mode == "dual":
        # Second overlapping activity curve (e.g., C + A dual window)
        c2 = min(0.75, center + 0.16)
        pts2 = [(x0 + 2.0 + (k / 20.0) * 66.0, y_axis - (peak_h * 0.78) * math.exp(-0.5 * (((k / 20.0) - c2) / (sigma * 1.1)) ** 2)) for k in range(21)]
        els.append(path(poly_d(pts2), fill="none", stroke=ter["stroke"], sw=1.35, role="contour", dash="3.5 2"))
    elif mode == "rna_ot":
        # RNA off-target inset bar on right
        els.append(rect(x0 + 73.0, y_axis - (16.0 + (idx % 4) * 5.0), 10.0, 16.0 + (idx % 4) * 5.0, rx=1.5, fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.1, role="detail"))
    return els


# --- 13. Cas12a (Cpf1) Staggered 5'-Overhang Cleavage ----------------------
def arch_13_cas12a_staggered(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "staggered")  # staggered, pre_crrna_array, en_cas12a, multiplex
    y_dna = 62.0 + ((idx % 5) - 2) * 1.5
    cut_l = 66.0 + (idx % 3) * 1.4
    cut_r = cut_l + 11.0 + (idx % 3) * 1.2

    # Asymmetric Cas12a bilobed shell (single RuvC pocket, no HNH)
    els.extend(bilobed_cas_shell(62.0, y_dna - 4.0, 29.0 + (idx % 3) * 0.8, 22.0, p, cleft_depth=0.25, tilt=-4.0 + (idx % 4) * 1.8))

    # 5' T-rich PAM (TTTV) block on left + flanking B-DNA
    els.extend(bdna_helix(18.0, y_dna, 36.0, y_dna, 4.2, 1.05 + (idx % 3) * 0.12, p, phase0_deg=idx * 22, n_rungs=4, sw=1.3))
    els.append(rect(36.0, y_dna - 5.2, 11.0, 10.4, rx=2.2, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
    els.extend(bdna_helix(cut_r + 12.0, y_dna, 110.0, y_dna, 4.2, 1.0 + (idx % 3) * 0.12, p, phase0_deg=idx * 22 + 55, n_rungs=4, sw=1.3))

    # Staggered 5-nt 5'-overhang DSB geometry (+18 / +23 nt stepped cut)
    els.append(path(f"M 47 {fmt(y_dna - 4.0)} L {fmt(cut_l)} {fmt(y_dna - 4.0)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(path(f"M {fmt(cut_l + 3.5)} {fmt(y_dna - 4.0)} L {fmt(cut_r + 12.0)} {fmt(y_dna - 4.0)}", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(path(f"M 47 {fmt(y_dna + 4.0)} L {fmt(cut_r)} {fmt(y_dna + 4.0)}", fill="none", stroke=p["shade"], sw=1.45, role="contour"))
    els.append(path(f"M {fmt(cut_r + 3.5)} {fmt(y_dna + 4.0)} L {fmt(cut_r + 12.0)} {fmt(y_dna + 4.0)}", fill="none", stroke=p["shade"], sw=1.45, role="contour"))
    # Highlight the sticky 5'-overhang step with dashed vertical & rungs
    els.append(line(cut_l + 1.8, y_dna - 11.0, cut_l + 1.8, y_dna - 1.5, stroke=sec["stroke"], sw=1.2, dash="2 1.5"))
    els.append(line(cut_r + 1.8, y_dna + 1.5, cut_r + 1.8, y_dna + 11.0, stroke=sec["stroke"], sw=1.2, dash="2 1.5"))
    els.append(cut_triangle(cut_l + 1.8, y_dna - 4.2, "down", 3.3, sec["base"], sec["stroke"]))
    els.append(cut_triangle(cut_r + 1.8, y_dna + 4.2, "up", 3.3, sec["base"], sec["stroke"]))

    # Compact single crRNA (5' pseudoknot handle + spacer, NO tracrRNA)
    els.append(path(stem_loop_path(43.0, y_dna - 10.5, 11.0 + (idx % 3) * 1.4, 2.4, 4.4, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    els.append(line(45.5, y_dna - 10.5, cut_l - 2.0, y_dna - 10.5, stroke=sec["stroke"], sw=1.4, role="contour"))

    # Single RuvC catalytic pocket highlight
    els.append(ellipse(cut_l + 6.0, y_dna + 18.0, 9.5, 5.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))

    if mode == "pre_crrna_array":
        # Self-processing RNase domain clipping tandem crRNA array at bottom
        els.append(wavy_rna(24.0, 98.0, 104.0, 98.0, 3.2, 4.5 + (idx % 3) * 0.5, ter["stroke"], sw=1.3))
        for cx_k in (44.0, 64.0, 84.0):
            els.append(cut_triangle(cx_k, 96.0, "down", 2.8, sec["base"], sec["stroke"]))
    return els


# --- 14. Hypercompact Cas12f / Cas12j (CasPhi) / Cas12i / Cas12b -----------
def arch_14_cas12_compact_family(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "cas12f_dimer")  # cas12f_dimer, casphi_mono, cas12i, cas12b
    y_dna = 72.0 + ((idx % 4) - 1.5) * 1.4

    # Target B-DNA
    els.extend(bdna_helix(18.0, y_dna, 110.0, y_dna, 4.2, 2.8 + (idx % 4) * 0.2, p, phase0_deg=idx * 25, n_rungs=10, sw=1.3))

    if mode == "cas12f_dimer":
        # Asymmetric homodimer (Cas12f.1 + Cas12f.2) clamping one large multi-stem sgRNA
        r_m = 11.0 + (idx % 3) * 0.8
        els.append(circle(53.0, y_dna - 13.0, r_m, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(74.5, y_dna - 11.5, r_m * 0.94, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Large sculpted 5-stem sgRNA arching over compact dimer
        els.append(path(stem_loop_path(44.0, y_dna - 22.0, 15.0 + (idx % 3) * 1.5, 2.5, 4.8, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(path(stem_loop_path(64.0, y_dna - 23.0, 19.0 + (idx % 3) * 1.4, 2.8, 5.2, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(path(stem_loop_path(84.0, y_dna - 20.0, 13.0 + (idx % 2) * 1.8, 2.4, 4.4, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(cut_triangle(64.0, y_dna - 4.5, "down", 3.1, sec["base"], sec["stroke"]))
    elif mode == "casphi_mono":
        # Phage-derived hypercompact monomeric Cas12j (CasPhi) with phage head silhouette badge
        els.append(ellipse(64.0, y_dna - 14.0, 16.5 + (idx % 3) * 0.9, 12.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(stem_loop_path(58.0, y_dna - 25.0, 13.0 + (idx % 3) * 1.5, 2.4, 4.4, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        # Mini bacteriophage origin glyph top-right
        els.append(polygon(regular_polygon_pts(96.0, 31.0, 7.5, 6), fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.append(line(96.0, 38.5, 96.0, 47.0, stroke=ter["stroke"], sw=1.2, role="detail"))
        els.append(cut_triangle(64.0, y_dna - 4.5, "down", 3.0, sec["base"], sec["stroke"]))
    else:
        # Cas12i / Cas12b compact single-effector with dual-lobe groove & PAM box
        els.extend(bilobed_cas_shell(64.0, y_dna - 12.0, 21.0 + (idx % 3) * 1.0, 16.0, p, cleft_depth=0.24, tilt=(idx % 3 - 1) * 2.5))
        els.append(path(stem_loop_path(72.0, y_dna - 26.0, 13.0 + (idx % 3) * 1.3, 2.6, 4.6, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(rect(40.0, y_dna - 4.6, 9.5, 9.2, rx=1.8, fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="detail"))
        els.append(cut_triangle(70.0, y_dna - 4.5, "down", 3.0, sec["base"], sec["stroke"]))

    # Compact AAV packaging size gauge bar at bottom (< 1.5 kb vs 4.7 kb limit)
    bar_w = 24.0 + (idx % 5) * 4.5
    els.append(rect(24.0, 95.0, 80.0, 8.0, rx=3.5, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.1, role="contour"))
    els.append(rect(25.0, 96.0, bar_w, 6.0, rx=2.8, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    return els


# --- 15. Cas13 Collateral & Targeted RNA Cleavage (HEPN Domains) -----------
def arch_15_cas13_targeted_rna(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "collateral")  # collateral, targeted_hf, rna_base_edit, sherlock
    cx, cy = 58.0, 62.0 + ((idx % 4) - 1.5) * 1.6

    # Cas13 bilobed RNase shell with external HEPN1 & HEPN2 pincer lobes on right face
    els.append(path(smooth_blob_d(cx, cy, 24.0 + (idx % 3) * 0.9, 22.0, n=14, wobble=0.1, phase=idx * 0.3, freq=4), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    # External HEPN1 & HEPN2 catalytic domains
    els.append(ellipse(cx + 19.0, cy - 11.0, 7.5, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    els.append(ellipse(cx + 19.0, cy + 11.0, 7.5, 5.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))

    # crRNA direct-repeat hairpin + target ssRNA hybrid inside Cas13
    els.append(path(stem_loop_path(cx - 12.0, cy - 8.0, 15.0 + (idx % 3) * 1.4, 2.4, 4.4, up=True), fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
    els.append(wavy_rna(18.0, cy + 2.0, cx + 16.0, cy + 2.0, 3.0, 3.2 + (idx % 3) * 0.3, p["stroke"], phase=idx * 0.5, sw=1.4))
    els.append(base_pair_rungs_path(cx - 10.0, cx + 10.0, cy - 5.0, cy + 1.5, 6, ter["shade"], sw=0.95))

    if mode in ("collateral", "sherlock"):
        # Collateral trans-cleavage of bystander ssRNA fluorophore-quencher reporters on right
        for k, ry in enumerate((34.0, 62.0, 90.0)):
            els.append(wavy_rna(84.0, ry, 108.0, ry, 2.2, 2.0, sec["stroke"], phase=idx + k, sw=1.2))
            els.append(cut_triangle(95.0 + (k - 1) * 2.0, ry - 2.0, "down", 2.8, ter["base"], ter["stroke"]))
            # Liberated fluorophore starburst circle
            els.append(circle(106.0, ry - 5.5, 3.0 + (idx % 2) * 0.5, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    elif mode == "rna_base_edit":
        # dCas13b-ADAR2dd (REPAIR A->I / RESCUE C->U) RNA base editing domain
        els.append(ellipse(cx + 28.0, cy, 10.5, 8.2, fill=ter["base"], stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx + 12.0, cy + 2.0, 3.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
    else:
        # High-fidelity hfCas13d targeted-only cleavage (shielded HEPN cleft, intact bystander RNA)
        els.append(line(cx + 28.0, cy - 18.0, cx + 28.0, cy + 18.0, stroke=ter["stroke"], sw=1.4, dash="3 2"))
        els.append(wavy_rna(92.0, cy - 14.0, 92.0, cy + 16.0, 2.4, 2.5, PALETTES["lab_graphite"]["base"], phase=idx * 0.4, sw=1.2))
        els.append(cut_triangle(cx + 18.0, cy, "left", 3.5, sec["tint"], sec["stroke"]))
    return els


# --- 16. Compact TnpB & IscB Omega-RNA Guided Nucleases --------------------
def arch_16_tnpb_omega_rna(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "tnpb")  # tnpb, iscb, tnpb_be, transposon_origin
    y_dna = 78.0 + ((idx % 4) - 1.5) * 1.4

    # B-DNA target with 5' TAM (Transposon-Associated Motif) box
    els.extend(bdna_helix(18.0, y_dna, 110.0, y_dna, 4.3, 2.7 + (idx % 4) * 0.2, p, phase0_deg=idx * 23, n_rungs=10, sw=1.35))
    els.append(rect(34.0, y_dna - 5.2, 10.5, 10.4, rx=2.0, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))

    # Ultra-compact TnpB (~400 aa) or IscB (~496 aa) protein core nestled inside large omega-RNA
    prx = 14.5 if mode == "tnpb" else 17.0
    pry = 11.5 if mode == "tnpb" else 13.0
    els.append(path(smooth_blob_d(64.0, y_dna - 15.0, prx + (idx % 3) * 0.7, pry, n=12, wobble=0.09, phase=idx * 0.4), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))

    # Large structured omega-RNA (reRNA) scaffold cradling the compact protein (3 distinct stem-loops)
    els.append(path(stem_loop_path(46.0, y_dna - 19.0, 22.0 + (idx % 4) * 1.8, 2.8, 5.2, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(path(stem_loop_path(64.0, y_dna - 26.0, 17.0 + (idx % 3) * 1.6, 2.6, 5.0, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(path(stem_loop_path(82.0, y_dna - 19.0, 20.0 + ((idx + 1) % 4) * 1.6, 2.6, 4.8, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    # Connecting omega-RNA backbone rib
    els.append(path(f"M 43 {fmt(y_dna - 19)} Q 64 {fmt(y_dna - 12)} 85 {fmt(y_dna - 19)}", fill="none", stroke=sec["stroke"], sw=1.3, role="contour"))

    # Cleavage markers (RuvC staggered for TnpB; HNH + RuvC blunt for IscB)
    els.append(cut_triangle(66.0 + (idx % 3) * 1.5, y_dna - 4.8, "down", 3.2, sec["base"], sec["stroke"]))
    if mode == "iscb":
        els.append(cut_triangle(66.0 + (idx % 3) * 1.5, y_dna + 4.8, "up", 3.2, sec["base"], sec["stroke"]))
    else:
        els.append(cut_triangle(73.0 + (idx % 3) * 1.5, y_dna + 4.8, "up", 3.2, sec["base"], sec["stroke"]))

    if mode == "tnpb_be":
        # Mini base-editor deaminase domain fused to TnpB/IscB
        els.append(ellipse(93.0, y_dna - 32.0, 9.0, 6.4, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
    elif mode == "transposon_origin":
        # IS200/IS605 hairpin left/right transposon ends below
        els.append(path(stem_loop_path(32.0, 99.0, 6.0, 2.0, 3.2, up=True), fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))
        els.append(path(stem_loop_path(96.0, 99.0, 6.0, 2.0, 3.2, up=True), fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))
    return els


# --- 17. Eukaryotic Fanzor (Fz1 / Fz2) Omega-RNA Nucleases -----------------
def arch_17_fanzor_eukaryotic(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "fz1")  # fz1, fz2_viral, nls_nuclear, fz_be
    y_dna = 80.0 + ((idx % 4) - 1.5) * 1.2

    # Curved eukaryotic nuclear envelope arc (double dashed contour) across top
    els.append(path(f"M 18 34 Q 64 {fmt(17.0 + (idx % 3) * 1.5)} 110 34", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.4, role="contour", dash="7 3"))
    els.append(path(f"M 18 38 Q 64 {fmt(21.0 + (idx % 3) * 1.5)} 110 38", fill="none", stroke=PALETTES["lab_graphite"]["base"], sw=1.1, role="detail", dash="7 3"))

    # Chromatinized eukaryotic B-DNA + flanking nucleosome core
    els.extend(bdna_helix(20.0, y_dna, 108.0, y_dna, 4.2, 2.6 + (idx % 3) * 0.22, p, phase0_deg=idx * 29, n_rungs=10, sw=1.35))
    els.extend(nucleosome_cylinder(29.0, y_dna + 14.0, 8.2, 5.2, PALETTES["lab_graphite"], p))

    # Fanzor compact eukaryotic nuclease core (Fz1 vs compact Fz2)
    rx = 16.5 if mode == "fz1" else 13.5
    els.append(path(smooth_blob_d(66.0, y_dna - 16.0, rx + (idx % 3) * 0.7, 12.0, n=12, wobble=0.1, phase=idx * 0.5), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(circle(66.0, y_dna - 16.0, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))

    # Eukaryotic omega-RNA with 5' cap dot & nested pseudoknot loops
    els.append(path(stem_loop_path(54.0, y_dna - 25.0, 14.0 + (idx % 3) * 1.5, 2.5, 4.5, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    els.append(path(stem_loop_path(78.0, y_dna - 25.0, 12.0 + ((idx + 1) % 3) * 1.5, 2.4, 4.2, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    els.append(circle(46.0, y_dna - 27.0, 2.6, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))

    # 5' TAM box & staggered RuvC cut
    els.append(rect(44.0, y_dna - 4.8, 9.0, 9.6, rx=1.8, fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="contour"))
    els.append(cut_triangle(68.0, y_dna - 4.5, "down", 3.1, sec["base"], sec["stroke"]))
    els.append(cut_triangle(74.0, y_dna + 4.5, "up", 3.1, sec["base"], sec["stroke"]))

    if mode == "nls_nuclear":
        # NLS nuclear import arrow crossing nuclear pore
        els.extend(arrow_seg(64.0, 22.0, 64.0, 44.0, ter["stroke"], sw=1.2, head=3.5))
    elif mode == "fz_be":
        els.append(ellipse(94.0, y_dna - 22.0, 8.5, 6.0, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
    return els


# --- 18. CRISPR-Associated Transposases (CAST: Type I-F / Type V-K) --------
def arch_18_cast_crispr_transposase(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "type_if")  # type_if, type_vk, helix_cast, cargo_inserted
    y_dna = 76.0 + ((idx % 4) - 1.5) * 1.4

    # Target B-DNA track
    els.extend(bdna_helix(18.0, y_dna, 110.0, y_dna, 4.0, 2.9 + (idx % 3) * 0.2, p, phase0_deg=idx * 21, n_rungs=10, sw=1.3))

    if mode == "type_if":
        # Curved seahorse Cascade multi-subunit array (Cas6-Cas7x4-Cas8) on left
        for k in range(5):
            cx_k = 28.0 + k * 5.2
            cy_k = y_dna - 12.0 - 9.0 * math.sin(k * 0.65)
            els.append(circle(cx_k, cy_k, 4.6 + (idx % 2) * 0.4, fill=p["tint"] if k % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    else:
        # Type V-K Cas12k single effector on left
        els.append(ellipse(38.0, y_dna - 15.0, 12.0 + (idx % 3) * 0.8, 9.2, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(stem_loop_path(36.0, y_dna - 23.0, 10.0, 2.2, 3.8, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="detail"))

    # TniQ adaptor dimer bridging targeting complex to TnsC ATPase filament
    els.append(rect(52.0, y_dna - 19.0, 10.5, 11.5, rx=3.0, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))

    # TnsC AAA+ hexameric ATPase ring filament wrapping target DNA (~50 bp downstream)
    for k in range(3 + (idx % 2)):
        tx = 67.0 + k * 6.0
        els.append(ellipse(tx, y_dna, 3.2, 9.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))

    # TnsA/TnsB transposase dimer at insertion site (right)
    ins_x = 92.0 + (idx % 3) * 1.4
    els.append(circle(ins_x - 3.5, y_dna - 13.0, 6.2, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
    els.append(circle(ins_x + 4.5, y_dna - 13.0, 6.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))

    # Transposon cargo cassette (LE - Cargo - RE) descending into insertion site (DSB-free!)
    els.append(rect(66.0, 22.0 + (idx % 3) * 1.6, 38.0, 10.5, rx=2.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
    els.append(lox_triangle(70.5, 27.2 + (idx % 3) * 1.6, 5.2, 5.5, "right", sec["base"], sec["stroke"]))
    els.append(lox_triangle(99.5, 27.2 + (idx % 3) * 1.6, 5.2, 5.5, "left", sec["base"], sec["stroke"]))
    els.extend(arrow_seg(ins_x, 35.0, ins_x, y_dna - 21.0, ter["stroke"], sw=1.2, head=3.4))
    return els


# --- 19. CRISPRoff (dCas9-DNMT3A-DNMT3L-KRAB) Heritable Silencing ----------
def arch_19_crisproff_silencing(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "crisproff_v2")  # crisproff_v2, zim3_krab, ezh2_prc2, compacted
    y_dna = 78.0 + ((idx % 4) - 1.5) * 1.4

    # Chromatinized promoter DNA with nucleosomes
    els.extend(bdna_helix(18.0, y_dna, 110.0, y_dna, 3.8, 2.8 + (idx % 3) * 0.2, p, phase0_deg=idx * 19, n_rungs=10, sw=1.25))
    n_nuc = 2 if mode != "compacted" else 3
    nuc_xs = (31.0, 97.0) if n_nuc == 2 else (28.0, 64.0, 100.0)
    for nx in nuc_xs:
        els.extend(nucleosome_cylinder(nx, y_dna + 11.5, 9.2, 5.4, PALETTES["lab_graphite"], p))

    # Catalytically dead dCas9 (D10A/H840A) anchored at CpG island promoter
    els.extend(bilobed_cas_shell(64.0, y_dna - 18.0, 19.0 + (idx % 3) * 0.8, 13.5, p, cleft_depth=0.2, tilt=(idx % 3 - 1) * 1.8))

    # N-term DNMT3A-3L methyltransferase complex (left) + C-term KRAB repressor (right)
    els.append(ellipse(38.0, 34.0 + (idx % 3) * 1.5, 11.5, 7.8, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(ellipse(45.5, 43.0 + (idx % 3) * 1.2, 7.2, 5.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="detail"))
    els.append(polygon(regular_polygon_pts(90.0, 35.0 + (idx % 3) * 1.5, 9.2, 6, rot_deg=idx * 12), fill=ter["base"], stroke=ter["stroke"], sw=1.35, role="contour"))
    # Flexible linkers to dCas9
    els.append(line(49.0, 44.0, 54.0, y_dna - 26.0, stroke=sec["shade"], sw=1.1, dash="2.5 1.8"))
    els.append(line(82.0, 41.0, 74.0, y_dna - 26.0, stroke=ter["shade"], sw=1.1, dash="2.5 1.8"))

    # Deposited 5mC methylated CpG lollipops (filled dark circles) along promoter DNA
    n_me = 4 + (idx % 3)
    for k in range(n_me):
        mx = 42.0 + k * (44.0 / max(1, n_me - 1))
        els.extend(methyl_lollipop(mx, y_dna - 3.8, 7.5 + (k % 2) * 2.0, 2.3, sec["base"], sec["stroke"], up=True))

    # Silenced TSS T-bar (heritable transcriptional shutdown)
    els.append(path(f"M 90 {fmt(y_dna - 4)} L 90 {fmt(y_dna - 15)} L 103 {fmt(y_dna - 15)}", fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
    els.append(line(103.0, y_dna - 18.5, 103.0, y_dna - 11.5, stroke=ter["stroke"], sw=1.5, role="contour"))
    return els


# --- 20. CRISPRon (dCas9-TET1) Demethylation & Epigenetic Reactivation -----
def arch_20_crispron_activation(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "tet1_ms2")  # tet1_ms2, suntag_tet1, direct_tet1, demeth_wave
    y_dna = 80.0 + ((idx % 4) - 1.5) * 1.4

    # Open euchromatin B-DNA with widely spaced nucleosomes
    els.extend(bdna_helix(18.0, y_dna, 110.0, y_dna, 4.0, 2.7 + (idx % 3) * 0.2, p, phase0_deg=idx * 25, n_rungs=10, sw=1.3))
    els.extend(nucleosome_cylinder(26.0, y_dna + 12.0, 7.8, 4.8, PALETTES["lab_graphite"], p))
    els.extend(nucleosome_cylinder(102.0, y_dna + 12.0, 7.8, 4.8, PALETTES["lab_graphite"], p))

    # dCas9 anchored on promoter
    els.extend(bilobed_cas_shell(58.0, y_dna - 18.0, 18.5 + (idx % 3) * 0.7, 13.0, p, cleft_depth=0.2))

    # TET1 catalytic dioxygenase dome oxidizing 5mC -> 5hmC -> unmethylated C
    els.append(ellipse(38.0, 35.0 + (idx % 3) * 1.5, 11.2, 7.8, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(line(46.0, 42.0, 51.0, y_dna - 26.0, stroke=sec["shade"], sw=1.1, dash="2.5 1.8"))

    # Erased / unmethylated CpG lollipops (hollow white circles)
    n_cpg = 4 + (idx % 3)
    for k in range(n_cpg):
        mx = 42.0 + k * (34.0 / max(1, n_cpg - 1))
        els.extend(methyl_lollipop(mx, y_dna - 3.8, 7.5 + (k % 2) * 1.8, 2.3, WHITE_LUMEN, sec["stroke"], up=True))

    # Transactivator recruitment module (MS2-p65-Rta or SunTag)
    if mode == "suntag_tet1":
        # SunTag peptide tail recruiting multiple TET1/VP64 beads
        els.append(path(f"M 74 {fmt(y_dna - 22)} Q 88 46 96 28", fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
        for k in range(3):
            els.append(circle(80.0 + k * 7.5, 48.0 - k * 8.5, 4.4, fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
    else:
        # MS2 hairpin recruiting p65-Rta transactivator dimer
        els.append(path(stem_loop_path(74.0, y_dna - 26.0, 14.0 + (idx % 3) * 1.5, 2.4, 4.4, up=True), fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
        els.append(circle(85.0, 36.0 + (idx % 3) * 1.5, 6.2, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))

    # Reactivated transcription start arrow + nascent mRNA squiggle!
    els.append(path(f"M 86 {fmt(y_dna - 4)} L 86 {fmt(y_dna - 16)} L 103 {fmt(y_dna - 16)}", fill="none", stroke=ter["stroke"], sw=1.4, role="contour"))
    els.append(cut_triangle(104.5, y_dna - 16.0, "right", 3.2, ter["base"], ter["stroke"]))
    els.append(wavy_rna(88.0, y_dna - 24.0, 108.0, y_dna - 29.0, 2.4, 2.5, sec["stroke"], phase=idx * 0.4, sw=1.2))
    return els


# --- 21. Histone Writers & Erasers (dCas9-p300, LSD1, HDAC3, PRDM9) --------
def arch_21_histone_writers_erasers(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "p300_ac")  # p300_ac, lsd1_erase, prdm9_me, hdac_erase
    cx, cy = 64.0, 76.0 + ((idx % 4) - 1.5) * 1.4

    # Flanking enhancer/promoter B-DNA entering and exiting central nucleosome
    els.extend(bdna_helix(18.0, cy + 4.0, cx - 18.0, cy + 2.0, 3.6, 1.2 + (idx % 3) * 0.15, p, phase0_deg=idx * 23, n_rungs=4, sw=1.3))
    els.extend(bdna_helix(cx + 18.0, cy + 2.0, 110.0, cy + 4.0, 3.6, 1.2 + (idx % 3) * 0.15, p, phase0_deg=idx * 23 + 45, n_rungs=4, sw=1.3))

    # Central Histone Octamer Core (large detailed nucleosome)
    els.extend(nucleosome_cylinder(cx, cy, 18.5 + (idx % 3) * 0.8, 12.0, PALETTES["lab_graphite"], p))

    # Protruding N-terminal H3 / H4 histone tails curving upward with epigenetic PTM marks
    tail_offsets = (-15.0, -5.0, 6.0, 16.0)
    for k, dx in enumerate(tail_offsets):
        tx0, ty0 = cx + dx, cy - 10.5
        tx1, ty1 = cx + dx * 1.35, cy - 26.0 - (k % 2) * 3.5 - (idx % 3) * 1.0
        els.append(path(f"M {fmt(tx0)} {fmt(ty0)} Q {fmt(tx0 + dx * 0.25)} {fmt(ty0 - 9.0)} {fmt(tx1)} {fmt(ty1)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        if mode == "p300_ac":
            # Acetylation (H3K27ac) bright pentagon/triangle marks
            els.append(polygon(regular_polygon_pts(tx1, ty1, 3.4, 3, rot_deg=-90), fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
        elif mode == "prdm9_me":
            # Trimethylation (H3K4me3) diamond marks
            els.append(polygon([(tx1, ty1 - 3.6), (tx1 + 3.4, ty1), (tx1, ty1 + 3.6), (tx1 - 3.4, ty1)], fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
        else:
            # Erased mark (hollow ring or detached falling dot)
            els.append(circle(tx1, ty1, 2.8, fill=WHITE_LUMEN if k % 2 == 0 else sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))

    # Hovering dCas9-epigenetic effector domain (HAT / KDM / HDAC / HMT)
    eff_x = 38.0 if (idx % 2 == 0) else 90.0
    els.append(ellipse(eff_x, 30.0 + (idx % 3) * 1.5, 13.0, 8.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(circle(eff_x + (8.0 if eff_x < 64 else -8.0), 34.0, 5.5, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
    els.extend(arrow_seg(eff_x + (13.0 if eff_x < 64 else -13.0), 36.0, cx + (-8.0 if eff_x < 64 else 8.0), cy - 28.0, sec["stroke"], sw=1.15, head=3.3, dash="3 2" if "erase" in mode else None))
    return els


# --- 22. CRISPRa / CRISPRi Multimodal Scaffolds (VPR, SAM, SunTag, KRAB) ---
def arch_22_crispra_crispri_scaffolds(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "vpr")  # vpr, sam_ms2, suntag, crispri_block
    y_dna = 84.0 + ((idx % 4) - 1.5) * 1.2

    # Promoter B-DNA track
    els.extend(bdna_helix(18.0, y_dna, 110.0, y_dna, 3.8, 2.8 + (idx % 3) * 0.2, p, phase0_deg=idx * 27, n_rungs=10, sw=1.3))

    # dCas9 core seated on promoter
    els.extend(bilobed_cas_shell(48.0, y_dna - 16.0, 17.5 + (idx % 3) * 0.7, 12.5, p, cleft_depth=0.22))

    if mode == "vpr":
        # Tandem tripartite VP64 - p65 - Rta activation beads fanning rightward
        for k, col in enumerate((sec, ter, sec)):
            bx = 68.0 + k * 12.5
            by = 46.0 - k * 7.5 + (idx % 3) * 1.4
            els.append(circle(bx, by, 6.2 + (k % 2) * 0.6, fill=col["base"], stroke=col["stroke"], sw=1.25, role="contour"))
            if k > 0:
                els.append(line(bx - 12.5, by + 7.5, bx - 6.0, by + 3.0, stroke=p["shade"], sw=1.15))
        els.append(line(62.0, y_dna - 22.0, 65.0, 51.0, stroke=p["shade"], sw=1.15))
    elif mode == "sam_ms2":
        # Dual MS2 aptamer stem-loops protruding from sgRNA recruiting MCP-p65-HSF1 dimers
        for k, hx in enumerate((42.0, 58.0)):
            els.append(path(stem_loop_path(hx, y_dna - 26.0, 16.0 + k * 3.0 + (idx % 3) * 1.4, 2.4, 4.4, up=True), fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
            els.append(ellipse(hx, y_dna - 46.0 - k * 3.0, 7.2, 4.6, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
    elif mode == "suntag":
        # Flexible GCN4 peptide epitope tail recruiting 4 scFv-effector copies
        els.append(path(f"M 60 {fmt(y_dna - 24)} C 74 48 64 32 88 24", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        for k in range(4):
            sx = 65.0 + k * 8.5
            sy = 54.0 - k * 8.5 + (idx % 3) * 1.0
            els.append(circle(sx, sy, 4.4, fill=sec["base"] if k % 2 == 0 else ter["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
    else:
        # CRISPRi steric / ZIM3-KRAB-MeCP2 blockade of RNA Pol II
        els.append(polygon(regular_polygon_pts(74.0, y_dna - 24.0, 9.0 + (idx % 3) * 0.6, 6), fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(96.0, y_dna - 15.0, 9.5, 7.5, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(83.0, y_dna - 20.0, 86.0, y_dna - 18.0, sec["stroke"], sw=1.3, head=4.0, inhib=True))

    # TSS transcriptional output arrow (active wave vs inhibited T-bar)
    if mode != "crispri_block":
        els.append(path(f"M 84 {fmt(y_dna - 4)} L 84 {fmt(y_dna - 16)} L 104 {fmt(y_dna - 16)}", fill="none", stroke=ter["stroke"], sw=1.45, role="contour"))
        els.append(cut_triangle(105.5, y_dna - 16.0, "right", 3.3, ter["base"], ter["stroke"]))
    else:
        els.append(path(f"M 86 {fmt(y_dna - 4)} L 86 {fmt(y_dna - 10)} L 98 {fmt(y_dna - 10)}", fill="none", stroke=sec["stroke"], sw=1.3, role="detail", dash="2 2"))
    return els


# --- 23. Programmable 3D Chromatin Looping & CTCF/Enhancer Engineering -----
def arch_23_chromatin_looping_3d(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "cloud9")  # cloud9, opto_ladl, cohesin_ctcf, lamina_go
    y_base = 88.0 + ((idx % 3) - 1) * 1.5
    loop_h = 46.0 + (idx % 4) * 2.5

    # Flanking genomic B-DNA entering & leaving chromatin loop anchor
    els.extend(bdna_helix(18.0, y_base, 44.0, y_base, 3.6, 1.1 + (idx % 3) * 0.14, p, phase0_deg=idx * 19, n_rungs=4, sw=1.25))
    els.extend(bdna_helix(84.0, y_base, 110.0, y_base, 3.6, 1.1 + (idx % 3) * 0.14, p, phase0_deg=idx * 19 + 50, n_rungs=4, sw=1.25))

    # Large 3D extruded chromatin fiber loop arching upward
    els.append(path(
        f"M 44 {fmt(y_base)} C 22 {fmt(y_base - 18)} 26 {fmt(y_base - loop_h)} 64 {fmt(y_base - loop_h)} "
        f"C 102 {fmt(y_base - loop_h)} 106 {fmt(y_base - 18)} 84 {fmt(y_base)}",
        fill="none", stroke=p["stroke"], sw=1.6, role="contour",
    ))
    els.append(path(
        f"M 47 {fmt(y_base - 2)} C 28 {fmt(y_base - 17)} 31 {fmt(y_base - loop_h + 4)} 64 {fmt(y_base - loop_h + 4)} "
        f"C 97 {fmt(y_base - loop_h + 4)} 100 {fmt(y_base - 17)} 81 {fmt(y_base - 2)}",
        fill="none", stroke=p["base"], sw=1.05, role="detail", dash="3 2",
    ))

    # Nucleosome beads distributed around chromatin arch
    for bx, by in ((33.0, y_base - 26.0), (64.0, y_base - loop_h + 2.0), (95.0, y_base - 26.0)):
        els.append(ellipse(bx, by, 5.2, 3.8, fill=PALETTES["lab_graphite"]["base"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.05, role="detail"))

    # Anchor stem: dimerized dCas9 pair + enhancer/promoter contact bridge
    els.append(ellipse(50.0, y_base - 6.0, 8.2, 6.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    els.append(ellipse(78.0, y_base - 6.0, 8.2, 6.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))

    if mode == "cohesin_ctcf":
        # Cohesin tripartite ring clasping the loop neck + convergent CTCF arrows
        els.append(ellipse(64.0, y_base - 4.0, 12.0, 15.0, fill="none", stroke=ter["stroke"], sw=1.5, role="contour"))
        els.append(lox_triangle(46.0, y_base + 5.0, 6.0, 5.2, "right", sec["base"], sec["stroke"]))
        els.append(lox_triangle(82.0, y_base + 5.0, 6.0, 5.2, "left", sec["base"], sec["stroke"]))
    elif mode == "opto_ladl":
        # Blue-light CIBN/CRY2 optogenetic dimerizer starburst at anchor neck
        els.append(polygon(regular_polygon_pts(64.0, y_base - 6.0, 6.2, 8), fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(64.0, y_base - 24.0, 64.0, y_base - 14.0, sec["stroke"], sw=1.15, head=3.0))
    else:
        # CLOuD9 chemical dimerizer ligand (ABA / rapamycin) locking ABI1-PYL1 bridge
        els.append(polygon(regular_polygon_pts(64.0, y_base - 6.0, 5.5 + (idx % 3) * 0.5, 6), fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(line(58.0, y_base - 6.0, 70.0, y_base - 6.0, stroke=sec["stroke"], sw=1.35))
    return els


# --- 24. Homology-Directed Repair (HDR) with ssODN / dsDNA Donor -----------
def arch_24_hdr_template_knockin(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "ssodn")  # ssodn, dsdna_donor, aav6_donor, dnapki_boost
    y_top = 44.0 + ((idx % 4) - 1.5) * 1.4
    y_don = 82.0 + ((idx % 3) - 1) * 1.5
    gap_half = 14.0 + (idx % 4) * 1.4

    # Cleaved chromosomal B-DNA undergoing 5'->3' resection (exposed 3' ssDNA overhangs)
    els.extend(bdna_helix(18.0, y_top, 64.0 - gap_half - 10.0, y_top, 4.0, 1.15, p, phase0_deg=idx * 23, n_rungs=4, sw=1.3))
    els.extend(bdna_helix(64.0 + gap_half + 10.0, y_top, 110.0, y_top, 4.0, 1.15, p, phase0_deg=idx * 23 + 45, n_rungs=4, sw=1.3))
    # Resected 3' ssDNA tails curving downward to invade donor template (D-loop)
    els.append(path(
        f"M {fmt(64.0 - gap_half - 10.0)} {fmt(y_top + 4.0)} L {fmt(64.0 - gap_half)} {fmt(y_top + 4.0)} "
        f"Q {fmt(54.0)} {fmt(y_top + 22.0)} {fmt(50.0)} {fmt(y_don - 4.0)}",
        fill="none", stroke=p["stroke"], sw=1.45, role="contour",
    ))
    els.append(path(
        f"M {fmt(64.0 + gap_half + 10.0)} {fmt(y_top - 4.0)} L {fmt(64.0 + gap_half)} {fmt(y_top - 4.0)} "
        f"Q {fmt(74.0)} {fmt(y_top + 22.0)} {fmt(78.0)} {fmt(y_don - 4.0)}",
        fill="none", stroke=p["shade"], sw=1.45, role="contour",
    ))
    # RAD51 nucleoprotein filament beads coating invading ssDNA tail
    els.append(dot_batch([(46.0 + k * 2.8, y_top + 10.0 + k * 4.5) for k in range(4)], 1.65, ter["base"], ter["stroke"]))

    # Donor repair template: Left HA + Colored Insert Cassette + Right HA
    ha_w = 18.0 + (idx % 3) * 1.6
    ins_w = 24.0 + (idx % 4) * 1.8
    dx0 = 64.0 - ins_w * 0.5 - ha_w
    els.append(rect(dx0, y_don - 4.0, ha_w, 8.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(dx0 + ha_w, y_don - 5.2, ins_w, 10.4, rx=2.4, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(rect(dx0 + ha_w + ins_w, y_don - 4.0, ha_w, 8.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    if mode == "dsdna_donor":
        # Second strand of dsDNA donor with displaced D-loop arc below
        els.append(path(
            f"M {fmt(dx0)} {fmt(y_don + 7.5)} Q 64 {fmt(y_don + 19.0)} {fmt(dx0 + 2 * ha_w + ins_w)} {fmt(y_don + 7.5)}",
            fill="none", stroke=sec["shade"], sw=1.25, role="detail",
        ))
    elif mode == "aav6_donor":
        # T-shaped AAV6 ITR hairpins flanking ssDNA donor ends
        els.append(path(stem_loop_path(dx0 - 2.0, y_don, 7.0, 2.0, 3.2, up=True), fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))
        els.append(path(stem_loop_path(dx0 + 2 * ha_w + ins_w + 2.0, y_don, 7.0, 2.0, 3.2, up=True), fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))
    elif mode == "dnapki_boost":
        # Small-molecule DNA-PKcs inhibitor hexagon blocking NHEJ at top
        els.append(polygon(regular_polygon_pts(64.0, 23.0, 6.2, 6), fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(71.0, 23.0, 86.0, 23.0, ter["stroke"], sw=1.15, head=3.2, inhib=True))

    # Polymerase templated synthesis dashed extension arrow
    els.extend(arrow_seg(54.0, y_don - 10.5, 74.0, y_don - 10.5, sec["stroke"], sw=1.25, head=3.4, dash="3 2"))
    return els


# --- 25. NHEJ Error-Prone Ligation & HITI Targeted Insertion ---------------
def arch_25_nhej_indel_repair(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "ku_synapsis")  # ku_synapsis, indel_ins, indel_del, hiti_ki
    y_top = 46.0 + ((idx % 4) - 1.5) * 1.4
    y_bot = 86.0 + ((idx % 3) - 1) * 1.4

    # Upper panel: blunt DSB clasped by Ku70/Ku80 rings
    els.extend(bdna_helix(18.0, y_top, 52.0, y_top, 4.0, 1.35, p, phase0_deg=idx * 21, n_rungs=5, sw=1.3))
    els.extend(bdna_helix(76.0, y_top, 110.0, y_top, 4.0, 1.35, p, phase0_deg=idx * 21 + 50, n_rungs=5, sw=1.3))
    # Ku70/Ku80 toroidal clamps
    els.append(ellipse(54.5, y_top, 5.2, 10.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    els.append(ellipse(73.5, y_top, 5.2, 10.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
    # DNA-PKcs / Lig4-XRCC4 synaptic bridge
    els.append(rect(55.5, y_top - 18.0, 17.0, 8.5, rx=3.2, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))

    els.extend(arrow_seg(64.0, y_top + 12.5, 64.0, y_bot - 12.0, p["stroke"], sw=1.25, head=3.6))

    # Lower panel: NHEJ outcome (indel insertion / deletion scar / HITI directional cassette)
    els.extend(bdna_helix(18.0, y_bot, 48.0, y_bot, 3.8, 1.2, p, phase0_deg=idx * 17, n_rungs=4, sw=1.3))
    els.extend(bdna_helix(80.0, y_bot, 110.0, y_bot, 3.8, 1.2, p, phase0_deg=idx * 17 + 40, n_rungs=4, sw=1.3))

    if mode == "hiti_ki":
        # HITI reverse-orientation donor insertion with destroyed PAM scars
        els.append(rect(49.0, y_bot - 6.5, 30.0, 13.0, rx=2.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.35, role="contour"))
        els.append(lox_triangle(64.0, y_bot, 8.0, 6.5, "right", ter["base"], ter["stroke"]))
        els.append(circle(49.0, y_bot, 2.4, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
        els.append(circle(79.0, y_bot, 2.4, fill=sec["base"], stroke=sec["stroke"], sw=0.95, role="detail"))
    elif mode == "indel_del":
        # Jagged deletion scar pinching duplex inward
        els.append(path(
            f"M 48 {fmt(y_bot - 4)} L 60 {fmt(y_bot - 1.5)} L 64 {fmt(y_bot - 6)} L 68 {fmt(y_bot - 1.5)} L 80 {fmt(y_bot - 4)} "
            f"M 48 {fmt(y_bot + 4)} L 60 {fmt(y_bot + 1.5)} L 64 {fmt(y_bot + 6)} L 68 {fmt(y_bot + 1.5)} L 80 {fmt(y_bot + 4)}",
            fill="none", stroke=sec["stroke"], sw=1.4, role="contour",
        ))
    else:
        # Frameshift +1/+N insertion bulge block
        ins_w = 10.0 + (idx % 4) * 2.5
        els.append(line(48.0, y_bot - 3.8, 80.0, y_bot - 3.8, stroke=p["stroke"], sw=1.35))
        els.append(line(48.0, y_bot + 3.8, 80.0, y_bot + 3.8, stroke=p["shade"], sw=1.35))
        els.append(rect(64.0 - ins_w * 0.5, y_bot - 5.2, ins_w, 10.4, rx=2.2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    return els


# --- 26. MMEJ (Alt-EJ / PolQ) & SSA Microhomology-Mediated Repair ----------
def arch_26_mmej_ssa_repair(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "polq_mmej")  # polq_mmej, pitch_ki, ssa_rad52, polqi_block
    y_mid = 54.0 + ((idx % 4) - 1.5) * 1.4
    mh_w = 14.0 + (idx % 4) * 1.6

    # Flanking B-DNA strands approaching resected microhomology overlap
    els.extend(bdna_helix(18.0, y_mid - 6.0, 44.0, y_mid - 6.0, 3.4, 1.15, p, phase0_deg=idx * 23, n_rungs=4, sw=1.25))
    els.extend(bdna_helix(84.0, y_mid + 6.0, 110.0, y_mid + 6.0, 3.4, 1.15, p, phase0_deg=idx * 23 + 45, n_rungs=4, sw=1.25))

    # Annealed microhomology (MH) blocks in register at center
    els.append(rect(64.0 - mh_w * 0.5, y_mid - 9.2, mh_w, 6.4, rx=1.8, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.append(rect(64.0 - mh_w * 0.5, y_mid + 2.8, mh_w, 6.4, rx=1.8, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
    els.append(base_pair_rungs_path(64.0 - mh_w * 0.5 + 1.5, 64.0 + mh_w * 0.5 - 1.5, y_mid - 2.6, y_mid + 2.6, 4 + (idx % 3), sec["stroke"], sw=1.0))

    # Non-homologous 3' flaps being trimmed off by XPF-ERCC1
    els.append(path(f"M {fmt(64.0 + mh_w * 0.5)} {fmt(y_mid - 6.0)} Q {fmt(76.0)} {fmt(y_mid - 17.0)} {fmt(84.0)} {fmt(y_mid - 19.0)}", fill="none", stroke=p["base"], sw=1.3, dash="3 1.5"))
    els.append(path(f"M {fmt(64.0 - mh_w * 0.5)} {fmt(y_mid + 6.0)} Q {fmt(52.0)} {fmt(y_mid + 17.0)} {fmt(44.0)} {fmt(y_mid + 19.0)}", fill="none", stroke=p["base"], sw=1.3, dash="3 1.5"))
    els.append(cut_triangle(64.0 + mh_w * 0.5 + 3.0, y_mid - 11.0, "down", 3.0, ter["base"], ter["stroke"]))
    els.append(cut_triangle(64.0 - mh_w * 0.5 - 3.0, y_mid + 11.0, "up", 3.0, ter["base"], ter["stroke"]))

    if mode == "ssa_rad52":
        # Heptameric RAD52 ring mediating long-repeat SSA annealing + resolved collapsed single-repeat deletion duplex
        els.append(dashed_circle(64.0, 26.0, 8.8 + (idx % 3) * 0.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.25))
        els.append(circle(64.0, 26.0, 3.6, fill=WHITE_LUMEN, stroke=ter["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(64.0, y_mid + 17.0, 64.0, 85.0, ter["stroke"], sw=1.2, head=3.2))
        els.append(rect(28.0, 88.0, 72.0, 10.0, rx=2.6, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(64.0 - mh_w * 0.65, 88.0, mh_w * 1.3, 10.0, rx=2.0, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="detail"))
    elif mode == "pitch_ki":
        # PITCh microhomology-flanked knock-in cassette below
        els.append(rect(34.0, 86.0, 60.0, 12.0, rx=3.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
        els.append(rect(34.0, 86.0, 10.0, 12.0, rx=2.0, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
        els.append(rect(84.0, 86.0, 10.0, 12.0, rx=2.0, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
    else:
        # PolQ (DNA Polymerase Theta) homodimer cradling the microhomology synapse
        els.append(ellipse(57.0, 27.0 + (idx % 3) * 1.2, 8.5, 6.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(71.0, 27.0 + (idx % 3) * 1.2, 8.5, 6.2, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        if mode == "polqi_block":
            els.extend(arrow_seg(92.0, 27.0, 81.0, 27.0, sec["stroke"], sw=1.25, head=3.5, inhib=True))
        # Predictable single-copy MH deletion outcome track at bottom
        els.append(rect(36.0, 89.0, 56.0, 9.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(57.0, 89.0, 14.0, 9.0, rx=1.8, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="detail"))
    return els


# --- 27. Safe-Harbor Locus Knock-In Cassettes (AAVS1, ROSA26, TRAC, CLYBL) -
def arch_27_safe_harbor_cassette(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "standard_ki")  # standard_ki, insulated, bicistronic_2a, tet_on, splice_trap
    y0 = 64.0 + ((idx % 5) - 2) * 2.0

    # Chromosomal locus flanking B-DNA
    els.extend(bdna_helix(18.0, y0, 30.0, y0, 3.8, 0.9, p, phase0_deg=idx * 23, n_rungs=3, sw=1.25))
    els.extend(bdna_helix(98.0, y0, 110.0, y0, 3.8, 0.9, p, phase0_deg=idx * 23 + 45, n_rungs=3, sw=1.25))
    # Continuous genomic backbone rail across cassette
    els.append(line(30.0, y0, 98.0, y0, stroke=p["stroke"], sw=1.45, role="contour"))

    # 5' and 3' Homology Arms (angled brackets / shaded blocks)
    els.append(rect(30.0, y0 - 5.5, 9.0, 11.0, rx=1.8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(89.0, y0 - 5.5, 9.0, 11.0, rx=1.8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Promoter bent arrow (or Splice Acceptor chevron for promoterless AAVS1 trap)
    if mode == "splice_trap":
        els.append(polygon([(42.0, y0 - 9.0), (48.0, y0), (42.0, y0 + 9.0)], fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
    else:
        els.append(path(f"M 43 {fmt(y0 - 5)} L 43 {fmt(y0 - 16)} L 53 {fmt(y0 - 16)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(cut_triangle(54.5, y0 - 16.0, "right", 2.9, sec["base"], sec["stroke"]))

    # Transgene ORF block(s)
    if mode == "bicistronic_2a":
        els.append(rect(48.0, y0 - 7.5, 16.0, 15.0, rx=2.4, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
        # 2A self-cleaving peptide diamond
        els.append(polygon([(66.5, y0 - 4.0), (69.5, y0), (66.5, y0 + 4.0), (63.5, y0)], fill=WHITE_LUMEN, stroke=ter["stroke"], sw=1.05, role="detail"))
        els.append(rect(70.5, y0 - 7.5, 13.0, 15.0, rx=2.4, fill=ter["base"], stroke=ter["stroke"], sw=1.3, role="contour"))
    else:
        orf_w = 24.0 + (idx % 4) * 2.2
        els.append(rect(49.0, y0 - 8.2, orf_w, 16.4, rx=2.8, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(rect(52.5, y0 - 3.6, orf_w - 7.0, 7.2, rx=1.5, fill=sec["tint"], stroke="none"))

    # Poly-A terminator octagon on right
    els.append(polygon(regular_polygon_pts(85.0, y0, 3.6, 8), fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))

    if mode == "insulated":
        # Flanking cHS4 chromatin insulator shields protecting against silencing
        els.append(rect(39.5, y0 - 14.0, 3.2, 28.0, rx=1.2, fill=ter["base"], stroke=ter["stroke"], sw=1.05, role="detail"))
        els.append(rect(85.5, y0 - 14.0, 3.2, 28.0, rx=1.2, fill=ter["base"], stroke=ter["stroke"], sw=1.05, role="detail"))
    elif mode == "tet_on":
        # TRE operator dots + rtTA transactivator hovering above
        els.append(dot_batch([(46.0 + k * 3.8, y0 - 24.0) for k in range(3)], 1.6, ter["base"], ter["stroke"]))
        els.append(ellipse(50.0, y0 - 34.0, 9.5, 5.2, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))

    # Chromosomal ideogram safe-harbor band bracket at top
    els.append(rect(28.0, 22.0 + (idx % 3) * 1.4, 72.0, 9.0, rx=4.2, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.2, role="contour"))
    band_x = 42.0 + (idx % 6) * 7.5
    els.append(rect(band_x, 22.0 + (idx % 3) * 1.4, 7.5, 9.0, rx=1.0, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    els.append(line(band_x + 3.7, 32.0, 64.0, y0 - 14.0, stroke=p["shade"], sw=1.0, dash="2.5 2"))

    # Active safe-harbor transcription readout below locus (balanced canvas centering)
    y_tx = clamp(y0 + 28.0, 88.0, 98.0)
    els.extend(arrow_seg(64.0, y0 + 11.5, 64.0, y_tx - 6.5, sec["stroke"], sw=1.15, head=3.0, dash="2.5 2"))
    els.append(wavy_rna(34.0, y_tx, 94.0, y_tx, 2.8, 2.6 + (idx % 4) * 0.4, sec["stroke"], phase=idx * 0.5, sw=1.35))
    els.append(circle(34.0, y_tx, 2.6, fill=ter["base"], stroke=ter["stroke"], sw=1.0, role="detail"))
    return els


# --- 28. Cell-Cycle Gated DSB Repair Outcome Fork (HDR vs NHEJ vs MMEJ) ----
def arch_28_repair_pathway_choice(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "triad")  # triad, s_g2_hdr, g1_nhej, geminin_degron
    # Left: DSB locus on vertical/horizontal B-DNA
    els.extend(bdna_helix(18.0, 44.0, 46.0, 44.0, 4.0, 1.35, p, phase0_deg=idx * 22, n_rungs=5, sw=1.3))
    els.append(cut_triangle(34.0, 38.5, "down", 3.3, sec["base"], sec["stroke"]))
    els.append(cut_triangle(34.0, 49.5, "up", 3.3, sec["base"], sec["stroke"]))

    # Cell-cycle wheel (G1 / S / G2 / M) at bottom-left
    cc_cx, cc_cy, cc_r = 34.0, 86.0, 16.0 + (idx % 3) * 0.8
    els.append(circle(cc_cx, cc_cy, cc_r, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=1.3, role="contour"))
    # Highlight active phase arc (S/G2 for HDR vs G1 for NHEJ)
    a0 = math.radians(-110 if mode == "g1_nhej" else 20)
    a1 = math.radians(30 if mode == "g1_nhej" else 160)
    els.append(path(
        f"M {fmt(cc_cx)} {fmt(cc_cy)} L {fmt(cc_cx + cc_r * math.cos(a0))} {fmt(cc_cy + cc_r * math.sin(a0))} "
        f"A {fmt(cc_r)} {fmt(cc_r)} 0 0 1 {fmt(cc_cx + cc_r * math.cos(a1))} {fmt(cc_cy + cc_r * math.sin(a1))} Z",
        fill=sec["base"] if mode != "g1_nhej" else ter["base"], stroke=p["stroke"], sw=1.1, role="detail",
    ))
    els.append(circle(cc_cx, cc_cy, 6.2, fill=WHITE_LUMEN, stroke=PALETTES["lab_graphite"]["stroke"], sw=1.0, role="detail"))

    # Branching arrows to 3 repair outcome bars on right (HDR, MMEJ, NHEJ)
    ys = (28.0, 62.0, 94.0)
    widths = (
        (34.0 + (idx % 4) * 3.0, 16.0 + (idx % 3) * 2.0, 14.0 + (idx % 3) * 2.0)
        if mode in ("s_g2_hdr", "geminin_degron")
        else (14.0 + (idx % 3) * 2.5, 22.0 + (idx % 4) * 2.5, 36.0 + (idx % 3) * 2.5)
    )
    cols = (sec, ter, PALETTES["lab_graphite"])
    for k in range(3):
        yk = ys[k]
        els.extend(arrow_seg(48.0, 44.0 + (k - 1) * 4.0, 62.0, yk, cols[k]["stroke"], sw=1.2, head=3.2))
        els.append(rect(64.0, yk - 7.5, 44.0, 15.0, rx=3.2, fill=WHITE_LUMEN, stroke=cols[k]["stroke"], sw=1.15, role="contour"))
        els.append(rect(65.5, yk - 6.0, clamp(widths[k], 10.0, 41.0), 12.0, rx=2.4, fill=cols[k]["base"], stroke=cols[k]["stroke"], sw=0.95, role="detail"))
    return els


# --- 29. Lipid Nanoparticle (LNP) mRNA / RNP Delivery + Bilayer Fusion -----
def arch_29_lnp_rnp_delivery(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "mrna_lnp")  # mrna_lnp, rnp_lnp, sort_targeted, endosomal_escape
    cx = 64.0 + ((idx % 5) - 2) * 1.6
    cy = 48.0 if mode != "endosomal_escape" else 56.0
    r_lnp = 23.0 + (idx % 4) * 1.1

    # Curved cellular / endosomal lipid bilayer at bottom (svg_kit.lipid_bilayer!)
    gap = [(55.0, 73.0)] if mode == "endosomal_escape" else ()
    els.extend(lipid_bilayer(18.0, 110.0, 95.0, 4.6, PALETTES["lab_graphite"], curve=-10.0 + (idx % 3) * 2.0, head_r=1.7, gap_ranges=gap, max_heads_per_leaflet=12))

    # Outer amphiphilic ionizable LNP cutaway sphere
    els.append(circle(cx, cy, r_lnp, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(cx, cy, r_lnp - 4.2, fill=WHITE_LUMEN, stroke=p["base"], sw=1.1, role="detail"))

    # PEG-lipid corona tufts (or GalNAc / antibody targeting ligands) around perimeter
    n_peg = 8 + (idx % 4)
    peg_cmds: List[str] = []
    tip_pts: List[Tuple[float, float]] = []
    for k in range(n_peg):
        th = 2.0 * math.pi * k / n_peg + idx * 0.15
        x0 = cx + r_lnp * math.cos(th)
        y0 = cy + r_lnp * math.sin(th)
        x1 = cx + (r_lnp + 5.2) * math.cos(th)
        y1 = cy + (r_lnp + 5.2) * math.sin(th)
        peg_cmds.append(f"M {fmt(clamp(x0))} {fmt(clamp(y0))} L {fmt(clamp(x1))} {fmt(clamp(y1))}")
        tip_pts.append((x1, y1))
    els.append(path(" ".join(peg_cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    if mode == "sort_targeted":
        # Targeting ligand heads (GalNAc / Fab / SORT charge dots)
        els.append(dot_batch(tip_pts, 1.85, ter["base"], ter["stroke"]))

    # Internal aqueous pockets holding cargo (Cas9/PE mRNA + sgRNA OR pre-assembled RNP)
    if mode == "rnp_lnp":
        for dx, dy in ((-7.5, -5.0), (7.5, -4.0), (0.0, 7.5)):
            els.append(ellipse(cx + dx, cy + dy, 6.2, 4.6, fill=sec["base"], stroke=sec["stroke"], sw=1.1, role="contour"))
    else:
        for dy in (-7.5, 0.5, 8.5):
            els.append(wavy_rna(cx - 12.5, cy + dy, cx + 12.5, cy + dy, 2.3, 2.4 + (idx % 3) * 0.3, sec["stroke"], phase=dy + idx, sw=1.3))

    if mode == "endosomal_escape":
        # Cargo escaping through disrupted endosomal membrane pore into cytosol
        els.extend(arrow_seg(cx, cy + r_lnp + 2.0, cx, 108.0, ter["stroke"], sw=1.35, head=3.8))
    return els


# --- 30. Engineered Virus-Like Particles (eVLP / Gag-Editor Fusion) --------
def arch_30_evlp_enveloped_vlp(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "v4_evlp")  # v4_evlp, pe_evlp, retargeted_scfv, send_peg10
    cx, cy = 64.0, 52.0 + ((idx % 4) - 1.5) * 1.1
    r_env = 22.0 + (idx % 3) * 1.0

    # Host target cell plasma membrane bilayer below (svg_kit.lipid_bilayer!)
    els.extend(lipid_bilayer(18.0, 110.0, 98.0, 4.2, PALETTES["lab_graphite"], curve=-6.0 + (idx % 3) * 1.8, head_r=1.6, max_heads_per_leaflet=12))

    # Double-ring viral lipid envelope
    els.append(circle(cx, cy, r_env, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(cx, cy, r_env - 3.6, fill=WHITE_LUMEN, stroke=p["base"], sw=1.05, role="detail"))

    # Surface envelope glycoprotein spikes (VSV-G / BaEV / Nipah-scFv trimers)
    n_sp = 8 + (idx % 3)
    stalk_cmds: List[str] = []
    head_pts: List[Tuple[float, float]] = []
    for k in range(n_sp):
        th = 2.0 * math.pi * k / n_sp + idx * 0.2
        x0, y0 = cx + r_env * math.cos(th), cy + r_env * math.sin(th)
        x1, y1 = cx + (r_env + 5.2) * math.cos(th), cy + (r_env + 5.2) * math.sin(th)
        stalk_cmds.append(f"M {fmt(clamp(x0))} {fmt(clamp(y0))} L {fmt(clamp(x1))} {fmt(clamp(y1))}")
        head_pts.append((x1, y1))
    els.append(path(" ".join(stalk_cmds), fill="none", stroke=ter["stroke"], sw=1.2, role="detail"))
    els.append(dot_batch(head_pts, 2.0 if mode == "retargeted_scfv" else 1.7, ter["base"], ter["stroke"]))

    # Inner Gag polyprotein ring (or PEG10 endogenous capsid) + tethered BE/PE RNP cargos (NO viral genome!)
    r_gag = r_env - 8.2
    els.append(dashed_circle(cx, cy, r_gag, fill="none", stroke=p["shade"], sw=1.25, dash="4 2.5"))
    n_cargo = 4 if mode != "pe_evlp" else 3
    for k in range(n_cargo):
        th = 2.0 * math.pi * k / n_cargo + 0.4 + idx * 0.15
        kx = cx + (r_gag - 4.8) * math.cos(th)
        ky = cy + (r_gag - 4.8) * math.sin(th)
        els.append(ellipse(kx, ky, 4.5, 3.4, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="contour"))
    # Central protease-cleaved mature RNP core
    els.append(circle(cx, cy, 4.2 + (idx % 3) * 0.5, fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="detail"))
    return els


# --- 31. AAV Serotype Capsid & Recombinant ssAAV / scAAV Genome ------------
def arch_31_aav_vector_capsid(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "ssaav")  # ssaav, scaav_hairpin, bbb_engineered, full_cutaway
    cx, cy = 64.0, 50.0 + ((idx % 5) - 2) * 1.1
    r_cap = 21.8 + (idx % 4) * 1.1
    rot_cap = -90.0 + (idx % 7) * 8.0

    # Crisp icosahedral AAV capsid (VP1/VP2/VP3 symmetry)
    els.extend(icosahedron_capsid(cx, cy, r_cap, p, rot_deg=rot_cap, inner_ratio=0.46 + (idx % 3) * 0.05))

    if mode == "bbb_engineered":
        # Peptide-insertion loops (e.g. PHP.eB / CAP-B10 / MyoAAV) decorating 3-fold protrusions
        vr_pts = regular_polygon_pts(cx, cy, r_cap + 3.2, 6, rot_deg=rot_cap)
        els.append(dot_batch(vr_pts, 2.0 + (idx % 3) * 0.35, ter["base"], ter["stroke"]))
    elif mode == "full_cutaway":
        # Internal genome coil visible through icosahedral cutaway window
        els.append(circle(cx, cy, r_cap * 0.48, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(wavy_rna(cx - 8.5, cy, cx + 8.5, cy, 3.4, 2.0 + (idx % 3) * 0.5, sec["stroke"], phase=idx * 0.7, sw=1.35))

    # Packaged ITR-flanked recombinant genome schematic below capsid
    y_gen = 93.0 + ((idx % 5) - 2) * 1.4
    # T-shaped inverted terminal repeats (5' ITR & 3' ITR)
    for ix in (24.0, 104.0):
        els.append(path(f"M {fmt(ix)} {fmt(y_gen + 5)} L {fmt(ix)} {fmt(y_gen - 5)} M {fmt(ix - 3.5)} {fmt(y_gen - 5)} L {fmt(ix + 3.5)} {fmt(y_gen - 5)}", fill="none", stroke=ter["stroke"], sw=1.4, role="contour"))
    els.append(line(24.0, y_gen, 104.0, y_gen, stroke=sec["stroke"], sw=1.45, role="contour"))

    if mode == "scaav_hairpin":
        # Self-complementary scAAV double-stranded fold-back hairpin
        els.append(line(24.0, y_gen + 4.5, 100.0, y_gen + 4.5, stroke=sec["shade"], sw=1.35, role="contour"))
        els.append(path(f"M 100 {fmt(y_gen)} A 2.25 2.25 0 0 1 100 {fmt(y_gen + 4.5)}", fill="none", stroke=sec["stroke"], sw=1.35))
        els.append(rect(38.0 + (idx % 4) * 3.0, y_gen - 3.5, 42.0 - (idx % 3) * 3.5, 11.5, rx=2.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
    else:
        # ssAAV promoter + transgene + polyA blocks
        prom_w = 12.0 + (idx % 3) * 2.5
        els.append(rect(33.0, y_gen - 4.2, prom_w, 8.4, rx=1.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.1, role="detail"))
        els.append(rect(36.0 + prom_w, y_gen - 5.2, 28.0 + (idx % 5) * 2.5, 10.4, rx=2.2, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(circle(92.0 + (idx % 3) * 1.5, y_gen, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


# --- 32. Split-Intein Dual-AAV Reconstitution (Npu DnaE / Cfa / gp41-1) ----
def arch_32_split_intein_dual_aav(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "pe_dual")  # pe_dual, be_dual, triple_aav, trans_splice_rna
    y_cap = 32.0 + ((idx % 5) - 2) * 1.5
    r_c = 12.5 + (idx % 4) * 0.9

    # Left AAV-N & Right AAV-C icosahedral capsids
    els.extend(icosahedron_capsid(35.0, y_cap, r_c, p, rot_deg=-90.0 + idx * 11.0))
    els.extend(icosahedron_capsid(93.0, y_cap, r_c, sec, rot_deg=-90.0 - idx * 11.0))
    if mode == "triple_aav":
        els.extend(icosahedron_capsid(64.0, y_cap - 3.0, r_c * 0.82, ter, rot_deg=-90.0 + idx * 9.0))

    # Converging arrows from dual AAVs to split-intein trans-splicing synapse
    els.extend(arrow_seg(41.0, y_cap + r_c + 2.0, 52.0, 61.0, p["stroke"], sw=1.2, head=3.2))
    els.extend(arrow_seg(87.0, y_cap + r_c + 2.0, 76.0, 61.0, sec["stroke"], sw=1.2, head=3.2))

    # N-extein + Intein-N docking with Intein-C + C-extein (varying split site ratio across variants)
    y_sp = 68.0 + ((idx % 5) - 2) * 1.4
    split_x = 64.0 + ((idx % 5) - 2) * 4.0
    els.append(rect(20.0, y_sp - 6.0, split_x - 36.0, 12.0, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(rect(split_x + 16.0, y_sp - 6.0, 108.0 - (split_x + 16.0), 12.0, rx=4.0, fill=sec["base"], stroke=sec["stroke"], sw=1.3, role="contour"))
    # Split-intein N/C interlocking semicircular lobes at split junction
    els.append(path(f"M {fmt(split_x - 16.0)} {fmt(y_sp - 6)} L {fmt(split_x - 2.0)} {fmt(y_sp - 6)} A 6 6 0 0 1 {fmt(split_x - 2.0)} {fmt(y_sp + 6)} L {fmt(split_x - 16.0)} {fmt(y_sp + 6)} Z", fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
    els.append(path(f"M {fmt(split_x + 16.0)} {fmt(y_sp - 6)} L {fmt(split_x + 2.0)} {fmt(y_sp - 6)} A 6 6 0 0 0 {fmt(split_x + 2.0)} {fmt(y_sp + 6)} L {fmt(split_x + 16.0)} {fmt(y_sp + 6)} Z", fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))

    # Reconstituted full-length oversized editor below + excised intein lariat ring
    els.extend(arrow_seg(split_x, y_sp + 8.5, split_x, 88.0, p["stroke"], sw=1.2, head=3.3))
    els.append(rect(26.0, 91.0, split_x - 26.0, 11.5, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(rect(split_x, 91.0, 102.0 - split_x, 11.5, rx=4.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.3, role="contour"))
    # Excised intein ring floating off right
    els.append(dashed_circle(clamp(96.0 + ((idx % 3) - 1) * 3.0), 80.0 + (idx % 3) * 2.0, 5.4 + (idx % 3) * 0.8, fill=ter["tint"], stroke=ter["stroke"], sw=1.05))
    return els


# --- 33. Lentiviral & Integrase-Deficient Lentivirus (IDLV) Delivery -------
def arch_33_lentivirus_idlv(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "sin_lenti")  # sin_lenti, idlv_episome, provirus_cassette, crop_seq
    cx, cy = 64.0, 50.0 + ((idx % 4) - 1.5) * 1.1
    r_env = 22.5 + (idx % 3) * 1.0

    # Enveloped pleomorphic lentivirion
    els.append(circle(cx, cy, r_env, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(cx, cy, r_env - 3.5, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0, role="detail"))

    # Trimeric envelope glycoprotein spikes (VSV-G / BaEV / RD114)
    n_sp = 10 + (idx % 3)
    pts: List[Tuple[float, float]] = []
    cmds: List[str] = []
    for k in range(n_sp):
        th = 2.0 * math.pi * k / n_sp + idx * 0.14
        x0, y0 = cx + r_env * math.cos(th), cy + r_env * math.sin(th)
        x1, y1 = cx + (r_env + 4.8) * math.cos(th), cy + (r_env + 4.8) * math.sin(th)
        cmds.append(f"M {fmt(clamp(x0))} {fmt(clamp(y0))} L {fmt(clamp(x1))} {fmt(clamp(y1))}")
        pts.append((x1, y1))
    els.append(path(" ".join(cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    els.append(dot_batch(pts, 1.75, sec["base"], sec["stroke"]))

    # Signature conical p24 capsid core enclosing diploid ssRNA genome
    els.append(polygon(
        [(cx - 9.0, cy - 11.0), (cx + 9.0, cy - 11.0), (cx + 4.5, cy + 12.0), (cx - 4.5, cy + 12.0)],
        fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour",
    ))
    els.append(wavy_rna(cx - 2.4, cy - 8.0, cx - 1.5, cy + 8.5, 1.5, 2.2, WHITE_LUMEN, phase=idx, sw=1.15))
    els.append(wavy_rna(cx + 2.4, cy - 8.0, cx + 1.5, cy + 8.5, 1.5, 2.2, ter["tint"], phase=idx + 1.5, sw=1.15))

    # Bottom genomic fate: IDLV non-integrating circular episome vs integrated SIN provirus
    if mode == "idlv_episome":
        els.append(circle(64.0, 94.0, 12.0, fill="none", stroke=ter["stroke"], sw=1.5, role="contour"))
        els.append(dashed_circle(64.0, 94.0, 8.8, fill="none", stroke=ter["base"], sw=1.1, dash="3 2"))
        els.append(circle(75.0, 89.0, 2.8, fill=sec["base"], stroke=sec["stroke"], sw=1.0, role="detail"))
    else:
        # Integrated LTR -- U6-sgRNA -- EF1a-Cas9 -- LTR provirus on host B-DNA
        y_pr = 94.0
        els.extend(bdna_helix(18.0, y_pr, 30.0, y_pr, 3.2, 0.85, p, phase0_deg=idx * 20, n_rungs=3, sw=1.2))
        els.extend(bdna_helix(98.0, y_pr, 110.0, y_pr, 3.2, 0.85, p, phase0_deg=idx * 20 + 40, n_rungs=3, sw=1.2))
        els.append(rect(30.0, y_pr - 5.0, 8.0, 10.0, rx=1.4, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(rect(90.0, y_pr - 5.0, 8.0, 10.0, rx=1.4, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(rect(40.0, y_pr - 5.0, 16.0, 10.0, rx=2.0, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.append(rect(59.0, y_pr - 5.0, 29.0, 10.0, rx=2.0, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
    return els


# --- 34. Electroporation, Nucleofection, Cell-Squeezing & Peptide RNP ------
def arch_34_nonviral_rnp_delivery(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "electroporation")  # electroporation, cell_squeeze, cpp_peptide, nanoclew
    y_mem = 64.0 + ((idx % 4) - 1.5) * 1.6
    pore_hw = 10.5 + (idx % 3) * 1.4

    # Plasma membrane lipid bilayer with reversible transient electropore / entry gap (svg_kit.lipid_bilayer!)
    els.extend(lipid_bilayer(18.0, 110.0, y_mem, 4.8, PALETTES["lab_graphite"], curve=(idx % 3 - 1) * 4.0, head_r=1.7, gap_ranges=[(64.0 - pore_hw, 64.0 + pore_hw)], max_heads_per_leaflet=12))

    # Pre-assembled Cas9-RNP / PE-RNP complex passing through membrane pore
    els.extend(bilobed_cas_shell(64.0, y_mem - 16.0 if mode != "cpp_peptide" else y_mem - 4.0, 14.0 + (idx % 3) * 0.7, 10.5, p, cleft_depth=0.22))
    els.append(wavy_rna(56.0, y_mem - 16.0 if mode != "cpp_peptide" else y_mem - 4.0, 72.0, y_mem - 16.0 if mode != "cpp_peptide" else y_mem - 4.0, 2.2, 2.0, sec["stroke"], phase=idx, sw=1.25))

    if mode == "electroporation":
        # Parallel electric-field pulse brackets (+ / - electrodes) + lightning bolt
        els.append(rect(18.0, 24.0, 5.5, 22.0, rx=1.8, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.append(rect(104.5, 24.0, 5.5, 22.0, rx=1.8, fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(path("M 31 27 L 26 35 L 31 35 L 27 43", fill="none", stroke=ter["stroke"], sw=1.4, role="contour"))
        els.append(path("M 97 27 L 102 35 L 97 35 L 101 43", fill="none", stroke=sec["stroke"], sw=1.4, role="contour"))
    elif mode == "cell_squeeze":
        # Microfluidic constriction walls pinching membrane laterally
        els.append(polygon([(18.0, 22.0), (42.0, 36.0), (18.0, 50.0)], fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(110.0, 22.0), (86.0, 36.0), (110.0, 50.0)], fill=ter["tint"], stroke=ter["stroke"], sw=1.25, role="contour"))
    elif mode == "cpp_peptide":
        # Amphiphilic cell-penetrating peptide (PERC/TAT) alpha-helical rods flanking RNP
        els.append(wavy_rna(42.0, y_mem - 26.0, 54.0, y_mem - 12.0, 2.5, 2.8, ter["stroke"], sw=1.35))
        els.append(wavy_rna(86.0, y_mem - 26.0, 74.0, y_mem - 12.0, 2.5, 2.8, ter["stroke"], sw=1.35))
    else:
        # DNA nanoclew / polymeric nanoparticle shell
        els.append(dashed_circle(64.0, y_mem - 16.0, 19.0, fill="none", stroke=ter["stroke"], sw=1.3, dash="4 2"))

    # Cytosolic entry trajectory arrow & intracellular RNP delivery
    els.extend(arrow_seg(64.0, y_mem + 2.0, 64.0, 102.0, sec["stroke"], sw=1.35, head=3.8))
    els.append(circle(64.0, 106.0, 4.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.1, role="detail"))
    return els


# --- 35. Cre-LoxP Conditional Alleles (Floxed Exon, LSL STOP, FLEx/DIO) ----
def arch_35_cre_loxp_conditional(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "floxed_ko")  # floxed_ko, lsl_stop, flex_dio, brainbow
    y_top = 40.0 + ((idx % 3) - 1) * 1.5
    y_bot = 88.0 + ((idx % 3) - 1) * 1.5

    # Upper allele: flanking B-DNA + LoxP triangles + target exon / STOP / inverted ORF
    els.extend(bdna_helix(18.0, y_top, 34.0, y_top, 3.6, 0.95, p, phase0_deg=idx * 23, n_rungs=3, sw=1.25))
    els.extend(bdna_helix(94.0, y_top, 110.0, y_top, 3.6, 0.95, p, phase0_deg=idx * 23 + 45, n_rungs=3, sw=1.25))
    els.append(line(34.0, y_top, 94.0, y_top, stroke=p["stroke"], sw=1.4, role="contour"))

    dir_r = "left" if mode == "flex_dio" else "right"
    els.append(lox_triangle(40.0, y_top, 8.2, 10.5, "right", sec["base"], sec["stroke"]))
    els.append(lox_triangle(88.0, y_top, 8.2, 10.5, dir_r, sec["base"], sec["stroke"]))
    if mode == "flex_dio":
        # Heterospecific Lox2272 inner triangles (FLEx / DIO switch)
        els.append(lox_triangle(48.5, y_top, 6.8, 8.5, "right", ter["base"], ter["stroke"]))
        els.append(lox_triangle(79.5, y_top, 6.8, 8.5, "left", ter["base"], ter["stroke"]))

    # Central floxed exon / STOP octagon / inverted gene block
    if mode == "lsl_stop":
        els.append(polygon(regular_polygon_pts(64.0, y_top, 8.5 + (idx % 3) * 0.5, 8), fill=ter["base"], stroke=ter["stroke"], sw=1.3, role="contour"))
    else:
        ew = 22.0 + (idx % 4) * 1.6 if mode != "flex_dio" else 18.0
        els.append(rect(64.0 - ew * 0.5, y_top - 6.8, ew, 13.6, rx=2.4, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        if mode == "flex_dio":
            els.extend(arrow_seg(64.0 + 6.0, y_top, 64.0 - 6.0, y_top, WHITE_LUMEN, sw=1.25, head=3.0))

    # Cre recombinase transition arrow + Cre tetramer badge
    els.extend(arrow_seg(64.0, y_top + 11.5, 64.0, y_bot - 13.0, sec["stroke"], sw=1.3, head=3.6))
    els.append(circle(79.0, 64.0, 6.5 + (idx % 3) * 0.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))

    # Lower recombined allele outcome
    els.extend(bdna_helix(18.0, y_bot, 44.0, y_bot, 3.6, 1.1, p, phase0_deg=idx * 17, n_rungs=4, sw=1.25))
    els.extend(bdna_helix(84.0, y_bot, 110.0, y_bot, 3.6, 1.1, p, phase0_deg=idx * 17 + 45, n_rungs=4, sw=1.25))
    els.append(line(44.0, y_bot, 84.0, y_bot, stroke=p["stroke"], sw=1.4, role="contour"))
    if mode == "flex_dio":
        # Inverted sense-orientation active ORF
        els.append(rect(53.0, y_bot - 6.8, 22.0, 13.6, rx=2.4, fill=ter["base"], stroke=ter["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(58.0, y_bot, 70.0, y_bot, WHITE_LUMEN, sw=1.25, head=3.0))
        els.append(lox_triangle(47.0, y_bot, 6.5, 8.5, "right", sec["base"], sec["stroke"]))
        els.append(lox_triangle(81.0, y_bot, 6.5, 8.5, "left", ter["base"], ter["stroke"]))
    else:
        # Single LoxP scar remaining + excised circular episome floating right
        els.append(lox_triangle(64.0, y_bot, 8.5, 10.5, "right", sec["base"], sec["stroke"]))
        els.append(dashed_circle(97.0, 64.0, 8.5 + (idx % 3) * 0.6, fill=p["tint"], stroke=p["stroke"], sw=1.15))
    return els


# --- 36. Flp-FRT, Dre-Rox & Intersectional Multi-Recombinase Logic Gates ---
def arch_36_flp_frt_dre_orthog(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "and_gate")  # and_gate, flp_frt, dre_rox, rmce_exchange
    y_mid = 64.0 + ((idx % 4) - 1.5) * 1.5

    # Genomic locus B-DNA flanks
    els.extend(bdna_helix(18.0, y_mid, 30.0, y_mid, 3.6, 0.85, p, phase0_deg=idx * 21, n_rungs=3, sw=1.25))
    els.extend(bdna_helix(98.0, y_mid, 110.0, y_mid, 3.6, 0.85, p, phase0_deg=idx * 21 + 50, n_rungs=3, sw=1.25))
    els.append(line(30.0, y_mid, 98.0, y_mid, stroke=p["stroke"], sw=1.45, role="contour"))

    if mode == "and_gate":
        # Intersectional Cre + Flp AND gate: [LoxP - STOP1 - LoxP] + [FRT - STOP2 - FRT] -> Reporter
        els.append(lox_triangle(34.0, y_mid, 6.8, 9.5, "right", sec["base"], sec["stroke"]))
        els.append(rect(39.0, y_mid - 5.5, 11.0, 11.0, rx=2.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(lox_triangle(54.0, y_mid, 6.8, 9.5, "right", sec["base"], sec["stroke"]))
        # FRT diamond chevrons
        els.append(polygon([(61.0, y_mid - 5.5), (65.0, y_mid), (61.0, y_mid + 5.5), (58.5, y_mid)], fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="contour"))
        els.append(rect(67.0, y_mid - 5.5, 11.0, 11.0, rx=2.0, fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.append(polygon([(82.0, y_mid - 5.5), (86.0, y_mid), (82.0, y_mid + 5.5), (79.5, y_mid)], fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="contour"))
        els.append(rect(88.0, y_mid - 6.5, 9.5, 13.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Dual recombinase input badges top
        els.append(circle(44.5, 32.0 + (idx % 3) * 1.4, 7.5, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(circle(72.5, 32.0 + (idx % 3) * 1.4, 7.5, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(44.5, 41.0, 44.5, y_mid - 9.0, sec["stroke"], sw=1.15, head=3.0))
        els.extend(arrow_seg(72.5, 41.0, 72.5, y_mid - 9.0, ter["stroke"], sw=1.15, head=3.0))
    elif mode == "rmce_exchange":
        # RMCE heterospecific FRT / F3 cassette swap with circular donor above
        els.append(polygon([(36.0, y_mid - 6.0), (41.0, y_mid), (36.0, y_mid + 6.0), (33.0, y_mid)], fill=sec["base"], stroke=sec["stroke"], sw=1.15, role="contour"))
        els.append(polygon([(90.0, y_mid - 6.0), (95.0, y_mid), (90.0, y_mid + 6.0), (87.0, y_mid)], fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        els.append(rect(46.0, y_mid - 6.0, 36.0, 12.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(46.0, 26.0 + (idx % 3) * 1.4, 36.0, 12.0, rx=2.5, fill=ter["base"], stroke=ter["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(54.0, 40.0, 54.0, y_mid - 9.0, ter["stroke"], sw=1.2, head=3.2))
        els.extend(arrow_seg(74.0, y_mid - 9.0, 74.0, 40.0, p["stroke"], sw=1.2, head=3.2))
    else:
        # Flp-FRT (chevron) or Dre-Rox (pentagon) single orthogonal excision circuit
        sym_sides = 4 if mode == "flp_frt" else 5
        els.append(polygon(regular_polygon_pts(40.0, y_mid, 6.2, sym_sides, rot_deg=idx * 8), fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(polygon(regular_polygon_pts(88.0, y_mid, 6.2, sym_sides, rot_deg=idx * 8), fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
        els.append(rect(50.0, y_mid - 7.0, 28.0, 14.0, rx=2.6, fill=ter["tint"], stroke=ter["stroke"], sw=1.3, role="contour"))
        # Excision arc loop above
        els.append(path(f"M 40 {fmt(y_mid - 8)} Q 64 {fmt(26.0 + (idx % 4) * 2.0)} 88 {fmt(y_mid - 8)}", fill="none", stroke=sec["stroke"], sw=1.35, role="contour", dash="3.5 2"))
        els.append(circle(64.0, 34.0 + (idx % 3) * 1.5, 6.5, fill=sec["tint"], stroke=sec["stroke"], sw=1.2, role="contour"))

    # Output expression state indicator at bottom
    els.append(rect(42.0, 92.0, 44.0, 10.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(rect(44.0, 93.8, 16.0 + (idx % 5) * 5.0, 6.4, rx=2.2, fill=ter["base"], stroke=ter["stroke"], sw=0.95, role="detail"))
    return els


# --- 37. Off-Target Profiling Assays (GUIDE-seq / CHANGE-seq / CIRCLE-seq) -
def arch_37_guideseq_changeseq(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "guideseq_dsodn")  # guideseq_dsodn, changeseq_circ, alignment_track, discover_mre11

    if mode == "guideseq_dsodn":
        # GUIDE-seq: blunt dsODN tag inserting directly into cellular DSB on B-DNA + unidirectional PCR arrows
        y_dna = 64.0 + ((idx % 4) - 1.5) * 1.6
        els.extend(bdna_helix(18.0, y_dna, 48.0, y_dna, 4.0, 1.25, p, phase0_deg=idx * 23, n_rungs=4, sw=1.3))
        els.extend(bdna_helix(80.0, y_dna, 110.0, y_dna, 4.0, 1.25, p, phase0_deg=idx * 23 + 45, n_rungs=4, sw=1.3))
        # dsODN double-stranded oligodeoxynucleotide tag descending into DSB
        els.append(rect(52.0, 24.0 + (idx % 3) * 1.5, 24.0, 10.5, rx=2.4, fill=sec["base"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(64.0, 36.5, 64.0, y_dna - 9.0, sec["stroke"], sw=1.3, head=3.5))
        els.append(rect(50.0, y_dna - 5.2, 28.0, 10.4, rx=2.2, fill=sec["tint"], stroke=sec["stroke"], sw=1.35, role="contour"))
        els.append(base_pair_rungs_path(53.0, 75.0, y_dna - 4.4, y_dna + 4.4, 5 + (idx % 3), sec["stroke"], sw=0.95))
        # Flanking anchored-PCR primer arrows below
        els.extend(arrow_seg(58.0, y_dna + 16.0, 32.0, y_dna + 16.0, ter["stroke"], sw=1.3, head=3.4))
        els.extend(arrow_seg(70.0, y_dna + 23.0, 96.0, y_dna + 23.0, ter["stroke"], sw=1.3, head=3.4))
    elif mode == "changeseq_circ":
        # CHANGE-seq / CIRCLE-seq: circularized genomic DNA library cleaved in vitro -> linearized adapter reads
        r_lib = 15.5 + (idx % 7) * 0.65
        els.append(circle(41.0, 44.0, r_lib, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(41.0, 44.0, r_lib - 3.4, fill="none", stroke=p["base"], sw=1.05, role="detail"))
        els.append(cut_triangle(41.0 + r_lib - 1.0, 44.0, "left", 3.6, sec["base"], sec["stroke"]))
        els.extend(arrow_seg(62.0, 44.0, 76.0, 44.0, sec["stroke"], sw=1.3, head=3.4))
        # Linearized cleaved DNA with sequencing Y-adapters on right
        els.append(rect(79.0, 39.0, 23.0 + (idx % 4) * 0.9, 10.0, rx=2.0, fill=sec["tint"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.append(path("M 79 41 L 74 35 M 79 47 L 74 53 M 104 41 L 109 35 M 104 47 L 109 53", fill="none", stroke=ter["stroke"], sw=1.3, role="contour"))
        # Cleavage read pileup bars below (unique profile per idx)
        for k in range(5):
            bh = (24.0 + (idx % 5) * 1.4 if k == 0 else max(4.5, 19.0 - k * 3.1 + ((idx * 3 + k * 2) % 7) * 1.1))
            els.append(rect(24.0 + k * 16.5, 104.0 - bh, 11.5, bh, rx=1.8, fill=sec["base"] if k == 0 else p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    else:
        # Protospacer mismatch alignment matrix + horizontal read-count bars (GUIDE-seq / CHANGE-seq signature figure!)
        # Top reference protospacer bar
        els.append(rect(18.0, 22.0, 58.0, 8.5, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(78.0, 22.0, 30.0, 8.5, rx=1.8, fill=ter["base"], stroke=ter["stroke"], sw=1.15, role="contour"))
        # 5 off-target rows with distinct mismatch dot positions & decaying read bars
        n_rows = 5
        for r in range(n_rows):
            yr = 37.0 + r * 14.0
            els.append(rect(18.0, yr, 58.0, 8.2, rx=1.5, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
            # Mismatch dots (1 + r mismatches shifted by idx)
            mm_pts = [(22.0 + ((idx * 3 + r * 7 + m * 11) % 10) * 5.2, yr + 4.1) for m in range(min(4, r + 1))]
            els.append(dot_batch(mm_pts, 1.75, sec["base"], sec["stroke"]))
            # Read-count bar on right
            bw = max(5.0, 28.0 - r * 5.2 + ((idx + r) % 3) * 1.4)
            els.append(rect(78.0, yr + 0.6, bw, 7.0, rx=1.4, fill=ter["base"] if r == 0 else sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
    return els


# --- 38. Genome-Wide Off-Target Specificity & Editing Outcome Charts -------
def arch_38_offtarget_manhattan(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "manhattan")  # manhattan, circos_transloc, indel_hist, purity_matrix

    if mode == "circos_transloc":
        # Circular Circos ideogram ring + rare chromosomal translocation chords
        cx, cy, r_out, r_in = 64.0, 64.0, 42.0 - (idx % 5) * 0.4, 34.5 - (idx % 5) * 0.4
        els.append(circle(cx, cy, r_out, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, r_in, fill="none", stroke=p["base"], sw=1.15, role="detail"))
        els.append(dashed_circle(cx, cy, r_in - 4.0, fill="none", stroke=PALETTES["lab_graphite"]["base"], sw=0.95, dash="2.5 2.5"))
        # Chromosome boundary ticks
        n_chr = 8 + (idx % 5)
        t_cmds: List[str] = []
        for k in range(n_chr):
            th = 2.0 * math.pi * k / n_chr + idx * 0.08
            t_cmds.append(f"M {fmt(cx + r_in * math.cos(th))} {fmt(cy + r_in * math.sin(th))} L {fmt(cx + r_out * math.cos(th))} {fmt(cy + r_out * math.sin(th))}")
        els.append(path(" ".join(t_cmds), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        # Translocation quadratic Bézier chords curving through center (4 chords -> >= 9 primitives)
        for k in range(4 + (idx % 3)):
            a1 = math.radians(15.0 + k * 37.0 + idx * 17.0)
            a2 = math.radians(170.0 + k * 49.0 - idx * 13.0)
            els.append(path(
                f"M {fmt(cx + r_in * math.cos(a1))} {fmt(cy + r_in * math.sin(a1))} "
                f"Q {fmt(cx)} {fmt(cy)} {fmt(cx + r_in * math.cos(a2))} {fmt(cy + r_in * math.sin(a2))}",
                fill="none", stroke=sec["stroke"] if k == 0 else ter["stroke"], sw=1.35 if k == 0 else 1.05, role="contour" if k == 0 else "detail",
            ))
        # On-target anchor marker dot on ring perimeter
        a_on = math.radians(15.0 + idx * 17.0)
        els.append(circle(cx + r_out * math.cos(a_on), cy + r_out * math.sin(a_on), 3.0, fill=sec["base"], stroke=sec["stroke"], sw=1.05, role="detail"))
    elif mode == "indel_hist":
        # Signed indel-size distribution histogram (-10 bp deletions .. 0 .. +5 bp insertions)
        els.append(path("M 20 24 L 20 96 L 108 96", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
        els.append(line(64.0, 24.0, 64.0, 96.0, stroke=p["shade"], sw=1.0, dash="3 2"))
        heights = [8, 16, 28, 42, 18, 56, 32, 14, 7]
        for k, h0 in enumerate(heights):
            hk = clamp(h0 + ((idx * 5 + k * 7) % 17) - 7 + (idx % 3), 6.0, 66.0)
            bx = 24.0 + k * 9.0
            col = sec if k == 5 else (p if k < 5 else ter)
            els.append(rect(bx, 96.0 - hk, 6.8, hk, rx=1.2, fill=col["base"], stroke=col["stroke"], sw=1.0, role="detail"))
    else:
        # Genome-wide Manhattan cleavage-frequency lollipop plot (tall on-target peak + low off-target ticks)
        els.append(path("M 20 22 L 20 96 L 108 96", fill="none", stroke=PALETTES["lab_graphite"]["stroke"], sw=1.35, role="contour"))
        # Chromosomal track bar beneath x-axis (alternating chr bands)
        els.append(rect(20.0, 100.0, 28.0, 5.5, rx=1.4, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(rect(50.0, 100.0, 28.0, 5.5, rx=1.4, fill=PALETTES["lab_graphite"]["tint"], stroke=PALETTES["lab_graphite"]["stroke"], sw=0.95, role="detail"))
        els.append(rect(80.0, 100.0, 28.0, 5.5, rx=1.4, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Dashed off-target specificity threshold line
        y_thr = 75.0 - (idx % 7) * 1.8
        els.append(line(20.0, y_thr, 108.0, y_thr, stroke=ter["stroke"], sw=1.1, dash="3.5 2"))
        on_idx = 1 + (idx % 7)
        stem_cmds: List[str] = []
        dot_pts: List[Tuple[float, float]] = []
        for k in range(9):
            xk = 26.0 + k * 9.5
            if k == on_idx:
                yk = 26.0 + (idx % 5) * 2.2
                els.append(line(xk, 96.0, xk, yk, stroke=sec["stroke"], sw=1.55, role="contour"))
                els.append(circle(xk, yk, 3.8, fill=sec["base"], stroke=sec["stroke"], sw=1.2, role="contour"))
            else:
                yk = 89.0 - ((idx * 11 + k * 13) % 21)
                stem_cmds.append(f"M {fmt(xk)} 96 L {fmt(xk)} {fmt(yk)}")
                dot_pts.append((xk, yk))
        els.append(path(" ".join(stem_cmds), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        els.append(dot_batch(dot_pts, 2.2, p["base"], p["stroke"]))
    return els


# --- 39. Multiplex Guide Arrays (tRNA-gRNA, Csy4, Cas12a, Perturb-seq) -----
def arch_39_multiplex_sgrna_arrays(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "trna_ptg")  # trna_ptg, csy4_hairpin, ribozyme_hh, perturb_dual
    y_tr = 56.0 + ((idx % 5) - 2) * 2.2
    n_units = (2 + (idx % 2)) if mode == "perturb_dual" else (3 + (idx % 2))

    # Primary Pol III / Pol II transcript backbone
    els.append(line(18.0, y_tr, 110.0, y_tr, stroke=p["stroke"], sw=1.45, role="contour"))
    # Promoter bent arrow at 5' start
    els.append(path(f"M 20 {fmt(y_tr)} L 20 {fmt(y_tr - 13)} L 28 {fmt(y_tr - 13)}", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))

    span = 76.0 / n_units
    for k in range(n_units):
        ux = 31.0 + k * span
        # Spacer + gRNA scaffold stem-loop
        col = sec if (k % 2 == 0) else ter
        els.append(rect(ux, y_tr - 4.2, span * 0.40, 8.4, rx=1.8, fill=col["base"], stroke=col["stroke"], sw=1.1, role="contour"))
        sl_h = 12.0 + ((idx + k) % 4) * 3.0
        els.append(path(stem_loop_path(ux + span * 0.56, y_tr - 4.0, sl_h, 2.2, 3.8, up=True), fill=col["tint"], stroke=col["stroke"], sw=1.25, role="contour"))

        # Processing motif separating tandem guides (tRNA cloverleaf / Csy4 / ribozyme / capture seq)
        if k < n_units - 1:
            px = ux + span * 0.85
            if mode == "trna_ptg":
                # Cloverleaf 3-petal tRNA motif cleaved by RNase P/Z
                els.append(circle(px, y_tr + 11.5, 3.0, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
                els.append(circle(px - 3.4, y_tr + 7.5, 2.4, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
                els.append(circle(px + 3.4, y_tr + 7.5, 2.4, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
            elif mode == "csy4_hairpin":
                els.append(path(stem_loop_path(px, y_tr + 2.0, 9.0 + (idx % 3) * 2.0, 2.0, 3.4, up=False), fill=ter["tint"], stroke=ter["stroke"], sw=1.15, role="detail"))
            else:
                els.append(polygon(regular_polygon_pts(px, y_tr + 9.0, 4.4, 5 + (idx % 2)), fill=ter["base"], stroke=ter["stroke"], sw=1.05, role="detail"))
            els.append(cut_triangle(px, y_tr - 1.5, "down", 2.8, sec["base"], sec["stroke"]))

    # Liberated processed mature gRNAs arrayed cleanly below
    y_mat = 93.0 + ((idx // 4) % 3 - 1) * 3.0
    for k in range(n_units):
        gx = 24.0 + k * (78.0 / n_units)
        els.append(line(gx, y_mat, gx + 13.0, y_mat, stroke=sec["stroke"] if k % 2 == 0 else ter["stroke"], sw=1.4, role="contour"))
        els.append(circle(gx + 16.0, y_mat, 3.2 + (k % 2) * 0.6, fill=sec["tint"] if k % 2 == 0 else ter["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
    return els


# --- 40. Anti-CRISPR (AcrIIA4/VA1), Split-Cas9 & Safety Kill-Switches ------
def arch_40_inducible_anti_crispr(
    p: Dict[str, str], sec: Dict[str, str], ter: Dict[str, str], idx: int, cfg: Dict[str, Any]
) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "acr_block")  # acr_block, split_rapa, opto_cas9, degron_off
    cx, cy = 64.0, 62.0 + ((idx % 5) - 2) * 2.0

    if mode == "acr_block":
        # Cas9/Cas12a bilobed shell with Anti-CRISPR DNA-mimic wedge (AcrIIA4/VA1) plugging DNA cleft
        els.extend(bilobed_cas_shell(55.0, cy, 22.5 + (idx % 4) * 1.4, 20.5 + (idx % 3) * 1.0, p, cleft_depth=0.3, tilt=(idx % 5 - 2) * 3.5))
        # Anti-CRISPR inhibitor wedge jammed tightly into PAM-interacting cleft
        wx = 64.0 + (idx % 4) * 2.2
        els.append(polygon(
            [(wx, cy - 8.5), (wx + 21.0, cy - 13.0), (wx + 23.0, cy + 13.0), (wx, cy + 8.5)],
            fill=sec["base"], stroke=sec["stroke"], sw=1.4, role="contour",
        ))
        els.append(circle(wx + 12.0, cy, 3.4 + (idx % 3) * 0.6, fill=sec["tint"], stroke=sec["stroke"], sw=1.0, role="detail"))
        # Blocked target B-DNA repelled below
        els.extend(bdna_helix(20.0, 99.0, 108.0, 99.0, 3.6, 2.2 + (idx % 4) * 0.3, PALETTES["lab_graphite"], phase0_deg=idx * 35, n_rungs=8, sw=1.2))
        els.extend(arrow_seg(64.0, 92.0, 64.0, 84.5, sec["stroke"], sw=1.25, head=3.6, inhib=True))
    elif mode == "split_rapa":
        # Split-Cas9 N-lobe & C-lobe dimerized by FKBP-FRB + rapamycin small-molecule bridge + B-DNA target
        gap = 24.0 + (idx % 4) * 2.0
        els.append(ellipse(64.0 - gap, cy - 6.0, 13.5 + (idx % 3) * 1.0, 15.5 + (idx % 2) * 2.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64.0 + gap, cy - 6.0, 13.5 + (idx % 3) * 1.0, 15.5 + (idx % 2) * 2.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(55.0, cy - 6.0, 5.2 + (idx % 4) * 0.6, fill=ter["tint"], stroke=ter["stroke"], sw=1.2, role="contour"))
        els.append(circle(73.0, cy - 6.0, 5.2 + (idx % 4) * 0.6, fill=ter["base"], stroke=ter["stroke"], sw=1.2, role="contour"))
        # Inducer drug polygon bridging dimerizer domains
        els.append(polygon(regular_polygon_pts(64.0, cy - 26.0, 5.8 + (idx % 3) * 0.8, 5 + (idx % 3), rot_deg=idx * 17.0), fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(64.0, cy - 19.0, 64.0, cy - 10.0, sec["stroke"], sw=1.2, head=3.2))
        # Target B-DNA engaged below reconstituted split editor
        els.extend(bdna_helix(20.0, 95.0, 108.0, 95.0, 3.6, 2.2 + (idx % 4) * 0.25, p, phase0_deg=idx * 37, n_rungs=8, sw=1.25))
    elif mode == "opto_cas9":
        # Optogenetic blue-light pMag/nMag photoactivatable Cas9 with light rays
        els.extend(bilobed_cas_shell(64.0, cy + 12.0, 21.0 + (idx % 4) * 1.5, 16.5 + (idx % 3) * 1.0, p, cleft_depth=0.25, tilt=(idx % 5 - 2) * 3.5))
        els.append(circle(51.0 + (idx % 3) * 2.0, cy - 10.0, 6.2 + (idx % 3) * 0.8, fill=ter["base"], stroke=ter["stroke"], sw=1.25, role="contour"))
        els.append(circle(77.0 - (idx % 3) * 2.0, cy - 10.0, 6.2 + (idx % 3) * 0.8, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        n_rays = 3 + (idx % 2)
        for k in range(n_rays):
            lx = 42.0 + k * (44.0 / max(1, n_rays - 1))
            els.extend(arrow_seg(lx, 18.0 + (k % 2) * 3.0, lx + ((idx % 3) - 1) * 4.0, 36.0, sec["stroke"], sw=1.2, head=3.2))
    else:
        # dTAG / SMASh / PROTAC ubiquitin-proteasome degron kill-switch
        els.extend(bilobed_cas_shell(44.0, cy, 17.5 + (idx % 4) * 1.2, 15.0 + (idx % 3) * 1.0, p, cleft_depth=0.22, tilt=(idx % 5 - 2) * 3.5))
        els.append(rect(65.0, cy - 6.0, 12.0 + (idx % 3) * 2.0, 12.0, rx=3.0, fill=sec["base"], stroke=sec["stroke"], sw=1.25, role="contour"))
        # Poly-ubiquitin chain beads tagging Cas9 for degradation
        n_ub = 4 + (idx % 3)
        for k in range(n_ub):
            uy = clamp(cy - 18.0 + k * (36.0 / max(1, n_ub - 1)), 22.0, 102.0)
            els.append(circle(86.0 + (k % 2) * (5.0 + (idx % 3) * 1.5), uy, 3.8 + (idx % 3) * 0.35, fill=ter["base"], stroke=ter["stroke"], sw=1.1, role="contour"))
        els.append(line(77.0, cy, 85.0, cy, stroke=ter["stroke"], sw=1.2))
        els.extend(arrow_seg(97.0, cy, 108.0, cy, sec["stroke"], sw=1.2, head=3.2))
    return els


ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "01_prime_editor_core": arch_01_prime_editor_core,
    "02_prime_flap_resolution": arch_02_prime_flap_resolution,
    "03_epegrna_pseudoknot": arch_03_epegrna_pseudoknot,
    "04_twinpe_dual_pegrna": arch_04_twinpe_dual_pegrna,
    "05_paste_serine_integrase": arch_05_paste_serine_integrase,
    "06_bridge_rna_is110": arch_06_bridge_rna_is110,
    "07_cbe_deamination": arch_07_cbe_deamination,
    "08_abe_deamination": arch_08_abe_deamination,
    "09_cgbe_glycosylase_be": arch_09_cgbe_glycosylase_be,
    "10_ddcbe_mito_tale": arch_10_ddcbe_mito_tale,
    "11_taled_mitobe_mito": arch_11_taled_mitobe_mito,
    "12_base_edit_window_kinetics": arch_12_base_edit_window_kinetics,
    "13_cas12a_staggered": arch_13_cas12a_staggered,
    "14_cas12_compact_family": arch_14_cas12_compact_family,
    "15_cas13_targeted_rna": arch_15_cas13_targeted_rna,
    "16_tnpb_omega_rna": arch_16_tnpb_omega_rna,
    "17_fanzor_eukaryotic": arch_17_fanzor_eukaryotic,
    "18_cast_crispr_transposase": arch_18_cast_crispr_transposase,
    "19_crisproff_silencing": arch_19_crisproff_silencing,
    "20_crispron_activation": arch_20_crispron_activation,
    "21_histone_writers_erasers": arch_21_histone_writers_erasers,
    "22_crispra_crispri_scaffolds": arch_22_crispra_crispri_scaffolds,
    "23_chromatin_looping_3d": arch_23_chromatin_looping_3d,
    "24_hdr_template_knockin": arch_24_hdr_template_knockin,
    "25_nhej_indel_repair": arch_25_nhej_indel_repair,
    "26_mmej_ssa_repair": arch_26_mmej_ssa_repair,
    "27_safe_harbor_cassette": arch_27_safe_harbor_cassette,
    "28_repair_pathway_choice": arch_28_repair_pathway_choice,
    "29_lnp_rnp_delivery": arch_29_lnp_rnp_delivery,
    "30_evlp_enveloped_vlp": arch_30_evlp_enveloped_vlp,
    "31_aav_vector_capsid": arch_31_aav_vector_capsid,
    "32_split_intein_dual_aav": arch_32_split_intein_dual_aav,
    "33_lentivirus_idlv": arch_33_lentivirus_idlv,
    "34_nonviral_rnp_delivery": arch_34_nonviral_rnp_delivery,
    "35_cre_loxp_conditional": arch_35_cre_loxp_conditional,
    "36_flp_frt_dre_orthog": arch_36_flp_frt_dre_orthog,
    "37_guideseq_changeseq": arch_37_guideseq_changeseq,
    "38_offtarget_manhattan": arch_38_offtarget_manhattan,
    "39_multiplex_sgrna_arrays": arch_39_multiplex_sgrna_arrays,
    "40_inducible_anti_crispr": arch_40_inducible_anti_crispr,
}


# ===========================================================================
# 1,000 SCIENTIFICALLY CURATED GENOME & EPIGENOME ENGINEERING ICON SPECS
# (40 archetypes x 25 curated biological entries = 1,000 exact icons)
# ===========================================================================

def _mk_group(
    arch: str,
    entries: Sequence[Tuple[str, str, Dict[str, Any]]],
    base_tags: Sequence[str],
    category: str,
    collection: str,
    ontology: Sequence[str],
    palette_offset: int,
) -> List[Dict[str, Any]]:
    assert len(entries) == 25, f"{arch}: expected 25 entries, got {len(entries)}"
    out: List[Dict[str, Any]] = []
    for i, (slug, title, cfg) in enumerate(entries):
        pal = PALETTE_NAMES[(palette_offset + i) % len(PALETTE_NAMES)]
        extra_tags = [w.lower() for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9-]{2,}", title)[:4]]
        out.append({
            "id": f"{PREFIX}{slug}",
            "title": title,
            "arch": arch,
            "idx": i,
            "cfg": cfg,
            "palette": pal,
            "accent": ACCENT_MAP[pal],
            "tertiary": TERTIARY_MAP[pal],
            "category": category,
            "collection": collection,
            "tags": list(dict.fromkeys([*base_tags, *extra_tags])),
            "ontology": list(ontology),
        })
    return out


def build_catalog() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    # 01. Prime Editing Core: nCas9(H840A)-RT + pegRNA PBS/RTT (25)
    items.extend(_mk_group("01_prime_editor_core", [
        ("pe1_ncas9_wt_mmlv_rt", "PE1 nCas9(H840A) Wild-Type M-MLV RT Complex", {"mode": "pe2"}),
        ("pe2_engineered_pentamutant_rt", "PE2 Engineered Pentamutant M-MLV Prime Editor", {"mode": "pe2"}),
        ("pe2_pegrna_pbs_rtt_synapse", "PE2 pegRNA PBS Annealing & RTT Synthesis", {"mode": "pe2"}),
        ("pe2_spg_ngn_pam_editor", "PE2-SpG Relaxed NGN-PAM Prime Editor", {"mode": "pe2"}),
        ("pe2_spry_near_pamless_editor", "PE2-SpRY Near-PAMless Prime Editor Complex", {"mode": "pe2"}),
        ("pe3_secondary_nicking_sgrna", "PE3 Prime Editor with Secondary Nicking sgRNA", {"mode": "pe3"}),
        ("pe3b_edit_specific_nicking", "PE3b Edit-Specific Secondary Nicking Prime Editor", {"mode": "pe3"}),
        ("pe3_downstream_nick_geometry", "PE3 Downstream Non-Edited Strand Nicking", {"mode": "pe3"}),
        ("pe3_upstream_nick_geometry", "PE3 Upstream Non-Edited Strand Nicking", {"mode": "pe3"}),
        ("pe3max_optimized_nicking", "PE3max Optimized Dual-Nick Prime Editor", {"mode": "pe3"}),
        ("pe4_mlh1dn_mmr_evasion", "PE4 Prime Editor with MLH1dn MMR Inhibitor", {"mode": "pe4_mlh1dn"}),
        ("pe5_mlh1dn_dual_nick", "PE5 Prime Editor with MLH1dn and Secondary Nick", {"mode": "pe4_mlh1dn"}),
        ("pe4max_bipartite_nls_mmr", "PE4max Bipartite NLS MMR-Evading Prime Editor", {"mode": "pe4_mlh1dn"}),
        ("pe5max_clinical_precision", "PE5max High-Purity Clinical Prime Editor", {"mode": "pe4_mlh1dn"}),
        ("pe4_pms2_evasion_complex", "Prime Editor MutL-Alpha MMR Blockade Complex", {"mode": "pe4_mlh1dn"}),
        ("pe6a_compact_evolved_rt", "PE6a Compact Phage-Evolved Reverse Transcriptase", {"mode": "pe6_compact"}),
        ("pe6b_short_template_rt", "PE6b Compact RT for Short Prime Edits", {"mode": "pe6_compact"}),
        ("pe6c_structured_rtt_rt", "PE6c Processive RT for Structured RTT Loops", {"mode": "pe6_compact"}),
        ("pe6d_long_insertion_rt", "PE6d High-Processivity Long-Insertion RT", {"mode": "pe6_compact"}),
        ("pe6g_engineered_cas9_chassis", "PE6g Evolved nCas9-RT High-Activity Chassis", {"mode": "pe6_compact"}),
        ("pe7_la_rna_chaperone_fusion", "PE7 Prime Editor with La RNA-Binding Module", {"mode": "pe7_la"}),
        ("pe7_polyu_pegrna_stabilization", "PE7 La-Protected Poly-U pegRNA Stabilization", {"mode": "pe7_la"}),
        ("pemax_r221k_n394k_chassis", "PEmax R221K/N394K Enhanced nCas9-RT Fusion", {"mode": "pe2"}),
        ("pe_split_ncas9_tethered_rt", "Split-RT Prime Editor MCP-MS2 Tethered Complex", {"mode": "pe7_la"}),
        ("pe_cjcas9_compact_prime_editor", "Compact CjCas9 Prime Editor Complex", {"mode": "pe6_compact"}),
    ], ["prime editing", "nCas9-RT", "pegRNA", "PBS", "RTT"], "dna-rna-crispr", "Prime Editing Systems", ["GO:0006281", "SO:0000704"], 0))

    # 02. Prime Editing 3'-Flap vs 5'-Flap Equilibration & Resolution (25)
    items.extend(_mk_group("02_prime_flap_resolution", [
        ("pe_3prime_5prime_flap_equil", "Prime Editing 3'-Edited vs 5'-Unedited Flap Equilibration", {"mode": "equil"}),
        ("pe_3prime_flap_hybridization", "Edited 3'-Flap Strand Annealing to Target DNA", {"mode": "equil"}),
        ("pe_5prime_flap_displacement", "Unedited 5'-Genomic Flap Competitive Displacement", {"mode": "equil"}),
        ("pe_single_nt_substitution_flap", "Single-Nucleotide Substitution 3'-Flap Intermediate", {"mode": "equil"}),
        ("pe_transversion_flap_capture", "Precision Transversion 3'-Flap Resolution", {"mode": "equil"}),
        ("pe_fen1_5prime_flap_excision", "FEN1 Endonuclease Excision of 5'-Unedited Flap", {"mode": "fen1_clip"}),
        ("pe_exo1_flap_processing", "EXO1 5'-Flap Trimming During Prime Editing", {"mode": "fen1_clip"}),
        ("pe_dna2_long_flap_cleavage", "DNA2 Helicase-Nuclease Long 5'-Flap Clipping", {"mode": "fen1_clip"}),
        ("pe_trexonuclease_3prime_guard", "Protection of 3'-Flap from TREX1 Degradation", {"mode": "fen1_clip"}),
        ("pe_flap_cleavage_nick_sealing", "5'-Flap Clipping Coupled to DNA Ligase I Sealing", {"mode": "fen1_clip"}),
        ("pe_heteroduplex_dna_ligation", "Edited Heteroduplex DNA Nick Ligation", {"mode": "heteroduplex"}),
        ("pe_mmr_mismatch_evasion_silent", "Silent PAM-Disrupting Mutation MMR Evasion", {"mode": "heteroduplex"}),
        ("pe_contiguous_substitution_mmr", "Contiguous Multi-Base Edit Bypassing MutS-Alpha", {"mode": "heteroduplex"}),
        ("pe_non_edited_strand_copying", "DNA Synthesis Copying Edit to Opposite Strand", {"mode": "heteroduplex"}),
        ("pe_resolved_homozygous_duplex", "Fully Resolved Bi-Allelic Prime-Edited Duplex", {"mode": "heteroduplex"}),
        ("pe_small_insertion_3prime_loop", "Small Targeted Insertion 3'-Flap Bulge Loop", {"mode": "ins_loop"}),
        ("pe_epitope_tag_insertion_flap", "FLAG/Split-Luciferase Epitope Tag Prime Insertion Flap", {"mode": "ins_loop"}),
        ("pe_inframe_codon_insertion", "In-Frame Codon Insertion Heteroduplex Loop", {"mode": "ins_loop"}),
        ("pe_tay_sachs_4bp_correction", "4-bp Duplication Correction Prime Flap Loop", {"mode": "ins_loop"}),
        ("pe_sickle_hbb_e6v_flap", "HBB E6V A-to-T Transversion Flap Resolution", {"mode": "ins_loop"}),
        ("pe_small_deletion_template_loop", "Precision Small Deletion Template Bulge-Out", {"mode": "del_loop"}),
        ("pe_cftr_f508del_correction_flap", "3-bp Deletion Correction Prime Flap Intermediate", {"mode": "del_loop"}),
        ("pe_splice_site_deletion_flap", "Targeted Cryptic Splice-Site Deletion Flap", {"mode": "del_loop"}),
        ("pe_repeat_contraction_flap", "Trinucleotide Repeat Contraction Flap Loop", {"mode": "del_loop"}),
        ("pe_reading_frame_restoration", "Frameshift-Restoring Prime Editing Flap Resolution", {"mode": "del_loop"}),
    ], ["prime editing", "3' flap", "5' flap", "FEN1", "heteroduplex", "MMR"], "dna-rna-crispr", "Prime Editing Systems", ["GO:0006281", "GO:0006298"], 1))

    # 03. Engineered epegRNA with 3' Pseudoknot Motif (25)
    items.extend(_mk_group("03_epegrna_pseudoknot", [
        ("epegrna_tevopreq1_pseudoknot", "Engineered epegRNA with 3' tevopreQ1 Pseudoknot", {"mode": "tevopreq1"}),
        ("epegrna_evopreq1_riboswitch", "epegRNA with Evolved preQ1-1 Riboswitch Cap", {"mode": "tevopreq1"}),
        ("epegrna_htype_kissing_stem", "H-Type 3' Pseudoknot Kissing-Loop Stabilization", {"mode": "tevopreq1"}),
        ("epegrna_8nt_linker_tevopreq1", "pegLIT-Optimized 8-nt Linker tevopreQ1 epegRNA", {"mode": "tevopreq1"}),
        ("epegrna_exonuclease_shield", "3' Pseudoknot Blocking 3'-to-5' Exonuclease", {"mode": "tevopreq1"}),
        ("epegrna_mpknot_mlv_motif", "epegRNA with 3' M-MLV Frameshifting mpknot", {"mode": "tmpknot"}),
        ("epegrna_tmpknot_compact_cap", "epegRNA with Trimmed tmpknot 3' Motif", {"mode": "tmpknot"}),
        ("epegrna_gquadruplex_3prime", "epegRNA with 3' G-Quadruplex Stability Motif", {"mode": "tmpknot"}),
        ("epegrna_malat1_triple_helix", "epegRNA with MALAT1 3' Triple-Helix Cap", {"mode": "tmpknot"}),
        ("epegrna_telo_stem_protection", "epegRNA with Compact Tri-Helical 3' Knot", {"mode": "tmpknot"}),
        ("epegrna_xrrna_flavivirus_knot", "epegRNA with Flaviviral xrRNA Ring-Knot Cap", {"mode": "xrrna"}),
        ("epegrna_xrpe_exoribonuclease", "xrPE Exoribonuclease-Resistant Prime Guide RNA", {"mode": "xrrna"}),
        ("epegrna_zika_xrrna_3prime", "epegRNA Stabilized by Compact xrRNA Pseudoknot", {"mode": "xrrna"}),
        ("epegrna_xrn1_blockade_ring", "RNA Ring-Knot Blocking Exoribonuclease Decay", {"mode": "xrrna"}),
        ("epegrna_synthetic_knotted_tail", "Synthetic Knotted 3'-Tail Prime Guide RNA", {"mode": "xrrna"}),
        ("epegrna_ms2_aptamer_scaffold", "epegRNA with MS2 Stem-Loop Aptamer Recruitment", {"mode": "aptamer"}),
        ("epegrna_pp7_tethered_rt_guide", "epegRNA with PP7 Aptamer Hairpin Scaffold", {"mode": "aptamer"}),
        ("epegrna_boxb_lambda_n_guide", "epegRNA with BoxB Hairpin Recruitment Motif", {"mode": "aptamer"}),
        ("epegrna_csy4_processed_3prime", "Csy4 Hairpin-Processed Engineered epegRNA", {"mode": "aptamer"}),
        ("epegrna_dual_aptamer_scaffold", "Dual-Aptamer Engineered Prime Guide Scaffold", {"mode": "aptamer"}),
        ("epegrna_circular_circ_pegrna", "Circularized Back-Spliced Prime Editing Guide", {"mode": "circular"}),
        ("epegrna_split_sgrna_pet_rna", "Split pegRNA with Separate sgRNA and petRNA", {"mode": "circular"}),
        ("epegrna_chemically_modified_2ome", "2'-O-Me Phosphorothioate Synthetic epegRNA", {"mode": "circular"}),
        ("epegrna_polyu_la_binding_tail", "PE7 Poly-U Tail epegRNA for La Chaperone Binding", {"mode": "circular"}),
        ("epegrna_u6_terminated_poliii", "Pol III U6-Driven Structured epegRNA Transcript", {"mode": "circular"}),
    ], ["epegRNA", "pseudoknot", "tevopreQ1", "tmpknot", "xrRNA", "prime editing"], "dna-rna-crispr", "Prime Editing Systems", ["SO:0000655", "GO:0003723"], 2))

    # 04. twinPE Dual-pegRNA Large Insertion / Deletion / Inversion (25)
    items.extend(_mk_group("04_twinpe_dual_pegrna", [
        ("twinpe_attb_landing_pad_syn", "twinPE Dual-pegRNA attB Landing-Pad Synthesis", {"mode": "attb_ins"}),
        ("twinpe_attp_site_insertion", "twinPE Dual-pegRNA attP Recombinase Site Knock-In", {"mode": "attb_ins"}),
        ("twinpe_loxp_site_installation", "twinPE Precision LoxP Site Installation", {"mode": "attb_ins"}),
        ("twinpe_frt_beacon_synthesis", "twinPE Dual-Flap FRT Beacon Synthesis", {"mode": "attb_ins"}),
        ("twinpe_100bp_replacement_duplex", "twinPE De Novo 100-bp Replacement Duplex", {"mode": "attb_ins"}),
        ("twinpe_prime_del_kilobase_del", "PRIME-Del Dual-pegRNA Precision Kilobase Deletion", {"mode": "large_del"}),
        ("twinpe_exon_skipping_deletion", "twinPE Targeted Therapeutic Exon Deletion", {"mode": "large_del"}),
        ("twinpe_enhancer_excision_pair", "twinPE Regulatory Enhancer Excision Pair", {"mode": "large_del"}),
        ("twinpe_repeat_expansion_excision", "twinPE Pathogenic Repeat Expansion Deletion", {"mode": "large_del"}),
        ("twinpe_wt_pe_large_deletion", "WT-PE Dual-pegRNA Multi-Kilobase Excision", {"mode": "large_del"}),
        ("twinpe_40kb_chromosomal_inv", "twinPE 40-kb Targeted Chromosomal Inversion", {"mode": "inversion"}),
        ("twinpe_ids_hunter_inversion", "twinPE IDS Gene Inversion Correction", {"mode": "inversion"}),
        ("twinpe_f8_hemophilia_inversion", "twinPE Factor VIII Intron Inversion Correction", {"mode": "inversion"}),
        ("twinpe_bidirectional_reorient", "twinPE Bidirectional Regulatory Element Inversion", {"mode": "inversion"}),
        ("twinpe_balanced_arm_inversion", "twinPE Complementary-Flap Orientation Flip", {"mode": "inversion"}),
        ("twinpe_grand_editing_insertion", "GRAND Editing Dual-pegRNA Large Gene Insertion", {"mode": "grand"}),
        ("twinpe_bipe_simultaneous_flaps", "Bi-PE Bidirectional Overlapping 3'-Flap Annealing", {"mode": "grand"}),
        ("twinpe_hope_homologous_pair", "HOPE Homologous Paired pegRNA Editing Complex", {"mode": "grand"}),
        ("twinpe_pedar_cas9_nuclease_rt", "PEDAR Active-Cas9-RT Large Deletion-Replacement", {"mode": "pedar"}),
        ("twinpe_dual_epegrna_pseudoknot", "Dual-epegRNA Stabilized twinPE Complex", {"mode": "grand"}),
        ("twinpe_template_free_exon_swap", "twinPE Template-Free Exon Replacement", {"mode": "grand"}),
        ("twinpe_interchromosomal_transloc", "twinPE Programmable Chromosomal Translocation", {"mode": "inversion"}),
        ("twinpe_splice_acceptor_insertion", "twinPE Intronic Splice-Acceptor Tag Insertion", {"mode": "attb_ins"}),
        ("twinpe_pe6_long_flap_pair", "twinPE-PE6 Extended 3'-Flap Hybridization", {"mode": "grand"}),
        ("twinpe_dsb_free_gene_rewrite", "DSB-Free Dual-pegRNA Genomic Sequence Rewrite", {"mode": "pedar"}),
    ], ["twinPE", "dual-pegRNA", "PRIME-Del", "GRAND editing", "inversion", "insertion"], "dna-rna-crispr", "Prime Editing Systems", ["GO:0006281", "SO:0001059"], 3))

    # 05. PASTE & Serine Integrase attB-attP Recombination (25)
    items.extend(_mk_group("05_paste_serine_integrase", [
        ("paste_bxb1_synaptic_tetramer", "Bxb1 Large Serine Integrase Synaptic Tetramer", {"mode": "synapsis"}),
        ("paste_phic31_attb_attp_synapse", "PhiC31 Serine Integrase attB-attP Recombination", {"mode": "synapsis"}),
        ("paste_pa01_serine_integrase", "Pa01 High-Activity Large Serine Integrase", {"mode": "synapsis"}),
        ("paste_kp03_serine_integrase", "Kp03 Large Serine Integrase Synaptic Complex", {"mode": "synapsis"}),
        ("paste_ci01_phage_integrase", "Ci01 Phage-Derived Serine Integrase Tetramer", {"mode": "synapsis"}),
        ("paste_ncas9_rt_bxb1_fusion", "PASTE Programmable nCas9-RT-Bxb1 Fusion Editor", {"mode": "paste_fusion"}),
        ("paste_eepassige_evolved_bxb1", "eePASSIGE Evolved Bxb1 Prime-Assisted Integration", {"mode": "paste_fusion"}),
        ("paste_twinpe_bxb1_two_step", "twinPE + Bxb1 Two-Step Multi-Kilobase Knock-In", {"mode": "paste_fusion"}),
        ("paste_single_step_36kb_insert", "PASTE Single-Step 36-kb Gene Insertion Complex", {"mode": "paste_fusion"}),
        ("paste_minicircle_donor_capture", "PASTE attP Minicircle Donor Targeted Capture", {"mode": "paste_fusion"}),
        ("paste_attl_cargo_attr_product", "Integrated Multi-kb Cargo Flanked by attL/attR", {"mode": "attlr_product"}),
        ("paste_irreversible_attlr_lock", "Irreversible Serine Integrase attL-attR Lock", {"mode": "attlr_product"}),
        ("paste_rdf_excision_directionality", "Recombination Directionality Factor (RDF) Reversal", {"mode": "attlr_product"}),
        ("paste_safe_harbor_multikb_ki", "Serine Integrase Safe-Harbor Multi-kb Knock-In", {"mode": "attlr_product"}),
        ("paste_aav_donor_attp_integration", "AAV-Delivered attP Donor Serine Integration", {"mode": "attlr_product"}),
        ("paste_orthogonal_gt_dinucleotide", "Orthogonal attB/attP Central GT Dinucleotide Pair", {"mode": "orthogonal"}),
        ("paste_orthogonal_ga_dinucleotide", "Orthogonal attB/attP Central GA Dinucleotide Pair", {"mode": "orthogonal"}),
        ("paste_orthogonal_ca_dinucleotide", "Orthogonal attB/attP Central CA Dinucleotide Pair", {"mode": "orthogonal"}),
        ("paste_multiplex_orthogonal_ki", "Multiplex Orthogonal Serine Integrase Knock-In", {"mode": "orthogonal"}),
        ("paste_dual_integrase_rmce", "Dual-Integrase Recombinase Cassette Exchange", {"mode": "orthogonal"}),
        ("paste_subunit_180_rotation", "Serine Integrase 180-Degree Subunit Rotation", {"mode": "synapsis"}),
        ("paste_coiled_coil_synapsis", "Large Serine Integrase Coiled-Coil Synaptic Lock", {"mode": "synapsis"}),
        ("paste_pseudosite_native_int", "Cryptic Genomic Pseudo-attP Integration Complex", {"mode": "attlr_product"}),
        ("paste_therapeutic_cftr_cargo", "PASTE Full-Length Therapeutic cDNA Integration", {"mode": "paste_fusion"}),
        ("paste_car_t_multigene_payload", "PASTE Multi-Gene Armored CAR Payload Knock-In", {"mode": "paste_fusion"}),
    ], ["PASTE", "serine integrase", "Bxb1", "PhiC31", "attB", "attP", "eePASSIGE"], "dna-rna-crispr", "Programmable Recombinases", ["GO:0006310", "GO:0000150"], 4))

    # 06. Bridge-RNA / IS110 Programmable Recombinase Synapsis (25)
    items.extend(_mk_group("06_bridge_rna_is110", [
        ("bridge_rna_is110_synapsis", "IS110 Bridge-RNA Programmable Recombinase Synapsis", {"mode": "insertion"}),
        ("bridge_rna_tbl_dbl_bilobed", "Bilobed Bridge RNA Target & Donor Binding Loops", {"mode": "insertion"}),
        ("bridge_rna_is621_insertion", "IS621 Bridge-RNA Guided DNA Insertion Complex", {"mode": "insertion"}),
        ("bridge_rna_is622_recombinase", "IS622 Programmable Bridge-RNA Recombinase", {"mode": "insertion"}),
        ("bridge_rna_tetrameric_core", "IS110 Tetrameric RuvC-Tnp Catalytic Synapse", {"mode": "insertion"}),
        ("bridge_rna_target_guide_loop", "Bridge-RNA Target-Binding Loop (TBL) Base-Pairing", {"mode": "insertion"}),
        ("bridge_rna_donor_guide_loop", "Bridge-RNA Donor-Binding Loop (DBL) Base-Pairing", {"mode": "insertion"}),
        ("bridge_rna_core_dinucleotide", "Bridge-RNA Central Core Dinucleotide Crossover", {"mode": "insertion"}),
        ("bridge_rna_excision_loopout", "IS110 Bridge-RNA Programmable DNA Excision", {"mode": "excision"}),
        ("bridge_rna_circular_excision", "Bridge-RNA Circular Intervening DNA Loop-Out", {"mode": "excision"}),
        ("bridge_rna_cis_deletion_synapse", "IS110 Cis-Acting Targeted Genomic Deletion", {"mode": "excision"}),
        ("bridge_rna_mobile_element_cut", "IS110 Circular Transposition Intermediate", {"mode": "excision"}),
        ("bridge_rna_scarless_excision", "Bridge-RNA Scarless Regulatory Segment Removal", {"mode": "excision"}),
        ("bridge_rna_genomic_inversion", "IS110 Bridge-RNA Programmable DNA Inversion", {"mode": "inversion"}),
        ("bridge_rna_antiparallel_synapse", "Antiparallel Target-Donor Bridge-RNA Inversion", {"mode": "inversion"}),
        ("bridge_rna_holliday_resolution", "IS110 Holliday-Junction Strand-Exchange Intermediate", {"mode": "inversion"}),
        ("bridge_rna_top_strand_exchange", "Bridge-RNA First-Strand Phosphoserine Attack", {"mode": "inversion"}),
        ("bridge_rna_bottom_strand_swap", "Bridge-RNA Second-Strand Resolution Crossover", {"mode": "inversion"}),
        ("bridge_rna_enhanced_e_is621", "Engineered High-Activity Bridge-RNA Recombinase", {"mode": "insertion"}),
        ("bridge_rna_human_genome_ki", "Eukaryotic-Adapted IS110 Bridge-RNA Knock-In", {"mode": "insertion"}),
        ("bridge_rna_reprogrammed_tbl", "Reprogrammed Target-Binding Loop Specificity", {"mode": "insertion"}),
        ("bridge_rna_reprogrammed_dbl", "Reprogrammed Donor-Binding Loop Cargo Pairing", {"mode": "insertion"}),
        ("bridge_rna_dual_loop_modular", "Independent TBL and DBL Modular Programming", {"mode": "inversion"}),
        ("bridge_rna_handshake_motif", "Bridge-RNA Handshake Base-Pairing Stem-Loop", {"mode": "excision"}),
        ("bridge_rna_dsb_free_rearrange", "DSB-Free Large-Scale Genome Rearrangement Synapse", {"mode": "inversion"}),
    ], ["Bridge RNA", "IS110", "IS621", "recombinase", "TBL", "DBL", "synapsis"], "dna-rna-crispr", "Programmable Recombinases", ["GO:0006310", "SO:0000655"], 5))

    # 07. Cytosine Base Editor (CBE: nCas9-APOBEC/CDA1 + UGI) (25)
    items.extend(_mk_group("07_cbe_deamination", [
        ("cbe_be4max_dual_ugi", "BE4max Cytosine Base Editor with Dual UGI", {"mode": "be4max"}),
        ("cbe_ancbe4max_ancestral_apobec", "AncBE4max Ancestral APOBEC1 Cytosine Base Editor", {"mode": "be4max"}),
        ("cbe_evoapobec1_be4max", "EvoAPOBEC1-BE4max GC-Context Cytosine Editor", {"mode": "be4max"}),
        ("cbe_evocda1_be4max", "EvoCDA1-BE4max High-Activity Cytosine Editor", {"mode": "be4max"}),
        ("cbe_gam_bacteriophage_be4", "BE4-Gam Reduced-Indel Cytosine Base Editor", {"mode": "be4max"}),
        ("cbe_be3_single_ugi_classic", "BE3 Classic rAPOBEC1-nCas9-UGI Base Editor", {"mode": "be3"}),
        ("cbe_hf_be3_high_fidelity", "HF-BE3 High-Fidelity Cytosine Base Editor", {"mode": "be3"}),
        ("cbe_sa_kkh_be3_compact", "SaKKH-BE3 Compact Cytosine Base Editor", {"mode": "be3"}),
        ("cbe_cas12a_cbe_tttv", "dCas12a-APOBEC Cytosine Base Editor", {"mode": "be3"}),
        ("cbe_istop_premature_stop", "iSTOP Premature Stop-Codon Cytosine Base Editor", {"mode": "be3"}),
        ("cbe_target_aid_pmcda1", "Target-AID C-Terminal PmCDA1 Cytosine Editor", {"mode": "target_aid"}),
        ("cbe_aid_b_cell_deaminase", "hAID-nCas9 Cytosine Base Editor Complex", {"mode": "target_aid"}),
        ("cbe_apobec3a_methylated_cpg", "hA3A-BE3 Methylated-CpG Cytosine Base Editor", {"mode": "target_aid"}),
        ("cbe_ea3a_tcr_context_be", "eA3A-BE3 Precision TCR-Motif Cytosine Editor", {"mode": "target_aid"}),
        ("cbe_spry_near_pamless_cbe", "SpRY-CBE4max Near-PAMless Cytosine Editor", {"mode": "target_aid"}),
        ("cbe_ye1_be4max_narrow_window", "YE1-BE4max Narrow-Window Low-Off-Target CBE", {"mode": "narrow_ye1"}),
        ("cbe_ye2_ee_ultra_narrow", "YEE-BE3 Ultra-Narrow 2-nt Cytosine Base Editor", {"mode": "narrow_ye1"}),
        ("cbe_secure_be3_low_rna_ot", "SECURE-BE3 Reduced RNA Off-Target CBE", {"mode": "narrow_ye1"}),
        ("cbe_r33a_k34a_apobec_mutant", "rAPOBEC1(R33A/K34A) Precision Cytosine Editor", {"mode": "narrow_ye1"}),
        ("cbe_spg_narrow_window_cbe", "SpG-YE1-BE4max Relaxed-PAM Narrow CBE", {"mode": "narrow_ye1"}),
        ("cbe_tadcbe_evolved_tada", "TadCBE Evolved TadA-Derived Cytosine Base Editor", {"mode": "tadcbe"}),
        ("cbe_tada_cd_low_ot_cbe", "TadA-CD Ultra-Clean Cytosine Base Editor", {"mode": "tadcbe"}),
        ("cbe_tadcbed_compact_aav", "TadCBEd Compact Single-Domain Cytosine Editor", {"mode": "tadcbe"}),
        ("cbe_splice_donor_disruptor", "CBE Splice-Donor Exon-Skipping Base Editor", {"mode": "be4max"}),
        ("cbe_pcsk9_therapeutic_knockout", "Therapeutic Nonsense-Mutation Cytosine Editor", {"mode": "tadcbe"}),
    ], ["CBE", "cytosine base editor", "APOBEC", "UGI", "R-loop", "TadCBE"], "dna-rna-crispr", "Base Editing Platforms", ["GO:0006281", "GO:0004126"], 0))

    # 08. Adenine Base Editor (ABE: nCas9-TadA8e / ABE7.10 / ABE9) (25)
    items.extend(_mk_group("08_abe_deamination", [
        ("abe_abe8e_monomeric_tada8e", "ABE8e High-Processivity Monomeric Adenine Editor", {"mode": "abe8e"}),
        ("abe_abe8e_v106w_low_rna_ot", "ABE8e(V106W) Reduced RNA Off-Target Editor", {"mode": "abe8e"}),
        ("abe_abe8_20m_high_activity", "ABE8.20-m Evolved Monomeric Adenine Base Editor", {"mode": "abe8e"}),
        ("abe_ng_abe8e_relaxed_pam", "NG-ABE8e Relaxed NG-PAM Adenine Base Editor", {"mode": "abe8e"}),
        ("abe_spry_abe8e_pamless", "SpRY-ABE8e Near-PAMless Adenine Base Editor", {"mode": "abe8e"}),
        ("abe_abe710_tada_heterodimer", "ABE7.10 wtTadA-TadA* Heterodimer Base Editor", {"mode": "abe710_dimer"}),
        ("abe_abemax_bipartite_nls", "ABEmax Codon-Optimized Heterodimer Base Editor", {"mode": "abe710_dimer"}),
        ("abe_abe8e_dimer_enhanced", "ABE8e-dimer Tandem TadA Adenine Base Editor", {"mode": "abe710_dimer"}),
        ("abe_sakk_abe_compact_dimer", "SaKKH-ABEmax Compact Adenine Base Editor", {"mode": "abe710_dimer"}),
        ("abe_xabe_expanded_pam_dimer", "xCas9-ABE7.10 Expanded-PAM Adenine Editor", {"mode": "abe710_dimer"}),
        ("abe_abe9_narrow_window_1nt", "ABE9 Ultra-Narrow 1-2 nt Adenine Base Editor", {"mode": "abe9_narrow"}),
        ("abe_abe8e_f148a_precision", "ABE8e(F148A) Narrowed-Window Low-Bystander ABE", {"mode": "abe9_narrow"}),
        ("abe_abe8e_n108q_cytosine_free", "ABE8e(N108Q) Cytosine-Activity-Free Adenine Editor", {"mode": "abe9_narrow"}),
        ("abe_sabe_high_specificity", "sABE Engineered High-Specificity Adenine Editor", {"mode": "abe9_narrow"}),
        ("abe_progeria_lmna_correction", "LMNA c.1824C>T Progeria Precision ABE Complex", {"mode": "abe9_narrow"}),
        ("abe_inlaid_tada8e_cp_cas9", "Domain-Inlaid TadA8e Circularly Permuted ABE", {"mode": "inlaid"}),
        ("abe_ibem_internal_fusion", "Internal-Loop Fused TadA8e Shifted-Window ABE", {"mode": "inlaid"}),
        ("abe_cp1041_abe8e_shifted", "CP1041-ABE8e PAM-Proximal Shifted Adenine Editor", {"mode": "inlaid"}),
        ("abe_makassar_hbb_variant", "HBB Makassar Variant Precision ABE8e-NRCH", {"mode": "inlaid"}),
        ("abe_cas12a_abe8e_tttv", "dCas12a-TadA8e T-Rich PAM Adenine Base Editor", {"mode": "inlaid"}),
        ("abe_dual_ac_bemax_editor", "A&C-BEmax Dual Adenine and Cytosine Base Editor", {"mode": "dual_ac"}),
        ("abe_space_dual_base_editor", "SPACE Synchronous A-to-G and C-to-T Base Editor", {"mode": "dual_ac"}),
        ("abe_tad_de_dual_deaminase", "TadDE Single-Domain Dual A+C Base Editor", {"mode": "dual_ac"}),
        ("abe_stem_dual_mutagenesis", "STEME Dual Base Editor for Directed Evolution", {"mode": "dual_ac"}),
        ("abe_pcsk9_splice_knockout", "PCSK9 Splice-Site Adenine Base Editing Complex", {"mode": "abe8e"}),
    ], ["ABE", "adenine base editor", "TadA8e", "ABE9", "inosine", "R-loop"], "dna-rna-crispr", "Base Editing Platforms", ["GO:0006281", "GO:0004000"], 1))

    # 09. Glycosylase Base Editors (CGBE / AYBE / gTBE / DAF-BE) (25)
    items.extend(_mk_group("09_cgbe_glycosylase_be", [
        ("cgbe1_apobec_eung_ctog", "CGBE1 rAPOBEC1-eUNG C-to-G Transversion Editor", {"mode": "cgbe"}),
        ("cgbe_minicgbe1_compact", "miniCGBE1 UGI-Free C-to-G Base Editor", {"mode": "cgbe"}),
        ("cgbe_rxrcc1_ber_recruiter", "CGBE-rXRCC1 BER-Recruiting C-to-G Base Editor", {"mode": "cgbe"}),
        ("cgbe_apobec3a_ung_high_eff", "hA3A-UNG High-Efficiency C-to-G Base Editor", {"mode": "cgbe"}),
        ("cgbe_udgx_abasic_trap", "UDGX-CBE Stable Abasic-Site Intermediate Editor", {"mode": "cgbe"}),
        ("cgbe_ancbe4_ung_c_to_g", "Anc-CGBE C-to-G Transversion Base Editor", {"mode": "cgbe"}),
        ("cgbe_rev1_tls_bypass_polymerase", "Rev1 Translesion Polymerase AP-Site C-to-G Bypass", {"mode": "cgbe"}),
        ("aybe_tada8e_mmpg_a_to_y", "AYBE TadA8e-mMPG Adenine Transversion Base Editor", {"mode": "aybe"}),
        ("aybe_v3_high_purity_atoc", "AYBEv3 Evolved MPG A-to-C/T Transversion Editor", {"mode": "aybe"}),
        ("aybe_acbe_adenine_to_cytosine", "ACBE High-Purity A-to-C Transversion Editor", {"mode": "aybe"}),
        ("aybe_aag_hx_excision_editor", "TadA8e-hAAG Hypoxanthine Excision Base Editor", {"mode": "aybe"}),
        ("aybe_alka_purine_glycosylase", "AlkA-Fused Adenine Transversion Base Editor", {"mode": "aybe"}),
        ("aybe_abasic_purine_bypass", "Purine AP-Site Transversion Resolution Complex", {"mode": "aybe"}),
        ("gtbe_engineered_ung_t_to_s", "gTBE Engineered Glycosylase T-to-G/C Base Editor", {"mode": "gtbe"}),
        ("gtbe_t_to_g_transversion", "gTBE-TtoG Thymine Transversion Base Editor", {"mode": "gtbe"}),
        ("ggbe_guanine_to_pyrimidine", "gGBE Evolved MPG Guanine Transversion Editor", {"mode": "gtbe"}),
        ("ggbe_g_to_c_direct_excision", "gGBE Direct Guanine-to-Cytosine Base Editor", {"mode": "gtbe"}),
        ("gtbe_tdg_mismatch_glycosylase", "TDG-nCas9 Engineered Thymine Glycosylase Editor", {"mode": "gtbe"}),
        ("gtbe_mbd4_cpg_glycosylase", "MBD4-nCas9 CpG Thymine Glycosylase Base Editor", {"mode": "gtbe"}),
        ("daf_cbe_deaminase_free_ctog", "DAF-CBE Deaminase-Free Direct Cytosine Editor", {"mode": "daf_free"}),
        ("daf_tbe_deaminase_free_ttog", "DAF-TBE Deaminase-Free Direct Thymine Editor", {"mode": "daf_free"}),
        ("daf_cdg_ung_direct_excision", "CDG-nCas9 Direct Cytosine Glycosylase Editor", {"mode": "daf_free"}),
        ("daf_tdg_direct_thymine_ap", "TDG-nCas9 Direct Thymine AP-Site Editor", {"mode": "daf_free"}),
        ("daf_be_zero_rna_deamination", "Deaminase-Free Glycosylase Zero-RNA-OT Editor", {"mode": "daf_free"}),
        ("daf_be_dual_transversion", "DAF-BE Dual Pyrimidine Transversion Complex", {"mode": "daf_free"}),
    ], ["CGBE", "AYBE", "gTBE", "DAF-BE", "glycosylase", "abasic site", "transversion"], "dna-rna-crispr", "Base Editing Platforms", ["GO:0006284", "GO:0019104"], 2))

    # 10. Mitochondrial dsDNA Base Editors (DdCBE: TALE Halves + Split DddA) (25)
    items.extend(_mk_group("10_ddcbe_mito_tale", [
        ("ddcbe_g1397_split_ddda", "DdCBE Split-DddA(G1397) TALE Mitochondrial Editor", {"mode": "g1397"}),
        ("ddcbe_g1397_nc_orientation", "DdCBE G1397-N / G1397-C Left-Right Orientation", {"mode": "g1397"}),
        ("ddcbe_g1397_cn_orientation", "DdCBE G1397-C / G1397-N Reverse Orientation", {"mode": "g1397"}),
        ("ddcbe_tc_motif_dsdna_edit", "DdCBE 5'-TC-3' dsDNA Cytosine Deamination Window", {"mode": "g1397"}),
        ("ddcbe_ugi_mt_ber_block", "DdCBE Dual-UGI Mitochondrial Uracil Protection", {"mode": "g1397"}),
        ("ddcbe_g1333_split_ddda", "DdCBE Split-DddA(G1333) TALE Mitochondrial Editor", {"mode": "g1333"}),
        ("ddcbe_g1333_spacing_14bp", "DdCBE G1333 14-bp Spacing Window Configuration", {"mode": "g1333"}),
        ("ddcbe_g1333_spacing_18bp", "DdCBE G1333 18-bp Spacing Window Configuration", {"mode": "g1333"}),
        ("ddcbe_ddda6_high_activity", "DdCBE-DddA6 Enhanced-Activity Mitochondrial Editor", {"mode": "g1333"}),
        ("ddcbe_ddda11_expanded_hc", "DdCBE-DddA11 Expanded 5'-HC-3' Context Editor", {"mode": "g1333"}),
        ("ddcbe_hifi_ddda_interface", "HiFi-DdCBE Split-Interface Low-Off-Target Editor", {"mode": "hifi"}),
        ("ddcbe_nes_nuclear_exclusion", "DdCBE-NES Nuclear-Export-Signal Off-Target Guard", {"mode": "hifi"}),
        ("ddcbe_ddda_i_inhibitor_guard", "DdCBE Co-Expressed DddI_A Immunity Guard", {"mode": "hifi"}),
        ("ddcbe_cox8a_mts_import", "COX8A-MTS Mitochondrial Matrix Import DdCBE", {"mode": "hifi"}),
        ("ddcbe_sod2_mts_dual_tale", "SOD2-MTS Dual-TALE Mitochondrial dsDNA Editor", {"mode": "hifi"}),
        ("ddcbe_monomeric_mddcbe", "mDdCBE Monomeric Single-TALE Mitochondrial Editor", {"mode": "monomeric"}),
        ("ddcbe_monomeric_full_ddda", "Monomeric Attenuated Full-Length DddA Editor", {"mode": "monomeric"}),
        ("ddcbe_chloroplast_ptdna_edit", "Plastid-Targeted DdCBE Chloroplast dsDNA Editor", {"mode": "monomeric"}),
        ("ddcbe_single_aav_mddcbe", "Single-AAV Compatible Monomeric mDdCBE", {"mode": "monomeric"}),
        ("ddcbe_nd4_lhon_modeling", "mtDNA MT-ND4 Pathogenic Modeling DdCBE", {"mode": "monomeric"}),
        ("ddcbe_zf_ddda_zinc_finger", "ZF-DdCBE Compact Zinc-Finger Split-DddA Editor", {"mode": "zf_ddcbe"}),
        ("ddcbe_zf_ddda_single_aav", "Single-AAV Compact ZF-DdCBE Mitochondrial Editor", {"mode": "zf_ddcbe"}),
        ("ddcbe_zf_taled_hybrid_mt", "Zinc-Finger-TALE Hybrid Mitochondrial dsDNA Editor", {"mode": "zf_ddcbe"}),
        ("ddcbe_zf_atp6_mt_correction", "MT-ATP6 Locus Zinc-Finger DdCBE Complex", {"mode": "zf_ddcbe"}),
        ("ddcbe_zf_nd1_mt_editing", "MT-ND1 Locus Zinc-Finger Split-DddA Editor", {"mode": "zf_ddcbe"}),
    ], ["DdCBE", "mitochondrial base editor", "TALE", "split DddA", "mtDNA", "dsDNA"], "organelles", "Mitochondrial Genome Editing", ["GO:0005739", "GO:0006281"], 3))

    # 11. Mitochondrial TALED & mitoBE (Circular mtDNA A-to-G / Strand BE) (25)
    items.extend(_mk_group("11_taled_mitobe_mito", [
        ("taled_split_staled_atog", "sTALED Split-DddA(E1347A) + TadA8e mtDNA Editor", {"mode": "staled"}),
        ("taled_dimeric_dtaled_atog", "dTALED Dimeric TALE-TadA8e Mitochondrial Editor", {"mode": "staled"}),
        ("taled_v28r_high_specificity", "TALED-V28R Reduced-Bystander Mitochondrial ABE", {"mode": "staled"}),
        ("taled_6r_narrow_window_mt", "TALED-6R Narrowed-Window mtDNA A-to-G Editor", {"mode": "staled"}),
        ("taled_tada8e_r111s_low_rna", "TALED(R111S) Low-RNA-Off-Target mtDNA Editor", {"mode": "staled"}),
        ("taled_d_loop_mt_targeting", "TALED Targeting Mitochondrial D-Loop Region", {"mode": "staled"}),
        ("taled_mt_trna_melas_repair", "TALED Targeting MT-TL1 MELAS tRNA Mutation", {"mode": "staled"}),
        ("taled_monomeric_mtaled_aav", "mTALED Monomeric Single-TALE mtDNA A-to-G Editor", {"mode": "mtaled"}),
        ("taled_mtaled_atp8_correction", "mTALED MT-ATP8 Mitochondrial Point Correction", {"mode": "mtaled"}),
        ("taled_mtaled_cox1_editing", "mTALED MT-CO1 Cytochrome Oxidase Editing", {"mode": "mtaled"}),
        ("taled_mtaled_cytb_editing", "mTALED MT-CYB Complex III Locus Editing", {"mode": "mtaled"}),
        ("taled_mtaled_nd5_editing", "mTALED MT-ND5 Complex I Locus Editing", {"mode": "mtaled"}),
        ("taled_mtaled_heteroplasmy_shift", "mTALED Therapeutic mtDNA Heteroplasmy Shift", {"mode": "mtaled"}),
        ("mitobe_muth_nickase_abe", "mitoABE TALE-MutH Nickase + TadA8e Strand Editor", {"mode": "mitobe_nick"}),
        ("mitobe_muth_nickase_cbe", "mitoCBE TALE-MutH Nickase + rAPOBEC1 Editor", {"mode": "mitobe_nick"}),
        ("mitobe_ntbspd6i_strand_select", "mitoBE Nt.BspD6I Strand-Selective mtDNA Editor", {"mode": "mitobe_nick"}),
        ("mitobe_heavy_strand_selective", "mitoBE Heavy-Strand Selective mtDNA Base Editing", {"mode": "mitobe_nick"}),
        ("mitobe_light_strand_selective", "mitoBE Light-Strand Selective mtDNA Base Editing", {"mode": "mitobe_nick"}),
        ("mitobe_merrf_trna_lys_repair", "mitoBE MT-TK MERRF Mutation Strand Correction", {"mode": "mitobe_nick"}),
        ("mitobe_leigh_syndrome_atp6", "mitoBE Leigh Syndrome MT-ATP6 Heteroplasmy Shift", {"mode": "mitobe_nick"}),
        ("mitobe_ddda_free_ssdna_deam", "DddA-Free Nickase-Coupled Mitochondrial Base Editor", {"mode": "mitobe_nick"}),
        ("mitobe_mito_talen_depletion", "mitoTALEN Mutant mtDNA Heteroplasmy Depletion", {"mode": "mtaled"}),
        ("mitobe_mtzfn_heteroplasmy", "mtZFN Zinc-Finger Mutant mtDNA Elimination", {"mode": "mtaled"}),
        ("mitobe_circular_mtdna_map", "Circular 16.6-kb mtDNA OXPHOS Editing Map", {"mode": "staled"}),
        ("mitobe_dual_ac_mt_editor", "Dual A+C Mitochondrial Base Editing Complex", {"mode": "staled"}),
    ], ["TALED", "mitoBE", "mtDNA", "heteroplasmy", "OXPHOS", "MutH"], "organelles", "Mitochondrial Genome Editing", ["GO:0005739", "GO:0006281"], 4))

    # 12. Base-Editing Activity Window & Bystander Profile Diagram (25)
    items.extend(_mk_group("12_base_edit_window_kinetics", [
        ("bewin_narrow_pos5_6_abe9", "Ultra-Narrow 2-nt Base-Editing Window (Pos 5-6)", {"mode": "narrow"}),
        ("bewin_narrow_ye1_pos5_7", "YE1-CBE Narrowed 3-nt Editing Window (Pos 5-7)", {"mode": "narrow"}),
        ("bewin_bystander_free_single", "Bystander-Free Single-Base Precision Profile", {"mode": "narrow"}),
        ("bewin_allele_specific_snp", "Allele-Specific SNP Discrimination Window", {"mode": "narrow"}),
        ("bewin_high_edit_purity_bar", "High Edit-Purity (>98% Transition) Profile", {"mode": "narrow"}),
        ("bewin_canonical_pos4_8_cbe", "Canonical CBE Activity Window (Protospacer 4-8)", {"mode": "wide"}),
        ("bewin_wide_abe8e_pos3_9", "Broad ABE8e Activity Window (Protospacer 3-9)", {"mode": "wide"}),
        ("bewin_bystander_coedit_peak", "Target vs Bystander Co-Editing Peak Profile", {"mode": "wide"}),
        ("bewin_cpg_island_hyperedit", "Multi-Cytosine CpG Editing Window Spectrum", {"mode": "wide"}),
        ("bewin_saturation_mutagenesis", "Base-Editor Tiling Saturation Mutagenesis Window", {"mode": "wide"}),
        ("bewin_cp_cas9_shifted_pos8_12", "Circularly Permuted Cas9 Shifted Window (Pos 8-12)", {"mode": "shifted"}),
        ("bewin_pam_proximal_pos10_14", "PAM-Proximal Shifted Editing Window (Pos 10-14)", {"mode": "shifted"}),
        ("bewin_pam_distal_pos1_4", "PAM-Distal Extended Editing Window (Pos 1-4)", {"mode": "shifted"}),
        ("bewin_cas12a_distal_window", "Cas12a Base-Editor Distal Window (Pos 8-13)", {"mode": "shifted"}),
        ("bewin_inlaid_domain_window", "Domain-Inlaid Base Editor Shifted Activity Curve", {"mode": "shifted"}),
        ("bewin_dual_c_and_a_overlap", "Dual C-to-T & A-to-G Overlapping Activity Windows", {"mode": "dual"}),
        ("bewin_space_dual_profile", "SPACE Dual-Deaminase Editing Window Spectrum", {"mode": "dual"}),
        ("bewin_tadde_simultaneous", "TadDE Simultaneous Cytosine & Adenine Window", {"mode": "dual"}),
        ("bewin_cgbe_transversion_split", "CGBE C-to-G vs C-to-T Outcome Window Split", {"mode": "dual"}),
        ("bewin_aybe_purine_window", "AYBE A-to-C/T vs A-to-G Activity Window Curve", {"mode": "dual"}),
        ("bewin_rna_offtarget_compare", "DNA On-Target vs Transcriptome RNA Off-Target Bar", {"mode": "rna_ot"}),
        ("bewin_cas_independent_ssdna", "Cas-Independent R-Loop DNA Off-Target Assay", {"mode": "rna_ot"}),
        ("bewin_v106w_rna_reduction", "TadA8e-V106W Transcriptome Off-Target Suppression", {"mode": "rna_ot"}),
        ("bewin_secure_cbe_rna_audit", "SECURE-BE3 RNA Deamination Attenuation Profile", {"mode": "rna_ot"}),
        ("bewin_kinetics_deamination", "Base-Editing Deamination Kinetics Efficiency Curve", {"mode": "narrow"}),
    ], ["editing window", "bystander", "protospacer", "PAM", "base editing"], "signaling-arrows", "Base Editing Platforms", ["OBI:0000070", "EDAM:topic_0091"], 5))

    # 13. Cas12a (Cpf1) Staggered 5'-Overhang Cleavage (25)
    items.extend(_mk_group("13_cas12a_staggered", [
        ("cas12a_ascas12a_5prime_overhang", "AsCas12a Staggered 5-nt 5'-Overhang Cleavage", {"mode": "staggered"}),
        ("cas12a_lbcas12a_ruvc_cleavage", "LbCas12a Single-RuvC Staggered DNA Cleavage", {"mode": "staggered"}),
        ("cas12a_fncas12a_ttv_pam", "FnCas12a 5'-TTV PAM Staggered Nuclease", {"mode": "staggered"}),
        ("cas12a_mb2cas12a_relaxed_pam", "Mb2Cas12a Broad-PAM Staggered Endonuclease", {"mode": "staggered"}),
        ("cas12a_ultra_m537r_f870l", "AsCas12a-Ultra High-Activity Staggered Nuclease", {"mode": "staggered"}),
        ("cas12a_enas12a_expanded_pam", "enAsCas12a Expanded TTYN/VTTV PAM Nuclease", {"mode": "en_cas12a"}),
        ("cas12a_enas12a_hf1_fidelity", "enAsCas12a-HF1 High-Fidelity Staggered Nuclease", {"mode": "en_cas12a"}),
        ("cas12a_hypercas12a_dd", "hyperCas12a Engineered High-Efficiency Variant", {"mode": "en_cas12a"}),
        ("cas12a_imp_lbcas12a_variant", "impLbCas12a Improved Activity Endonuclease", {"mode": "en_cas12a"}),
        ("cas12a_er_cas12a_type_va", "ErCas12a Eubacterium rectale Type V-A Nuclease", {"mode": "en_cas12a"}),
        ("cas12a_crrna_array_selfproc", "Cas12a RNase Self-Processing Pre-crRNA Array", {"mode": "pre_crrna_array"}),
        ("cas12a_multiplex_4guide_array", "Cas12a 4-Guide Multiplex crRNA Processing", {"mode": "pre_crrna_array"}),
        ("cas12a_polii_crrna_transcript", "Pol II-Driven Cas12a Multiplex crRNA Array", {"mode": "pre_crrna_array"}),
        ("cas12a_dr_pseudoknot_handle", "Cas12a 5' Direct-Repeat Pseudoknot crRNA Handle", {"mode": "pre_crrna_array"}),
        ("cas12a_combinatorial_screen", "Cas12a Combinatorial Genetic Interaction Array", {"mode": "pre_crrna_array"}),
        ("cas12a_sticky_end_hdr_boost", "Cas12a PAM-Distal Sticky-End Re-Cleavage HDR", {"mode": "staggered"}),
        ("cas12a_collateral_trans_ssdna", "Cas12a Collateral ssDNA Trans-Cleavage Diagnostic", {"mode": "multiplex"}),
        ("cas12a_ruvc_sequential_cut", "Cas12a Sequential NTS then TS RuvC Cleavage", {"mode": "staggered"}),
        ("cas12a_nickase_r1226a_variant", "Cas12a(R1226A) Non-Target-Strand Nickase", {"mode": "en_cas12a"}),
        ("cas12a_dcas12a_epigenetic", "Catalytically Dead dCas12a Multiplex Binding", {"mode": "multiplex"}),
        ("cas12a_ts_overhang_18_23nt", "Cas12a +18/+23 nt Stepped Sticky-End Break", {"mode": "staggered"}),
        ("cas12a_at_rich_promoter_edit", "Cas12a AT-Rich Promoter & Intron Targeting", {"mode": "en_cas12a"}),
        ("cas12a_brcas12a_thermophilic", "BrCas12a Thermostable Type V-A Endonuclease", {"mode": "staggered"}),
        ("cas12a_os_cas12a_ortholog", "OsCas12a High-Specificity Ortholog Nuclease", {"mode": "multiplex"}),
        ("cas12a_crrna_no_tracrrna", "Minimal 42-nt Single crRNA (No tracrRNA) Cas12a", {"mode": "pre_crrna_array"}),
    ], ["Cas12a", "Cpf1", "staggered overhang", "TTTV PAM", "RuvC", "crRNA array"], "dna-rna-crispr", "Alternative & Compact Nucleases", ["GO:0004519", "SO:0000704"], 0))

    # 14. Hypercompact Cas12f / Cas12j (CasPhi) / Cas12i / Cas12b (25)
    items.extend(_mk_group("14_cas12_compact_family", [
        ("cas12f_un1cas12f1_homodimer", "Un1Cas12f1 (Cas14a1) Asymmetric Homodimer Nuclease", {"mode": "cas12f_dimer"}),
        ("cas12f_casmini_v3_1_compact", "CasMINI Engineered Hypercompact Dimeric Effector", {"mode": "cas12f_dimer"}),
        ("cas12f_ge41_sgrna_engineered", "Un1Cas12f1-ge4.1 Engineered sgRNA Complex", {"mode": "cas12f_dimer"}),
        ("cas12f_ascas12f1_422aa", "AsCas12f1 Ultra-Compact 422-aa Dimeric Nuclease", {"mode": "cas12f_dimer"}),
        ("cas12f_spacas12f_single_aav", "SpaCas12f Single-AAV Compact Genome Editor", {"mode": "cas12f_dimer"}),
        ("cas12f_oscas12f1_enhanced", "OsCas12f1 High-Activity Compact Dimer Nuclease", {"mode": "cas12f_dimer"}),
        ("cas12f_rhcas12f1_mammalian", "RhCas12f1 Mammalian-Active Compact Dimer", {"mode": "cas12f_dimer"}),
        ("cas12f_mini_abe_aav_fit", "Cas12f-TadA8e Single-AAV Mini Adenine Editor", {"mode": "cas12f_dimer"}),
        ("cas12j_casphi2_huge_phage", "Cas12j (CasPhi-2) 757-aa Huge-Phage Nuclease", {"mode": "casphi_mono"}),
        ("cas12j_v2_hypercompact_mono", "CasPhi-2 v2 Engineered Monomeric Nuclease", {"mode": "casphi_mono"}),
        ("cas12j_casphi3_ttbn_pam", "CasPhi-3 Broad-PAM Phage-Derived Endonuclease", {"mode": "casphi_mono"}),
        ("cas12j_single_aav_crrna_proc", "Cas12j Self-Processing Single-AAV Nuclease", {"mode": "casphi_mono"}),
        ("cas12j_epigenetic_dcasphi", "dCasPhi Hypercompact Epigenome Targeting Core", {"mode": "casphi_mono"}),
        ("cas12j_plant_protoplast_edit", "CasPhi Compact Plant Genome Editing Complex", {"mode": "casphi_mono"}),
        ("cas12i2_high_fidelity_mono", "High-Fidelity Engineered Cas12i2 Monomeric Endonuclease", {"mode": "cas12i"}),
        ("cas12i_max_high_efficiency", "Cas12iMax High-Efficiency TTN-PAM Nuclease", {"mode": "cas12i"}),
        ("cas12i1_crrna_processing", "Cas12i1 Autonomous crRNA-Processing Nuclease", {"mode": "cas12i"}),
        ("cas12i3_compact_therapeutics", "Cas12i3 Compact Clinical-Grade Endonuclease", {"mode": "cas12i"}),
        ("cas12i_base_editor_fusion", "dCas12i-TadA8e Compact Base Editor Fusion", {"mode": "cas12i"}),
        ("cas12b_bhcas12b_v4_att_pam", "BhCas12b v4 ATTN-PAM Thermostable Nuclease", {"mode": "cas12b"}),
        ("cas12b_bvcas12b_mammalian", "BvCas12b Mammalian-Active Type V-B Nuclease", {"mode": "cas12b"}),
        ("cas12b_aacas12b_dual_rna", "AaCas12b Dual-RNA Guided Endonuclease", {"mode": "cas12b"}),
        ("cas12l_caslambda_phage", "Cas12l (CasLambda) Compact Phage Endonuclease", {"mode": "casphi_mono"}),
        ("cas12m_interference_repression", "Cas12m Nuclease-Deficient DNA-Interference Complex", {"mode": "cas12i"}),
        ("cas12_compact_aav_size_gauge", "Hypercompact Cas12 Single-AAV Packaging Benchmark", {"mode": "cas12f_dimer"}),
    ], ["Cas12f", "CasMINI", "Cas12j", "CasPhi", "Cas12i", "Cas12b", "compact"], "dna-rna-crispr", "Alternative & Compact Nucleases", ["GO:0004519", "SO:0000704"], 1))

    # 15. Cas13 Collateral & Targeted RNA Cleavage (HEPN Domains) (25)
    items.extend(_mk_group("15_cas13_targeted_rna", [
        ("cas13a_lwacas13a_collateral", "LwaCas13a HEPN Collateral ssRNA Cleavage", {"mode": "collateral"}),
        ("cas13a_lbucas13a_hepn_dimer", "LbuCas13a External HEPN1-HEPN2 RNA Cleavage", {"mode": "collateral"}),
        ("cas13a_collateral_diagnostic", "Cas13a Collateral Reporter Trans-Cleavage Assay", {"mode": "sherlock"}),
        ("cas13a_multiplex_diagnostic", "Multiplex Cas13a/Cas13b Collateral RNA Detection", {"mode": "sherlock"}),
        ("cas13a_viral_rna_clearance", "Cas13a Antiviral ssRNA Genome Degradation", {"mode": "collateral"}),
        ("cas13b_pspcas13b_knockdown", "PspCas13b Targeted Mammalian mRNA Knockdown", {"mode": "collateral"}),
        ("cas13b_bzcas13b_collateral", "BzCas13b HEPN-Activated Collateral RNase", {"mode": "collateral"}),
        ("cas13d_rfxcas13d_casrx", "RfxCas13d (CasRx) Compact RNA-Targeting Complex", {"mode": "collateral"}),
        ("cas13d_casrx_splice_mod", "dCasRx Splicing-Exclusion Isoform Modulation", {"mode": "targeted_hf"}),
        ("cas13d_hfcas13d_low_collat", "hfCas13d High-Fidelity Minimal-Collateral RNase", {"mode": "targeted_hf"}),
        ("cas13x1_mini_775aa_rnase", "Cas13X.1 Ultra-Compact 775-aa RNA Endonuclease", {"mode": "targeted_hf"}),
        ("cas13y_compact_rna_editor", "Cas13Y Hypercompact Targeted RNA Nuclease", {"mode": "targeted_hf"}),
        ("cas13bt_ultracompact_aav", "Cas13bt Single-AAV Ultracompact RNA Effector", {"mode": "targeted_hf"}),
        ("cas13_hfcas13x_targeted_only", "hfCas13X Targeted-Only Shielded-HEPN Nuclease", {"mode": "targeted_hf"}),
        ("cas13_dju_high_fidelity", "DjCas13d Low-Collateral Transcript Knockdown", {"mode": "targeted_hf"}),
        ("cas13_repair_dcas13b_adar2", "REPAIR dCas13b-ADAR2dd A-to-I RNA Base Editor", {"mode": "rna_base_edit"}),
        ("cas13_repairv2_high_spec", "REPAIRv2 High-Specificity A-to-I RNA Base Editor", {"mode": "rna_base_edit"}),
        ("cas13_rescue_c_to_u_editor", "RESCUE Evolved ADAR2dd C-to-U RNA Base Editor", {"mode": "rna_base_edit"}),
        ("cas13_rescues_low_ot_rna", "RESCUE-S Reduced-Off-Target C-to-U RNA Editor", {"mode": "rna_base_edit"}),
        ("cas13_mx_mini_adar_aav", "mxABE Compact Cas13X-ADAR2dd Single-AAV Editor", {"mode": "rna_base_edit"}),
        ("cas13_m6a_dcas13_mettl3", "dCas13-METTL3 Programmable m6A Epitranscriptomics", {"mode": "rna_base_edit"}),
        ("cas13_alkbh5_m6a_eraser", "dCas13-ALKBH5 Site-Specific m6A RNA Eraser", {"mode": "rna_base_edit"}),
        ("cas13_pacman_antiviral_array", "PAC-MAN Cas13d Multiplex Antiviral crRNA Array", {"mode": "sherlock"}),
        ("cas13_carmen_microfluidic_rna", "CARMEN Combinatorial Cas13 Multiplex Detection", {"mode": "sherlock"}),
        ("cas13_csm6_signal_amplifier", "Cas13-Csm6 Cyclic-Oligoadenylate Signal Cascade", {"mode": "sherlock"}),
    ], ["Cas13", "CasRx", "HEPN", "collateral cleavage", "REPAIR", "RESCUE", "RNA editing"], "dna-rna-crispr", "RNA-Targeting & Diagnostic Nucleases", ["GO:0004540", "SO:0000234"], 2))

    # 16. Compact TnpB & IscB Omega-RNA Guided Nucleases (25)
    items.extend(_mk_group("16_tnpb_omega_rna", [
        ("tnpb_isdra2_omega_rna", "ISDra2 TnpB (~408 aa) Omega-RNA Guided Nuclease", {"mode": "tnpb"}),
        ("tnpb_tam_ttgat_recognition", "ISDra2 TnpB 5'-TTGAT TAM Target Recognition", {"mode": "tnpb"}),
        ("tnpbmax_engineered_mammalian", "TnpBmax Engineered High-Activity Omega Nuclease", {"mode": "tnpb"}),
        ("tnpb_isaam1_ortholog", "ISAam1 TnpB Mammalian-Active Compact Nuclease", {"mode": "tnpb"}),
        ("tnpb_isymu1_compact_nuclease", "ISYmu1 TnpB Ultra-Compact Omega-RNA Endonuclease", {"mode": "tnpb"}),
        ("tnpb_single_aav_allinone", "Single-AAV All-in-One TnpB + Omega-RNA Vector", {"mode": "tnpb"}),
        ("tnpb_ruvc_staggered_cleavage", "TnpB Single-RuvC Staggered DNA Cleavage Complex", {"mode": "tnpb"}),
        ("iscb_ogeuiscb_496aa_nuclease", "OgeuIscB (~496 aa) Ancestral Cas9 Omega Nuclease", {"mode": "iscb"}),
        ("iscb_eniscb_enhanced_variant", "enIscB Engineered High-Efficiency Omega Nuclease", {"mode": "iscb"}),
        ("iscb_hnh_ruvc_blunt_dsb", "IscB Dual HNH + RuvC Blunt-End DNA Cleavage", {"mode": "iscb"}),
        ("iscb_tam_nwrgaa_binding", "IscB 3' TAM Recognition and Omega-RNA R-Loop", {"mode": "iscb"}),
        ("iscb_single_aav_nuclease", "Single-AAV Compact IscB + Omega-RNA Complex", {"mode": "iscb"}),
        ("iscb_icbe_compact_cbe", "miCBE Compact IscB-Derived Cytosine Base Editor", {"mode": "tnpb_be"}),
        ("iscb_iabe_compact_abe", "miABE Compact IscB-TadA8e Single-AAV Base Editor", {"mode": "tnpb_be"}),
        ("tnpb_mini_abe_tada8e", "TnpB-TadA8e Ultra-Compact Adenine Base Editor", {"mode": "tnpb_be"}),
        ("tnpb_mini_cbe_apobec", "dTnpB-APOBEC Ultra-Compact Cytosine Base Editor", {"mode": "tnpb_be"}),
        ("tnpb_dtnpb_krab_repressor", "dTnpB-KRAB Single-AAV Epigenetic Repressor", {"mode": "tnpb_be"}),
        ("tnpb_dtnpb_vpr_activator", "dTnpB-VPR Compact Transcriptional Activator", {"mode": "tnpb_be"}),
        ("tnpb_is200_is605_transposon", "IS200/IS605 Transposon-Encoded TnpB Origin", {"mode": "transposon_origin"}),
        ("tnpb_re_rna_right_end_origin", "Omega-RNA Derived from Transposon Right-End (RE)", {"mode": "transposon_origin"}),
        ("tnpb_tnpa_peel_and_paste", "TnpA Peel-and-Paste Transposase + TnpB Retention", {"mode": "transposon_origin"}),
        ("tnpb_evolution_to_cas12", "TnpB-to-Cas12 Evolutionary Lineage Architecture", {"mode": "transposon_origin"}),
        ("iscb_evolution_to_cas9", "IscB-to-Cas9 Evolutionary Ancestor Architecture", {"mode": "transposon_origin"}),
        ("tnpb_omega_rna_trimmed", "Trimmed Minimal Omega-RNA Scaffold Optimization", {"mode": "tnpb"}),
        ("iscb_nickase_d61a_editor", "IscB(D61A) Compact Nickase Base-Editing Chassis", {"mode": "iscb"}),
    ], ["TnpB", "IscB", "omega-RNA", "reRNA", "TAM", "IS200/IS605", "compact"], "dna-rna-crispr", "Omega-RNA & Ancestral Nucleases", ["GO:0004519", "SO:0000655"], 3))

    # 17. Eukaryotic Fanzor (Fz1 / Fz2) Omega-RNA Nucleases (25)
    items.extend(_mk_group("17_fanzor_eukaryotic", [
        ("fanzor_spufz1_eukaryotic", "SpuFz1 Eukaryotic Fungal Fanzor1 Omega Nuclease", {"mode": "fz1"}),
        ("fanzor_gtfz1_algal_nuclease", "GtFz1 Guillardia Algal Fanzor1 Omega-RNA Complex", {"mode": "fz1"}),
        ("fanzor_mmefz1_clam_ortholog", "MmeFz1 Metazoan Mollusk Fanzor1 Endonuclease", {"mode": "fz1"}),
        ("fanzor_ppafz1_amoeba_fz1", "PpaFz1 Amoebozoa Fanzor1 Omega-RNA Nuclease", {"mode": "fz1"}),
        ("fanzor_fz1_tam_recognition", "Fanzor1 5' TAM Recognition on Chromatinized DNA", {"mode": "fz1"}),
        ("fanzor_fz1_staggered_ruvc", "Fanzor1 RuvC Staggered Eukaryotic DNA Cleavage", {"mode": "fz1"}),
        ("fanzor_fz1_omega_pseudoknot", "Fanzor1 Folded Eukaryotic Omega-RNA Scaffold", {"mode": "fz1"}),
        ("fanzor_fz2_nlovfz2_viral", "NlovFz2 Giant-Virus Compact Fanzor2 Nuclease", {"mode": "fz2_viral"}),
        ("fanzor_fz2_ultracompact_450aa", "Fanzor2 Ultra-Compact Single-AAV Omega Nuclease", {"mode": "fz2_viral"}),
        ("fanzor_fz2_compact_omega_rna", "Fanzor2 Streamlined Compact Omega-RNA Architecture", {"mode": "fz2_viral"}),
        ("fanzor_fz2_eukaryotic_edit", "Fanzor2 Mammalian-Optimized Genome Editor", {"mode": "fz2_viral"}),
        ("fanzor_fz2_low_immunogenicity", "Eukaryotic-Origin Fanzor2 Low-Immunogenicity Chassis", {"mode": "fz2_viral"}),
        ("fanzor_fz2_symbiotic_virus", "Giant-Virus Encoded Fanzor2 Transposon Effector", {"mode": "fz2_viral"}),
        ("fanzor_endogenous_nls_import", "Fanzor Endogenous NLS Nuclear Pore Import", {"mode": "nls_nuclear"}),
        ("fanzor_nuclear_chromatin_scan", "Fanzor Nuclear Chromatin TAM Scanning Complex", {"mode": "nls_nuclear"}),
        ("fanzor_intron_spliced_gene", "Intron-Containing Eukaryotic Fanzor Transposon", {"mode": "nls_nuclear"}),
        ("fanzor_engineered_hf_spufz1", "Engineered High-Activity SpuFz1-v2 Variant", {"mode": "nls_nuclear"}),
        ("fanzor_human_cell_indel", "Fanzor Human Genomic Locus Indel Induction", {"mode": "nls_nuclear"}),
        ("fanzor_fz_tada8e_mini_abe", "dFanzor-TadA8e Compact Eukaryotic Base Editor", {"mode": "fz_be"}),
        ("fanzor_fz_cbe_cytosine", "dFanzor-APOBEC Compact Eukaryotic Cytosine Editor", {"mode": "fz_be"}),
        ("fanzor_fz_krab_epigenome", "dFanzor-KRAB Compact Eukaryotic Epigenome Writer", {"mode": "fz_be"}),
        ("fanzor_fz_vpr_activator", "dFanzor-VPR Eukaryotic Transcriptional Activator", {"mode": "fz_be"}),
        ("fanzor_fz_single_aav_cargo", "Single-AAV Packaged Fanzor + Omega-RNA Vector", {"mode": "fz_be"}),
        ("fanzor_fz_no_collateral", "Fanzor Targeted-Only Cleavage (Zero Collateral)", {"mode": "fz1"}),
        ("fanzor_fz_horizontal_origin", "TnpB-to-Fanzor Eukaryotic Horizontal Transfer", {"mode": "fz2_viral"}),
    ], ["Fanzor", "Fz1", "Fz2", "eukaryotic", "omega-RNA", "TAM", "NLS"], "dna-rna-crispr", "Omega-RNA & Ancestral Nucleases", ["GO:0004519", "GO:0005634"], 4))

    # 18. CRISPR-Associated Transposases (CAST: Type I-F / Type V-K) (25)
    items.extend(_mk_group("18_cast_crispr_transposase", [
        ("cast_vchintegrate_type_if", "VchINTEGRATE Type I-F Cascade-TniQ-TnsABC CAST", {"mode": "type_if"}),
        ("cast_type_if_cascade_tniq", "Type I-F Cascade-TniQ Target DNA Docking", {"mode": "type_if"}),
        ("cast_type_if_unidirectional", "Type I-F CAST Unidirectional Cargo Insertion (~49 bp)", {"mode": "type_if"}),
        ("cast_type_if_tnsa_tnsb_cut", "TnsA/TnsB Cut-and-Paste Non-Cointegrate Insertion", {"mode": "type_if"}),
        ("cast_type_if_mammalian_evo", "Mammalian-Adapted Type I-F CAST with ClpX", {"mode": "type_if"}),
        ("cast_type_if_tnsc_atpase_ring", "TnsC AAA+ Heptameric ATPase Ring Assembly", {"mode": "type_if"}),
        ("cast_type_if_10kb_dsb_free", "Type I-F CAST 10-kb DSB-Free Cargo Integration", {"mode": "type_if"}),
        ("cast_type_if_multiplex_array", "Type I-F CAST Multiplex Transposon Insertion", {"mode": "type_if"}),
        ("cast_type_ib_cascade_cast", "Type I-B CRISPR-Associated Transposase System", {"mode": "type_if"}),
        ("cast_type_ic_compact_cascade", "Type I-C Compact Cascade CAST Insertion Complex", {"mode": "type_if"}),
        ("cast_shcast_type_vk_cas12k", "ShCAST Type V-K Cas12k-TniQ-TnsBC Transposase", {"mode": "type_vk"}),
        ("cast_shcast_s15_ribosomal_cof", "ShCAST Ribosomal Protein S15 Structural Cofactor", {"mode": "type_vk"}),
        ("cast_shcast_tnsc_filament", "Type V-K TnsC Helical Polymerization Filament", {"mode": "type_vk"}),
        ("cast_shcast_cointegrate_prod", "Type V-K ShCAST Replicative Cointegrate Product", {"mode": "type_vk"}),
        ("cast_shcast_60bp_downstream", "ShCAST 60-bp Downstream PAM Insertion Geometry", {"mode": "type_vk"}),
        ("cast_helix_nickase_tnsa_fuse", "HELIX Nicking-Homing Endonuclease Fused CAST", {"mode": "helix_cast"}),
        ("cast_helix_simple_insertion", "HELIX Single-Copy Cut-and-Paste CAST Integration", {"mode": "helix_cast"}),
        ("cast_evo_cast_phage_assisted", "evoCAST Phage-Assisted Evolved Human-Active CAST", {"mode": "helix_cast"}),
        ("cast_le_cargo_re_transposon", "Tn7-Like LE-Cargo-RE Programmable Donor Cassette", {"mode": "cargo_inserted"}),
        ("cast_target_immunity_tnsb", "TnsB Target-Immunity Preventing Double Insertion", {"mode": "cargo_inserted"}),
        ("cast_microbiome_in_situ_edit", "CAST In Situ Gut Microbiome Species-Specific Edit", {"mode": "cargo_inserted"}),
        ("cast_safe_harbor_transposon", "CAST DSB-Free Safe-Harbor Transposon Knock-In", {"mode": "cargo_inserted"}),
        ("cast_tandem_cargo_operon", "CAST Multi-Gene Metabolic Operon Integration", {"mode": "type_if"}),
        ("cast_cas12k_tracr_crrna", "Cas12k Single-Guide RNA Transposon Targeting", {"mode": "type_vk"}),
        ("cast_clpx_disassembly_factor", "ClpX Unfoldase Disassembling Post-Transposition CAST", {"mode": "helix_cast"}),
    ], ["CAST", "INTEGRATE", "ShCAST", "Cas12k", "TniQ", "TnsC", "transposase"], "dna-rna-crispr", "Programmable Recombinases", ["GO:0006313", "GO:0004803"], 5))

    # 19. CRISPRoff (dCas9-DNMT3A-DNMT3L-KRAB) Heritable Silencing (25)
    items.extend(_mk_group("19_crisproff_silencing", [
        ("crisproff_v2_1_dnmt3a_3l_krab", "CRISPRoff-v2.1 dCas9-DNMT3A-3L-KRAB Writer", {"mode": "crisproff_v2"}),
        ("crisproff_cpg_de_novo_5mc", "CRISPRoff De Novo CpG Island 5mC Methylation", {"mode": "crisproff_v2"}),
        ("crisproff_heritable_mitotic", "CRISPRoff Mitotically Heritable Epigenetic Memory", {"mode": "crisproff_v2"}),
        ("crisproff_transient_mrna_hit", "Transient Hit-and-Run CRISPRoff mRNA Silencing", {"mode": "crisproff_v2"}),
        ("crisproff_pcsk9_durable_off", "In Vivo LNP CRISPRoff Durable PCSK9 Silencing", {"mode": "crisproff_v2"}),
        ("crisproff_dnmt3a_3l_dimer", "DNMT3A Catalytic + DNMT3L Stimulatory Heterodimer", {"mode": "crisproff_v2"}),
        ("crisproff_single_epigenome_wr", "Single-Dose Permanent Epigenetic Gene Silencer", {"mode": "crisproff_v2"}),
        ("crisproff_zim3_krab_potent", "ZIM3-KRAB High-Potency Epigenetic Repressor", {"mode": "zim3_krab"}),
        ("crisproff_znf10_kox1_krab", "ZNF10 (KOX1) KRAB KAP1-Recruiting Repressor", {"mode": "zim3_krab"}),
        ("crisproff_kap1_setdb1_axis", "KRAB-KAP1-SETDB1 H3K9me3 Recruitment Axis", {"mode": "zim3_krab"}),
        ("crisproff_hp1_heterochromatin", "HP1-Alpha Heterochromatin Spreading Nucleation", {"mode": "zim3_krab"}),
        ("crisproff_krab_mecp2_bipartite", "dCas9-KRAB-MeCP2 Bipartite Chromatin Repressor", {"mode": "zim3_krab"}),
        ("crisproff_charms_compact_off", "CHARM Compact Epigenetic Silencer Recruiting Endogenous DNMT3A", {"mode": "zim3_krab"}),
        ("crisproff_ezh2_h3k27me3_prc2", "dCas9-EZH2 PRC2 H3K27me3 Polycomb Writer", {"mode": "ezh2_prc2"}),
        ("crisproff_fog1_nurd_complex", "dCas9-FOG1 NuRD Deacetylase Silencing Complex", {"mode": "ezh2_prc2"}),
        ("crisproff_mq1_prokaryotic_me", "dCas9-MQ1 High-Specificity CpG Methyltransferase", {"mode": "ezh2_prc2"}),
        ("crisproff_suntag_dnmt3a_array", "SunTag-DNMT3A Amplified CpG Methylation Array", {"mode": "ezh2_prc2"}),
        ("crisproff_split_dnmt3a_guard", "Split-DNMT3A Zero-Off-Target Epigenetic Writer", {"mode": "ezh2_prc2"}),
        ("crisproff_compacted_chromatin", "Compacted H3K9me3 + 5mC Closed Heterochromatin", {"mode": "compacted"}),
        ("crisproff_promoter_shutdown", "Methylated CpG Promoter Transcriptional Shutdown", {"mode": "compacted"}),
        ("crisproff_tau_mapt_silencing", "CNS Epigenetic Silencing of Pathogenic Locus", {"mode": "compacted"}),
        ("crisproff_prion_prnp_charm", "Compact Epigenetic Repression of Prion Locus", {"mode": "compacted"}),
        ("crisproff_enhancer_methylation", "Distal Enhancer Targeted 5mC Decommissioning", {"mode": "compacted"}),
        ("crisproff_dsb_free_knockout", "DSB-Free Reversible Epigenetic Gene Knockout", {"mode": "crisproff_v2"}),
        ("crisproff_multiplex_silencing", "Multiplex CRISPRoff Simultaneous Multi-Gene Off", {"mode": "compacted"}),
    ], ["CRISPRoff", "dCas9", "DNMT3A", "KRAB", "5mC", "epigenome editing", "silencing"], "dna-rna-crispr", "Epigenome Editing & Chromatin", ["GO:0006306", "GO:0045892"], 0))

    # 20. CRISPRon (dCas9-TET1) Demethylation & Epigenetic Reactivation (25)
    items.extend(_mk_group("20_crispron_activation", [
        ("crispron_dcas9_tet1_ms2", "CRISPRon dCas9-TET1cd + MS2-p65-Rta Reactivator", {"mode": "tet1_ms2"}),
        ("crispron_5mc_to_5hmc_oxid", "TET1 Dioxygenase Oxidation of 5mC to 5hmC", {"mode": "tet1_ms2"}),
        ("crispron_reversible_off_to_on", "CRISPRon Reversing Heritable CRISPRoff Silencing", {"mode": "tet1_ms2"}),
        ("crispron_fmr1_fragile_x_on", "dCas9-TET1 FMR1 CGG-Repeat Promoter Reactivation", {"mode": "tet1_ms2"}),
        ("crispron_mecp2_xi_reactivate", "dCas9-TET1 Inactive X-Chromosome Gene Awakening", {"mode": "tet1_ms2"}),
        ("crispron_imprinted_locus_on", "Targeted Demethylation of Imprinted ICR Locus", {"mode": "tet1_ms2"}),
        ("crispron_tumor_suppressor_on", "Epigenetic Reactivation of Methylated Promoter", {"mode": "tet1_ms2"}),
        ("crispron_suntag_tet1_array", "dCas9-SunTag-TET1 Amplified CpG Demethylation", {"mode": "suntag_tet1"}),
        ("crispron_suntag_tet1_vp64", "SunTag-TET1 + VP64 Synergistic Gene Awakening", {"mode": "suntag_tet1"}),
        ("crispron_gadd45a_ber_coupling", "TET1-GADD45a-TDG Active BER Demethylation", {"mode": "suntag_tet1"}),
        ("crispron_r2_loop_demethyl", "R-Loop Coupled Active Promoter CpG Demethylation", {"mode": "suntag_tet1"}),
        ("crispron_broad_cpg_clearing", "SunTag-TET1 Broad CpG Island Clearing Wave", {"mode": "suntag_tet1"}),
        ("crispron_direct_dcas9_tet1cd", "Direct dCas9-TET1cd Catalytic Demethylase Fusion", {"mode": "direct_tet1"}),
        ("crispron_dcas12a_tet1_array", "dCas12a-TET1 Multiplex Epigenetic Demethylator", {"mode": "direct_tet1"}),
        ("crispron_ros1_plant_demeth", "dCas9-ROS1 Plant Glycosylase DNA Demethylase", {"mode": "direct_tet1"}),
        ("crispron_enhancer_awakening", "Poised Enhancer Demethylation and Activation", {"mode": "direct_tet1"}),
        ("crispron_open_euchromatin", "Demethylated Open Euchromatin Nucleosome Spacing", {"mode": "demeth_wave"}),
        ("crispron_hbg_fetal_globin_on", "Epigenetic Reactivation of Fetal Globin Promoter", {"mode": "demeth_wave"}),
        ("crispron_oct4_reprogramming", "dCas9-TET1 Pluripotency Locus Demethylation", {"mode": "demeth_wave"}),
        ("crispron_bdnf_neuronal_on", "Neuronal Promoter Demethylation Reactivation", {"mode": "demeth_wave"}),
        ("crispron_5fc_5cac_excision", "5fC/5caC TDG-BER Complete Base Replacement", {"mode": "demeth_wave"}),
        ("crispron_nascent_mrna_burst", "Reactivated Promoter Nascent mRNA Transcription", {"mode": "tet1_ms2"}),
        ("crispron_cpg_island_unmeth", "Cleared Unmethylated CpG Island State", {"mode": "direct_tet1"}),
        ("crispron_bivalent_resolution", "Bivalent Promoter Resolution to Active State", {"mode": "suntag_tet1"}),
        ("crispron_memory_reset_switch", "Programmable Epigenetic Memory Reset Switch", {"mode": "demeth_wave"}),
    ], ["CRISPRon", "dCas9-TET1", "demethylation", "5hmC", "reactivation", "epigenome"], "dna-rna-crispr", "Epigenome Editing & Chromatin", ["GO:0080111", "GO:0045893"], 1))

    # 21. Histone Writers & Erasers (dCas9-p300, LSD1, HDAC3, PRDM9) (25)
    items.extend(_mk_group("21_histone_writers_erasers", [
        ("histone_dcas9_p300_h3k27ac", "dCas9-p300 Core Histone H3K27ac Acetyltransferase", {"mode": "p300_ac"}),
        ("histone_p300_distal_enhancer", "dCas9-p300 Distal Enhancer Acetylation Activation", {"mode": "p300_ac"}),
        ("histone_cbp_hat_domain_edit", "dCas9-CBP Histone Acetyltransferase Writer", {"mode": "p300_ac"}),
        ("histone_h3k27ac_super_enhancer", "Super-Enhancer H3K27ac Acetylation Nucleation", {"mode": "p300_ac"}),
        ("histone_kat2a_gcn5_h3k9ac", "dCas9-GCN5 (KAT2A) H3K9ac Promoter Writer", {"mode": "p300_ac"}),
        ("histone_h4k16ac_chromatin_open", "Targeted H4K16ac Chromatin Decompaction Writer", {"mode": "p300_ac"}),
        ("histone_p300_chromatin_access", "p300-Induced Nucleosome Eviction and Opening", {"mode": "p300_ac"}),
        ("histone_dcas9_lsd1_enhancer", "dCas9-LSD1 (KDM1A) H3K4me1/2 Enhancer Eraser", {"mode": "lsd1_erase"}),
        ("histone_lsd1_enhancer_decomm", "LSD1 Targeted Distal Enhancer Decommissioning", {"mode": "lsd1_erase"}),
        ("histone_kdm5a_jarid1a_eraser", "dCas9-KDM5A H3K4me3 Promoter Demethylase", {"mode": "lsd1_erase"}),
        ("histone_kdm6a_utx_h3k27_erase", "dCas9-UTX (KDM6A) H3K27me3 Polycomb Eraser", {"mode": "lsd1_erase"}),
        ("histone_jmjd2a_h3k9me3_erase", "dCas9-JMJD2A H3K9me3 Heterochromatin Eraser", {"mode": "lsd1_erase"}),
        ("histone_kdm4d_heterochrom_open", "dCas9-KDM4D Reversing H3K9me3 Chromatin Block", {"mode": "lsd1_erase"}),
        ("histone_dcas9_prdm9_h3k4me3", "dCas9-PRDM9 H3K4me3 Active Promoter Methyltransferase", {"mode": "prdm9_me"}),
        ("histone_dot1l_h3k79me_writer", "dCas9-DOT1L H3K79me Elongation Epigenome Writer", {"mode": "prdm9_me"}),
        ("histone_smyd3_h3k4_methyl", "dCas9-SMYD3 H3K4 Methylation Activator", {"mode": "prdm9_me"}),
        ("histone_suv39h1_h3k9me3_write", "dCas9-SUV39H1 H3K9me3 Repressive Writer", {"mode": "prdm9_me"}),
        ("histone_g9a_ehmt2_h3k9me2", "dCas9-G9a (EHMT2) H3K9me2 Silencing Writer", {"mode": "prdm9_me"}),
        ("histone_setd2_h3k36me3_body", "dCas9-SETD2 H3K36me3 Gene-Body Writer", {"mode": "prdm9_me"}),
        ("histone_dcas9_hdac3_deacetyl", "dCas9-HDAC3 Orientation-Dependent H3K27 Deacetylase", {"mode": "hdac_erase"}),
        ("histone_hdac8_sirt1_eraser", "dCas9-SIRT1 NAD-Dependent Histone Deacetylase", {"mode": "hdac_erase"}),
        ("histone_sid4x_sin3a_deacetyl", "dCas9-SID4X Sin3A/HDAC Corepressor Recruitment", {"mode": "hdac_erase"}),
        ("histone_bap1_h2ak119ub_erase", "dCas9-BAP1 H2AK119ub1 Deubiquitinase Eraser", {"mode": "hdac_erase"}),
        ("histone_ring1b_prc1_h2aub", "dCas9-RING1B PRC1 H2AK119ub1 Repressive Writer", {"mode": "prdm9_me"}),
        ("histone_combinatorial_ptm_code", "Combinatorial Histone Tail PTM Epigenome Editing", {"mode": "p300_ac"}),
    ], ["histone", "p300", "LSD1", "HDAC3", "PRDM9", "H3K27ac", "H3K4me3", "nucleosome"], "dna-rna-crispr", "Epigenome Editing & Chromatin", ["GO:0016570", "GO:0000786"], 2))

    # 22. CRISPRa / CRISPRi Multimodal Scaffolds (VPR, SAM, SunTag, KRAB) (25)
    items.extend(_mk_group("22_crispra_crispri_scaffolds", [
        ("crispra_dcas9_vpr_tripartite", "dCas9-VPR Tripartite VP64-p65-Rta Activator", {"mode": "vpr"}),
        ("crispra_mini_vpr_compact_aav", "dCas9-VPRmini Compact AAV-Compatible Activator", {"mode": "vpr"}),
        ("crispra_vp64_tetrameric_act", "dCas9-VP64 Classic Tetrameric Activation Domain", {"mode": "vpr"}),
        ("crispra_vp160_decameric_act", "dCas9-VP160 Extended Activation Tail Complex", {"mode": "vpr"}),
        ("crispra_cas12a_vpr_multiplex", "ddCas12a-VPR Multiplex Transcriptional Activator", {"mode": "vpr"}),
        ("crispra_haploinsufficiency_act", "CRISPRa Therapeutic Haploinsufficiency Rescue", {"mode": "vpr"}),
        ("crispra_sam_ms2_p65_hsf1", "CRISPRa-SAM Synergistic Activation Mediator (MS2)", {"mode": "sam_ms2"}),
        ("crispra_sph_suntag_p65_hsf1", "CRISPRa-SPH SunTag-p65-HSF1 Hyper-Activator", {"mode": "sam_ms2"}),
        ("crispra_sc_rna_ms2_pp7_dual", "Scaffold-RNA Dual MS2/PP7 Orthogonal Program", {"mode": "sam_ms2"}),
        ("crispra_mcp_vp64_aptamer_loop", "sgRNA 2.0 Tetraloop MS2-MCP-VP64 Recruitment", {"mode": "sam_ms2"}),
        ("crispra_orthogonal_act_repress", "Simultaneous Orthogonal CRISPRa + CRISPRi Circuit", {"mode": "sam_ms2"}),
        ("crispra_p65_hsf1_enhancer_act", "SAM p65-HSF1 Endogenous Locus Overexpression", {"mode": "sam_ms2"}),
        ("crispra_suntag_gcn4_scfv_vp64", "dCas9-SunTag GCN4x10 Recruiting scFv-VP64 Array", {"mode": "suntag"}),
        ("crispra_suntag_supernova_act", "SunTag Signal-Amplified Transcriptional Activator", {"mode": "suntag"}),
        ("crispra_suntag_gcn4_linker", "SunTag 22-aa Optimized GCN4 Epitope Scaffold", {"mode": "suntag"}),
        ("crispra_moon_tag_orthogonal", "MoonTag Orthogonal Nanobody Recruitment Scaffold", {"mode": "suntag"}),
        ("crispra_suntag_polii_recruit", "SunTag Mediated Mediator-Pol II Promoter Loading", {"mode": "suntag"}),
        ("crispra_suntag_multiplex_tf", "SunTag Lineage-Reprogramming Transcription Factor", {"mode": "suntag"}),
        ("crispri_dcas9_zim3_krab_block", "CRISPRi dCas9-ZIM3-KRAB Transcriptional Repressor", {"mode": "crispri_block"}),
        ("crispri_dcas9_kox1_krab_block", "CRISPRi dCas9-KOX1-KRAB Promoter Silencing", {"mode": "crispri_block"}),
        ("crispri_krab_mecp2_dual_rep", "CRISPRi dCas9-KRAB-MeCP2 Enhanced Repressor", {"mode": "crispri_block"}),
        ("crispri_steric_polii_roadblock", "CRISPRi Steric RNA Pol II Elongation Roadblock", {"mode": "crispri_block"}),
        ("crispri_tss_window_silencing", "CRISPRi Optimal TSS (+25 to +75 bp) Repression", {"mode": "crispri_block"}),
        ("crispri_genome_wide_screen", "Pooled Genome-Wide CRISPRi Essentiality Screen", {"mode": "crispri_block"}),
        ("crispri_lncrna_promoter_block", "CRISPRi Non-Coding lncRNA Promoter Silencing", {"mode": "crispri_block"}),
    ], ["CRISPRa", "CRISPRi", "VPR", "SAM", "SunTag", "ZIM3-KRAB", "dCas9"], "dna-rna-crispr", "Epigenome Editing & Chromatin", ["GO:0045893", "GO:0045892"], 3))

    # 23. Programmable 3D Chromatin Looping & CTCF/Enhancer Engineering (25)
    items.extend(_mk_group("23_chromatin_looping_3d", [
        ("loop3d_cloud9_aba_inducible", "CLOuD9 ABA-Inducible ABI1/PYL1 Chromatin Looping", {"mode": "cloud9"}),
        ("loop3d_cloud9_lcr_globin", "CLOuD9 Forced LCR-to-Globin Promoter Contact", {"mode": "cloud9"}),
        ("loop3d_rapamycin_fkbp_frb", "FKBP/FRB Chemical-Induced Enhancer-Promoter Loop", {"mode": "cloud9"}),
        ("loop3d_reversible_aba_washout", "Reversible Chemical Washout Chromatin Unlooping", {"mode": "cloud9"}),
        ("loop3d_synthetic_zinc_ldb1", "dCas9-LDB1 Self-Associating Enhancer Tether", {"mode": "cloud9"}),
        ("loop3d_cis_regulatory_rewire", "Programmable Cis-Regulatory Enhancer Rewiring", {"mode": "cloud9"}),
        ("loop3d_ladl_opto_cibn_cry2", "LADL Blue-Light Inducible CIBN/CRY2 Chromatin Loop", {"mode": "opto_ladl"}),
        ("loop3d_opto_enhancer_burst", "Optogenetic Enhancer-Promoter Transcription Burst", {"mode": "opto_ladl"}),
        ("loop3d_cibn_cry2_reversible", "Dark-Reversible Optogenetic 3D Genome Folding", {"mode": "opto_ladl"}),
        ("loop3d_casdrop_phase_condensate", "CasDrop Optogenetic Chromatin Phase-Condensate Pull", {"mode": "opto_ladl"}),
        ("loop3d_light_gated_tad_contact", "Light-Gated Intra-TAD Regulatory Contact", {"mode": "opto_ladl"}),
        ("loop3d_ctcf_cohesin_extrusion", "Convergent CTCF Anchor & Cohesin Loop Extrusion", {"mode": "cohesin_ctcf"}),
        ("loop3d_ctcf_boundary_inversion", "CRISPR CTCF Motif Inversion Rewiring TAD Boundary", {"mode": "cohesin_ctcf"}),
        ("loop3d_ctcf_methylation_evict", "CRISPRoff CTCF CpG Methylation Evicting Insulator", {"mode": "cohesin_ctcf"}),
        ("loop3d_tad_insulator_shield", "Engineered TAD Boundary Blocking Enhancer Hijacking", {"mode": "cohesin_ctcf"}),
        ("loop3d_dcas9_ctcf_artificial", "dCas9-CTCF Artificial Chromatin Boundary Block", {"mode": "cohesin_ctcf"}),
        ("loop3d_cohesin_smc1_smc3_ring", "SMC1/SMC3/RAD21 Cohesin Ring Loop Stabilization", {"mode": "cohesin_ctcf"}),
        ("loop3d_enhancer_hijack_model", "Oncogenic TAD Disruption Enhancer-Hijacking Model", {"mode": "cohesin_ctcf"}),
        ("loop3d_crispr_go_lamina_tether", "CRISPR-GO Nuclear Lamina Peripheral Tethering", {"mode": "cloud9"}),
        ("loop3d_crispr_go_cajal_body", "CRISPR-GO Programmable Cajal-Body Relocation", {"mode": "cloud9"}),
        ("loop3d_crispr_go_pml_body", "CRISPR-GO Nuclear PML-Body Spatial Repositioning", {"mode": "cloud9"}),
        ("loop3d_nuclear_pore_relocate", "Programmable Locus Tethering to Nuclear Pore", {"mode": "opto_ladl"}),
        ("loop3d_super_enhancer_hub", "Multi-Way 3D Super-Enhancer Chromatin Hub", {"mode": "opto_ladl"}),
        ("loop3d_hic_contact_enrichment", "Engineered 3D Chromatin Loop Contact Peak", {"mode": "cohesin_ctcf"}),
        ("loop3d_bivalent_loop_poising", "Poised Promoter-Enhancer 3D Chromatin Arch", {"mode": "cloud9"}),
    ], ["3D genome", "chromatin loop", "CLOuD9", "LADL", "CTCF", "cohesin", "TAD"], "dna-rna-crispr", "Epigenome Editing & Chromatin", ["GO:0006325", "GO:0005694"], 4))

    # 24. Homology-Directed Repair (HDR) with ssODN / dsDNA Donor (25)
    items.extend(_mk_group("24_hdr_template_knockin", [
        ("hdr_asymmetric_ssodn_donor", "HDR Asymmetric ssODN Single-Stranded Donor Repair", {"mode": "ssodn"}),
        ("hdr_symmetric_ssodn_point", "HDR Symmetric ssODN Point-Mutation Correction", {"mode": "ssodn"}),
        ("hdr_phosphorothioate_ssodn", "End-Protected Phosphorothioate ssODN HDR Donor", {"mode": "ssodn"}),
        ("hdr_rad51_filament_dloop", "RAD51 Nucleoprotein Filament D-Loop Strand Invasion", {"mode": "ssodn"}),
        ("hdr_sdsa_synthesis_annealing", "Synthesis-Dependent Strand Annealing (SDSA) HDR", {"mode": "ssodn"}),
        ("hdr_silent_pam_blocking_ssodn", "HDR ssODN with Silent PAM-Blocking Recut Guard", {"mode": "ssodn"}),
        ("hdr_long_ssdna_exon_ki", "Long ssDNA Donor Precision Exon Knock-In", {"mode": "ssodn"}),
        ("hdr_linear_dsdna_pcr_donor", "Linear dsDNA Homology-Arm Knock-In Template", {"mode": "dsdna_donor"}),
        ("hdr_tcts_truncated_cas9_donor", "tCTS End-Modified dsDNA Nuclear-Shuttle Donor", {"mode": "dsdna_donor"}),
        ("hdr_circular_plasmid_donor", "Double-Cut Circular Plasmid HDR Knock-In Donor", {"mode": "dsdna_donor"}),
        ("hdr_double_holliday_junction", "Double Holliday-Junction Canonical HDR Resolution", {"mode": "dsdna_donor"}),
        ("hdr_gfp_c_term_endogenous_tag", "Endogenous C-Terminal Fluorescent Tag HDR Knock-In", {"mode": "dsdna_donor"}),
        ("hdr_trac_car_nonviral_dsdna", "Non-Viral TRAC Locus CAR-T dsDNA HDR Knock-In", {"mode": "dsdna_donor"}),
        ("hdr_aav6_ssdna_hsc_donor", "AAV6-Delivered ssDNA HDR Donor in Primary HSCs", {"mode": "aav6_donor"}),
        ("hdr_aav6_tcell_car_knockin", "AAV6 High-Efficiency T-Cell Site-Specific Knock-In", {"mode": "aav6_donor"}),
        ("hdr_aav6_hbb_sickle_repair", "AAV6-Mediated HBB Beta-Globin HDR Gene Correction", {"mode": "aav6_donor"}),
        ("hdr_aav6_itr_homology_arms", "AAV6 ITR-Flanked 400-bp Homology-Arm Donor", {"mode": "aav6_donor"}),
        ("hdr_aav6_il2rg_scid_repair", "AAV6 IL2RG Therapeutic cDNA HDR Knock-In", {"mode": "aav6_donor"}),
        ("hdr_azd7648_dnapki_boost", "AZD7648 DNA-PKcs Inhibitor High-Efficiency HDR", {"mode": "dnapki_boost"}),
        ("hdr_m3814_nedisertib_hdr", "M3814 NHEJ Blockade Enhancing Precise HDR", {"mode": "dnapki_boost"}),
        ("hdr_2ip_dnapki_polqi_combo", "2iHDR Dual DNA-PKi + PolQi Ultra-Pure HDR", {"mode": "dnapki_boost"}),
        ("hdr_i53_53bp1_inhibitor_hdr", "i53 Ubiquitin-Variant 53BP1 Block Boosting HDR", {"mode": "dnapki_boost"}),
        ("hdr_cas9_ctip_resection_fuse", "Cas9-CtIP Resection-Promoting HDR Fusion", {"mode": "dnapki_boost"}),
        ("hdr_cas9_rad51_recruitment", "Cas9-BRC4 RAD51-Recruiting HDR Enhancement", {"mode": "ssodn"}),
        ("hdr_nickase_paired_hdr_clean", "Paired D10A Nickase Low-Indel HDR Knock-In", {"mode": "dsdna_donor"}),
    ], ["HDR", "ssODN", "dsDNA donor", "RAD51", "D-loop", "AAV6", "AZD7648"], "dna-rna-crispr", "DNA Repair & Knock-In Architecture", ["GO:0000724", "GO:0006302"], 5))

    # 25. NHEJ Error-Prone Ligation & HITI Targeted Insertion (25)
    items.extend(_mk_group("25_nhej_indel_repair", [
        ("nhej_ku70_ku80_end_synapsis", "Ku70/Ku80 Toroidal Ring DSB End Synapsis", {"mode": "ku_synapsis"}),
        ("nhej_dnapkcs_artemis_trim", "DNA-PKcs and Artemis End-Processing Complex", {"mode": "ku_synapsis"}),
        ("nhej_lig4_xrcc4_xlf_ligation", "DNA Ligase IV / XRCC4 / XLF Direct Ligation", {"mode": "ku_synapsis"}),
        ("nhej_53bp1_shieldin_guard", "53BP1-RIF1-Shieldin End-Resection Blockade", {"mode": "ku_synapsis"}),
        ("nhej_blunt_end_perfect_rejoin", "Error-Free Blunt DSB Re-Ligation Cycle", {"mode": "ku_synapsis"}),
        ("nhej_plus1_templated_ins", "Predictable +1 bp Staggered Templated Insertion", {"mode": "indel_ins"}),
        ("nhej_frameshift_ko_insertion", "Out-of-Frame +1/+2 bp Indel Gene Knockout", {"mode": "indel_ins"}),
        ("nhej_nmd_premature_stop_ko", "Frameshift Indel Triggering Nonsense-Mediated Decay", {"mode": "indel_ins"}),
        ("nhej_pol_mu_lambda_fillin", "Pol Mu / Pol Lambda Template-Independent Fill-In", {"mode": "indel_ins"}),
        ("nhej_bcl11a_enhancer_disrupt", "BCL11A Erythroid Enhancer Indel Disruption", {"mode": "indel_ins"}),
        ("nhej_small_deletion_scar", "Small 3-to-15 bp NHEJ Deletion Repair Scar", {"mode": "indel_del"}),
        ("nhej_exon_reframing_dmd", "DMD Exon Reframing via Targeted Indel Deletion", {"mode": "indel_del"}),
        ("nhej_dual_cut_exon_excision", "Dual-sgRNA NHEJ Intervening Exon Excision", {"mode": "indel_del"}),
        ("nhej_large_on_target_deletion", "Unintended Kilobase On-Target Deletion Risk", {"mode": "indel_del"}),
        ("nhej_splice_acceptor_ablation", "NHEJ Deletion Ablating Canonical Splice Acceptor", {"mode": "indel_del"}),
        ("nhej_chromothripsis_risk", "DSB-Induced Micronucleus & Chromothripsis Risk", {"mode": "indel_del"}),
        ("nhej_hiti_nondividing_ki", "HITI Homology-Independent Targeted Integration", {"mode": "hiti_ki"}),
        ("nhej_hiti_reverse_pam_lock", "HITI Reverse-Orientation PAM-Destroying Lock", {"mode": "hiti_ki"}),
        ("nhej_hiti_postmitotic_neuron", "HITI In Vivo Knock-In in Post-Mitotic Neurons", {"mode": "hiti_ki"}),
        ("nhej_hiti_retina_mertk_rescue", "HITI Retinal Photoreceptor Gene Knock-In", {"mode": "hiti_ki"}),
        ("nhej_sati_intron_targeting", "SATI Single-Homology-Arm Intron-Targeting Integration", {"mode": "hiti_ki"}),
        ("nhej_vslendr_aav_brain_ki", "vSLENDR In Vivo Post-Mitotic Brain Knock-In", {"mode": "hiti_ki"}),
        ("nhej_obligate_ligation_obligare", "ObLiGaRe NHEJ Directional Cassette Insertion", {"mode": "hiti_ki"}),
        ("nhej_ttr_liver_knockout", "In Vivo TTR Transthyretin NHEJ Gene Knockout", {"mode": "indel_ins"}),
        ("nhej_trbc_b2m_multiplex_ko", "Allogeneic CAR-T Multiplex NHEJ Knockout", {"mode": "indel_del"}),
    ], ["NHEJ", "Ku70/Ku80", "indel", "HITI", "frameshift", "DSB repair"], "dna-rna-crispr", "DNA Repair & Knock-In Architecture", ["GO:0006303", "GO:0006302"], 0))

    # 26. MMEJ (Alt-EJ / PolQ) & SSA Microhomology-Mediated Repair (25)
    items.extend(_mk_group("26_mmej_ssa_repair", [
        ("mmej_polq_microhomology_syn", "PolQ (Pol Theta) Microhomology-Mediated End Joining", {"mode": "polq_mmej"}),
        ("mmej_2to20bp_mh_annealing", "Short 2-20 bp Flanking Microhomology Annealing", {"mode": "polq_mmej"}),
        ("mmej_xpf_ercc1_flap_trim", "XPF-ERCC1 Non-Homologous 3'-Flap Excision", {"mode": "polq_mmej"}),
        ("mmej_predictable_mh_deletion", "Predictable Single-Copy Microhomology Deletion", {"mode": "polq_mmej"}),
        ("mmej_parp1_mre11_resection", "PARP1 and MRE11 Short-Range End Resection", {"mode": "polq_mmej"}),
        ("mmej_lig3_xrcc1_alt_ej", "DNA Ligase III / XRCC1 Alt-EJ Nick Sealing", {"mode": "polq_mmej"}),
        ("mmej_inframe_microduplication", "MMEJ Precision Collapse of Pathogenic Microduplication", {"mode": "polq_mmej"}),
        ("mmej_indelphi_predictable_del", "Machine-Learning Predictable MMEJ Deletion Outcome", {"mode": "polq_mmej"}),
        ("mmej_pitch_crispr_knockin", "CRISPR-PITCh Microhomology-Mediated Knock-In", {"mode": "pitch_ki"}),
        ("mmej_pitch_20bp_mh_arms", "PITCh Linearized Donor with 20-bp Microhomology Arms", {"mode": "pitch_ki"}),
        ("mmej_pitch_tag_integration", "PITCh Rapid Endogenous Epitope-Tag Integration", {"mode": "pitch_ki"}),
        ("mmej_hmej_hybrid_knockin", "HMEJ Homology-Mediated End Joining Hybrid Donor", {"mode": "pitch_ki"}),
        ("mmej_tmej_targeted_insert", "TMEJ PolQ-Driven Targeted Cassette Integration", {"mode": "pitch_ki"}),
        ("mmej_pitch_embryo_ki", "PITCh High-Efficiency Zygote Gene Knock-In", {"mode": "pitch_ki"}),
        ("mmej_ssa_rad52_heptamer", "SSA Single-Strand Annealing via RAD52 Heptamer", {"mode": "ssa_rad52"}),
        ("mmej_ssa_long_direct_repeat", "SSA Long Direct-Repeat Homology Collapse", {"mode": "ssa_rad52"}),
        ("mmej_ssa_extensive_resection", "EXO1/BLM Extensive 5'-to-3' Resection for SSA", {"mode": "ssa_rad52"}),
        ("mmej_ssa_alu_repeat_deletion", "Alu-Repeat Mediated SSA Large Chromosomal Deletion", {"mode": "ssa_rad52"}),
        ("mmej_ssa_reporter_assay", "SSA Dual-Repeat Fluorescent Repair Reporter", {"mode": "ssa_rad52"}),
        ("mmej_art558_polqi_blockade", "ART558 PolQ Inhibitor Blocking Alt-EJ Repair", {"mode": "polqi_block"}),
        ("mmej_novobiocin_polq_atpase", "Novobiocin PolQ Helicase-ATPase Inhibition", {"mode": "polqi_block"}),
        ("mmej_polqi_brca_synthetic", "PolQ Inhibition Preventing MMEJ Indel Byproducts", {"mode": "polqi_block"}),
        ("mmej_dual_dnapki_polqi_pure", "Dual DNA-PKi + PolQi Eliminating Indel Scars", {"mode": "polqi_block"}),
        ("mmej_polq_templated_ins", "PolQ Snap-Back Templated Insertion Signature", {"mode": "polq_mmej"}),
        ("mmej_polq_helicase_rpa_strip", "PolQ Helicase Stripping RPA from Resected ssDNA", {"mode": "polqi_block"}),
    ], ["MMEJ", "PolQ", "Alt-EJ", "PITCh", "SSA", "RAD52", "microhomology"], "dna-rna-crispr", "DNA Repair & Knock-In Architecture", ["GO:0097681", "GO:0045002"], 1))

    # 27. Safe-Harbor Locus Knock-In Cassettes (AAVS1, ROSA26, TRAC, CLYBL) (25)
    items.extend(_mk_group("27_safe_harbor_cassette", [
        ("safeharbor_aavs1_ppp1r12c", "AAVS1 (Chr19 PPP1R12C) Safe-Harbor Knock-In Cassette", {"mode": "standard_ki"}),
        ("safeharbor_rosa26_murine", "ROSA26 (Chr6) Universal Murine Knock-In Locus", {"mode": "standard_ki"}),
        ("safeharbor_ccr5_hiv_locus", "CCR5 (Chr3) Hematopoietic Safe-Harbor Knock-In", {"mode": "standard_ki"}),
        ("safeharbor_clybl_chr13_ipsc", "CLYBL (Chr13) High-Expression iPSC Safe Harbor", {"mode": "standard_ki"}),
        ("safeharbor_h11_hipp11_locus", "H11 (Hipp11) Intergenic Safe-Harbor Knock-In", {"mode": "standard_ki"}),
        ("safeharbor_tigre_igs7_locus", "TIGRE (Igs7) High-Level CNS Knock-In Locus", {"mode": "standard_ki"}),
        ("safeharbor_rogi1_shs_novel", "Rogi1 Intergenic Extragenic Safe-Harbor (SHS) Locus", {"mode": "standard_ki"}),
        ("safeharbor_chs4_insulated_ki", "cHS4-Insulated Anti-Silencing Safe-Harbor Cassette", {"mode": "insulated"}),
        ("safeharbor_ucoe_anti_silence", "A2UCOE Ubiquitous Chromatin-Opening Element KI", {"mode": "insulated"}),
        ("safeharbor_mar_sar_scaffold", "MAR/SAR Matrix-Attachment Insulated Transgene", {"mode": "insulated"}),
        ("safeharbor_ctcf_flanked_ki", "CTCF-Flanked Insulated Safe-Harbor Expression Unit", {"mode": "insulated"}),
        ("safeharbor_ipsc_neuronal_ins", "Differentiation-Stable Insulated iPSC Knock-In", {"mode": "insulated"}),
        ("safeharbor_trac_car_p2a_ki", "TRAC Locus CAR-P2A-Selection Bicistronic Knock-In", {"mode": "bicistronic_2a"}),
        ("safeharbor_b2m_hlae_hypoimm", "B2M Locus HLA-E Hypoimmune Knock-In Cassette", {"mode": "bicistronic_2a"}),
        ("safeharbor_t2a_suicide_icas9", "Transgene-T2A-iCasp9 Safety-Switch Knock-In", {"mode": "bicistronic_2a"}),
        ("safeharbor_ires_gfp_reporter", "Bicistronic Transgene-IRES-Reporter Safe Harbor", {"mode": "bicistronic_2a"}),
        ("safeharbor_dual_bidirectional", "Bidirectional EF1a/PGK Dual-Transgene Cassette", {"mode": "bicistronic_2a"}),
        ("safeharbor_teton_rtta_induc", "All-in-One rtTA Doxycycline-Inducible Safe-Harbor Cassette", {"mode": "tet_on"}),
        ("safeharbor_dox_ngn2_ipsc", "AAVS1 Dox-Inducible NGN2 Lineage-Programming KI", {"mode": "tet_on"}),
        ("safeharbor_teton_dcas9_krab", "CLYBL Inducible dCas9-KRAB iPSC Platform Line", {"mode": "tet_on"}),
        ("safeharbor_cumate_inducible", "Cumate-Inducible Safe-Harbor Expression Cassette", {"mode": "tet_on"}),
        ("safeharbor_sa_t2a_puro_trap", "Promoterless Splice-Acceptor SA-2A-Puro Trap KI", {"mode": "splice_trap"}),
        ("safeharbor_albumin_liver_ki", "Albumin Intron-1 Promoterless Hepatic Knock-In", {"mode": "splice_trap"}),
        ("safeharbor_endogenous_promoter", "Endogenous-Promoter Driven Splice-Trap Knock-In", {"mode": "splice_trap"}),
        ("safeharbor_landing_pad_bxb1", "Safe-Harbor Bxb1 attP Universal Landing Pad", {"mode": "standard_ki"}),
    ], ["safe harbor", "AAVS1", "ROSA26", "CCR5", "TRAC", "CLYBL", "knock-in", "cassette"], "dna-rna-crispr", "DNA Repair & Knock-In Architecture", ["SO:0000704", "SO:0005853"], 2))

    # 28. Cell-Cycle Gated DSB Repair Outcome Fork (HDR vs NHEJ vs MMEJ) (25)
    items.extend(_mk_group("28_repair_pathway_choice", [
        ("repair_triad_hdr_mmej_nhej", "DSB Repair Pathway Choice: HDR vs MMEJ vs NHEJ", {"mode": "triad"}),
        ("repair_resection_decision_pt", "End-Resection Fork: 53BP1 vs BRCA1/CtIP Decision", {"mode": "triad"}),
        ("repair_outcome_spectrum_wt", "Wild-Type SpCas9 Asynchronous Repair Distribution", {"mode": "triad"}),
        ("repair_cas12a_staggered_fork", "Cas12a Staggered-Break Repair Pathway Balance", {"mode": "triad"}),
        ("repair_primary_tcell_balance", "Primary Human T-Cell DSB Repair Pathway Ratio", {"mode": "triad"}),
        ("repair_hsc_quiescent_balance", "Long-Term HSC DSB Repair Outcome Profile", {"mode": "triad"}),
        ("repair_s_g2_hdr_permissive", "S/G2-Phase Cell-Cycle Permissive HDR Enrichment", {"mode": "s_g2_hdr"}),
        ("repair_nocodazole_g2m_sync", "G2/M Cell-Cycle Synchronization Boosting HDR", {"mode": "s_g2_hdr"}),
        ("repair_xl413_cdc7i_s_arrest", "XL413 Transient S-Phase Arrest HDR Enhancement", {"mode": "s_g2_hdr"}),
        ("repair_2i_hdr_90pct_purity", "DNA-PKi + PolQi Shifting Outcome to >90% HDR", {"mode": "s_g2_hdr"}),
        ("repair_p53_transient_guard", "Transient p53 Inhibition Preserving Edited Stem Cells", {"mode": "s_g2_hdr"}),
        ("repair_rad18_hdr_stimulation", "e18 (RAD18) Overexpression Favoring HDR over NHEJ", {"mode": "s_g2_hdr"}),
        ("repair_g1_nhej_dominant", "G1/G0 Non-Dividing NHEJ-Dominant Repair State", {"mode": "g1_nhej"}),
        ("repair_postmitotic_neuron_g0", "Post-Mitotic G0 Neuron NHEJ/HITI Repair Bias", {"mode": "g1_nhej"}),
        ("repair_hepatocyte_quiescent", "Quiescent Adult Hepatocyte NHEJ-Dominant State", {"mode": "g1_nhej"}),
        ("repair_cardiomyocyte_g0_fork", "Post-Mitotic Cardiomyocyte DSB Pathway Profile", {"mode": "g1_nhej"}),
        ("repair_53bp1_g1_end_protect", "G1-Phase 53BP1-RIF1 End Protection Toward NHEJ", {"mode": "g1_nhej"}),
        ("repair_high_indel_ko_mode", "Maximized NHEJ Frameshift Knockout Mode", {"mode": "g1_nhej"}),
        ("repair_cas9_geminin_sg2_deg", "Cas9-Geminin (hGem 1-110) G1 Degradation for HDR", {"mode": "geminin_degron"}),
        ("repair_cas9_cdt1_g1_restrict", "Cas9-Cdt1 G1-Restricted Nuclease Activity", {"mode": "geminin_degron"}),
        ("repair_apc_cdh1_ubiquitin", "APC/Cdh1 Cell-Cycle Gated Nuclease Clearance", {"mode": "geminin_degron"}),
        ("repair_geminin_pe_sync", "Cell-Cycle Gated Prime Editor Geminin Fusion", {"mode": "geminin_degron"}),
        ("repair_timed_rnp_s_phase", "S-Phase Timed RNP Electroporation HDR Boost", {"mode": "geminin_degron"}),
        ("repair_brca1_palb2_axis", "BRCA1-PALB2-BRCA2 S-Phase HDR Licensing", {"mode": "s_g2_hdr"}),
        ("repair_allele_zygosity_split", "Mono-Allelic vs Bi-Allelic HDR Outcome Balance", {"mode": "triad"}),
    ], ["repair choice", "cell cycle", "HDR", "NHEJ", "MMEJ", "Cas9-Geminin", "S/G2"], "signaling-arrows", "DNA Repair & Knock-In Architecture", ["GO:0006302", "GO:0007049"], 3))

    # 29. Lipid Nanoparticle (LNP) mRNA / RNP Delivery + Bilayer Fusion (25)
    items.extend(_mk_group("29_lnp_rnp_delivery", [
        ("lnp_cas9_mrna_sgrna_coencap", "Ionizable LNP Co-Encapsulating Cas9 mRNA + sgRNA", {"mode": "mrna_lnp"}),
        ("lnp_abe8e_mrna_liver_ttr", "Hepatotropic LNP Delivering ABE8e mRNA + sgRNA", {"mode": "mrna_lnp"}),
        ("lnp_pe_mrna_epegrna_vehicle", "LNP Co-Formulating Prime Editor mRNA + epegRNA", {"mode": "mrna_lnp"}),
        ("lnp_crisproff_mrna_transient", "Transient Hit-and-Run CRISPRoff mRNA LNP", {"mode": "mrna_lnp"}),
        ("lnp_ionizable_dlin_mc3_core", "Ionizable Cationic Lipid + DSPC + Cholesterol LNP", {"mode": "mrna_lnp"}),
        ("lnp_peg_dmg_stealth_corona", "PEG-Lipid Stealth Corona Hepatic LNP Formulation", {"mode": "mrna_lnp"}),
        ("lnp_biodegradable_ester_lipid", "Biodegradable Ester-Linker Ionizable Lipid LNP", {"mode": "mrna_lnp"}),
        ("lnp_preassembled_cas9_rnp", "LNP Encapsulating Pre-Assembled Cas9-sgRNA RNP", {"mode": "rnp_lnp"}),
        ("lnp_be_rnp_transient_pulse", "Base-Editor RNP LNP for Ultra-Low Off-Targets", {"mode": "rnp_lnp"}),
        ("lnp_pe_rnp_ssdna_codelivery", "LNP Co-Delivering Cas9-RNP + ssODN HDR Donor", {"mode": "rnp_lnp"}),
        ("lnp_zwitterionic_rnp_shell", "Zwitterionic Amphiphilic RNP-Compatible LNP", {"mode": "rnp_lnp"}),
        ("lnp_cas12a_rnp_nanoparticle", "Cas12a-crRNA RNP Lipid Nanoparticle Vehicle", {"mode": "rnp_lnp"}),
        ("lnp_sort_lung_cationic_dotap", "SORT-LNP Permanently Cationic Lung-Targeted Vehicle", {"mode": "sort_targeted"}),
        ("lnp_sort_spleen_anionic_18pa", "SORT-LNP Anionic Spleen-Targeted Editing Vehicle", {"mode": "sort_targeted"}),
        ("lnp_galnac_asgpr_hepatocyte", "GalNAc-Conjugated ASGPR Hepatocyte-Targeted LNP", {"mode": "sort_targeted"}),
        ("lnp_cd117_hsc_antibody_tlnp", "Anti-CD117 Antibody-Conjugated HSC-Targeted tLNP", {"mode": "sort_targeted"}),
        ("lnp_cd5_in_vivo_cart_tlnp", "Anti-CD5 T-Cell Targeted In Vivo Editing tLNP", {"mode": "sort_targeted"}),
        ("lnp_bone_marrow_tropic_lnp", "Bone-Marrow Tropic LNP for In Vivo HSC Editing", {"mode": "sort_targeted"}),
        ("lnp_apoe_ldlr_uptake_liver", "ApoE-Opsonized LDLR-Mediated Hepatic LNP Uptake", {"mode": "sort_targeted"}),
        ("lnp_endosomal_escape_ph_flip", "Acidic Endosome pH-Triggered LNP Membrane Fusion", {"mode": "endosomal_escape"}),
        ("lnp_inverted_hexagonal_hii", "Ionizable Lipid Inverted-Hexagonal Endosomal Escape", {"mode": "endosomal_escape"}),
        ("lnp_cytosolic_mrna_release", "Endosomal Escape Releasing Editor mRNA to Cytosol", {"mode": "endosomal_escape"}),
        ("lnp_endosomal_rnp_release", "pH-Responsive Endosomal Release of Active Cas9-RNP", {"mode": "endosomal_escape"}),
        ("lnp_intracellular_trafficking", "LNP Endocytic Uptake and Lysosomal Evasion", {"mode": "endosomal_escape"}),
        ("lnp_repeat_dosing_non_immun", "Repeat-Dosable Non-Viral LNP Genome Editor", {"mode": "mrna_lnp"}),
    ], ["LNP", "lipid nanoparticle", "SORT-LNP", "tLNP", "endosomal escape", "RNP", "mRNA"], "receptors-membranes", "Genome-Editor Delivery Vehicles", ["GO:0016020", "CHEBI:18059"], 4))

    # 30. Engineered Virus-Like Particles (eVLP / Gag-Editor Fusion) (25)
    items.extend(_mk_group("30_evlp_enveloped_vlp", [
        ("evlp_v4_mlv_gag_be_fusion", "v4 eVLP MLV Gag-Base-Editor Protease-Cleavable Particle", {"mode": "v4_evlp"}),
        ("evlp_cas9_rnp_transient", "eVLP Transient Cas9-RNP Protein Delivery Particle", {"mode": "v4_evlp"}),
        ("evlp_vsvg_pseudotyped_broad", "VSV-G Pseudotyped Broad-Tropism eVLP Vehicle", {"mode": "v4_evlp"}),
        ("evlp_baev_hsc_tcell_tropism", "BaEV-TR Pseudotyped HSC/T-Cell Tropic eVLP", {"mode": "v4_evlp"}),
        ("evlp_zero_viral_dna_safety", "DNA-Free Protein-Only eVLP Zero-Integration Vehicle", {"mode": "v4_evlp"}),
        ("evlp_gag_nes_protease_cleave", "Gag-3xNES-Linker-Editor Maturation Cleavage eVLP", {"mode": "v4_evlp"}),
        ("evlp_in_vivo_retinal_rpe65", "Subretinal eVLP Delivering Base Editor to RPE", {"mode": "v4_evlp"}),
        ("evlp_v3b_prime_editor_pe", "v3b PE-eVLP Delivering Full Prime Editor + epegRNA", {"mode": "pe_evlp"}),
        ("evlp_pe_evlp_coiled_coil", "Coiled-Coil Recruited Prime-Editor eVLP Particle", {"mode": "pe_evlp"}),
        ("evlp_pe_evlp_cns_brain", "Intracerebral PE-eVLP Brain Prime-Editing Particle", {"mode": "pe_evlp"}),
        ("evlp_pe_evlp_hepatic_iv", "Systemic IV PE-eVLP Hepatic Prime Editing", {"mode": "pe_evlp"}),
        ("evlp_pe_evlp_epegrna_pack", "MS2-Aptamer Enriched epegRNA Packaging in PE-eVLP", {"mode": "pe_evlp"}),
        ("evlp_pe_evlp_rnase_protect", "Enveloped Capsid Shielding epegRNA from RNases", {"mode": "pe_evlp"}),
        ("evlp_nipah_scfv_retargeted", "Nipah-F/G scFv Cell-Type Retargeted eVLP", {"mode": "retargeted_scfv"}),
        ("evlp_cd3_tcell_specific_vlp", "Anti-CD3 T-Cell Selective Retargeted eVLP", {"mode": "retargeted_scfv"}),
        ("evlp_cd19_bcell_directed", "Anti-CD19 Retargeted Envelope Glycoprotein eVLP", {"mode": "retargeted_scfv"}),
        ("evlp_her2_tumor_retargeted", "Receptor-Targeted scFv-Env Selective eVLP", {"mode": "retargeted_scfv"}),
        ("evlp_mutant_vsvg_k47q_retarg", "VSV-G(K47Q) Blinded + scFv Retargeted eVLP", {"mode": "retargeted_scfv"}),
        ("evlp_send_peg10_endogenous", "SEND Human Endogenous PEG10 Retrovirus-Like Particle", {"mode": "send_peg10"}),
        ("evlp_arc_capsid_mrna_shuttle", "Arc Endogenous Capsid-Like mRNA Delivery Vehicle", {"mode": "send_peg10"}),
        ("evlp_nanomedic_fkbp_frb_vlp", "NanoMEDIC FKBP/FRB Dimerized Cas9-RNP VLP", {"mode": "send_peg10"}),
        ("evlp_gesicle_vsvg_rnp_vesicle", "Gesicle VSV-G Enveloped Cas9-RNP Nanovesicle", {"mode": "send_peg10"}),
        ("evlp_hiv_gag_pol_maturation", "HIV-1 Gag-Pol Protease-Matured RNP eVLP", {"mode": "v4_evlp"}),
        ("evlp_mem_fusion_cytosol_drop", "Envelope Fusion Releasing Mature Editor RNPs", {"mode": "retargeted_scfv"}),
        ("evlp_low_immunogenic_human", "Humanized Endogenous-Capsid Low-Immunogenicity VLP", {"mode": "send_peg10"}),
    ], ["eVLP", "virus-like particle", "Gag-editor", "PE-eVLP", "SEND", "PEG10", "VSV-G"], "viruses-microbes", "Genome-Editor Delivery Vehicles", ["GO:0019028", "GO:0019031"], 5))

    # 31. AAV Serotype Capsid & Recombinant ssAAV / scAAV Genome (25)
    items.extend(_mk_group("31_aav_vector_capsid", [
        ("aav_aav2_canonical_capsid", "AAV2 Canonical Heparan-Sulfate Icosahedral Capsid", {"mode": "ssaav"}),
        ("aav_aav5_airway_liver_vector", "AAV5 Airway and Low-Seroprevalence Vector", {"mode": "ssaav"}),
        ("aav_aav6_hdr_template_capsid", "AAV6 Hematopoietic & T-Cell HDR Donor Vector", {"mode": "ssaav"}),
        ("aav_aav8_hepatotropic_vector", "AAV8 Hepatotropic Liver Gene-Editing Vector", {"mode": "ssaav"}),
        ("aav_aav9_cns_cardiac_capsid", "AAV9 CNS and Cardiac-Tropic Icosahedral Vector", {"mode": "ssaav"}),
        ("aav_anc80l65_ancestral_cap", "Anc80L65 In Silico Ancestral AAV Capsid", {"mode": "ssaav"}),
        ("aav_rh10_cns_neurotropic", "AAVrh10 Neurotropic Central Nervous System Vector", {"mode": "ssaav"}),
        ("aav_scaav_self_comp_hairpin", "scAAV Self-Complementary Double-Stranded Genome", {"mode": "scaav_hairpin"}),
        ("aav_scaav_rapid_onset_guide", "scAAV Rapid-Onset High-Expression sgRNA Vector", {"mode": "scaav_hairpin"}),
        ("aav_scaav_mutant_trs_itr", "scAAV Mutated Terminal Resolution Site (mTRS) ITR", {"mode": "scaav_hairpin"}),
        ("aav_scaav_compact_tnpb_cargo", "scAAV Packaging Ultra-Compact TnpB/Omega-RNA", {"mode": "scaav_hairpin"}),
        ("aav_scaav_dual_u6_pegrna", "scAAV Dual-U6 epegRNA Delivery Vector", {"mode": "scaav_hairpin"}),
        ("aav_phpeb_bbb_crossing_cap", "AAV-PHP.eB Blood-Brain-Barrier Crossing Capsid", {"mode": "bbb_engineered"}),
        ("aav_cap_b10_primate_bbb", "AAV.CAP-B10 Liver-Detargeted CNS-Tropic Capsid", {"mode": "bbb_engineered"}),
        ("aav_myoaav_rgd_muscle_cap", "MyoAAV RGD-Peptide Integrin-Targeted Muscle Capsid", {"mode": "bbb_engineered"}),
        ("aav_aavmyo_skeletal_cardiac", "AAVMYO Engineered Skeletal and Cardiac Vector", {"mode": "bbb_engineered"}),
        ("aav_vr_viii_peptide_display", "AAV VR-VIII Surface-Loop Peptide-Engineered Capsid", {"mode": "bbb_engineered"}),
        ("aav_bi_aav_brain_endothelia", "AAV-BI30 Brain Endothelial-Tropic Engineered Capsid", {"mode": "bbb_engineered"}),
        ("aav_7m8_intravitreal_retina", "AAV2-7m8 Intravitreal Pan-Retinal Capsid", {"mode": "bbb_engineered"}),
        ("aav_full_genome_cutaway", "Full Genome-Loaded AAV Icosahedral Cutaway", {"mode": "full_cutaway"}),
        ("aav_4_7kb_packaging_limit", "AAV 4.7-kb ITR-to-ITR Cargo Packaging Limit", {"mode": "full_cutaway"}),
        ("aav_episomal_concatemer", "Nuclear Circularized AAV Episomal Persistence", {"mode": "full_cutaway"}),
        ("aav_sacas9_single_vector", "All-in-One Single-AAV SaCas9 + sgRNA Vector", {"mode": "full_cutaway"}),
        ("aav_cjcas9_single_vector", "All-in-One Single-AAV CjCas9 + sgRNA Vector", {"mode": "full_cutaway"}),
        ("aav_nmecas9_compact_vector", "Single-AAV Nme2Cas9 High-Specificity Vector", {"mode": "full_cutaway"}),
    ], ["AAV", "AAV9", "AAV8", "AAV6", "MyoAAV", "scAAV", "ITR", "capsid"], "viruses-microbes", "Genome-Editor Delivery Vehicles", ["GO:0019028", "NCIT:C16266"], 0))

    # 32. Split-Intein Dual-AAV Reconstitution (Npu DnaE / Cfa / gp41-1) (25)
    items.extend(_mk_group("32_split_intein_dual_aav", [
        ("intein_npu_dnae_dual_aav_pe", "Npu DnaE Split-Intein Dual-AAV Prime Editor (v1PE)", {"mode": "pe_dual"}),
        ("intein_cfa_ultrafast_dual_pe", "Cfa Consensus-Fast Split-Intein Dual-AAV Prime Editor", {"mode": "pe_dual"}),
        ("intein_gp41_1_dual_aav_pe", "gp41-1 Ultra-Fast Split-Intein Dual-AAV PE3max", {"mode": "pe_dual"}),
        ("intein_v3em_pe_dual_aav", "v3em PE-AAV Optimized Dual-AAV Prime Editor", {"mode": "pe_dual"}),
        ("intein_split_1024_cas9_pe", "SpCas9 Split-1024 Intein Prime Editor Architecture", {"mode": "pe_dual"}),
        ("intein_split_573_cas9_pe", "SpCas9 Split-573 Intein Prime Editor Architecture", {"mode": "pe_dual"}),
        ("intein_cns_dual_aav9_pe", "Dual-AAV9 Split-Intein In Vivo Brain Prime Editing", {"mode": "pe_dual"}),
        ("intein_dual_aav_abe8e_liver", "Dual-AAV8 Split-Intein ABE8e In Vivo Base Editor", {"mode": "be_dual"}),
        ("intein_dual_aav_cbe4max", "Dual-AAV Split-Intein BE4max Cytosine Base Editor", {"mode": "be_dual"}),
        ("intein_dual_aav_progeria_abe", "Dual-AAV9 Split-Intein ABE Progeria Rescue", {"mode": "be_dual"}),
        ("intein_dual_aav_retina_abe", "Dual-AAV Split-Intein Retinal Base Editing", {"mode": "be_dual"}),
        ("intein_dual_aav_cardiac_abe", "Dual-AAV9 Split-Intein Cardiac Base Editing", {"mode": "be_dual"}),
        ("intein_dual_aav_crisproff", "Dual-AAV Split-Intein CRISPRoff Epigenome Writer", {"mode": "be_dual"}),
        ("intein_dual_aav_paste_bxb1", "Dual-AAV Split-Intein PASTE Large-Cargo Editor", {"mode": "be_dual"}),
        ("intein_trans_splicing_lariat", "Intein N-to-S Acyl Shift & Excised Intein Lariat", {"mode": "be_dual"}),
        ("intein_triple_aav_dystrophin", "Triple-AAV Orthogonal Split-Intein Mega-Cargo", {"mode": "triple_aav"}),
        ("intein_orthogonal_npu_gp41", "Orthogonal Npu + gp41-1 Triple-AAV Assembly", {"mode": "triple_aav"}),
        ("intein_triple_aav_pe_plus_int", "Triple-AAV Prime Editor + Serine Integrase + Donor", {"mode": "triple_aav"}),
        ("intein_triple_aav_abca4_usher", "Triple-AAV Split-Intein Oversized Gene Reconstitution", {"mode": "triple_aav"}),
        ("intein_dual_aav_trans_rna", "REVeRT Dual-AAV RNA Trans-Splicing Reconstitution", {"mode": "trans_splice_rna"}),
        ("intein_stitchr_ribozyme_rna", "StitchR Ribozyme-Catalyzed Dual-AAV mRNA Joining", {"mode": "trans_splice_rna"}),
        ("intein_itr_recomb_overlap", "Dual-AAV Overlapping ITR-Homology DNA Reconstitution", {"mode": "trans_splice_rna"}),
        ("intein_spliced_native_peptide", "Scarless Native Peptide-Bond Trans-Spliced Editor", {"mode": "trans_splice_rna"}),
        ("intein_split_degron_unpaired", "Unpaired Split-Intein Half Rapid Clearance Guard", {"mode": "trans_splice_rna"}),
        ("intein_unsplit_rt_trans_pe", "Untethered Split-RT Dual-AAV Prime Editor (sPE)", {"mode": "pe_dual"}),
    ], ["split-intein", "dual-AAV", "Npu DnaE", "Cfa", "gp41-1", "trans-splicing"], "proteins-molecules", "Genome-Editor Delivery Vehicles", ["GO:0016539", "GO:0019028"], 1))

    # 33. Lentiviral & Integrase-Deficient Lentivirus (IDLV) Delivery (25)
    items.extend(_mk_group("33_lentivirus_idlv", [
        ("lenti_3rd_gen_sin_vector", "3rd-Generation Self-Inactivating (SIN) Lentivirus", {"mode": "sin_lenti"}),
        ("lenti_vsvg_pseudotyped_core", "VSV-G Pseudotyped Conical-p24 Lentiviral Vector", {"mode": "sin_lenti"}),
        ("lenti_baev_hsc_transduction", "BaEV-Pseudotyped Primary HSC Lentiviral Vector", {"mode": "sin_lenti"}),
        ("lenti_rd114_tcell_vector", "RD114-TR Pseudotyped Hematopoietic Lentivirus", {"mode": "sin_lenti"}),
        ("lenti_allinone_cas9_sgrna", "All-in-One Lentiviral U6-sgRNA + EF1a-Cas9 Vector", {"mode": "sin_lenti"}),
        ("lenti_pooled_crispr_library", "Pooled Genome-Wide Lentiviral sgRNA Screening Library", {"mode": "sin_lenti"}),
        ("lenti_idlv_d64v_nonintegrat", "IDLV (Integrase D64V) Non-Integrating Circular Episome", {"mode": "idlv_episome"}),
        ("lenti_idlv_hdr_donor_template", "IDLV Non-Integrating Episomal HDR Donor Delivery", {"mode": "idlv_episome"}),
        ("lenti_idlv_transient_cas9", "IDLV Transient Episomal Cas9-sgRNA Pulse Delivery", {"mode": "idlv_episome"}),
        ("lenti_idlv_1ltr_2ltr_circle", "IDLV 1-LTR and 2-LTR Circular Episomal DNA", {"mode": "idlv_episome"}),
        ("lenti_idlv_zero_insert_mut", "IDLV Avoiding Insertional Mutagenesis Risk", {"mode": "idlv_episome"}),
        ("lenti_idlv_prime_editor_pulse", "IDLV Transient Episomal Prime-Editor Delivery", {"mode": "idlv_episome"}),
        ("lenti_provirus_sin_ltr_cas9", "Integrated SIN-LTR Provirus Expressing Cas9 + sgRNA", {"mode": "provirus_cassette"}),
        ("lenti_crispri_zim3_provirus", "Lentiviral ZIM3-KRAB-dCas9 CRISPRi Provirus", {"mode": "provirus_cassette"}),
        ("lenti_crispra_vpr_provirus", "Lentiviral dCas9-VPR CRISPRa Provirus Cassette", {"mode": "provirus_cassette"}),
        ("lenti_base_editor_screen", "Lentiviral Pooled Base-Editor Variant Screening Vector", {"mode": "provirus_cassette"}),
        ("lenti_prime_editor_sensor", "Lentiviral pegRNA + Target-Sensor Paired Library", {"mode": "provirus_cassette"}),
        ("lenti_tet_inducible_cas9", "Doxycycline-Inducible Lentiviral iCas9 Provirus", {"mode": "provirus_cassette"}),
        ("lenti_cropseq_3prime_ltr", "CROP-seq 3'-LTR Polyadenylated sgRNA Capture Vector", {"mode": "crop_seq"}),
        ("lenti_perturbseq_direct_cap", "Direct-Capture Perturb-seq CS1/CS2 sgRNA Vector", {"mode": "crop_seq"}),
        ("lenti_eccite_seq_multimodal", "ECCITE-seq Multimodal Lentiviral Perturbation Vector", {"mode": "crop_seq"}),
        ("lenti_dual_guide_epistasis", "Dual-sgRNA Lentiviral Genetic-Interaction Vector", {"mode": "crop_seq"}),
        ("lenti_lineage_barcode_trace", "Lentiviral Evolving CRISPR Lineage-Tracing Vector", {"mode": "crop_seq"}),
        ("lenti_wpre_cppt_enhancer", "cPPT/CTS + WPRE Post-Transcriptional Enhanced Vector", {"mode": "provirus_cassette"}),
        ("lenti_insulator_safe_provirus", "Insulated SIN Lentiviral Gene-Therapy Provirus", {"mode": "sin_lenti"}),
    ], ["lentivirus", "IDLV", "SIN-LTR", "p24 capsid", "CROP-seq", "Perturb-seq"], "viruses-microbes", "Genome-Editor Delivery Vehicles", ["GO:0019028", "NCIT:C14231"], 2))

    # 34. Electroporation, Nucleofection, Cell-Squeezing & Peptide RNP (25)
    items.extend(_mk_group("34_nonviral_rnp_delivery", [
        ("nonviral_rnp_electroporation", "Cas9-sgRNA RNP High-Voltage Electroporation Pore", {"mode": "electroporation"}),
        ("nonviral_nucleofection_tcell", "Primary T-Cell Nucleofection of Cas9-RNP + Donor", {"mode": "electroporation"}),
        ("nonviral_hsc_cd34_rnp_elec", "CD34+ HSC Ex Vivo Base-Editor RNP Electroporation", {"mode": "electroporation"}),
        ("nonviral_pe_rnp_electropore", "Prime-Editor RNP + Synthetic epegRNA Electroporation", {"mode": "electroporation"}),
        ("nonviral_biphasic_pulse_pore", "Reversible Biphasic-Pulse Plasma Membrane Pore", {"mode": "electroporation"}),
        ("nonviral_ipsc_gentle_elec", "Human iPSC Low-Toxicity RNP Electroporation", {"mode": "electroporation"}),
        ("nonviral_multiplex_rnp_elec", "Multiplex 3-Guide RNP Co-Electroporation", {"mode": "electroporation"}),
        ("nonviral_cell_squeeze_micro", "Microfluidic Cell-Squeezing Mechanoporation RNP", {"mode": "cell_squeeze"}),
        ("nonviral_constriction_shear", "Microfluidic Constriction Transient Membrane Disruption", {"mode": "cell_squeeze"}),
        ("nonviral_tcell_squeeze_viab", "High-Viability Primary T-Cell Mechanoporation", {"mode": "cell_squeeze"}),
        ("nonviral_nk_cell_squeeze_rnp", "Primary NK-Cell Microfluidic RNP Delivery", {"mode": "cell_squeeze"}),
        ("nonviral_hsc_squeeze_editing", "HSC Mechanoporation Preserving Transcriptome State", {"mode": "cell_squeeze"}),
        ("nonviral_acoustic_sonopore", "Ultrasound Microbubble Sonoporation RNP Uptake", {"mode": "cell_squeeze"}),
        ("nonviral_perc_amphiphilic_pep", "PERC Amphiphilic Peptide-Assisted RNP Delivery", {"mode": "cpp_peptide"}),
        ("nonviral_a5k_endosomolytic", "Endosomolytic Peptide-Mediated Cas9-RNP Shuttle", {"mode": "cpp_peptide"}),
        ("nonviral_tat_ha2_cpp_rnp", "TAT-HA2 Cell-Penetrating Peptide RNP Transduction", {"mode": "cpp_peptide"}),
        ("nonviral_supercharged_gfp_rnp", "Supercharged Cationic Protein-Tethered RNP Uptake", {"mode": "cpp_peptide"}),
        ("nonviral_cas9_6xnls_direct", "6xNLS Self-Delivering Direct-Entry Cas9-RNP", {"mode": "cpp_peptide"}),
        ("nonviral_ride_peptide_tcell", "Peptide-Mediated Non-Viral CAR-T RNP Engineering", {"mode": "cpp_peptide"}),
        ("nonviral_dna_nanoclew_rnp", "Rolling-Circle DNA Nanoclew Cas9-RNP Carrier", {"mode": "nanoclew"}),
        ("nonviral_crispr_gold_rnp", "CRISPR-Gold Nanoparticle RNP + ssDNA Co-Delivery", {"mode": "nanoclew"}),
        ("nonviral_plga_polymer_rnp", "Biodegradable Polymeric Nanoparticle RNP Capsule", {"mode": "nanoclew"}),
        ("nonviral_mesoporous_silica", "Mesoporous Silica Nanoparticle RNP Carrier", {"mode": "nanoclew"}),
        ("nonviral_engineered_exosome", "Engineered Extracellular Vesicle Cas9-RNP Shuttle", {"mode": "nanoclew"}),
        ("nonviral_nanoneedle_array_rnp", "Vertical Silicon Nanoneedle Direct RNP Injection", {"mode": "nanoclew"}),
    ], ["electroporation", "nucleofection", "RNP", "cell squeezing", "PERC peptide", "non-viral"], "receptors-membranes", "Genome-Editor Delivery Vehicles", ["GO:0016020", "OBI:0000070"], 3))

    # 35. Cre-LoxP Conditional Alleles (Floxed Exon, LSL STOP, FLEx/DIO) (25)
    items.extend(_mk_group("35_cre_loxp_conditional", [
        ("cre_floxed_exon_excision", "Cre-LoxP Floxed-Exon Conditional Knockout Excision", {"mode": "floxed_ko"}),
        ("cre_tissue_specific_cko", "Tissue-Specific Cre-Driven Conditional Deletion", {"mode": "floxed_ko"}),
        ("cre_creert2_tamoxifen_ko", "CreERT2 Tamoxifen-Inducible Floxed Exon Excision", {"mode": "floxed_ko"}),
        ("cre_tetrameric_synapse_del", "Cre Recombinase Tetramer Circular Loop-Out Excision", {"mode": "floxed_ko"}),
        ("cre_loxp_single_scar_allele", "Post-Cre Single-LoxP Excised Knockout Allele", {"mode": "floxed_ko"}),
        ("cre_split_cre_intersectional", "Split-Cre N/C Coincidence-Detector Conditional KO", {"mode": "floxed_ko"}),
        ("cre_self_excising_neo_cass", "Self-Excising ACN Selection Cassette Removal", {"mode": "floxed_ko"}),
        ("cre_lsl_lox_stop_lox_act", "Lox-STOP-Lox (LSL) Conditional Oncogene Activation", {"mode": "lsl_stop"}),
        ("cre_rosa26_lsl_tdtomato", "ROSA26-LSL-tdTomato Lineage-Tracing Reporter Allele", {"mode": "lsl_stop"}),
        ("cre_rosa26_lsl_cas9_mouse", "ROSA26-LSL-Cas9 Conditional In Vivo Editing Allele", {"mode": "lsl_stop"}),
        ("cre_lsl_kras_g12d_switch", "LSL-Kras(G12D) Conditional Transcriptional Activation", {"mode": "lsl_stop"}),
        ("cre_lsl_dtr_cell_ablation", "LSL-DTR Conditional Diphtheria-Toxin Cell Ablation", {"mode": "lsl_stop"}),
        ("cre_lsl_prime_editor_allele", "ROSA26-LSL-PE2 Conditional Prime-Editor Mouse", {"mode": "lsl_stop"}),
        ("cre_flex_dio_inverted_orf", "FLEx / DIO Double-Floxed Inverted Orientation Switch", {"mode": "flex_dio"}),
        ("cre_dio_loxp_lox2272_lock", "DIO LoxP/Lox2272 Irreversible Inversion-Excision", {"mode": "flex_dio"}),
        ("cre_do_cre_off_switch", "DO (Cre-OFF) Double-Floxed Sense-to-Antisense Switch", {"mode": "flex_dio"}),
        ("cre_coin_conditional_inversion", "COIN Conditional-by-Inversion Intronic Allele", {"mode": "flex_dio"}),
        ("cre_flex_aav_optogenetic", "AAV-FLEx Cre-Dependent Optogenetic/Chemogenetic ORF", {"mode": "flex_dio"}),
        ("cre_x_switch_exon_swap", "FLEx Conditional Wild-Type to Mutant Exon Swap", {"mode": "flex_dio"}),
        ("cre_brainbow_stochastic_lox", "Brainbow Stochastic Multicolor LoxP/Lox2272/LoxN", {"mode": "brainbow"}),
        ("cre_confetti_clonal_trace", "R26R-Confetti Multicolor Clonal Lineage Tracing", {"mode": "brainbow"}),
        ("cre_madm_interchromosomal", "MADM Cre-Mediated Inter-Chromosomal Mosaic Recombination", {"mode": "brainbow"}),
        ("cre_lox66_lox71_unidirect", "Lox66/Lox71 Mutated-Arm Unidirectional Integration", {"mode": "brainbow"}),
        ("cre_photoactivatable_pa_cre", "PA-Cre Optogenetic Blue-Light Conditional Switch", {"mode": "floxed_ko"}),
        ("cre_dcre_trimethoprim_deg", "DD-Cre Trimethoprim-Stabilized Conditional Switch", {"mode": "lsl_stop"}),
    ], ["Cre-LoxP", "floxed", "LSL", "FLEx", "DIO", "conditional allele", "Brainbow"], "dna-rna-crispr", "Site-Specific Recombinase Genetics", ["GO:0006310", "SO:0001023"], 4))

    # 36. Flp-FRT, Dre-Rox & Intersectional Multi-Recombinase Logic Gates (25)
    items.extend(_mk_group("36_flp_frt_dre_orthog", [
        ("recomb_cre_flp_and_gate", "Cre + Flp Intersectional Dual-STOP AND Logic Gate", {"mode": "and_gate"}),
        ("recomb_cre_on_flp_off_not", "INTRSECT Cre-ON / Flp-OFF Intersectional NOT Gate", {"mode": "and_gate"}),
        ("recomb_cre_off_flp_on_gate", "INTRSECT Cre-OFF / Flp-ON Subpopulation Switch", {"mode": "and_gate"}),
        ("recomb_cre_dre_intersectional", "Cre + Dre Dual-Recombinase Lineage AND Gate", {"mode": "and_gate"}),
        ("recomb_triple_cre_flp_dre", "Triple-Recombinase (Cre/Flp/Dre) Boolean Circuit", {"mode": "and_gate"}),
        ("recomb_sequential_lineage", "Sequential Dre-then-Cre Temporal Lineage Tracing", {"mode": "and_gate"}),
        ("recomb_fsf_lsl_dual_reporter", "FSF-LSL Dual-Recombinase Intersectional Reporter", {"mode": "and_gate"}),
        ("recomb_flpo_frt_excision", "FlpO-FRT Codon-Optimized Conditional Excision", {"mode": "flp_frt"}),
        ("recomb_flpo_ert2_inducible", "FlpO-ERT2 Tamoxifen-Inducible FRT Excision", {"mode": "flp_frt"}),
        ("recomb_frt_stop_frt_fsf", "FRT-STOP-FRT (FSF) Conditional Gene Activation", {"mode": "flp_frt"}),
        ("recomb_f_dio_frt_f5_flex", "fDIO FRT/F5 Double-Flanked Inverted Orientation", {"mode": "flp_frt"}),
        ("recomb_flp_selection_removal", "Flp-Mediated Excision of FRT-Flanked Selection Marker", {"mode": "flp_frt"}),
        ("recomb_dre_rox_excision", "Dre-Rox Orthogonal Tyrosine Recombinase Excision", {"mode": "dre_rox"}),
        ("recomb_dre_ert2_inducible", "DreERT2 Inducible Rox-STOP-Rox Activation Switch", {"mode": "dre_rox"}),
        ("recomb_vcre_vloxp_orthog", "VCre-VloxP Orthogonal Conditional Allele Switch", {"mode": "dre_rox"}),
        ("recomb_nigri_nox_orthog", "Nigri-Nox Orthogonal Recombinase Excision Circuit", {"mode": "dre_rox"}),
        ("recomb_vika_vox_orthog", "Vika-Vox Orthogonal Tyrosine Recombinase Circuit", {"mode": "dre_rox"}),
        ("recomb_kd_kdrt_orthog", "KD-KDRT Orthogonal Conditional Excision Switch", {"mode": "dre_rox"}),
        ("recomb_rmce_frt_f3_swap", "Flp-RMCE Heterospecific FRT/F3 Cassette Exchange", {"mode": "rmce_exchange"}),
        ("recomb_rmce_loxp_lox2272", "Cre-RMCE Heterospecific LoxP/Lox2272 Cassette Swap", {"mode": "rmce_exchange"}),
        ("recomb_dual_rmce_cre_flp", "Dual-Recombinase Cre+Flp Directional RMCE", {"mode": "rmce_exchange"}),
        ("recomb_rmce_cell_line_dock", "RMCE Master-Cell-Line Isogenic Cassette Swap", {"mode": "rmce_exchange"}),
        ("recomb_rmce_variant_library", "RMCE Single-Copy Saturation Variant Landing Pad", {"mode": "rmce_exchange"}),
        ("recomb_split_flp_coincidence", "Split-Flp Coincidence-Detector Intersectional Switch", {"mode": "flp_frt"}),
        ("recomb_b2_b2rt_yeast_orthog", "B2-B2RT Orthogonal Recombinase Genetic Circuit", {"mode": "dre_rox"}),
    ], ["Flp-FRT", "Dre-Rox", "RMCE", "intersectional", "AND gate", "recombinase"], "dna-rna-crispr", "Site-Specific Recombinase Genetics", ["GO:0006310", "SO:0001023"], 5))

    # 37. Off-Target Profiling Assays (GUIDE-seq / CHANGE-seq / CIRCLE-seq) (25)
    items.extend(_mk_group("37_guideseq_changeseq", [
        ("ot_guideseq_dsodn_capture", "GUIDE-seq Blunt dsODN Tag Integration at Cellular DSB", {"mode": "guideseq_dsodn"}),
        ("ot_guideseq2_high_sens", "GUIDE-seq-2 High-Sensitivity Cellular DSB Profiling", {"mode": "guideseq_dsodn"}),
        ("ot_guideseq_anchored_pcr", "GUIDE-seq Bidirectional Anchored-PCR Amplification", {"mode": "guideseq_dsodn"}),
        ("ot_guideseq_in_vivo_liver", "In Vivo GUIDE-seq Hepatic Off-Target Tag Capture", {"mode": "guideseq_dsodn"}),
        ("ot_guideseq_cas12a_stagger", "GUIDE-seq Staggered Cas12a dsODN End-Capture", {"mode": "guideseq_dsodn"}),
        ("ot_guideseq_primary_tcell", "GUIDE-seq Primary T-Cell Clinical Safety Assay", {"mode": "guideseq_dsodn"}),
        ("ot_discover_seq_mre11_chip", "DISCOVER-seq Endogenous MRE11 ChIP DSB Capture", {"mode": "guideseq_dsodn"}),
        ("ot_changeseq_circular_lib", "CHANGE-seq Tagmented Circular DNA In Vitro Cleavage", {"mode": "changeseq_circ"}),
        ("ot_changeseq_be_deaminase", "CHANGE-seq-BE Genome-Wide Base-Editor Off-Target Assay", {"mode": "changeseq_circ"}),
        ("ot_circleseq_exonuclease", "CIRCLE-seq Exonuclease-Enriched Circular Library Assay", {"mode": "changeseq_circ"}),
        ("ot_siteseq_biochemical_cut", "SITE-seq Biochemical High-Sensitivity Cleavage Assay", {"mode": "changeseq_circ"}),
        ("ot_digenome_seq_wgs_cut", "Digenome-seq Cell-Free Whole-Genome Digested Profile", {"mode": "changeseq_circ"}),
        ("ot_ndigenome_pe_nick_seq", "nDigenome-seq Prime-Editor Nickase Cleavage Profiling", {"mode": "changeseq_circ"}),
        ("ot_one_seq_synthetic_oligo", "ONE-seq Synthetic Oligonucleotide Off-Target Screen", {"mode": "changeseq_circ"}),
        ("ot_guideseq_mismatch_track", "GUIDE-seq Protospacer Mismatch & Read-Count Track", {"mode": "alignment_track"}),
        ("ot_changeseq_sensitivity_bar", "CHANGE-seq Ranked Off-Target Cleavage Read Profile", {"mode": "alignment_track"}),
        ("ot_spcas9_hf1_mismatch_clean", "SpCas9-HF1 Eliminated Off-Target Mismatch Profile", {"mode": "alignment_track"}),
        ("ot_esp_cas9_specificity", "eSpCas9(1.1) Seed-Mismatch Specificity Alignment", {"mode": "alignment_track"}),
        ("ot_hypacas9_cleavage_audit", "HypaCas9 REC3-Proofreading Off-Target Track", {"mode": "alignment_track"}),
        ("ot_dna_bulge_rna_bulge_ot", "DNA-Bulge and RNA-Bulge Off-Target Alignment Track", {"mode": "alignment_track"}),
        ("ot_pemseq_translocation_cap", "PEM-seq Primer-Extension Translocation Capture", {"mode": "alignment_track"}),
        ("ot_castseq_aberration_audit", "CAST-Seq Chromosomal Aberration & Inversion Assay", {"mode": "alignment_track"}),
        ("ot_uditas_sv_quantification", "UDiTaS Unidirectional Targeted Structural-Variant Assay", {"mode": "alignment_track"}),
        ("ot_multiplex_amplicon_verify", "Multiplex Targeted Amplicon Off-Target Validation", {"mode": "alignment_track"}),
        ("ot_prime_edit_pe_tag_seq", "PE-tag In Vitro & Cellular Prime-Editing Off-Target Assay", {"mode": "guideseq_dsodn"}),
    ], ["GUIDE-seq", "CHANGE-seq", "CIRCLE-seq", "DISCOVER-seq", "off-target", "dsODN"], "labware-assays", "Off-Target Profiling & Safety QC", ["OBI:0000070", "EDAM:topic_3168"], 0))

    # 38. Genome-Wide Off-Target Specificity & Editing Outcome Charts (25)
    items.extend(_mk_group("38_offtarget_manhattan", [
        ("qc_manhattan_wt_spcas9", "Genome-Wide Manhattan Cleavage Profile (WT SpCas9)", {"mode": "manhattan"}),
        ("qc_manhattan_spcas9_hf1", "Genome-Wide Specificity Manhattan Plot (SpCas9-HF1)", {"mode": "manhattan"}),
        ("qc_manhattan_prime_editor", "Prime Editor Ultra-Clean Genome-Wide Specificity", {"mode": "manhattan"}),
        ("qc_manhattan_abe8e_dna_ot", "ABE8e Genome-Wide Cas-Dependent Off-Target Track", {"mode": "manhattan"}),
        ("qc_manhattan_cas12a_clean", "AsCas12a Genome-Wide High-Specificity Manhattan", {"mode": "manhattan"}),
        ("qc_manhattan_tnpb_profile", "TnpB Omega-RNA Genome-Wide Specificity Profile", {"mode": "manhattan"}),
        ("qc_manhattan_crisproff_chip", "CRISPRoff Genome-Wide 5mC Methylation Specificity", {"mode": "manhattan"}),
        ("qc_manhattan_gwas_snp_ot", "Human-Variant Aware Personal-Genome Off-Target Scan", {"mode": "manhattan"}),
        ("qc_circos_translocation_map", "Circos Inter-Chromosomal Translocation Chord Map", {"mode": "circos_transloc"}),
        ("qc_circos_multiplex_cart", "Multiplex CAR-T Translocation Risk Circos Audit", {"mode": "circos_transloc"}),
        ("qc_circos_base_edit_zero_tr", "Base-Editor DSB-Free Zero-Translocation Circos", {"mode": "circos_transloc"}),
        ("qc_circos_dual_cut_inversion", "Dual-sgRNA Balanced Inversion & Translocation Ring", {"mode": "circos_transloc"}),
        ("qc_circos_cast_insertion_map", "CAST Genome-Wide Insertion Specificity Circos", {"mode": "circos_transloc"}),
        ("qc_circos_bridge_rna_map", "IS110 Bridge-RNA Genome-Wide Specificity Circos", {"mode": "circos_transloc"}),
        ("qc_circos_paste_safe_harbor", "PASTE On-Target vs Pseudo-Site Circos Distribution", {"mode": "circos_transloc"}),
        ("qc_circos_lenti_integration", "Lentiviral Integration-Site Distribution Circos", {"mode": "circos_transloc"}),
        ("qc_indel_size_histogram_wt", "Indel-Size Distribution Histogram (-10 to +5 bp)", {"mode": "indel_hist"}),
        ("qc_indel_plus1_dominant", "Dominant +1 bp Templated-Insertion Indel Profile", {"mode": "indel_hist"}),
        ("qc_indel_mmej_sharp_del", "Sharp Microhomology-Driven Deletion Indel Peak", {"mode": "indel_hist"}),
        ("qc_indel_cas12a_wider_del", "Cas12a Asymmetric Larger-Deletion Indel Profile", {"mode": "indel_hist"}),
        ("qc_indel_hdr_precise_zero", "Precise HDR Peak with Suppressed Indel Background", {"mode": "indel_hist"}),
        ("qc_indel_pe_scarless_edit", "Prime-Editing Intended-Edit vs Indel-Byproduct Chart", {"mode": "indel_hist"}),
        ("qc_indel_long_read_del_tail", "Long-Read Amplicon Large-Deletion Tail Audit", {"mode": "indel_hist"}),
        ("qc_indel_frame_shift_ratio", "Frameshift (3n+1 / 3n+2) vs In-Frame Indel Ratio", {"mode": "indel_hist"}),
        ("qc_manhattan_clinical_release", "Clinical Release-Criteria Off-Target Threshold Chart", {"mode": "manhattan"}),
    ], ["Manhattan plot", "Circos", "translocation", "indel histogram", "specificity", "off-target"], "signaling-arrows", "Off-Target Profiling & Safety QC", ["EDAM:topic_0091", "OBI:0000070"], 1))

    # 39. Multiplex Guide Arrays (tRNA-gRNA, Csy4, Cas12a, Perturb-seq) (25)
    items.extend(_mk_group("39_multiplex_sgrna_arrays", [
        ("mplex_ptg_trna_grna_array", "PTG Polycistronic tRNA-gRNA Multiplex Array", {"mode": "trna_ptg"}),
        ("mplex_rnase_p_z_trna_cleave", "Endogenous RNase P/Z Processing of tRNA-gRNA Array", {"mode": "trna_ptg"}),
        ("mplex_trna_pegrna_multiplex", "Multiplex tRNA-Processed epegRNA Prime Array", {"mode": "trna_ptg"}),
        ("mplex_trna_base_edit_array", "Polycistronic tRNA-sgRNA Multiplex Base Editing", {"mode": "trna_ptg"}),
        ("mplex_trna_cart_triple_ko", "Single-Promoter tRNA Array for Triple CAR-T KO", {"mode": "trna_ptg"}),
        ("mplex_trna_pathway_screen", "Multiplex tRNA-gRNA Combinatorial Pathway Screen", {"mode": "trna_ptg"}),
        ("mplex_trna_compact_aav", "Compact Single-Promoter tRNA-gRNA AAV Cassette", {"mode": "trna_ptg"}),
        ("mplex_csy4_cas6f_hairpin", "Csy4 (Cas6f) 20-nt Hairpin-Processed gRNA Array", {"mode": "csy4_hairpin"}),
        ("mplex_csy4_polii_tissue_spec", "Pol II Tissue-Specific Csy4 Multiplex gRNA Array", {"mode": "csy4_hairpin"}),
        ("mplex_csy4_pegrna_release", "Csy4 Hairpin Release of Structured epegRNAs", {"mode": "csy4_hairpin"}),
        ("mplex_csy4_10guide_chassis", "High-Order 10-Guide Csy4 Multiplex Array", {"mode": "csy4_hairpin"}),
        ("mplex_csy4_epigenome_array", "Csy4 Multiplex CRISPRa/CRISPRi Epigenome Array", {"mode": "csy4_hairpin"}),
        ("mplex_csy4_intron_embedded", "Intron-Embedded Csy4 Self-Excised gRNA Array", {"mode": "csy4_hairpin"}),
        ("mplex_hh_hdv_ribozyme_rg", "RGR Hammerhead-gRNA-HDV Self-Cleaving Ribozyme Array", {"mode": "ribozyme_hh"}),
        ("mplex_twister_ribozyme_array", "Twister Ribozyme-Flanked Multiplex gRNA Array", {"mode": "ribozyme_hh"}),
        ("mplex_cas12a_dr_crrna_array", "Cas12a Direct-Repeat Autonomous Multiplex Array", {"mode": "ribozyme_hh"}),
        ("mplex_cas12a_25guide_array", "Ultra-Compact 25-crRNA Cas12a Multiplex Transcript", {"mode": "ribozyme_hh"}),
        ("mplex_cas13d_multiplex_rna", "Cas13d Tandem Direct-Repeat Multi-Transcript Array", {"mode": "ribozyme_hh"}),
        ("mplex_homing_hgrna_barcode", "Homing-gRNA Self-Mutating Lineage Barcode Array", {"mode": "ribozyme_hh"}),
        ("mplex_perturb_dual_guide", "Dual-Guide Direct-Capture Perturb-seq Cassette", {"mode": "perturb_dual"}),
        ("mplex_epistasis_pair_lib", "Combinatorial Pairwise Genetic-Epistasis Guide Array", {"mode": "perturb_dual"}),
        ("mplex_dual_u6_h1_promoter", "Dual Pol III (hU6 + H1) Non-Repetitive Guide Array", {"mode": "perturb_dual"}),
        ("mplex_7sk_u6_h1_triple_pol3", "Triple Orthogonal Pol III (U6/H1/7SK) Guide Cassette", {"mode": "perturb_dual"}),
        ("mplex_twinpe_dual_array", "Paired twinPE Left/Right epegRNA Dual Cassette", {"mode": "perturb_dual"}),
        ("mplex_gestalt_barcode_tape", "DNA Typewriter / GESTALT Multiplex Recording Array", {"mode": "perturb_dual"}),
    ], ["multiplex gRNA", "tRNA-gRNA", "Csy4", "ribozyme", "Perturb-seq", "array"], "dna-rna-crispr", "Multiplex & Synthetic Circuits", ["SO:0000655", "GO:0006396"], 2))

    # 40. Anti-CRISPR (AcrIIA4/VA1), Split-Cas9 & Safety Kill-Switches (25)
    items.extend(_mk_group("40_inducible_anti_crispr", [
        ("ctrl_acriia4_pam_mimic", "AcrIIA4 DNA-Mimic Plugging SpCas9 PAM-Interacting Cleft", {"mode": "acr_block"}),
        ("ctrl_acriia2_competitor", "AcrIIA2 Competitive Target-DNA Blockade of SpCas9", {"mode": "acr_block"}),
        ("ctrl_acriic1_hnh_catalytic", "AcrIIC1 Broad-Spectrum HNH-Locking Anti-CRISPR", {"mode": "acr_block"}),
        ("ctrl_acrva1_cas12a_crrna", "AcrVA1 Enzymatic crRNA-Cleaving Cas12a Anti-CRISPR", {"mode": "acr_block"}),
        ("ctrl_acrva4_cas12a_dimer", "AcrVA4 Dimerizing Allosteric Cas12a Inhibitor", {"mode": "acr_block"}),
        ("ctrl_acrvia1_cas13_block", "AcrVIA1 Cas13a HEPN-Blocking RNA-Editor Brake", {"mode": "acr_block"}),
        ("ctrl_mirna_gated_acriia4", "miRNA-Controlled Tissue-Restricted Anti-CRISPR Guard", {"mode": "acr_block"}),
        ("ctrl_timed_acr_offtarget", "Timed AcrIIA4 Delivery Halting Late Off-Target Cuts", {"mode": "acr_block"}),
        ("ctrl_split_cas9_fkbp_frb", "Split-Cas9 Rapamycin-Inducible FKBP/FRB Dimerizer", {"mode": "split_rapa"}),
        ("ctrl_split_abe_rapamycin", "Rapamycin-Inducible Split Adenine Base Editor", {"mode": "split_rapa"}),
        ("ctrl_split_pe_chemical_on", "Small-Molecule Inducible Split Prime Editor", {"mode": "split_rapa"}),
        ("ctrl_aba_abi1_pyl1_cas9", "Abscisic Acid (ABA) Inducible Split-dCas9 Switch", {"mode": "split_rapa"}),
        ("ctrl_gibberellin_gid1_cas9", "Gibberellin-Inducible Orthogonal Split-Cas9", {"mode": "split_rapa"}),
        ("ctrl_4oht_ert2_intein_cas9", "4-OHT Small-Molecule Triggered Intein-Cas9 Switch", {"mode": "split_rapa"}),
        ("ctrl_pacas9_pmag_nmag_light", "paCas9 Blue-Light Inducible pMag/nMag Split Nuclease", {"mode": "opto_cas9"}),
        ("ctrl_caslov2_photocaged", "CASANOVA LOV2 Photo-Switchable Anti-CRISPR", {"mode": "opto_cas9"}),
        ("ctrl_padcas9_opto_epigenome", "Light-Inducible Optogenetic dCas9 Epigenome Switch", {"mode": "opto_cas9"}),
        ("ctrl_red_light_phyb_pif", "Far-Red Light Inducible PhyB/PIF6 Genome Editor", {"mode": "opto_cas9"}),
        ("ctrl_ultrasound_heat_cas9", "Focused-Ultrasound Heat-Shock Inducible Cas9", {"mode": "opto_cas9"}),
        ("ctrl_dtag_fkbp12_degron", "dTAG-13 FKBP12(F36V) Ubiquitin-Proteasome Cas9 OFF", {"mode": "degron_off"}),
        ("ctrl_smash_asv_protease_tag", "SMASh Asunaprevir-Controlled Self-Removing Degron", {"mode": "degron_off"}),
        ("ctrl_aid_auxin_degron_cas9", "mAID Auxin-Inducible Rapid Cas9 Degradation", {"mode": "degron_off"}),
        ("ctrl_protac_crbn_cas9_off", "Lenalidomide-Recruited CRBN Degron Cas9 Kill-Switch", {"mode": "degron_off"}),
        ("ctrl_kamicas9_self_deleting", "KamiCas9 Self-Inactivating AAV Cas9 Kill-Switch", {"mode": "degron_off"}),
        ("ctrl_ns3_grazoprevir_switch", "HCV NS3 Protease Grazoprevir-Gated Editor Switch", {"mode": "degron_off"}),
    ], ["Anti-CRISPR", "AcrIIA4", "AcrVA1", "split-Cas9", "optogenetic", "degron", "kill-switch"], "dna-rna-crispr", "Safety Switches & Inducible Control", ["GO:0045892", "GO:0006511"], 3))

    return items


# ===========================================================================
# Subtle biologically grounded micro-differentiation (only if ever needed)
# ===========================================================================

def _ensure_distinct_geometry(
    spec: Dict[str, Any],
    p: Dict[str, str],
    sec: Dict[str, str],
    ter: Dict[str, str],
    seen_geom: set[str],
    seen_colorless: set[str],
) -> Tuple[str, bool]:
    fn = ARCHETYPE_RENDERERS[spec["arch"]]
    els = list(fn(p, sec, ter, spec["idx"], spec["cfg"]))
    svg_text = svg_doc(f"{spec['id']} | {spec['title']}", els)
    h_geom, h_col = compute_geometry_hashes(svg_text)
    if h_geom not in seen_geom and h_col not in seen_colorless:
        return svg_text, False

    # Rare fallback: nudge idx cleanly within the renderer (pure structural variation, never color-only)
    for bump in range(1, 40):
        els2 = list(fn(p, sec, ter, spec["idx"] + bump * 13, spec["cfg"]))
        svg_text2 = svg_doc(f"{spec['id']} | {spec['title']}", els2)
        h_geom2, h_col2 = compute_geometry_hashes(svg_text2)
        if h_geom2 not in seen_geom and h_col2 not in seen_colorless:
            prims, (x0, y0, x1, y1) = inspect_svg_geometry(svg_text2)
            if 8 <= prims <= 50 and x0 >= 14.0 and y0 >= 14.0 and x1 <= 114.0 and y1 <= 114.0:
                return svg_text2, True

    raise RuntimeError(f"Could not produce unique colorless geometry for {spec['id']} ({spec['arch']})")


# ===========================================================================
# Strict 100% quality gate + zstd -11 V3 shard writer
# ===========================================================================

def write_v3_shard(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    assert len(records) == TARGET_COUNT, f"Expected {TARGET_COUNT} records, got {len(records)}"

    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}
    cat_counts: Counter = Counter()
    pal_counts: Counter = Counter()

    min_prims, max_prims = 999, 0
    global_x0, global_y0, global_x1, global_y1 = 128.0, 128.0, 0.0, 0.0
    id_errors: List[str] = []
    cat_errors: List[str] = []
    tm_errors: List[str] = []
    lint_errors: List[str] = []
    geom_errors: List[str] = []
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        if not iid.startswith(PREFIX) or not kit.VALID_ID_RE.match(iid):
            id_errors.append(f"Invalid ID '{iid}'")
        if iid in seen_ids:
            id_errors.append(f"Duplicate ID '{iid}'")
        seen_ids.add(iid)

        cat = rec["category"]
        if cat not in VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: invalid category '{cat}'")
        cat_counts[cat] += 1
        pal_counts[rec["palette"]] += 1

        tm = check_trademark(iid, rec["title"], "FigSmith Editorial")
        if tm:
            tm_errors.append(f"{iid} ({rec['title']}): trademark '{tm}'")

        svg_text = rec["svg"]
        errs = kit.lint_svg_str(svg_text)
        if errs:
            lint_errors.append(f"{iid}: {'; '.join(errs)}")

        prims, (x0, y0, x1, y1) = inspect_svg_geometry(svg_text)
        min_prims = min(min_prims, prims)
        max_prims = max(max_prims, prims)
        global_x0 = min(global_x0, x0)
        global_y0 = min(global_y0, y0)
        global_x1 = max(global_x1, x1)
        global_y1 = max(global_y1, y1)
        if not (8 <= prims <= 50):
            geom_errors.append(f"{iid}: prim_count={prims} outside [8, 50]")
        if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
            geom_errors.append(f"{iid}: bounds=({x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f}) outside [14,14,114,114]")

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        h_geom, h_col = compute_geometry_hashes(svg_text)
        if h_full in seen_full:
            geom_errors.append(f"Duplicate full SVG: {iid} == {seen_full[h_full]}")
        else:
            seen_full[h_full] = iid
        if h_geom in seen_geom:
            geom_errors.append(f"Duplicate comment-stripped hash: {iid} == {seen_geom[h_geom]}")
        else:
            seen_geom[h_geom] = iid
        if h_col in seen_colorless:
            geom_errors.append(f"Duplicate colorless geometry hash: {iid} == {seen_colorless[h_col]}")
        else:
            seen_colorless[h_col] = iid

        clean_rec = {
            "id": iid,
            "title": rec["title"],
            "category": cat,
            "collection": rec["collection"],
            "palette": rec["palette"],
            "tags": list(rec["tags"]),
            "ontology": list(rec["ontology"]),
            "license": "CC0-1.0",
            "svg": svg_text,
        }
        lines.append(json.dumps(clean_rec, ensure_ascii=False, separators=(",", ":")))

    if id_errors or cat_errors or tm_errors or lint_errors or geom_errors:
        parts = []
        if id_errors:
            parts.append(f"ID errors ({len(id_errors)}): {id_errors[:8]}")
        if cat_errors:
            parts.append(f"Category errors ({len(cat_errors)}): {cat_errors[:8]}")
        if tm_errors:
            parts.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:8]}")
        if lint_errors:
            parts.append(f"Lint errors ({len(lint_errors)}): {lint_errors[:10]}")
        if geom_errors:
            parts.append(f"Geometry/Bounds/Uniqueness errors ({len(geom_errors)}): {geom_errors[:15]}")
        raise AssertionError("\n".join(parts))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_PATH)],
        input=raw_jsonl,
        check=True,
    )
    zst_bytes = OUT_PATH.stat().st_size
    return {
        "shard": str(OUT_PATH),
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "icons": len(records),
        "archetype_renderers": len(ARCHETYPE_RENDERERS),
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_comment_stripped_hashes": len(seen_geom),
        "unique_colorless_geometry_hashes": len(seen_colorless),
        "prim_count_range": f"{min_prims}..{max_prims}",
        "global_bounds": [round(global_x0, 2), round(global_y0, 2), round(global_x1, 2), round(global_y1, 2)],
        "lint_errors": 0,
        "trademark_leaks": 0,
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(zst_bytes / 1024.0, 1),
        "category_counts": dict(sorted(cat_counts.items())),
        "palette_counts": dict(sorted(pal_counts.items())),
    }


def main() -> int:
    catalog = build_catalog()
    assert len(catalog) == TARGET_COUNT, f"Expected {TARGET_COUNT} specs, got {len(catalog)}"
    used_archs = {s["arch"] for s in catalog}
    assert len(used_archs) == len(ARCHETYPE_RENDERERS) == 40, (
        f"Expected all 40 archetypes used, got {len(used_archs)}"
    )

    seen_geom: set[str] = set()
    seen_colorless: set[str] = set()
    nudged_count = 0
    records: List[Dict[str, Any]] = []

    for spec in catalog:
        p = PALETTES[spec["palette"]]
        sec = PALETTES[spec["accent"]]
        ter = PALETTES[spec["tertiary"]]
        svg_text, nudged = _ensure_distinct_geometry(spec, p, sec, ter, seen_geom, seen_colorless)
        if nudged:
            nudged_count += 1
        h_geom, h_col = compute_geometry_hashes(svg_text)
        seen_geom.add(h_geom)
        seen_colorless.add(h_col)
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

    summary = write_v3_shard(records)
    summary["nudged_variants"] = nudged_count
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
