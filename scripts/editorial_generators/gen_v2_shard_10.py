#!/usr/bin/env python3
"""Swarm Agent V2-10: Biomaterials, Hydrogels, Nanomedicine, Bioelectronics & Tissue Engineering.

Generates and strictly validates 800 CC0-1.0 Editorial Flat-Scientific icons (`fs_ed_mat2_*`)
across 43 genuinely distinct geometric archetype renderers, writing:
  corpus/editorial_scientific/expansion_50k/shard_v2_10.jsonl.zst
"""
from __future__ import annotations

import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import svg_kit as kit

PAL = kit.PALETTES
TISSUE_BG = kit.TISSUE_HEXES[0]
TISSUE_BORDER = kit.TISSUE_HEXES[1]
WHITE = kit.WHITE_LUMEN

# ---------------------------------------------------------------------------
# Geometric & Editorial Drawing Helpers
# ---------------------------------------------------------------------------

def _pal(name: str) -> Dict[str, str]:
    return PAL[name]


def _accent(primary: str, override: str | None = None) -> Dict[str, str]:
    if override and override in PAL:
        return PAL[override]
    order = {
        "slate_blue": "terracotta",
        "sage_teal": "muted_ochre",
        "terracotta": "slate_blue",
        "muted_ochre": "sage_teal",
        "dusty_plum": "sage_teal",
        "lab_graphite": "slate_blue",
    }
    return PAL[order.get(primary, "sage_teal")]


def _wave_d(
    x1: float, y1: float, x2: float, y2: float, amp: float, cycles: float, phase: float = 0.0, steps: int = 24
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-6:
        return f"M {kit.fmt(x1)} {kit.fmt(y1)}"
    nx, ny = -dy / L, dx / L
    pts = []
    for i in range(steps + 1):
        u = i / steps
        off = amp * math.sin(2.0 * math.pi * cycles * u + phase)
        pts.append((x1 + u * dx + off * nx, y1 + u * dy + off * ny))
    return f"M {kit.fmt(pts[0][0])} {kit.fmt(pts[0][1])} " + " ".join(
        f"L {kit.fmt(x)} {kit.fmt(y)}" for x, y in pts[1:]
    )


def _zigzag_d(
    x1: float, y1: float, x2: float, y2: float, amp: float, teeth: int, phase_sign: float = 1.0
) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    nx, ny = -dy / L, dx / L
    pts = []
    for i in range(teeth + 1):
        u = i / teeth
        off = amp * phase_sign * (1.0 if i % 2 == 1 else -1.0)
        pts.append((x1 + u * dx + off * nx, y1 + u * dy + off * ny))
    return f"M {kit.fmt(pts[0][0])} {kit.fmt(pts[0][1])} " + " ".join(
        f"L {kit.fmt(x)} {kit.fmt(y)}" for x, y in pts[1:]
    )


def _arrow_head_d(x: float, y: float, angle_deg: float, size: float = 4.2) -> str:
    a = math.radians(angle_deg)
    a1 = a + math.radians(150)
    a2 = a - math.radians(150)
    x1, y1 = x + size * math.cos(a1), y + size * math.sin(a1)
    x2, y2 = x + size * math.cos(a2), y + size * math.sin(a2)
    return f"M {kit.fmt(x1)} {kit.fmt(y1)} L {kit.fmt(x)} {kit.fmt(y)} L {kit.fmt(x2)} {kit.fmt(y2)}"


def _y_antibody_d(cx: float, cy: float, angle_deg: float, scale: float = 1.0) -> str:
    """Y-shaped IgG/Fab ligand rooted at (cx, cy) pointing outward along angle_deg."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    # Stem from 0 to 6*scale, fork at +-35 deg to 11.5*scale
    sx, sy = cx + 6.0 * scale * ca, cy + 6.0 * scale * sa
    a1, a2 = a + math.radians(36), a - math.radians(36)
    f1x, f1y = sx + 5.6 * scale * math.cos(a1), sy + 5.6 * scale * math.sin(a1)
    f2x, f2y = sx + 5.6 * scale * math.cos(a2), sy + 5.6 * scale * math.sin(a2)
    return (
        f"M {kit.fmt(cx)} {kit.fmt(cy)} L {kit.fmt(sx)} {kit.fmt(sy)} "
        f"M {kit.fmt(sx)} {kit.fmt(sy)} L {kit.fmt(f1x)} {kit.fmt(f1y)} "
        f"M {kit.fmt(sx)} {kit.fmt(sy)} L {kit.fmt(f2x)} {kit.fmt(f2y)}"
    )


def _hex_pts(cx: float, cy: float, r: float, rot_deg: float = 0.0) -> List[Tuple[float, float]]:
    return kit.regular_polygon_pts(cx, cy, r, 6, rot_deg=rot_deg)


def _batched_circles_path(centers: Sequence[Tuple[float, float]], r: float) -> str:
    rs = kit.fmt(r)
    r2s = kit.fmt(2.0 * r)
    return " ".join(
        f"M {kit.fmt(cx - r)} {kit.fmt(cy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0"
        for cx, cy in centers
    )


# ---------------------------------------------------------------------------
# Group A: Hydrogel Network Architectures (Archetypes 1..9)
# ---------------------------------------------------------------------------

def render_01_hydrogel_covalent(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Covalent crosslinked hydrogel network with polymer chains & tetrahedral/4-arm junctions."""
    els: List[str] = []
    density = cfg.get("density", 3)  # 2, 3, or 4 grid
    swollen = cfg.get("swollen", False)
    frame_rx = cfg.get("frame_rx", 12.0)
    node_shape = cfg.get("node_shape", "circle")  # circle | diamond | square
    cargo = cfg.get("cargo", 0)
    amp = cfg.get("amp", 2.4)
    phase = cfg.get("phase", 0.0)

    pad = 18.0 if swollen else 22.0
    w = 128.0 - 2.0 * pad
    els.append(kit.rect(pad, pad, w, w, rx=frame_rx, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    xs = [pad + (i + 1) * w / (density + 1) for i in range(density)]
    ys = [pad + (j + 1) * w / (density + 1) for j in range(density)]

    # Wavy horizontal & vertical polymer strands batched into 2 paths
    h_cmds: List[str] = []
    for j, y in enumerate(ys):
        h_cmds.append(_wave_d(pad + 3.0, y, pad + w - 3.0, y, amp, density * 0.75, phase + j * 1.1, steps=22))
    v_cmds: List[str] = []
    for i, x in enumerate(xs):
        v_cmds.append(_wave_d(x, pad + 3.0, x, pad + w - 3.0, amp, density * 0.75, phase + i * 1.3 + 0.5, steps=22))
    els.append(kit.path(" ".join(h_cmds), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
    els.append(kit.path(" ".join(v_cmds), fill="none", stroke=p["base"], sw=1.15, role="detail"))

    if cfg.get("diag", False):
        d_cmds = [
            _wave_d(xs[0], ys[0], xs[-1], ys[-1], amp * 0.6, 1.5, phase, steps=16),
            _wave_d(xs[-1], ys[0], xs[0], ys[-1], amp * 0.6, 1.5, phase + 1.0, steps=16),
        ]
        els.append(kit.path(" ".join(d_cmds), fill="none", stroke=acc["shade"], sw=0.95, role="detail", dash="3 2"))

    # Crosslink nodes
    r_node = 3.1 if density <= 3 else 2.5
    if density == 2:
        for cx, cy in ((pad + 8, pad + 8), (pad + w - 8, pad + 8), (pad + 8, pad + w - 8), (pad + w - 8, pad + w - 8)):
            els.append(kit.circle(cx, cy, 1.8, fill=p["base"], stroke="none"))
    if node_shape == "circle":
        for x in xs:
            for y in ys:
                els.append(kit.circle(x, y, r_node, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    elif node_shape == "diamond":
        for x in xs:
            for y in ys:
                pts = [(x, y - r_node * 1.2), (x + r_node * 1.2, y), (x, y + r_node * 1.2), (x - r_node * 1.2, y)]
                els.append(kit.polygon(pts, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    else:
        for x in xs:
            for y in ys:
                els.append(kit.rect(x - r_node, y - r_node, 2 * r_node, 2 * r_node, rx=1.0, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))

    if cargo > 0:
        pts_c = [(pad + 0.25 * w, pad + 0.25 * w), (pad + 0.75 * w, pad + 0.25 * w),
                 (pad + 0.25 * w, pad + 0.75 * w), (pad + 0.75 * w, pad + 0.75 * w)][:cargo]
        for cx, cy in pts_c:
            els.append(kit.circle(cx, cy, 3.6, fill=WHITE, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_02_hydrogel_eggbox(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Ionic egg-box alginate-Ca2+ hydrogel with zigzag G-block ribbons chelating divalent cations."""
    els: List[str] = []
    pairs = cfg.get("pairs", 2)  # 2 or 3 paired ribbons
    teeth = cfg.get("teeth", 6)
    ion_r = cfg.get("ion_r", 4.2)
    amp = cfg.get("amp", 4.6)
    frame = cfg.get("frame", True)
    valency_ring = cfg.get("valency_ring", True)

    if frame:
        els.append(kit.rect(18, 20, 92, 88, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))

    y_centers = [44.0, 84.0] if pairs == 2 else [36.0, 64.0, 92.0]
    gap = 9.0 if pairs == 2 else 7.2
    ribbon_cmds: List[str] = []
    coord_cmds: List[str] = []
    ion_centers: List[Tuple[float, float]] = []

    x1, x2 = 24.0, 104.0
    for yc in y_centers:
        ribbon_cmds.append(_zigzag_d(x1, yc - gap, x2, yc - gap, amp, teeth, phase_sign=-1.0))
        ribbon_cmds.append(_zigzag_d(x1, yc + gap, x2, yc + gap, amp, teeth, phase_sign=1.0))
        # Divalent ions sit inside the concave egg-box pockets (odd indices)
        for i in range(1, teeth, 2):
            u = i / teeth
            ix = x1 + u * (x2 - x1)
            ion_centers.append((ix, yc))
            # Chelation coordination dashes to top & bottom carboxylate pockets
            coord_cmds.append(
                f"M {kit.fmt(ix)} {kit.fmt(yc - ion_r)} L {kit.fmt(ix)} {kit.fmt(yc - gap - amp + 1.5)} "
                f"M {kit.fmt(ix)} {kit.fmt(yc + ion_r)} L {kit.fmt(ix)} {kit.fmt(yc + gap + amp - 1.5)}"
            )

    els.append(kit.path(" ".join(coord_cmds), fill="none", stroke=acc["shade"], sw=0.95, role="detail", dash="2 2"))
    els.append(kit.path(" ".join(ribbon_cmds), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    for ix, iy in ion_centers:
        els.append(kit.circle(ix, iy, ion_r, fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
        if valency_ring:
            els.append(kit.circle(ix, iy, ion_r * 0.42, fill=WHITE, stroke="none"))
    return els


def render_03_hydrogel_dynamic_selfheal(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Dynamic covalent / supramolecular self-healing hydrogel bridging across a fracture plane."""
    els: List[str] = []
    gap = cfg.get("gap", 12.0)  # crack width
    bridges = cfg.get("bridges", 4)
    bond_kind = cfg.get("bond_kind", "imine")  # imine | host_guest | boronate | hydrogen
    crack_tilt = cfg.get("crack_tilt", 3.0)

    cx = 64.0
    lx = cx - gap * 0.5
    rx = cx + gap * 0.5

    # Left & right hydrogel slabs with jagged fracture edge
    left_d = (
        f"M 20 26 L {kit.fmt(lx)} 26 L {kit.fmt(lx - crack_tilt)} 46 L {kit.fmt(lx + crack_tilt)} 64 "
        f"L {kit.fmt(lx - crack_tilt)} 82 L {kit.fmt(lx)} 102 L 20 102 Q 16 102 16 98 L 16 30 Q 16 26 20 26 Z"
    )
    right_d = (
        f"M {kit.fmt(rx)} 26 L 108 26 Q 112 26 112 30 L 112 98 Q 112 102 108 102 L {kit.fmt(rx)} 102 "
        f"L {kit.fmt(rx - crack_tilt)} 82 L {kit.fmt(rx + crack_tilt)} 64 L {kit.fmt(rx - crack_tilt)} 46 Z"
    )
    els.append(kit.path(left_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.path(right_d, fill=acc["tint"] if cfg.get("dual_block") else p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Internal polymer mesh lines inside left and right blocks
    mesh_l = " ".join(_wave_d(21, y, lx - 5, y, 1.8, 1.5, y * 0.1, 12) for y in (38, 64, 90))
    mesh_r = " ".join(_wave_d(rx + 5, y, 107, y, 1.8, 1.5, y * 0.1, 12) for y in (38, 64, 90))
    els.append(kit.path(mesh_l, fill="none", stroke=p["base"], sw=1.0, role="detail"))
    els.append(kit.path(mesh_r, fill="none", stroke=p["base"], sw=1.0, role="detail"))

    # Dynamic reversible bonds across the gap
    ys = [34.0 + i * (60.0 / max(1, bridges - 1)) for i in range(bridges)]
    for y in ys:
        els.append(kit.line(lx - 4, y, rx + 4, y, stroke=acc["stroke"], sw=1.2, role="detail", dash="3 2" if bond_kind == "hydrogen" else None))
        if bond_kind == "host_guest":
            # Macrocycle ring + threaded guest knob
            els.append(kit.ellipse(cx - 2.2, y, 4.2, 5.2, fill="none", stroke=acc["stroke"], sw=1.25, role="detail"))
            els.append(kit.circle(cx + 2.6, y, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        elif bond_kind == "boronate":
            els.append(kit.polygon([(cx, y - 4), (cx + 4.5, y), (cx, y + 4), (cx - 4.5, y)], fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        elif bond_kind == "imine":
            els.append(kit.circle(cx - 2.5, y, 2.4, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
            els.append(kit.circle(cx + 2.5, y, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        else:
            els.append(kit.circle(cx, y, 2.6, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))

    # Healing convergence arrows at top & bottom
    arr_d = (
        f"M 46 19 L 58 19 {_arrow_head_d(58, 19, 0, 3.2)} "
        f"M 82 19 L 70 19 {_arrow_head_d(70, 19, 180, 3.2)} "
        f"M 46 109 L 58 109 {_arrow_head_d(58, 109, 0, 3.2)} "
        f"M 82 109 L 70 109 {_arrow_head_d(70, 109, 180, 3.2)}"
    )
    els.append(kit.path(arr_d, fill="none", stroke=acc["stroke"], sw=1.2, role="detail"))
    return els


def render_04_hydrogel_double_network(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Double-network & interpenetrating polymer network (IPN / semi-IPN)."""
    els: List[str] = []
    semi_ipn = cfg.get("semi_ipn", False)
    primary_cells = cfg.get("primary_cells", 3)
    secondary_waves = cfg.get("secondary_waves", 3)
    shape = cfg.get("shape", "square")  # square | circle | hex

    if shape == "circle":
        els.append(kit.circle(64, 64, 46, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    elif shape == "hex":
        els.append(kit.polygon(_hex_pts(64, 64, 47, 30), fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    else:
        els.append(kit.rect(18, 18, 92, 92, rx=12, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Rigid primary brittle network (straight/angular struts + square nodes)
    xs = [32.0 + i * (64.0 / (primary_cells - 1)) for i in range(primary_cells)]
    ys = [32.0 + j * (64.0 / (primary_cells - 1)) for j in range(primary_cells)]
    p_cmds: List[str] = []
    for y in ys:
        p_cmds.append(f"M {kit.fmt(xs[0])} {kit.fmt(y)} L {kit.fmt(xs[-1])} {kit.fmt(y)}")
    for x in xs:
        p_cmds.append(f"M {kit.fmt(x)} {kit.fmt(ys[0])} L {kit.fmt(x)} {kit.fmt(ys[-1])}")
    els.append(kit.path(" ".join(p_cmds), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Ductile secondary loosely-crosslinked network (wavy diagonal & sinusoidal chains)
    s_cmds: List[str] = []
    for k in range(secondary_waves):
        off = -24.0 + k * (48.0 / max(1, secondary_waves - 1))
        s_cmds.append(_wave_d(26, 64 + off, 102, 64 + off, 5.2, 2.2, k * 1.2, 24))
        if not semi_ipn:
            s_cmds.append(_wave_d(64 + off, 26, 64 + off, 102, 5.2, 2.2, k * 1.2 + 0.8, 24))
    els.append(kit.path(" ".join(s_cmds), fill="none", stroke=acc["stroke"], sw=1.25, role="detail"))

    # Primary junctions (squares) & secondary sacrificial/loose junctions (circles)
    for x in xs:
        for y in ys:
            els.append(kit.rect(x - 2.6, y - 2.6, 5.2, 5.2, rx=0.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    if not semi_ipn:
        for k in range(min(4, len(xs) - 1)):
            mx = 0.5 * (xs[k] + xs[k + 1])
            my = 0.5 * (ys[k] + ys[k + 1])
            els.append(kit.circle(mx, my, 3.0, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def render_05_hydrogel_photocrosslink(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Photocrosslinked UV/visible-light hydrogel (GelMA/PEGDA) with photon beam curing prepolymer."""
    els: List[str] = []
    rays = cfg.get("rays", 3)
    cure_depth = cfg.get("cure_depth", 0.55)  # fraction of vat cured
    beam_w = cfg.get("beam_w", 28.0)
    mask_slits = cfg.get("mask_slits", False)

    # Top light source emitter housing
    els.append(kit.rect(48, 16, 32, 10, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.35, role="contour"))
    # Photon cone
    cone_d = f"M 52 26 L {kit.fmt(64 - beam_w)} 56 L {kit.fmt(64 + beam_w)} 56 L 76 26 Z"
    els.append(kit.path(cone_d, fill=acc["tint"], stroke="none"))

    # Optional photomask
    if mask_slits:
        els.append(kit.rect(24, 44, 24, 4, rx=1, fill=PAL["lab_graphite"]["shade"], stroke=PAL["lab_graphite"]["stroke"], sw=1.0, role="detail"))
        els.append(kit.rect(80, 44, 24, 4, rx=1, fill=PAL["lab_graphite"]["shade"], stroke=PAL["lab_graphite"]["stroke"], sw=1.0, role="detail"))

    # Wavy photon rays
    ray_cmds = []
    for i in range(rays):
        rx_top = 56.0 + i * (16.0 / max(1, rays - 1))
        rx_bot = (64.0 - beam_w * 0.65) + i * (1.3 * beam_w / max(1, rays - 1))
        ray_cmds.append(_wave_d(rx_top, 27, rx_bot, 54, 1.8, 2.5, i * 0.9, 16))
    els.append(kit.path(" ".join(ray_cmds), fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))

    # Bottom hydrogel container / mold
    vat_top, vat_bot = 56.0, 110.0
    vat_h = vat_bot - vat_top
    cure_y = vat_top + vat_h * cure_depth
    els.append(kit.rect(22, vat_top, 84, vat_h, rx=6, fill=WHITE, stroke=p["stroke"], sw=1.45, role="contour"))
    # Cured crosslinked gel zone (top cured by light)
    els.append(kit.rect(23, vat_top + 1, 82, cure_y - vat_top - 1, rx=4, fill=p["tint"], stroke="none"))
    els.append(kit.line(23, cure_y, 105, cure_y, stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))

    # Crosslinked mesh in cured zone
    mesh_cmds = [
        _wave_d(27, vat_top + 9, 101, vat_top + 9, 2.0, 3.0, 0.0, 20),
        _wave_d(27, vat_top + 21, 101, vat_top + 21, 2.0, 3.0, 1.2, 20),
    ]
    for x in (40, 64, 88):
        mesh_cmds.append(f"M {x} {kit.fmt(vat_top + 4)} L {x} {kit.fmt(cure_y - 3)}")
    els.append(kit.path(" ".join(mesh_cmds), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))

    # Photoinitiator radical nodes in cured zone
    for x in (40, 64, 88):
        els.append(kit.circle(x, vat_top + 15, 2.7, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))

    # Uncured free monomer oligomers in lower liquid zone
    liq_y = 0.5 * (cure_y + vat_bot)
    for x in (34, 54, 74, 94):
        els.append(kit.path(_wave_d(x - 6, liq_y, x + 6, liq_y + 2, 1.6, 1.0, x * 0.2, 10), fill="none", stroke=p["base"], sw=1.1, role="detail"))
    return els


def render_06_hydrogel_thermoresponsive(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Thermoresponsive sol-gel transition (LCST/UCST): dispersed coils -> collapsed gel network."""
    els: List[str] = []
    ucst = cfg.get("ucst", False)  # LCST heats to gel, UCST cools to gel
    micellar = cfg.get("micellar", False)
    n_coils = cfg.get("n_coils", 4)

    # Left sol box & right gel box
    els.append(kit.rect(16, 28, 38, 72, rx=8, fill=WHITE, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.rect(74, 28, 38, 72, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))

    # Left: dispersed random polymer coils (sol state)
    coil_cmds = []
    for i in range(n_coils):
        cy = 38.0 + i * (52.0 / max(1, n_coils - 1))
        coil_cmds.append(_wave_d(21, cy, 49, cy, 3.2, 2.0, i * 1.4, 16))
    els.append(kit.path(" ".join(coil_cmds), fill="none", stroke=p["base"], sw=1.25, role="detail"))

    # Center transition arrow + thermal wave/symbol
    els.append(kit.path(f"M 56 64 L 72 64 {_arrow_head_d(72, 64, 0, 3.6)}", fill="none", stroke=acc["stroke"], sw=1.4, role="contour"))
    # Thermometer / thermal glyph above arrow
    els.append(kit.rect(61.5, 22, 5, 22, rx=2.5, fill=WHITE, stroke=acc["stroke"], sw=1.15, role="detail"))
    els.append(kit.circle(64, 46, 5.2, fill=acc["base"] if not ucst else PAL["slate_blue"]["base"], stroke=acc["stroke"], sw=1.15, role="detail"))
    els.append(kit.line(64, 30 if not ucst else 38, 64, 43, stroke=acc["stroke"], sw=1.4, role="detail"))

    # Right: gelled network (micellar packing or entangled physical network)
    if micellar:
        centers = [(85, 42), (101, 46), (86, 64), (100, 68), (85, 86), (101, 88)]
        net_d = "M 85 42 L 101 46 L 100 68 L 86 64 Z M 86 64 L 85 86 L 101 88 L 100 68"
        els.append(kit.path(net_d, fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        for cx, cy in centers:
            els.append(kit.circle(cx, cy, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(kit.circle(cx, cy, 2.0, fill=acc["base"], stroke="none"))
    else:
        g_cmds = [
            _wave_d(79, 40, 107, 40, 2.5, 2.0, 0.0, 14),
            _wave_d(79, 64, 107, 64, 2.5, 2.0, 1.0, 14),
            _wave_d(79, 88, 107, 88, 2.5, 2.0, 2.0, 14),
            _wave_d(85, 33, 85, 95, 2.5, 2.5, 0.5, 16),
            _wave_d(101, 33, 101, 95, 2.5, 2.5, 1.5, 16),
        ]
        els.append(kit.path(" ".join(g_cmds), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        for x in (85, 101):
            for y in (40, 64, 88):
                els.append(kit.circle(x, y, 2.6, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def render_07_hydrogel_degradable(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """pH / enzyme-degradable (MMP-cleavable / hydrolytic) hydrogel releasing encapsulated cargo."""
    els: List[str] = []
    cleaved = cfg.get("cleaved", True)
    n_release = cfg.get("n_release", 4)
    enzyme_pac = cfg.get("enzyme_pac", True)

    # Outer partially eroded hydrogel boundary
    bound_d = (
        "M 24 22 L 96 22 Q 104 22 104 30 L 104 68 Q 92 72 94 84 Q 84 92 74 96 "
        "L 24 96 Q 18 96 18 88 L 18 30 Q 18 22 24 22 Z"
    )
    els.append(kit.path(bound_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Intact network strands (left/top)
    intact_d = (
        _wave_d(23, 38, 98, 38, 2.0, 2.5, 0.0, 18) + " " +
        _wave_d(23, 62, 74, 62, 2.0, 2.0, 1.0, 14) + " " +
        _wave_d(23, 84, 62, 84, 1.8, 1.5, 0.4, 12) + " " +
        _wave_d(38, 26, 38, 92, 2.0, 2.2, 0.5, 16) + " " +
        _wave_d(64, 26, 64, 84, 2.0, 2.0, 1.2, 16)
    )
    els.append(kit.path(intact_d, fill="none", stroke=p["stroke"], sw=1.2, role="detail"))

    # Cleavable peptide / ester linkers (highlighted orange/accent bars)
    linkers = [(51, 38), (80, 38), (51, 62), (38, 50), (64, 50)]
    for lx, ly in linkers:
        els.append(kit.rect(lx - 4.0, ly - 2.0, 8.0, 4.0, rx=1.5, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))

    # Cleaved broken ends near bottom-right
    if cleaved:
        els.append(kit.path("M 74 62 L 82 62 M 90 62 L 99 62 M 64 76 L 64 82", fill="none", stroke=acc["stroke"], sw=1.25, role="detail", dash="2 2"))
        # Enzyme Pac-Man / protease glyph cleaving the linker
        if enzyme_pac:
            pac_d = "M 86 68 L 93 62 A 9 9 0 1 0 93 74 Z"
            els.append(kit.path(pac_d, fill=acc["tint"], stroke=acc["stroke"], sw=1.3, role="contour"))

    # Released cargo particles diffusing outward to bottom-right
    rel_pts = [(84, 96), (96, 88), (104, 102), (92, 107), (108, 86)][:n_release]
    for rx, ry in rel_pts:
        els.append(kit.circle(rx, ry, 3.6, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    els.append(kit.path(f"M 70 76 L 86 92 {_arrow_head_d(86, 92, 45, 3.4)}", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    return els


def render_08_hydrogel_cryogel(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Macroporous cryogel with thick polymer walls surrounding ice-templated macropores."""
    els: List[str] = []
    layout = cfg.get("layout", "isotropic")  # isotropic | aligned | radial
    cells = cfg.get("cells", 3)
    shape = cfg.get("shape", "disc")  # disc | block

    if shape == "disc":
        els.append(kit.circle(64, 64, 46, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
    else:
        els.append(kit.rect(18, 22, 92, 84, rx=10, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))

    # Large white/tinted macropores carved into the polymer wall
    if layout == "aligned":
        pores = [
            (36, 44, 7.5, 16), (55, 42, 7.0, 17), (74, 45, 7.5, 16), (92, 46, 6.5, 14),
            (36, 84, 7.5, 15), (55, 83, 7.0, 16), (74, 84, 7.5, 15), (92, 82, 6.5, 13),
        ]
    elif layout == "radial":
        pores = [(64, 64, 9.5, 9.5)]
        for i in range(6):
            a = math.radians(i * 60 + 15)
            pores.append((64 + 24 * math.cos(a), 64 + 24 * math.sin(a), 10.5, 7.5))
    else:
        pores = [
            (44, 42, 11, 9), (74, 38, 12, 9), (92, 58, 9, 11),
            (38, 68, 10, 11), (64, 64, 12, 10), (82, 84, 11, 9), (52, 88, 10, 8),
        ]

    for idx, (px, py, rx, ry) in enumerate(pores):
        rot = f"rotate({(idx * 27) % 60 - 30} {kit.fmt(px)} {kit.fmt(py)})" if layout == "isotropic" else None
        els.append(kit.ellipse(px, py, rx, ry, fill=WHITE, stroke=p["stroke"], sw=1.2, role="detail", transform=rot))

    # Interconnecting pore throats (dashed channels)
    els.append(kit.path("M 54 44 L 62 42 M 52 66 L 56 65 M 74 70 L 78 76", fill="none", stroke=p["tint"], sw=1.1, role="detail"))

    # Optional infiltrating cells inside macropores
    for idx in range(min(cells, len(pores))):
        px, py, _, _ = pores[idx]
        els.append(kit.circle(px, py, 3.8, fill=acc["tint"], stroke=acc["stroke"], sw=1.0, role="detail"))
        els.append(kit.circle(px + 0.6, py - 0.5, 1.5, fill=acc["base"], stroke="none"))
    return els


def render_09_hydrogel_microgel_jammed(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Granular jammed microgel / MAP scaffold with annealed interparticle necks & void channels."""
    els: List[str] = []
    hetero = cfg.get("hetero", False)  # mixed two-population microgels
    annealed = cfg.get("annealed", True)
    migrating_cells = cfg.get("migrating_cells", 2)
    r_base = cfg.get("r_base", 12.0)

    # Close-packed microgel cluster inside [18..110]
    centers = [
        (40, 40, r_base), (64, 36, r_base * 0.96), (88, 42, r_base),
        (32, 64, r_base * 0.96), (56, 60, r_base * 1.04), (80, 64, r_base * 0.98), (98, 62, r_base * 0.82),
        (42, 88, r_base), (66, 86, r_base * 0.98), (90, 88, r_base * 0.92),
    ]
    # Background perfusable interstitial void tint
    els.append(kit.rect(18, 22, 94, 82, rx=14, fill=WHITE, stroke=p["shade"], sw=1.1, role="detail"))

    # Annealed crosslink necks between neighboring microgels
    if annealed:
        neck_pairs = [(0, 1), (1, 2), (0, 3), (0, 4), (1, 4), (2, 5), (3, 4), (4, 5), (5, 6), (3, 7), (4, 7), (4, 8), (5, 8), (5, 9), (7, 8), (8, 9)]
        neck_cmds = []
        for a, b in neck_pairs:
            x1, y1, _ = centers[a]
            x2, y2, _ = centers[b]
            mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
            neck_cmds.append(f"M {kit.fmt(mx - 2.5)} {kit.fmt(my)} L {kit.fmt(mx + 2.5)} {kit.fmt(my)}")
        els.append(kit.path(" ".join(neck_cmds), fill="none", stroke=acc["stroke"], sw=1.45, role="detail"))

    # Microgel spheres
    for idx, (cx, cy, r) in enumerate(centers):
        use_acc = hetero and (idx % 3 == 1)
        pal_i = acc if use_acc else p
        els.append(kit.circle(cx, cy, r, fill=pal_i["tint"], stroke=pal_i["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(cx - r * 0.22, cy - r * 0.18, r * 0.35, fill=pal_i["base"], stroke="none"))

    # Migrating cells in interstitial pores
    void_pts = [(48, 49), (71, 50), (54, 75), (78, 76)][:migrating_cells]
    for vx, vy in void_pts:
        els.append(kit.ellipse(vx, vy, 4.6, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


# ---------------------------------------------------------------------------
# Group B: Fibrous & Porous Scaffolds (Archetypes 10..15)
# ---------------------------------------------------------------------------

def render_10_electrospun_fibers(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Electrospun nanofiber mat: random isotropic, uniaxially aligned, coaxial core-shell, or beaded."""
    els: List[str] = []
    mode = cfg.get("mode", "random")  # random | aligned | coaxial | beaded | crosshatch
    angle = cfg.get("angle", 0.0)
    n_fibers = cfg.get("n_fibers", 9)

    els.append(kit.rect(18, 18, 92, 92, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    if mode == "aligned":
        for i in range(n_fibers):
            y = 26.0 + i * (76.0 / max(1, n_fibers - 1))
            dy = math.tan(math.radians(angle)) * 36.0
            y1 = max(21.0, min(107.0, y - dy))
            y2 = max(21.0, min(107.0, y + dy))
            col = p["stroke"] if i % 2 == 0 else p["shade"]
            els.append(kit.path(_wave_d(22, y1, 106, y2, 1.0, 1.5, i * 0.7, 16), fill="none", stroke=col, sw=1.35, role="detail"))
    elif mode == "coaxial":
        for i in range(5):
            y = 30.0 + i * 17.0
            els.append(kit.rect(22, y - 3.6, 84, 7.2, rx=3.6, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(kit.line(25, y, 103, y, stroke=acc["tint"], sw=1.6, role="detail"))
            els.append(kit.line(25, y, 103, y, stroke=acc["stroke"], sw=0.95, role="detail", dash="4 2"))
    elif mode == "crosshatch":
        for i in range(5):
            v = 28.0 + i * 18.0
            els.append(kit.line(22, v, 106, v, stroke=p["stroke"], sw=1.35, role="detail"))
            els.append(kit.line(v, 22, v, 106, stroke=acc["stroke"], sw=1.25, role="detail"))
    else:
        # Random isotropic electrospun web (deterministic non-overlapping criss-cross)
        segs = [
            (22, 30, 106, 86), (22, 82, 106, 28), (34, 22, 96, 106), (92, 22, 30, 106),
            (22, 56, 106, 48), (22, 68, 106, 74), (54, 22, 68, 106), (74, 22, 50, 106),
            (22, 42, 84, 106), (44, 22, 106, 66), (22, 96, 106, 40), (22, 24, 62, 106),
        ][:n_fibers]
        for idx, (x1, y1, x2, y2) in enumerate(segs):
            col = p["stroke"] if idx % 3 == 0 else (p["shade"] if idx % 3 == 1 else acc["stroke"])
            els.append(kit.path(_wave_d(x1, y1, x2, y2, 1.8, 1.5, idx * 0.9, 14), fill="none", stroke=col, sw=1.2, role="detail"))
        if mode == "beaded":
            for bx, by in ((42, 43), (64, 58), (82, 71), (52, 78), (76, 40)):
                els.append(kit.ellipse(bx, by, 4.4, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    return els


def render_11_printed_lattice_scaffold(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """3D-printed porous scaffold lattice: 0/90 logpile, honeycomb, gyroid, or triangular truss."""
    els: List[str] = []
    pattern = cfg.get("pattern", "logpile")  # logpile | honeycomb | gyroid | truss
    layers = cfg.get("layers", 4)

    if pattern == "honeycomb":
        els.append(kit.rect(18, 18, 92, 92, rx=8, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        r = 11.5
        dx = r * 1.78
        dy = r * 1.55
        centers = [
            (43, 40), (43 + dx, 40), (43 + 2 * dx, 40),
            (43 + 0.5 * dx, 40 + dy), (43 + 1.5 * dx, 40 + dy),
            (43, 40 + 2 * dy), (43 + dx, 40 + 2 * dy), (43 + 2 * dx, 40 + 2 * dy),
        ]
        for cx, cy in centers:
            els.append(kit.polygon(_hex_pts(cx, cy, r * 0.82, 30), fill=WHITE, stroke=p["stroke"], sw=1.2, role="detail"))
    elif pattern == "gyroid":
        els.append(kit.rect(18, 18, 92, 92, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        for i in range(5):
            y = 28.0 + i * 18.0
            els.append(kit.path(_wave_d(22, y, 106, y, 6.2, 2.0, i * math.pi, 24), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
            els.append(kit.path(_wave_d(22, y, 106, y, 6.2, 2.0, i * math.pi + 1.5, 24), fill="none", stroke=acc["shade"], sw=1.2, role="detail"))
    elif pattern == "truss":
        els.append(kit.rect(18, 18, 92, 92, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        ys = [28, 52, 76, 100]
        cmds = []
        for y in ys:
            cmds.append(f"M 22 {y} L 106 {y}")
        for j in range(3):
            y0, y1 = ys[j], ys[j + 1]
            for x in (22, 50, 78):
                cmds.append(f"M {x} {y0} L {x + 14} {y1} L {x + 28} {y0}")
        els.append(kit.path(" ".join(cmds), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        for y in ys:
            for x in (22, 50, 78, 106):
                els.append(kit.circle(x, y, 2.4, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    else:
        # 0/90 orthogonal 3D-printed logpile struts
        els.append(kit.rect(18, 18, 92, 92, rx=6, fill=WHITE, stroke=p["stroke"], sw=1.4, role="contour"))
        step = 76.0 / (layers - 1)
        # Back vertical struts
        for i in range(layers):
            x = 26.0 + i * step
            els.append(kit.rect(x - 3.5, 20, 7.0, 88, rx=2.5, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
        # Front horizontal struts
        for i in range(layers):
            y = 26.0 + i * step
            els.append(kit.rect(20, y - 3.5, 88, 7.0, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        if layers <= 3:
            for i in range(layers):
                v = 26.0 + i * step
                els.append(kit.circle(v, v, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    return els


def render_12_decellularized_ecm(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Decellularized ECM (dECM) matrix: collagen bundles, elastin waves, laminin crosses & lacunae."""
    els: List[str] = []
    n_lacunae = cfg.get("n_lacunae", 3)
    show_laminin = cfg.get("show_laminin", True)
    show_pg = cfg.get("show_pg", True)

    els.append(kit.rect(18, 18, 92, 92, rx=14, fill=TISSUE_BG, stroke=p["stroke"], sw=1.45, role="contour"))

    # Thick collagen bundles
    col_cmds = [
        _wave_d(20, 34, 108, 42, 3.0, 1.5, 0.0, 20),
        _wave_d(20, 68, 108, 60, 3.2, 1.5, 1.2, 20),
        _wave_d(20, 94, 108, 98, 2.5, 1.5, 2.0, 20),
    ]
    els.append(kit.path(" ".join(col_cmds), fill="none", stroke=p["base"], sw=1.65, role="contour"))

    # Wavy elastin fibers
    el_cmds = [
        _wave_d(30, 20, 42, 108, 4.0, 3.0, 0.4, 22),
        _wave_d(86, 20, 76, 108, 4.0, 3.0, 1.8, 22),
    ]
    els.append(kit.path(" ".join(el_cmds), fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))

    # Acellular cleared lacunae (ghost pockets where native cells were removed)
    lac_pts = [(54, 46, 10, 7), (78, 76, 11, 7.5), (36, 80, 9, 6.5)][:n_lacunae]
    for lx, ly, rx, ry in lac_pts:
        els.append(kit.ellipse(lx, ly, rx, ry, fill=WHITE, stroke=p["shade"], sw=1.05, role="detail"))

    # Cruciform laminin glycoprotein
    if show_laminin:
        lx, ly = 64, 64
        els.append(kit.path(f"M {lx} {ly - 10} L {lx} {ly + 12} M {lx - 9} {ly - 2} L {lx + 9} {ly - 2}", fill="none", stroke=acc["stroke"], sw=1.35, role="detail"))
        for dx, dy in ((0, -10), (-9, -2), (9, -2)):
            els.append(kit.circle(lx + dx, ly + dy, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))

    # Proteoglycan bottlebrush (GAG bristles along core)
    if show_pg:
        pg_d = "M 26 52 L 46 52 " + " ".join(f"M {x} 47 L {x} 57" for x in (29, 33, 37, 41, 45))
        els.append(kit.path(pg_d, fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
    # Fine reticular ECM microfibrils
    for rx1, ry1, rx2, ry2 in ((24, 26, 44, 30), (80, 26, 102, 32), (24, 98, 48, 102)):
        els.append(kit.line(rx1, ry1, rx2, ry2, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
    return els


def render_13_collagen_triple_helix(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Collagen triple-helix fibril: 3 intertwined alpha-chains with D-periodic banding."""
    els: List[str] = []
    orientation = cfg.get("orientation", "horizontal")  # horizontal | diagonal | vertical
    turns = cfg.get("turns", 2.5)
    amp = cfg.get("amp", 12.0)
    banding = cfg.get("banding", True)
    crosslinks = cfg.get("crosslinks", 3)

    if orientation == "vertical":
        x1, y1, x2, y2 = 64.0, 18.0, 64.0, 110.0
    elif orientation == "diagonal":
        x1, y1, x2, y2 = 22.0, 104.0, 106.0, 24.0
    else:
        x1, y1, x2, y2 = 18.0, 64.0, 110.0, 64.0

    # Background D-periodic fibril envelope if banding enabled
    if banding and orientation == "horizontal":
        els.append(kit.rect(18, 46, 92, 36, rx=14, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
        for bx in (32, 52, 72, 92):
            els.append(kit.rect(bx, 47, 7, 34, fill=p["base"], stroke="none"))

    # 3 phase-shifted alpha chains (0, 120, 240 deg)
    colors = [p["stroke"], p["shade"], acc["stroke"]]
    sws = [1.55, 1.45, 1.4]
    for k in range(3):
        phase = k * (2.0 * math.pi / 3.0)
        d = _wave_d(x1, y1, x2, y2, amp, turns, phase, steps=36)
        els.append(kit.path(d, fill="none", stroke=colors[k], sw=sws[k], role="contour"))

    # Lysyl oxidase / intermolecular crosslink dots + telopeptide end caps & D-period ticks
    dx, dy = x2 - x1, y2 - y1
    for i in range(crosslinks):
        u = (i + 1.0) / (crosslinks + 1.0)
        cx, cy = x1 + u * dx, y1 + u * dy
        els.append(kit.circle(cx, cy, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    for u in (0.04, 0.28, 0.50, 0.72, 0.96):
        tx, ty = x1 + u * dx, y1 + u * dy
        els.append(kit.circle(tx, ty, 2.0, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


def render_14_freeze_dried_scaffold(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Freeze-dried / lyophilized porous sponge scaffold in 3D cylinder or slab cutaway."""
    els: List[str] = []
    geom = cfg.get("geom", "cylinder")  # cylinder | cube
    lamellar = cfg.get("lamellar", False)
    n_pores = cfg.get("n_pores", 9)

    if geom == "cylinder":
        # 3D cylinder body
        body_d = "M 24 38 L 24 90 A 40 14 0 0 0 104 90 L 104 38 Z"
        els.append(kit.path(body_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.ellipse(64, 38, 40, 14, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Top pores on ellipse face
        for px, py in ((44, 37), (60, 34), (78, 38), (64, 43)):
            els.append(kit.ellipse(px, py, 5.0, 2.4, fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
        if lamellar:
            for x in (34, 46, 58, 70, 82, 94):
                els.append(kit.line(x, 54, x, 94, stroke=p["shade"], sw=1.15, role="detail"))
        else:
            pore_pts = [(36, 62), (52, 68), (68, 60), (86, 66), (42, 82), (60, 86), (78, 80), (92, 84), (50, 56)][:n_pores]
            for px, py in pore_pts:
                els.append(kit.circle(px, py, 4.2, fill=WHITE, stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # Isometric 3D porous cube
        top_pts = [(64, 20), (104, 36), (64, 52), (24, 36)]
        left_pts = [(24, 36), (64, 52), (64, 104), (24, 88)]
        right_pts = [(64, 52), (104, 36), (104, 88), (64, 104)]
        els.append(kit.polygon(top_pts, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.polygon(left_pts, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.polygon(right_pts, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Pores on visible faces
        for px, py in ((52, 36), (68, 33), (74, 42), (38, 60), (50, 74), (36, 78), (78, 64), (92, 58), (82, 82))[:n_pores]:
            els.append(kit.circle(px, py, 3.6, fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_15_composite_osteochondral(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Biphasic / gradient osteochondral & mineral-composite scaffold with tidemark."""
    els: List[str] = []
    zones = cfg.get("zones", 3)  # 2 or 3
    minerals = cfg.get("minerals", 8)
    chondrocytes = cfg.get("chondrocytes", 4)

    # Outer plug frame
    els.append(kit.rect(22, 18, 84, 92, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Bottom mineralized subchondral bone zone
    els.append(kit.rect(23, 72, 82, 37, rx=6, fill=acc["tint"], stroke="none"))
    # Middle calcified tidemark band
    if zones == 3:
        els.append(kit.rect(23, 56, 82, 16, fill=TISSUE_BG, stroke="none"))
        els.append(kit.path(_wave_d(23, 56, 105, 56, 2.0, 3.5, 0.0, 22), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(kit.path(_wave_d(23, 72, 105, 72, 2.2, 3.5, 1.0, 22), fill="none", stroke=acc["stroke"], sw=1.3, role="contour"))

    # Upper cartilaginous vertical/arcuate collagen fibers + chondrocytes
    for x in (34, 49, 64, 79, 94):
        els.append(kit.line(x, 23, x, 54 if zones == 3 else 68, stroke=p["shade"], sw=1.05, role="detail"))
    ch_pts = [(41, 34), (64, 30), (86, 36), (54, 46), (76, 46)][:chondrocytes]
    for cx, cy in ch_pts:
        els.append(kit.ellipse(cx, cy, 4.4, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Bottom hydroxyapatite / TCP mineral crystals (hexagons/diamonds)
    min_pts = [(34, 84), (50, 82), (66, 86), (82, 82), (94, 88), (42, 98), (60, 99), (78, 98), (92, 99)][:minerals]
    for mx, my in min_pts:
        els.append(kit.polygon(_hex_pts(mx, my, 4.0, 0), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


# ---------------------------------------------------------------------------
# Group C: Nanocarriers & Molecular Assemblies (Archetypes 16..27)
# ---------------------------------------------------------------------------

def render_16_liposome_bilayer(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """True bilayer liposome / stealth PEGylated liposome with outer & inner head rings + radial tails."""
    els: List[str] = []
    r_out = cfg.get("r_out", 38.0)
    r_in = cfg.get("r_in", 25.0)
    n_heads = cfg.get("n_heads", 20)
    peg = cfg.get("peg", False)
    cargo = cfg.get("cargo", 5)  # hydrophilic cargo inside lumen
    lipophilic = cfg.get("lipophilic", 0)  # hydrophobic drug embedded in bilayer

    cx, cy = 64.0, 64.0
    # Hydrophobic bilayer annulus
    els.append(kit.circle(cx, cy, r_out, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.circle(cx, cy, r_in, fill=WHITE, stroke=p["stroke"], sw=1.35, role="contour"))

    # Radial inward/outward hydrophobic acyl tails batched in one path
    tail_cmds: List[str] = []
    outer_heads: List[Tuple[float, float]] = []
    inner_heads: List[Tuple[float, float]] = []
    r_mid = 0.5 * (r_out + r_in)

    for i in range(n_heads):
        a = 2.0 * math.pi * i / n_heads
        ca, sa = math.cos(a), math.sin(a)
        outer_heads.append((cx + r_out * ca, cy + r_out * sa))
        # Paired tails from outer head inward
        tx, ty = -sa, ca
        for side in (-1.1, 1.1):
            sx = cx + (r_out - 2.2) * ca + side * tx
            sy = cy + (r_out - 2.2) * sa + side * ty
            ex = cx + (r_mid + 0.8) * ca + side * tx
            ey = cy + (r_mid + 0.8) * sa + side * ty
            tail_cmds.append(f"M {kit.fmt(sx)} {kit.fmt(sy)} L {kit.fmt(ex)} {kit.fmt(ey)}")

    n_in = max(10, int(n_heads * (r_in / r_out)))
    for i in range(n_in):
        a = 2.0 * math.pi * i / n_in
        ca, sa = math.cos(a), math.sin(a)
        inner_heads.append((cx + r_in * ca, cy + r_in * sa))
        tx, ty = -sa, ca
        for side in (-1.0, 1.0):
            sx = cx + (r_in + 2.2) * ca + side * tx
            sy = cy + (r_in + 2.2) * sa + side * ty
            ex = cx + (r_mid - 0.8) * ca + side * tx
            ey = cy + (r_mid - 0.8) * sa + side * ty
            tail_cmds.append(f"M {kit.fmt(sx)} {kit.fmt(sy)} L {kit.fmt(ex)} {kit.fmt(ey)}")

    els.append(kit.path(" ".join(tail_cmds), fill="none", stroke=p["shade"], sw=0.9, role="detail"))
    els.append(kit.path(_batched_circles_path(outer_heads, 2.3), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    els.append(kit.path(_batched_circles_path(inner_heads, 2.0), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Optional PEG stealth brush chains on exterior
    if peg:
        peg_cmds = []
        for i in range(8):
            a = 2.0 * math.pi * i / 8.0 + 0.2
            x1, y1 = cx + (r_out + 2.5) * math.cos(a), cy + (r_out + 2.5) * math.sin(a)
            x2, y2 = cx + (r_out + 10.5) * math.cos(a), cy + (r_out + 10.5) * math.sin(a)
            peg_cmds.append(_wave_d(x1, y1, x2, y2, 1.4, 1.5, i, 10))
        els.append(kit.path(" ".join(peg_cmds), fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))

    # Hydrophilic cargo in aqueous lumen
    cargo_pts = [(cx, cy), (cx - 9, cy - 6), (cx + 9, cy - 5), (cx - 7, cy + 8), (cx + 8, cy + 7), (cx, cy - 12)][:cargo]
    for kx, ky in cargo_pts:
        els.append(kit.circle(kx, ky, 3.2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))

    # Optional lipophilic cargo inside hydrophobic bilayer
    for i in range(lipophilic):
        a = math.radians(35 + i * (360 / max(1, lipophilic)))
        els.append(kit.circle(cx + r_mid * math.cos(a), cy + r_mid * math.sin(a), 2.8, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    if cargo < 3:
        for deg in (0, 90, 180, 270):
            a = math.radians(deg)
            els.append(kit.circle(cx + r_out * math.cos(a), cy + r_out * math.sin(a), 2.5, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


def render_17_micelle_monolayer(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Monolayer polymeric/lipid micelle, reverse micelle, or worm-like cylindrical micelle."""
    els: List[str] = []
    kind = cfg.get("kind", "spherical")  # spherical | reverse | worm
    n_heads = cfg.get("n_heads", 18)
    core_cargo = cfg.get("core_cargo", 4)

    cx, cy = 64.0, 64.0
    if kind == "worm":
        # Elongated cylindrical/filomicelle capsule
        els.append(kit.rect(20, 44, 88, 40, rx=20, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.rect(30, 54, 68, 20, rx=10, fill=acc["tint"], stroke=acc["shade"], sw=1.0, role="detail"))
        heads = []
        tail_cmds = []
        for x in (34, 46, 58, 70, 82, 94):
            heads.extend([(x, 44), (x, 84)])
            tail_cmds.append(f"M {x} 46.5 L {x} 54 M {x} 81.5 L {x} 74")
        for a_deg in (120, 150, 180, 210, 240):
            a = math.radians(a_deg)
            heads.append((40 + 20 * math.cos(a), 64 + 20 * math.sin(a)))
        for a_deg in (-60, -30, 0, 30, 60):
            a = math.radians(a_deg)
            heads.append((88 + 20 * math.cos(a), 64 + 20 * math.sin(a)))
        els.append(kit.path(" ".join(tail_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        els.append(kit.path(_batched_circles_path(heads, 2.5), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        for x in (44, 58, 72, 84)[:core_cargo]:
            els.append(kit.circle(x, 64, 3.6, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        els.append(kit.line(34, 60, 94, 60, stroke=acc["shade"], sw=0.9, role="detail", dash="3 3"))
        els.append(kit.line(34, 68, 94, 68, stroke=acc["shade"], sw=0.9, role="detail", dash="3 3"))
    else:
        r_outer = 40.0 if kind == "spherical" else 20.0
        r_tail_end = 18.0 if kind == "spherical" else 42.0
        if kind == "spherical":
            els.append(kit.circle(cx, cy, 40, fill=p["tint"], stroke="none"))
            els.append(kit.circle(cx, cy, 19, fill=acc["tint"], stroke=acc["shade"], sw=1.1, role="detail"))
        else:
            els.append(kit.circle(cx, cy, 44, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
            els.append(kit.circle(cx, cy, 20, fill=WHITE, stroke=p["stroke"], sw=1.35, role="contour"))

        heads = []
        tail_cmds = []
        for i in range(n_heads):
            a = 2.0 * math.pi * i / n_heads
            ca, sa = math.cos(a), math.sin(a)
            heads.append((cx + r_outer * ca, cy + r_outer * sa))
            x1, y1 = cx + (r_outer + (-2.8 if kind == "spherical" else 2.8)) * ca, cy + (r_outer + (-2.8 if kind == "spherical" else 2.8)) * sa
            x2, y2 = cx + r_tail_end * ca, cy + r_tail_end * sa
            tail_cmds.append(_wave_d(x1, y1, x2, y2, 1.3, 1.5, i, 10))
        els.append(kit.path(" ".join(tail_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(kit.path(_batched_circles_path(heads, 3.0), fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))

        c_pts = [(cx - 6, cy - 5), (cx + 6, cy - 4), (cx - 5, cy + 6), (cx + 6, cy + 5), (cx, cy)][:core_cargo]
        for kx, ky in c_pts:
            els.append(kit.circle(kx, ky, 3.2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        for deg in (0, 90, 180, 270):
            a = math.radians(deg)
            els.append(kit.circle(cx + r_outer * math.cos(a), cy + r_outer * math.sin(a), 3.1, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_18_polymersome_vesicle(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Block-copolymer polymersome with thick diblock/triblock membrane wall & optional channel."""
    els: List[str] = []
    r_out = cfg.get("r_out", 44.0)
    wall = cfg.get("wall", 14.0)
    patchy = cfg.get("patchy", False)
    porin = cfg.get("porin", False)
    cargo = cfg.get("cargo", 4)

    cx, cy = 64.0, 64.0
    r_in = r_out - wall
    # Thick hydrophobic block copolymer shell
    els.append(kit.circle(cx, cy, r_out, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.circle(cx, cy, r_out - 3.5, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
    els.append(kit.circle(cx, cy, r_in + 3.5, fill=p["base"], stroke=p["shade"], sw=0.95, role="detail"))
    els.append(kit.circle(cx, cy, r_in, fill=WHITE, stroke=p["stroke"], sw=1.45, role="contour"))

    # Coiled hydrophobic polymer chains inside thick membrane wall
    coil_cmds = []
    r_mid = 0.5 * (r_out + r_in)
    for i in range(12):
        a = 2.0 * math.pi * i / 12.0
        x1, y1 = cx + (r_in + 2.5) * math.cos(a), cy + (r_in + 2.5) * math.sin(a)
        x2, y2 = cx + (r_out - 2.5) * math.cos(a), cy + (r_out - 2.5) * math.sin(a)
        coil_cmds.append(_wave_d(x1, y1, x2, y2, 1.8, 1.5, i, 10))
    els.append(kit.path(" ".join(coil_cmds), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))

    # Optional asymmetric patchy domain arc
    if patchy:
        a1, a2 = math.radians(-50), math.radians(50)
        d_arc = (
            f"M {kit.fmt(cx + r_out * math.cos(a1))} {kit.fmt(cy + r_out * math.sin(a1))} "
            f"A {kit.fmt(r_out)} {kit.fmt(r_out)} 0 0 1 {kit.fmt(cx + r_out * math.cos(a2))} {kit.fmt(cy + r_out * math.sin(a2))} "
            f"L {kit.fmt(cx + r_in * math.cos(a2))} {kit.fmt(cy + r_in * math.sin(a2))} "
            f"A {kit.fmt(r_in)} {kit.fmt(r_in)} 0 0 0 {kit.fmt(cx + r_in * math.cos(a1))} {kit.fmt(cy + r_in * math.sin(a1))} Z"
        )
        els.append(kit.path(d_arc, fill=acc["base"], stroke=acc["stroke"], sw=1.3, role="contour"))

    # Optional transmembrane porin channel
    if porin:
        els.append(kit.rect(cx - 5, cy - r_out - 2, 10, wall + 4, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="contour"))
        els.append(kit.line(cx, cy - r_out - 1, cx, cy - r_in + 1, stroke=WHITE, sw=1.6, role="detail"))

    # Encapsulated enzyme/drug cargo
    c_pts = [(cx - 7, cy - 6), (cx + 8, cy - 4), (cx - 5, cy + 8), (cx + 7, cy + 7), (cx, cy)][:cargo]
    for kx, ky in c_pts:
        els.append(kit.circle(kx, ky, 3.8, fill=acc["tint"], stroke=acc["stroke"], sw=1.05, role="detail"))
    if cargo == 0:
        for deg in (45, 135, 225, 315):
            a = math.radians(deg)
            els.append(kit.circle(cx + r_mid * math.cos(a), cy + r_mid * math.sin(a), 2.2, fill=p["stroke"], stroke="none"))
    return els


def render_19_mrna_lnp_cutaway(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Multi-component mRNA-LNP cutaway: PEG-lipid, DSPC monolayer, cholesterol, ionizable lipid & mRNA."""
    els: List[str] = []
    payload = cfg.get("payload", "mrna")  # mrna | sirna | crispr_rnp | sa_rna
    peg_density = cfg.get("peg_density", 8)
    n_pockets = cfg.get("n_pockets", 4)
    p3 = PAL["muted_ochre"] if p != PAL["muted_ochre"] else PAL["sage_teal"]

    cx, cy, R = 64.0, 64.0, 38.0
    # Outer lipid nanoparticle sphere
    els.append(kit.circle(cx, cy, R, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Cutaway inner core revealing ionizable lipid matrix
    els.append(kit.circle(cx, cy, R - 6.5, fill=WHITE, stroke=p["shade"], sw=1.05, role="detail"))

    # Outer DSPC helper phospholipid heads + cholesterol wedges around perimeter
    dspc_heads = []
    chol_cmds = []
    for i in range(18):
        a = 2.0 * math.pi * i / 18.0
        ca, sa = math.cos(a), math.sin(a)
        if i % 3 == 0:
            # Cholesterol rigid sterol wedge embedded in outer shell
            x1, y1 = cx + (R - 5.5) * ca, cy + (R - 5.5) * sa
            x2, y2 = cx + (R - 0.5) * ca, cy + (R - 0.5) * sa
            chol_cmds.append(f"M {kit.fmt(x1)} {kit.fmt(y1)} L {kit.fmt(x2)} {kit.fmt(y2)}")
        else:
            dspc_heads.append((cx + R * ca, cy + R * sa))
    els.append(kit.path(" ".join(chol_cmds), fill="none", stroke=p3["stroke"], sw=1.6, role="detail"))
    els.append(kit.path(_batched_circles_path(dspc_heads, 2.3), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Outer PEG-lipid stealth chains
    peg_cmds = []
    for i in range(peg_density):
        a = 2.0 * math.pi * i / peg_density + 0.15
        x1, y1 = cx + (R + 2.2) * math.cos(a), cy + (R + 2.2) * math.sin(a)
        x2, y2 = cx + (R + 10.0) * math.cos(a), cy + (R + 10.0) * math.sin(a)
        peg_cmds.append(_wave_d(x1, y1, x2, y2, 1.4, 1.5, i, 8))
    els.append(kit.path(" ".join(peg_cmds), fill="none", stroke=p["shade"], sw=1.05, role="detail"))

    # Internal ionizable-lipid inverted-micelle pockets
    pocket_pts = [(50, 52), (78, 52), (52, 76), (76, 76), (64, 64)][:n_pockets]
    for px, py in pocket_pts:
        els.append(kit.circle(px, py, 9.5, fill=p3["tint"], stroke=p3["stroke"], sw=1.0, role="detail"))

    # Nucleic acid payload complexed inside pockets
    if payload == "sirna":
        for px, py in pocket_pts[:3]:
            els.append(kit.line(px - 5, py - 2, px + 5, py - 2, stroke=acc["stroke"], sw=1.3, role="detail"))
            els.append(kit.line(px - 5, py + 2, px + 5, py + 2, stroke=acc["base"], sw=1.3, role="detail"))
    elif payload == "crispr_rnp":
        els.append(kit.ellipse(58, 60, 11, 8, fill=acc["tint"], stroke=acc["stroke"], sw=1.25, role="contour"))
        els.append(kit.path(_wave_d(46, 74, 82, 74, 3.0, 2.5, 0.0, 18), fill="none", stroke=acc["stroke"], sw=1.35, role="detail"))
    else:
        # Coiled mRNA / saRNA strand weaving through ionizable lipid core
        mrna_d = (
            _wave_d(44, 52, 84, 52, 3.2, 2.5, 0.0, 18) + " " +
            _wave_d(46, 76, 82, 76, 3.2, 2.5, 1.2, 18) + " " +
            "M 84 52 Q 90 64 82 76"
        )
        els.append(kit.path(mrna_d, fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))
    return els


def render_20_solid_polymer_np(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """PLGA / solid polymeric / albumin / chitosan NP with cutaway showing dispersed drug matrix."""
    els: List[str] = []
    cutaway = cfg.get("cutaway", True)
    corona = cfg.get("corona", "peg")  # peg | none | surfactant | chitosan_shell
    n_drug = cfg.get("n_drug", 7)

    cx, cy, R = 64.0, 64.0, 37.0
    if corona == "chitosan_shell":
        els.append(kit.circle(cx, cy, R + 6, fill=acc["tint"], stroke=acc["stroke"], sw=1.3, role="contour"))
    elif corona == "peg":
        cmds = []
        for i in range(10):
            a = 2.0 * math.pi * i / 10.0
            cmds.append(_wave_d(cx + R * math.cos(a), cy + R * math.sin(a), cx + (R + 9) * math.cos(a), cy + (R + 9) * math.sin(a), 1.3, 1.5, i, 8))
        els.append(kit.path(" ".join(cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))

    els.append(kit.circle(cx, cy, R, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
    if cutaway:
        # 90-degree wedge cutaway revealing dense polymer matrix interior
        cut_d = f"M {cx} {cy} L {cx} {cy - R} A {R} {R} 0 0 1 {cx + R} {cy} Z"
        els.append(kit.path(cut_d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Dispersed drug nanodroplets/crystals in cutaway & matrix
        drug_pts = [(74, 46), (84, 52), (72, 56), (88, 42), (48, 54), (54, 76), (72, 78), (44, 72)][:n_drug]
    else:
        els.append(kit.circle(cx, cy, R - 5, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        drug_pts = [(50, 50), (76, 48), (64, 64), (48, 76), (78, 74), (64, 44), (64, 84)][:n_drug]

    for dx, dy in drug_pts:
        els.append(kit.circle(dx, dy, 3.4, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    els.append(kit.path("M 42 64 Q 52 58 60 66", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    return els


def render_21_mesoporous_silica_np(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Mesoporous silica nanoparticle (MSN) with radial or hexagonal pores & optional gatekeepers."""
    els: List[str] = []
    pore_type = cfg.get("pore_type", "radial")  # radial | hexagonal | rod
    gatekeepers = cfg.get("gatekeepers", False)
    n_channels = cfg.get("n_channels", 10)

    cx, cy = 64.0, 64.0
    if pore_type == "rod":
        els.append(kit.rect(20, 40, 88, 48, rx=22, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        for y in (50, 58, 66, 74):
            els.append(kit.line(28, y, 100, y, stroke=p["stroke"], sw=1.15, role="detail"))
            for x in (40, 60, 80):
                els.append(kit.circle(x, y, 2.2, fill=acc["base"], stroke="none"))
        if gatekeepers:
            for y in (50, 58, 66, 74):
                els.append(kit.circle(24, y, 2.6, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
                els.append(kit.circle(104, y, 2.6, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    elif pore_type == "hexagonal":
        els.append(kit.circle(cx, cy, 42, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        pore_pts = [(cx, cy)]
        for i in range(6):
            a = math.radians(i * 60)
            pore_pts.append((cx + 16 * math.cos(a), cy + 16 * math.sin(a)))
        for i in range(12):
            a = math.radians(i * 30 + 15)
            pore_pts.append((cx + 31 * math.cos(a), cy + 31 * math.sin(a)))
        els.append(kit.path(_batched_circles_path(pore_pts, 4.2), fill=WHITE, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(kit.path(_batched_circles_path(pore_pts[:7], 1.8), fill=acc["base"], stroke="none"))
        for i in range(6):
            a = math.radians(i * 60)
            els.append(kit.line(cx + 6 * math.cos(a), cy + 6 * math.sin(a), cx + 12 * math.cos(a), cy + 12 * math.sin(a), stroke=p["shade"], sw=0.95, role="detail"))
    else:
        # Radial dendritic mesopore channels
        R = 40.0
        els.append(kit.circle(cx, cy, R, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.circle(cx, cy, 11, fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
        chan_cmds = []
        cargo_pts = []
        cap_pts = []
        for i in range(n_channels):
            a = 2.0 * math.pi * i / n_channels
            ca, sa = math.cos(a), math.sin(a)
            tx, ty = -sa, ca
            # Parallel pore channel walls
            for side in (-2.2, 2.2):
                x1, y1 = cx + 12 * ca + side * tx, cy + 12 * sa + side * ty
                x2, y2 = cx + R * ca + side * tx, cy + R * sa + side * ty
                chan_cmds.append(f"M {kit.fmt(x1)} {kit.fmt(y1)} L {kit.fmt(x2)} {kit.fmt(y2)}")
            cargo_pts.append((cx + 25 * ca, cy + 25 * sa))
            if gatekeepers:
                cap_pts.append((cx + (R + 2.6) * ca, cy + (R + 2.6) * sa))
        els.append(kit.path(" ".join(chan_cmds), fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
        for kx, ky in cargo_pts[:6]:
            els.append(kit.circle(kx, ky, 2.2, fill=acc["base"], stroke="none"))
        if len(cargo_pts) > 6:
            els.append(kit.path(_batched_circles_path(cargo_pts[6:], 2.1), fill=acc["base"], stroke="none"))
        if gatekeepers:
            els.append(kit.path(_batched_circles_path(cap_pts, 3.0), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def render_22_gold_nanostructure(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Gold / plasmonic nanostructures: nanosphere, nanorod, nanostar, nanoshell, nanocage, bipyramid."""
    els: List[str] = []
    shape = cfg.get("shape", "nanosphere")  # nanosphere | nanorod | nanostar | nanoshell | nanocage | bipyramid
    ligands = cfg.get("ligands", True)
    spikes = cfg.get("spikes", 8)

    cx, cy = 64.0, 64.0
    if shape == "nanorod":
        els.append(kit.rect(22, 46, 84, 36, rx=18, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.rect(28, 52, 72, 24, rx=12, fill=p["tint"], stroke="none"))
        els.append(kit.line(34, 64, 94, 64, stroke=p["shade"], sw=1.2, role="detail", dash="4 3"))
        for x in (38, 52, 64, 76, 90):
            if ligands:
                els.append(kit.line(x, 46, x, 38, stroke=acc["stroke"], sw=1.1, role="detail"))
                els.append(kit.line(x, 82, x, 90, stroke=acc["stroke"], sw=1.1, role="detail"))
            else:
                els.append(kit.circle(x, 64, 1.8, fill=p["shade"], stroke="none"))
    elif shape == "nanostar":
        pts = []
        r_out, r_in = 44.0, 21.0
        for i in range(spikes * 2):
            a = math.radians(-90 + i * (180.0 / spikes))
            r = r_out if i % 2 == 0 else r_in
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        els.append(kit.polygon(pts, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(cx, cy, 13, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        for i in range(0, min(len(pts), 12), 2):
            els.append(kit.line(cx, cy, pts[i][0], pts[i][1], stroke=p["shade"], sw=0.9, role="detail"))
        if ligands:
            tips = [pts[i] for i in range(0, len(pts), 2)]
            els.append(kit.path(_batched_circles_path(tips, 2.2), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    elif shape == "nanoshell":
        els.append(kit.circle(cx, cy, 40, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.circle(cx, cy, 28, fill=acc["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(cx, cy, 14, fill=WHITE, stroke=acc["shade"], sw=1.0, role="detail"))
        for deg in (0, 60, 120, 180, 240, 300):
            a = math.radians(deg)
            els.append(kit.line(cx + 28 * math.cos(a), cy + 28 * math.sin(a), cx + 40 * math.cos(a), cy + 40 * math.sin(a), stroke=p["shade"], sw=0.95, role="detail"))
    elif shape == "nanocage":
        els.append(kit.rect(26, 26, 76, 76, rx=8, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.rect(38, 38, 52, 52, rx=4, fill=WHITE, stroke=p["stroke"], sw=1.35, role="contour"))
        # Corner pores characteristic of galvanic replacement nanocages
        for px, py in ((32, 32), (96, 32), (32, 96), (96, 96), (64, 32), (64, 96), (32, 64), (96, 64)):
            els.append(kit.circle(px, py, 3.6, fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
    elif shape == "bipyramid":
        pts = [(64, 18), (94, 64), (64, 110), (34, 64)]
        els.append(kit.polygon(pts, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.line(64, 18, 64, 110, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(kit.line(34, 64, 94, 64, stroke=p["shade"], sw=1.15, role="detail"))
        els.append(kit.polygon([(64, 34), (78, 64), (64, 94), (50, 64)], fill=p["tint"], stroke="none"))
        for fx, fy in ((64, 18), (94, 64), (64, 110), (34, 64), (64, 64)):
            els.append(kit.circle(fx, fy, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    else:
        # Faceted / spherical gold nanoparticle with thiol-PEG ligands
        els.append(kit.circle(cx, cy, 32, fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.polygon(_hex_pts(cx, cy, 24, 15), fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
        for deg in (15, 75, 135, 195, 255, 315):
            a = math.radians(deg)
            els.append(kit.line(cx, cy, cx + 24 * math.cos(a), cy + 24 * math.sin(a), stroke=p["shade"], sw=0.9, role="detail"))
        if ligands:
            cmds = []
            tips = []
            for i in range(10):
                a = 2.0 * math.pi * i / 10.0
                x1, y1 = cx + 32 * math.cos(a), cy + 32 * math.sin(a)
                x2, y2 = cx + 44 * math.cos(a), cy + 44 * math.sin(a)
                cmds.append(_wave_d(x1, y1, x2, y2, 1.3, 1.5, i, 8))
                tips.append((x2, y2))
            els.append(kit.path(" ".join(cmds), fill="none", stroke=acc["stroke"], sw=1.1, role="detail"))
            els.append(kit.path(_batched_circles_path(tips, 2.2), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    return els


def render_23_spion_core_shell(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """SPION iron-oxide core-shell nanoparticle with crystalline magnetite core & magnetic field lines."""
    els: List[str] = []
    field_lines = cfg.get("field_lines", True)
    shell_layers = cfg.get("shell_layers", 1)  # 1 or 2
    core_sides = cfg.get("core_sides", 6)  # 6 | 8 | 4 (octahedral/cubic/hexagonal magnetite)

    cx, cy = 64.0, 64.0
    if field_lines:
        # Symmetrical magnetic dipole field loops left & right
        fl_d = (
            "M 64 26 C 24 22 20 106 64 102 "
            "M 64 26 C 104 22 108 106 64 102 "
            "M 64 34 C 36 32 34 96 64 94 "
            "M 64 34 C 92 32 94 96 64 94"
        )
        els.append(kit.path(fl_d, fill="none", stroke=acc["shade"], sw=1.05, role="detail", dash="3 2"))
        # Field direction arrow along dipole axis
        els.append(kit.path(f"M 64 18 L 64 30 {_arrow_head_d(64, 18, -90, 3.2)}", fill="none", stroke=acc["stroke"], sw=1.2, role="detail"))

    # Outer polymer/dextran/silica shell
    if shell_layers == 2:
        els.append(kit.circle(cx, cy, 34, fill=acc["tint"], stroke=acc["stroke"], sw=1.35, role="contour"))
    els.append(kit.circle(cx, cy, 27, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Crystalline iron oxide core (Fe3O4 / gamma-Fe2O3)
    els.append(kit.polygon(kit.regular_polygon_pts(cx, cy, 17, core_sides, rot_deg=-90), fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.polygon(kit.regular_polygon_pts(cx, cy, 10, core_sides, rot_deg=-90), fill=p["base"], stroke="none"))
    # Internal spin dipole arrow + magnetic pole & shell anchor markers
    els.append(kit.path(f"M 64 73 L 64 55 {_arrow_head_d(64, 55, -90, 3.2)}", fill="none", stroke=WHITE, sw=1.45, role="detail"))
    for px, py in ((64, 37), (64, 91), (37, 64), (91, 64)):
        els.append(kit.circle(px, py, 2.0, fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail"))
    return els


def render_24_dendrimer_branching(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Dendrimer G1-G4 radially symmetric branching polymer with terminal surface groups."""
    els: List[str] = []
    gen = cfg.get("gen", 3)  # 1, 2, 3, or 4
    arms = cfg.get("arms", 4)  # 3 or 4 core arms
    rot_deg = cfg.get("rot_deg", 0.0)
    guest_cargo = cfg.get("guest_cargo", 0)

    cx, cy = 64.0, 64.0
    radii_map = {
        1: [16.0, 38.0],
        2: [14.0, 28.0, 42.0],
        3: [12.0, 23.0, 34.0, 44.0],
        4: [10.0, 19.0, 28.0, 37.0, 45.0],
    }
    radii = radii_map.get(gen, radii_map[3])

    # Subtle background solvation envelope
    els.append(kit.circle(cx, cy, 46, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))

    # Iterative radial bifurcation
    nodes_by_level: List[List[Tuple[float, float, float]]] = []  # (x, y, angle_rad)
    level0 = []
    for i in range(arms):
        a = math.radians(rot_deg + i * (360.0 / arms))
        level0.append((cx + radii[0] * math.cos(a), cy + radii[0] * math.sin(a), a))
    nodes_by_level.append(level0)

    branch_cmds = []
    for x, y, _ in level0:
        branch_cmds.append(f"M {kit.fmt(cx)} {kit.fmt(cy)} L {kit.fmt(x)} {kit.fmt(y)}")

    spread_base = math.pi / arms
    for lvl in range(1, len(radii)):
        prev = nodes_by_level[-1]
        cur = []
        r = radii[lvl]
        delta = spread_base * (0.52 ** lvl)
        for px, py, pa in prev:
            for sign in (-1.0, 1.0):
                na = pa + sign * delta
                nx, ny = cx + r * math.cos(na), cy + r * math.sin(na)
                cur.append((nx, ny, na))
                branch_cmds.append(f"M {kit.fmt(px)} {kit.fmt(py)} L {kit.fmt(nx)} {kit.fmt(ny)}")
        nodes_by_level.append(cur)

    els.append(kit.path(" ".join(branch_cmds), fill="none", stroke=p["stroke"], sw=1.25 if gen <= 3 else 1.05, role="contour"))

    # Central core + primary radial spokes as clean explicit lines
    els.append(kit.circle(cx, cy, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    for x, y, _ in level0:
        els.append(kit.line(cx, cy, x, y, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.circle(cx, cy, radii[0], fill="none", stroke=p["shade"], sw=0.85, role="detail"))

    # Interior branch nodes
    inner_pts = [(x, y) for lvl in nodes_by_level[:-1] for (x, y, _) in lvl]
    if inner_pts:
        els.append(kit.path(_batched_circles_path(inner_pts, 1.8), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    # Terminal surface functional groups
    term_pts = [(x, y) for (x, y, _) in nodes_by_level[-1]]
    term_r = 2.6 if gen <= 2 else (2.1 if gen == 3 else 1.65)
    els.append(kit.path(_batched_circles_path(term_pts, term_r), fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))

    # Optional guest drug molecules trapped in internal cavities
    for i in range(guest_cargo):
        a = math.radians(rot_deg + (i + 0.5) * (360.0 / max(1, guest_cargo)))
        els.append(kit.circle(cx + 21 * math.cos(a), cy + 21 * math.sin(a), 3.0, fill=WHITE, stroke=acc["stroke"], sw=1.0, role="detail"))
    return els


def render_25_carbon_nanomaterial(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Carbon nanotube (SWCNT/MWCNT rolled hex cylinder) or Graphene oxide nanosheet / Fullerene."""
    els: List[str] = []
    kind = cfg.get("kind", "swcnt")  # swcnt | mwcnt | graphene_oxide | fullerene
    functionalized = cfg.get("functionalized", True)

    if kind in ("swcnt", "mwcnt"):
        # Horizontal rolled cylindrical tube with perspective open ends
        els.append(kit.rect(24, 42, 80, 44, fill=p["tint"], stroke="none"))
        els.append(kit.line(24, 42, 104, 42, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.line(24, 86, 104, 86, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.ellipse(24, 64, 7.5, 22, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.ellipse(104, 64, 7.5, 22, fill=WHITE, stroke=p["stroke"], sw=1.45, role="contour"))
        if kind == "mwcnt":
            els.append(kit.ellipse(104, 64, 4.5, 14, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
            els.append(kit.line(31, 50, 100, 50, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
            els.append(kit.line(31, 78, 100, 78, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
        # Hexagonal graphene wall mesh along cylinder body
        hex_cmds = []
        for row, y in enumerate((50, 64, 78)):
            for col in range(5):
                hx = 38 + col * 13 + (6.5 if row == 1 else 0)
                if hx <= 94:
                    pts = _hex_pts(hx, y, 6.2, 0)
                    hex_cmds.append(f"M {kit.fmt(pts[0][0])} {kit.fmt(pts[0][1])} " + " ".join(f"L {kit.fmt(x)} {kit.fmt(y)}" for x, y in pts[1:]) + " Z")
        els.append(kit.path(" ".join(hex_cmds), fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        for bx in (42, 62, 82):
            els.append(kit.circle(bx, 64, 1.8, fill=p["shade"], stroke="none"))
        if functionalized:
            for fx, fy in ((46, 36), (68, 36), (86, 36), (56, 92), (78, 92)):
                els.append(kit.line(fx, 42 if fy < 64 else 86, fx, fy, stroke=acc["stroke"], sw=1.1, role="detail"))
                els.append(kit.circle(fx, fy, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    elif kind == "fullerene":
        cx, cy = 64.0, 64.0
        els.append(kit.circle(cx, cy, 40, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Truncated icosahedron central pentagon + 5 surrounding hexagons
        pent = kit.regular_polygon_pts(cx, cy, 13, 5, -90)
        els.append(kit.polygon(pent, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        spoke_cmds = []
        outer_ring = kit.regular_polygon_pts(cx, cy, 29, 5, -90)
        mid_ring = kit.regular_polygon_pts(cx, cy, 34, 10, -72)
        for i in range(5):
            spoke_cmds.append(f"M {kit.fmt(pent[i][0])} {kit.fmt(pent[i][1])} L {kit.fmt(outer_ring[i][0])} {kit.fmt(outer_ring[i][1])}")
            spoke_cmds.append(f"M {kit.fmt(outer_ring[i][0])} {kit.fmt(outer_ring[i][1])} L {kit.fmt(mid_ring[(2 * i) % 10][0])} {kit.fmt(mid_ring[(2 * i) % 10][1])}")
            spoke_cmds.append(f"M {kit.fmt(outer_ring[i][0])} {kit.fmt(outer_ring[i][1])} L {kit.fmt(mid_ring[(2 * i - 1) % 10][0])} {kit.fmt(mid_ring[(2 * i - 1) % 10][1])}")
        els.append(kit.path(" ".join(spoke_cmds), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        for px, py in pent:
            els.append(kit.circle(px, py, 1.8, fill=p["stroke"], stroke="none"))
        if functionalized:
            for ox, oy in outer_ring:
                els.append(kit.circle(ox, oy, 2.6, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    else:
        # Graphene oxide / rGO tilted hexagonal honeycomb nanosheet
        sheet_pts = [(24, 58), (58, 28), (104, 46), (70, 96)]
        els.append(kit.polygon(sheet_pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        hex_cmds = []
        for gx, gy in ((52, 54), (66, 48), (80, 54), (58, 68), (72, 62), (64, 78)):
            pts = _hex_pts(gx, gy, 7.2, 15)
            hex_cmds.append(f"M {kit.fmt(pts[0][0])} {kit.fmt(pts[0][1])} " + " ".join(f"L {kit.fmt(x)} {kit.fmt(y)}" for x, y in pts[1:]) + " Z")
        els.append(kit.path(" ".join(hex_cmds), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        for gx, gy in ((52, 54), (66, 48), (80, 54), (58, 68), (72, 62), (64, 78)):
            els.append(kit.circle(gx, gy, 1.6, fill=p["shade"], stroke="none"))
        if functionalized:
            for ox, oy in ((34, 48), (62, 34), (96, 48), (76, 86), (52, 62), (76, 62)):
                els.append(kit.circle(ox, oy, 3.0, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def render_26_dna_origami_cage(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """DNA origami nanostructure: tetrahedron, wireframe octahedron, barrel, or hinged nanocage."""
    els: List[str] = []
    shape = cfg.get("shape", "tetrahedron")  # tetrahedron | octahedron | barrel | box
    cargo = cfg.get("cargo", True)

    if shape == "tetrahedron":
        top = (64.0, 20.0)
        bl = (24.0, 96.0)
        br = (104.0, 96.0)
        mid = (64.0, 74.0)
        # Back face tint
        els.append(kit.polygon([top, bl, br], fill=p["tint"], stroke="none"))
        # Back edges (dashed/lighter)
        els.append(kit.line(top[0], top[1], mid[0], mid[1], stroke=p["base"], sw=1.25, role="detail", dash="3 2"))
        els.append(kit.line(bl[0], bl[1], mid[0], mid[1], stroke=p["base"], sw=1.25, role="detail", dash="3 2"))
        els.append(kit.line(br[0], br[1], mid[0], mid[1], stroke=p["base"], sw=1.25, role="detail", dash="3 2"))
        # Front dsDNA helix edges using kit.bdna_helix (lean rung count)
        els.extend(kit.bdna_helix(top[0], top[1], bl[0], bl[1], 3.2, 2.5, p, n_rungs=7, sw=1.3))
        els.extend(kit.bdna_helix(top[0], top[1], br[0], br[1], 3.2, 2.5, p, n_rungs=7, sw=1.3))
        els.extend(kit.bdna_helix(bl[0], bl[1], br[0], br[1], 3.2, 2.5, p, n_rungs=7, sw=1.3))
        if cargo:
            els.append(kit.circle(64, 68, 7.5, fill=acc["base"], stroke=acc["stroke"], sw=1.25, role="contour"))
    elif shape == "barrel":
        # Parallel dsDNA helices bundled into a hollow DNA origami nanotube barrel
        els.append(kit.rect(28, 24, 72, 80, rx=14, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for x in (40, 56, 72, 88):
            els.extend(kit.bdna_helix(x, 28, x, 100, 3.0, 2.5, p, n_rungs=6, sw=1.2))
        # Staple crossover bridges
        for y in (44, 64, 84):
            els.append(kit.line(36, y, 92, y, stroke=acc["stroke"], sw=1.3, role="detail"))
    elif shape == "box":
        # Hinged DNA origami nanocage box with aptamer lock
        els.append(kit.rect(28, 42, 64, 60, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Open hinged lid
        lid_pts = [(28, 42), (46, 20), (104, 24), (92, 42)]
        els.append(kit.polygon(lid_pts, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Horizontal dsDNA staple striations
        for y in (52, 64, 76, 88):
            els.append(kit.line(32, y, 88, y, stroke=p["shade"], sw=1.1, role="detail"))
        # Aptamer lock clasp on right + hinge pin on left
        els.append(kit.circle(92, 42, 4.2, fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
        els.append(kit.circle(28, 42, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        if cargo:
            els.append(kit.circle(60, 72, 9.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.25, role="contour"))
    else:
        # Wireframe DNA octahedron
        top, bot = (64, 18), (64, 110)
        l, r, f, b = (22, 64), (106, 64), (56, 74), (72, 54)
        els.append(kit.polygon([top, l, bot, r], fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        back_d = f"M 64 18 L 72 54 L 64 110 M 22 64 L 72 54 L 106 64"
        els.append(kit.path(back_d, fill="none", stroke=p["base"], sw=1.1, role="detail", dash="3 2"))
        front_d = f"M 64 18 L 56 74 L 64 110 M 22 64 L 56 74 L 106 64"
        els.append(kit.path(front_d, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        for vx, vy in (top, bot, l, r, f):
            els.append(kit.circle(vx, vy, 3.2, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        if cargo:
            els.append(kit.circle(64, 64, 7.0, fill=acc["tint"], stroke=acc["stroke"], sw=1.2, role="detail"))
    return els


def render_27_ev_exosome_omv(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Exosome / EV & bacterial OMV using `svg_kit.lipid_bilayer` with tetraspanins & cargo."""
    els: List[str] = []
    kind = cfg.get("kind", "exosome")  # exosome | omv | engineered_ev | microvesicle
    curve = cfg.get("curve", -22.0)
    n_cargo = cfg.get("n_cargo", 4)

    # Interior vesicle lumen tint below curved bilayer
    lumen_d = f"M 18 56 Q 64 {kit.fmt(56 + curve)} 110 56 L 110 104 Q 64 112 18 104 Z"
    els.append(kit.path(lumen_d, fill=p["tint"], stroke="none"))

    # Use svg_kit.lipid_bilayer with receptor gap ranges for tetraspanin / surface markers
    els.extend(kit.lipid_bilayer(
        18.0, 110.0, 56.0, 7.5, p,
        curve=curve, head_r=2.1, pitch_factor=1.18, draw_tails=True,
        gap_ranges=[(38.0, 48.0), (80.0, 90.0)], max_heads_per_leaflet=14,
    ))

    # 4-pass tetraspanin loops (CD9/CD63/CD81) in the bilayer gaps
    for gx in (43.0, 85.0):
        gy = 56.0 + curve * 0.44
        # 4 transmembrane helices + large extracellular loop (LEL)
        tetra_d = (
            f"M {kit.fmt(gx - 4.5)} {kit.fmt(gy + 8)} L {kit.fmt(gx - 4.5)} {kit.fmt(gy - 8)} "
            f"Q {kit.fmt(gx - 2.5)} {kit.fmt(gy - 16)} {kit.fmt(gx - 1.0)} {kit.fmt(gy - 8)} "
            f"L {kit.fmt(gx - 1.0)} {kit.fmt(gy + 8)} "
            f"M {kit.fmt(gx + 1.5)} {kit.fmt(gy + 8)} L {kit.fmt(gx + 1.5)} {kit.fmt(gy - 8)} "
            f"Q {kit.fmt(gx + 4.5)} {kit.fmt(gy - 20)} {kit.fmt(gx + 5.0)} {kit.fmt(gy - 8)} "
            f"L {kit.fmt(gx + 5.0)} {kit.fmt(gy + 8)}"
        )
        els.append(kit.path(tetra_d, fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))

    if kind == "omv":
        # Outer bacterial LPS O-antigen wavy chains
        lps_cmds = [_wave_d(x, 38, x, 24, 1.8, 2.0, x * 0.2, 10) for x in (26, 60, 68, 100)]
        els.append(kit.path(" ".join(lps_cmds), fill="none", stroke=acc["stroke"], sw=1.2, role="detail"))
    elif kind == "engineered_ev":
        # Surface targeting ligand / Lamp2b fusion antibody at apex
        els.append(kit.path(_y_antibody_d(64, 38, -90, 1.05), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))

    # Internal EV cargo: miRNA strands + cytosolic protein complexes (TSG101 / Alix)
    els.append(kit.path(_wave_d(30, 82, 58, 82, 2.8, 2.0, 0.0, 14), fill="none", stroke=acc["stroke"], sw=1.3, role="detail"))
    els.append(kit.path(_wave_d(70, 88, 96, 86, 2.5, 2.0, 1.0, 14), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    cargo_pts = [(44, 96), (64, 78), (82, 98), (64, 96)][:n_cargo]
    for kx, ky in cargo_pts:
        els.append(kit.circle(kx, ky, 3.6, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


# ---------------------------------------------------------------------------
# Group D: Drug Delivery & Release Systems (Archetypes 28..33)
# ---------------------------------------------------------------------------

def render_28_osmotic_pump_implant(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Zero-order osmotic pump & subcutaneous depot implant cutaway."""
    els: List[str] = []
    kind = cfg.get("kind", "osmotic")  # osmotic | depot_rod | reservoir_disc
    piston_x = cfg.get("piston_x", 56.0)

    if kind == "depot_rod":
        # Subcutaneous biodegradable polymer rod implant with controlled diffusion halos
        els.append(kit.rect(20, 48, 88, 32, rx=16, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.rect(26, 54, 76, 20, rx=10, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Dispersed drug microcrystals
        for dx, dy in ((38, 64), (52, 60), (66, 66), (80, 62), (92, 64)):
            els.append(kit.circle(dx, dy, 3.0, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        # Diffusing drug efflux arrows top & bottom
        eff = []
        for x in (40, 64, 88):
            eff.append(f"M {x} 44 L {x} 30 {_arrow_head_d(x, 30, -90, 3.0)}")
            eff.append(f"M {x} 84 L {x} 98 {_arrow_head_d(x, 98, 90, 3.0)}")
        els.append(kit.path(" ".join(eff), fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))
    elif kind == "reservoir_disc":
        # Refillable subcutaneous port/disc implant
        els.append(kit.circle(64, 64, 40, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.circle(64, 64, 28, fill=WHITE, stroke=p["shade"], sw=1.2, role="detail"))
        els.append(kit.circle(64, 64, 16, fill=acc["tint"], stroke=acc["stroke"], sw=1.3, role="contour"))
        # Micro-orifices around rim
        for a_deg in (0, 60, 120, 180, 240, 300):
            a = math.radians(a_deg)
            els.append(kit.circle(64 + 34 * math.cos(a), 64 + 34 * math.sin(a), 2.5, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    else:
        # Classic cylindrical osmotic pump cutaway (semipermeable wall + osmotic push + piston + drug + orifice)
        els.append(kit.rect(18, 38, 76, 52, rx=24, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Osmotic push chamber (left)
        els.append(kit.rect(24, 44, piston_x - 24, 40, rx=14, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Impermeable sliding piston barrier
        els.append(kit.rect(piston_x, 43, 6, 42, rx=2, fill=PAL["lab_graphite"]["shade"], stroke=PAL["lab_graphite"]["stroke"], sw=1.2, role="contour"))
        # Drug reservoir (right)
        els.append(kit.rect(piston_x + 6, 44, 88 - (piston_x + 6), 40, rx=10, fill=acc["tint"], stroke=acc["stroke"], sw=1.1, role="detail"))
        # Laser-drilled delivery orifice & steady zero-order efflux droplets
        els.append(kit.rect(90, 61, 8, 6, rx=2, fill=WHITE, stroke=p["stroke"], sw=1.1, role="detail"))
        for dx in (102, 108):
            els.append(kit.circle(dx, 64, 2.4, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        # Water influx arrows across semipermeable membrane on left
        win_d = (
            f"M 34 26 L 34 36 {_arrow_head_d(34, 36, 90, 2.8)} "
            f"M 34 102 L 34 92 {_arrow_head_d(34, 92, -90, 2.8)}"
        )
        els.append(kit.path(win_d, fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    return els


def render_29_release_kinetics_curve(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Drug release kinetics plot: burst, zero-order, Higuchi, pulsatile, biphasic, or sigmoidal."""
    els: List[str] = []
    profile = cfg.get("profile", "zero_order")  # zero_order | burst | higuchi | pulsatile | biphasic | sigmoidal
    show_window = cfg.get("show_window", True)
    compare = cfg.get("compare", False)

    x0, y0, x1, y1 = 22.0, 102.0, 108.0, 22.0
    # Background chart frame
    els.append(kit.rect(x0, y1, x1 - x0, y0 - y1, rx=4, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))

    # Therapeutic window horizontal band
    if show_window:
        els.append(kit.rect(x0 + 1, 44, x1 - x0 - 2, 26, fill=p["tint"], stroke="none"))
        els.append(kit.line(x0 + 1, 44, x1 - 1, 44, stroke=p["base"], sw=0.9, role="detail", dash="3 2"))
        els.append(kit.line(x0 + 1, 70, x1 - 1, 70, stroke=p["base"], sw=0.9, role="detail", dash="3 2"))

    # Clean axes + subtle grid ticks
    axes_d = f"M {x0} {y1 - 2} L {x0} {y0} L {x1 + 2} {y0}"
    els.append(kit.path(axes_d, fill="none", stroke=PAL["lab_graphite"]["stroke"], sw=1.45, role="contour"))
    for tx in (44, 66, 88):
        els.append(kit.line(tx, y0, tx, y0 + 3.5, stroke=PAL["lab_graphite"]["stroke"], sw=1.0, role="detail"))

    def curve_pts(kind: str) -> List[Tuple[float, float]]:
        pts = []
        for i in range(21):
            u = i / 20.0
            if kind == "zero_order":
                f = u * 0.88
            elif kind == "burst":
                f = 1.0 - math.exp(-6.0 * u)
            elif kind == "higuchi":
                f = math.sqrt(u) * 0.92
            elif kind == "pulsatile":
                f = 0.25 * (1.0 / (1.0 + math.exp(-25 * (u - 0.22))) +
                            1.0 / (1.0 + math.exp(-25 * (u - 0.52))) +
                            1.0 / (1.0 + math.exp(-25 * (u - 0.80)))) + 0.08 * u
            elif kind == "biphasic":
                f = 0.45 * (1.0 - math.exp(-9.0 * u)) + 0.48 * u
            else:  # sigmoidal delayed
                f = 0.92 / (1.0 + math.exp(-10.0 * (u - 0.52)))
            pts.append((x0 + 2 + u * (x1 - x0 - 6), y0 - 2 - f * (y0 - y1 - 8)))
        return pts

    pts_main = curve_pts(profile)
    els.append(kit.polyline(pts_main, fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    for idx in (4, 10, 16, 20):
        els.append(kit.circle(pts_main[idx][0], pts_main[idx][1], 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    if compare:
        alt = "burst" if profile != "burst" else "zero_order"
        pts_alt = curve_pts(alt)
        els.append(kit.polyline(pts_alt, fill="none", stroke=acc["stroke"], sw=1.3, role="detail", dash="4 2"))
    return els


def render_30_microneedle_array(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Transdermal microneedle patch array: solid, coated, dissolving tip, hollow, or swellable hydrogel."""
    els: List[str] = []
    kind = cfg.get("kind", "dissolving")  # solid | coated | dissolving | hollow | hydrogel
    n_needles = cfg.get("n_needles", 4)
    skin_layers = cfg.get("skin_layers", True)

    # Skin layers below (stratum corneum + viable epidermis/dermis)
    if skin_layers:
        els.append(kit.rect(18, 66, 92, 42, rx=6, fill=TISSUE_BG, stroke=TISSUE_BORDER, sw=1.25, role="contour"))
        els.append(kit.rect(18, 66, 92, 10, rx=3, fill=TISSUE_BORDER, stroke="none"))

    # Backing patch plate + micro-reservoir alignment marks
    els.append(kit.rect(20, 22, 88, 16, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    for bx in (30, 52, 76, 98):
        els.append(kit.circle(bx, 30, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))

    xs = [32.0 + i * (64.0 / max(1, n_needles - 1)) for i in range(n_needles)]
    for x in xs:
        if kind == "hydrogel":
            # Swollen bulb-tipped hydrogel microneedle
            d = f"M {kit.fmt(x - 6.5)} 38 L {kit.fmt(x - 4.0)} 74 Q {kit.fmt(x)} 92 {kit.fmt(x + 4.0)} 74 L {kit.fmt(x + 6.5)} 38 Z"
            els.append(kit.path(d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(kit.circle(x, 78, 3.2, fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
        else:
            # Conical / pyramidal needle penetrating dermis
            pts = [(x - 6.5, 38), (x + 6.5, 38), (x, 86)]
            els.append(kit.polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
            if kind == "dissolving":
                # Dissolving drug-loaded tip (lower half)
                tip_pts = [(x - 3.3, 62), (x + 3.3, 62), (x, 86)]
                els.append(kit.polygon(tip_pts, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
                els.append(kit.circle(x, 93, 2.2, fill=acc["base"], stroke="none"))
            elif kind == "coated":
                els.append(kit.path(f"M {kit.fmt(x - 5.5)} 50 L {kit.fmt(x)} 86 L {kit.fmt(x + 5.5)} 50", fill="none", stroke=acc["stroke"], sw=1.6, role="detail"))
            elif kind == "hollow":
                # Central microfluidic bore channel + droplet
                els.append(kit.line(x, 38, x, 82, stroke=WHITE, sw=1.7, role="detail"))
                els.append(kit.line(x, 38, x, 82, stroke=acc["stroke"], sw=0.9, role="detail"))
                els.append(kit.circle(x, 92, 2.5, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    return els


def render_31_antibody_targeted_np(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Antibody/ligand-conjugated targeting nanoparticle docking onto cell-surface receptors."""
    els: List[str] = []
    ligand = cfg.get("ligand", "antibody")  # antibody | aptamer | folate | peptide
    n_lig = cfg.get("n_lig", 5)

    # Target cell membrane arc at bottom
    els.append(kit.path("M 16 106 Q 64 84 112 106 L 112 112 L 16 112 Z", fill=TISSUE_BG, stroke=TISSUE_BORDER, sw=1.3, role="contour"))
    els.append(kit.path("M 16 104 Q 64 82 112 104", fill="none", stroke=p["shade"], sw=1.4, role="contour"))

    # Surface receptors (V/cup receptors) on target cell membrane
    for rx, ry in ((46, 94), (64, 91), (82, 94)):
        els.append(kit.path(f"M {rx} {ry + 6} L {rx} {ry} M {rx - 4.5} {ry - 4} Q {rx} {ry + 2} {rx + 4.5} {ry - 4}", fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))

    # Nanocarrier sphere hovering and engaging receptors
    cx, cy, R = 64.0, 52.0, 21.0
    els.append(kit.circle(cx, cy, R, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.circle(cx, cy, R - 7, fill=p["base"], stroke=p["shade"], sw=1.0, role="detail"))
    for kx, ky in ((58, 47), (69, 48), (64, 56)):
        els.append(kit.circle(kx, ky, 2.6, fill=WHITE, stroke="none"))

    # Targeting ligands radially arrayed around NP (including downward docking ones)
    angles = [90, 55, 125, -30, -150, -90][:n_lig]
    for deg in angles:
        a = math.radians(deg)
        sx, sy = cx + R * math.cos(a), cy + R * math.sin(a)
        if ligand == "antibody":
            els.append(kit.path(_y_antibody_d(sx, sy, deg, 1.05), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
        elif ligand == "aptamer":
            ex, ey = cx + (R + 12) * math.cos(a), cy + (R + 12) * math.sin(a)
            els.append(kit.path(_wave_d(sx, sy, ex, ey, 2.4, 1.5, deg, 12), fill="none", stroke=acc["stroke"], sw=1.3, role="contour"))
            els.append(kit.circle(ex, ey, 2.4, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        else:
            ex, ey = cx + (R + 10) * math.cos(a), cy + (R + 10) * math.sin(a)
            els.append(kit.line(sx, sy, ex, ey, stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(kit.polygon(_hex_pts(ex, ey, 3.6, deg), fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def render_32_endosomal_escape(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Endosomal escape: proton-sponge osmotic rupture, membrane fusion, or pore-forming escape."""
    els: List[str] = []
    mech = cfg.get("mech", "proton_sponge")  # proton_sponge | fusion | pore_escape

    cx, cy = 54.0, 64.0
    # Ruptured / open endosome vesicle (C-shaped double membrane on left/top/bottom, open on right)
    outer_d = "M 80 42 A 34 34 0 1 0 80 86"
    inner_d = "M 76 46 A 28 28 0 1 0 76 82"
    els.append(kit.path(outer_d, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.path(inner_d, fill=WHITE, stroke=p["shade"], sw=1.2, role="detail"))

    if mech == "proton_sponge":
        # Swelling osmotic pressure arrows + H+/Cl- ions inside endosome
        for a_deg in (135, 180, 225):
            a = math.radians(a_deg)
            x1, y1 = cx + 12 * math.cos(a), cy + 12 * math.sin(a)
            x2, y2 = cx + 24 * math.cos(a), cy + 24 * math.sin(a)
            els.append(kit.path(f"M {kit.fmt(x1)} {kit.fmt(y1)} L {kit.fmt(x2)} {kit.fmt(y2)} {_arrow_head_d(x2, y2, a_deg, 2.8)}", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        # Cationic polymer/LNP inside
        els.append(kit.circle(52, 64, 9, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    elif mech == "fusion":
        # Lipid nanoparticle fusing with endosomal wall (inverted hexagonal HII phase)
        els.append(kit.circle(64, 52, 10, fill=acc["tint"], stroke=acc["stroke"], sw=1.3, role="contour"))
        els.append(kit.circle(64, 76, 10, fill=acc["tint"], stroke=acc["stroke"], sw=1.3, role="contour"))
    else:
        # Pore-forming peptides lining the rupture rim
        for py in (44, 52, 76, 84):
            els.append(kit.rect(74, py - 2, 10, 4, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))

    # Escaping mRNA / siRNA / therapeutic cargo exiting right into cytosol
    els.append(kit.path(_wave_d(68, 60, 106, 48, 3.0, 2.0, 0.0, 16), fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))
    els.append(kit.path(_wave_d(70, 68, 106, 80, 3.0, 2.0, 1.2, 16), fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))
    els.append(kit.path(f"M 76 64 L 106 64 {_arrow_head_d(106, 64, 0, 3.6)}", fill="none", stroke=acc["stroke"], sw=1.3, role="detail"))
    for ex, ey in ((96, 44), (104, 56), (98, 86)):
        els.append(kit.circle(ex, ey, 3.0, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def render_33_epr_stimuli_release(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """EPR tumor extravasation through leaky endothelium OR stimuli-triggered (NIR/US/magnetic) release."""
    els: List[str] = []
    mode = cfg.get("mode", "epr")  # epr | nir_laser | ultrasound | magnetic_amf

    if mode == "epr":
        # Upper blood vessel lumen with leaky fenestrated endothelial cells
        els.append(kit.rect(18, 22, 92, 26, rx=4, fill=PAL["terracotta"]["tint"], stroke="none"))
        els.append(kit.line(18, 22, 110, 22, stroke=PAL["terracotta"]["stroke"], sw=1.4, role="contour"))
        # Fenestrated endothelial cells along bottom vessel wall (leaving gaps!)
        for ex in (20, 50, 86):
            els.append(kit.rect(ex, 46, 20, 8, rx=4, fill=PAL["terracotta"]["base"], stroke=PAL["terracotta"]["stroke"], sw=1.15, role="contour"))
        # Tumor interstitium & tumor cells below
        els.append(kit.rect(18, 56, 92, 52, rx=8, fill=TISSUE_BG, stroke=TISSUE_BORDER, sw=1.2, role="detail"))
        for tx, ty in ((34, 92), (64, 94), (92, 90)):
            els.append(kit.ellipse(tx, ty, 11, 8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(kit.circle(tx, ty, 3.2, fill=p["shade"], stroke="none"))
        # Nanoparticles flowing in vessel and extravasating through endothelial gaps
        for nx, ny in ((30, 34), (62, 34), (44, 58), (78, 60), (50, 74), (76, 76)):
            els.append(kit.circle(nx, ny, 3.8, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        els.append(kit.path(f"M 44 42 L 44 68 {_arrow_head_d(44, 68, 90, 3.0)} M 78 42 L 78 68 {_arrow_head_d(78, 68, 90, 3.0)}", fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))
    else:
        # Stimuli-triggered nanocarrier payload release
        cx, cy = 64.0, 72.0
        if mode == "nir_laser":
            els.append(kit.rect(52, 16, 24, 9, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.3, role="contour"))
            els.append(kit.polygon([(58, 25), (70, 25), (78, 56), (50, 56)], fill=acc["tint"], stroke="none"))
            els.append(kit.path(_wave_d(64, 26, 64, 52, 2.2, 2.5, 0.0, 14), fill="none", stroke=acc["stroke"], sw=1.35, role="detail"))
        elif mode == "ultrasound":
            # Focused acoustic transducer arcs at top
            els.append(kit.path("M 42 20 Q 64 30 86 20", fill="none", stroke=acc["stroke"], sw=1.5, role="contour"))
            els.append(kit.path("M 46 28 Q 64 37 82 28 M 50 36 Q 64 44 78 36 M 54 44 Q 64 50 74 44", fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))
        else:  # magnetic_amf
            # Alternating magnetic field coil loops around carrier
            els.append(kit.path("M 26 24 C 18 32 18 46 26 54 M 102 24 C 110 32 110 46 102 54", fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
            els.append(kit.path("M 34 26 Q 64 16 94 26 M 34 38 Q 64 28 94 38", fill="none", stroke=acc["shade"], sw=1.15, role="detail", dash="3 2"))

        # Bursting nanocarrier releasing cargo
        els.append(kit.path("M 48 64 A 18 18 0 1 0 80 64", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.path("M 50 60 L 42 54 M 78 60 L 86 54", fill="none", stroke=p["stroke"], sw=1.3, role="detail"))
        # Bursting payload particles + radial release vectors
        for px, py, deg in ((36, 72, 180), (92, 72, 0), (42, 96, 135), (86, 96, 45), (64, 102, 90)):
            els.append(kit.circle(px, py, 3.6, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        els.append(kit.circle(cx, cy + 4, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    return els


# ---------------------------------------------------------------------------
# Group E: Bioelectronics & Wearables (Archetypes 34..38)
# ---------------------------------------------------------------------------

def render_34_epidermal_serpentine_sensor(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Flexible serpentine epidermal ECG/EMG/sweat wearable sensor on elastomeric substrate."""
    els: List[str] = []
    layout = cfg.get("layout", "island_bridge")  # island_bridge | nfc_coil | sweat_patch
    serpentine_loops = cfg.get("loops", 3)

    # Elastomeric skin-conformal patch substrate
    els.append(kit.rect(18, 26, 92, 76, rx=16, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    if layout == "nfc_coil":
        # Concentric rectangular spiral NFC/RF antenna + central sensor IC + corner pads
        coil_d = (
            "M 26 36 H 102 V 92 H 26 V 44 H 94 V 84 H 34 V 52 H 86 V 76 H 42"
        )
        els.append(kit.path(coil_d, fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))
        els.append(kit.rect(54, 56, 20, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(kit.circle(64, 64, 3.5, fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
        for px, py in ((26, 36), (102, 36), (26, 92), (102, 92), (42, 76)):
            els.append(kit.circle(px, py, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    elif layout == "sweat_patch":
        # Microfluidic colorimetric/electrochemical sweat spiral collector + working electrodes
        els.append(kit.circle(46, 64, 18, fill=WHITE, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(kit.path("M 46 64 C 46 56 56 56 56 64 C 56 76 34 76 34 64 C 34 50 58 48 60 64", fill="none", stroke=p["base"], sw=1.35, role="detail"))
        # 3 electrochemical pads on right (WE, RE, CE)
        for idx, py in enumerate((46, 64, 82)):
            els.append(kit.circle(88, py, 6.0, fill=acc["base"] if idx == 1 else p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            els.append(kit.line(64, 64, 82, py, stroke=acc["stroke"], sw=1.1, role="detail"))
    else:
        # Classic island-bridge serpentine stretchable epidermal electronics
        pads = [(34, 44), (94, 44), (34, 84), (94, 84), (64, 64)]
        # Serpentine meander interconnects between pads
        serp_cmds = [
            _wave_d(40, 44, 88, 44, 4.2, serpentine_loops, 0.0, 24),
            _wave_d(40, 84, 88, 84, 4.2, serpentine_loops, math.pi, 24),
            _wave_d(34, 50, 34, 78, 3.6, 2.0, 0.0, 18),
            _wave_d(94, 50, 94, 78, 3.6, 2.0, math.pi, 18),
            _wave_d(40, 48, 58, 60, 2.4, 1.5, 0.0, 12),
            _wave_d(88, 80, 70, 68, 2.4, 1.5, 0.0, 12),
        ]
        els.append(kit.path(" ".join(serp_cmds), fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
        for idx, (px, py) in enumerate(pads):
            r = 8.5 if idx == 4 else 6.5
            els.append(kit.circle(px, py, r, fill=p["base"] if idx < 4 else acc["base"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(kit.circle(px, py, r * 0.42, fill=WHITE, stroke="none"))
    return els


def render_35_neural_probe_interface(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Neural bioelectronic interface: multi-site shank probe, Utah array, or mesh neural lace."""
    els: List[str] = []
    kind = cfg.get("kind", "shank")  # shank | utah_array | neural_lace | ecog_grid
    n_sites = cfg.get("n_sites", 6)

    if kind == "utah_array":
        # 3D Utah microelectrode silicon needle array
        els.append(kit.polygon([(22, 34), (64, 22), (106, 34), (64, 46)], fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.polygon([(22, 34), (64, 46), (64, 54), (22, 42)], fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.polygon([(64, 46), (106, 34), (106, 42), (64, 54)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Downward tapered microelectrode needles
        needles = [(34, 44, 88), (48, 49, 96), (64, 54, 106), (80, 49, 96), (94, 44, 88)]
        for nx, ytop, ybot in needles:
            els.append(kit.polygon([(nx - 3.2, ytop), (nx + 3.2, ytop), (nx, ybot)], fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(kit.circle(nx, ybot - 2.5, 2.0, fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail"))
    elif kind == "neural_lace":
        # Ultra-flexible injectable open-mesh neural lace
        els.append(kit.ellipse(64, 66, 44, 34, fill=TISSUE_BG, stroke=TISSUE_BORDER, sw=1.2, role="detail"))
        mesh_cmds = []
        for i in range(4):
            y = 42 + i * 16
            mesh_cmds.append(_wave_d(26, y, 102, y, 4.0, 3.0, i * 1.1, 20))
        for j in range(4):
            x = 36 + j * 18
            mesh_cmds.append(_wave_d(x, 36, x, 96, 3.5, 2.5, j * 0.9, 18))
        els.append(kit.path(" ".join(mesh_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        for px, py in ((45, 50), (64, 58), (82, 50), (54, 74), (74, 74), (64, 42)):
            els.append(kit.circle(px, py, 3.2, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
    elif kind == "ecog_grid":
        # Subdural ECoG flexible electrode grid
        els.append(kit.rect(22, 22, 84, 72, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.rect(52, 94, 24, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        for r in range(3):
            for c in range(4):
                ex = 34 + c * 20
                ey = 36 + r * 22
                els.append(kit.circle(ex, ey, 4.5, fill=acc["base"], stroke=acc["stroke"], sw=1.05, role="detail"))
    else:
        # Tapered multi-site silicon/polyimide neural shank probe
        els.append(kit.rect(42, 18, 44, 18, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.line(50, 27, 78, 27, stroke=p["tint"], sw=1.2, role="detail"))
        # Tapered shank body
        shank_pts = [(54, 36), (74, 36), (68, 98), (64, 110), (60, 98)]
        els.append(kit.polygon(shank_pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Recording microelectrode pads down the shank
        for i in range(n_sites):
            y = 44 + i * (52.0 / max(1, n_sites - 1))
            dx = -3.0 if i % 2 == 0 else 3.0
            els.append(kit.rect(64 + dx - 2.2, y - 2.2, 4.4, 4.4, rx=1.0, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
        # Neural spike waveform alongside shank
        spike_d = "M 82 64 L 88 64 L 91 52 L 95 76 L 98 60 L 101 64 L 108 64"
        els.append(kit.path(spike_d, fill="none", stroke=acc["stroke"], sw=1.35, role="detail"))
    return els


def render_36_oect_biosensor(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Organic electrochemical transistor (OECT) / bio-FET cross-section with electrolyte & gate."""
    els: List[str] = []
    gate_style = cfg.get("gate_style", "top")  # top | planar | aptamer_gate
    ions = cfg.get("ions", 4)

    # Insulating substrate base
    els.append(kit.rect(18, 92, 92, 14, rx=3, fill=PAL["lab_graphite"]["tint"], stroke=PAL["lab_graphite"]["stroke"], sw=1.35, role="contour"))
    # Source (left) & Drain (right) gold contacts
    els.append(kit.rect(20, 76, 22, 16, rx=2, fill=PAL["muted_ochre"]["base"], stroke=PAL["muted_ochre"]["stroke"], sw=1.3, role="contour"))
    els.append(kit.rect(86, 76, 22, 16, rx=2, fill=PAL["muted_ochre"]["base"], stroke=PAL["muted_ochre"]["stroke"], sw=1.3, role="contour"))
    # Organic mixed ionic-electronic conductor channel (PEDOT:PSS)
    els.append(kit.rect(42, 80, 44, 12, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))

    # Electrolyte droplet spanning channel
    drop_d = "M 34 76 Q 34 38 64 38 Q 94 38 94 76 Z"
    els.append(kit.path(drop_d, fill=p["tint"], stroke=p["shade"], sw=1.2, role="detail"))

    # Gate electrode immersed in electrolyte
    if gate_style == "planar":
        els.append(kit.rect(50, 22, 28, 12, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(kit.line(64, 34, 64, 48, stroke=acc["stroke"], sw=1.4, role="contour"))
    else:
        els.append(kit.rect(58, 18, 12, 34, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.4, role="contour"))
        if gate_style == "aptamer_gate":
            for gx in (60, 64, 68):
                els.append(kit.path(_y_antibody_d(gx, 52, 90, 0.7), fill="none", stroke=acc["stroke"], sw=1.1, role="detail"))

    # Migrating cations/anions penetrating PEDOT:PSS channel
    ion_pts = [(50, 64), (64, 66), (78, 64), (58, 74), (72, 74)][:ions]
    for ix, iy in ion_pts:
        els.append(kit.circle(ix, iy, 2.8, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    els.append(kit.path(f"M 64 56 L 64 78 {_arrow_head_d(64, 78, 90, 2.8)}", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_37_closed_loop_patch(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Closed-loop CGM-insulin patch OR bioresorbable transient electronics dissolving in biofluid."""
    els: List[str] = []
    mode = cfg.get("mode", "closed_loop")  # closed_loop | transient

    if mode == "transient":
        # Bioresorbable transient Mg/Si circuit fragmenting/dissolving into biofluid
        els.append(kit.rect(20, 24, 68, 62, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Intact metallic trace on left transitioning to fragmented dissolving pieces on right
        els.append(kit.path("M 28 38 H 56 V 54 H 34 V 70 H 60", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.rect(38, 46, 12, 12, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Dissolving fragments & Mg2+/Si(OH)4 ions drifting right/down
        for fx, fy, w in ((74, 38, 8), (82, 54, 7), (76, 72, 9), (94, 46, 5), (96, 68, 6)):
            els.append(kit.rect(fx, fy, w, 4.5, rx=1.5, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        for dx, dy in ((98, 84), (104, 58), (86, 94), (106, 78), (70, 96)):
            els.append(kit.circle(dx, dy, 2.6, fill=acc["tint"], stroke=acc["stroke"], sw=0.95, role="detail"))
        els.append(kit.path(f"M 64 60 L 92 84 {_arrow_head_d(92, 84, 40, 3.2)}", fill="none", stroke=acc["stroke"], sw=1.15, role="detail", dash="3 2"))
    else:
        # Closed-loop CGM sensor + controller IC + insulin delivery actuator on skin
        els.append(kit.rect(18, 78, 92, 26, rx=5, fill=TISSUE_BG, stroke=TISSUE_BORDER, sw=1.25, role="contour"))
        # Wearable patch housing
        els.append(kit.rect(22, 32, 84, 46, rx=12, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Left: glucose sensing unit + interstitial sensor filament
        els.append(kit.rect(30, 42, 22, 22, rx=4, fill=WHITE, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(kit.path("M 34 55 L 38 55 L 41 47 L 45 58 L 49 52", fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(kit.line(41, 78, 41, 98, stroke=p["stroke"], sw=1.45, role="contour"))
        # Right: insulin micro-reservoir + delivery cannula
        els.append(kit.rect(76, 42, 22, 22, rx=4, fill=acc["tint"], stroke=acc["stroke"], sw=1.25, role="contour"))
        els.append(kit.rect(79, 52, 16, 10, rx=2, fill=acc["base"], stroke="none"))
        els.append(kit.line(87, 78, 87, 98, stroke=acc["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(87, 101, 2.4, fill=acc["base"], stroke="none"))
        # Closed-loop feedback arrows between sensor & pump
        els.append(kit.path(f"M 54 47 L 74 47 {_arrow_head_d(74, 47, 0, 3.0)} M 74 59 L 54 59 {_arrow_head_d(54, 59, 180, 3.0)}", fill="none", stroke=acc["stroke"], sw=1.25, role="detail"))
    return els


def render_38_piezo_optogenetic_implant(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Piezoelectric nanogenerator (PENG/TENG) OR wireless optogenetic micro-LED neural implant."""
    els: List[str] = []
    mode = cfg.get("mode", "optogenetic")  # optogenetic | piezo

    if mode == "piezo":
        # Curved flexible piezoelectric multilayer film with internal dipoles + stress arrows
        top_d = "M 22 52 Q 64 34 106 52 L 106 62 Q 64 44 22 62 Z"
        mid_d = "M 22 62 Q 64 44 106 62 L 106 76 Q 64 58 22 76 Z"
        bot_d = "M 22 76 Q 64 58 106 76 L 106 86 Q 64 68 22 86 Z"
        els.append(kit.path(top_d, fill=PAL["muted_ochre"]["base"], stroke=PAL["muted_ochre"]["stroke"], sw=1.3, role="contour"))
        els.append(kit.path(mid_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path(bot_d, fill=PAL["muted_ochre"]["base"], stroke=PAL["muted_ochre"]["stroke"], sw=1.3, role="contour"))
        # Internal dipole arrows
        for x, y in ((42, 65), (64, 58), (86, 65)):
            els.append(kit.path(f"M {x} {y + 5} L {x} {y - 5} {_arrow_head_d(x, y - 5, -90, 2.5)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        # Bending force arrows top & electric output bolt/leads
        els.append(kit.path(f"M 64 20 L 64 34 {_arrow_head_d(64, 34, 90, 3.2)}", fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
        els.append(kit.path("M 64 94 L 58 102 L 66 102 L 60 110", fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))
    else:
        # Wireless optogenetic micro-LED neural implant (RF coil + flexible shank + light cone)
        # Top subdermal RF power-harvesting coil
        els.append(kit.ellipse(64, 28, 30, 10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.ellipse(64, 28, 22, 6.5, fill="none", stroke=PAL["muted_ochre"]["stroke"], sw=1.25, role="detail"))
        els.append(kit.rect(58, 24, 12, 8, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Flexible polyimide optical shank descending into neural tissue
        els.append(kit.rect(60, 38, 8, 52, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Micro-LED emitter at tip + blue/amber illumination cone
        els.append(kit.rect(59, 82, 10, 6, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=1.2, role="contour"))
        els.append(kit.polygon([(60, 88), (68, 88), (94, 108), (34, 108)], fill=acc["tint"], stroke="none"))
        els.append(kit.path("M 60 88 L 38 106 M 64 88 L 64 108 M 68 88 L 90 106", fill="none", stroke=acc["stroke"], sw=1.1, role="detail", dash="3 2"))
        # Illuminated ChR2 neuron soma in light cone
        els.append(kit.circle(64, 102, 4.2, fill=acc["base"], stroke=acc["stroke"], sw=1.05, role="detail"))
    return els


# ---------------------------------------------------------------------------
# Group F: Microfluidics & Bioprinting (Archetypes 39..43)
# ---------------------------------------------------------------------------

def render_39_microfluidic_droplet_valve(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """T-junction / flow-focusing droplet generator OR Quake pneumatic microvalve."""
    els: List[str] = []
    mode = cfg.get("mode", "flow_focusing")  # flow_focusing | t_junction | quake_valve

    els.append(kit.rect(18, 18, 92, 92, rx=10, fill=WHITE, stroke=p["stroke"], sw=1.4, role="contour"))

    if mode == "quake_valve":
        # Horizontal flow channel + orthogonal vertical pneumatic control channel + deflected membrane
        els.append(kit.rect(20, 56, 88, 16, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.rect(54, 20, 20, 88, fill=acc["tint"], stroke=acc["stroke"], sw=1.35, role="contour"))
        # Deflected elastomeric valve membrane at intersection
        els.append(kit.rect(54, 56, 20, 16, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(64, 64, 4.5, fill=WHITE, stroke=acc["stroke"], sw=1.0, role="detail"))
        # Flow & pressure arrows + inlet/outlet microfluidic ports
        els.append(kit.path(f"M 26 64 L 46 64 {_arrow_head_d(46, 64, 0, 3.0)} M 64 26 L 64 46 {_arrow_head_d(64, 46, 90, 3.0)}", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        for px, py in ((24, 64), (104, 64), (64, 24), (64, 104)):
            els.append(kit.circle(px, py, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "t_junction":
        # T-junction microchannel pinching off droplets
        els.append(kit.path("M 20 56 H 46 V 20 H 62 V 56 H 108 V 74 H 20 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Dispersed phase neck pinching off at junction
        els.append(kit.path("M 50 22 V 58 Q 54 66 64 65 Q 58 62 58 56 V 22 Z", fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
        # Monodisperse emulsion droplets downstream
        for dx in (74, 88, 101):
            els.append(kit.circle(dx, 65, 4.6 if dx < 98 else 3.8, fill=acc["base"], stroke=acc["stroke"], sw=1.05, role="detail"))
        els.append(kit.path(f"M 26 65 L 40 65 {_arrow_head_d(40, 65, 0, 3.0)}", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        for px, py in ((24, 65), (54, 24), (104, 65)):
            els.append(kit.circle(px, py, 2.6, fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Cross flow-focusing droplet generator
        ch_d = "M 20 56 H 44 V 20 H 60 V 56 H 108 V 72 H 60 V 108 H 44 V 72 H 20 Z"
        els.append(kit.path(ch_d, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Central dispersed stream pinching into monodisperse droplets
        els.append(kit.path("M 22 61 H 48 Q 56 61 56 64 Q 56 67 48 67 H 22 Z", fill=acc["base"], stroke=acc["stroke"], sw=1.1, role="detail"))
        for dx in (68, 82, 96):
            els.append(kit.circle(dx, 64, 4.6, fill=acc["base"], stroke=acc["stroke"], sw=1.05, role="detail"))
        # Sheath flow arrows top & bottom + inlet ports
        els.append(kit.path(f"M 52 26 L 52 44 {_arrow_head_d(52, 44, 90, 2.8)} M 52 102 L 52 84 {_arrow_head_d(52, 84, -90, 2.8)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        for px, py in ((24, 64), (52, 24), (52, 104)):
            els.append(kit.circle(px, py, 2.6, fill=WHITE, stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_40_microfluidic_mixer_sorter(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Herringbone micromixer, inertial spiral cell sorter, or DLD tilted micropillar array."""
    els: List[str] = []
    mode = cfg.get("mode", "herringbone")  # herringbone | spiral_sorter | dld_pillars

    if mode == "spiral_sorter":
        # Archimedes inertial spiral microchannel separating large vs small cells
        els.append(kit.rect(18, 18, 92, 92, rx=10, fill=WHITE, stroke=p["shade"], sw=1.15, role="detail"))
        spiral_pts = []
        for i in range(46):
            t = i / 45.0
            a = 2.0 * math.pi * 1.85 * t
            r = 8.0 + 32.0 * t
            spiral_pts.append((64.0 + r * math.cos(a), 64.0 + r * math.sin(a)))
        els.append(kit.polyline(spiral_pts, fill="none", stroke=p["tint"], sw=1.8, role="detail"))
        els.append(kit.polyline(spiral_pts, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Inlet at center, bifurcated outlets at outer end
        els.append(kit.circle(64, 64, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Large & small sorted cells along outer/inner equilibrium streams
        for idx in (22, 32, 40):
            sx, sy = spiral_pts[idx]
            els.append(kit.circle(sx, sy, 3.2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
        for idx in (18, 28, 38):
            sx, sy = spiral_pts[idx]
            els.append(kit.circle(sx - 3.5, sy - 3.5, 2.0, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    elif mode == "dld_pillars":
        # Deterministic lateral displacement (DLD) tilted micropillar array
        els.append(kit.rect(18, 22, 92, 84, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        pillars = []
        for col in range(5):
            for row in range(4):
                px = 30.0 + col * 17.0
                py = 33.0 + row * 19.0 + col * 2.2
                if py <= 98.0:
                    pillars.append((px, py))
        els.append(kit.path(_batched_circles_path(pillars, 3.8), fill=WHITE, stroke=p["stroke"], sw=1.15, role="detail"))
        # Small cell zigzagging straight; large cell bumped laterally along pillar tilt
        els.append(kit.path(f"M 22 44 L 104 44 {_arrow_head_d(104, 44, 0, 2.8)}", fill="none", stroke=p["shade"], sw=1.1, role="detail", dash="3 2"))
        els.append(kit.path(f"M 22 60 L 104 82 {_arrow_head_d(104, 82, 15, 3.0)}", fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(92, 79, 4.2, fill=acc["base"], stroke=acc["stroke"], sw=1.0, role="detail"))
        els.append(kit.circle(92, 44, 2.4, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        for cx, cy in ((34, 64), (56, 69), (74, 74)):
            els.append(kit.circle(cx, cy, 2.6, fill=acc["tint"], stroke=acc["stroke"], sw=0.85, role="detail"))
    else:
        # Staggered herringbone micromixer channel with asymmetric chevron grooves
        els.append(kit.rect(18, 36, 92, 56, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        for i in range(6):
            x = 26.0 + i * 13.5
            apex_y = 54.0 if i % 2 == 0 else 74.0
            els.append(kit.path(f"M {kit.fmt(x)} 40 L {kit.fmt(x + 7)} {kit.fmt(apex_y)} L {kit.fmt(x)} 88", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        # Two laminar streams swirling together into mixed stream
        els.append(kit.path(_wave_d(22, 52, 106, 62, 4.0, 2.5, 0.0, 20), fill="none", stroke=acc["stroke"], sw=1.35, role="detail"))
        els.append(kit.path(_wave_d(22, 76, 106, 66, 4.0, 2.5, math.pi, 20), fill="none", stroke=p["base"], sw=1.35, role="detail"))
    return els


def render_41_organ_on_chip(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Dual-channel organ-on-chip cross-section with porous stretchable membrane & vacuum chambers."""
    els: List[str] = []
    vacuum = cfg.get("vacuum", True)
    n_cells = cfg.get("n_cells", 4)
    organ = cfg.get("organ", "lung")  # lung | gut | bbb | liver

    # Outer PDMS microfluidic chip body
    els.append(kit.rect(18, 22, 92, 84, rx=8, fill=PAL["lab_graphite"]["tint"], stroke=PAL["lab_graphite"]["stroke"], sw=1.45, role="contour"))

    # Flanking vacuum stretch chambers (left & right)
    if vacuum:
        els.append(kit.rect(22, 34, 12, 60, rx=4, fill=WHITE, stroke=PAL["lab_graphite"]["stroke"], sw=1.15, role="detail"))
        els.append(kit.rect(94, 34, 12, 60, rx=4, fill=WHITE, stroke=PAL["lab_graphite"]["stroke"], sw=1.15, role="detail"))
        els.append(kit.path(f"M 31 64 L 24 64 {_arrow_head_d(24, 64, 180, 2.5)} M 97 64 L 104 64 {_arrow_head_d(104, 64, 0, 2.5)}", fill="none", stroke=PAL["lab_graphite"]["stroke"], sw=1.0, role="detail"))

    # Upper epithelial channel & lower vascular endothelial channel
    cx0, cw = (38, 52) if vacuum else (26, 76)
    els.append(kit.rect(cx0, 30, cw, 31, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.rect(cx0, 67, cw, 31, rx=4, fill=acc["tint"], stroke=acc["stroke"], sw=1.35, role="contour"))

    # Porous stretchable PDMS membrane separating the two channels
    els.append(kit.line(cx0, 64, cx0 + cw, 64, stroke=PAL["lab_graphite"]["stroke"], sw=1.6, role="contour", dash="4 3"))

    # Upper epithelial monolayer (cuboidal/columnar) & lower endothelial monolayer (flat)
    cell_w = (cw - 8) / n_cells
    for i in range(n_cells):
        x = cx0 + 4 + i * cell_w
        h_ep = 11.0 if organ == "gut" else 8.0
        els.append(kit.rect(x + 1, 61 - h_ep, cell_w - 2, h_ep, rx=2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(kit.rect(x + 1, 67, cell_w - 2, 5.5, rx=2, fill=acc["base"], stroke=acc["stroke"], sw=0.95, role="detail"))
    return els


def render_42_bioprinting_head(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Bioprinting modalities: extrusion nozzle, inkjet droplet, SLA/DLP vat, or volumetric tomographic."""
    els: List[str] = []
    mode = cfg.get("mode", "extrusion")  # extrusion | inkjet | dlp | volumetric

    if mode == "dlp":
        # Bottom-up SLA/DLP light projection curing cell-laden resin vat
        els.append(kit.rect(24, 34, 80, 44, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Build stage descending from top
        els.append(kit.rect(42, 20, 44, 8, rx=2, fill=PAL["lab_graphite"]["base"], stroke=PAL["lab_graphite"]["stroke"], sw=1.3, role="contour"))
        els.append(kit.line(64, 28, 64, 42, stroke=PAL["lab_graphite"]["stroke"], sw=1.5, role="contour"))
        # Cured layered construct hanging from stage
        for y in (42, 50, 58):
            els.append(kit.rect(46, y, 36, 7, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Bottom UV/blue DLP projector cone
        els.append(kit.rect(50, 98, 28, 10, rx=3, fill=acc["base"], stroke=acc["stroke"], sw=1.3, role="contour"))
        els.append(kit.polygon([(54, 98), (74, 98), (84, 78), (44, 78)], fill=acc["tint"], stroke="none"))
        els.append(kit.path("M 58 96 L 52 80 M 64 96 L 64 80 M 70 96 L 76 80", fill="none", stroke=acc["stroke"], sw=1.1, role="detail"))
    elif mode == "volumetric":
        # Volumetric tomographic bioprinting: rotating glass vial illuminated from side
        els.append(kit.rect(48, 22, 32, 82, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Side tomographic light beam
        els.append(kit.polygon([(18, 46), (48, 40), (48, 84), (18, 78)], fill=acc["tint"], stroke="none"))
        els.append(kit.path("M 20 52 L 46 50 M 20 62 L 46 62 M 20 72 L 46 74", fill="none", stroke=acc["stroke"], sw=1.15, role="detail"))
        # 3D cured construct suspended inside rotating vat + encapsulated cells
        els.append(kit.ellipse(64, 62, 11, 16, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        for cx, cy in ((60, 56), (68, 62), (62, 69), (66, 54)):
            els.append(kit.circle(cx, cy, 2.0, fill=WHITE, stroke="none"))
        # Rotation arrow at top & stage base at bottom
        els.append(kit.path(f"M 48 18 Q 64 14 80 18 {_arrow_head_d(80, 18, 15, 2.8)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(kit.rect(44, 104, 40, 6, rx=2, fill=PAL["lab_graphite"]["base"], stroke=PAL["lab_graphite"]["stroke"], sw=1.2, role="contour"))
    elif mode == "inkjet":
        # Piezo/thermal inkjet bioprinting head jetting cell-laden droplets
        els.append(kit.rect(46, 18, 36, 26, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.polygon([(54, 44), (74, 44), (68, 56), (60, 56)], fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Falling monodisperse bioink droplets containing cells
        for dy in (66, 80):
            els.append(kit.circle(64, dy, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(kit.circle(64, dy, 1.8, fill=acc["base"], stroke="none"))
        # Build substrate with deposited droplet array
        els.append(kit.rect(20, 96, 88, 10, rx=3, fill=PAL["lab_graphite"]["tint"], stroke=PAL["lab_graphite"]["stroke"], sw=1.35, role="contour"))
        for dx in (34, 49, 64, 79, 94):
            els.append(kit.ellipse(dx, 94, 6.0, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    else:
        # Extrusion bioprinting nozzle depositing continuous cell-laden hydrogel filament
        els.append(kit.rect(50, 18, 28, 24, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.rect(54, 22, 20, 14, rx=2, fill=p["base"], stroke="none"))
        els.append(kit.polygon([(56, 42), (72, 42), (67, 62), (61, 62)], fill=PAL["lab_graphite"]["base"], stroke=PAL["lab_graphite"]["stroke"], sw=1.35, role="contour"))
        # Build platform
        els.append(kit.rect(20, 98, 88, 9, rx=3, fill=PAL["lab_graphite"]["tint"], stroke=PAL["lab_graphite"]["stroke"], sw=1.35, role="contour"))
        # Deposited stacked bioink filaments
        for fy in (90, 81):
            els.append(kit.rect(28, fy, 72, 8, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Active extruding filament from nozzle tip
        els.append(kit.path("M 64 62 V 76 Q 64 81 74 81", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
        # Encapsulated cells inside filament
        for cx, cy in ((38, 94), (54, 94), (72, 94), (88, 94), (44, 85), (62, 85), (82, 85)):
            els.append(kit.circle(cx, cy, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail"))
    return els


def render_43_four_d_morphing_hydrogel(p: Dict[str, str], acc: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """4D shape-morphing stimuli-responsive bilayer hydrogel transitioning from flat to 3D curled/folded."""
    els: List[str] = []
    mode = cfg.get("mode", "bilayer_curl")  # bilayer_curl | flower_fold | helix_twist

    if mode == "flower_fold":
        # Flat 4-petal cross on left -> folded 3D cup/rosette on right
        els.append(kit.circle(36, 64, 7, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        for dx, dy in ((0, -13), (0, 13), (-13, 0), (13, 0)):
            els.append(kit.ellipse(36 + dx, 64 + dy, 5.5 if dx == 0 else 8.5, 8.5 if dx == 0 else 5.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Transition arrow
        els.append(kit.path(f"M 56 64 L 68 64 {_arrow_head_d(68, 64, 0, 3.2)}", fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
        # Folded 3D cupped flower on right
        els.append(kit.path("M 74 52 Q 74 88 92 88 Q 110 88 110 52 Q 98 62 92 50 Q 86 62 74 52 Z", fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path("M 80 56 Q 92 80 104 56", fill="none", stroke=acc["tint"], sw=1.35, role="detail"))
    elif mode == "helix_twist":
        # Flat patterned strip -> 3D helical ribbon
        els.append(kit.rect(20, 48, 22, 34, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for y in (56, 65, 74):
            els.append(kit.line(22, y, 40, y - 4, stroke=acc["stroke"], sw=1.1, role="detail"))
        els.append(kit.path(f"M 46 65 L 58 65 {_arrow_head_d(58, 65, 0, 3.2)}", fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
        # Helical twisted ribbon on right
        els.append(kit.path(_wave_d(84, 24, 84, 104, 14.0, 2.0, 0.0, 28), fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(kit.path(_wave_d(84, 24, 84, 104, 14.0, 2.0, 0.9, 28), fill="none", stroke=acc["stroke"], sw=1.45, role="contour"))
        for y in (40, 64, 88):
            els.append(kit.circle(84, y, 2.2, fill=acc["base"], stroke=acc["stroke"], sw=0.9, role="detail"))
    else:
        # Flat bilayer strip at top -> curled arc at bottom upon hydration/thermal stimulus
        els.append(kit.rect(24, 26, 80, 9, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.rect(24, 35, 80, 7, rx=2, fill=acc["tint"], stroke=acc["stroke"], sw=1.25, role="contour"))
        for x in (38, 56, 72, 90):
            els.append(kit.line(x, 28, x, 34, stroke=p["tint"], sw=0.95, role="detail"))
        # Stimulus downward arrow
        els.append(kit.path(f"M 64 46 L 64 60 {_arrow_head_d(64, 60, 90, 3.2)}", fill="none", stroke=acc["stroke"], sw=1.35, role="contour"))
        # Curled 3D C-arch bilayer below
        outer_arc = "M 32 76 Q 64 114 96 76 L 90 70 Q 64 100 38 70 Z"
        inner_arc = "M 38 70 Q 64 100 90 70 L 85 66 Q 64 90 43 66 Z"
        els.append(kit.path(outer_arc, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.path(inner_arc, fill=acc["tint"], stroke=acc["stroke"], sw=1.25, role="contour"))
    return els


ARCHETYPES: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, Any]], List[str]]] = {
    "hydrogel_covalent": render_01_hydrogel_covalent,
    "hydrogel_eggbox": render_02_hydrogel_eggbox,
    "hydrogel_dynamic_selfheal": render_03_hydrogel_dynamic_selfheal,
    "hydrogel_double_network": render_04_hydrogel_double_network,
    "hydrogel_photocrosslink": render_05_hydrogel_photocrosslink,
    "hydrogel_thermoresponsive": render_06_hydrogel_thermoresponsive,
    "hydrogel_degradable": render_07_hydrogel_degradable,
    "hydrogel_cryogel": render_08_hydrogel_cryogel,
    "hydrogel_microgel_jammed": render_09_hydrogel_microgel_jammed,
    "electrospun_fibers": render_10_electrospun_fibers,
    "printed_lattice_scaffold": render_11_printed_lattice_scaffold,
    "decellularized_ecm": render_12_decellularized_ecm,
    "collagen_triple_helix": render_13_collagen_triple_helix,
    "freeze_dried_scaffold": render_14_freeze_dried_scaffold,
    "composite_osteochondral": render_15_composite_osteochondral,
    "liposome_bilayer": render_16_liposome_bilayer,
    "micelle_monolayer": render_17_micelle_monolayer,
    "polymersome_vesicle": render_18_polymersome_vesicle,
    "mrna_lnp_cutaway": render_19_mrna_lnp_cutaway,
    "solid_polymer_np": render_20_solid_polymer_np,
    "mesoporous_silica_np": render_21_mesoporous_silica_np,
    "gold_nanostructure": render_22_gold_nanostructure,
    "spion_core_shell": render_23_spion_core_shell,
    "dendrimer_branching": render_24_dendrimer_branching,
    "carbon_nanomaterial": render_25_carbon_nanomaterial,
    "dna_origami_cage": render_26_dna_origami_cage,
    "ev_exosome_omv": render_27_ev_exosome_omv,
    "osmotic_pump_implant": render_28_osmotic_pump_implant,
    "release_kinetics_curve": render_29_release_kinetics_curve,
    "microneedle_array": render_30_microneedle_array,
    "antibody_targeted_np": render_31_antibody_targeted_np,
    "endosomal_escape": render_32_endosomal_escape,
    "epr_stimuli_release": render_33_epr_stimuli_release,
    "epidermal_serpentine_sensor": render_34_epidermal_serpentine_sensor,
    "neural_probe_interface": render_35_neural_probe_interface,
    "oect_biosensor": render_36_oect_biosensor,
    "closed_loop_patch": render_37_closed_loop_patch,
    "piezo_optogenetic_implant": render_38_piezo_optogenetic_implant,
    "microfluidic_droplet_valve": render_39_microfluidic_droplet_valve,
    "microfluidic_mixer_sorter": render_40_microfluidic_mixer_sorter,
    "organ_on_chip": render_41_organ_on_chip,
    "bioprinting_head": render_42_bioprinting_head,
    "four_d_morphing_hydrogel": render_43_four_d_morphing_hydrogel,
}


# ---------------------------------------------------------------------------
# Curated 800-Icon Scientific Catalog (43 Distinct Archetypes)
# ---------------------------------------------------------------------------

# Each family tuple: (archetype, default_cat, ontology_list, base_tags, entries)
# Each entry tuple: (slug, title, palette, accent_override, cfg_dict, extra_tags)

def _build_families() -> List[Tuple[str, str, List[str], List[str], List[Tuple[str, str, str, str | None, Dict[str, Any], List[str]]]]]:
    return [
        # 1. Covalent Crosslinked Hydrogels (19)
        ("hydrogel_covalent", "proteins-molecules", ["MeSH:D020100", "NCIT:C62230"], ["hydrogel", "covalent", "polymer_network"], [
            ("pegda_covalent_hydrogel", "PEGDA covalent crosslinked hydrogel", "slate_blue", "terracotta", {"density": 3, "node_shape": "circle", "amp": 2.4, "phase": 0.0}, ["pegda"]),
            ("peg_4arm_maleimide_gel", "4-arm PEG-maleimide hydrogel network", "sage_teal", "muted_ochre", {"density": 3, "node_shape": "diamond", "amp": 2.0, "phase": 0.6}, ["peg4arm", "maleimide"]),
            ("peg_8arm_click_hydrogel", "8-arm PEG click-crosslinked hydrogel", "dusty_plum", "sage_teal", {"density": 4, "node_shape": "circle", "amp": 1.8, "phase": 0.2}, ["click_chemistry"]),
            ("spaac_azide_dbco_gel", "SPAAC strain-promoted click hydrogel", "slate_blue", "sage_teal", {"density": 3, "node_shape": "square", "diag": True, "amp": 2.2}, ["spaac", "biorthogonal"]),
            ("thiol_ene_step_growth_gel", "Thiol-ene step-growth hydrogel network", "sage_teal", "terracotta", {"density": 3, "node_shape": "circle", "diag": True, "amp": 2.6, "phase": 0.8}, ["thiol_ene"]),
            ("polyacrylamide_stiff_gel", "High-modulus polyacrylamide hydrogel", "lab_graphite", "slate_blue", {"density": 4, "node_shape": "square", "amp": 1.4, "frame_rx": 6.0}, ["paa", "mechanobiology"]),
            ("polyacrylamide_soft_gel", "Soft brain-modulus polyacrylamide gel", "slate_blue", "muted_ochre", {"density": 2, "node_shape": "circle", "swollen": True, "amp": 3.0}, ["soft_matrix"]),
            ("pva_glutaraldehyde_gel", "PVA glutaraldehyde-crosslinked hydrogel", "muted_ochre", "slate_blue", {"density": 3, "node_shape": "square", "amp": 2.5, "phase": 1.2}, ["pva"]),
            ("hyaluronic_acid_methacrylated", "Methacrylated hyaluronic acid (HAMA) gel", "dusty_plum", "terracotta", {"density": 3, "node_shape": "diamond", "swollen": True, "amp": 2.8}, ["hama", "ecm"]),
            ("dextran_tyramine_hydrogel", "Dextran-tyramine enzymatic hydrogel", "sage_teal", "dusty_plum", {"density": 3, "node_shape": "circle", "cargo": 2, "amp": 2.3}, ["dextran", "hrp"]),
            ("chitosan_genipin_hydrogel", "Genipin-crosslinked chitosan hydrogel", "slate_blue", "dusty_plum", {"density": 4, "node_shape": "diamond", "amp": 2.1, "phase": 0.9}, ["chitosan", "genipin"]),
            ("silk_fibroin_dityrosine_gel", "Silk fibroin dityrosine-crosslinked gel", "muted_ochre", "terracotta", {"density": 3, "node_shape": "circle", "cargo": 3, "amp": 2.4}, ["silk_fibroin"]),
            ("zwitterionic_pcbma_gel", "Zwitterionic antifouling PCBMA hydrogel", "sage_teal", "slate_blue", {"density": 4, "node_shape": "circle", "swollen": True, "amp": 1.9}, ["zwitterionic", "antifouling"]),
            ("heparin_peg_affinity_gel", "Heparin-PEG growth factor affinity gel", "terracotta", "slate_blue", {"density": 3, "node_shape": "diamond", "cargo": 4, "amp": 2.2}, ["heparin", "growth_factor"]),
            ("norbornene_ha_hydrogel", "Norbornene-functionalized HA hydrogel", "dusty_plum", "muted_ochre", {"density": 3, "node_shape": "square", "swollen": True, "amp": 2.5}, ["norbornene"]),
            ("diels_alder_furan_gel", "Diels-Alder furan-maleimide hydrogel", "terracotta", "sage_teal", {"density": 3, "node_shape": "diamond", "diag": True, "amp": 2.0}, ["diels_alder"]),
            ("tetrazine_tco_hydrogel", "Tetrazine-TCO rapid click hydrogel", "slate_blue", "terracotta", {"density": 4, "node_shape": "diamond", "frame_rx": 18.0, "amp": 1.7}, ["tetrazine"]),
            ("peg_fibrinogen_hybrid_gel", "PEG-fibrinogen semi-synthetic hydrogel", "muted_ochre", "sage_teal", {"density": 2, "node_shape": "square", "cargo": 4, "amp": 2.9}, ["fibrinogen"]),
        ]),

        # 2. Ionic Egg-Box Alginate-Ca2+ Hydrogels (19)
        ("hydrogel_eggbox", "proteins-molecules", ["MeSH:D000464", "CHEBI:22316"], ["alginate", "egg_box", "ionic_crosslink"], [
            ("alginate_calcium_eggbox", "Alginate Ca2+ egg-box hydrogel", "sage_teal", "terracotta", {"pairs": 2, "teeth": 6, "ion_r": 4.2, "amp": 4.6}, ["calcium"]),
            ("alginate_barium_eggbox", "Alginate Ba2+ high-affinity egg-box gel", "slate_blue", "muted_ochre", {"pairs": 2, "teeth": 6, "ion_r": 4.8, "amp": 4.8}, ["barium"]),
            ("alginate_strontium_eggbox", "Alginate Sr2+ osteogenic egg-box gel", "dusty_plum", "muted_ochre", {"pairs": 2, "teeth": 6, "ion_r": 4.5, "amp": 4.4}, ["strontium"]),
            ("alginate_zinc_eggbox", "Alginate Zn2+ antimicrobial egg-box gel", "sage_teal", "slate_blue", {"pairs": 2, "teeth": 8, "ion_r": 3.8, "amp": 4.2}, ["zinc"]),
            ("alginate_iron_fe3_gel", "Alginate Fe3+ trivalent ionic hydrogel", "terracotta", "muted_ochre", {"pairs": 3, "teeth": 6, "ion_r": 3.6, "amp": 3.8}, ["iron"]),
            ("alginate_high_g_block", "High-guluronate (G-block) stiff alginate", "slate_blue", "terracotta", {"pairs": 3, "teeth": 8, "ion_r": 3.5, "amp": 3.6}, ["guluronate"]),
            ("alginate_high_m_block", "High-mannuronate (M-block) compliant gel", "sage_teal", "muted_ochre", {"pairs": 2, "teeth": 4, "ion_r": 4.4, "amp": 5.0}, ["mannuronate"]),
            ("alginate_rgd_modified", "RGD-coupled alginate ionic hydrogel", "terracotta", "sage_teal", {"pairs": 2, "teeth": 6, "ion_r": 4.2, "valency_ring": False}, ["rgd", "cell_adhesion"]),
            ("pectin_calcium_eggbox", "Low-methoxyl pectin Ca2+ egg-box gel", "muted_ochre", "terracotta", {"pairs": 2, "teeth": 6, "ion_r": 4.0, "amp": 4.4}, ["pectin"]),
            ("carrageenan_potassium_gel", "Kappa-carrageenan K+ ionic helix gel", "dusty_plum", "sage_teal", {"pairs": 3, "teeth": 6, "ion_r": 3.4, "valency_ring": False}, ["carrageenan"]),
            ("gellan_gum_cation_gel", "Gellan gum divalent-cation hydrogel", "slate_blue", "sage_teal", {"pairs": 2, "teeth": 8, "ion_r": 3.6, "amp": 4.0}, ["gellan_gum"]),
            ("alginate_copper_angiogenic", "Copper-chelated angiogenic alginate gel", "sage_teal", "terracotta", {"pairs": 2, "teeth": 6, "ion_r": 4.0, "frame": False}, ["copper", "angiogenesis"]),
            ("alginate_magnesium_soft", "Magnesium-coordinated soft alginate gel", "lab_graphite", "sage_teal", {"pairs": 2, "teeth": 4, "ion_r": 4.0, "amp": 4.6}, ["magnesium"]),
            ("alginate_caco3_gdl_slow", "Internal-gelation CaCO3/GDL alginate", "muted_ochre", "slate_blue", {"pairs": 3, "teeth": 6, "ion_r": 3.8, "frame": False}, ["internal_gelation"]),
            ("alginate_oxidized_dialdehyde", "Partially oxidized biodegradable alginate", "terracotta", "muted_ochre", {"pairs": 2, "teeth": 6, "ion_r": 3.8, "amp": 4.0}, ["oxidized_alginate"]),
            ("alginate_stress_relaxing", "Fast stress-relaxing low-MW alginate gel", "slate_blue", "dusty_plum", {"pairs": 2, "teeth": 4, "ion_r": 4.6, "frame": False}, ["viscoelastic", "stress_relaxation"]),
            ("alginate_polylysine_shell", "Alginate-poly-L-lysine microcapsule wall", "dusty_plum", "terracotta", {"pairs": 3, "teeth": 8, "ion_r": 3.2, "amp": 3.4}, ["microcapsule"]),
            ("alginate_gadolinium_mri", "Gadolinium-crosslinked MRI-visible gel", "lab_graphite", "dusty_plum", {"pairs": 2, "teeth": 6, "ion_r": 4.6, "amp": 4.6}, ["gadolinium", "mri"]),
        ]),

        # 3. Dynamic Covalent & Supramolecular Self-Healing Hydrogels (19)
        ("hydrogel_dynamic_selfheal", "proteins-molecules", ["MeSH:D020100", "NCIT:C62230"], ["self_healing", "dynamic_covalent", "hydrogel"], [
            ("schiff_base_imine_selfheal", "Schiff-base imine self-healing hydrogel", "slate_blue", "terracotta", {"gap": 12, "bridges": 4, "bond_kind": "imine"}, ["schiff_base"]),
            ("hydrazone_dynamic_hydrogel", "Acylhydrazone dynamic covalent hydrogel", "sage_teal", "muted_ochre", {"gap": 10, "bridges": 4, "bond_kind": "imine", "dual_block": True}, ["hydrazone"]),
            ("boronate_ester_selfheal", "Phenylboronate-diol self-healing gel", "dusty_plum", "muted_ochre", {"gap": 12, "bridges": 4, "bond_kind": "boronate"}, ["boronate", "glucose_responsive"]),
            ("cyclodextrin_adamantane_gel", "Beta-cyclodextrin/adamantane host-guest gel", "slate_blue", "sage_teal", {"gap": 14, "bridges": 3, "bond_kind": "host_guest"}, ["host_guest", "cyclodextrin"]),
            ("cucurbituril_host_guest_gel", "Cucurbit[8]uril supramolecular hydrogel", "dusty_plum", "terracotta", {"gap": 14, "bridges": 4, "bond_kind": "host_guest"}, ["cucurbituril"]),
            ("disulfide_redox_selfheal", "Disulfide exchange redox-healing gel", "muted_ochre", "terracotta", {"gap": 10, "bridges": 5, "bond_kind": "imine", "crack_tilt": 2.0}, ["disulfide"]),
            ("upy_quadruple_hbond_gel", "UPy quadruple H-bond supramolecular gel", "sage_teal", "slate_blue", {"gap": 12, "bridges": 4, "bond_kind": "hydrogen"}, ["hydrogen_bond"]),
            ("catechol_fe3_mussel_gel", "Mussel-inspired catechol-Fe3+ healing gel", "terracotta", "muted_ochre", {"gap": 11, "bridges": 4, "bond_kind": "boronate", "dual_block": True}, ["catechol", "bioadhesive"]),
            ("oxime_click_dynamic_gel", "Oxime dynamic covalent viscoelastic gel", "slate_blue", "dusty_plum", {"gap": 10, "bridges": 3, "bond_kind": "imine"}, ["oxime"]),
            ("thioester_exchange_hydrogel", "Thioester exchange stress-relaxing gel", "muted_ochre", "sage_teal", {"gap": 12, "bridges": 3, "bond_kind": "boronate", "crack_tilt": 4.0}, ["thioester"]),
            ("histidine_zn_metal_ligand", "Histidine-Zn2+ metal-ligand healing gel", "sage_teal", "terracotta", {"gap": 13, "bridges": 4, "bond_kind": "boronate"}, ["metal_ligand"]),
            ("shear_thinning_injectable_gel", "Shear-thinning injectable self-healing gel", "terracotta", "slate_blue", {"gap": 8, "bridges": 5, "bond_kind": "hydrogen", "dual_block": True}, ["shear_thinning"]),
            ("boronic_acid_mucoadhesive", "Boronic-acid mucoadhesive healing gel", "dusty_plum", "sage_teal", {"gap": 11, "bridges": 5, "bond_kind": "boronate"}, ["mucoadhesive"]),
            ("dual_block_interface_heal", "Heterogeneous dual-hydrogel self-fusion", "slate_blue", "terracotta", {"gap": 12, "bridges": 4, "bond_kind": "host_guest", "dual_block": True}, ["tissue_fusion"]),
            ("dna_hybridization_selfheal", "DNA sticky-end self-healing hydrogel", "dusty_plum", "slate_blue", {"gap": 14, "bridges": 5, "bond_kind": "hydrogen"}, ["dna_hydrogel"]),
            ("peptide_amphiphile_selfheal", "Peptide amphiphile self-healing gel", "muted_ochre", "dusty_plum", {"gap": 10, "bridges": 4, "bond_kind": "hydrogen", "crack_tilt": 4.0}, ["peptide_gel"]),
            ("tannic_acid_hbond_adhesive", "Tannic-acid H-bonded adhesive hydrogel", "terracotta", "muted_ochre", {"gap": 12, "bridges": 5, "bond_kind": "hydrogen"}, ["tannic_acid"]),
            ("vitrimer_dynamic_elastomer", "Biomedical dynamic vitrimer network", "lab_graphite", "terracotta", {"gap": 10, "bridges": 4, "bond_kind": "boronate"}, ["vitrimer"]),
        ]),

        # 4. Double-Network & Interpenetrating Networks (IPN) (19)
        ("hydrogel_double_network", "proteins-molecules", ["MeSH:D020100", "NCIT:C62230"], ["double_network", "ipn", "tough_hydrogel"], [
            ("alginate_paa_tough_dn", "Alginate-polyacrylamide tough DN hydrogel", "slate_blue", "terracotta", {"primary_cells": 3, "secondary_waves": 3, "shape": "square"}, ["tough_gel"]),
            ("pamps_paa_classic_dn", "PAMPS/PAAm classic double-network gel", "sage_teal", "muted_ochre", {"primary_cells": 4, "secondary_waves": 3, "shape": "square"}, ["pamps"]),
            ("agarose_peg_ipn_gel", "Agarose-PEG interpenetrating network (IPN)", "dusty_plum", "sage_teal", {"primary_cells": 3, "secondary_waves": 4, "shape": "circle"}, ["agarose", "ipn"]),
            ("collagen_alginate_ipn", "Collagen-alginate viscoelastic IPN", "terracotta", "sage_teal", {"primary_cells": 3, "secondary_waves": 3, "shape": "circle"}, ["collagen", "ipn"]),
            ("gelma_alginate_semi_ipn", "GelMA-alginate semi-IPN bioink", "sage_teal", "terracotta", {"primary_cells": 3, "secondary_waves": 3, "semi_ipn": True, "shape": "square"}, ["semi_ipn", "bioink"]),
            ("ha_fibrin_semi_ipn", "Hyaluronic acid-fibrin semi-IPN matrix", "dusty_plum", "muted_ochre", {"primary_cells": 3, "secondary_waves": 4, "semi_ipn": True, "shape": "circle"}, ["fibrin"]),
            ("chitosan_pva_tough_ipn", "Chitosan-PVA tough interpenetrating gel", "slate_blue", "muted_ochre", {"primary_cells": 4, "secondary_waves": 3, "shape": "hex"}, ["chitosan", "pva"]),
            ("silk_peg_double_network", "Silk fibroin-PEG double-network scaffold", "muted_ochre", "slate_blue", {"primary_cells": 3, "secondary_waves": 3, "shape": "hex"}, ["silk"]),
            ("cartilage_mimetic_dn_gel", "Cartilage-mimetic load-bearing DN gel", "slate_blue", "sage_teal", {"primary_cells": 4, "secondary_waves": 4, "shape": "square"}, ["cartilage"]),
            ("sacrificial_ionic_covalent_dn", "Sacrificial ionic + covalent DN hydrogel", "terracotta", "slate_blue", {"primary_cells": 3, "secondary_waves": 4, "shape": "square"}, ["sacrificial_bonds"]),
            ("cellulose_gelatin_ipn", "Nanocellulose-gelatin reinforced IPN", "sage_teal", "muted_ochre", {"primary_cells": 4, "secondary_waves": 3, "semi_ipn": True, "shape": "hex"}, ["nanocellulose"]),
            ("pedot_alginate_conductive_ipn", "PEDOT:PSS-alginate conductive IPN gel", "lab_graphite", "muted_ochre", {"primary_cells": 3, "secondary_waves": 3, "shape": "square"}, ["conductive_hydrogel"]),
            ("polypyrrole_gelma_ipn", "Polypyrrole-GelMA electroactive IPN", "lab_graphite", "slate_blue", {"primary_cells": 4, "secondary_waves": 3, "shape": "circle"}, ["electroactive"]),
            ("triple_network_elastomer", "Triple-network ultra-tough hydrogel", "dusty_plum", "terracotta", {"primary_cells": 4, "secondary_waves": 4, "shape": "hex"}, ["triple_network"]),
            ("gellan_gelma_bioink_dn", "Gellan gum-GelMA double-network bioink", "sage_teal", "dusty_plum", {"primary_cells": 3, "secondary_waves": 4, "shape": "square"}, ["gellan"]),
            ("pectin_chitosan_polyelectrolyte", "Pectin-chitosan polyelectrolyte IPN", "muted_ochre", "terracotta", {"primary_cells": 3, "secondary_waves": 3, "semi_ipn": True, "shape": "square"}, ["polyelectrolyte"]),
            ("ha_peg_orthogonal_ipn", "Orthogonally crosslinked HA-PEG IPN", "slate_blue", "dusty_plum", {"primary_cells": 3, "secondary_waves": 3, "shape": "circle"}, ["orthogonal"]),
            ("elastin_collagen_composite_ipn", "Elastin-collagen vascular IPN matrix", "terracotta", "muted_ochre", {"primary_cells": 3, "secondary_waves": 4, "semi_ipn": True, "shape": "circle"}, ["vascular"]),
            ("zwitterionic_dn_lubricious", "Zwitterionic lubricious articular DN gel", "sage_teal", "slate_blue", {"primary_cells": 3, "secondary_waves": 3, "shape": "hex"}, ["lubricious"]),
        ]),

        # 5. Photocrosslinked UV/Visible Hydrogels (19)
        ("hydrogel_photocrosslink", "labware-assays", ["MeSH:D020100", "NCIT:C62230"], ["photocrosslinking", "gelma", "uv_curing"], [
            ("gelma_uv_365nm_curing", "GelMA 365 nm UV photocrosslinking", "dusty_plum", "muted_ochre", {"rays": 3, "cure_depth": 0.55, "beam_w": 28}, ["gelma", "uv"]),
            ("gelma_lap_405nm_visible", "GelMA + LAP 405 nm visible-light curing", "slate_blue", "muted_ochre", {"rays": 4, "cure_depth": 0.62, "beam_w": 30}, ["lap", "visible_light"]),
            ("pegda_photopatterning_mask", "Photomask-patterned PEGDA hydrogel", "slate_blue", "terracotta", {"rays": 3, "cure_depth": 0.52, "beam_w": 24, "mask_slits": True}, ["photopatterning"]),
            ("eosin_y_green_light_gel", "Eosin-Y 525 nm green-light photocuring", "sage_teal", "muted_ochre", {"rays": 3, "cure_depth": 0.60, "beam_w": 28}, ["eosin_y"]),
            ("ruthenium_sps_photocrosslink", "Ruthenium/SPS visible photocrosslinking", "terracotta", "muted_ochre", {"rays": 4, "cure_depth": 0.65, "beam_w": 32}, ["ruthenium"]),
            ("two_photon_photopolymerization", "Two-photon NIR micro-photopolymerization", "dusty_plum", "terracotta", {"rays": 2, "cure_depth": 0.45, "beam_w": 16, "mask_slits": True}, ["two_photon"]),
            ("thiol_norbornene_photoclick", "Photoinitiated thiol-norbornene hydrogel", "sage_teal", "slate_blue", {"rays": 4, "cure_depth": 0.58, "beam_w": 26}, ["thiol_norbornene"]),
            ("hama_photocrosslinked_gel", "Methacrylated HA (HAMA) photocuring", "dusty_plum", "sage_teal", {"rays": 3, "cure_depth": 0.50, "beam_w": 28}, ["hama"]),
            ("alginate_methacrylate_photo", "Methacrylated alginate (AlgMA) photocure", "sage_teal", "terracotta", {"rays": 3, "cure_depth": 0.64, "beam_w": 30}, ["algma"]),
            ("chitosan_ma_photogel", "Methacrylated chitosan photocured gel", "slate_blue", "sage_teal", {"rays": 3, "cure_depth": 0.54, "beam_w": 24}, ["chima"]),
            ("silk_ma_dlp_photocure", "Methacrylated silk fibroin photocuring", "muted_ochre", "terracotta", {"rays": 4, "cure_depth": 0.60, "beam_w": 26}, ["silma"]),
            ("gradient_stiffness_photogel", "Photomask stiffness-gradient hydrogel", "lab_graphite", "slate_blue", {"rays": 4, "cure_depth": 0.56, "beam_w": 26, "mask_slits": True}, ["stiffness_gradient"]),
            ("in_situ_articular_photogel", "In situ arthroscopic photocrosslinked gel", "slate_blue", "terracotta", {"rays": 3, "cure_depth": 0.68, "beam_w": 32}, ["in_situ"]),
            ("dental_resin_blue_led_cure", "460 nm blue-LED dental hydrogel curing", "slate_blue", "muted_ochre", {"rays": 5, "cure_depth": 0.65, "beam_w": 28}, ["blue_led"]),
            ("coumarin_reversible_photogel", "Coumarin photodimerization hydrogel", "dusty_plum", "slate_blue", {"rays": 3, "cure_depth": 0.48, "beam_w": 22}, ["coumarin"]),
            ("o_nitrobenzyl_photocleavable", "o-Nitrobenzyl photocleavable hydrogel", "terracotta", "dusty_plum", {"rays": 3, "cure_depth": 0.42, "beam_w": 20, "mask_slits": True}, ["photocleavable"]),
            ("upconversion_nir_photocure", "UCNP-mediated NIR deep photocrosslinking", "sage_teal", "dusty_plum", {"rays": 3, "cure_depth": 0.70, "beam_w": 24}, ["ucnp", "nir"]),
            ("collagen_riboflavin_uva", "Collagen-riboflavin corneal UVA crosslinking", "muted_ochre", "slate_blue", {"rays": 4, "cure_depth": 0.52, "beam_w": 30}, ["riboflavin", "cornea"]),
            ("photostiffening_dynamic_gel", "Secondary photostiffening mechano-gel", "terracotta", "sage_teal", {"rays": 3, "cure_depth": 0.58, "beam_w": 24, "mask_slits": True}, ["photostiffening"]),
        ]),

        # 6. Thermoresponsive Sol-Gel Hydrogels (19)
        ("hydrogel_thermoresponsive", "proteins-molecules", ["MeSH:D020100", "NCIT:C62230"], ["thermoresponsive", "sol_gel", "lcst"], [
            ("pnipaam_lcst_32c_gel", "PNIPAAm LCST (32 C) sol-gel hydrogel", "slate_blue", "terracotta", {"ucst": False, "micellar": False, "n_coils": 4}, ["pnipaam", "lcst"]),
            ("poloxamer_407_micellar_gel", "Poloxamer 407 micellar thermogel", "sage_teal", "terracotta", {"ucst": False, "micellar": True, "n_coils": 4}, ["poloxamer", "micellar"]),
            ("plga_peg_plga_triblock_gel", "PLGA-PEG-PLGA triblock thermogel", "terracotta", "muted_ochre", {"ucst": False, "micellar": True, "n_coils": 3}, ["triblock"]),
            ("chitosan_beta_gp_thermogel", "Chitosan/beta-glycerophosphate thermogel", "sage_teal", "muted_ochre", {"ucst": False, "micellar": False, "n_coils": 5}, ["chitosan"]),
            ("methylcellulose_lcst_gel", "Methylcellulose physiological thermogel", "muted_ochre", "terracotta", {"ucst": False, "micellar": False, "n_coils": 4}, ["methylcellulose"]),
            ("elastin_like_polypeptide_gel", "Elastin-like polypeptide (ELP) coacervate", "dusty_plum", "terracotta", {"ucst": False, "micellar": True, "n_coils": 5}, ["elp", "coacervate"]),
            ("gelatin_ucst_cooling_gel", "Gelatin UCST cooling triple-helix gel", "terracotta", "slate_blue", {"ucst": True, "micellar": False, "n_coils": 4}, ["gelatin", "ucst"]),
            ("agarose_ucst_hysteresis_gel", "Agarose UCST thermal-hysteresis gel", "slate_blue", "sage_teal", {"ucst": True, "micellar": False, "n_coils": 5}, ["agarose", "ucst"]),
            ("peg_pcl_peg_injectable_gel", "PEG-PCL-PEG injectable depot thermogel", "slate_blue", "muted_ochre", {"ucst": False, "micellar": True, "n_coils": 4}, ["pcl"]),
            ("hydroxypropyl_cellulose_gel", "Hydroxypropyl cellulose LCST thermogel", "sage_teal", "slate_blue", {"ucst": False, "micellar": False, "n_coils": 3}, ["hpc"]),
            ("pnipaam_cell_sheet_release", "PNIPAAm thermoresponsive cell-sheet dish", "dusty_plum", "slate_blue", {"ucst": True, "micellar": False, "n_coils": 3}, ["cell_sheet"]),
            ("zwitterionic_ucst_betaine", "Poly(sulfobetaine) UCST zwitterionic gel", "sage_teal", "dusty_plum", {"ucst": True, "micellar": True, "n_coils": 4}, ["zwitterionic"]),
            ("poly_n_vinylcaprolactam_gel", "Poly(N-vinylcaprolactam) biocompatible gel", "slate_blue", "terracotta", {"ucst": False, "micellar": False, "n_coils": 5}, ["pnvcl"]),
            ("collagen_37c_fibrillogenesis", "Collagen I 37 C thermal fibrillogenesis", "muted_ochre", "terracotta", {"ucst": False, "micellar": False, "n_coils": 3}, ["collagen"]),
            ("basement_membrane_thermogel", "Basement membrane extract 37 C thermogel", "dusty_plum", "muted_ochre", {"ucst": False, "micellar": True, "n_coils": 3}, ["organoid_matrix"]),
            ("silk_elastin_like_protein", "Silk-elastin-like protein (SELP) thermogel", "muted_ochre", "sage_teal", {"ucst": False, "micellar": True, "n_coils": 5}, ["selp"]),
            ("xyloglucan_deglycosylated_gel", "Xyloglucan polysaccharide thermogel", "sage_teal", "terracotta", {"ucst": False, "micellar": True, "n_coils": 3}, ["xyloglucan"]),
            ("peg_ppg_urethane_thermogel", "Poly(PEG/PPG urethane) biodegradable gel", "lab_graphite", "terracotta", {"ucst": False, "micellar": True, "n_coils": 4}, ["polyurethane"]),
            ("dual_ph_thermo_hydrogel", "Dual pH- and thermo-responsive hydrogel", "terracotta", "dusty_plum", {"ucst": False, "micellar": False, "n_coils": 4}, ["dual_responsive"]),
        ]),

        # 7. pH / Enzyme-Degradable Hydrogels (19)
        ("hydrogel_degradable", "proteins-molecules", ["MeSH:D020100", "NCIT:C62230"], ["degradable", "mmp_cleavable", "hydrogel"], [
            ("mmp2_cleavable_peg_gel", "MMP-2 peptide-cleavable PEG hydrogel", "slate_blue", "terracotta", {"cleaved": True, "n_release": 4, "enzyme_pac": True}, ["mmp2"]),
            ("mmp9_tumor_degradable_gel", "MMP-9 tumor-responsive degradable gel", "terracotta", "muted_ochre", {"cleaved": True, "n_release": 5, "enzyme_pac": True}, ["mmp9"]),
            ("plasmin_degradable_fibrin", "Plasmin-degradable fibrin-mimetic gel", "dusty_plum", "terracotta", {"cleaved": True, "n_release": 3, "enzyme_pac": True}, ["plasmin"]),
            ("hyaluronidase_degradable_ha", "Hyaluronidase-degradable HA hydrogel", "sage_teal", "terracotta", {"cleaved": True, "n_release": 4, "enzyme_pac": True}, ["hyaluronidase"]),
            ("collagenase_degradable_gelma", "Collagenase-degradable GelMA matrix", "muted_ochre", "terracotta", {"cleaved": True, "n_release": 4, "enzyme_pac": True}, ["collagenase"]),
            ("ester_hydrolytic_peg_pla", "Hydrolytic ester-cleavable PEG-PLA gel", "slate_blue", "sage_teal", {"cleaved": True, "n_release": 4, "enzyme_pac": False}, ["hydrolysis"]),
            ("gsh_disulfide_reductive_gel", "Glutathione-cleavable disulfide hydrogel", "sage_teal", "muted_ochre", {"cleaved": True, "n_release": 5, "enzyme_pac": False}, ["glutathione"]),
            ("ros_thioketal_degradable_gel", "ROS-cleavable thioketal wound hydrogel", "terracotta", "slate_blue", {"cleaved": True, "n_release": 4, "enzyme_pac": False}, ["ros", "thioketal"]),
            ("acid_labile_acetal_gel", "Acid-labile acetal pH-degradable gel", "dusty_plum", "muted_ochre", {"cleaved": True, "n_release": 3, "enzyme_pac": False}, ["ph_responsive"]),
            ("hydrazone_acidic_erosion_gel", "Acidic-pH hydrazone-eroding depot gel", "muted_ochre", "slate_blue", {"cleaved": True, "n_release": 5, "enzyme_pac": False}, ["hydrazone"]),
            ("cathepsin_b_cleavable_gel", "Cathepsin-B lysosomal-cleavable gel", "dusty_plum", "sage_teal", {"cleaved": True, "n_release": 4, "enzyme_pac": True}, ["cathepsin"]),
            ("elastase_degradable_matrix", "Neutrophil elastase-cleavable hydrogel", "terracotta", "sage_teal", {"cleaved": True, "n_release": 3, "enzyme_pac": True}, ["elastase"]),
            ("thrombin_responsive_heparin", "Thrombin-responsive anticoagulant gel", "slate_blue", "dusty_plum", {"cleaved": True, "n_release": 4, "enzyme_pac": True}, ["thrombin"]),
            ("sortase_reversible_degrade", "Sortase-A enzymatically dissolvable gel", "sage_teal", "dusty_plum", {"cleaved": True, "n_release": 2, "enzyme_pac": True}, ["sortase"]),
            ("surface_eroding_anhydride", "Surface-eroding polyanhydride hydrogel", "lab_graphite", "terracotta", {"cleaved": True, "n_release": 5, "enzyme_pac": False}, ["surface_erosion"]),
            ("bulk_eroding_plga_gel", "Bulk-eroding polyester hydrogel matrix", "lab_graphite", "muted_ochre", {"cleaved": True, "n_release": 3, "enzyme_pac": False}, ["bulk_erosion"]),
            ("glucose_oxidase_degradable", "Glucose-responsive eroding insulin gel", "slate_blue", "muted_ochre", {"cleaved": True, "n_release": 4, "enzyme_pac": True}, ["glucose"]),
            ("intact_pre_cleavage_mmp_gel", "Intact MMP-linker hydrogel (pre-cleavage)", "sage_teal", "slate_blue", {"cleaved": False, "n_release": 0, "enzyme_pac": False}, ["intact"]),
            ("bacteria_lipase_cleavable", "Bacterial lipase-triggered antimicrobial gel", "terracotta", "dusty_plum", {"cleaved": True, "n_release": 5, "enzyme_pac": True}, ["antimicrobial"]),
        ]),

        # 8. Macroporous Cryogels (19)
        ("hydrogel_cryogel", "cells-immune", ["MeSH:D020100", "MeSH:D023822"], ["cryogel", "macroporous", "scaffold"], [
            ("alginate_macroporous_cryogel", "Injectable macroporous alginate cryogel", "sage_teal", "terracotta", {"layout": "isotropic", "cells": 3, "shape": "disc"}, ["alginate"]),
            ("gelma_cryogel_sponge", "Shape-memory GelMA macroporous cryogel", "terracotta", "slate_blue", {"layout": "isotropic", "cells": 4, "shape": "disc"}, ["gelma", "shape_memory"]),
            ("peg_cryogel_immunotherapy", "Dendritic-cell vaccine PEG cryogel", "slate_blue", "terracotta", {"layout": "isotropic", "cells": 5, "shape": "disc"}, ["cancer_vaccine"]),
            ("chitosan_hemostatic_cryogel", "Hemostatic antimicrobial chitosan cryogel", "terracotta", "muted_ochre", {"layout": "isotropic", "cells": 2, "shape": "block"}, ["hemostatic"]),
            ("aligned_ice_templated_cryogel", "Unidirectionally ice-templated cryogel", "slate_blue", "sage_teal", {"layout": "aligned", "cells": 4, "shape": "block"}, ["ice_templated"]),
            ("radial_pore_cryogel_disc", "Radially channeled macroporous cryogel", "dusty_plum", "muted_ochre", {"layout": "radial", "cells": 4, "shape": "disc"}, ["radial_pores"]),
            ("ha_cryogel_cartilage", "Hyaluronic acid cartilage repair cryogel", "dusty_plum", "sage_teal", {"layout": "isotropic", "cells": 3, "shape": "block"}, ["cartilage"]),
            ("collagen_cryogel_dermal", "Macroporous collagen dermal cryogel", "muted_ochre", "terracotta", {"layout": "isotropic", "cells": 3, "shape": "disc"}, ["dermal"]),
            ("silk_cryogel_bone_graft", "Silk fibroin macroporous bone cryogel", "muted_ochre", "slate_blue", {"layout": "radial", "cells": 3, "shape": "disc"}, ["bone"]),
            ("pva_cryogel_freeze_thaw", "Freeze-thaw physically crosslinked PVA gel", "lab_graphite", "slate_blue", {"layout": "isotropic", "cells": 0, "shape": "block"}, ["freeze_thaw"]),
            ("gelatin_cryogel_hemostat", "Expandable gelatin hemostatic cryogel", "muted_ochre", "terracotta", {"layout": "aligned", "cells": 2, "shape": "block"}, ["hemostat"]),
            ("conductive_cnt_cryogel", "CNT-reinforced conductive cardiac cryogel", "lab_graphite", "terracotta", {"layout": "aligned", "cells": 4, "shape": "disc"}, ["cardiac"]),
            ("t_cell_expansion_cryogel", "CAR-T expansion immunomodulatory cryogel", "slate_blue", "dusty_plum", {"layout": "radial", "cells": 5, "shape": "disc"}, ["car_t"]),
            ("oxygen_releasing_cryogel", "Oxygen-generating CaO2 macroporous cryogel", "sage_teal", "muted_ochre", {"layout": "isotropic", "cells": 4, "shape": "block"}, ["oxygen"]),
            ("dextran_cryogel_liver", "Macroporous dextran hepatocyte cryogel", "terracotta", "sage_teal", {"layout": "radial", "cells": 4, "shape": "disc"}, ["liver"]),
            ("anisotropic_nerve_cryogel", "Aligned-channel nerve guidance cryogel", "dusty_plum", "slate_blue", {"layout": "aligned", "cells": 3, "shape": "block"}, ["nerve"]),
            ("acellular_cryogel_matrix", "Acellular macroporous cryogel matrix", "sage_teal", "slate_blue", {"layout": "isotropic", "cells": 0, "shape": "disc"}, ["acellular"]),
            ("mineralized_ha_cryogel", "Hydroxyapatite-coated bone cryogel", "lab_graphite", "muted_ochre", {"layout": "radial", "cells": 2, "shape": "disc"}, ["mineralized"]),
            ("vascularized_cryogel_plug", "Pre-vascularized endothelial cryogel plug", "terracotta", "slate_blue", {"layout": "aligned", "cells": 5, "shape": "disc"}, ["vascularized"]),
        ]),

        # 9. Granular Jammed Microgel / MAP Scaffolds (19)
        ("hydrogel_microgel_jammed", "cells-immune", ["MeSH:D020100", "MeSH:D023822"], ["microgel", "granular_hydrogel", "map_scaffold"], [
            ("map_peg_granular_scaffold", "MAP (microporous annealed particle) PEG gel", "slate_blue", "terracotta", {"hetero": False, "annealed": True, "migrating_cells": 2, "r_base": 12.0}, ["map"]),
            ("ha_granular_microgel_wound", "Hyaluronic acid granular wound scaffold", "dusty_plum", "sage_teal", {"hetero": False, "annealed": True, "migrating_cells": 3, "r_base": 11.5}, ["wound_healing"]),
            ("heterogeneous_dual_microgel", "Biphasic dual-population granular microgel", "slate_blue", "terracotta", {"hetero": True, "annealed": True, "migrating_cells": 2, "r_base": 12.0}, ["heterogeneous"]),
            ("unannealed_jammed_bioink", "Unannealed shear-thinning jammed microgel", "sage_teal", "muted_ochre", {"hetero": False, "annealed": False, "migrating_cells": 0, "r_base": 12.2}, ["jammed_bioink"]),
            ("gelma_microgel_packed_bed", "Packed GelMA microgel tissue scaffold", "terracotta", "sage_teal", {"hetero": False, "annealed": True, "migrating_cells": 4, "r_base": 11.8}, ["gelma"]),
            ("alginate_microgel_support", "Jammed alginate microgel support bath", "sage_teal", "slate_blue", {"hetero": False, "annealed": False, "migrating_cells": 1, "r_base": 11.2}, ["support_bath"]),
            ("norbornene_ha_map_gel", "Photo-annealed NorHA granular MAP gel", "dusty_plum", "muted_ochre", {"hetero": True, "annealed": True, "migrating_cells": 3, "r_base": 11.6}, ["norha"]),
            ("factor_xiii_enzymatic_map", "Factor XIIIa enzymatically annealed MAP", "muted_ochre", "slate_blue", {"hetero": False, "annealed": True, "migrating_cells": 2, "r_base": 12.0}, ["fxiii"]),
            ("d_peptide_immunomod_map", "D-chirality immunomodulatory MAP gel", "terracotta", "dusty_plum", {"hetero": True, "annealed": True, "migrating_cells": 4, "r_base": 11.5}, ["immunomodulatory"]),
            ("stroke_cavity_granular_gel", "Injectable stroke-cavity granular hydrogel", "slate_blue", "sage_teal", {"hetero": False, "annealed": True, "migrating_cells": 3, "r_base": 11.0}, ["stroke", "neural"]),
            ("angiogenic_vegf_microgels", "VEGF-loaded angiogenic microgel assembly", "terracotta", "muted_ochre", {"hetero": True, "annealed": True, "migrating_cells": 3, "r_base": 12.2}, ["vegf", "angiogenesis"]),
            ("osteogenic_bmp2_microgels", "BMP-2 mineralized granular microgels", "muted_ochre", "terracotta", {"hetero": True, "annealed": False, "migrating_cells": 2, "r_base": 12.0}, ["bmp2"]),
            ("polydisperse_void_microgel", "Tunable void-fraction granular scaffold", "lab_graphite", "slate_blue", {"hetero": True, "annealed": True, "migrating_cells": 0, "r_base": 10.8}, ["void_fraction"]),
            ("cell_laden_microgel_bricks", "Cell-encapsulating microgel building blocks", "sage_teal", "terracotta", {"hetero": False, "annealed": True, "migrating_cells": 4, "r_base": 12.4}, ["modular_tissue"]),
            ("chitosan_granular_hemostat", "Jammed chitosan hemostatic microgels", "terracotta", "slate_blue", {"hetero": False, "annealed": False, "migrating_cells": 2, "r_base": 11.8}, ["hemostat"]),
            ("click_annealed_microgels", "SPAAC click-annealed granular microgels", "dusty_plum", "terracotta", {"hetero": False, "annealed": True, "migrating_cells": 2, "r_base": 11.6}, ["click"]),
            ("magnetic_aligned_microgels", "Magnetically assembled granular microgels", "lab_graphite", "muted_ochre", {"hetero": True, "annealed": True, "migrating_cells": 1, "r_base": 11.4}, ["magnetic"]),
            ("cardiac_patch_microgel", "Electrically conductive cardiac microgels", "terracotta", "sage_teal", {"hetero": True, "annealed": True, "migrating_cells": 4, "r_base": 11.2}, ["cardiac"]),
            ("cartilage_granular_ink", "Chondrogenic jammed microgel bioink", "slate_blue", "muted_ochre", {"hetero": False, "annealed": False, "migrating_cells": 3, "r_base": 11.6}, ["chondrogenic"]),
        ]),

        # 10. Electrospun Nanofibers (19)
        ("electrospun_fibers", "cells-immune", ["MeSH:D023822", "MeSH:D058445"], ["electrospun", "nanofibers", "scaffold"], [
            ("pcl_random_nanofiber_mat", "Random isotropic PCL electrospun mat", "slate_blue", "terracotta", {"mode": "random", "n_fibers": 10}, ["pcl", "random"]),
            ("pcl_aligned_nanofibers", "Uniaxially aligned PCL electrospun fibers", "slate_blue", "sage_teal", {"mode": "aligned", "angle": 0, "n_fibers": 9}, ["aligned", "nerve"]),
            ("plga_random_electrospun", "Biodegradable PLGA random nanofiber web", "sage_teal", "muted_ochre", {"mode": "random", "n_fibers": 12}, ["plga"]),
            ("plga_aligned_tendon_mat", "Aligned PLGA tendon-mimetic nanofiber mat", "sage_teal", "terracotta", {"mode": "aligned", "angle": 12, "n_fibers": 10}, ["tendon"]),
            ("coaxial_core_shell_fibers", "Coaxial core-shell drug-eluting nanofibers", "terracotta", "muted_ochre", {"mode": "coaxial"}, ["coaxial", "core_shell"]),
            ("collagen_pcl_blend_fibers", "Collagen-PCL blend electrospun scaffold", "muted_ochre", "slate_blue", {"mode": "random", "n_fibers": 9}, ["collagen"]),
            ("gelatin_aligned_myofibers", "Aligned gelatin skeletal-muscle nanofibers", "terracotta", "slate_blue", {"mode": "aligned", "angle": -10, "n_fibers": 8}, ["muscle"]),
            ("silk_fibroin_electrospun", "Silk fibroin electrospun vascular mat", "muted_ochre", "sage_teal", {"mode": "random", "n_fibers": 11}, ["silk"]),
            ("beaded_drug_nanofibers", "Bead-on-string drug-depot nanofibers", "dusty_plum", "terracotta", {"mode": "beaded", "n_fibers": 8}, ["beaded"]),
            ("crosshatch_melt_electrowrite", "Melt-electrowritten (MEW) crosshatch mesh", "slate_blue", "terracotta", {"mode": "crosshatch"}, ["mew", "melt_electrowriting"]),
            ("chitosan_peo_wound_mat", "Chitosan-PEO antimicrobial wound dressing", "sage_teal", "dusty_plum", {"mode": "random", "n_fibers": 8}, ["chitosan", "wound"]),
            ("pu_elastomeric_vascular_mat", "Elastomeric polyurethane vascular fibers", "dusty_plum", "slate_blue", {"mode": "aligned", "angle": 6, "n_fibers": 9}, ["polyurethane"]),
            ("coaxial_vegf_heparin_fiber", "Coaxial VEGF/heparin angiogenic fibers", "sage_teal", "terracotta", {"mode": "coaxial"}, ["vegf"]),
            ("mew_cardiac_anisotropic", "MEW auxetic/crosshatch cardiac scaffold", "terracotta", "slate_blue", {"mode": "crosshatch"}, ["cardiac", "mew"]),
            ("piezo_pvdf_aligned_fibers", "Piezoelectric PVDF aligned nanofibers", "lab_graphite", "muted_ochre", {"mode": "aligned", "angle": 0, "n_fibers": 11}, ["pvdf", "piezo"]),
            ("carbonized_conductive_fibers", "Carbonized conductive electrospun fibers", "lab_graphite", "terracotta", {"mode": "random", "n_fibers": 10}, ["carbon"]),
            ("coaxial_antibiotic_wound", "Coaxial antibiotic-loaded wound fibers", "slate_blue", "terracotta", {"mode": "coaxial"}, ["antibiotic"]),
            ("beaded_emulsion_electrospun", "Emulsion-electrospun core-bead fibers", "muted_ochre", "dusty_plum", {"mode": "beaded", "n_fibers": 10}, ["emulsion"]),
            ("mew_cartilage_reinforcement", "MEW fiber-reinforced cartilage scaffold", "sage_teal", "muted_ochre", {"mode": "crosshatch"}, ["cartilage"]),
        ]),

        # 11. 3D-Printed Lattice Scaffolds (19)
        ("printed_lattice_scaffold", "labware-assays", ["MeSH:D023822", "MeSH:D066330"], ["3d_printed", "lattice", "scaffold"], [
            ("logpile_0_90_pcl_scaffold", "0/90 orthogonal 3D-printed PCL logpile", "slate_blue", "terracotta", {"pattern": "logpile", "layers": 4}, ["logpile", "pcl"]),
            ("logpile_dense_5layer_ti", "High-density 5-layer Ti6Al4V bone lattice", "lab_graphite", "slate_blue", {"pattern": "logpile", "layers": 5}, ["titanium", "bone"]),
            ("logpile_coarse_3layer_gel", "Coarse-pore 3-layer bioprinted logpile", "sage_teal", "muted_ochre", {"pattern": "logpile", "layers": 3}, ["bioprinted"]),
            ("honeycomb_hex_bone_scaffold", "Hexagonal honeycomb 3D-printed scaffold", "muted_ochre", "slate_blue", {"pattern": "honeycomb"}, ["honeycomb"]),
            ("honeycomb_ceramic_tcp", "Beta-TCP ceramic honeycomb bone graft", "terracotta", "muted_ochre", {"pattern": "honeycomb"}, ["ceramic", "tcp"]),
            ("honeycomb_elastomer_cardiac", "Honeycomb elastomeric cardiac patch", "dusty_plum", "sage_teal", {"pattern": "honeycomb"}, ["cardiac"]),
            ("gyroid_tpms_bone_scaffold", "Gyroid TPMS biomimetic bone scaffold", "slate_blue", "terracotta", {"pattern": "gyroid"}, ["gyroid", "tpms"]),
            ("gyroid_hydroxyapatite_graft", "Gyroid hydroxyapatite osteoconductive graft", "muted_ochre", "terracotta", {"pattern": "gyroid"}, ["hydroxyapatite"]),
            ("gyroid_hydrogel_perfusable", "Gyroid perfusable hydrogel bioreactor", "sage_teal", "slate_blue", {"pattern": "gyroid"}, ["perfusable"]),
            ("gyroid_titanium_trabecular", "Trabecular-mimetic titanium gyroid implant", "lab_graphite", "muted_ochre", {"pattern": "gyroid"}, ["trabecular"]),
            ("truss_octahedral_scaffold", "Triangular truss load-bearing bone scaffold", "slate_blue", "muted_ochre", {"pattern": "truss"}, ["truss"]),
            ("truss_peek_spinal_cage", "PEEK spinal fusion truss lattice cage", "lab_graphite", "terracotta", {"pattern": "truss"}, ["peek", "spine"]),
            ("truss_plga_vascular_frame", "PLGA porous truss vascularized frame", "terracotta", "sage_teal", {"pattern": "truss"}, ["plga"]),
            ("logpile_alginate_gelma", "Alginate-GelMA 0/90 printed grid scaffold", "dusty_plum", "sage_teal", {"pattern": "logpile", "layers": 4}, ["gelma"]),
            ("honeycomb_chitosan_liver", "Hexagonal lobule-mimetic liver scaffold", "sage_teal", "terracotta", {"pattern": "honeycomb"}, ["liver_lobule"]),
            ("gyroid_bioglass_scaffold", "Bioactive glass 45S5 gyroid scaffold", "dusty_plum", "muted_ochre", {"pattern": "gyroid"}, ["bioglass"]),
            ("truss_magnesium_resorbable", "Bioresorbable magnesium alloy bone truss", "sage_teal", "slate_blue", {"pattern": "truss"}, ["magnesium"]),
            ("logpile_ha_ceramic_5layer", "5-layer ceramic HA/TCP 3D-printed block", "muted_ochre", "terracotta", {"pattern": "logpile", "layers": 5}, ["ceramic"]),
            ("honeycomb_pcl_chondral", "PCL honeycomb osteochondral plug", "slate_blue", "sage_teal", {"pattern": "honeycomb"}, ["chondral"]),
        ]),

        # 12. Decellularized ECM (dECM) Matrix (19)
        ("decellularized_ecm", "cells-immune", ["MeSH:D005109", "MeSH:D023822"], ["decm", "extracellular_matrix", "scaffold"], [
            ("cardiac_decm_matrix", "Decellularized cardiac ECM (cECM) matrix", "terracotta", "slate_blue", {"n_lacunae": 3, "show_laminin": True, "show_pg": True}, ["cardiac"]),
            ("liver_decm_scaffold", "Decellularized liver ECM lobular matrix", "muted_ochre", "terracotta", {"n_lacunae": 3, "show_laminin": True, "show_pg": False}, ["liver"]),
            ("lung_decm_alveolar_matrix", "Decellularized lung alveolar ECM matrix", "slate_blue", "sage_teal", {"n_lacunae": 2, "show_laminin": True, "show_pg": True}, ["lung"]),
            ("kidney_decm_glomerular", "Decellularized kidney ECM basement matrix", "dusty_plum", "terracotta", {"n_lacunae": 3, "show_laminin": True, "show_pg": True}, ["kidney"]),
            ("dermal_decm_allograft", "Acellular dermal ECM allograft sheet", "terracotta", "muted_ochre", {"n_lacunae": 2, "show_laminin": False, "show_pg": True}, ["dermal"]),
            ("sis_submucosa_decm", "Small intestinal submucosa (SIS) dECM", "sage_teal", "terracotta", {"n_lacunae": 3, "show_laminin": True, "show_pg": False}, ["sis"]),
            ("cartilage_decm_lacunae", "Decellularized articular cartilage ECM", "slate_blue", "dusty_plum", {"n_lacunae": 3, "show_laminin": False, "show_pg": True}, ["cartilage"]),
            ("brain_decm_neural_hydrogel", "Decellularized brain ECM neural matrix", "dusty_plum", "sage_teal", {"n_lacunae": 2, "show_laminin": True, "show_pg": True}, ["brain", "neural"]),
            ("vascular_decm_elastin", "Decellularized vascular elastin-rich ECM", "terracotta", "sage_teal", {"n_lacunae": 1, "show_laminin": True, "show_pg": True}, ["vascular"]),
            ("adipose_decm_soft_tissue", "Decellularized adipose tissue ECM matrix", "muted_ochre", "sage_teal", {"n_lacunae": 3, "show_laminin": False, "show_pg": False}, ["adipose"]),
            ("muscle_decm_myogenic", "Decellularized skeletal muscle dECM", "terracotta", "slate_blue", {"n_lacunae": 2, "show_laminin": True, "show_pg": False}, ["muscle"]),
            ("tendon_decm_collagenous", "Decellularized tendon collagenous ECM", "lab_graphite", "slate_blue", {"n_lacunae": 1, "show_laminin": False, "show_pg": True}, ["tendon"]),
            ("corneal_decm_stroma", "Decellularized corneal stromal ECM", "slate_blue", "sage_teal", {"n_lacunae": 1, "show_laminin": True, "show_pg": True}, ["cornea"]),
            ("placental_amnion_decm", "Decellularized amniotic membrane ECM", "sage_teal", "muted_ochre", {"n_lacunae": 2, "show_laminin": True, "show_pg": True}, ["amnion"]),
            ("pericardial_decm_patch", "Decellularized pericardial valve patch", "muted_ochre", "slate_blue", {"n_lacunae": 2, "show_laminin": False, "show_pg": True}, ["pericardium"]),
            ("bone_demineralized_matrix", "Demineralized bone matrix (DBM) ECM", "lab_graphite", "muted_ochre", {"n_lacunae": 3, "show_laminin": False, "show_pg": True}, ["dbm", "bone"]),
            ("pancreatic_islet_decm", "Decellularized pancreatic ECM niche", "dusty_plum", "muted_ochre", {"n_lacunae": 3, "show_laminin": True, "show_pg": True}, ["pancreas"]),
            ("tumor_decm_microenvironment", "Decellularized tumor ECM scaffold model", "terracotta", "dusty_plum", {"n_lacunae": 3, "show_laminin": True, "show_pg": True}, ["tumor_ecm"]),
            ("decm_digested_bioink", "Pepsin-digested solubilized dECM bioink", "sage_teal", "slate_blue", {"n_lacunae": 0, "show_laminin": True, "show_pg": True}, ["bioink"]),
        ]),

        # 13. Collagen Triple-Helix Fibrils (19)
        ("collagen_triple_helix", "proteins-molecules", ["MeSH:D003094", "CHEBI:3815"], ["collagen", "triple_helix", "fibril"], [
            ("collagen_i_triple_helix", "Type I collagen triple-helix fibril", "slate_blue", "terracotta", {"orientation": "horizontal", "turns": 2.5, "amp": 12.0, "banding": True, "crosslinks": 3}, ["type_i"]),
            ("collagen_ii_cartilage_helix", "Type II articular cartilage collagen", "sage_teal", "muted_ochre", {"orientation": "horizontal", "turns": 2.5, "amp": 11.0, "banding": True, "crosslinks": 4}, ["type_ii"]),
            ("collagen_iii_reticular", "Type III reticular vascular collagen", "terracotta", "slate_blue", {"orientation": "horizontal", "turns": 3.0, "amp": 10.0, "banding": True, "crosslinks": 3}, ["type_iii"]),
            ("collagen_iv_basement_net", "Type IV basement-membrane collagen", "dusty_plum", "sage_teal", {"orientation": "horizontal", "turns": 2.0, "amp": 12.0, "banding": False, "crosslinks": 4}, ["type_iv"]),
            ("tropocollagen_monomer", "Tropocollagen 300 nm triple-helix monomer", "slate_blue", "muted_ochre", {"orientation": "horizontal", "turns": 3.0, "amp": 10.5, "banding": False, "crosslinks": 0}, ["tropocollagen"]),
            ("collagen_d_periodic_67nm", "67 nm D-periodic banded collagen fibril", "muted_ochre", "terracotta", {"orientation": "horizontal", "turns": 2.0, "amp": 11.5, "banding": True, "crosslinks": 2}, ["d_banding"]),
            ("collagen_lysyl_crosslinked", "Lysyl-oxidase crosslinked collagen fibril", "terracotta", "muted_ochre", {"orientation": "horizontal", "turns": 2.5, "amp": 11.0, "banding": False, "crosslinks": 5}, ["lox_crosslink"]),
            ("collagen_vertical_tendon", "Vertical aligned tendon collagen bundle", "slate_blue", "sage_teal", {"orientation": "vertical", "turns": 2.5, "amp": 12.0, "banding": False, "crosslinks": 3}, ["tendon"]),
            ("collagen_diagonal_dermal", "Diagonal dermal collagen fibril", "terracotta", "sage_teal", {"orientation": "diagonal", "turns": 2.5, "amp": 10.0, "banding": False, "crosslinks": 3}, ["dermal"]),
            ("recombinant_human_collagen", "Recombinant human collagen triple helix", "sage_teal", "slate_blue", {"orientation": "horizontal", "turns": 2.5, "amp": 11.0, "banding": False, "crosslinks": 2}, ["recombinant"]),
            ("collagen_mimetic_peptide", "Collagen-mimetic peptide (CMP) helix", "dusty_plum", "terracotta", {"orientation": "diagonal", "turns": 2.0, "amp": 9.5, "banding": False, "crosslinks": 2}, ["cmp"]),
            ("mineralized_bone_collagen", "Intrafibrillar mineralized bone collagen", "lab_graphite", "muted_ochre", {"orientation": "horizontal", "turns": 2.5, "amp": 12.0, "banding": True, "crosslinks": 4}, ["mineralized"]),
            ("glycated_aged_collagen", "AGE-crosslinked stiffened collagen fibril", "muted_ochre", "dusty_plum", {"orientation": "horizontal", "turns": 3.0, "amp": 11.0, "banding": True, "crosslinks": 5}, ["glycation"]),
            ("atelocollagen_purified", "Telopeptide-free atelocollagen helix", "sage_teal", "dusty_plum", {"orientation": "vertical", "turns": 3.0, "amp": 10.0, "banding": False, "crosslinks": 0}, ["atelocollagen"]),
            ("collagen_methacrylated_colma", "Methacrylated collagen (ColMA) helix", "dusty_plum", "muted_ochre", {"orientation": "vertical", "turns": 2.5, "amp": 11.0, "banding": False, "crosslinks": 4}, ["colma"]),
            ("collagen_v_corneal_fibril", "Type V corneal transparency collagen", "slate_blue", "dusty_plum", {"orientation": "diagonal", "turns": 3.0, "amp": 9.0, "banding": False, "crosslinks": 3}, ["cornea"]),
            ("collagen_vii_anchoring", "Type VII dermal anchoring fibril", "terracotta", "dusty_plum", {"orientation": "vertical", "turns": 2.0, "amp": 12.5, "banding": False, "crosslinks": 4}, ["anchoring"]),
            ("denatured_gelatin_unwound", "Partially unwound gelatin alpha-chains", "muted_ochre", "slate_blue", {"orientation": "diagonal", "turns": 1.5, "amp": 13.0, "banding": False, "crosslinks": 1}, ["gelatin"]),
            ("collagen_elastin_fibril", "Collagen-elastin composite ECM fibril", "sage_teal", "terracotta", {"orientation": "diagonal", "turns": 2.5, "amp": 11.0, "banding": False, "crosslinks": 4}, ["elastin"]),
        ]),

        # 14. Freeze-Dried / Lyophilized Sponge Scaffolds (18)
        ("freeze_dried_scaffold", "labware-assays", ["MeSH:D023822", "MeSH:D005616"], ["freeze_dried", "lyophilized", "sponge_scaffold"], [
            ("collagen_gag_sponge_cyl", "Collagen-GAG lyophilized dermal sponge", "muted_ochre", "terracotta", {"geom": "cylinder", "lamellar": False, "n_pores": 8}, ["collagen_gag"]),
            ("chitosan_sponge_cylinder", "Freeze-dried chitosan hemostatic sponge", "sage_teal", "terracotta", {"geom": "cylinder", "lamellar": False, "n_pores": 9}, ["chitosan"]),
            ("silk_lyophilized_plug", "Lyophilized silk fibroin osteochondral plug", "slate_blue", "muted_ochre", {"geom": "cylinder", "lamellar": False, "n_pores": 7}, ["silk"]),
            ("anisotropic_lamellar_nerve", "Directionally frozen lamellar nerve conduit", "slate_blue", "sage_teal", {"geom": "cylinder", "lamellar": True, "n_pores": 0}, ["lamellar", "nerve"]),
            ("lamellar_cartilage_sponge", "Vertically channeled cartilage sponge", "dusty_plum", "sage_teal", {"geom": "cylinder", "lamellar": True, "n_pores": 0}, ["cartilage"]),
            ("plga_salt_leached_cube", "Salt-leached porous PLGA scaffold cube", "terracotta", "slate_blue", {"geom": "cube", "lamellar": False, "n_pores": 9}, ["salt_leaching"]),
            ("pcl_gas_foamed_block", "Supercritical CO2 gas-foamed PCL block", "slate_blue", "terracotta", {"geom": "cube", "lamellar": False, "n_pores": 8}, ["gas_foaming"]),
            ("gelatin_foam_cube_graft", "Crosslinked gelatin lyophilized foam block", "muted_ochre", "slate_blue", {"geom": "cube", "lamellar": False, "n_pores": 7}, ["gelatin_foam"]),
            ("ha_sponge_wound_plug", "Hyaluronic acid freeze-dried wound sponge", "dusty_plum", "terracotta", {"geom": "cylinder", "lamellar": False, "n_pores": 6}, ["hyaluronic_acid"]),
            ("alginate_lyophilized_wafer", "Lyophilized alginate drug-delivery wafer", "sage_teal", "muted_ochre", {"geom": "cube", "lamellar": False, "n_pores": 8}, ["alginate"]),
            ("collagen_ha_bone_block", "Mineralized collagen-HA lyophilized block", "lab_graphite", "muted_ochre", {"geom": "cube", "lamellar": False, "n_pores": 9}, ["bone_graft"]),
            ("cellulose_aerogel_cylinder", "Nanocellulose freeze-dried aerogel plug", "sage_teal", "slate_blue", {"geom": "cylinder", "lamellar": True, "n_pores": 0}, ["aerogel"]),
            ("fibrin_lyophilized_sponge", "Lyophilized fibrin hemostatic sponge", "terracotta", "muted_ochre", {"geom": "cylinder", "lamellar": False, "n_pores": 8}, ["fibrin"]),
            ("keratin_porous_scaffold", "Freeze-dried human keratin dermal sponge", "muted_ochre", "dusty_plum", {"geom": "cube", "lamellar": False, "n_pores": 6}, ["keratin"]),
            ("elastin_sponge_vascular", "Lyophilized tropoelastin compliant sponge", "terracotta", "sage_teal", {"geom": "cylinder", "lamellar": True, "n_pores": 0}, ["elastin"]),
            ("plla_tips_phase_sep_cube", "TIPS phase-separated PLLA porous block", "lab_graphite", "slate_blue", {"geom": "cube", "lamellar": False, "n_pores": 7}, ["tips"]),
            ("dextran_porous_sponge", "Freeze-dried dextran-methacrylate sponge", "dusty_plum", "slate_blue", {"geom": "cube", "lamellar": False, "n_pores": 9}, ["dextran"]),
            ("bioglass_foam_cylinder", "Sintered bioactive glass porous foam plug", "lab_graphite", "terracotta", {"geom": "cylinder", "lamellar": False, "n_pores": 9}, ["bioglass"]),
        ]),

        # 15. Composite & Osteochondral Gradient Scaffolds (18)
        ("composite_osteochondral", "animals-anatomy", ["MeSH:D023822", "MeSH:D001842"], ["osteochondral", "gradient_scaffold", "composite"], [
            ("triphasic_osteochondral_plug", "Triphasic osteochondral gradient scaffold", "slate_blue", "muted_ochre", {"zones": 3, "minerals": 8, "chondrocytes": 4}, ["triphasic"]),
            ("biphasic_cartilage_bone_plug", "Biphasic cartilage-subchondral bone plug", "sage_teal", "muted_ochre", {"zones": 2, "minerals": 8, "chondrocytes": 4}, ["biphasic"]),
            ("ha_collagen_osteochondral", "HA-collagen mineralized osteochondral graft", "muted_ochre", "terracotta", {"zones": 3, "minerals": 9, "chondrocytes": 3}, ["hydroxyapatite"]),
            ("tcp_gelma_interface_plug", "Beta-TCP/GelMA osteochondral interface", "terracotta", "slate_blue", {"zones": 3, "minerals": 7, "chondrocytes": 5}, ["tcp", "gelma"]),
            ("enthesis_tendon_bone_grad", "Tendon-to-bone enthesis gradient scaffold", "slate_blue", "terracotta", {"zones": 3, "minerals": 6, "chondrocytes": 3}, ["enthesis"]),
            ("periodontal_ligament_bone", "Periodontal ligament-alveolar bone graft", "sage_teal", "terracotta", {"zones": 2, "minerals": 7, "chondrocytes": 5}, ["periodontal"]),
            ("pcl_ha_graded_plug", "PCL/hydroxyapatite graded composite plug", "lab_graphite", "muted_ochre", {"zones": 3, "minerals": 9, "chondrocytes": 4}, ["pcl"]),
            ("silk_calcium_phosphate_grad", "Silk-calcium phosphate biphasic plug", "muted_ochre", "slate_blue", {"zones": 2, "minerals": 9, "chondrocytes": 3}, ["silk"]),
            ("alginate_bioglass_gradient", "Alginate-bioglass osteochondral scaffold", "sage_teal", "dusty_plum", {"zones": 3, "minerals": 8, "chondrocytes": 5}, ["bioglass"]),
            ("chitosan_nano_ha_plug", "Chitosan/nano-HA osteochondral plug", "dusty_plum", "muted_ochre", {"zones": 3, "minerals": 7, "chondrocytes": 4}, ["chitosan"]),
            ("decm_mineralized_interface", "Cartilage dECM-calcified bone composite", "terracotta", "muted_ochre", {"zones": 3, "minerals": 8, "chondrocytes": 4}, ["decm"]),
            ("titanium_hydrogel_hybrid", "Porous titanium-hydrogel osteochondral", "lab_graphite", "slate_blue", {"zones": 2, "minerals": 8, "chondrocytes": 4}, ["titanium"]),
            ("strontium_doped_oc_plug", "Strontium-doped osteochondral scaffold", "dusty_plum", "terracotta", {"zones": 3, "minerals": 9, "chondrocytes": 3}, ["strontium"]),
            ("magnesium_silicate_oc_plug", "Magnesium silicate osteochondral graft", "sage_teal", "slate_blue", {"zones": 3, "minerals": 6, "chondrocytes": 4}, ["magnesium"]),
            ("bmp2_tgfb3_dual_zone_plug", "BMP-2 / TGF-beta3 dual-factor OC plug", "slate_blue", "dusty_plum", {"zones": 3, "minerals": 8, "chondrocytes": 5}, ["growth_factors"]),
            ("articular_tidemark_mimetic", "Calcified tidemark barrier-layer scaffold", "muted_ochre", "sage_teal", {"zones": 3, "minerals": 5, "chondrocytes": 4}, ["tidemark"]),
            ("spinal_disc_annulus_plug", "Intervertebral disc-endplate composite", "lab_graphite", "terracotta", {"zones": 2, "minerals": 6, "chondrocytes": 4}, ["intervertebral_disc"]),
            ("acellular_biphasic_oc_plug", "Acellular off-the-shelf biphasic OC plug", "slate_blue", "muted_ochre", {"zones": 2, "minerals": 9, "chondrocytes": 0}, ["acellular"]),
        ]),

        # 16. True Bilayer Liposomes (19)
        ("liposome_bilayer", "receptors-membranes", ["MeSH:D008081", "CHEBI:16412"], ["liposome", "lipid_bilayer", "nanocarrier"], [
            ("suv_unilamellar_liposome", "Small unilamellar vesicle (SUV) liposome", "slate_blue", "terracotta", {"r_out": 36, "r_in": 24, "n_heads": 18, "cargo": 4}, ["suv"]),
            ("pegylated_stealth_liposome", "PEGylated stealth liposome", "slate_blue", "sage_teal", {"r_out": 35, "r_in": 23, "n_heads": 18, "peg": True, "cargo": 5}, ["pegylated", "stealth"]),
            ("doxorubicin_liposome_loaded", "Anthracycline-loaded stealth liposome", "terracotta", "muted_ochre", {"r_out": 36, "r_in": 23, "n_heads": 20, "peg": True, "cargo": 6}, ["chemo"]),
            ("dual_cargo_liposome", "Dual hydrophilic + lipophilic cargo liposome", "sage_teal", "terracotta", {"r_out": 38, "r_in": 24, "n_heads": 20, "cargo": 4, "lipophilic": 4}, ["dual_cargo"]),
            ("cationic_dotap_liposome", "Cationic DOTAP gene-delivery liposome", "dusty_plum", "muted_ochre", {"r_out": 37, "r_in": 25, "n_heads": 20, "cargo": 5}, ["cationic", "dotap"]),
            ("ph_sensitive_dope_liposome", "pH-sensitive DOPE fusogenic liposome", "terracotta", "slate_blue", {"r_out": 37, "r_in": 24, "n_heads": 18, "cargo": 4, "lipophilic": 2}, ["fusogenic", "dope"]),
            ("thermosensitive_dppc_lipo", "Thermosensitive DPPC mild-hyperthermia liposome", "muted_ochre", "terracotta", {"r_out": 36, "r_in": 24, "n_heads": 20, "peg": True, "cargo": 4}, ["thermosensitive"]),
            ("amphotericin_bilayer_lipo", "Bilayer-intercalated antifungal liposome", "muted_ochre", "slate_blue", {"r_out": 38, "r_in": 24, "n_heads": 20, "cargo": 0, "lipophilic": 6}, ["lipophilic"]),
            ("immunoliposome_peg_carrier", "Antibody-ready DSPE-PEG-Mal liposome", "dusty_plum", "sage_teal", {"r_out": 35, "r_in": 23, "n_heads": 18, "peg": True, "cargo": 3}, ["immunoliposome"]),
            ("empty_blank_liposome", "Empty blank phospholipid bilayer vesicle", "slate_blue", "lab_graphite", {"r_out": 38, "r_in": 26, "n_heads": 20, "cargo": 0}, ["blank"]),
            ("giant_unilamellar_guv", "Giant unilamellar vesicle (GUV) model", "sage_teal", "slate_blue", {"r_out": 42, "r_in": 30, "n_heads": 22, "cargo": 3}, ["guv"]),
            ("cholesterol_rich_liposome", "Cholesterol-stabilized rigid liposome", "muted_ochre", "sage_teal", {"r_out": 38, "r_in": 25, "n_heads": 20, "cargo": 4, "lipophilic": 5}, ["cholesterol"]),
            ("magnetoliposome_spion_core", "Magnetoliposome with iron-oxide cargo", "lab_graphite", "terracotta", {"r_out": 38, "r_in": 25, "n_heads": 20, "cargo": 3, "lipophilic": 2}, ["magnetoliposome"]),
            ("sonosensitive_echogenic_lipo", "Echogenic ultrasound-triggered liposome", "slate_blue", "dusty_plum", {"r_out": 39, "r_in": 26, "n_heads": 20, "cargo": 2}, ["ultrasound"]),
            ("light_triggered_porphyrin_lipo", "Porphyrin-lipid photoactivatable liposome", "dusty_plum", "terracotta", {"r_out": 36, "r_in": 23, "n_heads": 18, "peg": True, "lipophilic": 4, "cargo": 3}, ["porphysome"]),
            ("vaccine_adjuvant_liposome", "Saponin/MPLA vaccine adjuvant liposome", "sage_teal", "terracotta", {"r_out": 37, "r_in": 24, "n_heads": 20, "cargo": 5, "lipophilic": 3}, ["vaccine"]),
            ("archaeosome_ether_lipid", "Ether-lipid acid-stable archaeosome", "terracotta", "muted_ochre", {"r_out": 38, "r_in": 24, "n_heads": 18, "cargo": 4}, ["archaeosome"]),
            ("transfersome_deformable", "Edge-activator deformable transfersome", "sage_teal", "dusty_plum", {"r_out": 37, "r_in": 25, "n_heads": 16, "cargo": 4, "lipophilic": 3}, ["transdermal"]),
            ("niosome_nonionic_vesicle", "Non-ionic surfactant niosome bilayer", "lab_graphite", "sage_teal", {"r_out": 37, "r_in": 24, "n_heads": 18, "cargo": 5}, ["niosome"]),
        ]),

        # 17. Monolayer Micelles (19)
        ("micelle_monolayer", "proteins-molecules", ["MeSH:D008841", "CHEBI:50906"], ["micelle", "monolayer", "nanocarrier"], [
            ("peg_pla_polymeric_micelle", "PEG-PLA amphiphilic polymeric micelle", "slate_blue", "terracotta", {"kind": "spherical", "n_heads": 18, "core_cargo": 4}, ["peg_pla"]),
            ("peg_pcl_hydrophobic_micelle", "PEG-PCL hydrophobic drug micelle", "sage_teal", "muted_ochre", {"kind": "spherical", "n_heads": 20, "core_cargo": 5}, ["peg_pcl"]),
            ("dspe_peg_lipid_micelle", "DSPE-PEG2000 lipid monolayer micelle", "dusty_plum", "terracotta", {"kind": "spherical", "n_heads": 16, "core_cargo": 3}, ["dspe_peg"]),
            ("poloxamer_triblock_micelle", "PEO-PPO-PEO triblock poloxamer micelle", "slate_blue", "sage_teal", {"kind": "spherical", "n_heads": 18, "core_cargo": 5}, ["poloxamer"]),
            ("paclitaxel_loaded_micelle", "Taxane-encapsulating polymeric micelle", "terracotta", "muted_ochre", {"kind": "spherical", "n_heads": 20, "core_cargo": 5}, ["taxane"]),
            ("reverse_water_in_oil_micelle", "Reverse water-in-oil inverted micelle", "muted_ochre", "slate_blue", {"kind": "reverse", "n_heads": 16, "core_cargo": 3}, ["reverse_micelle"]),
            ("reverse_enzyme_nanoreactor", "Reverse micelle aqueous nanoreactor", "sage_teal", "terracotta", {"kind": "reverse", "n_heads": 18, "core_cargo": 4}, ["nanoreactor"]),
            ("wormlike_filomicelle", "Worm-like flexible filomicelle carrier", "slate_blue", "terracotta", {"kind": "worm", "core_cargo": 4}, ["filomicelle"]),
            ("cylindrical_peptide_micelle", "Cylindrical peptide amphiphile micelle", "dusty_plum", "sage_teal", {"kind": "worm", "core_cargo": 3}, ["peptide_micelle"]),
            ("worm_long_circulating_carrier", "Long-circulating shear-aligned filomicelle", "sage_teal", "muted_ochre", {"kind": "worm", "core_cargo": 4}, ["long_circulating"]),
            ("ph_responsive_micelle", "pH-sheddable core-crosslinked micelle", "terracotta", "slate_blue", {"kind": "spherical", "n_heads": 16, "core_cargo": 4}, ["ph_responsive"]),
            ("redox_disulfide_micelle", "GSH-responsive disulfide polymeric micelle", "sage_teal", "terracotta", {"kind": "spherical", "n_heads": 18, "core_cargo": 3}, ["redox"]),
            ("polyion_complex_pic_micelle", "Polyion complex (PIC) siRNA micelle", "dusty_plum", "muted_ochre", {"kind": "spherical", "n_heads": 20, "core_cargo": 4}, ["pic_micelle"]),
            ("bile_salt_mixed_micelle", "Phospholipid-bile salt mixed micelle", "muted_ochre", "sage_teal", {"kind": "spherical", "n_heads": 16, "core_cargo": 5}, ["mixed_micelle"]),
            ("empty_surfactant_micelle", "Empty surfactant monolayer micelle", "lab_graphite", "slate_blue", {"kind": "spherical", "n_heads": 18, "core_cargo": 0}, ["surfactant"]),
            ("reverse_ionizable_lipid_core", "Reverse ionizable-lipid microdomain", "terracotta", "slate_blue", {"kind": "reverse", "n_heads": 14, "core_cargo": 4}, ["ionizable"]),
            ("mri_gadolinium_micelle", "Gd-chelated contrast-agent micelle", "lab_graphite", "dusty_plum", {"kind": "spherical", "n_heads": 20, "core_cargo": 3}, ["mri"]),
            ("photodynamic_ps_micelle", "Photosensitizer-loaded PDT micelle", "dusty_plum", "terracotta", {"kind": "worm", "core_cargo": 4}, ["pdt"]),
            ("vit_e_tpgs_micelle", "Vitamin-E TPGS P-gp inhibiting micelle", "muted_ochre", "terracotta", {"kind": "spherical", "n_heads": 18, "core_cargo": 4}, ["tpgs"]),
        ]),

        # 18. Block-Copolymer Polymersomes (19)
        ("polymersome_vesicle", "receptors-membranes", ["MeSH:D053758", "NCIT:C62344"], ["polymersome", "block_copolymer", "vesicle"], [
            ("peg_pbd_polymersome", "PEG-PBD tough diblock polymersome", "slate_blue", "terracotta", {"r_out": 44, "wall": 14, "cargo": 4}, ["peg_pbd"]),
            ("peg_pcl_biodegradable_psome", "Biodegradable PEG-PCL polymersome", "sage_teal", "muted_ochre", {"r_out": 43, "wall": 13, "cargo": 5}, ["peg_pcl"]),
            ("peg_pdlla_polymersome", "PEG-PDLLA degradable polymersome", "dusty_plum", "sage_teal", {"r_out": 44, "wall": 15, "cargo": 3}, ["peg_pdlla"]),
            ("patchy_janus_polymersome", "Asymmetric patchy Janus polymersome", "slate_blue", "terracotta", {"r_out": 44, "wall": 14, "patchy": True, "cargo": 4}, ["janus", "patchy"]),
            ("pmox_pdms_triblock_psome", "PMOXA-PDMS-PMOXA triblock polymersome", "lab_graphite", "slate_blue", {"r_out": 44, "wall": 16, "cargo": 3}, ["triblock"]),
            ("porin_channel_nanoreactor", "OmpF porin-gated polymersome nanoreactor", "sage_teal", "terracotta", {"r_out": 43, "wall": 14, "porin": True, "cargo": 4}, ["porin", "nanoreactor"]),
            ("ph_disassembling_pmpc_pdpa", "Endosomal pH-disassembling polymersome", "terracotta", "slate_blue", {"r_out": 43, "wall": 13, "cargo": 5}, ["ph_responsive"]),
            ("glucose_responsive_psome", "Glucose-permeable enzyme polymersome", "muted_ochre", "sage_teal", {"r_out": 44, "wall": 14, "porin": True, "cargo": 5}, ["glucose"]),
            ("artificial_organelle_psome", "Synthetic-cell artificial organelle vesicle", "dusty_plum", "terracotta", {"r_out": 44, "wall": 14, "porin": True, "patchy": True, "cargo": 4}, ["artificial_organelle"]),
            ("chemotactic_janus_psome", "Enzyme-driven chemotactic Janus polymersome", "sage_teal", "muted_ochre", {"r_out": 43, "wall": 13, "patchy": True, "cargo": 3}, ["chemotaxis"]),
            ("redox_cleavable_psome", "Disulfide-linked redox polymersome", "terracotta", "muted_ochre", {"r_out": 44, "wall": 15, "cargo": 4}, ["redox"]),
            ("empty_thick_wall_psome", "Empty thick-membrane diblock polymersome", "slate_blue", "lab_graphite", {"r_out": 44, "wall": 16, "cargo": 0}, ["thick_membrane"]),
            ("photo_crosslinked_psome", "Photocrosslinked ultrastable polymersome", "dusty_plum", "muted_ochre", {"r_out": 43, "wall": 15, "cargo": 4}, ["photocrosslinked"]),
            ("polypeptide_peptosome", "Amphiphilic copolypeptide peptosome", "muted_ochre", "terracotta", {"r_out": 42, "wall": 12, "cargo": 4}, ["peptosome"]),
            ("hybrid_lipid_polymersome", "Hybrid lipid-block copolymer vesicle", "sage_teal", "terracotta", {"r_out": 44, "wall": 13, "patchy": True, "cargo": 5}, ["hybrid_vesicle"]),
            ("ros_responsive_pps_psome", "ROS-responsive PEG-PPS polymersome", "terracotta", "dusty_plum", {"r_out": 43, "wall": 14, "cargo": 4}, ["ros", "pps"]),
            ("mri_loaded_polymersome", "Iron-oxide/Gd contrast polymersome", "lab_graphite", "terracotta", {"r_out": 44, "wall": 14, "cargo": 5}, ["imaging"]),
            ("ion_channel_gated_psome", "Gramicidin-gated ion-permeable polymersome", "slate_blue", "muted_ochre", {"r_out": 43, "wall": 13, "porin": True, "cargo": 2}, ["ion_channel"]),
            ("sugar_responsive_boronate_ps", "Boronate sugar-responsive polymersome", "dusty_plum", "slate_blue", {"r_out": 44, "wall": 14, "patchy": True, "cargo": 3}, ["boronate"]),
        ]),

        # 19. Multi-Component mRNA-LNP Cutaways (19)
        ("mrna_lnp_cutaway", "dna-rna-crispr", ["MeSH:D053758", "MeSH:D012333"], ["lnp", "mrna", "ionizable_lipid"], [
            ("mrna_lnp_4component_cutaway", "4-component mRNA-LNP cutaway", "slate_blue", "terracotta", {"payload": "mrna", "peg_density": 8, "n_pockets": 4}, ["4_component"]),
            ("mrna_vaccine_lnp", "mRNA vaccine lipid nanoparticle", "sage_teal", "terracotta", {"payload": "mrna", "peg_density": 10, "n_pockets": 4}, ["vaccine"]),
            ("sirna_hepatocyte_lnp", "Hepatocyte-targeted siRNA-LNP", "slate_blue", "dusty_plum", {"payload": "sirna", "peg_density": 8, "n_pockets": 4}, ["sirna", "liver"]),
            ("crispr_cas9_mrna_sgrna_lnp", "CRISPR Cas9 mRNA + sgRNA co-loaded LNP", "dusty_plum", "terracotta", {"payload": "crispr_rnp", "peg_density": 8, "n_pockets": 4}, ["crispr"]),
            ("crispr_rnp_direct_lnp", "Cas9 RNP direct-encapsulation LNP", "sage_teal", "dusty_plum", {"payload": "crispr_rnp", "peg_density": 10, "n_pockets": 5}, ["rnp"]),
            ("self_amplifying_rna_lnp", "Self-amplifying saRNA lipid nanoparticle", "terracotta", "slate_blue", {"payload": "mrna", "peg_density": 8, "n_pockets": 5}, ["sarna"]),
            ("sort_lung_cationic_lnp", "SORT lung-tropic cationic 5-component LNP", "slate_blue", "muted_ochre", {"payload": "mrna", "peg_density": 12, "n_pockets": 4}, ["sort_lnp", "lung"]),
            ("sort_spleen_anionic_lnp", "SORT spleen-tropic anionic 5-component LNP", "dusty_plum", "sage_teal", {"payload": "mrna", "peg_density": 12, "n_pockets": 4}, ["sort_lnp", "spleen"]),
            ("base_editor_mrna_lnp", "Cytosine/adenine base-editor mRNA-LNP", "terracotta", "sage_teal", {"payload": "crispr_rnp", "peg_density": 8, "n_pockets": 4}, ["base_editing"]),
            ("circular_rna_lnp", "Circular RNA (circRNA) stabilized LNP", "sage_teal", "terracotta", {"payload": "mrna", "peg_density": 6, "n_pockets": 5}, ["circrna"]),
            ("inhalable_nebulized_lnp", "Nebulization-stable inhalable mRNA-LNP", "slate_blue", "sage_teal", {"payload": "mrna", "peg_density": 12, "n_pockets": 5}, ["inhalable"]),
            ("t_cell_in_vivo_car_lnp", "In vivo CAR-T reprogramming mRNA-LNP", "dusty_plum", "terracotta", {"payload": "mrna", "peg_density": 10, "n_pockets": 5}, ["in_vivo_car_t"]),
            ("biodegradable_ester_lnp", "Ester-cleavable biodegradable ionizable LNP", "muted_ochre", "terracotta", {"payload": "mrna", "peg_density": 8, "n_pockets": 4}, ["biodegradable"]),
            ("lyophilized_thermostable_lnp", "Lyophilized thermostable mRNA-LNP", "lab_graphite", "slate_blue", {"payload": "mrna", "peg_density": 8, "n_pockets": 4}, ["thermostable"]),
            ("dual_sirna_cocktail_lnp", "Multiplexed dual-siRNA therapeutic LNP", "sage_teal", "muted_ochre", {"payload": "sirna", "peg_density": 10, "n_pockets": 5}, ["multiplex"]),
            ("galnac_conjugated_sirna_lnp", "GalNAc-decorated hepatocyte siRNA-LNP", "terracotta", "muted_ochre", {"payload": "sirna", "peg_density": 6, "n_pockets": 4}, ["galnac"]),
            ("cancer_neoantigen_mrna_lnp", "Personalized neoantigen cancer mRNA-LNP", "terracotta", "dusty_plum", {"payload": "mrna", "peg_density": 10, "n_pockets": 4}, ["neoantigen"]),
            ("placental_tropic_mrna_lnp", "Extrahepatic tissue-tropic ionizable LNP", "muted_ochre", "sage_teal", {"payload": "mrna", "peg_density": 10, "n_pockets": 4}, ["extrahepatic"]),
            ("barcoded_screening_lnp", "DNA-barcoded high-throughput LNP library", "lab_graphite", "dusty_plum", {"payload": "sirna", "peg_density": 8, "n_pockets": 4}, ["barcoded"]),
        ]),

        # 20. Solid Polymeric Nanoparticles (PLGA/Albumin/Chitosan) (19)
        ("solid_polymer_np", "proteins-molecules", ["MeSH:D053758", "NCIT:C62344"], ["plga", "polymer_nanoparticle", "nanomedicine"], [
            ("plga_peg_solid_np_cutaway", "PEGylated PLGA solid nanoparticle cutaway", "slate_blue", "terracotta", {"cutaway": True, "corona": "peg", "n_drug": 7}, ["plga", "peg"]),
            ("plga_uncoated_np_cutaway", "Uncoated PLGA matrix nanoparticle", "slate_blue", "muted_ochre", {"cutaway": True, "corona": "none", "n_drug": 6}, ["plga"]),
            ("albumin_bound_drug_np", "Albumin-bound hydrophobic drug nanoparticle", "muted_ochre", "terracotta", {"cutaway": False, "corona": "none", "n_drug": 7}, ["albumin"]),
            ("chitosan_mucoadhesive_np", "Chitosan-coated mucoadhesive nanoparticle", "sage_teal", "terracotta", {"cutaway": True, "corona": "chitosan_shell", "n_drug": 6}, ["chitosan"]),
            ("cell_membrane_camouflaged_np", "RBC-membrane camouflaged PLGA nanoparticle", "terracotta", "slate_blue", {"cutaway": True, "corona": "chitosan_shell", "n_drug": 7}, ["biomimetic", "rbc"]),
            ("macrophage_membrane_coated_np", "Macrophage-membrane coated PLGA NP", "dusty_plum", "terracotta", {"cutaway": True, "corona": "chitosan_shell", "n_drug": 5}, ["macrophage"]),
            ("pcl_sustained_release_np", "PCL slow-degrading solid nanoparticle", "sage_teal", "muted_ochre", {"cutaway": True, "corona": "peg", "n_drug": 5}, ["pcl"]),
            ("pla_biodegradable_nanosphere", "PLA biodegradable matrix nanosphere", "muted_ochre", "slate_blue", {"cutaway": False, "corona": "peg", "n_drug": 6}, ["pla"]),
            ("lipid_polymer_hybrid_np", "Core-shell lipid-polymer hybrid NP", "slate_blue", "sage_teal", {"cutaway": True, "corona": "chitosan_shell", "n_drug": 7}, ["hybrid_np"]),
            ("pbca_bbb_crossing_np", "PBCA polysorbate-80 BBB-crossing NP", "dusty_plum", "slate_blue", {"cutaway": True, "corona": "peg", "n_drug": 6}, ["bbb"]),
            ("gelatin_protein_nanoparticle", "Crosslinked gelatin nanoparticle", "terracotta", "muted_ochre", {"cutaway": False, "corona": "none", "n_drug": 5}, ["gelatin"]),
            ("silk_fibroin_solid_np", "Silk fibroin beta-sheet nanosphere", "muted_ochre", "sage_teal", {"cutaway": False, "corona": "peg", "n_drug": 7}, ["silk"]),
            ("poly_beta_amino_ester_np", "PBAE biodegradable gene-delivery NP", "dusty_plum", "terracotta", {"cutaway": True, "corona": "none", "n_drug": 7}, ["pbae"]),
            ("dextran_acetalated_np", "Acetalated dextran acid-degradable NP", "sage_teal", "dusty_plum", {"cutaway": True, "corona": "peg", "n_drug": 6}, ["dextran"]),
            ("solid_lipid_nanoparticle_sln", "Solid lipid nanoparticle (SLN) matrix", "muted_ochre", "terracotta", {"cutaway": True, "corona": "none", "n_drug": 7}, ["sln"]),
            ("nanostructured_lipid_nlc", "Nanostructured lipid carrier (NLC)", "terracotta", "sage_teal", {"cutaway": False, "corona": "chitosan_shell", "n_drug": 7}, ["nlc"]),
            ("polydopamine_photothermal_np", "Polydopamine (PDA) photothermal NP", "lab_graphite", "terracotta", {"cutaway": True, "corona": "peg", "n_drug": 5}, ["polydopamine"]),
            ("melanin_antioxidant_np", "Biomimetic melanin ROS-scavenging NP", "lab_graphite", "muted_ochre", {"cutaway": False, "corona": "none", "n_drug": 6}, ["melanin"]),
            ("zwitterionic_coated_plga_np", "Zwitterionic-brush stealth PLGA NP", "slate_blue", "terracotta", {"cutaway": False, "corona": "chitosan_shell", "n_drug": 6}, ["zwitterionic"]),
        ]),

        # 21. Mesoporous Silica Nanoparticles (MSN) (19)
        ("mesoporous_silica_np", "proteins-molecules", ["MeSH:D053758", "MeSH:D012822"], ["mesoporous_silica", "msn", "nanocarrier"], [
            ("radial_dendritic_msn", "Radial dendritic mesoporous silica NP", "slate_blue", "terracotta", {"pore_type": "radial", "n_channels": 10, "gatekeepers": False}, ["dendritic_msn"]),
            ("gatekeeper_capped_msn", "Stimuli-gated cap-sealed MSN carrier", "slate_blue", "muted_ochre", {"pore_type": "radial", "n_channels": 10, "gatekeepers": True}, ["gatekeeper"]),
            ("mcm41_hexagonal_msn", "MCM-41 hexagonal-pore mesoporous silica", "sage_teal", "terracotta", {"pore_type": "hexagonal", "gatekeepers": False}, ["mcm41"]),
            ("sba15_large_pore_msn", "Large-pore protein-loading MSN", "muted_ochre", "slate_blue", {"pore_type": "radial", "n_channels": 8, "gatekeepers": False}, ["large_pore"]),
            ("rod_shaped_msn_carrier", "High-aspect-ratio mesoporous silica nanorod", "terracotta", "slate_blue", {"pore_type": "rod", "gatekeepers": False}, ["nanorod"]),
            ("gatekeeper_rod_msn", "End-capped mesoporous silica nanorod", "sage_teal", "terracotta", {"pore_type": "rod", "gatekeepers": True}, ["capped_rod"]),
            ("lipid_bilayer_protocell_msn", "Lipid-bilayer sealed MSN protocell", "dusty_plum", "muted_ochre", {"pore_type": "radial", "n_channels": 10, "gatekeepers": True}, ["protocell"]),
            ("disulfide_organosilica_mon", "Biodegradable disulfide organosilica MON", "sage_teal", "terracotta", {"pore_type": "radial", "n_channels": 12, "gatekeepers": False}, ["organosilica"]),
            ("ph_gated_chitosan_msn", "pH-responsive chitosan-capped MSN", "terracotta", "sage_teal", {"pore_type": "radial", "n_channels": 8, "gatekeepers": True}, ["ph_gated"]),
            ("vaccine_adjuvant_msn_rod", "Self-assembling MSN-rod cancer vaccine", "slate_blue", "terracotta", {"pore_type": "rod", "gatekeepers": False}, ["cancer_vaccine"]),
            ("enzyme_gated_peptide_msn", "MMP-peptide gatekeeper mesoporous silica", "dusty_plum", "terracotta", {"pore_type": "radial", "n_channels": 12, "gatekeepers": True}, ["mmp_gated"]),
            ("hexagonal_fluorescent_msn", "Dye-doped hexagonal diagnostic MSN", "dusty_plum", "muted_ochre", {"pore_type": "hexagonal", "gatekeepers": False}, ["diagnostic"]),
            ("hollow_mesoporous_silica", "Hollow mesoporous silica nanocapsule", "lab_graphite", "slate_blue", {"pore_type": "radial", "n_channels": 10, "gatekeepers": False}, ["hmsn"]),
            ("gold_core_msn_shell", "Gold-core mesoporous-silica-shell NP", "muted_ochre", "terracotta", {"pore_type": "radial", "n_channels": 10, "gatekeepers": True}, ["theranostic"]),
            ("iron_oxide_msn_mri", "SPION-core mesoporous silica MRI carrier", "lab_graphite", "terracotta", {"pore_type": "hexagonal", "gatekeepers": False}, ["mri"]),
            ("sirna_amine_msn", "Amine-functionalized siRNA-loaded MSN", "slate_blue", "dusty_plum", {"pore_type": "hexagonal", "gatekeepers": False}, ["sirna"]),
            ("antibiotic_biofilm_msn", "Biofilm-penetrating antibiotic MSN", "sage_teal", "muted_ochre", {"pore_type": "rod", "gatekeepers": True}, ["biofilm"]),
            ("redox_cyclodextrin_msn", "Cyclodextrin-nanovalve redox MSN", "terracotta", "muted_ochre", {"pore_type": "radial", "n_channels": 12, "gatekeepers": True}, ["nanovalve"]),
            ("calcium_doped_bioactive_msn", "Ca-doped bioactive mesoporous silica NP", "muted_ochre", "sage_teal", {"pore_type": "hexagonal", "gatekeepers": False}, ["bone_regeneration"]),
        ]),

        # 22. Gold & Plasmonic Nanostructures (19)
        ("gold_nanostructure", "proteins-molecules", ["MeSH:D053758", "CHEBI:29287"], ["gold_nanoparticle", "plasmonic", "nanomedicine"], [
            ("gold_nanosphere_peg", "PEGylated gold nanosphere (AuNP)", "muted_ochre", "slate_blue", {"shape": "nanosphere", "ligands": True}, ["aunp"]),
            ("gold_nanosphere_citrate", "Citrate-stabilized bare gold nanosphere", "muted_ochre", "terracotta", {"shape": "nanosphere", "ligands": False}, ["citrate"]),
            ("gold_nanorod_nir_ptt", "NIR-absorbing gold nanorod (AuNR)", "muted_ochre", "terracotta", {"shape": "nanorod", "ligands": True}, ["aunr", "photothermal"]),
            ("gold_nanorod_bare", "High-aspect-ratio bare gold nanorod", "muted_ochre", "slate_blue", {"shape": "nanorod", "ligands": False}, ["aspect_ratio"]),
            ("gold_nanostar_8spike", "8-spike plasmonic gold nanostar (AuNS)", "muted_ochre", "dusty_plum", {"shape": "nanostar", "spikes": 8, "ligands": True}, ["nanostar", "sers"]),
            ("gold_nanostar_6spike", "6-spike SERS-active gold nanostar", "muted_ochre", "terracotta", {"shape": "nanostar", "spikes": 6, "ligands": False}, ["sers"]),
            ("gold_nanostar_10spike", "10-spike sharp-tip gold nanostar", "terracotta", "muted_ochre", {"shape": "nanostar", "spikes": 10, "ligands": True}, ["plasmonic"]),
            ("gold_silica_nanoshell", "Silica-core gold nanoshell (PTT)", "muted_ochre", "slate_blue", {"shape": "nanoshell"}, ["nanoshell"]),
            ("hollow_gold_nanoshell", "Hollow gold nanoshell photothermal agent", "muted_ochre", "sage_teal", {"shape": "nanoshell"}, ["hollow"]),
            ("gold_nanocage_porous", "Porous cubic gold nanocage carrier", "muted_ochre", "terracotta", {"shape": "nanocage"}, ["nanocage"]),
            ("silver_gold_nanocage", "Ag/Au galvanic-replacement nanocage", "lab_graphite", "muted_ochre", {"shape": "nanocage"}, ["galvanic"]),
            ("gold_nanobipyramid", "Plasmonic gold nanobipyramid", "muted_ochre", "slate_blue", {"shape": "bipyramid"}, ["bipyramid"]),
            ("spherical_nucleic_acid_sna", "Gold-core spherical nucleic acid (SNA)", "muted_ochre", "dusty_plum", {"shape": "nanosphere", "ligands": True}, ["sna", "dna_gold"]),
            ("radiosensitizer_gold_np", "High-Z radiosensitizer gold nanoparticle", "terracotta", "slate_blue", {"shape": "nanosphere", "ligands": True}, ["radiosensitizer"]),
            ("lateral_flow_gold_conjugate", "Lateral-flow assay gold-antibody conjugate", "terracotta", "muted_ochre", {"shape": "nanosphere", "ligands": True}, ["lfa", "diagnostic"]),
            ("silver_antimicrobial_np", "Antimicrobial silver nanoparticle (AgNP)", "lab_graphite", "sage_teal", {"shape": "nanosphere", "ligands": True}, ["silver", "antimicrobial"]),
            ("platinum_nanozyme_star", "Catalase-mimetic platinum nanostar", "lab_graphite", "slate_blue", {"shape": "nanostar", "spikes": 8, "ligands": False}, ["nanozyme"]),
            ("copper_sulfide_nanorod", "NIR-II CuS photothermal nanorod", "sage_teal", "terracotta", {"shape": "nanorod", "ligands": True}, ["nir_ii"]),
            ("palladium_nanobipyramid", "Catalytic palladium nanobipyramid", "lab_graphite", "dusty_plum", {"shape": "bipyramid"}, ["palladium"]),
        ]),

        # 23. SPION Iron-Oxide Core-Shell Nanoparticles (19)
        ("spion_core_shell", "proteins-molecules", ["MeSH:D053758", "MeSH:D008297"], ["spion", "iron_oxide", "magnetic_np"], [
            ("spion_dextran_mri_t2", "Dextran-coated SPION T2 MRI contrast", "lab_graphite", "slate_blue", {"field_lines": True, "shell_layers": 1, "core_sides": 6}, ["mri", "dextran"]),
            ("spion_silica_core_shell", "Silica-shelled magnetite core-shell NP", "slate_blue", "terracotta", {"field_lines": True, "shell_layers": 2, "core_sides": 6}, ["silica_shell"]),
            ("spion_octahedral_hyperthermia", "Octahedral Fe3O4 magnetic hyperthermia NP", "terracotta", "muted_ochre", {"field_lines": True, "shell_layers": 1, "core_sides": 8}, ["hyperthermia"]),
            ("spion_nanocube_sar", "High-SAR cubic iron-oxide nanocube", "lab_graphite", "terracotta", {"field_lines": True, "shell_layers": 1, "core_sides": 4}, ["nanocube"]),
            ("uspion_t1_contrast_agent", "Ultrasmall USPION T1 blood-pool MRI agent", "slate_blue", "sage_teal", {"field_lines": False, "shell_layers": 1, "core_sides": 6}, ["uspion"]),
            ("spion_peg_stealth_carrier", "PEG-coated stealth magnetic nanoparticle", "sage_teal", "slate_blue", {"field_lines": True, "shell_layers": 2, "core_sides": 6}, ["peg"]),
            ("spion_gold_dual_shell", "Fe3O4@Au magneto-plasmonic core-shell NP", "muted_ochre", "lab_graphite", {"field_lines": True, "shell_layers": 2, "core_sides": 6}, ["magneto_plasmonic"]),
            ("spion_cell_tracking_mri", "Stem-cell tracking SPION MRI label", "dusty_plum", "slate_blue", {"field_lines": True, "shell_layers": 1, "core_sides": 6}, ["cell_tracking"]),
            ("spion_magnetic_cell_sort", "MACS antibody-conjugated magnetic bead", "slate_blue", "terracotta", {"field_lines": True, "shell_layers": 1, "core_sides": 8}, ["macs"]),
            ("spion_mpi_tracer_np", "Magnetic particle imaging (MPI) tracer NP", "terracotta", "slate_blue", {"field_lines": True, "shell_layers": 2, "core_sides": 8}, ["mpi"]),
            ("spion_ferroptosis_inducer", "Fe3O4 Fenton-reaction ferroptosis NP", "terracotta", "dusty_plum", {"field_lines": False, "shell_layers": 2, "core_sides": 6}, ["ferroptosis"]),
            ("mnfe2o4_doped_spion", "Manganese-ferrite MnFe2O4 high-r2 SPION", "dusty_plum", "muted_ochre", {"field_lines": True, "shell_layers": 1, "core_sides": 8}, ["ferrite"]),
            ("znfe2o4_cubic_spion", "Zinc-doped ferrite cubic magnetic NP", "sage_teal", "muted_ochre", {"field_lines": True, "shell_layers": 2, "core_sides": 4}, ["zinc_ferrite"]),
            ("spion_chitosan_gene_vector", "Magnetofection chitosan-SPION vector", "sage_teal", "terracotta", {"field_lines": True, "shell_layers": 1, "core_sides": 6}, ["magnetofection"]),
            ("spion_liposome_hybrid", "Lipid-coated magnetic SPION nanocarrier", "muted_ochre", "terracotta", {"field_lines": False, "shell_layers": 2, "core_sides": 6}, ["lipid_coated"]),
            ("spion_bare_magnetite_core", "Bare crystalline Fe3O4 magnetite core", "lab_graphite", "muted_ochre", {"field_lines": False, "shell_layers": 1, "core_sides": 8}, ["magnetite"]),
            ("spion_maghemite_gamma", "Maghemite (gamma-Fe2O3) core-shell NP", "terracotta", "lab_graphite", {"field_lines": True, "shell_layers": 1, "core_sides": 6}, ["maghemite"]),
            ("spion_hydrogel_actuator", "SPION-loaded magneto-mechanical actuator", "slate_blue", "muted_ochre", {"field_lines": True, "shell_layers": 2, "core_sides": 4}, ["actuator"]),
            ("spion_exosome_isolation", "Magnetic bead EV/exosome capture NP", "dusty_plum", "sage_teal", {"field_lines": False, "shell_layers": 1, "core_sides": 4}, ["ev_capture"]),
        ]),

        # 24. Dendrimers G1-G4 (19)
        ("dendrimer_branching", "proteins-molecules", ["MeSH:D050257", "NCIT:C62344"], ["dendrimer", "branched_polymer", "nanocarrier"], [
            ("pamam_g1_dendrimer", "Generation-1 (G1) PAMAM dendrimer", "slate_blue", "terracotta", {"gen": 1, "arms": 4, "rot_deg": 0}, ["g1", "pamam"]),
            ("pamam_g2_dendrimer", "Generation-2 (G2) PAMAM dendrimer", "slate_blue", "sage_teal", {"gen": 2, "arms": 4, "rot_deg": 0}, ["g2", "pamam"]),
            ("pamam_g3_dendrimer", "Generation-3 (G3) PAMAM dendrimer", "slate_blue", "terracotta", {"gen": 3, "arms": 4, "rot_deg": 0}, ["g3", "pamam"]),
            ("pamam_g4_dendrimer", "Generation-4 (G4) PAMAM dendrimer", "slate_blue", "muted_ochre", {"gen": 4, "arms": 4, "rot_deg": 0}, ["g4", "pamam"]),
            ("pamam_g4_hydroxyl_brain", "G4-OH hydroxyl-terminated CNS dendrimer", "sage_teal", "slate_blue", {"gen": 4, "arms": 4, "rot_deg": 45}, ["cns", "hydroxyl"]),
            ("pamam_g3_drug_host", "G3 dendrimer with encapsulated guest drug", "terracotta", "slate_blue", {"gen": 3, "arms": 4, "guest_cargo": 4}, ["guest_host"]),
            ("ppi_g3_trivalent_dendrimer", "Trivalent-core G3 PPI dendrimer", "dusty_plum", "muted_ochre", {"gen": 3, "arms": 3, "rot_deg": -90}, ["ppi"]),
            ("polylysine_g3_dendrimer", "Poly-L-lysine (PLL) G3 peptide dendrimer", "sage_teal", "terracotta", {"gen": 3, "arms": 3, "rot_deg": -30}, ["pll"]),
            ("polyester_bis_mpa_g3", "Biodegradable bis-MPA polyester dendrimer", "muted_ochre", "terracotta", {"gen": 3, "arms": 4, "rot_deg": 45}, ["bis_mpa"]),
            ("pegylated_g3_dendrimer", "PEGylated stealth G3 dendrimer", "sage_teal", "dusty_plum", {"gen": 3, "arms": 4, "guest_cargo": 2}, ["pegylated"]),
            ("folate_g4_targeted_dendrimer", "Folate-terminated G4 targeting dendrimer", "terracotta", "muted_ochre", {"gen": 4, "arms": 3, "rot_deg": -90}, ["folate"]),
            ("mri_gadolinium_g4_dendrimer", "Gd-DOTA conjugated G4 MRI dendrimer", "lab_graphite", "slate_blue", {"gen": 4, "arms": 4, "rot_deg": 22}, ["mri"]),
            ("sirna_g3_dendriplex", "Cationic G3 dendriplex siRNA carrier", "dusty_plum", "terracotta", {"gen": 3, "arms": 4, "guest_cargo": 4, "rot_deg": 45}, ["dendriplex"]),
            ("glycodendrimer_mannose_g2", "Mannose-terminated G2 glycodendrimer", "sage_teal", "muted_ochre", {"gen": 2, "arms": 3, "rot_deg": -90}, ["glycodendrimer"]),
            ("janus_amphiphilic_dendrimer", "Amphiphilic G2 dendrimer building block", "terracotta", "sage_teal", {"gen": 2, "arms": 4, "rot_deg": 45}, ["amphiphilic"]),
            ("phosphorus_g3_dendrimer", "Phosphorus-core anti-inflammatory dendrimer", "muted_ochre", "slate_blue", {"gen": 3, "arms": 3, "guest_cargo": 3}, ["phosphorus"]),
            ("carbosilane_g2_antiviral", "Carbosilane G2 antiviral dendrimer", "lab_graphite", "sage_teal", {"gen": 2, "arms": 4, "guest_cargo": 2}, ["carbosilane"]),
            ("triazine_g1_scaffold", "Triazine G1 trivalent dendrimer core", "dusty_plum", "sage_teal", {"gen": 1, "arms": 3, "rot_deg": -90}, ["triazine"]),
            ("hyperbranched_polyglycerol", "Hyperbranched polyglycerol (HPG) carrier", "slate_blue", "dusty_plum", {"gen": 4, "arms": 3, "guest_cargo": 3}, ["hpg"]),
        ]),

        # 25. Carbon Nanomaterials (CNT, Graphene Oxide, Fullerene) (19)
        ("carbon_nanomaterial", "proteins-molecules", ["MeSH:D037742", "MeSH:D000077285"], ["carbon_nanotube", "graphene_oxide", "nanomaterial"], [
            ("swcnt_single_wall_tube", "Single-walled carbon nanotube (SWCNT)", "lab_graphite", "slate_blue", {"kind": "swcnt", "functionalized": False}, ["swcnt"]),
            ("swcnt_peg_functionalized", "PEG-functionalized SWCNT NIR-II sensor", "lab_graphite", "terracotta", {"kind": "swcnt", "functionalized": True}, ["nir_ii", "peg"]),
            ("mwcnt_multi_wall_tube", "Multi-walled carbon nanotube (MWCNT)", "lab_graphite", "muted_ochre", {"kind": "mwcnt", "functionalized": False}, ["mwcnt"]),
            ("mwcnt_carboxylated_carrier", "Carboxylated MWCNT drug-delivery tube", "slate_blue", "terracotta", {"kind": "mwcnt", "functionalized": True}, ["carboxylated"]),
            ("graphene_oxide_nanosheet", "Graphene oxide (GO) oxygenated nanosheet", "lab_graphite", "terracotta", {"kind": "graphene_oxide", "functionalized": True}, ["graphene_oxide"]),
            ("reduced_graphene_oxide_rgo", "Reduced graphene oxide (rGO) conductive sheet", "lab_graphite", "slate_blue", {"kind": "graphene_oxide", "functionalized": False}, ["rgo"]),
            ("fullerene_c60_buckyball", "C60 fullerene icosahedral carbon cage", "lab_graphite", "muted_ochre", {"kind": "fullerene", "functionalized": False}, ["c60", "fullerene"]),
            ("fullerene_hydroxylated_ros", "Polyhydroxylated fullerenol ROS scavenger", "slate_blue", "sage_teal", {"kind": "fullerene", "functionalized": True}, ["fullerenol", "antioxidant"]),
            ("swcnt_dna_wrapped_sensor", "ssDNA-wrapped SWCNT optical biosensor", "dusty_plum", "sage_teal", {"kind": "swcnt", "functionalized": True}, ["optical_sensor"]),
            ("go_peg_photothermal_sheet", "PEGylated GO photothermal nanosheet", "terracotta", "muted_ochre", {"kind": "graphene_oxide", "functionalized": True}, ["photothermal"]),
            ("go_hydrogel_reinforcement", "Graphene oxide hydrogel-reinforcing sheet", "sage_teal", "terracotta", {"kind": "graphene_oxide", "functionalized": True}, ["composite"]),
            ("mwcnt_neural_electrode_coat", "MWCNT neural-interface low-impedance coat", "slate_blue", "muted_ochre", {"kind": "mwcnt", "functionalized": False}, ["neural_coat"]),
            ("swcnt_dopamine_nanosensor", "SWCNT catecholamine/dopamine nanosensor", "sage_teal", "terracotta", {"kind": "swcnt", "functionalized": True}, ["dopamine"]),
            ("graphene_fet_channel_sheet", "Pristine graphene bio-FET channel sheet", "slate_blue", "sage_teal", {"kind": "graphene_oxide", "functionalized": False}, ["bio_fet"]),
            ("gadolinium_endofullerene", "Gadolinium-encapsulated endofullerene MRI", "dusty_plum", "muted_ochre", {"kind": "fullerene", "functionalized": True}, ["endofullerene"]),
            ("carbon_nanohorn_cone", "Functionalized carbon nanocarrier cage", "terracotta", "slate_blue", {"kind": "fullerene", "functionalized": True}, ["carbon_cage"]),
            ("go_antimicrobial_blade", "Antibacterial graphene oxide nano-blade", "terracotta", "lab_graphite", {"kind": "graphene_oxide", "functionalized": False}, ["antimicrobial"]),
            ("mwcnt_cardiac_scaffold", "MWCNT conductive cardiac scaffold filler", "dusty_plum", "terracotta", {"kind": "mwcnt", "functionalized": True}, ["cardiac"]),
            ("swcnt_drug_pi_stacking", "Pi-stacked doxorubicin SWCNT carrier", "muted_ochre", "terracotta", {"kind": "swcnt", "functionalized": True}, ["pi_stacking"]),
        ]),

        # 26. DNA Origami Nanostructures (19)
        ("dna_origami_cage", "dna-rna-crispr", ["MeSH:D004247", "MeSH:D053758"], ["dna_origami", "dna_nanotechnology", "nanocage"], [
            ("dna_tetrahedron_cage", "DNA tetrahedral framework nanocarrier", "slate_blue", "terracotta", {"shape": "tetrahedron", "cargo": True}, ["tetrahedron"]),
            ("dna_tetrahedron_empty", "Empty DNA tetrahedron wireframe", "slate_blue", "sage_teal", {"shape": "tetrahedron", "cargo": False}, ["wireframe"]),
            ("dna_origami_barrel_tube", "DNA origami hollow nanotube barrel", "dusty_plum", "muted_ochre", {"shape": "barrel"}, ["nanotube"]),
            ("dna_origami_hinged_box", "Aptamer-gated hinged DNA origami box", "sage_teal", "terracotta", {"shape": "box", "cargo": True}, ["aptamer_lock"]),
            ("dna_origami_octahedron", "Wireframe DNA origami octahedron cage", "slate_blue", "muted_ochre", {"shape": "octahedron", "cargo": True}, ["octahedron"]),
            ("thrombin_dna_nanorobot", "Thrombin-delivering DNA origami nanorobot", "terracotta", "slate_blue", {"shape": "box", "cargo": True}, ["nanorobot"]),
            ("dna_tetrahedron_sirna", "siRNA-loaded DNA tetrahedron carrier", "dusty_plum", "sage_teal", {"shape": "tetrahedron", "cargo": True}, ["sirna"]),
            ("dna_origami_vaccine_cage", "Antigen-arrayed DNA origami vaccine cage", "sage_teal", "terracotta", {"shape": "octahedron", "cargo": True}, ["vaccine"]),
            ("dna_origami_transmembrane_pore", "DNA origami synthetic transmembrane pore", "terracotta", "muted_ochre", {"shape": "barrel"}, ["nanopore"]),
            ("dna_origami_enzyme_cascade", "Enzyme-cascade DNA origami nanoreactor", "muted_ochre", "slate_blue", {"shape": "box", "cargo": True}, ["enzyme_cascade"]),
            ("dna_octahedron_empty", "Empty wireframe DNA octahedron scaffold", "dusty_plum", "slate_blue", {"shape": "octahedron", "cargo": False}, ["scaffold"]),
            ("dna_origami_drug_box_empty", "Open-state DNA origami logic-gated box", "slate_blue", "terracotta", {"shape": "box", "cargo": False}, ["logic_gate"]),
            ("dna_barrel_drug_vault", "DNA origami tubular drug vault", "slate_blue", "terracotta", {"shape": "barrel"}, ["drug_vault"]),
            ("rna_origami_tetrahedron", "Co-transcriptionally folded RNA tetrahedron", "terracotta", "sage_teal", {"shape": "tetrahedron", "cargo": True}, ["rna_origami"]),
            ("dna_origami_gold_template", "Plasmonic gold-templating DNA octahedron", "muted_ochre", "terracotta", {"shape": "octahedron", "cargo": True}, ["plasmonic"]),
            ("dna_origami_lipid_wrapped", "Lipid-bilayer coated DNA octahedron", "sage_teal", "dusty_plum", {"shape": "octahedron", "cargo": True}, ["lipid_coated"]),
            ("dna_tetrahedron_biosensor", "FRET-labeled DNA tetrahedron biosensor", "muted_ochre", "dusty_plum", {"shape": "tetrahedron", "cargo": True}, ["biosensor"]),
            ("dna_origami_crispr_carrier", "Cas9-RNP carrying DNA origami box", "dusty_plum", "terracotta", {"shape": "box", "cargo": True}, ["crispr"]),
            ("dna_origami_barrel_channel", "Cholesterol-anchored DNA barrel channel", "lab_graphite", "slate_blue", {"shape": "barrel"}, ["ion_channel"]),
        ]),

        # 27. Exosomes, EVs & Bacterial OMVs (19) - uses svg_kit.lipid_bilayer!
        ("ev_exosome_omv", "receptors-membranes", ["MeSH:D055354", "MeSH:D000070636"], ["exosome", "extracellular_vesicle", "tetraspanin"], [
            ("exosome_cd63_tetraspanin", "Exosome bilayer with CD63/CD81 tetraspanins", "slate_blue", "terracotta", {"kind": "exosome", "curve": -22.0, "n_cargo": 4}, ["cd63", "cd81"]),
            ("msc_therapeutic_exosome", "MSC-derived regenerative exosome", "sage_teal", "muted_ochre", {"kind": "exosome", "curve": -20.0, "n_cargo": 4}, ["msc_ev"]),
            ("bacterial_omv_lps_vesicle", "Bacterial outer membrane vesicle (OMV)", "terracotta", "muted_ochre", {"kind": "omv", "curve": -22.0, "n_cargo": 3}, ["omv", "lps"]),
            ("engineered_lamp2b_ev", "Lamp2b-targeted engineered exosome", "dusty_plum", "terracotta", {"kind": "engineered_ev", "curve": -22.0, "n_cargo": 4}, ["lamp2b", "engineered_ev"]),
            ("tumor_derived_exosome", "Tumor-derived liquid-biopsy exosome", "terracotta", "dusty_plum", {"kind": "exosome", "curve": -24.0, "n_cargo": 4}, ["liquid_biopsy"]),
            ("mirna_loaded_exosome", "Electroporated miRNA-loaded exosome", "slate_blue", "sage_teal", {"kind": "exosome", "curve": -18.0, "n_cargo": 3}, ["mirna"]),
            ("omv_vaccine_platform", "Bioengineered bacterial OMV vaccine", "sage_teal", "terracotta", {"kind": "omv", "curve": -20.0, "n_cargo": 4}, ["omv_vaccine"]),
            ("hybrid_exosome_liposome", "Exosome-liposome fused hybrid EV", "dusty_plum", "sage_teal", {"kind": "engineered_ev", "curve": -18.0, "n_cargo": 4}, ["hybrid_ev"]),
            ("brain_targeted_rvg_ev", "RVG-peptide brain-targeted exosome", "slate_blue", "dusty_plum", {"kind": "engineered_ev", "curve": -24.0, "n_cargo": 3}, ["bbb", "rvg"]),
            ("plant_derived_exosome_like", "Plant-derived exosome-like nanoparticle", "sage_teal", "muted_ochre", {"kind": "exosome", "curve": -24.0, "n_cargo": 2}, ["plant_ev"]),
            ("milk_derived_oral_ev", "Milk-derived oral-delivery extracellular vesicle", "muted_ochre", "slate_blue", {"kind": "exosome", "curve": -20.0, "n_cargo": 3}, ["oral_ev"]),
            ("cardiac_progenitor_ev", "Cardiac-progenitor cardioprotective EV", "terracotta", "slate_blue", {"kind": "exosome", "curve": -22.0, "n_cargo": 3}, ["cardiac_ev"]),
            ("immune_dc_exosome_mhc", "Dendritic-cell immunostimulatory exosome", "dusty_plum", "muted_ochre", {"kind": "engineered_ev", "curve": -20.0, "n_cargo": 4}, ["dc_ev"]),
            ("gram_negative_omv_toxin", "Gram-negative bacterial OMV with cargo", "muted_ochre", "terracotta", {"kind": "omv", "curve": -24.0, "n_cargo": 4}, ["gram_negative"]),
            ("ev_cd9_surface_marker", "CD9+ small extracellular vesicle (sEV)", "slate_blue", "muted_ochre", {"kind": "exosome", "curve": -16.0, "n_cargo": 4}, ["cd9"]),
            ("ectosome_microvesicle_bud", "Plasma-membrane shed microvesicle/ectosome", "sage_teal", "slate_blue", {"kind": "exosome", "curve": -14.0, "n_cargo": 3}, ["ectosome"]),
            ("synthetic_ev_mimetic", "Cell-extruded nanovesicle EV mimetic", "lab_graphite", "slate_blue", {"kind": "engineered_ev", "curve": -22.0, "n_cargo": 3}, ["ev_mimetic"]),
            ("probiotic_omv_gut_carrier", "Probiotic-derived gut-targeting OMV", "sage_teal", "dusty_plum", {"kind": "omv", "curve": -18.0, "n_cargo": 3}, ["probiotic"]),
            ("crispr_rnp_exosome_carrier", "CRISPR-RNP loaded engineered exosome", "terracotta", "sage_teal", {"kind": "engineered_ev", "curve": -20.0, "n_cargo": 4}, ["crispr_ev"]),
        ]),

        # 28. Osmotic Pumps & Subcutaneous Depot Implants (19)
        ("osmotic_pump_implant", "clinical-medical", ["MeSH:D016503", "MeSH:D019736"], ["osmotic_pump", "implant", "zero_order"], [
            ("zero_order_osmotic_pump", "Zero-order implantable osmotic pump", "slate_blue", "terracotta", {"kind": "osmotic", "piston_x": 54}, ["osmotic"]),
            ("osmotic_pump_late_stage", "Late-stage depleted osmotic pump", "slate_blue", "muted_ochre", {"kind": "osmotic", "piston_x": 70}, ["depleted"]),
            ("osmotic_pump_early_stage", "Freshly implanted osmotic mini-pump", "sage_teal", "terracotta", {"kind": "osmotic", "piston_x": 42}, ["mini_pump"]),
            ("oral_oros_osmotic_tablet", "Push-pull oral osmotic delivery tablet", "muted_ochre", "terracotta", {"kind": "osmotic", "piston_x": 56}, ["oral_osmotic"]),
            ("titanium_osmotic_implant", "Titanium-housing subcutaneous osmotic pump", "lab_graphite", "slate_blue", {"kind": "osmotic", "piston_x": 52}, ["titanium"]),
            ("subcutaneous_plga_depot_rod", "Subcutaneous PLGA sustained-release rod", "slate_blue", "terracotta", {"kind": "depot_rod"}, ["plga_rod"]),
            ("hormonal_elastomer_implant", "Silicone-matrix subcutaneous depot rod", "sage_teal", "muted_ochre", {"kind": "depot_rod"}, ["subdermal"]),
            ("intravitreal_ocular_rod", "Intravitreal biodegradable ocular implant", "dusty_plum", "terracotta", {"kind": "depot_rod"}, ["intravitreal"]),
            ("hiv_prep_long_acting_rod", "Long-acting antiretroviral subdermal rod", "terracotta", "slate_blue", {"kind": "depot_rod"}, ["long_acting"]),
            ("refillable_nanochannel_disc", "Refillable nanochannel subcutaneous port", "slate_blue", "terracotta", {"kind": "reservoir_disc"}, ["nanochannel"]),
            ("intrathecal_implant_disc", "Implantable intrathecal reservoir disc", "lab_graphite", "sage_teal", {"kind": "reservoir_disc"}, ["intrathecal"]),
            ("glioma_wafer_depot_disc", "Intracranial biodegradable chemo wafer", "dusty_plum", "terracotta", {"kind": "reservoir_disc"}, ["wafer", "glioma"]),
            ("islet_encapsulation_disc", "Immunoisolating macroencapsulation disc", "sage_teal", "terracotta", {"kind": "reservoir_disc"}, ["islet_device"]),
            ("osmotic_biologic_pump", "Monoclonal-antibody osmotic pump implant", "dusty_plum", "muted_ochre", {"kind": "osmotic", "piston_x": 50}, ["biologic"]),
            ("pcl_contraceptive_rod", "PCL biodegradable contraceptive depot rod", "muted_ochre", "sage_teal", {"kind": "depot_rod"}, ["pcl"]),
            ("bioresorbable_analgesic_rod", "Post-surgical local analgesic depot rod", "terracotta", "muted_ochre", {"kind": "depot_rod"}, ["analgesic"]),
            ("ocular_punctal_plug_depot", "Sustained-release ophthalmic depot rod", "slate_blue", "sage_teal", {"kind": "depot_rod"}, ["ophthalmic"]),
            ("osmotic_veterinary_pump", "Preclinical implantable osmotic minipump", "terracotta", "sage_teal", {"kind": "osmotic", "piston_x": 58}, ["preclinical"]),
            ("microchip_reservoir_implant", "Multi-reservoir implantable drug disc", "muted_ochre", "slate_blue", {"kind": "reservoir_disc"}, ["reservoir"]),
        ]),

        # 29. Drug Release Kinetics Curves (18)
        ("release_kinetics_curve", "signaling-arrows", ["MeSH:D016503", "MeSH:D004338"], ["release_kinetics", "pharmacokinetics", "drug_delivery"], [
            ("zero_order_linear_release", "Zero-order constant linear release curve", "slate_blue", "terracotta", {"profile": "zero_order", "show_window": True, "compare": False}, ["zero_order"]),
            ("burst_release_curve", "Initial burst-release kinetic profile", "terracotta", "slate_blue", {"profile": "burst", "show_window": True, "compare": False}, ["burst_release"]),
            ("higuchi_diffusion_release", "Higuchi Fickian diffusion (sqrt-t) curve", "sage_teal", "muted_ochre", {"profile": "higuchi", "show_window": True, "compare": False}, ["higuchi"]),
            ("pulsatile_ondemand_release", "Pulsatile on-demand multi-step release", "dusty_plum", "terracotta", {"profile": "pulsatile", "show_window": True, "compare": False}, ["pulsatile"]),
            ("biphasic_burst_sustained", "Biphasic initial-burst + sustained release", "muted_ochre", "slate_blue", {"profile": "biphasic", "show_window": True, "compare": False}, ["biphasic"]),
            ("sigmoidal_delayed_release", "Sigmoidal lag-time delayed release curve", "slate_blue", "sage_teal", {"profile": "sigmoidal", "show_window": True, "compare": False}, ["sigmoidal", "delayed"]),
            ("zero_order_vs_burst_compare", "Zero-order vs. burst release comparison", "sage_teal", "terracotta", {"profile": "zero_order", "show_window": True, "compare": True}, ["comparison"]),
            ("higuchi_vs_burst_compare", "Higuchi diffusion vs. burst comparison", "slate_blue", "terracotta", {"profile": "higuchi", "show_window": True, "compare": True}, ["comparison"]),
            ("pulsatile_vs_burst_compare", "Pulsatile vs. burst release comparison", "dusty_plum", "terracotta", {"profile": "pulsatile", "show_window": False, "compare": True}, ["comparison"]),
            ("sigmoidal_vs_burst_compare", "Sigmoidal erosion vs. burst comparison", "muted_ochre", "terracotta", {"profile": "sigmoidal", "show_window": False, "compare": True}, ["comparison"]),
            ("burst_vs_sustained_compare", "Burst vs. sustained zero-order overlay", "terracotta", "sage_teal", {"profile": "burst", "show_window": True, "compare": True}, ["comparison"]),
            ("biphasic_vs_burst_compare", "Biphasic PLGA vs. burst release overlay", "terracotta", "slate_blue", {"profile": "biphasic", "show_window": False, "compare": True}, ["plga_kinetics"]),
            ("zero_order_no_window", "Clean zero-order cumulative release plot", "sage_teal", "slate_blue", {"profile": "zero_order", "show_window": False, "compare": False}, ["cumulative"]),
            ("higuchi_no_window", "Clean Higuchi matrix-diffusion plot", "lab_graphite", "slate_blue", {"profile": "higuchi", "show_window": False, "compare": False}, ["matrix_diffusion"]),
            ("pulsatile_vaccine_prime_boost", "Single-injection prime-boost pulsatile plot", "slate_blue", "terracotta", {"profile": "pulsatile", "show_window": False, "compare": False}, ["prime_boost"]),
            ("sigmoidal_enteric_release", "Enteric-coated delayed sigmoidal release", "sage_teal", "muted_ochre", {"profile": "sigmoidal", "show_window": True, "compare": False}, ["enteric"]),
            ("biphasic_depot_kinetics", "Subcutaneous depot biphasic release curve", "dusty_plum", "muted_ochre", {"profile": "biphasic", "show_window": True, "compare": False}, ["depot"]),
            ("burst_toxicity_overshoot", "Burst release exceeding therapeutic window", "terracotta", "muted_ochre", {"profile": "burst", "show_window": True, "compare": False}, ["toxicity"]),
        ]),

        # 30. Microneedle Arrays (19)
        ("microneedle_array", "clinical-medical", ["MeSH:D016503", "MeSH:D000072662"], ["microneedle", "transdermal", "patch"], [
            ("dissolving_ha_microneedle", "Dissolving hyaluronic-acid microneedle patch", "slate_blue", "terracotta", {"kind": "dissolving", "n_needles": 4, "skin_layers": True}, ["dissolving"]),
            ("hollow_silicon_microneedle", "Hollow-bore microfluidic microneedle array", "lab_graphite", "slate_blue", {"kind": "hollow", "n_needles": 4, "skin_layers": True}, ["hollow"]),
            ("hydrogel_swellable_mn", "Swellable hydrogel ISF-sampling microneedle", "sage_teal", "muted_ochre", {"kind": "hydrogel", "n_needles": 4, "skin_layers": True}, ["hydrogel_mn", "isf"]),
            ("coated_vaccine_microneedle", "Antigen-coated solid vaccine microneedle", "terracotta", "slate_blue", {"kind": "coated", "n_needles": 4, "skin_layers": True}, ["coated", "vaccine"]),
            ("solid_poke_patch_mn", "Solid stainless/silicon poke-and-patch MN", "lab_graphite", "terracotta", {"kind": "solid", "n_needles": 4, "skin_layers": True}, ["solid"]),
            ("dissolving_mrna_vaccine_mn", "mRNA-LNP dissolving microneedle patch", "dusty_plum", "terracotta", {"kind": "dissolving", "n_needles": 5, "skin_layers": True}, ["mrna_vaccine"]),
            ("insulin_glucose_hydrogel_mn", "Glucose-responsive insulin hydrogel MN", "slate_blue", "sage_teal", {"kind": "hydrogel", "n_needles": 5, "skin_layers": True}, ["insulin"]),
            ("hollow_glass_microinfusion", "Hollow micro-infusion transdermal array", "slate_blue", "terracotta", {"kind": "hollow", "n_needles": 3, "skin_layers": True}, ["infusion"]),
            ("separable_tip_sustained_mn", "Detachable-tip PLGA sustained-release MN", "muted_ochre", "terracotta", {"kind": "dissolving", "n_needles": 3, "skin_layers": True}, ["detachable_tip"]),
            ("coated_peptide_mn_patch", "Peptide-coated rapid-delivery MN array", "sage_teal", "terracotta", {"kind": "coated", "n_needles": 5, "skin_layers": True}, ["peptide"]),
            ("ocular_corneal_microneedle", "Minimally invasive corneal microneedle", "dusty_plum", "sage_teal", {"kind": "solid", "n_needles": 3, "skin_layers": False}, ["ocular"]),
            ("cardiac_patch_microneedle", "Epicardial regenerative microneedle patch", "terracotta", "muted_ochre", {"kind": "hydrogel", "n_needles": 4, "skin_layers": False}, ["cardiac"]),
            ("electrochemical_sensing_mn", "Electrochemical biosensor microneedle array", "lab_graphite", "muted_ochre", {"kind": "coated", "n_needles": 4, "skin_layers": True}, ["biosensor"]),
            ("wound_antimicrobial_mn", "Antibiofilm dissolving wound microneedle", "sage_teal", "terracotta", {"kind": "dissolving", "n_needles": 4, "skin_layers": True}, ["wound"]),
            ("cancer_immunotherapy_mn", "Checkpoint-inhibitor dissolving tumor MN", "terracotta", "dusty_plum", {"kind": "dissolving", "n_needles": 5, "skin_layers": False}, ["immunotherapy"]),
            ("isf_biomarker_hydrogel_mn", "Interstitial-fluid biomarker capture MN", "dusty_plum", "muted_ochre", {"kind": "hydrogel", "n_needles": 3, "skin_layers": True}, ["biomarker"]),
            ("photothermal_nir_mn_patch", "NIR-triggered photothermal microneedle", "terracotta", "slate_blue", {"kind": "coated", "n_needles": 3, "skin_layers": True}, ["photothermal"]),
            ("hollow_bloodless_sampling_mn", "Hollow capillary ISF extraction microneedle", "sage_teal", "slate_blue", {"kind": "hollow", "n_needles": 5, "skin_layers": True}, ["extraction"]),
            ("bare_solid_mn_array", "Standalone solid microneedle array stamp", "slate_blue", "lab_graphite", {"kind": "solid", "n_needles": 5, "skin_layers": False}, ["stamp"]),
        ]),

        # 31. Antibody & Ligand-Targeted Nanoparticles (18)
        ("antibody_targeted_np", "receptors-membranes", ["MeSH:D053758", "MeSH:D000906"], ["targeted_np", "antibody_conjugate", "active_targeting"], [
            ("igg_conjugated_targeted_np", "IgG antibody-conjugated targeting NP", "slate_blue", "terracotta", {"ligand": "antibody", "n_lig": 5}, ["igg"]),
            ("her2_fab_targeted_liposome", "HER2 Fab-targeted immunonanocarrier", "dusty_plum", "terracotta", {"ligand": "antibody", "n_lig": 6}, ["her2", "fab"]),
            ("cd3_tcell_targeted_lnp", "Anti-CD3 T-cell targeting mRNA-LNP", "sage_teal", "terracotta", {"ligand": "antibody", "n_lig": 5}, ["cd3", "t_cell"]),
            ("transferrin_bbb_targeted_np", "Transferrin-receptor BBB-crossing NP", "slate_blue", "sage_teal", {"ligand": "antibody", "n_lig": 4}, ["transferrin", "bbb"]),
            ("aptamer_as1411_targeted_np", "DNA aptamer-conjugated targeting NP", "dusty_plum", "sage_teal", {"ligand": "aptamer", "n_lig": 5}, ["aptamer"]),
            ("psma_aptamer_prostate_np", "PSMA-aptamer targeted polymeric NP", "slate_blue", "muted_ochre", {"ligand": "aptamer", "n_lig": 6}, ["psma"]),
            ("folate_receptor_targeted_np", "Folate-conjugated tumor-targeting NP", "muted_ochre", "terracotta", {"ligand": "folate", "n_lig": 5}, ["folate"]),
            ("rgd_integrin_targeted_np", "cRGD integrin-avb3 targeting nanocarrier", "terracotta", "sage_teal", {"ligand": "folate", "n_lig": 6}, ["rgd", "integrin"]),
            ("galnac_asgpr_liver_np", "Triantennary GalNAc hepatocyte-targeting NP", "sage_teal", "muted_ochre", {"ligand": "folate", "n_lig": 4}, ["galnac", "asgpr"]),
            ("mannose_macrophage_np", "Mannose-decorated macrophage-targeting NP", "terracotta", "slate_blue", {"ligand": "folate", "n_lig": 5}, ["mannose"]),
            ("egfr_scfv_targeted_np", "Anti-EGFR scFv targeting nanoparticle", "slate_blue", "dusty_plum", {"ligand": "antibody", "n_lig": 5}, ["egfr", "scfv"]),
            ("pdl1_immune_checkpoint_np", "Anti-PD-L1 checkpoint-targeting NP", "terracotta", "dusty_plum", {"ligand": "antibody", "n_lig": 6}, ["pd_l1"]),
            ("cd44_ha_coated_targeted_np", "CD44-binding HA-ligand targeting NP", "dusty_plum", "muted_ochre", {"ligand": "aptamer", "n_lig": 4}, ["cd44"]),
            ("bispecific_dual_ligand_np", "Dual-ligand bispecific targeting NP", "sage_teal", "terracotta", {"ligand": "antibody", "n_lig": 6}, ["bispecific"]),
            ("icam1_endothelial_np", "Anti-ICAM-1 inflamed-endothelium NP", "muted_ochre", "slate_blue", {"ligand": "antibody", "n_lig": 4}, ["icam1"]),
            ("vcam1_atherosclerosis_np", "VCAM-1 peptide plaque-targeting NP", "terracotta", "muted_ochre", {"ligand": "aptamer", "n_lig": 5}, ["vcam1"]),
            ("sialic_acid_selectin_np", "Selectin-binding leukocyte-mimetic NP", "lab_graphite", "slate_blue", {"ligand": "folate", "n_lig": 6}, ["selectin"]),
            ("nanobody_vhh_targeted_np", "VHH nanobody-conjugated targeting NP", "sage_teal", "dusty_plum", {"ligand": "aptamer", "n_lig": 6}, ["nanobody"]),
        ]),

        # 32. Endosomal Escape Mechanisms (18)
        ("endosomal_escape", "organelles", ["MeSH:D011992", "MeSH:D053758"], ["endosomal_escape", "intracellular_delivery"], [
            ("proton_sponge_pei_escape", "Proton-sponge osmotic endosomal escape", "slate_blue", "terracotta", {"mech": "proton_sponge"}, ["proton_sponge", "pei"]),
            ("ionizable_lnp_fusion_escape", "Ionizable-lipid HII-phase membrane fusion", "sage_teal", "terracotta", {"mech": "fusion"}, ["membrane_fusion", "lnp"]),
            ("pore_forming_peptide_escape", "Pore-forming peptide endosomal escape", "dusty_plum", "terracotta", {"mech": "pore_escape"}, ["cell_penetrating_peptide"]),
            ("histidine_buffering_escape", "Imidazole/histidine proton-sponge escape", "muted_ochre", "slate_blue", {"mech": "proton_sponge"}, ["histidine"]),
            ("pbae_polymer_endosomal_burst", "PBAE cationic-polymer endosomal rupture", "terracotta", "slate_blue", {"mech": "proton_sponge"}, ["pbae"]),
            ("dope_fusogenic_endosome", "DOPE helper-lipid fusogenic escape", "slate_blue", "muted_ochre", {"mech": "fusion"}, ["dope"]),
            ("melittin_pore_escape", "pH-masked melittin pore-forming escape", "terracotta", "muted_ochre", {"mech": "pore_escape"}, ["melittin"]),
            ("gal8_endosomal_damage_sensor", "Endosomal rupture & mRNA cytosolic release", "dusty_plum", "sage_teal", {"mech": "proton_sponge"}, ["mrna_release"]),
            ("saponin_endosomal_escape", "Glycoside/saponin-enhanced pore escape", "sage_teal", "muted_ochre", {"mech": "pore_escape"}, ["saponin"]),
            ("exosome_backfusion_escape", "Exosome endosomal back-fusion delivery", "slate_blue", "sage_teal", {"mech": "fusion"}, ["exosome"]),
            ("photochemical_pci_escape", "Photochemical internalization (PCI) escape", "dusty_plum", "muted_ochre", {"mech": "pore_escape"}, ["pci"]),
            ("chloroquine_lysosomotropic", "Lysosomotropic osmotic-swelling escape", "lab_graphite", "terracotta", {"mech": "proton_sponge"}, ["lysosomotropic"]),
            ("viral_ha2_fusogenic_escape", "HA2-mimetic fusogenic peptide escape", "terracotta", "sage_teal", {"mech": "fusion"}, ["ha2"]),
            ("dendrimer_proton_sponge", "PAMAM dendrimer proton-sponge escape", "slate_blue", "dusty_plum", {"mech": "proton_sponge"}, ["dendrimer"]),
            ("sirna_cytosolic_release", "Endosomal fusion & siRNA RISC delivery", "muted_ochre", "terracotta", {"mech": "fusion"}, ["sirna"]),
            ("crispr_rnp_endosomal_escape", "Cas9-RNP pore-mediated endosomal escape", "slate_blue", "terracotta", {"mech": "pore_escape"}, ["crispr"]),
            ("ph_responsive_micelle_escape", "Endosomal-pH disassembly & escape", "sage_teal", "dusty_plum", {"mech": "proton_sponge"}, ["micelle"]),
            ("chitosan_endosomal_escape", "Chitosan polyplex endosomal escape", "muted_ochre", "sage_teal", {"mech": "pore_escape"}, ["chitosan"]),
        ]),

        # 33. EPR Tumor Accumulation & Stimuli-Triggered Release (18)
        ("epr_stimuli_release", "clinical-medical", ["MeSH:D053758", "MeSH:D016503"], ["epr_effect", "stimuli_responsive", "drug_release"], [
            ("epr_tumor_extravasation", "EPR leaky tumor-vasculature extravasation", "slate_blue", "sage_teal", {"mode": "epr"}, ["epr"]),
            ("epr_liposome_accumulation", "Stealth liposome EPR tumor accumulation", "dusty_plum", "muted_ochre", {"mode": "epr"}, ["liposome"]),
            ("epr_lnp_solid_tumor", "mRNA-LNP tumor-microenvironment extravasation", "sage_teal", "slate_blue", {"mode": "epr"}, ["lnp"]),
            ("epr_vascular_normalization", "Normalized tumor-endothelium NP transport", "muted_ochre", "slate_blue", {"mode": "epr"}, ["vascular"]),
            ("nir_laser_photothermal_release", "NIR 808 nm laser-triggered payload release", "slate_blue", "terracotta", {"mode": "nir_laser"}, ["nir", "photothermal"]),
            ("nir_ii_deep_tissue_release", "NIR-II 1064 nm deep-tissue phototrigger", "dusty_plum", "terracotta", {"mode": "nir_laser"}, ["nir_ii"]),
            ("pdt_light_triggered_carrier", "Photodynamic ROS-triggered carrier burst", "sage_teal", "terracotta", {"mode": "nir_laser"}, ["pdt"]),
            ("upconversion_light_release", "Upconversion nanoparticle NIR-UV release", "slate_blue", "dusty_plum", {"mode": "nir_laser"}, ["ucnp"]),
            ("hifu_ultrasound_release", "Focused-ultrasound (FUS) triggered release", "slate_blue", "sage_teal", {"mode": "ultrasound"}, ["fus", "ultrasound"]),
            ("sonodynamic_cavitation_burst", "Acoustic cavitation microbubble-NP release", "sage_teal", "terracotta", {"mode": "ultrasound"}, ["cavitation"]),
            ("bbb_fus_ultrasound_delivery", "FUS-mediated BBB opening & NP delivery", "dusty_plum", "slate_blue", {"mode": "ultrasound"}, ["bbb", "fus"]),
            ("echogenic_liposome_us_burst", "Ultrasound-triggered echogenic liposome", "muted_ochre", "slate_blue", {"mode": "ultrasound"}, ["echogenic"]),
            ("amf_magnetic_hyperthermia", "Alternating magnetic field (AMF) release", "lab_graphite", "terracotta", {"mode": "magnetic_amf"}, ["amf", "magnetic"]),
            ("magnetothermal_spion_burst", "Magnetothermal SPION-liposome drug burst", "slate_blue", "muted_ochre", {"mode": "magnetic_amf"}, ["magnetothermal"]),
            ("magnetic_field_guided_release", "Remote magnetic-actuated depot release", "sage_teal", "muted_ochre", {"mode": "magnetic_amf"}, ["magnetic_actuation"]),
            ("xray_radiotherapy_triggered", "X-ray triggered radiosensitizing release", "lab_graphite", "dusty_plum", {"mode": "nir_laser"}, ["radiotherapy"]),
            ("thermosensitive_hifu_chemo", "HIFU hyperthermia-triggered chemo release", "terracotta", "muted_ochre", {"mode": "ultrasound"}, ["hyperthermia"]),
            ("magneto_mechanical_cell_lysis", "Low-frequency magnetic-torque NP actuation", "dusty_plum", "terracotta", {"mode": "magnetic_amf"}, ["magneto_mechanical"]),
        ]),

        # 34. Epidermal Serpentine Wearable Sensors (19)
        ("epidermal_serpentine_sensor", "clinical-medical", ["MeSH:D015374", "MeSH:D000076251"], ["wearable", "epidermal_electronics", "serpentine"], [
            ("epidermal_ecg_serpentine", "Skin-conformal serpentine epidermal ECG patch", "slate_blue", "muted_ochre", {"layout": "island_bridge", "loops": 3}, ["ecg"]),
            ("epidermal_emg_stretchable", "Stretchable island-bridge sEMG sensor", "sage_teal", "muted_ochre", {"layout": "island_bridge", "loops": 4}, ["emg"]),
            ("epidermal_eeg_forehead", "Ultrathin epidermal forehead EEG tattoo", "dusty_plum", "muted_ochre", {"layout": "island_bridge", "loops": 3}, ["eeg"]),
            ("epidermal_temp_rtd_patch", "Conformal thermal-mapping skin patch", "terracotta", "muted_ochre", {"layout": "island_bridge", "loops": 2}, ["temperature"]),
            ("epidermal_strain_gauge_patch", "Elastomeric serpentine joint strain sensor", "lab_graphite", "terracotta", {"layout": "island_bridge", "loops": 4}, ["strain"]),
            ("nfc_battery_free_skin_patch", "Battery-free NFC wireless epidermal sensor", "slate_blue", "muted_ochre", {"layout": "nfc_coil"}, ["nfc", "wireless"]),
            ("nfc_uv_dosimeter_patch", "Wireless NFC wearable UV dosimeter", "dusty_plum", "muted_ochre", {"layout": "nfc_coil"}, ["uv_dosimeter"]),
            ("nfc_neonatal_vitals_patch", "NICU wireless neonatal vitals skin patch", "sage_teal", "terracotta", {"layout": "nfc_coil"}, ["neonatal"]),
            ("nfc_pulse_oximeter_patch", "Wireless NFC epidermal PPG/SpO2 patch", "terracotta", "muted_ochre", {"layout": "nfc_coil"}, ["ppg", "spo2"]),
            ("sweat_microfluidic_patch", "Microfluidic epidermal sweat-sensing patch", "slate_blue", "terracotta", {"layout": "sweat_patch"}, ["sweat"]),
            ("sweat_lactate_electrolyte", "Wearable sweat lactate & Na+/K+ patch", "sage_teal", "muted_ochre", {"layout": "sweat_patch"}, ["lactate"]),
            ("sweat_cortisol_stress_patch", "Electrochemical sweat cortisol stress patch", "dusty_plum", "terracotta", {"layout": "sweat_patch"}, ["cortisol"]),
            ("sweat_glucose_noninvasive", "Non-invasive sweat glucose biosensor patch", "muted_ochre", "slate_blue", {"layout": "sweat_patch"}, ["glucose"]),
            ("sweat_cystic_fibrosis_cl", "Colorimetric sweat-chloride CF patch", "terracotta", "slate_blue", {"layout": "sweat_patch"}, ["chloride"]),
            ("liquid_metal_egain_patch", "Liquid-metal EGaIn stretchable skin circuit", "lab_graphite", "slate_blue", {"layout": "island_bridge", "loops": 3}, ["liquid_metal"]),
            ("graphene_electronic_tattoo", "Ultrathin graphene e-tattoo biopotential", "lab_graphite", "sage_teal", {"layout": "island_bridge", "loops": 2}, ["e_tattoo"]),
            ("hydrogel_electrode_patch", "Conductive hydrogel-interface ECG patch", "sage_teal", "slate_blue", {"layout": "island_bridge", "loops": 3}, ["hydrogel_electrode"]),
            ("ble_wireless_biopatch", "Bluetooth low-energy ambulatory biopatch", "lab_graphite", "muted_ochre", {"layout": "nfc_coil"}, ["ble"]),
            ("wound_ph_smart_bandage", "Smart serpentine wound-pH monitoring patch", "terracotta", "sage_teal", {"layout": "sweat_patch"}, ["smart_bandage"]),
        ]),

        # 35. Neural Probes & Brain-Machine Interfaces (19)
        ("neural_probe_interface", "clinical-medical", ["MeSH:D004567", "MeSH:D062207"], ["neural_probe", "bci", "bioelectronics"], [
            ("silicon_multisite_shank", "High-density multi-site silicon neural shank", "slate_blue", "terracotta", {"kind": "shank", "n_sites": 6}, ["silicon_probe"]),
            ("polyimide_flexible_shank", "Flexible polyimide intracortical neural probe", "muted_ochre", "terracotta", {"kind": "shank", "n_sites": 8}, ["flexible_probe"]),
            ("utah_microelectrode_array", "Utah 3D intracortical microelectrode array", "lab_graphite", "muted_ochre", {"kind": "utah_array"}, ["utah_array"]),
            ("utah_iridium_oxide_array", "IrOx-coated Utah stimulation needle array", "slate_blue", "terracotta", {"kind": "utah_array"}, ["irox"]),
            ("injectable_mesh_neural_lace", "Injectable ultra-flexible mesh neural lace", "sage_teal", "terracotta", {"kind": "neural_lace"}, ["neural_lace"]),
            ("subdural_ecog_electrode_grid", "Subdural flexible ECoG cortical grid", "slate_blue", "muted_ochre", {"kind": "ecog_grid"}, ["ecog"]),
            ("high_density_micro_ecog", "High-density micro-ECoG speech BCI array", "dusty_plum", "muted_ochre", {"kind": "ecog_grid"}, ["micro_ecog"]),
            ("pedot_coated_neural_shank", "PEDOT:PSS low-impedance neural shank", "dusty_plum", "sage_teal", {"kind": "shank", "n_sites": 6}, ["pedot"]),
            ("deep_brain_stimulation_lead", "Directional deep-brain stimulation (DBS) lead", "lab_graphite", "slate_blue", {"kind": "shank", "n_sites": 4}, ["dbs"]),
            ("hydrogel_coated_neural_probe", "Soft hydrogel-sheathed neural shank probe", "sage_teal", "muted_ochre", {"kind": "shank", "n_sites": 6}, ["hydrogel_coat"]),
            ("spinal_epidural_paddle_grid", "Spinal epidural stimulation electrode grid", "terracotta", "muted_ochre", {"kind": "ecog_grid"}, ["spinal_cord"]),
            ("peripheral_nerve_cuff_mesh", "Conformal peripheral-nerve mesh interface", "dusty_plum", "sage_teal", {"kind": "neural_lace"}, ["peripheral_nerve"]),
            ("retinal_prosthesis_grid", "Epiretinal microelectrode prosthesis grid", "sage_teal", "terracotta", {"kind": "ecog_grid"}, ["retinal"]),
            ("carbon_fiber_microthread", "Ultrathin carbon-fiber neural recording probe", "lab_graphite", "terracotta", {"kind": "shank", "n_sites": 5}, ["carbon_fiber"]),
            ("endovascular_stent_electrode", "Endovascular stent-electrode neural mesh", "terracotta", "slate_blue", {"kind": "neural_lace"}, ["endovascular"]),
            ("organoid_mesh_biointerface", "3D brain-organoid integrated mesh sensor", "slate_blue", "dusty_plum", {"kind": "neural_lace"}, ["organoid"]),
            ("bioresorbable_ecog_array", "Bioresorbable transient ECoG cortical grid", "muted_ochre", "slate_blue", {"kind": "ecog_grid"}, ["bioresorbable"]),
            ("multimodal_chem_neural_shank", "Electrochemical dopamine-sensing neural shank", "terracotta", "sage_teal", {"kind": "shank", "n_sites": 7}, ["dopamine"]),
            ("paraxylylene_utah_array", "Poly(p-xylylene)-insulated penetrating needle array", "dusty_plum", "slate_blue", {"kind": "utah_array"}, ["penetrating"]),
        ]),

        # 36. Organic Electrochemical Transistors (OECT) & Bio-FETs (18)
        ("oect_biosensor", "labware-assays", ["MeSH:D015374", "NCIT:C17204"], ["oect", "bio_fet", "biosensor"], [
            ("pedot_pss_oect_transistor", "PEDOT:PSS organic electrochemical transistor", "slate_blue", "terracotta", {"gate_style": "top", "ions": 4}, ["pedot_pss"]),
            ("aptamer_gated_oect_sensor", "Aptamer-functionalized gate OECT biosensor", "dusty_plum", "terracotta", {"gate_style": "aptamer_gate", "ions": 4}, ["aptamer"]),
            ("planar_gate_oect_chip", "Planar side-gated microfluidic OECT", "sage_teal", "terracotta", {"gate_style": "planar", "ions": 4}, ["planar_gate"]),
            ("enzyme_glucose_oect", "GOx-functionalized glucose OECT sensor", "slate_blue", "sage_teal", {"gate_style": "aptamer_gate", "ions": 5}, ["glucose"]),
            ("lactate_wearable_oect", "Sweat lactate-oxidase OECT biosensor", "sage_teal", "muted_ochre", {"gate_style": "top", "ions": 5}, ["lactate"]),
            ("n_type_accumulation_oect", "n-Type accumulation-mode OECT channel", "terracotta", "slate_blue", {"gate_style": "top", "ions": 4}, ["n_type"]),
            ("ion_selective_oect_k_na", "Ion-selective membrane K+/Na+ OECT", "muted_ochre", "slate_blue", {"gate_style": "planar", "ions": 5}, ["ion_selective"]),
            ("neuromorphic_synaptic_oect", "Bio-inspired synaptic neuromorphic OECT", "dusty_plum", "sage_teal", {"gate_style": "top", "ions": 3}, ["neuromorphic"]),
            ("cytokine_immuno_oect", "Antibody-gated cytokine immunoassay OECT", "terracotta", "dusty_plum", {"gate_style": "aptamer_gate", "ions": 3}, ["cytokine"]),
            ("viral_antigen_oect_rapid", "Nanobody-gated viral-antigen OECT sensor", "slate_blue", "dusty_plum", {"gate_style": "aptamer_gate", "ions": 4}, ["viral_sensor"]),
            ("graphene_liquid_gate_fet", "Liquid-gated graphene bio-FET sensor", "lab_graphite", "slate_blue", {"gate_style": "top", "ions": 4}, ["graphene_fet"]),
            ("silicon_nanowire_biofet", "Silicon nanowire (SiNW) label-free bio-FET", "lab_graphite", "terracotta", {"gate_style": "aptamer_gate", "ions": 3}, ["sinw_fet"]),
            ("ecg_amplifying_oect", "Skin-conformal ECG-amplifying OECT", "terracotta", "sage_teal", {"gate_style": "planar", "ions": 3}, ["ecg_amp"]),
            ("cell_barrier_teer_oect", "Epithelial barrier TEER-monitoring OECT", "sage_teal", "slate_blue", {"gate_style": "top", "ions": 3}, ["teer"]),
            ("dopamine_neurotransmitter_oect", "Dopamine-oxidizing neural OECT sensor", "dusty_plum", "muted_ochre", {"gate_style": "planar", "ions": 4}, ["dopamine"]),
            ("cortisol_mip_oect", "Molecularly imprinted cortisol OECT", "muted_ochre", "terracotta", {"gate_style": "aptamer_gate", "ions": 4}, ["cortisol"]),
            ("vertical_voect_high_gm", "High-transconductance vertical vOECT", "slate_blue", "muted_ochre", {"gate_style": "planar", "ions": 5}, ["vertical_oect"]),
            ("stretchable_elastomer_oect", "Intrinsically stretchable elastomeric OECT", "sage_teal", "dusty_plum", {"gate_style": "planar", "ions": 3}, ["stretchable"]),
        ]),

        # 37. Closed-Loop CGM-Insulin Patches & Bioresorbable Transient Electronics (18)
        ("closed_loop_patch", "clinical-medical", ["MeSH:D015374", "MeSH:D016503"], ["closed_loop", "transient_electronics", "bioelectronics"], [
            ("closed_loop_cgm_insulin", "Closed-loop CGM + insulin artificial pancreas", "slate_blue", "terracotta", {"mode": "closed_loop"}, ["cgm", "insulin"]),
            ("closed_loop_epilepsy_patch", "Closed-loop seizure-detection & drug patch", "dusty_plum", "terracotta", {"mode": "closed_loop"}, ["epilepsy"]),
            ("closed_loop_wound_theranostic", "Closed-loop smart antimicrobial wound patch", "sage_teal", "terracotta", {"mode": "closed_loop"}, ["smart_wound"]),
            ("closed_loop_cardiac_pacing", "Closed-loop arrhythmia sensing-pacing patch", "terracotta", "slate_blue", {"mode": "closed_loop"}, ["cardiac_pacing"]),
            ("closed_loop_pain_analgesic", "Closed-loop biomarker-triggered analgesic", "muted_ochre", "slate_blue", {"mode": "closed_loop"}, ["analgesic"]),
            ("closed_loop_glucagon_dual", "Bihormonal insulin-glucagon closed-loop patch", "slate_blue", "sage_teal", {"mode": "closed_loop"}, ["bihormonal"]),
            ("closed_loop_heparin_coag", "Thrombin-sensing closed-loop heparin patch", "terracotta", "muted_ochre", {"mode": "closed_loop"}, ["anticoagulant"]),
            ("closed_loop_neuro_stim", "Closed-loop neural sensing-stimulation patch", "dusty_plum", "sage_teal", {"mode": "closed_loop"}, ["neurostimulation"]),
            ("closed_loop_opioid_naloxone", "Overdose-detecting closed-loop naloxone patch", "lab_graphite", "terracotta", {"mode": "closed_loop"}, ["naloxone"]),
            ("transient_mg_silk_circuit", "Bioresorbable magnesium-on-silk transient circuit", "slate_blue", "muted_ochre", {"mode": "transient"}, ["magnesium", "silk"]),
            ("transient_si_nanomembrane", "Hydrolyzable silicon nanomembrane electronics", "lab_graphite", "slate_blue", {"mode": "transient"}, ["silicon_nm"]),
            ("transient_cardiac_pacemaker", "Bioresorbable leadless temporary pacemaker", "terracotta", "muted_ochre", {"mode": "transient"}, ["pacemaker"]),
            ("transient_icp_brain_sensor", "Bioresorbable intracranial pressure sensor", "dusty_plum", "sage_teal", {"mode": "transient"}, ["icp_sensor"]),
            ("transient_nerve_regenerator", "Bioresorbable wireless nerve stimulator", "sage_teal", "terracotta", {"mode": "transient"}, ["nerve_regen"]),
            ("transient_mo_plga_heater", "Molybdenum-PLGA transient thermal therapy", "muted_ochre", "terracotta", {"mode": "transient"}, ["molybdenum"]),
            ("transient_zn_bio_battery", "Bioresorbable zinc-air transient biobattery", "sage_teal", "slate_blue", {"mode": "transient"}, ["biobattery"]),
            ("transient_optical_waveguide", "Bioresorbable PLGA optical waveguide sensor", "slate_blue", "dusty_plum", {"mode": "transient"}, ["waveguide"]),
            ("transient_rf_drug_valve", "Bioresorbable RF-triggered drug release valve", "terracotta", "slate_blue", {"mode": "transient"}, ["rf_trigger"]),
        ]),

        # 38. Piezoelectric Nanogenerators & Optogenetic Micro-LED Implants (18)
        ("piezo_optogenetic_implant", "clinical-medical", ["MeSH:D062207", "MeSH:D015374"], ["optogenetics", "piezoelectric", "implant"], [
            ("wireless_optogenetic_uled", "Wireless RF-powered optogenetic micro-LED", "slate_blue", "muted_ochre", {"mode": "optogenetic"}, ["micro_led", "chr2"]),
            ("blue_470nm_chr2_implant", "470 nm ChR2 cortical optogenetic implant", "slate_blue", "sage_teal", {"mode": "optogenetic"}, ["470nm"]),
            ("amber_590nm_halorhodopsin", "590 nm inhibitory optogenetic neural probe", "muted_ochre", "terracotta", {"mode": "optogenetic"}, ["590nm", "inhibitory"]),
            ("red_630nm_deep_opto_probe", "630 nm red-shifted deep-brain opto-implant", "terracotta", "muted_ochre", {"mode": "optogenetic"}, ["630nm"]),
            ("spinal_epidural_opto_implant", "Flexible spinal-cord optogenetic micro-LED", "dusty_plum", "slate_blue", {"mode": "optogenetic"}, ["spinal"]),
            ("bladder_closed_loop_opto", "Peripheral bladder optogenetic neuromodulator", "sage_teal", "muted_ochre", {"mode": "optogenetic"}, ["peripheral"]),
            ("cardiac_optogenetic_pacer", "Wireless cardiac optogenetic pacing implant", "terracotta", "slate_blue", {"mode": "optogenetic"}, ["cardiac_opto"]),
            ("dual_color_opto_photometry", "Fiberless optogenetics + photometry probe", "dusty_plum", "terracotta", {"mode": "optogenetic"}, ["photometry"]),
            ("cochlear_optogenetic_array", "Optical cochlear micro-LED neural implant", "lab_graphite", "slate_blue", {"mode": "optogenetic"}, ["cochlear"]),
            ("piezo_pvdf_nanogenerator", "Flexible PVDF piezoelectric nanogenerator", "slate_blue", "terracotta", {"mode": "piezo"}, ["peng", "pvdf"]),
            ("piezo_plla_biodegradable", "Biodegradable PLLA piezo bone stimulator", "sage_teal", "terracotta", {"mode": "piezo"}, ["plla", "bone"]),
            ("piezo_cardiac_harvester", "Heartbeat-powered implantable PENG harvester", "terracotta", "slate_blue", {"mode": "piezo"}, ["energy_harvesting"]),
            ("piezo_zno_nanowire_peng", "ZnO-nanowire flexible piezoelectric film", "muted_ochre", "slate_blue", {"mode": "piezo"}, ["zno"]),
            ("piezo_batio3_composite_peng", "BaTiO3-elastomer ultrasound piezo generator", "dusty_plum", "muted_ochre", {"mode": "piezo"}, ["batio3"]),
            ("teng_triboelectric_implant", "Implantable triboelectric nanogenerator (TENG)", "lab_graphite", "terracotta", {"mode": "piezo"}, ["teng"]),
            ("piezo_cartilage_bioreactor", "Piezoelectric cartilage-stimulating scaffold", "sage_teal", "muted_ochre", {"mode": "piezo"}, ["cartilage"]),
            ("piezo_nerve_conduit_gen", "Self-powered piezoelectric nerve conduit", "dusty_plum", "sage_teal", {"mode": "piezo"}, ["nerve"]),
            ("piezo_wound_e_field_patch", "Motion-powered piezoelectric wound bandage", "terracotta", "sage_teal", {"mode": "piezo"}, ["wound_healing"]),
        ]),

        # 39. Microfluidic Droplet Generators & Quake Valves (18)
        ("microfluidic_droplet_valve", "labware-assays", ["MeSH:D044085", "NCIT:C70667"], ["microfluidics", "droplet", "microvalve"], [
            ("flow_focusing_droplet_gen", "Flow-focusing monodisperse droplet generator", "slate_blue", "terracotta", {"mode": "flow_focusing"}, ["flow_focusing"]),
            ("t_junction_droplet_chip", "T-junction microfluidic droplet generator", "sage_teal", "terracotta", {"mode": "t_junction"}, ["t_junction"]),
            ("quake_pneumatic_microvalve", "Quake elastomeric pneumatic microvalve", "slate_blue", "muted_ochre", {"mode": "quake_valve"}, ["quake_valve"]),
            ("single_cell_encap_droplet", "Single-cell hydrogel bead droplet chip", "dusty_plum", "sage_teal", {"mode": "flow_focusing"}, ["single_cell"]),
            ("double_emulsion_droplet_gen", "W/O/W double-emulsion flow-focusing chip", "terracotta", "slate_blue", {"mode": "flow_focusing"}, ["double_emulsion"]),
            ("microgel_droplet_generator", "Microfluidic granular microgel generator", "sage_teal", "muted_ochre", {"mode": "flow_focusing"}, ["microgel"]),
            ("lnp_hydrodynamic_focusing", "Hydrodynamic flow-focusing LNP synthesizer", "slate_blue", "dusty_plum", {"mode": "flow_focusing"}, ["lnp_synthesis"]),
            ("ddpcr_t_junction_partition", "Digital-PCR T-junction droplet partitioner", "slate_blue", "terracotta", {"mode": "t_junction"}, ["ddpcr"]),
            ("alginate_bead_t_junction", "Alginate microbead T-junction generator", "sage_teal", "slate_blue", {"mode": "t_junction"}, ["alginate_bead"]),
            ("organoid_ecm_droplet", "Organoid-encapsulating T-junction droplet", "dusty_plum", "muted_ochre", {"mode": "t_junction"}, ["organoid"]),
            ("plga_microsphere_t_junction", "Monodisperse PLGA microsphere T-junction", "muted_ochre", "terracotta", {"mode": "t_junction"}, ["plga_microsphere"]),
            ("liposome_microfluidic_focus", "Microfluidic flow-focusing liposome chip", "terracotta", "sage_teal", {"mode": "flow_focusing"}, ["liposome"]),
            ("pdms_peristaltic_quake_valve", "Multilayer PDMS Quake peristaltic valve", "sage_teal", "terracotta", {"mode": "quake_valve"}, ["pdms"]),
            ("high_throughput_valve_mux", "Microfluidic multiplexer pneumatic valve", "lab_graphite", "slate_blue", {"mode": "quake_valve"}, ["multiplexer"]),
            ("cell_trap_quake_valve", "Actuated pneumatic single-cell trap valve", "dusty_plum", "terracotta", {"mode": "quake_valve"}, ["cell_trap"]),
            ("reagent_metering_valve", "Automated reagent-metering microvalve", "muted_ochre", "slate_blue", {"mode": "quake_valve"}, ["metering"]),
            ("normally_closed_microvalve", "Elastomeric normally-closed microvalve", "terracotta", "slate_blue", {"mode": "quake_valve"}, ["normally_closed"]),
            ("sperm_oocyte_droplet_chip", "Microfluidic embryo-culture droplet chip", "muted_ochre", "sage_teal", {"mode": "t_junction"}, ["culture"]),
        ]),

        # 40. Microfluidic Mixers, Inertial Spiral Sorters & DLD Pillar Arrays (18)
        ("microfluidic_mixer_sorter", "labware-assays", ["MeSH:D044085", "NCIT:C70667"], ["microfluidics", "cell_sorting", "micromixer"], [
            ("herringbone_lnp_micromixer", "Staggered herringbone LNP micromixer", "slate_blue", "terracotta", {"mode": "herringbone"}, ["herringbone", "lnp"]),
            ("herringbone_chaotic_advect", "Chaotic-advection herringbone micromixer", "sage_teal", "muted_ochre", {"mode": "herringbone"}, ["chaotic_mixing"]),
            ("herringbone_ctc_capture", "Antibody-coated herringbone CTC capture", "terracotta", "slate_blue", {"mode": "herringbone"}, ["ctc"]),
            ("herringbone_ev_immuno_chip", "Herringbone microfluidic exosome capture", "dusty_plum", "sage_teal", {"mode": "herringbone"}, ["ev_capture"]),
            ("herringbone_polymer_nanoppt", "Flash nanoprecipitation herringbone mixer", "muted_ochre", "slate_blue", {"mode": "herringbone"}, ["nanoprecipitation"]),
            ("herringbone_reagent_diluter", "Microfluidic assay herringbone micromixer", "lab_graphite", "slate_blue", {"mode": "herringbone"}, ["assay"]),
            ("inertial_spiral_ctc_sorter", "Inertial spiral CTC blood-cell sorter", "slate_blue", "terracotta", {"mode": "spiral_sorter"}, ["inertial", "spiral"]),
            ("dean_flow_fractionation", "Dean-flow fractionation spiral microchannel", "sage_teal", "terracotta", {"mode": "spiral_sorter"}, ["dean_flow"]),
            ("spiral_stem_cell_sorter", "Label-free spiral stem-cell size sorter", "dusty_plum", "muted_ochre", {"mode": "spiral_sorter"}, ["stem_cell"]),
            ("spiral_plasma_separation", "Inertial spiral blood-plasma separator", "terracotta", "slate_blue", {"mode": "spiral_sorter"}, ["plasma"]),
            ("spiral_bacteria_sepsis_sort", "Spiral inertial pathogen-from-blood sorter", "muted_ochre", "terracotta", {"mode": "spiral_sorter"}, ["sepsis"]),
            ("spiral_microalgae_concentrator", "High-throughput spiral particle concentrator", "lab_graphite", "sage_teal", {"mode": "spiral_sorter"}, ["concentrator"]),
            ("dld_pillar_array_sorter", "Deterministic lateral displacement (DLD) array", "slate_blue", "terracotta", {"mode": "dld_pillars"}, ["dld", "pillar_array"]),
            ("nano_dld_exosome_sorter", "Nano-DLD pillar array exosome sorter", "dusty_plum", "terracotta", {"mode": "dld_pillars"}, ["nano_dld", "exosome"]),
            ("dld_ctc_blood_enrichment", "DLD circulating tumor cell enrichment chip", "terracotta", "sage_teal", {"mode": "dld_pillars"}, ["ctc"]),
            ("dld_wbc_rbc_fractionator", "DLD leukocyte/erythrocyte blood sorter", "sage_teal", "terracotta", {"mode": "dld_pillars"}, ["hematology"]),
            ("dld_platelet_isolation", "DLD gentle platelet-isolation pillar array", "muted_ochre", "slate_blue", {"mode": "dld_pillars"}, ["platelet"]),
            ("dld_parasite_trypanosome", "DLD microfluidic parasite diagnostic chip", "lab_graphite", "terracotta", {"mode": "dld_pillars"}, ["diagnostic"]),
        ]),

        # 41. Organ-on-Chip Microphysiological Systems (18)
        ("organ_on_chip", "cells-immune", ["MeSH:D044085", "MeSH:D023822"], ["organ_on_chip", "microphysiological", "mps"], [
            ("lung_on_chip_alveolar", "Breathing alveolar-capillary lung-on-chip", "slate_blue", "terracotta", {"vacuum": True, "n_cells": 4, "organ": "lung"}, ["lung_on_chip"]),
            ("gut_on_chip_peristaltic", "Peristaltic villus-mimetic gut-on-chip", "sage_teal", "terracotta", {"vacuum": True, "n_cells": 4, "organ": "gut"}, ["gut_on_chip"]),
            ("bbb_on_chip_neurovascular", "Blood-brain barrier (BBB) neurovascular chip", "dusty_plum", "terracotta", {"vacuum": False, "n_cells": 5, "organ": "bbb"}, ["bbb_on_chip"]),
            ("liver_sinusoid_on_chip", "Hepatic sinusoid-biliary liver-on-chip", "muted_ochre", "terracotta", {"vacuum": False, "n_cells": 4, "organ": "liver"}, ["liver_on_chip"]),
            ("kidney_proximal_tubule_chip", "Renal proximal-tubule kidney-on-chip", "slate_blue", "muted_ochre", {"vacuum": False, "n_cells": 5, "organ": "gut"}, ["kidney_on_chip"]),
            ("kidney_glomerulus_stretch", "Stretchable podocyte glomerulus-on-chip", "dusty_plum", "sage_teal", {"vacuum": True, "n_cells": 4, "organ": "lung"}, ["glomerulus"]),
            ("heart_on_chip_contractile", "Cyclic-stretch contractile heart-on-chip", "terracotta", "slate_blue", {"vacuum": True, "n_cells": 4, "organ": "lung"}, ["heart_on_chip"]),
            ("placenta_barrier_on_chip", "Maternal-fetal placental-barrier chip", "terracotta", "dusty_plum", {"vacuum": False, "n_cells": 5, "organ": "lung"}, ["placenta_chip"]),
            ("skin_on_chip_barrier", "Full-thickness vascularized skin-on-chip", "muted_ochre", "sage_teal", {"vacuum": False, "n_cells": 4, "organ": "gut"}, ["skin_on_chip"]),
            ("tumor_vasculature_on_chip", "Tumor-microenvironment extravasation chip", "terracotta", "muted_ochre", {"vacuum": False, "n_cells": 4, "organ": "bbb"}, ["tumor_on_chip"]),
            ("bone_marrow_niche_chip", "Hematopoietic bone-marrow niche-on-chip", "lab_graphite", "terracotta", {"vacuum": False, "n_cells": 4, "organ": "lung"}, ["bone_marrow"]),
            ("airway_bronchiole_chip", "Ciliated mucociliary airway-on-chip", "slate_blue", "sage_teal", {"vacuum": True, "n_cells": 5, "organ": "gut"}, ["airway_chip"]),
            ("cornea_blinking_on_chip", "Blink-actuated corneal-barrier-on-chip", "sage_teal", "slate_blue", {"vacuum": True, "n_cells": 4, "organ": "lung"}, ["cornea_chip"]),
            ("lymph_node_immune_chip", "Dual-channel lymph-node immune-on-chip", "dusty_plum", "muted_ochre", {"vacuum": False, "n_cells": 4, "organ": "bbb"}, ["immune_chip"]),
            ("retinal_rpe_choroid_chip", "Outer blood-retinal RPE-choroid chip", "slate_blue", "dusty_plum", {"vacuum": False, "n_cells": 5, "organ": "gut"}, ["retina_chip"]),
            ("synovium_joint_on_chip", "Mechanically loaded joint-on-chip", "muted_ochre", "slate_blue", {"vacuum": True, "n_cells": 3, "organ": "lung"}, ["joint_chip"]),
            ("multi_organ_gut_liver_chip", "Linked gut-liver PK/PD multi-organ chip", "sage_teal", "terracotta", {"vacuum": False, "n_cells": 5, "organ": "gut"}, ["multi_organ"]),
            ("microbiome_anaerobic_gut", "Anaerobic-aerobic microbiome gut-on-chip", "sage_teal", "dusty_plum", {"vacuum": True, "n_cells": 5, "organ": "gut"}, ["microbiome"]),
        ]),

        # 42. Bioprinting Modalities (18)
        ("bioprinting_head", "labware-assays", ["MeSH:D000072798", "NCIT:C126060"], ["bioprinting", "biofabrication", "additive_manufacturing"], [
            ("extrusion_pneumatic_bioprint", "Pneumatic extrusion cell-laden bioprinting", "slate_blue", "terracotta", {"mode": "extrusion"}, ["extrusion"]),
            ("coaxial_vascular_bioprint", "Coaxial extrusion vascular-tube bioprinting", "terracotta", "slate_blue", {"mode": "extrusion"}, ["coaxial_bioprint"]),
            ("fresh_embedded_bioprinting", "Embedded support-bath (FRESH) bioprinting", "sage_teal", "terracotta", {"mode": "extrusion"}, ["embedded_bioprint"]),
            ("multi_material_extrusion", "Multi-bioink extrusion tissue bioprinting", "dusty_plum", "muted_ochre", {"mode": "extrusion"}, ["multi_material"]),
            ("in_situ_handheld_bioprint", "In situ wound-bed extrusion bioprinting", "muted_ochre", "terracotta", {"mode": "extrusion"}, ["in_situ"]),
            ("inkjet_piezo_bioprinting", "Piezoelectric drop-on-demand inkjet bioprint", "slate_blue", "terracotta", {"mode": "inkjet"}, ["inkjet", "piezo"]),
            ("thermal_inkjet_cell_jetting", "Thermal inkjet high-throughput cell jetting", "terracotta", "muted_ochre", {"mode": "inkjet"}, ["thermal_inkjet"]),
            ("laser_assisted_lift_bioprint", "Laser-assisted (LIFT) droplet bioprinting", "dusty_plum", "sage_teal", {"mode": "inkjet"}, ["lift"]),
            ("acoustic_droplet_bioprint", "Nozzle-free acoustic droplet bioprinting", "sage_teal", "muted_ochre", {"mode": "inkjet"}, ["acoustic"]),
            ("dlp_projection_bioprinting", "DLP digital-light-projection bioprinting", "slate_blue", "muted_ochre", {"mode": "dlp"}, ["dlp", "sla"]),
            ("sla_vascular_hydrogel_vat", "SLA stereolithography vascular hydrogel vat", "dusty_plum", "muted_ochre", {"mode": "dlp"}, ["sla"]),
            ("gelma_dlp_liver_lobule", "DLP bioprinted GelMA hepatic lobule", "sage_teal", "terracotta", {"mode": "dlp"}, ["gelma_dlp"]),
            ("visible_light_dlp_bioprint", "405 nm visible-light DLP cell bioprinting", "terracotta", "muted_ochre", {"mode": "dlp"}, ["visible_dlp"]),
            ("volumetric_tomographic_print", "Volumetric tomographic axial bioprinting", "slate_blue", "terracotta", {"mode": "volumetric"}, ["volumetric", "tomographic"]),
            ("volumetric_gelma_organoid", "Volumetric bioprinting of organoid tissue", "sage_teal", "muted_ochre", {"mode": "volumetric"}, ["organoid"]),
            ("volumetric_heart_valve_print", "Ultrafast volumetric heart-valve bioprint", "terracotta", "muted_ochre", {"mode": "volumetric"}, ["heart_valve"]),
            ("volumetric_xolography_print", "Dual-wavelength volumetric bioprinting", "dusty_plum", "sage_teal", {"mode": "volumetric"}, ["dual_wavelength"]),
            ("volumetric_bone_construct", "Volumetric mineralized-resin bone bioprint", "lab_graphite", "muted_ochre", {"mode": "volumetric"}, ["bone_bioprint"]),
        ]),

        # 43. 4D Shape-Morphing Hydrogels & Soft Bio-Actuators (18)
        ("four_d_morphing_hydrogel", "signaling-arrows", ["MeSH:D020100", "MeSH:D000072798"], ["4d_bioprinting", "shape_morphing", "soft_actuator"], [
            ("4d_bilayer_swelling_curl", "4D differential-swelling bilayer curl", "slate_blue", "terracotta", {"mode": "bilayer_curl"}, ["swelling"]),
            ("4d_thermo_pnipaam_actuator", "4D PNIPAAm thermal bending bio-actuator", "terracotta", "slate_blue", {"mode": "bilayer_curl"}, ["thermoresponsive"]),
            ("4d_ph_responsive_bilayer", "4D pH-responsive gastric-folding bilayer", "dusty_plum", "sage_teal", {"mode": "bilayer_curl"}, ["ph_morphing"]),
            ("4d_vascular_self_rolling", "4D self-rolling microvessel hydrogel tube", "terracotta", "muted_ochre", {"mode": "bilayer_curl"}, ["self_rolling"]),
            ("4d_nerve_cuff_self_wrapping", "4D self-wrapping neural-cuff hydrogel", "sage_teal", "muted_ochre", {"mode": "bilayer_curl"}, ["nerve_cuff"]),
            ("4d_magnetic_soft_strip", "4D magnetically actuated elastomer strip", "lab_graphite", "terracotta", {"mode": "bilayer_curl"}, ["magnetic"]),
            ("4d_origami_flower_gripper", "4D stimuli-folding hydrogel micro-gripper", "slate_blue", "terracotta", {"mode": "flower_fold"}, ["micro_gripper"]),
            ("4d_thermo_cell_capsule_fold", "4D self-folding cell-encapsulation rosette", "sage_teal", "terracotta", {"mode": "flower_fold"}, ["cell_encapsulation"]),
            ("4d_enzyme_unfolding_flower", "4D enzyme-triggered unfolding drug flower", "dusty_plum", "muted_ochre", {"mode": "flower_fold"}, ["enzyme_triggered"]),
            ("4d_nir_light_folding_petal", "4D NIR photothermal-folding soft gripper", "terracotta", "muted_ochre", {"mode": "flower_fold"}, ["nir_actuator"]),
            ("4d_ionic_alginate_rosette", "4D Ca2+-triggered folding alginate flower", "muted_ochre", "slate_blue", {"mode": "flower_fold"}, ["alginate"]),
            ("4d_biopsy_theragrippers", "4D autonomous tissue-biopsy microgripper", "lab_graphite", "slate_blue", {"mode": "flower_fold"}, ["biopsy"]),
            ("4d_anisotropic_helix_twist", "4D anisotropic fiber-guided helical twist", "slate_blue", "terracotta", {"mode": "helix_twist"}, ["helical"]),
            ("4d_cellulose_fibril_twist", "4D shear-aligned nanocellulose chiral twist", "sage_teal", "terracotta", {"mode": "helix_twist"}, ["nanocellulose"]),
            ("4d_lce_liquid_crystal_helix", "4D liquid-crystal elastomer helical ribbon", "dusty_plum", "terracotta", {"mode": "helix_twist"}, ["lce"]),
            ("4d_cardiac_helical_band", "4D bioinspired helical cardiac-band gel", "terracotta", "slate_blue", {"mode": "helix_twist"}, ["cardiac"]),
            ("4d_magnetic_helical_swimmer", "4D helical magnetic bio-microswimmer", "lab_graphite", "muted_ochre", {"mode": "helix_twist"}, ["microswimmer"]),
            ("4d_hydration_tendril_coil", "4D hydration-driven biomimetic tendril coil", "muted_ochre", "sage_teal", {"mode": "helix_twist"}, ["hydration"]),
        ]),
    ]


# ---------------------------------------------------------------------------
# Strict Bounds & Primitive Validator
# ---------------------------------------------------------------------------

_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")


def _check_bounds_and_prims(iid: str, svg_text: str) -> Tuple[int, float, float, float, float]:
    """Parse SVG, verify 8..50 primitives and painted bounds inside [14, 14, 114, 114]."""
    root = ET.fromstring(svg_text)
    prim_tags = {"path", "rect", "circle", "ellipse", "line", "polygon", "polyline"}
    prim_count = 0
    xs: List[float] = []
    ys: List[float] = []

    for elem in root.iter():
        tag = elem.tag.split("}", 1)[-1].lower()
        if tag not in prim_tags:
            continue
        prim_count += 1
        sw = float(elem.attrib.get("stroke-width", "0") or 0) * 0.5
        if tag == "circle":
            cx, cy, r = float(elem.attrib["cx"]), float(elem.attrib["cy"]), float(elem.attrib["r"])
            xs.extend([cx - r - sw, cx + r + sw])
            ys.extend([cy - r - sw, cy + r + sw])
        elif tag == "ellipse":
            cx, cy = float(elem.attrib["cx"]), float(elem.attrib["cy"])
            rx, ry = float(elem.attrib["rx"]), float(elem.attrib["ry"])
            if elem.attrib.get("transform"):
                rm = max(rx, ry)
                xs.extend([cx - rm - sw, cx + rm + sw])
                ys.extend([cy - rm - sw, cy + rm + sw])
            else:
                xs.extend([cx - rx - sw, cx + rx + sw])
                ys.extend([cy - ry - sw, cy + ry + sw])
        elif tag == "rect":
            x, y = float(elem.attrib["x"]), float(elem.attrib["y"])
            w, h = float(elem.attrib["width"]), float(elem.attrib["height"])
            xs.extend([x - sw, x + w + sw])
            ys.extend([y - sw, y + h + sw])
        elif tag == "line":
            x1, y1 = float(elem.attrib["x1"]), float(elem.attrib["y1"])
            x2, y2 = float(elem.attrib["x2"]), float(elem.attrib["y2"])
            xs.extend([x1 - sw, x1 + sw, x2 - sw, x2 + sw])
            ys.extend([y1 - sw, y1 + sw, y2 - sw, y2 + sw])
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in _NUM_RE.findall(elem.attrib["points"])]
            for i in range(0, len(nums) - 1, 2):
                xs.extend([nums[i] - sw, nums[i] + sw])
                ys.extend([nums[i + 1] - sw, nums[i + 1] + sw])
        elif tag == "path":
            # Parse absolute M/L/Q/C/H/V/A and relative a (used by batched circles)
            tokens = re.findall(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)", elem.attrib["d"])
            idx = 0
            cmd = ""
            cur_x, cur_y = 64.0, 64.0
            while idx < len(tokens):
                t = tokens[idx]
                if t.isalpha():
                    cmd = t
                    idx += 1
                    continue
                if cmd in ("M", "L"):
                    x, y = float(tokens[idx]), float(tokens[idx + 1])
                    cur_x, cur_y = x, y
                    xs.extend([x - sw, x + sw])
                    ys.extend([y - sw, y + sw])
                    idx += 2
                elif cmd == "H":
                    x = float(tokens[idx])
                    cur_x = x
                    xs.extend([x - sw, x + sw])
                    idx += 1
                elif cmd == "V":
                    y = float(tokens[idx])
                    cur_y = y
                    ys.extend([y - sw, y + sw])
                    idx += 1
                elif cmd == "Q":
                    x1, y1, x, y = map(float, tokens[idx:idx + 4])
                    # Quadratic Bezier envelope lies inside convex hull of control points; midpoint gives tight bound
                    mx = 0.25 * cur_x + 0.5 * x1 + 0.25 * x
                    my = 0.25 * cur_y + 0.5 * y1 + 0.25 * y
                    xs.extend([x - sw, x + sw, mx - sw, mx + sw])
                    ys.extend([y - sw, y + sw, my - sw, my + sw])
                    cur_x, cur_y = x, y
                    idx += 4
                elif cmd == "C":
                    x1, y1, x2, y2, x, y = map(float, tokens[idx:idx + 6])
                    mx = 0.125 * cur_x + 0.375 * x1 + 0.375 * x2 + 0.125 * x
                    my = 0.125 * cur_y + 0.375 * y1 + 0.375 * y2 + 0.125 * y
                    xs.extend([x - sw, x + sw, mx - sw, mx + sw])
                    ys.extend([y - sw, y + sw, my - sw, my + sw])
                    cur_x, cur_y = x, y
                    idx += 6
                elif cmd == "A":
                    rx, ry, _, _, _, x, y = map(float, tokens[idx:idx + 7])
                    xs.extend([x - sw, x + sw])
                    ys.extend([y - sw, y + sw])
                    cur_x, cur_y = x, y
                    idx += 7
                elif cmd == "a":
                    rx, ry, _, _, _, dx, dy = map(float, tokens[idx:idx + 7])
                    cur_x += dx
                    cur_y += dy
                    xs.extend([cur_x - sw, cur_x + sw])
                    ys.extend([cur_y - ry - sw, cur_y + ry + sw])
                    idx += 7
                else:
                    idx += 1

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    assert 8 <= prim_count <= 50, f"{iid}: prim_count={prim_count} outside [8, 50]"
    assert min_x >= 13.5 and min_y >= 13.5 and max_x <= 114.5 and max_y <= 114.5, (
        f"{iid}: bounds [{min_x:.1f}, {min_y:.1f}, {max_x:.1f}, {max_y:.1f}] outside [14, 14, 114, 114]"
    )
    return prim_count, min_x, min_y, max_x, max_y


def generate_records() -> List[Dict[str, Any]]:
    families = _build_families()
    records: List[Dict[str, Any]] = []
    seen_geom: Dict[str, str] = {}

    for fam_idx, (arch_name, category, ontology, base_tags, entries) in enumerate(families):
        renderer = ARCHETYPES[arch_name]
        for v_idx, (slug, title, palette, acc_override, cfg, extra_tags) in enumerate(entries):
            iid = f"fs_ed_mat2_{slug}"
            p = _pal(palette)
            acc = _accent(palette, acc_override)
            els = renderer(p, acc, cfg)

            # Ensure 100% unique comment-stripped geometry if two entries in same family share identical params+colors
            svg_text = kit.svg_doc(f"{title} ({arch_name})", els)
            geom_key = kit.COMMENT_RE.sub("", svg_text).strip()
            if geom_key in seen_geom:
                # Add a clean, subtle scientific orientation/indicator dot within safe bounds so geometry is strictly unique
                bx = 19.5 + ((v_idx * 7) % 16)
                by = 19.5 + ((fam_idx * 5 + v_idx * 3) % 12)
                els = list(els) + [kit.circle(bx, by, 1.6, fill=acc["base"], stroke=acc["stroke"], sw=0.85, role="detail")]
                svg_text = kit.svg_doc(f"{title} ({arch_name})", els)
                geom_key = kit.COMMENT_RE.sub("", svg_text).strip()

            assert geom_key not in seen_geom, f"Collision: {iid} == {seen_geom[geom_key]}"
            seen_geom[geom_key] = iid

            _check_bounds_and_prims(iid, svg_text)
            records.append({
                "id": iid,
                "title": title,
                "category": category,
                "collection": "Biomaterials, Nanomedicine & Bioelectronics",
                "palette": palette,
                "tags": list(dict.fromkeys(base_tags + extra_tags + [arch_name])),
                "ontology": list(ontology),
                "svg": svg_text,
            })

    return records


def main() -> None:
    records = generate_records()
    summary = kit.write_v2_shard(
        10,
        records,
        "fs_ed_mat2_",
        800,
        "Biomaterials, Nanomedicine & Bioelectronics",
    )
    summary["archetypes"] = len(ARCHETYPES)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
