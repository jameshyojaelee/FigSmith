#!/usr/bin/env python3
"""FigSmith V2 Shard 07 Generator: Reproductive Biology, Placental Medicine, Ophthalmology & ENT Sensory Organs.

Generates and strictly validates 850 CC0-1.0 Editorial Flat-Scientific (`fs_ed_rep2_*`) icons across
36 distinct geometric archetype renderers into `corpus/editorial_scientific/expansion_50k/shard_v2_07.jsonl.zst`.
"""
from __future__ import annotations

import json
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

P = kit.PALETTES
TISSUE_LIGHT, TISSUE_MID = kit.TISSUE_HEXES
WHITE = kit.WHITE_LUMEN
DOMAIN_TITLE = "Reproductive Biology, Ophthalmology & ENT"
PREFIX = "fs_ed_rep2_"
EXPECTED_COUNT = 850

PALETTE_NAMES = ("slate_blue", "sage_teal", "terracotta", "muted_ochre", "dusty_plum", "lab_graphite")


# ---------------------------------------------------------------------------
# Geometric helper utilities (all coordinates stay cleanly inside [14, 114])
# ---------------------------------------------------------------------------

def _dashed_ellipse(cx: float, cy: float, rx: float, ry: float, stroke: str, sw: float = 1.15, dash: str = "3 2", role: str = "detail") -> str:
    d = f"M {kit.fmt(cx - rx)} {kit.fmt(cy)} a {kit.fmt(rx)} {kit.fmt(ry)} 0 1 0 {kit.fmt(2*rx)} 0 a {kit.fmt(rx)} {kit.fmt(ry)} 0 1 0 -{kit.fmt(2*rx)} 0"
    return kit.path(d, fill="none", stroke=stroke, sw=sw, role=role, dash=dash)


def _c(v: float, lo: float = 15.0, hi: float = 113.0) -> float:
    return max(lo, min(hi, v))


def _arc_pts(cx: float, cy: float, rx: float, ry: float, a0_deg: float, a1_deg: float, n: int = 16) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(n + 1):
        a = math.radians(a0_deg + (a1_deg - a0_deg) * i / n)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    return pts


def _path_from_pts(pts: Sequence[Tuple[float, float]], closed: bool = False) -> str:
    if not pts:
        return ""
    d = f"M {kit.fmt(pts[0][0])} {kit.fmt(pts[0][1])} " + " ".join(
        f"L {kit.fmt(x)} {kit.fmt(y)}" for x, y in pts[1:]
    )
    return d + (" Z" if closed else "")


def _blob_path(cx: float, cy: float, rx: float, ry: float, lobes: int = 8, amp: float = 0.08, phase: float = 0.0, n: int = 36) -> str:
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        a = 2.0 * math.pi * i / n
        mod = 1.0 + amp * math.sin(lobes * a + phase)
        pts.append((cx + rx * mod * math.cos(a), cy + ry * mod * math.sin(a)))
    return _path_from_pts(pts, closed=True)


def _arrow(x1: float, y1: float, x2: float, y2: float, color: str, sw: float = 1.15, head: float = 3.5) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-3:
        return ""
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    hx1 = x2 - head * ux + 0.55 * head * px
    hy1 = y2 - head * uy + 0.55 * head * py
    hx2 = x2 - head * ux - 0.55 * head * px
    hy2 = y2 - head * uy - 0.55 * head * py
    d = (
        f"M {kit.fmt(x1)} {kit.fmt(y1)} L {kit.fmt(x2)} {kit.fmt(y2)} "
        f"M {kit.fmt(hx1)} {kit.fmt(hy1)} L {kit.fmt(x2)} {kit.fmt(y2)} L {kit.fmt(hx2)} {kit.fmt(hy2)}"
    )
    return kit.path(d, fill="none", stroke=color, sw=sw, role="detail")


def _ring_cells(cx: float, cy: float, radius: float, n_cells: int, cell_r: float, fill: str, stroke: str, start_deg: float = 0.0, skip_idx: Sequence[int] = ()) -> str:
    """Batch a ring of small circular cells into a single crisp <path> to keep primitive count lean."""
    r_s = kit.fmt(cell_r)
    r2_s = kit.fmt(2.0 * cell_r)
    cmds: List[str] = []
    for i in range(n_cells):
        if i in skip_idx:
            continue
        ang = math.radians(start_deg + 360.0 * i / n_cells)
        x = cx + radius * math.cos(ang)
        y = cy + radius * math.sin(ang)
        cmds.append(f"M {kit.fmt(x - cell_r)} {kit.fmt(y)} a {r_s} {r_s} 0 1 0 {r2_s} 0 a {r_s} {r_s} 0 1 0 -{r2_s} 0")
    return kit.path(" ".join(cmds), fill=fill, stroke=stroke, sw=0.95, role="detail")


def _batch_circles(centers: Sequence[Tuple[float, float, float]], fill: str, stroke: str = "none", sw: float = 0.95) -> str:
    cmds: List[str] = []
    for x, y, r in centers:
        rs, r2s = kit.fmt(r), kit.fmt(2.0 * r)
        cmds.append(f"M {kit.fmt(x - r)} {kit.fmt(y)} a {rs} {rs} 0 1 0 {r2s} 0 a {rs} {rs} 0 1 0 -{r2s} 0")
    return kit.path(" ".join(cmds), fill=fill, stroke=stroke, sw=sw, role="detail")


def _wavy_line(x1: float, y1: float, x2: float, y2: float, amp: float, waves: float, phase: float = 0.0, n: int = 28) -> str:
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L < 1e-3:
        return ""
    nx, ny = -dy / L, dx / L
    pts: List[Tuple[float, float]] = []
    for i in range(n + 1):
        u = i / n
        off = amp * math.sin(2.0 * math.pi * waves * u + phase)
        pts.append((x1 + u * dx + off * nx, y1 + u * dy + off * ny))
    return _path_from_pts(pts, closed=False)


# ===========================================================================
# GROUP A: OVARIAN, FOLLICULOGENESIS, MENSTRUAL & FEMALE REPRODUCTIVE (1-7)
# ===========================================================================

def r01_ovarian_folliculogenesis(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Ovarian folliculogenesis stages: primordial -> Graafian -> ovulation -> corpus luteum -> albicans -> PCOS."""
    stage = cfg.get("stage", "graafian")
    rot = cfg.get("rot", 0.0)
    ox_off = cfg.get("ox_off", 0.0)
    els: List[str] = []

    if stage == "pcos":
        # Ovarian cortex oval with string-of-pearls peripheral cysts
        els.append(kit.ellipse(64, 64, 44, 30, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.ellipse(64, 64, 24, 15, fill=TISSUE_MID, stroke=p["shade"], sw=0.95, role="detail"))
        n_cysts = cfg.get("n_cysts", 11)
        cysts = []
        for i in range(n_cysts):
            a = math.radians(rot + 360.0 * i / n_cysts)
            cx = 64 + 33 * math.cos(a)
            cy = 64 + 21 * math.sin(a)
            cysts.append((cx, cy, 4.4 + (i % 2) * 0.8))
        els.append(_batch_circles(cysts, fill=p["tint"], stroke=p["stroke"], sw=1.05))
        # Inner oocytes in some cysts
        oocytes = [(cx, cy, 1.5) for cx, cy, _ in cysts[::2]]
        els.append(_batch_circles(oocytes, fill=s["base"], stroke=s["stroke"], sw=0.9))
        # Stromal hyperplasia dots
        els.append(_batch_circles([(56, 62, 2.0), (64, 68, 2.2), (72, 61, 1.9), (63, 58, 1.8)], fill=p["base"], stroke="none"))
        els.append(kit.path("M 26 64 Q 44 58 64 64 Q 84 70 102 64", fill="none", stroke=p["shade"], sw=0.95, role="detail", dash="2.5 2"))
        els.append(kit.circle(64, 64, 4.5, fill=s["tint"], stroke=s["stroke"], sw=1.0, role="detail"))
        els.append(kit.line(22, 64, 28, 64, stroke=p["stroke"], sw=1.0))
        return els

    if stage in ("corpus_luteum", "corpus_albicans", "corpus_hemorrhagicum"):
        # Convoluted luteal gland or fibrotic scar
        lobes = cfg.get("lobes", 10)
        amp = 0.14 if stage != "corpus_albicans" else 0.18
        outer_fill = p["base"] if stage == "corpus_luteum" else (TISSUE_LIGHT if stage == "corpus_albicans" else s["base"])
        inner_fill = s["tint"] if stage == "corpus_luteum" else (WHITE if stage == "corpus_albicans" else s["shade"])
        els.append(kit.circle(64, 64, 42, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(kit.path(_blob_path(64, 64, 34, 34, lobes=lobes, amp=amp, phase=math.radians(rot)), fill=outer_fill, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path(_blob_path(64, 64, 22, 22, lobes=lobes, amp=amp * 0.85, phase=math.radians(rot + 18)), fill=inner_fill, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(kit.path(_blob_path(64, 64, 12, 12, lobes=6, amp=0.12, phase=math.radians(rot)), fill=WHITE if stage != "corpus_hemorrhagicum" else s["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Radial luteal capillaries / fibrous bands
        rad_cmds = []
        for i in range(8):
            a = math.radians(rot + i * 45)
            rad_cmds.append(f"M {kit.fmt(64 + 14*math.cos(a))} {kit.fmt(64 + 14*math.sin(a))} L {kit.fmt(64 + 31*math.cos(a))} {kit.fmt(64 + 31*math.sin(a))}")
        els.append(kit.path(" ".join(rad_cmds), fill="none", stroke=s["stroke"] if stage == "corpus_luteum" else p["shade"], sw=1.0, role="detail"))
        els.append(_ring_cells(64, 64, 27, 12, 2.3, p["tint"], p["stroke"], start_deg=rot))
        els.append(kit.circle(64, 64, 5.5, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
        els.append(kit.circle(64 + ox_off, 64, 2.0, fill=s["stroke"], stroke="none"))
        return els

    if stage == "ovulation":
        # Ruptured ovarian stigma with cumulus-oocyte complex extruding right/up
        els.append(kit.path("M 84 42 A 38 38 0 1 0 84 86 Q 74 78 78 64 Q 74 50 84 42 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path("M 79 48 A 30 30 0 1 0 79 80 Q 68 72 72 64 Q 68 56 79 48 Z", fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
        # Follicular fluid stream
        els.append(kit.path("M 66 56 Q 82 54 96 50 M 66 72 Q 82 74 96 78", fill="none", stroke=p["base"], sw=1.1, role="detail", dash="3 2"))
        # Extruding oocyte + zona pellucida + corona radiata
        ocx, ocy = 96 + ox_off, 64 + cfg.get("oy_off", 0.0)
        els.append(_ring_cells(ocx, ocy, 11.5, 10, 2.6, p["base"], p["stroke"], start_deg=rot))
        els.append(kit.circle(ocx, ocy, 8.2, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(ocx, ocy, 5.8, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
        els.append(kit.circle(ocx - 1.5, ocy - 1.5, 2.1, fill=WHITE, stroke=s["stroke"], sw=0.9, role="detail"))
        # Polar body
        els.append(kit.circle(ocx + 4.8, ocy - 4.2, 1.5, fill=p["stroke"], stroke="none"))
        # Granulosa wall dots inside ruptured follicle
        els.append(_ring_cells(50, 64, 24, 10, 2.2, p["base"], p["stroke"], start_deg=40, skip_idx=(0, 9)))
        els.append(_arrow(74, 64, 83, 64, s["stroke"], sw=1.25))
        return els

    # Follicle stages: primordial, primary, secondary, early_antral, graafian, atretic
    r_outer = {"primordial": 22, "primary": 28, "secondary": 35, "early_antral": 39, "graafian": 44, "atretic": 34}.get(stage, 42)
    # Theca externa / stroma ring
    els.append(kit.circle(64, 64, r_outer + 3, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
    # Theca interna / basement membrane
    els.append(kit.circle(64, 64, r_outer - 2, fill=p["tint"], stroke=p["shade"], sw=1.15, role="contour"))
    # Granulosa cell layer(s)
    if stage == "primordial":
        # Squamous flattened granulosa ring
        for i in range(6):
            a = rot + i * 60
            ar = math.radians(a)
            els.append(kit.ellipse(64 + 17 * math.cos(ar), 64 + 17 * math.sin(ar), 4.8, 2.1, fill=p["base"], stroke=p["stroke"], sw=0.95, transform=f"rotate({kit.fmt(a + 90)} {kit.fmt(64 + 17 * math.cos(ar))} {kit.fmt(64 + 17 * math.sin(ar))})"))
    else:
        n_g = 12 if stage == "primary" else 16
        cell_r = 3.2 if stage == "primary" else 2.7
        els.append(_ring_cells(64, 64, r_outer - 6.5, n_g, cell_r, p["base"], p["stroke"], start_deg=rot))
        if stage in ("secondary", "early_antral", "graafian"):
            els.append(_ring_cells(64, 64, r_outer - 12.0, n_g - 2, 2.4, p["tint"], p["shade"], start_deg=rot + 12))

    # Antral cavity
    if stage == "early_antral":
        els.append(kit.ellipse(50 + ox_off, 54, 9, 6, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(kit.ellipse(76, 72, 7, 5, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))
    elif stage == "graafian":
        # Large crescentic antrum filled with follicular fluid
        els.append(kit.ellipse(54 + ox_off, 64, 24, 27, fill=WHITE, stroke=p["shade"], sw=1.1, role="detail"))
        # Cumulus oophorus stalk
        els.append(kit.circle(78, 64, 15, fill=p["tint"], stroke=p["shade"], sw=1.05, role="detail"))
    elif stage == "atretic":
        # Shrunken wavy zona & apoptotic bodies
        els.append(kit.path(_blob_path(64, 64, 18, 16, lobes=7, amp=0.16, phase=rot), fill=TISSUE_MID, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(_batch_circles([(54, 52, 2.0), (74, 70, 2.2), (68, 50, 1.8), (52, 74, 1.9)], fill=s["shade"], stroke="none"))

    # Oocyte + Zona pellucida + Germinal vesicle / MII spindle
    ocx = 78 if stage == "graafian" else (64 + ox_off)
    ocy = 64 + cfg.get("oy_off", 0.0)
    rz = 10.5 if stage in ("graafian", "secondary", "early_antral") else 12.0
    els.append(kit.circle(ocx, ocy, rz, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
    els.append(kit.circle(ocx, ocy, rz - 2.8, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
    els.append(kit.circle(ocx - 1.5, ocy - 1.5, 3.0, fill=WHITE, stroke=s["stroke"], sw=0.95, role="detail"))
    els.append(kit.circle(ocx - 1.5, ocy - 1.5, 1.1, fill=s["stroke"], stroke="none"))
    if stage == "primary":
        els.append(kit.circle(64, 64, r_outer + 6, fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        els.append(_batch_circles([(34, 34, 1.8), (94, 34, 1.8), (34, 94, 1.8), (94, 94, 1.8)], fill=p["shade"], stroke="none"))
    if cfg.get("polar_body"):
        els.append(kit.circle(ocx + rz - 2.2, ocy - rz + 3.2, 1.8, fill=p["stroke"], stroke="none"))
    return els


def r02_menstrual_hpo_curve(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """HPO axis hormone curves (LH/FSH surge, E2, P4) + synchronized endometrial thickness strip."""
    mode = cfg.get("mode", "normal_cycle")
    lh_peak = cfg.get("lh_peak", 26.0)
    e2_peak = cfg.get("e2_peak", 40.0)
    p4_peak = cfg.get("p4_peak", 36.0)
    ov_x = cfg.get("ov_x", 64.0)
    els: List[str] = []

    # Plot frame & axes
    els.append(kit.rect(18, 18, 92, 58, rx=4, fill=WHITE, stroke=p["stroke"], sw=1.3, role="contour"))
    # Ovulation day vertical dashed line
    els.append(kit.line(ov_x, 20, ov_x, 74, stroke=s["shade"], sw=1.0, role="detail", dash="2.5 2"))
    # Horizontal baseline ticks
    els.append(kit.line(22, 68, 106, 68, stroke=p["shade"], sw=0.95, role="detail"))

    # Curve 1: LH/FSH surge (Gaussian spike at ov_x)
    lh_pts = []
    for i in range(25):
        x = 22.0 + 84.0 * i / 24.0
        amp = (66.0 - lh_peak) * math.exp(-((x - ov_x) / 6.5) ** 2)
        if mode == "anovulatory":
            amp *= 0.25
        elif mode == "menopause":
            amp = 28.0 + 4.0 * math.sin(i * 0.6)
        elif mode == "cocp":
            amp = 6.0 + 1.5 * math.sin(i * 0.5)
        y = _c(66.0 - amp, 21.0, 68.0)
        lh_pts.append((x, y))
    els.append(kit.polyline(lh_pts, stroke=p["stroke"], sw=1.45, role="contour"))

    # Curve 2: Estradiol (pre-ovulatory peak + luteal secondary hump)
    e2_pts = []
    for i in range(25):
        x = 22.0 + 84.0 * i / 24.0
        v1 = (66.0 - e2_peak) * math.exp(-((x - (ov_x - 6.0)) / 10.5) ** 2)
        v2 = (66.0 - e2_peak) * 0.55 * math.exp(-((x - (ov_x + 22.0)) / 12.0) ** 2)
        if mode == "menopause":
            v1, v2 = 3.0, 2.0
        elif mode == "pcos_hpo":
            v1, v2 = 16.0, 14.0
        y = _c(66.0 - (v1 + v2), 22.0, 68.0)
        e2_pts.append((x, y))
    els.append(kit.polyline(e2_pts, stroke=s["base"], sw=1.35, role="contour"))

    # Curve 3: Progesterone (luteal plateau)
    p4_pts = []
    for i in range(25):
        x = 22.0 + 84.0 * i / 24.0
        if mode in ("anovulatory", "menopause", "cocp", "luteal_defect"):
            scale = 0.35 if mode == "luteal_defect" else 0.12
        else:
            scale = 1.0
        v = scale * (66.0 - p4_peak) * math.exp(-((x - (ov_x + 20.0)) / 14.0) ** 2)
        if mode == "pregnancy_hcg" and x > ov_x + 14.0:
            v = (66.0 - p4_peak) * (0.95 + 0.15 * ((x - ov_x) / 40.0))
        y = _c(66.0 - v, 21.0, 68.0)
        p4_pts.append((x, y))
    els.append(kit.polyline(p4_pts, stroke=p["base"], sw=1.3, role="detail", dash="3.5 1.8"))

    # Peak marker dot
    els.append(kit.circle(ov_x, lh_pts[12][1], 2.8, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))

    # Lower synchronized endometrial thickness strip
    els.append(kit.rect(18, 82, 92, 28, rx=4, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.3, role="contour"))
    # Endometrial surface profile (menses thin -> proliferative ramp -> secretory thick)
    endo_d = (
        "M 20 108 L 20 100 Q 28 104 34 103 Q 48 96 64 91 Q 84 85 104 88 L 108 92 L 108 108 Z"
        if mode != "menopause"
        else "M 20 108 L 20 102 L 108 102 L 108 108 Z"
    )
    els.append(kit.path(endo_d, fill=s["tint"], stroke=s["stroke"], sw=1.15, role="detail"))
    # Spiral glands inside secretory zone
    gland_cmds = []
    for gx in (72, 82, 92, 100):
        gland_cmds.append(f"M {gx} 107 Q {gx - 2} 101 {gx} 96 Q {gx + 2} 92 {gx} 89")
    els.append(kit.path(" ".join(gland_cmds), fill="none", stroke=s["shade"], sw=0.95, role="detail"))
    # Menses droplets on left
    els.append(_batch_circles([(24, 94, 1.5), (29, 96, 1.4), (33, 93, 1.3)], fill=s["base"], stroke="none"))
    # Legend dots top-left
    els.append(kit.circle(25, 25, 2.0, fill=p["stroke"], stroke="none"))
    els.append(kit.circle(32, 25, 2.0, fill=s["base"], stroke="none"))
    els.append(kit.circle(39, 25, 2.0, fill=p["base"], stroke="none"))
    return els


def r03_endometrial_histology(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Endometrial mucosa cross-section: myometrium, basalis, functionalis, glands, spiral arteries, pathology."""
    phase = cfg.get("phase", "secretory")
    n_glands = cfg.get("n_glands", 4)
    els: List[str] = []

    # Myometrium base block
    els.append(kit.rect(18, 86, 92, 22, rx=3, fill=TISSUE_MID, stroke=p["stroke"], sw=1.35, role="contour"))
    # Stratum basalis
    els.append(kit.rect(18, 72, 92, 14, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))
    # Stratum functionalis height varies by phase
    top_y = {"menstrual": 58, "proliferative": 40, "secretory": 26, "decidual": 24, "polyp": 34, "adenomyosis": 36, "hyperplasia": 28}.get(phase, 30)
    if phase == "polyp":
        surf_d = f"M 18 72 L 18 {top_y + 12} Q 40 {top_y + 12} 48 {top_y + 2} Q 64 {top_y - 16} 80 {top_y + 2} Q 90 {top_y + 12} 110 {top_y + 12} L 110 72 Z"
    elif phase == "menstrual":
        surf_d = f"M 18 72 L 18 {top_y} L 34 {top_y + 8} L 52 {top_y - 2} L 70 {top_y + 9} L 90 {top_y + 1} L 110 {top_y + 6} L 110 72 Z"
    else:
        surf_d = f"M 18 72 L 18 {top_y} Q 42 {top_y - 3} 64 {top_y} Q 86 {top_y + 3} 110 {top_y} L 110 72 Z"
    els.append(kit.path(surf_d, fill=s["tint"], stroke=p["stroke"], sw=1.4, role="contour"))

    # Endometrial glands (straight in proliferative, coiled/sawtooth in secretory, crowded in hyperplasia)
    amp = 4.2 if phase in ("secretory", "decidual", "hyperplasia") else 1.2
    waves = 3.2 if phase in ("secretory", "decidual") else 1.2
    for i in range(n_glands):
        gx = 28.0 + (72.0 * i / max(1, n_glands - 1))
        gy_top = top_y + (6 if phase == "polyp" and i in (0, n_glands - 1) else 3)
        els.append(kit.path(_wavy_line(gx, 78, gx, gy_top, amp=amp, waves=waves, phase=i * 0.8), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        if phase in ("secretory", "hyperplasia"):
            els.append(kit.circle(gx + (1.5 if i % 2 else -1.5), (78 + gy_top) * 0.5, 2.2, fill=WHITE, stroke=p["shade"], sw=0.9, role="detail"))

    # Spiral arterioles ascending from myometrium
    for ax in (38, 64, 90):
        els.append(kit.path(_wavy_line(ax, 96, ax, top_y + 12, amp=2.6, waves=4.5, phase=0.4), fill="none", stroke=s["stroke"], sw=1.1, role="detail"))

    # Phase-specific markers
    if phase == "adenomyosis":
        # Ectopic endometrial islands inside myometrium
        els.append(kit.ellipse(44, 97, 8, 5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="detail"))
        els.append(kit.ellipse(78, 96, 9, 5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="detail"))
    elif phase == "decidual":
        # Pinopodes / receptive surface + implanting blastocyst
        els.append(kit.circle(64, 21, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(kit.circle(64, 22, 2.2, fill=WHITE, stroke="none"))
    elif phase == "menstrual":
        # Shedding tissue fragments & erythrocytes above
        els.append(_batch_circles([(32, 36, 2.5), (48, 30, 3.0), (66, 38, 2.6), (86, 32, 2.8), (96, 44, 2.2)], fill=s["base"], stroke=s["stroke"], sw=0.95))
    else:
        # Surface microvilli / pinopodes dots
        els.append(_batch_circles([(26 + i * 15, top_y - 2.5, 1.5) for i in range(6)], fill=p["base"], stroke="none"))
    return els


def r04_female_reproductive_tract(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Coronal uterus, fallopian tubes, fimbriae, ovaries, cervix, vagina + anatomical/clinical variants."""
    variant = cfg.get("variant", "normal")
    els: List[str] = []

    # Fallopian tubes (left & right curving arches)
    els.append(kit.path("M 50 42 Q 34 32 22 44 Q 18 48 22 54", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.path("M 78 42 Q 94 32 106 44 Q 110 48 106 54", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    # Fimbriae fingers
    els.append(kit.path("M 22 54 L 18 59 M 22 54 L 23 60 M 22 54 L 27 58", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    els.append(kit.path("M 106 54 L 110 59 M 106 54 L 105 60 M 106 54 L 101 58", fill="none", stroke=p["shade"], sw=1.05, role="detail"))

    # Ovaries & ovarian ligaments
    els.append(kit.line(48, 56, 34, 58, stroke=p["shade"], sw=1.0, role="detail"))
    els.append(kit.line(80, 56, 94, 58, stroke=p["shade"], sw=1.0, role="detail"))
    els.append(kit.ellipse(29, 60, 8.5, 5.5, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    els.append(kit.ellipse(99, 60, 8.5, 5.5, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    els.append(_batch_circles([(27, 59, 1.5), (31, 61, 1.4), (97, 59, 1.5), (101, 61, 1.4)], fill=s["base"], stroke="none"))

    # Uterine body (variant shapes: normal, bicornuate, septate, unicornuate)
    if variant == "bicornuate":
        ut_d = "M 46 34 Q 56 44 64 52 Q 72 44 82 34 Q 88 46 78 68 L 72 86 L 74 108 L 54 108 L 56 86 L 50 68 Q 40 46 46 34 Z"
    elif variant == "unicornuate":
        ut_d = "M 48 36 Q 60 32 70 46 L 72 86 L 74 108 L 54 108 L 56 86 L 50 66 Q 42 46 48 36 Z"
    else:
        ut_d = "M 46 38 Q 64 28 82 38 Q 86 54 76 72 L 72 86 L 75 108 L 53 108 L 56 86 L 52 72 Q 42 54 46 38 Z"
    els.append(kit.path(ut_d, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Endometrial cavity
    if variant == "septate":
        els.append(kit.path("M 53 44 L 61 44 L 64 62 L 67 44 L 75 44 L 68 78 L 60 78 Z", fill=WHITE, stroke=p["shade"], sw=1.1, role="detail"))
    else:
        els.append(kit.path("M 53 45 Q 64 41 75 45 L 68 78 L 60 78 Z", fill=WHITE, stroke=p["shade"], sw=1.1, role="detail"))
    # Cervical canal
    els.append(kit.line(64, 78, 64, 106, stroke=p["shade"], sw=1.1, role="detail"))

    # Clinical overlays
    if variant == "iud":
        els.append(kit.path("M 56 49 L 72 49 M 64 49 L 64 74", fill="none", stroke=s["stroke"], sw=1.6, role="contour"))
        els.append(kit.path("M 64 74 L 61 92 M 64 74 L 67 92", fill="none", stroke=s["base"], sw=0.95, role="detail"))
    elif variant == "fibroid_submucosal":
        els.append(kit.circle(68, 56, 7.5, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
    elif variant == "fibroid_subserosal":
        els.append(kit.circle(84, 46, 9.5, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
    elif variant == "fibroid_intramural":
        els.append(kit.circle(50, 56, 7.0, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
    elif variant == "ectopic_ampulla":
        els.append(kit.circle(96, 36, 6.2, fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(kit.circle(96, 36, 2.4, fill=WHITE, stroke="none"))
    elif variant == "tubal_ligation":
        els.append(kit.rect(31, 33, 5, 8, rx=1, fill=s["base"], stroke=s["stroke"], sw=1.1))
        els.append(kit.rect(92, 33, 5, 8, rx=1, fill=s["base"], stroke=s["stroke"], sw=1.1))
    elif variant == "cervical_lesion":
        els.append(kit.ellipse(64, 86, 8, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.2, role="detail"))
    elif variant == "hydrosalpinx":
        els.append(kit.ellipse(100, 44, 10, 7, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
    elif cfg.get("marker_xy"):
        mx, my = cfg["marker_xy"]
        els.append(kit.circle(mx, my, 4.8, fill=s["base"], stroke=s["stroke"], sw=1.15, role="detail"))
    return els


def r05_assisted_reproduction_ivf(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """IVF/ART: ICSI microinjection, PGT biopsy, cleavage/morula/blastocyst, assisted hatching, vitrification."""
    stage = cfg.get("stage", "icsi")
    els: List[str] = []

    if stage in ("icsi", "pgt_biopsy", "assisted_hatching"):
        # Left holding pipette
        els.append(kit.path("M 16 54 L 34 54 L 38 58 L 38 70 L 34 74 L 16 74", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.line(18, 64, 38, 64, stroke=p["shade"], sw=0.95, role="detail", dash="2.5 2"))
        # Oocyte or blastocyst held at center
        ocx, ocy = 62, 64
        els.append(kit.circle(ocx, ocy, 23, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        if stage == "icsi":
            els.append(kit.circle(ocx, ocy, 17, fill=WHITE, stroke=p["shade"], sw=1.1, role="detail"))
            # Polar body at 12 o'clock (standard ICSI orientation!)
            els.append(kit.circle(ocx, ocy - 19.5, 3.0, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
            # Right beveled ICSI needle penetrating zona with sperm head
            els.append(kit.path("M 112 58 L 84 61 L 68 63.2 L 68 64.8 L 84 67 L 112 70", fill=TISSUE_LIGHT, stroke=s["stroke"], sw=1.3, role="contour"))
            els.append(kit.ellipse(72, 64, 3.2, 1.8, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
            els.append(kit.line(75, 64, 86, 64, stroke=s["stroke"], sw=0.95))
        elif stage == "pgt_biopsy":
            # Blastocyst with ICM on left & herniating trophectoderm cells into right biopsy pipette
            els.append(kit.circle(ocx, ocy, 18, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))
            els.append(_batch_circles([(51, 58, 4.2), (50, 66, 4.2), (56, 62, 4.0)], fill=s["base"], stroke=s["stroke"], sw=1.0))
            els.append(_ring_cells(ocx, ocy, 18.5, 12, 2.6, p["base"], p["stroke"], start_deg=15, skip_idx=(0, 11)))
            els.append(kit.path("M 112 57 L 82 59 L 82 69 L 112 71", fill=TISSUE_LIGHT, stroke=s["stroke"], sw=1.3, role="contour"))
            els.append(_batch_circles([(85, 64, 3.0), (91, 64, 2.8)], fill=p["base"], stroke=p["stroke"], sw=0.95))
        else:  # assisted_hatching
            els.append(kit.circle(ocx, ocy, 17, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))
            els.append(_batch_circles([(56, 58, 5.2), (68, 58, 5.2), (56, 70, 5.2), (68, 70, 5.2)], fill=p["base"], stroke=p["stroke"], sw=1.05))
            els.append(_batch_circles([(56, 58, 1.8), (68, 58, 1.8), (56, 70, 1.8), (68, 70, 1.8)], fill=WHITE, stroke="none"))
            # Laser beam notch on right zona
            els.append(kit.polygon([(110, 54), (84, 63), (84, 65), (110, 74)], fill=s["tint"], stroke=s["stroke"], sw=1.0, role="detail"))
            els.append(kit.circle(84, 64, 2.8, fill=s["base"], stroke=s["stroke"], sw=1.0))
            els.append(kit.line(90, 64, 108, 64, stroke=s["stroke"], sw=1.0, role="detail"))
        return els

    if stage == "vitrification":
        # Cryo-carrier straw / strip in liquid nitrogen vapor
        els.append(kit.rect(24, 24, 80, 82, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.rect(34, 48, 60, 48, rx=4, fill=WHITE, stroke=p["shade"], sw=1.1, role="detail"))
        # Cryo-carrier strip
        els.append(kit.rect(58, 20, 12, 66, rx=3, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
        # Vitrified droplet with oocyte
        els.append(kit.circle(64, 74, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(kit.circle(64, 74, 3.5, fill=WHITE, stroke=p["stroke"], sw=0.95))
        # Frost crystal stars
        for fx, fy in ((44, 62), (84, 62), (44, 82), (84, 82)):
            els.append(kit.path(f"M {fx-4} {fy} L {fx+4} {fy} M {fx} {fy-4} L {fx} {fy+4} M {fx-3} {fy-3} L {fx+3} {fy+3}", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        return els

    # Embryo developmental stages: 2pn, 4cell, 8cell, morula, blastocyst, hatching_blastocyst
    els.append(kit.circle(64, 64, 40, fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.0, role="detail"))
    els.append(kit.circle(64, 64, 37, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.circle(64, 64, 31, fill=WHITE, stroke=p["shade"], sw=1.1, role="detail"))
    if stage == "2pn":
        els.append(kit.circle(55, 64, 9.5, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(kit.circle(73, 64, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(_batch_circles([(53, 62, 1.8), (57, 66, 1.6), (71, 62, 1.8), (75, 66, 1.6)], fill=p["stroke"], stroke="none"))
        els.append(kit.circle(64, 30, 3.2, fill=s["base"], stroke=s["stroke"], sw=1.0))
        els.append(kit.circle(70, 32, 2.8, fill=s["base"], stroke=s["stroke"], sw=1.0))
    elif stage == "4cell":
        for bx, by in ((53, 53), (75, 53), (53, 75), (75, 75)):
            els.append(kit.circle(bx, by, 11.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(kit.circle(bx, by, 3.8, fill=s["tint"], stroke=s["stroke"], sw=0.95))
    elif stage == "8cell":
        pts = [(64 + 15 * math.cos(math.radians(i * 51.4)), 64 + 15 * math.sin(math.radians(i * 51.4)), 8.5) for i in range(7)] + [(64, 64, 8.5)]
        for bx, by, br in pts[:4]:
            els.append(kit.circle(bx, by, br, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(_batch_circles(pts[4:], fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.append(_batch_circles([(x, y, 2.4) for x, y, _ in pts], fill=WHITE, stroke="none"))
    elif stage == "morula":
        pts = [(64 + 17 * math.cos(math.radians(i * 36)), 64 + 17 * math.sin(math.radians(i * 36)), 6.2) for i in range(10)]
        pts += [(64 + 7 * math.cos(math.radians(i * 72)), 64 + 7 * math.sin(math.radians(i * 72)), 6.2) for i in range(5)]
        els.append(_batch_circles(pts[:10], fill=p["base"], stroke=p["stroke"], sw=1.05))
        for bx, by, br in pts[10:14]:
            els.append(kit.circle(bx, by, br, fill=s["tint"], stroke=s["stroke"], sw=1.0, role="detail"))
        els.append(_batch_circles([(x, y, 1.8) for x, y, _ in pts[:10]], fill=p["tint"], stroke="none"))
    else:  # blastocyst / hatching_blastocyst
        els.append(_ring_cells(64, 64, 27.5, 18, 3.1, p["base"], p["stroke"], start_deg=10))
        # Inner cell mass (embryoblast) at polar pole
        for bx, by, br in ((48, 56, 5.2), (45, 64, 5.2), (48, 72, 5.2), (55, 60, 4.8), (55, 68, 4.8)):
            els.append(kit.circle(bx, by, br, fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        # Blastocoel cavity hint
        els.append(kit.ellipse(73, 64, 13, 17, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
        if stage == "hatching_blastocyst":
            els.append(kit.circle(99, 64, 11, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
            els.append(_ring_cells(99, 64, 8.5, 6, 2.2, p["base"], p["stroke"]))
    return els


def r06_mammary_alveolus_lactation(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Mammary secretory alveolus: lactocytes, milk lipid droplets, myoepithelial basket, duct, pathology."""
    mode = cfg.get("mode", "lactating")
    rot = cfg.get("rot", 0.0)
    els: List[str] = []

    # Basement membrane + contractile myoepithelial stellate basket
    els.append(kit.circle(64, 60, 38, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
    # Duct exiting bottom
    els.append(kit.path("M 54 96 L 54 111 L 74 111 L 74 96", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.line(64, 84, 64, 108, stroke=s["stroke"], sw=1.15, role="detail"))

    # Ring of cuboidal lactocytes (secretory epithelium)
    n_cells = cfg.get("n_cells", 12)
    cell_r = 6.2 if mode != "resting" else 5.0
    els.append(_ring_cells(64, 60, 27.5, n_cells, cell_r, p["tint"], p["stroke"], start_deg=rot, skip_idx=(3,)))
    # Nuclei inside lactocytes
    els.append(_ring_cells(64, 60, 28.5, n_cells, 2.1, p["shade"], "none", start_deg=rot, skip_idx=(3,)))

    # Central alveolar lumen
    els.append(kit.circle(64, 60, 19.5, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))

    # Mode-specific luminal & myoepithelial content
    if mode == "lactating":
        # Milk fat globules & casein micelles in lumen
        els.append(_batch_circles([(58, 54, 4.0), (70, 56, 3.2), (63, 66, 3.6), (55, 65, 2.2), (72, 66, 2.4)], fill=s["tint"], stroke=s["stroke"], sw=1.0))
        els.append(_batch_circles([(64, 50, 1.5), (60, 60, 1.5), (68, 62, 1.4)], fill=p["base"], stroke="none"))
    elif mode == "dcis":
        # Proliferating atypical cells filling lumen (cribriform)
        els.append(_batch_circles([(56, 54, 5.0), (72, 54, 5.0), (64, 64, 5.2), (56, 70, 4.5), (72, 70, 4.5)], fill=s["base"], stroke=s["stroke"], sw=1.05))
        els.append(_batch_circles([(64, 56, 2.4), (60, 66, 2.0)], fill=WHITE, stroke="none"))
    elif mode == "invasive":
        # Breaching basement membrane on right
        els.append(_batch_circles([(72, 60, 4.8), (84, 58, 4.5), (96, 54, 4.2), (102, 66, 3.8), (92, 72, 4.0)], fill=s["base"], stroke=s["stroke"], sw=1.1))
    elif mode == "oxytocin_letdown":
        # Contraction arrows around myoepithelial ring
        for a_deg in (30, 150, 210, 330):
            ar = math.radians(a_deg)
            els.append(_arrow(64 + 44 * math.cos(ar), 60 + 44 * math.sin(ar), 64 + 36 * math.cos(ar), 60 + 36 * math.sin(ar), s["stroke"], sw=1.15))
        els.append(_batch_circles([(60, 58, 3.2), (68, 62, 3.0), (64, 72, 2.6)], fill=s["tint"], stroke=s["stroke"], sw=1.0))
    else:
        els.append(_batch_circles([(60, 58, 2.6), (68, 62, 2.4), (64, 54, 2.0)], fill=p["tint"], stroke=p["shade"], sw=0.95))

    # Myoepithelial outer arcs
    els.append(kit.path("M 26 48 Q 30 28 50 22 M 78 22 Q 98 28 102 48", fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
    return els


def r07_cervical_vaginal_cytology(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Cervical cytology & squamocolumnar junction: squamous cells, koilocyte, HSIL, mucus ferning, lactobacilli."""
    mode = cfg.get("mode", "superficial")
    els: List[str] = []

    if mode == "ferning":
        # Estrogen-peak cervical mucus arborization (fern pattern)
        els.append(kit.circle(64, 64, 44, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.circle(64, 64, 39, fill=WHITE, stroke=p["shade"], sw=0.95, role="detail"))
        els.append(kit.line(24, 64, 104, 64, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.line(64, 28, 64, 100, stroke=p["shade"], sw=1.15, role="detail"))
        for x in (34, 48, 62, 76, 90):
            els.append(kit.path(f"M {x} 64 L {x+8} 44 M {x} 64 L {x+8} 84 M {x+4} 54 L {x+10} 50 M {x+4} 74 L {x+10} 78", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        els.append(_batch_circles([(42, 48, 1.8), (66, 46, 1.8), (86, 80, 1.8), (54, 82, 1.8)], fill=s["base"], stroke="none"))
        return els

    if mode == "scj":
        # Squamocolumnar transformation zone cross-section
        els.append(kit.rect(18, 78, 92, 26, rx=3, fill=TISSUE_MID, stroke=p["stroke"], sw=1.35, role="contour"))
        # Left: stratified squamous epithelium
        els.append(kit.path("M 18 78 L 18 34 L 62 34 L 62 78 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        for y in (46, 58, 68):
            els.append(kit.line(20, y, 60, y, stroke=p["shade"], sw=0.95, role="detail"))
        # Right: simple columnar endocervical epithelium with mucin crypt
        els.append(kit.path("M 62 78 L 62 50 L 74 50 L 74 70 L 86 70 L 86 50 L 110 50 L 110 78 Z", fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(_batch_circles([(68, 62, 2.2), (94, 62, 2.2), (104, 62, 2.2)], fill=s["stroke"], stroke="none"))
        els.append(_arrow(62, 22, 62, 32, s["stroke"], sw=1.25))
        return els

    # Cytology smear field (polygonal squamous cells, koilocytes, HSIL high N:C, lactobacilli)
    els.append(kit.circle(64, 64, 45, fill=WHITE, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.circle(64, 64, 41, fill=TISSUE_LIGHT, stroke=p["shade"], sw=0.9, role="detail"))
    rot = cfg.get("rot", 0.0)
    # Primary polygonal squamous cell
    poly1 = kit.regular_polygon_pts(56, 62, 24, 6, rot_deg=rot + 12)
    els.append(kit.polygon(poly1, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Secondary adjacent cell + tertiary background cell
    poly2 = kit.regular_polygon_pts(82, 50, 16, 6, rot_deg=rot + 35)
    els.append(kit.polygon(poly2, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="detail"))
    poly3 = kit.regular_polygon_pts(78, 80, 13, 6, rot_deg=rot + 55)
    els.append(kit.polygon(poly3, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))
    els.append(kit.circle(78, 80, 3.0, fill=p["shade"], stroke="none"))

    if mode == "koilocyte":
        # Perinuclear clear halo + wrinkled hyperchromatic nucleus
        els.append(kit.ellipse(56, 62, 13, 10, fill=WHITE, stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(kit.path(_blob_path(56, 62, 6.5, 5.2, lobes=5, amp=0.16), fill=s["stroke"], stroke=s["stroke"], sw=0.95))
    elif mode == "hsil":
        # High nuclear-to-cytoplasmic ratio
        els.append(kit.ellipse(56, 62, 14.5, 12.5, fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(kit.ellipse(82, 50, 10.0, 8.5, fill=s["base"], stroke=s["stroke"], sw=1.15, role="detail"))
    elif mode == "lactobacilli":
        # Normal pyknotic nucleus + rod-shaped lactobacilli bacilli
        els.append(kit.circle(56, 62, 4.2, fill=p["stroke"], stroke="none"))
        for bx, by, ang in ((34, 78, 25), (46, 88, -15), (74, 80, 40), (84, 72, -30), (66, 92, 10)):
            els.append(kit.rect(bx, by, 9, 2.6, rx=1.2, fill=s["base"], stroke=s["stroke"], sw=0.9, transform=f"rotate({ang} {bx} {by})"))
    else:
        nr = 4.0 if mode == "superficial" else 7.2
        els.append(kit.circle(56, 62, nr, fill=p["stroke"], stroke="none"))
        els.append(kit.circle(82, 50, nr * 0.85, fill=s["stroke"], stroke="none"))
    els.append(kit.circle(40, 84, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95))
    return els


# ===========================================================================
# GROUP B: MALE REPRODUCTIVE BIOLOGY, SPERMATOGENESIS & ANDROLOGY (8-11)
# ===========================================================================

def r08_seminiferous_tubule(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Seminiferous tubule cross-section: basal lamina, Sertoli BTB, radial spermatogenesis, Leydig cells."""
    mode = cfg.get("mode", "complete")
    rot = cfg.get("rot", 0.0)
    els: List[str] = []

    # Outer peritubular myoid & basal lamina ring
    els.append(kit.circle(64, 64, 44, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.circle(64, 64, 39, fill=p["tint"], stroke=p["shade"], sw=1.1, role="detail"))

    # Blood-testis barrier (Sertoli tight junction ring)
    els.append(_dashed_ellipse(64, 64, 30, 30, stroke=s["stroke"], sw=1.15, dash="3.5 2"))

    # Radial Sertoli columns
    sertoli_cmds = []
    for i in range(6):
        a = math.radians(rot + i * 60)
        sertoli_cmds.append(f"M {kit.fmt(64 + 38*math.cos(a))} {kit.fmt(64 + 38*math.sin(a))} L {kit.fmt(64 + 16*math.cos(a))} {kit.fmt(64 + 16*math.sin(a))}")
    els.append(kit.path(" ".join(sertoli_cmds), fill="none", stroke=p["shade"], sw=1.1, role="detail"))

    # Basal spermatogonia ring
    if mode != "sertoli_only":
        els.append(_ring_cells(64, 64, 34.5, 12, 3.0, p["base"], p["stroke"], start_deg=rot + 15))
    # Adluminal primary spermatocytes
    if mode in ("complete", "meiotic_arrest", "btb_highlight", "leydig_focus"):
        els.append(_ring_cells(64, 64, 24.5, 10, 3.3, s["tint"], s["stroke"], start_deg=rot))
    # Round spermatids + luminal spermatozoa tails
    els.append(kit.circle(64, 64, 15.5, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))
    if mode in ("complete", "btb_highlight", "leydig_focus"):
        els.append(_ring_cells(64, 64, 17.5, 8, 2.2, s["base"], s["stroke"], start_deg=rot + 22))
        tail_cmds = []
        for i in range(6):
            a = math.radians(rot + i * 60 + 20)
            x0, y0 = 64 + 13 * math.cos(a), 64 + 13 * math.sin(a)
            x1, y1 = 64 + 4 * math.cos(a + 0.5), 64 + 4 * math.sin(a + 0.5)
            tail_cmds.append(f"M {kit.fmt(x0)} {kit.fmt(y0)} Q 64 64 {kit.fmt(x1)} {kit.fmt(y1)}")
        els.append(kit.path(" ".join(tail_cmds), fill="none", stroke=p["stroke"], sw=0.95, role="detail"))

    # Interstitial Leydig cell cluster at bottom-right corner
    els.append(kit.circle(103, 99, 7.5, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
    els.append(_batch_circles([(101, 97, 2.2), (106, 101, 2.0), (100, 103, 1.8)], fill=s["base"], stroke="none"))
    # Interstitial capillary at top-left
    els.append(kit.circle(24, 26, 5.5, fill=s["base"], stroke=s["stroke"], sw=1.1, role="detail"))
    els.append(kit.circle(24, 26, 2.2, fill=WHITE, stroke="none"))
    return els


def r09_sperm_ultrastructure(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Spermatozoon ultrastructure: acrosome, nucleus, helical mitochondrial midpiece, principal/end piece + variants."""
    variant = cfg.get("variant", "normal")
    els: List[str] = []

    if variant == "dna_fragmentation":
        # Sperm head with B-DNA double helix inset
        els.append(kit.ellipse(38, 64, 18, 12, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path("M 20 64 A 18 12 0 0 1 38 52 L 38 76 A 18 12 0 0 1 20 64 Z", fill=s["tint"], stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(kit.circle(44, 64, 4.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.extend(kit.bdna_helix(56, 64, 108, 64, amp=11, turns=2.2, p=p))
        els.append(kit.line(78, 50, 84, 78, stroke=s["stroke"], sw=1.35, role="detail"))
        els.append(kit.circle(81, 64, 2.4, fill=s["base"], stroke=s["stroke"], sw=0.9))
        return els

    # Head center at (30, 64)
    if variant == "globozoospermia":
        # Round head lacking acrosome
        els.append(kit.circle(32, 64, 12, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(32, 64, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    elif variant == "macrocephaly":
        els.append(kit.ellipse(34, 64, 17, 13, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.ellipse(36, 64, 11, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    else:
        # Normal oval pyriform head + acrosomal cap
        els.append(kit.ellipse(31, 64, 13.5, 8.8, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        if variant != "acrosome_reacted":
            els.append(kit.path("M 18 64 A 13.5 8.8 0 0 1 33 55.3 Q 29 64 33 72.7 A 13.5 8.8 0 0 1 18 64 Z", fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        else:
            # Vesiculated / exocytosing acrosome dots
            els.append(_batch_circles([(19, 56, 2.0), (16, 64, 2.2), (19, 72, 2.0), (24, 52, 1.8), (24, 76, 1.8)], fill=s["base"], stroke=s["stroke"], sw=0.9))

    # Neck / centriole + annulus
    els.append(kit.rect(44, 60.5, 5, 7, rx=1.5, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
    els.append(kit.circle(46.5, 64, 1.6, fill=WHITE, stroke="none"))

    # Mitochondrial helical midpiece
    mid_y = 64
    els.append(kit.rect(49, mid_y - 4.5, 22, 9, rx=3, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    coil_cmds = []
    for mx in (52, 56, 60, 64, 68):
        coil_cmds.append(f"M {mx} {mid_y - 4.2} L {mx + 2} {mid_y + 4.2}")
    els.append(kit.path(" ".join(coil_cmds), fill="none", stroke=s["stroke"], sw=1.05, role="detail"))
    els.append(kit.line(71, mid_y - 4.5, 71, mid_y + 4.5, stroke=p["stroke"], sw=1.3, role="detail"))

    # Flagellum tail (normal wave, hyperactivated high-amp, double tail, coiled tail, bent midpiece)
    if variant == "double_tail":
        els.append(kit.path(_wavy_line(71, 61, 111, 50, amp=4.5, waves=1.8), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path(_wavy_line(71, 67, 111, 78, amp=4.5, waves=1.8, phase=1.2), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    elif variant == "coiled_tail":
        els.append(kit.path("M 71 64 C 98 64 106 42 88 42 C 74 42 74 82 94 82 C 108 82 108 62 96 62", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    elif variant == "hyperactivated":
        els.append(kit.path(_wavy_line(71, 64, 110, 64, amp=14.0, waves=1.6, phase=cfg.get("phase", 0.0)), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(kit.path(_wavy_line(71, 64, 110, 64, amp=14.0, waves=1.6, phase=cfg.get("phase", 0.0) + 1.5), fill="none", stroke=p["base"], sw=1.0, role="detail", dash="2.5 2"))
    else:
        amp = cfg.get("amp", 7.5)
        waves = cfg.get("waves", 1.8)
        els.append(kit.path(_wavy_line(71, 64, 112, 64, amp=amp, waves=waves, phase=cfg.get("phase", 0.0)), fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Axoneme core line
        els.append(kit.line(49, 64, 71, 64, stroke=p["shade"], sw=0.95, role="detail"))
    return els


def r10_male_reproductive_tract(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Testis, epididymis, vas deferens, prostate zones, seminal vesicle + clinical variants."""
    mode = cfg.get("mode", "testis_epididymis")
    els: List[str] = []

    if mode == "prostate_zones":
        # Transverse/coronal prostate showing peripheral, central, transition zones & urethra
        els.append(kit.path("M 26 42 Q 64 20 102 42 Q 108 82 64 106 Q 20 82 26 42 Z", fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
        # Central zone
        els.append(kit.ellipse(64, 48, 22, 13, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        # Transition zone (enlarged in BPH)
        tz_r = 15 if cfg.get("bph") else 9
        els.append(kit.ellipse(54, 62, tz_r, tz_r * 0.8, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(kit.ellipse(74, 62, tz_r, tz_r * 0.8, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        # Prostatic urethra
        els.append(kit.ellipse(64, 62, 2.5 if cfg.get("bph") else 4.5, 7.5, fill=WHITE, stroke=p["stroke"], sw=1.1, role="detail"))
        if cfg.get("tumor_pz"):
            els.append(kit.circle(86, 78, 8.0, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
        # Capsule line + ejaculatory duct openings
        els.append(kit.path("M 34 86 Q 64 98 94 86", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        els.append(kit.circle(59, 48, 2.2, fill=WHITE, stroke=p["stroke"], sw=0.9))
        els.append(kit.circle(69, 48, 2.2, fill=WHITE, stroke=p["stroke"], sw=0.9))
        return els

    # Testis + Epididymis + Vas deferens
    # Testis oval + tunica albuginea inner contour
    els.append(kit.ellipse(54, 74, 22, 28, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.ellipse(54, 74, 18.5, 24.5, fill="none", stroke=p["shade"], sw=0.9, role="detail"))
    # Lobules / septa inside testis
    sept_cmds = []
    for y in (58, 68, 78, 88):
        sept_cmds.append(f"M 36 {y} Q 52 {y - 3} 68 {y}")
    els.append(kit.path(" ".join(sept_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
    # Rete testis
    els.append(kit.rect(66, 56, 6, 32, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
    # Epididymis (caput, corpus, cauda) hugging posterior border
    els.append(kit.path("M 54 44 Q 82 38 86 64 Q 88 92 72 102 Q 66 104 68 96 Q 78 88 78 66 Q 76 50 56 50 Z", fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
    # Vas deferens ascending
    els.append(kit.path("M 74 100 Q 98 96 98 62 L 98 22", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))

    # Clinical variants
    if mode == "varicocele":
        # Dilated tortuous pampiniform venous plexus
        els.append(kit.path(_wavy_line(86, 24, 82, 58, amp=5.0, waves=4.0), fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
        els.append(kit.path(_wavy_line(92, 26, 88, 56, amp=4.5, waves=3.5, phase=1.4), fill="none", stroke=s["base"], sw=1.35, role="detail"))
    elif mode == "hydrocele":
        # Fluid sac surrounding testis
        els.append(_dashed_ellipse(54, 74, 30, 34, stroke=s["base"], sw=1.4, dash="4 2", role="contour"))
        els.append(_batch_circles([(30, 62, 2.0), (28, 78, 2.2), (42, 104, 2.0)], fill=s["tint"], stroke=s["stroke"], sw=0.9))
    elif mode == "vasectomy":
        # Interruption gap + clips on vas deferens
        els.append(kit.rect(94, 42, 8, 5, rx=1, fill=s["base"], stroke=s["stroke"], sw=1.1))
        els.append(kit.rect(94, 54, 8, 5, rx=1, fill=s["base"], stroke=s["stroke"], sw=1.1))
        els.append(kit.line(91, 49, 105, 52, stroke=s["stroke"], sw=1.3))
    elif mode == "torsion":
        # Twisted spermatic cord spiral
        els.append(kit.path("M 54 22 Q 72 30 50 38 Q 72 44 54 48", fill="none", stroke=s["stroke"], sw=1.55, role="contour"))
        els.append(_arrow(40, 32, 66, 32, s["stroke"], sw=1.2))
    else:
        # Spermatic vessels
        els.append(kit.line(54, 22, 54, 46, stroke=s["base"], sw=1.2, role="detail"))
        els.append(kit.line(60, 22, 60, 46, stroke=p["shade"], sw=1.1, role="detail"))
    return els


def r11_sperm_axoneme_cross(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """9+2 flagellar axoneme cross-section: 9 microtubule doublets, dynein arms, radial spokes, central pair, ODF."""
    defect = cfg.get("defect", "normal")
    rot = cfg.get("rot", -90.0)
    els: List[str] = []

    # Plasma membrane & fibrous sheath
    els.append(kit.circle(64, 64, 44, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.circle(64, 64, 38, fill=WHITE, stroke=p["shade"], sw=1.05, role="detail"))

    # 9 outer microtubule doublets (A & B tubules) + dynein arms + radial spokes
    spoke_cmds = []
    dynein_cmds = []
    a_pts = []
    b_pts = []
    odf_pts = []
    for i in range(9):
        ang = math.radians(rot + 360.0 * i / 9.0)
        ca, sa = math.cos(ang), math.sin(ang)
        tx, ty = -sa, ca
        ax, ay = 64 + 25 * ca, 64 + 25 * sa
        bx, by = ax + 3.4 * tx, ay + 3.4 * ty
        a_pts.append((ax, ay, 3.0))
        b_pts.append((bx, by, 2.5))
        if cfg.get("show_odf", True):
            odf_pts.append((64 + 33.5 * ca, 64 + 33.5 * sa, 2.3))
        if defect != "radial_spoke_defect":
            spoke_cmds.append(f"M {kit.fmt(ax - 3*ca)} {kit.fmt(ay - 3*sa)} L {kit.fmt(64 + 10*ca)} {kit.fmt(64 + 10*sa)}")
        if defect not in ("oda_defect", "both_dynein_defect"):
            dynein_cmds.append(f"M {kit.fmt(ax + 1.5*ca)} {kit.fmt(ay + 1.5*sa)} L {kit.fmt(ax + 4.5*ca - 3.5*tx)} {kit.fmt(ay + 4.5*sa - 3.5*ty)}")
        if defect not in ("ida_defect", "both_dynein_defect"):
            dynein_cmds.append(f"M {kit.fmt(ax - 1.5*ca)} {kit.fmt(ay - 1.5*sa)} L {kit.fmt(ax - 2.5*ca - 3.5*tx)} {kit.fmt(ay - 2.5*sa - 3.5*ty)}")

    if spoke_cmds:
        els.append(kit.path(" ".join(spoke_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
    if dynein_cmds:
        els.append(kit.path(" ".join(dynein_cmds), fill="none", stroke=s["stroke"], sw=1.15, role="detail"))
    els.append(_batch_circles(b_pts, fill=p["tint"], stroke=p["stroke"], sw=1.0))
    els.append(_batch_circles(a_pts, fill=p["base"], stroke=p["stroke"], sw=1.05))
    if odf_pts:
        els.append(_batch_circles(odf_pts, fill=s["base"], stroke=s["stroke"], sw=0.95))

    # Central pair (9+2 vs 9+0 immotile cilia)
    if defect != "central_pair_absent":
        els.append(kit.ellipse(64, 64, 9.5, 6.5, fill=s["tint"], stroke=s["stroke"], sw=1.0, role="detail"))
        els.append(kit.circle(60.5, 64, 3.1, fill=s["base"], stroke=s["stroke"], sw=1.05))
        els.append(kit.circle(67.5, 64, 3.1, fill=s["base"], stroke=s["stroke"], sw=1.05))
    else:
        els.append(_dashed_ellipse(64, 64, 8.0, 8.0, stroke=s["shade"], sw=1.0, dash="2.5 2"))
        els.append(kit.circle(64, 64, 3.0, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
        els.append(kit.circle(64, 64, 20.5, fill="none", stroke=p["tint"], sw=0.95, role="detail"))
    return els


# ===========================================================================
# GROUP C: PLACENTAL MEDICINE, EMBRYOLOGY & FETAL CIRCULATION (12-17)
# ===========================================================================

def r12_placental_anatomy_disc(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Placental disc cross-section: umbilical cord, chorionic plate, cotyledons, intervillous space, decidua."""
    variant = cfg.get("variant", "normal")
    cord_x = cfg.get("cord_x", 64.0)
    els: List[str] = []

    # Maternal myometrium + decidua basalis base
    els.append(kit.path("M 18 92 Q 64 102 110 92 L 110 108 L 18 108 Z", fill=TISSUE_MID, stroke=p["stroke"], sw=1.35, role="contour"))
    # Placental disc body (intervillous blood lake)
    els.append(kit.path("M 20 56 Q 64 44 108 56 Q 112 78 104 92 Q 64 100 24 92 Q 16 78 20 56 Z", fill=s["tint"], stroke=s["stroke"], sw=1.45, role="contour"))
    # Chorionic plate & amnion roof
    els.append(kit.path("M 20 56 Q 64 44 108 56", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))

    # Umbilical cord insertion (central, marginal/battledore, velamentous)
    els.append(kit.path(f"M {kit.fmt(cord_x - 6)} 18 Q {kit.fmt(cord_x - 3)} 34 {kit.fmt(cord_x - 5)} 50 L {kit.fmt(cord_x + 5)} 50 Q {kit.fmt(cord_x + 3)} 34 {kit.fmt(cord_x + 6)} 18", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.path(f"M {kit.fmt(cord_x - 2)} 19 Q {kit.fmt(cord_x + 2)} 34 {kit.fmt(cord_x - 1)} 49", fill="none", stroke=s["stroke"], sw=1.05, role="detail"))

    # Cotyledon villous trees branching from chorionic plate
    tree_cmds = []
    for cx in (36, 64, 92):
        tree_cmds.append(f"M {cx} 54 L {cx} 74 M {cx} 62 L {cx - 9} 78 M {cx} 62 L {cx + 9} 78 M {cx - 5} 70 L {cx - 11} 84 M {cx + 5} 70 L {cx + 11} 84")
    els.append(kit.path(" ".join(tree_cmds), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    # Placental septa dividing cotyledons
    els.append(kit.path("M 50 94 L 50 74 M 78 94 L 78 74", fill="none", stroke=s["shade"], sw=1.15, role="detail"))

    # Maternal spiral artery jets entering intervillous space
    for ax in (32, 60, 88):
        els.append(_arrow(ax, 105, ax, 88, s["stroke"], sw=1.1, head=3.0))

    # Pathology overlays
    if variant == "abruption":
        # Retroplacental clot separating basal plate
        els.append(kit.ellipse(42, 95, 18, 7.5, fill=s["shade"], stroke=s["stroke"], sw=1.25, role="contour"))
    elif variant in ("accreta", "percreta"):
        # Trophoblast invading deep into myometrium
        depth = 107 if variant == "percreta" else 101
        els.append(kit.path(f"M 52 92 L 56 {depth} L 64 95 L 72 {depth} L 76 92", fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    elif variant == "previa":
        # Cervical os covered by lower placental margin
        els.append(kit.path("M 56 108 L 56 100 Q 64 96 72 100 L 72 108", fill=WHITE, stroke=p["stroke"], sw=1.2, role="detail"))
    return els


def r13_chorionic_villus_section(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Chorionic villus cross-section: syncytiotrophoblast, cytotrophoblast, Hofbauer cell, fetal capillaries."""
    stage = cfg.get("stage", "term_villus")
    rot = cfg.get("rot", 0.0)
    els: List[str] = []

    # Outer syncytiotrophoblast layer with microvillous brush border
    els.append(kit.path(_blob_path(64, 64, 42, 39, lobes=14, amp=0.05, phase=rot), fill=p["base"], stroke=p["stroke"], sw=1.5, role="contour"))
    # Syncytial nuclei ring
    els.append(_ring_cells(64, 64, 35.5, 10, 2.0, p["stroke"], "none", start_deg=rot))

    # Inner villous mesenchymal stroma
    els.append(kit.ellipse(64, 64, 31, 29, fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.1, role="detail"))

    # Cytotrophoblast (Langhans) cells: continuous in first trimester, sparse at term
    if stage == "first_trimester":
        els.append(_ring_cells(64, 64, 28.5, 12, 3.2, p["tint"], p["stroke"], start_deg=rot + 12))
    elif stage != "fibrinoid":
        els.append(_ring_cells(64, 64, 28.5, 4, 2.8, p["tint"], p["stroke"], start_deg=rot + 30))

    # Fetal capillaries (peripheral vasculosyncytial in term, central in 1st trimester)
    cap_r = 17.5 if stage != "first_trimester" else 9.0
    cap_centers = [
        (64 + cap_r * math.cos(math.radians(rot + 30)), 64 + cap_r * math.sin(math.radians(rot + 30))),
        (64 + cap_r * math.cos(math.radians(rot + 155)), 64 + cap_r * math.sin(math.radians(rot + 155))),
        (64 + cap_r * math.cos(math.radians(rot + 275)), 64 + cap_r * math.sin(math.radians(rot + 275))),
    ]
    for cx, cy in cap_centers:
        els.append(kit.circle(cx, cy, 8.2, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
        els.append(kit.circle(cx + 1.2, cy - 0.8, 3.0, fill=s["base"], stroke=s["stroke"], sw=0.9))

    # Hofbauer fetal macrophage in stroma
    hx, hy = 62, 66
    els.append(kit.path(_blob_path(hx, hy, 7.5, 6.2, lobes=6, amp=0.16, phase=0.5), fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(kit.circle(hx, hy, 2.5, fill=p["stroke"], stroke="none"))

    # Pathology overlays
    if stage == "syncytial_knots":
        # Clustered Tenney-Parker syncytial knots on surface
        els.append(_batch_circles([(98, 42, 4.2), (102, 48, 3.8), (28, 86, 4.0)], fill=p["stroke"], stroke=p["stroke"], sw=0.95))
    elif stage == "fibrinoid":
        # Perivillous fibrinoid deposition plaque
        els.append(kit.path("M 84 30 Q 110 46 104 78 Q 92 70 90 50 Z", fill=s["shade"], stroke=s["stroke"], sw=1.15, role="detail"))
    elif stage == "villitis":
        # Lymphocytic/macrophage infiltrate dots
        els.append(_batch_circles([(54, 54, 2.2), (68, 52, 2.2), (74, 68, 2.2), (56, 74, 2.2), (64, 58, 2.0)], fill=s["stroke"], stroke="none"))
    return els


def r14_spiral_artery_remodeling(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Maternal spiral artery remodeling: normal wide EVT-invaded funnel vs preeclampsia shallow invasion."""
    mode = cfg.get("mode", "normal_remodeled")
    els: List[str] = []

    # Decidua / myometrium tissue backdrop + stromal cells
    els.append(kit.rect(18, 20, 92, 88, rx=6, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.line(18, 66, 110, 66, stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
    els.append(kit.circle(26, 84, 3.2, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))
    els.append(kit.circle(102, 84, 3.2, fill=p["tint"], stroke=p["shade"], sw=0.95, role="detail"))

    if mode == "normal_remodeled":
        # Wide low-resistance funnel lumen
        els.append(kit.path("M 48 108 L 46 68 Q 40 40 28 20 L 100 20 Q 88 40 82 68 L 80 108 Z", fill=s["tint"], stroke=s["stroke"], sw=1.5, role="contour"))
        # Invading extravillous trophoblasts (EVTs) replacing endothelium
        els.append(_batch_circles([(36, 32, 3.6), (44, 48, 3.5), (46, 66, 3.4), (92, 32, 3.6), (84, 48, 3.5), (82, 66, 3.4)], fill=p["base"], stroke=p["stroke"], sw=1.0))
        # High-volume gentle laminar flow arrows
        els.append(_arrow(56, 96, 54, 34, s["stroke"], sw=1.25))
        els.append(_arrow(72, 96, 74, 34, s["stroke"], sw=1.25))
    elif mode == "preeclampsia_shallow":
        # Narrow high-resistance constricted artery with retained thick smooth muscle
        els.append(kit.path("M 50 108 L 50 20 L 78 20 L 78 108 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.path("M 58 108 L 58 20 L 70 20 L 70 108 Z", fill=s["tint"], stroke=s["stroke"], sw=1.4, role="contour"))
        # Retained smooth muscle rings
        sm_cmds = []
        for y in (36, 48, 60, 72, 84, 96):
            sm_cmds.append(f"M 51 {y} L 57 {y} M 71 {y} L 77 {y}")
        els.append(kit.path(" ".join(sm_cmds), fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        # Shallow EVTs arrested at superficial decidua
        els.append(_batch_circles([(42, 26, 3.2), (86, 26, 3.2), (38, 34, 3.0), (90, 34, 3.0)], fill=p["base"], stroke=p["stroke"], sw=0.95))
        # High-velocity turbulent jet arrow
        els.append(_arrow(64, 98, 64, 28, s["stroke"], sw=1.45))
        if cfg.get("atherosis"):
            els.append(_batch_circles([(60, 52, 2.8), (68, 56, 2.8), (61, 62, 2.5)], fill=s["base"], stroke=s["stroke"], sw=0.9))
    else:
        # Side-by-side comparison or angiogenic sFlt-1/PlGF balance
        els.append(kit.path("M 32 106 L 30 62 Q 26 38 22 22 L 56 22 Q 52 38 48 62 L 46 106 Z", fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(kit.path("M 78 106 L 78 22 L 94 22 L 94 106 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.path("M 83 106 L 83 22 L 89 22 L 89 106 Z", fill=s["base"], stroke=s["stroke"], sw=1.1, role="detail"))
        els.append(_arrow(39, 96, 39, 32, s["stroke"], sw=1.2))
        els.append(_arrow(86, 96, 86, 32, s["stroke"], sw=1.2))
        els.append(_batch_circles([(28, 38, 2.8), (50, 38, 2.8), (74, 28, 2.6), (98, 28, 2.6)], fill=p["base"], stroke=p["stroke"], sw=0.95))
    return els


def r15_fetal_circulation_shunts(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Fetal circulation 3 shunts: ductus venosus, foramen ovale, ductus arteriosus + umbilical vessels."""
    focus = cfg.get("focus", "all_shunts")
    els: List[str] = []

    # Fetal heart (4 chambers) at upper center
    els.append(kit.rect(44, 24, 40, 34, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.line(64, 24, 64, 58, stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(kit.line(44, 41, 84, 41, stroke=p["stroke"], sw=1.1, role="detail"))

    # Shunt 1: Foramen ovale (RA -> LA opening)
    fo_fill = s["base"] if focus in ("foramen_ovale", "all_shunts") else WHITE
    els.append(kit.circle(64, 33, 4.2, fill=fo_fill, stroke=s["stroke"], sw=1.15, role="detail"))

    # Aortic arch & pulmonary trunk + Shunt 2: Ductus arteriosus
    els.append(kit.path("M 74 24 Q 74 16 86 18 Q 98 20 98 44 L 98 86", fill="none", stroke=s["stroke"], sw=1.5, role="contour"))
    els.append(kit.path("M 54 24 Q 54 17 72 20", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    da_sw = 1.65 if focus == "ductus_arteriosus" else 1.3
    els.append(kit.line(70, 20, 84, 22, stroke=s["base"], sw=da_sw, role="contour"))
    if focus == "ductus_arteriosus":
        els.append(kit.circle(77, 21, 3.8, fill=s["tint"], stroke=s["stroke"], sw=1.15))

    # Liver + Shunt 3: Ductus venosus bypassing sinusoids
    els.append(kit.path("M 24 68 Q 36 62 56 68 L 52 84 Q 34 86 24 78 Z", fill=TISSUE_MID, stroke=p["stroke"], sw=1.3, role="contour"))
    # Umbilical vein (oxygenated) rising from placenta -> ductus venosus -> IVC -> RA
    els.append(kit.path("M 42 100 L 42 82 Q 48 74 52 58", fill="none", stroke=s["stroke"], sw=1.5, role="contour"))
    if focus == "ductus_venosus":
        els.append(kit.circle(46, 74, 4.2, fill=s["base"], stroke=s["stroke"], sw=1.15))

    # Placenta oval at bottom
    els.append(kit.ellipse(64, 104, 32, 8.5, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
    # Paired umbilical arteries returning from descending aorta to placenta
    els.append(kit.path("M 98 86 Q 96 98 84 102 M 94 86 Q 90 96 78 100", fill="none", stroke=p["shade"], sw=1.25, role="detail"))

    # Directional flow arrow
    els.append(_arrow(42, 94, 42, 85, s["stroke"], sw=1.1, head=3.0))
    els.append(_arrow(98, 52, 98, 66, p["stroke"], sw=1.1, head=3.0))
    return els


def r16_umbilical_cord_cross(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Umbilical cord cross-section: amnion, Wharton's jelly, 2 muscular arteries + 1 wide vein (or SUA)."""
    variant = cfg.get("variant", "normal_3vessel")
    rot = cfg.get("rot", 0.0)
    els: List[str] = []

    # Amniotic epithelium outer membrane & Wharton's jelly mucoid matrix
    els.append(kit.circle(64, 64, 43, fill=p["tint"], stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(kit.circle(64, 64, 39, fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.0, role="detail"))

    # Large thin-walled umbilical vein (bottom)
    vx, vy = 64 + 14 * math.sin(math.radians(rot)), 78 - 2 * math.cos(math.radians(rot))
    els.append(kit.ellipse(vx, vy, 15, 11, fill=s["tint"], stroke=s["stroke"], sw=1.4, role="contour"))
    els.append(kit.ellipse(vx, vy, 11.5, 7.8, fill=WHITE, stroke=s["shade"], sw=1.0, role="detail"))

    # Thick-walled muscular umbilical arteries (2 normal, 1 in SUA)
    art_positions = [(46, 48), (82, 48)] if variant != "single_artery" else [(64, 46)]
    for ax, ay in art_positions:
        els.append(kit.circle(ax, ay, 11.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Stellate contracted arterial lumen
        lumen = kit.path(_blob_path(ax, ay, 5.2, 4.8, lobes=5, amp=0.22, phase=rot), fill=WHITE if variant != "thrombosis" else s["shade"], stroke=p["stroke"], sw=1.05, role="detail")
        els.append(lumen)

    # Wharton's jelly mesenchymal stromal fibroblasts + collagen fibers
    els.append(_batch_circles([(34, 68, 2.0), (94, 68, 2.0), (64, 30, 2.0), (64, 60, 2.2)], fill=p["shade"], stroke="none"))
    els.append(kit.path("M 30 56 Q 38 72 48 84 M 98 56 Q 90 72 80 84", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    if variant == "allantoic_remnant":
        els.append(kit.circle(64, 60, 4.2, fill=s["base"], stroke=s["stroke"], sw=1.05))
    elif variant == "cord_compression":
        els.append(_arrow(16, 64, 24, 64, s["stroke"], sw=1.3))
        els.append(_arrow(112, 64, 104, 64, s["stroke"], sw=1.3))
    return els


def r17_embryo_implantation_gastrula(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Early embryogenesis: implantation, bilaminar disc, trilaminar gastrulation, neurulation & somites."""
    stage = cfg.get("stage", "trilaminar")
    els: List[str] = []

    if stage == "neurulation":
        # Transverse neural plate -> neural groove -> neural tube + notochord + somites
        els.append(kit.path("M 18 46 Q 42 44 52 46 Q 64 56 76 46 Q 86 44 110 46 L 110 102 L 18 102 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
        # Surface ectoderm
        els.append(kit.path("M 18 44 Q 44 42 54 44 M 74 44 Q 84 42 110 44", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        # Closed or folding neural tube
        els.append(kit.ellipse(64, 58, 10, 12, fill=p["base"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.ellipse(64, 58, 4.2, 6.5, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))
        # Neural crest cells migrating laterally
        els.append(_batch_circles([(48, 48, 2.6), (80, 48, 2.6), (42, 54, 2.3), (86, 54, 2.3)], fill=s["base"], stroke=s["stroke"], sw=0.95))
        # Notochord
        els.append(kit.circle(64, 78, 5.2, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
        # Paraxial somites
        els.append(kit.ellipse(38, 72, 11, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(kit.ellipse(90, 72, 11, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Endoderm gut roof
        els.append(kit.path("M 20 94 Q 64 88 108 94", fill="none", stroke=s["stroke"], sw=1.4, role="contour"))
        return els

    if stage == "bilaminar":
        # Spherical chorionic cavity with amniotic cavity, epiblast, hypoblast, yolk sac
        els.append(kit.circle(64, 64, 44, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.circle(64, 64, 39, fill=WHITE, stroke=p["shade"], sw=0.95, role="detail"))
        els.append(kit.path("M 36 58 A 28 24 0 0 1 92 58 Z", fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(kit.path("M 36 68 A 28 24 0 0 0 92 68 Z", fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
        # Epiblast columnar bar + hypoblast cuboidal bar
        els.append(kit.rect(36, 56, 56, 6, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(kit.rect(36, 63, 56, 5.5, rx=2, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(_batch_circles([(44, 59, 1.4), (56, 59, 1.4), (68, 59, 1.4), (80, 59, 1.4)], fill=WHITE, stroke="none"))
        els.append(kit.line(64, 20, 64, 34, stroke=p["shade"], sw=1.0, role="detail"))
        return els

    # Trilaminar gastrulation disc (ectoderm, ingressing mesoderm through primitive streak, endoderm)
    els.append(kit.rect(20, 32, 88, 16, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.rect(20, 56, 88, 16, rx=4, fill=s["base"], stroke=s["stroke"], sw=1.4, role="contour"))
    els.append(kit.rect(20, 80, 88, 16, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Primitive streak ingression arrows
    els.append(_arrow(64, 20, 64, 54, s["stroke"], sw=1.35))
    els.append(_arrow(60, 64, 34, 64, WHITE, sw=1.15))
    els.append(_arrow(68, 64, 94, 64, WHITE, sw=1.15))
    # Primitive node highlight + lateral mesoderm markers
    els.append(kit.circle(64, 40, 4.5, fill=s["tint"], stroke=s["stroke"], sw=1.15))
    els.append(kit.circle(32, 88, 2.2, fill=p["stroke"], stroke="none"))
    els.append(kit.circle(96, 88, 2.2, fill=p["stroke"], stroke="none"))
    return els


# ===========================================================================
# GROUP D: OPHTHALMOLOGY — ANATOMY, OPTICS, RETINA & PATHOLOGY (18-26)
# ===========================================================================

def r18_sagittal_eye_globe(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Sagittal eye cross-section: cornea, anterior chamber, iris, lens, vitreous, retina, fovea, optic nerve."""
    variant = cfg.get("variant", "normal")
    els: List[str] = []

    # Optic nerve exiting posteriorly (right)
    els.append(kit.path("M 96 54 L 112 52 L 112 76 L 96 74 Z", fill=TISSUE_MID, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.line(98, 64, 111, 64, stroke=s["stroke"], sw=1.05, role="detail"))

    # Sclera outer globe + protruding anterior cornea (left)
    els.append(kit.path("M 36 32 A 36 36 0 1 1 36 96 Q 16 82 16 64 Q 16 46 36 32 Z", fill=WHITE, stroke=p["stroke"], sw=1.55, role="contour"))
    # Choroid & retina inner lining
    els.append(kit.path("M 40 37 A 31 31 0 1 1 40 91", fill="none", stroke=s["base"], sw=1.6, role="detail"))
    els.append(kit.path("M 43 40 A 28 28 0 1 1 43 88", fill="none", stroke=p["base"], sw=1.35, role="detail"))

    # Iris leaflets (superior & inferior) + pupil gap
    els.append(kit.path("M 36 35 L 36 53", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
    els.append(kit.path("M 36 75 L 36 93", fill="none", stroke=p["stroke"], sw=1.65, role="contour"))
    # Ciliary body & zonular fibers
    els.append(kit.line(38, 40, 44, 48, stroke=p["shade"], sw=0.95, role="detail"))
    els.append(kit.line(38, 88, 44, 80, stroke=p["shade"], sw=0.95, role="detail"))

    # Crystalline lens (or IOL / cataract)
    if variant == "iol":
        els.append(kit.ellipse(45, 64, 4.5, 11, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(kit.path("M 45 53 Q 39 46 43 40 M 45 75 Q 51 82 47 88", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    else:
        lens_fill = s["tint"] if variant == "cataract" else p["tint"]
        els.append(kit.ellipse(45, 64, 7.5, 15, fill=lens_fill, stroke=p["stroke"], sw=1.35, role="contour"))

    # Foveal pit / macula indicator
    els.append(kit.circle(94, 58, 2.5, fill=s["base"], stroke=s["stroke"], sw=0.95))

    # Clinical overlays
    if variant == "hyphema":
        els.append(kit.path("M 20 74 L 35 74 L 35 90 Q 24 85 20 74 Z", fill=s["base"], stroke=s["stroke"], sw=1.05))
    elif variant == "detachment":
        els.append(kit.path("M 66 36 Q 74 56 92 54", fill="none", stroke=s["stroke"], sw=1.55, role="contour"))
        els.append(kit.path("M 66 36 Q 74 56 92 54 A 28 28 0 0 0 66 36 Z", fill=s["tint"], stroke="none"))
    elif variant == "melanoma":
        els.append(kit.ellipse(76, 82, 11, 7.5, fill=s["shade"], stroke=s["stroke"], sw=1.25, role="contour"))
    elif variant == "vitrectomy":
        els.append(kit.line(28, 30, 74, 62, stroke=s["stroke"], sw=1.4, role="contour"))
        els.append(kit.circle(74, 62, 2.5, fill=s["base"], stroke="none"))
    elif variant == "cupping":
        els.append(kit.path("M 95 58 Q 103 64 95 70", fill=WHITE, stroke=s["stroke"], sw=1.35, role="contour"))
    elif cfg.get("axis_ray"):
        els.append(kit.line(16, 64, 92, 64, stroke=s["base"], sw=1.0, role="detail", dash="3 2"))
    return els


def r19_cornea_five_layers(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Corneal 5-layer histology (epithelium, Bowman's, stroma, Descemet's, endothelium) + precorneal tear film."""
    mode = cfg.get("mode", "normal_5layers")
    els: List[str] = []

    if mode == "keratoconus":
        # Cone-shaped corneal ectasia & central stromal thinning
        els.append(kit.path("M 18 82 Q 44 68 64 32 Q 84 68 110 82 L 110 96 Q 82 82 64 56 Q 46 82 18 96 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path("M 22 86 Q 46 72 64 42 Q 82 72 106 86", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        els.append(kit.path("M 22 90 Q 48 78 64 49 Q 80 78 106 90", fill="none", stroke=s["stroke"], sw=1.05, role="detail", dash="3 2"))
        els.append(_arrow(64, 18, 64, 29, s["stroke"], sw=1.25))
        els.append(kit.line(18, 104, 110, 104, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(kit.line(58, 50, 58, 62, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(kit.line(70, 50, 70, 62, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(_batch_circles([(54, 48, 1.8), (64, 42, 2.0), (74, 48, 1.8)], fill=s["base"], stroke="none"))
        return els

    # Precorneal tear film (lipid / aqueous / mucin wavy band at top)
    els.append(kit.path("M 18 22 Q 42 18 64 22 Q 86 26 110 22 L 110 29 L 18 29 Z", fill=s["tint"], stroke=s["stroke"], sw=1.1, role="detail"))
    # 1. Stratified squamous corneal epithelium
    els.append(kit.rect(18, 29, 92, 16, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(_batch_circles([(28 + i * 14, 37, 2.1) for i in range(6)], fill=WHITE, stroke="none"))
    # 2. Bowman's acellular layer
    els.append(kit.rect(18, 45, 92, 6, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
    # 3. Corneal stroma (orthogonal collagen lamellae + flat keratocytes)
    els.append(kit.rect(18, 51, 92, 36, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    for ly in (58, 66, 74, 81):
        els.append(kit.line(21, ly, 107, ly, stroke=p["shade"], sw=0.95, role="detail"))
    for kx, ky in ((38, 62), (76, 62), (56, 70), (34, 78), (84, 78)):
        els.append(kit.ellipse(kx, ky, 5.5, 1.6, fill=p["stroke"], stroke="none"))
    # 4. Descemet's basement membrane
    els.append(kit.rect(18, 87, 92, 6, fill=s["tint"], stroke=s["stroke"], sw=1.05, role="detail"))
    # 5. Corneal endothelial monolayer (Na+/K+ ATPase pump cells)
    els.append(kit.rect(18, 93, 92, 12, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
    for ex in (33, 48, 64, 79, 94):
        els.append(kit.line(ex, 93, ex, 105, stroke=p["shade"], sw=1.0, role="detail"))

    # Pathology / surgical variants
    if mode == "fuchs_guttae":
        # Excrescences (guttae) bulging from Descemet's membrane into endothelium
        els.append(_batch_circles([(36, 94, 3.6), (58, 95, 4.0), (80, 94, 3.6), (96, 94, 3.2)], fill=s["base"], stroke=s["stroke"], sw=1.0))
    elif mode == "stromal_flap":
        # Refractive stromal flap hinge + laser bed
        els.append(kit.path("M 26 56 L 94 56 L 100 32", fill="none", stroke=s["stroke"], sw=1.45, role="contour", dash="3.5 2"))
    elif mode == "ulcer":
        # Epithelial & anterior stromal crater
        els.append(kit.path("M 46 29 Q 64 56 82 29 Z", fill=WHITE, stroke=s["stroke"], sw=1.35, role="contour"))
    elif mode == "dry_eye":
        # Disrupted tear film breakup gap
        els.append(kit.rect(52, 19, 24, 10, fill=WHITE, stroke=s["stroke"], sw=1.0, role="detail"))
    return els


def r20_aqueous_drainage_glaucoma(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Iridocorneal angle: cornea/sclera limbus, trabecular meshwork, Schlemm's canal, ciliary body, iris."""
    mode = cfg.get("mode", "open_angle")
    els: List[str] = []

    # Cornea-sclera outer arch (top-left to top-right)
    els.append(kit.path("M 18 54 Q 44 20 108 24 L 108 42 Q 52 38 28 66 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Schlemm's canal oval inside corneoscleral limbus
    els.append(kit.ellipse(68, 36, 10.5, 4.8, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
    # Collector channel / episcleral vein draining upward-right
    els.append(kit.path("M 77 34 Q 90 26 106 20", fill="none", stroke=s["stroke"], sw=1.3, role="detail"))

    # Trabecular meshwork porous triangle beneath Schlemm's canal
    els.append(kit.polygon([(52, 44), (82, 42), (76, 56)], fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(kit.path("M 58 44 L 74 52 M 64 43 L 78 49 M 60 49 L 76 44", fill="none", stroke=p["shade"], sw=0.95, role="detail"))

    # Ciliary body & ciliary processes (bottom-right)
    els.append(kit.path("M 80 56 L 108 44 L 108 106 L 86 106 Q 76 90 84 82 Q 74 74 82 66 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))

    # Iris leaf (open wide angle vs narrow/closed angle touching cornea)
    if mode == "angle_closure":
        els.append(kit.path("M 78 60 Q 52 46 22 66 L 22 78 Q 52 60 80 72 Z", fill=s["base"], stroke=s["stroke"], sw=1.45, role="contour"))
        # Blocked red X indicator at closed angle
        els.append(kit.path("M 52 48 L 60 56 M 60 48 L 52 56", fill="none", stroke=s["stroke"], sw=1.5, role="contour"))
    else:
        els.append(kit.path("M 80 68 Q 52 74 20 74 L 20 86 Q 52 86 80 80 Z", fill=s["base"], stroke=s["stroke"], sw=1.45, role="contour"))

    # Anterior lens curve at bottom-left
    els.append(kit.path("M 18 96 Q 48 88 74 108 L 18 108 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))

    # Aqueous humor flow path (ciliary body -> posterior chamber -> pupil -> anterior chamber -> trabecular meshwork)
    if mode == "migs_stent":
        els.append(kit.rect(62, 38, 12, 5, rx=2, fill=p["stroke"], stroke=p["stroke"], sw=1.0, transform="rotate(-25 68 40)"))
        els.append(_arrow(38, 66, 62, 44, s["stroke"], sw=1.3))
    elif mode == "uveoscleral":
        els.append(_arrow(48, 64, 94, 72, s["stroke"], sw=1.3))
        els.append(_arrow(78, 86, 102, 96, s["stroke"], sw=1.2))
    else:
        els.append(kit.path("M 82 88 Q 52 92 26 84 Q 20 74 36 62 Q 52 54 62 48", fill="none", stroke=s["stroke"], sw=1.25, role="detail", dash="3 2"))
        els.append(_arrow(56, 52, 65, 44, s["stroke"], sw=1.25))
    return els


def r21_ocular_ray_optics(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Refractive optics ray-tracing: emmetropia, myopia, hyperopia, astigmatism, corrective lenses."""
    mode = cfg.get("mode", "emmetropia")
    corr = cfg.get("corrective", "none")  # none, concave, convex, toric, pinhole
    els: List[str] = []

    # Eye globe outline shifted slightly right so incoming parallel rays & corrective lens fit on left
    els.append(kit.path("M 54 34 A 31 31 0 1 1 54 94 Q 38 80 38 64 Q 38 48 54 34 Z", fill=WHITE, stroke=p["stroke"], sw=1.45, role="contour"))
    # Retina posterior arc
    els.append(kit.path("M 66 35 A 28 28 0 0 1 66 93", fill="none", stroke=s["base"], sw=1.5, role="detail"))
    # Crystalline lens + iris aperture stops
    els.append(kit.ellipse(54, 64, 5.5, 13.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(kit.line(48, 38, 48, 50, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.line(48, 78, 48, 90, stroke=p["stroke"], sw=1.4, role="contour"))

    # Corrective lens at x=26 if specified
    if corr == "concave":
        els.append(kit.path("M 21 38 L 31 38 Q 27 64 31 90 L 21 90 Q 25 64 21 38 Z", fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    elif corr == "convex":
        els.append(kit.path("M 26 38 Q 33 64 26 90 Q 19 64 26 38 Z", fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    elif corr == "pinhole":
        els.append(kit.rect(24, 34, 4, 24, fill=p["stroke"], stroke="none"))
        els.append(kit.rect(24, 70, 4, 24, fill=p["stroke"], stroke="none"))

    # Focal point x coordinate
    if corr != "none":
        fx = 94.0
    else:
        fx = {"emmetropia": 94.0, "myopia": 78.0, "hyperopia": 106.0, "astigmatism": 82.0, "presbyopia": 104.0}.get(mode, 94.0)

    # Top & bottom incident parallel rays -> refracted to focal point
    els.append(kit.path(f"M 16 48 L 54 48 L {kit.fmt(fx)} 64", fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
    els.append(kit.path(f"M 16 80 L 54 80 L {kit.fmt(fx)} 64", fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
    # Central optical axis
    els.append(kit.line(16, 64, 108, 64, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
    # Focal point dot
    els.append(kit.circle(fx, 64, 3.0, fill=s["base"], stroke=s["stroke"], sw=1.1, role="detail"))

    if mode == "astigmatism" and corr == "none":
        # Second meridional focal point
        els.append(kit.path("M 16 54 L 54 54 L 98 64 M 16 74 L 54 74 L 98 64", fill="none", stroke=p["base"], sw=1.1, role="detail", dash="2.5 2"))
        els.append(kit.circle(98, 64, 2.8, fill=p["base"], stroke=p["stroke"], sw=1.0))
    return els


def r22_retinal_layers_histology(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Neural retina layered cross-section: RPE, rods/cones, ONL, bipolar INL, ganglion GCL, RNFL + foveal pit."""
    mode = cfg.get("mode", "lamellar_retina")
    els: List[str] = []

    if mode == "foveal_oct":
        # OCT macular cross-section with central foveal pit (or macular hole / ERM)
        els.append(kit.rect(18, 88, 92, 16, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(kit.path("M 18 88 L 18 42 Q 44 42 54 56 Q 64 72 74 56 Q 84 42 110 42 L 110 88 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Inner nuclear & outer nuclear contour lines dipping at fovea + OCT retinal layers
        els.append(kit.path("M 18 52 Q 46 52 56 62 M 72 62 Q 82 52 110 52", fill="none", stroke=p["base"], sw=1.0, role="detail"))
        els.append(kit.path("M 18 62 Q 46 62 56 72 M 72 72 Q 82 62 110 62", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
        els.append(kit.path("M 18 76 Q 64 70 110 76", fill="none", stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(kit.line(18, 82, 110, 82, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(kit.line(18, 96, 110, 96, stroke=WHITE, sw=0.95, role="detail"))
        if cfg.get("macular_hole"):
            els.append(kit.polygon([(56, 46), (72, 46), (68, 88), (60, 88)], fill=WHITE, stroke=s["stroke"], sw=1.25))
        elif cfg.get("erm"):
            els.append(kit.path("M 20 38 Q 64 34 108 38", fill="none", stroke=s["stroke"], sw=1.5, role="contour"))
        else:
            els.append(_arrow(64, 22, 64, 58, s["stroke"], sw=1.25))
        return els

    # Bottom: Bruch's membrane + RPE cuboidal monolayer with melanin granules
    els.append(kit.rect(18, 92, 92, 15, rx=2, fill=TISSUE_MID, stroke=p["stroke"], sw=1.35, role="contour"))
    for rx in (33, 48, 64, 79, 94):
        els.append(kit.line(rx, 92, rx, 107, stroke=p["shade"], sw=0.95, role="detail"))

    # Photoreceptor layer: rods (cylindrical) & cones (tapered conical outer segments)
    pr_x = (28, 42, 56, 70, 84, 98)
    for i, x in enumerate(pr_x):
        if i in (1, 4):  # Cones
            els.append(kit.polygon([(x - 4.5, 74), (x + 4.5, 74), (x, 91)], fill=s["base"], stroke=s["stroke"], sw=1.1, role="contour"))
        else:  # Rods
            els.append(kit.rect(x - 2.6, 74, 5.2, 17, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))

    # ONL photoreceptor nuclei
    els.append(_batch_circles([(x, 66, 3.2) for x in pr_x], fill=p["tint"], stroke=p["stroke"], sw=1.05))
    # OPL synaptic horizontal line
    els.append(kit.line(20, 57, 108, 57, stroke=p["shade"], sw=1.0, role="detail", dash="2.5 2"))
    # INL bipolar cells
    bip_x = (34, 54, 74, 94)
    els.append(_batch_circles([(x, 48, 3.8) for x in bip_x], fill=s["tint"], stroke=s["stroke"], sw=1.1))
    # Vertical bipolar axons
    bip_cmds = [f"M {x} 52 L {x} 59 M {x} 44 L {x} 36" for x in bip_x]
    els.append(kit.path(" ".join(bip_cmds), fill="none", stroke=s["stroke"], sw=1.0, role="detail"))
    # GCL ganglion cells + RNFL nerve fibers sweeping right to optic nerve
    gcl_x = (36, 64, 92)
    els.append(_batch_circles([(x, 32, 4.6) for x in gcl_x], fill=p["base"], stroke=p["stroke"], sw=1.2))
    els.append(kit.path("M 20 22 Q 64 20 108 22 M 36 27 Q 42 22 108 22 M 64 27 Q 70 22 108 22", fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
    return els


def r23_phototransduction_bilayer(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Rod/cone phototransduction cascade in `svg_kit.lipid_bilayer`: rhodopsin, transducin, PDE6, CNG channel."""
    mode = cfg.get("mode", "rhodopsin_cascade")
    els: List[str] = []

    # Curvature-consistent disc or plasma lipid bilayer with receptor exclusion gap
    els.extend(kit.lipid_bilayer(18, 110, 52, 9.5, p, curve=cfg.get("curve", 0.0), gap_ranges=[(36, 56), (78, 94)], max_heads_per_leaflet=12))

    # 7-TM Rhodopsin GPCR spanning bilayer at x=38..54
    for i in range(4):
        hx = 38.5 + i * 4.2
        els.append(kit.rect(hx, 37, 3.3, 30, rx=1.5, fill=s["base"], stroke=s["stroke"], sw=1.0, role="contour"))
    # Chromophore (11-cis -> all-trans retinal) inside rhodopsin pocket
    els.append(kit.polyline([(40, 50), (45, 47), (50, 52), (53, 49)], stroke=WHITE, sw=1.25, role="detail"))

    # Incident photon wave arrow hitting rhodopsin
    if mode != "dark_current":
        els.append(kit.path(_wavy_line(22, 20, 42, 36, amp=2.5, waves=2.5), fill="none", stroke=s["stroke"], sw=1.25, role="detail"))
        els.append(_arrow(38, 33, 43, 37, s["stroke"], sw=1.2, head=3.0))

    # Heterotrimeric Transducin (G-alpha-t, beta, gamma) docked intracellularly
    els.append(kit.ellipse(54, 76, 8.5, 6.2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(kit.circle(64, 80, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.05))
    # PDE6 effector complex
    els.append(kit.rect(74, 69, 18, 14, rx=4, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    # cGMP -> 5'-GMP hydrolysis arrow
    els.append(_arrow(64, 76, 73, 76, p["stroke"], sw=1.15, head=2.8))

    # CNG Na+/Ca2+ channel in second bilayer gap (x=80..92)
    els.append(kit.rect(80, 39, 4.5, 26, rx=1.8, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
    els.append(kit.rect(87.5, 39, 4.5, 26, rx=1.8, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
    if mode == "dark_current":
        # Open channel with Na+/Ca2+ influx arrow
        els.append(_arrow(86, 26, 86, 68, s["stroke"], sw=1.35))
    else:
        # Closed hyperpolarized channel gate bar
        els.append(kit.line(81, 52, 91, 52, stroke=s["stroke"], sw=1.5, role="contour"))

    # Signaling molecules at bottom (cGMP / Ca2+ / arrestin)
    els.append(_batch_circles([(42, 98, 3.0), (58, 102, 2.8), (78, 98, 3.0), (94, 101, 2.6)], fill=s["base"], stroke=s["stroke"], sw=0.95))
    els.append(_arrow(83, 84, 83, 94, s["stroke"], sw=1.1, head=2.8))
    return els


def r24_cataract_lens_variants(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Crystalline lens anatomy & cataract morphologies: nuclear, cortical spoke, PSC, ectopia lentis, phaco/IOL."""
    mode = cfg.get("mode", "nuclear")
    rot = cfg.get("rot", 0.0)
    els: List[str] = []

    # Ciliary ring & radial zonules holding lens
    els.append(kit.circle(64, 64, 44, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
    zon_cmds = []
    for i in range(16):
        if mode == "ectopia_lentis" and i in (1, 2, 3, 4, 5):
            continue
        a = math.radians(rot + i * 22.5)
        zon_cmds.append(f"M {kit.fmt(64 + 43*math.cos(a))} {kit.fmt(64 + 43*math.sin(a))} L {kit.fmt(64 + 31*math.cos(a))} {kit.fmt(64 + 31*math.sin(a))}")
    els.append(kit.path(" ".join(zon_cmds), fill="none", stroke=p["shade"], sw=0.95, role="detail"))

    # Lens capsule circle (shifted in ectopia lentis) + concentric cortex rings
    lx, ly = (54, 70) if mode == "ectopia_lentis" else (64, 64)
    els.append(kit.circle(lx, ly, 31, fill=p["tint"], stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(kit.circle(lx, ly, 27, fill="none", stroke=p["base"], sw=0.95, role="detail"))
    els.append(kit.circle(lx, ly, 23, fill=WHITE, stroke=p["shade"], sw=1.0, role="detail"))
    els.append(kit.circle(lx, ly, 19, fill="none", stroke=p["tint"], sw=0.95, role="detail"))

    if mode == "nuclear":
        # Central dense brunescent nuclear sclerosis
        els.append(kit.circle(lx, ly, 16, fill=s["base"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(kit.circle(lx, ly, 9, fill=s["shade"], stroke="none"))
    elif mode == "cortical":
        # Peripheral wedge-shaped cortical spokes pointing inward
        for i in range(6):
            a = math.radians(rot + i * 60)
            a1, a2 = a - 0.18, a + 0.18
            pts = [(lx + 29*math.cos(a1), ly + 29*math.sin(a1)), (lx + 29*math.cos(a2), ly + 29*math.sin(a2)), (lx + 10*math.cos(a), ly + 10*math.sin(a))]
            els.append(kit.polygon(pts, fill=s["base"], stroke=s["stroke"], sw=1.0, role="detail"))
    elif mode == "psc":
        # Posterior subcapsular granular plaque at visual axis
        els.append(kit.path(_blob_path(lx, ly, 11, 10, lobes=9, amp=0.18, phase=rot), fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
        els.append(_batch_circles([(lx - 4, ly - 3, 1.8), (lx + 3, ly + 2, 2.0), (lx + 2, ly - 4, 1.6), (lx - 2, ly + 4, 1.7)], fill=s["stroke"], stroke="none"))
    elif mode == "iol_implant":
        # Foldable intraocular lens optic + C-loop haptics
        els.append(kit.circle(lx, ly, 16, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(kit.path("M 56 50 Q 44 36 68 35 M 72 78 Q 84 92 60 93", fill="none", stroke=s["stroke"], sw=1.45, role="contour"))
    elif mode == "yag_capsulotomy":
        # Cruciate central clearing opening in posterior capsule
        els.append(kit.circle(lx, ly, 17, fill=s["tint"], stroke=s["stroke"], sw=1.1, role="detail"))
        els.append(kit.circle(lx, ly, 10, fill=WHITE, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(kit.path("M 56 56 L 72 72 M 72 56 L 56 72", fill="none", stroke=s["stroke"], sw=1.1, role="detail", dash="2 2"))
    else:
        # Clear concentric lens sutures (Y-sutures)
        els.append(kit.path("M 64 64 L 64 46 M 64 64 L 79 74 M 64 64 L 49 74", fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        els.append(kit.circle(lx, ly, 12, fill="none", stroke=p["base"], sw=1.0, role="detail"))
    return els


def r25_macular_amd_retinopathy(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Fundus & macular pathology: dry AMD drusen, wet AMD CNV, diabetic retinopathy, retinal detachment, RVO/RAO."""
    mode = cfg.get("mode", "dry_amd_drusen")
    els: List[str] = []

    if mode in ("dry_amd_drusen", "wet_amd_cnv"):
        # Cross-section: choroid -> Bruch's membrane -> RPE -> neurosensory retina
        els.append(kit.rect(18, 86, 92, 20, rx=2, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(kit.line(18, 86, 110, 86, stroke=p["stroke"], sw=1.55, role="contour"))  # Bruch's
        els.append(kit.rect(18, 72, 92, 14, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))  # RPE
        els.append(kit.rect(18, 28, 92, 44, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))  # Retina
        if mode == "dry_amd_drusen":
            # Sub-RPE yellow-ochre drusen deposits doming RPE upward
            els.append(kit.path("M 30 86 Q 40 72 50 86 Z", fill=s["base"], stroke=s["stroke"], sw=1.15))
            els.append(kit.path("M 56 86 Q 68 68 80 86 Z", fill=s["base"], stroke=s["stroke"], sw=1.15))
            els.append(kit.path("M 84 86 Q 92 74 100 86 Z", fill=s["base"], stroke=s["stroke"], sw=1.15))
            els.append(_batch_circles([(38, 48, 2.2), (64, 46, 2.4), (90, 48, 2.2)], fill=p["stroke"], stroke="none"))
        else:
            # Wet AMD: CNV neovascular sprout breaching Bruch's membrane + subretinal fluid dome
            els.append(kit.path("M 36 72 Q 64 42 92 72 Z", fill=s["tint"], stroke=s["stroke"], sw=1.25, role="detail"))
            els.append(kit.path("M 64 102 L 64 60 M 64 74 L 50 64 M 64 70 L 78 62 M 64 64 L 58 54", fill="none", stroke=s["stroke"], sw=1.5, role="contour"))
            els.append(_batch_circles([(48, 60, 2.2), (80, 58, 2.2), (64, 52, 2.4)], fill=s["base"], stroke="none"))
            els.append(kit.ellipse(36, 96, 8, 4, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
            els.append(kit.ellipse(92, 96, 8, 4, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
        return els

    # Fundus circular disc view (diabetic retinopathy, CRAO cherry-red spot, CRVO, retinal tear)
    els.append(kit.circle(64, 64, 44, fill=s["tint"], stroke=s["stroke"], sw=1.5, role="contour"))
    els.append(kit.circle(64, 64, 40, fill="none", stroke=s["base"], sw=0.95, role="detail"))
    # Optic disc (nasal/left) + physiologic cup
    els.append(kit.circle(40, 64, 8.5, fill=TISSUE_LIGHT, stroke=s["stroke"], sw=1.2, role="contour"))
    els.append(kit.circle(40, 64, 3.2, fill=WHITE, stroke=s["shade"], sw=0.9, role="detail"))
    # Retinal vascular arcades radiating from optic disc (arteries & veins)
    els.append(kit.path("M 40 60 Q 58 34 92 42 M 40 68 Q 58 94 92 86", fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
    els.append(kit.path("M 44 62 Q 66 50 88 54 M 44 66 Q 66 78 88 74", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
    # Macula / fovea (temporal/right)
    els.append(kit.circle(74, 64, 8.0, fill=p["tint"], stroke=p["shade"], sw=1.0, role="detail"))

    if mode == "diabetic_retinopathy":
        # Microaneurysms, dot-blot hemorrhages, hard exudates, cotton-wool spots
        els.append(_batch_circles([(58, 46, 2.2), (68, 40, 2.4), (82, 48, 2.2), (60, 82, 2.5), (84, 78, 2.2)], fill=s["shade"], stroke=s["stroke"], sw=0.9))
        els.append(_batch_circles([(72, 56, 2.0), (78, 60, 1.8), (74, 70, 2.0)], fill=TISSUE_LIGHT, stroke=p["stroke"], sw=0.9))
        els.append(kit.ellipse(54, 72, 5.5, 3.2, fill=WHITE, stroke=p["shade"], sw=0.95))
    elif mode == "crao_cherry_red":
        # Pale ischemic retina with bright cherry-red foveola
        els.append(kit.circle(64, 64, 41, fill=TISSUE_LIGHT, stroke="none"))
        els.append(kit.circle(40, 64, 8.5, fill=WHITE, stroke=p["stroke"], sw=1.2))
        els.append(kit.path("M 40 60 Q 58 36 90 44 M 40 68 Q 58 92 90 84", fill="none", stroke=p["shade"], sw=1.1))
        els.append(kit.circle(74, 64, 6.2, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
    elif mode == "retinal_tear":
        # Horseshoe retinal tear flap superior-temporally
        els.append(kit.path("M 74 34 Q 88 32 88 46 Q 80 42 74 34 Z", fill=s["base"], stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(kit.path("M 66 28 Q 86 24 98 46", fill="none", stroke=p["stroke"], sw=1.2, role="detail", dash="3 2"))
    else:
        els.append(kit.circle(74, 64, 3.2, fill=s["base"], stroke=s["stroke"], sw=1.0))
    return els


def r26_optic_disc_visual_pathway(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Optic nerve head cupping/papilledema OR visual pathway chiasm/LGN/radiation field defects."""
    mode = cfg.get("mode", "optic_cupping")
    els: List[str] = []

    if mode == "visual_pathway":
        # Dual eyes -> optic nerves -> chiasm -> optic tracts -> LGN -> optic radiations -> visual cortex
        els.append(kit.circle(38, 26, 9, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(kit.circle(90, 26, 9, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Optic nerves & chiasm decussation
        els.append(kit.path("M 38 35 L 58 52 L 38 72 L 42 104", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path("M 90 35 L 70 52 L 90 72 L 86 104", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.path("M 42 34 L 84 72 M 86 34 L 44 72", fill="none", stroke=s["stroke"], sw=1.2, role="detail"))
        # LGN relay nuclei
        els.append(kit.circle(40, 72, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.15))
        els.append(kit.circle(88, 72, 4.5, fill=s["base"], stroke=s["stroke"], sw=1.15))
        # Occipital visual cortex lobes
        els.append(kit.path("M 28 104 Q 44 96 62 106 Q 80 96 100 104", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Lesion marker (chiasm / tract / radiation)
        lx, ly = cfg.get("lesion_xy", (64, 52))
        els.append(kit.circle(lx, ly, 5.5, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        els.append(kit.path(f"M {lx-3} {ly-3} L {lx+3} {ly+3} M {lx+3} {ly-3} L {lx-3} {ly+3}", fill="none", stroke=s["stroke"], sw=1.15))
        return els

    # Optic disc en-face view: neuroretinal rim vs central cup + emerging vessels
    els.append(kit.circle(64, 64, 44, fill=s["tint"], stroke=s["stroke"], sw=1.45, role="contour"))
    els.append(kit.circle(64, 64, 34, fill="none", stroke=s["base"], sw=0.95, role="detail"))
    if mode == "papilledema":
        # Swollen blurred disc margins with radial flame hemorrhages
        els.append(kit.path(_blob_path(64, 64, 30, 30, lobes=12, amp=0.09), fill=TISSUE_LIGHT, stroke=s["stroke"], sw=1.4, role="contour"))
        els.append(_dashed_ellipse(64, 64, 24, 24, stroke=s["base"], sw=1.2, dash="3 2"))
        els.append(kit.circle(64, 64, 6, fill=WHITE, stroke=s["shade"], sw=0.95))
    else:
        # Sharp disc rim + variable cup-to-disc ratio (0.3 normal vs 0.8 glaucoma)
        cup_r = cfg.get("cup_r", 20.0)
        els.append(kit.circle(64, 64, 27, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(kit.circle(64, 64, cup_r, fill=WHITE, stroke=p["shade"], sw=1.2, role="detail"))
        if cup_r >= 17.0:
            # Lamina cribrosa pores visible in deep glaucomatous cup
            els.append(_batch_circles([(58, 60, 1.8), (68, 60, 1.8), (63, 68, 1.8), (58, 70, 1.6), (69, 69, 1.6)], fill=p["base"], stroke="none"))
    # Central retinal artery & vein superior/inferior branches emerging nasally
    els.append(kit.path("M 58 64 Q 54 38 42 22", fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
    els.append(kit.path("M 58 64 Q 68 38 82 24", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(kit.path("M 58 64 Q 54 90 42 106", fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
    els.append(kit.path("M 58 64 Q 70 90 86 104", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(kit.circle(58, 64, 2.8, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
    return els


# ===========================================================================
# GROUP E: ENT SENSORY ORGANS — EAR, BALANCE, OLFACTION, TASTE, LARYNX (27-36)
# ===========================================================================

def r27_ear_outer_middle_inner(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Coronal ear anatomy: pinna, auditory canal, tympanic membrane, ossicles, Eustachian tube, cochlea."""
    mode = cfg.get("mode", "normal_ear")
    els: List[str] = []

    # Outer ear pinna (left)
    els.append(kit.path("M 28 32 Q 16 36 16 58 Q 16 78 24 84 Q 30 88 30 76", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # External auditory canal
    els.append(kit.path("M 26 52 L 54 54 M 26 68 L 52 70", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    # Tympanic membrane (eardrum oval angled)
    els.append(kit.ellipse(54, 62, 3.8, 10.5, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour", transform="rotate(14 54 62)"))

    # Middle ear tympanic cavity + Eustachian tube descending
    els.append(kit.path("M 56 46 Q 68 42 74 52 L 74 74 L 62 94 L 54 90 L 62 74 L 56 72", fill=TISSUE_LIGHT if mode != "otitis_media" else s["tint"], stroke=p["shade"], sw=1.1, role="detail"))

    # Ossicular chain: Malleus -> Incus -> Stapes footplate on oval window
    els.append(kit.path("M 55 62 L 60 52 L 66 56 L 73 58", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    els.append(kit.circle(60, 52, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.95))
    els.append(kit.circle(66, 56, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.95))
    # Stapes stirrup arch
    els.append(kit.ellipse(73, 58, 3.2, 2.2, fill=WHITE, stroke=p["stroke"], sw=1.1))

    # Inner ear: semicircular canals (top-right) + spiral cochlea (right)
    els.append(kit.path("M 78 48 A 9 11 0 1 1 92 44 M 80 50 A 11 7 0 1 1 96 52", fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
    els.append(kit.path("M 78 62 C 88 54 108 58 108 72 C 108 86 90 92 82 82 C 78 74 86 64 96 68 C 102 72 98 80 91 78", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
    # Vestibulocochlear nerve (CN VIII)
    els.append(kit.line(104, 62, 112, 58, stroke=s["base"], sw=1.35, role="detail"))

    # Clinical overlays
    if mode == "grommet_tube":
        els.append(kit.rect(50, 60, 9, 4.2, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.1))
    elif mode == "cochlear_implant":
        els.append(kit.path("M 32 24 Q 58 22 76 58 C 86 58 104 64 102 74 C 100 82 88 82 88 74", fill="none", stroke=s["stroke"], sw=1.35, role="contour", dash="3 1.5"))
        els.append(kit.circle(32, 24, 5.5, fill=s["base"], stroke=s["stroke"], sw=1.2))
    elif mode == "otitis_media":
        els.append(kit.path("M 56 66 L 73 66 L 68 78 L 58 78 Z", fill=s["base"], stroke=s["stroke"], sw=1.0))
    elif mode == "perforation":
        els.append(kit.circle(54, 63, 2.8, fill=WHITE, stroke=s["stroke"], sw=1.2))
    elif mode == "cholesteatoma":
        els.append(kit.circle(62, 47, 6.2, fill=s["base"], stroke=s["stroke"], sw=1.25, role="contour"))
    return els


def r28_cochlea_organ_of_corti(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Cochlear duct & Organ of Corti: 3 scalae, Reissner's/basilar/tectorial membranes, 1 IHC + 3 OHCs."""
    mode = cfg.get("mode", "organ_of_corti")
    els: List[str] = []

    # Outer cochlear canal cross-section
    els.append(kit.ellipse(64, 64, 45, 40, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
    # Reissner's membrane (diagonal separating scala vestibuli above from scala media)
    reiss_y = 32 if mode == "hydrops" else 44
    els.append(kit.path(f"M 24 64 Q 56 {reiss_y} 98 38", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    # Basilar membrane (horizontal floor separating scala media from scala tympani)
    els.append(kit.line(22, 74, 106, 74, stroke=p["stroke"], sw=1.55, role="contour"))
    # Stria vascularis lateral wall
    els.append(kit.path("M 98 38 Q 110 56 105 74", fill="none", stroke=s["stroke"], sw=1.65, role="contour"))

    # Tectorial membrane overhanging hair cells from spiral limbus
    els.append(kit.path("M 26 62 Q 48 50 82 54 Q 84 60 76 61 Q 52 58 34 66 Z", fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))

    # Tunnel of Corti (inner & outer pillar triangle)
    els.append(kit.polygon([(46, 74), (58, 74), (52, 60)], fill=WHITE, stroke=p["stroke"], sw=1.2, role="detail"))

    # 1 Inner Hair Cell (IHC) medial to tunnel
    els.append(kit.ellipse(40, 67, 3.6, 6.2, fill=s["base"], stroke=s["stroke"], sw=1.15, role="contour"))
    els.append(kit.line(39, 60, 41, 56, stroke=s["stroke"], sw=1.0))

    # 3 Outer Hair Cells (OHCs) lateral to tunnel (unless noise-damaged)
    ohc_xs = (64, 73, 82)
    for idx, ox in enumerate(ohc_xs):
        if mode == "ohc_loss" and idx < 2:
            els.append(kit.line(ox - 2, 71, ox + 2, 65, stroke=s["shade"], sw=1.0, dash="2 1.5"))
            continue
        els.append(kit.rect(ox - 2.6, 61, 5.2, 12.5, rx=2.2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(kit.line(ox, 61, ox, 57, stroke=p["stroke"], sw=1.0))

    # Spiral ganglion afferent nerve fibers below basilar membrane
    els.append(kit.path("M 40 74 Q 36 86 24 88 M 64 74 Q 54 88 26 90 M 73 74 Q 60 90 28 92", fill="none", stroke=s["stroke"], sw=1.05, role="detail"))
    els.append(kit.circle(26, 89, 3.5, fill=s["base"], stroke=s["stroke"], sw=1.0))
    return els


def r29_hair_cell_stereocilia(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Hair cell mechanotransduction: graded stereocilia staircase, tip links, MET channels, ribbon synapse."""
    deflect = cfg.get("deflect", 0.0)  # -6 inhibitory, 0 rest, +7 excitatory
    broken = cfg.get("broken_links", False)
    els: List[str] = []

    # Hair cell body (flask/cylindrical) + cuticular plate
    els.append(kit.path("M 40 60 L 88 60 L 84 92 Q 64 102 44 92 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.rect(38, 56, 52, 6.5, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    # Hair cell nucleus
    els.append(kit.ellipse(64, 78, 9.5, 7.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))

    # Graded-height stereocilia staircase (5 rows + tallest kinocilium)
    xs = (44, 52, 60, 68, 76, 84)
    hs = (14, 20, 26, 32, 37, 40)
    tips: List[Tuple[float, float]] = []
    for i, (bx, h) in enumerate(zip(xs, hs)):
        tx = _c(bx + deflect * (h / 36.0), 18, 110)
        ty = _c(56 - h, 16, 54)
        tips.append((tx, ty))
        is_kino = (i == 5)
        els.append(kit.path(f"M {kit.fmt(bx - 1.8)} 56 L {kit.fmt(tx - 1.4)} {kit.fmt(ty)} Q {kit.fmt(tx)} {kit.fmt(ty - 2.2)} {kit.fmt(tx + 1.4)} {kit.fmt(ty)} L {kit.fmt(bx + 1.8)} 56 Z", fill=s["base"] if is_kino else p["base"], stroke=s["stroke"] if is_kino else p["stroke"], sw=1.1, role="contour"))

    # Cadherin-23 / Protocadherin-15 tip links connecting each tip to taller neighbor
    if not broken:
        link_cmds = []
        for i in range(4):
            x0, y0 = tips[i]
            x1, y1 = tips[i + 1]
            link_cmds.append(f"M {kit.fmt(x0 + 1.2)} {kit.fmt(y0 + 1)} L {kit.fmt(x1 - 1.5)} {kit.fmt(y0 - 2.5)}")
        els.append(kit.path(" ".join(link_cmds), fill="none", stroke=s["stroke"], sw=1.15, role="detail"))

    # Deflection force arrow & K+ influx indicator
    if deflect > 1.0:
        els.append(_arrow(26, 28, 46, 28, s["stroke"], sw=1.35))
        els.append(_batch_circles([(tips[2][0], tips[2][1] - 4, 1.8), (tips[3][0], tips[3][1] - 4, 1.8)], fill=s["base"], stroke="none"))
    elif deflect < -1.0:
        els.append(_arrow(102, 28, 82, 28, s["stroke"], sw=1.35))

    # Basal synaptic ribbon + neurotransmitter vesicles + afferent nerve bouton
    els.append(kit.circle(64, 92, 3.0, fill=s["stroke"], stroke="none"))
    els.append(_batch_circles([(58, 91, 1.6), (70, 91, 1.6), (64, 87, 1.6)], fill=s["base"], stroke="none"))
    els.append(kit.path("M 46 102 Q 64 112 82 102 L 76 112 L 52 112 Z", fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    return els


def r30_vestibular_labyrinth(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Vestibular apparatus: 3 orthogonal semicircular canals, ampullae/cupula, utricle/saccule otolith macula."""
    mode = cfg.get("mode", "full_labyrinth")
    els: List[str] = []

    if mode == "otolith_macula":
        # Magnified utricle/saccule otolith organ: hair cells, gelatinous membrane, CaCO3 otoconia crystals
        els.append(kit.rect(18, 76, 92, 28, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Hair cells embedded in sensory epithelium
        for hx in (32, 48, 64, 80, 96):
            els.append(kit.rect(hx - 4, 78, 8, 18, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.1))
            tilt = cfg.get("tilt", 5.0)
            els.append(kit.line(hx, 76, hx + tilt, 58, stroke=p["stroke"], sw=1.2))
        # Gelatinous otolithic membrane
        els.append(kit.rect(20, 44, 88, 22, rx=6, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
        # Calcium carbonate otoconia crystals on top
        for cx in (28, 42, 56, 70, 84, 98):
            els.append(kit.polygon([(cx - 4, 42), (cx, 35), (cx + 4, 42), (cx, 46)], fill=s["base"], stroke=s["stroke"], sw=1.0))
        els.append(_arrow(26, 26, 56, 26, s["stroke"], sw=1.35))
        return els

    # 3 orthogonal semicircular canals (anterior/superior, posterior, lateral/horizontal)
    # Anterior (superior) canal loop
    els.append(kit.path("M 48 56 C 24 22 68 14 70 50", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    els.append(kit.path("M 51 54 C 32 28 64 21 66 49", fill="none", stroke=p["tint"], sw=1.4, role="detail"))
    # Posterior canal loop
    els.append(kit.path("M 70 50 C 98 24 114 66 78 74", fill="none", stroke=p["stroke"], sw=1.6, role="contour"))
    # Lateral (horizontal) canal loop
    els.append(kit.path("M 48 64 C 18 68 20 96 64 88", fill="none", stroke=s["stroke"], sw=1.6, role="contour"))

    # Utricle & Saccule vestibule chambers
    els.append(kit.ellipse(62, 62, 16, 12, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.ellipse(68, 82, 12, 9.5, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
    # Ampullary dilations at canal bases
    els.append(kit.circle(47, 57, 5.2, fill=s["base"], stroke=s["stroke"], sw=1.15))
    els.append(kit.circle(78, 72, 5.2, fill=s["base"], stroke=s["stroke"], sw=1.15))
    # Vestibular nerve bundle exiting bottom-right
    els.append(kit.path("M 78 86 L 104 102 M 74 90 L 98 106", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    if mode == "bppv_canalith":
        # Dislodged otoconia debris inside posterior canal
        els.append(_batch_circles([(94, 52, 2.3), (97, 58, 2.4), (92, 64, 2.2)], fill=s["stroke"], stroke="none"))
        els.append(_arrow(86, 42, 96, 50, s["stroke"], sw=1.15, head=2.8))
    elif mode == "dehiscence":
        # Superior semicircular canal roof dehiscence gap
        els.append(kit.circle(48, 24, 4.5, fill=WHITE, stroke=s["stroke"], sw=1.35))
    else:
        els.append(_batch_circles([(60, 62, 1.8), (64, 62, 1.8), (68, 82, 1.8)], fill=p["stroke"], stroke="none"))
    return els


def r31_olfactory_epithelium_bulb(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Olfactory mucosa -> cribriform plate -> olfactory bulb glomeruli & mitral cells."""
    mode = cfg.get("mode", "normal_olfaction")
    els: List[str] = []

    # Top: Olfactory bulb with glomeruli spheres & mitral cells
    els.append(kit.rect(20, 18, 88, 28, rx=10, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    glom_xs = (36, 64, 92)
    for gx in glom_xs:
        els.append(kit.circle(gx, 34, 7.2, fill=s["tint"], stroke=s["stroke"], sw=1.2, role="contour"))
        els.append(kit.polygon([(gx - 4, 24), (gx + 4, 24), (gx, 19)], fill=p["base"], stroke=p["stroke"], sw=0.95))

    # Middle: Ethmoid cribriform plate (bony plate with foramina)
    els.append(kit.rect(18, 49, 14, 7, rx=2, fill=TISSUE_MID, stroke=p["stroke"], sw=1.15))
    els.append(kit.rect(40, 49, 20, 7, rx=2, fill=TISSUE_MID, stroke=p["stroke"], sw=1.15))
    els.append(kit.rect(68, 49, 20, 7, rx=2, fill=TISSUE_MID, stroke=p["stroke"], sw=1.15))
    els.append(kit.rect(96, 49, 14, 7, rx=2, fill=TISSUE_MID, stroke=p["stroke"], sw=1.15))

    # Bottom: Olfactory epithelium (sustentacular cells + bipolar OSNs) + nasal mucus layer
    els.append(kit.rect(20, 62, 88, 32, rx=3, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.rect(20, 94, 88, 12, rx=3, fill=s["tint"], stroke=s["stroke"], sw=1.1, role="detail"))

    # Bipolar olfactory sensory neurons (OSNs) sending axons up through foramina & cilia down into mucus
    for gx in glom_xs:
        els.append(kit.line(gx, 41, gx, 74, stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(kit.ellipse(gx, 78, 4.8, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Dendritic knob + olfactory cilia in mucus
        els.append(kit.path(f"M {gx} 85 L {gx} 96 M {gx} 96 L {gx-6} 102 M {gx} 96 L {gx} 103 M {gx} 96 L {gx+6} 102", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))

    # Odorant molecules in nasal lumen (or viral anosmia markers)
    if mode == "anosmia":
        els.append(kit.path("M 46 66 L 54 74 M 54 66 L 46 74 M 74 66 L 82 74 M 82 66 L 74 74", fill="none", stroke=s["stroke"], sw=1.35))
    else:
        els.append(_batch_circles([(32, 101, 2.0), (50, 102, 2.0), (64, 104, 2.0), (78, 101, 2.0), (96, 102, 2.0)], fill=s["base"], stroke=s["stroke"], sw=0.9))
    return els


def r32_taste_bud_papillae(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Lingual papilla & onion-shaped taste bud: taste pore, microvilli, Type I/II/III/IV cells, gustatory nerve."""
    modality = cfg.get("modality", "sweet")
    els: List[str] = []

    # Stratified lingual epithelium flanking the taste bud
    els.append(kit.path("M 18 36 L 54 36 Q 42 58 46 92 L 18 92 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.path("M 110 36 L 74 36 Q 86 58 82 92 L 110 92 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.35, role="contour"))

    # Onion-shaped taste bud capsule with apical taste pore
    els.append(kit.path("M 56 36 C 36 46 36 86 54 92 L 74 92 C 92 86 92 46 72 36", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))

    # Elongated spindle-shaped taste receptor cells (Types I, II, III) converging at taste pore
    cell_curves = [
        ("M 64 38 C 46 54 46 78 56 89", p["base"]),
        ("M 64 38 C 56 54 56 78 60 90", s["base"]),
        ("M 64 38 C 72 54 72 78 68 90", s["base"]),
        ("M 64 38 C 82 54 82 78 72 89", p["base"]),
    ]
    for d, col in cell_curves:
        els.append(kit.path(d, fill="none", stroke=col, sw=1.55, role="contour"))
    # Nuclei inside taste cells + Type IV basal stem cell
    els.append(_batch_circles([(52, 68, 2.8), (60, 72, 2.8), (68, 72, 2.8), (76, 68, 2.8)], fill=p["stroke"], stroke="none"))
    els.append(kit.ellipse(64, 88, 7.5, 4.0, fill=s["tint"], stroke=s["stroke"], sw=1.1, role="detail"))

    # Apical microvilli projecting into taste pore
    els.append(kit.path("M 60 36 L 58 29 M 64 36 L 64 28 M 68 36 L 70 29", fill="none", stroke=s["stroke"], sw=1.15, role="detail"))

    # Tastant ligand shapes above pore tailored to modality
    if modality == "salty":
        els.append(kit.rect(54, 18, 6, 6, fill=s["base"], stroke=s["stroke"], sw=1.0))
        els.append(kit.rect(68, 19, 6, 6, fill=p["base"], stroke=p["stroke"], sw=1.0))
    elif modality == "sour":
        els.append(_batch_circles([(56, 21, 2.6), (64, 18, 2.6), (72, 21, 2.6)], fill=s["base"], stroke=s["stroke"], sw=0.95))
    elif modality == "bitter":
        els.append(kit.polygon(kit.regular_polygon_pts(64, 21, 5.2, 6), fill=s["base"], stroke=s["stroke"], sw=1.05))
    else:
        els.append(kit.polygon(kit.regular_polygon_pts(58, 21, 4.2, 5), fill=s["base"], stroke=s["stroke"], sw=1.0))
        els.append(kit.circle(70, 21, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.0))

    # Gustatory afferent nerve plexus (CN VII/IX/X) below basal lamina
    els.append(kit.path("M 56 92 Q 58 104 42 108 M 72 92 Q 70 104 86 108 M 64 92 L 64 110", fill="none", stroke=s["stroke"], sw=1.35, role="contour"))
    return els


def r33_larynx_vocal_folds(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Superior laryngoscopic view: epiglottis, true/false vocal folds, rima glottidis, arytenoids + pathology."""
    mode = cfg.get("mode", "abduction")
    els: List[str] = []

    # Laryngeal inlet frame & outer mucosa
    els.append(kit.ellipse(64, 64, 42, 44, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
    # Epiglottis curved leaf anteriorly (top)
    els.append(kit.path("M 38 30 Q 64 16 90 30 Q 82 38 64 34 Q 46 38 38 30 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # False (vestibular) folds flanking laterally
    els.append(kit.path("M 34 40 Q 26 66 40 90 M 94 40 Q 102 66 88 90", fill="none", stroke=p["shade"], sw=1.3, role="detail"))

    # True vocal folds (white-pearlescent fibrous bands) + rima glottidis width
    gap = {"abduction": 16, "adduction": 2.5, "paralysis_left": 14, "nodules": 9, "polyp": 11, "reinke_edema": 7}.get(mode, 14)
    left_x = 64 - (3 if mode == "paralysis_left" else gap)
    right_x = 64 + gap

    # Glottic tracheal airway lumen
    els.append(kit.polygon([(64, 34), (left_x, 86), (right_x, 86)], fill=p["stroke"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Left & right true vocal fold bands
    els.append(kit.path(f"M 64 34 L {kit.fmt(left_x)} 86 Q {kit.fmt(left_x - 12)} 76 42 44 Z", fill=WHITE, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(kit.path(f"M 64 34 L {kit.fmt(right_x)} 86 Q {kit.fmt(right_x + 12)} 76 86 44 Z", fill=WHITE, stroke=p["stroke"], sw=1.4, role="contour"))

    # Posterior arytenoid cartilages (bottom)
    els.append(kit.circle(50, 92, 7.5, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))
    els.append(kit.circle(78, 92, 7.5, fill=s["tint"], stroke=s["stroke"], sw=1.25, role="contour"))

    # Pathology overlays
    if mode == "nodules":
        # Bilateral symmetric "kissing" nodules at anterior-middle third junction
        els.append(kit.circle(59, 58, 3.6, fill=s["base"], stroke=s["stroke"], sw=1.1))
        els.append(kit.circle(69, 58, 3.6, fill=s["base"], stroke=s["stroke"], sw=1.1))
    elif mode == "polyp":
        els.append(kit.circle(60, 60, 5.8, fill=s["base"], stroke=s["stroke"], sw=1.2, role="contour"))
    elif mode == "reinke_edema":
        els.append(kit.ellipse(54, 62, 6.5, 14, fill=s["tint"], stroke=s["stroke"], sw=1.15))
        els.append(kit.ellipse(74, 62, 6.5, 14, fill=s["tint"], stroke=s["stroke"], sw=1.15))
    elif mode == "paralysis_left":
        els.append(_arrow(48, 66, 58, 66, s["stroke"], sw=1.2))
    return els


def r34_paranasal_sinuses_nasal(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Coronal paranasal sinuses & nasal cavity: frontal, ethmoid, maxillary, turbinates, septum + sinusitis/polyps."""
    mode = cfg.get("mode", "normal_sinuses")
    els: List[str] = []

    # Facial / skull coronal silhouette
    els.append(kit.path("M 26 30 Q 64 14 102 30 Q 108 68 96 98 Q 64 112 32 98 Q 20 68 26 30 Z", fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))

    # Frontal sinuses (bilateral superior)
    els.append(kit.ellipse(50, 32, 10, 7, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(kit.ellipse(78, 32, 10, 7, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Ethmoid air cells (honeycomb between orbits)
    els.append(_batch_circles([(54, 50, 3.8), (54, 58, 3.8), (74, 50, 3.8), (74, 58, 3.8)], fill=p["tint"], stroke=p["stroke"], sw=1.05))

    # Maxillary sinuses (large triangular/oval cavities bilaterally)
    max_fill_r = s["base"] if mode == "sinusitis_fluid" else p["tint"]
    els.append(kit.path("M 28 66 Q 42 62 46 78 Q 44 92 32 90 Q 24 82 28 66 Z", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(kit.path("M 100 66 Q 86 62 82 78 Q 84 92 96 90 Q 104 82 100 66 Z", fill=max_fill_r, stroke=p["stroke"], sw=1.3, role="contour"))

    # Nasal cavity + septum (normal straight vs deviated)
    els.append(kit.path("M 54 64 L 74 64 L 78 94 L 50 94 Z", fill=WHITE, stroke=p["shade"], sw=1.1, role="detail"))
    if mode == "deviated_septum":
        els.append(kit.path("M 64 46 Q 73 72 64 94", fill="none", stroke=s["stroke"], sw=1.55, role="contour"))
    else:
        els.append(kit.line(64, 46, 64, 94, stroke=p["stroke"], sw=1.4, role="contour"))

    # Turbinates (inferior & middle scrolls)
    els.append(kit.path("M 52 74 Q 58 72 58 78 M 76 74 Q 70 72 70 78 M 52 84 Q 59 82 59 88 M 76 84 Q 69 82 69 88", fill="none", stroke=p["shade"], sw=1.15, role="detail"))

    if mode == "sinusitis_fluid":
        # Air-fluid meniscus inside right maxillary sinus
        els.append(kit.line(83, 76, 100, 76, stroke=WHITE, sw=1.3))
    elif mode == "nasal_polyps":
        els.append(_batch_circles([(58, 72, 4.0), (70, 70, 4.2), (71, 80, 3.6)], fill=s["base"], stroke=s["stroke"], sw=1.05))
    elif mode == "fess_ostium":
        els.append(_arrow(82, 68, 72, 68, s["stroke"], sw=1.25))
    return els


def r35_tooth_enamel_dentin_pulp(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Sagittal molar tooth histology: enamel, dentin, pulp chamber/canals, cementum, gingiva, alveolar bone."""
    mode = cfg.get("mode", "normal_molar")
    els: List[str] = []

    # Alveolar bone + gingiva collar
    els.append(kit.path("M 20 62 Q 36 58 40 66 L 40 108 L 20 108 Z", fill=TISSUE_MID, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(kit.path("M 108 62 Q 92 58 88 66 L 88 108 L 108 108 Z", fill=TISSUE_MID, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(kit.path("M 20 56 Q 36 52 40 60 L 40 68 L 20 68 Z", fill=s["tint"], stroke=s["stroke"], sw=1.1, role="detail"))
    els.append(kit.path("M 108 56 Q 92 52 88 60 L 88 68 L 108 68 Z", fill=s["tint"], stroke=s["stroke"], sw=1.1, role="detail"))

    # Outer enamel crown + bifid molar roots
    els.append(kit.path("M 36 32 Q 48 18 64 26 Q 80 18 92 32 Q 96 52 86 64 L 84 106 Q 76 108 72 92 L 64 76 L 56 92 Q 52 108 44 106 L 42 64 Q 32 52 36 32 Z", fill=WHITE, stroke=p["stroke"], sw=1.5, role="contour"))

    # Dentin body inside enamel
    els.append(kit.path("M 42 36 Q 52 26 64 32 Q 76 26 86 36 Q 88 54 81 64 L 80 100 L 74 90 L 64 72 L 54 90 L 48 100 L 47 64 Q 40 54 42 36 Z", fill=TISSUE_LIGHT, stroke=p["shade"], sw=1.15, role="detail"))

    # Pulp chamber & root canals with neurovascular bundle
    pulp_fill = p["base"] if mode == "root_canal" else s["base"]
    els.append(kit.path("M 50 48 Q 64 42 78 48 L 76 66 L 78 98 L 74 98 L 70 68 L 58 68 L 54 98 L 50 98 L 52 66 Z", fill=pulp_fill, stroke=s["stroke"], sw=1.15, role="contour"))

    # Pathology / dental variants
    if mode == "caries_enamel":
        els.append(kit.polygon([(58, 24), (70, 24), (64, 34)], fill=p["stroke"], stroke=p["stroke"], sw=1.0))
    elif mode == "caries_pulpitis":
        els.append(kit.path("M 56 24 L 72 24 L 68 48 L 60 48 Z", fill=p["stroke"], stroke=p["stroke"], sw=1.05))
    elif mode == "periapical_abscess":
        els.append(kit.circle(52, 104, 8.5, fill=s["tint"], stroke=s["stroke"], sw=1.3, role="contour"))
        els.append(kit.circle(52, 104, 3.8, fill=s["base"], stroke="none"))
    elif mode == "root_canal":
        els.append(kit.rect(50, 26, 28, 12, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    else:
        # Dentinal tubule lines
        els.append(kit.path("M 44 44 L 49 47 M 44 52 L 49 54 M 84 44 L 79 47 M 84 52 L 79 54", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    return els


def r36_pharynx_tonsils_salivary(p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Salivary gland acinus/striated duct OR Waldeyer's tonsillar ring / oropharyngeal airway."""
    mode = cfg.get("mode", "salivary_acinus")
    els: List[str] = []

    if mode == "salivary_acinus":
        # Lobulated secretory acinus (serous/mucous pyramidal cells) draining into intercalated & striated duct
        els.append(kit.circle(48, 64, 28, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(kit.rect(72, 54, 38, 20, rx=4, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
        # Radial pyramidal acinar cell walls
        ac_cmds = []
        for i in range(8):
            a = math.radians(i * 45 + 22.5)
            ac_cmds.append(f"M {kit.fmt(48 + 9*math.cos(a))} {kit.fmt(64 + 9*math.sin(a))} L {kit.fmt(48 + 27*math.cos(a))} {kit.fmt(64 + 27*math.sin(a))}")
        els.append(kit.path(" ".join(ac_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(_ring_cells(48, 64, 19.5, 8, 2.3, p["stroke"], "none", start_deg=0))
        # Central lumen continuous into duct + myoepithelial outer arc & striated duct striations
        els.append(kit.circle(48, 64, 9, fill=WHITE, stroke=p["stroke"], sw=1.1))
        els.append(kit.line(57, 64, 108, 64, stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(kit.path("M 26 42 Q 48 26 70 42", fill="none", stroke=s["stroke"], sw=1.2, role="detail"))
        els.append(kit.path("M 80 54 L 80 59 M 90 54 L 90 59 M 100 54 L 100 59 M 80 69 L 80 74 M 90 69 L 90 74 M 100 69 L 100 74", fill="none", stroke=s["shade"], sw=0.95, role="detail"))
        if cfg.get("sialolith"):
            els.append(kit.circle(88, 64, 5.5, fill=s["base"], stroke=s["stroke"], sw=1.25))
        else:
            els.append(_arrow(78, 64, 102, 64, s["stroke"], sw=1.2))
        return els

    # Oropharynx / palatine tonsils with crypts & uvula
    els.append(kit.ellipse(64, 64, 44, 42, fill=TISSUE_LIGHT, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(kit.ellipse(64, 64, 34, 32, fill=WHITE, stroke=p["shade"], sw=0.95, role="detail"))
    # Soft palate arch & central uvula
    els.append(kit.path("M 26 52 Q 44 26 58 46 Q 64 62 70 46 Q 84 26 102 52", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Anterior & posterior tonsillar pillars
    els.append(kit.path("M 30 50 Q 44 68 38 86 M 98 50 Q 84 68 90 86", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
    # Left & right palatine tonsils with lymphoid crypts
    t_r = 14 if mode == "tonsillitis" else 10
    els.append(kit.ellipse(36, 68, t_r, 15, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
    els.append(kit.ellipse(92, 68, t_r, 15, fill=s["tint"], stroke=s["stroke"], sw=1.35, role="contour"))
    els.append(_batch_circles([(34, 64, 2.2), (38, 72, 2.2), (90, 64, 2.2), (94, 72, 2.2)], fill=WHITE if mode == "tonsillitis" else s["base"], stroke=s["stroke"], sw=0.95))
    # Tongue base & posterior pharyngeal lymphoid follicles
    els.append(kit.path("M 32 94 Q 64 80 96 94", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(kit.line(54, 74, 74, 74, stroke=p["shade"], sw=0.95, role="detail"))
    return els


RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, str], Dict[str, Any]], List[str]]] = {
    "r01_ovarian_folliculogenesis": r01_ovarian_folliculogenesis,
    "r02_menstrual_hpo_curve": r02_menstrual_hpo_curve,
    "r03_endometrial_histology": r03_endometrial_histology,
    "r04_female_reproductive_tract": r04_female_reproductive_tract,
    "r05_assisted_reproduction_ivf": r05_assisted_reproduction_ivf,
    "r06_mammary_alveolus_lactation": r06_mammary_alveolus_lactation,
    "r07_cervical_vaginal_cytology": r07_cervical_vaginal_cytology,
    "r08_seminiferous_tubule": r08_seminiferous_tubule,
    "r09_sperm_ultrastructure": r09_sperm_ultrastructure,
    "r10_male_reproductive_tract": r10_male_reproductive_tract,
    "r11_sperm_axoneme_cross": r11_sperm_axoneme_cross,
    "r12_placental_anatomy_disc": r12_placental_anatomy_disc,
    "r13_chorionic_villus_section": r13_chorionic_villus_section,
    "r14_spiral_artery_remodeling": r14_spiral_artery_remodeling,
    "r15_fetal_circulation_shunts": r15_fetal_circulation_shunts,
    "r16_umbilical_cord_cross": r16_umbilical_cord_cross,
    "r17_embryo_implantation_gastrula": r17_embryo_implantation_gastrula,
    "r18_sagittal_eye_globe": r18_sagittal_eye_globe,
    "r19_cornea_five_layers": r19_cornea_five_layers,
    "r20_aqueous_drainage_glaucoma": r20_aqueous_drainage_glaucoma,
    "r21_ocular_ray_optics": r21_ocular_ray_optics,
    "r22_retinal_layers_histology": r22_retinal_layers_histology,
    "r23_phototransduction_bilayer": r23_phototransduction_bilayer,
    "r24_cataract_lens_variants": r24_cataract_lens_variants,
    "r25_macular_amd_retinopathy": r25_macular_amd_retinopathy,
    "r26_optic_disc_visual_pathway": r26_optic_disc_visual_pathway,
    "r27_ear_outer_middle_inner": r27_ear_outer_middle_inner,
    "r28_cochlea_organ_of_corti": r28_cochlea_organ_of_corti,
    "r29_hair_cell_stereocilia": r29_hair_cell_stereocilia,
    "r30_vestibular_labyrinth": r30_vestibular_labyrinth,
    "r31_olfactory_epithelium_bulb": r31_olfactory_epithelium_bulb,
    "r32_taste_bud_papillae": r32_taste_bud_papillae,
    "r33_larynx_vocal_folds": r33_larynx_vocal_folds,
    "r34_paranasal_sinuses_nasal": r34_paranasal_sinuses_nasal,
    "r35_tooth_enamel_dentin_pulp": r35_tooth_enamel_dentin_pulp,
    "r36_pharynx_tonsils_salivary": r36_pharynx_tonsils_salivary,
}


# ---------------------------------------------------------------------------
# Scientific Highlight Overlay & Strict Bounds / Primitive Validator
# ---------------------------------------------------------------------------

def _apply_focus_overlay(els: List[str], p: Dict[str, str], s: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """Optional flat-scientific anatomical callout (focus ring, pointer arrow, or marker badge)."""
    out = list(els)
    if "focus_xy" in cfg:
        fx, fy = cfg["focus_xy"]
        fr = cfg.get("focus_r", 6.5)
        fx, fy = _c(fx, 18.0 + fr, 110.0 - fr), _c(fy, 18.0 + fr, 110.0 - fr)
        out.append(_dashed_ellipse(fx, fy, fr, fr, stroke=s["stroke"], sw=1.2, dash="2.8 1.8"))
    if "pointer" in cfg:
        x1, y1, x2, y2 = cfg["pointer"]
        out.append(_arrow(_c(x1), _c(y1), _c(x2), _c(y2), s["stroke"], sw=1.15, head=3.0))
    if "badge_xy" in cfg:
        bx, by = cfg["badge_xy"]
        out.append(kit.circle(_c(bx, 18, 110), _c(by, 18, 110), 2.4, fill=s["base"], stroke=s["stroke"], sw=0.95, role="detail"))
    return out


_COORD_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)")


def _check_icon_strict(iid: str, svg_text: str) -> None:
    """Enforce prompt constraints: 8..50 primitives and painted bounds inside [14, 114]."""
    root = ET.fromstring(svg_text)
    prim_count = 0
    for elem in root.iter():
        tag = kit.local_name(elem.tag)
        if tag in kit.PRIMITIVE_TAGS:
            prim_count += 1
        # Check explicit numeric bounds on simple shapes
        if tag == "circle":
            cx, cy, r = float(elem.attrib["cx"]), float(elem.attrib["cy"]), float(elem.attrib["r"])
            assert 14.0 <= cx - r and cx + r <= 114.0 and 14.0 <= cy - r and cy + r <= 114.0, (
                f"{iid}: circle ({cx},{cy},r={r}) exceeds [14,114]"
            )
        elif tag == "rect":
            x, y, w, h = float(elem.attrib["x"]), float(elem.attrib["y"]), float(elem.attrib["width"]), float(elem.attrib["height"])
            if "transform" not in elem.attrib:
                assert 14.0 <= x and x + w <= 114.0 and 14.0 <= y and y + h <= 114.0, (
                    f"{iid}: rect ({x},{y},{w},{h}) exceeds [14,114]"
                )
        elif tag == "line":
            vals = [float(elem.attrib[k]) for k in ("x1", "y1", "x2", "y2")]
            assert all(14.0 <= v <= 114.0 for v in vals), f"{iid}: line {vals} exceeds [14,114]"
    assert 8 <= prim_count <= 50, f"{iid}: primitive count {prim_count} outside [8, 50]"


def _mk(
    slug: str,
    title: str,
    category: str,
    collection: str,
    palette: str,
    sec_palette: str,
    renderer: str,
    cfg: Dict[str, Any],
    tags: Sequence[str],
    ontology: Sequence[str],
) -> Dict[str, Any]:
    return {
        "id": f"{PREFIX}{slug}",
        "title": title,
        "category": category,
        "collection": collection,
        "palette": palette,
        "sec_palette": sec_palette,
        "renderer": renderer,
        "cfg": cfg,
        "tags": list(tags),
        "ontology": list(ontology),
    }


def _expand_group(
    renderer: str,
    collection: str,
    default_cat: str,
    base_tags: Sequence[str],
    base_ont: Sequence[str],
    specs: Sequence[Tuple[str, str, str, str, str, Dict[str, Any], Sequence[str]]],
) -> List[Dict[str, Any]]:
    """Expand compact (slug, title, cat_or_empty, pal, sec_pal, cfg, extra_tags) tuples into full icon specs."""
    out: List[Dict[str, Any]] = []
    for slug, title, cat, pal, sec, cfg, extra_tags in specs:
        out.append(
            _mk(
                slug=slug,
                title=title,
                category=cat or default_cat,
                collection=collection,
                palette=pal,
                sec_palette=sec,
                renderer=renderer,
                cfg=cfg,
                tags=list(base_tags) + list(extra_tags),
                ontology=list(base_ont),
            )
        )
    return out


# ===========================================================================
# CURATED 850-ICON CATALOG — GROUPS A, B, C (404 icons)
# ===========================================================================

def _catalog_groups_abc() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    # 1. Ovarian Folliculogenesis (26 icons)
    items.extend(_expand_group(
        "r01_ovarian_folliculogenesis", "Ovarian Folliculogenesis", "animals-anatomy",
        ("ovary", "folliculogenesis", "reproductive"), ("UBERON:0001305", "GO:0001541"),
        [
            ("primordial_follicle", "Primordial Ovarian Follicle", "cells-immune", "dusty_plum", "terracotta", {"stage": "primordial", "rot": 0}, ("primordial", "oocyte")),
            ("primordial_follicle_activation", "Primordial Follicle Activation", "cells-immune", "slate_blue", "muted_ochre", {"stage": "primordial", "rot": 22, "focus_xy": (64, 64), "focus_r": 14}, ("activation", "pi3k")),
            ("primary_unilaminar_follicle", "Primary Unilaminar Follicle", "cells-immune", "dusty_plum", "terracotta", {"stage": "primary", "rot": 10}, ("primary", "granulosa")),
            ("primary_multilaminar_follicle", "Primary Multilaminar Follicle", "cells-immune", "sage_teal", "terracotta", {"stage": "primary", "rot": 35, "focus_xy": (64, 42), "focus_r": 7}, ("multilaminar", "cuboidal")),
            ("secondary_preantral_follicle", "Secondary Preantral Follicle", "cells-immune", "dusty_plum", "muted_ochre", {"stage": "secondary", "rot": 5}, ("preantral", "theca")),
            ("secondary_follicle_zona_pellucida", "Secondary Follicle Zona Pellucida", "cells-immune", "slate_blue", "terracotta", {"stage": "secondary", "rot": 28, "focus_xy": (64, 64), "focus_r": 12}, ("zona pellucida", "zp3")),
            ("early_antral_follicle", "Early Antral Ovarian Follicle", "animals-anatomy", "slate_blue", "terracotta", {"stage": "early_antral", "rot": 15, "ox_off": 0}, ("antral", "follicular fluid")),
            ("antral_follicle_selection", "Dominant Antral Follicle Selection", "animals-anatomy", "sage_teal", "muted_ochre", {"stage": "early_antral", "rot": 40, "ox_off": 3, "focus_xy": (52, 54), "focus_r": 9}, ("dominant follicle", "fsh")),
            ("mature_graafian_follicle", "Mature Graafian Follicle", "animals-anatomy", "dusty_plum", "terracotta", {"stage": "graafian", "rot": 0, "polar_body": True}, ("graafian", "preovulatory")),
            ("graafian_cumulus_oophorus", "Graafian Follicle Cumulus Oophorus", "cells-immune", "slate_blue", "muted_ochre", {"stage": "graafian", "rot": 14, "focus_xy": (78, 64), "focus_r": 14}, ("cumulus oophorus", "oocyte")),
            ("graafian_corona_radiata", "Graafian Follicle Corona Radiata", "cells-immune", "sage_teal", "terracotta", {"stage": "graafian", "rot": 26, "focus_xy": (78, 64), "focus_r": 11, "polar_body": True}, ("corona radiata", "granulosa")),
            ("graafian_theca_interna", "Graafian Follicle Theca Interna", "cells-immune", "terracotta", "muted_ochre", {"stage": "graafian", "rot": 38, "pointer": (22, 26, 36, 36)}, ("theca interna", "androstenedione")),
            ("graafian_antrum_fluid", "Graafian Follicular Antrum Cavity", "animals-anatomy", "slate_blue", "sage_teal", {"stage": "graafian", "rot": 52, "ox_off": -2, "focus_xy": (52, 64), "focus_r": 16}, ("antrum", "liquor folliculi")),
            ("oocyte_germinal_vesicle", "Oocyte Germinal Vesicle Arrest", "cells-immune", "dusty_plum", "sage_teal", {"stage": "secondary", "rot": 48, "ox_off": -2, "badge_xy": (62, 62)}, ("germinal vesicle", "prophase i")),
            ("oocyte_metaphase_ii", "Mature Metaphase II Oocyte", "cells-immune", "terracotta", "slate_blue", {"stage": "graafian", "rot": 64, "polar_body": True, "badge_xy": (86, 56)}, ("metaphase ii", "polar body")),
            ("ovulation_follicle_rupture", "Ovulation Follicular Stigma Rupture", "animals-anatomy", "terracotta", "slate_blue", {"stage": "ovulation", "rot": 0}, ("ovulation", "stigma")),
            ("ovulation_cumulus_extrusion", "Ovulatory Cumulus-Oocyte Extrusion", "animals-anatomy", "dusty_plum", "muted_ochre", {"stage": "ovulation", "rot": 24, "ox_off": 2, "oy_off": -3}, ("extrusion", "lh surge")),
            ("ovulation_matrix_proteolysis", "Ovulatory Matrix Metalloproteinase Rupture", "signaling-arrows", "sage_teal", "terracotta", {"stage": "ovulation", "rot": 42, "ox_off": -2, "oy_off": 3, "focus_xy": (78, 64), "focus_r": 9}, ("proteolysis", "mmp")),
            ("corpus_hemorrhagicum", "Corpus Hemorrhagicum", "clinical-medical", "terracotta", "dusty_plum", {"stage": "corpus_hemorrhagicum", "rot": 10, "lobes": 9}, ("hemorrhagic", "post-ovulatory")),
            ("corpus_luteum_mature", "Mature Progesterone-Secreting Corpus Luteum", "animals-anatomy", "muted_ochre", "terracotta", {"stage": "corpus_luteum", "rot": 0, "lobes": 10}, ("corpus luteum", "progesterone")),
            ("corpus_luteum_angiogenesis", "Corpus Luteum Luteal Angiogenesis", "animals-anatomy", "muted_ochre", "sage_teal", {"stage": "corpus_luteum", "rot": 25, "lobes": 12, "focus_xy": (84, 54), "focus_r": 9}, ("angiogenesis", "vegf")),
            ("corpus_luteum_pregnancy", "Corpus Luteum of Pregnancy (hCG Rescued)", "clinical-medical", "muted_ochre", "dusty_plum", {"stage": "corpus_luteum", "rot": 45, "lobes": 11, "ox_off": 3}, ("hcg", "luteal rescue")),
            ("corpus_albicans_regression", "Regressing Corpus Albicans Scar", "animals-anatomy", "lab_graphite", "slate_blue", {"stage": "corpus_albicans", "rot": 15, "lobes": 8}, ("corpus albicans", "luteolysis")),
            ("follicular_atresia_apoptosis", "Atretic Ovarian Follicle Apoptosis", "cells-immune", "lab_graphite", "terracotta", {"stage": "atretic", "rot": 20}, ("atresia", "apoptosis")),
            ("pcos_polycystic_ovary", "Polycystic Ovary Morphology (PCOS)", "clinical-medical", "dusty_plum", "terracotta", {"stage": "pcos", "rot": 0, "n_cysts": 11}, ("pcos", "anovulation")),
            ("pcos_theca_hyperplasia", "PCOS Stromal & Theca Hyperplasia", "clinical-medical", "terracotta", "muted_ochre", {"stage": "pcos", "rot": 18, "n_cysts": 13, "focus_xy": (64, 64), "focus_r": 14}, ("hyperandrogenism", "stroma")),
        ],
    ))

    # 2. Menstrual Cycle & HPO Hormone Curves (24 icons)
    items.extend(_expand_group(
        "r02_menstrual_hpo_curve", "Menstrual Cycle & HPO Axis", "signaling-arrows",
        ("menstrual cycle", "hpo axis", "endocrinology"), ("GO:0042698", "NCIT:C16838"),
        [
            ("hpo_normal_28day_cycle", "Normal 28-Day Menstrual Hormone Cycle", "signaling-arrows", "slate_blue", "terracotta", {"mode": "normal_cycle", "ov_x": 64}, ("lh", "fsh", "estradiol", "progesterone")),
            ("hpo_lh_ovulatory_surge", "Mid-Cycle Luteinizing Hormone (LH) Surge", "signaling-arrows", "dusty_plum", "terracotta", {"mode": "normal_cycle", "ov_x": 64, "lh_peak": 22, "focus_xy": (64, 28), "focus_r": 8}, ("lh surge", "ovulation")),
            ("hpo_fsh_follicular_recruitment", "Early Follicular FSH Recruitment Rise", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "normal_cycle", "ov_x": 66, "lh_peak": 28, "focus_xy": (34, 60), "focus_r": 9}, ("fsh", "follicular")),
            ("hpo_estradiol_biphasic_peak", "Estradiol Pre-Ovulatory Positive Feedback Peak", "signaling-arrows", "terracotta", "muted_ochre", {"mode": "normal_cycle", "ov_x": 64, "e2_peak": 34, "focus_xy": (58, 38), "focus_r": 8}, ("estradiol", "positive feedback")),
            ("hpo_progesterone_luteal_plateau", "Luteal Phase Progesterone Plateau", "signaling-arrows", "muted_ochre", "dusty_plum", {"mode": "normal_cycle", "ov_x": 62, "p4_peak": 30, "focus_xy": (84, 38), "focus_r": 10}, ("progesterone", "luteal")),
            ("hpo_gnrh_pulsatility", "Hypothalamic GnRH Pulsatile Release Profile", "signaling-arrows", "slate_blue", "sage_teal", {"mode": "normal_cycle", "ov_x": 60, "lh_peak": 25, "pointer": (26, 36, 56, 36)}, ("gnrh", "hypothalamus")),
            ("hpo_inhibin_b_follicular", "Follicular Inhibin B Negative Feedback", "signaling-arrows", "sage_teal", "terracotta", {"mode": "normal_cycle", "ov_x": 68, "e2_peak": 38, "badge_xy": (44, 52)}, ("inhibin b", "granulosa")),
            ("hpo_inhibin_a_luteal", "Luteal Inhibin A Suppression Profile", "signaling-arrows", "dusty_plum", "sage_teal", {"mode": "normal_cycle", "ov_x": 64, "p4_peak": 34, "badge_xy": (86, 48)}, ("inhibin a", "luteal")),
            ("hpo_menstrual_phase_shedding", "Menstrual Phase Hormone Withdrawal", "clinical-medical", "terracotta", "slate_blue", {"mode": "normal_cycle", "ov_x": 66, "focus_xy": (28, 96), "focus_r": 10}, ("menses", "withdrawal")),
            ("hpo_proliferative_endometrium_sync", "Proliferative Phase Estrogen-Endometrium Sync", "animals-anatomy", "slate_blue", "terracotta", {"mode": "normal_cycle", "ov_x": 64, "focus_xy": (48, 96), "focus_r": 10}, ("proliferative", "endometrium")),
            ("hpo_secretory_endometrium_sync", "Secretory Phase Progesterone-Endometrium Sync", "animals-anatomy", "muted_ochre", "terracotta", {"mode": "normal_cycle", "ov_x": 64, "focus_xy": (86, 96), "focus_r": 11}, ("secretory", "endometrium")),
            ("hpo_implantation_window_curve", "Mid-Luteal Window of Implantation (Days 20-24)", "clinical-medical", "sage_teal", "terracotta", {"mode": "normal_cycle", "ov_x": 60, "focus_xy": (84, 92), "focus_r": 9}, ("implantation window", "receptivity")),
            ("hpo_luteal_phase_defect", "Luteal Phase Deficiency (Low Progesterone)", "clinical-medical", "terracotta", "lab_graphite", {"mode": "luteal_defect", "ov_x": 64}, ("luteal defect", "infertility")),
            ("hpo_anovulatory_cycle", "Anovulatory Monophasic Hormone Cycle", "clinical-medical", "lab_graphite", "terracotta", {"mode": "anovulatory", "ov_x": 64}, ("anovulation", "absent lh surge")),
            ("hpo_pcos_elevated_lh_fsh", "PCOS Elevated LH:FSH Ratio Profile", "clinical-medical", "dusty_plum", "terracotta", {"mode": "pcos_hpo", "ov_x": 64}, ("pcos", "lh fsh ratio")),
            ("hpo_menopause_hypergonadotropic", "Menopause Hypergonadotropic Hypogonadism", "clinical-medical", "lab_graphite", "dusty_plum", {"mode": "menopause", "ov_x": 64}, ("menopause", "high fsh")),
            ("hpo_perimenopause_transition", "Perimenopause Shortened Follicular Phase", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "normal_cycle", "ov_x": 52, "lh_peak": 24, "e2_peak": 32}, ("perimenopause", "ovarian reserve")),
            ("hpo_cocp_suppression", "Combined Oral Contraceptive HPO Suppression", "clinical-medical", "slate_blue", "sage_teal", {"mode": "cocp", "ov_x": 64}, ("contraception", "suppression")),
            ("hpo_early_pregnancy_hcg_rescue", "Early Pregnancy hCG Progesterone Continuation", "clinical-medical", "sage_teal", "terracotta", {"mode": "pregnancy_hcg", "ov_x": 60}, ("pregnancy", "hcg", "progesterone")),
            ("hpo_basal_body_temp_shift", "Biphasic Basal Body Temperature Thermogenic Shift", "clinical-medical", "terracotta", "muted_ochre", {"mode": "normal_cycle", "ov_x": 64, "pointer": (66, 56, 86, 40)}, ("bbt", "thermogenic")),
            ("hpo_short_follicular_cycle", "Shortened 24-Day Ovulatory Cycle", "signaling-arrows", "slate_blue", "muted_ochre", {"mode": "normal_cycle", "ov_x": 54, "lh_peak": 27}, ("short cycle", "ovulation")),
            ("hpo_delayed_ovulation_cycle", "Delayed Ovulation 34-Day Cycle", "signaling-arrows", "dusty_plum", "slate_blue", {"mode": "normal_cycle", "ov_x": 76, "lh_peak": 27}, ("oligomenorrhea", "delayed ovulation")),
            ("hpo_controlled_ovarian_stimulation", "Controlled Ovarian Hyperstimulation (IVF)", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "normal_cycle", "ov_x": 62, "e2_peak": 25, "lh_peak": 22}, ("ivf", "gonadotropin")),
            ("hpo_gnrh_antagonist_protocol", "GnRH Antagonist Premature LH Surge Block", "clinical-medical", "slate_blue", "dusty_plum", {"mode": "cocp", "ov_x": 68, "focus_xy": (68, 56), "focus_r": 9}, ("gnrh antagonist", "art")),
        ],
    ))

    # 3. Endometrial Histology (24 icons)
    items.extend(_expand_group(
        "r03_endometrial_histology", "Endometrial Histology", "animals-anatomy",
        ("endometrium", "uterus", "histology"), ("UBERON:0001295",),
        [
            ("endometrium_menstrual_shedding", "Menstrual Phase Endometrial Shedding", "animals-anatomy", "terracotta", "dusty_plum", {"phase": "menstrual", "n_glands": 3}, ("menstrual", "ischemia")),
            ("endometrium_early_proliferative", "Early Proliferative Endometrium", "animals-anatomy", "slate_blue", "terracotta", {"phase": "proliferative", "n_glands": 3}, ("proliferative", "straight glands")),
            ("endometrium_late_proliferative", "Late Proliferative Mitotic Endometrium", "animals-anatomy", "slate_blue", "dusty_plum", {"phase": "proliferative", "n_glands": 5}, ("mitotic", "estrogen")),
            ("endometrium_early_secretory", "Early Secretory Subnuclear Vacuole Phase", "animals-anatomy", "sage_teal", "terracotta", {"phase": "secretory", "n_glands": 4}, ("secretory", "vacuoles")),
            ("endometrium_mid_secretory_sawtooth", "Mid-Secretory Sawtooth Endometrial Glands", "animals-anatomy", "dusty_plum", "terracotta", {"phase": "secretory", "n_glands": 5}, ("sawtooth", "glycogen")),
            ("endometrium_late_secretory_spiral", "Late Secretory Pre-Decidual Spiral Arterioles", "animals-anatomy", "terracotta", "muted_ochre", {"phase": "secretory", "n_glands": 4, "focus_xy": (64, 60), "focus_r": 12}, ("spiral arteriole", "predecidual")),
            ("endometrium_decidual_reaction", "Decidualized Gravid Endometrium", "animals-anatomy", "sage_teal", "muted_ochre", {"phase": "decidual", "n_glands": 4}, ("decidua", "implantation")),
            ("endometrium_pinopode_receptivity", "Apical Pinopodes & Blastocyst Apposition", "cells-immune", "dusty_plum", "sage_teal", {"phase": "decidual", "n_glands": 3, "focus_xy": (64, 24), "focus_r": 9}, ("pinopodes", "apposition")),
            ("endometrium_stratum_basalis", "Endometrial Stratum Basalis Stem Niche", "animals-anatomy", "slate_blue", "sage_teal", {"phase": "proliferative", "n_glands": 4, "focus_xy": (64, 79), "focus_r": 10}, ("basalis", "regeneration")),
            ("endometrium_stratum_functionalis", "Endometrial Stratum Functionalis Layer", "animals-anatomy", "dusty_plum", "terracotta", {"phase": "secretory", "n_glands": 4, "pointer": (24, 50, 38, 50)}, ("functionalis", "mucosa")),
            ("endometrium_myometrial_junction", "Endometrial-Myometrial Junctional Zone", "animals-anatomy", "terracotta", "slate_blue", {"phase": "proliferative", "n_glands": 4, "focus_xy": (64, 92), "focus_r": 11}, ("myometrium", "junctional zone")),
            ("endometrial_polyp_benign", "Benign Pedunculated Endometrial Polyp", "clinical-medical", "terracotta", "dusty_plum", {"phase": "polyp", "n_glands": 4}, ("polyp", "hysteroscopy")),
            ("endometrial_polyp_vascular_core", "Endometrial Polyp Fibrovascular Stalk", "clinical-medical", "dusty_plum", "terracotta", {"phase": "polyp", "n_glands": 3, "focus_xy": (64, 52), "focus_r": 10}, ("polyp", "vascular")),
            ("adenomyosis_myometrial_invasion", "Adenomyosis Ectopic Myometrial Glands", "clinical-medical", "terracotta", "slate_blue", {"phase": "adenomyosis", "n_glands": 4}, ("adenomyosis", "myometrium")),
            ("adenomyosis_focal_nodule", "Focal Adenomyoma Myometrial Island", "clinical-medical", "dusty_plum", "terracotta", {"phase": "adenomyosis", "n_glands": 3, "focus_xy": (78, 96), "focus_r": 10}, ("adenomyoma", "dysmenorrhea")),
            ("endometrial_hyperplasia_simple", "Endometrial Hyperplasia Without Atypia", "clinical-medical", "muted_ochre", "terracotta", {"phase": "hyperplasia", "n_glands": 5}, ("hyperplasia", "unopposed estrogen")),
            ("endometrial_hyperplasia_atypical", "Atypical Endometrial Hyperplasia (EIN)", "clinical-medical", "terracotta", "dusty_plum", {"phase": "hyperplasia", "n_glands": 6}, ("atypia", "ein")),
            ("endometriosis_ectopic_implant", "Endometriosis Ectopic Peritoneal Gland", "clinical-medical", "terracotta", "sage_teal", {"phase": "menstrual", "n_glands": 4, "focus_xy": (66, 38), "focus_r": 11}, ("endometriosis", "retrograde")),
            ("endometrium_atrophic_postmenopausal", "Atrophic Postmenopausal Endometrium", "clinical-medical", "lab_graphite", "slate_blue", {"phase": "menstrual", "n_glands": 2}, ("atrophy", "postmenopausal")),
            ("endometrium_asherman_synechiae", "Intrauterine Adhesion Endometrial Fibrosis", "clinical-medical", "lab_graphite", "terracotta", {"phase": "proliferative", "n_glands": 2, "pointer": (40, 40, 88, 40)}, ("synechiae", "fibrosis")),
            ("endometrium_spiral_vasoconstriction", "Prostaglandin Spiral Arteriole Vasoconstriction", "signaling-arrows", "terracotta", "muted_ochre", {"phase": "menstrual", "n_glands": 3, "focus_xy": (38, 80), "focus_r": 9}, ("vasoconstriction", "pgf2a")),
            ("endometrium_endometritis_infiltrate", "Chronic Endometritis Plasma Cell Infiltrate", "clinical-medical", "dusty_plum", "terracotta", {"phase": "proliferative", "n_glands": 4, "badge_xy": (52, 58)}, ("endometritis", "inflammation")),
            ("endometrium_luteal_nk_cells", "Uterine Natural Killer (uNK) Decidual Niche", "cells-immune", "sage_teal", "dusty_plum", {"phase": "decidual", "n_glands": 4, "badge_xy": (78, 54)}, ("unk cells", "immune tolerance")),
            ("endometrium_secretory_exhaustion", "Progestin-Induced Decidualized Atrophy", "clinical-medical", "slate_blue", "lab_graphite", {"phase": "secretory", "n_glands": 3}, ("progestin", "contraceptive")),
        ],
    ))

    # 4. Female Reproductive Tract (24 icons)
    items.extend(_expand_group(
        "r04_female_reproductive_tract", "Female Reproductive Anatomy", "animals-anatomy",
        ("uterus", "fallopian tube", "female reproductive"), ("UBERON:0000995", "UBERON:0003889"),
        [
            ("uterus_normal_coronal", "Normal Female Reproductive Tract (Coronal)", "animals-anatomy", "terracotta", "dusty_plum", {"variant": "normal"}, ("uterus", "ovaries")),
            ("uterus_fundus_highlight", "Uterine Fundus & Myometrial Wall", "animals-anatomy", "dusty_plum", "terracotta", {"variant": "normal", "focus_xy": (64, 38), "focus_r": 12}, ("fundus", "myometrium")),
            ("fallopian_ampulla_fertilization", "Fallopian Tube Ampulla Fertilization Site", "animals-anatomy", "sage_teal", "terracotta", {"variant": "normal", "focus_xy": (96, 38), "focus_r": 10}, ("ampulla", "fertilization")),
            ("fallopian_fimbriae_oocyte_capture", "Fallopian Infundibulum & Fimbriae Capture", "animals-anatomy", "slate_blue", "terracotta", {"variant": "normal", "focus_xy": (24, 54), "focus_r": 10}, ("fimbriae", "infundibulum")),
            ("uterine_cervix_endocervical_canal", "Uterine Cervix & Endocervical Canal", "animals-anatomy", "dusty_plum", "sage_teal", {"variant": "normal", "focus_xy": (64, 88), "focus_r": 10}, ("cervix", "internal os")),
            ("bicornuate_uterus_anomaly", "Bicornuate Uterus (Mullerian Anomaly)", "clinical-medical", "terracotta", "slate_blue", {"variant": "bicornuate"}, ("bicornuate", "mullerian")),
            ("septate_uterus_anomaly", "Septate Uterus Midline Fibrous Septum", "clinical-medical", "dusty_plum", "terracotta", {"variant": "septate"}, ("septate uterus", "recurrent loss")),
            ("unicornuate_uterus_anomaly", "Unicornuate Uterus Hemihypoplasia", "clinical-medical", "slate_blue", "terracotta", {"variant": "unicornuate"}, ("unicornuate", "congenital")),
            ("iud_intrauterine_device", "Intrauterine Contraceptive Device (IUD)", "clinical-medical", "sage_teal", "terracotta", {"variant": "iud"}, ("iud", "contraception")),
            ("iud_levonorgestrel_system", "Hormonal Intrauterine System Placement", "clinical-medical", "slate_blue", "muted_ochre", {"variant": "iud", "focus_xy": (64, 60), "focus_r": 12}, ("levonorgestrel", "ius")),
            ("leiomyoma_submucosal_fibroid", "Submucosal Uterine Leiomyoma (Fibroid)", "clinical-medical", "terracotta", "dusty_plum", {"variant": "fibroid_submucosal"}, ("fibroid", "submucosal")),
            ("leiomyoma_subserosal_fibroid", "Subserosal Pedunculated Uterine Fibroid", "clinical-medical", "dusty_plum", "terracotta", {"variant": "fibroid_subserosal"}, ("fibroid", "subserosal")),
            ("leiomyoma_intramural_fibroid", "Intramural Myometrial Uterine Fibroid", "clinical-medical", "terracotta", "muted_ochre", {"variant": "fibroid_intramural"}, ("fibroid", "intramural")),
            ("ectopic_pregnancy_ampullary", "Ampullary Ectopic Tubal Pregnancy", "clinical-medical", "terracotta", "slate_blue", {"variant": "ectopic_ampulla"}, ("ectopic pregnancy", "ampulla")),
            ("ectopic_pregnancy_isthmic", "Isthmic Tubal Ectopic Implantation", "clinical-medical", "dusty_plum", "terracotta", {"variant": "normal", "marker_xy": (84, 40)}, ("ectopic", "isthmus")),
            ("ectopic_pregnancy_cornual", "Interstitial Cornual Ectopic Pregnancy", "clinical-medical", "terracotta", "sage_teal", {"variant": "normal", "marker_xy": (78, 43)}, ("cornual", "ectopic")),
            ("ectopic_pregnancy_ovarian", "Primary Ovarian Ectopic Pregnancy", "clinical-medical", "muted_ochre", "terracotta", {"variant": "normal", "marker_xy": (99, 60)}, ("ovarian ectopic", "hemoperitoneum")),
            ("bilateral_tubal_ligation", "Bilateral Tubal Ligation Sterilization", "clinical-medical", "slate_blue", "terracotta", {"variant": "tubal_ligation"}, ("tubal ligation", "sterilization")),
            ("hydrosalpinx_distended_tube", "Hydrosalpinx Distended Fallopian Tube", "clinical-medical", "slate_blue", "sage_teal", {"variant": "hydrosalpinx"}, ("hydrosalpinx", "tubal factor")),
            ("salpingitis_pelvic_inflammation", "Acute Salpingitis Pelvic Inflammatory Disease", "clinical-medical", "terracotta", "muted_ochre", {"variant": "hydrosalpinx", "focus_xy": (98, 44), "focus_r": 11}, ("salpingitis", "pid")),
            ("cervical_carcinoma_lesion", "Cervical Squamous Cell Carcinoma Lesion", "clinical-medical", "dusty_plum", "terracotta", {"variant": "cervical_lesion"}, ("cervical cancer", "hpv")),
            ("ovarian_cyst_functional", "Functional Ovarian Follicular Cyst", "clinical-medical", "sage_teal", "dusty_plum", {"variant": "normal", "marker_xy": (29, 60)}, ("ovarian cyst", "adnexa")),
            ("endometrial_carcinoma_cavity", "Endometrial Adenocarcinoma Cavity Mass", "clinical-medical", "terracotta", "lab_graphite", {"variant": "normal", "marker_xy": (64, 58)}, ("endometrial cancer", "malignancy")),
            ("hysterosalpingography_patency", "Hysterosalpingography Tubal Patency Flow", "labware-assays", "slate_blue", "sage_teal", {"variant": "normal", "pointer": (64, 96, 64, 56)}, ("hsg", "patency")),
        ],
    ))

    # 5. Assisted Reproduction & IVF (26 icons)
    items.extend(_expand_group(
        "r05_assisted_reproduction_ivf", "Assisted Reproduction & IVF", "labware-assays",
        ("ivf", "embryology", "art"), ("NCIT:C15235", "UBERON:0000922"),
        [
            ("icsi_microinjection", "Intracytoplasmic Sperm Injection (ICSI)", "labware-assays", "slate_blue", "terracotta", {"stage": "icsi"}, ("icsi", "microinjection")),
            ("icsi_polar_body_alignment", "ICSI 12-O'Clock Polar Body Spindle Safety", "labware-assays", "dusty_plum", "sage_teal", {"stage": "icsi", "focus_xy": (62, 45), "focus_r": 7}, ("polar body", "meiotic spindle")),
            ("icsi_piezo_zona_penetration", "Piezo-Assisted Oocyte Microinjection", "labware-assays", "sage_teal", "terracotta", {"stage": "icsi", "focus_xy": (80, 64), "focus_r": 8}, ("piezo", "oolemma")),
            ("pgt_a_trophectoderm_biopsy", "PGT-A Trophectoderm Blastocyst Biopsy", "labware-assays", "slate_blue", "muted_ochre", {"stage": "pgt_biopsy"}, ("pgt-a", "trophectoderm", "biopsy")),
            ("pgt_m_monogenic_biopsy", "PGT-M Monogenic Embryo Biopsy", "dna-rna-crispr", "dusty_plum", "terracotta", {"stage": "pgt_biopsy", "focus_xy": (88, 64), "focus_r": 8}, ("pgt-m", "genetic testing")),
            ("pgt_sr_translocation_biopsy", "PGT-SR Structural Rearrangement Biopsy", "dna-rna-crispr", "sage_teal", "dusty_plum", {"stage": "pgt_biopsy", "focus_xy": (52, 62), "focus_r": 10}, ("pgt-sr", "chromosomal")),
            ("laser_assisted_hatching", "Laser-Assisted Zona Pellucida Hatching", "labware-assays", "terracotta", "slate_blue", {"stage": "assisted_hatching"}, ("assisted hatching", "laser")),
            ("blastomere_cleavage_biopsy", "Day-3 Cleavage-Stage Blastomere Biopsy", "labware-assays", "muted_ochre", "slate_blue", {"stage": "assisted_hatching", "focus_xy": (68, 58), "focus_r": 8}, ("blastomere", "day 3")),
            ("oocyte_vitrification_cryo", "Oocyte Ultra-Rapid Vitrification", "labware-assays", "slate_blue", "sage_teal", {"stage": "vitrification"}, ("vitrification", "cryopreservation")),
            ("embryo_blastocyst_vitrification", "Blastocyst Cryopreservation Carrier", "labware-assays", "sage_teal", "dusty_plum", {"stage": "vitrification", "focus_xy": (64, 74), "focus_r": 10}, ("cryopreservation", "liquid nitrogen")),
            ("fertilization_2pn_zygote", "Normal 2PN Pronuclear Zygote (Day 1)", "cells-immune", "dusty_plum", "terracotta", {"stage": "2pn"}, ("2pn", "zygote", "pronuclei")),
            ("fertilization_pronuclear_syngamy", "Maternal & Paternal Pronuclear Syngamy", "cells-immune", "slate_blue", "muted_ochre", {"stage": "2pn", "focus_xy": (64, 64), "focus_r": 15}, ("syngamy", "fertilization")),
            ("fertilization_polar_bodies_check", "Second Polar Body Extrusion Check", "cells-immune", "sage_teal", "terracotta", {"stage": "2pn", "focus_xy": (66, 31), "focus_r": 8}, ("polar body", "diploid")),
            ("cleavage_4cell_embryo", "Day-2 4-Cell Cleavage Embryo", "cells-immune", "slate_blue", "terracotta", {"stage": "4cell"}, ("4-cell", "cleavage")),
            ("cleavage_4cell_symmetric", "Grade-1 Symmetric 4-Cell Blastomeres", "cells-immune", "sage_teal", "muted_ochre", {"stage": "4cell", "focus_xy": (53, 53), "focus_r": 13}, ("grading", "blastomeres")),
            ("cleavage_8cell_embryo", "Day-3 8-Cell Cleavage Embryo", "cells-immune", "dusty_plum", "sage_teal", {"stage": "8cell"}, ("8-cell", "embryonic genome")),
            ("cleavage_8cell_compaction_onset", "8-Cell Embryonic Genome Activation", "cells-immune", "terracotta", "slate_blue", {"stage": "8cell", "focus_xy": (64, 64), "focus_r": 12}, ("ega", "cleavage")),
            ("compacted_morula_day4", "Day-4 Compacted Morula (16-32 Cell)", "cells-immune", "muted_ochre", "terracotta", {"stage": "morula"}, ("morula", "compaction")),
            ("morula_cavitation_early", "Late Morula Early Cavitation Transition", "cells-immune", "sage_teal", "slate_blue", {"stage": "morula", "focus_xy": (64, 64), "focus_r": 10}, ("cavitation", "morula")),
            ("expanded_blastocyst_day5", "Day-5 Expanded Blastocyst (ICM & TE)", "cells-immune", "slate_blue", "terracotta", {"stage": "blastocyst"}, ("blastocyst", "icm", "trophectoderm")),
            ("blastocyst_inner_cell_mass", "Blastocyst Pluripotent Inner Cell Mass", "cells-immune", "dusty_plum", "terracotta", {"stage": "blastocyst", "focus_xy": (50, 64), "focus_r": 13}, ("icm", "epiblast", "esc")),
            ("blastocyst_trophectoderm_ring", "Blastocyst Polar & Mural Trophectoderm", "cells-immune", "sage_teal", "muted_ochre", {"stage": "blastocyst", "focus_xy": (84, 44), "focus_r": 10}, ("trophectoderm", "placenta")),
            ("blastocyst_blastocoel_cavity", "Blastocyst Fluid-Filled Blastocoel", "cells-immune", "slate_blue", "sage_teal", {"stage": "blastocyst", "focus_xy": (73, 64), "focus_r": 14}, ("blastocoel", "na/k atpase")),
            ("hatching_blastocyst_day6", "Day-6 Hatching Blastocyst", "cells-immune", "terracotta", "slate_blue", {"stage": "hatching_blastocyst"}, ("hatching", "zona escape")),
            ("hatching_blastocyst_transfer", "Single Embryo Transfer (SET) Ready Blastocyst", "clinical-medical", "sage_teal", "terracotta", {"stage": "hatching_blastocyst", "pointer": (18, 64, 34, 64)}, ("embryo transfer", "ivf")),
            ("oocyte_pronuclear_mitochondria", "Mitochondrial Replacement Therapy (MRT) Spindle", "labware-assays", "dusty_plum", "muted_ochre", {"stage": "icsi", "badge_xy": (54, 64)}, ("mrt", "mitochondrial")),
        ],
    ))

    # 6. Mammary Gland & Lactation (22 icons)
    items.extend(_expand_group(
        "r06_mammary_alveolus_lactation", "Mammary Gland & Lactation", "animals-anatomy",
        ("mammary gland", "lactation", "alveolus"), ("UBERON:0001911", "GO:0007595"),
        [
            ("mammary_lactating_alveolus", "Lactating Mammary Secretory Alveolus", "animals-anatomy", "slate_blue", "muted_ochre", {"mode": "lactating", "rot": 0}, ("lactocytes", "milk")),
            ("mammary_milk_fat_globule", "Apocrine Milk Fat Globule Secretion", "organelles", "muted_ochre", "terracotta", {"mode": "lactating", "rot": 15, "focus_xy": (58, 54), "focus_r": 8}, ("lipid droplet", "apocrine")),
            ("mammary_casein_exocytosis", "Merocrine Casein Micelle Exocytosis", "organelles", "slate_blue", "sage_teal", {"mode": "lactating", "rot": 30, "focus_xy": (64, 60), "focus_r": 10}, ("casein", "exocytosis")),
            ("mammary_prolactin_lactogenesis", "Prolactin-Stimulated Lactogenesis II", "signaling-arrows", "dusty_plum", "muted_ochre", {"mode": "lactating", "rot": 45, "pointer": (20, 30, 36, 40)}, ("prolactin", "stat5")),
            ("mammary_oxytocin_letdown", "Oxytocin Myoepithelial Milk Ejection Reflex", "signaling-arrows", "terracotta", "slate_blue", {"mode": "oxytocin_letdown", "rot": 0}, ("oxytocin", "let-down")),
            ("mammary_myoepithelial_basket", "Contractile Myoepithelial Basket Cells", "cells-immune", "sage_teal", "terracotta", {"mode": "oxytocin_letdown", "rot": 22, "focus_xy": (34, 34), "focus_r": 10}, ("myoepithelial", "contraction")),
            ("mammary_lactiferous_duct", "Terminal Duct Lobular Unit (TDLU) Duct", "animals-anatomy", "slate_blue", "dusty_plum", {"mode": "lactating", "rot": 12, "focus_xy": (64, 102), "focus_r": 9}, ("tdlu", "lactiferous duct")),
            ("mammary_colostrum_iga", "Colostrum Secretory IgA Transfer", "cells-immune", "sage_teal", "muted_ochre", {"mode": "lactating", "rot": 60, "badge_xy": (64, 92)}, ("colostrum", "siga")),
            ("mammary_resting_nonlactating", "Resting Non-Lactating Mammary Alveolus", "animals-anatomy", "lab_graphite", "slate_blue", {"mode": "resting", "rot": 0, "n_cells": 10}, ("resting", "nulliparous")),
            ("mammary_involution_apoptosis", "Post-Weaning Mammary Involution", "cells-immune", "lab_graphite", "dusty_plum", {"mode": "resting", "rot": 24, "n_cells": 10, "focus_xy": (64, 60), "focus_r": 13}, ("involution", "weaning")),
            ("mammary_dcis_cribriform", "Ductal Carcinoma In Situ (DCIS)", "clinical-medical", "terracotta", "dusty_plum", {"mode": "dcis", "rot": 0}, ("dcis", "in situ")),
            ("mammary_dcis_comedonecrosis", "High-Grade DCIS Comedo Architecture", "clinical-medical", "dusty_plum", "terracotta", {"mode": "dcis", "rot": 18, "focus_xy": (64, 60), "focus_r": 12}, ("comedonecrosis", "dcis")),
            ("mammary_invasive_ductal_ca", "Invasive Ductal Carcinoma Basement Breach", "clinical-medical", "terracotta", "slate_blue", {"mode": "invasive", "rot": 0}, ("idc", "invasion")),
            ("mammary_her2_amplified_idc", "HER2+ Invasive Mammary Carcinoma", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "invasive", "rot": 14, "focus_xy": (94, 60), "focus_r": 12}, ("her2", "breast cancer")),
            ("mammary_triple_negative_idc", "Basal-Like Invasive Mammary Carcinoma", "clinical-medical", "terracotta", "lab_graphite", {"mode": "invasive", "rot": 28, "pointer": (106, 40, 96, 52)}, ("tnbc", "basal-like")),
            ("mammary_galactocele_retention", "Lactational Galactocele Milk Cyst", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "lactating", "rot": 36, "focus_xy": (64, 60), "focus_r": 18}, ("galactocele", "obstruction")),
            ("mammary_lactational_mastitis", "Acute Lactational Mastitis Inflammation", "clinical-medical", "terracotta", "sage_teal", {"mode": "oxytocin_letdown", "rot": 12, "badge_xy": (44, 60)}, ("mastitis", "infection")),
            ("mammary_fibroadenoma_stroma", "Benign Mammary Fibroadenoma Lobule", "clinical-medical", "sage_teal", "lab_graphite", {"mode": "resting", "rot": 40, "n_cells": 12}, ("fibroadenoma", "benign")),
            ("mammary_atypical_ductal_hyperplasia", "Atypical Ductal Hyperplasia (ADH)", "clinical-medical", "muted_ochre", "dusty_plum", {"mode": "dcis", "rot": 32, "n_cells": 12}, ("adh", "risk lesion")),
            ("mammary_lcis_lobular", "Lobular Carcinoma In Situ (LCIS)", "clinical-medical", "slate_blue", "terracotta", {"mode": "dcis", "rot": 48, "focus_xy": (64, 66), "focus_r": 15}, ("lcis", "e-cadherin")),
            ("mammary_tight_junction_closure", "Lactocyte Tight Junction Closure", "receptors-membranes", "slate_blue", "terracotta", {"mode": "lactating", "rot": 75, "focus_xy": (64, 34), "focus_r": 8}, ("tight junction", "blood-milk")),
            ("mammary_er_pr_hormone_receptor", "Luminal ER+/PR+ Mammary Epithelium", "receptors-membranes", "dusty_plum", "sage_teal", {"mode": "resting", "rot": 55, "n_cells": 12, "badge_xy": (64, 32)}, ("estrogen receptor", "luminal")),
        ],
    ))

    # 7. Cervical & Vaginal Cytology (20 icons)
    items.extend(_expand_group(
        "r07_cervical_vaginal_cytology", "Cervical & Vaginal Cytology", "cells-immune",
        ("cervix", "cytology", "epithelium"), ("UBERON:0000002",),
        [
            ("cervix_squamocolumnar_junction", "Cervical Squamocolumnar Transformation Zone", "animals-anatomy", "slate_blue", "terracotta", {"mode": "scj"}, ("scj", "transformation zone")),
            ("cervix_squamous_metaplasia", "Cervical Squamous Metaplasia Transition", "animals-anatomy", "dusty_plum", "terracotta", {"mode": "scj", "focus_xy": (62, 54), "focus_r": 12}, ("metaplasia", "ectocervix")),
            ("cervix_endocervical_crypt", "Endocervical Mucin-Secreting Gland Crypt", "animals-anatomy", "sage_teal", "terracotta", {"mode": "scj", "focus_xy": (80, 62), "focus_r": 11}, ("endocervical", "mucin")),
            ("cervix_nabothian_cyst_zone", "Cervical Nabothian Retention Cyst Zone", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "scj", "badge_xy": (80, 62)}, ("nabothian", "benign")),
            ("cervical_mucus_ferning_ovulatory", "Ovulatory Estrogen-Peak Cervical Mucus Ferning", "labware-assays", "slate_blue", "sage_teal", {"mode": "ferning"}, ("ferning", "spinnbarkeit")),
            ("cervical_mucus_crystallization", "NaCl Arborization Cervical Mucus Assay", "labware-assays", "sage_teal", "muted_ochre", {"mode": "ferning", "focus_xy": (64, 64), "focus_r": 14}, ("arborization", "ovulation")),
            ("cervical_mucus_amniotic_fern", "Amniotic Fluid Ferning (PROM Assay)", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "ferning", "pointer": (24, 32, 46, 52)}, ("prom", "amniotic fluid")),
            ("pap_normal_superficial_squamous", "Normal Superficial Squamous Cervical Cell", "cells-immune", "sage_teal", "slate_blue", {"mode": "superficial", "rot": 0}, ("pap smear", "superficial")),
            ("pap_intermediate_squamous", "Normal Intermediate Squamous Cell", "cells-immune", "slate_blue", "sage_teal", {"mode": "intermediate", "rot": 18}, ("intermediate", "glycogen")),
            ("pap_parabasal_atrophic_cell", "Parabasal Atrophic Squamous Cell", "cells-immune", "lab_graphite", "slate_blue", {"mode": "intermediate", "rot": 40, "focus_xy": (56, 62), "focus_r": 11}, ("parabasal", "atrophic")),
            ("pap_koilocyte_hpv_cytopathic", "HPV Koilocyte Perinuclear Halo (LSIL)", "viruses-microbes", "dusty_plum", "terracotta", {"mode": "koilocyte", "rot": 0}, ("koilocyte", "hpv", "lsil")),
            ("pap_lsil_cin1_cytology", "Low-Grade Squamous Intraepithelial Lesion (LSIL)", "clinical-medical", "terracotta", "dusty_plum", {"mode": "koilocyte", "rot": 22, "focus_xy": (56, 62), "focus_r": 15}, ("cin1", "lsil")),
            ("pap_hsil_cin3_high_nc", "High-Grade Squamous Intraepithelial Lesion (HSIL)", "clinical-medical", "terracotta", "slate_blue", {"mode": "hsil", "rot": 0}, ("hsil", "cin3", "high nc")),
            ("pap_ascus_borderline_atypia", "Atypical Squamous Cells (ASC-US)", "clinical-medical", "muted_ochre", "terracotta", {"mode": "hsil", "rot": 30, "focus_xy": (56, 62), "focus_r": 16}, ("ascus", "cytology")),
            ("pap_hpv16_e6_e7_transformation", "High-Risk HPV-16 Oncogenic Transformation", "viruses-microbes", "dusty_plum", "terracotta", {"mode": "hsil", "rot": 15, "badge_xy": (56, 62)}, ("hpv16", "p16")),
            ("vaginal_lactobacillus_microbiome", "Healthy Lactobacillus Vaginal Microbiome", "viruses-microbes", "sage_teal", "slate_blue", {"mode": "lactobacilli", "rot": 0}, ("lactobacillus", "lactic acid")),
            ("vaginal_crispatus_dominance", "Lactobacillus crispatus Protective Biofilm", "viruses-microbes", "slate_blue", "sage_teal", {"mode": "lactobacilli", "rot": 20, "focus_xy": (78, 78), "focus_r": 13}, ("microbiome", "low ph")),
            ("bacterial_vaginosis_clue_cell", "Bacterial Vaginosis Clue Cell Stippling", "viruses-microbes", "muted_ochre", "terracotta", {"mode": "lactobacilli", "rot": 45, "focus_xy": (56, 62), "focus_r": 18}, ("clue cell", "dysbiosis")),
            ("vaginal_estrogen_maturation_index", "Vaginal Epithelial Maturation Index", "labware-assays", "dusty_plum", "sage_teal", {"mode": "superficial", "rot": 32, "pointer": (88, 86, 64, 66)}, ("maturation index", "estrogen")),
            ("cervix_leep_excision_zone", "Cervical Loop Excision Transformation Margin", "clinical-medical", "terracotta", "slate_blue", {"mode": "scj", "pointer": (62, 22, 62, 48)}, ("leep", "conization")),
        ],
    ))

    # 8. Seminiferous Tubule & Spermatogenesis (26 icons)
    items.extend(_expand_group(
        "r08_seminiferous_tubule", "Spermatogenesis & Seminiferous Tubule", "animals-anatomy",
        ("testis", "seminiferous tubule", "spermatogenesis"), ("UBERON:0001343", "GO:0007283"),
        [
            ("seminiferous_tubule_complete", "Complete Seminiferous Tubule Cross-Section", "animals-anatomy", "slate_blue", "terracotta", {"mode": "complete", "rot": 0}, ("spermatogenesis", "sertoli")),
            ("blood_testis_barrier_tight_junction", "Sertoli Blood-Testis Barrier (Tight Junctions)", "receptors-membranes", "sage_teal", "terracotta", {"mode": "btb_highlight", "rot": 12, "focus_xy": (64, 34), "focus_r": 9}, ("btb", "claudin-11")),
            ("spermatogonial_stem_cell_niche", "Spermatogonial Stem Cell (SSC) Basal Niche", "cells-immune", "slate_blue", "muted_ochre", {"mode": "complete", "rot": 24, "focus_xy": (64, 98), "focus_r": 9}, ("ssc", "gdnf")),
            ("spermatogonia_type_a_b", "Type A & B Spermatogonia Mitotic Ring", "cells-immune", "dusty_plum", "terracotta", {"mode": "complete", "rot": 36, "focus_xy": (96, 64), "focus_r": 9}, ("spermatogonia", "mitosis")),
            ("primary_spermatocyte_meiosis_i", "Primary Spermatocyte Pachytene Meiosis I", "cells-immune", "sage_teal", "dusty_plum", {"mode": "complete", "rot": 48, "focus_xy": (86, 52), "focus_r": 9}, ("spermatocyte", "pachytene")),
            ("secondary_spermatocyte_meiosis_ii", "Secondary Spermatocyte Meiosis II Division", "cells-immune", "slate_blue", "sage_teal", {"mode": "complete", "rot": 60, "focus_xy": (44, 52), "focus_r": 9}, ("meiosis ii", "haploid")),
            ("round_spermatid_spermiogenesis", "Round Spermatid Early Spermiogenesis", "cells-immune", "muted_ochre", "slate_blue", {"mode": "complete", "rot": 18, "focus_xy": (64, 46), "focus_r": 9}, ("spermatid", "spermiogenesis")),
            ("elongating_spermatid_spermiation", "Elongating Spermatids & Luminal Spermiation", "cells-immune", "terracotta", "slate_blue", {"mode": "complete", "rot": 30, "focus_xy": (64, 64), "focus_r": 14}, ("spermiation", "lumen")),
            ("sertoli_nurse_cell_column", "Sertoli Columnar Nurse Cell Architecture", "cells-immune", "sage_teal", "muted_ochre", {"mode": "complete", "rot": 42, "pointer": (64, 24, 64, 48)}, ("sertoli", "inhibin b")),
            ("sertoli_abp_secretion", "Sertoli Androgen-Binding Protein (ABP) Secretion", "proteins-molecules", "slate_blue", "terracotta", {"mode": "complete", "rot": 54, "badge_xy": (64, 64)}, ("abp", "fsh")),
            ("sertoli_amh_fetal_regression", "Sertoli Anti-Mullerian Hormone (AMH)", "proteins-molecules", "dusty_plum", "sage_teal", {"mode": "sertoli_only", "rot": 15, "badge_xy": (64, 40)}, ("amh", "mullerian")),
            ("leydig_interstitial_cluster", "Interstitial Leydig Testosterone-Producing Cluster", "cells-immune", "muted_ochre", "terracotta", {"mode": "leydig_focus", "rot": 0, "focus_xy": (103, 99), "focus_r": 9}, ("leydig", "testosterone")),
            ("leydig_lh_steroidogenesis", "LH-Driven Leydig Cell Steroidogenesis", "signaling-arrows", "terracotta", "muted_ochre", {"mode": "leydig_focus", "rot": 20, "pointer": (82, 102, 95, 100)}, ("lh", "steroidogenesis")),
            ("peritubular_myoid_sheath", "Peritubular Myoid Contractile Lamina", "animals-anatomy", "lab_graphite", "slate_blue", {"mode": "complete", "rot": 66, "focus_xy": (24, 64), "focus_r": 8}, ("myoid", "peristalsis")),
            ("testicular_microvasculature", "Interstitial Testicular Capillary Exchange", "animals-anatomy", "terracotta", "slate_blue", {"mode": "complete", "rot": 8, "focus_xy": (24, 26), "focus_r": 8}, ("capillary", "interstitium")),
            ("sertoli_cell_only_syndrome", "Sertoli-Cell-Only Syndrome (Del Castillo)", "clinical-medical", "lab_graphite", "terracotta", {"mode": "sertoli_only", "rot": 0}, ("azoospermia", "scos")),
            ("maturation_arrest_meiotic", "Spermatogenic Meiotic Maturation Arrest", "clinical-medical", "dusty_plum", "terracotta", {"mode": "meiotic_arrest", "rot": 0}, ("maturation arrest", "azoospermia")),
            ("hypospermatogenesis_reduced", "Hypospermatogenesis Reduced Germ Density", "clinical-medical", "slate_blue", "lab_graphite", {"mode": "meiotic_arrest", "rot": 30}, ("oligozoospermia", "infertility")),
            ("klinefelter_tubular_hyalinization", "Tubular Hyalinization & Leydig Hyperplasia", "clinical-medical", "lab_graphite", "muted_ochre", {"mode": "sertoli_only", "rot": 35, "focus_xy": (103, 99), "focus_r": 9}, ("hyalinization", "hypogonadism")),
            ("chemotherapy_germ_depletion", "Gonadotoxic Germ Cell Depletion", "clinical-medical", "terracotta", "lab_graphite", {"mode": "sertoli_only", "rot": 50}, ("gonadotoxicity", "oncofertility")),
            ("azoospermia_microtese_target", "Micro-TESE Focal Spermatogenesis Tubule", "clinical-medical", "sage_teal", "terracotta", {"mode": "complete", "rot": 72, "pointer": (18, 106, 36, 90)}, ("micro-tese", "noa")),
            ("testicular_immune_privilege", "Testicular Immune Privilege Microenvironment", "cells-immune", "sage_teal", "dusty_plum", {"mode": "btb_highlight", "rot": 28, "focus_xy": (64, 64), "focus_r": 26}, ("immune privilege", "sertoli")),
            ("spermatogenic_wave_stage_viii", "Spermatogenic Epithelial Cycle Stage VIII", "animals-anatomy", "slate_blue", "dusty_plum", {"mode": "complete", "rot": 84}, ("stage viii", "wave")),
            ("retinoic_acid_meiosis_entry", "Retinoic Acid STRA8 Meiotic Entry Signal", "signaling-arrows", "muted_ochre", "sage_teal", {"mode": "meiotic_arrest", "rot": 45, "pointer": (34, 64, 46, 64)}, ("retinoic acid", "stra8")),
            ("intratesticular_testosterone_gradient", "Intratesticular Testosterone Paracrine Gradient", "signaling-arrows", "terracotta", "muted_ochre", {"mode": "leydig_focus", "rot": 36, "pointer": (96, 92, 82, 80)}, ("testosterone", "paracrine")),
            ("germ_cell_neoplasia_in_situ", "Germ Cell Neoplasia In Situ (GCNIS)", "clinical-medical", "dusty_plum", "terracotta", {"mode": "meiotic_arrest", "rot": 15, "badge_xy": (40, 88)}, ("gcnis", "testicular cancer")),
        ],
    ))

    # 9. Sperm Ultrastructure (24 icons)
    items.extend(_expand_group(
        "r09_sperm_ultrastructure", "Spermatozoon Ultrastructure", "cells-immune",
        ("sperm", "spermatozoon", "andrology"), ("CL:0000019", "GO:0030317"),
        [
            ("sperm_normal_ultrastructure", "Normal Mature Spermatozoon Ultrastructure", "cells-immune", "slate_blue", "terracotta", {"variant": "normal", "amp": 7.5, "waves": 1.8}, ("sperm", "flagellum")),
            ("sperm_acrosomal_cap", "Sperm Acrosomal Cap & Hydrolytic Enzymes", "organelles", "dusty_plum", "terracotta", {"variant": "normal", "amp": 6.5, "waves": 1.6, "focus_xy": (24, 64), "focus_r": 10}, ("acrosome", "hyaluronidase")),
            ("sperm_acrosome_reaction", "Zona-Induced Acrosome Reaction Exocytosis", "receptors-membranes", "terracotta", "slate_blue", {"variant": "acrosome_reacted", "amp": 7.5, "waves": 1.8}, ("acrosome reaction", "zp3")),
            ("sperm_haploid_nucleus_protamine", "Protamine-Compacted Haploid Sperm Nucleus", "organelles", "slate_blue", "dusty_plum", {"variant": "normal", "amp": 6.0, "waves": 1.5, "focus_xy": (34, 64), "focus_r": 10}, ("protamine", "chromatin")),
            ("sperm_mitochondrial_midpiece", "Helical Mitochondrial Sheath Midpiece", "organelles", "sage_teal", "muted_ochre", {"variant": "normal", "amp": 7.0, "waves": 1.7, "focus_xy": (60, 64), "focus_r": 12}, ("mitochondria", "atp", "midpiece")),
            ("sperm_centriole_neck_piece", "Sperm Neck & Proximal Centriole", "organelles", "muted_ochre", "slate_blue", {"variant": "normal", "amp": 6.5, "waves": 1.9, "focus_xy": (46, 64), "focus_r": 7}, ("centriole", "neck")),
            ("sperm_principal_piece_flagellum", "Flagellar Principal Piece & Fibrous Sheath", "organelles", "slate_blue", "sage_teal", {"variant": "normal", "amp": 8.5, "waves": 2.1, "focus_xy": (92, 64), "focus_r": 12}, ("principal piece", "motility")),
            ("sperm_capacitation_membrane", "Female Tract Sperm Capacitation", "receptors-membranes", "sage_teal", "terracotta", {"variant": "normal", "amp": 9.0, "waves": 2.0, "phase": 0.6, "badge_xy": (28, 54)}, ("capacitation", "cholesterol efflux")),
            ("sperm_hyperactivated_motility", "CatSper-Driven Hyperactivated Whip Motility", "signaling-arrows", "terracotta", "muted_ochre", {"variant": "hyperactivated", "phase": 0.0}, ("hyperactivation", "catsper")),
            ("sperm_catsper_calcium_influx", "CatSper Flagellar Calcium Influx", "receptors-membranes", "dusty_plum", "terracotta", {"variant": "hyperactivated", "phase": 0.9, "focus_xy": (84, 64), "focus_r": 13}, ("catsper", "calcium")),
            ("sperm_chemotaxis_progesterone", "Progesterone-Guided Sperm Chemotaxis", "signaling-arrows", "muted_ochre", "sage_teal", {"variant": "normal", "amp": 8.0, "waves": 1.9, "pointer": (20, 42, 34, 52)}, ("chemotaxis", "progesterone")),
            ("sperm_thermotaxis_gradient", "Oviductal Sperm Thermotaxis Guidance", "signaling-arrows", "terracotta", "slate_blue", {"variant": "normal", "amp": 7.0, "waves": 2.2, "phase": 0.5, "pointer": (18, 86, 36, 74)}, ("thermotaxis", "oviduct")),
            ("sperm_globozoospermia", "Globozoospermia (Round-Headed Acrosomeless)", "clinical-medical", "dusty_plum", "terracotta", {"variant": "globozoospermia", "amp": 6.5, "waves": 1.6}, ("globozoospermia", "dpy19l2")),
            ("sperm_macrocephaly_polyploid", "Macrocephalic Polyploid Spermatozoon", "clinical-medical", "terracotta", "dusty_plum", {"variant": "macrocephaly", "amp": 7.0, "waves": 1.5}, ("macrocephaly", "teratozoospermia")),
            ("sperm_double_flagellum", "Biflagellate Double-Tail Teratozoospermia", "clinical-medical", "slate_blue", "terracotta", {"variant": "double_tail"}, ("double tail", "teratozoospermia")),
            ("sperm_coiled_tail_dag", "Coiled-Tail Flagellar Defect", "clinical-medical", "lab_graphite", "terracotta", {"variant": "coiled_tail"}, ("coiled tail", "asthenozoospermia")),
            ("sperm_dna_fragmentation_sdf", "Sperm DNA Fragmentation (SDF) Double-Strand Break", "dna-rna-crispr", "slate_blue", "terracotta", {"variant": "dna_fragmentation"}, ("dna fragmentation", "tunel")),
            ("sperm_oxidative_stress_ros", "Reactive Oxygen Species (ROS) Sperm Damage", "dna-rna-crispr", "terracotta", "muted_ochre", {"variant": "dna_fragmentation", "focus_xy": (81, 64), "focus_r": 12}, ("ros", "oxidative stress")),
            ("sperm_izumo1_juno_fusion", "IZUMO1-JUNO Sperm-Oocyte Membrane Fusion", "receptors-membranes", "sage_teal", "dusty_plum", {"variant": "acrosome_reacted", "amp": 6.0, "waves": 1.6, "focus_xy": (24, 64), "focus_r": 11}, ("izumo1", "juno", "fusion")),
            ("sperm_progressive_motility_a", "Rapid Progressive Motility Spermatozoon", "labware-assays", "sage_teal", "slate_blue", {"variant": "normal", "amp": 5.5, "waves": 2.4, "phase": 0.4, "pointer": (48, 42, 22, 42)}, ("motility", "semen analysis")),
            ("sperm_asthenozoospermia_sluggish", "Asthenozoospermia Reduced Flagellar Beat", "clinical-medical", "lab_graphite", "slate_blue", {"variant": "normal", "amp": 2.5, "waves": 1.0}, ("asthenozoospermia", "immotile")),
            ("sperm_cytoplasmic_droplet", "Retained Midpiece Cytoplasmic Droplet", "clinical-medical", "muted_ochre", "terracotta", {"variant": "normal", "amp": 6.5, "waves": 1.7, "badge_xy": (58, 56)}, ("cytoplasmic droplet", "immature")),
            ("sperm_density_gradient_selection", "Density-Gradient Selected Motile Sperm", "labware-assays", "slate_blue", "sage_teal", {"variant": "normal", "amp": 7.2, "waves": 2.0, "phase": 1.1}, ("swim-up", "ivf")),
            ("sperm_cryopreservation_thaw", "Post-Thaw Cryopreserved Spermatozoon", "labware-assays", "slate_blue", "lab_graphite", {"variant": "normal", "amp": 5.0, "waves": 1.4, "phase": 2.0}, ("cryopreservation", "sperm banking")),
        ],
    ))

    # 10. Male Reproductive Tract (24 icons)
    items.extend(_expand_group(
        "r10_male_reproductive_tract", "Male Reproductive Anatomy", "animals-anatomy",
        ("testis", "epididymis", "prostate"), ("UBERON:0000473", "UBERON:0002367"),
        [
            ("testis_epididymis_normal", "Normal Testis, Epididymis & Vas Deferens", "animals-anatomy", "slate_blue", "terracotta", {"mode": "testis_epididymis"}, ("testis", "epididymis")),
            ("testis_lobules_mediastinum", "Testicular Lobules & Rete Testis", "animals-anatomy", "dusty_plum", "terracotta", {"mode": "testis_epididymis", "focus_xy": (56, 74), "focus_r": 14}, ("rete testis", "lobules")),
            ("epididymis_caput_maturation", "Epididymal Caput Sperm Maturation", "animals-anatomy", "sage_teal", "terracotta", {"mode": "testis_epididymis", "focus_xy": (72, 46), "focus_r": 10}, ("caput", "epididymis")),
            ("epididymis_cauda_storage", "Epididymal Cauda Sperm Storage Reservoir", "animals-anatomy", "slate_blue", "muted_ochre", {"mode": "testis_epididymis", "focus_xy": (76, 94), "focus_r": 10}, ("cauda", "storage")),
            ("vas_deferens_ductus", "Muscular Vas Deferens (Ductus Deferens)", "animals-anatomy", "terracotta", "slate_blue", {"mode": "testis_epididymis", "focus_xy": (98, 56), "focus_r": 10}, ("vas deferens", "ejaculation")),
            ("varicocele_pampiniform_plexus", "Varicocele Dilated Pampiniform Venous Plexus", "clinical-medical", "slate_blue", "terracotta", {"mode": "varicocele"}, ("varicocele", "infertility")),
            ("varicocele_grade3_reflux", "High-Grade Varicocele Venous Reflux", "clinical-medical", "dusty_plum", "terracotta", {"mode": "varicocele", "pointer": (88, 26, 86, 46)}, ("venous reflux", "scrotal heat")),
            ("hydrocele_tunica_vaginalis", "Tunica Vaginalis Scrotal Hydrocele", "clinical-medical", "slate_blue", "sage_teal", {"mode": "hydrocele"}, ("hydrocele", "transillumination")),
            ("spermatocele_epididymal_cyst", "Epididymal Head Spermatocele Cyst", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "testis_epididymis", "badge_xy": (74, 44)}, ("spermatocele", "cyst")),
            ("vasectomy_ligation_clips", "Vasectomy Bilateral Vas Deferens Ligation", "clinical-medical", "slate_blue", "terracotta", {"mode": "vasectomy"}, ("vasectomy", "sterilization")),
            ("vasovasostomy_reversal", "Microsurgical Vasovasostomy Reversal", "clinical-medical", "sage_teal", "terracotta", {"mode": "vasectomy", "focus_xy": (98, 50), "focus_r": 10}, ("vasovasostomy", "microsurgery")),
            ("testicular_torsion_ischemia", "Acute Testicular Spermatic Cord Torsion", "clinical-medical", "terracotta", "dusty_plum", {"mode": "torsion"}, ("torsion", "emergency")),
            ("epididymo_orchitis_inflammation", "Acute Epididymo-Orchitis Inflammation", "clinical-medical", "terracotta", "muted_ochre", {"mode": "testis_epididymis", "focus_xy": (80, 66), "focus_r": 13}, ("orchitis", "epididymitis")),
            ("cryptorchidism_undescended", "Cryptorchidism Undescended Testis", "clinical-medical", "dusty_plum", "lab_graphite", {"mode": "testis_epididymis", "pointer": (54, 42, 54, 24)}, ("cryptorchidism", "inguinal")),
            ("prostate_zonal_anatomy", "Prostate Gland Zonal Anatomy (PZ/CZ/TZ)", "animals-anatomy", "slate_blue", "terracotta", {"mode": "prostate_zones"}, ("prostate", "mcneal zones")),
            ("prostate_peripheral_zone", "Prostate Peripheral Zone (70% Glandular)", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "prostate_zones", "focus_xy": (64, 88), "focus_r": 12}, ("peripheral zone", "prostate")),
            ("prostate_central_zone", "Prostate Central Zone & Ejaculatory Ducts", "animals-anatomy", "dusty_plum", "slate_blue", {"mode": "prostate_zones", "focus_xy": (64, 48), "focus_r": 11}, ("central zone", "prostate")),
            ("prostate_bph_transition_zone", "Benign Prostatic Hyperplasia (BPH) Urethral Compression", "clinical-medical", "muted_ochre", "terracotta", {"mode": "prostate_zones", "bph": True}, ("bph", "transition zone", "luts")),
            ("prostate_bph_alpha_blockade", "BPH Smooth Muscle Outflow Obstruction", "clinical-medical", "terracotta", "muted_ochre", {"mode": "prostate_zones", "bph": True, "focus_xy": (64, 62), "focus_r": 10}, ("urethral compression", "dht")),
            ("prostate_adenocarcinoma_pz", "Prostate Adenocarcinoma Peripheral Zone Focus", "clinical-medical", "slate_blue", "terracotta", {"mode": "prostate_zones", "tumor_pz": True}, ("prostate cancer", "gleason")),
            ("prostate_mri_pirads_lesion", "Prostate Multiparametric Target Lesion", "clinical-medical", "dusty_plum", "terracotta", {"mode": "prostate_zones", "tumor_pz": True, "focus_xy": (86, 78), "focus_r": 11}, ("pirads", "biopsy")),
            ("prostate_turp_resection", "Prostatic Urethral Channel Widening", "clinical-medical", "sage_teal", "terracotta", {"mode": "prostate_zones", "bph": True, "pointer": (64, 98, 64, 72)}, ("turp", "urology")),
            ("prostatitis_acute_gland", "Acute Bacterial Prostatitis Inflammation", "clinical-medical", "terracotta", "sage_teal", {"mode": "prostate_zones", "badge_xy": (44, 72)}, ("prostatitis", "uti")),
            ("prostate_psa_biomarker_source", "Prostate Luminal PSA Secretory Epithelium", "proteins-molecules", "slate_blue", "muted_ochre", {"mode": "prostate_zones", "pointer": (64, 62, 64, 34)}, ("psa", "klk3")),
        ],
    ))

    # 11. 9+2 Axoneme Cross-Section (22 icons)
    items.extend(_expand_group(
        "r11_sperm_axoneme_cross", "Flagellar & Ciliary 9+2 Axoneme", "organelles",
        ("axoneme", "microtubule", "dynein", "cilia"), ("GO:0005930", "GO:0036126"),
        [
            ("axoneme_9plus2_normal", "Canonical 9+2 Motile Flagellar Axoneme", "organelles", "slate_blue", "terracotta", {"defect": "normal", "rot": -90}, ("9+2", "axoneme")),
            ("axoneme_outer_dynein_arms", "Axonemal Outer Dynein Arms (ODA)", "proteins-molecules", "dusty_plum", "terracotta", {"defect": "normal", "rot": -70, "focus_xy": (64, 38), "focus_r": 9}, ("oda", "dnah5")),
            ("axoneme_inner_dynein_arms", "Axonemal Inner Dynein Arms (IDA)", "proteins-molecules", "sage_teal", "terracotta", {"defect": "normal", "rot": -50, "focus_xy": (84, 52), "focus_r": 9}, ("ida", "dynein")),
            ("axoneme_radial_spokes", "Axonemal Radial Spokes & Central Sheath", "organelles", "slate_blue", "muted_ochre", {"defect": "normal", "rot": -30, "focus_xy": (64, 64), "focus_r": 16}, ("radial spoke", "rsph")),
            ("axoneme_central_microtubule_pair", "Central Pair C1/C2 Microtubule Apparatus", "organelles", "terracotta", "slate_blue", {"defect": "normal", "rot": -10, "focus_xy": (64, 64), "focus_r": 11}, ("central pair", "hydin")),
            ("axoneme_outer_dense_fibers", "Sperm Outer Dense Fibers (ODF 1-9)", "organelles", "muted_ochre", "slate_blue", {"defect": "normal", "rot": 10, "focus_xy": (64, 30), "focus_r": 7}, ("odf", "flagellum")),
            ("axoneme_respiratory_cilium_no_odf", "Respiratory Motile Cilium 9+2 Axoneme", "organelles", "sage_teal", "slate_blue", {"defect": "normal", "rot": -90, "show_odf": False}, ("respiratory cilia", "mucociliary")),
            ("axoneme_oviductal_cilium", "Fallopian Tube Epithelial Motile Cilium", "organelles", "dusty_plum", "sage_teal", {"defect": "normal", "rot": -60, "show_odf": False}, ("oviduct cilia", "oocyte transport")),
            ("axoneme_pcd_oda_defect", "Primary Ciliary Dyskinesia: Absent Outer Dynein Arms", "clinical-medical", "terracotta", "slate_blue", {"defect": "oda_defect", "rot": -90, "show_odf": False}, ("pcd", "kartagener", "oda")),
            ("axoneme_pcd_ida_defect", "Primary Ciliary Dyskinesia: Absent Inner Dynein Arms", "clinical-medical", "dusty_plum", "terracotta", {"defect": "ida_defect", "rot": -75, "show_odf": False}, ("pcd", "ida")),
            ("axoneme_pcd_combined_dynein", "Kartagener Syndrome Complete Dynein Arm Absence", "clinical-medical", "terracotta", "lab_graphite", {"defect": "both_dynein_defect", "rot": -90, "show_odf": False}, ("kartagener", "immotile cilia")),
            ("axoneme_mmaf_dynein_defect", "MMAF Sperm Flagellar Dynein Deficiency", "clinical-medical", "terracotta", "muted_ochre", {"defect": "both_dynein_defect", "rot": -45, "show_odf": True}, ("mmaf", "male infertility")),
            ("axoneme_radial_spoke_defect", "Radial Spoke Deficiency Axonemopathy", "clinical-medical", "lab_graphite", "terracotta", {"defect": "radial_spoke_defect", "rot": -90, "show_odf": False}, ("radial spoke", "pcd")),
            ("axoneme_9plus0_primary_cilium", "Non-Motile 9+0 Primary Sensory Cilium", "organelles", "slate_blue", "sage_teal", {"defect": "central_pair_absent", "rot": -90, "show_odf": False}, ("9+0", "primary cilium")),
            ("axoneme_9plus0_nodal_cilium", "Embryonic Nodal 9+0 Left-Right Symmetry Cilium", "organelles", "dusty_plum", "muted_ochre", {"defect": "central_pair_absent", "rot": -55, "show_odf": False}, ("nodal cilium", "situs")),
            ("axoneme_photoreceptor_connecting_cilium", "Photoreceptor 9+0 Connecting Cilium", "organelles", "sage_teal", "terracotta", {"defect": "central_pair_absent", "rot": -25, "show_odf": False, "focus_xy": (64, 64), "focus_r": 14}, ("connecting cilium", "retina")),
            ("axoneme_olfactory_cilium", "Olfactory Sensory Neuron 9+2 Cilium", "organelles", "muted_ochre", "slate_blue", {"defect": "normal", "rot": -35, "show_odf": False}, ("olfactory cilia", "anosmia")),
            ("axoneme_kinocilium_vestibular", "Vestibular Hair Cell 9+2 Kinocilium", "organelles", "terracotta", "sage_teal", {"defect": "normal", "rot": -15, "show_odf": False}, ("kinocilium", "vestibular")),
            ("axoneme_nexin_dynein_regulatory", "Nexin-Dynein Regulatory Complex (N-DRC)", "proteins-molecules", "slate_blue", "dusty_plum", {"defect": "normal", "rot": 25, "focus_xy": (86, 76), "focus_r": 8}, ("nexin", "n-drc")),
            ("axoneme_a_b_microtubule_doublet", "Outer Microtubule A- and B-Tubule Doublet", "organelles", "sage_teal", "terracotta", {"defect": "normal", "rot": 40, "focus_xy": (83, 80), "focus_r": 9}, ("tubulin", "doublet")),
            ("axoneme_ift_transport_train", "Intraflagellar Transport (IFT) Microtubule Track", "signaling-arrows", "dusty_plum", "slate_blue", {"defect": "normal", "rot": 55, "pointer": (24, 64, 38, 64)}, ("ift", "kinesin-2")),
            ("axoneme_central_pair_transposition", "Central Pair Transposition Ciliopathy", "clinical-medical", "lab_graphite", "dusty_plum", {"defect": "central_pair_absent", "rot": -75, "show_odf": True}, ("ciliopathy", "infertility")),
        ],
    ))

    # 12. Placental Anatomy Disc (24 icons)
    items.extend(_expand_group(
        "r12_placental_anatomy_disc", "Placental Anatomy & Pathology", "animals-anatomy",
        ("placenta", "maternal-fetal", "obstetrics"), ("UBERON:0001987",),
        [
            ("placenta_normal_disc_section", "Normal Term Placental Disc Cross-Section", "animals-anatomy", "slate_blue", "terracotta", {"variant": "normal", "cord_x": 64}, ("placenta", "cotyledons")),
            ("placenta_chorionic_plate", "Placental Chorionic Plate & Amnion", "animals-anatomy", "sage_teal", "terracotta", {"variant": "normal", "cord_x": 64, "focus_xy": (64, 50), "focus_r": 12}, ("chorionic plate", "amnion")),
            ("placenta_basal_plate_decidua", "Placental Basal Plate & Decidua Basalis", "animals-anatomy", "dusty_plum", "terracotta", {"variant": "normal", "cord_x": 64, "focus_xy": (64, 98), "focus_r": 10}, ("decidua basalis", "basal plate")),
            ("placenta_intervillous_blood_space", "Maternal Intervillous Blood Space", "animals-anatomy", "terracotta", "slate_blue", {"variant": "normal", "cord_x": 64, "focus_xy": (64, 72), "focus_r": 14}, ("intervillous", "maternal blood")),
            ("placenta_cotyledon_lobule", "Placental Cotyledon Villous Tree Lobule", "animals-anatomy", "slate_blue", "muted_ochre", {"variant": "normal", "cord_x": 64, "focus_xy": (36, 70), "focus_r": 14}, ("cotyledon", "villous tree")),
            ("placenta_maternal_spiral_jets", "Maternal Spiral Artery Intervillous Perfusion", "signaling-arrows", "terracotta", "sage_teal", {"variant": "normal", "cord_x": 64, "focus_xy": (60, 96), "focus_r": 9}, ("spiral artery", "perfusion")),
            ("placenta_marginal_battledore_cord", "Marginal (Battledore) Umbilical Cord Insertion", "clinical-medical", "slate_blue", "terracotta", {"variant": "normal", "cord_x": 28}, ("battledore", "marginal insertion")),
            ("placenta_velamentous_cord", "Velamentous Umbilical Cord Insertion", "clinical-medical", "dusty_plum", "terracotta", {"variant": "normal", "cord_x": 22, "focus_xy": (24, 52), "focus_r": 9}, ("velamentous", "vasa previa")),
            ("placenta_eccentric_cord", "Eccentric Umbilical Cord Insertion", "animals-anatomy", "sage_teal", "terracotta", {"variant": "normal", "cord_x": 86}, ("eccentric", "umbilical cord")),
            ("placenta_previa_complete", "Complete Placenta Previa Covering Internal Os", "clinical-medical", "terracotta", "slate_blue", {"variant": "previa", "cord_x": 64}, ("placenta previa", "hemorrhage")),
            ("placenta_previa_low_lying", "Low-Lying Marginal Placenta Previa", "clinical-medical", "dusty_plum", "terracotta", {"variant": "previa", "cord_x": 52, "focus_xy": (64, 102), "focus_r": 8}, ("low-lying", "previa")),
            ("placenta_accreta_spectrum", "Placenta Accreta Myometrial Adherence", "clinical-medical", "terracotta", "dusty_plum", {"variant": "accreta", "cord_x": 64}, ("placenta accreta", "pas")),
            ("placenta_increta_myometrial", "Placenta Increta Deep Myometrial Invasion", "clinical-medical", "dusty_plum", "terracotta", {"variant": "accreta", "cord_x": 70, "focus_xy": (64, 98), "focus_r": 10}, ("increta", "pas")),
            ("placenta_percreta_serosal", "Placenta Percreta Transmural Serosal Invasion", "clinical-medical", "terracotta", "lab_graphite", {"variant": "percreta", "cord_x": 64}, ("percreta", "pas")),
            ("placental_abruption_hematoma", "Placental Abruption Retroplacental Hematoma", "clinical-medical", "terracotta", "dusty_plum", {"variant": "abruption", "cord_x": 64}, ("abruption", "hematoma")),
            ("placental_abruption_concealed", "Concealed Central Placental Abruption", "clinical-medical", "dusty_plum", "terracotta", {"variant": "abruption", "cord_x": 76, "focus_xy": (42, 95), "focus_r": 11}, ("concealed abruption", "emergency")),
            ("placenta_chorioamnionitis", "Acute Chorioamnionitis Membrane Inflammation", "clinical-medical", "muted_ochre", "terracotta", {"variant": "normal", "cord_x": 64, "badge_xy": (44, 52)}, ("chorioamnionitis", "preterm")),
            ("placenta_twin_monochorionic", "Monochorionic Twin Shared Placental Disc", "animals-anatomy", "sage_teal", "terracotta", {"variant": "normal", "cord_x": 42, "pointer": (84, 22, 84, 48)}, ("monochorionic", "twins")),
            ("placenta_ttts_anastomosis", "Twin-to-Twin Transfusion Arteriovenous Shunt", "clinical-medical", "terracotta", "slate_blue", {"variant": "normal", "cord_x": 44, "pointer": (48, 54, 82, 54)}, ("ttts", "anastomosis")),
            ("placenta_iugr_hypoplasia", "Fetal Growth Restriction Placental Insufficiency", "clinical-medical", "lab_graphite", "terracotta", {"variant": "normal", "cord_x": 64, "focus_xy": (92, 74), "focus_r": 12}, ("fgr", "insufficiency")),
            ("placenta_maternal_vascular_malperfusion", "Maternal Vascular Malperfusion Infarct", "clinical-medical", "lab_graphite", "dusty_plum", {"variant": "abruption", "cord_x": 58}, ("mvm", "infarct")),
            ("placenta_gestational_diabetes_placentomegaly", "Diabetic Placentomegaly Villous Immaturity", "clinical-medical", "muted_ochre", "slate_blue", {"variant": "normal", "cord_x": 64, "badge_xy": (64, 70)}, ("gdm", "placentomegaly")),
            ("placenta_vertical_viral_barrier", "Placental Vertical Transmission Barrier", "viruses-microbes", "sage_teal", "dusty_plum", {"variant": "normal", "cord_x": 64, "pointer": (64, 102, 64, 62)}, ("torch", "vertical transmission")),
            ("placenta_cell_free_fetal_dna", "Placental Trophoblast Cell-Free DNA Release", "dna-rna-crispr", "slate_blue", "sage_teal", {"variant": "normal", "cord_x": 64, "pointer": (64, 72, 92, 96)}, ("nipt", "cffdna")),
        ],
    ))

    # 13. Chorionic Villus Cross-Section (26 icons)
    items.extend(_expand_group(
        "r13_chorionic_villus_section", "Chorionic Villus Histology", "cells-immune",
        ("chorionic villus", "trophoblast", "placenta"), ("UBERON:0007106", "CL:0000525"),
        [
            ("villus_term_cross_section", "Term Terminal Chorionic Villus Cross-Section", "cells-immune", "slate_blue", "terracotta", {"stage": "term_villus", "rot": 0}, ("term villus", "vasculosyncytial")),
            ("villus_first_trimester_bilayer", "First-Trimester Chorionic Villus (Dual Trophoblast)", "cells-immune", "dusty_plum", "terracotta", {"stage": "first_trimester", "rot": 0}, ("first trimester", "cytotrophoblast")),
            ("villus_syncytiotrophoblast_brush", "Syncytiotrophoblast Microvillous Brush Border", "receptors-membranes", "sage_teal", "terracotta", {"stage": "term_villus", "rot": 20, "focus_xy": (64, 26), "focus_r": 9}, ("syncytiotrophoblast", "brush border")),
            ("villus_langhans_cytotrophoblast", "Langhans Cytotrophoblast Progenitor Layer", "cells-immune", "slate_blue", "muted_ochre", {"stage": "first_trimester", "rot": 24, "focus_xy": (92, 64), "focus_r": 9}, ("cytotrophoblast", "progenitor")),
            ("villus_hofbauer_macrophage", "Villous Stromal Hofbauer Fetal Macrophage", "cells-immune", "sage_teal", "dusty_plum", {"stage": "term_villus", "rot": 15, "focus_xy": (62, 66), "focus_r": 10}, ("hofbauer", "macrophage")),
            ("villus_vasculosyncytial_membrane", "Vasculosyncytial Gas-Exchange Membrane", "receptors-membranes", "terracotta", "slate_blue", {"stage": "term_villus", "rot": 35, "focus_xy": (78, 72), "focus_r": 10}, ("gas exchange", "oxygen")),
            ("villus_fetal_capillary_rbc", "Fetal Villous Capillary & Nucleated Erythrocytes", "cells-immune", "terracotta", "muted_ochre", {"stage": "first_trimester", "rot": 40, "focus_xy": (64, 64), "focus_r": 14}, ("fetal rbc", "capillary")),
            ("villus_syncytial_knots_tenney", "Tenney-Parker Syncytial Knots (Hypoxia)", "clinical-medical", "dusty_plum", "terracotta", {"stage": "syncytial_knots", "rot": 0}, ("syncytial knots", "preeclampsia")),
            ("villus_syncytial_shedding_debris", "Syncytiotrophoblast Extracellular Vesicle Shedding", "organelles", "slate_blue", "terracotta", {"stage": "syncytial_knots", "rot": 25, "pointer": (98, 42, 110, 30)}, ("stbev", "exosomes")),
            ("villus_perivillous_fibrinoid", "Massive Perivillous Fibrinoid Deposition", "clinical-medical", "muted_ochre", "terracotta", {"stage": "fibrinoid", "rot": 0}, ("fibrinoid", "maternal floor infarct")),
            ("villus_chronic_villitis_vue", "Villitis of Unknown Etiology (VUE) Infiltrate", "clinical-medical", "terracotta", "dusty_plum", {"stage": "villitis", "rot": 0}, ("villitis", "t cells")),
            ("villus_cmv_placental_infection", "Congenital CMV Villitis & Hofbauer Activation", "viruses-microbes", "dusty_plum", "terracotta", {"stage": "villitis", "rot": 22, "focus_xy": (62, 66), "focus_r": 11}, ("cmv", "congenital")),
            ("villus_zika_hofbauer_tropism", "Viral Hofbauer Macrophage Tropism", "viruses-microbes", "sage_teal", "terracotta", {"stage": "villitis", "rot": 44, "badge_xy": (62, 66)}, ("viral tropism", "hofbauer")),
            ("villus_malaria_intervillous", "Placental Malaria Infected Erythrocyte Sequestration", "viruses-microbes", "muted_ochre", "terracotta", {"stage": "syncytial_knots", "rot": 50, "badge_xy": (24, 34)}, ("placental malaria", "csa")),
            ("villus_igg_fcrn_transcytosis", "FcRn-Mediated Maternal IgG Transcytosis", "receptors-membranes", "slate_blue", "sage_teal", {"stage": "term_villus", "rot": 55, "pointer": (20, 48, 46, 56)}, ("fcrn", "igg", "passive immunity")),
            ("villus_glut1_glucose_transport", "GLUT1 Syncytiotrophoblast Glucose Transport", "receptors-membranes", "sage_teal", "muted_ochre", {"stage": "term_villus", "rot": 70, "pointer": (64, 18, 64, 38)}, ("glut1", "glucose")),
            ("villus_amino_acid_system_a", "System A/L Amino Acid Transplacental Transport", "receptors-membranes", "dusty_plum", "sage_teal", {"stage": "term_villus", "rot": 85, "pointer": (108, 64, 88, 64)}, ("amino acid", "nutrient")),
            ("villus_iron_transferrin_receptor", "Transferrin Receptor (TfR1) Fetal Iron Uptake", "receptors-membranes", "terracotta", "slate_blue", {"stage": "term_villus", "rot": 100, "pointer": (20, 82, 44, 74)}, ("iron", "tfr1")),
            ("villus_syncytin_cell_fusion", "Syncytin-1 Mediated Cytotrophoblast Fusion", "proteins-molecules", "dusty_plum", "muted_ochre", {"stage": "first_trimester", "rot": 60, "focus_xy": (36, 64), "focus_r": 9}, ("syncytin", "endogenous retrovirus")),
            ("villus_hcg_endocrine_secretion", "Syncytiotrophoblast hCG & hPL Secretion", "proteins-molecules", "muted_ochre", "sage_teal", {"stage": "first_trimester", "rot": 80, "pointer": (64, 30, 64, 16)}, ("hcg", "placental lactogen")),
            ("villus_molar_hydropic_swelling", "Hydatidiform Mole Hydropic Villous Edema", "clinical-medical", "lab_graphite", "dusty_plum", {"stage": "first_trimester", "rot": 10, "focus_xy": (64, 64), "focus_r": 22}, ("molar pregnancy", "hydropic")),
            ("villus_choriocarcinoma_atypia", "Trophoblastic Hyperplasia & Atypia", "clinical-medical", "terracotta", "lab_graphite", {"stage": "syncytial_knots", "rot": 75, "focus_xy": (98, 44), "focus_r": 10}, ("choriocarcinoma", "gtd")),
            ("villus_delayed_villous_maturation", "Delayed Villous Maturation (Central Capillaries)", "clinical-medical", "slate_blue", "lab_graphite", {"stage": "first_trimester", "rot": 95}, ("dvm", "stillbirth risk")),
            ("villus_avascular_fetal_thrombosis", "Fetal Vascular Malperfusion Avascular Villus", "clinical-medical", "lab_graphite", "terracotta", {"stage": "fibrinoid", "rot": 35}, ("fvm", "avascular")),
            ("villus_oxygen_co2_countercurrent", "Maternal-Fetal O2/CO2 Diffusive Exchange", "signaling-arrows", "slate_blue", "terracotta", {"stage": "term_villus", "rot": 115, "pointer": (30, 26, 48, 44)}, ("diffusion", "bohr effect")),
            ("villus_p_glycoprotein_efflux", "P-Glycoprotein (ABCB1) Xenobiotic Efflux Pump", "receptors-membranes", "sage_teal", "terracotta", {"stage": "term_villus", "rot": 130, "pointer": (50, 32, 34, 18)}, ("abcb1", "drug barrier")),
        ],
    ))

    # 14. Spiral Artery Remodeling & Preeclampsia (24 icons)
    items.extend(_expand_group(
        "r14_spiral_artery_remodeling", "Spiral Artery Remodeling & Preeclampsia", "clinical-medical",
        ("spiral artery", "preeclampsia", "trophoblast"), ("MONDO:0005081", "UBERON:0001295"),
        [
            ("spiral_artery_normal_remodeled", "Normal Remodeled Low-Resistance Spiral Artery", "animals-anatomy", "sage_teal", "terracotta", {"mode": "normal_remodeled"}, ("remodeling", "evt")),
            ("spiral_artery_evt_invasion", "Endovascular Extravillous Trophoblast (EVT) Invasion", "cells-immune", "slate_blue", "terracotta", {"mode": "normal_remodeled", "focus_xy": (44, 48), "focus_r": 9}, ("evt", "invasion")),
            ("spiral_artery_interstitial_evt", "Interstitial Trophoblast Myometrial Priming", "cells-immune", "dusty_plum", "terracotta", {"mode": "normal_remodeled", "focus_xy": (92, 32), "focus_r": 9}, ("interstitial evt", "decidua")),
            ("spiral_artery_laminar_perfusion", "Low-Velocity Laminar Intervillous Perfusion", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "normal_remodeled", "focus_xy": (64, 34), "focus_r": 12}, ("laminar flow", "low resistance")),
            ("spiral_artery_preeclampsia_shallow", "Preeclampsia Shallow EVT Invasion & High Resistance", "clinical-medical", "terracotta", "dusty_plum", {"mode": "preeclampsia_shallow"}, ("preeclampsia", "shallow invasion")),
            ("spiral_artery_retained_smooth_muscle", "Retained Vascular Smooth Muscle Media", "clinical-medical", "dusty_plum", "terracotta", {"mode": "preeclampsia_shallow", "focus_xy": (54, 60), "focus_r": 9}, ("smooth muscle", "vasospasm")),
            ("spiral_artery_acute_atherosis", "Preeclampsia Acute Atherosis Foam Cells", "clinical-medical", "terracotta", "muted_ochre", {"mode": "preeclampsia_shallow", "atherosis": True}, ("atherosis", "lipid macrophages")),
            ("spiral_artery_normal_vs_pe_split", "Normal Remodeled vs Preeclampsia Spiral Artery", "clinical-medical", "slate_blue", "terracotta", {"mode": "compare"}, ("comparison", "preeclampsia")),
            ("preeclampsia_sflt1_plgf_ratio", "Elevated sFlt-1/PlGF Anti-Angiogenic Ratio", "proteins-molecules", "terracotta", "slate_blue", {"mode": "compare", "focus_xy": (86, 46), "focus_r": 12}, ("sflt-1", "plgf")),
            ("preeclampsia_endoglin_soluble", "Soluble Endoglin (sEng) Endothelial Dysfunction", "proteins-molecules", "dusty_plum", "muted_ochre", {"mode": "preeclampsia_shallow", "badge_xy": (64, 42)}, ("seng", "tgf-beta")),
            ("preeclampsia_turbulent_jet_shear", "High-Velocity Turbulent Villous Shear Injury", "signaling-arrows", "terracotta", "sage_teal", {"mode": "preeclampsia_shallow", "focus_xy": (64, 32), "focus_r": 10}, ("turbulence", "shear stress")),
            ("preeclampsia_hypoxia_reoxygenation", "Intermittent Hypoxia-Reoxygenation Oxidative Stress", "clinical-medical", "lab_graphite", "terracotta", {"mode": "preeclampsia_shallow", "pointer": (34, 48, 56, 48)}, ("hypoxia", "hif-1a")),
            ("preeclampsia_uterine_artery_notch", "Uterine Artery High-Resistance Diastolic Notch", "clinical-medical", "slate_blue", "terracotta", {"mode": "preeclampsia_shallow", "pointer": (94, 82, 72, 82)}, ("doppler", "resistance")),
            ("preeclampsia_aspirin_prophylaxis", "Low-Dose Aspirin Prostacyclin/Thromboxane Shift", "clinical-medical", "sage_teal", "slate_blue", {"mode": "normal_remodeled", "pointer": (24, 84, 46, 72)}, ("aspirin", "prophylaxis")),
            ("preeclampsia_hellp_microangiopathy", "HELLP Syndrome Microangiopathic Hemolysis", "clinical-medical", "terracotta", "lab_graphite", {"mode": "preeclampsia_shallow", "atherosis": True, "focus_xy": (64, 58), "focus_r": 11}, ("hellp", "tma")),
            ("preeclampsia_early_onset_placental", "Early-Onset Placental Preeclampsia (<34 wk)", "clinical-medical", "dusty_plum", "terracotta", {"mode": "compare", "focus_xy": (86, 74), "focus_r": 11}, ("early-onset", "preeclampsia")),
            ("preeclampsia_late_onset_maternal", "Late-Onset Maternal Endothelial Preeclampsia", "clinical-medical", "muted_ochre", "terracotta", {"mode": "compare", "focus_xy": (39, 54), "focus_r": 12}, ("late-onset", "preeclampsia")),
            ("spiral_artery_trophoblast_plugs", "First-Trimester Endovascular Trophoblast Plugs", "animals-anatomy", "slate_blue", "muted_ochre", {"mode": "preeclampsia_shallow", "badge_xy": (64, 28)}, ("trophoblast plugs", "low o2")),
            ("spiral_artery_unk_kir_hlac", "uNK KIR / EVT HLA-C Immune Recognition", "cells-immune", "sage_teal", "dusty_plum", {"mode": "normal_remodeled", "focus_xy": (36, 32), "focus_r": 9}, ("kir", "hla-c", "unk")),
            ("spiral_artery_nitric_oxide_dilation", "eNOS Nitric Oxide Vasodilation Signaling", "signaling-arrows", "sage_teal", "muted_ochre", {"mode": "normal_remodeled", "pointer": (64, 72, 46, 72)}, ("nitric oxide", "vasodilation")),
            ("spiral_artery_fibrinoid_wall", "Physiologic Fibrinoid Wall Replacement", "animals-anatomy", "muted_ochre", "slate_blue", {"mode": "normal_remodeled", "focus_xy": (82, 66), "focus_r": 9}, ("fibrinoid", "remodeling")),
            ("spiral_artery_nonpregnant_coiled", "Non-Pregnant Muscular Spiral Arteriole", "animals-anatomy", "lab_graphite", "slate_blue", {"mode": "preeclampsia_shallow", "pointer": (64, 96, 64, 78)}, ("non-pregnant", "muscular")),
            ("preeclampsia_vegf_sequestration", "sFlt-1 Sequestration of Free VEGF-A", "proteins-molecules", "dusty_plum", "sage_teal", {"mode": "compare", "badge_xy": (86, 32)}, ("vegf", "sflt-1")),
            ("preeclampsia_eclampsia_vasospasm", "Eclampsia Systemic Endothelial Vasospasm", "clinical-medical", "terracotta", "dusty_plum", {"mode": "preeclampsia_shallow", "atherosis": True, "pointer": (30, 30, 56, 36)}, ("eclampsia", "hypertension")),
        ],
    ))

    # 15. Fetal Circulation & Shunts (26 icons)
    items.extend(_expand_group(
        "r15_fetal_circulation_shunts", "Fetal Circulation & Shunts", "animals-anatomy",
        ("fetal circulation", "shunts", "cardiovascular"), ("UBERON:0004535", "GO:0003151"),
        [
            ("fetal_circ_complete_shunts", "Complete Fetal Circulation & Three Shunts", "animals-anatomy", "slate_blue", "terracotta", {"focus": "all_shunts"}, ("fetal circulation", "shunts")),
            ("fetal_shunt_foramen_ovale", "Foramen Ovale Right-to-Left Atrial Shunt", "animals-anatomy", "dusty_plum", "terracotta", {"focus": "foramen_ovale", "focus_xy": (64, 33), "focus_r": 9}, ("foramen ovale", "atria")),
            ("fetal_shunt_ductus_arteriosus", "Ductus Arteriosus Pulmonary-to-Aortic Shunt", "animals-anatomy", "terracotta", "slate_blue", {"focus": "ductus_arteriosus", "focus_xy": (77, 21), "focus_r": 8}, ("ductus arteriosus", "aorta")),
            ("fetal_shunt_ductus_venosus", "Ductus Venosus Hepatic Bypass Shunt", "animals-anatomy", "sage_teal", "terracotta", {"focus": "ductus_venosus", "focus_xy": (46, 74), "focus_r": 9}, ("ductus venosus", "liver")),
            ("fetal_umbilical_vein_oxygenated", "Oxygenated Umbilical Venous Return", "animals-anatomy", "terracotta", "sage_teal", {"focus": "all_shunts", "focus_xy": (42, 90), "focus_r": 9}, ("umbilical vein", "oxygenated")),
            ("fetal_umbilical_arteries_return", "Deoxygenated Paired Umbilical Arteries", "animals-anatomy", "slate_blue", "dusty_plum", {"focus": "all_shunts", "focus_xy": (92, 92), "focus_r": 10}, ("umbilical arteries", "placenta")),
            ("fetal_cerebral_oxygen_streaming", "Preferential Cerebral Oxygen Streaming", "signaling-arrows", "terracotta", "muted_ochre", {"focus": "foramen_ovale", "pointer": (64, 33, 84, 22)}, ("streaming", "brain")),
            ("fetal_eustachian_valve_guidance", "Eustachian Valve IVC-to-Foramen Ovale Stream", "animals-anatomy", "slate_blue", "sage_teal", {"focus": "foramen_ovale", "pointer": (52, 56, 62, 36)}, ("eustachian valve", "ivc")),
            ("fetal_high_pulmonary_resistance", "Fetal High Pulmonary Vascular Resistance", "animals-anatomy", "dusty_plum", "slate_blue", {"focus": "ductus_arteriosus", "badge_xy": (56, 20)}, ("pvr", "hypoxic vasoconstriction")),
            ("fetal_placenta_gas_exchange", "Placental Fetal Gas Exchange Circuit", "animals-anatomy", "sage_teal", "terracotta", {"focus": "all_shunts", "focus_xy": (64, 104), "focus_r": 12}, ("placenta", "oxygenation")),
            ("postnatal_foramen_ovale_closure", "Postnatal Functional Closure -> Fossa Ovalis", "clinical-medical", "sage_teal", "slate_blue", {"focus": "foramen_ovale", "pointer": (76, 33, 68, 33)}, ("fossa ovalis", "neonatal")),
            ("postnatal_ductus_arteriosus_closure", "Postnatal Closure -> Ligamentum Arteriosum", "clinical-medical", "slate_blue", "sage_teal", {"focus": "ductus_arteriosus", "pointer": (77, 34, 77, 24)}, ("ligamentum arteriosum", "pge2")),
            ("postnatal_ductus_venosus_closure", "Postnatal Closure -> Ligamentum Venosum", "clinical-medical", "muted_ochre", "slate_blue", {"focus": "ductus_venosus", "pointer": (28, 74, 40, 74)}, ("ligamentum venosum", "neonatal")),
            ("neonatal_pda_patent_ductus", "Patent Ductus Arteriosus (PDA) Left-to-Right", "clinical-medical", "terracotta", "dusty_plum", {"focus": "ductus_arteriosus", "pointer": (84, 20, 68, 20)}, ("pda", "preterm")),
            ("neonatal_pfo_patent_foramen", "Patent Foramen Ovale (PFO) Paradoxical Shunt", "clinical-medical", "dusty_plum", "terracotta", {"focus": "foramen_ovale", "pointer": (52, 33, 74, 33)}, ("pfo", "shunt")),
            ("neonatal_pphn_persistent_fetal", "Persistent Pulmonary Hypertension of Newborn (PPHN)", "clinical-medical", "terracotta", "lab_graphite", {"focus": "ductus_arteriosus", "focus_xy": (60, 26), "focus_r": 10}, ("pphn", "cyanosis")),
            ("neonatal_coarctation_ductal", "Ductal-Dependent Coarctation of the Aorta", "clinical-medical", "slate_blue", "terracotta", {"focus": "ductus_arteriosus", "focus_xy": (96, 34), "focus_r": 9}, ("coarctation", "aorta")),
            ("neonatal_tga_mixing_shunt", "Transposition of Great Arteries Shunt Mixing", "clinical-medical", "dusty_plum", "muted_ochre", {"focus": "all_shunts", "focus_xy": (64, 24), "focus_r": 12}, ("tga", "cyanotic chd")),
            ("neonatal_indomethacin_pda_closure", "COX-Inhibitor Pharmacologic PDA Closure", "clinical-medical", "sage_teal", "muted_ochre", {"focus": "ductus_arteriosus", "badge_xy": (77, 21)}, ("indomethacin", "prostaglandin")),
            ("neonatal_pge1_ductal_patency", "Prostaglandin E1 Maintaining Ductal Patency", "clinical-medical", "muted_ochre", "terracotta", {"focus": "ductus_arteriosus", "pointer": (92, 18, 80, 21)}, ("pge1", "ductal dependent")),
            ("fetal_brain_sparing_redistribution", "FGR Brain-Sparing Hemodynamic Redistribution", "clinical-medical", "terracotta", "slate_blue", {"focus": "foramen_ovale", "focus_xy": (86, 22), "focus_r": 9}, ("brain sparing", "mca doppler")),
            ("fetal_ductus_venosus_a_wave", "Ductus Venosus Doppler A-Wave Assessment", "labware-assays", "slate_blue", "sage_teal", {"focus": "ductus_venosus", "pointer": (56, 74, 48, 74)}, ("doppler", "a-wave")),
            ("fetal_hemoglobin_hbf_affinity", "Fetal Hemoglobin (HbF) High O2 Affinity", "proteins-molecules", "terracotta", "sage_teal", {"focus": "all_shunts", "badge_xy": (42, 86)}, ("hbf", "oxygen affinity")),
            ("fetal_hepatic_portal_perfusion", "Fetal Hepatic Sinusoidal Portal Perfusion", "animals-anatomy", "muted_ochre", "sage_teal", {"focus": "ductus_venosus", "focus_xy": (38, 76), "focus_r": 11}, ("liver", "portal")),
            ("fetal_umbilical_ligament_remnant", "Postnatal Medial Umbilical Ligaments", "animals-anatomy", "lab_graphite", "slate_blue", {"focus": "all_shunts", "focus_xy": (86, 98), "focus_r": 9}, ("umbilical ligament", "remnant")),
            ("fetal_cardiac_output_biventricular", "Fetal Parallel Biventricular Cardiac Output", "animals-anatomy", "dusty_plum", "sage_teal", {"focus": "all_shunts", "focus_xy": (64, 42), "focus_r": 15}, ("biventricular", "parallel")),
        ],
    ))

    # 16. Umbilical Cord Cross-Section (20 icons)
    items.extend(_expand_group(
        "r16_umbilical_cord_cross", "Umbilical Cord Anatomy", "animals-anatomy",
        ("umbilical cord", "whartons jelly", "fetal"), ("UBERON:0002331",),
        [
            ("umbilical_cord_normal_3vessel", "Normal 3-Vessel Umbilical Cord (2A + 1V)", "animals-anatomy", "slate_blue", "terracotta", {"variant": "normal_3vessel", "rot": 0}, ("2 arteries", "1 vein")),
            ("umbilical_cord_paired_arteries", "Thick-Walled Muscular Umbilical Arteries", "animals-anatomy", "terracotta", "slate_blue", {"variant": "normal_3vessel", "rot": 10, "focus_xy": (46, 48), "focus_r": 13}, ("umbilical artery", "muscular")),
            ("umbilical_cord_single_vein", "Thin-Walled Oxygenated Umbilical Vein", "animals-anatomy", "sage_teal", "terracotta", {"variant": "normal_3vessel", "rot": 0, "focus_xy": (64, 78), "focus_r": 14}, ("umbilical vein", "oxygenated")),
            ("umbilical_cord_whartons_jelly", "Wharton's Jelly Mucoid Connective Matrix", "animals-anatomy", "dusty_plum", "sage_teal", {"variant": "normal_3vessel", "rot": 20, "focus_xy": (64, 60), "focus_r": 10}, ("whartons jelly", "hyaluronan")),
            ("umbilical_cord_amnion_sheath", "Amniotic Epithelial Cord Sheath", "animals-anatomy", "slate_blue", "muted_ochre", {"variant": "normal_3vessel", "rot": 30, "pointer": (20, 26, 34, 38)}, ("amnion", "epithelium")),
            ("umbilical_cord_single_artery_sua", "Single Umbilical Artery (2-Vessel Cord SUA)", "clinical-medical", "terracotta", "dusty_plum", {"variant": "single_artery", "rot": 0}, ("sua", "2-vessel cord")),
            ("umbilical_cord_sua_screening", "SUA Congenital Renal/Cardiac Screening Marker", "clinical-medical", "dusty_plum", "terracotta", {"variant": "single_artery", "rot": 18, "focus_xy": (64, 46), "focus_r": 13}, ("sua", "ultrasound")),
            ("umbilical_cord_vessel_thrombosis", "Umbilical Arterial Thrombosis Occlusion", "clinical-medical", "terracotta", "lab_graphite", {"variant": "thrombosis", "rot": 0}, ("thrombosis", "fetal demise")),
            ("umbilical_cord_compression_nuchal", "Umbilical Cord Compression (Variable Decel)", "clinical-medical", "terracotta", "slate_blue", {"variant": "cord_compression", "rot": 0}, ("cord compression", "nuchal")),
            ("umbilical_cord_prolapse_emergency", "Acute Umbilical Cord Prolapse Compression", "clinical-medical", "dusty_plum", "terracotta", {"variant": "cord_compression", "rot": 15, "focus_xy": (64, 78), "focus_r": 12}, ("cord prolapse", "emergency")),
            ("umbilical_cord_allantoic_remnant", "Urachal / Allantoic Duct Remnant", "animals-anatomy", "sage_teal", "muted_ochre", {"variant": "allantoic_remnant", "rot": 0}, ("allantois", "urachus")),
            ("umbilical_cord_msc_isolation", "Wharton's Jelly Mesenchymal Stem Cells (WJ-MSC)", "cells-immune", "sage_teal", "slate_blue", {"variant": "normal_3vessel", "rot": 40, "badge_xy": (34, 68)}, ("wj-msc", "stem cells")),
            ("umbilical_cord_blood_hsc_bank", "Umbilical Cord Blood Hematopoietic Stem Cells", "cells-immune", "terracotta", "sage_teal", {"variant": "normal_3vessel", "rot": 12, "badge_xy": (64, 78)}, ("cord blood", "cd34")),
            ("umbilical_cord_funisitis", "Acute Funisitis Neutrophilic Vasculitis", "clinical-medical", "muted_ochre", "terracotta", {"variant": "normal_3vessel", "rot": 50, "focus_xy": (82, 48), "focus_r": 13}, ("funisitis", "firs")),
            ("umbilical_cord_hypocoiling", "Hypocoiled Umbilical Cord Architecture", "clinical-medical", "lab_graphite", "slate_blue", {"variant": "normal_3vessel", "rot": 60}, ("hypocoiling", "coiling index")),
            ("umbilical_cord_hypercoiling", "Hypercoiled Umbilical Cord Compression Risk", "clinical-medical", "dusty_plum", "muted_ochre", {"variant": "cord_compression", "rot": 30}, ("hypercoiling", "vascular")),
            ("umbilical_cord_delayed_clamping", "Delayed Umbilical Cord Clamping Transfusion", "clinical-medical", "sage_teal", "terracotta", {"variant": "normal_3vessel", "rot": 5, "pointer": (64, 108, 64, 88)}, ("delayed clamping", "iron")),
            ("umbilical_cord_arterial_gas_ph", "Umbilical Arterial Cord Blood Gas Assay", "labware-assays", "slate_blue", "terracotta", {"variant": "normal_3vessel", "rot": 15, "pointer": (24, 24, 42, 42)}, ("cord gas", "ph")),
            ("umbilical_cord_true_knot_risk", "Umbilical Cord True Knot Venous Stasis", "clinical-medical", "terracotta", "muted_ochre", {"variant": "thrombosis", "rot": 22}, ("true knot", "stasis")),
            ("umbilical_cord_huvec_endothelium", "HUVEC Umbilical Vein Endothelial Isolation", "cells-immune", "slate_blue", "sage_teal", {"variant": "normal_3vessel", "rot": 25, "focus_xy": (74, 78), "focus_r": 8}, ("huvec", "endothelium")),
        ],
    ))

    # 17. Embryo Implantation, Gastrulation & Neurulation (22 icons)
    items.extend(_expand_group(
        "r17_embryo_implantation_gastrula", "Early Embryogenesis & Gastrulation", "animals-anatomy",
        ("embryology", "gastrulation", "neurulation"), ("GO:0007369", "GO:0001841"),
        [
            ("embryo_bilaminar_disc_week2", "Week-2 Bilaminar Embryonic Disc (Epiblast/Hypoblast)", "animals-anatomy", "slate_blue", "terracotta", {"stage": "bilaminar"}, ("bilaminar", "epiblast", "hypoblast")),
            ("embryo_amniotic_cavity_formation", "Amniotic Cavity & Epiblast Roof Formation", "animals-anatomy", "sage_teal", "slate_blue", {"stage": "bilaminar", "focus_xy": (64, 44), "focus_r": 11}, ("amnion", "epiblast")),
            ("embryo_primary_yolk_sac", "Primary Umbilical Vesicle (Yolk Sac) & Hypoblast", "animals-anatomy", "muted_ochre", "terracotta", {"stage": "bilaminar", "focus_xy": (64, 80), "focus_r": 11}, ("yolk sac", "hypoblast")),
            ("embryo_chorionic_cavity_coelom", "Extraembryonic Coelom (Chorionic Cavity)", "animals-anatomy", "dusty_plum", "slate_blue", {"stage": "bilaminar", "focus_xy": (34, 64), "focus_r": 10}, ("chorion", "week 2")),
            ("embryo_trilaminar_gastrulation", "Week-3 Trilaminar Gastrulation (3 Germ Layers)", "animals-anatomy", "slate_blue", "terracotta", {"stage": "trilaminar"}, ("gastrulation", "ectoderm", "mesoderm", "endoderm")),
            ("embryo_primitive_streak_ingression", "Primitive Streak Epiblast EMT Ingression", "signaling-arrows", "terracotta", "slate_blue", {"stage": "trilaminar", "focus_xy": (64, 40), "focus_r": 9}, ("primitive streak", "emt")),
            ("embryo_primitive_node_organizer", "Primitive Node (Hensen's Node) Organizer", "signaling-arrows", "dusty_plum", "muted_ochre", {"stage": "trilaminar", "focus_xy": (64, 40), "focus_r": 12}, ("organizer", "nodal")),
            ("embryo_ectoderm_lineage", "Embryonic Ectoderm Germ Layer", "animals-anatomy", "slate_blue", "sage_teal", {"stage": "trilaminar", "focus_xy": (36, 40), "focus_r": 9}, ("ectoderm", "neuroectoderm")),
            ("embryo_mesoderm_lineage", "Intraembryonic Mesoderm Germ Layer", "animals-anatomy", "terracotta", "muted_ochre", {"stage": "trilaminar", "focus_xy": (36, 64), "focus_r": 9}, ("mesoderm", "brachyury")),
            ("embryo_endoderm_lineage", "Definitive Endoderm Germ Layer", "animals-anatomy", "muted_ochre", "slate_blue", {"stage": "trilaminar", "focus_xy": (36, 88), "focus_r": 9}, ("endoderm", "sox17")),
            ("embryo_left_right_nodal_asymmetry", "Nodal/Lefty Left-Right Body Axis Specification", "signaling-arrows", "sage_teal", "terracotta", {"stage": "trilaminar", "pointer": (64, 40, 28, 40)}, ("left-right", "nodal")),
            ("embryo_fgf_wnt_posterior_gradient", "FGF/Wnt Anterior-Posterior Morphogen Gradient", "signaling-arrows", "dusty_plum", "terracotta", {"stage": "trilaminar", "pointer": (24, 64, 102, 64)}, ("morphogen", "wnt", "fgf")),
            ("embryo_neurulation_neural_tube", "Primary Neurulation & Neural Tube Closure", "animals-anatomy", "slate_blue", "terracotta", {"stage": "neurulation"}, ("neurulation", "neural tube")),
            ("embryo_neural_crest_migration", "Dorsal Neural Crest Cell Delamination & Migration", "cells-immune", "terracotta", "slate_blue", {"stage": "neurulation", "focus_xy": (48, 48), "focus_r": 9}, ("neural crest", "fourth germ layer")),
            ("embryo_notochord_shh_induction", "Notochord Sonic Hedgehog (SHH) Floor Plate Induction", "signaling-arrows", "muted_ochre", "terracotta", {"stage": "neurulation", "focus_xy": (64, 78), "focus_r": 8}, ("notochord", "shh")),
            ("embryo_paraxial_somite_segmentation", "Paraxial Mesoderm Somite Segmentation", "animals-anatomy", "sage_teal", "dusty_plum", {"stage": "neurulation", "focus_xy": (90, 72), "focus_r": 12}, ("somite", "sclerotome")),
            ("embryo_surface_ectoderm_epidermis", "Surface Ectoderm Cutaneous Closure", "animals-anatomy", "dusty_plum", "sage_teal", {"stage": "neurulation", "focus_xy": (32, 44), "focus_r": 9}, ("surface ectoderm", "epidermis")),
            ("embryo_endoderm_primitive_gut", "Dorsal Endoderm Primitive Gut Roof", "animals-anatomy", "muted_ochre", "sage_teal", {"stage": "neurulation", "focus_xy": (64, 92), "focus_r": 10}, ("gut tube", "endoderm")),
            ("embryo_neural_tube_defect_folate", "Neural Tube Closure Defect & Folate Prevention", "clinical-medical", "terracotta", "dusty_plum", {"stage": "neurulation", "focus_xy": (64, 52), "focus_r": 12}, ("ntd", "spina bifida", "folate")),
            ("embryo_gastruloid_organoid_model", "Stem-Cell-Derived Embryoid / Gastruloid Model", "labware-assays", "sage_teal", "muted_ochre", {"stage": "bilaminar", "badge_xy": (64, 59)}, ("gastruloid", "stem cell")),
            ("embryo_bmp4_dorsal_ventral", "BMP4 / Noggin Dorsal-Ventral Neural Patterning", "signaling-arrows", "slate_blue", "muted_ochre", {"stage": "neurulation", "pointer": (64, 24, 64, 44)}, ("bmp4", "noggin")),
            ("embryo_sacrococcygeal_teratoma", "Persistent Primitive Streak Teratoma Origin", "clinical-medical", "lab_graphite", "terracotta", {"stage": "trilaminar", "badge_xy": (64, 40)}, ("teratoma", "primitive streak")),
        ],
    ))

    return items


# ===========================================================================
# CURATED 850-ICON CATALOG — GROUPS D & E (446 icons)
# ===========================================================================

def _catalog_groups_de() -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    # 18. Sagittal Eye Globe (28 icons)
    items.extend(_expand_group(
        "r18_sagittal_eye_globe", "Ocular Globe & Sagittal Anatomy", "animals-anatomy",
        ("eye", "ophthalmology", "globe"), ("UBERON:0000970",),
        [
            ("eye_sagittal_normal_globe", "Normal Sagittal Human Eye Cross-Section", "animals-anatomy", "slate_blue", "terracotta", {"variant": "normal"}, ("eye", "sagittal")),
            ("eye_cornea_anterior_refraction", "Cornea Primary Anterior Refractive Surface", "animals-anatomy", "sage_teal", "terracotta", {"variant": "normal", "focus_xy": (22, 64), "focus_r": 9}, ("cornea", "refraction")),
            ("eye_anterior_chamber_aqueous", "Anterior Chamber & Aqueous Humor Space", "animals-anatomy", "slate_blue", "sage_teal", {"variant": "normal", "focus_xy": (28, 64), "focus_r": 9}, ("anterior chamber", "aqueous")),
            ("eye_iris_pupil_aperture", "Iris Diaphragm & Pupillary Aperture", "animals-anatomy", "dusty_plum", "terracotta", {"variant": "normal", "focus_xy": (36, 52), "focus_r": 8}, ("iris", "pupil")),
            ("eye_ciliary_body_zonules", "Ciliary Body & Suspensory Zonular Fibers", "animals-anatomy", "sage_teal", "muted_ochre", {"variant": "normal", "focus_xy": (40, 44), "focus_r": 8}, ("ciliary body", "zonules")),
            ("eye_crystalline_lens_sagittal", "Biconvex Crystalline Lens Accommodation", "animals-anatomy", "slate_blue", "muted_ochre", {"variant": "normal", "focus_xy": (45, 64), "focus_r": 12}, ("lens", "accommodation")),
            ("eye_vitreous_humor_cavity", "Posterior Vitreous Humor Gel Cavity", "animals-anatomy", "slate_blue", "dusty_plum", {"variant": "normal", "focus_xy": (68, 64), "focus_r": 16}, ("vitreous", "hyaloid")),
            ("eye_retina_neurosensory_lining", "Neurosensory Retina Posterior Lining", "animals-anatomy", "terracotta", "slate_blue", {"variant": "normal", "focus_xy": (88, 44), "focus_r": 10}, ("retina", "photoreceptors")),
            ("eye_choroid_vascular_uvea", "Choroidal Vascular Uveal Layer", "animals-anatomy", "terracotta", "muted_ochre", {"variant": "normal", "focus_xy": (86, 84), "focus_r": 10}, ("choroid", "uvea")),
            ("eye_sclera_fibrous_tunic", "Dense Fibrous Scleral Protective Coat", "animals-anatomy", "lab_graphite", "slate_blue", {"variant": "normal", "focus_xy": (64, 28), "focus_r": 8}, ("sclera", "collagen")),
            ("eye_macula_fovea_centralis", "Macula Lutea & Fovea Centralis Visual Axis", "animals-anatomy", "muted_ochre", "terracotta", {"variant": "normal", "axis_ray": True, "focus_xy": (94, 58), "focus_r": 7}, ("fovea", "macula")),
            ("eye_optic_disc_blind_spot", "Optic Nerve Head & Retinal Nerve Exit", "animals-anatomy", "dusty_plum", "terracotta", {"variant": "normal", "focus_xy": (98, 64), "focus_r": 9}, ("optic nerve", "cn ii")),
            ("eye_optical_visual_axis", "Ocular Visual Axis Light Transmission", "signaling-arrows", "slate_blue", "muted_ochre", {"variant": "normal", "axis_ray": True}, ("visual axis", "optics")),
            ("eye_cataract_sagittal_opacity", "Sagittal Eye with Opaque Cataract Lens", "clinical-medical", "muted_ochre", "terracotta", {"variant": "cataract"}, ("cataract", "lens opacity")),
            ("eye_pseudophakia_iol_sagittal", "Pseudophakic Eye with Intraocular Lens (IOL)", "clinical-medical", "sage_teal", "slate_blue", {"variant": "iol"}, ("iol", "pseudophakia")),
            ("eye_anterior_hyphema", "Anterior Chamber Hyphema Blood Layering", "clinical-medical", "terracotta", "slate_blue", {"variant": "hyphema"}, ("hyphema", "trauma")),
            ("eye_anterior_hypopyon", "Anterior Chamber Hypopyon Leukocyte Level", "clinical-medical", "muted_ochre", "slate_blue", {"variant": "hyphema", "focus_xy": (28, 82), "focus_r": 8}, ("hypopyon", "uveitis", "endophthalmitis")),
            ("eye_retinal_detachment_sagittal", "Rhegmatogenous Retinal Detachment Sagittal", "clinical-medical", "terracotta", "dusty_plum", {"variant": "detachment"}, ("retinal detachment", "subretinal fluid")),
            ("eye_tractional_retinal_detachment", "Tractional Retinal Detachment Vitreoretinal Pull", "clinical-medical", "dusty_plum", "terracotta", {"variant": "detachment", "pointer": (56, 54, 72, 46)}, ("tractional", "pdr")),
            ("eye_choroidal_melanoma_mass", "Uveal Choroidal Melanoma Dome Mass", "clinical-medical", "dusty_plum", "terracotta", {"variant": "melanoma"}, ("uveal melanoma", "oncology")),
            ("eye_retinoblastoma_leukocoria", "Pediatric Retinoblastoma Endophytic Mass", "clinical-medical", "terracotta", "muted_ochre", {"variant": "melanoma", "focus_xy": (76, 82), "focus_r": 12}, ("retinoblastoma", "rb1")),
            ("eye_pars_plana_vitrectomy", "Pars Plana Vitrectomy Cutter Probe", "clinical-medical", "slate_blue", "terracotta", {"variant": "vitrectomy"}, ("vitrectomy", "retina surgery")),
            ("eye_intravitreal_anti_vegf", "Intravitreal Anti-VEGF Injection Pathway", "clinical-medical", "sage_teal", "terracotta", {"variant": "vitrectomy", "focus_xy": (74, 62), "focus_r": 8}, ("intravitreal", "anti-vegf")),
            ("eye_glaucomatous_optic_cupping", "Sagittal Optic Nerve Head Glaucomatous Cupping", "clinical-medical", "slate_blue", "terracotta", {"variant": "cupping"}, ("glaucoma", "cupping")),
            ("eye_posterior_vitreous_detachment", "Posterior Vitreous Detachment (PVD) Weiss Ring", "clinical-medical", "lab_graphite", "slate_blue", {"variant": "normal", "badge_xy": (78, 60)}, ("pvd", "floaters")),
            ("eye_anterior_uveitis_iritis", "Anterior Uveitis (Iritis) Ciliary Flush", "clinical-medical", "terracotta", "dusty_plum", {"variant": "normal", "focus_xy": (36, 44), "focus_r": 9}, ("uveitis", "iritis")),
            ("eye_scleral_buckle_indentation", "Scleral Buckle External Retinal Indentation", "clinical-medical", "sage_teal", "dusty_plum", {"variant": "detachment", "badge_xy": (82, 34)}, ("scleral buckle", "surgery")),
            ("eye_subretinal_gene_therapy", "Subretinal AAV Gene Therapy Bleb Delivery", "dna-rna-crispr", "sage_teal", "terracotta", {"variant": "vitrectomy", "badge_xy": (86, 62)}, ("aav", "gene therapy", "rpe65")),
        ],
    ))

    # 19. Cornea 5-Layer Histology & Tear Film (24 icons)
    items.extend(_expand_group(
        "r19_cornea_five_layers", "Corneal Histology & Tear Film", "animals-anatomy",
        ("cornea", "tear film", "ophthalmology"), ("UBERON:0000964",),
        [
            ("cornea_five_layers_normal", "Normal 5-Layer Cornea & Precorneal Tear Film", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "normal_5layers"}, ("cornea", "5 layers")),
            ("cornea_tear_film_trilayer", "Precorneal Tear Film (Lipid, Aqueous, Mucin)", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "normal_5layers", "focus_xy": (64, 24), "focus_r": 8}, ("tear film", "meibomian")),
            ("cornea_stratified_epithelium", "Stratified Non-Keratinized Corneal Epithelium", "cells-immune", "slate_blue", "terracotta", {"mode": "normal_5layers", "focus_xy": (64, 37), "focus_r": 9}, ("epithelium", "limbal stem")),
            ("cornea_bowmans_layer", "Acellular Collagenous Bowman's Layer", "animals-anatomy", "muted_ochre", "slate_blue", {"mode": "normal_5layers", "focus_xy": (64, 48), "focus_r": 7}, ("bowman", "basement")),
            ("cornea_stromal_collagen_lamellae", "Orthogonal Corneal Stromal Collagen Lamellae", "animals-anatomy", "slate_blue", "dusty_plum", {"mode": "normal_5layers", "focus_xy": (64, 68), "focus_r": 14}, ("stroma", "keratocytes", "transparency")),
            ("cornea_descemets_membrane", "Descemet's Elastic Basement Membrane", "animals-anatomy", "dusty_plum", "sage_teal", {"mode": "normal_5layers", "focus_xy": (64, 90), "focus_r": 7}, ("descemet", "collagen viii")),
            ("cornea_endothelial_pump", "Corneal Endothelium Na+/K+-ATPase Deturgescence Pump", "receptors-membranes", "sage_teal", "terracotta", {"mode": "normal_5layers", "focus_xy": (64, 99), "focus_r": 8}, ("endothelium", "deturgescence")),
            ("cornea_keratoconus_ectasia", "Keratoconus Conical Corneal Ectasia & Thinning", "clinical-medical", "terracotta", "slate_blue", {"mode": "keratoconus"}, ("keratoconus", "ectasia")),
            ("cornea_crosslinking_riboflavin", "Corneal Collagen Cross-Linking (CXL) Stabilization", "clinical-medical", "muted_ochre", "sage_teal", {"mode": "keratoconus", "focus_xy": (64, 46), "focus_r": 10}, ("cxl", "riboflavin", "uv-a")),
            ("cornea_fuchs_endothelial_guttae", "Fuchs Endothelial Dystrophy Descemet Guttae", "clinical-medical", "dusty_plum", "terracotta", {"mode": "fuchs_guttae"}, ("fuchs dystrophy", "guttae")),
            ("cornea_bullous_keratopathy", "Pseudophakic Bullous Keratopathy Stromal Edema", "clinical-medical", "slate_blue", "terracotta", {"mode": "fuchs_guttae", "focus_xy": (64, 72), "focus_r": 12}, ("edema", "endothelial failure")),
            ("cornea_refractive_stromal_flap", "Refractive Keratomileusis Stromal Flap", "clinical-medical", "sage_teal", "terracotta", {"mode": "stromal_flap"}, ("keratomileusis", "refractive")),
            ("cornea_small_incision_lenticule", "Intrastroumal Refractive Lenticule Extraction", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "stromal_flap", "focus_xy": (64, 56), "focus_r": 11}, ("lenticule", "femtosecond")),
            ("cornea_bacterial_ulcer_keratitis", "Microbial Corneal Ulcer & Stromal Melt", "viruses-microbes", "terracotta", "dusty_plum", {"mode": "ulcer"}, ("keratitis", "corneal ulcer")),
            ("cornea_herpes_dendritic_ulcer", "Herpes Simplex Epithelial Keratitis Defect", "viruses-microbes", "dusty_plum", "terracotta", {"mode": "ulcer", "focus_xy": (64, 38), "focus_r": 11}, ("hsv", "dendritic")),
            ("cornea_dry_eye_tear_breakup", "Dry Eye Disease Tear Film Breakup (TBUT)", "clinical-medical", "terracotta", "slate_blue", {"mode": "dry_eye"}, ("dry eye", "tbut")),
            ("cornea_meibomian_gland_dysfunction", "Evaporative Dry Eye Lipid Layer Deficiency", "clinical-medical", "muted_ochre", "terracotta", {"mode": "dry_eye", "focus_xy": (64, 24), "focus_r": 9}, ("mgd", "evaporative")),
            ("cornea_dmek_endothelial_graft", "Descemet Membrane Endothelial Keratoplasty (DMEK)", "clinical-medical", "sage_teal", "dusty_plum", {"mode": "normal_5layers", "pointer": (64, 112, 64, 96)}, ("dmek", "transplant")),
            ("cornea_pkp_full_thickness_graft", "Penetrating Keratoplasty Full-Thickness Graft", "clinical-medical", "slate_blue", "terracotta", {"mode": "normal_5layers", "pointer": (24, 64, 40, 64)}, ("pkp", "corneal graft")),
            ("cornea_pterygium_fibrovascular", "Corneal Pterygium Fibrovascular Wing Invasion", "clinical-medical", "terracotta", "sage_teal", {"mode": "normal_5layers", "pointer": (18, 36, 48, 36)}, ("pterygium", "uv")),
            ("cornea_limbal_stem_cell_deficiency", "Limbal Stem Cell Deficiency Conjunctivalization", "clinical-medical", "dusty_plum", "lab_graphite", {"mode": "ulcer", "badge_xy": (28, 36)}, ("lscd", "stem cells")),
            ("cornea_corneal_nerve_plexus", "Subbasal Corneal Sensory Nerve Plexus (CN V1)", "animals-anatomy", "muted_ochre", "slate_blue", {"mode": "normal_5layers", "badge_xy": (44, 46)}, ("trigeminal", "blink reflex")),
            ("cornea_band_keratopathy_calcium", "Calcific Band Keratopathy Bowman's Deposits", "clinical-medical", "lab_graphite", "muted_ochre", {"mode": "normal_5layers", "focus_xy": (42, 48), "focus_r": 8}, ("band keratopathy", "calcium")),
            ("cornea_arcus_senilis_lipid", "Peripheral Stromal Lipid Deposition (Arcus)", "clinical-medical", "muted_ochre", "lab_graphite", {"mode": "normal_5layers", "focus_xy": (96, 68), "focus_r": 10}, ("arcus", "lipid")),
        ],
    ))

    # 20. Aqueous Drainage & Glaucoma (24 icons)
    items.extend(_expand_group(
        "r20_aqueous_drainage_glaucoma", "Aqueous Drainage & Glaucoma", "clinical-medical",
        ("glaucoma", "aqueous humor", "trabecular meshwork"), ("UBERON:0005969", "MONDO:0005041"),
        [
            ("aqueous_normal_open_angle", "Normal Open-Angle Aqueous Humor Outflow", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "open_angle"}, ("aqueous", "open angle")),
            ("aqueous_trabecular_meshwork", "Trabecular Meshwork Conventional Outflow", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "open_angle", "focus_xy": (68, 48), "focus_r": 11}, ("trabecular meshwork", "outflow")),
            ("aqueous_schlemms_canal", "Schlemm's Canal & Collector Channels", "animals-anatomy", "slate_blue", "terracotta", {"mode": "open_angle", "focus_xy": (68, 36), "focus_r": 10}, ("schlemms canal", "episcleral")),
            ("aqueous_ciliary_epithelium_secretion", "Ciliary Body Non-Pigmented Epithelium Secretion", "animals-anatomy", "dusty_plum", "sage_teal", {"mode": "open_angle", "focus_xy": (92, 74), "focus_r": 12}, ("ciliary processes", "carbonic anhydrase")),
            ("aqueous_uveoscleral_outflow", "Uveoscleral Unconventional Aqueous Drainage", "signaling-arrows", "sage_teal", "muted_ochre", {"mode": "uveoscleral"}, ("uveoscleral", "prostaglandin")),
            ("glaucoma_poag_tm_resistance", "Primary Open-Angle Glaucoma (POAG) TM Resistance", "clinical-medical", "terracotta", "slate_blue", {"mode": "open_angle", "badge_xy": (68, 48)}, ("poag", "iop")),
            ("glaucoma_acute_angle_closure", "Acute Angle-Closure Glaucoma Pupillary Block", "clinical-medical", "terracotta", "dusty_plum", {"mode": "angle_closure"}, ("angle closure", "emergency")),
            ("glaucoma_iris_bombe_block", "Iris Bombe Anterior Chamber Shallowing", "clinical-medical", "dusty_plum", "terracotta", {"mode": "angle_closure", "focus_xy": (50, 56), "focus_r": 12}, ("iris bombe", "pupillary block")),
            ("glaucoma_plateau_iris_syndrome", "Plateau Iris Configuration Narrow Angle", "clinical-medical", "muted_ochre", "terracotta", {"mode": "angle_closure", "focus_xy": (78, 62), "focus_r": 10}, ("plateau iris", "ciliary")),
            ("glaucoma_neovascular_rubeosis", "Neovascular Glaucoma Angle Fibrovascular Membrane", "clinical-medical", "terracotta", "muted_ochre", {"mode": "angle_closure", "badge_xy": (66, 52)}, ("neovascular", "vegf")),
            ("glaucoma_pigment_dispersion", "Pigmentary Glaucoma Trabecular Granules", "clinical-medical", "lab_graphite", "terracotta", {"mode": "open_angle", "badge_xy": (64, 46)}, ("pigment dispersion", "krukenberg")),
            ("glaucoma_pseudoexfoliation", "Pseudoexfoliation Fibrillar Trabecular Clogging", "clinical-medical", "lab_graphite", "dusty_plum", {"mode": "open_angle", "focus_xy": (44, 96), "focus_r": 10}, ("pxf", "loxl1")),
            ("glaucoma_migs_trabecular_stent", "MIGS Trabecular Micro-Bypass Stent", "clinical-medical", "sage_teal", "slate_blue", {"mode": "migs_stent"}, ("migs", "stent")),
            ("glaucoma_trabeculectomy_bleb", "Trabeculectomy Subconjunctival Filtering Bleb", "clinical-medical", "slate_blue", "sage_teal", {"mode": "migs_stent", "pointer": (68, 36, 94, 18)}, ("trabeculectomy", "bleb")),
            ("glaucoma_laser_iridotomy_lpi", "Laser Peripheral Iridotomy (LPI) Bypass", "clinical-medical", "sage_teal", "terracotta", {"mode": "angle_closure", "pointer": (44, 78, 44, 58)}, ("lpi", "yag laser")),
            ("glaucoma_slt_trabeculoplasty", "Selective Laser Trabeculoplasty (SLT) Remodeling", "clinical-medical", "muted_ochre", "sage_teal", {"mode": "open_angle", "pointer": (38, 64, 62, 48)}, ("slt", "laser")),
            ("glaucoma_prostaglandin_analog", "Prostaglandin Analog Uveoscleral Enhancement", "proteins-molecules", "sage_teal", "dusty_plum", {"mode": "uveoscleral", "focus_xy": (92, 86), "focus_r": 11}, ("latanoprost", "fp receptor")),
            ("glaucoma_beta_blocker_ciliary", "Beta-Blocker Aqueous Production Reduction", "proteins-molecules", "slate_blue", "dusty_plum", {"mode": "open_angle", "badge_xy": (94, 68)}, ("timolol", "ciliary body")),
            ("glaucoma_rho_kinase_inhibitor", "Rho-Kinase Inhibitor Trabecular Relaxation", "proteins-molecules", "dusty_plum", "sage_teal", {"mode": "open_angle", "pointer": (46, 48, 66, 48)}, ("rock inhibitor", "tm")),
            ("glaucoma_steroid_induced_tm", "Steroid-Induced Trabecular ECM Crosslinking", "clinical-medical", "muted_ochre", "lab_graphite", {"mode": "open_angle", "focus_xy": (74, 48), "focus_r": 9}, ("steroid responder", "myocilin")),
            ("glaucoma_congenital_buphthalmos", "Primary Congenital Glaucoma Trabeculodysgenesis", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "angle_closure", "badge_xy": (70, 44)}, ("cyp1b1", "congenital")),
            ("glaucoma_tube_shunt_drainage", "Aqueous Drainage Tube Shunt Implantation", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "migs_stent", "focus_xy": (68, 40), "focus_r": 11}, ("tube shunt", "refractory")),
            ("glaucoma_gonioscopy_angle_grade", "Gonioscopy Iridocorneal Angle Grading", "labware-assays", "sage_teal", "terracotta", {"mode": "open_angle", "focus_xy": (54, 62), "focus_r": 12}, ("gonioscopy", "shaffer")),
            ("glaucoma_episcleral_venous_pressure", "Elevated Episcleral Venous Pressure Backflow", "clinical-medical", "terracotta", "slate_blue", {"mode": "open_angle", "pointer": (106, 20, 78, 34)}, ("evp", "schlemms canal")),
        ],
    ))

    # 21. Ocular Ray Optics & Refractive Errors (24 icons)
    items.extend(_expand_group(
        "r21_ocular_ray_optics", "Ocular Optics & Refractive Errors", "signaling-arrows",
        ("optics", "refraction", "ophthalmology"), ("GO:0007601",),
        [
            ("optics_emmetropia_normal", "Emmetropia: Parallel Rays Focused on Fovea", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "emmetropia", "corrective": "none"}, ("emmetropia", "20/20")),
            ("optics_myopia_anterior_focus", "Myopia (Nearsightedness): Pre-Retinal Focus", "clinical-medical", "slate_blue", "terracotta", {"mode": "myopia", "corrective": "none"}, ("myopia", "axial length")),
            ("optics_myopia_concave_correction", "Myopia Correction with Concave Diverging Lens", "clinical-medical", "slate_blue", "sage_teal", {"mode": "myopia", "corrective": "concave"}, ("concave lens", "minus power")),
            ("optics_high_myopia_axial", "High Axial Myopia Elongated Posterior Pole", "clinical-medical", "dusty_plum", "terracotta", {"mode": "myopia", "corrective": "none", "focus_xy": (78, 64), "focus_r": 8}, ("high myopia", "staphyloma")),
            ("optics_hyperopia_posterior_focus", "Hyperopia (Farsightedness): Post-Retinal Focus", "clinical-medical", "terracotta", "muted_ochre", {"mode": "hyperopia", "corrective": "none"}, ("hyperopia", "farsighted")),
            ("optics_hyperopia_convex_correction", "Hyperopia Correction with Convex Converging Lens", "clinical-medical", "sage_teal", "terracotta", {"mode": "hyperopia", "corrective": "convex"}, ("convex lens", "plus power")),
            ("optics_astigmatism_dual_foci", "Regular Astigmatism Dual Meridional Foci", "clinical-medical", "dusty_plum", "terracotta", {"mode": "astigmatism", "corrective": "none"}, ("astigmatism", "conoid of sturm")),
            ("optics_astigmatism_toric_lens", "Astigmatism Correction with Toric Cylindrical Lens", "clinical-medical", "dusty_plum", "sage_teal", {"mode": "astigmatism", "corrective": "convex"}, ("toric lens", "cylinder")),
            ("optics_presbyopia_near_blur", "Presbyopia Age-Related Accommodation Loss", "clinical-medical", "lab_graphite", "terracotta", {"mode": "presbyopia", "corrective": "none"}, ("presbyopia", "reading")),
            ("optics_presbyopia_reading_add", "Presbyopia Near-Add Convex Spectacle Correction", "clinical-medical", "muted_ochre", "sage_teal", {"mode": "presbyopia", "corrective": "convex", "focus_xy": (26, 64), "focus_r": 12}, ("bifocal", "progressive")),
            ("optics_pinhole_depth_of_focus", "Pinhole Aperture Depth-of-Focus Test", "labware-assays", "slate_blue", "muted_ochre", {"mode": "emmetropia", "corrective": "pinhole"}, ("pinhole", "visual acuity")),
            ("optics_spherical_aberration", "Ocular Positive Spherical Aberration", "signaling-arrows", "dusty_plum", "slate_blue", {"mode": "myopia", "corrective": "none", "badge_xy": (54, 48)}, ("spherical aberration", "wavefront")),
            ("optics_chromatic_aberration", "Longitudinal Chromatic Aberration Dispersion", "signaling-arrows", "terracotta", "slate_blue", {"mode": "astigmatism", "corrective": "none", "focus_xy": (90, 64), "focus_r": 11}, ("chromatic", "wavelength")),
            ("optics_corneal_refractive_power", "Corneal +43 Diopter Air-Tear Interface Power", "animals-anatomy", "sage_teal", "muted_ochre", {"mode": "emmetropia", "corrective": "none", "focus_xy": (42, 64), "focus_r": 10}, ("diopter", "cornea")),
            ("optics_lens_accommodation_near", "Crystalline Lens +20D Dynamic Accommodation", "animals-anatomy", "slate_blue", "dusty_plum", {"mode": "emmetropia", "corrective": "none", "focus_xy": (54, 64), "focus_r": 11}, ("accommodation", "helmholtz")),
            ("optics_contact_lens_tear_interface", "Rigid Contact Lens Corneal Optical Correction", "clinical-medical", "sage_teal", "slate_blue", {"mode": "astigmatism", "corrective": "concave"}, ("contact lens", "rgp")),
            ("optics_orthokeratology_myopia", "Orthokeratology Corneal Reshaping Myopia Control", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "myopia", "corrective": "concave", "focus_xy": (42, 64), "focus_r": 10}, ("orthokeratology", "myopia control")),
            ("optics_atropine_myopia_control", "Low-Dose Atropine Axial Elongation Slowing", "clinical-medical", "dusty_plum", "sage_teal", {"mode": "myopia", "corrective": "none", "pointer": (96, 64, 82, 64)}, ("atropine", "pediatric myopia")),
            ("optics_multifocal_iol_diffractive", "Multifocal Diffractive Intraocular Lens Optics", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "astigmatism", "corrective": "none", "focus_xy": (54, 64), "focus_r": 10}, ("multifocal iol", "cataract")),
            ("optics_aphakia_high_hyperopia", "Aphakia Extreme Hyperopic Defocus", "clinical-medical", "terracotta", "lab_graphite", {"mode": "hyperopia", "corrective": "none", "focus_xy": (104, 64), "focus_r": 8}, ("aphakia", "lensless")),
            ("optics_anisometropia_amblyopia", "Anisometropic Defocus Amblyopia Risk", "clinical-medical", "dusty_plum", "terracotta", {"mode": "hyperopia", "corrective": "none", "badge_xy": (94, 64)}, ("amblyopia", "pediatric")),
            ("optics_aberrometry_zernike", "Ocular Wavefront Aberrometry Ray Tracing", "labware-assays", "slate_blue", "sage_teal", {"mode": "emmetropia", "corrective": "none", "pointer": (18, 48, 36, 48)}, ("wavefront", "zernike")),
            ("optics_retinoscopy_reflex", "Streak Retinoscopy Neutralization Optics", "labware-assays", "muted_ochre", "slate_blue", {"mode": "emmetropia", "corrective": "convex"}, ("retinoscopy", "refraction")),
            ("optics_autorefractor_focus", "Automated Infrared Retinal Focus Detection", "labware-assays", "sage_teal", "dusty_plum", {"mode": "emmetropia", "corrective": "pinhole", "focus_xy": (94, 64), "focus_r": 8}, ("autorefractor", "clinical")),
        ],
    ))

    # 22. Retinal Layers Histology & OCT (24 icons)
    items.extend(_expand_group(
        "r22_retinal_layers_histology", "Neural Retina & Macular OCT", "animals-anatomy",
        ("retina", "photoreceptor", "oct"), ("UBERON:0000966",),
        [
            ("retina_10_layers_complete", "10-Layer Neural Retina & RPE Cross-Section", "animals-anatomy", "slate_blue", "terracotta", {"mode": "lamellar_retina"}, ("retina", "10 layers")),
            ("retina_rpe_melanin_monolayer", "Retinal Pigment Epithelium (RPE) Phagocytosis", "cells-immune", "terracotta", "muted_ochre", {"mode": "lamellar_retina", "focus_xy": (64, 99), "focus_r": 9}, ("rpe", "outer segment")),
            ("retina_rod_photoreceptors", "Scotopic Rod Photoreceptor Layer", "cells-immune", "slate_blue", "sage_teal", {"mode": "lamellar_retina", "focus_xy": (28, 82), "focus_r": 9}, ("rods", "scotopic")),
            ("retina_cone_photoreceptors", "Photopic Color Cone Photoreceptor Layer", "cells-immune", "terracotta", "muted_ochre", {"mode": "lamellar_retina", "focus_xy": (42, 82), "focus_r": 9}, ("cones", "photopic")),
            ("retina_outer_nuclear_layer", "Outer Nuclear Layer (ONL) Photoreceptor Somata", "animals-anatomy", "dusty_plum", "slate_blue", {"mode": "lamellar_retina", "focus_xy": (64, 66), "focus_r": 10}, ("onl", "nuclei")),
            ("retina_outer_plexiform_synapse", "Outer Plexiform Layer (OPL) Ribbon Synapses", "signaling-arrows", "sage_teal", "terracotta", {"mode": "lamellar_retina", "focus_xy": (64, 57), "focus_r": 9}, ("opl", "ribbon synapse")),
            ("retina_bipolar_inl_cells", "Inner Nuclear Layer (INL) Bipolar Interneurons", "cells-immune", "muted_ochre", "slate_blue", {"mode": "lamellar_retina", "focus_xy": (54, 48), "focus_r": 9}, ("bipolar cell", "inl")),
            ("retina_horizontal_amacrine_lateral", "Horizontal & Amacrine Lateral Inhibition", "signaling-arrows", "dusty_plum", "sage_teal", {"mode": "lamellar_retina", "pointer": (34, 48, 74, 48)}, ("horizontal cell", "amacrine")),
            ("retina_ganglion_cell_layer", "Retinal Ganglion Cell Layer (GCL) Output", "cells-immune", "slate_blue", "terracotta", {"mode": "lamellar_retina", "focus_xy": (64, 32), "focus_r": 9}, ("rgc", "gcl")),
            ("retina_rnfl_optic_axons", "Retinal Nerve Fiber Layer (RNFL) Unmyelinated Axons", "animals-anatomy", "terracotta", "slate_blue", {"mode": "lamellar_retina", "focus_xy": (86, 22), "focus_r": 8}, ("rnfl", "glaucoma")),
            ("retina_muller_glia_column", "Muller Glial Transretinal Support Column", "cells-immune", "sage_teal", "dusty_plum", {"mode": "lamellar_retina", "pointer": (64, 90, 64, 26)}, ("muller glia", "homeostasis")),
            ("retina_blood_retinal_barrier", "Outer & Inner Blood-Retinal Barrier Tight Junctions", "receptors-membranes", "slate_blue", "muted_ochre", {"mode": "lamellar_retina", "badge_xy": (96, 92)}, ("brb", "rpe")),
            ("retina_iprgc_melanopsin_circadian", "Intrinsically Photosensitive RGC (Melanopsin)", "cells-immune", "dusty_plum", "muted_ochre", {"mode": "lamellar_retina", "badge_xy": (36, 32)}, ("iprgc", "circadian")),
            ("retina_retinitis_pigmentosa_rod", "Retinitis Pigmentosa Progressive Rod Degeneration", "clinical-medical", "lab_graphite", "terracotta", {"mode": "lamellar_retina", "focus_xy": (70, 82), "focus_r": 11}, ("retinitis pigmentosa", "nyctalopia")),
            ("retina_stargardt_abca4_lipofuscin", "Stargardt Macular Dystrophy RPE Lipofuscin", "clinical-medical", "muted_ochre", "dusty_plum", {"mode": "lamellar_retina", "badge_xy": (48, 99)}, ("stargardt", "abca4")),
            ("retina_foveal_pit_oct_normal", "Normal Macular OCT Foveal Pit Contour", "labware-assays", "slate_blue", "sage_teal", {"mode": "foveal_oct"}, ("oct", "foveal pit")),
            ("retina_fovea_cone_only_pit", "Foveola High-Acuity Cone-Only Displacement", "animals-anatomy", "sage_teal", "terracotta", {"mode": "foveal_oct", "focus_xy": (64, 68), "focus_r": 10}, ("foveola", "acuity")),
            ("retina_full_thickness_macular_hole", "Full-Thickness Macular Hole (OCT)", "clinical-medical", "terracotta", "slate_blue", {"mode": "foveal_oct", "macular_hole": True}, ("macular hole", "vitreomacular")),
            ("retina_epiretinal_membrane_pucker", "Epiretinal Membrane (Macular Pucker) OCT", "clinical-medical", "dusty_plum", "terracotta", {"mode": "foveal_oct", "erm": True}, ("erm", "macular pucker")),
            ("retina_cystoid_macular_edema", "Cystoid Macular Edema Intraretinal Fluid", "clinical-medical", "slate_blue", "terracotta", {"mode": "foveal_oct", "badge_xy": (46, 56)}, ("cme", "dme")),
            ("retina_ellipsoid_zone_integrity", "OCT Photoreceptor Ellipsoid Zone (IS/OS) Band", "labware-assays", "muted_ochre", "slate_blue", {"mode": "foveal_oct", "focus_xy": (86, 76), "focus_r": 9}, ("ellipsoid zone", "oct")),
            ("retina_choroidal_pachychoroid", "Central Serous Chorioretinopathy Pachychoroid", "clinical-medical", "terracotta", "sage_teal", {"mode": "foveal_oct", "focus_xy": (64, 96), "focus_r": 10}, ("csc", "pachychoroid")),
            ("retina_light_path_inverted", "Inverted Vertebrate Retina Light Path", "signaling-arrows", "muted_ochre", "terracotta", {"mode": "lamellar_retina", "pointer": (20, 22, 20, 88)}, ("inverted retina", "photons")),
            ("retina_optogenetics_bipolar", "Optogenetic Channelrhodopsin Bipolar Rescue", "dna-rna-crispr", "sage_teal", "terracotta", {"mode": "lamellar_retina", "badge_xy": (74, 48)}, ("optogenetics", "vision restoration")),
        ],
    ))

    # 23. Phototransduction in Lipid Bilayer (24 icons) — uses svg_kit.lipid_bilayer!
    items.extend(_expand_group(
        "r23_phototransduction_bilayer", "Retinal Phototransduction Cascade", "receptors-membranes",
        ("phototransduction", "rhodopsin", "lipid bilayer"), ("GO:0007602", "GO:0009584"),
        [
            ("phototrans_rhodopsin_cascade", "Rod Phototransduction Cascade in Disc Bilayer", "receptors-membranes", "slate_blue", "terracotta", {"mode": "rhodopsin_cascade", "curve": 0.0}, ("rhodopsin", "transducin", "pde6")),
            ("phototrans_11cis_retinal_photon", "Photon 11-cis to All-trans Retinal Isomerization", "receptors-membranes", "dusty_plum", "muted_ochre", {"mode": "rhodopsin_cascade", "curve": 0.0, "focus_xy": (46, 50), "focus_r": 10}, ("11-cis retinal", "metarhodopsin ii")),
            ("phototrans_transducin_gtp_activation", "Heterotrimeric Transducin (Gt) GDP-GTP Exchange", "proteins-molecules", "sage_teal", "terracotta", {"mode": "rhodopsin_cascade", "curve": 0.0, "focus_xy": (56, 76), "focus_r": 10}, ("transducin", "gnat1")),
            ("phototrans_pde6_cgmp_hydrolysis", "PDE6 Activation & cGMP Hydrolysis to 5'-GMP", "proteins-molecules", "slate_blue", "muted_ochre", {"mode": "rhodopsin_cascade", "curve": 0.0, "focus_xy": (82, 76), "focus_r": 10}, ("pde6", "cgmp")),
            ("phototrans_cng_channel_closure", "cGMP-Gated Na+/Ca2+ Channel Closure (Hyperpolarization)", "receptors-membranes", "terracotta", "slate_blue", {"mode": "rhodopsin_cascade", "curve": 0.0, "focus_xy": (86, 52), "focus_r": 10}, ("cng channel", "hyperpolarization")),
            ("phototrans_dark_current_open", "Dark-Adapted Open CNG Channel & Dark Current", "receptors-membranes", "lab_graphite", "slate_blue", {"mode": "dark_current", "curve": 0.0}, ("dark current", "depolarization")),
            ("phototrans_grk1_phosphorylation", "Rhodopsin Kinase (GRK1) C-Terminal Phosphorylation", "proteins-molecules", "dusty_plum", "sage_teal", {"mode": "rhodopsin_cascade", "curve": 4.0, "badge_xy": (46, 68)}, ("grk1", "shutoff")),
            ("phototrans_arrestin1_capping", "Visual Arrestin-1 (SAG) Metarhodopsin Quenching", "proteins-molecules", "sage_teal", "dusty_plum", {"mode": "rhodopsin_cascade", "curve": -4.0, "focus_xy": (46, 72), "focus_r": 9}, ("arrestin", "desensitization")),
            ("phototrans_rgs9_gtpase_accel", "RGS9-1 / Gbeta5 Transducin GTPase Termination", "proteins-molecules", "muted_ochre", "slate_blue", {"mode": "rhodopsin_cascade", "curve": 3.0, "badge_xy": (64, 80)}, ("rgs9", "recovery")),
            ("phototrans_guanylate_cyclase_gcap", "RetGC / GCAP Calcium-Feedback cGMP Resynthesis", "signaling-arrows", "sage_teal", "terracotta", {"mode": "dark_current", "curve": 4.0, "focus_xy": (82, 76), "focus_r": 10}, ("retgc", "gcap", "light adaptation")),
            ("phototrans_recoverin_calcium_sensor", "Recoverin Ca2+ Sensor Light Adaptation", "proteins-molecules", "terracotta", "muted_ochre", {"mode": "rhodopsin_cascade", "curve": -3.0, "badge_xy": (78, 98)}, ("recoverin", "calcium")),
            ("phototrans_nckx1_calcium_extrusion", "NCKX1 Na+/Ca2+-K+ Exchanger Ca2+ Drop", "receptors-membranes", "slate_blue", "sage_teal", {"mode": "rhodopsin_cascade", "curve": 5.0, "pointer": (86, 66, 86, 32)}, ("nckx1", "calcium efflux")),
            ("phototrans_s_cone_blue_opsin", "Short-Wavelength Blue S-Cone Opsin (OPN1SW)", "receptors-membranes", "slate_blue", "dusty_plum", {"mode": "rhodopsin_cascade", "curve": 2.0}, ("s-cone", "blue opsin")),
            ("phototrans_m_cone_green_opsin", "Medium-Wavelength Green M-Cone Opsin (OPN1MW)", "receptors-membranes", "sage_teal", "muted_ochre", {"mode": "rhodopsin_cascade", "curve": -2.0}, ("m-cone", "green opsin")),
            ("phototrans_l_cone_red_opsin", "Long-Wavelength Red L-Cone Opsin (OPN1LW)", "receptors-membranes", "terracotta", "muted_ochre", {"mode": "rhodopsin_cascade", "curve": 2.5}, ("l-cone", "red opsin")),
            ("phototrans_color_blindness_opsin", "X-Linked Red-Green Cone Opsin Deficiency", "clinical-medical", "lab_graphite", "terracotta", {"mode": "dark_current", "curve": -3.0, "focus_xy": (46, 52), "focus_r": 10}, ("deuteranopia", "protanopia")),
            ("phototrans_rpe65_visual_cycle", "RPE65 All-trans to 11-cis Visual Cycle", "signaling-arrows", "muted_ochre", "sage_teal", {"mode": "rhodopsin_cascade", "curve": -5.0, "pointer": (46, 34, 68, 22)}, ("rpe65", "visual cycle")),
            ("phototrans_abca4_flippase", "ABCA4 Disc Rim N-Retinylidene-PE Flippase", "receptors-membranes", "dusty_plum", "terracotta", {"mode": "rhodopsin_cascade", "curve": 6.0, "focus_xy": (24, 52), "focus_r": 9}, ("abca4", "stargardt")),
            ("phototrans_melanopsin_gq_pathway", "Melanopsin (OPN4) Gq/PLC Non-Visual Phototransduction", "receptors-membranes", "dusty_plum", "slate_blue", {"mode": "dark_current", "curve": 3.0}, ("melanopsin", "opn4")),
            ("phototrans_single_photon_amplification", "Single-Photon Rod Signal Amplification Cascade", "signaling-arrows", "muted_ochre", "terracotta", {"mode": "rhodopsin_cascade", "curve": 0.0, "pointer": (48, 76, 86, 76)}, ("amplification", "single photon")),
            ("phototrans_oguchi_station_blindness", "Congenital Stationary Night Blindness (GRK1/SAG)", "clinical-medical", "lab_graphite", "dusty_plum", {"mode": "rhodopsin_cascade", "curve": 3.5}, ("csnb", "oguchi")),
            ("phototrans_leber_amaurosis_lca2", "Leber Congenital Amaurosis (RPE65 Deficiency)", "clinical-medical", "terracotta", "lab_graphite", {"mode": "dark_current", "curve": -4.0}, ("lca2", "rpe65")),
            ("phototrans_achromatopsia_cnga3", "Achromatopsia Cone CNG Channel Mutation (CNGA3)", "clinical-medical", "lab_graphite", "muted_ochre", {"mode": "rhodopsin_cascade", "curve": -2.5, "focus_xy": (86, 52), "focus_r": 9}, ("achromatopsia", "cnga3")),
            ("phototrans_vitamin_a_nyctalopia", "Vitamin A Deficiency Rhodopsin Depletion", "clinical-medical", "muted_ochre", "lab_graphite", {"mode": "dark_current", "curve": 5.0, "badge_xy": (46, 50)}, ("vitamin a", "nyctalopia")),
        ],
    ))

    # 24. Cataract & Crystalline Lens Variants (22 icons)
    items.extend(_expand_group(
        "r24_cataract_lens_variants", "Crystalline Lens & Cataract", "clinical-medical",
        ("cataract", "lens", "ophthalmology"), ("MONDO:0005129", "UBERON:0000965"),
        [
            ("lens_normal_clear_sutures", "Normal Transparent Crystalline Lens & Y-Sutures", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "clear", "rot": 0}, ("crystalline lens", "y-sutures")),
            ("lens_zonular_apparatus", "Circumferential Zonules of Zinn Suspension", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "clear", "rot": 15, "focus_xy": (64, 24), "focus_r": 8}, ("zonules", "accommodation")),
            ("cataract_nuclear_sclerosis", "Age-Related Nuclear Sclerotic Cataract", "clinical-medical", "muted_ochre", "terracotta", {"mode": "nuclear", "rot": 0}, ("nuclear cataract", "brunescent")),
            ("cataract_brunescent_dense", "Dense Brunescent/Morgagnian Nuclear Cataract", "clinical-medical", "terracotta", "dusty_plum", {"mode": "nuclear", "rot": 20, "focus_xy": (64, 64), "focus_r": 18}, ("brunescent", "mature cataract")),
            ("cataract_cortical_spokes", "Cortical Spoke-Like Wedge Cataract", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "cortical", "rot": 0}, ("cortical cataract", "glare")),
            ("cataract_cortical_diabetic", "Diabetic Osmotic Sorbitol Cortical Cataract", "clinical-medical", "dusty_plum", "terracotta", {"mode": "cortical", "rot": 30}, ("diabetic cataract", "sorbitol")),
            ("cataract_posterior_subcapsular", "Posterior Subcapsular Cataract (PSC) Plaque", "clinical-medical", "terracotta", "muted_ochre", {"mode": "psc", "rot": 0}, ("psc", "steroid")),
            ("cataract_radiation_psc", "Ionizing Radiation Posterior Subcapsular Cataract", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "psc", "rot": 35, "focus_xy": (64, 64), "focus_r": 13}, ("radiation", "psc")),
            ("cataract_congenital_lamellar", "Congenital Zonular/Lamellar Pediatric Cataract", "clinical-medical", "slate_blue", "terracotta", {"mode": "nuclear", "rot": 40, "badge_xy": (64, 64)}, ("congenital cataract", "leukocoria")),
            ("cataract_anterior_polar", "Anterior Polar Congenital Lens Opacity", "clinical-medical", "sage_teal", "terracotta", {"mode": "psc", "rot": 55}, ("anterior polar", "congenital")),
            ("lens_ectopia_lentis_marfan", "Ectopia Lentis Zonular Rupture (Marfan FBN1)", "clinical-medical", "dusty_plum", "terracotta", {"mode": "ectopia_lentis", "rot": 0}, ("ectopia lentis", "marfan")),
            ("lens_ectopia_homocystinuria", "Inferonasal Lens Subluxation (Homocystinuria)", "clinical-medical", "terracotta", "slate_blue", {"mode": "ectopia_lentis", "rot": 45}, ("subluxation", "homocystinuria")),
            ("lens_traumatic_rosette", "Blunt Trauma Rosette Cataract", "clinical-medical", "terracotta", "lab_graphite", {"mode": "cortical", "rot": 15, "focus_xy": (64, 64), "focus_r": 12}, ("trauma", "rosette")),
            ("cataract_iol_single_piece", "Foldable Single-Piece Acrylic IOL Implant", "clinical-medical", "sage_teal", "slate_blue", {"mode": "iol_implant", "rot": 0}, ("iol", "phacoemulsification")),
            ("cataract_toric_iol_axis", "Toric Astigmatism-Correcting IOL Alignment", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "iol_implant", "rot": 25, "pointer": (48, 64, 80, 64)}, ("toric iol", "axis")),
            ("cataract_edof_iol_optic", "Extended Depth-of-Focus (EDOF) IOL Optic", "clinical-medical", "dusty_plum", "sage_teal", {"mode": "iol_implant", "rot": 40, "focus_xy": (64, 64), "focus_r": 12}, ("edof", "presbyopia")),
            ("cataract_pco_elschnig_pearls", "Posterior Capsule Opacification (Secondary Cataract)", "clinical-medical", "muted_ochre", "lab_graphite", {"mode": "psc", "rot": 70, "focus_xy": (64, 64), "focus_r": 16}, ("pco", "elschnig pearls")),
            ("cataract_nd_yag_capsulotomy", "Nd:YAG Laser Posterior Capsulotomy Clearing", "clinical-medical", "sage_teal", "terracotta", {"mode": "yag_capsulotomy", "rot": 0}, ("yag laser", "capsulotomy")),
            ("cataract_capsulorhexis_ccc", "Continuous Curvilinear Capsulorhexis (CCC)", "clinical-medical", "slate_blue", "terracotta", {"mode": "clear", "rot": 30, "focus_xy": (64, 64), "focus_r": 19}, ("capsulorhexis", "surgery")),
            ("lens_crystallin_aggregation", "Alpha/Beta/Gamma-Crystallin Protein Aggregation", "proteins-molecules", "muted_ochre", "dusty_plum", {"mode": "nuclear", "rot": 55, "badge_xy": (58, 60)}, ("crystallin", "chaperone")),
            ("cataract_phacoemulsification_probe", "Ultrasonic Phacoemulsification Lens Aspiration", "clinical-medical", "slate_blue", "sage_teal", {"mode": "nuclear", "rot": 10, "pointer": (20, 26, 54, 56)}, ("phacoemulsification", "cataract surgery")),
            ("lens_pseudoexfoliation_zonulopathy", "Pseudoexfoliation Weak Zonular Dialysis", "clinical-medical", "lab_graphite", "muted_ochre", {"mode": "ectopia_lentis", "rot": 22}, ("zonulopathy", "pxf")),
        ],
    ))

    # 25. Macular AMD & Retinopathy (24 icons)
    items.extend(_expand_group(
        "r25_macular_amd_retinopathy", "Macular Degeneration & Retinopathy", "clinical-medical",
        ("macula", "amd", "retinopathy", "fundus"), ("MONDO:0005150", "MONDO:0005271"),
        [
            ("amd_dry_sub_rpe_drusen", "Dry AMD Sub-RPE Drusen Deposits", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "dry_amd_drusen"}, ("dry amd", "drusen")),
            ("amd_complement_cfh_drusen", "Complement Factor H (CFH) Drusen Pathogenesis", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "dry_amd_drusen", "focus_xy": (68, 78), "focus_r": 11}, ("cfh", "complement")),
            ("amd_geographic_atrophy_rpe", "Dry AMD Geographic Atrophy RPE Dropout", "clinical-medical", "lab_graphite", "muted_ochre", {"mode": "dry_amd_drusen", "focus_xy": (64, 72), "focus_r": 14}, ("geographic atrophy", "c3/c5")),
            ("amd_wet_cnv_neovascular", "Wet Neovascular AMD Choroidal Neovascularization", "clinical-medical", "slate_blue", "terracotta", {"mode": "wet_amd_cnv"}, ("wet amd", "cnv", "vegf")),
            ("amd_wet_bruchs_membrane_break", "Bruch's Membrane Break & Subretinal Fluid", "clinical-medical", "dusty_plum", "terracotta", {"mode": "wet_amd_cnv", "focus_xy": (64, 86), "focus_r": 10}, ("bruchs membrane", "exudative")),
            ("amd_anti_vegf_regression", "Anti-VEGF Choroidal Neovascular Regression", "clinical-medical", "sage_teal", "terracotta", {"mode": "wet_amd_cnv", "pointer": (64, 20, 64, 52)}, ("anti-vegf", "macula")),
            ("amd_subretinal_hemorrhage", "Macular Subretinal Hemorrhage & Disciform Scar", "clinical-medical", "terracotta", "dusty_plum", {"mode": "wet_amd_cnv", "badge_xy": (64, 62)}, ("hemorrhage", "scar")),
            ("fundus_normal_posterior_pole", "Normal Ocular Fundus (Optic Disc, Arcades, Macula)", "animals-anatomy", "slate_blue", "terracotta", {"mode": "normal_fundus"}, ("fundus", "ophthalmoscopy")),
            ("fundus_diabetic_npdr_microaneurysm", "Non-Proliferative Diabetic Retinopathy (NPDR)", "clinical-medical", "slate_blue", "terracotta", {"mode": "diabetic_retinopathy"}, ("npdr", "microaneurysms")),
            ("fundus_diabetic_pdr_nvd", "Proliferative Diabetic Retinopathy (PDR) NVD", "clinical-medical", "terracotta", "dusty_plum", {"mode": "diabetic_retinopathy", "focus_xy": (40, 64), "focus_r": 11}, ("pdr", "neovascularization")),
            ("fundus_diabetic_macular_edema", "Diabetic Macular Edema Hard Exudates Ring", "clinical-medical", "muted_ochre", "terracotta", {"mode": "diabetic_retinopathy", "focus_xy": (74, 64), "focus_r": 11}, ("dme", "hard exudates")),
            ("fundus_cotton_wool_ischemia", "Retinal Nerve Fiber Infarct (Cotton-Wool Spot)", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "diabetic_retinopathy", "focus_xy": (54, 72), "focus_r": 9}, ("cotton-wool", "ischemia")),
            ("fundus_hypertensive_retinopathy", "Hypertensive Retinopathy AV Nicking & Flame Hemorrhages", "clinical-medical", "terracotta", "slate_blue", {"mode": "diabetic_retinopathy", "pointer": (28, 36, 56, 44)}, ("hypertension", "av nicking")),
            ("fundus_crao_cherry_red_spot", "Central Retinal Artery Occlusion (Cherry-Red Spot)", "clinical-medical", "slate_blue", "terracotta", {"mode": "crao_cherry_red"}, ("crao", "cherry-red spot")),
            ("fundus_brao_embolus_ischemia", "Branch Retinal Artery Occlusion Hollenhorst Plaque", "clinical-medical", "muted_ochre", "terracotta", {"mode": "crao_cherry_red", "focus_xy": (54, 42), "focus_r": 9}, ("brao", "embolus")),
            ("fundus_crvo_blood_thunder", "Central Retinal Vein Occlusion (CRVO) Hemorrhages", "clinical-medical", "terracotta", "dusty_plum", {"mode": "diabetic_retinopathy", "badge_xy": (40, 64)}, ("crvo", "vein occlusion")),
            ("fundus_horseshoe_retinal_tear", "Horseshoe Flap Retinal Tear (Vitreous Traction)", "clinical-medical", "slate_blue", "terracotta", {"mode": "retinal_tear"}, ("retinal tear", "horseshoe")),
            ("fundus_laser_retinopexy_barricade", "Laser Photocoagulation Retinal Tear Barricade", "clinical-medical", "sage_teal", "terracotta", {"mode": "retinal_tear", "focus_xy": (82, 40), "focus_r": 12}, ("retinopexy", "laser")),
            ("fundus_prp_panretinal_laser", "Panretinal Photocoagulation (PRP) Scatter Burns", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "diabetic_retinopathy", "badge_xy": (88, 42)}, ("prp", "pdr")),
            ("fundus_rop_plus_disease", "Retinopathy of Prematurity (ROP) Demarcation Ridge", "clinical-medical", "dusty_plum", "terracotta", {"mode": "retinal_tear", "badge_xy": (92, 56)}, ("rop", "preterm")),
            ("fundus_fluorescein_angiography", "Fluorescein Angiography Retinal Leakage Map", "labware-assays", "sage_teal", "muted_ochre", {"mode": "normal_fundus", "focus_xy": (74, 64), "focus_r": 12}, ("angiography", "leakage")),
            ("fundus_macular_foveal_avascular", "Foveal Avascular Zone (FAZ) OCT-Angiography", "labware-assays", "slate_blue", "sage_teal", {"mode": "normal_fundus", "focus_xy": (74, 64), "focus_r": 8}, ("faz", "octa")),
            ("fundus_retinitis_cmv_pizza", "Infectious Retinitis Necrotizing Vasculitis", "viruses-microbes", "dusty_plum", "terracotta", {"mode": "diabetic_retinopathy", "focus_xy": (68, 42), "focus_r": 10}, ("retinitis", "cmv")),
            ("fundus_myopic_cnv_lacquer", "Myopic Choroidal Neovascularization & Lacquer Crack", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "wet_amd_cnv", "badge_xy": (48, 86)}, ("myopic cnv", "bruchs")),
        ],
    ))

    # 26. Optic Disc & Visual Pathway (22 icons)
    items.extend(_expand_group(
        "r26_optic_disc_visual_pathway", "Optic Nerve & Visual Pathway", "animals-anatomy",
        ("optic nerve", "visual pathway", "neuro-ophthalmology"), ("UBERON:0000941",),
        [
            ("optic_disc_normal_cdr", "Normal Optic Disc (Cup-to-Disc Ratio 0.3)", "animals-anatomy", "sage_teal", "terracotta", {"mode": "optic_cupping", "cup_r": 9.0}, ("optic disc", "normal")),
            ("optic_disc_glaucoma_cupping", "Glaucomatous Optic Disc Cupping (CDR 0.8)", "clinical-medical", "slate_blue", "terracotta", {"mode": "optic_cupping", "cup_r": 21.0}, ("glaucoma", "cupping")),
            ("optic_disc_lamina_cribrosa", "Exposed Lamina Cribrosa Pores in Deep Cup", "clinical-medical", "dusty_plum", "terracotta", {"mode": "optic_cupping", "cup_r": 22.0, "focus_xy": (64, 64), "focus_r": 14}, ("lamina cribrosa", "glaucoma")),
            ("optic_disc_notching_inferior", "Focal Inferior Neuroretinal Rim Notching", "clinical-medical", "terracotta", "slate_blue", {"mode": "optic_cupping", "cup_r": 18.0, "focus_xy": (64, 86), "focus_r": 9}, ("rim notch", "rnfl")),
            ("optic_disc_papilledema_icp", "Papilledema Elevated ICP Swollen Optic Disc", "clinical-medical", "terracotta", "muted_ochre", {"mode": "papilledema"}, ("papilledema", "icp")),
            ("optic_disc_anterior_ion", "Anterior Ischemic Optic Neuropathy (AION) Edema", "clinical-medical", "dusty_plum", "terracotta", {"mode": "papilledema", "focus_xy": (64, 42), "focus_r": 12}, ("aion", "giant cell")),
            ("optic_disc_atrophy_pallor", "Optic Nerve Atrophy Diffuse Disc Pallor", "clinical-medical", "lab_graphite", "slate_blue", {"mode": "optic_cupping", "cup_r": 14.0}, ("optic atrophy", "pallor")),
            ("optic_disc_neuritis_ms", "Demyelinating Optic Neuritis Disc Hyperemia", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "papilledema", "badge_xy": (64, 64)}, ("optic neuritis", "ms")),
            ("optic_disc_drusen_calcified", "Optic Nerve Head Calcified Pseudopapilledema Drusen", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "optic_cupping", "cup_r": 7.5, "badge_xy": (56, 56)}, ("optic drusen", "pseudopapilledema")),
            ("optic_disc_drance_hemorrhage", "Optic Disc Splinter Hemorrhage (Drance)", "clinical-medical", "terracotta", "muted_ochre", {"mode": "optic_cupping", "cup_r": 17.5, "badge_xy": (82, 80)}, ("drance hemorrhage", "progression")),
            ("visual_pathway_intact_complete", "Intact Retinogeniculate Visual Pathway", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "visual_pathway", "lesion_xy": (64, 52)}, ("visual pathway", "chiasm", "lgn")),
            ("visual_pathway_optic_nerve_lesion", "Pre-Chiasmal Optic Nerve Monocular Blindness", "clinical-medical", "terracotta", "slate_blue", {"mode": "visual_pathway", "lesion_xy": (46, 42)}, ("monocular", "rapd")),
            ("visual_pathway_bitemporal_chiasm", "Optic Chiasm Compression (Bitemporal Hemianopia)", "clinical-medical", "dusty_plum", "terracotta", {"mode": "visual_pathway", "lesion_xy": (64, 52), "focus_xy": (64, 52), "focus_r": 9}, ("bitemporal", "pituitary adenoma")),
            ("visual_pathway_optic_tract_homonymous", "Optic Tract Lesion Contralateral Homonymous Hemianopia", "clinical-medical", "slate_blue", "terracotta", {"mode": "visual_pathway", "lesion_xy": (78, 62)}, ("homonymous hemianopia", "optic tract")),
            ("visual_pathway_lgn_relay_nucleus", "Lateral Geniculate Nucleus (LGN) 6-Layer Relay", "animals-anatomy", "sage_teal", "dusty_plum", {"mode": "visual_pathway", "lesion_xy": (88, 72)}, ("lgn", "thalamus")),
            ("visual_pathway_meyers_loop", "Temporal Meyer's Loop (Superior Quadrantanopia)", "clinical-medical", "muted_ochre", "terracotta", {"mode": "visual_pathway", "lesion_xy": (88, 86)}, ("meyers loop", "pie in the sky")),
            ("visual_pathway_parietal_radiation", "Parietal Optic Radiation (Inferior Quadrantanopia)", "clinical-medical", "dusty_plum", "slate_blue", {"mode": "visual_pathway", "lesion_xy": (40, 86)}, ("baum loop", "parietal")),
            ("visual_pathway_occipital_macular_sparing", "Primary Visual Cortex V1 Macular-Sparing Stroke", "clinical-medical", "terracotta", "muted_ochre", {"mode": "visual_pathway", "lesion_xy": (86, 102)}, ("v1", "calcarine", "pca stroke")),
            ("visual_pathway_pupillary_light_reflex", "Afferent/Efferent Pupillary Light Reflex Arc", "signaling-arrows", "sage_teal", "terracotta", {"mode": "visual_pathway", "lesion_xy": (40, 72), "pointer": (38, 26, 60, 50)}, ("plr", "edinger-westphal")),
            ("visual_pathway_nasal_decussation", "Nasal Retinal Fiber Chiasmal Decussation", "animals-anatomy", "slate_blue", "muted_ochre", {"mode": "visual_pathway", "lesion_xy": (64, 52), "pointer": (44, 36, 82, 70)}, ("decussation", "binocular")),
            ("visual_pathway_leber_hereditary", "Leber Hereditary Optic Neuropathy (LHON) mtDNA", "clinical-medical", "dusty_plum", "lab_graphite", {"mode": "optic_cupping", "cup_r": 12.0, "focus_xy": (78, 64), "focus_r": 9}, ("lhon", "mitochondrial")),
            ("visual_pathway_perimetry_scotoma", "Automated Perimetry Arcuate Visual Field Defect", "labware-assays", "slate_blue", "dusty_plum", {"mode": "optic_cupping", "cup_r": 19.5, "pointer": (24, 28, 44, 46)}, ("perimetry", "scotoma")),
        ],
    ))

    # 27. Outer, Middle & Inner Ear Anatomy (26 icons)
    items.extend(_expand_group(
        "r27_ear_outer_middle_inner", "Outer, Middle & Inner Ear Anatomy", "animals-anatomy",
        ("ear", "auditory", "ent", "otology"), ("UBERON:0001690",),
        [
            ("ear_complete_coronal_anatomy", "Complete Outer, Middle & Inner Ear Anatomy", "animals-anatomy", "slate_blue", "terracotta", {"mode": "normal_ear"}, ("ear", "ossicles", "cochlea")),
            ("ear_pinna_external_auditory_canal", "Auricle (Pinna) & External Auditory Canal", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "normal_ear", "focus_xy": (28, 60), "focus_r": 12}, ("pinna", "eac")),
            ("ear_tympanic_membrane_eardrum", "Tympanic Membrane (Pars Tensa & Flaccida)", "animals-anatomy", "dusty_plum", "terracotta", {"mode": "normal_ear", "focus_xy": (54, 62), "focus_r": 10}, ("tympanic membrane", "eardrum")),
            ("ear_ossicular_chain_lever", "Ossicular Impedance-Matching Chain (Malleus-Incus-Stapes)", "animals-anatomy", "muted_ochre", "slate_blue", {"mode": "normal_ear", "focus_xy": (64, 56), "focus_r": 11}, ("malleus", "incus", "stapes")),
            ("ear_oval_window_stapes_footplate", "Stapes Footplate Articulation at Oval Window", "animals-anatomy", "slate_blue", "muted_ochre", {"mode": "normal_ear", "focus_xy": (74, 58), "focus_r": 8}, ("oval window", "stapes")),
            ("ear_eustachian_tube_ventilation", "Eustachian (Auditory) Tube Middle Ear Equalization", "animals-anatomy", "sage_teal", "terracotta", {"mode": "normal_ear", "focus_xy": (60, 84), "focus_r": 10}, ("eustachian tube", "pressure")),
            ("ear_cochlea_spiral_labyrinth", "Bony Spiral Cochlea & Auditory Nerve (CN VIII)", "animals-anatomy", "dusty_plum", "sage_teal", {"mode": "normal_ear", "focus_xy": (94, 72), "focus_r": 14}, ("cochlea", "cn viii")),
            ("ear_semicircular_canals_overview", "Inner Ear Semicircular Vestibular Canals", "animals-anatomy", "terracotta", "slate_blue", {"mode": "normal_ear", "focus_xy": (86, 46), "focus_r": 11}, ("vestibular", "balance")),
            ("ear_acute_otitis_media_effusion", "Acute Otitis Media Purulent Middle Ear Effusion", "clinical-medical", "terracotta", "muted_ochre", {"mode": "otitis_media"}, ("otitis media", "effusion")),
            ("ear_otitis_media_serous", "Otitis Media with Effusion (Glue Ear)", "clinical-medical", "muted_ochre", "slate_blue", {"mode": "otitis_media", "focus_xy": (64, 72), "focus_r": 10}, ("ome", "conductive loss")),
            ("ear_tympanic_membrane_perforation", "Tympanic Membrane Central Perforation", "clinical-medical", "terracotta", "dusty_plum", {"mode": "perforation"}, ("perforation", "trauma")),
            ("ear_tympanostomy_grommet_tube", "Myringotomy & Tympanostomy Ventilation Tube", "clinical-medical", "sage_teal", "slate_blue", {"mode": "grommet_tube"}, ("grommet", "ventilation tube")),
            ("ear_otosclerosis_stapes_fixation", "Otosclerosis Stapes Footplate Bony Fixation", "clinical-medical", "lab_graphite", "terracotta", {"mode": "normal_ear", "badge_xy": (73, 58)}, ("otosclerosis", "stapedectomy")),
            ("ear_cholesteatoma_keratin_sac", "Middle Ear Cholesteatoma Keratinizing Cyst", "clinical-medical", "dusty_plum", "terracotta", {"mode": "cholesteatoma"}, ("cholesteatoma", "erosion")),
            ("ear_cochlear_implant_array", "Cochlear Implant Intracochlear Electrode Array", "clinical-medical", "slate_blue", "sage_teal", {"mode": "cochlear_implant"}, ("cochlear implant", "snhl")),
            ("ear_acoustic_neuroma_schwannoma", "Vestibular Schwannoma (Acoustic Neuroma CN VIII)", "clinical-medical", "dusty_plum", "terracotta", {"mode": "normal_ear", "badge_xy": (106, 60)}, ("schwannoma", "cpa tumor")),
            ("ear_conductive_hearing_loss", "Conductive Hearing Loss External/Middle Block", "clinical-medical", "muted_ochre", "terracotta", {"mode": "otitis_media", "pointer": (24, 60, 50, 62)}, ("conductive", "rinne")),
            ("ear_sensorineural_hearing_loss", "Sensorineural Hearing Loss Cochlear/Neural", "clinical-medical", "slate_blue", "terracotta", {"mode": "normal_ear", "pointer": (106, 86, 94, 76)}, ("snhl", "presbycusis")),
            ("ear_stapedius_acoustic_reflex", "Stapedius Muscle Acoustic Attenuation Reflex", "signaling-arrows", "sage_teal", "muted_ochre", {"mode": "normal_ear", "pointer": (68, 72, 72, 60)}, ("stapedius", "cn vii")),
            ("ear_cerumen_impaction_canal", "External Auditory Canal Cerumen Impaction", "clinical-medical", "muted_ochre", "lab_graphite", {"mode": "normal_ear", "badge_xy": (40, 60)}, ("cerumen", "impaction")),
            ("ear_otitis_externa_swimmers", "Acute Otitis Externa Canal Edema", "viruses-microbes", "terracotta", "sage_teal", {"mode": "normal_ear", "focus_xy": (38, 60), "focus_r": 10}, ("otitis externa", "pseudomonas")),
            ("ear_barotrauma_eustachian", "Middle Ear Barotrauma Negative Pressure", "clinical-medical", "slate_blue", "dusty_plum", {"mode": "perforation", "pointer": (56, 88, 64, 74)}, ("barotrauma", "eustachian")),
            ("ear_ossiculoplasty_prosthesis", "Ossicular Chain Reconstruction Prosthesis (PORP/TORP)", "clinical-medical", "sage_teal", "dusty_plum", {"mode": "grommet_tube", "focus_xy": (66, 56), "focus_r": 9}, ("ossiculoplasty", "surgery")),
            ("ear_tympanometry_compliance", "Tympanometry Eardrum Acoustic Compliance", "labware-assays", "slate_blue", "sage_teal", {"mode": "normal_ear", "pointer": (30, 60, 50, 62)}, ("tympanometry", "audiology")),
            ("ear_otoacoustic_emissions_oae", "Otoacoustic Emissions (OAE) Newborn Screening", "labware-assays", "sage_teal", "muted_ochre", {"mode": "normal_ear", "pointer": (82, 68, 34, 60)}, ("oae", "newborn screen")),
            ("ear_bone_anchored_hearing_aid", "Bone-Anchored Osseointegrated Hearing Device", "clinical-medical", "lab_graphite", "sage_teal", {"mode": "cochlear_implant", "focus_xy": (32, 24), "focus_r": 9}, ("baha", "bone conduction")),
        ],
    ))

    # 28. Cochlea Cross-Section & Organ of Corti (26 icons)
    items.extend(_expand_group(
        "r28_cochlea_organ_of_corti", "Cochlea & Organ of Corti", "animals-anatomy",
        ("cochlea", "organ of corti", "hair cells", "hearing"), ("UBERON:0002227", "UBERON:0001844"),
        [
            ("corti_complete_cross_section", "Cochlear Duct & Organ of Corti Cross-Section", "animals-anatomy", "slate_blue", "terracotta", {"mode": "organ_of_corti"}, ("organ of corti", "scala media")),
            ("corti_scala_vestibuli_perilymph", "Scala Vestibuli (Na+-Rich Perilymph)", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "organ_of_corti", "focus_xy": (54, 38), "focus_r": 10}, ("scala vestibuli", "perilymph")),
            ("corti_scala_media_endolymph", "Scala Media (+80mV K+-Rich Endolymph)", "animals-anatomy", "sage_teal", "muted_ochre", {"mode": "organ_of_corti", "focus_xy": (78, 48), "focus_r": 10}, ("scala media", "endolymph")),
            ("corti_scala_tympani_perilymph", "Scala Tympani Perilymph & Round Window", "animals-anatomy", "slate_blue", "dusty_plum", {"mode": "organ_of_corti", "focus_xy": (64, 88), "focus_r": 11}, ("scala tympani", "perilymph")),
            ("corti_reissners_membrane", "Reissner's (Vestibular) Ion-Tight Membrane", "receptors-membranes", "dusty_plum", "slate_blue", {"mode": "organ_of_corti", "focus_xy": (60, 44), "focus_r": 9}, ("reissner", "barrier")),
            ("corti_stria_vascularis_pump", "Stria Vascularis Endocochlear Potential Generator", "receptors-membranes", "terracotta", "muted_ochre", {"mode": "organ_of_corti", "focus_xy": (102, 56), "focus_r": 9}, ("stria vascularis", "kcnq1")),
            ("corti_tectorial_membrane_shear", "Acellular Tectorial Membrane Shearing Gel", "animals-anatomy", "muted_ochre", "terracotta", {"mode": "organ_of_corti", "focus_xy": (58, 56), "focus_r": 10}, ("tectorial membrane", "tecta")),
            ("corti_basilar_membrane_tonotopy", "Basilar Membrane Tonotopic Traveling Wave", "signaling-arrows", "slate_blue", "terracotta", {"mode": "organ_of_corti", "focus_xy": (64, 74), "focus_r": 12}, ("basilar membrane", "tonotopy")),
            ("corti_inner_hair_cell_afferent", "Single Row Inner Hair Cell (Primary Sensory)", "cells-immune", "terracotta", "slate_blue", {"mode": "organ_of_corti", "focus_xy": (40, 67), "focus_r": 9}, ("ihc", "afferent")),
            ("corti_outer_hair_cells_3rows", "Three Rows Outer Hair Cells (Cochlear Amplifier)", "cells-immune", "sage_teal", "terracotta", {"mode": "organ_of_corti", "focus_xy": (73, 67), "focus_r": 11}, ("ohc", "prestin")),
            ("corti_prestin_electromotility", "OHC Prestin Somatic Electromotility Amplification", "proteins-molecules", "sage_teal", "muted_ochre", {"mode": "organ_of_corti", "pointer": (73, 52, 73, 62)}, ("prestin", "slc26a5")),
            ("corti_tunnel_of_corti_pillars", "Tunnel of Corti & Inner/Outer Pillar Cells", "animals-anatomy", "dusty_plum", "slate_blue", {"mode": "organ_of_corti", "focus_xy": (52, 68), "focus_r": 9}, ("pillar cells", "tunnel")),
            ("corti_spiral_ganglion_neurons", "Type I Spiral Ganglion Auditory Afferents", "cells-immune", "terracotta", "sage_teal", {"mode": "organ_of_corti", "focus_xy": (28, 88), "focus_r": 9}, ("spiral ganglion", "cn viii")),
            ("corti_olivocochlear_efferent", "Medial Olivocochlear (MOC) Efferent Feedback", "signaling-arrows", "dusty_plum", "terracotta", {"mode": "organ_of_corti", "pointer": (34, 90, 72, 74)}, ("efferent", "ach")),
            ("corti_noise_induced_ohc_loss", "Noise-Induced Outer Hair Cell Apoptosis", "clinical-medical", "terracotta", "lab_graphite", {"mode": "ohc_loss"}, ("nihl", "ohc loss")),
            ("corti_aminoglycoside_ototoxicity", "Aminoglycoside / Cisplatin Basal OHC Ototoxicity", "clinical-medical", "dusty_plum", "terracotta", {"mode": "ohc_loss", "focus_xy": (70, 67), "focus_r": 12}, ("ototoxicity", "cisplatin")),
            ("corti_presbycusis_high_freq", "Age-Related Sensory Presbycusis (Basal Turn)", "clinical-medical", "lab_graphite", "slate_blue", {"mode": "ohc_loss", "badge_xy": (40, 67)}, ("presbycusis", "aging")),
            ("corti_menieres_endolymph_hydrops", "Meniere's Disease Endolymphatic Hydrops Distension", "clinical-medical", "slate_blue", "terracotta", {"mode": "hydrops"}, ("menieres", "hydrops", "vertigo")),
            ("corti_hydrops_reissner_bulge", "Endolymphatic Hydrops Reissner's Membrane Bulging", "clinical-medical", "dusty_plum", "terracotta", {"mode": "hydrops", "focus_xy": (60, 34), "focus_r": 10}, ("hydrops", "tinnitus")),
            ("corti_connexin26_k_recycling", "Connexin-26 (GJB2) Potassium Recycling Pathway", "receptors-membranes", "sage_teal", "slate_blue", {"mode": "organ_of_corti", "pointer": (82, 72, 102, 58)}, ("gjb2", "connexin 26")),
            ("corti_basal_high_frequency_stiff", "Basal Turn Stiff Narrow Basilar Membrane (20 kHz)", "signaling-arrows", "terracotta", "muted_ochre", {"mode": "organ_of_corti", "pointer": (24, 74, 44, 74)}, ("high frequency", "base")),
            ("corti_apical_low_frequency_wide", "Apical Turn Flexible Wide Basilar Membrane (20 Hz)", "signaling-arrows", "slate_blue", "muted_ochre", {"mode": "organ_of_corti", "pointer": (104, 74, 80, 74)}, ("low frequency", "apex")),
            ("corti_hidden_hearing_loss_synapse", "Cochlear Synaptopathy (Hidden Hearing Loss)", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "organ_of_corti", "badge_xy": (40, 74)}, ("synaptopathy", "ribbon")),
            ("corti_otof_gene_therapy", "Otoferlin (OTOF) Inner Hair Cell Gene Therapy", "dna-rna-crispr", "sage_teal", "terracotta", {"mode": "organ_of_corti", "badge_xy": (40, 67)}, ("otof", "gene therapy")),
            ("corti_deiters_supporting_cells", "Deiters & Hensen Supporting Cells", "cells-immune", "muted_ochre", "sage_teal", {"mode": "organ_of_corti", "focus_xy": (78, 72), "focus_r": 9}, ("deiters", "supporting")),
            ("corti_endocochlear_potential_80mv", "Strial +80 mV Endocochlear Battery Potential", "signaling-arrows", "muted_ochre", "terracotta", {"mode": "organ_of_corti", "pointer": (102, 56, 74, 62)}, ("endocochlear potential", "k+")),
        ],
    ))

    # 29. Hair Cell Stereocilia & Mechanotransduction (24 icons)
    items.extend(_expand_group(
        "r29_hair_cell_stereocilia", "Hair Cell Mechanotransduction", "receptors-membranes",
        ("stereocilia", "mechanotransduction", "hair cell"), ("GO:0050954", "CL:0000855"),
        [
            ("hair_cell_resting_staircase", "Resting Hair Cell Graded Stereocilia Staircase", "cells-immune", "slate_blue", "terracotta", {"deflect": 0.0}, ("stereocilia", "kinocilium")),
            ("hair_cell_excitatory_deflection", "Excitatory Deflection Toward Kinocilium (Depolarization)", "signaling-arrows", "terracotta", "sage_teal", {"deflect": 7.5}, ("depolarization", "k+ influx")),
            ("hair_cell_inhibitory_deflection", "Inhibitory Deflection Away from Kinocilium (Hyperpolarization)", "signaling-arrows", "slate_blue", "dusty_plum", {"deflect": -6.5}, ("hyperpolarization", "channel closed")),
            ("hair_cell_tip_link_cdh23_pcdh15", "Cadherin-23 / Protocadherin-15 Tip-Link Filament", "proteins-molecules", "sage_teal", "terracotta", {"deflect": 4.0, "focus_xy": (64, 28), "focus_r": 10}, ("cdh23", "pcdh15", "tip link")),
            ("hair_cell_met_tmc1_channel", "TMC1/TMC2 Mechanoelectrical Transduction (MET) Channel", "receptors-membranes", "dusty_plum", "terracotta", {"deflect": 6.0, "focus_xy": (68, 25), "focus_r": 9}, ("tmc1", "met channel")),
            ("hair_cell_tip_link_breakage", "Acoustic Trauma Tip-Link Breakage & Temporary Shift", "clinical-medical", "terracotta", "lab_graphite", {"deflect": 8.0, "broken_links": True}, ("acoustic trauma", "tts")),
            ("hair_cell_tip_link_regeneration", "Broken Tip-Link Regeneration & Recovery", "clinical-medical", "sage_teal", "muted_ochre", {"deflect": 0.0, "broken_links": True}, ("recovery", "tip link")),
            ("hair_cell_ribbon_synapse_glutamate", "Basal Synaptic Ribbon & Glutamate Exocytosis", "organelles", "muted_ochre", "terracotta", {"deflect": 5.0, "focus_xy": (64, 92), "focus_r": 10}, ("ribbon synapse", "glutamate")),
            ("hair_cell_otoferlin_ca_sensor", "Otoferlin Ca2+-Triggered Vesicle Fusion", "proteins-molecules", "sage_teal", "terracotta", {"deflect": 5.5, "badge_xy": (64, 92)}, ("otoferlin", "exocytosis")),
            ("hair_cell_cav13_calcium_channel", "Basolateral CaV1.3 L-Type Calcium Channel", "receptors-membranes", "dusty_plum", "muted_ochre", {"deflect": 4.5, "focus_xy": (64, 96), "focus_r": 8}, ("cav1.3", "calcium")),
            ("hair_cell_cuticular_plate_actin", "Actin-Rich Cuticular Plate & Rootlets", "organelles", "slate_blue", "muted_ochre", {"deflect": 0.0, "focus_xy": (64, 59), "focus_r": 12}, ("cuticular plate", "f-actin")),
            ("hair_cell_myosin_viia_adaptation", "Myosin-VIIa Slow Adaptation Motor (Usher 1B)", "proteins-molecules", "dusty_plum", "sage_teal", {"deflect": 3.0, "focus_xy": (76, 32), "focus_r": 9}, ("myo7a", "usher syndrome")),
            ("hair_cell_myosin_xv_length", "Myosin-XVa / Whirlin Stereocilia Length Control", "proteins-molecules", "slate_blue", "sage_teal", {"deflect": 0.0, "pointer": (84, 54, 84, 18)}, ("myo15a", "whirlin")),
            ("hair_cell_bk_potassium_efflux", "Basolateral BK/KCNQ4 K+ Repolarization Efflux", "receptors-membranes", "sage_teal", "slate_blue", {"deflect": -4.0, "pointer": (84, 78, 102, 78)}, ("kcnq4", "repolarization")),
            ("hair_cell_vestibular_calyx", "Type I Vestibular Hair Cell Afferent Calyx", "cells-immune", "muted_ochre", "slate_blue", {"deflect": 3.5, "focus_xy": (64, 102), "focus_r": 11}, ("type i", "calyx")),
            ("hair_cell_aminoglycoside_entry", "Aminoglycoside Uptake Through Open MET Channel", "clinical-medical", "terracotta", "dusty_plum", {"deflect": 6.5, "pointer": (60, 16, 60, 32)}, ("gentamicin", "ototoxicity")),
            ("hair_cell_usher_syndrome_disarray", "Usher Syndrome Disorganized Hair Bundle", "clinical-medical", "lab_graphite", "terracotta", {"deflect": -7.5, "broken_links": True}, ("usher", "deafblindness")),
            ("hair_cell_espin_actin_crosslink", "Espin F-Actin Core Crosslinking in Stereocilia", "proteins-molecules", "slate_blue", "terracotta", {"deflect": 1.5, "focus_xy": (52, 42), "focus_r": 9}, ("espin", "actin")),
            ("hair_cell_planar_cell_polarity", "Planar Cell Polarity (Vangl2/Fz) Bundle Orientation", "signaling-arrows", "dusty_plum", "sage_teal", {"deflect": 2.0, "pointer": (42, 46, 86, 46)}, ("pcp", "vangl2")),
            ("hair_cell_fast_adaptation_ca", "Fast Ca2+-Dependent MET Channel Adaptation", "signaling-arrows", "terracotta", "muted_ochre", {"deflect": 4.8, "badge_xy": (60, 30)}, ("fast adaptation", "calcium")),
            ("hair_cell_atoh1_regeneration", "Atoh1 Transcription Factor Hair Cell Regeneration", "dna-rna-crispr", "sage_teal", "terracotta", {"deflect": 0.0, "focus_xy": (64, 78), "focus_r": 10}, ("atoh1", "regeneration")),
            ("hair_cell_kinocilium_polarity", "True Microtubule Kinocilium Tallest Pole", "organelles", "terracotta", "slate_blue", {"deflect": 2.5, "focus_xy": (85, 22), "focus_r": 8}, ("kinocilium", "polarity")),
            ("hair_cell_phase_locking_timing", "Sub-Millisecond Auditory Phase-Locking Encoding", "signaling-arrows", "slate_blue", "muted_ochre", {"deflect": 5.2, "pointer": (64, 96, 64, 112)}, ("phase locking", "timing")),
            ("hair_cell_tinnitus_spontaneous", "Deafferentation Spontaneous Firing (Tinnitus)", "clinical-medical", "dusty_plum", "terracotta", {"deflect": -2.0, "broken_links": True, "badge_xy": (64, 102)}, ("tinnitus", "hyperactivity")),
        ],
    ))

    # 30. Vestibular Labyrinth & Otolith Organs (24 icons)
    items.extend(_expand_group(
        "r30_vestibular_labyrinth", "Vestibular System & Balance", "animals-anatomy",
        ("vestibular", "semicircular canals", "otolith", "balance"), ("UBERON:0001840", "GO:0050957"),
        [
            ("vestibular_3_canals_complete", "Complete Vestibular Labyrinth (3 Canals, Utricle, Saccule)", "animals-anatomy", "slate_blue", "terracotta", {"mode": "full_labyrinth"}, ("semicircular canals", "utricle", "saccule")),
            ("vestibular_anterior_superior_canal", "Anterior (Superior) Semicircular Canal (Pitch)", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "full_labyrinth", "focus_xy": (54, 30), "focus_r": 12}, ("superior canal", "pitch")),
            ("vestibular_posterior_canal", "Posterior Semicircular Canal (Roll)", "animals-anatomy", "dusty_plum", "terracotta", {"mode": "full_labyrinth", "focus_xy": (92, 52), "focus_r": 12}, ("posterior canal", "roll")),
            ("vestibular_lateral_horizontal_canal", "Lateral (Horizontal) Semicircular Canal (Yaw)", "animals-anatomy", "terracotta", "slate_blue", {"mode": "full_labyrinth", "focus_xy": (36, 80), "focus_r": 12}, ("horizontal canal", "yaw")),
            ("vestibular_ampulla_crista_cupula", "Ampulla & Crista Ampullaris Gelatinous Cupula", "animals-anatomy", "muted_ochre", "terracotta", {"mode": "full_labyrinth", "focus_xy": (47, 57), "focus_r": 9}, ("ampulla", "cupula")),
            ("vestibular_utricle_horizontal", "Utricle Horizontal Linear Acceleration Organ", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "full_labyrinth", "focus_xy": (62, 62), "focus_r": 11}, ("utricle", "linear")),
            ("vestibular_saccule_vertical", "Saccule Vertical Gravity Acceleration Organ", "animals-anatomy", "terracotta", "muted_ochre", {"mode": "full_labyrinth", "focus_xy": (68, 82), "focus_r": 10}, ("saccule", "gravity")),
            ("vestibular_cn8_scarpa_ganglion", "Vestibular Nerve & Scarpa's Ganglion", "animals-anatomy", "dusty_plum", "slate_blue", {"mode": "full_labyrinth", "focus_xy": (92, 96), "focus_r": 10}, ("scarpa ganglion", "cn viii")),
            ("vestibular_bppv_canalithiasis", "BPPV Posterior Canal Canalithiasis (Otoconia Debris)", "clinical-medical", "terracotta", "muted_ochre", {"mode": "bppv_canalith"}, ("bppv", "canalithiasis")),
            ("vestibular_epley_repositioning", "Epley Canalith Repositioning Clearance", "clinical-medical", "sage_teal", "terracotta", {"mode": "bppv_canalith", "pointer": (94, 52, 72, 60)}, ("epley maneuver", "bppv")),
            ("vestibular_cupulolithiasis", "BPPV Cupulolithiasis Adherent Otoconia", "clinical-medical", "dusty_plum", "terracotta", {"mode": "bppv_canalith", "focus_xy": (78, 72), "focus_r": 9}, ("cupulolithiasis", "vertigo")),
            ("vestibular_superior_canal_dehiscence", "Superior Semicircular Canal Dehiscence (SSCD)", "clinical-medical", "terracotta", "slate_blue", {"mode": "dehiscence"}, ("sscd", "third window")),
            ("vestibular_neuritis_inflammation", "Acute Vestibular Neuritis (Superior Division)", "clinical-medical", "terracotta", "dusty_plum", {"mode": "full_labyrinth", "focus_xy": (88, 92), "focus_r": 11}, ("vestibular neuritis", "nystagmus")),
            ("vestibular_vor_head_impulse", "Vestibulo-Ocular Reflex (VOR) Angular Stabilization", "signaling-arrows", "slate_blue", "terracotta", {"mode": "full_labyrinth", "pointer": (24, 34, 48, 22)}, ("vor", "hit")),
            ("vestibular_caloric_reflex_test", "Caloric Thermal Convection Horizontal Canal Test", "labware-assays", "muted_ochre", "slate_blue", {"mode": "full_labyrinth", "pointer": (18, 78, 36, 78)}, ("caloric test", "cows")),
            ("vestibular_otolith_macula_detail", "Otolith Macula: Hair Cells, Gel & CaCO3 Otoconia", "animals-anatomy", "slate_blue", "muted_ochre", {"mode": "otolith_macula", "tilt": 5.0}, ("otoconia", "macula")),
            ("vestibular_otolith_forward_accel", "Otolith Forward Linear Acceleration Shear", "signaling-arrows", "sage_teal", "terracotta", {"mode": "otolith_macula", "tilt": 8.0}, ("linear acceleration", "shear")),
            ("vestibular_otolith_head_tilt_gravity", "Otolith Static Gravitational Pitch Tilt", "signaling-arrows", "dusty_plum", "muted_ochre", {"mode": "otolith_macula", "tilt": -7.0}, ("gravity", "tilt")),
            ("vestibular_otolith_upright_rest", "Otolith Macula Neutral Upright Equilibrium", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "otolith_macula", "tilt": 0.0}, ("equilibrium", "upright")),
            ("vestibular_otoconia_degeneration", "Age-Related Otoconia Demineralization & Shedding", "clinical-medical", "lab_graphite", "muted_ochre", {"mode": "otolith_macula", "tilt": 3.0, "focus_xy": (56, 40), "focus_r": 9}, ("otoconia", "osteoporosis")),
            ("vestibular_vemp_saccular_test", "Vestibular Evoked Myogenic Potential (cVEMP/oVEMP)", "labware-assays", "sage_teal", "dusty_plum", {"mode": "otolith_macula", "tilt": 4.0, "focus_xy": (64, 86), "focus_r": 10}, ("vemp", "otolith")),
            ("vestibular_bilateral_vestibulopathy", "Bilateral Vestibulopathy Oscillopsia", "clinical-medical", "lab_graphite", "terracotta", {"mode": "dehiscence", "badge_xy": (62, 62)}, ("oscillopsia", "ataxia")),
            ("vestibular_endolymph_inertia", "Endolymph Inertial Lag During Head Rotation", "signaling-arrows", "terracotta", "sage_teal", {"mode": "full_labyrinth", "pointer": (68, 22, 46, 26)}, ("endolymph", "angular")),
            ("vestibular_labyrinthitis_infect", "Acute Labyrinthitis Hearing & Balance Loss", "viruses-microbes", "terracotta", "muted_ochre", {"mode": "full_labyrinth", "badge_xy": (62, 62)}, ("labyrinthitis", "viral")),
        ],
    ))

    # 31. Olfactory Mucosa, Cribriform Plate & Bulb (24 icons)
    items.extend(_expand_group(
        "r31_olfactory_epithelium_bulb", "Olfactory Mucosa & Bulb", "animals-anatomy",
        ("olfaction", "olfactory bulb", "cribriform plate", "smell"), ("UBERON:0001997", "UBERON:0002264"),
        [
            ("olfactory_complete_mucosa_bulb", "Olfactory Epithelium, Cribriform Plate & Glomeruli", "animals-anatomy", "slate_blue", "terracotta", {"mode": "normal_olfaction"}, ("olfaction", "glomeruli")),
            ("olfactory_sensory_neuron_bipolar", "Bipolar Olfactory Sensory Neuron (OSN)", "cells-immune", "sage_teal", "terracotta", {"mode": "normal_olfaction", "focus_xy": (64, 78), "focus_r": 10}, ("osn", "bipolar")),
            ("olfactory_cilia_gpcr_receptors", "Olfactory Cilia Odorant GPCR (OR) Binding", "receptors-membranes", "dusty_plum", "terracotta", {"mode": "normal_olfaction", "focus_xy": (64, 100), "focus_r": 9}, ("odorant receptor", "golf")),
            ("olfactory_cribriform_ethmoid", "Ethmoid Cribriform Plate CN I Foramina", "animals-anatomy", "muted_ochre", "slate_blue", {"mode": "normal_olfaction", "focus_xy": (64, 52), "focus_r": 11}, ("cribriform plate", "cn i")),
            ("olfactory_bulb_glomerulus_synapse", "Olfactory Bulb Glomerulus OSN-to-Mitral Synapse", "animals-anatomy", "slate_blue", "muted_ochre", {"mode": "normal_olfaction", "focus_xy": (64, 34), "focus_r": 10}, ("glomerulus", "mitral cell")),
            ("olfactory_mitral_tufted_projection", "Mitral & Tufted Projection Neurons to Piriform Cortex", "cells-immune", "dusty_plum", "sage_teal", {"mode": "normal_olfaction", "focus_xy": (36, 22), "focus_r": 8}, ("mitral cell", "piriform")),
            ("olfactory_sustentacular_support", "Sustentacular Supporting Epithelial Cells (ACE2+)", "cells-immune", "sage_teal", "muted_ochre", {"mode": "normal_olfaction", "focus_xy": (50, 76), "focus_r": 9}, ("sustentacular", "support")),
            ("olfactory_basal_stem_neurogenesis", "Horizontal & Globose Basal Stem Cell Neurogenesis", "cells-immune", "sage_teal", "slate_blue", {"mode": "normal_olfaction", "focus_xy": (80, 66), "focus_r": 8}, ("neurogenesis", "basal cell")),
            ("olfactory_bowmans_gland_mucus", "Bowman's Gland Serous Olfactory Mucus Layer", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "normal_olfaction", "focus_xy": (36, 98), "focus_r": 9}, ("bowmans gland", "mucus")),
            ("olfactory_combinatorial_odor_code", "Combinatorial Glomerular Odorant Coding Map", "signaling-arrows", "terracotta", "sage_teal", {"mode": "normal_olfaction", "pointer": (36, 94, 36, 42)}, ("combinatorial", "coding")),
            ("olfactory_camp_cng_transduction", "G_olf / Adenylyl Cyclase III / cAMP Signal Cascade", "receptors-membranes", "dusty_plum", "muted_ochre", {"mode": "normal_olfaction", "pointer": (64, 98, 64, 80)}, ("golf", "adcy3", "camp")),
            ("olfactory_anosmia_viral_injury", "Post-Viral Anosmia Sustentacular Epithelial Injury", "viruses-microbes", "terracotta", "dusty_plum", {"mode": "anosmia"}, ("anosmia", "post-viral")),
            ("olfactory_parosmia_rewiring", "Post-Viral Parosmia Aberrant Glomerular Rewiring", "clinical-medical", "dusty_plum", "terracotta", {"mode": "anosmia", "focus_xy": (64, 34), "focus_r": 11}, ("parosmia", "regeneration")),
            ("olfactory_shearing_trauma_anosmia", "Head Trauma Cribriform Axonal Shearing Anosmia", "clinical-medical", "terracotta", "lab_graphite", {"mode": "anosmia", "focus_xy": (64, 52), "focus_r": 12}, ("trauma", "axonal shear")),
            ("olfactory_kallmann_bulb_aplasia", "Kallmann Syndrome Olfactory Bulb Hypoplasia", "clinical-medical", "lab_graphite", "dusty_plum", {"mode": "anosmia", "focus_xy": (36, 34), "focus_r": 10}, ("kallmann", "gnrh")),
            ("olfactory_parkinson_early_hyposmia", "Prodromal Parkinson's Alpha-Synuclein Bulb Hyposmia", "clinical-medical", "lab_graphite", "terracotta", {"mode": "normal_olfaction", "badge_xy": (92, 34)}, ("hyposmia", "braak stage 1")),
            ("olfactory_intranasal_cns_delivery", "Nose-to-Brain Direct Olfactory Drug Delivery", "clinical-medical", "sage_teal", "terracotta", {"mode": "normal_olfaction", "pointer": (92, 98, 92, 42)}, ("intranasal", "bbb bypass")),
            ("olfactory_ensheathing_cells_oec", "Olfactory Ensheathing Glia (OEC) Axon Guidance", "cells-immune", "sage_teal", "dusty_plum", {"mode": "normal_olfaction", "focus_xy": (36, 56), "focus_r": 8}, ("oec", "glia")),
            ("olfactory_periglomerular_inhibition", "Periglomerular Interneuron Lateral Contrast", "signaling-arrows", "slate_blue", "terracotta", {"mode": "normal_olfaction", "pointer": (44, 34, 56, 34)}, ("periglomerular", "gaba")),
            ("olfactory_esthesioneuroblastoma", "Olfactory Neuroblastoma (Cribriform Roof Mass)", "clinical-medical", "terracotta", "dusty_plum", {"mode": "anosmia", "badge_xy": (64, 52)}, ("neuroblastoma", "ent oncology")),
            ("olfactory_vomeronasal_pheromone", "Accessory Olfactory / Vomeronasal Chemosensation", "animals-anatomy", "muted_ochre", "sage_teal", {"mode": "normal_olfaction", "badge_xy": (36, 78)}, ("pheromone", "vno")),
            ("olfactory_allergic_rhinitis_edema", "Allergic Rhinitis Conductive Hyposmia Edema", "clinical-medical", "muted_ochre", "terracotta", {"mode": "anosmia", "focus_xy": (64, 98), "focus_r": 10}, ("allergic rhinitis", "hyposmia")),
            ("olfactory_rehabilitation_plasticity", "Olfactory Rehabilitation Neuroplasticity Recovery", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "normal_olfaction", "pointer": (64, 72, 64, 42)}, ("olfactory rehab", "plasticity")),
            ("olfactory_csf_rhinorrhea_leak", "Cribriform Plate Defect CSF Rhinorrhea Leak", "clinical-medical", "slate_blue", "terracotta", {"mode": "anosmia", "pointer": (64, 36, 64, 62)}, ("csf leak", "skull base")),
        ],
    ))

    # 32. Lingual Papillae & Taste Buds (24 icons)
    items.extend(_expand_group(
        "r32_taste_bud_papillae", "Gustatory System & Taste Buds", "animals-anatomy",
        ("taste bud", "gustation", "tongue", "papillae"), ("UBERON:0001727", "GO:0050909"),
        [
            ("taste_bud_complete_architecture", "Onion-Shaped Lingual Taste Bud Cross-Section", "animals-anatomy", "slate_blue", "terracotta", {"modality": "sweet"}, ("taste bud", "microvilli")),
            ("taste_sweet_t1r2_t1r3_gpcr", "Sweet Taste Transduction (T1R2/T1R3 Heterodimer)", "receptors-membranes", "terracotta", "muted_ochre", {"modality": "sweet", "focus_xy": (64, 24), "focus_r": 10}, ("sweet", "t1r2", "t1r3")),
            ("taste_umami_t1r1_t1r3_glutamate", "Umami Amino Acid Transduction (T1R1/T1R3)", "receptors-membranes", "muted_ochre", "terracotta", {"modality": "umami", "focus_xy": (64, 30), "focus_r": 9}, ("umami", "glutamate")),
            ("taste_bitter_t2r_defensive", "Bitter Taste Receptor Family (TAS2R) Avoidance", "receptors-membranes", "dusty_plum", "sage_teal", {"modality": "bitter"}, ("bitter", "tas2r")),
            ("taste_salty_enac_sodium", "Salty Taste Epithelial Sodium Channel (ENaC)", "receptors-membranes", "slate_blue", "sage_teal", {"modality": "salty"}, ("salty", "enac", "sodium")),
            ("taste_sour_otop1_proton", "Sour Taste OTOP1 Proton Channel Transduction", "receptors-membranes", "sage_teal", "muted_ochre", {"modality": "sour"}, ("sour", "otop1", "acid")),
            ("taste_type_i_glial_support", "Type I Glial-Like Supporting Taste Cells", "cells-immune", "slate_blue", "lab_graphite", {"modality": "sweet", "focus_xy": (50, 68), "focus_r": 9}, ("type i", "ntpda")),
            ("taste_type_ii_gpcr_atp", "Type II GPCR Receptor Cells & CALHM1 ATP Release", "cells-immune", "terracotta", "sage_teal", {"modality": "bitter", "focus_xy": (60, 72), "focus_r": 9}, ("type ii", "calhm1", "atp")),
            ("taste_type_iii_presynaptic", "Type III Presynaptic Sour/Serotonin Taste Cells", "cells-immune", "sage_teal", "terracotta", {"modality": "sour", "focus_xy": (68, 72), "focus_r": 9}, ("type iii", "serotonin")),
            ("taste_type_iv_basal_stem", "Type IV Basal Stem Cells (10-Day Turnover)", "cells-immune", "muted_ochre", "slate_blue", {"modality": "sweet", "focus_xy": (64, 88), "focus_r": 9}, ("type iv", "stem cell")),
            ("taste_pore_apical_microvilli", "Apical Taste Pore & Chemosensory Microvilli", "organelles", "dusty_plum", "terracotta", {"modality": "umami", "focus_xy": (64, 32), "focus_r": 8}, ("taste pore", "microvilli")),
            ("taste_cn7_chorda_tympani", "Anterior Tongue Gustatory Afferent (CN VII Chorda Tympani)", "animals-anatomy", "slate_blue", "terracotta", {"modality": "salty", "focus_xy": (64, 102), "focus_r": 10}, ("chorda tympani", "cn vii")),
            ("taste_cn9_glossopharyngeal", "Posterior Circumvallate Afferent (CN IX)", "animals-anatomy", "dusty_plum", "terracotta", {"modality": "bitter", "focus_xy": (46, 104), "focus_r": 9}, ("cn ix", "circumvallate")),
            ("taste_fungiform_papilla", "Anterior Fungiform Papilla Taste Bud", "animals-anatomy", "terracotta", "slate_blue", {"modality": "sweet", "badge_xy": (34, 48)}, ("fungiform", "anterior")),
            ("taste_circumvallate_trench", "Circumvallate Papilla & von Ebner Gland Trench", "animals-anatomy", "sage_teal", "slate_blue", {"modality": "bitter", "badge_xy": (94, 48)}, ("circumvallate", "von ebner")),
            ("taste_foliate_papilla_lateral", "Lateral Tongue Foliate Papilla Taste Buds", "animals-anatomy", "muted_ochre", "dusty_plum", {"modality": "sour", "badge_xy": (34, 72)}, ("foliate", "lateral")),
            ("taste_gustducin_plcbeta2", "Alpha-Gustducin / PLCbeta2 / TRPM5 Signaling", "signaling-arrows", "terracotta", "muted_ochre", {"modality": "sweet", "pointer": (64, 36, 64, 68)}, ("gustducin", "trpm5")),
            ("taste_ageusia_chemo_radiation", "Chemotherapy/Radiation Ageusia Stem Cell Loss", "clinical-medical", "lab_graphite", "terracotta", {"modality": "salty", "focus_xy": (64, 88), "focus_r": 10}, ("ageusia", "dysgeusia")),
            ("taste_zinc_deficiency_hypogeusia", "Zinc-Deficiency Hypogeusia & Gustin Loss", "clinical-medical", "lab_graphite", "muted_ochre", {"modality": "umami", "badge_xy": (64, 34)}, ("zinc", "hypogeusia")),
            ("taste_fat_cd36_gpr120", "Dietary Lipid Chemoreception (CD36/GPR120)", "receptors-membranes", "muted_ochre", "sage_teal", {"modality": "umami", "pointer": (48, 22, 60, 32)}, ("cd36", "fat taste")),
            ("taste_labeled_line_coding", "Gustatory Labeled-Line Neural Encoding", "signaling-arrows", "slate_blue", "sage_teal", {"modality": "sweet", "pointer": (64, 88, 64, 110)}, ("labeled line", "nts")),
            ("taste_glossitis_papilla_atrophy", "Atrophic Glossitis Papillary Flattening", "clinical-medical", "terracotta", "lab_graphite", {"modality": "sour", "focus_xy": (32, 36), "focus_r": 10}, ("glossitis", "b12")),
            ("taste_sweetener_allosteric", "Non-Caloric Sweetener T1R2 Allosteric Binding", "proteins-molecules", "dusty_plum", "muted_ochre", {"modality": "sweet", "badge_xy": (58, 21)}, ("sweetener", "allosteric")),
            ("taste_supertaster_fungiform_density", "TAS2R38 Supertaster High Papilla Density", "cells-immune", "dusty_plum", "terracotta", {"modality": "bitter", "pointer": (64, 16, 64, 30)}, ("tas2r38", "supertaster")),
        ],
    ))

    # 33. Larynx & Vocal Folds (24 icons)
    items.extend(_expand_group(
        "r33_larynx_vocal_folds", "Larynx & Vocal Fold Pathology", "animals-anatomy",
        ("larynx", "vocal folds", "phonation", "ent"), ("UBERON:0001737",),
        [
            ("larynx_abduction_respiration", "Vocal Fold Abduction (Quiet Inspiration)", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "abduction"}, ("abduction", "pca muscle")),
            ("larynx_adduction_phonation", "Vocal Fold Adduction (Phonation Vibration)", "animals-anatomy", "sage_teal", "terracotta", {"mode": "adduction"}, ("adduction", "phonation")),
            ("larynx_epiglottis_airway_protect", "Epiglottis & Supraglottic Airway Protection", "animals-anatomy", "dusty_plum", "slate_blue", {"mode": "abduction", "focus_xy": (64, 28), "focus_r": 10}, ("epiglottis", "swallowing")),
            ("larynx_arytenoid_cartilages", "Paired Arytenoid Cartilages & Vocal Processes", "animals-anatomy", "muted_ochre", "slate_blue", {"mode": "abduction", "focus_xy": (50, 92), "focus_r": 9}, ("arytenoid", "cricoarytenoid")),
            ("larynx_false_vestibular_folds", "Vestibular (False) Vocal Folds & Ventricle", "animals-anatomy", "slate_blue", "dusty_plum", {"mode": "abduction", "focus_xy": (34, 64), "focus_r": 10}, ("false folds", "ventricular")),
            ("larynx_reinkes_space_mucosa", "True Vocal Fold Lamina Propria (Reinke's Space)", "animals-anatomy", "sage_teal", "muted_ochre", {"mode": "adduction", "focus_xy": (52, 60), "focus_r": 9}, ("reinkes space", "mucosal wave")),
            ("larynx_vocal_fold_nodules", "Bilateral Vocal Fold 'Kissing' Nodules", "clinical-medical", "terracotta", "slate_blue", {"mode": "nodules"}, ("vocal nodules", "phonotrauma")),
            ("larynx_vocal_fold_polyp", "Unilateral Hemorrhagic Vocal Fold Polyp", "clinical-medical", "terracotta", "dusty_plum", {"mode": "polyp"}, ("vocal polyp", "dysphonia")),
            ("larynx_reinkes_edema_smoker", "Reinke's Edema Diffuse Polypoid Corditis", "clinical-medical", "muted_ochre", "terracotta", {"mode": "reinke_edema"}, ("reinkes edema", "smoking")),
            ("larynx_unilateral_rln_paralysis", "Unilateral Vocal Fold Paralysis (RLN Injury)", "clinical-medical", "dusty_plum", "terracotta", {"mode": "paralysis_left"}, ("rln paralysis", "hoarseness")),
            ("larynx_bilateral_abductor_palsy", "Bilateral Vocal Fold Immobility Airway Stridor", "clinical-medical", "terracotta", "lab_graphite", {"mode": "adduction", "focus_xy": (64, 62), "focus_r": 10}, ("stridor", "bilateral palsy")),
            ("larynx_laryngospasm_closure", "Acute Reflex Laryngospasm Glottic Closure", "clinical-medical", "terracotta", "muted_ochre", {"mode": "adduction", "pointer": (38, 62, 58, 62)}, ("laryngospasm", "airway")),
            ("larynx_endotracheal_intubation", "Direct Laryngoscopy Glottic Intubation Target", "clinical-medical", "slate_blue", "terracotta", {"mode": "abduction", "focus_xy": (64, 66), "focus_r": 11}, ("intubation", "cormack-lehane")),
            ("larynx_glottic_squamous_carcinoma", "Glottic Squamous Cell Carcinoma Leukoplakia", "clinical-medical", "dusty_plum", "terracotta", {"mode": "polyp", "focus_xy": (60, 60), "focus_r": 10}, ("laryngeal cancer", "glottic")),
            ("larynx_recurrent_papillomatosis", "Recurrent Respiratory Papillomatosis (HPV 6/11)", "viruses-microbes", "dusty_plum", "sage_teal", {"mode": "nodules", "badge_xy": (64, 44)}, ("rrp", "hpv")),
            ("larynx_lpr_posterior_erythema", "Laryngopharyngeal Reflux Posterior Commissure Edema", "clinical-medical", "terracotta", "sage_teal", {"mode": "abduction", "focus_xy": (64, 92), "focus_r": 10}, ("lpr", "reflux")),
            ("larynx_cricothyroid_pitch_tension", "Cricothyroid Muscle Vocal Fold Pitch Tension", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "adduction", "pointer": (64, 36, 64, 86)}, ("pitch", "cricothyroid")),
            ("larynx_pca_sole_abductor", "Posterior Cricoarytenoid Sole Glottic Abductor", "signaling-arrows", "slate_blue", "muted_ochre", {"mode": "abduction", "pointer": (64, 72, 48, 72)}, ("pca", "abductor")),
            ("larynx_vocal_fold_injection", "Injection Laryngoplasty Medialization Augmentation", "clinical-medical", "sage_teal", "terracotta", {"mode": "paralysis_left", "focus_xy": (56, 66), "focus_r": 9}, ("medialization", "thyroplasty")),
            ("larynx_presbylaryngis_bowing", "Presbylaryngis Age-Related Vocal Fold Atrophy", "clinical-medical", "lab_graphite", "slate_blue", {"mode": "abduction", "badge_xy": (52, 64)}, ("presbylaryngis", "bowing")),
            ("larynx_acute_laryngitis_edema", "Acute Viral Laryngitis True Fold Erythema", "viruses-microbes", "terracotta", "muted_ochre", {"mode": "reinke_edema", "badge_xy": (64, 62)}, ("laryngitis", "aphonia")),
            ("larynx_contact_granuloma", "Post-Intubation Posterior Arytenoid Contact Granuloma", "clinical-medical", "muted_ochre", "terracotta", {"mode": "abduction", "badge_xy": (78, 86)}, ("granuloma", "arytenoid")),
            ("larynx_spasmodic_dysphonia", "Adductor Spasmodic Dysphonia Focal Dystonia", "clinical-medical", "dusty_plum", "muted_ochre", {"mode": "adduction", "badge_xy": (64, 58)}, ("dystonia", "dysphonia")),
            ("larynx_stroboscopy_mucosal_wave", "Videostroboscopy Glottic Mucosal Wave Assessment", "labware-assays", "slate_blue", "sage_teal", {"mode": "adduction", "pointer": (44, 62, 84, 62)}, ("stroboscopy", "laryngology")),
        ],
    ))

    # 34. Paranasal Sinuses & Nasal Cavity (22 icons)
    items.extend(_expand_group(
        "r34_paranasal_sinuses_nasal", "Paranasal Sinuses & Rhinology", "animals-anatomy",
        ("sinuses", "nasal cavity", "rhinology", "ent"), ("UBERON:0001825",),
        [
            ("sinuses_normal_coronal_anatomy", "Normal Coronal Paranasal Sinuses & Nasal Cavity", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "normal_sinuses"}, ("sinuses", "turbinates")),
            ("sinuses_frontal_pair", "Paired Frontal Paranasal Sinuses", "animals-anatomy", "sage_teal", "slate_blue", {"mode": "normal_sinuses", "focus_xy": (64, 32), "focus_r": 12}, ("frontal sinus", "pneumatization")),
            ("sinuses_ethmoid_air_cells", "Ethmoid Labyrinth Anterior & Posterior Air Cells", "animals-anatomy", "dusty_plum", "slate_blue", {"mode": "normal_sinuses", "focus_xy": (64, 54), "focus_r": 12}, ("ethmoid", "air cells")),
            ("sinuses_maxillary_antrum", "Maxillary Sinus Antrum & Ostiomeatal Complex", "animals-anatomy", "slate_blue", "muted_ochre", {"mode": "normal_sinuses", "focus_xy": (36, 78), "focus_r": 12}, ("maxillary sinus", "omc")),
            ("sinuses_turbinates_warming", "Superior, Middle & Inferior Nasal Turbinates", "animals-anatomy", "sage_teal", "terracotta", {"mode": "normal_sinuses", "focus_xy": (64, 80), "focus_r": 11}, ("turbinates", "humidification")),
            ("sinuses_acute_maxillary_sinusitis", "Acute Maxillary Rhinosinusitis Air-Fluid Level", "clinical-medical", "slate_blue", "terracotta", {"mode": "sinusitis_fluid"}, ("sinusitis", "air-fluid")),
            ("sinuses_bacterial_rhinosinusitis", "Acute Bacterial Rhinosinusitis Purulent Empyema", "viruses-microbes", "terracotta", "muted_ochre", {"mode": "sinusitis_fluid", "focus_xy": (92, 78), "focus_r": 11}, ("abrs", "strep pneumoniae")),
            ("sinuses_chronic_crswnp_polyps", "Chronic Rhinosinusitis with Nasal Polyps (CRSwNP)", "clinical-medical", "dusty_plum", "terracotta", {"mode": "nasal_polyps"}, ("nasal polyps", "type 2")),
            ("sinuses_eosinophilic_il4_il13", "Type-2 Eosinophilic Nasal Polyposis (IL-4/IL-13)", "cells-immune", "terracotta", "dusty_plum", {"mode": "nasal_polyps", "focus_xy": (68, 74), "focus_r": 10}, ("eosinophil", "il-4", "il-13")),
            ("sinuses_deviated_nasal_septum", "Deviated Nasal Septum Airflow Obstruction", "clinical-medical", "slate_blue", "terracotta", {"mode": "deviated_septum"}, ("deviated septum", "septoplasty")),
            ("sinuses_fess_maxillary_antrostomy", "Functional Endoscopic Sinus Surgery (FESS) Ostium", "clinical-medical", "sage_teal", "terracotta", {"mode": "fess_ostium"}, ("fess", "antrostomy")),
            ("sinuses_balloon_sinuplasty", "Balloon Sinuplasty Ostial Dilation", "clinical-medical", "slate_blue", "sage_teal", {"mode": "fess_ostium", "focus_xy": (78, 68), "focus_r": 8}, ("sinuplasty", "drainage")),
            ("sinuses_ostiomeatal_obstruction", "Ostiomeatal Complex (OMC) Mucosal Obstruction", "clinical-medical", "muted_ochre", "terracotta", {"mode": "sinusitis_fluid", "badge_xy": (78, 66)}, ("omc", "obstruction")),
            ("sinuses_mucociliary_clearance", "Maxillary Sinus Antigravity Mucociliary Clearance", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "normal_sinuses", "pointer": (92, 86, 80, 68)}, ("mucociliary", "cilia")),
            ("sinuses_kiesselbach_epistaxis", "Anterior Epistaxis Kiesselbach Plexus (Little's Area)", "clinical-medical", "terracotta", "slate_blue", {"mode": "normal_sinuses", "badge_xy": (64, 86)}, ("epistaxis", "kiesselbach")),
            ("sinuses_allergic_turbinate_edema", "Allergic Rhinitis Boggy Inferior Turbinate Hypertrophy", "clinical-medical", "dusty_plum", "sage_teal", {"mode": "normal_sinuses", "focus_xy": (56, 84), "focus_r": 9}, ("allergic rhinitis", "ige")),
            ("sinuses_fungal_ball_mycetoma", "Non-Invasive Maxillary Sinus Fungal Ball", "viruses-microbes", "lab_graphite", "muted_ochre", {"mode": "sinusitis_fluid", "badge_xy": (92, 82)}, ("aspergillus", "fungal")),
            ("sinuses_odontogenic_sinusitis", "Odontogenic Maxillary Sinus Floor Infection", "clinical-medical", "muted_ochre", "terracotta", {"mode": "sinusitis_fluid", "pointer": (92, 104, 92, 88)}, ("odontogenic", "maxillary")),
            ("sinuses_nasopharyngeal_swab_route", "Nasopharyngeal Diagnostic Swab Sampling Path", "labware-assays", "slate_blue", "sage_teal", {"mode": "normal_sinuses", "pointer": (64, 108, 64, 68)}, ("np swab", "pcr")),
            ("sinuses_orbital_cellulitis_lamina", "Ethmoid Sinusitis Orbital Complication (Lamina Papyracea)", "clinical-medical", "terracotta", "dusty_plum", {"mode": "normal_sinuses", "pointer": (74, 54, 94, 54)}, ("orbital cellulitis", "ethmoid")),
            ("sinuses_inverted_papilloma", "Sinonasal Inverted Papilloma Lateral Wall Mass", "clinical-medical", "dusty_plum", "lab_graphite", {"mode": "nasal_polyps", "badge_xy": (74, 72)}, ("inverted papilloma", "sinonasal")),
            ("sinuses_intranasal_corticosteroid", "Topical Intranasal Corticosteroid Spray Distribution", "clinical-medical", "sage_teal", "muted_ochre", {"mode": "nasal_polyps", "pointer": (64, 106, 64, 78)}, ("intranasal steroid", "rhinitis")),
        ],
    ))

    # 35. Tooth Enamel, Dentin & Pulp Histology (22 icons)
    items.extend(_expand_group(
        "r35_tooth_enamel_dentin_pulp", "Dental Histology & Endodontics", "animals-anatomy",
        ("tooth", "enamel", "dentin", "pulp", "dental"), ("UBERON:0001091",),
        [
            ("tooth_normal_molar_sagittal", "Normal Sagittal Molar Tooth Histology", "animals-anatomy", "slate_blue", "terracotta", {"mode": "normal_molar"}, ("enamel", "dentin", "pulp")),
            ("tooth_enamel_hydroxyapatite", "Enamel Hydroxyapatite Prism Crown Layer", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "normal_molar", "focus_xy": (64, 28), "focus_r": 10}, ("enamel", "hydroxyapatite")),
            ("tooth_dentin_odontoblast_tubules", "Tubular Dentin & Odontoblast Processes", "animals-anatomy", "muted_ochre", "slate_blue", {"mode": "normal_molar", "focus_xy": (46, 48), "focus_r": 10}, ("dentin", "odontoblast")),
            ("tooth_pulp_chamber_neurovascular", "Dental Pulp Chamber & Neurovascular Bundle", "animals-anatomy", "terracotta", "slate_blue", {"mode": "normal_molar", "focus_xy": (64, 56), "focus_r": 11}, ("pulp", "trigeminal")),
            ("tooth_cementum_pdl_attachment", "Root Cementum & Periodontal Ligament (PDL)", "animals-anatomy", "sage_teal", "muted_ochre", {"mode": "normal_molar", "focus_xy": (44, 86), "focus_r": 9}, ("cementum", "pdl")),
            ("tooth_gingiva_sulcus_collar", "Gingival Epithelial Attachment & Sulcus", "animals-anatomy", "terracotta", "sage_teal", {"mode": "normal_molar", "focus_xy": (34, 60), "focus_r": 9}, ("gingiva", "periodontium")),
            ("tooth_alveolar_bone_socket", "Alveolar Process Socket & Lamina Dura", "animals-anatomy", "lab_graphite", "slate_blue", {"mode": "normal_molar", "focus_xy": (96, 88), "focus_r": 10}, ("alveolar bone", "socket")),
            ("tooth_apical_foramen_vasculature", "Root Apical Foramen Vascular & Nerve Entry", "animals-anatomy", "dusty_plum", "terracotta", {"mode": "normal_molar", "focus_xy": (52, 102), "focus_r": 8}, ("apical foramen", "root")),
            ("tooth_enamel_caries_incipient", "Incipient Enamel Dental Caries Demineralization", "clinical-medical", "slate_blue", "terracotta", {"mode": "caries_enamel"}, ("caries", "streptococcus mutans")),
            ("tooth_caries_irreversible_pulpitis", "Deep Dentinal Caries & Irreversible Pulpitis", "clinical-medical", "terracotta", "dusty_plum", {"mode": "caries_pulpitis"}, ("pulpitis", "caries")),
            ("tooth_periapical_abscess_lesion", "Periapical Endodontic Abscess Radiolucency", "clinical-medical", "terracotta", "muted_ochre", {"mode": "periapical_abscess"}, ("periapical abscess", "endodontics")),
            ("tooth_root_canal_obturation", "Endodontic Root Canal Therapy & Crown Restoration", "clinical-medical", "sage_teal", "slate_blue", {"mode": "root_canal"}, ("root canal", "gutta-percha")),
            ("tooth_fluoride_remineralization", "Fluorapatite Enamel Remineralization Defense", "proteins-molecules", "sage_teal", "muted_ochre", {"mode": "caries_enamel", "pointer": (64, 16, 64, 24)}, ("fluoride", "remineralization")),
            ("tooth_periodontitis_bone_loss", "Chronic Periodontitis Alveolar Bone Resorption", "clinical-medical", "terracotta", "lab_graphite", {"mode": "normal_molar", "focus_xy": (32, 74), "focus_r": 10}, ("periodontitis", "bone loss")),
            ("tooth_biofilm_plaque_acid", "Cariogenic Dental Biofilm Acidogenic Attack", "viruses-microbes", "dusty_plum", "terracotta", {"mode": "caries_enamel", "badge_xy": (64, 24)}, ("biofilm", "plaque")),
            ("tooth_dentinal_hypersensitivity", "Hydrodynamic Dentinal Tubule Hypersensitivity", "signaling-arrows", "slate_blue", "terracotta", {"mode": "normal_molar", "pointer": (34, 44, 52, 52)}, ("hypersensitivity", "hydrodynamic")),
            ("tooth_amelogenesis_imperfecta", "Amelogenesis Imperfecta Enamel Hypoplasia", "clinical-medical", "muted_ochre", "dusty_plum", {"mode": "caries_enamel", "focus_xy": (48, 28), "focus_r": 9}, ("amelogenesis", "amelx")),
            ("tooth_dental_pulp_stem_cells", "Dental Pulp Mesenchymal Stem Cells (DPSC)", "cells-immune", "sage_teal", "dusty_plum", {"mode": "normal_molar", "badge_xy": (64, 56)}, ("dpsc", "regenerative")),
            ("tooth_pulp_necrosis_nonvital", "Pulpal Necrosis & Periapical Granuloma", "clinical-medical", "lab_graphite", "terracotta", {"mode": "periapical_abscess", "focus_xy": (52, 102), "focus_r": 10}, ("pulp necrosis", "granuloma")),
            ("tooth_cracked_tooth_fracture", "Vertical Crown-Root Fracture Propagation", "clinical-medical", "terracotta", "slate_blue", {"mode": "caries_pulpitis", "pointer": (64, 18, 64, 54)}, ("fracture", "cracked tooth")),
            ("tooth_orthodontic_pdl_remodeling", "Orthodontic Force PDL Osteoclast/Osteoblast Remodeling", "signaling-arrows", "slate_blue", "sage_teal", {"mode": "normal_molar", "pointer": (20, 44, 34, 44)}, ("orthodontics", "remodeling")),
            ("tooth_crown_prosthesis_restore", "Full-Coverage Ceramic Dental Crown Restoration", "clinical-medical", "slate_blue", "muted_ochre", {"mode": "root_canal", "focus_xy": (64, 32), "focus_r": 12}, ("prosthodontics", "crown")),
        ],
    ))

    # 36. Pharynx, Tonsils & Salivary Glands (14 icons)
    items.extend(_expand_group(
        "r36_pharynx_tonsils_salivary", "Pharynx, Tonsils & Salivary Glands", "animals-anatomy",
        ("pharynx", "tonsils", "salivary gland", "ent"), ("UBERON:0001044", "UBERON:0002372"),
        [
            ("salivary_serous_acinus_duct", "Parotid Serous Salivary Acinus & Striated Duct", "animals-anatomy", "slate_blue", "sage_teal", {"mode": "salivary_acinus"}, ("parotid", "amylase", "acinus")),
            ("salivary_submandibular_mixed", "Submandibular Mixed Seromucous Acinus", "animals-anatomy", "dusty_plum", "sage_teal", {"mode": "salivary_acinus", "focus_xy": (48, 64), "focus_r": 16}, ("submandibular", "mucin")),
            ("salivary_striated_duct_ion", "Striated Duct Na+/K+/HCO3- Saliva Modification", "receptors-membranes", "sage_teal", "muted_ochre", {"mode": "salivary_acinus", "focus_xy": (90, 64), "focus_r": 11}, ("striated duct", "hypotonic")),
            ("salivary_sialolithiasis_stone", "Sialolithiasis Salivary Duct Calculus Obstruction", "clinical-medical", "terracotta", "muted_ochre", {"mode": "salivary_acinus", "sialolith": True}, ("sialolithiasis", "whartons duct")),
            ("salivary_sjogren_xerostomia", "Sjogren's Lymphocytic Sialadenitis & Xerostomia", "clinical-medical", "dusty_plum", "terracotta", {"mode": "salivary_acinus", "badge_xy": (34, 48)}, ("sjogren", "xerostomia")),
            ("salivary_mumps_parotitis", "Viral Parotitis Acinar Inflammation", "viruses-microbes", "terracotta", "slate_blue", {"mode": "salivary_acinus", "focus_xy": (48, 64), "focus_r": 22}, ("parotitis", "viral")),
            ("salivary_pleomorphic_adenoma", "Benign Parotid Pleomorphic Adenoma", "clinical-medical", "muted_ochre", "dusty_plum", {"mode": "salivary_acinus", "badge_xy": (64, 46)}, ("pleomorphic adenoma", "parotid")),
            ("pharynx_waldeyer_tonsillar_ring", "Oropharynx & Palatine Tonsils (Waldeyer's Ring)", "animals-anatomy", "slate_blue", "terracotta", {"mode": "normal_pharynx"}, ("tonsils", "waldeyer")),
            ("pharynx_acute_exudative_tonsillitis", "Acute Exudative Tonsillitis (Group A Strep)", "viruses-microbes", "terracotta", "muted_ochre", {"mode": "tonsillitis"}, ("tonsillitis", "gas")),
            ("pharynx_peritonsillar_abscess", "Peritonsillar Abscess (Quinsy) Uvula Deviation", "clinical-medical", "terracotta", "dusty_plum", {"mode": "tonsillitis", "focus_xy": (36, 68), "focus_r": 14}, ("quinsy", "abscess")),
            ("pharynx_osa_airway_narrowing", "Obstructive Sleep Apnea Tonsillar/Palatal Narrowing", "clinical-medical", "slate_blue", "terracotta", {"mode": "tonsillitis", "focus_xy": (64, 66), "focus_r": 12}, ("osa", "sleep apnea")),
            ("pharynx_tonsillar_crypt_antigen", "Tonsillar Crypt M-Cell Mucosal Antigen Sampling", "cells-immune", "sage_teal", "dusty_plum", {"mode": "normal_pharynx", "focus_xy": (92, 68), "focus_r": 11}, ("malt", "crypts")),
            ("pharynx_hpv_oropharyngeal_tonsil", "HPV+ Oropharyngeal Tonsillar Squamous Carcinoma", "viruses-microbes", "dusty_plum", "terracotta", {"mode": "tonsillitis", "badge_xy": (92, 68)}, ("hpv", "oropharyngeal")),
            ("pharynx_soft_palate_uvula_swallow", "Velopharyngeal Closure During Deglutition", "signaling-arrows", "sage_teal", "slate_blue", {"mode": "normal_pharynx", "pointer": (64, 74, 64, 46)}, ("swallowing", "soft palate")),
        ],
    ))

    return items


def build_all_records() -> List[Dict[str, Any]]:
    specs = _catalog_groups_abc() + _catalog_groups_de()
    assert len(specs) == EXPECTED_COUNT, f"Expected {EXPECTED_COUNT} catalog specs, got {len(specs)}"

    records: List[Dict[str, Any]] = []
    for spec in specs:
        p = P[spec["palette"]]
        s = P[spec["sec_palette"]]
        renderer_fn = RENDERERS[spec["renderer"]]
        els = renderer_fn(p, s, spec["cfg"])
        els = _apply_focus_overlay(els, p, s, spec["cfg"])
        comment = f"{spec['id']} | {spec['title']} | {spec['renderer']}"
        svg_text = kit.svg_doc(comment, els)
        _check_icon_strict(spec["id"], svg_text)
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
    return records


def main() -> None:
    records = build_all_records()
    summary = kit.write_v2_shard(7, records, PREFIX, EXPECTED_COUNT, DOMAIN_TITLE)
    summary["archetypes"] = len(RENDERERS)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
