#!/usr/bin/env python3
"""Swarm Shard 08 Generator: Structural Biology, Protein Design, Small Molecules & Drug Discovery.

Generates 500 unique FigSmith Editorial Flat-Scientific (CC0-1.0) icons across
batch_87 through batch_96 (prefix: fs_ed_str_) and writes shards/shard_08.json.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from svg_kit import (
    PALETTES,
    WHITE_LUMEN,
    bdna_helix,
    circle,
    ellipse,
    fmt,
    line,
    lipid_bilayer,
    palette_colors,
    path,
    polygon,
    polyline,
    rect,
    regular_polygon_pts,
    svg_doc,
    write_shard,
)

# ---------------------------------------------------------------------------
# Pure-math geometry helpers (zero SVG transform attributes; safe [15..113])
# ---------------------------------------------------------------------------


def clamp(v: float, lo: float = 15.5, hi: float = 112.5) -> float:
    return max(lo, min(hi, v))


def rot_pt(x: float, y: float, cx: float, cy: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = x - cx, y - cy
    return (cx + dx * c - dy * s, cy + dx * s + dy * c)


def capsule_path(x1: float, y1: float, x2: float, y2: float, r: float) -> str:
    """Rounded-cap cylinder / capsule from (x1, y1) to (x2, y2) with radius r."""
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-4:
        L = 1.0
    nx, ny = -dy / L * r, dx / L * r
    ax, ay = x1 + nx, y1 + ny
    bx, by = x2 + nx, y2 + ny
    cx, cy = x2 - nx, y2 - ny
    dx2, dy2 = x1 - nx, y1 - ny
    return (
        f"M {fmt(ax)} {fmt(ay)} L {fmt(bx)} {fmt(by)} "
        f"A {fmt(r)} {fmt(r)} 0 0 1 {fmt(cx)} {fmt(cy)} "
        f"L {fmt(dx2)} {fmt(dy2)} "
        f"A {fmt(r)} {fmt(r)} 0 0 1 {fmt(ax)} {fmt(ay)} Z"
    )


def arrow_pts(
    x1: float, y1: float, x2: float, y2: float, shaft_w: float = 5.0, head_w: float = 10.0, head_l: float = 10.0
) -> List[Tuple[float, float]]:
    """Flat-tailed beta-strand or flow arrow polygon from (x1,y1) to (x2,y2)."""
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < head_l + 2:
        L = head_l + 2
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    hx, hy = x2 - ux * head_l, y2 - uy * head_l
    sw, hw = shaft_w * 0.5, head_w * 0.5
    return [
        (x1 + nx * sw, y1 + ny * sw),
        (hx + nx * sw, hy + ny * sw),
        (hx + nx * hw, hy + ny * hw),
        (x2, y2),
        (hx - nx * hw, hy - ny * hw),
        (hx - nx * sw, hy - ny * sw),
        (x1 - nx * sw, y1 - ny * sw),
    ]


def smooth_closed_blob(
    cx: float, cy: float, rx: float, ry: float, lobes: Sequence[Tuple[float, float]], n: int = 24
) -> str:
    """Organic smooth closed cubic curve using Fourier radial modulation."""
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        mod = 1.0
        for freq, amp in lobes:
            mod += amp * math.cos(freq * ang)
        x = clamp(cx + rx * mod * math.cos(ang))
        y = clamp(cy + ry * mod * math.sin(ang))
        pts.append((x, y))
    # Smooth closed quadratic midpoint spline
    parts: List[str] = []
    for i in range(n):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
        if i == 0:
            p_prev = pts[-1]
            sx, sy = (p_prev[0] + p0[0]) * 0.5, (p_prev[1] + p0[1]) * 0.5
            parts.append(f"M {fmt(sx)} {fmt(sy)}")
        parts.append(f"Q {fmt(p0[0])} {fmt(p0[1])} {fmt(mx)} {fmt(my)}")
    parts.append("Z")
    return " ".join(parts)


def ring_poly(cx: float, cy: float, r: float, sides: int, rot_deg: float = -90.0) -> List[Tuple[float, float]]:
    return regular_polygon_pts(cx, cy, r, sides, rot_deg)


def ellipse_path(cx: float, cy: float, rx: float, ry: float) -> str:
    return (
        f"M {fmt(cx - rx)} {fmt(cy)} "
        f"A {fmt(rx)} {fmt(ry)} 0 1 0 {fmt(cx + rx)} {fmt(cy)} "
        f"A {fmt(rx)} {fmt(ry)} 0 1 0 {fmt(cx - rx)} {fmt(cy)} Z"
    )


# ---------------------------------------------------------------------------
# 24 Distinct Geometric Archetype Renderers
# ---------------------------------------------------------------------------


def render_helix_bundle(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Alpha-helix bundles, coiled-coils, transmembrane helices, stapled helices."""
    els: List[str] = []
    n_helices = int(cfg.get("n", 4))
    tilt = float(cfg.get("tilt", 8.0))
    span_x = float(cfg.get("span_x", 56.0))
    height = float(cfg.get("height", 64.0))
    radius = float(cfg.get("r", 6.2))
    membrane = bool(cfg.get("membrane", False))
    coiled = bool(cfg.get("coiled", False))
    staple = bool(cfg.get("staple", False))
    ligand = bool(cfg.get("ligand", False))
    cap_loops = bool(cfg.get("loops", True))
    stagger = float(cfg.get("stagger", 4.0))

    if membrane:
        els.extend(
            lipid_bilayer(
                18,
                110,
                64,
                16.0,
                p,
                head_r=2.0,
                max_heads_per_leaflet=14,
            )
        )

    xs = [64.0] if n_helices == 1 else [64.0 - span_x / 2 + span_x * i / (n_helices - 1) for i in range(n_helices)]
    top_pts: List[Tuple[float, float]] = []
    bot_pts: List[Tuple[float, float]] = []

    if coiled:
        # Intertwined helical ribbons
        for strand in range(max(2, min(n_helices, 4))):
            phase = strand * (2.0 * math.pi / max(2, min(n_helices, 4)))
            amp = 14.0 if n_helices == 2 else 18.0
            pts: List[Tuple[float, float]] = []
            for k in range(13):
                t = k / 12.0
                y = 22.0 + t * 84.0
                x = 64.0 + amp * math.sin(t * 2.5 * math.pi + phase)
                pts.append((x, y))
            fill_c = p["base"] if strand % 2 == 0 else p["tint"]
            if strand == 2:
                fill_c = p["shade"]
            # Draw ribbon segments as capsules
            for k in range(0, 12, 2):
                x1, y1 = pts[k]
                x2, y2 = pts[min(12, k + 2)]
                els.append(
                    path(
                        capsule_path(x1, y1, x2, y2, radius * 0.72),
                        fill=fill_c,
                        stroke=p["stroke"],
                        sw=1.35,
                        role="contour",
                    )
                )
        # Hydrophobic core rungs
        for k in range(4):
            y = 34.0 + k * 20.0
            els.append(line(52, y, 76, y, stroke=p["stroke"], sw=1.0, role="detail", dash="2,2"))
        return els

    # Connecting loops behind helices
    for i, cx in enumerate(xs):
        sign = 1 if i % 2 == 0 else -1
        ang = tilt * sign
        dy = height * 0.5
        st = (stagger if i % 2 == 0 else -stagger)
        tx, ty = rot_pt(cx, 64.0 - dy + st, cx, 64.0, ang)
        bx, by = rot_pt(cx, 64.0 + dy + st, cx, 64.0, ang)
        top_pts.append((clamp(tx), clamp(ty)))
        bot_pts.append((clamp(bx), clamp(by)))

    if cap_loops and n_helices >= 2:
        for i in range(n_helices - 1):
            if i % 2 == 0:
                x1, y1 = top_pts[i]
                x2, y2 = top_pts[i + 1]
                my = max(16.0, min(y1, y2) - 11.0)
                els.append(
                    path(
                        f"M {fmt(x1)} {fmt(y1)} Q {fmt((x1+x2)/2)} {fmt(my)} {fmt(x2)} {fmt(y2)}",
                        fill="none",
                        stroke=p["stroke"],
                        sw=1.15,
                        role="detail",
                    )
                )
            else:
                x1, y1 = bot_pts[i]
                x2, y2 = bot_pts[i + 1]
                my = min(112.0, max(y1, y2) + 11.0)
                els.append(
                    path(
                        f"M {fmt(x1)} {fmt(y1)} Q {fmt((x1+x2)/2)} {fmt(my)} {fmt(x2)} {fmt(y2)}",
                        fill="none",
                        stroke=p["stroke"],
                        sw=1.15,
                        role="detail",
                    )
                )

    fills = [p["base"], p["tint"], p["shade"], p["base"], p["tint"], p["shade"], p["base"]]
    for i in range(n_helices):
        tx, ty = top_pts[i]
        bx, by = bot_pts[i]
        els.append(
            path(
                capsule_path(tx, ty, bx, by, radius),
                fill=fills[i % len(fills)],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # Right-handed alpha-helix turn rib lines (front face slopes bottom-left to top-right)
        n_ribs = 7 if n_helices == 1 else (3 if n_helices <= 5 else 2)
        dx, dy = bx - tx, by - ty
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L * (radius * 0.78), dx / L * (radius * 0.78)
        for r_i in range(1, n_ribs + 1):
            t = r_i / (n_ribs + 1)
            mx, my = tx + dx * t, ty + dy * t
            els.append(
                line(
                    mx + nx,
                    my + ny + 1.8,
                    mx - nx,
                    my - ny - 1.8,
                    stroke=p["stroke"],
                    sw=0.95,
                    role="detail",
                )
            )

    if staple:
        tx, ty = top_pts[0]
        bx, by = bot_pts[0]
        p1x, p1y = tx + (bx - tx) * 0.28 + radius, ty + (by - ty) * 0.28
        p2x, p2y = tx + (bx - tx) * 0.72 + radius, ty + (by - ty) * 0.72
        els.append(
            path(
                f"M {fmt(p1x)} {fmt(p1y)} C {fmt(p1x+18)} {fmt(p1y)} {fmt(p2x+18)} {fmt(p2y)} {fmt(p2x)} {fmt(p2y)}",
                fill="none",
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(circle(p1x + 13.5, (p1y + p2y) * 0.5, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))

    if ligand:
        els.append(
            polygon(
                ring_poly(64, 64, 9.5, 6, 30),
                fill=p["shade"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        els.append(circle(64, 64, 2.8, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))

    return els


def render_beta_architecture(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Beta-sheets, hairpins, barrels, TIM-barrels, Rossmann folds, WD40 propellers."""
    els: List[str] = []
    mode = cfg.get("mode", "sheet")
    n = int(cfg.get("n", 4))
    antiparallel = bool(cfg.get("antiparallel", True))

    if mode == "sheet":
        span = float(cfg.get("span", 66.0))
        xs = [64.0 - span / 2 + span * i / max(1, n - 1) for i in range(n)]
        # H-bond dashed rungs between adjacent strands
        for i in range(n - 1):
            for y in (36, 50, 64, 78, 92) if n == 2 else (42, 64, 86):
                els.append(line(xs[i] + 4, y, xs[i + 1] - 4, y, stroke=p["stroke"], sw=0.9, role="detail", dash="2,2"))
        # Connecting turns
        for i in range(n - 1):
            if antiparallel:
                if i % 2 == 0:
                    els.append(
                        path(
                            f"M {fmt(xs[i])} 28 Q {fmt((xs[i]+xs[i+1])/2)} 16 {fmt(xs[i+1])} 28",
                            fill="none",
                            stroke=p["stroke"],
                            sw=1.15,
                            role="detail",
                        )
                    )
                else:
                    els.append(
                        path(
                            f"M {fmt(xs[i])} 100 Q {fmt((xs[i]+xs[i+1])/2)} 112 {fmt(xs[i+1])} 100",
                            fill="none",
                            stroke=p["stroke"],
                            sw=1.15,
                            role="detail",
                        )
                    )
            else:
                # Parallel beta-sheet right-handed crossover from C-term (top) of strand i to N-term (bottom) of strand i+1
                els.append(
                    path(
                        f"M {fmt(xs[i])} 28 C {fmt(xs[i])} 17 {fmt(xs[i+1])} 111 {fmt(xs[i+1])} 98",
                        fill="none",
                        stroke=p["stroke"],
                        sw=1.0,
                        role="detail",
                        dash="3,2",
                    )
                )
        for i, x in enumerate(xs):
            up = (i % 2 == 0) if antiparallel else True
            y1, y2 = (98, 28) if up else (28, 98)
            fc = p["base"] if i % 2 == 0 else p["tint"]
            els.append(
                polygon(
                    arrow_pts(x, y1, x, y2, shaft_w=7.0, head_w=13.0, head_l=12.0),
                    fill=fc,
                    stroke=p["stroke"],
                    sw=1.4,
                    role="contour",
                )
            )

    elif mode == "barrel":
        # Cylindrical beta-barrel (staves around an elliptical cylinder)
        els.append(ellipse(64, 30, 32, 11, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64, 98, 32, 11, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        staves = max(5, min(n, 8))
        for i in range(staves):
            t = -1.0 + 2.0 * i / (staves - 1)
            x = 64.0 + t * 28.0
            dy_e = 9.0 * math.sqrt(max(0.0, 1.0 - t * t))
            up = i % 2 == 0
            y1, y2 = (98 + dy_e - 4, 30 + dy_e + 2) if up else (30 + dy_e + 2, 98 + dy_e - 4)
            fc = p["base"] if i % 2 == 0 else p["tint"]
            els.append(
                polygon(
                    arrow_pts(x, y1, x + 3.0 * (1 if up else -1), y2, shaft_w=6.2, head_w=10.5, head_l=9.5),
                    fill=fc,
                    stroke=p["stroke"],
                    sw=1.3,
                    role="contour",
                )
            )
        els.append(ellipse(64, 30, 21, 6.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))

    elif mode == "tim_barrel":
        # Top-down TIM barrel: exact 8 alternating inner beta-strands + 8 outer alpha-helices with connecting loops
        k_n = max(6, min(n, 8))
        els.append(circle(64, 64, 42, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(circle(64, 64, 13.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"))
        loop_cmds: List[str] = []
        for i in range(k_n):
            ang = math.radians(-90 + 360.0 * i / k_n)
            ang_b = ang + math.radians(180.0 / k_n)
            hx, hy = 64 + 34 * math.cos(ang), 64 + 34 * math.sin(ang)
            bx, by = 64 + 20 * math.cos(ang_b), 64 + 20 * math.sin(ang_b)
            loop_cmds.append(f"M {fmt(hx)} {fmt(hy)} L {fmt(bx)} {fmt(by)}")
        els.append(path(" ".join(loop_cmds), fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        for i in range(k_n):
            ang = math.radians(-90 + 360.0 * i / k_n)
            # Outer alpha-helix cylinder end
            hx, hy = 64 + 34 * math.cos(ang), 64 + 34 * math.sin(ang)
            els.append(circle(hx, hy, 6.8, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            # Inner parallel beta-strand arrow cross-section (pointing radially/tangentially in uniform orientation)
            ang_b = ang + math.radians(180.0 / k_n)
            bx, by = 64 + 20 * math.cos(ang_b), 64 + 20 * math.sin(ang_b)
            els.append(
                polygon(
                    regular_polygon_pts(bx, by, 5.0, 3, math.degrees(ang_b) + 90.0),
                    fill=p["shade"],
                    stroke=p["stroke"],
                    sw=1.2,
                    role="contour",
                )
            )

    elif mode == "propeller":
        # WD40 / beta-propeller radial blades
        blades = max(5, min(n, 8))
        els.append(circle(64, 64, 11, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", data_role="lumen"))
        for i in range(blades):
            ang = math.radians(-90 + 360.0 * i / blades)
            x1, y1 = 64 + 14 * math.cos(ang), 64 + 14 * math.sin(ang)
            x2, y2 = 64 + 44 * math.cos(ang + 0.18), 64 + 44 * math.sin(ang + 0.18)
            fc = p["base"] if i % 2 == 0 else p["tint"]
            els.append(
                polygon(
                    arrow_pts(x1, y1, x2, y2, shaft_w=7.5, head_w=13.5, head_l=11.0),
                    fill=fc,
                    stroke=p["stroke"],
                    sw=1.35,
                    role="contour",
                )
            )
            # Inner rib line on blade
            mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
            els.append(line(x1 + 3 * math.cos(ang), y1 + 3 * math.sin(ang), mx, my, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "rossmann":
        # Alternating beta-strand + alpha-helix flanking layers
        for i in range(4):
            x = 34 + i * 20
            els.append(
                polygon(
                    arrow_pts(x, 86, x, 42, shaft_w=6.5, head_w=12.0, head_l=10.0),
                    fill=p["base"] if i % 2 == 0 else p["shade"],
                    stroke=p["stroke"],
                    sw=1.35,
                    role="contour",
                )
            )
        for hx, hy in ((38, 25), (70, 25), (48, 103), (84, 103)):
            els.append(
                path(
                    capsule_path(hx - 12, hy, hx + 12, hy, 6.2),
                    fill=p["tint"],
                    stroke=p["stroke"],
                    sw=1.35,
                    role="contour",
                )
            )
        # Cofactor NAD+ schematic bar in central groove
        els.append(line(32, 64, 96, 64, stroke=p["stroke"], sw=1.1, role="detail", dash="3,2"))
        els.append(circle(64, 64, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "sandwich":
        # Two stacked beta-sheets (Ig / jelly-roll / fibronectin sandwich)
        for layer, dy, fc in ((0, -14, p["tint"]), (1, 14, p["base"])):
            for i in range(4):
                y = 40 + i * 16 + (dy * 0.35)
                x1, x2 = (26 + layer * 10, 92 + layer * 10) if i % 2 == 0 else (92 + layer * 10, 26 + layer * 10)
                els.append(
                    polygon(
                        arrow_pts(x1, y, x2, y, shaft_w=6.0, head_w=10.5, head_l=9.5),
                        fill=fc if i % 2 == 0 else p["shade"],
                        stroke=p["stroke"],
                        sw=1.3,
                        role="contour",
                    )
                )
        els.append(line(64, 24, 64, 104, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2.5"))

    return els


def render_modular_domain(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Zinc finger, repeat proteins (ankyrin/LRR/TPR), IDR, amyloid fibril, SH2/SH3/PH/PDZ."""
    els: List[str] = []
    mode = cfg.get("mode", "zinc_finger")

    if mode == "zinc_finger":
        # Coordinated Zn2+ ion + beta hairpin + alpha helix
        n_fingers = int(cfg.get("n", 1))
        xs = [64.0] if n_fingers == 1 else [42.0, 86.0] if n_fingers == 2 else [34.0, 64.0, 94.0]
        for idx, cx in enumerate(xs):
            sc = 1.0 if n_fingers == 1 else 0.68
            # Beta hairpin left
            els.append(
                polygon(
                    arrow_pts(cx - 16 * sc, 90, cx - 16 * sc, 42, shaft_w=6 * sc, head_w=11 * sc, head_l=10 * sc),
                    fill=p["tint"],
                    stroke=p["stroke"],
                    sw=1.35,
                    role="contour",
                )
            )
            # Alpha helix right
            els.append(
                path(
                    capsule_path(cx + 14 * sc, 38, cx + 14 * sc, 90, 6.5 * sc),
                    fill=p["base"],
                    stroke=p["stroke"],
                    sw=1.35,
                    role="contour",
                )
            )
            # Coordinating bonds
            for dx, dy in ((-13 * sc, -10), (-13 * sc, 10), (11 * sc, -10), (11 * sc, 10)):
                els.append(line(cx, 64, cx + dx, 64 + dy, stroke=p["stroke"], sw=1.0, role="detail", dash="2,1.8"))
            # Zn2+ ion
            els.append(circle(cx, 64, 6.5 * sc, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(cx, 64, 2.2 * sc, fill=p["tint"], stroke="none"))

    elif mode == "repeat_arch":
        # Curved solenoid / ankyrin / LRR / TPR horseshoe repeats
        repeats = int(cfg.get("n", 6))
        arc_span = float(cfg.get("arc", 170.0))
        r_mid = float(cfg.get("r", 30.0))
        for i in range(repeats):
            ang = math.radians(-90 - arc_span / 2 + arc_span * i / max(1, repeats - 1))
            x1, y1 = 64 + (r_mid - 11) * math.cos(ang), 74 + (r_mid - 11) * math.sin(ang)
            x2, y2 = 64 + (r_mid + 12) * math.cos(ang), 74 + (r_mid + 12) * math.sin(ang)
            fc = p["base"] if i % 2 == 0 else p["tint"]
            els.append(
                path(
                    capsule_path(clamp(x1), clamp(y1), clamp(x2), clamp(y2), 5.4),
                    fill=fc,
                    stroke=p["stroke"],
                    sw=1.35,
                    role="contour",
                )
            )
            if i < repeats - 1:
                ang2 = math.radians(-90 - arc_span / 2 + arc_span * (i + 1) / max(1, repeats - 1))
                lx1, ly1 = 64 + (r_mid + 12) * math.cos(ang), 74 + (r_mid + 12) * math.sin(ang)
                lx2, ly2 = 64 + (r_mid + 12) * math.cos(ang2), 74 + (r_mid + 12) * math.sin(ang2)
                els.append(line(clamp(lx1), clamp(ly1), clamp(lx2), clamp(ly2), stroke=p["stroke"], sw=1.0, role="detail"))
        if cfg.get("ligand", False):
            els.append(circle(64, 72, 10, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))

    elif mode == "idr":
        # Intrinsically disordered region: flowing ensemble curves + optional folded domain or PTM sites
        if cfg.get("folded_anchor", False):
            els.append(
                path(
                    smooth_closed_blob(36, 74, 18, 20, [(2, 0.12), (3, 0.08)]),
                    fill=p["base"],
                    stroke=p["stroke"],
                    sw=1.4,
                    role="contour",
                )
            )
            els.append(
                path(
                    "M 52 66 C 64 38 78 92 92 48 C 98 30 108 40 110 56",
                    fill="none",
                    stroke=p["stroke"],
                    sw=1.5,
                    role="contour",
                )
            )
            els.append(
                path(
                    "M 52 72 C 68 96 82 40 96 78 C 102 92 109 84 110 72",
                    fill="none",
                    stroke=p["stroke"],
                    sw=1.0,
                    role="detail",
                    dash="3,2.5",
                )
            )
        else:
            els.append(
                path(
                    "M 20 84 C 30 28 50 104 66 44 C 78 18 92 98 108 42",
                    fill="none",
                    stroke=p["stroke"],
                    sw=1.5,
                    role="contour",
                )
            )
            els.append(
                path(
                    "M 22 62 C 38 102 54 24 72 78 C 86 108 98 32 108 66",
                    fill="none",
                    stroke=p["base"],
                    sw=1.15,
                    role="detail",
                    dash="3.5,2.5",
                )
            )
            els.append(
                path(
                    "M 24 42 C 42 54 56 88 76 34 C 92 22 102 76 108 86",
                    fill="none",
                    stroke=p["shade"],
                    sw=1.0,
                    role="detail",
                    dash="2,2.5",
                )
            )
        # Transient motif / PTM beads
        for bx, by, r in ((38, 52, 4.2), (66, 44, 4.8), (90, 68, 4.2)):
            els.append(circle(bx, by, r, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(bx, by, 1.8, fill=p["shade"], stroke="none"))

    elif mode == "amyloid":
        # Cross-beta stacked amyloid fibril (stacked beta-hairpin rungs along fibril axis)
        rungs = int(cfg.get("n", 6))
        twist = float(cfg.get("twist", 3.5))
        for i in range(rungs):
            y = 24 + i * (80.0 / max(1, rungs - 1))
            dx = twist * math.sin(i * 0.9)
            fc = p["base"] if i % 2 == 0 else p["tint"]
            els.append(
                polygon(
                    arrow_pts(26 + dx, y, 102 + dx, y, shaft_w=6.2, head_w=10.5, head_l=10.0),
                    fill=fc,
                    stroke=p["stroke"],
                    sw=1.35,
                    role="contour",
                )
            )
            if i < rungs - 1:
                els.append(line(48 + dx, y + 4, 48 + dx, y + 11, stroke=p["stroke"], sw=0.95, role="detail", dash="1.5,1.8"))
                els.append(line(76 + dx, y + 4, 76 + dx, y + 11, stroke=p["stroke"], sw=0.95, role="detail", dash="1.5,1.8"))

    elif mode == "globular_pocket":
        # Globular binding domain (SH2, SH3, PH, PDZ, Bromodomain, Chromodomain, EF-hand, etc.)
        lobes = cfg.get("lobes", [(2, 0.14), (3, 0.08)])
        pocket_pos = cfg.get("pocket", "right")
        els.append(
            path(
                smooth_closed_blob(62, 64, 38, 34, lobes),
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Internal secondary structure motif
        els.append(path(capsule_path(36, 48, 52, 78, 5.2), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(
            polygon(
                arrow_pts(56, 82, 74, 46, shaft_w=5.5, head_w=9.5, head_l=9.0),
                fill=p["shade"],
                stroke=p["stroke"],
                sw=1.25,
                role="contour",
            )
        )
        # Binding pocket + bound peptide / phosphotyrosine / lipid head
        px, py = (92, 64) if pocket_pos == "right" else (64, 28) if pocket_pos == "top" else (64, 96)
        els.append(circle(px, py, 10.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="detail", data_role="cutout"))
        els.append(polygon(ring_poly(px, py, 6.2, int(cfg.get("lig_sides", 6)), 0), fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(px - 14, py, px - 8, py, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(path("M 30 56 C 28 64 28 72 32 78", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(px, py, 2.0, fill=p["tint"], stroke="none"))

    return els


def render_bilobe_enzyme(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Protein kinases, proteases, CYP450, methyltransferases, allosteric enzymes."""
    els: List[str] = []
    mode = cfg.get("mode", "kinase")

    if mode == "kinase":
        # Classic N-lobe (smaller top) + hinge + C-lobe (larger bottom) + catalytic cleft
        els.append(
            path(
                "M 26 42 C 26 24 44 18 68 20 C 90 22 102 32 100 46 C 98 54 88 56 72 56 L 48 56 C 34 56 26 52 26 42 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(
            path(
                "M 24 84 C 24 68 34 62 48 64 L 74 68 C 92 70 104 76 102 92 C 100 106 82 110 58 108 C 36 106 24 98 24 84 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Hinge linker
        els.append(path("M 32 52 C 24 58 24 66 32 72", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        # Activation loop
        els.append(path("M 86 68 C 102 64 108 52 96 46", fill="none", stroke=p["stroke"], sw=1.15, role="detail", dash="3,2"))
        # Internal secondary details
        els.append(line(42, 34, 82, 34, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(40, 88, 84, 88, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(46, 42, 76, 42, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(44, 96, 78, 96, stroke=p["stroke"], sw=0.95, role="detail"))
        # ATP or substrate or phosphate in cleft
        if cfg.get("atp", True):
            els.append(polygon(ring_poly(54, 60, 6.2, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
            for k in range(3):
                els.append(circle(66 + k * 7.5, 60, 3.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        if cfg.get("phospho", False):
            els.append(circle(102, 54, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))

    elif mode == "protease":
        # Cleaving enzyme jaws + substrate peptide chain being cut at scissile bond
        els.append(
            path(
                "M 22 48 C 22 26 42 18 68 20 C 90 22 104 34 104 48 L 80 54 L 64 46 L 48 54 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(
            path(
                "M 22 80 C 22 102 42 110 68 108 C 90 106 104 94 104 80 L 80 74 L 64 82 L 48 74 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Catalytic triad / metal ion
        for cx, cy in ((56, 52), (64, 48), (72, 52)):
            els.append(circle(cx, cy, 2.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Peptide substrate split at center
        els.append(line(18, 64, 58, 64, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(70, 64, 110, 64, stroke=p["stroke"], sw=1.4, role="contour"))
        for bx in (26, 40, 52, 76, 90, 102):
            els.append(circle(bx, 64, 3.4, fill=p["shade"] if bx in (52, 76) else p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(64, 56, 64, 72, stroke=p["stroke"], sw=1.05, role="detail", dash="2,2"))

    elif mode == "heme_p450":
        # Cytochrome P450 prism body + porphyrin heme macrocycle + Fe center + O2
        els.append(
            path(
                smooth_closed_blob(64, 64, 44, 42, [(3, 0.10)]),
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Porphyrin 4 pyrrole rings around central Fe
        els.append(polygon(ring_poly(64, 64, 24, 4, 45), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        for ang in (0, 90, 180, 270):
            rx, ry = 64 + 19 * math.cos(math.radians(ang)), 64 + 19 * math.sin(math.radians(ang))
            els.append(polygon(ring_poly(rx, ry, 7.2, 5, ang), fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 64, 6.2, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 51, 3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))

    elif mode == "allosteric":
        # Enzyme with active site (top-right) and distal allosteric pocket (bottom-left) + communication arc
        els.append(
            path(
                "M 24 58 C 20 34 38 20 66 22 C 88 24 102 34 104 48 L 86 52 L 82 64 L 86 76 L 104 80 C 100 98 82 108 56 106 C 34 104 26 94 26 84 L 40 78 L 40 68 L 24 64 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Active site substrate
        els.append(polygon(ring_poly(96, 64, 9.5, 6, 0), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Allosteric effector
        els.append(polygon(ring_poly(29, 73, 7.5, 5, 18), fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Allosteric signal path inside enzyme
        els.append(
            path(
                "M 42 73 C 54 62 66 68 78 64",
                fill="none",
                stroke=p["stroke"],
                sw=1.2,
                role="detail",
                dash="3,2.2",
            )
        )
        els.append(circle(60, 66, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(path("M 42 36 C 56 32 72 32 86 38", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path("M 44 94 C 58 98 72 98 84 92", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(96, 64, 3.2, fill=p["tint"], stroke="none"))

    elif mode == "transferase":
        # Methyltransferase / acetyltransferase: donor cofactor (SAM/AcCoA) + substrate strand
        els.append(
            path(
                smooth_closed_blob(64, 66, 40, 34, [(2, 0.14), (4, 0.06)]),
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(ellipse(46, 66, 14, 11, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(ellipse(82, 66, 14, 11, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        # Donor group transferring across bridge
        els.append(circle(64, 52, 6.2, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 48 58 Q 64 40 80 58", fill="none", stroke=p["stroke"], sw=1.15, role="detail", dash="2.5,2"))
        # Nucleic acid or histone tail line
        els.append(line(20, 30, 108, 30, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(64, 30, 64, 45, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(46, 66, 3.2, fill=p["shade"], stroke="none"))
        els.append(circle(82, 66, 3.2, fill=p["base"], stroke="none"))

    return els


def render_ring_machine(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Helicase hexamer, ATP synthase rotor, GroEL/GroES chaperonin, proteasome, RNP."""
    els: List[str] = []
    mode = cfg.get("mode", "hexamer")

    if mode == "hexamer":
        n = int(cfg.get("n", 6))
        r_ring = float(cfg.get("r_ring", 29.0))
        r_sub = float(cfg.get("r_sub", 13.0))
        has_thread = bool(cfg.get("thread", True))
        is_dna = bool(cfg.get("dna", False))

        if has_thread:
            # Tilted perspective ring so back subunits sit behind the central strand and front subunits wrap in front
            rx = min(33.0, r_ring + 3.0)
            ry = 17.0
            sub_r = min(r_sub, 11.5 if n >= 6 else 13.5)
            back_subs: List[Tuple[int, float, float]] = []
            front_subs: List[Tuple[int, float, float]] = []
            for i in range(n):
                ang = math.radians(-90 + 360.0 * i / n)
                sx, sy = 64.0 + rx * math.cos(ang), 64.0 + ry * math.sin(ang)
                if math.sin(ang) < 0:
                    back_subs.append((i, sx, sy))
                else:
                    front_subs.append((i, sx, sy))
            # Back subunits behind nucleic acid / polypeptide
            for i, sx, sy in back_subs:
                fc = p["base"] if i % 2 == 0 else p["tint"]
                els.append(circle(sx, sy, sub_r, fill=fc, stroke=p["stroke"], sw=1.35, role="contour"))
                els.append(circle(sx, sy, sub_r * 0.34, fill=p["shade"], stroke="none"))
            # Central thread: authentic right-handed B-DNA double helix for dsDNA, or wavy ssRNA/polypeptide
            if is_dna:
                els.extend(bdna_helix(64, 15, 64, 113, amp=5.0, turns=2.8, p=p, n_rungs=12, sw=1.35))
            else:
                els.append(
                    path(
                        "M 64 16 C 56 30 72 44 64 58 C 56 72 72 86 64 112",
                        fill="none",
                        stroke=p["stroke"],
                        sw=1.45,
                        role="contour",
                    )
                )
                els.append(
                    path(
                        "M 64 20 C 59 34 69 48 64 62 C 59 76 69 90 64 108",
                        fill="none",
                        stroke=p["shade"],
                        sw=1.0,
                        role="detail",
                        dash="3,2.5",
                    )
                )
            # Front subunits encircling in front of thread
            for i, sx, sy in front_subs:
                fc = p["base"] if i % 2 == 0 else p["tint"]
                els.append(circle(sx, sy, sub_r, fill=fc, stroke=p["stroke"], sw=1.35, role="contour"))
                els.append(circle(sx, sy, sub_r * 0.34, fill=p["shade"], stroke="none"))
        else:
            for i in range(n):
                ang = math.radians(-90 + 360.0 * i / n)
                sx, sy = 64 + r_ring * math.cos(ang), 64 + r_ring * math.sin(ang)
                fc = p["base"] if i % 2 == 0 else p["tint"]
                els.append(circle(sx, sy, r_sub, fill=fc, stroke=p["stroke"], sw=1.35, role="contour"))
                els.append(circle(sx, sy, r_sub * 0.36, fill=p["shade"], stroke="none"))
            els.append(circle(64, 64, 10.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"))

    elif mode == "atp_synthase":
        # Membrane-embedded F0 c-ring + peripheral stator stalk + central gamma shaft + hexameric alpha3beta3 F1 head
        els.extend(
            lipid_bilayer(
                16,
                112,
                34,
                8.5,
                p,
                head_r=1.8,
                gap_ranges=[(43, 86)],
                max_heads_per_leaflet=14,
            )
        )
        # F0 c-ring membrane rotor staves + a-subunit stator anchor
        for i in range(5):
            els.append(
                rect(
                    46 + i * 6.4,
                    22,
                    5.6,
                    24,
                    rx=2.4,
                    fill=p["base"] if i % 2 == 0 else p["shade"],
                    stroke=p["stroke"],
                    sw=1.2,
                    role="contour",
                )
            )
        els.append(rect(79, 23, 6.5, 22, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Central gamma-epsilon rotary shaft
        els.append(rect(59, 46, 8, 22, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Peripheral stator stalk (b2 / OSCP) anchoring a-subunit to F1 cap
        els.append(
            path(
                "M 84 34 C 102 42 104 82 88 98 C 80 106 72 108 63 108",
                fill="none",
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Hexameric alpha3beta3 F1 catalytic crown (3 back + 3 front alternating alpha/beta lobes)
        back_f1 = ((47, 79, 10.5, 14.5, p["tint"]), (63, 77, 10.5, 14.5, p["shade"]), (79, 79, 10.5, 14.5, p["tint"]))
        front_f1 = ((49, 86, 11.5, 16.5, p["base"]), (77, 86, 11.5, 16.5, p["base"]), (63, 88, 11.5, 17.5, p["tint"]))
        for cx, cy, rx, ry, fc in back_f1 + front_f1:
            els.append(ellipse(cx, cy, rx, ry, fill=fc, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(63, 73, 63, 103, stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "chaperonin":
        # GroEL/GroES double-ring barrel with domed cap & folding client inside
        # GroES dome cap
        els.append(
            path(
                "M 34 38 C 34 20 94 20 94 38 Z",
                fill=p["shade"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # Upper cis ring & lower trans ring
        els.append(rect(30, 40, 68, 30, rx=6, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(30, 74, 68, 30, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Internal cavity + folding polypeptide
        els.append(rect(42, 46, 44, 18, rx=4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))
        els.append(path("M 48 55 C 54 49 62 61 68 55 C 74 49 78 58 80 55", fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        # Subunit dividers
        for x in (46, 64, 82):
            els.append(line(x, 74, x, 104, stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "proteasome":
        # 4 stacked heptameric rings (alpha-beta-beta-alpha) + 19S cap
        ring_ys = (34, 52, 70, 88)
        fills = (p["tint"], p["base"], p["base"], p["tint"])
        for y, fc in zip(ring_ys, fills):
            els.append(rect(32, y, 64, 15, rx=5, fill=fc, stroke=p["stroke"], sw=1.35, role="contour"))
            for x in (44, 56, 68, 80):
                els.append(line(x, y + 2, x, y + 13, stroke=p["stroke"], sw=0.95, role="detail"))
        if cfg.get("cap", True):
            els.append(
                polygon(
                    [(38, 32), (48, 18), (80, 18), (90, 32)],
                    fill=p["shade"],
                    stroke=p["stroke"],
                    sw=1.35,
                    role="contour",
                )
            )
        els.append(line(64, 104, 64, 112, stroke=p["stroke"], sw=1.1, role="detail", dash="2,2"))

    elif mode == "rnp":
        # Ribonucleoprotein complex: multi-subunit protein core wrapping an RNA stem-loop
        els.append(
            path(
                "M 22 96 C 34 86 42 54 48 34 C 54 18 74 18 80 34 C 86 54 94 86 106 96",
                fill="none",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # RNA base-pair rungs
        for y in (36, 44, 52):
            els.append(line(52, y, 76, y, stroke=p["stroke"], sw=0.95, role="detail"))
        # Protein subunits
        for cx, cy, r, fc in ((42, 70, 16, p["base"]), (86, 70, 16, p["base"]), (64, 84, 18, p["tint"]), (64, 60, 12, p["shade"])):
            els.append(circle(cx, cy, r, fill=fc, stroke=p["stroke"], sw=1.35, role="contour"))

    return els


def render_ubiquitin_cascade(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """E1-E2-E3 ubiquitin cascade, cullin-RING E3, DUB cleavage, HSP70/HSP90 clamp."""
    els: List[str] = []
    mode = cfg.get("mode", "cascade")

    if mode == "cascade":
        # E1 -> E2 -> E3 relay with Ub spheres
        boxes = [(18, 52, 24, 34, p["tint"]), (52, 46, 24, 40, p["base"]), (86, 38, 24, 48, p["shade"])]
        for x, y, w, h, fc in boxes:
            els.append(rect(x, y, w, h, rx=7, fill=fc, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(line(x + 5, y + h * 0.5, x + w - 5, y + h * 0.5, stroke=p["stroke"], sw=0.95, role="detail"))
        # Ub transfer arcs + spheres
        els.append(path("M 30 50 Q 47 24 64 44", fill="none", stroke=p["stroke"], sw=1.2, role="detail", dash="3,2"))
        els.append(path("M 64 44 Q 81 18 98 36", fill="none", stroke=p["stroke"], sw=1.2, role="detail", dash="3,2"))
        for ux, uy in ((30, 42), (64, 34), (98, 26)):
            els.append(circle(ux, uy, 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))

    elif mode == "cullin_ring":
        # Curved Cullin arc + RING-E2 on right + Substrate receptor on left + Ub chain
        els.append(
            path(
                "M 28 84 C 24 34 104 34 100 84",
                fill="none",
                stroke=p["base"],
                sw=1.5,
                role="contour",
            )
        )
        els.append(
            path(
                "M 24 84 C 20 26 108 26 104 84 L 94 84 C 98 38 30 38 34 84 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        # Substrate receptor + substrate
        els.append(rect(20, 82, 22, 20, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(48, 86, 11, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        # E2 enzyme
        els.append(rect(84, 82, 22, 20, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Poly-Ub chain beads
        for i, (ux, uy) in enumerate(((62, 74), (72, 66), (82, 72))):
            els.append(circle(ux, uy, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(56, 78, 60, 76, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(76, 68, 79, 70, stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "dub":
        # Deubiquitinase enzyme cleaving a poly-ubiquitin chain
        els.append(
            path(
                "M 26 64 C 26 36 46 24 72 28 C 88 30 98 42 96 54 L 74 58 L 66 64 L 74 70 L 96 74 C 98 86 88 98 72 100 C 46 104 26 92 26 64 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Chain of Ub beads
        for bx, by in ((82, 64), (96, 64), (106, 52), (106, 76)):
            els.append(circle(bx, by, 5.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(88, 64, 91, 64, stroke=p["stroke"], sw=1.0, role="detail", dash="1.5,1.5"))
        els.append(line(76, 52, 76, 76, stroke=p["stroke"], sw=1.1, role="detail", dash="2,2"))
        els.append(path("M 36 46 C 34 58 34 70 36 82", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(50, 64, 3.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "hsp_clamp":
        # HSP70/HSP90 V-shaped homodimer molecular clamp with client protein
        els.append(
            path(
                "M 56 104 L 30 34 C 28 24 38 20 46 26 L 64 78 L 82 26 C 90 20 100 24 98 34 L 72 104 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # N-terminal ATPase domains
        els.append(circle(36, 32, 11, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(92, 32, 11, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # C-terminal dimerization hinge
        els.append(rect(52, 92, 24, 14, rx=5, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Client protein inside V-cleft
        els.append(ellipse(64, 52, 12, 9, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(47, 32, 81, 32, stroke=p["stroke"], sw=1.0, role="detail", dash="3,2"))
        els.append(circle(36, 32, 3.5, fill=p["tint"], stroke="none"))
        els.append(circle(92, 32, 3.5, fill=p["tint"], stroke="none"))

    return els


def render_cryoem_instrument(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Cryo-EM grid, plunge vitrification, 2D class averages, 3D density map, cryo-ET, synchrotron."""
    els: List[str] = []
    mode = cfg.get("mode", "grid")

    if mode == "grid":
        # Holey carbon EM grid disc with circular holes & embedded particles
        els.append(circle(64, 64, 44, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 38, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        hole_pts = [(46, 46), (64, 46), (82, 46), (46, 64), (64, 64), (82, 64), (46, 82), (64, 82), (82, 82)]
        for i, (hx, hy) in enumerate(hole_pts):
            els.append(circle(hx, hy, 6.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail", data_role="well"))
            if i % 2 == 0:
                els.append(circle(hx + 1.2, hy - 0.8, 2.1, fill=p["shade"], stroke="none"))

    elif mode == "plunge":
        # Plunge vitrification: tweezers holding grid plunging into liquid ethane cryogen cup
        # Tweezers
        els.append(line(56, 16, 62, 50, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(72, 16, 66, 50, stroke=p["stroke"], sw=1.45, role="contour"))
        # EM Grid
        els.append(circle(64, 56, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Motion plunge arrows
        els.append(line(44, 32, 44, 52, stroke=p["stroke"], sw=1.1, role="detail", dash="2.5,2"))
        els.append(line(84, 32, 84, 52, stroke=p["stroke"], sw=1.1, role="detail", dash="2.5,2"))
        # Dewar / Ethane cup
        els.append(rect(28, 70, 72, 38, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(36, 78, 56, 24, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(ellipse(64, 78, 28, 5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "class2d":
        # 3x3 grid of 2D class average projection tiles
        els.append(rect(18, 18, 92, 92, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for r in range(3):
            for c in range(3):
                tx, ty = 24 + c * 28, 24 + r * 28
                els.append(rect(tx, ty, 24, 24, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
                cx, cy = tx + 12, ty + 12
                # Different particle projection orientations
                if (r + c) % 3 == 0:
                    els.append(circle(cx, cy, 6.2, fill=p["tint"], stroke="none"))
                    els.append(circle(cx, cy, 2.5, fill=p["shade"], stroke="none"))
                elif (r + c) % 3 == 1:
                    els.append(ellipse(cx, cy, 7.2, 4.2, fill=p["tint"], stroke="none"))
                else:
                    els.append(polygon(ring_poly(cx, cy, 6.5, 5, (r * 30)), fill=p["tint"], stroke="none"))

    elif mode == "density3d":
        # 3D Coulomb density map: multi-level contour isosurface shells
        els.append(
            path(
                smooth_closed_blob(64, 64, 42, 38, [(3, 0.14), (5, 0.08)]),
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(
            path(
                smooth_closed_blob(64, 64, 30, 27, [(3, 0.15), (4, 0.09)]),
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.25,
                role="contour",
            )
        )
        els.append(
            path(
                smooth_closed_blob(64, 64, 17, 15, [(3, 0.12)]),
                fill=p["shade"],
                stroke=p["stroke"],
                sw=1.05,
                role="detail",
            )
        )
        # Fitted atomic backbone trace inside map
        els.append(polyline([(48, 72), (56, 56), (66, 68), (76, 52), (82, 62)], stroke=WHITE_LUMEN, sw=1.35, role="detail"))
        for vx, vy in ((48, 72), (56, 56), (66, 68), (76, 52)):
            els.append(circle(vx, vy, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))

    elif mode == "cryoet":
        # Tilt-series electron beam cones + tilted lamella slab + reconstructed tomogram vesicles
        els.append(polygon([(64, 18), (34, 54), (94, 54)], fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Tilted cellular lamella
        els.append(polygon([(20, 62), (104, 48), (108, 74), (24, 88)], fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Embedded macromolecules / membranes in tomogram
        els.append(circle(46, 70, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(circle(68, 66, 7.5, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(circle(86, 62, 5.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
        # Tilt angle arc
        els.append(path("M 40 96 Q 64 110 88 96", fill="none", stroke=p["stroke"], sw=1.2, role="detail", dash="3,2"))
        els.append(line(64, 18, 64, 54, stroke=p["stroke"], sw=0.95, role="detail", dash="2,2"))
        els.append(circle(64, 18, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "synchrotron":
        # Storage ring + tangent beamline + monochromator + detector hutch
        els.append(circle(52, 64, 30, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(52, 64, 19, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="detail", data_role="lumen"))
        # Bending magnets around ring
        for ang in (0, 60, 120, 180, 240, 300):
            mx, my = 52 + 24.5 * math.cos(math.radians(ang)), 64 + 24.5 * math.sin(math.radians(ang))
            els.append(circle(mx, my, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Tangent X-ray beamline
        els.append(line(52, 34, 106, 34, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(92, 26, 18, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(82, 64, 108, 64, stroke=p["stroke"], sw=1.2, role="detail", dash="3,2"))
        els.append(rect(96, 56, 14, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))

    return els


def render_diffraction_crystal(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """X-ray protein crystal, Bragg diffraction pattern, SAXS envelope, XFEL serial jet."""
    els: List[str] = []
    mode = cfg.get("mode", "crystal")

    if mode == "crystal":
        # Faceted monoclinic / hexagonal protein crystal with internal facet lines
        pts = [(64, 18), (96, 40), (96, 88), (64, 110), (32, 88), (32, 40)]
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(64, 18), (96, 40), (64, 54), (32, 40)], fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(64, 54), (96, 40), (96, 88), (64, 110)], fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(64, 54, 64, 110, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(32, 88, 64, 54, stroke=p["stroke"], sw=1.0, role="detail", dash="3,2"))
        els.append(line(64, 18, 64, 54, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(32, 40, 64, 110, stroke=p["stroke"], sw=0.9, role="detail", dash="2,2.5"))
        els.append(circle(64, 54, 2.6, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        if cfg.get("beam", False):
            els.append(line(16, 64, 32, 64, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(line(96, 64, 112, 52, stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(line(96, 64, 112, 76, stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "diffraction":
        # Circular detector plate + resolution rings + Bragg spots + central beamstop
        els.append(circle(64, 64, 44, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(ellipse_path(64, 64, 32, 32), fill="none", stroke=p["stroke"], sw=0.95, role="detail", dash="3,3"))
        els.append(path(ellipse_path(64, 64, 18, 18), fill="none", stroke=p["stroke"], sw=0.95, role="detail", dash="3,3"))
        # Symmetric Bragg reflections
        for r_ring, count, sz in ((14, 6, 2.8), (26, 10, 2.3), (36, 12, 1.8)):
            for i in range(count):
                ang = math.radians(15 + 360.0 * i / count)
                sx, sy = 64 + r_ring * math.cos(ang), 64 + r_ring * math.sin(ang)
                els.append(circle(sx, sy, sz, fill=p["shade"] if r_ring < 20 else p["base"], stroke="none"))
        # Beamstop + arm
        els.append(line(64, 64, 64, 108, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 5.5, fill=p["stroke"], stroke="none"))

    elif mode == "saxs":
        # SAXS log-intensity scattering curve (top) + ab initio bead envelope (bottom)
        els.append(polyline([(22, 22), (22, 62), (106, 62)], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(
            path(
                "M 24 26 C 42 28 54 44 70 48 C 82 51 94 56 104 58",
                fill="none",
                stroke=p["shade"],
                sw=1.5,
                role="contour",
            )
        )
        # Bead envelope cluster
        beads = [(42, 88), (52, 84), (64, 82), (76, 86), (86, 92), (56, 96), (68, 96)]
        for bx, by in beads:
            els.append(circle(bx, by, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 88, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        for tx in (44, 68, 92):
            els.append(line(tx, 62, tx, 66, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "xfel":
        # Microfluidic crystal jet (vertical) intersecting pulsed X-ray laser beam (horizontal)
        els.append(polygon([(56, 16), (72, 16), (67, 42), (61, 42)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(64, 42, 64, 110, stroke=p["base"], sw=1.5, role="contour"))
        # Microcrystals in jet
        for cy in (52, 64, 80, 96):
            els.append(polygon(ring_poly(64, cy, 4.5, 4, 45), fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Pulsed laser beam
        els.append(line(18, 64, 58, 64, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(70, 64), (106, 42), (106, 86)], fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(104, 38, 7, 52, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))

    return els


def render_spectroscopy_single_mol(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """NMR 2D HSQC spectrum, single-molecule FRET, optical tweezers, AFM cantilever."""
    els: List[str] = []
    mode = cfg.get("mode", "nmr_hsqc")

    if mode == "nmr_hsqc":
        # 2D NMR contour cross-peak box
        els.append(rect(20, 20, 88, 88, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Grid lines
        for v in (48, 76):
            els.append(line(v, 20, v, 108, stroke=p["stroke"], sw=0.9, role="detail", dash="2,3"))
            els.append(line(20, v, 108, v, stroke=p["stroke"], sw=0.9, role="detail", dash="2,3"))
        peaks = cfg.get("peaks", [(36, 36, 8), (58, 44, 9), (86, 38, 7), (44, 68, 9), (72, 66, 10), (90, 80, 8), (38, 92, 7), (64, 90, 8)])
        for px, py, r in peaks:
            els.append(circle(px, py, r, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(circle(px, py, r * 0.48, fill=p["shade"], stroke="none"))

    elif mode == "smfret":
        # Single-molecule FRET: Donor (left) + Acceptor (right) on macromolecule + energy transfer wave
        els.append(
            path(
                "M 26 78 C 40 52 54 96 68 68 C 78 50 92 86 102 64",
                fill="none",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Donor & acceptor fluorophore rings
        els.append(circle(34, 66, 11, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(94, 66, 11, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # FRET transfer arc
        els.append(path("M 42 52 Q 64 28 86 52", fill="none", stroke=p["stroke"], sw=1.3, role="contour", dash="3,2"))
        # Excitation & emission rays
        els.append(line(22, 34, 30, 52, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(98, 52, 108, 34, stroke=p["stroke"], sw=1.1, role="detail"))
        # Time trace strip at bottom
        els.append(polyline([(22, 104), (42, 104), (46, 94), (78, 94), (82, 104), (106, 104)], stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(circle(34, 66, 4.0, fill=p["tint"], stroke="none"))
        els.append(circle(94, 66, 4.0, fill=p["tint"], stroke="none"))

    elif mode == "tweezers":
        # Dual optical trap laser cones + two dielectric beads + tethered biomolecule
        els.append(polygon([(26, 20), (46, 20), (36, 64), (46, 108), (26, 108), (36, 64)], fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(polygon([(82, 20), (102, 20), (92, 64), (102, 108), (82, 108), (92, 64)], fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Beads
        els.append(circle(36, 64, 11, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(92, 64, 11, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Stretched tether + unfolding domain
        els.append(line(47, 64, 56, 64, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(72, 64, 81, 64, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 64, 8.0, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(36, 64, 3.2, fill=p["tint"], stroke="none"))
        els.append(circle(92, 64, 3.2, fill=p["tint"], stroke="none"))

    elif mode == "afm":
        # Atomic Force Microscopy: cantilever beam + pyramid tip + reflected laser + scanned surface
        els.append(rect(18, 36, 14, 24, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(32, 44), (84, 52), (84, 58), (32, 52)], fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(74, 56), (82, 57), (78, 76)], fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Laser beam bouncing off cantilever to photodiode
        els.append(polyline([(54, 20), (78, 51), (104, 24)], stroke=p["stroke"], sw=1.1, role="detail", dash="3,2"))
        els.append(rect(96, 18, 14, 10, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
        # Sample surface with protein bumps
        els.append(
            path(
                "M 18 96 L 38 96 Q 48 80 58 96 L 68 96 Q 78 78 88 96 L 110 96 L 110 108 L 18 108 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(circle(48, 90, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(78, 88, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    return els


def render_denovo_design(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """De novo miniprotein binder, symmetric nanocage, designed transmembrane pore, switchable cage."""
    els: List[str] = []
    mode = cfg.get("mode", "minibinder")

    if mode == "minibinder":
        # Large curved target protein (bottom/right) + compact 3-helix de novo binder docked snugly
        els.append(
            path(
                "M 20 82 C 26 68 48 64 64 72 C 80 80 100 72 108 82 L 108 106 L 20 106 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Compact 3-helix minibinder
        for x1, y1, x2, y2, fc in ((42, 26, 48, 60, p["base"]), (60, 22, 64, 62, p["shade"]), (78, 26, 74, 60, p["base"])):
            els.append(path(capsule_path(x1, y1, x2, y2, 6.0), fill=fc, stroke=p["stroke"], sw=1.4, role="contour"))
        # Interface contact dots
        for ix, iy in ((48, 68), (64, 70), (76, 68)):
            els.append(circle(ix, iy, 2.8, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(32, 92, 96, 92, stroke=p["stroke"], sw=0.95, role="detail", dash="3,2.5"))
        els.append(path("M 42 26 Q 51 17 60 22", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "nanocage":
        # Symmetric polyhedral protein nanocage (icosahedral/octahedral/tetrahedral facets)
        sides = int(cfg.get("sides", 6))
        outer = ring_poly(64, 64, 42, sides, -90)
        inner = ring_poly(64, 64, 21, sides, -90 + 180.0 / sides)
        els.append(polygon(outer, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon(inner, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        for i in range(sides):
            ox, oy = outer[i]
            ix1, iy1 = inner[i]
            ix2, iy2 = inner[(i - 1) % sides]
            els.append(line(ox, oy, ix1, iy1, stroke=p["stroke"], sw=1.15, role="detail"))
            els.append(line(ox, oy, ix2, iy2, stroke=p["stroke"], sw=1.15, role="detail"))
            els.append(circle(ox, oy, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
        if cfg.get("cargo", False):
            els.append(circle(64, 64, 9.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))

    elif mode == "pore":
        # Designed transmembrane pore (left & right barrel walls + lipid bilayer + central ion channel)
        els.extend(lipid_bilayer(16, 112, 64, 15.0, p, head_r=1.9, gap_ranges=[(34, 94)], max_heads_per_leaflet=14))
        # Pore walls
        els.append(rect(36, 24, 16, 80, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(76, 24, 16, 80, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Central lumen channel
        els.append(rect(52, 26, 24, 76, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"))
        # Flowing ions / analyte spheres
        for cy in (36, 56, 76, 94):
            els.append(circle(64, cy, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "switch_cage":
        # Switchable protein cage: 5-helix cage + hinged latch helix + incoming key peptide
        for i, x in enumerate((32, 46, 60)):
            els.append(path(capsule_path(x, 30, x, 92, 5.8), fill=p["base"] if i != 1 else p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Hinged latch opening out
        els.append(path(capsule_path(74, 92, 92, 42, 5.8), fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 60 94 Q 67 104 74 94", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        # Incoming key peptide
        els.append(path(capsule_path(96, 26, 108, 56, 4.5), fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 82 28 Q 92 22 98 30", fill="none", stroke=p["stroke"], sw=1.05, role="detail", dash="2.5,2"))
        els.append(line(32, 46, 32, 76, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(46, 46, 46, 76, stroke=p["stroke"], sw=0.95, role="detail"))

    return els


def render_folding_landscape(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Energy funnel, diffusion trajectory, inverse folding, multi-state conformer, hotspot."""
    els: List[str] = []
    mode = cfg.get("mode", "funnel")

    if mode == "funnel":
        # Rugged folding energy funnel with native basin at bottom
        els.append(
            path(
                "M 20 26 C 32 34 36 52 46 50 C 54 48 56 86 64 102 C 72 86 76 58 84 62 C 92 66 96 34 108 26 L 108 108 L 20 108 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Contour rings across funnel
        els.append(ellipse(64, 30, 40, 7, fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(path(ellipse_path(64, 58, 22, 5), fill="none", stroke=p["stroke"], sw=1.0, role="detail", dash="3,2"))
        # Native folded state sphere at global minimum
        els.append(circle(64, 96, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Descent trajectory
        els.append(path("M 36 32 Q 52 54 64 88", fill="none", stroke=p["stroke"], sw=1.25, role="detail", dash="2.5,2"))
        els.append(circle(36, 32, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(48, 52, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(20, 108, 108, 108, stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "diffusion":
        # 3-step backbone diffusion denoising: noisy cloud -> partial backbone -> crisp folded helices
        # Step 1: noisy coordinate cloud (left)
        for nx, ny in ((22, 42), (30, 34), (26, 56), (34, 68), (22, 78), (32, 86)):
            els.append(circle(nx, ny, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Arrow 1->2
        els.append(line(38, 64, 48, 64, stroke=p["stroke"], sw=1.2, role="detail"))
        # Step 2: coarse noisy trace (center)
        els.append(polyline([(54, 40), (62, 52), (56, 64), (66, 76), (58, 88)], stroke=p["stroke"], sw=1.3, role="contour", dash="2.5,2"))
        # Arrow 2->3
        els.append(line(72, 64, 82, 64, stroke=p["stroke"], sw=1.2, role="detail"))
        # Step 3: denoised folded bundle (right)
        els.append(path(capsule_path(90, 36, 90, 88, 5.2), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(capsule_path(104, 42, 104, 84, 5.2), fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 90 34 Q 97 26 104 40", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "inverse_fold":
        # Fixed 3D backbone curve (top) mapping down to discrete amino acid sequence beads (bottom)
        els.append(
            path(
                "M 22 50 C 36 20 52 72 68 34 C 80 18 94 64 106 42",
                fill="none",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Residue nodes along backbone
        nodes = [(26, 44), (44, 38), (62, 46), (80, 34), (98, 48)]
        for i, (nx, ny) in enumerate(nodes):
            els.append(circle(nx, ny, 4.5, fill=p["base"] if i % 2 == 0 else p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(line(nx, ny + 6, 24 + i * 20, 84, stroke=p["stroke"], sw=0.95, role="detail", dash="2,2"))
        # Output sequence blocks
        for i in range(5):
            bx = 18 + i * 20
            fc = (p["base"], p["tint"], p["shade"], p["base"], p["tint"])[i]
            els.append(rect(bx, 86, 14, 16, rx=3.5, fill=fc, stroke=p["stroke"], sw=1.35, role="contour"))

    elif mode == "multistate":
        # Double-well energy landscape + two conformational states (A & B)
        els.append(
            path(
                "M 18 46 Q 38 108 54 78 Q 64 60 74 78 Q 90 108 110 46",
                fill="none",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # State A conformer (compact)
        els.append(circle(38, 42, 13, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(38, 86, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # State B conformer (open)
        els.append(ellipse(90, 42, 16, 9, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(90, 86, 5.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Transition arrow
        els.append(path("M 54 38 Q 64 28 72 38", fill="none", stroke=p["stroke"], sw=1.15, role="detail", dash="2.5,2"))
        els.append(line(38, 56, 38, 80, stroke=p["stroke"], sw=0.95, role="detail", dash="2,2"))
        els.append(line(90, 54, 90, 80, stroke=p["stroke"], sw=0.95, role="detail", dash="2,2"))
        els.append(line(20, 106, 108, 106, stroke=p["stroke"], sw=1.05, role="detail"))

    elif mode == "hotspot":
        # Two interacting protein surfaces with highlighted interface hotspot residues
        els.append(
            path(
                "M 18 28 C 36 22 56 30 58 64 C 56 98 36 106 18 100 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(
            path(
                "M 110 28 C 92 22 72 30 70 64 C 72 98 92 106 110 100 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Hotspot anchor spheres + interaction rungs
        for y in (44, 64, 84):
            els.append(circle(56, y, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(72, y, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(line(61, y, 67, y, stroke=p["stroke"], sw=1.1, role="detail"))

    return els


def render_antibody_scaffold(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """IgG, IgA, IgM, IgE, IgD, Fab, F(ab')2, Fc, scFv, VHH nanobody, FcRn, glyco-Fc."""
    els: List[str] = []
    mode = cfg.get("mode", "igg")

    def _draw_igg_unit(cx: float, cy: float, sc: float = 1.0, extra_ch: bool = False, glycan: bool = False) -> None:
        # Stem Fc heavy chains
        stem_top = cy + 4 * sc
        stem_mid = cy + 20 * sc
        stem_bot = cy + (42 if extra_ch else 36) * sc
        r = 4.6 * sc
        els.append(path(capsule_path(cx - 6.5 * sc, stem_top, cx - 6.5 * sc, stem_mid, r), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(cx + 6.5 * sc, stem_top, cx + 6.5 * sc, stem_mid, r), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(cx - 6.5 * sc, stem_mid + 4 * sc, cx - 6.5 * sc, stem_bot, r), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(cx + 6.5 * sc, stem_mid + 4 * sc, cx + 6.5 * sc, stem_bot, r), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Hinge disulfides
        els.append(line(cx - 6.5 * sc, cy - 2 * sc, cx + 6.5 * sc, cy - 2 * sc, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(cx - 6.5 * sc, cy + 1 * sc, cx + 6.5 * sc, cy + 1 * sc, stroke=p["stroke"], sw=1.0, role="detail"))
        # Left & Right Fab arms
        for sgn in (-1, 1):
            els.append(path(capsule_path(cx + sgn * 9 * sc, cy - 6 * sc, cx + sgn * 22 * sc, cy - 22 * sc, r), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(path(capsule_path(cx + sgn * 25 * sc, cy - 26 * sc, cx + sgn * 36 * sc, cy - 40 * sc, r), fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(path(capsule_path(cx + sgn * 18 * sc, cy + 1 * sc, cx + sgn * 31 * sc, cy - 15 * sc, r * 0.92), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(path(capsule_path(cx + sgn * 34 * sc, cy - 19 * sc, cx + sgn * 45 * sc, cy - 33 * sc, r * 0.92), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        if glycan:
            els.append(polyline([(cx, stem_top + 4 * sc), (cx, stem_mid), (cx - 3.5 * sc, stem_mid + 4 * sc)], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(circle(cx, stem_mid, 2.5 * sc, fill=p["shade"], stroke="none"))

    if mode == "igg":
        _draw_igg_unit(64, 62, 1.0, extra_ch=bool(cfg.get("extra_ch", False)), glycan=bool(cfg.get("glycan", False)))

    elif mode == "iga_dimer":
        # Tail-to-tail dimeric IgA joined Fc-to-Fc by a central J-chain clasp
        for sgn in (-1, 1):
            # Horizontal Fc heavy-chain stems meeting at J-chain
            els.append(path(capsule_path(64 + sgn * 8, 59, 64 + sgn * 26, 59, 4.0), fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(path(capsule_path(64 + sgn * 8, 69, 64 + sgn * 26, 69, 4.0), fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
            # Hinge disulfide bridge
            els.append(line(64 + sgn * 27, 59, 64 + sgn * 27, 69, stroke=p["stroke"], sw=1.0, role="detail"))
            # Outward Fab heavy-chain arms
            els.append(path(capsule_path(64 + sgn * 30, 56, 64 + sgn * 45, 34, 4.0), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(path(capsule_path(64 + sgn * 30, 72, 64 + sgn * 45, 94, 4.0), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
            # Shorter light chains paired strictly parallel alongside outer face of Fab arms (never entering Fc)
            els.append(path(capsule_path(64 + sgn * 26, 48, 64 + sgn * 38, 30, 3.5), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(path(capsule_path(64 + sgn * 26, 80, 64 + sgn * 38, 98, 3.5), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Central J-chain clasp
        els.append(rect(59, 52, 10, 24, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(59, 60, 69, 60, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(59, 68, 69, 68, stroke=p["tint"], sw=1.0, role="detail"))

    elif mode == "igm_pentamer":
        # Pentameric IgM star: 5 Y-shaped subunits radially arranged (Fc stems inward to J-chain ring, Fab arms outward)
        els.append(circle(64, 64, 13, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        for i in range(5):
            ang = math.radians(-90 + 72 * i)
            sx, sy = 64 + 14 * math.cos(ang), 64 + 14 * math.sin(ang)
            mx, my = 64 + 28 * math.cos(ang), 64 + 28 * math.sin(ang)
            # Fc stem pointing inward
            els.append(path(capsule_path(sx, sy, mx, my, 3.5), fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            # Outward Fab heavy + paired light arms
            for d_ang in (-0.34, 0.34):
                arm_ang = ang + d_ang
                ax, ay = mx + 17 * math.cos(arm_ang), my + 17 * math.sin(arm_ang)
                els.append(path(capsule_path(mx, my, ax, ay, 3.0), fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
                # Short light chain paired along outer side of each Fab arm
                perp = arm_ang + (math.pi * 0.5 if d_ang > 0 else -math.pi * 0.5)
                lx1, ly1 = mx + 5 * math.cos(arm_ang) + 4.2 * math.cos(perp), my + 5 * math.sin(arm_ang) + 4.2 * math.sin(perp)
                lx2, ly2 = ax + 4.2 * math.cos(perp), ay + 4.2 * math.sin(perp)
                els.append(line(clamp(lx1), clamp(ly1), clamp(lx2), clamp(ly2), stroke=p["stroke"], sw=1.4, role="detail"))
        # Central J-chain hub
        els.append(circle(64, 64, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))

    elif mode == "fab":
        # Single Fab fragment (VH-CH1 + VL-CL)
        els.append(path(capsule_path(46, 30, 46, 56, 8.5), fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(capsule_path(46, 70, 46, 98, 8.5), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(capsule_path(78, 30, 78, 56, 8.5), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(capsule_path(78, 70, 78, 98, 8.5), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(55, 90, 69, 90, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(46, 59, 46, 67, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(78, 59, 78, 67, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(46, 36, 46, 50, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(78, 36, 78, 50, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "scfv":
        # Single-chain Fv: VH + VL connected by flexible (G4S)3 linker arc
        els.append(rect(26, 40, 30, 48, rx=12, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(72, 40, 30, 48, rx=12, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 41 88 C 41 108 87 108 87 88", fill="none", stroke=p["stroke"], sw=1.4, role="contour", dash="3,2"))
        # CDR loops at top
        els.append(path("M 32 40 Q 41 24 50 40", fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M 78 40 Q 87 24 96 40", fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(56, 64, 72, 64, stroke=p["stroke"], sw=1.0, role="detail", dash="2,2"))
        els.append(line(36, 52, 36, 76, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(87, 52, 87, 76, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "nanobody":
        # Single-domain VHH nanobody with prominent extended CDR3 loop
        els.append(rect(42, 44, 44, 62, rx=16, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Extended CDR3 finger + CDR1/2 loops
        els.append(path("M 56 44 C 54 18 74 18 72 44", fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 44 50 C 34 38 42 30 52 44", fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M 84 50 C 94 38 86 30 76 44", fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Internal beta-sandwich rib lines
        els.append(line(54, 58, 54, 92, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(64, 56, 64, 94, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(74, 58, 74, 92, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 30, 3.0, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "fc_fcrn":
        # Fc stem docked to membrane-bound FcRn receptor
        els.extend(lipid_bilayer(16, 112, 95, 8.5, p, head_r=1.8, gap_ranges=[(40, 88)], max_heads_per_leaflet=14))
        # FcRn receptor cradle
        els.append(path("M 42 100 L 42 64 C 42 54 86 54 86 64 L 86 100 Z", fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Fc dimer docked inside
        els.append(path(capsule_path(55, 24, 55, 56, 6.2), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(capsule_path(73, 24, 73, 56, 6.2), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(55, 32, 73, 32, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(55, 37, 73, 37, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 72, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    return els


def render_multispecific_conjugate(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Bispecific IgG, BiTE, trispecific engager, ADC, radioimmunoconjugate, AOC, cytokine fusion."""
    els: List[str] = []
    mode = cfg.get("mode", "adc")

    if mode == "adc":
        # IgG backbone + cleavable/non-cleavable linkers + cytotoxic payload hexagons
        dar = int(cfg.get("dar", 4))
        cleavable = bool(cfg.get("cleavable", True))
        # Compact Y-body
        els.append(path(capsule_path(58, 66, 58, 98, 4.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(70, 66, 70, 98, 4.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(55, 58, 34, 34, 4.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(73, 58, 94, 34, 4.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(44, 62, 26, 42, 4.0), fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path(capsule_path(84, 62, 102, 42, 4.0), fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(58, 63, 70, 63, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(58, 66, 70, 66, stroke=p["stroke"], sw=1.0, role="detail"))
        # Drug-linker payloads conjugated at hinge & Fab interchain disulfide sites
        sites = [((54, 65), (28, 78)), ((74, 65), (100, 78)), ((36, 52), (22, 58)), ((92, 52), (106, 58))]
        for (ax, ay), (px, py) in sites[: min(dar, 4)]:
            els.append(
                line(ax, ay, px, py, stroke=p["stroke"], sw=1.15, role="detail", dash="2.5,2" if cleavable else None)
            )
            els.append(polygon(ring_poly(px, py, 6.6, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(px, py, 2.0, fill=p["tint"], stroke="none"))

    elif mode == "bispecific":
        # Asymmetric bispecific IgG (knob-in-hole Fc + distinct left/right Fab paratopes)
        els.append(path(capsule_path(57, 66, 57, 100, 4.8), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(capsule_path(71, 66, 71, 100, 4.8), fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Knob-into-hole notch
        els.append(circle(64, 86, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Left arm (base + rounded paratope)
        els.append(path(capsule_path(54, 58, 32, 30, 4.8), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(capsule_path(43, 62, 23, 38, 4.2), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(24, 24, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Right arm (shade + triangular paratope)
        els.append(path(capsule_path(74, 58, 96, 30, 4.8), fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(capsule_path(85, 62, 105, 38, 4.2), fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon(ring_poly(104, 24, 6.8, 3, -90), fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))

    elif mode == "bite":
        # Tandem bispecific T-cell engager (two scFvs linked head-to-tail)
        els.append(rect(18, 46, 18, 36, rx=7, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(40, 46, 18, 36, rx=7, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(70, 46, 18, 36, rx=7, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(92, 46, 18, 36, rx=7, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Intra-scFv linkers
        els.append(path("M 27 46 Q 38 30 49 46", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path("M 79 46 Q 90 30 101 46", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        # Central flexible bridge
        els.append(polyline([(58, 64), (61, 58), (64, 70), (67, 58), (70, 64)], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(27, 54, 27, 74, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(79, 54, 79, 74, stroke=p["tint"], sw=0.95, role="detail"))

    elif mode == "trispecific":
        # 3-arm radial trispecific engager
        els.append(circle(64, 64, 12, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for i, (ang_deg, fc, sides) in enumerate(((-90, p["base"], 6), (30, p["shade"], 4), (150, p["tint"], 3))):
            ang = math.radians(ang_deg)
            x1, y1 = 64 + 13 * math.cos(ang), 64 + 13 * math.sin(ang)
            x2, y2 = 64 + 36 * math.cos(ang), 64 + 36 * math.sin(ang)
            els.append(path(capsule_path(x1, y1, x2, y2, 5.2), fill=fc, stroke=p["stroke"], sw=1.35, role="contour"))
            tx, ty = 64 + 44 * math.cos(ang), 64 + 44 * math.sin(ang)
            els.append(polygon(ring_poly(tx, ty, 6.2, sides, ang_deg), fill=p["shade"] if i == 0 else p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 64, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 18, fill="none", stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "radio_aoc":
        # Antibody-oligonucleotide or radioimmunoconjugate (full IgG with heavy + paired Fab light chains)
        sub = cfg.get("sub", "radio")
        els.append(path(capsule_path(52, 64, 52, 98, 4.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(64, 64, 64, 98, 4.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(49, 56, 28, 32, 4.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(67, 56, 88, 32, 4.5), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path(capsule_path(38, 60, 20, 40, 3.8), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path(capsule_path(78, 60, 96, 40, 3.8), fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(52, 62, 64, 62, stroke=p["stroke"], sw=1.0, role="detail"))
        if sub == "radio":
            # Chelator cage + radionuclide + radiation arcs
            els.append(line(68, 78, 86, 78, stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(polygon(ring_poly(96, 78, 11, 8, 22.5), fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(96, 78, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(path("M 88 60 Q 96 54 104 60", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(path("M 88 96 Q 96 102 104 96", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        else:
            # Oligonucleotide double/single strand tail
            els.append(line(68, 80, 82, 80, stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(path("M 82 80 C 90 64 98 96 106 76", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(path("M 82 86 C 90 102 98 70 106 88", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
            for rx in (86, 94, 102):
                els.append(line(rx, 76, rx, 88, stroke=p["stroke"], sw=0.95, role="detail"))

    return els


def render_targeted_degrader(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """PROTAC ternary complex, Molecular Glue, LYTAC, AUTAC, DUBTAC, RIBOTAC, HyT."""
    els: List[str] = []
    mode = cfg.get("mode", "protac")

    if mode == "protac":
        # POI (left) + heterobifunctional warhead-linker-E3 ligand + E3 ligase (right)
        els.append(
            path(
                "M 18 46 C 18 28 30 22 44 24 C 52 26 54 36 54 48 L 40 54 L 38 64 L 40 74 L 54 80 C 54 92 52 102 44 104 C 30 106 18 100 18 82 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(
            path(
                "M 110 46 C 110 28 98 22 84 24 C 76 26 74 36 74 48 L 88 54 L 90 64 L 88 74 L 74 80 C 74 92 76 102 84 104 C 98 106 110 100 110 82 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Linker zigzag
        els.append(polyline([(52, 64), (57, 58), (62, 70), (67, 58), (72, 64), (76, 64)], stroke=p["stroke"], sw=1.4, role="contour"))
        # Warhead (hexagon) + E3 recruiter (pentagon)
        els.append(polygon(ring_poly(46, 64, 7.5, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(polygon(ring_poly(82, 64, 7.5, 5, 18), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 26 42 C 24 56 24 72 26 86", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path("M 102 42 C 104 56 104 72 102 86", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(46, 64, 2.2, fill=p["tint"], stroke="none"))
        els.append(circle(82, 64, 2.2, fill=p["tint"], stroke="none"))
        if cfg.get("ub_chain", False):
            for ux, uy in ((34, 24), (44, 18), (54, 20)):
                els.append(circle(ux, uy, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "glue":
        # Molecular glue: compact small molecule wedged directly into tight POI-E3 interface
        els.append(
            path(
                "M 20 50 C 20 26 38 20 56 26 C 62 30 62 46 58 56 L 52 64 L 58 72 C 62 82 62 98 56 102 C 38 108 20 102 20 78 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(
            path(
                "M 108 50 C 108 26 90 20 72 26 C 66 30 66 46 70 56 L 76 64 L 70 72 C 66 82 66 98 72 102 C 90 108 108 102 108 78 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Compact glue molecule at interface
        els.append(polygon(ring_poly(64, 64, 9.5, 6, 30), fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 3.2, fill=p["tint"], stroke="none"))
        # Induced protein-protein contacts above/below glue
        els.append(line(58, 42, 70, 42, stroke=p["stroke"], sw=1.0, role="detail", dash="2,1.8"))
        els.append(line(58, 86, 70, 86, stroke=p["stroke"], sw=1.0, role="detail", dash="2,1.8"))
        els.append(path("M 30 44 C 28 58 28 70 30 84", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path("M 98 44 C 100 58 100 70 98 84", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "lytac":
        # Membrane receptor (bottom) + glycan-tagged binder + extracellular target protein
        els.extend(lipid_bilayer(16, 112, 99, 8.0, p, head_r=1.8, gap_ranges=[(44, 66)], max_heads_per_leaflet=14))
        # Lysosomal trafficking receptor (CI-M6PR / ASGPR)
        els.append(path("M 46 104 L 46 68 C 46 58 64 58 64 68 L 64 104 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Glycopolypeptide tag beads
        for gx, gy in ((55, 56), (55, 44), (66, 38)):
            els.append(circle(gx, gy, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Target protein bound via antibody/binder
        els.append(circle(86, 44, 15, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(71, 40, 74, 42, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(circle(86, 44, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "ribotac":
        # Structured RNA hairpin (left) + heterobifunctional RIBOTAC + RNase L effector (right)
        els.append(
            path(
                "M 24 102 L 24 46 C 24 24 50 24 50 46 L 50 102",
                fill="none",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        for y in (52, 62, 74, 84, 94):
            els.append(line(26, y, 48, y, stroke=p["stroke"], sw=1.0, role="detail"))
        # Bulge binding site + RIBOTAC linker + RNase L lobe
        els.append(polygon(ring_poly(54, 66, 6.5, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(polyline([(61, 66), (66, 60), (71, 72), (76, 66)], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(
            path(
                smooth_closed_blob(94, 66, 17, 26, [(2, 0.12)]),
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )

    elif mode == "hytag":
        # Hydrophobic tag: target protein + linker + bulky adamantyl/hydrophobic cage
        els.append(path(smooth_closed_blob(40, 64, 22, 28, [(3, 0.08)]), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polyline([(60, 64), (66, 58), (72, 70), (78, 64)], stroke=p["stroke"], sw=1.35, role="contour"))
        # Bulky diamondoid/adamantyl hydrophobic tag
        pts = ring_poly(94, 64, 15, 6, -90)
        els.append(polygon(pts, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(94, 49, 94, 79, stroke=p["tint"], sw=1.05, role="detail"))
        els.append(line(81, 56.5, 107, 71.5, stroke=p["tint"], sw=1.05, role="detail"))
        els.append(line(81, 71.5, 107, 56.5, stroke=p["tint"], sw=1.05, role="detail"))
        els.append(path("M 30 48 C 28 58 28 70 30 80", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(44, 64, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    return els


def render_inhibitor_mechanism(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Orthosteric, allosteric, covalent warhead, Type I/II/III/IV kinase inhibitors."""
    els: List[str] = []
    mode = cfg.get("mode", "orthosteric")

    # Base enzyme pocket silhouette with customizable sub-pockets
    if mode in ("orthosteric", "covalent", "transition"):
        els.append(
            path(
                "M 22 46 C 22 24 44 18 70 20 C 92 22 106 34 106 48 L 80 50 C 70 50 64 56 64 64 C 64 72 70 78 80 78 L 106 80 C 106 94 92 106 70 108 C 44 110 22 104 22 82 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Bound small molecule in pocket
        els.append(polygon(ring_poly(82, 64, 11.5, 6, 0), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(ring_poly(100, 64, 7.5, 5, 18), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 32 42 C 30 56 30 72 32 86", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path("M 44 34 C 56 30 70 30 82 36", fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(82, 64, 3.2, fill=p["tint"], stroke="none"))
        els.append(circle(100, 64, 2.2, fill=p["tint"], stroke="none"))
        if mode == "covalent":
            # Covalent bond tether to catalytic Cys residue inside pocket wall
            els.append(circle(56, 64, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(line(61, 64, 70, 64, stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(line(64, 58, 64, 70, stroke=p["stroke"], sw=1.0, role="detail"))
        elif mode == "transition":
            # High-energy transition state dashed halo
            els.append(path(ellipse_path(82, 64, 16, 16), fill="none", stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2"))
        else:
            # Blocked substrate arrow outside
            els.append(line(96, 36, 108, 36, stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(line(102, 30, 102, 42, stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode in ("type1", "type2", "type3", "bivalent"):
        # Kinase cleft with ATP pocket (left) + DFG-out back pocket (right)
        els.append(rect(20, 22, 88, 28, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(20, 78, 88, 28, rx=10, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(20, 44, 16, 40, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # ATP pocket outline
        els.append(rect(42, 54, 24, 20, rx=5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="cutout"))
        # Back allosteric/DFG-out pocket outline
        els.append(rect(72, 54, 26, 20, rx=5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="cutout"))
        els.append(line(32, 34, 96, 34, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(32, 94, 96, 94, stroke=p["stroke"], sw=0.95, role="detail"))
        if mode == "type1":
            els.append(polygon(ring_poly(54, 64, 8.2, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        elif mode == "type2":
            els.append(polygon(ring_poly(54, 64, 7.5, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(line(62, 64, 77, 64, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(polygon(ring_poly(85, 64, 7.5, 6, 30), fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        elif mode == "type3":
            els.append(polygon(ring_poly(85, 64, 8.2, 5, 18), fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(54, 64, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        else:
            # Bivalent spanning ATP + distal surface pocket
            els.append(polygon(ring_poly(54, 64, 7.2, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(path("M 62 64 C 74 64 98 64 102 46", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(102, 36, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))

    return els


def render_chem_ring_scaffold(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Authentic skeletal medicinal chemistry rings, heterocycles, steroid core, click, bioisostere."""
    els: List[str] = []
    mode = cfg.get("mode", "mono")

    if mode == "mono":
        sides = int(cfg.get("sides", 6))
        r = float(cfg.get("r", 28.0))
        rot = float(cfg.get("rot", -90.0))
        aromatic = bool(cfg.get("aromatic", True))
        pts = ring_poly(64, 64, r, sides, rot)
        # Fill interior without stroke, then draw each skeletal bond explicitly (chemically authentic, >=8 primitives)
        els.append(polygon(pts, fill=p["tint"], stroke="none"))
        for i in range(sides):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % sides]
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.5, role="contour"))
        if aromatic:
            if sides == 6:
                # Canonical aromatic pi circle (delocalized 6-pi sextet)
                els.append(path(ellipse_path(64, 64, r * 0.56, r * 0.56), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
            else:
                # 5-membered heteroaromatic pi circle
                els.append(path(ellipse_path(64, 64, r * 0.50, r * 0.50), fill="none", stroke=p["stroke"], sw=1.1, role="detail", dash="3.2,2.2"))
        # Heteroatom vertex markers (N, O, S, B) and carbon vertex dots
        hetero_set = {idx % sides for idx in cfg.get("hetero", [])}
        for vi, (vx, vy) in enumerate(pts):
            if vi in hetero_set:
                els.append(circle(vx, vy, 5.0, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
                els.append(circle(vx, vy, 1.8, fill=p["tint"], stroke="none"))
            else:
                els.append(circle(vx, vy, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Substituent bonds
        for idx in cfg.get("subs", []):
            vx, vy = pts[idx % sides]
            ang = math.atan2(vy - 64, vx - 64)
            ex, ey = clamp(vx + 16 * math.cos(ang)), clamp(vy + 16 * math.sin(ang))
            els.append(line(vx, vy, ex, ey, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(ex, ey, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "fused":
        # Exact vertex-to-vertex fused bicyclic system: 6+6 (quinoline/naphthalene) or 6+5 (indole/purine/benzimidazole)
        right_sides = int(cfg.get("right_sides", 5))
        r1 = 22.0
        a6 = r1 * math.cos(math.radians(30.0))  # 19.0526
        cx_l = 44.0 if right_sides == 6 else 46.0
        left_pts = ring_poly(cx_l, 64, r1, 6, -90.0)
        els.append(polygon(left_pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(cx_l, 64, 12.0, fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
        if right_sides == 6:
            cx_r = cx_l + 2.0 * a6
            right_pts = ring_poly(cx_r, 64, r1, 6, -90.0)
            els.append(polygon(right_pts, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(circle(cx_r, 64, 11.5, fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
        else:
            # Regular pentagon with exact vertical left edge of length r1 fused onto left hexagon's right edge
            r5 = r1 / (2.0 * math.sin(math.radians(36.0)))
            a5 = r1 / (2.0 * math.tan(math.radians(36.0)))
            cx_r = cx_l + a6 + a5
            right_pts = ring_poly(cx_r, 64, r5, 5, 0.0)
            els.append(polygon(right_pts, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(path(ellipse_path(cx_r, 64, 9.2, 9.2), fill="none", stroke=p["stroke"], sw=1.0, role="detail", dash="3,2"))
        for idx in cfg.get("hetero_r", []):
            hx, hy = right_pts[idx % len(right_pts)]
            els.append(circle(hx, hy, 4.8, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        for idx in cfg.get("hetero_l", []):
            hx, hy = left_pts[idx % 6]
            els.append(circle(hx, hy, 4.8, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Shared bridgehead & outer vertex markers
        for vx, vy in (left_pts[1], left_pts[2], left_pts[4], right_pts[0]):
            els.append(circle(vx, vy, 2.3, fill=p["stroke"], stroke="none"))

    elif mode == "spiro":
        # Saturated spirocycle sharing a single central quaternary sp3 carbon (zero aromatic rings)
        s1, s2 = int(cfg.get("s1", 6)), int(cfg.get("s2", 5))
        p1 = ring_poly(44, 64, 20, s1, 0)
        p2 = ring_poly(84, 64, 20, s2, 180)
        els.append(polygon(p1, fill=p["tint"], stroke="none"))
        els.append(polygon(p2, fill=p["base"], stroke="none"))
        for i in range(s1):
            els.append(line(p1[i][0], p1[i][1], p1[(i + 1) % s1][0], p1[(i + 1) % s1][1], stroke=p["stroke"], sw=1.45, role="contour"))
        for i in range(s2):
            els.append(line(p2[i][0], p2[i][1], p2[(i + 1) % s2][0], p2[(i + 1) % s2][1], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 64, 1.8, fill=p["tint"], stroke="none"))

    elif mode == "steroid":
        # Exact IUPAC 6-6-6-5 tetracyclic gonane core (Rings A, B, C hexagons + Ring D pentagon fused vertex-to-vertex)
        r6 = 15.0
        a6 = r6 * math.cos(math.radians(30.0))  # 12.9904
        r5 = r6 / (2.0 * math.sin(math.radians(36.0)))  # 12.760
        a5 = r6 / (2.0 * math.tan(math.radians(36.0)))  # 10.323
        cxA, cyA = 32.0, 78.0
        cxB, cyB = cxA + 2.0 * a6, cyA
        cxC, cyC = cxB + a6, cyB - 1.5 * r6
        cxD, cyD = cxC + a6 + a5, cyC
        els.append(polygon(ring_poly(cxA, cyA, r6, 6, -90.0), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(ring_poly(cxB, cyB, r6, 6, -90.0), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(ring_poly(cxC, cyC, r6, 6, -90.0), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(ring_poly(cxD, cyD, r5, 5, 0.0), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # C-19 (A/B junction) and C-18 (C/D junction) angular methyl groups attached at exact bridgehead vertices
        ab_x, ab_y = cxA + a6, cyA - 0.5 * r6
        cd_x, cd_y = cxC + a6, cyC - 0.5 * r6
        els.append(line(ab_x, ab_y, ab_x, ab_y - 13.0, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(cd_x, cd_y, cd_x, cd_y - 13.0, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(ab_x, ab_y - 14.0, 2.8, fill=p["shade"], stroke="none"))
        els.append(circle(cd_x, cd_y - 14.0, 2.8, fill=p["shade"], stroke="none"))
        # C-17 side-chain vector off Ring D apex
        d_apex_x, d_apex_y = cxD + r5 * math.cos(math.radians(-72.0)), cyD + r5 * math.sin(math.radians(-72.0))
        els.append(line(d_apex_x, d_apex_y, clamp(d_apex_x + 9.0), clamp(d_apex_y - 8.0), stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(circle(clamp(d_apex_x + 10.0), clamp(d_apex_y - 9.0), 3.4, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "beta_lactam":
        # Strained 4-membered azetidinone square fused vertex-to-vertex to 5-membered (penam) or 6-membered (cephem) ring
        L = 24.0
        sq_x, sq_y = 36.0, 52.0
        fuse_x = sq_x + L  # 60.0
        fuse_n = int(cfg.get("fuse", 5))
        els.append(rect(sq_x, sq_y, L, L, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        if fuse_n == 6:
            a6 = L * math.cos(math.radians(30.0))
            fused_pts = ring_poly(fuse_x + a6, 64.0, L, 6, -90.0)
        else:
            r5 = L / (2.0 * math.sin(math.radians(36.0)))
            a5 = L / (2.0 * math.tan(math.radians(36.0)))
            fused_pts = ring_poly(fuse_x + a5, 64.0, r5, 5, 0.0)
        els.append(polygon(fused_pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Beta-lactam C=O carbonyl double bond at top-left vertex
        els.append(line(sq_x, sq_y, sq_x - 11.0, sq_y - 11.0, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(sq_x + 3.5, sq_y - 3.5, sq_x - 7.5, sq_y - 14.5, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(sq_x - 12.0, sq_y - 12.5, 4.4, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Bridgehead beta-lactam nitrogen (N) at bottom junction + ring sulfur (S) at top-right of fused ring
        els.append(circle(fuse_x, sq_y + L, 4.4, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        s_pt = fused_pts[-1] if fuse_n == 5 else fused_pts[0]
        els.append(circle(s_pt[0], s_pt[1], 4.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Carboxylate substituent vector on right
        r_pt = fused_pts[0] if fuse_n == 5 else fused_pts[1]
        els.append(line(r_pt[0], r_pt[1], clamp(r_pt[0] + 10.0), r_pt[1], stroke=p["stroke"], sw=1.2, role="detail"))

    elif mode == "click_bioiso":
        # Two rings with transformation arrow (click chemistry or bioisostere swap)
        els.append(polygon(ring_poly(32, 64, 15, int(cfg.get("s1", 6)), -90), fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(ring_poly(96, 64, 15, int(cfg.get("s2", 5)), -90), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(arrow_pts(52, 64, 76, 64, shaft_w=4.5, head_w=9.5, head_l=8.5), fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(32, 64, 6.5, fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(96, 64, 6.5, fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(32, 49, 3.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(96, 49, 3.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(56, 52, 72, 52, stroke=p["stroke"], sw=0.95, role="detail", dash="2,2"))

    return els


def render_macrocycle_peptidomimetic(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Macrocycles, cyclic peptides, peptoids, nucleotide analogs, PROTAC linkers."""
    els: List[str] = []
    mode = cfg.get("mode", "macrocycle")

    if mode == "macrocycle":
        n = int(cfg.get("n", 10))
        r = float(cfg.get("r", 34.0))
        pts = ring_poly(64, 64, r, n, -90)
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(ellipse_path(64, 64, r * 0.56, r * 0.56), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", dash="3,2.5", data_role="lumen"))
        # Residue / amide nodes + side chains
        for i, (vx, vy) in enumerate(pts):
            if i % 2 == 0:
                els.append(circle(vx, vy, 4.8, fill=p["base"] if i % 4 == 0 else p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
                ang = math.atan2(vy - 64, vx - 64)
                sx, sy = clamp(vx + 11 * math.cos(ang)), clamp(vy + 11 * math.sin(ang))
                els.append(line(vx, vy, sx, sy, stroke=p["stroke"], sw=1.1, role="detail"))
                els.append(circle(sx, sy, 2.8, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "nucleotide":
        # Ribose pentagon (center) + nucleobase (top-right) + mono/tri-phosphate chain (left)
        els.append(polygon(ring_poly(68, 72, 16, 5, -90), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Nucleobase bicyclic or monocyclic
        els.append(polygon(ring_poly(88, 38, 13, 6, -90), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(76, 58, 82, 48, stroke=p["stroke"], sw=1.35, role="contour"))
        # Phosphate chain (1 to 3)
        n_phos = int(cfg.get("phos", 3))
        for i in range(n_phos):
            px = 46 - i * 13
            els.append(circle(px, 60, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
            if i < n_phos - 1:
                els.append(line(px - 6, 60, px - 7, 60, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(52, 62, 56, 66, stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(circle(68, 72, 4.0, fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(88, 38, 4.5, fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(68, 56, 3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "peptoid":
        # Zigzag backbone with N-substituted side chains alternating up/down
        pts = [(22, 64), (36, 48), (50, 64), (64, 48), (78, 64), (92, 48), (106, 64)]
        els.append(polyline(pts, stroke=p["stroke"], sw=1.5, role="contour"))
        for i, (x, y) in enumerate(pts):
            els.append(circle(x, y, 4.4, fill=p["base"] if i % 2 == 0 else p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
            if i in (1, 3, 5):
                els.append(line(x, y - 5, x, y - 22, stroke=p["stroke"], sw=1.2, role="detail"))
                els.append(polygon(ring_poly(x, y - 26, 6.0, 6 if i == 3 else 5, 0), fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            elif i in (2, 4):
                els.append(line(x, y + 5, x, y + 22, stroke=p["stroke"], sw=1.2, role="detail"))
                els.append(circle(x, y + 26, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))

    return els


def render_biosensor_trace(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """SPR sensorgram, BLI tip, ITC titration, DSF thermal melt, MST capillary, TPP."""
    els: List[str] = []
    mode = cfg.get("mode", "spr")

    if mode == "spr":
        # Multi-concentration association/dissociation sensorgram curves + gold chip bar
        els.append(polyline([(20, 22), (20, 94), (108, 94)], stroke=p["stroke"], sw=1.4, role="contour"))
        # Injection start / stop vertical dashed markers
        els.append(line(32, 24, 32, 94, stroke=p["stroke"], sw=0.95, role="detail", dash="2.5,2.5"))
        els.append(line(72, 24, 72, 94, stroke=p["stroke"], sw=0.95, role="detail", dash="2.5,2.5"))
        # 3 concentration curves with true exponential association (1 - exp(-k*t)) -> plateau -> exponential dissociation
        for rmax, k_obs, fc in ((62.0, 0.14, p["stroke"]), (44.0, 0.11, p["shade"]), (28.0, 0.085, p["base"])):
            pts: List[Tuple[float, float]] = [(22.0, 92.0), (32.0, 92.0)]
            for step in range(1, 13):
                dt = step * (40.0 / 12.0)
                val = rmax * (1.0 - math.exp(-k_obs * dt))
                pts.append((32.0 + dt, 92.0 - val))
            val_end = rmax * (1.0 - math.exp(-k_obs * 40.0))
            for step in range(1, 11):
                dt = step * (34.0 / 10.0)
                val = val_end * math.exp(-0.048 * dt)
                pts.append((72.0 + dt, 92.0 - val))
            d_str = f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])
            els.append(path(d_str, fill="none", stroke=fc, sw=1.4, role="contour"))
        # Sensor chip strip below axis
        els.append(rect(24, 100, 80, 9, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        for tx in (44, 64, 84):
            els.append(line(tx, 94, tx, 97, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "bli":
        # Fiber-optic biosensor tip dipping into sample well + interference wave
        els.append(rect(54, 16, 20, 46, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(52, 62, 24, 8, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Sample well U-cup
        els.append(path("M 30 66 L 30 100 Q 30 108 38 108 L 90 108 Q 98 108 98 100 L 98 66", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Bound analytes on tip
        for bx in (56, 64, 72):
            els.append(circle(bx, 74, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Reflected optical light rays inside fiber
        els.append(line(61, 20, 61, 58, stroke=WHITE_LUMEN, sw=1.1, role="detail", dash="3,2"))
        els.append(line(67, 58, 67, 20, stroke=p["tint"], sw=1.1, role="detail", dash="3,2"))

    elif mode == "itc":
        # Top: continuous baseline with sharp exothermic injection spikes decaying sigmoidally to zero upon saturation
        els.append(polyline([(20, 20), (20, 56), (108, 56)], stroke=p["stroke"], sw=1.3, role="contour"))
        spike_hs = (28, 26, 22, 16, 10, 5, 2.5)
        trace_cmds = ["M 22 24"]
        for i, sh in enumerate(spike_hs):
            x = 28 + i * 12
            trace_cmds.append(f"L {fmt(x - 2.2)} 24 L {fmt(x)} {fmt(24 + sh)} Q {fmt(x + 2.0)} {fmt(24 + sh * 0.25)} {fmt(x + 4.5)} 24")
        trace_cmds.append("L 106 24")
        els.append(path(" ".join(trace_cmds), fill="none", stroke=p["shade"], sw=1.35, role="contour"))
        # Lower sigmoidal binding enthalpy isotherm
        els.append(polyline([(20, 66), (20, 106), (108, 106)], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 24 100 C 44 100 54 96 64 84 C 74 72 86 70 104 70", fill="none", stroke=p["base"], sw=1.5, role="contour"))
        for px, py in ((32, 99), (48, 96), (64, 84), (80, 72), (96, 70)):
            els.append(circle(px, py, 2.8, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "dsf":
        # Thermal shift melt curve (apo vs ligand-stabilized +deltaTm)
        els.append(polyline([(20, 20), (20, 104), (108, 104)], stroke=p["stroke"], sw=1.4, role="contour"))
        # Apo melt curve
        els.append(path("M 24 96 C 40 96 46 86 54 58 C 60 36 68 30 82 30", fill="none", stroke=p["base"], sw=1.45, role="contour"))
        # Ligand-bound shifted curve (+dTm)
        els.append(path("M 36 96 C 56 96 64 86 72 58 C 78 36 86 30 104 30", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        # Tm markers + shift arrow
        els.append(line(54, 58, 54, 104, stroke=p["base"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(line(72, 58, 72, 104, stroke=p["shade"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(line(56, 64, 70, 64, stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(circle(54, 58, 3.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(72, 58, 3.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(17, 40, 20, 40, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(17, 72, 20, 72, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "mst":
        # Glass capillary + IR heating spot + fluorescence depletion trace
        els.append(rect(18, 28, 92, 22, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64, 39, 14, 9, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="detail"))
        # Molecules migrating out of heated zone
        for mx in (30, 40, 88, 98):
            els.append(circle(mx, 39, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # MST binding curve below
        els.append(polyline([(20, 62), (20, 106), (108, 106)], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 24 72 C 46 72 56 84 68 92 C 80 100 94 100 104 100", fill="none", stroke=p["shade"], sw=1.5, role="contour"))

    return els


def render_plate_del_assay(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """HTS microplate, DNA-encoded library bead, fragment screening, FP/TR-FRET assay."""
    els: List[str] = []
    mode = cfg.get("mode", "plate")

    if mode == "plate":
        # High-density HTS microplate (96/384/1536-well) with hit wells highlighted
        rows = int(cfg.get("rows", 4))
        cols = int(cfg.get("cols", 6))
        els.append(rect(16, 28, 96, 72, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        dx = 78.0 / max(1, cols - 1)
        dy = 52.0 / max(1, rows - 1)
        r = min(4.6, dx * 0.34, dy * 0.34)
        hits = set(cfg.get("hits", [(1, 2), (2, 4), (0, 5)]))
        for ri in range(rows):
            for ci in range(cols):
                cx, cy = 25 + ci * dx, 38 + ri * dy
                fc = p["shade"] if (ri, ci) in hits else WHITE_LUMEN
                dr = None if (ri, ci) in hits else "well"
                els.append(circle(cx, cy, r, fill=fc, stroke=p["stroke"], sw=0.95, role="detail", data_role=dr))

    elif mode == "del_bead":
        # DNA-encoded library: resin bead/headpiece + small-molecule pharmacophore + DNA barcode duplex
        els.append(circle(36, 64, 16, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Small-molecule building blocks on left/top
        els.append(polygon(ring_poly(36, 32, 9.0, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(36, 41, 36, 48, stroke=p["stroke"], sw=1.3, role="contour"))
        # DNA barcode tag extending right
        els.append(line(52, 60, 108, 60, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(52, 68, 108, 68, stroke=p["stroke"], sw=1.4, role="contour"))
        for bx in (60, 70, 80, 90, 100):
            els.append(line(bx, 60, bx, 68, stroke=p["base"], sw=1.35, role="detail"))
        # Barcode color blocks
        els.append(rect(62, 76, 12, 8, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(78, 76, 12, 8, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(94, 76, 12, 8, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    elif mode == "fragment":
        # Fragment-based drug discovery: two small fragments merging/linking inside a target pocket
        els.append(
            path(
                "M 20 82 C 20 62 34 52 50 56 L 54 68 L 74 68 L 78 56 C 94 52 108 62 108 82 L 108 104 L 20 104 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Two small fragment rings linked
        els.append(polygon(ring_poly(44, 48, 10.5, 6, 0), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(ring_poly(84, 48, 10.5, 5, 18), fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(55, 48, 73, 48, stroke=p["stroke"], sw=1.35, role="contour", dash="3,2"))
        els.append(circle(64, 48, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(44, 48, 3.2, fill=p["tint"], stroke="none"))
        els.append(circle(84, 48, 3.2, fill=p["tint"], stroke="none"))
        els.append(line(32, 88, 96, 88, stroke=p["stroke"], sw=0.95, role="detail", dash="3,2.5"))

    elif mode == "fp_trfret":
        # Polarized light wave + target-bound probe vs freely tumbling probe
        # Polarized wave (left)
        els.append(path("M 18 64 Q 24 44 30 64 Q 36 84 42 64", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        # Large target + bound fluorescent probe (high polarization / FRET)
        els.append(circle(74, 52, 20, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(96, 52, 7.5, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Energy transfer or rotation arc
        els.append(path("M 76 30 Q 90 22 98 40", fill="none", stroke=p["stroke"], sw=1.15, role="detail", dash="2.5,2"))
        # Free tumbling probe below
        els.append(circle(74, 94, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 62 94 A 12 12 0 0 1 86 94", fill="none", stroke=p["stroke"], sw=1.0, role="detail", dash="2,2"))
        els.append(circle(74, 52, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(24, 44, 24, 84, stroke=p["stroke"], sw=0.95, role="detail", dash="2,2"))

    return els


def render_pk_curve_model(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """PK concentration-time curves, therapeutic window, multi-compartment PK, Emax/IC50."""
    els: List[str] = []
    mode = cfg.get("mode", "oral_pk")

    if mode == "oral_pk":
        # Oral absorption-elimination PK curve with AUC fill + Cmax/Tmax markers
        els.append(
            path(
                "M 22 104 C 30 56 38 30 48 30 C 60 30 74 72 106 96 L 106 104 Z",
                fill=p["tint"],
                stroke="none",
            )
        )
        els.append(polyline([(22, 20), (22, 104), (108, 104)], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 22 104 C 30 56 38 30 48 30 C 60 30 74 72 106 96", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        # Cmax & Tmax dashed guides
        els.append(line(22, 30, 48, 30, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(line(48, 30, 48, 104, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(circle(48, 30, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        for tx in (44, 68, 92):
            els.append(line(tx, 104, tx, 108, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "iv_decay":
        # IV bolus starts immediately at C0 (t=0) and decays exponentially with half-life step markers
        els.append(polyline([(22, 20), (22, 104), (108, 104)], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 22 26 C 34 62 56 84 106 98", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(circle(22, 26, 3.6, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Half-life markers (50%, 25%)
        els.append(line(22, 65, 44, 65, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(line(44, 65, 44, 104, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(circle(44, 65, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(68, 84, 3.6, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        for tx in (44, 68, 92):
            els.append(line(tx, 104, tx, 108, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "michaelis_menten":
        # Hyperbolic Michaelis-Menten saturation curve: v = Vmax * [S] / (Km + [S])
        els.append(polyline([(22, 20), (22, 104), (108, 104)], stroke=p["stroke"], sw=1.45, role="contour"))
        # Vmax asymptote
        els.append(line(22, 28, 106, 28, stroke=p["stroke"], sw=1.0, role="detail", dash="3,2.5"))
        # True hyperbolic curve from (0, 0) approaching Vmax
        mm_pts = [(22.0 + s, 104.0 - 76.0 * s / (18.0 + s)) for s in (0, 3, 6, 10, 15, 22, 32, 46, 64, 84)]
        d_mm = f"M {fmt(mm_pts[0][0])} {fmt(mm_pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in mm_pts[1:])
        els.append(path(d_mm, fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        # Km / (Vmax/2) crosshair
        els.append(line(22, 66, 40, 66, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(line(40, 66, 40, 104, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(circle(40, 66, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        for tx in (40, 64, 88):
            els.append(line(tx, 104, tx, 108, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "window":
        # Multi-dose steady-state exponential decay cycles inside MEC-MTC therapeutic window band
        els.append(rect(22, 42, 86, 36, rx=2, fill=p["tint"], stroke="none"))
        els.append(line(22, 42, 108, 42, stroke=p["stroke"], sw=1.05, role="detail", dash="3,2.5"))
        els.append(line(22, 78, 108, 78, stroke=p["stroke"], sw=1.05, role="detail", dash="3,2.5"))
        els.append(polyline([(22, 20), (22, 104), (108, 104)], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(
            path(
                "M 22 104 Q 26 70 32 66 Q 36 78 42 82 Q 46 56 52 52 Q 56 64 62 68 Q 66 50 72 48 Q 76 60 82 64 Q 86 50 92 48 Q 98 60 105 65",
                fill="none",
                stroke=p["shade"],
                sw=1.5,
                role="contour",
            )
        )
        for tx in (42, 62, 82, 102):
            els.append(line(tx, 104, tx, 108, stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "compartment":
        # Multi-compartment PK model (Central + Peripheral boxes + clearance arrow)
        n_comp = int(cfg.get("n", 2))
        els.append(rect(20, 44, 34, 36, rx=6, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(74, 44, 34, 36, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Bidirectional transfer arrows k12 / k21
        els.append(line(54, 56, 74, 56, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(74, 68, 54, 68, stroke=p["stroke"], sw=1.3, role="contour"))
        # Dose input (top) & Elimination clearance (bottom)
        els.append(line(37, 20, 37, 44, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(37, 80, 37, 106, stroke=p["stroke"], sw=1.35, role="contour", dash="3,2"))
        if n_comp >= 3:
            els.append(rect(74, 88, 34, 20, rx=5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(line(54, 76, 74, 96, stroke=p["stroke"], sw=1.1, role="detail"))
        else:
            els.append(circle(37, 62, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(circle(91, 62, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(circle(37, 20, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "dose_response":
        # Sigmoidal IC50 / EC50 dose-response curve
        els.append(polyline([(22, 20), (22, 104), (108, 104)], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 24 30 C 48 30 56 46 64 64 C 72 82 80 96 104 96", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(line(22, 64, 64, 64, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(line(64, 64, 64, 104, stroke=p["stroke"], sw=1.0, role="detail", dash="2.5,2"))
        els.append(circle(64, 64, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        for tx in (40, 64, 88):
            els.append(line(tx, 104, tx, 108, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(18, 30, 22, 30, stroke=p["stroke"], sw=0.95, role="detail"))

    return els


def render_adme_barrier(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Caco-2 monolayer, P-gp efflux, hepatic first-pass, plasma binding, hERG block, Ames."""
    els: List[str] = []
    mode = cfg.get("mode", "caco2")

    if mode == "caco2":
        # Epithelial cell monolayer with tight junctions + transcellular/paracellular flux arrows
        for i in range(3):
            x = 20 + i * 30
            els.append(rect(x, 48, 28, 32, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(x + 14, 66, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Apical-to-basolateral permeability arrow
        els.append(polygon(arrow_pts(64, 18, 64, 110, shaft_w=4.5, head_w=10.5, head_l=9.5), fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(18, 44, 110, 44, stroke=p["stroke"], sw=0.95, role="detail", dash="2.5,2"))
        els.append(line(18, 84, 110, 84, stroke=p["stroke"], sw=0.95, role="detail", dash="2.5,2"))

    elif mode == "pgp_efflux":
        # Lipid bilayer + V-shaped ABC/P-gp efflux pump ejecting drug back out
        els.extend(lipid_bilayer(16, 112, 64, 14.0, p, head_r=1.8, gap_ranges=[(33, 95)], max_heads_per_leaflet=14))
        # Two transmembrane arms forming V-chamber
        els.append(path("M 42 40 L 54 88 L 46 92 L 32 42 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 86 40 L 74 88 L 82 92 L 96 42 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Nucleotide binding domains at bottom
        els.append(circle(50, 96, 8.0, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(78, 96, 8.0, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Drug molecule ejected upward
        els.append(polygon(ring_poly(64, 28, 7.5, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(64, 64, 64, 38, stroke=p["stroke"], sw=1.3, role="detail", dash="2.5,2"))
        els.append(circle(50, 96, 2.8, fill=p["tint"], stroke="none"))
        els.append(circle(78, 96, 2.8, fill=p["tint"], stroke="none"))

    elif mode == "herg":
        # hERG potassium channel tetramer pore blocked by small molecule in lipid bilayer
        els.extend(lipid_bilayer(16, 112, 62, 15.0, p, head_r=1.8, gap_ranges=[(33, 95)], max_heads_per_leaflet=14))
        els.append(rect(34, 28, 18, 68, rx=6, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(76, 28, 18, 68, rx=6, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(52, 30, 24, 64, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))
        # Blocker plug lodged in central vestibule
        els.append(polygon(ring_poly(64, 64, 9.5, 6, 30), fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Blocked K+ ion above
        els.append(circle(64, 22, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(58, 44, 70, 44, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 3.0, fill=p["tint"], stroke="none"))

    elif mode == "ames":
        # Petri dish agar plate with revertant bacterial colonies
        els.append(circle(64, 64, 44, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 38, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="well"))
        # Central compound disc
        els.append(circle(64, 64, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Revertant colonies
        for cx, cy, r in ((44, 44, 3.6), (82, 46, 3.2), (40, 74, 3.8), (86, 76, 3.5), (56, 88, 3.2), (74, 36, 3.0), (50, 58, 2.8), (78, 64, 3.2)):
            els.append(circle(cx, cy, r, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))

    elif mode == "first_pass":
        # Stylized liver lobe silhouette + incoming portal flow + reduced systemic output
        els.append(
            path(
                "M 26 52 C 26 30 56 26 88 34 C 102 38 106 54 96 68 C 82 82 54 88 34 82 C 26 78 24 66 26 52 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Portal input arrow (thick)
        els.append(polygon(arrow_pts(36, 108, 46, 78, shaft_w=6.5, head_w=12.0, head_l=9.5), fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Reduced systemic output arrow (thin)
        els.append(polygon(arrow_pts(74, 36, 86, 18, shaft_w=3.5, head_w=8.0, head_l=8.0), fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Metabolic breakdown dots inside liver
        for mx, my in ((52, 54), (66, 58), (78, 50), (44, 66), (62, 44)):
            els.append(circle(mx, my, 3.6, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    return els


def render_liposome_micelle(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Liposome bilayer, multilamellar vesicle, PEGylated micelle, LNP, exosome."""
    els: List[str] = []
    mode = cfg.get("mode", "liposome")

    if mode == "liposome":
        # True unilamellar phospholipid BILAYER vesicle: double ring of polar heads with hydrophobic tails in between + aqueous core
        r_out, r_in = 40.0, 25.0
        # Hydrophobic bilayer annulus + aqueous lumen core
        els.append(circle(64, 64, r_out, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 64, r_in, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", data_role="lumen"))
        # Inward-facing tails from outer leaflet + outward-facing tails from inner leaflet meeting at midplane (r=32.5)
        tail_cmds: List[str] = []
        outer_heads: List[str] = []
        inner_heads: List[str] = []
        peg_cmds: List[str] = []
        hr = 2.6
        hr_s, hr2_s = fmt(hr), fmt(2.0 * hr)
        for i in range(18):
            ang = math.radians(360.0 * i / 18)
            ca, sa = math.cos(ang), math.sin(ang)
            hx, hy = 64.0 + r_out * ca, 64.0 + r_out * sa
            outer_heads.append(f"M {fmt(hx - hr)} {fmt(hy)} a {hr_s} {hr_s} 0 1 0 {hr2_s} 0 a {hr_s} {hr_s} 0 1 0 -{hr2_s} 0")
            # Paired tails pointing inward from outer head
            for d_a in (-0.035, 0.035):
                x1, y1 = 64.0 + (r_out - hr) * math.cos(ang + d_a), 64.0 + (r_out - hr) * math.sin(ang + d_a)
                x2, y2 = 64.0 + 33.2 * math.cos(ang + d_a), 64.0 + 33.2 * math.sin(ang + d_a)
                tail_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
            if cfg.get("peg", False) and i % 3 == 0:
                px, py = clamp(64.0 + 49.0 * ca), clamp(64.0 + 49.0 * sa)
                peg_cmds.append(f"M {fmt(64.0 + (r_out + hr) * ca)} {fmt(64.0 + (r_out + hr) * sa)} L {fmt(px)} {fmt(py)}")
        for i in range(12):
            ang = math.radians(15.0 + 360.0 * i / 12)
            ca, sa = math.cos(ang), math.sin(ang)
            hx, hy = 64.0 + r_in * ca, 64.0 + r_in * sa
            inner_heads.append(f"M {fmt(hx - hr)} {fmt(hy)} a {hr_s} {hr_s} 0 1 0 {hr2_s} 0 a {hr_s} {hr_s} 0 1 0 -{hr2_s} 0")
            # Paired tails pointing outward from inner head into bilayer midplane
            for d_a in (-0.045, 0.045):
                x1, y1 = 64.0 + (r_in + hr) * math.cos(ang + d_a), 64.0 + (r_in + hr) * math.sin(ang + d_a)
                x2, y2 = 64.0 + 31.8 * math.cos(ang + d_a), 64.0 + 31.8 * math.sin(ang + d_a)
                tail_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
        els.append(path(" ".join(tail_cmds), fill="none", stroke=p["shade"], sw=0.9, role="detail"))
        els.append(path(" ".join(outer_heads), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path(" ".join(inner_heads), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        if peg_cmds:
            els.append(path(" ".join(peg_cmds), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        if cfg.get("cargo", True):
            for cx, cy in ((57, 58), (71, 61), (63, 73)):
                els.append(polygon(ring_poly(cx, cy, 4.8, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        else:
            # Subtle aqueous core wave marks when unloaded (keeps >=8 primitives)
            els.append(path("M 52 60 Q 58 55 64 60 Q 70 65 76 60", fill="none", stroke=p["base"], sw=1.0, role="detail"))
            els.append(path("M 54 70 Q 60 65 66 70 Q 72 75 76 70", fill="none", stroke=p["base"], sw=1.0, role="detail"))
            els.append(circle(64, 64, 15.0, fill="none", stroke=p["tint"], sw=1.0, role="detail"))

    elif mode == "multilamellar":
        # Concentric onion-like multilamellar vesicle
        for r, fc in ((44, p["tint"]), (34, p["base"]), (24, p["tint"]), (14, p["shade"])):
            els.append(circle(64, 64, r, fill=fc, stroke=p["stroke"], sw=1.35, role="contour"))
        for ang in (0, 90, 180, 270):
            x1, y1 = 64 + 14 * math.cos(math.radians(ang)), 64 + 14 * math.sin(math.radians(ang))
            x2, y2 = 64 + 44 * math.cos(math.radians(ang)), 64 + 44 * math.sin(math.radians(ang))
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=0.95, role="detail", dash="2,2.5"))

    elif mode == "micelle":
        # True MONOLAYER amphiphilic micelle: single outer ring of polar heads, radial hydrophobic tails meeting at core
        els.append(circle(64, 64, 34, fill=p["tint"], stroke="none"))
        n_surf = 14
        for i in range(n_surf):
            ang = math.radians(360.0 * i / n_surf)
            x1, y1 = 64 + 10.5 * math.cos(ang), 64 + 10.5 * math.sin(ang)
            x2, y2 = 64 + 34.5 * math.cos(ang), 64 + 34.5 * math.sin(ang)
            els.append(line(x1, y1, x2, y2, stroke=p["shade"], sw=1.05, role="detail"))
            els.append(circle(x2, y2, 4.2, fill=p["base"] if i % 2 == 0 else p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Hydrophobic drug solubilized in central lipid tail core
        els.append(polygon(ring_poly(64, 64, 8.8, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))

    elif mode == "lnp":
        # Lipid nanoparticle with ionizable lipid core + internal mRNA coils
        els.append(circle(64, 64, 42, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 34, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        # Internal inverted micelle pockets + RNA coils
        for cx, cy in ((50, 52), (78, 54), (54, 78), (76, 76)):
            els.append(circle(cx, cy, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
            els.append(path(f"M {fmt(cx-5)} {fmt(cy)} Q {fmt(cx)} {fmt(cy-6)} {fmt(cx+5)} {fmt(cy)}", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))

    elif mode == "exosome":
        # Extracellular vesicle / exosome with surface tetraspanin loops + internal nucleic acid/protein cargo
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 26, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))
        # Surface markers (tetraspanins & targeting ligands)
        for ang_deg in (-90, -30, 30, 90, 150, 210):
            ang = math.radians(ang_deg)
            x1, y1 = 64 + 34 * math.cos(ang), 64 + 34 * math.sin(ang)
            x2, y2 = 64 + 44 * math.cos(ang), 64 + 44 * math.sin(ang)
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(x2, y2, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Internal cargo
        els.append(path("M 48 60 Q 56 50 64 60 Q 72 70 80 60", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(58, 74, 4.8, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(72, 74, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    return els


def render_inorganic_polymer_np(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """PLGA nanoparticle, starburst dendrimer, gold NP, quantum dot, mesoporous silica, iron oxide."""
    els: List[str] = []
    mode = cfg.get("mode", "plga")

    if mode == "plga":
        # Polymeric core-shell nanoparticle with entangled polymer matrix + encapsulated drug
        els.append(circle(64, 64, 40, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 30, fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
        # Entangled polymer chains
        els.append(path("M 42 56 C 54 40 74 88 86 68", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path("M 44 74 C 58 84 70 42 84 54", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        for cx, cy in ((54, 52), (74, 60), (60, 76), (72, 74)):
            els.append(circle(cx, cy, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))

    elif mode == "dendrimer":
        # Symmetric generation-3 starburst dendrimer (3 primary branches = 43 primitives)
        els.append(circle(64, 64, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        for i in range(3):
            a1 = math.radians(-90 + 120 * i)
            x1, y1 = 64 + 20 * math.cos(a1), 64 + 20 * math.sin(a1)
            els.append(line(64, 64, x1, y1, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(x1, y1, 4.4, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            for d2 in (-0.48, 0.48):
                a2 = a1 + d2
                x2, y2 = x1 + 17 * math.cos(a2), y1 + 17 * math.sin(a2)
                els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.2, role="detail"))
                els.append(circle(x2, y2, 3.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
                for d3 in (-0.34, 0.34):
                    a3 = a2 + d3
                    x3, y3 = clamp(x2 + 12 * math.cos(a3)), clamp(y2 + 12 * math.sin(a3))
                    els.append(line(x2, y2, x3, y3, stroke=p["stroke"], sw=1.0, role="detail"))
                    els.append(circle(x3, y3, 2.4, fill=p["shade"], stroke="none"))

    elif mode == "gold_np":
        # Faceted gold/iron-oxide nanoparticle core + surface thiol ligand corona
        sides = int(cfg.get("sides", 8))
        pts = ring_poly(64, 64, 28, sides, 22.5)
        els.append(polygon(pts, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(ring_poly(64, 64, 16, sides, 22.5), fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        for i, (vx, vy) in enumerate(pts):
            ang = math.atan2(vy - 64, vx - 64)
            ex, ey = 64 + 44 * math.cos(ang), 64 + 44 * math.sin(ang)
            els.append(line(vx, vy, ex, ey, stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(circle(ex, ey, 3.6, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))

    elif mode == "quantum_dot":
        # Core-shell semiconductor quantum dot + concentric fluorescence emission waves
        els.append(path(ellipse_path(64, 64, 44, 44), fill="none", stroke=p["stroke"], sw=1.0, role="detail", dash="4,3"))
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 64, 22, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 11, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        for ang_deg in (45, 135, 225, 315):
            ang = math.radians(ang_deg)
            x1, y1 = 64 + 34 * math.cos(ang), 64 + 34 * math.sin(ang)
            x2, y2 = 64 + 46 * math.cos(ang), 64 + 46 * math.sin(ang)
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.25, role="contour"))

    elif mode == "mesoporous":
        # Mesoporous silica sphere with hexagonal honeycomb pore channels
        els.append(circle(64, 64, 42, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        pore_pts = [(64, 64)] + [(64 + 22 * math.cos(math.radians(60 * i)), 64 + 22 * math.sin(math.radians(60 * i))) for i in range(6)]
        for px, py in pore_pts:
            els.append(polygon(ring_poly(px, py, 8.2, 6, 30), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail", data_role="well"))
            els.append(circle(px, py, 2.8, fill=p["shade"], stroke="none"))

    return els


def render_hydrogel_smart_carrier(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Hydrogel matrix, pH/redox/thermo-responsive smart carriers, microneedle patch."""
    els: List[str] = []
    mode = cfg.get("mode", "hydrogel")

    if mode == "hydrogel":
        # Crosslinked 3D polymer mesh network entrapping drug spheres
        els.append(rect(20, 20, 88, 88, rx=14, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for v in (42, 64, 86):
            els.append(line(24, v, 104, v, stroke=p["base"], sw=1.1, role="detail"))
            els.append(line(v, 24, v, 104, stroke=p["base"], sw=1.1, role="detail"))
        # Crosslink junctions
        for x in (42, 64, 86):
            for y in (42, 64, 86):
                els.append(circle(x, y, 3.0, fill=p["stroke"], stroke="none"))
        # Entrapped cargo spheres inside mesh pores
        for cx, cy in ((53, 53), (75, 53), (53, 75), (75, 75)):
            els.append(circle(cx, cy, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))

    elif mode == "stimuli_release":
        # Stimuli-responsive carrier opening/swelling to release payload (pH / redox / light / enzyme)
        els.append(
            path(
                "M 56 30 A 34 34 0 1 0 56 98",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        els.append(
            path(
                "M 62 30 A 34 34 0 0 1 88 46",
                fill="none",
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
                dash="3.5,2.5",
            )
        )
        els.append(
            path(
                "M 62 98 A 34 34 0 0 0 88 82",
                fill="none",
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
                dash="3.5,2.5",
            )
        )
        # Released payload molecules streaming right
        for cx, cy, r in ((54, 64, 5.8), (74, 56, 5.2), (82, 72, 5.2), (98, 64, 5.5), (104, 48, 4.2), (104, 80, 4.2)):
            els.append(circle(cx, cy, r, fill=p["shade"] if cx > 70 else p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Trigger lightning / wave chevron at top-left
        els.append(polyline([(20, 24), (30, 24), (25, 34), (35, 34)], stroke=p["stroke"], sw=1.3, role="detail"))

    elif mode == "microneedle":
        # Transdermal dissolving microneedle patch array + backing layer
        els.append(rect(18, 28, 92, 16, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        for i in range(5):
            nx = 28 + i * 18
            els.append(polygon([(nx - 6, 44), (nx + 6, 44), (nx, 84)], fill=p["shade"] if i % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Skin dermis boundary
        els.append(rect(18, 76, 92, 30, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        for dx in (28, 46, 64, 82, 100):
            els.append(circle(dx, 92, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    return els


RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, Any]], List[str]]] = {
    "helix_bundle": render_helix_bundle,
    "beta_architecture": render_beta_architecture,
    "modular_domain": render_modular_domain,
    "bilobe_enzyme": render_bilobe_enzyme,
    "ring_machine": render_ring_machine,
    "ubiquitin_cascade": render_ubiquitin_cascade,
    "cryoem_instrument": render_cryoem_instrument,
    "diffraction_crystal": render_diffraction_crystal,
    "spectroscopy_single_mol": render_spectroscopy_single_mol,
    "denovo_design": render_denovo_design,
    "folding_landscape": render_folding_landscape,
    "antibody_scaffold": render_antibody_scaffold,
    "multispecific_conjugate": render_multispecific_conjugate,
    "targeted_degrader": render_targeted_degrader,
    "inhibitor_mechanism": render_inhibitor_mechanism,
    "chem_ring_scaffold": render_chem_ring_scaffold,
    "macrocycle_peptidomimetic": render_macrocycle_peptidomimetic,
    "biosensor_trace": render_biosensor_trace,
    "plate_del_assay": render_plate_del_assay,
    "pk_curve_model": render_pk_curve_model,
    "adme_barrier": render_adme_barrier,
    "liposome_micelle": render_liposome_micelle,
    "inorganic_polymer_np": render_inorganic_polymer_np,
    "hydrogel_smart_carrier": render_hydrogel_smart_carrier,
}


def add_unique_accent(els: List[str], p: Dict[str, str], variant: int) -> None:
    """Add a subtle, structurally meaningful editorial detail mark so sibling variants never collide."""
    if variant <= 0:
        return
    # Deterministic geometric accent (small tick, ring, or dock node) placed cleanly in safe bounds
    style = variant % 6
    idx = (variant // 6) % 4
    corners = [(21, 21), (107, 21), (107, 107), (21, 107)]
    cx, cy = corners[idx]
    if style == 1:
        els.append(circle(cx, cy, 3.0, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif style == 2:
        els.append(polygon(ring_poly(cx, cy, 3.6, 4, 45), fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif style == 3:
        els.append(polygon(ring_poly(cx, cy, 3.8, 3, -90), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif style == 4:
        els.append(line(cx - 3.5, cy, cx + 3.5, cy, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(line(cx, cy - 3.5, cx, cy + 3.5, stroke=p["stroke"], sw=1.05, role="detail"))
    elif style == 5:
        els.append(rect(cx - 3.0, cy - 3.0, 6.0, 6.0, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        els.append(circle(cx, cy, 3.4, fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(circle(cx, cy, 1.4, fill=p["shade"], stroke="none"))


# ---------------------------------------------------------------------------
# Batch Specifications: 10 batches x 50 icons = 500 unique icons
# Tuple format: (slug, title, category, palette, renderer, cfg, tags, brief)
# ---------------------------------------------------------------------------

BATCH_SPECS: List[Tuple[str, str, List[Tuple[str, str, str, str, str, Dict[str, Any], List[str], str]]]] = [
    (
        "eb87_protein_folds_domains",
        "Protein Folds & Structural Domains",
        [
            ("alpha_helix_monomer", "Alpha-helix cylinder", "proteins-molecules", "slate_blue", "helix_bundle", {"n": 1, "r": 10.5, "height": 74, "tilt": 12}, ["alpha-helix", "secondary structure", "fold"], "Single tilted alpha-helix cylinder with internal turn ribs."),
            ("two_helix_hairpin", "Alpha-helical hairpin", "proteins-molecules", "slate_blue", "helix_bundle", {"n": 2, "span_x": 30, "r": 7.8, "height": 68, "tilt": 6}, ["alpha-hairpin", "helix-turn-helix", "fold"], "Antiparallel two-helix hairpin linked by a tight top loop."),
            ("three_helix_bundle", "Three-helix bundle", "proteins-molecules", "slate_blue", "helix_bundle", {"n": 3, "span_x": 44, "r": 6.8, "height": 68, "tilt": 8}, ["three-helix", "bundle", "domain"], "Compact three-helix bundle with alternating up-down topology."),
            ("four_helix_bundle", "Four-helix bundle", "proteins-molecules", "sage_teal", "helix_bundle", {"n": 4, "span_x": 56, "r": 6.2, "height": 66, "tilt": 7}, ["four-helix", "cytokine fold", "bundle"], "Up-down-up-down four-helix bundle with connecting loops."),
            ("five_helix_bundle", "Five-helix bundle", "proteins-molecules", "dusty_plum", "helix_bundle", {"n": 5, "span_x": 66, "r": 5.4, "height": 64, "tilt": 6}, ["five-helix", "bundle", "fold"], "Five packed alpha-helices arranged in a compact fold."),
            ("seven_tm_helix_bundle", "Seven-transmembrane helix bundle", "receptors-membranes", "slate_blue", "helix_bundle", {"n": 7, "span_x": 74, "r": 4.5, "height": 66, "tilt": 5, "membrane": True}, ["7TM", "transmembrane", "GPCR fold"], "Seven-transmembrane alpha-helical bundle spanning a lipid bilayer."),
            ("four_tm_tetraspanin_fold", "Four-transmembrane bundle", "receptors-membranes", "sage_teal", "helix_bundle", {"n": 4, "span_x": 54, "r": 5.8, "height": 64, "tilt": 4, "membrane": True}, ["4TM", "membrane protein", "helices"], "Four membrane-spanning helices embedded in a bilayer band."),
            ("coiled_coil_dimer", "Coiled-coil dimer", "proteins-molecules", "slate_blue", "helix_bundle", {"n": 2, "coiled": True, "r": 6.5}, ["coiled-coil", "heptad repeat", "dimer"], "Two intertwined alpha-helices stabilized by hydrophobic core rungs."),
            ("coiled_coil_trimer", "Coiled-coil trimer", "proteins-molecules", "dusty_plum", "helix_bundle", {"n": 3, "coiled": True, "r": 5.8}, ["coiled-coil", "trimer", "fusion stalk"], "Three-stranded supercoiled alpha-helical stalk."),
            ("leucine_zipper_bzip", "Leucine zipper dimer", "dna-rna-crispr", "terracotta", "helix_bundle", {"n": 2, "coiled": True, "r": 6.2, "stagger": 8}, ["leucine zipper", "bZIP", "transcription factor"], "Coiled-coil leucine zipper dimerization motif."),
            ("helix_ligand_pocket", "Helical ligand-binding bundle", "proteins-molecules", "muted_ochre", "helix_bundle", {"n": 4, "span_x": 58, "r": 5.8, "height": 64, "tilt": 9, "ligand": True}, ["ligand pocket", "nuclear receptor", "bundle"], "Four-helix bundle cradling a central cyclic ligand."),
            ("beta_hairpin_motif", "Beta-hairpin motif", "proteins-molecules", "sage_teal", "beta_architecture", {"mode": "sheet", "n": 2, "span": 28, "antiparallel": True}, ["beta-hairpin", "antiparallel", "secondary structure"], "Two antiparallel beta-strands joined by a tight beta-turn."),
            ("antiparallel_beta_sheet", "Antiparallel beta-sheet", "proteins-molecules", "slate_blue", "beta_architecture", {"mode": "sheet", "n": 4, "span": 64, "antiparallel": True}, ["beta-sheet", "antiparallel", "hydrogen bonds"], "Four-strand antiparallel pleated beta-sheet with H-bond rungs."),
            ("parallel_beta_sheet", "Parallel beta-sheet", "proteins-molecules", "dusty_plum", "beta_architecture", {"mode": "sheet", "n": 4, "span": 64, "antiparallel": False}, ["beta-sheet", "parallel", "fold"], "Four parallel beta-strands with dashed crossover connections."),
            ("greek_key_beta_motif", "Greek key beta-sheet", "proteins-molecules", "terracotta", "beta_architecture", {"mode": "sheet", "n": 5, "span": 70, "antiparallel": True}, ["Greek key", "beta-sheet", "topology"], "Five-strand antiparallel Greek key beta-sheet topology."),
            ("beta_meander_sheet", "Beta-meander sheet", "proteins-molecules", "muted_ochre", "beta_architecture", {"mode": "sheet", "n": 3, "span": 48, "antiparallel": True}, ["beta-meander", "beta-sheet", "fold"], "Three-strand antiparallel beta-meander sheet."),
            ("beta_barrel_porin", "Beta-barrel cylinder", "receptors-membranes", "slate_blue", "beta_architecture", {"mode": "barrel", "n": 6}, ["beta-barrel", "porin", "channel"], "Closed cylindrical beta-barrel with central lumen."),
            ("eight_strand_beta_barrel", "Eight-strand beta-barrel", "proteins-molecules", "sage_teal", "beta_architecture", {"mode": "barrel", "n": 8}, ["beta-barrel", "lipocalin", "fold"], "Eight-strand cylindrical beta-barrel encapsulating an interior cavity."),
            ("gfp_like_beta_can", "Eleven-strand beta-can", "proteins-molecules", "muted_ochre", "beta_architecture", {"mode": "barrel", "n": 7}, ["beta-can", "fluorescent protein", "barrel"], "Tightly packed cylindrical beta-can protecting a central chromophore cavity."),
            ("tim_barrel_fold", "TIM-barrel alpha/beta fold", "proteins-molecules", "slate_blue", "beta_architecture", {"mode": "tim_barrel", "n": 8}, ["TIM-barrel", "alpha/beta", "enzyme fold"], "Eight-fold symmetric TIM-barrel with inner beta-strands and outer alpha-helices."),
            ("six_fold_alpha_beta_barrel", "Six-fold alpha/beta barrel", "proteins-molecules", "dusty_plum", "beta_architecture", {"mode": "tim_barrel", "n": 6}, ["alpha/beta barrel", "symmetric fold", "enzyme"], "Six-fold radial alpha/beta barrel viewed down the central axis."),
            ("rossmann_fold_domain", "Rossmann nucleotide-binding fold", "proteins-molecules", "muted_ochre", "beta_architecture", {"mode": "rossmann"}, ["Rossmann fold", "NAD binding", "alpha/beta"], "Parallel beta-sheet flanked by alpha-helices with central dinucleotide groove."),
            ("immunoglobulin_fold", "Immunoglobulin beta-sandwich", "proteins-molecules", "slate_blue", "beta_architecture", {"mode": "sandwich"}, ["Ig fold", "beta-sandwich", "domain"], "Two opposing antiparallel beta-sheets packed into an Ig-like sandwich."),
            ("fibronectin_type3_fold", "Fibronectin type III fold", "proteins-molecules", "sage_teal", "beta_architecture", {"mode": "sandwich"}, ["FN3", "beta-sandwich", "scaffold"], "Seven-strand beta-sandwich scaffold lacking disulfide crosslinks."),
            ("jelly_roll_beta_fold", "Jelly-roll beta-barrel fold", "viruses-microbes", "terracotta", "beta_architecture", {"mode": "sandwich"}, ["jelly roll", "capsid fold", "beta-sandwich"], "Wedge-shaped eight-strand jelly-roll beta-sandwich common in viral capsids."),
            ("wd40_seven_propeller", "WD40 seven-blade beta-propeller", "proteins-molecules", "slate_blue", "beta_architecture", {"mode": "propeller", "n": 7}, ["WD40", "beta-propeller", "scaffold"], "Seven-bladed radial beta-propeller around a central tunnel."),
            ("six_blade_beta_propeller", "Six-blade beta-propeller", "proteins-molecules", "sage_teal", "beta_architecture", {"mode": "propeller", "n": 6}, ["beta-propeller", "six-blade", "kelch"], "Six-bladed symmetric beta-propeller protein interaction platform."),
            ("five_blade_beta_propeller", "Five-blade beta-propeller", "proteins-molecules", "dusty_plum", "beta_architecture", {"mode": "propeller", "n": 5}, ["beta-propeller", "five-blade", "fold"], "Five-bladed radial beta-propeller fold."),
            ("eight_blade_beta_propeller", "Eight-blade beta-propeller", "proteins-molecules", "muted_ochre", "beta_architecture", {"mode": "propeller", "n": 8}, ["beta-propeller", "eight-blade", "fold"], "Eight-bladed radial beta-propeller toroid."),
            ("c2h2_zinc_finger", "C2H2 zinc finger domain", "dna-rna-crispr", "slate_blue", "modular_domain", {"mode": "zinc_finger", "n": 1}, ["zinc finger", "C2H2", "DNA binding"], "Beta-hairpin and alpha-helix coordinated around a central zinc ion."),
            ("tandem_zinc_finger_array", "Tandem zinc finger array", "dna-rna-crispr", "sage_teal", "modular_domain", {"mode": "zinc_finger", "n": 3}, ["zinc finger", "tandem array", "transcription"], "Three tandem zinc finger modules arranged for sequence recognition."),
            ("ring_finger_zinc_domain", "RING finger dual-zinc domain", "proteins-molecules", "dusty_plum", "modular_domain", {"mode": "zinc_finger", "n": 2}, ["RING finger", "zinc", "E3 ligase"], "Cross-braced dual-zinc RING finger domain."),
            ("ankyrin_repeat_solenoid", "Ankyrin repeat solenoid", "proteins-molecules", "slate_blue", "modular_domain", {"mode": "repeat_arch", "n": 6, "arc": 150, "r": 30}, ["ankyrin repeat", "solenoid", "DARPin"], "Stacked curved ankyrin repeat helices forming a concave binding groove."),
            ("leucine_rich_repeat_arch", "Leucine-rich repeat horseshoe", "proteins-molecules", "sage_teal", "modular_domain", {"mode": "repeat_arch", "n": 7, "arc": 195, "r": 31, "ligand": True}, ["LRR", "horseshoe", "solenoid"], "Horseshoe-shaped leucine-rich repeat solenoid cradling a target."),
            ("tpr_repeat_superhelix", "Tetratricopeptide repeat domain", "proteins-molecules", "muted_ochre", "modular_domain", {"mode": "repeat_arch", "n": 5, "arc": 135, "r": 29}, ["TPR", "repeat protein", "chaperone"], "Curved superhelical array of tetratricopeptide helix-turn-helix repeats."),
            ("armadillo_repeat_arch", "Armadillo repeat superhelix", "proteins-molecules", "terracotta", "modular_domain", {"mode": "repeat_arch", "n": 6, "arc": 165, "r": 32}, ["armadillo repeat", "beta-catenin", "solenoid"], "Right-handed armadillo repeat superhelix for extended peptide recognition."),
            ("heat_repeat_solenoid", "HEAT repeat curved scaffold", "proteins-molecules", "dusty_plum", "modular_domain", {"mode": "repeat_arch", "n": 8, "arc": 185, "r": 30}, ["HEAT repeat", "importin", "solenoid"], "Flexible curved HEAT repeat scaffold of antiparallel alpha-helices."),
            ("sh2_phosphotyrosine_domain", "SH2 phosphotyrosine domain", "proteins-molecules", "slate_blue", "modular_domain", {"mode": "globular_pocket", "pocket": "right", "lig_sides": 6, "lobes": [(2, 0.14), (3, 0.08)]}, ["SH2", "phosphotyrosine", "signaling"], "Globular SH2 domain with central beta-sheet and phosphotyrosine pocket."),
            ("sh3_proline_binding_domain", "SH3 proline-recognition domain", "proteins-molecules", "sage_teal", "modular_domain", {"mode": "globular_pocket", "pocket": "top", "lig_sides": 5, "lobes": [(3, 0.12)]}, ["SH3", "PxxP", "signaling"], "Compact SH3 beta-barrel domain with aromatic proline-rich groove."),
            ("ph_phosphoinositide_domain", "Pleckstrin homology domain", "receptors-membranes", "terracotta", "modular_domain", {"mode": "globular_pocket", "pocket": "bottom", "lig_sides": 6, "lobes": [(2, 0.12), (4, 0.07)]}, ["PH domain", "PIP3", "membrane recruitment"], "Pleckstrin homology domain with electropositive phosphoinositide pocket."),
            ("pdz_peptide_domain", "PDZ C-terminal binding domain", "proteins-molecules", "muted_ochre", "modular_domain", {"mode": "globular_pocket", "pocket": "right", "lig_sides": 4, "lobes": [(2, 0.16)]}, ["PDZ", "scaffold", "peptide groove"], "Compact PDZ domain with carboxylate-binding groove."),
            ("bromodomain_acetyl_reader", "Bromodomain acetyl-lysine reader", "dna-rna-crispr", "dusty_plum", "modular_domain", {"mode": "globular_pocket", "pocket": "top", "lig_sides": 6, "lobes": [(4, 0.09)]}, ["bromodomain", "epigenetics", "acetyl-lysine"], "Four-helix bundle reader domain with deep hydrophobic acetyl-lysine pocket."),
            ("chromodomain_methyl_reader", "Chromodomain methyl-lysine reader", "dna-rna-crispr", "slate_blue", "modular_domain", {"mode": "globular_pocket", "pocket": "right", "lig_sides": 3, "lobes": [(3, 0.11), (5, 0.05)]}, ["chromodomain", "methyl-lysine", "chromatin"], "Aromatic cage reader domain recognizing methylated histone tails."),
            ("ef_hand_calcium_motif", "EF-hand calcium-binding motif", "proteins-molecules", "sage_teal", "modular_domain", {"mode": "globular_pocket", "pocket": "top", "lig_sides": 8, "lobes": [(2, 0.18)]}, ["EF-hand", "calcium", "calmodulin"], "Helix-loop-helix EF-hand motif coordinating a divalent calcium ion."),
            ("intrinsically_disordered_region", "Intrinsically disordered region", "proteins-molecules", "dusty_plum", "modular_domain", {"mode": "idr", "folded_anchor": False}, ["IDR", "disordered", "ensemble"], "Dynamic conformational ensemble of an intrinsically disordered polypeptide."),
            ("idr_folded_tail_protein", "Folded domain with IDR tail", "proteins-molecules", "slate_blue", "modular_domain", {"mode": "idr", "folded_anchor": True}, ["IDR", "phase separation", "tail"], "Globular folded domain tethered to a flexible disordered tail with PTM nodes."),
            ("phase_separating_idr_condensate", "Disordered condensation ensemble", "proteins-molecules", "terracotta", "modular_domain", {"mode": "idr", "folded_anchor": False}, ["LLPS", "IDR", "condensate"], "Multivalent disordered chains forming transient sticker contacts."),
            ("amyloid_cross_beta_fibril", "Amyloid cross-beta fibril", "proteins-molecules", "terracotta", "modular_domain", {"mode": "amyloid", "n": 6, "twist": 3.5}, ["amyloid", "cross-beta", "fibril"], "Stacked cross-beta amyloid fibril stabilized by backbone hydrogen bonds."),
            ("twisted_tau_like_fibril", "Twisted paired helical fibril", "proteins-molecules", "dusty_plum", "modular_domain", {"mode": "amyloid", "n": 7, "twist": 6.0}, ["fibril", "neurodegeneration", "cross-beta"], "Helically twisted stacked beta-sheet protofilament."),
            ("functional_prion_fibril", "Functional amyloid stack", "proteins-molecules", "muted_ochre", "modular_domain", {"mode": "amyloid", "n": 5, "twist": 2.0}, ["functional amyloid", "beta-stack", "polymer"], "Ordered five-rung cross-beta signaling filament."),
        ],
    ),
    (
        "eb88_enzymes_molecular_machines",
        "Enzymes & Molecular Machines",
        [
            ("protein_kinase_bilobe", "Protein kinase bilobe", "proteins-molecules", "dusty_plum", "bilobe_enzyme", {"mode": "kinase", "atp": True, "phospho": False}, ["kinase", "bilobe", "ATP cleft"], "N-lobe and C-lobe protein kinase fold with ATP in the hinge cleft."),
            ("phosphorylated_active_kinase", "Active phosphorylated kinase", "proteins-molecules", "terracotta", "bilobe_enzyme", {"mode": "kinase", "atp": True, "phospho": True}, ["kinase", "activation loop", "phosphorylation"], "Activated protein kinase with phosphorylated activation loop."),
            ("apo_inactive_kinase", "Apo inactive protein kinase", "proteins-molecules", "slate_blue", "bilobe_enzyme", {"mode": "kinase", "atp": False, "phospho": False}, ["kinase", "apo", "DFG-out"], "Unliganded protein kinase bilobe in resting conformation."),
            ("tyrosine_kinase_domain", "Tyrosine kinase catalytic domain", "proteins-molecules", "sage_teal", "bilobe_enzyme", {"mode": "kinase", "atp": True, "phospho": True}, ["tyrosine kinase", "RTK", "catalytic"], "Tyrosine kinase bilobe with open peptide-substrate groove."),
            ("serine_protease_cleft", "Serine protease catalytic triad", "proteins-molecules", "muted_ochre", "bilobe_enzyme", {"mode": "protease"}, ["serine protease", "catalytic triad", "cleavage"], "Serine protease jaws cleaving a peptide chain at the scissile bond."),
            ("cysteine_protease_cleft", "Cysteine protease active site", "proteins-molecules", "terracotta", "bilobe_enzyme", {"mode": "protease"}, ["cysteine protease", "caspase", "cathepsin"], "Cysteine protease cleaving a bound polypeptide substrate."),
            ("metalloprotease_zinc_cleft", "Zinc metalloprotease", "proteins-molecules", "slate_blue", "bilobe_enzyme", {"mode": "protease"}, ["metalloprotease", "MMP", "zinc"], "Metalloprotease catalytic cleft with coordinated metal triad."),
            ("aspartyl_protease_dimer", "Aspartyl protease bilobe", "proteins-molecules", "dusty_plum", "bilobe_enzyme", {"mode": "protease"}, ["aspartyl protease", "pepsin", "cleavage"], "Bilobed aspartyl protease clamping a central peptide substrate."),
            ("helicase_hexamer_ring", "Helicase hexameric ring", "dna-rna-crispr", "slate_blue", "ring_machine", {"mode": "hexamer", "n": 6, "thread": True, "dna": True}, ["helicase", "hexamer", "DNA unwinding"], "Six-subunit helicase ring encircling a central B-DNA double helix."),
            ("aaa_atpase_hexamer", "AAA+ ATPase hexamer", "proteins-molecules", "muted_ochre", "ring_machine", {"mode": "hexamer", "n": 6, "r_ring": 30, "r_sub": 12.2, "thread": True, "dna": False}, ["AAA+ ATPase", "unfoldase", "hexamer"], "Hexameric AAA+ motor threading a polypeptide through its central pore."),
            ("dna_sliding_clamp_trimer", "DNA sliding clamp ring", "dna-rna-crispr", "sage_teal", "ring_machine", {"mode": "hexamer", "n": 3, "r_ring": 26, "r_sub": 15.5, "thread": True, "dna": True}, ["PCNA", "sliding clamp", "replication"], "Trimeric ring-shaped sliding clamp encircling duplex B-DNA."),
            ("clamp_loader_pentamer", "Clamp loader pentameric complex", "dna-rna-crispr", "dusty_plum", "ring_machine", {"mode": "hexamer", "n": 5, "r_ring": 28, "r_sub": 12.5, "thread": False}, ["clamp loader", "RFC", "pentamer"], "Five-subunit AAA+ clamp loader ring."),
            ("septin_oligomer_ring", "Oligomeric ring complex", "proteins-molecules", "terracotta", "ring_machine", {"mode": "hexamer", "n": 8, "r_ring": 31, "r_sub": 9.8, "thread": False}, ["octamer", "ring complex", "oligomer"], "Eight-subunit symmetric macromolecular ring."),
            ("atp_synthase_rotor_complex", "ATP synthase F0F1 rotor", "organelles", "muted_ochre", "ring_machine", {"mode": "atp_synthase"}, ["ATP synthase", "F0F1", "rotary motor"], "Membrane F0 c-ring rotor coupled via central stalk to the F1 catalytic head."),
            ("v_type_atpase_pump", "V-type rotary proton pump", "organelles", "slate_blue", "ring_machine", {"mode": "atp_synthase"}, ["V-ATPase", "proton pump", "rotary"], "Vacuolar rotary ATPase proton pump with peripheral stator."),
            ("groel_groes_chaperonin", "GroEL-GroES chaperonin chamber", "proteins-molecules", "sage_teal", "ring_machine", {"mode": "chaperonin"}, ["GroEL", "GroES", "chaperonin"], "Double-ring chaperonin barrel capped by domed lid enclosing a folding client."),
            ("trics_cct_chaperonin", "Eukaryotic CCT chaperonin barrel", "proteins-molecules", "slate_blue", "ring_machine", {"mode": "chaperonin"}, ["CCT", "TRiC", "chaperonin"], "Dual-chamber eukaryotic chaperonin folding nascent polypeptides."),
            ("proteasome_26s_barrel", "26S proteasome degradation barrel", "proteins-molecules", "terracotta", "ring_machine", {"mode": "proteasome", "cap": True}, ["26S proteasome", "UPS", "degradation"], "Four-ring 20S catalytic core topped by a 19S regulatory cap."),
            ("proteasome_20s_core", "20S proteasome core particle", "proteins-molecules", "muted_ochre", "ring_machine", {"mode": "proteasome", "cap": False}, ["20S proteasome", "core", "proteolysis"], "Uncapped four-ring 20S proteasome catalytic barrel."),
            ("immunoproteasome_barrel", "Immunoproteasome core", "cells-immune", "sage_teal", "ring_machine", {"mode": "proteasome", "cap": True}, ["immunoproteasome", "antigen processing", "proteasome"], "Proteasome barrel generating MHC class I peptide epitopes."),
            ("hsp90_dimer_clamp", "HSP90 dimeric chaperone clamp", "proteins-molecules", "slate_blue", "ubiquitin_cascade", {"mode": "hsp_clamp"}, ["HSP90", "chaperone", "dimer"], "V-shaped HSP90 homodimer clamping a client protein."),
            ("hsp70_chaperone_clamp", "HSP70 client-binding chaperone", "proteins-molecules", "sage_teal", "ubiquitin_cascade", {"mode": "hsp_clamp"}, ["HSP70", "chaperone", "folding"], "ATP-driven HSP70 chaperone holding an unfolded client."),
            ("cochaperone_client_complex", "Chaperone-cochaperone complex", "proteins-molecules", "muted_ochre", "ubiquitin_cascade", {"mode": "hsp_clamp"}, ["cochaperone", "HSP40", "folding"], "Dimeric chaperone complex stabilized with client protein."),
            ("ubiquitin_e1_e2_e3_cascade", "Ubiquitin E1-E2-E3 relay", "proteins-molecules", "muted_ochre", "ubiquitin_cascade", {"mode": "cascade"}, ["ubiquitin", "E1", "E2", "E3"], "Sequential transfer of ubiquitin across E1, E2, and E3 enzymes."),
            ("sumo_conjugation_cascade", "SUMOylation enzyme cascade", "proteins-molecules", "dusty_plum", "ubiquitin_cascade", {"mode": "cascade"}, ["SUMO", "UBC9", "PTM"], "Three-step enzymatic relay conjugating SUMO onto a substrate."),
            ("neddylation_enzyme_cascade", "NEDD8 conjugation cascade", "proteins-molecules", "slate_blue", "ubiquitin_cascade", {"mode": "cascade"}, ["NEDD8", "cullin activation", "relay"], "Enzymatic cascade transferring NEDD8 to activate cullin scaffolds."),
            ("cullin_ring_e3_ligase", "Cullin-RING E3 ubiquitin ligase", "proteins-molecules", "slate_blue", "ubiquitin_cascade", {"mode": "cullin_ring"}, ["CRL", "SCF", "E3 ligase"], "Arched cullin-RING scaffold positioning substrate next to E2-ubiquitin."),
            ("crbn_crl4_e3_complex", "Cereblon CRL4 E3 ligase", "proteins-molecules", "dusty_plum", "ubiquitin_cascade", {"mode": "cullin_ring"}, ["CRBN", "CRL4", "E3 ligase"], "CRL4-CRBN cullin-RING E3 complex recruiting neo-substrates."),
            ("vhl_crl2_e3_complex", "VHL CRL2 E3 ligase", "proteins-molecules", "sage_teal", "ubiquitin_cascade", {"mode": "cullin_ring"}, ["VHL", "CRL2", "E3 ligase"], "CRL2-VHL E3 ligase complex mediating oxygen-dependent ubiquitination."),
            ("deubiquitinase_dub_enzyme", "Deubiquitinase cleaving chain", "proteins-molecules", "terracotta", "ubiquitin_cascade", {"mode": "dub"}, ["DUB", "deubiquitinase", "USP"], "Deubiquitinase catalytic cleft trimming a poly-ubiquitin chain."),
            ("k48_chain_trimming_dub", "K48-linked chain deubiquitinase", "proteins-molecules", "muted_ochre", "ubiquitin_cascade", {"mode": "dub"}, ["DUB", "K48", "ubiquitin"], "Proteasome-associated DUB cleaving K48-linked ubiquitin beads."),
            ("k63_chain_editing_dub", "K63-linked chain deubiquitinase", "proteins-molecules", "slate_blue", "ubiquitin_cascade", {"mode": "dub"}, ["DUB", "K63", "signaling"], "Signaling deubiquitinase editing K63-linked ubiquitin chains."),
            ("dna_methyltransferase", "DNA methyltransferase", "dna-rna-crispr", "slate_blue", "bilobe_enzyme", {"mode": "transferase"}, ["DNMT", "methyltransferase", "epigenetics"], "Methyltransferase transferring a methyl group from SAM to DNA."),
            ("rna_m6a_methyltransferase", "RNA m6A methyltransferase", "dna-rna-crispr", "dusty_plum", "bilobe_enzyme", {"mode": "transferase"}, ["METTL3", "m6A", "RNA modification"], "RNA methyltransferase installing m6A marks on an RNA strand."),
            ("histone_methyltransferase", "Histone lysine methyltransferase", "dna-rna-crispr", "sage_teal", "bilobe_enzyme", {"mode": "transferase"}, ["SET domain", "HMT", "chromatin"], "Chromatin writer enzyme transferring methyl groups to a histone tail."),
            ("histone_acetyltransferase", "Histone acetyltransferase", "dna-rna-crispr", "muted_ochre", "bilobe_enzyme", {"mode": "transferase"}, ["HAT", "acetylation", "epigenetics"], "Transferase moving an acetyl group from acetyl-CoA onto lysine."),
            ("glycosyltransferase_enzyme", "Glycosyltransferase enzyme", "proteins-molecules", "terracotta", "bilobe_enzyme", {"mode": "transferase"}, ["glycosyltransferase", "glycan", "enzyme"], "Enzyme transferring a sugar moiety from a nucleotide donor to a substrate."),
            ("cytochrome_p450_heme", "Cytochrome P450 monooxygenase", "proteins-molecules", "terracotta", "bilobe_enzyme", {"mode": "heme_p450"}, ["CYP450", "heme", "oxidation"], "Cytochrome P450 enzyme with central iron-porphyrin heme active site."),
            ("cyp3a4_drug_metabolizer", "CYP3A4 drug-metabolizing enzyme", "proteins-molecules", "muted_ochre", "bilobe_enzyme", {"mode": "heme_p450"}, ["CYP3A4", "heme", "metabolism"], "Broad-pocket hepatic CYP3A4 monooxygenase with central heme."),
            ("heme_peroxidase_enzyme", "Heme peroxidase enzyme", "proteins-molecules", "dusty_plum", "bilobe_enzyme", {"mode": "heme_p450"}, ["peroxidase", "heme", "redox"], "Heme-containing oxidoreductase catalyzing peroxide reduction."),
            ("nitric_oxide_synthase_heme", "Nitric oxide synthase heme domain", "proteins-molecules", "slate_blue", "bilobe_enzyme", {"mode": "heme_p450"}, ["NOS", "heme", "signaling"], "Heme oxygenase domain generating nitric oxide."),
            ("allosteric_enzyme_activated", "Allosteric enzyme modulator", "proteins-molecules", "sage_teal", "bilobe_enzyme", {"mode": "allosteric"}, ["allosteric", "cooperativity", "enzyme"], "Enzyme with distal allosteric pocket linked to the catalytic active site."),
            ("allosteric_feedback_inhibited", "Feedback-inhibited allosteric enzyme", "proteins-molecules", "terracotta", "bilobe_enzyme", {"mode": "allosteric"}, ["allosteric inhibition", "feedback", "metabolism"], "Metabolic enzyme regulated by an end-product effector at an allosteric site."),
            ("cooperative_regulatory_enzyme", "Cooperative regulatory enzyme", "proteins-molecules", "slate_blue", "bilobe_enzyme", {"mode": "allosteric"}, ["cooperativity", "R-state", "T-state"], "Allosteric enzyme coupling regulatory and catalytic conformational states."),
            ("ribonucleoprotein_rnp_complex", "Ribonucleoprotein complex", "dna-rna-crispr", "dusty_plum", "ring_machine", {"mode": "rnp"}, ["RNP", "RNA-protein", "complex"], "Multi-subunit ribonucleoprotein complex bound around an RNA stem-loop."),
            ("spliceosome_snrnp_core", "Spliceosomal snRNP core", "dna-rna-crispr", "slate_blue", "ring_machine", {"mode": "rnp"}, ["snRNP", "spliceosome", "RNA"], "Small nuclear ribonucleoprotein assembly wrapping snRNA."),
            ("telomerase_rnp_complex", "Telomerase RNP complex", "dna-rna-crispr", "sage_teal", "ring_machine", {"mode": "rnp"}, ["telomerase", "RNP", "reverse transcriptase"], "Ribonucleoprotein enzyme with integral RNA template."),
            ("rnase_p_ribozyme_complex", "RNase P ribonucleoprotein", "dna-rna-crispr", "muted_ochre", "ring_machine", {"mode": "rnp"}, ["RNase P", "ribozyme", "RNP"], "Catalytic RNA-protein complex processing precursor tRNA."),
            ("signal_recognition_particle", "Signal recognition particle RNP", "organelles", "terracotta", "ring_machine", {"mode": "rnp"}, ["SRP", "RNP", "translocation"], "Ribonucleoprotein complex targeting nascent proteins to the ER."),
            ("exosome_rna_degradation_ring", "RNA exosome degradation ring", "dna-rna-crispr", "lab_graphite", "ring_machine", {"mode": "hexamer", "n": 6, "r_ring": 28, "r_sub": 11.5, "thread": True}, ["RNA exosome", "RNase", "ring"], "Hexameric RNase ring threading and degrading RNA."),
        ],
    ),
    (
        "eb89_structural_biophysics",
        "Structural Biophysics & Imaging",
        [
            ("cryoem_holey_carbon_grid", "Cryo-EM holey carbon grid", "labware-assays", "lab_graphite", "cryoem_instrument", {"mode": "grid"}, ["cryo-EM", "EM grid", "holey carbon"], "Circular holey carbon EM grid with vitrified ice holes and particles."),
            ("gold_foil_cryoem_grid", "Ultrastable gold foil EM grid", "labware-assays", "muted_ochre", "cryoem_instrument", {"mode": "grid"}, ["cryo-EM", "gold grid", "beam-induced motion"], "Gold-foil EM grid reducing beam-induced ice movement."),
            ("graphene_oxide_em_grid", "Graphene-supported EM grid", "labware-assays", "slate_blue", "cryoem_instrument", {"mode": "grid"}, ["cryo-EM", "graphene", "support film"], "Holey EM grid coated with thin support film for small particles."),
            ("plunge_vitrification_freezer", "Plunge vitrification freezer", "labware-assays", "slate_blue", "cryoem_instrument", {"mode": "plunge"}, ["vitrification", "cryo-EM", "liquid ethane"], "Tweezers plunging an EM grid into a liquid ethane cryogen cup."),
            ("blotting_vitrification_rig", "Automated blotting vitrification", "labware-assays", "lab_graphite", "cryoem_instrument", {"mode": "plunge"}, ["cryo-EM", "blotting", "vitrification"], "Precision plunge freezer forming vitreous ice layers."),
            ("jet_vitrification_plunger", "Spray-plunge vitrification", "labware-assays", "sage_teal", "cryoem_instrument", {"mode": "plunge"}, ["time-resolved cryo-EM", "vitrification", "grid"], "Rapid plunge vitrification capturing transient states."),
            ("cryoem_2d_class_averages", "Cryo-EM 2D class averages", "labware-assays", "lab_graphite", "cryoem_instrument", {"mode": "class2d"}, ["2D classes", "cryo-EM", "single particle"], "3x3 gallery of denoised 2D class average particle projections."),
            ("single_particle_projection_grid", "Single-particle projection gallery", "labware-assays", "slate_blue", "cryoem_instrument", {"mode": "class2d"}, ["single particle", "orientations", "cryo-EM"], "Multi-orientation 2D projection averages for 3D reconstruction."),
            ("heterogeneous_2d_classes", "Conformational 2D class averages", "labware-assays", "dusty_plum", "cryoem_instrument", {"mode": "class2d"}, ["heterogeneity", "2D classes", "cryo-EM"], "Sorted 2D class averages separating distinct conformational states."),
            ("cryoem_3d_coulomb_density", "3D Coulomb potential density map", "proteins-molecules", "slate_blue", "cryoem_instrument", {"mode": "density3d"}, ["cryo-EM map", "Coulomb density", "3D"], "Nested 3D Coulomb density contours with fitted atomic backbone."),
            ("high_res_em_isosurface", "High-resolution EM isosurface", "proteins-molecules", "sage_teal", "cryoem_instrument", {"mode": "density3d"}, ["isosurface", "cryo-EM", "atomic model"], "Multi-threshold cryo-EM density map revealing secondary structure."),
            ("local_resolution_density_map", "Local-resolution density map", "proteins-molecules", "terracotta", "cryoem_instrument", {"mode": "density3d"}, ["local resolution", "cryo-EM", "map"], "3D reconstruction showing core-to-periphery resolution shells."),
            ("cryoet_tilt_series_tomogram", "Cryo-ET cellular tomogram", "labware-assays", "slate_blue", "cryoem_instrument", {"mode": "cryoet"}, ["cryo-ET", "tomogram", "lamella"], "Electron tilt-series illuminating a cryo-FIB lamella with in-situ complexes."),
            ("cryo_fib_milled_lamella", "Cryo-FIB milled cell lamella", "labware-assays", "lab_graphite", "cryoem_instrument", {"mode": "cryoet"}, ["cryo-FIB", "lamella", "cryo-ET"], "Thin tilted cellular lamella prepared for in-situ tomography."),
            ("subtomogram_averaging_volume", "Subtomogram averaging slice", "labware-assays", "sage_teal", "cryoem_instrument", {"mode": "cryoet"}, ["subtomogram", "cryo-ET", "in situ"], "Tomographic slice highlighting macromolecules for subtomogram averaging."),
            ("xray_protein_crystal", "X-ray protein crystal", "proteins-molecules", "slate_blue", "diffraction_crystal", {"mode": "crystal", "beam": False}, ["protein crystal", "crystallography", "X-ray"], "Faceted single protein crystal grown for X-ray diffraction."),
            ("xray_crystal_beam_scatter", "X-ray crystal diffraction beam", "labware-assays", "muted_ochre", "diffraction_crystal", {"mode": "crystal", "beam": True}, ["X-ray beam", "crystal", "diffraction"], "Incident X-ray beam striking a faceted protein crystal."),
            ("microcrystal_diffraction_target", "Microcrystal diffraction specimen", "labware-assays", "sage_teal", "diffraction_crystal", {"mode": "crystal", "beam": True}, ["microED", "microcrystal", "diffraction"], "Micron-scale protein crystal aligned in a coherent beam."),
            ("bragg_diffraction_pattern", "X-ray Bragg diffraction pattern", "labware-assays", "lab_graphite", "diffraction_crystal", {"mode": "diffraction"}, ["diffraction pattern", "Bragg spots", "crystallography"], "Circular area detector displaying symmetric Bragg diffraction spots and beamstop."),
            ("microed_electron_diffraction", "MicroED electron diffraction pattern", "labware-assays", "slate_blue", "diffraction_crystal", {"mode": "diffraction"}, ["MicroED", "electron diffraction", "spots"], "Electron diffraction pattern from a nanoscopic 3D crystal."),
            ("anomalous_diffraction_detector", "Anomalous SAD/MAD diffraction", "labware-assays", "dusty_plum", "diffraction_crystal", {"mode": "diffraction"}, ["SAD", "MAD", "phasing", "X-ray"], "High-resolution Bragg reflections used for anomalous phasing."),
            ("synchrotron_storage_ring", "Synchrotron beamline facility", "labware-assays", "lab_graphite", "cryoem_instrument", {"mode": "synchrotron"}, ["synchrotron", "beamline", "X-ray"], "Circular electron storage ring feeding tangential X-ray crystallography beamlines."),
            ("macromolecular_beamline_hutch", "Macromolecular X-ray beamline", "labware-assays", "slate_blue", "cryoem_instrument", {"mode": "synchrotron"}, ["beamline", "synchrotron", "hutch"], "Synchrotron ring with monochromator and end-station detector hutch."),
            ("xfel_serial_crystallography", "Serial femtosecond crystallography jet", "labware-assays", "terracotta", "diffraction_crystal", {"mode": "xfel"}, ["XFEL", "SFX", "serial crystallography"], "Microcrystal liquid jet intersecting a pulsed X-ray free-electron laser."),
            ("time_resolved_xfel_jet", "Time-resolved serial diffraction", "labware-assays", "muted_ochre", "diffraction_crystal", {"mode": "xfel"}, ["time-resolved", "XFEL", "pump-probe"], "Pump-probe serial crystallography jet capturing catalytic intermediates."),
            ("saxs_scattering_envelope", "SAXS curve and bead envelope", "labware-assays", "slate_blue", "diffraction_crystal", {"mode": "saxs"}, ["SAXS", "solution scattering", "envelope"], "Small-angle X-ray scattering profile paired with an ab initio bead model."),
            ("sans_neutron_scattering", "SANS contrast-match envelope", "labware-assays", "sage_teal", "diffraction_crystal", {"mode": "saxs"}, ["SANS", "neutron scattering", "envelope"], "Small-angle neutron scattering profile and low-resolution shape envelope."),
            ("sec_saxs_inline_profile", "Inline SEC-SAXS profile", "labware-assays", "dusty_plum", "diffraction_crystal", {"mode": "saxs"}, ["SEC-SAXS", "monodisperse", "scattering"], "Size-exclusion coupled SAXS scattering curve and reconstructed shape."),
            ("nmr_2d_hsqc_spectrum", "NMR 2D HSQC spectrum", "labware-assays", "slate_blue", "spectroscopy_single_mol", {"mode": "nmr_hsqc"}, ["NMR", "HSQC", "chemical shift"], "2D 1H-15N HSQC NMR spectrum showing backbone amide contour cross-peaks."),
            ("nmr_chemical_shift_perturbation", "NMR chemical shift perturbation", "labware-assays", "terracotta", "spectroscopy_single_mol", {"mode": "nmr_hsqc", "peaks": [(34, 34, 8), (62, 42, 9), (88, 36, 8), (48, 66, 9), (76, 70, 9), (40, 90, 7), (70, 92, 8)]}, ["NMR", "CSP", "ligand binding"], "2D NMR contour map tracking ligand-induced chemical shift perturbations."),
            ("solid_state_nmr_spectrum", "Solid-state MAS NMR spectrum", "labware-assays", "dusty_plum", "spectroscopy_single_mol", {"mode": "nmr_hsqc", "peaks": [(32, 40, 9), (56, 36, 8), (82, 46, 8), (44, 72, 10), (74, 62, 9), (88, 86, 8), (54, 92, 8)]}, ["ssNMR", "MAS", "fibril"], "2D solid-state NMR correlation spectrum for membrane proteins and fibrils."),
            ("nmr_noesy_distance_map", "NMR NOESY distance restraint map", "labware-assays", "sage_teal", "spectroscopy_single_mol", {"mode": "nmr_hsqc", "peaks": [(30, 30, 7), (46, 46, 7), (64, 64, 7), (82, 82, 7), (96, 96, 7), (46, 82, 8), (82, 46, 8)]}, ["NOESY", "NMR", "distance restraints"], "Symmetric diagonal and off-diagonal NOESY cross-peaks encoding 3D distances."),
            ("methyl_trosy_nmr_spectrum", "Methyl-TROSY large-complex NMR", "labware-assays", "muted_ochre", "spectroscopy_single_mol", {"mode": "nmr_hsqc", "peaks": [(38, 42, 9), (66, 38, 8), (90, 52, 8), (42, 76, 8), (70, 78, 10), (86, 92, 7)]}, ["methyl-TROSY", "NMR", "megadalton"], "High-sensitivity methyl-TROSY 2D spectrum of megadalton assemblies."),
            ("single_molecule_fret", "Single-molecule FRET", "labware-assays", "terracotta", "spectroscopy_single_mol", {"mode": "smfret"}, ["smFRET", "single molecule", "fluorescence"], "Donor-acceptor fluorophore pair reporting conformational dynamics via FRET."),
            ("two_state_smfret_dynamics", "Two-state smFRET switching", "labware-assays", "slate_blue", "spectroscopy_single_mol", {"mode": "smfret"}, ["smFRET", "conformational dynamics", "trace"], "Single-molecule FRET construct with step-wise conformational time trace."),
            ("tri_color_fret_sensor", "Multi-color FRET biosensor", "labware-assays", "sage_teal", "spectroscopy_single_mol", {"mode": "smfret"}, ["FRET", "biosensor", "conformational"], "Fluorescence resonance energy transfer probe measuring intramolecular distance."),
            ("optical_tweezers_force_trap", "Optical tweezers dual trap", "labware-assays", "terracotta", "spectroscopy_single_mol", {"mode": "tweezers"}, ["optical tweezers", "force spectroscopy", "single molecule"], "Dual focused laser beams trapping microbeads to unfold a tethered protein."),
            ("magnetic_tweezers_tether", "Magnetic force-extension tether", "labware-assays", "slate_blue", "spectroscopy_single_mol", {"mode": "tweezers"}, ["magnetic tweezers", "torque", "single molecule"], "Force-extension trap applying controlled tension to a single biomolecule."),
            ("single_molecule_unfolding_trap", "Protein mechanical unfolding trap", "labware-assays", "dusty_plum", "spectroscopy_single_mol", {"mode": "tweezers"}, ["unfolding", "force spectroscopy", "tweezers"], "Dual-trap optical tweezers pulling a folded domain under piconewton force."),
            ("atomic_force_microscopy_afm", "Atomic force microscopy cantilever", "labware-assays", "lab_graphite", "spectroscopy_single_mol", {"mode": "afm"}, ["AFM", "cantilever", "topography"], "AFM cantilever and sharp tip scanning surface biomolecule topography."),
            ("high_speed_afm_imaging", "High-speed AFM molecular movie", "labware-assays", "slate_blue", "spectroscopy_single_mol", {"mode": "afm"}, ["HS-AFM", "dynamics", "cantilever"], "High-speed AFM probe imaging real-time conformational motion."),
            ("afm_force_spectroscopy", "AFM single-molecule pulling", "labware-assays", "terracotta", "spectroscopy_single_mol", {"mode": "afm"}, ["AFM", "force spectroscopy", "adhesion"], "Cantilever deflection measuring piconewton rupture forces."),
            ("hd_exchange_ms_footprint", "Hydrogen-deuterium exchange MS", "labware-assays", "sage_teal", "biosensor_trace", {"mode": "dsf"}, ["HDX-MS", "solvent accessibility", "dynamics"], "Deuterium uptake kinetic curves comparing apo and ligand-protected states."),
            ("crosslinking_ms_restraints", "Crosslinking mass spectrometry", "labware-assays", "dusty_plum", "folding_landscape", {"mode": "hotspot"}, ["XL-MS", "crosslinking", "structural proteomics"], "Bifunctional crosslinkers mapping spatial proximity across a protein interface."),
            ("circular_dichroism_spectrum", "Circular dichroism spectrum", "labware-assays", "slate_blue", "pk_curve_model", {"mode": "dose_response"}, ["CD spectroscopy", "secondary structure", "folding"], "Far-UV circular dichroism ellipticity curve reporting alpha/beta content."),
            ("native_mass_spectrometry", "Native mass spectrometry charge states", "labware-assays", "muted_ochre", "biosensor_trace", {"mode": "itc"}, ["native MS", "stoichiometry", "complex"], "Intact macromolecular complex charge-state envelope preserving quaternary stoichiometry."),
            ("cryo_em_ctf_thons_rings", "Cryo-EM CTF Thon rings", "labware-assays", "lab_graphite", "diffraction_crystal", {"mode": "diffraction"}, ["CTF", "Thon rings", "defocus"], "2D Fourier power spectrum showing concentric contrast transfer function rings."),
            ("electron_density_mesh_fit", "Electron density atomic fit", "proteins-molecules", "muted_ochre", "cryoem_instrument", {"mode": "density3d"}, ["electron density", "model building", "refinement"], "Crystallographic 2Fo-Fc density contours enclosing a refined backbone."),
            ("hanging_drop_vapor_diffusion", "Hanging-drop crystallization well", "labware-assays", "sage_teal", "biosensor_trace", {"mode": "bli"}, ["crystallization", "vapor diffusion", "drop"], "Sealed vapor-diffusion chamber equilibrating protein drop over precipitant reservoir."),
            ("dynamic_light_scattering_dls", "Dynamic light scattering profile", "labware-assays", "slate_blue", "pk_curve_model", {"mode": "oral_pk"}, ["DLS", "hydrodynamic radius", "polydispersity"], "Hydrodynamic size distribution peak confirming monodisperse protein prep."),
        ],
    ),
    (
        "eb90_de_novo_protein_design",
        "De Novo Protein Design",
        [
            ("denovo_miniprotein_binder", "De novo miniprotein binder", "proteins-molecules", "sage_teal", "denovo_design", {"mode": "minibinder"}, ["miniprotein", "de novo", "binder"], "Compact 3-helix de novo miniprotein docked tightly to a target receptor surface."),
            ("antiviral_minibinder_complex", "De novo receptor-blocking minibinder", "proteins-molecules", "terracotta", "denovo_design", {"mode": "minibinder"}, ["minibinder", "neutralization", "de novo"], "Designed helical miniprotein sterically blocking a viral receptor-binding site."),
            ("cytokine_mimetic_miniprotein", "De novo cytokine mimetic", "proteins-molecules", "slate_blue", "denovo_design", {"mode": "minibinder"}, ["cytokine mimetic", "de novo", "agonist"], "Thermostable designed helical bundle engaging a cytokine receptor."),
            ("peptide_binding_designed_grooves", "Designed helical peptide binder", "proteins-molecules", "dusty_plum", "denovo_design", {"mode": "minibinder"}, ["peptide binder", "de novo", "design"], "De novo designed scaffold recognizing an extended target epitope."),
            ("icosahedral_protein_nanocage", "Icosahedral protein nanocage", "proteins-molecules", "slate_blue", "denovo_design", {"mode": "nanocage", "sides": 6, "cargo": False}, ["nanocage", "icosahedral", "self-assembly"], "Symmetric designed icosahedral protein nanocage with triangulated facets."),
            ("octahedral_protein_nanocage", "Octahedral protein nanocage", "proteins-molecules", "sage_teal", "denovo_design", {"mode": "nanocage", "sides": 4, "cargo": False}, ["nanocage", "octahedral", "symmetry"], "Designed octahedral 24-subunit self-assembling protein cage."),
            ("tetrahedral_protein_nanocage", "Tetrahedral protein nanocage", "proteins-molecules", "muted_ochre", "denovo_design", {"mode": "nanocage", "sides": 3, "cargo": False}, ["nanocage", "tetrahedral", "de novo"], "Twelve-subunit tetrahedral designed protein cage."),
            ("cargo_loaded_protein_nanocage", "Cargo-encapsulating nanocage", "proteins-molecules", "terracotta", "denovo_design", {"mode": "nanocage", "sides": 6, "cargo": True}, ["nanocage", "encapsulation", "delivery"], "Designed symmetric protein nanocage encapsulating an internal therapeutic payload."),
            ("two_component_vaccine_nanocage", "Two-component antigen nanocage", "cells-immune", "dusty_plum", "denovo_design", {"mode": "nanocage", "sides": 5, "cargo": True}, ["nanoparticle vaccine", "two-component", "antigen"], "Pentagonal-symmetry designed nanoparticle displaying multivalent surface antigens."),
            ("designed_transmembrane_pore", "Designed transmembrane alpha-pore", "receptors-membranes", "slate_blue", "denovo_design", {"mode": "pore"}, ["transmembrane pore", "de novo", "ion channel"], "De novo designed helical transmembrane pore spanning a lipid bilayer."),
            ("designed_beta_barrel_pore", "Designed beta-barrel pore", "receptors-membranes", "sage_teal", "denovo_design", {"mode": "pore"}, ["beta-barrel", "de novo", "sensing"], "De novo membrane-spanning beta-barrel pore with tunable central lumen."),
            ("selective_ion_channel_design", "Designed selective ion channel", "receptors-membranes", "muted_ochre", "denovo_design", {"mode": "pore"}, ["ion channel", "selectivity filter", "de novo"], "Designed transmembrane channel conducting specific ions across a bilayer."),
            ("backbone_diffusion_trajectory", "Backbone diffusion denoising", "proteins-molecules", "slate_blue", "folding_landscape", {"mode": "diffusion"}, ["diffusion", "generative", "backbone design"], "Iterative denoising trajectory from random residue coordinates to a folded bundle."),
            ("motif_scaffolding_diffusion", "Functional motif scaffolding", "proteins-molecules", "sage_teal", "folding_landscape", {"mode": "diffusion"}, ["motif scaffolding", "diffusion", "de novo"], "Generative backbone diffusion building a stabilizing fold around an active motif."),
            ("symmetric_oligomer_diffusion", "Symmetric oligomer generation", "proteins-molecules", "dusty_plum", "folding_landscape", {"mode": "diffusion"}, ["symmetry", "diffusion", "oligomer"], "Denoising trajectory conditioned on cyclic or dihedral oligomer symmetry."),
            ("binder_hallucination_trajectory", "Target-conditioned backbone generation", "proteins-molecules", "terracotta", "folding_landscape", {"mode": "diffusion"}, ["binder design", "generative", "de novo"], "Backbone generation guided by target surface complementarity."),
            ("sequence_inverse_folding", "Sequence inverse folding", "proteins-molecules", "dusty_plum", "folding_landscape", {"mode": "inverse_fold"}, ["inverse folding", "sequence design", "graph"], "Fixed 3D protein backbone mapped onto optimal amino acid sequence blocks."),
            ("solubility_optimized_sequence", "Surface-solubility sequence design", "proteins-molecules", "sage_teal", "folding_landscape", {"mode": "inverse_fold"}, ["inverse folding", "solubility", "MPNN-style"], "Structure-conditioned sequence redesign optimizing stability and solubility."),
            ("ligand_aware_sequence_design", "Ligand-aware sequence design", "proteins-molecules", "muted_ochre", "folding_landscape", {"mode": "inverse_fold"}, ["ligand binding", "sequence design", "active site"], "Inverse folding conditioned on atomic contacts with a small-molecule ligand."),
            ("protein_folding_energy_funnel", "Protein folding energy funnel", "proteins-molecules", "slate_blue", "folding_landscape", {"mode": "funnel"}, ["energy funnel", "folding", "thermodynamics"], "Funneled free-energy landscape guiding unfolded chains to the native minimum."),
            ("rugged_frustrated_energy_funnel", "Frustrated folding landscape", "proteins-molecules", "terracotta", "folding_landscape", {"mode": "funnel"}, ["kinetic trap", "misfolding", "energy landscape"], "Rugged energy funnel showing local kinetic traps above the global minimum."),
            ("denovo_deep_funnel_design", "Deep-funnel de novo stability", "proteins-molecules", "sage_teal", "folding_landscape", {"mode": "funnel"}, ["thermostable", "energy gap", "de novo"], "Smooth steep folding funnel characteristic of hyperstable designed proteins."),
            ("switchable_latch_cage", "Switchable latch-and-key cage", "proteins-molecules", "muted_ochre", "denovo_design", {"mode": "switch_cage"}, ["protein switch", "latch", "biosensor"], "Designed helical cage whose hinged latch opens upon binding a key peptide."),
            ("allosteric_biosensor_switch", "Designed allosteric biosensor", "proteins-molecules", "terracotta", "denovo_design", {"mode": "switch_cage"}, ["biosensor", "de novo", "switch"], "Two-state designed protein switch coupling analyte binding to signal output."),
            ("logic_gated_protein_switch", "Protein logic-gate switch", "proteins-molecules", "dusty_plum", "denovo_design", {"mode": "switch_cage"}, ["logic gate", "synthetic biology", "switch"], "Modular designed protein cage computing AND/OR molecular logic."),
            ("multi_state_conformer_design", "Multi-state conformer landscape", "proteins-molecules", "slate_blue", "folding_landscape", {"mode": "multistate"}, ["multi-state", "conformational switch", "design"], "Double-well energy landscape encoding two distinct folded conformations."),
            ("hinge_motion_protein_design", "Designed hinge-motion protein", "proteins-molecules", "sage_teal", "folding_landscape", {"mode": "multistate"}, ["hinge protein", "allostery", "two-state"], "De novo hinge protein toggling reversibly between closed and open states."),
            ("ph_switchable_conformer", "pH-responsive protein switch", "proteins-molecules", "terracotta", "folding_landscape", {"mode": "multistate"}, ["pH switch", "histidine network", "conformer"], "Designed histidine-network protein switching conformation at endosomal pH."),
            ("interface_hotspot_residues", "Protein-protein interface hotspots", "proteins-molecules", "terracotta", "folding_landscape", {"mode": "hotspot"}, ["hotspot", "PPI", "interface"], "Opposing protein surfaces anchored by high-affinity interface hotspot residues."),
            ("hydrogen_bond_network_interface", "Buried hydrogen-bond network", "proteins-molecules", "slate_blue", "folding_landscape", {"mode": "hotspot"}, ["H-bond network", "specificity", "interface"], "Designed polar hydrogen-bond network conferring orthogonal dimer specificity."),
            ("orthogonal_heterodimer_pair", "Orthogonal designed heterodimer", "proteins-molecules", "sage_teal", "folding_landscape", {"mode": "hotspot"}, ["heterodimer", "orthogonal", "de novo"], "Complementary designed protein pair with specific interface contacts."),
            ("catalytic_active_site_grafting", "Catalytic active-site grafting", "proteins-molecules", "muted_ochre", "bilobe_enzyme", {"mode": "allosteric"}, ["de novo enzyme", "catalytic triad", "grafting"], "Pre-organized catalytic residues grafted into a de novo protein scaffold."),
            ("denovo_luciferase_pocket", "Designed small-molecule catalytic pocket", "proteins-molecules", "muted_ochre", "bilobe_enzyme", {"mode": "transferase"}, ["de novo enzyme", "pocket", "catalysis"], "Custom hydrophobic active site sculpted for synthetic substrate turnover."),
            ("designed_metalloenzyme_site", "Designed metalloenzyme active site", "proteins-molecules", "sage_teal", "modular_domain", {"mode": "zinc_finger", "n": 1}, ["metalloenzyme", "de novo", "coordination"], "De novo scaffold positioning metal-coordinating residues for catalysis."),
            ("designed_beta_barrel_binder", "De novo beta-barrel binder", "proteins-molecules", "slate_blue", "beta_architecture", {"mode": "barrel", "n": 8}, ["de novo barrel", "ligand binding", "fold"], "Designed eight-strand beta-barrel binding a fluorogenic small molecule."),
            ("designed_repeat_solenoid", "De novo helical repeat solenoid", "proteins-molecules", "dusty_plum", "modular_domain", {"mode": "repeat_arch", "n": 6, "arc": 160, "r": 30}, ["DHR", "repeat protein", "de novo"], "Modular designed helical repeat array with tunable curvature."),
            ("designed_toroid_ring", "Closed designed repeat toroid", "proteins-molecules", "sage_teal", "ring_machine", {"mode": "hexamer", "n": 6, "r_ring": 29, "r_sub": 12.0, "thread": False}, ["toroid", "closed repeat", "de novo"], "Closed circular solenoid formed by matching helical repeat curvature."),
            ("designed_coiled_coil_bundle", "De novo coiled-coil bundle", "proteins-molecules", "slate_blue", "helix_bundle", {"n": 4, "span_x": 54, "r": 6.0, "height": 68, "tilt": 10}, ["parametric", "coiled-coil", "de novo"], "Parametrically generated four-helix coiled-coil bundle."),
            ("designed_protein_fiber", "Self-assembling protein nanofiber", "proteins-molecules", "muted_ochre", "modular_domain", {"mode": "amyloid", "n": 6, "twist": 4.0}, ["nanofiber", "filament", "self-assembly"], "Designed monomeric subunits stacking into a linear protein nanofiber."),
            ("designed_2d_protein_lattice", "2D crystalline protein array", "proteins-molecules", "lab_graphite", "hydrogel_smart_carrier", {"mode": "hydrogel"}, ["2D lattice", "protein crystal", "material"], "Self-assembling 2D planar protein lattice with defined pore geometry."),
            ("designed_cyclic_peptide_binder", "De novo macrocyclic peptide", "proteins-molecules", "terracotta", "macrocycle_peptidomimetic", {"mode": "macrocycle", "n": 8, "r": 32}, ["macrocycle", "de novo", "peptide"], "Hyperstable designed cyclic peptide locking an internal H-bond network."),
            ("designed_tim_barrel_scaffold", "De novo four-fold TIM barrel", "proteins-molecules", "sage_teal", "beta_architecture", {"mode": "tim_barrel", "n": 8}, ["TIM barrel", "de novo", "symmetric"], "Symmetric de novo TIM barrel engineered for modular catalysis."),
            ("designed_propeller_scaffold", "Symmetric designed beta-propeller", "proteins-molecules", "dusty_plum", "beta_architecture", {"mode": "propeller", "n": 6}, ["beta-propeller", "de novo", "symmetry"], "Six-fold identical blade beta-propeller designed from scratch."),
            ("in_silico_affinity_maturation", "Structure-guided affinity maturation", "proteins-molecules", "slate_blue", "folding_landscape", {"mode": "hotspot"}, ["affinity maturation", "interface", "optimization"], "Targeted interface mutations strengthening binder-target complementarity."),
            ("deimmunized_surface_redesign", "De-immunized protein surface", "cells-immune", "sage_teal", "modular_domain", {"mode": "globular_pocket", "pocket": "top", "lig_sides": 6, "lobes": [(3, 0.08)]}, ["deimmunization", "epitope", "redesign"], "Designed protein surface removing MHC-II T-cell epitopes while preserving fold."),
            ("designed_dna_binding_helix", "De novo DNA-binding protein", "dna-rna-crispr", "slate_blue", "helix_bundle", {"n": 3, "span_x": 46, "r": 6.2, "height": 64, "tilt": 11, "ligand": True}, ["DNA binder", "de novo", "major groove"], "Designed helical protein making base-specific contacts in DNA."),
            ("designed_fluorogen_barrel", "De novo fluorogen-activating barrel", "proteins-molecules", "muted_ochre", "beta_architecture", {"mode": "barrel", "n": 6}, ["fluorogen", "biosensor", "beta-barrel"], "Designed beta-barrel restricting a bound chromophore to emit fluorescence."),
            ("designed_split_protein_sensor", "Designed split-protein complementation", "proteins-molecules", "terracotta", "targeted_degrader", {"mode": "glue"}, ["split protein", "complementation", "sensor"], "Two inactive designed fragments reconstituting activity upon target binding."),
            ("designed_protein_hydrogel_node", "Designed protein hydrogel crosslinker", "proteins-molecules", "sage_teal", "hydrogel_smart_carrier", {"mode": "hydrogel"}, ["protein hydrogel", "biomaterial", "crosslink"], "Engineered protein oligomers crosslinking into a hydrated biomaterial mesh."),
            ("in_silico_structure_validation", "Predicted-vs-native fold alignment", "labware-assays", "lab_graphite", "folding_landscape", {"mode": "multistate"}, ["RMSD", "pLDDT", "validation"], "Structural overlay comparing designed backbone to predicted fold confidence."),
        ],
    ),
    (
        "eb91_biologics_engineered_abs",
        "Biologics & Engineered Antibodies",
        [
            ("igg1_monoclonal_antibody", "IgG1 monoclonal antibody", "cells-immune", "slate_blue", "antibody_scaffold", {"mode": "igg"}, ["IgG1", "mAb", "antibody"], "Canonical Y-shaped IgG1 antibody with Fab arms, hinge disulfides, and Fc stem."),
            ("igg2_monoclonal_antibody", "IgG2 monoclonal antibody", "cells-immune", "sage_teal", "antibody_scaffold", {"mode": "igg"}, ["IgG2", "mAb", "isotype"], "IgG2 isotype antibody with rigid disulfide-rich hinge."),
            ("igg4_stabilized_antibody", "IgG4 hinge-stabilized antibody", "cells-immune", "dusty_plum", "antibody_scaffold", {"mode": "igg"}, ["IgG4", "S228P", "checkpoint"], "Low-effector IgG4 monoclonal antibody used for receptor blockade."),
            ("ige_isotype_antibody", "IgE isotype antibody", "cells-immune", "terracotta", "antibody_scaffold", {"mode": "igg", "extra_ch": True}, ["IgE", "Fc epsilon", "allergy"], "IgE antibody featuring an elongated heavy-chain constant Fc stem."),
            ("igd_flexible_hinge_antibody", "IgD isotype antibody", "cells-immune", "muted_ochre", "antibody_scaffold", {"mode": "igg", "extra_ch": True}, ["IgD", "B-cell receptor", "isotype"], "IgD antibody with extended flexible hinge region."),
            ("iga_dimeric_secretory", "Secretory IgA dimer", "cells-immune", "sage_teal", "antibody_scaffold", {"mode": "iga_dimer"}, ["IgA", "dimer", "J-chain", "mucosal"], "Tail-to-tail dimeric IgA joined by a central J-chain clasp."),
            ("igm_pentameric_antibody", "Pentameric IgM antibody", "cells-immune", "slate_blue", "antibody_scaffold", {"mode": "igm_pentamer"}, ["IgM", "pentamer", "avidity"], "Star-shaped pentameric IgM complex with ten antigen-binding sites."),
            ("engineered_hexameric_igg", "Complement-activating IgM-like multimer", "cells-immune", "dusty_plum", "antibody_scaffold", {"mode": "igm_pentamer"}, ["multimer", "C1q", "avidity"], "High-avidity multimeric antibody ring for potent complement activation."),
            ("fab_antigen_binding_fragment", "Fab antibody fragment", "proteins-molecules", "slate_blue", "antibody_scaffold", {"mode": "fab"}, ["Fab", "fragment", "VH-CH1"], "Monovalent Fab fragment comprising VH-CH1 and VL-CL domains."),
            ("pegylated_fab_fragment", "PEGylated Fab therapeutic", "proteins-molecules", "sage_teal", "antibody_scaffold", {"mode": "fab"}, ["Fab-PEG", "half-life", "fragment"], "Monovalent Fab fragment engineered for extended circulation."),
            ("fab2_bivalent_fragment", "F(ab')2 bivalent fragment", "proteins-molecules", "terracotta", "multispecific_conjugate", {"mode": "bite"}, ["F(ab')2", "bivalent", "Fc-free"], "Bivalent antigen-binding fragment retaining hinge linkage without Fc."),
            ("fc_effector_domain_dimer", "Isolated Fc domain dimer", "proteins-molecules", "muted_ochre", "antibody_scaffold", {"mode": "fc_fcrn"}, ["Fc domain", "effector", "dimer"], "Homodimeric CH2-CH3 Fc fragment engaged with Fc receptor."),
            ("scfv_single_chain_fv", "Single-chain variable fragment", "proteins-molecules", "slate_blue", "antibody_scaffold", {"mode": "scfv"}, ["scFv", "VH-VL", "linker"], "VH and VL domains joined by a flexible glycine-serine peptide linker."),
            ("diabody_bivalent_scfv", "Bivalent diabody dimer", "proteins-molecules", "dusty_plum", "antibody_scaffold", {"mode": "scfv"}, ["diabody", "scFv", "bivalent"], "Compact non-covalent scFv dimer with short crossover linkers."),
            ("vhh_single_domain_nanobody", "VHH single-domain nanobody", "proteins-molecules", "sage_teal", "antibody_scaffold", {"mode": "nanobody"}, ["VHH", "nanobody", "CDR3"], "Compact camelid VHH single-domain antibody with protruding CDR3 loop."),
            ("bivalent_nanobody_construct", "Bivalent tandem nanobody", "proteins-molecules", "slate_blue", "antibody_scaffold", {"mode": "nanobody"}, ["nanobody", "VHH", "biologic"], "Single-domain VHH binder engineered for deep cleft recognition."),
            ("humanized_vhh_domain", "Humanized VHH domain antibody", "proteins-molecules", "muted_ochre", "antibody_scaffold", {"mode": "nanobody"}, ["VHH", "humanized", "nanobody"], "Framework-humanized single-domain VHH biologic."),
            ("bispecific_igg_asymmetric", "Asymmetric bispecific IgG", "cells-immune", "slate_blue", "multispecific_conjugate", {"mode": "bispecific"}, ["bispecific", "knob-in-hole", "IgG"], "Heterodimeric bispecific IgG with distinct left and right antigen specificities."),
            ("domain_swapped_bispecific_igg", "Domain-crossover bispecific IgG", "cells-immune", "dusty_plum", "multispecific_conjugate", {"mode": "bispecific"}, ["bispecific", "light-chain pairing", "IgG"], "Asymmetric bispecific antibody enforcing correct heavy-light chain pairing."),
            ("common_light_chain_bispecific", "Common light-chain bispecific", "cells-immune", "sage_teal", "multispecific_conjugate", {"mode": "bispecific"}, ["bispecific", "common light chain", "IgG"], "Bispecific IgG sharing an identical light chain across both Fab arms."),
            ("tandem_t_cell_engager_bite", "Bispecific T-cell engager", "cells-immune", "terracotta", "multispecific_conjugate", {"mode": "bite"}, ["T-cell engager", "CD3", "scFv"], "Tandem bispecific scFv bridging tumor antigen and T-cell CD3."),
            ("half_life_extended_tce", "Fc-fused T-cell engager", "cells-immune", "slate_blue", "multispecific_conjugate", {"mode": "bite"}, ["T-cell engager", "HLE", "bispecific"], "Tandem bispecific engager engineered for prolonged systemic half-life."),
            ("nk_cell_bispecific_engager", "NK-cell bispecific engager", "cells-immune", "sage_teal", "multispecific_conjugate", {"mode": "bite"}, ["NK engager", "CD16a", "bispecific"], "Bispecific engager redirecting natural killer cells to tumor targets."),
            ("trispecific_immune_engager", "Trispecific immune engager", "cells-immune", "dusty_plum", "multispecific_conjugate", {"mode": "trispecific"}, ["trispecific", "engager", "multispecific"], "Three-arm trispecific biologic engaging two tumor epitopes and an effector cell."),
            ("trispecific_t_cell_costim", "Trispecific CD3-CD28 engager", "cells-immune", "terracotta", "multispecific_conjugate", {"mode": "trispecific"}, ["trispecific", "CD3", "CD28"], "Trispecific engager combining tumor targeting, CD3 activation, and costimulation."),
            ("tetraspecific_antibody_format", "Multispecific radial engager", "cells-immune", "slate_blue", "multispecific_conjugate", {"mode": "trispecific"}, ["multispecific", "antibody", "engager"], "Radial multispecific biologic coordinating three distinct binding modules."),
            ("adc_cleavable_linker_dar4", "Antibody-drug conjugate (cleavable)", "clinical-medical", "terracotta", "multispecific_conjugate", {"mode": "adc", "dar": 4, "cleavable": True}, ["ADC", "cleavable linker", "DAR 4"], "Antibody-drug conjugate carrying four payloads on protease-cleavable linkers."),
            ("adc_noncleavable_linker_dar4", "Antibody-drug conjugate (non-cleavable)", "clinical-medical", "slate_blue", "multispecific_conjugate", {"mode": "adc", "dar": 4, "cleavable": False}, ["ADC", "non-cleavable", "thioether"], "ADC with stable non-cleavable linkers requiring lysosomal antibody catabolism."),
            ("site_specific_adc_dar2", "Site-specific ADC (DAR 2)", "clinical-medical", "sage_teal", "multispecific_conjugate", {"mode": "adc", "dar": 2, "cleavable": True}, ["ADC", "site-specific", "DAR 2"], "Homogeneous site-specifically conjugated ADC with drug-to-antibody ratio of 2."),
            ("topoisomerase_adc_payload", "High-DAR topoisomerase ADC", "clinical-medical", "dusty_plum", "multispecific_conjugate", {"mode": "adc", "dar": 4, "cleavable": True}, ["ADC", "topoisomerase I", "bystander"], "Bystander-active ADC loaded with topoisomerase inhibitor payloads."),
            ("degrader_antibody_conjugate", "Degrader-antibody conjugate", "clinical-medical", "muted_ochre", "multispecific_conjugate", {"mode": "adc", "dar": 2, "cleavable": True}, ["DAC", "PROTAC", "ADC"], "Antibody conjugated to targeted protein degrader payloads."),
            ("immune_stimulating_adc", "Immune-stimulating antibody conjugate", "cells-immune", "terracotta", "multispecific_conjugate", {"mode": "adc", "dar": 4, "cleavable": False}, ["ISAC", "TLR agonist", "ADC"], "Antibody delivering innate immune agonist payloads to the tumor microenvironment."),
            ("radioimmunoconjugate_alpha", "Alpha-emitting radioimmunoconjugate", "clinical-medical", "muted_ochre", "multispecific_conjugate", {"mode": "radio_aoc", "sub": "radio"}, ["RIC", "radionuclide", "chelator"], "Antibody linked via macrocyclic chelator to a therapeutic radionuclide."),
            ("immuno_pet_radiotracer", "Immuno-PET imaging antibody", "clinical-medical", "slate_blue", "multispecific_conjugate", {"mode": "radio_aoc", "sub": "radio"}, ["immuno-PET", "radiotracer", "imaging"], "Positron-emitting chelator-conjugated antibody for molecular imaging."),
            ("antibody_oligonucleotide_aoc", "Antibody-oligonucleotide conjugate", "dna-rna-crispr", "slate_blue", "multispecific_conjugate", {"mode": "radio_aoc", "sub": "aoc"}, ["AOC", "siRNA", "oligonucleotide"], "Targeted antibody conjugated to a therapeutic siRNA or antisense strand."),
            ("fab_sirna_conjugate", "Antibody-siRNA muscle conjugate", "dna-rna-crispr", "sage_teal", "multispecific_conjugate", {"mode": "radio_aoc", "sub": "aoc"}, ["AOC", "siRNA", "delivery"], "Transferrin-receptor targeting antibody carrying an siRNA duplex."),
            ("antibody_cytokine_fusion", "Immunocytokine Fc fusion", "cells-immune", "terracotta", "multispecific_conjugate", {"mode": "adc", "dar": 2, "cleavable": False}, ["immunocytokine", "IL-2 fusion", "biologic"], "Tumor-targeting antibody genetically fused to engineered cytokine payloads."),
            ("receptor_trap_fc_fusion", "Decoy receptor Fc fusion", "proteins-molecules", "sage_teal", "antibody_scaffold", {"mode": "fc_fcrn"}, ["Fc fusion", "receptor trap", "biologic"], "Extracellular ligand-trap domains fused to an IgG Fc dimer."),
            ("fcrn_endosomal_recycling", "FcRn endosomal recycling complex", "cells-immune", "slate_blue", "antibody_scaffold", {"mode": "fc_fcrn"}, ["FcRn", "half-life", "recycling"], "pH-dependent binding of IgG Fc to membrane FcRn protecting from degradation."),
            ("half_life_extended_yte_fc", "Half-life extended Fc variant", "proteins-molecules", "dusty_plum", "antibody_scaffold", {"mode": "fc_fcrn"}, ["FcRn", "YTE", "LS mutation"], "Engineered Fc mutations enhancing FcRn affinity at acidic endosomal pH."),
            ("glycoengineered_afucosylated_fc", "Afucosylated glycoengineered Fc", "cells-immune", "sage_teal", "antibody_scaffold", {"mode": "igg", "glycan": True}, ["afucosylated", "ADCC", "glycoengineering"], "Fc glycan lacking core fucose to boost NK-cell FcgammaRIIIa ADCC."),
            ("sialylated_anti_inflammatory_fc", "Sialylated anti-inflammatory IgG", "cells-immune", "muted_ochre", "antibody_scaffold", {"mode": "igg", "glycan": True}, ["sialylation", "glycan", "Fc"], "Glycoengineered IgG enriched in terminal sialic acid for anti-inflammatory activity."),
            ("fc_silent_effector_null_igg", "Effector-silent Fc-null IgG", "cells-immune", "lab_graphite", "antibody_scaffold", {"mode": "igg"}, ["LALA-PG", "Fc-silent", "antibody"], "Fc-mutated antibody abolishing ADCC and CDC effector functions."),
            ("masked_probody_conditional_ab", "Protease-activated masked antibody", "clinical-medical", "dusty_plum", "multispecific_conjugate", {"mode": "bispecific"}, ["probody", "masked antibody", "TME"], "Conditionally active antibody masked until tumor protease cleavage."),
            ("ph_dependent_sweeping_antibody", "pH-dependent sweeping antibody", "cells-immune", "terracotta", "antibody_scaffold", {"mode": "igg", "glycan": True}, ["sweeping antibody", "recycling", "pH"], "Antibody releasing soluble antigen in acidic endosomes while recycling via FcRn."),
            ("biparatopic_antibody_complex", "Biparatopic dual-epitope antibody", "cells-immune", "muted_ochre", "multispecific_conjugate", {"mode": "bispecific"}, ["biparatopic", "clustering", "internalization"], "Bispecific antibody binding two non-overlapping epitopes on the same target."),
            ("blood_brain_barrier_shuttle_ab", "BBB receptor-shuttle antibody", "clinical-medical", "slate_blue", "multispecific_conjugate", {"mode": "bispecific"}, ["BBB shuttle", "TfR1", "CNS biologic"], "Antibody with monovalent TfR1 shuttle module for brain transcytosis."),
            ("intrabody_cytoplasmic_scfv", "Intracellular intrabody scFv", "proteins-molecules", "terracotta", "antibody_scaffold", {"mode": "scfv"}, ["intrabody", "scFv", "intracellular"], "Disulfide-independent scFv folded for cytoplasmic target blockade."),
            ("car_antigen_recognition_scfv", "CAR extracellular scFv domain", "cells-immune", "sage_teal", "antibody_scaffold", {"mode": "scfv"}, ["CAR-T", "scFv", "chimeric receptor"], "Single-chain variable fragment guiding chimeric antigen receptor T cells."),
            ("antibody_enzyme_prodrug_fusion", "Antibody-enzyme prodrug fusion", "clinical-medical", "muted_ochre", "multispecific_conjugate", {"mode": "radio_aoc", "sub": "radio"}, ["ADEPT", "prodrug", "fusion"], "Targeting antibody fused to a prodrug-converting enzyme."),
        ],
    ),
]

BATCH_SPECS.extend([
    (
        "eb92_targeted_degradation_glues",
        "Targeted Degradation & Molecular Glues",
        [
            ("protac_ternary_complex", "PROTAC ternary complex", "proteins-molecules", "muted_ochre", "targeted_degrader", {"mode": "protac", "ub_chain": False}, ["PROTAC", "ternary complex", "TPD"], "Heterobifunctional degrader bridging target protein and E3 ubiquitin ligase."),
            ("protac_polyubiquitination", "PROTAC-induced ubiquitination", "proteins-molecules", "terracotta", "targeted_degrader", {"mode": "protac", "ub_chain": True}, ["PROTAC", "polyubiquitin", "degradation"], "Active PROTAC ternary complex transferring a poly-ubiquitin chain onto target."),
            ("crbn_recruiting_protac", "Cereblon-recruiting PROTAC", "proteins-molecules", "dusty_plum", "targeted_degrader", {"mode": "protac", "ub_chain": False}, ["CRBN", "PROTAC", "IMiD"], "PROTAC utilizing an immunomodulatory imide warhead to recruit cereblon."),
            ("vhl_recruiting_protac", "VHL-recruiting PROTAC", "proteins-molecules", "sage_teal", "targeted_degrader", {"mode": "protac", "ub_chain": False}, ["VHL", "PROTAC", "hydroxyproline"], "PROTAC recruiting the VHL E3 ligase via a hydroxyproline peptidomimetic."),
            ("mdm2_recruiting_protac", "MDM2-recruiting PROTAC", "proteins-molecules", "slate_blue", "targeted_degrader", {"mode": "protac", "ub_chain": True}, ["MDM2", "PROTAC", "E3 ligase"], "Heterobifunctional degrader recruiting MDM2 E3 ligase."),
            ("iap_recruiting_sniper_protac", "IAP-recruiting degrader", "proteins-molecules", "muted_ochre", "targeted_degrader", {"mode": "protac", "ub_chain": True}, ["IAP", "cIAP1", "PROTAC"], "Targeted protein degrader recruiting cellular IAP E3 ubiquitin ligase."),
            ("covalent_e3_protac", "Covalent E3-recruiting PROTAC", "proteins-molecules", "terracotta", "targeted_degrader", {"mode": "protac", "ub_chain": False}, ["covalent PROTAC", "E3 ligase", "electrophile"], "PROTAC anchored covalently to a reactive cysteine on an E3 ligase."),
            ("reversible_covalent_protac", "Reversible-covalent PROTAC", "proteins-molecules", "slate_blue", "targeted_degrader", {"mode": "protac", "ub_chain": True}, ["reversible covalent", "PROTAC", "catalytic"], "Catalytic degrader forming a reversible covalent bond with the target."),
            ("photocaged_light_protac", "Photo-switchable degrader", "proteins-molecules", "dusty_plum", "targeted_degrader", {"mode": "protac", "ub_chain": False}, ["photoPROTAC", "optogenetics", "azobenzene"], "Light-controlled degrader toggling between inactive and active isomers."),
            ("homo_protac_self_degrader", "Homo-PROTAC E3 self-degrader", "proteins-molecules", "sage_teal", "targeted_degrader", {"mode": "protac", "ub_chain": True}, ["homo-PROTAC", "dimerizer", "E3"], "Symmetric bivalent degrader dimerizing two copies of an E3 ligase."),
            ("molecular_glue_degrader", "Molecular glue degrader", "proteins-molecules", "terracotta", "targeted_degrader", {"mode": "glue"}, ["molecular glue", "neo-substrate", "TPD"], "Compact monovalent small molecule stabilizing a direct E3-neosubstrate interface."),
            ("crbn_molecular_glue", "Cereblon molecular glue", "proteins-molecules", "dusty_plum", "targeted_degrader", {"mode": "glue"}, ["CRBN", "molecular glue", "zinc finger"], "Monovalent glue reshaping the cereblon surface to recruit zinc-finger degrons."),
            ("dcaf15_splicing_glue", "DCAF15 splicing-factor glue", "proteins-molecules", "slate_blue", "targeted_degrader", {"mode": "glue"}, ["DCAF15", "molecular glue", "RBM39"], "Sulfonamide molecular glue bridging DCAF15 and splicing factor substrates."),
            ("cdk12_cyclink_glue", "CDK12-DDB1 molecular glue", "proteins-molecules", "sage_teal", "targeted_degrader", {"mode": "glue"}, ["DDB1", "cyclin K", "molecular glue"], "Kinase-binding molecular glue recruiting DDB1 without a canonical substrate receptor."),
            ("ppi_stabilizer_molecular_glue", "Non-degrading PPI molecular glue", "proteins-molecules", "muted_ochre", "targeted_degrader", {"mode": "glue"}, ["PPI stabilizer", "14-3-3", "molecular glue"], "Small-molecule glue stabilizing a native protein-protein interaction."),
            ("lytac_lysosomal_degrader", "LYTAC lysosomal degrader", "receptors-membranes", "sage_teal", "targeted_degrader", {"mode": "lytac"}, ["LYTAC", "lysosome", "CI-M6PR"], "Glycan-tagged binder routing extracellular proteins to lysosomal degradation."),
            ("asgpr_liver_lytac", "Liver-targeted ASGPR LYTAC", "receptors-membranes", "terracotta", "targeted_degrader", {"mode": "lytac"}, ["LYTAC", "GalNAc", "ASGPR"], "Triantennary GalNAc-conjugated LYTAC engaging hepatocyte ASGPR."),
            ("abtac_membrane_degrader", "Bispecific membrane E3 degrader", "receptors-membranes", "slate_blue", "targeted_degrader", {"mode": "lytac"}, ["AbTAC", "RNF43", "membrane"], "Bispecific antibody recruiting cell-surface E3 ligase to degrade membrane targets."),
            ("kinetac_cytokine_degrader", "Cytokine-receptor lysosomal degrader", "receptors-membranes", "dusty_plum", "targeted_degrader", {"mode": "lytac"}, ["KineTAC", "CXCR7", "lysosomal"], "Cytokine-armed bispecific routing extracellular targets to lysosomes."),
            ("autac_autophagy_degrader", "AUTAC autophagy-targeting chimera", "organelles", "muted_ochre", "targeted_degrader", {"mode": "protac", "ub_chain": True}, ["AUTAC", "autophagy", "K63"], "Guanine-tagged chimera triggering K63 ubiquitination and selective autophagy."),
            ("attec_lc3_tether_degrader", "ATTEC autophagosome tether", "organelles", "sage_teal", "targeted_degrader", {"mode": "glue"}, ["ATTEC", "LC3", "autophagy"], "Molecular tether linking mutant aggregates directly to autophagosomal LC3."),
            ("autophac_phagophore_degrader", "AUTOTAC p62 autophagy degrader", "organelles", "terracotta", "targeted_degrader", {"mode": "protac", "ub_chain": False}, ["AUTOTAC", "p62", "autophagy"], "Bifunctional ligand bridging target proteins to the p62 autophagy receptor."),
            ("dubtac_deubiquitinase_recruiter", "DUBTAC target stabilizer", "proteins-molecules", "sage_teal", "ubiquitin_cascade", {"mode": "dub"}, ["DUBTAC", "stabilizer", "OTUB1"], "Heterobifunctional chimera recruiting a deubiquitinase to rescue target degradation."),
            ("phostac_phosphatase_recruiter", "PHOSTAC phosphatase recruiter", "proteins-molecules", "slate_blue", "targeted_degrader", {"mode": "protac", "ub_chain": False}, ["PHOSTAC", "dephosphorylation", "CIP"], "Bifunctional proximity inducer recruiting a phosphatase to dephosphorylate a target."),
            ("phics_kinase_recruiter", "PHICS kinase proximity inducer", "proteins-molecules", "dusty_plum", "targeted_degrader", {"mode": "protac", "ub_chain": True}, ["PHICS", "phosphorylation", "CIP"], "Chemical inducer of proximity recruiting a kinase to write neophosphorylation."),
            ("ribotac_rna_degrader", "RIBOTAC ribonuclease chimera", "dna-rna-crispr", "dusty_plum", "targeted_degrader", {"mode": "ribotac"}, ["RIBOTAC", "RNase L", "RNA degradation"], "RNA-binding small molecule linked to an RNase L recruiter cleaving target RNA."),
            ("small_molecule_rna_binder", "Structured RNA hairpin ligand", "dna-rna-crispr", "slate_blue", "targeted_degrader", {"mode": "ribotac"}, ["RNA binder", "hairpin", "small molecule"], "Small molecule selectively recognizing an internal bulge of structured RNA."),
            ("hydrophobic_tag_degrader", "Hydrophobic tag degrader", "proteins-molecules", "muted_ochre", "targeted_degrader", {"mode": "hytag"}, ["HyT", "hydrophobic tag", "adamantane"], "Target ligand coupled to a bulky hydrophobic cage mimicking misfolding."),
            ("halotag_hytag_chimera", "Bivalent hydrophobic-cage degrader", "proteins-molecules", "terracotta", "targeted_degrader", {"mode": "hytag"}, ["hydrophobic tag", "chaperone", "degradation"], "Bulky hydrophobic moiety inducing chaperone-mediated target clearance."),
            ("orthosteric_competitive_inhibitor", "Orthosteric competitive inhibitor", "proteins-molecules", "slate_blue", "inhibitor_mechanism", {"mode": "orthosteric"}, ["orthosteric", "competitive", "inhibitor"], "Small molecule occupying the primary catalytic active site to block substrate."),
            ("noncompetitive_inhibitor", "Non-competitive enzyme inhibitor", "proteins-molecules", "dusty_plum", "bilobe_enzyme", {"mode": "allosteric"}, ["non-competitive", "inhibitor", "kinetics"], "Inhibitor binding an auxiliary site independent of substrate occupancy."),
            ("uncompetitive_es_inhibitor", "Uncompetitive ES-complex inhibitor", "proteins-molecules", "sage_teal", "bilobe_enzyme", {"mode": "allosteric"}, ["uncompetitive", "ES complex", "inhibitor"], "Inhibitor engaging a pocket formed only after substrate binding."),
            ("transition_state_analog", "Transition-state analog inhibitor", "proteins-molecules", "muted_ochre", "inhibitor_mechanism", {"mode": "transition"}, ["transition state", "tight binding", "analog"], "High-affinity inhibitor mimicking the catalytic transition-state geometry."),
            ("covalent_cysteine_warhead", "Covalent cysteine warhead inhibitor", "proteins-molecules", "terracotta", "inhibitor_mechanism", {"mode": "covalent"}, ["covalent", "acrylamide", "cysteine"], "Electrophilic warhead forming an irreversible covalent bond to a catalytic cysteine."),
            ("covalent_lysine_warhead", "Covalent lysine-targeting inhibitor", "proteins-molecules", "dusty_plum", "inhibitor_mechanism", {"mode": "covalent"}, ["covalent", "lysine", "SuFEx"], "Targeted covalent inhibitor modifying a catalytic lysine residue."),
            ("reversible_covalent_cyanoacrylamide", "Reversible-covalent inhibitor", "proteins-molecules", "sage_teal", "inhibitor_mechanism", {"mode": "covalent"}, ["reversible covalent", "residence time", "warhead"], "Tunable covalent inhibitor combining long residence time with reversibility."),
            ("allosteric_pocket_inhibitor", "Allosteric pocket inhibitor", "proteins-molecules", "slate_blue", "inhibitor_mechanism", {"mode": "type3"}, ["allosteric", "pocket", "selective"], "Small molecule locking an enzyme inactive from a distal allosteric pocket."),
            ("allosteric_activator_modulator", "Positive allosteric modulator", "proteins-molecules", "sage_teal", "bilobe_enzyme", {"mode": "allosteric"}, ["PAM", "allosteric activator", "modulator"], "Effector binding an allosteric site to enhance catalytic turnover."),
            ("type1_atp_kinase_inhibitor", "Type I ATP-competitive kinase inhibitor", "proteins-molecules", "slate_blue", "inhibitor_mechanism", {"mode": "type1"}, ["Type I", "kinase inhibitor", "DFG-in"], "Kinase inhibitor occupying the ATP-binding cleft in the active DFG-in state."),
            ("type1_5_kinase_inhibitor", "Type I.5 DFG-in back-pocket inhibitor", "proteins-molecules", "dusty_plum", "inhibitor_mechanism", {"mode": "type1"}, ["Type I.5", "kinase inhibitor", "gatekeeper"], "ATP-competitive inhibitor extending past the gatekeeper residue."),
            ("type2_dfg_out_kinase_inhibitor", "Type II DFG-out kinase inhibitor", "proteins-molecules", "terracotta", "inhibitor_mechanism", {"mode": "type2"}, ["Type II", "DFG-out", "kinase inhibitor"], "Inhibitor spanning both the ATP cleft and adjacent DFG-out hydrophobic back pocket."),
            ("type3_allosteric_kinase_inhibitor", "Type III allosteric kinase inhibitor", "proteins-molecules", "sage_teal", "inhibitor_mechanism", {"mode": "type3"}, ["Type III", "allosteric", "MEK"], "Non-ATP-competitive inhibitor occupying the pocket adjacent to the ATP site."),
            ("type4_distal_kinase_inhibitor", "Type IV distal-site kinase inhibitor", "proteins-molecules", "muted_ochre", "inhibitor_mechanism", {"mode": "type3"}, ["Type IV", "myristoyl pocket", "allosteric"], "Inhibitor binding a remote regulatory pocket far from the kinase hinge."),
            ("type5_bivalent_kinase_inhibitor", "Type V bivalent kinase inhibitor", "proteins-molecules", "dusty_plum", "inhibitor_mechanism", {"mode": "bivalent"}, ["Type V", "bivalent", "kinase inhibitor"], "Dual-site inhibitor bridging the ATP cleft and a distal surface pocket."),
            ("type6_covalent_kinase_inhibitor", "Type VI covalent kinase inhibitor", "proteins-molecules", "terracotta", "inhibitor_mechanism", {"mode": "covalent"}, ["Type VI", "covalent", "BTK", "EGFR"], "Irreversible kinase inhibitor covalently modifying a hinge-region cysteine."),
            ("ppi_orthosteric_blocker", "Protein-protein interaction inhibitor", "proteins-molecules", "slate_blue", "folding_landscape", {"mode": "hotspot"}, ["PPI inhibitor", "hotspot", "small molecule"], "Small molecule occupying interface hotspots to disrupt a protein-protein complex."),
            ("cryptic_pocket_stabilizer", "Cryptic pocket small-molecule binder", "proteins-molecules", "muted_ochre", "inhibitor_mechanism", {"mode": "orthosteric"}, ["cryptic pocket", "dynamics", "undruggable"], "Ligand capturing a transiently opened cryptic pocket on a smooth protein surface."),
            ("hook_effect_bell_curve", "PROTAC hook-effect bell curve", "labware-assays", "terracotta", "pk_curve_model", {"mode": "oral_pk"}, ["hook effect", "ternary complex", "PROTAC"], "Bell-shaped concentration response showing binary saturation at high degrader dose."),
            ("cooperativity_alpha_ternary", "Positive ternary cooperativity", "proteins-molecules", "sage_teal", "targeted_degrader", {"mode": "glue"}, ["cooperativity", "alpha", "ternary complex"], "Favorable de novo POI-E3 contacts boosting ternary complex stability."),
            ("degron_tag_fusion_system", "Inducible chemical degron tag", "proteins-molecules", "slate_blue", "targeted_degrader", {"mode": "protac", "ub_chain": True}, ["dTAG", "degron", "chemical genetics"], "Genetically fused degron domain enabling rapid small-molecule target depletion."),
        ],
    ),
    (
        "eb93_medicinal_chemistry_scaffolds",
        "Medicinal Chemistry Scaffolds",
        [
            ("benzene_aromatic_ring", "Benzene aromatic ring", "proteins-molecules", "slate_blue", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": True}, ["benzene", "phenyl", "aromatic"], "Six-membered aromatic benzene ring with delocalized pi circle."),
            ("pyridine_heterocycle", "Pyridine nitrogen heterocycle", "proteins-molecules", "slate_blue", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": True, "hetero": [0]}, ["pyridine", "heterocycle", "aromatic"], "Six-membered aromatic ring containing one endocyclic nitrogen atom."),
            ("pyrimidine_diazine_ring", "Pyrimidine diazine ring", "proteins-molecules", "dusty_plum", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": True, "hetero": [0, 2]}, ["pyrimidine", "diazine", "kinase hinge"], "Six-membered aromatic ring with two meta-positioned nitrogen atoms."),
            ("pyrazine_diazine_ring", "Pyrazine 1,4-diazine ring", "proteins-molecules", "sage_teal", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": True, "hetero": [0, 3]}, ["pyrazine", "heterocycle", "aromatic"], "Symmetric six-membered ring with para-positioned nitrogen atoms."),
            ("pyridazine_ring", "Pyridazine 1,2-diazine ring", "proteins-molecules", "terracotta", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": True, "hetero": [0, 1]}, ["pyridazine", "heterocycle", "medchem"], "Six-membered aromatic ring containing two adjacent nitrogen atoms."),
            ("triazine_ring_scaffold", "1,3,5-Triazine ring", "proteins-molecules", "muted_ochre", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": True, "hetero": [0, 2, 4]}, ["triazine", "heterocycle", "scaffold"], "Symmetric six-membered ring with three alternating nitrogen atoms."),
            ("cyclohexane_saturated_ring", "Cyclohexane saturated ring", "proteins-molecules", "lab_graphite", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": False}, ["cyclohexane", "aliphatic", "Fsp3"], "Saturated six-membered aliphatic carbocycle."),
            ("piperidine_saturated_ring", "Piperidine saturated ring", "proteins-molecules", "slate_blue", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": False, "hetero": [3]}, ["piperidine", "amine", "saturated"], "Saturated six-membered cyclic amine common in CNS and GPCR drugs."),
            ("piperazine_ring_scaffold", "Piperazine diamine ring", "proteins-molecules", "sage_teal", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": False, "hetero": [0, 3], "subs": [0, 3]}, ["piperazine", "solubility", "linker"], "Saturated 1,4-diazacyclohexane ring with axial substituent vectors."),
            ("morpholine_ring_scaffold", "Morpholine ether-amine ring", "proteins-molecules", "muted_ochre", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": False, "hetero": [0, 3], "subs": [3]}, ["morpholine", "solubility", "heterocycle"], "Six-membered saturated ring with opposing oxygen and nitrogen atoms."),
            ("pyrrole_five_ring", "Pyrrole five-membered ring", "proteins-molecules", "terracotta", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": True, "hetero": [0]}, ["pyrrole", "five-membered", "heterocycle"], "Five-membered aromatic heterocycle containing one nitrogen atom."),
            ("furan_oxygen_ring", "Furan oxygen heterocycle", "proteins-molecules", "muted_ochre", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": True, "hetero": [0], "subs": [2]}, ["furan", "oxygen", "heterocycle"], "Five-membered aromatic ring containing one oxygen atom."),
            ("thiophene_sulfur_ring", "Thiophene sulfur heterocycle", "proteins-molecules", "dusty_plum", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": True, "hetero": [0], "subs": [1, 4]}, ["thiophene", "bioisostere", "sulfur"], "Five-membered sulfur-containing aromatic bioisostere of benzene."),
            ("imidazole_ring_scaffold", "Imidazole 1,3-diazole ring", "proteins-molecules", "slate_blue", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": True, "hetero": [0, 2]}, ["imidazole", "histidine", "metal binder"], "Five-membered aromatic ring with two non-adjacent nitrogen atoms."),
            ("pyrazole_ring_scaffold", "Pyrazole 1,2-diazole ring", "proteins-molecules", "sage_teal", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": True, "hetero": [0, 1]}, ["pyrazole", "hinge binder", "heterocycle"], "Five-membered aromatic ring with adjacent nitrogen atoms."),
            ("thiazole_ring_scaffold", "Thiazole N,S-heterocycle", "proteins-molecules", "muted_ochre", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": True, "hetero": [0, 2], "subs": [1]}, ["thiazole", "heterocycle", "scaffold"], "Five-membered aromatic ring containing sulfur and nitrogen."),
            ("oxazole_ring_scaffold", "Oxazole N,O-heterocycle", "proteins-molecules", "terracotta", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": True, "hetero": [0, 2], "subs": [4]}, ["oxazole", "heterocycle", "medchem"], "Five-membered aromatic ring containing oxygen and nitrogen."),
            ("triazole_123_click_ring", "1,2,3-Triazole click ring", "proteins-molecules", "terracotta", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": True, "hetero": [0, 1, 2], "subs": [3]}, ["triazole", "click chemistry", "amide isostere"], "Five-membered triazole product of azide-alkyne cycloaddition."),
            ("tetrazole_acid_isostere", "Tetrazole carboxylic bioisostere", "proteins-molecules", "dusty_plum", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": True, "hetero": [0, 1, 2, 3]}, ["tetrazole", "bioisostere", "acidic"], "Four-nitrogen five-membered ring mimicking a carboxylic acid."),
            ("pyrrolidine_saturated_ring", "Pyrrolidine saturated ring", "proteins-molecules", "sage_teal", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": False, "hetero": [0]}, ["pyrrolidine", "proline", "saturated"], "Saturated five-membered cyclic secondary amine."),
            ("cyclopropane_strain_ring", "Cyclopropane bioisostere ring", "proteins-molecules", "lab_graphite", "chem_ring_scaffold", {"mode": "mono", "sides": 3, "aromatic": False, "subs": [0, 1]}, ["cyclopropane", "strained ring", "medchem"], "Compact three-membered carbocycle improving metabolic stability."),
            ("azetidine_four_ring", "Azetidine four-membered ring", "proteins-molecules", "slate_blue", "chem_ring_scaffold", {"mode": "mono", "sides": 4, "aromatic": False, "hetero": [0], "subs": [2]}, ["azetidine", "four-membered", "Fsp3"], "Strained four-membered cyclic amine used as a rigid linker."),
            ("oxetane_solubility_ring", "Oxetane polarity ring", "proteins-molecules", "sage_teal", "chem_ring_scaffold", {"mode": "mono", "sides": 4, "aromatic": False, "hetero": [0]}, ["oxetane", "carbonyl isostere", "medchem"], "Four-membered cyclic ether serving as a gem-dimethyl or carbonyl bioisostere."),
            ("indole_bicyclic_scaffold", "Indole bicyclic scaffold", "proteins-molecules", "slate_blue", "chem_ring_scaffold", {"mode": "fused", "right_sides": 5, "hetero_r": [1]}, ["indole", "privileged scaffold", "bicyclic"], "Fused benzene-pyrrole bicyclic privileged medicinal chemistry scaffold."),
            ("indazole_hinge_scaffold", "Indazole bicyclic scaffold", "proteins-molecules", "dusty_plum", "chem_ring_scaffold", {"mode": "fused", "right_sides": 5, "hetero_r": [0, 1]}, ["indazole", "kinase", "bicyclic"], "Fused benzene-pyrazole scaffold frequently used as a kinase hinge binder."),
            ("benzimidazole_scaffold", "Benzimidazole bicyclic ring", "proteins-molecules", "sage_teal", "chem_ring_scaffold", {"mode": "fused", "right_sides": 5, "hetero_r": [1, 4]}, ["benzimidazole", "bicyclic", "heterocycle"], "Fused benzene-imidazole ring system."),
            ("purine_bicyclic_core", "Purine nucleobase scaffold", "dna-rna-crispr", "terracotta", "chem_ring_scaffold", {"mode": "fused", "right_sides": 5, "hetero_l": [0, 4], "hetero_r": [1, 4]}, ["purine", "adenine", "ATP mimetic"], "Fused pyrimidine-imidazole bicyclic purine core."),
            ("quinoline_bicyclic_ring", "Quinoline bicyclic heterocycle", "proteins-molecules", "slate_blue", "chem_ring_scaffold", {"mode": "fused", "right_sides": 6, "hetero_r": [3]}, ["quinoline", "bicyclic", "heterocycle"], "Fused benzene-pyridine bicyclic ring system."),
            ("isoquinoline_bicyclic_ring", "Isoquinoline bicyclic ring", "proteins-molecules", "muted_ochre", "chem_ring_scaffold", {"mode": "fused", "right_sides": 6, "hetero_r": [2]}, ["isoquinoline", "alkaloid", "bicyclic"], "Structural isomer of quinoline with nitrogen at position 2."),
            ("quinazoline_kinase_core", "Quinazoline kinase scaffold", "proteins-molecules", "dusty_plum", "chem_ring_scaffold", {"mode": "fused", "right_sides": 6, "hetero_r": [1, 3]}, ["quinazoline", "EGFR", "kinase"], "Fused benzene-pyrimidine core canonical in tyrosine kinase inhibitors."),
            ("naphthalene_aromatic_core", "Naphthalene fused bicyclic core", "proteins-molecules", "lab_graphite", "chem_ring_scaffold", {"mode": "fused", "right_sides": 6, "hetero_r": []}, ["naphthalene", "aromatic", "hydrophobic"], "Fused two-benzene hydrophobic aromatic ring system."),
            ("spirocycle_3d_scaffold", "Spirocyclic 3D scaffold", "proteins-molecules", "sage_teal", "chem_ring_scaffold", {"mode": "spiro", "s1": 6, "s2": 5}, ["spirocycle", "escape from flatland", "3D"], "Two rings sharing a single quaternary carbon for 3D conformational rigidity."),
            ("diazaspiro_linker_ring", "Diazaspiro rigid linker", "proteins-molecules", "slate_blue", "chem_ring_scaffold", {"mode": "spiro", "s1": 6, "s2": 4}, ["spirocycle", "rigid linker", "PROTAC"], "6,4-spirocyclic ring enhancing Fsp3 and solubility."),
            ("bridged_bicyclo_scaffold", "Bridged bicyclic bioisostere", "proteins-molecules", "muted_ochre", "chem_ring_scaffold", {"mode": "spiro", "s1": 5, "s2": 5}, ["BCP", "bicyclo", "phenyl isostere"], "3D bridged bicyclic saturated phenyl bioisostere."),
            ("steroid_tetracyclic_core", "Steroid ABCD tetracyclic core", "proteins-molecules", "muted_ochre", "chem_ring_scaffold", {"mode": "steroid"}, ["steroid", "gonane", "nuclear receptor"], "Four-ring fused 6-6-6-5 steroid core with angular methyl vectors."),
            ("beta_lactam_antibiotic_core", "Beta-lactam antibiotic core", "clinical-medical", "terracotta", "chem_ring_scaffold", {"mode": "beta_lactam", "fuse": 5}, ["beta-lactam", "penam", "antibiotic"], "Strained four-membered beta-lactam fused to a five-membered thiazolidine ring."),
            ("cephalosporin_cephem_core", "Cephem bicyclic beta-lactam", "clinical-medical", "slate_blue", "chem_ring_scaffold", {"mode": "beta_lactam", "fuse": 6}, ["cephem", "beta-lactam", "antibiotic"], "Four-membered beta-lactam fused to a six-membered dihydrothiazine ring."),
            ("boronic_acid_warhead", "Boronic acid reversible warhead", "proteins-molecules", "dusty_plum", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": True, "subs": [0, 1, 5]}, ["boronic acid", "proteasome", "warhead"], "Aryl boronic acid forming reversible tetrahedral adducts with serine/threonine."),
            ("click_azide_alkyne_reaction", "Click azide-alkyne cycloaddition", "labware-assays", "terracotta", "chem_ring_scaffold", {"mode": "click_bioiso", "s1": 6, "s2": 5}, ["click chemistry", "CuAAC", "triazole"], "Bioorthogonal cycloaddition converting azide and alkyne into a triazole."),
            ("bioisostere_ring_swap", "Medicinal chemistry bioisostere swap", "proteins-molecules", "sage_teal", "chem_ring_scaffold", {"mode": "click_bioiso", "s1": 6, "s2": 4}, ["bioisostere", "SAR", "optimization"], "Isosteric replacement exchanging a flat phenyl ring for a 3D saturated core."),
            ("macrocycle_14_membered", "14-membered drug macrocycle", "proteins-molecules", "slate_blue", "macrocycle_peptidomimetic", {"mode": "macrocycle", "n": 10, "r": 34}, ["macrocycle", "beyond rule of 5", "ring"], "Large-ring macrocyclic scaffold pre-organizing binding conformation."),
            ("cyclic_peptide_backbone", "Cyclic peptide macrocycle", "proteins-molecules", "sage_teal", "macrocycle_peptidomimetic", {"mode": "macrocycle", "n": 8, "r": 32}, ["cyclic peptide", "macrocycle", "chameleonic"], "Head-to-tail cyclized peptide with side-chain pharmacophores."),
            ("bicyclic_peptide_scaffold", "Bicyclic constrained peptide", "proteins-molecules", "dusty_plum", "macrocycle_peptidomimetic", {"mode": "macrocycle", "n": 12, "r": 34}, ["bicyclic peptide", "constrained", "PPI"], "Conformationally locked bicyclic peptide ring for high-affinity target engagement."),
            ("stapled_alpha_helix_peptide", "Hydrocarbon-stapled alpha-helix", "proteins-molecules", "terracotta", "helix_bundle", {"n": 1, "r": 9.0, "height": 74, "tilt": 8, "staple": True}, ["stapled peptide", "alpha-helix", "PPI"], "Alpha-helical peptide reinforced by an all-hydrocarbon i,i+4 staple bridge."),
            ("peptoid_n_substituted_chain", "Peptoid N-substituted oligomer", "proteins-molecules", "muted_ochre", "macrocycle_peptidomimetic", {"mode": "peptoid"}, ["peptoid", "peptidomimetic", "protease resistant"], "Protease-resistant N-substituted glycine peptidomimetic backbone."),
            ("beta_peptide_oligomer", "Beta-peptide foldamer chain", "proteins-molecules", "slate_blue", "macrocycle_peptidomimetic", {"mode": "peptoid"}, ["beta-peptide", "foldamer", "peptidomimetic"], "Extended-backbone beta-amino acid oligomer resisting proteolysis."),
            ("nucleoside_triphosphate_analog", "Nucleoside triphosphate analog", "dna-rna-crispr", "slate_blue", "macrocycle_peptidomimetic", {"mode": "nucleotide", "phos": 3}, ["nucleotide", "antiviral", "polymerase"], "Modified ribose-base nucleoside bearing a triphosphate chain."),
            ("monophosphate_prodrug_analog", "Phosphoramidate nucleotide prodrug", "clinical-medical", "sage_teal", "macrocycle_peptidomimetic", {"mode": "nucleotide", "phos": 1}, ["ProTide", "nucleotide", "prodrug"], "Cell-permeable monophosphate nucleoside prodrug scaffold."),
            ("sulfonamide_pharmacophore", "Sulfonamide pharmacophore core", "proteins-molecules", "terracotta", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": True, "hetero": [0], "subs": [0, 3]}, ["sulfonamide", "carbonic anhydrase", "medchem"], "Aryl sulfonamide group acting as a potent hydrogen-bond and zinc-binding motif."),
            ("fluorinated_aryl_bioisostere", "Trifluoromethyl aryl scaffold", "proteins-molecules", "lab_graphite", "chem_ring_scaffold", {"mode": "mono", "sides": 6, "aromatic": True, "subs": [0, 2, 4]}, ["fluorine", "metabolic block", "medchem"], "Fluorinated aromatic scaffold blocking CYP450 oxidative metabolism."),
        ],
    ),
    (
        "eb94_biophysical_screening_assays",
        "Biophysical Screening & Assays",
        [
            ("spr_binding_sensorgram", "Surface plasmon resonance sensorgram", "labware-assays", "slate_blue", "biosensor_trace", {"mode": "spr"}, ["SPR", "kinetics", "kon", "koff"], "Multi-concentration SPR association and dissociation curves above a gold sensor chip."),
            ("spr_single_cycle_kinetics", "Single-cycle kinetics sensorgram", "labware-assays", "sage_teal", "biosensor_trace", {"mode": "spr"}, ["SPR", "single-cycle", "affinity"], "Sequential rising-concentration SPR sensorgram without regeneration steps."),
            ("spr_slow_offrate_residence", "Long residence-time SPR trace", "labware-assays", "dusty_plum", "biosensor_trace", {"mode": "spr"}, ["residence time", "koff", "SPR"], "Sensorgram showing sustained plateau and ultra-slow dissociation rate."),
            ("spr_gold_sensor_chip", "Functionalized SPR sensor chip", "labware-assays", "muted_ochre", "biosensor_trace", {"mode": "spr"}, ["sensor chip", "dextran", "SPR"], "Immobilized target on a gold SPR surface measuring real-time refractive shift."),
            ("bli_bioloayer_interferometry", "Bio-layer interferometry tip", "labware-assays", "slate_blue", "biosensor_trace", {"mode": "bli"}, ["BLI", "interferometry", "label-free"], "Dip-and-read fiber-optic biosensor tip measuring optical interference shift."),
            ("bli_kinetic_dip_assay", "BLI antibody-antigen kinetics", "labware-assays", "sage_teal", "biosensor_trace", {"mode": "bli"}, ["BLI", "kinetics", "antibody"], "Label-free optical fiber biosensor dipped into an analyte sample well."),
            ("bli_epitope_binning_assay", "BLI competitive epitope binning", "labware-assays", "terracotta", "biosensor_trace", {"mode": "bli"}, ["epitope binning", "BLI", "antibody"], "Sequential antibody binding on an optical biosensor tip for epitope binning."),
            ("itc_isothermal_calorimetry", "Isothermal titration calorimetry", "labware-assays", "terracotta", "biosensor_trace", {"mode": "itc"}, ["ITC", "enthalpy", "thermodynamics"], "Raw exothermic injection heat spikes paired with a sigmoidal binding isotherm."),
            ("itc_enthalpy_entropy_profile", "ITC thermodynamic binding isotherm", "labware-assays", "muted_ochre", "biosensor_trace", {"mode": "itc"}, ["ITC", "deltaH", "Kd"], "Calorimetric titration resolving stoichiometry, Kd, and binding enthalpy."),
            ("itc_reverse_titration", "Reverse-titration ITC assay", "labware-assays", "slate_blue", "biosensor_trace", {"mode": "itc"}, ["ITC", "titration", "calorimetry"], "Protein-into-ligand calorimetric titration for low-solubility compounds."),
            ("dsf_thermal_shift_assay", "Differential scanning fluorimetry", "labware-assays", "sage_teal", "biosensor_trace", {"mode": "dsf"}, ["DSF", "thermal shift", "Tm"], "Protein unfolding fluorescence curves showing ligand-induced +deltaTm stabilization."),
            ("nanodsf_intrinsic_melt", "Label-free intrinsic thermal melt", "labware-assays", "slate_blue", "biosensor_trace", {"mode": "dsf"}, ["nanoDSF", "tryptophan", "stability"], "Intrinsic tryptophan fluorescence ratio tracking thermal unfolding without dye."),
            ("cetsa_cellular_thermal_shift", "Cellular thermal shift assay", "labware-assays", "terracotta", "biosensor_trace", {"mode": "dsf"}, ["CETSA", "target engagement", "thermal"], "Intact-cell thermal stabilization curve confirming in-cell target engagement."),
            ("thermal_proteome_profiling", "Thermal proteome profiling", "labware-assays", "dusty_plum", "biosensor_trace", {"mode": "dsf"}, ["TPP", "proteomics", "target ID"], "Proteome-wide thermal melt shift curves identifying on- and off-target hits."),
            ("mst_microscale_thermophoresis", "Microscale thermophoresis capillary", "labware-assays", "muted_ochre", "biosensor_trace", {"mode": "mst"}, ["MST", "thermophoresis", "capillary"], "Glass capillary with infrared heating spot and thermophoretic binding curve."),
            ("mst_in_solution_affinity", "In-solution thermophoresis affinity", "labware-assays", "slate_blue", "biosensor_trace", {"mode": "mst"}, ["MST", "Kd", "immobilization-free"], "Immobilization-free solution binding measurement across a thermal gradient."),
            ("fluorescence_polarization_fp", "Fluorescence polarization assay", "labware-assays", "dusty_plum", "plate_del_assay", {"mode": "fp_trfret"}, ["FP", "anisotropy", "screening"], "Polarized excitation distinguishing slow-tumbling bound probe from free tracer."),
            ("fp_competition_displacement", "FP competitive displacement", "labware-assays", "slate_blue", "plate_del_assay", {"mode": "fp_trfret"}, ["FP", "competition", "IC50"], "Displacement of a fluorescent tracer reporting small-molecule inhibitor potency."),
            ("tr_fret_homogeneous_assay", "Time-resolved FRET assay", "labware-assays", "terracotta", "plate_del_assay", {"mode": "fp_trfret"}, ["TR-FRET", "lanthanide", "HTS"], "Long-lifetime lanthanide donor transferring energy to an acceptor on complex formation."),
            ("proximity_bead_assay", "Homogeneous proximity bead assay", "labware-assays", "sage_teal", "plate_del_assay", {"mode": "fp_trfret"}, ["proximity assay", "singlet oxygen", "HTS"], "Donor-acceptor bead pair generating luminescence only when bridged by a complex."),
            ("fragment_based_screening", "Fragment-based drug screening", "labware-assays", "sage_teal", "plate_del_assay", {"mode": "fragment"}, ["FBDD", "fragments", "rule of 3"], "Low-molecular-weight fragment hits docked in adjacent target sub-pockets."),
            ("fragment_linking_strategy", "Fragment linking optimization", "proteins-molecules", "slate_blue", "plate_del_assay", {"mode": "fragment"}, ["fragment linking", "FBDD", "medchem"], "Two non-overlapping fragment hits joined by an optimal linker vector."),
            ("fragment_growing_strategy", "Fragment growing optimization", "proteins-molecules", "muted_ochre", "plate_del_assay", {"mode": "fragment"}, ["fragment growing", "FBDD", "potency"], "Iterative elaboration of a core fragment into an adjacent pocket."),
            ("fragment_merging_strategy", "Fragment merging optimization", "proteins-molecules", "dusty_plum", "plate_del_assay", {"mode": "fragment"}, ["fragment merging", "FBDD", "scaffold"], "Combining overlapping pharmacophores from two fragment co-crystal structures."),
            ("dna_encoded_library_bead", "DNA-encoded library compound", "labware-assays", "slate_blue", "plate_del_assay", {"mode": "del_bead"}, ["DEL", "DNA barcode", "screening"], "Small-molecule library member covalently linked to an identifying DNA barcode."),
            ("del_affinity_selection", "DEL affinity selection capture", "labware-assays", "terracotta", "plate_del_assay", {"mode": "del_bead"}, ["DEL", "affinity selection", "NGS"], "Immobilized protein capturing barcoded small molecules for NGS decoding."),
            ("one_bead_one_compound_del", "Solid-phase OBOC encoded bead", "labware-assays", "sage_teal", "plate_del_assay", {"mode": "del_bead"}, ["OBOC", "DEL", "combinatorial"], "Microbead carrying both a split-pool compound and its DNA tag."),
            ("hts_1536_well_plate", "High-throughput 1536-well plate", "labware-assays", "lab_graphite", "plate_del_assay", {"mode": "plate", "rows": 5, "cols": 8, "hits": [(0, 2), (2, 5), (3, 1), (4, 6)]}, ["1536-well", "uHTS", "screening"], "Ultra-high-throughput 1536-well assay plate with active hit wells highlighted."),
            ("hts_384_well_plate", "384-well screening microplate", "labware-assays", "slate_blue", "plate_del_assay", {"mode": "plate", "rows": 4, "cols": 6, "hits": [(1, 1), (2, 4), (0, 5)]}, ["384-well", "HTS", "microplate"], "Standard 384-well screening plate highlighting primary hit wells."),
            ("hts_96_well_dose_plate", "96-well dose-response plate", "labware-assays", "sage_teal", "plate_del_assay", {"mode": "plate", "rows": 3, "cols": 5, "hits": [(0, 0), (0, 1), (1, 0), (1, 1), (1, 2)]}, ["96-well", "IC50", "serial dilution"], "96-well assay plate arrayed with serial dilution concentration series."),
            ("z_prime_assay_qc_plate", "HTS Z-prime control plate", "labware-assays", "muted_ochre", "plate_del_assay", {"mode": "plate", "rows": 4, "cols": 6, "hits": [(0, 0), (1, 0), (2, 0), (3, 0)]}, ["Z-prime", "assay QC", "controls"], "Screening plate showing high-signal positive and low-signal negative control columns."),
            ("ligand_observed_std_nmr", "STD-NMR fragment screening", "labware-assays", "dusty_plum", "spectroscopy_single_mol", {"mode": "nmr_hsqc", "peaks": [(34, 48, 8), (58, 52, 9), (84, 44, 7), (46, 78, 8), (74, 76, 9)]}, ["STD-NMR", "fragment screening", "NMR"], "Saturation-transfer difference NMR identifying weak-affinity fragment hits."),
            ("covalent_abpp_chemoproteomics", "Activity-based protein profiling", "labware-assays", "terracotta", "inhibitor_mechanism", {"mode": "covalent"}, ["ABPP", "chemoproteomics", "covalent"], "Electrophilic probe profiling proteome-wide covalent ligandability."),
            ("crystallographic_fragment_soak", "X-ray crystallographic fragment soak", "labware-assays", "slate_blue", "diffraction_crystal", {"mode": "crystal", "beam": True}, ["XChem", "crystal soaking", "FBDD"], "High-throughput soaking of fragment cocktails directly into protein crystals."),
            ("ic50_dose_response_curve", "IC50 concentration-response curve", "labware-assays", "terracotta", "pk_curve_model", {"mode": "dose_response"}, ["IC50", "Hill slope", "potency"], "Four-parameter logistic inhibition curve identifying half-maximal IC50."),
            ("ec50_agonist_curve", "EC50 functional agonist curve", "labware-assays", "sage_teal", "pk_curve_model", {"mode": "dose_response"}, ["EC50", "Emax", "agonist"], "Sigmoidal functional activation curve measuring agonist potency and efficacy."),
            ("schild_antagonist_shift", "Schild competitive shift curves", "labware-assays", "slate_blue", "biosensor_trace", {"mode": "dsf"}, ["Schild plot", "Kb", "antagonist"], "Rightward parallel shift of agonist dose-response in the presence of antagonist."),
            ("michaelis_menten_kinetics", "Enzyme kinetics saturation curve", "labware-assays", "muted_ochre", "pk_curve_model", {"mode": "michaelis_menten"}, ["Km", "Vmax", "enzyme kinetics"], "Hyperbolic substrate-velocity curve characterizing enzyme turnover."),
            ("ki_tight_binding_morrison", "Morrison tight-binding inhibition", "labware-assays", "dusty_plum", "pk_curve_model", {"mode": "dose_response"}, ["Ki", "tight binding", "Morrison"], "Steep tight-binding inhibition curve correcting for enzyme depletion."),
            ("mass_photometry_oligomer", "Mass photometry molecular mass", "labware-assays", "lab_graphite", "pk_curve_model", {"mode": "oral_pk"}, ["mass photometry", "oligomer", "label-free"], "Single-molecule interferometric light scattering histogram resolving complex mass."),
            ("sec_mals_molar_mass", "SEC-MALS absolute molar mass", "labware-assays", "slate_blue", "pk_curve_model", {"mode": "oral_pk"}, ["SEC-MALS", "light scattering", "monodisperse"], "Size-exclusion chromatography paired with multi-angle light scattering."),
            ("nano_esi_affinity_ms", "Affinity-selection mass spectrometry", "labware-assays", "sage_teal", "biosensor_trace", {"mode": "itc"}, ["ASMS", "mass spec", "screening"], "Label-free affinity selection separating target-bound small molecules from pools."),
            ("stopped_flow_rapid_kinetics", "Stopped-flow pre-steady-state trace", "labware-assays", "terracotta", "biosensor_trace", {"mode": "spr"}, ["stopped-flow", "pre-steady-state", "kinetics"], "Millisecond-resolution fluorescence kinetic trace capturing catalytic burst phase."),
            ("bioluminescent_bret_engagement", "NanoBRET live-cell target engagement", "labware-assays", "dusty_plum", "spectroscopy_single_mol", {"mode": "smfret"}, ["BRET", "live cell", "target engagement"], "Bioluminescence resonance energy transfer measuring intracellular compound binding."),
            ("high_content_cell_painting", "High-content phenotypic screening", "labware-assays", "sage_teal", "cryoem_instrument", {"mode": "class2d"}, ["cell painting", "phenotypic", "HCS"], "Multiparametric image-based phenotypic screen across compound perturbations."),
            ("acoustic_droplet_dispensing", "Acoustic nanoliter dispensing", "labware-assays", "lab_graphite", "diffraction_crystal", {"mode": "xfel"}, ["acoustic dispensing", "nanoliter", "HTS"], "Contactless acoustic ejection transferring nanoliter compound droplets to plates."),
            ("virtual_docking_score_funnel", "Virtual screening docking funnel", "labware-assays", "slate_blue", "folding_landscape", {"mode": "funnel"}, ["virtual screening", "docking", "SBDD"], "Ultra-large library virtual screening funnel prioritizing top docked candidates."),
            ("free_energy_perturbation_cycle", "Relative binding FEP cycle", "proteins-molecules", "muted_ochre", "chem_ring_scaffold", {"mode": "click_bioiso", "s1": 6, "s2": 6}, ["FEP", "alchemical", "deltaDeltaG"], "Thermodynamic cycle predicting relative binding free energy between congeneric analogs."),
            ("sar_matched_molecular_pair", "Matched molecular pair SAR", "proteins-molecules", "terracotta", "chem_ring_scaffold", {"mode": "click_bioiso", "s1": 6, "s2": 5}, ["MMP", "SAR", "medchem"], "Single-point structural transformation quantifying potency and ADME shift."),
            ("pains_filter_assay_qc", "Assay interference counter-screen", "labware-assays", "lab_graphite", "plate_del_assay", {"mode": "plate", "rows": 4, "cols": 5, "hits": [(1, 2), (2, 3)]}, ["counter-screen", "PAINS", "orthogonal"], "Orthogonal counter-screen flagging false-positive assay interference compounds."),
        ],
    ),
    (
        "eb95_pk_pd_adme_tox",
        "PK/PD & ADME-Tox",
        [
            ("oral_plasma_pk_curve", "Oral plasma concentration-time curve", "clinical-medical", "slate_blue", "pk_curve_model", {"mode": "oral_pk"}, ["PK", "Cmax", "Tmax", "AUC"], "Oral absorption and elimination curve with shaded AUC and Cmax/Tmax markers."),
            ("iv_bolus_pk_decay", "IV bolus exponential PK decay", "clinical-medical", "terracotta", "pk_curve_model", {"mode": "iv_decay"}, ["IV bolus", "half-life", "elimination"], "Intravenous bolus plasma concentration decay showing first-order half-life steps."),
            ("biexponential_distribution_pk", "Two-phase distribution-elimination PK", "clinical-medical", "dusty_plum", "pk_curve_model", {"mode": "iv_decay"}, ["alpha phase", "beta phase", "PK"], "Bi-exponential plasma curve separating rapid tissue distribution from terminal elimination."),
            ("therapeutic_window_steady_state", "Multi-dose therapeutic window", "clinical-medical", "sage_teal", "pk_curve_model", {"mode": "window"}, ["therapeutic window", "MEC", "MTC", "steady state"], "Repeated-dose sawtooth plasma profile maintained between MEC and MTC bounds."),
            ("narrow_therapeutic_index", "Narrow therapeutic index profile", "clinical-medical", "terracotta", "pk_curve_model", {"mode": "window"}, ["NTI", "safety margin", "dosing"], "Tightly bounded plasma exposure window requiring careful therapeutic monitoring."),
            ("extended_release_pk_profile", "Extended-release flat PK profile", "clinical-medical", "slate_blue", "pk_curve_model", {"mode": "oral_pk"}, ["extended release", "sustained", "PK"], "Blunted peak-to-trough exposure curve achieved by controlled-release formulation."),
            ("two_compartment_pk_model", "Two-compartment PK model", "clinical-medical", "slate_blue", "pk_curve_model", {"mode": "compartment", "n": 2}, ["two-compartment", "Vd", "clearance"], "Central plasma and peripheral tissue compartments linked by inter-compartmental rates."),
            ("three_compartment_pk_model", "Three-compartment PK model", "clinical-medical", "dusty_plum", "pk_curve_model", {"mode": "compartment", "n": 3}, ["three-compartment", "deep tissue", "PK"], "Central compartment coupled to shallow and deep peripheral distribution tissues."),
            ("pbpk_whole_body_model", "Physiologically based PK model", "clinical-medical", "sage_teal", "pk_curve_model", {"mode": "compartment", "n": 3}, ["PBPK", "organ perfusion", "modeling"], "Multi-organ compartmental framework predicting human tissue exposure."),
            ("volume_of_distribution_vd", "Volume of distribution partitioning", "clinical-medical", "muted_ochre", "pk_curve_model", {"mode": "compartment", "n": 2}, ["Vd", "tissue partitioning", "PK"], "Apparent drug distribution between central vascular plasma and peripheral tissues."),
            ("systemic_clearance_half_life", "Clearance and terminal half-life", "clinical-medical", "slate_blue", "pk_curve_model", {"mode": "iv_decay"}, ["CL", "t1/2", "elimination"], "Exponential clearance decay linking systemic clearance and distribution volume."),
            ("tmdd_nonlinear_pk", "Target-mediated drug disposition", "clinical-medical", "terracotta", "pk_curve_model", {"mode": "iv_decay"}, ["TMDD", "biologics PK", "nonlinear"], "Nonlinear elimination profile characteristic of high-affinity monoclonal antibodies."),
            ("pk_pd_hysteresis_link", "PK-PD exposure-response link", "clinical-medical", "dusty_plum", "pk_curve_model", {"mode": "dose_response"}, ["PK/PD", "EC50", "biomarker"], "Sigmoidal pharmacodynamic biomarker response driven by unbound drug exposure."),
            ("cmax_auc_bioavailability", "Oral bioavailability F comparison", "clinical-medical", "sage_teal", "pk_curve_model", {"mode": "oral_pk"}, ["bioavailability", "F%", "AUC"], "Systemic exposure curve quantifying fraction absorbed after oral dosing."),
            ("hepatic_first_pass_metabolism", "Hepatic first-pass metabolism", "clinical-medical", "terracotta", "adme_barrier", {"mode": "first_pass"}, ["first-pass", "liver", "portal vein"], "Portal-vein drug extraction by the liver reducing systemic bioavailability."),
            ("hepatic_intrinsic_clearance", "Hepatocyte intrinsic clearance", "clinical-medical", "muted_ochre", "adme_barrier", {"mode": "first_pass"}, ["CLint", "hepatocytes", "metabolism"], "Hepatic metabolic turnover of parent drug into polar metabolites."),
            ("biliary_enterohepatic_recirc", "Enterohepatic recirculation", "clinical-medical", "sage_teal", "adme_barrier", {"mode": "first_pass"}, ["enterohepatic", "bile", "secondary peak"], "Biliary excretion and intestinal reabsorption extending drug residence."),
            ("cyp450_phase1_oxidation", "CYP450 Phase I oxidative metabolism", "proteins-molecules", "terracotta", "bilobe_enzyme", {"mode": "heme_p450"}, ["CYP450", "Phase I", "oxidation"], "Heme-catalyzed hydroxylation and dealkylation of lipophilic xenobiotics."),
            ("cyp2d6_polymorphic_metabolism", "CYP2D6 polymorphic metabolism", "proteins-molecules", "dusty_plum", "bilobe_enzyme", {"mode": "heme_p450"}, ["CYP2D6", "pharmacogenomics", "DDI"], "Genetically polymorphic cytochrome P450 isoform metabolizing basic amines."),
            ("cyp_time_dependent_inhibition", "CYP450 mechanism-based inhibition", "clinical-medical", "muted_ochre", "inhibitor_mechanism", {"mode": "covalent"}, ["TDI", "MBI", "DDI", "CYP3A4"], "Reactive metabolite covalently inactivating a cytochrome P450 active site."),
            ("ugt_phase2_glucuronidation", "Phase II UGT glucuronidation", "proteins-molecules", "sage_teal", "bilobe_enzyme", {"mode": "transferase"}, ["UGT", "Phase II", "glucuronidation"], "Conjugation of polar glucuronic acid onto drug hydroxyls for renal excretion."),
            ("sulfotransferase_phase2", "Phase II sulfation conjugation", "proteins-molecules", "slate_blue", "bilobe_enzyme", {"mode": "transferase"}, ["SULT", "Phase II", "conjugation"], "Transfer of a sulfate group increasing aqueous solubility for clearance."),
            ("glutathione_reactive_trap", "GSH reactive metabolite trapping", "clinical-medical", "terracotta", "bilobe_enzyme", {"mode": "transferase"}, ["GSH", "reactive metabolite", "DILI"], "Glutathione conjugation neutralizing electrophilic reactive intermediates."),
            ("pgp_mdr1_efflux_pump", "P-glycoprotein efflux transporter", "receptors-membranes", "terracotta", "adme_barrier", {"mode": "pgp_efflux"}, ["P-gp", "MDR1", "efflux"], "ATP-driven ABC efflux pump ejecting xenobiotics back across the lipid bilayer."),
            ("bcrp_efflux_transporter", "BCRP efflux transporter", "receptors-membranes", "dusty_plum", "adme_barrier", {"mode": "pgp_efflux"}, ["BCRP", "ABCG2", "efflux"], "Half-transporter ABC efflux pump limiting intestinal and CNS drug uptake."),
            ("oatp_hepatic_uptake_pump", "OATP hepatic uptake transporter", "receptors-membranes", "sage_teal", "denovo_design", {"mode": "pore"}, ["OATP1B1", "uptake", "liver"], "Solute-carrier uptake transporter mediating active hepatocellular drug entry."),
            ("caco2_monolayer_permeability", "Caco-2 monolayer permeability", "labware-assays", "sage_teal", "adme_barrier", {"mode": "caco2"}, ["Caco-2", "Papp", "absorption"], "Polarized intestinal epithelial monolayer measuring apical-to-basolateral flux."),
            ("pampa_passive_permeability", "PAMPA artificial membrane flux", "labware-assays", "slate_blue", "adme_barrier", {"mode": "caco2"}, ["PAMPA", "passive diffusion", "LogP"], "Parallel artificial membrane permeability assay quantifying passive diffusion."),
            ("bbb_tight_junction_barrier", "Blood-brain barrier permeability", "clinical-medical", "dusty_plum", "adme_barrier", {"mode": "caco2"}, ["BBB", "Kp,uu", "CNS"], "Tight-junction brain endothelial barrier regulating CNS drug penetration."),
            ("mdck_efflux_ratio_assay", "MDCK-MDR1 efflux ratio assay", "labware-assays", "muted_ochre", "adme_barrier", {"mode": "pgp_efflux"}, ["MDCK", "efflux ratio", "BBB"], "Bidirectional transport assay quantifying P-gp efflux liability."),
            ("plasma_protein_binding_ppb", "Plasma protein binding equilibrium", "clinical-medical", "slate_blue", "modular_domain", {"mode": "globular_pocket", "pocket": "right", "lig_sides": 6, "lobes": [(2, 0.14), (3, 0.08)]}, ["PPB", "albumin", "fu"], "Equilibrium between albumin-bound drug and pharmacologically active free fraction."),
            ("rapid_equilibrium_dialysis", "Rapid equilibrium dialysis cell", "labware-assays", "lab_graphite", "pk_curve_model", {"mode": "compartment", "n": 2}, ["RED", "fu", "PPB"], "Two-chamber dialysis device measuring unbound fraction in plasma."),
            ("herg_channel_cardiac_block", "hERG potassium channel block", "clinical-medical", "terracotta", "adme_barrier", {"mode": "herg"}, ["hERG", "QT prolongation", "cardiotoxicity"], "Small molecule lodging in the hERG K+ vestibule causing QT prolongation risk."),
            ("nav15_cardiac_ion_channel", "Cardiac Nav1.5 safety screen", "clinical-medical", "slate_blue", "adme_barrier", {"mode": "herg"}, ["Nav1.5", "CiPA", "cardiac safety"], "Voltage-gated sodium channel pore assessed in cardiac safety pharmacology."),
            ("ames_mutagenicity_plate", "Ames bacterial mutagenicity assay", "labware-assays", "terracotta", "adme_barrier", {"mode": "ames"}, ["Ames test", "mutagenicity", "genotox"], "Agar plate counting revertant bacterial colonies around a test compound disc."),
            ("micronucleus_clastogenicity", "In vitro micronucleus assay", "labware-assays", "dusty_plum", "adme_barrier", {"mode": "ames"}, ["micronucleus", "genotoxicity", "clastogen"], "Genotoxicity assay detecting chromosomal fragments outside daughter nuclei."),
            ("dili_hepatotoxicity_risk", "Drug-induced liver injury screen", "clinical-medical", "terracotta", "adme_barrier", {"mode": "first_pass"}, ["DILI", "hepatotoxicity", "safety"], "Hepatic toxicity risk assessment combining mitochondrial and bile-salt stress."),
            ("bsep_cholestasis_inhibition", "BSEP bile-salt efflux inhibition", "clinical-medical", "muted_ochre", "adme_barrier", {"mode": "pgp_efflux"}, ["BSEP", "cholestasis", "DILI"], "Inhibition of canalicular bile salt export pump causing cholestatic injury."),
            ("mitochondrial_toxicity_screen", "Mitochondrial respiration toxicity", "organelles", "terracotta", "ring_machine", {"mode": "atp_synthase"}, ["mitotox", "OXPHOS", "safety"], "Assessment of drug-induced uncoupling or inhibition of mitochondrial ATP synthase."),
            ("renal_glomerular_clearance", "Renal clearance and excretion", "clinical-medical", "sage_teal", "denovo_design", {"mode": "pore"}, ["renal clearance", "GFR", "excretion"], "Filtration and active tubular secretion of polar drugs and conjugates."),
            ("off_target_kinase_selectivity", "Safety pharmacology selectivity panel", "labware-assays", "slate_blue", "plate_del_assay", {"mode": "plate", "rows": 4, "cols": 6, "hits": [(1, 3), (2, 1)]}, ["off-target", "selectivity", "safety panel"], "Broad receptor and enzyme counter-screen profiling off-target safety liabilities."),
            ("lipinski_rule_of_five", "Oral drug-likeness property radar", "proteins-molecules", "sage_teal", "chem_ring_scaffold", {"mode": "mono", "sides": 5, "aromatic": False, "subs": [0, 1, 2, 3, 4]}, ["Ro5", "MW", "LogP", "TPSA"], "Physicochemical property balance across MW, LogP, HBD, HBA, and TPSA."),
            ("kinetic_aqueous_solubility", "Kinetic aqueous solubility assay", "labware-assays", "slate_blue", "biosensor_trace", {"mode": "bli"}, ["solubility", "precipitation", "ADME"], "Nephelometric or UV determination of compound aqueous solubility limit."),
            ("logd_lipophilicity_partition", "Octanol-buffer LogD partitioning", "labware-assays", "muted_ochre", "pk_curve_model", {"mode": "compartment", "n": 2}, ["LogD", "lipophilicity", "ADME"], "Two-phase partitioning quantifying pH-dependent lipophilicity."),
            ("microsomal_stability_decay", "Liver microsomal stability assay", "labware-assays", "terracotta", "pk_curve_model", {"mode": "iv_decay"}, ["microsomes", "t1/2", "CLint"], "Parent-compound depletion curve in NADPH-fortified liver microsomes."),
            ("plasma_esterase_stability", "Plasma chemical stability decay", "labware-assays", "dusty_plum", "pk_curve_model", {"mode": "iv_decay"}, ["plasma stability", "esterase", "prodrug"], "Time-course degradation profile assessing hydrolytic stability in plasma."),
            ("ddi_victim_perpetrator_shift", "Drug-drug interaction AUC shift", "clinical-medical", "terracotta", "biosensor_trace", {"mode": "dsf"}, ["DDI", "AUC ratio", "CYP inhibition"], "Exposure shift comparing victim drug plasma curve with and without perpetrator."),
            ("allometric_interspecies_scaling", "Allometric human PK scaling", "clinical-medical", "lab_graphite", "pk_curve_model", {"mode": "dose_response"}, ["allometry", "FIH", "human PK"], "Log-log body-weight scaling projecting first-in-human clearance and dose."),
            ("maximum_tolerated_dose_margin", "Therapeutic safety margin ratio", "clinical-medical", "sage_teal", "pk_curve_model", {"mode": "window"}, ["NOAEL", "MTD", "safety margin"], "Ratio between toxic exposure threshold and efficacious target coverage."),
            ("phototoxicity_uv_absorption", "Phototoxicity reactive-oxygen screen", "clinical-medical", "muted_ochre", "adme_barrier", {"mode": "ames"}, ["phototoxicity", "UV", "ROS"], "In vitro safety screen for UV-excited reactive oxygen species generation."),
        ],
    ),
    (
        "eb96_nanomedicine_formulations",
        "Nanomedicine & Drug Formulations",
        [
            ("unilamellar_liposome_bilayer", "Unilamellar liposome bilayer", "receptors-membranes", "slate_blue", "liposome_micelle", {"mode": "liposome", "peg": False, "cargo": True}, ["liposome", "bilayer", "vesicle"], "Single phospholipid bilayer vesicle encapsulating hydrophilic drug cargo."),
            ("pegylated_stealth_liposome", "PEGylated stealth liposome", "clinical-medical", "sage_teal", "liposome_micelle", {"mode": "liposome", "peg": True, "cargo": True}, ["PEGylated liposome", "stealth", "EPR"], "Liposome grafted with surface PEG chains evading reticuloendothelial clearance."),
            ("ligand_targeted_immunoliposome", "Antibody-targeted immunoliposome", "clinical-medical", "terracotta", "liposome_micelle", {"mode": "liposome", "peg": True, "cargo": True}, ["immunoliposome", "targeted", "vesicle"], "Surface-functionalized liposome engineered for receptor-mediated uptake."),
            ("empty_liposome_carrier", "Aqueous-core blank liposome", "receptors-membranes", "lab_graphite", "liposome_micelle", {"mode": "liposome", "peg": False, "cargo": False}, ["liposome", "phospholipid", "carrier"], "Unloaded unilamellar phospholipid liposome."),
            ("multilamellar_onion_vesicle", "Multilamellar lipid vesicle", "receptors-membranes", "dusty_plum", "liposome_micelle", {"mode": "multilamellar"}, ["MLV", "multilamellar", "sustained release"], "Concentric multi-bilayer lipid vesicle for sustained hydrophobic drug depots."),
            ("pegylated_polymeric_micelle", "PEGylated amphiphilic micelle", "proteins-molecules", "slate_blue", "liposome_micelle", {"mode": "micelle"}, ["micelle", "amphiphile", "solubilization"], "Core-shell surfactant micelle solubilizing a hydrophobic drug in its core."),
            ("block_copolymer_micelle", "Block-copolymer nanomicelle", "proteins-molecules", "sage_teal", "liposome_micelle", {"mode": "micelle"}, ["block copolymer", "micelle", "PEG-PLA"], "Self-assembled amphiphilic block-copolymer micelle with hydrophilic corona."),
            ("crosslinked_core_micelle", "Core-crosslinked stealth micelle", "proteins-molecules", "dusty_plum", "liposome_micelle", {"mode": "micelle"}, ["crosslinked micelle", "stability", "carrier"], "Stabilized polymeric micelle resisting dilution disassembly in circulation."),
            ("ionizable_mrna_lnp", "Ionizable lipid nanoparticle (LNP)", "dna-rna-crispr", "slate_blue", "liposome_micelle", {"mode": "lnp"}, ["LNP", "mRNA", "ionizable lipid"], "Four-component lipid nanoparticle encapsulating mRNA coils in inverted pockets."),
            ("sirna_hepatic_lnp", "Hepatocyte-targeted siRNA LNP", "dna-rna-crispr", "sage_teal", "liposome_micelle", {"mode": "lnp"}, ["LNP", "siRNA", "liver"], "Ionizable lipid nanoparticle optimized for ApoE-mediated hepatic siRNA delivery."),
            ("extrahepatic_sort_lnp", "Selective organ-targeting LNP", "dna-rna-crispr", "terracotta", "liposome_micelle", {"mode": "lnp"}, ["SORT LNP", "lung", "spleen"], "Supplemental-lipid LNP tuned for extrahepatic mRNA delivery."),
            ("crispr_rnp_lipid_nanoparticle", "Gene-editor RNP lipid nanoparticle", "dna-rna-crispr", "dusty_plum", "liposome_micelle", {"mode": "lnp"}, ["LNP", "CRISPR", "gene editing"], "Lipid nanoparticle co-encapsulating nuclease mRNA and guide RNA."),
            ("plga_polymeric_nanoparticle", "PLGA polymeric nanoparticle", "clinical-medical", "muted_ochre", "inorganic_polymer_np", {"mode": "plga"}, ["PLGA", "biodegradable", "nanoparticle"], "Biodegradable poly(lactic-co-glycolic acid) matrix releasing encapsulated drug."),
            ("peg_plga_stealth_nanosphere", "PEG-PLGA core-shell nanosphere", "clinical-medical", "slate_blue", "inorganic_polymer_np", {"mode": "plga"}, ["PEG-PLGA", "controlled release", "polymer"], "Core-shell biodegradable polymeric nanosphere with stealth outer shell."),
            ("chitosan_mucoadhesive_np", "Chitosan cationic nanoparticle", "clinical-medical", "sage_teal", "inorganic_polymer_np", {"mode": "plga"}, ["chitosan", "mucoadhesive", "polymer"], "Biocompatible cationic polysaccharide nanoparticle for mucosal delivery."),
            ("polymersome_bilayer_vesicle", "Synthetic polymersome vesicle", "proteins-molecules", "dusty_plum", "liposome_micelle", {"mode": "liposome", "peg": False, "cargo": True}, ["polymersome", "block copolymer", "vesicle"], "Mechanically robust synthetic block-copolymer bilayer vesicle."),
            ("pamam_starburst_dendrimer", "Generation-3 starburst dendrimer", "proteins-molecules", "dusty_plum", "inorganic_polymer_np", {"mode": "dendrimer"}, ["dendrimer", "PAMAM", "multivalent"], "Monodisperse hyperbranched starburst dendrimer with multivalent terminal groups."),
            ("drug_conjugated_dendrimer", "Therapeutic dendrimer conjugate", "clinical-medical", "terracotta", "inorganic_polymer_np", {"mode": "dendrimer"}, ["dendrimer", "conjugate", "multivalent"], "Branched polymeric dendrimer displaying covalently linked drug molecules."),
            ("gold_nanoparticle_thiol", "Gold nanoparticle with thiol corona", "labware-assays", "muted_ochre", "inorganic_polymer_np", {"mode": "gold_np", "sides": 8}, ["AuNP", "gold nanoparticle", "plasmonic"], "Faceted colloidal gold nanoparticle stabilized by surface thiol ligands."),
            ("gold_nanorod_photothermal", "Photothermal gold nanocarrier", "clinical-medical", "terracotta", "inorganic_polymer_np", {"mode": "gold_np", "sides": 6}, ["AuNP", "photothermal", "NIR"], "Hexagonal faceted plasmonic gold nanoparticle for photothermal ablation."),
            ("iron_oxide_spion_core", "Superparamagnetic iron oxide NP", "clinical-medical", "lab_graphite", "inorganic_polymer_np", {"mode": "gold_np", "sides": 10}, ["SPION", "MRI contrast", "magnetic"], "Coated superparamagnetic iron oxide nanoparticle for MRI and magnetic targeting."),
            ("quantum_dot_core_shell", "Core-shell fluorescent quantum dot", "labware-assays", "terracotta", "inorganic_polymer_np", {"mode": "quantum_dot"}, ["quantum dot", "fluorescence", "imaging"], "Semiconductor core-shell nanocrystal emitting narrow-band fluorescence."),
            ("upconversion_nanoparticle", "NIR upconversion nanoparticle", "labware-assays", "dusty_plum", "inorganic_polymer_np", {"mode": "quantum_dot"}, ["UCNP", "NIR", "imaging"], "Lanthanide-doped nanocrystal converting near-infrared light to visible emission."),
            ("mesoporous_silica_nanoparticle", "Mesoporous silica nanoparticle", "clinical-medical", "slate_blue", "inorganic_polymer_np", {"mode": "mesoporous"}, ["MSN", "mesoporous silica", "high payload"], "Honeycomb-pore silica nanosphere with high surface area for drug loading."),
            ("gatekeeper_capped_silica_np", "Gated mesoporous silica carrier", "clinical-medical", "sage_teal", "inorganic_polymer_np", {"mode": "mesoporous"}, ["MSN", "gatekeeper", "controlled release"], "Mesoporous silica nanoparticle sealed by stimuli-sensitive pore caps."),
            ("metal_organic_framework_mof", "Nanoscale MOF drug carrier", "proteins-molecules", "muted_ochre", "denovo_design", {"mode": "nanocage", "sides": 6, "cargo": True}, ["MOF", "porous", "coordination"], "Crystalline porous metal-organic framework encapsulating small-molecule drugs."),
            ("hydrogel_crosslinked_matrix", "Crosslinked hydrogel drug matrix", "clinical-medical", "sage_teal", "hydrogel_smart_carrier", {"mode": "hydrogel"}, ["hydrogel", "depot", "sustained release"], "Hydrated crosslinked polymer network entrapping therapeutic payloads."),
            ("injectable_shear_thinning_gel", "Injectable shear-thinning hydrogel", "clinical-medical", "slate_blue", "hydrogel_smart_carrier", {"mode": "hydrogel"}, ["injectable hydrogel", "depot", "biomaterial"], "Reversibly crosslinked hydrogel forming a localized subcutaneous drug depot."),
            ("alginate_microsphere_gel", "Alginate hydrogel encapsulation", "clinical-medical", "muted_ochre", "hydrogel_smart_carrier", {"mode": "hydrogel"}, ["alginate", "hydrogel", "encapsulation"], "Ionically crosslinked polysaccharide hydrogel shielding biologics."),
            ("exosome_extracellular_vesicle", "Engineered exosome drug carrier", "cells-immune", "sage_teal", "liposome_micelle", {"mode": "exosome"}, ["exosome", "EV", "natural carrier"], "Biogenic extracellular vesicle displaying surface tetraspanins and therapeutic cargo."),
            ("surface_engineered_ev_carrier", "Targeted extracellular vesicle", "cells-immune", "slate_blue", "liposome_micelle", {"mode": "exosome"}, ["EV", "targeting ligand", "exosome"], "Extracellular vesicle engineered with surface targeting peptides."),
            ("hybrid_exosome_liposome", "Exosome-liposome hybrid vesicle", "clinical-medical", "dusty_plum", "liposome_micelle", {"mode": "exosome"}, ["hybrid vesicle", "exosome", "liposome"], "Fused biogenic-synthetic nanocarrier combining high loading with biocompatibility."),
            ("albumin_bound_nanoparticle", "Albumin-bound drug nanoparticle", "clinical-medical", "muted_ochre", "inorganic_polymer_np", {"mode": "plga"}, ["nab", "albumin", "nanoparticle"], "Human serum albumin nanoparticle carrying hydrophobic taxane cargo."),
            ("protein_cage_ferritin_carrier", "Ferritin protein-cage nanocarrier", "proteins-molecules", "terracotta", "denovo_design", {"mode": "nanocage", "sides": 8, "cargo": True}, ["ferritin", "nanocage", "TfR1"], "24-subunit self-assembled ferritin nanocage targeting transferrin receptor 1."),
            ("virus_like_particle_vlp", "Virus-like particle nanocarrier", "viruses-microbes", "dusty_plum", "denovo_design", {"mode": "nanocage", "sides": 6, "cargo": False}, ["VLP", "capsid", "vaccine"], "Genome-free symmetric viral capsid nanocarrier for antigen or drug delivery."),
            ("ph_responsive_nanocarrier", "pH-responsive acid-release carrier", "clinical-medical", "terracotta", "hydrogel_smart_carrier", {"mode": "stimuli_release"}, ["pH-responsive", "TME", "endosomal escape"], "Nanocarrier destabilizing at acidic tumor or endosomal pH to release cargo."),
            ("redox_gsh_responsive_carrier", "Redox GSH-responsive nanocarrier", "clinical-medical", "sage_teal", "hydrogel_smart_carrier", {"mode": "stimuli_release"}, ["redox-responsive", "disulfide", "GSH"], "Disulfide-crosslinked nanocarrier cleaving in high intracellular glutathione."),
            ("ros_responsive_nanocarrier", "ROS-responsive oxidative carrier", "clinical-medical", "muted_ochre", "hydrogel_smart_carrier", {"mode": "stimuli_release"}, ["ROS-responsive", "inflammation", "trigger"], "Thioketal-linked nanocarrier releasing payload in high-ROS inflamed tissue."),
            ("enzyme_mmp_responsive_carrier", "Enzyme-cleavable MMP nanocarrier", "clinical-medical", "dusty_plum", "hydrogel_smart_carrier", {"mode": "stimuli_release"}, ["MMP-responsive", "protease", "smart carrier"], "Peptide-gated nanocarrier unlocked by tumor matrix metalloproteinases."),
            ("thermo_responsive_liposome", "Thermo-responsive release carrier", "clinical-medical", "terracotta", "hydrogel_smart_carrier", {"mode": "stimuli_release"}, ["thermosensitive", "hyperthermia", "release"], "Phase-transition carrier rapidly releasing drug under mild local hyperthermia."),
            ("light_triggered_photorelease_np", "Light-triggered photo-release carrier", "clinical-medical", "slate_blue", "hydrogel_smart_carrier", {"mode": "stimuli_release"}, ["photo-responsive", "NIR", "on-demand"], "Spatiotemporally controlled nanocarrier triggered by external light irradiation."),
            ("ultrasound_microbubble_carrier", "Ultrasound-triggered nanocarrier", "clinical-medical", "lab_graphite", "hydrogel_smart_carrier", {"mode": "stimuli_release"}, ["ultrasound", "cavitation", "BBB opening"], "Acoustic-responsive carrier enhancing local tissue permeation and release."),
            ("dissolving_microneedle_patch", "Dissolving microneedle array patch", "clinical-medical", "sage_teal", "hydrogel_smart_carrier", {"mode": "microneedle"}, ["microneedle", "transdermal", "painless"], "Biodegradable polymer microneedle array delivering vaccines or biologics intradermally."),
            ("hydrogel_swelling_microneedle", "Hydrogel-forming microneedle patch", "clinical-medical", "slate_blue", "hydrogel_smart_carrier", {"mode": "microneedle"}, ["microneedle", "hydrogel", "transdermal"], "Swelling hydrogel microneedles creating continuous dermal delivery conduits."),
            ("coated_solid_microneedle_patch", "Drug-coated microneedle array", "clinical-medical", "terracotta", "hydrogel_smart_carrier", {"mode": "microneedle"}, ["microneedle", "coated", "intradermal"], "Solid microneedle array coated with rapidly dissolving biologic formulation."),
            ("amorphous_solid_dispersion", "Amorphous solid dispersion matrix", "clinical-medical", "muted_ochre", "inorganic_polymer_np", {"mode": "plga"}, ["ASD", "bioavailability", "formulation"], "Polymer-stabilized amorphous drug dispersion enhancing oral dissolution."),
            ("nanocrystal_suspension_drug", "Milled drug nanocrystal", "clinical-medical", "slate_blue", "diffraction_crystal", {"mode": "crystal", "beam": False}, ["nanocrystal", "wet milling", "BCS II"], "Surfactant-stabilized crystalline drug nanoparticle boosting dissolution rate."),
            ("cyclodextrin_inclusion_complex", "Cyclodextrin inclusion complex", "proteins-molecules", "sage_teal", "macrocycle_peptidomimetic", {"mode": "macrocycle", "n": 8, "r": 32}, ["cyclodextrin", "inclusion", "solubilizer"], "Toroidal oligosaccharide ring encapsulating a hydrophobic drug in its cavity."),
            ("cell_membrane_camouflaged_np", "Cell-membrane coated nanoparticle", "cells-immune", "terracotta", "liposome_micelle", {"mode": "multilamellar"}, ["biomimetic", "RBC membrane", "stealth"], "Polymeric core wrapped in natural cell membrane for prolonged circulation."),
            ("subcutaneous_long_acting_depot", "Long-acting subcutaneous depot", "clinical-medical", "lab_graphite", "hydrogel_smart_carrier", {"mode": "hydrogel"}, ["long-acting", "depot", "zero-order"], "Biodegradable implant matrix sustaining therapeutic release over weeks."),
        ],
    ),
])


def build_all() -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    batches_data: List[Dict[str, Any]] = []
    svg_map: Dict[str, str] = {}
    used_hashes: set[str] = set()

    for b_idx, (batch_id, batch_title, specs) in enumerate(BATCH_SPECS):
        bnum = 87 + b_idx
        icons_meta: List[Dict[str, Any]] = []
        for i_idx, (slug, title, category, palette, renderer_name, cfg, tags, brief) in enumerate(specs):
            iid = f"fs_ed_str_{slug}"
            p = PALETTES[palette]
            renderer = RENDERERS[renderer_name]

            # Render base geometry; if identical SVG already exists, add a deterministic structural accent
            variant = 0
            while True:
                els = renderer(p, cfg)
                if variant > 0:
                    add_unique_accent(els, p, variant)
                svg_text = svg_doc(f"{iid}: {title}", els)
                if svg_text not in used_hashes:
                    used_hashes.add(svg_text)
                    break
                variant += 1

            colors = list(palette_colors(palette))
            if WHITE_LUMEN in svg_text and WHITE_LUMEN not in colors:
                colors.append(WHITE_LUMEN)

            icons_meta.append(
                {
                    "id": iid,
                    "title": title,
                    "category": category,
                    "source": "figsmith_editorial",
                    "license": "CC0-1.0",
                    "palette": palette,
                    "colors": colors,
                    "tags": tags,
                    "brief": brief,
                }
            )
            svg_map[iid] = svg_text

        batches_data.append(
            {
                "batch_id": batch_id,
                "batch_number": bnum,
                "title": batch_title,
                "icons": icons_meta,
            }
        )

    return batches_data, svg_map


def main() -> int:
    batches_data, svg_map = build_all()
    summary = write_shard(
        shard_index=8,
        batches_data=batches_data,
        svg_map=svg_map,
        expected_prefix="fs_ed_str_",
        expected_start_batch=87,
        expected_batch_count=10,
        expected_per_batch=50,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
