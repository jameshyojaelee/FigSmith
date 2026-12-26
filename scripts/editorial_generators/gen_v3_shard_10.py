#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion Shard 10:
Virology, Pandemic Preparedness & Structural Immunology (1,000 CC0-1.0 Editorial Flat-Scientific Icons).

Generates and strictly validates 1,000 net-new icons across 40 genuinely distinct,
scientifically accurate geometric archetype renderers with prefix `fs_ed_vr3_` ->
    corpus/editorial_scientific/expansion_v3/shard_v3_10.jsonl.zst

Strict quality gates enforced before writing:
  - Exact 1,000 icons, prefix `fs_ed_vr3_`, zero ID collisions
  - >= 36 distinct geometric archetype renderers (40 implemented)
  - 0 `svg_kit.lint_svg_str` errors (zero <text>, gradients, filters, black strokes)
  - 8..50 primitives per icon, painted bounds strictly inside [14, 14, 114, 114]
  - 1,000/1,000 unique comment-stripped AND colorless geometry hashes
  - 0 trademark leaks, 100% valid visual categories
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

REPO_ROOT = Path(__file__).resolve().parents[2]
EXPANSION_V3_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3"
OUT_ZST = EXPANSION_V3_DIR / "shard_v3_10.jsonl.zst"

PREFIX = "fs_ed_vr3_"
TARGET_COUNT = 1000
DOMAIN_TITLE = "Virology, Pandemic Preparedness & Structural Immunology"
PALETTE_NAMES: Tuple[str, ...] = (
    "slate_blue",
    "sage_teal",
    "terracotta",
    "muted_ochre",
    "dusty_plum",
    "lab_graphite",
)

HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,6}\b")
NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")
PATH_TOKEN_RE = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|([+-]?(?:\d+\.?\d*|\.\d+))")
PRIMITIVE_TAGS = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}


# =============================================================================
# Reusable Geometric & Vector Helpers (strictly inside [16, 112] safe frame)
# =============================================================================

def clamp(v: float, lo: float = 16.5, hi: float = 111.5) -> float:
    return max(lo, min(hi, v))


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


def arc_circle_cmd(cx: float, cy: float, r: float) -> str:
    cx = clamp(cx, 16.5 + r, 111.5 - r)
    cy = clamp(cy, 16.5 + r, 111.5 - r)
    return (
        f"M {fmt(cx - r)} {fmt(cy)} "
        f"a {fmt(r)} {fmt(r)} 0 1 0 {fmt(2.0 * r)} 0 "
        f"a {fmt(r)} {fmt(r)} 0 1 0 {fmt(-2.0 * r)} 0"
    )


def batch_dots(
    pts: Sequence[Tuple[float, float, float]],
    fill: str,
    stroke: str = "none",
    sw: float = 0.9,
) -> str:
    cmds = [arc_circle_cmd(x, y, r) for x, y, r in pts]
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role="detail")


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
                sw=sw + 0.15,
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


def wavy_path(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    amp: float,
    cycles: float,
    phase: float = 0.0,
    steps: int = 24,
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = max(1e-6, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        off = amp * math.sin(2.0 * math.pi * cycles * u + phase)
        pts.append((clamp(x1 + u * dx + off * nx), clamp(y1 + u * dy + off * ny)))
    return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(
        f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]
    )


def closed_blob(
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


def spiral_coil_d(
    cx: float,
    cy: float,
    r_start: float,
    r_end: float,
    turns: float,
    phase: float = 0.0,
    steps: int = 40,
) -> str:
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        ang = phase + 2.0 * math.pi * turns * u
        r = r_start + (r_end - r_start) * u
        pts.append((clamp(cx + r * math.cos(ang)), clamp(cy + r * math.sin(ang))))
    return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(
        f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]
    )


def mini_antibody_d(cx: float, cy: float, sc: float, rot_deg: float) -> str:
    ang = math.radians(rot_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xf(x: float, y: float) -> Tuple[float, float]:
        return (clamp(cx + (x * ca - y * sa) * sc), clamp(cy + (x * sa + y * ca) * sc))

    p0, p1, p2, p3 = xf(0, 7.2), xf(0, 0), xf(-5.2, -6.2), xf(5.2, -6.2)
    l1, l2 = xf(-7.0, -4.1), xf(-3.0, -7.6)
    r1, r2 = xf(7.0, -4.1), xf(3.0, -7.6)
    return (
        f"M {fmt(p0[0])} {fmt(p0[1])} L {fmt(p1[0])} {fmt(p1[1])} "
        f"L {fmt(p2[0])} {fmt(p2[1])} M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p3[0])} {fmt(p3[1])} "
        f"M {fmt(l1[0])} {fmt(l1[1])} L {fmt(l2[0])} {fmt(l2[1])} "
        f"M {fmt(r1[0])} {fmt(r1[1])} L {fmt(r2[0])} {fmt(r2[1])}"
    )


def rot_pt(cx: float, cy: float, x: float, y: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return (clamp(cx + x * ca - y * sa), clamp(cy + x * sa + y * ca))


def spike_trimer_cmds(
    cx: float,
    cy: float,
    r_base: float,
    stalk_len: float,
    head_r: float,
    n_spikes: int,
    rot_deg: float = -90.0,
    rbd_up_mask: int = 0,
) -> Tuple[str, str]:
    """Batch stalk lines and club/trimer heads around a virion envelope."""
    stalk_cmds: List[str] = []
    head_cmds: List[str] = []
    for i in range(n_spikes):
        ang = math.radians(rot_deg + 360.0 * i / n_spikes)
        ca, sa = math.cos(ang), math.sin(ang)
        tx, ty = -sa, ca
        up_bonus = 2.6 if ((rbd_up_mask >> (i % 6)) & 1) else 0.0
        sx0, sy0 = clamp(cx + r_base * ca), clamp(cy + r_base * sa)
        sx1, sy1 = clamp(cx + (r_base + stalk_len) * ca), clamp(cy + (r_base + stalk_len) * sa)
        stalk_cmds.append(f"M {fmt(sx0)} {fmt(sy0)} L {fmt(sx1)} {fmt(sy1)}")
        # Trimeric club head: 3-lobed polygon
        hx = cx + (r_base + stalk_len + head_r * 0.9 + up_bonus) * ca
        hy = cy + (r_base + stalk_len + head_r * 0.9 + up_bonus) * sa
        p_l = (clamp(sx1 - tx * head_r * 1.15), clamp(sy1 - ty * head_r * 1.15))
        p_r = (clamp(sx1 + tx * head_r * 1.15), clamp(sy1 + ty * head_r * 1.15))
        p_tip = (clamp(hx), clamp(hy))
        p_tl = (clamp(hx - tx * head_r * 0.72), clamp(hy - ty * head_r * 0.72))
        p_tr = (clamp(hx + tx * head_r * 0.72), clamp(hy + ty * head_r * 0.72))
        head_cmds.append(
            f"M {fmt(sx1)} {fmt(sy1)} L {fmt(p_l[0])} {fmt(p_l[1])} "
            f"L {fmt(p_tl[0])} {fmt(p_tl[1])} L {fmt(p_tip[0])} {fmt(p_tip[1])} "
            f"L {fmt(p_tr[0])} {fmt(p_tr[1])} L {fmt(p_r[0])} {fmt(p_r[1])} Z"
        )
    return " ".join(stalk_cmds), " ".join(head_cmds)


# =============================================================================
# SECTION A: VIRAL ARCHITECTURE & VIRION MORPHOLOGIES (Archetypes 1–12)
# =============================================================================

# --- Archetype 1: Icosahedral Non-Enveloped Capsids (T=1, T=3, pT=3, T=4) ----
def render_icosahedral_capsid_t1_t3(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    t_num = cfg.get("t_num", "T3")
    rot = -90.0 + (v % 7) * 5.0 - 15.0
    r_out = 35.0 + (v % 4) * 1.8
    cx, cy = 64.0, 64.0
    els: List[str] = []

    outer_pts = regular_polygon_pts(cx, cy, r_out, 6, rot)
    els.append(polygon(outer_pts, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))

    inner_scale = 0.52 if t_num == "T1" else (0.58 if t_num == "T3" else 0.62)
    inner_pts = regular_polygon_pts(cx, cy, r_out * inner_scale, 3, rot + (0.0 if v % 2 == 0 else 60.0))
    els.append(polygon(inner_pts, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))

    # Triangulation facet edges from outer hexagon vertices to inner icosahedral triangle
    facet_cmds: List[str] = []
    for i in range(6):
        ox, oy = outer_pts[i]
        ix1, iy1 = inner_pts[(i // 2) % 3]
        ix2, iy2 = inner_pts[((i + 1) // 2) % 3]
        facet_cmds.append(f"M {fmt(ox)} {fmt(oy)} L {fmt(ix1)} {fmt(iy1)}")
        if i % 2 == 1:
            facet_cmds.append(f"M {fmt(ox)} {fmt(oy)} L {fmt(ix2)} {fmt(iy2)}")
    els.append(path(" ".join(facet_cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))

    if t_num in ("T3", "T4", "pT3"):
        # Sub-triangulation midlines representing quasi-equivalent VP1/VP2/VP3 facets
        sub_cmds: List[str] = []
        for i in range(3):
            a = inner_pts[i]
            b = inner_pts[(i + 1) % 3]
            m = (0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1]))
            sub_cmds.append(f"M {fmt(cx)} {fmt(cy)} L {fmt(m[0])} {fmt(m[1])}")
        els.append(path(" ".join(sub_cmds), fill="none", stroke=p["tint"], sw=0.95, role="detail"))

    # Cutaway or internal genome core
    if cfg.get("cutaway", False) or v % 3 == 0:
        els.append(circle(cx, cy, r_out * 0.31, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(
            path(
                spiral_coil_d(cx, cy, 2.2, r_out * 0.25, 2.4 + (v % 3) * 0.4, phase=v * 0.6),
                fill="none",
                stroke=s["stroke"],
                sw=1.2,
                role="contour",
            )
        )
    else:
        # VP1/VP2 canyon / five-fold pentamer pores
        pore_pts = [(ix, iy, 2.5 + (v % 2) * 0.4) for ix, iy in inner_pts] + [(cx, cy, 3.2)]
        els.append(batch_dots(pore_pts, fill=s["base"], stroke=s["stroke"], sw=0.95))

    # Vertex pentamer capsomeres on outer vertices
    cap_r = 2.4 if t_num == "T1" else 2.8
    cap_pts = [(x, y, cap_r) for x, y in outer_pts]
    els.append(batch_dots(cap_pts, fill=s["tint"], stroke=s["stroke"], sw=0.95))

    # Optional surface canyons / receptor-binding depressions or protruding P-domains (calicivirus)
    if cfg.get("protrusions", False):
        arch_cmds = []
        for i in range(6):
            ang = math.radians(rot + 30.0 + 60.0 * i)
            ax, ay = clamp(cx + (r_out + 4.5) * math.cos(ang)), clamp(cy + (r_out + 4.5) * math.sin(ang))
            bx, by = clamp(cx + (r_out - 1.5) * math.cos(ang)), clamp(cy + (r_out - 1.5) * math.sin(ang))
            arch_cmds.append(f"M {fmt(bx)} {fmt(by)} L {fmt(ax)} {fmt(ay)}")
        els.append(path(" ".join(arch_cmds), fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
        tip_pts = [
            (cx + (r_out + 5.8) * math.cos(math.radians(rot + 30.0 + 60.0 * i)),
             cy + (r_out + 5.8) * math.sin(math.radians(rot + 30.0 + 60.0 * i)), 2.2)
            for i in range(6)
        ]
        els.append(batch_dots(tip_pts, fill=s["base"], stroke=s["stroke"], sw=0.9))
    else:
        # Inner five-fold vertex highlight ring
        els.append(circle(cx, cy, r_out * 0.72, fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="3 3"))

    # Add asymmetric capsid symmetry marker (canyon/VPg/portal) & inner penton channel ring
    ang_m = math.radians(rot + 15.0 + v * 23.0)
    mx, my = clamp(cx + (r_out * 0.44) * math.cos(ang_m)), clamp(cy + (r_out * 0.44) * math.sin(ang_m))
    els.append(circle(mx, my, 2.2, fill=s["base"], stroke=s["stroke"], sw=0.9, role="detail"))
    els.append(circle(cx, cy, r_out * 0.14 + (v % 3) * 0.4, fill="none", stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# --- Archetype 2: Large Icosahedral Capsids (T=7, T=25 Adenovirus Fibers, Reovirus, Giant) ---
def render_icosahedral_capsid_t7_fiber(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    mode = cfg.get("mode", "adenovirus")
    cx, cy = 64.0, 64.0
    rot = -90.0 + (v % 6) * 5.5 - 14.0
    els: List[str] = []

    if mode == "adenovirus":
        r_cap = 26.5 + (v % 4) * 1.1
        fiber_len = 15.0 + (v % 3) * 1.8
        outer_pts = regular_polygon_pts(cx, cy, r_cap, 6, rot)
        # 6 outer penton fibers + 3 front-facing foreshortened fibers
        fiber_cmds: List[str] = []
        knob_pts: List[Tuple[float, float, float]] = []
        for i, (vx, vy) in enumerate(outer_pts):
            ang = math.radians(rot + 60.0 * i)
            fx = clamp(cx + (r_cap + fiber_len) * math.cos(ang))
            fy = clamp(cy + (r_cap + fiber_len) * math.sin(ang))
            fiber_cmds.append(f"M {fmt(vx)} {fmt(vy)} L {fmt(fx)} {fmt(fy)}")
            knob_pts.append((fx, fy, 3.1 + (v % 2) * 0.3))
        els.append(path(" ".join(fiber_cmds), fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(batch_dots(knob_pts, fill=s["base"], stroke=s["stroke"], sw=1.0))

        els.append(polygon(outer_pts, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        inner_pts = regular_polygon_pts(cx, cy, r_cap * 0.56, 3, rot)
        els.append(polygon(inner_pts, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Hexon lattice lines
        hex_cmds = []
        for i in range(6):
            ox, oy = outer_pts[i]
            ix, iy = inner_pts[(i // 2) % 3]
            hex_cmds.append(f"M {fmt(ox)} {fmt(oy)} L {fmt(ix)} {fmt(iy)}")
        els.append(path(" ".join(hex_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        # Front-face penton base + short foreshortened knob
        front_knobs = []
        for ix, iy in inner_pts:
            els.append(circle(ix, iy, 2.6, fill=s["tint"], stroke=s["stroke"], sw=0.95, role="detail"))
            front_knobs.append((ix + (ix - cx) * 0.25, iy + (iy - cy) * 0.25, 1.8))
        els.append(batch_dots(front_knobs, fill=s["base"], stroke=s["stroke"], sw=0.9))

    elif mode == "reovirus_double":
        # Double-layered T=13 outer + T=2 inner core with 5-fold turrets + dsRNA segments
        r_out = 36.0 + (v % 4) * 1.4
        r_in = 22.0 + (v % 3) * 1.0
        n_tur = 10 + (v % 3) * 2
        tur_pts = []
        tur_cmds = []
        for i in range(n_tur):
            ang = math.radians(rot + 360.0 * i / n_tur)
            x0, y0 = clamp(cx + (r_out - 2.0) * math.cos(ang)), clamp(cy + (r_out - 2.0) * math.sin(ang))
            x1, y1 = clamp(cx + (r_out + 6.0) * math.cos(ang)), clamp(cy + (r_out + 6.0) * math.sin(ang))
            tur_cmds.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
            tur_pts.append((x1, y1, 2.3))
        els.append(path(" ".join(tur_cmds), fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(batch_dots(tur_pts, fill=s["base"], stroke=s["stroke"], sw=0.9))
        els.append(polygon(regular_polygon_pts(cx, cy, r_out, 12, rot), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx, cy, (r_out + r_in) * 0.5, fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3.5 2"))
        els.append(polygon(regular_polygon_pts(cx, cy, r_in, 6, rot + 15.0), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(cx, cy, r_in * 0.62, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
        # Segmented dsRNA rods inside core
        seg_cmds = []
        n_seg = 5 + (v % 3)
        for k in range(n_seg):
            yy = cy - 7.5 + k * (15.0 / max(1, n_seg - 1))
            half_w = math.sqrt(max(9.0, (r_in * 0.5) ** 2 - (yy - cy) ** 2)) - 1.5
            seg_cmds.append(f"M {fmt(cx - half_w)} {fmt(yy)} L {fmt(cx + half_w)} {fmt(yy)}")
        els.append(path(" ".join(seg_cmds), fill="none", stroke=s["stroke"], sw=1.15, role="detail"))
        # Inner RdRp transcription complexes anchored at 5-fold core vertices
        pol_pts = [
            (cx + (r_in * 0.78) * math.cos(math.radians(rot + 60.0 * k)),
             cy + (r_in * 0.78) * math.sin(math.radians(rot + 60.0 * k)), 1.9)
            for k in range(6)
        ]
        els.append(batch_dots(pol_pts, fill=s["tint"], stroke=s["stroke"], sw=0.85))

    else:
        # T=7 papovavirus / giant virus with stargate & fibril halo
        r_cap = 31.0 + (v % 4) * 1.4
        outer_pts = regular_polygon_pts(cx, cy, r_cap, 6, rot)
        if mode == "giant_stargate":
            # Dense fibril halo around giant icosahedral capsid
            n_fib = 18 + (v % 4) * 2
            fib_cmds = []
            for i in range(n_fib):
                ang = math.radians(rot + 360.0 * i / n_fib)
                x0, y0 = clamp(cx + (r_cap - 1.0) * math.cos(ang)), clamp(cy + (r_cap - 1.0) * math.sin(ang))
                x1, y1 = clamp(cx + (r_cap + 9.5) * math.cos(ang)), clamp(cy + (r_cap + 9.5) * math.sin(ang))
                fib_cmds.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
            els.append(path(" ".join(fib_cmds), fill="none", stroke=s["shade"], sw=1.0, role="detail"))
        else:
            # Outer T=7 skewed pentamer-capsomere halo ring
            els.append(circle(cx, cy, r_cap + 4.2, fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="3 3"))
        els.append(polygon(outer_pts, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        inner_hex = regular_polygon_pts(cx, cy, r_cap * 0.72, 6, rot + 30.0)
        els.append(polygon(inner_hex, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Facet spoke ribs connecting outer and inner vertices
        rib_cmds = [f"M {fmt(outer_pts[i][0])} {fmt(outer_pts[i][1])} L {fmt(inner_hex[i][0])} {fmt(inner_hex[i][1])}" for i in range(6)]
        els.append(path(" ".join(rib_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        # 5-pointed stargate or T=7 skewed capsomere rosette
        star_pts = []
        for i in range(10):
            ang = math.radians(rot + 36.0 * i)
            rr = r_cap * (0.48 if i % 2 == 0 else 0.22)
            star_pts.append((clamp(cx + rr * math.cos(ang)), clamp(cy + rr * math.sin(ang))))
        els.append(polygon(star_pts, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
        els.append(circle(cx, cy, 4.2 + (v % 3) * 0.5, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
        # Capsomere rings on vertices + inner dsDNA ring
        ring_pts = [(x, y, 2.4) for x, y in outer_pts]
        els.append(batch_dots(ring_pts, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95))
        els.append(circle(cx, cy, r_cap * 0.34, fill="none", stroke=s["stroke"], sw=0.9, role="detail", dash="2.5 2"))
    return els


# --- Archetype 3: Coronavirus Enveloped Spike-Trimer Virions -----------------
def render_coronavirus_spike_trimer_virion(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    cx, cy = 64.0, 64.0
    r_env = 26.5 + (v % 4) * 1.4
    n_spikes = cfg.get("n_spikes", 10 + (v % 4))
    stalk_len = cfg.get("stalk", 10.5 + (v % 3) * 1.0)
    head_r = cfg.get("head_r", 4.1)
    rot = -90.0 + (v % 5) * 7.0
    rbd_mask = cfg.get("rbd_mask", (v % 7) * 5)
    els: List[str] = []

    stalk_d, head_d = spike_trimer_cmds(cx, cy, r_env, stalk_len, head_r, n_spikes, rot, rbd_up_mask=rbd_mask)
    els.append(path(stalk_d, fill="none", stroke=s["stroke"], sw=1.4, role="contour"))
    els.append(path(head_d, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))

    # Lipid bilayer double envelope rings
    els.append(circle(cx, cy, r_env, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(cx, cy, r_env - 4.2, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail"))

    # M and E transmembrane proteins interspersed on envelope
    me_pts: List[Tuple[float, float, float]] = []
    for i in range(n_spikes):
        ang = math.radians(rot + (360.0 / n_spikes) * (i + 0.5))
        me_pts.append((cx + (r_env - 2.0) * math.cos(ang), cy + (r_env - 2.0) * math.sin(ang), 1.6))
    els.append(batch_dots(me_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))

    # Helical N-protein ribonucleoprotein (RNP) inside lumen
    turns = 2.6 + (v % 4) * 0.35
    els.append(
        path(
            spiral_coil_d(cx, cy, 3.0, r_env - 8.0, turns, phase=v * 0.55, steps=44),
            fill="none",
            stroke=p["stroke"],
            sw=1.35,
            role="contour",
        )
    )
    # N-protein beads along internal RNP
    beads = []
    for k in range(7 + (v % 4)):
        u = (k + 0.5) / (7 + (v % 4))
        ang = v * 0.55 + 2.0 * math.pi * turns * u
        rr = 3.0 + (r_env - 8.5 - 3.0) * u
        beads.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang), 1.85))
    els.append(batch_dots(beads, fill=s["tint"], stroke=s["stroke"], sw=0.85))

    # Optional glycan shield dots or HE esterase spikes + inner lipid bilayer leaflet dashed ring
    els.append(circle(cx, cy, r_env - 2.1, fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="3 2.5"))
    if cfg.get("he_spikes", False) or v % 3 == 1:
        he_pts = []
        for i in range(n_spikes):
            ang = math.radians(rot + (360.0 / n_spikes) * (i + 0.5))
            he_pts.append((cx + (r_env + 4.5) * math.cos(ang), cy + (r_env + 4.5) * math.sin(ang), 1.7))
        els.append(batch_dots(he_pts, fill=p["tint"], stroke=p["stroke"], sw=0.9))
    else:
        # Envelope E-protein viroporin pentamer pore marker
        ea = math.radians(rot + 20.0 + v * 17.0)
        els.append(circle(cx + (r_env - 2.0) * math.cos(ea), cy + (r_env - 2.0) * math.sin(ea), 2.3, fill=s["base"], stroke=s["stroke"], sw=0.9, role="detail"))
    return els


# --- Archetype 4: Enveloped Pleomorphic, Herringbone Flavivirus & Poxvirus ---
def render_pleomorphic_enveloped_virion(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    mode = cfg.get("mode", "pleomorphic")
    cx, cy = 64.0, 64.0
    els: List[str] = []

    if mode == "poxvirus_brick":
        # Brick-shaped complex virion with dumbbell core & 2 lateral bodies
        rx, ry = 40.0 + (v % 3) * 1.5, 29.0 + (v % 4) * 1.2
        rot = -12.0 + (v % 5) * 6.0
        els.append(
            rect(cx - rx, cy - ry, 2 * rx, 2 * ry, rx=14.0, fill=p["tint"], stroke=p["stroke"], sw=1.5,
                 role="contour", transform=f"rotate({fmt(rot)} {fmt(cx)} {fmt(cy)})")
        )
        # Surface tubules (mulberry-like wavy striations)
        tub_cmds = []
        for k in range(-2, 3):
            yy = cy + k * 9.0
            tub_cmds.append(wavy_path(cx - rx + 9.0, yy, cx + rx - 9.0, yy, 2.2, 3.0 + (v % 2) * 0.5, phase=k + v))
        els.append(path(" ".join(tub_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        # Biconcave dumbbell core
        d_core = (
            f"M {fmt(cx - 26)} {fmt(cy - 12)} C {fmt(cx - 10)} {fmt(cy - 5)} {fmt(cx + 10)} {fmt(cy - 5)} {fmt(cx + 26)} {fmt(cy - 12)} "
            f"Q {fmt(cx + 31)} {fmt(cy)} {fmt(cx + 26)} {fmt(cy + 12)} "
            f"C {fmt(cx + 10)} {fmt(cy + 5)} {fmt(cx - 10)} {fmt(cy + 5)} {fmt(cx - 26)} {fmt(cy + 12)} "
            f"Q {fmt(cx - 31)} {fmt(cy)} {fmt(cx - 26)} {fmt(cy - 12)} Z"
        )
        els.append(path(d_core, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Two lateral bodies nestled in core concavities
        els.append(ellipse(cx, cy - 13.5, 10.5, 4.8, fill=s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
        els.append(ellipse(cx, cy + 13.5, 10.5, 4.8, fill=s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
        # dsDNA hairpin genome inside core + palisade core-wall inner seam
        els.append(path(wavy_path(cx - 21, cy, cx + 21, cy, 3.5, 3.5, phase=v * 0.6), fill="none", stroke=WHITE_LUMEN, sw=1.3, role="detail"))
        els.append(circle(cx - 19.0, cy, 2.2, fill=s["tint"], stroke=s["stroke"], sw=0.85, role="detail"))
        els.append(circle(cx + 19.0, cy, 2.2, fill=s["tint"], stroke=s["stroke"], sw=0.85, role="detail"))

    elif mode == "flavivirus_herringbone":
        # Smooth icosahedral-like envelope tiled with flat E-protein dimers in herringbone raft
        r_env = 37.0 + (v % 4) * 1.3
        els.append(circle(cx, cy, r_env, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(cx, cy, r_env - 4.0, fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
        # 6 herringbone E-dimer rafts arranged radially
        rot = (v % 6) * 12.0 + (v // 6) * 4.0
        for i in range(6):
            ang = rot + i * 60.0
            rx_c, ry_c = rot_pt(cx, cy, 17.5, 0.0, ang)
            els.append(
                rect(rx_c - 9.0, ry_c - 3.6, 18.0, 7.2, rx=3.2, fill=s["tint"], stroke=s["stroke"], sw=1.05,
                     role="contour", transform=f"rotate({fmt(ang + 30.0)} {fmt(rx_c)} {fmt(ry_c)})")
            )
        els.append(circle(cx, cy, 10.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(spiral_coil_d(cx, cy, 2.0, 8.0, 2.0 + (v % 2) * 0.5, phase=v), fill="none", stroke=s["stroke"], sw=1.2, role="contour"))

    elif mode == "arenavirus_sandy":
        # Enveloped pleomorphic virion with host ribosome "sandy" granules + ambisense L/S RNA rings
        wob = 0.07 + (v % 4) * 0.02
        els.append(path(closed_blob(cx, cy, 35.0, 32.0, n=14, wobble=wob, phase=v * 0.8, freq=4), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(closed_blob(cx, cy, 29.5, 26.8, n=14, wobble=wob * 0.8, phase=v * 0.8, freq=4), fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
        # GP1/GP2 trimeric spikes around perimeter
        n_sp = 12 + (v % 4)
        st_d, hd_d = spike_trimer_cmds(cx, cy, 33.5, 6.5, 2.8, n_sp, rot_deg=v * 9.0)
        els.append(path(st_d, fill="none", stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(path(hd_d, fill=s["base"], stroke=s["stroke"], sw=1.0, role="contour"))
        # Two ambisense circular RNA loops (L and S) + Z-matrix ring
        els.append(ellipse(cx - 8.5, cy - 3.0, 10.5, 7.5, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(cx + 9.0, cy + 5.5, 7.5, 5.5, fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx - 8.5, cy - 3.0, 2.4, fill=s["base"], stroke=s["stroke"], sw=0.85, role="detail"))
        # Host ribosome grains ("arena" = sand)
        grains = [
            (cx - 14 + (k * 9 + v * 3) % 28, cy - 12 + (k * 13 + v * 5) % 24, 1.9)
            for k in range(8 + (v % 3))
        ]
        els.append(batch_dots(grains, fill=p["shade"], stroke=p["stroke"], sw=0.85))

    else:
        # Pleomorphic paramyxovirus / herpesvirus tegument virion
        rx = 34.0 + (v % 4) * 1.4
        ry = 28.0 + ((v + 2) % 4) * 1.5
        els.append(path(closed_blob(cx, cy, rx, ry, n=14, wobble=0.09, phase=v * 0.7, freq=3, rot_deg=v * 8.0), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Perimeter glycoprotein spikes (HN + F)
        sp_cmds = []
        tip_pts = []
        n_sp = 14 + (v % 4)
        for i in range(n_sp):
            ang = math.radians(i * 360.0 / n_sp + v * 7.0)
            x0 = clamp(cx + (rx - 2.0) * math.cos(ang))
            y0 = clamp(cy + (ry - 2.0) * math.sin(ang))
            x1 = clamp(cx + (rx + 7.0) * math.cos(ang))
            y1 = clamp(cy + (ry + 7.0) * math.sin(ang))
            sp_cmds.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
            tip_pts.append((x1, y1, 2.3 if i % 2 == 0 else 1.7))
        els.append(path(" ".join(sp_cmds), fill="none", stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(batch_dots(tip_pts, fill=s["base"], stroke=s["stroke"], sw=0.9))
        # Inner herringbone helical nucleocapsid or icosahedral capsid inside tegument
        if cfg.get("inner_icosa", False):
            els.append(circle(cx, cy, 22.5, fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
            els.append(polygon(regular_polygon_pts(cx, cy, 16.5, 6, -90.0 + v * 7.0), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(cx, cy, 8.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(path(spiral_coil_d(cx, cy, 1.5, 6.8, 2.2, phase=v), fill="none", stroke=s["stroke"], sw=1.2, role="contour"))
            # Tegument protein clusters surrounding icosahedral capsid
            teg_pts = [(cx + 21.0 * math.cos(math.radians(v * 15 + k * 72)), cy + 19.0 * math.sin(math.radians(v * 15 + k * 72)), 2.2) for k in range(5)]
            els.append(batch_dots(teg_pts, fill=s["tint"], stroke=s["stroke"], sw=0.85))
        else:
            els.append(path(wavy_path(cx - 20, cy - 8, cx + 20, cy - 8, 4.0, 3.0, phase=v), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(path(wavy_path(cx - 18, cy + 7, cx + 18, cy + 7, 4.0, 2.8, phase=v + 1.4), fill="none", stroke=s["stroke"], sw=1.4, role="contour"))
            els.append(circle(cx - 12, cy, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
            els.append(circle(cx + 12, cy, 2.5, fill=s["tint"], stroke=s["stroke"], sw=0.9, role="detail"))
            els.append(circle(cx, cy, 2.1, fill=s["base"], stroke=s["stroke"], sw=0.85, role="detail"))
    return els


# --- Archetype 5: Bullet-Shaped Rhabdovirus Virions (Rabies, VSV, Lyssavirus) ---
def render_rhabdovirus_bullet_virion(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    cx, cy = 64.0, 64.0
    ang_deg = cfg.get("angle", -25.0 + (v % 7) * 8.5)
    body_l = 46.0 + (v % 4) * 2.0
    body_r = 17.5 + (v % 3) * 1.2
    els: List[str] = []

    def xf(lx: float, ly: float) -> Tuple[float, float]:
        return rot_pt(cx, cy, lx, ly, ang_deg)

    # Bullet contour: planar base at lx = -body_l/2, rounded dome apex at lx = +body_l/2
    x_base = -body_l * 0.48
    x_cyl = body_l * 0.16
    x_tip = body_l * 0.56
    p_bl = xf(x_base, -body_r)
    p_cl = xf(x_cyl, -body_r)
    p_c1 = xf(x_tip, -body_r * 0.92)
    p_apex = xf(x_tip, 0.0)
    p_c2 = xf(x_tip, body_r * 0.92)
    p_cr = xf(x_cyl, body_r)
    p_br = xf(x_base, body_r)
    p_bmid = xf(x_base + 3.0, 0.0)

    # Surface G-glycoprotein trimer spikes along bullet perimeter
    sp_cmds: List[str] = []
    knob_pts: List[Tuple[float, float, float]] = []
    n_side = 5 + (v % 3)
    for side in (-1.0, 1.0):
        for k in range(n_side):
            lx = x_base + 5.0 + k * ((x_cyl - x_base - 4.0) / max(1, n_side - 1))
            a0 = xf(lx, side * body_r)
            a1 = xf(lx, side * (body_r + 7.2))
            sp_cmds.append(f"M {fmt(a0[0])} {fmt(a0[1])} L {fmt(a1[0])} {fmt(a1[1])}")
            knob_pts.append((a1[0], a1[1], 2.2))
    # Dome apex spikes
    for deg_d in (-52.0, -26.0, 0.0, 26.0, 52.0):
        rd = math.radians(deg_d)
        a0 = xf(x_cyl + (x_tip - x_cyl) * math.cos(rd), body_r * math.sin(rd))
        a1 = xf(x_cyl + (x_tip - x_cyl + 7.2) * math.cos(rd), (body_r + 7.2) * math.sin(rd))
        sp_cmds.append(f"M {fmt(a0[0])} {fmt(a0[1])} L {fmt(a1[0])} {fmt(a1[1])}")
        knob_pts.append((a1[0], a1[1], 2.2))

    els.append(path(" ".join(sp_cmds), fill="none", stroke=s["stroke"], sw=1.25, role="detail"))
    els.append(batch_dots(knob_pts, fill=s["base"], stroke=s["stroke"], sw=0.9))

    # Outer lipid envelope + M-matrix layer
    bullet_d = (
        f"M {fmt(p_bl[0])} {fmt(p_bl[1])} L {fmt(p_cl[0])} {fmt(p_cl[1])} "
        f"Q {fmt(p_c1[0])} {fmt(p_c1[1])} {fmt(p_apex[0])} {fmt(p_apex[1])} "
        f"Q {fmt(p_c2[0])} {fmt(p_c2[1])} {fmt(p_cr[0])} {fmt(p_cr[1])} "
        f"L {fmt(p_br[0])} {fmt(p_br[1])} Q {fmt(p_bmid[0])} {fmt(p_bmid[1])} {fmt(p_bl[0])} {fmt(p_bl[1])} Z"
    )
    els.append(path(bullet_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))

    # Inner M-protein matrix contour
    r_in = body_r - 3.8
    i_bl, i_cl = xf(x_base + 3.8, -r_in), xf(x_cyl, -r_in)
    i_c1, i_ap = xf(x_tip - 3.8, -r_in * 0.9), xf(x_tip - 3.8, 0.0)
    i_c2, i_cr, i_br = xf(x_tip - 3.8, r_in * 0.9), xf(x_cyl, r_in), xf(x_base + 3.8, r_in)
    in_d = (
        f"M {fmt(i_bl[0])} {fmt(i_bl[1])} L {fmt(i_cl[0])} {fmt(i_cl[1])} "
        f"Q {fmt(i_c1[0])} {fmt(i_c1[1])} {fmt(i_ap[0])} {fmt(i_ap[1])} "
        f"Q {fmt(i_c2[0])} {fmt(i_c2[1])} {fmt(i_cr[0])} {fmt(i_cr[1])} "
        f"L {fmt(i_br[0])} {fmt(i_br[1])} Z"
    )
    els.append(path(in_d, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))

    # Tightly wound helical ribonucleoprotein (RNP) striations inside bullet core
    n_turns = 7 + (v % 4)
    rnp_cmds = []
    for k in range(n_turns):
        u = (k + 0.5) / n_turns
        lx = (x_base + 6.5) + u * (x_tip - x_base - 13.5)
        # Taper amplitude toward hemispherical apex
        taper = 1.0 if lx < x_cyl else max(0.35, 1.0 - (lx - x_cyl) / max(1.0, (x_tip - x_cyl)) * 0.72)
        h_r = (r_in - 2.2) * taper
        a = xf(lx - 1.2, -h_r)
        b = xf(lx + 1.2, h_r)
        rnp_cmds.append(f"M {fmt(a[0])} {fmt(a[1])} L {fmt(b[0])} {fmt(b[1])}")
    els.append(path(" ".join(rnp_cmds), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Central hollow axial channel & L-polymerase + P-phosphoprotein cofactor complex
    ch0, ch1 = xf(x_base + 5.5, 0.0), xf(x_cyl + 5.0, 0.0)
    els.append(line(ch0[0], ch0[1], ch1[0], ch1[1], stroke=s["shade"], sw=1.2, role="detail", dash="3 2"))
    l_pos = xf(x_base + 10.5 + (v % 5) * 2.8, -1.8)
    p_pos = xf(x_base + 15.5 + (v % 5) * 2.8, 2.2)
    els.append(circle(l_pos[0], l_pos[1], 2.8, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
    els.append(circle(p_pos[0], p_pos[1], 2.1, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# --- Archetype 6: Filamentous Filovirus Virions (Ebola, Marburg, Shepherd's Crook) ---
def render_filovirus_filamentous_virion(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    shape = cfg.get("shape", "crook")
    tube_w = 7.6 + (v % 5) * 0.48 + (v // 5) * 0.14
    els: List[str] = []

    # Define centerline points for shepherd's crook, U-loop, figure-6, or S-filament
    pts: List[Tuple[float, float]] = []
    if shape == "crook":
        # Classic Ebola shepherd's crook
        dx = ((v * 3) % 11) * 0.9 - 4.5
        hook_r = 15.5 + (v % 7) * 0.6
        for i in range(13):
            u = i / 12.0
            if u < 0.55:
                t = u / 0.55
                pts.append((clamp(34.0 + dx + t * 50.0), clamp(92.0 - t * 44.0)))
            else:
                th = math.radians(-40.0 - ((u - 0.55) / 0.45) * (225.0 + (v % 5) * 5.0))
                pts.append((clamp(71.0 + dx + hook_r * math.cos(th)), clamp(38.0 + (hook_r - 1.0) * math.sin(th))))
    elif shape == "u_bend":
        # U-shaped Marburg filament
        rot_off = (v % 7) * 1.4 - 2.0
        arch_h = 22.0 + (v % 5) * 1.4
        for i in range(15):
            u = i / 14.0
            if u < 0.25:
                pts.append((clamp(36.0 + rot_off), clamp(96.0 - u * 160.0)))
            elif u > 0.75:
                pts.append((clamp(90.0 - rot_off), clamp(56.0 + (u - 0.75) * 160.0)))
            else:
                th = math.radians(180.0 - ((u - 0.25) / 0.5) * 180.0)
                pts.append((clamp(63.0 + (27.0 - rot_off) * math.cos(th)), clamp(56.0 - arch_h * math.sin(th))))
    elif shape == "loop6":
        # Figure-6 coiled filovirus
        r_loop = 17.5 + (v % 7) * 0.85
        tail_dx = ((v * 5) % 9) * 1.1 - 4.0
        for i in range(17):
            u = i / 16.0
            if u < 0.35:
                t = u / 0.35
                pts.append((clamp(28.0 + tail_dx + t * 24.0), clamp(28.0 + t * 34.0)))
            else:
                th = math.radians(140.0 - ((u - 0.35) / 0.65) * (295.0 + (v % 6) * 5.0))
                pts.append((clamp(68.0 + r_loop * math.cos(th)), clamp(70.0 + r_loop * math.sin(th))))
    else:
        # Sinuous S-wave filamentous virion
        amp = 13.0 + (v % 7) * 1.45
        for i in range(15):
            u = i / 14.0
            x = clamp(28.0 + u * 72.0)
            y = clamp(64.0 + amp * math.sin(2.0 * math.pi * (1.15 + (v % 5) * 0.12) * u + v * 0.45))
            pts.append((x, y))

    # Build smooth normal-offset outer envelope ribbon around centerline
    left_pts: List[Tuple[float, float]] = []
    right_pts: List[Tuple[float, float]] = []
    sp_cmds: List[str] = []
    gp_dots: List[Tuple[float, float, float]] = []
    for i, (px, py) in enumerate(pts):
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(len(pts) - 1, i + 1)]
        tx, ty = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        L = max(1e-5, math.hypot(tx, ty))
        nx, ny = -ty / L, tx / L
        lx, ly = clamp(px + nx * tube_w), clamp(py + ny * tube_w)
        rx, ry = clamp(px - nx * tube_w), clamp(py - ny * tube_w)
        left_pts.append((lx, ly))
        right_pts.append((rx, ry))
        if 0 < i < len(pts) - 1:
            for side in (1.0, -1.0):
                sx0, sy0 = clamp(px + side * nx * tube_w), clamp(py + side * ny * tube_w)
                sx1, sy1 = clamp(px + side * nx * (tube_w + 5.2)), clamp(py + side * ny * (tube_w + 5.2))
                sp_cmds.append(f"M {fmt(sx0)} {fmt(sy0)} L {fmt(sx1)} {fmt(sy1)}")
                gp_dots.append((sx1, sy1, 1.75))

    els.append(path(" ".join(sp_cmds), fill="none", stroke=s["stroke"], sw=1.1, role="detail"))
    els.append(batch_dots(gp_dots, fill=s["base"], stroke=s["stroke"], sw=0.85))

    env_poly = left_pts + list(reversed(right_pts))
    env_d = f"M {fmt(env_poly[0][0])} {fmt(env_poly[0][1])} " + " ".join(
        f"L {fmt(x)} {fmt(y)}" for x, y in env_poly[1:]
    ) + " Z"
    els.append(path(env_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Rounded endcaps
    els.append(circle(pts[0][0], pts[0][1], tube_w * 0.92, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(pts[-1][0], pts[-1][1], tube_w * 0.92, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))

    # Central helical NP ribonucleoprotein core & cross-striations
    core_d = f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])
    els.append(path(core_d, fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(path(core_d, fill="none", stroke=s["base"], sw=1.0, role="detail", dash="2.5 2.5"))

    # VP40 matrix dots
    m_pts = [(pts[i][0], pts[i][1], 1.7) for i in range(1, len(pts) - 1, 2)]
    els.append(batch_dots(m_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))
    return els


# --- Archetype 7: Segmented Influenza Ribonucleoprotein Virions (7+1 vRNPs) ---
def render_influenza_segmented_rnp(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    cx, cy = 64.0, 64.0
    filamentous = cfg.get("filamentous", False)
    n_seg = cfg.get("n_seg", 8)
    rot = -90.0 + (v % 6) * 10.0
    els: List[str] = []

    if not filamentous:
        r_env = 28.0 + (v % 4) * 1.1
        # Alternating HA trimer (rounded club) and NA tetramer (flat mushroom box) spikes
        ha_stalks, na_stalks = [], []
        ha_heads, na_heads = [], []
        n_sp = 12 + (v % 4)
        for i in range(n_sp):
            ang = math.radians(rot + 360.0 * i / n_sp)
            ca, sa = math.cos(ang), math.sin(ang)
            tx, ty = -sa, ca
            x0, y0 = clamp(cx + r_env * ca), clamp(cy + r_env * sa)
            is_na = (i % 3 == 0)
            slen = 11.0 if is_na else 9.0
            x1, y1 = clamp(cx + (r_env + slen) * ca), clamp(cy + (r_env + slen) * sa)
            if is_na:
                na_stalks.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
                # Square tetrameric NA mushroom head
                p1 = (clamp(x1 - tx * 3.6), clamp(y1 - ty * 3.6))
                p2 = (clamp(x1 + tx * 3.6), clamp(y1 + ty * 3.6))
                p3 = (clamp(x1 + tx * 3.6 + ca * 3.8), clamp(y1 + ty * 3.6 + sa * 3.8))
                p4 = (clamp(x1 - tx * 3.6 + ca * 3.8), clamp(y1 - ty * 3.6 + sa * 3.8))
                na_heads.append(
                    f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p2[0])} {fmt(p2[1])} "
                    f"L {fmt(p3[0])} {fmt(p3[1])} L {fmt(p4[0])} {fmt(p4[1])} Z"
                )
            else:
                ha_stalks.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
                ha_heads.append((clamp(x1 + ca * 2.5), clamp(y1 + sa * 2.5), 3.1))

        els.append(path(" ".join(ha_stalks), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(batch_dots(ha_heads, fill=p["base"], stroke=p["stroke"], sw=0.95))
        els.append(path(" ".join(na_stalks), fill="none", stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(path(" ".join(na_heads), fill=s["base"], stroke=s["stroke"], sw=1.0, role="contour"))

        # Lipid envelope + M1 matrix shell
        els.append(circle(cx, cy, r_env, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(cx, cy, r_env - 4.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.2, role="detail", dash="4 2"))

        # M2 ion channel tetramer pores
        for m_ang in (rot + 45.0, rot + 225.0):
            rad = math.radians(m_ang)
            mx, my = clamp(cx + (r_env - 1.5) * math.cos(rad)), clamp(cy + (r_env - 1.5) * math.sin(rad))
            els.append(circle(mx, my, 2.6, fill=s["tint"], stroke=s["stroke"], sw=1.0, role="detail"))

        # 8 (or 7) segmented vRNP rods with polymerase PB1-PB2-PA cap
        if cfg.get("top_view_7plus1", False):
            # Cross-sectional 7+1 concentric vRNP bundle
            els.append(circle(cx, cy, 4.4, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
            ring_pts = []
            for k in range(n_seg - 1):
                ang = math.radians(rot + 360.0 * k / (n_seg - 1))
                ring_pts.append((cx + 12.2 * math.cos(ang), cy + 12.2 * math.sin(ang), 3.9))
            els.append(batch_dots(ring_pts, fill=p["base"], stroke=p["stroke"], sw=1.05))
            inner_pts = [(x, y, 1.5) for x, y, _ in ring_pts] + [(cx, cy, 1.5)]
            els.append(batch_dots(inner_pts, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.85))
        else:
            # Side-cutaway parallel coiled vRNP segments of graded lengths
            seg_cmds = []
            pol_pts = []
            for k in range(n_seg):
                u = (k - (n_seg - 1) * 0.5) / max(1, (n_seg - 1) * 0.5)
                sx = cx + u * (r_env - 12.5)
                half_h = (r_env - 10.5) * (0.65 + 0.35 * (1.0 - abs(u)))
                seg_cmds.append(wavy_path(sx, cy - half_h, sx, cy + half_h, 1.4, 3.0, phase=k * 0.9 + v, steps=14))
                pol_pts.append((sx, cy - half_h, 1.7))
            els.append(path(" ".join(seg_cmds), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(batch_dots(pol_pts, fill=s["base"], stroke=s["stroke"], sw=0.85))
    else:
        # Filamentous Influenza clinical isolate virion
        f_off = (v % 5) * 1.2 - 2.4
        els.append(rect(24.0, 44.0 + f_off, 80.0, 40.0, rx=20.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(28.5, 48.5 + f_off, 71.0, 31.0, rx=15.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.05, role="detail", dash="4 2"))
        # Top/bottom HA & NA spikes
        sp_cmds, hd_pts = [], []
        n_fsp = 8 + (v % 5)
        for k in range(n_fsp):
            xx = 32.0 + k * (64.0 / max(1, n_fsp - 1))
            for sy, dy in ((44.0 + f_off, -8.5), (84.0 + f_off, 8.5)):
                sp_cmds.append(f"M {fmt(xx)} {fmt(sy)} L {fmt(xx)} {fmt(sy + dy)}")
                hd_pts.append((xx, sy + dy, 2.3 if (k % 3) else 2.8))
        els.append(path(" ".join(sp_cmds), fill="none", stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(batch_dots(hd_pts, fill=s["base"], stroke=s["stroke"], sw=0.9))
        # Polarized 8 vRNP bundle at leading tip + polymerase caps + M2 channel pores
        rnp_cmds = []
        pol_pts = []
        for k in range(n_seg):
            yy = 53.0 + f_off + k * (22.0 / max(1, n_seg - 1))
            x_end = 64.0 + ((k + v) % 4) * 3.2
            rnp_cmds.append(f"M {fmt(36.0 + (k % 3) * 2.0)} {fmt(yy)} L {fmt(x_end)} {fmt(yy)}")
            pol_pts.append((x_end, yy, 1.35))
        els.append(path(" ".join(rnp_cmds), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(batch_dots(pol_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))
        els.append(circle(86.0 + (v % 3) * 1.4, 64.0 + f_off, 5.5, fill=s["tint"], stroke=s["stroke"], sw=1.05, role="detail"))
        els.append(circle(96.0, 56.0 + f_off, 2.3, fill=s["base"], stroke=s["stroke"], sw=0.9, role="detail"))
    return els


# --- Archetype 8: Lentivirus / Retrovirus Conical Capsid Virions -------------
def render_lentivirus_retrovirus_virion(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    cx, cy = 64.0, 64.0
    mature = cfg.get("mature", True)
    r_env = 30.5 + (v % 4) * 1.1
    rot = (v % 7) * 9.0 - 25.0
    els: List[str] = []

    # Sparse gp120/gp41 Env trimer knobs (HIV has notably low trimer density, 7–14 spikes)
    n_env = cfg.get("n_env", 8 + (v % 4))
    st_d, hd_d = spike_trimer_cmds(cx, cy, r_env, 7.5, 3.3, n_env, rot_deg=-90.0 + rot)
    els.append(path(st_d, fill="none", stroke=s["stroke"], sw=1.3, role="contour"))
    els.append(path(hd_d, fill=s["base"], stroke=s["stroke"], sw=1.05, role="contour"))

    # Lipid envelope & MA (p17) matrix shell
    els.append(circle(cx, cy, r_env, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(cx, cy, r_env - 4.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.25, role="detail", dash="3.5 2"))

    if mature:
        # Mature conical fullerene p24 capsid core (12 pentamers + hexamer lattice)
        p_top = rot_pt(cx, cy, 0.0, -18.5, rot)
        p_tl = rot_pt(cx, cy, -12.5, -14.0, rot)
        p_tr = rot_pt(cx, cy, 12.5, -14.0, rot)
        p_bl = rot_pt(cx, cy, -5.8, 17.5, rot)
        p_br = rot_pt(cx, cy, 5.8, 17.5, rot)
        p_bot = rot_pt(cx, cy, 0.0, 19.5, rot)
        cone_d = (
            f"M {fmt(p_tl[0])} {fmt(p_tl[1])} Q {fmt(p_top[0])} {fmt(p_top[1])} {fmt(p_tr[0])} {fmt(p_tr[1])} "
            f"L {fmt(p_br[0])} {fmt(p_br[1])} Q {fmt(p_bot[0])} {fmt(p_bot[1])} {fmt(p_bl[0])} {fmt(p_bl[1])} Z"
        )
        els.append(path(cone_d, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))

        # Diploid (+)ssRNA strands inside conical capsid
        r1a, r1b = rot_pt(cx, cy, -4.0, -10.5, rot), rot_pt(cx, cy, -2.5, 11.5, rot)
        r2a, r2b = rot_pt(cx, cy, 4.0, -10.5, rot), rot_pt(cx, cy, 2.5, 11.5, rot)
        els.append(path(wavy_path(r1a[0], r1a[1], r1b[0], r1b[1], 1.8, 2.5, phase=v), fill="none", stroke=WHITE_LUMEN, sw=1.25, role="detail"))
        els.append(path(wavy_path(r2a[0], r2a[1], r2b[0], r2b[1], 1.8, 2.5, phase=v + 1.5), fill="none", stroke=s["tint"], sw=1.25, role="detail"))

        # RT, IN, and Protease enzyme complexes inside capsid
        enz_pts = [
            (*rot_pt(cx, cy, 0.0, -6.5, rot), 2.3),
            (*rot_pt(cx, cy, -3.2, 4.0, rot), 2.1),
            (*rot_pt(cx, cy, 3.2, 6.5, rot), 2.0),
        ]
        els.append(batch_dots(enz_pts, fill=s["base"], stroke=s["stroke"], sw=0.9))
    else:
        # Immature Gag polyprotein radial lattice ring before protease cleavage
        els.append(circle(cx, cy, r_env - 9.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy, r_env - 16.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        # Radial Gag spoke struts
        spokes = []
        n_gag = 14 + (v % 4)
        for k in range(n_gag):
            ang = math.radians(rot + 360.0 * k / n_gag)
            a0 = (clamp(cx + (r_env - 16.5) * math.cos(ang)), clamp(cy + (r_env - 16.5) * math.sin(ang)))
            a1 = (clamp(cx + (r_env - 9.0) * math.cos(ang)), clamp(cy + (r_env - 9.0) * math.sin(ang)))
            spokes.append(f"M {fmt(a0[0])} {fmt(a0[1])} L {fmt(a1[0])} {fmt(a1[1])}")
        els.append(path(" ".join(spokes), fill="none", stroke=p["tint"], sw=1.0, role="detail"))
        els.append(path(spiral_coil_d(cx, cy, 2.0, r_env - 19.0, 2.0, phase=v), fill="none", stroke=s["stroke"], sw=1.25, role="contour"))
    return els


# --- Archetype 9: Myovirus Contractile-Tail Bacteriophages (T4, Mu, P1) ------
def render_myovirus_contractile_phage(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    contracted = cfg.get("contracted", False)
    cx = 64.0
    head_cy = 35.0 + (v % 3) * 1.2
    head_rx = 16.0 + (v % 3) * 1.2
    head_ry = 19.0 + (v % 3) * 1.0 if cfg.get("prolate", True) else 16.5
    els: List[str] = []

    # Prolate icosahedral capsid head (6-vertex stretched polygon)
    head_pts = [
        (cx, clamp(head_cy - head_ry)),
        (clamp(cx + head_rx), clamp(head_cy - head_ry * 0.45)),
        (clamp(cx + head_rx), clamp(head_cy + head_ry * 0.45)),
        (cx, clamp(head_cy + head_ry)),
        (clamp(cx - head_rx), clamp(head_cy + head_ry * 0.45)),
        (clamp(cx - head_rx), clamp(head_cy - head_ry * 0.45)),
    ]
    els.append(polygon(head_pts, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Internal head facet triangulation
    els.append(
        path(
            f"M {fmt(head_pts[5][0])} {fmt(head_pts[5][1])} L {fmt(head_pts[1][0])} {fmt(head_pts[1][1])} "
            f"M {fmt(head_pts[4][0])} {fmt(head_pts[4][1])} L {fmt(head_pts[2][0])} {fmt(head_pts[2][1])} "
            f"M {fmt(cx)} {fmt(head_pts[0][1])} L {fmt(cx)} {fmt(head_pts[3][1])}",
            fill="none",
            stroke=p["shade"],
            sw=0.95,
            role="detail",
        )
    )
    # Coiled dsDNA inside head
    els.append(
        path(
            spiral_coil_d(cx, head_cy, 2.0, head_rx * 0.62, 2.5 + (v % 3) * 0.3, phase=v * 0.7),
            fill="none",
            stroke=s["stroke"],
            sw=1.25,
            role="contour",
        )
    )

    # Neck collar & fibritin whiskers
    collar_y = head_cy + head_ry + 2.5
    els.append(rect(cx - 7.0, collar_y - 2.0, 14.0, 4.0, rx=1.5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
    els.append(
        path(
            f"M {fmt(cx - 7.0)} {fmt(collar_y)} Q {fmt(cx - 16.0)} {fmt(collar_y + 2.5)} {fmt(cx - 21.0)} {fmt(collar_y - 2.0)} "
            f"M {fmt(cx + 7.0)} {fmt(collar_y)} Q {fmt(cx + 16.0)} {fmt(collar_y + 2.5)} {fmt(cx + 21.0)} {fmt(collar_y - 2.0)}",
            fill="none",
            stroke=s["shade"],
            sw=1.0,
            role="detail",
        )
    )

    # Contractile tail sheath (extended vs shortened/widened contracted + protruding needle tube)
    sheath_top = collar_y + 2.5
    if contracted:
        sheath_h = 16.0 + (v % 3) * 1.2
        sheath_w = 15.0
        base_y = sheath_top + sheath_h + 15.0
        # Exposed inner tail tube piercing downward
        els.append(rect(cx - 2.6, sheath_top + sheath_h, 5.2, 26.0, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        # Injection DNA stream at bottom tip
        els.append(path(wavy_path(cx, sheath_top + sheath_h + 26.0, cx, 108.0, 3.0, 2.0, phase=v), fill="none", stroke=s["stroke"], sw=1.3, role="contour"))
    else:
        sheath_h = 30.0 + (v % 3) * 1.5
        sheath_w = 10.5
        base_y = sheath_top + sheath_h + 2.5

    els.append(rect(cx - sheath_w * 0.5, sheath_top, sheath_w, sheath_h, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Helical sheath rings
    n_rings = 5 if contracted else 7
    ring_cmds = []
    for k in range(1, n_rings):
        yy = sheath_top + k * (sheath_h / n_rings)
        ring_cmds.append(f"M {fmt(cx - sheath_w * 0.48)} {fmt(yy)} L {fmt(cx + sheath_w * 0.48)} {fmt(yy)}")
    els.append(path(" ".join(ring_cmds), fill="none", stroke=p["tint"], sw=0.95, role="detail"))

    # Hexagonal baseplate & spikes
    bp_y = clamp(base_y, 70.0, 92.0)
    bp_pts = [
        (cx - 11.5, bp_y),
        (cx - 8.0, bp_y - 3.5),
        (cx + 8.0, bp_y - 3.5),
        (cx + 11.5, bp_y),
        (cx + 7.5, bp_y + 4.0),
        (cx - 7.5, bp_y + 4.0),
    ]
    els.append(polygon(bp_pts, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))

    # 6 jointed long tail fibers (3 pairs left & right)
    spread = 28.0 + (v % 4) * 3.2
    foot_y = 107.0 if not contracted else 101.0
    fiber_cmds = []
    for side in (-1.0, 1.0):
        for idx_f, (kx, ky, fx) in enumerate([
            (0.62, -9.0, 1.05),
            (0.45, -2.0, 0.78),
            (0.28, 4.0, 0.48),
        ]):
            sx0 = cx + side * (9.5 - idx_f * 2.0)
            sy0 = bp_y + 1.0
            knee_x = clamp(cx + side * spread * kx)
            knee_y = clamp(bp_y + ky)
            foot_x = clamp(cx + side * spread * fx)
            fiber_cmds.append(f"M {fmt(sx0)} {fmt(sy0)} L {fmt(knee_x)} {fmt(knee_y)} L {fmt(foot_x)} {fmt(foot_y)}")
    els.append(path(" ".join(fiber_cmds), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    return els


# --- Archetype 10: Siphovirus, Podovirus & Filamentous M13 Bacteriophages ----
def render_siphovirus_podovirus_filament_phage(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    morph = cfg.get("morph", "siphovirus")
    els: List[str] = []

    if morph == "siphovirus":
        # Isometric icosahedral capsid + long flexible non-contractile curved tail (lambda/T5)
        hx, hy, hr = 52.0 + (v % 3) * 3.0, 36.5, 17.5 + (v % 3) * 0.9
        els.append(polygon(regular_polygon_pts(hx, hy, hr, 6, -90.0 + (v % 4) * 5.0), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(hx, hy, hr * 0.56, 3, -90.0), fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(hx, hy, 4.0, fill=s["tint"], stroke=s["stroke"], sw=0.95, role="detail"))
        # Portal connector
        els.append(rect(hx - 4.0, hy + hr - 1.0, 8.0, 4.5, rx=1.5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        # Long sinuous flexible tail
        bend = 16.0 + (v % 5) * 3.5
        tx1, ty1 = hx, hy + hr + 3.5
        tx2, ty2 = clamp(hx + (bend if v % 2 == 0 else -bend * 0.5)), 103.0
        c1x, c1y = clamp(hx + bend * 0.9), 68.0
        c2x, c2y = clamp(hx - bend * 0.7), 86.0
        els.append(path(f"M {fmt(tx1)} {fmt(ty1)} C {fmt(c1x)} {fmt(c1y)} {fmt(c2x)} {fmt(c2y)} {fmt(tx2)} {fmt(ty2)}", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path(f"M {fmt(tx1)} {fmt(ty1)} C {fmt(c1x)} {fmt(c1y)} {fmt(c2x)} {fmt(c2y)} {fmt(tx2)} {fmt(ty2)}", fill="none", stroke=p["tint"], sw=1.0, role="detail", dash="2 2.5"))
        # Distal tail tip receptor-binding fiber
        els.append(circle(tx2, ty2, 3.0, fill=s["base"], stroke=s["stroke"], sw=1.0, role="contour"))
        els.append(
            path(
                f"M {fmt(tx2)} {fmt(ty2 + 2.5)} L {fmt(clamp(tx2 - 8.0))} {fmt(clamp(ty2 + 7.0))} "
                f"M {fmt(tx2)} {fmt(ty2 + 2.5)} L {fmt(clamp(tx2 + 8.0))} {fmt(clamp(ty2 + 7.0))} "
                f"M {fmt(tx2)} {fmt(ty2 + 2.5)} L {fmt(tx2)} {fmt(clamp(ty2 + 8.0))}",
                fill="none",
                stroke=s["stroke"],
                sw=1.15,
                role="detail",
            )
        )

    elif morph == "podovirus":
        # Large icosahedral head + short stubby non-contractile tail + 6 short tail fibers (T7/phi29)
        cx, cy, hr = 64.0, 50.0, 26.5 + (v % 4) * 1.1
        rot = -90.0 + (v % 5) * 4.0
        els.append(polygon(regular_polygon_pts(cx, cy, hr, 6, rot), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(cx, cy, hr * 0.58, 3, rot), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Coiled dsDNA packaged around internal ejectosome core stack (T7 gp14/15/16)
        els.append(path(spiral_coil_d(cx, cy, 3.0, hr * 0.65, 2.2 + (v % 3) * 0.25, phase=v * 0.5), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(rect(cx - 5.5, cy - 6.0, 11.0, 22.0, rx=3.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        # Portal dodecamer collar + short conical stubby tail
        ty0 = cy + hr - 1.0
        els.append(rect(cx - 9.0, ty0 - 2.5, 18.0, 4.0, rx=1.6, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(
            polygon(
                [(cx - 7.5, ty0), (cx + 7.5, ty0), (cx + 4.5, ty0 + 16.5), (cx - 4.5, ty0 + 16.5)],
                fill=s["base"],
                stroke=s["stroke"],
                sw=1.3,
                role="contour",
            )
        )
        # 6 short angled tail fibers
        fb = []
        for side in (-1.0, 1.0):
            for k, (ox, ey) in enumerate([(7.0, 14.0), (14.5, 20.5), (21.0, 16.0)]):
                fb.append(f"M {fmt(cx + side * 6.0)} {fmt(ty0 + 4.0 + k * 2.5)} L {fmt(cx + side * (6.0 + ox))} {fmt(clamp(ty0 + ey))}")
        els.append(path(" ".join(fb), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(cx, ty0 + 18.0, 2.2, fill=s["tint"], stroke=s["stroke"], sw=0.95, role="detail"))

    else:
        # Filamentous Inovirus (M13/fd): helical pVIII capsid shaft + pIII/pVI adsorption tip + circular ssDNA
        ang = (-38.0, -30.0, -22.0, 22.0, 30.0, 38.0)[v % 6]
        cx, cy = 64.0, 64.0
        half_l = 33.5 + (v % 3) * 1.5
        rad_t = 6.0 + (v % 3) * 0.5

        def xf(lx: float, ly: float) -> Tuple[float, float]:
            return rot_pt(cx, cy, lx, ly, ang)

        c_pts = [xf(-half_l, -rad_t), xf(half_l, -rad_t), xf(half_l, rad_t), xf(-half_l, rad_t)]
        els.append(polygon(c_pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Overlapping pVIII major coat protein alpha-helical shingles
        sh_cmds = []
        n_sh = 11 + (v % 4)
        for k in range(n_sh):
            lx = -half_l + 4.0 + k * ((2.0 * half_l - 8.0) / max(1, n_sh - 1))
            a0 = xf(lx - 2.0, -rad_t + 0.6)
            a1 = xf(lx + 2.5, rad_t - 0.6)
            sh_cmds.append(f"M {fmt(a0[0])} {fmt(a0[1])} L {fmt(a1[0])} {fmt(a1[1])}")
        els.append(path(" ".join(sh_cmds), fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        # pVII/pIX blunt end cap + inner packing collar
        cap_l = xf(-half_l - 2.0, 0.0)
        els.append(circle(cap_l[0], cap_l[1], rad_t * 0.92, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        col_r = xf(-half_l + 5.0, 0.0)
        els.append(circle(col_r[0], col_r[1], 2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.85, role="detail"))
        # pIII/pVI receptor-binding phage-display knobbed tip
        tip_base = xf(half_l, 0.0)
        els.append(circle(tip_base[0], tip_base[1], rad_t * 0.9, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        p3_cmds = []
        p3_dots = []
        for off_y in (-5.5, 0.0, 5.5):
            t1 = xf(half_l + 9.5, off_y)
            p3_cmds.append(f"M {fmt(tip_base[0])} {fmt(tip_base[1])} L {fmt(t1[0])} {fmt(t1[1])}")
            p3_dots.append((t1[0], t1[1], 2.1))
        els.append(path(" ".join(p3_cmds), fill="none", stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(batch_dots(p3_dots, fill=s["tint"], stroke=s["stroke"], sw=0.9))
        # Circular ssDNA core axis
        a_s, b_s = xf(-half_l + 3.0, 0.0), xf(half_l - 3.0, 0.0)
        els.append(line(a_s[0], a_s[1], b_s[0], b_s[1], stroke=s["stroke"], sw=1.1, role="detail", dash="3 2"))
    return els


# --- Archetype 11: Phage Lytic & Lysogenic Cycles on Bacterial Host ----------
def render_phage_lytic_lysogenic_cycle(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    stage = cfg.get("stage", "lytic")
    els: List[str] = []

    # Rod-shaped bacterial host cell body
    bx, by, bw, bh = 22.0, 56.0, 84.0, 44.0
    if stage == "lysis_burst":
        # Ruptured bacterial envelope with bursting progeny phages
        els.append(
            path(
                "M 42 58 L 28 58 Q 20 58 20 78 Q 20 98 28 98 L 96 98 Q 106 98 106 78 Q 106 58 92 58 L 84 58",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Jagged holin-endolysin rupture teeth
        els.append(
            path(
                "M 42 58 L 48 51 L 55 59 L 64 49 L 73 59 L 80 52 L 84 58",
                fill="none",
                stroke=s["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # Escaping mini-phages radiating upward
        for k, (px, py, rot_p) in enumerate([(44.0, 32.0, -25.0), (64.0, 26.0, 0.0), (85.0, 33.0, 25.0)]):
            dx = (v % 4 - 1.5) * 1.4
            els.append(polygon(regular_polygon_pts(px + dx, py, 6.2, 6, rot_p - 90.0), fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
            t_end = rot_pt(px + dx, py, 0.0, 12.0, rot_p)
            els.append(line(px + dx, py + 5.5, t_end[0], t_end[1], stroke=s["stroke"], sw=1.1, role="detail"))
        # Fragmented host nucleoid inside lysed cell
        els.append(path(wavy_path(34, 78, 92, 78, 5.0, 3.0 + (v % 3) * 0.5, phase=v), fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="4 2"))
    elif stage == "lysogenic_prophage":
        # Intact bacterial host with integrated prophage DNA inside circular chromosome
        els.append(rect(bx, by - 4.0, bw, bh + 4.0, rx=22.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(bx + 4.0, by, bw - 8.0, bh - 4.0, rx=18.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
        # Circular bacterial chromosome + highlighted integrated prophage segment
        els.append(ellipse(64.0, 74.0, 26.0 + (v % 3) * 1.5, 13.5, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Highlighted prophage insertion arc + repressor dimer dots
        ang0 = -35.0 + (v % 5) * 8.0
        a1 = (64.0 + 26.0 * math.cos(math.radians(ang0)), 74.0 + 13.5 * math.sin(math.radians(ang0)))
        a2 = (64.0 + 26.0 * math.cos(math.radians(ang0 + 75.0)), 74.0 + 13.5 * math.sin(math.radians(ang0 + 75.0)))
        els.append(path(f"M {fmt(a1[0])} {fmt(a1[1])} Q 84 62 {fmt(a2[0])} {fmt(a2[1])}", fill="none", stroke=s["stroke"], sw=1.65, role="contour"))
        # B-DNA zoom callout at top showing attL/attR prophage integration
        els.extend(bdna_helix(28.0, 32.0, 100.0, 32.0, 6.2, 2.5 + (v % 3) * 0.3, s, phase0_deg=v * 25.0))
        els.extend(arrow_seg(64.0, 42.0, 64.0, 56.0, p["stroke"], sw=1.15, dash="3 2"))
        els.append(circle(44.0 + (v % 4) * 3.0, 74.0, 3.2, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
    else:
        # Adsorption & DNA injection into host cell
        els.append(rect(bx, by + 4.0, bw, bh - 2.0, rx=20.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(bx + 4.0, by + 8.0, bw - 8.0, bh - 10.0, rx=16.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
        # Docked phage perched on upper bacterial envelope
        px = 54.0 + (v % 5) * 4.5
        els.append(polygon(regular_polygon_pts(px, 28.0, 10.5, 6, -90.0), fill=s["tint"], stroke=s["stroke"], sw=1.4, role="contour"))
        els.append(rect(px - 3.2, 38.5, 6.4, 17.5, rx=1.2, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(
            path(
                f"M {fmt(px - 3.2)} 54 L {fmt(px - 12.0)} 60 M {fmt(px + 3.2)} 54 L {fmt(px + 12.0)} 60",
                fill="none",
                stroke=s["stroke"],
                sw=1.2,
                role="detail",
            )
        )
        # Injected phage DNA entering cytoplasm
        els.append(path(wavy_path(px, 56.0, px, 88.0, 3.5, 2.5, phase=v * 0.7), fill="none", stroke=s["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(px + 14.0, 66.0, px + 14.0, 86.0, p["stroke"], sw=1.15))
        # Host chromosome loop
        els.append(ellipse(38.0 if px > 60.0 else 86.0, 81.0, 11.5, 8.5, fill="none", stroke=p["shade"], sw=1.15, role="detail", dash="3 2"))
    return els


# --- Archetype 12: Viroids, Satellite Viruses & Prion Amyloid Fibrils --------
def render_viroid_prion_subviral(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    kind = cfg.get("kind", "viroid")
    els: List[str] = []

    if kind == "viroid":
        # Rod-like covalently closed circular ssRNA viroid with base-paired stem-loops & hammerhead bulge
        y0 = 64.0
        tilt = -12.0 + (v % 7) * 4.2
        def xf(lx: float, ly: float) -> Tuple[float, float]:
            return rot_pt(64.0, y0, lx, ly, tilt)
        # Upper and lower paired RNA backbones with internal bulge loops
        up_pts, lo_pts = [], []
        rungs = []
        n_bp = 11 + (v % 4)
        for k in range(n_bp):
            lx = -38.0 + k * (76.0 / (n_bp - 1))
            bulge = 5.5 if k in (3, 7) else 0.0
            a = xf(lx, -6.0 - bulge)
            b = xf(lx, 6.0 + bulge)
            up_pts.append(a); lo_pts.append(b)
            if bulge == 0.0:
                rungs.append(f"M {fmt(a[0])} {fmt(a[1])} L {fmt(b[0])} {fmt(b[1])}")
        # Closed terminal hairpin loops
        l_cap = xf(-45.5, 0.0)
        r_cap = xf(45.5, 0.0)
        loop_d = (
            f"M {fmt(up_pts[0][0])} {fmt(up_pts[0][1])} "
            + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in up_pts[1:])
            + f" Q {fmt(r_cap[0])} {fmt(r_cap[1])} {fmt(lo_pts[-1][0])} {fmt(lo_pts[-1][1])} "
            + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in reversed(lo_pts[:-1]))
            + f" Q {fmt(l_cap[0])} {fmt(l_cap[1])} {fmt(up_pts[0][0])} {fmt(up_pts[0][1])} Z"
        )
        els.append(path(loop_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(" ".join(rungs), fill="none", stroke=s["stroke"], sw=1.15, role="detail"))
        # Central conserved region (CCR) bulge rings + terminal hairpin loop markers
        b1 = xf(-16.0, 0.0)
        b2 = xf(14.0, 0.0)
        els.append(circle(b1[0], b1[1], 4.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(b2[0], b2[1], 4.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        # Hammerhead catalytic cleavage site (top) + complementary Mg2+ ribozyme branch (bottom) for centered symmetry
        c_pos = xf(-10.0 + (v % 5) * 5.0, -21.0)
        m_pos = xf(10.0 - (v % 5) * 5.0, 21.0)
        els.append(circle(c_pos[0], c_pos[1], 3.8, fill=s["base"], stroke=s["stroke"], sw=1.05, role="contour"))
        els.extend(arrow_seg(c_pos[0], c_pos[1] + 4.2, c_pos[0], y0 - 10.0, s["stroke"], sw=1.05))
        els.append(circle(m_pos[0], m_pos[1], 3.4, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(m_pos[0], m_pos[1] - 3.6, m_pos[0], y0 + 10.0, stroke=p["shade"], sw=1.0, role="detail", dash="2.5 2"))

    elif kind == "prion_conversion":
        # PrP^C alpha-helical monomer -> templated misfolding -> PrP^Sc beta-sheet amyloid fibril stack
        # Left: PrP^C three alpha-helices
        els.append(path(wavy_path(24, 34, 24, 58, 3.8, 3.0, phase=v), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(wavy_path(34, 38, 34, 62, 3.8, 3.0, phase=v + 1.0), fill="none", stroke=p["base"], sw=1.45, role="contour"))
        els.append(circle(29.0, 74.0, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Templated conversion arrow
        els.extend(arrow_seg(44.0, 62.0, 60.0, 62.0, s["stroke"], sw=1.35))
        # Right: Stacked cross-beta amyloid fibril protofilament ribbons
        n_layers = 5 + (v % 3)
        for k in range(n_layers):
            yy = 28.0 + k * (68.0 / n_layers)
            off = (k % 2) * 2.5
            # Beta-strand chevron arrow ribbon
            pts = [
                (66.0 + off, yy),
                (96.0 + off, yy),
                (103.0 + off, yy + 4.2),
                (96.0 + off, yy + 8.4),
                (66.0 + off, yy + 8.4),
            ]
            els.append(polygon(pts, fill=s["tint"] if k % 2 == 0 else s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
        # Inter-strand H-bond dashes
        els.append(line(82.0, 26.0, 82.0, 102.0, stroke=p["shade"], sw=1.0, role="detail", dash="2.5 2.5"))

    else:
        # HDV / Hepatitis Delta satellite virion inside helper HBsAg envelope
        cx, cy = 64.0, 64.0
        r_out = 35.0 + (v % 3) * 1.4
        els.append(circle(cx, cy, r_out, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Helper HBsAg surface antigen knobs
        n_ag = 12 + (v % 4)
        ag_pts = [
            (cx + (r_out + 3.5) * math.cos(math.radians(v * 7 + 360.0 * i / n_ag)),
             cy + (r_out + 3.5) * math.sin(math.radians(v * 7 + 360.0 * i / n_ag)), 2.5)
            for i in range(n_ag)
        ]
        els.append(batch_dots(ag_pts, fill=p["base"], stroke=p["stroke"], sw=0.95))
        # Inner HDAg ribonucleoprotein ring + rod-like circular RNA + self-cleaving ribozyme arc
        els.append(circle(cx, cy, r_out - 4.5, fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="3 2.5"))
        els.append(circle(cx, cy, r_out - 9.0, fill=WHITE_LUMEN, stroke=s["stroke"], sw=1.25, role="contour"))
        els.append(rect(cx - 17.0, cy - 5.5, 34.0, 11.0, rx=5.5, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(line(cx - 14.0, cy, cx + 14.0, cy, stroke=p["stroke"], sw=1.0, role="detail", dash="2 2"))
        # HDAg-S / HDAg-L dimers along RNA rod
        dots = [(cx - 11.0 + k * 7.3, cy, 2.2) for k in range(4)]
        els.append(batch_dots(dots, fill=s["base"], stroke=s["stroke"], sw=0.9))
        els.append(circle(cx + ((v % 5) - 2) * 3.5, cy - 13.0, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# =============================================================================
# SECTION B: VIRAL ENTRY, MEMBRANE FUSION, REPLICATION & EGRESS (Archetypes 13–20)
# =============================================================================

# --- Archetype 13: Viral Receptor Attachment & Coreceptor Handoff ------------
def render_viral_receptor_attachment(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    mode = cfg.get("mode", "ace2_rbd")
    els: List[str] = []
    # Host plasma membrane lipid bilayer across lower third (batched heads -> 4 prims)
    curve = -6.0 if mode == "endocytic_pit" else (2.0 * ((v % 3) - 1))
    els.extend(
        lipid_bilayer(
            18.0,
            110.0,
            88.0,
            6.5,
            p,
            curve=curve,
            head_r=2.0,
            gap_ranges=[(54.0, 74.0)] if mode != "coreceptor" else [(44.0, 56.0), (70.0, 84.0)],
            max_heads_per_leaflet=12,
        )
    )

    if mode == "coreceptor":
        # Primary receptor (e.g. CD4 Ig-like stalk) + 7-TM GPCR coreceptor (CCR5/CXCR4)
        els.append(rect(47.0, 62.0, 6.0, 34.0, rx=2.8, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(50.0, 58.0, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # 7-TM serpentine coreceptor bundle
        for k in range(4):
            els.append(rect(70.5 + k * 3.4, 75.0, 2.6, 23.0, rx=1.2, fill=s["tint"], stroke=s["stroke"], sw=0.95, role="contour"))
        els.append(path("M 71.8 75 Q 76 66 82.0 75", fill="none", stroke=s["stroke"], sw=1.25, role="contour"))
        # Incoming viral glycoprotein trimer engaging primary + shifting to coreceptor
        vx = 52.0 + (v % 7) * 2.1
        vy = 29.0 + (v // 7) * 1.6
        els.append(circle(vx, vy, 12.2 + (v % 3) * 0.4, fill=s["tint"], stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(vx - 6.0, vy + 12.0), (vx + 6.0, vy + 12.0), (vx + 2.0, vy + 24.0), (vx - 2.0, vy + 24.0)], fill=s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
        els.extend(arrow_seg(vx + 7.0, vy + 24.0, 74.0, 66.0, s["stroke"], sw=1.2, dash="3 2"))
    elif mode == "sialic_glycan":
        # Branched sialic-acid glycan tree (alpha-2,3 / alpha-2,6) engaging viral HA globular head
        els.append(rect(61.0, 76.0, 6.0, 22.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Glycan branches (squares/diamonds/circles representing GlcNAc, Gal, Neu5Ac)
        arm_dy = (v % 5) * 1.4 - 2.8
        els.append(path(f"M 64 76 L 64 64 L 52 {fmt(54 + arm_dy)} M 64 64 L 76 {fmt(54 - arm_dy)}", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(52, 48 + arm_dy), (57, 53 + arm_dy), (52, 58 + arm_dy), (47, 53 + arm_dy)], fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        els.append(polygon([(76, 48 - arm_dy), (81, 53 - arm_dy), (76, 58 - arm_dy), (71, 53 - arm_dy)], fill=s["tint"], stroke=s["stroke"], sw=1.1, role="contour"))
        # Viral hemagglutinin trimer docked onto left sialic acid diamond
        hx = 46.0 + (v % 7) * 2.2
        hy = 33.0 + (v // 7) * 1.5
        els.append(ellipse(hx, hy, 12.0, 10.5, fill=s["tint"], stroke=s["stroke"], sw=1.4, role="contour"))
        els.append(rect(hx - 3.0, 18.0, 6.0, 7.0, rx=1.8, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        els.append(path(f"M {fmt(hx - 4.0)} {fmt(hy + 10.0)} L 51 {fmt(49 + arm_dy)} M {fmt(hx + 4.0)} {fmt(hy + 10.0)} L 54 {fmt(49 + arm_dy)}", fill="none", stroke=s["stroke"], sw=1.15, role="detail"))
    else:
        # Receptor-binding domain (RBD) lock-and-key docking onto dimeric receptor (ACE2 / DPP4 / APN / TIM-1)
        # Host transmembrane receptor stalk + claw/peptidase ectodomain
        els.append(rect(60.5, 72.0, 7.0, 26.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        claw_d = (
            "M 48 64 Q 48 52 58 54 L 64 60 L 70 54 Q 80 52 80 64 Q 80 74 64 74 Q 48 74 48 64 Z"
        )
        els.append(path(claw_d, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Viral trimer spike descending from upper viral envelope arc
        els.append(path("M 26 20 Q 64 30 102 20", fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
        tilt = (v % 9 - 4) * 2.2 + (v // 9) * 1.1
        sx = 64.0 + tilt
        els.append(rect(sx - 3.5, 24.0, 7.0, 14.0, rx=2.0, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        # Trimeric S1/RBD head with engaging RBM wedge
        els.append(ellipse(sx - 8.0, 41.0, 6.5, 5.5, fill=s["tint"], stroke=s["stroke"], sw=1.15, role="contour"))
        els.append(ellipse(sx + 8.0, 41.0, 6.5, 5.5, fill=s["tint"], stroke=s["stroke"], sw=1.15, role="contour"))
        els.append(polygon([(sx - 6.0, 43.0), (sx + 6.0, 43.0), (sx, 57.0)], fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        # Interaction contact ticks (H-bonds / salt bridge)
        els.append(line(sx - 4.0, 56.0, 60.0, 60.0, stroke=p["stroke"], sw=1.0, role="detail", dash="2 2"))
        els.append(line(sx + 4.0, 56.0, 68.0, 60.0, stroke=p["stroke"], sw=1.0, role="detail", dash="2 2"))
    return els


# --- Archetype 14: Class I / II / III Viral Membrane Fusion Hairpins ---------
def render_membrane_fusion_class123(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    cls = cfg.get("fclass", "class1")
    stage = cfg.get("stage", "hairpin")
    els: List[str] = []

    if stage == "fusion_pore":
        # Hemifusion stalk / expanding aqueous fusion pore uniting viral & host bilayers
        els.extend(lipid_bilayer(18.0, 110.0, 44.0, 5.2, p, curve=8.0, head_r=1.8, pitch_factor=0.95, gap_ranges=[(52.0, 76.0)], max_heads_per_leaflet=16))
        els.extend(lipid_bilayer(18.0, 110.0, 84.0, 5.2, s, curve=-8.0, head_r=1.8, pitch_factor=0.95, gap_ranges=[(52.0, 76.0)], max_heads_per_leaflet=16))
        # Curved continuous pore neck walls
        neck_w = 10.0 + (v % 4) * 2.2
        els.append(path(f"M {fmt(64 - neck_w - 6)} 44 Q {fmt(64 - neck_w)} 64 {fmt(64 - neck_w - 6)} 84", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(f"M {fmt(64 + neck_w + 6)} 44 Q {fmt(64 + neck_w)} 64 {fmt(64 + neck_w + 6)} 84", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Viral RNA genome passing downward through fusion pore
        els.append(path(wavy_path(64.0, 22.0, 64.0, 106.0, 3.8, 3.5, phase=v * 0.6), fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
        els.extend(arrow_seg(64.0, 96.0, 64.0, 108.0, s["stroke"], sw=1.2))
    else:
        # Upper viral membrane & lower target endosomal/plasma membrane
        gap_y = 26.0 if stage == "extended" else 34.0
        els.extend(lipid_bilayer(18.0, 110.0, gap_y, 5.0, s, curve=4.0, head_r=1.8, max_heads_per_leaflet=12))
        els.extend(lipid_bilayer(18.0, 110.0, 128.0 - gap_y, 5.0, p, curve=-4.0, head_r=1.8, max_heads_per_leaflet=12))

        if cls == "class1":
            # Class I: Central HR1 coiled-coil 3-helix core + antiparallel HR2 outer helices (6-helix bundle)
            h_top, h_bot = gap_y + 6.0, 128.0 - gap_y - 6.0
            for ox in (-5.0, 0.0, 5.0):
                els.append(rect(64.0 + ox - 2.0, h_top, 4.0, h_bot - h_top, rx=2.0, fill=s["base"], stroke=s["stroke"], sw=1.05, role="contour"))
            # Outer HR2 fold-back hairpin helices
            fold_x = 13.0 + (v % 9) * 1.55 + (v // 9) * 0.7
            for side in (-1.0, 1.0):
                els.append(
                    path(
                        f"M {fmt(64 + side * 6)} {fmt(h_bot - 4)} C {fmt(64 + side * fold_x)} {fmt(h_bot + 2)} "
                        f"{fmt(64 + side * fold_x)} {fmt(h_top + 12)} {fmt(64 + side * 12)} {fmt(h_top + 4)}",
                        fill="none",
                        stroke=p["stroke"],
                        sw=1.55,
                        role="contour",
                    )
                )
            # Membrane-pulling force arrows
            els.extend(arrow_seg(28.0, 44.0 + (v % 5) * 1.2, 28.0, 60.0 + (v % 5) * 1.2, s["stroke"], sw=1.15))
            els.extend(arrow_seg(100.0, 84.0 - (v % 5) * 1.2, 100.0, 68.0 - (v % 5) * 1.2, p["stroke"], sw=1.15))
        elif cls == "class2":
            # Class II: Elongated beta-barrel DI-DII-DIII domains rotating into trimeric hairpin
            for side in (-1.0, 1.0):
                tilt = (14.5 + (v % 9) * 1.7 + (v // 9) * 0.8) * side
                els.append(
                    polygon(
                        [
                            (64.0 + side * 4.0, gap_y + 7.0),
                            (64.0 + tilt, 64.0),
                            (64.0 + side * 6.0, 128.0 - gap_y - 6.0),
                            (64.0 + side * 2.0, 64.0),
                        ],
                        fill=s["tint"] if side < 0 else p["tint"],
                        stroke=s["stroke"],
                        sw=1.3,
                        role="contour",
                    )
                )
                # Hydrophobic fusion loop tip anchored in target bilayer
                els.append(circle(64.0 + side * 6.0, 128.0 - gap_y - 3.0, 2.8, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
            els.append(rect(59.0, 56.0, 10.0, 16.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        else:
            # Class III: Reversible VSV-G / herpesvirus gB bipartite fusion loops + central alpha-helical tripod
            for side in (-1.0, 1.0):
                x_mid = 64.0 + side * (14.5 + (v % 9) * 1.45 + (v // 9) * 0.7)
                els.append(
                    path(
                        f"M 64 {fmt(gap_y + 7)} L {fmt(x_mid)} 64 L {fmt(64 + side * 9)} {fmt(128 - gap_y - 6)}",
                        fill="none",
                        stroke=s["stroke"],
                        sw=1.55,
                        role="contour",
                    )
                )
                els.append(circle(x_mid, 64.0, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
            els.append(rect(61.5, gap_y + 8.0, 5.0, 128.0 - 2 * gap_y - 16.0, rx=2.2, fill=s["tint"], stroke=s["stroke"], sw=1.15, role="contour"))
            # Reversible pH-switch double-headed arc
            els.extend(arrow_seg(26.0, 54.0, 26.0, 74.0, p["stroke"], sw=1.1))
            els.extend(arrow_seg(102.0, 74.0, 102.0, 54.0, s["stroke"], sw=1.1))
    return els


# --- Archetype 15: Reverse Transcription & Proviral Integration --------------
def render_reverse_transcription_provirus(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    stage = cfg.get("stage", "rt_synthesis")
    els: List[str] = []

    if stage == "proviral_integration":
        # Host dsDNA chromosome (bdna_helix) bent at intasome active site inserting viral LTR cDNA
        els.extend(bdna_helix(18.0, 82.0, 52.0, 78.0, 5.5, 1.6, p, phase0_deg=v * 18.0))
        els.extend(bdna_helix(76.0, 78.0, 110.0, 82.0, 5.5, 1.6, p, phase0_deg=v * 18.0 + 40.0))
        # Tetrameric integrase intasome core
        els.append(ellipse(64.0, 68.0, 18.5 + (v % 3) * 1.0, 13.5, fill=s["tint"], stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(circle(55.0, 66.0, 5.5, fill=s["base"], stroke=s["stroke"], sw=1.05, role="detail"))
        els.append(circle(73.0, 66.0, 5.5, fill=s["base"], stroke=s["stroke"], sw=1.05, role="detail"))
        # Viral cDNA proviral loop descending into intasome with 5'-LTR / 3'-LTR boxes
        els.extend(bdna_helix(64.0, 20.0, 64.0, 62.0, 5.2, 2.0 + (v % 2) * 0.4, s, phase0_deg=v * 20.0))
        els.append(rect(53.0, 74.0, 10.0, 5.5, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(rect(65.0, 74.0, 10.0, 5.5, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        # Strand-transfer staggered-cut arrows
        els.extend(arrow_seg(54.0, 52.0, 54.0, 71.0, p["stroke"], sw=1.1))
        els.extend(arrow_seg(74.0, 52.0, 74.0, 71.0, p["stroke"], sw=1.1))
    else:
        # Reverse transcriptase heterodimer (p66/p51) converting ssRNA -> RNA:DNA hybrid -> dsDNA
        # Top: (+)ssRNA template strand entering from left
        els.append(path(wavy_path(18.0, 40.0, 56.0, 40.0, 3.2, 3.0 + (v % 3) * 0.4, phase=v), fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
        # Right: Nascent dsDNA proviral duplex exiting via bdna_helix
        els.extend(bdna_helix(72.0, 48.0, 110.0, 48.0, 5.8, 1.8 + (v % 3) * 0.3, p, phase0_deg=v * 22.0))
        # RT polymerase hand-shaped p66/p51 complex in center
        rt_x = 62.0 + (v % 3) * 1.8
        els.append(ellipse(rt_x, 48.0, 16.0, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(rt_x - 5.0, 46.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(rt_x + 6.5, 51.0, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
        # tRNA primer cloverleaf or RNase H cleaved RNA fragments below
        els.append(path(wavy_path(22.0, 78.0, 48.0, 78.0, 2.8, 2.0, phase=v + 1.0), fill="none", stroke=s["shade"], sw=1.2, role="detail", dash="3 2"))
        els.extend(arrow_seg(62.0, 63.0, 62.0, 80.0, p["stroke"], sw=1.2))
        # Linear LTR-gag-pol-env-LTR proviral schematic bar at bottom
        els.append(rect(20.0, 86.0, 14.0, 12.0, rx=2.0, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(rect(34.0, 86.0, 60.0, 12.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(94.0, 86.0, 14.0, 12.0, rx=2.0, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        # Internal ORF dividers
        els.append(line(54.0, 86.0, 54.0, 98.0, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(74.0, 86.0, 74.0, 98.0, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


# --- Archetype 16: Viral RdRp Polymerase, Cap-Snatching & ExoN Proofreading ---
def render_viral_rdrp_replication_transcription(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    mode = cfg.get("mode", "rdrp")
    cx, cy = 64.0, 62.0
    els: List[str] = []

    if mode == "cap_snatching":
        # Influenza PB1-PB2-PA heterotrimer snatching host m7G cap
        els.append(ellipse(cx, cy, 24.0, 17.5, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # PB2 cap-binding lobe (left) & PA endonuclease lobe (right)
        els.append(circle(cx - 19.0, cy - 11.0, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(cx + 19.0, cy - 11.0, 9.5, fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        # Host capped pre-mRNA entering from top-left
        els.append(circle(24.0, 32.0, 4.2, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(path(wavy_path(28.0, 32.0, 88.0, 32.0, 3.0, 3.0 + (v % 3) * 0.4, phase=v), fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
        # Cleavage flash at PA site
        els.extend(arrow_seg(cx + 19.0, 40.0, cx + 19.0, 34.0, s["stroke"], sw=1.2))
        # Viral template RNA loop entering bottom and primed viral mRNA exiting right
        els.append(path(wavy_path(22.0, 92.0, 106.0, 92.0, 3.4, 3.5, phase=v + 1.2), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(cx, cy + 18.0, cx, 86.0, p["stroke"], sw=1.2))
    elif mode == "exon_proofreading":
        # Coronavirus nsp12 RdRp + nsp7/nsp8 sliding poles + nsp14-nsp10 ExoN proofreading subunit
        els.append(ellipse(54.0, 58.0, 18.0, 15.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # nsp8 twin sliding-pole extensions guiding dsRNA exit
        els.append(rect(70.0, 46.0, 22.0, 6.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(rect(70.0, 64.0, 22.0, 6.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # nsp14 ExoN proofreading domain excising mismatched nucleotide
        els.append(circle(36.0, 78.0, 10.5, fill=s["tint"], stroke=s["stroke"], sw=1.4, role="contour"))
        els.append(circle(26.0, 92.0, 3.2, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(36.0, 88.0, 29.0, 92.0, s["stroke"], sw=1.15))
        # Template + nascent RNA duplex passing through catalytic palm
        els.append(path(wavy_path(18.0, 55.0, 108.0, 55.0, 2.2, 4.0 + (v % 3) * 0.4, phase=v), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(wavy_path(44.0, 61.0, 108.0, 61.0, 2.2, 3.0, phase=v + 1.5), fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
        # Helicase nsp13 unwinding upstream RNA
        els.append(polygon(regular_polygon_pts(32.0, 34.0, 8.5, 6, v * 10.0), fill=s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
    else:
        # Right-hand RdRp (Fingers / Palm / Thumb cupped architecture) replicating (+)ssRNA -> dsRNA RF
        hand_d = (
            f"M 40 44 Q 44 26 64 26 Q 86 26 88 46 Q 90 66 78 78 "
            f"Q 64 86 48 78 Q 36 70 40 44 Z"
        )
        els.append(path(hand_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Active-site catalytic palm cavity + twin Mg2+ ions
        els.append(circle(64.0, 56.0, 11.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(circle(60.5, 56.0, 2.4, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
        els.append(circle(67.5, 56.0, 2.4, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
        # Template RNA entering top-left, exiting bottom-right with nascent complementary strand
        els.append(path(wavy_path(18.0, 48.0, 108.0, 52.0, 3.0, 4.0 + (v % 3) * 0.5, phase=v), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(wavy_path(64.0, 62.0, 108.0, 64.0, 2.6, 2.5, phase=v + 1.2), fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
        # Incoming NTP pool dots
        ntps = [(32.0 + k * 9.0, 94.0 + (k % 2) * 4.0, 2.6) for k in range(4)]
        els.append(batch_dots(ntps, fill=s["tint"], stroke=s["stroke"], sw=0.95))
        els.extend(arrow_seg(46.0, 89.0, 58.0, 70.0, s["stroke"], sw=1.15, dash="3 2"))
    return els


# --- Archetype 17: Double-Membrane Replication Organelles (DMVs & Crown Pore) ---
def render_double_membrane_vesicle_dmv(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    cx, cy = 64.0, 64.0
    mode = cfg.get("mode", "dmv_pore")
    els: List[str] = []

    if mode == "spherule_invagination":
        # ER / outer-mitochondrial membrane with bulb-like viral replication spherules
        els.extend(lipid_bilayer(18.0, 110.0, 86.0, 5.2, p, curve=0.0, head_r=1.8, gap_ranges=[(42.0, 54.0), (74.0, 86.0)], max_heads_per_leaflet=12))
        for sx, rad in ((48.0, 17.5 + (v % 3) * 1.0), (80.0, 15.5 + ((v + 1) % 3) * 1.0)):
            els.append(circle(sx, 54.0, rad, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(rect(sx - 4.0, 70.0, 8.0, 18.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            # Crown replicase ring at spherule neck
            els.append(rect(sx - 6.5, 76.0, 13.0, 5.0, rx=2.0, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
            els.append(path(spiral_coil_d(sx, 54.0, 2.0, rad - 5.0, 2.2, phase=v + sx * 0.1), fill="none", stroke=s["stroke"], sw=1.25, role="contour"))
        # Exported (+)ssRNA emerging into cytosol
        els.append(path(wavy_path(48.0, 88.0, 48.0, 108.0, 3.0, 2.0, phase=v), fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
    else:
        # Concentric Double-Membrane Vesicle (DMV) + hexameric nsp3-nsp4 molecular crown pore
        r_out = 33.5 + (v % 4) * 1.2
        r_in = r_out - 6.5
        els.append(circle(cx, cy + 4.0, r_out, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(cx, cy + 4.0, r_in, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        # Perinuclear intermembrane lumen dashes
        els.append(circle(cx, cy + 4.0, (r_out + r_in) * 0.5, fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="3 3"))
        # dsRNA replication intermediates shielded inside DMV lumen
        els.append(path(spiral_coil_d(cx, cy + 4.0, 3.0, r_in - 6.0, 2.6 + (v % 3) * 0.35, phase=v * 0.7), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(spiral_coil_d(cx, cy + 4.0, 5.0, r_in - 8.5, 2.1, phase=v * 0.7 + 1.4), fill="none", stroke=s["shade"], sw=1.1, role="detail"))

        # Hexameric transmembrane crown pore complex at top (or angled) of DMV
        pore_ang = -90.0 + (v % 5 - 2) * 12.0
        px, py = rot_pt(cx, cy + 4.0, 0.0, -(r_out - 2.0), pore_ang + 90.0)
        els.append(
            rect(px - 9.0, py - 6.5, 18.0, 13.0, rx=3.0, fill=s["base"], stroke=s["stroke"], sw=1.3,
                 role="contour", transform=f"rotate({fmt(pore_ang + 90.0)} {fmt(px)} {fmt(py)})")
        )
        # Crown prongs projecting outward into cytosol
        p_out1 = rot_pt(px, py, -7.0, -10.0, pore_ang + 90.0)
        p_out2 = rot_pt(px, py, 7.0, -10.0, pore_ang + 90.0)
        els.append(line(px - 4.0, py - 4.0, p_out1[0], p_out1[1], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(line(px + 4.0, py - 4.0, p_out2[0], p_out2[1], stroke=s["stroke"], sw=1.3, role="contour"))
        # Nascent mRNA threading out through crown pore into cytoplasm
        exit_end = rot_pt(px, py, 0.0, -21.0, pore_ang + 90.0)
        els.append(path(wavy_path(px, py + 4.0, exit_end[0], exit_end[1], 2.5, 2.2, phase=v), fill="none", stroke=s["stroke"], sw=1.35, role="contour"))

        # ER membrane tether connector at bottom
        els.append(path("M 20 104 Q 44 100 56 101 M 72 101 Q 84 100 108 104", fill="none", stroke=p["shade"], sw=1.25, role="detail"))
    return els


# --- Archetype 18: Viral Budding, Gag Lattice & ESCRT-III Scission -----------
def render_viral_budding_escrt_scission(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    stage = cfg.get("stage", "escrt_scission")
    els: List[str] = []

    # Host plasma membrane left & right flanking arms
    neck_half = 8.0 if stage == "escrt_scission" else (14.0 if stage == "early_bud" else 3.0)
    els.extend(
        lipid_bilayer(
            18.0,
            110.0,
            86.0,
            5.2,
            p,
            curve=3.0,
            head_r=1.8,
            pitch_factor=0.95,
            gap_ranges=[(64.0 - neck_half - 2.0, 64.0 + neck_half + 2.0)],
            max_heads_per_leaflet=16,
        )
    )

    bud_cy = 48.0 if stage != "released" else 42.0
    bud_r = 21.5 + (v % 4) * 1.0
    # Budding viral sphere + envelope spikes
    st_d, hd_d = spike_trimer_cmds(64.0, bud_cy, bud_r, 6.2, 2.5, 9 + (v % 3), rot_deg=-90.0 + (v % 5) * 6.0)
    els.append(path(st_d, fill="none", stroke=s["stroke"], sw=1.15, role="detail"))
    els.append(path(hd_d, fill=s["base"], stroke=s["stroke"], sw=0.95, role="contour"))
    els.append(circle(64.0, bud_cy, bud_r, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))

    # Internal Gag/M1 curvature-inducing crescent lattice
    els.append(circle(64.0, bud_cy, bud_r - 4.5, fill=WHITE_LUMEN, stroke=p["base"], sw=1.35, role="detail", dash="4 2"))
    els.append(path(spiral_coil_d(64.0, bud_cy, 2.5, bud_r - 8.5, 2.2, phase=v * 0.8), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))

    if stage == "escrt_scission":
        # Membrane bud stalk + ESCRT-III helical constricting spiral + VPS4 ATPase hexamer
        els.append(path(f"M {fmt(64 - neck_half)} 68 L {fmt(64 - neck_half * 0.7)} 86 M {fmt(64 + neck_half)} 68 L {fmt(64 + neck_half * 0.7)} 86", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        for k in range(3):
            yy = 72.0 + k * 4.8
            els.append(ellipse(64.0, yy, neck_half + 3.0 - k * 1.1, 2.3, fill=s["tint"], stroke=s["stroke"], sw=1.15, role="contour"))
        # VPS4 ATPase ring below neck
        els.append(polygon(regular_polygon_pts(64.0, 99.0, 7.5, 6, v * 10.0), fill=s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
        # Inward constriction arrows
        els.extend(arrow_seg(38.0, 77.0, 52.0, 77.0, s["stroke"], sw=1.15))
        els.extend(arrow_seg(90.0, 77.0, 76.0, 77.0, s["stroke"], sw=1.15))
    elif stage == "early_bud":
        els.append(path(f"M {fmt(64 - neck_half)} 66 Q {fmt(64 - neck_half)} 82 {fmt(64 - neck_half - 4)} 86 M {fmt(64 + neck_half)} 66 Q {fmt(64 + neck_half)} 82 {fmt(64 + neck_half + 4)} 86", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.extend(arrow_seg(64.0, 98.0, 64.0, 74.0, p["stroke"], sw=1.25))
    else:
        # Scission complete: released virion ascending away from resealed plasma membrane
        els.extend(arrow_seg(64.0, 78.0, 64.0, 66.0, s["stroke"], sw=1.25))
        els.append(line(56.0, 86.0, 72.0, 86.0, stroke=p["stroke"], sw=1.35, role="contour", dash="3 2"))
    return els


# --- Archetype 19: Antigenic Drift vs Reassortment Antigenic Shift -----------
def render_antigenic_drift_shift_reassortment(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    mech = cfg.get("mech", "shift")
    els: List[str] = []

    if mech == "shift":
        # Two parental segmented viruses (top-left avian, top-right human) co-infecting central cell -> reassortant bottom
        # Parent A (left)
        els.append(circle(35.0, 32.0, 12.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(30.0, 27.0, 30.0, 37.0, stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(line(35.0, 25.0, 35.0, 39.0, stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(line(40.0, 27.0, 40.0, 37.0, stroke=p["stroke"], sw=1.25, role="detail"))
        # Parent B (right)
        els.append(circle(93.0, 32.0, 12.5, fill=s["tint"], stroke=s["stroke"], sw=1.4, role="contour"))
        els.append(line(88.0, 27.0, 88.0, 37.0, stroke=s["stroke"], sw=1.25, role="detail"))
        els.append(line(93.0, 25.0, 93.0, 39.0, stroke=s["stroke"], sw=1.25, role="detail"))
        els.append(line(98.0, 27.0, 98.0, 37.0, stroke=s["stroke"], sw=1.25, role="detail"))
        # Co-infection arrows converging on mixing-vessel host cell
        els.extend(arrow_seg(46.0, 41.0, 56.0, 53.0, p["stroke"], sw=1.2))
        els.extend(arrow_seg(82.0, 41.0, 72.0, 53.0, s["stroke"], sw=1.2))
        # Mixing vessel host cell outline
        els.append(ellipse(64.0, 64.0, 22.0, 13.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.15, role="detail", dash="3 2"))
        # Emerging chimeric reassortant progeny at bottom with mixed p & s segments + hybrid spikes
        els.extend(arrow_seg(64.0, 77.0, 64.0, 86.0, s["stroke"], sw=1.25))
        ry = 98.0
        els.append(circle(64.0, ry, 11.5, fill=p["tint"], stroke=s["stroke"], sw=1.45, role="contour"))
        # Hybrid segments (alternating colors)
        off_s = (v % 3) - 1
        els.append(line(58.0, ry - 5.0, 58.0, ry + 5.0, stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(line(62.0 + off_s, ry - 6.0, 62.0 + off_s, ry + 6.0, stroke=s["stroke"], sw=1.3, role="detail"))
        els.append(line(66.0 + off_s, ry - 6.0, 66.0 + off_s, ry + 6.0, stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(line(70.0, ry - 5.0, 70.0, ry + 5.0, stroke=s["stroke"], sw=1.3, role="detail"))
        # Chimeric surface dots
        mix_pts = [(64.0 + 13.8 * math.cos(math.radians(v * 15 + i * 60)), ry + 13.8 * math.sin(math.radians(v * 15 + i * 60)), 1.7) for i in range(6)]
        els.append(batch_dots(mix_pts, fill=s["base"], stroke=s["stroke"], sw=0.85))
    else:
        # Antigenic Drift: 3 sequential viral variants acquiring point mutations on spike loop -> escaping antibody
        xs = [29.0, 64.0, 99.0]
        for idx_k, xx in enumerate(xs):
            r_v = 11.5
            els.append(circle(xx, 64.0, r_v, fill=p["tint"] if idx_k < 2 else s["tint"], stroke=p["stroke"] if idx_k < 2 else s["stroke"], sw=1.4, role="contour"))
            # Spikes progressively mutating shape/dots
            n_sp = 6 + idx_k
            st_d, hd_d = spike_trimer_cmds(xx, 64.0, r_v, 4.5, 2.0, n_sp, rot_deg=-90.0 + v * 7.0 + idx_k * 12.0)
            els.append(path(st_d, fill="none", stroke=p["stroke"] if idx_k == 0 else s["stroke"], sw=1.05, role="detail"))
            els.append(path(hd_d, fill=p["base"] if idx_k == 0 else s["base"], stroke=p["stroke"] if idx_k == 0 else s["stroke"], sw=0.9, role="contour"))
            # Mutation hotspot dots on variant 2 & 3
            if idx_k >= 1:
                muts = [(xx + (k - 0.5) * 6.0, 64.0 + ((k + v) % 2 - 0.5) * 6.0, 1.9) for k in range(idx_k + 1)]
                els.append(batch_dots(muts, fill=s["base"], stroke=s["stroke"], sw=0.85))
        # Progression arrows
        els.extend(arrow_seg(44.0, 64.0, 49.5, 64.0, p["stroke"], sw=1.15))
        els.extend(arrow_seg(78.5, 64.0, 84.0, 64.0, s["stroke"], sw=1.15))
        # Neutralizing antibody binding Variant 1 (top-left) vs repelled from drifted Variant 3 (top-right)
        els.append(path(mini_antibody_d(29.0, 34.0, 1.25, 180.0), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(mini_antibody_d(99.0, 28.0, 1.25, 155.0), fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="2.5 2"))
        # Escape cross / barrier above Variant 3
        els.append(line(92.0, 40.0, 106.0, 46.0, stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(line(106.0, 40.0, 92.0, 46.0, stroke=s["stroke"], sw=1.35, role="contour"))
        # Timeline / mutation-accumulation wave below
        els.append(path(wavy_path(22.0, 96.0, 106.0, 96.0, 3.5 + (v % 3), 3.0, phase=v), fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    return els


# --- Archetype 20: Direct-Acting & Host-Targeted Antiviral Mechanisms --------
def render_antiviral_mechanism_action(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    moa = cfg.get("moa", "protease")
    cx, cy = 64.0, 64.0
    els: List[str] = []

    if moa == "protease":
        # Viral homodimeric protease (Mpro / HIV-PR) with active-site cleft blocked by covalent peptidomimetic
        # Two heart-shaped dimer lobes
        els.append(path("M 64 46 C 48 24 22 36 24 64 C 26 90 50 96 64 82 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 64 46 C 80 24 106 36 104 64 C 102 90 78 96 64 82 Z", fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Catalytic dyad pocket in center
        els.append(ellipse(64.0, 64.0, 11.5, 8.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        # Small-molecule hexagonal inhibitor wedged into active site
        rot_inh = (v % 6) * 15.0
        els.append(polygon(regular_polygon_pts(64.0, 64.0, 7.2, 6, rot_inh), fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
        els.append(circle(64.0, 64.0, 2.3, fill=s["tint"], stroke=s["stroke"], sw=0.9, role="detail"))
        # Blocked polyprotein cleavage arrow
        els.extend(arrow_seg(30.0, 24.0, 56.0, 42.0, s["stroke"], sw=1.2, inhib=True))
        els.append(path(wavy_path(24.0, 102.0, 104.0, 102.0, 2.5, 4.0, phase=v), fill="none", stroke=p["shade"], sw=1.15, role="detail", dash="3 2"))
    elif moa == "nucleoside_terminator":
        # Nucleoside analogue incorporated into nascent RNA strand causing chain termination
        els.append(path(wavy_path(18.0, 44.0, 108.0, 44.0, 2.4, 4.0, phase=v), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        # Growing complementary strand stopping at analogue
        stop_x = 68.0 + (v % 4) * 3.0
        els.append(line(20.0, 58.0, stop_x, 58.0, stroke=p["base"], sw=1.6, role="contour"))
        # Base-pair rungs up to stop_x
        rungs = [f"M {fmt(24 + k * 7.5)} 46 L {fmt(24 + k * 7.5)} 58" for k in range(int((stop_x - 22) / 7.5))]
        els.append(path(" ".join(rungs), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        # Highlighted ribose-modified nucleoside analogue pentagon + nitrile/cyano blocker
        els.append(polygon(regular_polygon_pts(stop_x + 4.0, 58.0, 7.5, 5, -90.0 + (v % 3) * 10.0), fill=s["base"], stroke=s["stroke"], sw=1.35, role="contour"))
        # Chain-termination stop bar
        els.extend(arrow_seg(stop_x + 13.0, 58.0, stop_x + 25.0, 58.0, s["stroke"], sw=1.35, inhib=True))
        # Incoming rejected NTPs below
        els.append(batch_dots([(74.0, 84.0, 3.0), (86.0, 88.0, 3.0), (98.0, 82.0, 3.0)], fill=s["tint"], stroke=s["stroke"], sw=0.95))
        els.extend(arrow_seg(82.0, 79.0, stop_x + 12.0, 66.0, s["stroke"], sw=1.1, dash="2.5 2", inhib=True))
    else:
        # Capsid assembly modulator (CAM) / neuraminidase or integrase chelation inhibitor
        els.append(polygon(regular_polygon_pts(cx, cy, 26.0, 6, -90.0 + (v % 6) * 8.0), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Misassembled / locked dimer-dimer wedges around perimeter
        n_w = 5 + (v % 3)
        w_pts = []
        for i in range(n_w):
            ang = math.radians(v * 12.0 + 360.0 * i / n_w)
            wx, wy = clamp(cx + 26.0 * math.cos(ang)), clamp(cy + 26.0 * math.sin(ang))
            w_pts.append((wx, wy, 3.6))
        els.append(batch_dots(w_pts, fill=s["base"], stroke=s["stroke"], sw=1.0))
        els.append(circle(cx, cy, 12.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(polygon(regular_polygon_pts(cx, cy, 6.5, 6, v * 15.0), fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(20.0, 24.0, 44.0, 42.0, s["stroke"], sw=1.2, inhib=True))
        els.extend(arrow_seg(108.0, 104.0, 84.0, 86.0, s["stroke"], sw=1.2, inhib=True))
    return els


# =============================================================================
# SECTION C: STRUCTURAL IMMUNOLOGY, ANTIBODIES & B-CELL MATURATION (21–28)
# =============================================================================

# --- Archetype 21: Neutralizing & bnAb Fab Footprints on Viral Trimers -------
def render_antibody_trimer_footprint(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    site = cfg.get("site", "rbd_apex")
    cx = 64.0
    els: List[str] = []

    # Viral membrane base curve at bottom
    els.append(path("M 22 104 Q 64 95 106 104", fill="none", stroke=p["shade"], sw=1.4, role="contour"))
    els.append(path("M 26 108 Q 64 100 102 108", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))

    # Central glycoprotein homotrimer (stalk + 3 symmetric protomer lobes)
    els.append(rect(cx - 5.5, 64.0, 11.0, 35.0, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Three globular S1/gp120/HA1 trimer lobes
    els.append(ellipse(cx - 14.0, 56.0, 12.5, 15.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour", transform=f"rotate(-18 {fmt(cx - 14)} 56)"))
    els.append(ellipse(cx + 14.0, 56.0, 12.5, 15.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour", transform=f"rotate(18 {fmt(cx + 14)} 56)"))
    els.append(ellipse(cx, 50.0, 11.5, 14.5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Epitope footprint patch + docked Fab arm(s) based on neutralizing class
    ang_var = -14.0 + v * 1.15
    if site == "rbd_apex":
        # Class 1/2 apex/RBD Fab engaging crown from top
        fp_rx = 6.2 + (v % 5) * 0.45
        els.append(ellipse(cx + (v % 3 - 1) * 1.2, 37.5, fp_rx, 3.2, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
        # Docked Fab VH/VL + CH1/CL pill domains
        els.append(rect(cx - 6.0, 18.0, 5.2, 18.0, rx=2.4, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour", transform=f"rotate({fmt(ang_var)} {fmt(cx)} 36)"))
        els.append(rect(cx + 0.8, 18.0, 5.2, 18.0, rx=2.4, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour", transform=f"rotate({fmt(ang_var)} {fmt(cx)} 36)"))
    elif site == "lateral_class3":
        # Class 3 / CD4bs lateral flanking bnAb Fabs on both sides
        for side in (-1.0, 1.0):
            fx = cx + side * (33.0 + (v % 4) * 0.7)
            rot_f = side * (66.0 + ang_var * 0.85)
            els.append(rect(fx - 3.0, 42.0, 5.0, 19.0, rx=2.2, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour", transform=f"rotate({fmt(rot_f)} {fmt(fx)} 52)"))
            els.append(rect(fx + 2.5, 42.0, 5.0, 19.0, rx=2.2, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour", transform=f"rotate({fmt(rot_f)} {fmt(fx)} 52)"))
            els.append(circle(cx + side * 22.0, 53.0 + (v % 5) * 0.9, 3.2, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
    else:
        # Stem / stalk / MPER broadly neutralizing bnAb clamping conserved fusion stalk
        stem_y = 71.0 + (v % 6) * 1.3
        for side in (-1.0, 1.0):
            fx = cx + side * 24.0
            rot_f = side * (80.0 + ang_var * 0.7)
            els.append(rect(fx - 2.6, stem_y - 6.0, 4.8, 18.0, rx=2.1, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour", transform=f"rotate({fmt(rot_f)} {fmt(fx)} {fmt(stem_y + 4.0)})"))
            els.append(rect(fx + 2.4, stem_y - 6.0, 4.8, 18.0, rx=2.1, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour", transform=f"rotate({fmt(rot_f)} {fmt(fx)} {fmt(stem_y + 4.0)})"))
        els.append(rect(cx - 7.0, stem_y, 14.0, 7.0, rx=2.5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="detail"))

    # N-linked glycan shield trees around trimer surface
    gly_dy = (v % 5) * 0.9 - 1.8
    glys = [(cx - 24.0, 42.0 + gly_dy, 2.1), (cx + 24.0, 42.0 - gly_dy, 2.1), (cx - 18.0, 68.0, 1.9), (cx + 18.0, 68.0, 1.9)]
    els.append(batch_dots(glys, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.9))
    return els


# --- Archetype 22: Antibody Isotypes (IgG, sIgA Dimer, IgM Pentamer, VHH) ----
def render_antibody_isotype_multimers(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    iso = cfg.get("iso", "igm_pentamer")
    cx, cy = 64.0, 64.0
    els: List[str] = []

    if iso == "igm_pentamer":
        # Pentameric (or hexameric) IgM wheel with central J-chain & radial Y-monomers
        n_arms = 6 if cfg.get("hexamer", False) else 5
        rot = -90.0 + (v % 6) * 7.0
        els.append(circle(cx, cy, 11.5, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(circle(cx, cy, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
        # Disulfide Cmu3-Cmu3 bridge ring
        els.append(circle(cx, cy, 20.5, fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        for i in range(n_arms):
            deg = rot + 360.0 * i / n_arms
            ax, ay = rot_pt(cx, cy, 27.5, 0.0, deg)
            els.append(path(mini_antibody_d(ax, ay, 1.45, deg + 90.0), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
            # Disulfide link to J-chain ring
            bx, by = rot_pt(cx, cy, 12.0, 0.0, deg)
            tx, ty = rot_pt(cx, cy, 18.5, 0.0, deg)
            els.append(line(bx, by, tx, ty, stroke=s["stroke"], sw=1.1, role="detail"))
    elif iso == "siga_dimer":
        # Dimeric secretory IgA linked tail-to-tail by J-chain + wrapped secretory component (SC)
        rot = -10.0 + (v % 9) * 2.5
        els.append(path(mini_antibody_d(40.0, cy, 2.0, -90.0 + rot), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path(mini_antibody_d(88.0, cy, 2.0, 90.0 + rot), fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        # Central J-chain clasp + inter-chain disulfide links
        els.append(ellipse(cx, cy, 8.5, 5.0, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(line(51.0, cy - 3.0, 56.0, cy - 3.0, stroke=s["stroke"], sw=1.05, role="detail"))
        els.append(line(72.0, cy + 3.0, 77.0, cy + 3.0, stroke=s["stroke"], sw=1.05, role="detail"))
        # Secretory component (5 Ig-like domains wrapped across Fc-Fc bridge)
        sc_pts = [(48.0 + k * 8.0, cy - 9.0 + (k % 2) * 18.0, 3.3) for k in range(5)]
        els.append(path(wavy_path(46.0, cy - 8.0, 82.0, cy + 8.0, 7.5, 1.5, phase=v * 0.4), fill="none", stroke=s["stroke"], sw=1.25, role="detail"))
        els.append(batch_dots(sc_pts, fill=s["tint"], stroke=s["stroke"], sw=0.95))
        # Antigen dots captured at outer Fab tips
        ag = [(24.0, cy - 12.0, 2.6), (24.0, cy + 12.0, 2.6), (104.0, cy - 12.0, 2.6), (104.0, cy + 12.0, 2.6)]
        els.append(batch_dots(ag, fill=p["base"], stroke=p["stroke"], sw=0.9))
    elif iso == "vhh_nanobody":
        # Camelid single-domain VHH nanobody (compact Ig-fold beta-sandwich + extended CDR3 loop)
        # Bivalent or monovalent VHH with flexible GS linker
        n_dom = 2 if (v % 2 == 0) else 1
        centers = [46.0, 82.0] if n_dom == 2 else [64.0]
        for idx_d, dx in enumerate(centers):
            els.append(rect(dx - 11.0, 44.0, 22.0, 36.0, rx=9.0, fill=p["tint"] if idx_d == 0 else s["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
            # Internal antiparallel beta-strands + conserved Cys23-Cys104 intradomain disulfide bridge
            els.append(line(dx - 4.0, 50.0, dx - 4.0, 74.0, stroke=p["shade"], sw=1.15, role="detail"))
            els.append(line(dx + 4.0, 50.0, dx + 4.0, 74.0, stroke=p["shade"], sw=1.15, role="detail"))
            els.append(line(dx - 4.0, 62.0, dx + 4.0, 62.0, stroke=s["stroke"], sw=1.0, role="detail"))
            # Protruding convex CDR3 finger loop reaching cryptic cleft
            cdr_top = 24.0 + (v % 5) * 1.4
            els.append(path(f"M {fmt(dx - 5.0)} 44 C {fmt(dx - 4.0)} {fmt(cdr_top)} {fmt(dx + 4.0)} {fmt(cdr_top)} {fmt(dx + 5.0)} 44", fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
            els.append(circle(dx, cdr_top + 4.0, 2.4, fill=WHITE_LUMEN, stroke=s["stroke"], sw=0.95, role="detail"))
        if n_dom == 2:
            els.append(path(wavy_path(57.0, 66.0, 71.0, 66.0, 3.0, 2.0, phase=v), fill="none", stroke=s["stroke"], sw=1.25, role="detail"))
        else:
            els.append(ellipse(64.0, 96.0, 18.0, 7.0, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
            els.append(circle(64.0, 96.0, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Detailed IgG1–4 / IgE / IgD domain-pill Y-structure with hinge disulfides & Fc N297 glycans
        hinge_n = cfg.get("hinge_ss", 2 + (v % 3))
        arm_ang = 32.0 + (v % 9) * 2.4 + (v // 9) * 1.1
        # Fc heavy chain paired CH2 + CH3 domain pills
        for side in (-1.0, 1.0):
            els.append(ellipse(cx + side * 5.8, 76.0, 4.4, 8.2, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(ellipse(cx + side * 5.8, 94.0, 4.4, 8.2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Hinge disulfide bridges
        ss_cmds = [f"M {fmt(cx - 5.0)} {fmt(61.5 + k * 2.5)} L {fmt(cx + 5.0)} {fmt(61.5 + k * 2.5)}" for k in range(hinge_n)]
        els.append(path(" ".join(ss_cmds), fill="none", stroke=s["stroke"], sw=1.15, role="detail"))
        # Left & Right Fab arms (CH1/VH heavy + CL/VL light pills)
        for side in (-1.0, 1.0):
            deg = side * arm_ang
            p1 = rot_pt(cx, 62.0, side * 5.0, -14.0, deg)
            p2 = rot_pt(cx, 62.0, side * 5.0, -31.0, deg)
            l1 = rot_pt(cx, 62.0, side * 14.5, -14.0, deg)
            l2 = rot_pt(cx, 62.0, side * 14.5, -31.0, deg)
            els.append(ellipse(p1[0], p1[1], 4.2, 7.8, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour", transform=f"rotate({fmt(deg)} {fmt(p1[0])} {fmt(p1[1])})"))
            els.append(ellipse(p2[0], p2[1], 4.2, 7.8, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour", transform=f"rotate({fmt(deg)} {fmt(p2[0])} {fmt(p2[1])})"))
            els.append(ellipse(l1[0], l1[1], 3.8, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour", transform=f"rotate({fmt(deg)} {fmt(l1[0])} {fmt(l1[1])})"))
            els.append(ellipse(l2[0], l2[1], 3.8, 7.5, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour", transform=f"rotate({fmt(deg)} {fmt(l2[0])} {fmt(l2[1])})"))
        # Fc N297 core glycan dots inside CH2 cleft
        els.append(circle(cx, 76.0, 2.3, fill=s["base"], stroke=s["stroke"], sw=0.9, role="detail"))
    return els


# --- Archetype 23: Germinal Center Dark Zone (SHM) & Light Zone (FDC/Tfh) ---
def render_germinal_center_dz_lz(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    focus = cfg.get("focus", "full_gc")
    cx, cy = 64.0, 64.0
    els: List[str] = []

    if focus == "fdc_tfh_selection":
        # Zoomed Light Zone: Stellate Follicular Dendritic Cell (FDC) presenting intact antigen iccosomes
        # to centrocyte B cell + Tfh CD40L/IL-21 positive selection synapse
        # Stellate FDC at top-left
        fdc_pts = []
        for i in range(12):
            th = math.radians(i * 30.0 + v * 7.0)
            rr = 17.5 if i % 2 == 0 else 8.5
            fdc_pts.append((clamp(38.0 + rr * math.cos(th)), clamp(40.0 + rr * math.sin(th))))
        els.append(polygon(fdc_pts, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(38.0, 40.0, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Antigen immune-complex dots studded on FDC dendrites
        els.append(batch_dots([(52.0, 46.0, 2.2), (48.0, 54.0, 2.2), (55.0, 38.0, 2.2)], fill=s["base"], stroke=s["stroke"], sw=0.85))
        # Centrocyte B cell in center capturing antigen via BCR & presenting pMHC-II to Tfh
        bx, by = 64.0, 66.0
        els.append(circle(bx, by, 14.5 + (v % 3) * 0.8, fill=s["tint"], stroke=s["stroke"], sw=1.5, role="contour"))
        els.append(circle(bx, by, 7.5, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
        # Tfh helper cell at bottom-right delivering CD40L & IL-21 survival signal
        els.append(circle(92.0, 88.0, 14.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(92.0, 88.0, 6.8, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Cognate MHC-II/TCR + CD40/CD40L synapse bridge
        els.append(line(75.0, 75.0, 82.0, 80.0, stroke=s["stroke"], sw=1.5, role="contour"))
        els.append(line(73.0, 78.0, 80.0, 83.0, stroke=p["stroke"], sw=1.3, role="contour"))
        # Cyclic re-entry arrow back to DZ vs plasma cell exit arrow
        els.extend(arrow_seg(64.0, 50.0, 86.0, 30.0, s["stroke"], sw=1.25))
        els.append(circle(92.0, 26.0, 5.5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
    else:
        # Polarized Germinal Center Oval (Mantle Zone ring + Dark Zone left/bottom + Light Zone right/top)
        rot = -15.0 + (v % 5) * 7.5
        els.append(ellipse(cx, cy, 43.0, 35.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour", transform=f"rotate({fmt(rot)} {fmt(cx)} {fmt(cy)})"))
        # Dark Zone (dense proliferating CXCR4+ centroblasts undergoing AID SHM)
        els.append(path("M 64 30 A 38 30 0 0 0 64 98 Z", fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Light Zone (sparse centrocytes + FDC web + Tfh cells)
        els.append(path("M 64 30 A 38 30 0 0 1 64 98 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        # DZ proliferating centroblast cluster
        dz_cells = [(40.0, 52.0, 4.6), (48.0, 64.0, 4.8), (42.0, 77.0, 4.5), (54.0, 48.0, 4.2), (55.0, 78.0, 4.2)]
        els.append(batch_dots(dz_cells, fill=p["tint"], stroke=p["stroke"], sw=1.0))
        # LZ FDC star & Tfh + selected B cell
        els.append(polygon(regular_polygon_pts(83.0, 54.0, 7.5, 5, v * 12.0), fill=s["tint"], stroke=s["stroke"], sw=1.15, role="contour"))
        els.append(circle(79.0, 74.0, 5.2, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        els.append(circle(92.0, 68.0, 4.6, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
        # Cyclic DZ <-> LZ migration arrows (CXCR4 / CXCR5 chemotaxis)
        els.extend(arrow_seg(54.0, 40.0, 74.0, 40.0, s["stroke"], sw=1.3))
        els.extend(arrow_seg(74.0, 88.0, 54.0, 88.0, p["stroke"], sw=1.3))
        # Memory B / Plasma cell exit arrow out of Light Zone
        els.extend(arrow_seg(96.0, 42.0, 108.0, 28.0, s["stroke"], sw=1.25))
    return els


# --- Archetype 24: V(D)J Recombination RSS 12/23 Loop Excision ---------------
def render_vdj_recombination_rss(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    stage = cfg.get("stage", "synapsis_loop")
    els: List[str] = []

    if stage == "signal_joint_excision":
        # Excised circular RSS signal joint floating above recombined V-D-J coding joint on dsDNA
        els.append(circle(64.0, 38.0, 16.5 + (v % 3) * 1.0, fill="none", stroke=s["stroke"], sw=1.5, role="contour"))
        els.append(circle(64.0, 38.0, 13.0, fill="none", stroke=s["shade"], sw=1.0, role="detail", dash="3 2"))
        # Back-to-back 12-RSS (white triangle) & 23-RSS (filled triangle) on excised circle
        els.append(polygon([(64.0, 54.5), (55.0, 49.5), (55.0, 59.5)], fill=WHITE_LUMEN, stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(polygon([(64.0, 54.5), (73.0, 49.5), (73.0, 59.5)], fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        # Recombined coding-joint DNA duplex below with V, D, J exons + TdT N-additions
        els.extend(bdna_helix(18.0, 88.0, 110.0, 88.0, 5.2, 2.8 + (v % 3) * 0.3, p, phase0_deg=v * 20.0))
        els.append(rect(24.0, 81.0, 22.0, 14.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(53.0, 81.0, 18.0, 14.0, rx=2.5, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
        els.append(rect(78.0, 81.0, 22.0, 14.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # TdT junctional N-nucleotide dots between V-D and D-J
        els.append(batch_dots([(49.5, 88.0, 2.4), (74.5, 88.0, 2.4)], fill=s["tint"], stroke=s["stroke"], sw=0.95))
    else:
        # RAG1/RAG2 synaptic paired complex bringing 12-RSS & 23-RSS together into excised intervening DNA loop
        loop_h = 20.0 + (v % 9) * 1.6 + (v // 9) * 0.7
        loop_skew = ((v % 7) - 3) * 2.2
        # Intervening excised DNA loop arching above RAG complex
        els.append(
            path(
                f"M 56 64 C {fmt(36 + loop_skew)} {fmt(loop_h)} {fmt(92 + loop_skew)} {fmt(loop_h)} 72 64",
                fill="none",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        els.append(
            path(
                f"M 58 64 C {fmt(42 + loop_skew)} {fmt(loop_h + 6)} {fmt(86 + loop_skew)} {fmt(loop_h + 6)} 70 64",
                fill="none",
                stroke=p["shade"],
                sw=1.0,
                role="detail",
                dash="3 2",
            )
        )
        # Flanking germline chromosome arms with V (left) and J/D (right) coding segments
        els.append(line(18.0, 74.0, 52.0, 74.0, stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(line(76.0, 74.0, 110.0, 74.0, stroke=p["stroke"], sw=1.55, role="contour"))
        vw = 20.0 + (v % 5) * 1.0
        els.append(rect(22.0, 67.5, vw, 13.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(106.0 - vw, 67.5, vw, 13.0, rx=2.5, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
        # 12-bp RSS (open triangle) & 23-bp RSS (filled triangle) pinched inside RAG1/RAG2 tetramer
        els.append(ellipse(64.0, 72.0, 16.5, 13.5, fill=s["tint"], stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(48.0, 68.5), (58.0, 74.0), (48.0, 79.5)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(polygon([(80.0, 68.5), (70.0, 74.0), (80.0, 79.5)], fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        # RAG1/RAG2 catalytic heterotetramer beads + DNA-PKcs / Artemis hairpin cleavage indicators
        els.append(batch_dots([(59.0, 64.0, 3.0), (69.0, 64.0, 3.0), (59.0, 81.0, 3.0), (69.0, 81.0, 3.0)], fill=p["tint"], stroke=p["stroke"], sw=0.9))
        # Downward recombination outcome arrow
        els.extend(arrow_seg(64.0, 88.0, 64.0, 105.0, s["stroke"], sw=1.25))
    return els


# --- Archetype 25: Immunoglobulin Class-Switch Recombination (CSR) & AID -----
def render_class_switch_recombination(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    mode = cfg.get("mode", "csr_loop")
    els: List[str] = []

    if mode == "aid_rloop":
        # AID cytosine deaminase acting on single-stranded R-loop transcription bubble at S-region
        els.extend(bdna_helix(18.0, 56.0, 44.0, 56.0, 5.2, 1.3, p, phase0_deg=v * 20.0))
        els.extend(bdna_helix(84.0, 56.0, 110.0, 56.0, 5.2, 1.3, p, phase0_deg=v * 20.0 + 30.0))
        # Open R-loop DNA bubble (top displaced ssDNA + bottom template paired with nascent germline RNA)
        els.append(path("M 44 56 Q 64 28 84 56", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 44 56 Q 64 82 84 56", fill="none", stroke=p["base"], sw=1.45, role="contour"))
        els.append(path("M 48 60 Q 64 74 80 60", fill="none", stroke=s["stroke"], sw=1.3, role="contour", dash="3 2"))
        # AID enzyme dimers docking onto displaced ssDNA loop converting C -> U
        ax = 60.0 + (v % 4) * 3.0
        els.append(circle(ax, 34.0, 7.5, fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(circle(ax + 10.0, 38.0, 6.2, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        # UNG / APE1 nick arrows
        els.extend(arrow_seg(64.0, 96.0, 64.0, 74.0, s["stroke"], sw=1.2))
        els.append(rect(46.0, 96.0, 36.0, 9.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    else:
        # Constant-region locus (VDJ - Smu - Cmu - Cdelta ... Sgamma/Salpha - Cgamma/Calpha) looping out switch circle
        # Top: Germline IgH constant exons before CSR
        els.append(line(18.0, 34.0, 110.0, 34.0, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(20.0, 28.0, 14.0, 12.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Switch region Smu oval + Cmu exon + target Sx oval + Cx exon
        els.append(circle(41.0, 34.0, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
        els.append(rect(48.0, 28.5, 14.0, 11.0, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(75.0, 34.0, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
        els.append(rect(82.0, 28.5, 18.0, 11.0, rx=2.0, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        # Synapsis & looping-out switch circle in middle
        els.extend(arrow_seg(58.0, 43.0, 58.0, 53.0, s["stroke"], sw=1.2))
        # Excised circular Smu-Cmu-Sx switch circle on right
        cx_c = 80.0 + (v % 7) * 1.45
        r_sc = 10.2 + (v % 5) * 0.65
        els.append(circle(cx_c, 64.0, r_sc, fill="none", stroke=p["shade"], sw=1.35, role="contour", dash="3.5 2"))
        els.append(rect(cx_c - 6.0, 64.0 - r_sc - 2.5, 12.0, 6.0, rx=1.8, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Recombined switched IgH locus at bottom (VDJ juxtaposed directly to Cgamma / Calpha / Cepsilon)
        els.append(line(18.0, 92.0, 108.0, 92.0, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(24.0, 85.0, 18.0, 14.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Hybrid Smu/Sx switch junction
        els.append(circle(49.0, 92.0, 5.0, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(rect(57.0, 85.0, 20.0 + (v % 7) * 2.2, 14.0, rx=2.5, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
        # Cytokine signal badge (IL-4 / IFN-g / TGF-b) on left
        els.append(circle(34.0, 64.0, 7.6 + (v % 4) * 0.45, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(43.0, 64.0, 66.0, 64.0, s["stroke"], sw=1.15))
    return els


# --- Archetype 26: Complement Classical / Lectin / Alternative Cascades ------
def render_complement_cascade_pathways(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    pathway = cfg.get("pathway", "classical")
    cx = 64.0
    els: List[str] = []

    if pathway == "classical":
        # C1q 6-bouquet collagen-like stalks with 6 globular heads docked onto IgG hexamer on pathogen surface
        # Curved pathogen membrane at bottom
        els.append(path("M 18 96 Q 64 84 110 96", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # C1q central stalk bouquet hub at top
        hub_y = 22.0 + (v % 7) * 1.15
        spread = 31.0 + (v % 5) * 1.35
        els.append(rect(cx - 5.0, hub_y - 4.0, 10.0, 14.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # C1r2s2 serine protease collar wrapped across collagenous stalks + catalytic lobes
        els.append(ellipse(cx, hub_y + 18.0, 15.5 + (v % 4) * 0.9, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
        els.append(circle(cx - 13.0, hub_y + 18.0, 2.8, fill=s["tint"], stroke=s["stroke"], sw=0.95, role="detail"))
        els.append(circle(cx + 13.0, hub_y + 18.0, 2.8, fill=s["tint"], stroke=s["stroke"], sw=0.95, role="detail"))
        # 6 diverging C1q stalks ending in globular heads docked onto Fc rings
        stalk_cmds = []
        head_pts = []
        for k in range(6):
            u = (k - 2.5) / 2.5
            hx = cx + u * spread
            hy = 74.0 + abs(u) * 6.0
            stalk_cmds.append(f"M {fmt(cx + u * 4.0)} {fmt(hub_y + 10.0)} Q {fmt(cx + u * (spread * 0.55))} 54 {fmt(hx)} {fmt(hy)}")
            head_pts.append((hx, hy, 3.5))
        els.append(path(" ".join(stalk_cmds), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(batch_dots(head_pts, fill=p["tint"], stroke=p["stroke"], sw=1.0))
        # IgG Fc anchor wedges under heads
        fc_pts = [(cx + ((k - 2.5) / 2.5) * spread, 83.0 + abs((k - 2.5) / 2.5) * 5.0, 2.2) for k in range(6)]
        els.append(batch_dots(fc_pts, fill=s["tint"], stroke=s["stroke"], sw=0.9))
    elif pathway == "lectin":
        # MBL / Ficolin oligomeric lectin with carbohydrate recognition domains (CRDs) + MASP-1/2 on microbial glycans
        els.append(path("M 18 96 Q 64 88 110 96", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Microbial mannose/GlcNAc glycan hexamers studded on surface
        man_pts = [(28.0 + k * 14.4, 88.0 + (k % 2) * 2.0, 2.5) for k in range(6)]
        els.append(batch_dots(man_pts, fill=s["base"], stroke=s["stroke"], sw=0.9))
        # 4-arm MBL oligomer + MASP-2 protease scissor dimer
        hub_y = 25.0 + (v % 7) * 1.0
        els.append(circle(cx, hub_y, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        span_s = 0.88 + (v % 5) * 0.05
        for k, ux in enumerate((-28.0 * span_s, -10.0 * span_s, 10.0 * span_s, 28.0 * span_s)):
            els.append(path(f"M {fmt(cx)} {fmt(hub_y + 6.0)} Q {fmt(cx + ux * 0.6)} 56 {fmt(cx + ux)} 76", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(polygon(regular_polygon_pts(cx + ux, 79.0, 5.2, 3, 90.0), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        # MASP-2 catalytic dimer cleaving C4/C2
        els.append(ellipse(cx, 54.0, 14.0 + (v % 7) * 0.85, 5.5, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(cx + 16.0, 54.0, 102.0, 54.0, s["stroke"], sw=1.2))
    else:
        # Alternative Pathway C3bBb + Properdin amplification loop & C3a/C5a anaphylatoxin release
        # Central circular amplification feedback loop
        els.append(circle(cx, 60.0, 20.5 + (v % 7) * 0.75, fill="none", stroke=p["stroke"], sw=1.45, role="contour", dash="4 2"))
        # Top node: C3 cleaved to C3b + C3a
        els.append(circle(cx, 32.0, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Right node: C3bBb convertase stabilized by Properdin (Factor P)
        els.append(ellipse(92.0, 62.0, 12.5, 9.5, fill=s["base"], stroke=s["stroke"], sw=1.35, role="contour"))
        # Left node: Factor B + Factor D cleavage
        els.append(circle(36.0, 62.0, 10.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Bottom node: C5 convertase (C3bBbC3b) -> C5b + C5a
        els.append(rect(48.0, 84.0, 32.0, 14.0, rx=6.0, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        # Directed amplification cycle arrows
        els.extend(arrow_seg(74.0, 36.0, 87.0, 51.0, s["stroke"], sw=1.2))
        els.extend(arrow_seg(86.0, 72.0, 76.0, 84.0, s["stroke"], sw=1.2))
        els.extend(arrow_seg(52.0, 84.0, 41.0, 72.0, p["stroke"], sw=1.2))
        els.extend(arrow_seg(42.0, 52.0, 54.0, 38.0, p["stroke"], sw=1.2))
        # Released C3a/C5a small anaphylatoxin puffs
        els.append(circle(98.0, 25.0 + (v % 9) * 1.4, 4.2, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
        els.extend(arrow_seg(75.0, 29.0, 92.0, 25.0 + (v % 9) * 1.4, s["stroke"], sw=1.05, dash="2.5 2"))
    return els


# --- Archetype 27: Complement C5b-9 Membrane Attack Complex (MAC) Pore -------
def render_complement_mac_pore(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    view = cfg.get("view", "side_pore")
    cx, cy = 64.0, 64.0
    els: List[str] = []

    if view == "top_ring":
        # Top-down cryo-EM ring view of asymmetric split-washer C5b-8 + 14-18 poly-C9 pore
        r_ring = 28.0 + (v % 7) * 0.75
        n_c9 = 14 + (v % 5)
        # Central aqueous lytic lumen
        els.append(circle(cx, cy, r_ring - 7.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.2, role="detail", dash="3 2"))
        # C5b-C6-C7-C8 asymmetric stalk anchor wedge at top
        els.append(ellipse(cx, cy - r_ring + 2.0, 11.5, 6.5, fill=s["base"], stroke=s["stroke"], sw=1.35, role="contour"))
        # Polymerized C9 protomer ring beads around perimeter
        c9_pts = []
        for k in range(n_c9):
            ang = math.radians(-60.0 + (300.0 * k / max(1, n_c9 - 1)) + v * 3.5)
            c9_pts.append((cx + r_ring * math.cos(ang), cy + r_ring * math.sin(ang), 4.2))
        els.append(batch_dots(c9_pts, fill=p["base"], stroke=p["stroke"], sw=1.15))
        # Inner beta-barrel MACPF hairpins
        els.append(circle(cx, cy, r_ring - 4.0, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        # Osmotic ion / water flux radial vectors inside pore
        for deg in (0.0, 90.0, 180.0, 270.0):
            rad = math.radians(deg + v * 12.0)
            els.extend(arrow_seg(cx + 5.0 * math.cos(rad), cy + 5.0 * math.sin(rad), cx + 15.0 * math.cos(rad), cy + 15.0 * math.sin(rad), s["stroke"], sw=1.05, head=2.8))
    else:
        # Cross-section side view of C5b-9 MAC beta-barrel spanning host/pathogen lipid_bilayer
        els.extend(lipid_bilayer(18.0, 44.0, 74.0, 6.2, p, curve=0.0, head_r=1.9, max_heads_per_leaflet=6))
        els.extend(lipid_bilayer(84.0, 110.0, 74.0, 6.2, p, curve=0.0, head_r=1.9, max_heads_per_leaflet=6))
        # Transmembrane poly-C9 barrel staves flanking central 10-nm lytic pore
        pore_w = 13.5 + (v % 9) * 0.72 + (v // 9) * 0.35
        stave_top = 40.0 + (v % 5) * 0.9
        for side in (-1.0, 1.0):
            bx = cx + side * pore_w
            els.append(rect(bx - 5.5, stave_top, 11.0, 90.0 - stave_top, rx=3.5, fill=s["base"], stroke=s["stroke"], sw=1.4, role="contour"))
            els.append(ellipse(bx, stave_top - 5.0, 7.5, 5.5, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        # C5b-C6-C7-C8 asymmetric crane/stalk crown on left rim
        els.append(ellipse(cx - pore_w - 6.0, stave_top - 13.0, 11.0, 6.8, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Connecting upper rim ring
        els.append(ellipse(cx, stave_top + 2.0, pore_w + 5.0, 5.2, fill="none", stroke=s["stroke"], sw=1.3, role="contour"))
        # Osmotic lysis influx arrows rushing through pore lumen
        if cfg.get("cd59_blocked", False):
            # Host CD59 GPI-anchored inhibitor capping C8/C9 to block polymerization
            els.append(circle(cx + 2.0, 62.0, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.extend(arrow_seg(cx, 24.0, cx, 52.0, s["stroke"], sw=1.25, inhib=True))
        else:
            els.extend(arrow_seg(cx - 4.0, 24.0, cx - 4.0, 102.0, p["stroke"], sw=1.25))
            els.extend(arrow_seg(cx + 4.0, 24.0, cx + 4.0, 102.0, s["stroke"], sw=1.25, dash="3 2"))
    return els


# --- Archetype 28: MHC-Peptide-TCR Structural Viral Epitope Recognition ------
def render_mhc_peptide_tcr_viral_epitope(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    mhc_cls = cfg.get("mhc", "class1")
    cx = 64.0
    els: List[str] = []

    # Top T-cell membrane & Bottom APC/infected target cell membrane
    els.extend(lipid_bilayer(18.0, 110.0, 22.0, 4.5, s, curve=0.0, head_r=1.7, pitch_factor=0.95, gap_ranges=[(52.0, 76.0)], max_heads_per_leaflet=16))
    els.extend(lipid_bilayer(18.0, 110.0, 106.0, 4.5, p, curve=0.0, head_r=1.7, pitch_factor=0.95, gap_ranges=[(52.0, 76.0)], max_heads_per_leaflet=16))

    # Top: TCR alpha/beta heterodimer (C-alpha/C-beta + V-alpha/V-beta)
    tilt = -7.5 + v * 0.62
    v_dy = (v % 5) * 0.7
    els.append(rect(cx - 10.5 + tilt, 24.0, 9.0, 16.0, rx=3.5, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    els.append(rect(cx + 1.5 + tilt, 24.0, 9.0, 16.0, rx=3.5, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
    els.append(ellipse(cx - 6.0 + tilt, 47.0 + v_dy, 5.2, 8.2, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    els.append(ellipse(cx + 6.0 + tilt, 47.0 + v_dy, 5.2, 8.2, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))

    # Viral peptide bound in MHC groove (8–10 aa closed for MHC-I; protruding 13–20 aa for MHC-II)
    pep_half = (10.5 + (v % 4) * 0.6) if mhc_cls == "class1" else (17.5 + (v % 4) * 0.7)
    els.append(rect(cx - pep_half, 59.0, 2.0 * pep_half, 6.2, rx=3.0, fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
    # Anchor residue knobs + TCR-facing bulge
    b_shift = ((v % 7) - 3) * 0.8
    els.append(batch_dots([(cx - 6.0, 62.0, 1.8), (cx + b_shift, 60.5, 2.0), (cx + 6.0, 62.0, 1.8)], fill=WHITE_LUMEN, stroke=s["stroke"], sw=0.85))

    # Bottom: MHC Class I (alpha1-2 groove + alpha3 + beta2m) OR Class II (alpha1-2 + beta1-2 twin stalks)
    els.append(path("M 48 64 Q 48 76 64 76 Q 80 76 80 64 L 74 64 Q 74 70 64 70 Q 54 70 54 64 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    if mhc_cls == "class1":
        # Heavy chain alpha3 transmembrane stalk + non-covalent beta2-microglobulin orb
        els.append(rect(cx + 2.0, 76.0, 9.5, 28.0, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(cx - 8.0, 84.0, 6.8, 8.2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # CD8 coreceptor engaging alpha3 domain on right
        els.append(path("M 90 24 L 90 78 Q 90 86 76 86", fill="none", stroke=s["stroke"], sw=1.4, role="contour"))
        els.append(circle(86.0, 86.0, 4.0, fill=s["tint"], stroke=s["stroke"], sw=1.05, role="detail"))
    else:
        # Symmetrical MHC-II alpha2 and beta2 transmembrane stalks + CD4 coreceptor on left
        els.append(rect(cx - 11.0, 76.0, 9.0, 28.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(cx + 2.0, 76.0, 9.0, 28.0, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 36 24 L 36 78 Q 36 88 51 88", fill="none", stroke=s["stroke"], sw=1.4, role="contour"))
        els.append(circle(41.0, 88.0, 4.0, fill=s["tint"], stroke=s["stroke"], sw=1.05, role="detail"))
    return els


# =============================================================================
# SECTION D: INNATE ANTIVIRAL SENSORS, INTERFERONS & EVASION (Archetypes 29–33)
# =============================================================================

# --- Archetype 29: Endosomal Viral TLRs (TLR3, TLR7, TLR8, TLR9) -------------
def render_endosomal_tlr_viral_sensors(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    tlr = cfg.get("tlr", "tlr3_dsrna")
    cx = 64.0
    els: List[str] = []

    # Curved endosomal lipid bilayer across center-bottom (lumen above, cytosol below)
    els.extend(
        lipid_bilayer(
            18.0,
            110.0,
            72.0,
            5.5,
            p,
            curve=-5.0,
            head_r=1.85,
            gap_ranges=[(52.0, 76.0)],
            max_heads_per_leaflet=12,
        )
    )

    # M-shaped horseshoe LRR ectodomain homodimer in endosomal lumen
    spread = 20.0 + (v % 4) * 1.5
    els.append(
        path(
            f"M 56 68 C {fmt(64 - spread - 12)} 60 {fmt(64 - spread - 10)} 24 {fmt(64 - spread * 0.45)} 26 "
            f"C 62 28 62 42 56 50 Z",
            fill=p["tint"],
            stroke=p["stroke"],
            sw=1.45,
            role="contour",
        )
    )
    els.append(
        path(
            f"M 72 68 C {fmt(64 + spread + 12)} 60 {fmt(64 + spread + 10)} 24 {fmt(64 + spread * 0.45)} 26 "
            f"C 66 28 66 42 72 50 Z",
            fill=p["base"],
            stroke=p["stroke"],
            sw=1.45,
            role="contour",
        )
    )
    # Transmembrane helices + cytosolic TIR signaling domains
    els.append(rect(55.5, 65.0, 5.0, 17.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(rect(67.5, 65.0, 5.0, 17.0, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(circle(58.0, 88.0, 6.2, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    els.append(circle(70.0, 88.0, 6.2, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))

    # Viral nucleic acid ligand cradled in LRR dimer interface
    if tlr == "tlr3_dsrna":
        els.extend(bdna_helix(30.0, 42.0, 98.0, 42.0, 4.6, 2.4 + (v % 3) * 0.3, s, phase0_deg=v * 20.0))
    elif tlr == "tlr9_cpg":
        els.append(path(wavy_path(28.0, 38.0, 100.0, 38.0, 4.0, 3.0, phase=v), fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(batch_dots([(52.0, 38.0, 2.6), (76.0, 38.0, 2.6)], fill=s["base"], stroke=s["stroke"], sw=0.9))
    else:
        # TLR7/8 uridine-rich ssRNA + guanosine/uridine pocket ligands
        els.append(path(wavy_path(32.0, 32.0, 96.0, 46.0, 3.5, 2.5 + (v % 3) * 0.4, phase=v), fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(circle(64.0, 39.0, 4.0, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))

    # Cytosolic TRIF / MyD88-IRAK4-IRF7 downstream adaptor complex
    els.append(rect(52.0, 98.0, 24.0, 8.5, rx=3.5, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
    els.extend(arrow_seg(64.0, 92.0, 64.0, 97.5, s["stroke"], sw=1.1))
    return els


# --- Archetype 30: Cytosolic RIG-I / MDA5 & Mitochondrial MAVS Filaments -----
def render_rigi_mda5_mavs_filament(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    sensor = cfg.get("sensor", "rigi")
    els: List[str] = []

    if sensor == "mda5_filament":
        # Long viral dsRNA cooperatively coated by head-to-tail MDA5 helicase filament
        els.append(path(wavy_path(20.0, 34.0, 108.0, 34.0, 2.2, 5.0, phase=v), fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(path(wavy_path(20.0, 39.0, 108.0, 39.0, 2.2, 5.0, phase=v + 2.0), fill="none", stroke=s["shade"], sw=1.25, role="detail"))
        n_m = 5 + (v % 3)
        for k in range(n_m):
            mx = 28.0 + k * (72.0 / max(1, n_m - 1))
            els.append(rect(mx - 6.0, 26.0, 12.0, 20.0, rx=4.5, fill=p["tint"] if k % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    else:
        # RIG-I CTD-helicase clamp gripping 5'-triphosphate dsRNA panhandle -> releasing 2CARD domains
        stem_x = 70.0 + (v % 7) * 2.2
        els.append(path(f"M 26 32 L {fmt(stem_x)} 32 Q {fmt(stem_x + 12)} 32 {fmt(stem_x + 12)} 39 Q {fmt(stem_x + 12)} 46 {fmt(stem_x)} 46 L 26 46", fill="none", stroke=s["stroke"], sw=1.5, role="contour"))
        # 5'-ppp triphosphate bead cluster at left blunt end
        els.append(batch_dots([(23.0, 32.0, 2.4), (28.0, 32.0, 2.4), (33.0, 32.0, 2.4)], fill=s["base"], stroke=s["stroke"], sw=0.9))
        # RIG-I helicase C-ring encircling dsRNA stem
        rx_c = 50.0 + (v % 9) * 1.4
        els.append(ellipse(rx_c, 39.0, 15.5, 12.2, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Exposed 2CARD + K63-polyubiquitin chain signaling downward
        els.append(circle(rx_c - 4.0, 56.0, 4.6, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        els.append(circle(rx_c + 6.0, 56.0, 4.6, fill=s["tint"], stroke=s["stroke"], sw=1.1, role="contour"))

    # Downward CARD-CARD nucleation arrow onto mitochondrial outer membrane MAVS prion-like filament
    els.extend(arrow_seg(64.0, 54.0, 64.0, 70.0, s["stroke"], sw=1.3))

    # Mitochondrion organelle silhouette at bottom with outer-membrane MAVS helical fibril
    els.append(rect(20.0, 74.0, 88.0, 34.0, rx=17.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Cristae folds inside mitochondrion
    els.append(
        path(
            "M 32 91 Q 38 82 44 91 Q 50 100 56 91 Q 62 82 68 91 Q 74 100 80 91 Q 86 82 94 91",
            fill="none",
            stroke=p["shade"],
            sw=1.15,
            role="detail",
        )
    )
    # Polymerized MAVS CARD prion-like fibril sitting on outer mitochondrial membrane
    mavs_pts = [(33.0 + k * 9.5 + (v % 9) * 0.85, 73.0 - (k % 2) * 2.5, 3.7) for k in range(6)]
    els.append(batch_dots(mavs_pts, fill=s["base"], stroke=s["stroke"], sw=1.05))
    return els


# --- Archetype 31: Cytosolic DNA Sensor cGAS-2'3'-cGAMP-STING Axis -----------
def render_cgas_sting_antiviral_axis(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    stage = cfg.get("stage", "full_axis")
    els: List[str] = []

    if stage == "cgas_dimer_dna":
        # 2:2 cGAS catalytic homodimer cross-bridging two parallel viral dsDNA helices (bdna_helix)
        els.extend(bdna_helix(18.0, 36.0, 110.0, 36.0, 5.2, 2.8 + (v % 3) * 0.3, p, phase0_deg=v * 18.0))
        els.extend(bdna_helix(18.0, 84.0, 110.0, 84.0, 5.2, 2.8 + (v % 3) * 0.3, p, phase0_deg=v * 18.0 + 90.0))
        # Twin symmetric cGAS catalytic lobes wedged between the two dsDNA duplexes
        els.append(ellipse(50.0, 60.0, 13.5, 16.5, fill=s["tint"], stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(78.0, 60.0, 13.5, 16.5, fill=s["base"], stroke=s["stroke"], sw=1.45, role="contour"))
        # Synthesized cyclic dinucleotide 2'3'-cGAMP rings released at center
        els.append(polygon(regular_polygon_pts(64.0, 60.0, 6.2, 6, v * 12.0), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(64.0, 102.0, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        els.extend(arrow_seg(64.0, 74.0, 64.0, 96.0, s["stroke"], sw=1.2))
    else:
        # Full cytosolic cGAS -> 2'3'-cGAMP -> ER/Golgi STING oligomer -> TBK1 -> p-IRF3 dimer
        # Top: Viral dsDNA + cGAS dimer
        els.extend(bdna_helix(22.0, 26.0, 74.0, 26.0, 4.4, 2.0, p, phase0_deg=v * 20.0))
        els.append(circle(48.0, 34.0, 8.2, fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        # 2'3'-cGAMP cyclic dinucleotide second messenger traveling to STING
        els.extend(arrow_seg(58.0, 38.0, 76.0, 48.0, s["stroke"], sw=1.25))
        els.append(polygon(regular_polygon_pts(84.0, 32.0, 6.2, 6, v * 10.0), fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        # Middle: ER/Golgi membrane with transmembrane STING butterfly homodimer oligomer
        els.extend(lipid_bilayer(18.0, 110.0, 62.0, 4.8, p, curve=0.0, head_r=1.75, gap_ranges=[(50.0, 78.0)], max_heads_per_leaflet=12))
        els.append(rect(53.0, 54.0, 9.0, 22.0, rx=3.2, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(rect(66.0, 54.0, 9.0, 22.0, rx=3.2, fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        # Ligand-binding pocket lid closed over cGAMP
        els.append(circle(64.0, 78.0, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
        # TBK1 kinase dimer + phosphorylated IRF3 dimer translocating below
        els.extend(arrow_seg(64.0, 83.0, 64.0, 93.0, p["stroke"], sw=1.2))
        els.append(ellipse(54.0, 100.0, 9.0, 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(74.0, 100.0, 9.0, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Phosphorylation badges
        els.append(batch_dots([(44.0, 96.0, 2.3), (84.0, 96.0, 2.3)], fill=s["base"], stroke=s["stroke"], sw=0.85))
    return els


# --- Archetype 32: Intrinsic Viral Restriction (OAS-RNase L, PKR, TRIM5a, MxA, Tetherin) ---
def render_oas_rnasel_pkr_restriction(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    factor = cfg.get("factor", "oas_rnasel")
    cx, cy = 64.0, 64.0
    els: List[str] = []

    if factor == "oas_rnasel":
        # OAS sensing dsRNA -> 2'-5' oligoadenylate (2-5A) -> RNase L homodimer cleaving viral ssRNA
        els.append(path(wavy_path(20.0, 28.0, 70.0, 28.0, 2.8, 3.0, phase=v), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(45.0, 32.0, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # 2'-5' oligoadenylate trimer chain (3 linked beads)
        els.extend(arrow_seg(56.0, 34.0, 74.0, 44.0, s["stroke"], sw=1.2))
        els.append(batch_dots([(78.0, 34.0, 2.8), (85.0, 34.0, 2.8), (92.0, 34.0, 2.8)], fill=s["base"], stroke=s["stroke"], sw=0.9))
        # Back-to-back RNase L ankyrin-kinase-endonuclease homodimer
        els.append(ellipse(54.0, 68.0, 11.5, 16.5, fill=s["tint"], stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(74.0, 68.0, 11.5, 16.5, fill=s["base"], stroke=s["stroke"], sw=1.45, role="contour"))
        # Cleaved viral RNA fragments below RNase L catalytic cleft
        els.append(path(wavy_path(20.0, 96.0, 46.0, 96.0, 2.5, 2.0, phase=v), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(wavy_path(54.0, 99.0, 74.0, 99.0, 2.5, 1.5, phase=v + 1.0), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(wavy_path(82.0, 95.0, 108.0, 95.0, 2.5, 2.0, phase=v + 2.0), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(arrow_seg(64.0, 84.0, 64.0, 94.0, s["stroke"], sw=1.15))
    elif factor == "trim5a_cage":
        # Hexagonal TRIM5alpha / MxA oligomeric lattice caging a viral capsid core
        els.append(polygon(regular_polygon_pts(cx, cy, 17.5, 6, -90.0 + (v % 4) * 5.0), fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon(regular_polygon_pts(cx, cy, 11.2, 6, -60.0 + (v % 4) * 5.0), fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
        # Surrounding hexagonal TRIM5a cage struts & RING/B-box trimer vertices
        r_cage = 34.0 + (v % 5) * 0.9
        ring_pts = regular_polygon_pts(cx, cy, r_cage, 6, -60.0 + (v % 7) * 5.0)
        els.append(polygon(ring_pts, fill="none", stroke=s["stroke"], sw=1.55, role="contour"))
        els.append(circle(cx, cy, r_cage - 6.0, fill="none", stroke=s["shade"], sw=0.9, role="detail", dash="3 2.5"))
        strut_cmds = []
        for x, y in ring_pts:
            strut_cmds.append(f"M {fmt(x)} {fmt(y)} L {fmt(cx + (x - cx) * 0.55)} {fmt(cy + (y - cy) * 0.55)}")
        els.append(path(" ".join(strut_cmds), fill="none", stroke=s["shade"], sw=1.2, role="detail"))
        els.append(batch_dots([(x, y, 3.8) for x, y in ring_pts], fill=s["tint"], stroke=s["stroke"], sw=1.05))
        els.append(circle(cx, cy, 6.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(path(spiral_coil_d(cx, cy, 1.4, 4.5, 1.8, phase=v * 0.6), fill="none", stroke=s["stroke"], sw=1.0, role="detail"))
    else:
        # Tetherin (BST-2) coiled-coil homodimer tethering budding virions to plasma membrane
        els.extend(lipid_bilayer(18.0, 110.0, 92.0, 5.2, p, curve=0.0, head_r=1.8, max_heads_per_leaflet=12))
        # Trapped virion sphere held just above membrane
        vx = 64.0 + (v % 5 - 2) * 2.5
        els.append(circle(vx, 44.0, 19.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(vx, 44.0, 11.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        # Dual disulfide-linked Tetherin molecular bridges anchoring viral envelope to host bilayer
        for side in (-1.0, 1.0):
            tx = vx + side * 8.5
            els.append(path(wavy_path(tx, 61.0, tx, 88.0, 2.2, 2.5, phase=v + side), fill="none", stroke=s["stroke"], sw=1.5, role="contour"))
            els.append(circle(tx, 62.0, 2.6, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
            els.append(circle(tx, 87.0, 2.6, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
        # Disulfide cross-rungs between Tetherin dimer arms
        els.append(line(vx - 8.0, 70.0, vx + 8.0, 70.0, stroke=s["shade"], sw=1.0, role="detail"))
        els.append(line(vx - 8.0, 78.0, vx + 8.0, 78.0, stroke=s["shade"], sw=1.0, role="detail"))
    return els


# --- Archetype 33: Type I/III Interferon JAK-STAT & ISG Antiviral State ------
def render_interferon_isg_antiviral_state(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    evaded = cfg.get("evaded", False)
    cx = 64.0
    els: List[str] = []

    # Plasma membrane with IFNAR1/IFNAR2 (or IFNLR1/IL10R2) heterodimer
    els.extend(lipid_bilayer(18.0, 110.0, 44.0, 4.8, p, curve=0.0, head_r=1.75, gap_ranges=[(50.0, 78.0)], max_heads_per_leaflet=12))
    # Extracellular Type-I/III IFN helical cytokine ligand docked on receptor heterodimer
    els.append(ellipse(cx, 24.0, 10.5, 6.2, fill=s["base"], stroke=s["stroke"], sw=1.35, role="contour"))
    els.append(rect(53.0, 30.0, 7.5, 28.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(67.5, 30.0, 7.5, 28.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))

    # JAK1 / TYK2 kinases docked on cytoplasmic tails
    els.append(circle(50.0, 56.0, 4.6, fill=s["tint"], stroke=s["stroke"], sw=1.1, role="contour"))
    els.append(circle(78.0, 56.0, 4.6, fill=s["tint"], stroke=s["stroke"], sw=1.1, role="contour"))

    # ISGF3 heterotrimer (p-STAT1 + p-STAT2 + IRF9) translocating to ISRE promoter DNA
    sx = cx + (v % 5 - 2) * 2.0
    els.append(ellipse(sx - 10.0, 74.0, 7.5, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(ellipse(sx + 2.0, 74.0, 7.5, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(circle(sx + 13.5, 74.0, 5.2, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))

    if evaded:
        # Viral antagonist protein (NS1 / ORF6 / VP35) blocking nuclear import or STAT phosphorylation
        els.extend(arrow_seg(cx, 60.0, cx, 67.5, s["stroke"], sw=1.25, inhib=True))
        els.append(polygon(regular_polygon_pts(94.0, 74.0, 7.2, 5, v * 15.0), fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
        els.extend(arrow_seg(86.0, 74.0, 79.0, 74.0, s["stroke"], sw=1.2, inhib=True))
    else:
        els.extend(arrow_seg(cx, 58.0, cx, 67.0, p["stroke"], sw=1.2))
        els.extend(arrow_seg(cx, 80.0, cx, 91.0, s["stroke"], sw=1.25))

    # Nuclear ISRE promoter dsDNA (bdna_helix) + nascent ISG antiviral mRNA transcript
    els.extend(bdna_helix(22.0, 99.0, 106.0, 99.0, 4.6, 2.8 + (v % 3) * 0.3, p, phase0_deg=v * 20.0))
    if not evaded:
        els.append(path("M 74 94 L 74 86 L 102 86", fill="none", stroke=s["stroke"], sw=1.3, role="contour"))
        els.extend(arrow_seg(96.0, 86.0, 106.0, 86.0, s["stroke"], sw=1.15))
    return els


# =============================================================================
# SECTION E: VACCINES, PANDEMIC PREPAREDNESS & BIOSAFETY (Archetypes 34–40)
# =============================================================================

# --- Archetype 34: Nanoparticle Mosaic Antigen Display (Ferritin / I53-50 60-mer) ---
def render_nanoparticle_mosaic_vaccine(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    scaffold = cfg.get("scaffold", "i53_50_mosaic")
    cx, cy = 64.0, 64.0
    rot = -90.0 + v * 5.4
    els: List[str] = []

    if scaffold == "ferritin_24mer":
        # Octahedral 24-mer Ferritin cage displaying 8 trimeric spikes at 3-fold symmetry axes
        r_cage = 22.0 + (v % 7) * 0.65
        n_sp = 8
        els.append(polygon(regular_polygon_pts(cx, cy, r_cage, 8, rot), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(cx, cy, r_cage * 0.62, 4, rot + 22.5), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(cx, cy, r_cage * 0.34, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(cx, cy, r_cage * 0.16, fill=s["tint"], stroke=s["stroke"], sw=0.9, role="detail"))
        st_d, hd_d = spike_trimer_cmds(cx, cy, r_cage, 9.0 + (v % 5) * 0.45, 3.6 + (v % 4) * 0.18, n_sp, rot_deg=rot)
        els.append(path(st_d, fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(path(hd_d, fill=s["base"], stroke=s["stroke"], sw=1.05, role="contour"))
        # Symmetric subunit join nodes & 3-fold trimer hub ring
        j_pts = [(x, y, 2.2) for x, y in regular_polygon_pts(cx, cy, r_cage, 8, rot)]
        els.append(batch_dots(j_pts, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9))
        els.append(circle(cx, cy, r_cage * 0.82, fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="3 2.5"))
    else:
        # I53-50 two-component 60-mer icosahedral nanoparticle with isopeptide-conjugated mosaic heterotypic RBDs
        r_cage = 24.0 + (v % 7) * 0.55
        n_ant = 10 + (v % 3) * 2
        stalk_len = 10.5 + (v % 5) * 0.5
        # Alternating heterotypic antigens (mosaic co-display of distinct clades/RBDs)
        stalk_a, stalk_b = [], []
        dots_a, dots_b = [], []
        for i in range(n_ant):
            ang = math.radians(rot + 360.0 * i / n_ant)
            ca, sa = math.cos(ang), math.sin(ang)
            x0, y0 = clamp(cx + r_cage * ca), clamp(cy + r_cage * sa)
            x1, y1 = clamp(cx + (r_cage + stalk_len) * ca), clamp(cy + (r_cage + stalk_len) * sa)
            if i % 2 == 0:
                stalk_a.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
                dots_a.append((clamp(x1 + ca * 3.0), clamp(y1 + sa * 3.0), 3.6))
            else:
                stalk_b.append(f"M {fmt(x0)} {fmt(y0)} L {fmt(x1)} {fmt(y1)}")
                dots_b.append((clamp(x1 + ca * 3.0), clamp(y1 + sa * 3.0), 3.2))
        els.append(path(" ".join(stalk_a), fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(path(" ".join(stalk_b), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(batch_dots(dots_a, fill=s["base"], stroke=s["stroke"], sw=1.0))
        els.append(batch_dots(dots_b, fill=p["base"], stroke=p["stroke"], sw=1.0))

        # Two-component I53-50A trimer + I53-50B pentamer icosahedral cage core
        els.append(polygon(regular_polygon_pts(cx, cy, r_cage, 10, rot), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(cx, cy, r_cage * 0.6, 5, rot), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        # Isopeptide-tag/catcher conjugation collar rings
        ring_pts = [(cx + (r_cage + 4.5) * math.cos(math.radians(rot + 360.0 * i / n_ant)),
                     cy + (r_cage + 4.5) * math.sin(math.radians(rot + 360.0 * i / n_ant)), 1.6) for i in range(n_ant)]
        els.append(batch_dots(ring_pts, fill=s["tint"], stroke=s["stroke"], sw=0.85))
        els.append(circle(cx, cy, 4.8, fill=s["base"], stroke=s["stroke"], sw=1.05, role="contour"))
    return els


# --- Archetype 35: mRNA-LNP, Self-Amplifying RNA & Viral-Vector Vaccines -----
def render_mrna_lnp_vector_vaccines(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    plat = cfg.get("plat", "mrna_lnp")
    cx, cy = 64.0, 64.0
    els: List[str] = []

    if plat == "mrna_lnp":
        # Ionizable Lipid Nanoparticle (LNP) cutaway: PEG-lipid brush halo, DSPC/cholesterol shell,
        # ionizable lipid inverted micelles encapsulating modified mRNA (5' cap + ORF + poly-A)
        r_lnp = 31.0 + (v % 7) * 0.55
        rot = v * 7.2
        # PEG-lipid polymer brush tendrils radiating around shell
        n_peg = 14 + (v % 5)
        peg_cmds = []
        for i in range(n_peg):
            ang = math.radians(rot + 360.0 * i / n_peg)
            x0, y0 = clamp(cx + r_lnp * math.cos(ang)), clamp(cy + r_lnp * math.sin(ang))
            xm, ym = clamp(cx + (r_lnp + 4.5) * math.cos(ang + 0.08)), clamp(cy + (r_lnp + 4.5) * math.sin(ang + 0.08))
            x1, y1 = clamp(cx + (r_lnp + 8.8) * math.cos(ang)), clamp(cy + (r_lnp + 8.8) * math.sin(ang))
            peg_cmds.append(f"M {fmt(x0)} {fmt(y0)} Q {fmt(xm)} {fmt(ym)} {fmt(x1)} {fmt(y1)}")
        els.append(path(" ".join(peg_cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))

        # Outer amphipathic lipid monolayer + inner ionizable lipid core + cholesterol rim ring
        els.append(circle(cx, cy, r_lnp, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(cx, cy, r_lnp - 2.8, fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="2.5 2"))
        els.append(circle(cx, cy, r_lnp - 5.6, fill=WHITE_LUMEN, stroke=p["base"], sw=1.15, role="detail", dash="3.5 2"))
        # Inverted lipid micelle droplets inside core
        mic_pts = [
            (cx - 12.0, cy - 11.0, 5.5),
            (cx + 12.0, cy - 10.0, 5.2),
            (cx - 10.0, cy + 12.0, 5.0),
            (cx + 11.0, cy + 11.0, 5.4),
        ]
        els.append(batch_dots(mic_pts, fill=p["tint"], stroke=p["shade"], sw=0.95))
        # Encapsulated N1-methylpseudouridine mRNA strand with 5' cap & poly-A tail
        els.append(path(wavy_path(cx - 21.0, cy, cx + 21.0, cy, 4.8, 3.0 + (v % 4) * 0.35, phase=v * 0.7), fill="none", stroke=s["stroke"], sw=1.5, role="contour"))
        els.append(circle(cx - 21.0, cy, 3.2, fill=s["base"], stroke=s["stroke"], sw=1.0, role="contour"))
        # Poly-A tail beads on right
        els.append(batch_dots([(cx + 18.0, cy + 3.0, 1.6), (cx + 21.5, cy + 1.5, 1.6), (cx + 24.0, cy - 1.0, 1.6)], fill=s["base"], stroke=s["stroke"], sw=0.85))
    else:
        # Linear mRNA / saRNA / stabilized 2P-HexaPro construct architecture schematic
        # 5'-Cap + 5'-UTR + ORF (antigen + stabilizing 2P/6P proline ticks) + 3'-UTR + Poly-A
        y_m = 56.0 + (v % 5) * 1.1
        els.append(circle(22.0, y_m, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(line(26.5, y_m, 108.0, y_m, stroke=p["stroke"], sw=1.55, role="contour"))
        # 5' UTR hairpin
        els.append(path(f"M 31 {fmt(y_m)} C 28 {fmt(y_m - 20)} 38 {fmt(y_m - 20)} 35 {fmt(y_m)}", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        # Main Antigen / Replicase ORF cassette boxes
        if plat == "sarna_replicon":
            rep_w = 24.0 + (v % 5) * 1.1
            els.append(rect(39.0, y_m - 9.0, rep_w, 18.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(rect(39.0 + rep_w + 4.0, y_m - 9.0, 48.0 - rep_w, 18.0, rx=3.0, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
            # Subgenomic promoter bent arrow
            els.extend(arrow_seg(39.0 + rep_w + 1.0, y_m - 14.0, 39.0 + rep_w + 12.0, y_m - 14.0, s["stroke"], sw=1.2))
        else:
            orf_w = 44.0 + (v % 7) * 0.9
            els.append(rect(39.0, y_m - 9.0, orf_w, 18.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
            # Stabilizing 2P/HexaPro proline mutation bars inside spike ORF
            n_p = 2 + (v % 5)
            p_bars = [f"M {fmt(45.0 + k * (orf_w - 10.0) / max(1, n_p - 1))} {fmt(y_m - 9.0)} L {fmt(45.0 + k * (orf_w - 10.0) / max(1, n_p - 1))} {fmt(y_m + 9.0)}" for k in range(n_p)]
            els.append(path(" ".join(p_bars), fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
        # 3' UTR stem-loop + poly-A bead tail
        els.append(path(f"M 92 {fmt(y_m)} C 89 {fmt(y_m - 18)} 97 {fmt(y_m - 18)} 95 {fmt(y_m)}", fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(batch_dots([(99.0, y_m, 2.0), (103.5, y_m, 2.0), (108.0, y_m, 2.0)], fill=s["base"], stroke=s["stroke"], sw=0.85))
        # Ribosome translating nascent antigen peptide below
        rib_x = 58.0 + (v % 7) * 1.6
        els.append(ellipse(rib_x, y_m + 24.0, 14.0, 8.5, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(rib_x, y_m + 34.0, 10.5, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.extend(arrow_seg(rib_x, y_m + 11.0, rib_x, y_m + 15.5, p["stroke"], sw=1.15))
    return els


# --- Archetype 36: Wastewater Surveillance & Environmental Epidemiology ------
def render_wastewater_surveillance_network(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    mode = cfg.get("mode", "sewershed_trend")
    els: List[str] = []

    if mode == "concentration_workflow":
        # Composite autosampler pipe -> ultrafiltration / PEG concentration funnel -> RT-dPCR droplets
        # Horizontal intake sewer pipe on left
        els.append(rect(18.0, 32.0, 32.0, 14.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(wavy_path(21.0, 39.0, 47.0, 39.0, 2.2, 2.5, phase=v * 0.7), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        # Viral particles flowing in effluent
        els.append(batch_dots([(26.0 + (v % 4), 38.0, 1.9), (37.0, 40.0, 1.9), (44.0, 37.0, 1.9)], fill=s["base"], stroke=s["stroke"], sw=0.85))
        els.extend(arrow_seg(52.0, 39.0, 62.0, 39.0, p["stroke"], sw=1.2))
        # Ultrafiltration / magnetic-bead capture cone on right
        els.append(polygon([(66.0, 26.0), (104.0, 26.0), (92.0, 56.0), (78.0, 56.0)], fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(73.0, 43.0, 97.0, 43.0, stroke=s["stroke"], sw=1.35, role="contour", dash="3 2"))
        # Concentrated eluate droplet falling into RT-dPCR / sequencing readout card below
        els.extend(arrow_seg(85.0, 58.0, 85.0, 72.0, s["stroke"], sw=1.25))
        els.append(rect(22.0, 74.0, 84.0, 30.0, rx=4.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        # Positive vs negative dPCR partition droplets grid inside readout
        pos_pts, neg_pts = [], []
        for k in range(10):
            gx = 30.0 + k * 7.6
            for row in range(2):
                gy = 83.0 + row * 11.0
                if ((k * 3 + row * 5 + v) % 4) == 0:
                    pos_pts.append((gx, gy, 2.4))
                else:
                    neg_pts.append((gx, gy, 2.2))
        els.append(batch_dots(pos_pts, fill=s["base"], stroke=s["stroke"], sw=0.9))
        els.append(batch_dots(neg_pts, fill=p["tint"], stroke=p["shade"], sw=0.85))
    else:
        # Sewershed collection network (top) feeding early-warning wastewater viral-load curve leading clinical curve (bottom)
        # 3 community catchment houses/nodes converging into central treatment plant manhole
        nodes = [(28.0, 28.0), (64.0, 24.0), (100.0, 28.0)]
        for nx, ny in nodes:
            els.append(rect(nx - 7.0, ny - 5.0, 14.0, 10.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(line(nx, ny + 5.0, 64.0, 46.0, stroke=p["shade"], sw=1.2, role="detail"))
        # Central wastewater sampling node with viral icon dot
        els.append(circle(64.0, 47.0, 7.5, fill=s["base"], stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(circle(64.0, 47.0, 3.0, fill=WHITE_LUMEN, stroke=s["stroke"], sw=0.9, role="detail"))

        # Dual time-series chart frame at bottom showing wastewater lead-time peak ahead of clinical cases
        els.append(polyline([(20.0, 62.0), (20.0, 106.0), (108.0, 106.0)], stroke=p["stroke"], sw=1.35, role="contour"))
        lead = 11.0 + (v % 9) * 1.55 + (v // 9) * 0.7
        ww_amp = 32.0 + (v % 5) * 1.4
        # Wastewater RNA concentration curve (peaking earlier, solid accent)
        ww_pts = []
        cl_pts = []
        for i in range(17):
            u = i / 16.0
            x = 22.0 + u * 84.0
            ww_h = ww_amp * math.exp(-((x - (56.0 - lead * 0.4)) / 14.5) ** 2)
            cl_h = 27.0 * math.exp(-((x - (56.0 + lead * 0.85)) / 16.0) ** 2)
            ww_pts.append((clamp(x), clamp(104.0 - ww_h)))
            cl_pts.append((clamp(x), clamp(104.0 - cl_h)))
        els.append(polyline(ww_pts, stroke=s["stroke"], sw=1.55, role="contour"))
        els.append(polyline(cl_pts, stroke=p["base"], sw=1.35, role="detail", dash="3.5 2"))
        # Early-warning lead-time bracket between peaks
        p1x = 56.0 - lead * 0.4
        p2x = 56.0 + lead * 0.85
        els.extend(arrow_seg(p1x, 65.0, p2x, 65.0, s["stroke"], sw=1.1, head=3.0))
    return els


# --- Archetype 37: Epidemiological SEIR & R0 Transmission Dynamics Curves ----
def render_seir_r0_epidemic_curves(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    chart = cfg.get("chart", "seir_waves")
    els: List[str] = []

    if chart == "superspreader_tree":
        # Overdispersed (low-k) superspreading transmission network vs R0=1 chain
        # Index case node at left/top bursting into high-degree secondary cluster
        ix, iy = 32.0, 64.0
        els.append(circle(ix, iy, 8.5, fill=s["base"], stroke=s["stroke"], sw=1.5, role="contour"))
        els.append(circle(ix, iy, 3.6, fill=WHITE_LUMEN, stroke=s["stroke"], sw=0.9, role="detail"))
        n_sec = 5 + (v % 4)
        sec_pts = []
        edge_cmds = []
        for k in range(n_sec):
            ang = math.radians(-68.0 + k * (136.0 / max(1, n_sec - 1)) + (v % 5 - 2) * 3.0)
            sx = clamp(ix + 34.0 * math.cos(ang))
            sy = clamp(iy + 36.0 * math.sin(ang))
            edge_cmds.append(f"M {fmt(ix + 8.5 * math.cos(ang))} {fmt(iy + 8.5 * math.sin(ang))} L {fmt(sx)} {fmt(sy)}")
            sec_pts.append((sx, sy, 4.8 if k == n_sec // 2 else 3.8))
            # Tertiary branches only off the central superspreader node
            if k == n_sec // 2:
                for t_off in (-22.0, 0.0, 22.0):
                    tx = clamp(sx + 28.0)
                    ty = clamp(sy + t_off)
                    edge_cmds.append(f"M {fmt(sx + 4.5)} {fmt(sy)} L {fmt(tx)} {fmt(ty)}")
                    sec_pts.append((tx, ty, 3.2))
        els.append(path(" ".join(edge_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(batch_dots(sec_pts, fill=p["tint"], stroke=p["stroke"], sw=1.1))
        # Highlighted secondary superspreader hub + inner focus core
        mid_x, mid_y = clamp(ix + 34.0), iy
        els.append(circle(mid_x, mid_y, 6.0, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(circle(mid_x, mid_y, 2.5, fill=s["base"], stroke=s["stroke"], sw=0.9, role="detail"))
        # Dashed quarantine isolation rings around dead-end transmission nodes
        els.append(circle(sec_pts[0][0], sec_pts[0][1], 7.5, fill="none", stroke=s["stroke"], sw=1.05, role="detail", dash="2.5 2"))
        els.append(circle(sec_pts[-1][0], sec_pts[-1][1], 7.0, fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="2.5 2"))
    else:
        # Axes frame [20..108, 22..106] + calibrated ticks
        els.append(polyline([(20.0, 22.0), (20.0, 106.0), (108.0, 106.0)], stroke=p["stroke"], sw=1.45, role="contour"))
        ticks = [f"M {fmt(20 + k * 22)} 106 L {fmt(20 + k * 22)} 109.5" for k in range(1, 5)] + [
            f"M 16.5 {fmt(106 - k * 21)} L 20 {fmt(106 - k * 21)}" for k in range(1, 4)
        ]
        els.append(path(" ".join(ticks), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        # Horizontal healthcare capacity / herd immunity threshold line
        cap_y = 58.0 + (v % 4) * 4.0
        els.append(line(20.0, cap_y, 108.0, cap_y, stroke=p["shade"], sw=1.05, role="detail", dash="4 3"))

        if chart == "flatten_curve":
            # Unmitigated high-R0 sharp surge (exceeding capacity) vs NPI/vaccinated flattened Re curve
            pk_a = 44.0 + (v % 5) * 2.2
            pk_b = 68.0 + (v % 5) * 2.2
            hi_pts, lo_pts = [], []
            for i in range(21):
                u = i / 20.0
                x = 22.0 + u * 84.0
                ya = 104.0 - 74.0 * math.exp(-((x - pk_a) / 13.5) ** 2)
                yb = 104.0 - 38.0 * math.exp(-((x - pk_b) / 23.0) ** 2)
                hi_pts.append((clamp(x), clamp(ya)))
                lo_pts.append((clamp(x), clamp(yb)))
            # Shaded area under flattened curve
            fill_d = f"M 22 106 " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in lo_pts) + " L 106 106 Z"
            els.append(path(fill_d, fill=p["tint"], stroke="none"))
            els.append(polyline(hi_pts, stroke=s["stroke"], sw=1.55, role="contour"))
            els.append(polyline(lo_pts, stroke=p["stroke"], sw=1.55, role="contour"))
            # Intervention vertical marker line
            els.append(line(pk_a - 10.0, 24.0, pk_a - 10.0, 106.0, stroke=s["shade"], sw=1.0, role="detail", dash="2 2"))
            els.append(circle(pk_a, 30.0, 3.0, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
            els.append(circle(pk_b, 66.0, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        else:
            # Classic 4-compartment SEIR curves: S (falling), E (small lag hump), I (infectious peak), R (rising sigmoid)
            s_pts, e_pts, i_pts, r_pts = [], [], [], []
            k_rate = 0.082 + (v % 7) * 0.008
            mid_x = 56.0 + (v % 7 - 3) * 2.4
            for idx_t in range(21):
                x = 22.0 + idx_t * 4.2
                sig = 1.0 / (1.0 + math.exp(-k_rate * (x - mid_x)))
                y_s = 104.0 - 74.0 * (1.0 - sig)
                y_r = 104.0 - 74.0 * sig
                y_i = 104.0 - 52.0 * math.exp(-((x - (mid_x + 4.0)) / 14.0) ** 2)
                y_e = 104.0 - 26.0 * math.exp(-((x - (mid_x - 8.0)) / 12.0) ** 2)
                s_pts.append((clamp(x), clamp(y_s)))
                r_pts.append((clamp(x), clamp(y_r)))
                i_pts.append((clamp(x), clamp(y_i)))
                e_pts.append((clamp(x), clamp(y_e)))
            els.append(polyline(s_pts, stroke=p["base"], sw=1.35, role="contour"))
            els.append(polyline(r_pts, stroke=p["stroke"], sw=1.35, role="contour", dash="4 2"))
            els.append(polyline(e_pts, stroke=s["shade"], sw=1.15, role="detail", dash="2.5 2"))
            els.append(polyline(i_pts, stroke=s["stroke"], sw=1.6, role="contour"))
            els.append(circle(mid_x + 4.0, 52.0, 3.2, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
            els.append(circle(mid_x - 8.0, 78.0, 2.4, fill=p["tint"], stroke=s["shade"], sw=0.9, role="detail"))
    return els


# --- Archetype 38: Phylogenetic Variant Tracking, Muller Sweeps & Spillover --
def render_phylogenetic_variant_tracking(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    view = cfg.get("view", "clade_tree")
    els: List[str] = []

    if view == "muller_sweep":
        # Stacked variant frequency Muller plot showing successive VOC clonal sweeps (0..100%)
        els.append(rect(20.0, 24.0, 88.0, 78.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        shift = -4.0 + v * 0.72
        # Wave 2 variant emerging and overtaking ancestral
        d_w2 = f"M {fmt(clamp(34 + shift, 22, 48))} 102 C {fmt(clamp(50 + shift, 36, 66))} 96 {fmt(clamp(58 + shift, 44, 74))} 34 {fmt(clamp(76 + shift, 60, 92))} 24 L 108 24 L 108 102 Z"
        els.append(path(d_w2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Wave 3 immune-escape VOC sweeping out Wave 2
        w3_x = clamp(62 + shift * 0.85, 48, 78)
        d_w3 = f"M {fmt(w3_x)} 102 C {fmt(w3_x + 12)} 94 {fmt(w3_x + 20)} 44 108 32 L 108 102 Z"
        els.append(path(d_w3, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        # Wave 4 nascent recombinant sub-lineage
        w4_x = clamp(84 + shift * 0.45, 76, 94)
        d_w4 = f"M {fmt(w4_x)} 102 Q {fmt(w4_x + 12)} 86 108 72 L 108 102 Z"
        els.append(path(d_w4, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        # 50% dominance reference midline + emergence-node markers + time axis ticks
        els.append(line(20.0, 63.0, 108.0, 63.0, stroke=p["shade"], sw=0.95, role="detail", dash="3 2.5"))
        els.append(circle(clamp(34 + shift, 22, 48), 98.0, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(w3_x, 98.0, 2.5, fill=s["base"], stroke=s["stroke"], sw=0.9, role="detail"))
        ticks = [f"M {fmt(20 + k * 22)} 102 L {fmt(20 + k * 22)} 107" for k in range(5)]
        els.append(path(" ".join(ticks), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    elif view == "zoonotic_spillover":
        # Wildlife reservoir (top-left) -> intermediate bridge host (center) -> human sustained transmission (bottom-right)
        mid_shift = ((v % 7) - 3) * 1.4
        els.append(circle(32.0, 32.0, 12.5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64.0 + mid_shift, 62.0 - mid_shift * 0.6, 13.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(95.0, 92.0, 13.5, fill=s["tint"], stroke=s["stroke"], sw=1.5, role="contour"))
        # Spillover host-jump arrows + adaptation mutation starbursts
        els.extend(arrow_seg(42.0, 42.0, 53.5 + mid_shift * 0.6, 52.5, p["stroke"], sw=1.3))
        els.extend(arrow_seg(74.0 + mid_shift * 0.6, 72.0, 84.5, 82.0, s["stroke"], sw=1.35))
        # Human-to-human self-sustaining loop arrow on bottom-right
        els.append(path("M 95 76 C 107 64 111 86 106 91", fill="none", stroke=s["stroke"], sw=1.25, role="contour"))
        # Viral dots inside each compartment showing host adaptation
        els.append(batch_dots([(32.0, 32.0, 3.6), (64.0 + mid_shift, 62.0 - mid_shift * 0.6, 3.8), (95.0, 92.0, 4.0)], fill=s["base"], stroke=s["stroke"], sw=0.95))
        # Ecological barrier dashed lines crossed during spillover
        els.append(line(22.0, 52.0 + (v % 5) * 1.4, 88.0, 30.0, stroke=p["shade"], sw=1.0, role="detail", dash="3 3"))
        els.append(line(36.0, 98.0, 106.0, 62.0 + (v % 5) * 1.4, stroke=s["shade"], sw=1.0, role="detail", dash="3 3"))
    else:
        # Time-resolved rectangular phylogenetic clade tree with highlighted emerging VOC branch & molecular clock tips
        dy_off = -6.0 + v * 0.55
        voc_x = 64.0 + (v % 7) * 1.6
        tree_d = (
            f"M 20 64 L 36 64 "
            f"M 36 34 L 36 94 "
            f"M 36 34 L 58 34 M 58 24 L 58 44 M 58 24 L 88 24 M 58 44 L 82 44 "
            f"M 36 94 L 54 94 M 54 80 L 54 104 M 54 80 L 94 80 M 54 104 L 86 104 "
            f"M 36 {fmt(62 + dy_off)} L {fmt(voc_x)} {fmt(62 + dy_off)}"
        )
        els.append(path(tree_d, fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        # Long branch + diverging Variant of Concern (VOC) clade in accent color
        cl_x = voc_x + 14.0
        voc_d = (
            f"M {fmt(voc_x)} {fmt(62 + dy_off)} L {fmt(cl_x)} {fmt(62 + dy_off)} "
            f"M {fmt(cl_x)} {fmt(52 + dy_off)} L {fmt(cl_x)} {fmt(72 + dy_off)} "
            f"M {fmt(cl_x)} {fmt(52 + dy_off)} L 106 {fmt(52 + dy_off)} "
            f"M {fmt(cl_x)} {fmt(62 + dy_off)} L 104 {fmt(62 + dy_off)} "
            f"M {fmt(cl_x)} {fmt(72 + dy_off)} L 106 {fmt(72 + dy_off)}"
        )
        els.append(path(voc_d, fill="none", stroke=s["stroke"], sw=1.55, role="contour"))
        # Ancestral tip leaves vs VOC tip leaves
        anc_tips = [(88.0, 24.0, 2.7), (82.0, 44.0, 2.7), (94.0, 80.0, 2.7), (86.0, 104.0, 2.7)]
        voc_tips = [(106.0, 52.0 + dy_off, 3.3), (104.0, 62.0 + dy_off, 3.3), (106.0, 72.0 + dy_off, 3.3)]
        els.append(batch_dots(anc_tips, fill=p["tint"], stroke=p["stroke"], sw=0.95))
        els.append(batch_dots(voc_tips, fill=s["base"], stroke=s["stroke"], sw=1.0))
        # Mutation accumulation ticks along long saltation branch + root molecular clock node
        els.append(line(voc_x + 4.5, 59.0 + dy_off, voc_x + 4.5, 65.0 + dy_off, stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(line(voc_x + 9.0, 59.0 + dy_off, voc_x + 9.0, 65.0 + dy_off, stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(circle(20.0, 64.0, 2.6, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(line(20.0, 108.5, 106.0, 108.5, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
    return els


# --- Archetype 39: BSL-3 / BSL-4 High-Containment Biosafety Workflows --------
def render_bsl3_bsl4_containment_workflow(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    mode = cfg.get("mode", "bsc_hepa")
    els: List[str] = []

    if mode == "bsl4_suit":
        # Positive-pressure BSL-4 encapsulated containment suit + overhead umbilical air hose + visor
        cx = 64.0
        # Overhead coiled umbilical breathing air hose
        els.append(path(wavy_path(86.0 + (v % 5) * 1.4, 18.0, 76.0, 44.0, 3.6 + (v % 4) * 0.4, 2.8 + (v % 5) * 0.25, phase=v * 0.6), fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
        # Encapsulated suit helmet dome + clear face visor
        els.append(circle(cx, 36.0, 13.5, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(cx - 9.0, 30.0, 18.0, 10.5, rx=4.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        # Pressurized suit torso + sealed gloves + boots
        els.append(path("M 46 52 Q 64 47 82 52 L 86 84 L 74 84 L 72 106 L 56 106 L 54 84 L 42 84 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Pressurized air inflation outward chevron indicators & suit zipper seam
        els.append(line(cx, 50.0, cx, 84.0, stroke=p["shade"], sw=1.15, role="detail", dash="3 2"))
        els.append(rect(cx - 10.0, 57.0 + (v % 5) * 1.0, 20.0, 8.0, rx=2.5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        # Sealed glove ports holding specimen vial
        els.append(circle(40.0, 74.0, 5.2, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(circle(88.0, 74.0, 5.2, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        # Chemical shower / positive-pressure droplets or arrows
        els.extend(arrow_seg(24.0, 62.0, 36.0, 62.0, s["stroke"], sw=1.15))
        els.extend(arrow_seg(104.0, 62.0, 92.0, 62.0, s["stroke"], sw=1.15))
    elif mode == "negative_pressure_suite":
        # 3-zone negative-pressure directional airflow cascade (Corridor -> Anteroom -15Pa -> BSL-3/4 Lab -45Pa) + Dual HEPA exhaust
        # Three nested/adjacent containment chambers
        els.append(rect(18.0, 44.0, 24.0, 58.0, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(44.0, 44.0, 24.0, 58.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(70.0, 44.0, 40.0, 58.0, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Directional negative-pressure airflow arrows flowing strictly inward (clean -> dirty)
        air_y = 66.0 + (v % 7) * 1.6
        els.extend(arrow_seg(34.0, air_y, 50.0, air_y, s["stroke"], sw=1.35))
        els.extend(arrow_seg(60.0, air_y, 76.0, air_y, s["stroke"], sw=1.35))
        # Dual series HEPA filter bank mounted on BSL-3/4 roof exhaust plenum
        els.append(rect(76.0, 20.0, 28.0, 16.0, rx=2.5, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        # Pleated HEPA filter zig-zag
        els.append(polyline([(79.0, 32.0), (83.0, 24.0), (87.0, 32.0), (91.0, 24.0), (95.0, 32.0), (99.0, 24.0), (102.0, 32.0)], stroke=s["stroke"], sw=1.15, role="detail"))
        els.extend(arrow_seg(90.0, 44.0, 90.0, 37.0, s["stroke"], sw=1.25))
        # Pass-through double-door autoclave / dunk tank badge at bottom right
        els.append(rect(78.0, 84.0, 24.0, 12.0, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(86.0 + (v % 5) * 1.8, 56.0 + (v % 4) * 2.0, 5.5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
    else:
        # Class II/III Biosafety Cabinet (BSC) with vertical laminar HEPA downflow & front air curtain
        els.append(rect(22.0, 20.0, 84.0, 86.0, rx=4.5, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Top HEPA plenum filter zig-zag
        els.append(rect(28.0, 25.0, 72.0, 12.0, rx=2.0, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(polyline([(32.0, 34.0), (38.0, 28.0), (44.0, 34.0), (50.0, 28.0), (56.0, 34.0), (62.0, 28.0), (68.0, 34.0), (74.0, 28.0), (80.0, 34.0), (86.0, 28.0), (94.0, 34.0)], stroke=s["stroke"], sw=1.05, role="detail"))
        # Work chamber glass sash & stainless work deck
        els.append(rect(28.0, 42.0, 72.0, 44.0, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        # Downward laminar airflow arrows inside chamber
        flow_end = 66.0 + (v % 7) * 1.4
        for idx_l, lx in enumerate((42.0, 64.0, 86.0)):
            els.extend(arrow_seg(lx, 45.0, lx, flow_end - (idx_l % 2) * 2.0, p["base"], sw=1.15, head=3.2))
        # Specimen plate / viral tube on work surface
        tray_x = 46.0 + (v % 9) * 1.4
        els.append(rect(tray_x, 77.0, 24.0, 6.0, rx=2.0, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        # Front intake air-curtain grille & lower exhaust plenum
        els.append(rect(28.0, 91.0, 72.0, 9.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    return els


# --- Archetype 40: Serology, PRNT Plaque Reduction, HAI & Neutralization Assays ---
def render_serology_neutralization_assays(
    p: Dict[str, str], s: Dict[str, str], v: int, cfg: Dict[str, Any]
) -> List[str]:
    assay = cfg.get("assay", "prnt_plate")
    els: List[str] = []

    if assay == "ic50_curve":
        # Pseudovirus neutralization sigmoidal dose-response curve (NT50 / IC50 log dilution vs % neutralization)
        els.append(polyline([(20.0, 22.0), (20.0, 104.0), (108.0, 104.0)], stroke=p["stroke"], sw=1.45, role="contour"))
        # 50% Neutralization (IC50) horizontal dashed reference line
        els.append(line(20.0, 63.0, 108.0, 63.0, stroke=p["shade"], sw=1.0, role="detail", dash="3.5 2.5"))
        ic_a = 44.0 + (v % 9) * 1.45 + (v // 9) * 0.7
        ic_b = 72.0 + (v % 7) * 1.85
        hill = 0.125 + (v % 5) * 0.012
        # Potent bnAb curve (left-shifted low IC50) vs escaped variant curve (right-shifted high IC50)
        pts_a, pts_b = [], []
        for i in range(19):
            x = 24.0 + i * 4.4
            ya = 28.0 + 72.0 / (1.0 + math.exp(-hill * (x - ic_a)))
            yb = 28.0 + 72.0 / (1.0 + math.exp(-(hill - 0.01) * (x - ic_b)))
            pts_a.append((clamp(x), clamp(ya)))
            pts_b.append((clamp(x), clamp(yb)))
        els.append(polyline(pts_a, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(polyline(pts_b, stroke=s["stroke"], sw=1.55, role="contour", dash="4 2"))
        # Data replicate dots & IC50 drop-lines
        els.append(batch_dots([(pts_a[k][0], pts_a[k][1], 2.2) for k in range(1, 18, 3)], fill=p["base"], stroke=p["stroke"], sw=0.85))
        els.append(batch_dots([(pts_b[k][0], pts_b[k][1], 2.2) for k in range(2, 18, 3)], fill=s["base"], stroke=s["stroke"], sw=0.85))
        els.append(line(ic_a, 63.0, ic_a, 104.0, stroke=p["base"], sw=1.0, role="detail", dash="2 2"))
        els.append(line(ic_b, 63.0, ic_b, 104.0, stroke=s["base"], sw=1.0, role="detail", dash="2 2"))
        # Fold-drop shift arrow
        els.extend(arrow_seg(ic_a + 2.0, 56.0, ic_b - 2.0, 56.0, s["stroke"], sw=1.15, head=3.2))
    elif assay == "hai_uwell":
        # Hemagglutination Inhibition (HAI) 2x4 U-bottom microtiter plate: RBC buttons (inhibited) vs diffuse mats (agglutinated)
        els.append(rect(18.0, 32.0, 92.0, 64.0, rx=5.5, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        cut_row0 = 1 + (v % 3)
        cut_row1 = 1 + ((v // 3) % 3)
        btn_r = 2.8 + (v % 5) * 0.18
        for row in range(2):
            wy = 50.0 + row * 28.0
            cutoff = cut_row0 if row == 0 else cut_row1
            for col in range(4):
                wx = 31.0 + col * 22.0
                els.append(circle(wx, wy, 8.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
                if col < cutoff:
                    # Tight teardrop RBC button = antibody inhibited hemagglutination
                    els.append(circle(wx, wy, btn_r, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
                else:
                    # Diffuse RBC shield mat = viral hemagglutination lattice
                    els.append(circle(wx, wy, 6.8 + (v % 3) * 0.25, fill=s["tint"], stroke=s["shade"], sw=0.9, role="detail", dash="2 1.5"))
        # Serial 2-fold dilution gradient arrow above plate
        els.extend(arrow_seg(24.0, 23.0, 104.0, 23.0, p["stroke"], sw=1.25))
    else:
        # 6-well Plaque Reduction Neutralization Test (PRNT) plate showing serial dilution clearing of viral plaques
        els.append(rect(18.0, 26.0, 92.0, 76.0, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        plaque_counts = [0, 1, 3, 5, 8, 12]
        for idx_w in range(6):
            r_w = idx_w // 3
            c_w = idx_w % 3
            wx = 35.5 + c_w * 28.5
            wy = 46.5 + r_w * 35.0
            els.append(circle(wx, wy, 12.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            n_pl = plaque_counts[(idx_w + (v % 2)) % 6]
            if n_pl > 0:
                pts_pl = []
                for k in range(n_pl):
                    ang = math.radians(k * 137.5 + v * 17.0)
                    rad = 2.6 + (k / max(1, n_pl)) * 6.8
                    pts_pl.append((wx + rad * math.cos(ang), wy + rad * math.sin(ang), 1.75))
                els.append(batch_dots(pts_pl, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.8))
            else:
                # 100% neutralized intact monolayer highlight ring
                els.append(circle(wx, wy, 8.2, fill="none", stroke=s["tint"], sw=1.0, role="detail", dash="3 2"))
    return els


# =============================================================================
# 40 GENUINELY DISTINCT ARCHETYPE RENDERERS REGISTRY (>= 36 REQUIRED)
# =============================================================================
ARCHETYPE_RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "icosahedral_capsid_t1_t3": render_icosahedral_capsid_t1_t3,
    "icosahedral_capsid_t7_fiber": render_icosahedral_capsid_t7_fiber,
    "coronavirus_spike_trimer_virion": render_coronavirus_spike_trimer_virion,
    "pleomorphic_enveloped_virion": render_pleomorphic_enveloped_virion,
    "rhabdovirus_bullet_virion": render_rhabdovirus_bullet_virion,
    "filovirus_filamentous_virion": render_filovirus_filamentous_virion,
    "influenza_segmented_rnp": render_influenza_segmented_rnp,
    "lentivirus_retrovirus_virion": render_lentivirus_retrovirus_virion,
    "myovirus_contractile_phage": render_myovirus_contractile_phage,
    "siphovirus_podovirus_filament_phage": render_siphovirus_podovirus_filament_phage,
    "phage_lytic_lysogenic_cycle": render_phage_lytic_lysogenic_cycle,
    "viroid_prion_subviral": render_viroid_prion_subviral,
    "viral_receptor_attachment": render_viral_receptor_attachment,
    "membrane_fusion_class123": render_membrane_fusion_class123,
    "reverse_transcription_provirus": render_reverse_transcription_provirus,
    "viral_rdrp_replication_transcription": render_viral_rdrp_replication_transcription,
    "double_membrane_vesicle_dmv": render_double_membrane_vesicle_dmv,
    "viral_budding_escrt_scission": render_viral_budding_escrt_scission,
    "antigenic_drift_shift_reassortment": render_antigenic_drift_shift_reassortment,
    "antiviral_mechanism_action": render_antiviral_mechanism_action,
    "antibody_trimer_footprint": render_antibody_trimer_footprint,
    "antibody_isotype_multimers": render_antibody_isotype_multimers,
    "germinal_center_dz_lz": render_germinal_center_dz_lz,
    "vdj_recombination_rss": render_vdj_recombination_rss,
    "class_switch_recombination": render_class_switch_recombination,
    "complement_cascade_pathways": render_complement_cascade_pathways,
    "complement_mac_pore": render_complement_mac_pore,
    "mhc_peptide_tcr_viral_epitope": render_mhc_peptide_tcr_viral_epitope,
    "endosomal_tlr_viral_sensors": render_endosomal_tlr_viral_sensors,
    "rigi_mda5_mavs_filament": render_rigi_mda5_mavs_filament,
    "cgas_sting_antiviral_axis": render_cgas_sting_antiviral_axis,
    "oas_rnasel_pkr_restriction": render_oas_rnasel_pkr_restriction,
    "interferon_isg_antiviral_state": render_interferon_isg_antiviral_state,
    "nanoparticle_mosaic_vaccine": render_nanoparticle_mosaic_vaccine,
    "mrna_lnp_vector_vaccines": render_mrna_lnp_vector_vaccines,
    "wastewater_surveillance_network": render_wastewater_surveillance_network,
    "seir_r0_epidemic_curves": render_seir_r0_epidemic_curves,
    "phylogenetic_variant_tracking": render_phylogenetic_variant_tracking,
    "bsl3_bsl4_containment_workflow": render_bsl3_bsl4_containment_workflow,
    "serology_neutralization_assays": render_serology_neutralization_assays,
}
assert len(ARCHETYPE_RENDERERS) == 40


# =============================================================================
# CURATED 1,000-ICON SCIENTIFIC CATALOG (40 Archetypes x 25 Icons = 1,000)
# Each group: (arch_name, collection, default_category, base_tags, base_ontology, items)
# Each item:  (slug, title, palette, accent, cfg_dict, extra_tags)
# =============================================================================
CATALOG_GROUPS: List[Tuple[str, str, str, List[str], List[str], List[Tuple[str, str, str, str, Dict[str, Any], List[str]]]]] = [
    # 1. Icosahedral Non-Enveloped Capsids T=1, T=3, pT=3, T=4 (25)
    ("icosahedral_capsid_t1_t3", "Viral Capsid Architecture", "viruses-microbes", ["capsid", "icosahedral", "non-enveloped", "virion"], ["GO:0019028", "NCIT:C14283"], [
        ("aav2_t1_capsid_full", "AAV2 T=1 Icosahedral Capsid (Full Genome)", "slate_blue", "sage_teal", {"t_num": "T1", "cutaway": True}, ["aav", "parvovirus", "gene-therapy"]),
        ("aav9_t1_capsid_neurotropic", "AAV9 T=1 Neurotropic Capsid Shell", "slate_blue", "dusty_plum", {"t_num": "T1"}, ["aav9", "capsomere"]),
        ("aav_empty_capsid_shell", "Empty AAV T=1 Pro-Capsid Shell", "lab_graphite", "slate_blue", {"t_num": "T1"}, ["empty-capsid", "qc"]),
        ("parvovirus_b19_t1_virion", "Parvovirus B19 T=1 ssDNA Virion", "terracotta", "muted_ochre", {"t_num": "T1", "cutaway": True}, ["parvovirus", "ssdna"]),
        ("canine_parvovirus_t1_spike", "Parvovirus T=1 Three-Fold Spike Capsid", "muted_ochre", "terracotta", {"t_num": "T1", "protrusions": True}, ["three-fold", "vp2"]),
        ("circovirus_t1_ssdna_core", "Circovirus T=1 Circular ssDNA Virion", "sage_teal", "slate_blue", {"t_num": "T1", "cutaway": True}, ["circovirus", "circular-ssdna"]),
        ("poliovirus_pt3_canyon_capsid", "Poliovirus Pseudo-T=3 Receptor-Canyon Capsid", "slate_blue", "terracotta", {"t_num": "pT3"}, ["picornavirus", "enterovirus", "canyon"]),
        ("rhinovirus_pt3_pocket_factor", "Rhinovirus Pseudo-T=3 VP1 Hydrophobic Pocket", "dusty_plum", "muted_ochre", {"t_num": "pT3", "cutaway": True}, ["rhinovirus", "vp1"]),
        ("enterovirus_d68_pt3_virion", "Enterovirus D68 Pseudo-T=3 Virion", "terracotta", "slate_blue", {"t_num": "pT3"}, ["ev-d68", "picornavirus"]),
        ("coxsackievirus_b3_pt3", "Coxsackievirus B3 Pseudo-T=3 Capsid", "sage_teal", "terracotta", {"t_num": "pT3"}, ["coxsackievirus", "myocarditis"]),
        ("fmdv_pt3_gh_loop_capsid", "Foot-and-Mouth Disease Virus pT=3 GH-Loop Capsid", "muted_ochre", "slate_blue", {"t_num": "pT3", "protrusions": True}, ["aphthovirus", "rgd-loop"]),
        ("hav_pt3_quasi_enveloped", "Hepatitis A Virus Pseudo-T=3 Capsid Core", "muted_ochre", "sage_teal", {"t_num": "pT3"}, ["hepatovirus", "hav"]),
        ("norovirus_t3_p_domain_arch", "Norovirus T=3 P-Domain Protruding Arch Capsid", "terracotta", "dusty_plum", {"t_num": "T3", "protrusions": True}, ["calicivirus", "vp1", "p-domain"]),
        ("sapovirus_t3_cup_capsid", "Sapovirus T=3 Cup-Shaped Surface Capsid", "dusty_plum", "sage_teal", {"t_num": "T3", "protrusions": True}, ["calicivirus", "sapovirus"]),
        ("astrovirus_t3_star_spike", "Human Astrovirus T=3 Star-Like Spike Capsid", "slate_blue", "muted_ochre", {"t_num": "T3", "protrusions": True}, ["astrovirus", "enteric"]),
        ("hepatitis_e_t3_capsid", "Hepatitis E Virus T=3 ORF2 Capsid", "sage_teal", "muted_ochre", {"t_num": "T3", "cutaway": True}, ["hepevirus", "hev"]),
        ("tombusvirus_t3_plant_virion", "Tombusvirus T=3 Plant RNA Capsid", "sage_teal", "slate_blue", {"t_num": "T3"}, ["tombusvirus", "plant-virus"]),
        ("bromovirus_t3_swollen_capsid", "Brome Mosaic Virus T=3 Expanded Swollen Capsid", "muted_ochre", "sage_teal", {"t_num": "T3", "cutaway": True}, ["bromovirus", "uncoating"]),
        ("nodavirus_t3_autocatalytic", "Nodavirus T=3 Autocatalytic Maturation Capsid", "dusty_plum", "terracotta", {"t_num": "T3"}, ["nodavirus", "maturation"]),
        ("hbv_t4_core_capsid_240", "Hepatitis B Virus T=4 Core Capsid (240 HBcAg)", "slate_blue", "muted_ochre", {"t_num": "T4", "protrusions": True}, ["hbv", "hepadnavirus", "core"]),
        ("hbv_t3_minor_core_180", "Hepatitis B Virus T=3 Minor Core (180 HBcAg)", "lab_graphite", "muted_ochre", {"t_num": "T3"}, ["hbv", "polymorphism"]),
        ("alphavirus_t4_nucleocapsid", "Alphavirus T=4 Inner Nucleocapsid Core", "terracotta", "sage_teal", {"t_num": "T4", "cutaway": True}, ["alphavirus", "nucleocapsid"]),
        ("ms2_t3_rna_phage_capsid", "MS2 Bacteriophage T=3 ssRNA Capsid", "sage_teal", "dusty_plum", {"t_num": "T3", "cutaway": True}, ["levivirus", "ms2"]),
        ("qbeta_t3_maturation_capsid", "Q-Beta Phage T=3 Disulfide-Linked Capsid", "slate_blue", "lab_graphite", {"t_num": "T3"}, ["qbeta", "rna-phage"]),
        ("picornavirus_135s_a_particle", "Picornavirus 135S Expanded A-Particle Uncoating", "terracotta", "dusty_plum", {"t_num": "pT3", "cutaway": True}, ["a-particle", "uncoating"]),
    ]),

    # 2. Large Icosahedral Capsids (T=7, Adenovirus T=25 Fibers, Reovirus, Giant) (25)
    ("icosahedral_capsid_t7_fiber", "Large Capsids & Fiber Spikes", "viruses-microbes", ["adenovirus", "reovirus", "polyomavirus", "t7-capsid"], ["GO:0019028", "NCIT:C14283"], [
        ("adenovirus_hadv5_t25_fiber", "Human Adenovirus 5 T=25 Hexon & Penton Fibers", "slate_blue", "terracotta", {"mode": "adenovirus"}, ["hadv5", "penton", "fiber-knob"]),
        ("adenovirus_hadv26_vector", "Adenovirus Serotype 26 Vaccine Vector Capsid", "sage_teal", "slate_blue", {"mode": "adenovirus"}, ["hadv26", "viral-vector"]),
        ("chadox_simian_adenovirus", "Simian Adenovirus ChAd Vector T=25 Capsid", "sage_teal", "muted_ochre", {"mode": "adenovirus"}, ["simian-adeno", "vector"]),
        ("adenovirus_car_knob_binding", "Adenovirus Fiber Knob Trimeric CAR-Binding Tip", "terracotta", "slate_blue", {"mode": "adenovirus"}, ["car-receptor", "fiber-knob"]),
        ("adenovirus_hexon_hvr_loop", "Adenovirus Hexon Hypervariable Region Surface", "dusty_plum", "slate_blue", {"mode": "adenovirus"}, ["hexon", "hvr"]),
        ("adenovirus_enteric_40_41", "Enteric Adenovirus 40/41 Dual-Fiber Virion", "muted_ochre", "terracotta", {"mode": "adenovirus"}, ["enteric-adeno", "dual-fiber"]),
        ("adenovirus_oncolytic_rgd", "RGD-Modified Oncolytic Adenovirus Capsid", "terracotta", "sage_teal", {"mode": "adenovirus"}, ["oncolytic", "integrin"]),
        ("adenovirus_core_vii_condens", "Adenovirus Protein VII Condensed dsDNA Core", "lab_graphite", "slate_blue", {"mode": "adenovirus"}, ["protein-vii", "dsdna"]),
        ("rotavirus_triple_layered_tlp", "Rotavirus Triple-Layered Particle (TLP) Virion", "terracotta", "muted_ochre", {"mode": "reovirus_double"}, ["rotavirus", "vp4", "vp7"]),
        ("rotavirus_dlp_transcription", "Rotavirus Double-Layered Particle (DLP) Active Core", "muted_ochre", "slate_blue", {"mode": "reovirus_double"}, ["rotavirus", "dlp"]),
        ("orthoreovirus_t13_turret", "Mammalian Orthoreovirus T=13 Turreted Core", "slate_blue", "sage_teal", {"mode": "reovirus_double"}, ["reovirus", "dsrna"]),
        ("bluetongue_orbivirus_t13", "Bluetongue Orbivirus T=13 Double-Shelled Capsid", "dusty_plum", "muted_ochre", {"mode": "reovirus_double"}, ["orbivirus", "arbovirus"]),
        ("cypovirus_polyhedrin_core", "Cypovirus Turreted dsRNA Core Particle", "sage_teal", "terracotta", {"mode": "reovirus_double"}, ["cypovirus", "dsrna"]),
        ("birnavirus_t13_single_shell", "Infectious Bursal Disease Birnavirus T=13 Capsid", "lab_graphite", "sage_teal", {"mode": "reovirus_double"}, ["birnavirus", "dsrna"]),
        ("colorado_tick_coltivirus", "Coltivirus 12-Segment Double-Shelled Virion", "terracotta", "dusty_plum", {"mode": "reovirus_double"}, ["coltivirus", "tick-borne"]),
        ("hpv16_t7d_l1_pentamer", "HPV-16 T=7d All-Pentamer L1 Capsid", "dusty_plum", "terracotta", {"mode": "t7_papova"}, ["papillomavirus", "l1-pentamer"]),
        ("hpv18_t7d_l2_minor_capsid", "HPV-18 T=7d Capsid with Internal L2 Minor Protein", "dusty_plum", "muted_ochre", {"mode": "t7_papova"}, ["hpv18", "l2"]),
        ("sv40_t7d_polyomavirus", "SV40 Polyomavirus T=7d 72-Pentamer Capsid", "slate_blue", "muted_ochre", {"mode": "t7_papova"}, ["polyomavirus", "sv40"]),
        ("bk_polyomavirus_t7d_virion", "BK Polyomavirus T=7d Urinary Pathogen Capsid", "sage_teal", "dusty_plum", {"mode": "t7_papova"}, ["bkv", "polyomavirus"]),
        ("jc_polyomavirus_t7d_cns", "JC Polyomavirus T=7d Neurotropic Capsid", "slate_blue", "terracotta", {"mode": "t7_papova"}, ["jcv", "pml"]),
        ("merkel_cell_polyomavirus", "Merkel Cell Polyomavirus T=7d Oncogenic Capsid", "terracotta", "lab_graphite", {"mode": "t7_papova"}, ["mcpv", "oncovirus"]),
        ("mimivirus_giant_stargate", "Mimivirus Giant Icosahedral Stargate & Fibril Halo", "sage_teal", "terracotta", {"mode": "giant_stargate"}, ["giant-virus", "ncldv", "stargate"]),
        ("asfv_multilayer_icosahedral", "African Swine Fever Virus Multi-Layer Capsid", "terracotta", "muted_ochre", {"mode": "giant_stargate"}, ["asfv", "asfarviridae"]),
        ("iridovirus_t147_capsid", "Iridovirus Large T=147 Paracrystalline Capsid", "slate_blue", "sage_teal", {"mode": "giant_stargate"}, ["iridovirus", "dsdna"]),
        ("phycodnavirus_pbcv1_spike", "Chlorella Virus PBCV-1 Spike-Vertex Capsid", "sage_teal", "dusty_plum", {"mode": "giant_stargate"}, ["phycodnavirus", "pbcv1"]),
    ]),

    # 3. Coronavirus Enveloped Spike-Trimer Virions (25)
    ("coronavirus_spike_trimer_virion", "Coronavirus & Nidovirus Virions", "viruses-microbes", ["coronavirus", "spike-trimer", "enveloped", "sarbecovirus"], ["GO:0019012", "NCIT:C26431"], [
        ("sarscov2_prefusion_closed", "SARS-CoV-2 Virion (All-Down Closed Spike Trimers)", "slate_blue", "terracotta", {"n_spikes": 12, "rbd_mask": 0}, ["sars-cov-2", "prefusion"]),
        ("sarscov2_one_rbd_up_virion", "SARS-CoV-2 Virion (1-RBD-Up Open Spike State)", "slate_blue", "muted_ochre", {"n_spikes": 12, "rbd_mask": 21}, ["rbd-up", "ace2-ready"]),
        ("sarscov2_two_rbd_up_virion", "SARS-CoV-2 Virion (2-RBD-Up Activated Spikes)", "terracotta", "slate_blue", {"n_spikes": 11, "rbd_mask": 45}, ["two-rbd-up", "s1-s2"]),
        ("sarscov2_omicron_rbd_shift", "Omicron Lineage Virion (Compact RBD Packing)", "dusty_plum", "terracotta", {"n_spikes": 13, "rbd_mask": 9}, ["omicron", "immune-evasion"]),
        ("sarscov1_2003_virion", "SARS-CoV-1 Classic Sarbecovirus Virion", "slate_blue", "sage_teal", {"n_spikes": 11, "rbd_mask": 17}, ["sars-cov-1", "sarbecovirus"]),
        ("mers_cov_dpp4_spike_virion", "MERS-CoV Merbecovirus Virion (DPP4-Tropic)", "muted_ochre", "terracotta", {"n_spikes": 10, "rbd_mask": 37}, ["mers-cov", "merbecovirus"]),
        ("hcov_oc43_he_spike_virion", "Seasonal HCoV-OC43 Virion with HE Esterase Spikes", "sage_teal", "muted_ochre", {"n_spikes": 10, "he_spikes": True}, ["embecovirus", "he-esterase"]),
        ("hcov_hku1_sialoglycan_virion", "Seasonal HCoV-HKU1 Virion with Dual S & HE Crown", "sage_teal", "slate_blue", {"n_spikes": 11, "he_spikes": True}, ["hku1", "sialic-acid"]),
        ("hcov_229e_alphacov_virion", "HCoV-229E Alphacoronavirus Virion (APN-Tropic)", "dusty_plum", "sage_teal", {"n_spikes": 10, "rbd_mask": 5}, ["alphacoronavirus", "229e"]),
        ("hcov_nl63_ace2_alphacov", "HCoV-NL63 Alphacoronavirus ACE2-Binding Virion", "slate_blue", "dusty_plum", {"n_spikes": 12, "rbd_mask": 11}, ["nl63", "ace2"]),
        ("bat_ratg13_sarbecovirus", "Bat Sarbecovirus Reservoir Virion", "lab_graphite", "sage_teal", {"n_spikes": 11, "rbd_mask": 3}, ["bat-reservoir", "zoonotic"]),
        ("bat_banal_sarbecovirus", "Southeast Asian Bat Sarbecovirus Virion", "lab_graphite", "muted_ochre", {"n_spikes": 12, "rbd_mask": 7}, ["bat-cov", "spillover"]),
        ("wiv1_sarbecovirus_virion", "Pre-Emergent WIV1-Like Sarbecovirus Virion", "terracotta", "lab_graphite", {"n_spikes": 10, "rbd_mask": 19}, ["pre-emergent", "sarbecovirus"]),
        ("pangolin_cov_gd_virion", "Pangolin-Associated Sarbecovirus Virion", "muted_ochre", "sage_teal", {"n_spikes": 11, "rbd_mask": 13}, ["pangolin-cov", "intermediate-host"]),
        ("mhv_betacov_model_virion", "Murine Hepatitis Virus (MHV) Model Betacoronavirus", "sage_teal", "terracotta", {"n_spikes": 10, "he_spikes": True}, ["mhv", "model-virus"]),
        ("pedv_swine_alphacov", "Porcine Epidemic Diarrhea Virus (PEDV) Virion", "terracotta", "muted_ochre", {"n_spikes": 12, "rbd_mask": 27}, ["pedv", "veterinary"]),
        ("ibv_avian_gammacov", "Avian Infectious Bronchitis Gammacoronavirus", "muted_ochre", "slate_blue", {"n_spikes": 11, "rbd_mask": 23}, ["gammacoronavirus", "avian"]),
        ("pdcov_deltacoronavirus", "Porcine Deltacoronavirus (PDCoV) Virion", "dusty_plum", "muted_ochre", {"n_spikes": 10, "rbd_mask": 31}, ["deltacoronavirus", "pdcov"]),
        ("cov_postfusion_s2_needle", "Coronavirus Virion with Postfusion S2 Spike Needles", "terracotta", "lab_graphite", {"n_spikes": 13, "stalk": 13.0, "head_r": 2.4}, ["postfusion", "s2-rod"]),
        ("cov_furin_cleaved_s1s2", "Furin-Cleaved Primed S1/S2 Coronavirus Virion", "terracotta", "dusty_plum", {"n_spikes": 12, "rbd_mask": 53}, ["furin-site", "primed"]),
        ("cov_m_e_pentamer_envelope", "Coronavirus M-Dimer & E-Viroporin Envelope Detail", "slate_blue", "lab_graphite", {"n_spikes": 9, "he_spikes": True}, ["m-protein", "viroporin"]),
        ("cov_rnp_beads_on_string", "Coronavirus Helical N-RNA Beads-on-a-String Core", "dusty_plum", "slate_blue", {"n_spikes": 10, "rbd_mask": 0}, ["nucleocapsid", "rnp"]),
        ("cov_glycan_shielded_virion", "Heavily N-Glycosylated Coronavirus Virion Crown", "sage_teal", "dusty_plum", {"n_spikes": 12, "he_spikes": True, "rbd_mask": 15}, ["glycan-shield", "n-glycan"]),
        ("torovirus_nidovirus_virion", "Torovirus Tubular-Core Nidovirus Virion", "lab_graphite", "terracotta", {"n_spikes": 10, "stalk": 9.0}, ["torovirus", "nidovirales"]),
        ("arterivirus_enveloped_virion", "Arterivirus Small Enveloped Nidovirus Virion", "muted_ochre", "dusty_plum", {"n_spikes": 9, "stalk": 8.0, "head_r": 3.0}, ["arterivirus", "nidovirales"]),
    ]),

    # 4. Pleomorphic, Flavivirus Herringbone, Arenavirus & Poxvirus Virions (25)
    ("pleomorphic_enveloped_virion", "Pleomorphic, Flavivirus & Poxvirus Virions", "viruses-microbes", ["enveloped", "flavivirus", "poxvirus", "paramyxovirus", "arenavirus"], ["GO:0019012", "NCIT:C14283"], [
        ("mpox_brick_mv_virion", "Mpox (Orthopoxvirus) Intracellular Mature Virion", "terracotta", "muted_ochre", {"mode": "poxvirus_brick"}, ["mpox", "orthopoxvirus", "brick"]),
        ("vaccinia_eev_enveloped_brick", "Vaccinia Extracellular Enveloped Brick Virion", "slate_blue", "terracotta", {"mode": "poxvirus_brick"}, ["vaccinia", "lateral-body"]),
        ("variola_dumbbell_core_virion", "Orthopoxvirus Biconcave Dumbbell Core Virion", "lab_graphite", "terracotta", {"mode": "poxvirus_brick"}, ["dumbbell-core", "poxvirus"]),
        ("molluscum_poxvirus_virion", "Molluscipoxvirus Ovoid Tubule-Coated Virion", "dusty_plum", "muted_ochre", {"mode": "poxvirus_brick"}, ["molluscipox", "poxvirus"]),
        ("orf_parapoxvirus_spiral", "Parapoxvirus Crisscross Surface-Tubule Virion", "sage_teal", "muted_ochre", {"mode": "poxvirus_brick"}, ["parapoxvirus", "zoonotic"]),
        ("dengue_e_herringbone_virion", "Dengue Virus Smooth E-Dimer Herringbone Virion", "terracotta", "slate_blue", {"mode": "flavivirus_herringbone"}, ["dengue", "flavivirus", "e-dimer"]),
        ("zika_thermostable_virion", "Zika Virus Compact Herringbone Envelope Virion", "sage_teal", "terracotta", {"mode": "flavivirus_herringbone"}, ["zika", "flavivirus"]),
        ("yellow_fever_17d_virion", "Yellow Fever Virus Smooth Flavivirus Virion", "muted_ochre", "slate_blue", {"mode": "flavivirus_herringbone"}, ["yellow-fever", "arbovirus"]),
        ("west_nile_flavivirus_virion", "West Nile Virus Neuroinvasive Flavivirus Virion", "slate_blue", "muted_ochre", {"mode": "flavivirus_herringbone"}, ["west-nile", "flavivirus"]),
        ("japanese_enceph_flavivirus", "Japanese Encephalitis Virus Herringbone Virion", "dusty_plum", "sage_teal", {"mode": "flavivirus_herringbone"}, ["jev", "flavivirus"]),
        ("tbev_tick_borne_flavivirus", "Tick-Borne Encephalitis Virus (TBEV) Virion", "sage_teal", "dusty_plum", {"mode": "flavivirus_herringbone"}, ["tbev", "tick-borne"]),
        ("hcv_lipoviroparticle_virion", "Hepatitis C Virus (HCV) Lipoviroparticle", "muted_ochre", "terracotta", {"mode": "flavivirus_herringbone"}, ["hcv", "hepacivirus"]),
        ("lassa_arenavirus_sandy", "Lassa Arenavirus Virion with Host Ribosomes", "terracotta", "muted_ochre", {"mode": "arenavirus_sandy"}, ["lassa", "arenavirus", "hemorrhagic"]),
        ("lcmv_arenavirus_ambisense", "LCMV Prototype Arenavirus (L & S RNA Rings)", "slate_blue", "dusty_plum", {"mode": "arenavirus_sandy"}, ["lcmv", "ambisense"]),
        ("junin_new_world_arenavirus", "Junin New-World Hemorrhagic Arenavirus Virion", "dusty_plum", "terracotta", {"mode": "arenavirus_sandy"}, ["junin", "arenavirus"]),
        ("machupo_arenavirus_virion", "Machupo Arenavirus Pleomorphic Virion", "muted_ochre", "slate_blue", {"mode": "arenavirus_sandy"}, ["machupo", "bsl4"]),
        ("nipah_henipavirus_pleomorphic", "Nipah Henipavirus Pleomorphic G/F-Spike Virion", "terracotta", "dusty_plum", {"mode": "pleomorphic"}, ["nipah", "paramyxovirus", "bsl4"]),
        ("hendra_henipavirus_virion", "Hendra Henipavirus Enveloped Virion", "dusty_plum", "slate_blue", {"mode": "pleomorphic"}, ["hendra", "henipavirus"]),
        ("measles_morbillivirus_virion", "Measles Morbillivirus H/F-Spike Pleomorphic Virion", "terracotta", "sage_teal", {"mode": "pleomorphic"}, ["measles", "paramyxovirus"]),
        ("rsv_pneumovirus_virion", "Respiratory Syncytial Virus (RSV) F/G Virion", "slate_blue", "terracotta", {"mode": "pleomorphic"}, ["rsv", "pneumovirus"]),
        ("hmpv_metapneumovirus_virion", "Human Metapneumovirus (hMPV) Pleomorphic Virion", "sage_teal", "slate_blue", {"mode": "pleomorphic"}, ["hmpv", "respiratory"]),
        ("crimean_congo_bunyavirus", "Crimean-Congo Hemorrhagic Fever Nairovirus Virion", "terracotta", "lab_graphite", {"mode": "pleomorphic"}, ["cchfv", "bunyavirus"]),
        ("rift_valley_phlebovirus", "Rift Valley Fever Phlebovirus Gn/Gc Virion", "muted_ochre", "sage_teal", {"mode": "pleomorphic"}, ["rvfv", "phlebovirus"]),
        ("hsv1_tegument_herpesvirus", "Herpes Simplex Virus 1 Enveloped Tegument Virion", "slate_blue", "dusty_plum", {"mode": "pleomorphic", "inner_icosa": True}, ["hsv1", "herpesvirus"]),
        ("hcmv_tegument_herpesvirus", "Human Cytomegalovirus (HCMV) Large Tegument Virion", "dusty_plum", "sage_teal", {"mode": "pleomorphic", "inner_icosa": True}, ["hcmv", "betaherpesvirus"]),
    ]),

    # 5. Bullet-Shaped Rhabdovirus Virions (25)
    ("rhabdovirus_bullet_virion", "Rhabdovirus Bullet Virions", "viruses-microbes", ["rhabdovirus", "bullet-virion", "lyssavirus", "vsv"], ["GO:0019012", "NCIT:C14283"], [
        ("rabies_lyssavirus_bullet", "Rabies Lyssavirus Classic Bullet Virion", "terracotta", "slate_blue", {"angle": -22.0}, ["rabies", "lyssavirus"]),
        ("vsv_indiana_bullet_virion", "Vesicular Stomatitis Virus (VSV-Indiana) Virion", "slate_blue", "sage_teal", {"angle": -14.0}, ["vsv", "vesiculovirus"]),
        ("vsv_pseudotyped_ebov_gp", "rVSV-ZEBOV Recombinant Vaccine Vector Virion", "sage_teal", "terracotta", {"angle": -8.0}, ["rvsv", "vaccine-vector"]),
        ("vsv_pseudotyped_sars_spike", "VSV-DeltaG Pseudotyped Neutralization Virion", "slate_blue", "muted_ochre", {"angle": 0.0}, ["pseudovirus", "vsv-dg"]),
        ("vsv_oncolytic_ifnb_vector", "Oncolytic VSV-IFNbeta Bullet Virotherapy Vector", "dusty_plum", "sage_teal", {"angle": 10.0}, ["oncolytic", "vsv"]),
        ("lyssavirus_lagos_bat_bullet", "Lagos Bat Lyssavirus Bullet Virion", "lab_graphite", "terracotta", {"angle": -30.0}, ["bat-lyssavirus", "zoonotic"]),
        ("lyssavirus_mokola_bullet", "Mokola Lyssavirus Phylogroup II Virion", "muted_ochre", "terracotta", {"angle": -18.0}, ["mokola", "lyssavirus"]),
        ("lyssavirus_duvenhage_bullet", "Duvenhage Lyssavirus Neurotropic Virion", "dusty_plum", "slate_blue", {"angle": -5.0}, ["duvenhage", "lyssavirus"]),
        ("australian_bat_lyssavirus", "Australian Bat Lyssavirus (ABLV) Bullet Virion", "sage_teal", "dusty_plum", {"angle": 6.0}, ["ablv", "lyssavirus"]),
        ("chandipura_vesiculovirus", "Chandipura Encephalitis Vesiculovirus Virion", "terracotta", "muted_ochre", {"angle": 16.0}, ["chandipura", "arbovirus"]),
        ("maraba_mg1_rhabdovirus", "Maraba MG1 Oncolytic Rhabdovirus Virion", "slate_blue", "terracotta", {"angle": 24.0}, ["maraba", "oncolytic"]),
        ("ihnv_novirhabdovirus_fish", "Infectious Hematopoietic Necrosis Novirhabdovirus", "sage_teal", "slate_blue", {"angle": -26.0}, ["novirhabdovirus", "aquatic"]),
        ("vhsv_fish_rhabdovirus", "Viral Hemorrhagic Septicemia Fish Rhabdovirus", "slate_blue", "lab_graphite", {"angle": -10.0}, ["vhsv", "rhabdovirus"]),
        ("ephemerovirus_bovine_cone", "Bovine Ephemeral Fever Conical Ephemerovirus", "muted_ochre", "sage_teal", {"angle": 4.0}, ["ephemerovirus", "veterinary"]),
        ("tibrovirus_bas_congo_bullet", "Bas-Congo Tibrovirus Hemorrhagic Bullet Virion", "terracotta", "dusty_plum", {"angle": 14.0}, ["tibrovirus", "rhabdovirus"]),
        ("rhabdo_helical_rnp_cutaway", "Rhabdovirus Tightly Coiled Helical N-RNA Core", "dusty_plum", "muted_ochre", {"angle": -16.0}, ["rnp-helix", "nucleoprotein"]),
        ("rhabdo_matrix_m_condense", "Rhabdovirus M-Protein Skeleton Bullet Assembly", "lab_graphite", "slate_blue", {"angle": -4.0}, ["matrix-protein", "assembly"]),
        ("rhabdo_g_trimer_prefusion", "Rhabdovirus Prefusion G-Glycoprotein Trimers", "sage_teal", "terracotta", {"angle": 8.0}, ["g-protein", "prefusion"]),
        ("rhabdo_low_ph_g_postfusion", "Rhabdovirus Endosomal Low-pH Activated Virion", "terracotta", "sage_teal", {"angle": 20.0}, ["low-ph", "fusion"]),
        ("rhabdo_defective_interfering", "Rhabdovirus Truncated Defective Interfering (DI) Particle", "muted_ochre", "lab_graphite", {"angle": -20.0}, ["di-particle", "truncated"]),
        ("rhabdo_retrograde_axonal", "Rabies Virion Retrograde Dynein Axonal Transport", "dusty_plum", "terracotta", {"angle": -6.0}, ["axonal-transport", "neuroinvasion"]),
        ("rhabdo_l_p_polymerase_core", "Rhabdovirus L-P Polymerase Complex in Bullet Core", "slate_blue", "muted_ochre", {"angle": 12.0}, ["l-polymerase", "phosphoprotein"]),
        ("cytorhabdovirus_plant_rod", "Plant Cytorhabdovirus Bacilliform Bullet Virion", "sage_teal", "muted_ochre", {"angle": -28.0}, ["cytorhabdovirus", "plant-virus"]),
        ("nucleorhabdovirus_plant", "Plant Nucleorhabdovirus Nuclear-Budding Virion", "sage_teal", "slate_blue", {"angle": 2.0}, ["nucleorhabdovirus", "plant-virus"]),
        ("sigma_virus_drosophila", "Drosophila Sigmavirus Model Rhabdovirus Virion", "lab_graphite", "dusty_plum", {"angle": 18.0}, ["sigmavirus", "drosophila"]),
    ]),

    # 6. Filamentous Filovirus Virions (Ebola, Marburg, Cuevavirus) (25)
    ("filovirus_filamentous_virion", "Filovirus Filamentous Virions", "viruses-microbes", ["filovirus", "ebola", "marburg", "filamentous", "bsl4"], ["GO:0019012", "NCIT:C14283"], [
        ("ebov_zaire_shepherds_crook", "Zaire Ebolavirus Classic Shepherd's Crook Virion", "terracotta", "slate_blue", {"shape": "crook"}, ["zaire-ebola", "bsl4"]),
        ("sudv_sudan_ebolavirus_crook", "Sudan Ebolavirus Filamentous Crook Virion", "terracotta", "muted_ochre", {"shape": "crook"}, ["sudan-ebola", "filovirus"]),
        ("bdbv_bundibugyo_ebolavirus", "Bundibugyo Ebolavirus Crook Filament Virion", "dusty_plum", "terracotta", {"shape": "crook"}, ["bundibugyo", "ebolavirus"]),
        ("tafv_tai_forest_ebolavirus", "Tai Forest Ebolavirus Filamentous Virion", "sage_teal", "terracotta", {"shape": "crook"}, ["tai-forest", "ebolavirus"]),
        ("restv_reston_ebolavirus", "Reston Ebolavirus Filamentous Virion", "lab_graphite", "muted_ochre", {"shape": "crook"}, ["reston", "ebolavirus"]),
        ("bombali_bat_ebolavirus", "Bombali Bat-Reservoir Ebolavirus Virion", "slate_blue", "terracotta", {"shape": "crook"}, ["bombali", "bat-reservoir"]),
        ("marv_marburg_u_bend_virion", "Marburg Virus Classic U-Shaped Torus Virion", "terracotta", "dusty_plum", {"shape": "u_bend"}, ["marburg", "bsl4"]),
        ("ravv_ravn_marburgvirus", "Ravn Marburgvirus U-Bend Filamentous Virion", "dusty_plum", "muted_ochre", {"shape": "u_bend"}, ["ravn", "marburgvirus"]),
        ("llov_lloviu_cuevavirus", "Lloviu Cuevavirus European Bat Filovirus", "slate_blue", "sage_teal", {"shape": "u_bend"}, ["cuevavirus", "lloviu"]),
        ("mlav_mengla_dianlovirus", "Mengla Dianlovirus Rousettus Bat Filovirus", "sage_teal", "muted_ochre", {"shape": "u_bend"}, ["dianlovirus", "bat-filovirus"]),
        ("filo_u_shaped_gp_chalice", "Filovirus U-Bend Virion with Trimeric GP1,2 Chalices", "muted_ochre", "terracotta", {"shape": "u_bend"}, ["gp1-gp2", "chalice"]),
        ("filo_vp40_matrix_hexamer", "Filovirus VP40 Matrix Filamentous Shell", "lab_graphite", "slate_blue", {"shape": "u_bend"}, ["vp40", "matrix"]),
        ("ebov_figure6_coiled_virion", "Ebolavirus Figure-6 Looped Filamentous Virion", "terracotta", "sage_teal", {"shape": "loop6"}, ["figure-6", "pleomorphic"]),
        ("marv_toroid_loop_virion", "Marburg Virus Circularized Toroid Loop Virion", "dusty_plum", "slate_blue", {"shape": "loop6"}, ["toroid", "marburg"]),
        ("filo_polyploid_long_loop6", "Polyploid Multi-Genome Filovirus Figure-6 Virion", "slate_blue", "muted_ochre", {"shape": "loop6"}, ["polyploid", "filovirus"]),
        ("filo_cathepsin_cleaved_gp", "Cathepsin-Cleaved NPC1-Ready Filovirus Virion", "muted_ochre", "dusty_plum", {"shape": "loop6"}, ["cathepsin", "npc1"]),
        ("filo_mucin_glycan_cap_loop", "Filovirus Mucin-Like Glycan-Cap Shielded Virion", "sage_teal", "terracotta", {"shape": "loop6"}, ["mucin-domain", "glycan-cap"]),
        ("filo_vp35_vp24_rnp_loop", "Filovirus Helical NP-VP35-VP24 Nucleocapsid Loop", "lab_graphite", "terracotta", {"shape": "loop6"}, ["vp35", "vp24", "rnp"]),
        ("filo_sinuous_wave_filament", "Sinuous S-Wave Extended Filovirus Virion", "terracotta", "slate_blue", {"shape": "sinuous"}, ["filamentous", "ebola"]),
        ("filo_macropinocytosis_rod", "Filovirus Filament Entering via Macropinocytosis", "slate_blue", "sage_teal", {"shape": "sinuous"}, ["macropinocytosis", "entry"]),
        ("filo_tim1_ps_apop_mimicry", "Phosphatidylserine-Rich Filovirus Apoptotic Mimicry", "muted_ochre", "terracotta", {"shape": "sinuous"}, ["tim1", "apoptotic-mimicry"]),
        ("filo_vlp_vp40_gp_vaccine", "Filamentous VP40+GP Virus-Like Particle (VLP)", "sage_teal", "slate_blue", {"shape": "sinuous"}, ["vlp", "filovirus-vaccine"]),
        ("filo_branched_budding_rod", "Nascent Filovirus Filament Budding from Filopodia", "dusty_plum", "terracotta", {"shape": "sinuous"}, ["budding", "filopodia"]),
        ("striavirus_fish_filovirus", "Striavirus Aquatic Fish-Associated Filovirus", "slate_blue", "lab_graphite", {"shape": "sinuous"}, ["striavirus", "evolution"]),
        ("thamnovirus_deep_filovirus", "Thamnovirus Deep-Branching Filovirus Filament", "sage_teal", "lab_graphite", {"shape": "sinuous"}, ["thamnovirus", "filoviridae"]),
    ]),

    # 7. Segmented Influenza Ribonucleoprotein Virions (7+1 vRNPs) (25)
    ("influenza_segmented_rnp", "Influenza & Orthomyxovirus Virions", "viruses-microbes", ["influenza", "orthomyxovirus", "segmented-rna", "vrnp"], ["GO:0019012", "NCIT:C14226"], [
        ("iav_h1n1_pdm09_virion", "Influenza A (H1N1) 8-Segment Spherical Virion", "slate_blue", "terracotta", {"n_seg": 8}, ["h1n1", "ha", "na"]),
        ("iav_h3n2_seasonal_virion", "Influenza A (H3N2) Seasonal Spherical Virion", "sage_teal", "terracotta", {"n_seg": 8}, ["h3n2", "seasonal"]),
        ("iav_h5n1_clade2344b_avian", "Avian Influenza A (H5N1) Clade 2.3.4.4b Virion", "terracotta", "muted_ochre", {"n_seg": 8}, ["h5n1", "hpai", "pandemic-risk"]),
        ("iav_h7n9_zoonotic_virion", "Zoonotic Influenza A (H7N9) 8-Segment Virion", "terracotta", "dusty_plum", {"n_seg": 8}, ["h7n9", "avian"]),
        ("iav_h9n2_poultry_reservoir", "Influenza A (H9N2) Internal-Gene Donor Virion", "muted_ochre", "slate_blue", {"n_seg": 8}, ["h9n2", "reservoir"]),
        ("iav_h2n2_1957_pandemic", "Influenza A (H2N2) Historical Pandemic Virion", "dusty_plum", "slate_blue", {"n_seg": 8}, ["h2n2", "pandemic"]),
        ("iav_h1n1_1918_reconstructed", "Influenza A (1918 H1N1) Virion Morphology", "lab_graphite", "terracotta", {"n_seg": 8}, ["1918-flu", "h1n1"]),
        ("ibv_victoria_8seg_virion", "Influenza B (Victoria Lineage) 8-Segment Virion", "slate_blue", "sage_teal", {"n_seg": 8}, ["influenza-b", "victoria"]),
        ("ibv_yamagata_8seg_virion", "Influenza B (Yamagata Lineage) Virion", "dusty_plum", "sage_teal", {"n_seg": 8}, ["influenza-b", "yamagata"]),
        ("icv_7seg_hef_virion", "Influenza C Virus 7-Segment HEF-Glycoprotein Virion", "muted_ochre", "sage_teal", {"n_seg": 7}, ["influenza-c", "hef", "7-segments"]),
        ("idv_bovine_7seg_virion", "Influenza D Bovine/Swine 7-Segment Virion", "sage_teal", "muted_ochre", {"n_seg": 7}, ["influenza-d", "bovine"]),
        ("thogotovirus_6seg_tick", "Thogotovirus 6-Segment Tick-Borne Orthomyxovirus", "lab_graphite", "muted_ochre", {"n_seg": 6}, ["thogotovirus", "6-segments"]),
        ("iav_7plus1_vrnp_cross_section", "Influenza 7+1 Concentric vRNP Packaging Cross-Section", "slate_blue", "terracotta", {"n_seg": 8, "top_view_7plus1": True}, ["7-plus-1", "packaging-signal"]),
        ("iav_7plus1_pb2_pb1_pa_core", "Influenza 7+1 Polymerase-Capped vRNP Bundle", "sage_teal", "muted_ochre", {"n_seg": 8, "top_view_7plus1": True}, ["vrnp-bundle", "polymerase"]),
        ("iav_7plus1_intersegment_rna", "Influenza 7+1 Inter-Segment RNA Kissing-Loop Bundle", "dusty_plum", "terracotta", {"n_seg": 8, "top_view_7plus1": True}, ["rna-rna", "packaging"]),
        ("ibv_7plus1_vrnp_cross_section", "Influenza B 7+1 Segmented vRNP Transverse Section", "slate_blue", "dusty_plum", {"n_seg": 8, "top_view_7plus1": True}, ["influenza-b", "cross-section"]),
        ("icv_6plus1_vrnp_cross_section", "Influenza C 6+1 Seven-Segment vRNP Cross-Section", "muted_ochre", "slate_blue", {"n_seg": 7, "top_view_7plus1": True}, ["6-plus-1", "influenza-c"]),
        ("iav_m2_proton_channel_virion", "Influenza Virion Highlighting M2 Proton-Channel Acidification", "terracotta", "slate_blue", {"n_seg": 8, "top_view_7plus1": True}, ["m2-channel", "uncoating"]),
        ("iav_filamentous_clinical", "Filamentous Clinical-Isolate Influenza A Virion", "slate_blue", "terracotta", {"n_seg": 8, "filamentous": True}, ["filamentous-flu", "clinical"]),
        ("iav_filamentous_m1_helix", "Filamentous Influenza M1 Helical Matrix Cylinder", "sage_teal", "muted_ochre", {"n_seg": 8, "filamentous": True}, ["m1-matrix", "filamentous"]),
        ("iav_filamentous_polarized_rnp", "Filamentous Influenza Polarized Leading-Tip 8-vRNP", "dusty_plum", "terracotta", {"n_seg": 8, "filamentous": True}, ["polarized-rnp", "filamentous"]),
        ("iav_filamentous_na_tail_cluster", "Filamentous Influenza NA-Clustered Scission Pole", "terracotta", "sage_teal", {"n_seg": 8, "filamentous": True}, ["neuraminidase", "egress"]),
        ("iav_filamentous_mucus_penetr", "Filamentous Influenza Airway-Mucus Penetrating Virion", "muted_ochre", "slate_blue", {"n_seg": 8, "filamentous": True}, ["mucus", "respiratory"]),
        ("iav_swine_h1n1_eurasian", "Eurasian Avian-Like Swine H1N1 Virion", "lab_graphite", "terracotta", {"n_seg": 8}, ["swine-flu", "mixing-vessel"]),
        ("iav_bat_h17n10_mhc2_virion", "Bat Influenza A (H17N10) MHC-II-Tropic Virion", "dusty_plum", "lab_graphite", {"n_seg": 8}, ["bat-flu", "h17n10"]),
    ]),

    # 8. Lentivirus / Retrovirus Conical Capsid Virions (25)
    ("lentivirus_retrovirus_virion", "Lentivirus & Retrovirus Virions", "viruses-microbes", ["retrovirus", "lentivirus", "hiv", "conical-capsid"], ["GO:0019012", "NCIT:C14219"], [
        ("hiv1_mature_conical_virion", "Mature HIV-1 Lentivirus Virion (Conical p24 Capsid)", "terracotta", "slate_blue", {"mature": True, "n_env": 9}, ["hiv-1", "p24-capsid"]),
        ("hiv1_immature_gag_ring", "Immature HIV-1 Virion (Uncleaved Radial Gag Lattice)", "slate_blue", "muted_ochre", {"mature": False, "n_env": 9}, ["immature-gag", "protease"]),
        ("hiv2_lentivirus_virion", "HIV-2 Lentivirus Virion with Vpx-Loaded Core", "dusty_plum", "terracotta", {"mature": True, "n_env": 10}, ["hiv-2", "vpx"]),
        ("siv_mac239_lentivirus", "Simian Immunodeficiency Virus (SIV) Mature Virion", "muted_ochre", "slate_blue", {"mature": True, "n_env": 10}, ["siv", "primate"]),
        ("fiv_feline_lentivirus", "Feline Immunodeficiency Virus (FIV) Conical Virion", "sage_teal", "muted_ochre", {"mature": True, "n_env": 8}, ["fiv", "lentivirus"]),
        ("eiav_equine_lentivirus", "Equine Infectious Anemia Virus (EIAV) Virion", "lab_graphite", "terracotta", {"mature": True, "n_env": 9}, ["eiav", "lentivirus"]),
        ("vsvg_lentiviral_vector", "VSV-G Pseudotyped 3rd-Gen Lentiviral Gene Vector", "sage_teal", "slate_blue", {"mature": True, "n_env": 11}, ["lentivector", "gene-therapy"]),
        ("self_inactivating_sin_lenti", "Self-Inactivating (SIN) Lentiviral Vector Virion", "slate_blue", "sage_teal", {"mature": True, "n_env": 10}, ["sin-vector", "biosafety"]),
        ("integrase_deficient_idlv", "Integrase-Deficient Lentiviral Vector (IDLV) Virion", "dusty_plum", "sage_teal", {"mature": True, "n_env": 9}, ["idlv", "episomal"]),
        ("htlv1_deltaretrovirus", "HTLV-1 Deltaretrovirus Mature Virion", "terracotta", "dusty_plum", {"mature": True, "n_env": 11}, ["htlv-1", "deltaretrovirus"]),
        ("mlv_gammaretrovirus_virion", "Murine Leukemia Gammaretrovirus (MLV) Virion", "slate_blue", "muted_ochre", {"mature": True, "n_env": 10}, ["mlv", "gammaretrovirus"]),
        ("mmtv_betaretrovirus_virion", "Mouse Mammary Tumor Betaretrovirus Virion", "muted_ochre", "dusty_plum", {"mature": True, "n_env": 11}, ["mmtv", "betaretrovirus"]),
        ("rsv_alpharetrovirus_src", "Rous Sarcoma Alpharetrovirus Virion", "terracotta", "sage_teal", {"mature": True, "n_env": 10}, ["alpharetrovirus", "oncogene"]),
        ("foamy_spumavirus_dsdna", "Spumavirus (Foamy Virus) Reverse-Transcribed Virion", "sage_teal", "dusty_plum", {"mature": False, "n_env": 12}, ["spumavirus", "foamy-virus"]),
        ("hiv_ip6_stabilized_capsid", "IP6-Stabilized HIV-1 Fullerene CA Hexamer Core", "slate_blue", "terracotta", {"mature": True, "n_env": 8}, ["ip6", "fullerene-cone"]),
        ("hiv_cypa_coated_capsid", "Cyclophilin-A Coated HIV-1 Capsid Entering Cytosol", "sage_teal", "terracotta", {"mature": True, "n_env": 7}, ["cypa", "nuclear-import"]),
        ("hiv_diploid_rna_dimer_core", "Retrovirus Diploid (+)ssRNA Kissing-Loop Dimer Core", "dusty_plum", "muted_ochre", {"mature": True, "n_env": 8}, ["diploid-rna", "psi-signal"]),
        ("hiv_protease_maturation_mid", "HIV-1 Mid-Maturation Conical Core Condensation", "muted_ochre", "terracotta", {"mature": False, "n_env": 9}, ["maturation", "bevirimat"]),
        ("hiv_gag_pol_frameshift_core", "Immature Retrovirus Gag/Gag-Pol 20:1 Stoichiometry", "lab_graphite", "slate_blue", {"mature": False, "n_env": 10}, ["gag-pol", "frameshift"]),
        ("hiv_nef_env_incorporation", "HIV-1 High-Env Transmitted/Founder Virion", "terracotta", "muted_ochre", {"mature": True, "n_env": 12}, ["transmitted-founder", "env"]),
        ("hiv_rt_in_pr_enzyme_core", "Lentivirus Core Packaging RT, Integrase & Protease", "slate_blue", "dusty_plum", {"mature": True, "n_env": 9}, ["rt", "integrase", "protease"]),
        ("hiv_apobec3g_packaged_virion", "Vif-Deficient HIV-1 Packaging Host APOBEC3G", "dusty_plum", "sage_teal", {"mature": True, "n_env": 8}, ["apobec3g", "restriction"]),
        ("herv_k_endogenous_particle", "Endogenous Retrovirus HERV-K Virus-Like Particle", "lab_graphite", "dusty_plum", {"mature": False, "n_env": 10}, ["herv-k", "endogenous"]),
        ("vlp_gag_cas9_rnp_delivery", "Engineered Gag-VLP Delivering CRISPR-Cas9 RNP", "sage_teal", "muted_ochre", {"mature": False, "n_env": 11}, ["evlp", "cas9-delivery"]),
        ("hiv_nuclear_pore_intact_cone", "Intact HIV-1 Conical Capsid Transiting Nuclear Pore", "slate_blue", "terracotta", {"mature": True, "n_env": 7}, ["npc", "cpsf6"]),
    ]),

    # 9. Myovirus Contractile-Tail Bacteriophages (25)
    ("myovirus_contractile_phage", "Myovirus Contractile Bacteriophages", "viruses-microbes", ["bacteriophage", "myovirus", "t4-phage", "contractile-tail"], ["GO:0019012", "NCIT:C14189"], [
        ("phage_t4_extended_virion", "Bacteriophage T4 Extended Contractile-Tail Virion", "slate_blue", "sage_teal", {"contracted": False, "prolate": True}, ["t4", "prolate-head"]),
        ("phage_t4_contracted_inject", "Bacteriophage T4 Contracted Sheath & DNA Injection", "terracotta", "slate_blue", {"contracted": True, "prolate": True}, ["sheath-contraction", "injection"]),
        ("phage_t2_myovirus_extended", "Bacteriophage T2 Classic Hershey-Chase Myovirus", "slate_blue", "muted_ochre", {"contracted": False, "prolate": True}, ["t2", "hershey-chase"]),
        ("phage_t6_myovirus_extended", "Bacteriophage T6 Outer-Membrane Tsx-Binding Phage", "sage_teal", "slate_blue", {"contracted": False, "prolate": True}, ["t6", "tsx-receptor"]),
        ("phage_p1_transducing_myo", "Bacteriophage P1 Generalized Transducing Myovirus", "dusty_plum", "sage_teal", {"contracted": False, "prolate": False}, ["p1-phage", "transduction"]),
        ("phage_p1_contracted_inject", "Bacteriophage P1 Contracted Cre-Lox Delivery State", "dusty_plum", "terracotta", {"contracted": True, "prolate": False}, ["p1-phage", "cre-lox"]),
        ("phage_mu_transposable_myo", "Bacteriophage Mu Transposable Myovirus", "muted_ochre", "slate_blue", {"contracted": False, "prolate": False}, ["mu-phage", "transposase"]),
        ("phage_mu_contracted_spike", "Bacteriophage Mu Contracted Piercing State", "muted_ochre", "terracotta", {"contracted": True, "prolate": False}, ["mu-phage", "injection"]),
        ("phage_spo1_grampos_myo", "Bacillus Phage SPO1 Gram-Positive Myovirus", "sage_teal", "muted_ochre", {"contracted": False, "prolate": False}, ["spo1", "bacillus"]),
        ("phage_k_staph_therapeutic", "Staphylococcus Phage K Therapeutic Myovirus", "terracotta", "sage_teal", {"contracted": False, "prolate": False}, ["phage-therapy", "mrsa"]),
        ("phage_k_contracted_lysis", "Staphylococcus Phage K Contracted Piercing State", "terracotta", "muted_ochre", {"contracted": True, "prolate": False}, ["phage-therapy", "injection"]),
        ("phage_pak_p1_pseudomonas", "Pseudomonas Anti-Biofilm Therapeutic Myovirus", "sage_teal", "terracotta", {"contracted": False, "prolate": False}, ["pseudomonas", "biofilm"]),
        ("phage_phi_kz_jumbo_myo", "Jumbo Phage PhiKZ Nucleus-Forming Myovirus", "dusty_plum", "muted_ochre", {"contracted": False, "prolate": False}, ["jumbo-phage", "phage-nucleus"]),
        ("phage_phi_kz_contracted", "Jumbo Phage PhiKZ Contracted Tail Injection", "dusty_plum", "slate_blue", {"contracted": True, "prolate": False}, ["jumbo-phage", "injection"]),
        ("phage_t4_baseplate_dome", "T4 Baseplate Dome-to-Star Conformational Trigger", "slate_blue", "terracotta", {"contracted": True, "prolate": True}, ["baseplate", "gp5-lysozyme"]),
        ("phage_t4_fibritin_whiskers", "T4 Collar & Fibritin Whisker Environment Sensor", "lab_graphite", "sage_teal", {"contracted": False, "prolate": True}, ["fibritin", "collar"]),
        ("phage_t4_hoc_soc_display", "Engineered T4 Hoc/Soc Capsid Antigen-Display Phage", "sage_teal", "dusty_plum", {"contracted": False, "prolate": True}, ["phage-display", "vaccine"]),
        ("phage_cyanomyovirus_s_pm2", "Marine Cyanomyovirus Photosystem-Encoding Phage", "sage_teal", "slate_blue", {"contracted": False, "prolate": False}, ["cyanophage", "marine"]),
        ("phage_rb49_pseudo_t_even", "Pseudo-T-Even Myovirus RB49 Virion", "slate_blue", "lab_graphite", {"contracted": False, "prolate": True}, ["rb49", "myovirus"]),
        ("phage_felix_o1_salmonella", "Salmonella Diagnostic Myovirus Felix O1", "muted_ochre", "sage_teal", {"contracted": False, "prolate": False}, ["salmonella", "diagnostic"]),
        ("phage_pb1_lps_myovirus", "LPS-Binding Pseudomonas PB1-Like Myovirus", "slate_blue", "terracotta", {"contracted": True, "prolate": False}, ["lps-binding", "pb1"]),
        ("phage_t4_empty_ghost_shell", "Post-Injection Empty T4 Capsid Ghost Particle", "lab_graphite", "terracotta", {"contracted": True, "prolate": True}, ["phage-ghost", "post-injection"]),
        ("phage_pyocin_r_type_tail", "R-Type Tailocin Bacteriocin Contractile Sheath", "terracotta", "lab_graphite", {"contracted": True, "prolate": False}, ["tailocin", "pyocin"]),
        ("phage_t6ss_contractile_homolog", "Myovirus Tail Homology to Bacterial T6SS", "muted_ochre", "dusty_plum", {"contracted": True, "prolate": True}, ["t6ss", "evolution"]),
        ("phage_myo_cocktail_variant", "Broad-Host-Range Engineered Tail-Fiber Myovirus", "sage_teal", "terracotta", {"contracted": False, "prolate": True}, ["engineered-phage", "tail-fiber"]),
    ]),

    # 10. Siphovirus, Podovirus & Filamentous M13 Bacteriophages (25)
    ("siphovirus_podovirus_filament_phage", "Siphovirus, Podovirus & Filamentous Phages", "viruses-microbes", ["bacteriophage", "siphovirus", "podovirus", "m13-phage"], ["GO:0019012", "NCIT:C14189"], [
        ("phage_lambda_siphovirus", "Bacteriophage Lambda Flexible-Tail Siphovirus", "slate_blue", "sage_teal", {"morph": "siphovirus"}, ["lambda-phage", "temperate"]),
        ("phage_t5_long_siphovirus", "Bacteriophage T5 FhuA-Binding Long Siphovirus", "sage_teal", "muted_ochre", {"morph": "siphovirus"}, ["t5-phage", "fhua"]),
        ("phage_hk97_chainmail_sipho", "Bacteriophage HK97 Chainmail-Capsid Siphovirus", "dusty_plum", "slate_blue", {"morph": "siphovirus"}, ["hk97-fold", "chainmail"]),
        ("phage_spp1_bacillus_sipho", "Bacillus Phage SPP1 Portal-Gate Siphovirus", "muted_ochre", "slate_blue", {"morph": "siphovirus"}, ["spp1", "portal"]),
        ("phage_mycobacteriophage_l5", "Mycobacteriophage L5 Therapeutic Siphovirus", "terracotta", "sage_teal", {"morph": "siphovirus"}, ["mycobacteriophage", "tb"]),
        ("phage_lactococcus_tp901", "Lactococcus Dairy Siphovirus TP901-1 Baseplate", "sage_teal", "dusty_plum", {"morph": "siphovirus"}, ["lactococcus", "siphovirus"]),
        ("phage_chi_flagellotropic", "Flagellotropic Phage Chi Wrapping Bacterial Flagellum", "slate_blue", "terracotta", {"morph": "siphovirus"}, ["flagellotropic", "chi-phage"]),
        ("phage_d29_mycobacterial", "Lytic Mycobacteriophage D29 Siphovirus", "terracotta", "muted_ochre", {"morph": "siphovirus"}, ["d29", "phage-therapy"]),
        ("phage_crassphage_gut_sipho", "Gut Microbiome crAssphage-Like Siphovirus", "dusty_plum", "sage_teal", {"morph": "siphovirus"}, ["crassphage", "virome"]),
        ("phage_t7_podovirus_stubby", "Bacteriophage T7 Short-Tail Podovirus", "slate_blue", "terracotta", {"morph": "podovirus"}, ["t7-phage", "podovirus"]),
        ("phage_t3_podovirus_virion", "Bacteriophage T3 RNA-Polymerase Podovirus", "sage_teal", "slate_blue", {"morph": "podovirus"}, ["t3-phage", "podovirus"]),
        ("phage_p22_salmonella_podo", "Salmonella Phage P22 Tailspike-Endorhamnosidase Podovirus", "terracotta", "muted_ochre", {"morph": "podovirus"}, ["p22", "tailspike"]),
        ("phage_phi29_packaging_motor", "Bacillus Phage Phi29 ATPase Packaging-Motor Podovirus", "muted_ochre", "slate_blue", {"morph": "podovirus"}, ["phi29", "dna-motor"]),
        ("phage_n4_virion_rnap_podo", "Bacteriophage N4 Virion-Encapsidated RNAP Podovirus", "dusty_plum", "terracotta", {"morph": "podovirus"}, ["n4-phage", "podovirus"]),
        ("phage_k1f_capsular_podo", "E. coli K1-Capsule Degrading Endosialidase Podovirus", "sage_teal", "terracotta", {"morph": "podovirus"}, ["k1f", "depolymerase"]),
        ("phage_lu11_sp6_podovirus", "SP6-Like Therapeutic Podovirus Virion", "slate_blue", "muted_ochre", {"morph": "podovirus"}, ["sp6", "podovirus"]),
        ("phage_cyanopodovirus_p_ssp7", "Marine Prochlorococcus Cyanopodovirus P-SSP7", "sage_teal", "dusty_plum", {"morph": "podovirus"}, ["cyanopodovirus", "marine"]),
        ("phage_m13_filamentous_inovir", "M13 Filamentous Inovirus (pVIII Coat & pIII Tip)", "slate_blue", "terracotta", {"morph": "filamentous"}, ["m13", "inovirus", "ssdna"]),
        ("phage_m13_antibody_display", "M13 Phage-Display scFv Antibody Library Particle", "sage_teal", "terracotta", {"morph": "filamentous"}, ["phage-display", "scfv"]),
        ("phage_m13_peptide_panning", "M13 Random Peptide Biopanning Filamentous Phage", "dusty_plum", "muted_ochre", {"morph": "filamentous"}, ["biopanning", "peptide"]),
        ("phage_fd_f_pilus_binding", "Filamentous Phage fd Binding Bacterial F-Pilus", "muted_ochre", "slate_blue", {"morph": "filamentous"}, ["fd-phage", "f-pilus"]),
        ("phage_f1_phagemid_helper", "Filamentous f1 Phagemid Helper-Rescued Virion", "lab_graphite", "sage_teal", {"morph": "filamentous"}, ["f1", "phagemid"]),
        ("phage_ctx_cholera_inovirus", "Vibrio Cholerae CTXphi Toxin-Encoding Filamentous Phage", "terracotta", "dusty_plum", {"morph": "filamentous"}, ["ctxphi", "virulence"]),
        ("phage_pf4_pseudomonas_biofilm", "Pseudomonas Pf4 Liquid-Crystalline Biofilm Inovirus", "sage_teal", "slate_blue", {"morph": "filamentous"}, ["pf4", "biofilm"]),
        ("phage_m13_nanowire_scaffold", "M13 Genetically Engineered Bionanomaterial Filament", "slate_blue", "dusty_plum", {"morph": "filamentous"}, ["nanowire", "bionanomaterial"]),
    ]),

    # 11. Phage Lytic & Lysogenic Cycles on Bacterial Host (25)
    ("phage_lytic_lysogenic_cycle", "Bacteriophage Lifecycles & Host Defense", "viruses-microbes", ["lytic-cycle", "lysogeny", "prophage", "phage-host"], ["GO:0019076", "GO:0030069"], [
        ("phage_adsorption_receptor", "Phage Reversible & Irreversible Receptor Adsorption", "slate_blue", "terracotta", {"stage": "inject"}, ["adsorption", "omp"]),
        ("phage_genome_injection_pore", "Phage Genome Translocation Across Cell Envelope", "sage_teal", "terracotta", {"stage": "inject"}, ["dna-injection", "translocation"]),
        ("phage_early_gene_takeover", "Phage Immediate-Early Host RNAP Hijacking", "slate_blue", "muted_ochre", {"stage": "inject"}, ["host-takeover", "transcription"]),
        ("phage_rolling_circle_concat", "Phage Rolling-Circle Concatemeric DNA Replication", "dusty_plum", "slate_blue", {"stage": "inject"}, ["rolling-circle", "concatemer"]),
        ("phage_headful_pac_packaging", "Phage Terminase Headful DNA Packaging into Procapsid", "muted_ochre", "sage_teal", {"stage": "inject"}, ["terminase", "procapsid"]),
        ("phage_cos_site_cohesive_pack", "Lambda Phage cos-Site Cohesive-End Packaging", "slate_blue", "dusty_plum", {"stage": "inject"}, ["cos-site", "lambda"]),
        ("phage_superinfection_exclus", "Prophage Superinfection Exclusion (Sie) Blockade", "lab_graphite", "terracotta", {"stage": "inject"}, ["superinfection-exclusion", "defense"]),
        ("phage_rm_restriction_cleave", "Host Restriction-Modification Cleaving Injected Phage DNA", "terracotta", "slate_blue", {"stage": "inject"}, ["restriction-enzyme", "defense"]),
        ("phage_crispr_cas_spacer_acq", "CRISPR-Cas Spacer Acquisition from Injected Phage DNA", "sage_teal", "terracotta", {"stage": "inject"}, ["crispr", "adaptive-immunity"]),
        ("phage_anti_crispr_acr_evade", "Phage Anti-CRISPR (Acr) Inhibiting Host Cas Complex", "dusty_plum", "terracotta", {"stage": "inject"}, ["anti-crispr", "arms-race"]),
        ("phage_lysogenic_prophage_int", "Lambda Integrase attP x attB Prophage Integration", "slate_blue", "sage_teal", {"stage": "lysogenic_prophage"}, ["integrase", "prophage"]),
        ("phage_ci_repressor_maintain", "cI Repressor Dimer Maintaining Lysogenic Immunity", "sage_teal", "slate_blue", {"stage": "lysogenic_prophage"}, ["ci-repressor", "lysogeny"]),
        ("phage_cro_lytic_switch", "cI vs Cro Bistable Genetic Switch Decision", "terracotta", "slate_blue", {"stage": "lysogenic_prophage"}, ["bistable-switch", "cro"]),
        ("phage_sos_reca_induction", "DNA-Damage RecA SOS Cleavage Triggering Prophage Induction", "terracotta", "muted_ochre", {"stage": "lysogenic_prophage"}, ["sos-response", "induction"]),
        ("phage_lysogenic_conversion", "Prophage Lysogenic Conversion Expressing Exotoxin", "dusty_plum", "terracotta", {"stage": "lysogenic_prophage"}, ["lysogenic-conversion", "virulence"]),
        ("phage_specialized_transduct", "Imprecise Prophage Excision Specialized Transduction", "muted_ochre", "slate_blue", {"stage": "lysogenic_prophage"}, ["transduction", "excision"]),
        ("phage_pseudolysogeny_starve", "Nutrient-Starved Pseudolysogeny Episomal Phage State", "lab_graphite", "muted_ochre", {"stage": "lysogenic_prophage"}, ["pseudolysogeny", "dormancy"]),
        ("phage_arbitrium_quorum_comm", "Phage Arbitrium Peptide Quorum-Sensing Lysogeny", "sage_teal", "dusty_plum", {"stage": "lysogenic_prophage"}, ["arbitrium", "quorum-sensing"]),
        ("phage_holin_membrane_lesion", "Phage Holin Pinholin Inner-Membrane Depolarization", "terracotta", "slate_blue", {"stage": "lysis_burst"}, ["holin", "lysis"]),
        ("phage_endolysin_pg_cleave", "Phage Endolysin Peptidoglycan Mesh Hydrolysis", "terracotta", "muted_ochre", {"stage": "lysis_burst"}, ["endolysin", "peptidoglycan"]),
        ("phage_spanin_om_fusion", "Phage Spanin Outer-Membrane Lytic Disruption", "dusty_plum", "terracotta", {"stage": "lysis_burst"}, ["spanin", "gram-negative"]),
        ("phage_lytic_burst_progeny", "Complete Lytic Burst Releasing Progeny Bacteriophages", "slate_blue", "terracotta", {"stage": "lysis_burst"}, ["burst-size", "lytic"]),
        ("phage_abortive_infection_abi", "Host Abortive Infection (Abi) Altruistic Cell Suicide", "lab_graphite", "terracotta", {"stage": "lysis_burst"}, ["abortive-infection", "abi"]),
        ("phage_cbass_cyclic_oligo_abi", "CBASS Cyclic-Oligonucleotide Antiphage Lysis Defense", "sage_teal", "terracotta", {"stage": "lysis_burst"}, ["cbass", "antiphage"]),
        ("phage_chronic_non_lytic_ext", "Filamentous Phage Chronic Non-Lytic Extrusion Cycle", "muted_ochre", "sage_teal", {"stage": "lysis_burst"}, ["chronic-release", "inovirus"]),
    ]),

    # 12. Viroids, Satellite Viruses & Prion Amyloid Fibrils (25)
    ("viroid_prion_subviral", "Subviral Agents, Viroids & Prions", "viruses-microbes", ["viroid", "prion", "satellite-virus", "hdv"], ["GO:0019012", "NCIT:C14283"], [
        ("pstvd_rod_viroid_rna", "Potato Spindle Tuber Viroid (PSTVd) Rod Circular RNA", "sage_teal", "terracotta", {"kind": "viroid"}, ["pospiviroid", "circular-rna"]),
        ("avsunviroid_hammerhead", "Avsunviroidae Chloroplast Hammerhead-Ribozyme Viroid", "sage_teal", "muted_ochre", {"kind": "viroid"}, ["hammerhead", "ribozyme"]),
        ("viroid_branched_quasi_rod", "Branched Multi-Stem Viroid Secondary Structure", "slate_blue", "sage_teal", {"kind": "viroid"}, ["secondary-structure", "viroid"]),
        ("viroid_rolling_circle_asym", "Asymmetric Rolling-Circle Viroid RNA Replication", "muted_ochre", "sage_teal", {"kind": "viroid"}, ["rolling-circle", "pol-ii"]),
        ("viroid_plasmodesmata_move", "Viroid RNA Motif Mediating Plasmodesmata Trafficking", "dusty_plum", "sage_teal", {"kind": "viroid"}, ["plasmodesmata", "plant-pathogen"]),
        ("viroid_si_rna_silencing", "Viroid-Derived vd-siRNA Triggering Host RNAi", "terracotta", "sage_teal", {"kind": "viroid"}, ["vd-sirna", "rnai"]),
        ("obelisk_viroid_like_element", "Microbiome Obelisk Viroid-Like Circular RNA Rod", "slate_blue", "dusty_plum", {"kind": "viroid"}, ["obelisk", "circular-rna"]),
        ("virusoid_encapsidated_sat", "Sobemovirus-Encapsidated Circular RNA Virusoid", "muted_ochre", "terracotta", {"kind": "viroid"}, ["virusoid", "satellite-rna"]),
        ("sat_rna_tobacco_ringspot", "Satellite Tobacco Ringspot Hairpin-Ribozyme RNA", "sage_teal", "slate_blue", {"kind": "viroid"}, ["hairpin-ribozyme", "satellite"]),
        ("hdv_hepatitis_delta_virion", "Hepatitis Delta Virus (HDV) HBsAg-Enveloped Virion", "terracotta", "slate_blue", {"kind": "hdv_sat"}, ["hdv", "deltavirus", "hbsag"]),
        ("hdv_ribozyme_self_cleave", "HDV Antigenomic Ribozyme & HDAg Ribonucleoprotein", "terracotta", "muted_ochre", {"kind": "hdv_sat"}, ["hdv-ribozyme", "hdag"]),
        ("hdv_prenylated_lhda_bud", "Prenylated Large-HDAg Anchoring into HBsAg Envelope", "dusty_plum", "terracotta", {"kind": "hdv_sat"}, ["prenylation", "lonafarnib-target"]),
        ("kolmioviridae_hdv_like", "Animal HDV-Like Kolmioviridae Satellite Virion", "slate_blue", "muted_ochre", {"kind": "hdv_sat"}, ["kolmioviridae", "satellite"]),
        ("virophage_sputnik_giant", "Sputnik Virophage Parasitizing Giant Mimivirus Factory", "sage_teal", "dusty_plum", {"kind": "hdv_sat"}, ["virophage", "sputnik"]),
        ("virophage_mavirus_proviral", "Mavirus Virophage Integrated Host-Defense Satellite", "slate_blue", "sage_teal", {"kind": "hdv_sat"}, ["mavirus", "virophage"]),
        ("stnv_satellite_necrosis", "Satellite Tobacco Necrosis Virus Helper-Dependent Particle", "muted_ochre", "sage_teal", {"kind": "hdv_sat"}, ["stnv", "satellite-virus"]),
        ("prpc_to_prpsc_conversion", "PrP^C Alpha-Helical to PrP^Sc Beta-Amyloid Conversion", "terracotta", "slate_blue", {"kind": "prion_conversion"}, ["prion", "misfolding"]),
        ("prpsc_piribs_amyloid_fibril", "PrP^Sc Parallel In-Register Intermolecular Beta-Sheet Fibril", "dusty_plum", "terracotta", {"kind": "prion_conversion"}, ["piribs", "cryo-em"]),
        ("prion_templated_seeding", "Prion Fibril Fragmentation & Templated Seeding Cycle", "terracotta", "muted_ochre", {"kind": "prion_conversion"}, ["seeding", "propagation"]),
        ("cjd_sporadic_prion_strain", "Creutzfeldt-Jakob Disease (CJD) Prion Amyloid Strain", "slate_blue", "terracotta", {"kind": "prion_conversion"}, ["cjd", "tse"]),
        ("cwd_cervid_prion_fibril", "Chronic Wasting Disease (CWD) Cervid Prion Fibril", "muted_ochre", "terracotta", {"kind": "prion_conversion"}, ["cwd", "wildlife-prion"]),
        ("bse_prion_species_barrier", "Prion Cross-Species Structural Conformational Barrier", "lab_graphite", "terracotta", {"kind": "prion_conversion"}, ["species-barrier", "bse"]),
        ("prion_gpi_lipid_raft_conv", "GPI-Anchored PrP^C Conversion on Lipid-Raft Membrane", "sage_teal", "dusty_plum", {"kind": "prion_conversion"}, ["gpi-anchor", "lipid-raft"]),
        ("yeast_sup35_psi_prion", "Yeast [PSI+] Sup35 Functional Amyloid Prion Fibril", "slate_blue", "sage_teal", {"kind": "prion_conversion"}, ["sup35", "yeast-prion"]),
        ("prion_rt_quic_seed_assay", "RT-QuIC Prion Real-Time Quaking-Induced Conversion", "dusty_plum", "sage_teal", {"kind": "prion_conversion"}, ["rt-quic", "diagnostic"]),
    ]),

    # 13. Viral Receptor Attachment & Coreceptor Handoff (25)
    ("viral_receptor_attachment", "Viral Receptor Attachment & Entry", "receptors-membranes", ["viral-entry", "receptor-binding", "membrane", "tropism"], ["GO:0046718", "GO:0019062"], [
        ("sarscov2_rbd_ace2_docking", "SARS-CoV-2 Spike RBD Docking onto Host ACE2 Peptidase", "slate_blue", "terracotta", {"mode": "ace2_rbd"}, ["ace2", "rbd", "sars-cov-2"]),
        ("mers_rbd_dpp4_docking", "MERS-CoV Spike RBD Binding Host DPP4 (CD26)", "muted_ochre", "terracotta", {"mode": "ace2_rbd"}, ["dpp4", "mers-cov"]),
        ("hcov_229e_apn_docking", "HCoV-229E RBD Engaging Aminopeptidase N (CD13)", "sage_teal", "slate_blue", {"mode": "ace2_rbd"}, ["apn", "cd13"]),
        ("sarscov2_tmprss2_priming", "Host TMPRSS2 Serine Protease Priming S2' Cleavage", "terracotta", "slate_blue", {"mode": "ace2_rbd"}, ["tmprss2", "proteolytic-priming"]),
        ("nipah_g_ephrin_b2_dock", "Nipah Virus G-Protein Engaging Ephrin-B2/B3 Receptor", "dusty_plum", "terracotta", {"mode": "ace2_rbd"}, ["ephrin-b2", "nipah"]),
        ("measles_h_slam_cd150", "Measles Hemagglutinin Engaging Immune SLAM (CD150)", "terracotta", "sage_teal", {"mode": "ace2_rbd"}, ["slam", "nectin-4"]),
        ("poliovirus_cd155_pvr", "Poliovirus Canyon Engaging CD155 (PVR) Ig-Like Receptor", "slate_blue", "muted_ochre", {"mode": "ace2_rbd"}, ["cd155", "poliovirus"]),
        ("ebv_gp350_cr2_cd21", "Epstein-Barr Virus gp350 Engaging B-Cell CR2 (CD21)", "dusty_plum", "slate_blue", {"mode": "ace2_rbd"}, ["ebv", "cd21"]),
        ("ebola_gp_npc1_endosomal", "Cleaved Ebola GP1 Engaging Endosomal NPC1 Cholesterol Transporter", "terracotta", "muted_ochre", {"mode": "ace2_rbd"}, ["npc1", "ebola"]),
        ("lassa_gp1_alpha_dg_lamp1", "Lassa Virus GP1 Switching from Alpha-Dystroglycan to LAMP1", "muted_ochre", "dusty_plum", {"mode": "ace2_rbd"}, ["dystroglycan", "lamp1"]),
        ("hbv_pre_s1_ntcp_bile", "Hepatitis B Virus Pre-S1 Binding Hepatocyte NTCP", "sage_teal", "muted_ochre", {"mode": "ace2_rbd"}, ["ntcp", "hbv"]),
        ("hiv_gp120_cd4_ccr5_handoff", "HIV-1 gp120 Engaging CD4 & R5-Tropic CCR5 Coreceptor", "terracotta", "slate_blue", {"mode": "coreceptor"}, ["cd4", "ccr5", "hiv"]),
        ("hiv_gp120_cd4_cxcr4_switch", "HIV-1 X4-Tropic Coreceptor Switch to CXCR4 GPCR", "dusty_plum", "terracotta", {"mode": "coreceptor"}, ["cxcr4", "tropism-switch"]),
        ("hcv_cd81_srbi_claudin1", "Hepatitis C Virus Multi-Receptor Entry (CD81/SR-BI/CLDN1)", "muted_ochre", "sage_teal", {"mode": "coreceptor"}, ["cd81", "claudin-1", "hcv"]),
        ("sarscov2_nrp1_coreceptor", "Neuropilin-1 (NRP1) Potentiating Furin-Cleaved Spike Entry", "slate_blue", "sage_teal", {"mode": "coreceptor"}, ["nrp1", "coreceptor"]),
        ("dengue_dc_sign_tim1_entry", "Dengue Virus Attachment via DC-SIGN & TIM-1 Receptors", "sage_teal", "terracotta", {"mode": "coreceptor"}, ["dc-sign", "tim1"]),
        ("adenovirus_car_integrin", "Adenovirus CAR Attachment & Alpha-v Integrin Internalization", "slate_blue", "dusty_plum", {"mode": "coreceptor"}, ["car", "av-integrin"]),
        ("hsv_nectin1_hvem_entry", "HSV-1 gD Engaging Nectin-1 & HVEM Entry Receptors", "dusty_plum", "muted_ochre", {"mode": "coreceptor"}, ["nectin-1", "hvem"]),
        ("iav_ha_alpha26_human_sialic", "Human Influenza HA Binding Alpha-2,6-Linked Sialic Acid", "slate_blue", "terracotta", {"mode": "sialic_glycan"}, ["alpha2-6", "sialic-acid", "human-tropism"]),
        ("iav_ha_alpha23_avian_sialic", "Avian Influenza HA Binding Alpha-2,3-Linked Sialic Acid", "terracotta", "muted_ochre", {"mode": "sialic_glycan"}, ["alpha2-3", "avian-tropism"]),
        ("iav_dual_sialic_swine_trach", "Swine Respiratory Epithelium Dual Alpha-2,3/2,6 Glycans", "muted_ochre", "sage_teal", {"mode": "sialic_glycan"}, ["swine-trachea", "adaptation"]),
        ("viral_heparan_sulfate_tether", "Electrostatic Heparan Sulfate Proteoglycan Viral Tethering", "sage_teal", "slate_blue", {"mode": "sialic_glycan"}, ["heparan-sulfate", "gag"]),
        ("norovirus_hbga_glycan_dock", "Norovirus P-Domain Binding Histo-Blood Group Antigen (HBGA)", "dusty_plum", "terracotta", {"mode": "sialic_glycan"}, ["hbga", "fut2"]),
        ("rotavirus_vp8_glycan_bind", "Rotavirus VP8* Lectin Domain Binding Mucosal Glycans", "terracotta", "slate_blue", {"mode": "sialic_glycan"}, ["vp8", "rotavirus"]),
        ("clathrin_endocytic_viral_pit", "Receptor-Mediated Clathrin-Coated Pit Viral Endocytosis", "slate_blue", "dusty_plum", {"mode": "endocytic_pit"}, ["clathrin", "endocytosis"]),
    ]),

    # 14. Class I / II / III Viral Membrane Fusion Hairpins (25)
    ("membrane_fusion_class123", "Viral Membrane Fusion Machines", "receptors-membranes", ["membrane-fusion", "fusion-protein", "six-helix-bundle", "hemifusion"], ["GO:0019064", "GO:0039663"], [
        ("class1_ha2_spring_loaded", "Class I Influenza HA2 Spring-Loaded Coiled-Coil Extension", "slate_blue", "terracotta", {"fclass": "class1", "stage": "extended"}, ["class-i", "ha2"]),
        ("class1_ha2_six_helix_bundle", "Class I Influenza HA2 Postfusion 6-Helix Bundle Hairpin", "slate_blue", "sage_teal", {"fclass": "class1", "stage": "hairpin"}, ["6-helix-bundle", "ha2"]),
        ("class1_hiv_gp41_prehairpin", "Class I HIV-1 gp41 Extended Pre-Hairpin Intermediate", "terracotta", "slate_blue", {"fclass": "class1", "stage": "extended"}, ["gp41", "prehairpin"]),
        ("class1_hiv_gp41_6hb_collapse", "Class I HIV-1 gp41 HR1/HR2 6-Helix Bundle Zippering", "terracotta", "muted_ochre", {"fclass": "class1", "stage": "hairpin"}, ["hr1-hr2", "gp41"]),
        ("class1_cov_s2_prehairpin", "Class I Coronavirus S2 Extended Fusion-Peptide Insertion", "dusty_plum", "terracotta", {"fclass": "class1", "stage": "extended"}, ["s2-fusion", "coronavirus"]),
        ("class1_cov_s2_6hb_postfusion", "Class I Coronavirus S2 Postfusion Rigid Rod Hairpin", "dusty_plum", "sage_teal", {"fclass": "class1", "stage": "hairpin"}, ["s2-postfusion", "6hb"]),
        ("class1_ebola_gp2_hairpin", "Class I Ebolavirus GP2 Endosomal 6-Helix Hairpin", "terracotta", "dusty_plum", {"fclass": "class1", "stage": "hairpin"}, ["gp2", "ebola"]),
        ("class1_rsv_f_prefusion_trig", "Class I RSV Fusion Protein F Dramatic Refolding", "sage_teal", "terracotta", {"fclass": "class1", "stage": "extended"}, ["rsv-f", "paramyxovirus"]),
        ("class1_nipah_f_six_helix", "Class I Nipah F-Protein Triggered Membrane Zippering", "muted_ochre", "terracotta", {"fclass": "class1", "stage": "hairpin"}, ["nipah-f", "class-i"]),
        ("class2_dengue_e_dimer_dissoc", "Class II Dengue E Dimer Dissociation at Acidic pH", "terracotta", "slate_blue", {"fclass": "class2", "stage": "extended"}, ["class-ii", "dengue-e"]),
        ("class2_dengue_e_trimer_hair", "Class II Flavivirus E Beta-Barrel Trimeric Hairpin", "terracotta", "muted_ochre", {"fclass": "class2", "stage": "hairpin"}, ["beta-barrel", "fusion-loop"]),
        ("class2_zika_e_fusion_loop", "Class II Zika E Hydrophobic Fusion-Loop Membrane Insertion", "sage_teal", "terracotta", {"fclass": "class2", "stage": "extended"}, ["zika-e", "fusion-loop"]),
        ("class2_chikv_e1_trimer", "Class II Alphavirus (CHIKV) E1 Trimeric Fold-Back", "dusty_plum", "muted_ochre", {"fclass": "class2", "stage": "hairpin"}, ["chikv", "alphavirus-e1"]),
        ("class2_sfg_e1_cholesterol", "Class II Semliki Forest Virus E1 Cholesterol-Dependent Fusion", "muted_ochre", "sage_teal", {"fclass": "class2", "stage": "hairpin"}, ["sfv", "cholesterol"]),
        ("class2_rvfv_gc_class2_fold", "Class II Bunyavirus (RVFV) Gc Glycoprotein Hairpin", "slate_blue", "muted_ochre", {"fclass": "class2", "stage": "hairpin"}, ["bunyavirus-gc", "class-ii"]),
        ("class2_rubella_e1_ca2_loop", "Class II Rubella E1 Calcium-Coordinated Twin Fusion Loops", "sage_teal", "dusty_plum", {"fclass": "class2", "stage": "extended"}, ["rubella-e1", "calcium"]),
        ("class3_vsvg_reversible_ext", "Class III VSV-G Reversible pH-Driven Extended Tripod", "slate_blue", "sage_teal", {"fclass": "class3", "stage": "extended"}, ["class-iii", "vsv-g", "reversible"]),
        ("class3_vsvg_postfusion_trim", "Class III VSV-G Postfusion Trimeric Hairpin", "slate_blue", "terracotta", {"fclass": "class3", "stage": "hairpin"}, ["vsv-g", "postfusion"]),
        ("class3_rabies_g_bipartite", "Class III Rabies G Bipartite Fusion-Loop Membrane Insertion", "terracotta", "slate_blue", {"fclass": "class3", "stage": "extended"}, ["rabies-g", "class-iii"]),
        ("class3_hsv_gb_trimer_fold", "Class III Herpesvirus gB Triggered by gH/gL Complex", "dusty_plum", "sage_teal", {"fclass": "class3", "stage": "hairpin"}, ["herpes-gb", "gh-gl"]),
        ("class3_baculovirus_gp64", "Class III Baculovirus gp64 Endosomal Fusion Trimer", "muted_ochre", "slate_blue", {"fclass": "class3", "stage": "hairpin"}, ["gp64", "class-iii"]),
        ("hemifusion_stalk_diaphragm", "Lipid Bilayer Hemifusion Stalk & Diaphragm Intermediate", "slate_blue", "terracotta", {"fclass": "class1", "stage": "fusion_pore"}, ["hemifusion", "stalk"]),
        ("fusion_pore_flicker_open", "Nascent Viral-Endosomal Fusion Pore Flickering", "sage_teal", "terracotta", {"fclass": "class1", "stage": "fusion_pore"}, ["fusion-pore", "flicker"]),
        ("fusion_pore_rnp_release", "Expanded Fusion Pore Releasing Viral RNP into Cytosol", "terracotta", "sage_teal", {"fclass": "class1", "stage": "fusion_pore"}, ["rnp-release", "uncoating"]),
        ("class4_reovirus_fast_syncyt", "Class IV Non-Enveloped Reovirus FAST Cell-Cell Fusion Pore", "dusty_plum", "muted_ochre", {"fclass": "class3", "stage": "fusion_pore"}, ["fast-protein", "syncytium"]),
    ]),

    # 15. Reverse Transcription & Proviral Integration (25)
    ("reverse_transcription_provirus", "Reverse Transcription & Proviral Integration", "dna-rna-crispr", ["reverse-transcription", "integrase", "provirus", "ltr", "retrovirus"], ["GO:0001171", "GO:0044826"], [
        ("rt_trna_lys3_pbs_annealing", "Host tRNA-Lys3 Primer Annealing to HIV-1 PBS", "slate_blue", "terracotta", {"stage": "rt_synthesis"}, ["trna-primer", "pbs"]),
        ("rt_minus_strong_stop_dna", "Minus-Strand Strong-Stop cDNA Synthesis by p66/p51 RT", "slate_blue", "sage_teal", {"stage": "rt_synthesis"}, ["strong-stop", "rt-p66"]),
        ("rt_rnase_h_rna_digestion", "RT RNase H Domain Degrading Template RNA in Hybrid", "terracotta", "slate_blue", {"stage": "rt_synthesis"}, ["rnase-h", "rna-dna-hybrid"]),
        ("rt_first_strand_transfer", "First Inter-Molecular Strand-Transfer Jump (R-Repeat)", "dusty_plum", "terracotta", {"stage": "rt_synthesis"}, ["strand-transfer", "r-repeat"]),
        ("rt_polypurine_tract_primer", "RNase H-Resistant Polypurine Tract (PPT) Plus-Strand Primer", "muted_ochre", "slate_blue", {"stage": "rt_synthesis"}, ["ppt", "plus-strand"]),
        ("rt_second_strand_jump_ltr", "Second Strand-Transfer Jump Completing Twin 5'/3' LTRs", "sage_teal", "terracotta", {"stage": "rt_synthesis"}, ["ltr-duplication", "dsdna"]),
        ("rt_central_dna_flap_cppt", "Lentivirus Central Polypurine Tract (cPPT) Triple-Stranded Flap", "slate_blue", "muted_ochre", {"stage": "rt_synthesis"}, ["cppt", "dna-flap"]),
        ("rt_endogenous_capsid_ert", "Endogenous Reverse Transcription Inside Intact p24 Capsid", "dusty_plum", "sage_teal", {"stage": "rt_synthesis"}, ["ert", "capsid-core"]),
        ("rt_template_switch_recomb", "Retroviral RT Copy-Choice Recombination Between Diploid RNAs", "terracotta", "dusty_plum", {"stage": "rt_synthesis"}, ["recombination", "copy-choice"]),
        ("rt_error_prone_no_proofread", "Error-Prone Reverse Transcriptase Hypermutation", "terracotta", "muted_ochre", {"stage": "rt_synthesis"}, ["mutation-rate", "quasispecies"]),
        ("hbv_p_protein_primed_rt", "Hepatitis B Virus Protein-Primed Reverse Transcription", "sage_teal", "muted_ochre", {"stage": "rt_synthesis"}, ["hbv-rt", "rcdna"]),
        ("hbv_rcdna_to_cccdna_repair", "HBV Relaxed-Circular DNA Repair to Nuclear cccDNA", "slate_blue", "sage_teal", {"stage": "rt_synthesis"}, ["cccdna", "hbv-persistence"]),
        ("intasome_3prime_processing", "Integrase Intasome 3'-End Dinucleotide Processing", "slate_blue", "terracotta", {"stage": "proviral_integration"}, ["3prime-processing", "intasome"]),
        ("intasome_strand_transfer", "HIV-1 Tetrameric Intasome Concerted Strand Transfer", "terracotta", "slate_blue", {"stage": "proviral_integration"}, ["strand-transfer", "integrase"]),
        ("intasome_ledgf_p75_tether", "Host LEDGF/p75 Tethering Intasome to Active Transcribed Genes", "sage_teal", "terracotta", {"stage": "proviral_integration"}, ["ledgf-p75", "chromatin"]),
        ("intasome_nucleosome_bending", "Intasome Severely Bending Target Nucleosomal Host DNA", "dusty_plum", "slate_blue", {"stage": "proviral_integration"}, ["nucleosome", "dna-bending"]),
        ("provirus_5bp_ts_duplication", "Host DNA Repair Creating 5-bp Target-Site Duplications", "muted_ochre", "slate_blue", {"stage": "proviral_integration"}, ["tsd", "dna-repair"]),
        ("provirus_active_tat_tar_loop", "Integrated Provirus Tat/P-TEFb Transcriptional Elongation", "sage_teal", "muted_ochre", {"stage": "proviral_integration"}, ["tat-tar", "transcription"]),
        ("provirus_epigenetic_latency", "Transcriptionally Silent Latent HIV-1 Proviral Reservoir", "lab_graphite", "dusty_plum", {"stage": "proviral_integration"}, ["viral-latency", "reservoir"]),
        ("provirus_shock_and_kill_lra", "Latency-Reversing Agent (LRA) Proviral Reactivation", "terracotta", "sage_teal", {"stage": "proviral_integration"}, ["shock-and-kill", "lra"]),
        ("provirus_2ltr_deadend_circle", "Unintegrated Nuclear 2-LTR Circular Viral DNA Byproduct", "lab_graphite", "slate_blue", {"stage": "proviral_integration"}, ["2-ltr-circle", "nhej"]),
        ("provirus_1ltr_homologous_circ", "Unintegrated 1-LTR Viral DNA Circle", "lab_graphite", "muted_ochre", {"stage": "proviral_integration"}, ["1-ltr-circle", "episome"]),
        ("bet_protein_mlv_tss_target", "Host BET Bromodomain Tethering MLV Integrase to Promoters", "dusty_plum", "muted_ochre", {"stage": "proviral_integration"}, ["bet-protein", "mlv"]),
        ("aav_rep_aavs1_integration", "AAV Rep68/78 Site-Specific AAVS1 Locus Integration", "sage_teal", "slate_blue", {"stage": "proviral_integration"}, ["aavs1", "rep78"]),
        ("retrotransposon_line1_tprt", "LINE-1 Target-Primed Reverse Transcription (TPRT)", "muted_ochre", "dusty_plum", {"stage": "proviral_integration"}, ["line1", "tprt"]),
    ]),

    # 16. Viral RdRp Polymerase, Cap-Snatching & ExoN Proofreading (25)
    ("viral_rdrp_replication_transcription", "Viral Polymerases & Genome Replication", "dna-rna-crispr", ["rdrp", "viral-polymerase", "cap-snatching", "proofreading"], ["GO:0003968", "GO:0019079"], [
        ("rdrp_right_hand_palm_motif", "Canonical Right-Hand Viral RdRp (Fingers/Palm/Thumb)", "slate_blue", "terracotta", {"mode": "rdrp"}, ["gdd-motif", "mg2-ions"]),
        ("rdrp_plus_ssrna_dsrna_rf", "(+)ssRNA Virus Synthesizing Negative-Sense dsRNA RF", "sage_teal", "slate_blue", {"mode": "rdrp"}, ["replicative-form", "plus-rna"]),
        ("rdrp_polio_3dpol_vpg_prime", "Picornavirus 3Dpol VPg-Uridylylation Protein Priming", "terracotta", "muted_ochre", {"mode": "rdrp"}, ["3dpol", "vpg"]),
        ("rdrp_flavivirus_ns5_mtase", "Flavivirus Bifunctional NS5 (MTase + RdRp) Complex", "muted_ochre", "slate_blue", {"mode": "rdrp"}, ["ns5", "methyltransferase"]),
        ("rdrp_hcv_ns5b_beta_loop", "HCV NS5B De Novo Primer-Independent Initiation Loop", "dusty_plum", "terracotta", {"mode": "rdrp"}, ["ns5b", "de-novo"]),
        ("rdrp_ebola_l_vp35_complex", "Filovirus L-VP35 Polymerase Stuttering & Polyadenylation", "terracotta", "dusty_plum", {"mode": "rdrp"}, ["l-vp35", "filovirus"]),
        ("rdrp_rsv_l_p_tetramer", "Paramyxovirus/Pneumovirus L-P Tetramer Replicase", "slate_blue", "dusty_plum", {"mode": "rdrp"}, ["l-p-complex", "rsv"]),
        ("rdrp_cov_discontinuous_sgrna", "Coronavirus TRS Discontinuous Subgenomic mRNA Switching", "sage_teal", "terracotta", {"mode": "rdrp"}, ["trs", "subgenomic-rna"]),
        ("rdrp_reovirus_lambda3_cage", "Reovirus Caged 4-Channel dsRNA Transcriptase Core", "lab_graphite", "slate_blue", {"mode": "rdrp"}, ["lambda3", "dsrna"]),
        ("influenza_pb1_pb2_pa_cap", "Influenza PB1-PB2-PA Heterotrimer Cap-Snatching Complex", "slate_blue", "terracotta", {"mode": "cap_snatching"}, ["pb1-pb2-pa", "cap-snatching"]),
        ("influenza_pb2_m7g_capture", "Influenza PB2 Cap-Binding Domain Capturing Host m7GpppN", "terracotta", "muted_ochre", {"mode": "cap_snatching"}, ["pb2", "m7g-cap"]),
        ("influenza_pa_endonuclease", "Influenza PA Endonuclease Cleaving 10-13 nt Host Primer", "dusty_plum", "terracotta", {"mode": "cap_snatching"}, ["pa-endonuclease", "endonuclease-inhibitor"]),
        ("influenza_pol_ii_ctd_dock", "Influenza Polymerase Docking onto Host RNA Pol II CTD", "sage_teal", "slate_blue", {"mode": "cap_snatching"}, ["pol-ii-ctd", "nuclear"]),
        ("influenza_anp32a_dimer_repl", "Host ANP32A Bridging Asymmetric Influenza Replicase Dimer", "muted_ochre", "terracotta", {"mode": "cap_snatching"}, ["anp32a", "host-adaptation"]),
        ("bunyavirus_l_cap_snatching", "Bunyavirus Cytoplasmic L-Protein Cap-Snatching", "terracotta", "sage_teal", {"mode": "cap_snatching"}, ["bunyavirus-l", "cap-snatching"]),
        ("arenavirus_l_endonuclease", "Arenavirus L-Protein Cytoplasmic Cap-Snatching Primer", "dusty_plum", "muted_ochre", {"mode": "cap_snatching"}, ["arenavirus-l", "cap-snatching"]),
        ("cov_nsp12_nsp7_nsp8_rtc", "Coronavirus nsp12-nsp7-nsp82 Replication-Transcription Complex", "slate_blue", "sage_teal", {"mode": "exon_proofreading"}, ["nsp12", "nsp7-nsp8", "rtc"]),
        ("cov_nsp14_nsp10_exon_proof", "Coronavirus nsp14-nsp10 3'-to-5' ExoN Proofreading Excision", "terracotta", "slate_blue", {"mode": "exon_proofreading"}, ["nsp14", "exon", "proofreading"]),
        ("cov_nsp13_helicase_backtrack", "Coronavirus Twin nsp13 Helicases Driving RdRp Backtracking", "dusty_plum", "sage_teal", {"mode": "exon_proofreading"}, ["nsp13", "backtracking"]),
        ("cov_nsp12_niran_capping", "Coronavirus nsp12 NiRAN Domain GpppA RNA Capping", "muted_ochre", "slate_blue", {"mode": "exon_proofreading"}, ["niran", "rna-capping"]),
        ("cov_nsp16_nsp10_2ome_cap1", "Coronavirus nsp16-nsp10 2'-O-Methyltransferase Cap-1 Shield", "sage_teal", "muted_ochre", {"mode": "exon_proofreading"}, ["nsp16", "cap-1", "mda5-evasion"]),
        ("cov_nsp15_endou_dsrna_trim", "Coronavirus nsp15 EndoU Trimming Poly-U Antiviral PAMPs", "lab_graphite", "terracotta", {"mode": "exon_proofreading"}, ["nsp15", "endou"]),
        ("herpes_ul30_ul42_dnapol", "Herpesvirus UL30-UL42 Processive dsDNA Polymerase", "slate_blue", "dusty_plum", {"mode": "exon_proofreading"}, ["ul30", "dsdna-pol"]),
        ("poxvirus_cytoplasmic_repl", "Poxvirus Cytoplasmic Self-Sufficient DNA Replisome", "terracotta", "muted_ochre", {"mode": "exon_proofreading"}, ["poxvirus-pol", "cytoplasmic"]),
        ("adeno_ptp_protein_priming", "Adenovirus Terminal-Protein (pTP) Strand-Displacement Pol", "sage_teal", "slate_blue", {"mode": "exon_proofreading"}, ["ptp", "adenovirus-pol"]),
    ]),

    # 17. Double-Membrane Replication Organelles (DMVs & Crown Pore) (25)
    ("double_membrane_vesicle_dmv", "Viral Replication Organelles & DMVs", "organelles", ["dmv", "replication-organelle", "crown-pore", "viroplasm"], ["GO:0039711", "GO:0019079"], [
        ("cov_dmv_nsp3_nsp4_pore", "Coronavirus ER-Derived DMV with nsp3-nsp4 Hexamer Crown Pore", "slate_blue", "terracotta", {"mode": "dmv_pore"}, ["nsp3-nsp4", "crown-pore"]),
        ("cov_dmv_dsrna_shielding", "Coronavirus DMV Shielding Viral dsRNA from MDA5/RIG-I", "slate_blue", "sage_teal", {"mode": "dmv_pore"}, ["dsrna-shield", "immune-evasion"]),
        ("cov_dmv_mrna_export_thread", "Nascent Coronavirus mRNA Threading Through DMV Crown Pore", "terracotta", "slate_blue", {"mode": "dmv_pore"}, ["rna-export", "dmv"]),
        ("cov_dmv_er_neck_tether", "Double-Membrane Vesicle Tethered to Host Rough ER", "sage_teal", "muted_ochre", {"mode": "dmv_pore"}, ["rough-er", "membrane-remodel"]),
        ("cov_convoluted_membrane_zip", "Coronavirus Zippered ER Convoluted Membrane Network", "dusty_plum", "slate_blue", {"mode": "dmv_pore"}, ["convoluted-membrane", "er"]),
        ("hcv_dmv_ns5a_pi4p_web", "HCV Membranous Web DMVs Enriched in PI4P & Cholesterol", "muted_ochre", "terracotta", {"mode": "dmv_pore"}, ["hcv-web", "pi4p"]),
        ("hcv_dmv_lipid_droplet_adj", "HCV Replication DMV Coupled to Host Lipid Droplet", "muted_ochre", "sage_teal", {"mode": "dmv_pore"}, ["lipid-droplet", "core-assembly"]),
        ("picorna_smv_to_dmv_trans", "Enterovirus Single-to-Double Membrane Vesicle Transition", "terracotta", "sage_teal", {"mode": "dmv_pore"}, ["enterovirus", "pi4kb"]),
        ("poliovirus_ro_3a_osbp", "Poliovirus Replication Organelle Hijacking OSBP Cholesterol", "slate_blue", "muted_ochre", {"mode": "dmv_pore"}, ["osbp", "cholesterol"]),
        ("norovirus_vesicular_ro", "Norovirus Perinuclear Vesicular Replication Cluster", "dusty_plum", "terracotta", {"mode": "dmv_pore"}, ["norovirus", "vesicle-cluster"]),
        ("arterivirus_dmv_pore_ro", "Arterivirus Double-Membrane Vesicle Replication Organelle", "lab_graphite", "slate_blue", {"mode": "dmv_pore"}, ["arterivirus", "dmv"]),
        ("dmv_autophagy_hijack_lc3", "Viral Hijacking of Non-Canonical LC3 Autophagosome DMVs", "sage_teal", "dusty_plum", {"mode": "dmv_pore"}, ["autophagy", "lc3"]),
        ("dmv_nsp6_lipid_zipper", "Coronavirus nsp6 Zippered ER Lipid-Channel Connector", "slate_blue", "terracotta", {"mode": "dmv_pore"}, ["nsp6", "lipid-flow"]),
        ("negri_body_llps_rhabdo", "Rabies Negri Body Liquid-Liquid Phase-Separated Viroplasm", "dusty_plum", "muted_ochre", {"mode": "dmv_pore"}, ["negri-body", "llps"]),
        ("rotavirus_viroplasm_nsp2_5", "Rotavirus Phase-Separated NSP2/NSP5 Viroplasm Factory", "terracotta", "muted_ochre", {"mode": "dmv_pore"}, ["viroplasm", "rotavirus"]),
        ("ebola_inclusion_body_ro", "Ebolavirus Cytoplasmic NP-VP35 Inclusion Body Factory", "terracotta", "lab_graphite", {"mode": "dmv_pore"}, ["inclusion-body", "ebola"]),
        ("dengue_er_invag_spherule", "Dengue Virus ER-Invaginated Replication Spherule Packet", "terracotta", "slate_blue", {"mode": "spherule_invagination"}, ["spherule", "flavivirus"]),
        ("zika_er_vesicle_packet", "Zika Virus Dilated ER Vesicle Packet with Neck Pores", "sage_teal", "terracotta", {"mode": "spherule_invagination"}, ["vesicle-packet", "zika"]),
        ("chikv_pm_spherule_crown", "Alphavirus (CHIKV) Plasma-Membrane Spherule & nsP1 Crown", "dusty_plum", "terracotta", {"mode": "spherule_invagination"}, ["nsp1-crown", "alphavirus"]),
        ("sfg_cytopathic_vacuole_cpv", "Alphavirus Cytopathic Vacuole I (CPV-I) Endosomal Spherules", "slate_blue", "muted_ochre", {"mode": "spherule_invagination"}, ["cpv-i", "spherules"]),
        ("nodavirus_mito_spherule", "Flock House Nodavirus Outer-Mitochondrial Spherule Crown", "muted_ochre", "sage_teal", {"mode": "spherule_invagination"}, ["mitochondria", "protein-a"]),
        ("brome_mosaic_er_spherule", "Brome Mosaic Virus 1a-Sculpted ER Replication Spherules", "sage_teal", "slate_blue", {"mode": "spherule_invagination"}, ["bmv", "plant-ro"]),
        ("tombusvirus_peroxisome_ro", "Tombusvirus Peroxisome-Derived Multivesicular Spherules", "lab_graphite", "sage_teal", {"mode": "spherule_invagination"}, ["peroxisome", "tombusvirus"]),
        ("poxvirus_er_wrapped_factory", "Poxvirus Perinuclear DNA Factory Wrapped by ER Cisternae", "terracotta", "slate_blue", {"mode": "spherule_invagination"}, ["viral-factory", "poxvirus"]),
        ("herpes_nuclear_repl_compart", "Herpesvirus Nuclear Replication Compartment (NRC)", "slate_blue", "dusty_plum", {"mode": "spherule_invagination"}, ["nrc", "herpesvirus"]),
    ]),

    # 18. Viral Budding, Gag Lattice & ESCRT-III Scission (25)
    ("viral_budding_escrt_scission", "Viral Budding & ESCRT Scission", "receptors-membranes", ["viral-budding", "escrt", "vps4", "egress"], ["GO:0046755", "GO:0019068"], [
        ("hiv_gag_myristoyl_early_bud", "HIV-1 Gag Myristoylated Plasma-Membrane Early Bud", "slate_blue", "terracotta", {"stage": "early_bud"}, ["gag", "pip2", "budding"]),
        ("hiv_gag_lipid_raft_cluster", "HIV-1 Assembly at Cholesterol-Rich Lipid Raft Microdomain", "muted_ochre", "slate_blue", {"stage": "early_bud"}, ["lipid-raft", "gag-lattice"]),
        ("hiv_tsg101_ptap_escrt1", "HIV-1 p6 PTAP Motif Recruiting TSG101 (ESCRT-I)", "sage_teal", "terracotta", {"stage": "escrt_scission"}, ["tsg101", "ptap", "escrt-i"]),
        ("hiv_alix_ypxl_escrt3_spiral", "ALIX Recruiting CHMP4B ESCRT-III Constricting Spiral", "terracotta", "slate_blue", {"stage": "escrt_scission"}, ["alix", "chmp4b", "escrt-iii"]),
        ("vps4_atpase_neck_scission", "Hexameric VPS4 ATPase Catalyzing Viral Bud Neck Scission", "dusty_plum", "terracotta", {"stage": "escrt_scission"}, ["vps4", "scission"]),
        ("ebola_vp40_pppy_escrt_bud", "Ebolavirus VP40 PPxY Late-Domain ESCRT Budding", "terracotta", "muted_ochre", {"stage": "escrt_scission"}, ["vp40", "late-domain"]),
        ("lassa_z_matrix_escrt_bud", "Arenavirus Z-Protein Matrix Recruiting ESCRT Machinery", "muted_ochre", "dusty_plum", {"stage": "escrt_scission"}, ["z-protein", "arenavirus"]),
        ("rabies_m_pppy_nedd4_bud", "Rhabdovirus M-Protein Nedd4-Ubiquitin ESCRT Budding", "slate_blue", "dusty_plum", {"stage": "escrt_scission"}, ["nedd4", "rhabdovirus"]),
        ("iav_m2_amphipathic_scission", "Influenza M2 Amphipathic Helix ESCRT-Independent Scission", "sage_teal", "slate_blue", {"stage": "escrt_scission"}, ["m2-helix", "escrt-independent"]),
        ("iav_m1_polymer_bud_neck", "Influenza M1 Helical Matrix Driving Membrane Curvature", "slate_blue", "muted_ochre", {"stage": "early_bud"}, ["m1-matrix", "curvature"]),
        ("iav_na_sialic_cleave_release", "Neuraminidase Cleaving Sialic Acids to Liberate Budded Flu", "terracotta", "sage_teal", {"stage": "released"}, ["neuraminidase", "release"]),
        ("rsv_rab11_fip2_scission", "RSV Rab11-FIP2 Mediated Apical Filamentous Budding", "dusty_plum", "sage_teal", {"stage": "escrt_scission"}, ["rab11", "apical-budding"]),
        ("cov_ergic_lumenal_budding", "Coronavirus Budding into ERGIC Lumen via M-E Curvature", "slate_blue", "terracotta", {"stage": "early_bud"}, ["ergic", "m-e-proteins"]),
        ("cov_lysosomal_deacid_egress", "Beta-Coronavirus Non-Lytic Deacidified Lysosomal Exocytosis", "sage_teal", "terracotta", {"stage": "released"}, ["lysosomal-egress", "arl8b"]),
        ("flavivirus_er_lumen_budding", "Flavivirus Immature prM-E Budding into ER Lumen", "muted_ochre", "terracotta", {"stage": "early_bud"}, ["prm-e", "er-budding"]),
        ("flavivirus_tgn_furin_egress", "Flavivirus TGN Furin Cleavage & Secretory Exocytosis", "terracotta", "muted_ochre", {"stage": "released"}, ["tgn-furin", "maturation"]),
        ("herpes_nec_nuclear_egress", "Herpesvirus Primary Envelopment Across Inner Nuclear Membrane", "dusty_plum", "slate_blue", {"stage": "early_bud"}, ["nec", "nuclear-egress"]),
        ("herpes_tgn_secondary_envel", "Herpesvirus Secondary Envelopment at TGN/Endosome", "slate_blue", "dusty_plum", {"stage": "escrt_scission"}, ["secondary-envelopment", "herpes"]),
        ("hbv_mvb_escrt_envelopment", "Hepatitis B Virus Multivesicular Body ESCRT Envelopment", "sage_teal", "muted_ochre", {"stage": "escrt_scission"}, ["mvb", "hbv-egress"]),
        ("hav_quasi_enveloped_exosome", "Hepatitis A Virus Hijacking ESCRT-ALIX Exosome Membranes", "muted_ochre", "sage_teal", {"stage": "released"}, ["ehav", "quasi-enveloped"]),
        ("enterovirus_ps_vesicle_bloc", "Enterovirus En Bloc Release in Autophagosome PS-Vesicles", "terracotta", "slate_blue", {"stage": "released"}, ["en-bloc", "vesicle-release"]),
        ("hiv_virological_synapse_bud", "Polarized HIV-1 Budding Across T-Cell Virological Synapse", "terracotta", "dusty_plum", {"stage": "early_bud"}, ["virological-synapse", "cell-to-cell"]),
        ("measles_basolateral_egress", "Paramyxovirus Polarized Apical Epithelial Budding", "slate_blue", "sage_teal", {"stage": "released"}, ["polarized-egress", "epithelium"]),
        ("alphavirus_glycoprotein_push", "Alphavirus Nucleocapsid-E2 Tail Driven Budding", "dusty_plum", "terracotta", {"stage": "early_bud"}, ["e2-tail", "alphavirus"]),
        ("escrt_bud_arrest_tethered", "Late-Domain Mutation Arresting Virion at Uncut Stalk", "lab_graphite", "terracotta", {"stage": "escrt_scission"}, ["budding-arrest", "late-domain"]),
    ]),

    # 19. Antigenic Drift vs Reassortment Antigenic Shift (25)
    ("antigenic_drift_shift_reassortment", "Antigenic Drift, Shift & Viral Evolution", "viruses-microbes", ["antigenic-drift", "antigenic-shift", "reassortment", "viral-evolution"], ["GO:0019089", "NCIT:C17651"], [
        ("iav_ha_antigenic_drift", "Influenza HA Globular-Head Antigenic Drift Escaping IgG", "slate_blue", "terracotta", {"mech": "drift"}, ["ha-drift", "immune-escape"]),
        ("sarscov2_rbd_convergent_drift", "Coronavirus Convergent RBD Immune-Escape Drift", "dusty_plum", "terracotta", {"mech": "drift"}, ["convergent-evolution", "rbd"]),
        ("glycan_addition_drift_shield", "N-Linked Glycan Shield Addition Masking Neutralizing Loop", "sage_teal", "terracotta", {"mech": "drift"}, ["glycan-masking", "drift"]),
        ("hiv_v1v2_loop_escape_drift", "HIV-1 Intra-Host V1/V2 Loop Rapid Escape from nAbs", "terracotta", "dusty_plum", {"mech": "drift"}, ["intra-host", "hiv-escape"]),
        ("norovirus_gii4_epochal_drift", "Norovirus GII.4 Epochal Pandemic Antigenic Drift", "muted_ochre", "terracotta", {"mech": "drift"}, ["gii4", "epochal-evolution"]),
        ("antigenic_cartography_jump", "Antigenic Cluster Transition Jumping Neutralization Distance", "slate_blue", "muted_ochre", {"mech": "drift"}, ["antigenic-map", "cluster-jump"]),
        ("quasispecies_error_catastrophe", "RNA Virus Quasispecies Mutant Swarm & Error Threshold", "terracotta", "sage_teal", {"mech": "drift"}, ["quasispecies", "error-catastrophe"]),
        ("immune_imprinting_oas_drift", "Original Antigenic Sin / Immune Imprinting vs Drifted Strain", "dusty_plum", "slate_blue", {"mech": "drift"}, ["immune-imprinting", "back-boost"]),
        ("chronic_host_saltation_drift", "Immunocompromised Chronic-Infection Saltation Evolution", "lab_graphite", "terracotta", {"mech": "drift"}, ["saltation", "chronic-infection"]),
        ("ctl_epitope_anchor_escape", "Viral MHC-I Anchor-Residue Mutation Escaping CD8+ CTL", "slate_blue", "sage_teal", {"mech": "drift"}, ["ctl-escape", "mhc-i"]),
        ("antiviral_resistance_drift", "Selection of Drug-Resistant Viral Polymerase/Protease Mutant", "muted_ochre", "terracotta", {"mech": "drift"}, ["drug-resistance", "selection"]),
        ("fitness_compensatory_epistasis", "Permissive Epistatic Mutation Rescuing Escape Fitness Cost", "sage_teal", "dusty_plum", {"mech": "drift"}, ["epistasis", "compensatory"]),
        ("iav_avian_human_shift_reassort", "Antigenic Shift: Avian + Human Influenza Co-Infection Reassortment", "slate_blue", "terracotta", {"mech": "shift"}, ["antigenic-shift", "reassortment"]),
        ("iav_swine_triple_reassortant", "Swine Mixing-Vessel Triple-Reassortant Pandemic Emergence", "muted_ochre", "terracotta", {"mech": "shift"}, ["triple-reassortant", "swine"]),
        ("iav_1957_h2n2_shift_event", "1957 H2N2 Antigenic Shift (Novel HA, NA & PB1 Segments)", "dusty_plum", "slate_blue", {"mech": "shift"}, ["1957-pandemic", "shift"]),
        ("iav_1968_h3n2_shift_event", "1968 H3N2 Antigenic Shift (Novel Avian H3 + PB1)", "sage_teal", "terracotta", {"mech": "shift"}, ["1968-pandemic", "h3n2"]),
        ("iav_2009_h1n1_quadruple_shift", "2009 H1N1 Eurasian-North American Swine Reassortment", "slate_blue", "muted_ochre", {"mech": "shift"}, ["h1n1pdm09", "reassortment"]),
        ("iav_h5n1_mammalian_pb2_reassort", "H5N1 Mammalian-Adapted Reassortment with Human Seasonal Flu", "terracotta", "dusty_plum", {"mech": "shift"}, ["h5n1", "pb2-e627k"]),
        ("rotavirus_g_p_reassortment", "Rotavirus Animal-Human G/P Segment Reassortment", "terracotta", "sage_teal", {"mech": "shift"}, ["rotavirus", "reassortment"]),
        ("bunyavirus_ngari_reassortant", "Bunyavirus M-Segment Reassortment Altering Virulence", "muted_ochre", "slate_blue", {"mech": "shift"}, ["bunyavirus", "m-segment"]),
        ("bluetongue_dsrna_reassort", "Orbivirus Co-Infection Segmented dsRNA Reassortment", "dusty_plum", "sage_teal", {"mech": "shift"}, ["orbivirus", "reassortment"]),
        ("cov_xbb_template_recomb", "Coronavirus Co-Infection Template-Switching Recombinant", "sage_teal", "terracotta", {"mech": "shift"}, ["recombinant", "template-switch"]),
        ("hiv_crf_circulating_recomb", "HIV-1 Circulating Recombinant Form (CRF) Mosaic Genome", "terracotta", "slate_blue", {"mech": "shift"}, ["crf", "hiv-recombination"]),
        ("enterovirus_recomb_c_cluster", "Enterovirus Intra-Species P2/P3 Modular Recombination", "slate_blue", "dusty_plum", {"mech": "shift"}, ["enterovirus", "recombination"]),
        ("phage_mosaic_module_swap", "Bacteriophage Horizontal Tail-Fiber Module Recombination", "lab_graphite", "sage_teal", {"mech": "shift"}, ["mosaic-genome", "phage-evolution"]),
    ]),

    # 20. Direct-Acting & Host-Targeted Antiviral Mechanisms (25)
    ("antiviral_mechanism_action", "Antiviral Mechanisms of Action", "proteins-molecules", ["antiviral", "inhibitor", "protease", "nucleoside", "small-molecule"], ["GO:0051607", "CHEBI:22587"], [
        ("mpro_3clpro_covalent_inh", "Coronavirus Main Protease (Mpro/3CLpro) Covalent Inhibitor", "slate_blue", "terracotta", {"moa": "protease"}, ["mpro", "3clpro", "cysteine-protease"]),
        ("plpro_deubiquitinase_inh", "Coronavirus Papain-Like Protease (PLpro) Active-Site Blocker", "dusty_plum", "terracotta", {"moa": "protease"}, ["plpro", "deubiquitinase"]),
        ("hiv_aspartyl_protease_inh", "HIV-1 Aspartyl Protease Homodimer Transition-State Inhibitor", "terracotta", "slate_blue", {"moa": "protease"}, ["hiv-protease", "peptidomimetic"]),
        ("hcv_ns3_4a_serine_pr_inh", "HCV NS3/4A Serine Protease Macrocyclic Inhibitor", "muted_ochre", "terracotta", {"moa": "protease"}, ["ns3-4a", "hcv"]),
        ("dengue_ns2b_ns3_protease_inh", "Flavivirus NS2B-NS3 Protease Allosteric Inhibitor", "sage_teal", "terracotta", {"moa": "protease"}, ["ns2b-ns3", "flavivirus"]),
        ("enterovirus_3cpro_inhibitor", "Picornavirus 3C-Protease Catalytic-Triad Blocker", "slate_blue", "muted_ochre", {"moa": "protease"}, ["3cpro", "picornavirus"]),
        ("tmprss2_host_protease_inh", "Host TMPRSS2 Protease Inhibitor Blocking Viral Priming", "sage_teal", "slate_blue", {"moa": "protease"}, ["host-targeted", "tmprss2"]),
        ("cathepsin_l_endosomal_inh", "Endosomal Cathepsin-L Inhibitor Blocking Filovirus Cleavage", "lab_graphite", "terracotta", {"moa": "protease"}, ["cathepsin-l", "host-targeted"]),
        ("nucleoside_delayed_chain_term", "Delayed Chain-Terminating Nucleoside Analogue (i+3 Stall)", "slate_blue", "terracotta", {"moa": "nucleoside_terminator"}, ["delayed-termination", "rdrp"]),
        ("nucleoside_obligate_term", "Obligate 3'-Deoxy Chain-Terminating NRTI Analogue", "terracotta", "slate_blue", {"moa": "nucleoside_terminator"}, ["nrti", "chain-terminator"]),
        ("nucleoside_lethal_mutagenesis", "Lethal-Mutagenesis Ribonucleoside Analogue (Error Catastrophe)", "dusty_plum", "terracotta", {"moa": "nucleoside_terminator"}, ["lethal-mutagenesis", "transition"]),
        ("nnrti_allosteric_thumb_lock", "Non-Nucleoside RT Inhibitor (NNRTI) Allosteric Hinge Lock", "muted_ochre", "slate_blue", {"moa": "nucleoside_terminator"}, ["nnrti", "allosteric"]),
        ("acyclic_guanosine_herpes_inh", "Herpesvirus Thymidine-Kinase Activated Guanosine Terminator", "sage_teal", "terracotta", {"moa": "nucleoside_terminator"}, ["herpesvirus", "tk-activated"]),
        ("hbv_entecavir_class_nrti", "Hepadnavirus RT Priming & Elongation Nucleoside Blocker", "slate_blue", "sage_teal", {"moa": "nucleoside_terminator"}, ["hbv-nrti", "polymerase"]),
        ("influenza_pa_cap_endonucl_inh", "Influenza PA Cap-Dependent Endonuclease Mg2+ Chelator", "terracotta", "muted_ochre", {"moa": "nucleoside_terminator"}, ["cap-snatching", "pa-inhibitor"]),
        ("hiv_insti_integrase_chelator", "HIV-1 Integrase Strand-Transfer Inhibitor (INSTI) Mg2+ Clamp", "sage_teal", "dusty_plum", {"moa": "nucleoside_terminator"}, ["insti", "integrase"]),
        ("cmv_terminase_packaging_inh", "HCMV UL56/UL89 DNA Terminase Cleavage-Packaging Inhibitor", "dusty_plum", "slate_blue", {"moa": "nucleoside_terminator"}, ["terminase", "cmv"]),
        ("hiv_capsid_hexamer_modulator", "Long-Acting HIV-1 Capsid Hexamer-Interface Modulator", "slate_blue", "terracotta", {"moa": "capsid_cam"}, ["capsid-inhibitor", "hexamer"]),
        ("hbv_cam_empty_capsid_mod", "HBV Core-Protein Allosteric Modulator (CAM-E / CAM-A)", "muted_ochre", "terracotta", {"moa": "capsid_cam"}, ["hbv-cam", "assembly"]),
        ("neuraminidase_sialic_mimetic", "Influenza Neuraminidase Competitive Sialic-Acid Mimetic", "sage_teal", "terracotta", {"moa": "capsid_cam"}, ["neuraminidase-inhibitor", "egress"]),
        ("m2_adamantane_channel_plug", "Influenza M2 Proton-Channel Pore-Blocking Plug", "lab_graphite", "slate_blue", {"moa": "capsid_cam"}, ["m2-blocker", "ion-channel"]),
        ("picorna_vp1_pocket_binder", "Picornavirus VP1 Canyon Hydrophobic-Pocket Uncoating Blocker", "dusty_plum", "muted_ochre", {"moa": "capsid_cam"}, ["pocket-binder", "uncoating"]),
        ("fusion_peptide_lipopeptide", "Class-I HR2 Mimetic Lipopeptide Fusion-Hairpin Blocker", "terracotta", "sage_teal", {"moa": "capsid_cam"}, ["fusion-inhibitor", "hr2-peptide"]),
        ("ccr5_allosteric_entry_block", "Host CCR5 Allosteric Entry Antagonist Blocking gp120", "sage_teal", "dusty_plum", {"moa": "capsid_cam"}, ["ccr5-antagonist", "entry-blocker"]),
        ("dengue_ns4b_ro_inhibitor", "Pan-Serotype Flavivirus NS3-NS4B Replication Inhibitor", "terracotta", "slate_blue", {"moa": "capsid_cam"}, ["ns4b", "pan-dengue"]),
    ]),
]

CATALOG_GROUPS.extend([
    # 21. Neutralizing & Broadly Neutralizing Antibody (bnAb) Fab Footprints on Trimers (25)
    ("antibody_trimer_footprint", "Neutralizing & bnAb Fab Footprints", "proteins-molecules", ["antibody", "bnab", "fab-footprint", "structural-immunology", "neutralization"], ["GO:0019814", "NCIT:C16295"], [
        ("cov_class1_rbm_up_fab", "SARS-CoV-2 Class 1 Neutralizing Fab (RBD-Up RBM Footprint)", "slate_blue", "terracotta", {"site": "rbd_apex"}, ["class-1-nab", "rbm"]),
        ("cov_class2_rbd_updown_fab", "SARS-CoV-2 Class 2 Neutralizing Fab (Up/Down RBD Footprint)", "slate_blue", "sage_teal", {"site": "rbd_apex"}, ["class-2-nab", "rbd"]),
        ("cov_class3_s309_glycan_fab", "Sarbecovirus Class 3 bnAb Fab (N343 Glycan Lateral Core)", "sage_teal", "terracotta", {"site": "lateral_class3"}, ["class-3-bnab", "n343-glycan"]),
        ("cov_class4_cryptic_core_fab", "Pan-Sarbecovirus Class 4 bnAb Fab (Cryptic Inner-Face Core)", "dusty_plum", "terracotta", {"site": "lateral_class3"}, ["class-4-bnab", "cryptic-epitope"]),
        ("cov_s2_stem_helix_bnab", "Pan-Betacoronavirus S2 Stem-Helix Broadly Neutralizing Fab", "sage_teal", "muted_ochre", {"site": "stem_stalk"}, ["s2-stem", "pan-cov"]),
        ("cov_fusion_peptide_bnab", "Pan-Coronavirus Conserved Fusion-Peptide bnAb Footprint", "terracotta", "sage_teal", {"site": "stem_stalk"}, ["fusion-peptide", "bnab"]),
        ("cov_ntd_supersite_fab", "Coronavirus Spike N-Terminal Domain (NTD) Supersite Fab", "muted_ochre", "slate_blue", {"site": "lateral_class3"}, ["ntd-supersite", "spike"]),
        ("hiv_v1v2_apex_bnab_pg9", "HIV-1 V1/V2 Trimer-Apex Quaternary bnAb (Long CDRH3)", "slate_blue", "dusty_plum", {"site": "rbd_apex"}, ["v1v2-apex", "quaternary"]),
        ("hiv_cd4bs_vrc01_bnab", "HIV-1 CD4-Binding-Site Mimicry bnAb Footprint", "sage_teal", "slate_blue", {"site": "lateral_class3"}, ["cd4bs", "bnab"]),
        ("hiv_v3_glycan_n332_bnab", "HIV-1 V3-Glycan Supersite (N332) bnAb Piercing Glycan Shield", "dusty_plum", "muted_ochre", {"site": "lateral_class3"}, ["v3-glycan", "n332"]),
        ("hiv_gp120_gp41_interface_bnab", "HIV-1 gp120-gp41 Subunit-Interface Quaternary bnAb", "muted_ochre", "terracotta", {"site": "stem_stalk"}, ["interface-bnab", "env"]),
        ("hiv_mper_membrane_bnab", "HIV-1 gp41 MPER Membrane-Proximal Lipid-Binding bnAb", "terracotta", "slate_blue", {"site": "stem_stalk"}, ["mper", "lipid-binding"]),
        ("hiv_fusion_peptide_vrc34", "HIV-1 N-Terminal Fusion-Peptide Directing bnAb Footprint", "sage_teal", "dusty_plum", {"site": "stem_stalk"}, ["fusion-peptide", "hiv"]),
        ("flu_ha_rbs_head_nab", "Influenza HA Receptor-Binding-Site (RBS) Pocket-Mimic Fab", "slate_blue", "terracotta", {"site": "rbd_apex"}, ["ha-rbs", "sialic-mimic"]),
        ("flu_ha_lateral_patch_fab", "Influenza HA Head Lateral-Patch Neutralizing Fab", "muted_ochre", "slate_blue", {"site": "lateral_class3"}, ["lateral-patch", "ha-head"]),
        ("flu_ha_trimer_interface_fab", "Influenza HA Head-Interface Occluded Epitope Fab", "dusty_plum", "sage_teal", {"site": "rbd_apex"}, ["trimer-interface", "ha"]),
        ("flu_ha_central_stalk_bnab", "Group 1/2 Universal Influenza HA Central-Stalk bnAb", "sage_teal", "terracotta", {"site": "stem_stalk"}, ["ha-stalk", "universal-flu"]),
        ("flu_ha_anchor_epitope_bnab", "Influenza HA Membrane-Proximal Anchor-Epitope bnAb", "terracotta", "muted_ochre", {"site": "stem_stalk"}, ["anchor-epitope", "ha-stem"]),
        ("rsv_site_zero_prefusion_fab", "RSV Prefusion-Specific Site-Zero (Apex) Potent Fab", "slate_blue", "sage_teal", {"site": "rbd_apex"}, ["site-zero", "pre-f"]),
        ("rsv_site_v_prefusion_fab", "RSV Prefusion Site-V Neutralizing Antibody Footprint", "dusty_plum", "slate_blue", {"site": "lateral_class3"}, ["site-v", "rsv-f"]),
        ("rsv_site_ii_prepost_fab", "RSV Conserved Site-II Helix-Turn-Helix Fab Footprint", "muted_ochre", "sage_teal", {"site": "lateral_class3"}, ["site-ii", "rsv"]),
        ("ebola_gp_chalice_base_bnab", "Pan-Ebolavirus GP1/GP2 Base-Interface Neutralizing Fab", "terracotta", "dusty_plum", {"site": "stem_stalk"}, ["gp-base", "ebola-bnab"]),
        ("ebola_gp_glycan_cap_fab", "Ebolavirus GP1 Glycan-Cap & Fusion-Loop Cleavage Blocker", "dusty_plum", "terracotta", {"site": "rbd_apex"}, ["glycan-cap", "ebola"]),
        ("dengue_ede_quaternary_bnab", "Dengue E-Dimer Epitope (EDE) Pan-Serotype Quaternary Fab", "sage_teal", "muted_ochre", {"site": "lateral_class3"}, ["ede-epitope", "dengue"]),
        ("nipah_g_head_receptor_fab", "Nipah Virus G-Protein Receptor-Blocking Cross-Neutralizing Fab", "slate_blue", "terracotta", {"site": "rbd_apex"}, ["nipah-g", "cross-neutralizing"]),
    ]),

    # 22. Antibody Isotypes, Multimers & Engineered Fc/Nanobody Formats (25)
    ("antibody_isotype_multimers", "Antibody Isotypes & Engineered Formats", "proteins-molecules", ["immunoglobulin", "igg", "igm", "siga", "nanobody"], ["GO:0019814", "NCIT:C572"], [
        ("igg1_monomer_classic_hinge", "IgG1 Monomer (Classic 2-Disulfide Flexible Hinge, Strong ADCC)", "slate_blue", "sage_teal", {"iso": "igg", "hinge_ss": 2}, ["igg1", "adcc", "fcgr"]),
        ("igg2_rigid_4ss_hinge", "IgG2 Monomer (Rigid 4-Disulfide Hinge, Polysaccharide Focus)", "slate_blue", "muted_ochre", {"iso": "igg", "hinge_ss": 4}, ["igg2", "rigid-hinge"]),
        ("igg3_extended_hinge_cdc", "IgG3 Monomer (Extended Hinge, Potent Complement CDC)", "terracotta", "slate_blue", {"iso": "igg", "hinge_ss": 5}, ["igg3", "cdc", "long-hinge"]),
        ("igg4_fab_arm_exchange", "IgG4 Monomer (Monovalent Bispecific Fab-Arm Exchange)", "lab_graphite", "dusty_plum", {"iso": "igg", "hinge_ss": 2}, ["igg4", "fab-exchange"]),
        ("igg_afucosylated_fc_adcc", "Afucosylated Fc-Glycoengineered IgG (Enhanced FcgammaRIIIa)", "sage_teal", "terracotta", {"iso": "igg", "hinge_ss": 2}, ["afucosylated", "fc-engineering"]),
        ("igg_yte_ls_fcrn_half_life", "YTE/LS FcRn-Enhanced Half-Life Extended Antiviral IgG", "slate_blue", "dusty_plum", {"iso": "igg", "hinge_ss": 3}, ["fcrn", "half-life"]),
        ("igg_lala_pg_fc_silenced", "LALA-PG Fc-Silenced Antibody (Zero ADE Risk)", "lab_graphite", "sage_teal", {"iso": "igg", "hinge_ss": 2}, ["fc-silenced", "ade-prevention"]),
        ("igg_bispecific_trimer_clamp", "Bispecific Antiviral IgG Cross-Linking Two Viral Epitopes", "dusty_plum", "terracotta", {"iso": "igg", "hinge_ss": 3}, ["bispecific", "escape-resistant"]),
        ("ige_ch4_extra_domain", "IgE Monomer with Additional C-Epsilon-2 Domain Pair", "terracotta", "muted_ochre", {"iso": "igg", "hinge_ss": 4}, ["ige", "fceri"]),
        ("igd_flexible_t_hinge_bcr", "IgD B-Cell Receptor Monomer with Extended Flexible Hinge", "muted_ochre", "slate_blue", {"iso": "igg", "hinge_ss": 1}, ["igd", "bcr"]),
        ("siga1_secretory_dimer", "Secretory IgA1 Dimer (J-Chain + Secretory Component)", "sage_teal", "terracotta", {"iso": "siga_dimer"}, ["siga", "mucosal-immunity"]),
        ("siga2_protease_resistant", "Secretory IgA2 Protease-Resistant Mucosal Dimer", "sage_teal", "muted_ochre", {"iso": "siga_dimer"}, ["siga2", "mucosal"]),
        ("iga_pigr_transcytosis_dimer", "Dimeric IgA Bound to Epithelial pIgR Secretory Component", "slate_blue", "sage_teal", {"iso": "siga_dimer"}, ["pigr", "transcytosis"]),
        ("siga_immune_exclusion_mucus", "Secretory IgA Viral Immune-Exclusion Trapping in Mucus", "dusty_plum", "sage_teal", {"iso": "siga_dimer"}, ["immune-exclusion", "airway"]),
        ("siga_intranasal_vaccine_ab", "Intranasal Vaccine-Induced Mucosal sIgA Dimer", "terracotta", "sage_teal", {"iso": "siga_dimer"}, ["mucosal-vaccine", "siga"]),
        ("igm_pentamer_j_chain_planar", "Pentameric IgM Planar Star with Central J-Chain (10 Fabs)", "slate_blue", "terracotta", {"iso": "igm_pentamer", "hexamer": False}, ["igm", "pentamer", "avidity"]),
        ("igm_pentamer_staple_c1q", "Antigen-Bound IgM Staple Conformation Exposing C1q Sites", "terracotta", "slate_blue", {"iso": "igm_pentamer", "hexamer": False}, ["igm-staple", "c1q"]),
        ("igm_hexamer_j_chain_free", "J-Chain-Free Hexameric IgM Ultra-Potent C1q Activator", "dusty_plum", "terracotta", {"iso": "igm_pentamer", "hexamer": True}, ["igm-hexamer", "complement"]),
        ("igg_fc_hexamer_c1q_platform", "Antigen-Clustered IgG Fc-Hexamer Complement Platform", "muted_ochre", "slate_blue", {"iso": "igm_pentamer", "hexamer": True}, ["igg-hexamer", "fc-fc"]),
        ("engineered_intranasal_igm", "Engineered Broadly Neutralizing Intranasal IgM Multimer", "sage_teal", "dusty_plum", {"iso": "igm_pentamer", "hexamer": False}, ["engineered-igm", "respiratory"]),
        ("vhh_camelid_monovalent", "Monovalent Camelid VHH Single-Domain Nanobody (Long CDR3)", "slate_blue", "terracotta", {"iso": "vhh_nanobody"}, ["nanobody", "vhh", "cdr3"]),
        ("vhh_bivalent_trimer_clamp", "Bivalent Tandem-Linked VHH Nanobody Viral Clamper", "sage_teal", "terracotta", {"iso": "vhh_nanobody"}, ["bivalent-vhh", "avidity"]),
        ("vhh_biparatopic_rbd_binder", "Biparatopic Dual-Epitope VHH Nanobody Preventing Escape", "dusty_plum", "sage_teal", {"iso": "vhh_nanobody"}, ["biparatopic", "nanobody"]),
        ("vhh_inhalable_aerosol_nano", "Thermostable Inhalable Aerosol Antiviral Nanobody", "muted_ochre", "sage_teal", {"iso": "vhh_nanobody"}, ["inhalable", "thermostable"]),
        ("vnar_shark_single_domain", "Shark IgNAR Single-Domain vNAR Cryptic-Cleft Binder", "lab_graphite", "terracotta", {"iso": "vhh_nanobody"}, ["vnar", "shark-antibody"]),
    ]),

    # 23. Germinal Center Dark Zone (SHM) & Light Zone (FDC/Tfh Selection) (25)
    ("germinal_center_dz_lz", "Germinal Center & Affinity Maturation", "cells-immune", ["germinal-center", "dark-zone", "light-zone", "tfh", "fdc", "shm"], ["GO:0002467", "UBERON:0010754"], [
        ("gc_polarized_dz_lz_arch", "Polarized Germinal Center Dark Zone & Light Zone Architecture", "slate_blue", "terracotta", {"focus": "full_gc"}, ["dark-zone", "light-zone"]),
        ("gc_dz_cxcr4_centroblast", "Dark Zone CXCR4+ Centroblast Rapid Clonal Proliferation", "slate_blue", "sage_teal", {"focus": "full_gc"}, ["cxcr4", "centroblast"]),
        ("gc_dz_aid_shm_mutator", "Dark Zone AID-Driven Somatic Hypermutation Burst", "terracotta", "slate_blue", {"focus": "full_gc"}, ["aid", "shm"]),
        ("gc_cyclic_reentry_cxcr4_5", "Cyclic DZ-to-LZ Re-Entry Driven by CXCR4/CXCR5 Oscillation", "sage_teal", "terracotta", {"focus": "full_gc"}, ["cyclic-reentry", "cxcr5"]),
        ("gc_bcl6_master_program", "BCL6 Master Transcriptional Program Sustaining GC Identity", "dusty_plum", "slate_blue", {"focus": "full_gc"}, ["bcl6", "foxo1"]),
        ("gc_clonal_burst_dominance", "High-Affinity Clonal Burst & Bottleneck Dominance in GC", "muted_ochre", "terracotta", {"focus": "full_gc"}, ["clonal-burst", "selection"]),
        ("gc_persistent_mrna_vaccine", "Prolonged Vaccine-Induced Germinal Center Maturation (12+ Weeks)", "sage_teal", "muted_ochre", {"focus": "full_gc"}, ["vaccine-gc", "durability"]),
        ("gc_memory_b_early_exit", "Early Light-Zone Exit of Broadly Reactive Memory B Cells", "slate_blue", "dusty_plum", {"focus": "full_gc"}, ["memory-b", "breadth"]),
        ("gc_long_lived_plasma_exit", "Late High-Affinity Long-Lived Plasma Cell (LLPC) GC Exit", "dusty_plum", "terracotta", {"focus": "full_gc"}, ["llpc", "bone-marrow"]),
        ("gc_tingible_body_macrophage", "Tingible-Body Macrophage Clearing Apoptotic Unselected Centrocytes", "lab_graphite", "slate_blue", {"focus": "full_gc"}, ["tbm", "efferocytosis"]),
        ("gc_tfr_follicular_reg_brake", "T Follicular Regulatory (Tfr) Cell Curbing Autoreactive GC", "lab_graphite", "sage_teal", {"focus": "full_gc"}, ["tfr", "tolerance"]),
        ("gc_antibody_feedback_mask", "Circulating Antibody Feedback Epitope-Masking Guiding GC Breadth", "muted_ochre", "sage_teal", {"focus": "full_gc"}, ["antibody-feedback", "epitope-masking"]),
        ("gc_subdominant_stem_recruit", "GC Recruitment of Subdominant Conserved-Stalk B-Cell Clones", "sage_teal", "dusty_plum", {"focus": "full_gc"}, ["subdominant", "bnab-precursor"]),
        ("gc_lz_fdc_iccosome_web", "Light Zone FDC Retaining Intact Viral Antigen Iccosomes (CR1/2)", "slate_blue", "terracotta", {"focus": "fdc_tfh_selection"}, ["fdc", "iccosome", "cr2"]),
        ("gc_bcr_mechanical_extraction", "Centrocyte BCR Force-Dependent Antigen Extraction from FDC", "terracotta", "slate_blue", {"focus": "fdc_tfh_selection"}, ["bcr-extraction", "affinity"]),
        ("gc_centrocyte_tfh_synapse", "High-Affinity Centrocyte Presenting Dense pMHC-II to Tfh", "sage_teal", "terracotta", {"focus": "fdc_tfh_selection"}, ["pmhc-ii", "tfh-help"]),
        ("gc_tfh_cd40l_il21_selection", "Tfh CD40L-CD40 & IL-21 Co-Stimulatory Positive Selection", "dusty_plum", "sage_teal", {"focus": "fdc_tfh_selection"}, ["cd40l", "il-21", "selection"]),
        ("gc_cmyc_mtorc1_dz_licensing", "Tfh-Induced c-Myc & mTORC1 Licensing DZ Division Cycles", "muted_ochre", "terracotta", {"focus": "fdc_tfh_selection"}, ["c-myc", "mtorc1"]),
        ("gc_icos_icosl_entanglement", "Tfh ICOS - B-Cell ICOSL Entangled Synapse Amplification", "slate_blue", "muted_ochre", {"focus": "fdc_tfh_selection"}, ["icos", "icosl"]),
        ("gc_germline_targeting_prime", "Germline-Targeting Immunogen Priming Rare bnAb Precursors", "sage_teal", "slate_blue", {"focus": "fdc_tfh_selection"}, ["germline-targeting", "bnab"]),
        ("gc_sequential_shepherding", "Sequential Heterologous Boosting Shepherding GC Maturation", "dusty_plum", "terracotta", {"focus": "fdc_tfh_selection"}, ["shepherding", "sequential-boost"]),
        ("gc_clonal_redemption_self", "Clonal Redemption Mutating Away Self-Reactivity in Light Zone", "muted_ochre", "dusty_plum", {"focus": "fdc_tfh_selection"}, ["clonal-redemption", "anergy"]),
        ("gc_extrafoll_short_lived_pb", "Extrafollicular Rapid Plasmablast Response vs Canonical GC", "lab_graphite", "terracotta", {"focus": "fdc_tfh_selection"}, ["extrafollicular", "plasmablast"]),
        ("gc_secondary_recall_reentry", "Memory B-Cell Secondary GC Re-Entry Upon Variant Booster", "slate_blue", "sage_teal", {"focus": "fdc_tfh_selection"}, ["recall-gc", "booster"]),
        ("gc_severe_covid_tfh_loss", "Hyperinflammatory Loss of Bcl6+ Tfh & Germinal Center Collapse", "terracotta", "lab_graphite", {"focus": "full_gc"}, ["gc-collapse", "immunopathology"]),
    ]),

    # 24. V(D)J Recombination RSS 12/23 Loop Excision (25)
    ("vdj_recombination_rss", "V(D)J Recombination & Immune Repertoire", "dna-rna-crispr", ["vdj-recombination", "rag1-rag2", "rss-12-23", "repertoire"], ["GO:0033151", "GO:0002204"], [
        ("vdj_rag1_rag2_12_23_synapsis", "RAG1/RAG2 Tetramer Paired Synapsis Enforcing 12/23 Rule", "slate_blue", "terracotta", {"stage": "synapsis_loop"}, ["rag1-rag2", "12-23-rule"]),
        ("vdj_igh_d_to_j_first_step", "Heavy-Chain D-to-J Rearrangement in Pro-B Cell", "slate_blue", "sage_teal", {"stage": "synapsis_loop"}, ["igh-locus", "pro-b"]),
        ("vdj_igh_v_to_dj_second_step", "Heavy-Chain V-to-DJ Rearrangement Forming Complete VDJ Exon", "sage_teal", "terracotta", {"stage": "synapsis_loop"}, ["v-to-dj", "heavy-chain"]),
        ("vdj_igk_kappa_light_chain", "Ig-Kappa Light-Chain V-to-J 12/23 Rearrangement", "dusty_plum", "slate_blue", {"stage": "synapsis_loop"}, ["igk", "light-chain"]),
        ("vdj_igl_lambda_receptor_edit", "Ig-Lambda Light-Chain Receptor Editing Escaping Autoreactivity", "dusty_plum", "sage_teal", {"stage": "synapsis_loop"}, ["receptor-editing", "igl"]),
        ("vdj_tcrb_d_to_j_beta_select", "TCR-Beta D-to-J Rearrangement at Thymic DN3 Beta-Selection", "muted_ochre", "slate_blue", {"stage": "synapsis_loop"}, ["tcrb", "dn3"]),
        ("vdj_tcra_vj_alpha_locus", "TCR-Alpha Locus V-to-J Rearrangement Excising TCR-Delta", "muted_ochre", "terracotta", {"stage": "synapsis_loop"}, ["tcra", "thymocyte"]),
        ("vdj_tcr_gamma_delta_recomb", "Gamma-Delta T-Cell Receptor V(D)J Rearrangement", "sage_teal", "muted_ochre", {"stage": "synapsis_loop"}, ["gamma-delta-tcr", "vdj"]),
        ("vdj_rag_single_strand_nick", "RAG1/RAG2 Heptamer-Border Single-Strand Nick & Transesterification", "terracotta", "slate_blue", {"stage": "synapsis_loop"}, ["nicking", "hairpin"]),
        ("vdj_hairpin_coding_end_form", "RAG-Catalyzed Sealed DNA Hairpin Coding Ends", "terracotta", "muted_ochre", {"stage": "synapsis_loop"}, ["dna-hairpin", "coding-end"]),
        ("vdj_artemis_dnapk_nicking", "DNA-PKcs / Artemis Asymmetric Hairpin Opening (P-Nucleotides)", "slate_blue", "muted_ochre", {"stage": "synapsis_loop"}, ["artemis", "p-nucleotides"]),
        ("vdj_hmgb1_dna_bending", "HMGB1 DNA-Bending Cofactor Assisting 23-RSS RAG Binding", "lab_graphite", "slate_blue", {"stage": "synapsis_loop"}, ["hmgb1", "23-rss"]),
        ("vdj_cohesin_loop_extrusion", "Cohesin-Mediated Chromatin Loop Extrusion Scanning VH Segments", "dusty_plum", "muted_ochre", {"stage": "synapsis_loop"}, ["loop-extrusion", "cohesin"]),
        ("vdj_signal_joint_excision", "Excised Circular RSS Signal Joint (TREC / KREC Episome)", "sage_teal", "terracotta", {"stage": "signal_joint_excision"}, ["signal-joint", "trec", "krec"]),
        ("vdj_tdt_n_nucleotide_add", "TdT Template-Independent N-Nucleotide Junctional Diversity", "terracotta", "slate_blue", {"stage": "signal_joint_excision"}, ["tdt", "n-nucleotides", "cdr3"]),
        ("vdj_ku70_ku80_nhej_ligation", "Ku70/Ku80-XRCC4-Ligase IV NHEJ Coding-Joint Ligation", "slate_blue", "sage_teal", {"stage": "signal_joint_excision"}, ["nhej", "ku70-ku80"]),
        ("vdj_cdrh3_ultra_long_loop", "Ultra-Long CDRH3 Junctional Rearrangement for Viral Apex bnAbs", "dusty_plum", "terracotta", {"stage": "signal_joint_excision"}, ["cdrh3", "bnab-precursor"]),
        ("vdj_allelic_exclusion_check", "Pre-BCR Signaling Enforcing Heavy-Chain Allelic Exclusion", "muted_ochre", "slate_blue", {"stage": "signal_joint_excision"}, ["allelic-exclusion", "pre-bcr"]),
        ("vdj_public_clonotype_ighv3", "Convergent Public Antiviral Antibody Clonotype (IGHV3-53)", "sage_teal", "slate_blue", {"stage": "signal_joint_excision"}, ["public-clonotype", "ighv"]),
        ("vdj_inversional_recomb_rss", "Inversional V(D)J Recombination Retaining Intervening DNA", "lab_graphite", "muted_ochre", {"stage": "signal_joint_excision"}, ["inversion", "rss"]),
        ("vdj_scid_rag_deficiency", "RAG1/2 or Artemis Deficiency Causing T-B-NK+ SCID", "terracotta", "lab_graphite", {"stage": "signal_joint_excision"}, ["scid", "immunodeficiency"]),
        ("vdj_trec_newborn_screening", "T-Cell Receptor Excision Circle (TREC) Thymic Output Marker", "sage_teal", "muted_ochre", {"stage": "signal_joint_excision"}, ["trec", "thymus"]),
        ("vdj_krec_bcell_replication", "Kappa-Deleting Recombination Excision Circle (KREC) Marker", "dusty_plum", "sage_teal", {"stage": "signal_joint_excision"}, ["krec", "b-cell"]),
        ("vdj_nonproductive_frameshift", "Out-of-Frame Non-Productive VDJ Junction Triggering Rescue", "lab_graphite", "terracotta", {"stage": "signal_joint_excision"}, ["frameshift", "selection"]),
        ("vdj_paired_bcr_rep_seq", "Single-Cell Paired Heavy/Light V(D)J Repertoire Sequencing", "slate_blue", "terracotta", {"stage": "signal_joint_excision"}, ["airr-seq", "bcr-repertoire"]),
    ]),

    # 25. Immunoglobulin Class-Switch Recombination (CSR) & AID SHM (25)
    ("class_switch_recombination", "Class-Switch Recombination & AID Editing", "dna-rna-crispr", ["class-switch", "csr", "aid", "switch-circle", "isotype-switch"], ["GO:0045190", "GO:0016446"], [
        ("csr_smu_to_sgamma1_igg1", "Class-Switch Recombination: S-Mu to S-Gamma-1 (IgM -> IgG1)", "slate_blue", "terracotta", {"mode": "csr_loop"}, ["igg1-switch", "smu-sg1"]),
        ("csr_smu_to_sgamma2_ifng", "IFN-Gamma Driven Class Switch to IgG2a/2c Antiviral Isotype", "sage_teal", "terracotta", {"mode": "csr_loop"}, ["ifng", "igg2"]),
        ("csr_smu_to_sgamma3_t_indep", "T-Independent Class Switch to Complement-Fixing IgG3", "slate_blue", "muted_ochre", {"mode": "csr_loop"}, ["igg3-switch", "cdc"]),
        ("csr_smu_to_sgamma4_chronic", "Repeated Antigen/IL-10 Driven Switch to Tolerogenic IgG4", "lab_graphite", "dusty_plum", {"mode": "csr_loop"}, ["igg4-switch", "chronic"]),
        ("csr_smu_to_salpha_tgfb_iga", "TGF-Beta & Retinoic-Acid Driven Mucosal Switch to IgA", "sage_teal", "muted_ochre", {"mode": "csr_loop"}, ["tgf-beta", "iga-switch"]),
        ("csr_smu_to_sepsilon_il4_ige", "IL-4 / IL-13 STAT6 Driven Class Switch to IgE", "terracotta", "dusty_plum", {"mode": "csr_loop"}, ["il-4", "ige-switch"]),
        ("csr_sequential_igg1_to_ige", "Sequential Class Switching (IgM -> IgG1 -> High-Affinity IgE)", "terracotta", "muted_ochre", {"mode": "csr_loop"}, ["sequential-csr", "ige"]),
        ("csr_switch_circle_deletion", "Looped-Out Circular Switch-Circle Deletion Byproduct", "dusty_plum", "slate_blue", {"mode": "csr_loop"}, ["switch-circle", "deletion"]),
        ("csr_cd40_cd40l_nfkb_trigger", "CD40-CD40L NF-kB Activation Inducing AID & CSR", "slate_blue", "sage_teal", {"mode": "csr_loop"}, ["cd40", "nf-kb"]),
        ("csr_germline_i_promoter_tx", "Cytokine-Specific Germline I-Exon Sterile Transcription", "muted_ochre", "slate_blue", {"mode": "csr_loop"}, ["germline-transcript", "i-promoter"]),
        ("csr_3prime_rr_enhancer_loop", "IgH 3'-Regulatory Region (3'RR) Super-Enhancer Looping", "dusty_plum", "sage_teal", {"mode": "csr_loop"}, ["3-prime-rr", "enhancer"]),
        ("csr_53bp1_shieldin_c_nhej", "53BP1-RIF1-Shieldin Protecting Switch Ends for c-NHEJ", "slate_blue", "terracotta", {"mode": "csr_loop"}, ["53bp1", "c-nhej"]),
        ("csr_hyper_igm_cd40l_defect", "Hyper-IgM Syndrome (CD40L / AID Defect Blocking CSR)", "lab_graphite", "terracotta", {"mode": "csr_loop"}, ["hyper-igm", "pid"]),
        ("csr_aid_c_to_u_rloop", "AID Cytosine-to-Uracil Deamination on Switch-Region R-Loop", "terracotta", "slate_blue", {"mode": "aid_rloop"}, ["aid", "r-loop", "deamination"]),
        ("csr_ung_abasic_site_excise", "Uracil-DNA Glycosylase (UNG) Generating Abasic Site After AID", "slate_blue", "terracotta", {"mode": "aid_rloop"}, ["ung", "ber"]),
        ("csr_ape1_staggered_dsb", "APE1 Endonuclease Cleaving Abasic Sites into Staggered DSBs", "terracotta", "muted_ochre", {"mode": "aid_rloop"}, ["ape1", "dsb"]),
        ("csr_mmr_msh2_exo1_resect", "Mismatch Repair (MSH2/MSH6-EXO1) Converting Nicks to DSBs", "dusty_plum", "slate_blue", {"mode": "aid_rloop"}, ["msh2", "mmr"]),
        ("csr_rpa_ssdna_aid_recruit", "Replication Protein A (RPA) Stabilizing AID on ssDNA R-Loop", "sage_teal", "slate_blue", {"mode": "aid_rloop"}, ["rpa", "ssdna"]),
        ("csr_rna_exosome_template", "RNA Exosome Degrading R-Loop RNA to Expose Both DNA Strands", "muted_ochre", "sage_teal", {"mode": "aid_rloop"}, ["rna-exosome", "aid"]),
        ("csr_g_quadruplex_s_region", "G-Rich Switch-Region G-Quadruplex Recruiting AID Dimers", "dusty_plum", "terracotta", {"mode": "aid_rloop"}, ["g-quadruplex", "s-region"]),
        ("shm_wrcy_hotspot_targeting", "Somatic Hypermutation Targeting WRCY/RGYW AID Hotspots", "slate_blue", "muted_ochre", {"mode": "aid_rloop"}, ["shm", "wrcy-hotspot"]),
        ("shm_pol_eta_at_mutations", "Error-Prone DNA Polymerase Eta Introducing A:T SHM Mutations", "sage_teal", "terracotta", {"mode": "aid_rloop"}, ["pol-eta", "shm"]),
        ("shm_rev1_translesion_cg", "REV1 Translesion Polymerase Generating C:G Transversions", "terracotta", "dusty_plum", {"mode": "aid_rloop"}, ["rev1", "transversion"]),
        ("csr_offtarget_myc_transloc", "Off-Target AID Switch-Region DSBs Driving IgH-MYC Translocation", "lab_graphite", "terracotta", {"mode": "aid_rloop"}, ["translocation", "off-target"]),
        ("csr_tlr_t_independent_baff", "B-Cell TLR + BAFF/APRIL T-Independent Class Switching", "sage_teal", "dusty_plum", {"mode": "csr_loop"}, ["baff", "april"]),
    ]),

    # 26. Complement Classical, Lectin & Alternative Cascades (25)
    ("complement_cascade_pathways", "Complement Activation Cascades", "signaling-arrows", ["complement", "c1q", "mbl", "c3-convertase", "opsonization"], ["GO:0006956", "GO:0006958"], [
        ("comp_classical_c1q_igg_hex", "Classical Pathway: C1q Bouquet Docking onto IgG Fc-Hexamer", "slate_blue", "terracotta", {"pathway": "classical"}, ["classical-pathway", "c1q"]),
        ("comp_classical_c1q_igm_staple", "Classical Pathway: Single IgM Staple Activating C1q-C1r2s2", "slate_blue", "sage_teal", {"pathway": "classical"}, ["igm", "c1r2s2"]),
        ("comp_classical_c1s_c4_c2", "Activated C1s Cleaving C4 & C2 into Classical C3 Convertase", "terracotta", "slate_blue", {"pathway": "classical"}, ["c4b2a", "c1s"]),
        ("comp_classical_crp_pentraxin", "C-Reactive Protein (CRP) Pentraxin Direct C1q Recruitment", "muted_ochre", "slate_blue", {"pathway": "classical"}, ["crp", "pentraxin"]),
        ("comp_classical_c1_inh_brake", "C1-Inhibitor (SERPING1) Dissociating C1r2s2 from C1q", "lab_graphite", "sage_teal", {"pathway": "classical"}, ["c1-inh", "regulation"]),
        ("comp_classical_viral_virolys", "Classical Complement-Mediated Enveloped Virion Virolysis", "dusty_plum", "terracotta", {"pathway": "classical"}, ["virolysis", "antibody-complement"]),
        ("comp_classical_c4bp_decay", "C4b-Binding Protein (C4BP) Accelerating C4b2a Decay", "lab_graphite", "slate_blue", {"pathway": "classical"}, ["c4bp", "decay-acceleration"]),
        ("comp_classical_apop_clear", "C1q Opsonizing Apoptotic Debris Preventing Autoimmunity", "sage_teal", "slate_blue", {"pathway": "classical"}, ["c1q-clearance", "tolerance"]),
        ("comp_lectin_mbl_masp2", "Lectin Pathway: Mannose-Binding Lectin (MBL) + MASP-2", "sage_teal", "terracotta", {"pathway": "lectin"}, ["lectin-pathway", "mbl", "masp2"]),
        ("comp_lectin_ficolin_glcnac", "Ficolin-1/2/3 Oligomer Recognizing Pathogen GlcNAc Patterns", "slate_blue", "muted_ochre", {"pathway": "lectin"}, ["ficolin", "glcnac"]),
        ("comp_lectin_collectin_k1", "Collectin-LK (CL-L1/CL-K1) Activating Lectin Complement", "sage_teal", "muted_ochre", {"pathway": "lectin"}, ["collectin", "lectin"]),
        ("comp_lectin_viral_high_man", "MBL Recognizing High-Mannose Glycans on HIV/SARS/Ebola", "terracotta", "sage_teal", {"pathway": "lectin"}, ["high-mannose", "viral-glycan"]),
        ("comp_lectin_masp1_autoact", "MASP-1 Autoactivation Cleaving MASP-2 & C2 on Pathogen", "dusty_plum", "muted_ochre", {"pathway": "lectin"}, ["masp1", "protease"]),
        ("comp_lectin_flavivirus_ns1", "Flavivirus NS1 Blocking Lectin & Classical C4b2a Convertase", "lab_graphite", "terracotta", {"pathway": "lectin"}, ["viral-evasion", "ns1"]),
        ("comp_lectin_mbl_opsonin", "MBL Direct Opsonization & Phagocytic Enhancement", "muted_ochre", "sage_teal", {"pathway": "lectin"}, ["opsonin", "phagocytosis"]),
        ("comp_lectin_map44_inhibitor", "MAp44 / sMAP Endogenous Negative Regulator of Lectin Pathway", "lab_graphite", "dusty_plum", {"pathway": "lectin"}, ["map44", "regulator"]),
        ("comp_alt_c3_tickover_h2o", "Alternative Pathway Spontaneous C3(H2O) Tick-Over Activation", "slate_blue", "terracotta", {"pathway": "alternative"}, ["tick-over", "alternative-pathway"]),
        ("comp_alt_c3bbb_properdin", "Properdin-Stabilized C3bBb Alternative Amplification Loop", "terracotta", "sage_teal", {"pathway": "alternative"}, ["c3bbb", "properdin"]),
        ("comp_alt_factor_d_cleavage", "Factor D Serine Protease Cleaving Factor B Bound to C3b", "muted_ochre", "slate_blue", {"pathway": "alternative"}, ["factor-d", "factor-b"]),
        ("comp_alt_c5_convertase_c3b", "C3bBbC3b Alternative C5 Convertase Cleaving C5 -> C5a + C5b", "dusty_plum", "terracotta", {"pathway": "alternative"}, ["c5-convertase", "c5b"]),
        ("comp_anaphylatoxin_c3a_c5a", "C3a & C5a Anaphylatoxin Chemotaxis & Myeloid Activation", "terracotta", "muted_ochre", {"pathway": "alternative"}, ["c3a", "c5a", "anaphylatoxin"]),
        ("comp_factor_h_self_sialic", "Factor H Recognizing Host Sialic Acid & Recruiting Factor I", "sage_teal", "slate_blue", {"pathway": "alternative"}, ["factor-h", "self-protection"]),
        ("comp_c3b_cr1_ic3b_opsonin", "C3b / iC3b Covalent Thioester Pathogen Opsonization", "slate_blue", "muted_ochre", {"pathway": "alternative"}, ["ic3b", "cr3", "opsonization"]),
        ("comp_c3d_cr2_bcell_adjuvant", "C3d-Tagged Viral Antigen Lowering B-Cell BCR Threshold 1000x", "dusty_plum", "sage_teal", {"pathway": "alternative"}, ["c3d", "cr2", "molecular-adjuvant"]),
        ("comp_poxvirus_vcp_evasion", "Orthopoxvirus VCP/SPICE Complement-Control Evasion Protein", "lab_graphite", "terracotta", {"pathway": "alternative"}, ["vcp", "immune-evasion"]),
    ]),

    # 27. Terminal Complement C5b-9 Membrane Attack Complex (MAC) Pore (25)
    ("complement_mac_pore", "Complement C5b-9 MAC Lytic Pore", "receptors-membranes", ["mac-pore", "c5b-9", "complement-lysis", "cd59"], ["GO:0005579", "GO:0030449"], [
        ("mac_c5b67_hydrophobic_dock", "C5b-6-7 Amphipathic Complex Docking onto Target Bilayer", "slate_blue", "terracotta", {"view": "side_pore"}, ["c5b-7", "membrane-dock"]),
        ("mac_c5b8_initial_insertion", "C5b-8 Complex Initiating First Transmembrane Insertion", "slate_blue", "muted_ochre", {"view": "side_pore"}, ["c5b-8", "insertion"]),
        ("mac_poly_c9_full_pore_side", "Full C5b-9 Membrane Attack Complex (MAC) Transmembrane Pore", "terracotta", "slate_blue", {"view": "side_pore"}, ["c5b-9", "poly-c9"]),
        ("mac_osmotic_water_lysis", "MAC 10-nm Lytic Pore Driving Osmotic Water Influx & Burst", "terracotta", "sage_teal", {"view": "side_pore"}, ["osmotic-lysis", "pore"]),
        ("mac_gram_neg_om_perforation", "MAC Perforation of Gram-Negative Outer Membrane & Lysozyme Entry", "sage_teal", "terracotta", {"view": "side_pore"}, ["gram-negative", "neisseria"]),
        ("mac_enveloped_virus_virolysis", "MAC Pore Puncturing Enveloped Retrovirus/Flavivirus Lipid Coat", "dusty_plum", "terracotta", {"view": "side_pore"}, ["virolysis", "viral-envelope"]),
        ("mac_sublytic_ca2_inflammasome", "Sublytic MAC Pore Triggering Ca2+ Influx & NLRP3 Activation", "muted_ochre", "terracotta", {"view": "side_pore"}, ["sublytic-mac", "ca2-influx"]),
        ("mac_macpf_beta_hairpin_unfold", "C9 MACPF Domain Unfolding Twin Transmembrane Beta-Hairpins", "slate_blue", "dusty_plum", {"view": "side_pore"}, ["macpf", "beta-barrel"]),
        ("mac_cd59_protectin_c8c9_block", "Host GPI-Anchored CD59 (Protectin) Blocking C9 Polymerization", "sage_teal", "slate_blue", {"view": "side_pore", "cd59_blocked": True}, ["cd59", "protectin"]),
        ("mac_hiv_acquired_cd59_evade", "Enveloped Virus Incorporating Host CD59 to Resist Virolysis", "dusty_plum", "sage_teal", {"view": "side_pore", "cd59_blocked": True}, ["viral-cd59", "evasion"]),
        ("mac_vitronectin_clusterin_s", "Soluble Vitronectin & Clusterin Neutralizing Fluid-Phase sC5b-9", "lab_graphite", "slate_blue", {"view": "side_pore", "cd59_blocked": True}, ["vitronectin", "clusterin"]),
        ("mac_c5_inhibitor_blockade", "Anti-C5 Therapeutic Antibody Halting Terminal MAC Assembly", "sage_teal", "muted_ochre", {"view": "side_pore", "cd59_blocked": True}, ["anti-c5", "complement-therapy"]),
        ("mac_cryo_em_split_washer", "Cryo-EM Top View: Asymmetric Split-Washer C5b-8 + 18-C9 Ring", "slate_blue", "terracotta", {"view": "top_ring"}, ["cryo-em", "split-washer"]),
        ("mac_asymmetric_c6_c7_c8_seam", "Top View: C5b-C6-C7-C8 Crane Seam Nucleating C9 Arc", "dusty_plum", "slate_blue", {"view": "top_ring"}, ["c6-c7-c8", "seam"]),
        ("mac_incomplete_arc_pore_top", "Incomplete Arc-Shaped Lipid-Lined C5b-9 Pre-Pore Ring", "muted_ochre", "terracotta", {"view": "top_ring"}, ["arc-pore", "intermediate"]),
        ("mac_full_18_mer_c9_barrel", "Complete 18-Subunit Poly-C9 Giant Beta-Barrel Pore Ring", "terracotta", "slate_blue", {"view": "top_ring"}, ["18-mer", "poly-c9"]),
        ("mac_double_pore_cluster", "Clustered Terminal MAC Pores on Opsonized Target Surface", "terracotta", "dusty_plum", {"view": "top_ring"}, ["pore-cluster", "cdc"]),
        ("mac_perforin_homology_ring", "Structural Homology Between Complement C9 & CTL Perforin", "sage_teal", "slate_blue", {"view": "top_ring"}, ["perforin-homology", "macpf"]),
        ("mac_c5b_deficiency_neisseria", "Terminal Complement (C5-C9) Deficiency Susceptibility", "lab_graphite", "terracotta", {"view": "top_ring"}, ["complement-deficiency", "clinical"]),
        ("mac_pnh_cd59_loss_hemolysis", "Paroxysmal Nocturnal Hemoglobinuria (CD59 Loss MAC Lysis)", "terracotta", "muted_ochre", {"view": "top_ring"}, ["pnh", "hemolysis"]),
        ("mac_ahus_endothelial_injury", "Atypical HUS Complement-Mediated Microvascular MAC Injury", "dusty_plum", "muted_ochre", {"view": "top_ring"}, ["ahus", "endothelium"]),
        ("mac_endocytosis_repair_shed", "Target-Cell Exo/Endocytic Shedding of Sublytic MAC Pores", "sage_teal", "muted_ochre", {"view": "side_pore"}, ["membrane-repair", "shedding"]),
        ("mac_bacterial_capsule_shield", "Polysaccharide Bacterial Capsule Sterically Blocking MAC", "muted_ochre", "lab_graphite", {"view": "side_pore", "cd59_blocked": True}, ["capsule-shield", "evasion"]),
        ("mac_herpes_cd59_mimic_hvs", "Herpesvirus Saimiri Virally Encoded CD59 Homolog", "dusty_plum", "lab_graphite", {"view": "side_pore", "cd59_blocked": True}, ["viral-homolog", "herpesvirus"]),
        ("mac_c9_oligomer_radial_flux", "MAC Aqueous Channel Efflux & Cytoplasmic Collapse", "slate_blue", "sage_teal", {"view": "top_ring"}, ["ion-flux", "lysis"]),
    ]),

    # 28. MHC-Peptide-TCR Structural Viral Epitope Recognition (25)
    ("mhc_peptide_tcr_viral_epitope", "MHC-Peptide-TCR Viral Recognition", "receptors-membranes", ["mhc-i", "mhc-ii", "tcr", "viral-epitope", "cd8", "cd4"], ["GO:0042611", "GO:0002474"], [
        ("mhc1_viral_9mer_tcr_cd8", "MHC Class I Presenting 9-mer Viral Peptide to CD8+ TCR", "slate_blue", "terracotta", {"mhc": "class1"}, ["mhc-i", "cd8-t-cell"]),
        ("mhc1_hla_a0201_flu_m1_tcr", "HLA-A*02:01 Presenting Conserved Influenza M158-66 Epitope", "slate_blue", "sage_teal", {"mhc": "class1"}, ["hla-a2", "influenza-m1"]),
        ("mhc1_hla_b27_hiv_gag_elite", "Protective HLA-B*27/B*57 Presenting Conserved HIV Gag Epitope", "sage_teal", "terracotta", {"mhc": "class1"}, ["elite-controller", "hla-b57"]),
        ("mhc1_sars_nsp_cross_tcr", "Cross-Reactive Memory CD8+ TCR Recognizing Coronavirus nsp12", "dusty_plum", "sage_teal", {"mhc": "class1"}, ["cross-reactive-t", "nsp12"]),
        ("mhc1_cmv_pp65_inflation_tcr", "HCMV pp65 Immunodominant Epitope Driving Memory Inflation", "muted_ochre", "slate_blue", {"mhc": "class1"}, ["cmv-pp65", "memory-inflation"]),
        ("mhc1_ebv_lmp_ctl_synapse", "EBV Latent Antigen Presented on MHC-I to Cytotoxic T Cell", "dusty_plum", "terracotta", {"mhc": "class1"}, ["ebv", "ctl"]),
        ("mhc1_cross_presentation_cdc1", "cDC1 Cross-Presentation of Exogenous Viral Antigen on MHC-I", "sage_teal", "muted_ochre", {"mhc": "class1"}, ["cross-presentation", "cdc1"]),
        ("mhc1_immunoproteasome_cleave", "IFN-Induced Immunoproteasome Generating Optimal MHC-I Peptides", "slate_blue", "muted_ochre", {"mhc": "class1"}, ["immunoproteasome", "tap"]),
        ("mhc1_hiv_nef_downreg_evade", "HIV-1 Nef Downregulating Surface MHC-I to Evade CTLs", "lab_graphite", "terracotta", {"mhc": "class1"}, ["hiv-nef", "mhc-evasion"]),
        ("mhc1_hsv_icp47_tap_block", "HSV ICP47 Plugging ER TAP Peptide Transporter", "lab_graphite", "dusty_plum", {"mhc": "class1"}, ["icp47", "tap-block"]),
        ("mhc1_cov_orf8_autophagy_deg", "SARS-CoV-2 ORF8 Directing MHC-I to Lysosomal Degradation", "terracotta", "lab_graphite", {"mhc": "class1"}, ["orf8", "mhc-degradation"]),
        ("mhc1_hla_e_nonclassical_cmv", "Non-Classical HLA-E Presenting HCMV UL40 Signal Peptide", "muted_ochre", "dusty_plum", {"mhc": "class1"}, ["hla-e", "nkg2a"]),
        ("mhc1_cd1d_glycolipid_nkt", "CD1d Presenting Viral-Induced Lipid Antigen to iNKT TCR", "sage_teal", "dusty_plum", {"mhc": "class1"}, ["cd1d", "inkt"]),
        ("mhc2_viral_15mer_tcr_cd4", "MHC Class II Presenting Protruding 15-mer Viral Peptide to CD4+ TCR", "slate_blue", "terracotta", {"mhc": "class2"}, ["mhc-ii", "cd4-t-cell"]),
        ("mhc2_hla_dr_spike_tfh", "HLA-DR Presenting Spike Helper Epitope Driving Tfh Maturation", "sage_teal", "terracotta", {"mhc": "class2"}, ["hla-dr", "tfh"]),
        ("mhc2_hla_dq_influenza_ha", "HLA-DQ Presenting Conserved Influenza HA/NP CD4 Epitope", "slate_blue", "sage_teal", {"mhc": "class2"}, ["hla-dq", "cd4-help"]),
        ("mhc2_hla_dp_viral_th1", "HLA-DP Presenting Viral Peptide Activating Antiviral Th1", "dusty_plum", "sage_teal", {"mhc": "class2"}, ["hla-dp", "th1"]),
        ("mhc2_clip_hla_dm_exchange", "Endosomal HLA-DM Catalyzing CLIP-to-Viral-Peptide Exchange", "muted_ochre", "slate_blue", {"mhc": "class2"}, ["hla-dm", "clip"]),
        ("mhc2_autophagy_endogenous", "Autophagy Delivering Cytosolic Viral Proteins to MHC-II Compartment", "sage_teal", "muted_ochre", {"mhc": "class2"}, ["autophagy", "miic"]),
        ("mhc2_bat_flu_h17n10_entry", "MHC Class II Hijacked as Entry Receptor by Bat Influenza", "terracotta", "dusty_plum", {"mhc": "class2"}, ["bat-flu", "mhc-ii-entry"]),
        ("mhc2_ebv_gp42_bcell_entry", "EBV gp42 Engaging B-Cell MHC Class II for Entry", "dusty_plum", "muted_ochre", {"mhc": "class2"}, ["gp42", "ebv-entry"]),
        ("mhc2_superantigen_crosslink", "Viral/Bacterial Superantigen Cross-Linking MHC-II & TCR V-Beta", "terracotta", "muted_ochre", {"mhc": "class2"}, ["superantigen", "cytokine-storm"]),
        ("mhc2_tcr_docking_polarity", "Canonical Diagonal TCR-pMHC Docking Geometry (CDR1/2/3)", "slate_blue", "dusty_plum", {"mhc": "class2"}, ["tcr-docking", "cdr3"]),
        ("mhc1_tcr_catch_bond_force", "Mechanosensitive TCR-pMHC Catch-Bond Discriminating Viral Agonist", "terracotta", "sage_teal", {"mhc": "class1"}, ["catch-bond", "mechanotransduction"]),
        ("mhc2_cytotoxic_cd4_viral", "MHC-II Restricted Cytotoxic CD4+ T Cell Killing Infected Epithelium", "terracotta", "slate_blue", {"mhc": "class2"}, ["cd4-ctl", "antiviral"]),
    ]),

    # 29. Endosomal Viral Toll-Like Receptors (TLR3, TLR7, TLR8, TLR9) (25)
    ("endosomal_tlr_viral_sensors", "Endosomal Viral TLR Sensors", "receptors-membranes", ["tlr3", "tlr7", "tlr8", "tlr9", "endosome", "innate-sensor"], ["GO:0002224", "GO:0034138"], [
        ("tlr3_endosomal_dsrna_dimer", "Endosomal TLR3 M-Shaped Homodimer Sensing Viral dsRNA", "slate_blue", "terracotta", {"tlr": "tlr3_dsrna"}, ["tlr3", "dsrna"]),
        ("tlr3_trif_tbk1_irf3_axis", "TLR3 Recruiting TRIF Adaptor to Activate TBK1 & IRF3", "slate_blue", "sage_teal", {"tlr": "tlr3_dsrna"}, ["trif", "irf3"]),
        ("tlr3_hsv_encephalitis_cns", "CNS Neuronal TLR3 Immunity Protecting Against HSV-1 Encephalitis", "dusty_plum", "terracotta", {"tlr": "tlr3_dsrna"}, ["hsv-encephalitis", "cns"]),
        ("tlr3_poly_ic_adjuvant", "Synthetic dsRNA Poly(I:C) Vaccine Adjuvant Activating TLR3", "sage_teal", "muted_ochre", {"tlr": "tlr3_dsrna"}, ["poly-ic", "adjuvant"]),
        ("tlr3_cov_hcv_evasion_trif", "Viral Protease (NS3/4A / 3Cpro) Cleaving TRIF Below TLR3", "lab_graphite", "terracotta", {"tlr": "tlr3_dsrna"}, ["trif-cleavage", "evasion"]),
        ("tlr3_ripk3_necroptosis", "TLR3-TRIF-RIPK3 Antiviral Necroptosis Bypassing Caspase-8", "terracotta", "dusty_plum", {"tlr": "tlr3_dsrna"}, ["ripk3", "necroptosis"]),
        ("tlr3_cathepsin_ectodomain", "Acidic Endosomal Proteolytic Priming of TLR3 LRR Ectodomain", "muted_ochre", "slate_blue", {"tlr": "tlr3_dsrna"}, ["cathepsin", "lrr"]),
        ("tlr7_pdc_ssrna_ifna_burst", "Plasmacytoid DC Endosomal TLR7 Sensing Viral ssRNA (IFN-Alpha)", "dusty_plum", "terracotta", {"tlr": "tlr78_ssrna"}, ["tlr7", "pdc", "ssrna"]),
        ("tlr7_guanosine_site1_bind", "TLR7 Dual-Site Recognition (Guanosine + Uridine Oligoribonucleotide)", "slate_blue", "muted_ochre", {"tlr": "tlr78_ssrna"}, ["guanosine", "tlr7-pocket"]),
        ("tlr7_myd88_irak4_irf7", "TLR7 MyD88-IRAK4-TRAF6-IRF7 High-Output Type-I IFN Axis", "sage_teal", "terracotta", {"tlr": "tlr78_ssrna"}, ["myd88", "irf7"]),
        ("tlr7_x_linked_severe_covid", "X-Linked TLR7 Loss-of-Function Impaired Antiviral IFN Response", "lab_graphite", "dusty_plum", {"tlr": "tlr78_ssrna"}, ["tlr7-lof", "inborn-error"]),
        ("tlr7_influenza_uncoating", "TLR7 Sensing Endosomal Influenza ssRNA Without Viral Replication", "terracotta", "slate_blue", {"tlr": "tlr78_ssrna"}, ["influenza-ssrna", "tlr7"]),
        ("tlr7_imiquimod_agonist_adj", "Imidazoquinoline TLR7/8 Small-Molecule Vaccine Adjuvant", "sage_teal", "muted_ochre", {"tlr": "tlr78_ssrna"}, ["tlr7-agonist", "adjuvant"]),
        ("tlr8_myeloid_uridine_ssrna", "Monocyte/Macrophage Endosomal TLR8 Uridine-Rich ssRNA Sensor", "muted_ochre", "terracotta", {"tlr": "tlr78_ssrna"}, ["tlr8", "myeloid"]),
        ("tlr8_rnaset2_rna_degrade", "Lysosomal RNase T2 Generating TLR8-Activating Uridine Fragments", "dusty_plum", "sage_teal", {"tlr": "tlr78_ssrna"}, ["rnaset2", "tlr8"]),
        ("tlr8_hiv_ssrna_nfkb_il12", "TLR8 Sensing HIV-1 U-Rich ssRNA Driving NF-kB & IL-12", "terracotta", "dusty_plum", {"tlr": "tlr78_ssrna"}, ["hiv-ssrna", "il-12"]),
        ("tlr7_bcell_isotype_switch", "B-Cell Intrinsic TLR7 Signaling Driving IgG2a/2c Antiviral Switch", "slate_blue", "sage_teal", {"tlr": "tlr78_ssrna"}, ["b-cell-tlr7", "csr"]),
        ("tlr9_unmethylated_cpg_dna", "Endosomal TLR9 Homodimer Sensing Viral Unmethylated CpG DNA", "slate_blue", "dusty_plum", {"tlr": "tlr9_cpg"}, ["tlr9", "cpg-dna"]),
        ("tlr9_herpes_cmv_dna_sense", "pDC TLR9 Rapid Sensing of Herpesvirus & Adenovirus dsDNA", "dusty_plum", "terracotta", {"tlr": "tlr9_cpg"}, ["herpes-dna", "tlr9"]),
        ("tlr9_cpg_1018_vaccine_adj", "Synthetic CpG-ODN TLR9 Agonist Vaccine Adjuvant Complex", "sage_teal", "slate_blue", {"tlr": "tlr9_cpg"}, ["cpg-adjuvant", "tlr9"]),
        ("tlr9_dnase2_cpg_processing", "Endosomal DNase II Generating TLR9-Activating ssDNA Ligands", "muted_ochre", "slate_blue", {"tlr": "tlr9_cpg"}, ["dnase2", "tlr9"]),
        ("tlr_unc93b1_er_chaperone", "UNC93B1 Multi-Pass Chaperone Trafficking TLR3/7/8/9 to Endosome", "sage_teal", "dusty_plum", {"tlr": "tlr9_cpg"}, ["unc93b1", "trafficking"]),
        ("tlr_slc15a4_tasl_irf5", "Endolysosomal SLC15A4-TASL Adapter Recruiting IRF5 Downstream TLR7/9", "muted_ochre", "terracotta", {"tlr": "tlr9_cpg"}, ["tasl", "irf5"]),
        ("tlr_v_atpase_acidification", "Endosomal V-ATPase Acidification Required for TLR Cleavage", "lab_graphite", "slate_blue", {"tlr": "tlr78_ssrna"}, ["v-atpase", "endosome-ph"]),
        ("tlr9_bivalent_cpg_dimer", "Symmetric 2:2 TLR9-CpG DNA Signaling Complex", "terracotta", "sage_teal", {"tlr": "tlr9_cpg"}, ["tlr9-dimer", "structural"]),
    ]),

    # 30. Cytosolic RIG-I / MDA5 & Mitochondrial MAVS Prion-Like Filaments (25)
    ("rigi_mda5_mavs_filament", "RIG-I / MDA5 & MAVS Antiviral Filaments", "signaling-arrows", ["rig-i", "mda5", "mavs", "rlr", "mitochondria"], ["GO:0039529", "GO:0039530"], [
        ("rigi_5ppp_panhandle_clamp", "RIG-I CTD-Helicase Clamping 5'-Triphosphate Viral RNA Panhandle", "slate_blue", "terracotta", {"sensor": "rigi"}, ["rig-i", "5ppp-rna"]),
        ("rigi_5pp_reovirus_sensing", "RIG-I Detecting 5'-Diphosphate Uncapped Viral RNA Ends", "slate_blue", "sage_teal", {"sensor": "rigi"}, ["5pp-rna", "rig-i"]),
        ("rigi_card_release_k63_ub", "RIG-I 2CARD Release & TRIM25/Riplet K63-Polyubiquitination", "terracotta", "slate_blue", {"sensor": "rigi"}, ["riplet", "k63-ub"]),
        ("rigi_2card_lockwasher_tet", "RIG-I 2CARD Helical Lock-Washer Tetramer Nucleating MAVS", "dusty_plum", "terracotta", {"sensor": "rigi"}, ["lock-washer", "2card"]),
        ("rigi_influenza_dvg_panhandle", "RIG-I Triggered by Influenza Defective Viral Genome (DVG) Copy-Backs", "muted_ochre", "terracotta", {"sensor": "rigi"}, ["dvg", "influenza"]),
        ("rigi_cap0_unmethylated_sense", "RIG-I Distinguishing Unmethylated Cap-0 Viral RNA from Self Cap-1", "sage_teal", "slate_blue", {"sensor": "rigi"}, ["cap-0", "self-nonself"]),
        ("rigi_ebola_vp35_5ppp_shield", "Ebola VP35 Capping 5'-ppp dsRNA Ends to Blind RIG-I", "lab_graphite", "terracotta", {"sensor": "rigi"}, ["vp35", "rig-i-evasion"]),
        ("rigi_flu_ns1_trim25_block", "Influenza NS1 Blocking Riplet/TRIM25 Ubiquitination of RIG-I", "lab_graphite", "dusty_plum", {"sensor": "rigi"}, ["ns1", "evasion"]),
        ("rigi_rsv_ns2_card_antag", "RSV NS2 Binding RIG-I 2CARD to Prevent MAVS Docking", "terracotta", "lab_graphite", {"sensor": "rigi"}, ["rsv-ns2", "evasion"]),
        ("rigi_atp_proofreading_self", "RIG-I ATPase Proofreading Discarding Host Self-RNA", "sage_teal", "muted_ochre", {"sensor": "rigi"}, ["atpase", "proofreading"]),
        ("rigi_mavs_peroxisome_ifnl", "Peroxisomal MAVS Driving Rapid Type-III IFN-Lambda Response", "slate_blue", "dusty_plum", {"sensor": "rigi"}, ["peroxisome-mavs", "ifn-lambda"]),
        ("rigi_mavs_mam_er_mito", "Mitochondria-Associated ER Membrane (MAM) MAVS Signaling Hub", "muted_ochre", "sage_teal", {"sensor": "rigi"}, ["mam", "mavs-hub"]),
        ("mda5_long_dsrna_filament", "MDA5 Cooperative Head-to-Tail Filament on Long Viral dsRNA", "dusty_plum", "terracotta", {"sensor": "mda5_filament"}, ["mda5", "dsrna-filament"]),
        ("mda5_cov_picorna_sensing", "MDA5 Sensing Coronavirus & Picornavirus High-MW dsRNA", "slate_blue", "terracotta", {"sensor": "mda5_filament"}, ["picornavirus", "coronavirus"]),
        ("mda5_atp_filament_treadmill", "MDA5 ATP-Hydrolysis Dynamic Filament Disassembly on Short Self-RNA", "sage_teal", "slate_blue", {"sensor": "mda5_filament"}, ["atp-treadmill", "mda5"]),
        ("mda5_lgp2_nucleation_helper", "LGP2 Assisting MDA5 Filament Nucleation on Short dsRNA", "muted_ochre", "dusty_plum", {"sensor": "mda5_filament"}, ["lgp2", "rlr"]),
        ("mda5_adar1_a_to_i_editing", "Host ADAR1 A-to-I Editing Disrupting Self-dsRNA MDA5 Filaments", "sage_teal", "dusty_plum", {"sensor": "mda5_filament"}, ["adar1", "rna-editing"]),
        ("mda5_paramyxo_v_evasion", "Paramyxovirus V-Protein Unfolding MDA5 Helicase Domain", "lab_graphite", "terracotta", {"sensor": "mda5_filament"}, ["v-protein", "evasion"]),
        ("mda5_cov_nsp16_cap1_evade", "Coronavirus 2'-O-Methylation Evading MDA5 Recognition", "lab_graphite", "muted_ochre", {"sensor": "mda5_filament"}, ["2-o-me", "evasion"]),
        ("mavs_prion_helical_polymer", "Outer-Mitochondrial MAVS Prion-Like Helical CARD Polymer", "terracotta", "slate_blue", {"sensor": "mda5_filament"}, ["mavs-prion", "polymer"]),
        ("mavs_traf3_tbk1_irf3_hub", "MAVS Filament Recruiting TRAF3-TBK1-IRF3 Signalosome", "slate_blue", "sage_teal", {"sensor": "mda5_filament"}, ["traf3", "tbk1"]),
        ("mavs_hcv_ns3_4a_cleavage", "HCV NS3/4A Protease Cleaving MAVS Off Mitochondrial Membrane", "terracotta", "lab_graphite", {"sensor": "rigi"}, ["mavs-cleavage", "hcv"]),
        ("mavs_hav_3abc_cleavage", "Hepatitis A Virus 3ABC Precursor Cleaving Mitochondrial MAVS", "muted_ochre", "lab_graphite", {"sensor": "rigi"}, ["3abc", "hav-evasion"]),
        ("mavs_sars_orf9b_tom70_block", "SARS-CoV-2 ORF9b Binding Mitochondrial TOM70 Blocking MAVS", "dusty_plum", "lab_graphite", {"sensor": "rigi"}, ["orf9b", "tom70"]),
        ("zbp1_z_rna_panoptosis_rlr", "Cytosolic ZBP1 Sensing Viral Z-RNA Driving PANoptosis", "terracotta", "dusty_plum", {"sensor": "mda5_filament"}, ["zbp1", "z-rna"]),
    ]),

    # 31. Cytosolic DNA Sensor cGAS-2'3'-cGAMP-STING Antiviral Axis (25)
    ("cgas_sting_antiviral_axis", "cGAS-STING Antiviral DNA Sensing", "signaling-arrows", ["cgas", "sting", "cgamp", "dna-sensor", "tbk1-irf3"], ["GO:0032481", "GO:0140896"], [
        ("cgas_2to2_dsdna_ladder", "2:2 cGAS Catalytic Homodimer Cross-Bridging Viral dsDNA", "slate_blue", "terracotta", {"stage": "cgas_dimer_dna"}, ["cgas-dimer", "dna-ladder"]),
        ("cgas_llps_condensate_droplet", "cGAS-dsDNA Liquid-Liquid Phase-Separated Catalytic Condensate", "dusty_plum", "terracotta", {"stage": "cgas_dimer_dna"}, ["llps", "cgas-condensate"]),
        ("cgas_23_cgamp_synthesis", "cGAS Synthesizing Mixed-Linkage 2'3'-cGAMP from ATP + GTP", "sage_teal", "terracotta", {"stage": "cgas_dimer_dna"}, ["23-cgamp", "cyclic-dinucleotide"]),
        ("cgas_hiv_reverse_trans_dna", "cGAS Detecting Retroviral Reverse-Transcribed cDNA", "terracotta", "slate_blue", {"stage": "cgas_dimer_dna"}, ["hiv-cdna", "cgas"]),
        ("cgas_herpes_capsid_leak_dna", "cGAS Sensing Escaped Herpesvirus/Adenovirus Nuclear dsDNA", "slate_blue", "dusty_plum", {"stage": "cgas_dimer_dna"}, ["herpes-dna", "cgas"]),
        ("cgas_mtdna_stress_release", "Viral Mitochondrial Stress Releasing mtDNA Activating cGAS", "muted_ochre", "terracotta", {"stage": "cgas_dimer_dna"}, ["mtdna", "dengue-sars"]),
        ("cgas_nucleosome_acidic_tether", "Nuclear cGAS Tethered & Inhibited by H2A-H2B Acidic Patch", "lab_graphite", "slate_blue", {"stage": "cgas_dimer_dna"}, ["nuclear-cgas", "self-tolerance"]),
        ("cgas_trex1_exonuclease_clear", "Host TREX1 3'-Exonuclease Degrading Cytosolic DNA Below Threshold", "lab_graphite", "sage_teal", {"stage": "cgas_dimer_dna"}, ["trex1", "ags"]),
        ("cgas_poxvirus_poxin_nuclease", "Orthopoxvirus Poxin Nuclease Cleaving 2'3'-cGAMP Second Messenger", "terracotta", "lab_graphite", {"stage": "cgas_dimer_dna"}, ["poxin", "cgamp-evasion"]),
        ("cgas_kshv_orf52_inhibitor", "KSHV ORF52 (KicGAS) Disrupting cGAS-DNA Phase Condensates", "dusty_plum", "lab_graphite", {"stage": "cgas_dimer_dna"}, ["kicgas", "evasion"]),
        ("cgas_bact_cbass_evolution", "Ancestral Bacterial cGAS-Like CD-NTase Antiphage Homology", "sage_teal", "muted_ochre", {"stage": "cgas_dimer_dna"}, ["cbass", "evolution"]),
        ("cgas_sting_full_er_golgi", "Complete cGAS -> 2'3'-cGAMP -> ER-to-Golgi STING -> TBK1-IRF3", "slate_blue", "terracotta", {"stage": "full_axis"}, ["cgas-sting", "tbk1"]),
        ("sting_180deg_lid_closure", "cGAMP-Induced STING 180-Degree Rotation & Lid-Closure Oligomer", "terracotta", "slate_blue", {"stage": "full_axis"}, ["sting-oligomer", "structural"]),
        ("sting_copii_er_to_golgi", "STING COPII Vesicle Trafficking from ER to ERGIC/Golgi", "sage_teal", "slate_blue", {"stage": "full_axis"}, ["copii", "ergic"]),
        ("sting_golgi_palmitoylation", "Golgi ZDHHC3/7 Palmitoylation Enabling STING Clustering", "muted_ochre", "terracotta", {"stage": "full_axis"}, ["palmitoylation", "golgi"]),
        ("sting_tbk1_pxplrx_docking", "STING C-Terminal Tail Docking TBK1 Kinase to Phosphorylate IRF3", "slate_blue", "sage_teal", {"stage": "full_axis"}, ["tbk1", "p-irf3"]),
        ("sting_noncanonical_autophagy", "STING Primordial LC3 Lipidation & Antiviral Autophagy", "dusty_plum", "sage_teal", {"stage": "full_axis"}, ["sting-autophagy", "wiipi2"]),
        ("sting_proton_channel_nlrp3", "Golgi STING Proton-Channel Activity Triggering NLRP3 Inflammasome", "terracotta", "muted_ochre", {"stage": "full_axis"}, ["proton-channel", "nlrp3"]),
        ("cgamp_gap_junction_bystander", "2'3'-cGAMP Transiting Gap Junctions to Alert Neighboring Cells", "sage_teal", "dusty_plum", {"stage": "full_axis"}, ["gap-junction", "bystander"]),
        ("cgamp_slc19a1_lrrc8_import", "Extracellular cGAMP Import via SLC19A1 / LRRC8A Volume Channels", "slate_blue", "muted_ochre", {"stage": "full_axis"}, ["lrrc8", "immunotransmitter"]),
        ("sting_dengue_ns2b3_cleavage", "Dengue NS2B3 Protease Cleaving Human (Not Murine) STING", "lab_graphite", "terracotta", {"stage": "full_axis"}, ["ns2b3", "species-tropism"]),
        ("sting_cov_orf3a_blockade", "Coronavirus ORF3a Inhibiting STING-Mediated Autophagy & IFN", "lab_graphite", "dusty_plum", {"stage": "full_axis"}, ["orf3a", "evasion"]),
        ("sting_hpv_e7_lxce_block", "HPV E7 & Adenovirus E1A Binding STING via LXCXE Motif", "dusty_plum", "lab_graphite", {"stage": "full_axis"}, ["hpv-e7", "oncovirus"]),
        ("aim2_dna_inflammasome_axis", "Cytosolic AIM2 HIN-200 DNA Sensor Driving Caspase-1 Pyroptosis", "terracotta", "dusty_plum", {"stage": "cgas_dimer_dna"}, ["aim2", "pyroptosis"]),
        ("ifi16_nuclear_herpes_sensor", "Nuclear IFI16 Filament Sensing Unchromatinized Herpesvirus DNA", "slate_blue", "muted_ochre", {"stage": "full_axis"}, ["ifi16", "nuclear-sensor"]),
    ]),

    # 32. Intrinsic Viral Restriction Factors (OAS-RNase L, PKR, TRIM5a, MxA, Tetherin) (25)
    ("oas_rnasel_pkr_restriction", "Intrinsic Antiviral Restriction Factors", "proteins-molecules", ["oas-rnasel", "pkr", "trim5a", "mxa", "tetherin", "restriction-factor"], ["GO:0051607", "GO:0045071"], [
        ("oas1_prenylated_cov_ro", "Prenylated OAS1-p46 Anchored at DMV Synthesizing 2-5A", "slate_blue", "terracotta", {"factor": "oas_rnasel"}, ["oas1-p46", "2-5a"]),
        ("oas3_long_dsrna_activator", "OAS3 High-Affinity Long-dsRNA Sensor Driving RNase L", "slate_blue", "sage_teal", {"factor": "oas_rnasel"}, ["oas3", "dsrna"]),
        ("rnasel_back_to_back_dimer", "2-5A-Activated RNase L Homodimer Cleaving Viral ssRNA (UN^N)", "terracotta", "slate_blue", {"factor": "oas_rnasel"}, ["rnase-l", "endoribonuclease"]),
        ("rnasel_cov_ns2_pde_evade", "Coronavirus/Rotavirus 2'-5' Phosphodiesterase (PDE) Degrading 2-5A", "lab_graphite", "terracotta", {"factor": "oas_rnasel"}, ["pde", "2-5a-evasion"]),
        ("pkr_dsrna_dimer_eif2a", "dsRNA-Activated PKR Kinase Dimer Phosphorylating eIF2-Alpha", "dusty_plum", "terracotta", {"factor": "oas_rnasel"}, ["pkr", "eif2a", "translation-halt"]),
        ("pkr_stress_granule_arrest", "PKR-Driven Stress Granule Assembly Trapping Viral mRNAs", "muted_ochre", "terracotta", {"factor": "oas_rnasel"}, ["stress-granule", "pkr"]),
        ("pkr_vaccinia_e3l_k3l_evade", "Poxvirus E3L/K3L Pseudosubstrate Antagonism of PKR", "lab_graphite", "dusty_plum", {"factor": "oas_rnasel"}, ["e3l", "k3l"]),
        ("zap_cpg_dinucleotide_degrade", "Zinc-Finger Antiviral Protein (ZAP) Degrading High-CpG Viral RNA", "sage_teal", "terracotta", {"factor": "oas_rnasel"}, ["zap", "cpg-depletion"]),
        ("apobec3g_c_to_u_hypermut", "APOBEC3G Cytidine Deaminase Causing Lethal Retroviral G-to-A Hypermutation", "terracotta", "dusty_plum", {"factor": "oas_rnasel"}, ["apobec3g", "hypermutation"]),
        ("samhd1_dntp_triphosphohydr", "SAMHD1 Tetramer Depleting Myeloid dNTP Pool Blocking HIV RT", "slate_blue", "muted_ochre", {"factor": "oas_rnasel"}, ["samhd1", "dntp-depletion"]),
        ("trim5a_hexagonal_capsid_cage", "TRIM5-Alpha Hexagonal Lattice Caging & Destabilizing Retroviral Capsid", "slate_blue", "terracotta", {"factor": "trim5a_cage"}, ["trim5a", "hexagonal-lattice"]),
        ("trim5a_ring_autoub_nfkb", "TRIM5-Alpha Capsid-Triggered RING Ubiquitin Signaling to NF-kB", "dusty_plum", "terracotta", {"factor": "trim5a_cage"}, ["ring-domain", "trim5a"]),
        ("trimcyp_owl_monkey_fusion", "TRIMCyp Cyclophilin-Fusion Restricting Lentiviral Capsid", "sage_teal", "slate_blue", {"factor": "trim5a_cage"}, ["trimcyp", "cyclophilin"]),
        ("mxa_gtpase_oligomer_ring", "Human MxA Dynamin-Like GTPase Ring Constricting Influenza vRNPs", "slate_blue", "sage_teal", {"factor": "trim5a_cage"}, ["mxa", "mx1", "influenza"]),
        ("mxb_nuclear_pore_hiv_block", "Nuclear-Envelope MxB (MX2) Blocking HIV-1 Capsid Nuclear Import", "dusty_plum", "sage_teal", {"factor": "trim5a_cage"}, ["mxb", "mx2", "npc"]),
        ("trim21_intracellular_ab_deg", "TRIM21 Cytosolic Fc-Receptor Targeting Antibody-Coated Adenovirus", "muted_ochre", "terracotta", {"factor": "trim5a_cage"}, ["trim21", "proteasome"]),
        ("sun2_cpsf6_capsid_gate", "Capsid-Targeting Nuclear-Pore Restriction & Uncoating Gate", "lab_graphite", "slate_blue", {"factor": "trim5a_cage"}, ["nuclear-import", "capsid"]),
        ("tetherin_bst2_budding_trap", "Tetherin (BST-2) Disulfide Coiled-Coil Trapping Budding Virions", "slate_blue", "terracotta", {"factor": "tetherin"}, ["tetherin", "bst-2"]),
        ("tetherin_hiv_vpu_antag", "HIV-1 Vpu Recruiting Beta-TrCP to Degrade Host Tetherin", "terracotta", "lab_graphite", {"factor": "tetherin"}, ["vpu", "tetherin-evasion"]),
        ("tetherin_ebola_gp_antag", "Ebolavirus GP Directly Counteracting Tetherin Restriction", "dusty_plum", "terracotta", {"factor": "tetherin"}, ["ebola-gp", "tetherin"]),
        ("serinc5_hiv_nef_env_inact", "SERINC5 Incorporated into Virion Envelope Blocking Fusion Pore", "sage_teal", "terracotta", {"factor": "tetherin"}, ["serinc5", "fusion-block"]),
        ("ifitm3_endosomal_fusion_blk", "IFITM3 Stiffening Endosomal Leaflet to Block Hemifusion", "slate_blue", "muted_ochre", {"factor": "tetherin"}, ["ifitm3", "membrane-stiffening"]),
        ("ifitm1_plasma_syncytia_blk", "Plasma-Membrane IFITM1 Blocking Viral Syncytium Formation", "sage_teal", "slate_blue", {"factor": "tetherin"}, ["ifitm1", "syncytia"]),
        ("viperin_ddhctp_chain_term", "Viperin (RSAD2) Synthesizing Antiviral ddhCTP Chain Terminator", "muted_ochre", "sage_teal", {"factor": "tetherin"}, ["viperin", "ddhctp"]),
        ("ch25h_25hc_cholesterol_blk", "CH25H 25-Hydroxycholesterol Depleting Accessible Membrane Cholesterol", "dusty_plum", "muted_ochre", {"factor": "tetherin"}, ["ch25h", "25-hc"]),
    ]),
])

CATALOG_GROUPS.extend([
    # 33. Type I/III Interferon JAK-STAT & ISG Antiviral State (25)
    ("interferon_isg_antiviral_state", "Interferon & ISG Antiviral State", "signaling-arrows", ["interferon", "isg", "jak-stat", "isgf3", "antiviral-state"], ["GO:0060337", "GO:0051607"], [
        ("ifna_ifnar12_jak1_tyk2", "Type-I IFN-Alpha Engaging IFNAR1/2 Activating JAK1/TYK2", "slate_blue", "terracotta", {"evaded": False}, ["ifn-alpha", "ifnar1"]),
        ("ifnb_high_affinity_ifnar", "High-Affinity IFN-Beta Signaling Complex & ISGF3 Induction", "slate_blue", "sage_teal", {"evaded": False}, ["ifn-beta", "isgf3"]),
        ("ifnl_mucosal_ifnlr1_il10r2", "Type-III IFN-Lambda Engaging Epithelial IFNLR1/IL10R2 Barrier", "sage_teal", "terracotta", {"evaded": False}, ["ifn-lambda", "mucosal"]),
        ("isgf3_stat1_stat2_irf9_isre", "ISGF3 (p-STAT1/p-STAT2/IRF9) Binding Nuclear ISRE Promoter", "slate_blue", "muted_ochre", {"evaded": False}, ["isgf3", "isre"]),
        ("ifng_stat1_homodimer_gas", "Type-II IFN-Gamma Driving STAT1 Homodimer on GAS Promoter", "sage_teal", "dusty_plum", {"evaded": False}, ["ifn-gamma", "gas-element"]),
        ("isg15_isgylation_herc5", "ISG15 Ubiquitin-Like Conjugation (ISGylation) of Viral Proteins", "dusty_plum", "sage_teal", {"evaded": False}, ["isg15", "herc5"]),
        ("usp18_isg15_negative_brake", "USP18-ISG15 Desensitization Brake on IFNAR2 Signaling", "lab_graphite", "slate_blue", {"evaded": False}, ["usp18", "feedback"]),
        ("paracrine_antiviral_shield", "Paracrine Interferon Alert Establishing Neighboring-Cell Shield", "sage_teal", "slate_blue", {"evaded": False}, ["paracrine-ifn", "antiviral"]),
        ("ifn_early_vs_delayed_kinet", "Protective Early Type-I IFN Burst vs Pathogenic Delayed IFN", "muted_ochre", "terracotta", {"evaded": False}, ["ifn-kinetics", "immunopathology"]),
        ("autoantibody_anti_ifna_sev", "Neutralizing Anti-Type-I IFN Autoantibodies Driving Severe Disease", "terracotta", "dusty_plum", {"evaded": True}, ["anti-ifn-autoab", "severe-viral"]),
        ("ifnar1_inborn_error_defic", "Inborn Error of Type-I IFN (IFNAR1/STAT2 Deficiency)", "lab_graphite", "terracotta", {"evaded": True}, ["ifnar1-lof", "inborn-error"]),
        ("cov_orf6_nup98_stat_block", "SARS-CoV-2 ORF6 Binding Nup98-Rae1 Blocking STAT1 Nuclear Import", "terracotta", "slate_blue", {"evaded": True}, ["orf6", "nup98", "evasion"]),
        ("cov_nsp1_ribosome_host_shut", "Coronavirus nsp1 Plugging 40S Ribosome Blocking ISG Translation", "terracotta", "muted_ochre", {"evaded": True}, ["nsp1", "host-shutoff"]),
        ("ebola_vp24_kpna_stat1_block", "Ebolavirus VP24 Binding Karyopherin-Alpha Blocking p-STAT1 Import", "dusty_plum", "terracotta", {"evaded": True}, ["vp24", "karyopherin"]),
        ("marburg_vp40_jak1_inhibit", "Marburg Virus VP40 Inhibiting JAK1 Tyrosine Phosphorylation", "dusty_plum", "lab_graphite", {"evaded": True}, ["vp40", "jak1-block"]),
        ("dengue_ns5_stat2_ubr4_deg", "Dengue & Zika NS5 Recruiting UBR4 to Degrade Human STAT2", "muted_ochre", "terracotta", {"evaded": True}, ["ns5", "stat2-degradation"]),
        ("paramyxo_v_stat1_ddx_deg", "Paramyxovirus V-Protein Targeting STAT1/STAT2 for Proteasomal Decay", "lab_graphite", "dusty_plum", {"evaded": True}, ["paramyxo-v", "stat-decay"]),
        ("poxvirus_b18r_ifna_decoy", "Vaccinia/Mpox B18R Secreted Soluble Type-I IFN Decoy Receptor", "terracotta", "sage_teal", {"evaded": True}, ["b18r", "decoy-receptor"]),
        ("influenza_ns1_cpsf30_shut", "Influenza NS1 Inhibiting CPSF30 Blocking ISG mRNA Processing", "slate_blue", "lab_graphite", {"evaded": True}, ["ns1", "cpsf30"]),
        ("socs1_socs3_jak_neg_reg", "Viral Induction of Host SOCS1/SOCS3 Suppressing JAK-STAT", "lab_graphite", "muted_ochre", {"evaded": True}, ["socs1", "socs3"]),
        ("ifit1_ifit2_ifit3_cap0_blk", "IFIT1/2/3 Complex Sequestering Unmethylated Cap-0 Viral mRNA", "sage_teal", "muted_ochre", {"evaded": False}, ["ifit1", "cap0"]),
        ("isg20_exonuclease_viral_rna", "ISG20 3'-to-5' Exoribonuclease Degrading Viral RNAs", "slate_blue", "terracotta", {"evaded": False}, ["isg20", "exonuclease"]),
        ("ly6e_coronavirus_entry_blk", "ISG Effector LY6E Blocking Coronavirus Spike-Mediated Fusion", "sage_teal", "dusty_plum", {"evaded": False}, ["ly6e", "entry-restriction"]),
        ("bst2_ifitm_combined_isg", "Coordinated Multi-Layer ISG Antiviral Restriction Network", "dusty_plum", "sage_teal", {"evaded": False}, ["isg-network", "innate"]),
        ("pegylated_ifnl_therapeutic", "Therapeutic Pegylated IFN-Lambda Mucosal Antiviral Trial", "muted_ochre", "sage_teal", {"evaded": False}, ["ifn-lambda-therapy", "antiviral"]),
    ]),

    # 34. Nanoparticle Mosaic Antigen Display (Ferritin / I53-50 60-mer) (25)
    ("nanoparticle_mosaic_vaccine", "Nanoparticle Mosaic Vaccine Scaffolds", "proteins-molecules", ["nanoparticle-vaccine", "ferritin", "i53-50", "mosaic-rbd", "isopeptide-tag"], ["NCIT:C923", "GO:0042611"], [
        ("ferritin_24mer_flu_ha_stem", "Ferritin 24-Mer Octahedral Nanoparticle Displaying 8 HA-Stem Trimers", "slate_blue", "terracotta", {"scaffold": "ferritin_24mer"}, ["ferritin", "ha-stem", "universal-flu"]),
        ("ferritin_24mer_sars_spike", "Ferritin 24-Mer Nanoparticle Displaying Stabilized Spike Trimers", "slate_blue", "sage_teal", {"scaffold": "ferritin_24mer"}, ["ferritin", "spfn"]),
        ("ferritin_24mer_ebv_gp350", "Ferritin 24-Mer Nanoparticle Displaying EBV gp350 Ectodomains", "dusty_plum", "sage_teal", {"scaffold": "ferritin_24mer"}, ["ebv-vaccine", "ferritin"]),
        ("ferritin_24mer_hiv_bg505", "Ferritin 24-Mer Displaying Native-Like HIV-1 SOSIP Env Trimers", "terracotta", "slate_blue", {"scaffold": "ferritin_24mer"}, ["sosip", "hiv-vaccine"]),
        ("ferritin_24mer_rsv_pref", "Ferritin 24-Mer Displaying Cavity-Filled RSV Prefusion F", "sage_teal", "terracotta", {"scaffold": "ferritin_24mer"}, ["rsv-pref", "ferritin"]),
        ("ferritin_24mer_nipah_g_tet", "Ferritin Nanoparticle Displaying Nipah/Hendra G Glycoproteins", "muted_ochre", "terracotta", {"scaffold": "ferritin_24mer"}, ["nipah-vaccine", "ferritin"]),
        ("ferritin_24mer_germline_gt", "Germline-Targeting 60/24-Mer VRC01-Class Priming Nanoparticle", "dusty_plum", "muted_ochre", {"scaffold": "ferritin_24mer"}, ["germline-targeting", "germline-priming"]),
        ("ferritin_24mer_malaria_csp", "Ferritin 24-Mer Multivalent Subunit Vaccine Nanoparticle", "sage_teal", "muted_ochre", {"scaffold": "ferritin_24mer"}, ["multivalent", "ferritin"]),
        ("ferritin_24mer_fdc_complement", "Glycosylated Ferritin Nanoparticle MBL-Complement FDC Trafficking", "slate_blue", "dusty_plum", {"scaffold": "ferritin_24mer"}, ["fdc-trafficking", "mbl"]),
        ("ferritin_24mer_bcr_crosslink", "Octahedral 24-Mer High-Avidity B-Cell Receptor Cross-Linking", "terracotta", "sage_teal", {"scaffold": "ferritin_24mer"}, ["bcr-crosslinking", "avidity"]),
        ("i53_50_60mer_homotypic_rbd", "I53-50 Two-Component 60-Mer Icosahedral RBD Nanoparticle", "slate_blue", "terracotta", {"scaffold": "i53_50_mosaic"}, ["i53-50", "60-mer"]),
        ("i53_50_mosaic8_sarbecovirus", "Mosaic-8 Heterotypic Sarbecovirus RBD 60-Mer Nanoparticle", "sage_teal", "terracotta", {"scaffold": "i53_50_mosaic"}, ["mosaic-8", "pan-sarbecovirus"]),
        ("i53_50_isopeptide_conjugate", "Covalent Isopeptide-Tag/Catcher Conjugated Mosaic Nanoparticle", "dusty_plum", "terracotta", {"scaffold": "i53_50_mosaic"}, ["isopeptide-tag", "isopeptide-conjugation"]),
        ("i53_50_quadrivalent_flu_ha", "I53-50 60-Mer Quadrivalent Co-Displayed Influenza HA Nanoparticle", "slate_blue", "muted_ochre", {"scaffold": "i53_50_mosaic"}, ["quadrivalent-flu", "i53-50"]),
        ("i53_50_rsv_hmpv_bivalent", "Bivalent RSV/hMPV Prefusion-F Two-Component I53-50 Nanoparticle", "sage_teal", "dusty_plum", {"scaffold": "i53_50_mosaic"}, ["rsv-hmpv", "bivalent"]),
        ("i53_50_pan_betacov_mosaic", "Pan-Betacoronavirus (Sarbeco + Merbeco) Mosaic-12 Nanoparticle", "terracotta", "slate_blue", {"scaffold": "i53_50_mosaic"}, ["pan-betacov", "mosaic"]),
        ("i53_50_bcell_crossreactive", "Mosaic Nanoparticle Selectively Cross-Linking Cross-Reactive BCRs", "dusty_plum", "sage_teal", {"scaffold": "i53_50_mosaic"}, ["cross-reactive-bcr", "avidity-filter"]),
        ("mi3_60mer_isopeptide_cage", "mi3 Engineered 60-Mer Aldolase Isopeptide-Catcher Mosaic Scaffold", "muted_ochre", "slate_blue", {"scaffold": "i53_50_mosaic"}, ["mi3-cage", "isopeptide-conjugation"]),
        ("lumazine_synthase_60mer_gt", "Lumazine Synthase 60-Mer Self-Assembling Antigen Nanoparticle", "slate_blue", "sage_teal", {"scaffold": "i53_50_mosaic"}, ["lumazine-synthase", "60-mer"]),
        ("ap205_phage_vlp_display", "AP205 Bacteriophage Capsid VLP Isopeptide-Tag Mosaic Antigen Display", "sage_teal", "muted_ochre", {"scaffold": "i53_50_mosaic"}, ["ap205", "vlp-display"]),
        ("hpv_l1_vlp_multivalent", "HPV L1 72-Pentamer Virus-Like Particle (VLP) Vaccine", "dusty_plum", "terracotta", {"scaffold": "i53_50_mosaic"}, ["hpv-vlp", "virus-like-particle"]),
        ("hbv_hbsag_lipid_vlp", "Hepatitis B Surface Antigen (HBsAg) Subviral VLP Vaccine", "muted_ochre", "sage_teal", {"scaffold": "i53_50_mosaic"}, ["hbsag-vlp", "subunit"]),
        ("i53_50_lassa_gpc_prefusion", "I53-50 Nanoparticle Displaying Prefusion-Stabilized Lassa GPC", "terracotta", "dusty_plum", {"scaffold": "i53_50_mosaic"}, ["lassa-vaccine", "gpc"]),
        ("i53_50_hiv_germline_prime", "I53-50 60-Mer Trimer Nanoparticle for HIV bnAb Lineage Priming", "terracotta", "muted_ochre", {"scaffold": "i53_50_mosaic"}, ["hiv-bnab", "60-mer"]),
        ("computational_denovo_cage", "De Novo Computationally Designed 120-Subunit Protein Nanocage", "lab_graphite", "sage_teal", {"scaffold": "i53_50_mosaic"}, ["de-novo-protein", "nanocage"]),
    ]),

    # 35. mRNA-LNP, Self-Amplifying RNA & Stabilized Antigen Vaccines (25)
    ("mrna_lnp_vector_vaccines", "mRNA-LNP & Next-Gen Vaccine Platforms", "proteins-molecules", ["mrna-vaccine", "lnp", "sarna", "2p-stabilized", "vaccine-design"], ["NCIT:C923", "CHEBI:33699"], [
        ("mrna_lnp_ionizable_core", "Ionizable Lipid Nanoparticle (LNP) Encapsulating Nucleoside-Modified mRNA", "slate_blue", "terracotta", {"plat": "mrna_lnp"}, ["ionizable-lipid", "lnp"]),
        ("mrna_lnp_4component_shell", "4-Component LNP (Ionizable Lipid, DSPC, Cholesterol, PEG-Lipid)", "slate_blue", "sage_teal", {"plat": "mrna_lnp"}, ["dspc", "peg-lipid"]),
        ("mrna_lnp_endosomal_escape", "Acidic Endosomal Protonation Driving LNP Membrane Disruption & Escape", "terracotta", "slate_blue", {"plat": "mrna_lnp"}, ["endosomal-escape", "pka"]),
        ("mrna_lnp_multivalent_20ha", "20-Subtype Multivalent Influenza HA mRNA-LNP Cocktail Particle", "sage_teal", "terracotta", {"plat": "mrna_lnp"}, ["20-ha-mrna", "universal-flu"]),
        ("mrna_lnp_lyophilized_thermo", "Thermostable Lyophilized mRNA-LNP Cold-Chain-Free Formulation", "muted_ochre", "slate_blue", {"plat": "mrna_lnp"}, ["thermostable", "lyophilized"]),
        ("mrna_lnp_circular_rna_circ", "LNP-Encapsulated Exonuclease-Resistant Circular RNA (circRNA) Vaccine", "dusty_plum", "sage_teal", {"plat": "mrna_lnp"}, ["circrna", "ires"]),
        ("mrna_lnp_dendritic_uptake", "LNP Sentinel Lymph-Node Uptake & Intrinsic Tfh Adjuvanticity", "sage_teal", "muted_ochre", {"plat": "mrna_lnp"}, ["lnp-adjuvant", "tfh"]),
        ("mrna_lnp_mucosal_inhalable", "Nebulized Mucosal Airway-Targeted mRNA-LNP Formulation", "slate_blue", "dusty_plum", {"plat": "mrna_lnp"}, ["inhalable-lnp", "mucosal"]),
        ("mrna_lnp_sort_organ_target", "Selective Organ Targeting (SORT) Lipid Nanoparticle Formulation", "dusty_plum", "terracotta", {"plat": "mrna_lnp"}, ["sort-lnp", "tropism"]),
        ("mrna_lnp_encoded_bnab_mabs", "LNP-mRNA Encoding Passive Broadly Neutralizing Monoclonal Antibodies", "terracotta", "sage_teal", {"plat": "mrna_lnp"}, ["mrna-encoded-mab", "passive"]),
        ("mrna_lnp_cmv_pentamer_gb", "Multicistronic mRNA-LNP Encoding HCMV Pentamer + gB", "muted_ochre", "dusty_plum", {"plat": "mrna_lnp"}, ["cmv-vaccine", "pentamer"]),
        ("mrna_lnp_ebv_multi_gp", "Multi-Antigen EBV mRNA-LNP (gp350, gH/gL, gp42)", "lab_graphite", "sage_teal", {"plat": "mrna_lnp"}, ["ebv-mrna", "vaccine"]),
        ("mrna_cap1_n1mpsi_2p_spike", "Cap-1 N1-Methylpseudouridine mRNA Encoding 2P-Stabilized Spike", "slate_blue", "terracotta", {"plat": "mrna_construct"}, ["n1-methylpseudouridine", "s-2p"]),
        ("mrna_hexapro_6p_prefusion", "HexaPro (6-Proline) Ultra-Stable Prefusion Spike mRNA Construct", "sage_teal", "terracotta", {"plat": "mrna_construct"}, ["hexapro", "6p-stabilized"]),
        ("mrna_rsv_ds_cav1_prefusion", "DS-Cav1 Disulfide/Cavity-Filled Prefusion RSV-F Antigen Design", "dusty_plum", "slate_blue", {"plat": "mrna_construct"}, ["ds-cav1", "structure-guided"]),
        ("mrna_codon_opt_utr_poly_a", "Optimized 5'/3'-UTR Secondary Structure & Segmented Poly(A) Tail", "muted_ochre", "slate_blue", {"plat": "mrna_construct"}, ["utr-design", "poly-a"]),
        ("mrna_tcell_multi_epitope", "Conserved Viral Non-Structural Poly-Epitope T-Cell mRNA Construct", "slate_blue", "sage_teal", {"plat": "mrna_construct"}, ["t-cell-vaccine", "epitope-string"]),
        ("mrna_ferritin_secreted_np", "mRNA Encoding Self-Assembling Secreted Antigen-Ferritin Nanoparticle", "terracotta", "muted_ochre", {"plat": "mrna_construct"}, ["mrna-nanoparticle", "secreted"]),
        ("mrna_dsrna_hplc_purified", "dsRNA-Depleted Purified mRNA Avoiding Innate PKR/TLR3 Shutdown", "lab_graphite", "sage_teal", {"plat": "mrna_construct"}, ["dsrna-removal", "cmc"]),
        ("sarna_alphavirus_replicon", "Self-Amplifying RNA (saRNA) Alphavirus nsP1-4 Replicon Vaccine", "terracotta", "slate_blue", {"plat": "sarna_replicon"}, ["sarna", "replicon", "low-dose"]),
        ("tarna_trans_amplifying_rna", "Trans-Amplifying RNA (taRNA) Split Replicase + Antigen System", "dusty_plum", "terracotta", {"plat": "sarna_replicon"}, ["tarna", "split-replicon"]),
        ("sarna_venezuelan_ee_backbone", "VEEV-Derived Self-Amplifying RNA Subgenomic Promoter Construct", "sage_teal", "terracotta", {"plat": "sarna_replicon"}, ["veev", "subgenomic"]),
        ("sarna_rapid_pandemic_100d", "100-Day Pandemic Preparedness Rapid-Response saRNA Platform", "slate_blue", "muted_ochre", {"plat": "sarna_replicon"}, ["100-days-mission", "pandemic-prep"]),
        ("mrna_mosaic_heterologous", "Updated Variant-Matched Bivalent/Monovalent Seasonal mRNA Booster", "muted_ochre", "terracotta", {"plat": "mrna_construct"}, ["variant-booster", "bivalent"]),
        ("mrna_iv_transcribed_t7_cap", "Co-Transcriptional Clean-Cap1 In Vitro Transcription (IVT) mRNA", "sage_teal", "dusty_plum", {"plat": "mrna_construct"}, ["ivt", "cap-1"]),
    ]),

    # 36. Wastewater Surveillance & Environmental Epidemiology (25)
    ("wastewater_surveillance_network", "Wastewater & Environmental Surveillance", "labware-assays", ["wastewater-surveillance", "wbe", "early-warning", "epidemiology", "rt-dpcr"], ["OBI:0000070", "NCIT:C17103"], [
        ("wbe_sewershed_early_warning", "Community Sewershed Viral Load Leading Clinical Hospitalizations", "slate_blue", "terracotta", {"mode": "sewershed_trend"}, ["early-warning", "lead-time"]),
        ("wbe_sarscov2_variant_surge", "Wastewater SARS-CoV-2 RNA Surge Preceding Clinical Testing", "terracotta", "slate_blue", {"mode": "sewershed_trend"}, ["sars-cov-2", "sewershed"]),
        ("wbe_influenza_a_h5n1_detect", "Wastewater Surveillance Detecting Influenza A & H5 Subtype Signals", "muted_ochre", "terracotta", {"mode": "sewershed_trend"}, ["h5n1-wastewater", "influenza"]),
        ("wbe_poliovirus_silent_circ", "Environmental Wastewater Poliovirus Silent-Circulation Detection", "dusty_plum", "terracotta", {"mode": "sewershed_trend"}, ["polio-eradication", "c-vdpv"]),
        ("wbe_mpox_sewershed_monitor", "Mpox Clade I/II DNA Wastewater Sewershed Monitoring", "terracotta", "muted_ochre", {"mode": "sewershed_trend"}, ["mpox", "wastewater"]),
        ("wbe_rsv_respiratory_panel", "Multiplex Respiratory Virus (SARS/Flu/RSV) Wastewater Dashboard", "sage_teal", "terracotta", {"mode": "sewershed_trend"}, ["multiplex-wbe", "rsv"]),
        ("wbe_norovirus_enteric_wave", "Enteric Norovirus & Enterovirus Seasonal Wastewater Tracking", "slate_blue", "sage_teal", {"mode": "sewershed_trend"}, ["norovirus", "enteric"]),
        ("wbe_airport_aircraft_lavat", "International Airport Aircraft-Lavatory Traveler Pathogen Surveillance", "dusty_plum", "slate_blue", {"mode": "sewershed_trend"}, ["airport-wbe", "border-surveillance"]),
        ("wbe_hospital_outflow_amr", "Hospital Effluent Surveillance for Emerging Pathogens & AMR Genes", "lab_graphite", "terracotta", {"mode": "sewershed_trend"}, ["hospital-effluent", "amr"]),
        ("wbe_campus_building_manhole", "Building-Level Manhole Sentinel Wastewater Early Outbreak Alert", "sage_teal", "muted_ochre", {"mode": "sewershed_trend"}, ["sentinel-node", "building"]),
        ("wbe_cryptic_lineage_detect", "Cryptic Chronic-Infection Viral Lineage Detected in Urban Sewage", "dusty_plum", "muted_ochre", {"mode": "sewershed_trend"}, ["cryptic-lineage", "sequencing"]),
        ("wbe_pmmov_fecal_normaliz", "PMMoV Pepper Mild Mottle Virus Fecal Flow-Rate Normalization", "sage_teal", "slate_blue", {"mode": "sewershed_trend"}, ["pmmov", "normalization"]),
        ("wbe_deconvolved_voc_area", "Tiled-Amplicon Wastewater Variant Deconvolution Time Series", "slate_blue", "dusty_plum", {"mode": "sewershed_trend"}, ["lineage-deconvolution", "amplicon"]),
        ("wbe_24h_composite_autosamp", "24-Hour Refrigerated Composite Wastewater Autosampler Workflow", "slate_blue", "sage_teal", {"mode": "concentration_workflow"}, ["composite-sampler", "collection"]),
        ("wbe_moore_swab_passive", "Passive Moore-Swab Gauze Trap Viral Capture in Sewer Stream", "muted_ochre", "sage_teal", {"mode": "concentration_workflow"}, ["moore-swab", "passive-sampling"]),
        ("wbe_peg_precipitation_conc", "PEG-8000 / NaCl Viral Particle Precipitation Concentration", "slate_blue", "muted_ochre", {"mode": "concentration_workflow"}, ["peg-concentration", "extraction"]),
        ("wbe_centrifugal_ultrafilt", "Centrifugal Ultrafiltration (10-100 kDa) Viral RNA Enrichment", "sage_teal", "slate_blue", {"mode": "concentration_workflow"}, ["ultrafiltration", "enrichment"]),
        ("wbe_nanotrap_magnetic_bead", "Hydrogel Affinity Magnetic-Bead Viral Capture from Raw Sewage", "dusty_plum", "terracotta", {"mode": "concentration_workflow"}, ["magnetic-capture", "automation"]),
        ("wbe_settled_solids_sludge", "Primary Settled Wastewater Solids Partitioning for Enveloped Viruses", "lab_graphite", "muted_ochre", {"mode": "concentration_workflow"}, ["settled-solids", "sludge"]),
        ("wbe_multiplex_rt_dpcr", "Inhibitor-Tolerant Multiplex Droplet Digital RT-dPCR Quantification", "terracotta", "slate_blue", {"mode": "concentration_workflow"}, ["rt-dpcr", "absolute-quant"]),
        ("wbe_hybrid_capture_metagen", "Hybrid-Capture Viral Metagenomics for Pathogen-Agnostic WBE", "dusty_plum", "sage_teal", {"mode": "concentration_workflow"}, ["metagenomics", "pathogen-agnostic"]),
        ("wbe_bovine_milk_h5n1_surv", "Bulk-Tank Pasteurized Milk Surveillance for Mammalian H5N1", "muted_ochre", "terracotta", {"mode": "concentration_workflow"}, ["milk-surveillance", "one-health"]),
        ("wbe_air_sampler_aerosol", "Indoor Bioaerosol High-Volume Air-Filter Pathogen Surveillance", "sage_teal", "dusty_plum", {"mode": "concentration_workflow"}, ["bioaerosol", "air-sampling"]),
        ("wbe_spike_in_process_ctrl", "Bovine Coronavirus / Phi6 Spike-In Recovery Efficiency Control", "lab_graphite", "sage_teal", {"mode": "concentration_workflow"}, ["phi6-control", "qa-qc"]),
        ("wbe_global_sentinel_hub", "Global Linked Wastewater Sentinel Network Pandemic Radar", "slate_blue", "terracotta", {"mode": "sewershed_trend"}, ["global-surveillance", "preparedness"]),
    ]),

    # 37. Epidemiological SEIR & R0 Transmission Dynamics Curves (25)
    ("seir_r0_epidemic_curves", "SEIR & R0 Epidemiological Modeling", "signaling-arrows", ["seir", "r0", "epidemic-curve", "transmission", "pandemic-modeling"], ["NCIT:C17103", "STATO:0000000"], [
        ("epi_seir_classic_4comp", "Classic SEIR Compartmental Epidemic Wave (S, E, I, R)", "slate_blue", "terracotta", {"chart": "seir_waves"}, ["seir", "compartmental"]),
        ("epi_sir_high_r0_measles", "High-R0 (R0=12-18) Rapid Exhaustion SIR Epidemic Dynamics", "terracotta", "slate_blue", {"chart": "seir_waves"}, ["high-r0", "measles"]),
        ("epi_sirs_waning_immunity", "SIRS Waning-Immunity Endemic Recurrent Wave Dynamics", "dusty_plum", "terracotta", {"chart": "seir_waves"}, ["sirs", "waning-immunity"]),
        ("epi_seirv_vaccination_roll", "SEIRV Dynamic Mass-Vaccination Rollout Suppression Model", "sage_teal", "slate_blue", {"chart": "seir_waves"}, ["seirv", "vaccination"]),
        ("epi_exposed_latent_lag", "Exposed (E) Presymptomatic Latent Period Lag Before Peak I(t)", "muted_ochre", "terracotta", {"chart": "seir_waves"}, ["latent-period", "presymptomatic"]),
        ("epi_herd_immunity_threshold", "Herd Immunity Threshold (HIT = 1 - 1/R0) Turning Point", "sage_teal", "muted_ochre", {"chart": "seir_waves"}, ["herd-immunity", "hit"]),
        ("epi_endemic_equilibrium_re1", "Transition from Epidemic Surge (Rt > 1) to Endemic Equilibrium (Rt = 1)", "slate_blue", "sage_teal", {"chart": "seir_waves"}, ["rt-one", "endemic"]),
        ("epi_age_structured_contact", "Age-Structured Contact-Matrix Multi-Wave SEIR Model", "dusty_plum", "sage_teal", {"chart": "seir_waves"}, ["contact-matrix", "age-structured"]),
        ("epi_stochastic_extinction", "Stochastic Small-Outbreak Fade-Out vs Major Epidemic Takeoff", "lab_graphite", "terracotta", {"chart": "seir_waves"}, ["stochastic", "fade-out"]),
        ("epi_flatten_curve_capacity", "Flattening the Curve: Unmitigated Surge vs Healthcare Capacity Line", "slate_blue", "terracotta", {"chart": "flatten_curve"}, ["flatten-the-curve", "icu-capacity"]),
        ("epi_npi_early_vs_late_lock", "Impact of Early vs Delayed Non-Pharmaceutical Interventions (NPIs)", "sage_teal", "terracotta", {"chart": "flatten_curve"}, ["npi", "early-intervention"]),
        ("epi_re_below_one_control", "Driving Effective Reproduction Number (Re < 1) Below Epidemic Threshold", "sage_teal", "slate_blue", {"chart": "flatten_curve"}, ["re-control", "suppression"]),
        ("epi_test_trace_isolate_drop", "Test-Trace-Isolate (TTI) Reducing Peak Incidence & Total Attack Rate", "slate_blue", "muted_ochre", {"chart": "flatten_curve"}, ["tti", "contact-tracing"]),
        ("epi_antiviral_postexp_curve", "Early Antiviral Prophylaxis & Treatment Blunting Hospitalization Peak", "dusty_plum", "sage_teal", {"chart": "flatten_curve"}, ["antiviral-mitigation", "peak-reduction"]),
        ("epi_serial_interval_dist", "Generation Time vs Serial Interval Probability Distribution", "muted_ochre", "slate_blue", {"chart": "flatten_curve"}, ["serial-interval", "generation-time"]),
        ("epi_double_wave_relaxation", "Bimodal Resurgence Wave After Premature Control Relaxation", "terracotta", "dusty_plum", {"chart": "flatten_curve"}, ["second-wave", "resurgence"]),
        ("epi_seasonal_forcing_winter", "Winter Seasonal Forcing Driving Annual Respiratory Virus Peaks", "slate_blue", "dusty_plum", {"chart": "flatten_curve"}, ["seasonality", "forcing"]),
        ("epi_superspreading_low_k", "Overdispersed Superspreading Tree (Dispersion k < 0.2, 80/20 Rule)", "terracotta", "slate_blue", {"chart": "superspreader_tree"}, ["superspreading", "dispersion-k"]),
        ("epi_backward_contact_trace", "Backward Contact Tracing Targeting High-Degree Superspreader Hubs", "sage_teal", "terracotta", {"chart": "superspreader_tree"}, ["backward-tracing", "cluster"]),
        ("epi_ring_vaccination_ebola", "Ring Vaccination Containment Around Index Case & Contacts-of-Contacts", "sage_teal", "muted_ochre", {"chart": "superspreader_tree"}, ["ring-vaccination", "ebola"]),
        ("epi_homogeneous_r0_branch", "Homogeneous Branching Process vs Heterogeneous Cluster Outbreak", "slate_blue", "dusty_plum", {"chart": "superspreader_tree"}, ["branching-process", "r0"]),
        ("epi_nosocomial_amplific", "Nosocomial Hospital-Cluster Transmission Amplification Tree", "dusty_plum", "terracotta", {"chart": "superspreader_tree"}, ["nosocomial", "infection-control"]),
        ("epi_household_secondary_ar", "Household Secondary Attack Rate (SAR) Transmission Star", "muted_ochre", "slate_blue", {"chart": "superspreader_tree"}, ["secondary-attack-rate", "household"]),
        ("epi_quarantine_chain_break", "Targeted Isolation Breaking Secondary & Tertiary Transmission Chains", "lab_graphite", "sage_teal", {"chart": "superspreader_tree"}, ["chain-break", "quarantine"]),
        ("epi_stuttering_spillover_r", "Subcritical Stuttering Zoonotic Chains (R0 < 1) Risking Adaptation", "terracotta", "muted_ochre", {"chart": "superspreader_tree"}, ["stuttering-chain", "spillover"]),
    ]),

    # 38. Phylogenetic Variant Tracking, Muller Sweeps & Zoonotic Spillover (25)
    ("phylogenetic_variant_tracking", "Genomic Epidemiology & Phylodynamics", "signaling-arrows", ["phylogenetics", "genomic-surveillance", "voc", "muller-plot", "spillover"], ["NCIT:C17103", "EDAM:topic_3293"], [
        ("phylo_time_resolved_voc", "Time-Resolved Viral Phylogeny Highlighting Emerging VOC Clade", "slate_blue", "terracotta", {"view": "clade_tree"}, ["phylodynamics", "voc"]),
        ("phylo_long_saltation_branch", "Long Unsampled Saltation Branch Preceding Convergent Variant", "terracotta", "slate_blue", {"view": "clade_tree"}, ["saltation-branch", "omicron-like"]),
        ("phylo_molecular_clock_rate", "Strict vs Relaxed Molecular Clock Substitution-Rate Tree", "sage_teal", "slate_blue", {"view": "clade_tree"}, ["molecular-clock", "root-to-tip"]),
        ("phylo_influenza_cactus_tree", "Influenza H3N2 Trunk-and-Sidebranch Cactus-Like Antigenic Tree", "muted_ochre", "terracotta", {"view": "clade_tree"}, ["cactus-tree", "h3n2"]),
        ("phylo_transmission_cluster", "Genomic Outbreak Investigation Linking Epidemiological Cluster", "dusty_plum", "sage_teal", {"view": "clade_tree"}, ["outbreak-genomics", "cluster"]),
        ("phylo_phylodynamic_skyline", "Bayesian Coalescent Effective Population Size (Ne) Clade Expansion", "slate_blue", "dusty_plum", {"view": "clade_tree"}, ["coalescent", "skyline"]),
        ("phylo_recomb_breakpoint_tree", "Discordant Gene Trees Revealing Viral Recombination Breakpoint", "terracotta", "sage_teal", {"view": "clade_tree"}, ["recombination-tree", "discordance"]),
        ("phylo_vaccine_strain_select", "WHO Bi-Annual Influenza Vaccine Strain Selection Clade Forecast", "sage_teal", "muted_ochre", {"view": "clade_tree"}, ["strain-selection", "forecast"]),
        ("phylo_global_phylogeography", "Phylogeographic Multi-Introduction Viral Dispersal Tree", "lab_graphite", "terracotta", {"view": "clade_tree"}, ["phylogeography", "dispersal"]),
        ("muller_voc_clonal_sweep", "Muller Plot: Successive Viral Variant Selective Sweeps (0-100%)", "slate_blue", "terracotta", {"view": "muller_sweep"}, ["muller-plot", "selective-sweep"]),
        ("muller_growth_advantage_voc", "Logistic Growth Advantage Driving Rapid VOC Replacement Sweep", "terracotta", "muted_ochre", {"view": "muller_sweep"}, ["growth-advantage", "fitness"]),
        ("muller_co_circulating_soup", "Variant-Soup Co-Circulation of Convergent Immune-Escape Sublineages", "dusty_plum", "sage_teal", {"view": "muller_sweep"}, ["variant-soup", "convergent"]),
        ("muller_intrahost_bottleneck", "Narrow Transmission Bottleneck Resetting Intra-Host Variant Frequencies", "sage_teal", "slate_blue", {"view": "muller_sweep"}, ["bottleneck", "intra-host"]),
        ("muller_antiviral_resist_sweep", "Drug-Resistant Viral Mutant Sweeping Under Monotherapy Selection", "muted_ochre", "terracotta", {"view": "muller_sweep"}, ["resistance-sweep", "selection"]),
        ("muller_phage_bacteria_arms", "Coevolutionary Phage-Host Sweep & Counter-Defense Dynamics", "lab_graphite", "sage_teal", {"view": "muller_sweep"}, ["coevolution", "red-queen"]),
        ("muller_seasonal_flu_clades", "Co-Circulating Influenza A/H1N1, A/H3N2 & B Clade Turnover", "slate_blue", "muted_ochre", {"view": "muller_sweep"}, ["clade-turnover", "seasonal"]),
        ("spillover_bat_bridge_human", "Zoonotic Spillover Cascade: Wildlife Reservoir -> Bridge Host -> Human", "slate_blue", "terracotta", {"view": "zoonotic_spillover"}, ["zoonotic-spillover", "one-health"]),
        ("spillover_reverse_zoonosis", "Reverse Zoonosis (Spillback) Establishing Wildlife Viral Reservoir", "dusty_plum", "terracotta", {"view": "zoonotic_spillover"}, ["spillback", "reverse-zoonosis"]),
        ("spillover_avian_dairy_human", "Avian H5N1 Cross-Species Spillover via Mammalian Livestock Bridge", "terracotta", "muted_ochre", {"view": "zoonotic_spillover"}, ["h5n1-spillover", "livestock"]),
        ("spillover_ecological_barrier", "Alignment of Ecological, Exposure & Cellular Compatibility Barriers", "sage_teal", "terracotta", {"view": "zoonotic_spillover"}, ["swiss-cheese-spillover", "barriers"]),
        ("spillover_nipah_fruit_bat", "Pteropus Fruit Bat -> Date-Palm Sap / Swine -> Human Nipah Spillover", "muted_ochre", "dusty_plum", {"view": "zoonotic_spillover"}, ["nipah-spillover", "bat"]),
        ("spillover_rodent_arenavirus", "Mastomys Rodent Reservoir Aerosol Spillover of Lassa/Hantavirus", "lab_graphite", "terracotta", {"view": "zoonotic_spillover"}, ["rodent-reservoir", "hantavirus"]),
        ("spillover_mosquito_sylvatic", "Sylvatic-to-Urban Arbovirus Spillover (Dengue/Yellow Fever/Zika)", "sage_teal", "muted_ochre", {"view": "zoonotic_spillover"}, ["sylvatic-cycle", "arbovirus"]),
        ("spillover_wet_market_inter", "Live-Animal Interface Multi-Species Viral Spillover Hotspot", "terracotta", "slate_blue", {"view": "zoonotic_spillover"}, ["interface", "hotspot"]),
        ("spillover_one_health_triad", "One-Health Integrated Human-Animal-Environment Surveillance Triad", "sage_teal", "slate_blue", {"view": "zoonotic_spillover"}, ["one-health", "preparedness"]),
    ]),

    # 39. BSL-3 / BSL-4 High-Containment Biosafety Workflows (25)
    ("bsl3_bsl4_containment_workflow", "BSL-3 & BSL-4 High-Containment Biosafety", "labware-assays", ["bsl-3", "bsl-4", "biosafety", "hepa", "containment"], ["NCIT:C16343", "OBI:0000968"], [
        ("bsl3_bsc_class2_a2_laminar", "Class II Type A2 Biosafety Cabinet Vertical Laminar HEPA Airflow", "slate_blue", "sage_teal", {"mode": "bsc_hepa"}, ["class-ii-bsc", "laminar-flow"]),
        ("bsl3_bsc_class2_b2_exhaust", "Class II Type B2 100% Hard-Ducted Exhaust Biosafety Cabinet", "slate_blue", "terracotta", {"mode": "bsc_hepa"}, ["hard-ducted", "b2-bsc"]),
        ("bsl4_class3_glovebox_line", "BSL-4 Class III Gas-Tight Negative-Pressure Glovebox Line", "terracotta", "slate_blue", {"mode": "bsc_hepa"}, ["class-iii-bsc", "glovebox"]),
        ("bsc_hepa_h14_pleated_filter", "Dual In-Series H14 HEPA Filtration (99.995% MPPS Capture)", "sage_teal", "slate_blue", {"mode": "bsc_hepa"}, ["hepa-h14", "exhaust"]),
        ("bsc_front_air_curtain_sash", "Calibrated BSC Sash Air-Curtain Protecting Operator & Sample", "muted_ochre", "slate_blue", {"mode": "bsc_hepa"}, ["air-curtain", "sash"]),
        ("bsc_uvc_vhp_decontamination", "Vaporized Hydrogen Peroxide (VHP) Biosafety Cabinet Decontamination", "dusty_plum", "sage_teal", {"mode": "bsc_hepa"}, ["vhp", "decontamination"]),
        ("bsc_aerosol_centrifuge_cup", "Sealed Aerosol-Tight Centrifuge Safety Rotor Loaded Inside BSC", "lab_graphite", "sage_teal", {"mode": "bsc_hepa"}, ["aerosol-containment", "centrifuge"]),
        ("bsc_viral_inactivation_lysis", "Validated Chaotropic/Heat Viral Inactivation Checkpoint Inside BSC", "terracotta", "muted_ochre", {"mode": "bsc_hepa"}, ["inactivation", "sop"]),
        ("bsl3_neg_pressure_cascade", "BSL-3 Negative-Pressure Directional Airflow Cascade (0 -> -15 -> -45 Pa)", "slate_blue", "terracotta", {"mode": "negative_pressure_suite"}, ["negative-pressure", "airflow-cascade"]),
        ("bsl3_anteroom_airlock_inter", "Interlocked Double-Door Anteroom Airlock & Pressure Differential Gauge", "sage_teal", "slate_blue", {"mode": "negative_pressure_suite"}, ["airlock", "interlock"]),
        ("bsl4_pass_through_autoclave", "BSL-4 Double-Door Pass-Through Bioseal Autoclave Sterilization", "terracotta", "muted_ochre", {"mode": "negative_pressure_suite"}, ["pass-through-autoclave", "bioseal"]),
        ("bsl4_chemical_dunk_tank", "BSL-4 Disinfectant Pass-Through Chemical Dunk Tank Transfer", "dusty_plum", "sage_teal", {"mode": "negative_pressure_suite"}, ["dunk-tank", "transfer"]),
        ("bsl4_effluent_decon_system", "BSL-4 Thermal Effluent Decontamination System (EDS) Kill Tank", "lab_graphite", "terracotta", {"mode": "negative_pressure_suite"}, ["eds", "effluent-decon"]),
        ("bsl3_abs3_ivc_cage_rack", "ABSL-3 Individually Ventilated Negative-Pressure Animal Containment", "muted_ochre", "slate_blue", {"mode": "negative_pressure_suite"}, ["absl-3", "ivc-rack"]),
        ("bsl3_dual_hepa_bag_in_out", "Bag-In / Bag-Out Safe-Change Dual HEPA Exhaust Plenum", "sage_teal", "terracotta", {"mode": "negative_pressure_suite"}, ["bag-in-bag-out", "hepa"]),
        ("bsl3_fail_safe_backup_hvac", "Redundant N+1 Backup Exhaust Fan & Emergency Power Interlock", "slate_blue", "lab_graphite", {"mode": "negative_pressure_suite"}, ["hvac-redundancy", "fail-safe"]),
        ("bsl4_positive_pressure_suit", "BSL-4 Positive-Pressure Encapsulated Containment Suit & Air Line", "terracotta", "slate_blue", {"mode": "bsl4_suit"}, ["positive-pressure-suit", "bsl-4"]),
        ("bsl4_chemical_decon_shower", "BSL-4 Exit Chemical Disinfectant Suit Decontamination Shower", "sage_teal", "terracotta", {"mode": "bsl4_suit"}, ["chemical-shower", "doffing"]),
        ("bsl4_umbilical_breathing_air", "BSL-4 Overhead Coiled Grade-D Breathing Air Umbilical Supply", "slate_blue", "muted_ochre", {"mode": "bsl4_suit"}, ["umbilical-air", "bsl-4"]),
        ("bsl3_papr_respirator_ppe", "BSL-3 Powered Air-Purifying Respirator (PAPR) Hood & Double Gloves", "sage_teal", "slate_blue", {"mode": "bsl4_suit"}, ["papr", "bsl-3-ppe"]),
        ("bsl4_two_person_buddy_rule", "BSL-4 Two-Person Buddy System & Continuous Biosafety Monitoring", "dusty_plum", "terracotta", {"mode": "bsl4_suit"}, ["buddy-rule", "biosecurity"]),
        ("bsl4_suit_pressure_integrity", "Pre-Entry BSL-4 Suit Overpressure Leak-Integrity Check", "muted_ochre", "sage_teal", {"mode": "bsl4_suit"}, ["integrity-check", "qa"]),
        ("bsl_un2814_triple_packaging", "UN2814 Category-A Infectious Substance Triple-Layer Transport", "terracotta", "lab_graphite", {"mode": "negative_pressure_suite"}, ["un2814", "category-a"]),
        ("bsl_biorisk_iso35001_audit", "Institutional Biorisk Management & Select-Agent Inventory Control", "lab_graphite", "slate_blue", {"mode": "bsc_hepa"}, ["biorisk", "biosecurity"]),
        ("bsl4_field_mobile_glovebox", "Rapid-Deployable Outbreak Field Mobile Containment Isolator", "sage_teal", "muted_ochre", {"mode": "bsc_hepa"}, ["field-lab", "outbreak-response"]),
    ]),

    # 40. Serology, PRNT Plaque Reduction, HAI & Neutralization Assays (25)
    ("serology_neutralization_assays", "Virology & Serology Neutralization Assays", "labware-assays", ["prnt", "neutralization", "hai-assay", "ic50", "serology"], ["OBI:0001613", "NCIT:C17126"], [
        ("prnt50_6well_serial_clear", "Plaque Reduction Neutralization Test (PRNT50) 6-Well Serial Clearing", "slate_blue", "terracotta", {"assay": "prnt_plate"}, ["prnt50", "plaque-assay"]),
        ("prnt90_high_stringency", "High-Stringency PRNT90 Live-Virus Neutralization 6-Well Plate", "slate_blue", "sage_teal", {"assay": "prnt_plate"}, ["prnt90", "live-virus"]),
        ("frnt_focus_reduction_plate", "Focus Reduction Neutralization Test (FRNT) Immunostained Foci", "dusty_plum", "terracotta", {"assay": "prnt_plate"}, ["frnt", "immunofocus"]),
        ("plaque_purification_clone", "Viral Plaque Assay PFU/mL Titration & Single-Clone Isolation", "sage_teal", "slate_blue", {"assay": "prnt_plate"}, ["pfu", "titration"]),
        ("plaque_small_attenuated", "Small-Plaque Attenuated Vaccine Candidate Phenotype Assay", "muted_ochre", "sage_teal", {"assay": "prnt_plate"}, ["attenuation", "plaque-size"]),
        ("plaque_syncytia_giant_cell", "Viral Syncytia Giant-Cell Cytopathic Effect (CPE) Monolayer Assay", "terracotta", "dusty_plum", {"assay": "prnt_plate"}, ["syncytia", "cpe"]),
        ("phage_spot_plaque_lawn", "Bacteriophage Double-Agar-Overlay Bacterial Lawn Plaque Titration", "sage_teal", "muted_ochre", {"assay": "prnt_plate"}, ["phage-plaque", "double-agar"]),
        ("tcid50_reed_muench_cpe", "TCID50 Endpoint-Dilution Viral Infectivity Cytopathic Assay", "lab_graphite", "slate_blue", {"assay": "prnt_plate"}, ["tcid50", "endpoint"]),
        ("pseudovirus_nt50_ic50_curve", "Pseudovirus Neutralization Sigmoidal Dose-Response Curve (NT50/IC50)", "slate_blue", "terracotta", {"assay": "ic50_curve"}, ["pseudovirus", "nt50", "ic50"]),
        ("variant_escape_fold_drop", "Variant Immune-Escape Rightward IC50 Fold-Drop Neutralization Shift", "terracotta", "slate_blue", {"assay": "ic50_curve"}, ["fold-drop", "immune-escape"]),
        ("bnab_potency_breadth_curve", "Broadly Neutralizing Antibody (bnAb) Sub-Nanomolar IC50 Potency Curve", "sage_teal", "terracotta", {"assay": "ic50_curve"}, ["bnab-ic50", "potency"]),
        ("antiviral_ec50_cc50_si", "Antiviral EC50 Inhibition vs CC50 Cytotoxicity Selectivity Index Curve", "dusty_plum", "sage_teal", {"assay": "ic50_curve"}, ["ec50", "selectivity-index"]),
        ("synergy_cocktail_ic50_shift", "Non-Competing Antibody Cocktail Synergistic IC50 Left-Shift", "sage_teal", "muted_ochre", {"assay": "ic50_curve"}, ["cocktail-synergy", "mab"]),
        ("elisa_endpoint_igg_titer", "Antigen-Binding ELISA Sigmoidal Endpoint IgG Titer Curve", "muted_ochre", "slate_blue", {"assay": "ic50_curve"}, ["elisa", "binding-titer"]),
        ("bli_spr_kd_kinetics_curve", "Biolayer Interferometry (BLI) / SPR Fab-Trimer Binding Kinetics Curve", "slate_blue", "dusty_plum", {"assay": "ic50_curve"}, ["bli", "spr", "kd-affinity"]),
        ("avidity_urea_elution_curve", "Urea-Chaotrope Antibody Avidity Maturation Index Curve", "dusty_plum", "muted_ochre", {"assay": "ic50_curve"}, ["avidity-index", "maturation"]),
        ("correlate_protection_curve", "Correlate of Protection: Neutralizing Titer vs Vaccine Efficacy Curve", "sage_teal", "terracotta", {"assay": "ic50_curve"}, ["correlate-of-protection", "ve"]),
        ("hai_uwell_button_vs_mat", "Hemagglutination Inhibition (HAI) U-Bottom Plate: RBC Button vs Mat", "terracotta", "slate_blue", {"assay": "hai_uwell"}, ["hai-assay", "rbc-button"]),
        ("hai_1to40_protective_titer", "Influenza HAI 1:40 Seroprotection Cutoff Serial Microtiter Plate", "slate_blue", "terracotta", {"assay": "hai_uwell"}, ["hai-40", "seroprotection"]),
        ("ella_neuraminidase_inhib", "Enzyme-Linked Lectin Assay (ELLA) Neuraminidase-Inhibition Plate", "sage_teal", "terracotta", {"assay": "hai_uwell"}, ["ella", "ni-titer"]),
        ("microneutralization_96well", "High-Throughput 96-Well Viral Microneutralization (MN) Assay Plate", "dusty_plum", "slate_blue", {"assay": "hai_uwell"}, ["microneutralization", "mn-assay"]),
        ("adcc_nk_reporter_plate", "Fc-Effector Antibody-Dependent Cellular Cytotoxicity (ADCC) Plate", "muted_ochre", "terracotta", {"assay": "hai_uwell"}, ["adcc-assay", "fc-effector"]),
        ("adcp_monocyte_phago_plate", "Antibody-Dependent Cellular Phagocytosis (ADCP) Microplate Assay", "sage_teal", "muted_ochre", {"assay": "hai_uwell"}, ["adcp", "phagocytosis"]),
        ("elispot_ifng_tcell_plate", "Antigen-Specific IFN-Gamma T-Cell ELISpot Well Readout", "slate_blue", "sage_teal", {"assay": "hai_uwell"}, ["elispot", "t-cell-assay"]),
        ("multiplex_serology_bead", "Multiplex Pan-Virus Fluorescent Microsphere Bead Serosurveillance Assay", "dusty_plum", "sage_teal", {"assay": "hai_uwell"}, ["serosurveillance", "multiplex"]),
    ]),
])


# =============================================================================
# STRICT CONSERVATIVE GEOMETRY, BOUNDS, LINT & COLORLESS-HASH VALIDATOR
# =============================================================================

def _path_bbox_conservative(d: str) -> Tuple[float, float, float, float]:
    xs: List[float] = []
    ys: List[float] = []
    tokens = [m.group(0) for m in PATH_TOKEN_RE.finditer(d)]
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
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            x, y = float(tokens[i + 5]), float(tokens[i + 6])
            xs.extend([cx, x]); ys.extend([cy, y])
            # Conservative midpoint arc bulge guard
            mx, my = 0.5 * (cx + x), 0.5 * (cy + y)
            xs.extend([mx, x]); ys.extend([my, y])
            cx, cy = x, y
            i += 7
        elif cmd == "a":
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            dx, dy = float(tokens[i + 5]), float(tokens[i + 6])
            # Circle-arc helper draws two half-arcs: M (cx-r, cy) a r r 0 1 0 2r 0 a r r 0 1 0 -2r 0
            cx_mid = cx + 0.5 * dx
            cy_mid = cy + 0.5 * dy
            xs.extend([cx, cx + dx, cx_mid - rx, cx_mid + rx])
            ys.extend([cy, cy + dy, cy_mid - ry, cy_mid + ry])
            cx += dx; cy += dy
            i += 7
        else:
            i += 1
    if not xs:
        return (64.0, 64.0, 64.0, 64.0)
    return (min(xs), min(ys), max(xs), max(ys))


def _rect_bbox(x: float, y: float, w: float, h: float, tf: str | None) -> Tuple[float, float, float, float]:
    corners = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    if tf:
        m = re.match(r"rotate\(\s*([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s*\)", tf.strip())
        if m:
            deg, rcx, rcy = float(m.group(1)), float(m.group(2)), float(m.group(3))
            rad = math.radians(deg)
            ca, sa = math.cos(rad), math.sin(rad)
            rot_c = []
            for px, py in corners:
                dx, dy = px - rcx, py - rcy
                rot_c.append((rcx + dx * ca - dy * sa, rcy + dx * sa + dy * ca))
            corners = rot_c
    return (
        min(c[0] for c in corners),
        min(c[1] for c in corners),
        max(c[0] for c in corners),
        max(c[1] for c in corners),
    )


def inspect_svg_geometry(svg_text: str) -> Tuple[int, Tuple[float, float, float, float]]:
    root = ET.fromstring(svg_text)
    min_x, min_y, max_x, max_y = 128.0, 128.0, 0.0, 0.0
    prims = 0
    for el in root.iter():
        tag = el.tag.split("}", 1)[-1].lower()
        if tag not in PRIMITIVE_TAGS:
            continue
        prims += 1
        a = el.attrib
        sw = float(a.get("stroke-width", "0") or 0) * 0.5
        if tag == "circle":
            cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
            bx0, by0, bx1, by1 = cx - r - sw, cy - r - sw, cx + r + sw, cy + r + sw
        elif tag == "ellipse":
            cx, cy, rx, ry = float(a["cx"]), float(a["cy"]), float(a["rx"]), float(a["ry"])
            if a.get("transform"):
                m = re.match(r"rotate\(\s*([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s*\)", a["transform"].strip())
                if m:
                    deg = math.radians(float(m.group(1)))
                    ux = math.hypot(rx * math.cos(deg), ry * math.sin(deg))
                    uy = math.hypot(rx * math.sin(deg), ry * math.cos(deg))
                else:
                    ux = uy = max(rx, ry)
            else:
                ux, uy = rx, ry
            bx0, by0, bx1, by1 = cx - ux - sw, cy - uy - sw, cx + ux + sw, cy + uy + sw
        elif tag == "rect":
            bx0, by0, bx1, by1 = _rect_bbox(float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"]), a.get("transform"))
            bx0 -= sw; by0 -= sw; bx1 += sw; by1 += sw
        elif tag == "line":
            x1, y1, x2, y2 = float(a["x1"]), float(a["y1"]), float(a["x2"]), float(a["y2"])
            bx0, by0, bx1, by1 = min(x1, x2) - sw, min(y1, y2) - sw, max(x1, x2) + sw, max(y1, y2) + sw
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in NUM_RE.findall(a.get("points", ""))]
            xs, ys = nums[0::2], nums[1::2]
            bx0, by0, bx1, by1 = min(xs) - sw, min(ys) - sw, max(xs) + sw, max(ys) + sw
        else:
            bx0, by0, bx1, by1 = _path_bbox_conservative(a.get("d", ""))
            bx0 -= sw; by0 -= sw; bx1 += sw; by1 += sw
        min_x = min(min_x, bx0); min_y = min(min_y, by0)
        max_x = max(max_x, bx1); max_y = max(max_y, by1)
    return prims, (min_x, min_y, max_x, max_y)


def build_and_validate() -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    used_archs: set[str] = set()
    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}

    id_errors: List[str] = []
    cat_errors: List[str] = []
    tm_errors: List[str] = []
    lint_errors: List[str] = []
    prim_errors: List[str] = []
    bound_errors: List[str] = []
    dup_errors: List[str] = []

    prim_min, prim_max = 999, 0
    g_min_x, g_min_y, g_max_x, g_max_y = 128.0, 128.0, 0.0, 0.0

    for g_idx, (arch, collection, default_cat, base_tags, base_onto, items) in enumerate(CATALOG_GROUPS):
        renderer = ARCHETYPE_RENDERERS[arch]
        used_archs.add(arch)
        for v_idx, (slug, title, pal_name, acc_name, cfg, extra_tags) in enumerate(items):
            iid = f"{PREFIX}{slug}"
            p = PALETTES[pal_name]
            s = PALETTES[acc_name]

            els = renderer(p, s, v_idx, cfg)

            svg_text = svg_doc(f"{iid} | {title} [{arch}]", els)

            # 1. ID checks
            if not iid.startswith(PREFIX) or not kit.VALID_ID_RE.match(iid):
                id_errors.append(f"invalid id '{iid}'")
            if iid in seen_ids:
                id_errors.append(f"duplicate id '{iid}'")
            seen_ids.add(iid)

            # 2. Category check
            cat = cfg.get("category", default_cat)
            if cat not in VALID_VISUAL_CATEGORIES:
                cat_errors.append(f"{iid}: invalid category '{cat}'")

            # 3. Trademark firewall
            tm = check_trademark(iid, title, "FigSmith Editorial")
            if tm:
                tm_errors.append(f"{iid} ({title}): trademark '{tm}'")

            # 4. Strict editorial SVG linter
            errs = kit.lint_svg_str(svg_text)
            if errs:
                lint_errors.append(f"{iid}: {'; '.join(errs)}")

            # 5. Primitive count (8..50) & bounds [14, 14, 114, 114]
            prims, (x0, y0, x1, y1) = inspect_svg_geometry(svg_text)
            prim_min = min(prim_min, prims)
            prim_max = max(prim_max, prims)
            g_min_x = min(g_min_x, x0); g_min_y = min(g_min_y, y0)
            g_max_x = max(g_max_x, x1); g_max_y = max(g_max_y, y1)
            if not (8 <= prims <= 50):
                prim_errors.append(f"{iid} ({arch}): prims={prims} outside [8, 50]")
            if x0 < 14.0 or y0 < 14.0 or x1 > 114.0 or y1 > 114.0:
                bound_errors.append(f"{iid} ({arch}): bounds=({x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f})")

            # 6. Full, comment-stripped, and colorless geometry hash uniqueness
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

            # Combine deduplicated tags cleanly
            tags = list(dict.fromkeys([*base_tags, *extra_tags]))
            records.append({
                "id": iid,
                "title": title,
                "category": cat,
                "collection": collection,
                "palette": pal_name,
                "tags": tags,
                "ontology": list(base_onto),
                "license": "CC0-1.0",
                "svg": svg_text,
            })

    assert len(used_archs) >= 36, f"Expected >= 36 archetypes, got {len(used_archs)}"
    assert len(records) == TARGET_COUNT, f"Expected {TARGET_COUNT} icons, got {len(records)}"

    if id_errors or cat_errors or tm_errors or lint_errors or prim_errors or bound_errors or dup_errors:
        parts = []
        for label, lst in [
            ("ID errors", id_errors),
            ("Category errors", cat_errors),
            ("Trademark errors", tm_errors),
            ("Lint errors", lint_errors),
            ("Primitive count errors", prim_errors),
            ("Bounds errors", bound_errors),
            ("Duplicate hash errors", dup_errors),
        ]:
            if lst:
                parts.append(f"{label} ({len(lst)}): {lst[:10]}")
        raise AssertionError("\n".join(parts))

    stats = {
        "domain": DOMAIN_TITLE,
        "prefix": PREFIX,
        "icons": len(records),
        "archetypes": len(used_archs),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "id_collisions": 0,
        "unique_full_hashes": len(seen_full),
        "unique_geom_hashes": len(seen_geom),
        "unique_colorless_hashes": len(seen_colorless),
        "prim_min": prim_min,
        "prim_max": prim_max,
        "bounds_observed": [round(g_min_x, 2), round(g_min_y, 2), round(g_max_x, 2), round(g_max_y, 2)],
    }
    return records, stats


def write_v3_shard(records: List[Dict[str, Any]], stats: Dict[str, Any]) -> Dict[str, Any]:
    EXPANSION_V3_DIR.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(rec, ensure_ascii=False, separators=(",", ":")) for rec in records]
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(OUT_ZST)],
        input=raw_jsonl,
        check=True,
    )
    assert proc.returncode == 0
    zst_bytes = OUT_ZST.stat().st_size
    stats = dict(stats)
    stats["shard"] = str(OUT_ZST)
    stats["raw_mb"] = round(len(raw_jsonl) / (1024 * 1024), 3)
    stats["zst_kb"] = round(zst_bytes / 1024.0, 1)
    return stats


def main() -> int:
    records, stats = build_and_validate()
    summary = write_v3_shard(records, stats)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
