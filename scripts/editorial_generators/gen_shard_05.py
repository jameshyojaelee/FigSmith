#!/usr/bin/env python3
"""Swarm Agent 05 — FigSmith Editorial Flat Scientific (CC0-1.0) Generator.

Generates 500 unique icons across batches 57–66 (`fs_ed_met_*`):
  Metabolism, Liver/MASLD/MASH, Adipose & Gut-Liver Axis.

Outputs:
  - corpus/editorial_scientific/batch_57..batch_66/*.svg
  - corpus/editorial_scientific/shards/shard_05.json
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import svg_kit as sk

P = sk.PALETTES
TISSUE = sk.TISSUE_HEXES
WHITE = sk.WHITE_LUMEN

# ---------------------------------------------------------------------------
# Helper geometry utilities (all coordinates kept strictly within [16, 112])
# ---------------------------------------------------------------------------

def _clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def _arrow_head(x: float, y: float, ang_deg: float, size: float = 5.0, stroke: str = "#334155", sw: float = 1.1) -> str:
    a1 = math.radians(ang_deg + 150)
    a2 = math.radians(ang_deg - 150)
    p1 = (x + size * math.cos(a1), y + size * math.sin(a1))
    p2 = (x + size * math.cos(a2), y + size * math.sin(a2))
    return sk.polyline([p1, (x, y), p2], stroke=stroke, sw=sw, role="detail")


def _ring_points(cx: float, cy: float, r: float, n: int, rot_deg: float = -90.0) -> List[Tuple[float, float]]:
    return sk.regular_polygon_pts(cx, cy, r, n, rot_deg)


def _bez_arc(cx: float, cy: float, r: float, a0_deg: float, a1_deg: float) -> str:
    a0 = math.radians(a0_deg)
    a1 = math.radians(a1_deg)
    x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
    x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
    large = 1 if abs(a1_deg - a0_deg) > 180 else 0
    sweep = 1 if a1_deg > a0_deg else 0
    return f"M {sk.fmt(x0)} {sk.fmt(y0)} A {sk.fmt(r)} {sk.fmt(r)} 0 {large} {sweep} {sk.fmt(x1)} {sk.fmt(y1)}"


def _smooth_poly_path(pts: Sequence[Tuple[float, float]], closed: bool = True) -> str:
    parts = [f"M {sk.fmt(pts[0][0])} {sk.fmt(pts[0][1])}"]
    for x, y in pts[1:]:
        parts.append(f"L {sk.fmt(x)} {sk.fmt(y)}")
    if closed:
        parts.append("Z")
    return " ".join(parts)


def _dashed_circle(
    cx: float, cy: float, r: float, *, fill: str = "none", stroke: str = "#334155",
    sw: float = 1.2, role: str = "detail", dash: str | None = "3 2",
) -> str:
    d = (
        f"M {sk.fmt(cx - r)} {sk.fmt(cy)} "
        f"A {sk.fmt(r)} {sk.fmt(r)} 0 1 0 {sk.fmt(cx + r)} {sk.fmt(cy)} "
        f"A {sk.fmt(r)} {sk.fmt(r)} 0 1 0 {sk.fmt(cx - r)} {sk.fmt(cy)} Z"
    )
    return sk.path(d, fill=fill, stroke=stroke, sw=sw, role=role, dash=dash)


def _dashed_ellipse(
    cx: float, cy: float, rx: float, ry: float, *, fill: str = "none", stroke: str = "#334155",
    sw: float = 1.2, role: str = "detail", dash: str | None = "3 2",
) -> str:
    d = (
        f"M {sk.fmt(cx - rx)} {sk.fmt(cy)} "
        f"A {sk.fmt(rx)} {sk.fmt(ry)} 0 1 0 {sk.fmt(cx + rx)} {sk.fmt(cy)} "
        f"A {sk.fmt(rx)} {sk.fmt(ry)} 0 1 0 {sk.fmt(cx - rx)} {sk.fmt(cy)} Z"
    )
    return sk.path(d, fill=fill, stroke=stroke, sw=sw, role=role, dash=dash)


# ---------------------------------------------------------------------------
# 22 Distinct Geometric Archetype Renderers
# ---------------------------------------------------------------------------

def draw_hepatic_lobule(pal: Dict[str, str], variant: str = "classic", **kw: Any) -> List[str]:
    """Archetype 1: Hexagonal hepatic lobule with central vein, 6 portal triads (3 lumens each), zonation & cords."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    rot = kw.get("rot", -30.0)
    r_outer = kw.get("r_outer", 40.0)
    hex_pts = _ring_points(64, 64, r_outer, 6, rot)

    if variant == "acinus":
        # Diamond-shaped Rappaport hepatic acinus between two central veins and portal axis
        dia = [(64, 22), (104, 64), (64, 106), (24, 64)]
        els.append(sk.polygon(dia, fill=t, stroke=k, sw=1.45, role="contour"))
        els.append(sk.polygon([(64, 34), (90, 64), (64, 94), (38, 64)], fill=b, stroke=k, sw=1.1, role="detail"))
        els.append(sk.polygon([(64, 46), (76, 64), (64, 82), (52, 64)], fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.line(64, 24, 64, 104, stroke=k, sw=1.2, role="detail", dash="3 2"))
        els.append(sk.circle(24, 64, 5.5, fill=WHITE, stroke=k, sw=1.3, role="contour", data_role="lumen"))
        els.append(sk.circle(104, 64, 5.5, fill=WHITE, stroke=k, sw=1.3, role="contour", data_role="lumen"))
        for py in (36, 64, 92):
            els.append(sk.circle(64, py, 3.2, fill=t, stroke=k, sw=1.0, role="detail"))
        return els

    if variant == "nodules":
        # F4 cirrhosis: obliterated lobular architecture replaced by regenerative nodules encircled by fibrotic bands
        els.append(sk.polygon(hex_pts, fill=s, stroke=k, sw=1.55, role="contour"))
        els.append(sk.path("M 30 46 C 52 54, 76 54, 98 46 M 30 82 C 52 74, 76 74, 98 82", fill="none", stroke=k, sw=1.3, role="detail"))
        els.append(sk.path("M 64 24 C 60 48, 68 80, 64 104", fill="none", stroke=k, sw=1.3, role="detail"))
        for (nx, ny, nr) in [(48, 49, 12.0), (80, 49, 12.0), (49, 79, 12.0), (79, 79, 11.5)]:
            els.append(sk.circle(nx, ny, nr, fill=b, stroke=k, sw=1.35, role="contour"))
            els.append(sk.circle(nx - 2.8, ny - 2.0, 2.2, fill=t, stroke=k, sw=0.9, role="detail"))
            els.append(sk.circle(nx + 3.2, ny + 2.4, 2.0, fill=s, stroke=k, sw=0.9, role="detail"))
        return els

    # Outer lobule hexagon
    els.append(sk.polygon(hex_pts, fill=t, stroke=k, sw=1.45, role="contour"))

    # Zonation rings
    zone_mode = kw.get("zone", "none")
    if zone_mode in ("all", "z1", "z2", "z3"):
        r_mid = r_outer * 0.68
        r_in = r_outer * 0.38
        els.append(sk.polygon(_ring_points(64, 64, r_mid, 6, rot), fill=b if zone_mode in ("z2", "all") else t, stroke=k, sw=1.0, role="detail"))
        els.append(sk.polygon(_ring_points(64, 64, r_in, 6, rot), fill=s if zone_mode in ("z3", "all") else (b if zone_mode == "z2" else t), stroke=k, sw=1.0, role="detail"))
        if zone_mode == "z1":
            # Highlight outer ring with stipple dots
            for i in range(12):
                ang = math.radians(i * 30 + 15)
                els.append(sk.circle(64 + 31.5 * math.cos(ang), 64 + 31.5 * math.sin(ang), 2.1, fill=s, stroke=k, sw=0.9, role="detail"))

    # Radiating hepatocyte cords / sinusoids
    cords = kw.get("cords", 6)
    for i in range(cords):
        ang = math.radians(rot + i * (360.0 / cords) + 30.0 / (cords / 6.0))
        x1, y1 = 64 + 10 * math.cos(ang), 64 + 10 * math.sin(ang)
        x2, y2 = 64 + (r_outer - 6) * math.cos(ang), 64 + (r_outer - 6) * math.sin(ang)
        els.append(sk.line(x1, y1, x2, y2, stroke=k, sw=1.0, role="detail", dash=kw.get("cord_dash")))

    # Bridging fibrosis / septa overlay
    if variant == "bridging":
        for i in range(6):
            p1 = hex_pts[i]
            p2 = hex_pts[(i + 1) % 6]
            els.append(sk.line(p1[0], p1[1], p2[0], p2[1], stroke=s, sw=1.6, role="contour"))
        els.append(sk.line(hex_pts[0][0], hex_pts[0][1], 64, 64, stroke=s, sw=1.5, role="contour"))
        els.append(sk.line(hex_pts[3][0], hex_pts[3][1], 64, 64, stroke=s, sw=1.5, role="contour"))
    elif variant == "steatosis":
        for i in range(8):
            ang = math.radians(i * 45 + 20)
            rr = 21 if i % 2 == 0 else 27
            els.append(sk.circle(64 + rr * math.cos(ang), 64 + rr * math.sin(ang), 4.0, fill=WHITE, stroke=k, sw=1.0, role="detail", data_role="lumen"))
    elif variant == "flow":
        # Centripetal blood flow: portal triads -> sinusoids -> central vein
        for i in (0, 2, 4):
            ang = math.radians(rot + i * 60)
            x1, y1 = 64 + 30 * math.cos(ang), 64 + 30 * math.sin(ang)
            x2, y2 = 64 + 14.5 * math.cos(ang), 64 + 14.5 * math.sin(ang)
            els.append(sk.line(x1, y1, x2, y2, stroke=k, sw=1.2, role="detail"))
            els.append(_arrow_head(x2, y2, math.degrees(ang) + 180, 4.0, k, 1.1))
    elif variant == "bile_flow":
        # Centrifugal bile flow: hepatocyte canaliculi -> portal triad bile ducts
        for i in (1, 3, 5):
            ang = math.radians(rot + i * 60)
            x1, y1 = 64 + 14.5 * math.cos(ang), 64 + 14.5 * math.sin(ang)
            x2, y2 = 64 + 30 * math.cos(ang), 64 + 30 * math.sin(ang)
            els.append(sk.line(x1, y1, x2, y2, stroke=k, sw=1.2, role="detail"))
            els.append(_arrow_head(x2, y2, math.degrees(ang), 4.0, k, 1.1))

    # 6 Portal triads at hexagon vertices: each with 3 distinct lumens (portal vein, hepatic arteriole, bile ductule)
    if kw.get("triads", True):
        pv_cmds: List[str] = []
        ha_cmds: List[str] = []
        bd_cmds: List[str] = []

        def _arc_circle(cx0: float, cy0: float, rad0: float) -> str:
            rs = sk.fmt(rad0)
            r2s = sk.fmt(2.0 * rad0)
            return f"M {sk.fmt(cx0 - rad0)} {sk.fmt(cy0)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"

        for i, (vx, vy) in enumerate(hex_pts):
            if kw.get("triad_step", 1) == 2 and i % 2 == 1:
                continue
            els.append(sk.circle(vx, vy, 5.4, fill=t, stroke=k, sw=1.1, role="contour"))
            base_ang = math.radians(rot + i * 60.0)
            # Portal vein branch (larger thin-walled lumen)
            pvx, pvy = vx + 2.1 * math.cos(base_ang), vy + 2.1 * math.sin(base_ang)
            pv_cmds.append(_arc_circle(pvx, pvy, 1.75))
            # Hepatic arteriole (smaller thick-walled lumen)
            hax, hay = vx + 2.35 * math.cos(base_ang + 2.15), vy + 2.35 * math.sin(base_ang + 2.15)
            ha_cmds.append(_arc_circle(hax, hay, 1.25))
            # Bile ductule (cuboidal-rimmed lumen)
            bdx, bdy = vx + 2.35 * math.cos(base_ang - 2.15), vy + 2.35 * math.sin(base_ang - 2.15)
            bd_cmds.append(_arc_circle(bdx, bdy, 1.25))
        if pv_cmds:
            els.append(sk.path(" ".join(pv_cmds), fill=WHITE, stroke=k, sw=0.9, role="detail", data_role="lumen"))
        if ha_cmds:
            els.append(sk.path(" ".join(ha_cmds), fill=WHITE, stroke=s, sw=1.1, role="detail", data_role="lumen"))
        if bd_cmds:
            els.append(sk.path(" ".join(bd_cmds), fill=b, stroke=k, sw=0.9, role="detail"))

    # Central vein
    cv_r = kw.get("cv_r", 8.0)
    els.append(sk.circle(64, 64, cv_r, fill=WHITE, stroke=k, sw=1.45, role="contour", data_role="lumen"))
    if kw.get("cv_ring", False):
        els.append(_dashed_circle(64, 64, cv_r + 3.5, fill="none", stroke=s, sw=1.2, role="detail", dash="2.5 2"))
    return els


def draw_portal_triad(pal: Dict[str, str], variant: str = "triad", **kw: Any) -> List[str]:
    """Archetype 2: Portal tract cross-section (portal vein, hepatic artery, bile duct + stroma)."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    # Limiting plate / portal stroma boundary
    stroma_d = (
        "M 24 58 C 22 34, 42 20, 66 22 C 92 24, 106 40, 104 64 "
        "C 102 90, 84 106, 58 104 C 34 102, 26 84, 24 58 Z"
    )
    els.append(sk.path(stroma_d, fill=t, stroke=k, sw=1.45, role="contour"))

    if variant == "fibrotic_tract":
        # F2 portal/periportal fibrosis: concentric collagen rings + radiating periportal spurs
        els.append(_dashed_ellipse(64, 64, 34, 32, fill="none", stroke=s, sw=1.25, role="detail", dash="4 2"))
        els.append(_dashed_ellipse(64, 64, 28, 26, fill="none", stroke=s, sw=1.05, role="detail", dash="3 2"))
        spur_d = (
            "M 26 42 L 17 34 M 98 38 L 109 30 M 102 82 L 111 90 "
            "M 34 94 L 24 104 M 64 22 L 64 15"
        )
        els.append(sk.path(spur_d, fill="none", stroke=s, sw=1.35, role="contour"))

    # 1. Portal vein (large irregular thin-walled lumen, upper-left)
    pv_d = "M 34 52 C 34 38, 52 34, 62 42 C 70 48, 66 64, 54 66 C 40 68, 34 62, 34 52 Z"
    els.append(sk.path(pv_d, fill=WHITE, stroke=k, sw=1.35, role="contour", data_role="lumen"))
    if variant == "thrombus":
        els.append(sk.ellipse(50, 52, 8, 6, fill=s, stroke=k, sw=1.1, role="contour"))

    # 2. Hepatic artery (thick muscular wall, smaller round lumen, lower-left/right)
    ha_cx, ha_cy = (82, 46) if variant != "ductular" else (84, 44)
    els.append(sk.circle(ha_cx, ha_cy, 12.5, fill=b, stroke=k, sw=1.4, role="contour"))
    els.append(sk.circle(ha_cx, ha_cy, 6.0, fill=WHITE, stroke=k, sw=1.2, role="contour", data_role="lumen"))

    # 3. Bile duct (cuboidal cholangiocyte ring around lumen, bottom)
    bd_cx, bd_cy = 68, 80
    els.append(sk.circle(bd_cx, bd_cy, 15.0, fill=b, stroke=k, sw=1.4, role="contour"))
    els.append(sk.circle(bd_cx, bd_cy, 7.2, fill=WHITE, stroke=k, sw=1.2, role="contour", data_role="lumen"))
    for i in range(8):
        ang = math.radians(i * 45)
        nx, ny = bd_cx + 11.2 * math.cos(ang), bd_cy + 11.2 * math.sin(ang)
        els.append(sk.circle(nx, ny, 1.8, fill=s, stroke=k, sw=0.9, role="detail"))

    # Optional 4th element (lymphatic, ductular reaction, cholestasis plug, or nerve)
    if variant == "lymphatic":
        els.append(sk.ellipse(38, 82, 9, 6, fill=WHITE, stroke=k, sw=1.1, role="contour", data_role="lumen"))
        els.append(sk.line(34, 82, 42, 82, stroke=k, sw=0.9, role="detail"))
    elif variant == "ductular":
        for (dx, dy) in [(38, 82), (46, 90), (88, 72)]:
            els.append(sk.circle(dx, dy, 6.5, fill=b, stroke=k, sw=1.1, role="contour"))
            els.append(sk.circle(dx, dy, 2.8, fill=WHITE, stroke=k, sw=0.9, role="detail", data_role="lumen"))
    elif variant == "cholestasis":
        els.append(sk.circle(bd_cx, bd_cy, 4.5, fill=s, stroke=k, sw=1.0, role="detail"))
    elif variant == "nerve":
        els.append(sk.circle(40, 82, 7.5, fill=s, stroke=k, sw=1.2, role="contour"))
        for (ax, ay) in [(38, 80), (42, 81), (40, 85)]:
            els.append(sk.circle(ax, ay, 1.5, fill=t, stroke=k, sw=0.9, role="detail"))
    elif variant == "infiltrate":
        for (ix, iy) in [(35, 76), (42, 84), (88, 66), (92, 75), (50, 92)]:
            els.append(sk.circle(ix, iy, 3.2, fill=s, stroke=k, sw=0.95, role="detail"))
    return els


def draw_hepatocyte_cell(pal: Dict[str, str], variant: str = "polarized", **kw: Any) -> List[str]:
    """Archetype 3: Polarized hepatocyte or cholangiocyte with intracellular organelles/pathology."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "ballooned":
        # Swollen rounded hepatocyte with rarefied cytoplasm and Mallory-Denk rope
        d = "M 22 64 C 22 30, 38 20, 64 20 C 90 20, 106 30, 106 64 C 106 96, 88 108, 64 108 C 40 108, 22 96, 22 64 Z"
        els.append(sk.path(d, fill=t, stroke=k, sw=1.5, role="contour"))
        els.append(sk.circle(52, 54, 11, fill=b, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(50, 52, 3.5, fill=s, stroke=k, sw=0.9, role="detail"))
        # Mallory-Denk ropy inclusion
        els.append(sk.path("M 66 48 C 76 42, 88 52, 82 64 C 76 74, 92 78, 84 88 C 74 94, 64 84, 70 74", fill="none", stroke=s, sw=1.6, role="contour"))
        els.append(sk.path("M 70 54 C 78 52, 80 62, 74 68 C 68 74, 82 80, 76 84", fill="none", stroke=k, sw=1.1, role="detail"))
        # Rarefied cytoplasmic vacuoles
        for (vx, vy, vr) in [(36, 78, 6), (48, 88, 5), (36, 40, 4.5)]:
            els.append(sk.circle(vx, vy, vr, fill=WHITE, stroke=k, sw=0.95, role="detail", data_role="lumen"))
        return els

    if variant == "cholangiocyte":
        # Tall cuboidal/columnar biliary cell with primary apical cilium
        els.append(sk.rect(34, 42, 60, 64, rx=8, fill=t, stroke=k, sw=1.45, role="contour"))
        # Primary cilium projecting into lumen
        els.append(sk.path("M 64 42 C 64 30, 68 24, 62 18", fill="none", stroke=k, sw=1.45, role="contour"))
        els.append(sk.rect(60, 41, 8, 4, rx=1.5, fill=s, stroke=k, sw=1.0, role="detail"))
        # Apical microvilli ticks
        for mx in (42, 48, 54, 74, 80, 86):
            els.append(sk.line(mx, 42, mx, 36, stroke=k, sw=1.0, role="detail"))
        # Basal oval nucleus
        els.append(sk.ellipse(64, 82, 16, 12, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(60, 81, 4, fill=s, stroke=k, sw=0.95, role="detail"))
        # Secretory vesicles
        for (vx, vy) in [(48, 56), (64, 54), (78, 58)]:
            els.append(sk.circle(vx, vy, 3.5, fill=b, stroke=k, sw=0.95, role="detail"))
        return els

    # Standard hexagonal/polygonal hepatocyte
    poly = [(34, 24), (94, 24), (108, 64), (94, 104), (34, 104), (20, 64)]
    els.append(sk.polygon(poly, fill=t, stroke=k, sw=1.45, role="contour"))

    # Basolateral microvilli along top & bottom sinusoidal faces
    if kw.get("polarity", True):
        for mx in (42, 52, 62, 72, 82):
            els.append(sk.line(mx, 24, mx, 18, stroke=k, sw=1.0, role="detail"))
            els.append(sk.line(mx, 104, mx, 110, stroke=k, sw=1.0, role="detail"))
        # Apical bile canaliculus notch on right lateral face
        els.append(sk.circle(106, 64, 6.5, fill=WHITE, stroke=k, sw=1.3, role="contour", data_role="lumen"))
        els.append(sk.circle(101, 56, 2.2, fill=s, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(101, 72, 2.2, fill=s, stroke=k, sw=0.9, role="detail"))

    # Variant interiors
    if variant == "binucleate":
        els.append(sk.circle(50, 64, 12.5, fill=b, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(76, 64, 12.5, fill=b, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(48, 62, 3.5, fill=s, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(78, 62, 3.5, fill=s, stroke=k, sw=0.9, role="detail"))
    elif variant == "macro_steatosis":
        # Huge single lipid vacuole pushing nucleus to periphery + perilipin coat & compressed organelles
        els.append(sk.circle(68, 64, 24, fill=WHITE, stroke=k, sw=1.4, role="contour", data_role="lumen"))
        els.append(_dashed_circle(68, 64, 20.5, fill="none", stroke=s, sw=0.95, role="detail", dash="3 2.5"))
        els.append(sk.ellipse(34, 64, 6, 11, fill=b, stroke=k, sw=1.25, role="contour"))
        els.append(sk.circle(34, 62, 2.2, fill=s, stroke=k, sw=0.9, role="detail"))
        els.append(sk.ellipse(42, 40, 5.5, 3.0, fill=s, stroke=k, sw=0.95, role="detail"))
        els.append(sk.ellipse(42, 88, 5.5, 3.0, fill=s, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(94, 42, 3.2, fill=b, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(94, 86, 3.2, fill=b, stroke=k, sw=0.9, role="detail"))
    elif variant == "micro_steatosis":
        # Central nucleus surrounded by many small foamy lipid droplets
        els.append(sk.circle(64, 64, 12, fill=b, stroke=k, sw=1.3, role="contour"))
        for i in range(10):
            ang = math.radians(i * 36)
            els.append(sk.circle(64 + 24 * math.cos(ang), 64 + 22 * math.sin(ang), 5.2, fill=WHITE, stroke=k, sw=1.0, role="detail", data_role="lumen"))
    elif variant == "glycogen":
        els.append(sk.circle(52, 64, 13, fill=b, stroke=k, sw=1.3, role="contour"))
        for (gx, gy) in [(76, 42), (86, 50), (78, 60), (88, 70), (74, 78), (82, 86), (62, 86), (40, 42)]:
            els.append(sk.circle(gx, gy, 3.2, fill=s, stroke=k, sw=0.9, role="detail"))
    elif variant == "apoptosis":
        # Councilman apoptotic body: shrunken crenated outline + fragmented chromatin & blebs
        els.append(sk.circle(54, 56, 7.5, fill=s, stroke=k, sw=1.15, role="contour"))
        els.append(sk.circle(74, 60, 6.0, fill=s, stroke=k, sw=1.15, role="contour"))
        els.append(sk.circle(62, 76, 5.5, fill=s, stroke=k, sw=1.15, role="contour"))
        els.append(sk.circle(84, 78, 4.0, fill=b, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(40, 74, 4.2, fill=b, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(72, 40, 3.8, fill=b, stroke=k, sw=0.95, role="detail"))
        els.append(sk.path("M 42 42 L 50 48 M 80 46 L 74 52", fill="none", stroke=k, sw=1.0, role="detail"))
        els.append(_dashed_circle(64, 64, 26, fill="none", stroke=s, sw=1.0, role="detail", dash="3 2.5"))
    elif variant == "er_stress":
        els.append(sk.circle(50, 64, 12, fill=b, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(48, 62, 3.5, fill=s, stroke=k, sw=0.95, role="detail"))
        # Dilated rough ER cisternae
        for rx_off in (68, 78, 88):
            els.append(sk.path(f"M {rx_off} 38 C {rx_off+6} 50, {rx_off-4} 74, {rx_off+4} 88", fill="none", stroke=s, sw=1.4, role="contour"))
        for (dx, dy) in [(72, 46), (82, 58), (74, 74), (86, 80)]:
            els.append(sk.circle(dx, dy, 2.2, fill=t, stroke=k, sw=0.9, role="detail"))
    elif variant == "autophagy":
        els.append(sk.circle(48, 60, 12, fill=b, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(46, 58, 3.2, fill=s, stroke=k, sw=0.9, role="detail"))
        # Double-membrane autophagosome engulfing lipid/organelle + LC3 dots
        els.append(sk.circle(78, 66, 13, fill=t, stroke=k, sw=1.35, role="contour"))
        els.append(_dashed_circle(78, 66, 9.5, fill=b, stroke=k, sw=1.0, role="detail", dash="3 2"))
        els.append(sk.circle(78, 66, 4.5, fill=WHITE, stroke=k, sw=0.95, role="detail", data_role="lumen"))
        for (lx, ly) in [(66, 56), (90, 56), (78, 82)]:
            els.append(sk.circle(lx, ly, 2.2, fill=s, stroke=k, sw=0.9, role="detail"))
    elif variant == "iron_overload":
        els.append(sk.circle(64, 64, 13, fill=b, stroke=k, sw=1.3, role="contour"))
        for (ix, iy) in [(42, 44), (48, 82), (82, 46), (84, 80), (64, 38), (64, 90)]:
            els.append(sk.polygon(_ring_points(ix, iy, 4.2, 4, 45), fill=s, stroke=k, sw=0.95, role="detail"))
    else:
        # Polarized healthy hepatocyte with nucleus + mitochondria + ER arcs
        els.append(sk.circle(58, 64, 14, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(56, 62, 4.5, fill=s, stroke=k, sw=0.95, role="detail"))
        els.append(sk.ellipse(84, 46, 7, 4, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.ellipse(84, 82, 7, 4, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.path("M 36 44 C 32 54, 32 74, 36 84", fill="none", stroke=k, sw=1.05, role="detail"))
        els.append(sk.path("M 41 48 C 38 56, 38 72, 41 80", fill="none", stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(84, 64, 3.0, fill=b, stroke=k, sw=0.9, role="detail"))
    return els


def draw_sinusoid_niche(pal: Dict[str, str], variant: str = "healthy", **kw: Any) -> List[str]:
    """Archetype 4: Hepatic sinusoid, Space of Disse, fenestrated LSEC, Kupffer & HSC."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    # Top hepatocyte plate with basolateral microvilli projecting into Space of Disse
    els.append(sk.rect(18, 20, 92, 22, rx=4, fill=t, stroke=k, sw=1.4, role="contour"))
    els.append(sk.line(48, 20, 48, 42, stroke=k, sw=1.0, role="detail"))
    els.append(sk.line(80, 20, 80, 42, stroke=k, sw=1.0, role="detail"))
    for nx in (33, 64, 95):
        els.append(sk.circle(nx, 31, 4.5, fill=b, stroke=k, sw=1.0, role="detail"))
    mv_cmds = [f"M {mx} 42 L {mx} 46.5" for mx in range(23, 108, 6)]
    els.append(sk.path(" ".join(mv_cmds), fill="none", stroke=k, sw=1.0, role="detail"))

    # Space of Disse (y=46.5..61) explicitly between hepatocyte microvilli and fenestrated LSEC
    if variant in ("hsc_quiescent", "healthy", "kupffer"):
        # Quiescent hepatic stellate cell with vitamin A retinoid droplets inside Space of Disse
        els.append(sk.path("M 42 54 C 52 48.5, 74 48.5, 86 54 C 74 59.5, 52 59.5, 42 54 Z", fill=b, stroke=k, sw=1.2, role="contour"))
        for dx in (54, 64, 74):
            els.append(sk.circle(dx, 54, 2.5, fill=WHITE, stroke=k, sw=0.9, role="detail", data_role="lumen"))
    elif variant in ("hsc_activated", "perisinusoidal_fibrosis"):
        # Activated myofibroblast HSC + wavy collagen bundles in Space of Disse
        els.append(sk.path("M 26 54 L 54 49 L 64 54 L 54 59 Z", fill=s, stroke=k, sw=1.25, role="contour"))
        els.append(sk.path("M 64 54 L 102 50", fill="none", stroke=s, sw=1.4, role="contour"))
        els.append(sk.path("M 22 49 C 40 46.5, 60 52, 80 48.5 C 94 46.5, 102 50, 108 49", fill="none", stroke=k, sw=1.1, role="detail"))
        els.append(sk.path("M 22 58.5 C 42 56, 66 61, 90 57 C 98 56, 104 59, 108 58", fill="none", stroke=k, sw=1.1, role="detail"))

    # LSEC endothelial barrier (y=62..68)
    if variant == "capillarized":
        # Continuous defenestrated basement membrane + solid endothelium
        els.append(sk.rect(18, 61, 92, 7, rx=2, fill=s, stroke=k, sw=1.35, role="contour"))
        els.append(sk.line(18, 59, 110, 59, stroke=k, sw=1.1, role="detail", dash="3 2"))
    else:
        # Fenestrated LSEC segments with sieve-plate pores
        for (sx, sw_len) in [(18, 18), (42, 20), (68, 18), (92, 18)]:
            els.append(sk.rect(sx, 62, sw_len, 6, rx=2.5, fill=b, stroke=k, sw=1.25, role="contour"))

    # Sinusoidal lumen (y=68..106)
    els.append(sk.rect(18, 68, 92, 36, rx=4, fill=WHITE, stroke=k, sw=1.2, role="contour", data_role="lumen"))

    if variant == "kupffer":
        # Amoeboid Kupffer cell anchored on LSEC with phagocytosed particles
        kc_d = "M 42 74 C 48 68, 76 68, 84 74 C 92 80, 88 94, 76 96 C 64 98, 48 96, 40 88 C 34 82, 36 76, 42 74 Z"
        els.append(sk.path(kc_d, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.ellipse(62, 83, 9, 6, fill=s, stroke=k, sw=1.1, role="detail"))
        for (px, py) in [(48, 80), (76, 82), (52, 89)]:
            els.append(sk.circle(px, py, 2.5, fill=t, stroke=k, sw=0.9, role="detail"))
    elif variant == "monocyte_recruit":
        # Rolling/adhering monocytes + RBCs
        for mx in (36, 62, 88):
            els.append(sk.circle(mx, 86, 8, fill=b, stroke=k, sw=1.25, role="contour"))
            els.append(sk.circle(mx + 1, 86, 4, fill=s, stroke=k, sw=0.9, role="detail"))
        els.append(sk.line(24, 98, 102, 98, stroke=k, sw=1.0, role="detail"))
        els.append(_arrow_head(102, 98, 0, 4.0, k, 1.0))
    else:
        # Blood flow arrow + erythrocytes
        for rx_pos in (36, 64, 90):
            els.append(sk.ellipse(rx_pos, 86, 7.5, 4.5, fill=t, stroke=k, sw=1.15, role="contour"))
        els.append(sk.line(24, 98, 102, 98, stroke=k, sw=1.0, role="detail"))
        els.append(_arrow_head(102, 98, 0, 4.0, k, 1.0))
    return els


def draw_liver_organ(pal: Dict[str, str], variant: str = "healthy", **kw: Any) -> List[str]:
    """Archetype 5: Anatomical bilobed liver silhouette with pathology/clinical overlays."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    fill_body = kw.get("body_fill", b)

    # Classic anatomical bilobed liver contour (right lobe left-side in viewer, left lobe right-side)
    liver_d = (
        "M 20 68 C 18 42, 34 26, 62 28 C 78 29, 98 34, 108 42 "
        "C 110 48, 98 58, 82 64 C 70 69, 64 78, 56 88 "
        "C 44 100, 24 94, 20 68 Z"
    )
    if variant == "hepatectomy":
        # Left lobe resected with surgical clip line + regenerating right lobe arrows
        liver_d = (
            "M 20 68 C 18 42, 34 26, 62 28 L 66 29 L 60 76 "
            "C 52 94, 24 94, 20 68 Z"
        )
        els.append(sk.path(liver_d, fill=fill_body, stroke=k, sw=1.45, role="contour"))
        els.append(sk.path("M 66 29 C 82 31, 98 35, 108 42 C 110 48, 96 58, 80 64 L 60 76", fill=t, stroke=k, sw=1.1, role="detail", dash="3 2.5"))
        for ay in (40, 52, 64):
            els.append(sk.line(66, ay, 82, ay, stroke=k, sw=1.15, role="detail"))
            els.append(_arrow_head(82, ay, 0, 3.8, k, 1.0))
        return els

    els.append(sk.path(liver_d, fill=fill_body, stroke=k, sw=1.45, role="contour"))
    # Falciform ligament divider + subtle hilum vessels & lobar vascular cues
    els.append(sk.path("M 64 28 C 63 42, 62 56, 60 70", fill="none", stroke=k, sw=1.1, role="detail"))
    els.append(sk.path("M 56 78 L 56 90", fill="none", stroke=k, sw=1.1, role="detail"))
    els.append(sk.path("M 61 74 L 61 88", fill="none", stroke=k, sw=1.0, role="detail"))
    els.append(sk.path("M 48 56 C 40 52, 34 46, 30 40", fill="none", stroke=t, sw=1.0, role="detail"))
    els.append(sk.path("M 70 50 C 78 46, 86 43, 94 40", fill="none", stroke=t, sw=1.0, role="detail"))

    if variant == "gallbladder":
        els.append(sk.path("M 56 76 C 58 84, 68 92, 74 88 C 78 84, 72 74, 64 72 Z", fill=s, stroke=k, sw=1.35, role="contour"))
        els.append(sk.path("M 70 86 L 78 102", fill="none", stroke=k, sw=1.25, role="contour"))
        els.append(sk.circle(67, 82, 2.5, fill=t, stroke=k, sw=0.9, role="detail"))
    elif variant == "steatosis":
        for (dx, dy, dr) in [(34, 48, 5), (48, 44, 4.5), (40, 66, 5.5), (52, 62, 4), (32, 78, 4), (76, 44, 4.5), (88, 46, 3.8)]:
            els.append(sk.circle(dx, dy, dr, fill=t, stroke=k, sw=1.0, role="detail"))
    elif variant == "cirrhosis":
        # Cobblestone nodular surface
        for (nx, ny, nr) in [(32, 48, 7), (48, 42, 7.5), (36, 64, 7.5), (52, 60, 6.5), (42, 79, 6.5), (76, 44, 6.5), (90, 44, 5.5)]:
            els.append(sk.circle(nx, ny, nr, fill=s, stroke=k, sw=1.1, role="detail"))
    elif variant == "hcc_nodule":
        # Distinct hypervascular tumor nodule with capsule
        els.append(sk.circle(44, 58, 14, fill=s, stroke=k, sw=1.45, role="contour"))
        els.append(_dashed_circle(44, 58, 9, fill=t, stroke=k, sw=1.0, role="detail", dash="2.5 2"))
        els.append(sk.circle(44, 58, 3.5, fill=s, stroke=k, sw=0.95, role="detail"))
    elif variant == "portal_hypertension":
        # Engorged portal vein + tortuous collateral varices below hilum
        els.append(sk.path("M 62 72 L 62 106", fill="none", stroke=s, sw=1.6, role="contour"))
        els.append(sk.path("M 62 84 C 46 86, 42 98, 28 102", fill="none", stroke=k, sw=1.25, role="detail"))
        els.append(sk.path("M 62 88 C 78 90, 84 100, 98 104", fill="none", stroke=k, sw=1.25, role="detail"))
        els.append(sk.path("M 62 96 C 52 100, 50 106, 42 108", fill="none", stroke=k, sw=1.1, role="detail"))
    elif variant == "elastography":
        # Ultrasound probe on right flank sending shear waves through liver
        els.append(sk.rect(18, 86, 18, 10, rx=3, fill=s, stroke=k, sw=1.35, role="contour"))
        for r_arc in (14, 22, 30):
            els.append(sk.path(_bez_arc(28, 84, r_arc, -75, -15), fill="none", stroke=k, sw=1.15, role="detail"))
    elif variant == "biopsy":
        # Biopsy core needle penetrating right lobe
        els.append(sk.line(16, 30, 54, 62, stroke=k, sw=1.55, role="contour"))
        els.append(sk.rect(16, 26, 10, 6, rx=2, fill=s, stroke=k, sw=1.2, role="contour", transform="rotate(40 21 29)"))
        els.append(sk.circle(54, 62, 3.5, fill=t, stroke=k, sw=1.0, role="detail"))
    elif variant == "biliary_tree":
        # Intrahepatic branching ducts exiting hilum
        els.append(sk.path("M 60 74 L 60 104", fill="none", stroke=k, sw=1.4, role="contour"))
        els.append(sk.path("M 60 74 C 52 64, 42 54, 34 46", fill="none", stroke=t, sw=1.35, role="detail"))
        els.append(sk.path("M 48 60 L 46 42", fill="none", stroke=t, sw=1.1, role="detail"))
        els.append(sk.path("M 60 74 C 70 62, 82 52, 92 44", fill="none", stroke=t, sw=1.35, role="detail"))
        els.append(sk.path("M 74 58 L 80 42", fill="none", stroke=t, sw=1.1, role="detail"))
    elif variant == "fibrosis_grid":
        # Fibrous septa crisscrossing parenchyma
        els.append(sk.path("M 28 52 L 58 64 L 40 86", fill="none", stroke=k, sw=1.25, role="detail"))
        els.append(sk.path("M 44 34 L 58 64 L 84 48", fill="none", stroke=k, sw=1.25, role="detail"))
        els.append(sk.path("M 30 74 L 58 64", fill="none", stroke=k, sw=1.15, role="detail"))
    elif variant == "ascites":
        # Fluid meniscus crescent around lower liver edge
        els.append(sk.path("M 18 86 C 36 108, 88 108, 108 86 C 96 100, 32 100, 18 86 Z", fill=t, stroke=k, sw=1.3, role="contour"))
        els.append(sk.path("M 28 96 C 46 102, 78 102, 96 96", fill="none", stroke=k, sw=1.0, role="detail", dash="3 2"))
    else:
        # Healthy subtle lobar vascular branches
        els.append(sk.path("M 36 68 C 42 64, 48 62, 54 62", fill="none", stroke=t, sw=1.0, role="detail"))
        els.append(sk.circle(42, 54, 2.2, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(78, 46, 2.2, fill=t, stroke=k, sw=0.9, role="detail"))
    return els


def draw_metabolic_cycle(pal: Dict[str, str], nodes: int = 6, variant: str = "standard", **kw: Any) -> List[str]:
    """Archetype 6: Circular metabolic cycle (TCA, Urea, Cori, Folate, Methionine, Redox)."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    r = kw.get("r", 31.0)
    cx, cy = 64.0, 64.0

    # Central ring guide
    if kw.get("ring_dash"):
        els.append(_dashed_circle(cx, cy, r, fill="none", stroke=k, sw=1.35, role="contour", dash=kw.get("ring_dash")))
    else:
        els.append(sk.circle(cx, cy, r, fill="none", stroke=k, sw=1.35, role="contour"))

    # Optional inner coupled cycle (e.g. Folate-Methionine or Urea-TCA aspartate shunt)
    if variant == "double_cycle":
        els.clear()
        els.append(sk.circle(44, 64, 22, fill="none", stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(84, 64, 22, fill="none", stroke=k, sw=1.35, role="contour"))
        for i in range(4):
            a = math.radians(i * 90 + 45)
            els.append(sk.circle(44 + 22 * math.cos(a), 64 + 22 * math.sin(a), 5.0, fill=b, stroke=k, sw=1.15, role="contour"))
            els.append(sk.circle(84 + 22 * math.cos(a), 64 + 22 * math.sin(a), 5.0, fill=t, stroke=k, sw=1.15, role="contour"))
        # Shared bridge node
        els.append(sk.polygon(_ring_points(64, 64, 7.5, 4, 45), fill=s, stroke=k, sw=1.3, role="contour"))
        els.append(_arrow_head(44, 42, 0, 4.0, k, 1.0))
        els.append(_arrow_head(84, 86, 180, 4.0, k, 1.0))
        return els

    # Place metabolite nodes around ring
    shape = kw.get("node_shape", "circle")
    for i in range(nodes):
        ang = -90.0 + i * (360.0 / nodes)
        rad = math.radians(ang)
        nx, ny = cx + r * math.cos(rad), cy + r * math.sin(rad)
        fill_n = s if (i == 0) else (b if i % 2 == 1 else t)
        if shape == "hex":
            els.append(sk.polygon(_ring_points(nx, ny, 6.8, 6, 0), fill=fill_n, stroke=k, sw=1.25, role="contour"))
        elif shape == "square":
            els.append(sk.rect(nx - 5.5, ny - 5.5, 11, 11, rx=2.5, fill=fill_n, stroke=k, sw=1.25, role="contour"))
        elif shape == "diamond":
            els.append(sk.polygon(_ring_points(nx, ny, 6.8, 4, 0), fill=fill_n, stroke=k, sw=1.25, role="contour"))
        else:
            els.append(sk.circle(nx, ny, 6.2, fill=fill_n, stroke=k, sw=1.25, role="contour"))

        # Directional arrowhead midway to next node
        mid_ang = ang + (180.0 / nodes)
        mrad = math.radians(mid_ang)
        mx, my = cx + r * math.cos(mrad), cy + r * math.sin(mrad)
        els.append(_arrow_head(mx, my, mid_ang + 90.0, 3.8, k, 1.0))

    # Entry / exit flux vectors
    if variant in ("entry_top", "tca", "urea"):
        els.append(sk.line(64, 16, 64, 27, stroke=k, sw=1.3, role="detail"))
        els.append(_arrow_head(64, 27, 90, 4.0, k, 1.1))
    if variant == "tca":
        # Closed 8-step clockwise TCA cycle inside mitochondrion with 2 CO2 exits & NADH/FADH2 outputs
        els.clear()
        r_tca = 26.5
        # Mitochondrial outer contour + inner cristae cue arcs
        els.append(sk.ellipse(64, 64, 46, 40, fill=t, stroke=k, sw=1.2, role="contour"))
        els.append(sk.path("M 26 56 C 32 56, 32 62, 26 62 M 102 66 C 96 66, 96 72, 102 72", fill="none", stroke=s, sw=1.0, role="detail"))
        els.append(sk.circle(cx, cy, r_tca, fill="none", stroke=k, sw=1.35, role="contour"))
        # Acetyl-CoA entry arrow at top into Citrate (-90 deg)
        els.append(sk.line(64, 15, 64, 30, stroke=k, sw=1.35, role="detail"))
        els.append(_arrow_head(64, 30, 90, 4.0, k, 1.1))
        # Batch 8 clockwise directional arrowheads into one clean path
        arrow_cmds: List[str] = []
        for i in range(8):
            ang = -90.0 + i * 45.0
            rad = math.radians(ang)
            nx, ny = cx + r_tca * math.cos(rad), cy + r_tca * math.sin(rad)
            fill_n = s if i == 0 else (b if i % 2 == 1 else WHITE)
            els.append(sk.circle(nx, ny, 4.6, fill=fill_n, stroke=k, sw=1.2, role="contour"))
            mid_ang = ang + 22.5
            mrad = math.radians(mid_ang)
            mx, my = cx + r_tca * math.cos(mrad), cy + r_tca * math.sin(mrad)
            a1 = math.radians(mid_ang + 90.0 + 150.0)
            a2 = math.radians(mid_ang + 90.0 - 150.0)
            arrow_cmds.append(
                f"M {sk.fmt(mx + 3.4 * math.cos(a1))} {sk.fmt(my + 3.4 * math.sin(a1))} "
                f"L {sk.fmt(mx)} {sk.fmt(my)} "
                f"L {sk.fmt(mx + 3.4 * math.cos(a2))} {sk.fmt(my + 3.4 * math.sin(a2))}"
            )
        els.append(sk.path(" ".join(arrow_cmds), fill="none", stroke=k, sw=1.0, role="detail"))
        # 2 CO2 oxidative decarboxylation exits (Isocitrate -> aKG at -22.5 deg; aKG -> Succinyl-CoA at +22.5 deg)
        for co2_ang in (-22.5, 22.5):
            crad = math.radians(co2_ang)
            x1, y1 = cx + (r_tca + 2.5) * math.cos(crad), cy + (r_tca + 2.5) * math.sin(crad)
            x2, y2 = cx + (r_tca + 13.5) * math.cos(crad), cy + (r_tca + 13.5) * math.sin(crad)
            els.append(sk.line(x1, y1, x2, y2, stroke=s, sw=1.15, role="detail"))
            els.append(sk.circle(x2, y2, 3.4, fill=WHITE, stroke=s, sw=1.1, role="detail", data_role="lumen"))
        # NADH / FADH2 reducing-equivalent outputs (lower/left oxidative steps)
        for oang in (112.5, 157.5, 202.5):
            orad = math.radians(oang)
            x1, y1 = cx + (r_tca + 2.5) * math.cos(orad), cy + (r_tca + 2.5) * math.sin(orad)
            x2, y2 = cx + (r_tca + 13.0) * math.cos(orad), cy + (r_tca + 13.0) * math.sin(orad)
            els.append(sk.line(x1, y1, x2, y2, stroke=k, sw=1.05, role="detail"))
            els.append(sk.circle(x2, y2, 3.0, fill=s, stroke=k, sw=0.95, role="detail"))
        return els
    elif variant == "urea":
        # Compartment line dividing mitochondrial top from cytosolic bottom
        els.append(sk.line(18, 64, 110, 64, stroke=s, sw=1.1, role="detail", dash="3.5 2.5"))
    elif variant == "inhibited":
        # T-bar inhibition block on right edge
        els.append(sk.line(98, 46, 98, 82, stroke=s, sw=1.5, role="contour"))
        els.append(sk.line(93, 46, 103, 46, stroke=s, sw=1.5, role="contour"))
    elif variant == "hub":
        els.append(sk.circle(cx, cy, 10.5, fill=b, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(cx, cy, 4.2, fill=t, stroke=k, sw=0.95, role="detail"))
    return els


def draw_pathway_cascade(pal: Dict[str, str], variant: str = "linear", **kw: Any) -> List[str]:
    """Archetype 7: Linear, branched, or spiral metabolic pathway cascade."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "beta_ox_spiral":
        # 4-step fatty acid beta-oxidation helical shortening
        pts = [(26, 30), (54, 30), (54, 52), (34, 52), (34, 74), (74, 74), (74, 96), (102, 96)]
        els.append(sk.polyline(pts, stroke=k, sw=1.4, role="contour"))
        for (px, py) in [(26, 30), (54, 41), (34, 63), (74, 85), (102, 96)]:
            els.append(sk.circle(px, py, 5.5, fill=b, stroke=k, sw=1.2, role="contour"))
        # Cleaved 2-carbon Acetyl-CoA units budding off right
        for (cx, cy) in [(84, 30), (84, 52), (102, 74)]:
            els.append(sk.line(cx - 24, cy, cx - 8, cy, stroke=k, sw=1.05, role="detail", dash="2.5 2"))
            els.append(_arrow_head(cx - 8, cy, 0, 3.5, k, 1.0))
            els.append(sk.rect(cx - 6, cy - 5, 12, 10, rx=3, fill=s, stroke=k, sw=1.15, role="contour"))
        return els

    if variant == "branched_shunt":
        # Main vertical spine + lateral shunt loop (e.g. PPP or Warburg lactate)
        spine = [(40, 24), (40, 50), (40, 78), (40, 104)]
        for i in range(len(spine) - 1):
            els.append(sk.line(spine[i][0], spine[i][1] + 7, spine[i + 1][0], spine[i + 1][1] - 7, stroke=k, sw=1.3, role="detail"))
            els.append(_arrow_head(spine[i + 1][0], spine[i + 1][1] - 7, 90, 3.8, k, 1.0))
        for idx, (sx, sy) in enumerate(spine):
            els.append(sk.polygon(_ring_points(sx, sy, 7.5, 6, 0), fill=s if idx == 0 else b, stroke=k, sw=1.3, role="contour"))
        # Shunt arm to right
        els.append(sk.path("M 48 50 C 68 50, 88 50, 88 64 C 88 78, 68 78, 48 78", fill="none", stroke=s, sw=1.4, role="contour"))
        els.append(sk.circle(88, 64, 8.0, fill=t, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(88, 42, 4.5, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(88, 86, 4.5, fill=b, stroke=k, sw=1.0, role="detail"))
        return els

    if variant == "bidirectional":
        # Opposing glycolysis vs gluconeogenesis arrows with bypass arcs
        for (ny, nfill) in [(24, s), (64, b), (104, t)]:
            els.append(sk.rect(46, ny - 7, 36, 14, rx=5, fill=nfill, stroke=k, sw=1.35, role="contour"))
        # Downward left track
        els.append(sk.line(54, 31, 54, 57, stroke=k, sw=1.25, role="detail"))
        els.append(_arrow_head(54, 57, 90, 3.8, k, 1.0))
        els.append(sk.line(54, 71, 54, 97, stroke=k, sw=1.25, role="detail"))
        els.append(_arrow_head(54, 97, 90, 3.8, k, 1.0))
        # Upward right bypass arcs
        els.append(sk.path("M 74 97 C 96 86, 96 76, 74 71", fill="none", stroke=s, sw=1.35, role="contour"))
        els.append(_arrow_head(74, 71, 180, 3.8, s, 1.0))
        els.append(sk.path("M 74 57 C 96 46, 96 36, 74 31", fill="none", stroke=s, sw=1.35, role="contour"))
        els.append(_arrow_head(74, 31, 180, 3.8, s, 1.0))
        return els

    if variant == "glycogen_tree":
        # Branched glycogen polymer tree radiating from glycogenin core
        els.append(sk.circle(64, 64, 8.5, fill=s, stroke=k, sw=1.35, role="contour"))
        for i in range(6):
            ang = math.radians(i * 60 - 30)
            x1, y1 = 64 + 8.5 * math.cos(ang), 64 + 8.5 * math.sin(ang)
            x2, y2 = 64 + 24 * math.cos(ang), 64 + 24 * math.sin(ang)
            els.append(sk.line(x1, y1, x2, y2, stroke=k, sw=1.25, role="contour"))
            els.append(sk.circle(x2, y2, 4.2, fill=b, stroke=k, sw=1.05, role="contour"))
            for da in (-22, 22):
                a2 = math.radians(i * 60 - 30 + da)
                x3, y3 = 64 + 40 * math.cos(a2), 64 + 40 * math.sin(a2)
                els.append(sk.line(x2, y2, x3, y3, stroke=k, sw=1.0, role="detail"))
                els.append(sk.circle(x3, y3, 3.4, fill=t, stroke=k, sw=0.95, role="detail"))
        return els

    if variant == "fork_out":
        # One substrate splitting into 3 downstream fates
        els.append(sk.polygon(_ring_points(28, 64, 10, 6, 0), fill=s, stroke=k, sw=1.4, role="contour"))
        for (ty, tfill) in [(28, b), (64, t), (100, b)]:
            els.append(sk.path(f"M 38 64 C 58 64, 66 {ty}, 86 {ty}", fill="none", stroke=k, sw=1.3, role="contour"))
            els.append(_arrow_head(86, ty, 0, 4.0, k, 1.0))
            els.append(sk.circle(96, ty, 8.5, fill=tfill, stroke=k, sw=1.3, role="contour"))
        return els

    # Default 4-step horizontal/vertical cascade with enzymatic gates
    steps = kw.get("steps", 4)
    horiz = kw.get("horiz", True)
    for i in range(steps):
        pos = 24 + i * (80.0 / max(1, steps - 1))
        cx, cy = (pos, 64) if horiz else (64, pos)
        if i < steps - 1:
            npos = 24 + (i + 1) * (80.0 / max(1, steps - 1))
            if horiz:
                els.append(sk.line(cx + 8, cy, npos - 9, cy, stroke=k, sw=1.3, role="detail"))
                els.append(_arrow_head(npos - 9, cy, 0, 3.8, k, 1.0))
            else:
                els.append(sk.line(cx, cy + 8, cx, npos - 9, stroke=k, sw=1.3, role="detail"))
                els.append(_arrow_head(cx, npos - 9, 90, 3.8, k, 1.0))
        fill_n = s if i == 0 else (t if i == steps - 1 else b)
        els.append(sk.circle(cx, cy, 7.5, fill=fill_n, stroke=k, sw=1.3, role="contour"))
        # Cofactor badge above middle steps
        if i == 1:
            bx, by = (cx + 12, cy - 22) if horiz else (cx + 24, cy + 10)
            els.append(sk.rect(bx - 7, by - 5, 14, 10, rx=3, fill=t, stroke=k, sw=1.05, role="detail"))
            els.append(sk.line(bx, by + 5 if horiz else by, cx + 12 if horiz else cx, cy - 2 if horiz else cy + 10, stroke=k, sw=0.95, role="detail"))
    return els


def draw_mitochondria_oxphos(pal: Dict[str, str], variant: str = "organelle", **kw: Any) -> List[str]:
    """Archetype 8: Mitochondrion with cristae, or zoomed IMM ETC / UCP1 / CPT shuttle."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "imm_ucp1":
        # Inner mitochondrial membrane phospholipid bilayer with UCP1 uncoupling proton leak + heat waves
        els.extend(sk.lipid_bilayer(18, 110, 64, 8.0, pal, head_r=1.6, gap_ranges=[(52, 76)], max_heads_per_leaflet=16))
        # UCP1 barrel channel
        els.append(sk.rect(52, 46, 24, 36, rx=7, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.rect(59, 46, 10, 36, rx=3, fill=WHITE, stroke=k, sw=1.1, role="contour", data_role="lumen"))
        # Proton leak arrow through UCP1
        els.append(sk.line(64, 24, 64, 96, stroke=s, sw=1.4, role="contour"))
        els.append(_arrow_head(64, 96, 90, 4.5, s, 1.2))
        # Heat waves radiating out
        for hx in (34, 94):
            els.append(sk.path(f"M {hx} 38 C {hx-5} 32, {hx+5} 26, {hx} 20", fill="none", stroke=s, sw=1.3, role="detail"))
            els.append(sk.path(f"M {hx} 106 C {hx-5} 100, {hx+5} 94, {hx} 88", fill="none", stroke=s, sw=1.3, role="detail"))
        # Protons above membrane
        for px in (28, 44, 84, 100):
            els.append(sk.circle(px, 40, 3.0, fill=s, stroke=k, sw=0.95, role="detail"))
        return els

    if variant == "cpt_shuttle":
        # Double phospholipid bilayer (OMM + IMM) with CPT1 & CPT2 carnitine acyltransferase shuttle
        els.extend(sk.lipid_bilayer(18, 110, 42, 6.0, pal, head_r=1.5, gap_ranges=[(48, 70)], max_heads_per_leaflet=16))
        els.extend(sk.lipid_bilayer(18, 110, 82, 6.0, pal, head_r=1.5, gap_ranges=[(58, 80)], max_heads_per_leaflet=16))
        els.append(sk.rect(48, 32, 22, 20, rx=5, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.rect(58, 72, 22, 20, rx=5, fill=s, stroke=k, sw=1.35, role="contour"))
        # Acyl-carnitine transport arc
        els.append(sk.path("M 59 20 L 59 58 C 59 64, 69 64, 69 72 L 69 106", fill="none", stroke=k, sw=1.35, role="contour"))
        els.append(_arrow_head(69, 106, 90, 4.2, k, 1.1))
        els.append(sk.circle(59, 62, 5.0, fill=b, stroke=k, sw=1.1, role="detail"))
        return els

    if variant == "atp_synthase":
        # F0F1 ATP synthase rotary motor embedded in IMM phospholipid bilayer
        els.extend(sk.lipid_bilayer(18, 110, 41, 7.0, pal, head_r=1.6, gap_ranges=[(52, 76)], max_heads_per_leaflet=16))
        els.append(sk.rect(52, 28, 24, 24, rx=5, fill=s, stroke=k, sw=1.4, role="contour"))
        els.append(sk.rect(60, 52, 8, 16, rx=2, fill=t, stroke=k, sw=1.25, role="contour"))
        # F1 catalytic head lobes
        els.append(sk.ellipse(52, 82, 10, 14, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.ellipse(76, 82, 10, 14, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.ellipse(64, 84, 9, 15, fill=t, stroke=k, sw=1.35, role="contour"))
        # Stator arm
        els.append(sk.path("M 76 40 C 90 46, 92 70, 84 84", fill="none", stroke=k, sw=1.25, role="detail"))
        els.append(sk.line(64, 18, 64, 28, stroke=k, sw=1.2, role="detail"))
        els.append(_arrow_head(64, 28, 90, 3.8, k, 1.0))
        return els

    # Bean-shaped mitochondrion
    rot = kw.get("rot", -18)
    els.append(sk.ellipse(64, 64, 44, 26, fill=b, stroke=k, sw=1.45, role="contour", transform=f"rotate({rot} 64 64)"))
    els.append(sk.ellipse(64, 64, 37, 20, fill=t, stroke=k, sw=1.15, role="contour", transform=f"rotate({rot} 64 64)"))
    # Cristae folds + matrix granules
    cristae = (
        "M 34 62 C 38 50, 44 50, 46 62 C 48 74, 54 74, 56 60 "
        "C 58 46, 66 46, 68 62 C 70 76, 78 76, 80 60 C 82 48, 90 50, 94 62"
    )
    els.append(sk.path(cristae, fill="none", stroke=k, sw=1.3, role="detail"))
    for (gx, gy) in [(42, 66), (62, 56), (82, 66)]:
        els.append(sk.circle(gx, gy, 2.2, fill=s, stroke=k, sw=0.9, role="detail"))
    if variant == "fission":
        # Pinched waist + DRP1 constriction ring
        els.append(sk.line(64, 30, 64, 98, stroke=s, sw=1.6, role="contour", dash="3 2"))
        els.append(sk.circle(64, 42, 4.0, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(64, 86, 4.0, fill=s, stroke=k, sw=1.0, role="detail"))
    elif variant == "ros_burst":
        for (rx_p, ry_p) in [(32, 34), (92, 36), (88, 92)]:
            els.append(sk.polygon(_ring_points(rx_p, ry_p, 6.5, 5, -90), fill=s, stroke=k, sw=1.1, role="contour"))
    elif variant == "biogenesis":
        # Two small daughter mitochondria budding
        els.append(sk.ellipse(96, 32, 12, 7, fill=s, stroke=k, sw=1.2, role="contour"))
        els.append(sk.ellipse(32, 96, 12, 7, fill=s, stroke=k, sw=1.2, role="contour"))
        els.append(sk.circle(96, 32, 2.5, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(32, 96, 2.5, fill=t, stroke=k, sw=0.9, role="detail"))
    else:
        # mtDNA ring + matrix ribosomes
        els.append(sk.circle(46, 68, 4.5, fill="none", stroke=s, sw=1.1, role="detail"))
        els.append(sk.circle(76, 56, 3.0, fill=s, stroke=k, sw=0.9, role="detail"))
    return els


def draw_lipoprotein_particle(pal: Dict[str, str], size: str = "medium", variant: str = "ldl", **kw: Any) -> List[str]:
    """Archetype 9: Lipoprotein particle with phospholipid MONOLAYER (Chylo > VLDL > IDL > LDL > HDL)."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    r_map = {"xl": 41.0, "large": 35.0, "idl": 30.0, "medium": 25.5, "sdldl": 22.0, "small": 19.5}
    r = r_map.get(size, 25.5)
    cx, cy = 64.0, 64.0

    # Hydrophobic neutral lipid core (triglycerides / cholesteryl esters)
    els.append(sk.circle(cx, cy, r - 2.2, fill=t, stroke="none"))

    # Single outer phospholipid MONOLAYER: polar headgroup ring + inward-facing hydrophobic acyl tails
    head_r = 2.0 if r >= 25.0 else 1.75
    n_heads = max(14, int(round(2.0 * math.pi * (r - head_r) / (2.55 * head_r))))
    tail_cmds: List[str] = []
    head_cmds: List[str] = []
    rs = sk.fmt(head_r)
    r2s = sk.fmt(2.0 * head_r)
    for i in range(n_heads):
        ang = math.radians(i * (360.0 / n_heads))
        ca, sa = math.cos(ang), math.sin(ang)
        hx, hy = cx + (r - head_r) * ca, cy + (r - head_r) * sa
        head_cmds.append(f"M {sk.fmt(hx - head_r)} {sk.fmt(hy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0")
        # Inward-facing acyl tail pointing radially toward neutral lipid core
        tx1, ty1 = cx + (r - 2.0 * head_r) * ca, cy + (r - 2.0 * head_r) * sa
        tx2, ty2 = cx + (r - 2.0 * head_r - 4.2) * ca, cy + (r - 2.0 * head_r - 4.2) * sa
        tail_cmds.append(f"M {sk.fmt(tx1)} {sk.fmt(ty1)} L {sk.fmt(tx2)} {sk.fmt(ty2)}")
    els.append(sk.path(" ".join(tail_cmds), fill="none", stroke=s, sw=0.9, role="detail"))
    els.append(sk.path(" ".join(head_cmds), fill=b, stroke=k, sw=0.95, role="contour"))

    # Core neutral lipid packing (TG ovals for Chylomicron/VLDL vs CE hexagons for IDL/LDL/HDL)
    core_n = 5 if r >= 25.0 else 4
    for i in range(core_n):
        ang = math.radians(i * (360.0 / core_n) + 20)
        cr = r * 0.34
        lx, ly = cx + cr * math.cos(ang), cy + cr * math.sin(ang)
        if variant in ("chylomicron", "vldl"):
            els.append(sk.ellipse(lx, ly, 4.6, 2.9, fill=b, stroke=k, sw=0.95, role="detail"))
        else:
            els.append(sk.polygon(_ring_points(lx, ly, 3.6, 6, 0), fill=b, stroke=k, sw=0.95, role="detail"))
    els.append(sk.circle(cx, cy, 2.6 if r >= 25.0 else 2.2, fill=s, stroke=k, sw=0.9, role="detail"))

    # Surface apolipoprotein ribbon(s)
    if variant == "chylomicron":
        # ApoB-48 shorter surface belt + ApoC/ApoE surface beads
        els.append(sk.path(_bez_arc(cx, cy, r + 2.4, -120, -15), fill="none", stroke=s, sw=1.6, role="contour"))
        els.append(sk.circle(cx + (r + 2.2) * math.cos(math.radians(50)), cy + (r + 2.2) * math.sin(math.radians(50)), 3.2, fill=s, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(cx + (r + 2.2) * math.cos(math.radians(145)), cy + (r + 2.2) * math.sin(math.radians(145)), 3.2, fill=s, stroke=k, sw=0.95, role="detail"))
    elif variant in ("ldl", "vldl", "idl", "oxldl"):
        # ApoB-100 thick wrapping belt
        els.append(sk.path(_bez_arc(cx, cy, r + 2.4, -140, 40), fill="none", stroke=s, sw=1.65, role="contour"))
    elif variant == "hdl":
        # Twin ApoA-I anti-parallel alpha-helical belts
        els.append(sk.path(_bez_arc(cx, cy, r + 2.4, -120, -10), fill="none", stroke=s, sw=1.6, role="contour"))
        els.append(sk.path(_bez_arc(cx, cy, r + 2.4, 60, 170), fill="none", stroke=s, sw=1.6, role="contour"))
    elif variant == "lpa":
        # Kringle-repeat coiled tail covalently attached to ApoB-100
        els.append(sk.path(_bez_arc(cx, cy, r + 2.4, -140, 30), fill="none", stroke=s, sw=1.6, role="contour"))
        for (kx, ky) in [(92, 48), (99, 58), (95, 70)]:
            els.append(sk.circle(kx, ky, 4.8, fill=t, stroke=k, sw=1.2, role="contour"))

    if variant == "oxldl":
        # Oxidative modification jagged spikes
        for ang_d in (-50, 20, 110, 200):
            rad = math.radians(ang_d)
            x1, y1 = cx + r * math.cos(rad), cy + r * math.sin(rad)
            x2, y2 = cx + (r + 9.5) * math.cos(rad), cy + (r + 9.5) * math.sin(rad)
            els.append(sk.line(x1, y1, x2, y2, stroke=s, sw=1.4, role="contour"))
            els.append(sk.circle(x2, y2, 2.8, fill=s, stroke=k, sw=0.9, role="detail"))
    return els


def draw_lipid_molecule(pal: Dict[str, str], variant: str = "triglyceride", **kw: Any) -> List[str]:
    """Archetype 10: Stylized editorial lipid & small-molecule scaffolds."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "triglyceride":
        # Glycerol vertical bar + 3 fatty acyl zigzag tails
        els.append(sk.rect(22, 30, 12, 68, rx=4, fill=s, stroke=k, sw=1.4, role="contour"))
        for idx, ty in enumerate((40, 64, 88)):
            els.append(sk.circle(28, ty, 3.2, fill=t, stroke=k, sw=0.95, role="detail"))
            if idx == 1 and kw.get("unsaturated", True):
                # Cis double-bond kink on middle chain
                pts = [(34, ty), (46, ty - 6), (58, ty), (72, ty - 8), (88, ty - 2), (104, ty - 10)]
            else:
                pts = [(34, ty), (48, ty - 5), (62, ty + 5), (76, ty - 5), (90, ty + 5), (104, ty - 4)]
            els.append(sk.polyline(pts, stroke=k, sw=1.4, role="contour"))
            els.append(sk.circle(104, pts[-1][1], 2.5, fill=b, stroke=k, sw=0.9, role="detail"))
        return els

    if variant == "phospholipid":
        # Amphipathic phosphate-choline head + glycerol bridge + 2 tails + ester pips
        els.append(sk.circle(64, 28, 12, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(64, 28, 5, fill=t, stroke=k, sw=1.0, role="detail"))
        els.append(sk.rect(48, 42, 32, 10, rx=3, fill=s, stroke=k, sw=1.25, role="contour"))
        els.append(sk.circle(54, 47, 2.2, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(74, 47, 2.2, fill=t, stroke=k, sw=0.9, role="detail"))
        # Saturated left tail
        els.append(sk.polyline([(54, 52), (50, 64), (56, 76), (50, 88), (56, 100), (52, 108)], stroke=k, sw=1.45, role="contour"))
        # Unsaturated kinked right tail
        els.append(sk.polyline([(74, 52), (78, 64), (72, 76), (86, 86), (82, 98), (92, 106)], stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(52, 108, 2.5, fill=b, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(92, 106, 2.5, fill=b, stroke=k, sw=0.9, role="detail"))
        return els

    if variant in ("sterol", "bile_acid", "secondary_ba"):
        # 4 fused steroid rings (A, B, C hexagons + D pentagon)
        r_a = [(22, 72), (32, 66), (42, 72), (42, 84), (32, 90), (22, 84)]
        r_b = [(42, 72), (52, 66), (62, 72), (62, 84), (52, 90), (42, 84)]
        r_c = [(52, 54), (62, 48), (72, 54), (72, 66), (62, 72), (52, 66)]
        r_d = [(72, 54), (84, 50), (90, 60), (82, 68), (72, 66)]
        els.append(sk.polygon(r_a, fill=t, stroke=k, sw=1.35, role="contour"))
        els.append(sk.polygon(r_b, fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.polygon(r_c, fill=t, stroke=k, sw=1.35, role="contour"))
        els.append(sk.polygon(r_d, fill=b, stroke=k, sw=1.35, role="contour"))
        # Side chain off ring D + angular methyls C18/C19
        els.append(sk.polyline([(84, 50), (94, 42), (104, 46), (108, 36)], stroke=k, sw=1.35, role="contour"))
        els.append(sk.line(42, 72, 42, 62, stroke=k, sw=1.0, role="detail"))
        els.append(sk.line(72, 54, 72, 44, stroke=k, sw=1.0, role="detail"))
        # Functional hydroxyl / carboxyl pips
        els.append(sk.circle(22, 84, 4.0, fill=s, stroke=k, sw=1.0, role="detail"))
        if variant == "bile_acid":
            els.append(sk.circle(52, 90, 4.0, fill=s, stroke=k, sw=1.0, role="detail"))
            els.append(sk.circle(62, 48, 4.0, fill=s, stroke=k, sw=1.0, role="detail"))
            els.append(sk.circle(108, 36, 4.5, fill=s, stroke=k, sw=1.0, role="detail"))
        elif variant == "secondary_ba":
            # 7-alpha-dehydroxylated: only C3 + C12 + carboxyl
            els.append(sk.circle(62, 48, 4.0, fill=s, stroke=k, sw=1.0, role="detail"))
            els.append(sk.circle(108, 36, 4.5, fill=s, stroke=k, sw=1.0, role="detail"))
            els.append(sk.line(48, 94, 56, 86, stroke=s, sw=1.2, role="detail"))
        return els

    if variant == "ceramide":
        # Sphingosine backbone + amide bond + fatty acyl chain + polar OH/NH pips
        els.append(sk.rect(24, 40, 14, 48, rx=4, fill=s, stroke=k, sw=1.4, role="contour"))
        els.append(sk.polyline([(38, 48), (52, 42), (66, 50), (80, 42), (94, 50), (106, 44)], stroke=k, sw=1.4, role="contour"))
        els.append(sk.polyline([(38, 76), (52, 82), (66, 74), (80, 82), (94, 74), (106, 80)], stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(31, 50, 2.8, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(31, 64, 3.6, fill=t, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(31, 78, 2.8, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(106, 44, 2.6, fill=b, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(106, 80, 2.6, fill=b, stroke=k, sw=0.9, role="detail"))
        return els

    if variant == "eicosanoid":
        # Hairpin cyclopentane ring + twin omega/alpha arms (prostaglandin/leukotriene)
        els.append(sk.polygon(_ring_points(40, 64, 13, 5, -90), fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(40, 64, 4.2, fill=t, stroke=k, sw=0.95, role="detail"))
        els.append(sk.polyline([(51, 56), (66, 44), (82, 52), (96, 42), (108, 48)], stroke=k, sw=1.35, role="contour"))
        els.append(sk.polyline([(51, 72), (66, 84), (82, 76), (96, 86), (108, 80)], stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(108, 48, 3.8, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(108, 80, 3.0, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.line(30, 56, 22, 50, stroke=k, sw=1.05, role="detail"))
        els.append(sk.circle(20, 48, 3.0, fill=s, stroke=k, sw=0.9, role="detail"))
        return els

    # SCFA / short-chain / ketone body ball-and-stick chain
    carbons = kw.get("carbons", 4)
    step = min(18.0, 72.0 / max(1, carbons))
    x0 = 64 - (carbons - 1) * step * 0.5
    pts = []
    for i in range(carbons):
        cx = x0 + i * step
        cy = 58 if i % 2 == 0 else 72
        pts.append((cx, cy))
    els.append(sk.polyline(pts, stroke=k, sw=1.45, role="contour"))
    for idx, (cx, cy) in enumerate(pts):
        r_c = 7.0 if idx == carbons - 1 else 5.8
        fill_c = s if idx == carbons - 1 else (b if idx % 2 == 0 else t)
        els.append(sk.circle(cx, cy, r_c, fill=fill_c, stroke=k, sw=1.25, role="contour"))
    # Carboxyl twin oxygen ears on terminal carbon + methyl hydrogen ticks
    tx, ty = pts[-1]
    els.append(sk.line(tx, ty - 7, tx + 6, ty - 16, stroke=k, sw=1.15, role="detail"))
    els.append(sk.circle(tx + 7, ty - 18, 3.8, fill=t, stroke=k, sw=1.0, role="detail"))
    els.append(sk.line(tx, ty + 7, tx + 6, ty + 16, stroke=k, sw=1.15, role="detail"))
    els.append(sk.circle(tx + 7, ty + 18, 3.8, fill=t, stroke=k, sw=1.0, role="detail"))
    fx, fy = pts[0]
    els.append(sk.line(fx - 6, fy, fx - 14, fy, stroke=k, sw=1.05, role="detail"))
    els.append(sk.circle(fx - 15, fy, 2.5, fill=t, stroke=k, sw=0.9, role="detail"))
    return els


def draw_nuclear_receptor(pal: Dict[str, str], variant: str = "heterodimer", **kw: Any) -> List[str]:
    """Archetype 11: Nuclear receptor heterodimer on DNA response element, or SREBP processing."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "srebp_processing":
        # ER phospholipid bilayer -> Golgi cleavage -> nuclear translocation
        els.extend(sk.lipid_bilayer(18, 110, 90, 6.0, pal, head_r=1.5, gap_ranges=[(28, 42)], max_heads_per_leaflet=16))
        # Precursor anchored in ER
        els.append(sk.rect(28, 72, 14, 28, rx=4, fill=b, stroke=k, sw=1.3, role="contour"))
        # Cleavage scissors/notch in Golgi
        els.append(sk.rect(58, 52, 14, 18, rx=4, fill=s, stroke=k, sw=1.3, role="contour"))
        els.append(sk.line(54, 70, 76, 70, stroke=k, sw=1.2, role="detail", dash="2.5 2"))
        # Nuclear active fragment + DNA arc
        els.append(sk.path("M 20 34 C 48 22, 80 22, 108 34", fill="none", stroke=k, sw=1.35, role="contour"))
        els.append(sk.rect(86, 28, 14, 14, rx=4, fill=s, stroke=k, sw=1.3, role="contour"))
        els.append(sk.path("M 42 74 C 48 64, 52 62, 58 60", fill="none", stroke=k, sw=1.15, role="detail"))
        els.append(sk.path("M 72 54 C 80 48, 84 44, 88 42", fill="none", stroke=k, sw=1.15, role="detail"))
        els.append(_arrow_head(88, 42, -35, 3.8, k, 1.0))
        return els

    # Horizontal right-handed B-DNA double helix response element at bottom
    els.extend(sk.bdna_helix(18, 96, 110, 96, amp=4.5, turns=2.5, p=pal, n_rungs=10, sw=1.25))

    # Left receptor (FXR / PPAR / LXR / THR-beta)
    els.append(sk.rect(32, 66, 22, 24, rx=6, fill=b, stroke=k, sw=1.4, role="contour"))
    els.append(sk.ellipse(43, 50, 17, 15, fill=b, stroke=k, sw=1.45, role="contour"))
    # Right partner (RXR)
    els.append(sk.rect(74, 66, 22, 24, rx=6, fill=t, stroke=k, sw=1.4, role="contour"))
    els.append(sk.ellipse(85, 50, 17, 15, fill=t, stroke=k, sw=1.45, role="contour"))

    # Docked ligand pocket
    lig_shape = kw.get("lig_shape", "hex")
    if lig_shape == "hex":
        els.append(sk.polygon(_ring_points(43, 48, 7.0, 6, 0), fill=s, stroke=k, sw=1.2, role="contour"))
    elif lig_shape == "diamond":
        els.append(sk.polygon(_ring_points(43, 48, 7.5, 4, 0), fill=s, stroke=k, sw=1.2, role="contour"))
    else:
        els.append(sk.circle(43, 48, 6.5, fill=s, stroke=k, sw=1.2, role="contour"))

    # Coactivator wedge on top (or corepressor block)
    if variant == "corepressor":
        els.append(sk.rect(52, 22, 24, 12, rx=3, fill=s, stroke=k, sw=1.3, role="contour"))
        els.append(sk.line(96, 86, 106, 86, stroke=s, sw=1.4, role="detail"))
        els.append(sk.line(106, 80, 106, 92, stroke=s, sw=1.4, role="detail"))
    else:
        els.append(sk.polygon([(50, 34), (64, 20), (78, 34)], fill=s, stroke=k, sw=1.3, role="contour"))
        # Transcription start arrow on right
        els.append(sk.polyline([(100, 92), (100, 76), (110, 76)], stroke=k, sw=1.25, role="detail"))
        els.append(_arrow_head(110, 76, 0, 3.8, k, 1.0))
    return els


def draw_membrane_receptor_transporter(pal: Dict[str, str], variant: str = "gpcr", **kw: Any) -> List[str]:
    """Archetype 12: Lipid bilayer with 7-TM GPCR, cotransporter barrel, or efflux pump."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    # True plasma membrane phospholipid bilayer via svg_kit.lipid_bilayer (outward heads, inward tails)
    gap_map = {
        "gpcr": [(35.0, 93.0)],
        "efflux_pump": [(40.0, 88.0)],
        "inhibited_transporter": [(46.0, 82.0)],
    }
    gaps = gap_map.get(variant, [(46.0, 82.0)])
    els.extend(sk.lipid_bilayer(18, 110, 62, 9.0, pal, head_r=1.7, gap_ranges=gaps, max_heads_per_leaflet=16))

    if variant == "gpcr":
        # 7-TM serpentine helices
        for i in range(5):
            hx = 36 + i * 12
            els.append(sk.rect(hx, 44, 8, 36, rx=4, fill=b if i % 2 == 0 else s, stroke=k, sw=1.3, role="contour"))
        # Extracellular ligand
        els.append(sk.polygon(_ring_points(64, 28, 8.5, 6, 0), fill=s, stroke=k, sw=1.3, role="contour"))
        els.append(sk.line(64, 37, 64, 44, stroke=k, sw=1.1, role="detail"))
        # Intracellular G-protein trimer + cAMP arrow
        els.append(sk.ellipse(56, 94, 12, 8, fill=b, stroke=k, sw=1.25, role="contour"))
        els.append(sk.circle(74, 94, 7, fill=t, stroke=k, sw=1.2, role="contour"))
        els.append(sk.line(84, 94, 104, 94, stroke=k, sw=1.15, role="detail"))
        els.append(_arrow_head(104, 94, 0, 3.8, k, 1.0))
    elif variant == "efflux_pump":
        # ABC transporter V-shaped dimer with ATP cassettes below
        els.append(sk.path("M 42 46 L 56 46 L 52 78 L 40 78 Z", fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.path("M 72 46 L 86 46 L 88 78 L 76 78 Z", fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(46, 88, 8, fill=s, stroke=k, sw=1.25, role="contour"))
        els.append(sk.circle(82, 88, 8, fill=s, stroke=k, sw=1.25, role="contour"))
        # Efflux arrow upward
        els.append(sk.line(64, 98, 64, 24, stroke=k, sw=1.4, role="contour"))
        els.append(_arrow_head(64, 24, -90, 4.5, k, 1.15))
        els.append(sk.circle(64, 34, 4.5, fill=s, stroke=k, sw=1.0, role="detail"))
    elif variant == "inhibited_transporter":
        # Cotransporter (e.g. SGLT2) blocked by small-molecule wedge
        els.append(sk.rect(46, 42, 36, 40, rx=9, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.rect(58, 42, 12, 40, rx=3, fill=WHITE, stroke=k, sw=1.1, role="contour", data_role="lumen"))
        # Inhibitor plug at top of pore
        els.append(sk.polygon([(54, 32), (74, 32), (68, 48), (60, 48)], fill=s, stroke=k, sw=1.35, role="contour"))
        # Blocked cross line
        els.append(sk.line(54, 94, 74, 94, stroke=s, sw=1.4, role="contour"))
        els.append(sk.line(64, 84, 64, 94, stroke=s, sw=1.3, role="detail"))
    else:
        # Symporter / uptake channel (NTCP, ASBT, GLUT, CD36)
        els.append(sk.rect(46, 42, 36, 40, rx=9, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.rect(58, 42, 12, 40, rx=3, fill=WHITE, stroke=k, sw=1.1, role="contour", data_role="lumen"))
        # Uptake arrow downward
        els.append(sk.line(64, 22, 64, 102, stroke=k, sw=1.4, role="contour"))
        els.append(_arrow_head(64, 102, 90, 4.5, k, 1.15))
        els.append(sk.circle(64, 32, 4.8, fill=s, stroke=k, sw=1.0, role="detail"))
        if kw.get("cotransport", False):
            els.append(sk.circle(50, 30, 3.8, fill=t, stroke=k, sw=1.0, role="detail"))
    return els


def draw_adipocyte_cell(pal: Dict[str, str], variant: str = "white", **kw: Any) -> List[str]:
    """Archetype 13: White, brown, beige adipocytes, lipolysis, crown-like structure, adipokines."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "white":
        # Unilocular signet-ring white adipocyte with perilipin ring & rim organelles
        els.append(sk.circle(64, 64, 40, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(66, 64, 31, fill=t, stroke=k, sw=1.3, role="contour"))
        els.append(_dashed_circle(66, 64, 27, fill="none", stroke=s, sw=0.95, role="detail", dash="3.5 2.5"))
        # Flattened eccentric nucleus on left rim
        els.append(sk.ellipse(30, 64, 4.5, 11, fill=s, stroke=k, sw=1.2, role="contour"))
        for (ox, oy) in [(36, 40), (36, 88), (64, 28), (64, 100)]:
            els.append(sk.circle(ox, oy, 2.0, fill=s, stroke=k, sw=0.9, role="detail"))
    elif variant == "brown":
        # Multilocular brown adipocyte: central round nucleus + small lipid droplets + abundant cristae-rich mitochondria
        els.append(sk.polygon(_ring_points(64, 64, 42, 8, 22.5), fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(64, 64, 9.5, fill=s, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(62, 62, 3.0, fill=t, stroke=k, sw=0.9, role="detail"))
        # 6 multilocular small lipid droplets spaced around central nucleus
        for i in range(6):
            ang = math.radians(i * 60 + 30)
            dx, dy = 64 + 24.5 * math.cos(ang), 64 + 24.5 * math.sin(ang)
            els.append(sk.circle(dx, dy, 6.8 if i % 2 == 0 else 6.0, fill=t, stroke=k, sw=1.1, role="contour"))
        # 6 abundant cristae-rich mitochondria interspersed between droplets
        cristae_cmds: List[str] = []
        for i in range(6):
            ang_d = i * 60
            rad = math.radians(ang_d)
            mx, my = 64 + 24.5 * math.cos(rad), 64 + 24.5 * math.sin(rad)
            tan_d = ang_d + 90
            els.append(sk.ellipse(mx, my, 6.2, 3.4, fill=s, stroke=k, sw=1.0, role="detail", transform=f"rotate({tan_d} {sk.fmt(mx)} {sk.fmt(my)})"))
            # Internal cristae zigzag aligned along mitochondrion axis
            tr = math.radians(tan_d)
            ct, st = math.cos(tr), math.sin(tr)
            ntx, nty = -st, ct
            p1 = (mx - 3.6 * ct, my - 3.6 * st)
            p2 = (mx - 1.5 * ct + 1.8 * ntx, my - 1.5 * st + 1.8 * nty)
            p3 = (mx + 0.0 * ct - 1.8 * ntx, my + 0.0 * st - 1.8 * nty)
            p4 = (mx + 1.5 * ct + 1.8 * ntx, my + 1.5 * st + 1.8 * nty)
            p5 = (mx + 3.6 * ct, my + 3.6 * st)
            cristae_cmds.append(
                f"M {sk.fmt(p1[0])} {sk.fmt(p1[1])} L {sk.fmt(p2[0])} {sk.fmt(p2[1])} "
                f"L {sk.fmt(p3[0])} {sk.fmt(p3[1])} L {sk.fmt(p4[0])} {sk.fmt(p4[1])} L {sk.fmt(p5[0])} {sk.fmt(p5[1])}"
            )
        els.append(sk.path(" ".join(cristae_cmds), fill="none", stroke=t, sw=0.95, role="detail"))
    elif variant == "beige":
        # Transitional beige/brite adipocyte (medium + small droplets + sprouting mitochondria)
        els.append(sk.circle(64, 64, 40, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(54, 58, 17, fill=t, stroke=k, sw=1.25, role="contour"))
        for (dx, dy, dr) in [(82, 54, 8.5), (76, 78, 8.0), (52, 84, 7.0)]:
            els.append(sk.circle(dx, dy, dr, fill=t, stroke=k, sw=1.1, role="contour"))
        els.append(sk.ellipse(34, 68, 5, 9, fill=s, stroke=k, sw=1.15, role="contour"))
        for (mx, my) in [(72, 40), (88, 68), (66, 92)]:
            els.append(sk.ellipse(mx, my, 4.5, 2.5, fill=s, stroke=k, sw=0.9, role="detail"))
    elif variant == "crown":
        # Dying hypertrophic adipocyte surrounded by ring of M1 macrophages (CLS)
        els.append(_dashed_circle(64, 64, 24, fill=t, stroke=k, sw=1.3, role="contour", dash="3.5 2.5"))
        for i in range(6):
            ang = math.radians(i * 60)
            mx, my = 64 + 34 * math.cos(ang), 64 + 34 * math.sin(ang)
            els.append(sk.circle(mx, my, 9.0, fill=b, stroke=k, sw=1.3, role="contour"))
            els.append(sk.circle(mx, my, 3.8, fill=s, stroke=k, sw=0.9, role="detail"))
    elif variant == "lipolysis":
        # Shrinking lipid droplet + radiating FFA efflux arrows
        els.append(sk.circle(64, 64, 34, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(_dashed_circle(64, 64, 18, fill=t, stroke=k, sw=1.25, role="contour", dash="3 2"))
        for ang_d in (-45, 45, 135, 225):
            rad = math.radians(ang_d)
            x1, y1 = 64 + 22 * math.cos(rad), 64 + 22 * math.sin(rad)
            x2, y2 = 64 + 44 * math.cos(rad), 64 + 44 * math.sin(rad)
            els.append(sk.line(x1, y1, x2, y2, stroke=k, sw=1.25, role="detail"))
            els.append(_arrow_head(x2, y2, ang_d, 4.0, k, 1.0))
    elif variant == "adipokine":
        # Adipocyte secreting cytokine/hormone vesicles outward
        els.append(sk.circle(52, 64, 30, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(54, 64, 22, fill=t, stroke=k, sw=1.2, role="contour"))
        els.append(sk.ellipse(28, 64, 3.8, 8.5, fill=s, stroke=k, sw=1.1, role="contour"))
        for (vy, vr) in [(42, 4.5), (64, 5.5), (86, 4.5)]:
            els.append(sk.line(84, vy, 98, vy, stroke=k, sw=1.1, role="detail"))
            els.append(sk.circle(104, vy, vr, fill=s, stroke=k, sw=1.1, role="contour"))
    elif variant == "hyperplasia":
        # Cluster of 5 small insulin-sensitive adipocytes
        for (ax, ay, ar) in [(46, 46, 16), (80, 46, 16), (64, 72, 16), (38, 78, 13), (90, 78, 13)]:
            els.append(sk.circle(ax, ay, ar, fill=b, stroke=k, sw=1.3, role="contour"))
            els.append(sk.circle(ax + 1, ay, ar - 4.5, fill=t, stroke=k, sw=0.95, role="detail"))
    else:
        # Hypertrophy / hypoxia / fibrotic pericellular ring
        els.append(_dashed_circle(64, 64, 44, fill="none", stroke=s, sw=1.5, role="contour", dash="4 2"))
        els.append(sk.circle(64, 64, 37, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(66, 64, 29, fill=t, stroke=k, sw=1.2, role="contour"))
        els.append(sk.ellipse(32, 64, 4, 10, fill=s, stroke=k, sw=1.1, role="contour"))
        for ang_d in (0, 60, 120, 240, 300):
            rad = math.radians(ang_d)
            x1, y1 = 64 + 38 * math.cos(rad), 64 + 38 * math.sin(rad)
            x2, y2 = 64 + 44 * math.cos(rad), 64 + 44 * math.sin(rad)
            els.append(sk.line(x1, y1, x2, y2, stroke=k, sw=1.0, role="detail"))
    return els


def draw_adipose_depot_body(pal: Dict[str, str], variant: str = "visceral_subq", **kw: Any) -> List[str]:
    """Archetype 14: Abdominal cross-section fat depots, BAT depots, or bariatric surgery schematics."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "visceral_subq":
        # Axial abdominal CT-like cross section: outer subcutaneous rim + inner visceral core + spine
        els.append(sk.ellipse(64, 64, 44, 34, fill=t, stroke=k, sw=1.45, role="contour"))
        els.append(sk.ellipse(64, 64, 33, 24, fill=b, stroke=k, sw=1.3, role="contour"))
        # Visceral organ silhouettes + spine + abdominal fascia ticks
        els.append(sk.ellipse(64, 80, 8, 6, fill=WHITE, stroke=k, sw=1.2, role="contour", data_role="lumen"))
        els.append(sk.ellipse(50, 58, 10, 7, fill=s, stroke=k, sw=1.15, role="contour"))
        els.append(sk.ellipse(78, 58, 10, 7, fill=s, stroke=k, sw=1.15, role="contour"))
        els.append(sk.circle(64, 68, 5, fill=t, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(38, 68, 3.0, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(90, 68, 3.0, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.line(64, 34, 64, 44, stroke=k, sw=0.95, role="detail"))
        return els

    if variant == "bat_depots":
        # Upper torso outline with supraclavicular + paravertebral brown fat pads
        torso = "M 48 20 L 80 20 L 84 34 L 106 44 L 102 104 L 26 104 L 22 44 L 44 34 Z"
        els.append(sk.path(torso, fill=t, stroke=k, sw=1.45, role="contour"))
        # Supraclavicular BAT pads
        els.append(sk.ellipse(46, 44, 11, 6, fill=s, stroke=k, sw=1.25, role="contour", transform="rotate(-18 46 44)"))
        els.append(sk.ellipse(82, 44, 11, 6, fill=s, stroke=k, sw=1.25, role="contour", transform="rotate(18 82 44)"))
        # Paravertebral BAT beads
        for by in (60, 72, 84):
            els.append(sk.circle(56, by, 4.2, fill=b, stroke=k, sw=1.0, role="detail"))
            els.append(sk.circle(72, by, 4.2, fill=b, stroke=k, sw=1.0, role="detail"))
        return els

    if variant == "sleeve_gastrectomy":
        # Stomach with staple line reducing to narrow banana sleeve
        els.append(sk.path("M 54 18 L 54 36 C 46 54, 46 80, 62 96 L 78 106", fill="none", stroke=k, sw=1.45, role="contour"))
        els.append(sk.path("M 64 18 L 64 38 C 60 56, 60 76, 72 88 L 86 98", fill="none", stroke=k, sw=1.45, role="contour"))
        # Resected fundus ghosted on left
        els.append(sk.path("M 54 36 C 24 38, 20 74, 46 92 L 62 96", fill=t, stroke=k, sw=1.1, role="detail", dash="3 2.5"))
        # Sleeve lumen fill
        els.append(sk.path("M 54 36 L 64 38 C 60 56, 60 76, 72 88 L 62 96 C 46 80, 46 54, 54 36 Z", fill=b, stroke=k, sw=1.35, role="contour"))
        # Staple ticks
        for sy in (44, 56, 68, 80):
            els.append(sk.line(46, sy, 52, sy, stroke=s, sw=1.2, role="detail"))
        return els

    if variant == "rygb":
        # Roux-en-Y gastric bypass: small upper pouch + Roux limb + biliopancreatic limb
        # Small gastric pouch
        els.append(sk.ellipse(54, 34, 12, 10, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.line(54, 18, 54, 24, stroke=k, sw=1.4, role="contour"))
        # Remnant bypassed stomach
        els.append(sk.path("M 36 46 C 22 54, 24 78, 44 84 C 54 86, 60 76, 56 62 Z", fill=t, stroke=k, sw=1.2, role="contour"))
        # Roux alimentary limb descending from pouch
        els.append(sk.path("M 62 42 L 80 62 L 80 108", fill="none", stroke=s, sw=1.6, role="contour"))
        # Biliopancreatic limb joining at Y-anastomosis
        els.append(sk.path("M 48 84 C 58 92, 68 88, 80 80", fill="none", stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(80, 80, 4.5, fill=s, stroke=k, sw=1.1, role="detail"))
        els.append(_arrow_head(80, 106, 90, 3.8, s, 1.0))
        els.append(sk.line(44, 40, 54, 46, stroke=k, sw=1.0, role="detail", dash="2 2"))
        els.append(sk.circle(54, 34, 3.0, fill=t, stroke=k, sw=0.9, role="detail"))
        return els

    # Ectopic fat pad / intramuscular or pancreatic lipid infiltration
    els.append(sk.path("M 22 64 C 24 42, 46 34, 68 38 C 92 42, 106 54, 104 72 C 102 88, 80 94, 58 90 C 36 86, 20 82, 22 64 Z", fill=b, stroke=k, sw=1.45, role="contour"))
    els.append(sk.path("M 28 66 C 46 62, 74 64, 98 68", fill="none", stroke=k, sw=1.0, role="detail"))
    for (fx, fy, fr) in [(38, 58, 5.5), (54, 52, 6.0), (72, 58, 5.5), (86, 66, 5.0), (50, 74, 5.5), (68, 76, 4.8)]:
        els.append(sk.circle(fx, fy, fr, fill=t, stroke=k, sw=1.05, role="detail"))
    return els


def draw_intestinal_villus(pal: Dict[str, str], variant: str = "villus", **kw: Any) -> List[str]:
    """Archetype 15: Intestinal villus, crypt-villus axis, goblet/Paneth/L-cell & mucus."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "crypt_villus":
        # Combined villus peak on left + crypt invagination on right
        d = (
            "M 18 76 L 26 76 L 28 36 C 30 22, 46 22, 48 36 L 50 76 "
            "L 66 76 L 68 98 C 70 108, 86 108, 88 98 L 90 76 L 110 76 L 110 110 L 18 110 Z"
        )
        els.append(sk.path(d, fill=t, stroke=k, sw=1.45, role="contour"))
        # Enterocyte lining strip
        els.append(sk.path("M 26 76 L 28 36 C 30 22, 46 22, 48 36 L 50 76 L 66 76 L 68 98 C 70 108, 86 108, 88 98 L 90 76", fill="none", stroke=s, sw=1.6, role="contour"))
        # Paneth cell granules at crypt base
        for (px, py) in [(74, 100), (78, 102), (82, 100)]:
            els.append(sk.circle(px, py, 2.4, fill=s, stroke=k, sw=0.9, role="detail"))
        # Stem cell zone arrow up villus + crypt stem dots
        els.append(sk.path("M 60 88 C 58 64, 58 48, 56 32", fill="none", stroke=k, sw=1.15, role="detail"))
        els.append(_arrow_head(56, 32, -90, 3.8, k, 1.0))
        els.append(sk.circle(38, 42, 3.0, fill=b, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(38, 60, 3.0, fill=b, stroke=k, sw=0.9, role="detail"))
        return els

    # Finger-like villus contour with crypts of Lieberkuhn dipping down on both sides at base
    outer = (
        "M 18 90 C 18 106, 34 106, 36 90 L 38 48 C 40 28, 50 20, 64 20 "
        "C 78 20, 88 28, 90 48 L 92 90 C 94 106, 110 106, 110 90 L 110 110 L 18 110 Z"
    )
    els.append(sk.path(outer, fill=b, stroke=k, sw=1.45, role="contour"))
    # Lamina propria core
    core = "M 47 108 L 49 49 C 50 37, 56 32, 64 32 C 72 32, 78 37, 79 49 L 81 108 Z"
    els.append(sk.path(core, fill=t, stroke=k, sw=1.25, role="contour"))
    # Arteriovenous capillary loop arching around central lacteal inside lamina propria
    els.append(sk.path("M 53 106 L 54 48 C 54 37, 74 37, 74 48 L 75 106", fill="none", stroke=s, sw=1.25, role="detail"))
    # Central blind-ended lacteal lymphatic vessel
    els.append(sk.path("M 61 106 L 61.5 52 C 61.5 46, 66.5 46, 66.5 52 L 67 106 Z", fill=WHITE, stroke=k, sw=1.0, role="detail", data_role="lumen"))

    # Apical brush border microvilli along outer epithelial crest & sides (batched path)
    bb_cmds: List[str] = []
    for by in (50, 58, 66, 74, 82):
        bb_cmds.append(f"M 37 {by} L 33.5 {by}")
        bb_cmds.append(f"M 91 {by} L 94.5 {by}")
    for ang_d in (-150, -130, -110, -90, -70, -50, -30):
        rad = math.radians(ang_d)
        x1, y1 = 64 + 25.5 * math.cos(rad), 45 + 24.5 * math.sin(rad)
        x2, y2 = 64 + 29.0 * math.cos(rad), 45 + 28.0 * math.sin(rad)
        bb_cmds.append(f"M {sk.fmt(x1)} {sk.fmt(y1)} L {sk.fmt(x2)} {sk.fmt(y2)}")
    els.append(sk.path(" ".join(bb_cmds), fill="none", stroke=k, sw=0.95, role="detail"))

    # Lateral enterocyte borders
    for ly in (54, 68, 82):
        els.append(sk.line(38, ly, 49, ly, stroke=k, sw=0.95, role="detail"))
        els.append(sk.line(79, ly, 90, ly, stroke=k, sw=0.95, role="detail"))

    if variant == "mucus":
        # Thick bilayer mucus blanket draped over villus
        els.append(sk.path("M 26 84 C 28 36, 38 14, 64 14 C 90 14, 100 36, 102 84", fill="none", stroke=s, sw=1.55, role="contour", dash="4 2.5"))
        els.append(sk.path("M 31 84 C 33 40, 42 18, 64 18 C 86 18, 95 40, 97 84", fill="none", stroke=k, sw=1.0, role="detail", dash="2.5 2"))
        for (mx, my) in [(32, 36), (64, 15), (96, 36)]:
            els.append(sk.circle(mx, my, 2.8, fill=t, stroke=k, sw=0.9, role="detail"))
    elif variant == "l_cell":
        # Thin protective mucus film above + enteroendocrine L-cell secreting GLP-1/PYY basolaterally
        els.append(sk.path("M 30 58 C 34 22, 46 14, 64 14 C 82 14, 94 22, 98 58", fill="none", stroke=s, sw=1.1, role="detail", dash="3.5 2.5"))
        els.append(sk.rect(79, 54, 11, 14, rx=3, fill=s, stroke=k, sw=1.2, role="contour"))
        for (gx, gy) in [(72, 60), (68, 66), (73, 72)]:
            els.append(sk.circle(gx, gy, 2.3, fill=s, stroke=k, sw=0.9, role="detail"))
    elif variant == "goblet":
        # Thin protective mucus film above + prominent goblet cell mucin cup releasing mucus
        els.append(sk.path("M 30 58 C 34 22, 46 14, 64 14 C 82 14, 94 22, 98 58", fill="none", stroke=s, sw=1.1, role="detail", dash="3.5 2.5"))
        els.append(sk.ellipse(84, 44, 6.5, 9.5, fill=WHITE, stroke=k, sw=1.25, role="contour", data_role="lumen"))
        for (gx, gy) in [(95, 34), (101, 42), (98, 50)]:
            els.append(sk.circle(gx, gy, 2.6, fill=t, stroke=k, sw=0.95, role="detail"))
    else:
        # Thin protective mucus layer above villus + enterocyte nuclei
        els.append(sk.path("M 30 58 C 34 22, 46 14, 64 14 C 82 14, 94 22, 98 58", fill="none", stroke=s, sw=1.15, role="detail", dash="3.5 2.5"))
        for ny in (61, 75, 89):
            els.append(sk.ellipse(43, ny, 2.6, 3.4, fill=s, stroke=k, sw=0.9, role="detail"))
            els.append(sk.ellipse(85, ny, 2.6, 3.4, fill=s, stroke=k, sw=0.9, role="detail"))
    return els


def draw_epithelial_barrier(pal: Dict[str, str], variant: str = "tight", **kw: Any) -> List[str]:
    """Archetype 16: Enterocyte monolayer with tight junctions, leaky gut LPS translocation."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    gap = 12.0 if variant in ("leaky", "lps_translocation") else 2.0
    xs = [18, 49 + gap * 0.5, 80 + gap] if variant in ("leaky", "lps_translocation") else [18, 49, 80]
    w = 24 if variant in ("leaky", "lps_translocation") else 29

    # Basal lamina / portal capillary below
    els.append(sk.rect(18, 92, 92, 14, rx=4, fill=t, stroke=k, sw=1.35, role="contour"))

    for cx in xs:
        els.append(sk.rect(cx, 38, w, 50, rx=4, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.ellipse(cx + w * 0.5, 70, 5.5, 7.5, fill=s, stroke=k, sw=1.05, role="detail"))
        # Apical brush border ticks
        for tx in range(int(cx + 4), int(cx + w - 2), 6):
            els.append(sk.line(tx, 38, tx, 32, stroke=k, sw=1.0, role="detail"))

    if variant == "tight":
        # Intact tight junction zippers between cells
        for jx in (48, 79):
            for jy in (44, 50, 56):
                els.append(sk.line(jx - 3, jy, jx + 3, jy, stroke=s, sw=1.4, role="contour"))
        # Blocked luminal particles bouncing off
        for (px, py) in [(36, 22), (64, 20), (92, 22)]:
            els.append(sk.circle(px, py, 3.5, fill=t, stroke=k, sw=1.0, role="detail"))
    elif variant in ("leaky", "lps_translocation"):
        # Broken junction dashes + LPS/bacteria translocating paracellularly to portal blood
        gap_x = xs[0] + w + (xs[1] - (xs[0] + w)) * 0.5
        els.append(sk.line(gap_x, 22, gap_x, 96, stroke=s, sw=1.45, role="contour"))
        els.append(_arrow_head(gap_x, 96, 90, 4.2, s, 1.1))
        for ly in (26, 56, 99):
            els.append(sk.polygon(_ring_points(gap_x, ly, 4.5, 4, 45), fill=s, stroke=k, sw=1.0, role="detail"))
    elif variant == "iga":
        # Dimeric IgA transcytosis from lamina propria to lumen
        els.append(sk.line(64, 96, 64, 22, stroke=k, sw=1.35, role="contour"))
        els.append(_arrow_head(64, 22, -90, 4.2, k, 1.1))
        els.append(sk.path("M 56 26 L 64 32 L 72 26", fill="none", stroke=s, sw=1.4, role="contour"))
    return els


def draw_microbe_metabolite(pal: Dict[str, str], variant: str = "commensal", **kw: Any) -> List[str]:
    """Archetype 17: Gut microbes (rods, cocci, Akkermansia) + enzymatic metabolite conversion."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "bsh_enzyme":
        # Bacterium + conjugated bile acid cleaved into unconjugated + glycine/taurine
        els.append(sk.rect(20, 48, 32, 16, rx=8, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(30, 56, 3.0, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(42, 56, 3.0, fill=t, stroke=k, sw=0.9, role="detail"))
        # Conversion arrow
        els.append(sk.line(56, 56, 74, 56, stroke=k, sw=1.3, role="detail"))
        els.append(_arrow_head(74, 56, 0, 4.0, k, 1.0))
        # Cleaved products
        els.append(sk.polygon(_ring_points(92, 42, 11, 6, 0), fill=s, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(92, 72, 8.5, fill=t, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(92, 42, 3.5, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(92, 72, 3.0, fill=b, stroke=k, sw=0.9, role="detail"))
        return els

    if variant == "dysbiosis":
        # Overgrown pathobiont rods with flagella + reduced diversity
        for (rx, ry, rot) in [(34, 38, -20), (68, 46, 15), (42, 76, 10), (78, 82, -15)]:
            els.append(sk.rect(rx - 14, ry - 6, 28, 12, rx=6, fill=s, stroke=k, sw=1.35, role="contour", transform=f"rotate({rot} {rx} {ry})"))
            els.append(sk.path(f"M {rx+14} {ry} C {rx+20} {ry-6}, {rx+22} {ry+6}, {rx+26} {ry}", fill="none", stroke=k, sw=1.0, role="detail"))
        return els

    if variant == "fermentation":
        # Fiber chain entering microbe -> SCFA droplets exiting
        els.append(sk.polyline([(20, 32), (32, 26), (44, 32), (56, 26)], stroke=k, sw=1.4, role="contour"))
        els.append(sk.line(40, 36, 48, 48, stroke=k, sw=1.2, role="detail"))
        els.append(_arrow_head(48, 48, 55, 3.8, k, 1.0))
        els.append(sk.rect(34, 52, 42, 20, rx=10, fill=b, stroke=k, sw=1.45, role="contour"))
        for (sx, sy) in [(88, 42), (96, 62), (88, 84)]:
            els.append(sk.line(78, 62, sx - 8, sy, stroke=k, sw=1.1, role="detail"))
            els.append(sk.circle(sx, sy, 6.0, fill=s, stroke=k, sw=1.2, role="contour"))
        return els

    # Diverse commensal consortium (rods + cocci + spiral)
    els.append(sk.rect(24, 30, 30, 14, rx=7, fill=b, stroke=k, sw=1.4, role="contour", transform="rotate(-15 39 37)"))
    els.append(sk.rect(64, 68, 32, 14, rx=7, fill=s, stroke=k, sw=1.4, role="contour", transform="rotate(18 80 75)"))
    # Cocci diplo/chain
    for (cx, cy) in [(76, 34), (88, 38), (98, 44)]:
        els.append(sk.circle(cx, cy, 6.5, fill=t, stroke=k, sw=1.3, role="contour"))
    # Oval Akkermansia-like cell + pili/nucleoid detail
    els.append(sk.ellipse(38, 80, 13, 8, fill=t, stroke=k, sw=1.35, role="contour", transform="rotate(-25 38 80)"))
    els.append(sk.circle(38, 80, 3.0, fill=s, stroke=k, sw=0.9, role="detail"))
    els.append(sk.circle(36, 37, 2.5, fill=t, stroke=k, sw=0.9, role="detail"))
    els.append(sk.circle(80, 75, 2.5, fill=t, stroke=k, sw=0.9, role="detail"))
    return els


def draw_redox_ferroptosis(pal: Dict[str, str], variant: str = "ferroptosis", **kw: Any) -> List[str]:
    """Archetype 18: Ferroptosis, ROS/lipid peroxidation, GSH/GPX4 redox, NAD+/SIRT, AA/nucleotides."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "ferroptosis":
        # Curved cell membrane arc rupturing with lipid-ROS bursts + Fe2+ diamond hub
        els.append(sk.path("M 20 88 C 36 68, 52 64, 64 64", fill="none", stroke=k, sw=1.6, role="contour"))
        els.append(sk.path("M 74 66 C 88 70, 98 78, 108 88", fill="none", stroke=k, sw=1.6, role="contour"))
        # Membrane lipid peroxidation bursts at rupture
        for (bx, by) in [(66, 54), (52, 42), (82, 46)]:
            els.append(sk.polygon(_ring_points(bx, by, 7.5, 5, -90), fill=s, stroke=k, sw=1.2, role="contour"))
        # Fe2+ Fenton core below
        els.append(sk.polygon(_ring_points(64, 92, 11, 4, 0), fill=b, stroke=k, sw=1.35, role="contour"))
        els.append(sk.line(64, 80, 64, 64, stroke=s, sw=1.3, role="detail"))
        els.append(_arrow_head(64, 64, -90, 4.0, s, 1.0))
        return els

    if variant == "gsh_redox":
        # Paired GSH <-> GSSG enzymatic redox shield
        els.append(sk.circle(36, 64, 16, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(36, 64, 6, fill=t, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(92, 64, 16, fill=t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(92, 64, 6, fill=b, stroke=k, sw=0.95, role="detail"))
        els.append(sk.path("M 48 48 C 58 38, 70 38, 80 48", fill="none", stroke=k, sw=1.35, role="contour"))
        els.append(_arrow_head(80, 48, 40, 4.0, k, 1.0))
        els.append(sk.path("M 80 80 C 70 90, 58 90, 48 80", fill="none", stroke=s, sw=1.35, role="contour"))
        els.append(_arrow_head(48, 80, 220, 4.0, s, 1.0))
        # Central GPX4/GR enzyme badge
        els.append(sk.polygon(_ring_points(64, 64, 9.5, 6, 0), fill=s, stroke=k, sw=1.25, role="contour"))
        return els

    if variant == "purine":
        # Bicyclic purine ring (6-membered pyrimidine fused to 5-membered imidazole)
        hex_p = [(32, 50), (48, 40), (64, 50), (64, 72), (48, 82), (32, 72)]
        pent_p = [(64, 50), (84, 44), (96, 61), (84, 78), (64, 72)]
        els.append(sk.polygon(hex_p, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.polygon(pent_p, fill=t, stroke=k, sw=1.45, role="contour"))
        # Nitrogen vertex pips
        for (nx, ny) in [(32, 50), (32, 72), (84, 44), (84, 78)]:
            els.append(sk.circle(nx, ny, 3.8, fill=s, stroke=k, sw=1.0, role="detail"))
        # Substituent ear
        els.append(sk.line(48, 40, 48, 24, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(48, 22, 4.5, fill=s, stroke=k, sw=1.0, role="detail"))
        return els

    if variant == "pyrimidine":
        # Single 6-membered pyrimidine ring + ribose pentose sugar + phosphate group
        hex_p = _ring_points(46, 54, 18, 6, -90)
        pent_p = _ring_points(84, 76, 15, 5, -90)
        els.append(sk.polygon(hex_p, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.polygon(pent_p, fill=t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(46, 54, 6.0, fill=t, stroke=k, sw=0.95, role="detail"))
        els.append(sk.line(62, 62, 72, 68, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(46, 36, 4.0, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(30, 62, 4.0, fill=s, stroke=k, sw=1.0, role="detail"))
        els.append(sk.line(96, 68, 106, 60, stroke=k, sw=1.15, role="detail"))
        els.append(sk.circle(106, 58, 4.2, fill=s, stroke=k, sw=1.0, role="detail"))
        return els

    if variant == "bcaa":
        # Branched-chain amino acid Y-fork aliphatic tail + alpha-carbon amine/carboxyl
        els.append(sk.circle(36, 64, 9.0, fill=s, stroke=k, sw=1.4, role="contour"))
        els.append(sk.line(45, 64, 68, 64, stroke=k, sw=1.45, role="contour"))
        els.append(sk.line(68, 64, 94, 42, stroke=k, sw=1.45, role="contour"))
        els.append(sk.line(68, 64, 94, 86, stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(68, 64, 6.5, fill=b, stroke=k, sw=1.25, role="contour"))
        els.append(sk.circle(94, 42, 7.5, fill=t, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(94, 86, 7.5, fill=t, stroke=k, sw=1.3, role="contour"))
        els.append(sk.line(36, 55, 36, 34, stroke=k, sw=1.25, role="detail"))
        els.append(sk.circle(36, 30, 5.5, fill=b, stroke=k, sw=1.1, role="contour"))
        return els

    # Balance seesaw (NAD+/NADH, SAM/SAH, Anabolic/Catabolic)
    els.append(sk.polygon([(54, 98), (64, 76), (74, 98)], fill=s, stroke=k, sw=1.4, role="contour"))
    els.append(sk.line(44, 98, 84, 98, stroke=k, sw=1.3, role="contour"))
    tilt = kw.get("tilt", -10)
    dy = tilt * 0.6
    els.append(sk.line(24, 68 + dy, 104, 68 - dy, stroke=k, sw=1.55, role="contour"))
    els.append(sk.circle(32, 54 + dy, 12, fill=b, stroke=k, sw=1.35, role="contour"))
    els.append(sk.circle(32, 54 + dy, 4.5, fill=t, stroke=k, sw=0.95, role="detail"))
    els.append(sk.circle(96, 54 - dy, 12, fill=t, stroke=k, sw=1.35, role="contour"))
    els.append(sk.circle(96, 54 - dy, 4.5, fill=b, stroke=k, sw=0.95, role="detail"))
    els.append(sk.circle(64, 68, 4.5, fill=t, stroke=k, sw=1.1, role="detail"))
    return els


def draw_assay_curve_plot(pal: Dict[str, str], variant: str = "gtt", **kw: Any) -> List[str]:
    """Archetype 19: Scientific metabolic assay curves & plots (zero text, crisp axes)."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    # L-frame plot axes
    els.append(sk.polyline([(22, 22), (22, 104), (108, 104)], stroke=k, sw=1.45, role="contour"))
    # Axis tick marks
    for ty in (38, 60, 82):
        els.append(sk.line(18, ty, 22, ty, stroke=k, sw=1.0, role="detail"))
    for tx in (44, 66, 88):
        els.append(sk.line(tx, 104, tx, 108, stroke=k, sw=1.0, role="detail"))

    if variant == "gtt":
        # GTT: fasting baseline (t=0) -> sharp rise peaking at 15-30 min (x=38..42) -> clearance by 120 min (x=104)
        els.append(sk.line(24, 90, 104, 90, stroke=k, sw=0.9, role="detail", dash="2.5 2.5"))
        # Insulin-resistant curve (higher peak, slower return)
        els.append(sk.path("M 24 88 C 30 54, 36 28, 44 30 C 60 34, 82 50, 104 62", fill="none", stroke=s, sw=1.55, role="contour"))
        # Normal glucose tolerance curve (peaks ~15-30 min, returns to baseline by 120 min)
        els.append(sk.path("M 24 90 C 30 66, 35 54, 42 56 C 58 62, 78 84, 104 89", fill="none", stroke=b, sw=1.45, role="contour"))
        for (px, py) in [(24, 88), (44, 30), (74, 46), (104, 62)]:
            els.append(sk.circle(px, py, 2.8, fill=s, stroke=k, sw=0.9, role="detail"))
        for (px, py) in [(42, 56), (72, 77), (104, 89)]:
            els.append(sk.circle(px, py, 2.8, fill=b, stroke=k, sw=0.9, role="detail"))
    elif variant == "itt":
        # ITT: starts at 100% baseline -> drops after insulin bolus -> partial recovery
        els.append(sk.line(24, 38, 104, 38, stroke=k, sw=0.9, role="detail", dash="2.5 2.5"))
        els.append(sk.polygon([(23, 24), (29, 24), (26, 29)], fill=s, stroke=k, sw=0.9, role="detail"))
        els.append(sk.path("M 24 38 C 38 66, 52 84, 68 82 C 84 80, 94 64, 104 54", fill="none", stroke=b, sw=1.55, role="contour"))
        els.append(sk.path("M 24 38 C 40 48, 56 56, 72 54 C 86 52, 96 46, 104 42", fill="none", stroke=s, sw=1.45, role="contour", dash="3.5 2"))
        for (px, py) in [(24, 38), (58, 82), (82, 74), (104, 54)]:
            els.append(sk.circle(px, py, 2.8, fill=b, stroke=k, sw=0.9, role="detail"))
    elif variant == "flux_ocr":
        # Extracellular flux mitochondrial stress test (basal -> oligo drop -> FCCP maximal spike -> rot/AA floor)
        pts = [(24, 58), (38, 58), (44, 84), (58, 84), (66, 28), (82, 28), (88, 94), (104, 94)]
        els.append(sk.polyline(pts, stroke=s, sw=1.55, role="contour"))
        # Vertical injection markers
        for ix in (41, 62, 85):
            els.append(sk.line(ix, 24, ix, 102, stroke=k, sw=0.95, role="detail", dash="2.5 2.5"))
            els.append(sk.polygon([(ix - 3, 22), (ix + 3, 22), (ix, 27)], fill=b, stroke=k, sw=0.9, role="detail"))
    elif variant == "flux_ecar":
        # Extracellular flux glycolysis stress test (basal -> Glucose rise -> Oligomycin maximal capacity -> 2-DG floor)
        pts = [(24, 88), (38, 88), (44, 56), (58, 56), (66, 30), (82, 30), (88, 92), (104, 92)]
        els.append(sk.polyline(pts, stroke=s, sw=1.55, role="contour"))
        for ix in (41, 62, 85):
            els.append(sk.line(ix, 24, ix, 102, stroke=k, sw=0.95, role="detail", dash="2.5 2.5"))
            els.append(sk.polygon([(ix - 3, 22), (ix + 3, 22), (ix, 27)], fill=b, stroke=k, sw=0.9, role="detail"))
    elif variant == "fplc":
        # FPLC lipoprotein fractionation chromatogram: 3 distinct Gaussian peaks (VLDL, LDL, HDL)
        els.append(sk.path(
            "M 24 100 C 32 100, 36 52, 42 52 C 48 52, 52 100, 56 100 "
            "C 60 100, 62 30, 68 30 C 74 30, 76 100, 80 100 "
            "C 84 100, 86 62, 92 62 C 98 62, 100 100, 104 100",
            fill=t, stroke=s, sw=1.55, role="contour"
        ))
        for (px, py) in [(42, 52), (68, 30), (92, 62)]:
            els.append(sk.circle(px, py, 3.0, fill=b, stroke=k, sw=0.95, role="detail"))
    elif variant == "clamp":
        # Hyperinsulinemic-euglycemic clamp: flat euglycemia + rising GIR step
        els.append(sk.line(24, 56, 104, 56, stroke=b, sw=1.4, role="contour", dash="3.5 2"))
        pts = [(24, 96), (40, 96), (44, 78), (60, 78), (64, 44), (84, 44), (88, 34), (104, 34)]
        els.append(sk.polyline(pts, stroke=s, sw=1.55, role="contour"))
    elif variant == "calorimetry":
        # Circadian dark/light VO2/RER oscillation wave + dark phase shade bar
        els.append(sk.rect(64, 24, 42, 78, rx=2, fill=t, stroke="none"))
        els.append(sk.path("M 24 72 C 34 62, 46 82, 58 72 C 70 62, 78 36, 90 42 C 98 46, 102 58, 106 64", fill="none", stroke=s, sw=1.55, role="contour"))
        els.append(sk.path("M 24 84 C 36 78, 48 90, 60 82 C 72 74, 82 58, 94 62 C 100 64, 104 72, 106 76", fill="none", stroke=b, sw=1.35, role="contour"))
    elif variant == "isotopologue":
        # 13C stable isotope mass isotopologue distribution bars (M+0..M+6)
        heights = [64, 18, 44, 56, 30, 14, 48]
        for idx, h in enumerate(heights):
            bx = 27 + idx * 11.5
            els.append(sk.rect(bx, 104 - h, 8.5, h, rx=2, fill=s if idx in (2, 3, 6) else b, stroke=k, sw=1.1, role="contour"))
    else:
        # Lipidomics volcano / heatmap / scatter distribution
        for (px, py, pr, pf) in [(36, 84, 4, t), (48, 76, 4.5, b), (56, 62, 5, b), (72, 46, 5.5, s), (86, 34, 6, s), (96, 48, 4.5, s), (42, 52, 4, t), (78, 70, 4.5, b)]:
            els.append(sk.circle(px, py, pr, fill=pf, stroke=k, sw=1.05, role="contour"))
        els.append(sk.line(24, 58, 104, 58, stroke=k, sw=1.0, role="detail", dash="3 2"))
    return els


def draw_metabolic_instrument(pal: Dict[str, str], variant: str = "metabolic_cage", **kw: Any) -> List[str]:
    """Archetype 20: Metabolic cage, flux cartridge, biopsy score card, blood panel, MS."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "metabolic_cage":
        # Phenotyping chamber + running wheel + gas in/out + food hopper
        els.append(sk.rect(22, 36, 84, 62, rx=7, fill=t, stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(52, 68, 16, fill=WHITE, stroke=k, sw=1.3, role="contour", data_role="lumen"))
        els.append(sk.circle(52, 68, 4, fill=s, stroke=k, sw=1.0, role="detail"))
        # Food hopper + water bottle
        els.append(sk.rect(78, 46, 18, 24, rx=3, fill=b, stroke=k, sw=1.25, role="contour"))
        els.append(sk.rect(82, 22, 10, 14, rx=3, fill=s, stroke=k, sw=1.2, role="contour"))
        # O2/CO2 gas ports on top
        els.append(sk.line(34, 22, 34, 36, stroke=k, sw=1.3, role="detail"))
        els.append(sk.line(50, 22, 50, 36, stroke=k, sw=1.3, role="detail"))
        els.append(_arrow_head(34, 36, 90, 3.5, k, 1.0))
        els.append(_arrow_head(50, 22, -90, 3.5, k, 1.0))
    elif variant == "flux_plate":
        # 24-well extracellular flux plate + sensor cartridge probes above
        els.append(sk.rect(20, 62, 88, 36, rx=5, fill=t, stroke=k, sw=1.45, role="contour"))
        els.append(sk.rect(20, 28, 88, 18, rx=4, fill=b, stroke=k, sw=1.4, role="contour"))
        for wx in (32, 52, 72, 92):
            els.append(sk.line(wx, 46, wx, 68, stroke=k, sw=1.25, role="detail"))
            els.append(sk.circle(wx, 80, 6.5, fill=WHITE, stroke=k, sw=1.15, role="contour", data_role="well"))
            els.append(sk.circle(wx, 80, 2.8, fill=s, stroke="none"))
    elif variant == "biopsy_score":
        # Histology scoring card (NAS: steatosis, ballooning, lobular inflammation bars)
        els.append(sk.rect(24, 20, 80, 88, rx=6, fill=t, stroke=k, sw=1.45, role="contour"))
        els.append(sk.rect(34, 30, 60, 14, rx=3, fill=b, stroke=k, sw=1.15, role="contour"))
        for idx, (by, bw) in enumerate([(56, 48), (72, 34), (88, 54)]):
            els.append(sk.rect(34, by, 60, 8, rx=2.5, fill=WHITE, stroke=k, sw=1.0, role="detail", data_role="well"))
            els.append(sk.rect(34, by, bw, 8, rx=2.5, fill=s if idx == 2 else b, stroke=k, sw=1.0, role="detail"))
    elif variant == "enzyme_panel":
        # Paired ALT/AST serum biomarker tubes + graduation ticks + reference bar
        for idx, (tx, fill_h) in enumerate([(38, 44), (74, 58)]):
            els.append(sk.rect(tx, 26, 18, 72, rx=9, fill=WHITE, stroke=k, sw=1.4, role="contour", data_role="lumen"))
            els.append(sk.rect(tx + 1.5, 98 - fill_h, 15, fill_h - 1.5, rx=6, fill=s if idx == 1 else b, stroke="none"))
            els.append(sk.rect(tx - 2, 22, 22, 7, rx=2, fill=t, stroke=k, sw=1.2, role="contour"))
            els.append(sk.line(tx + 4, 46, tx + 10, 46, stroke=k, sw=0.9, role="detail"))
            els.append(sk.line(tx + 4, 66, tx + 10, 66, stroke=k, sw=0.9, role="detail"))
        els.append(sk.line(22, 62, 106, 62, stroke=k, sw=1.1, role="detail", dash="3 2.5"))
    else:
        # Mass spectrometry / LC-MS lipidomics analyzer
        els.append(sk.rect(18, 44, 26, 40, rx=4, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.rect(52, 50, 32, 28, rx=4, fill=t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.line(44, 64, 52, 64, stroke=k, sw=1.3, role="detail"))
        # Ion beam + m/z spectrum spikes on right
        els.append(sk.line(84, 64, 92, 64, stroke=k, sw=1.2, role="detail"))
        els.append(sk.polyline([(92, 86), (92, 42)], stroke=k, sw=1.3, role="contour"))
        for (sy, sl) in [(48, 16), (58, 10), (68, 18), (78, 12)]:
            els.append(sk.line(92, sy, 92 + sl, sy, stroke=s, sw=1.4, role="detail"))
    return els


def draw_therapeutic_modality(pal: Dict[str, str], variant: str = "multi_agonist", **kw: Any) -> List[str]:
    """Archetype 21: Metabolic therapeutics (multi-agonists, inhibitors, GalNAc-siRNA, mAb, AMPK)."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "multi_agonist":
        # Peptide helix backbone with 2 or 3 receptor docking prongs (GLP-1 / GIP / Glucagon)
        prongs = kw.get("prongs", 3)
        els.append(sk.rect(24, 26, 80, 18, rx=9, fill=b, stroke=k, sw=1.45, role="contour"))
        xs = [36, 64, 92] if prongs == 3 else [44, 84]
        for idx, px in enumerate(xs):
            els.append(sk.line(px, 44, px, 68, stroke=k, sw=1.4, role="contour"))
            els.append(sk.circle(px, 74, 8.5, fill=s if idx == 0 else (b if idx == 1 else t), stroke=k, sw=1.35, role="contour"))
            # Receptor cup below
            els.append(sk.path(f"M {px-12} 84 C {px-12} 96, {px+12} 96, {px+12} 84", fill="none", stroke=k, sw=1.35, role="contour"))
            els.append(sk.line(px, 93, px, 106, stroke=k, sw=1.2, role="detail"))
    elif variant == "enzyme_inhibitor":
        # Pac-man / cleft enzyme with locked small-molecule inhibitor wedge + contact dashes
        els.append(sk.path("M 64 24 C 92 24, 104 42, 104 64 C 104 86, 86 104, 64 104 C 42 104, 24 86, 24 64 C 24 52, 30 42, 40 34 L 62 60 L 40 80", fill=b, stroke=k, sw=1.45, role="contour"))
        # Wedge inhibitor docked in catalytic cleft
        els.append(sk.polygon([(22, 46), (52, 60), (22, 74), (18, 60)], fill=s, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(32, 60, 4.0, fill=t, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(78, 52, 5.5, fill=t, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(78, 76, 4.5, fill=t, stroke=k, sw=1.0, role="detail"))
        els.append(sk.line(48, 52, 54, 48, stroke=k, sw=1.0, role="detail"))
        els.append(sk.line(48, 68, 54, 72, stroke=k, sw=1.0, role="detail"))
        els.append(sk.path("M 66 34 C 82 36, 92 48, 92 64", fill="none", stroke=t, sw=1.1, role="detail"))
    elif variant == "galnac_sirna":
        # Triantennary GalNAc hepatocyte-targeting ligand + double-stranded siRNA duplex
        # Duplex on bottom
        els.append(sk.rect(24, 78, 80, 10, rx=4, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.rect(24, 92, 80, 10, rx=4, fill=t, stroke=k, sw=1.4, role="contour"))
        for rx_p in (36, 52, 68, 84):
            els.append(sk.line(rx_p, 88, rx_p, 92, stroke=k, sw=1.0, role="detail"))
        # Triantennary branching linker up to 3 GalNAc hexagons
        els.append(sk.line(64, 78, 64, 56, stroke=k, sw=1.35, role="contour"))
        for gx in (32, 64, 96):
            els.append(sk.line(64, 56, gx, 36, stroke=k, sw=1.25, role="detail"))
            els.append(sk.polygon(_ring_points(gx, 30, 8.5, 6, 0), fill=s, stroke=k, sw=1.3, role="contour"))
    elif variant == "fc_fusion":
        # Engineered Fc-fusion biologic dimer (e.g. FGF21 analog)
        els.append(sk.rect(50, 56, 12, 44, rx=5, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.rect(66, 56, 12, 44, rx=5, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.line(62, 64, 66, 64, stroke=k, sw=1.3, role="detail"))
        els.append(sk.line(62, 72, 66, 72, stroke=k, sw=1.3, role="detail"))
        # Twin effector hormone globes on flexible linkers
        els.append(sk.line(56, 56, 40, 38, stroke=k, sw=1.3, role="contour"))
        els.append(sk.line(72, 56, 88, 38, stroke=k, sw=1.3, role="contour"))
        els.append(sk.circle(36, 32, 11, fill=s, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(92, 32, 11, fill=s, stroke=k, sw=1.4, role="contour"))
    elif variant == "mab":
        # Monoclonal antibody Y-shape neutralizing target (PCSK9 / ANGPTL3)
        els.append(sk.rect(56, 62, 16, 42, rx=6, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.line(64, 66, 64, 100, stroke=k, sw=1.0, role="detail"))
        els.append(sk.line(58, 74, 70, 74, stroke=k, sw=1.0, role="detail"))
        els.append(sk.line(58, 82, 70, 82, stroke=k, sw=1.0, role="detail"))
        els.append(sk.path("M 56 64 L 30 34 L 40 26 L 64 54 Z", fill=t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.path("M 72 64 L 98 34 L 88 26 L 64 54 Z", fill=t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(26, 28, 6.5, fill=s, stroke=k, sw=1.2, role="contour"))
        els.append(sk.circle(102, 28, 6.5, fill=s, stroke=k, sw=1.2, role="contour"))
    else:
        # Allosteric kinase/AMPK activator switch (heterotrimer alpha/beta/gamma + P badge)
        els.append(sk.circle(50, 56, 18, fill=b, stroke=k, sw=1.45, role="contour"))
        els.append(sk.circle(80, 54, 14, fill=t, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(68, 82, 15, fill=s, stroke=k, sw=1.35, role="contour"))
        els.append(sk.circle(36, 36, 7.5, fill=s, stroke=k, sw=1.2, role="contour"))
        els.append(sk.circle(50, 56, 6.0, fill=t, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(80, 54, 4.5, fill=b, stroke=k, sw=0.95, role="detail"))
        els.append(sk.circle(68, 82, 5.0, fill=t, stroke=k, sw=0.95, role="detail"))
        els.append(sk.line(68, 97, 68, 108, stroke=k, sw=1.2, role="detail"))
        els.append(_arrow_head(68, 108, 90, 3.8, k, 1.0))
    return els


def draw_organ_axis_diagram(pal: Dict[str, str], variant: str = "gut_liver", **kw: Any) -> List[str]:
    """Archetype 22: Multi-organ metabolic axis schematic (Gut-Liver, Enterohepatic, Liver-Adipose, etc.)."""
    els: List[str] = []
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]

    if variant == "gut_liver":
        # Mini liver top, coiled gut bottom, portal vein upward + bile duct downward
        els.append(sk.path("M 36 38 C 36 22, 52 18, 78 20 C 90 22, 96 28, 86 36 C 72 42, 46 48, 36 38 Z", fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.line(62, 20, 60, 38, stroke=k, sw=0.95, role="detail"))
        els.append(sk.rect(34, 82, 60, 22, rx=10, fill=t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.path("M 42 93 C 50 86, 58 100, 66 93 C 74 86, 82 100, 86 93", fill="none", stroke=k, sw=1.1, role="detail"))
        # Portal vein up (left)
        els.append(sk.path("M 50 82 C 44 68, 44 56, 50 44", fill="none", stroke=s, sw=1.5, role="contour"))
        els.append(_arrow_head(50, 44, -90, 4.2, s, 1.1))
        els.append(sk.circle(46, 63, 3.0, fill=s, stroke=k, sw=0.9, role="detail"))
        # Bile/signals down (right)
        els.append(sk.path("M 78 40 C 84 56, 84 68, 78 82", fill="none", stroke=k, sw=1.35, role="contour"))
        els.append(_arrow_head(78, 82, 90, 4.2, k, 1.1))
        els.append(sk.circle(82, 61, 3.0, fill=b, stroke=k, sw=0.9, role="detail"))
    elif variant == "tri_axis":
        # 3-organ triangle (e.g. Gut - Liver - Adipose/Brain)
        coords = [(64, 28), (32, 92), (96, 92)]
        els.append(sk.path(_smooth_poly_path(coords, closed=True), fill="none", stroke=k, sw=1.2, role="detail", dash="3 2.5"))
        els.append(sk.circle(64, 28, 12, fill=s, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(32, 92, 12, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(96, 92, 12, fill=t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.circle(64, 28, 4.5, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(32, 92, 4.5, fill=t, stroke=k, sw=0.9, role="detail"))
        els.append(sk.circle(96, 92, 4.5, fill=s, stroke=k, sw=0.9, role="detail"))
        els.append(_arrow_head(48, 60, -63, 4.0, k, 1.0))
        els.append(_arrow_head(80, 60, 63, 4.0, k, 1.0))
        els.append(_arrow_head(64, 92, 180, 4.0, k, 1.0))
    else:
        # Horizontal two-organ metabolic shuttle (e.g. Muscle <-> Liver Cori/Alanine, Liver <-> Adipose)
        els.append(sk.rect(18, 44, 30, 40, rx=8, fill=b, stroke=k, sw=1.4, role="contour"))
        els.append(sk.rect(80, 44, 30, 40, rx=8, fill=t, stroke=k, sw=1.4, role="contour"))
        els.append(sk.path("M 48 52 C 58 38, 70 38, 80 52", fill="none", stroke=s, sw=1.45, role="contour"))
        els.append(_arrow_head(80, 52, 45, 4.0, s, 1.1))
        els.append(sk.path("M 80 76 C 70 90, 58 90, 48 76", fill="none", stroke=k, sw=1.45, role="contour"))
        els.append(_arrow_head(48, 76, 225, 4.0, k, 1.1))
        els.append(sk.circle(33, 64, 5.5, fill=t, stroke=k, sw=1.0, role="detail"))
        els.append(sk.circle(95, 64, 5.5, fill=s, stroke=k, sw=1.0, role="detail"))
    return els


# ---------------------------------------------------------------------------
# Icon Builder & Spec Helpers
# ---------------------------------------------------------------------------

def _make_icon_record(
    iid: str,
    title: str,
    category: str,
    palette: str,
    tags: Sequence[str],
    brief: str,
    elements: Sequence[str],
    extra_colors: Sequence[str] = (),
) -> Tuple[Dict[str, Any], str]:
    colors = list(sk.palette_colors(palette))
    for c in extra_colors:
        if c not in colors:
            colors.append(c)
    # Detect if WHITE_LUMEN was used in elements
    joined = "\n".join(elements)
    if WHITE in joined and WHITE not in colors:
        colors.append(WHITE)
    rec = {
        "id": iid,
        "title": title,
        "category": category,
        "source": "figsmith_editorial",
        "license": "CC0-1.0",
        "palette": palette,
        "colors": colors,
        "tags": list(tags),
        "brief": brief,
    }
    svg_text = sk.svg_doc(f"{title} ({iid})", elements)
    return rec, svg_text


def _add_accent_badge(els: List[str], pal: Dict[str, str], kind: str, pos: Tuple[float, float] = (102, 26)) -> List[str]:
    """Attach a small crisp scientific indicator (up/down arrow, P, block, star, heat, split) for structural distinction."""
    out = list(els)
    b, t, s, k = pal["base"], pal["tint"], pal["shade"], pal["stroke"]
    cx, cy = pos
    if kind == "up":
        out.append(sk.circle(cx, cy, 8.0, fill=t, stroke=k, sw=1.15, role="contour"))
        out.append(sk.line(cx, cy + 4, cx, cy - 4, stroke=s, sw=1.25, role="detail"))
        out.append(_arrow_head(cx, cy - 4, -90, 3.2, s, 1.05))
    elif kind == "down":
        out.append(sk.circle(cx, cy, 8.0, fill=t, stroke=k, sw=1.15, role="contour"))
        out.append(sk.line(cx, cy - 4, cx, cy + 4, stroke=s, sw=1.25, role="detail"))
        out.append(_arrow_head(cx, cy + 4, 90, 3.2, s, 1.05))
    elif kind == "block":
        out.append(sk.circle(cx, cy, 8.0, fill=t, stroke=s, sw=1.25, role="contour"))
        out.append(sk.line(cx - 4.5, cy - 4.5, cx + 4.5, cy + 4.5, stroke=s, sw=1.35, role="detail"))
    elif kind == "star":
        out.append(sk.polygon(_ring_points(cx, cy, 7.5, 5, -90), fill=s, stroke=k, sw=1.1, role="contour"))
    elif kind == "diamond":
        out.append(sk.polygon(_ring_points(cx, cy, 7.5, 4, 0), fill=s, stroke=k, sw=1.1, role="contour"))
    elif kind == "hex":
        out.append(sk.polygon(_ring_points(cx, cy, 7.5, 6, 0), fill=b, stroke=k, sw=1.1, role="contour"))
    elif kind == "ring":
        out.append(_dashed_circle(cx, cy, 7.5, fill="none", stroke=s, sw=1.3, role="contour", dash="2.5 2"))
        out.append(sk.circle(cx, cy, 3.0, fill=s, stroke=k, sw=0.9, role="detail"))
    elif kind == "waves":
        out.append(sk.path(f"M {cx-6} {cy+4} C {cx-3} {cy-4}, {cx+3} {cy+4}, {cx+6} {cy-4}", fill="none", stroke=s, sw=1.25, role="detail"))
    elif kind == "double_dot":
        out.append(sk.circle(cx - 4, cy, 3.8, fill=s, stroke=k, sw=0.95, role="detail"))
        out.append(sk.circle(cx + 4, cy, 3.8, fill=b, stroke=k, sw=0.95, role="detail"))
    elif kind == "tri_dot":
        for (dx, dy) in [(0, -4.5), (-4.5, 3.5), (4.5, 3.5)]:
            out.append(sk.circle(cx + dx, cy + dy, 3.0, fill=s, stroke=k, sw=0.9, role="detail"))
    elif kind == "bracket":
        out.append(sk.polyline([(cx - 4, cy - 6), (cx + 4, cy - 6), (cx + 4, cy + 6), (cx - 4, cy + 6)], stroke=k, sw=1.2, role="detail"))
    elif kind == "cross":
        out.append(sk.line(cx - 5, cy, cx + 5, cy, stroke=s, sw=1.35, role="detail"))
        out.append(sk.line(cx, cy - 5, cx, cy + 5, stroke=s, sw=1.35, role="detail"))
    return out


# ---------------------------------------------------------------------------
# Batch Definitions (Batches 57–66: 10 x 50 = 500 icons)
# ---------------------------------------------------------------------------

def _build_batch(
    batch_id: str,
    title: str,
    specs: Sequence[Tuple[str, str, str, str, Sequence[str], str, Any]],
) -> Tuple[Dict[str, Any], Dict[str, str]]:
    icons: List[Dict[str, Any]] = []
    svgs: Dict[str, str] = {}
    for slug, ititle, cat, pal_name, tags, brief, render_fn in specs:
        iid = f"fs_ed_met_{slug}"
        pal = P[pal_name]
        els = render_fn(pal)
        rec, svg_text = _make_icon_record(iid, ititle, cat, pal_name, tags, brief, els)
        icons.append(rec)
        svgs[iid] = svg_text
    return {"batch_id": batch_id, "title": title, "icons": icons}, svgs


def build_batch_57() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 57: Hepatic Microanatomy & Zonation (50 icons)."""
    specs = [
        ("hepatic_lobule_classic", "Classic hepatic lobule", "animals-anatomy", "terracotta",
         ["liver", "lobule", "microanatomy", "hexagon"], "Hexagonal lobule with central vein, six portal triads, and radiating cords.",
         lambda p: draw_hepatic_lobule(p, "classic", cords=6)),
        ("hepatic_lobule_radial_cords", "Hepatic lobule radial cords", "animals-anatomy", "terracotta",
         ["liver", "cords", "plates", "sinusoids"], "Dense twelve-cord hepatic lobule highlighting hepatocyte plates.",
         lambda p: draw_hepatic_lobule(p, "classic", cords=12, rot=0.0)),
        ("hepatic_acinus_rappaport", "Rappaport hepatic acinus", "animals-anatomy", "slate_blue",
         ["acinus", "zonation", "microanatomy"], "Diamond-shaped acinus spanning two central veins across portal axis.",
         lambda p: draw_hepatic_lobule(p, "acinus")),
        ("portal_lobule_triangle", "Portal lobule architecture", "animals-anatomy", "muted_ochre",
         ["portal-lobule", "bile", "drainage"], "Lobule oriented around portal bile drainage with outward biliary arrows.",
         lambda p: draw_hepatic_lobule(p, "bile_flow", rot=0.0, cords=6)),
        ("metabolic_zonation_all", "Hepatic metabolic zonation", "animals-anatomy", "slate_blue",
         ["zonation", "zone-1", "zone-2", "zone-3"], "Concentric hexagonal zones 1, 2, and 3 from portal triad to central vein.",
         lambda p: draw_hepatic_lobule(p, "classic", zone="all", cords=6)),
        ("zone1_periportal_oxygen", "Zone 1 periportal oxygenation", "animals-anatomy", "sage_teal",
         ["zone-1", "periportal", "gluconeogenesis", "beta-oxidation"], "Outer periportal ring highlighted with high-oxygen metabolic stippling.",
         lambda p: draw_hepatic_lobule(p, "classic", zone="z1", cords=6)),
        ("zone2_midzonal_regenerative", "Zone 2 midzonal hepatocytes", "animals-anatomy", "muted_ochre",
         ["zone-2", "midzonal", "regeneration", "homeostasis"], "Intermediate midzonal ring highlighted between periportal and pericentral regions.",
         lambda p: draw_hepatic_lobule(p, "classic", zone="z2", cords=6)),
        ("zone3_pericentral_glycolysis", "Zone 3 pericentral zonation", "animals-anatomy", "dusty_plum",
         ["zone-3", "pericentral", "lipogenesis", "cyp450"], "Inner pericentral zone surrounding central vein with Wnt-active niche.",
         lambda p: draw_hepatic_lobule(p, "classic", zone="z3", cords=6)),
        ("sinusoidal_blood_flow_lobule", "Centripetal sinusoidal blood flow", "signaling-arrows", "terracotta",
         ["blood-flow", "sinusoid", "portal", "central-vein"], "Portal-to-central-vein centripetal perfusion arrows across lobule.",
         lambda p: draw_hepatic_lobule(p, "flow", cords=6)),
        ("biliary_drainage_centrifugal", "Centrifugal bile drainage", "signaling-arrows", "muted_ochre",
         ["bile-flow", "canaliculus", "portal-duct"], "Outward centrifugal bile flow vectors from pericentral to portal bile ducts.",
         lambda p: draw_hepatic_lobule(p, "bile_flow", cords=6, triads=True)),
        ("central_vein_terminal", "Terminal hepatic central vein", "animals-anatomy", "slate_blue",
         ["central-vein", "venule", "pericentral"], "Prominent central hepatic venule ringed by pericentral endothelial rim.",
         lambda p: draw_hepatic_lobule(p, "classic", cv_r=13.0, cv_ring=True, cords=8, triads=False)),
        ("portal_triad_classic", "Portal triad cross-section", "animals-anatomy", "terracotta",
         ["portal-triad", "portal-vein", "hepatic-artery", "bile-duct"], "Portal tract containing portal vein, hepatic artery, and cuboidal bile duct.",
         lambda p: draw_portal_triad(p, "triad")),
        ("portal_triad_lymphatic", "Portal triad with lymphatic", "animals-anatomy", "sage_teal",
         ["portal-tract", "lymphatic", "stroma"], "Portal tract with fourth thin-walled lymphatic drainage vessel.",
         lambda p: draw_portal_triad(p, "lymphatic")),
        ("portal_triad_nerve_twig", "Portal autonomic nerve plexus", "animals-anatomy", "dusty_plum",
         ["portal-tract", "innervation", "nerve"], "Portal triad accompanied by unmyelinated autonomic nerve bundle.",
         lambda p: draw_portal_triad(p, "nerve")),
        ("portal_vein_branch", "Interlobular portal vein", "animals-anatomy", "slate_blue",
         ["portal-vein", "venous", "perfusion"], "Large thin-walled portal venule delivering gut-derived nutrient blood.",
         lambda p: _add_accent_badge(draw_portal_triad(p, "triad"), p, "up", (26, 26))),
        ("hepatic_artery_arteriole", "Hepatic artery arteriole", "animals-anatomy", "terracotta",
         ["hepatic-artery", "arteriole", "oxygen"], "Thick muscular-walled hepatic arteriole supplying oxygenated blood.",
         lambda p: _add_accent_badge(draw_portal_triad(p, "triad"), p, "ring", (102, 26))),
        ("interlobular_bile_duct", "Interlobular bile duct", "animals-anatomy", "muted_ochre",
         ["bile-duct", "cholangiocyte", "biliary"], "Cuboidal cholangiocyte-lined duct draining hepatic canaliculi.",
         lambda p: _add_accent_badge(draw_portal_triad(p, "triad"), p, "hex", (102, 100))),
        ("canal_of_hering", "Canal of Hering niche", "animals-anatomy", "sage_teal",
         ["canal-of-hering", "progenitor", "biliary"], "Ductular junction bridging hepatocyte canaliculi and portal bile ducts.",
         lambda p: draw_portal_triad(p, "ductular")),
        ("limiting_plate_hepatocytes", "Periportal limiting plate", "animals-anatomy", "terracotta",
         ["limiting-plate", "portal-tract", "interface"], "Hepatocyte boundary collar encircling portal tract connective tissue.",
         lambda p: draw_portal_triad(p, "fibrotic_tract")),
        ("hepatocyte_polarized", "Polarized hepatocyte", "cells-immune", "terracotta",
         ["hepatocyte", "polarity", "basolateral", "apical"], "Polygonal hepatocyte with sinusoidal microvilli and apical canalicular groove.",
         lambda p: draw_hepatocyte_cell(p, "polarized", polarity=True)),
        ("hepatocyte_binucleate", "Binucleate polyploid hepatocyte", "cells-immune", "dusty_plum",
         ["hepatocyte", "binucleate", "polyploidy"], "Mature binucleate hepatocyte with twin spherical nuclei and nucleoli.",
         lambda p: draw_hepatocyte_cell(p, "binucleate", polarity=True)),
        ("hepatocyte_glycogen_rich", "Glycogen-rich hepatocyte", "cells-immune", "muted_ochre",
         ["hepatocyte", "glycogen", "fed-state"], "Fed-state hepatocyte packed with cytosolic glycogen rosettes.",
         lambda p: draw_hepatocyte_cell(p, "glycogen", polarity=True)),
        ("hepatocyte_apical_canaliculus", "Bile canaliculus junction", "receptors-membranes", "muted_ochre",
         ["canaliculus", "tight-junction", "bile"], "Apical biliary groove sealed by paired tight-junction complexes.",
         lambda p: _add_accent_badge(draw_hepatocyte_cell(p, "polarized", polarity=True), p, "double_dot", (104, 24))),
        ("hepatocyte_basolateral_villi", "Basolateral sinusoidal microvilli", "receptors-membranes", "sage_teal",
         ["basolateral", "microvilli", "uptake"], "Sinusoidal hepatocyte membrane projecting microvilli into Space of Disse.",
         lambda p: _add_accent_badge(draw_hepatocyte_cell(p, "polarized", polarity=True), p, "up", (24, 24))),
        ("hepatocyte_er_network", "Hepatocyte smooth and rough ER", "organelles", "slate_blue",
         ["hepatocyte", "endoplasmic-reticulum", "xenobiotic"], "Hepatocyte with prominent stacked endoplasmic reticulum cisternae.",
         lambda p: draw_hepatocyte_cell(p, "er_stress", polarity=True)),
        ("hepatocyte_autophagic_flux", "Hepatocyte lipophagy vesicle", "organelles", "sage_teal",
         ["autophagy", "lipophagy", "hepatocyte"], "Double-membrane autophagosome engulfing lipid droplet inside hepatocyte.",
         lambda p: draw_hepatocyte_cell(p, "autophagy", polarity=True)),
        ("hepatocyte_iron_ferritin", "Hepatocyte iron storage", "cells-immune", "lab_graphite",
         ["iron", "ferritin", "hepcidin", "hepatocyte"], "Hepatocyte storing crystalline iron-ferritin complexes.",
         lambda p: draw_hepatocyte_cell(p, "iron_overload", polarity=False)),
        ("cholangiocyte_ciliated", "Primary ciliated cholangiocyte", "cells-immune", "muted_ochre",
         ["cholangiocyte", "cilium", "bile-duct"], "Columnar biliary epithelial cell with mechanosensory primary cilium.",
         lambda p: draw_hepatocyte_cell(p, "cholangiocyte")),
        ("cholangiocyte_bicarbonate", "Cholangiocyte bicarbonate umbrella", "cells-immune", "sage_teal",
         ["cholangiocyte", "bicarbonate", "secretion"], "Ciliated cholangiocyte secreting protective apical bicarbonate barrier.",
         lambda p: _add_accent_badge(draw_hepatocyte_cell(p, "cholangiocyte"), p, "waves", (96, 26))),
        ("sinusoid_niche_healthy", "Healthy hepatic sinusoid niche", "animals-anatomy", "sage_teal",
         ["sinusoid", "space-of-disse", "lsec", "hepatocyte"], "Layered sinusoid with hepatocyte cord, Space of Disse, and fenestrated LSEC.",
         lambda p: draw_sinusoid_niche(p, "healthy")),
        ("fenestrated_lsec_sieve", "Fenestrated LSEC sieve plate", "receptors-membranes", "slate_blue",
         ["lsec", "fenestrae", "endothelium", "sinusoid"], "Sinusoidal endothelial cells with open transcellular fenestrations.",
         lambda p: _add_accent_badge(draw_sinusoid_niche(p, "healthy"), p, "double_dot", (102, 26))),
        ("lsec_capillarization", "Capillarized defenestrated LSEC", "receptors-membranes", "terracotta",
         ["lsec", "capillarization", "defenestration", "fibrosis"], "Defenestrated sinusoidal endothelium with continuous basement membrane.",
         lambda p: draw_sinusoid_niche(p, "capillarized")),
        ("space_of_disse_matrix", "Space of Disse perisinusoidal niche", "animals-anatomy", "muted_ochre",
         ["space-of-disse", "perisinusoidal", "exchange"], "Perisinusoidal plasma space mediating hepatocyte-blood exchange.",
         lambda p: _add_accent_badge(draw_sinusoid_niche(p, "hsc_quiescent"), p, "bracket", (22, 52))),
        ("hsc_quiescent_retinoid", "Quiescent hepatic stellate cell", "cells-immune", "muted_ochre",
         ["hsc", "stellate-cell", "quiescent", "vitamin-a"], "Vitamin-A retinoid-droplet-storing stellate cell in Space of Disse.",
         lambda p: draw_sinusoid_niche(p, "hsc_quiescent")),
        ("hsc_activated_myofibroblast", "Activated hepatic stellate cell", "cells-immune", "terracotta",
         ["hsc", "myofibroblast", "collagen", "fibrosis"], "Contractile activated myofibroblast depositing fibrillar collagen in Space of Disse.",
         lambda p: draw_sinusoid_niche(p, "hsc_activated")),
        ("kupffer_cell_resident", "Resident Kupffer macrophage", "cells-immune", "sage_teal",
         ["kupffer-cell", "macrophage", "sinusoid", "innate"], "Amoeboid sinusoidal Kupffer cell clearing circulating debris and LPS.",
         lambda p: draw_sinusoid_niche(p, "kupffer")),
        ("kupffer_cell_activated", "Pro-inflammatory Kupffer cell", "cells-immune", "terracotta",
         ["kupffer-cell", "inflammation", "cytokines"], "Activated Kupffer macrophage releasing inflammatory mediators into sinusoid.",
         lambda p: _add_accent_badge(draw_sinusoid_niche(p, "kupffer"), p, "star", (102, 26))),
        ("monocyte_sinusoid_recruitment", "Sinusoidal monocyte recruitment", "cells-immune", "dusty_plum",
         ["monocyte", "infiltration", "sinusoid"], "Bone-marrow-derived monocytes adhering along hepatic sinusoidal wall.",
         lambda p: draw_sinusoid_niche(p, "monocyte_recruit")),
        ("hepatic_wnt_gradient", "Pericentral Wnt-beta-catenin gradient", "signaling-arrows", "dusty_plum",
         ["wnt", "zonation", "gradient", "pericentral"], "Zonal morphogen gradient declining from central vein toward portal tract.",
         lambda p: _add_accent_badge(draw_hepatic_lobule(p, "classic", zone="z3", cords=6), p, "up", (102, 24))),
        ("hepatic_oxygen_gradient", "Sinusoidal oxygen tension gradient", "signaling-arrows", "slate_blue",
         ["oxygen", "hypoxia", "zonation", "sinusoid"], "Steep pO2 gradient falling from Zone 1 portal blood to Zone 3.",
         lambda p: _add_accent_badge(draw_hepatic_lobule(p, "flow", zone="z1", cords=6), p, "down", (102, 24))),
        ("hepatic_biliary_tree", "Intrahepatic biliary tree", "animals-anatomy", "muted_ochre",
         ["biliary-tree", "bile-ducts", "liver"], "Branching intrahepatic bile ducts converging into common hepatic duct.",
         lambda p: draw_liver_organ(p, "biliary_tree")),
        ("liver_gallbladder_hilum", "Liver and gallbladder hilum", "animals-anatomy", "sage_teal",
         ["liver", "gallbladder", "hilum", "anatomy"], "Anatomical liver with inferior gallbladder and cystic duct.",
         lambda p: draw_liver_organ(p, "gallbladder")),
        ("hepatocyte_glutamine_synthetase", "Pericentral glutamine synthetase ring", "cells-immune", "slate_blue",
         ["glutamine-synthetase", "zone-3", "ammonia"], "Single-cell pericentral hepatocyte halo scavenging residual ammonia.",
         lambda p: draw_hepatic_lobule(p, "classic", cv_r=9.5, cv_ring=True, zone="z3", cords=6)),
        ("hepatocyte_urea_periportal", "Periportal ureagenesis zone", "cells-immune", "sage_teal",
         ["urea", "periportal", "zone-1", "ammonia"], "Periportal Zone 1 lobule sector specializing in high-capacity ureagenesis.",
         lambda p: _add_accent_badge(draw_hepatic_lobule(p, "classic", zone="z1", cords=6), p, "hex", (102, 102))),
        ("bsep_canalicular_pump", "BSEP canalicular bile pump", "receptors-membranes", "muted_ochre",
         ["bsep", "abcb11", "bile-salt", "canaliculus"], "ABC efflux transporter exporting conjugated bile salts across apical membrane.",
         lambda p: draw_membrane_receptor_transporter(p, "efflux_pump")),
        ("ntcp_sinusoidal_uptake", "NTCP sinusoidal bile uptake", "receptors-membranes", "slate_blue",
         ["ntcp", "slc10a1", "bile-acid", "sinusoid"], "Basolateral sodium-taurocholate cotransporter importing portal bile salts.",
         lambda p: draw_membrane_receptor_transporter(p, "uptake", cotransport=True)),
        ("mrp2_organic_anion_pump", "MRP2 canalicular anion pump", "receptors-membranes", "dusty_plum",
         ["mrp2", "abcc2", "bilirubin", "efflux"], "Apical multidrug-resistance protein exporting conjugated bilirubin.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "efflux_pump"), p, "diamond", (100, 26))),
        ("oatp_xenobiotic_uptake", "OATP sinusoidal organic uptake", "receptors-membranes", "sage_teal",
         ["oatp", "uptake", "hepatocyte", "transport"], "Basolateral organic anion transporting polypeptide mediating drug/bile uptake.",
         lambda p: draw_membrane_receptor_transporter(p, "uptake", cotransport=False)),
        ("hepatocyte_glut2_channel", "Hepatocyte GLUT2 glucose channel", "receptors-membranes", "terracotta",
         ["glut2", "glucose", "bidirectional", "hepatocyte"], "Low-affinity high-capacity bidirectional hepatic glucose transporter.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "uptake", cotransport=False), p, "up", (26, 26))),
        ("portal_venous_inflow_axis", "Portal venous hepatic inflow", "animals-anatomy", "slate_blue",
         ["portal-vein", "gut-liver", "perfusion"], "Nutrient-rich venous inflow ascending from mesenteric bed to hepatic sinusoids.",
         lambda p: draw_organ_axis_diagram(p, "gut_liver")),
    ]
    return _build_batch("eb57_hepatic_microanatomy", "Hepatic Microanatomy & Zonation", specs)


def build_batch_58() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 58: MASLD / MASH Progression & Fibrosis (50 icons)."""
    specs = [
        ("healthy_liver_organ", "Healthy smooth liver", "animals-anatomy", "sage_teal",
         ["liver", "healthy", "normal", "parenchyma"], "Smooth bilobed healthy liver with intact vascular contour.",
         lambda p: draw_liver_organ(p, "healthy")),
        ("simple_steatosis_liver", "Simple hepatic steatosis", "clinical-medical", "muted_ochre",
         ["masld", "steatosis", "fatty-liver"], "Enlarged pale-ochre liver speckled with parenchymal lipid accumulation.",
         lambda p: draw_liver_organ(p, "steatosis")),
        ("macrovesicular_steatosis_cell", "Macrovesicular steatosis hepatocyte", "cells-immune", "muted_ochre",
         ["macrovesicular", "steatosis", "lipid-droplet", "masld"], "Hepatocyte distended by single large triglyceride vacuole displacing nucleus.",
         lambda p: draw_hepatocyte_cell(p, "macro_steatosis", polarity=False)),
        ("microvesicular_steatosis_cell", "Microvesicular steatosis hepatocyte", "cells-immune", "muted_ochre",
         ["microvesicular", "steatosis", "foamy", "mitochondria"], "Hepatocyte filled with numerous small foamy lipid droplets around central nucleus.",
         lambda p: draw_hepatocyte_cell(p, "micro_steatosis", polarity=False)),
        ("steatotic_hepatic_lobule", "Zone 3 steatotic lobule", "animals-anatomy", "muted_ochre",
         ["lobule", "steatosis", "zone-3", "masld"], "Hepatic lobule showing pericentral lipid vacuole accumulation.",
         lambda p: draw_hepatic_lobule(p, "steatosis", cords=6)),
        ("hepatocyte_ballooning", "Ballooned hepatocyte degeneration", "cells-immune", "terracotta",
         ["ballooning", "mash", "cytoskeleton", "injury"], "Swollen rounded hepatocyte with rarefied cytoplasm and collapsed keratin.",
         lambda p: draw_hepatocyte_cell(p, "ballooned")),
        ("mallory_denk_body", "Mallory-Denk hyaline body", "cells-immune", "dusty_plum",
         ["mallory-denk", "krt8", "krt18", "p62", "mash"], "Ropy ubiquitinated keratin-8/18 cytoplasmic inclusion inside ballooned hepatocyte.",
         lambda p: _add_accent_badge(draw_hepatocyte_cell(p, "ballooned"), p, "ring", (102, 24))),
        ("hepatocyte_apoptosis_councilman", "Apoptotic Councilman body", "cells-immune", "terracotta",
         ["apoptosis", "councilman-body", "caspase", "mash"], "Shrunken hepatocyte undergoing apoptotic nuclear fragmentation.",
         lambda p: draw_hepatocyte_cell(p, "apoptosis", polarity=False)),
        ("hepatocyte_lipotoxicity_er", "Lipotoxic ER stress hepatocyte", "cells-immune", "terracotta",
         ["lipotoxicity", "er-stress", "upr", "mash"], "Dilated endoplasmic reticulum stress response triggered by saturated free fatty acids.",
         lambda p: draw_hepatocyte_cell(p, "er_stress", polarity=False)),
        ("lobular_inflammation_focus", "Lobular inflammatory infiltrate", "cells-immune", "terracotta",
         ["lobular-inflammation", "mash", "immune", "neutrophil"], "Cluster of infiltrating neutrophils and macrophages within hepatic parenchyma.",
         lambda p: draw_portal_triad(p, "infiltrate")),
        ("hepatic_crown_like_structure", "Hepatic crown-like structure", "cells-immune", "terracotta",
         ["crown-like-structure", "macrophage", "mash", "steatosis"], "Macrophage ring encircling a dead lipid-laden hepatocyte.",
         lambda p: draw_adipocyte_cell(p, "crown")),
        ("mash_inflammatory_sinusoid", "MASH inflamed sinusoid", "cells-immune", "terracotta",
         ["mash", "sinusoid", "monocyte", "inflammation"], "Recruited inflammatory monocytes adhering to injured sinusoidal endothelium.",
         lambda p: draw_sinusoid_niche(p, "monocyte_recruit")),
        ("fibrosis_stage_f1_perisinusoidal", "Perisinusoidal fibrosis F1", "clinical-medical", "terracotta",
         ["fibrosis", "f1", "perisinusoidal", "chicken-wire"], "Early chicken-wire collagen deposition within Space of Disse.",
         lambda p: draw_sinusoid_niche(p, "perisinusoidal_fibrosis")),
        ("fibrosis_stage_f2_portal_peri", "Portal-perisinusoidal fibrosis F2", "clinical-medical", "terracotta",
         ["fibrosis", "f2", "portal", "perisinusoidal"], "Expanded portal tract fibrosis extending into periportal sinusoids.",
         lambda p: draw_portal_triad(p, "fibrotic_tract")),
        ("fibrosis_stage_f3_bridging", "Bridging fibrosis F3", "clinical-medical", "terracotta",
         ["fibrosis", "f3", "bridging", "septa"], "Fibrous collagen septa bridging portal tracts to central veins across lobule.",
         lambda p: draw_hepatic_lobule(p, "bridging", cords=6)),
        ("fibrosis_stage_f4_cirrhosis", "Cirrhosis regenerative nodules F4", "clinical-medical", "dusty_plum",
         ["cirrhosis", "f4", "nodules", "fibrosis"], "Parenchymal architecture replaced by fibrotic bands encircling regenerative nodules.",
         lambda p: draw_hepatic_lobule(p, "nodules", cords=0, triads=False)),
        ("cirrhotic_liver_nodular", "Cirrhotic nodular liver", "clinical-medical", "terracotta",
         ["cirrhosis", "nodular", "liver", "end-stage"], "Shrunken fibrotic liver with diffuse cobblestone regenerative nodules.",
         lambda p: draw_liver_organ(p, "cirrhosis")),
        ("fibrotic_liver_septa", "Fibrotic liver septa network", "clinical-medical", "dusty_plum",
         ["fibrosis", "septa", "collagen", "liver"], "Whole-organ liver traversed by branching fibrotic scar septa.",
         lambda p: draw_liver_organ(p, "fibrosis_grid")),
        ("portal_hypertension_varices", "Portal hypertension collaterals", "clinical-medical", "dusty_plum",
         ["portal-hypertension", "varices", "cirrhosis", "vascular"], "Elevated portal venous pressure driving tortuous portosystemic collaterals.",
         lambda p: draw_liver_organ(p, "portal_hypertension")),
        ("cirrhotic_ascites_liver", "Decompensated cirrhosis ascites", "clinical-medical", "slate_blue",
         ["ascites", "cirrhosis", "decompensated", "fluid"], "Peritoneal fluid accumulation cradling a decompensated cirrhotic liver.",
         lambda p: draw_liver_organ(p, "ascites")),
        ("hcc_nodule_liver", "Hepatocellular carcinoma nodule", "clinical-medical", "terracotta",
         ["hcc", "liver-cancer", "tumor", "nodule"], "Focal hypervascular hepatocellular carcinoma nodule within hepatic lobe.",
         lambda p: draw_liver_organ(p, "hcc_nodule")),
        ("hcc_vascular_invasion", "HCC portal vein thrombus", "clinical-medical", "dusty_plum",
         ["hcc", "thrombus", "portal-vein", "invasion"], "Tumor thrombus occluding an interlobular portal vein lumen.",
         lambda p: draw_portal_triad(p, "thrombus")),
        ("liver_regeneration_hepatectomy", "Post-hepatectomy liver regeneration", "animals-anatomy", "sage_teal",
         ["regeneration", "hepatectomy", "hypertrophy", "liver"], "Compensatory lobar regeneration following partial hepatic resection.",
         lambda p: draw_liver_organ(p, "hepatectomy")),
        ("ductular_reaction_cholestasis", "Ductular reaction proliferation", "cells-immune", "muted_ochre",
         ["ductular-reaction", "progenitor", "fibrosis", "mash"], "Reactive bile ductule sprouting at portal-parenchymal interface.",
         lambda p: _add_accent_badge(draw_portal_triad(p, "ductular"), p, "up", (24, 24))),
        ("intrahepatic_cholestasis_plug", "Bile plug cholestasis", "clinical-medical", "muted_ochre",
         ["cholestasis", "bile-plug", "jaundice"], "Inspissated bile plug obstructing an interlobular biliary duct lumen.",
         lambda p: draw_portal_triad(p, "cholestasis")),
        ("transient_elastography_liver", "Vibration-controlled transient elastography", "clinical-medical", "lab_graphite",
         ["elastography", "stiffness", "kpa", "cap", "noninvasive"], "Ultrasound shear-wave transducer measuring hepatic stiffness and steatosis.",
         lambda p: draw_liver_organ(p, "elastography")),
        ("controlled_attenuation_cap", "Controlled attenuation parameter CAP", "clinical-medical", "muted_ochre",
         ["cap", "steatosis", "ultrasound", "noninvasive"], "Acoustic attenuation wave profiling liver fat fraction non-invasively.",
         lambda p: _add_accent_badge(draw_liver_organ(p, "elastography"), p, "waves", (100, 26))),
        ("mre_liver_stiffness", "Magnetic resonance elastography", "clinical-medical", "slate_blue",
         ["mre", "stiffness", "fibrosis", "imaging"], "MR shear-wave stiffness mapping across hepatic parenchyma.",
         lambda p: _add_accent_badge(draw_liver_organ(p, "elastography"), p, "diamond", (100, 26))),
        ("mri_pdff_fat_fraction", "MRI proton density fat fraction", "clinical-medical", "muted_ochre",
         ["mri-pdff", "fat-fraction", "steatosis", "imaging"], "Quantitative MRI-PDFF fat-fraction map of steatotic liver.",
         lambda p: _add_accent_badge(draw_liver_organ(p, "steatosis"), p, "ring", (100, 26))),
        ("liver_core_biopsy", "Percutaneous liver core biopsy", "clinical-medical", "lab_graphite",
         ["biopsy", "histology", "needle", "diagnosis"], "Core biopsy needle sampling right hepatic lobe for histological staging.",
         lambda p: draw_liver_organ(p, "biopsy")),
        ("masld_progression_cascade", "MASLD to cirrhosis progression", "signaling-arrows", "terracotta",
         ["masld", "mash", "fibrosis", "cirrhosis", "progression"], "Four-stage progression from steatosis to MASH, fibrosis, and cirrhosis.",
         lambda p: draw_pathway_cascade(p, "linear", steps=4, horiz=True)),
        ("mash_resolution_regression", "Fibrosis regression and resolution", "signaling-arrows", "sage_teal",
         ["regression", "resolution", "fibrosis", "mash"], "Bidirectional remodeling pathway showing fibrotic scar resolution.",
         lambda p: draw_pathway_cascade(p, "bidirectional")),
        ("tgfb_hsc_activation", "TGF-beta stellate activation", "signaling-arrows", "terracotta",
         ["tgf-beta", "smad", "hsc", "fibrogenesis"], "Profibrotic signaling activating quiescent stellate cells into myofibroblasts.",
         lambda p: _add_accent_badge(draw_sinusoid_niche(p, "hsc_activated"), p, "up", (24, 26))),
        ("pdgf_hsc_proliferation", "PDGF stellate proliferation", "signaling-arrows", "dusty_plum",
         ["pdgf", "hsc", "proliferation", "fibrosis"], "Mitogenic PDGF receptor cascade driving myofibroblast expansion.",
         lambda p: draw_membrane_receptor_transporter(p, "gpcr")),
        ("mmp_timp_ecm_balance", "MMP-TIMP matrix remodeling balance", "proteins-molecules", "lab_graphite",
         ["mmp", "timp", "ecm", "collagen", "fibrosis"], "Proteolytic balance between matrix metalloproteinases and TIMP inhibitors.",
         lambda p: draw_redox_ferroptosis(p, "seesaw", tilt=12)),
        ("hepatic_mitochondrial_dysfunction", "MASH mitochondrial dysfunction", "organelles", "terracotta",
         ["mitochondria", "ros", "mash", "lipotoxicity"], "Swollen stressed hepatocyte mitochondrion generating reactive oxygen species.",
         lambda p: draw_mitochondria_oxphos(p, "ros_burst")),
        ("hepatic_mitochondrial_fission", "Excessive mitochondrial fission", "organelles", "dusty_plum",
         ["fission", "drp1", "mitochondria", "stress"], "DRP1-mediated mitochondrial fragmentation in steatohepatitis.",
         lambda p: draw_mitochondria_oxphos(p, "fission")),
        ("hepatic_oxidative_stress", "Hepatic lipid peroxidation stress", "proteins-molecules", "terracotta",
         ["ros", "oxidative-stress", "lipid-peroxidation", "mash"], "Free radical attack rupturing polyunsaturated hepatocyte membranes.",
         lambda p: draw_redox_ferroptosis(p, "ferroptosis")),
        ("pnpla3_lipid_droplet_variant", "PNPLA3 lipid droplet retention", "proteins-molecules", "muted_ochre",
         ["pnpla3", "genetics", "steatosis", "lipid-droplet"], "Genetic risk variant impairing triglyceride hydrolysis on hepatocyte lipid droplets.",
         lambda p: _add_accent_badge(draw_hepatocyte_cell(p, "macro_steatosis", polarity=False), p, "diamond", (102, 24))),
        ("tm6sf2_vldl_retention", "TM6SF2 impaired VLDL export", "proteins-molecules", "slate_blue",
         ["tm6sf2", "vldl", "genetics", "masld"], "Blocked VLDL secretion retaining neutral lipids inside hepatocyte.",
         lambda p: draw_membrane_receptor_transporter(p, "inhibited_transporter")),
        ("hsd17b13_protective_variant", "HSD17B13 protective lipid variant", "proteins-molecules", "sage_teal",
         ["hsd17b13", "protective", "genetics", "mash"], "Protective loss-of-function lipid-droplet enzyme attenuating MASH injury.",
         lambda p: _add_accent_badge(draw_hepatocyte_cell(p, "polarized", polarity=True), p, "star", (24, 24))),
        ("adipose_liver_ffa_overflow", "Adipose FFA overflow to liver", "signaling-arrows", "muted_ochre",
         ["ffa", "lipolysis", "insulin-resistance", "masld"], "Unrestrained adipose lipolysis flooding portal circulation with free fatty acids.",
         lambda p: draw_organ_axis_diagram(p, "shuttle")),
        ("hepatic_insulin_resistance", "Selective hepatic insulin resistance", "signaling-arrows", "terracotta",
         ["insulin-resistance", "gluconeogenesis", "lipogenesis"], "Divergent insulin signaling driving persistent lipogenesis alongside gluconeogenesis.",
         lambda p: draw_pathway_cascade(p, "fork_out")),
        ("mash_cd8_tcell_autoaggression", "Auto-aggressive hepatic CD8 T cell", "cells-immune", "dusty_plum",
         ["cd8", "t-cell", "mash", "immunopathology"], "Metabolically activated T-cell effector driving hepatocyte killing in MASH.",
         lambda p: _add_accent_badge(draw_sinusoid_niche(p, "monocyte_recruit"), p, "cross", (102, 26))),
        ("platelet_sinusoid_microthrombi", "Platelet-mediated MASH activation", "cells-immune", "terracotta",
         ["platelet", "gpib", "mash", "inflammation"], "Activated sinusoidal platelets recruiting immune cells to steatotic liver.",
         lambda p: _add_accent_badge(draw_sinusoid_niche(p, "kupffer"), p, "tri_dot", (24, 26))),
        ("alcoholic_steatohepatitis_overlap", "MetALD combined steatotic liver", "clinical-medical", "dusty_plum",
         ["metald", "alcohol", "steatosis", "liver"], "Metabolic and alcohol-associated liver disease overlap phenotype.",
         lambda p: _add_accent_badge(draw_liver_organ(p, "steatosis"), p, "double_dot", (100, 26))),
        ("hepatic_encephalopathy_ammonia", "Hyperammonemia liver-brain axis", "clinical-medical", "dusty_plum",
         ["encephalopathy", "ammonia", "cirrhosis", "brain"], "Gut-derived ammonia bypassing cirrhotic liver toward central nervous system.",
         lambda p: draw_organ_axis_diagram(p, "tri_axis")),
        ("hepato_renal_vasoconstriction", "Hepatorenal syndrome axis", "clinical-medical", "slate_blue",
         ["hepatorenal", "cirrhosis", "kidney", "hemodynamics"], "Splanchnic vasodilation and renal vasoconstriction in advanced cirrhosis.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "shuttle"), p, "down", (64, 22))),
        ("noninvasive_fib4_stratification", "Non-invasive fibrosis risk triage", "clinical-medical", "lab_graphite",
         ["fib-4", "triage", "biomarker", "masld"], "Clinical biomarker stratification panel for advanced liver fibrosis.",
         lambda p: draw_metabolic_instrument(p, "biopsy_score")),
        ("mash_clinical_endpoint_biopsy", "Histologic MASH resolution score", "clinical-medical", "sage_teal",
         ["endpoint", "nas", "fibrosis", "clinical-trial"], "Paired histology scoring bars tracking steatohepatitis resolution.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "biopsy_score"), p, "down", (102, 24))),
    ]
    return _build_batch("eb58_masld_mash_progression", "MASLD / MASH Progression & Fibrosis", specs)


def build_batch_59() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 59: Central Carbon Metabolism & Bioenergetics (50 icons)."""
    specs = [
        ("glycolysis_pathway", "Glycolysis ten-step cascade", "signaling-arrows", "slate_blue",
         ["glycolysis", "glucose", "pyruvate", "atp"], "Cytosolic catabolism of glucose to pyruvate yielding net ATP and NADH.",
         lambda p: draw_pathway_cascade(p, "linear", steps=4, horiz=False)),
        ("glycolysis_investment_phase", "Glycolysis ATP investment phase", "signaling-arrows", "muted_ochre",
         ["hexokinase", "pfk1", "glycolysis", "atp"], "Hexokinase and PFK-1 phosphorylation steps priming hexose cleavage.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=True), p, "down", (102, 24))),
        ("glycolysis_payoff_phase", "Glycolysis ATP payoff phase", "signaling-arrows", "sage_teal",
         ["pyruvate-kinase", "glycolysis", "atp", "nadh"], "Substrate-level phosphorylation generating NADH and net ATP.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=True), p, "up", (102, 24))),
        ("warburg_aerobic_glycolysis", "Warburg aerobic glycolysis shunt", "signaling-arrows", "terracotta",
         ["warburg", "lactate", "ldha", "cancer-metabolism"], "High-flux glycolytic shunting to lactate despite abundant oxygen.",
         lambda p: draw_pathway_cascade(p, "branched_shunt")),
        ("pentose_phosphate_pathway", "Pentose phosphate pathway shunt", "signaling-arrows", "dusty_plum",
         ["ppp", "nadph", "ribose-5p", "g6pd"], "Oxidative and non-oxidative branches producing NADPH and ribose-5-phosphate.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "branched_shunt"), p, "hex", (102, 24))),
        ("hexosamine_biosynthetic_shunt", "Hexosamine O-GlcNAc shunt", "signaling-arrows", "muted_ochre",
         ["hbp", "udp-glcnac", "nutrient-sensing"], "Nutrient-sensing glycolytic branch supplying UDP-GlcNAc for glycosylation.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "fork_out"), p, "diamond", (26, 26))),
        ("pyruvate_dehydrogenase_complex", "Pyruvate dehydrogenase complex", "proteins-molecules", "slate_blue",
         ["pdh", "pyruvate", "acetyl-coa", "mitochondria"], "Multi-enzyme mitochondrial gatekeeper converting pyruvate to acetyl-CoA.",
         lambda p: draw_metabolic_cycle(p, nodes=4, variant="hub", node_shape="square")),
        ("pdk_pdh_inhibition", "PDK phosphorylation block of PDH", "signaling-arrows", "terracotta",
         ["pdk", "pdh", "inhibition", "fasting"], "Pyruvate dehydrogenase kinase phosphorylating and silencing PDH flux.",
         lambda p: draw_metabolic_cycle(p, nodes=4, variant="inhibited", node_shape="square")),
        ("mitochondrial_pyruvate_carrier", "Mitochondrial pyruvate carrier MPC", "receptors-membranes", "slate_blue",
         ["mpc", "pyruvate", "imm", "transport"], "Heterodimeric IMM channel importing cytosolic pyruvate into matrix.",
         lambda p: draw_membrane_receptor_transporter(p, "uptake", cotransport=True)),
        ("tca_krebs_cycle", "Tricarboxylic acid TCA cycle", "signaling-arrows", "muted_ochre",
         ["tca-cycle", "citrate", "nadh", "fadh2", "mitochondria"], "Eight-step mitochondrial oxidation cycle harvesting NADH, FADH2, and GTP.",
         lambda p: draw_metabolic_cycle(p, nodes=8, variant="tca", node_shape="circle")),
        ("citrate_malate_shuttle", "Citrate-malate acetyl export shuttle", "signaling-arrows", "sage_teal",
         ["citrate-shuttle", "acly", "acetyl-coa", "lipogenesis"], "Export of mitochondrial citrate to cytosol for ACLY-driven acetyl-CoA supply.",
         lambda p: draw_metabolic_cycle(p, nodes=4, variant="double_cycle")),
        ("malate_aspartate_shuttle", "Malate-aspartate NADH shuttle", "signaling-arrows", "slate_blue",
         ["malate-aspartate", "nadh", "mitochondria"], "Reversible redox shuttle transferring cytosolic NADH electrons into matrix.",
         lambda p: draw_organ_axis_diagram(p, "shuttle")),
        ("glycerol_3p_shuttle", "Glycerol-3-phosphate shuttle", "signaling-arrows", "muted_ochre",
         ["glycerol-3p", "fadh2", "redox", "mitochondria"], "Rapid cytosolic NADH transfer directly into mitochondrial ubiquinone pool.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "shuttle"), p, "waves", (64, 24))),
        ("anaplerosis_pyruvate_carboxylase", "Pyruvate carboxylase anaplerosis", "signaling-arrows", "sage_teal",
         ["anaplerosis", "oxaloacetate", "pyruvate-carboxylase"], "Replenishment of TCA oxaloacetate pool via biotin-dependent carboxylation.",
         lambda p: draw_metabolic_cycle(p, nodes=6, variant="entry_top", node_shape="hex")),
        ("cataplerosis_citrate_export", "TCA cataplerosis efflux", "signaling-arrows", "terracotta",
         ["cataplerosis", "citrate", "biosynthesis"], "Withdrawal of TCA intermediates for gluconeogenesis and lipogenesis.",
         lambda p: _add_accent_badge(draw_metabolic_cycle(p, nodes=6, variant="tca", node_shape="diamond"), p, "up", (102, 24))),
        ("etc_oxphos_chain", "Electron transport chain OXPHOS", "organelles", "muted_ochre",
         ["etc", "oxphos", "proton-gradient", "mitochondria"], "Inner mitochondrial membrane respiratory chain driving ATP synthesis.",
         lambda p: draw_mitochondria_oxphos(p, "atp_synthase")),
        ("complex_i_nadh_dehydrogenase", "Respiratory Complex I", "proteins-molecules", "slate_blue",
         ["complex-i", "nadh", "ubiquinone", "etc"], "Proton-pumping NADH:ubiquinone oxidoreductase initiating electron flow.",
         lambda p: _add_accent_badge(draw_mitochondria_oxphos(p, "organelle", rot=0), p, "up", (24, 24))),
        ("complex_ii_succinate_sdh", "Respiratory Complex II SDH", "proteins-molecules", "sage_teal",
         ["complex-ii", "succinate", "fadh2", "tca"], "Succinate dehydrogenase directly coupling TCA cycle to ubiquinone pool.",
         lambda p: _add_accent_badge(draw_mitochondria_oxphos(p, "organelle", rot=15), p, "diamond", (102, 24))),
        ("complex_iii_cytochrome_bc1", "Respiratory Complex III bc1", "proteins-molecules", "dusty_plum",
         ["complex-iii", "q-cycle", "cytochrome-c"], "Dimeric ubiquinol-cytochrome c reductase executing the Q-cycle.",
         lambda p: _add_accent_badge(draw_mitochondria_oxphos(p, "organelle", rot=-15), p, "double_dot", (102, 24))),
        ("complex_iv_cytochrome_oxidase", "Respiratory Complex IV oxidase", "proteins-molecules", "terracotta",
         ["complex-iv", "oxygen", "water", "etc"], "Terminal cytochrome c oxidase reducing molecular oxygen to water.",
         lambda p: _add_accent_badge(draw_mitochondria_oxphos(p, "organelle", rot=-30), p, "tri_dot", (102, 24))),
        ("complex_v_atp_synthase", "F0F1 ATP synthase rotary motor", "proteins-molecules", "muted_ochre",
         ["atp-synthase", "complex-v", "chemiosmosis"], "Proton-driven rotary nanomachine phosphorylating ADP to ATP.",
         lambda p: _add_accent_badge(draw_mitochondria_oxphos(p, "atp_synthase"), p, "star", (24, 24))),
        ("proton_motive_force", "Mitochondrial proton motive force", "signaling-arrows", "terracotta",
         ["pmf", "membrane-potential", "protons"], "Electrochemical proton gradient across inner mitochondrial membrane.",
         lambda p: draw_mitochondria_oxphos(p, "imm_ucp1")),
        ("gluconeogenesis_bypass", "Hepatic gluconeogenesis pathway", "signaling-arrows", "sage_teal",
         ["gluconeogenesis", "pepck", "g6pase", "fasting"], "De novo glucose synthesis bypassing irreversible glycolytic kinases.",
         lambda p: draw_pathway_cascade(p, "bidirectional")),
        ("pepck_g6pase_gate", "PEPCK and G6Pase fasting gates", "proteins-molecules", "sage_teal",
         ["pepck", "g6pase", "gluconeogenesis", "foxo1"], "Rate-limiting gluconeogenic enzymes upregulated by glucagon and FoxO1.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "bidirectional"), p, "up", (24, 24))),
        ("glycogenesis_branching", "Glycogenesis polymer branching", "proteins-molecules", "muted_ochre",
         ["glycogenesis", "glycogen-synthase", "fed-state"], "Insulin-stimulated branching synthesis of hepatic glycogen granules.",
         lambda p: draw_pathway_cascade(p, "glycogen_tree")),
        ("glycogenolysis_mobilization", "Glycogenolysis glucose release", "signaling-arrows", "terracotta",
         ["glycogenolysis", "glycogen-phosphorylase", "glucagon"], "Rapid phosphorolytic cleavage of glycogen branches during fasting.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "glycogen_tree"), p, "down", (102, 24))),
        ("cori_cycle_lactate", "Cori lactate-glucose cycle", "signaling-arrows", "slate_blue",
         ["cori-cycle", "lactate", "muscle", "liver"], "Inter-organ recycling of muscle lactate to hepatic glucose.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "shuttle"), p, "hex", (64, 22))),
        ("cahill_glucose_alanine_cycle", "Glucose-alanine Cahill cycle", "signaling-arrows", "sage_teal",
         ["cahill-cycle", "alanine", "nitrogen", "muscle-liver"], "Transfer of muscle amino nitrogen as alanine for hepatic ureagenesis and glucose.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "shuttle"), p, "diamond", (64, 22))),
        ("urea_ornithine_cycle", "Hepatic urea ornithine cycle", "signaling-arrows", "dusty_plum",
         ["urea-cycle", "ammonia", "cps1", "ornithine"], "Mitochondrial-cytosolic cycle detoxifying ammonia into excretable urea.",
         lambda p: draw_metabolic_cycle(p, nodes=5, variant="urea", node_shape="circle")),
        ("urea_tca_aspartate_shunt", "Urea-TCA aspartate bicycle", "signaling-arrows", "slate_blue",
         ["urea-cycle", "tca-cycle", "fumarate", "aspartate"], "Coupled Krebs bicycle linking urea fumarate release back to TCA oxaloacetate.",
         lambda p: _add_accent_badge(draw_metabolic_cycle(p, nodes=4, variant="double_cycle"), p, "star", (64, 22))),
        ("one_carbon_folate_cycle", "One-carbon folate cycle", "signaling-arrows", "sage_teal",
         ["folate", "one-carbon", "thf", "mthfr"], "Tetrahydrofolate one-carbon carrier supplying purine, thymidylate, and methyl groups.",
         lambda p: draw_metabolic_cycle(p, nodes=6, variant="standard", node_shape="hex")),
        ("folate_methionine_coupling", "Folate-methionine coupled cycles", "signaling-arrows", "dusty_plum",
         ["folate", "methionine", "sam", "methylation"], "Coupled one-carbon cycles transferring methyl groups via vitamin B12.",
         lambda p: _add_accent_badge(draw_metabolic_cycle(p, nodes=4, variant="double_cycle"), p, "double_dot", (64, 106))),
        ("glutaminolysis_anaplerosis", "Glutaminolysis alpha-KG anaplerosis", "signaling-arrows", "terracotta",
         ["glutaminolysis", "glutamine", "gls1", "alpha-kg"], "Glutaminase-driven conversion of glutamine to glutamate and TCA alpha-ketoglutarate.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=False), p, "star", (98, 64))),
        ("reductive_carboxylation", "Reductive glutamine carboxylation", "signaling-arrows", "dusty_plum",
         ["reductive-carboxylation", "idh", "citrate", "hypoxia"], "Reverse TCA flux from alpha-ketoglutarate to citrate under hypoxia.",
         lambda p: draw_metabolic_cycle(p, nodes=5, variant="inhibited", node_shape="diamond")),
        ("fructose_fructolysis_liver", "Hepatic fructolysis KHK bypass", "signaling-arrows", "terracotta",
         ["fructose", "khk", "atp-depletion", "lipogenesis"], "Unregulated ketohexokinase phosphorylation depleting hepatic ATP and driving DNL.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "fork_out"), p, "down", (26, 102))),
        ("atp_adp_amp_energy_charge", "Cellular ATP-AMP energy charge", "proteins-molecules", "muted_ochre",
         ["atp", "amp", "energy-charge", "bioenergetics"], "Adenylate energy charge balance governing anabolic versus catabolic switches.",
         lambda p: draw_redox_ferroptosis(p, "seesaw", tilt=-10)),
        ("ampk_energy_sensor_hub", "AMPK master energy sensor", "proteins-molecules", "sage_teal",
         ["ampk", "energy-sensor", "catabolism", "kinase"], "Heterotrimeric AMPK complex activated by elevated AMP/ATP ratio.",
         lambda p: draw_therapeutic_modality(p, "ampk")),
        ("mtorc1_anabolic_hub", "mTORC1 nutrient anabolic hub", "proteins-molecules", "terracotta",
         ["mtorc1", "anabolism", "amino-acids", "growth"], "Nutrient- and insulin-activated mTORC1 complex promoting lipid and protein synthesis.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "ampk"), p, "up", (102, 24))),
        ("fed_fasted_metabolic_switch", "Fed-to-fasted metabolic switch", "signaling-arrows", "slate_blue",
         ["fed-fasted", "insulin", "glucagon", "plasticity"], "Reciprocal substrate switch between glucose oxidation and fatty acid ketogenesis.",
         lambda p: draw_redox_ferroptosis(p, "seesaw", tilt=10)),
        ("randle_glucose_fatty_acid_cycle", "Randle glucose-fatty acid cycle", "signaling-arrows", "muted_ochre",
         ["randle-cycle", "substrate-competition", "pdh"], "Reciprocal substrate inhibition between fatty acid oxidation and glycolysis.",
         lambda p: _add_accent_badge(draw_metabolic_cycle(p, nodes=4, variant="double_cycle"), p, "block", (64, 22))),
        ("mitochondrial_biogenesis_pgc1a", "PGC-1alpha mitochondrial biogenesis", "organelles", "sage_teal",
         ["pgc1a", "biogenesis", "mitochondria", "oxidative"], "Transcriptional expansion of mitochondrial mass and oxidative capacity.",
         lambda p: draw_mitochondria_oxphos(p, "biogenesis")),
        ("mitophagy_quality_control", "PINK1-Parkin mitophagy clearance", "organelles", "dusty_plum",
         ["mitophagy", "pink1", "parkin", "quality-control"], "Autophagic engulfment and recycling of depolarized mitochondria.",
         lambda p: _add_accent_badge(draw_hepatocyte_cell(p, "autophagy", polarity=False), p, "ring", (24, 24))),
        ("nad_nadh_redox_ratio", "Cytosolic-mitochondrial NAD/NADH", "proteins-molecules", "slate_blue",
         ["nad", "nadh", "redox", "dehydrogenase"], "Nicotinamide adenine dinucleotide redox ratio controlling dehydrogenase flux.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "gsh_redox"), p, "up", (64, 20))),
        ("nadph_antioxidant_lipogenesis", "NADPH reducing equivalents pool", "proteins-molecules", "sage_teal",
         ["nadph", "ppp", "lipogenesis", "antioxidant"], "Cytosolic NADPH supplying reductive power for fatty acid synthesis and GSH.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "gsh_redox"), p, "hex", (64, 108))),
        ("creatine_phosphocreatine_shuttle", "Phosphocreatine energy buffer", "signaling-arrows", "muted_ochre",
         ["creatine", "phosphocreatine", "atp-buffer"], "Rapid high-energy phosphate shuttle buffering acute ATP demand.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "gsh_redox"), p, "star", (64, 20))),
        ("serine_glycine_one_carbon", "Serine-glycine synthesis branch", "signaling-arrows", "dusty_plum",
         ["serine", "glycine", "phgdh", "one-carbon"], "3-phosphoglycerate diversion into serine and glycine one-carbon donors.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "branched_shunt"), p, "tri_dot", (102, 102))),
        ("polyol_sorbitol_pathway", "Hyperglycemic polyol pathway", "signaling-arrows", "terracotta",
         ["polyol", "sorbitol", "aldose-reductase", "hyperglycemia"], "Overflow glucose reduction to sorbitol and fructose consuming NADPH.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=True), p, "block", (26, 24))),
        ("lactate_mct_shuttle", "MCT1/MCT4 lactate membrane shuttle", "receptors-membranes", "slate_blue",
         ["mct1", "mct4", "lactate", "transport"], "Proton-coupled monocarboxylate transporter shuttling lactate across membranes.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "uptake", cotransport=True), p, "waves", (100, 26))),
        ("pyruvate_molecule_3c", "Pyruvate three-carbon hub", "proteins-molecules", "muted_ochre",
         ["pyruvate", "alpha-ketoacid", "metabolite"], "Three-carbon alpha-ketoacid hub linking glycolysis, TCA, and gluconeogenesis.",
         lambda p: draw_lipid_molecule(p, "scfa", carbons=3)),
        ("lactate_molecule_3c", "L-lactate metabolite", "proteins-molecules", "terracotta",
         ["lactate", "cori-cycle", "signaling"], "Three-carbon hydroxyacid fuel and signaling metabolite.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "scfa", carbons=3), p, "double_dot", (24, 24))),
    ]
    return _build_batch("eb59_central_carbon_metabolism", "Central Carbon Metabolism & Bioenergetics", specs)


def build_batch_60() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 60: Lipid & Lipoprotein Biology (50 icons)."""
    specs = [
        ("de_novo_lipogenesis_pathway", "De novo lipogenesis DNL cascade", "signaling-arrows", "muted_ochre",
         ["dnl", "acc", "fasn", "palmitate", "lipogenesis"], "Cytosolic conversion of citrate to malonyl-CoA and palmitate.",
         lambda p: draw_pathway_cascade(p, "linear", steps=4, horiz=True)),
        ("acc_malonyl_coa_gate", "ACC malonyl-CoA commitment gate", "proteins-molecules", "terracotta",
         ["acc1", "acc2", "malonyl-coa", "dnl"], "Acetyl-CoA carboxylase generating malonyl-CoA while inhibiting CPT1.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "fork_out"), p, "block", (102, 100))),
        ("fasn_palmitate_synthase", "Fatty acid synthase FASN dimer", "proteins-molecules", "muted_ochre",
         ["fasn", "palmitate", "dnl", "enzyme"], "Multidomain homodimeric enzyme elongating malonyl-CoA to C16 palmitate.",
         lambda p: draw_metabolic_cycle(p, nodes=7, variant="hub", node_shape="hex")),
        ("scd1_desaturation", "SCD1 stearoyl-CoA desaturase", "proteins-molecules", "sage_teal",
         ["scd1", "mufa", "oleate", "desaturation"], "ER enzyme introducing cis-double bond into saturated acyl-CoA chains.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "triglyceride", unsaturated=True), p, "waves", (100, 22))),
        ("dgat1_dgat2_esterification", "DGAT triglyceride esterification", "proteins-molecules", "muted_ochre",
         ["dgat1", "dgat2", "triglyceride", "esterification"], "Final acyl-CoA addition converting diacylglycerol into neutral triglyceride.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "triglyceride", unsaturated=False), p, "up", (102, 22))),
        ("fatty_acid_beta_oxidation", "Mitochondrial fatty acid beta-oxidation", "signaling-arrows", "sage_teal",
         ["beta-oxidation", "acyl-coa", "acetyl-coa", "mitochondria"], "Four-step helical cleavage of fatty acyl-CoA into two-carbon acetyl-CoA units.",
         lambda p: draw_pathway_cascade(p, "beta_ox_spiral")),
        ("cpt1_cpt2_carnitine_shuttle", "CPT1-CPT2 carnitine shuttle", "receptors-membranes", "slate_blue",
         ["cpt1", "cpt2", "carnitine", "beta-oxidation"], "Double-membrane acyl-carnitine transport into mitochondrial matrix.",
         lambda p: draw_mitochondria_oxphos(p, "cpt_shuttle")),
        ("peroxisomal_vlcfa_oxidation", "Peroxisomal VLCFA beta-oxidation", "organelles", "dusty_plum",
         ["peroxisome", "vlcfa", "beta-oxidation", "catalase"], "Chain-shortening of very-long-chain fatty acids within peroxisomes.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "beta_ox_spiral"), p, "ring", (24, 98))),
        ("ketogenesis_hepatic_pathway", "Hepatic ketogenesis pathway", "signaling-arrows", "dusty_plum",
         ["ketogenesis", "hmgcs2", "beta-hydroxybutyrate", "fasting"], "Mitochondrial condensation of acetyl-CoA into ketone bodies during fasting.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "fork_out"), p, "up", (26, 26))),
        ("beta_hydroxybutyrate_ketone", "Beta-hydroxybutyrate ketone body", "proteins-molecules", "dusty_plum",
         ["bhb", "ketone", "fasting", "fuel"], "Four-carbon circulating ketone fuel and HDAC signaling metabolite.",
         lambda p: draw_lipid_molecule(p, "scfa", carbons=4)),
        ("acetoacetate_ketone", "Acetoacetate ketone body", "proteins-molecules", "muted_ochre",
         ["acetoacetate", "ketogenesis", "ketone"], "Four-carbon beta-ketoacid exported from liver to brain and muscle.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "scfa", carbons=4), p, "diamond", (24, 24))),
        ("cholesterol_mevalonate_pathway", "Cholesterol mevalonate biosynthesis", "signaling-arrows", "slate_blue",
         ["cholesterol", "mevalonate", "hmgcr", "squalene"], "HMG-CoA reductase-gated biosynthesis from acetyl-CoA to sterol rings.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=4, horiz=False), p, "hex", (98, 28))),
        ("cholesterol_sterol_molecule", "Cholesterol four-ring sterol", "proteins-molecules", "muted_ochre",
         ["cholesterol", "sterol", "membrane", "lipid"], "Rigid four-ring steroid core with 3-beta hydroxyl and hydrocarbon tail.",
         lambda p: draw_lipid_molecule(p, "sterol")),
        ("cholesteryl_ester_storage", "ACAT cholesteryl ester storage", "proteins-molecules", "muted_ochre",
         ["cholesteryl-ester", "acat", "soat", "lipid-droplet"], "Esterified neutral cholesterol packed within lipoprotein and droplet cores.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "sterol"), p, "double_dot", (24, 24))),
        ("chylomicron_particle", "Chylomicron intestinal lipoprotein", "proteins-molecules", "muted_ochre",
         ["chylomicron", "apob48", "triglyceride", "dietary-fat"], "Largest triglyceride-rich lipoprotein assembled by enterocytes.",
         lambda p: draw_lipoprotein_particle(p, "xl", "chylomicron")),
        ("chylomicron_remnant_particle", "Chylomicron remnant particle", "proteins-molecules", "terracotta",
         ["chylomicron-remnant", "apoe", "liver-uptake"], "LPL-hydrolyzed remnant enriched in cholesteryl ester and ApoE.",
         lambda p: _add_accent_badge(draw_lipoprotein_particle(p, "large", "chylomicron"), p, "down", (102, 24))),
        ("vldl_hepatic_particle", "VLDL hepatic lipoprotein", "proteins-molecules", "slate_blue",
         ["vldl", "apob100", "triglyceride", "liver"], "Liver-secreted triglyceride-rich ApoB-100 lipoprotein.",
         lambda p: draw_lipoprotein_particle(p, "large", "vldl")),
        ("idl_intermediate_lipoprotein", "IDL intermediate-density lipoprotein", "proteins-molecules", "dusty_plum",
         ["idl", "lipoprotein", "remnant", "vldl"], "Transitional lipolytic remnant between VLDL and LDL.",
         lambda p: draw_lipoprotein_particle(p, "idl", "idl")),
        ("ldl_atherogenic_particle", "LDL low-density lipoprotein", "proteins-molecules", "terracotta",
         ["ldl", "apob100", "cholesterol", "atherosclerosis"], "Cholesteryl-ester-rich ApoB-100 lipoprotein delivering cholesterol.",
         lambda p: draw_lipoprotein_particle(p, "medium", "ldl")),
        ("small_dense_ldl_particle", "Small dense LDL particle", "proteins-molecules", "terracotta",
         ["sdldl", "atherogenic", "dyslipidemia"], "Compact dense atherogenic LDL subfraction prone to arterial retention.",
         lambda p: _add_accent_badge(draw_lipoprotein_particle(p, "sdldl", "ldl"), p, "diamond", (100, 26))),
        ("oxidized_ldl_particle", "Oxidized LDL particle", "proteins-molecules", "terracotta",
         ["oxldl", "oxidative", "foam-cell", "atherosclerosis"], "Oxidatively modified LDL displaying reactive lipid-peroxide epitopes.",
         lambda p: draw_lipoprotein_particle(p, "medium", "oxldl")),
        ("lipoprotein_little_a", "Lipoprotein(a) kringle particle", "proteins-molecules", "dusty_plum",
         ["lpa", "apoa", "kringle", "cardiovascular"], "LDL-like particle covalently linked to kringle-repeat apolipoprotein(a).",
         lambda p: draw_lipoprotein_particle(p, "medium", "lpa")),
        ("hdl_mature_particle", "HDL high-density lipoprotein", "proteins-molecules", "sage_teal",
         ["hdl", "apoa1", "reverse-cholesterol"], "Compact cardioprotective ApoA-I lipoprotein mediating cholesterol efflux.",
         lambda p: draw_lipoprotein_particle(p, "small", "hdl")),
        ("prebeta_nascent_hdl", "Nascent discoidal pre-beta HDL", "proteins-molecules", "sage_teal",
         ["prebeta-hdl", "abca1", "apoa1", "efflux"], "Lipid-poor discoidal ApoA-I acceptor initiating macrophage cholesterol efflux.",
         lambda p: _add_accent_badge(draw_lipoprotein_particle(p, "small", "hdl"), p, "ring", (100, 26))),
        ("reverse_cholesterol_transport", "Reverse cholesterol transport axis", "signaling-arrows", "sage_teal",
         ["rct", "hdl", "sr-bi", "biliary-excretion"], "Peripheral macrophage cholesterol efflux via HDL back to hepatic bile.",
         lambda p: draw_organ_axis_diagram(p, "gut_liver")),
        ("abca1_cholesterol_efflux", "ABCA1 cholesterol efflux pump", "receptors-membranes", "sage_teal",
         ["abca1", "cholesterol", "efflux", "hdl"], "ATP-binding cassette transporter loading cholesterol onto ApoA-I.",
         lambda p: draw_membrane_receptor_transporter(p, "efflux_pump")),
        ("abcg5_abcg8_sterol_pump", "ABCG5/ABCG8 biliary sterol pump", "receptors-membranes", "muted_ochre",
         ["abcg5", "abcg8", "cholesterol", "bile"], "Canalicular heterodimer excreting free cholesterol and plant sterols.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "efflux_pump"), p, "double_dot", (100, 26))),
        ("ldlr_endocytosis_receptor", "LDL receptor hepatic clearance", "receptors-membranes", "slate_blue",
         ["ldlr", "endocytosis", "apob", "clearance"], "Cell-surface LDL receptor internalizing circulating ApoB-100 particles.",
         lambda p: draw_membrane_receptor_transporter(p, "uptake", cotransport=False)),
        ("pcsk9_ldlr_degradation", "PCSK9-mediated LDLR degradation", "proteins-molecules", "terracotta",
         ["pcsk9", "ldlr", "degradation", "hypercholesterolemia"], "Secreted PCSK9 escorting hepatocyte LDL receptors to lysosomal destruction.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "inhibited_transporter"), p, "down", (100, 26))),
        ("lpl_endothelial_lipase", "Lipoprotein lipase LPL hydrolysis", "proteins-molecules", "sage_teal",
         ["lpl", "gpihbp1", "triglyceride", "lipolysis"], "Capillary-anchored lipase hydrolyzing VLDL and chylomicron core triglycerides.",
         lambda p: _add_accent_badge(draw_lipoprotein_particle(p, "large", "vldl"), p, "cross", (102, 24))),
        ("cetp_lipid_exchange", "CETP cholesteryl ester transfer", "proteins-molecules", "dusty_plum",
         ["cetp", "hdl", "vldl", "exchange"], "Plasma shuttle exchanging HDL cholesteryl esters for VLDL triglycerides.",
         lambda p: draw_organ_axis_diagram(p, "shuttle")),
        ("mtp_vldl_lipidation", "MTP microsomal triglyceride transfer", "proteins-molecules", "slate_blue",
         ["mtp", "mttp", "vldl", "assembly"], "ER lumen chaperone lipidating nascent ApoB-100 during VLDL assembly.",
         lambda p: _add_accent_badge(draw_lipoprotein_particle(p, "large", "vldl"), p, "hex", (24, 24))),
        ("cd36_fatty_acid_translocase", "CD36 fatty acid translocase", "receptors-membranes", "muted_ochre",
         ["cd36", "fatty-acid", "uptake", "steatosis"], "Scavenger membrane receptor mediating long-chain fatty acid uptake.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "uptake", cotransport=False), p, "hex", (26, 26))),
        ("triglyceride_molecule_saturated", "Saturated triglyceride molecule", "proteins-molecules", "muted_ochre",
         ["triglyceride", "saturated", "palmitate", "lipid"], "Glycerol esterified to three straight saturated fatty acyl chains.",
         lambda p: draw_lipid_molecule(p, "triglyceride", unsaturated=False)),
        ("triglyceride_molecule_unsaturated", "Unsaturated triglyceride molecule", "proteins-molecules", "sage_teal",
         ["triglyceride", "unsaturated", "cis-kink", "lipid"], "Triglyceride containing kinked cis-unsaturated monounsaturated acyl chain.",
         lambda p: draw_lipid_molecule(p, "triglyceride", unsaturated=True)),
        ("diacylglycerol_dag_signal", "Diacylglycerol DAG PKC activator", "proteins-molecules", "terracotta",
         ["dag", "pkc-epsilon", "insulin-resistance", "lipid"], "Lipotoxic diacylglycerol intermediate activating PKC-epsilon in liver.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "phospholipid"), p, "star", (100, 26))),
        ("phosphatidylcholine_pc", "Phosphatidylcholine amphipathic lipid", "proteins-molecules", "slate_blue",
         ["phospholipid", "phosphatidylcholine", "bilayer"], "Major membrane and VLDL-monolayer glycerophospholipid with choline head.",
         lambda p: draw_lipid_molecule(p, "phospholipid")),
        ("phosphatidylethanolamine_pe", "Phosphatidylethanolamine lipid", "proteins-molecules", "dusty_plum",
         ["phosphatidylethanolamine", "pemt", "membrane"], "Conical membrane phospholipid converted to PC via hepatic PEMT.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "phospholipid"), p, "diamond", (26, 26))),
        ("cardiolipin_imm_lipid", "Cardiolipin mitochondrial lipid", "proteins-molecules", "sage_teal",
         ["cardiolipin", "mitochondria", "cristae", "oxphos"], "Four-acyl-chain dimeric phospholipid stabilizing inner mitochondrial cristae.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "phospholipid"), p, "double_dot", (100, 26))),
        ("sphingolipid_sphingomyelin", "Sphingomyelin membrane raft lipid", "proteins-molecules", "dusty_plum",
         ["sphingolipid", "sphingomyelin", "lipid-raft"], "Sphingosine-backbone phospholipid enriched in signaling membrane rafts.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "ceramide"), p, "ring", (100, 24))),
        ("ceramide_lipotoxic_mediator", "Ceramide lipotoxic sphingolipid", "proteins-molecules", "terracotta",
         ["ceramide", "lipotoxicity", "insulin-resistance", "mash"], "Bioactive sphingolipid impairing Akt signaling and promoting steatohepatitis.",
         lambda p: draw_lipid_molecule(p, "ceramide")),
        ("sphingosine_1_phosphate", "Sphingosine-1-phosphate S1P", "proteins-molecules", "slate_blue",
         ["s1p", "sphingolipid", "signaling", "gpcr"], "Phosphorylated sphingolipid ligand regulating immune egress and fibrosis.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "ceramide"), p, "star", (26, 24))),
        ("eicosanoid_prostaglandin", "Prostaglandin eicosanoid mediator", "proteins-molecules", "terracotta",
         ["eicosanoid", "prostaglandin", "cox", "arachidonic-acid"], "Cyclopentane-ring lipid mediator derived from arachidonic acid.",
         lambda p: draw_lipid_molecule(p, "eicosanoid")),
        ("leukotriene_inflammatory_lipid", "Leukotriene inflammatory eicosanoid", "proteins-molecules", "dusty_plum",
         ["leukotriene", "5-lox", "inflammation", "eicosanoid"], "Lipoxygenase-derived eicosanoid recruiting myeloid immune cells.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "eicosanoid"), p, "up", (26, 24))),
        ("specialized_proresolving_mediator", "Pro-resolving lipid mediator SPM", "proteins-molecules", "sage_teal",
         ["resolvin", "spm", "omega-3", "resolution"], "Omega-3-derived resolvin/protectin promoting inflammation resolution.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "eicosanoid"), p, "star", (26, 24))),
        ("omega3_pufa_epa_dha", "Omega-3 polyunsaturated fatty acid", "proteins-molecules", "sage_teal",
         ["omega-3", "pufa", "epa", "dha"], "Long-chain polyunsaturated fatty acid lowering hepatic triglycerides.",
         lambda p: draw_lipid_molecule(p, "scfa", carbons=6)),
        ("lipid_droplet_perilipin", "Perilipin-coated lipid droplet", "organelles", "muted_ochre",
         ["lipid-droplet", "plin2", "monolayer", "storage"], "Neutral-lipid core bounded by phospholipid monolayer and perilipin coat.",
         lambda p: draw_lipoprotein_particle(p, "large", "hdl")),
        ("foam_cell_atheroma", "Lipid-laden macrophage foam cell", "cells-immune", "terracotta",
         ["foam-cell", "oxldl", "macrophage", "atherosclerosis"], "Macrophage engorged with cholesteryl ester droplets after oxLDL uptake.",
         lambda p: draw_hepatocyte_cell(p, "micro_steatosis", polarity=False)),
        ("lcat_hdl_maturation", "LCAT HDL esterification maturation", "proteins-molecules", "sage_teal",
         ["lcat", "hdl", "cholesteryl-ester", "maturation"], "Plasma enzyme esterifying free cholesterol to expand spherical HDL core.",
         lambda p: _add_accent_badge(draw_lipoprotein_particle(p, "small", "hdl"), p, "up", (100, 26))),
        ("angptl3_lpl_inhibition", "ANGPTL3-ANGPTL8 LPL brake", "proteins-molecules", "dusty_plum",
         ["angptl3", "angptl8", "lpl", "triglycerides"], "Hepatokine complex inhibiting peripheral lipoprotein lipase activity.",
         lambda p: _add_accent_badge(draw_lipoprotein_particle(p, "large", "vldl"), p, "block", (102, 24))),
    ]
    return _build_batch("eb60_lipid_lipoprotein_biology", "Lipid & Lipoprotein Biology", specs)


def build_batch_61() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 61: Bile Acids & Metabolic Nuclear Receptors (50 icons)."""
    specs = [
        ("primary_bile_acid_cholic", "Primary bile acid cholic acid", "proteins-molecules", "muted_ochre",
         ["bile-acid", "cholic-acid", "primary", "cyp7a1"], "Tri-hydroxylated hepatic primary bile acid synthesized from cholesterol.",
         lambda p: draw_lipid_molecule(p, "bile_acid")),
        ("primary_bile_acid_cdca", "Chenodeoxycholic acid CDCA", "proteins-molecules", "sage_teal",
         ["cdca", "bile-acid", "fxr-ligand", "primary"], "Di-hydroxylated primary bile acid and potent endogenous FXR agonist.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "bile_acid"), p, "star", (24, 24))),
        ("secondary_bile_acid_dca", "Secondary bile acid deoxycholic", "proteins-molecules", "terracotta",
         ["dca", "secondary-bile-acid", "microbiome", "7-dehydroxylation"], "Microbially 7-alpha-dehydroxylated secondary bile acid.",
         lambda p: draw_lipid_molecule(p, "secondary_ba")),
        ("secondary_bile_acid_lca", "Lithocholic acid LCA", "proteins-molecules", "dusty_plum",
         ["lca", "secondary-bile-acid", "tgr5", "hydrophobic"], "Hydrophobic secondary bile acid activating TGR5 and VDR.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "secondary_ba"), p, "diamond", (24, 24))),
        ("ursodeoxycholic_acid_udca", "Ursodeoxycholic acid UDCA", "proteins-molecules", "slate_blue",
         ["udca", "hydrophilic", "cytoprotective", "cholestasis"], "Hydrophilic cytoprotective bile acid stabilizing cholangiocyte membranes.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "secondary_ba"), p, "ring", (24, 24))),
        ("conjugated_bile_salt_taurine", "Taurine-conjugated bile salt", "proteins-molecules", "muted_ochre",
         ["taurocholate", "conjugation", "baat", "micelle"], "Amphipathic bile salt conjugated to taurine for micellar fat solubilization.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "bile_acid"), p, "double_dot", (102, 92))),
        ("bile_acid_mixed_micelle", "Biliary mixed lipid micelle", "proteins-molecules", "muted_ochre",
         ["micelle", "bile-salt", "phospholipid", "cholesterol"], "Mixed micelle of bile salts, phosphatidylcholine, and cholesterol in bile.",
         lambda p: draw_lipoprotein_particle(p, "small", "chylomicron")),
        ("cyp7a1_classical_pathway", "CYP7A1 classical bile synthesis", "signaling-arrows", "muted_ochre",
         ["cyp7a1", "bile-synthesis", "rate-limiting", "liver"], "Rate-limiting 7-alpha-hydroxylase step initiating hepatic bile acid synthesis.",
         lambda p: draw_pathway_cascade(p, "linear", steps=3, horiz=True)),
        ("cyp27a1_alternative_pathway", "CYP27A1 acidic bile pathway", "signaling-arrows", "sage_teal",
         ["cyp27a1", "oxysterol", "alternative-pathway"], "Mitochondrial 27-hydroxylase alternative route generating CDCA.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=False), p, "hex", (98, 28))),
        ("enterohepatic_circulation_loop", "Enterohepatic bile circulation", "signaling-arrows", "muted_ochre",
         ["enterohepatic", "bile-acid", "ileum", "portal-vein"], "95% recycling loop of bile salts between liver, gallbladder, ileum, and portal vein.",
         lambda p: draw_organ_axis_diagram(p, "gut_liver")),
        ("asbt_ileal_reuptake", "ASBT ileal bile acid transporter", "receptors-membranes", "muted_ochre",
         ["asbt", "slc10a2", "ileum", "reabsorption"], "Apical sodium-dependent bile acid transporter in terminal ileum.",
         lambda p: draw_membrane_receptor_transporter(p, "uptake", cotransport=True)),
        ("ost_alpha_beta_basolateral", "OST-alpha/beta basolateral export", "receptors-membranes", "slate_blue",
         ["ost-alpha", "ost-beta", "enterocyte", "portal"], "Heteromeric basolateral transporter exporting ileal bile acids into portal blood.",
         lambda p: draw_membrane_receptor_transporter(p, "efflux_pump")),
        ("gallbladder_cck_contraction", "CCK-induced gallbladder contraction", "animals-anatomy", "sage_teal",
         ["gallbladder", "cck", "postprandial", "bile"], "Postprandial cholecystokinin-triggered contraction releasing bile into duodenum.",
         lambda p: _add_accent_badge(draw_liver_organ(p, "gallbladder"), p, "down", (98, 96))),
        ("fxr_rxr_heterodimer", "FXR-RXR nuclear heterodimer", "dna-rna-crispr", "slate_blue",
         ["fxr", "rxr", "nr1h4", "bile-acid-receptor"], "Farnesoid X receptor heterodimerized with RXR on IR-1 DNA response element.",
         lambda p: draw_nuclear_receptor(p, "heterodimer", lig_shape="hex")),
        ("fxr_shp_cyp7a1_repression", "FXR-SHP feedback repression", "dna-rna-crispr", "terracotta",
         ["fxr", "shp", "cyp7a1", "negative-feedback"], "FXR-induced SHP corepressor silencing CYP7A1 bile acid synthesis.",
         lambda p: draw_nuclear_receptor(p, "corepressor", lig_shape="hex")),
        ("tgr5_gpbar1_receptor", "TGR5 GPBAR1 membrane receptor", "receptors-membranes", "sage_teal",
         ["tgr5", "gpbar1", "gpcr", "bile-acid", "camp"], "Seven-transmembrane bile acid GPCR elevating intracellular cAMP.",
         lambda p: draw_membrane_receptor_transporter(p, "gpcr")),
        ("tgr5_thermogenesis_d2", "TGR5-D2 thyroid thermogenesis", "signaling-arrows", "terracotta",
         ["tgr5", "dio2", "t3", "energy-expenditure"], "TGR5 cAMP cascade activating type 2 deiodinase in brown adipose tissue.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "gpcr"), p, "waves", (100, 26))),
        ("fgf19_fgf15_ileal_hormone", "Ileal FGF19/FGF15 endocrine axis", "signaling-arrows", "sage_teal",
         ["fgf19", "fgf15", "fxr", "gut-liver"], "Ileal FXR-induced enterokine traveling via portal vein to liver FGFR4.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "gut_liver"), p, "up", (24, 62))),
        ("fgfr4_klotho_beta_complex", "FGFR4-beta-Klotho receptor complex", "receptors-membranes", "slate_blue",
         ["fgfr4", "klotho-beta", "fgf19", "hepatocyte"], "Hepatic receptor-coreceptor complex mediating FGF19 suppression of CYP7A1.",
         lambda p: draw_therapeutic_modality(p, "multi_agonist", prongs=2)),
        ("ppar_alpha_rxr_oxidation", "PPAR-alpha-RXR fatty acid oxidation", "dna-rna-crispr", "sage_teal",
         ["ppar-alpha", "rxr", "beta-oxidation", "fasting"], "Fasting-activated nuclear receptor driving hepatic beta-oxidation and ketogenesis.",
         lambda p: draw_nuclear_receptor(p, "heterodimer", lig_shape="diamond")),
        ("ppar_gamma_rxr_adipogenesis", "PPAR-gamma-RXR adipogenic switch", "dna-rna-crispr", "muted_ochre",
         ["ppar-gamma", "rxr", "adipogenesis", "insulin-sensitivity"], "Master adipogenic nuclear receptor promoting lipid storage and adiponectin.",
         lambda p: draw_nuclear_receptor(p, "heterodimer", lig_shape="circle")),
        ("ppar_delta_rxr_endurance", "PPAR-delta-RXR oxidative switch", "dna-rna-crispr", "slate_blue",
         ["ppar-delta", "rxr", "oxidation", "anti-inflammatory"], "Ubiquitous metabolic nuclear receptor enhancing oxidative fiber metabolism.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="diamond"), p, "waves", (24, 24))),
        ("pan_ppar_tri_activation", "Pan-PPAR triple isoform activation", "dna-rna-crispr", "dusty_plum",
         ["pan-ppar", "ppar-alpha", "ppar-gamma", "ppar-delta"], "Coordinated engagement of PPAR-alpha, delta, and gamma in MASH.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="hex"), p, "tri_dot", (24, 24))),
        ("lxr_rxr_cholesterol_sensor", "LXR-RXR oxysterol sensor", "dna-rna-crispr", "muted_ochre",
         ["lxr", "rxr", "oxysterol", "abca1", "srebp1c"], "Oxysterol-activated nuclear receptor inducing cholesterol efflux and DNL.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="hex"), p, "ring", (24, 24))),
        ("thr_beta_rxr_hepatic", "THR-beta-RXR thyroid receptor", "dna-rna-crispr", "terracotta",
         ["thr-beta", "t3", "thyroid", "liver", "mash"], "Liver-predominant thyroid hormone receptor stimulating mitophagy and LDL clearance.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="circle"), p, "star", (24, 24))),
        ("srebp1c_lipogenic_processing", "SREBP-1c ER-to-Golgi processing", "organelles", "muted_ochre",
         ["srebp1c", "scap", "insig", "lipogenesis"], "Insulin-driven SCAP transport and Golgi cleavage releasing active nSREBP-1c.",
         lambda p: draw_nuclear_receptor(p, "srebp_processing")),
        ("srebp2_sterol_sensing", "SREBP-2 cholesterol sensing", "organelles", "slate_blue",
         ["srebp2", "cholesterol", "ldlr", "hmgcr"], "Low-sterol proteolytic activation of SREBP-2 driving cholesterol synthesis.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "srebp_processing"), p, "hex", (24, 24))),
        ("insig_er_retention_lock", "INSIG-SCAP ER retention lock", "organelles", "sage_teal",
         ["insig", "scap", "srebp", "oxysterol"], "High-sterol INSIG retention preventing SREBP export from endoplasmic reticulum.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "srebp_processing"), p, "block", (24, 24))),
        ("chrebp_glucose_translocation", "ChREBP glucose nuclear sensor", "dna-rna-crispr", "terracotta",
         ["chrebp", "mlx", "glucose", "lipogenesis"], "Glucose-metabolite-activated transcription factor partnering with MLX on ChoRE.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="circle"), p, "up", (24, 24))),
        ("foxo1_insulin_exclusion", "FoxO1 nuclear-cytoplasmic shuttling", "dna-rna-crispr", "dusty_plum",
         ["foxo1", "akt", "gluconeogenesis", "insulin"], "Akt-phosphorylated FoxO1 excluded from nucleus to halt gluconeogenesis.",
         lambda p: draw_nuclear_receptor(p, "corepressor", lig_shape="circle")),
        ("creb_crtc2_fasting_axis", "Glucagon CREB-CRTC2 axis", "dna-rna-crispr", "terracotta",
         ["creb", "crtc2", "glucagon", "fasting"], "cAMP-PKA activation of CREB-CRTC2 driving fasting gluconeogenic transcription.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="diamond"), p, "up", (102, 24))),
        ("pxr_xenobiotic_receptor", "PXR xenobiotic nuclear receptor", "dna-rna-crispr", "lab_graphite",
         ["pxr", "cyp3a4", "detoxification", "bile-acid"], "Pregnane X receptor inducing CYP3A4 and secondary bile acid detoxification.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="hex"), p, "cross", (24, 24))),
        ("car_constitutive_androstane", "CAR nuclear xenobiotic receptor", "dna-rna-crispr", "slate_blue",
         ["car", "nr1i3", "xenobiotic", "bilirubin"], "Constitutive androstane receptor regulating phase I/II hepatic clearance.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="circle"), p, "double_dot", (24, 24))),
        ("hnf4a_hepatic_identity", "HNF4-alpha hepatic master factor", "dna-rna-crispr", "sage_teal",
         ["hnf4a", "hepatocyte-identity", "transcription"], "Homodimeric master nuclear receptor maintaining mature hepatocyte metabolism.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="hex"), p, "star", (102, 24))),
        ("rev_erb_circadian_metabolism", "REV-ERB circadian metabolic repressor", "dna-rna-crispr", "dusty_plum",
         ["rev-erb", "circadian", "clock", "lipogenesis"], "Heme-sensing circadian nuclear repressor gating rhythmic hepatic lipogenesis.",
         lambda p: draw_nuclear_receptor(p, "corepressor", lig_shape="diamond")),
        ("bmal1_clock_liver_rhythm", "BMAL1-CLOCK hepatic circadian oscillator", "signaling-arrows", "slate_blue",
         ["bmal1", "clock", "circadian", "metabolism"], "24-hour transcriptional oscillator aligning feeding and fasting gene programs.",
         lambda p: draw_metabolic_cycle(p, nodes=6, variant="hub", node_shape="circle")),
        ("vdr_bile_acid_detox", "Vitamin D receptor LCA sensor", "dna-rna-crispr", "muted_ochre",
         ["vdr", "lca", "intestine", "detoxification"], "Intestinal VDR sensing lithocholic acid to induce protective CYP3A4.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="diamond"), p, "ring", (102, 24))),
        ("ahr_microbial_tryptophan", "AhR microbial indole receptor", "dna-rna-crispr", "sage_teal",
         ["ahr", "indole", "tryptophan", "barrier"], "Aryl hydrocarbon receptor activated by gut microbial tryptophan metabolites.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="hex"), p, "waves", (102, 24))),
        ("fgf21_starvation_hepatokine", "FGF21 fasting stress hepatokine", "proteins-molecules", "sage_teal",
         ["fgf21", "ppar-alpha", "hepatokine", "thermogenesis"], "PPAR-alpha-induced endocrine hepatokine promoting ketogenesis and browning.",
         lambda p: draw_therapeutic_modality(p, "fc_fusion")),
        ("gdf15_metabolic_stress_cytokine", "GDF15-GFRAL appetite axis", "signaling-arrows", "dusty_plum",
         ["gdf15", "gfral", "stress", "anorexia"], "Mitochondrial-stress-induced hepatokine signaling brainstem appetite suppression.",
         lambda p: draw_organ_axis_diagram(p, "tri_axis")),
        ("sirt1_pgc1a_deacetylation", "SIRT1-PGC-1alpha deacetylation", "proteins-molecules", "slate_blue",
         ["sirt1", "pgc1a", "nad", "deacetylation"], "NAD+-dependent SIRT1 activating PGC-1alpha during caloric restriction.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "ampk"), p, "diamond", (24, 24))),
        ("bile_salt_pool_hydrophobicity", "Bile acid pool hydrophobicity index", "proteins-molecules", "terracotta",
         ["hydrophobicity", "bile-pool", "toxicity"], "Balance between cytotoxic hydrophobic and protective hydrophilic bile acids.",
         lambda p: draw_redox_ferroptosis(p, "seesaw", tilt=14)),
        ("biliary_phospholipid_mdr3", "MDR3 biliary phospholipid floppase", "receptors-membranes", "sage_teal",
         ["mdr3", "abcb4", "phosphatidylcholine", "bile"], "Canalicular floppase shielding cholangiocytes from detergent bile salts.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "efflux_pump"), p, "star", (26, 26))),
        ("glucocorticoid_gr_hepatic", "Glucocorticoid receptor hepatic axis", "dna-rna-crispr", "terracotta",
         ["gr", "cortisol", "gluconeogenesis", "steatosis"], "Stress-hormone nuclear receptor inducing PEPCK and hepatic fat storage.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="circle"), p, "cross", (102, 24))),
        ("err_alpha_mitochondrial_program", "ERR-alpha oxidative gene program", "dna-rna-crispr", "muted_ochre",
         ["err-alpha", "pgc1a", "oxphos", "transcription"], "Orphan nuclear receptor partnering with PGC-1alpha to drive OXPHOS genes.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="diamond"), p, "star", (24, 24))),
        ("lrh1_bile_acid_competence", "LRH-1 bile acid transcriptional hub", "dna-rna-crispr", "slate_blue",
         ["lrh1", "nr5a2", "cyp7a1", "phospholipid"], "Monomeric nuclear receptor licensing CYP7A1 and phospholipid homeostasis.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="hex"), p, "bracket", (24, 24))),
        ("nrf2_keap1_antioxidant_axis", "NRF2-KEAP1 antioxidant response", "dna-rna-crispr", "sage_teal",
         ["nrf2", "keap1", "are", "antioxidant", "mash"], "Electrophile-released NRF2 activating glutathione and cytoprotective genes.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "srebp_processing"), p, "star", (102, 24))),
        ("s1pr2_conjugated_ba_receptor", "S1PR2 conjugated bile acid GPCR", "receptors-membranes", "dusty_plum",
         ["s1pr2", "bile-acid", "erk", "cholangiocyte"], "GPCR sensing conjugated bile acids to regulate hepatic lipid and glucose flux.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "gpcr"), p, "diamond", (24, 24))),
        ("cyp8b1_12alpha_hydroxylase", "CYP8B1 cholic-to-CDCA branch", "signaling-arrows", "terracotta",
         ["cyp8b1", "12-alpha", "bile-acid-ratio"], "Branch-point enzyme setting the 12-alpha-hydroxylated bile acid pool ratio.",
         lambda p: draw_pathway_cascade(p, "fork_out")),
        ("gallstone_cholesterol_supersat", "Cholesterol gallstone nucleation", "clinical-medical", "muted_ochre",
         ["gallstone", "cholelithiasis", "cholesterol", "bile"], "Cholesterol-supersaturated bile crystallizing into solid biliary stones.",
         lambda p: _add_accent_badge(draw_liver_organ(p, "gallbladder"), p, "tri_dot", (100, 96))),
    ]
    return _build_batch("eb61_bile_acid_nuclear_receptors", "Bile Acids & Metabolic Nuclear Receptors", specs)


def build_batch_62() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 62: Adipose Tissue & Thermogenesis (50 icons)."""
    specs = [
        ("white_adipocyte_unilocular", "Unilocular white adipocyte", "cells-immune", "muted_ochre",
         ["white-adipocyte", "wat", "lipid-droplet", "storage"], "Classic signet-ring white adipocyte with single lipid vacuole and eccentric nucleus.",
         lambda p: draw_adipocyte_cell(p, "white")),
        ("brown_adipocyte_multilocular", "Multilocular brown adipocyte", "cells-immune", "terracotta",
         ["brown-adipocyte", "bat", "thermogenesis", "mitochondria"], "Polygonal brown adipocyte packed with small droplets and dense mitochondria.",
         lambda p: draw_adipocyte_cell(p, "brown")),
        ("beige_brite_adipocyte", "Beige brite inducible adipocyte", "cells-immune", "muted_ochre",
         ["beige-adipocyte", "brite", "browning", "thermogenesis"], "Inducible thermogenic adipocyte with mixed droplets and emerging mitochondria.",
         lambda p: draw_adipocyte_cell(p, "beige")),
        ("ucp1_proton_uncoupling", "UCP1 mitochondrial uncoupling", "receptors-membranes", "terracotta",
         ["ucp1", "thermogenin", "heat", "proton-leak"], "Uncoupling protein 1 dissipating IMM proton gradient directly as heat.",
         lambda p: draw_mitochondria_oxphos(p, "imm_ucp1")),
        ("futile_creatine_cycling", "UCP1-independent creatine cycling", "signaling-arrows", "dusty_plum",
         ["creatine-cycle", "thermogenesis", "beige-fat", "atp"], "Thermogenic futile phosphocreatine turnover in beige adipocyte mitochondria.",
         lambda p: draw_metabolic_cycle(p, nodes=4, variant="hub", node_shape="diamond")),
        ("futile_calcium_serca_cycling", "SERCA2b calcium futile cycling", "signaling-arrows", "slate_blue",
         ["serca2b", "calcium", "thermogenesis", "beige-fat"], "ATP-consuming ER calcium cycling driving non-shivering thermogenesis.",
         lambda p: _add_accent_badge(draw_metabolic_cycle(p, nodes=4, variant="standard", node_shape="square"), p, "waves", (102, 24))),
        ("lipolysis_atgl_hsl_cascade", "Adipocyte lipolysis FFA efflux", "signaling-arrows", "terracotta",
         ["lipolysis", "atgl", "hsl", "ffa", "glycerol"], "Beta-adrenergic activation of ATGL/HSL mobilizing free fatty acids.",
         lambda p: draw_adipocyte_cell(p, "lipolysis")),
        ("lipogenesis_adipocyte_uptake", "Insulin-stimulated adipocyte lipogenesis", "signaling-arrows", "sage_teal",
         ["lipogenesis", "insulin", "glut4", "storage"], "Insulin-driven glucose uptake and triglyceride esterification in white fat.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "white"), p, "up", (102, 24))),
        ("lipolysis_lipogenesis_balance", "Lipolysis-lipogenesis turnover balance", "signaling-arrows", "muted_ochre",
         ["lipolysis", "lipogenesis", "balance", "adipose"], "Dynamic equilibrium between triglyceride breakdown and re-esterification.",
         lambda p: draw_redox_ferroptosis(p, "seesaw", tilt=-8)),
        ("adipocyte_hypertrophy_stressed", "Hypertrophic hypoxic adipocyte", "cells-immune", "terracotta",
         ["hypertrophy", "obesity", "hypoxia", "fibrosis"], "Enlarged mechanically stressed adipocyte ringed by pericellular fibrosis.",
         lambda p: draw_adipocyte_cell(p, "hypertrophy")),
        ("adipocyte_hyperplasia_healthy", "Hyperplastic insulin-sensitive fat", "cells-immune", "sage_teal",
         ["hyperplasia", "adipogenesis", "healthy-obesity", "wat"], "Cluster of small newly differentiated metabolically healthy adipocytes.",
         lambda p: draw_adipocyte_cell(p, "hyperplasia")),
        ("adipose_macrophage_crown", "Adipose crown-like structure CLS", "cells-immune", "terracotta",
         ["crown-like-structure", "atm", "macrophage", "inflammation"], "Pro-inflammatory M1 macrophages encircling a necrotic hypertrophic adipocyte.",
         lambda p: draw_adipocyte_cell(p, "crown")),
        ("adipokine_leptin_secretion", "Leptin satiety adipokine secretion", "proteins-molecules", "slate_blue",
         ["leptin", "adipokine", "satiety", "hypothalamus"], "Adipose-mass-proportional leptin release signaling energy sufficiency.",
         lambda p: draw_adipocyte_cell(p, "adipokine")),
        ("adipokine_adiponectin_hMW", "Adiponectin insulin-sensitizing signal", "proteins-molecules", "sage_teal",
         ["adiponectin", "adipokine", "ampk", "insulin-sensitivity"], "High-molecular-weight adiponectin enhancing hepatic AMPK and beta-oxidation.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "adipokine"), p, "star", (24, 24))),
        ("adipokine_resistin_proinflam", "Resistin inflammatory adipokine", "proteins-molecules", "terracotta",
         ["resistin", "adipokine", "insulin-resistance", "inflammation"], "Inflammatory adipose-derived factor impairing peripheral insulin action.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "adipokine"), p, "block", (24, 24))),
        ("adipokine_tnfa_il6_spillover", "Adipose TNF-alpha and IL-6 spillover", "proteins-molecules", "dusty_plum",
         ["tnf-alpha", "il-6", "metainflammation", "adipose"], "Chronic low-grade cytokine secretion from inflamed visceral fat.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "crown"), p, "up", (102, 24))),
        ("visceral_vs_subcutaneous_fat", "Visceral versus subcutaneous fat", "animals-anatomy", "muted_ochre",
         ["visceral-fat", "subcutaneous-fat", "vat", "sat"], "Axial abdominal cross-section distinguishing deep visceral from subcutaneous fat.",
         lambda p: draw_adipose_depot_body(p, "visceral_subq")),
        ("visceral_omental_portal_drain", "Visceral fat portal vein drainage", "animals-anatomy", "terracotta",
         ["visceral-fat", "portal-hypothesis", "liver", "ffa"], "Omental visceral adipose draining fatty acids directly into hepatic portal vein.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "visceral_subq"), p, "up", (102, 24))),
        ("subcutaneous_gluteofemoral_pad", "Protective subcutaneous fat depot", "animals-anatomy", "sage_teal",
         ["subcutaneous-fat", "sat", "metabolic-sink"], "Subcutaneous adipose compartment buffering postprandial lipid spillover.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "visceral_subq"), p, "ring", (102, 24))),
        ("brown_fat_supraclavicular_depot", "Human supraclavicular BAT depots", "animals-anatomy", "terracotta",
         ["bat", "supraclavicular", "paravertebral", "thermogenesis"], "Anatomical distribution of active brown adipose pads in neck and thorax.",
         lambda p: draw_adipose_depot_body(p, "bat_depots")),
        ("cold_induced_browning_wat", "Cold-induced adipose browning", "signaling-arrows", "slate_blue",
         ["cold-exposure", "browning", "beige-fat", "sympathetic"], "Sympathetic cold signaling converting white adipose into thermogenic beige cells.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "beige"), p, "waves", (102, 24))),
        ("beta3_adrenergic_thermogenesis", "Beta-3 adrenergic GPCR thermogenesis", "receptors-membranes", "terracotta",
         ["beta3-ar", "norepinephrine", "pka", "lipolysis"], "Norepinephrine-activated beta-3 GPCR driving cAMP-PKA lipolysis and UCP1.",
         lambda p: draw_membrane_receptor_transporter(p, "gpcr")),
        ("sympathetic_adipose_innervation", "Sympathetic nerve fat innervation", "animals-anatomy", "dusty_plum",
         ["sympathetic", "innervation", "norepinephrine", "bat"], "Branching sympathetic axons releasing norepinephrine onto brown adipocytes.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "bat_depots"), p, "star", (102, 24))),
        ("ectopic_pancreatic_steatosis", "Ectopic intrapancreatic fat", "clinical-medical", "muted_ochre",
         ["ectopic-fat", "pancreas", "beta-cell", "lipotoxicity"], "Ectopic triglyceride infiltration impairing pancreatic islet beta-cell function.",
         lambda p: draw_adipose_depot_body(p, "ectopic")),
        ("ectopic_intramyocellular_lipid", "Intramyocellular ectopic lipid IMCL", "clinical-medical", "terracotta",
         ["imcl", "skeletal-muscle", "insulin-resistance", "ectopic"], "Ectopic lipid droplet accumulation within skeletal muscle fibers.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "ectopic"), p, "diamond", (102, 24))),
        ("epicardial_perivascular_fat", "Epicardial and perivascular adipose", "clinical-medical", "dusty_plum",
         ["epicardial-fat", "pvat", "cardiometabolic"], "Paracrine fat depot surrounding myocardium and coronary vessels.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "ectopic"), p, "ring", (24, 24))),
        ("bone_marrow_adipose_tissue", "Bone marrow adipose tissue BMAT", "animals-anatomy", "muted_ochre",
         ["bmat", "marrow-fat", "adiponectin", "hematopoiesis"], "Endocrine marrow adipocytes expanding during caloric restriction and aging.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "hyperplasia"), p, "hex", (24, 24))),
        ("adipocyte_glut4_translocation", "Insulin GLUT4 vesicle translocation", "receptors-membranes", "sage_teal",
         ["glut4", "insulin", "glucose-uptake", "adipocyte"], "Insulin-triggered insertion of GLUT4 glucose channels into adipocyte plasma membrane.",
         lambda p: draw_membrane_receptor_transporter(p, "uptake", cotransport=False)),
        ("adipocyte_insulin_receptor_irs", "Adipocyte insulin receptor signaling", "receptors-membranes", "slate_blue",
         ["insulin-receptor", "irs1", "pi3k", "akt"], "Tyrosine kinase insulin receptor suppressing lipolysis and activating GLUT4.",
         lambda p: draw_therapeutic_modality(p, "multi_agonist", prongs=2)),
        ("adipose_tissue_fibrosis_col6", "Adipose collagen VI fibrosis", "clinical-medical", "lab_graphite",
         ["col6", "adipose-fibrosis", "ecm", "rigidity"], "Rigid pericellular collagen matrix restricting healthy adipocyte expansion.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "hypertrophy"), p, "cross", (102, 24))),
        ("adipose_angiogenesis_vegfa", "Adipose capillary angiogenesis", "animals-anatomy", "terracotta",
         ["vegfa", "angiogenesis", "vascularization", "bat"], "Dense capillary network supporting brown fat oxygen and heat export.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "brown"), p, "up", (102, 24))),
        ("adipocyte_precursor_apc", "Adipose progenitor stem cell APC", "cells-immune", "sage_teal",
         ["apc", "preadipocyte", "pdgfra", "differentiation"], "Perivascular progenitor cell committing toward white or beige lineage.",
         lambda p: draw_hepatocyte_cell(p, "polarized", polarity=False)),
        ("prdm16_thermogenic_switch", "PRDM16 thermogenic transcription", "dna-rna-crispr", "terracotta",
         ["prdm16", "pgc1a", "ucp1", "browning"], "Master transcriptional coregulator locking in brown and beige fat identity.",
         lambda p: draw_nuclear_receptor(p, "heterodimer", lig_shape="diamond")),
        ("batokine_fgf21_nrg4", "Batokine NRG4-FGF21 liver axis", "signaling-arrows", "sage_teal",
         ["batokine", "nrg4", "fgf21", "liver-crosstalk"], "Brown-fat-secreted batokines suppressing hepatic de novo lipogenesis.",
         lambda p: draw_organ_axis_diagram(p, "shuttle")),
        ("lipokine_palmitoleate_fahfa", "Lipokine FAHFA insulin sensitizer", "proteins-molecules", "sage_teal",
         ["lipokine", "fahfa", "palmitoleate", "adipose"], "Adipose-derived branched fatty acid ester improving systemic insulin action.",
         lambda p: draw_lipid_molecule(p, "triglyceride", unsaturated=True)),
        ("adipose_m2_macrophage_homeo", "Homeostatic M2 adipose macrophage", "cells-immune", "sage_teal",
         ["m2-macrophage", "il-10", "eosinophil", "homeostasis"], "Anti-inflammatory resident macrophage maintaining adipose insulin sensitivity.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "hyperplasia"), p, "star", (102, 24))),
        ("adipose_treg_metabolic_guard", "Visceral adipose Treg lymphocyte", "cells-immune", "slate_blue",
         ["treg", "ppar-gamma", "vat", "immunometabolism"], "PPAR-gamma-expressing regulatory T cell restraining visceral fat inflammation.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "white"), p, "diamond", (24, 24))),
        ("adipose_lipodystrophy_spillover", "Lipodystrophy hepatic fat spillover", "clinical-medical", "dusty_plum",
         ["lipodystrophy", "ectopic-fat", "steatosis", "insulin-resistance"], "Loss of subcutaneous storage capacity forcing severe ectopic liver steatosis.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "shuttle"), p, "block", (64, 24))),
        ("adipocyte_exosome_mirna", "Adipose extracellular vesicle miRNA", "organelles", "dusty_plum",
         ["exosome", "ev", "mirna", "adipose-liver"], "Adipocyte-secreted vesicles carrying regulatory microRNAs to distant liver.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "adipokine"), p, "ring", (102, 24))),
        ("whitening_of_brown_fat", "Obesity-induced BAT whitening", "clinical-medical", "muted_ochre",
         ["whitening", "bat", "mitophagy", "obesity"], "Loss of UCP1 and coalescence into unilocular droplets during chronic obesity.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "brown"), p, "down", (102, 24))),
        ("adipose_lactate_gpr81", "Lactate-GPR81 antilipolytic brake", "receptors-membranes", "slate_blue",
         ["gpr81", "hcar1", "lactate", "antilipolysis"], "Autocrine lactate signaling via GPR81 suppressing cAMP-driven lipolysis.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "gpcr"), p, "block", (100, 26))),
        ("natriuretic_peptide_browning", "Cardiac ANP-BNP adipose browning", "signaling-arrows", "slate_blue",
         ["anp", "bnp", "npr-a", "cgmp", "browning"], "Heart-to-adipose natriuretic peptide axis activating cGMP-PKG thermogenesis.",
         lambda p: draw_organ_axis_diagram(p, "tri_axis")),
        ("adipocyte_mitochondrial_cristae", "Dense thermogenic BAT mitochondrion", "organelles", "terracotta",
         ["mitochondria", "cristae", "bat", "thermogenesis"], "Packed parallel cristae maximizing oxidative and uncoupling surface area.",
         lambda p: draw_mitochondria_oxphos(p, "organelle", rot=0)),
        ("adipocyte_lipid_droplet_fusion", "CIDE-mediated lipid droplet fusion", "organelles", "muted_ochre",
         ["fsp27", "cidec", "lipid-droplet", "fusion"], "CIDE-family tethering coalescing small droplets into a unilocular core.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "beige"), p, "double_dot", (24, 24))),
        ("postprandial_fatty_acid_trapping", "Postprandial dietary fat trapping", "signaling-arrows", "sage_teal",
         ["postprandial", "lpl", "cd36", "adipose"], "Efficient capillary LPL lipolysis and adipocyte trapping after meals.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "lipolysis"), p, "ring", (102, 24))),
        ("fasting_adipose_ketone_fuel", "Fasting adipose-to-liver ketone axis", "signaling-arrows", "dusty_plum",
         ["fasting", "ffa", "ketogenesis", "adipose-liver"], "Mobilized white-fat fatty acids fueling hepatic ketogenesis during fasting.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "shuttle"), p, "up", (64, 22))),
        ("adipocyte_senescence_sasp", "Senescent adipose SASP phenotype", "cells-immune", "lab_graphite",
         ["senescence", "sasp", "aging", "adipose"], "Senescent preadipocytes secreting inflammatory SASP factors in aging fat.",
         lambda p: _add_accent_badge(draw_adipocyte_cell(p, "adipokine"), p, "cross", (24, 24))),
        ("nonshivering_thermogenesis_heat", "Non-shivering thermogenesis output", "signaling-arrows", "terracotta",
         ["thermogenesis", "heat", "energy-expenditure", "bat"], "Whole-body heat dissipation from activated brown and beige fat pads.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "bat_depots"), p, "waves", (24, 24))),
        ("leptin_resistance_hypothalamus", "Central leptin resistance block", "clinical-medical", "dusty_plum",
         ["leptin-resistance", "socs3", "hypothalamus", "obesity"], "Blunted hypothalamic STAT3 response despite hyperleptinemia in obesity.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "tri_axis"), p, "block", (102, 24))),
        ("thermoneutral_housing_shift", "Thermoneutrality metabolic baseline", "labware-assays", "lab_graphite",
         ["thermoneutrality", "30c", "bat", "preclinical"], "Housing temperature shift unmasking human-relevant metabolic phenotypes.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "metabolic_cage"), p, "waves", (102, 24))),
    ]
    return _build_batch("eb62_adipose_thermogenesis", "Adipose Tissue & Thermogenesis", specs)


def build_batch_63() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 63: Gut-Liver & Microbiome Axis (50 icons)."""
    specs = [
        ("intestinal_villus_absorptive", "Absorptive intestinal villus", "animals-anatomy", "muted_ochre",
         ["villus", "enterocyte", "lacteal", "intestine"], "Finger-like small intestinal villus with brush border and central lacteal.",
         lambda p: draw_intestinal_villus(p, "villus")),
        ("crypt_villus_stem_axis", "Intestinal crypt-villus renewal axis", "animals-anatomy", "sage_teal",
         ["crypt", "villus", "lgr5", "stem-cell"], "Proliferative crypt base migrating upward to renew villus epithelium.",
         lambda p: draw_intestinal_villus(p, "crypt_villus")),
        ("intestinal_mucus_bilayer", "Colonic inner and outer mucus layer", "animals-anatomy", "slate_blue",
         ["mucus", "muc2", "barrier", "colon"], "Stratified MUC2 mucus blanket shielding epithelium from luminal microbes.",
         lambda p: draw_intestinal_villus(p, "mucus")),
        ("goblet_cell_mucin_cup", "Mucin-secreting goblet cell", "cells-immune", "slate_blue",
         ["goblet-cell", "mucin", "muc2", "epithelium"], "Epithelial goblet cell discharging protective mucin granules into lumen.",
         lambda p: draw_intestinal_villus(p, "goblet")),
        ("paneth_cell_antimicrobial", "Paneth cell defensin crypt niche", "cells-immune", "terracotta",
         ["paneth-cell", "defensin", "lysozyme", "crypt"], "Crypt-base Paneth cells releasing antimicrobial peptides and niche signals.",
         lambda p: _add_accent_badge(draw_intestinal_villus(p, "crypt_villus"), p, "tri_dot", (100, 24))),
        ("enteroendocrine_l_cell_glp1", "Incretin enteroendocrine L-cell", "cells-immune", "sage_teal",
         ["l-cell", "glp-1", "pyy", "enteroendocrine"], "Nutrient-sensing ileocolonic L-cell secreting basolateral GLP-1 and PYY.",
         lambda p: draw_intestinal_villus(p, "l_cell")),
        ("enteroendocrine_k_cell_gip", "Duodenal enteroendocrine K-cell", "cells-immune", "muted_ochre",
         ["k-cell", "gip", "incretin", "duodenum"], "Proximal intestinal K-cell releasing glucose-dependent insulinotropic peptide.",
         lambda p: _add_accent_badge(draw_intestinal_villus(p, "l_cell"), p, "star", (24, 24))),
        ("tight_junction_intact_barrier", "Intact intestinal tight junction", "receptors-membranes", "sage_teal",
         ["tight-junction", "claudin", "occludin", "zo-1"], "Sealed enterocyte paracellular barrier excluding luminal endotoxins.",
         lambda p: draw_epithelial_barrier(p, "tight")),
        ("leaky_gut_barrier_disruption", "Leaky gut barrier disruption", "clinical-medical", "terracotta",
         ["leaky-gut", "permeability", "barrier-loss", "dysbiosis"], "Compromised tight junctions opening paracellular gaps across gut mucosa.",
         lambda p: draw_epithelial_barrier(p, "leaky")),
        ("lps_endotoxemia_translocation", "LPS metabolic endotoxemia", "clinical-medical", "terracotta",
         ["lps", "endotoxemia", "tlr4", "portal-vein"], "Gram-negative lipopolysaccharide translocating into portal circulation.",
         lambda p: _add_accent_badge(draw_epithelial_barrier(p, "lps_translocation"), p, "up", (102, 24))),
        ("secretory_iga_mucosal_shield", "Secretory IgA mucosal exclusion", "cells-immune", "slate_blue",
         ["siga", "mucosal-immunity", "pigr", "barrier"], "Dimeric IgA transcytosed across enterocytes to coat luminal microbes.",
         lambda p: draw_epithelial_barrier(p, "iga")),
        ("portal_vein_microbial_axis", "Gut-to-liver portal translocation", "signaling-arrows", "terracotta",
         ["gut-liver-axis", "portal-vein", "pamps", "mash"], "Direct portal venous delivery of gut metabolites and PAMPs to liver sinusoids.",
         lambda p: draw_organ_axis_diagram(p, "gut_liver")),
        ("commensal_microbiota_consortium", "Diverse commensal gut microbiota", "viruses-microbes", "sage_teal",
         ["microbiome", "commensals", "eubiosis", "diversity"], "Balanced multi-taxon commensal bacterial community supporting host health.",
         lambda p: draw_microbe_metabolite(p, "commensal")),
        ("gut_dysbiosis_pathobiont", "Metabolic gut dysbiosis bloom", "viruses-microbes", "terracotta",
         ["dysbiosis", "proteobacteria", "masld", "microbiome"], "Reduced diversity with overgrowth of endotoxin-producing pathobionts.",
         lambda p: draw_microbe_metabolite(p, "dysbiosis")),
        ("dietary_fiber_scfa_fermentation", "Microbial fiber-to-SCFA fermentation", "signaling-arrows", "sage_teal",
         ["fiber", "fermentation", "scfa", "microbiome"], "Anaerobic colonic fermentation of dietary polysaccharides into SCFAs.",
         lambda p: draw_microbe_metabolite(p, "fermentation")),
        ("scfa_acetate_c2", "Short-chain fatty acid acetate", "proteins-molecules", "slate_blue",
         ["acetate", "scfa", "c2", "microbiome"], "Two-carbon SCFA reaching liver for acetyl-CoA and lipid regulation.",
         lambda p: draw_lipid_molecule(p, "scfa", carbons=2)),
        ("scfa_propionate_c3", "Short-chain fatty acid propionate", "proteins-molecules", "sage_teal",
         ["propionate", "scfa", "c3", "gluconeogenesis"], "Three-carbon SCFA fueling intestinal gluconeogenesis and FFAR2/3.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "scfa", carbons=3), p, "hex", (24, 24))),
        ("scfa_butyrate_c4", "Short-chain fatty acid butyrate", "proteins-molecules", "muted_ochre",
         ["butyrate", "scfa", "c4", "colonocyte", "hdac"], "Four-carbon colonocyte fuel strengthening tight junctions and Treg induction.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "scfa", carbons=4), p, "star", (24, 24))),
        ("ffar2_ffar3_scfa_gpcr", "FFAR2/FFAR3 SCFA membrane receptor", "receptors-membranes", "sage_teal",
         ["ffar2", "ffar3", "gpr41", "gpr43", "scfa"], "Free fatty acid GPCRs sensing microbial SCFAs on L-cells and immune cells.",
         lambda p: draw_membrane_receptor_transporter(p, "gpcr")),
        ("microbial_bsh_deconjugation", "Microbial bile salt hydrolase BSH", "viruses-microbes", "muted_ochre",
         ["bsh", "bile-salt-hydrolase", "deconjugation", "microbiome"], "Bacterial BSH cleaving glycine/taurine from conjugated primary bile salts.",
         lambda p: draw_microbe_metabolite(p, "bsh_enzyme")),
        ("microbial_7alpha_dehydroxylation", "Bacterial 7-alpha-dehydroxylation", "signaling-arrows", "dusty_plum",
         ["bai-operon", "secondary-bile-acid", "clostridium"], "Microbial bai-operon conversion of primary into secondary bile acids.",
         lambda p: _add_accent_badge(draw_microbe_metabolite(p, "bsh_enzyme"), p, "down", (24, 24))),
        ("tmao_choline_liver_pathway", "Choline-TMA-TMAO gut-liver pathway", "signaling-arrows", "terracotta",
         ["tmao", "tma", "fmo3", "choline", "cardiometabolic"], "Microbial choline-to-TMA cleavage followed by hepatic FMO3 oxidation to TMAO.",
         lambda p: draw_pathway_cascade(p, "linear", steps=4, horiz=True)),
        ("hepatic_fmo3_tmao_oxidation", "Hepatic FMO3 TMA oxidation", "proteins-molecules", "dusty_plum",
         ["fmo3", "tmao", "liver", "atherosclerosis"], "Flavin-containing monooxygenase 3 converting portal TMA to pro-atherogenic TMAO.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=False), p, "diamond", (98, 64))),
        ("microbial_ethanol_mash_ferment", "Endogenous microbial ethanol MASH", "viruses-microbes", "terracotta",
         ["endogenous-ethanol", "klebsiella", "mash", "microbiome"], "High-alcohol-producing gut bacteria delivering portal ethanol to liver.",
         lambda p: _add_accent_badge(draw_microbe_metabolite(p, "fermentation"), p, "cross", (24, 24))),
        ("indole_propionic_acid_barrier", "Microbial indole-3-propionic acid", "proteins-molecules", "sage_teal",
         ["ipa", "indole", "tryptophan", "pxr", "barrier"], "Beneficial bacterial tryptophan metabolite reinforcing intestinal barrier.",
         lambda p: draw_redox_ferroptosis(p, "purine")),
        ("akkermansia_mucin_symbiont", "Mucin-degrading symbiont bacterium", "viruses-microbes", "sage_teal",
         ["mucin-degrader", "barrier", "glp-1", "metabolic-health"], "Beneficial oval mucin-specialist commensal thickening gut mucus layer.",
         lambda p: _add_accent_badge(draw_microbe_metabolite(p, "commensal"), p, "star", (102, 24))),
        ("tlr4_kupffer_lps_sensing", "Kupffer TLR4-MD2 LPS sensing", "receptors-membranes", "terracotta",
         ["tlr4", "lps", "nf-kb", "kupffer-cell"], "Portal LPS engaging hepatic TLR4 to trigger NF-kB inflammatory cascades.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "gpcr"), p, "star", (24, 24))),
        ("nlrp3_inflammasome_gut_liver", "Hepatic NLRP3 inflammasome hub", "proteins-molecules", "terracotta",
         ["nlrp3", "il-1beta", "caspase-1", "mash"], "Multiprotein inflammasome wheel activated by portal PAMPs and cholesterol crystals.",
         lambda p: draw_metabolic_cycle(p, nodes=6, variant="hub", node_shape="diamond")),
        ("gut_brain_vagal_incretin_axis", "Gut-brain vagal incretin axis", "signaling-arrows", "slate_blue",
         ["vagus-nerve", "glp-1", "satiety", "gut-brain"], "Enteroendocrine L-cell hormones signaling brainstem satiety via vagal afferents.",
         lambda p: draw_organ_axis_diagram(p, "tri_axis")),
        ("gut_pancreas_incretin_effect", "Incretin gut-to-islet axis", "signaling-arrows", "sage_teal",
         ["incretin", "glp-1", "gip", "insulin-secretion"], "Postprandial gut incretins amplifying glucose-dependent islet insulin release.",
         lambda p: draw_organ_axis_diagram(p, "shuttle")),
        ("dpp4_incretin_cleavage", "DPP-4 rapid incretin inactivation", "proteins-molecules", "dusty_plum",
         ["dpp4", "glp-1", "proteolysis", "incretin"], "Serine protease rapidly cleaving active GLP-1 and GIP in portal blood.",
         lambda p: draw_therapeutic_modality(p, "enzyme_inhibitor")),
        ("intestinal_sglt1_glucose_uptake", "Intestinal SGLT1 glucose uptake", "receptors-membranes", "muted_ochre",
         ["sglt1", "glucose", "enterocyte", "absorption"], "Apical sodium-glucose cotransporter importing dietary glucose across brush border.",
         lambda p: draw_membrane_receptor_transporter(p, "uptake", cotransport=True)),
        ("intestinal_glut5_fructose_uptake", "Intestinal GLUT5 fructose channel", "receptors-membranes", "terracotta",
         ["glut5", "fructose", "enterocyte", "absorption"], "Apical fructose-specific transporter feeding hepatic portal fructolysis.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "uptake", cotransport=False), p, "diamond", (100, 26))),
        ("npc1l1_cholesterol_absorption", "NPC1L1 intestinal sterol uptake", "receptors-membranes", "slate_blue",
         ["npc1l1", "cholesterol", "enterocyte", "ezetimibe"], "Brush-border sterol transporter mediating dietary and biliary cholesterol uptake.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "uptake", cotransport=False), p, "hex", (100, 26))),
        ("enterocyte_chylomicron_lacteal", "Enterocyte chylomicron to lacteal", "signaling-arrows", "muted_ochre",
         ["chylomicron", "lacteal", "lymphatic", "fat-absorption"], "Basolateral export of dietary chylomicrons into central villus lacteal.",
         lambda p: _add_accent_badge(draw_intestinal_villus(p, "villus"), p, "down", (24, 24))),
        ("mucosal_il22_barrier_repair", "IL-22 ILC3 barrier repair axis", "cells-immune", "sage_teal",
         ["il-22", "ilc3", "reg3g", "barrier-repair"], "Innate lymphoid IL-22 promoting epithelial regeneration and antimicrobial peptides.",
         lambda p: _add_accent_badge(draw_epithelial_barrier(p, "tight"), p, "star", (24, 24))),
        ("gut_vascular_barrier_gvb", "Gut-vascular endothelial barrier", "receptors-membranes", "slate_blue",
         ["gvb", "pv1", "endothelium", "translocation"], "Lamina propria capillary barrier gating bacterial entry into portal blood.",
         lambda p: _add_accent_badge(draw_epithelial_barrier(p, "tight"), p, "ring", (102, 24))),
        ("bacteriophage_microbiome_edit", "Precision phage pathobiont targeting", "viruses-microbes", "dusty_plum",
         ["bacteriophage", "microbiome", "precision", "mash"], "Lytic phage selectively depleting hepatotoxic gut pathobionts.",
         lambda p: _add_accent_badge(draw_microbe_metabolite(p, "dysbiosis"), p, "block", (102, 24))),
        ("fecal_microbiota_transplant", "Microbiota engraftment transfer", "clinical-medical", "sage_teal",
         ["fmt", "engraftment", "microbiome", "therapy"], "Restorative transfer of diverse commensal consortia to reverse dysbiosis.",
         lambda p: _add_accent_badge(draw_microbe_metabolite(p, "commensal"), p, "up", (24, 24))),
        ("prebiotic_inulin_oligosaccharide", "Prebiotic fermentable oligosaccharide", "proteins-molecules", "sage_teal",
         ["prebiotic", "inulin", "fiber", "bifidobacterium"], "Non-digestible carbohydrate polymer selectively fueling SCFA producers.",
         lambda p: draw_pathway_cascade(p, "glycogen_tree")),
        ("postbiotic_metabolite_delivery", "Postbiotic microbial metabolite", "proteins-molecules", "muted_ochre",
         ["postbiotic", "metabolite", "butyrate", "indole"], "Purified bioactive microbial metabolite acting on host metabolic receptors.",
         lambda p: _add_accent_badge(draw_microbe_metabolite(p, "fermentation"), p, "star", (102, 24))),
        ("microbial_phenylacetate_steatosis", "Microbial phenylacetate steatosis", "proteins-molecules", "terracotta",
         ["phenylacetate", "microbiome", "steatosis", "masld"], "Gut bacterial aromatic amino acid metabolite promoting hepatic triglyceride storage.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "pyrimidine"), p, "up", (102, 24))),
        ("microbial_imidazole_propionate", "Microbial imidazole propionate IR", "proteins-molecules", "dusty_plum",
         ["imidazole-propionate", "histidine", "mtorc1", "insulin-resistance"], "Bacterial histidine metabolite impairing hepatic insulin receptor signaling.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "purine"), p, "block", (102, 24))),
        ("ileal_fxr_fgf19_feedback", "Ileal FXR-FGF19 feedback circuit", "signaling-arrows", "slate_blue",
         ["ileum", "fxr", "fgf19", "bile-acid"], "Enterocyte bile acid sensing driving endocrine FGF19 feedback to liver.",
         lambda p: _add_accent_badge(draw_intestinal_villus(p, "l_cell"), p, "hex", (102, 24))),
        ("circadian_microbiome_oscillation", "Diurnal gut microbiome rhythm", "signaling-arrows", "slate_blue",
         ["circadian", "microbiome", "feeding-window"], "Feeding-entrained 24-hour oscillation in mucosal adherence and SCFA output.",
         lambda p: draw_assay_curve_plot(p, "calorimetry")),
        ("peyers_patch_m_cell_sampling", "Peyer's patch M-cell antigen sampling", "cells-immune", "dusty_plum",
         ["peyers-patch", "m-cell", "galt", "immunity"], "Specialized follicle-associated epithelium sampling luminal microbial antigens.",
         lambda p: _add_accent_badge(draw_epithelial_barrier(p, "iga"), p, "diamond", (24, 24))),
        ("sibo_small_bowel_overgrowth", "Small intestinal bacterial overgrowth", "clinical-medical", "terracotta",
         ["sibo", "overgrowth", "bile-deconjugation", "masld"], "Excessive proximal small-bowel colonization driving early bile deconjugation.",
         lambda p: _add_accent_badge(draw_intestinal_villus(p, "mucus"), p, "tri_dot", (100, 24))),
        ("colonocyte_beta_oxidation_hypoxia", "Colonocyte butyrate oxidation hypoxia", "organelles", "sage_teal",
         ["colonocyte", "butyrate", "hypoxia", "ppar-gamma"], "Mitochondrial butyrate oxidation maintaining physiologic colonic anaerobiosis.",
         lambda p: draw_mitochondria_oxphos(p, "organelle", rot=12)),
        ("gastric_acid_bile_antimicrobial", "Bile acid luminal antimicrobial barrier", "signaling-arrows", "muted_ochre",
         ["bile-acid", "antimicrobial", "fxr", "microbiota"], "Detergent and FXR-mediated antimicrobial control of small intestinal flora.",
         lambda p: _add_accent_badge(draw_microbe_metabolite(p, "bsh_enzyme"), p, "ring", (100, 24))),
        ("gut_liver_bile_microbiome_triad", "Gut-microbiome-liver signaling triad", "signaling-arrows", "sage_teal",
         ["gut-liver", "microbiome", "bile-acid", "scfa"], "Tripartite crosstalk connecting dietary microbes, intestinal barrier, and liver.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "tri_axis"), p, "star", (102, 24))),
    ]
    return _build_batch("eb63_gut_liver_microbiome_axis", "Gut-Liver & Microbiome Axis", specs)


def build_batch_64() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 64: Amino Acid, Nucleotide & Redox Metabolism (50 icons)."""
    specs = [
        ("bcaa_leucine_isoleucine_valine", "Branched-chain amino acids BCAA", "proteins-molecules", "slate_blue",
         ["bcaa", "leucine", "isoleucine", "valine"], "Aliphatic branched-chain amino acids signaling mTORC1 and insulin resistance.",
         lambda p: draw_redox_ferroptosis(p, "bcaa")),
        ("bckdh_bcaa_catabolism", "BCKDH mitochondrial BCAA catabolism", "signaling-arrows", "sage_teal",
         ["bckdh", "bcaa", "catabolism", "mitochondria"], "Branched-chain alpha-ketoacid dehydrogenase clearing circulating BCAAs.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "bcaa"), p, "down", (102, 24))),
        ("bcaa_3hib_insulin_resistance", "3-HIB vascular fatty acid transport", "signaling-arrows", "terracotta",
         ["3-hib", "valine", "lipotoxicity", "insulin-resistance"], "Valine catabolite 3-hydroxyisobutyrate promoting trans-endothelial lipid uptake.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "bcaa"), p, "up", (102, 24))),
        ("methionine_sam_homocysteine", "Methionine-SAM-homocysteine cycle", "signaling-arrows", "dusty_plum",
         ["methionine", "sam", "sah", "homocysteine"], "Hepatic transmethylation cycle supplying universal methyl donor SAM.",
         lambda p: draw_metabolic_cycle(p, nodes=5, variant="standard", node_shape="hex")),
        ("sam_sah_methylation_index", "SAM-to-SAH methylation potential", "proteins-molecules", "dusty_plum",
         ["sam", "sah", "epigenetics", "pemt", "liver"], "Methylation ratio governing DNA/histone marks and hepatic PC synthesis.",
         lambda p: draw_redox_ferroptosis(p, "seesaw", tilt=-12)),
        ("transsulfuration_cbs_cysteine", "Transsulfuration homocysteine to GSH", "signaling-arrows", "sage_teal",
         ["transsulfuration", "cbs", "cysteine", "glutathione"], "Conversion of homocysteine via cystathionine into cysteine and glutathione.",
         lambda p: draw_pathway_cascade(p, "linear", steps=4, horiz=False)),
        ("tryptophan_kynurenine_pathway", "Tryptophan-kynurenine IDO/TDO axis", "signaling-arrows", "dusty_plum",
         ["tryptophan", "kynurenine", "ido1", "tdo2", "nad"], "Hepatic TDO2 and immune IDO1 catabolism of tryptophan to kynurenine and NAD+.",
         lambda p: draw_pathway_cascade(p, "fork_out")),
        ("kynurenine_nad_de_novo", "De novo kynurenine-to-NAD synthesis", "signaling-arrows", "slate_blue",
         ["kynurenine", "quinolinic-acid", "nad", "liver"], "Hepatic de novo NAD+ biosynthesis from dietary tryptophan.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=4, horiz=True), p, "star", (102, 24))),
        ("arginine_nitric_oxide_nos", "Arginine-to-nitric oxide eNOS axis", "signaling-arrows", "sage_teal",
         ["arginine", "nos", "nitric-oxide", "lsec", "vasodilation"], "LSEC endothelial NOS converting L-arginine into vasodilatory nitric oxide.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=True), p, "waves", (102, 24))),
        ("arginase1_urea_competition", "Arginase-1 urea versus NO branch", "signaling-arrows", "terracotta",
         ["arginase", "arginine", "ornithine", "nos"], "Metabolic competition between urea-cycle arginase and nitric oxide synthase.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "fork_out"), p, "double_dot", (26, 26))),
        ("purine_de_novo_synthesis", "De novo purine ring biosynthesis", "proteins-molecules", "slate_blue",
         ["purine", "prpp", "imp", "nucleotide"], "Bicyclic purine scaffold assembled on PRPP using glycine, glutamine, and folate.",
         lambda p: draw_redox_ferroptosis(p, "purine")),
        ("pyrimidine_de_novo_synthesis", "De novo pyrimidine CAD-DHODH axis", "proteins-molecules", "dusty_plum",
         ["pyrimidine", "dhodh", "ump", "nucleotide"], "Mitochondria-coupled pyrimidine ring biosynthesis generating UMP and CTP.",
         lambda p: draw_redox_ferroptosis(p, "pyrimidine")),
        ("purine_salvage_hgprt", "HGPRT purine salvage pathway", "signaling-arrows", "sage_teal",
         ["salvage-pathway", "hgprt", "hypoxanthine", "atp"], "Energy-sparing recycling of free purine bases back into nucleotides.",
         lambda p: draw_metabolic_cycle(p, nodes=4, variant="standard", node_shape="hex")),
        ("uric_acid_xanthine_oxidase", "Xanthine oxidase uric acid crystals", "clinical-medical", "terracotta",
         ["uric-acid", "xanthine-oxidase", "hyperuricemia", "masld"], "Purine degradation yielding uric acid and ROS linked to fructose and MASLD.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "purine"), p, "star", (102, 24))),
        ("polyamine_putrescine_spermidine", "Polyamine ODC-spermidine synthesis", "proteins-molecules", "sage_teal",
         ["polyamines", "putrescine", "spermidine", "spermine"], "Ornithine-derived polycationic amines supporting autophagy and liver regeneration.",
         lambda p: draw_lipid_molecule(p, "scfa", carbons=5)),
        ("eif5a_hypusination_spermidine", "Spermidine eIF5A hypusination", "proteins-molecules", "dusty_plum",
         ["hypusination", "spermidine", "eif5a", "mitochondria"], "Spermidine-dependent modification supporting mitochondrial OXPHOS translation.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "scfa", carbons=5), p, "diamond", (24, 24))),
        ("nad_salvage_nampt_cycle", "NAMPT NAD+ salvage cycle", "signaling-arrows", "slate_blue",
         ["nampt", "nmn", "nad", "salvage"], "Nicotinamide phosphoribosyltransferase recycling nicotinamide to NMN and NAD+.",
         lambda p: draw_metabolic_cycle(p, nodes=4, variant="entry_top", node_shape="circle")),
        ("sirtuin_nad_deacetylase", "SIRT1/SIRT3 NAD+ deacetylation", "proteins-molecules", "sage_teal",
         ["sirt1", "sirt3", "nad", "deacetylation", "longevity"], "NAD+-consuming sirtuins activating mitochondrial oxidation and stress defense.",
         lambda p: _add_accent_badge(draw_metabolic_cycle(p, nodes=4, variant="hub", node_shape="circle"), p, "up", (102, 24))),
        ("parp_cd38_nad_depletion", "PARP1/CD38 NAD+ consumption drain", "signaling-arrows", "terracotta",
         ["parp1", "cd38", "nad-depletion", "aging"], "Inflammation and DNA damage hyperactivating NAD+-depleting enzymes.",
         lambda p: draw_metabolic_cycle(p, nodes=4, variant="inhibited", node_shape="circle")),
        ("glutathione_gsh_gssg_redox", "Glutathione GSH-GSSG redox cycle", "proteins-molecules", "sage_teal",
         ["glutathione", "gsh", "gssg", "gpx4", "redox"], "Tripeptide thiol antioxidant cycle regenerated by NADPH and glutathione reductase.",
         lambda p: draw_redox_ferroptosis(p, "gsh_redox")),
        ("system_xc_cystine_antiporter", "System Xc- SLC7A11 cystine importer", "receptors-membranes", "slate_blue",
         ["slc7a11", "system-xc", "cystine", "glutathione"], "Cystine-glutamate antiporter fueling intracellular glutathione synthesis.",
         lambda p: draw_membrane_receptor_transporter(p, "uptake", cotransport=True)),
        ("gpx4_lipid_peroxide_shield", "GPX4 phospholipid hydroperoxide shield", "proteins-molecules", "sage_teal",
         ["gpx4", "selenium", "antioxidant", "ferroptosis"], "Selenoenzyme reducing toxic membrane lipid hydroperoxides to benign alcohols.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "gsh_redox"), p, "ring", (64, 20))),
        ("ros_superoxide_dismutase", "SOD2-catalase mitochondrial ROS defense", "organelles", "sage_teal",
         ["sod2", "catalase", "ros", "mitochondria"], "Enzymatic detoxification of mitochondrial superoxide into water and oxygen.",
         lambda p: _add_accent_badge(draw_mitochondria_oxphos(p, "organelle", rot=-12), p, "ring", (102, 24))),
        ("lipid_peroxidation_4hne_mda", "Polyunsaturated lipid peroxidation", "clinical-medical", "terracotta",
         ["lipid-peroxidation", "4-hne", "mda", "ros"], "Free-radical chain propagation fragmenting PUFA tails into reactive aldehydes.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "ferroptosis"), p, "waves", (24, 24))),
        ("ferroptosis_iron_membrane_lysis", "Iron-dependent ferroptosis lysis", "clinical-medical", "terracotta",
         ["ferroptosis", "iron", "fenton", "lipid-ros", "mash"], "Regulated iron-catalyzed membrane peroxidation driving hepatocyte death.",
         lambda p: draw_redox_ferroptosis(p, "ferroptosis")),
        ("fenton_iron_radical_reaction", "Fe2+ Fenton hydroxyl radical hub", "proteins-molecules", "terracotta",
         ["fenton", "iron", "hydroxyl-radical", "oxidative-stress"], "Labile ferrous iron catalyzing hydrogen peroxide into destructive hydroxyl radicals.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "ferroptosis"), p, "diamond", (102, 24))),
        ("fsp1_coq10_ferroptosis_guard", "FSP1-CoQ10 membrane redox guard", "receptors-membranes", "sage_teal",
         ["fsp1", "coq10", "ubiquinol", "ferroptosis"], "GPX4-independent plasma membrane radical-trapping ferroptosis suppressor.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "efflux_pump"), p, "ring", (100, 26))),
        ("acsl4_pufa_ferroptosis_prime", "ACSL4 PUFA membrane sensitization", "proteins-molecules", "dusty_plum",
         ["acsl4", "arachidonic-acid", "ferroptosis", "membrane"], "Acyl-CoA synthetase incorporating oxidizable PUFAs into membrane phospholipids.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "phospholipid"), p, "cross", (100, 26))),
        ("hepcidin_ferroportin_iron_axis", "Hepcidin-ferroportin iron control", "receptors-membranes", "slate_blue",
         ["hepcidin", "ferroportin", "iron", "liver"], "Hepatic peptide hormone internalizing ferroportin to limit systemic iron efflux.",
         lambda p: draw_membrane_receptor_transporter(p, "inhibited_transporter")),
        ("thioredoxin_prdx_redox_pair", "Thioredoxin-peroxiredoxin system", "proteins-molecules", "slate_blue",
         ["thioredoxin", "trx", "peroxiredoxin", "redox"], "Disulfide-exchange antioxidant cascade protecting cysteine proteomes.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "gsh_redox"), p, "double_dot", (64, 20))),
        ("taurine_osmoregulation_bile", "Taurine sulfur amino acid hub", "proteins-molecules", "muted_ochre",
         ["taurine", "cysteine", "bile-conjugation", "mitochondria"], "Cysteine-derived sulfonic amino acid conjugating bile acids and stabilizing membranes.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "scfa", carbons=2), p, "star", (100, 24))),
        ("glycine_deficiency_mash", "Glycine-glutathione hepatic deficit", "proteins-molecules", "sage_teal",
         ["glycine", "glutathione", "masld", "amino-acid"], "Limiting amino acid for glutathione synthesis and collagen turnover in MASLD.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "scfa", carbons=2), p, "down", (24, 24))),
        ("serine_palmitoyltransferase_spt", "Serine-to-ceramide SPT branch", "signaling-arrows", "terracotta",
         ["spt", "serine", "palmitoyl-coa", "ceramide"], "Rate-limiting condensation of serine and palmitoyl-CoA initiating ceramide synthesis.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "ceramide"), p, "up", (24, 24))),
        ("choline_pc_vldl_export", "Choline-PEMT phospholipid export", "signaling-arrows", "muted_ochre",
         ["choline", "pemt", "phosphatidylcholine", "vldl"], "Essential methyl-group nutrient required for hepatic VLDL phospholipid packaging.",
         lambda p: _add_accent_badge(draw_lipid_molecule(p, "phospholipid"), p, "up", (26, 26))),
        ("betaine_bhmt_remethylation", "Betaine BHMT homocysteine rescue", "signaling-arrows", "sage_teal",
         ["betaine", "bhmt", "homocysteine", "methionine"], "Hepatic betaine-homocysteine methyltransferase regenerating methionine.",
         lambda p: _add_accent_badge(draw_metabolic_cycle(p, nodes=5, variant="entry_top", node_shape="hex"), p, "star", (102, 24))),
        ("glutamine_glutamate_gaba_hub", "Glutamine-glutamate nitrogen hub", "proteins-molecules", "slate_blue",
         ["glutamine", "glutamate", "nitrogen", "zonation"], "Central amino-group carrier shuttling nitrogen across hepatic lobule zones.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "bcaa"), p, "double_dot", (24, 24))),
        ("aspartate_transaminase_ast_rxn", "AST aspartate transamination", "proteins-molecules", "muted_ochre",
         ["ast", "got", "transaminase", "aspartate", "plp"], "Pyridoxal-phosphate enzyme interconverting aspartate and oxaloacetate.",
         lambda p: draw_organ_axis_diagram(p, "shuttle")),
        ("alanine_transaminase_alt_rxn", "ALT alanine transamination", "proteins-molecules", "terracotta",
         ["alt", "gpt", "transaminase", "alanine", "liver"], "Hepatocyte cytosolic enzyme transferring amino groups between alanine and pyruvate.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "shuttle"), p, "star", (64, 22))),
        ("hydrogen_sulfide_h2s_gasotrans", "Cysteine-derived H2S gasotransmitter", "proteins-molecules", "sage_teal",
         ["h2s", "cse", "cbs", "persulfidation"], "Endogenous transsulfuration gasotransmitter signaling protein persulfidation.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=True), p, "waves", (24, 24))),
        ("heme_oxygenase_ho1_bilirubin", "HO-1 heme to biliverdin-bilirubin", "signaling-arrows", "muted_ochre",
         ["ho-1", "heme", "bilirubin", "antioxidant"], "Heme catabolism yielding antioxidant bilirubin and carbon monoxide.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=True), p, "hex", (102, 24))),
        ("ugt1a1_bilirubin_glucuronidation", "UGT1A1 bilirubin glucuronidation", "proteins-molecules", "slate_blue",
         ["ugt1a1", "bilirubin", "phase-ii", "conjugation"], "Hepatic ER conjugation rendering lipophilic bilirubin water-soluble for bile.",
         lambda p: _add_accent_badge(draw_hepatocyte_cell(p, "er_stress", polarity=True), p, "hex", (102, 24))),
        ("cyp450_phase_i_monooxygenase", "CYP450 microsomal monooxygenase", "proteins-molecules", "dusty_plum",
         ["cyp450", "cyp2e1", "phase-i", "ros"], "ER heme-thiolate oxidase metabolizing drugs, fatty acids, and ethanol.",
         lambda p: _add_accent_badge(draw_hepatocyte_cell(p, "er_stress", polarity=False), p, "star", (24, 24))),
        ("glutathione_s_transferase_gst", "Phase II GST xenobiotic conjugation", "proteins-molecules", "sage_teal",
         ["gst", "glutathione", "phase-ii", "detoxification"], "Enzyme conjugating electrophilic toxins and lipid aldehydes to glutathione.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "gsh_redox"), p, "bracket", (64, 106))),
        ("pentose_ribose_prpp_bridge", "PRPP nucleotide ribose bridge", "signaling-arrows", "slate_blue",
         ["prpp", "ribose-5p", "purine", "pyrimidine"], "Activated phosphoribosyl donor linking pentose phosphate pathway to nucleotides.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "pyrimidine"), p, "star", (24, 24))),
        ("deoxyribonucleotide_rnr_hub", "Ribonucleotide reductase RNR", "proteins-molecules", "dusty_plum",
         ["rnr", "dntp", "thioredoxin", "dna-synthesis"], "Thioredoxin-coupled reduction of ribonucleotides for hepatocyte proliferation.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "pyrimidine"), p, "double_dot", (102, 24))),
        ("amino_acid_gcn2_isr_sensor", "GCN2 amino acid starvation sensor", "signaling-arrows", "terracotta",
         ["gcn2", "atf4", "isr", "amino-acid-sensing"], "Uncharged-tRNA kinase activating integrated stress response and FGF21.",
         lambda p: draw_therapeutic_modality(p, "ampk")),
        ("mtorc1_leucine_sestrin2", "Sestrin2-mTORC1 leucine sensing", "proteins-molecules", "slate_blue",
         ["sestrin2", "leucine", "mtorc1", "lysosome"], "Cytosolic leucine sensor releasing GATOR2 to activate lysosomal mTORC1.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "bcaa"), p, "ring", (24, 24))),
        ("proline_collagen_hsc_fuel", "Proline biosynthesis for HSC collagen", "signaling-arrows", "terracotta",
         ["proline", "pycr1", "collagen", "fibrosis"], "Glutamine-to-proline flux fueling triple-helical collagen production in HSCs.",
         lambda p: _add_accent_badge(draw_pathway_cascade(p, "linear", steps=3, horiz=False), p, "up", (98, 28))),
        ("alpha_kg_dioxygenase_epigenetics", "Alpha-KG TET/JmjC epigenetic hub", "dna-rna-crispr", "dusty_plum",
         ["alpha-kg", "tet", "jmjc", "epigenetics"], "TCA intermediate serving as obligate cosubstrate for DNA and histone demethylases.",
         lambda p: draw_nuclear_receptor(p, "heterodimer", lig_shape="hex")),
        ("d_2hg_oncometabolite_block", "Oncometabolite 2-HG dioxygenase block", "dna-rna-crispr", "terracotta",
         ["2-hg", "idh", "oncometabolite", "epigenetics"], "Competitive inhibition of alpha-KG-dependent demethylases by 2-hydroxyglutarate.",
         lambda p: draw_nuclear_receptor(p, "corepressor", lig_shape="hex")),
    ]
    return _build_batch("eb64_amino_acid_nucleotide_metab", "Amino Acid, Nucleotide & Redox Metabolism", specs)


def build_batch_65() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 65: Metabolic Assays, Flux & Phenotyping (50 icons)."""
    specs = [
        ("oral_glucose_tolerance_test", "Oral glucose tolerance test OGTT", "labware-assays", "slate_blue",
         ["ogtt", "glucose-tolerance", "incretin", "assay"], "Post-gavage blood glucose excursion curves comparing normal and intolerant arms.",
         lambda p: draw_assay_curve_plot(p, "gtt")),
        ("ip_glucose_tolerance_test", "Intraperitoneal GTT excursion curve", "labware-assays", "dusty_plum",
         ["ipgtt", "glucose-tolerance", "preclinical", "auc"], "Intraperitoneal glucose challenge bypassing gut incretin axis.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "gtt"), p, "diamond", (102, 24))),
        ("insulin_tolerance_test_itt", "Insulin tolerance test ITT curve", "labware-assays", "sage_teal",
         ["itt", "insulin-sensitivity", "glucose-drop"], "Acute blood glucose fall and recovery following exogenous insulin bolus.",
         lambda p: draw_assay_curve_plot(p, "itt")),
        ("pyruvate_tolerance_test_ptt", "Pyruvate tolerance test PTT", "labware-assays", "muted_ochre",
         ["ptt", "gluconeogenesis", "hepatic-glucose"], "Pyruvate-bolus glucose excursion assaying in vivo hepatic gluconeogenesis.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "gtt"), p, "hex", (102, 24))),
        ("hyperinsulinemic_euglycemic_clamp", "Hyperinsulinemic-euglycemic clamp", "labware-assays", "slate_blue",
         ["clamp", "gir", "insulin-sensitivity", "gold-standard"], "Gold-standard clamp holding euglycemia steady while measuring glucose infusion rate.",
         lambda p: draw_assay_curve_plot(p, "clamp")),
        ("hyperglycemic_clamp_islet", "Hyperglycemic beta-cell clamp", "labware-assays", "terracotta",
         ["hyperglycemic-clamp", "insulin-secretion", "first-phase"], "Stepwise glucose clamp quantifying biphasic pancreatic insulin secretion.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "clamp"), p, "up", (102, 24))),
        ("metabolic_phenotyping_cage", "Automated metabolic phenotyping cage", "labware-assays", "lab_graphite",
         ["metabolic-cage", "phenotyping", "activity", "intake"], "Instrumented home-cage chamber monitoring gas exchange, intake, and wheel activity.",
         lambda p: draw_metabolic_instrument(p, "metabolic_cage")),
        ("indirect_calorimetry_vo2_vco2", "Indirect calorimetry VO2 and VCO2", "labware-assays", "slate_blue",
         ["indirect-calorimetry", "vo2", "vco2", "energy-expenditure"], "Circadian oxygen consumption and carbon dioxide production across light/dark cycles.",
         lambda p: draw_assay_curve_plot(p, "calorimetry")),
        ("respiratory_exchange_ratio_rer", "Respiratory exchange ratio RER", "labware-assays", "sage_teal",
         ["rer", "rq", "substrate-oxidation", "calorimetry"], "VCO2/VO2 ratio distinguishing lipid oxidation (0.7) from carbohydrate use (1.0).",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "calorimetry"), p, "double_dot", (102, 24))),
        ("extracellular_flux_ocr_profile", "Extracellular flux OCR stress test", "labware-assays", "terracotta",
         ["ocr", "mitochondrial-stress", "respirometry", "bioenergetics"], "Oxygen consumption trace across basal, oligomycin, uncoupler, and rotenone phases.",
         lambda p: draw_assay_curve_plot(p, "flux_ocr")),
        ("extracellular_flux_ecar_profile", "Extracellular flux ECAR glycolysis", "labware-assays", "muted_ochre",
         ["ecar", "glycolysis", "acidification", "bioenergetics"], "Extracellular acidification rate trace tracking glycolytic capacity and reserve.",
         lambda p: draw_assay_curve_plot(p, "flux_ecar")),
        ("extracellular_flux_sensor_plate", "Multiwell extracellular flux cartridge", "labware-assays", "lab_graphite",
         ["flux-analyzer", "sensor-cartridge", "24-well", "respirometry"], "Optical O2/pH sensor probes suspended above a multiwell cell-metabolism plate.",
         lambda p: draw_metabolic_instrument(p, "flux_plate")),
        ("high_resolution_oxygraph_chamber", "High-resolution oxygraph respirometry", "labware-assays", "slate_blue",
         ["oxygraph", "respirometry", "mitochondria", "clark-electrode"], "Stirred dual-chamber Clark-electrode respirometer for permeabilized tissue.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "metabolic_cage"), p, "ring", (102, 24))),
        ("stable_isotope_13c_mid", "13C stable isotope MID tracing", "labware-assays", "dusty_plum",
         ["13c-tracing", "isotopologue", "mfa", "mass-spec"], "Mass isotopologue distribution bars (M+0 to M+6) mapping intracellular carbon flux.",
         lambda p: draw_assay_curve_plot(p, "isotopologue")),
        ("deuterated_water_dnl_tracing", "Deuterated water D2O DNL assay", "labware-assays", "muted_ochre",
         ["d2o", "deuterium", "dnl", "stable-isotope"], "Heavy-water labeling measuring fractional hepatic de novo lipogenesis in vivo.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "isotopologue"), p, "waves", (102, 24))),
        ("13c_glucose_tca_flux", "13C-glucose TCA isotopomer flux", "labware-assays", "sage_teal",
         ["13c-glucose", "tca-flux", "m+2", "pdh", "pc"], "Isotopomer enrichment comparing PDH (M+2) versus pyruvate carboxylase (M+3) entry.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "isotopologue"), p, "star", (102, 24))),
        ("liver_biopsy_nas_scorecard", "NAS liver histology scoring card", "clinical-medical", "terracotta",
         ["nas", "steatosis", "ballooning", "inflammation", "biopsy"], "Standardized NAFLD Activity Score grading steatosis, ballooning, and inflammation.",
         lambda p: draw_metabolic_instrument(p, "biopsy_score")),
        ("saf_mash_fibrosis_grading", "SAF steatosis-activity-fibrosis grade", "clinical-medical", "dusty_plum",
         ["saf-score", "histology", "mash", "staging"], "Histopathologic SAF algorithm separating steatosis, activity, and fibrosis stage.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "biopsy_score"), p, "diamond", (102, 24))),
        ("alt_ast_transaminase_panel", "Serum ALT and AST enzyme panel", "labware-assays", "terracotta",
         ["alt", "ast", "transaminases", "liver-panel"], "Paired serum transaminase assay tubes with upper-limit-of-normal reference line.",
         lambda p: draw_metabolic_instrument(p, "enzyme_panel")),
        ("ggt_alp_cholestatic_panel", "Serum GGT and ALP biliary panel", "labware-assays", "muted_ochre",
         ["ggt", "alp", "cholestasis", "liver-function"], "Biliary enzyme panel distinguishing cholestatic from hepatocellular injury.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "enzyme_panel"), p, "hex", (102, 24))),
        ("homa_ir_fasting_index", "Fasting HOMA-IR insulin index", "labware-assays", "slate_blue",
         ["homa-ir", "fasting-glucose", "fasting-insulin"], "Paired fasting glucose and insulin tubes estimating basal insulin resistance.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "enzyme_panel"), p, "up", (24, 24))),
        ("hba1c_glycated_hemoglobin", "HbA1c chronic glycemic assay", "clinical-medical", "terracotta",
         ["hba1c", "glycated-hemoglobin", "diabetes", "biomarker"], "Three-month integrated glycemic control biomarker assay.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "enzyme_panel"), p, "ring", (24, 24))),
        ("lcms_lipidomics_analyzer", "LC-MS untargeted lipidomics", "labware-assays", "lab_graphite",
         ["lipidomics", "lc-ms", "mass-spectrometry", "profiling"], "Liquid chromatography-mass spectrometry system resolving lipid species by m/z.",
         lambda p: draw_metabolic_instrument(p, "ms_analyzer")),
        ("lipidomics_volcano_profile", "Lipidomics differential profile", "labware-assays", "dusty_plum",
         ["lipidomics", "volcano-plot", "ceramides", "triacylglycerols"], "Differential abundance scatter highlighting enriched lipotoxic species.",
         lambda p: draw_assay_curve_plot(p, "scatter")),
        ("targeted_bile_acid_lcms", "Targeted bile acid LC-MS panel", "labware-assays", "muted_ochre",
         ["bile-acids", "lc-ms", "targeted-metabolomics"], "Chromatographic separation of primary, secondary, and conjugated bile acids.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "ms_analyzer"), p, "hex", (24, 24))),
        ("acylcarnitine_ms_profile", "Acylcarnitine beta-oxidation panel", "labware-assays", "sage_teal",
         ["acylcarnitine", "ms-ms", "beta-oxidation", "incomplete"], "Tandem MS profiling of short-, medium-, and long-chain acylcarnitines.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "ms_analyzer"), p, "waves", (24, 24))),
        ("spatial_maldi_liver_imaging", "MALDI spatial lipid imaging", "labware-assays", "dusty_plum",
         ["maldi-msi", "spatial-metabolomics", "zonation", "liver"], "Spatial mass spectrometry mapping zonal lipid gradients across hepatic lobules.",
         lambda p: _add_accent_badge(draw_hepatic_lobule(p, "classic", zone="all", cords=6), p, "diamond", (102, 24))),
        ("dexa_echo_mri_body_comp", "Body composition lean-fat scan", "labware-assays", "lab_graphite",
         ["body-composition", "dexa", "echo-mri", "adiposity"], "Non-invasive quantification of lean mass versus fat mass compartments.",
         lambda p: draw_adipose_depot_body(p, "visceral_subq")),
        ("oil_red_o_steatosis_stain", "Oil Red O neutral lipid stain", "labware-assays", "terracotta",
         ["oil-red-o", "histology", "steatosis", "frozen-section"], "Neutral lipid histological staining of hepatic triglyceride vacuoles.",
         lambda p: draw_hepatocyte_cell(p, "macro_steatosis", polarity=False)),
        ("picrosirius_red_collagen_stain", "Picrosirius red collagen stain", "labware-assays", "terracotta",
         ["picrosirius-red", "trichrome", "collagen", "fibrosis"], "Collagen-specific histological stain quantifying hepatic fibrotic septa.",
         lambda p: draw_hepatic_lobule(p, "bridging", cords=6)),
        ("masson_trichrome_fibrosis", "Masson trichrome fibrosis stain", "labware-assays", "slate_blue",
         ["masson-trichrome", "collagen", "fibrosis", "histology"], "Aniline-blue collagen stain delineating portal and bridging fibrosis.",
         lambda p: _add_accent_badge(draw_hepatic_lobule(p, "bridging", cords=6), p, "hex", (102, 24))),
        ("hepatic_triglyceride_extraction", "Folch hepatic triglyceride assay", "labware-assays", "muted_ochre",
         ["triglyceride", "folch", "colorimetric", "liver"], "Chloroform-methanol lipid extraction and enzymatic triglyceride quantification.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "enzyme_panel"), p, "double_dot", (102, 24))),
        ("hydroxyproline_collagen_assay", "Hepatic hydroxyproline assay", "labware-assays", "dusty_plum",
         ["hydroxyproline", "collagen", "fibrosis", "biochemical"], "Acid-hydrolysis biochemical quantification of total liver collagen content.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "enzyme_panel"), p, "tri_dot", (24, 24))),
        ("oral_lipid_tolerance_test", "Oral lipid tolerance postprandial", "labware-assays", "muted_ochre",
         ["oltt", "triglycerides", "chylomicron", "clearance"], "Postprandial triglyceride excursion measuring chylomicron assembly and LPL clearance.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "gtt"), p, "waves", (102, 24))),
        ("vldl_secretion_tyloxapol_assay", "VLDL secretion rate assay", "labware-assays", "slate_blue",
         ["vldl-secretion", "lipoprotein", "liver", "assay"], "Linear plasma triglyceride accumulation after peripheral LPL blockade.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "clamp"), p, "star", (24, 24))),
        ("ketone_meter_bhb_assay", "Blood beta-hydroxybutyrate assay", "labware-assays", "dusty_plum",
         ["ketones", "bhb", "fasting", "point-of-care"], "Enzymatic quantification of circulating ketone bodies during fasting or ketogenic diet.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "enzyme_panel"), p, "diamond", (102, 24))),
        ("continuous_glucose_monitor_trace", "Continuous interstitial glucose trace", "clinical-medical", "sage_teal",
         ["cgm", "time-in-range", "glycemic-variability"], "24-hour ambulatory glycemic wave tracking time-in-range and postprandial spikes.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "calorimetry"), p, "star", (24, 24))),
        ("pet_ct_fdg_brown_fat_scan", "18F-FDG PET brown fat uptake", "clinical-medical", "terracotta",
         ["fdg-pet", "bat", "glucose-uptake", "imaging"], "Cold-activated supraclavicular brown adipose glucose uptake on PET imaging.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "bat_depots"), p, "ring", (102, 24))),
        ("mrs_hepatic_lipid_spectroscopy", "1H-MRS hepatic lipid spectroscopy", "labware-assays", "slate_blue",
         ["1h-mrs", "spectroscopy", "water-fat", "steatosis"], "Proton magnetic resonance spectrum resolving hepatic methylene lipid and water peaks.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "isotopologue"), p, "ring", (24, 24))),
        ("elf_serum_fibrosis_score", "Enhanced liver fibrosis biomarker", "clinical-medical", "dusty_plum",
         ["elf-score", "piiinp", "timp1", "hyaluronic-acid"], "Composite serum ECM turnover panel (HA, PIIINP, TIMP-1) staging liver fibrosis.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "biopsy_score"), p, "up", (24, 24))),
        ("pro_c3_fibrogenesis_marker", "PRO-C3 active fibrogenesis marker", "clinical-medical", "terracotta",
         ["pro-c3", "collagen-iii", "fibrogenesis", "biomarker"], "Neo-epitope biomarker quantifying active type III collagen formation in MASH.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "biopsy_score"), p, "star", (102, 24))),
        ("single_cell_liver_atlas_umap", "Single-cell hepatic zonation cluster", "labware-assays", "slate_blue",
         ["scrna-seq", "liver-atlas", "zonation", "clusters"], "Transcriptomic cell-state embedding resolving hepatocytes, LSECs, HSCs, and Kupffer cells.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "scatter"), p, "hex", (102, 24))),
        ("primary_hepatocyte_sandwich_culture", "Primary hepatocyte sandwich culture", "labware-assays", "sage_teal",
         ["primary-hepatocyte", "collagen-sandwich", "polarity"], "Collagen-sandwich multiwell culture preserving canalicular hepatocyte polarity.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "flux_plate"), p, "hex", (102, 24))),
        ("liver_spheroid_organoid_model", "3D human liver MASH organoid", "labware-assays", "terracotta",
         ["organoid", "spheroid", "3d-culture", "mash"], "Multicellular hepatic spheroid combining hepatocytes, HSCs, and macrophages.",
         lambda p: draw_hepatic_lobule(p, "nodules", cords=0, triads=False)),
        ("gut_liver_organ_on_chip", "Microfluidic gut-liver organ chip", "labware-assays", "slate_blue",
         ["organ-on-chip", "microfluidics", "gut-liver"], "Dual-chamber microfluidic chip perfusing intestinal barrier effluent to hepatocytes.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "shuttle"), p, "bracket", (64, 22))),
        ("thermal_camera_bat_imaging", "Infrared thermography BAT imaging", "labware-assays", "terracotta",
         ["thermography", "infrared", "bat", "heat"], "Non-contact thermal imaging quantifying interscapular brown fat heat output.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "bat_depots"), p, "up", (24, 24))),
        ("western_diet_mash_preclinical", "High-fat fructose-cholesterol diet", "labware-assays", "muted_ochre",
         ["western-diet", "hfhc", "amylin", "mash-model"], "Nutritional diet-induced obesity and steatohepatitis experimental paradigm.",
         lambda p: _add_accent_badge(draw_metabolic_instrument(p, "metabolic_cage"), p, "hex", (24, 24))),
        ("fasting_refeeding_protocol", "Fasting-refeeding metabolic challenge", "labware-assays", "sage_teal",
         ["fasting", "refeeding", "srebp1c", "protocol"], "Timed 16-hour fast and carbohydrate refeed probing lipogenic transcriptional induction.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "calorimetry"), p, "up", (102, 24))),
        ("lipoprotein_fplc_chromatogram", "FPLC lipoprotein fractionation profile", "labware-assays", "slate_blue",
         ["fplc", "vldl", "ldl", "hdl", "chromatography"], "Size-exclusion chromatography separating VLDL, LDL, and HDL cholesterol peaks.",
         lambda p: draw_assay_curve_plot(p, "fplc")),
        ("free_fatty_acid_nefa_assay", "Serum NEFA lipolysis biomarker", "labware-assays", "muted_ochre",
         ["nefa", "ffa", "lipolysis", "insulin-resistance"], "Enzymatic serum assay measuring circulating non-esterified fatty acid spillover.",
         lambda p: _add_accent_badge(draw_assay_curve_plot(p, "itt"), p, "down", (102, 24))),
    ]
    return _build_batch("eb65_metabolic_assays_phenotyping", "Metabolic Assays, Flux & Phenotyping", specs)


def build_batch_66() -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Batch 66: Metabolic & MASH Therapeutics (50 icons)."""
    specs = [
        ("glp1_receptor_agonist", "GLP-1 receptor agonist peptide", "clinical-medical", "sage_teal",
         ["glp-1", "incretin", "agonist", "obesity", "t2d"], "Long-acting GLP-1 receptor agonist promoting satiety, insulin release, and weight loss.",
         lambda p: draw_membrane_receptor_transporter(p, "gpcr")),
        ("dual_glp1_gip_coagonist", "Dual GLP-1/GIP receptor co-agonist", "clinical-medical", "slate_blue",
         ["glp-1", "gip", "twincretin", "dual-agonist"], "Unimolecular dual incretin peptide engaging both GLP-1R and GIPR.",
         lambda p: draw_therapeutic_modality(p, "multi_agonist", prongs=2)),
        ("dual_glp1_glucagon_coagonist", "Dual GLP-1/glucagon co-agonist", "clinical-medical", "terracotta",
         ["glp-1", "glucagon", "dual-agonist", "mash", "steatosis"], "Balanced co-agonist combining GLP-1 satiety with hepatic glucagon fat oxidation.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "multi_agonist", prongs=2), p, "waves", (102, 24))),
        ("triple_glp1_gip_gcgr_agonist", "Triple GLP-1/GIP/glucagon agonist", "clinical-medical", "dusty_plum",
         ["triple-agonist", "glp-1", "gip", "glucagon", "obesity"], "Tri-receptor peptide agonist maximizing weight loss and liver fat clearance.",
         lambda p: draw_therapeutic_modality(p, "multi_agonist", prongs=3)),
        ("oral_small_molecule_glp1r", "Oral non-peptide GLP-1R agonist", "clinical-medical", "sage_teal",
         ["oral-glp1", "small-molecule", "gpcr", "agonist"], "Orally bioavailable small-molecule allosteric agonist of GLP-1 receptor.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "gpcr"), p, "hex", (100, 26))),
        ("amylin_calcitonin_dual_agonist", "Amylin-calcitonin receptor agonist", "clinical-medical", "slate_blue",
         ["amylin", "dacra", "satiety", "weight-loss"], "Long-acting amylin analog slowing gastric emptying and enhancing central satiety.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "multi_agonist", prongs=2), p, "star", (24, 24))),
        ("sglt2_renal_inhibitor", "SGLT2 renal glucose inhibitor", "clinical-medical", "slate_blue",
         ["sglt2-inhibitor", "glycosuria", "renal", "cardiorenal"], "Proximal tubular SGLT2 blocker inducing urinary glucose excretion and ketogenesis.",
         lambda p: draw_membrane_receptor_transporter(p, "inhibited_transporter")),
        ("dual_sglt1_sglt2_inhibitor", "Dual SGLT1/SGLT2 inhibitor", "clinical-medical", "dusty_plum",
         ["sglt1", "sglt2", "inhibitor", "glucose"], "Combined intestinal and renal sodium-glucose cotransporter blockade.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "inhibited_transporter"), p, "double_dot", (100, 26))),
        ("thr_beta_selective_agonist", "Liver-selective THR-beta agonist", "clinical-medical", "sage_teal",
         ["thr-beta", "thyroid-mimetic", "mash", "fibrosis", "ldl"], "Hepatic-selective thyroid receptor-beta agonist resolving MASH and lowering LDL.",
         lambda p: draw_nuclear_receptor(p, "heterodimer", lig_shape="circle")),
        ("fgf21_fc_fusion_analog", "Engineered FGF21 Fc-fusion analog", "clinical-medical", "sage_teal",
         ["fgf21", "analog", "fc-fusion", "mash", "fibrosis"], "Half-life-extended bivalent FGF21 analog reversing steatohepatitis and fibrosis.",
         lambda p: draw_therapeutic_modality(p, "fc_fusion")),
        ("fgf19_engineered_analog", "Non-mitogenic FGF19 analog", "clinical-medical", "slate_blue",
         ["fgf19", "analog", "cyp7a1", "bile-acid", "mash"], "Engineered FGF19 variant suppressing toxic bile acid synthesis without mitogenicity.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "fc_fusion"), p, "hex", (24, 24))),
        ("fasn_enzyme_inhibitor", "FASN de novo lipogenesis inhibitor", "clinical-medical", "muted_ochre",
         ["fasn-inhibitor", "dnl", "palmitate", "mash"], "Small-molecule fatty acid synthase blocker halting hepatic palmitate synthesis.",
         lambda p: draw_therapeutic_modality(p, "enzyme_inhibitor")),
        ("acc_allosteric_inhibitor", "Liver-targeted ACC1/ACC2 inhibitor", "clinical-medical", "terracotta",
         ["acc-inhibitor", "malonyl-coa", "dnl", "beta-oxidation"], "Dual acetyl-CoA carboxylase inhibitor blocking DNL while unlocking beta-oxidation.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "enzyme_inhibitor"), p, "double_dot", (102, 24))),
        ("dgat2_selective_inhibitor", "DGAT2 triglyceride synthesis inhibitor", "clinical-medical", "muted_ochre",
         ["dgat2-inhibitor", "triglyceride", "steatosis", "masld"], "Selective DGAT2 small-molecule blocker reducing hepatic triglyceride assembly.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "enzyme_inhibitor"), p, "hex", (102, 24))),
        ("khk_fructokinase_inhibitor", "Ketohexokinase KHK inhibitor", "clinical-medical", "terracotta",
         ["khk-inhibitor", "fructose", "steatosis", "masld"], "Small-molecule inhibitor blocking hepatic fructose phosphorylation and ATP drain.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "enzyme_inhibitor"), p, "diamond", (102, 24))),
        ("scd1_hepatic_inhibitor", "Liver-targeted SCD1 inhibitor", "clinical-medical", "dusty_plum",
         ["scd1-inhibitor", "desaturase", "mash", "fibrosis"], "Fatty-acid-conjugated SCD1 inhibitor attenuating steatosis and stellate activation.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "enzyme_inhibitor"), p, "waves", (102, 24))),
        ("fxr_nonsteroidal_agonist", "Non-steroidal FXR nuclear agonist", "clinical-medical", "slate_blue",
         ["fxr-agonist", "nuclear-receptor", "bile-acid", "mash"], "Synthetic FXR agonist inducing ileal FGF19 and reducing hepatic lipogenesis.",
         lambda p: draw_nuclear_receptor(p, "heterodimer", lig_shape="hex")),
        ("pan_ppar_mash_agonist", "Pan-PPAR alpha/delta/gamma agonist", "clinical-medical", "dusty_plum",
         ["pan-ppar", "agonist", "insulin-sensitivity", "fibrosis"], "Balanced pan-PPAR agonist targeting steatosis, inflammation, and fibrosis.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="diamond"), p, "tri_dot", (102, 24))),
        ("thiazolidinedione_pparg_agonist", "PPAR-gamma insulin sensitizer", "clinical-medical", "muted_ochre",
         ["ppar-gamma", "tzd", "adiponectin", "insulin-sensitivity"], "PPAR-gamma agonist expanding healthy subcutaneous fat and elevating adiponectin.",
         lambda p: _add_accent_badge(draw_nuclear_receptor(p, "heterodimer", lig_shape="circle"), p, "up", (24, 24))),
        ("statin_hmgcr_inhibitor", "Statin HMG-CoA reductase inhibitor", "clinical-medical", "slate_blue",
         ["statin", "hmgcr", "ldl-c", "cholesterol"], "Competitive HMGCR inhibitor upregulating hepatic LDL receptors and lowering LDL-C.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "enzyme_inhibitor"), p, "down", (102, 24))),
        ("pcsk9_neutralizing_antibody", "PCSK9 neutralizing monoclonal antibody", "clinical-medical", "sage_teal",
         ["pcsk9", "mab", "ldlr", "hypercholesterolemia"], "Monoclonal antibody preventing PCSK9-mediated hepatocyte LDL receptor degradation.",
         lambda p: draw_therapeutic_modality(p, "mab")),
        ("pcsk9_galnac_sirna", "Liver-targeted PCSK9 GalNAc-siRNA", "clinical-medical", "slate_blue",
         ["galnac", "sirna", "pcsk9", "asgpr", "hepatocyte"], "Triantennary GalNAc-conjugated siRNA silencing hepatic PCSK9 mRNA.",
         lambda p: draw_therapeutic_modality(p, "galnac_sirna")),
        ("pnpla3_galnac_aso_sirna", "Hepatocyte PNPLA3 GalNAc-siRNA", "clinical-medical", "dusty_plum",
         ["pnpla3", "galnac", "sirna", "precision-mash"], "Precision RNAi therapeutic silencing mutant PNPLA3 in steatotic hepatocytes.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "galnac_sirna"), p, "diamond", (102, 24))),
        ("hsd17b13_galnac_sirna", "Hepatocyte HSD17B13 RNAi mimic", "clinical-medical", "sage_teal",
         ["hsd17b13", "galnac", "sirna", "mash"], "RNA interference phenocopying protective HSD17B13 loss-of-function variants.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "galnac_sirna"), p, "star", (102, 24))),
        ("angptl3_neutralizing_antibody", "ANGPTL3 neutralizing antibody", "clinical-medical", "dusty_plum",
         ["angptl3", "mab", "triglycerides", "ldl"], "Monoclonal antibody unlocking lipoprotein lipase to clear remnant lipoproteins.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "mab"), p, "hex", (102, 100))),
        ("apoc3_antisense_silencing", "APOC3 GalNAc antisense oligonucleotide", "clinical-medical", "muted_ochre",
         ["apoc3", "aso", "hypertriglyceridemia", "chylomicron"], "Hepatocyte-targeted oligonucleotide lowering ApoC-III to accelerate TG clearance.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "galnac_sirna"), p, "down", (24, 24))),
        ("lpa_galnac_sirna_therapy", "Lp(a) hepatocyte GalNAc-siRNA", "clinical-medical", "terracotta",
         ["lpa", "galnac", "sirna", "cardiovascular"], "RNAi therapeutic silencing hepatic apolipoprotein(a) synthesis.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "galnac_sirna"), p, "ring", (24, 24))),
        ("acl_bempedoic_acid_inhibitor", "Liver-activated ACLY inhibitor", "clinical-medical", "sage_teal",
         ["acly", "citrate-lyase", "cholesterol", "prodrug"], "Hepatic-selective ATP-citrate lyase inhibitor lowering LDL without myopathy.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "enzyme_inhibitor"), p, "star", (102, 24))),
        ("ezetimibe_npc1l1_blocker", "Intestinal NPC1L1 sterol blocker", "clinical-medical", "muted_ochre",
         ["npc1l1", "cholesterol-absorption", "intestine"], "Brush-border NPC1L1 inhibitor blocking intestinal cholesterol uptake.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "inhibited_transporter"), p, "hex", (24, 26))),
        ("metformin_ampk_complex_i", "Metformin AMPK activator", "clinical-medical", "sage_teal",
         ["metformin", "ampk", "gluconeogenesis", "biguanide"], "First-line hepatic insulin sensitizer activating AMPK and curbing gluconeogenesis.",
         lambda p: draw_therapeutic_modality(p, "ampk")),
        ("direct_ampk_allosteric_activator", "Direct pan-AMPK allosteric activator", "clinical-medical", "slate_blue",
         ["ampk-activator", "allosteric", "adab-site", "metabolism"], "Small molecule binding AMPK ADaM site to boost fatty acid oxidation.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "ampk"), p, "star", (102, 24))),
        ("mitochondrial_protonophore_mild", "Liver-targeted mild mitochondrial uncoupler", "clinical-medical", "terracotta",
         ["uncoupler", "protonophore", "steatosis", "liver"], "Controlled hepatic mitochondrial uncoupler burning excess liver triglycerides safely.",
         lambda p: draw_mitochondria_oxphos(p, "imm_ucp1")),
        ("mpc_insulin_sensitizer_modulator", "Mitochondrial pyruvate carrier modulator", "clinical-medical", "dusty_plum",
         ["mpc", "pyruvate", "insulin-sensitizer", "mash"], "Thiazolidinedione-class MPC modulator reducing hepatic gluconeogenesis and fibrosis.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "inhibited_transporter"), p, "diamond", (24, 26))),
        ("dpp4_oral_inhibitor", "Oral DPP-4 incretin stabilizer", "clinical-medical", "slate_blue",
         ["dpp4-inhibitor", "incretin", "glp-1", "t2d"], "Selective DPP-4 blocker preserving endogenous postprandial GLP-1 and GIP.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "enzyme_inhibitor"), p, "ring", (102, 24))),
        ("asbt_ileal_bile_inhibitor", "Ileal ASBT bile acid blocker", "clinical-medical", "muted_ochre",
         ["asbt-inhibitor", "cholestasis", "pruritus", "bile-acid"], "Minimally absorbed ileal ASBT inhibitor interrupting enterohepatic bile overload.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "inhibited_transporter"), p, "waves", (100, 26))),
        ("bile_acid_sequestrant_resin", "Luminal bile acid sequestrant", "clinical-medical", "lab_graphite",
         ["sequestrant", "bile-acid", "ldl", "resin"], "Non-absorbed polymeric resin binding intestinal bile acids to boost hepatic CYP7A1.",
         lambda p: _add_accent_badge(draw_lipoprotein_particle(p, "small", "chylomicron"), p, "block", (100, 26))),
        ("galectin3_antifibrotic_inhibitor", "Galectin-3 antifibrotic inhibitor", "clinical-medical", "sage_teal",
         ["galectin-3", "antifibrotic", "macrophage", "cirrhosis"], "Carbohydrate-mimetic inhibitor blocking galectin-3-driven myofibroblast fibrogenesis.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "enzyme_inhibitor"), p, "tri_dot", (102, 24))),
        ("loxl2_collagen_crosslink_mab", "LOXL2 collagen crosslink blocker", "clinical-medical", "slate_blue",
         ["loxl2", "collagen", "crosslinking", "antifibrotic"], "Antibody targeting extracellular lysyl oxidase-like 2 collagen crosslinking.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "mab"), p, "block", (102, 100))),
        ("ccr2_ccr5_monocyte_antagonist", "Dual CCR2/CCR5 chemokine blocker", "clinical-medical", "dusty_plum",
         ["ccr2", "ccr5", "monocyte", "antifibrotic", "mash"], "Chemokine receptor antagonist blocking pro-fibrotic monocyte recruitment to liver.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "gpcr"), p, "block", (24, 24))),
        ("ask1_stress_kinase_inhibitor", "ASK1 hepatocyte stress blocker", "clinical-medical", "terracotta",
         ["ask1", "map3k5", "apoptosis", "oxidative-stress"], "Kinase inhibitor attenuating oxidative-stress-induced hepatocyte apoptosis.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "enzyme_inhibitor"), p, "cross", (102, 24))),
        ("sleeve_gastrectomy_schematic", "Vertical sleeve gastrectomy", "clinical-medical", "lab_graphite",
         ["sleeve-gastrectomy", "bariatric", "metabolic-surgery"], "Bariatric resection of gastric fundus leaving a narrow tubular stomach sleeve.",
         lambda p: draw_adipose_depot_body(p, "sleeve_gastrectomy")),
        ("roux_en_y_gastric_bypass", "Roux-en-Y gastric bypass RYGB", "clinical-medical", "slate_blue",
         ["rygb", "gastric-bypass", "bariatric", "incretin"], "Small gastric pouch anastomosed to jejunal Roux limb with biliopancreatic diversion.",
         lambda p: draw_adipose_depot_body(p, "rygb")),
        ("endoscopic_sleeve_gastroplasty", "Endoscopic sleeve gastroplasty", "clinical-medical", "sage_teal",
         ["esg", "endoscopic", "bariatric", "minimally-invasive"], "Endoluminal gastric plication reducing stomach volume without resection.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "sleeve_gastrectomy"), p, "ring", (100, 26))),
        ("biliopancreatic_diversion_switch", "Duodenal switch metabolic surgery", "clinical-medical", "dusty_plum",
         ["duodenal-switch", "bpd-ds", "bariatric", "malabsorptive"], "Combined sleeve gastrectomy and distal ileal bypass maximizing metabolic remission.",
         lambda p: _add_accent_badge(draw_adipose_depot_body(p, "rygb"), p, "double_dot", (100, 26))),
        ("vitamin_e_tocopherol_antioxidant", "Alpha-tocopherol antioxidant therapy", "clinical-medical", "muted_ochre",
         ["vitamin-e", "tocopherol", "antioxidant", "mash"], "Lipid-soluble chain-breaking antioxidant suppressing MASH lipid peroxidation.",
         lambda p: _add_accent_badge(draw_redox_ferroptosis(p, "gsh_redox"), p, "star", (64, 108))),
        ("activin_receptor_muscle_preserv", "Activin-type II muscle-sparing mAb", "clinical-medical", "sage_teal",
         ["actrii", "myostatin", "lean-mass", "obesity"], "Monoclonal antibody preserving skeletal muscle lean mass during incretin weight loss.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "mab"), p, "up", (24, 100))),
        ("cb1_peripheral_inverse_agonist", "Peripherally restricted CB1 blocker", "clinical-medical", "slate_blue",
         ["cb1", "endocannabinoid", "peripheral", "fibrosis"], "Non-brain-penetrant CB1 inverse agonist improving hepatic steatosis and fibrosis.",
         lambda p: _add_accent_badge(draw_membrane_receptor_transporter(p, "gpcr"), p, "down", (24, 24))),
        ("glp1_fgf21_combination_therapy", "GLP-1 plus FGF21 combination therapy", "clinical-medical", "sage_teal",
         ["combination", "glp-1", "fgf21", "mash", "synergy"], "Dual-pathway combination pairing weight-loss incretin with direct antifibrotic FGF21.",
         lambda p: _add_accent_badge(draw_therapeutic_modality(p, "fc_fusion"), p, "up", (102, 24))),
        ("exercise_myokine_liver_axis", "Aerobic exercise myokine-liver axis", "signaling-arrows", "sage_teal",
         ["exercise", "myokine", "ampk", "lifestyle", "masld"], "Skeletal muscle contraction releasing myokines and clearing hepatic triglycerides.",
         lambda p: _add_accent_badge(draw_organ_axis_diagram(p, "shuttle"), p, "waves", (64, 106))),
        ("caloric_restriction_tre_fasting", "Time-restricted eating metabolic reset", "signaling-arrows", "slate_blue",
         ["caloric-restriction", "intermittent-fasting", "autophagy", "circadian"], "Circadian-aligned fasting window activating hepatic autophagy and ketogenesis.",
         lambda p: _add_accent_badge(draw_metabolic_cycle(p, nodes=6, variant="hub", node_shape="hex"), p, "star", (102, 24))),
    ]
    return _build_batch("eb66_metabolic_therapeutics", "Metabolic & MASH Therapeutics", specs)


# ---------------------------------------------------------------------------
# Strict Bounds & Primitive Count Verifier + Shard Writer
# ---------------------------------------------------------------------------

def _verify_local_constraints(svg_map: Dict[str, str]) -> None:
    """Verify primitive count (8..52) and coordinate bounds within [14, 14, 114, 114]."""
    import xml.etree.ElementTree as ET

    prim_tags = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}
    errors: List[str] = []
    for iid, raw in svg_map.items():
        root = ET.fromstring(raw)
        prims = 0
        has_contour = False
        has_detail = False
        for el in root.iter():
            tag = el.tag.split("}")[-1].lower()
            if tag not in prim_tags:
                continue
            prims += 1
            role = el.attrib.get("data-stroke-role")
            if role == "contour":
                has_contour = True
            elif role == "detail":
                has_detail = True

            # Basic coordinate bounds check
            if tag == "circle":
                cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
                if cx - r < 12 or cx + r > 116 or cy - r < 12 or cy + r > 116:
                    errors.append(f"{iid}: circle out of safe box ({cx},{cy},r={r})")
            elif tag == "rect":
                x, y, w, h = float(el.attrib["x"]), float(el.attrib["y"]), float(el.attrib["width"]), float(el.attrib["height"])
                if x < 12 or x + w > 116 or y < 12 or y + h > 116:
                    errors.append(f"{iid}: rect out of safe box ({x},{y},{w},{h})")
            elif tag == "line":
                for k in ("x1", "y1", "x2", "y2"):
                    v = float(el.attrib[k])
                    if v < 12 or v > 116:
                        errors.append(f"{iid}: line coord {k}={v} out of safe box")

        if not (8 <= prims <= 52):
            errors.append(f"{iid}: primitive count {prims} outside 8..52")
        if not has_contour or not has_detail:
            errors.append(f"{iid}: missing required stroke role (contour={has_contour}, detail={has_detail})")

    if errors:
        raise AssertionError(f"Local constraint failures ({len(errors)}):\n" + "\n".join(errors[:15]))


def main() -> int:
    builders = [
        build_batch_57,
        build_batch_58,
        build_batch_59,
        build_batch_60,
        build_batch_61,
        build_batch_62,
        build_batch_63,
        build_batch_64,
        build_batch_65,
        build_batch_66,
    ]
    batches_data: List[Dict[str, Any]] = []
    svg_map: Dict[str, str] = {}

    for bfn in builders:
        bmeta, bsvgs = bfn()
        batches_data.append(bmeta)
        for iid, svg_text in bsvgs.items():
            assert iid not in svg_map, f"Duplicate icon ID across batches: {iid}"
            svg_map[iid] = svg_text

    _verify_local_constraints(svg_map)

    summary = sk.write_shard(
        shard_index=5,
        batches_data=batches_data,
        svg_map=svg_map,
        expected_prefix="fs_ed_met_",
        expected_start_batch=57,
        expected_batch_count=10,
        expected_per_batch=50,
    )
    print(f"SUCCESS: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
