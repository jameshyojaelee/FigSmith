#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion Shard 14:
Proteomics, Mass Spectrometry, Cryo-EM & Structural Biology Workflows.

Generates and strictly validates 1,000 net-new CC0-1.0 Editorial Flat-Scientific
icons (`fs_ed_pr3_*`) across 40 genuinely distinct, scientifically accurate
geometric archetype renderers (25 structurally distinct variants per archetype),
outputting:
  corpus/editorial_scientific/expansion_v3/shard_v3_14.jsonl.zst

Quality gates enforced before writing:
  - Exact 1,000 icons, prefix `fs_ed_pr3_`, 0 ID collisions
  - 0 `svg_kit.lint_svg_str` errors (zero <text>, gradients, filters, black strokes)
  - 8..50 primitives per icon, painted bounds strictly within [14, 14, 114, 114]
  - 1,000/1,000 unique comment-stripped AND colorless geometry hashes
  - 0 trademark leaks (ingest_common + proteomics/structural-biology denylist)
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
for _p in (str(THIS_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ingest_common
import svg_kit as kit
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
    svg_doc,
)

PREFIX = "fs_ed_pr3_"
DOMAIN_TITLE = "Proteomics, Mass Spec, Cryo-EM & Structural Workflows"
EXPECTED_COUNT = 1000
OUT_ZST = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3" / "shard_v3_14.jsonl.zst"

PALETTE_CYCLE: Tuple[str, ...] = (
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

HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")
NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

# Extra domain-specific trademark firewall (strictly avoid vendor/product trade names)
EXTRA_TRADEMARK_DENYLIST: Tuple[str, ...] = (
    "orbitrap",
    "exploris",
    "astral",
    "q_exactive",
    "q-exactive",
    "exactive",
    "lumos",
    "timstof",
    "zenotof",
    "synapt-g2",
    "synapt_g2",
    "synapt xs",
    "sciex",
    "biacore",
    "octet",
    "vitrobot",
    "quantifoil",
    "c-flat",
    "c_flat",
    "krios",
    "glacios",
    "talos",
    "aquilos",
    "microcal",
    "malvern",
    "relion",
    "cryosparc",
    "alphafold",
    "nanopots",
    "swath",
    "stagetip",
    "thermo fisher",
    "thermofisher",
    "thermo-scientific",
    "bruker",
    "waters",
    "agilent",
    "shimadzu",
    "cytiva",
    "pasef",
    "tmtpro",
    "itraq",
    "evotip",
    "evosep",
    "nanodsf",
    "sypro",
    "ar2g",
    "cellen",
)
EXTRA_WORD_TRADEMARK_RE = re.compile(
    r"(?i)(?<![a-z0-9])(tmt|s[\s_-]?trap|strap|pasef|itraq|tmtpro|evotip|ar2g|nanodsf|sypro|cellen)(?![a-z0-9])"
)


# ---------------------------------------------------------------------------
# Geometric & Scientific Plotting Helpers (strictly inside [15.5, 112.5])
# ---------------------------------------------------------------------------

def clamp(v: float, lo: float = 15.5, hi: float = 112.5) -> float:
    return max(lo, min(hi, v))


def cxy(x: float, y: float, lo: float = 15.5, hi: float = 112.5) -> Tuple[float, float]:
    return (clamp(x, lo, hi), clamp(y, lo, hi))


def poly_d(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if not pts:
        return ""
    head = f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"
    body = " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])
    return f"{head} {body}{' Z' if closed else ''}".strip()


def arrow_head(
    x: float,
    y: float,
    dx: float,
    dy: float,
    size: float,
    fill: str,
    stroke: str,
    sw: float = 0.95,
) -> str:
    L = math.hypot(dx, dy)
    ux, uy = (dx / L, dy / L) if L > 1e-6 else (1.0, 0.0)
    nx, ny = -uy, ux
    bx, by = x - ux * size, y - uy * size
    pts = [
        cxy(x, y),
        cxy(bx + nx * size * 0.52, by + ny * size * 0.52),
        cxy(bx - nx * size * 0.52, by - ny * size * 0.52),
    ]
    return polygon(pts, fill=fill, stroke=stroke, sw=sw, role="detail")


def axes_frame(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    p_ax: Dict[str, str],
    *,
    tx: int = 4,
    ty: int = 4,
    grid: bool = True,
    boxed: bool = False,
) -> List[str]:
    """L-shaped or boxed scientific axes with batched ticks and optional grid (2-3 primitives)."""
    els: List[str] = []
    if grid:
        gcmds: List[str] = []
        for i in range(1, tx):
            gx = x0 + (x1 - x0) * i / tx
            gcmds.append(f"M {fmt(gx)} {fmt(y0 + 1)} L {fmt(gx)} {fmt(y1 - 1)}")
        for j in range(1, ty):
            gy = y1 - (y1 - y0) * j / ty
            gcmds.append(f"M {fmt(x0 + 1)} {fmt(gy)} L {fmt(x1 - 1)} {fmt(gy)}")
        if gcmds:
            els.append(path(" ".join(gcmds), fill="none", stroke=p_ax["tint"], sw=0.9, role="detail"))
    if boxed:
        els.append(rect(x0, y0, x1 - x0, y1 - y0, rx=1.2, fill="none", stroke=p_ax["stroke"], sw=1.35, role="contour"))
    else:
        els.append(path(f"M {fmt(x0)} {fmt(y0)} L {fmt(x0)} {fmt(y1)} L {fmt(x1)} {fmt(y1)}", fill="none", stroke=p_ax["stroke"], sw=1.35, role="contour"))
    tcmds: List[str] = []
    for i in range(1, tx + 1):
        gx = x0 + (x1 - x0) * i / tx
        tcmds.append(f"M {fmt(gx)} {fmt(y1)} L {fmt(gx)} {fmt(y1 + 2.4)}")
    for j in range(1, ty + 1):
        gy = y1 - (y1 - y0) * j / ty
        tcmds.append(f"M {fmt(x0 - 2.4)} {fmt(gy)} L {fmt(x0)} {fmt(gy)}")
    if tcmds:
        els.append(path(" ".join(tcmds), fill="none", stroke=p_ax["shade"], sw=0.95, role="detail"))
    return els


def stick_path(sticks: Sequence[Tuple[float, float]], y_base: float) -> str:
    """Batch vertical centroid MS sticks into a single crisp <path>."""
    cmds: List[str] = []
    for x, h in sticks:
        y_top = clamp(y_base - h, 17.0, y_base - 0.5)
        cmds.append(f"M {fmt(clamp(x))} {fmt(y_base)} L {fmt(clamp(x))} {fmt(y_top)}")
    return " ".join(cmds)


def gauss_curve(
    x0: float,
    x1: float,
    y_base: float,
    peaks: Sequence[Tuple[float, float, float]],
    *,
    n: int = 44,
    ymin: float = 18.0,
    ymax: float = 108.0,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        val = 0.0
        for cx, h, w in peaks:
            u = (x - cx) / max(0.35, w)
            val += h * math.exp(-0.5 * u * u)
        pts.append((clamp(x), clamp(y_base - val, ymin, ymax)))
    return pts


def blob_pts(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    *,
    lobes: int = 3,
    amp: float = 0.18,
    phase: float = 0.0,
    n: int = 32,
) -> List[Tuple[float, float]]:
    """Smooth organic macromolecular or density-map contour."""
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        mod = 1.0 + amp * math.cos(lobes * ang + phase) + 0.07 * math.sin((lobes + 2) * ang - phase)
        pts.append(cxy(cx + rx * mod * math.cos(ang), cy + ry * mod * math.sin(ang)))
    return pts


def crystal_habit_pts(cx: float, cy: float, r: float, habit: str, rot_deg: float = 0.0) -> Tuple[List[Tuple[float, float]], List[Tuple[float, float, float, float]]]:
    """Return outer crystal polygon and internal facet lines for authentic crystallographic habits."""
    rad = math.radians(rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def rot(dx: float, dy: float) -> Tuple[float, float]:
        return cxy(cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)

    if habit == "hexagonal":
        raw = [(r * math.cos(math.radians(60 * k)), r * 0.86 * math.sin(math.radians(60 * k))) for k in range(6)]
        pts = [rot(x, y) for x, y in raw]
        facets = [(*pts[0], *pts[3]), (*pts[1], *rot(0, 0)), (*pts[5], *rot(0, 0))]
    elif habit == "tetragonal":
        raw = [(0, -r * 1.1), (r * 0.65, -r * 0.4), (r * 0.65, r * 0.4), (0, r * 1.1), (-r * 0.65, r * 0.4), (-r * 0.65, -r * 0.4)]
        pts = [rot(x, y) for x, y in raw]
        facets = [(*pts[0], *pts[3]), (*pts[1], *pts[5]), (*pts[2], *pts[4])]
    elif habit == "monoclinic":
        raw = [(-r * 0.55, -r * 0.85), (r * 0.9, -r * 0.65), (r * 0.55, r * 0.85), (-r * 0.9, r * 0.65)]
        pts = [rot(x, y) for x, y in raw]
        facets = [(*pts[0], *pts[2]), (*rot(-r * 0.25, -r * 0.75), *rot(r * 0.25, r * 0.75))]
    elif habit == "needle":
        raw = [(-r * 1.15, -r * 0.22), (r * 0.85, -r * 0.22), (r * 1.18, 0.0), (r * 0.85, r * 0.22), (-r * 1.15, r * 0.22), (-r * 1.25, 0.0)]
        pts = [rot(x, y) for x, y in raw]
        facets = [(*rot(-r * 1.0, 0), *rot(r * 0.9, 0))]
    elif habit == "octahedral":
        raw = [(0, -r), (r * 0.95, 0), (0, r), (-r * 0.95, 0)]
        pts = [rot(x, y) for x, y in raw]
        facets = [(*pts[0], *pts[2]), (*pts[1], *pts[3]), (*pts[0], *rot(r * 0.25, r * 0.15)), (*pts[2], *rot(r * 0.25, r * 0.15))]
    else:  # orthorhombic prism
        raw = [(-r * 0.85, -r * 0.55), (r * 0.45, -r * 0.75), (r * 0.95, -r * 0.2), (r * 0.95, r * 0.55), (-r * 0.35, r * 0.75), (-r * 0.85, r * 0.2)]
        pts = [rot(x, y) for x, y in raw]
        c_in = rot(r * 0.08, -r * 0.05)
        facets = [(*pts[0], *c_in), (*pts[2], *c_in), (*pts[4], *c_in)]
    return pts, facets


def dots_path(centers: Sequence[Tuple[float, float, float]]) -> str:
    """Batch small circles (cx, cy, r) into one clean <path> to keep primitive count lean."""
    cmds: List[str] = []
    for cx, cy, r in centers:
        cx_c, cy_c = clamp(cx, 15.5 + r, 112.5 - r), clamp(cy, 15.5 + r, 112.5 - r)
        rs, r2s = fmt(r), fmt(2.0 * r)
        cmds.append(f"M {fmt(cx_c - r)} {fmt(cy_c)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0")
    return " ".join(cmds)


# ===========================================================================
# 40 SCIENTIFICALLY AUTHENTIC GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================

# --- 01. Electrospray Ionization (ESI) Taylor Cone ---
def r01_esi_taylor_cone(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    tilt = cfg.get("tilt", 0.0)  # vertical shift for emitter variety
    cone_len = 13.0 + (v % 5) * 1.8
    spread = 18.0 + (v % 4) * 4.2
    yc = 64.0 + ((v % 5) - 2) * 2.2 + tilt
    tip_x = 42.0 + (v % 3) * 2.0

    # Tapered emitter capillary
    cap_pts = [
        cxy(17.0, yc - 9.5), cxy(tip_x - 7.0, yc - 7.5), cxy(tip_x, yc - 3.6),
        cxy(tip_x, yc + 3.6), cxy(tip_x - 7.0, yc + 7.5), cxy(17.0, yc + 9.5),
    ]
    els.append(polygon(cap_pts, fill=pg["tint"], stroke=pg["stroke"], sw=1.4, role="contour"))
    # Liquid meniscus inside capillary
    els.append(polygon([cxy(18.5, yc - 6.0), cxy(tip_x - 1.5, yc - 2.6), cxy(tip_x - 1.5, yc + 2.6), cxy(18.5, yc + 6.0)], fill=p["tint"], stroke="none"))
    # Optional outer sheath gas sleeve
    if cfg.get("sheath", v % 3 == 0):
        els.append(rect(18.0, yc - 14.0, 18.0, 4.2, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(18.0, yc + 9.8, 18.0, 4.2, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Taylor cone (authentic 49.3-deg half-angle hyperbolic apex)
    apex_x = tip_x + cone_len
    cone_d = (
        f"M {fmt(tip_x)} {fmt(yc - 3.6)} "
        f"Q {fmt(tip_x + cone_len * 0.55)} {fmt(yc - 1.3)} {fmt(apex_x)} {fmt(yc)} "
        f"Q {fmt(tip_x + cone_len * 0.55)} {fmt(yc + 1.3)} {fmt(tip_x)} {fmt(yc + 3.6)} Z"
    )
    els.append(path(cone_d, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Spray plume envelope
    plume_d = (
        f"M {fmt(apex_x)} {fmt(yc)} "
        f"Q {fmt(apex_x + 22.0)} {fmt(yc - spread * 0.85)} 98 {fmt(clamp(yc - spread))} "
        f"L 98 {fmt(clamp(yc + spread))} "
        f"Q {fmt(apex_x + 22.0)} {fmt(yc + spread * 0.85)} {fmt(apex_x)} {fmt(yc)} Z"
    )
    els.append(path(plume_d, fill=p["tint"], stroke=p["base"], sw=1.0, dash="3 2.2", role="detail"))
    # Counter-electrode MS inlet orifice cone on right
    els.append(polygon([cxy(100, 22), cxy(111, 22), cxy(111, yc - 6.5), cxy(100, yc - 3.8)], fill=pg["base"], stroke=pg["stroke"], sw=1.3, role="contour"))
    els.append(polygon([cxy(100, yc + 3.8), cxy(111, yc + 6.5), cxy(111, 106), cxy(100, 106)], fill=pg["base"], stroke=pg["stroke"], sw=1.3, role="contour"))
    # Droplet fission cascade (large primary -> medium Rayleigh fission -> small gas-phase ions)
    d1 = [(apex_x + 7.5, yc + ((v % 3) - 1) * 1.4, 3.8), (apex_x + 16.5, yc - 5.2, 3.0), (apex_x + 17.5, yc + 5.8, 2.8)]
    for dx, dy, dr in d1:
        els.append(circle(clamp(dx), clamp(dy), dr, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    # Secondary fission & desolvated ions batched
    ion_pts: List[Tuple[float, float, float]] = []
    n_ions = 7 + (v % 5)
    for k in range(n_ions):
        u = (k + 0.5) / n_ions
        ix = apex_x + 23.0 + (k % 3) * 6.5 + (v % 4) * 1.1
        iy = yc + (u - 0.5) * spread * 1.65
        ir = 2.0 - (k % 3) * 0.35
        ion_pts.append((ix, iy, ir))
    els.append(path(dots_path(ion_pts), fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    # Electric field lines & HV polarity symbol (non-text plus/minus strokes)
    els.append(path(f"M {fmt(tip_x - 2)} {fmt(yc - 18)} Q 72 {fmt(yc - 26 - (v % 3) * 2)} 99 {fmt(yc - 14)}", fill="none", stroke=p2["shade"], sw=0.95, dash="2.5 2.5", role="detail"))
    els.append(path(f"M {fmt(tip_x - 2)} {fmt(yc + 18)} Q 72 {fmt(yc + 26 + (v % 3) * 2)} 99 {fmt(yc + 14)}", fill="none", stroke=p2["shade"], sw=0.95, dash="2.5 2.5", role="detail"))
    # Polarity indicator badge (+ or - strokes, never <text>)
    neg = cfg.get("polarity", "pos") == "neg"
    els.append(circle(26.0, 26.0, 6.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
    els.append(line(23.2, 26.0, 28.8, 26.0, stroke=p2["stroke"], sw=1.25))
    if not neg:
        els.append(line(26.0, 23.2, 26.0, 28.8, stroke=p2["stroke"], sw=1.25))
    return els


# --- 02. MALDI Laser Desorption Plume ---
def r02_maldi_laser_plume(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    plate_y = 88.0 + (v % 3) * 2.0
    lx0 = 20.0 + (v % 5) * 4.5
    spot_x = 58.0 + ((v % 5) - 2) * 3.0
    plume_w = 18.0 + (v % 4) * 3.2
    plume_h = 46.0 + (v % 3) * 4.0

    # Steel MALDI target plate
    els.append(rect(18.0, plate_y, 92.0, 12.0, rx=2.5, fill=pg["base"], stroke=pg["stroke"], sw=1.4, role="contour"))
    els.append(line(22.0, plate_y + 6.0, 106.0, plate_y + 6.0, stroke=pg["tint"], sw=1.0, dash="4 3"))
    # Matrix-analyte crystalline deposit bed
    cryst_pts = [
        cxy(spot_x - 22, plate_y), cxy(spot_x - 16, plate_y - 7.5), cxy(spot_x - 8, plate_y - 4.5),
        cxy(spot_x - 2, plate_y - 10.0), cxy(spot_x + 6, plate_y - 6.0), cxy(spot_x + 14, plate_y - 9.0),
        cxy(spot_x + 22, plate_y),
    ]
    els.append(polygon(cryst_pts, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Pulsed UV/IR laser emitter & focused beam
    els.append(rect(lx0 - 3.5, 17.5, 11.0, 13.0, rx=2.0, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    beam_pts = [cxy(lx0 + 1.0, 30.5), cxy(lx0 + 4.8, 30.5), cxy(spot_x + 2.2, plate_y - 5.0), cxy(spot_x - 2.2, plate_y - 5.0)]
    els.append(polygon(beam_pts, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    # Expanding desorption/ionization plume
    plume_top = clamp(plate_y - plume_h, 24.0, 62.0)
    plume_d = (
        f"M {fmt(spot_x - 5)} {fmt(plate_y - 6)} "
        f"C {fmt(spot_x - plume_w)} {fmt(plate_y - plume_h * 0.45)} {fmt(spot_x - plume_w * 0.9)} {fmt(plume_top)} {fmt(spot_x)} {fmt(plume_top)} "
        f"C {fmt(spot_x + plume_w * 0.9)} {fmt(plume_top)} {fmt(spot_x + plume_w)} {fmt(plate_y - plume_h * 0.45)} {fmt(spot_x + 5)} {fmt(plate_y - 6)} Z"
    )
    els.append(path(plume_d, fill=p["tint"], stroke=p["base"], sw=1.15, dash="3 2", role="detail"))
    # Extraction grid electrode above plume
    grid_y = clamp(plume_top - 6.0, 19.0, 36.0)
    els.append(line(spot_x - 24, grid_y, spot_x + 36, grid_y, stroke=pg["stroke"], sw=1.35, dash="4 2.5", role="contour"))
    if cfg.get("delayed", v % 2 == 0):
        els.append(line(spot_x - 20, grid_y + 6.5, spot_x + 32, grid_y + 6.5, stroke=pg["shade"], sw=1.0, dash="3 3"))
    # Desorbed matrix neutrals & protonated analyte ions rising toward extraction grid
    analytes: List[Tuple[float, float, float]] = []
    neutrals: List[Tuple[float, float, float]] = []
    for k in range(6 + (v % 4)):
        ang = -math.pi * (0.22 + 0.56 * (k / max(1, 5 + (v % 4))))
        rad = 14.0 + (k % 3) * 11.5 + (v % 3) * 2.0
        ix, iy = spot_x + rad * math.cos(ang), plate_y - 8.0 + rad * math.sin(ang)
        if k % 2 == 0:
            analytes.append((ix, iy, 2.5))
        else:
            neutrals.append((ix, iy, 1.65))
    els.append(path(dots_path(analytes), fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    els.append(path(dots_path(neutrals), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    # Upward acceleration arrow
    ax = clamp(spot_x + plume_w + 10.0, 82.0, 106.0)
    els.append(line(ax, plate_y - 16.0, ax, grid_y + 4.0, stroke=p["stroke"], sw=1.25))
    els.append(arrow_head(ax, grid_y + 2.0, 0.0, -1.0, 4.2, p["base"], p["stroke"]))
    return els


# --- 03. Quadrupole Mass Filter Hyperbolic Rods ---
def r03_quadrupole_mass_filter(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    mode = cfg.get("mode", "end_on" if v % 3 == 0 else ("triple" if v % 3 == 1 else "side_beam"))

    if mode == "end_on":
        # End-on hyperbolic 4-rod cross-section with equipotential saddle contours
        cx, cy = 64.0, 64.0
        r_off = 25.0 + (v % 4) * 1.5
        rod_r = 12.5 + (v % 3) * 1.1
        # Outer vacuum housing ring
        els.append(circle(cx, cy, 45.5, fill=pg["tint"], stroke=pg["stroke"], sw=1.4, role="contour"))
        # Equipotential hyperbola lines (x^2 - y^2 = const)
        hcmds: List[str] = []
        for sgn_x in (-1, 1):
            pts = [cxy(cx + sgn_x * math.hypot(7.0 + (v % 3) * 1.2, t), cy + t) for t in range(-18, 19, 4)]
            hcmds.append(poly_d(pts))
        for sgn_y in (-1, 1):
            pts = [cxy(cx + t, cy + sgn_y * math.hypot(7.0 + (v % 3) * 1.2, t)) for t in range(-18, 19, 4)]
            hcmds.append(poly_d(pts))
        els.append(path(" ".join(hcmds), fill="none", stroke=p["shade"], sw=0.9, dash="2.5 2", role="detail"))
        # 4 hyperbolic-profile rods (+U+Vcos on horizontal, -(U+Vcos) on vertical)
        for idx_r, (dx, dy) in enumerate([(r_off, 0), (-r_off, 0), (0, r_off), (0, -r_off)]):
            pal = p if idx_r < 2 else p2
            els.append(circle(cx + dx, cy + dy, rod_r, fill=pal["base"], stroke=pal["stroke"], sw=1.45, role="contour"))
            els.append(circle(cx + dx, cy + dy, rod_r * 0.42, fill=pal["tint"], stroke="none"))
        # Central resonant stable ion packet
        els.append(circle(cx, cy, 5.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(circle(cx + ((v % 3) - 1) * 1.6, cy + (((v // 3) % 3) - 1) * 1.6, 2.2, fill=p2["stroke"], stroke="none"))
        # Ejected unstable ion arc
        ang = math.radians(45 + (v % 4) * 90)
        els.append(line(cx + 4 * math.cos(ang), cy + 4 * math.sin(ang), cx + 32 * math.cos(ang), cy + 32 * math.sin(ang), stroke=p2["stroke"], sw=1.15, dash="3 2"))
        els.append(arrow_head(cx + 33 * math.cos(ang), cy + 33 * math.sin(ang), math.cos(ang), math.sin(ang), 4.0, p2["base"], p2["stroke"]))
    elif mode == "triple":
        # Triple-quadrupole Q1 -> q2 collision cell -> Q3 MRM filter
        for qx, qw, pal in ((18.0, 24.0, p), (49.0, 28.0, pg), (84.0, 24.0, p)):
            els.append(rect(qx, 34.0, qw, 10.5, rx=3.5, fill=pal["base"], stroke=pal["stroke"], sw=1.3, role="contour"))
            els.append(rect(qx, 83.5, qw, 10.5, rx=3.5, fill=pal["base"], stroke=pal["stroke"], sw=1.3, role="contour"))
            els.append(rect(qx + 1.5, 48.0, qw - 3.0, 6.0, rx=2.0, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
            els.append(rect(qx + 1.5, 74.0, qw - 3.0, 6.0, rx=2.0, fill=pal["tint"], stroke=pal["stroke"], sw=1.0, role="detail"))
        # Collision gas dots inside q2
        gas = [(54 + (k % 4) * 5.2, 57 + (k // 4) * 7.0 + (v % 3), 1.35) for k in range(8)]
        els.append(path(dots_path(gas), fill=p2["shade"], stroke="none"))
        # Resonant MRM precursor -> product trajectory
        freq = 0.22 + (v % 4) * 0.04
        pts_ok = [(16.0 + i * 2.4, 64.0 + 4.8 * math.sin(i * freq + v)) for i in range(40)]
        els.append(path(poly_d(pts_ok), fill="none", stroke=p2["stroke"], sw=1.4, role="contour"))
        els.append(arrow_head(111.0, pts_ok[-1][1], 1.0, 0.0, 4.0, p2["base"], p2["stroke"]))
        # Rejected precursor deflected inside Q1
        els.append(path(f"M 17 64 Q 28 60 36 {fmt(39 + (v % 3) * 2)}", fill="none", stroke=pg["shade"], sw=1.0, dash="2.5 2"))
        # Rejected fragment deflected inside Q3
        els.append(path(f"M 84 64 Q 93 68 102 {fmt(86 - (v % 3) * 2)}", fill="none", stroke=pg["shade"], sw=1.0, dash="2.5 2"))
    else:
        # Perspective side-view 4 hyperbolic rods + RF/DC stable oscillation vs unstable ejection
        rod_x, rod_w = 24.0, 76.0
        for ry, rh, pal in ((24.0, 11.0, p), (39.0, 7.5, p2), (81.5, 7.5, p2), (93.0, 11.0, p)):
            els.append(rect(rod_x, ry, rod_w, rh, rx=3.5, fill=pal["base"], stroke=pal["stroke"], sw=1.35, role="contour"))
        # Entrance & exit lens plates
        els.append(rect(17.0, 32.0, 4.0, 24.0, rx=1.2, fill=pg["base"], stroke=pg["stroke"], sw=1.1, role="detail"))
        els.append(rect(17.0, 72.0, 4.0, 24.0, rx=1.2, fill=pg["base"], stroke=pg["stroke"], sw=1.1, role="detail"))
        els.append(rect(103.5, 32.0, 4.0, 24.0, rx=1.2, fill=pg["base"], stroke=pg["stroke"], sw=1.1, role="detail"))
        els.append(rect(103.5, 72.0, 4.0, 24.0, rx=1.2, fill=pg["base"], stroke=pg["stroke"], sw=1.1, role="detail"))
        # Stable resonant ion oscillating through center
        cycles = 2.5 + (v % 5) * 0.45
        amp = 6.5 + (v % 3) * 1.4
        s_pts = [(16.0 + 94.0 * i / 44.0, 64.0 + amp * math.sin(2.0 * math.pi * cycles * i / 44.0 + v * 0.4)) for i in range(45)]
        els.append(path(poly_d(s_pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(arrow_head(111.5, s_pts[-1][1], 1.0, 0.0, 4.0, p["base"], p["stroke"]))
        # Unstable heavy & light ions crashing into rods
        u1 = [(20.0 + 38.0 * i / 16.0, clamp(64.0 - (i / 16.0) ** 1.7 * 26.0)) for i in range(17)]
        u2 = [(20.0 + 48.0 * i / 16.0, clamp(64.0 + (i / 16.0) ** 1.6 * 25.0)) for i in range(17)]
        els.append(path(poly_d(u1), fill="none", stroke=p2["stroke"], sw=1.1, dash="3 2", role="detail"))
        els.append(path(poly_d(u2), fill="none", stroke=p2["shade"], sw=1.1, dash="2 2.5", role="detail"))
    return els


# --- 04. Quadrupole-TOF Reflectron Ion Flight Path ---
def r04_qtof_reflectron_flight(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    geom = cfg.get("geom", "V" if v % 3 != 2 else "W")

    # Front quadrupole + collision cell + orthogonal pusher chamber (bottom-left)
    els.append(rect(16.0, 86.0, 22.0, 14.0, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(line(18.5, 90.0, 35.5, 90.0, stroke=p["stroke"], sw=1.1))
    els.append(line(18.5, 96.0, 35.5, 96.0, stroke=p["stroke"], sw=1.1))
    # Orthogonal acceleration pusher stack
    els.append(rect(41.0, 84.0, 14.0, 18.0, rx=2.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.25, role="contour"))
    els.append(line(43.0, 98.0, 53.0, 98.0, stroke=p2["stroke"], sw=1.3))
    # Field-free TOF flight tube housing
    els.append(rect(38.0, 17.0, 73.0, 64.0, rx=5.0, fill=pg["tint"], stroke=pg["stroke"], sw=1.4, role="contour"))

    # Electrostatic reflectron mirror rings at top of flight tube
    n_rings = 4 + (v % 3)
    for k in range(n_rings):
        ry = 21.0 + k * 3.6
        els.append(line(44.0, ry, 105.0, ry, stroke=pg["stroke"], sw=1.15, role="detail"))

    if geom == "W":
        # W-mode dual-reflection path (bottom mirror + top mirror)
        m_shift = (v % 5) * 1.4 - 2.8
        for k in range(3):
            ry = 71.5 + k * 2.8 + (v % 3) * 0.6
            els.append(line(61.0 + m_shift, ry, 87.0 + m_shift, ry, stroke=pg["shade"], sw=1.0))
        apex_y = 25.0 + (v % 7) * 1.25
        mid_x = 74.0 + m_shift
        path_a = [cxy(48, 93), cxy(57 + m_shift * 0.5, apex_y), cxy(mid_x, 73.0 + (v % 3)), cxy(90 + m_shift * 0.5, apex_y), cxy(102, 86)]
        path_b = [cxy(48, 93), cxy(57 + m_shift * 0.5, apex_y + 3.4), cxy(mid_x, 70.0 + (v % 3)), cxy(90 + m_shift * 0.5, apex_y + 3.4), cxy(102, 86)]
        els.append(path(poly_d(path_a), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path(poly_d(path_b), fill="none", stroke=p2["stroke"], sw=1.1, dash="3 2", role="detail"))
        els.append(rect(95.0, 86.0, 15.0, 14.0, rx=2.0, fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
    else:
        # V-mode single-reflectron path with energy-focusing deeper penetration for faster ions
        apex_x = 68.0 + (v % 9) * 1.65
        y_fast = 22.0 + (v % 5) * 1.35
        y_slow = y_fast + 4.8 + (v % 4) * 1.3
        d_fast = f"M 48 93 L {fmt(apex_x - 5)} {fmt(y_fast + 10)} Q {fmt(apex_x)} {fmt(y_fast)} {fmt(apex_x + 5)} {fmt(y_fast + 10)} L 98 86"
        d_slow = f"M 48 93 L {fmt(apex_x - 4)} {fmt(y_slow + 9)} Q {fmt(apex_x)} {fmt(y_slow)} {fmt(apex_x + 4)} {fmt(y_slow + 9)} L 98 86"
        els.append(path(d_fast, fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(d_slow, fill="none", stroke=p2["stroke"], sw=1.15, dash="3 2", role="detail"))
        # MCP detector chevron at bottom-right
        els.append(rect(90.0, 86.0, 19.0, 15.0, rx=2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
        els.append(line(93.0, 91.0, 106.0, 91.0, stroke=WHITE_LUMEN, sw=1.1))
        els.append(line(93.0, 95.5, 106.0, 95.5, stroke=WHITE_LUMEN, sw=1.1))

    # Moving ion packets separated by m/z (smaller m/z ahead)
    ions = [(53.5, 69.0 - (v % 7) * 2.2, 2.6), (57.5, 53.0 - (v % 5) * 2.0, 2.0), (88.0, 55.0 + (v % 7) * 2.1, 2.1), (93.0, 70.0 + (v % 5) * 1.8, 2.7)]
    els.append(path(dots_path(ions), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(arrow_head(39.5, 93.0, 1.0, 0.0, 3.8, p["base"], p["stroke"]))
    return els


# --- 05. Orbital Electrostatic Ion Trap (Spindle Central Electrode) ---
def r05_orbital_electrostatic_trap(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    cx, cy = 64.0, 58.0
    bw = 38.0 + (v % 4) * 2.0  # half-width of outer barrel
    bh = 25.0 + (v % 3) * 1.8  # half-height of outer barrel
    sw_sp = 27.0 + (v % 4) * 1.6  # spindle half-length
    sh_sp = 8.5 + (v % 3) * 1.1   # spindle waist radius

    # Split outer barrel electrodes (left half & right half separated by central equatorial gap)
    left_barrel = (
        f"M {fmt(cx - 2.2)} {fmt(cy - bh)} "
        f"C {fmt(cx - bw * 0.72)} {fmt(cy - bh)} {fmt(cx - bw)} {fmt(cy - bh * 0.45)} {fmt(cx - bw)} {fmt(cy)} "
        f"C {fmt(cx - bw)} {fmt(cy + bh * 0.45)} {fmt(cx - bw * 0.72)} {fmt(cy + bh)} {fmt(cx - 2.2)} {fmt(cy + bh)} "
        f"L {fmt(cx - 2.2)} {fmt(cy + bh - 5.5)} "
        f"C {fmt(cx - bw * 0.58)} {fmt(cy + bh - 5.5)} {fmt(cx - bw + 6.0)} {fmt(cy + bh * 0.35)} {fmt(cx - bw + 6.0)} {fmt(cy)} "
        f"C {fmt(cx - bw + 6.0)} {fmt(cy - bh * 0.35)} {fmt(cx - bw * 0.58)} {fmt(cy - bh + 5.5)} {fmt(cx - 2.2)} {fmt(cy - bh + 5.5)} Z"
    )
    right_barrel = (
        f"M {fmt(cx + 2.2)} {fmt(cy - bh)} "
        f"C {fmt(cx + bw * 0.72)} {fmt(cy - bh)} {fmt(cx + bw)} {fmt(cy - bh * 0.45)} {fmt(cx + bw)} {fmt(cy)} "
        f"C {fmt(cx + bw)} {fmt(cy + bh * 0.45)} {fmt(cx + bw * 0.72)} {fmt(cy + bh)} {fmt(cx + 2.2)} {fmt(cy + bh)} "
        f"L {fmt(cx + 2.2)} {fmt(cy + bh - 5.5)} "
        f"C {fmt(cx + bw * 0.58)} {fmt(cy + bh - 5.5)} {fmt(cx + bw - 6.0)} {fmt(cy + bh * 0.35)} {fmt(cx + bw - 6.0)} {fmt(cy)} "
        f"C {fmt(cx + bw - 6.0)} {fmt(cy - bh * 0.35)} {fmt(cx + bw * 0.58)} {fmt(cy - bh + 5.5)} {fmt(cx + 2.2)} {fmt(cy - bh + 5.5)} Z"
    )
    els.append(path(left_barrel, fill=pg["tint"], stroke=pg["stroke"], sw=1.4, role="contour"))
    els.append(path(right_barrel, fill=pg["tint"], stroke=pg["stroke"], sw=1.4, role="contour"))

    # Back halves of helical ion rings oscillating axially around spindle
    n_rings = 5 + (v % 4)
    back_cmds: List[str] = []
    front_cmds: List[str] = []
    for k in range(n_rings):
        u = (k + 0.5) / n_rings
        rx_pos = cx - sw_sp * 0.8 + u * (sw_sp * 1.6)
        ring_ry = bh - 7.5 - abs(u - 0.5) * 9.0
        back_cmds.append(f"M {fmt(rx_pos)} {fmt(cy - ring_ry)} A 3.4 {fmt(ring_ry)} 0 0 0 {fmt(rx_pos)} {fmt(cy + ring_ry)}")
        front_cmds.append(f"M {fmt(rx_pos)} {fmt(cy - ring_ry)} A 3.4 {fmt(ring_ry)} 0 0 1 {fmt(rx_pos)} {fmt(cy + ring_ry)}")
    els.append(path(" ".join(back_cmds), fill="none", stroke=p["base"], sw=1.0, dash="2.5 2", role="detail"))

    # Spindle-shaped central electrostatic electrode
    spindle_d = (
        f"M {fmt(cx - sw_sp)} {fmt(cy)} "
        f"Q {fmt(cx)} {fmt(cy - sh_sp * 1.55)} {fmt(cx + sw_sp)} {fmt(cy)} "
        f"Q {fmt(cx)} {fmt(cy + sh_sp * 1.55)} {fmt(cx - sw_sp)} {fmt(cy)} Z"
    )
    els.append(path(spindle_d, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(line(cx - sw_sp + 4.0, cy, cx + sw_sp - 4.0, cy, stroke=p["tint"], sw=1.0))
    # Front halves of oscillating ion rings
    els.append(path(" ".join(front_cmds), fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))

    # Curved injection ion-storage trap (top-left) injecting pulsed ion packet
    els.append(path("M 20 22 Q 34 18 46 28", fill="none", stroke=p2["stroke"], sw=1.3, role="detail"))
    els.append(arrow_head(47.0, 29.0, 0.8, 0.6, 3.8, p2["base"], p2["stroke"]))

    # Differential image-current transient waveform at bottom (FFT precursor)
    freq = 0.42 + (v % 5) * 0.09
    decay = 0.025 + (v % 3) * 0.012
    t_pts = [
        cxy(22.0 + 84.0 * i / 48.0, 100.0 - 8.5 * math.exp(-decay * i) * math.sin(freq * i + v * 0.5))
        for i in range(49)
    ]
    els.append(line(cx - 12.0, cy + bh, cx - 12.0, 91.0, stroke=pg["shade"], sw=1.0))
    els.append(line(cx + 12.0, cy + bh, cx + 12.0, 91.0, stroke=pg["shade"], sw=1.0))
    els.append(path(poly_d(t_pts), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    return els


# --- 06. Trapped Ion Mobility (CCS Drift Tube) Separation ---
def r06_trapped_ion_mobility_ccs(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    n_rings = 7 + (v % 4)
    y_top, y_bot = 24.0, 68.0
    yc = 0.5 * (y_top + y_bot)

    # Drift-tube / trapped mobility tunnel chamber
    els.append(rect(18.0, y_top, 92.0, y_bot - y_top, rx=4.5, fill=pg["tint"], stroke=pg["stroke"], sw=1.4, role="contour"))
    # Stacked guard-ring electrodes
    ring_cmds: List[str] = []
    for k in range(n_rings):
        rx = 24.0 + (80.0 * k) / max(1, n_rings - 1)
        ring_cmds.append(f"M {fmt(rx)} {fmt(y_top + 2)} L {fmt(rx)} {fmt(y_top + 9)} M {fmt(rx)} {fmt(y_bot - 9)} L {fmt(rx)} {fmt(y_bot - 2)}")
    els.append(path(" ".join(ring_cmds), fill="none", stroke=pg["stroke"], sw=1.25, role="detail"))

    # Buffer gas counterflow dashed arrows (right-to-left or drift-gas markers)
    for gy in (yc - 9.0, yc + 9.0):
        els.append(line(98.0, gy, 30.0, gy, stroke=pg["shade"], sw=0.95, dash="3 3"))
        els.append(arrow_head(29.0, gy, -1.0, 0.0, 3.4, pg["base"], pg["stroke"]))

    # Compact low-CCS conformer (leads) vs extended high-CCS conformer (lags behind due to collisions)
    x_comp = 82.0 + (v % 4) * 3.0
    x_ext = 48.0 + (v % 5) * 2.5
    els.append(circle(x_comp, yc - 2.0, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(x_comp - 1.5, yc - 3.0, 1.8, fill=p["tint"], stroke="none"))
    # Extended dumbbell/unfolded conformer
    ext_pts = blob_pts(x_ext, yc + 2.0, 9.2, 5.4, lobes=2, amp=0.28, phase=v * 0.5, n=24)
    els.append(polygon(ext_pts, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))

    # Arrival Time Distribution (ATD / CCS mobiligram) at bottom
    els.extend(axes_frame(20.0, 76.0, 108.0, 108.0, pg, tx=4, ty=2, grid=False))
    p1_x = 46.0 + (v % 4) * 3.0
    p2_x = 76.0 + (v % 5) * 3.0
    h1 = 22.0 + (v % 3) * 3.0
    h2 = 17.0 + ((v + 1) % 4) * 3.0
    atd_pts = gauss_curve(21.0, 107.0, 107.5, [(p1_x, h1, 4.5), (p2_x, h2, 6.2)], n=48, ymin=77.0, ymax=107.5)
    els.append(path(poly_d(atd_pts) + f" L 107 107.5 L 21 107.5 Z", fill=p["tint"], stroke="none"))
    els.append(path(poly_d(atd_pts), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    # Highlight second conformer sub-peak
    sub_pts = gauss_curve(p2_x - 14.0, min(107.0, p2_x + 14.0), 107.5, [(p2_x, h2, 6.2)], n=24, ymin=77.0, ymax=107.5)
    els.append(path(poly_d(sub_pts), fill="none", stroke=p2["stroke"], sw=1.2, dash="2.5 2", role="detail"))
    return els


# --- 07. DDA Top-N Precursor Isolation ---
def r07_dda_topn_isolation(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    els.extend(axes_frame(20.0, 20.0, 108.0, 106.0, pg, tx=5, ty=4, grid=True))

    # Background unpicked MS1 precursor features across m/z (y) vs RT (x)
    bg_dots: List[Tuple[float, float, float]] = []
    for k in range(18):
        rx = 26.0 + ((k * 19 + v * 7) % 76)
        ry = 26.0 + ((k * 29 + v * 11) % 72)
        bg_dots.append((rx, ry, 1.55))
    els.append(path(dots_path(bg_dots), fill=pg["base"], stroke="none"))

    # Top-N narrow DDA isolation windows (tall narrow vertical time-slice + tiny m/z box)
    n_picks = 4 + (v % 4)
    pick_pts: List[Tuple[float, float]] = []
    for k in range(n_picks):
        px = 29.0 + k * (70.0 / max(1, n_picks - 1)) + ((v + k) % 3) * 1.6
        py = 31.0 + ((k * 23 + v * 13) % 58)
        pick_pts.append((clamp(px, 24.0, 102.0), clamp(py, 26.0, 96.0)))

    # Sequential DDA scan path connecting top-N selected precursors
    els.append(path(poly_d(pick_pts), fill="none", stroke=p2["shade"], sw=1.0, dash="2.5 2", role="detail"))
    for idx_p, (px, py) in enumerate(pick_pts):
        els.append(rect(px - 4.2, py - 2.6, 8.4, 5.2, rx=1.2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(px, py, 1.9, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        # Dynamic exclusion tail after precursor
        if idx_p < 3:
            els.append(line(px + 4.5, py, clamp(px + 13.5, 24.0, 106.0), py, stroke=p2["base"], sw=1.0, dash="1.5 2"))
    return els


# --- 08. DIA Wide-Window m/z-RT Isolation Grid ---
def r08_dia_wide_window_grid(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    style = cfg.get("style", ("fixed", "variable", "staggered", "diagonal")[v % 4])
    els.extend(axes_frame(20.0, 20.0, 108.0, 106.0, pg, tx=5, ty=4, grid=False))

    x0, x1, y0, y1 = 22.0, 106.0, 22.0, 104.0
    n_win = 5 + (v % 4)

    if style == "diagonal":
        # Mobility-synchronized diagonal ion-mobility / m/z parallelogram isolation polygons
        n_steps = 4 + (v % 3)
        step_x = (x1 - x0) / n_steps
        for k in range(n_steps):
            xa = x0 + k * step_x + 1.0
            xb = xa + step_x - 2.2
            ya = y1 - 14.0 - k * ((y1 - y0 - 24.0) / n_steps)
            yb = ya - 16.0
            pts = [cxy(xa, ya), cxy(xb, ya - 6.0), cxy(xb, yb - 6.0), cxy(xa, yb)]
            pal = p if k % 2 == 0 else p2
            els.append(polygon(pts, fill=pal["tint"], stroke=pal["stroke"], sw=1.25, role="contour"))
    else:
        # Wide horizontal m/z isolation bands tiled across RT cycles
        y_edges: List[float] = [y0]
        if style == "variable":
            # Denser narrow windows in middle m/z (500-750), wider at edges
            weights = [1.8, 1.1, 0.8, 0.8, 1.1, 1.7][:n_win]
            tot = sum(weights)
            acc = y0
            for w in weights:
                acc += (y1 - y0) * w / tot
                y_edges.append(acc)
        else:
            for k in range(1, n_win + 1):
                y_edges.append(y0 + (y1 - y0) * k / n_win)

        for k in range(len(y_edges) - 1):
            ya, yb = y_edges[k] + 0.8, y_edges[k + 1] - 0.8
            pal = p if k % 2 == 0 else p2
            els.append(rect(x0 + 1.0, ya, (x1 - x0) - 2.0, max(3.5, yb - ya), rx=1.2, fill=pal["tint"], stroke=pal["stroke"], sw=1.1, role="contour"))
            if style == "staggered":
                # Overlapping 50%-shifted second cycle column
                mid_x = 0.5 * (x0 + x1)
                els.append(line(mid_x, ya, mid_x, yb, stroke=pal["shade"], sw=0.95, dash="2 2"))
                if k + 1 < len(y_edges) - 1:
                    ym = 0.5 * (ya + yb)
                    els.append(line(mid_x + 2.0, ym, x1 - 2.0, ym, stroke=p2["stroke"], sw=0.95, dash="3 2"))

    # Co-eluting multiplexed peptide ion features inside windows
    feats = [(28.0 + ((k * 17 + v * 5) % 72), 28.0 + ((k * 23 + v * 9) % 68), 1.75) for k in range(14)]
    els.append(path(dots_path(feats), fill=p["stroke"], stroke="none"))
    # Vertical scan cycle progression indicator
    cx_scan = 36.0 + (v % 5) * 14.0
    els.append(line(cx_scan, y0, cx_scan, y1, stroke=p2["stroke"], sw=1.2, dash="3 2"))
    els.append(arrow_head(cx_scan, y0 + 3.0, 0.0, -1.0, 3.6, p2["base"], p2["stroke"]))
    return els


# --- 09. MS1 Isotopic Fine-Structure Envelope ---
def r09_ms1_isotope_envelope(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    els.extend(axes_frame(20.0, 22.0, 108.0, 102.0, pg, tx=5, ty=4, grid=True))

    z = cfg.get("z", 1 + (v % 5))
    mass_shift = cfg.get("mass_shift", (v % 4) * 0.6)  # higher MW shifts apex from M0 to M+1/M+2
    lam = 0.75 + mass_shift * 1.15  # Poisson averagine parameter
    spacing = max(5.2, 13.5 - z * 1.6)
    x_start = 30.0 + (v % 4) * 3.0
    n_iso = min(8, int((102.0 - x_start) / spacing))

    raw_h = [(lam ** k) * math.exp(-lam) / math.factorial(k) for k in range(n_iso)]
    mx = max(raw_h)
    sticks: List[Tuple[float, float]] = []
    env_pts: List[Tuple[float, float]] = []
    for k, rh in enumerate(raw_h):
        x = x_start + k * spacing
        h = 64.0 * (rh / mx)
        sticks.append((x, h))
        env_pts.append((x, clamp(101.5 - h, 24.0, 101.5)))

    # Smooth isotopic envelope curve behind sticks
    els.append(path(poly_d(env_pts) + f" L {fmt(env_pts[-1][0])} 101.5 L {fmt(env_pts[0][0])} 101.5 Z", fill=p["tint"], stroke="none"))
    els.append(path(poly_d(env_pts), fill="none", stroke=p["base"], sw=1.15, dash="3 2", role="detail"))
    # Centroid isotopic peaks batched into 1 path
    els.append(path(stick_path(sticks, 101.5), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    # Monoisotopic M0 marker diamond
    m0_x, m0_y = env_pts[0]
    els.append(polygon([cxy(m0_x, m0_y - 4.2), cxy(m0_x + 3.2, m0_y), cxy(m0_x, m0_y + 4.2), cxy(m0_x - 3.2, m0_y)], fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    # Delta m/z = 1/z spacing caliper bracket between M0 and M+1
    if len(sticks) >= 2:
        x_a, x_b = sticks[0][0], sticks[1][0]
        by = 28.0 + (v % 3) * 3.0
        els.append(path(f"M {fmt(x_a)} {fmt(by + 3.5)} L {fmt(x_a)} {fmt(by)} L {fmt(x_b)} {fmt(by)} L {fmt(x_b)} {fmt(by + 3.5)}", fill="none", stroke=p2["stroke"], sw=1.1, role="detail"))
    # Optional chimeric overlapping minor isotope cluster
    if cfg.get("chimeric", v % 3 == 2):
        sec_sticks = [(x_start + spacing * 0.45 + k * spacing, h * 0.48) for k, (_, h) in enumerate(sticks[:4])]
        els.append(path(stick_path(sec_sticks, 101.5), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    return els


# --- 10. MS2 Peptide b/y Fragment Ion Ladder ---
def r10_ms2_by_fragment_ladder(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    mirror = cfg.get("mirror", v % 4 == 3)
    y_mid = 66.0 if mirror else 102.0
    y_top = 34.0 if not mirror else 22.0

    # Top peptide backbone sequence-ladder strip with b/y cleavage hooks
    if not mirror:
        n_res = 5 + (v % 4)
        bx0 = 24.0
        step = 76.0 / n_res
        for k in range(n_res):
            rx = bx0 + k * step
            els.append(rect(rx + 1.0, 18.0, step - 2.2, 8.0, rx=2.0, fill=p["tint"] if k % 2 == 0 else p2["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
            if k > 0:
                # Authentic b-ion (top-left) and y-ion (bottom-right) cleavage bracket
                els.append(path(f"M {fmt(rx - 2.0)} 16.0 L {fmt(rx)} 16.0 L {fmt(rx)} 28.0 L {fmt(rx + 2.0)} 28.0", fill="none", stroke=p2["stroke"], sw=1.0, role="detail"))

    els.extend(axes_frame(20.0, y_top, 108.0, 104.0 if mirror else y_mid, pg, tx=5, ty=3, grid=False))
    if mirror:
        els.append(line(20.0, y_mid, 108.0, y_mid, stroke=pg["stroke"], sw=1.35, role="contour"))

    # b-ion series (primary palette) and y-ion series (secondary palette)
    b_sticks: List[Tuple[float, float]] = []
    y_sticks: List[Tuple[float, float]] = []
    max_h = 36.0 if mirror else 56.0
    for k in range(6):
        bx = 26.0 + k * 12.2 + (v % 3) * 1.4
        bh = max_h * (0.28 + 0.68 * ((k * 7 + v * 3) % 11) / 10.0)
        b_sticks.append((bx, bh))
        yx = 32.0 + k * 12.6 + ((v + 1) % 3) * 1.2
        yh = max_h * (0.35 + 0.62 * ((k * 5 + v * 7 + 2) % 11) / 10.0)
        y_sticks.append((yx, yh))

    els.append(path(stick_path(b_sticks, y_mid), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(stick_path(y_sticks, y_mid), fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))
    # Peak-top dots distinguishing b vs y series
    b_dots = [(x, y_mid - h, 1.55) for x, h in b_sticks[:4]]
    y_dots = [(x, y_mid - h, 1.75) for x, h in y_sticks[:4]]
    els.append(path(dots_path(b_dots), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    els.append(path(dots_path(y_dots), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))

    if mirror:
        # Downward library reference mirror spectrum
        inv_cmds = [f"M {fmt(clamp(x))} {fmt(y_mid)} L {fmt(clamp(x))} {fmt(clamp(y_mid + h * 0.92, y_mid, 103.5))}" for x, h in y_sticks]
        els.append(path(" ".join(inv_cmds), fill="none", stroke=p["shade"], sw=1.35, role="contour"))
    else:
        # Neutral loss (-H3PO4 / -H2O) horizontal delta bracket on tallest y-ion
        tx, th = max(y_sticks, key=lambda t: t[1])
        ty = clamp(y_mid - th, y_top + 2.0, y_mid - 10.0)
        els.append(path(f"M {fmt(clamp(tx - 11.0, 22.0, 96.0))} {fmt(ty + 4.0)} L {fmt(clamp(tx - 11.0, 22.0, 96.0))} {fmt(ty)} L {fmt(tx)} {fmt(ty)}", fill="none", stroke=p2["shade"], sw=1.0, dash="2 2"))
    return els


# --- 11. Isobaric Multiplex Reporter-Ion Plexing ---
def r11_isobaric_reporter_plex(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    plex = cfg.get("plex", (6, 8, 10, 11, 16, 18)[v % 6])

    # Top schematic of isobaric tag: [Reporter] -- [Mass Balancer] -- [Amine-Reactive NHS]
    els.append(rect(18.0, 18.0, 26.0, 14.0, rx=3.5, fill=p2["base"], stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(rect(51.0, 18.0, 26.0, 14.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(rect(84.0, 18.0, 24.0, 14.0, rx=3.5, fill=pg["tint"], stroke=pg["stroke"], sw=1.35, role="contour"))
    els.append(line(44.0, 25.0, 51.0, 25.0, stroke=p2["stroke"], sw=1.4, dash="2 1.8"))
    els.append(line(77.0, 25.0, 84.0, 25.0, stroke=pg["stroke"], sw=1.4))
    # Heavy isotope substitution dots shifting between reporter & balancer (constant total mass!)
    n_heavy = 1 + (v % 4)
    h_dots = [(22.0 + k * 4.8, 25.0, 1.8) for k in range(n_heavy)] + [(55.0 + k * 4.8, 25.0, 1.8) for k in range(5 - n_heavy)]
    els.append(path(dots_path(h_dots), fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
    # HCD/MS3 cleavage dashed line + downward arrow to reporter cluster
    els.append(line(47.5, 33.5, 47.5, 43.0, stroke=p2["stroke"], sw=1.15))
    els.append(arrow_head(47.5, 44.5, 0.0, 1.0, 3.8, p2["base"], p2["stroke"]))

    # Low-m/z Reporter-Ion Cluster Spectrum (126..134 Da)
    els.extend(axes_frame(20.0, 48.0, 108.0, 104.0, pg, tx=max(2, min(6, plex // 2)), ty=3, grid=True))
    n_bars = min(14, max(4, plex))
    bw = 74.0 / n_bars
    stick_a: List[Tuple[float, float]] = []
    stick_b: List[Tuple[float, float]] = []
    for k in range(n_bars):
        rx = 26.0 + (k + 0.5) * bw
        # Differential expression fold-change profile across plex channels
        cond = k >= n_bars // 2
        base_h = 16.0 + 30.0 * (0.18 + 0.82 * (((k * 7 + v * 5) % 13) / 12.0))
        if cond:
            base_h = min(50.0, base_h * (1.26 if v % 2 == 0 else 0.70))
        if cond:
            stick_b.append((rx, base_h))
        else:
            stick_a.append((rx, base_h))
    els.append(path(stick_path(stick_a, 103.5), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path(stick_path(stick_b, 103.5), fill="none", stroke=p2["stroke"], sw=1.55, role="contour"))
    # Highlight reporter zoom window
    els.append(path("M 23 50 L 105 50 L 105 102 L 23 102 Z", fill="none", stroke=p2["base"], sw=0.95, dash="3 2.5", role="detail"))
    return els


# --- 12. SILAC Heavy/Light Peak Pairs ---
def r12_silac_heavy_light_pairs(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    triplex = cfg.get("triplex", v % 4 == 3)
    ratio = cfg.get("ratio", (1.0, 0.45, 1.8, 0.7, 1.4)[v % 5])

    els.extend(axes_frame(20.0, 22.0, 108.0, 104.0, pg, tx=5, ty=4, grid=True))
    h_light = (52.0 if ratio <= 1.1 else 36.0) + ((v % 5) - 2) * 2.2
    h_heavy = clamp(h_light * ratio, 14.0, 68.0)
    x_l = 26.0 + (v % 5) * 1.9
    dmz = (23.0 + (v % 3) * 2.0) if triplex else (32.0 + (v % 7) * 2.6)
    iso_step = 4.6 + (v % 3) * 0.65

    # Light isotopic envelope (M0, M+1, M+2, M+3)
    l_sticks = [(x_l + k * iso_step, h_light * f) for k, f in enumerate((1.0, 0.62, 0.28, 0.10))]
    els.append(path(stick_path(l_sticks, 103.5), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(x_l, clamp(103.5 - h_light - 4.0, 25.0, 96.0), 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Medium envelope if triplex
    if triplex:
        h_med = 0.5 * (h_light + h_heavy) + ((v % 3) - 1) * 4.5
        x_m = x_l + dmz
        m_sticks = [(x_m + k * iso_step, h_med * f) for k, f in enumerate((1.0, 0.62, 0.28, 0.10))]
        els.append(path(stick_path(m_sticks, 103.5), fill="none", stroke=PALETTES["muted_ochre"]["stroke"], sw=1.45, role="contour"))
        els.append(circle(x_m, clamp(103.5 - h_med - 4.0, 25.0, 96.0), 3.2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.0, role="detail"))

    # Heavy isotopic envelope (Arg10/Lys8 shifted)
    x_h = clamp(x_l + (dmz * 2.0 if triplex else dmz), 52.0, 88.0)
    h_sticks = [(x_h + k * iso_step, h_heavy * f) for k, f in enumerate((1.0, 0.64, 0.30, 0.11))]
    els.append(path(stick_path(h_sticks, 103.5), fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
    els.append(circle(x_h, clamp(103.5 - h_heavy - 4.0, 25.0, 96.0), 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))

    # Connecting Delta-m/z shift arrow & H/L ratio step bar
    y_arc = clamp(min(103.5 - h_light, 103.5 - h_heavy) - 10.0, 24.0, 46.0)
    els.append(path(f"M {fmt(x_l)} {fmt(y_arc + 4.0)} L {fmt(x_l)} {fmt(y_arc)} L {fmt(x_h)} {fmt(y_arc)} L {fmt(x_h)} {fmt(y_arc + 4.0)}", fill="none", stroke=pg["stroke"], sw=1.1, dash="3 2", role="detail"))
    els.append(arrow_head(x_h - 1.5, y_arc, 1.0, 0.0, 3.6, p2["base"], p2["stroke"]))
    return els


# --- 13. Phosphopeptide IMAC / TiO2 Affinity Enrichment ---
def r13_phospho_imac_tio2_enrichment(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    kind = cfg.get("kind", "tio2" if v % 2 == 0 else "imac")
    cx, cy = 64.0, 68.0
    br = 17.0 + (v % 5) * 1.25

    # Central TiO2 microsphere or IMAC chelation agarose bead
    els.append(circle(cx, cy, br, fill=pg["tint"], stroke=pg["stroke"], sw=1.45, role="contour"))
    if kind == "tio2":
        # Crystalline TiO2 facet hexagon inside microsphere
        els.append(polygon(kit.regular_polygon_pts(cx, cy, br * 0.56, 6, rot_deg=15 + v * 9), fill=pg["base"], stroke=pg["stroke"], sw=1.0, role="detail"))
    else:
        # Crosslinked agarose mesh rotated by variant inside IMAC bead
        rad_m = math.radians(v * 13.0)
        cm, sm = math.cos(rad_m) * br * 0.62, math.sin(rad_m) * br * 0.62
        els.append(path(f"M {fmt(cx - cm)} {fmt(cy - sm)} L {fmt(cx + cm)} {fmt(cy + sm)} M {fmt(cx + sm)} {fmt(cy - cm)} L {fmt(cx - sm)} {fmt(cy + cm)}", fill="none", stroke=pg["shade"], sw=1.0, role="detail"))

    # Radial metal-ion chelators (Fe3+/Ga3+/Ti4+) capturing bidentate phosphopeptides
    n_bound = 3 + (v % 4)
    for k in range(n_bound):
        ang = math.radians(-145.0 + k * (290.0 / max(1, n_bound - 1)) + (v % 7) * 4.5 - 12.0)
        ca, sa = math.cos(ang), math.sin(ang)
        mx, my = cx + (br + 5.5) * ca, cy + (br + 5.5) * sa
        px, py = cx + (br + 14.5) * ca, cy + (br + 14.5) * sa
        # Chelator stem + metal ion node
        els.append(line(cx + br * ca, cy + br * sa, mx, my, stroke=pg["stroke"], sw=1.15))
        els.append(circle(mx, my, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
        # Bidentate O-P-O bridges to tetrahedral phosphate
        nx, ny = -sa, ca
        els.append(line(mx + 2.0 * nx, my + 2.0 * ny, px + 2.2 * nx, py + 2.2 * ny, stroke=p["stroke"], sw=1.0))
        els.append(line(mx - 2.0 * nx, my - 2.0 * ny, px - 2.2 * nx, py - 2.2 * ny, stroke=p["stroke"], sw=1.0))
        # Phosphate circle + wavy peptide chain
        els.append(circle(px, py, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        tx, ty = cx + (br + 24.5) * ca, cy + (br + 24.5) * sa
        els.append(path(f"M {fmt(clamp(px + 3.5 * ca))} {fmt(clamp(py + 3.5 * sa))} Q {fmt(clamp(tx + 4.0 * nx))} {fmt(clamp(ty + 4.0 * ny))} {fmt(clamp(tx + 3.0 * ca))} {fmt(clamp(ty + 3.0 * sa))}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # Unbound non-phosphorylated peptide washing past in flow-through at top
    els.append(path(f"M 18 {fmt(21 + (v % 5) * 1.4)} Q 38 17 56 23 T 94 21", fill="none", stroke=pg["shade"], sw=1.1, dash="3 2", role="detail"))
    els.append(arrow_head(96.0, 21.0, 1.0, 0.0, 3.6, pg["base"], pg["stroke"]))
    return els


# --- 14. Ubiquitin di-Gly (K-epsilon-GG) Immunoaffinity Capture ---
def r14_ubiquitin_digly_capture(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    cx, cy = 64.0, 84.0 + ((v % 5) - 2) * 1.4
    br = 16.5 + (v % 5) * 1.2

    # Protein A/G agarose capture bead at bottom
    els.append(circle(cx, cy, br, fill=pg["tint"], stroke=pg["stroke"], sw=1.4, role="contour"))
    els.append(circle(cx, cy, br * (0.48 + (v % 4) * 0.06), fill="none", stroke=pg["base"], sw=1.0, role="detail"))

    # Y-shaped anti-K-epsilon-GG antibodies anchored to bead (2 or 3 with varied splay & arm length)
    splay = 26.0 + (v % 7) * 3.2
    angles = (-splay, splay) if v % 2 == 0 else (-splay * 0.92, (v % 3 - 1) * 5.0, splay * 0.92)
    stem_len = 12.0 + (v % 4) * 1.6
    for idx_a, ang_d in enumerate(angles):
        rad = math.radians(ang_d - 90.0)
        ca, sa = math.cos(rad), math.sin(rad)
        nx, ny = -sa, ca
        # Fc stem
        x0, y0 = cx + br * ca, cy + br * sa
        xj, yj = cx + (br + stem_len) * ca, cy + (br + stem_len) * sa
        # Left & right Fab arms
        arm_l = 10.0 + ((v + idx_a) % 3) * 1.2
        xl, yl = xj + arm_l * (ca * 0.72 - nx * 0.68), yj + arm_l * (sa * 0.72 - ny * 0.68)
        xr, yr = xj + arm_l * (ca * 0.72 + nx * 0.68), yj + arm_l * (sa * 0.72 + ny * 0.68)
        els.append(path(f"M {fmt(clamp(x0))} {fmt(clamp(y0))} L {fmt(clamp(xj))} {fmt(clamp(yj))} M {fmt(clamp(xj))} {fmt(clamp(yj))} L {fmt(clamp(xl))} {fmt(clamp(yl))} M {fmt(clamp(xj))} {fmt(clamp(yj))} L {fmt(clamp(xr))} {fmt(clamp(yr))}", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Captured K-epsilon-GG branched tryptic peptide sitting in Fab cradle
        px, py = xj + (arm_l + 0.5) * ca, yj + (arm_l + 0.5) * sa
        els.append(circle(clamp(px), clamp(py), 3.3, fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
        # di-Gly (G-G) two-bead stub (or branched / 3-bead poly-Ub chain indicator on v % 5 == 4)
        g1x, g1y = px + 6.2 * ca, py + 6.2 * sa
        g2x, g2y = px + 11.5 * ca, py + 11.5 * sa
        els.append(line(clamp(px), clamp(py), clamp(g2x), clamp(g2y), stroke=p2["stroke"], sw=1.1))
        els.append(circle(clamp(g1x), clamp(g1y), 2.3, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
        els.append(circle(clamp(g2x), clamp(g2y), 2.3, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
        # Substrate peptide flanking backbone
        pep_l = 7.5 + (v % 3) * 1.4
        els.append(line(clamp(px - pep_l * nx), clamp(py - pep_l * ny), clamp(px + pep_l * nx), clamp(py + pep_l * ny), stroke=p["shade"], sw=1.2))
    return els


# --- 15. Crosslinking MS (XL-MS) Intra/Inter-Protein Contact Arcs ---
def r15_xlms_contact_arcs(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    circular = cfg.get("circular", v % 2 == 0)

    if circular:
        cx, cy, R = 64.0, 64.0, 40.0 + (v % 3) * 1.6
        n_sub = 2 + (v % 3)
        gap_deg = 14.0
        span = (360.0 - n_sub * gap_deg) / n_sub
        # Outer subunit circular tracks
        anchors: List[Tuple[float, float, int]] = []
        for s in range(n_sub):
            a0 = s * (span + gap_deg) - 90.0 + (v % 5) * 7.0
            a1 = a0 + span
            pts_out = [(cx + R * math.cos(math.radians(a0 + span * i / 18.0)), cy + R * math.sin(math.radians(a0 + span * i / 18.0))) for i in range(19)]
            pal = p if s % 2 == 0 else p2
            els.append(path(poly_d(pts_out), fill="none", stroke=pal["base"], sw=1.65, role="contour"))
            els.append(path(poly_d([(cx + (R + 4.2) * math.cos(math.radians(a0 + span * i / 18.0)), cy + (R + 4.2) * math.sin(math.radians(a0 + span * i / 18.0))) for i in range(19)]), fill="none", stroke=pal["stroke"], sw=1.1, role="detail"))
            for k in range(3):
                ang = math.radians(a0 + span * (0.2 + 0.3 * k))
                anchors.append((cx + (R - 2.0) * math.cos(ang), cy + (R - 2.0) * math.sin(ang), s))
        # Inter-protein & intra-protein quadratic Bezier chords curving through center
        intra_cmds: List[str] = []
        inter_cmds: List[str] = []
        n_a = len(anchors)
        for k in range(min(9, n_a)):
            ax, ay, sa = anchors[k]
            bx, by, sb = anchors[(k * 2 + 1 + (v % 3)) % n_a]
            if sa == sb:
                # Intra-protein arc
                mx, my = 0.5 * (ax + bx) * 0.72 + cx * 0.28, 0.5 * (ay + by) * 0.72 + cy * 0.28
                intra_cmds.append(f"M {fmt(ax)} {fmt(ay)} Q {fmt(mx)} {fmt(my)} {fmt(bx)} {fmt(by)}")
            else:
                inter_cmds.append(f"M {fmt(ax)} {fmt(ay)} Q {fmt(cx)} {fmt(cy)} {fmt(bx)} {fmt(by)}")
        if intra_cmds:
            els.append(path(" ".join(intra_cmds), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        if inter_cmds:
            els.append(path(" ".join(inter_cmds), fill="none", stroke=p2["stroke"], sw=1.3, role="contour"))
        els.append(path(dots_path([(x, y, 2.0) for x, y, _ in anchors]), fill=WHITE_LUMEN, stroke=pg["stroke"], sw=0.95, role="detail"))
        # Inner distance-restraint threshold ring (e.g., 30 A C-alpha cutoff)
        els.append(path(dots_path([(cx, cy, R * 0.42)]), fill="none", stroke=pg["base"], sw=0.85, dash="2.5 2.5", role="detail"))
    else:
        # Linear two-domain / heterodimer XL-MS contact arc diagram
        y_bar = 76.0 + (v % 3) * 2.5
        els.append(rect(18.0, y_bar, 42.0, 11.0, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(68.0, y_bar, 42.0, 11.0, rx=3.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
        # Subdomain architecture ticks inside subunit bars
        els.append(rect(24.0, y_bar + 2.0, 12.0, 7.0, rx=1.2, fill=p["base"], stroke="none"))
        els.append(rect(76.0, y_bar + 2.0, 14.0, 7.0, rx=1.2, fill=p2["base"], stroke="none"))
        # Intra-protein loops below/above bars + inter-protein tall arcs above
        intra_d: List[str] = []
        inter_d: List[str] = []
        for k in range(3):
            x1 = 23.0 + k * 9.0 + (v % 3) * 1.5
            x2 = x1 + 11.0 + (k % 2) * 5.0
            h = 12.0 + k * 4.0
            intra_d.append(f"M {fmt(x1)} {fmt(y_bar + 11.0)} Q {fmt(0.5 * (x1 + x2))} {fmt(clamp(y_bar + 11.0 + h))} {fmt(x2)} {fmt(y_bar + 11.0)}")
        for k in range(4 + (v % 3)):
            x1 = 22.0 + ((k * 11 + v * 3) % 34)
            x2 = 72.0 + ((k * 9 + v * 5) % 34)
            peak_y = clamp(y_bar - 18.0 - k * 8.2, 18.0, y_bar - 12.0)
            inter_d.append(f"M {fmt(x1)} {fmt(y_bar)} Q {fmt(0.5 * (x1 + x2))} {fmt(peak_y)} {fmt(x2)} {fmt(y_bar)}")
        els.append(path(" ".join(intra_d), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        els.append(path(" ".join(inter_d), fill="none", stroke=p2["stroke"], sw=1.35, role="contour"))
        # Cleavable crosslinker midpoint markers & terminal caps
        for k in range(3):
            els.append(circle(64.0, clamp(y_bar - 11.0 - k * 6.5, 22.0, y_bar - 8.0), 2.1, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        els.append(circle(18.0, y_bar + 5.5, 2.2, fill=p["stroke"], stroke="none"))
        els.append(circle(110.0, y_bar + 5.5, 2.2, fill=p2["stroke"], stroke="none"))
    return els


# --- 16. HDX-MS Deuterium Uptake Kinetic Curves ---
def r16_hdxms_uptake_curves(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    els.extend(axes_frame(20.0, 20.0, 108.0, 104.0, pg, tx=5, ty=4, grid=True))

    k_apo = 0.045 + (v % 5) * 0.015
    k_holo = 0.018 + (v % 4) * 0.008
    amp_apo = 56.0 + (v % 4) * 4.5
    amp_holo = amp_apo * (0.48 + (v % 3) * 0.11)
    if cfg.get("deprotect", v % 5 == 4):
        amp_apo, amp_holo = amp_holo, amp_apo

    x_pts = [22.0 + 82.0 * i / 36.0 for i in range(37)]
    apo_pts = [(x, clamp(102.0 - amp_apo * (1.0 - math.exp(-k_apo * (x - 21.0))), 22.0, 102.0)) for x in x_pts]
    holo_pts = [(x, clamp(102.0 - amp_holo * (1.0 - math.exp(-k_holo * (x - 21.0))), 22.0, 102.0)) for x in x_pts]

    # Shaded protection delta zone between apo and ligand-bound curves
    band = apo_pts + list(reversed(holo_pts))
    els.append(polygon(band, fill=p["tint"], stroke="none"))
    els.append(path(poly_d(apo_pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(path(poly_d(holo_pts), fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))

    # Experimental timepoint markers (10s, 1m, 10m, 1h, 4h) with vertical SD error bars
    sample_idx = (3, 9, 17, 26, 35)
    err_cmds: List[str] = []
    a_dots: List[Tuple[float, float, float]] = []
    h_dots: List[Tuple[float, float, float]] = []
    for si in sample_idx:
        ax, ay = apo_pts[si]
        hx, hy = holo_pts[si]
        a_dots.append((ax, ay, 2.2))
        h_dots.append((hx, hy, 2.2))
        err_cmds.append(f"M {fmt(ax)} {fmt(clamp(ay - 3.5))} L {fmt(ax)} {fmt(clamp(ay + 3.5))} M {fmt(hx)} {fmt(clamp(hy - 3.0))} L {fmt(hx)} {fmt(clamp(hy + 3.0))}")
    els.append(path(" ".join(err_cmds), fill="none", stroke=pg["stroke"], sw=0.9, role="detail"))
    els.append(path(dots_path(a_dots), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(path(dots_path(h_dots), fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))

    # Delta-D vertical protection arrow at late timepoint
    ax_end, ay_end = apo_pts[30]
    _, hy_end = holo_pts[30]
    if abs(hy_end - ay_end) > 8.0:
        els.append(line(ax_end, ay_end + 3.0, ax_end, hy_end - 3.0, stroke=p2["stroke"], sw=1.2))
        els.append(arrow_head(ax_end, hy_end - 2.5 if hy_end > ay_end else hy_end + 2.5, 0.0, 1.0 if hy_end > ay_end else -1.0, 3.6, p2["base"], p2["stroke"]))
    return els


# --- 17. HDX-MS Peptide Coverage & Woods Protection Heatmap ---
def r17_hdxms_protection_heatmap(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    woods = cfg.get("woods", v % 2 == 0)

    if woods:
        # Woods differential Delta-%D peptide bar plot + domain bar at top
        els.append(rect(20.0, 18.0, 88.0, 8.0, rx=2.5, fill=pg["tint"], stroke=pg["stroke"], sw=1.2, role="contour"))
        els.append(rect(28.0 + (v % 3) * 4.0, 18.0, 24.0, 8.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(68.0 - (v % 3) * 3.0, 18.0, 26.0, 8.0, rx=2.0, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))
        els.extend(axes_frame(20.0, 32.0, 108.0, 104.0, pg, tx=5, ty=4, grid=False))
        y0 = 68.0
        els.append(line(20.0, y0, 108.0, y0, stroke=pg["stroke"], sw=1.2))
        # Significance threshold bands (+0.5 Da / -0.5 Da)
        els.append(line(21.0, y0 - 11.0, 107.0, y0 - 11.0, stroke=pg["shade"], sw=0.95, dash="3 2.5"))
        els.append(line(21.0, y0 + 11.0, 107.0, y0 + 11.0, stroke=pg["shade"], sw=0.95, dash="3 2.5"))
        # Overlapping peptic peptide horizontal bars positioned at their Δ%D
        n_pep = 9 + (v % 4)
        for k in range(n_pep):
            px = 23.0 + (k * 7.8) % 68.0
            pw = 11.0 + ((k + v) % 4) * 3.0
            delta = ((k * 13 + v * 7) % 19 - 9) * 3.1
            py = clamp(y0 - delta, 36.0, 99.0)
            pal = p if delta < -8.0 else (p2 if delta > 8.0 else pg)
            els.append(rect(clamp(px, 21.5, 94.0), py - 2.0, min(pw, 106.0 - px), 4.0, rx=1.2, fill=pal["base"], stroke=pal["stroke"], sw=0.95, role="detail"))
    else:
        # Multi-timepoint HDX protection heatmap grid (peptides x timepoints) + domain coverage bar
        rows = 4 + (v % 3)
        cols = 5 + ((v // 2) % 2)
        x0, y0 = 22.0, 28.0
        cw, ch = 84.0 / cols, 70.0 / rows
        # Top domain bar highlighting protected/deprotected region
        d_start = 24.0 + (v % 7) * 5.0
        els.append(rect(20.0, 18.0, 88.0, 6.0, rx=2.0, fill=pg["tint"], stroke=pg["stroke"], sw=1.0, role="detail"))
        els.append(rect(d_start, 18.0, 24.0 + (v % 4) * 3.0, 6.0, rx=1.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(x0 - 2.0, y0 - 2.0, 88.0, 74.0, rx=2.5, fill=WHITE_LUMEN, stroke=pg["stroke"], sw=1.35, role="contour"))
        for r in range(rows):
            for c in range(cols):
                score = ((r * 3 + c * 2 + v) % 6)
                fill_c = p["shade"] if score == 0 else (p["base"] if score == 1 else (p["tint"] if score == 2 else (pg["tint"] if score == 3 else (p2["tint"] if score == 4 else p2["base"]))))
                els.append(rect(x0 + c * cw + 1.0, y0 + r * ch + 1.0, cw - 2.0, ch - 2.0, rx=1.2, fill=fill_c, stroke=pg["shade"], sw=0.85, role="detail"))
        # Colorbar legend strip at bottom with variant-specific significance tick
        for k, col in enumerate((p["shade"], p["base"], p["tint"], p2["tint"], p2["base"])):
            els.append(rect(28.0 + k * 14.4, 104.5, 14.0, 5.5, rx=1.0, fill=col, stroke=pg["stroke"], sw=0.85, role="detail"))
        tx_leg = 32.0 + (v % 11) * 5.8
        els.append(line(tx_leg, 102.5, tx_leg, 111.5, stroke=p2["stroke"], sw=1.1))
    return els


# --- 18. Native MS Intact Complex Charge-State Envelope ---
def r18_native_ms_charge_envelope(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    els.extend(axes_frame(20.0, 22.0, 108.0, 102.0, pg, tx=5, ty=3, grid=True))

    # Main intact oligomer Gaussian charge-state distribution at high m/z
    c_main = 66.0 + ((v % 5) - 2) * 3.5
    w_main = 12.0 + (v % 3) * 2.5
    n_peaks = 6 + (v % 4)
    main_sticks: List[Tuple[float, float]] = []
    env_pts: List[Tuple[float, float]] = []
    for k in range(n_peaks):
        u = (k - (n_peaks - 1) / 2.0)
        x = clamp(c_main + u * (5.8 + (v % 3) * 0.7), 24.0, 104.0)
        h = 62.0 * math.exp(-0.5 * ((x - c_main) / w_main) ** 2)
        main_sticks.append((x, h))
        env_pts.append((x, clamp(101.5 - h, 24.0, 101.5)))
    els.append(path(poly_d(env_pts), fill="none", stroke=p["base"], sw=1.15, dash="3 2", role="detail"))
    els.append(path(stick_path(main_sticks, 101.5), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # Secondary charge envelope (ejected unfolded monomer at low m/z OR dimer/ligand-bound shift)
    c_sec = 34.0 + (v % 4) * 3.0 if v % 2 == 0 else clamp(c_main + 24.0, 80.0, 98.0)
    sec_sticks: List[Tuple[float, float]] = []
    for k in range(4):
        x = clamp(c_sec + (k - 1.5) * 4.4, 23.0, 105.0)
        h = 34.0 * math.exp(-0.5 * ((x - c_sec) / 6.5) ** 2)
        sec_sticks.append((x, h))
    els.append(path(stick_path(sec_sticks, 101.5), fill="none", stroke=p2["stroke"], sw=1.45, role="contour"))

    # Intact multiprotein complex oligomer cartoon inset at top-left
    n_sub = 3 + (v % 4)
    icx, icy = 34.0, 36.0
    for k in range(n_sub):
        ang = math.radians(k * 360.0 / n_sub + v * 15.0)
        els.append(circle(icx + 5.8 * math.cos(ang), icy + 5.8 * math.sin(ang), 4.4, fill=p["base"] if k > 0 else p2["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    return els


# --- 19. Top-Down Intact Proteoform Fragmentation Map ---
def r19_topdown_proteoform_frag(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]

    # Intact proteoform sequence rows (3 rows of amino-acid residue blocks)
    rows = 3
    cols = 8 + (v % 3)
    x0, y0 = 20.0, 24.0
    dx = 88.0 / cols
    row_gap = 20.0

    cleave_n: List[str] = []
    cleave_c: List[str] = []
    ptm_dots: List[Tuple[float, float, float]] = []

    for r in range(rows):
        ry = y0 + r * row_gap
        # Backbone bar
        els.append(rect(x0, ry, 88.0, 7.5, rx=2.5, fill=pg["tint"], stroke=pg["stroke"], sw=1.15, role="contour"))
        for c in range(1, cols):
            cx = x0 + c * dx
            seed = (r * 11 + c * 5 + v * 3) % 7
            if seed in (0, 2, 4):
                # N-terminal c/b cleavage hook above
                cleave_n.append(f"M {fmt(cx - 2.4)} {fmt(ry - 4.0)} L {fmt(cx)} {fmt(ry - 4.0)} L {fmt(cx)} {fmt(ry + 1.0)}")
            if seed in (1, 2, 5):
                # C-terminal z/y cleavage hook below
                cleave_c.append(f"M {fmt(cx)} {fmt(ry + 6.5)} L {fmt(cx)} {fmt(ry + 11.5)} L {fmt(cx + 2.4)} {fmt(ry + 11.5)}")
            if seed == 3:
                ptm_dots.append((cx - dx * 0.5, ry + 3.75, 2.7))

    if cleave_n:
        els.append(path(" ".join(cleave_n), fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    if cleave_c:
        els.append(path(" ".join(cleave_c), fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
    if ptm_dots:
        els.append(path(dots_path(ptm_dots), fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))

    # Bottom deconvolved intact proteoform mass ladder (0P, 1P, 2P, Ac proteoforms)
    els.extend(axes_frame(20.0, 82.0, 108.0, 108.0, pg, tx=4, ty=2, grid=False))
    pf_sticks = [(32.0 + k * 14.0 + (v % 3) * 2.0, 10.0 + ((k * 7 + v * 3) % 5) * 3.5) for k in range(5)]
    els.append(path(stick_path(pf_sticks, 107.5), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(path(dots_path([(x, clamp(107.5 - h - 2.0, 84.0, 104.0), 1.8) for x, h in pf_sticks[::2]]), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    return els


# --- 20. Single-Cell Proteomics Nanodroplet Microwell Chip ---
def r20_singlecell_proteomics_chip(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    grid_n = 3 if v % 2 == 0 else 4

    # Glass/silicon hydrophobic-patterned nanowell chip substrate
    els.append(rect(18.0, 34.0, 92.0, 74.0, rx=5.0, fill=pg["tint"], stroke=pg["stroke"], sw=1.45, role="contour"))
    # Oil evaporation-barrier sheen outline
    els.append(rect(22.0, 38.0, 84.0, 66.0, rx=3.5, fill=WHITE_LUMEN, stroke=p["base"], sw=1.0, role="detail"))

    # Nanodroplet hydrophilic well array with isolated single cells
    well_r = (6.8 + (v % 3) * 0.5) if grid_n == 3 else (4.7 + (v % 3) * 0.35)
    dx = 66.0 / (grid_n - 1)
    dy = 50.0 / (grid_n - 1)
    cells: List[Tuple[float, float, float]] = []
    wells_cmds: List[str] = []
    for r in range(grid_n):
        for c in range(grid_n):
            wx = 31.0 + c * dx
            wy = 46.0 + r * dy
            rs, r2s = fmt(well_r), fmt(2.0 * well_r)
            wells_cmds.append(f"M {fmt(wx - well_r)} {fmt(wy)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0")
            # Deterministic varied single-cell occupancy + slight intra-droplet position per variant
            if ((r * 3 + c * 5 + v * 2) % 5) != 0:
                ox = (((r + c + v) % 3) - 1) * 1.3
                oy = (((r * 2 + v) % 3) - 1) * 1.1
                cells.append((wx + ox, wy + oy, well_r * (0.38 + ((r + v) % 3) * 0.05)))
    els.append(path(" ".join(wells_cmds), fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(path(dots_path(cells), fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))

    # Nanoliter piezo dispensing / capillary aspiration nozzle entering active well
    col_idx = (v + (v // 3)) % grid_n
    target_x = 31.0 + col_idx * dx
    tip_y = 32.0 + (v % 4) * 1.6
    els.append(polygon([cxy(target_x - 4.0, 16.0), cxy(target_x + 4.0, 16.0), cxy(target_x + 1.8, tip_y), cxy(target_x - 1.8, tip_y)], fill=pg["base"], stroke=pg["stroke"], sw=1.25, role="contour"))
    # Falling nano-droplet bead & chip corner optical alignment fiducials
    els.append(circle(target_x, tip_y + 4.2, 2.3 + (v % 3) * 0.3, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    for fx, fy in ((21.5, 37.5), (106.5, 37.5), (21.5, 104.5), (106.5, 104.5)):
        els.append(circle(fx, fy, 1.35, fill=pg["shade"], stroke="none"))
    return els


# --- 21. Nano-LC Capillary Column & Gradient Elution ---
def r21_lc_nano_gradient_column(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]

    # Top packed C18 fused-silica nano-LC capillary column with frit & emitter tip
    els.append(rect(18.0, 20.0, 74.0, 14.0, rx=3.0, fill=pg["tint"], stroke=pg["stroke"], sw=1.35, role="contour"))
    # Tapered emitter tip
    els.append(polygon([cxy(92.0, 20.0), cxy(108.0, 25.5), cxy(108.0, 28.5), cxy(92.0, 34.0)], fill=pg["tint"], stroke=pg["stroke"], sw=1.35, role="contour"))
    # Packed porous C18 stationary-phase silica beads inside column
    beads = [(24.0 + k * 6.5, 24.5 + (k % 2) * 5.0, 2.2) for k in range(10)]
    els.append(path(dots_path(beads), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    # Migrating separated peptide bands
    els.append(rect(36.0 + (v % 4) * 4.0, 21.0, 5.5, 12.0, rx=1.0, fill=p2["base"], stroke="none"))
    els.append(rect(62.0 + (v % 3) * 4.5, 21.0, 5.0, 12.0, rx=1.0, fill=p["shade"], stroke="none"))

    # Bottom Base-Peak Chromatogram (BPC) + dashed %B organic solvent gradient ramp
    els.extend(axes_frame(20.0, 44.0, 108.0, 104.0, pg, tx=5, ty=3, grid=True))
    # Binary %B gradient profile (linear / multi-step / concave)
    step_y = 66.0 + (v % 3) * 4.0
    grad_pts = [cxy(21.0, 100.0), cxy(32.0, 96.0), cxy(76.0, step_y), cxy(88.0, 48.0), cxy(98.0, 48.0), cxy(105.0, 100.0)]
    els.append(path(poly_d(grad_pts), fill="none", stroke=p2["stroke"], sw=1.2, dash="3.5 2", role="detail"))
    # Sharp eluting chromatographic peaks
    pks = [
        (33.0 + (v % 4) * 2.0, 26.0 + (v % 3) * 5.0, 2.2),
        (48.0 + (v % 5) * 1.8, 46.0 + (v % 4) * 3.0, 2.4),
        (63.0 + (v % 3) * 2.5, 38.0 + ((v + 1) % 4) * 4.0, 2.1),
        (78.0 + (v % 4) * 1.6, 52.0 - (v % 3) * 5.0, 2.5),
        (92.0 - (v % 3) * 1.8, 28.0 + (v % 3) * 4.0, 2.2),
    ]
    c_pts = gauss_curve(21.0, 107.0, 103.5, pks, n=52, ymin=46.0, ymax=103.5)
    els.append(path(poly_d(c_pts) + " L 107 103.5 L 21 103.5 Z", fill=p["tint"], stroke="none"))
    els.append(path(poly_d(c_pts), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    return els


# --- 22. Protease Digestion & Micro-Column Desalting ---
def r22_protease_digestion_workflow(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    stage = cfg.get("stage", "digest" if v % 2 == 0 else "desalt")

    if stage == "digest":
        # Intact folded polypeptide chain with disulfide bridges being cleaved into tryptic peptides
        pts_chain = [(20.0 + 86.0 * i / 30.0, 38.0 + 9.0 * math.sin(i * 0.65 + v * 0.4)) for i in range(31)]
        els.append(path(poly_d(pts_chain), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Cleavage sites (Lys/Arg markers) + Pac-Man protease enzyme icons
        cleave_xs = (38.0 + (v % 3) * 2.5, 64.0 + ((v + 1) % 3) * 2.0, 88.0 - (v % 3) * 2.5)
        for cx_k in cleave_xs:
            els.append(line(cx_k, 23.0, cx_k, 52.0, stroke=p2["stroke"], sw=1.1, dash="2.5 2"))
            # Protease enzyme wedge above cleavage line
            els.append(path(f"M {fmt(cx_k)} 22.0 L {fmt(cx_k + 5.0)} 18.0 A 6.2 6.2 0 1 0 {fmt(cx_k + 5.0)} 26.0 Z", fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
        # Downward reaction arrow
        els.append(line(64.0, 56.0, 64.0, 72.0, stroke=pg["stroke"], sw=1.35))
        els.append(arrow_head(64.0, 74.0, 0.0, 1.0, 4.2, pg["base"], pg["stroke"]))
        # Digested short tryptic peptide fragments below
        for k in range(4):
            fx = 20.0 + k * 23.0
            fy = 86.0 + (k % 2) * 11.0
            els.append(path(f"M {fmt(fx)} {fmt(fy)} Q {fmt(fx + 8.5)} {fmt(fy - 5.0)} {fmt(fx + 17.0)} {fmt(fy)}", fill="none", stroke=p["stroke"] if k % 2 == 0 else p2["stroke"], sw=1.55, role="contour"))
            els.append(circle(fx + 17.0, fy, 2.2, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
    else:
        # Pipette-tip C18 / SCX / suspension-trap desalting micro-column
        top_w = 18.0 + (v % 4) * 1.6
        tip_pts = [cxy(64.0 - top_w, 18.0), cxy(64.0 + top_w, 18.0), cxy(70.0, 84.0), cxy(66.0, 102.0), cxy(62.0, 102.0), cxy(58.0, 84.0)]
        els.append(polygon(tip_pts, fill=pg["tint"], stroke=pg["stroke"], sw=1.45, role="contour"))
        # Liquid sample meniscus inside tip (height varies across load/wash/elute steps)
        liq_y = 30.0 + (v % 5) * 3.5
        liq_hw = 17.0 - (liq_y - 26.0) * 0.16
        els.append(polygon([cxy(64.0 - liq_hw, liq_y), cxy(64.0 + liq_hw, liq_y), cxy(73.5, 64.0), cxy(54.5, 64.0)], fill=p["tint"], stroke="none"))
        # Stacked resin plugs / porous disks
        n_disks = 2 + (v % 4)
        for k in range(n_disks):
            dy = 62.0 + k * 5.2
            w = 19.5 - k * 2.1
            els.append(rect(64.0 - w / 2.0, dy, w, 4.2, rx=1.2, fill=p["base"] if k % 2 == 0 else p2["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        # Eluting clean peptide droplets into receiver tube
        drop_y = 105.5 + (v % 3) * 1.5
        els.append(circle(64.0, drop_y, 2.8 + (v % 2) * 0.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Salt contaminant spheres washing away on left or right side
        side_x = 28.0 + (v % 5) * 2.0 if v % 2 == 0 else 96.0 - (v % 5) * 2.0
        salts = [(side_x, 46.0 + k * 9.5 + (v % 3) * 1.5, 2.2) for k in range(3)]
        els.append(path(dots_path(salts), fill=pg["base"], stroke=pg["stroke"], sw=0.9, role="detail"))
        els.append(line(side_x, 36.0, side_x, 82.0, stroke=pg["shade"], sw=1.0, dash="2.5 2"))
        els.append(arrow_head(side_x, 84.0, 0.0, 1.0, 3.5, pg["base"], pg["stroke"]))
    return els


# --- 23. Cryo-EM Holey Carbon / Gold Grid ---
def r23_cryoem_holey_grid(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    zoom = cfg.get("zoom", ("mesh", "holes", "meniscus")[v % 3])

    if zoom == "mesh":
        # 3 mm EM grid circular rim + orthogonal mesh bars + zoomed hole inset
        cx, cy, R = 64.0, 64.0, 41.5 + (v % 5) * 0.9
        els.append(circle(cx, cy, R, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(circle(cx, cy, R - 2.8, fill="none", stroke=p["base"], sw=0.85, role="detail"))
        els.append(circle(cx, cy, R - 5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        # Mesh grid bars clipped cleanly inside inner circle
        n_bars = 4 + (v % 4)
        b_cmds: List[str] = []
        r_in = R - 6.0
        for k in range(-n_bars // 2, n_bars // 2 + 1):
            off = k * (2.0 * r_in / (n_bars + 1))
            if abs(off) < r_in - 2.0:
                span = math.sqrt(max(0.0, r_in * r_in - off * off))
                b_cmds.append(f"M {fmt(cx - span)} {fmt(cy + off)} L {fmt(cx + span)} {fmt(cy + off)}")
                b_cmds.append(f"M {fmt(cx + off)} {fmt(cy - span)} L {fmt(cx + off)} {fmt(cy + span)}")
        els.append(path(" ".join(b_cmds), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        # Central orientation index mark (rotated asymmetric notch / diamond)
        ix_r = 4.8 + (v % 3) * 0.8
        els.append(polygon(kit.regular_polygon_pts(cx, cy, ix_r, 4 if v % 2 == 0 else 3, rot_deg=v * 15.0), fill=p2["base"], stroke=p2["stroke"], sw=1.05, role="detail"))
        # Highlighted collection squares positioned uniquely per variant
        sq_s = 7.2
        sq_pool = [(-16, -16), (9, -16), (-16, 9), (9, 9), (-4, -18), (-18, -4), (11, -4)]
        for j in range(3):
            dx, dy = sq_pool[(v + j * 2) % len(sq_pool)]
            els.append(rect(cx + dx, cy + dy, sq_s, sq_s, rx=1.0, fill=p2["tint"], stroke=p2["stroke"], sw=0.95, role="detail"))
    elif zoom == "holes":
        # Regular circular holey foil array with vitrified protein particles suspended inside holes
        els.append(rect(18.0, 18.0, 92.0, 92.0, rx=6.0, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        grid_n = 3 if v % 2 == 0 else 4
        hr = (9.6 + (v % 3) * 0.7) if grid_n == 3 else (6.6 + (v % 3) * 0.5)
        dx = 60.0 / (grid_n - 1)
        particles: List[Tuple[float, float, float]] = []
        for r in range(grid_n):
            for c in range(grid_n):
                hx = 34.0 + c * dx
                hy = 34.0 + r * dx
                els.append(circle(hx, hy, hr, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
                for m in range(3):
                    ang = math.radians(m * 120 + (r * 37 + c * 53 + v * 23))
                    particles.append((hx + hr * 0.45 * math.cos(ang), hy + hr * 0.45 * math.sin(ang), 1.45))
        els.append(path(dots_path(particles), fill=p2["stroke"], stroke="none"))
    else:
        # Cross-section of holey foil hole showing thin concave vitreous ice meniscus & particle orientations
        foil_w = 20.0 + (v % 4) * 1.5
        els.append(rect(16.0, 56.0, foil_w, 14.0, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(112.0 - foil_w, 56.0, foil_w, 14.0, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        xl, xr = 16.0 + foil_w, 112.0 - foil_w
        # Concave vitreous ice film spanning the foil hole
        sag = 3.5 + (v % 6) * 1.25
        ice_d = (
            f"M {fmt(xl)} 57 Q 64 {fmt(57 + sag)} {fmt(xr)} 57 "
            f"L {fmt(xr)} 69 Q 64 {fmt(69 - sag * 0.7)} {fmt(xl)} 69 Z"
        )
        els.append(path(ice_d, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Embedded macromolecules at varied orientations inside vitreous ice
        for k in range(5):
            px = xl + 7.0 + k * ((xr - xl - 14.0) / 4.0)
            py = 63.0 + ((k + v) % 3 - 1) * 1.9
            els.append(ellipse(px, py, 3.0, 2.0, fill=p2["base"], stroke=p2["stroke"], sw=0.9, transform=f"rotate({(k * 42 + v * 19) % 180} {fmt(px)} {fmt(py)})", role="detail"))
        # Vertical 300 keV electron beam passing through ice
        for bx in (50.0, 64.0, 78.0):
            els.append(line(bx, 20.0, bx, 51.0, stroke=p2["stroke"], sw=1.15, dash="3 2"))
            els.append(arrow_head(bx, 52.5, 0.0, 1.0, 3.4, p2["base"], p2["stroke"]))
            els.append(line(bx, 76.0, bx, 106.0, stroke=p["shade"], sw=1.05))
    return els


# --- 24. Cryo-EM Blot-Plunge Vitrification in Liquid Ethane ---
def r24_cryoem_plunge_vitrification(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    blot = cfg.get("blot", v % 3 != 2)

    # Outer LN2 cryogen Dewar cup (bottom)
    els.append(rect(24.0, 66.0, 80.0, 42.0, rx=5.0, fill=pg["tint"], stroke=pg["stroke"], sw=1.45, role="contour"))
    # Liquid nitrogen bath fill
    els.append(rect(28.0, 74.0, 72.0, 30.0, rx=3.0, fill=p["tint"], stroke=p["base"], sw=1.0, role="detail"))
    # Inner brass/aluminum liquid ethane cup suspended inside LN2
    cup_w = 34.0 + (v % 4) * 2.0
    els.append(rect(64.0 - cup_w * 0.5, 69.0, cup_w, 29.0, rx=3.5, fill=p2["tint"], stroke=p2["stroke"], sw=1.35, role="contour"))
    els.append(path(f"M {fmt(66 - cup_w * 0.5)} 77 Q 64 {fmt(73.5 + (v % 5) * 1.1)} {fmt(62 + cup_w * 0.5)} 77 L {fmt(62 + cup_w * 0.5)} 96 L {fmt(66 - cup_w * 0.5)} 96 Z", fill=p2["base"], stroke="none"))

    # Fine-tip reverse-action plunge tweezers holding EM grid
    grid_y = 39.0 + (v % 7) * 2.6
    els.append(path(f"M 60 16 L 62.5 {fmt(grid_y - 6)} M 68 16 L 65.5 {fmt(grid_y - 6)}", fill="none", stroke=pg["stroke"], sw=1.4, role="contour"))
    els.append(circle(64.0, grid_y, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(line(60.0, grid_y, 68.0, grid_y, stroke=p["tint"], sw=0.95))
    els.append(line(64.0, grid_y - 4.0, 64.0, grid_y + 4.0, stroke=p["tint"], sw=0.95))

    if blot:
        # Dual filter-paper blotting pads pressing from left and right
        gap = 8.5 + (v % 5) * 2.1
        pad_h = 18.0 + (v % 3) * 2.5
        els.append(rect(20.0, grid_y - pad_h * 0.5, 64.0 - gap - 20.0, pad_h, rx=2.5, fill=WHITE_LUMEN, stroke=pg["stroke"], sw=1.25, role="contour"))
        els.append(rect(64.0 + gap, grid_y - pad_h * 0.5, 108.0 - (64.0 + gap), pad_h, rx=2.5, fill=WHITE_LUMEN, stroke=pg["stroke"], sw=1.25, role="contour"))
        # Wicked liquid meniscus arcs on filter paper
        els.append(path(f"M {fmt(64 - gap)} {fmt(grid_y - 6)} Q {fmt(58 - gap)} {fmt(grid_y)} {fmt(64 - gap)} {fmt(grid_y + 6)}", fill=p["tint"], stroke=p["base"], sw=1.0, role="detail"))
        els.append(path(f"M {fmt(64 + gap)} {fmt(grid_y - 6)} Q {fmt(70 + gap)} {fmt(grid_y)} {fmt(64 + gap)} {fmt(grid_y + 6)}", fill=p["tint"], stroke=p["base"], sw=1.0, role="detail"))
    else:
        # Blot-free piezo spray dispenser aiming micro-droplets onto grid (left or right side)
        if v % 2 == 0:
            els.append(polygon([cxy(20, grid_y - 5), cxy(36, grid_y - 2.5), cxy(36, grid_y + 2.5), cxy(20, grid_y + 5)], fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
            spr = [(42.0 + k * 4.5, grid_y + ((k + v) % 3 - 1) * 2.5, 1.5) for k in range(4)]
        else:
            els.append(polygon([cxy(108, grid_y - 5), cxy(92, grid_y - 2.5), cxy(92, grid_y + 2.5), cxy(108, grid_y + 5)], fill=p2["base"], stroke=p2["stroke"], sw=1.2, role="contour"))
            spr = [(86.0 - k * 4.5, grid_y + ((k + v) % 3 - 1) * 2.5, 1.5) for k in range(4)]
        els.append(path(dots_path(spr), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    # Rapid plunge trajectory arrow into liquid ethane
    els.append(line(64.0, grid_y + 8.0, 64.0, 79.0, stroke=p2["stroke"], sw=1.45, dash="3 2"))
    els.append(arrow_head(64.0, 81.5, 0.0, 1.0, 4.4, p2["base"], p2["stroke"]))
    return els


# --- 25. Cryo-EM Micrograph Particle Picking & CTF Thon Rings ---
def r25_cryoem_micrograph_picking(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    ctf = cfg.get("ctf", v % 3 == 2)

    if ctf:
        # 2D FFT Power Spectrum with concentric (or astigmatic) CTF Thon rings
        cx, cy = 64.0, 64.0
        els.append(rect(18.0, 18.0, 92.0, 92.0, rx=4.0, fill=pg["tint"], stroke=pg["stroke"], sw=1.45, role="contour"))
        astig = 1.0 + (v % 4) * 0.09
        rot = (v * 23) % 180
        for k, rad in enumerate((9.0, 16.5, 24.5, 32.0, 39.0)):
            rx = min(43.0, rad * astig)
            ry = max(6.0, rad / astig)
            els.append(ellipse(cx, cy, rx, ry, fill="none", stroke=p["stroke"] if k % 2 == 0 else p2["stroke"], sw=1.35 if k < 3 else 0.95, transform=f"rotate({rot} {fmt(cx)} {fmt(cy)})", role="contour" if k < 3 else "detail"))
        # Central DC beam cross & radial fit half-divider
        els.append(circle(cx, cy, 3.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(19.0, cy, 109.0, cy, stroke=pg["shade"], sw=0.95, dash="3 2.5"))
    else:
        # Low-contrast cryo-EM micrograph frame with picked macromolecular particles
        els.append(rect(18.0, 18.0, 92.0, 92.0, rx=4.0, fill=pg["tint"], stroke=pg["stroke"], sw=1.45, role="contour"))
        # Subtle shot-noise background grain dots
        noise = [(24.0 + ((k * 23 + v * 11) % 80), 24.0 + ((k * 31 + v * 7) % 80), 1.1) for k in range(22)]
        els.append(path(dots_path(noise), fill=pg["base"], stroke="none"))
        # 6..8 picked particles enclosed in clean selection circles or boxes
        box_mode = v % 2 == 1
        n_pick = 6 + (v % 3)
        pr = 7.2 + (v % 2) * 1.0
        coords = [
            (34, 34), (62, 32), (90, 38), (44, 62), (78, 64), (32, 88), (64, 90), (92, 86)
        ][:n_pick]
        for idx_c, (cx_p, cy_p) in enumerate(coords):
            px = clamp(cx_p + ((v + idx_c) % 3 - 1) * 3.0, 28.0, 100.0)
            py = clamp(cy_p + ((v * 2 + idx_c) % 3 - 1) * 3.0, 28.0, 100.0)
            if box_mode:
                els.append(rect(px - pr, py - pr, 2 * pr, 2 * pr, rx=1.2, fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
            else:
                els.append(circle(px, py, pr, fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
            # Inner dark protein silhouette
            els.append(polygon(blob_pts(px, py, pr * 0.52, pr * 0.42, lobes=3, phase=idx_c + v, n=14), fill=pg["stroke"], stroke="none"))
        # Rejected ice-crystal contaminant with cross marker
        rx_b, ry_b = 93.0 - (v % 3) * 4.0, 62.0
        els.append(circle(rx_b, ry_b, 6.0, fill="none", stroke=p2["stroke"], sw=1.1, role="detail"))
        els.append(line(rx_b - 3.5, ry_b - 3.5, rx_b + 3.5, ry_b + 3.5, stroke=p2["stroke"], sw=1.15))
        els.append(line(rx_b + 3.5, ry_b - 3.5, rx_b - 3.5, ry_b + 3.5, stroke=p2["stroke"], sw=1.15))
    return els


# --- 26. Cryo-EM 2D Class-Average Projection Gallery ---
def r26_cryoem_2d_class_averages(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    n_grid = 3
    box_s = 28.0
    gap = 4.0
    x0 = 64.0 - (n_grid * box_s + (n_grid - 1) * gap) / 2.0
    y0 = x0

    for r in range(n_grid):
        for c in range(n_grid):
            idx_cell = r * n_grid + c
            bx = x0 + c * (box_s + gap)
            by = y0 + r * (box_s + gap)
            cx, cy = bx + box_s / 2.0, by + box_s / 2.0
            good = idx_cell < 7 + (v % 2)
            # Dark-slate editorial tile background simulating inverted/normal class average box
            els.append(rect(bx, by, box_s, box_s, rx=2.5, fill=pg["stroke"] if good else pg["base"], stroke=p["stroke"] if good else p2["stroke"], sw=1.15, role="contour"))
            # Distinct multi-orientation projection silhouette (top ring, side barrel, tilted lobe)
            view = (idx_cell + v) % 4
            if view == 0:
                # Top-down symmetric ring projection
                els.append(polygon(blob_pts(cx, cy, 8.8, 8.8, lobes=4 + (v % 3), amp=0.14, phase=idx_cell, n=18), fill=p["tint"], stroke=WHITE_LUMEN, sw=0.95, role="detail"))
                els.append(circle(cx, cy, 3.2, fill=pg["stroke"], stroke="none"))
            elif view == 1:
                # Side-view double-ring / barrel projection
                els.append(rect(cx - 8.5, cy - 6.5, 17.0, 5.2, rx=2.2, fill=p["tint"], stroke=WHITE_LUMEN, sw=0.9, role="detail"))
                els.append(rect(cx - 8.5, cy + 1.3, 17.0, 5.2, rx=2.2, fill=p["tint"], stroke=WHITE_LUMEN, sw=0.9, role="detail"))
            elif view == 2:
                # Asymmetric ribosome / Fab-bound projection
                els.append(polygon(blob_pts(cx, cy, 9.2, 6.8, lobes=3, amp=0.22, phase=idx_cell * 0.8 + v, n=18), fill=p2["tint"] if not good else WHITE_LUMEN, stroke=p["tint"], sw=0.9, role="detail"))
            else:
                # Tilted oblique projection
                els.append(ellipse(cx, cy, 9.2, 5.5, fill=p["tint"], stroke=WHITE_LUMEN, sw=0.9, transform=f"rotate({30 + idx_cell * 20} {fmt(cx)} {fmt(cy)})", role="detail"))
                els.append(circle(cx, cy, 2.2, fill=pg["stroke"], stroke="none"))
    return els


# --- 27. Cryo-EM 3D Ab-Initio Reconstruction & Density Map ---
def r27_cryoem_3d_abinitio_recon(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    cx, cy = 64.0, 64.0
    sym = cfg.get("sym", 3 + (v % 4))

    # Outer Euler angular distribution sphere & latitude/longitude arcs
    R_sph = 44.0 + (v % 3) * 1.0
    els.append(path(dots_path([(cx, cy, R_sph)]), fill="none", stroke=pg["base"], sw=1.15, dash="3 2.5", role="detail"))
    els.append(ellipse(cx, cy, R_sph, R_sph * 0.34, fill="none", stroke=pg["shade"], sw=0.95, role="detail"))
    els.append(ellipse(cx, cy, R_sph * 0.34, R_sph, fill="none", stroke=pg["shade"], sw=0.95, role="detail"))

    # Euler angle occupancy histogram bars projecting radially off sphere
    bar_cmds: List[str] = []
    n_bars = 12
    for k in range(n_bars):
        ang = math.radians(k * 30.0 + (v % 5) * 6.0)
        bh = 3.5 + ((k * 7 + v * 5) % 5) * 1.4
        r0 = R_sph - 1.5
        r1 = min(48.0, r0 + bh)
        bar_cmds.append(f"M {fmt(cx + r0 * math.cos(ang))} {fmt(cy + r0 * math.sin(ang))} L {fmt(cx + r1 * math.cos(ang))} {fmt(cy + r1 * math.sin(ang))}")
    els.append(path(" ".join(bar_cmds), fill="none", stroke=p2["stroke"], sw=1.55, role="detail"))

    # Nested 3D cryo-EM density map isosurface contours (outer low-sigma -> core high-sigma)
    ph = v * 0.45
    outer_pts = blob_pts(cx, cy, 27.0, 25.0, lobes=sym, amp=0.22, phase=ph, n=36)
    mid_pts = blob_pts(cx, cy, 19.5, 18.0, lobes=sym, amp=0.20, phase=ph + 0.12, n=32)
    core_pts = blob_pts(cx, cy, 11.0, 10.5, lobes=sym, amp=0.16, phase=ph + 0.25, n=24)
    els.append(polygon(outer_pts, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(polygon(mid_pts, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(polygon(core_pts, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Fitted alpha-helix / domain ribbon highlight inside core + optional focused refinement mask
    els.append(path(f"M {fmt(cx - 10)} {fmt(cy - 4)} Q {fmt(cx)} {fmt(cy - 12)} {fmt(cx + 10)} {fmt(cy + 4)}", fill="none", stroke=WHITE_LUMEN, sw=1.35, role="detail"))
    if cfg.get("masked", v % 2 == 1):
        els.append(path(poly_d(blob_pts(cx + 11.0, cy - 9.0, 13.0, 10.5, lobes=2, amp=0.05, n=24), closed=True), fill="none", stroke=p2["stroke"], sw=1.2, dash="3 2", role="detail"))
    return els


# --- 28. Gold-Standard FSC 0.143 Resolution Curve ---
def r28_cryoem_fsc_resolution_curve(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    els.extend(axes_frame(20.0, 20.0, 108.0, 104.0, pg, tx=5, ty=4, grid=True))

    x0, x1, y_top, y_bot = 21.0, 107.0, 24.0, 102.0
    # Gold-standard FSC = 0.143 horizontal threshold line (and optional 0.5 map-to-model line)
    y_143 = y_bot - (y_bot - y_top) * 0.143
    els.append(line(x0, y_143, x1, y_143, stroke=p2["stroke"], sw=1.15, dash="3.5 2", role="detail"))
    if cfg.get("fsc05", v % 3 == 0):
        y_05 = y_bot - (y_bot - y_top) * 0.5
        els.append(line(x0, y_05, x1, y_05, stroke=pg["shade"], sw=0.95, dash="2 2.5"))

    # Corrected tight-masked FSC sigmoidal dropoff
    x_mid = 46.0 + (v % 9) * 4.6  # shifts resolution (higher x = higher 1/A resolution)
    steep = 0.14 + (v % 5) * 0.032

    def fsc_val(x: float, xm: float, k: float) -> float:
        return 1.0 / (1.0 + math.exp(k * (x - xm)))

    pts_corr: List[Tuple[float, float]] = []
    pts_unmask: List[Tuple[float, float]] = []
    x_cross = x_mid + math.log(1.0 / 0.143 - 1.0) / steep
    x_cross = clamp(x_cross, 32.0, 103.0)
    unmask_gap = 8.0 + (v % 4) * 2.5
    for i in range(44):
        x = x0 + (x1 - x0) * i / 43.0
        fc = fsc_val(x, x_mid, steep)
        fu = fsc_val(x, x_mid - unmask_gap, steep * 0.92)
        pts_corr.append((x, clamp(y_bot - (y_bot - y_top) * fc, y_top, y_bot)))
        pts_unmask.append((x, clamp(y_bot - (y_bot - y_top) * fu, y_top, y_bot)))

    # Shaded area under corrected FSC curve
    els.append(path(poly_d(pts_corr) + f" L {fmt(x1)} {fmt(y_bot)} L {fmt(x0)} {fmt(y_bot)} Z", fill=p["tint"], stroke="none"))
    els.append(path(poly_d(pts_unmask), fill="none", stroke=pg["shade"], sw=1.15, dash="3 2", role="detail"))
    els.append(path(poly_d(pts_corr), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # Vertical drop-line from FSC=0.143 crossing to spatial-frequency axis + highlight dot
    els.append(line(x_cross, y_143, x_cross, y_bot, stroke=p2["stroke"], sw=1.2, dash="2.5 2"))
    els.append(circle(x_cross, y_143, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=1.1, role="detail"))
    return els


# --- 29. Cryo-ET Tilt Series & Missing-Wedge Fourier Geometry ---
def r29_cryoet_tilt_series(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    fourier = cfg.get("fourier", v % 3 == 2)

    if fourier:
        # Reciprocal-space Fourier central-slice fan with +/-60 deg missing-wedge bowtie
        cx, cy, R = 64.0, 64.0, 41.0 + (v % 3) * 1.0
        max_tilt = 46.0 + (v % 7) * 3.8
        els.append(circle(cx, cy, R, fill=pg["tint"], stroke=pg["stroke"], sw=1.35, role="contour"))
        els.append(circle(cx, cy, R * (0.56 + (v % 4) * 0.04), fill="none", stroke=pg["base"], sw=0.95, role="detail"))
        # Shaded missing-wedge cones (top & bottom)
        for sgn in (-1, 1):
            a1 = math.radians(sgn * 90.0 - (90.0 - max_tilt))
            a2 = math.radians(sgn * 90.0 + (90.0 - max_tilt))
            pts = [cxy(cx, cy), cxy(cx + R * math.cos(a1), cy + R * math.sin(a1)), cxy(cx + R * math.cos(a2), cy + R * math.sin(a2))]
            els.append(polygon(pts, fill=p2["tint"], stroke=p2["stroke"], sw=1.15, role="contour"))
        # Sampled Fourier central slices fanning through origin + reciprocal axes
        n_slices = 6 + (v % 5)
        scmds: List[str] = []
        for k in range(n_slices):
            ang = math.radians(-max_tilt + 2.0 * max_tilt * k / max(1, n_slices - 1))
            scmds.append(f"M {fmt(cx - R * math.cos(ang))} {fmt(cy - R * math.sin(ang))} L {fmt(cx + R * math.cos(ang))} {fmt(cy + R * math.sin(ang))}")
        els.append(path(" ".join(scmds), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(cx - R - 3.0, cy, cx + R + 3.0, cy, stroke=pg["stroke"], sw=1.0, dash="2.5 2"))
        els.append(line(cx, cy - R - 3.0, cx, cy + R + 3.0, stroke=pg["stroke"], sw=1.0, dash="2.5 2"))
        els.append(circle(cx, cy, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(cx, cy - R * 0.78, 2.0, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
        els.append(circle(cx, cy + R * 0.78, 2.0, fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    else:
        # Goniometer tilting cryo-lamella stage under vertical electron beam onto direct detector
        cx, cy = 64.0, 62.0
        tilt_deg = -48.0 + (v * 11) % 97
        rad = math.radians(tilt_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        # Electron beam column rays from top to bottom detector
        for bx in (50.0, 64.0, 78.0):
            els.append(line(bx, 18.0, bx, 96.0, stroke=p["base"], sw=1.05, dash="3 2"))
            els.append(arrow_head(bx, 28.0 + (v % 4) * 2.5, 0.0, 1.0, 3.3, p["base"], p["stroke"]))
        # Tilted specimen slab / cryo-lamella
        L, H = 30.0 + (v % 4) * 1.5, 5.0 + (v % 3) * 0.8
        slab = [
            cxy(cx - L * ca + H * sa, cy - L * sa - H * ca),
            cxy(cx + L * ca + H * sa, cy + L * sa - H * ca),
            cxy(cx + L * ca - H * sa, cy + L * sa + H * ca),
            cxy(cx - L * ca - H * sa, cy - L * sa + H * ca),
        ]
        els.append(polygon(slab, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Embedded cellular macromolecule dots along tilted slab
        p_dots = [(cx + (k - 2) * 10.5 * ca, cy + (k - 2) * 10.5 * sa, 2.1) for k in range(5)]
        els.append(path(dots_path(p_dots), fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        # Curved bidirectional tilt-angle arc arrows
        els.append(path("M 26 42 A 40 40 0 0 0 26 82", fill="none", stroke=p2["stroke"], sw=1.25, role="detail"))
        els.append(arrow_head(26.0, 41.0, 0.2, -1.0, 3.5, p2["base"], p2["stroke"]))
        els.append(arrow_head(26.0, 83.0, 0.2, 1.0, 3.5, p2["base"], p2["stroke"]))
        # Bottom direct electron detector bar
        els.append(rect(30.0, 99.0, 68.0, 9.0, rx=2.0, fill=pg["base"], stroke=pg["stroke"], sw=1.35, role="contour"))
    return els


# --- 30. Cryo-ET 3D Tomogram Slab & Subtomogram Averaging ---
def r30_cryoet_subtomogram_avg(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]

    # 3D isometric cellular tomogram volume slab (top)
    top_f = [cxy(28, 22), cxy(106, 22), cxy(94, 48), cxy(16, 48)]
    front_f = [cxy(16, 48), cxy(94, 48), cxy(94, 62), cxy(16, 62)]
    side_f = [cxy(94, 48), cxy(106, 22), cxy(106, 36), cxy(94, 62)]
    els.append(polygon(top_f, fill=pg["tint"], stroke=pg["stroke"], sw=1.35, role="contour"))
    els.append(polygon(front_f, fill=pg["base"], stroke=pg["stroke"], sw=1.35, role="contour"))
    els.append(polygon(side_f, fill=pg["shade"], stroke=pg["stroke"], sw=1.25, role="contour"))

    # Cellular membrane trace + 3 extracted subvolume cubes inside tomogram
    els.append(path(f"M 24 38 Q 56 {fmt(27 + (v % 5) * 2.2)} 92 36", fill="none", stroke=p["shade"], sw=1.3, role="detail"))
    sub_pos = [(34.0 + (v % 5) * 2.2, 34.0 + (v % 3) * 1.4), (60.0 + (v % 4) * 1.8, 31.0 + (v % 4) * 1.4), (84.0 - (v % 5) * 2.0, 36.0 - (v % 3) * 1.2)]
    for sx, sy in sub_pos:
        els.append(rect(sx - 6.0, sy - 5.5, 12.0, 11.0, rx=1.2, fill=p2["tint"], stroke=p2["stroke"], sw=1.1, role="detail"))
        els.append(circle(sx, sy, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=0.9, role="detail"))
        # Extraction convergence rays downward to subtomogram average
        els.append(line(sx, sy + 5.5, 64.0, 74.0, stroke=p2["shade"], sw=0.95, dash="2.5 2"))

    # Converged high-SNR aligned 3D subtomogram average density map at bottom
    els.append(circle(64.0, 91.0, 17.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
    lobes = 3 + (v % 5)
    els.append(polygon(blob_pts(64.0, 91.0, 12.5, 11.5, lobes=lobes, amp=0.22, phase=v * 0.55, n=28), fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(polygon(blob_pts(64.0, 91.0, 6.2, 5.8, lobes=lobes, amp=0.16, phase=v * 0.55, n=18), fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


# --- 31. Cryo-FIB Milling Lamella Preparation ---
def r31_cryofib_lamella_milling(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    lam_h = 4.5 + (v % 5) * 1.35  # thinness of finished cryo-lamella
    lam_y = 78.0 - (v % 5) * 2.2
    lam_x0 = 34.0 + (v % 4) * 2.2
    lam_x1 = 94.0 - ((v + 1) % 4) * 2.2

    # EM grid support base bar at bottom
    els.append(rect(16.0, 94.0, 96.0, 12.0, rx=2.5, fill=pg["base"], stroke=pg["stroke"], sw=1.4, role="contour"))
    # Remaining front & back frozen cell shoulders flanking the milled trenches
    els.append(polygon([cxy(20, 94), cxy(20, 68), cxy(34, 54 + (v % 3) * 3.0), cxy(46, 56), cxy(lam_x0, lam_y), cxy(lam_x0, 94)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(polygon([cxy(lam_x1, 94), cxy(lam_x1, lam_y), cxy(82, 54 + ((v + 1) % 3) * 3.0), cxy(96, 58), cxy(108, 72), cxy(108, 94)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Electron-transparent milled thin cryo-lamella bridge + protective Pt GIS cap
    els.append(rect(lam_x0, lam_y, lam_x1 - lam_x0, lam_h, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(lam_x0, lam_y - 2.6, lam_x1 - lam_x0, 2.6, rx=0.8, fill=pg["shade"], stroke=pg["stroke"], sw=0.9, role="detail"))

    # Oblique Focused Ion Beam (Ga+/Ar+/Xe+ FIB) milling cone from upper-left
    fib_x = 20.0 + (v % 7) * 3.4
    els.append(rect(fib_x - 4.0, 17.0, 12.0, 12.0, rx=2.0, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    beam_top = [cxy(fib_x, 29.0), cxy(fib_x + 4.5, 29.0), cxy(lam_x1 - 4.0, lam_y - 2.8), cxy(lam_x0 + 4.0, lam_y - 2.8)]
    els.append(path(poly_d(beam_top, closed=True), fill=p2["tint"], stroke=p2["stroke"], sw=1.0, dash="3 2", role="detail"))
    # Optional SEM imaging beam from upper-right (dual-beam 52 deg geometry)
    if cfg.get("dual_beam", v % 2 == 0):
        sem_x = 90.0 + (v % 3) * 3.0
        els.append(rect(sem_x, 17.0, 12.0, 12.0, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(sem_x + 6.0, 29.0, 64.0, lam_y - 2.6, stroke=p["stroke"], sw=1.15, dash="2.5 2"))
        els.append(arrow_head(65.0, lam_y - 4.0, -0.6, 0.8, 3.5, p["base"], p["stroke"]))
    # Sputtered milling debris sparks
    sparks = [(48.0 + k * 9.0 + (v % 3), lam_y - 9.0 - ((k + v) % 3) * 3.5, 1.4) for k in range(4)]
    els.append(path(dots_path(sparks), fill=p2["stroke"], stroke="none"))
    return els


# --- 32. X-Ray Crystallography Hanging / Sitting-Drop Vapor Diffusion ---
def r32_xray_vapor_diffusion(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    hanging = cfg.get("hanging", v % 2 == 0)
    habit = ("orthorhombic", "hexagonal", "tetragonal", "monoclinic", "octahedral")[v % 5]

    # Sealed vapor-diffusion crystallization well body
    els.append(rect(22.0, 28.0, 84.0, 78.0, rx=4.5, fill=WHITE_LUMEN, stroke=pg["stroke"], sw=1.45, role="contour"))
    # Precipitant reservoir solution at bottom
    res_y = 78.0 + (v % 3) * 2.5
    els.append(path(f"M 23.5 {fmt(res_y)} Q 64 {fmt(res_y + 3.5)} 104.5 {fmt(res_y)} L 104.5 104.5 L 23.5 104.5 Z", fill=p["tint"], stroke=p["base"], sw=1.05, role="detail"))
    # Top glass coverslip / sealing tape
    els.append(rect(18.0, 22.0, 92.0, 6.0, rx=1.5, fill=pg["tint"], stroke=pg["stroke"], sw=1.35, role="contour"))

    if hanging:
        # Hanging protein-precipitant drop suspended from underside of coverslip
        drop_d = "M 44 28 C 44 50 52 58 64 58 C 76 58 84 50 84 28 Z"
        els.append(path(drop_d, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        c_pts, facets = crystal_habit_pts(64.0, 44.0, 8.8 + (v % 3) * 0.8, habit, rot_deg=v * 14.0)
        els.append(polygon(c_pts, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(path(" ".join(f"M {fmt(a)} {fmt(b)} L {fmt(c)} {fmt(d)}" for a, b, c, d in facets), fill="none", stroke=WHITE_LUMEN, sw=0.95, role="detail"))
    else:
        # Sitting-drop pedestal bridge rising from well floor
        els.append(polygon([cxy(44, 105), cxy(48, 58), cxy(80, 58), cxy(84, 105)], fill=pg["base"], stroke=pg["stroke"], sw=1.3, role="contour"))
        drop_d = "M 49 58 C 49 41 56 36 64 36 C 72 36 79 41 79 58 Z"
        els.append(path(drop_d, fill=p2["tint"], stroke=p2["stroke"], sw=1.3, role="contour"))
        c_pts, facets = crystal_habit_pts(64.0, 48.0, 8.2 + (v % 3) * 0.8, habit, rot_deg=v * 18.0)
        els.append(polygon(c_pts, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
        els.append(path(" ".join(f"M {fmt(a)} {fmt(b)} L {fmt(c)} {fmt(d)}" for a, b, c, d in facets), fill="none", stroke=WHITE_LUMEN, sw=0.95, role="detail"))

    # Vapor-equilibration arrows (water vapor diffusing from drop to higher-osmolarity reservoir)
    for sx in (34.0, 94.0):
        els.append(path(f"M {fmt(sx)} 46 Q {fmt(sx + (4 if sx < 64 else -4))} 60 {fmt(sx)} 72", fill="none", stroke=p["stroke"], sw=1.15, dash="3 2", role="detail"))
        els.append(arrow_head(sx, 73.5, 0.0, 1.0, 3.6, p["base"], p["stroke"]))
    return els


# --- 33. Protein Crystal Cryo-Loop Harvesting & Habits ---
def r33_xray_crystal_harvest_loop(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    habit = ("orthorhombic", "hexagonal", "tetragonal", "monoclinic", "needle", "octahedral")[v % 6]

    # Magnetic goniometer cap & stainless steel mounting pin at bottom-left
    els.append(polygon([cxy(18, 96), cxy(30, 84), cxy(40, 94), cxy(28, 106)], fill=pg["base"], stroke=pg["stroke"], sw=1.4, role="contour"))
    els.append(line(35.0, 89.0, 56.0, 68.0, stroke=pg["stroke"], sw=1.55, role="contour"))

    # Oval nylon cryo-loop at tip of pin
    cx, cy = 69.0, 55.0
    els.append(ellipse(cx, cy, 19.0, 12.5, fill=p["tint"], stroke=pg["stroke"], sw=1.45, transform=f"rotate(-45 {fmt(cx)} {fmt(cy)})", role="contour"))

    # Faceted protein crystal suspended in cryo-protectant film inside loop
    c_r = 12.0 + (v % 4) * 1.1
    c_pts, facets = crystal_habit_pts(cx, cy, c_r, habit, rot_deg=-20.0 + v * 11.0)
    els.append(polygon(c_pts, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(" ".join(f"M {fmt(a)} {fmt(b)} L {fmt(c)} {fmt(d)}" for a, b, c, d in facets), fill="none", stroke=WHITE_LUMEN, sw=1.05, role="detail"))

    # 100K Liquid Nitrogen Cryo-Stream Nozzle blowing cold laminar N2 jet from upper-left
    els.append(polygon([cxy(18, 26), cxy(30, 18), cxy(44, 30), cxy(32, 38)], fill=p2["base"], stroke=p2["stroke"], sw=1.3, role="contour"))
    for off in (-4.5, 0.0, 4.5):
        els.append(line(38.0 + off, 34.0 - off, 54.0 + off, 46.0 - off, stroke=p2["stroke"], sw=1.05, dash="3 2"))
    els.append(arrow_head(55.5, 47.0, 0.78, 0.62, 3.6, p2["base"], p2["stroke"]))
    return els


# --- 34. Synchrotron Goniometer & X-Ray Diffraction Spot Pattern ---
def r34_synchrotron_diffraction_pattern(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    cx, cy = 64.0, 64.0

    # Pixel-array X-ray detector frame + modular tiled gap lines
    els.append(rect(17.0, 17.0, 94.0, 94.0, rx=4.0, fill=pg["tint"], stroke=pg["stroke"], sw=1.45, role="contour"))
    els.append(line(18.0, 48.0, 110.0, 48.0, stroke=WHITE_LUMEN, sw=1.35))
    els.append(line(18.0, 80.0, 110.0, 80.0, stroke=WHITE_LUMEN, sw=1.35))

    # Concentric resolution shell rings (3.0 A, 2.0 A, 1.5 A)
    for r_ring in (16.0, 29.0, 41.5):
        els.append(path(dots_path([(cx, cy, r_ring)]), fill="none", stroke=pg["shade"], sw=0.95, dash="3 2.5", role="detail"))

    # Bragg diffraction spot reciprocal lattice (rotated by crystal orientation angle)
    ang0 = math.radians(12.0 + (v * 11) % 75)
    ca, sa = math.cos(ang0), math.sin(ang0)
    sp_a = 8.2 + (v % 3) * 1.1
    sp_b = 7.6 + ((v + 1) % 3) * 1.1
    strong_spots: List[Tuple[float, float, float]] = []
    weak_spots: List[Tuple[float, float, float]] = []
    for h in range(-5, 6):
        for k in range(-5, 6):
            if h == 0 and k == 0:
                continue
            gx = h * sp_a * ca - k * sp_b * sa
            gy = h * sp_a * sa + k * sp_b * ca
            dist = math.hypot(gx, gy)
            if 9.5 < dist < 41.0:
                # Anisotropic or intensity decay at high resolution
                if (abs(h) + abs(k) + v) % 3 == 0:
                    strong_spots.append((cx + gx, cy + gy, max(1.1, 2.2 - dist * 0.025)))
                elif (abs(h * 2 + k) + v) % 2 == 0:
                    weak_spots.append((cx + gx, cy + gy, max(0.85, 1.45 - dist * 0.015)))
    if strong_spots:
        els.append(path(dots_path(strong_spots), fill=p["stroke"], stroke="none"))
    if weak_spots:
        els.append(path(dots_path(weak_spots), fill=p2["stroke"], stroke="none"))

    # Central beamstop shadow disk & supporting arm
    arm_ang = math.radians(20.0 + (v % 4) * 22.0)
    els.append(line(cx, cy, cx + 44.0 * math.cos(arm_ang), cy + 44.0 * math.sin(arm_ang), stroke=pg["stroke"], sw=1.65, role="contour"))
    els.append(circle(cx, cy, 6.2, fill=pg["base"], stroke=pg["stroke"], sw=1.3, role="contour"))
    return els


# --- 35. Crystallographic 2Fo-Fc & Fo-Fc Electron Density Map ---
def r35_xray_electron_density_map(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    cx, cy = 64.0, 64.0
    rot = (v * 17) % 180

    # Contoured 2Fo-Fc electron density mesh (nested smooth envelopes + mesh grid hatch)
    outer_env = blob_pts(cx, cy, 34.0, 26.0, lobes=3 + (v % 3), amp=0.18, phase=v * 0.4, n=32)
    inner_env = blob_pts(cx, cy, 24.5, 18.5, lobes=3 + (v % 3), amp=0.16, phase=v * 0.4, n=28)
    els.append(path(poly_d(outer_env, closed=True), fill=p["tint"], stroke=p["base"], sw=1.15, dash="2.5 2", role="detail"))
    els.append(polygon(inner_env, fill="none", stroke=p["stroke"], sw=1.25, role="contour"))

    # Fine chicken-wire density mesh chords inside inner contour
    mesh_cmds: List[str] = []
    for k in range(-2, 3):
        mesh_cmds.append(f"M {fmt(cx - 20)} {fmt(cy + k * 7)} L {fmt(cx + 20)} {fmt(cy + k * 7)}")
        mesh_cmds.append(f"M {fmt(cx + k * 8)} {fmt(cy - 15)} L {fmt(cx + k * 8)} {fmt(cy + 15)}")
    els.append(path(" ".join(mesh_cmds), fill="none", stroke=p["base"], sw=0.85, role="detail"))

    # Fitted aromatic ring + peptide backbone stick model inside density
    ring_pts = kit.regular_polygon_pts(cx - 4.0, cy, 12.5, 6, rot_deg=rot)
    els.append(polygon(ring_pts, fill="none", stroke=pg["stroke"], sw=1.6, role="contour"))
    # Extended sidechain / ligand arm sticks
    p0 = ring_pts[0]
    p3 = ring_pts[3]
    els.append(path(f"M {fmt(p0[0])} {fmt(p0[1])} L {fmt(clamp(p0[0] + 15.0))} {fmt(clamp(p0[1] - 6.0))} L {fmt(clamp(p0[0] + 24.0))} {fmt(clamp(p0[1] + 5.0))}", fill="none", stroke=pg["stroke"], sw=1.55, role="contour"))
    els.append(line(p3[0], p3[1], clamp(p3[0] - 14.0), clamp(p3[1] + 8.0), stroke=pg["stroke"], sw=1.55, role="contour"))
    # Heteroatom nodes (O, N, ordered H2O)
    els.append(circle(clamp(p0[0] + 15.0), clamp(p0[1] - 6.0), 3.0, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
    els.append(circle(clamp(p0[0] + 24.0), clamp(p0[1] + 5.0), 2.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Fo-Fc positive difference electron density peak lobe for newly bound ligand/water
    dx_f = 24.0 if v % 2 == 0 else -24.0
    dy_f = -20.0 if (v // 2) % 2 == 0 else 20.0
    diff_pts = blob_pts(cx + dx_f, cy + dy_f, 11.5, 9.5, lobes=3, amp=0.2, phase=v, n=20)
    els.append(path(poly_d(diff_pts, closed=True), fill=p2["tint"], stroke=p2["stroke"], sw=1.25, dash="3 1.8", role="contour"))
    return els


# --- 36. SAXS Guinier & Dimensionless Kratky Curves ---
def r36_saxs_guinier_kratky_curves(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    plot_type = cfg.get("plot_type", ("kratky", "guinier", "pr")[v % 3])
    els.extend(axes_frame(20.0, 20.0, 108.0, 104.0, pg, tx=5, ty=4, grid=True))

    if plot_type == "kratky":
        # Dimensionless Kratky plot: globular bell-curve peaking at (sqrt(3), 1.104) vs IDP rising plateau
        q_peak = 39.0 + (v % 7) * 3.1
        h_peak = 48.0 + (v % 5) * 3.8
        glob_pts: List[Tuple[float, float]] = []
        idp_pts: List[Tuple[float, float]] = []
        idp_rise = 3.5 + (v % 4) * 1.4
        for i in range(44):
            u = i / 43.0
            x = 21.0 + 85.0 * u
            s = (x - 21.0) / max(10.0, (q_peak - 21.0)) * 1.732
            # Debye-like globular bell curve: (s^2)*exp(-s^2/3)
            g_val = (s * s) * math.exp(-s * s / 3.0) * (h_peak / 1.104)
            glob_pts.append((x, clamp(103.0 - g_val, 22.0, 103.0)))
            # Flexible / disordered polymer rising Kratky plateau
            i_val = 45.0 * (1.0 - math.exp(-0.95 * s)) + idp_rise * s
            idp_pts.append((x, clamp(103.0 - i_val, 24.0, 103.0)))
        els.append(path(poly_d(glob_pts) + " L 106 103 L 21 103 Z", fill=p["tint"], stroke="none"))
        els.append(path(poly_d(glob_pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(poly_d(idp_pts), fill="none", stroke=p2["stroke"], sw=1.35, dash="3.5 2", role="contour"))
        # Crosshair at theoretical globular apex (sqrt(3), 1.104)
        ay = clamp(103.0 - h_peak, 24.0, 96.0)
        els.append(line(q_peak, 22.0, q_peak, 103.0, stroke=pg["shade"], sw=0.95, dash="2.5 2"))
        els.append(line(21.0, ay, 106.0, ay, stroke=pg["shade"], sw=0.95, dash="2.5 2"))
        els.append(circle(q_peak, ay, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif plot_type == "guinier":
        # Guinier linear fit ln I(q) vs q^2 with slope = -Rg^2 / 3
        slope = 0.48 + (v % 7) * 0.085
        y_int = 26.0 + (v % 5) * 2.5
        pts_data = [(25.0 + k * 7.2, clamp(y_int + slope * k * 7.2 + ((k * 3 + v) % 5 - 2) * 1.1, 24.0, 100.0)) for k in range(11)]
        y_end = clamp(y_int + slope * 79.0, 32.0, 101.0)
        els.append(line(23.0, y_int, 102.0, y_end, stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(path(dots_path([(x, y, 2.3) for x, y in pts_data]), fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        # q*Rg <= 1.3 valid Guinier fit cutoff vertical line & slope triangle
        cut_x = 70.0 + (v % 5) * 4.5
        els.append(line(cut_x, 22.0, cut_x, 103.0, stroke=p["shade"], sw=1.05, dash="3 2"))
        y_m1 = clamp(y_int + slope * 18.0, 26.0, 92.0)
        y_m2 = clamp(y_int + slope * 38.0, 30.0, 98.0)
        els.append(path(f"M 41 {fmt(y_m1)} L 41 {fmt(y_m2)} L 61 {fmt(y_m2)}", fill="none", stroke=p2["base"], sw=1.0, dash="2 2", role="detail"))
        els.append(circle(23.0, y_int, 2.5, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    else:
        # Pair-distance distribution function P(r) vs r with Dmax cutoff & ab-initio bead inset
        dmax = 98.0 - (v % 7) * 3.0
        skew = 0.36 + (v % 5) * 0.075
        pr_pts: List[Tuple[float, float]] = []
        for i in range(44):
            u = i / 43.0
            x = 21.0 + (dmax - 21.0) * u
            # Smooth unimodal or bimodal P(r) vanishing cleanly at r=0 and r=Dmax
            val = 64.0 * math.sin(math.pi * u) * math.exp(-((u - skew) ** 2) * 3.2)
            if v % 2 == 1:
                val += (20.0 + (v % 4) * 3.5) * math.sin(math.pi * u) * math.exp(-((u - 0.72) ** 2) * 14.0)
            pr_pts.append((x, clamp(103.0 - val, 24.0, 103.0)))
        els.append(path(poly_d(pr_pts) + f" L {fmt(dmax)} 103 L 21 103 Z", fill=p["tint"], stroke="none"))
        els.append(path(poly_d(pr_pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(dmax, 84.0, dmax, 103.0, stroke=p2["stroke"], sw=1.05, dash="2.5 2"))
        els.append(circle(dmax, 103.0, 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        # Ab-initio dummy-atom SAXS bead envelope inset at top-right
        els.append(rect(78.0, 24.0, 25.0, 18.0, rx=2.5, fill=WHITE_LUMEN, stroke=pg["base"], sw=0.95, role="detail"))
        beads = [(84 + (k % 3) * 5.0, 31 + (k // 3) * 4.8, 2.4) for k in range(6)]
        els.append(path(dots_path(beads), fill=p2["base"], stroke=p2["stroke"], sw=0.85, role="detail"))
    return els


# --- 37. SPR Real-Time Association-Dissociation Sensorgrams ---
def r37_spr_sensorgram_kinetics(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    mode = cfg.get("mode", "multi" if v % 3 != 2 else "chip")

    if mode == "chip":
        # Kretschmann glass prism + thin gold film + dextran matrix + evanescent wave + immobilized ligands
        els.append(polygon([cxy(24, 104), cxy(64, 62), cxy(104, 104)], fill=pg["tint"], stroke=pg["stroke"], sw=1.45, role="contour"))
        # Gold sensor film layer
        els.append(rect(22.0, 56.0, 84.0, 6.0, rx=1.2, fill=PALETTES["muted_ochre"]["base"], stroke=PALETTES["muted_ochre"]["stroke"], sw=1.25, role="contour"))
        # Flow-cell microfluidic channel above gold chip
        els.append(rect(24.0, 22.0, 80.0, 34.0, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Incident & reflected polarized laser beams inside prism with SPR angle shift
        shift = (v % 7) * 2.2
        inc_x = 28.0 + (v % 5) * 2.0
        els.append(line(inc_x, 102.0, 64.0, 62.0, stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(line(64.0, 62.0, 96.0 - shift, 102.0, stroke=p2["stroke"], sw=1.45, role="contour"))
        els.append(line(64.0, 62.0, 100.0, 96.0 - shift, stroke=p2["base"], sw=1.05, dash="3 2"))
        # Immobilized Y-ligands + bound analytes on dextran brush
        n_lig = 3 + (v % 3)
        for k in range(n_lig):
            lx = 34.0 + k * (60.0 / max(1, n_lig - 1))
            els.append(path(f"M {fmt(lx)} 56 L {fmt(lx)} 46 M {fmt(lx)} 46 L {fmt(lx - 4)} 40 M {fmt(lx)} 46 L {fmt(lx + 4)} 40", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(circle(lx, 36.0 + ((k + v) % 3) * 1.5, 3.2, fill=p2["base"], stroke=p2["stroke"], sw=0.95, role="detail"))
    else:
        # Multi-concentration (or single-cycle) association-dissociation SPR sensorgram family
        els.extend(axes_frame(20.0, 20.0, 108.0, 104.0, pg, tx=5, ty=4, grid=True))
        t_on, t_off = 28.0 + (v % 3) * 2.0, 64.0 + (v % 5) * 3.0
        # Dashed vertical injection start & dissociation start markers
        els.append(line(t_on, 22.0, t_on, 103.0, stroke=pg["shade"], sw=0.95, dash="2.5 2"))
        els.append(line(t_off, 22.0, t_off, 103.0, stroke=pg["shade"], sw=0.95, dash="2.5 2"))

        n_conc = 4 + (v % 2)
        ka_base = 0.055 + (v % 6) * 0.015
        kd = 0.016 + (v % 7) * 0.010
        for c in range(n_conc):
            frac = (c + 1) / n_conc
            rmax = 72.0 * frac
            k_obs = ka_base * (0.4 + 0.9 * frac) + kd
            pts: List[Tuple[float, float]] = [(21.0, 103.0), (t_on, 103.0)]
            y_end_assoc = 103.0
            for i in range(1, 22):
                x = t_on + (t_off - t_on) * i / 21.0
                r = rmax * (1.0 - math.exp(-k_obs * (x - t_on)))
                y_end_assoc = clamp(103.0 - r, 23.0, 103.0)
                pts.append((x, y_end_assoc))
            r_off0 = 103.0 - y_end_assoc
            for i in range(1, 22):
                x = t_off + (106.0 - t_off) * i / 21.0
                r = r_off0 * math.exp(-kd * (x - t_off))
                pts.append((x, clamp(103.0 - r, 23.0, 103.0)))
            col = p["stroke"] if c == n_conc - 1 else (p2["stroke"] if c == n_conc - 2 else p["base"])
            els.append(path(poly_d(pts), fill="none", stroke=col, sw=1.45 if c >= n_conc - 2 else 1.1, role="contour" if c >= n_conc - 2 else "detail"))
    return els


# --- 38. BLI Optical Fiber Biosensor & Delta-Lambda Sensorgram ---
def r38_bli_optical_interferometry(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]

    # Left: Dipped fiber-optic biosensor tip inside microplate well with reflected white-light interference
    els.append(rect(18.0, 56.0, 32.0, 48.0, rx=3.5, fill=p["tint"], stroke=pg["stroke"], sw=1.35, role="contour"))
    # Fiber-optic glass biosensor stem + bio-layer cap at tip
    els.append(rect(29.0, 18.0, 10.0, 58.0, rx=2.0, fill=WHITE_LUMEN, stroke=pg["stroke"], sw=1.35, role="contour"))
    els.append(rect(28.0, 74.0, 12.0, 7.5, rx=2.5, fill=p2["base"], stroke=p2["stroke"], sw=1.25, role="contour"))
    # Internal white-light downward & reflected phase-shifted sine rays inside fiber
    els.append(line(32.5, 21.0, 32.5, 72.0, stroke=p["stroke"], sw=1.05))
    els.append(line(35.5, 72.0, 35.5, 21.0, stroke=p2["stroke"], sw=1.05, dash="2.5 2"))
    # Bound analyte molecules coating tip surface
    bound = [(28.0 + k * 4.0, 84.5 + (k % 2) * 2.0, 1.9) for k in range(4)]
    els.append(path(dots_path(bound), fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    # Right: 4-step BLI Delta-lambda nm sensorgram (Baseline -> Loading -> Association -> Dissociation)
    els.extend(axes_frame(56.0, 22.0, 110.0, 104.0, pg, tx=4, ty=4, grid=True))
    # Stage divider dashed verticals
    for sx in (66.0, 80.0, 95.0):
        els.append(line(sx, 24.0, sx, 103.0, stroke=pg["shade"], sw=0.9, dash="2 2"))
    # Multi-step BLI binding curve
    h_load = 16.0 + (v % 6) * 3.2
    h_assoc = h_load + 24.0 + (v % 7) * 4.2
    kd_drop = 0.18 + (v % 5) * 0.14
    t_b = 64.0 + (v % 3) * 1.5
    t_l = 79.0 + (v % 4) * 1.2
    t_a = 94.0 + (v % 3) * 1.2
    pts: List[Tuple[float, float]] = [cxy(57.0, 102.0), cxy(t_b, 102.0)]
    for i in range(1, 9):
        u = i / 8.0
        pts.append((t_b + (t_l - t_b) * u, clamp(102.0 - h_load * (1.0 - math.exp(-3.0 * u)), 24.0, 102.0)))
    y_l = pts[-1][1]
    for i in range(1, 10):
        u = i / 9.0
        pts.append((t_l + (t_a - t_l) * u, clamp(y_l - (h_assoc - h_load) * (1.0 - math.exp(-2.8 * u)), 24.0, 102.0)))
    y_a = pts[-1][1]
    for i in range(1, 10):
        u = i / 9.0
        pts.append((t_a + (109.0 - t_a) * u, clamp(y_a + (102.0 - y_a) * kd_drop * (1.0 - math.exp(-2.2 * u)), 24.0, 102.0)))
    els.append(path(poly_d(pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    # Secondary lower-concentration trace
    scale2 = 0.48 + (v % 4) * 0.08
    pts2 = [(x, clamp(102.0 - (102.0 - y) * scale2, 24.0, 102.0)) for x, y in pts]
    els.append(path(poly_d(pts2), fill="none", stroke=p2["stroke"], sw=1.2, dash="3 2", role="detail"))
    return els


# --- 39. ITC Exothermic / Endothermic Binding Thermogram ---
def r39_itc_binding_thermogram(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    endo = cfg.get("endo", v % 3 == 2)

    # Top panel: Raw differential power injection thermogram (exothermic downward / endothermic upward spikes)
    els.extend(axes_frame(20.0, 18.0, 108.0, 56.0, pg, tx=5, ty=2, grid=False, boxed=True))
    y_base = 50.0 if endo else 24.0
    els.append(line(20.5, y_base, 107.5, y_base, stroke=pg["shade"], sw=0.95))
    n_inj = 9 + (v % 6)
    c_val = 3.5 + (v % 7) * 2.1
    n_mid = 0.36 + (v % 5) * 0.075
    sgn = -1.0 if endo else 1.0
    spike_pts: List[Tuple[float, float]] = [(21.0, y_base)]
    for k in range(n_inj):
        u = (k + 0.5) / n_inj
        x = 24.0 + 80.0 * u
        amp = 24.0 / (1.0 + math.exp(c_val * (u - n_mid))) + 2.0
        spike_pts.extend([
            (x - 1.6, y_base),
            (x, clamp(y_base + sgn * amp, 19.5, 54.5)),
            (x + 2.4, y_base),
        ])
    spike_pts.append((107.0, y_base))
    els.append(path(poly_d(spike_pts), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))

    # Bottom panel: Integrated Wiseman sigmoidal binding isotherm (kcal/mol vs Molar Ratio)
    els.extend(axes_frame(20.0, 64.0, 108.0, 106.0, pg, tx=5, ty=3, grid=True, boxed=True))
    iso_pts: List[Tuple[float, float]] = []
    for i in range(36):
        u = i / 35.0
        x = 22.0 + 84.0 * u
        frac = 1.0 / (1.0 + math.exp(-c_val * (u - n_mid)))
        y = (70.0 + 30.0 * frac) if endo else (100.0 - 30.0 * frac)
        iso_pts.append((x, clamp(y, 66.0, 104.0)))
    els.append(path(poly_d(iso_pts), fill="none", stroke=p2["stroke"], sw=1.5, role="contour"))
    # Integrated injection data points along isotherm
    pts_d = [(iso_pts[i][0], iso_pts[i][1], 2.0) for i in range(1, 35, 3)]
    els.append(path(dots_path(pts_d), fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    # Stoichiometry N inflection vertical dashed marker
    nx = 22.0 + 84.0 * n_mid
    els.append(line(nx, 65.0, nx, 105.0, stroke=p2["shade"], sw=1.0, dash="2.5 2"))
    return els


# --- 40. SEC-MALS Molar Mass, Label-Free DSF Melt & DLS Biophysics ---
def r40_sec_mals_dls_biophysics(p: Dict[str, str], p2: Dict[str, str], v: int, cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    pg = PALETTES["lab_graphite"]
    assay = cfg.get("assay", ("secmals", "dsf", "dls", "cd")[v % 4])
    els.extend(axes_frame(20.0, 20.0, 108.0, 104.0, pg, tx=5, ty=4, grid=True))

    if assay == "secmals":
        # SEC-MALS: UV280 elution peaks + flat horizontal molar mass (Mw) plateaus across each peak
        p1 = 40.0 + (v % 7) * 2.2
        p2_x = 74.0 + (v % 5) * 2.6
        h1 = 28.0 + (v % 5) * 4.5
        h2 = 64.0 - (v % 4) * 5.0
        uv_pts = gauss_curve(21.0, 107.0, 103.5, [(p1, h1, 5.2), (p2_x, h2, 6.0)], n=48, ymin=24.0, ymax=103.5)
        els.append(path(poly_d(uv_pts) + " L 107 103.5 L 21 103.5 Z", fill=p["tint"], stroke="none"))
        els.append(path(poly_d(uv_pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Flat MALS molar mass plateaus (dimer/aggregate higher than monomer)
        mw1_y = 32.0 + (v % 5) * 3.0
        mw2_y = 56.0 + (v % 5) * 3.0
        els.append(line(p1 - 7.5, mw1_y, p1 + 7.5, mw1_y, stroke=p2["stroke"], sw=1.65, role="contour"))
        els.append(line(p2_x - 8.5, mw2_y, p2_x + 8.5, mw2_y, stroke=p2["stroke"], sw=1.65, role="contour"))
        # Light scattering trace overlay
        ls_pts = gauss_curve(21.0, 107.0, 103.5, [(p1, min(68.0, h1 + 22.0), 5.0), (p2_x, max(24.0, h2 - 16.0), 5.8)], n=48, ymin=24.0, ymax=103.5)
        els.append(path(poly_d(ls_pts), fill="none", stroke=p2["base"], sw=1.1, dash="3 2", role="detail"))
    elif assay == "dsf":
        # Label-free DSF thermal unfolding sigmoidal ratio 350/330nm + first-derivative Tm peak
        tm_x = 50.0 + (v % 9) * 3.8
        steep_d = 0.14 + (v % 4) * 0.03
        sig_pts = [(21.0 + 85.0 * i / 40.0, clamp(96.0 - 58.0 / (1.0 + math.exp(-steep_d * (21.0 + 85.0 * i / 40.0 - tm_x))), 24.0, 102.0)) for i in range(41)]
        der_h = 46.0 + (v % 4) * 5.0
        der_pts = gauss_curve(21.0, 106.0, 103.5, [(tm_x, der_h, 5.5 + (v % 3) * 1.0)], n=44, ymin=24.0, ymax=103.5)
        els.append(path(poly_d(sig_pts), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path(poly_d(der_pts), fill="none", stroke=p2["stroke"], sw=1.35, dash="3 2", role="contour"))
        els.append(line(tm_x, 22.0, tm_x, 103.5, stroke=p2["shade"], sw=1.05, dash="2.5 2"))
        els.append(circle(tm_x, clamp(103.5 - der_h, 26.0, 96.0), 3.0, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        # Midpoint sigmoidal inflection marker on 350/330 ratio curve
        els.append(circle(tm_x, 67.0, 2.6, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif assay == "dls":
        # DLS autocorrelation g2(tau) exponential decay + hydrodynamic radius Rh distribution
        tau_c = 44.0 + (v % 9) * 3.8
        decay_k = 0.13 + (v % 4) * 0.025
        g2_pts = [(21.0 + 85.0 * i / 40.0, clamp(102.0 - 72.0 / (1.0 + math.exp(decay_k * (21.0 + 85.0 * i / 40.0 - tau_c))), 24.0, 102.0)) for i in range(41)]
        els.append(path(poly_d(g2_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Inset Rh size distribution bars (varied peak bin & polydispersity width)
        pk_bin = 1 + (v % 3)
        for k in range(5):
            bx = 70.0 + k * 6.5
            dist = abs(k - pk_bin)
            bh = 28.0 if dist == 0 else (15.0 + (v % 3) * 2.5 if dist == 1 else 6.0)
            els.append(rect(bx, clamp(103.0 - bh, 50.0, 99.0), 4.8, bh, rx=1.0, fill=p2["tint"], stroke=p2["stroke"], sw=1.0, role="detail"))
    else:
        # Far-UV / Near-UV Circular Dichroism (CD) spectrum (alpha-helix, beta-sheet, random coil, near-UV, coiled-coil)
        y_zero = 56.0
        els.append(line(20.5, y_zero, 107.5, y_zero, stroke=pg["shade"], sw=1.0, dash="2.5 2"))
        cd_mode = (v // 4) % 6  # distinct biophysical CD curve shapes across the 6 CD variants!
        cd_pts: List[Tuple[float, float]] = []
        ref_pts: List[Tuple[float, float]] = []
        for i in range(44):
            u = i / 43.0
            x = 22.0 + 84.0 * u
            if cd_mode == 0:
                # Alpha-helix: +193nm, double negative minima at 208nm and 222nm
                val = 32.0 * math.exp(-((u - 0.14) / 0.08) ** 2) - 34.0 * math.exp(-((u - 0.42) / 0.09) ** 2) - 30.0 * math.exp(-((u - 0.68) / 0.11) ** 2)
            elif cd_mode == 1:
                # Beta-sheet: +195nm, single deep minimum at 218nm
                val = 24.0 * math.exp(-((u - 0.18) / 0.09) ** 2) - 36.0 * math.exp(-((u - 0.56) / 0.13) ** 2)
            elif cd_mode == 2:
                # Random coil / IDP: deep negative minimum at 198nm, weak flat tail
                val = -38.0 * math.exp(-((u - 0.24) / 0.11) ** 2) + 5.0 * math.exp(-((u - 0.62) / 0.18) ** 2)
            elif cd_mode == 3:
                # 222 nm CD thermal denaturation sigmoidal unfolding trace
                val = -32.0 + 54.0 / (1.0 + math.exp(-10.0 * (u - 0.52)))
            elif cd_mode == 4:
                # Near-UV CD aromatic tertiary-structure fingerprint (Phe/Tyr/Trp fine peaks)
                val = 16.0 * math.sin(u * 4.5 * math.pi) * math.exp(-((u - 0.5) / 0.38) ** 2) + 10.0 * math.cos(u * 7.0 * math.pi) * math.exp(-((u - 0.55) / 0.3) ** 2)
            else:
                # Coiled-coil alpha-helix (222/208 > 1.05 deeper 222nm trough)
                val = 30.0 * math.exp(-((u - 0.14) / 0.08) ** 2) - 27.0 * math.exp(-((u - 0.42) / 0.09) ** 2) - 37.0 * math.exp(-((u - 0.68) / 0.11) ** 2)
            cd_pts.append((x, clamp(y_zero - val, 22.0, 102.0)))
            b_val = 20.0 * math.exp(-((u - 0.18) / 0.09) ** 2) - 22.0 * math.exp(-((u - 0.56) / 0.12) ** 2)
            ref_pts.append((x, clamp(y_zero - b_val, 22.0, 102.0)))
        els.append(path(poly_d(ref_pts), fill="none", stroke=pg["base"], sw=1.05, dash="3 2", role="detail"))
        els.append(path(poly_d(cd_pts), fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Highlight characteristic spectral extrema
        idx_min = min(range(len(cd_pts)), key=lambda i: -cd_pts[i][1])
        idx_max = min(range(len(cd_pts)), key=lambda i: cd_pts[i][1])
        els.append(circle(cd_pts[idx_min][0], cd_pts[idx_min][1], 2.8, fill=p2["base"], stroke=p2["stroke"], sw=1.0, role="detail"))
        els.append(circle(cd_pts[idx_max][0], cd_pts[idx_max][1], 2.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], int, Dict[str, Any]], List[str]]] = {
    "01_esi_taylor_cone": r01_esi_taylor_cone,
    "02_maldi_laser_plume": r02_maldi_laser_plume,
    "03_quadrupole_mass_filter": r03_quadrupole_mass_filter,
    "04_qtof_reflectron_flight": r04_qtof_reflectron_flight,
    "05_orbital_electrostatic_trap": r05_orbital_electrostatic_trap,
    "06_trapped_ion_mobility_ccs": r06_trapped_ion_mobility_ccs,
    "07_dda_topn_isolation": r07_dda_topn_isolation,
    "08_dia_wide_window_grid": r08_dia_wide_window_grid,
    "09_ms1_isotope_envelope": r09_ms1_isotope_envelope,
    "10_ms2_by_fragment_ladder": r10_ms2_by_fragment_ladder,
    "11_isobaric_reporter_plex": r11_isobaric_reporter_plex,
    "12_silac_heavy_light_pairs": r12_silac_heavy_light_pairs,
    "13_phospho_imac_tio2_enrichment": r13_phospho_imac_tio2_enrichment,
    "14_ubiquitin_digly_capture": r14_ubiquitin_digly_capture,
    "15_xlms_contact_arcs": r15_xlms_contact_arcs,
    "16_hdxms_uptake_curves": r16_hdxms_uptake_curves,
    "17_hdxms_protection_heatmap": r17_hdxms_protection_heatmap,
    "18_native_ms_charge_envelope": r18_native_ms_charge_envelope,
    "19_topdown_proteoform_frag": r19_topdown_proteoform_frag,
    "20_singlecell_proteomics_chip": r20_singlecell_proteomics_chip,
    "21_lc_nano_gradient_column": r21_lc_nano_gradient_column,
    "22_protease_digestion_workflow": r22_protease_digestion_workflow,
    "23_cryoem_holey_grid": r23_cryoem_holey_grid,
    "24_cryoem_plunge_vitrification": r24_cryoem_plunge_vitrification,
    "25_cryoem_micrograph_picking": r25_cryoem_micrograph_picking,
    "26_cryoem_2d_class_averages": r26_cryoem_2d_class_averages,
    "27_cryoem_3d_abinitio_recon": r27_cryoem_3d_abinitio_recon,
    "28_cryoem_fsc_resolution_curve": r28_cryoem_fsc_resolution_curve,
    "29_cryoet_tilt_series": r29_cryoet_tilt_series,
    "30_cryoet_subtomogram_avg": r30_cryoet_subtomogram_avg,
    "31_cryofib_lamella_milling": r31_cryofib_lamella_milling,
    "32_xray_vapor_diffusion": r32_xray_vapor_diffusion,
    "33_xray_crystal_harvest_loop": r33_xray_crystal_harvest_loop,
    "34_synchrotron_diffraction_pattern": r34_synchrotron_diffraction_pattern,
    "35_xray_electron_density_map": r35_xray_electron_density_map,
    "36_saxs_guinier_kratky_curves": r36_saxs_guinier_kratky_curves,
    "37_spr_sensorgram_kinetics": r37_spr_sensorgram_kinetics,
    "38_bli_optical_interferometry": r38_bli_optical_interferometry,
    "39_itc_binding_thermogram": r39_itc_binding_thermogram,
    "40_sec_mals_dls_biophysics": r40_sec_mals_dls_biophysics,
}


# ===========================================================================
# 1,000-ICON CURATED SCIENTIFIC CATALOG (40 Archetypes x 25 Variants)
# ===========================================================================

# Each group: (renderer_key, collection, category, base_tags, ontology, variants_25)
# Each variant: (slug_suffix, title, cfg_dict)

CATALOG_SPECS: List[Tuple[str, str, str, List[str], List[str], List[Tuple[str, str, Dict[str, Any]]]]] = [
    (
        "01_esi_taylor_cone",
        "Mass Spectrometry Ionization Sources",
        "labware-assays",
        ["proteomics", "mass-spectrometry", "ESI", "electrospray", "Taylor-cone"],
        ["MS:1000073", "CHMO:0000496"],
        [
            ("esi_nano_taylor_cone", "Nano-ESI Taylor Cone Emitter Plume", {"sheath": False, "polarity": "pos"}),
            ("esi_positive_mode_spray", "Positive-Mode Electrospray Ionization Cone", {"sheath": True, "polarity": "pos"}),
            ("esi_negative_mode_spray", "Negative-Mode Electrospray Ionization Cone", {"sheath": True, "polarity": "neg"}),
            ("esi_rayleigh_fission_cascade", "Electrospray Rayleigh Droplet Fission Cascade", {"sheath": False, "polarity": "pos"}),
            ("esi_ion_evaporation_model", "ESI Ion Evaporation Desolvation Plume", {"sheath": False, "polarity": "pos"}),
            ("esi_charge_residue_model", "ESI Charged-Residue Macromolecule Desolvation", {"sheath": False, "polarity": "pos"}),
            ("esi_sheath_gas_assisted", "Sheath-Gas Assisted Micro-ESI Sprayer", {"sheath": True, "polarity": "pos"}),
            ("esi_heated_capillary_inlet", "Heated-Capillary ESI Desolvation Interface", {"sheath": True, "polarity": "pos"}),
            ("esi_native_low_flow", "Native-MS Sub-Microliter Static Nano-ESI", {"sheath": False, "polarity": "pos"}),
            ("esi_microflow_hplc_source", "Microflow LC-ESI Ionization Source", {"sheath": True, "polarity": "pos"}),
            ("esi_capillary_high_voltage", "High-Voltage Capillary ESI Electric Field", {"sheath": False, "polarity": "pos"}),
            ("esi_dual_sprayer_lockmass", "Dual-Sprayer Lock-Mass Reference ESI Source", {"sheath": True, "polarity": "pos"}),
            ("esi_counter_electrode_cone", "ESI Sampling Cone Counter-Electrode Inlet", {"sheath": False, "polarity": "pos"}),
            ("esi_curtain_gas_desolvation", "Curtain-Gas Nitrogen ESI Desolvation Plume", {"sheath": True, "polarity": "pos"}),
            ("esi_submicron_borosilicate", "Submicron Borosilicate Tip Nano-ESI Plume", {"sheath": False, "polarity": "pos"}),
            ("esi_paper_spray_ambient", "Ambient Paper-Spray Electrospray Ionization", {"sheath": False, "polarity": "pos"}),
            ("esi_desorption_surface", "Desorption Electrospray (DESI) Surface Plume", {"sheath": True, "polarity": "pos", "tilt": -3.0}),
            ("esi_supercharging_reagent", "Supercharging Additive ESI High-Charge Plume", {"sheath": False, "polarity": "pos"}),
            ("esi_charge_reducing_buffer", "Ammonium Acetate Charge-Reducing Native ESI", {"sheath": False, "polarity": "pos"}),
            ("esi_phosphopeptide_neg", "Negative-Mode Phosphopeptide ESI Plume", {"sheath": False, "polarity": "neg"}),
            ("esi_glycopeptide_gentle", "Gentle Low-Temperature Glycopeptide ESI", {"sheath": True, "polarity": "pos"}),
            ("esi_intact_protein_spray", "Intact Proteoform Multiply-Charged ESI Plume", {"sheath": False, "polarity": "pos"}),
            ("esi_lipid_membrane_detergent", "Detergent-Micelle Membrane-Protein ESI Spray", {"sheath": True, "polarity": "pos"}),
            ("esi_chip_nozzle_array", "Microfabricated Silicon Nozzle ESI Array", {"sheath": False, "polarity": "pos"}),
            ("esi_pulsed_picoflow_spray", "Picoflow Single-Cell Proteomics ESI Emitter", {"sheath": False, "polarity": "pos"}),
        ],
    ),
    (
        "02_maldi_laser_plume",
        "Mass Spectrometry Ionization Sources",
        "labware-assays",
        ["proteomics", "mass-spectrometry", "MALDI", "laser-desorption", "plume"],
        ["MS:1000075", "CHMO:0000501"],
        [
            ("maldi_uv_desorption_plume", "UV-MALDI Laser Desorption Ionization Plume", {"delayed": True}),
            ("maldi_nitrogen_337nm", "337 nm Nitrogen Laser MALDI Plume", {"delayed": True}),
            ("maldi_ndyag_355nm", "355 nm Solid-State UV Laser MALDI Plume", {"delayed": False}),
            ("maldi_ir_soft_desorption", "Infrared IR-MALDI Soft Matrix Plume", {"delayed": True}),
            ("maldi_chca_peptide_bed", "CHCA Matrix Crystal Peptide MALDI Desorption", {"delayed": True}),
            ("maldi_dhb_glycan_bed", "DHB Needle-Crystal Glycan MALDI Plume", {"delayed": False}),
            ("maldi_sinapinic_protein", "Sinapinic Acid Intact-Protein MALDI Plume", {"delayed": True}),
            ("maldi_delayed_extraction", "Delayed-Extraction Pulsed-Grid MALDI Source", {"delayed": True}),
            ("maldi_continuous_extraction", "Continuous-Field Extraction MALDI Source", {"delayed": False}),
            ("maldi_msi_tissue_pixel", "MALDI Mass Spec Imaging Tissue Pixel Plume", {"delayed": True}),
            ("maldi_post_ionization", "MALDI-2 Laser Post-Ionization Dual Plume", {"delayed": True}),
            ("maldi_atmospheric_ap", "Atmospheric-Pressure AP-MALDI Plume", {"delayed": False}),
            ("maldi_negative_lipid", "Negative-Ion Lipid MALDI Desorption Plume", {"delayed": True}),
            ("maldi_anchor_target_spot", "Hydrophobic Anchor-Target MALDI Sample Spot", {"delayed": True}),
            ("maldi_thin_layer_matrix", "Thin-Layer Microcrystalline MALDI Deposit", {"delayed": False}),
            ("maldi_dried_droplet_spot", "Dried-Droplet Co-Crystallized MALDI Target", {"delayed": True}),
            ("maldi_sublimation_coating", "Vacuum-Sublimated Uniform Matrix MALDI", {"delayed": True}),
            ("maldi_in_source_decay", "MALDI In-Source Decay (ISD) Top-Down Plume", {"delayed": False}),
            ("maldi_bacterial_biotyping", "Whole-Cell Ribosomal MALDI Profiling Plume", {"delayed": True}),
            ("maldi_oligonucleotide_hpa", "3-HPA Matrix Oligonucleotide MALDI Plume", {"delayed": False}),
            ("maldi_crosslinked_complex", "High-Mass Crosslinked Complex MALDI Plume", {"delayed": True}),
            ("maldi_sali_nanostructure", "Matrix-Free Nanostructure Laser Desorption", {"delayed": False}),
            ("maldi_high_rep_raster", "High-Repetition-Rate Raster MALDI Plume", {"delayed": True}),
            ("maldi_reflection_extraction", "MALDI-TOF Ion Extraction Optics Grid", {"delayed": True}),
            ("maldi_spatial_proteomics", "Spatial Proteomics On-Tissue Tryptic MALDI", {"delayed": True}),
        ],
    ),
    (
        "03_quadrupole_mass_filter",
        "Mass Analyzers & Ion Optics",
        "labware-assays",
        ["mass-spectrometry", "quadrupole", "mass-filter", "RF-DC", "MRM"],
        ["MS:1000081", "CHMO:0000516"],
        [
            ("quad_hyperbolic_end_on", "Hyperbolic-Rod Quadrupole End-On Cross-Section", {"mode": "end_on"}),
            ("quad_rf_dc_mass_filter", "RF/DC Quadrupole Resonant Mass Filter", {"mode": "side_beam"}),
            ("quad_triple_mrm_srm", "Triple-Quadrupole Q1-q2-Q3 MRM Filter", {"mode": "triple"}),
            ("quad_saddle_equipotential", "Quadrupole Hyperbolic Saddle Equipotentials", {"mode": "end_on"}),
            ("quad_unstable_ejection", "Non-Resonant Unstable Ion Rod Ejection", {"mode": "side_beam"}),
            ("quad_q2_collision_cell", "Triple-Quadrupole Argon Collision Cell q2", {"mode": "triple"}),
            ("quad_narrow_unit_window", "Unit-Resolution 0.7 Da Quadrupole Isolation", {"mode": "end_on"}),
            ("quad_rf_only_ion_guide", "RF-Only Collisional Cooling Quadrupole Guide", {"mode": "side_beam"}),
            ("quad_precursor_scan_mode", "Triple-Quadrupole Precursor-Ion Scan Filter", {"mode": "triple"}),
            ("quad_mathieu_stable_core", "Mathieu Stability Core Ion Trajectory", {"mode": "end_on"}),
            ("quad_high_mass_extended", "Extended-Mass Native-MS Quadrupole Filter", {"mode": "side_beam"}),
            ("quad_neutral_loss_scan", "Triple-Quadrupole Neutral-Loss Scan Mode", {"mode": "triple"}),
            ("quad_linear_ion_trap", "2D Linear Quadrupole Ion Trap Radial Ejection", {"mode": "end_on"}),
            ("quad_axial_ejection_trap", "Linear Quadrupole Trap Axial Extraction", {"mode": "side_beam"}),
            ("quad_scheduled_mrm_assay", "Scheduled MRM Targeted Peptide Quantitation", {"mode": "triple"}),
            ("quad_phase_locked_rf", "Phase-Locked RF Quadrupole Electrode Pair", {"mode": "end_on"}),
            ("quad_segmented_pre_filter", "Segmented Pre-Filter Brubaker Quadrupole", {"mode": "side_beam"}),
            ("quad_product_ion_scan", "Triple-Quadrupole Product-Ion Scan Path", {"mode": "triple"}),
            ("quad_fringing_field_lens", "Quadrupole Entrance Fringing-Field Lens", {"mode": "end_on"}),
            ("quad_wide_bandpass_dia", "Wide-Bandpass DIA Quadrupole Stepping", {"mode": "side_beam"}),
            ("quad_srm_heavy_internal", "SRM Heavy-Standard Targeted Transition", {"mode": "triple"}),
            ("quad_low_mass_cutoff", "Quadrupole High-Pass Low-Mass Cutoff", {"mode": "end_on"}),
            ("quad_high_mass_cutoff", "Quadrupole Low-Pass High-Mass Cutoff", {"mode": "side_beam"}),
            ("quad_fast_polarity_switch", "Fast Polarity-Switching Triple Quadrupole", {"mode": "triple"}),
            ("quad_dual_pressure_trap", "Dual-Pressure Linear Quadrupole Trap", {"mode": "end_on"}),
        ],
    ),
    (
        "04_qtof_reflectron_flight",
        "Mass Analyzers & Ion Optics",
        "labware-assays",
        ["mass-spectrometry", "Q-TOF", "reflectron", "time-of-flight", "MCP"],
        ["MS:1000084", "CHMO:0000519"],
        [
            ("qtof_v_mode_reflectron", "Q-TOF V-Mode Single-Reflectron Flight Path", {"geom": "V"}),
            ("qtof_orthogonal_pusher", "Orthogonal-Acceleration Q-TOF Ion Pusher", {"geom": "V"}),
            ("qtof_w_mode_dual_mirror", "Q-TOF W-Mode Dual-Reflectron High-Res Path", {"geom": "W"}),
            ("qtof_energy_focusing_mirror", "Electrostatic Reflectron Energy-Focusing Mirror", {"geom": "V"}),
            ("qtof_light_heavy_dispersion", "TOF Mass-to-Charge Velocity Dispersion Path", {"geom": "V"}),
            ("qtof_multi_reflection_fold", "Multi-Reflection Folded-Path TOF Analyzer", {"geom": "W"}),
            ("qtof_cid_collision_tof", "Quadrupole-CID-TOF Fragmentation Beamline", {"geom": "V"}),
            ("qtof_mcp_chevron_detector", "Q-TOF Microchannel Plate Chevron Detector", {"geom": "V"}),
            ("qtof_extended_flight_tube", "Extended Field-Free Drift Tube W-Mode TOF", {"geom": "W"}),
            ("qtof_gridless_ion_mirror", "Gridless Electrostatic Reflectron Ion Mirror", {"geom": "V"}),
            ("qtof_dual_stage_reflectron", "Dual-Stage Mamyrin Reflectron Flight Optics", {"geom": "V"}),
            ("qtof_high_res_isotopic", "High-Resolution Folded-Path Isotopic Q-TOF", {"geom": "W"}),
            ("qtof_native_high_mz_tof", "High-m/z Native Complex Q-TOF Flight Tube", {"geom": "V"}),
            ("qtof_pulsed_extraction_oa", "Pulsed Orthogonal Extraction Q-TOF Geometry", {"geom": "V"}),
            ("qtof_folded_cyclic_drift", "Folded Multi-Bounce High-Res TOF Path", {"geom": "W"}),
            ("qtof_hdx_fast_acquisition", "Fast-Scanning HDX-MS Q-TOF Reflectron", {"geom": "V"}),
            ("qtof_dia_high_speed_tof", "High-Speed DIA Multiplexed Q-TOF Analyzer", {"geom": "V"}),
            ("qtof_ultra_high_resolution", "Ultra-High-Resolution W-Optics Q-TOF", {"geom": "W"}),
            ("qtof_ion_packet_bunching", "Spatial Ion-Packet Bunching Reflectron TOF", {"geom": "V"}),
            ("qtof_etd_qtof_hybrid", "ETD-Enabled Q-TOF Reflectron Mass Analyzer", {"geom": "V"}),
            ("qtof_dual_mirror_turnaround", "Dual-Mirror Turnaround Energy Compensation", {"geom": "W"}),
            ("qtof_time_to_digital_mcp", "Time-to-Digital Converter MCP Q-TOF Readout", {"geom": "V"}),
            ("qtof_mobility_coupled_tof", "Ion-Mobility Coupled Q-TOF Flight Path", {"geom": "V"}),
            ("qtof_sub_ppm_calibration", "Sub-ppm Lock-Mass Calibrated W-Mode Q-TOF", {"geom": "W"}),
            ("qtof_metastable_post_source", "Post-Source Decay Reflectron TOF Path", {"geom": "V"}),
        ],
    ),
    (
        "05_orbital_electrostatic_trap",
        "Mass Analyzers & Ion Optics",
        "labware-assays",
        ["mass-spectrometry", "orbital-electrostatic-trap", "spindle-electrode", "FTMS", "image-current"],
        ["MS:1000484", "CHMO:0000520"],
        [
            ("orbital_spindle_trap_core", "Orbital Electrostatic Ion Trap Spindle Geometry", {}),
            ("orbital_axial_harmonic_osc", "Harmonic Axial-Orbital Ion Oscillation Path", {}),
            ("orbital_split_barrel_pickup", "Split-Barrel Differential Image-Current Pickup", {}),
            ("orbital_curved_trap_inject", "Curved Ion-Storage Trap Pulsed Injection", {}),
            ("orbital_high_field_compact", "High-Field Compact Spindle Electrostatic Trap", {}),
            ("orbital_ft_transient_decay", "Image-Current Time-Domain Transient Acquisition", {}),
            ("orbital_quadro_logarithmic", "Quadro-Logarithmic Electrostatic Potential Trap", {}),
            ("orbital_ultra_high_res_1m", "Ultra-High-Resolution Long-Transient Spindle Trap", {}),
            ("orbital_electrodynamic_squeez", "Electrodynamic Squeezing Ion Packet Injection", {}),
            ("orbital_phase_coherent_ring", "Phase-Coherent Orbiting Ion Ring Dynamics", {}),
            ("orbital_hcd_cell_coupled", "HCD Collision-Cell Coupled Orbital Ion Trap", {}),
            ("orbital_native_emr_trap", "Extended-Mass-Range Native Orbital Ion Trap", {}),
            ("orbital_topdown_fine_iso", "Top-Down Isotopic Fine-Structure Spindle Trap", {}),
            ("orbital_isobaric_reporter_res", "Isobaric Reporter-Ion High-Res Spindle Trap", {}),
            ("orbital_ms3_synchronous_trap", "Synchronous Precursor MS3 Orbital Ion Trap", {}),
            ("orbital_space_charge_agc", "Automatic Gain Control Space-Charge Ion Packet", {}),
            ("orbital_etd_hybrid_spindle", "ETD-Hybrid Orbital Electrostatic Mass Analyzer", {}),
            ("orbital_uvpd_coupled_trap", "UVPD Photodissociation Orbital Ion Trap", {}),
            ("orbital_parallel_ion_detect", "Parallel Multi-m/z Image-Current Detection", {}),
            ("orbital_dia_fast_transient", "Short-Transient High-Speed DIA Orbital Trap", {}),
            ("orbital_central_spindle_hv", "Central Spindle Electrode Potential Profile", {}),
            ("orbital_dephasing_collision", "Background-Gas Collisional Transient Dephasing", {}),
            ("orbital_enhanced_ft_phase", "Phase-Corrected Absorption-Mode FT Spectrum", {}),
            ("orbital_single_ion_charge", "Charge-Detection Single-Ion Orbital Trap", {}),
            ("orbital_low_noise_preamp", "Cryogenic Low-Noise Differential Preamp Pickup", {}),
        ],
    ),
    (
        "06_trapped_ion_mobility_ccs",
        "Mass Analyzers & Ion Optics",
        "labware-assays",
        ["mass-spectrometry", "ion-mobility", "CCS", "drift-tube", "conformer"],
        ["MS:1002815", "CHMO:0000522"],
        [
            ("ims_drift_tube_ccs", "Uniform-Field Drift-Tube CCS Separation", {}),
            ("ims_trapped_mobility_tunnel", "Trapped Ion Mobility Counterflow Gas Tunnel", {}),
            ("ims_compact_vs_extended", "Compact vs Extended Conformer CCS Mobility", {}),
            ("ims_traveling_wave_rings", "Traveling-Wave Stacked-Ring Ion Mobility", {}),
            ("ims_arrival_time_bimodal", "Bimodal Conformer Arrival-Time Distribution", {}),
            ("ims_faims_compensation", "High-Field Asymmetric Waveform Ion Mobility", {}),
            ("ims_cyclic_multipass_ccs", "Multi-Pass Cyclic Ion Mobility Separation", {}),
            ("ims_helium_buffer_gas", "Helium Buffer-Gas Hard-Sphere CCS Drift", {}),
            ("ims_nitrogen_polarizable", "Nitrogen Buffer-Gas Collisional Cross-Section", {}),
            ("ims_proline_cis_trans", "Cis/Trans Proline Isomer Mobility Resolution", {}),
            ("ims_phospho_positional_iso", "Phosphosite Positional Isomer CCS Separation", {}),
            ("ims_glycan_linkage_ccs", "Glycan Anomeric Linkage Mobility Separation", {}),
            ("ims_native_complex_unfold", "Collision-Induced Unfolding (CIU) CCS Shift", {}),
            ("ims_mobility_sync_accum", "Parallel Accumulation Serial Fragmentation IMS", {}),
            ("ims_dual_tunnel_duty_cycle", "Dual-Tunnel 100% Duty-Cycle Trapped IMS", {}),
            ("ims_charge_state_filtering", "Singly-Charged Noise Filtering via Mobility", {}),
            ("ims_guard_ring_uniform_e", "Stacked Guard-Ring Uniform Electric Field", {}),
            ("ims_ion_funnel_focusing", "Electrodynamic Ion-Funnel Mobility Focusing", {}),
            ("ims_lipid_double_bond_iso", "Lipid Double-Bond Positional CCS Resolution", {}),
            ("ims_crosslinked_conformers", "Crosslinked Protein Conformer CCS Filtering", {}),
            ("ims_metalloprotein_folding", "Metal-Bound Compact Holoprotein CCS Shift", {}),
            ("ims_idp_broad_atd", "Intrinsically Disordered Protein Broad ATD", {}),
            ("ims_amyloid_oligomer_ccs", "Amyloid Oligomer Assembly CCS Ladder", {}),
            ("ims_high_pressure_gate", "Bradbury-Nielsen Pulsed Ion-Gate Drift Tube", {}),
            ("ims_ccs_calibration_curve", "Polyalanine CCS Calibration Mobility Profile", {}),
        ],
    ),
    (
        "07_dda_topn_isolation",
        "Mass Spectrometry Acquisition Workflows",
        "signaling-arrows",
        ["proteomics", "DDA", "top-N", "precursor-isolation", "shotgun-MS"],
        ["MS:1000580", "EDAM:operation_3627"],
        [
            ("dda_top10_cycle", "DDA Top-10 Precursor Selection Cycle", {}),
            ("dda_top20_rapid_scan", "DDA Top-20 Rapid Fragmentation Survey", {}),
            ("dda_dynamic_exclusion", "DDA Dynamic Exclusion Window Mapping", {}),
            ("dda_apex_triggered_ms2", "Chromatographic Apex-Triggered DDA MS2", {}),
            ("dda_charge_state_filter", "DDA Multiply-Charged Precursor Filter (z>=2)", {}),
            ("dda_intensity_threshold", "DDA Intensity-Threshold Precursor Ranking", {}),
            ("dda_narrow_quad_window", "DDA Narrow 1.2 Da Quadrupole Isolation", {}),
            ("dda_inclusion_list_prm", "Inclusion-List Targeted PRM Acquisition", {}),
            ("dda_realtime_search_rts", "Real-Time Database Search Guided DDA", {}),
            ("dda_faims_cv_stepped", "Compensation-Voltage Stepped FAIMS-DDA", {}),
            ("dda_mobility_sync_pick", "Mobility-Resolved Synchronized Top-N Precursor Pick", {}),
            ("dda_boxcar_ms1_fill", "Segmented BoxCar MS1 Dynamic-Range Fill", {}),
            ("dda_neutral_loss_trigger", "Phospho Neutral-Loss Triggered MS3 DDA", {}),
            ("dda_oxonium_product_trig", "Glycopeptide Oxonium-Ion Triggered ETD DDA", {}),
            ("dda_isotopic_pattern_pick", "Monoisotopic-Peak Verified DDA Precursor", {}),
            ("dda_stochastic_undersamp", "Low-Abundance Stochastic Undersampling Map", {}),
            ("dda_match_between_runs", "MS1 Match-Between-Runs Feature Transfer", {}),
            ("dda_coisolation_chimera", "Chimeric Co-Isolated Precursor DDA Window", {}),
            ("dda_duty_cycle_budget", "Fixed-Cycle-Time DDA Top-Speed Budget", {}),
            ("dda_heavy_spike_trigger", "Heavy-Isotope Triggered SureQuant-Style DDA", {}),
            ("dda_xlms_high_charge", "High-Charge (z>=4) Crosslink-Selective DDA", {}),
            ("dda_topdown_intact_pick", "Intact-Proteoform High-m/z DDA Selection", {}),
            ("dda_singlecell_long_fill", "Single-Cell Long-Injection-Time DDA Scan", {}),
            ("dda_exclusion_contaminant", "Background Contaminant Exclusion-List DDA", {}),
            ("dda_library_generation", "Offline-Fractionated Spectral Library DDA", {}),
        ],
    ),
    (
        "08_dia_wide_window_grid",
        "Mass Spectrometry Acquisition Workflows",
        "signaling-arrows",
        ["proteomics", "DIA", "wide-window", "m/z-RT", "multiplexed"],
        ["MS:1003215", "EDAM:operation_3627"],
        [
            ("dia_fixed_wide_windows", "DIA Fixed-Width m/z-RT Isolation Grid", {"style": "fixed"}),
            ("dia_variable_density_grid", "DIA Precursor-Density Variable-Width Grid", {"style": "variable"}),
            ("dia_staggered_overlapping", "DIA Staggered 50%-Overlapping Window Grid", {"style": "staggered"}),
            ("dia_diagonal_mobility", "Mobility-Coupled Diagonal DIA Isolation Grid", {"style": "diagonal"}),
            ("dia_narrow_2da_highspeed", "Ultra-Narrow 2 Da High-Speed DIA Grid", {"style": "fixed"}),
            ("dia_variable_phospho", "Phosphoproteomics Variable-Window DIA Map", {"style": "variable"}),
            ("dia_demultiplex_stagger", "Computational Demultiplexed Staggered DIA", {"style": "staggered"}),
            ("dia_mobility_slice_polygon", "Multi-Polygon Ion-Mobility DIA Window Stack", {"style": "diagonal"}),
            ("dia_gpf_gas_phase_frac", "Gas-Phase Fractionated Narrow-Range GPF-DIA", {"style": "fixed"}),
            ("dia_library_free_direct", "Library-Free Direct-DIA Peptide Extraction", {"style": "variable"}),
            ("dia_spectral_lib_match", "Spectral-Library Co-Eluting DIA XIC Grid", {"style": "staggered"}),
            ("dia_synchro_diagonal_scan", "Synchronized Diagonal-Sweep Mobility DIA", {"style": "diagonal"}),
            ("dia_multiplexed_msx", "Multiplexed Random-Window MSX-DIA Grid", {"style": "fixed"}),
            ("dia_plasma_deep_variable", "Plasma Proteomics Variable-Window DIA", {"style": "variable"}),
            ("dia_singlecell_wide_win", "Single-Cell High-Sensitivity Wide-Window DIA", {"style": "staggered"}),
            ("dia_midia_2d_mobility", "2D m/z-Mobility Decoded Diagonal DIA Grid", {"style": "diagonal"}),
            ("dia_ptm_site_localization", "PTM Site-Confident Narrow-Window DIA", {"style": "fixed"}),
            ("dia_quant_ms2_fragment", "MS2 Fragment-Level Co-Elution DIA Grid", {"style": "variable"}),
            ("dia_staggered_cycle_half", "Half-Window Offset Staggered DIA Cycle", {"style": "staggered"}),
            ("dia_tims_diagonal_ramp", "Diagonal Ion-Mobility Ramp DIA Polygons", {"style": "diagonal"}),
            ("dia_scanning_quad_window", "Continuous Scanning-Quadrupole DIA Band", {"style": "fixed"}),
            ("dia_immunopeptidomics", "HLA Immunopeptidomics Variable DIA Grid", {"style": "variable"}),
            ("dia_plex_label_stagger", "Mass-Tag Multiplexed Staggered DIA Grid", {"style": "staggered"}),
            ("dia_slice_mobility_opt", "Optimal Mobility-Slice Diagonal DIA Grid", {"style": "diagonal"}),
            ("dia_zero_missing_values", "Complete-Matrix Zero-Missing-Value DIA Map", {"style": "fixed"}),
        ],
    ),
    (
        "09_ms1_isotope_envelope",
        "Mass Spectrometry Spectra & Signals",
        "signaling-arrows",
        ["mass-spectrometry", "MS1", "isotope-envelope", "averagine", "monoisotopic"],
        ["MS:1000579", "EDAM:data_2536"],
        [
            ("ms1_iso_z1_singly", "MS1 Singly-Charged (z=1+) Isotope Envelope", {"z": 1, "mass_shift": 0.2, "chimeric": False}),
            ("ms1_iso_z2_doubly", "MS1 Doubly-Charged (z=2+) Tryptic Envelope", {"z": 2, "mass_shift": 0.5, "chimeric": False}),
            ("ms1_iso_z3_triply", "MS1 Triply-Charged (z=3+) Peptide Envelope", {"z": 3, "mass_shift": 0.9, "chimeric": False}),
            ("ms1_iso_z4_quadruply", "MS1 Quadruply-Charged (z=4+) Envelope", {"z": 4, "mass_shift": 1.3, "chimeric": False}),
            ("ms1_iso_z5_high_charge", "MS1 High-Charge (z=5+) Tight-Spaced Envelope", {"z": 5, "mass_shift": 1.8, "chimeric": False}),
            ("ms1_iso_averagine_lowmw", "Low-MW Monoisotopic-Dominant Averagine Fit", {"z": 2, "mass_shift": 0.1, "chimeric": False}),
            ("ms1_iso_averagine_highmw", "High-MW M+2 Shifted Averagine Distribution", {"z": 3, "mass_shift": 2.1, "chimeric": False}),
            ("ms1_iso_chimeric_overlap", "Chimeric Overlapping Co-Eluting MS1 Clusters", {"z": 2, "mass_shift": 0.7, "chimeric": True}),
            ("ms1_iso_fine_structure_s", "Sulfur-34 Isotopic Fine-Structure Splitting", {"z": 1, "mass_shift": 0.4, "chimeric": True}),
            ("ms1_iso_c13_shift", "13C-Enriched Metabolic Isotope Shift Envelope", {"z": 2, "mass_shift": 1.4, "chimeric": False}),
            ("ms1_iso_n15_partial", "Partial 15N Metabolic Labeling MS1 Envelope", {"z": 2, "mass_shift": 1.9, "chimeric": False}),
            ("ms1_iso_deuterium_broad", "Deuterium-Uptake Broadened HDX MS1 Envelope", {"z": 3, "mass_shift": 2.3, "chimeric": False}),
            ("ms1_iso_monoisotopic_cal", "Monoisotopic M0 Peak Assignment Caliper", {"z": 2, "mass_shift": 0.6, "chimeric": False}),
            ("ms1_iso_neutron_mass_def", "Neutron Mass-Defect Sub-mDa Resolution", {"z": 3, "mass_shift": 0.8, "chimeric": True}),
            ("ms1_iso_deconvolved_m", "Deconvolved Neutral-Mass Monoisotopic Peak", {"z": 1, "mass_shift": 0.0, "chimeric": False}),
            ("ms1_iso_halide_m2_sig", "Chlorine/Bromine M+2 Isotope Signature", {"z": 1, "mass_shift": 1.2, "chimeric": True}),
            ("ms1_iso_glycopeptide_env", "High-Mass Glycopeptide Broad MS1 Envelope", {"z": 4, "mass_shift": 2.2, "chimeric": False}),
            ("ms1_iso_phospho_shift", "Phosphopeptide +80 Da Mass-Defect Envelope", {"z": 2, "mass_shift": 0.9, "chimeric": False}),
            ("ms1_iso_disulfide_pair", "Disulfide-Linked Peptide Pair z=4+ Envelope", {"z": 4, "mass_shift": 1.7, "chimeric": False}),
            ("ms1_iso_crosslink_z5", "Crosslinked Dipeptide z=5+ Isotope Cluster", {"z": 5, "mass_shift": 2.0, "chimeric": True}),
            ("ms1_iso_intact_topdown", "Intact Protein Resolved Isotope Distribution", {"z": 5, "mass_shift": 2.4, "chimeric": False}),
            ("ms1_iso_selenium_pattern", "Selenomethionine Characteristic Isotope Pattern", {"z": 2, "mass_shift": 1.5, "chimeric": True}),
            ("ms1_iso_heavy_o18_water", "18O-Water C-Terminal Enzymatic Shift Cluster", {"z": 2, "mass_shift": 1.1, "chimeric": True}),
            ("ms1_iso_mass_accuracy", "Sub-ppm Centroid Mass Accuracy Envelope", {"z": 3, "mass_shift": 0.6, "chimeric": False}),
            ("ms1_iso_charge_deiso", "Charge-State Deisotoping Envelope Model", {"z": 3, "mass_shift": 1.1, "chimeric": False}),
        ],
    ),
    (
        "10_ms2_by_fragment_ladder",
        "Mass Spectrometry Spectra & Signals",
        "signaling-arrows",
        ["proteomics", "MS2", "b-ions", "y-ions", "fragmentation", "tandem-MS"],
        ["MS:1000580", "EDAM:data_2536"],
        [
            ("ms2_hcd_by_ladder", "HCD Peptide Backbone b/y Fragment Ladder", {"mirror": False}),
            ("ms2_cid_y_dominant", "CID Resonant-Excitation y-Ion Dominant Ladder", {"mirror": False}),
            ("ms2_etd_cz_radical", "ETD Electron-Transfer c/z Fragment Ladder", {"mirror": False}),
            ("ms2_mirror_library_match", "MS2 Experimental vs Spectral-Library Mirror", {"mirror": True}),
            ("ms2_ethcd_dual_series", "EThcD Dual b/y + c/z Hybrid Fragment Spectrum", {"mirror": False}),
            ("ms2_phospho_neutral_loss", "Phosphopeptide -98 Da H3PO4 Neutral-Loss MS2", {"mirror": False}),
            ("ms2_glyco_oxonium_ions", "Glycopeptide Low-m/z Oxonium-Ion MS2 Ladder", {"mirror": False}),
            ("ms2_mirror_prosit_pred", "Deep-Learning Predicted vs Observed MS2 Mirror", {"mirror": True}),
            ("ms2_proline_effect_y", "N-Terminal Proline-Effect Intense y-Ion Peak", {"mirror": False}),
            ("ms2_denovo_sequence_gap", "De Novo Peptide Sequence-Gap Mass Ladder", {"mirror": False}),
            ("ms2_immonium_low_mz", "Amino-Acid Immonium Diagnostic Low-m/z Ions", {"mirror": False}),
            ("ms2_mirror_isomer_diff", "PTM Positional Isomer MS2 Mirror Comparison", {"mirror": True}),
            ("ms2_uvpd_193nm_rich", "193 nm UVPD Multi-Series Backbone MS2", {"mirror": False}),
            ("ms2_ecd_ptm_preserving", "ECD PTM-Preserving c/z Fragmentation Ladder", {"mirror": False}),
            ("ms2_water_ammonia_loss", "b/y-H2O and y-NH3 Neutral-Loss Satellite Peaks", {"mirror": False}),
            ("ms2_mirror_heavy_light", "Heavy vs Light Synthetic Standard MS2 Mirror", {"mirror": True}),
            ("ms2_diagnostic_kgg_ion", "Ubiquitin di-Gly Remnant Diagnostic MS2 Ladder", {"mirror": False}),
            ("ms2_acetyl_lysine_126", "Acetyl-Lysine 126.09 Da Diagnostic Ion MS2", {"mirror": False}),
            ("ms2_cleavable_xl_doublet", "MS-Cleavable Crosslink Signature Doublet MS2", {"mirror": False}),
            ("ms2_mirror_dia_pseudo", "DIA Pseudo-Spectrum vs DDA Reference Mirror", {"mirror": True}),
            ("ms2_stepped_nce_hcd", "Stepped Normalized Collision Energy HCD MS2", {"mirror": False}),
            ("ms2_charge_2_y_series", "Doubly-Charged Fragment y2+ Ion MS2 Ladder", {"mirror": False}),
            ("ms2_internal_fragments", "High-Energy Internal Peptide Fragment Ions", {"mirror": False}),
            ("ms2_mirror_cosine_score", "High-Cosine Spectral Similarity Mirror Plot", {"mirror": True}),
            ("ms2_sulfotyrosine_etd", "Labile Sulfotyrosine-Preserving ETD MS2 Ladder", {"mirror": False}),
        ],
    ),
    (
        "11_isobaric_reporter_plex",
        "Quantitative Proteomics Multiplexing",
        "labware-assays",
        ["proteomics", "isobaric-tag", "reporter-ions", "multiplexing", "mass-spectrometry"],
        ["MS:1002616", "PRIDE:0000314"],
        [
            ("iso_6plex_reporters", "Isobaric 6-Plex Reporter-Ion Cluster", {"plex": 6}),
            ("iso_8plex_reporters", "Isobaric 8-Plex Reporter-Ion Cluster", {"plex": 8}),
            ("iso_10plex_neutron", "Isobaric 10-Plex Neutron-Encoded Reporter Cluster", {"plex": 10}),
            ("iso_11plex_bridge", "Isobaric 11-Plex Multi-Batch Bridge Channel Plex", {"plex": 11}),
            ("iso_16plex_proline", "Isobaric 16-Plex Proline-Reporter Multiplex", {"plex": 16}),
            ("iso_18plex_deep", "Isobaric 18-Plex Deep-Proteome Reporter Set", {"plex": 18}),
            ("iso_4plex_amine_classic", "Isobaric 4-Plex Amine-Reactive Reporter Tag", {"plex": 4}),
            ("iso_sps_ms3_notch", "Synchronous Precursor Selection SPS-MS3 Plex", {"plex": 11}),
            ("iso_coisolation_compress", "MS2 Co-Isolation Ratio-Compression Profile", {"plex": 10}),
            ("iso_nhs_ester_amine_tag", "NHS-Ester N-Terminus & Lysine Isobaric Tag", {"plex": 8}),
            ("iso_mass_balancer_design", "Reporter + Mass-Balancer Constant-Mass Tag", {"plex": 10}),
            ("iso_singlecell_carrier", "Single-Cell Proteomics Carrier-Channel Plex", {"plex": 16}),
            ("iso_dileu_12plex_tag", "Dimethyl-Leucine (DiLeu) 12-Plex Isobaric Tag", {"plex": 12}),
            ("iso_cys_reactive_iodotag", "Cysteine-Reactive Iodo-Isobaric Plex Tag", {"plex": 6}),
            ("iso_carbonyl_glycan_tag", "Carbonyl-Reactive Glycan Isobaric Tag", {"plex": 6}),
            ("iso_phospho_isobaric_quant", "Multiplexed Phosphoproteomics Isobaric Quant", {"plex": 16}),
            ("iso_thermal_proteome_tpp", "Thermal Proteome Profiling (TPP) 10-Temp Plex", {"plex": 10}),
            ("iso_pisa_solubility_plex", "Proteome Integral Solubility (PISA) 16-Plex", {"plex": 16}),
            ("iso_deuterium_isotopolog", "Deuterium-Free 13C/15N Co-Eluting Isobaric", {"plex": 11}),
            ("iso_ms2_highres_60k", "High-Resolution 60k Split-Reporter MS2 Scan", {"plex": 18}),
            ("iso_rts_ms3_triggered", "Real-Time Search Triggered SPS-MS3 Reporters", {"plex": 16}),
            ("iso_timecourse_kinetics", "Multi-Timepoint Dynamic Proteome 10-Plex", {"plex": 10}),
            ("iso_dose_response_curve", "Drug Dose-Response 11-Plex Reporter Ladder", {"plex": 11}),
            ("iso_ultra_32plex_grid", "Ultra-Multiplexed 32-Plex Reporter Cluster", {"plex": 18}),
            ("iso_faims_ms2_clean", "FAIMS-Filtered Interference-Free Isobaric MS2", {"plex": 16}),
        ],
    ),
    (
        "12_silac_heavy_light_pairs",
        "Quantitative Proteomics Multiplexing",
        "signaling-arrows",
        ["proteomics", "SILAC", "stable-isotope", "heavy-light", "quantitation"],
        ["MS:1001835", "PRIDE:0000315"],
        [
            ("silac_duplex_1to1", "SILAC Duplex 1:1 Equal Heavy/Light Peak Pair", {"triplex": False, "ratio": 1.0}),
            ("silac_upregulated_heavy", "SILAC Heavy-Upregulated 2:1 Peak Doublet", {"triplex": False, "ratio": 1.8}),
            ("silac_downregulated_heavy", "SILAC Heavy-Downregulated 1:2 Peak Doublet", {"triplex": False, "ratio": 0.45}),
            ("silac_triplex_l_m_h", "SILAC Triplex Light/Medium/Heavy Peak Triplet", {"triplex": True, "ratio": 1.4}),
            ("silac_arg10_lys8_shift", "SILAC Arg10/Lys8 Delta-m/z Doublet Spacing", {"triplex": False, "ratio": 1.35}),
            ("silac_pulsed_turnover", "Pulsed-SILAC Protein Synthesis Turnover Pair", {"triplex": False, "ratio": 0.72}),
            ("silac_super_spikein", "Super-SILAC Heavy Reference Spike-In Quant", {"triplex": False, "ratio": 1.15}),
            ("silac_triplex_timecourse", "Triplex SILAC 3-Timepoint Signaling Dynamics", {"triplex": True, "ratio": 0.65}),
            ("silac_label_swap_reverse", "Forward/Reverse Label-Swap SILAC Validation", {"triplex": False, "ratio": 0.55}),
            ("silac_in_vivo_mouse", "In Vivo Heavy-Lysine Mouse Tissue SILAC Pair", {"triplex": False, "ratio": 1.5}),
            ("silac_dimethyl_chemical", "Stable-Isotope Dimethyl Labeling Peak Pair", {"triplex": True, "ratio": 1.25}),
            ("silac_mtraq_nonisobaric", "Non-Isobaric mTRAQ MS1 Precursor Pair", {"triplex": False, "ratio": 0.85}),
            ("silac_plex_dia_ms1", "plexDIA Mass-Tag Non-Isobaric MS1 Triplet", {"triplex": True, "ratio": 1.6}),
            ("silac_interactome_apms", "AP-MS Specific Binder vs Background SILAC", {"triplex": False, "ratio": 1.9}),
            ("silac_secretome_azido", "Pulsed-SILAC Click-Secretome Heavy Pair", {"triplex": False, "ratio": 0.62}),
            ("silac_phospho_stoich", "SILAC Phosphosite Occupancy Heavy/Light Pair", {"triplex": False, "ratio": 1.45}),
            ("silac_n15_metabolic", "Uniform 15N Metabolic Labeling MS1 Doublet", {"triplex": False, "ratio": 0.92}),
            ("silac_arg_to_pro_conv", "Arginine-to-Proline Conversion Satellite Peak", {"triplex": True, "ratio": 0.78}),
            ("silac_dynamic_organelle", "Dynamic Organelle Remodeling SILAC Triplet", {"triplex": True, "ratio": 1.3}),
            ("silac_ubiquitin_degrade", "Proteasome-Inhibition Ubiquitin SILAC Pair", {"triplex": False, "ratio": 1.75}),
            ("silac_histone_methyl_h", "Heavy-Methyl SILAC Histone Methylation Pair", {"triplex": False, "ratio": 0.68}),
            ("silac_o18_proteolysis", "18O-Enzymatic Digestion Heavy/Light Doublet", {"triplex": False, "ratio": 1.2}),
            ("silac_neutron_neu_code", "Neutron-Encoded NeuCode High-Res SILAC Pair", {"triplex": True, "ratio": 1.05}),
            ("silac_coeluting_xic_hl", "Co-Eluting Heavy/Light Precursor Ratio Pair", {"triplex": False, "ratio": 1.55}),
            ("silac_half_life_decay", "Protein Half-Life Heavy-Decay SILAC Profile", {"triplex": False, "ratio": 0.48}),
        ],
    ),
    (
        "13_phospho_imac_tio2_enrichment",
        "PTM Enrichment & Affinity Capture",
        "labware-assays",
        ["proteomics", "phosphoproteomics", "IMAC", "TiO2", "enrichment"],
        ["OBI:0000070", "CHMO:0001004"],
        [
            ("phospho_tio2_bidentate", "TiO2 Microsphere Bidentate Phosphate Capture", {"kind": "tio2"}),
            ("phospho_fe3_imac_bead", "Fe3+-IMAC Chelation Agarose Phospho-Capture", {"kind": "imac"}),
            ("phospho_ti4_imac_polymer", "Ti4+-IMAC Polymer Microsphere Enrichment", {"kind": "imac"}),
            ("phospho_ga3_imac_resin", "Ga3+-IMAC Immobilized Metal Affinity Resin", {"kind": "imac"}),
            ("phospho_zro2_oxide_bead", "ZrO2 Zirconium-Oxide Phosphopeptide Capture", {"kind": "tio2"}),
            ("phospho_tandem_tio2_imac", "Sequential TiO2-IMAC Tandem Phospho Capture", {"kind": "tio2"}),
            ("phospho_acid_dhb_loading", "Acidic DHB/Glycolic-Acid Competitor Loading", {"kind": "tio2"}),
            ("phospho_nh4oh_elution", "High-pH NH4OH Phosphopeptide Bead Elution", {"kind": "imac"}),
            ("phospho_multi_2p_3p", "Multiply-Phosphorylated (2P/3P) IMAC Capture", {"kind": "imac"}),
            ("phospho_mono_1p_tio2", "Mono-Phosphorylated Peptide TiO2 Enrichment", {"kind": "tio2"}),
            ("phospho_magnetic_tio2", "Paramagnetic TiO2-Coated Bead Auto-Capture", {"kind": "tio2"}),
            ("phospho_magnetic_fe_imac", "Automated 96-Well Magnetic Fe-IMAC Capture", {"kind": "imac"}),
            ("phospho_phosphtyr_enrich", "Phosphotyrosine (pTyr) Affinity Enrichment", {"kind": "imac"}),
            ("phospho_phosphoser_thr", "pSer/pThr Global Kinome TiO2 Enrichment", {"kind": "tio2"}),
            ("phospho_histidine_mild", "Acid-Labile Phosphohistidine Mild Enrichment", {"kind": "imac"}),
            ("phospho_spin_tip_tio2", "Micro-Spin-Tip Packed TiO2 Bead Enrichment", {"kind": "tio2"}),
            ("phospho_hplc_fe_imac_col", "Online HPLC Fe-IMAC Analytical Column Capture", {"kind": "imac"}),
            ("phospho_simac_sequential", "Sequential Elution IMAC (SIMAC) Fractionation", {"kind": "imac"}),
            ("phospho_poly_mac_dendrim", "Soluble Nanopolymer Metal-Affinity Capture", {"kind": "imac"}),
            ("phospho_nonphospho_wash", "Non-Phosphorylated Peptide Flow-Through Wash", {"kind": "tio2"}),
            ("phospho_glyco_coenrich", "Sialic-Acid Glycopeptide TiO2 Co-Enrichment", {"kind": "tio2"}),
            ("phospho_low_input_micro", "Low-Input Micro-Scale TiO2 Phospho Capture", {"kind": "tio2"}),
            ("phospho_nta_chelate_arm", "NTA-Fe3+ Tridentate Chelator IMAC Bead", {"kind": "imac"}),
            ("phospho_ida_chelate_arm", "IDA-Ga3+ Iminodiacetic IMAC Capture Bead", {"kind": "imac"}),
            ("phospho_al2o3_oxide_bead", "Alumina Al2O3 Metal-Oxide Phospho Capture", {"kind": "tio2"}),
        ],
    ),
    (
        "14_ubiquitin_digly_capture",
        "PTM Enrichment & Affinity Capture",
        "proteins-molecules",
        ["proteomics", "ubiquitin", "di-Gly", "K-epsilon-GG", "immunoaffinity"],
        ["GO:0016567", "OBI:0000070"],
        [
            ("ubiq_kgg_antibody_bead", "Anti-K-epsilon-GG Antibody Bead Capture", {}),
            ("ubiq_tryptic_digly_stub", "Tryptic Ubiquitin Remnant di-Gly Peptide", {}),
            ("ubiq_k48_chain_linkage", "K48-Linked Polyubiquitin Proteasome Tag", {}),
            ("ubiq_k63_signaling_chain", "K63-Linked Polyubiquitin Signaling Capture", {}),
            ("ubiq_m1_linear_linkage", "M1 Linear Head-to-Tail Ubiquitin Capture", {}),
            ("ubiq_k11_mitotic_chain", "K11-Linked Mitotic Ubiquitin Remnant Pull", {}),
            ("ubiq_k27_dna_repair", "K27-Linked DNA-Damage Ubiquitin Capture", {}),
            ("ubiq_k29_k33_atypical", "Atypical K29/K33 Ubiquitin Linkage Profiling", {}),
            ("ubiq_branched_k48_k63", "Branched Heterotypic K48/K63 Ubiquitin Pull", {}),
            ("ubiq_ubisite_lysc_capture", "UbiSite Lys-C Extended Remnant Antibody", {}),
            ("ubiq_sumo_remnant_cap", "SUMO1/2/3 Tryptic Remnant Immuno-Capture", {}),
            ("ubiq_nedd8_cullin_cap", "NEDD8 Cullin-RING di-Gly Remnant Capture", {}),
            ("ubiq_isg15_interferon", "ISG15 Interferon-Induced di-Gly Capture", {}),
            ("ubiq_tube_tandem_domain", "Tandem Ubiquitin-Binding Entity (TUBE) Pull", {}),
            ("ubiq_dub_cleavage_prof", "Deubiquitinase (DUB) Substrate Profiling", {}),
            ("ubiq_e3_ligase_substrate", "E3 Ubiquitin Ligase Substrate Capture", {}),
            ("ubiq_protac_degrader_ms", "PROTAC Targeted-Degradation di-Gly Profile", {}),
            ("ubiq_molecular_glue_ub", "Molecular-Glue Neo-Substrate Ubiquitination", {}),
            ("ubiq_crosslinked_igg_bead", "DMP-Crosslinked Anti-K-GG Agarose Bead", {}),
            ("ubiq_on_bead_isobaric_label", "On-Bead Isobaric Labeling of di-Gly Peptides", {}),
            ("ubiq_mono_ubiquitination", "Site-Specific Mono-Ubiquitination Capture", {}),
            ("ubiq_n_terminal_linear", "N-Terminal Alpha-Amine Ubiquitin Capture", {}),
            ("ubiq_phospho_ub_s65", "PINK1-Mediated Phospho-Ubiquitin (pS65) Pull", {}),
            ("ubiq_acetyl_ub_crosstalk", "Ubiquitin-Acetylation Lysine Crosstalk Pull", {}),
            ("ubiq_low_input_kgg_ip", "Low-Input Magnetic Anti-di-Gly Micro-IP", {}),
        ],
    ),
    (
        "15_xlms_contact_arcs",
        "Structural Mass Spectrometry",
        "signaling-arrows",
        ["proteomics", "XL-MS", "crosslinking", "structural-MS", "protein-complex"],
        ["MS:1002511", "EDAM:topic_0121"],
        [
            ("xlms_circos_heterodimer", "XL-MS Circular Intra/Inter-Subunit Arcs", {"circular": True}),
            ("xlms_linear_domain_arcs", "XL-MS Linear Domain Contact Arc Diagram", {"circular": False}),
            ("xlms_dsso_ms_cleavable", "DSSO MS-Cleavable Sulfoxide Crosslink Map", {"circular": True}),
            ("xlms_dsbu_urea_cleavable", "DSBU Urea-Cleavable Crosslink Contact Map", {"circular": False}),
            ("xlms_bs3_noncleavable", "BS3 NHS-Ester 11.4 A Spacer Crosslink Map", {"circular": True}),
            ("xlms_edc_zero_length", "EDC Zero-Length Carboxyl-Amine Contact Map", {"circular": False}),
            ("xlms_photo_leucine_uv", "Photo-Leucine UV Photo-Crosslink Contact Map", {"circular": True}),
            ("xlms_homodimer_selflink", "Homo-Dimer Self-Crosslink Symmetry Arcs", {"circular": False}),
            ("xlms_trimer_hub_network", "Hetero-Trimer Subunit Interface XL-MS Map", {"circular": True}),
            ("xlms_monolink_looplink", "Crosslink, Loop-Link & Mono-Link Comparison", {"circular": False}),
            ("xlms_qxlms_conform_shift", "Quantitative qXL-MS Conformational Shift", {"circular": True}),
            ("xlms_sasd_distance_rest", "Solvent-Accessible Surface Distance Restraints", {"circular": False}),
            ("xlms_whole_cell_in_situ", "In-Situ Whole-Cell Interactome XL-MS Wheel", {"circular": True}),
            ("xlms_mitochondria_complex", "Mitochondrial Supercomplex XL-MS Topology", {"circular": False}),
            ("xlms_chromatin_nucleosome", "Nucleosome Histone-Tail Inter-Subunit XL-MS", {"circular": True}),
            ("xlms_ribosome_assembly", "Ribosomal Subunit Assembly XL-MS Restraints", {"circular": False}),
            ("xlms_nuclear_pore_scaffold", "Nuclear Pore Scaffold Integrative XL-MS Map", {"circular": True}),
            ("xlms_cryoem_hybrid_dock", "XL-MS Restraint-Guided Cryo-EM Docking Map", {"circular": False}),
            ("xlms_pho_x_imac_enrich", "PhoX IMAC-Enrichable Phosphonate Crosslinks", {"circular": True}),
            ("xlms_cysteine_maleimide", "Bifunctional Maleimide Cys-Cys Crosslink Map", {"circular": False}),
            ("xlms_acidic_dmtmm_links", "DMTMM Acidic-Residue Crosslink Contact Arcs", {"circular": True}),
            ("xlms_antibody_epitope_xl", "Antibody-Antigen Epitope Crosslink Mapping", {"circular": False}),
            ("xlms_chaperone_client", "Chaperone-Client Binding Interface XL-MS", {"circular": True}),
            ("xlms_fdr_validated_links", "1% CSM-FDR Validated Structural Contact Map", {"circular": False}),
            ("xlms_allosteric_interface", "Allosteric Inter-Domain Hinge XL-MS Arcs", {"circular": True}),
        ],
    ),
    (
        "16_hdxms_uptake_curves",
        "Structural Mass Spectrometry",
        "signaling-arrows",
        ["proteomics", "HDX-MS", "hydrogen-deuterium-exchange", "kinetics", "protein-dynamics"],
        ["CHMO:0002821", "EDAM:topic_0121"],
        [
            ("hdx_apo_vs_holo_protect", "HDX-MS Apo vs Ligand-Bound Protection Curve", {"deprotect": False}),
            ("hdx_ex2_unimodal_kinetics", "EX2 Regime Unimodal Deuterium Uptake Curve", {"deprotect": False}),
            ("hdx_ex1_correlated_unfold", "EX1 Correlated Unfolding Uptake Kinetics", {"deprotect": False}),
            ("hdx_allosteric_deprotect", "Allosteric Ligand-Induced Deprotection Curve", {"deprotect": True}),
            ("hdx_antibody_epitope_hdx", "Antibody Epitope Binding Protection Curve", {"deprotect": False}),
            ("hdx_millisecond_quench", "Millisecond Quench-Flow Rapid HDX Kinetics", {"deprotect": False}),
            ("hdx_back_exchange_corr", "Back-Exchange Corrected Maximal Uptake Curve", {"deprotect": False}),
            ("hdx_kinase_activation", "Kinase Activation-Loop Dynamic Deprotection", {"deprotect": True}),
            ("hdx_gpcr_nanodisc_hdx", "GPCR Lipid-Nanodisc Conformational HDX", {"deprotect": False}),
            ("hdx_membrane_detergent", "Membrane-Protein Detergent Micelle HDX Curve", {"deprotect": False}),
            ("hdx_chaperone_folding", "Chaperone-Assisted Protein Folding HDX Curve", {"deprotect": False}),
            ("hdx_phosphorylation_shift", "Phosphorylation-Induced Loop Exposure HDX", {"deprotect": True}),
            ("hdx_disulfide_tcep_quench", "TCEP-Quenched Disulfide-Rich Protein HDX", {"deprotect": False}),
            ("hdx_dna_binding_protect", "Transcription-Factor DNA-Binding Protection", {"deprotect": False}),
            ("hdx_atp_nucleotide_clamp", "ATP-Hydrolysis Nucleotide-Clamp HDX Kinetics", {"deprotect": False}),
            ("hdx_dimer_interface_prot", "Oligomerization Interface Burial HDX Curve", {"deprotect": False}),
            ("hdx_temperature_melt_hdx", "Temperature-Dependent Local Unfolding HDX", {"deprotect": True}),
            ("hdx_biosimilar_hoc_comp", "Biotherapeutic Higher-Order Structure HDX", {"deprotect": False}),
            ("hdx_etd_single_residue", "ETD Single-Residue Resolution HDX Kinetics", {"deprotect": False}),
            ("hdx_idp_fast_exchange", "Intrinsically Disordered Region Fast HDX", {"deprotect": True}),
            ("hdx_amyloid_fibril_core", "Amyloid Fibril Protected Beta-Core HDX", {"deprotect": False}),
            ("hdx_viral_capsid_breath", "Viral Capsid Breathing Dynamics HDX Curve", {"deprotect": False}),
            ("hdx_inhibitor_orthosteric", "Orthosteric Inhibitor Pocket Protection HDX", {"deprotect": False}),
            ("hdx_mutation_destabilize", "Disease-Mutation Local Destabilization HDX", {"deprotect": True}),
            ("hdx_pulse_labeling_fold", "Pulse-Labeling Folding-Intermediate HDX", {"deprotect": False}),
        ],
    ),
    (
        "17_hdxms_protection_heatmap",
        "Structural Mass Spectrometry",
        "signaling-arrows",
        ["proteomics", "HDX-MS", "Woods-plot", "heatmap", "epitope-mapping"],
        ["CHMO:0002821", "EDAM:topic_0121"],
        [
            ("hdx_woods_diff_plot", "HDX-MS Woods Differential Delta-%D Plot", {"woods": True}),
            ("hdx_multi_time_heatmap", "HDX-MS Multi-Timepoint Protection Heatmap", {"woods": False}),
            ("hdx_pepsin_coverage_woods", "Pepsin-Digest Peptide Coverage Woods Plot", {"woods": True}),
            ("hdx_domain_track_heatmap", "Protein Domain Protection Heatmap Matrix", {"woods": False}),
            ("hdx_epitope_footprint_w", "Antibody Epitope Footprint Woods Plot", {"woods": True}),
            ("hdx_paratope_cdr_heatmap", "Antibody CDR Paratope HDX Heatmap Grid", {"woods": False}),
            ("hdx_allosteric_hotspot_w", "Allosteric Hotspot Differential Woods Plot", {"woods": True}),
            ("hdx_time_series_10s_4h", "10s-to-4h Timecourse Exchange Heatmap", {"woods": False}),
            ("hdx_hybrid_significance_w", "Hybrid 98%-CI Significance Woods Bar Plot", {"woods": True}),
            ("hdx_drug_sar_heatmap", "Small-Molecule SAR Binding HDX Heatmap", {"woods": False}),
            ("hdx_transmembrane_woods", "Transmembrane Helix Protection Woods Plot", {"woods": True}),
            ("hdx_glycoprotein_heatmap", "Glycoprotein Peptic Coverage HDX Heatmap", {"woods": False}),
            ("hdx_mutation_panel_woods", "Point-Mutant Conformational Woods Plot", {"woods": True}),
            ("hdx_bimodal_pop_heatmap", "EX1/EX2 Sub-Population Fraction Heatmap", {"woods": False}),
            ("hdx_complex_interface_w", "Protein-Protein Interface Burial Woods Plot", {"woods": True}),
            ("hdx_ph_dependent_heatmap", "pH-Dependent Conformational Switch Heatmap", {"woods": False}),
            ("hdx_nucleotide_state_w", "ATP vs ADP Nucleotide-State Woods Plot", {"woods": True}),
            ("hdx_deuterium_redundancy", "High-Redundancy Overlapping Peptide Heatmap", {"woods": False}),
            ("hdx_nepenthesin_woods", "Nepenthesin-II Acid-Protease Woods Plot", {"woods": True}),
            ("hdx_biosimilar_mirror_hm", "Lot-to-Lot Biosimilar Comparability Heatmap", {"woods": False}),
            ("hdx_calcium_sensor_woods", "Ca2+-Sensor EF-Hand Protection Woods Plot", {"woods": True}),
            ("hdx_chaperonin_cycle_hm", "Chaperonin Catalytic Cycle HDX Heatmap", {"woods": False}),
            ("hdx_cooperativity_woods", "Cooperative Subunit Coupling Woods Plot", {"woods": True}),
            ("hdx_lipid_bilayer_heatmap", "Lipid-Bilayer Insertion Protection Heatmap", {"woods": False}),
            ("hdx_fragment_screen_woods", "Fragment-Based Ligand Screen Woods Plot", {"woods": True}),
        ],
    ),
    (
        "18_native_ms_charge_envelope",
        "Structural Mass Spectrometry",
        "proteins-molecules",
        ["proteomics", "native-MS", "intact-complex", "charge-state", "stoichiometry"],
        ["MS:1000579", "CHMO:0002822"],
        [
            ("native_ms_tetramer_env", "Native MS Intact Homotetramer Charge Envelope", {}),
            ("native_ms_monomer_dimer", "Monomer-Dimer Equilibrium Native MS Spectrum", {}),
            ("native_ms_cid_ejection", "Asymmetric CID Subunit Ejection Native MS", {}),
            ("native_ms_ligand_stoich", "Stepwise Ligand-Binding Stoichiometry Native MS", {}),
            ("native_ms_membrane_micelle", "Detergent-Micelle Released Membrane Complex MS", {}),
            ("native_ms_nanodisc_release", "Lipid-Nanodisc Ejected Membrane Protein MS", {}),
            ("native_ms_chaperonin_14mer", "Mega-Dalton 14-Mer Chaperonin Charge Envelope", {}),
            ("native_ms_lipid_adducts", "Endogenous Bound-Lipid Splitting Native MS", {}),
            ("native_ms_charge_reduced", "TEAA Charge-Reduced High-m/z Native Envelope", {}),
            ("native_ms_gasphase_unfold", "Gas-Phase Unfolding Bimodal Charge Envelope", {}),
            ("native_ms_antibody_glyco", "Intact IgG Antibody Glycoform Native MS", {}),
            ("native_ms_adc_dar_dist", "Antibody-Drug Conjugate DAR Distribution MS", {}),
            ("native_ms_aav_capsid_fill", "Empty vs Full Viral Capsid Native Charge MS", {}),
            ("native_ms_nucleosome_core", "Intact Nucleosome Core Particle Native MS", {}),
            ("native_ms_ribosome_subunit", "Intact Ribosomal Subunit High-m/z Native MS", {}),
            ("native_ms_proteasome_20s", "20S Proteasome Barrel Intact Complex MS", {}),
            ("native_ms_sid_symmetric", "Surface-Induced Dissociation (SID) Subcomplex", {}),
            ("native_ms_metal_cofactor", "Zinc/Iron Cofactor Stoichiometry Native MS", {}),
            ("native_ms_crispr_rnp_comp", "Cas-sgRNA Ribonucleoprotein Intact Native MS", {}),
            ("native_ms_heterohexamer", "Heterohexamer Subunit Assembly Native MS", {}),
            ("native_ms_kd_titration", "Native-MS Solution Dissociation Constant Kd", {}),
            ("native_ms_atpase_rotor", "Rotary ATPase Membrane Subcomplex Native MS", {}),
            ("native_ms_cdms_single_ion", "Charge-Detection Native MS Mega-Dalton Peak", {}),
            ("native_ms_bispecific_pair", "Bispecific Antibody Chain-Pairing Native MS", {}),
            ("native_ms_protac_ternary", "PROTAC Ternary Complex Cooperative Native MS", {}),
        ],
    ),
    (
        "19_topdown_proteoform_frag",
        "Structural Mass Spectrometry",
        "proteins-molecules",
        ["proteomics", "top-down", "proteoform", "ETD", "UVPD"],
        ["MS:1002495", "EDAM:topic_0121"],
        [
            ("topdown_proteoform_map", "Top-Down Intact Proteoform Fragmentation Map", {}),
            ("topdown_histone_ptm_code", "Histone H3/H4 Combinatorial PTM Proteoform", {}),
            ("topdown_etd_backbone_map", "Top-Down ETD Internal Backbone Cleavage Map", {}),
            ("topdown_uvpd_193nm_map", "193 nm UVPD Dense Top-Down Cleavage Map", {}),
            ("topdown_ecd_ftms_map", "ECD Electron-Capture Intact Proteoform Map", {}),
            ("topdown_hcd_terminal_tags", "HCD N/C-Terminal Sequence-Tag Proteoform", {}),
            ("topdown_phospho_isoform", "Cardiac Troponin Phospho-Proteoform Ladder", {}),
            ("topdown_acetylation_map", "Multi-Site Acetylation Proteoform Cleavage", {}),
            ("topdown_middledown_ides", "Middle-Down IdeS Antibody Fab/Fc Proteoform", {}),
            ("topdown_disulfide_loop", "Intact Disulfide-Bridge Loop Cleavage Map", {}),
            ("topdown_splice_isoform", "Alternative-Splicing Proteoform Identification", {}),
            ("topdown_n_term_truncation", "Proteolytic N-Terminal Truncation Proteoform", {}),
            ("topdown_c_term_clipping", "Carboxypeptidase C-Terminal Clipping Ladder", {}),
            ("topdown_methyl_combinat", "Mono/Di/Tri-Methylation Proteoform Map", {}),
            ("topdown_glycosylation_pf", "Intact Glycoproteoform Microheterogeneity", {}),
            ("topdown_lipidation_myrist", "N-Myristoylated Membrane Proteoform Map", {}),
            ("topdown_native_topdown", "Native Top-Down Complex Subunit Fragment", {}),
            ("topdown_capillary_zone", "CZE-MS Separated Intact Proteoform Map", {}),
            ("topdown_oxidation_met", "Methionine-Oxidation Biotherapeutic Proteoform", {}),
            ("topdown_deamidation_iso", "Asparagine Deamidation Isomer Proteoform", {}),
            ("topdown_ubiquitin_chain", "Top-Down Polyubiquitin Linkage Proteoform", {}),
            ("topdown_kras_mutant_pf", "Oncogenic Mutant vs Wild-Type Proteoform", {}),
            ("topdown_single_cell_pf", "Single-Cell Top-Down Intact Proteoform Map", {}),
            ("topdown_s_nitrosylation", "Labile S-Nitrosylation ETD Top-Down Map", {}),
            ("topdown_proforma_annot", "ProForma Standardized Proteoform Fragment Map", {}),
        ],
    ),
    (
        "20_singlecell_proteomics_chip",
        "Single-Cell & Micro-Scale Proteomics",
        "labware-assays",
        ["proteomics", "single-cell", "nano-droplet", "microwell-chip", "piezo-dispensing"],
        ["OBI:0000070", "EDAM:topic_0121"],
        [
            ("scprot_nano_droplet_chip", "Single-Cell Proteomics Nano-Droplet Well Chip", {}),
            ("scprot_hydrophobic_ring", "Hydrophobic-Ring Patterned Glass Nanowell", {}),
            ("scprot_piezo_dispenser", "Nanoliter Piezo-Dispenser Single-Cell Chip", {}),
            ("scprot_oil_evap_barrier", "Hexadecane Oil-Layer Anti-Evaporation Chip", {}),
            ("scprot_facs_sorted_array", "FACS-Sorted Single-Cell Microwell Array", {}),
            ("scprot_carrier_isobaric_well", "Carrier-Channel Multiplexed Single-Cell Chip", {}),
            ("scprot_label_free_dia", "Label-Free Single-Cell DIA Nano-Droplet Chip", {}),
            ("scprot_capillary_pickup", "Nested Capillary Autosampler Droplet Pickup", {}),
            ("scprot_microfluidic_merge", "Microfluidic Droplet-Merge Lysis Reactor", {}),
            ("scprot_lcm_spatial_well", "Laser-Capture Microdissection Spatial Well", {}),
            ("scprot_384_nwell_plate", "Low-Binding 384-Well Single-Cell Prep Plate", {}),
            ("scprot_freeze_thaw_lysis", "Detergent-Free Freeze-Thaw Single-Cell Lysis", {}),
            ("scprot_ddm_surfactant", "DDM Surfactant One-Pot Single-Cell Digestion", {}),
            ("scprot_isobaric_pooling_chip", "On-Chip Isobaric Labeling & Droplet Pooling", {}),
            ("scprot_oocyte_embryo_chip", "Single-Oocyte & Blastomere Proteomics Chip", {}),
            ("scprot_neuron_soma_well", "Single-Neuron Soma Micro-Proteomics Well", {}),
            ("scprot_tcell_activation", "Single T-Cell Activation State Nanowell Chip", {}),
            ("scprot_tumor_heterogen", "Intratumoral Heterogeneity Single-Cell Array", {}),
            ("scprot_acoustic_eject", "Acoustic Drop-Ejection Single-Cell Dispensing", {}),
            ("scprot_solid_phase_tip", "Nanoflow Solid-Phase Single-Cell Trap Chip", {}),
            ("scprot_subcellular_org", "Subcellular Organelle Micro-Droplet Chip", {}),
            ("scprot_phospho_micro_chip", "Micro-Scale Single-Cell Phospho Well Array", {}),
            ("scprot_optical_visual_sort", "Image-Guided Optical Single-Cell Drop Chip", {}),
            ("scprot_picoliter_reactor", "Picoliter Humidified Single-Cell Reactor Chip", {}),
            ("scprot_automated_autosamp", "Direct-LC Interfaced Nano-Droplet Autosampler", {}),
        ],
    ),
]

CATALOG_SPECS.extend([
    (
        "21_lc_nano_gradient_column",
        "Chromatography & Peptide Separation",
        "labware-assays",
        ["proteomics", "nano-LC", "C18-column", "gradient", "chromatogram"],
        ["CHMO:0001004", "MS:1000235"],
        [
            ("lc_nano_c18_capillary", "75 um Packed C18 Nano-LC Capillary Column", {}),
            ("lc_binary_ab_gradient", "Binary Reverse-Phase A/B Gradient Elution", {}),
            ("lc_trap_and_elute_valve", "Trap-and-Elute Precolumn Switching LC", {}),
            ("lc_micropillar_array", "Micropillar-Array Ordered Nano-LC Column", {}),
            ("lc_monolithic_silica", "Monolithic Porous Silica Capillary Column", {}),
            ("lc_hilic_glycopeptide", "HILIC Hydrophilic Glycopeptide Separation", {}),
            ("lc_high_ph_rp_fraction", "High-pH Reversed-Phase Offline Fractionation", {}),
            ("lc_scx_cation_exchange", "Strong Cation-Exchange (SCX) Peptide LC", {}),
            ("lc_short_5min_highspeed", "High-Throughput 5-Minute Rapid Gradient LC", {}),
            ("lc_long_120min_deep", "Deep-Proteome 120-Minute Shallow Gradient", {}),
            ("lc_nonlinear_concave", "Nonlinear Precursor-Uniform Concave Gradient", {}),
            ("lc_dual_column_tandem", "Dual-Column Zero-Dead-Time Tandem Nano-LC", {}),
            ("lc_preformed_gradient", "Preformed Micro-Loop Standardized Gradient", {}),
            ("lc_heated_column_oven", "Thermostatted 50 C Heated Nano-LC Column", {}),
            ("lc_sub2um_core_shell", "Sub-2 um Core-Shell Particle C18 Column", {}),
            ("lc_c4_intact_protein", "Wide-Pore C4 Intact-Protein Reversed-Phase", {}),
            ("lc_sec_native_column", "Native Size-Exclusion Online LC-MS Column", {}),
            ("lc_ic_ion_chromatography", "Anion-Exchange Phosphopeptide Separation LC", {}),
            ("lc_base_peak_bpc_trace", "Base-Peak Chromatogram (BPC) Peptide Profile", {}),
            ("lc_tic_total_ion_trace", "Total Ion Current (TIC) Chromatogram Trace", {}),
            ("lc_xic_extracted_trace", "Extracted Ion Chromatogram (XIC) Quant Peak", {}),
            ("lc_irt_retention_cal", "Indexed Retention-Time (iRT) Standard Peaks", {}),
            ("lc_integrated_emitter", "Pulled-Tip Integrated Emitter Nano-LC Column", {}),
            ("lc_uhplc_1000bar_pump", "Ultra-High-Pressure Binary Nano-LC Gradient", {}),
            ("lc_2d_mudpit_biphasic", "Biphasic SCX-RP 2D Multidimensional Nano-LC", {}),
        ],
    ),
    (
        "22_protease_digestion_workflow",
        "Proteomics Sample Preparation",
        "labware-assays",
        ["proteomics", "protease-digestion", "trypsin", "alkylation", "desalting"],
        ["OBI:0000070", "EDAM:operation_0366"],
        [
            ("prep_trypsin_kr_cleave", "Trypsin Lys/Arg Proteolytic Protein Digestion", {"stage": "digest"}),
            ("prep_c18_tip_desalting", "C18 Pipette-Tip Micro-Disk Peptide Desalting", {"stage": "desalt"}),
            ("prep_lysc_trypsin_tandem", "Sequential Lys-C + Trypsin Complete Digestion", {"stage": "digest"}),
            ("prep_sp3_paramagnetic", "SP3 Paramagnetic Carboxylate Bead Cleanup", {"stage": "desalt"}),
            ("prep_chymotrypsin_arom", "Chymotrypsin Aromatic-Residue Proteolysis", {"stage": "digest"}),
            ("prep_fasp_spin_filter", "FASP Ultrafiltration Spin-Column Digestion", {"stage": "desalt"}),
            ("prep_gluc_aspn_multi", "Glu-C / Asp-N Multi-Protease Deep Coverage", {"stage": "digest"}),
            ("prep_suspension_trap_tip", "Suspension-Trap Porous Quartz Cleanup Tip", {"stage": "desalt"}),
            ("prep_dtt_iaa_alkylation", "DTT Disulfide Reduction & IAA Alkylation", {"stage": "digest"}),
            ("prep_hlb_solid_phase", "Hydrophilic-Lipophilic Balanced SPE Desalt", {"stage": "desalt"}),
            ("prep_tcep_caa_onepot", "One-Pot TCEP Reduction & CAA Alkylation", {"stage": "digest"}),
            ("prep_scx_tip_fraction", "Pipette-Tip Multi-Salt SCX Fractionation", {"stage": "desalt"}),
            ("prep_pepsin_acid_hdx", "Online Immobilized Pepsin Acid-pH Digestion", {"stage": "digest"}),
            ("prep_highph_tip_frac", "High-pH C18 Micro-Tip Stepwise Elution", {"stage": "desalt"}),
            ("prep_arg_c_specific", "Arg-C Specific Arginine Protease Cleavage", {"stage": "digest"}),
            ("prep_graphite_glycan_spe", "Porous Graphitic Carbon Glycan Desalt Tip", {"stage": "desalt"}),
            ("prep_limited_proteolysis", "Limited Proteolysis (LiP-MS) Structural Cut", {"stage": "digest"}),
            ("prep_96well_spe_vacuum", "96-Well Parallel Peptide Desalting Manifold", {"stage": "desalt"}),
            ("prep_onbead_apms_digest", "On-Bead Affinity-Purified Complex Digestion", {"stage": "digest"}),
            ("prep_detergent_removal", "SDS/Surfactant Removal Spin-Column Cleanup", {"stage": "desalt"}),
            ("prep_in_gel_sds_digest", "In-Gel SDS-PAGE Band Tryptic Digestion", {"stage": "digest"}),
            ("prep_acid_precip_pellet", "Acetone/TCA Protein Precipitation & Desalt", {"stage": "desalt"}),
            ("prep_immobilized_enzyme", "Immobilized Trypsin Micro-Reactor Digestion", {"stage": "digest"}),
            ("prep_preloaded_trap_tip", "Pre-Loaded Disposable C18 Trap-Tip Desalt", {"stage": "desalt"}),
            ("prep_elastase_non_spec", "Broad-Specificity Elastase Overlapping Digest", {"stage": "digest"}),
        ],
    ),
    (
        "23_cryoem_holey_grid",
        "Cryo-EM Sample Preparation",
        "labware-assays",
        ["cryo-EM", "EM-grid", "holey-carbon", "gold-grid", "vitreous-ice"],
        ["CHMO:0002413", "OBI:0000070"],
        [
            ("cem_grid_300mesh_cu", "300-Mesh Copper Cryo-EM Support Grid", {"zoom": "mesh"}),
            ("cem_grid_holey_carbon", "Holey Carbon Foil Regular Circular Hole Array", {"zoom": "holes"}),
            ("cem_grid_vitreous_ice", "Vitreous Ice Concave Meniscus Cross-Section", {"zoom": "meniscus"}),
            ("cem_grid_ultrathin_gold", "Ultra-Flat All-Gold Foil Low-Motion EM Grid", {"zoom": "mesh"}),
            ("cem_grid_hex_gold_holes", "Gold Foil Regular Micro-Hole Particle Array", {"zoom": "holes"}),
            ("cem_grid_air_water_int", "Air-Water Interface Particle Orientation Film", {"zoom": "meniscus"}),
            ("cem_grid_200mesh_wide", "200-Mesh Wide-Square Cryo-ET Support Grid", {"zoom": "mesh"}),
            ("cem_grid_r12_13_spacing", "1.2/1.3 um Regular Holey Foil Grid Array", {"zoom": "holes"}),
            ("cem_grid_graphene_oxide", "Graphene-Oxide Monolayer Support Ice Film", {"zoom": "meniscus"}),
            ("cem_grid_400mesh_dense", "400-Mesh High-Stability Copper EM Grid", {"zoom": "mesh"}),
            ("cem_grid_r2_1_wide_hole", "2.0/1.0 um Large-Hole Multi-Shot Foil Array", {"zoom": "holes"}),
            ("cem_grid_thin_20nm_ice", "Ultra-Thin 20 nm Single-Layer Vitreous Ice", {"zoom": "meniscus"}),
            ("cem_grid_finder_index", "Asymmetric Index-Marked Finder Cryo-EM Grid", {"zoom": "mesh"}),
            ("cem_grid_affinity_ni_nta", "Ni-NTA Affinity-Monolayer Holey Foil Grid", {"zoom": "holes"}),
            ("cem_grid_thick_ice_blur", "Thick Vitreous Ice Multiple-Scattering Film", {"zoom": "meniscus"}),
            ("cem_grid_glow_discharged", "Plasma Glow-Discharged Hydrophilic EM Grid", {"zoom": "mesh"}),
            ("cem_grid_multishot_beam", "Beam-Image-Shift Multi-Hole Acquisition Grid", {"zoom": "holes"}),
            ("cem_grid_surfactant_prot", "Fluorinated Surfactant Protective Ice Film", {"zoom": "meniscus"}),
            ("cem_grid_autoclip_ring", "Clipped Cryo-EM Autoloader Cartridge Grid", {"zoom": "mesh"}),
            ("cem_grid_lacey_carbon", "Irregular Lacey-Carbon Open-Aperture Foil", {"zoom": "holes"}),
            ("cem_grid_ice_gradient", "Radial Ice-Thickness Meniscus Gradient", {"zoom": "meniscus"}),
            ("cem_grid_titanium_mesh", "Low-Thermal-Expansion Titanium Cryo Grid", {"zoom": "mesh"}),
            ("cem_grid_amorphous_carbon", "Continuous 2 nm Amorphous-Carbon Support", {"zoom": "holes"}),
            ("cem_grid_beam_damage", "300 keV Electron-Beam Vitreous Ice Transit", {"zoom": "meniscus"}),
            ("cem_grid_square_atlas", "Low-Magnification Cryo-EM Grid-Square Atlas", {"zoom": "mesh"}),
        ],
    ),
    (
        "24_cryoem_plunge_vitrification",
        "Cryo-EM Sample Preparation",
        "labware-assays",
        ["cryo-EM", "plunge-freezing", "vitrification", "liquid-ethane", "blotting"],
        ["CHMO:0002413", "OBI:0000070"],
        [
            ("cem_plunge_dual_blot", "Dual Filter-Paper Blotting & Ethane Plunge", {"blot": True}),
            ("cem_plunge_ethane_ln2", "Liquid Ethane Cryogen Cup Inside LN2 Dewar", {"blot": True}),
            ("cem_plunge_blotfree_spray", "Blot-Free Piezo Micro-Spray Plunge Freezing", {"blot": False}),
            ("cem_plunge_single_back", "Single-Sided Back-Blotting Cell Cryo Plunge", {"blot": True}),
            ("cem_plunge_ethane_prop", "Ethane-Propane Eutectic Cryogen Bath Plunge", {"blot": True}),
            ("cem_plunge_self_wicking", "Self-Wicking Nanowire Grid Spray Vitrification", {"blot": False}),
            ("cem_plunge_humid_chamber", "100% Humidity Climate-Chamber Grid Blotting", {"blot": True}),
            ("cem_plunge_force_adjust", "Calibrated Blot-Force Dual-Arm Vitrification", {"blot": True}),
            ("cem_plunge_time_resolved", "Millisecond Time-Resolved Spray-Mix Plunge", {"blot": False}),
            ("cem_plunge_tweezer_hold", "Reverse-Action Plunge Tweezers & EM Grid", {"blot": True}),
            ("cem_plunge_rapid_104k_s", "Rapid 10^4 K/s Amorphous Ice Vitrification", {"blot": True}),
            ("cem_plunge_picoliter_jet", "Picoliter Inkjet Dispense Cryo-Vitrification", {"blot": False}),
            ("cem_plunge_double_apply", "Double-Application High-Density Grid Blotting", {"blot": True}),
            ("cem_plunge_cold_4c_prep", "4 C Refrigerated Chamber Plunge Vitrification", {"blot": True}),
            ("cem_plunge_microfluidic", "Microfluidic Pin-Transfer Blot-Free Plunge", {"blot": False}),
            ("cem_plunge_manual_gravity", "Gravity-Driven Manual Guillotine Cryo Plunger", {"blot": True}),
            ("cem_plunge_grid_box_xfer", "Post-Plunge Cryo-Grid Storage Transfer", {"blot": True}),
            ("cem_plunge_ultrasonic_mist", "Ultrasonic Nebulizer Mist Plunge Freezing", {"blot": False}),
            ("cem_plunge_adherent_cell", "Adherent Mammalian Cell On-Grid Vitrification", {"blot": True}),
            ("cem_plunge_short_blot_2s", "Short 2-Second Blot Time Fragile Complex", {"blot": True}),
            ("cem_plunge_laser_flash", "Flash-Photolysis Coupled Rapid Cryo Plunge", {"blot": False}),
            ("cem_plunge_vapor_shield", "Frost-Free Cryogen Vapor-Shield Dewar Cup", {"blot": True}),
            ("cem_plunge_membrane_lip", "Liposome Membrane-Protein Gentle Blotting", {"blot": True}),
            ("cem_plunge_acoustic_drop", "Acoustic Micro-Droplet Deposition Plunge", {"blot": False}),
            ("cem_plunge_crystalline_avoid", "Crystalline-Ice Avoidance Rapid Plunge", {"blot": True}),
        ],
    ),
    (
        "25_cryoem_micrograph_picking",
        "Cryo-EM Data Processing",
        "labware-assays",
        ["cryo-EM", "micrograph", "particle-picking", "CTF", "Thon-rings"],
        ["EDAM:operation_3443", "CHMO:0002413"],
        [
            ("cem_pick_circle_fov", "Cryo-EM Micrograph Circular Particle Picking", {"ctf": False}),
            ("cem_pick_box_template", "Template-Matched Boxed Particle Picking FOV", {"ctf": False}),
            ("cem_ctf_thon_rings_2d", "2D FFT Power Spectrum Concentric CTF Thon Rings", {"ctf": True}),
            ("cem_pick_neural_blob", "Neural-Network Automated Particle Picking", {"ctf": False}),
            ("cem_pick_ice_reject", "Ice-Crystal Contaminant Rejection Mask FOV", {"ctf": False}),
            ("cem_ctf_astigmatism_ell", "Astigmatic Elliptical CTF Thon Ring Fit", {"ctf": True}),
            ("cem_pick_carbon_edge", "Carbon-Edge Exclusion Automated Picking", {"ctf": False}),
            ("cem_pick_low_defocus", "Low-Defocus High-Resolution Micrograph Picks", {"ctf": False}),
            ("cem_ctf_high_defocus", "High-Defocus Dense-Oscillation CTF Thon Rings", {"ctf": True}),
            ("cem_pick_filament_start", "Helical Filament Start-End Coordinate Picking", {"ctf": False}),
            ("cem_pick_membrane_vesicle", "Liposome-Embedded Membrane Protein Picking", {"ctf": False}),
            ("cem_ctf_phase_plate", "Volta Phase-Plate Shifted CTF Power Spectrum", {"ctf": True}),
            ("cem_pick_crowd_dense", "High-Density Crowded Micrograph Picking", {"ctf": False}),
            ("cem_pick_sparse_dilute", "Low-Concentration Sparse Particle Micrograph", {"ctf": False}),
            ("cem_ctf_ice_ring_37a", "3.7 A Crystalline-Ice Ring Contaminant FFT", {"ctf": True}),
            ("cem_pick_denoised_view", "Denoised Micrograph Enhanced Contrast Picks", {"ctf": False}),
            ("cem_pick_multi_size", "Multi-Scale Heterogeneous Complex Picking", {"ctf": False}),
            ("cem_ctf_tilted_gradient", "Tilted-Stage Defocus-Gradient CTF Spectrum", {"ctf": True}),
            ("cem_pick_beam_drift_corr", "Motion-Corrected Movie Sum Particle Picks", {"ctf": False}),
            ("cem_pick_dose_weighted", "Dose-Weighted High-SNR Micrograph Picking", {"ctf": False}),
            ("cem_ctf_gold_foil_spots", "Gold-Foil Bragg Spots in 2D FFT Spectrum", {"ctf": True}),
            ("cem_pick_reference_free", "Reference-Free Laplacian-of-Gaussian Picks", {"ctf": False}),
            ("cem_pick_small_50kda", "Sub-100 kDa Low-SNR Small-Protein Picking", {"ctf": False}),
            ("cem_ctf_max_res_fit", "CTF Fit-Resolution Limit 2.4 A Power Ring", {"ctf": True}),
            ("cem_pick_cleaned_subset", "Curated False-Positive-Removed Particle Set", {"ctf": False}),
        ],
    ),
    (
        "26_cryoem_2d_class_averages",
        "Cryo-EM Data Processing",
        "proteins-molecules",
        ["cryo-EM", "2D-class-averages", "single-particle", "projections"],
        ["EDAM:operation_3443", "CHMO:0002413"],
        [
            ("cem_2d_gallery_multiview", "Cryo-EM 2D Class-Average Multi-View Gallery", {}),
            ("cem_2d_top_side_rings", "Top-Down & Side-View Ring-Complex 2D Classes", {}),
            ("cem_2d_secondary_struct", "High-Resolution Secondary-Structure 2D Classes", {}),
            ("cem_2d_ribosome_80s", "Asymmetric 80S Ribosome Multi-Angle 2D Classes", {}),
            ("cem_2d_gpcr_micelle", "GPCR-G-Protein Detergent Micelle 2D Classes", {}),
            ("cem_2d_fab_antibody", "Y-Shaped Fab-Bound Antigen 2D Class Averages", {}),
            ("cem_2d_ion_channel_c4", "Tetrameric C4 Ion-Channel 2D Class Gallery", {}),
            ("cem_2d_proteasome_20s", "20S Proteasome Barrel End/Side 2D Classes", {}),
            ("cem_2d_chaperonin_d7", "Double-Ring D7 Chaperonin 2D Class Averages", {}),
            ("cem_2d_viral_spike_c3", "Trimeric Viral-Spike Ectodomain 2D Classes", {}),
            ("cem_2d_helical_filament", "Helical Fibril Cross-Over 2D Class Averages", {}),
            ("cem_2d_junk_pruning", "2D Classification Junk & Artifact Pruning", {}),
            ("cem_2d_preferred_orient", "Preferred-Orientation Biased 2D Class Set", {}),
            ("cem_2d_flexible_domain", "Flexible-Domain Blurred vs Crisp 2D Classes", {}),
            ("cem_2d_nucleosome_disc", "Nucleosome Core Disc & Edge 2D Class Views", {}),
            ("cem_2d_atp_synthase", "F1Fo ATP-Synthase Stalk & Rotor 2D Classes", {}),
            ("cem_2d_polymerase_rnap", "RNA Polymerase Elongation Complex 2D Classes", {}),
            ("cem_2d_nanodisc_belt", "Lipid-Nanodisc Membrane-Protein 2D Classes", {}),
            ("cem_2d_icosahedral_capsid", "Icosahedral Viral Capsid Circular 2D Classes", {}),
            ("cem_2d_dimer_tetramer", "Oligomeric Equilibrium Mixed 2D Classes", {}),
            ("cem_2d_tilted_collection", "30-Degree Tilted-Stage Missing-View 2D Classes", {}),
            ("cem_2d_alignment_cleanup", "Iterative 2D Alignment Centroid Refinement", {}),
            ("cem_2d_spliceosome_core", "Spliceosome Multi-Lobe 2D Class Averages", {}),
            ("cem_2d_crispr_cas_rnp", "CRISPR Ribonucleoprotein Bilobed 2D Classes", {}),
            ("cem_2d_apoferritin_o", "Octahedral Apoferritin Benchmark 2D Classes", {}),
        ],
    ),
    (
        "27_cryoem_3d_abinitio_recon",
        "Cryo-EM 3D Reconstruction",
        "proteins-molecules",
        ["cryo-EM", "3D-reconstruction", "ab-initio", "density-map", "Euler-angles"],
        ["EDAM:operation_3443", "CHMO:0002413"],
        [
            ("cem_3d_abinitio_euler", "3D Ab-Initio Reconstruction & Euler Sphere", {"masked": False}),
            ("cem_3d_focused_refinement", "Masked Focused Local 3D Density Refinement", {"masked": True}),
            ("cem_3d_c1_asymmetric", "C1 Asymmetric Single-Particle 3D Density Map", {"sym": 3, "masked": False}),
            ("cem_3d_c3_trimer_map", "C3 Trimeric Symmetry 3D Cryo-EM Density Map", {"sym": 3, "masked": True}),
            ("cem_3d_c4_channel_map", "C4 Tetrameric Channel 3D Cryo-EM Density Map", {"sym": 4, "masked": False}),
            ("cem_3d_c6_hexamer_map", "C6 Hexameric Ring 3D Cryo-EM Reconstruction", {"sym": 6, "masked": True}),
            ("cem_3d_d2_tetramer_map", "D2 Dihedral Tetramer 3D Density Isosurface", {"sym": 4, "masked": False}),
            ("cem_3d_multiclass_sort", "3D Heterogeneous Multi-Class Sorting Map", {"sym": 5, "masked": True}),
            ("cem_3d_variability_flex", "3D Variability Continuous Conformer Motion", {"sym": 3, "masked": False}),
            ("cem_3d_atomic_model_fit", "Atomic Ribbon Fitted in 3D Cryo-EM Density", {"sym": 4, "masked": True}),
            ("cem_3d_uniform_angular", "Isotropic Uniform Euler Orientation Coverage", {"sym": 6, "masked": False}),
            ("cem_3d_signal_subtract", "Signal-Subtracted Sub-Domain 3D Refinement", {"sym": 5, "masked": True}),
            ("cem_3d_symmetry_expand", "Symmetry-Expanded Protomer Local 3D Map", {"sym": 6, "masked": False}),
            ("cem_3d_multibody_refine", "Multi-Body Rigid-Domain 3D Density Refine", {"sym": 3, "masked": True}),
            ("cem_3d_sharpened_bfact", "B-Factor Sharpened High-Res Sidechain Map", {"sym": 4, "masked": False}),
            ("cem_3d_local_res_filter", "Local-Resolution Filtered 3D Cryo-EM Map", {"sym": 5, "masked": True}),
            ("cem_3d_membrane_micelle", "Detergent-Micelle Surrounded 3D Density Map", {"sym": 4, "masked": False}),
            ("cem_3d_ctf_per_particle", "Per-Particle Defocus & Beam-Tilt 3D Refine", {"sym": 6, "masked": True}),
            ("cem_3d_ewald_sphere_cor", "Ewald-Sphere Curvature Corrected Large Map", {"sym": 5, "masked": False}),
            ("cem_3d_nonuniform_reg", "Non-Uniform Regularized Membrane-Protein Map", {"sym": 3, "masked": True}),
            ("cem_3d_ligand_pocket_map", "Small-Molecule Ligand-Pocket 3D Cryo-EM Map", {"sym": 4, "masked": False}),
            ("cem_3d_deep_postprocess", "Neural Post-Processed Sharpened 3D Map", {"sym": 5, "masked": True}),
            ("cem_3d_bayesian_polish", "Bayesian Per-Particle Motion-Polished 3D Map", {"sym": 6, "masked": False}),
            ("cem_3d_helical_twist", "Helical Twist-Rise 3D Reconstruction Map", {"sym": 3, "masked": True}),
            ("cem_3d_consensus_gold", "Gold-Standard Half-Map Consensus 3D Density", {"sym": 4, "masked": False}),
        ],
    ),
    (
        "28_cryoem_fsc_resolution_curve",
        "Cryo-EM 3D Reconstruction",
        "signaling-arrows",
        ["cryo-EM", "FSC", "0.143-cutoff", "resolution-curve", "gold-standard"],
        ["EDAM:operation_3443", "CHMO:0002413"],
        [
            ("cem_fsc_0143_gold_std", "Gold-Standard Half-Map FSC 0.143 Curve", {"fsc05": False}),
            ("cem_fsc_atomic_18a", "Atomic-Resolution 1.8 A Steep FSC 0.143 Curve", {"fsc05": True}),
            ("cem_fsc_highres_25a", "High-Resolution 2.5 A Cryo-EM FSC Curve", {"fsc05": False}),
            ("cem_fsc_standard_32a", "Standard 3.2 A Masked vs Unmasked FSC Curve", {"fsc05": True}),
            ("cem_fsc_moderate_40a", "Moderate 4.0 A Cryo-EM FSC 0.143 Curve", {"fsc05": False}),
            ("cem_fsc_map_to_model_05", "Map-to-Model Cross-Validation FSC 0.5 Curve", {"fsc05": True}),
            ("cem_fsc_phase_randomized", "High-Res Noise-Substituted Phase-Random FSC", {"fsc05": False}),
            ("cem_fsc_tight_vs_loose", "Tight-Masked vs Loose-Masked FSC Comparison", {"fsc05": True}),
            ("cem_fsc_overfitting_check", "Overfitting-Free Validated Gold-Standard FSC", {"fsc05": False}),
            ("cem_fsc_directional_3dfsc", "Directional 3DFSC Sphericity Resolution Curve", {"fsc05": True}),
            ("cem_fsc_local_core_res", "Core-Domain Focused Local FSC 0.143 Curve", {"fsc05": False}),
            ("cem_fsc_peripheral_res", "Flexible Peripheral-Domain Lower-Res FSC", {"fsc05": True}),
            ("cem_fsc_after_polishing", "Pre- vs Post-Bayesian Polishing FSC Gain", {"fsc05": False}),
            ("cem_fsc_ctf_refinement", "Higher-Order Aberration CTF-Refined FSC", {"fsc05": True}),
            ("cem_fsc_nyquist_limit", "Super-Resolution Near-Nyquist FSC Dropoff", {"fsc05": False}),
            ("cem_fsc_subtomogram_avg", "In-Situ Subtomogram Average FSC 0.143 Curve", {"fsc05": True}),
            ("cem_fsc_c1_vs_sym", "C1 Asymmetric vs Symmetrized FSC Comparison", {"fsc05": False}),
            ("cem_fsc_tilted_recover", "Tilted-Stage Anisotropy-Corrected FSC Curve", {"fsc05": True}),
            ("cem_fsc_guinier_sharp", "Cryo-EM Guinier B-Factor Resolution Curve", {"fsc05": False}),
            ("cem_fsc_particle_subset", "Particle-Count Convergence FSC 0.143 Curve", {"fsc05": True}),
            ("cem_fsc_helical_map", "Helical Filament Reconstruction FSC Curve", {"fsc05": False}),
            ("cem_fsc_membrane_subtract", "Micelle-Subtracted Membrane-Protein FSC", {"fsc05": True}),
            ("cem_fsc_cryo_200kev", "200 keV Screening-Scope High-Res FSC Curve", {"fsc05": False}),
            ("cem_fsc_cryo_300kev", "300 keV Energy-Filtered Gold-Standard FSC", {"fsc05": True}),
            ("cem_fsc_multibody_res", "Multi-Body Domain-Specific FSC 0.143 Curve", {"fsc05": False}),
        ],
    ),
    (
        "29_cryoet_tilt_series",
        "Cryo-Electron Tomography & Cryo-FIB",
        "labware-assays",
        ["cryo-ET", "tomography", "tilt-series", "missing-wedge", "goniometer"],
        ["CHMO:0002413", "EDAM:operation_3443"],
        [
            ("cet_tilt_dose_symmetric", "Cryo-ET +/-60 Deg Dose-Symmetric Tilt Series", {"fourier": False}),
            ("cet_tilt_goniometer_stage", "Tilting Cryo-Lamella Stage Under Beam", {"fourier": False}),
            ("cet_missing_wedge_fourier", "Reciprocal-Space Missing-Wedge Fourier Bowtie", {"fourier": True}),
            ("cet_tilt_bidirectional", "Bidirectional 0 to +/-60 Deg Tilt Scheme", {"fourier": False}),
            ("cet_tilt_continuous_fast", "Fast Continuous-Tilt Cryo-ET Acquisition", {"fourier": False}),
            ("cet_dual_axis_missing_pyr", "Dual-Axis Orthogonal Missing-Pyramid Fourier", {"fourier": True}),
            ("cet_tilt_3deg_increment", "3-Degree Fine-Increment Cryo-ET Tilt Series", {"fourier": False}),
            ("cet_tilt_2deg_high_res", "2-Degree High-Resolution Cellular Tilt Series", {"fourier": False}),
            ("cet_fourier_central_slice", "Fourier Central-Slice Projection Theorem Fan", {"fourier": True}),
            ("cet_tilt_gold_fiducials", "10 nm Colloidal-Gold Fiducial Tilt Alignment", {"fourier": False}),
            ("cet_tilt_patch_tracking", "Fiducial-Free Patch-Tracking Tilt Alignment", {"fourier": False}),
            ("cet_missing_wedge_60deg", "60-Degree Unsampled Missing-Wedge Cone", {"fourier": True}),
            ("cet_tilt_pace_parallel", "Parallel Multi-Area PACE Cryo-ET Acquisition", {"fourier": False}),
            ("cet_tilt_eucentric_height", "Eucentric-Height Calibrated Tilt Axis Stage", {"fourier": False}),
            ("cet_missing_wedge_70deg", "High-Tilt +/-70 Deg Narrowed Missing Wedge", {"fourier": True}),
            ("cet_tilt_energy_filtered", "Zero-Loss Energy-Filtered Cryo-ET Tilt Series", {"fourier": False}),
            ("cet_tilt_cos_dose_weight", "Cosine-Weighted Thick-Tilt Dose Compensation", {"fourier": False}),
            ("cet_fourier_ctf_3d", "3D Per-Tilt Defocus Gradient Fourier Slice", {"fourier": True}),
            ("cet_tilt_viral_pleomorph", "Pleomorphic Enveloped Virion Tilt Series", {"fourier": False}),
            ("cet_tilt_synapse_vesicle", "Neuronal Synapse Cryo-ET Tilt Acquisition", {"fourier": False}),
            ("cet_missing_wedge_deconv", "IsoNet-Style Missing-Wedge Restored Fourier", {"fourier": True}),
            ("cet_tilt_bacterial_pole", "Intact Bacterial Cell-Envelope Tilt Series", {"fourier": False}),
            ("cet_tilt_cilia_axoneme", "Ciliary Axoneme Microtubule Tilt Series", {"fourier": False}),
            ("cet_fourier_backproject", "Weighted Back-Projection Fourier Fan", {"fourier": True}),
            ("cet_tilt_low_dose_100e", "Low-Dose 100 e-/A^2 Total-Fluence Tilt", {"fourier": False}),
        ],
    ),
    (
        "30_cryoet_subtomogram_avg",
        "Cryo-Electron Tomography & Cryo-FIB",
        "proteins-molecules",
        ["cryo-ET", "subtomogram-averaging", "in-situ", "tomogram", "structural-biology"],
        ["CHMO:0002413", "EDAM:operation_3443"],
        [
            ("sta_cellular_tomo_slab", "In-Situ Cellular Tomogram & Subtomogram Avg", {}),
            ("sta_ribosome_70s_in_situ", "In-Situ Bacterial 70S Ribosome STA Map", {}),
            ("sta_ribosome_80s_er", "ER-Membrane Bound 80S Ribosome STA Map", {}),
            ("sta_nuclear_pore_npc", "Nuclear Pore Complex In-Situ 8-Fold STA", {}),
            ("sta_viral_spike_trimer", "Virion-Surface Glycoprotein Spike STA Map", {}),
            ("sta_proteasome_26s_cell", "Intact Cellular 26S Proteasome STA Map", {}),
            ("sta_atp_synthase_cristae", "Mitochondrial Cristae ATP-Synthase Dimer STA", {}),
            ("sta_microtubule_doublet", "Ciliary Microtubule Doublet Repeat STA Map", {}),
            ("sta_polysome_translation", "Translating Polysome Spiral In-Situ STA", {}),
            ("sta_template_matching_3d", "3D Cross-Correlation Template Matching STA", {}),
            ("sta_subvolume_extraction", "3D Subvolume Cube Extraction & Alignment", {}),
            ("sta_missing_wedge_mask", "Missing-Wedge Compensated Subtomogram Avg", {}),
            ("sta_multi_particle_ref", "Multi-Particle Per-Tilt Trajectory Refine STA", {}),
            ("sta_hiv_gag_lattice", "Immature Retroviral Gag Hexamer Lattice STA", {}),
            ("sta_chloroplast_thylakoid", "Photosystem-II Thylakoid Membrane STA Map", {}),
            ("sta_synaptic_snare_dock", "Docked Synaptic Vesicle Fusion-Machinery STA", {}),
            ("sta_chemotaxis_array", "Bacterial Chemotaxis Receptor Array STA Map", {}),
            ("sta_flagellar_motor_in", "In-Situ Bacterial Flagellar Motor Basal STA", {}),
            ("sta_actin_arp23_branch", "Actin-Arp2/3 Cytoskeletal Branch Junction STA", {}),
            ("sta_coatomer_copi_bud", "COPI Vesicle-Coat Cage In-Situ STA Map", {}),
            ("sta_desmosome_cadherin", "Cell-Junction Desmosome Cadherin STA Map", {}),
            ("sta_s_layer_bacterial", "Crystalline Bacterial S-Layer Lattice STA", {}),
            ("sta_chromatin_nucleosome", "In-Situ Nuclear Chromatin Nucleosome STA", {}),
            ("sta_3d_classification_in", "In-Situ Conformational State 3D STA Sorting", {}),
            ("sta_visual_proteomics", "Cellular Visual Proteomics Annotated Tomogram", {}),
        ],
    ),
    (
        "31_cryofib_lamella_milling",
        "Cryo-Electron Tomography & Cryo-FIB",
        "labware-assays",
        ["cryo-FIB", "lamella", "FIB-SEM", "milling", "cryo-ET"],
        ["CHMO:0002413", "OBI:0000070"],
        [
            ("fib_ga_lamella_milling", "Ga+ Focused Ion Beam Cryo-Lamella Milling", {"dual_beam": True}),
            ("fib_plasma_argon_beam", "Plasma Ar+ Broad-Beam Cryo-FIB Milling", {"dual_beam": False}),
            ("fib_xenon_high_current", "Plasma Xe+ High-Current Tissue Cryo-FIB", {"dual_beam": True}),
            ("fib_thin_150nm_lamella", "Finished 150 nm Electron-Transparent Lamella", {"dual_beam": False}),
            ("fib_gis_pt_protective", "GIS Organometallic Platinum Protective Cap", {"dual_beam": True}),
            ("fib_stress_relief_cuts", "Micro-Expansion Stress-Relief Notch Milling", {"dual_beam": False}),
            ("fib_dual_beam_52deg", "52-Degree Dual-Beam Cryo-FIB/SEM Geometry", {"dual_beam": True}),
            ("fib_rough_trench_mill", "High-Current Rough Trench Pre-Milling Step", {"dual_beam": False}),
            ("fib_fine_polishing_30pa", "Low-Current 30 pA Final Lamella Polishing", {"dual_beam": True}),
            ("fib_waffle_method_slab", "Waffle-Method High-Pressure Frozen Slab FIB", {"dual_beam": False}),
            ("fib_cryo_liftout_needle", "Cryo-Lift-Out Micromanipulator Tissue Lamella", {"dual_beam": True}),
            ("fib_clem_fluorescence", "Cryo-CLEM Fluorescence-Targeted FIB Milling", {"dual_beam": True}),
            ("fib_automated_overnight", "Automated Multi-Site Overnight Cryo-FIB Run", {"dual_beam": False}),
            ("fib_shallow_10deg_angle", "Shallow 10-Degree Grazing Incidence Lamella", {"dual_beam": True}),
            ("fib_sputter_conductive", "Conductive Metal Sputter-Coated Cryo-Lamella", {"dual_beam": False}),
            ("fib_yeast_cell_lamella", "Vitrified Yeast Cell Cross-Section Lamella", {"dual_beam": True}),
            ("fib_mammalian_nucleus", "Mammalian Cell Nuclear-Envelope Cryo-Lamella", {"dual_beam": False}),
            ("fib_neuron_axon_mill", "Primary Neuron Synaptic-Bouton Cryo-Lamella", {"dual_beam": True}),
            ("fib_c_elegans_tissue", "High-Pressure Frozen Worm Tissue Lift-Out", {"dual_beam": False}),
            ("fib_organoid_slice_fib", "Multicellular Organoid Serial Cryo-FIB Slice", {"dual_beam": True}),
            ("fib_curtaining_avoid", "Curtaining-Free Rocking-Stage Cryo-FIB Mill", {"dual_beam": False}),
            ("fib_redeposit_clean", "Sputter-Redeposition Cleaned Cryo-Lamella", {"dual_beam": True}),
            ("fib_micro_ed_crystal", "MicroED Protein-Microcrystal Cryo-FIB Thinning", {"dual_beam": False}),
            ("fib_oxygen_plasma_fib", "Oxygen-Plasma Low-Damage Biological Cryo-FIB", {"dual_beam": True}),
            ("fib_serial_liftout_grid", "Serial Lift-Out Multi-Lamella Receiver Grid", {"dual_beam": False}),
        ],
    ),
    (
        "32_xray_vapor_diffusion",
        "X-Ray Crystallography",
        "labware-assays",
        ["X-ray-crystallography", "vapor-diffusion", "hanging-drop", "sitting-drop", "crystal-growth"],
        ["CHMO:0000156", "OBI:0000070"],
        [
            ("xrd_hanging_drop_well", "Hanging-Drop Vapor-Diffusion Crystal Chamber", {"hanging": True}),
            ("xrd_sitting_drop_bridge", "Sitting-Drop Pedestal Vapor-Diffusion Chamber", {"hanging": False}),
            ("xrd_peg_precipitant", "PEG-3350 Precipitant Hanging-Drop Growth", {"hanging": True}),
            ("xrd_ammonium_sulfate", "Ammonium Sulfate Salting-Out Sitting Drop", {"hanging": False}),
            ("xrd_microseeding_nuclei", "Microseeding Nucleation Hanging-Drop Growth", {"hanging": True}),
            ("xrd_macroseeding_grow", "Macroseeding Enlarged Single-Crystal Drop", {"hanging": False}),
            ("xrd_ligand_soaking_drop", "Small-Molecule Fragment Soaking Crystal Drop", {"hanging": True}),
            ("xrd_co_crystallization", "Protein-Ligand Co-Crystallization Sitting Drop", {"hanging": False}),
            ("xrd_heavy_atom_soak", "Heavy-Atom Derivative MIR Soaking Chamber", {"hanging": True}),
            ("xrd_cryoprotect_glycerol", "Glycerol/PEG Cryo-Protectant Transfer Drop", {"hanging": False}),
            ("xrd_sparse_matrix_screen", "Sparse-Matrix 96-Condition Sitting-Drop Hit", {"hanging": False}),
            ("xrd_grid_ph_optimization", "pH-Gradient Fine-Grid Hanging-Drop Optimize", {"hanging": True}),
            ("xrd_lcp_membrane_drop", "Lipidic Cubic Phase Membrane Crystal Drop", {"hanging": False}),
            ("xrd_bicelle_membrane", "Detergent-Bicelle Membrane-Protein Hang Drop", {"hanging": True}),
            ("xrd_additive_screen_drop", "Additive-Screen Improved Morphology Drop", {"hanging": False}),
            ("xrd_high_osmolarity_eq", "Osmolarity Vapor-Equilibration Drop Shrink", {"hanging": True}),
            ("xrd_slow_vapor_oil", "Oil-Barrier Slow-Equilibration Sitting Drop", {"hanging": False}),
            ("xrd_20c_ambient_growth", "20 C Constant-Temp Hanging-Drop Crystal", {"hanging": True}),
            ("xrd_4c_cold_room_drop", "4 C Cold-Room Sitting-Drop Crystallization", {"hanging": False}),
            ("xrd_selenomet_crystal", "Selenomethionine-Labeled SAD Crystal Drop", {"hanging": True}),
            ("xrd_anaerobic_glovebox", "Anaerobic Metalloprotein Sitting-Drop Well", {"hanging": False}),
            ("xrd_nucleic_acid_complex", "Protein-DNA Complex Hanging-Drop Crystal", {"hanging": True}),
            ("xrd_fab_chaperone_cryst", "Fab-Chaperone Assisted Sitting-Drop Crystal", {"hanging": False}),
            ("xrd_microcrystal_slurry", "Batch Microcrystal Slurry Hanging-Drop Prep", {"hanging": True}),
            ("xrd_reverse_vapor_salt", "Reverse-Salting Sitting-Drop Equilibration", {"hanging": False}),
        ],
    ),
    (
        "33_xray_crystal_harvest_loop",
        "X-Ray Crystallography",
        "labware-assays",
        ["X-ray-crystallography", "cryo-loop", "crystal-mounting", "cryo-stream"],
        ["CHMO:0000156", "OBI:0000070"],
        [
            ("xloop_orthorhombic_cryo", "Orthorhombic Protein Crystal in Nylon Cryo-Loop", {}),
            ("xloop_hexagonal_rod", "Hexagonal Prism Crystal on Goniometer Loop", {}),
            ("xloop_tetragonal_bipyram", "Tetragonal Bipyramid Crystal Cryo-Loop Mount", {}),
            ("xloop_monoclinic_plate", "Monoclinic Plate Crystal in Cryo-Stream Loop", {}),
            ("xloop_needle_cluster", "Acicular Needle-Habit Crystal Cryo-Loop Mount", {}),
            ("xloop_octahedral_cubic", "Cubic Octahedral Crystal in Nylon Cryo-Loop", {}),
            ("xloop_100k_ln2_stream", "100 K Laminar LN2 Cryo-Stream Crystal Cooling", {}),
            ("xloop_magnetic_goniopins", "Magnetic Goniometer Pin & Nylon Loop Mount", {}),
            ("xloop_micromesh_multi", "Micro-Mesh Multi-Crystal Harvesting Mount", {}),
            ("xloop_litho_polymer_loop", "Lithographic Low-Background Polymer Mount", {}),
            ("xloop_cryo_film_thin", "Minimal-Liquid Thin-Film Low-Scatter Mount", {}),
            ("xloop_room_temp_sleeve", "Room-Temperature Humidity-Sleeve Loop Mount", {}),
            ("xloop_flash_plunge_ln2", "Flash-Cooled Vitrified-Solvent Crystal Loop", {}),
            ("xloop_annealing_cycle", "Cryo-Annealing Mosaicity-Reduction Cycle", {}),
            ("xloop_heavy_iodide_quick", "Quick-Soaked Halide-Phasing Crystal Loop", {}),
            ("xloop_fragment_cocktail", "Fragment-Soaked High-Throughput Cryo-Loop", {}),
            ("xloop_puck_unipuck_pin", "Robotic Sample-Changer Puck Crystal Pin", {}),
            ("xloop_uv_tryptophan_chk", "UV-Fluorescence Protein-vs-Salt Crystal Check", {}),
            ("xloop_polarized_birefr", "Cross-Polarized Birefringent Crystal Loop", {}),
            ("xloop_dehydration_air", "Controlled Humidity-Dehydrated Crystal Loop", {}),
            ("xloop_lcp_opaque_loop", "Opaque Lipidic-Cubic-Phase Mesophase Loop", {}),
            ("xloop_acoustic_xfel_mesh", "Fixed-Target Acoustic-Drop XFEL Crystal Mesh", {}),
            ("xloop_membrane_detergent", "Detergent-Solubilized Membrane Crystal Loop", {}),
            ("xloop_microed_grid_loop", "Microcrystal Transfer for MicroED Diffraction", {}),
            ("xloop_dual_crystal_pin", "Paired Reference-Crystal Goniometer Loop", {}),
        ],
    ),
    (
        "34_synchrotron_diffraction_pattern",
        "X-Ray Crystallography",
        "labware-assays",
        ["X-ray-crystallography", "synchrotron", "diffraction-pattern", "Bragg-spots", "goniometer"],
        ["CHMO:0000156", "EDAM:data_3805"],
        [
            ("diff_bragg_spot_lattice", "Synchrotron 2D Detector Bragg Diffraction Spots", {}),
            ("diff_high_res_12a_shell", "Atomic 1.2 A High-Resolution Bragg Pattern", {}),
            ("diff_moderate_25a_shell", "2.5 A Macromolecular Bragg Diffraction Image", {}),
            ("diff_anisotropic_ellipse", "Anisotropic Elliptical Diffraction Cutoff Map", {}),
            ("diff_beamstop_shadow", "Central Beamstop Shadow & Resolution Shells", {}),
            ("diff_sad_anomalous_pair", "Se-Met SAD Friedel Anomalous Pair Spots", {}),
            ("diff_mad_multi_wavelength", "Multi-Wavelength MAD Synchrotron Diffraction", {}),
            ("diff_sulfur_sad_native", "Long-Wavelength Native Sulfur-SAD Pattern", {}),
            ("diff_molecular_replace", "Molecular-Replacement Indexed Bragg Lattice", {}),
            ("diff_twin_split_lattice", "Merohedral/Split-Lattice Twinned Diffraction", {}),
            ("diff_high_mosaicity_arc", "High-Mosaicity Arc-Smeared Bragg Reflections", {}),
            ("diff_ice_ring_artifact", "Polycrystalline Ice-Ring Diffraction Artifact", {}),
            ("diff_serial_xfel_still", "Serial Femtosecond XFEL Still Snapshot Pattern", {}),
            ("diff_laue_polychromatic", "Time-Resolved Polychromatic Laue Diffraction", {}),
            ("diff_microed_electron", "MicroED Continuous-Rotation Electron Pattern", {}),
            ("diff_room_temp_serial", "Room-Temperature Serial Synchrotron Pattern", {}),
            ("diff_radiation_decay", "Radiation-Damage High-Res Shell Decay Pattern", {}),
            ("diff_helical_line_scan", "Helical Vector-Scan Low-Dose Crystal Pattern", {}),
            ("diff_diffuse_scattering", "Correlated-Motion Diffuse Scattering Halo", {}),
            ("diff_large_unit_cell", "Large Unit-Cell Tightly-Spaced Virus Lattice", {}),
            ("diff_pixel_array_gaps", "Hybrid Pixel-Array Modular Detector Pattern", {}),
            ("diff_kappa_goniometer", "Kappa-Goniometer Reoriented Reciprocal Lattice", {}),
            ("diff_high_completeness", "360-Degree High-Multiplicity Complete Lattice", {}),
            ("diff_fragment_bind_shift", "Ligand-Bound Unit-Cell Isomorphous Pattern", {}),
            ("diff_small_angle_beam", "Micro-Focus Synchrotron Beam Diffraction Map", {}),
        ],
    ),
    (
        "35_xray_electron_density_map",
        "X-Ray Crystallography",
        "proteins-molecules",
        ["X-ray-crystallography", "electron-density", "2Fo-Fc", "Fo-Fc", "model-building"],
        ["CHMO:0000156", "EDAM:data_1710"],
        [
            ("edens_2fofc_aromatic_ring", "2Fo-Fc Electron Density Mesh Around Aromatic Ring", {}),
            ("edens_fofc_ligand_omit", "Positive Fo-Fc Polder Omit Map for Bound Ligand", {}),
            ("edens_active_site_metal", "Catalytic Metal-Ion Coordination Density Map", {}),
            ("edens_ordered_water_hbond", "Ordered Active-Site Water H-Bond Density", {}),
            ("edens_disulfide_cys_bond", "Cysteine Disulfide-Bridge 2Fo-Fc Density Map", {}),
            ("edens_alternate_conformer", "Dual Alternate-Conformer Sidechain Density", {}),
            ("edens_covalent_inhibitor", "Covalent Warhead Adduct Continuous Density", {}),
            ("edens_atp_mg_triphosphate", "ATP-Mg2+ Triphosphate Active-Site Density", {}),
            ("edens_heme_porphyrin_fe", "Heme Porphyrin & Axial Histidine Density Map", {}),
            ("edens_glycan_asn_link", "N-Linked Glycan Core Density Extension Map", {}),
            ("edens_phosphoserine_site", "Phosphorylated Serine Tetrahedral Density", {}),
            ("edens_proline_cis_peptide", "Cis-Proline Peptide-Bond Unambiguous Density", {}),
            ("edens_anomalous_se_peak", "Anomalous Selenium-Met SAD Fourier Peak", {}),
            ("edens_high_res_10a_atom", "Sub-Angstrom Individual-Atom 2Fo-Fc Peaks", {}),
            ("edens_low_res_35a_tube", "3.5 A Low-Resolution Tubular Backbone Density", {}),
            ("edens_negative_fofc_clash", "Negative Fo-Fc Difference Peak Model Error", {}),
            ("edens_radiation_decarb", "Asp/Glu Radiation-Induced Decarboxylation Map", {}),
            ("edens_time_resolved_diff", "Time-Resolved Pump-Probe Difference Density", {}),
            ("edens_fragment_cocktail", "Fragment-Hit Event-Map PanDDA Density Peak", {}),
            ("edens_allosteric_lipid", "Bound Allosteric Phospholipid Tail Density", {}),
            ("edens_cofactor_nad_flavin", "NAD+/FAD Dinucleotide Cofactor Density Map", {}),
            ("edens_dna_basepair_stack", "Protein-Bound DNA Base-Pair Stack Density", {}),
            ("edens_zinc_finger_cys4", "Zinc-Finger Tetrahedral Cys4 Density Map", {}),
            ("edens_salt_bridge_arg_asp", "Electrostatic Arg-Asp Salt-Bridge Density", {}),
            ("edens_neutron_hydrogen", "Neutron-Diffraction Deuterium Nuclear Density", {}),
        ],
    ),
    (
        "36_saxs_guinier_kratky_curves",
        "Solution Scattering & Structural Biophysics",
        "signaling-arrows",
        ["SAXS", "Kratky-plot", "Guinier-fit", "P(r)", "radius-of-gyration"],
        ["CHMO:0000204", "EDAM:topic_1317"],
        [
            ("saxs_kratky_globular_bell", "SAXS Dimensionless Kratky Globular Bell Curve", {"plot_type": "kratky"}),
            ("saxs_guinier_linear_rg", "SAXS Guinier ln I(q) vs q^2 Linear Rg Fit", {"plot_type": "guinier"}),
            ("saxs_pr_pair_distance", "SAXS Pair-Distance Distribution P(r) & Dmax", {"plot_type": "pr"}),
            ("saxs_kratky_idp_plateau", "Intrinsically Disordered Protein Kratky Curve", {"plot_type": "kratky"}),
            ("saxs_guinier_agg_upturn", "Aggregation-Check Low-q Guinier Upturn Fit", {"plot_type": "guinier"}),
            ("saxs_pr_bimodal_dumbbell", "Multi-Domain Dumbbell Bimodal P(r) Envelope", {"plot_type": "pr"}),
            ("saxs_kratky_multidomain", "Flexible Multi-Domain Shifted Kratky Peak", {"plot_type": "kratky"}),
            ("saxs_guinier_repulsion", "Inter-Particle Repulsion Low-q Guinier Roll", {"plot_type": "guinier"}),
            ("saxs_pr_elongated_rod", "Elongated Rod-Like Skewed P(r) Distribution", {"plot_type": "pr"}),
            ("saxs_kratky_unfolding", "Denaturant-Induced Unfolding Kratky Shift", {"plot_type": "kratky"}),
            ("saxs_guinier_qrg_13_cut", "Valid q*Rg <= 1.3 Guinier Range Cutoff Fit", {"plot_type": "guinier"}),
            ("saxs_pr_hollow_shell", "Hollow Capsid/Ferritin Symmetric P(r) Curve", {"plot_type": "pr"}),
            ("saxs_kratky_ligand_comp", "Ligand-Induced Compaction Kratky Bell Shift", {"plot_type": "kratky"}),
            ("saxs_guinier_sec_saxs", "SEC-SAXS Monodisperse Linear Guinier Fit", {"plot_type": "guinier"}),
            ("saxs_pr_abinitio_beads", "Ab-Initio Dummy-Atom Bead Model & P(r) Fit", {"plot_type": "pr"}),
            ("saxs_kratky_rna_folding", "Mg2+-Induced Riboswitch Folding Kratky Plot", {"plot_type": "kratky"}),
            ("saxs_guinier_i0_mw", "Forward-Scattering I(0) Molecular-Weight Fit", {"plot_type": "guinier"}),
            ("saxs_pr_antibody_yshape", "IgG Antibody Three-Lobe P(r) Shoulder Curve", {"plot_type": "pr"}),
            ("saxs_kratky_nanodisc", "Membrane-Protein Lipid Nanodisc Kratky Plot", {"plot_type": "kratky"}),
            ("saxs_guinier_high_conc", "Concentration-Series Extrapolated Guinier", {"plot_type": "guinier"}),
            ("saxs_pr_oligomer_dimer", "Monomer-to-Dimer Dmax Expansion P(r) Curve", {"plot_type": "pr"}),
            ("saxs_kratky_partially_dis", "Partially Disordered Tail Broadened Kratky", {"plot_type": "kratky"}),
            ("saxs_guinier_sans_match", "Contrast-Matched SANS Linear Guinier Plot", {"plot_type": "guinier"}),
            ("saxs_pr_ensemble_eom", "Conformational-Ensemble Averaged P(r) Curve", {"plot_type": "pr"}),
            ("saxs_kratky_time_resolved", "Time-Resolved Stopped-Flow SAXS Kratky Shift", {"plot_type": "kratky"}),
        ],
    ),
    (
        "37_spr_sensorgram_kinetics",
        "Label-Free Binding Kinetics (SPR & BLI)",
        "labware-assays",
        ["SPR", "surface-plasmon-resonance", "sensorgram", "kinetics", "Kd"],
        ["CHMO:0000592", "OBI:0000070"],
        [
            ("spr_multicycle_titration", "SPR Multi-Cycle 5-Conc Kinetic Sensorgram", {"mode": "multi"}),
            ("spr_single_cycle_kinetics", "SPR Single-Cycle Stepwise Binding Kinetics", {"mode": "multi"}),
            ("spr_kretschmann_gold_chip", "SPR Kretschmann Prism & Gold Sensor Chip", {"mode": "chip"}),
            ("spr_fast_on_fast_off", "Fast-On / Fast-Off Steady-State Boxcar SPR", {"mode": "multi"}),
            ("spr_slow_off_tight_kd", "Picomolar Slow-Off Tight-Binding Sensorgram", {"mode": "multi"}),
            ("spr_dextran_immobilize", "Carboxymethyl-Dextran Amine-Coupled SPR Chip", {"mode": "chip"}),
            ("spr_1to1_langmuir_fit", "1:1 Langmuir Global Kinetic Fit Sensorgram", {"mode": "multi"}),
            ("spr_bivalent_avidity", "Bivalent Antibody Avidity Biphasic Dissoc", {"mode": "multi"}),
            ("spr_streptavidin_capture", "Streptavidin-Biotin Capture Gold SPR Chip", {"mode": "chip"}),
            ("spr_small_mol_fragment", "Low-RU Small-Molecule Fragment SPR Screen", {"mode": "multi"}),
            ("spr_mass_transport_lim", "Mass-Transport-Limited Linear Assoc SPR", {"mode": "multi"}),
            ("spr_his_tag_ni_nta_chip", "His-Tag Ni-NTA Reversible Capture SPR Chip", {"mode": "chip"}),
            ("spr_conformational_2state", "Two-State Induced-Fit Conformational SPR", {"mode": "multi"}),
            ("spr_competitive_inhibit", "Competitive Inhibitor Displacement SPR Trace", {"mode": "multi"}),
            ("spr_lipid_bilayer_l1", "Supported Lipid-Bilayer Membrane SPR Chip", {"mode": "chip"}),
            ("spr_ternary_protac_coop", "PROTAC Ternary-Complex Cooperative SPR", {"mode": "multi"}),
            ("spr_regeneration_pulse", "Acid-Regeneration Baseline-Return SPR Cycle", {"mode": "multi"}),
            ("spr_evanescent_wave_optics", "SPR Evanescent-Field Refractive-Index Shift", {"mode": "chip"}),
            ("spr_reference_subtract", "Double-Referenced Buffer-Subtracted SPR", {"mode": "multi"}),
            ("spr_fc_receptor_igg", "IgG Fc-Receptor Kinetic Affinity Sensorgram", {"mode": "multi"}),
            ("spr_protein_a_capture", "Protein-A Oriented Antibody Capture SPR Chip", {"mode": "chip"}),
            ("spr_temperature_vant_hoff", "Multi-Temperature Van 't Hoff SPR Kinetics", {"mode": "multi"}),
            ("spr_covalent_irreversible", "Covalent Irreversible Zero-Off-Rate SPR", {"mode": "multi"}),
            ("spr_microfluidic_flowcell", "Multi-Channel Microfluidic SPR Flow Cell", {"mode": "chip"}),
            ("spr_kinetics_isoaffinity", "Matched-Kd Fast vs Slow Kinetic Sensorgram", {"mode": "multi"}),
        ],
    ),
    (
        "38_bli_optical_interferometry",
        "Label-Free Binding Kinetics (SPR & BLI)",
        "labware-assays",
        ["BLI", "bio-layer-interferometry", "biosensor", "sensorgram", "kinetics"],
        ["CHMO:0000592", "OBI:0000070"],
        [
            ("bli_fiber_dip_sensorgram", "BLI Fiber-Optic Dip-and-Read Sensorgram", {}),
            ("bli_4step_load_assoc", "BLI Baseline-Load-Assoc-Dissoc 4-Step Trace", {}),
            ("bli_streptavidin_tip", "Streptavidin Biosensor Tip Biotinylated Assay", {}),
            ("bli_protein_a_igg_titer", "Protein-A Biosensor Antibody Quantitation BLI", {}),
            ("bli_ni_nta_his_capture", "Ni-NTA His-Tagged Protein Capture BLI Trace", {}),
            ("bli_epitope_binning_tand", "Tandem Antibody Epitope-Binning BLI Trace", {}),
            ("bli_epitope_sandwich", "Classical Sandwich Epitope-Binning BLI Assay", {}),
            ("bli_white_light_delta_lam", "White-Light Interference Delta-Lambda Shift", {}),
            ("bli_anti_human_fc_tip", "Anti-Human Fc Capture Biosensor Kinetics", {}),
            ("bli_amine_reactive_covalent", "Amine-Reactive Covalent Biosensor BLI Assay", {}),
            ("bli_small_mol_high_sens", "High-Sensitivity Small-Molecule BLI Trace", {}),
            ("bli_virus_like_particle", "Intact Virion/VLP Multivalent Avidity BLI", {}),
            ("bli_crude_supernatant", "Fluidics-Free Crude-Supernatant BLI Screen", {}),
            ("bli_nanobody_affinity", "Single-Domain Nanobody Rapid Kinetics BLI", {}),
            ("bli_lipid_vesicle_bind", "Liposome Membrane-Binding Biosensor BLI", {}),
            ("bli_glycan_lectin_assay", "Lectin-Glycoprotein Fast-Off Kinetics BLI", {}),
            ("bli_dna_aptamer_capture", "Biotin-DNA Aptamer Protein Binding BLI", {}),
            ("bli_bispecific_dual_bind", "Bispecific Sequential Dual-Target BLI Trace", {}),
            ("bli_regeneration_acid", "Multi-Cycle Acid-Regenerated Biosensor BLI", {}),
            ("bli_reference_sensor_sub", "Parallel Reference-Sensor Subtracted BLI", {}),
            ("bli_ph_dependent_fcrn", "pH-6.0 vs pH-7.4 FcRn Recycling BLI Kinetics", {}),
            ("bli_allosteric_ternary", "Allosteric Ternary-Complex Stabilized BLI", {}),
            ("bli_shake_speed_1000rpm", "1000-rpm Orbital-Shaking Mass-Transfer BLI", {}),
            ("bli_crispr_cas_dna_bind", "CRISPR-Cas Target-DNA Association BLI", {}),
            ("bli_car_t_antigen_kd", "CAR-T scFv Tumor-Antigen Kinetic BLI Assay", {}),
        ],
    ),
    (
        "39_itc_binding_thermogram",
        "Calorimetry & Solution Thermodynamics",
        "labware-assays",
        ["ITC", "calorimetry", "thermogram", "enthalpy", "binding-isotherm"],
        ["CHMO:0000695", "OBI:0000070"],
        [
            ("itc_exothermic_isotherm", "ITC Exothermic Binding Thermogram & Isotherm", {"endo": False}),
            ("itc_high_c_tight_step", "High-c Steep Tight-Binding Exothermic ITC", {"endo": False}),
            ("itc_endothermic_entropy", "ITC Endothermic Entropy-Driven Thermogram", {"endo": True}),
            ("itc_low_c_weak_hyperbol", "Low-c Hyperbolic Weak-Affinity Binding ITC", {"endo": False}),
            ("itc_stoichiometry_n1", "1:1 Molar-Ratio (N=1) Sigmoidal ITC Isotherm", {"endo": False}),
            ("itc_endothermic_hydrophob", "Hydrophobic-Effect Endothermic Upward ITC", {"endo": True}),
            ("itc_stoichiometry_n2", "2:1 Two-Ligand Stoichiometry (N=2) ITC Curve", {"endo": False}),
            ("itc_competitive_displace", "Competitive Displacement High-Affinity ITC", {"endo": False}),
            ("itc_endothermic_desolvat", "Water-Release Desolvation Endothermic ITC", {"endo": True}),
            ("itc_reverse_titration", "Reverse Protein-into-Ligand Titration ITC", {"endo": False}),
            ("itc_fragment_screening", "Millimolar Fragment-Hit Low-c Exothermic ITC", {"endo": False}),
            ("itc_endothermic_ca2_bind", "Ca2+ Chelation Endothermic Binding ITC", {"endo": True}),
            ("itc_two_site_sequential", "Two-Site Sequential Cooperative ITC Isotherm", {"endo": False}),
            ("itc_heat_capacity_dcp", "Multi-Temperature Delta-Cp Exothermic ITC", {"endo": False}),
            ("itc_endothermic_dimer_dis", "Oligomer Dilution-Dissociation Endothermic ITC", {"endo": True}),
            ("itc_proton_linkage_buf", "Buffer-Ionization Proton-Linkage Delta-H ITC", {"endo": False}),
            ("itc_enzyme_kinetics_km", "Single-Injection Enzyme-Kinetics Thermal ITC", {"endo": False}),
            ("itc_endothermic_idp_fold", "Disordered-Domain Coupled Folding Endo ITC", {"endo": True}),
            ("itc_antibody_antigen_itc", "Antibody-Antigen Enthalpy-Driven ITC Curve", {"endo": False}),
            ("itc_protac_cooperativity", "Binary vs Ternary PROTAC Cooperative ITC", {"endo": False}),
            ("itc_endothermic_lipid_ins", "Peptide-Liposome Insertion Endothermic ITC", {"endo": True}),
            ("itc_dna_intercalator", "DNA Minor-Groove Binder Exothermic ITC", {"endo": False}),
            ("itc_metal_zinc_chelate", "Active-Site Zn2+ Coordination Exothermic ITC", {"endo": False}),
            ("itc_endothermic_salt_rel", "Counterion-Release DNA-Protein Endo ITC", {"endo": True}),
            ("itc_blank_dilution_sub", "Buffer-Dilution Blank-Subtracted Clean ITC", {"endo": False}),
        ],
    ),
    (
        "40_sec_mals_dls_biophysics",
        "Solution Biophysics & Quality Control",
        "signaling-arrows",
        ["SEC-MALS", "label-free-DSF", "DLS", "circular-dichroism", "biophysics"],
        ["CHMO:0000210", "OBI:0000070"],
        [
            ("bioph_secmals_monomer_dim", "SEC-MALS UV + Molar-Mass Plateau Chromatogram", {"assay": "secmals"}),
            ("bioph_intrinsic_dsf_tm_melt", "Intrinsic-Fluorescence 350/330 nm DSF Unfolding & Tm", {"assay": "dsf"}),
            ("bioph_dls_autocorrelation", "DLS Autocorrelation g2(tau) & Rh Histogram", {"assay": "dls"}),
            ("bioph_cd_alpha_helix", "Far-UV CD Alpha-Helix 208/222 nm Spectrum", {"assay": "cd"}),
            ("bioph_secmals_aggregate", "SEC-MALS High-MW Void-Aggregate Mass Spike", {"assay": "secmals"}),
            ("bioph_intrinsic_dsf_ligand", "Ligand-Induced Delta-Tm Thermal Shift Melt", {"assay": "dsf"}),
            ("bioph_dls_polydispersity", "DLS Polydisperse Aggregate Sizing Profile", {"assay": "dls"}),
            ("bioph_cd_beta_sheet_218", "Far-UV CD Beta-Sheet 218 nm Minimum Spectrum", {"assay": "cd"}),
            ("bioph_secmals_glycoprotein", "SEC-MALS Protein-Conjugate Glycan Mass Split", {"assay": "secmals"}),
            ("bioph_intrinsic_dsf_twodom", "Two-Domain Sequential Unfolding Tm1/Tm2 Melt", {"assay": "dsf"}),
            ("bioph_dls_thermal_ramp", "DLS Tagg Onset-of-Aggregation Size Ramp", {"assay": "dls"}),
            ("bioph_cd_random_coil", "Far-UV CD Intrinsically Disordered Spectrum", {"assay": "cd"}),
            ("bioph_secmals_membrane", "SEC-MALS Membrane-Protein Detergent Conjugate", {"assay": "secmals"}),
            ("bioph_dsf_fluor_dye", "Fluorescent-Dye Differential Scanning Fluorimetry", {"assay": "dsf"}),
            ("bioph_dls_lnp_nanopart", "Lipid-Nanoparticle Monodisperse DLS Sizing", {"assay": "dls"}),
            ("bioph_cd_thermal_unfold", "222 nm CD Thermal Denaturation Curve", {"assay": "cd"}),
            ("bioph_secmals_antibody", "Intact Monomeric IgG SEC-MALS QC Plateau", {"assay": "secmals"}),
            ("bioph_mst_thermophoresis", "Microscale Thermophoresis Ligand Binding Melt", {"assay": "dsf"}),
            ("bioph_auc_sedimentation", "Analytical Ultracentrifugation c(s) Velocity", {"assay": "dls"}),
            ("bioph_cd_near_uv_tertiary", "Near-UV CD Aromatic Tertiary-Structure Trace", {"assay": "cd"}),
            ("bioph_secmals_complex_1to1", "Protein-Protein 1:1 Complex SEC-MALS Mass", {"assay": "secmals"}),
            ("bioph_intrinsic_dsf_buffer", "Buffer-Formulation Stability Screen Label-Free DSF", {"assay": "dsf"}),
            ("bioph_dls_viral_capsid", "Viral Capsid Uniform Hydrodynamic Radius DLS", {"assay": "dls"}),
            ("bioph_cd_coiled_coil", "Coiled-Coil 222/208 Ratio Far-UV CD Spectrum", {"assay": "cd"}),
            ("bioph_secmals_aav_empty", "Viral Vector Empty-vs-Full SEC-MALS Ratio", {"assay": "secmals"}),
        ],
    ),
])


# ===========================================================================
# STRICT VALIDATION, COLORLESS UNIQUENESS & ZSTD WRITER
# ===========================================================================

def _check_extra_trademarks(iid: str, title: str, collection: str, tags: Sequence[str], svg: str) -> str | None:
    tm = ingest_common.check_trademark(iid, title, "FigSmith Editorial")
    if tm:
        return f"ingest_common:{tm}"
    for tag in tags:
        tm_t = ingest_common.check_trademark(iid, tag, "FigSmith Editorial")
        if tm_t:
            return f"ingest_common_tag:{tm_t}"
    blob = " ".join([iid, title, collection, *tags])
    blob_l = blob.lower()
    for term in EXTRA_TRADEMARK_DENYLIST:
        if term in blob_l:
            return f"extra:{term}"
    m_w = EXTRA_WORD_TRADEMARK_RE.search(blob)
    if m_w:
        return f"extra_word:{m_w.group(0)}"
    # Also scan SVG comment text
    for cmt in kit.COMMENT_RE.findall(svg):
        cl = cmt.lower()
        for term in EXTRA_TRADEMARK_DENYLIST:
            if term in cl:
                return f"svg_comment:{term}"
        m_c = EXTRA_WORD_TRADEMARK_RE.search(cmt)
        if m_c:
            return f"svg_comment_word:{m_c.group(0)}"
    return None


def _measure_prims_and_bounds(svg: str) -> Tuple[int, float, float, float, float]:
    root = ET.fromstring(svg)
    prims = 0
    min_x, min_y, max_x, max_y = 999.0, 999.0, -999.0, -999.0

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
        tag = kit.local_name(el.tag)
        if tag not in kit.PRIMITIVE_TAGS:
            continue
        prims += 1
        a = el.attrib
        if tag == "circle":
            cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
            upd(cx - r, cy - r)
            upd(cx + r, cy + r)
        elif tag == "ellipse":
            cx, cy, rx, ry = float(a["cx"]), float(a["cy"]), float(a["rx"]), float(a["ry"])
            if "transform" in a:
                rad = max(rx, ry)
                upd(cx - rad, cy - rad)
                upd(cx + rad, cy + rad)
            else:
                upd(cx - rx, cy - ry)
                upd(cx + rx, cy + ry)
        elif tag == "rect":
            x, y, w, h = float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"])
            if "transform" in a:
                m = re.search(r"rotate\(([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\)", a["transform"])
                if m:
                    ang = math.radians(float(m.group(1)))
                    rcx, rcy = float(m.group(2)), float(m.group(3))
                    ca, sa = math.cos(ang), math.sin(ang)
                    for px, py in ((x, y), (x + w, y), (x + w, y + h), (x, y + h)):
                        dx, dy = px - rcx, py - rcy
                        upd(rcx + dx * ca - dy * sa, rcy + dx * sa + dy * ca)
                else:
                    upd(x, y)
                    upd(x + w, y + h)
            else:
                upd(x, y)
                upd(x + w, y + h)
        elif tag == "line":
            upd(float(a["x1"]), float(a["y1"]))
            upd(float(a["x2"]), float(a["y2"]))
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in NUM_RE.findall(a["points"])]
            for i in range(0, len(nums) - 1, 2):
                upd(nums[i], nums[i + 1])
        elif tag == "path":
            tokens = re.findall(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)", a["d"])
            i = 0
            cmd = ""
            cx_p, cy_p = 0.0, 0.0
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
                    rx_a = float(tokens[i])
                    ry_a = float(tokens[i + 1])
                    dx_a, dy_a = float(tokens[i + 5]), float(tokens[i + 6])
                    prev_x, prev_y = cx_p, cy_p
                    cx_p += dx_a
                    cy_p += dy_a
                    # For full-circle semicircle arcs (dy_a == 0, |dx_a| == 2*rx_a), center is midpoint
                    mid_x = 0.5 * (prev_x + cx_p)
                    mid_y = 0.5 * (prev_y + cy_p)
                    upd(prev_x, prev_y)
                    upd(cx_p, cy_p)
                    upd(mid_x - rx_a, mid_y - ry_a)
                    upd(mid_x + rx_a, mid_y + ry_a)
                    i += 7
                else:
                    i += 1
    return prims, min_x, min_y, max_x, max_y


def build_and_validate() -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    assert len(RENDERERS) >= 36, f"Expected >= 36 renderers, got {len(RENDERERS)}"
    assert len(CATALOG_SPECS) == len(RENDERERS), (
        f"Catalog groups ({len(CATALOG_SPECS)}) != renderers ({len(RENDERERS)})"
    )

    records: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_full: Dict[str, str] = {}
    seen_geom: Dict[str, str] = {}
    seen_colorless: Dict[str, str] = {}

    prim_min, prim_max = 999, 0
    g_min_x, g_min_y, g_max_x, g_max_y = 999.0, 999.0, -999.0, -999.0
    cat_counts: Dict[str, int] = {}
    diff_bumps = 0

    for arch_idx, (arch_key, collection, category, base_tags, ontology, variants) in enumerate(CATALOG_SPECS):
        assert arch_key in RENDERERS, f"Missing renderer '{arch_key}'"
        assert len(variants) == 25, f"Archetype {arch_key} has {len(variants)} != 25 variants"
        renderer = RENDERERS[arch_key]

        for v_idx, (slug_raw, title, cfg) in enumerate(variants):
            slug = NON_ALNUM_RE.sub("_", slug_raw.lower()).strip("_")
            iid = f"{PREFIX}{slug}"
            assert iid.startswith(PREFIX), f"Bad prefix: {iid}"
            assert kit.VALID_ID_RE.match(iid), f"Invalid ID format: {iid}"
            assert iid not in seen_ids, f"Duplicate ID: {iid}"
            seen_ids.add(iid)

            assert category in ingest_common.VALID_VISUAL_CATEGORIES, f"{iid}: bad category {category}"

            pal_name = PALETTE_CYCLE[(arch_idx + v_idx) % len(PALETTE_CYCLE)]
            p = PALETTES[pal_name]
            p2 = PALETTES[SECONDARY_PALETTE[pal_name]]

            # Render directly with zero differentiator-tick hacks
            els = list(renderer(p, p2, v_idx, cfg))
            svg_text = svg_doc(f"{iid} | {title}", els)
            no_comment = kit.COMMENT_RE.sub("", svg_text).strip()
            colorless = HEX_COLOR_RE.sub("#COL", no_comment).strip()
            h_colorless = hashlib.sha256(colorless.encode("utf-8")).hexdigest()
            assert h_colorless not in seen_colorless, (
                f"Direct colorless geometry collision on {iid} == {seen_colorless[h_colorless]}"
            )

            # Quality Gate 1: Trademark firewall
            tm_hit = _check_extra_trademarks(iid, title, collection, base_tags, svg_text)
            assert tm_hit is None, f"Trademark leak on {iid} ({title}): {tm_hit}"

            # Quality Gate 2: svg_kit.lint_svg_str
            lint_errs = kit.lint_svg_str(svg_text)
            assert not lint_errs, f"Lint failure on {iid}: {lint_errs}"

            # Quality Gate 3: Primitive count 8..50 & bounds [14, 14, 114, 114]
            prims, x0, y0, x1, y1 = _measure_prims_and_bounds(svg_text)
            assert 8 <= prims <= 50, f"{iid}: {prims} primitives outside [8, 50]"
            assert 14.0 <= x0 and 14.0 <= y0 and x1 <= 114.0 and y1 <= 114.0, (
                f"{iid}: bounds [{x0:.2f}, {y0:.2f}, {x1:.2f}, {y1:.2f}] outside [14, 14, 114, 114]"
            )
            prim_min = min(prim_min, prims)
            prim_max = max(prim_max, prims)
            g_min_x = min(g_min_x, x0)
            g_min_y = min(g_min_y, y0)
            g_max_x = max(g_max_x, x1)
            g_max_y = max(g_max_y, y1)

            # Quality Gate 4: Unique full, comment-stripped, and colorless hashes
            h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
            h_geom = hashlib.sha256(no_comment.encode("utf-8")).hexdigest()
            assert h_full not in seen_full, f"Duplicate full SVG: {iid} == {seen_full[h_full]}"
            assert h_geom not in seen_geom, f"Duplicate geom SVG: {iid} == {seen_geom[h_geom]}"
            assert h_colorless not in seen_colorless, f"Duplicate colorless SVG: {iid} == {seen_colorless[h_colorless]}"
            seen_full[h_full] = iid
            seen_geom[h_geom] = iid
            seen_colorless[h_colorless] = iid

            cat_counts[category] = cat_counts.get(category, 0) + 1
            tags = list(dict.fromkeys([*base_tags, arch_key.split("_", 1)[1].replace("_", "-")]))

            records.append({
                "id": iid,
                "title": title,
                "category": category,
                "collection": collection,
                "license": "CC0-1.0",
                "palette": pal_name,
                "tags": tags,
                "ontology": list(ontology),
                "svg": svg_text,
            })

    assert len(records) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} records, got {len(records)}"
    assert len(seen_ids) == EXPECTED_COUNT
    assert len(seen_full) == EXPECTED_COUNT
    assert len(seen_geom) == EXPECTED_COUNT
    assert len(seen_colorless) == EXPECTED_COUNT

    metrics = {
        "archetype_renderers": len(RENDERERS),
        "icons": len(records),
        "prefix": PREFIX,
        "unique_ids": len(seen_ids),
        "unique_full_hashes": len(seen_full),
        "unique_comment_stripped_hashes": len(seen_geom),
        "unique_colorless_hashes": len(seen_colorless),
        "lint_errors": 0,
        "trademark_leaks": 0,
        "prim_range": [prim_min, prim_max],
        "global_bounds": [round(g_min_x, 2), round(g_min_y, 2), round(g_max_x, 2), round(g_max_y, 2)],
        "colorless_collision_bumps": diff_bumps,
        "category_counts": dict(sorted(cat_counts.items())),
    }
    return records, metrics


def write_zst_shard(records: List[Dict[str, Any]], out_path: Path) -> Dict[str, Any]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(rec, ensure_ascii=False, separators=(",", ":")) for rec in records]
    raw_bytes = ("\n".join(lines) + "\n").encode("utf-8")

    proc = subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(out_path)],
        input=raw_bytes,
        check=True,
    )
    assert proc.returncode == 0
    assert out_path.exists()

    # Round-trip verify via `zstd -dc`
    dec = subprocess.run(["zstd", "-dc", str(out_path)], check=True, capture_output=True).stdout
    assert dec == raw_bytes, "zstd -dc round-trip mismatch!"
    dec_lines = dec.decode("utf-8").splitlines()
    assert len(dec_lines) == EXPECTED_COUNT, f"Decoded line count {len(dec_lines)} != {EXPECTED_COUNT}"

    return {
        "shard_path": str(out_path),
        "raw_mb": round(len(raw_bytes) / (1024 * 1024), 3),
        "zst_kb": round(out_path.stat().st_size / 1024.0, 2),
        "zstd_roundtrip_verified": True,
    }


def main() -> int:
    records, metrics = build_and_validate()
    io_stats = write_zst_shard(records, OUT_ZST)
    summary = {**metrics, **io_stats}
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
