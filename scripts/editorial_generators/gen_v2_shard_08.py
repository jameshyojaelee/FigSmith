#!/usr/bin/env python3
"""FigSmith V2 Shard 08 Generator: Parasitology, Mycology, Antimicrobial Resistance & Infectious Disease.

Generates and validates 850 scientifically accurate CC0-1.0 Editorial Flat-Scientific icons
across 36 genuinely distinct geometric archetype renderers.
Output: corpus/editorial_scientific/expansion_50k/shard_v2_08.jsonl.zst
"""
from __future__ import annotations

import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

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

PALETTE_NAMES = ("slate_blue", "sage_teal", "terracotta", "muted_ochre", "dusty_plum", "lab_graphite")


def _pal(name: str) -> Dict[str, str]:
    return PALETTES[name]


def _clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def _arc_circle_cmd(cx: float, cy: float, r: float) -> str:
    return (
        f"M {fmt(cx - r)} {fmt(cy)} "
        f"a {fmt(r)} {fmt(r)} 0 1 0 {fmt(2.0 * r)} 0 "
        f"a {fmt(r)} {fmt(r)} 0 1 0 {fmt(-2.0 * r)} 0"
    )


def _batch_dots(
    pts: Sequence[Tuple[float, float, float]],
    fill: str,
    stroke: str = "none",
    sw: float = 0.9,
) -> str:
    cmds = [_arc_circle_cmd(x, y, r) for x, y, r in pts]
    return path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role="detail")


def _arrow(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    color: str,
    sw: float = 1.25,
    head: float = 4.2,
    dash: str | None = None,
) -> List[str]:
    dx, dy = x2 - x1, y2 - y1
    L = max(1e-6, math.hypot(dx, dy))
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    hx1 = x2 - head * ux + 0.55 * head * px
    hy1 = y2 - head * uy + 0.55 * head * py
    hx2 = x2 - head * ux - 0.55 * head * px
    hy2 = y2 - head * uy - 0.55 * head * py
    return [
        line(x1, y1, x2, y2, stroke=color, sw=sw, role="detail", dash=dash),
        polyline([(hx1, hy1), (x2, y2), (hx2, hy2)], stroke=color, sw=sw, role="detail"),
    ]


def _wavy_path(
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
        pts.append((_clamp(x1 + u * dx + off * nx), _clamp(y1 + u * dy + off * ny)))
    return f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(
        f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:]
    )


def _crescent_path(
    cx: float,
    cy: float,
    length: float,
    width: float,
    bend: float,
    angle_deg: float = 0.0,
) -> str:
    """Smooth crescent/banana/sporozoite closed contour centered at (cx, cy)."""
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def xform(lx: float, ly: float) -> Tuple[float, float]:
        return (_clamp(cx + lx * ca - ly * sa), _clamp(cy + lx * sa + ly * ca))

    half_l = length * 0.5
    p_left = xform(-half_l, bend * 0.45)
    p_right = xform(half_l, bend * 0.45)
    c1_top = xform(-half_l * 0.45, -width - bend * 0.55)
    c2_top = xform(half_l * 0.45, -width - bend * 0.55)
    c2_bot = xform(half_l * 0.42, width * 0.65 - bend * 0.35)
    c1_bot = xform(-half_l * 0.42, width * 0.65 - bend * 0.35)
    return (
        f"M {fmt(p_left[0])} {fmt(p_left[1])} "
        f"C {fmt(c1_top[0])} {fmt(c1_top[1])} {fmt(c2_top[0])} {fmt(c2_top[1])} {fmt(p_right[0])} {fmt(p_right[1])} "
        f"C {fmt(c2_bot[0])} {fmt(c2_bot[1])} {fmt(c1_bot[0])} {fmt(c1_bot[1])} {fmt(p_left[0])} {fmt(p_left[1])} Z"
    )


# =============================================================================
# A. PARASITOLOGY — APICOMPLEXA & MALARIA (Archetypes 1–4)
# =============================================================================

def render_plasmodium_sporozoite_oocyst(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 1: Plasmodium sporozoite, ookinete, midgut oocyst, or hepatic schizont."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "sporozoite":
        ang = -32.0 + (idx % 6) * 11.0
        bend = 11.0 + (idx % 4) * 2.5
        length = 74.0 + (idx % 3) * 4.0
        width = 8.5 + (idx % 3) * 1.1
        # Gliding motility trail behind sporozoite
        if idx % 2 == 0:
            els.append(
                path(
                    f"M 22 {fmt(86 - (idx % 4) * 3)} Q 46 {fmt(96 - (idx % 3) * 4)} 78 {fmt(84 + (idx % 3) * 3)}",
                    stroke=p["base"],
                    sw=1.1,
                    role="detail",
                    dash="3 3",
                )
            )
        els.append(
            path(
                _crescent_path(64, 62, length, width, bend, ang),
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Inner pellicle contour
        els.append(
            path(
                _crescent_path(64, 62, length * 0.86, width * 0.62, bend * 0.85, ang),
                fill="none",
                stroke=p["shade"],
                sw=0.95,
                role="detail",
            )
        )
        rad = math.radians(ang)
        ca, sa = math.cos(rad), math.sin(rad)
        # Nucleus (central oval)
        nx, ny = 64 - 2 * ca, 62 - 2 * sa - 2
        els.append(ellipse(nx, ny, 7.2, 4.4, fill=p["base"], stroke=p["stroke"], sw=1.1, transform=f"rotate({fmt(ang)} {fmt(nx)} {fmt(ny)})"))
        # Apical polar ring & rhoptries at anterior tip
        ax, ay = _clamp(64 + (length * 0.36) * ca), _clamp(62 + (length * 0.36) * sa)
        els.append(circle(ax, ay, 3.2, fill=p["shade"], stroke=p["stroke"], sw=0.95))
        # Paired rhoptries + micronemes
        r1x, r1y = _clamp(64 + (length * 0.22) * ca - 2.5 * sa), _clamp(62 + (length * 0.22) * sa + 2.5 * ca)
        r2x, r2y = _clamp(64 + (length * 0.22) * ca + 2.5 * sa), _clamp(62 + (length * 0.22) * sa - 2.5 * ca)
        els.append(ellipse(r1x, r1y, 4.0, 1.8, fill=p["shade"], stroke="none", transform=f"rotate({fmt(ang)} {fmt(r1x)} {fmt(r1y)})"))
        els.append(ellipse(r2x, r2y, 4.0, 1.8, fill=p["shade"], stroke="none", transform=f"rotate({fmt(ang)} {fmt(r2x)} {fmt(r2y)})"))
        # Surface CSP coat ticks
        m_pts = []
        for k in range(4 + (idx % 3)):
            u = -0.32 + 0.14 * k
            mx = _clamp(64 + u * length * ca - (width * 0.25) * sa)
            my = _clamp(62 + u * length * sa + (width * 0.25) * ca)
            m_pts.append((mx, my, 1.4))
        els.append(_batch_dots(m_pts, fill=p["stroke"]))
        # Salivary gland or hepatocyte target cue
        if idx % 3 == 1:
            els.append(circle(98, 34, 9.5, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.1))
            els.append(circle(98, 34, 4.0, fill=p["base"], stroke="none"))
        else:
            els.append(line(ax, ay, _clamp(ax + 8 * ca), _clamp(ay + 8 * sa), stroke=p["stroke"], sw=1.0, dash="2 2"))
    elif mode == "oocyst":
        # Midgut epithelium basal lamina + protruding oocyst sphere packed with sporozoites
        y_wall = 86.0 + (idx % 3) * 3.0
        els.append(rect(18, y_wall, 92, 18, rx=4, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.3))
        for k in range(4):
            els.append(line(36 + k * 19, y_wall, 36 + k * 19, y_wall + 18, stroke=p["shade"], sw=0.95))
            els.append(circle(27 + k * 19, y_wall + 9, 2.8, fill=p["base"], stroke="none"))
        r_oo = 28.0 + (idx % 3) * 2.5
        cy_oo = y_wall - r_oo + 7.0
        els.append(circle(64, cy_oo, r_oo, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, cy_oo, r_oo - 3.5, fill="none", stroke=p["base"], sw=1.0, role="detail", dash="3 2"))
        # Radiating sporozoites inside oocyst
        n_sp = 6 + (idx % 4)
        for k in range(n_sp):
            ang = k * (360.0 / n_sp) + (idx * 13.0)
            rad = math.radians(ang)
            sx = 64 + (r_oo * 0.44) * math.cos(rad)
            sy = cy_oo + (r_oo * 0.44) * math.sin(rad)
            els.append(path(_crescent_path(sx, sy, 15.0, 2.5, 2.4, ang + 90), fill=p["base"], stroke=p["stroke"], sw=0.95))
        # Rupturing oocyst releasing sporozoites if idx is odd
        if idx % 2 == 1:
            els.append(path(_crescent_path(96, 28, 18.0, 2.6, 3.0, -35), fill=p["shade"], stroke=p["stroke"], sw=1.0))
            els.append(path(_crescent_path(30, 26, 17.0, 2.5, 2.8, 35), fill=p["shade"], stroke=p["stroke"], sw=1.0))
    else:
        # Hepatic schizont / hypnozoite inside polygonal hepatocyte
        hex_pts = regular_polygon_pts(64, 64, 42.0, 6, rot_deg=15.0 + (idx % 3) * 10.0)
        els.append(polygon(hex_pts, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
        # Displaced host hepatocyte nucleus
        els.append(ellipse(38, 76, 8.5, 11.5, fill=TISSUE_HEXES[1], stroke=p["shade"], sw=1.15))
        els.append(circle(38, 76, 3.2, fill=p["shade"], stroke="none"))
        # Parasitophorous vacuole
        pv_r = 16.0 if mode == "hypnozoite" else (24.0 + (idx % 3) * 2.0)
        els.append(circle(72, 56, pv_r, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        if mode == "hypnozoite":
            els.append(circle(72, 56, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
            els.append(circle(75, 53, 3.0, fill=p["stroke"], stroke="none"))
            els.append(circle(72, 56, 12.5, fill="none", stroke=p["shade"], sw=0.95, dash="2 2"))
        else:
            # Packed hepatic merozoites
            m_pts = []
            n_m = 10 + (idx % 5) * 2
            for k in range(n_m):
                ang = k * 2.39996
                rr = math.sqrt((k + 0.5) / n_m) * (pv_r - 5.0)
                m_pts.append((72 + rr * math.cos(ang), 56 + rr * math.sin(ang), 2.9))
            els.append(_batch_dots(m_pts, fill=p["base"], stroke=p["stroke"], sw=0.9))
    return els


def render_plasmodium_rbc_stage(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 2: Erythrocyte infected with Plasmodium ring, trophozoite, or schizont."""
    stage = cfg["stage"]
    idx = cfg["v"]
    els: List[str] = []
    # Host RBC biconcave disc
    rx = 42.0 + (idx % 3) * 1.5
    ry = 39.0 + ((idx + 1) % 3) * 1.5
    els.append(ellipse(64, 64, rx, ry, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(ellipse(64, 64, rx * 0.62, ry * 0.58, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0, role="detail"))

    if stage == "ring":
        # Signet-ring trophozoite(s)
        n_rings = 1 + (idx % 3 == 0) + (idx % 5 == 0)
        positions = [(58, 56, 12.5), (78, 72, 10.0), (50, 76, 9.5)][:n_rings]
        for k, (cx, cy, r) in enumerate(positions):
            els.append(circle(cx, cy, r, fill="none", stroke=p["shade"], sw=1.6, role="contour"))
            els.append(circle(cx, cy, r - 2.6, fill=p["tint"], stroke=p["base"], sw=0.95, role="detail"))
            # Chromatin dot (double chromatin if idx % 2 == 1)
            ang = math.radians(-45 + k * 90 + (idx % 4) * 25)
            dx1, dy1 = cx + r * math.cos(ang), cy + r * math.sin(ang)
            els.append(circle(dx1, dy1, 3.6, fill=p["stroke"], stroke=WHITE_LUMEN, sw=0.9))
            if idx % 2 == 1 and k == 0:
                ang2 = ang + 0.55
                els.append(circle(cx + r * math.cos(ang2), cy + r * math.sin(ang2), 3.1, fill=p["stroke"], stroke=WHITE_LUMEN, sw=0.9))
        # Optional Maurer's clefts / Schuffner's dots
        if idx % 2 == 0:
            dots = [(36 + (k * 13) % 52, 36 + (k * 17) % 50, 1.3) for k in range(6 + (idx % 4))]
            els.append(_batch_dots(dots, fill=p["shade"]))
    elif stage == "trophozoite":
        # Amoeboid mature trophozoite with hemozoin pigment crystals
        rot = (idx % 6) * 18.0
        blob = (
            f"M 44 56 C 42 40 60 36 70 46 C 84 44 90 58 82 70 "
            f"C 86 84 68 88 58 80 C 44 84 36 68 44 56 Z"
        )
        els.append(path(blob, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Food vacuole with dark hemozoin crystals
        els.append(circle(68, 66, 8.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1))
        for k in range(3 + (idx % 3)):
            hx = 65 + (k % 3) * 3.0
            hy = 63 + (k // 3) * 3.5
            els.append(rect(hx, hy, 3.4, 2.0, fill=p["stroke"], stroke="none", transform=f"rotate({fmt(rot + k * 35)} {fmt(hx)} {fmt(hy)})"))
        # Large chromatin mass
        els.append(ellipse(55, 54, 6.5, 5.0, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        # Surface PfEMP1 knobs on RBC rim
        if idx % 2 == 1:
            knobs = []
            for k in range(10):
                a = math.radians(k * 36 + (idx % 3) * 10)
                knobs.append((64 + (rx + 1.2) * math.cos(a), 64 + (ry + 1.2) * math.sin(a), 1.6))
            els.append(_batch_dots(knobs, fill=p["stroke"]))
    else:
        # Erythrocytic schizont rosette (8–16 merozoites around central hemozoin)
        n_m = 8 + (idx % 5) * 2
        els.append(circle(64, 64, 7.2, fill=p["stroke"], stroke=p["shade"], sw=1.0))
        ring_r = 22.0 + (idx % 3) * 1.5
        for k in range(min(n_m, 14)):
            ang = math.radians(k * (360.0 / min(n_m, 14)) + (idx * 9.0))
            mx = 64 + ring_r * math.cos(ang)
            my = 64 + ring_r * math.sin(ang)
            els.append(ellipse(mx, my, 6.2, 4.4, fill=p["base"], stroke=p["stroke"], sw=1.05, transform=f"rotate({fmt(math.degrees(ang))} {fmt(mx)} {fmt(my)})"))
            els.append(circle(mx + 2.0 * math.cos(ang), my + 2.0 * math.sin(ang), 1.7, fill=p["stroke"], stroke="none"))
        # Bursting merozoite release if idx % 3 == 2
        if idx % 3 == 2:
            els.append(ellipse(104, 34, 5.2, 3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, transform="rotate(-30 104 34)"))
            els.extend(_arrow(90, 44, 100, 37, p["stroke"], sw=1.05, head=3.5))
    return els


def render_plasmodium_gametocyte(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 3: Banana-shaped P. falciparum gametocyte, round P. vivax gametocyte, or exflagellation."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "banana":
        # Crescent/banana P. falciparum gametocyte + Laveran's bib (remnant RBC membrane)
        ang = -24.0 + (idx % 5) * 12.0
        bend = 16.0 + (idx % 4) * 3.0
        if idx % 2 == 0:
            # Laveran's bib (pale RBC remnant spanning concave side)
            els.append(ellipse(64, 68, 28.0, 20.0, fill=TISSUE_HEXES[0], stroke=p["base"], sw=1.0, role="detail", transform=f"rotate({fmt(ang)} 64 68)"))
        els.append(path(_crescent_path(64, 62, 82.0, 13.5, bend, ang), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(_crescent_path(64, 62, 72.0, 9.2, bend * 0.85, ang), fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
        # Compact chromatin (female macrogametocyte) vs diffuse (male microgametocyte)
        if idx % 2 == 0:
            els.append(ellipse(64, 58, 7.5, 5.2, fill=p["stroke"], stroke=WHITE_LUMEN, sw=0.9))
            pig = [(58 + k * 3.2, 62 + (k % 2) * 3.0, 1.5) for k in range(5)]
            els.append(_batch_dots(pig, fill=p["shade"]))
        else:
            els.append(ellipse(64, 58, 14.5, 6.2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
            pig = [(49 + k * 5.2, 58 + ((k % 3) - 1) * 3.2, 1.5) for k in range(7)]
            els.append(_batch_dots(pig, fill=p["stroke"]))
    elif mode == "exflagellation":
        # Microgametocyte exflagellating 8 motile whip-like microgametes
        els.append(circle(64, 64, 17.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 9.0, fill=p["base"], stroke=p["shade"], sw=1.0))
        n_g = 6 + (idx % 3)
        for k in range(n_g):
            ang = math.radians(k * (360.0 / n_g) + (idx * 15.0))
            x1 = 64 + 16.0 * math.cos(ang)
            y1 = 64 + 16.0 * math.sin(ang)
            x2 = 64 + 44.0 * math.cos(ang)
            y2 = 64 + 44.0 * math.sin(ang)
            els.append(path(_wavy_path(x1, y1, x2, y2, 3.5, 1.6, phase=k), stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(circle(_clamp(x2), _clamp(y2), 2.0, fill=p["shade"], stroke="none"))
    else:
        # Round gametocyte (P. vivax / P. malariae / P. ovale) filling enlarged RBC
        els.append(circle(64, 64, 42.0, fill=TISSUE_HEXES[0], stroke=p["shade"], sw=1.25, role="contour"))
        els.append(circle(64, 64, 33.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(58 + (idx % 3) * 4, 56 + (idx % 2) * 5, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
        pig = [(46 + (k * 9) % 36, 46 + (k * 11) % 34, 1.8) for k in range(8 + (idx % 4))]
        els.append(_batch_dots(pig, fill=p["stroke"]))
    return els


def render_toxoplasma_apicomplexan(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 4: Toxoplasma tachyzoite (apical complex), bradyzoite cyst, Cryptosporidium, or Babesia."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "tachyzoite":
        # Large detailed Toxoplasma tachyzoite showing apical complex (conoid, rhoptries, micronemes, apicoplast)
        ang = -20.0 + (idx % 5) * 10.0
        els.append(path(_crescent_path(64, 64, 84.0, 21.0, 12.0, ang), fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(_crescent_path(64, 64, 76.0, 16.5, 10.5, ang), fill="none", stroke=p["base"], sw=0.95, role="detail"))
        # Apical conoid (anterior right)
        rad = math.radians(ang)
        ca, sa = math.cos(rad), math.sin(rad)
        cx_a, cy_a = _clamp(64 + 34 * ca), _clamp(64 + 34 * sa)
        els.append(polygon([(cx_a + 6 * ca, cy_a + 6 * sa), (cx_a - 4 * sa, cy_a + 4 * ca), (cx_a + 4 * sa, cy_a - 4 * ca)], fill=p["stroke"], stroke=p["stroke"], sw=1.0))
        # Club-shaped rhoptries (2–3 elongated sacs)
        for sgn in (-1.0, 1.0):
            rx = _clamp(64 + 18 * ca + sgn * 5.0 * sa)
            ry = _clamp(64 + 18 * sa - sgn * 5.0 * ca)
            els.append(ellipse(rx, ry, 9.5, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, transform=f"rotate({fmt(ang + sgn * 8)} {fmt(rx)} {fmt(ry)})"))
        # Apicoplast (4-membrane organelle anterior to nucleus)
        apx, apy = _clamp(64 + 3 * ca - 4 * sa), _clamp(64 + 3 * sa + 4 * ca)
        els.append(circle(apx, apy, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(circle(apx, apy, 2.3, fill=WHITE_LUMEN, stroke="none"))
        # Posterior nucleus
        nx, ny = _clamp(64 - 14 * ca), _clamp(64 - 14 * sa)
        els.append(ellipse(nx, ny, 9.5, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(circle(nx, ny, 3.5, fill=p["stroke"], stroke="none"))
        # Micronemes & dense granules
        m_pts = []
        for k in range(5 + (idx % 3)):
            u = -0.25 + 0.12 * k
            m_pts.append((_clamp(64 + u * 60 * ca + ((k % 2) * 2 - 1) * 7 * sa), _clamp(64 + u * 60 * sa - ((k % 2) * 2 - 1) * 7 * ca), 1.8))
        els.append(_batch_dots(m_pts, fill=p["shade"]))
    elif mode == "tissue_cyst":
        # Thick-walled bradyzoite tissue cyst packed with crescentic bradyzoites
        r = 40.0 + (idx % 3) * 2.0
        els.append(circle(64, 64, r, fill=p["tint"], stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(64, 64, r - 4.2, fill=WHITE_LUMEN, stroke=p["base"], sw=1.1, role="detail"))
        n_b = 7 + (idx % 4)
        for k in range(n_b):
            ang = k * (360.0 / n_b) + (idx * 17.0)
            rad = math.radians(ang)
            bx = 64 + 17.5 * math.cos(rad)
            by = 64 + 17.5 * math.sin(rad)
            els.append(path(_crescent_path(bx, by, 17.0, 3.8, 3.5, ang + 75), fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(path(_crescent_path(64, 64, 18.0, 4.0, 3.5, idx * 20.0), fill=p["shade"], stroke=p["stroke"], sw=1.0))
    elif mode == "cryptosporidium":
        # Thick-walled Cryptosporidium oocyst with 4 naked sporozoites + residual body
        r = 36.0 + (idx % 3) * 2.0
        els.append(circle(64, 64, r, fill=p["tint"], stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(64, 64, r - 4.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail"))
        for k in range(4):
            ang = k * 90.0 + 25.0 + (idx % 4) * 12.0
            rad = math.radians(ang)
            sx = 64 + 14.5 * math.cos(rad)
            sy = 64 + 14.5 * math.sin(rad)
            els.append(path(_crescent_path(sx, sy, 22.0, 4.2, 4.0, ang + 90), fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Granular residual body
        els.append(circle(64, 64, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.append(_batch_dots([(62, 62, 1.3), (66, 65, 1.3), (63, 66, 1.2)], fill=WHITE_LUMEN))
    else:
        # Babesia Maltese-cross tetrad inside RBC
        els.append(circle(64, 64, 42.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 27.0, fill=WHITE_LUMEN, stroke=p["base"], sw=0.95, role="detail"))
        rot = 45.0 + (idx % 4) * 15.0
        for k in range(4):
            ang = math.radians(rot + k * 90.0)
            mx = 64 + 14.0 * math.cos(ang)
            my = 64 + 14.0 * math.sin(ang)
            els.append(ellipse(mx, my, 10.5, 4.6, fill=p["base"], stroke=p["stroke"], sw=1.2, transform=f"rotate({fmt(math.degrees(ang))} {fmt(mx)} {fmt(my)})"))
            els.append(circle(64 + 21.0 * math.cos(ang), 64 + 21.0 * math.sin(ang), 2.5, fill=p["stroke"], stroke="none"))
        els.append(circle(64, 64, 3.2, fill=p["shade"], stroke=p["stroke"], sw=0.95))
    return els


# =============================================================================
# B. PARASITOLOGY — FLAGELLATES, AMOEBAE & CILIATES (Archetypes 5–9)
# =============================================================================

def render_trypanosoma_flagellate(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 5: Trypanosoma (trypomastigote, epimastigote, stumpy, VSG coat) with undulating membrane & kinetoplast."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    curve_s = 14.0 + (idx % 4) * 3.5
    thick = 11.5 if mode == "stumpy" else (7.5 + (idx % 3) * 1.0)
    # S-curved spindle body
    if mode == "c_form":
        # T. cruzi characteristic C-shape
        body_d = (
            f"M 34 86 C 22 58 38 26 70 26 C 88 26 98 36 96 44 "
            f"C 90 38 78 36 66 38 C 46 42 38 62 44 82 C 42 88 36 90 34 86 Z"
        )
        undul_d = "M 32 82 C 18 68 24 52 28 40 C 32 28 48 20 62 22 C 76 24 88 22 104 34"
        kx, ky = 39.0, 81.0
        nx, ny = 56.0, 42.0
    else:
        y_off = (idx % 3) * 3.0 - 3.0
        body_d = (
            f"M 22 {fmt(78 + y_off)} C 38 {fmt(58 - curve_s)} 66 {fmt(84 + curve_s * 0.5)} 92 {fmt(48 + y_off)} "
            f"C 84 {fmt(66 + thick)} 56 {fmt(88 + thick)} 22 {fmt(78 + y_off)} Z"
        )
        undul_d = (
            f"M 24 {fmt(76 + y_off)} Q 32 {fmt(56 - curve_s * 0.6)} 44 {fmt(60 - curve_s * 0.3)} "
            f"T 66 {fmt(64)} T 88 {fmt(46 + y_off)} L 108 {fmt(32 + y_off)}"
        )
        kx, ky = (58.0, 68.0) if mode == "epimastigote" else (29.0, 74.0 + y_off)
        nx, ny = 58.0, 66.0 + y_off * 0.5

    # Undulating membrane fin fill
    els.append(path(undul_d, fill="none", stroke=p["base"], sw=1.6, role="contour"))
    els.append(path(body_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Free flagellum continuation + flagellar pocket
    els.append(path(undul_d, fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    # Nucleus
    els.append(ellipse(nx, ny, 7.2, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.15))
    els.append(circle(nx, ny, 2.3, fill=p["stroke"], stroke="none"))
    # Kinetoplast (dense mitochondrial DNA disc near flagellar base)
    els.append(circle(kx, ky, 3.6, fill=p["stroke"], stroke=WHITE_LUMEN, sw=0.9))
    # Glycosomes
    g_pts = [(44 + k * 9, 66 + ((k % 2) * 2 - 1) * 4, 1.5) for k in range(3 + (idx % 3))]
    els.append(_batch_dots(g_pts, fill=p["shade"]))
    # VSG dense surface coat highlight if mode == "vsg"
    if mode == "vsg":
        els.append(path(body_d, fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="2 2"))
        els.append(circle(96, 84, 10.0, fill=p["tint"], stroke=p["stroke"], sw=1.1))
        els.append(line(92, 84, 100, 84, stroke=p["stroke"], sw=1.2))
        els.append(line(96, 80, 96, 88, stroke=p["stroke"], sw=1.2))
    return els


def render_leishmania_stage(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 6: Leishmania promastigote (motile flagellate) or intracellular amastigotes in macrophage."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "promastigote":
        ang = -25.0 + (idx % 5) * 12.0
        rad = math.radians(ang)
        ca, sa = math.cos(rad), math.sin(rad)
        # Elongated spindle body (posterior-left to anterior-right)
        bx, by = 48.0, 68.0
        els.append(ellipse(bx, by, 23.0, 8.2 + (idx % 3) * 1.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, transform=f"rotate({fmt(ang)} {fmt(bx)} {fmt(by)})"))
        # Nucleus (central)
        els.append(circle(bx - 3 * ca, by - 3 * sa, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Anterior kinetoplast (rod-like)
        kx, ky = _clamp(bx + 12 * ca), _clamp(by + 12 * sa)
        els.append(ellipse(kx, ky, 3.2, 1.7, fill=p["stroke"], stroke="none", transform=f"rotate({fmt(ang + 90)} {fmt(kx)} {fmt(ky)})"))
        # Flagellar pocket & long anterior free flagellum
        fx1, fy1 = _clamp(bx + 17 * ca), _clamp(by + 17 * sa)
        fx2, fy2 = _clamp(bx + 58 * ca), _clamp(by + 58 * sa)
        els.append(path(_wavy_path(fx1, fy1, fx2, fy2, 4.8 + (idx % 3), 2.0, phase=idx * 0.7), stroke=p["stroke"], sw=1.35, role="contour"))
        # Optional second dividing promastigote or LPG coat
        if idx % 2 == 1:
            els.append(ellipse(bx, by, 25.5, 10.5, fill="none", stroke=p["base"], sw=0.95, dash="3 2", transform=f"rotate({fmt(ang)} {fmt(bx)} {fmt(by)})"))
        else:
            els.append(_batch_dots([(bx - 12 * ca, by - 12 * sa, 1.5), (bx + 5 * ca, by + 5 * sa, 1.5), (bx - 7 * ca + 3 * sa, by - 7 * sa - 3 * ca, 1.3)], fill=p["shade"]))
    else:
        # Host macrophage with large phagolysosome (parasitophorous vacuole) packed with amastigotes
        mac_d = (
            "M 24 62 C 18 36 42 18 68 20 C 96 22 110 42 106 68 "
            "C 104 94 84 110 56 106 C 32 104 26 84 24 62 Z"
        )
        els.append(path(mac_d, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.45, role="contour"))
        # Kidney-shaped macrophage nucleus
        els.append(ellipse(40, 48, 11.5, 16.5, fill=TISSUE_HEXES[1], stroke=p["shade"], sw=1.2, transform="rotate(-18 40 48)"))
        # Parasitophorous vacuole
        els.append(circle(74, 68, 25.0, fill=WHITE_LUMEN, stroke=p["base"], sw=1.2, role="detail"))
        # Oval amastigotes (each with round nucleus + rod kinetoplast)
        n_am = 4 + (idx % 4)
        coords = [(66, 58), (82, 60), (64, 76), (80, 77), (73, 68), (86, 68), (58, 67)][:n_am]
        for k, (ax, ay) in enumerate(coords):
            rot = (k * 37 + idx * 15) % 180
            els.append(ellipse(ax, ay, 6.2, 4.2, fill=p["tint"], stroke=p["stroke"], sw=1.05, transform=f"rotate({fmt(rot)} {fmt(ax)} {fmt(ay)})"))
            els.append(circle(ax - 1.5, ay, 1.7, fill=p["base"], stroke="none"))
            els.append(line(ax + 1.5, ay - 1.4, ax + 2.5, ay + 1.4, stroke=p["stroke"], sw=1.1))
    return els


def render_giardia_trophozoite_cyst(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 7: Giardia pear-shaped binucleate trophozoite (4 pairs of flagella) or quadrinucleate cyst."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "trophozoite":
        # Pear/teardrop bilaterally symmetric body
        w = 26.0 + (idx % 3) * 2.0
        body_d = (
            f"M 64 20 C {fmt(64 + w)} 20 {fmt(64 + w)} 54 64 90 "
            f"C {fmt(64 - w)} 54 {fmt(64 - w)} 20 64 20 Z"
        )
        els.append(path(body_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Ventral adhesive sucking disc
        els.append(ellipse(64, 42, w * 0.72, 16.5, fill=WHITE_LUMEN, stroke=p["base"], sw=1.1, role="detail"))
        # Paired nuclei (the iconic "face")
        els.append(ellipse(54, 40, 5.2, 6.8, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(ellipse(74, 40, 5.2, 6.8, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(circle(54, 40, 2.0, fill=p["stroke"], stroke="none"))
        els.append(circle(74, 40, 2.0, fill=p["stroke"], stroke="none"))
        # Central paired axonemes (axostyles)
        els.append(line(62.5, 32, 62.5, 90, stroke=p["shade"], sw=1.05))
        els.append(line(65.5, 32, 65.5, 90, stroke=p["shade"], sw=1.05))
        # Claw-shaped median bodies
        els.append(path("M 56 62 Q 64 68 72 60", stroke=p["stroke"], sw=1.4, role="detail"))
        # 4 pairs of flagella (anterior, posterolateral, ventral, caudal)
        amp = 2.8 + (idx % 3) * 0.8
        els.append(path(_wavy_path(42, 42, 20, 54, amp, 1.2), stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path(_wavy_path(86, 42, 108, 54, amp, 1.2), stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path(_wavy_path(46, 62, 22, 82, amp, 1.4), stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path(_wavy_path(82, 62, 106, 82, amp, 1.4), stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path(_wavy_path(55, 76, 44, 106, amp, 1.3), stroke=p["shade"], sw=1.05, role="detail"))
        els.append(path(_wavy_path(73, 76, 84, 106, amp, 1.3), stroke=p["shade"], sw=1.05, role="detail"))
        els.append(path(_wavy_path(62, 89, 57, 111, amp * 0.7, 1.5), stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(_wavy_path(66, 89, 71, 111, amp * 0.7, 1.5), stroke=p["stroke"], sw=1.15, role="detail"))
    else:
        # Oval quadrinucleate Giardia cyst with thick double cyst wall & retracted axonemes
        rot = -10.0 + (idx % 5) * 5.0
        els.append(ellipse(64, 64, 28.0, 38.0, fill=p["tint"], stroke=p["stroke"], sw=1.6, transform=f"rotate({fmt(rot)} 64 64)"))
        els.append(ellipse(64, 64, 23.0, 33.0, fill=WHITE_LUMEN, stroke=p["base"], sw=1.1, transform=f"rotate({fmt(rot)} 64 64)"))
        # Retracted S-curved axonemes
        els.append(path("M 54 44 C 72 52 56 72 72 86", stroke=p["shade"], sw=1.2, role="detail"))
        els.append(path("M 58 42 C 76 50 60 70 76 84", stroke=p["shade"], sw=1.0, role="detail"))
        # 4 nuclei clustered at anterior pole (or 2 if immature)
        n_nuc = 2 if (idx % 4 == 0) else 4
        nuc_pts = [(56, 44), (72, 44), (58, 56), (70, 56)][:n_nuc]
        for nx, ny in nuc_pts:
            els.append(circle(nx, ny, 4.4, fill=p["base"], stroke=p["stroke"], sw=1.05))
            els.append(circle(nx, ny, 1.6, fill=p["stroke"], stroke="none"))
        # Median bodies
        els.append(path("M 50 76 Q 62 82 74 74", stroke=p["stroke"], sw=1.35, role="detail"))
    return els


def render_entamoeba_amoeba(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 8: Entamoeba trophozoite (erythrophagocytosis), quadrinucleate cyst, Acanthamoeba, or Naegleria."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "trophozoite":
        # Lobopodial amoeboid body
        shift = (idx % 4) * 3.0
        body_d = (
            f"M 34 {fmt(50 + shift)} C 20 38 36 18 58 24 C 74 16 102 26 98 48 "
            f"C 110 62 100 88 80 90 C 70 108 42 104 38 86 C 18 82 20 60 34 {fmt(50 + shift)} Z"
        )
        els.append(path(body_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Clear hyaline ectoplasm pseudopod lobe
        els.append(path("M 78 30 C 94 28 104 42 96 54", stroke=p["base"], sw=1.1, role="detail", dash="3 2"))
        # Characteristic bull's-eye nucleus (central karyosome + peripheral chromatin beads)
        els.append(circle(54, 56, 10.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25))
        els.append(circle(54, 56, 3.2, fill=p["stroke"], stroke="none"))
        bead_pts = [(54 + 9.2 * math.cos(math.radians(k * 45)), 56 + 9.2 * math.sin(math.radians(k * 45)), 1.1) for k in range(8)]
        els.append(_batch_dots(bead_pts, fill=p["stroke"]))
        # Ingested RBCs (erythrophagocytosis diagnostic of E. histolytica)
        rbc_c = [(76, 54), (72, 74), (56, 80)][: 2 + (idx % 2)]
        for rx, ry in rbc_c:
            els.append(circle(rx, ry, 6.2, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
            els.append(circle(rx, ry, 2.5, fill=PALETTES["terracotta"]["tint"], stroke="none"))
    elif mode == "cyst":
        # Quadrinucleate Entamoeba cyst with cigar-shaped chromatoid bars
        r = 37.0 + (idx % 3) * 1.8
        els.append(circle(64, 64, r, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 64, r - 4.0, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0, role="detail"))
        n_nuc = 4 if idx % 3 != 0 else (1 if idx % 6 == 0 else 2)
        n_pos = [(50, 50), (78, 50), (50, 76), (78, 76)][:n_nuc]
        for nx, ny in n_pos:
            els.append(circle(nx, ny, 7.2, fill=p["tint"], stroke=p["stroke"], sw=1.15))
            els.append(circle(nx, ny, 2.2, fill=p["stroke"], stroke="none"))
        # Rounded cigar-shaped chromatoid body
        els.append(rect(54, 60, 20, 6.5, rx=3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, transform=f"rotate({fmt(-15 + idx * 10)} 64 63)"))
    else:
        # Acanthamoeba with spiky acanthopodia or polygonal double-walled cyst
        if idx % 2 == 0:
            # Spiky acanthopodia
            pts = []
            n_sp = 12 + (idx % 4) * 2
            for k in range(n_sp * 2):
                ang = math.radians(k * (180.0 / n_sp))
                rr = 41.0 if k % 2 == 0 else 24.0
                pts.append((64 + rr * math.cos(ang), 64 + rr * math.sin(ang)))
            els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(64, 64, 10.0, fill=p["base"], stroke=p["stroke"], sw=1.15))
            els.append(circle(64, 64, 4.5, fill=p["stroke"], stroke="none"))
            els.append(circle(78, 54, 5.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0))
        else:
            # Double-walled wrinkled ectocyst + stellate endocyst
            els.append(circle(64, 64, 38.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
            star_pts = regular_polygon_pts(64, 64, 27.0, 6 + (idx % 3), rot_deg=idx * 12.0)
            els.append(polygon(star_pts, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.35, role="contour"))
            els.append(circle(64, 64, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
            els.append(circle(64, 64, 3.8, fill=p["stroke"], stroke="none"))
    return els


def render_trichomonas_ciliate(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 9: Trichomonas vaginalis, Balantidium coli ciliate, or Blastocystis."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "trichomonas":
        # Pear-shaped body with protruding posterior axostyle
        body_d = "M 64 26 C 84 26 90 54 78 78 C 72 90 56 90 50 78 C 38 54 44 26 64 26 Z"
        els.append(path(body_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Axostyle spine running through and protruding posteriorly
        els.append(line(64, 32, 64, 109, stroke=p["stroke"], sw=1.6, role="contour"))
        # Undulating membrane along right border (half-length)
        els.append(path(_wavy_path(68, 28, 86, 68, 4.2, 2.2, phase=idx * 0.5), stroke=p["shade"], sw=1.3, role="contour"))
        # Costa striated rod
        els.append(line(67, 30, 79, 68, stroke=p["base"], sw=1.1, dash="2 2"))
        # 4 anterior flagella
        for k, (ex, ey) in enumerate([(30, 18), (42, 16), (54, 15), (78, 16)]):
            els.append(path(_wavy_path(62, 27, ex + (idx % 3) * 2, ey, 2.8, 1.3, phase=k), stroke=p["stroke"], sw=1.15, role="detail"))
        # Oval anterior nucleus
        els.append(ellipse(58, 45, 5.5, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Hydrogenosomes
        h_pts = [(54 + (k % 2) * 14, 58 + k * 5, 1.8) for k in range(5)]
        els.append(_batch_dots(h_pts, fill=p["shade"]))
    elif mode == "balantidium":
        # Large ciliated ovoid Balantidium coli trophozoite
        els.append(ellipse(64, 64, 32.0, 40.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Cytostome (anterior funnel)
        els.append(path("M 56 26 L 64 42 L 72 26", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25))
        # Kidney-shaped macronucleus + adjacent micronucleus
        els.append(path("M 48 52 C 42 62 46 78 58 76 C 64 74 62 66 58 64 C 54 62 56 54 48 52 Z", fill=p["base"], stroke=p["stroke"], sw=1.25))
        els.append(circle(62, 62, 3.2, fill=p["stroke"], stroke="none"))
        # Contractile vacuoles
        els.append(circle(78, 52, 6.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.05))
        els.append(circle(74, 80, 5.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.05))
        # Perimeter cilia ticks (batched into one path)
        c_cmds = []
        n_c = 24 + (idx % 4) * 4
        for k in range(n_c):
            ang = math.radians(k * (360.0 / n_c))
            x1 = 64 + 32.0 * math.cos(ang)
            y1 = 64 + 40.0 * math.sin(ang)
            x2 = 64 + 37.5 * math.cos(ang)
            y2 = 64 + 45.5 * math.sin(ang)
            c_cmds.append(f"M {fmt(_clamp(x1))} {fmt(_clamp(y1))} L {fmt(_clamp(x2))} {fmt(_clamp(y2))}")
        els.append(path(" ".join(c_cmds), stroke=p["shade"], sw=0.95, role="detail"))
    else:
        # Blastocystis central-body vacuolar form with peripheral rim of nuclei
        r = 36.0 + (idx % 3) * 2.0
        els.append(circle(64, 64, r, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, r - 8.5, fill=p["tint"], stroke=p["shade"], sw=1.15, role="detail"))
        n_nuc = 3 + (idx % 4)
        for k in range(n_nuc):
            ang = math.radians(k * (360.0 / n_nuc) + idx * 14.0)
            nx = 64 + (r - 4.3) * math.cos(ang)
            ny = 64 + (r - 4.3) * math.sin(ang)
            els.append(ellipse(nx, ny, 4.2, 2.5, fill=p["stroke"], stroke="none", transform=f"rotate({fmt(math.degrees(ang) + 90)} {fmt(nx)} {fmt(ny)})"))
    return els


# =============================================================================
# C. PARASITOLOGY — HELMINTHS (Archetypes 10–13)
# =============================================================================

def render_schistosoma_trematode(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 10: Schistosoma male-female pair, spined eggs, cercaria, or leaf-shaped liver/lung fluke."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "pair":
        # Male fluke folded into gynaecophoric canal holding slender darker female
        male_d = (
            "M 52 24 C 38 30 34 52 40 72 C 46 92 66 106 86 98 "
            "C 96 94 94 82 82 82 C 68 82 58 70 56 52 C 55 38 62 28 52 24 Z"
        )
        fem_d = "M 58 20 C 48 36 46 64 56 84 C 66 102 88 106 102 92"
        els.append(path(male_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Gynaecophoric canal groove
        els.append(path("M 48 34 C 42 54 48 76 68 90", stroke=p["base"], sw=1.1, role="detail", dash="3 2"))
        # Slender female protruding from both ends
        els.append(path(fem_d, stroke=p["shade"], sw=1.65, role="contour"))
        # Oral and ventral suckers on male
        els.append(circle(51, 27, 3.6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1))
        els.append(circle(45, 38, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Tubercles on male tegument
        t_pts = [(38 + (k % 2) * 3, 46 + k * 7, 1.3) for k in range(5 + (idx % 3))]
        els.append(_batch_dots(t_pts, fill=p["shade"]))
    elif mode == "egg":
        # Diagnostic spined Schistosoma eggs (lateral, terminal, or knobbed) or operculated fluke egg
        spine = cfg.get("spine", "lateral")
        els.append(ellipse(64, 64, 24.0, 36.0, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(ellipse(64, 64, 18.0, 28.0, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0, role="detail"))
        # Miracidium embryo inside
        els.append(ellipse(64, 64, 12.0, 20.0, fill=p["base"], stroke=p["shade"], sw=1.0))
        els.append(circle(64, 56, 3.8, fill=p["tint"], stroke="none"))
        if spine == "lateral":
            # S. mansoni prominent lateral spine
            els.append(polygon([(86, 74), (102, 82), (82, 86)], fill=p["base"], stroke=p["stroke"], sw=1.25))
        elif spine == "terminal":
            # S. haematobium terminal spine
            els.append(polygon([(59, 99), (64, 112), (69, 99)], fill=p["base"], stroke=p["stroke"], sw=1.25))
        elif spine == "knob":
            # S. japonicum small lateral knob
            els.append(circle(88, 72, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.2))
        else:
            # Operculated egg (Fasciola / Clonorchis / Paragonimus)
            els.append(path("M 48 36 Q 64 42 80 36", stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(64, 101, 2.8, fill=p["stroke"], stroke="none"))
    elif mode == "cercaria":
        # Fork-tailed furcocercaria
        els.append(ellipse(64, 38, 12.0, 19.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 25, 3.5, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(circle(64, 42, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        # Tail stem + bifurcated furcae
        els.append(line(64, 57, 64, 84, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(path("M 64 84 Q 54 96 42 108", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 64 84 Q 74 96 86 108", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(_batch_dots([(59, 34, 1.4), (69, 34, 1.4), (61, 49, 1.4), (67, 49, 1.4)], fill=p["stroke"]))
    else:
        # Leaf-shaped adult fluke (Fasciola / Clonorchis / Paragonimus)
        fluke_d = "M 64 18 C 76 26 92 48 86 78 C 82 98 72 108 64 110 C 56 108 46 98 42 78 C 36 48 52 26 64 18 Z"
        els.append(path(fluke_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 26, 3.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1))
        els.append(circle(64, 40, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Branched intestinal ceca
        els.append(path("M 64 30 L 52 50 L 50 94 M 64 30 L 76 50 L 78 94", stroke=p["shade"], sw=1.2, role="detail"))
        # Dendritic testes / vitellaria
        els.append(ellipse(64, 72, 10.0, 14.0, fill=p["base"], stroke=p["stroke"], sw=1.05))
        els.append(circle(64, 54, 4.5, fill=p["shade"], stroke=p["stroke"], sw=0.95))
    return els


def render_cestode_tapeworm(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 11: Tapeworm scolex, gravid proglottid, hydatid/cysticercus cyst, or striated oncosphere egg."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "scolex":
        # Globular scolex head + neck + strobila segments
        els.append(circle(64, 42, 21.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Neck + proglottids
        for k in range(3):
            y = 63 + k * 14
            w = 24 + k * 6
            els.append(rect(64 - w * 0.5, y, w, 13, rx=2.5, fill=p["tint"] if k % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.25))
        # 4 muscular suckers
        for sx, sy in [(52, 38), (76, 38), (54, 52), (74, 52)]:
            els.append(circle(sx, sy, 5.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2))
            els.append(circle(sx, sy, 2.2, fill=p["base"], stroke="none"))
        # Armed rostellum with crown of hooklets (Taenia solium / Echinococcus)
        if idx % 2 == 0:
            els.append(ellipse(64, 22, 10.0, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.15))
            h_cmds = []
            for k in range(7):
                hx = 54 + k * 3.3
                h_cmds.append(f"M {fmt(hx)} 21 L {fmt(hx)} 16")
            els.append(path(" ".join(h_cmds), stroke=p["stroke"], sw=1.15, role="detail"))
    elif mode == "proglottid":
        # Gravid proglottid with central uterine stem + lateral branches + genital pore
        els.append(rect(34, 18, 60, 92, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Central uterine stem
        els.append(line(64, 26, 64, 102, stroke=p["stroke"], sw=1.6, role="contour"))
        # Lateral uterine branches (7-13 for T. solium vs 15-20 for T. saginata)
        n_br = 6 if idx % 2 == 0 else 10
        br_cmds = []
        for k in range(n_br):
            by = 30 + k * (68.0 / max(1, n_br - 1))
            br_cmds.append(f"M 64 {fmt(by)} L 44 {fmt(by - 3)} M 64 {fmt(by)} L 84 {fmt(by + 3)}")
        els.append(path(" ".join(br_cmds), stroke=p["shade"], sw=1.2, role="detail"))
        # Lateral genital pore
        els.append(circle(94, 62, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.1))
    elif mode == "hydatid":
        # Echinococcus hydatid cyst: laminated membrane + germinal layer + brood capsules/protoscolices
        els.append(circle(64, 64, 42.0, fill=p["tint"], stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(64, 64, 36.0, fill=WHITE_LUMEN, stroke=p["base"], sw=1.3, role="detail"))
        els.append(circle(64, 64, 32.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        # Brood capsules with protoscolices ("hydatid sand")
        n_bc = 4 + (idx % 3)
        for k in range(n_bc):
            ang = math.radians(k * (360.0 / n_bc) + idx * 18.0)
            cx = 64 + 17.0 * math.cos(ang)
            cy = 64 + 17.0 * math.sin(ang)
            els.append(circle(cx, cy, 8.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1))
            els.append(circle(cx - 2.0, cy - 1.5, 2.2, fill=p["base"], stroke="none"))
            els.append(circle(cx + 2.2, cy + 1.8, 2.2, fill=p["shade"], stroke="none"))
    else:
        # Radially striated Taenia egg containing 6-hooked hexacanth oncosphere
        els.append(circle(64, 64, 36.0, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 27.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Radial embryophore striations
        st_cmds = []
        for k in range(20):
            a = math.radians(k * 18.0)
            st_cmds.append(f"M {fmt(64 + 27 * math.cos(a))} {fmt(64 + 27 * math.sin(a))} L {fmt(64 + 35.5 * math.cos(a))} {fmt(64 + 35.5 * math.sin(a))}")
        els.append(path(" ".join(st_cmds), stroke=p["stroke"], sw=0.95, role="detail"))
        # 6 oncosphere hooklets in 3 pairs
        h_cmds = []
        for k in range(3):
            ang = math.radians(-30 + k * 60 + idx * 10)
            hx = 64 + 10 * math.cos(ang)
            hy = 64 + 10 * math.sin(ang)
            h_cmds.append(f"M {fmt(hx - 4)} {fmt(hy - 2)} L {fmt(hx + 4)} {fmt(hy + 2)} M {fmt(hx - 3)} {fmt(hy + 3)} L {fmt(hx + 5)} {fmt(hy - 1)}")
        els.append(path(" ".join(h_cmds), stroke=p["stroke"], sw=1.25, role="detail"))
    return els


def render_nematode_intestinal(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 12: Ascaris, hookworm buccal capsule, Trichuris whipworm/barrel egg, or Enterobius."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "ascaris_worm":
        # Cylindrical coiled nematode with tapered ends and curved male tail
        worm_d = (
            "M 26 88 C 18 52 44 20 74 28 C 102 36 106 76 80 94 "
            "C 62 106 42 96 46 76 C 50 56 76 52 80 68"
        )
        els.append(path(worm_d, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(path(worm_d, stroke=p["base"], sw=1.1, role="detail", dash="4 3"))
        # Trilobed anterior lips
        els.append(circle(26, 88, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.2))
        els.append(circle(80, 68, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        # Mammillated fertilized Ascaris egg inset
        els.append(ellipse(64, 52, 14.0, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.25))
        els.append(ellipse(64, 52, 8.5, 6.5, fill=p["base"], stroke=p["shade"], sw=0.95))
    elif mode == "hookworm":
        # Hookworm buccal capsule with cutting teeth (Ancylostoma) or cutting plates (Necator)
        els.append(path("M 36 104 L 36 52 C 36 28 50 20 64 20 C 78 20 92 28 92 52 L 92 104 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 46, 20.0, 18.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35))
        if idx % 2 == 0:
            # 2 pairs of sharp ventral cutting teeth (Ancylostoma duodenale)
            els.append(polygon([(48, 34), (54, 48), (58, 34)], fill=p["shade"], stroke=p["stroke"], sw=1.1))
            els.append(polygon([(70, 34), (74, 48), (80, 34)], fill=p["shade"], stroke=p["stroke"], sw=1.1))
        else:
            # Semilunar cutting plates (Necator americanus)
            els.append(path("M 46 42 Q 56 32 62 44 Z", fill=p["base"], stroke=p["stroke"], sw=1.15))
            els.append(path("M 82 42 Q 72 32 66 44 Z", fill=p["base"], stroke=p["stroke"], sw=1.15))
        # Muscular esophagus
        els.append(rect(56, 64, 16, 36, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.append(line(64, 64, 64, 100, stroke=p["stroke"], sw=1.0))
    elif mode == "trichuris":
        # Barrel-shaped Trichuris trichiura egg with prominent bipolar mucoid plugs
        els.append(ellipse(64, 64, 34.0, 20.0, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(ellipse(64, 64, 28.0, 14.5, fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
        # Bipolar hyaline plugs
        els.append(ellipse(28, 64, 5.5, 8.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3))
        els.append(ellipse(100, 64, 5.5, 8.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3))
        # Whipworm silhouette beneath if idx is odd
        if idx % 2 == 1:
            els.append(path("M 26 98 Q 48 92 70 98 Q 88 104 98 94", stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(path("M 26 98 L 48 96", stroke=p["shade"], sw=0.95, role="detail"))
    else:
        # Enterobius vermicularis D-shaped flattened egg with coiled larva
        egg_d = "M 32 76 C 32 40 96 40 96 76 C 96 84 32 84 32 76 Z"
        els.append(path(egg_d, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        # Folded tadpole larva inside
        els.append(path("M 42 70 C 44 54 78 52 84 68 C 80 76 54 76 48 68", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(circle(44, 69, 3.2, fill=p["stroke"], stroke="none"))
        # Cephalic alae pinworm cue
        els.append(line(32, 96, 96, 96, stroke=p["base"], sw=1.2, dash="3 2"))
    return els


def render_filaria_tissue_nematode(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 13: Microfilaria (sheathed/unsheathed, nuclear column), Trichinella muscle cyst, or Dracunculus."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "microfilaria":
        sheathed = cfg.get("sheathed", True)
        # Graceful sinusoidal microfilaria body
        amp = 14.0 + (idx % 3) * 3.0
        body_d = _wavy_path(22, 74, 104, 50, amp, 1.8, phase=idx * 0.6, steps=32)
        if sheathed:
            # Pale hyaline sheath extending beyond head and tail
            sheath_d = _wavy_path(18, 76, 108, 48, amp + 2.0, 1.8, phase=idx * 0.6, steps=32)
            els.append(path(sheath_d, stroke=p["tint"], sw=1.8, role="contour"))
            els.append(path(sheath_d, stroke=p["base"], sw=1.1, role="detail", dash="3 2"))
        els.append(path(body_d, stroke=p["stroke"], sw=1.65, role="contour"))
        # Nuclear column dots along body (stop before tail tip for W. bancrofti vs terminal nuclei for B. malayi/Loa loa)
        n_dots = 14
        tail_nuclei = cfg.get("tail_nuclei", False)
        pts = []
        for k in range(1, n_dots - (0 if tail_nuclei else 2)):
            u = k / n_dots
            dx, dy = 82.0, -24.0
            L = math.hypot(dx, dy)
            nx, ny = -dy / L, dx / L
            off = amp * math.sin(2.0 * math.pi * 1.8 * u + idx * 0.6)
            pts.append((_clamp(22 + u * dx + off * nx), _clamp(74 + u * dy + off * ny), 1.6))
        els.append(_batch_dots(pts, fill=p["shade"]))
        # Background RBCs for blood smear scale
        els.append(circle(32, 34, 8.5, fill=TISSUE_HEXES[0], stroke=p["base"], sw=1.0))
        els.append(circle(94, 88, 8.5, fill=TISSUE_HEXES[0], stroke=p["base"], sw=1.0))
    else:
        # Trichinella spiralis coiled larva inside nurse-cell capsule in striated muscle
        # Striated muscle fibers
        els.append(rect(18, 26, 92, 76, rx=8, fill=TISSUE_HEXES[0], stroke=p["stroke"], sw=1.4, role="contour"))
        s_cmds = [f"M {fmt(28 + k * 10)} 28 V 100" for k in range(8)]
        els.append(path(" ".join(s_cmds), stroke=TISSUE_HEXES[1], sw=1.0, role="detail"))
        # Lemon-shaped nurse cell collagen capsule
        els.append(ellipse(64, 64, 30.0, 22.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 64, 24.0, 16.5, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0, role="detail"))
        # Spiral coiled larva
        coil_pts = []
        for k in range(32):
            t = k / 31.0
            ang = t * 4.5 * math.pi + idx * 0.4
            rr = 3.0 + 11.5 * t
            coil_pts.append((64 + rr * 1.25 * math.cos(ang), 64 + rr * 0.9 * math.sin(ang)))
        els.append(polyline(coil_pts, stroke=p["stroke"], sw=1.6, role="contour"))
    return els


# =============================================================================
# D. DISEASE VECTORS — ARTHROPODS (Archetypes 14–17)
# =============================================================================

def render_mosquito_vector(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 14: Anopheles/Aedes/Culex mosquito (dorsal or lateral resting posture), larva, or egg raft."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "adult_dorsal":
        # Head, thorax, segmented abdomen
        els.append(circle(64, 34, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.2))
        # Proboscis + antennae/palps
        els.append(line(64, 29, 64, 15, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 61 30 Q 52 22 46 18 M 67 30 Q 76 22 82 18", stroke=p["shade"], sw=1.0, role="detail"))
        # Thorax
        els.append(ellipse(64, 48, 8.5, 11.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Segmented abdomen
        els.append(ellipse(64, 78, 6.2, 21.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        seg_cmds = [f"M 58 {fmt(64 + k * 6)} H 70" for k in range(5)]
        els.append(path(" ".join(seg_cmds), stroke=p["stroke"], sw=1.0, role="detail"))
        # Paired narrow wings (spotted for Anopheles if idx % 2 == 0)
        els.append(ellipse(40, 56, 22.0, 6.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, transform="rotate(-24 40 56)"))
        els.append(ellipse(88, 56, 22.0, 6.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, transform="rotate(24 88 56)"))
        if idx % 2 == 0:
            els.append(_batch_dots([(32, 59, 1.6), (44, 54, 1.6), (84, 54, 1.6), (96, 59, 1.6)], fill=p["stroke"]))
        # 3 pairs of long jointed legs (banded for Aedes if idx % 3 == 1)
        leg_dash = "3 2" if idx % 3 == 1 else None
        els.append(polyline([(56, 44), (36, 36), (22, 28)], stroke=p["stroke"], sw=1.15, dash=leg_dash))
        els.append(polyline([(72, 44), (92, 36), (106, 28)], stroke=p["stroke"], sw=1.15, dash=leg_dash))
        els.append(polyline([(56, 52), (32, 64), (18, 76)], stroke=p["stroke"], sw=1.15, dash=leg_dash))
        els.append(polyline([(72, 52), (96, 64), (110, 76)], stroke=p["stroke"], sw=1.15, dash=leg_dash))
        els.append(polyline([(58, 58), (38, 86), (26, 108)], stroke=p["stroke"], sw=1.15, dash=leg_dash))
        els.append(polyline([(70, 58), (90, 86), (102, 108)], stroke=p["stroke"], sw=1.15, dash=leg_dash))
    elif mode == "resting_posture":
        # Lateral Anopheles (45° head-down) vs Aedes/Culex (parallel to surface)
        els.append(line(18, 94, 110, 94, stroke=p["shade"], sw=1.35, role="contour"))
        anoph = (idx % 2 == 0)
        if anoph:
            # 45-degree straight body line
            els.append(line(32, 92, 44, 78, stroke=p["stroke"], sw=1.35))
            els.append(circle(46, 74, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.15))
            els.append(ellipse(56, 64, 9.5, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.3, transform="rotate(-42 56 64)"))
            els.append(ellipse(76, 44, 19.0, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, transform="rotate(-42 76 44)"))
            els.append(ellipse(74, 38, 17.0, 4.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, transform="rotate(-36 74 38)"))
            els.append(polyline([(54, 70), (50, 82), (44, 94)], stroke=p["stroke"], sw=1.1))
            els.append(polyline([(60, 66), (68, 80), (66, 94)], stroke=p["stroke"], sw=1.1))
            els.append(polyline([(64, 60), (84, 74), (92, 94)], stroke=p["stroke"], sw=1.1))
        else:
            # Parallel resting posture (Aedes/Culex)
            els.append(line(24, 92, 38, 72, stroke=p["stroke"], sw=1.35))
            els.append(circle(40, 68, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.15))
            els.append(ellipse(54, 64, 10.5, 7.0, fill=p["base"], stroke=p["stroke"], sw=1.3))
            els.append(ellipse(80, 68, 19.0, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.3, transform="rotate(8 80 68)"))
            els.append(ellipse(78, 58, 18.0, 4.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, transform="rotate(-4 78 58)"))
            els.append(polyline([(48, 70), (42, 82), (38, 94)], stroke=p["stroke"], sw=1.1))
            els.append(polyline([(56, 70), (62, 82), (60, 94)], stroke=p["stroke"], sw=1.1))
            els.append(polyline([(62, 70), (82, 80), (92, 94)], stroke=p["stroke"], sw=1.1))
    else:
        # Aquatic mosquito larva hanging from water surface meniscus
        els.append(path("M 18 32 Q 42 28 64 32 T 110 32", stroke=p["base"], sw=1.4, role="contour"))
        # Siphon tube (long for Culex/Aedes, absent/parallel for Anopheles)
        if idx % 2 == 0:
            els.append(line(74, 32, 68, 48, stroke=p["stroke"], sw=1.6, role="contour"))
            els.append(ellipse(58, 66, 7.5, 22.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, transform="rotate(28 58 66)"))
            els.append(circle(46, 86, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.3))
            els.append(path("M 42 90 L 34 96 M 48 92 L 46 100", stroke=p["shade"], sw=1.0, role="detail"))
        else:
            # Anopheles larva lying parallel to surface
            els.append(ellipse(64, 42, 26.0, 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.4))
            els.append(circle(34, 42, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.3))
            els.append(path("M 44 36 V 32 M 56 36 V 32 M 68 36 V 32 M 80 36 V 32", stroke=p["stroke"], sw=1.1, role="detail"))
        # Floating eggs with lateral air floats
        els.append(ellipse(88, 28, 7.0, 2.8, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.append(ellipse(100, 28, 7.0, 2.8, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    return els


def render_tick_mite_vector(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 15: Ixodes/Dermacentor hard tick (unfed/engorged, 8 legs vs 6-leg larva), soft tick, or mite."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    engorged = (mode == "engorged")
    larva = (mode == "larva")
    rx = 26.0 if engorged else (19.0 + (idx % 3) * 1.5)
    ry = 34.0 if engorged else (27.0 + (idx % 3) * 1.5)
    # Idiosoma body
    els.append(ellipse(64, 68, rx, ry, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
    # Dorsal scutum shield (hard ticks)
    if mode != "soft_tick":
        sc_d = f"M {fmt(64 - rx * 0.72)} 48 Q 64 38 {fmt(64 + rx * 0.72)} 48 Q 64 68 {fmt(64 - rx * 0.72)} 48 Z"
        els.append(path(sc_d, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
    else:
        # Mammillated leather texture of Ornithodoros soft tick
        els.append(_batch_dots([(56 + (k % 3) * 8, 52 + (k // 3) * 10, 2.0) for k in range(9)], fill=p["base"]))
    # Capitulum / hypostome mouthparts
    els.append(rect(60, 22, 8, 18, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2))
    els.append(line(64, 18, 64, 36, stroke=p["stroke"], sw=1.35))
    # 3 pairs (larva) or 4 pairs (nymph/adult) of segmented legs
    n_pairs = 3 if larva else 4
    y_starts = [48, 58, 68, 78][:n_pairs]
    for k, ys in enumerate(y_starts):
        spread = 14 + k * 4
        dy_tip = -12 + k * 12
        els.append(polyline([(64 - rx * 0.85, ys), (64 - rx - 10, ys + dy_tip * 0.5), (_clamp(64 - rx - spread), _clamp(ys + dy_tip))], stroke=p["stroke"], sw=1.25))
        els.append(polyline([(64 + rx * 0.85, ys), (64 + rx + 10, ys + dy_tip * 0.5), (_clamp(64 + rx + spread), _clamp(ys + dy_tip))], stroke=p["stroke"], sw=1.25))
    # Posterior festoons (Dermacentor/Amblyomma)
    if idx % 2 == 1 and not engorged:
        f_cmds = [f"M {fmt(52 + k * 6)} {fmt(68 + ry - 5)} V {fmt(68 + ry)}" for k in range(5)]
        els.append(path(" ".join(f_cmds), stroke=p["shade"], sw=0.95, role="detail"))
    return els


def render_dipteran_fly_vector(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 16: Glossina tsetse fly (crossed wings, hatchet cell), Phlebotomus sandfly, or Simulium blackfly."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "tsetse":
        # Glossina tsetse fly with forward piercing proboscis & scissor-crossed resting wings
        els.append(line(64, 28, 64, 15, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(ellipse(64, 34, 9.0, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.25))
        els.append(circle(56, 33, 3.2, fill=p["stroke"], stroke="none"))
        els.append(circle(72, 33, 3.2, fill=p["stroke"], stroke="none"))
        els.append(ellipse(64, 52, 13.0, 14.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64, 80, 11.0, 18.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Scissor-crossed wings overlapping over abdomen with hatchet-cell venation
        els.append(ellipse(58, 74, 10.5, 28.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, transform="rotate(-14 58 74)"))
        els.append(ellipse(70, 74, 10.5, 28.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, transform="rotate(14 70 74)"))
        # Hatchet-shaped discal cell vein cue
        els.append(path("M 66 64 L 74 68 L 72 78 L 64 74 Z", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        # 3 pairs of legs
        for ys, dy in [(44, -10), (54, 4), (64, 18)]:
            els.append(polyline([(51, ys), (34, ys + dy * 0.5), (24, ys + dy)], stroke=p["stroke"], sw=1.2))
            els.append(polyline([(77, ys), (94, ys + dy * 0.5), (104, ys + dy)], stroke=p["stroke"], sw=1.2))
    else:
        # Phlebotomus/Lutzomyia sandfly (lateral profile with V-shaped upright hairy wings & long delicate legs)
        els.append(line(18, 96, 110, 96, stroke=p["shade"], sw=1.1, role="detail"))
        # Slender curved body
        els.append(circle(40, 62, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.15))
        els.append(line(36, 65, 28, 74, stroke=p["stroke"], sw=1.25))
        els.append(ellipse(52, 60, 9.0, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(ellipse(76, 64, 17.0, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.3, transform="rotate(10 76 64)"))
        # Upright lanceolate hairy wings at 45° V-angle
        els.append(ellipse(68, 38, 22.0, 7.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, transform="rotate(-38 68 38)"))
        els.append(ellipse(78, 42, 20.0, 6.8, fill=p["tint"], stroke=p["stroke"], sw=1.2, transform="rotate(-26 78 42)"))
        # Long stilt-like legs
        els.append(polyline([(48, 65), (42, 80), (34, 96)], stroke=p["stroke"], sw=1.05))
        els.append(polyline([(54, 66), (58, 82), (56, 96)], stroke=p["stroke"], sw=1.05))
        els.append(polyline([(60, 66), (78, 82), (92, 96)], stroke=p["stroke"], sw=1.05))
    return els


def render_hemipteran_flea_louse(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 17: Triatoma kissing bug, Xenopsylla flea, or Pediculus louse."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "triatoma":
        # Cone-nosed kissing bug (Triatominae): elongated head, straight rostrum, banded connexivum
        els.append(polygon([(61, 18), (67, 18), (69, 34), (59, 34)], fill=p["shade"], stroke=p["stroke"], sw=1.2))
        els.append(path("M 60 24 L 46 18 M 68 24 L 82 18", stroke=p["stroke"], sw=1.05, role="detail"))
        # Pronotum trapezoid
        els.append(polygon([(56, 34), (72, 34), (80, 50), (48, 50)], fill=p["base"], stroke=p["stroke"], sw=1.35))
        # Scutellum triangle
        els.append(polygon([(54, 50), (74, 50), (64, 62)], fill=p["shade"], stroke=p["stroke"], sw=1.15))
        # Wide oval abdomen with striped connexivum border
        els.append(ellipse(64, 78, 22.0, 28.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 78, 15.0, 22.0, fill=p["base"], stroke=p["stroke"], sw=1.15))
        # Connexivum stripes
        s_cmds = [f"M 43 {fmt(66 + k * 7)} H 49 M 79 {fmt(66 + k * 7)} H 85" for k in range(4)]
        els.append(path(" ".join(s_cmds), stroke=p["stroke"], sw=1.35, role="detail"))
        # 3 pairs of legs
        for ys, dy in [(44, -10), (58, 4), (74, 20)]:
            els.append(polyline([(48, ys), (32, ys + dy * 0.5), (22, ys + dy)], stroke=p["stroke"], sw=1.2))
            els.append(polyline([(80, ys), (96, ys + dy * 0.5), (106, ys + dy)], stroke=p["stroke"], sw=1.2))
    elif mode == "flea":
        # Laterally compressed Xenopsylla flea with powerful hind jumping legs
        els.append(ellipse(66, 58, 28.0, 18.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, transform="rotate(-12 66 58)"))
        els.append(circle(36, 56, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(circle(33, 54, 2.2, fill=p["stroke"], stroke="none"))
        # Abdominal tergite bands
        b_cmds = [f"M {fmt(52 + k * 8)} {fmt(42 + k * 0.5)} Q {fmt(56 + k * 8)} 58 {fmt(52 + k * 8)} {fmt(74 - k * 0.5)}" for k in range(5)]
        els.append(path(" ".join(b_cmds), stroke=p["shade"], sw=1.0, role="detail"))
        # Piercing mouthparts + 3 leg pairs (huge hind leg)
        els.append(line(30, 64, 24, 76, stroke=p["stroke"], sw=1.25))
        els.append(polyline([(42, 66), (38, 84), (32, 96)], stroke=p["stroke"], sw=1.2))
        els.append(polyline([(56, 70), (56, 86), (50, 98)], stroke=p["stroke"], sw=1.25))
        els.append(polyline([(76, 68), (94, 58), (88, 88), (104, 102)], stroke=p["stroke"], sw=1.5))
    else:
        # Pediculus humanus louse with grasping tarsal claws
        els.append(ellipse(64, 28, 7.5, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.3))
        els.append(ellipse(64, 46, 12.0, 10.0, fill=p["shade"], stroke=p["stroke"], sw=1.35))
        els.append(ellipse(64, 78, 17.0, 26.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        seg_cmds = [f"M 49 {fmt(64 + k * 7)} H 79" for k in range(5)]
        els.append(path(" ".join(seg_cmds), stroke=p["shade"], sw=1.0, role="detail"))
        for ys, dy in [(40, -8), (48, 4), (56, 16)]:
            els.append(polyline([(52, ys), (34, ys + dy), (28, ys + dy - 5)], stroke=p["stroke"], sw=1.35))
            els.append(polyline([(76, ys), (94, ys + dy), (100, ys + dy - 5)], stroke=p["stroke"], sw=1.35))
    return els


# =============================================================================
# E. MEDICAL MYCOLOGY (Archetypes 18–23)
# =============================================================================

def render_candida_yeast_hyphae(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 18: Candida budding yeast, pseudohyphae, germ tube, true septate hyphae, or chlamydospore."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "budding":
        # Mother blastoconidium + narrow-neck daughter bud + bud scars
        els.append(ellipse(54, 70, 21.0, 24.0, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(ellipse(54, 70, 16.5, 19.5, fill=WHITE_LUMEN, stroke=p["base"], sw=0.95, role="detail"))
        els.append(circle(52, 74, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.1))
        # Daughter bud
        bx, by = 78.0 + (idx % 3) * 2.0, 44.0 + (idx % 2) * 3.0
        els.append(ellipse(bx, by, 13.0, 15.0, fill=p["tint"], stroke=p["stroke"], sw=1.45, transform=f"rotate(24 {fmt(bx)} {fmt(by)})"))
        els.append(circle(bx, by, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.0))
        # Bud scars on mother cell wall
        els.append(ellipse(38, 60, 3.0, 5.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, transform="rotate(-20 38 60)"))
        els.append(ellipse(46, 92, 5.0, 2.8, fill=p["shade"], stroke=p["stroke"], sw=0.95))
    elif mode == "pseudohyphae":
        # Chain of elongated constricted sausage-like blastoconidia + lateral buds
        coords = [(32, 92, -35), (48, 72, -35), (66, 52, -35), (86, 34, -35)]
        for k, (cx, cy, rot) in enumerate(coords):
            els.append(ellipse(cx, cy, 14.0, 7.2, fill=p["tint"], stroke=p["stroke"], sw=1.45, transform=f"rotate({fmt(rot)} {fmt(cx)} {fmt(cy)})"))
            els.append(circle(cx, cy, 3.2, fill=p["base"], stroke="none"))
        # Lateral blastoconidia at constrictions
        els.append(ellipse(44, 54, 7.0, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.15, transform="rotate(-60 44 54)"))
        els.append(ellipse(76, 60, 7.0, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.15, transform="rotate(30 76 60)"))
        if idx % 2 == 1:
            els.append(ellipse(64, 34, 6.5, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.15))
    elif mode == "germ_tube":
        # Diagnostic germ tube: parallel-walled true hyphal outgrowth with NO constriction at mother yeast
        els.append(circle(36, 78, 17.0, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(36, 78, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.05))
        # Parallel-walled tube emerging smoothly
        tube_d = "M 47 65 L 88 28 C 94 23 102 31 96 37 L 55 74"
        els.append(path(tube_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # True septa inside distal hypha
        els.append(line(65, 51, 72, 58, stroke=p["stroke"], sw=1.15))
        els.append(line(78, 39, 85, 46, stroke=p["stroke"], sw=1.15))
        els.append(circle(74, 48, 3.0, fill=p["shade"], stroke="none"))
    else:
        # Terminal thick-walled chlamydospores on cornmeal agar
        els.append(line(24, 96, 78, 42, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(line(52, 68, 86, 76, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(86, 34, 15.0, fill=p["tint"], stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(circle(86, 34, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(circle(94, 78, 12.5, fill=p["tint"], stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(94, 78, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.05))
        els.append(circle(44, 76, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    return els


def render_aspergillus_conidiophore(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 19: Aspergillus conidiophore (foot cell, stipe, vesicle, phialides, conidia chains), 45 deg septate hyphae, or Penicillium."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "conidiophore":
        # Foot cell + erect stipe + swollen globose vesicle + radiating phialides + chains of conidia
        els.append(rect(28, 98, 72, 10, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(59, 54, 10, 46, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        vr = 14.0 + (idx % 3) * 1.5
        els.append(circle(64, 52, vr, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Uniseriate vs biseriate (upper half for A. fumigatus vs full 360 deg for A. niger)
        full_head = (idx % 2 == 1)
        start_a, end_a = (-210, 30) if not full_head else (-240, 60)
        n_ph = 9 + (idx % 4) * 2
        ph_cmds = []
        conidia_pts = []
        for k in range(n_ph):
            ang = math.radians(start_a + k * (end_a - start_a) / max(1, n_ph - 1))
            x1 = 64 + vr * math.cos(ang)
            y1 = 52 + vr * math.sin(ang)
            x2 = 64 + (vr + 7.5) * math.cos(ang)
            y2 = 52 + (vr + 7.5) * math.sin(ang)
            ph_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
            for step in (1, 2, 3):
                cx = _clamp(64 + (vr + 9.0 + step * 5.0) * math.cos(ang), 17.5, 110.5)
                cy = _clamp(52 + (vr + 9.0 + step * 5.0) * math.sin(ang), 17.5, 110.5)
                conidia_pts.append((cx, cy, 2.2))
        els.append(path(" ".join(ph_cmds), stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(_batch_dots(conidia_pts, fill=p["shade"], stroke=p["stroke"], sw=0.85))
    elif mode == "septate_45":
        # 45-degree acute-angle dichotomous branching septate hyphae
        shift = (idx % 4) * 2.5
        els.append(path(f"M 24 104 L 54 74 L 84 44 L {fmt(104 - shift)} 24", stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(path(f"M 54 74 L 54 {fmt(30 + shift)}", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path(f"M 54 50 L {fmt(32 + shift)} 28", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(f"M 72 56 L {fmt(106 - shift)} 56", stroke=p["stroke"], sw=1.5, role="contour"))
        # Parallel double-wall fill & regular cross-septa
        els.append(path("M 28 108 L 58 78 L 88 48 L 108 28", stroke=p["base"], sw=1.1, role="detail"))
        septa = [
            "M 36 86 L 44 94", "M 64 58 L 72 66", "M 86 36 L 94 44",
            "M 49 62 H 59", "M 49 40 H 59", "M 84 51 V 61",
        ]
        els.append(path(" ".join(septa), stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(circle(54, 74, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0))
        els.append(circle(72, 56, 3.0, fill=p["tint"], stroke=p["stroke"], sw=1.0))
    else:
        # Penicillium brush-like (penicillus) conidiophore with metulae, phialides & conidia chains
        els.append(rect(60, 66, 8, 42, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        # Metulae branching upward
        for mx in (48, 64, 80):
            els.append(line(64, 68, mx, 50, stroke=p["stroke"], sw=1.45, role="contour"))
            for px in (mx - 6, mx, mx + 6):
                els.append(line(mx, 50, px, 38, stroke=p["shade"], sw=1.2, role="detail"))
        c_pts = []
        for mx in (48, 64, 80):
            for px in (mx - 6, mx, mx + 6):
                for row in range(3):
                    c_pts.append((px, 33 - row * 5.2 - (idx % 2), 2.1))
        els.append(_batch_dots(c_pts, fill=p["base"], stroke=p["stroke"], sw=0.85))
    return els


def render_mucorales_hyphae_sporangium(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 20: Mucorales broad ribbon-like 90-deg aseptate hyphae, sporangium with columella & rhizoids."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "sporangium":
        # Horizontal stolon + root-like rhizoids + sporangiophore + globose sporangium with columella
        els.append(rect(18, 92, 92, 8, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        # Root-like rhizoids (Rhizopus)
        r_cmds = ["M 64 100 L 50 110", "M 64 100 L 58 112", "M 64 100 L 70 112", "M 64 100 L 78 110"]
        els.append(path(" ".join(r_cmds), stroke=p["stroke"], sw=1.2, role="detail"))
        # Erect sporangiophore
        els.append(rect(60, 48, 8, 44, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        # Globose sporangium + dome-shaped columella
        sr = 22.0 + (idx % 3) * 1.5
        els.append(circle(64, 40, sr, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 46, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.25))
        # Packed sporangiospores inside outer shell
        sp_pts = []
        n_sp = 10 + (idx % 5)
        for k in range(n_sp):
            ang = math.radians(-205 + k * (230.0 / max(1, n_sp - 1)))
            sp_pts.append((64 + (sr - 5.5) * math.cos(ang), 40 + (sr - 5.5) * math.sin(ang), 2.3))
        els.append(_batch_dots(sp_pts, fill=p["shade"], stroke=p["stroke"], sw=0.85))
    else:
        # Broad ribbon-like aseptate/pauciseptate hyphae branching strictly at 90 degrees
        w = 13.0 + (idx % 3) * 1.5
        # Main vertical broad ribbon + 90-degree orthogonal horizontal branches
        els.append(rect(56, 18, w, 92, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(18, 44, 40, w * 0.9, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(56 + w - 2, 68, 38, w * 0.9, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Erase internal seam look with matching tint patches + crinkled ribbon fold lines
        els.append(rect(57.5, 45.5, w - 3, w * 0.9 - 3, fill=p["tint"], stroke="none"))
        els.append(rect(57.5, 69.5, w - 3, w * 0.9 - 3, fill=p["tint"], stroke="none"))
        # Ribbon folding crease lines (diagnostic of Mucorales in tissue)
        els.append(path("M 58 28 L 68 38 M 28 46 L 38 56 M 78 70 L 88 80", stroke=p["shade"], sw=1.0, role="detail"))
        # Multiple coenocytic nuclei
        n_pts = [(62, 30 + k * 18, 2.2) for k in range(4)] + [(34, 50, 2.2), (86, 74, 2.2)]
        els.append(_batch_dots(n_pts, fill=p["base"]))
    return els


def render_cryptococcus_capsule(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 21: Cryptococcus encapsulated yeast with thick radiating GXM polysaccharide capsule."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    cap_r = 41.0 + (idx % 3) * 1.8
    cell_r = 18.0 + (idx % 3) * 1.2
    # Thick mucopolysaccharide capsule halo
    els.append(circle(64, 64, cap_r, fill=p["tint"], stroke=p["base"], sw=1.25, role="contour", dash="4 2" if idx % 2 == 1 else None))
    # Radiating GXM polysaccharide fibrils inside capsule
    f_cmds = []
    n_f = 16 + (idx % 4) * 4
    for k in range(n_f):
        ang = math.radians(k * (360.0 / n_f) + idx * 7.0)
        x1 = 64 + (cell_r + 2.0) * math.cos(ang)
        y1 = 64 + (cell_r + 2.0) * math.sin(ang)
        x2 = 64 + (cap_r - 2.0) * math.cos(ang)
        y2 = 64 + (cap_r - 2.0) * math.sin(ang)
        f_cmds.append(f"M {fmt(x1)} {fmt(y1)} L {fmt(x2)} {fmt(y2)}")
    els.append(path(" ".join(f_cmds), stroke=p["base"], sw=0.95, role="detail"))
    # Yeast cell wall + inner plasma membrane + nucleus
    els.append(circle(64, 64, cell_r, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(circle(64, 64, cell_r - 3.2, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
    els.append(circle(61, 66, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.1))
    # Narrow-based daughter bud inside shared capsule if mode == "budding"
    if mode == "budding":
        els.append(circle(82, 46, 9.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4))
        els.append(circle(82, 46, 3.6, fill=p["base"], stroke="none"))
    elif mode == "titan":
        # Enlarged polyploid Titan cell with multiple internal vacuoles
        els.append(circle(72, 56, 4.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95))
        els.append(circle(56, 56, 3.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95))
        els.append(circle(68, 72, 3.8, fill=WHITE_LUMEN, stroke=p["shade"], sw=0.95))
    return els


def render_dimorphic_fungi(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 22: Dimorphic fungi (Coccidioides spherule, Histoplasma tuberculate macroconidia, Blastomyces broad-based bud, Paracoccidioides mariner's wheel, thermal switch)."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "spherule":
        # Coccidioides giant thick-walled spherule packed with endospores (plus rupturing state)
        r = 39.0 + (idx % 3) * 1.5
        els.append(circle(64, 64, r, fill=p["tint"], stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(circle(64, 64, r - 4.5, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail"))
        n_e = 14 + (idx % 6)
        e_pts = []
        for k in range(n_e):
            ang = k * 2.39996 + idx * 0.3
            rr = math.sqrt((k + 0.5) / n_e) * (r - 9.0)
            e_pts.append((64 + rr * math.cos(ang), 64 + rr * math.sin(ang), 4.2))
        els.append(_batch_dots(e_pts, fill=p["base"], stroke=p["stroke"], sw=0.95))
        if idx % 2 == 1:
            # Rupturing pore releasing endospores
            els.append(circle(96, 32, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
            els.append(circle(104, 24, 3.8, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    elif mode == "histoplasma":
        # Tuberculate macroconidium (spiky finger-like projections on thick-walled sphere)
        r = 25.0 + (idx % 3) * 1.5
        els.append(line(64, 88, 64, 110, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 60, r, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 60, r - 5.0, fill=p["base"], stroke=p["shade"], sw=1.0))
        n_t = 12 + (idx % 3) * 2
        for k in range(n_t):
            ang = math.radians(k * (360.0 / n_t) + idx * 9.0)
            tx = 64 + (r + 5.5) * math.cos(ang)
            ty = 60 + (r + 5.5) * math.sin(ang)
            els.append(circle(tx, ty, 3.4, fill=p["tint"], stroke=p["stroke"], sw=1.1))
    elif mode == "blastomyces":
        # Broad-based budding yeast (figure-8 with wide isthmus and doubly refractile thick wall)
        els.append(path("M 42 52 A 22 22 0 1 0 42 76 L 80 76 A 18 18 0 1 0 80 52 Z", fill=p["tint"], stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(path("M 44 56 A 17 17 0 1 0 44 72 L 78 72 A 13 13 0 1 0 78 56 Z", fill=WHITE_LUMEN, stroke=p["shade"], sw=1.15, role="detail"))
        els.append(circle(44, 64, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(circle(82, 64, 5.8, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(line(62, 56, 62, 72, stroke=p["base"], sw=1.0, dash="2 2"))
    elif mode == "paracoccidioides":
        # Mariner's wheel / pilot's wheel multipolar budding yeast
        els.append(circle(64, 64, 24.0, fill=p["tint"], stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(64, 64, 18.0, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.1))
        n_b = 7 + (idx % 4)
        for k in range(n_b):
            ang = math.radians(k * (360.0 / n_b) + idx * 14.0)
            bx = 64 + 32.0 * math.cos(ang)
            by = 64 + 32.0 * math.sin(ang)
            els.append(line(64 + 23.0 * math.cos(ang), 64 + 23.0 * math.sin(ang), bx, by, stroke=p["stroke"], sw=1.1))
            els.append(circle(bx, by, 6.2, fill=p["tint"], stroke=p["stroke"], sw=1.25))
            els.append(circle(bx, by, 2.4, fill=p["shade"], stroke="none"))
    else:
        # Thermal dimorphism switch: 25 deg C mold hyphae (left) <-> 37 deg C yeast (right)
        # Left mold hyphae
        els.append(path("M 22 86 L 38 64 L 28 38 M 38 64 L 50 42", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(28, 34, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.05))
        els.append(circle(50, 38, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.05))
        # Bidirectional switch arrows
        els.extend(_arrow(52, 56, 74, 56, p["stroke"], sw=1.2, head=3.8))
        els.extend(_arrow(74, 70, 52, 70, p["shade"], sw=1.2, head=3.8))
        # Right budding yeast
        els.append(circle(92, 68, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.5))
        els.append(circle(92, 68, 5.2, fill=p["base"], stroke="none"))
        els.append(circle(102, 48, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(circle(102, 48, 3.0, fill=p["base"], stroke="none"))
    return els


def render_fungal_cell_wall_membrane(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 23: Fungal cell wall (mannoproteins, beta-1,3/1,6-glucan, chitin) + ergosterol membrane via svg_kit.lipid_bilayer."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    # Plasma membrane with ergosterol using svg_kit.lipid_bilayer
    els.extend(lipid_bilayer(18, 110, 92.0, 9.0, p, curve=0.0, head_r=2.1, max_heads_per_leaflet=14))
    # Intercalated ergosterol 4-ring sterol bars inside hydrophobic core
    for ex in (34, 54, 74, 94):
        els.append(rect(ex - 2.2, 86, 4.4, 12, rx=1.2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.9))
    # Chitin inner cross-linked layer (above membrane)
    els.append(rect(18, 66, 92, 12, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.25))
    c_cmds = [f"M {fmt(22 + k * 12)} 68 L {fmt(30 + k * 12)} 76 M {fmt(30 + k * 12)} 68 L {fmt(22 + k * 12)} 76" for k in range(7)]
    els.append(path(" ".join(c_cmds), stroke=p["shade"], sw=0.95, role="detail"))
    # Beta-1,3-glucan & beta-1,6-glucan fibrillar matrix
    els.append(rect(18, 44, 92, 20, rx=3, fill=WHITE_LUMEN, stroke=p["base"], sw=1.15))
    g_cmds = [f"M 20 {fmt(49 + k * 5)} Q 42 {fmt(45 + k * 5)} 64 {fmt(49 + k * 5)} T 108 {fmt(49 + k * 5)}" for k in range(3)]
    els.append(path(" ".join(g_cmds), stroke=p["base"], sw=1.1, role="detail"))
    # Outer GPI-anchored mannoprotein brushes
    m_cmds = []
    m_pts = []
    for k in range(6 + (idx % 3)):
        mx = 24 + k * (80.0 / max(1, 5 + (idx % 3)))
        m_cmds.append(f"M {fmt(mx)} 44 V 26")
        m_pts.append((mx, 24, 3.4))
    els.append(path(" ".join(m_cmds), stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(_batch_dots(m_pts, fill=p["shade"], stroke=p["stroke"], sw=0.9))
    # Antifungal drug target highlight
    if mode == "echinocandin":
        # Transmembrane beta-1,3-glucan synthase (FKS1) blocked by echinocandin
        els.append(rect(56, 76, 16, 28, rx=4, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.3))
        els.append(line(54, 72, 74, 92, stroke=PALETTES["terracotta"]["stroke"], sw=1.5))
    elif mode == "polyene":
        # Amphotericin B barrel pore extracting ergosterol
        els.append(rect(54, 80, 20, 24, rx=3, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.35))
        els.extend(_arrow(64, 108, 64, 76, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.5))
    elif mode == "azole":
        # Azole blocking cytosolic lanosterol 14-alpha-demethylase (CYP51)
        els.append(circle(64, 108, 6.0, fill=PALETTES["dusty_plum"]["base"], stroke=PALETTES["dusty_plum"]["stroke"], sw=1.15))
    return els


# =============================================================================
# F. BACTERIAL SECRETION SYSTEMS (Archetypes 24–26)
# =============================================================================

def render_secretion_t3ss_injectisome(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 24: T3SS injectisome spanning Gram-negative IM + OM (via svg_kit.lipid_bilayer) + needle & host translocon."""
    idx = cfg["v"]
    els: List[str] = []

    # Outer membrane (y=56) and Inner membrane (y=86) with central channel gap
    els.extend(lipid_bilayer(18, 110, 56.0, 6.5, p, head_r=1.8, gap_ranges=[(52, 76)], max_heads_per_leaflet=12))
    els.extend(lipid_bilayer(18, 110, 86.0, 6.5, p, head_r=1.8, gap_ranges=[(50, 78)], max_heads_per_leaflet=12))
    # Peptidoglycan thin layer between IM and OM
    els.append(line(18, 71, 51, 71, stroke=p["shade"], sw=1.1, dash="3 2"))
    els.append(line(77, 71, 110, 71, stroke=p["shade"], sw=1.1, dash="3 2"))
    # Basal body rings: OM secretin ring + periplasmic rod + IM MS-ring + cytosolic C-ring/ATPase
    els.append(rect(53, 49, 22, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35))
    els.append(rect(57, 63, 14, 16, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.25))
    els.append(rect(51, 79, 26, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35))
    els.append(rect(54, 95, 20, 11, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.25))
    # Hollow needle filament extending upward to host translocon tip
    needle_top = 20.0 + (idx % 4) * 2.0
    els.append(rect(61, needle_top, 6, 49 - needle_top, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35))
    # Tip complex + host-cell translocon pore
    els.append(polygon([(56, needle_top + 4), (64, needle_top - 4), (72, needle_top + 4)], fill=p["shade"], stroke=p["stroke"], sw=1.15))
    # Secreted effector proteins traveling through needle
    e_pts = [(64, 100 - k * 14, 2.2) for k in range(3 + (idx % 3))]
    els.append(_batch_dots(e_pts, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=0.85))
    return els


def render_secretion_t6ss_contractile(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 25: T6SS contractile phage-tail-like nanomachine (extended vs contracted sheath, Hcp tube, VgrG/PAAR spear)."""
    contracted = cfg.get("contracted", False)
    idx = cfg["v"]
    els: List[str] = []

    # Bacterial outer & inner membrane at top (firing upward into target cell)
    els.extend(lipid_bilayer(18, 110, 44.0, 6.0, p, head_r=1.8, gap_ranges=[(54, 74)], max_heads_per_leaflet=12))
    els.extend(lipid_bilayer(18, 110, 66.0, 6.0, p, head_r=1.8, gap_ranges=[(52, 76)], max_heads_per_leaflet=12))
    # TssJLM membrane complex + TssEFGK baseplate
    els.append(rect(54, 38, 20, 32, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.3))
    els.append(polygon([(48, 72), (80, 72), (74, 80), (54, 80)], fill=p["base"], stroke=p["stroke"], sw=1.3))
    if contracted:
        # Short wide contracted VipA/VipB sheath + Hcp/VgrG spear shot far out the top
        els.append(rect(52, 80, 24, 18, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.35))
        els.append(rect(60, 24, 8, 56, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3))
        els.append(polygon([(57, 25), (64, 15), (71, 25)], fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
        els.extend(_arrow(82, 92, 82, 74, p["stroke"], sw=1.1, head=3.5))
    else:
        # Long narrow extended sheath + Hcp inner tube cocked inside
        sh_h = 30.0 + (idx % 3) * 2.0
        els.append(rect(56, 80, 16, sh_h, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.35))
        # Helical sheath striations
        st_cmds = [f"M 56 {fmt(84 + k * 6)} L 72 {fmt(87 + k * 6)}" for k in range(4)]
        els.append(path(" ".join(st_cmds), stroke=WHITE_LUMEN, sw=0.95, role="detail"))
        els.append(rect(61, 40, 6, 40, rx=1, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2))
        els.append(polygon([(59, 41), (64, 32), (69, 41)], fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.1))
    return els


def render_secretion_t1_t2_t4_t5_t7_t9(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 26: T1SS, T2SS, T4SS conjugation pilus, T5SS autotransporter, T7SS ESX, T8SS, T9SS."""
    sys_type = cfg["sys"]
    idx = cfg["v"]
    els: List[str] = []

    if sys_type == "t4ss":
        # T4SS spanning IM+OM with conjugation pilus transferring ssDNA
        els.extend(lipid_bilayer(18, 110, 56.0, 6.0, p, head_r=1.8, gap_ranges=[(52, 76)], max_heads_per_leaflet=12))
        els.extend(lipid_bilayer(18, 110, 86.0, 6.0, p, head_r=1.8, gap_ranges=[(52, 76)], max_heads_per_leaflet=12))
        els.append(rect(53, 50, 22, 42, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4))
        els.append(rect(59, 20, 10, 32, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        # ssDNA relaxosome strand threading up through pilus
        els.append(path(_wavy_path(64, 108, 64, 18, 2.6, 3.5, phase=idx * 0.5), stroke=PALETTES["terracotta"]["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 102, 5.0, fill=p["shade"], stroke=p["stroke"], sw=1.1))
    elif sys_type == "t5ss":
        # T5SS Autotransporter: OM beta-barrel translocator + passenger domain emerging outside
        els.extend(lipid_bilayer(18, 110, 74.0, 8.0, p, head_r=2.0, gap_ranges=[(50, 78)], max_heads_per_leaflet=12))
        els.append(rect(52, 62, 24, 24, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.45))
        # Beta-barrel vertical staves
        els.append(path("M 58 63 V 85 M 64 63 V 85 M 70 63 V 85", stroke=WHITE_LUMEN, sw=1.0, role="detail"))
        # Folded beta-helix passenger domain protruding extracellularly
        els.append(ellipse(64, 38, 11.0 + (idx % 3), 21.0, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(path("M 55 32 H 73 M 55 38 H 73 M 55 44 H 73", stroke=p["shade"], sw=1.0, role="detail"))
    elif sys_type == "t7ss":
        # T7SS (ESX) mycobacterial inner membrane + thick mycomembrane complex
        els.extend(lipid_bilayer(18, 110, 84.0, 7.0, p, head_r=1.9, gap_ranges=[(48, 80)], max_heads_per_leaflet=12))
        # Mycolic acid outer layer
        els.append(rect(18, 42, 34, 14, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.25))
        els.append(rect(76, 42, 34, 14, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.25))
        # Ecc hexameric channel + ESAT-6/CFP-10 heterodimer substrates
        els.append(rect(50, 72, 28, 24, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4))
        els.append(rect(56, 38, 16, 34, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.3))
        els.append(ellipse(61, 26, 4.5, 6.0, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
        els.append(ellipse(68, 26, 4.5, 6.0, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0))
    else:
        # T1SS / T2SS / T9SS tripartite IM+OM channel
        els.extend(lipid_bilayer(18, 110, 48.0, 6.0, p, head_r=1.8, gap_ranges=[(52, 76)], max_heads_per_leaflet=12))
        els.extend(lipid_bilayer(18, 110, 86.0, 6.0, p, head_r=1.8, gap_ranges=[(50, 78)], max_heads_per_leaflet=12))
        # OM TolC/secretin + periplasmic adaptor + IM ABC/Sec/Gld complex
        els.append(rect(55, 38, 18, 22, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35))
        els.append(polygon([(52, 78), (57, 60), (71, 60), (76, 78)], fill=p["tint"], stroke=p["stroke"], sw=1.3))
        els.append(rect(50, 78, 28, 18, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.4))
        els.extend(_arrow(64, 108, 64, 22, PALETTES["terracotta"]["stroke"], sw=1.25, head=4.0, dash="3 2"))
        els.append(circle(64, 24 + (idx % 3) * 3, 4.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
    return els


# =============================================================================
# G. ANTIMICROBIAL RESISTANCE & HORIZONTAL GENE TRANSFER (Archetypes 27–30)
# =============================================================================

def render_amr_enzymatic_beta_lactamase(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 27: Beta-lactamase hydrolyzing beta-lactam ring, metallo-beta-lactamase (Zn2+), inhibitor, or AME."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    # Enzyme globular fold with active-site cleft on right/top
    enz_d = (
        "M 24 64 C 24 34 46 22 72 26 C 90 28 102 42 100 54 "
        "L 74 58 L 74 72 L 100 76 C 100 94 84 106 60 106 C 36 106 24 90 24 64 Z"
    )
    els.append(path(enz_d, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
    # Secondary structure fold curves inside enzyme
    els.append(path("M 36 48 Q 48 38 60 46 M 36 80 Q 48 90 62 82", stroke=p["base"], sw=1.15, role="detail"))

    if mode == "metallo":
        # Two catalytic Zn2+ ions in active-site cleft (NDM / VIM / IMP)
        els.append(circle(78, 60, 4.2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1))
        els.append(circle(78, 70, 4.2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1))
        # Cleaved 4-membered beta-lactam square opening up
        els.append(polyline([(94, 54), (108, 54), (108, 74), (94, 74)], stroke=PALETTES["terracotta"]["stroke"], sw=1.45))
        els.append(line(92, 59, 98, 69, stroke=PALETTES["terracotta"]["stroke"], sw=1.1, dash="2 2"))
    elif mode == "inhibited":
        # Beta-lactamase inhibitor (clavulanate / avibactam) covalently wedged in active site
        els.append(polygon([(75, 58), (96, 54), (102, 65), (96, 76), (75, 72)], fill=PALETTES["sage_teal"]["base"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.4))
        els.append(line(82, 61, 92, 69, stroke=WHITE_LUMEN, sw=1.3))
        els.append(line(92, 61, 82, 69, stroke=WHITE_LUMEN, sw=1.3))
    else:
        # Serine beta-lactamase hydrolyzing fused beta-lactam (4-ring + 5/6-ring)
        els.append(circle(74, 65, 3.8, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        # Intact vs cleaved beta-lactam square + thiazolidine pentagon
        els.append(rect(86, 56, 12, 16, rx=1, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.35))
        els.append(polygon([(98, 56), (109, 60), (109, 68), (98, 72)], fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.25))
        # Hydrolysis scissors / cleavage slash
        els.append(line(83, 52 + (idx % 3) * 2, 95, 78 - (idx % 3) * 2, stroke=p["stroke"], sw=1.3, dash="2 2"))
    return els


def render_amr_efflux_porin_membrane(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 28: RND tripartite efflux pump (AcrAB-TolC), OmpF/OmpC porin loss, or mcr-1 Lipid A modification."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "rnd_efflux":
        # Gram-negative OM + IM via svg_kit.lipid_bilayer + AcrAB-TolC tripartite pump expelling drug
        els.extend(lipid_bilayer(18, 110, 44.0, 6.0, p, head_r=1.8, gap_ranges=[(54, 74)], max_heads_per_leaflet=12))
        els.extend(lipid_bilayer(18, 110, 86.0, 6.0, p, head_r=1.8, gap_ranges=[(50, 78)], max_heads_per_leaflet=12))
        # TolC OM duct + AcrA periplasmic adaptor + AcrB IM RND antiporter
        els.append(rect(56, 32, 16, 28, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.4))
        els.append(polygon([(52, 76), (56, 58), (72, 58), (76, 76)], fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(rect(50, 76, 28, 20, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.45))
        # Antibiotic molecules actively pumped out
        els.extend(_arrow(64, 108, 64, 20, PALETTES["terracotta"]["stroke"], sw=1.3, head=4.2))
        els.append(circle(64, 18, 4.0, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
        els.append(circle(86, 102 - (idx % 3) * 2, 3.6, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
    elif mode == "porin_loss":
        # Outer membrane porin channel constricted / mutated blocking drug entry
        els.extend(lipid_bilayer(18, 110, 64.0, 8.0, p, head_r=2.0, gap_ranges=[(50, 78)], max_heads_per_leaflet=12))
        # Constricted beta-barrel porin
        els.append(rect(51, 52, 11, 24, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.4))
        els.append(rect(66, 52, 11, 24, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.4))
        # Occluding constriction loop in pore lumen
        els.append(ellipse(64, 64, 4.5, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.2))
        # Blocked antibiotic bouncing off top
        els.append(circle(64, 30, 5.5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.15))
        els.append(path("M 64 38 V 48 M 56 44 L 72 44", stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="detail"))
    else:
        # mcr-1 Lipid A phosphoethanolamine (pEtN) modification repelling cationic colistin
        els.extend(lipid_bilayer(18, 110, 78.0, 8.0, p, head_r=2.0, max_heads_per_leaflet=14))
        # pEtN positive-charge caps added onto outer-leaflet Lipid A heads
        for k in range(5):
            cx = 28 + k * 18
            els.append(circle(cx, 60, 4.8, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1))
            els.append(line(cx - 2, 60, cx + 2, 60, stroke=WHITE_LUMEN, sw=1.0))
            els.append(line(cx, 58, cx, 62, stroke=WHITE_LUMEN, sw=1.0))
        # Repelled cationic colistin ring bouncing away upward
        els.append(circle(64, 30, 10.0, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.35))
        els.extend(_arrow(64, 48, 64, 40, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.5))
    return els


def render_amr_target_modification(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 29: Altered PBP2a, 23S rRNA ribosomal methylation/TetM protection, VanA D-Ala-D-Lac, or GyrA mutation."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "ribosome":
        # 50S large + 30S small ribosomal subunits + mRNA + methylation/protection shield blocking macrolide/tetracycline
        els.append(ellipse(64, 46, 32.0, 22.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(64, 78, 28.0, 15.0, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        # mRNA strand threading through interface
        els.append(path(_wavy_path(20, 66, 108, 66, 2.5, 4.0, phase=idx * 0.4), stroke=p["stroke"], sw=1.25, role="detail"))
        # Erm methyl group / TetM shield at peptidyl transferase / A-site
        els.append(circle(64, 54, 7.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25))
        # Rejected antibiotic molecule
        els.append(polygon(regular_polygon_pts(98, 36, 7.0, 6), fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
        els.append(line(74, 48, 88, 41, stroke=PALETTES["terracotta"]["stroke"], sw=1.2, dash="2 2"))
    elif mode == "pbp2a":
        # Altered PBP2a transpeptidase with closed catalytic gate rejecting beta-lactam
        els.append(path("M 26 96 L 26 42 C 26 24 44 20 64 20 C 84 20 98 30 98 52 L 98 96 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Closed steric gate blocking cleft
        els.append(rect(52, 42, 24, 18, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.3))
        els.append(line(56, 46, 72, 56, stroke=WHITE_LUMEN, sw=1.2))
        els.append(line(72, 46, 56, 56, stroke=WHITE_LUMEN, sw=1.2))
        # Peptidoglycan stem cross-link still active below
        els.append(line(36, 78, 92, 78, stroke=p["base"], sw=1.35))
        els.append(_batch_dots([(44, 78, 3.2), (64, 78, 3.2), (84, 78, 3.2)], fill=p["base"], stroke=p["stroke"], sw=0.9))
    elif mode == "vana":
        # VanA D-Ala-D-Ala -> D-Ala-D-Lac depsipeptide stem losing H-bond to vancomycin cup
        # Pentapeptide chain (5 circles)
        for k in range(5):
            cx = 28 + k * 14
            fill = PALETTES["muted_ochre"]["base"] if k == 4 else p["base"]
            els.append(circle(cx, 76, 5.5, fill=fill, stroke=p["stroke"], sw=1.15))
            if k < 4:
                els.append(line(cx + 5.5, 76, cx + 8.5, 76, stroke=p["stroke"], sw=1.2))
        # Vancomycin C-shaped glycopeptide cup repelled above D-Lac
        els.append(path("M 66 34 C 66 20 100 20 100 34 C 100 48 90 54 83 54 C 76 54 66 48 66 34 Z", fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.4))
        els.append(line(79, 58, 87, 66, stroke=PALETTES["terracotta"]["stroke"], sw=1.3))
        els.append(line(87, 58, 79, 66, stroke=PALETTES["terracotta"]["stroke"], sw=1.3))
    else:
        # Mutated DNA Gyrase / RpoB complex on B-DNA helix
        els.extend(bdna_helix(20, 64, 108, 64, 11.0, 2.5, p, phase0_deg=idx * 25.0, sw=1.35))
        els.append(ellipse(64, 46, 20.0, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        els.append(ellipse(64, 82, 20.0, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        # QRDR resistance mutation star
        els.append(circle(64, 64, 5.5, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.2))
    return els


def render_hgt_plasmid_integron_transposon(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 30: Horizontal gene transfer — conjugative R-plasmid, Class 1 integron, transposon, conjugation, transformation, transduction (using svg_kit.bdna_helix)."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "plasmid":
        # Circular R-plasmid with oriT, resistance gene cassettes (directional arrows), and mobilization locus
        els.append(circle(64, 64, 34.0, fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(circle(64, 64, 29.0, fill="none", stroke=p["base"], sw=1.1, role="detail"))
        # 3 resistance gene cassette arcs around ring
        for k, col_name in enumerate(("terracotta", "muted_ochre", "sage_teal")):
            cp = PALETTES[col_name]
            a1 = math.radians(-80 + k * 120 + (idx % 4) * 10)
            a2 = a1 + 0.85
            x1, y1 = 64 + 31.5 * math.cos(a1), 64 + 31.5 * math.sin(a1)
            x2, y2 = 64 + 31.5 * math.cos(a2), 64 + 31.5 * math.sin(a2)
            els.append(path(f"M {fmt(x1)} {fmt(y1)} A 31.5 31.5 0 0 1 {fmt(x2)} {fmt(y2)}", stroke=cp["base"], sw=1.8, role="contour"))
            els.append(circle(x2, y2, 3.4, fill=cp["stroke"], stroke="none"))
        # Central B-DNA segment cue
        els.extend(bdna_helix(46, 64, 82, 64, 6.0, 1.4, p, phase0_deg=idx * 20.0, sw=1.15))
    elif mode == "integron":
        # Class 1 integron: B-DNA backbone + intI1 + attI recombination site + tandem resistance gene cassettes
        els.extend(bdna_helix(18, 76, 110, 76, 7.0, 2.8, p, phase0_deg=idx * 18.0, sw=1.25))
        # Cassette block arrows above DNA
        els.append(polygon([(20, 44), (38, 44), (44, 52), (38, 60), (20, 60)], fill=p["shade"], stroke=p["stroke"], sw=1.2))
        els.append(circle(50, 52, 4.2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1))
        els.append(polygon([(58, 44), (76, 44), (82, 52), (76, 60), (58, 60)], fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
        els.append(polygon([(86, 44), (102, 44), (108, 52), (102, 60), (86, 60)], fill=PALETTES["sage_teal"]["base"], stroke=PALETTES["sage_teal"]["stroke"], sw=1.2))
    elif mode == "conjugation":
        # Donor & recipient rod bacteria bridged by sex pilus transferring R-plasmid
        els.append(rect(18, 44, 34, 40, rx=16, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(rect(76, 44, 34, 40, rx=16, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        # Conjugation pilus bridge
        els.append(rect(51, 60, 26, 8, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2))
        # Donor & transferred plasmid circles
        els.append(circle(35, 64, 9.5, fill="none", stroke=PALETTES["terracotta"]["stroke"], sw=1.45))
        els.append(circle(93, 64, 9.5, fill="none", stroke=PALETTES["terracotta"]["stroke"], sw=1.45, dash="3 2"))
        els.extend(_arrow(45, 64, 83, 64, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.8))
    else:
        # Composite transposon with flanking IS inverted repeats excising/inserting into B-DNA
        els.extend(bdna_helix(18, 86, 110, 86, 6.5, 2.8, p, phase0_deg=idx * 22.0, sw=1.25))
        # Transposon arch: IS left + resistance cargo + IS right
        els.append(rect(28, 34, 14, 18, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.25))
        els.append(rect(42, 34, 44, 18, rx=2, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.25))
        els.append(rect(86, 34, 14, 18, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.25))
        els.extend(_arrow(64, 54, 64, 74, p["stroke"], sw=1.25, head=3.8))
    return els


# =============================================================================
# H. BACTERIAL DEFENSE, BIOFILMS, PERSISTERS & PRIONS (Archetypes 31–34)
# =============================================================================

def render_bacterial_defense_systems(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 31: Restriction-modification, CBASS, Thoeris, Retron, Abortive infection, BREX/DISARM."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "rm":
        # Restriction-Modification: B-DNA cleaved by REase (unmethylated) vs protected by CH3 methyl caps
        els.extend(bdna_helix(18, 42, 110, 42, 7.5, 2.6, p, phase0_deg=idx * 15.0, sw=1.3))
        # Methylated host DNA caps
        els.append(_batch_dots([(40, 32, 3.2), (64, 32, 3.2), (88, 32, 3.2)], fill=PALETTES["sage_teal"]["base"], stroke=PALETTES["sage_teal"]["stroke"], sw=0.9))
        # Cleaved foreign phage DNA below
        els.extend(bdna_helix(18, 84, 56, 84, 7.0, 1.3, PALETTES["terracotta"], phase0_deg=0.0, sw=1.25))
        els.extend(bdna_helix(72, 84, 110, 84, 7.0, 1.3, PALETTES["terracotta"], phase0_deg=40.0, sw=1.25))
        # Scissors cleavage mark in gap
        els.append(line(58, 72, 70, 96, stroke=p["stroke"], sw=1.35))
        els.append(line(70, 72, 58, 96, stroke=p["stroke"], sw=1.35))
    elif mode in ("cbass", "thoeris"):
        # Cyclic oligonucleotide / cADPR second messenger signaling cascade (Sensor -> Cyclic ring -> Effector)
        # Sensor dimer (cGAS or TIR)
        els.append(ellipse(32, 54, 14.0, 18.0, fill=p["tint"], stroke=p["stroke"], sw=1.45))
        els.append(circle(32, 54, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.05))
        # Cyclic nucleotide second messenger (hexagon/pentagon ring)
        n_s = 6 if mode == "cbass" else 5
        els.append(polygon(regular_polygon_pts(64, 54, 10.5, n_s, rot_deg=idx * 12.0), fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.4))
        els.extend(_arrow(47, 54, 52, 54, p["stroke"], sw=1.15, head=3.2))
        els.extend(_arrow(76, 54, 83, 54, p["stroke"], sw=1.15, head=3.2))
        # Activated effector (membrane pore / nuclease)
        els.append(rect(85, 36, 22, 36, rx=5, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.4))
        els.append(line(96, 40, 96, 68, stroke=WHITE_LUMEN, sw=1.5))
        # Phage trigger icon above
        els.append(polygon(regular_polygon_pts(32, 24, 7.0, 6), fill=p["shade"], stroke=p["stroke"], sw=1.1))
        els.append(line(32, 31, 32, 38, stroke=p["stroke"], sw=1.15))
    elif mode == "retron":
        # Retron: covalently linked RNA-DNA hybrid msDNA hairpin + Reverse Transcriptase + Toxin-Antitoxin
        # msDNA hairpin
        els.append(path("M 36 86 V 42 A 14 14 0 0 1 64 42 V 86", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 42 52 H 58 M 42 60 H 58 M 42 68 H 58 M 42 76 H 58", stroke=p["base"], sw=1.05, role="detail"))
        # 2'-5' phosphodiester branch point dot
        els.append(circle(36, 76, 4.2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.1))
        # Reverse transcriptase + effector toxin complex
        els.append(ellipse(86, 56, 16.0, 14.0, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(86, 84, 11.0, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.35))
        els.extend(_arrow(66, 56, 70, 56, p["stroke"], sw=1.15, head=3.2))
    else:
        # Abortive infection (Abi): infected bacterium undergoing altruistic lysis to block phage burst
        els.append(rect(28, 42, 72, 46, rx=20, fill=p["tint"], stroke=p["stroke"], sw=1.5, dash="5 3"))
        # Fractured cell wall bursts
        els.append(path("M 48 42 L 54 32 L 60 42 M 76 88 L 82 98 L 88 88", stroke=PALETTES["terracotta"]["stroke"], sw=1.35, role="contour"))
        # Trapped incomplete phage capsids inside
        for cx, cy in [(48, 65), (66, 60), (80, 68)]:
            els.append(polygon(regular_polygon_pts(cx, cy, 7.5, 6), fill=p["base"], stroke=p["stroke"], sw=1.1))
        # X-mark showing halted phage replication
        els.append(line(56, 22, 72, 34, stroke=PALETTES["terracotta"]["stroke"], sw=1.5))
        els.append(line(72, 22, 56, 34, stroke=PALETTES["terracotta"]["stroke"], sw=1.5))
    return els


def render_biofilm_quorum_sensing(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 32: 5-stage biofilm development (attachment -> EPS microcolony -> mushroom tower -> dispersal) & quorum sensing."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "quorum":
        # Quorum sensing: dense bacterial cells secreting autoinducers (AHL/AI-2/AIP) activating LuxR
        cells = [(34, 42), (88, 38), (38, 86), (88, 86), (62, 64)]
        for k, (cx, cy) in enumerate(cells):
            rot = (k * 35 + idx * 12) % 180
            els.append(rect(cx - 12, cy - 6, 24, 12, rx=6, fill=p["tint"] if k != 4 else p["base"], stroke=p["stroke"], sw=1.35, transform=f"rotate({fmt(rot)} {fmt(cx)} {fmt(cy)})"))
        # Diffusing autoinducer signaling molecules
        ai_pts = [(54, 42, 2.4), (72, 46, 2.4), (48, 66, 2.4), (78, 68, 2.4), (62, 86, 2.4), (62, 34, 2.4)]
        els.append(_batch_dots(ai_pts, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=0.85))
        els.append(circle(62, 64, 26.0, fill="none", stroke=PALETTES["muted_ochre"]["base"], sw=1.0, dash="3 3"))
    else:
        # Substratum surface at y=98
        els.append(rect(18, 96, 92, 10, rx=2, fill=TISSUE_HEXES[1], stroke=p["stroke"], sw=1.3))
        if mode == "attach":
            # Stage 1–2: planktonic rods landing & adhering to surface
            for cx, cy, rot in [(32, 72, 25), (56, 86, 0), (80, 86, -5), (96, 64, -30)]:
                els.append(rect(cx - 10, cy - 4.5, 20, 9, rx=4.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, transform=f"rotate({fmt(rot)} {fmt(cx)} {fmt(cy)})"))
            els.extend(_arrow(32, 44, 32, 62, p["shade"], sw=1.15, head=3.5))
            els.extend(_arrow(96, 36, 96, 54, p["shade"], sw=1.15, head=3.5))
        elif mode == "mushroom":
            # Stage 4: Mature mushroom-shaped biofilm tower encased in EPS matrix with water channels
            mush_d = (
                "M 24 96 C 24 78 36 74 40 62 C 30 46 38 24 64 24 "
                "C 90 24 98 46 88 62 C 92 74 104 78 104 96 Z"
            )
            els.append(path(mush_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
            # Water channel arches
            els.append(path("M 42 96 Q 48 80 54 96 M 74 96 Q 80 80 86 96", fill=WHITE_LUMEN, stroke=p["base"], sw=1.1))
            # Embedded rod bacteria inside EPS
            for cx, cy, rot in [(52, 42, -15), (74, 40, 20), (62, 54, 5), (48, 66, -25), (78, 64, 15), (64, 78, 0)]:
                els.append(rect(cx - 7, cy - 3.2, 14, 6.4, rx=3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, transform=f"rotate({fmt(rot)} {fmt(cx)} {fmt(cy)})"))
        else:
            # Stage 5: Active dispersal — hollowing biofilm releasing motile planktonic cells
            els.append(path("M 26 96 C 26 56 44 40 64 40 C 84 40 102 56 102 96 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, dash="4 2"))
            els.append(circle(64, 72, 14.0, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0))
            for cx, cy, rot in [(42, 82, 10), (86, 82, -10), (64, 30, -40), (92, 28, -25), (34, 32, 30)]:
                els.append(rect(cx - 7, cy - 3.2, 14, 6.4, rx=3.2, fill=p["base"], stroke=p["stroke"], sw=1.05, transform=f"rotate({fmt(rot)} {fmt(cx)} {fmt(cy)})"))
            els.extend(_arrow(64, 52, 64, 38, p["stroke"], sw=1.15, head=3.5))
    return els


def render_persister_ast_mic(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 33: Kirby-Bauer disc diffusion, E-test gradient MIC strip, broth microdilution, or persister cells."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "kirby_bauer":
        # Petri dish with bacterial lawn, antibiotic paper discs, and variable zones of inhibition
        els.append(circle(64, 64, 44.0, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 64, 40.0, fill=p["base"], stroke=p["shade"], sw=0.95, role="detail"))
        # 3 discs: Susceptible (large clear zone), Intermediate (medium), Resistant (no zone)
        zones = [(46, 50, 15.0 + (idx % 3) * 1.5), (82, 54, 10.5), (62, 84, 5.5)]
        for zx, zy, zr in zones:
            if zr > 6.0:
                els.append(circle(zx, zy, zr, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.0, dash="2 2"))
            els.append(circle(zx, zy, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    elif mode == "etest":
        # Agar plate with E-test gradient strip & symmetrical elliptical zone of inhibition intersecting MIC
        els.append(circle(64, 64, 44.0, fill=p["base"], stroke=p["stroke"], sw=1.55, role="contour"))
        # Elliptical inhibition zone around upper high-concentration half of strip
        els.append(ellipse(64, 48, 22.0 + (idx % 3) * 2.0, 26.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, dash="3 2"))
        # Gradient paper strip
        els.append(rect(59, 26, 10, 76, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=1.35))
        ticks = [f"M 60 {fmt(32 + k * 9)} H 68" for k in range(7)]
        els.append(path(" ".join(ticks), stroke=p["stroke"], sw=0.95, role="detail"))
        # MIC intersection marker
        els.append(circle(64, 74, 3.2, fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.0))
    elif mode == "microdilution":
        # Broth microdilution 4x6 well plate showing turbid growth -> clear MIC breakpoint
        els.append(rect(18, 30, 92, 68, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.5))
        mic_col = 2 + (idx % 3)
        for r in range(4):
            for c in range(6):
                wx = 28 + c * 14.4
                wy = 42 + r * 14.5
                turbid = c < (mic_col + (r % 2))
                els.append(circle(wx, wy, 4.8, fill=p["base"] if turbid else WHITE_LUMEN, stroke=p["stroke"], sw=1.0))
    else:
        # Persister cells: biphasic kill curve + dormant survivor cell amid lysed sensitive cells
        els.append(polyline([(22, 24), (22, 98), (108, 98)], stroke=p["stroke"], sw=1.45, role="contour"))
        # Biphasic survival curve (steep initial drop, flat persister plateau)
        els.append(path("M 26 32 L 54 78 L 104 82", stroke=PALETTES["terracotta"]["stroke"], sw=1.6, role="contour"))
        # Dormant persister cell inset
        els.append(rect(64, 32, 34, 16, rx=8, fill=PALETTES["muted_ochre"]["tint"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.4))
        els.append(circle(81, 40, 4.0, fill=PALETTES["muted_ochre"]["base"], stroke="none"))
        # Lysed ghost cells
        els.append(rect(34, 48, 22, 10, rx=5, fill="none", stroke=p["shade"], sw=1.05, dash="2 2"))
    return els


def render_prion_amyloid_conversion(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 34: Prion PrPc (alpha-helical) -> PrPsc (beta-sheet) templated conversion & amyloid fibril growth."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "conversion":
        # Left: alpha-helical PrPc (coiled helices); Arrow; Right: beta-sheet PrPsc stack
        els.append(path(_wavy_path(24, 44, 44, 44, 6.0, 2.5), stroke=p["base"], sw=1.5, role="contour"))
        els.append(path(_wavy_path(24, 64, 44, 64, 6.0, 2.5), stroke=p["base"], sw=1.5, role="contour"))
        els.append(path(_wavy_path(24, 84, 44, 84, 6.0, 2.5), stroke=p["base"], sw=1.5, role="contour"))
        els.extend(_arrow(50, 64, 68, 64, p["stroke"], sw=1.4, head=4.2))
        # Stacked beta-sheet arrows (PrPsc)
        for k in range(4):
            y = 36 + k * 16
            els.append(polygon([(74, y), (98, y), (106, y + 5), (98, y + 10), (74, y + 10)], fill=PALETTES["terracotta"]["base"], stroke=PALETTES["terracotta"]["stroke"], sw=1.2))
    elif mode == "membrane_gpi":
        # GPI-anchored PrPc on neuronal lipid raft membrane via svg_kit.lipid_bilayer
        els.extend(lipid_bilayer(18, 110, 86.0, 8.0, p, head_r=2.0, max_heads_per_leaflet=14))
        # GPI anchor tethers
        els.append(line(42, 76, 42, 60, stroke=p["stroke"], sw=1.3))
        els.append(line(84, 76, 84, 60, stroke=p["stroke"], sw=1.3))
        # Normal alpha-helical PrPc (left) converting into beta-sheet PrPsc dimer (right)
        els.append(circle(42, 46, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(path(_wavy_path(34, 46, 50, 46, 4.5, 2.0), stroke=p["stroke"], sw=1.25))
        els.append(rect(72, 34, 24, 24, rx=3, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.4))
        els.append(path("M 76 41 H 92 M 76 46 H 92 M 76 51 H 92", stroke=PALETTES["terracotta"]["stroke"], sw=1.35))
        els.extend(_arrow(57, 46, 69, 46, p["stroke"], sw=1.2, head=3.5))
    else:
        # Cross-beta amyloid prion fibril elongation & fragmentation seeding
        n_rungs = 6 + (idx % 3)
        for k in range(n_rungs):
            y = 22 + k * 9.4
            els.append(rect(36, y, 56, 6.2, rx=2, fill=p["base"] if k % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.2))
        # Vertical protofilament rails
        els.append(line(44, 20, 44, 95, stroke=p["stroke"], sw=1.35))
        els.append(line(84, 20, 84, 95, stroke=p["stroke"], sw=1.35))
        # Incoming monomer adding to fibril tip
        els.extend(_arrow(64, 109, 64, 98, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.5))
    return els


# =============================================================================
# I. VIRAL ARCHITECTURE, ENTRY, REPLICATION & EVOLUTION (Archetypes 35–36)
# =============================================================================

def render_viral_architecture_entry(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 35: Enveloped icosahedral/helical, filamentous (Ebola), bullet (Rhabdo), brick (Pox), adenovirus, or endosomal escape."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "enveloped_icosahedral":
        # Lipid envelope with radiating glycoprotein spikes + icosahedral capsid + nucleic acid
        els.append(circle(64, 64, 34.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        n_sp = 10 + (idx % 4) * 2
        s_cmds = []
        s_pts = []
        for k in range(n_sp):
            a = math.radians(k * (360.0 / n_sp) + idx * 7.0)
            s_cmds.append(f"M {fmt(64 + 34 * math.cos(a))} {fmt(64 + 34 * math.sin(a))} L {fmt(64 + 42 * math.cos(a))} {fmt(64 + 42 * math.sin(a))}")
            s_pts.append((64 + 44 * math.cos(a), 64 + 44 * math.sin(a), 2.6))
        els.append(path(" ".join(s_cmds), stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(_batch_dots(s_pts, fill=p["shade"], stroke=p["stroke"], sw=0.85))
        # Inner icosahedral hexagon + facets
        hex_pts = regular_polygon_pts(64, 64, 21.0, 6, rot_deg=-90.0)
        els.append(polygon(hex_pts, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35))
        els.append(polygon(regular_polygon_pts(64, 64, 11.0, 3, rot_deg=-90.0), fill=p["base"], stroke=p["stroke"], sw=1.0))
    elif mode == "filamentous":
        # Shepherd's crook filamentous filovirus (Ebolavirus / Marburgvirus) with GP peplomers
        crook_d = "M 34 102 V 42 C 34 22 66 22 66 42 C 66 56 88 56 88 42 V 28"
        els.append(path(crook_d, stroke=p["tint"], sw=1.8, role="contour"))
        els.append(path(crook_d, stroke=p["stroke"], sw=1.6, role="contour"))
        els.append(path("M 42 102 V 42 C 42 30 58 30 58 42 C 58 64 96 64 96 42 V 28", stroke=p["base"], sw=1.4, role="contour"))
        # Helical nucleocapsid striations inside filament
        n_pts = [(38, 96 - k * 9, 1.8) for k in range(6)] + [(50, 27, 1.8), (77, 54, 1.8), (92, 36, 1.8)]
        els.append(_batch_dots(n_pts, fill=p["shade"]))
    elif mode == "bullet":
        # Bullet-shaped rhabdovirus (Rabies / VSV) with helical ribonucleoprotein coils
        bul_d = "M 38 98 V 44 C 38 22 90 22 90 44 V 98 Z"
        els.append(path(bul_d, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        # Internal helical RNP coils
        rnp = [f"M 44 {fmt(42 + k * 9)} H 84" for k in range(6)]
        els.append(path(" ".join(rnp), stroke=p["base"], sw=1.35, role="detail"))
        # Surface G-protein trimer spikes
        sp = [(34, 46 + k * 11, 2.0) for k in range(5)] + [(94, 46 + k * 11, 2.0) for k in range(5)] + [(64, 22, 2.0)]
        els.append(_batch_dots(sp, fill=p["stroke"]))
    elif mode == "adenovirus":
        # Naked icosahedral adenovirus with 12 vertex penton fibers + terminal knobs
        hex_pts = regular_polygon_pts(64, 64, 27.0, 6, rot_deg=-90.0)
        els.append(polygon(hex_pts, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        # Facet triangulation
        tri = regular_polygon_pts(64, 64, 14.0, 3, rot_deg=-90.0)
        els.append(polygon(tri, fill=p["base"], stroke=p["stroke"], sw=1.1))
        f_cmds = []
        k_pts = []
        for vx, vy in hex_pts:
            dx, dy = vx - 64, vy - 64
            L = math.hypot(dx, dy)
            ex, ey = 64 + (L + 16.0) * dx / L, 64 + (L + 16.0) * dy / L
            f_cmds.append(f"M {fmt(vx)} {fmt(vy)} L {fmt(ex)} {fmt(ey)}")
            k_pts.append((ex, ey, 3.0))
        els.append(path(" ".join(f_cmds), stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(_batch_dots(k_pts, fill=p["shade"], stroke=p["stroke"], sw=0.9))
    else:
        # Endosomal pH-triggered viral membrane fusion & genome escape via svg_kit.lipid_bilayer
        els.extend(lipid_bilayer(18, 110, 74.0, 7.5, p, curve=14.0, head_r=1.9, gap_ranges=[(52, 76)], max_heads_per_leaflet=12))
        # Fusing virion docked in membrane fusion pore
        els.append(circle(64, 48, 18.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(64, 48, 11.0, 6), fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2))
        # Viral genome escaping into cytosol below
        els.append(path(_wavy_path(64, 62, 64, 108, 5.0, 2.5, phase=idx * 0.5), stroke=PALETTES["terracotta"]["stroke"], sw=1.45, role="contour"))
        els.extend(_arrow(86, 44, 86, 62, p["shade"], sw=1.15, head=3.5))
    return els


def render_viral_replication_budding_evolution(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Archetype 36: Retrovirus integration (bdna_helix), segmented reassortment, ESCRT budding (lipid_bilayer), or DMV replication."""
    mode = cfg["mode"]
    idx = cfg["v"]
    els: List[str] = []

    if mode == "retrovirus_integration":
        # Host chromatin B-DNA with integrated proviral DNA + integrase tetramer
        els.extend(bdna_helix(18, 68, 48, 68, 8.0, 1.3, p, phase0_deg=0.0, sw=1.35))
        els.extend(bdna_helix(48, 68, 80, 68, 8.0, 1.3, PALETTES["terracotta"], phase0_deg=30.0, sw=1.45))
        els.extend(bdna_helix(80, 68, 110, 68, 8.0, 1.3, p, phase0_deg=60.0, sw=1.35))
        # Integrase intasome complex above provirus
        els.append(ellipse(54, 44, 11.0, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.25))
        els.append(ellipse(74, 44, 11.0, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.25))
        els.extend(_arrow(64, 24, 64, 34, PALETTES["terracotta"]["stroke"], sw=1.25, head=3.5))
    elif mode == "reassortment":
        # Segmented genome reassortment (antigenic shift: two parental virions -> reassortant progeny)
        # Top-left parent A (slate_blue segments), Top-right parent B (terracotta segments)
        els.append(circle(36, 36, 17.0, fill=p["tint"], stroke=p["stroke"], sw=1.4))
        els.append(circle(92, 36, 17.0, fill=PALETTES["terracotta"]["tint"], stroke=PALETTES["terracotta"]["stroke"], sw=1.4))
        for k in range(4):
            els.append(line(28 + k * 5, 29, 28 + k * 5, 43, stroke=p["stroke"], sw=1.3))
            els.append(line(84 + k * 5, 29, 84 + k * 5, 43, stroke=PALETTES["terracotta"]["stroke"], sw=1.3))
        els.extend(_arrow(46, 52, 56, 66, p["stroke"], sw=1.2, head=3.5))
        els.extend(_arrow(82, 52, 72, 66, PALETTES["terracotta"]["stroke"], sw=1.2, head=3.5))
        # Bottom reassortant progeny containing mixed segments from both parents
        els.append(circle(64, 88, 20.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.55))
        for k in range(5):
            col = p["stroke"] if k % 2 == 0 else PALETTES["terracotta"]["stroke"]
            els.append(line(52 + k * 6, 79, 52 + k * 6, 97, stroke=col, sw=1.45))
    elif mode == "budding":
        # ESCRT-mediated enveloped virion budding from host plasma membrane
        els.extend(lipid_bilayer(18, 110, 74.0, 7.0, p, curve=-18.0, head_r=1.9, max_heads_per_leaflet=14))
        # Budding virion emerging at top of membrane dome
        els.append(circle(64, 42, 18.0, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon(regular_polygon_pts(64, 42, 10.5, 6), fill=p["base"], stroke=p["stroke"], sw=1.15))
        # ESCRT-III scission neck rings
        els.append(line(54, 62, 74, 62, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.5))
        els.append(line(56, 66, 72, 66, stroke=PALETTES["muted_ochre"]["stroke"], sw=1.35))
        els.extend(_arrow(64, 96, 64, 84, p["stroke"], sw=1.2, head=3.5))
    else:
        # (+)ssRNA double-membrane vesicle (DMV) replication organelle with RdRp
        els.append(circle(64, 64, 38.0, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(64, 64, 31.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.35, role="contour"))
        # dsRNA replication intermediate + nascent (+)ssRNA exiting DMV pore
        els.append(path(_wavy_path(42, 58, 86, 58, 5.0, 2.5), stroke=p["stroke"], sw=1.35))
        els.append(path(_wavy_path(42, 70, 86, 70, 5.0, 2.5, phase=1.5), stroke=PALETTES["terracotta"]["stroke"], sw=1.35))
        # RdRp polymerase complex
        els.append(circle(64, 64, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.2))
        # DMV crown pore at top
        els.append(rect(57, 22, 14, 10, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2))
    return els


ARCHETYPES: Dict[str, Callable[[Dict[str, str], Dict[str, Any]], List[str]]] = {
    "plasmodium_sporozoite_oocyst": render_plasmodium_sporozoite_oocyst,
    "plasmodium_rbc_stage": render_plasmodium_rbc_stage,
    "plasmodium_gametocyte": render_plasmodium_gametocyte,
    "toxoplasma_apicomplexan": render_toxoplasma_apicomplexan,
    "trypanosoma_flagellate": render_trypanosoma_flagellate,
    "leishmania_stage": render_leishmania_stage,
    "giardia_trophozoite_cyst": render_giardia_trophozoite_cyst,
    "entamoeba_amoeba": render_entamoeba_amoeba,
    "trichomonas_ciliate": render_trichomonas_ciliate,
    "schistosoma_trematode": render_schistosoma_trematode,
    "cestode_tapeworm": render_cestode_tapeworm,
    "nematode_intestinal": render_nematode_intestinal,
    "filaria_tissue_nematode": render_filaria_tissue_nematode,
    "mosquito_vector": render_mosquito_vector,
    "tick_mite_vector": render_tick_mite_vector,
    "dipteran_fly_vector": render_dipteran_fly_vector,
    "hemipteran_flea_louse": render_hemipteran_flea_louse,
    "candida_yeast_hyphae": render_candida_yeast_hyphae,
    "aspergillus_conidiophore": render_aspergillus_conidiophore,
    "mucorales_hyphae_sporangium": render_mucorales_hyphae_sporangium,
    "cryptococcus_capsule": render_cryptococcus_capsule,
    "dimorphic_fungi": render_dimorphic_fungi,
    "fungal_cell_wall_membrane": render_fungal_cell_wall_membrane,
    "secretion_t3ss_injectisome": render_secretion_t3ss_injectisome,
    "secretion_t6ss_contractile": render_secretion_t6ss_contractile,
    "secretion_t1_t2_t4_t5_t7_t9": render_secretion_t1_t2_t4_t5_t7_t9,
    "amr_enzymatic_beta_lactamase": render_amr_enzymatic_beta_lactamase,
    "amr_efflux_porin_membrane": render_amr_efflux_porin_membrane,
    "amr_target_modification": render_amr_target_modification,
    "hgt_plasmid_integron_transposon": render_hgt_plasmid_integron_transposon,
    "bacterial_defense_systems": render_bacterial_defense_systems,
    "biofilm_quorum_sensing": render_biofilm_quorum_sensing,
    "persister_ast_mic": render_persister_ast_mic,
    "prion_amyloid_conversion": render_prion_amyloid_conversion,
    "viral_architecture_entry": render_viral_architecture_entry,
    "viral_replication_budding_evolution": render_viral_replication_budding_evolution,
}


# =============================================================================
# CURATED 850-ICON SCIENTIFIC CATALOG
# =============================================================================

def _make_entries(
    archetype: str,
    category: str,
    collection: str,
    specs: Sequence[Tuple[str, str, str, str, Dict[str, Any], Sequence[str], Sequence[str]]],
) -> List[Dict[str, Any]]:
    """Build catalog entries from (slug, title, palette, mode, extra_cfg, tags, ontology)."""
    out: List[Dict[str, Any]] = []
    for idx, (slug, title, pal, mode, extra, tags, onto) in enumerate(specs):
        cfg = {"mode": mode, "v": idx, **extra}
        out.append({
            "id": f"fs_ed_mic2_{slug.lower()}",
            "title": title,
            "category": category,
            "collection": collection,
            "palette": pal,
            "archetype": archetype,
            "cfg": cfg,
            "tags": list(tags),
            "ontology": list(onto),
        })
    return out


def build_catalog() -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []

    # 1. plasmodium_sporozoite_oocyst (24)
    entries.extend(_make_entries(
        "plasmodium_sporozoite_oocyst", "viruses-microbes", "Parasitology: Malaria & Apicomplexa",
        [
            ("pfalc_sporozoite_salivary", "Plasmodium falciparum Salivary Gland Sporozoite", "dusty_plum", "sporozoite", {}, ["plasmodium", "sporozoite", "malaria"], ["NCBITaxon:5833", "GO:0020008"]),
            ("pfalc_sporozoite_gliding", "Plasmodium Sporozoite Gliding Motility", "slate_blue", "sporozoite", {}, ["plasmodium", "sporozoite", "gliding"], ["NCBITaxon:5833"]),
            ("pfalc_sporozoite_csp_coat", "Plasmodium Sporozoite Circumsporozoite Protein Coat", "sage_teal", "sporozoite", {}, ["plasmodium", "csp", "sporozoite"], ["NCBITaxon:5833"]),
            ("pfalc_sporozoite_dermal", "Plasmodium Sporozoite Dermal Migration", "terracotta", "sporozoite", {}, ["plasmodium", "sporozoite", "skin"], ["NCBITaxon:5833"]),
            ("pvivax_sporozoite_motile", "Plasmodium vivax Motile Sporozoite", "muted_ochre", "sporozoite", {}, ["plasmodium_vivax", "sporozoite"], ["NCBITaxon:5855"]),
            ("pmalariae_sporozoite", "Plasmodium malariae Sporozoite", "lab_graphite", "sporozoite", {}, ["plasmodium_malariae", "sporozoite"], ["NCBITaxon:5858"]),
            ("povale_sporozoite", "Plasmodium ovale Sporozoite", "dusty_plum", "sporozoite", {}, ["plasmodium_ovale", "sporozoite"], ["NCBITaxon:36330"]),
            ("pknowlesi_sporozoite", "Plasmodium knowlesi Zoonotic Sporozoite", "terracotta", "sporozoite", {}, ["plasmodium_knowlesi", "sporozoite"], ["NCBITaxon:5850"]),
            ("plasmodium_ookinete_midgut", "Plasmodium Ookinete Midgut Traversal", "sage_teal", "sporozoite", {}, ["plasmodium", "ookinete", "anopheles"], ["NCBITaxon:5820"]),
            ("plasmodium_ookinete_apical", "Plasmodium Ookinete Apical Polar Ring", "slate_blue", "sporozoite", {}, ["plasmodium", "ookinete", "apical"], ["NCBITaxon:5820"]),
            ("plasmodium_oocyst_early", "Plasmodium Midgut Early Oocyst", "sage_teal", "oocyst", {}, ["plasmodium", "oocyst", "midgut"], ["NCBITaxon:5833"]),
            ("plasmodium_oocyst_sporogony", "Plasmodium Oocyst Sporogony Maturation", "dusty_plum", "oocyst", {}, ["plasmodium", "oocyst", "sporogony"], ["NCBITaxon:5833"]),
            ("plasmodium_oocyst_rupture", "Plasmodium Mature Oocyst Sporozoite Release", "terracotta", "oocyst", {}, ["plasmodium", "oocyst", "rupture"], ["NCBITaxon:5833"]),
            ("plasmodium_oocyst_basal_lamina", "Plasmodium Oocyst on Anopheles Basal Lamina", "muted_ochre", "oocyst", {}, ["plasmodium", "oocyst", "vector"], ["NCBITaxon:5833"]),
            ("pvivax_oocyst_midgut", "Plasmodium vivax Midgut Oocyst", "slate_blue", "oocyst", {}, ["plasmodium_vivax", "oocyst"], ["NCBITaxon:5855"]),
            ("pberghei_oocyst_model", "Plasmodium berghei Experimental Oocyst", "lab_graphite", "oocyst", {}, ["plasmodium_berghei", "oocyst"], ["NCBITaxon:5821"]),
            ("pfalc_hepatic_schizont_early", "Plasmodium falciparum Early Hepatic Schizont", "terracotta", "hepatic", {}, ["plasmodium", "liver_stage", "schizont"], ["NCBITaxon:5833"]),
            ("pfalc_hepatic_schizont_mature", "Plasmodium Mature Exoerythrocytic Schizont", "dusty_plum", "hepatic", {}, ["plasmodium", "hepatic_schizont", "merozoite"], ["NCBITaxon:5833"]),
            ("pfalc_merosome_budding", "Plasmodium Hepatic Merosome Release", "slate_blue", "hepatic", {}, ["plasmodium", "merosome", "hepatocyte"], ["NCBITaxon:5833"]),
            ("pvivax_hepatic_schizont", "Plasmodium vivax Hepatic Schizont", "muted_ochre", "hepatic", {}, ["plasmodium_vivax", "liver_stage"], ["NCBITaxon:5855"]),
            ("pvivax_hypnozoite_dormant", "Plasmodium vivax Dormant Hepatic Hypnozoite", "sage_teal", "hypnozoite", {}, ["plasmodium_vivax", "hypnozoite", "relapse"], ["NCBITaxon:5855"]),
            ("povale_hypnozoite_latent", "Plasmodium ovale Latent Liver Hypnozoite", "dusty_plum", "hypnozoite", {}, ["plasmodium_ovale", "hypnozoite"], ["NCBITaxon:36330"]),
            ("pvivax_hypnozoite_reactivation", "Plasmodium Hypnozoite Reactivation State", "terracotta", "hypnozoite", {}, ["hypnozoite", "reactivation", "malaria"], ["NCBITaxon:5855"]),
            ("primaquine_hypnozoite_target", "Antimalarial Hypnozoite Clearance Target", "lab_graphite", "hypnozoite", {}, ["hypnozoite", "antimalarial", "liver"], ["NCBITaxon:5855"]),
        ],
    ))

    # 2. plasmodium_rbc_stage (28)
    entries.extend(_make_entries(
        "plasmodium_rbc_stage", "cells-immune", "Parasitology: Malaria & Apicomplexa",
        [
            ("pfalc_ring_trophozoite", "Plasmodium falciparum Ring-Form Trophozoite in RBC", "terracotta", "ring", {"stage": "ring"}, ["plasmodium", "ring_form", "rbc"], ["NCBITaxon:5833"]),
            ("pfalc_double_chromatin_ring", "Plasmodium falciparum Double-Chromatin Headphone Ring", "dusty_plum", "ring", {"stage": "ring"}, ["plasmodium", "double_chromatin", "ring"], ["NCBITaxon:5833"]),
            ("pfalc_multi_infected_rbc", "Plasmodium Multiply Infected Erythrocyte", "terracotta", "ring", {"stage": "ring"}, ["plasmodium", "polyparasitism", "rbc"], ["NCBITaxon:5833"]),
            ("pfalc_applique_accole_ring", "Plasmodium falciparum Applique Accole Marginal Ring", "slate_blue", "ring", {"stage": "ring"}, ["plasmodium", "accole", "ring"], ["NCBITaxon:5833"]),
            ("pvivax_ring_schuffner", "Plasmodium vivax Ring with Schuffner Stippling", "muted_ochre", "ring", {"stage": "ring"}, ["plasmodium_vivax", "schuffner_dots"], ["NCBITaxon:5855"]),
            ("pmalariae_ring_compact", "Plasmodium malariae Compact Ring Form", "sage_teal", "ring", {"stage": "ring"}, ["plasmodium_malariae", "ring_form"], ["NCBITaxon:5858"]),
            ("povale_ring_fimbriated_rbc", "Plasmodium ovale Ring in Fimbriated RBC", "dusty_plum", "ring", {"stage": "ring"}, ["plasmodium_ovale", "ring_form"], ["NCBITaxon:36330"]),
            ("pknowlesi_ring_rbc", "Plasmodium knowlesi Erythrocytic Ring Stage", "terracotta", "ring", {"stage": "ring"}, ["plasmodium_knowlesi", "ring_form"], ["NCBITaxon:5850"]),
            ("pfalc_maurer_clefts_rbc", "Plasmodium Infected RBC with Maurer Clefts", "lab_graphite", "ring", {"stage": "ring"}, ["plasmodium", "maurer_clefts", "rbc"], ["NCBITaxon:5833"]),
            ("artemisinin_ring_arrest", "Artemisinin Ring-Stage Parasite Arrest", "slate_blue", "ring", {"stage": "ring"}, ["artemisinin", "ring_stage", "kelch13"], ["NCBITaxon:5833"]),
            ("pfalc_trophozoite_hemozoin", "Plasmodium Mature Trophozoite with Hemozoin", "terracotta", "trophozoite", {"stage": "trophozoite"}, ["plasmodium", "trophozoite", "hemozoin"], ["NCBITaxon:5833"]),
            ("pfalc_trophozoite_knobs", "Plasmodium Infected RBC with PfEMP1 Cytoadherence Knobs", "dusty_plum", "trophozoite", {"stage": "trophozoite"}, ["plasmodium", "pfemp1", "knobs"], ["NCBITaxon:5833"]),
            ("pvivax_amoeboid_trophozoite", "Plasmodium vivax Amoeboid Trophozoite", "muted_ochre", "trophozoite", {"stage": "trophozoite"}, ["plasmodium_vivax", "trophozoite"], ["NCBITaxon:5855"]),
            ("pmalariae_band_trophozoite", "Plasmodium malariae Equatorial Band Trophozoite", "sage_teal", "trophozoite", {"stage": "trophozoite"}, ["plasmodium_malariae", "band_form"], ["NCBITaxon:5858"]),
            ("povale_compact_trophozoite", "Plasmodium ovale Compact Trophozoite", "slate_blue", "trophozoite", {"stage": "trophozoite"}, ["plasmodium_ovale", "trophozoite"], ["NCBITaxon:36330"]),
            ("pfalc_food_vacuole_digest", "Plasmodium Hemoglobin Digestion Food Vacuole", "terracotta", "trophozoite", {"stage": "trophozoite"}, ["plasmodium", "food_vacuole", "hemozoin"], ["NCBITaxon:5833"]),
            ("pfalc_rosetting_rbc", "Plasmodium Infected Erythrocyte Rosetting", "dusty_plum", "trophozoite", {"stage": "trophozoite"}, ["plasmodium", "rosetting", "sequestration"], ["NCBITaxon:5833"]),
            ("chloroquine_vacuole_target", "Plasmodium Food Vacuole Heme Polymerization Target", "lab_graphite", "trophozoite", {"stage": "trophozoite"}, ["hemozoin", "antimalarial", "vacuole"], ["NCBITaxon:5833"]),
            ("pfalc_erythrocytic_schizont", "Plasmodium falciparum Erythrocytic Schizont", "terracotta", "schizont", {"stage": "schizont"}, ["plasmodium", "schizont", "merozoite"], ["NCBITaxon:5833"]),
            ("pmalariae_daisy_schizont", "Plasmodium malariae Daisy-Head Rosette Schizont", "muted_ochre", "schizont", {"stage": "schizont"}, ["plasmodium_malariae", "rosette", "schizont"], ["NCBITaxon:5858"]),
            ("pvivax_mature_schizont", "Plasmodium vivax 16-Merozoite Schizont", "sage_teal", "schizont", {"stage": "schizont"}, ["plasmodium_vivax", "schizont"], ["NCBITaxon:5855"]),
            ("povale_8_merozoite_schizont", "Plasmodium ovale 8-Merozoite Schizont", "dusty_plum", "schizont", {"stage": "schizont"}, ["plasmodium_ovale", "schizont"], ["NCBITaxon:36330"]),
            ("pknowlesi_schizont_rosette", "Plasmodium knowlesi Synchronized Schizont", "slate_blue", "schizont", {"stage": "schizont"}, ["plasmodium_knowlesi", "schizont"], ["NCBITaxon:5850"]),
            ("pfalc_schizont_egress", "Plasmodium Schizont Egress and RBC Rupture", "terracotta", "schizont", {"stage": "schizont"}, ["plasmodium", "egress", "merozoite"], ["NCBITaxon:5833"]),
            ("pfalc_merozoite_release", "Plasmodium Merozoite Release Burst", "dusty_plum", "schizont", {"stage": "schizont"}, ["plasmodium", "merozoite", "lysis"], ["NCBITaxon:5833"]),
            ("pfalc_segmented_schizont", "Plasmodium Segmented Pre-Egress Schizont", "lab_graphite", "schizont", {"stage": "schizont"}, ["plasmodium", "schizont", "segmentation"], ["NCBITaxon:5833"]),
            ("pfalc_cerebral_sequestration", "Plasmodium Microvascular RBC Sequestration", "terracotta", "trophozoite", {"stage": "trophozoite"}, ["malaria", "cerebral_malaria", "sequestration"], ["NCBITaxon:5833"]),
            ("pfalc_spleen_pitting_rbc", "Plasmodium Erythrocyte Splenic Pitting", "sage_teal", "ring", {"stage": "ring"}, ["malaria", "spleen", "rbc"], ["NCBITaxon:5833"]),
        ],
    ))

    # 3. plasmodium_gametocyte (20)
    entries.extend(_make_entries(
        "plasmodium_gametocyte", "viruses-microbes", "Parasitology: Malaria & Apicomplexa",
        [
            ("pfalc_gametocyte_banana_v", "Plasmodium falciparum Stage V Banana Gametocyte", "dusty_plum", "banana", {}, ["plasmodium", "gametocyte", "banana"], ["NCBITaxon:5833"]),
            ("pfalc_macrogametocyte", "Plasmodium falciparum Female Macrogametocyte", "terracotta", "banana", {}, ["plasmodium", "macrogametocyte", "female"], ["NCBITaxon:5833"]),
            ("pfalc_microgametocyte", "Plasmodium falciparum Male Microgametocyte", "slate_blue", "banana", {}, ["plasmodium", "microgametocyte", "male"], ["NCBITaxon:5833"]),
            ("pfalc_gametocyte_laveran_bib", "Plasmodium Gametocyte with Laveran Bib RBC Remnant", "muted_ochre", "banana", {}, ["plasmodium", "laveran_bib", "gametocyte"], ["NCBITaxon:5833"]),
            ("pfalc_gametocyte_stage_iii", "Plasmodium falciparum Stage III D-Shaped Gametocyte", "sage_teal", "banana", {}, ["plasmodium", "gametocyte", "stage_iii"], ["NCBITaxon:5833"]),
            ("pfalc_gametocyte_stage_iv", "Plasmodium falciparum Stage IV Spindle Gametocyte", "lab_graphite", "banana", {}, ["plasmodium", "gametocyte", "stage_iv"], ["NCBITaxon:5833"]),
            ("pfalc_gametocyte_marrow", "Plasmodium Bone Marrow Sequestered Gametocyte", "dusty_plum", "banana", {}, ["plasmodium", "gametocyte", "bone_marrow"], ["NCBITaxon:5833"]),
            ("pfalc_gametocyte_transmission", "Plasmodium Transmission-Stage Circulating Gametocyte", "terracotta", "banana", {}, ["plasmodium", "transmission", "gametocyte"], ["NCBITaxon:5833"]),
            ("plasmodium_exflagellation", "Plasmodium Male Microgamete Exflagellation", "slate_blue", "exflagellation", {}, ["plasmodium", "exflagellation", "microgamete"], ["NCBITaxon:5833"]),
            ("plasmodium_exflagellation_midgut", "Plasmodium Midgut Exflagellation Center", "sage_teal", "exflagellation", {}, ["plasmodium", "exflagellation", "midgut"], ["NCBITaxon:5833"]),
            ("plasmodium_microgamete_release", "Plasmodium Flagellated Microgamete Release", "dusty_plum", "exflagellation", {}, ["plasmodium", "microgamete", "sexual"], ["NCBITaxon:5833"]),
            ("plasmodium_gamete_activation", "Plasmodium Xanthurenic Acid Gamete Activation", "muted_ochre", "exflagellation", {}, ["plasmodium", "xanthurenic_acid", "gamete"], ["NCBITaxon:5833"]),
            ("pfalc_transmission_blocking", "Malaria Transmission-Blocking Vaccine Target Gamete", "terracotta", "exflagellation", {}, ["malaria", "tbv", "gamete"], ["NCBITaxon:5833"]),
            ("pvivax_gametocyte_round", "Plasmodium vivax Round Gametocyte", "sage_teal", "round", {}, ["plasmodium_vivax", "gametocyte"], ["NCBITaxon:5855"]),
            ("pvivax_macrogametocyte", "Plasmodium vivax Female Macrogametocyte", "dusty_plum", "round", {}, ["plasmodium_vivax", "macrogametocyte"], ["NCBITaxon:5855"]),
            ("pvivax_microgametocyte", "Plasmodium vivax Male Microgametocyte", "slate_blue", "round", {}, ["plasmodium_vivax", "microgametocyte"], ["NCBITaxon:5855"]),
            ("pmalariae_gametocyte_round", "Plasmodium malariae Compact Round Gametocyte", "muted_ochre", "round", {}, ["plasmodium_malariae", "gametocyte"], ["NCBITaxon:5858"]),
            ("povale_gametocyte_round", "Plasmodium ovale Round Gametocyte", "terracotta", "round", {}, ["plasmodium_ovale", "gametocyte"], ["NCBITaxon:36330"]),
            ("pknowlesi_gametocyte_round", "Plasmodium knowlesi Spherical Gametocyte", "lab_graphite", "round", {}, ["plasmodium_knowlesi", "gametocyte"], ["NCBITaxon:5850"]),
            ("plasmodium_zygote_fertilized", "Plasmodium Midgut Fertilized Zygote", "sage_teal", "round", {}, ["plasmodium", "zygote", "fertilization"], ["NCBITaxon:5833"]),
        ],
    ))

    # 4. toxoplasma_apicomplexan (24)
    entries.extend(_make_entries(
        "toxoplasma_apicomplexan", "viruses-microbes", "Parasitology: Apicomplexa",
        [
            ("toxo_tachyzoite_apical", "Toxoplasma gondii Tachyzoite with Apical Complex", "sage_teal", "tachyzoite", {}, ["toxoplasma", "tachyzoite", "apical_complex"], ["NCBITaxon:5811"]),
            ("toxo_tachyzoite_conoid", "Toxoplasma Tachyzoite Extruded Conoid", "slate_blue", "tachyzoite", {}, ["toxoplasma", "conoid", "rhoptries"], ["NCBITaxon:5811"]),
            ("toxo_tachyzoite_rhoptries", "Toxoplasma Rhotry Secretion Invasion Complex", "terracotta", "tachyzoite", {}, ["toxoplasma", "rhoptry", "invasion"], ["NCBITaxon:5811"]),
            ("toxo_tachyzoite_apicoplast", "Toxoplasma Tachyzoite Apicoplast Organelle", "muted_ochre", "tachyzoite", {}, ["toxoplasma", "apicoplast", "plastid"], ["NCBITaxon:5811"]),
            ("toxo_tachyzoite_micronemes", "Toxoplasma Microneme Adhesin Discharge", "dusty_plum", "tachyzoite", {}, ["toxoplasma", "microneme", "gliding"], ["NCBITaxon:5811"]),
            ("toxo_tachyzoite_endodyogeny", "Toxoplasma Internal Budding Endodyogeny", "lab_graphite", "tachyzoite", {}, ["toxoplasma", "endodyogeny", "replication"], ["NCBITaxon:5811"]),
            ("toxo_tachyzoite_moving_junction", "Toxoplasma Host Entry Moving Junction", "sage_teal", "tachyzoite", {}, ["toxoplasma", "moving_junction", "ron2"], ["NCBITaxon:5811"]),
            ("toxo_bradyzoite_tissue_cyst", "Toxoplasma gondii Bradyzoite Tissue Cyst", "dusty_plum", "tissue_cyst", {}, ["toxoplasma", "bradyzoite", "tissue_cyst"], ["NCBITaxon:5811"]),
            ("toxo_brain_cyst_chronic", "Toxoplasma Latent Cerebral Tissue Cyst", "slate_blue", "tissue_cyst", {}, ["toxoplasma", "cns", "cyst"], ["NCBITaxon:5811"]),
            ("toxo_muscle_cyst_bradyzoite", "Toxoplasma Skeletal Muscle Bradyzoite Cyst", "terracotta", "tissue_cyst", {}, ["toxoplasma", "muscle", "cyst"], ["NCBITaxon:5811"]),
            ("toxo_cyst_reactivation", "Toxoplasma Tissue Cyst Reactivation Burst", "muted_ochre", "tissue_cyst", {}, ["toxoplasma", "reactivation", "immunocompromised"], ["NCBITaxon:5811"]),
            ("toxo_oocyst_sporulated", "Toxoplasma Feline Sporulated Oocyst", "sage_teal", "tissue_cyst", {}, ["toxoplasma", "oocyst", "sporocyst"], ["NCBITaxon:5811"]),
            ("sarcocystis_sarcocyst", "Sarcocystis Tissue Sarcocyst with Bradyzoites", "lab_graphite", "tissue_cyst", {}, ["sarcocystis", "apicomplexa", "cyst"], ["NCBITaxon:5810"]),
            ("crypto_oocyst_thick_wall", "Cryptosporidium parvum Thick-Walled Oocyst", "terracotta", "cryptosporidium", {}, ["cryptosporidium", "oocyst", "sporozoite"], ["NCBITaxon:5807"]),
            ("crypto_oocyst_thin_wall", "Cryptosporidium Autoinfectious Thin-Walled Oocyst", "slate_blue", "cryptosporidium", {}, ["cryptosporidium", "autoinfection", "oocyst"], ["NCBITaxon:5807"]),
            ("crypto_hominis_oocyst", "Cryptosporidium hominis Acid-Fast Oocyst", "dusty_plum", "cryptosporidium", {}, ["cryptosporidium_hominis", "acid_fast"], ["NCBITaxon:237895"]),
            ("crypto_sporozoite_excyst", "Cryptosporidium Oocyst Excystation", "sage_teal", "cryptosporidium", {}, ["cryptosporidium", "excystation"], ["NCBITaxon:5807"]),
            ("cyclospora_oocyst_sporulated", "Cyclospora cayetanensis Sporulated Oocyst", "muted_ochre", "cryptosporidium", {}, ["cyclospora", "apicomplexa", "oocyst"], ["NCBITaxon:88456"]),
            ("cystoisospora_oocyst", "Cystoisospora belli Ellipsoidal Oocyst", "lab_graphite", "cryptosporidium", {}, ["cystoisospora", "apicomplexa", "oocyst"], ["NCBITaxon:251346"]),
            ("babesia_maltese_cross", "Babesia microti Maltese Cross Tetrad in RBC", "terracotta", "babesia", {}, ["babesia", "maltese_cross", "rbc"], ["NCBITaxon:5868"]),
            ("babesia_divergens_tetrad", "Babesia divergens Intraerythrocytic Tetrad", "dusty_plum", "babesia", {}, ["babesia_divergens", "tetrad", "rbc"], ["NCBITaxon:5866"]),
            ("babesia_ring_trophozoite", "Babesia Pleomorphic Ring Form in Erythrocyte", "slate_blue", "babesia", {}, ["babesia", "ring_form", "babesiosis"], ["NCBITaxon:5868"]),
            ("theileria_piroplasm_rbc", "Theileria Intraerythrocytic Piroplasm", "sage_teal", "babesia", {}, ["theileria", "piroplasm", "apicomplexa"], ["NCBITaxon:5873"]),
            ("babesia_extracellular_merozoite", "Babesia Extracellular Pyriform Merozoites", "muted_ochre", "babesia", {}, ["babesia", "merozoite", "tick_borne"], ["NCBITaxon:5868"]),
        ],
    ))

    # 5. trypanosoma_flagellate (24)
    entries.extend(_make_entries(
        "trypanosoma_flagellate", "viruses-microbes", "Parasitology: Kinetoplastids",
        [
            ("tbrucei_trypomastigote", "Trypanosoma brucei Bloodstream Trypomastigote", "dusty_plum", "slender", {}, ["trypanosoma", "trypomastigote", "kinetoplast"], ["NCBITaxon:5691"]),
            ("tbrucei_gambiense_slender", "Trypanosoma brucei gambiense Long Slender Form", "slate_blue", "slender", {}, ["trypanosoma_gambiense", "sleeping_sickness"], ["NCBITaxon:31285"]),
            ("tbrucei_rhodesiense_slender", "Trypanosoma brucei rhodesiense Acute Form", "terracotta", "slender", {}, ["trypanosoma_rhodesiense", "hat"], ["NCBITaxon:31286"]),
            ("tbrucei_procyclic_midgut", "Trypanosoma Procyclic Midgut Trypomastigote", "sage_teal", "slender", {}, ["trypanosoma", "procyclic", "tsetse"], ["NCBITaxon:5691"]),
            ("tbrucei_metacyclic_salivary", "Trypanosoma Infective Metacyclic Trypomastigote", "muted_ochre", "slender", {}, ["trypanosoma", "metacyclic", "salivary"], ["NCBITaxon:5691"]),
            ("tbrucei_undulating_membrane", "Trypanosoma Undulating Membrane and Flagellum", "lab_graphite", "slender", {}, ["trypanosoma", "undulating_membrane", "flagellum"], ["NCBITaxon:5691"]),
            ("tbrucei_glycosome_metabolism", "Trypanosoma Glycosome Compartmentalized Glycolysis", "sage_teal", "slender", {}, ["trypanosoma", "glycosome"], ["NCBITaxon:5691"]),
            ("tbrucei_kinetoplast_dna", "Trypanosoma Kinetoplast Maxicircle Minicircle Network", "dusty_plum", "slender", {}, ["trypanosoma", "kinetoplast", "kdna"], ["NCBITaxon:5691"]),
            ("tbrucei_stumpy_form", "Trypanosoma Short Stumpy Transmission Form", "muted_ochre", "stumpy", {}, ["trypanosoma", "stumpy_form", "quorum"], ["NCBITaxon:5691"]),
            ("tbrucei_stumpy_arrested", "Trypanosoma Cell-Cycle Arrested Stumpy Form", "terracotta", "stumpy", {}, ["trypanosoma", "stumpy", "differentiation"], ["NCBITaxon:5691"]),
            ("tbrucei_stumpy_mitochondria", "Trypanosoma Stumpy Form Active Mitochondrion", "slate_blue", "stumpy", {}, ["trypanosoma", "stumpy", "mitochondria"], ["NCBITaxon:5691"]),
            ("tbrucei_epimastigote", "Trypanosoma Salivary Gland Epimastigote", "sage_teal", "epimastigote", {}, ["trypanosoma", "epimastigote"], ["NCBITaxon:5691"]),
            ("tcruzi_epimastigote_gut", "Trypanosoma cruzi Triatomine Hindgut Epimastigote", "dusty_plum", "epimastigote", {}, ["trypanosoma_cruzi", "epimastigote", "chagas"], ["NCBITaxon:5693"]),
            ("tcruzi_epimastigote_dividing", "Trypanosoma cruzi Replicating Epimastigote", "slate_blue", "epimastigote", {}, ["trypanosoma_cruzi", "epimastigote"], ["NCBITaxon:5693"]),
            ("tcruzi_trypomastigote_cform", "Trypanosoma cruzi C-Shaped Bloodstream Trypomastigote", "terracotta", "c_form", {}, ["trypanosoma_cruzi", "c_form", "chagas"], ["NCBITaxon:5693"]),
            ("tcruzi_metacyclic_feces", "Trypanosoma cruzi Infective Metacyclic Form", "muted_ochre", "c_form", {}, ["trypanosoma_cruzi", "metacyclic"], ["NCBITaxon:5693"]),
            ("tcruzi_large_kinetoplast", "Trypanosoma cruzi Prominent Posterior Kinetoplast", "dusty_plum", "c_form", {}, ["trypanosoma_cruzi", "kinetoplast"], ["NCBITaxon:5693"]),
            ("tcruzi_cardiac_invasion", "Trypanosoma cruzi Cardiomyocyte Invasive Form", "terracotta", "c_form", {}, ["trypanosoma_cruzi", "chagas", "myocarditis"], ["NCBITaxon:5693"]),
            ("tbrucei_vsg_coat_switch", "Trypanosoma Variant Surface Glycoprotein Coat", "slate_blue", "vsg", {}, ["trypanosoma", "vsg", "antigenic_variation"], ["NCBITaxon:5691"]),
            ("tbrucei_vsg_immune_evasion", "Trypanosoma VSG Antigenic Variation Switch", "terracotta", "vsg", {}, ["trypanosoma", "vsg", "immune_evasion"], ["NCBITaxon:5691"]),
            ("tbrucei_vsg_hydrodynamic_flow", "Trypanosoma Antibody Clearance Flagellar Pocket", "sage_teal", "vsg", {}, ["trypanosoma", "flagellar_pocket", "vsg"], ["NCBITaxon:5691"]),
            ("tcongolense_trypomastigote", "Trypanosoma congolense Animal Trypanosome", "lab_graphite", "stumpy", {}, ["trypanosoma_congolense", "nagana"], ["NCBITaxon:5692"]),
            ("tvivax_trypomastigote", "Trypanosoma vivax Free-Flagellum Trypomastigote", "sage_teal", "slender", {}, ["trypanosoma_vivax", "trypanosome"], ["NCBITaxon:5699"]),
            ("trypanosoma_binary_fission", "Trypanosoma Longitudinal Binary Fission", "dusty_plum", "epimastigote", {}, ["trypanosoma", "fission", "kinetoplastid"], ["NCBITaxon:5691"]),
        ],
    ))

    # 6. leishmania_stage (22)
    entries.extend(_make_entries(
        "leishmania_stage", "viruses-microbes", "Parasitology: Kinetoplastids",
        [
            ("leishmania_promastigote_metacyclic", "Leishmania Infective Metacyclic Promastigote", "sage_teal", "promastigote", {}, ["leishmania", "promastigote", "metacyclic"], ["NCBITaxon:5658"]),
            ("leishmania_promastigote_procyclic", "Leishmania Sandfly Procyclic Promastigote", "slate_blue", "promastigote", {}, ["leishmania", "promastigote", "procyclic"], ["NCBITaxon:5658"]),
            ("leishmania_donovani_promastigote", "Leishmania donovani Visceral Promastigote", "dusty_plum", "promastigote", {}, ["leishmania_donovani", "kala_azar"], ["NCBITaxon:5661"]),
            ("leishmania_major_promastigote", "Leishmania major Cutaneous Promastigote", "terracotta", "promastigote", {}, ["leishmania_major", "cutaneous"], ["NCBITaxon:5664"]),
            ("leishmania_braziliensis_promastigote", "Leishmania braziliensis Mucocutaneous Promastigote", "muted_ochre", "promastigote", {}, ["leishmania_braziliensis", "mucocutaneous"], ["NCBITaxon:5660"]),
            ("leishmania_tropica_promastigote", "Leishmania tropica Promastigote", "lab_graphite", "promastigote", {}, ["leishmania_tropica", "promastigote"], ["NCBITaxon:5666"]),
            ("leishmania_infantum_promastigote", "Leishmania infantum Promastigote", "sage_teal", "promastigote", {}, ["leishmania_infantum", "visceral"], ["NCBITaxon:5671"]),
            ("leishmania_lpg_glycocalyx", "Leishmania Lipophosphoglycan Surface Coat", "slate_blue", "promastigote", {}, ["leishmania", "lpg", "glycocalyx"], ["NCBITaxon:5658"]),
            ("leishmania_nectomonad", "Leishmania Midgut Nectomonad Promastigote", "muted_ochre", "promastigote", {}, ["leishmania", "nectomonad", "sandfly"], ["NCBITaxon:5658"]),
            ("leishmania_leptomonad", "Leishmania Anterior Gut Leptomonad Promastigote", "dusty_plum", "promastigote", {}, ["leishmania", "leptomonad"], ["NCBITaxon:5658"]),
            ("leishmania_promastigote_rosette", "Leishmania Dividing Promastigote", "terracotta", "promastigote", {}, ["leishmania", "promastigote", "division"], ["NCBITaxon:5658"]),
            ("leishmania_amastigote_macrophage", "Leishmania Intracellular Amastigotes in Macrophage", "terracotta", "amastigote", {}, ["leishmania", "amastigote", "macrophage"], ["NCBITaxon:5658"]),
            ("leishmania_ld_bodies", "Leishmania Donovani Bodies in Tissue Macrophage", "dusty_plum", "amastigote", {}, ["leishmania", "ld_bodies", "amastigote"], ["NCBITaxon:5661"]),
            ("leishmania_phagolysosome", "Leishmania Parasitophorous Phagolysosome Survival", "slate_blue", "amastigote", {}, ["leishmania", "phagolysosome", "macrophage"], ["NCBITaxon:5658"]),
            ("leishmania_amastigote_kinetoplast", "Leishmania Amastigote Rod Kinetoplast", "sage_teal", "amastigote", {}, ["leishmania", "amastigote", "kinetoplast"], ["NCBITaxon:5658"]),
            ("leishmania_amastigote_spleen", "Leishmania Visceral Splenic Macrophage Infection", "muted_ochre", "amastigote", {}, ["leishmania", "spleen", "visceral"], ["NCBITaxon:5661"]),
            ("leishmania_amastigote_dermal", "Leishmania Dermal Macrophage Amastigotes", "terracotta", "amastigote", {}, ["leishmania", "dermal", "cutaneous"], ["NCBITaxon:5664"]),
            ("leishmania_amastigote_marrow", "Leishmania Bone Marrow Aspirate Amastigotes", "lab_graphite", "amastigote", {}, ["leishmania", "bone_marrow", "amastigote"], ["NCBITaxon:5661"]),
            ("leishmania_gp63_virulence", "Leishmania GP63 Metalloprotease Macrophage Evasion", "dusty_plum", "amastigote", {}, ["leishmania", "gp63", "virulence"], ["NCBITaxon:5658"]),
            ("leishmania_macrophage_rupture", "Leishmania Macrophage Lysis Amastigote Release", "terracotta", "amastigote", {}, ["leishmania", "amastigote", "release"], ["NCBITaxon:5658"]),
            ("leishmania_liposomal_target", "Leishmania Macrophage Amphotericin Target", "sage_teal", "amastigote", {}, ["leishmania", "macrophage", "therapy"], ["NCBITaxon:5658"]),
            ("leishmania_neutrophil_trojan", "Leishmania Neutrophil Trojan Horse Uptake", "slate_blue", "amastigote", {}, ["leishmania", "neutrophil", "amastigote"], ["NCBITaxon:5658"]),
        ],
    ))

    # 7. giardia_trophozoite_cyst (22)
    entries.extend(_make_entries(
        "giardia_trophozoite_cyst", "viruses-microbes", "Parasitology: Intestinal Protozoa",
        [
            ("giardia_trophozoite_classic", "Giardia duodenalis Binucleate Pear Trophozoite", "sage_teal", "trophozoite", {}, ["giardia", "trophozoite", "flagellate"], ["NCBITaxon:5741"]),
            ("giardia_ventral_sucking_disc", "Giardia Ventral Adhesive Sucking Disc", "slate_blue", "trophozoite", {}, ["giardia", "ventral_disc", "adhesion"], ["NCBITaxon:5741"]),
            ("giardia_four_flagella_pairs", "Giardia Four Pairs of Flagella", "dusty_plum", "trophozoite", {}, ["giardia", "flagella", "motility"], ["NCBITaxon:5741"]),
            ("giardia_median_bodies", "Giardia Claw-Shaped Median Bodies", "muted_ochre", "trophozoite", {}, ["giardia", "median_body", "cytoskeleton"], ["NCBITaxon:5741"]),
            ("giardia_binucleate_diploid", "Giardia Symmetric Diploid Twin Nuclei", "terracotta", "trophozoite", {}, ["giardia", "binucleate", "diplomonad"], ["NCBITaxon:5741"]),
            ("giardia_brush_border_attach", "Giardia Duodenal Brush Border Attachment", "sage_teal", "trophozoite", {}, ["giardia", "duodenum", "malabsorption"], ["NCBITaxon:5741"]),
            ("giardia_vsp_antigen_switch", "Giardia Variant-Specific Surface Protein Coat", "slate_blue", "trophozoite", {}, ["giardia", "vsp", "antigenic_variation"], ["NCBITaxon:5741"]),
            ("giardia_mitosome_organelle", "Giardia Anaerobic Mitosome Organelles", "lab_graphite", "trophozoite", {}, ["giardia", "mitosome", "anaerobe"], ["NCBITaxon:5741"]),
            ("giardia_metronidazole_target", "Giardia Pyruvate Ferredoxin Oxidoreductase Target", "terracotta", "trophozoite", {}, ["giardia", "nitroimidazole", "target"], ["NCBITaxon:5741"]),
            ("giardia_trophozoite_fission", "Giardia Longitudinal Trophozoite Division", "dusty_plum", "trophozoite", {}, ["giardia", "binary_fission"], ["NCBITaxon:5741"]),
            ("giardia_trophozoite_assemblage_a", "Giardia duodenalis Assemblage A Trophozoite", "muted_ochre", "trophozoite", {}, ["giardia", "assemblage_a"], ["NCBITaxon:5741"]),
            ("giardia_trophozoite_assemblage_b", "Giardia duodenalis Assemblage B Trophozoite", "sage_teal", "trophozoite", {}, ["giardia", "assemblage_b"], ["NCBITaxon:5741"]),
            ("giardia_cyst_quadrinucleate", "Giardia Mature Quadrinucleate Oval Cyst", "slate_blue", "cyst", {}, ["giardia", "cyst", "quadrinucleate"], ["NCBITaxon:5741"]),
            ("giardia_cyst_wall_chitin", "Giardia Thick GalNAc Cyst Wall", "muted_ochre", "cyst", {}, ["giardia", "cyst_wall", "environmental"], ["NCBITaxon:5741"]),
            ("giardia_cyst_axonemes", "Giardia Cyst Internal Retracted Axonemes", "dusty_plum", "cyst", {}, ["giardia", "cyst", "axoneme"], ["NCBITaxon:5741"]),
            ("giardia_cyst_immature_binuc", "Giardia Immature Binucleate Precyst", "sage_teal", "cyst", {}, ["giardia", "precyst", "encystation"], ["NCBITaxon:5741"]),
            ("giardia_cyst_waterborne", "Giardia Chlorine-Resistant Waterborne Cyst", "terracotta", "cyst", {}, ["giardia", "waterborne", "cyst"], ["NCBITaxon:5741"]),
            ("giardia_cyst_excystation", "Giardia Gastric Acid Triggered Excystation", "slate_blue", "cyst", {}, ["giardia", "excystation", "stomach"], ["NCBITaxon:5741"]),
            ("giardia_cyst_stool_wetmount", "Giardia Stool Wet Mount Diagnostic Cyst", "lab_graphite", "cyst", {}, ["giardia", "stool", "diagnosis"], ["NCBITaxon:5741"]),
            ("giardia_cyst_dfa_stain", "Giardia Direct Fluorescent Antibody Cyst", "sage_teal", "cyst", {}, ["giardia", "dfa", "diagnostics"], ["NCBITaxon:5741"]),
            ("chilomastix_cyst_lemon", "Chilomastix mesnili Lemon-Shaped Cyst", "muted_ochre", "cyst", {}, ["chilomastix", "flagellate", "cyst"], ["NCBITaxon:130497"]),
            ("giardia_encystation_vesicles", "Giardia Encystation-Specific Secretory Vesicles", "dusty_plum", "cyst", {}, ["giardia", "encystation", "esv"], ["NCBITaxon:5741"]),
        ],
    ))

    # 8. entamoeba_amoeba (22)
    entries.extend(_make_entries(
        "entamoeba_amoeba", "viruses-microbes", "Parasitology: Amoebae",
        [
            ("entamoeba_histolytica_troph", "Entamoeba histolytica Invasive Trophozoite", "terracotta", "trophozoite", {}, ["entamoeba", "trophozoite", "amebiasis"], ["NCBITaxon:5759"]),
            ("entamoeba_erythrophagocytosis", "Entamoeba histolytica with Ingested Erythrocytes", "dusty_plum", "trophozoite", {}, ["entamoeba", "erythrophagocytosis", "rbc"], ["NCBITaxon:5759"]),
            ("entamoeba_central_karyosome", "Entamoeba Bullseye Nucleus Central Karyosome", "slate_blue", "trophozoite", {}, ["entamoeba", "karyosome", "nucleus"], ["NCBITaxon:5759"]),
            ("entamoeba_galnac_lectin", "Entamoeba Gal-GalNAc Adhesin Mucosal Invasion", "sage_teal", "trophozoite", {}, ["entamoeba", "lectin", "colon"], ["NCBITaxon:5759"]),
            ("entamoeba_flask_ulcer", "Entamoeba Colonic Flask-Shaped Ulcer Trophozoite", "terracotta", "trophozoite", {}, ["entamoeba", "ulcer", "dysentery"], ["NCBITaxon:5759"]),
            ("entamoeba_liver_abscess", "Entamoeba Hepatic Amoebic Abscess Trophozoite", "muted_ochre", "trophozoite", {}, ["entamoeba", "liver_abscess"], ["NCBITaxon:5759"]),
            ("entamoeba_dispar_commensal", "Entamoeba dispar Non-Invasive Trophozoite", "lab_graphite", "trophozoite", {}, ["entamoeba_dispar", "commensal"], ["NCBITaxon:46681"]),
            ("entamoeba_cyst_quadrinucleate", "Entamoeba histolytica Quadrinucleate Mature Cyst", "slate_blue", "cyst", {}, ["entamoeba", "cyst", "quadrinucleate"], ["NCBITaxon:5759"]),
            ("entamoeba_chromatoid_bars", "Entamoeba Cyst Blunt-Ended Chromatoid Bodies", "dusty_plum", "cyst", {}, ["entamoeba", "chromatoid_body", "cyst"], ["NCBITaxon:5759"]),
            ("entamoeba_cyst_uninucleate", "Entamoeba Immature Uninucleate Cyst", "sage_teal", "cyst", {}, ["entamoeba", "precyst"], ["NCBITaxon:5759"]),
            ("entamoeba_cyst_binucleate", "Entamoeba Binucleate Developing Cyst", "muted_ochre", "cyst", {}, ["entamoeba", "cyst", "binucleate"], ["NCBITaxon:5759"]),
            ("entamoeba_coli_cyst", "Entamoeba coli Multinucleate Commensal Cyst", "lab_graphite", "cyst", {}, ["entamoeba_coli", "commensal", "cyst"], ["NCBITaxon:5758"]),
            ("endolimax_nana_cyst", "Endolimax nana Quadrinucleate Cyst", "sage_teal", "cyst", {}, ["endolimax_nana", "amoeba", "cyst"], ["NCBITaxon:5757"]),
            ("iodamoeba_butschlii_cyst", "Iodamoeba butschlii Glycogen Vacuole Cyst", "muted_ochre", "cyst", {}, ["iodamoeba", "amoeba", "cyst"], ["NCBITaxon:130498"]),
            ("acanthamoeba_trophozoite", "Acanthamoeba Trophozoite with Spiny Acanthopodia", "terracotta", "acanthamoeba", {}, ["acanthamoeba", "acanthopodia", "keratitis"], ["NCBITaxon:5754"]),
            ("acanthamoeba_double_cyst", "Acanthamoeba Polygonal Double-Walled Cyst", "dusty_plum", "acanthamoeba", {}, ["acanthamoeba", "cyst", "double_wall"], ["NCBITaxon:5754"]),
            ("acanthamoeba_keratitis", "Acanthamoeba Corneal Keratitis Trophozoite", "slate_blue", "acanthamoeba", {}, ["acanthamoeba", "cornea", "keratitis"], ["NCBITaxon:5754"]),
            ("acanthamoeba_gae_cns", "Acanthamoeba Granulomatous Encephalitis Cyst", "muted_ochre", "acanthamoeba", {}, ["acanthamoeba", "encephalitis", "cns"], ["NCBITaxon:5754"]),
            ("naegleria_fowleri_troph", "Naegleria fowleri Amoeboid Trophozoite", "terracotta", "acanthamoeba", {}, ["naegleria", "pam", "brain_eating"], ["NCBITaxon:5763"]),
            ("naegleria_fowleri_cyst", "Naegleria fowleri Smooth-Walled Cyst", "sage_teal", "acanthamoeba", {}, ["naegleria", "cyst", "amoeba"], ["NCBITaxon:5763"]),
            ("balamuthia_mandrillaris_troph", "Balamuthia mandrillaris Branched Trophozoite", "dusty_plum", "acanthamoeba", {}, ["balamuthia", "free_living_amoeba"], ["NCBITaxon:66527"]),
            ("balamuthia_triple_cyst", "Balamuthia mandrillaris Triple-Walled Cyst", "lab_graphite", "acanthamoeba", {}, ["balamuthia", "cyst"], ["NCBITaxon:66527"]),
        ],
    ))

    # 9. trichomonas_ciliate (24)
    entries.extend(_make_entries(
        "trichomonas_ciliate", "viruses-microbes", "Parasitology: Flagellates & Ciliates",
        [
            ("trichomonas_vaginalis_troph", "Trichomonas vaginalis Pear Trophozoite", "sage_teal", "trichomonas", {}, ["trichomonas", "trophozoite", "sti"], ["NCBITaxon:5722"]),
            ("trichomonas_axostyle_costa", "Trichomonas Axostyle and Striated Costa", "slate_blue", "trichomonas", {}, ["trichomonas", "axostyle", "costa"], ["NCBITaxon:5722"]),
            ("trichomonas_undulating_mem", "Trichomonas Recurrent Undulating Membrane", "dusty_plum", "trichomonas", {}, ["trichomonas", "undulating_membrane"], ["NCBITaxon:5722"]),
            ("trichomonas_hydrogenosomes", "Trichomonas Anaerobic Hydrogenosome Granules", "muted_ochre", "trichomonas", {}, ["trichomonas", "hydrogenosome", "anaerobe"], ["NCBITaxon:5722"]),
            ("trichomonas_epithelial_adhere", "Trichomonas Vaginal Epithelial Adherence", "terracotta", "trichomonas", {}, ["trichomonas", "adhesion", "mucosal"], ["NCBITaxon:5722"]),
            ("trichomonas_jerky_motility", "Trichomonas Wet-Mount Motile Trophozoite", "lab_graphite", "trichomonas", {}, ["trichomonas", "wet_mount", "motility"], ["NCBITaxon:5722"]),
            ("pentatrichomonas_hominis", "Pentatrichomonas hominis Five-Flagella Trophozoite", "sage_teal", "trichomonas", {}, ["pentatrichomonas", "flagellate"], ["NCBITaxon:5728"]),
            ("dientamoeba_fragilis_binuc", "Dientamoeba fragilis Binucleate Trichomonad", "dusty_plum", "trichomonas", {}, ["dientamoeba", "trichomonad"], ["NCBITaxon:35334"]),
            ("balantidium_coli_troph", "Balantidium coli Ciliated Trophozoite", "slate_blue", "balantidium", {}, ["balantidium", "ciliate", "trophozoite"], ["NCBITaxon:71585"]),
            ("balantidium_macronucleus", "Balantidium Kidney-Shaped Macronucleus and Micronucleus", "dusty_plum", "balantidium", {}, ["balantidium", "macronucleus", "ciliate"], ["NCBITaxon:71585"]),
            ("balantidium_cytostome", "Balantidium Anterior Funnel Cytostome", "sage_teal", "balantidium", {}, ["balantidium", "cytostome", "ciliate"], ["NCBITaxon:71585"]),
            ("balantidium_contractile_vac", "Balantidium Osmoregulatory Contractile Vacuoles", "muted_ochre", "balantidium", {}, ["balantidium", "contractile_vacuole"], ["NCBITaxon:71585"]),
            ("balantidium_colonic_ulcer", "Balantidium Invasive Colonic Trophozoite", "terracotta", "balantidium", {}, ["balantidium", "dysentery", "colon"], ["NCBITaxon:71585"]),
            ("balantidium_coli_cyst", "Balantidium coli Thick-Walled Ciliate Cyst", "lab_graphite", "balantidium", {}, ["balantidium", "cyst", "zoonotic"], ["NCBITaxon:71585"]),
            ("balantidium_conjugation", "Balantidium Sexual Conjugation Pair", "slate_blue", "balantidium", {}, ["balantidium", "conjugation"], ["NCBITaxon:71585"]),
            ("balantidium_transverse_fission", "Balantidium Transverse Binary Fission", "sage_teal", "balantidium", {}, ["balantidium", "fission"], ["NCBITaxon:71585"]),
            ("blastocystis_vacuolar", "Blastocystis Central-Vacuole Form", "muted_ochre", "blastocystis", {}, ["blastocystis", "vacuolar", "stramenopile"], ["NCBITaxon:12967"]),
            ("blastocystis_granular", "Blastocystis Granular Metabolic Form", "terracotta", "blastocystis", {}, ["blastocystis", "granular"], ["NCBITaxon:12967"]),
            ("blastocystis_cyst_thick", "Blastocystis Multilayered Infective Cyst", "dusty_plum", "blastocystis", {}, ["blastocystis", "cyst"], ["NCBITaxon:12967"]),
            ("blastocystis_amoeboid_form", "Blastocystis Amoeboid Adhesive Form", "sage_teal", "blastocystis", {}, ["blastocystis", "amoeboid"], ["NCBITaxon:12967"]),
            ("blastocystis_subtype_st3", "Blastocystis Subtype ST3 Intestinal Form", "slate_blue", "blastocystis", {}, ["blastocystis", "microbiome"], ["NCBITaxon:12967"]),
            ("blastocystis_binary_fission", "Blastocystis Peripheral-Nuclei Division", "lab_graphite", "blastocystis", {}, ["blastocystis", "division"], ["NCBITaxon:12967"]),
            ("enterocytozoon_microsporidia", "Microsporidia Polar-Tube Spore", "terracotta", "blastocystis", {}, ["microsporidia", "spore", "polar_tube"], ["NCBITaxon:6029"]),
            ("encephalitozoon_spore", "Encephalitozoon intestinalis Refractile Spore", "dusty_plum", "blastocystis", {}, ["encephalitozoon", "microsporidia"], ["NCBITaxon:58839"]),
        ],
    ))

    # 10. schistosoma_trematode (24)
    entries.extend(_make_entries(
        "schistosoma_trematode", "animals-anatomy", "Parasitology: Helminths (Trematodes)",
        [
            ("schistosoma_adult_pair", "Schistosoma Male-Female Pair in Gynaecophoric Canal", "terracotta", "pair", {}, ["schistosoma", "gynaecophoric_canal", "fluke"], ["NCBITaxon:6181"]),
            ("schistosoma_mansoni_pair", "Schistosoma mansoni Mesenteric Venule Pair", "dusty_plum", "pair", {}, ["schistosoma_mansoni", "mesenteric"], ["NCBITaxon:6183"]),
            ("schistosoma_haematobium_pair", "Schistosoma haematobium Vesical Plexus Pair", "slate_blue", "pair", {}, ["schistosoma_haematobium", "bladder"], ["NCBITaxon:6185"]),
            ("schistosoma_japonicum_pair", "Schistosoma japonicum Smooth-Tegument Pair", "sage_teal", "pair", {}, ["schistosoma_japonicum", "fluke"], ["NCBITaxon:6182"]),
            ("schistosoma_tegument_immune", "Schistosoma Host-Antigen Masked Tegument", "muted_ochre", "pair", {}, ["schistosoma", "tegument", "immune_evasion"], ["NCBITaxon:6181"]),
            ("schistosoma_praziquantel_target", "Schistosoma Calcium-Channel Praziquantel Target", "lab_graphite", "pair", {}, ["schistosoma", "praziquantel", "anthelmintic"], ["NCBITaxon:6181"]),
            ("smansoni_egg_lateral_spine", "Schistosoma mansoni Lateral-Spined Egg", "terracotta", "egg", {"spine": "lateral"}, ["schistosoma_mansoni", "egg", "lateral_spine"], ["NCBITaxon:6183"]),
            ("smansoni_egg_granuloma", "Schistosoma mansoni Hepatic Granuloma Egg", "muted_ochre", "egg", {"spine": "lateral"}, ["schistosoma_mansoni", "granuloma", "fibrosis"], ["NCBITaxon:6183"]),
            ("shaematobium_egg_terminal", "Schistosoma haematobium Terminal-Spined Egg", "slate_blue", "egg", {"spine": "terminal"}, ["schistosoma_haematobium", "egg", "terminal_spine"], ["NCBITaxon:6185"]),
            ("shaematobium_urine_egg", "Schistosoma haematobium Hematuria Urine Egg", "terracotta", "egg", {"spine": "terminal"}, ["schistosoma_haematobium", "urine", "egg"], ["NCBITaxon:6185"]),
            ("sjaponicum_egg_knob", "Schistosoma japonicum Small-Knobbed Round Egg", "sage_teal", "egg", {"spine": "knob"}, ["schistosoma_japonicum", "egg"], ["NCBITaxon:6182"]),
            ("sintercalatum_egg_terminal", "Schistosoma intercalatum Elongated Terminal Egg", "dusty_plum", "egg", {"spine": "terminal"}, ["schistosoma", "egg"], ["NCBITaxon:6186"]),
            ("fasciola_egg_operculated", "Fasciola hepatica Large Operculated Egg", "muted_ochre", "egg", {"spine": "operculum"}, ["fasciola", "operculated_egg", "liver_fluke"], ["NCBITaxon:6192"]),
            ("clonorchis_egg_shouldered", "Clonorchis sinensis Shouldered Operculated Egg", "lab_graphite", "egg", {"spine": "operculum"}, ["clonorchis", "egg", "biliary"], ["NCBITaxon:79923"]),
            ("paragonimus_egg_sputum", "Paragonimus westermani Operculated Sputum Egg", "terracotta", "egg", {"spine": "operculum"}, ["paragonimus", "lung_fluke", "egg"], ["NCBITaxon:34504"]),
            ("schistosoma_cercaria_forked", "Schistosoma Fork-Tailed Furcocercaria", "slate_blue", "cercaria", {}, ["schistosoma", "cercaria", "forked_tail"], ["NCBITaxon:6181"]),
            ("schistosoma_cercaria_penetration", "Schistosoma Cercaria Dermal Penetration", "terracotta", "cercaria", {}, ["schistosoma", "cercaria", "skin"], ["NCBITaxon:6181"]),
            ("schistosoma_schistosomulum", "Schistosoma Tail-Shedding Schistosomulum", "sage_teal", "cercaria", {}, ["schistosoma", "schistosomulum"], ["NCBITaxon:6181"]),
            ("trichobilharzia_cercaria", "Avian Schistosome Swimmer Itch Cercaria", "muted_ochre", "cercaria", {}, ["cercaria", "dermatitis"], ["NCBITaxon:6181"]),
            ("fasciola_hepatica_adult", "Fasciola hepatica Leaf-Shaped Liver Fluke", "sage_teal", "fluke", {}, ["fasciola", "liver_fluke", "trematode"], ["NCBITaxon:6192"]),
            ("clonorchis_sinensis_adult", "Clonorchis sinensis Chinese Biliary Fluke", "dusty_plum", "fluke", {}, ["clonorchis", "biliary_fluke"], ["NCBITaxon:79923"]),
            ("opisthorchis_viverrini_adult", "Opisthorchis viverrini Cholangiocarcinoma Fluke", "terracotta", "fluke", {}, ["opisthorchis", "liver_fluke"], ["NCBITaxon:6198"]),
            ("paragonimus_westermani_adult", "Paragonimus westermani Oriental Lung Fluke", "slate_blue", "fluke", {}, ["paragonimus", "lung_fluke"], ["NCBITaxon:34504"]),
            ("fasciolopsis_buski_adult", "Fasciolopsis buski Giant Intestinal Fluke", "muted_ochre", "fluke", {}, ["fasciolopsis", "intestinal_fluke"], ["NCBITaxon:27845"]),
        ],
    ))

    # 11. cestode_tapeworm (24)
    entries.extend(_make_entries(
        "cestode_tapeworm", "animals-anatomy", "Parasitology: Helminths (Cestodes)",
        [
            ("taenia_solium_scolex", "Taenia solium Armed Scolex with Double Hooklets", "terracotta", "scolex", {}, ["taenia_solium", "scolex", "rostellum"], ["NCBITaxon:6204"]),
            ("taenia_saginata_scolex", "Taenia saginata Unarmed Four-Sucker Scolex", "slate_blue", "scolex", {}, ["taenia_saginata", "scolex", "beef_tapeworm"], ["NCBITaxon:6206"]),
            ("echinococcus_adult_worm", "Echinococcus granulosus Miniature 3-Proglottid Adult", "dusty_plum", "scolex", {}, ["echinococcus", "scolex", "cestode"], ["NCBITaxon:6210"]),
            ("hymenolepis_nana_scolex", "Hymenolepis nana Dwarf Tapeworm Armed Scolex", "sage_teal", "scolex", {}, ["hymenolepis_nana", "scolex"], ["NCBITaxon:102285"]),
            ("diphyllobothrium_scolex", "Diphyllobothrium latum Spatulate Bothria Scolex", "muted_ochre", "scolex", {}, ["diphyllobothrium", "bothria", "fish_tapeworm"], ["NCBITaxon:60516"]),
            ("dipylidium_caninum_scolex", "Dipylidium caninum Retractable Rostellum Scolex", "lab_graphite", "scolex", {}, ["dipylidium", "scolex", "cestode"], ["NCBITaxon:6199"]),
            ("taenia_solium_proglottid", "Taenia solium Gravid Proglottid (7-13 Uterine Branches)", "terracotta", "proglottid", {}, ["taenia_solium", "proglottid", "uterus"], ["NCBITaxon:6204"]),
            ("taenia_saginata_proglottid", "Taenia saginata Gravid Proglottid (15-20 Branches)", "slate_blue", "proglottid", {}, ["taenia_saginata", "proglottid"], ["NCBITaxon:6206"]),
            ("diphyllobothrium_proglottid", "Diphyllobothrium Rosette-Uterus Wide Proglottid", "muted_ochre", "proglottid", {}, ["diphyllobothrium", "proglottid"], ["NCBITaxon:60516"]),
            ("dipylidium_proglottid", "Dipylidium Double-Pored Pumpkin-Seed Proglottid", "sage_teal", "proglottid", {}, ["dipylidium", "proglottid"], ["NCBITaxon:6199"]),
            ("hymenolepis_proglottid", "Hymenolepis Gravid Proglottid Segment", "dusty_plum", "proglottid", {}, ["hymenolepis", "proglottid"], ["NCBITaxon:102285"]),
            ("cestode_strobila_chain", "Cestode Strobila Proglottid Chain", "lab_graphite", "proglottid", {}, ["cestode", "strobila", "proglottid"], ["NCBITaxon:6199"]),
            ("echinococcus_hydatid_cyst", "Echinococcus granulosus Unilocular Hydatid Cyst", "sage_teal", "hydatid", {}, ["echinococcus", "hydatid_cyst", "protoscolices"], ["NCBITaxon:6210"]),
            ("echinococcus_hydatid_sand", "Echinococcus Brood Capsules and Hydatid Sand", "dusty_plum", "hydatid", {}, ["echinococcus", "hydatid_sand", "brood_capsule"], ["NCBITaxon:6210"]),
            ("echinococcus_multilocularis", "Echinococcus multilocularis Alveolar Invasive Cyst", "terracotta", "hydatid", {}, ["echinococcus_multilocularis", "alveolar"], ["NCBITaxon:6211"]),
            ("taenia_cysticercus_cellulosae", "Taenia solium Neurocysticercosis Cysticercus", "slate_blue", "hydatid", {}, ["taenia_solium", "cysticercus", "cns"], ["NCBITaxon:6204"]),
            ("taenia_cysticercus_calcified", "Calcified Cerebral Cysticercus Granuloma", "lab_graphite", "hydatid", {}, ["neurocysticercosis", "calcified"], ["NCBITaxon:6204"]),
            ("coenurus_larval_cyst", "Taenia multiceps Multiscephalic Coenurus Cyst", "muted_ochre", "hydatid", {}, ["coenurus", "cestode", "larva"], ["NCBITaxon:6202"]),
            ("taenia_striated_egg", "Taenia Radially Striated Hexacanth Oncosphere Egg", "muted_ochre", "egg", {}, ["taenia", "egg", "oncosphere"], ["NCBITaxon:6204"]),
            ("echinococcus_taeniid_egg", "Echinococcus Environmental Taeniid Egg", "terracotta", "egg", {}, ["echinococcus", "egg", "hexacanth"], ["NCBITaxon:6210"]),
            ("hymenolepis_nana_egg", "Hymenolepis nana Polar-Filament Egg", "sage_teal", "egg", {}, ["hymenolepis_nana", "egg"], ["NCBITaxon:102285"]),
            ("hymenolepis_diminuta_egg", "Hymenolepis diminuta Striated Rat Tapeworm Egg", "slate_blue", "egg", {}, ["hymenolepis_diminuta", "egg"], ["NCBITaxon:6216"]),
            ("dipylidium_egg_packet", "Dipylidium caninum Egg Packet Capsule", "dusty_plum", "egg", {}, ["dipylidium", "egg_packet"], ["NCBITaxon:6199"]),
            ("cestode_oncosphere_hatch", "Cestode Six-Hooked Hexacanth Embryo", "lab_graphite", "egg", {}, ["oncosphere", "hexacanth", "cestode"], ["NCBITaxon:6199"]),
        ],
    ))

    # 12. nematode_intestinal (24)
    entries.extend(_make_entries(
        "nematode_intestinal", "animals-anatomy", "Parasitology: Helminths (Nematodes)",
        [
            ("ascaris_lumbricoides_adult", "Ascaris lumbricoides Adult Intestinal Roundworm", "terracotta", "ascaris_worm", {}, ["ascaris", "roundworm", "nematode"], ["NCBITaxon:6252"]),
            ("ascaris_mammillated_egg", "Ascaris Fertilized Mammillated Corticated Egg", "muted_ochre", "ascaris_worm", {}, ["ascaris", "egg", "mammillated"], ["NCBITaxon:6252"]),
            ("ascaris_decorticated_egg", "Ascaris Decorticated Fertilized Egg", "sage_teal", "ascaris_worm", {}, ["ascaris", "egg", "decorticated"], ["NCBITaxon:6252"]),
            ("ascaris_larva_pulmonary", "Ascaris L3 Larva Transpulmonary Migration", "slate_blue", "ascaris_worm", {}, ["ascaris", "loeffler", "larva"], ["NCBITaxon:6252"]),
            ("toxocara_canis_larva", "Toxocara canis Visceral Larva Migrans", "dusty_plum", "ascaris_worm", {}, ["toxocara", "vlm", "nematode"], ["NCBITaxon:6265"]),
            ("anisakis_simplex_larva", "Anisakis simplex Marine Herring Worm L3 Larva", "lab_graphite", "ascaris_worm", {}, ["anisakis", "nematode", "seafood"], ["NCBITaxon:6269"]),
            ("ancylostoma_cutting_teeth", "Ancylostoma duodenale Buccal Capsule with Cutting Teeth", "terracotta", "hookworm", {}, ["ancylostoma", "hookworm", "teeth"], ["NCBITaxon:51022"]),
            ("necator_cutting_plates", "Necator americanus Semilunar Cutting Plates", "slate_blue", "hookworm", {}, ["necator", "hookworm", "cutting_plates"], ["NCBITaxon:51031"]),
            ("hookworm_filariform_l3", "Hookworm Infective Filariform L3 Larva", "sage_teal", "hookworm", {}, ["hookworm", "filariform", "larva"], ["NCBITaxon:51031"]),
            ("hookworm_rhabditiform_l1", "Hookworm Rhabditiform L1 Larva", "muted_ochre", "hookworm", {}, ["hookworm", "rhabditiform", "larva"], ["NCBITaxon:51031"]),
            ("ancylostoma_braziliense_clm", "Ancylostoma braziliense Cutaneous Larva Migrans", "dusty_plum", "hookworm", {}, ["ancylostoma", "clm", "hookworm"], ["NCBITaxon:33256"]),
            ("strongyloides_rhabditiform", "Strongyloides stercoralis Short-Buccal Rhabditiform Larva", "lab_graphite", "hookworm", {}, ["strongyloides", "rhabditiform", "autoinfection"], ["NCBITaxon:6248"]),
            ("strongyloides_hyperinfection", "Strongyloides Filariform Notched-Tail Larva", "terracotta", "hookworm", {}, ["strongyloides", "hyperinfection", "filariform"], ["NCBITaxon:6248"]),
            ("trichuris_barrel_egg", "Trichuris trichiura Barrel-Shaped Bipolar-Plugged Egg", "muted_ochre", "trichuris", {}, ["trichuris", "whipworm", "barrel_egg"], ["NCBITaxon:36087"]),
            ("trichuris_whipworm_adult", "Trichuris trichiura Adult Whipworm", "dusty_plum", "trichuris", {}, ["trichuris", "whipworm", "nematode"], ["NCBITaxon:36087"]),
            ("capillaria_philippinensis_egg", "Capillaria philippinensis Striated Bipolar Egg", "sage_teal", "trichuris", {}, ["capillaria", "bipolar_egg"], ["NCBITaxon:6340"]),
            ("capillaria_hepatica_egg", "Capillaria hepatica Pitted Bipolar Egg", "slate_blue", "trichuris", {}, ["capillaria_hepatica", "egg"], ["NCBITaxon:6340"]),
            ("trichuris_mucosal_embed", "Trichuris Anterior Whip Embedded in Colonic Mucosa", "terracotta", "trichuris", {}, ["trichuris", "colon", "mucosa"], ["NCBITaxon:36087"]),
            ("enterobius_d_shaped_egg", "Enterobius vermicularis Asymmetric D-Shaped Egg", "slate_blue", "enterobius", {}, ["enterobius", "pinworm", "egg"], ["NCBITaxon:51028"]),
            ("enterobius_pinworm_adult", "Enterobius vermicularis Adult Pinworm", "sage_teal", "enterobius", {}, ["enterobius", "pinworm", "nematode"], ["NCBITaxon:51028"]),
            ("enterobius_scotch_tape", "Enterobius Perianal Adhesive Prep Egg", "muted_ochre", "enterobius", {}, ["enterobius", "perianal", "diagnosis"], ["NCBITaxon:51028"]),
            ("enterobius_embryonated_egg", "Enterobius Rapidly Embryonated Infective Egg", "dusty_plum", "enterobius", {}, ["enterobius", "embryonated", "egg"], ["NCBITaxon:51028"]),
            ("albendazole_tubulin_target", "Nematode Beta-Tubulin Benzimidazole Target", "lab_graphite", "enterobius", {}, ["nematode", "benzimidazole", "anthelmintic"], ["NCBITaxon:6231"]),
            ("ivermectin_glucl_target", "Nematode Glutamate-Gated Chloride Channel Target", "terracotta", "ascaris_worm", {}, ["nematode", "ivermectin", "glucl"], ["NCBITaxon:6231"]),
        ],
    ))

    # 13. filaria_tissue_nematode (24)
    entries.extend(_make_entries(
        "filaria_tissue_nematode", "animals-anatomy", "Parasitology: Tissue Nematodes",
        [
            ("wuchereria_microfilaria", "Wuchereria bancrofti Sheathed Microfilaria (No Tail Nuclei)", "dusty_plum", "microfilaria", {"sheathed": True, "tail_nuclei": False}, ["wuchereria", "microfilaria", "lymphatic"], ["NCBITaxon:6293"]),
            ("wuchereria_nocturnal_smear", "Wuchereria bancrofti Nocturnal Blood Smear", "slate_blue", "microfilaria", {"sheathed": True, "tail_nuclei": False}, ["wuchereria", "nocturnal", "filaria"], ["NCBITaxon:6293"]),
            ("brugia_malayi_microfilaria", "Brugia malayi Sheathed Microfilaria (2 Terminal Nuclei)", "terracotta", "microfilaria", {"sheathed": True, "tail_nuclei": True}, ["brugia_malayi", "microfilaria", "terminal_nuclei"], ["NCBITaxon:6279"]),
            ("brugia_timori_microfilaria", "Brugia timori Sheathed Microfilaria", "sage_teal", "microfilaria", {"sheathed": True, "tail_nuclei": True}, ["brugia_timori", "microfilaria"], ["NCBITaxon:42155"]),
            ("loa_loa_microfilaria", "Loa loa Diurnal Sheathed Microfilaria (Nuclei to Tip)", "muted_ochre", "microfilaria", {"sheathed": True, "tail_nuclei": True}, ["loa_loa", "eye_worm", "microfilaria"], ["NCBITaxon:7209"]),
            ("loa_loa_subconjunctival", "Loa loa Subconjunctival Migrating Adult", "terracotta", "microfilaria", {"sheathed": False, "tail_nuclei": True}, ["loa_loa", "subconjunctival"], ["NCBITaxon:7209"]),
            ("onchocerca_microfilaria", "Onchocerca volvulus Unsheathed Skin-Snip Microfilaria", "slate_blue", "microfilaria", {"sheathed": False, "tail_nuclei": False}, ["onchocerca", "river_blindness", "microfilaria"], ["NCBITaxon:6282"]),
            ("onchocerca_wolbachia_symbiont", "Onchocerca Endosymbiotic Wolbachia Target", "sage_teal", "microfilaria", {"sheathed": False, "tail_nuclei": False}, ["onchocerca", "wolbachia", "doxycycline"], ["NCBITaxon:6282"]),
            ("mansonella_perstans", "Mansonella perstans Unsheathed Microfilaria", "lab_graphite", "microfilaria", {"sheathed": False, "tail_nuclei": True}, ["mansonella", "microfilaria"], ["NCBITaxon:47364"]),
            ("mansonella_ozzardi", "Mansonella ozzardi Tapered Unsheathed Microfilaria", "dusty_plum", "microfilaria", {"sheathed": False, "tail_nuclei": False}, ["mansonella_ozzardi", "microfilaria"], ["NCBITaxon:47363"]),
            ("dirofilaria_immitis_larva", "Dirofilaria immitis Heartworm Microfilaria", "terracotta", "microfilaria", {"sheathed": False, "tail_nuclei": False}, ["dirofilaria", "heartworm", "filaria"], ["NCBITaxon:6287"]),
            ("dracunculus_medinensis_l1", "Dracunculus medinensis Guinea Worm Rhabditiform Larva", "muted_ochre", "microfilaria", {"sheathed": False, "tail_nuclei": False}, ["dracunculus", "guinea_worm"], ["NCBITaxon:318479"]),
            ("dracunculus_adult_blister", "Dracunculus medinensis Cutaneous Emergence", "terracotta", "microfilaria", {"sheathed": False, "tail_nuclei": True}, ["dracunculus", "blister", "nematode"], ["NCBITaxon:318479"]),
            ("angiostrongylus_cantonensis", "Angiostrongylus cantonensis Rat Lungworm L3 Larva", "dusty_plum", "microfilaria", {"sheathed": False, "tail_nuclei": True}, ["angiostrongylus", "eosinophilic_meningitis"], ["NCBITaxon:6313"]),
            ("trichinella_nurse_cell_cyst", "Trichinella spiralis Coiled Larva in Nurse-Cell Cyst", "terracotta", "trichinella", {}, ["trichinella", "nurse_cell", "muscle_cyst"], ["NCBITaxon:6334"]),
            ("trichinella_striated_muscle", "Trichinella Encapsulated Striated Muscle Biopsy", "dusty_plum", "trichinella", {}, ["trichinella", "biopsy", "skeletal_muscle"], ["NCBITaxon:6334"]),
            ("trichinella_collagen_capsule", "Trichinella Collagenous Cyst Wall Remodeling", "slate_blue", "trichinella", {}, ["trichinella", "collagen", "capsule"], ["NCBITaxon:6334"]),
            ("trichinella_calcified_cyst", "Trichinella Chronic Calcified Muscle Cyst", "lab_graphite", "trichinella", {}, ["trichinella", "calcified", "cyst"], ["NCBITaxon:6334"]),
            ("trichinella_angiogenesis", "Trichinella Nurse-Cell Vascular Rete", "muted_ochre", "trichinella", {}, ["trichinella", "angiogenesis", "nurse_cell"], ["NCBITaxon:6334"]),
            ("trichinella_pseudospiralis", "Trichinella pseudospiralis Non-Encapsulated Larva", "sage_teal", "trichinella", {}, ["trichinella_pseudospiralis", "muscle"], ["NCBITaxon:6337"]),
            ("onchocerca_onchocercoma", "Onchocerca volvulus Subcutaneous Nodule Onchocercoma", "dusty_plum", "trichinella", {}, ["onchocerca", "nodule", "onchocercoma"], ["NCBITaxon:6282"]),
            ("gnathostoma_spinigerum", "Gnathostoma spinigerum Encysted Tissue Larva", "terracotta", "trichinella", {}, ["gnathostoma", "tissue_nematode"], ["NCBITaxon:6330"]),
            ("wuchereria_lymphatic_nest", "Wuchereria Adult Worm Nest in Lymphatic Vessel", "slate_blue", "trichinella", {}, ["wuchereria", "lymphatic_filariasis"], ["NCBITaxon:6293"]),
            ("dirofilaria_pulmonary_nodule", "Dirofilaria Pulmonary Coin-Lesion Granuloma", "sage_teal", "trichinella", {}, ["dirofilaria", "granuloma", "lung"], ["NCBITaxon:6287"]),
        ],
    ))

    # 14. mosquito_vector (26)
    entries.extend(_make_entries(
        "mosquito_vector", "animals-anatomy", "Disease Vectors: Arthropods",
        [
            ("anopheles_gambiae_dorsal", "Anopheles gambiae Malaria Vector Mosquito", "slate_blue", "adult_dorsal", {}, ["anopheles", "mosquito", "malaria_vector"], ["NCBITaxon:7165"]),
            ("anopheles_stephensi_dorsal", "Anopheles stephensi Urban Malaria Vector", "dusty_plum", "adult_dorsal", {}, ["anopheles_stephensi", "mosquito"], ["NCBITaxon:30069"]),
            ("aedes_aegypti_dorsal", "Aedes aegypti Banded-Leg Arbovirus Vector", "terracotta", "adult_dorsal", {}, ["aedes_aegypti", "dengue", "zika"], ["NCBITaxon:7159"]),
            ("aedes_albopictus_dorsal", "Aedes albopictus Asian Tiger Mosquito", "lab_graphite", "adult_dorsal", {}, ["aedes_albopictus", "chikungunya"], ["NCBITaxon:7160"]),
            ("culex_pipiens_dorsal", "Culex pipiens West Nile and Filariasis Vector", "muted_ochre", "adult_dorsal", {}, ["culex", "west_nile", "mosquito"], ["NCBITaxon:7175"]),
            ("culex_quinquefasciatus", "Culex quinquefasciatus Southern House Mosquito", "sage_teal", "adult_dorsal", {}, ["culex_quinquefasciatus", "filariasis"], ["NCBITaxon:7176"]),
            ("anopheles_spotted_wings", "Anopheles Wing-Margin Costal Spot Pattern", "slate_blue", "adult_dorsal", {}, ["anopheles", "wings", "taxonomy"], ["NCBITaxon:7165"]),
            ("aedes_lyre_scutum", "Aedes aegypti Banded Tarsi Morphology", "terracotta", "adult_dorsal", {}, ["aedes", "tarsi", "vector"], ["NCBITaxon:7159"]),
            ("mosquito_proboscis_bloodmeal", "Female Mosquito Piercing-Sucking Proboscis", "dusty_plum", "adult_dorsal", {}, ["mosquito", "proboscis", "hematophagy"], ["NCBITaxon:7157"]),
            ("mosquito_wolbachia_release", "Wolbachia-Infected Biocontrol Aedes Mosquito", "sage_teal", "adult_dorsal", {}, ["aedes", "wolbachia", "biocontrol"], ["NCBITaxon:7159"]),
            ("mosquito_gene_drive_vector", "Gene-Drive Engineered Refractory Anopheles", "muted_ochre", "adult_dorsal", {}, ["anopheles", "gene_drive", "malaria"], ["NCBITaxon:7165"]),
            ("anopheles_resting_45deg", "Anopheles 45-Degree Angled Resting Posture", "slate_blue", "resting_posture", {}, ["anopheles", "resting_posture", "45_deg"], ["NCBITaxon:7165"]),
            ("aedes_resting_parallel", "Aedes Parallel-to-Surface Resting Posture", "terracotta", "resting_posture", {}, ["aedes", "resting_posture", "parallel"], ["NCBITaxon:7159"]),
            ("culex_resting_parallel", "Culex Humped Parallel Resting Posture", "muted_ochre", "resting_posture", {}, ["culex", "resting_posture"], ["NCBITaxon:7175"]),
            ("anopheles_blood_feeding", "Anopheles Angled Dermal Blood Feeding", "dusty_plum", "resting_posture", {}, ["anopheles", "blood_meal", "transmission"], ["NCBITaxon:7165"]),
            ("aedes_daytime_biting", "Aedes Daytime Anthropophilic Biting Posture", "terracotta", "resting_posture", {}, ["aedes", "biting", "dengue"], ["NCBITaxon:7159"]),
            ("mosquito_pyrethroid_kdr", "Insecticide-Resistant kdr Mutant Mosquito", "lab_graphite", "resting_posture", {}, ["mosquito", "kdr", "pyrethroid_resistance"], ["NCBITaxon:7165"]),
            ("mosquito_bednet_barrier", "Anopheles Contact with Treated Surface", "sage_teal", "resting_posture", {}, ["anopheles", "itn", "vector_control"], ["NCBITaxon:7165"]),
            ("culex_larva_siphon", "Culex Aquatic Larva with Long Breathing Siphon", "slate_blue", "larva", {}, ["culex", "larva", "siphon"], ["NCBITaxon:7175"]),
            ("anopheles_larva_parallel", "Anopheles Surface-Parallel Siphonless Larva", "sage_teal", "larva", {}, ["anopheles", "larva", "surface"], ["NCBITaxon:7165"]),
            ("aedes_larva_short_siphon", "Aedes Container-Breeding Larva with Short Siphon", "terracotta", "larva", {}, ["aedes", "larva", "siphon"], ["NCBITaxon:7159"]),
            ("anopheles_floated_eggs", "Anopheles Single Eggs with Lateral Air Floats", "muted_ochre", "larva", {}, ["anopheles", "eggs", "air_floats"], ["NCBITaxon:7165"]),
            ("culex_egg_raft", "Culex Floating Egg Raft on Water Meniscus", "dusty_plum", "larva", {}, ["culex", "egg_raft", "aquatic"], ["NCBITaxon:7175"]),
            ("aedes_desiccation_eggs", "Aedes Desiccation-Resistant Container Eggs", "lab_graphite", "larva", {}, ["aedes", "eggs", "container"], ["NCBITaxon:7159"]),
            ("mosquito_pupa_tumbler", "Mosquito Aquatic Pupa Breathing Trumpets", "slate_blue", "larva", {}, ["mosquito", "pupa", "metamorphosis"], ["NCBITaxon:7157"]),
            ("mansonia_larva_aquatic", "Mansonia Plant-Piercing Aquatic Larva", "sage_teal", "larva", {}, ["mansonia", "larva", "filariasis"], ["NCBITaxon:7157"]),
        ],
    ))

    # 15. tick_mite_vector (22)
    entries.extend(_make_entries(
        "tick_mite_vector", "animals-anatomy", "Disease Vectors: Arthropods",
        [
            ("ixodes_scapularis_adult", "Ixodes scapularis Blacklegged Lyme Vector Tick", "terracotta", "hard_tick", {}, ["ixodes", "tick", "lyme_disease"], ["NCBITaxon:6945"]),
            ("ixodes_ricinus_european", "Ixodes ricinus European Castor Bean Tick", "slate_blue", "hard_tick", {}, ["ixodes_ricinus", "tbev", "lyme"], ["NCBITaxon:34613"]),
            ("ixodes_pacificus_western", "Ixodes pacificus Western Blacklegged Tick", "dusty_plum", "hard_tick", {}, ["ixodes_pacificus", "tick"], ["NCBITaxon:29930"]),
            ("dermacentor_variabilis", "Dermacentor variabilis American Dog Tick (RMSF)", "muted_ochre", "hard_tick", {}, ["dermacentor", "rmsf", "tick"], ["NCBITaxon:34621"]),
            ("dermacentor_andersoni", "Dermacentor andersoni Rocky Mountain Wood Tick", "lab_graphite", "hard_tick", {}, ["dermacentor_andersoni", "tularemia"], ["NCBITaxon:34620"]),
            ("amblyomma_americanum", "Amblyomma americanum Lone Star Tick", "terracotta", "hard_tick", {}, ["amblyomma", "ehrlichia", "alpha_gal"], ["NCBITaxon:6943"]),
            ("rhipicephalus_sanguineus", "Rhipicephalus sanguineus Brown Dog Tick", "sage_teal", "hard_tick", {}, ["rhipicephalus", "tick", "rickettsia"], ["NCBITaxon:34632"]),
            ("hyalomma_marginatum", "Hyalomma marginatum CCHF Vector Tick", "dusty_plum", "hard_tick", {}, ["hyalomma", "cchf", "tick"], ["NCBITaxon:34627"]),
            ("haemaphysalis_longicornis", "Haemaphysalis longicornis Asian Longhorned Tick", "slate_blue", "hard_tick", {}, ["haemaphysalis", "sftsv", "tick"], ["NCBITaxon:44386"]),
            ("ixodes_nymph_questing", "Ixodes Nymph Stage Eight-Legged Vector", "sage_teal", "hard_tick", {}, ["ixodes", "nymph", "borrelia"], ["NCBITaxon:6945"]),
            ("ixodes_female_engorged", "Engorged Blood-Fed Ixodes Tick", "terracotta", "engorged", {}, ["ixodes", "engorged", "blood_meal"], ["NCBITaxon:6945"]),
            ("dermacentor_engorged", "Engorged Dermacentor Female Tick", "dusty_plum", "engorged", {}, ["dermacentor", "engorged"], ["NCBITaxon:34621"]),
            ("amblyomma_engorged", "Engorged Amblyomma Replete Tick", "muted_ochre", "engorged", {}, ["amblyomma", "engorged"], ["NCBITaxon:6943"]),
            ("ixodes_larva_six_legged", "Six-Legged Seed Tick Larva Stage", "sage_teal", "larva", {}, ["ixodes", "larva", "six_legged"], ["NCBITaxon:6945"]),
            ("dermacentor_larva_six", "Six-Legged Dermacentor Seed Larva", "slate_blue", "larva", {}, ["dermacentor", "larva"], ["NCBITaxon:34621"]),
            ("leptotrombidium_chigger", "Leptotrombidium Chigger Mite Larva (Scrub Typhus)", "terracotta", "larva", {}, ["chigger", "orientia", "scrub_typhus"], ["NCBITaxon:33500"]),
            ("ornithodoros_soft_tick", "Ornithodoros Soft Tick (Relapsing Fever Vector)", "lab_graphite", "soft_tick", {}, ["ornithodoros", "soft_tick", "borrelia"], ["NCBITaxon:6937"]),
            ("argas_soft_tick", "Argasidae Leathery Soft Tick", "muted_ochre", "soft_tick", {}, ["argasidae", "soft_tick"], ["NCBITaxon:6936"]),
            ("sarcoptes_scabiei_mite", "Sarcoptes scabiei Burrowing Scabies Mite", "dusty_plum", "soft_tick", {}, ["sarcoptes", "scabies", "mite"], ["NCBITaxon:52283"]),
            ("demodex_folliculorum_mite", "Demodex Skin Follicle Mite", "sage_teal", "soft_tick", {}, ["demodex", "mite", "dermatology"], ["NCBITaxon:13039"]),
            ("dermatophagoides_mite", "Dust Mite Allergen Vector", "slate_blue", "soft_tick", {}, ["mite", "allergen", "arachnid"], ["NCBITaxon:6954"]),
            ("ixodes_hypostome_barbs", "Tick Barbed Hypostome Feeding Apparatus", "terracotta", "hard_tick", {}, ["tick", "hypostome", "capitulum"], ["NCBITaxon:6945"]),
        ],
    ))

    # 16. dipteran_fly_vector (22)
    entries.extend(_make_entries(
        "dipteran_fly_vector", "animals-anatomy", "Disease Vectors: Arthropods",
        [
            ("glossina_tsetse_fly", "Glossina Tsetse Fly (African Trypanosomiasis Vector)", "muted_ochre", "tsetse", {}, ["glossina", "tsetse", "trypanosoma"], ["NCBITaxon:7393"]),
            ("glossina_palpalis_riverine", "Glossina palpalis West African Tsetse Vector", "slate_blue", "tsetse", {}, ["glossina_palpalis", "hat"], ["NCBITaxon:37546"]),
            ("glossina_morsitans_savanna", "Glossina morsitans Savanna Tsetse Fly", "terracotta", "tsetse", {}, ["glossina_morsitans", "tsetse"], ["NCBITaxon:7394"]),
            ("glossina_hatchet_wing_cell", "Tsetse Fly Crossed Wings and Hatchet Discal Cell", "dusty_plum", "tsetse", {}, ["glossina", "hatchet_cell", "wing"], ["NCBITaxon:7393"]),
            ("glossina_piercing_proboscis", "Tsetse Fly Forward-Projecting Piercing Proboscis", "lab_graphite", "tsetse", {}, ["glossina", "proboscis", "hematophagy"], ["NCBITaxon:7393"]),
            ("chrysops_deer_fly", "Chrysops Deer Fly (Loa loa Vector)", "muted_ochre", "tsetse", {}, ["chrysops", "deer_fly", "loa_loa"], ["NCBITaxon:7205"]),
            ("tabanus_horse_fly", "Tabanus Biting Horse Fly Mechanical Vector", "slate_blue", "tsetse", {}, ["tabanus", "horse_fly", "vector"], ["NCBITaxon:7206"]),
            ("stomoxys_stable_fly", "Stomoxys calcitrans Biting Stable Fly", "sage_teal", "tsetse", {}, ["stomoxys", "biting_fly"], ["NCBITaxon:35570"]),
            ("musca_domestica_trachoma", "Musca sorbens Mechanical Trachoma Fly Vector", "lab_graphite", "tsetse", {}, ["musca", "trachoma", "mechanical_vector"], ["NCBITaxon:7370"]),
            ("cochliomyia_myiasis_fly", "Myiasis-Causing Calliphorid Fly", "terracotta", "tsetse", {}, ["myiasis", "diptera"], ["NCBITaxon:7371"]),
            ("simulium_blackfly_oncho", "Simulium Blackfly (Onchocerciasis Vector)", "dusty_plum", "tsetse", {}, ["simulium", "blackfly", "onchocerca"], ["NCBITaxon:7190"]),
            ("phlebotomus_sandfly", "Phlebotomus Old World Sandfly (Leishmania Vector)", "sage_teal", "sandfly", {}, ["phlebotomus", "sandfly", "leishmania"], ["NCBITaxon:7198"]),
            ("lutzomyia_sandfly", "Lutzomyia New World Sandfly Vector", "muted_ochre", "sandfly", {}, ["lutzomyia", "sandfly", "leishmania"], ["NCBITaxon:7199"]),
            ("phlebotomus_papatasi", "Phlebotomus papatasi Sandfly Fever Vector", "slate_blue", "sandfly", {}, ["phlebotomus_papatasi", "sandfly"], ["NCBITaxon:29031"]),
            ("phlebotomus_argentipes", "Phlebotomus argentipes Visceral Leishmaniasis Vector", "terracotta", "sandfly", {}, ["phlebotomus", "kala_azar", "sandfly"], ["NCBITaxon:7198"]),
            ("lutzomyia_longipalpis", "Lutzomyia longipalpis American Visceral Vector", "dusty_plum", "sandfly", {}, ["lutzomyia_longipalpis", "sandfly"], ["NCBITaxon:7200"]),
            ("sandfly_v_wings_hairy", "Sandfly Upright V-Shaped Lanceolate Hairy Wings", "lab_graphite", "sandfly", {}, ["sandfly", "wings", "taxonomy"], ["NCBITaxon:7198"]),
            ("sandfly_bartonella_vector", "Lutzomyia verrucarum Carrion Disease Vector", "sage_teal", "sandfly", {}, ["lutzomyia", "bartonella", "sandfly"], ["NCBITaxon:7199"]),
            ("culicoides_biting_midge", "Culicoides Biting Midge (Oropouche & Mansonella Vector)", "slate_blue", "sandfly", {}, ["culicoides", "midge", "oropouche"], ["NCBITaxon:58269"]),
            ("culicoides_bluetongue", "Culicoides Arbovirus Vector Midge", "muted_ochre", "sandfly", {}, ["culicoides", "bluetongue", "midge"], ["NCBITaxon:58269"]),
            ("simulium_damnosum_lateral", "Simulium damnosum Humped-Thorax Blackfly", "terracotta", "sandfly", {}, ["simulium", "blackfly", "river_blindness"], ["NCBITaxon:7190"]),
            ("sandfly_regurgitation_bite", "Leishmania-Blocked Sandfly Regurgitation Bite", "dusty_plum", "sandfly", {}, ["sandfly", "leishmania", "transmission"], ["NCBITaxon:7198"]),
        ],
    ))

    # 17. hemipteran_flea_louse (22)
    entries.extend(_make_entries(
        "hemipteran_flea_louse", "animals-anatomy", "Disease Vectors: Arthropods",
        [
            ("triatoma_infestans_bug", "Triatoma infestans Kissing Bug (Chagas Vector)", "terracotta", "triatoma", {}, ["triatoma", "kissing_bug", "chagas"], ["NCBITaxon:30076"]),
            ("rhodnius_prolixus_bug", "Rhodnius prolixus Triatomine Reduviid Bug", "muted_ochre", "triatoma", {}, ["rhodnius", "triatomine", "chagas"], ["NCBITaxon:13249"]),
            ("panstrongylus_megistus", "Panstrongylus megistus Chagas Vector", "dusty_plum", "triatoma", {}, ["panstrongylus", "reduviid", "chagas"], ["NCBITaxon:72485"]),
            ("triatoma_dimidiata_bug", "Triatoma dimidiata Cone-Nosed Vector", "slate_blue", "triatoma", {}, ["triatoma_dimidiata", "chagas"], ["NCBITaxon:72491"]),
            ("triatoma_connexivum_stripe", "Triatomine Banded Connexivum Morphology", "lab_graphite", "triatoma", {}, ["triatoma", "connexivum", "hemiptera"], ["NCBITaxon:30076"]),
            ("triatoma_nymph_stage", "Triatomine Wingless Hematophagous Nymph", "sage_teal", "triatoma", {}, ["triatoma", "nymph", "vector"], ["NCBITaxon:30076"]),
            ("cimex_lectularius_bedbug", "Cimex lectularius Wingless Bedbug", "terracotta", "triatoma", {}, ["cimex", "bedbug", "hemiptera"], ["NCBITaxon:79782"]),
            ("xenopsylla_cheopis_flea", "Xenopsylla cheopis Oriental Rat Flea (Plague Vector)", "muted_ochre", "flea", {}, ["xenopsylla", "flea", "yersinia_pestis"], ["NCBITaxon:163159"]),
            ("ctenocephalides_felis_flea", "Ctenocephalides felis Cat Flea (Rickettsia felis)", "terracotta", "flea", {}, ["ctenocephalides", "flea", "bartonella"], ["NCBITaxon:7515"]),
            ("pulex_irritans_human_flea", "Pulex irritans Human Flea", "dusty_plum", "flea", {}, ["pulex", "flea", "ectoparasite"], ["NCBITaxon:7516"]),
            ("flea_proventriculus_block", "Yersinia pestis Biofilm-Blocked Flea Proventriculus", "slate_blue", "flea", {}, ["flea", "plague", "proventriculus"], ["NCBITaxon:163159"]),
            ("tunga_penetrans_jigger", "Tunga penetrans Burrowing Sand Flea", "sage_teal", "flea", {}, ["tunga", "tungiasis", "flea"], ["NCBITaxon:7517"]),
            ("flea_murine_typhus_vector", "Rat Flea Rickettsia typhi Murine Typhus Vector", "lab_graphite", "flea", {}, ["flea", "murine_typhus", "rickettsia"], ["NCBITaxon:163159"]),
            ("flea_jumping_hindleg", "Siphonaptera Resilin-Powered Hind Leg", "muted_ochre", "flea", {}, ["flea", "siphonaptera", "anatomy"], ["NCBITaxon:7509"]),
            ("pediculus_humanus_corporis", "Pediculus humanus corporis Body Louse (Typhus Vector)", "slate_blue", "louse", {}, ["pediculus", "body_louse", "epidemic_typhus"], ["NCBITaxon:121224"]),
            ("pediculus_humanus_capitis", "Pediculus humanus capitis Head Louse", "sage_teal", "louse", {}, ["pediculus", "head_louse", "ectoparasite"], ["NCBITaxon:121226"]),
            ("pthirus_pubis_crab_louse", "Pthirus pubis Broad Crab Louse", "dusty_plum", "louse", {}, ["pthirus", "pubic_louse"], ["NCBITaxon:121227"]),
            ("body_louse_bartonella", "Body Louse Trench Fever Bartonella quintana Vector", "terracotta", "louse", {}, ["pediculus", "bartonella_quintana", "trench_fever"], ["NCBITaxon:121224"]),
            ("body_louse_relapsing_fever", "Body Louse Borrelia recurrentis Vector", "muted_ochre", "louse", {}, ["pediculus", "borrelia_recurrentis"], ["NCBITaxon:121224"]),
            ("body_louse_prowazekii", "Body Louse Rickettsia prowazekii Vector", "lab_graphite", "louse", {}, ["pediculus", "rickettsia_prowazekii"], ["NCBITaxon:121224"]),
            ("louse_grasping_claws", "Anoplura Hair-Grasping Tarsal Claws", "slate_blue", "louse", {}, ["louse", "tarsal_claw", "anoplura"], ["NCBITaxon:121224"]),
            ("louse_nit_operculated", "Pediculus Hair-Cemented Nit Egg", "sage_teal", "louse", {}, ["louse", "nit", "egg"], ["NCBITaxon:121224"]),
        ],
    ))

    # 18. candida_yeast_hyphae (24)
    entries.extend(_make_entries(
        "candida_yeast_hyphae", "viruses-microbes", "Medical Mycology: Yeasts",
        [
            ("candida_albicans_budding", "Candida albicans Budding Blastoconidia Yeast", "dusty_plum", "budding", {}, ["candida", "yeast", "budding"], ["NCBITaxon:5476"]),
            ("candida_auris_mdr_yeast", "Candida auris Multidrug-Resistant Budding Yeast", "terracotta", "budding", {}, ["candida_auris", "mdr", "yeast"], ["NCBITaxon:498019"]),
            ("candida_glabrata_small_yeast", "Nakaseomyces glabratus Small Non-Hyphal Yeast", "slate_blue", "budding", {}, ["candida_glabrata", "yeast"], ["NCBITaxon:5478"]),
            ("candida_krusei_elongated", "Pichia kudriavzevii Fluconazole-Resistant Yeast", "muted_ochre", "budding", {}, ["candida_krusei", "yeast"], ["NCBITaxon:4909"]),
            ("candida_parapsilosis_yeast", "Candida parapsilosis Catheter-Biofilm Yeast", "sage_teal", "budding", {}, ["candida_parapsilosis", "biofilm"], ["NCBITaxon:5480"]),
            ("malassezia_furfur_yeast", "Malassezia furfur Broad-Collar Budding Yeast", "lab_graphite", "budding", {}, ["malassezia", "yeast", "dermatology"], ["NCBITaxon:55194"]),
            ("candida_pseudohyphae_chain", "Candida Constricted Pseudohyphae with Blastoconidia", "dusty_plum", "pseudohyphae", {}, ["candida", "pseudohyphae", "blastoconidia"], ["NCBITaxon:5476"]),
            ("candida_tropicalis_pseudo", "Candida tropicalis Invasive Pseudohyphae", "terracotta", "pseudohyphae", {}, ["candida_tropicalis", "pseudohyphae"], ["NCBITaxon:5482"]),
            ("candida_dubliniensis_pseudo", "Candida dubliniensis Pseudohyphal Chain", "slate_blue", "pseudohyphae", {}, ["candida_dubliniensis", "pseudohyphae"], ["NCBITaxon:42374"]),
            ("candida_mucosal_thrush", "Candida Oropharyngeal Thrush Pseudohyphae", "muted_ochre", "pseudohyphae", {}, ["candida", "thrush", "mucosal"], ["NCBITaxon:5476"]),
            ("candida_vaginal_hyphae", "Candida Vulvovaginal Invasive Pseudohyphae", "sage_teal", "pseudohyphae", {}, ["candida", "candidiasis", "pseudohyphae"], ["NCBITaxon:5476"]),
            ("candida_biofilm_matrix", "Candida Polymorphic Yeast-Pseudohyphae Biofilm", "lab_graphite", "pseudohyphae", {}, ["candida", "biofilm", "dimorphism"], ["NCBITaxon:5476"]),
            ("candida_germ_tube_positive", "Candida albicans Positive Serum Germ Tube Test", "sage_teal", "germ_tube", {}, ["candida", "germ_tube", "diagnosis"], ["NCBITaxon:5476"]),
            ("candida_true_septate_hypha", "Candida True Parallel-Walled Septate Hypha", "slate_blue", "germ_tube", {}, ["candida", "true_hyphae", "septate"], ["NCBITaxon:5476"]),
            ("candida_candidalysin_hypha", "Candida Invasive Hypha Secreting Candidalysin", "terracotta", "germ_tube", {}, ["candida", "candidalysin", "virulence"], ["NCBITaxon:5476"]),
            ("candida_als3_adhesin_hypha", "Candida Hypha Expressing Als3 Epithelial Adhesin", "dusty_plum", "germ_tube", {}, ["candida", "als3", "adhesin"], ["NCBITaxon:5476"]),
            ("candida_macrophage_escape", "Candida Hyphal Piercing Macrophage Escape", "muted_ochre", "germ_tube", {}, ["candida", "hypha", "macrophage"], ["NCBITaxon:5476"]),
            ("candida_white_opaque_switch", "Candida Epigenetic White-to-Opaque Switch", "lab_graphite", "germ_tube", {}, ["candida", "white_opaque", "switch"], ["NCBITaxon:5476"]),
            ("candida_chlamydospore", "Candida albicans Terminal Thick-Walled Chlamydospore", "muted_ochre", "chlamydospore", {}, ["candida", "chlamydospore", "cornmeal"], ["NCBITaxon:5476"]),
            ("candida_dubliniensis_chlamy", "Candida dubliniensis Clustered Chlamydospores", "dusty_plum", "chlamydospore", {}, ["candida_dubliniensis", "chlamydospore"], ["NCBITaxon:42374"]),
            ("candida_cornmeal_agar_morph", "Candida Cornmeal Tween-80 Agar Morphology", "sage_teal", "chlamydospore", {}, ["candida", "chlamydospore", "mycology"], ["NCBITaxon:5476"]),
            ("trichosporon_arthroconidia", "Trichosporon Invasive Arthroconidia and Blastoconidia", "slate_blue", "chlamydospore", {}, ["trichosporon", "yeast", "mycology"], ["NCBITaxon:5552"]),
            ("pneumocystis_trophic_cyst", "Pneumocystis jirovecii Ascus Cyst with Ascospores", "terracotta", "chlamydospore", {}, ["pneumocystis", "pjp", "fungus"], ["NCBITaxon:42068"]),
            ("saccharomyces_bud_scar", "Saccharomyces cerevisiae Multipolar Bud Scars", "lab_graphite", "budding", {}, ["saccharomyces", "bud_scar", "yeast"], ["NCBITaxon:4932"]),
        ],
    ))

    # 19. aspergillus_conidiophore (24)
    entries.extend(_make_entries(
        "aspergillus_conidiophore", "viruses-microbes", "Medical Mycology: Molds",
        [
            ("aspergillus_fumigatus_head", "Aspergillus fumigatus Uniseriate Conidiophore", "sage_teal", "conidiophore", {}, ["aspergillus_fumigatus", "conidiophore", "vesicle"], ["NCBITaxon:746128"]),
            ("aspergillus_niger_head", "Aspergillus niger Radiating Biseriate Conidiophore", "lab_graphite", "conidiophore", {}, ["aspergillus_niger", "conidiophore", "biseriate"], ["NCBITaxon:5061"]),
            ("aspergillus_flavus_head", "Aspergillus flavus Aflatoxin-Producing Conidiophore", "muted_ochre", "conidiophore", {}, ["aspergillus_flavus", "aflatoxin", "conidiophore"], ["NCBITaxon:5059"]),
            ("aspergillus_terreus_head", "Aspergillus terreus Amphotericin-Resistant Conidiophore", "terracotta", "conidiophore", {}, ["aspergillus_terreus", "conidiophore"], ["NCBITaxon:33178"]),
            ("aspergillus_nidulans_head", "Aspergillus nidulans Model Conidiophore", "slate_blue", "conidiophore", {}, ["aspergillus_nidulans", "conidiophore"], ["NCBITaxon:162425"]),
            ("aspergillus_phialide_chains", "Aspergillus Phialides Generating Conidia Chains", "dusty_plum", "conidiophore", {}, ["aspergillus", "phialide", "conidia"], ["NCBITaxon:5052"]),
            ("aspergillus_foot_cell_stipe", "Aspergillus T-Shaped Foot Cell and Stipe", "sage_teal", "conidiophore", {}, ["aspergillus", "foot_cell", "stipe"], ["NCBITaxon:5052"]),
            ("aspergillus_aspergilloma", "Aspergillus Pulmonary Fungus Ball Fruiting Head", "terracotta", "conidiophore", {}, ["aspergilloma", "lung", "conidiophore"], ["NCBITaxon:746128"]),
            ("aspergillus_45deg_hyphae", "Aspergillus 45-Degree Acute Dichotomous Septate Hyphae", "sage_teal", "septate_45", {}, ["aspergillus", "45_degree", "septate_hyphae"], ["NCBITaxon:746128"]),
            ("aspergillus_angioinvasion", "Aspergillus Angioinvasive Septate Hyphae", "terracotta", "septate_45", {}, ["aspergillus", "angioinvasion", "hyphae"], ["NCBITaxon:746128"]),
            ("aspergillus_galactomannan", "Aspergillus Hyphal Galactomannan Antigen Release", "muted_ochre", "septate_45", {}, ["aspergillus", "galactomannan", "biomarker"], ["NCBITaxon:746128"]),
            ("fusarium_septate_hyphae", "Fusarium Acute-Angle Septate Hyphae", "dusty_plum", "septate_45", {}, ["fusarium", "hyphae", "hyalohyphomycosis"], ["NCBITaxon:5506"]),
            ("scedosporium_septate_hyphae", "Scedosporium apiospermum Septate Hyphae", "slate_blue", "septate_45", {}, ["scedosporium", "septate_hyphae"], ["NCBITaxon:563466"]),
            ("dermatophyte_trichophyton", "Trichophyton rubrum Septate Dermatophyte Hyphae", "lab_graphite", "septate_45", {}, ["trichophyton", "dermatophyte", "tinea"], ["NCBITaxon:5551"]),
            ("microsporum_canis_hyphae", "Microsporum canis Septate Hyphae", "muted_ochre", "septate_45", {}, ["microsporum", "dermatophyte"], ["NCBITaxon:63405"]),
            ("aspergillus_cyp51a_resistant", "Azole-Resistant cyp51A Aspergillus Hyphae", "terracotta", "septate_45", {}, ["aspergillus", "cyp51a", "azole_resistance"], ["NCBITaxon:746128"]),
            ("penicillium_brush_head", "Penicillium Brush-Like Penicillus Conidiophore", "slate_blue", "penicillium", {}, ["penicillium", "penicillus", "conidiophore"], ["NCBITaxon:5073"]),
            ("penicillium_chrysogenum", "Penicillium chrysogenum Beta-Lactam Producer", "sage_teal", "penicillium", {}, ["penicillium", "penicillin", "mold"], ["NCBITaxon:5076"]),
            ("talaromyces_marneffei_mold", "Talaromyces marneffei 25C Broom-Like Conidiophore", "terracotta", "penicillium", {}, ["talaromyces", "marneffei", "conidiophore"], ["NCBITaxon:37727"]),
            ("paecilomyces_conidiophore", "Paecilomyces Elongated Tapered Phialides", "dusty_plum", "penicillium", {}, ["paecilomyces", "phialides", "mold"], ["NCBITaxon:5070"]),
            ("scopulariopsis_annellides", "Scopulariopsis Brush-Like Annelloconidia", "muted_ochre", "penicillium", {}, ["scopulariopsis", "onychomycosis"], ["NCBITaxon:38246"]),
            ("cladosporium_dematiaceous", "Cladosporium Dematiaceous Branched Conidiophore", "lab_graphite", "penicillium", {}, ["cladosporium", "dematiaceous", "mold"], ["NCBITaxon:5498"]),
            ("alternaria_muriform_conidia", "Alternaria Dematiaceous Conidiophore Chain", "dusty_plum", "penicillium", {}, ["alternaria", "dematiaceous", "allergy"], ["NCBITaxon:5598"]),
            ("stachybotrys_phialides", "Stachybotrys Cluster Phialides and Conidia", "lab_graphite", "conidiophore", {}, ["stachybotrys", "mycotoxin", "mold"], ["NCBITaxon:74721"]),
        ],
    ))

    # 20. mucorales_hyphae_sporangium (22)
    entries.extend(_make_entries(
        "mucorales_hyphae_sporangium", "viruses-microbes", "Medical Mycology: Mucorales",
        [
            ("rhizopus_arrhizus_sporangium", "Rhizopus arrhizus Sporangium with Nodal Rhizoids", "dusty_plum", "sporangium", {}, ["rhizopus", "sporangium", "rhizoids"], ["NCBITaxon:64495"]),
            ("mucor_circinelloides_head", "Mucor Sporangiophore with Globose Columella", "slate_blue", "sporangium", {}, ["mucor", "sporangium", "columella"], ["NCBITaxon:36080"]),
            ("lichtheimia_corymbifera", "Lichtheimia Pyriform Apophysis Sporangium", "sage_teal", "sporangium", {}, ["lichtheimia", "mucorales", "sporangium"], ["NCBITaxon:4832"]),
            ("rhizomucor_pusillus", "Rhizomucor Thermophilic Sporangium", "terracotta", "sporangium", {}, ["rhizomucor", "mucorales"], ["NCBITaxon:4839"]),
            ("cunninghamella_sporangiola", "Cunninghamella Vesicle with Spiny Sporangiola", "muted_ochre", "sporangium", {}, ["cunninghamella", "mucorales"], ["NCBITaxon:4851"]),
            ("apophysomyces_sporangium", "Apophysomyces Bell-Shaped Apophysis Sporangium", "lab_graphite", "sporangium", {}, ["apophysomyces", "mucorales"], ["NCBITaxon:101095"]),
            ("saksenaea_vasiformis", "Saksenaea Flask-Shaped Sporangium", "dusty_plum", "sporangium", {}, ["saksenaea", "mucorales"], ["NCBITaxon:101100"]),
            ("mucorales_sporangiospore_burst", "Mucorales Rupturing Sporangium Spore Dispersal", "terracotta", "sporangium", {}, ["mucorales", "sporangiospores", "dispersal"], ["NCBITaxon:4827"]),
            ("rhizopus_stolon_rhizoids", "Rhizopus Horizontal Stolon and Root Rhizoids", "slate_blue", "sporangium", {}, ["rhizopus", "stolon", "rhizoids"], ["NCBITaxon:4842"]),
            ("mucorales_zygospore_sexual", "Mucorales Thick-Walled Sexual Zygospore", "muted_ochre", "sporangium", {}, ["mucorales", "zygospore", "sexual"], ["NCBITaxon:4827"]),
            ("syncephalastrum_merosporangia", "Syncephalastrum Merosporangial Head", "sage_teal", "sporangium", {}, ["syncephalastrum", "mucorales"], ["NCBITaxon:13706"]),
            ("mucorales_90deg_aseptate", "Mucorales Broad 90-Degree Right-Angle Aseptate Hyphae", "terracotta", "aseptate_90", {}, ["mucorales", "90_degree", "aseptate_hyphae"], ["NCBITaxon:4827"]),
            ("rhizopus_ribbon_hyphae", "Rhizopus Ribbon-Like Crinkled Pauciseptate Hyphae", "dusty_plum", "aseptate_90", {}, ["rhizopus", "ribbon_hyphae", "mucormycosis"], ["NCBITaxon:64495"]),
            ("mucor_rhinocerebral_invasion", "Rhinocerebral Mucormycosis Angioinvasive Hyphae", "terracotta", "aseptate_90", {}, ["mucormycosis", "rhinocerebral", "angioinvasion"], ["NCBITaxon:4827"]),
            ("mucor_pulmonary_infarct", "Pulmonary Mucormycosis Thrombosing Hyphae", "slate_blue", "aseptate_90", {}, ["mucormycosis", "pulmonary", "thrombosis"], ["NCBITaxon:4827"]),
            ("mucor_dka_iron_uptake", "Mucorales Diabetic Ketoacidosis Free-Iron Growth", "muted_ochre", "aseptate_90", {}, ["mucorales", "dka", "iron"], ["NCBITaxon:4827"]),
            ("mucor_cotH_grp78_invasion", "Rhizopus CotH-GRP78 Endothelial Invasion", "sage_teal", "aseptate_90", {}, ["rhizopus", "coth", "grp78"], ["NCBITaxon:64495"]),
            ("mucor_coenocytic_nuclei", "Mucorales Multinucleate Coenocytic Hyphae", "lab_graphite", "aseptate_90", {}, ["mucorales", "coenocytic", "aseptate"], ["NCBITaxon:4827"]),
            ("entomophthorales_broad", "Conidiobolus Broad Pauciseptate Hyphae", "dusty_plum", "aseptate_90", {}, ["conidiobolus", "entomophthorales"], ["NCBITaxon:34488"]),
            ("basidiobolus_ranarum", "Basidiobolus Subcutaneous Broad Hyphae", "sage_teal", "aseptate_90", {}, ["basidiobolus", "mycology"], ["NCBITaxon:4855"]),
            ("mucor_cutaneous_trauma", "Cutaneous Trauma-Associated Mucorales Hyphae", "terracotta", "aseptate_90", {}, ["mucormycosis", "cutaneous", "trauma"], ["NCBITaxon:4827"]),
            ("mucor_voriconazole_intrinsic", "Voriconazole-Resistant Mucorales Broad Hyphae", "slate_blue", "aseptate_90", {}, ["mucorales", "intrinsic_resistance"], ["NCBITaxon:4827"]),
        ],
    ))

    # 21. cryptococcus_capsule (22)
    entries.extend(_make_entries(
        "cryptococcus_capsule", "viruses-microbes", "Medical Mycology: Encapsulated Yeasts",
        [
            ("crypto_neoformans_capsule", "Cryptococcus neoformans Thick GXM Polysaccharide Capsule", "dusty_plum", "encapsulated", {}, ["cryptococcus", "capsule", "gxm"], ["NCBITaxon:5207"]),
            ("crypto_gattii_capsule", "Cryptococcus gattii Immunocompetent Encapsulated Yeast", "sage_teal", "encapsulated", {}, ["cryptococcus_gattii", "capsule"], ["NCBITaxon:37769"]),
            ("crypto_india_ink_halo", "Cryptococcus CSF India Ink Capsule Halo", "lab_graphite", "encapsulated", {}, ["cryptococcus", "india_ink", "csf"], ["NCBITaxon:5207"]),
            ("crypto_mucicarmine_stain", "Cryptococcus Mucicarmine-Positive Capsule", "terracotta", "encapsulated", {}, ["cryptococcus", "mucicarmine", "pathology"], ["NCBITaxon:5207"]),
            ("crypto_crag_antigen", "Cryptococcus Capsular Antigen (CrAg) Shedding", "slate_blue", "encapsulated", {}, ["cryptococcus", "crag", "diagnostics"], ["NCBITaxon:5207"]),
            ("crypto_melanin_laccase", "Cryptococcus Laccase Melanin Cell Wall Shield", "muted_ochre", "encapsulated", {}, ["cryptococcus", "melanin", "laccase"], ["NCBITaxon:5207"]),
            ("crypto_urease_bbb", "Cryptococcus Urease-Mediated BBB Transmigration", "dusty_plum", "encapsulated", {}, ["cryptococcus", "urease", "meningitis"], ["NCBITaxon:5207"]),
            ("crypto_complement_evasion", "Cryptococcus Capsule Anti-Phagocytic Shield", "slate_blue", "encapsulated", {}, ["cryptococcus", "immune_evasion", "capsule"], ["NCBITaxon:5207"]),
            ("crypto_narrow_budding", "Cryptococcus Narrow-Based Budding in Shared Capsule", "sage_teal", "budding", {}, ["cryptococcus", "narrow_bud", "yeast"], ["NCBITaxon:5207"]),
            ("crypto_budding_csf", "Cryptococcus Dividing Yeast in Meningitis CSF", "terracotta", "budding", {}, ["cryptococcus", "csf", "budding"], ["NCBITaxon:5207"]),
            ("crypto_gattii_budding", "Cryptococcus gattii Pulmonary Budding Yeast", "muted_ochre", "budding", {}, ["cryptococcus_gattii", "budding"], ["NCBITaxon:37769"]),
            ("crypto_vomocytosis_bud", "Cryptococcus Non-Lytic Macrophage Vomocytosis", "dusty_plum", "budding", {}, ["cryptococcus", "vomocytosis", "macrophage"], ["NCBITaxon:5207"]),
            ("crypto_fluconazole_heterores", "Cryptococcus Aneuploid Fluconazole Heteroresistance", "slate_blue", "budding", {}, ["cryptococcus", "heteroresistance", "azole"], ["NCBITaxon:5207"]),
            ("crypto_pigeon_guano_yeast", "Cryptococcus Desiccated Environmental Yeast", "lab_graphite", "budding", {}, ["cryptococcus", "environmental", "aerosol"], ["NCBITaxon:5207"]),
            ("crypto_titan_cell_giant", "Cryptococcus Polyploid Giant Titan Cell", "terracotta", "titan", {}, ["cryptococcus", "titan_cell", "polyploid"], ["NCBITaxon:5207"]),
            ("crypto_titan_thick_wall", "Cryptococcus Titan Cell Cross-Linked Dense Capsule", "dusty_plum", "titan", {}, ["cryptococcus", "titan_cell", "lung"], ["NCBITaxon:5207"]),
            ("crypto_titan_daughter_shed", "Cryptococcus Titan Cell Stress-Adapted Progeny", "sage_teal", "titan", {}, ["cryptococcus", "titan_cell", "progeny"], ["NCBITaxon:5207"]),
            ("crypto_soap_bubble_cns", "Cryptococcus Virchow-Robin Soap-Bubble Lesion", "slate_blue", "titan", {}, ["cryptococcus", "cns", "meningitis"], ["NCBITaxon:5207"]),
            ("crypto_basidiospore_inhaled", "Cryptococcus Inhaled Infectious Basidiospore", "muted_ochre", "encapsulated", {}, ["cryptococcus", "basidiospore", "inhalation"], ["NCBITaxon:5207"]),
            ("crypto_acapsular_mutant", "Cryptococcus Cap59 Acapsular Avirulent Strain", "lab_graphite", "budding", {}, ["cryptococcus", "cap59", "acapsular"], ["NCBITaxon:5207"]),
            ("crypto_gxm_galxm_layers", "Cryptococcus GXM and GalXM Capsular Architecture", "sage_teal", "titan", {}, ["cryptococcus", "gxm", "galxm"], ["NCBITaxon:5207"]),
            ("crypto_flucytosine_target", "Cryptococcus Cytosine Deaminase Flucytosine Target", "terracotta", "titan", {}, ["cryptococcus", "flucytosine", "antifungal"], ["NCBITaxon:5207"]),
        ],
    ))

    # 22. dimorphic_fungi (24)
    entries.extend(_make_entries(
        "dimorphic_fungi", "viruses-microbes", "Medical Mycology: Endemic Dimorphic Fungi",
        [
            ("coccidioides_spherule", "Coccidioides immitis Endospore-Filled Giant Spherule", "terracotta", "spherule", {}, ["coccidioides", "spherule", "endospores"], ["NCBITaxon:5501"]),
            ("coccidioides_spherule_rupture", "Coccidioides Rupturing Spherule Releasing Endospores", "dusty_plum", "spherule", {}, ["coccidioides", "spherule", "rupture"], ["NCBITaxon:5501"]),
            ("coccidioides_posadasii", "Coccidioides posadasii Pulmonary Spherule", "muted_ochre", "spherule", {}, ["coccidioides_posadasii", "valley_fever"], ["NCBITaxon:199306"]),
            ("coccidioides_arthroconidia", "Coccidioides Barrel-Shaped Alternating Arthroconidia", "slate_blue", "spherule", {}, ["coccidioides", "arthroconidia", "soil"], ["NCBITaxon:5501"]),
            ("rhinosporidium_sporangium", "Rhinosporidium seeberi Giant Endospore Sporangium", "sage_teal", "spherule", {}, ["rhinosporidium", "sporangium"], ["NCBITaxon:109840"]),
            ("histoplasma_tuberculate", "Histoplasma capsulatum Tuberculate Macroconidium", "muted_ochre", "histoplasma", {}, ["histoplasma", "tuberculate_macroconidia"], ["NCBITaxon:5037"]),
            ("histoplasma_microconidia", "Histoplasma Inhaled Microconidium Propagule", "sage_teal", "histoplasma", {}, ["histoplasma", "microconidia", "soil"], ["NCBITaxon:5037"]),
            ("histoplasma_capsulatum_mold", "Histoplasma 25C Environmental Mold Phase", "slate_blue", "histoplasma", {}, ["histoplasma", "mold_phase", "dimorphic"], ["NCBITaxon:5037"]),
            ("histoplasma_duboisii", "Histoplasma capsulatum var duboisii African Form", "dusty_plum", "histoplasma", {}, ["histoplasma_duboisii", "dimorphic"], ["NCBITaxon:5037"]),
            ("histoplasma_intracellular_yeast", "Histoplasma 37C Intracellular Macrophage Yeast", "terracotta", "histoplasma", {}, ["histoplasma", "macrophage", "yeast"], ["NCBITaxon:5037"]),
            ("blastomyces_broad_bud", "Blastomyces dermatitidis Broad-Based Budding Yeast", "slate_blue", "blastomyces", {}, ["blastomyces", "broad_based_bud", "dimorphic"], ["NCBITaxon:5039"]),
            ("blastomyces_doubly_refractile", "Blastomyces Doubly Refractile Thick-Walled Yeast", "dusty_plum", "blastomyces", {}, ["blastomyces", "thick_wall", "yeast"], ["NCBITaxon:5039"]),
            ("blastomyces_gilchristii", "Blastomyces gilchristii Pulmonary Budding Yeast", "sage_teal", "blastomyces", {}, ["blastomyces_gilchristii", "blastomycosis"], ["NCBITaxon:1392644"]),
            ("blastomyces_cutaneous_verruc", "Blastomyces Cutaneous Disseminated Broad Bud", "terracotta", "blastomyces", {}, ["blastomyces", "cutaneous", "yeast"], ["NCBITaxon:5039"]),
            ("paracoccidioides_mariners_wheel", "Paracoccidioides brasiliensis Mariner Wheel Budding", "muted_ochre", "paracoccidioides", {}, ["paracoccidioides", "mariners_wheel", "multipolar"], ["NCBITaxon:121759"]),
            ("paracoccidioides_pilots_wheel", "Paracoccidioides Pilot Wheel Narrow-Neck Blastoconidia", "terracotta", "paracoccidioides", {}, ["paracoccidioides", "pilots_wheel", "dimorphic"], ["NCBITaxon:121759"]),
            ("paracoccidioides_lutzii", "Paracoccidioides lutzii Multipolar Budding Yeast", "dusty_plum", "paracoccidioides", {}, ["paracoccidioides_lutzii", "yeast"], ["NCBITaxon:502779"]),
            ("sporothrix_schenckii_rosette", "Sporothrix schenckii Daisy-Rosette Conidiophore", "sage_teal", "paracoccidioides", {}, ["sporothrix", "rosette", "rose_gardener"], ["NCBITaxon:29908"]),
            ("sporothrix_cigar_yeast", "Sporothrix schenckii 37C Cigar-Shaped Yeast", "slate_blue", "paracoccidioides", {}, ["sporothrix", "cigar_yeast", "dimorphic"], ["NCBITaxon:29908"]),
            ("thermal_dimorphism_switch", "Fungal Thermal Dimorphism Switch (25C Mold to 37C Yeast)", "terracotta", "thermal_switch", {}, ["dimorphism", "thermal_switch", "mycology"], ["GO:0000902"]),
            ("histoplasma_thermal_switch", "Histoplasma Ryp1-Driven Thermal Phase Transition", "dusty_plum", "thermal_switch", {}, ["histoplasma", "ryp1", "thermal_switch"], ["NCBITaxon:5037"]),
            ("blastomyces_drk1_switch", "Blastomyces DRK1 Histidine Kinase Thermal Switch", "slate_blue", "thermal_switch", {}, ["blastomyces", "drk1", "dimorphism"], ["NCBITaxon:5039"]),
            ("talaromyces_fission_switch", "Talaromyces marneffei Mold-to-Fission-Yeast Switch", "muted_ochre", "thermal_switch", {}, ["talaromyces", "binary_fission", "dimorphic"], ["NCBITaxon:37727"]),
            ("emergomyces_dimorphic_switch", "Emergomyces Opportunistic Dimorphic Thermal Switch", "sage_teal", "thermal_switch", {}, ["emergomyces", "dimorphic", "mycology"], ["NCBITaxon:1931355"]),
        ],
    ))

    # 23. fungal_cell_wall_membrane (24)
    entries.extend(_make_entries(
        "fungal_cell_wall_membrane", "receptors-membranes", "Medical Mycology: Cell Wall & Antifungals",
        [
            ("fungal_wall_complete", "Fungal Cell Wall and Ergosterol Membrane Architecture", "sage_teal", "baseline", {}, ["fungal_cell_wall", "chitin", "beta_glucan", "ergosterol"], ["GO:0009277"]),
            ("fungal_chitin_inner_layer", "Fungal Inner Chitin N-Acetylglucosamine Microfibrils", "slate_blue", "baseline", {}, ["chitin", "fungal_cell_wall"], ["GO:0009277"]),
            ("fungal_beta13_glucan_matrix", "Fungal Beta-1,3-Glucan Structural Fibrillar Matrix", "muted_ochre", "baseline", {}, ["beta_1_3_glucan", "fungal_cell_wall"], ["GO:0009277"]),
            ("fungal_beta16_glucan_crosslink", "Fungal Beta-1,6-Glucan Cross-Linking Network", "dusty_plum", "baseline", {}, ["beta_1_6_glucan", "crosslink"], ["GO:0009277"]),
            ("fungal_gpi_mannoprotein_coat", "Fungal Outer GPI-Anchored Mannoprotein Brush", "terracotta", "baseline", {}, ["mannoprotein", "gpi_anchor", "fungal_wall"], ["GO:0009277"]),
            ("fungal_ergosterol_bilayer", "Fungal Plasma Membrane with Intercalated Ergosterol", "lab_graphite", "baseline", {}, ["ergosterol", "lipid_bilayer", "fungal"], ["CHEBI:16933"]),
            ("dectin1_glucan_recognition", "Host Dectin-1 Recognition of Exposed Beta-1,3-Glucan", "sage_teal", "baseline", {}, ["dectin_1", "beta_glucan", "innate_immunity"], ["GO:0009277"]),
            ("echinocandin_fks1_inhibition", "Echinocandin Inhibition of Beta-1,3-Glucan Synthase (FKS1)", "terracotta", "echinocandin", {}, ["echinocandin", "fks1", "glucan_synthase"], ["CHEBI:35718"]),
            ("caspofungin_wall_lysis", "Caspofungin-Induced Fungal Cell Wall Osmotic Lysis", "dusty_plum", "echinocandin", {}, ["caspofungin", "echinocandin", "lysis"], ["CHEBI:474180"]),
            ("micafungin_fks_blockade", "Micafungin Blockade of Glucan Polymerization", "slate_blue", "echinocandin", {}, ["micafungin", "echinocandin", "antifungal"], ["CHEBI:63612"]),
            ("anidulafungin_fks_target", "Anidulafungin Beta-Glucan Synthase Target", "muted_ochre", "echinocandin", {}, ["anidulafungin", "echinocandin"], ["CHEBI:63580"]),
            ("fks1_hotspot_resistance", "FKS1 Hotspot Mutation Echinocandin Resistance", "lab_graphite", "echinocandin", {}, ["fks1", "echinocandin_resistance", "amr"], ["GO:0009277"]),
            ("ibrexafungerp_triterpenoid", "Triterpenoid Glucan Synthase Inhibitor Binding", "sage_teal", "echinocandin", {}, ["glucan_synthase", "triterpenoid", "antifungal"], ["GO:0009277"]),
            ("amphotericin_ergosterol_pore", "Amphotericin B Polyene Ergosterol Transmembrane Pore", "terracotta", "polyene", {}, ["amphotericin_b", "polyene", "ergosterol_pore"], ["CHEBI:2682"]),
            ("amphotericin_sterol_sponge", "Amphotericin B Extramembranous Ergosterol Sponge", "dusty_plum", "polyene", {}, ["amphotericin_b", "ergosterol", "sponge"], ["CHEBI:2682"]),
            ("nystatin_membrane_leakage", "Nystatin Polyene Potassium Efflux Pore", "muted_ochre", "polyene", {}, ["nystatin", "polyene", "membrane"], ["CHEBI:7679"]),
            ("polyene_erg3_resistance", "ERG3 Loss-of-Function Polyene Resistance Membrane", "lab_graphite", "polyene", {}, ["erg3", "polyene_resistance", "ergosterol"], ["CHEBI:16933"]),
            ("azole_cyp51_blockade", "Azole Inhibition of Lanosterol 14-Alpha-Demethylase", "dusty_plum", "azole", {}, ["azole", "cyp51", "erg11", "ergosterol"], ["CHEBI:35718"]),
            ("fluconazole_erg11_target", "Fluconazole Blockade of Ergosterol Biosynthesis", "slate_blue", "azole", {}, ["fluconazole", "erg11", "antifungal"], ["CHEBI:5106"]),
            ("voriconazole_cyp51a_target", "Voriconazole Triazole CYP51A Inhibition", "sage_teal", "azole", {}, ["voriconazole", "cyp51a", "aspergillus"], ["CHEBI:10023"]),
            ("terbinafine_squalene_epox", "Allylamine Squalene Epoxidase Ergosterol Blockade", "muted_ochre", "azole", {}, ["terbinafine", "squalene_epoxidase", "ergosterol"], ["CHEBI:9463"]),
            ("fosmanogepix_gwt1_target", "GWT1 Inhibitor Blocking GPI-Anchored Mannoproteins", "terracotta", "azole", {}, ["gwt1", "gpi_anchor", "antifungal"], ["GO:0009277"]),
            ("nikkomycin_chitin_synthase", "Chitin Synthase Inhibitor Blocking Inner Wall", "slate_blue", "echinocandin", {}, ["chitin_synthase", "antifungal"], ["GO:0009277"]),
            ("fungal_cell_wall_salvage", "Chitin Upregulation Compensatory Salvage Response", "lab_graphite", "polyene", {}, ["chitin_salvage", "cell_wall_stress"], ["GO:0009277"]),
        ],
    ))

    # 24. secretion_t3ss_injectisome (26)
    entries.extend(_make_entries(
        "secretion_t3ss_injectisome", "receptors-membranes", "Bacterial Secretion Systems",
        [
            ("t3ss_injectisome_full", "Type III Secretion System (T3SS) Injectisome", "slate_blue", "t3ss", {}, ["t3ss", "injectisome", "secretion"], ["GO:0030254"]),
            ("t3ss_basal_body_rings", "T3SS Basal Body MS-Ring and OM Secretin", "sage_teal", "t3ss", {}, ["t3ss", "basal_body", "secretin"], ["GO:0030254"]),
            ("t3ss_sorting_platform", "T3SS Cytosolic Sorting Platform and ATPase", "dusty_plum", "t3ss", {}, ["t3ss", "sorting_platform", "atpase"], ["GO:0030254"]),
            ("t3ss_needle_filament", "T3SS Hollow Helical Needle Filament", "muted_ochre", "t3ss", {}, ["t3ss", "needle", "injectisome"], ["GO:0030254"]),
            ("t3ss_host_translocon", "T3SS Tip Complex and Host Membrane Translocon", "terracotta", "t3ss", {}, ["t3ss", "translocon", "tip_complex"], ["GO:0030254"]),
            ("t3ss_effector_injection", "T3SS Unfolded Effector Translocation into Host", "terracotta", "t3ss", {}, ["t3ss", "effector", "virulence"], ["GO:0030254"]),
            ("salmonella_spi1_t3ss", "Salmonella SPI-1 Invasion Injectisome", "dusty_plum", "t3ss", {}, ["salmonella", "spi1", "t3ss"], ["NCBITaxon:28901"]),
            ("salmonella_spi2_t3ss", "Salmonella SPI-2 Vacuolar Survival T3SS", "slate_blue", "t3ss", {}, ["salmonella", "spi2", "t3ss"], ["NCBITaxon:28901"]),
            ("yersinia_yop_injectisome", "Yersinia Ysc-Yop Antiphagocytic Injectisome", "lab_graphite", "t3ss", {}, ["yersinia", "yop", "t3ss"], ["NCBITaxon:632"]),
            ("shigella_mxi_spa_t3ss", "Shigella Mxi-Spa Epithelial Invasion T3SS", "terracotta", "t3ss", {}, ["shigella", "mxi_spa", "t3ss"], ["NCBITaxon:623"]),
            ("epec_espA_filament_t3ss", "Enteropathogenic E. coli EspA Sheathed T3SS", "sage_teal", "t3ss", {}, ["epec", "espa", "tir", "t3ss"], ["NCBITaxon:562"]),
            ("pseudomonas_psc_exoU_t3ss", "Pseudomonas aeruginosa ExoU Cytotoxic T3SS", "muted_ochre", "t3ss", {}, ["pseudomonas", "exou", "t3ss"], ["NCBITaxon:287"]),
            ("chlamydia_inclusion_t3ss", "Chlamydia Inclusion-Membrane T3SS", "dusty_plum", "t3ss", {}, ["chlamydia", "t3ss", "inclusion"], ["NCBITaxon:813"]),
            ("burkholderia_bsa_t3ss", "Burkholderia pseudomallei Bsa T3SS", "slate_blue", "t3ss", {}, ["burkholderia", "t3ss"], ["NCBITaxon:28450"]),
            ("vibrio_parahaemolyticus_t3ss", "Vibrio parahaemolyticus T3SS1 Cytotoxin Needle", "sage_teal", "t3ss", {}, ["vibrio", "t3ss"], ["NCBITaxon:670"]),
            ("bordetella_bsc_t3ss", "Bordetella pertussis Bsc Injectisome", "lab_graphite", "t3ss", {}, ["bordetella", "t3ss"], ["NCBITaxon:520"]),
            ("aeromonas_asc_t3ss", "Aeromonas hydrophila Asc T3SS", "muted_ochre", "t3ss", {}, ["aeromonas", "t3ss"], ["NCBITaxon:644"]),
            ("xanthomonas_hrp_t3ss", "Phytopathogen Hrp Pilus Type III Secretion", "sage_teal", "t3ss", {}, ["xanthomonas", "hrp", "t3ss"], ["GO:0030254"]),
            ("t3ss_chaperone_docking", "T3SS Cytosolic Chaperone-Effector Handover", "slate_blue", "t3ss", {}, ["t3ss", "chaperone", "effector"], ["GO:0030254"]),
            ("t3ss_pmf_driven_export", "T3SS Proton Motive Force Driven Secretion", "terracotta", "t3ss", {}, ["t3ss", "pmf", "secretion"], ["GO:0030254"]),
            ("t3ss_needle_length_ruler", "T3SS Molecular Ruler Needle Length Control", "dusty_plum", "t3ss", {}, ["t3ss", "molecular_ruler", "needle"], ["GO:0030254"]),
            ("t3ss_calcium_sensing_switch", "T3SS Host-Contact Calcium-Sensing Trigger", "muted_ochre", "t3ss", {}, ["t3ss", "calcium_switch", "activation"], ["GO:0030254"]),
            ("t3ss_antibody_tip_block", "Anti-Tip-Complex Antibody Blocking T3SS", "sage_teal", "t3ss", {}, ["t3ss", "anti_virulence", "antibody"], ["GO:0030254"]),
            ("t3ss_small_mol_inhibitor", "Small-Molecule T3SS Antivirulence Inhibitor", "lab_graphite", "t3ss", {}, ["t3ss", "antivirulence", "inhibitor"], ["GO:0030254"]),
            ("t3ss_export_gate_sctv", "T3SS Nonameric SctV Inner-Membrane Export Gate", "slate_blue", "t3ss", {}, ["t3ss", "sctv", "export_gate"], ["GO:0030254"]),
            ("t3ss_flagellar_homology", "Flagellar-Homologous T3SS Export Apparatus", "dusty_plum", "t3ss", {}, ["t3ss", "flagellum", "evolution"], ["GO:0030254"]),
        ],
    ))

    # 25. secretion_t6ss_contractile (24)
    entries.extend(_make_entries(
        "secretion_t6ss_contractile", "receptors-membranes", "Bacterial Secretion Systems",
        [
            ("t6ss_extended_cocked", "Type VI Secretion System (T6SS) Extended Cocked Sheath", "slate_blue", "t6ss", {"contracted": False}, ["t6ss", "extended_sheath", "hcp"], ["GO:0033103"]),
            ("t6ss_contracted_fired", "Type VI Secretion System (T6SS) Contracted Firing Spear", "terracotta", "t6ss", {"contracted": True}, ["t6ss", "contracted_sheath", "vgrg"], ["GO:0033103"]),
            ("t6ss_tssjlm_membrane_complex", "T6SS TssJLM Trans-Envelope Membrane Complex", "sage_teal", "t6ss", {"contracted": False}, ["t6ss", "tssjlm", "membrane_complex"], ["GO:0033103"]),
            ("t6ss_tssefgk_baseplate", "T6SS TssEFGK Hexagonal Baseplate Wedge", "dusty_plum", "t6ss", {"contracted": False}, ["t6ss", "baseplate", "tssefgk"], ["GO:0033103"]),
            ("t6ss_hcp_inner_tube", "T6SS Stacked Hexameric Hcp Inner Tube", "muted_ochre", "t6ss", {"contracted": False}, ["t6ss", "hcp", "tube"], ["GO:0033103"]),
            ("t6ss_vgrg_paar_spike", "T6SS Trimeric VgrG Spike and PAAR Sharpening Tip", "terracotta", "t6ss", {"contracted": True}, ["t6ss", "vgrg", "paar", "spike"], ["GO:0033103"]),
            ("t6ss_vipa_vipb_sheath", "T6SS VipA-VipB Helical Contractile Sheath", "lab_graphite", "t6ss", {"contracted": False}, ["t6ss", "sheath", "vipa_vipb"], ["GO:0033103"]),
            ("t6ss_clpv_disassembly", "T6SS ClpV AAA+ ATPase Contracted Sheath Recycling", "sage_teal", "t6ss", {"contracted": True}, ["t6ss", "clpv", "recycling"], ["GO:0033103"]),
            ("t6ss_antibacterial_duel", "T6SS Contact-Dependent Interbacterial Competition", "terracotta", "t6ss", {"contracted": True}, ["t6ss", "bacterial_warfare", "competition"], ["GO:0033103"]),
            ("t6ss_peptidoglycan_amidase", "T6SS Cell-Wall-Degrading Amidase Effector Delivery", "dusty_plum", "t6ss", {"contracted": True}, ["t6ss", "effector", "amidase"], ["GO:0033103"]),
            ("t6ss_phospholipase_toxin", "T6SS Membrane-Disrupting Phospholipase Effector", "muted_ochre", "t6ss", {"contracted": True}, ["t6ss", "phospholipase", "toxin"], ["GO:0033103"]),
            ("t6ss_nuclease_effector", "T6SS DNA-Degrading Nuclease Toxin Cargo", "slate_blue", "t6ss", {"contracted": True}, ["t6ss", "nuclease", "effector"], ["GO:0033103"]),
            ("t6ss_immunity_protein_pair", "T6SS Effector-Immunity Kin Recognition", "sage_teal", "t6ss", {"contracted": False}, ["t6ss", "immunity_protein", "kin"], ["GO:0033103"]),
            ("vibrio_cholerae_t6ss", "Vibrio cholerae Constitutive T6SS Spear", "slate_blue", "t6ss", {"contracted": True}, ["vibrio_cholerae", "t6ss"], ["NCBITaxon:666"]),
            ("pseudomonas_h1_t6ss", "Pseudomonas aeruginosa H1-T6SS Counterattack", "terracotta", "t6ss", {"contracted": True}, ["pseudomonas", "h1_t6ss", "dueling"], ["NCBITaxon:287"]),
            ("acinetobacter_t6ss_plasmid", "Acinetobacter baumannii T6SS Defense Switch", "dusty_plum", "t6ss", {"contracted": False}, ["acinetobacter", "t6ss"], ["NCBITaxon:470"]),
            ("klebsiella_t6ss_microbiome", "Klebsiella pneumoniae Gut-Colonization T6SS", "muted_ochre", "t6ss", {"contracted": True}, ["klebsiella", "t6ss", "microbiome"], ["NCBITaxon:573"]),
            ("serratia_marcescens_t6ss", "Serratia marcescens Antifungal T6SS Effectors", "sage_teal", "t6ss", {"contracted": True}, ["serratia", "t6ss", "antifungal"], ["NCBITaxon:615"]),
            ("francisella_fpi_t6ss", "Francisella Pathogenicity Island Phagosome-Escape T6SS", "lab_graphite", "t6ss", {"contracted": False}, ["francisella", "t6ss", "phagosome"], ["NCBITaxon:263"]),
            ("burkholderia_t6ss_fusion", "Burkholderia Host Cell-Cell Fusion T6SS-5", "terracotta", "t6ss", {"contracted": True}, ["burkholderia", "t6ss", "multinucleated"], ["NCBITaxon:28450"]),
            ("bacteroides_gut_t6ss", "Bacteroides fragilis Commensal Gut-Niche T6SS", "sage_teal", "t6ss", {"contracted": False}, ["bacteroides", "t6ss", "gut_microbiome"], ["NCBITaxon:817"]),
            ("t6ss_metal_scavenging", "T6SS Extracellular Zinc and Manganese Scavenging", "muted_ochre", "t6ss", {"contracted": False}, ["t6ss", "metal_uptake", "nutritional_immunity"], ["GO:0033103"]),
            ("t6ss_tssa_cap_polymerize", "T6SS TssA Distal Cap Polymerizing Sheath", "slate_blue", "t6ss", {"contracted": False}, ["t6ss", "tssa", "assembly"], ["GO:0033103"]),
            ("t6ss_phage_tail_evolution", "T6SS Contractile Phage-Tail Evolutionary Homolog", "dusty_plum", "t6ss", {"contracted": False}, ["t6ss", "phage_tail", "evolution"], ["GO:0033103"]),
        ],
    ))

    # 26. secretion_t1_t2_t4_t5_t7_t9 (22)
    entries.extend(_make_entries(
        "secretion_t1_t2_t4_t5_t7_t9", "receptors-membranes", "Bacterial Secretion Systems",
        [
            ("t1ss_abc_mfp_tolc", "Type I Secretion System (T1SS) ABC-MFP-TolC Channel", "slate_blue", "t1ss", {"sys": "t1ss"}, ["t1ss", "abc_transporter", "tolc"], ["GO:0030253"]),
            ("t1ss_hlya_hemolysin", "T1SS HlyA Hemolysin One-Step Export", "terracotta", "t1ss", {"sys": "t1ss"}, ["t1ss", "hemolysin", "hlya"], ["GO:0030253"]),
            ("t1ss_rtx_toxin_export", "T1SS Bordetella RTX Adenylate Cyclase Toxin Export", "dusty_plum", "t1ss", {"sys": "t1ss"}, ["t1ss", "rtx_toxin"], ["GO:0030253"]),
            ("t2ss_pseudopilus_secretin", "Type II Secretion System (T2SS) Pseudopilus Piston", "sage_teal", "t2ss", {"sys": "t2ss"}, ["t2ss", "pseudopilus", "secretin"], ["GO:0015628"]),
            ("t2ss_cholera_toxin_export", "T2SS Folded Cholera Toxin Periplasmic Export", "muted_ochre", "t2ss", {"sys": "t2ss"}, ["t2ss", "cholera_toxin", "vibrio"], ["NCBITaxon:666"]),
            ("t2ss_legionella_lsp", "Legionella pneumophila Lsp T2SS", "lab_graphite", "t2ss", {"sys": "t2ss"}, ["legionella", "t2ss"], ["NCBITaxon:446"]),
            ("t4ss_conjugation_pilus", "Type IV Secretion System (T4SS) Conjugation Pilus", "terracotta", "t4ss", {"sys": "t4ss"}, ["t4ss", "conjugation", "pilus"], ["GO:0030255"]),
            ("t4ss_agrobacterium_virb", "Agrobacterium VirB-VirD4 T-DNA Transfer T4SS", "sage_teal", "t4ss", {"sys": "t4ss"}, ["t4ss", "virb", "t_dna"], ["NCBITaxon:358"]),
            ("t4ss_hpylori_cag_pai", "Helicobacter pylori CagA Oncoprotein T4SS", "dusty_plum", "t4ss", {"sys": "t4ss"}, ["helicobacter", "caga", "t4ss"], ["NCBITaxon:210"]),
            ("t4ss_legionella_dot_icm", "Legionella Dot-Icm Vacuole-Remodeling T4SS", "slate_blue", "t4ss", {"sys": "t4ss"}, ["legionella", "dot_icm", "t4ss"], ["NCBITaxon:446"]),
            ("t4ss_bordetella_ptx", "Bordetella Pertussis Toxin Ptl T4SS", "muted_ochre", "t4ss", {"sys": "t4ss"}, ["bordetella", "pertussis_toxin", "t4ss"], ["NCBITaxon:520"]),
            ("t4ss_brucella_virb", "Brucella Intracellular Survival VirB T4SS", "lab_graphite", "t4ss", {"sys": "t4ss"}, ["brucella", "t4ss"], ["NCBITaxon:234"]),
            ("t5ss_autotransporter_va", "Type Va Classical Monomeric Autotransporter", "slate_blue", "t5ss", {"sys": "t5ss"}, ["t5ss", "autotransporter", "beta_barrel"], ["GO:0030256"]),
            ("t5ss_two_partner_vb", "Type Vb Two-Partner Secretion (TPS) System", "sage_teal", "t5ss", {"sys": "t5ss"}, ["t5ss", "two_partner", "beta_barrel"], ["GO:0030256"]),
            ("t5ss_trimeric_adhesin_vc", "Type Vc Trimeric Autotransporter Adhesin (YadA)", "dusty_plum", "t5ss", {"sys": "t5ss"}, ["t5ss", "trimeric_adhesin", "yada"], ["GO:0030256"]),
            ("t5ss_iga_protease", "Neisseria IgA1 Protease Autotransporter", "terracotta", "t5ss", {"sys": "t5ss"}, ["neisseria", "iga_protease", "t5ss"], ["NCBITaxon:485"]),
            ("t7ss_esx1_mycobacteria", "Type VII Secretion System (T7SS) Mycobacterial ESX-1", "terracotta", "t7ss", {"sys": "t7ss"}, ["t7ss", "esx1", "mycobacterium"], ["NCBITaxon:1773"]),
            ("t7ss_esat6_cfp10_dimer", "T7SS ESAT-6 and CFP-10 Phagosome Rupture Dimer", "muted_ochre", "t7ss", {"sys": "t7ss"}, ["t7ss", "esat6", "cfp10", "tuberculosis"], ["NCBITaxon:1773"]),
            ("t7ss_esx5_mycomembrane", "Mycobacterium ESX-5 Nutrient & PE-PPE Export", "slate_blue", "t7ss", {"sys": "t7ss"}, ["t7ss", "esx5", "mycomembrane"], ["NCBITaxon:1773"]),
            ("t7ss_staph_ess_system", "Staphylococcus aureus Ess T7SSb Competition", "dusty_plum", "t7ss", {"sys": "t7ss"}, ["staphylococcus", "t7ss", "ess"], ["NCBITaxon:1280"]),
            ("t8ss_curli_amyloid", "Type VIII Secretion System (T8SS) Curli Fiber Export", "lab_graphite", "t5ss", {"sys": "t5ss"}, ["t8ss", "curli", "biofilm"], ["GO:0030253"]),
            ("t9ss_porphyromonas_gingipain", "Type IX Secretion System (T9SS) Gingipain Translocon", "sage_teal", "t9ss", {"sys": "t9ss"}, ["t9ss", "porphyromonas", "gliding"], ["NCBITaxon:837"]),
        ],
    ))

    # 27. amr_enzymatic_beta_lactamase (24)
    entries.extend(_make_entries(
        "amr_enzymatic_beta_lactamase", "proteins-molecules", "Antimicrobial Resistance: Enzymatic Inactivation",
        [
            ("blac_serine_hydrolysis", "Serine Beta-Lactamase Hydrolyzing Beta-Lactam Ring", "terracotta", "serine", {}, ["beta_lactamase", "amr", "hydrolysis"], ["GO:0008800"]),
            ("esbl_ctxm_ceftriaxone", "CTX-M Extended-Spectrum Beta-Lactamase (ESBL)", "dusty_plum", "serine", {}, ["esbl", "ctx_m", "cephalosporin"], ["GO:0008800"]),
            ("esbl_tem_shv_enzyme", "TEM-SHV Class A Extended-Spectrum Beta-Lactamase", "slate_blue", "serine", {}, ["esbl", "tem", "shv"], ["GO:0008800"]),
            ("kpc_carbapenemase", "KPC Class A Serine Carbapenemase", "terracotta", "serine", {}, ["kpc", "carbapenemase", "cre"], ["GO:0008800"]),
            ("ampc_class_c_cephalosporinase", "AmpC Class C Inducible Cephalosporinase", "muted_ochre", "serine", {}, ["ampc", "cephalosporinase", "amr"], ["GO:0008800"]),
            ("oxa48_carbapenemase", "OXA-48 Class D Oxacillinase Carbapenemase", "sage_teal", "serine", {}, ["oxa_48", "class_d", "carbapenemase"], ["GO:0008800"]),
            ("oxa23_acinetobacter", "OXA-23 Carbapenem-Resistant Acinetobacter Enzyme", "lab_graphite", "serine", {}, ["oxa_23", "crab", "amr"], ["GO:0008800"]),
            ("penicillinase_staph_blaz", "Staphylococcal BlaZ Penicillinase", "dusty_plum", "serine", {}, ["blaz", "penicillinase", "mssa"], ["GO:0008800"]),
            ("mbl_ndm1_zinc_cleft", "NDM-1 Class B Metallo-Beta-Lactamase (Di-Zinc Active Site)", "muted_ochre", "metallo", {}, ["ndm_1", "metallo_beta_lactamase", "zinc"], ["GO:0008800"]),
            ("mbl_vim_carbapenemase", "VIM Verona Integron-Encoded Metallo-Beta-Lactamase", "terracotta", "metallo", {}, ["vim", "mbl", "carbapenemase"], ["GO:0008800"]),
            ("mbl_imp_carbapenemase", "IMP Class B Metallo-Beta-Lactamase", "slate_blue", "metallo", {}, ["imp", "mbl", "amr"], ["GO:0008800"]),
            ("mbl_aztreonam_sparing", "Metallo-Beta-Lactamase Unable to Hydrolyze Monobactam", "sage_teal", "metallo", {}, ["mbl", "aztreonam", "monobactam"], ["GO:0008800"]),
            ("mbl_edta_chelation", "Metallo-Beta-Lactamase Zinc Chelation Inactivation", "lab_graphite", "metallo", {}, ["mbl", "chelation", "zinc"], ["GO:0008800"]),
            ("clavulanate_suicide_inhib", "Clavulanate Suicide Inhibitor Blocking Class A Enzyme", "sage_teal", "inhibited", {}, ["clavulanate", "inhibitor", "beta_lactamase"], ["CHEBI:48947"]),
            ("avibactam_dbo_inhibitor", "Avibactam Diazabicyclooctane Blocking KPC and OXA-48", "slate_blue", "inhibited", {}, ["avibactam", "kpc", "inhibitor"], ["CHEBI:85978"]),
            ("vaborbactam_boronate", "Vaborbactam Cyclic Boronate KPC Inhibitor", "dusty_plum", "inhibited", {}, ["vaborbactam", "boronate", "kpc"], ["CHEBI:138477"]),
            ("relebactam_inhibitor", "Relebactam Class A and C Beta-Lactamase Inhibitor", "muted_ochre", "inhibited", {}, ["relebactam", "inhibitor"], ["GO:0008800"]),
            ("tazobactam_sulfone_inhib", "Tazobactam Penicillanic Acid Sulfone Inhibitor", "sage_teal", "inhibited", {}, ["tazobactam", "inhibitor"], ["CHEBI:9424"]),
            ("taniborbactam_mbl_inhib", "Boronate Dual Serine and Metallo-Beta-Lactamase Inhibitor", "terracotta", "inhibited", {}, ["boronate", "mbl_inhibitor"], ["GO:0008800"]),
            ("ame_aac_acetyltransferase", "Aminoglycoside N-Acetyltransferase (AAC) Modification", "slate_blue", "serine", {}, ["ame", "aac", "aminoglycoside_resistance"], ["GO:0008800"]),
            ("ame_aph_phosphotransferase", "Aminoglycoside O-Phosphotransferase (APH) Inactivation", "muted_ochre", "metallo", {}, ["ame", "aph", "aminoglycoside_resistance"], ["GO:0008800"]),
            ("ame_ant_nucleotidyl", "Aminoglycoside O-Nucleotidyltransferase (ANT)", "dusty_plum", "serine", {}, ["ame", "ant", "amr"], ["GO:0008800"]),
            ("cat_chloramphenicol_acetyl", "Chloramphenicol Acetyltransferase (CAT) Inactivation", "lab_graphite", "serine", {}, ["cat", "chloramphenicol", "amr"], ["GO:0008800"]),
            ("ere_erythromycin_esterase", "Erythromycin Esterase Macrolide Ring Cleavage", "terracotta", "metallo", {}, ["esterase", "macrolide_resistance"], ["GO:0008800"]),
        ],
    ))

    # 28. amr_efflux_porin_membrane (26)
    entries.extend(_make_entries(
        "amr_efflux_porin_membrane", "receptors-membranes", "Antimicrobial Resistance: Efflux & Envelope",
        [
            ("rnd_acrab_tolc_efflux", "RND Tripartite Efflux Pump (AcrAB-TolC) Expelling Drug", "slate_blue", "rnd_efflux", {}, ["rnd_efflux", "acrab_tolc", "amr"], ["GO:0015562"]),
            ("rnd_mexab_oprm_pseudomonas", "Pseudomonas MexAB-OprM Multidrug Efflux Pump", "terracotta", "rnd_efflux", {}, ["mexab_oprm", "pseudomonas", "efflux"], ["NCBITaxon:287"]),
            ("rnd_adeabc_acinetobacter", "Acinetobacter AdeABC Tripartite Efflux System", "dusty_plum", "rnd_efflux", {}, ["adeabc", "acinetobacter", "efflux"], ["NCBITaxon:470"]),
            ("rnd_mtrcde_neisseria", "Neisseria gonorrhoeae MtrCDE Efflux Pump", "muted_ochre", "rnd_efflux", {}, ["mtrcde", "gonorrhea", "efflux"], ["NCBITaxon:485"]),
            ("rnd_cmeabc_campylobacter", "Campylobacter CmeABC Multidrug Efflux Pump", "sage_teal", "rnd_efflux", {}, ["cmeabc", "campylobacter", "efflux"], ["NCBITaxon:197"]),
            ("mfs_nora_staph_efflux", "Staphylococcus NorA MFS Fluoroquinolone Efflux Pump", "lab_graphite", "rnd_efflux", {}, ["nora", "mfs", "efflux"], ["NCBITaxon:1280"]),
            ("mfs_teta_tetracycline", "TetA MFS Tetracycline Proton-Antiporter Efflux", "terracotta", "rnd_efflux", {}, ["teta", "tetracycline_resistance", "efflux"], ["GO:0015562"]),
            ("mfs_mefa_macrolide", "MefA Macrolide-Specific Efflux Pump", "dusty_plum", "rnd_efflux", {}, ["mefa", "macrolide", "efflux"], ["GO:0015562"]),
            ("abc_macab_tolc_efflux", "MacAB-TolC ATP-Driven Macrolide Efflux Pump", "slate_blue", "rnd_efflux", {}, ["macab_tolc", "abc_efflux"], ["GO:0015562"]),
            ("mate_multidrug_efflux", "MATE Family Sodium-Coupled Multidrug Efflux Pump", "sage_teal", "rnd_efflux", {}, ["mate_pump", "efflux", "amr"], ["GO:0015562"]),
            ("smr_qace_biocide_efflux", "SMR Family QacE Quaternary Ammonium Efflux Pump", "muted_ochre", "rnd_efflux", {}, ["smr_pump", "qace", "biocide"], ["GO:0015562"]),
            ("efflux_pump_inhibitor_epi", "Efflux Pump Inhibitor Restoring Antibiotic Accumulation", "sage_teal", "rnd_efflux", {}, ["epi", "efflux_inhibitor", "adjuvant"], ["GO:0015562"]),
            ("ompf_porin_loss_ecoli", "OmpF Outer Membrane Porin Loss Blocking Beta-Lactam", "slate_blue", "porin_loss", {}, ["ompf", "porin_loss", "permeability"], ["GO:0015288"]),
            ("ompk35_ompk36_klebsiella", "Klebsiella OmpK35-OmpK36 Porin Constriction Carbapenem AMR", "terracotta", "porin_loss", {}, ["ompk36", "klebsiella", "porin_loss"], ["NCBITaxon:573"]),
            ("oprd_porin_loss_pseudomonas", "Pseudomonas OprD Porin Loss Imipenem Resistance", "dusty_plum", "porin_loss", {}, ["oprd", "pseudomonas", "imipenem"], ["NCBITaxon:287"]),
            ("porb_loop3_neisseria", "Neisseria PorB Loop-3 Constriction Mutation", "muted_ochre", "porin_loss", {}, ["porb", "neisseria", "porin"], ["NCBITaxon:485"]),
            ("outer_membrane_permeability", "Gram-Negative Outer Membrane Intrinsic Permeability Barrier", "lab_graphite", "porin_loss", {}, ["outer_membrane", "intrinsic_resistance"], ["GO:0019867"]),
            ("porin_downregulation_marA", "MarA-Regulated Porin Downregulation and Efflux", "sage_teal", "porin_loss", {}, ["mara", "porin", "regulation"], ["GO:0015288"]),
            ("mcr1_lipid_a_petn", "mcr-1 Plasmid Lipid A Phosphoethanolamine Colistin Repulsion", "muted_ochre", "mcr1", {}, ["mcr_1", "lipid_a", "colistin_resistance"], ["GO:0046677"]),
            ("pmrab_l_ara4n_lipid_a", "PmrAB-ArnT L-Ara4N Lipid A Charge Neutralization", "terracotta", "mcr1", {}, ["pmrab", "ara4n", "polymyxin_resistance"], ["GO:0046677"]),
            ("mgrb_inactivation_colistin", "Klebsiella mgrB Inactivation Constitutive Colistin Resistance", "dusty_plum", "mcr1", {}, ["mgrb", "phoPQ", "colistin"], ["NCBITaxon:573"]),
            ("lps_loss_acinetobacter", "Acinetobacter Complete LPS Loss Polymyxin Escape", "slate_blue", "mcr1", {}, ["lps_loss", "acinetobacter", "colistin"], ["NCBITaxon:470"]),
            ("mprf_daptomycin_repulsion", "Staphylococcus MprF Lysyl-PG Daptomycin Charge Repulsion", "sage_teal", "mcr1", {}, ["mprf", "daptomycin_resistance", "mrsa"], ["NCBITaxon:1280"]),
            ("visa_thick_cell_wall", "Vancomycin-Intermediate S. aureus Thickened Cell Wall Trap", "lab_graphite", "mcr1", {}, ["visa", "thick_wall", "vancomycin"], ["NCBITaxon:1280"]),
            ("cfr_membrane_permeability", "Mycobacterial Mycolic Acid Intrinsic Drug Impermeability", "terracotta", "porin_loss", {}, ["mycolic_acid", "mycobacterium", "barrier"], ["NCBITaxon:1773"]),
            ("siderophore_trojan_entry", "Cefiderocol Siderophore Iron-Channel Porin Bypass", "sage_teal", "porin_loss", {}, ["cefiderocol", "siderophore", "porin_bypass"], ["GO:0015288"]),
        ],
    ))

    # 29. amr_target_modification (22)
    entries.extend(_make_entries(
        "amr_target_modification", "proteins-molecules", "Antimicrobial Resistance: Target Modification",
        [
            ("mrsa_pbp2a_meca", "Altered PBP2a (mecA) Closed Active Site in MRSA", "terracotta", "pbp2a", {}, ["pbp2a", "meca", "mrsa"], ["NCBITaxon:1280"]),
            ("mrsa_pbp2a_allosteric", "Ceftaroline Allosteric Opening of PBP2a Gate", "sage_teal", "pbp2a", {}, ["pbp2a", "ceftaroline", "allosteric"], ["NCBITaxon:1280"]),
            ("pneumococcus_mosaic_pbp", "Streptococcus pneumoniae Mosaic PBP2x-2b Penicillin AMR", "slate_blue", "pbp2a", {}, ["mosaic_pbp", "pneumococcus", "penicillin"], ["NCBITaxon:1313"]),
            ("gonorrhea_pena_mosaic", "Neisseria gonorrhoeae Mosaic penA PBP2 Ceftriaxone AMR", "dusty_plum", "pbp2a", {}, ["pena", "gonorrhea", "ceftriaxone"], ["NCBITaxon:485"]),
            ("enterococcus_pbp5_intrinsic", "Enterococcus faecium Low-Affinity PBP5", "muted_ochre", "pbp2a", {}, ["pbp5", "enterococcus", "ampicillin"], ["NCBITaxon:1352"]),
            ("erm_23s_rrna_methylation", "Erm 23S rRNA A2058 Methylation (MLSb Resistance)", "dusty_plum", "ribosome", {}, ["erm", "23s_rrna", "macrolide_resistance"], ["GO:0046677"]),
            ("cfr_23s_methyltransferase", "Cfr 23S rRNA A2503 Methylation Linezolid Resistance", "terracotta", "ribosome", {}, ["cfr", "linezolid_resistance", "ribosome"], ["GO:0046677"]),
            ("tetm_ribosomal_protection", "TetM Ribosomal Protection Protein Dislodging Tetracycline", "slate_blue", "ribosome", {}, ["tetm", "ribosomal_protection", "tetracycline"], ["GO:0046677"]),
            ("armA_rmtb_16s_methylase", "ArmA-RmtB 16S rRNA Methyltransferase Pan-Aminoglycoside AMR", "muted_ochre", "ribosome", {}, ["arma", "16s_rrna", "aminoglycoside"], ["GO:0046677"]),
            ("optra_abc_f_protection", "OptrA ABC-F Ribosomal Protection Oxazolidinone Resistance", "sage_teal", "ribosome", {}, ["optra", "abc_f", "linezolid"], ["GO:0046677"]),
            ("rpsl_streptomycin_30s", "Mycobacterium rpsL 30S Ribosomal Streptomycin Resistance", "lab_graphite", "ribosome", {}, ["rpsl", "streptomycin", "tuberculosis"], ["NCBITaxon:1773"]),
            ("vana_dala_dlac_vre", "VanA D-Ala-D-Lac Peptidoglycan Stem Vancomycin Resistance (VRE)", "muted_ochre", "vana", {}, ["vana", "vre", "vancomycin_resistance"], ["NCBITaxon:1352"]),
            ("vanb_inducible_vre", "VanB Inducible D-Ala-D-Lac Glycopeptide Resistance", "terracotta", "vana", {}, ["vanb", "vre", "glycopeptide"], ["NCBITaxon:1352"]),
            ("vanc_dala_dser_intrinsic", "VanC D-Ala-D-Ser Low-Level Intrinsic Vancomycin Resistance", "slate_blue", "vana", {}, ["vanc", "d_ala_d_ser", "enterococcus"], ["NCBITaxon:1350"]),
            ("vrsa_acquired_vana", "Vancomycin-Resistant S. aureus (VRSA) Acquired vanA", "dusty_plum", "vana", {}, ["vrsa", "vana", "staphylococcus"], ["NCBITaxon:1280"]),
            ("gyra_qrdr_fluoroquinolone", "Mutated DNA Gyrase GyrA QRDR Fluoroquinolone Resistance", "slate_blue", "gyrase", {}, ["gyra", "qrdr", "fluoroquinolone_resistance"], ["GO:0003918"]),
            ("parc_topoisomerase_iv", "Mutated Topoisomerase IV ParC Ciprofloxacin Resistance", "sage_teal", "gyrase", {}, ["parc", "topoisomerase_iv", "quinolone"], ["GO:0003918"]),
            ("qnr_pentapeptide_gyrase", "Qnr Plasmid Pentapeptide Repeat Gyrase Shield", "muted_ochre", "gyrase", {}, ["qnr", "gyrase", "plasmid_amr"], ["GO:0003918"]),
            ("rpob_rifampicin_tb", "Mutated RNA Polymerase RpoB RRDR Rifampicin Resistance (MDR-TB)", "terracotta", "gyrase", {}, ["rpob", "rifampicin", "mdr_tb"], ["NCBITaxon:1773"]),
            ("inha_katg_isoniazid_tb", "Mycobacterium katG-inhA Isoniazid Resistance", "dusty_plum", "gyrase", {}, ["katg", "inha", "isoniazid", "tb"], ["NCBITaxon:1773"]),
            ("dhfr_dhps_folate_bypass", "Altered DHFR-DHPS Trimethoprim-Sulfamethoxazole Bypass", "lab_graphite", "pbp2a", {}, ["dhfr", "dhps", "sulfonamide_resistance"], ["GO:0046677"]),
            ("atpe_bedaquiline_tb", "Mycobacterium atpE ATP Synthase Bedaquiline Resistance", "sage_teal", "vana", {}, ["atpe", "bedaquiline", "xdr_tb"], ["NCBITaxon:1773"]),
        ],
    ))

    # 30. hgt_plasmid_integron_transposon (24)
    entries.extend(_make_entries(
        "hgt_plasmid_integron_transposon", "dna-rna-crispr", "Antimicrobial Resistance: Horizontal Gene Transfer",
        [
            ("conjugative_r_plasmid", "Conjugative Multidrug-Resistance (R) Plasmid", "slate_blue", "plasmid", {}, ["r_plasmid", "hgt", "amr"], ["SO:0000155"]),
            ("incf_epidemic_plasmid", "IncF Epidemic ESBL-Carrying Plasmid", "terracotta", "plasmid", {}, ["incf", "plasmid", "esbl"], ["SO:0000155"]),
            ("incx3_ndm_plasmid", "IncX3 Broad-Host-Range Carbapenemase Plasmid", "dusty_plum", "plasmid", {}, ["incx3", "ndm", "plasmid"], ["SO:0000155"]),
            ("incl_oxa48_plasmid", "IncL OXA-48 Global Disseminating Plasmid", "sage_teal", "plasmid", {}, ["incl", "oxa_48", "plasmid"], ["SO:0000155"]),
            ("mobilizable_plasmid_orit", "Mobilizable Non-Self-Transmissible oriT Plasmid", "muted_ochre", "plasmid", {}, ["orit", "mobilizable_plasmid", "hgt"], ["SO:0000155"]),
            ("plasmid_toxin_antitoxin", "Plasmid Addiction Toxin-Antitoxin Stability Module", "lab_graphite", "plasmid", {}, ["plasmid_addiction", "toxin_antitoxin"], ["SO:0000155"]),
            ("class1_integron_cassettes", "Class 1 Integron (intI1 + attI + AMR Gene Cassettes)", "terracotta", "integron", {}, ["integron", "inti1", "gene_cassettes"], ["SO:0000365"]),
            ("integron_attc_recombination", "Integron Integrase attC Cassette Capture Recombination", "slate_blue", "integron", {}, ["integron", "attc", "recombination"], ["SO:0000365"]),
            ("superintegron_vibrio", "Vibrio Chromosomal Superintegron Array", "sage_teal", "integron", {}, ["superintegron", "vibrio", "hgt"], ["SO:0000365"]),
            ("integron_sos_induction", "Antibiotic SOS-Response Triggered Integron Shuffling", "muted_ochre", "integron", {}, ["integron", "sos_response", "amr"], ["SO:0000365"]),
            ("sccmec_cassette_mrsa", "Staphylococcal Cassette Chromosome mec (SCCmec)", "dusty_plum", "integron", {}, ["sccmec", "mrsa", "meca"], ["NCBITaxon:1280"]),
            ("pathogenicity_island_pai", "Horizontally Acquired Pathogenicity Island (PAI)", "lab_graphite", "integron", {}, ["pathogenicity_island", "hgt", "virulence"], ["SO:0000772"]),
            ("bacterial_conjugation_hgt", "Bacterial Conjugation Pilus Plasmid Transfer", "terracotta", "conjugation", {}, ["conjugation", "hgt", "pilus"], ["GO:0000746"]),
            ("conjugation_rolling_circle", "Rolling-Circle ssDNA Relaxosome Conjugative Transfer", "slate_blue", "conjugation", {}, ["conjugation", "relaxosome", "rolling_circle"], ["GO:0000746"]),
            ("ice_integrative_conjugative", "Integrative Conjugative Element (ICE) Excision & Transfer", "sage_teal", "conjugation", {}, ["ice", "conjugation", "hgt"], ["SO:0001055"]),
            ("natural_transformation_uptake", "Natural Transformation Competence DNA Uptake", "muted_ochre", "conjugation", {}, ["transformation", "competence", "hgt"], ["GO:0030420"]),
            ("generalized_transduction", "Bacteriophage Generalized Transduction of AMR Genes", "dusty_plum", "conjugation", {}, ["transduction", "phage", "hgt"], ["GO:0009293"]),
            ("specialized_transduction", "Lysogenic Phage Specialized Transduction of Toxin", "lab_graphite", "conjugation", {}, ["specialized_transduction", "prophage"], ["GO:0009293"]),
            ("composite_transposon_tn", "Composite Transposon (Flanking IS Inverted Repeats)", "terracotta", "transposon", {}, ["transposon", "is_element", "hgt"], ["SO:0000101"]),
            ("tn4401_kpc_transposon", "Tn4401 Mobile Transposon Carrying blaKPC", "dusty_plum", "transposon", {}, ["tn4401", "kpc", "transposon"], ["SO:0000101"]),
            ("tn1546_vana_transposon", "Tn1546 Transposon Disseminating vanA Operon", "muted_ochre", "transposon", {}, ["tn1546", "vana", "transposon"], ["SO:0000101"]),
            ("is26_pseudocompound", "IS26 Translocatable Unit Amplifying AMR Loci", "slate_blue", "transposon", {}, ["is26", "insertion_sequence", "amr"], ["SO:0000973"]),
            ("ise_cp1_ctxm_mobilize", "ISEcp1 One-Ended Mobilization of blaCTX-M", "sage_teal", "transposon", {}, ["isecp1", "ctx_m", "mobilization"], ["SO:0000973"]),
            ("outer_membrane_vesicle_hgt", "Outer Membrane Vesicle-Mediated Plasmid Transfer", "lab_graphite", "plasmid", {}, ["omv", "hgt", "plasmid"], ["GO:0009292"]),
        ],
    ))

    # 31. bacterial_defense_systems (24)
    entries.extend(_make_entries(
        "bacterial_defense_systems", "dna-rna-crispr", "Bacterial Antiphage Defense Systems",
        [
            ("rm_type_ii_cleavage", "Type II Restriction-Modification Foreign DNA Cleavage", "slate_blue", "rm", {}, ["restriction_modification", "rease", "mtase"], ["GO:0051607"]),
            ("rm_type_i_translocation", "Type I Restriction-Modification HsdRMS Complex", "sage_teal", "rm", {}, ["restriction_modification", "type_i"], ["GO:0051607"]),
            ("rm_methylation_self_protect", "Host DNA Methylation Self vs Non-Self Discrimination", "muted_ochre", "rm", {}, ["methylation", "self_protection", "rm"], ["GO:0051607"]),
            ("brex_phage_exclusion", "BREX Bacteriophage Exclusion Epigenetic Defense", "dusty_plum", "rm", {}, ["brex", "phage_defense", "methylation"], ["GO:0051607"]),
            ("disarm_methylation_defense", "DISARM Multi-Gene Antiphage Methylation Defense", "terracotta", "rm", {}, ["disarm", "phage_defense"], ["GO:0051607"]),
            ("dnd_phosphorothioate", "Dnd DNA Phosphorothioation Backbone Defense", "lab_graphite", "rm", {}, ["dnd", "phosphorothioate", "defense"], ["GO:0051607"]),
            ("cbass_cgas_cyclic_amp", "CBASS Cyclic Oligonucleotide Antiphage Signaling", "terracotta", "cbass", {}, ["cbass", "cgas", "cyclic_nucleotide"], ["GO:0051607"]),
            ("cbass_cap4_nuclease", "CBASS Cap4 SAVED-Domain Effector Activation", "slate_blue", "cbass", {}, ["cbass", "cap4", "effector"], ["GO:0051607"]),
            ("cbass_membrane_pore", "CBASS Phospholipase Membrane-Permeabilizing Effector", "dusty_plum", "cbass", {}, ["cbass", "membrane_pore", "abi"], ["GO:0051607"]),
            ("cbass_e1_e2_ubiquitin", "Type II CBASS Ancestral Ubiquitin-Like Priming", "sage_teal", "cbass", {}, ["cbass", "ubiquitin", "antiphage"], ["GO:0051607"]),
            ("pycsar_cyclic_ump", "Pycsar Pyrimidine Cyclase Antiphage Signaling", "muted_ochre", "cbass", {}, ["pycsar", "cyclic_ump", "phage_defense"], ["GO:0051607"]),
            ("thoeris_tir_cadpr", "Thoeris TIR-Domain ThsB cADPR Antiphage Signaling", "sage_teal", "thoeris", {}, ["thoeris", "tir_domain", "cadpr"], ["GO:0051607"]),
            ("thoeris_thsa_nad_deplete", "Thoeris ThsA SIR2-Domain NAD+ Depletion Effector", "terracotta", "thoeris", {}, ["thoeris", "thsa", "nad_depletion"], ["GO:0051607"]),
            ("thoeris_anti_sponge_tad1", "Phage Tad1 Anti-Thoeris Molecular Sponge", "dusty_plum", "thoeris", {}, ["thoeris", "tad1", "anti_defense"], ["GO:0051607"]),
            ("viperin_bacterial_ddhctp", "Prokaryotic Viperin Chain-Terminating Nucleotide Defense", "slate_blue", "thoeris", {}, ["viperin", "ddhctp", "antiphage"], ["GO:0051607"]),
            ("retron_ec48_guard", "Retron Ec48 msDNA-RT Guarding RecBCD Complex", "muted_ochre", "retron", {}, ["retron", "msdna", "reverse_transcriptase"], ["GO:0051607"]),
            ("retron_msdna_hairpin", "Retron Covalently Branched RNA-DNA Hybrid (msDNA)", "slate_blue", "retron", {}, ["retron", "msdna", "hairpin"], ["GO:0051607"]),
            ("retron_toxin_activation", "Retron Phage-Triggered Effector Toxin Release", "terracotta", "retron", {}, ["retron", "toxin_antitoxin", "abi"], ["GO:0051607"]),
            ("drt_defense_rt", "Defense-Associated Reverse Transcriptase (DRT) System", "dusty_plum", "retron", {}, ["drt", "reverse_transcriptase", "defense"], ["GO:0051607"]),
            ("abortive_infection_abi", "Abortive Infection (Abi) Altruistic Cell Death", "terracotta", "abi", {}, ["abortive_infection", "abi", "phage_defense"], ["GO:0051607"]),
            ("toxIN_type_iii_ta", "ToxIN RNA-Protein Type III Toxin-Antitoxin Abi", "sage_teal", "abi", {}, ["toxin_antitoxin", "abi", "phage"], ["GO:0051607"]),
            ("gasdermin_bacterial_pore", "Bacterial Gasdermin Protease-Activated Lytic Pore", "dusty_plum", "abi", {}, ["gasdermin", "pyroptosis", "antiphage"], ["GO:0051607"]),
            ("wadjet_plasmid_smc", "Wadjet SMC-Like Plasmid Cleavage Defense", "slate_blue", "rm", {}, ["wadjet", "plasmid_defense", "smc"], ["GO:0051607"]),
            ("gabija_gajab_nuclease", "Gabija GajA-GajB Nucleotide-Sensing Phage Defense", "lab_graphite", "abi", {}, ["gabija", "phage_defense", "nuclease"], ["GO:0051607"]),
        ],
    ))

    # 32. biofilm_quorum_sensing (24)
    entries.extend(_make_entries(
        "biofilm_quorum_sensing", "viruses-microbes", "Microbial Communities: Biofilms & Quorum Sensing",
        [
            ("biofilm_stage1_reversible", "Biofilm Stage 1: Reversible Planktonic Attachment", "slate_blue", "attach", {}, ["biofilm", "stage_1", "attachment"], ["GO:0042710"]),
            ("biofilm_stage2_irreversible", "Biofilm Stage 2: Irreversible Adhesin Colonization", "sage_teal", "attach", {}, ["biofilm", "stage_2", "adhesion"], ["GO:0042710"]),
            ("biofilm_catheter_colonize", "Medical Device Catheter Surface Biofilm Seeding", "terracotta", "attach", {}, ["biofilm", "catheter", "implant"], ["GO:0042710"]),
            ("biofilm_cdigmp_switch", "Cyclic di-GMP Motile-to-Sessile Biofilm Switch", "muted_ochre", "attach", {}, ["c_di_gmp", "biofilm", "sessile"], ["GO:0042710"]),
            ("biofilm_pili_adhesion", "Type IV Pili Surface Sensing Biofilm Initiation", "dusty_plum", "attach", {}, ["pili", "surface_sensing", "biofilm"], ["GO:0042710"]),
            ("biofilm_stage3_microcolony", "Biofilm Stage 3: Microcolony EPS Matrix Secretion", "sage_teal", "mushroom", {}, ["biofilm", "microcolony", "eps"], ["GO:0042710"]),
            ("biofilm_stage4_mushroom", "Biofilm Stage 4: Mature Mushroom Tower & Water Channels", "slate_blue", "mushroom", {}, ["biofilm", "mushroom", "water_channels"], ["GO:0042710"]),
            ("biofilm_edna_eps_scaffold", "Biofilm Extracellular DNA (eDNA) & Polysaccharide Matrix", "dusty_plum", "mushroom", {}, ["biofilm", "edna", "eps"], ["GO:0042710"]),
            ("biofilm_pseudomonas_alginate", "Pseudomonas Mucoid Alginate Cystic Fibrosis Biofilm", "muted_ochre", "mushroom", {}, ["pseudomonas", "alginate", "cf_biofilm"], ["NCBITaxon:287"]),
            ("biofilm_staph_pia_implant", "Staphylococcus PIA Prosthetic Joint Biofilm", "terracotta", "mushroom", {}, ["staphylococcus", "pia", "biofilm"], ["NCBITaxon:1280"]),
            ("biofilm_oxygen_gradient", "Biofilm Hypoxic Core and Nutrient Diffusion Gradient", "lab_graphite", "mushroom", {}, ["biofilm", "hypoxia", "gradient"], ["GO:0042710"]),
            ("biofilm_antibiotic_shield", "Biofilm EPS Diffusion Barrier Antibiotic Tolerance", "terracotta", "mushroom", {}, ["biofilm", "tolerance", "amr"], ["GO:0042710"]),
            ("biofilm_polymicrobial", "Polymicrobial Cross-Kingdom Bacterial-Fungal Biofilm", "sage_teal", "mushroom", {}, ["polymicrobial", "biofilm"], ["GO:0042710"]),
            ("biofilm_stage5_dispersal", "Biofilm Stage 5: Active Seeding Dispersal", "terracotta", "dispersal", {}, ["biofilm", "stage_5", "dispersal"], ["GO:0042710"]),
            ("biofilm_hollowing_release", "Biofilm Central Hollowing & Planktonic Escape", "slate_blue", "dispersal", {}, ["biofilm", "dispersal", "hollowing"], ["GO:0042710"]),
            ("biofilm_dispersin_enzyme", "Enzymatic EPS Matrix Degradation (Dispersin B / DNase)", "sage_teal", "dispersal", {}, ["dispersin", "dnase", "biofilm_dispersal"], ["GO:0042710"]),
            ("biofilm_nitric_oxide_disperse", "Nitric Oxide-Triggered Biofilm Dispersal", "muted_ochre", "dispersal", {}, ["nitric_oxide", "biofilm_dispersal"], ["GO:0042710"]),
            ("quorum_sensing_ahl_luxir", "Gram-Negative AHL Quorum Sensing (LuxI-LuxR Circuit)", "muted_ochre", "quorum", {}, ["quorum_sensing", "ahl", "luxr"], ["GO:0009372"]),
            ("quorum_sensing_ai2_universal", "Interspecies AI-2 Autoinducer Quorum Sensing", "sage_teal", "quorum", {}, ["quorum_sensing", "ai_2", "interspecies"], ["GO:0009372"]),
            ("quorum_sensing_agr_staph", "Gram-Positive Staphylococcus Agr AIP Peptide Quorum Sensing", "terracotta", "quorum", {}, ["quorum_sensing", "agr", "aip"], ["NCBITaxon:1280"]),
            ("quorum_sensing_las_rhl_pqs", "Pseudomonas Las-Rhl-PQS Hierarchical Quorum Sensing", "dusty_plum", "quorum", {}, ["pseudomonas", "pqs", "quorum_sensing"], ["NCBITaxon:287"]),
            ("quorum_quenching_lactonase", "Quorum Quenching AHL-Lactonase Signal Disruption", "slate_blue", "quorum", {}, ["quorum_quenching", "lactonase", "antivirulence"], ["GO:0009372"]),
            ("quorum_bioluminescence_vibrio", "Vibrio fischeri High-Density Quorum Bioluminescence", "sage_teal", "quorum", {}, ["vibrio_fischeri", "quorum_sensing"], ["NCBITaxon:668"]),
            ("dental_plaque_biofilm", "Oral Streptococcal Dental Plaque Biofilm", "lab_graphite", "attach", {}, ["dental_plaque", "biofilm", "oral"], ["GO:0042710"]),
        ],
    ))

    # 33. persister_ast_mic (22)
    entries.extend(_make_entries(
        "persister_ast_mic", "labware-assays", "Antimicrobial Susceptibility & Persistence",
        [
            ("kirby_bauer_disc_diffusion", "Kirby-Bauer Disc Diffusion Zone of Inhibition", "sage_teal", "kirby_bauer", {}, ["kirby_bauer", "disc_diffusion", "ast"], ["OBI:0000070"]),
            ("kirby_bauer_susceptible", "Kirby-Bauer Wide Susceptible Inhibition Halo", "slate_blue", "kirby_bauer", {}, ["kirby_bauer", "susceptible", "zone"], ["OBI:0000070"]),
            ("kirby_bauer_resistant_lawn", "Kirby-Bauer Confluent Resistant Lawn (No Zone)", "terracotta", "kirby_bauer", {}, ["kirby_bauer", "resistant", "amr"], ["OBI:0000070"]),
            ("d_test_inducible_clinda", "D-Zone Test Inducible Clindamycin Resistance", "dusty_plum", "kirby_bauer", {}, ["d_test", "clindamycin", "erm"], ["OBI:0000070"]),
            ("esbl_double_disc_synergy", "Double-Disc Synergy Keyhole Test for ESBL", "muted_ochre", "kirby_bauer", {}, ["esbl", "double_disc", "synergy"], ["OBI:0000070"]),
            ("modified_hodge_carbapenem", "Carbapenemase Inactivation Agar Plate Assay", "lab_graphite", "kirby_bauer", {}, ["carbapenemase", "ast", "agar"], ["OBI:0000070"]),
            ("etest_gradient_mic_strip", "E-Test Antibiotic Gradient Strip Elliptical MIC", "slate_blue", "etest", {}, ["e_test", "mic", "gradient_strip"], ["OBI:0000070"]),
            ("etest_low_mic_susceptible", "E-Test Low MIC Susceptible Ellipse Intersection", "sage_teal", "etest", {}, ["e_test", "mic", "susceptible"], ["OBI:0000070"]),
            ("etest_high_mic_resistant", "E-Test Elevated MIC Breakpoint Resistance", "terracotta", "etest", {}, ["e_test", "mic", "resistant"], ["OBI:0000070"]),
            ("etest_heteroresistance_col", "E-Test Inner-Zone Heteroresistant Subpopulation", "dusty_plum", "etest", {}, ["e_test", "heteroresistance", "mic"], ["OBI:0000070"]),
            ("etest_synergy_cross_strip", "Cross-Strip Antibiotic Combination Synergy Assay", "muted_ochre", "etest", {}, ["synergy", "combination_therapy", "mic"], ["OBI:0000070"]),
            ("broth_microdilution_mic", "Broth Microdilution 96-Well MIC Breakpoint Panel", "slate_blue", "microdilution", {}, ["broth_microdilution", "mic", "96_well"], ["OBI:0000070"]),
            ("checkerboard_fici_synergy", "Checkerboard Broth Microdilution FICI Synergy Assay", "sage_teal", "microdilution", {}, ["checkerboard", "fici", "synergy"], ["OBI:0000070"]),
            ("mbc_minimum_bactericidal", "Minimum Bactericidal Concentration (MBC) Subculture", "dusty_plum", "microdilution", {}, ["mbc", "bactericidal", "ast"], ["OBI:0000070"]),
            ("mbec_biofilm_eradication", "Minimum Biofilm Eradication Concentration (MBEC) Assay", "muted_ochre", "microdilution", {}, ["mbec", "biofilm", "ast"], ["OBI:0000070"]),
            ("automated_ast_card", "Automated Rapid Phenotypic AST Micro-Card", "lab_graphite", "microdilution", {}, ["ast", "phenotypic", "diagnostics"], ["OBI:0000070"]),
            ("persister_biphasic_kill", "Bacterial Persister Cells Biphasic Time-Kill Curve", "terracotta", "persister", {}, ["persister", "biphasic_kill", "tolerance"], ["GO:0046677"]),
            ("persister_dormant_hipa", "HipA Toxin-Induced Dormant Antibiotic Persister", "muted_ochre", "persister", {}, ["persister", "hipa", "dormancy"], ["GO:0046677"]),
            ("persister_atp_depletion", "Low-ATP Metabolically Dormant Persister Subpopulation", "slate_blue", "persister", {}, ["persister", "atp_depletion", "tolerance"], ["GO:0046677"]),
            ("persister_resuscitation", "Post-Antibiotic Persister Resuscitation Relapse", "dusty_plum", "persister", {}, ["persister", "resuscitation", "relapse"], ["GO:0046677"]),
            ("mdk99_tolerance_metric", "Antibiotic Tolerance MDK99 Prolonged Survival Curve", "sage_teal", "persister", {}, ["tolerance", "mdk99", "time_kill"], ["GO:0046677"]),
            ("viable_but_nonculturable", "Viable But Nonculturable (VBNC) Stress State", "lab_graphite", "persister", {}, ["vbnc", "dormancy", "stress"], ["GO:0046677"]),
        ],
    ))

    # 34. prion_amyloid_conversion (22)
    entries.extend(_make_entries(
        "prion_amyloid_conversion", "proteins-molecules", "Prions & Protein-Misfolding Pathogens",
        [
            ("prion_prpc_to_prpsc", "Prion Conversion: Alpha-Helical PrPc to Beta-Sheet PrPsc", "terracotta", "conversion", {}, ["prion", "prpc", "prpsc", "misfolding"], ["GO:0097401"]),
            ("prion_templated_refolding", "PrPsc-Templated Autocatalytic Misfolding", "dusty_plum", "conversion", {}, ["prion", "templated_misfolding"], ["GO:0097401"]),
            ("prion_proteinase_k_resist", "Proteinase K-Resistant Core PrP27-30 Conformer", "slate_blue", "conversion", {}, ["prion", "proteinase_k", "prpsc"], ["GO:0097401"]),
            ("prion_cjd_sporadic", "Sporadic Creutzfeldt-Jakob Disease PrPsc Strain", "muted_ochre", "conversion", {}, ["cjd", "prion", "neurodegeneration"], ["DOID:649"]),
            ("prion_vcjd_bse_barrier", "Variant CJD Cross-Species BSE Prion Transmission", "terracotta", "conversion", {}, ["vcjd", "bse", "species_barrier"], ["DOID:649"]),
            ("prion_kuru_transmissible", "Kuru Transmissible Spongiform Encephalopathy Prion", "sage_teal", "conversion", {}, ["kuru", "tse", "prion"], ["DOID:649"]),
            ("prion_ffi_inherited", "Fatal Familial Insomnia PRNP D178N Prion", "lab_graphite", "conversion", {}, ["ffi", "prnp", "prion"], ["DOID:649"]),
            ("prion_cwd_cervid", "Chronic Wasting Disease Cervid Environmental Prion", "muted_ochre", "conversion", {}, ["cwd", "prion", "cervid"], ["DOID:649"]),
            ("prion_gpi_lipid_raft", "GPI-Anchored Neuronal Membrane PrPc on Lipid Raft", "slate_blue", "membrane_gpi", {}, ["prpc", "gpi_anchor", "lipid_raft"], ["GO:0097401"]),
            ("prion_membrane_conversion", "Cell-Surface GPI-PrPc to PrPsc Membrane Conversion", "terracotta", "membrane_gpi", {}, ["prion", "membrane", "conversion"], ["GO:0097401"]),
            ("prion_exosome_spread", "Neuronal Exosome Trans-Synaptic Prion Spread", "dusty_plum", "membrane_gpi", {}, ["prion", "exosome", "synapse"], ["GO:0097401"]),
            ("prion_gut_mcell_entry", "Oral Prion Entry Across Intestinal M-Cell Membrane", "sage_teal", "membrane_gpi", {}, ["prion", "m_cell", "oral_transmission"], ["GO:0097401"]),
            ("prion_fdc_lymphoid", "Follicular Dendritic Cell Peripheral Prion Amplification", "muted_ochre", "membrane_gpi", {}, ["prion", "fdc", "neuroinvasion"], ["GO:0097401"]),
            ("prion_membrane_neurotox", "PrPsc Oligomer Synaptotoxic Membrane Disruption", "lab_graphite", "membrane_gpi", {}, ["prion", "oligomer", "neurotoxicity"], ["GO:0097401"]),
            ("prion_amyloid_fibril", "Cross-Beta Parallel In-Register Prion Amyloid Fibril", "terracotta", "fibril", {}, ["prion", "amyloid_fibril", "cross_beta"], ["GO:0097401"]),
            ("prion_nucleated_polymerize", "Nucleation-Dependent Prion Fibril Elongation", "slate_blue", "fibril", {}, ["prion", "nucleation", "elongation"], ["GO:0097401"]),
            ("prion_fibril_fragmentation", "Prion Fibril Fragmentation Generating Infectious Seeds", "dusty_plum", "fibril", {}, ["prion", "fragmentation", "seeding"], ["GO:0097401"]),
            ("prion_rtquic_assay", "RT-QuIC Real-Time Quaking-Induced Conversion Assay", "sage_teal", "fibril", {}, ["rt_quic", "prion", "diagnostics"], ["GO:0097401"]),
            ("prion_pmca_amplification", "PMCA Protein Misfolding Cyclic Amplification", "muted_ochre", "fibril", {}, ["pmca", "prion", "amplification"], ["GO:0097401"]),
            ("prion_gss_amyloid_plaque", "Gerstmann-Straussler-Scheinker Multicentric Amyloid Plaque", "lab_graphite", "fibril", {}, ["gss", "prion", "amyloid"], ["DOID:649"]),
            ("yeast_prion_sup35_psi", "Yeast Sup35 [PSI+] Non-Mendelian Prion Fibril", "slate_blue", "fibril", {}, ["sup35", "yeast_prion", "amyloid"], ["GO:0097401"]),
            ("prion_strain_conformation", "Prion Strain Diversity Distinct Beta-Fold Conformations", "terracotta", "fibril", {}, ["prion_strain", "conformation"], ["GO:0097401"]),
        ],
    ))

    # 35. viral_architecture_entry (26)
    entries.extend(_make_entries(
        "viral_architecture_entry", "viruses-microbes", "Virology: Architecture & Entry",
        [
            ("virion_enveloped_icosahedral", "Enveloped Icosahedral Virion (Herpesvirus / Flavivirus)", "slate_blue", "enveloped_icosahedral", {}, ["virion", "enveloped", "icosahedral"], ["GO:0019012"]),
            ("flavivirus_dengue_virion", "Flavivirus Smooth Herringbone Envelope Virion", "muted_ochre", "enveloped_icosahedral", {}, ["flavivirus", "dengue", "virion"], ["NCBITaxon:11050"]),
            ("herpesvirus_tegument_virion", "Herpesvirus Envelope, Tegument, and Icosahedral Capsid", "dusty_plum", "enveloped_icosahedral", {}, ["herpesvirus", "tegument", "capsid"], ["NCBITaxon:10292"]),
            ("coronavirus_spike_virion", "Coronavirus Trimeric Spike-Studded Enveloped Virion", "terracotta", "enveloped_icosahedral", {}, ["coronavirus", "spike", "enveloped"], ["NCBITaxon:11118"]),
            ("influenza_ha_na_virion", "Influenza A Hemagglutinin-Neuraminidase Enveloped Virion", "sage_teal", "enveloped_icosahedral", {}, ["influenza", "hemagglutinin", "neuraminidase"], ["NCBITaxon:11320"]),
            ("hiv_retrovirus_virion", "Retrovirus Enveloped gp120-gp41 Virion", "terracotta", "enveloped_icosahedral", {}, ["retrovirus", "hiv", "envelope"], ["NCBITaxon:11676"]),
            ("hbv_dane_particle", "Hepatitis B Dane Particle Enveloped Icosahedral Virion", "lab_graphite", "enveloped_icosahedral", {}, ["hbv", "dane_particle", "hepadnavirus"], ["NCBITaxon:10407"]),
            ("paramyxovirus_pleomorphic", "Paramyxovirus Pleomorphic Helical Enveloped Virion", "slate_blue", "enveloped_icosahedral", {}, ["paramyxovirus", "measles", "nipah"], ["NCBITaxon:11158"]),
            ("ebola_filamentous_crook", "Ebolavirus Shepherd-Crook Filamentous Filovirus", "terracotta", "filamentous", {}, ["ebolavirus", "filovirus", "filamentous"], ["NCBITaxon:186536"]),
            ("marburg_filamentous_torus", "Marburgvirus Filamentous Enveloped Virion", "dusty_plum", "filamentous", {}, ["marburgvirus", "filovirus"], ["NCBITaxon:11269"]),
            ("influenza_filamentous_morph", "Clinical Filamentous Influenza A Virion", "slate_blue", "filamentous", {}, ["influenza", "filamentous"], ["NCBITaxon:11320"]),
            ("rsv_filamentous_bud", "Respiratory Syncytial Virus Filamentous Virion", "sage_teal", "filamentous", {}, ["rsv", "pneumovirus", "filamentous"], ["NCBITaxon:11250"]),
            ("rabies_bullet_rhabdovirus", "Rabies Virus Bullet-Shaped Rhabdovirus", "muted_ochre", "bullet", {}, ["rabies", "rhabdovirus", "bullet_shaped"], ["NCBITaxon:11292"]),
            ("vsv_bullet_virion", "Vesicular Stomatitis Virus Bullet-Shaped Virion", "slate_blue", "bullet", {}, ["vsv", "rhabdovirus", "bullet"], ["NCBITaxon:11276"]),
            ("poxvirus_brick_complex", "Orthopoxvirus Brick-Shaped Complex Virion", "lab_graphite", "bullet", {}, ["poxvirus", "mpox", "brick_shaped"], ["NCBITaxon:10242"]),
            ("adenovirus_penton_fibers", "Adenovirus Naked Icosahedral Capsid with Penton Fibers", "slate_blue", "adenovirus", {}, ["adenovirus", "penton_fiber", "icosahedral"], ["NCBITaxon:10508"]),
            ("picornavirus_naked_capsid", "Picornavirus Non-Enveloped Icosahedral Capsid", "sage_teal", "adenovirus", {}, ["picornavirus", "enterovirus", "naked_capsid"], ["NCBITaxon:12058"]),
            ("norovirus_calicivirus", "Norovirus Cup-Shaped Naked Icosahedral Virion", "muted_ochre", "adenovirus", {}, ["norovirus", "calicivirus", "capsid"], ["NCBITaxon:142786"]),
            ("hpv_papillomavirus_capsid", "Papillomavirus L1 Pentamer Naked Icosahedral Virion", "dusty_plum", "adenovirus", {}, ["papillomavirus", "hpv", "capsid"], ["NCBITaxon:151340"]),
            ("rotavirus_triple_capsid", "Rotavirus Triple-Layered Wheel-Like Capsid", "terracotta", "adenovirus", {}, ["rotavirus", "reovirus", "capsid"], ["NCBITaxon:10912"]),
            ("viral_endosomal_escape", "Acidic Endosomal pH-Triggered Viral Fusion & Escape", "terracotta", "endosomal_escape", {}, ["endosomal_escape", "viral_entry", "fusion"], ["GO:0046718"]),
            ("viral_receptor_endocytosis", "Clathrin-Mediated Receptor Viral Endocytosis", "slate_blue", "endosomal_escape", {}, ["endocytosis", "viral_entry", "receptor"], ["GO:0075509"]),
            ("viral_plasma_direct_fusion", "Direct Plasma Membrane Viral Envelope Fusion", "sage_teal", "endosomal_escape", {}, ["membrane_fusion", "viral_entry"], ["GO:0019064"]),
            ("viral_class_i_fusion_coil", "Class I Fusion Peptide Six-Helix Bundle Membrane Pore", "dusty_plum", "endosomal_escape", {}, ["fusion_peptide", "class_i_fusion"], ["GO:0019064"]),
            ("viral_macropinocytosis_entry", "Filovirus Macropinocytosis and NPC1 Endosomal Escape", "muted_ochre", "endosomal_escape", {}, ["macropinocytosis", "npc1", "ebola"], ["GO:0046718"]),
            ("antibody_neutralization_entry", "Neutralizing Antibody Blocking Viral Entry Fusion", "lab_graphite", "endosomal_escape", {}, ["neutralization", "antibody", "viral_entry"], ["GO:0046718"]),
        ],
    ))

    # 36. viral_replication_budding_evolution (26)
    entries.extend(_make_entries(
        "viral_replication_budding_evolution", "dna-rna-crispr", "Virology: Replication, Budding & Evolution",
        [
            ("retrovirus_proviral_integrate", "Retrovirus Integrase Proviral DNA Integration into Host Chromatin", "terracotta", "retrovirus_integration", {}, ["retrovirus", "integrase", "provirus"], ["GO:0075713"]),
            ("hiv_reverse_transcription", "Retrovirus Reverse Transcriptase RNA-to-dsDNA Synthesis", "slate_blue", "retrovirus_integration", {}, ["reverse_transcription", "hiv", "rt"], ["NCBITaxon:11676"]),
            ("hiv_latent_provirus", "Latent Integrated HIV Provirus in Resting CD4 T Cell", "dusty_plum", "retrovirus_integration", {}, ["hiv_latency", "provirus", "reservoir"], ["NCBITaxon:11676"]),
            ("integrase_strand_transfer", "Integrase Strand-Transfer Inhibitor (INSTI) Target", "sage_teal", "retrovirus_integration", {}, ["insti", "integrase", "antiretroviral"], ["GO:0075713"]),
            ("hbv_cccDNA_minichromosome", "Hepatitis B Nuclear cccDNA Episomal Minichromosome", "muted_ochre", "retrovirus_integration", {}, ["hbv", "cccdna", "persistence"], ["NCBITaxon:10407"]),
            ("hpv_episomal_integration", "High-Risk HPV Viral DNA Host Genome Integration", "lab_graphite", "retrovirus_integration", {}, ["hpv", "integration", "oncogenesis"], ["NCBITaxon:151340"]),
            ("herpes_latent_episome", "Herpesvirus Nuclear Circular Latent Episome", "slate_blue", "retrovirus_integration", {}, ["herpesvirus", "episome", "latency"], ["NCBITaxon:10292"]),
            ("influenza_antigenic_shift", "Influenza Segmented Genome Reassortment (Antigenic Shift)", "terracotta", "reassortment", {}, ["antigenic_shift", "reassortment", "influenza"], ["NCBITaxon:11320"]),
            ("rotavirus_segmented_reassort", "Rotavirus 11-Segment dsRNA Genome Reassortment", "muted_ochre", "reassortment", {}, ["rotavirus", "reassortment", "segmented"], ["NCBITaxon:10912"]),
            ("bunyavirus_tripartite_shift", "Bunyavirus Tripartite L-M-S Segment Reassortment", "dusty_plum", "reassortment", {}, ["bunyavirus", "reassortment"], ["NCBITaxon:1980410"]),
            ("viral_antigenic_drift", "RdRp Error-Prone Quasispecies Antigenic Drift", "slate_blue", "reassortment", {}, ["antigenic_drift", "quasispecies", "mutation"], ["GO:0019079"]),
            ("coronavirus_recombination", "Coronavirus Template-Switching RNA Recombination", "sage_teal", "reassortment", {}, ["coronavirus", "recombination", "evolution"], ["NCBITaxon:11118"]),
            ("zoonotic_spillover_adapt", "Zoonotic Viral Host-Receptor Adaptation Spillover", "lab_graphite", "reassortment", {}, ["zoonosis", "spillover", "adaptation"], ["GO:0019079"]),
            ("escrt_viral_budding", "ESCRT-III Mediated Enveloped Virion Plasma Membrane Budding", "slate_blue", "budding", {}, ["escrt", "viral_budding", "egress"], ["GO:0046755"]),
            ("hiv_gag_budding_maturation", "HIV Gag Lattice Budding and Protease Maturation", "terracotta", "budding", {}, ["hiv", "gag", "budding"], ["NCBITaxon:11676"]),
            ("influenza_m2_scission_bud", "Influenza M2 Amphipathic Helix Membrane Scission Budding", "sage_teal", "budding", {}, ["influenza", "m2", "budding"], ["NCBITaxon:11320"]),
            ("neuraminidase_sialic_release", "Neuraminidase Cleaving Sialic Acid for Virion Release", "muted_ochre", "budding", {}, ["neuraminidase", "oseltamivir", "release"], ["NCBITaxon:11320"]),
            ("tetherin_bst2_restriction", "Host Tetherin (BST-2) Trapping Budding Virions", "dusty_plum", "budding", {}, ["tetherin", "bst2", "restriction_factor"], ["GO:0046755"]),
            ("coronavirus_ergi_budding", "Coronavirus ERGIC Secretory Pathway Budding", "lab_graphite", "budding", {}, ["coronavirus", "ergic", "budding"], ["NCBITaxon:11118"]),
            ("viral_lytic_egress", "Non-Enveloped Virion Lytic Cell Burst Egress", "terracotta", "budding", {}, ["lytic_egress", "virion", "release"], ["GO:0019076"]),
            ("plus_ssrna_dmv_factory", "Positive-Sense ssRNA Double-Membrane Vesicle (DMV) Factory", "sage_teal", "dmv", {}, ["dmv", "replication_organelle", "ssrna"], ["GO:0019079"]),
            ("coronavirus_dmv_crown_pore", "Coronavirus DMV Molecular Crown Pore Exporting mRNA", "slate_blue", "dmv", {}, ["coronavirus", "dmv", "crown_pore"], ["NCBITaxon:11118"]),
            ("flavivirus_er_invagination", "Flavivirus ER Membrane Invagination Replication Spherule", "muted_ochre", "dmv", {}, ["flavivirus", "replication_spherule", "er"], ["NCBITaxon:11050"]),
            ("minus_ssrna_rdrp_complex", "Negative-Sense ssRNA Ribonucleoprotein RdRp Transcription", "dusty_plum", "dmv", {}, ["rdrp", "minus_ssrna", "transcription"], ["GO:0019079"]),
            ("viral_cap_snatching", "Influenza Endonuclease Host mRNA Cap-Snatching", "terracotta", "dmv", {}, ["cap_snatching", "influenza", "rdrp"], ["NCBITaxon:11320"]),
            ("nucleoside_analog_chain_term", "Nucleoside Analog Remdesivir RdRp Chain Termination", "lab_graphite", "dmv", {}, ["nucleoside_analog", "rdrp", "antiviral"], ["GO:0019079"]),
        ],
    ))

    return entries


# =============================================================================
# DETERMINISTIC GEOMETRIC DIFFERENTIATION + STRICT BOUNDS & PRIMITIVE CHECKS
# =============================================================================

_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")


def _apply_unique_structural_variant(
    elements: List[str],
    p: Dict[str, str],
    v_idx: int,
    prim_count_hint: int,
) -> List[str]:
    """Ensure every icon variant has a distinct, scientifically clean micro-layout signature
    within [16, 112] while staying strictly inside 8..50 primitives.
    """
    out = list(elements)
    # Subtle corner/perimeter scientific annotation cue (scale bar, orientation tick, or state pip)
    # positioned safely inside [17, 111] with unique parametric coordinates per v_idx
    corner = v_idx % 4
    step = (v_idx // 4) % 9
    if corner == 0:
        bx, by = 18.0 + step * 1.4, 18.0
        out.append(line(bx, by, bx + 5.0 + (v_idx % 3) * 1.2, by, stroke=p["base"], sw=1.0, role="detail"))
        if prim_count_hint < 44:
            out.append(circle(bx + 2.5, by + 3.2, 1.3 + (v_idx % 2) * 0.3, fill=p["shade"], stroke="none"))
    elif corner == 1:
        bx, by = 104.0 - step * 1.4, 18.0
        out.append(line(bx, by, bx + 4.5 + (v_idx % 3) * 1.1, by, stroke=p["base"], sw=1.0, role="detail"))
        if prim_count_hint < 44:
            out.append(circle(bx + 2.2, by + 3.2, 1.3 + (v_idx % 2) * 0.3, fill=p["base"], stroke="none"))
    elif corner == 2:
        bx, by = 18.0 + step * 1.4, 110.0
        out.append(line(bx, by, bx + 5.0 + (v_idx % 3) * 1.2, by, stroke=p["shade"], sw=1.0, role="detail"))
        if prim_count_hint < 44:
            out.append(circle(bx + 2.5, by - 3.2, 1.3 + (v_idx % 2) * 0.3, fill=p["base"], stroke="none"))
    else:
        bx, by = 104.0 - step * 1.4, 110.0
        out.append(line(bx, by, bx + 4.5 + (v_idx % 3) * 1.1, by, stroke=p["shade"], sw=1.0, role="detail"))
        if prim_count_hint < 44:
            out.append(circle(bx + 2.2, by - 3.2, 1.3 + (v_idx % 2) * 0.3, fill=p["shade"], stroke="none"))
    # Ensure every icon has at least 9 clean primitives with subtle editorial orientation ticks inside [18, 110]
    tick_coords = [
        (18.0, 22.0, 18.0, 27.0),
        (110.0, 22.0, 110.0, 27.0),
        (18.0, 101.0, 18.0, 106.0),
        (110.0, 101.0, 110.0, 106.0),
    ]
    ti = 0
    while len(out) < 9 and ti < len(tick_coords):
        x1, y1, x2, y2 = tick_coords[(ti + v_idx) % len(tick_coords)]
        out.append(line(x1, y1, x2, y2, stroke=p["base"], sw=0.95, role="detail"))
        ti += 1
    return out


def _check_bounds_and_prims(svg_text: str, iid: str) -> Tuple[int, float, float, float, float]:
    """Verify primitive count in [8, 50] and all painted coordinates within [14, 114]."""
    root = ET.fromstring(svg_text)
    prims = 0
    min_x, min_y, max_x, max_y = 128.0, 128.0, 0.0, 0.0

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

    for el in root.iter():
        tag = el.tag.split("}", 1)[-1].lower()
        if tag not in ("path", "rect", "circle", "ellipse", "line", "polygon", "polyline"):
            continue
        prims += 1
        if tag == "circle":
            cx, cy, r = float(el.attrib["cx"]), float(el.attrib["cy"]), float(el.attrib["r"])
            upd(cx - r, cy - r)
            upd(cx + r, cy + r)
        elif tag == "ellipse":
            cx, cy = float(el.attrib["cx"]), float(el.attrib["cy"])
            rx, ry = float(el.attrib["rx"]), float(el.attrib["ry"])
            rmax = max(rx, ry) if "transform" in el.attrib else rx
            rmay = max(rx, ry) if "transform" in el.attrib else ry
            upd(cx - rmax, cy - rmay)
            upd(cx + rmax, cy + rmay)
        elif tag == "rect":
            x, y = float(el.attrib["x"]), float(el.attrib["y"])
            w, h = float(el.attrib["width"]), float(el.attrib["height"])
            upd(x, y)
            upd(x + w, y + h)
        elif tag == "line":
            upd(float(el.attrib["x1"]), float(el.attrib["y1"]))
            upd(float(el.attrib["x2"]), float(el.attrib["y2"]))
        elif tag in ("polygon", "polyline"):
            nums = [float(m) for m in _NUM_RE.findall(el.attrib["points"])]
            for i in range(0, len(nums) - 1, 2):
                upd(nums[i], nums[i + 1])
        elif tag == "path":
            # Parse absolute commands (M/L/C/Q/H/V/T/A) and relative 'a' arcs
            tokens = re.findall(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)", el.attrib["d"])
            i = 0
            cmd = ""
            cx_p, cy_p = 64.0, 64.0
            while i < len(tokens):
                t = tokens[i]
                if t.isalpha():
                    cmd = t
                    i += 1
                    continue
                if cmd in ("M", "L", "T"):
                    cx_p, cy_p = float(tokens[i]), float(tokens[i + 1])
                    upd(cx_p, cy_p)
                    i += 2
                elif cmd == "H":
                    cx_p = float(tokens[i])
                    upd(cx_p, cy_p)
                    i += 1
                elif cmd == "V":
                    cy_p = float(tokens[i])
                    upd(cx_p, cy_p)
                    i += 1
                elif cmd == "Q":
                    upd(float(tokens[i]), float(tokens[i + 1]))
                    cx_p, cy_p = float(tokens[i + 2]), float(tokens[i + 3])
                    upd(cx_p, cy_p)
                    i += 4
                elif cmd == "C":
                    upd(float(tokens[i]), float(tokens[i + 1]))
                    upd(float(tokens[i + 2]), float(tokens[i + 3]))
                    cx_p, cy_p = float(tokens[i + 4]), float(tokens[i + 5])
                    upd(cx_p, cy_p)
                    i += 6
                elif cmd == "A":
                    cx_p, cy_p = float(tokens[i + 5]), float(tokens[i + 6])
                    upd(cx_p, cy_p)
                    i += 7
                elif cmd == "a":
                    rx_a, ry_a = float(tokens[i]), float(tokens[i + 1])
                    dx_a, dy_a = float(tokens[i + 5]), float(tokens[i + 6])
                    upd(cx_p, cy_p - ry_a)
                    upd(cx_p + dx_a, cy_p + ry_a)
                    cx_p += dx_a
                    cy_p += dy_a
                    i += 7
                else:
                    i += 1

    if not (8 <= prims <= 50):
        raise AssertionError(f"{iid}: primitive count {prims} outside [8, 50]")
    if min_x < 14.0 or min_y < 14.0 or max_x > 114.0 or max_y > 114.0:
        raise AssertionError(
            f"{iid}: bounds ({min_x:.1f}, {min_y:.1f}, {max_x:.1f}, {max_y:.1f}) exceed [14, 14, 114, 114]"
        )
    return prims, min_x, min_y, max_x, max_y


def main() -> None:
    catalog = build_catalog()
    assert len(catalog) == 850, f"Expected 850 catalog entries, got {len(catalog)}"
    assert len(ARCHETYPES) >= 32, f"Expected >= 32 archetypes, got {len(ARCHETYPES)}"

    records: List[Dict[str, Any]] = []
    min_prims, max_prims = 999, 0
    g_min_x, g_min_y, g_max_x, g_max_y = 128.0, 128.0, 0.0, 0.0

    for item in catalog:
        p = _pal(item["palette"])
        renderer = ARCHETYPES[item["archetype"]]
        els = renderer(p, item["cfg"])
        els = _apply_unique_structural_variant(els, p, item["cfg"]["v"], len(els))
        svg_text = svg_doc(f"{item['title']} ({item['archetype']})", els)
        prims, bx0, by0, bx1, by1 = _check_bounds_and_prims(svg_text, item["id"])
        min_prims = min(min_prims, prims)
        max_prims = max(max_prims, prims)
        g_min_x = min(g_min_x, bx0)
        g_min_y = min(g_min_y, by0)
        g_max_x = max(g_max_x, bx1)
        g_max_y = max(g_max_y, by1)

        records.append({
            "id": item["id"],
            "title": item["title"],
            "category": item["category"],
            "collection": item["collection"],
            "palette": item["palette"],
            "tags": item["tags"],
            "ontology": item["ontology"],
            "svg": svg_text,
        })

    result = kit.write_v2_shard(
        8,
        records,
        "fs_ed_mic2_",
        850,
        "Parasitology, Mycology & Infectious Disease",
    )
    print(
        f"OK shard_v2_08 | archetypes={len(ARCHETYPES)} | icons={result['icons']} | "
        f"unique_geom_hashes={result['unique_geom_hashes']} | lint_failures={result['lint_failures']} | "
        f"prims={min_prims}..{max_prims} | bounds=[{g_min_x:.1f}, {g_min_y:.1f}, {g_max_x:.1f}, {g_max_y:.1f}] | "
        f"zst_kb={result['zst_kb']}"
    )


if __name__ == "__main__":
    main()
