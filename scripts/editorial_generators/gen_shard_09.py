#!/usr/bin/env python3
"""Swarm Agent 09 generator for FigSmith Editorial Flat Scientific (CC0-1.0) icons.

Owns:
  - Batches 97..106 (10 batches x 50 icons = 500 unique icons)
  - ID prefix: fs_ed_neu_
  - Output shard: corpus/editorial_scientific/shards/shard_09.json
  - Domain: Neuroscience Circuits, Optogenetics, Electrophysiology & Neuroimaging
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import svg_kit as sk  # noqa: E402
from svg_kit import (  # noqa: E402
    PALETTES,
    TISSUE_HEXES,
    WHITE_LUMEN,
    circle,
    ellipse,
    fmt,
    line,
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
# Geometry helpers (no SVG transform attributes; all coordinates in [15, 113])
# ---------------------------------------------------------------------------

def _clamp(v: float, lo: float = 15.0, hi: float = 113.0) -> float:
    return max(lo, min(hi, v))


def _rot(x: float, y: float, cx: float, cy: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    dx, dy = x - cx, y - cy
    return (_clamp(cx + dx * ca - dy * sa), _clamp(cy + dx * sa + dy * ca))


def _arrow_head(
    x1: float, y1: float, x2: float, y2: float, size: float = 5.0
) -> List[Tuple[float, float]]:
    ang = math.atan2(y2 - y1, x2 - x1)
    p1 = (x2 - size * math.cos(ang - 0.45), y2 - size * math.sin(ang - 0.45))
    p2 = (x2, y2)
    p3 = (x2 - size * math.cos(ang + 0.45), y2 - size * math.sin(ang + 0.45))
    return [p1, p2, p3]


def _inhib_bar(
    x1: float, y1: float, x2: float, y2: float, half_len: float = 4.2
) -> Tuple[float, float, float, float]:
    ang = math.atan2(y2 - y1, x2 - x1) + math.pi / 2.0
    return (
        x2 - half_len * math.cos(ang),
        y2 - half_len * math.sin(ang),
        x2 + half_len * math.cos(ang),
        y2 + half_len * math.sin(ang),
    )


def _rounded_blob_path(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    lobes: int = 6,
    amp: float = 0.12,
    phase: float = 0.0,
) -> str:
    n = max(12, lobes * 4)
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        mod = 1.0 + amp * math.sin(lobes * t + phase)
        x = _clamp(cx + rx * mod * math.cos(t))
        y = _clamp(cy + ry * mod * math.sin(t))
        pts.append((x, y))
    d_parts = [f"M{fmt(pts[0][0])} {fmt(pts[0][1])}"]
    for i in range(n):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        mx = (p0[0] + p1[0]) * 0.5
        my = (p0[1] + p1[1]) * 0.5
        d_parts.append(f"Q{fmt(p0[0])} {fmt(p0[1])} {fmt(mx)} {fmt(my)}")
    d_parts.append("Z")
    return " ".join(d_parts)


def _wave_pts(
    x0: float,
    x1: float,
    yc: float,
    amp: float,
    cycles: float,
    phase: float = 0.0,
    n: int = 36,
    harm: float = 0.0,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(n + 1):
        u = i / n
        x = x0 + (x1 - x0) * u
        y = yc - amp * math.sin(2.0 * math.pi * cycles * u + phase)
        if harm != 0.0:
            y -= amp * harm * math.sin(6.0 * math.pi * cycles * u + phase * 1.7)
        pts.append((_clamp(x), _clamp(y)))
    return pts


def _pal(palette: str, category: str) -> Dict[str, str]:
    p = dict(PALETTES[palette])
    p["tissue"] = TISSUE_HEXES[0] if category == "animals-anatomy" else p["tint"]
    p["tissue_dark"] = TISSUE_HEXES[1] if category == "animals-anatomy" else p["base"]
    return p


# ---------------------------------------------------------------------------
# 24 Distinct Geometric Archetype Renderers
# ---------------------------------------------------------------------------

# 1. Cortical / Laminar Tissue Columns
def render_cortical_layers(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    n_layers = int(cfg.get("layers", 6))
    highlight = int(cfg.get("highlight", 4))
    cell_style = cfg.get("cell_style", "pyramidal")
    curved = bool(cfg.get("curved", False))
    agranular = bool(cfg.get("agranular", False))
    x0, x1 = 22.0, 106.0
    y0, y1 = 18.0, 110.0

    # Compute layer boundaries (agranular M1 has compressed L4 and expanded L5)
    if n_layers == 6 and agranular:
        weights = [0.85, 1.0, 1.05, 0.55, 1.45, 1.1]
        wsum = sum(weights)
        bounds = [y0]
        for w in weights:
            bounds.append(bounds[-1] + (y1 - y0) * w / wsum)
    else:
        layer_h = (y1 - y0) / n_layers
        bounds = [y0 + i * layer_h for i in range(n_layers + 1)]

    # Outer cortical column frame
    if curved:
        els.append(
            path(
                f"M{fmt(x0)} {fmt(y0+6)} Q64 {fmt(y0-4)} {fmt(x1)} {fmt(y0+6)} "
                f"L{fmt(x1)} {fmt(y1-4)} Q64 {fmt(y1+4)} {fmt(x0)} {fmt(y1-4)} Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
    else:
        els.append(
            rect(x0, y0, x1 - x0, y1 - y0, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour")
        )

    # Highlight band + laminar dividers
    for i in range(n_layers):
        ly0, ly1 = bounds[i], bounds[i + 1]
        if i == highlight:
            els.append(
                rect(
                    x0 + 1.5,
                    ly0 + 0.8,
                    (x1 - x0) - 3.0,
                    (ly1 - ly0) - 1.6,
                    rx=2.0,
                    fill=p["base"],
                    stroke="none",
                )
            )
        if i > 0:
            if curved:
                els.append(
                    path(
                        f"M{fmt(x0+1)} {fmt(ly0+2)} Q64 {fmt(ly0-5)} {fmt(x1-1)} {fmt(ly0+2)}",
                        fill="none",
                        stroke=p["stroke"],
                        sw=0.95,
                        role="detail",
                        dash="3 2.5",
                    )
                )
            else:
                els.append(
                    line(x0 + 2, ly0, x1 - 2, ly0, stroke=p["stroke"], sw=0.95, role="detail", dash="3 2.5")
                )

    # Textbook 6-layer neocortex cytoarchitecture (L1 sparse -> L2/3 small pyr -> L4 granular -> L5 large pyr -> L6 fusiform)
    if n_layers == 6:
        y_l1 = 0.5 * (bounds[0] + bounds[1])
        y_l23 = 0.5 * (bounds[1] + bounds[3])
        y_l4 = 0.5 * (bounds[3] + bounds[4])
        y_l5 = 0.5 * (bounds[4] + bounds[5])
        y_l6 = 0.5 * (bounds[5] + bounds[6])

        # L1 sparse molecular layer: horizontal Cajal-Retzius / tuft fibers
        els.append(
            path(
                f"M{fmt(x0+10)} {fmt(y_l1)} L{fmt(x0+24)} {fmt(y_l1)} "
                f"M{fmt(x1-24)} {fmt(y_l1)} L{fmt(x1-10)} {fmt(y_l1)}",
                fill="none",
                stroke=p["shade"],
                sw=0.95,
                role="detail",
            )
        )
        # L2/3 small pyramidal cells with short apical dendrites to L1
        for sx in (36.0, 92.0):
            els.append(line(sx, y_l23 - 4.0, sx, y_l1 + 2.0, stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(
                polygon(
                    [(sx, y_l23 - 4.2), (sx - 3.6, y_l23 + 3.2), (sx + 3.6, y_l23 + 3.2)],
                    fill=p["shade"],
                    stroke=p["stroke"],
                    sw=1.0,
                    role="detail",
                )
            )
        # L4 granular stellate input layer (dense unless agranular M1)
        l4_xs = (64.0,) if agranular else (38.0, 55.0, 73.0, 90.0)
        for gx in l4_xs:
            els.append(circle(gx, y_l4, 2.7, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        # L5 large pyramidal cells (giant Betz in agranular M1) with apical dendrites reaching L1 + tufts
        pyr_r = 6.2 if agranular else 5.2
        for px in (48.0, 80.0):
            els.append(
                path(
                    f"M{fmt(px)} {fmt(y_l5 - pyr_r)} L{fmt(px)} {fmt(y_l1 + 1.5)} "
                    f"M{fmt(px)} {fmt(y_l1 + 5.5)} L{fmt(px - 6.0)} {fmt(y_l1 - 1.0)} "
                    f"M{fmt(px)} {fmt(y_l1 + 5.5)} L{fmt(px + 6.0)} {fmt(y_l1 - 1.0)}",
                    fill="none",
                    stroke=p["stroke"],
                    sw=1.1,
                    role="detail",
                )
            )
            els.append(
                polygon(
                    [(px, y_l5 - pyr_r - 1.0), (px - pyr_r, y_l5 + pyr_r * 0.8), (px + pyr_r, y_l5 + pyr_r * 0.8)],
                    fill=p["shade"],
                    stroke=p["stroke"],
                    sw=1.2,
                    role="contour",
                )
            )
        # L6 corticothalamic fusiform/multiform cells with descending axons
        for fx in (38.0, 64.0, 90.0):
            els.append(ellipse(fx, y_l6 - 1.0, 2.8, 4.4, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Non-6-layer laminar tissues (cerebellar folium, 3-layer allocortex, CA1 strata, tectum, meninges)
        cols = [38.0, 64.0, 90.0] if cfg.get("density", 3) == 3 else [44.0, 84.0]
        cy = 0.5 * (bounds[highlight] + bounds[highlight + 1])
        for cx in cols:
            if cell_style == "pyramidal":
                els.append(
                    path(
                        f"M{fmt(cx)} {fmt(cy - 5)} L{fmt(cx)} {fmt(y0 + 6)} "
                        f"M{fmt(cx)} {fmt(y0 + 10)} L{fmt(cx - 5)} {fmt(y0 + 5)} "
                        f"M{fmt(cx)} {fmt(y0 + 10)} L{fmt(cx + 5)} {fmt(y0 + 5)}",
                        fill="none",
                        stroke=p["stroke"],
                        sw=1.05,
                        role="detail",
                    )
                )
                els.append(
                    polygon(
                        [(cx, cy - 6.5), (cx - 5.5, cy + 4.5), (cx + 5.5, cy + 4.5)],
                        fill=p["shade"],
                        stroke=p["stroke"],
                        sw=1.2,
                        role="contour",
                    )
                )
            elif cell_style == "purkinje":
                els.append(ellipse(cx, cy, 5.2, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
                els.append(
                    path(
                        f"M{fmt(cx)} {fmt(cy-6.5)} L{fmt(cx)} {fmt(y0+16)} "
                        f"M{fmt(cx)} {fmt(cy-14)} L{fmt(cx-8)} {fmt(y0+10)} "
                        f"M{fmt(cx)} {fmt(cy-14)} L{fmt(cx+8)} {fmt(y0+10)}",
                        fill="none",
                        stroke=p["stroke"],
                        sw=1.05,
                        role="detail",
                    )
                )
            elif cell_style == "granule":
                for dy in (-3.0, 3.0):
                    els.append(
                        circle(cx + (dy * 0.8), cy + dy, 3.4, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail")
                    )
            else:  # stellate / interneuron
                els.append(circle(cx, cy, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
                for ang in (30, 150, 210, 330):
                    px, py = _rot(cx + 9.0, cy, cx, cy, ang)
                    els.append(line(cx, cy, px, py, stroke=p["stroke"], sw=0.95, role="detail"))

    # Optional subcortical white matter fiber tract at bottom
    if cfg.get("fiber_tract", True):
        els.append(
            line(x0 + 8, y1 - 3.5, x1 - 8, y1 - 3.5, stroke=p["shade"], sw=1.2, role="detail")
        )
    return els


# 2. Sagittal / Coronal Brain Anatomy with Highlighted Region
def render_brain_region(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    view = cfg.get("view", "sagittal")
    region = cfg.get("region", "hippocampus")
    extra_arrow = bool(cfg.get("arrow", False))

    if view == "sagittal":
        # Classic editorial sagittal brain silhouette
        els.append(
            path(
                "M26 70 C20 52 28 30 48 22 C66 15 90 19 102 35 C112 49 111 71 98 81 "
                "C92 86 84 86 78 83 C74 88 68 91 61 90 C54 89 48 85 45 79 C36 80 29 76 26 70 Z",
                fill=p["tissue"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # Cerebellum & brainstem
        els.append(
            path(
                "M74 84 C84 82 97 85 99 95 C100 103 90 108 80 105 C74 103 71 96 74 84 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.25,
                role="contour",
            )
        )
        els.append(
            path(
                "M61 86 L69 86 L67 111 L57 111 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.25,
                role="contour",
            )
        )
        # Sulcal folds (individual clean editorial strokes)
        els.append(path("M45 27 C49 36 47 45 40 50", fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(path("M68 21 C66 31 70 40 78 44", fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(path("M91 31 C86 40 87 49 94 55", fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(path("M35 62 C42 66 50 67 57 64", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    elif view == "coronal":
        # Bilateral coronal brain section
        els.append(
            path(
                "M64 22 C44 20 24 34 22 58 C20 78 30 96 48 100 C56 102 61 96 64 90 "
                "C67 96 72 102 80 100 C98 96 108 78 106 58 C104 34 84 20 64 22 Z",
                fill=p["tissue"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # Midline fissure, cortical sulci & lateral ventricles
        els.append(line(64, 22, 64, 48, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path("M28 52 C34 50 38 54 38 60", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        els.append(path("M100 52 C94 50 90 54 90 60", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        els.append(path("M40 30 C44 36 48 38 52 36", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        els.append(path("M88 30 C84 36 80 38 76 36", fill="none", stroke=p["shade"], sw=0.95, role="detail"))
        els.append(
            path(
                "M54 50 C58 46 62 50 61 58 C60 63 55 62 54 57 Z",
                fill=WHITE_LUMEN,
                stroke=p["stroke"],
                sw=1.0,
                role="detail",
                data_role="lumen",
            )
        )
        els.append(
            path(
                "M74 50 C70 46 66 50 67 58 C68 63 73 62 74 57 Z",
                fill=WHITE_LUMEN,
                stroke=p["stroke"],
                sw=1.0,
                role="detail",
                data_role="lumen",
            )
        )
    else:  # brainstem_focus
        els.append(
            path(
                "M44 20 C54 17 74 17 84 20 L80 42 C86 50 86 64 78 72 L74 110 L54 110 L50 72 C42 64 42 50 48 42 Z",
                fill=p["tissue"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(line(64, 22, 64, 108, stroke=p["shade"], sw=0.95, role="detail", dash="3 2.5"))

    # Highlight specific anatomical region
    if region == "hippocampus":
        els.append(
            path(
                "M50 62 C52 50 67 47 75 54 C81 60 77 71 67 71 C61 71 58 65 62 61",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
    elif region == "amygdala":
        els.append(ellipse(55, 68, 7.5, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(53, 68, 2.2, fill=p["tint"], stroke="none"))
    elif region == "thalamus":
        els.append(ellipse(65, 56, 12.0, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(65, 49, 65, 63, stroke=p["stroke"], sw=1.0, role="detail"))
    elif region == "hypothalamus":
        els.append(
            polygon([(54, 62), (66, 62), (62, 74), (54, 70)], fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour")
        )
        els.append(circle(58, 79, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    elif region == "corpus_callosum":
        els.append(
            path(
                "M41 54 C48 40 76 39 87 52 C84 56 76 52 64 51 C52 51 45 57 41 54 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
    elif region == "ventricles":
        els.append(
            path(
                "M45 58 C51 42 74 42 82 56 C76 58 70 54 64 58 L64 72 C58 70 52 64 45 58 Z",
                fill=WHITE_LUMEN,
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
                data_role="lumen",
            )
        )
    elif region == "choroid_plexus":
        els.append(
            path(
                "M46 58 Q52 49 58 56 Q64 48 70 56 Q76 49 82 58",
                fill="none",
                stroke=p["shade"],
                sw=1.5,
                role="contour",
            )
        )
        for cx in (50, 58, 66, 74):
            els.append(circle(cx, 54, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif region == "basal_ganglia":
        els.append(ellipse(44, 64, 9.5, 13.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(84, 64, 9.5, 13.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(48, 66, 4.2, 7.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(80, 66, 4.2, 7.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif region == "cerebellum":
        els.append(
            path(
                "M74 84 C84 82 97 85 99 95 C100 103 90 108 80 105 C74 103 71 96 74 84 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        for y_f in (89, 94, 99):
            els.append(line(76, y_f, 96, y_f, stroke=p["stroke"], sw=0.95, role="detail"))
    elif region == "prefrontal":
        els.append(
            path(
                "M26 70 C20 52 28 30 48 22 L51 54 L36 74 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
    elif region == "occipital":
        els.append(
            path(
                "M94 28 C108 40 111 66 98 81 L83 68 L85 40 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
    elif region == "brainstem_nuclei":
        for ny, rx in ((34, 6.5), (56, 8.0), (82, 5.5)):
            els.append(ellipse(56, ny, rx, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
            els.append(ellipse(72, ny, rx, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    else:  # temporal / default lobe highlight
        els.append(ellipse(62, 68, 16.0, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))

    if extra_arrow:
        els.append(path("M42 44 Q64 30 86 44", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon(_arrow_head(78, 39, 87, 45, 5.5), fill=p["stroke"], stroke="none"))
    return els


# 3. Neural Circuit Loop / Pathway Topology
def render_circuit_loop(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    layout = cfg.get("layout", "trisynaptic")
    inhib_edges = set(cfg.get("inhib", []))

    if layout == "trisynaptic":
        # Interlocking hippocampal formation: Cornu Ammonis (CA3-CA1) C-arch + Dentate Gyrus (DG) blade
        focus = cfg.get("focus")
        els.append(
            path(
                "M36 74 C22 46 42 20 74 22 C102 24 112 52 102 78 C95 96 74 106 54 102",
                fill="none",
                stroke=p["tint"],
                sw=1.6,
                role="detail",
            )
        )
        # Dentate Gyrus V/C-shaped granule blade cradling CA3 hilus
        els.append(
            path(
                "M56 54 C42 56 36 68 44 78 C52 86 68 84 74 74",
                fill="none",
                stroke=p["base"],
                sw=1.55,
                role="contour",
            )
        )
        # Nodes: 0=EC (bottom-left), 1=DG (inner blade), 2=CA3 (upper-left arch), 3=CA1 (upper-right arch)
        nodes = [(34, 96, 9.5), (56, 70, 9.0), (48, 34, 9.5), (92, 46, 9.5)]
        # Directional trisynaptic loop: EC -> DG (perforant), DG -> CA3 (mossy), CA3 -> CA1 (Schaffer), CA1 -> EC (return)
        edges = [(0, 1), (1, 2), (2, 3), (3, 0)]
        focus_idx = 1 if focus == "mossy" else (2 if focus == "schaffer" else -1)
    elif layout == "basal_ganglia":
        # 0=Cortex -> 1=Striatum -> 2=GPe/STN -> 3=GPi/SNr -> 4=Thalamus -> 0=Cortex, plus 1->3 direct pathway
        nodes = [(64, 26, 10), (32, 52, 10), (50, 92, 9), (82, 92, 9), (96, 52, 10)]
        edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0), (1, 3)]
        focus_idx = -1
    elif layout == "feedforward":
        nodes = [(26, 64, 9), (64, 34, 9), (64, 94, 9), (102, 64, 9)]
        edges = [(0, 1), (0, 2), (1, 3), (2, 3), (1, 2)]
        focus_idx = -1
    elif layout == "recurrent":
        nodes = [(64, 26, 10), (30, 88, 10), (98, 88, 10)]
        edges = [(0, 1), (1, 2), (2, 0), (1, 0)]
        focus_idx = -1
    else:  # reflex_arc / 5-node ring
        pts = regular_polygon_pts(64, 64, 36, 5, -90)
        nodes = [(x, y, 9.5) for x, y in pts]
        edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0)]
        focus_idx = -1

    # Draw edges first
    for idx, (a, b) in enumerate(edges):
        x1, y1, r1 = nodes[a]
        x2, y2, r2 = nodes[b]
        ang = math.atan2(y2 - y1, x2 - x1)
        sx, sy = x1 + (r1 + 2) * math.cos(ang), y1 + (r1 + 2) * math.sin(ang)
        ex, ey = x2 - (r2 + 3) * math.cos(ang), y2 - (r2 + 3) * math.sin(ang)
        is_inh = idx in inhib_edges
        is_focus = idx == focus_idx
        edge_col = p["shade"] if (is_inh or is_focus) else p["stroke"]
        edge_sw = 1.6 if is_focus else 1.35
        els.append(
            line(
                sx,
                sy,
                ex,
                ey,
                stroke=edge_col,
                sw=edge_sw,
                role="contour",
                dash="3.5 2.5" if is_inh else None,
            )
        )
        if is_inh:
            bx1, by1, bx2, by2 = _inhib_bar(sx, sy, ex, ey, 4.5)
            els.append(line(bx1, by1, bx2, by2, stroke=p["shade"], sw=1.4, role="contour"))
        else:
            els.append(polygon(_arrow_head(sx, sy, ex, ey, 5.4 if is_focus else 5.0), fill=edge_col, stroke="none"))

    # Draw region nodes
    for i, (nx, ny, nr) in enumerate(nodes):
        fill_c = p["base"] if i == 0 else (p["shade"] if i == len(nodes) - 1 else p["tint"])
        els.append(circle(nx, ny, nr, fill=fill_c, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(nx, ny, nr * 0.36, fill=p["tint"] if fill_c == p["shade"] else p["stroke"], stroke="none"))
    return els


# 4. Spinal Cord Cross-Section
def render_spinal_cross_section(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    rx = float(cfg.get("rx", 44.0))
    ry = float(cfg.get("ry", 34.0))
    tract = cfg.get("tract", "dorsal_column")
    roots = bool(cfg.get("roots", True))

    # Outer white matter oval
    els.append(ellipse(64, 64, rx, ry, fill=p["tissue"], stroke=p["stroke"], sw=1.4, role="contour"))
    # Dorsal median sulcus (top) & ventral median fissure (bottom)
    els.append(line(64, 64 - ry, 64, 56, stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(
        path(
            f"M62 {fmt(64+ry)} L64 {fmt(64+ry-11)} L66 {fmt(64+ry)}",
            fill=WHITE_LUMEN,
            stroke=p["stroke"],
            sw=1.1,
            role="detail",
            data_role="cutout",
        )
    )
    # Textbook butterfly/H-shaped gray matter: narrower tapered dorsal horns, broader rounded ventral motor horns
    els.append(
        path(
            "M45 39 C48 38 52 46 56 57 L72 57 C76 46 80 38 83 39 C85 42 81 53 78 62 "
            "C86 68 90 80 83 86 C76 90 71 80 70 70 L58 70 C57 80 52 90 45 86 "
            "C38 80 42 68 50 62 C47 53 43 42 45 39 Z",
            fill=p["base"],
            stroke=p["stroke"],
            sw=1.35,
            role="contour",
        )
    )
    # Central canal & gray commissure
    els.append(
        circle(64, 64, 2.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen")
    )
    els.append(line(56, 60.5, 72, 60.5, stroke=p["tint"], sw=0.95, role="detail"))
    els.append(line(56, 67.5, 72, 67.5, stroke=p["tint"], sw=0.95, role="detail"))

    # Highlighted tract
    if tract == "dorsal_column":
        els.append(ellipse(57, 42, 4.2, 5.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(71, 42, 4.2, 5.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif tract == "corticospinal":
        els.append(ellipse(35, 58, 5.2, 6.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(93, 58, 5.2, 6.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif tract == "spinothalamic":
        els.append(ellipse(36, 78, 5.8, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(92, 78, 5.8, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif tract == "ventral_horn":
        els.append(circle(48, 79, 4.4, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(80, 79, 4.4, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    if roots:
        # Bilateral dorsal roots (with symmetric DRG swellings) and ventral motor roots
        els.append(path("M24 44 L38 48 M104 44 L90 48", fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M24 84 L38 80 M104 84 L90 80", fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(22, 43, 5.0, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(ellipse(106, 43, 5.0, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
    return els


# 5. Neuron Morphologies
def render_neuron_morphology(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "pyramidal")
    spines = bool(cfg.get("spines", False))
    myelin = bool(cfg.get("myelin", False))

    if kind == "pyramidal":
        # Apical shaft + tuft branches
        els.append(line(64, 58, 64, 24, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(64, 34, 46, 20, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(64, 34, 82, 20, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(64, 44, 50, 34, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(line(64, 44, 78, 34, stroke=p["stroke"], sw=1.05, role="detail"))
        # Basal dendrites
        els.append(line(52, 72, 30, 78, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(52, 72, 36, 88, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(76, 72, 98, 78, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(76, 72, 92, 88, stroke=p["stroke"], sw=1.1, role="detail"))
        # Axon descending + collateral
        els.append(line(64, 78, 64, 110, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(64, 96, 82, 102, stroke=p["stroke"], sw=1.0, role="detail"))
        # Triangular soma + nucleus + nucleolus
        els.append(
            polygon([(64, 54), (50, 76), (78, 76)], fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour")
        )
        els.append(circle(64, 68, 5.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 68, 1.8, fill=p["shade"], stroke="none"))
    elif kind == "purkinje":
        # Massive planar fan-like dendritic arbor rising from flask-shaped soma + single downward axon
        els.append(line(64, 72, 64, 18, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M64 64 C50 56 36 44 22 24", fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M64 64 C78 56 92 44 106 24", fill="none", stroke=p["stroke"], sw=1.2, role="contour"))
        # Dense secondary & tertiary fan twigs batched cleanly
        els.append(
            path(
                "M52 54 L36 22 M52 54 L54 18 M76 54 L92 22 M76 54 L74 18 "
                "M40 44 L20 38 M88 44 L108 38 M44 36 L30 28 M84 36 L98 28 "
                "M58 42 L46 20 M70 42 L82 20 M64 34 L56 20 M64 34 L72 20",
                fill="none",
                stroke=p["stroke"],
                sw=1.0,
                role="detail",
            )
        )
        # Fine outer fan branchlets
        els.append(
            path(
                "M28 32 L18 26 M100 32 L110 26 M40 28 L38 18 M88 28 L90 18 "
                "M50 28 L44 18 M78 28 L84 18",
                fill="none",
                stroke=p["shade"],
                sw=0.9,
                role="detail",
            )
        )
        # Flask-shaped soma + nucleus + single downward axon
        els.append(
            path(
                "M64 70 C73 70 77 82 72 91 C68 97 60 97 56 91 C51 82 55 70 64 70 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(circle(64, 84, 5.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(64, 96, 64, 112, stroke=p["stroke"], sw=1.35, role="contour"))
    elif kind == "interneuron_basket":
        # Multipolar soma with dense pericellular axon baskets
        for ang in range(0, 360, 45):
            px, py = _rot(64 + 34, 64, 64, 64, ang)
            qx, qy = _rot(64 + 20, 64, 64, 64, ang + 12)
            els.append(path(f"M64 64 Q{fmt(qx)} {fmt(qy)} {fmt(px)} {fmt(py)}", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(circle(px, py, 2.5, fill=p["shade"], stroke="none"))
        els.append(circle(64, 64, 13.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 5.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "chandelier":
        els.append(circle(64, 42, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 42, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(path("M64 31 L50 18 M64 31 L78 18 M64 52 L64 66 M30 66 L98 66", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        # Vertical chandelier cartridges
        for cx in (32, 48, 64, 80, 96):
            els.append(line(cx, 66, cx, 104, stroke=p["stroke"], sw=1.1, role="detail"))
            for cy in (74, 84, 94, 102):
                els.append(circle(cx, cy, 2.4, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif kind == "pseudounipolar":
        # True pseudounipolar DRG T-junction: single stem from round soma bifurcating into peripheral & central branches
        els.append(line(22, 84, 106, 84, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(64, 84, 64, 54, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 84, 2.6, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(64, 38, 16.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 38, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 38, 2.2, fill=p["shade"], stroke="none"))
        # Left: peripheral sensory receptive endings
        els.append(line(22, 84, 16, 76, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(22, 84, 16, 92, stroke=p["stroke"], sw=1.15, role="detail"))
        # Right: central axonal terminal arbor with synaptic boutons
        els.append(line(106, 84, 111, 76, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(106, 84, 111, 92, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(circle(111, 76, 2.2, fill=p["shade"], stroke="none"))
        els.append(circle(111, 92, 2.2, fill=p["shade"], stroke="none"))
    elif kind == "bipolar":
        els.append(line(64, 20, 64, 108, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(64, 28, 48, 18, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(64, 28, 80, 18, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(64, 100, 48, 110, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(64, 100, 80, 110, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(48, 18, 2.2, fill=p["shade"], stroke="none"))
        els.append(circle(80, 18, 2.2, fill=p["shade"], stroke="none"))
        els.append(ellipse(64, 64, 10.5, 16.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 1.8, fill=p["shade"], stroke="none"))
    elif kind == "motor_multipolar":
        # Large stellate motor neuron with individual dendritic branches & long axon
        els.append(line(46, 46, 26, 24, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(46, 46, 20, 42, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(46, 46, 24, 64, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(46, 46, 42, 20, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(46, 46, 62, 24, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(52, 54, 104, 102, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon(regular_polygon_pts(44, 46, 13.5, 5, -18), fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(44, 46, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        if myelin:
            for t in (0.3, 0.58, 0.84):
                mx = 52 + (104 - 52) * t
                my = 54 + (102 - 54) * t
                els.append(circle(mx, my, 5.2, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(line(104, 102, 111, 96, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(104, 102, 111, 108, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(104, 102, 98, 110, stroke=p["stroke"], sw=1.15, role="detail"))
    else:  # medium_spiny / stellate / mitral
        for ang in (20, 75, 135, 200, 260, 320):
            px, py = _rot(64 + 36, 64, 64, 64, ang)
            els.append(line(64, 64, px, py, stroke=p["stroke"], sw=1.2, role="contour"))
            if spines:
                for f in (0.55, 0.8):
                    sx = 64 + (px - 64) * f
                    sy = 64 + (py - 64) * f
                    els.append(circle(sx, sy, 2.2, fill=p["shade"], stroke="none"))
        els.append(circle(64, 64, 12.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 4.8, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))

    if spines and kind == "pyramidal":
        for sy in (36, 44, 52):
            els.append(circle(61, sy, 1.8, fill=p["shade"], stroke="none"))
            els.append(circle(67, sy - 2, 1.8, fill=p["shade"], stroke="none"))
    return els


# 6. Glia Cells (Astrocyte, Microglia, Oligodendrocyte, Schwann, Ependymal, Radial)
def render_glia_cell(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "astrocyte")

    if kind == "astrocyte":
        # Curved vessel at bottom + star-shaped soma + endfeet
        els.append(
            path(
                "M18 98 Q64 86 110 98 L110 110 Q64 98 18 110 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
            )
        )
        els.append(
            path(
                "M18 102 Q64 90 110 102 L110 106 Q64 94 18 106 Z",
                fill=WHITE_LUMEN,
                stroke=p["stroke"],
                sw=0.95,
                role="detail",
                data_role="lumen",
            )
        )
        # Star processes
        for ang in (-145, -90, -35, 10, 170):
            px, py = _rot(64 + 34, 52, 64, 52, ang)
            els.append(line(64, 52, px, py, stroke=p["stroke"], sw=1.3, role="contour"))
            qx, qy = _rot(px + 8, py, px, py, ang - 28)
            rx, ry = _rot(px + 8, py, px, py, ang + 28)
            els.append(line(px, py, qx, qy, stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(line(px, py, rx, ry, stroke=p["stroke"], sw=1.0, role="detail"))
        # Endfeet stalks
        els.append(line(58, 60, 48, 92, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(70, 60, 80, 92, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(46, 92, 9.0, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(ellipse(82, 92, 9.0, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(64, 52, 11.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 52, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "microglia_ramified":
        for ang in (15, 75, 145, 210, 285):
            mx, my = _rot(64 + 22, 64, 64, 64, ang)
            px, py = _rot(64 + 38, 64, 64, 64, ang + 10)
            qx, qy = _rot(64 + 36, 64, 64, 64, ang - 18)
            els.append(line(64, 64, mx, my, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(line(mx, my, px, py, stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(line(mx, my, qx, qy, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(ellipse(64, 64, 11.5, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64, 64, 5.5, 3.2, fill=p["shade"], stroke="none"))
    elif kind == "microglia_amoeboid":
        els.append(
            path(
                _rounded_blob_path(64, 64, 28, 24, lobes=7, amp=0.18, phase=0.5),
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(ellipse(58, 62, 9.0, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        for vx, vy in ((75, 56), (72, 72), (50, 74), (66, 48), (46, 56)):
            els.append(circle(vx, vy, 3.8, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(75, 56, 1.5, fill=p["shade"], stroke="none"))
        els.append(circle(72, 72, 1.5, fill=p["shade"], stroke="none"))
    elif kind == "oligodendrocyte":
        # CNS oligodendrocyte: central soma extending processes to wrap MULTIPLE parallel axons
        els.append(line(18, 92, 110, 92, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(18, 36, 110, 36, stroke=p["stroke"], sw=1.35, role="contour"))
        for bx in (26, 72):
            els.append(rect(bx, 85, 30, 14, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(rect(bx, 29, 30, 14, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(56, 60, 41, 85, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(72, 60, 87, 85, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(56, 56, 41, 43, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(72, 56, 87, 43, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(circle(64, 60, 10.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 60, 4.8, fill=p["shade"], stroke="none"))
    elif kind == "schwann_cell":
        # PNS Schwann cell: wraps a SINGLE axonal internode with outer neurilemma & eccentric oval nucleus
        els.append(rect(16, 60, 96, 12, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Single thick compact myelin internode sheath around the single axon
        els.append(rect(28, 46, 72, 40, rx=10.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Concentric myelin lamellar lines above and below axon
        els.append(line(34, 52, 94, 52, stroke=p["tint"], sw=0.95, role="detail"))
        els.append(line(34, 57, 94, 57, stroke=p["tint"], sw=0.95, role="detail"))
        els.append(line(34, 75, 94, 75, stroke=p["tint"], sw=0.95, role="detail"))
        els.append(line(34, 80, 94, 80, stroke=p["tint"], sw=0.95, role="detail"))
        # Outer Schwann cell cytoplasmic bulge + flattened eccentric nucleus
        els.append(
            path(
                "M42 46 C44 30 84 30 86 46 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        els.append(ellipse(64, 39, 10.5, 4.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "remak_schwann":
        # Non-myelinating PNS Remak Schwann cell ensheathing multiple unmyelinated C-fiber axons
        els.append(
            path(
                _rounded_blob_path(64, 64, 38, 34, lobes=6, amp=0.1, phase=0.4),
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(ellipse(64, 64, 11.0, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        for ax, ay in ((42, 48), (86, 48), (38, 72), (90, 72), (54, 86), (76, 86), (64, 38)):
            els.append(circle(ax, ay, 4.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail", data_role="cutout"))
            els.append(circle(ax, ay, 1.5, fill=p["shade"], stroke="none"))
    elif kind == "node_ranvier":
        # Horizontal axon with two thick myelin internodes and exposed Nav channel node
        els.append(rect(16, 58, 96, 12, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(18, 42, 36, 44, rx=9.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(74, 42, 36, 44, rx=9.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Paranodal loops
        for px in (51, 77):
            for py in (49, 55, 73, 79):
                els.append(circle(px, py, 2.5, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Voltage-gated Na+ channels in nodal gap
        for nx in (60, 64, 68):
            els.append(rect(nx - 1.2, 55, 2.4, 5.0, rx=0.8, fill=p["shade"], stroke="none"))
            els.append(rect(nx - 1.2, 68, 2.4, 5.0, rx=0.8, fill=p["shade"], stroke="none"))
        # Saltatory conduction arc
        els.append(path("M36 34 Q64 16 92 34", fill="none", stroke=p["stroke"], sw=1.3, role="contour", dash="3.5 2.5"))
        els.append(polygon(_arrow_head(84, 29, 93, 35, 5.2), fill=p["stroke"], stroke="none"))
    elif kind == "ependymal":
        # Row of cuboidal ciliated cells lining ventricle
        for i in range(4):
            cx = 22 + i * 21
            els.append(rect(cx, 54, 20, 34, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(cx + 10, 72, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            for c_off in (5, 10, 15):
                els.append(
                    path(
                        f"M{fmt(cx+c_off)} 54 Q{fmt(cx+c_off-2)} 42 {fmt(cx+c_off+2)} 32",
                        fill="none",
                        stroke=p["stroke"],
                        sw=1.0,
                        role="detail",
                    )
                )
        els.append(line(18, 94, 110, 94, stroke=p["shade"], sw=1.2, role="detail"))
    else:  # radial_glia
        els.append(line(20, 22, 108, 22, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(20, 106, 108, 106, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(64, 22, 64, 106, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(52, 22), (76, 22), (64, 32)], fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(64, 82, 9.0, 13.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 82, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Migrating neuroblast clinging to radial fiber
        els.append(ellipse(76, 52, 6.0, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(76, 52, 2.8, fill=p["shade"], stroke="none"))
    return els


# 7. Neurovascular Unit / BBB / Glymphatic Flow
def render_neurovascular_bbb(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "cross_section")
    tight_junction = bool(cfg.get("tight_junction", True))
    flow = bool(cfg.get("flow", False))
    nvu = bool(cfg.get("nvu", True))

    if mode == "cross_section":
        if nvu:
            # Outer astrocyte endfeet sheathing the abluminal capillary wall (4 curved endfoot plates + stalks)
            for a_start, a_end in ((-165, -100), (-75, -10), (15, 80), (105, 170)):
                r_in, r_out = 35.0, 42.5
                x1i, y1i = _rot(64 + r_in, 64, 64, 64, a_start)
                x2i, y2i = _rot(64 + r_in, 64, 64, 64, a_end)
                x2o, y2o = _rot(64 + r_out, 64, 64, 64, a_end)
                x1o, y1o = _rot(64 + r_out, 64, 64, 64, a_start)
                els.append(
                    path(
                        f"M{fmt(x1i)} {fmt(y1i)} A{fmt(r_in)} {fmt(r_in)} 0 0 1 {fmt(x2i)} {fmt(y2i)} "
                        f"L{fmt(x2o)} {fmt(y2o)} A{fmt(r_out)} {fmt(r_out)} 0 0 0 {fmt(x1o)} {fmt(y1o)} Z",
                        fill=p["base"],
                        stroke=p["stroke"],
                        sw=1.15,
                        role="contour",
                    )
                )
                # Radiating astrocytic stalk
                am = 0.5 * (a_start + a_end)
                sx, sy = _rot(64 + r_out, 64, 64, 64, am)
                ex, ey = _rot(64 + 49.0, 64, 64, 64, am)
                els.append(line(sx, sy, ex, ey, stroke=p["stroke"], sw=1.15, role="detail"))
            # Basement membrane (basal lamina) dashed ring
            els.append(
                path(
                    "M32 64 A32 32 0 1 0 96 64 A32 32 0 1 0 32 64",
                    fill="none",
                    stroke=p["shade"],
                    sw=1.1,
                    role="detail",
                    dash="3.5 2",
                )
            )
            # Pericyte embedded within the basement membrane (crescent body + nucleus at lower-right)
            els.append(
                path(
                    "M84 42 C96 52 98 72 86 84 C91 72 90 54 81 45 Z",
                    fill=p["shade"],
                    stroke=p["stroke"],
                    sw=1.1,
                    role="contour",
                )
            )
            els.append(ellipse(91, 63, 2.8, 5.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        else:
            # Non-BBB peripheral glial / vascular cross-section (satellite glia or carotid glomus)
            els.append(
                path(
                    "M30 64 A34 34 0 1 0 98 64 A34 34 0 1 0 30 64",
                    fill="none",
                    stroke=p["shade"],
                    sw=1.1,
                    role="detail",
                    dash="3.5 2.5",
                )
            )
        # Capillary endothelial cell ring
        els.append(circle(64, 64, 26.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Capillary lumen (white)
        els.append(circle(64, 64, 15.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour", data_role="lumen"))
        # Flattened endothelial nuclei
        els.append(ellipse(48, 53, 4.8, 2.6, fill=p["shade"], stroke="none"))
        els.append(ellipse(78, 76, 4.8, 2.6, fill=p["shade"], stroke="none"))
        if tight_junction:
            # Interlocking claudin/occludin tight-junction seals between endothelial cells
            els.append(path("M75 54 L79 52 L80 48 L84 46", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(path("M53 74 L49 76 L48 80 L44 82", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(80, 50, 2.0, fill=p["shade"], stroke="none"))
            els.append(circle(48, 78, 2.0, fill=p["shade"], stroke="none"))
        else:
            # Compromised / fenestrated junctional gap
            els.append(line(75, 53, 85, 45, stroke=WHITE_LUMEN, sw=1.6, role="detail"))
    else:  # longitudinal_glymphatic
        # Perivascular outer sleeve
        els.append(rect(18, 32, 92, 64, rx=10.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Inner vessel wall
        els.append(rect(18, 48, 92, 32, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Vessel lumen
        els.append(rect(18, 55, 92, 18, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"))
        if flow:
            for fy in (40, 88):
                els.append(line(26, fy, 96, fy, stroke=p["stroke"], sw=1.25, role="contour", dash="4 2.5"))
                els.append(polygon(_arrow_head(88, fy, 100, fy, 5.0), fill=p["stroke"], stroke="none"))
            els.append(ellipse(42, 64, 5.0, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
            els.append(ellipse(76, 64, 5.0, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        else:
            for ax in (36, 64, 92):
                els.append(rect(ax - 3, 30, 6, 6, rx=1.0, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
                els.append(rect(ax - 3, 92, 6, 6, rx=1.0, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


# 8. Synapse Cleft (Asymmetric, Symmetric, Tripartite, Electrical, NMJ)
def render_synapse_cleft(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "asymmetric")
    vesicles = int(cfg.get("vesicles", 5))
    retrograde = bool(cfg.get("retrograde", False))

    if kind == "electrical":
        # Two apposed membranes bridged by connexon gap-junction channels
        els.append(rect(18, 24, 92, 26, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(18, 78, 92, 26, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for cx in (36, 54, 74, 92):
            els.append(rect(cx - 4.5, 48, 9.0, 32, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(line(cx, 50, cx, 78, stroke=WHITE_LUMEN, sw=1.4, role="detail"))
        els.append(line(64, 34, 64, 94, stroke=p["stroke"], sw=1.2, role="detail", dash="3 2.5"))
        return els

    # Presynaptic bouton
    els.append(
        path(
            "M52 18 L76 18 L76 32 C92 36 96 50 90 58 C82 64 46 64 38 58 C32 50 36 36 52 32 Z",
            fill=p["tint"],
            stroke=p["stroke"],
            sw=1.4,
            role="contour",
        )
    )
    # Synaptic vesicles packed in presynaptic bouton
    vpos = [(52, 40), (64, 36), (76, 40), (55, 51), (73, 51), (64, 53)][:vesicles]
    for vx, vy in vpos:
        els.append(circle(vx, vy, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Active zone cytomatrix & SNARE docking tethers at presynaptic membrane
    els.append(
        path(
            "M44 61 L84 61 M53 55 Q56 58 53 61 M57 55 Q54 58 57 61 "
            "M71 55 Q74 58 71 61 M75 55 Q72 58 75 61",
            fill="none",
            stroke=p["shade"],
            sw=1.1,
            role="detail",
        )
    )

    # Postsynaptic compartment
    if kind == "nmj":
        # Motor endplate with deep junctional folds & docked nAChRs on fold crests
        els.append(
            path(
                "M22 76 L38 76 L42 94 L48 76 L58 76 L62 94 L68 76 L78 76 L82 94 L88 76 L106 76 L106 110 L22 110 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        for rx in (32, 53, 73, 94):
            els.append(rect(rx - 2.2, 72.5, 4.4, 5.5, rx=1.0, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:
        els.append(
            path(
                "M30 78 C42 72 86 72 98 78 L98 108 L30 108 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # PSD thickness distinguishes asymmetric excitatory vs symmetric inhibitory
        psd_h = 6.5 if kind in ("asymmetric", "tripartite") else 2.8
        els.append(rect(42, 74, 44, psd_h, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Docked postsynaptic neurotransmitter receptors spanning membrane into PSD
        for rx in (49, 59, 69, 79):
            els.append(rect(rx - 2.0, 70.5, 4.0, 6.0, rx=1.0, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Neurotransmitter dots in cleft
    for dx in (52, 60, 68, 76):
        els.append(circle(dx, 68, 1.8, fill=p["stroke"], stroke="none"))

    if kind == "tripartite":
        # Perisynaptic astrocyte cradle wrapping the cleft
        els.append(
            path(
                "M20 44 C15 58 15 76 22 90 L32 82 C26 72 26 60 32 52 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
            )
        )
        els.append(
            path(
                "M108 44 C113 58 113 76 106 90 L96 82 C102 72 102 60 96 52 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
            )
        )

    if retrograde:
        els.append(path("M84 82 Q98 68 86 54", fill="none", stroke=p["shade"], sw=1.35, role="contour"))
        els.append(polygon(_arrow_head(91, 61, 85, 53, 5.0), fill=p["shade"], stroke="none"))
    return els


# 9. Dendritic Spine Morphologies & Vesicle/SNARE/Plasticity Zoom
def render_dendritic_spine(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    shape = cfg.get("shape", "mushroom")
    receptors = int(cfg.get("receptors", 4))
    actin = bool(cfg.get("actin", False))

    # Horizontal dendritic shaft at bottom
    els.append(rect(16, 86, 96, 22, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(line(24, 97, 104, 97, stroke=p["shade"], sw=1.0, role="detail", dash="5 3"))

    if shape == "mushroom":
        els.append(
            path(
                "M56 86 L56 64 C40 60 36 40 48 28 C58 20 70 20 80 28 C92 40 88 60 72 64 L72 86 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(rect(46, 24, 36, 5.5, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif shape == "thin":
        els.append(
            path(
                "M60 86 L60 44 C54 40 54 28 64 26 C74 28 74 40 68 44 L68 86 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(rect(57, 26, 14, 3.5, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(64, 82, 64, 46, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(circle(40, 97, 2.8, fill=p["base"], stroke="none"))
        els.append(circle(88, 97, 2.8, fill=p["base"], stroke="none"))
    elif shape == "stubby":
        els.append(
            path(
                "M44 86 C44 60 50 48 64 48 C78 48 84 60 84 86 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(rect(50, 48, 28, 4.5, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(58, 72, 3.0, fill=p["tint"], stroke="none"))
        els.append(circle(70, 72, 3.0, fill=p["tint"], stroke="none"))
    elif shape == "filopodia":
        els.append(
            path(
                "M60 86 L58 26 C60 20 68 20 70 26 L68 86 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(line(64, 82, 64, 30, stroke=p["tint"], sw=1.05, role="detail"))
        for fy in (36, 52, 68):
            els.append(circle(64, fy, 1.8, fill=p["shade"], stroke="none"))
        els.append(circle(40, 97, 2.8, fill=p["base"], stroke="none"))
        els.append(circle(88, 97, 2.8, fill=p["base"], stroke="none"))
    elif shape == "branched":
        els.append(
            path(
                "M58 86 L58 64 L40 46 C34 38 42 26 52 32 L64 52 L76 32 C86 26 94 38 88 46 L70 64 L70 86 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(circle(46, 39, 3.0, fill=p["shade"], stroke="none"))
        els.append(circle(82, 39, 3.0, fill=p["shade"], stroke="none"))
    else:  # snare_fusion
        # Vesicle docking via SNARE coils on bottom membrane
        els.append(circle(64, 42, 20.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for cx, cy in ((56, 38), (72, 38), (64, 48)):
            els.append(circle(cx, cy, 3.2, fill=p["base"], stroke="none"))
        # Intertwined SNARE coils left and right
        els.append(path("M42 66 Q48 74 42 84 M48 66 Q42 74 48 84", fill="none", stroke=p["shade"], sw=1.35, role="contour"))
        els.append(path("M80 66 Q86 74 80 84 M86 66 Q80 74 86 84", fill="none", stroke=p["shade"], sw=1.35, role="contour"))
        return els

    # Receptors along spine head
    if receptors > 0:
        span = 26.0
        for i in range(receptors):
            rx = 64 - span / 2 + (span * i / max(1, receptors - 1)) if receptors > 1 else 64
            els.append(rect(rx - 2.0, 18, 4.0, 7.0, rx=1.0, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    if actin:
        els.append(
            path(
                "M64 82 L64 46 M64 62 L52 44 M64 62 L76 44 M56 54 L68 38",
                fill="none",
                stroke=p["tint"],
                sw=1.1,
                role="detail",
            )
        )
    return els


# 10. Opsin / Chemogenetic Receptor in Curvature-Consistent Lipid Bilayer
def render_opsin_membrane(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    helices = int(cfg.get("helices", 7))
    beam = cfg.get("beam", "light_cone")  # light_cone, ligand, none
    ion_dir = cfg.get("ion_dir", "in")    # in, out, bidirectional
    effector = cfg.get("effector", "none")

    # Compute transmembrane helix bundle span & clean gap exclusion
    span = 42.0 if helices >= 7 else (36.0 if helices == 6 else (30.0 if helices == 5 else 24.0))
    start_x = 64.0 - span / 2.0
    end_x = 64.0 + span / 2.0
    gap_l, gap_r = start_x - 3.6, end_x + 3.6

    # Curvature-consistent lipid bilayer with polar heads, hydrophobic acyl tails, and clean gap exclusion
    els.extend(
        sk.lipid_bilayer(
            16.0,
            112.0,
            64.0,
            11.5,
            p,
            curve=-4.0,
            head_r=1.85,
            pitch_factor=1.18,
            draw_tails=True,
            gap_ranges=[(gap_l, gap_r)],
            max_heads_per_leaflet=14,
        )
    )

    # Transmembrane helices (exact 7-TM for opsins & DREADDs) + alternating serpentine loops
    step = span / max(1, helices - 1) if helices > 1 else 0.0
    h_xs = [start_x + i * step for i in range(helices)]
    if helices >= 4:
        loop_cmds: List[str] = []
        for i in range(helices - 1):
            x_a, x_b = h_xs[i], h_xs[i + 1]
            xm = 0.5 * (x_a + x_b)
            if i % 2 == 0:
                # Extracellular loop (top)
                loop_cmds.append(f"M{fmt(x_a)} 44 Q{fmt(xm)} 37 {fmt(x_b)} 44")
            else:
                # Intracellular loop (bottom)
                loop_cmds.append(f"M{fmt(x_a)} 84 Q{fmt(xm)} 91 {fmt(x_b)} 84")
        els.append(path(" ".join(loop_cmds), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))

    hw = 5.2 if helices >= 7 else 5.8
    for i, hx in enumerate(h_xs):
        els.append(
            rect(
                hx - hw * 0.5,
                44,
                hw,
                40,
                rx=2.4,
                fill=p["base"] if i % 2 == 0 else p["shade"],
                stroke=p["stroke"],
                sw=1.05,
                role="contour",
            )
        )

    # Light beam cone or designer ligand above
    if beam == "light_cone":
        els.append(
            polygon(
                [(48, 16), (80, 16), (70, 39), (58, 39)],
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.15,
                role="detail",
            )
        )
        els.append(line(64, 18, 64, 36, stroke=p["shade"], sw=1.2, role="detail", dash="3 2"))
    elif beam == "ligand":
        els.append(
            polygon(regular_polygon_pts(64, 27, 9.5, 6, 0), fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour")
        )
        els.append(circle(64, 27, 3.2, fill=p["shade"], stroke="none"))

    # Physiological ion flux arrow through central channel pore
    if ion_dir == "in":
        els.append(line(64, 46, 64, 104, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(_arrow_head(64, 96, 64, 108, 5.5), fill=p["stroke"], stroke="none"))
    elif ion_dir == "out":
        els.append(line(64, 104, 64, 46, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon(_arrow_head(64, 52, 64, 42, 5.5), fill=p["stroke"], stroke="none"))
    elif ion_dir == "bidirectional":
        els.append(line(60, 46, 60, 102, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon(_arrow_head(60, 94, 60, 106, 4.5), fill=p["stroke"], stroke="none"))
        els.append(line(68, 102, 68, 46, stroke=p["shade"], sw=1.25, role="contour"))
        els.append(polygon(_arrow_head(68, 54, 68, 42, 4.5), fill=p["shade"], stroke="none"))

    if effector == "gprotein":
        els.append(ellipse(42, 97, 10.0, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(86, 97, 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    return els


# 11. In Vivo Optical / Head-Mounted Hardware & Implants
def render_implant_headstage(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    device = cfg.get("device", "optic_cannula")

    # Curved skull + cortex baseline at bottom
    els.append(
        path(
            "M18 76 Q64 64 110 76 L110 108 L18 108 Z",
            fill=p["tint"],
            stroke=p["stroke"],
            sw=1.35,
            role="contour",
        )
    )
    els.append(path("M18 82 Q64 70 110 82", fill="none", stroke=p["shade"], sw=1.0, role="detail"))

    if device == "optic_cannula":
        # Ceramic ferrule + implant sleeve + fiber + light cone + target neurons
        els.append(rect(54, 20, 20, 26, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(54, 33, 74, 33, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(48, 46, 32, 10, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(61, 56, 6, 32, rx=1.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="contour", data_role="cutout"))
        els.append(polygon([(61, 88), (67, 88), (82, 106), (46, 106)], fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(58, 99, 2.2, fill=p["tint"], stroke="none"))
        els.append(circle(70, 99, 2.2, fill=p["tint"], stroke="none"))
    elif device == "wireless_led":
        # Subdermal coil + micro-LED probe
        els.append(ellipse(64, 42, 26.0, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64, 42, 16.0, 5.0, fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(rect(60, 51, 8, 42, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 90, 4.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"))
        # Wireless RF arcs above
        els.append(path("M48 26 Q64 16 80 26", fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path("M54 31 Q64 24 74 31", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
    elif device == "two_photon_window":
        # Objective lens above coverslip cranial window
        els.append(polygon([(44, 18), (84, 18), (74, 46), (54, 46)], fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(48, 30, 80, 30, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(52, 46, 24, 6, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Coverslip window in skull
        els.append(rect(40, 68, 48, 6, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", data_role="cutout"))
        # Focusing laser cone
        els.append(polygon([(54, 52), (74, 52), (64, 96)], fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 96, 3.8, fill=p["shade"], stroke="none"))
    elif device == "miniscope":
        # Head-mounted miniscope housing + GRIN lens
        els.append(rect(44, 18, 40, 26, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(52, 44, 24, 18, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(58, 62, 12, 32, rx=2.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour", data_role="cutout"))
        els.append(circle(64, 31, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(64, 31, 2.5, fill=p["shade"], stroke="none"))
        els.append(path("M84 26 Q102 26 106 42", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    else:  # photometry_coupler / stereotaxic
        els.append(path("M36 20 L64 46 L92 20", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(52, 42, 24, 16, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(61, 58, 6, 34, rx=1.0, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(36, 20, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(92, 20, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(64, 96, 3.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


# 12. Patch-Clamp Electrophysiology Configurations
def render_patch_clamp(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "whole_cell")

    # Glass micropipette approaching from upper-right
    els.append(
        polygon(
            [(94, 16), (110, 30), (74, 62), (66, 54)],
            fill=p["tint"],
            stroke=p["stroke"],
            sw=1.35,
            role="contour",
        )
    )
    # Ag/AgCl electrode wire inside pipette
    els.append(line(101, 22, 74, 52, stroke=p["shade"], sw=1.2, role="detail"))

    if mode == "whole_cell":
        els.append(circle(46, 78, 24.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(42, 82, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Ruptured continuity at tip
        els.append(circle(64, 60, 4.5, fill=p["tint"], stroke="none"))
    elif mode == "cell_attached":
        els.append(circle(46, 78, 24.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(42, 82, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Intact membrane omega seal
        els.append(path("M61 56 Q68 58 67 65", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    elif mode == "inside_out":
        # Excised concave membrane patch across pipette tip
        els.append(path("M63 51 Q72 62 77 65", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        for cx, cy in ((67, 56), (72, 61)):
            els.append(circle(cx, cy, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(40, 88, 16.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail", data_role="cutout"))
    elif mode == "outside_out":
        # Excised convex bleb on pipette tip
        els.append(circle(62, 64, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(60, 66, 3.0, fill=p["tint"], stroke="none"))
    else:  # dual_patch
        els.append(
            polygon(
                [(34, 16), (18, 30), (54, 62), (62, 54)],
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        els.append(line(27, 22, 54, 52, stroke=p["shade"], sw=1.2, role="detail"))
        els.append(circle(44, 80, 16.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(84, 80, 16.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(60, 80, 68, 80, stroke=p["stroke"], sw=1.3, role="detail"))

    # Bath ground reference symbol bottom right
    els.append(line(96, 86, 96, 98, stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(line(88, 98, 104, 98, stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(line(91, 102, 101, 102, stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(line(94, 106, 98, 106, stroke=p["stroke"], sw=1.0, role="detail"))
    return els


# 13. Silicon Probes, MEAs, Tetrodes & Neural Electrodes
def render_electrode_probe(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "silicon_shank")

    if kind == "silicon_shank":
        n_shanks = int(cfg.get("shanks", 1))
        # PCB base headstage
        els.append(rect(28, 18, 72, 20, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        for bx in (38, 52, 76, 90):
            els.append(rect(bx - 3, 22, 6, 12, rx=1.0, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        xs = [64.0] if n_shanks == 1 else ([44.0, 84.0] if n_shanks == 2 else [36.0, 55.0, 73.0, 92.0])
        for sx in xs:
            els.append(
                polygon(
                    [(sx - 4.0, 38), (sx + 4.0, 38), (sx + 2.5, 102), (sx, 110), (sx - 2.5, 102)],
                    fill=p["tint"],
                    stroke=p["stroke"],
                    sw=1.25,
                    role="contour",
                )
            )
            for sy in (48, 60, 72, 84, 96):
                els.append(rect(sx - 1.5, sy - 1.5, 3.0, 3.0, fill=p["shade"], stroke="none"))
    elif kind == "mea_grid":
        # Planar multi-electrode array chip with radiating leads
        els.append(rect(20, 20, 88, 88, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 28.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour", data_role="well"))
        for gx in (48, 58, 70, 80):
            for gy in (48, 58, 70, 80):
                els.append(circle(gx, gy, 2.2, fill=p["shade"], stroke="none"))
        for ang in range(0, 360, 45):
            x1, y1 = _rot(64 + 28, 64, 64, 64, ang)
            x2, y2 = _rot(64 + 40, 64, 64, 64, ang)
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "tetrode_drive":
        # Microdrive shuttle + 4 twisted microwires
        els.append(rect(42, 18, 44, 34, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(56, 24, 16, 22, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(54, 52, 20, 12, rx=2.0, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        for dx in (-4.5, -1.5, 1.5, 4.5):
            els.append(line(64 + dx, 64, 64 + dx * 0.6, 108, stroke=p["stroke"], sw=1.05, role="detail"))
            els.append(circle(64 + dx * 0.6, 108, 1.8, fill=p["shade"], stroke="none"))
    elif kind == "dbs_lead":
        # Deep brain stimulation lead with 4 ring contacts
        els.append(rect(56, 18, 16, 86, rx=7.5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for ry in (54, 66, 78, 90):
            els.append(rect(56, ry, 16, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(line(64, 22, 64, 54, stroke=p["shade"], sw=1.0, role="detail"))
        # Electric field rings around active contact
        els.append(circle(64, 81, 22.0, fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(64, 81, 32.0, fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    else:  # ecog_grid / cuff
        els.append(rect(22, 26, 84, 76, rx=12.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for gx in (38, 55, 73, 90):
            for gy in (42, 64, 86):
                els.append(circle(gx, gy, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    return els


# 14. Electrophysiology & Optical Traces / Plots
def render_ephys_trace(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "action_potential")

    # Clean editorial L-axes with calibration ticks
    els.append(line(20, 104, 110, 104, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(line(20, 20, 20, 104, stroke=p["stroke"], sw=1.25, role="contour"))
    for tx in (42, 64, 86):
        els.append(line(tx, 104, tx, 107.5, stroke=p["stroke"], sw=1.0, role="detail"))
    for ty in (40, 62, 84):
        els.append(line(16.5, ty, 20, ty, stroke=p["stroke"], sw=1.0, role="detail"))

    if kind == "action_potential":
        # Threshold dashed line
        els.append(line(22, 74, 108, 74, stroke=p["shade"], sw=0.95, role="detail", dash="3.5 2.5"))
        els.append(
            path(
                "M22 84 L42 84 C47 84 50 78 53 68 L59 24 C61 18 64 18 66 26 L73 94 "
                "C76 102 82 98 88 87 C92 84 98 84 108 84",
                fill="none",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        els.append(circle(62, 22, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(75, 96, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "spike_raster":
        # Stimulus bar at top + 5 trial rows of spike ticks (kept cleanly <= 44 prims)
        els.append(rect(48, 22, 28, 6, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        rows = [38, 52, 66, 80, 94]
        offsets = [
            (28, 49, 54, 60, 67, 88),
            (34, 51, 57, 63, 70, 94),
            (26, 48, 53, 59, 66, 73),
            (36, 52, 58, 64, 71, 90),
            (30, 50, 56, 62, 69, 96),
        ]
        for ry, xs in zip(rows, offsets):
            els.append(line(22, ry, 108, ry, stroke=p["tint"], sw=0.95, role="detail"))
            for sx in xs:
                els.append(line(sx, ry - 4, sx, ry + 4, stroke=p["stroke"], sw=1.15, role="contour"))
    elif kind == "psth":
        heights = [12, 14, 18, 42, 68, 76, 58, 34, 22, 16, 14]
        bw = 7.2
        for i, h in enumerate(heights):
            bx = 24 + i * (bw + 0.6)
            fc = p["base"] if 3 <= i <= 6 else p["tint"]
            els.append(rect(bx, 104 - h, bw, h, rx=1.0, fill=fc, stroke=p["stroke"], sw=1.05, role="contour"))
        els.append(line(48, 20, 48, 104, stroke=p["shade"], sw=1.1, role="detail", dash="3 2.5"))
    elif kind == "lfp_wave":
        cycles = float(cfg.get("cycles", 3.0))
        amp = float(cfg.get("amp", 22.0))
        harm = float(cfg.get("harm", 0.0))
        n_pts = max(48, int(round(cycles * 14)))
        pts = _wave_pts(22, 108, 62, amp, cycles, 0.0, n_pts, harm)
        els.append(polyline(pts, stroke=p["stroke"], sw=1.45, role="contour"))
        # Envelope band
        els.append(line(22, 62 - amp, 108, 62 - amp, stroke=p["tint"], sw=0.95, role="detail", dash="3 3"))
        els.append(line(22, 62 + amp, 108, 62 + amp, stroke=p["tint"], sw=0.95, role="detail", dash="3 3"))
    elif kind == "iv_curve":
        # Centered crosshair axes for current-voltage curve
        els.append(line(20, 62, 110, 62, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(64, 20, 64, 104, stroke=p["stroke"], sw=1.1, role="detail"))
        if cfg.get("nmda_j", False):
            els.append(
                path(
                    "M26 64 C40 66 50 76 58 70 C64 65 76 46 102 24",
                    fill="none",
                    stroke=p["stroke"],
                    sw=1.5,
                    role="contour",
                )
            )
        else:
            els.append(
                path(
                    "M28 96 Q64 64 100 26",
                    fill="none",
                    stroke=p["stroke"],
                    sw=1.5,
                    role="contour",
                )
            )
        els.append(circle(64, 62, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "mini_epsc":
        # Baseline with downward exponential synaptic current events
        els.append(
            path(
                "M22 36 L34 36 L36 68 Q40 42 48 36 L58 36 L60 84 Q65 44 74 36 L86 36 L88 64 Q92 42 100 36 L108 36",
                fill="none",
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(circle(36, 68, 2.5, fill=p["base"], stroke="none"))
        els.append(circle(60, 84, 2.5, fill=p["shade"], stroke="none"))
        els.append(circle(88, 64, 2.5, fill=p["base"], stroke="none"))
    else:  # calcium_trace (dF/F optical transient)
        els.append(
            path(
                "M22 92 L34 92 L39 42 C43 66 50 82 60 90 L68 90 L73 28 C78 58 86 78 98 89 L108 91",
                fill="none",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        els.append(rect(36, 98, 6, 4, fill=p["base"], stroke="none"))
        els.append(rect(70, 98, 6, 4, fill=p["base"], stroke="none"))
    return els


# 15. Structural / Functional Neuroimaging Slice (MRI, fMRI, PET, DTI, Light-Sheet)
def render_neuroimaging_slice(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    modality = cfg.get("modality", "mri_axial")

    if modality == "light_sheet":
        # Cleared translucent brain in cuvette + horizontal laser light sheet + objective
        els.append(rect(24, 20, 80, 88, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(
            path(
                "M64 34 C48 34 36 48 38 66 C40 82 50 92 64 90 C78 92 88 82 90 66 C92 48 80 34 64 34 Z",
                fill=WHITE_LUMEN,
                stroke=p["stroke"],
                sw=1.25,
                role="contour",
                data_role="cutout",
            )
        )
        els.append(line(64, 36, 64, 88, stroke=p["shade"], sw=0.95, role="detail", dash="3 2.5"))
        # Light sheet plane slicing across brain
        els.append(polygon([(16, 58), (112, 58), (104, 70), (24, 70)], fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(18, 64, 110, 64, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(50, 64, 2.5, fill=WHITE_LUMEN, stroke="none", data_role="cutout"))
        els.append(circle(78, 64, 2.5, fill=WHITE_LUMEN, stroke="none", data_role="cutout"))
        els.append(rect(54, 16, 20, 6, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Axial brain contour
    els.append(
        path(
            "M64 18 C42 18 24 38 24 64 C24 90 42 110 64 110 C86 110 104 90 104 64 C104 38 86 18 64 18 Z",
            fill=p["tint"],
            stroke=p["stroke"],
            sw=1.4,
            role="contour",
        )
    )
    # Inner white-matter gyral contour
    els.append(
        path(
            "M64 26 C47 26 33 42 33 64 C33 86 47 102 64 102 C81 102 95 86 95 64 C95 42 81 26 64 26 Z",
            fill=p["tissue"],
            stroke=p["shade"],
            sw=1.05,
            role="detail",
        )
    )
    els.append(line(64, 19, 64, 109, stroke=p["shade"], sw=0.95, role="detail"))
    # Cortical sulcal indentations
    els.append(line(32, 46, 39, 49, stroke=p["shade"], sw=0.95, role="detail"))
    els.append(line(96, 46, 89, 49, stroke=p["shade"], sw=0.95, role="detail"))
    els.append(line(32, 82, 39, 79, stroke=p["shade"], sw=0.95, role="detail"))
    els.append(line(96, 82, 89, 79, stroke=p["shade"], sw=0.95, role="detail"))
    # Butterfly ventricles
    els.append(
        path(
            "M56 50 C60 48 63 54 62 64 C63 74 60 80 56 78 C53 74 54 68 57 64 C54 60 53 54 56 50 Z",
            fill=WHITE_LUMEN,
            stroke=p["stroke"],
            sw=1.0,
            role="detail",
            data_role="lumen",
        )
    )
    els.append(
        path(
            "M72 50 C68 48 65 54 66 64 C65 74 68 80 72 78 C75 74 74 68 71 64 C74 60 75 54 72 50 Z",
            fill=WHITE_LUMEN,
            stroke=p["stroke"],
            sw=1.0,
            role="detail",
            data_role="lumen",
        )
    )

    if modality == "fmri_bold":
        els.append(circle(44, 46, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(44, 46, 4.0, fill=p["shade"], stroke="none"))
        els.append(circle(82, 76, 9.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(82, 76, 4.5, fill=p["shade"], stroke="none"))
    elif modality == "pet_uptake":
        # Cortical rim uptake hotspots
        els.append(path("M36 42 C42 30 56 26 62 28", fill="none", stroke=p["shade"], sw=1.6, role="contour"))
        els.append(path("M92 42 C86 30 72 26 66 28", fill="none", stroke=p["shade"], sw=1.6, role="contour"))
        els.append(ellipse(46, 84, 9.0, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(ellipse(82, 84, 9.0, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    elif modality == "dti_tracts":
        # Curved white-matter fiber bundles
        els.append(path("M42 42 Q64 34 86 42", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M40 48 Q64 40 88 48", fill="none", stroke=p["base"], sw=1.35, role="contour"))
        els.append(path("M42 86 Q64 94 86 86", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M40 80 Q64 88 88 80", fill="none", stroke=p["base"], sw=1.35, role="contour"))
        els.append(path("M44 36 C36 52 36 76 44 92", fill="none", stroke=p["shade"], sw=1.3, role="contour"))
        els.append(path("M84 36 C92 52 92 76 84 92", fill="none", stroke=p["shade"], sw=1.3, role="contour"))
    return els


# 16. Scalp EEG / MEG / fNIRS / TMS / tDCS Headgear
def render_scalp_headgear(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "eeg_montage")

    if kind == "eeg_montage":
        # Top-down head circle + nose triangle + ear ovals + 10-20 electrodes
        els.append(polygon([(58, 22), (64, 15), (70, 22)], fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(22, 64, 4.5, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(ellipse(106, 64, 4.5, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 64, 40.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(64, 26, 64, 102, stroke=p["shade"], sw=0.95, role="detail", dash="3 3"))
        els.append(line(26, 64, 102, 64, stroke=p["shade"], sw=0.95, role="detail", dash="3 3"))
        for ex, ey in ((64, 38), (64, 64), (64, 90), (42, 46), (86, 46), (38, 64), (90, 64), (42, 82), (86, 82)):
            els.append(circle(ex, ey, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.05, role="contour"))
    elif kind == "meg_helmet":
        # MEG Dewar helmet over head profile
        els.append(
            path(
                "M26 70 C24 38 40 20 64 20 C88 20 104 38 102 70 L94 74 C94 48 82 34 64 34 C46 34 34 48 34 74 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # SQUID magnetometer sensors inside helmet rim
        for ang in (-150, -120, -90, -60, -30):
            sx, sy = _rot(64 + 34, 64, 64, 64, ang)
            els.append(circle(sx, sy, 3.0, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Head silhouette beneath helmet
        els.append(circle(64, 72, 22.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M52 92 L52 108 L76 108 L76 92", fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    elif kind == "tms_coil":
        # Figure-of-eight TMS coil above curved cortex
        els.append(path("M20 90 Q64 72 108 90 L108 108 L20 108 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(46, 46, 18.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(46, 46, 8.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="cutout"))
        els.append(circle(82, 46, 18.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(82, 46, 8.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="cutout"))
        # Induced E-field arrow into cortex
        els.append(line(64, 60, 64, 92, stroke=p["shade"], sw=1.4, role="contour"))
        els.append(polygon(_arrow_head(64, 84, 64, 96, 5.2), fill=p["shade"], stroke="none"))
        els.append(path("M28 96 Q64 80 100 96", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3.5 2.5"))
    else:  # fnirs_cap / tdcs
        els.append(circle(64, 64, 38.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Emitter-detector optode pairs with banana light arcs
        pairs = [((42, 48), (64, 42)), ((64, 42), (86, 48)), ((42, 78), (64, 84)), ((64, 84), (86, 78))]
        for (x1, y1), (x2, y2) in pairs:
            els.append(path(f"M{fmt(x1)} {fmt(y1)} Q{fmt((x1+x2)/2)} {fmt((y1+y2)/2-10)} {fmt(x2)} {fmt(y2)}", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
            els.append(circle(x1, y1, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
            els.append(circle(x2, y2, 4.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="contour"))
    return els


# 17. Connectome Adjacency Matrix / Parcellation Atlas / Graph
def render_connectome_atlas(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "matrix")

    if mode == "matrix":
        n = 5
        cell = 15.0
        x0, y0 = 26.5, 26.5
        els.append(rect(x0 - 2, y0 - 2, n * cell + 4, n * cell + 4, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour", data_role="cutout"))
        blocks = {(0, 0), (0, 1), (1, 0), (1, 1), (2, 2), (3, 3), (3, 4), (4, 3), (4, 4)}
        cross = {(0, 3), (3, 0), (1, 4), (4, 1)}
        for r in range(n):
            for c in range(n):
                if r == c:
                    fc = p["shade"]
                elif (r, c) in blocks:
                    fc = p["base"]
                elif (r, c) in cross:
                    fc = p["tint"]
                else:
                    continue
                els.append(rect(x0 + c * cell + 1, y0 + r * cell + 1, cell - 2, cell - 2, rx=1.5, fill=fc, stroke=p["stroke"], sw=0.9, role="detail"))
    elif mode == "chord":
        els.append(circle(64, 64, 40.0, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        pts = regular_polygon_pts(64, 64, 40.0, 8, -90)
        links = [(0, 3), (0, 5), (1, 4), (2, 6), (2, 7), (3, 6), (4, 7)]
        for a, b in links:
            x1, y1 = pts[a]
            x2, y2 = pts[b]
            els.append(path(f"M{fmt(x1)} {fmt(y1)} Q64 64 {fmt(x2)} {fmt(y2)}", fill="none", stroke=p["base"], sw=1.15, role="detail"))
        for i, (px, py) in enumerate(pts):
            els.append(circle(px, py, 4.5, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    else:  # parcellation_atlas
        # Lateral hemisphere divided into distinct cortical parcels
        els.append(
            path(
                "M24 68 C18 48 28 26 50 20 C72 14 96 22 106 42 C113 58 108 78 92 86 "
                "C78 92 64 90 50 86 C36 84 28 78 24 68 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # Parcel boundaries
        els.append(path("M52 20 L58 58 L46 84", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path("M78 20 L74 56 L84 86", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path("M26 56 L108 56", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        # Highlighted cortical hubs
        els.append(circle(40, 42, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(66, 38, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(92, 42, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(68, 72, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


# 18. Sensory Organs (Eye, Retina, Cochlea, Vestibular, Olfactory, Taste Bud)
def render_sensory_organ(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    organ = cfg.get("organ", "eye")

    if organ == "eye":
        # Eyeball sphere + protruding cornea + lens + optic nerve
        els.append(
            path(
                "M30 50 C34 32 50 22 68 24 C88 26 100 42 100 64 C100 86 88 102 68 104 "
                "C50 106 34 96 30 78 C20 72 20 56 30 50 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        # Vitreous chamber
        els.append(circle(66, 64, 28.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail", data_role="lumen"))
        # Lens
        els.append(ellipse(38, 64, 6.0, 15.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Iris flaps
        els.append(line(30, 46, 34, 54, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(30, 82, 34, 74, stroke=p["stroke"], sw=1.4, role="contour"))
        # Optic nerve stalk exiting right + fovea & central retinal vessels
        els.append(rect(96, 56, 15, 16, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(94, 64, 110, 64, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(circle(92, 58, 2.5, fill=p["shade"], stroke="none"))
    elif organ == "retina_layers":
        # Inverted vertebrate retina: light enters from ganglion side (bottom) up to rods & cones abutting RPE (top)
        els.append(rect(24, 22, 86, 12, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        rod_striations: List[str] = []
        for rx in (32, 46, 60, 74, 88, 102):
            if rx in (46, 88):
                # Tapered conical cone photoreceptor outer segment
                els.append(polygon([(rx, 35), (rx - 5.2, 56), (rx + 5.2, 56)], fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
            else:
                # Cylindrical rod photoreceptor outer segment with stacked disc striations
                els.append(rect(rx - 3.0, 35, 6.0, 21, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
                rod_striations.append(f"M{fmt(rx-2.2)} 41 L{fmt(rx+2.2)} 41 M{fmt(rx-2.2)} 46 L{fmt(rx+2.2)} 46 M{fmt(rx-2.2)} 51 L{fmt(rx+2.2)} 51")
            # Bipolar cell & synaptic connections
            els.append(circle(rx, 72, 4.3, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="contour"))
            els.append(line(rx, 56, rx, 67.5, stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(line(rx, 76.5, rx, 90, stroke=p["stroke"], sw=0.95, role="detail"))
        if rod_striations:
            els.append(path(" ".join(rod_striations), fill="none", stroke=p["shade"], sw=0.9, role="detail"))
        # Ganglion cells + optic nerve fiber layer at inner (front) surface
        for gx in (39, 67, 95):
            els.append(circle(gx, 94, 5.8, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(24, 106, 110, 106, stroke=p["stroke"], sw=1.35, role="contour"))
        # Upward light-path arrow on left margin (light passes through ganglion/bipolar layers to reach photoreceptors)
        els.append(line(18, 104, 18, 42, stroke=p["shade"], sw=1.25, role="contour", dash="3.5 2"))
        els.append(polygon(_arrow_head(18, 48, 18, 37, 4.8), fill=p["shade"], stroke="none"))
    elif organ == "cochlea":
        # Spiral cochlea shell + vestibular arcs + auditory nerve fibers
        els.append(
            path(
                "M30 82 C20 68 24 44 44 36 C64 28 88 38 92 58 C96 76 82 90 66 88 "
                "C52 86 44 74 48 62 C52 52 64 48 72 54 C78 58 76 68 68 70 C62 72 58 66 62 62",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        els.append(circle(64, 64, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        # Semicircular canal loops on upper right
        els.append(path("M84 36 C96 20 112 28 106 46 C103 54 96 56 92 54", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M88 42 C96 32 104 36 100 46", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
        els.append(rect(18, 80, 20, 12, rx=3.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(24, 92, 24, 104, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(32, 92, 32, 104, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(44, 52, 2.2, fill=p["shade"], stroke="none"))
        els.append(circle(78, 76, 2.2, fill=p["shade"], stroke="none"))
    elif organ == "vestibular":
        # Three orthogonal semicircular canals + utricle/saccule
        els.append(ellipse(52, 42, 18.0, 22.0, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(78, 52, 22.0, 16.0, fill="none", stroke=p["base"], sw=1.5, role="contour"))
        els.append(ellipse(46, 72, 20.0, 14.0, fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(circle(62, 66, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(62, 66, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(50, 56, 3.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(76, 62, 3.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(62, 79, 62, 108, stroke=p["stroke"], sw=1.4, role="contour"))
    elif organ == "olfactory":
        # Olfactory bulb glomeruli above cribriform plate + sensory neurons below
        els.append(rect(20, 56, 88, 8, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        for gx in (36, 64, 92):
            els.append(circle(gx, 36, 11.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(gx, 36, 4.5, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(line(gx, 47, gx, 74, stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(ellipse(gx, 84, 5.5, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.append(path(f"M{fmt(gx)} 93 L{fmt(gx-6)} 106 M{fmt(gx)} 93 L{fmt(gx)} 107 M{fmt(gx)} 93 L{fmt(gx+6)} 106", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
    else:  # taste_bud
        # Onion-shaped taste bud embedded in epithelium with apical taste pore
        els.append(rect(18, 32, 92, 66, rx=6.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(
            path(
                "M56 32 C38 42 36 80 64 96 C92 80 90 42 72 32 Z",
                fill=WHITE_LUMEN,
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
                data_role="cutout",
            )
        )
        for ox in (-10, 0, 10):
            els.append(ellipse(64 + ox, 66, 4.5, 22.0, fill=p["base"] if ox == 0 else p["tint"], stroke=p["stroke"], sw=1.1, role="contour"))
            els.append(line(64 + ox, 44, 64 + ox * 0.4, 24, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(64, 96, 64, 110, stroke=p["stroke"], sw=1.35, role="contour"))
    return els


# 19. Mechanoreceptors, Hair Cell Stereocilia & Muscle Spindle
def render_mechanoreceptor_hair(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "hair_cell")

    if kind == "hair_cell":
        # Staircase stereocilia with tip links on apical cuticular plate
        els.append(
            path(
                "M44 58 L84 58 C88 78 82 104 64 106 C46 104 40 78 44 58 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(circle(64, 84, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        heights = [16, 22, 28, 34, 40]
        xs = [48, 56, 64, 72, 80]
        for i, (sx, sh) in enumerate(zip(xs, heights)):
            els.append(rect(sx - 2.2, 58 - sh, 4.4, sh, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
            if i < len(xs) - 1:
                els.append(line(sx + 2.0, 58 - sh + 2, xs[i + 1] - 2.0, 58 - heights[i + 1] + 8, stroke=p["shade"], sw=1.0, role="detail"))
    elif kind == "pacinian":
        # Concentric lamellar Pacinian corpuscle around central axon
        for r in (42, 34, 26, 18, 12):
            els.append(ellipse(64, 58, r * 0.78, r, fill=p["tint"] if r == 42 else "none", stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(60, 40, 8, 70, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(44, 54, 2.2, fill=p["shade"], stroke="none"))
        els.append(circle(84, 62, 2.2, fill=p["shade"], stroke="none"))
    elif kind == "muscle_spindle":
        # Fusiform capsule enclosing intrafusal fibers with annulospiral sensory wrap
        els.append(
            path(
                "M20 64 C36 32 92 32 108 64 C92 96 36 96 20 64 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        for dy in (-10, 0, 10):
            els.append(line(24, 64 + dy, 104, 64 + dy, stroke=p["base"], sw=1.4, role="contour"))
        # Annulospiral Ia afferent coils
        for cx in (48, 58, 68, 78):
            els.append(ellipse(cx, 64, 3.8, 16.0, fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(64, 48, 64, 20, stroke=p["stroke"], sw=1.35, role="contour"))
    elif kind == "nociceptor":
        # Epidermis + dermis with branching free nerve endings
        els.append(rect(18, 26, 92, 24, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(18, 50, 92, 56, rx=3.0, fill=p["tissue"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(
            path(
                "M64 106 L64 62 M64 74 L42 54 L34 34 M42 54 L52 36 M64 62 L64 32 M64 70 L86 52 L94 34 M86 52 L76 36",
                fill="none",
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        for bx, by in ((34, 34), (52, 36), (64, 32), (76, 36), (94, 34)):
            els.append(circle(bx, by, 2.5, fill=p["shade"], stroke="none"))
    else:  # meissner / merkel
        els.append(ellipse(64, 52, 22.0, 32.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for cy in (34, 46, 58, 70):
            els.append(ellipse(64, cy, 14.0, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(path("M64 108 L64 82 C52 72 76 62 54 50 C74 42 56 32 64 26", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(52, 46, 2.2, fill=p["shade"], stroke="none"))
        els.append(circle(76, 58, 2.2, fill=p["shade"], stroke="none"))
    return els


# 20. Neurodegenerative Protein Aggregates (Plaque, Tau Tangle, Lewy Body, TDP-43, PolyQ)
def render_protein_aggregate(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "amyloid_plaque")

    if kind == "amyloid_plaque":
        # Radiating fibrillar halo + dense amyloid core + dystrophic neurites
        for ang in range(0, 360, 24):
            x1, y1 = _rot(64 + 16, 64, 64, 64, ang)
            x2, y2 = _rot(64 + 42, 64, 64, 64, ang + 6)
            els.append(line(x1, y1, x2, y2, stroke=p["shade"], sw=1.15, role="detail"))
        els.append(
            path(
                _rounded_blob_path(64, 64, 22, 20, lobes=6, amp=0.16, phase=0.3),
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(circle(64, 64, 9.5, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
    elif kind == "tau_tangle":
        # Pyramidal neuron soma filled with flame-shaped paired helical tau filaments
        els.append(line(64, 20, 64, 15, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(polygon([(64, 20), (30, 102), (98, 102)], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(
            path(
                "M64 32 C54 46 74 58 52 76 C44 84 62 94 76 86 C82 74 58 64 72 48",
                fill="none",
                stroke=p["shade"],
                sw=1.5,
                role="contour",
            )
        )
        els.append(
            path(
                "M58 42 C68 54 46 66 68 82 C74 88 54 96 48 86",
                fill="none",
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        els.append(path("M66 52 C56 62 74 72 60 88", fill="none", stroke=p["base"], sw=1.2, role="detail"))
        els.append(circle(76, 88, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 40, 2.0, fill=p["shade"], stroke="none"))
        els.append(circle(54, 72, 2.0, fill=p["shade"], stroke="none"))
    elif kind == "lewy_body":
        # Concentric eosinophilic Lewy body with pale halo inside neuron soma
        els.append(circle(64, 64, 42.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(78, 46, 10.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(78, 46, 3.5, fill=p["shade"], stroke="none"))
        # Lewy body inclusion with radiating fibril ticks
        els.append(circle(54, 70, 20.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour", data_role="cutout"))
        els.append(circle(54, 70, 14.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(54, 70, 7.5, fill=p["shade"], stroke="none"))
        for ang in (0, 90, 180, 270):
            x1, y1 = _rot(54 + 14, 70, 54, 70, ang)
            x2, y2 = _rot(54 + 19, 70, 54, 70, ang)
            els.append(line(x1, y1, x2, y2, stroke=p["shade"], sw=0.95, role="detail"))
    elif kind == "tdp43_inclusion":
        # Cell with cleared empty nucleus and dense cytoplasmic inclusion skein
        els.append(circle(64, 64, 40.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(52, 54, 15.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour", data_role="cutout"))
        els.append(circle(52, 54, 9.0, fill="none", stroke=p["shade"], sw=0.9, role="detail"))
        els.append(
            path(
                _rounded_blob_path(78, 78, 14, 11, lobes=5, amp=0.2, phase=0.8),
                fill=p["shade"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        els.append(circle(86, 58, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(72, 92, 3.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(36, 78, 3.0, fill=p["base"], stroke="none"))
        els.append(path("M72 74 Q78 82 84 74", fill="none", stroke=p["tint"], sw=1.0, role="detail"))
    else:  # polyq_nuclear / prion_fibril
        els.append(circle(64, 64, 38.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 22.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(
            polygon(regular_polygon_pts(64, 64, 11.0, 6, 15), fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour")
        )
        for ax, ay in ((50, 50), (78, 52), (52, 78), (76, 76)):
            els.append(circle(ax, ay, 2.5, fill=p["tint"], stroke="none"))
        els.append(circle(64, 64, 3.8, fill=p["tint"], stroke="none"))
    return els


# 21. Axonal & Macro Tissue Pathology (Demyelination, Wallerian, Stroke, GBM, Pruning)
def render_axon_pathology(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    kind = cfg.get("kind", "demyelination")

    if kind == "demyelination":
        # Intact left myelin, exposed bare middle axon with debris, intact right myelin
        els.append(rect(16, 58, 96, 12, rx=3.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(18, 44, 26, 40, rx=7.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(84, 44, 26, 40, rx=7.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Stripped myelin fragments floating around bare segment
        for fx, fy in ((54, 42), (72, 40), (62, 86), (76, 82)):
            els.append(ellipse(fx, fy, 6.0, 3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(46, 64, 82, 64, stroke=p["shade"], sw=1.0, role="detail", dash="3 2.5"))
    elif kind == "wallerian":
        # Intact proximal axon on left, beaded fragmented distal ovoids on right
        els.append(rect(16, 56, 36, 16, rx=4.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(54, 44, 54, 84, stroke=p["shade"], sw=1.3, role="contour", dash="3 2.5"))
        for ox, rx in ((66, 7.0), (84, 8.0), (102, 6.5)):
            els.append(ellipse(ox, 64, rx, 9.0, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(ox, 64, 3.2, fill=p["shade"], stroke="none"))
    elif kind == "stroke_penumbra":
        # Coronal hemisphere with dark ischemic core surrounded by penumbra ring
        els.append(
            path(
                "M64 20 C42 20 22 36 22 64 C22 92 42 108 64 108 C86 108 106 92 106 64 C106 36 86 20 64 20 Z",
                fill=p["tissue"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(line(64, 20, 64, 108, stroke=p["shade"], sw=1.0, role="detail"))
        # Lateral ventricles & occluded vessel
        els.append(ellipse(56, 62, 4.0, 9.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))
        els.append(ellipse(72, 62, 4.0, 9.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))
        # Penumbra outer zone + necrotic infarct core
        els.append(circle(84, 58, 19.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(86, 58, 10.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(64, 88, 82, 72, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(circle(74, 79, 2.5, fill=p["shade"], stroke="none"))
    elif kind == "gbm_margin":
        # Invasive glioblastoma mass with irregular necrotic core + infiltrating tendrils
        els.append(rect(18, 22, 92, 84, rx=8.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(
            path(
                _rounded_blob_path(52, 64, 26, 28, lobes=8, amp=0.2, phase=0.2),
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(ellipse(48, 64, 10.0, 12.0, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Infiltrating tumor cells migrating into right parenchyma
        for tx, ty in ((84, 48), (94, 60), (88, 76), (98, 72)):
            els.append(circle(tx, ty, 3.8, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(74, 52, 82, 48, stroke=p["stroke"], sw=0.95, role="detail", dash="2.5 2"))
    else:  # synaptic_pruning / traumatic_bulb
        els.append(rect(18, 86, 92, 20, rx=5.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(26, 96, 102, 96, stroke=p["shade"], sw=0.95, role="detail", dash="4 3"))
        els.append(
            path(
                "M58 86 L58 62 C48 58 48 44 64 44 C80 44 80 58 70 62 L70 86 Z",
                fill=p["base"],
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        # Phagocytic microglial cup engulfing spine head + complement tags
        els.append(
            path(
                "M34 46 C34 24 94 24 94 46 C94 56 84 62 78 54 C76 42 52 42 50 54 C44 62 34 56 34 46 Z",
                fill=p["shade"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(circle(64, 34, 4.0, fill=p["tint"], stroke="none"))
        els.append(circle(56, 48, 2.2, fill=p["tint"], stroke="none"))
        els.append(circle(72, 48, 2.2, fill=p["tint"], stroke="none"))
        els.append(line(64, 24, 64, 16, stroke=p["stroke"], sw=1.2, role="detail"))
    return els


# 22. Behavioral Neuroscience Mazes & Arenas (Top-Down)
def render_maze_arena(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    maze = cfg.get("maze", "morris_water")

    if maze == "morris_water":
        els.append(circle(64, 64, 44.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Quadrant dividers
        els.append(line(20, 64, 108, 64, stroke=p["shade"], sw=0.95, role="detail", dash="3.5 2.5"))
        els.append(line(64, 20, 64, 108, stroke=p["shade"], sw=0.95, role="detail", dash="3.5 2.5"))
        # Submerged hidden escape platform in NE quadrant
        els.append(circle(82, 46, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Swim trajectory from SW to platform + distal spatial cues
        els.append(
            path(
                "M38 88 C32 72 48 56 58 62 C68 68 72 52 82 46",
                fill="none",
                stroke=p["stroke"],
                sw=1.35,
                role="contour",
            )
        )
        els.append(circle(38, 88, 3.0, fill=p["shade"], stroke="none"))
        els.append(rect(61, 15, 6, 4, rx=1.0, fill=p["shade"], stroke="none"))
        els.append(circle(109, 64, 2.5, fill=p["shade"], stroke="none"))
    elif maze == "elevated_plus":
        # Open arms horizontal, closed high-walled arms vertical
        els.append(rect(18, 54, 92, 20, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(54, 18, 20, 92, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(54, 54, 20, 20, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(64, 64, 3.2, fill=p["shade"], stroke="none"))
        # Thick walls on closed arms
        els.append(line(54, 18, 54, 54, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(line(74, 18, 74, 54, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(line(54, 74, 54, 110, stroke=p["stroke"], sw=1.65, role="contour"))
        els.append(line(74, 74, 74, 110, stroke=p["stroke"], sw=1.65, role="contour"))
    elif maze == "open_field":
        els.append(rect(20, 20, 88, 88, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(42, 42, 44, 44, rx=2.0, fill=WHITE_LUMEN, stroke=p["shade"], sw=1.1, role="detail", data_role="cutout"))
        els.append(line(64, 20, 64, 42, stroke=p["shade"], sw=0.9, role="detail", dash="3 2.5"))
        els.append(line(64, 86, 64, 108, stroke=p["shade"], sw=0.9, role="detail", dash="3 2.5"))
        els.append(line(20, 64, 42, 64, stroke=p["shade"], sw=0.9, role="detail", dash="3 2.5"))
        els.append(line(86, 64, 108, 64, stroke=p["shade"], sw=0.9, role="detail", dash="3 2.5"))
        # Thigmotaxis + center exploration trace
        els.append(
            path(
                "M28 96 L28 32 L96 32 L96 96 L72 96 C62 84 54 64 64 56 C74 48 80 68 88 86",
                fill="none",
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
            )
        )
        els.append(circle(64, 56, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(28, 96, 2.5, fill=p["shade"], stroke="none"))
    elif maze == "y_maze":
        # Three 120-degree arms + visual arm cues
        els.append(
            path(
                "M56 18 L72 18 L72 58 L104 82 L94 96 L64 74 L34 96 L24 82 L56 58 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.4,
                role="contour",
            )
        )
        els.append(circle(64, 62, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(line(64, 56, 64, 28, stroke=p["shade"], sw=1.2, role="detail"))
        els.append(polygon(_arrow_head(64, 34, 64, 24, 5.0), fill=p["shade"], stroke="none"))
        els.append(line(69, 66, 92, 84, stroke=p["shade"], sw=1.1, role="detail", dash="3 2.5"))
        els.append(line(59, 66, 36, 84, stroke=p["shade"], sw=1.1, role="detail", dash="3 2.5"))
        els.append(circle(96, 87, 2.5, fill=p["base"], stroke="none"))
        els.append(circle(32, 87, 2.5, fill=p["base"], stroke="none"))
    elif maze == "barnes_maze":
        els.append(circle(64, 64, 44.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for i in range(12):
            hx, hy = _rot(64 + 34, 64, 64, 64, i * 30)
            fc = p["shade"] if i == 2 else WHITE_LUMEN
            els.append(circle(hx, hy, 4.0, fill=fc, stroke=p["stroke"], sw=1.05, role="detail", data_role=None if i == 2 else "well"))
        els.append(circle(64, 64, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    else:  # three_chamber
        els.append(rect(18, 34, 92, 60, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Dividing walls with doorway gaps
        els.append(line(48, 34, 48, 54, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(48, 74, 48, 94, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(80, 34, 80, 54, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(80, 74, 80, 94, stroke=p["stroke"], sw=1.35, role="contour"))
        # Social cup left, novel object cup right
        els.append(circle(33, 64, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(95, 64, 9.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour", data_role="well"))
        els.append(circle(64, 64, 5.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


# 23. Operant / Fear Conditioning / Motor & Gait Apparatus
def render_operant_motor(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    rig = cfg.get("rig", "fear_conditioning")

    if rig == "fear_conditioning":
        els.append(rect(22, 22, 84, 72, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Shock grid floor bars
        for gx in range(28, 102, 8):
            els.append(circle(gx, 94, 2.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Speaker cone top-left + cue light top-right
        els.append(polygon([(30, 34), (40, 28), (40, 44), (30, 38)], fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(circle(92, 36, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        # Lightning shock icon bottom-right
        els.append(polyline([(60, 102), (66, 102), (62, 110), (70, 104)], stroke=p["shade"], sw=1.35, role="contour"))
    elif rig == "operant_box":
        els.append(rect(22, 20, 84, 86, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Left lever + right food magazine + cue lamps + floor bars
        els.append(rect(22, 64, 18, 6, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(74, 74, 20, 22, rx=3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", data_role="well"))
        els.append(circle(84, 88, 3.5, fill=p["shade"], stroke="none"))
        els.append(circle(36, 40, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(circle(84, 40, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(line(24, 100, 104, 100, stroke=p["shade"], sw=1.0, role="detail", dash="4 3"))
        els.append(rect(50, 26, 20, 8, rx=2.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif rig == "rotarod":
        # Horizontal rotating drum with lane dividers
        els.append(rect(18, 44, 92, 30, rx=6.0, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        for dx in (40, 64, 88):
            els.append(rect(dx - 2.5, 28, 5.0, 62, rx=2.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Rotation arrow at left end
        els.append(path("M26 30 Q36 22 44 30", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(polygon(_arrow_head(38, 26, 45, 31, 4.5), fill=p["stroke"], stroke="none"))
        els.append(line(18, 102, 110, 102, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(18, 59, 110, 59, stroke=p["tint"], sw=1.0, role="detail", dash="4 3"))
    elif rig == "gait_walkway":
        # Illuminated glass corridor with alternating paw prints
        els.append(rect(16, 40, 96, 48, rx=4.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(16, 64, 112, 64, stroke=p["shade"], sw=0.95, role="detail", dash="4 3"))
        for px, py in ((28, 54), (44, 74), (60, 54), (76, 74), (92, 54)):
            els.append(ellipse(px, py, 5.0, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="contour"))
            els.append(circle(px + 4.5, py - 2.5, 1.4, fill=p["shade"], stroke="none"))
            els.append(circle(px + 4.5, py + 2.5, 1.4, fill=p["shade"], stroke="none"))
    else:  # running_wheel
        els.append(circle(64, 58, 36.0, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 58, 26.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour", data_role="cutout"))
        for ang in range(0, 360, 60):
            x1, y1 = _rot(64 + 6, 58, 64, 58, ang)
            x2, y2 = _rot(64 + 26, 58, 64, 58, ang)
            els.append(line(x1, y1, x2, y2, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(circle(64, 58, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M42 106 L64 84 L86 106 Z", fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    return els


# 24. Sleep Polysomnography Hypnogram & Circadian Actogram
def render_sleep_hypnogram(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "hypnogram")

    els.append(line(20, 104, 110, 104, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(line(20, 20, 20, 104, stroke=p["stroke"], sw=1.25, role="contour"))

    if mode == "hypnogram":
        # Stage reference lines (Wake=28, REM=44, N1=60, N2=76, N3=92) + 3 ~90-min ultradian cycles
        for sy in (28, 44, 60, 76, 92):
            els.append(line(22, sy, 108, sy, stroke=p["tint"], sw=0.9, role="detail", dash="3 3"))
        els.append(
            polyline(
                [
                    (22, 28), (27, 28), (27, 60), (31, 60), (31, 76), (34, 76), (34, 92), (45, 92),
                    (45, 76), (48, 76), (48, 44), (53, 44), (53, 76), (59, 76),
                    (59, 92), (66, 92), (66, 76), (69, 76), (69, 44), (77, 44),
                    (77, 76), (86, 76), (86, 44), (98, 44), (98, 60), (102, 60), (102, 28), (108, 28),
                ],
                stroke=p["stroke"],
                sw=1.45,
                role="contour",
            )
        )
        # Highlighted REM episodes progressively lengthening across ultradian cycles
        els.append(rect(48, 41, 5, 6, rx=1.5, fill=p["base"], stroke="none"))
        els.append(rect(69, 41, 8, 6, rx=1.5, fill=p["base"], stroke="none"))
        els.append(rect(86, 41, 12, 6, rx=1.5, fill=p["base"], stroke="none"))
    else:  # actogram
        # Double-plotted circadian activity bars across 6 days
        for row in range(6):
            ry = 28 + row * 12
            els.append(line(22, ry + 4, 108, ry + 4, stroke=p["tint"], sw=0.95, role="detail"))
            shift = row * 3.0
            els.append(rect(28 + shift, ry, 28, 6, rx=1.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="contour"))
            els.append(rect(68 + shift, ry, 28, 6, rx=1.0, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="contour"))
    return els


ARCHETYPES: Dict[str, Callable[[Dict[str, str], Dict[str, Any]], List[str]]] = {
    "cortical_layers": render_cortical_layers,
    "brain_region": render_brain_region,
    "circuit_loop": render_circuit_loop,
    "spinal_cross_section": render_spinal_cross_section,
    "neuron_morphology": render_neuron_morphology,
    "glia_cell": render_glia_cell,
    "neurovascular_bbb": render_neurovascular_bbb,
    "synapse_cleft": render_synapse_cleft,
    "dendritic_spine": render_dendritic_spine,
    "opsin_membrane": render_opsin_membrane,
    "implant_headstage": render_implant_headstage,
    "patch_clamp": render_patch_clamp,
    "electrode_probe": render_electrode_probe,
    "ephys_trace": render_ephys_trace,
    "neuroimaging_slice": render_neuroimaging_slice,
    "scalp_headgear": render_scalp_headgear,
    "connectome_atlas": render_connectome_atlas,
    "sensory_organ": render_sensory_organ,
    "mechanoreceptor_hair": render_mechanoreceptor_hair,
    "protein_aggregate": render_protein_aggregate,
    "axon_pathology": render_axon_pathology,
    "maze_arena": render_maze_arena,
    "operant_motor": render_operant_motor,
    "sleep_hypnogram": render_sleep_hypnogram,
}


def _apply_variant_signature(
    els: List[str], p: Dict[str, str], cfg: Dict[str, Any], idx: int
) -> List[str]:
    """Add meaningful anatomical/technical sub-markers so every icon is structurally distinct."""
    out = list(els)
    sig = cfg.get("sig")
    if sig == "axon_collateral":
        out.append(path("M20 96 Q36 88 46 98", fill="none", stroke=p["shade"], sw=1.05, role="detail"))
    elif sig == "ca_sparks":
        for sx, sy in ((22, 24), (28, 20), (24, 30)):
            out.append(circle(sx, sy, 2.0, fill=p["base"], stroke="none"))
    elif sig == "inhib_badge":
        out.append(circle(102, 24, 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        out.append(line(98.5, 24, 105.5, 24, stroke=p["stroke"], sw=1.15, role="detail"))
    elif sig == "excit_badge":
        out.append(circle(102, 24, 6.0, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
        out.append(line(98.5, 24, 105.5, 24, stroke=p["stroke"], sw=1.15, role="detail"))
        out.append(line(102, 20.5, 102, 27.5, stroke=p["stroke"], sw=1.15, role="detail"))
    elif sig == "scale_bar":
        out.append(line(90, 109, 108, 109, stroke=p["stroke"], sw=1.2, role="detail"))
        out.append(line(108, 99, 108, 109, stroke=p["stroke"], sw=1.2, role="detail"))
    elif sig == "stim_pulse":
        out.append(polyline([(88, 26), (94, 26), (94, 19), (102, 19), (102, 26), (108, 26)], stroke=p["shade"], sw=1.15, role="detail"))
    elif sig == "bilateral_dots":
        out.append(circle(24, 24, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        out.append(circle(104, 24, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif sig == "vesicle_cluster":
        for vx, vy in ((98, 22), (104, 26), (99, 30)):
            out.append(circle(vx, vy, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif sig == "flow_arrows":
        out.append(line(20, 22, 34, 22, stroke=p["stroke"], sw=1.1, role="detail"))
        out.append(polygon(_arrow_head(28, 22, 36, 22, 4.0), fill=p["stroke"], stroke="none"))
    elif sig == "ring_target":
        out.append(circle(102, 24, 6.5, fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        out.append(circle(102, 24, 2.5, fill=p["shade"], stroke="none"))
    elif sig == "wave_tag":
        out.append(polyline(_wave_pts(88, 108, 23, 3.5, 2.0, 0.0, 14), stroke=p["shade"], sw=1.05, role="detail"))
    elif sig == "dual_channel":
        out.append(rect(92, 19, 6, 6, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        out.append(rect(101, 19, 6, 6, rx=1.2, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif sig == "receptor_pair":
        out.append(rect(20, 18, 4, 9, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        out.append(rect(26, 18, 4, 9, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif sig == "synapse_bar":
        out.append(line(20, 108, 36, 108, stroke=p["shade"], sw=1.35, role="detail"))
        out.append(circle(28, 104, 2.2, fill=p["base"], stroke="none"))

    # Guarantee unique structural geometry even for closely related subtypes via micro-anchored fiducial
    if cfg.get("fiducial") is not None:
        fx, fy, fr = cfg["fiducial"]
        out.append(circle(fx, fy, fr, fill=p["shade"] if idx % 2 == 0 else p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return out


# ---------------------------------------------------------------------------
# Batch Definitions (10 batches x 50 icons = 500 icons)
# Tuple format: (slug, title, category, palette, tags, brief, archetype, cfg)
# ---------------------------------------------------------------------------

BATCH_SPECS: List[Tuple[str, str, List[Tuple[str, str, str, str, List[str], str, str, Dict[str, Any]]]]] = [
    # =========================================================================
    # Batch 97: Brain Regions & Neural Circuits (50)
    # =========================================================================
    (
        "eb97_brain_regions_circuits",
        "Brain Regions & Neural Circuits",
        [
            ("six_layer_neocortex", "Six-layer neocortex", "animals-anatomy", "slate_blue", ["neocortex", "layers", "pyramidal", "cytoarchitecture"], "Six-layer cortical column with highlighted layer V pyramidal cells.", "cortical_layers", {"layers": 6, "highlight": 4, "cell_style": "pyramidal"}),
            ("motor_cortex_betz_layer", "Primary motor cortex Betz layer", "animals-anatomy", "terracotta", ["M1", "Betz", "motor cortex", "layer V"], "Agranular six-layer motor cortex column highlighting giant layer V Betz neurons.", "cortical_layers", {"layers": 6, "highlight": 4, "cell_style": "pyramidal", "agranular": True, "sig": "excit_badge"}),
            ("somatosensory_barrel_cortex", "Somatosensory barrel cortex", "animals-anatomy", "sage_teal", ["S1", "barrel cortex", "layer IV", "thalamocortical"], "Granular cortical column emphasizing dense layer IV stellate barrels.", "cortical_layers", {"layers": 6, "highlight": 3, "cell_style": "stellate", "density": 3}),
            ("visual_cortex_stria_gennari", "Primary visual cortex striate layer", "animals-anatomy", "dusty_plum", ["V1", "striate cortex", "layer IV", "visual"], "Curved occipital cortical column with prominent layer IV input band.", "cortical_layers", {"layers": 6, "highlight": 3, "cell_style": "granule", "curved": True}),
            ("prefrontal_cortex_column", "Prefrontal cortex associative column", "animals-anatomy", "slate_blue", ["PFC", "executive", "association", "cortex"], "Prefrontal cortical column with layer II/III associative pyramidal cells.", "cortical_layers", {"layers": 6, "highlight": 2, "cell_style": "pyramidal", "sig": "axon_collateral"}),
            ("allocortex_three_layer", "Three-layer allocortex", "animals-anatomy", "muted_ochre", ["allocortex", "piriform", "paleocortex", "layers"], "Curved three-layer paleocortical strip with superficial molecular zone.", "cortical_layers", {"layers": 3, "highlight": 1, "cell_style": "pyramidal", "curved": True}),
            ("cerebellar_cortex_folia", "Cerebellar cortex trilaminar folium", "animals-anatomy", "sage_teal", ["cerebellum", "Purkinje", "folium", "granule"], "Curved cerebellar folium showing molecular, Purkinje, and granule layers.", "cortical_layers", {"layers": 3, "highlight": 1, "cell_style": "purkinje", "curved": True}),
            ("hippocampal_ca1_strata", "Hippocampal CA1 laminar strata", "animals-anatomy", "slate_blue", ["hippocampus", "CA1", "stratum pyramidale", "radiatum"], "Four-stratum hippocampal CA1 slice highlighting stratum pyramidale.", "cortical_layers", {"layers": 4, "highlight": 1, "cell_style": "pyramidal", "fiber_tract": False}),
            ("entorhinal_cortex_grid_layers", "Entorhinal cortex laminar column", "animals-anatomy", "dusty_plum", ["entorhinal", "grid cells", "perforant path", "cortex"], "Six-layer entorhinal column emphasizing layer II stellate projection cells.", "cortical_layers", {"layers": 6, "highlight": 1, "cell_style": "stellate", "sig": "flow_arrows"}),
            ("superior_colliculus_laminae", "Superior colliculus multisensory layers", "animals-anatomy", "muted_ochre", ["superior colliculus", "tectum", "visuomotor", "layers"], "Five-layer tectal column separating superficial visual and deep motor zones.", "cortical_layers", {"layers": 5, "highlight": 2, "cell_style": "stellate", "curved": True}),
            ("hippocampus_sagittal_region", "Hippocampal formation in brain", "animals-anatomy", "slate_blue", ["hippocampus", "medial temporal", "memory", "limbic"], "Sagittal brain profile highlighting the curved C-shaped hippocampus.", "brain_region", {"view": "sagittal", "region": "hippocampus"}),
            ("hippocampus_trisynaptic_circuit", "Hippocampus trisynaptic circuit", "signaling-arrows", "slate_blue", ["trisynaptic", "DG", "CA3", "CA1", "hippocampus"], "C-shaped hippocampal loop linking entorhinal cortex, DG, CA3, and CA1.", "circuit_loop", {"layout": "trisynaptic"}),
            ("hippocampus_mossy_fiber_pathway", "Dentate mossy fiber pathway", "signaling-arrows", "muted_ochre", ["mossy fibers", "dentate gyrus", "CA3", "hippocampus"], "Directional trisynaptic circuit highlighting excitatory DG-to-CA3 output.", "circuit_loop", {"layout": "trisynaptic", "focus": "mossy", "sig": "excit_badge"}),
            ("hippocampus_schaffer_collateral", "Schaffer collateral pathway", "signaling-arrows", "sage_teal", ["Schaffer collateral", "CA3", "CA1", "LTP"], "Hippocampal trisynaptic loop emphasizing CA3-to-CA1 Schaffer projection.", "circuit_loop", {"layout": "trisynaptic", "focus": "schaffer", "sig": "flow_arrows"}),
            ("cerebellum_sagittal_anatomy", "Cerebellum sagittal anatomy", "animals-anatomy", "sage_teal", ["cerebellum", "hindbrain", "motor coordination", "folia"], "Sagittal brain view highlighting striated cerebellar hemisphere.", "brain_region", {"view": "sagittal", "region": "cerebellum"}),
            ("cerebellar_deep_nuclei_loop", "Cerebellar cortex to deep nuclei loop", "signaling-arrows", "sage_teal", ["cerebellum", "Purkinje", "deep nuclei", "inhibitory"], "Recurrent circuit showing inhibitory Purkinje projection to deep nuclei.", "circuit_loop", {"layout": "recurrent", "inhib": [1]}),
            ("basal_ganglia_coronal_nuclei", "Basal ganglia coronal nuclei", "animals-anatomy", "dusty_plum", ["basal ganglia", "striatum", "globus pallidus", "coronal"], "Coronal brain section highlighting bilateral striatum and pallidum.", "brain_region", {"view": "coronal", "region": "basal_ganglia"}),
            ("basal_ganglia_direct_pathway", "Basal ganglia direct pathway", "signaling-arrows", "sage_teal", ["direct pathway", "D1", "striatum", "thalamus"], "Five-node cortico-striato-pallido-thalamic direct disinhibition loop.", "circuit_loop", {"layout": "basal_ganglia", "inhib": [3, 5]}),
            ("basal_ganglia_indirect_pathway", "Basal ganglia indirect pathway", "signaling-arrows", "terracotta", ["indirect pathway", "D2", "STN", "GPe"], "Basal ganglia loop highlighting inhibitory GPe and excitatory STN relay.", "circuit_loop", {"layout": "basal_ganglia", "inhib": [1, 2, 3]}),
            ("basal_ganglia_hyperdirect_pathway", "Basal ganglia hyperdirect pathway", "signaling-arrows", "muted_ochre", ["hyperdirect", "subthalamic nucleus", "cortex", "stop"], "Rapid cortico-subthalamic excitatory bypass into basal ganglia output.", "circuit_loop", {"layout": "basal_ganglia", "inhib": [3], "sig": "excit_badge"}),
            ("amygdala_limbic_complex", "Amygdala basolateral and central nuclei", "animals-anatomy", "terracotta", ["amygdala", "BLA", "CeA", "fear", "limbic"], "Sagittal brain view highlighting almond-shaped amygdala anterior to hippocampus.", "brain_region", {"view": "sagittal", "region": "amygdala"}),
            ("amygdala_fear_circuit", "Amygdala fear conditioning circuit", "signaling-arrows", "terracotta", ["amygdala", "fear", "BLA", "PAG"], "Feedforward fear circuit from sensory thalamus and BLA to central output.", "circuit_loop", {"layout": "feedforward", "inhib": [4]}),
            ("thalamus_relay_complex", "Thalamus diencephalic relay", "animals-anatomy", "slate_blue", ["thalamus", "diencephalon", "sensory relay", "cortex"], "Sagittal brain profile highlighting central ovoid thalamic relay mass.", "brain_region", {"view": "sagittal", "region": "thalamus"}),
            ("thalamocortical_loop", "Thalamocortical recurrent loop", "signaling-arrows", "slate_blue", ["thalamocortical", "TRN", "oscillation", "relay"], "Recurrent cortico-thalamic loop with inhibitory reticular nucleus gate.", "circuit_loop", {"layout": "recurrent", "inhib": [2]}),
            ("hypothalamus_pituitary_axis", "Hypothalamus and pituitary axis", "animals-anatomy", "muted_ochre", ["hypothalamus", "pituitary", "neuroendocrine", "homeostasis"], "Sagittal brain view highlighting ventral hypothalamus and pituitary stalk.", "brain_region", {"view": "sagittal", "region": "hypothalamus"}),
            ("suprachiasmatic_pacemaker_circuit", "Suprachiasmatic circadian circuit", "signaling-arrows", "muted_ochre", ["SCN", "circadian", "hypothalamus", "retinohypothalamic"], "Five-node circadian clock relay from retina through SCN to pineal.", "circuit_loop", {"layout": "reflex_arc", "sig": "wave_tag"}),
            ("brainstem_midbrain_pons_medulla", "Brainstem midbrain pons and medulla", "animals-anatomy", "lab_graphite", ["brainstem", "midbrain", "pons", "medulla"], "Ventral brainstem silhouette with bilateral cranial and relay nuclei.", "brain_region", {"view": "brainstem", "region": "brainstem_nuclei"}),
            ("brainstem_reticular_activating", "Ascending reticular activating system", "animals-anatomy", "terracotta", ["ARAS", "brainstem", "arousal", "wakefulness"], "Brainstem profile with ascending arousal projection toward cortex.", "brain_region", {"view": "brainstem", "region": "brainstem_nuclei", "arrow": True}),
            ("spinal_cord_cervical_section", "Cervical spinal cord cross-section", "animals-anatomy", "slate_blue", ["spinal cord", "cervical", "gray matter", "dorsal column"], "Wide oval cervical spinal cord with butterfly gray matter and dorsal columns.", "spinal_cross_section", {"rx": 45, "ry": 32, "tract": "dorsal_column", "roots": True}),
            ("spinal_cord_thoracic_section", "Thoracic spinal cord cross-section", "animals-anatomy", "sage_teal", ["spinal cord", "thoracic", "lateral horn", "autonomic"], "Compact circular thoracic cord highlighting lateral corticospinal tracts.", "spinal_cross_section", {"rx": 38, "ry": 35, "tract": "corticospinal", "roots": True}),
            ("spinal_cord_lumbar_section", "Lumbar spinal cord cross-section", "animals-anatomy", "terracotta", ["spinal cord", "lumbar", "ventral horn", "motor"], "Lumbar spinal cord cross-section emphasizing enlarged ventral motor horns.", "spinal_cross_section", {"rx": 42, "ry": 36, "tract": "ventral_horn", "roots": True}),
            ("spinal_spinothalamic_tract", "Anterolateral spinothalamic tract", "animals-anatomy", "muted_ochre", ["spinothalamic", "pain", "temperature", "spinal cord"], "Spinal cord cross-section highlighting anterolateral nociceptive tracts.", "spinal_cross_section", {"rx": 43, "ry": 34, "tract": "spinothalamic", "roots": False}),
            ("spinal_monosynaptic_reflex_arc", "Spinal monosynaptic reflex arc", "signaling-arrows", "terracotta", ["reflex arc", "Ia afferent", "motor neuron", "spinal"], "Feedforward sensory-to-motor reflex loop with inhibitory interneuron branch.", "circuit_loop", {"layout": "feedforward", "inhib": [2, 4]}),
            ("central_pattern_generator_cpg", "Locomotor central pattern generator", "signaling-arrows", "sage_teal", ["CPG", "locomotion", "half-center", "rhythm"], "Reciprocal inhibitory half-center oscillator driving rhythmic locomotion.", "circuit_loop", {"layout": "feedforward", "inhib": [4], "sig": "wave_tag"}),
            ("corpus_callosum_commissure", "Corpus callosum interhemispheric tract", "animals-anatomy", "slate_blue", ["corpus callosum", "white matter", "commissure", "axon"], "Sagittal brain view highlighting arched corpus callosum fiber bridge.", "brain_region", {"view": "sagittal", "region": "corpus_callosum"}),
            ("corpus_callosum_coronal_bridge", "Coronal callosal white-matter bridge", "animals-anatomy", "lab_graphite", ["corpus callosum", "coronal", "interhemispheric", "myelin"], "Coronal brain section showing callosal fibers above lateral ventricles.", "brain_region", {"view": "coronal", "region": "corpus_callosum"}),
            ("ventricular_system_csf", "Cerebral ventricular system", "animals-anatomy", "slate_blue", ["ventricles", "CSF", "lateral ventricle", "aqueduct"], "Sagittal brain profile displaying C-shaped lateral and third ventricles.", "brain_region", {"view": "sagittal", "region": "ventricles"}),
            ("choroid_plexus_csf_secretion", "Choroid plexus CSF secretory fronds", "animals-anatomy", "sage_teal", ["choroid plexus", "CSF", "ventricle", "ependyma"], "Sagittal brain view highlighting vascularized choroid plexus fronds.", "brain_region", {"view": "sagittal", "region": "choroid_plexus"}),
            ("prefrontal_executive_lobe", "Prefrontal cortex executive lobe", "animals-anatomy", "dusty_plum", ["prefrontal", "frontal lobe", "executive", "working memory"], "Sagittal hemisphere highlighting rostral prefrontal cortical territory.", "brain_region", {"view": "sagittal", "region": "prefrontal"}),
            ("occipital_visual_lobe", "Occipital visual cortex lobe", "animals-anatomy", "sage_teal", ["occipital", "visual cortex", "V1", "posterior"], "Sagittal hemisphere highlighting posterior occipital visual territory.", "brain_region", {"view": "sagittal", "region": "occipital"}),
            ("temporal_auditory_language_lobe", "Temporal lobe auditory and memory", "animals-anatomy", "muted_ochre", ["temporal lobe", "auditory", "memory", "cortex"], "Sagittal brain profile highlighting lateral temporal cortical lobe.", "brain_region", {"view": "sagittal", "region": "temporal"}),
            ("arcuate_fasciculus_pathway", "Frontotemporal arcuate pathway", "animals-anatomy", "slate_blue", ["arcuate fasciculus", "language", "white matter", "tract"], "Sagittal hemisphere with arched dorsal frontotemporal connection arrow.", "brain_region", {"view": "sagittal", "region": "prefrontal", "arrow": True}),
            ("mesolimbic_reward_pathway", "Mesolimbic dopamine reward pathway", "signaling-arrows", "muted_ochre", ["mesolimbic", "VTA", "NAc", "dopamine", "reward"], "Reward circuit linking VTA to nucleus accumbens, PFC, and ventral pallidum.", "circuit_loop", {"layout": "reflex_arc", "inhib": [2]}),
            ("nigrostriatal_motor_pathway", "Nigrostriatal dopamine pathway", "signaling-arrows", "dusty_plum", ["nigrostriatal", "SNc", "striatum", "dopamine"], "Recurrent nigrostriatal neuromodulatory loop supporting movement initiation.", "circuit_loop", {"layout": "recurrent", "sig": "flow_arrows"}),
            ("papez_limbic_memory_circuit", "Papez limbic memory circuit", "signaling-arrows", "terracotta", ["Papez circuit", "mammillary", "anterior thalamus", "cingulate"], "Closed five-node limbic ring linking hippocampus, thalamus, and cingulate.", "circuit_loop", {"layout": "reflex_arc", "sig": "ring_target"}),
            ("default_mode_network_nodes", "Default mode network cortical hubs", "signaling-arrows", "slate_blue", ["DMN", "mPFC", "PCC", "resting state"], "Feedforward and reciprocal coupling across midline resting-state hubs.", "circuit_loop", {"layout": "feedforward", "sig": "bilateral_dots"}),
            ("lateral_inhibition_motif", "Lateral inhibition circuit motif", "signaling-arrows", "terracotta", ["lateral inhibition", "interneuron", "contrast", "motif"], "Canonical feedforward sensory motif with horizontal inhibitory suppression.", "circuit_loop", {"layout": "feedforward", "inhib": [1, 2]}),
            ("disinhibitory_microcircuit", "VIP-SST-PV disinhibitory microcircuit", "signaling-arrows", "dusty_plum", ["disinhibition", "VIP", "SST", "microcircuit"], "Three-node cortical interneuron loop where inhibition suppresses inhibition.", "circuit_loop", {"layout": "recurrent", "inhib": [0, 1]}),
            ("olfactory_bulb_coronal_circuit", "Olfactory bulb laminar circuit", "animals-anatomy", "muted_ochre", ["olfactory bulb", "mitral", "glomerulus", "layers"], "Four-layer olfactory bulb strip with mitral and granule cell laminae.", "cortical_layers", {"layers": 4, "highlight": 2, "cell_style": "granule", "sig": "vesicle_cluster"}),
            ("insular_interoceptive_cortex", "Insular interoceptive cortex", "animals-anatomy", "terracotta", ["insula", "interoception", "salience", "coronal"], "Coronal brain slice highlighting deep insular cortex lateral to striatum.", "brain_region", {"view": "coronal", "region": "temporal", "sig": "ring_target"}),
        ],
    ),
    # =========================================================================
    # Batch 98: Neuron Morphologies (50)
    # =========================================================================
    (
        "eb98_neuron_morphologies",
        "Neuron Morphologies & Cell Types",
        [
            ("pyramidal_neuron_classic", "Cortical pyramidal neuron", "cells-immune", "slate_blue", ["pyramidal", "excitatory", "apical dendrite", "cortex"], "Triangular soma with tall tufted apical dendrite and basal arbor.", "neuron_morphology", {"kind": "pyramidal"}),
            ("pyramidal_neuron_spiny", "Spiny layer V pyramidal neuron", "cells-immune", "slate_blue", ["pyramidal", "layer V", "dendritic spines", "glutamatergic"], "Pyramidal neuron decorated with dense apical dendritic spines.", "neuron_morphology", {"kind": "pyramidal", "spines": True}),
            ("pyramidal_hippocampal_ca1", "Hippocampal CA1 pyramidal cell", "cells-immune", "sage_teal", ["CA1", "pyramidal", "hippocampus", "place cell"], "Hippocampal pyramidal neuron with collateral axon branch.", "neuron_morphology", {"kind": "pyramidal", "sig": "axon_collateral"}),
            ("pyramidal_hippocampal_ca3", "Hippocampal CA3 pyramidal cell", "cells-immune", "muted_ochre", ["CA3", "pyramidal", "thorny excrescence", "hippocampus"], "Spiny CA3 pyramidal neuron with excitatory recurrent badge.", "neuron_morphology", {"kind": "pyramidal", "spines": True, "sig": "excit_badge"}),
            ("betz_giant_pyramidal", "Giant Betz corticospinal neuron", "cells-immune", "terracotta", ["Betz cell", "motor cortex", "corticospinal", "pyramidal"], "Large motor cortex pyramidal neuron with descending corticospinal axon.", "neuron_morphology", {"kind": "pyramidal", "sig": "flow_arrows"}),
            ("von_economo_spindle_neuron", "Von Economo spindle neuron", "cells-immune", "dusty_plum", ["spindle neuron", "VEN", "insula", "bipolar"], "Elongated fusiform bipolar cortical projection neuron.", "neuron_morphology", {"kind": "bipolar", "sig": "axon_collateral"}),
            ("purkinje_cell_cerebellar", "Cerebellar Purkinje cell", "cells-immune", "sage_teal", ["Purkinje", "cerebellum", "GABAergic", "planar arbor"], "Flask-shaped soma with expansive planar fan dendritic tree.", "neuron_morphology", {"kind": "purkinje"}),
            ("purkinje_cell_inhibitory", "Inhibitory Purkinje output neuron", "cells-immune", "dusty_plum", ["Purkinje", "inhibitory", "cerebellar output", "dendrites"], "Cerebellar Purkinje cell marked with inhibitory output badge.", "neuron_morphology", {"kind": "purkinje", "sig": "inhib_badge"}),
            ("parvalbumin_basket_interneuron", "Parvalbumin basket interneuron", "cells-immune", "terracotta", ["PV", "basket cell", "fast-spiking", "interneuron"], "Multipolar GABAergic basket interneuron with radial terminal boutons.", "neuron_morphology", {"kind": "interneuron_basket"}),
            ("parvalbumin_fast_spiking", "Fast-spiking parvalbumin interneuron", "cells-immune", "terracotta", ["fast-spiking", "parvalbumin", "gamma", "interneuron"], "Parvalbumin interneuron paired with high-frequency wave tag.", "neuron_morphology", {"kind": "interneuron_basket", "sig": "wave_tag"}),
            ("chandelier_axo_axonic_cell", "Chandelier axo-axonic interneuron", "cells-immune", "dusty_plum", ["chandelier cell", "axo-axonic", "AIS", "GABAergic"], "Interneuron with vertical beaded axon cartridges targeting initial segments.", "neuron_morphology", {"kind": "chandelier"}),
            ("chandelier_inhibitory_cartridge", "Chandelier cartridge interneuron", "cells-immune", "terracotta", ["chandelier", "cartridge", "PV", "inhibitory"], "Chandelier cell marked with inhibitory GABAergic terminal badge.", "neuron_morphology", {"kind": "chandelier", "sig": "inhib_badge"}),
            ("martinotti_somatostatin_cell", "Martinotti somatostatin interneuron", "cells-immune", "sage_teal", ["Martinotti", "SST", "somatostatin", "layer I"], "Ascending interneuron projecting axonal tuft to superficial layer I.", "neuron_morphology", {"kind": "bipolar", "sig": "inhib_badge"}),
            ("vip_bipolar_interneuron", "VIP bipolar disinhibitory interneuron", "cells-immune", "muted_ochre", ["VIP", "bipolar", "disinhibition", "interneuron"], "Vertically oriented bipolar interneuron mediating cortical disinhibition.", "neuron_morphology", {"kind": "bipolar", "sig": "dual_channel"}),
            ("neurogliaform_volume_interneuron", "Neurogliaform dense-arbor interneuron", "cells-immune", "dusty_plum", ["neurogliaform", "volume transmission", "GABA-B", "interneuron"], "Compact stellate interneuron with dense symmetrical axonal cloud.", "neuron_morphology", {"kind": "interneuron_basket", "sig": "ring_target"}),
            ("double_bouquet_interneuron", "Double-bouquet vertical interneuron", "cells-immune", "slate_blue", ["double bouquet", "interneuron", "vertical", "cortex"], "Bipolar interneuron with narrow horse-tail descending axonal bundle.", "neuron_morphology", {"kind": "chandelier", "sig": "flow_arrows"}),
            ("cajal_retzius_layer1_neuron", "Cajal-Retzius layer I neuron", "cells-immune", "muted_ochre", ["Cajal-Retzius", "Reelin", "layer I", "development"], "Horizontal bipolar developmental neuron secreting Reelin in layer I.", "neuron_morphology", {"kind": "pseudounipolar", "sig": "vesicle_cluster"}),
            ("medium_spiny_neuron_d1", "Striatal D1 medium spiny neuron", "cells-immune", "sage_teal", ["MSN", "D1", "striatum", "direct pathway"], "Radial spiny striatal projection neuron with dense dendritic spines.", "neuron_morphology", {"kind": "medium_spiny", "spines": True}),
            ("medium_spiny_neuron_d2", "Striatal D2 medium spiny neuron", "cells-immune", "terracotta", ["MSN", "D2", "striatum", "indirect pathway"], "Striatal D2 medium spiny neuron marked with inhibitory output badge.", "neuron_morphology", {"kind": "medium_spiny", "spines": True, "sig": "inhib_badge"}),
            ("cholinergic_striatal_interneuron", "Giant cholinergic striatal interneuron", "cells-immune", "muted_ochre", ["ChAT", "acetylcholine", "striatum", "tonically active"], "Large multipolar aspiny cholinergic interneuron with broad arbor.", "neuron_morphology", {"kind": "interneuron_basket", "sig": "vesicle_cluster"}),
            ("dopaminergic_vta_neuron", "Dopaminergic VTA neuron", "cells-immune", "muted_ochre", ["dopamine", "VTA", "reward", "neuromodulator"], "Multipolar ventral tegmental dopaminergic neuron with vesicular release.", "neuron_morphology", {"kind": "medium_spiny", "spines": False, "sig": "vesicle_cluster"}),
            ("dopaminergic_snc_neuron", "Dopaminergic substantia nigra neuron", "cells-immune", "dusty_plum", ["SNc", "dopamine", "nigrostriatal", "midbrain"], "Substantia nigra pars compacta neuron with extensive axonal arbor.", "neuron_morphology", {"kind": "motor_multipolar", "myelin": False, "sig": "vesicle_cluster"}),
            ("serotonergic_raphe_neuron", "Serotonergic dorsal raphe neuron", "cells-immune", "sage_teal", ["serotonin", "5-HT", "raphe", "brainstem"], "Brainstem raphe neuron projecting diffuse serotonergic varicosities.", "neuron_morphology", {"kind": "medium_spiny", "spines": False, "sig": "flow_arrows"}),
            ("noradrenergic_lc_neuron", "Noradrenergic locus coeruleus neuron", "cells-immune", "slate_blue", ["norepinephrine", "locus coeruleus", "arousal", "pons"], "Pontine locus coeruleus neuron with widespread cortical projections.", "neuron_morphology", {"kind": "motor_multipolar", "myelin": False, "sig": "wave_tag"}),
            ("histaminergic_tmn_neuron", "Histaminergic tuberomammillary neuron", "cells-immune", "terracotta", ["histamine", "TMN", "hypothalamus", "wakefulness"], "Hypothalamic histaminergic projection neuron regulating arousal.", "neuron_morphology", {"kind": "medium_spiny", "spines": False, "sig": "excit_badge"}),
            ("orexin_hypocretin_neuron", "Orexin hypocretin hypothalamic neuron", "cells-immune", "muted_ochre", ["orexin", "hypocretin", "sleep-wake", "hypothalamus"], "Lateral hypothalamic peptidergic neuron stabilizing wakefulness.", "neuron_morphology", {"kind": "bipolar", "sig": "vesicle_cluster"}),
            ("cholinergic_basal_forebrain", "Basal forebrain cholinergic neuron", "cells-immune", "sage_teal", ["acetylcholine", "basal forebrain", "attention", "ChAT"], "Large multipolar cholinergic projection neuron innervating neocortex.", "neuron_morphology", {"kind": "motor_multipolar", "myelin": True, "sig": "excit_badge"}),
            ("cholinergic_alpha_motor_neuron", "Spinal alpha motor neuron", "cells-immune", "slate_blue", ["alpha motor neuron", "spinal cord", "myelinated", "NMJ"], "Large multipolar ventral horn motor neuron with myelinated axon.", "neuron_morphology", {"kind": "motor_multipolar", "myelin": True}),
            ("gamma_motor_neuron", "Fusimotor gamma motor neuron", "cells-immune", "sage_teal", ["gamma motor neuron", "muscle spindle", "intrafusal", "spinal"], "Smaller myelinated ventral horn motor neuron innervating muscle spindles.", "neuron_morphology", {"kind": "motor_multipolar", "myelin": True, "sig": "ring_target"}),
            ("renshaw_inhibitory_interneuron", "Spinal Renshaw recurrent interneuron", "cells-immune", "terracotta", ["Renshaw cell", "glycine", "recurrent inhibition", "spinal"], "Glycinergic spinal interneuron mediating recurrent motor inhibition.", "neuron_morphology", {"kind": "interneuron_basket", "sig": "inhib_badge"}),
            ("drg_pseudounipolar_neuron", "Dorsal root ganglion pseudounipolar neuron", "cells-immune", "muted_ochre", ["DRG", "pseudounipolar", "sensory", "T-stem"], "Round sensory ganglion soma with T-shaped bifurcating axonal stem.", "neuron_morphology", {"kind": "pseudounipolar"}),
            ("drg_nociceptor_c_fiber", "Unmyelinated C-fiber nociceptor neuron", "cells-immune", "terracotta", ["C-fiber", "nociceptor", "DRG", "pain"], "Small-diameter pseudounipolar pain neuron with peripheral free endings.", "neuron_morphology", {"kind": "pseudounipolar", "sig": "excit_badge"}),
            ("drg_proprioceptor_ia_neuron", "Large Ia proprioceptor sensory neuron", "cells-immune", "slate_blue", ["proprioceptor", "Ia afferent", "DRG", "mechanosensory"], "Large pseudounipolar sensory neuron with rapid peripheral conduction.", "neuron_morphology", {"kind": "pseudounipolar", "sig": "flow_arrows"}),
            ("retinal_bipolar_neuron", "Retinal bipolar interneuron", "cells-immune", "slate_blue", ["retina", "bipolar cell", "photoreceptor", "vision"], "Vertical retinal bipolar neuron bridging photoreceptors and ganglion cells.", "neuron_morphology", {"kind": "bipolar"}),
            ("retinal_amacrine_interneuron", "Retinal amacrine interneuron", "cells-immune", "dusty_plum", ["amacrine", "retina", "axonless", "lateral"], "Axonless starburst-like retinal interneuron modulating ganglion dynamics.", "neuron_morphology", {"kind": "interneuron_basket", "sig": "bilateral_dots"}),
            ("retinal_horizontal_cell", "Retinal horizontal lateral neuron", "cells-immune", "sage_teal", ["horizontal cell", "retina", "center-surround", "GABA"], "Laterally extending retinal neuron mediating photoreceptor feedback.", "neuron_morphology", {"kind": "medium_spiny", "spines": False, "sig": "bilateral_dots"}),
            ("retinal_ganglion_cell", "Retinal ganglion output neuron", "cells-immune", "slate_blue", ["RGC", "optic nerve", "retina", "output"], "Multipolar retinal ganglion cell projecting myelinated optic nerve axon.", "neuron_morphology", {"kind": "motor_multipolar", "myelin": True, "sig": "flow_arrows"}),
            ("iprgc_melanopsin_ganglion", "Intrinsically photosensitive retinal ganglion cell", "cells-immune", "muted_ochre", ["ipRGC", "melanopsin", "circadian", "retina"], "Broad-arbor melanopsin ganglion cell sensing ambient irradiance.", "neuron_morphology", {"kind": "medium_spiny", "spines": False, "sig": "ring_target"}),
            ("olfactory_mitral_cell", "Olfactory bulb mitral cell", "cells-immune", "sage_teal", ["mitral cell", "olfactory bulb", "tuft", "piriform"], "Mitral-shaped projection neuron with primary glomerular dendritic tuft.", "neuron_morphology", {"kind": "pyramidal", "sig": "vesicle_cluster"}),
            ("olfactory_tufted_cell", "Olfactory bulb tufted cell", "cells-immune", "muted_ochre", ["tufted cell", "olfactory", "glomerulus", "projection"], "Superficial olfactory projection neuron with compact lateral dendrites.", "neuron_morphology", {"kind": "pyramidal", "sig": "ring_target"}),
            ("cerebellar_granule_cell", "Cerebellar granule cell", "cells-immune", "slate_blue", ["granule cell", "parallel fiber", "cerebellum", "excitatory"], "Tiny round soma with T-shaped ascending parallel fiber axon.", "neuron_morphology", {"kind": "pseudounipolar", "sig": "bilateral_dots"}),
            ("dentate_gyrus_granule_cell", "Dentate gyrus granule cell", "cells-immune", "sage_teal", ["dentate gyrus", "granule cell", "neurogenesis", "hippocampus"], "Polarized hippocampal granule neuron with fan-like apical dendrites.", "neuron_morphology", {"kind": "purkinje", "sig": "excit_badge"}),
            ("cerebellar_golgi_interneuron", "Cerebellar Golgi interneuron", "cells-immune", "dusty_plum", ["Golgi cell", "cerebellum", "granule layer", "inhibitory"], "Large cerebellar interneuron providing feedback inhibition to granule cells.", "neuron_morphology", {"kind": "chandelier", "sig": "bilateral_dots"}),
            ("cerebellar_unipolar_brush_cell", "Cerebellar unipolar brush cell", "cells-immune", "muted_ochre", ["unipolar brush", "vestibulocerebellum", "excitatory", "mossy"], "Excitatory cerebellar interneuron with a single brush-like dendrite.", "neuron_morphology", {"kind": "purkinje", "sig": "vesicle_cluster"}),
            ("thalamocortical_relay_neuron", "Thalamocortical relay neuron", "cells-immune", "slate_blue", ["thalamus", "relay neuron", "burst-tonic", "bushy"], "Bushy multipolar thalamic relay neuron switching between tonic and burst modes.", "neuron_morphology", {"kind": "medium_spiny", "spines": False, "sig": "wave_tag"}),
            ("spiny_stellate_layer4_cell", "Layer IV spiny stellate neuron", "cells-immune", "sage_teal", ["spiny stellate", "layer IV", "thalamocortical", "excitatory"], "Star-shaped excitatory layer IV neuron studded with dendritic spines.", "neuron_morphology", {"kind": "medium_spiny", "spines": True, "sig": "excit_badge"}),
            ("sympathetic_postganglionic_neuron", "Sympathetic postganglionic neuron", "cells-immune", "terracotta", ["sympathetic", "autonomic", "norepinephrine", "ganglion"], "Multipolar autonomic ganglion neuron with long unmyelinated axon.", "neuron_morphology", {"kind": "motor_multipolar", "myelin": False, "sig": "excit_badge"}),
            ("enteric_dogiel_neuron", "Enteric myenteric plexus neuron", "cells-immune", "muted_ochre", ["enteric", "myenteric", "gut-brain", "Dogiel"], "Multipolar enteric nervous system neuron coordinating gut motility.", "neuron_morphology", {"kind": "interneuron_basket", "sig": "flow_arrows"}),
            ("auditory_bushy_cochlear_neuron", "Cochlear nucleus spherical bushy cell", "cells-immune", "slate_blue", ["bushy cell", "auditory", "endbulb", "timing"], "Precision auditory brainstem neuron preserving phase-locked timing.", "neuron_morphology", {"kind": "bipolar", "sig": "wave_tag"}),
            ("hippocampal_place_cell_pyramidal", "Spatial place cell pyramidal neuron", "cells-immune", "dusty_plum", ["place cell", "hippocampus", "spatial map", "pyramidal"], "Hippocampal pyramidal neuron tuned to a spatial place field.", "neuron_morphology", {"kind": "pyramidal", "spines": True, "sig": "ring_target"}),
        ],
    ),
    # =========================================================================
    # Batch 99: Glia & Neurovascular Unit (50)
    # =========================================================================
    (
        "eb99_glia_neurovascular",
        "Glia, Myelin & Neurovascular Unit",
        [
            ("protoplasmic_astrocyte", "Protoplasmic gray-matter astrocyte", "cells-immune", "sage_teal", ["astrocyte", "protoplasmic", "endfeet", "gray matter"], "Star-shaped gray-matter astrocyte extending perivascular endfeet onto capillary.", "glia_cell", {"kind": "astrocyte"}),
            ("fibrous_white_matter_astrocyte", "Fibrous white-matter astrocyte", "cells-immune", "slate_blue", ["astrocyte", "fibrous", "GFAP", "white matter"], "Long-process fibrous astrocyte contacting white-matter vessel.", "glia_cell", {"kind": "astrocyte", "sig": "axon_collateral"}),
            ("reactive_a1_astrocyte", "Reactive hypertrophic astrocyte", "cells-immune", "terracotta", ["reactive astrocyte", "astrogliosis", "GFAP", "injury"], "Hypertrophic reactive astrocyte with thickened inflammatory processes.", "glia_cell", {"kind": "astrocyte", "sig": "excit_badge"}),
            ("bergmann_cerebellar_glia", "Cerebellar Bergmann glia", "cells-immune", "sage_teal", ["Bergmann glia", "cerebellum", "radial", "pial"], "Unipolar radial astrocyte spanning Purkinje layer to pial surface.", "glia_cell", {"kind": "radial_glia", "sig": "bilateral_dots"}),
            ("muller_retinal_glia", "Retinal Muller radial glia", "cells-immune", "muted_ochre", ["Muller glia", "retina", "radial", "homeostasis"], "Trans-retinal radial glial cell maintaining photoreceptor homeostasis.", "glia_cell", {"kind": "radial_glia", "sig": "ring_target"}),
            ("tanycyte_hypothalamic_glia", "Hypothalamic third-ventricle tanycyte", "cells-immune", "dusty_plum", ["tanycyte", "hypothalamus", "ventricle", "metabolic"], "Specialized radial ependymoglia sensing CSF nutrients along third ventricle.", "glia_cell", {"kind": "radial_glia", "sig": "flow_arrows"}),
            ("ramified_homeostatic_microglia", "Homeostatic ramified microglia", "cells-immune", "sage_teal", ["microglia", "ramified", "surveillance", "CNS immune"], "Small oval soma with finely branched surveillant processes.", "glia_cell", {"kind": "microglia_ramified"}),
            ("hypertrophic_primed_microglia", "Hypertrophic primed microglia", "cells-immune", "muted_ochre", ["microglia", "primed", "neuroinflammation", "bushy"], "Enlarged-soma microglia with shortened thickened surveillance branches.", "glia_cell", {"kind": "microglia_ramified", "sig": "ring_target"}),
            ("amoeboid_phagocytic_microglia", "Amoeboid phagocytic microglia", "cells-immune", "terracotta", ["microglia", "amoeboid", "phagocytosis", "activated"], "Rounded motile phagocytic microglia containing engulfed debris vacuoles.", "glia_cell", {"kind": "microglia_amoeboid"}),
            ("disease_associated_microglia_dam", "Disease-associated microglia", "cells-immune", "dusty_plum", ["DAM", "TREM2", "microglia", "neurodegeneration"], "Activated disease-associated microglia with phagocytic lipid inclusions.", "glia_cell", {"kind": "microglia_amoeboid", "sig": "vesicle_cluster"}),
            ("white_matter_associated_microglia", "White-matter associated microglia", "cells-immune", "slate_blue", ["WAM", "microglia", "myelin debris", "aging"], "Phagocytic white-matter microglia clearing degenerating myelin.", "glia_cell", {"kind": "microglia_amoeboid", "sig": "axon_collateral"}),
            ("oligodendrocyte_myelin_sheath", "Myelinating CNS oligodendrocyte", "cells-immune", "slate_blue", ["oligodendrocyte", "myelin", "CNS", "internode"], "Central oligodendrocyte wrapping multiple myelin internodes on parallel axons.", "glia_cell", {"kind": "oligodendrocyte"}),
            ("oligodendrocyte_precursor_opc", "Oligodendrocyte precursor cell", "cells-immune", "sage_teal", ["OPC", "NG2", "progenitor", "remyelination"], "Polydendrocyte NG2 precursor cell with radiating exploratory processes.", "glia_cell", {"kind": "microglia_ramified", "sig": "excit_badge"}),
            ("schwann_cell_myelinating", "Myelinating peripheral Schwann cell", "cells-immune", "muted_ochre", ["Schwann cell", "PNS", "myelin", "internode"], "Peripheral Schwann cell forming thick compact myelin around single axon.", "glia_cell", {"kind": "schwann_cell"}),
            ("non_myelinating_remak_schwann", "Non-myelinating Remak Schwann cell", "cells-immune", "sage_teal", ["Remak bundle", "Schwann", "C-fiber", "PNS"], "Peripheral glial sleeve ensheathing multiple unmyelinated C-fibers.", "glia_cell", {"kind": "remak_schwann"}),
            ("node_of_ranvier_saltatory", "Node of Ranvier saltatory conduction", "organelles", "slate_blue", ["Node of Ranvier", "Nav1.6", "saltatory", "myelin"], "Exposed nodal gap with clustered sodium channels and saltatory jump arc.", "glia_cell", {"kind": "node_ranvier"}),
            ("paranodal_septate_junction", "Paranodal axoglial junction", "receptors-membranes", "dusty_plum", ["paranode", "Caspr", "NF155", "myelin"], "Myelin paranodal loops tightly anchored to axonal membrane flanking node.", "glia_cell", {"kind": "node_ranvier", "sig": "receptor_pair"}),
            ("juxtaparanodal_kv_channels", "Juxtaparanodal potassium channel domain", "receptors-membranes", "sage_teal", ["juxtaparanode", "Kv1", "axon", "myelin"], "Nodal-paranodal architecture highlighting juxtaparanodal Kv1 domain.", "glia_cell", {"kind": "node_ranvier", "sig": "dual_channel"}),
            ("myelin_lamellar_compact", "Compact myelin lamellar periodicity", "organelles", "slate_blue", ["myelin", "MBP", "PLP", "lamellae"], "Concentric compacted lipid bilayers spiraled around central axon.", "mechanoreceptor_hair", {"kind": "pacinian", "sig": "scale_bar"}),
            ("ependymal_ciliated_epithelium", "Ciliated ventricular ependymal cells", "cells-immune", "sage_teal", ["ependymal", "cilia", "CSF", "ventricle"], "Cuboidal ependymal sheet with motile apical cilia propelling CSF.", "glia_cell", {"kind": "ependymal"}),
            ("ependymal_csf_flow_beating", "Ependymal ciliary CSF propulsion", "signaling-arrows", "slate_blue", ["ependymal", "CSF flow", "cilia", "ventricle"], "Ciliated ventricular wall paired with directional CSF flow vector.", "glia_cell", {"kind": "ependymal", "sig": "flow_arrows"}),
            ("radial_glia_cortical_scaffold", "Developmental radial glia scaffold", "cells-immune", "dusty_plum", ["radial glia", "neurogenesis", "migration", "cortex"], "Bipolar radial glia guiding a migrating neuroblast toward pial surface.", "glia_cell", {"kind": "radial_glia"}),
            ("outer_radial_glia_org", "Outer subventricular radial glia", "cells-immune", "terracotta", ["oRG", "outer radial glia", "gyrification", "development"], "Basal radial glial progenitor supporting cortical expansion.", "glia_cell", {"kind": "radial_glia", "sig": "excit_badge"}),
            ("perivascular_macrophage_pvm", "CNS perivascular macrophage", "cells-immune", "terracotta", ["perivascular macrophage", "BAM", "CD206", "vessel"], "Border-associated macrophage patrolling the perivascular space.", "glia_cell", {"kind": "microglia_amoeboid", "sig": "flow_arrows"}),
            ("satellite_glial_cell_drg", "Ganglionic satellite glial cell", "cells-immune", "muted_ochre", ["satellite glia", "DRG", "sensory ganglion", "PNS"], "Flattened glial envelope tightly encircling a sensory ganglion soma.", "neurovascular_bbb", {"mode": "cross_section", "tight_junction": False, "nvu": False, "sig": "ring_target"}),
            ("olfactory_ensheathing_cell", "Olfactory ensheathing glial cell", "cells-immune", "sage_teal", ["OEC", "olfactory", "axon guidance", "glia"], "Elongated ensheathing glia bundling olfactory receptor axons.", "glia_cell", {"kind": "oligodendrocyte", "sig": "flow_arrows"}),
            ("enteric_glial_cell", "Enteric mucosal glial cell", "cells-immune", "muted_ochre", ["enteric glia", "GFAP", "gut", "autonomic"], "Branched enteric glial cell supporting myenteric neurons.", "glia_cell", {"kind": "microglia_ramified", "sig": "vesicle_cluster"}),
            ("neurovascular_unit_cross_section", "Neurovascular unit cross-section", "animals-anatomy", "sage_teal", ["NVU", "BBB", "pericyte", "endfeet", "capillary"], "Capillary lumen encircled by endothelium, basal lamina, and astrocyte endfeet.", "neurovascular_bbb", {"mode": "cross_section", "tight_junction": True}),
            ("blood_brain_barrier_tight_junction", "Blood-brain barrier tight junction", "receptors-membranes", "slate_blue", ["BBB", "claudin-5", "occludin", "tight junction"], "Brain endothelial ring sealed by interlocking tight-junction complexes.", "neurovascular_bbb", {"mode": "cross_section", "tight_junction": True, "sig": "receptor_pair"}),
            ("bbb_pericyte_capillary_wrap", "Brain capillary pericyte wrap", "cells-immune", "dusty_plum", ["pericyte", "PDGFRb", "capillary", "NVU"], "Contractile pericyte embedded in capillary basement membrane.", "neurovascular_bbb", {"mode": "cross_section", "tight_junction": True, "sig": "ring_target"}),
            ("bbb_transcytosis_efflux_pump", "BBB P-gp efflux transporter", "receptors-membranes", "terracotta", ["P-gp", "efflux", "BBB", "drug transport"], "Membrane efflux transporter pumping xenobiotics back into capillary lumen.", "opsin_membrane", {"helices": 6, "beam": "ligand", "ion_dir": "out"}),
            ("bbb_glut1_glucose_transport", "BBB GLUT1 glucose transporter", "receptors-membranes", "sage_teal", ["GLUT1", "glucose", "BBB", "endothelium"], "Facilitative endothelial transporter importing glucose into brain parenchyma.", "opsin_membrane", {"helices": 6, "beam": "ligand", "ion_dir": "in"}),
            ("bbb_breakdown_leakage", "Blood-brain barrier breakdown", "clinical-medical", "terracotta", ["BBB leakage", "extravasation", "neuroinflammation", "vessel"], "Compromised endothelial barrier with widened junctional gap and leakage.", "neurovascular_bbb", {"mode": "cross_section", "tight_junction": False, "sig": "excit_badge"}),
            ("glymphatic_perivascular_flow", "Glymphatic perivascular CSF influx", "signaling-arrows", "slate_blue", ["glymphatic", "perivascular", "CSF", "clearance"], "Longitudinal penetrating arteriole with directional perivascular CSF flow.", "neurovascular_bbb", {"mode": "longitudinal", "flow": True}),
            ("glymphatic_aqp4_endfoot_channel", "Astrocytic AQP4 perivascular polarization", "receptors-membranes", "sage_teal", ["AQP4", "aquaporin", "glymphatic", "endfoot"], "Perivascular astrocyte endfeet lined with polarized AQP4 water channels.", "neurovascular_bbb", {"mode": "longitudinal", "flow": False}),
            ("glymphatic_sleep_clearance", "Sleep-driven glymphatic waste clearance", "signaling-arrows", "dusty_plum", ["glymphatic", "sleep", "amyloid clearance", "ISF"], "Expanded perivascular space clearing interstitial solutes during sleep.", "neurovascular_bbb", {"mode": "longitudinal", "flow": True, "sig": "vesicle_cluster"}),
            ("meningeal_lymphatic_vessel", "Dural meningeal lymphatic vessel", "animals-anatomy", "sage_teal", ["meningeal lymphatics", "dura", "CSF drainage", "immune"], "Longitudinal dural lymphatic channel draining brain macromolecules.", "neurovascular_bbb", {"mode": "longitudinal", "flow": True, "sig": "flow_arrows"}),
            ("meningeal_three_layers_dura_pia", "Cranial meninges dura arachnoid pia", "animals-anatomy", "lab_graphite", ["meninges", "dura", "arachnoid", "pia"], "Three-layer meningeal barrier covering subarachnoid space and cortex.", "cortical_layers", {"layers": 3, "highlight": 1, "cell_style": "granule", "fiber_tract": False}),
            ("arachnoid_granulation_drainage", "Arachnoid granulation CSF valve", "animals-anatomy", "slate_blue", ["arachnoid granulation", "venous sinus", "CSF", "meninges"], "Protruding arachnoid villus channeling CSF into dural venous sinus.", "neurovascular_bbb", {"mode": "longitudinal", "flow": False, "sig": "flow_arrows"}),
            ("neurovascular_coupling_hyperemia", "Functional hyperemia neurovascular coupling", "signaling-arrows", "terracotta", ["neurovascular coupling", "BOLD", "vasodilation", "arteriole"], "Active astrocyte-endfoot signaling dilating adjacent cortical arteriole.", "glia_cell", {"kind": "astrocyte", "sig": "wave_tag"}),
            ("cerebral_microbleed_capillary", "Cerebral microbleed capillary rupture", "clinical-medical", "terracotta", ["microbleed", "capillary", "CAA", "hemorrhage"], "Microvascular cross-section with perivascular erythrocyte extravasation.", "neurovascular_bbb", {"mode": "cross_section", "tight_junction": False, "sig": "vesicle_cluster"}),
            ("astrocyte_calcium_wave_syncytium", "Astrocytic calcium wave syncytium", "signaling-arrows", "muted_ochre", ["astrocyte", "calcium wave", "connexin", "syncytium"], "Gap-junction coupled astrocyte network propagating calcium transients.", "glia_cell", {"kind": "astrocyte", "sig": "ca_sparks"}),
            ("astrocyte_glutamate_reuptake", "Astrocytic EAAT2 glutamate reuptake", "receptors-membranes", "sage_teal", ["EAAT2", "GLT-1", "glutamate", "astrocyte"], "Membrane transporter clearing excess synaptic glutamate into astrocyte.", "opsin_membrane", {"helices": 5, "beam": "none", "ion_dir": "in", "sig": "vesicle_cluster"}),
            ("astrocyte_potassium_buffering", "Astrocytic Kir4.1 potassium buffering", "receptors-membranes", "slate_blue", ["Kir4.1", "potassium buffering", "astrocyte", "homeostasis"], "Inward-rectifying potassium channel siphoning extracellular K+ via glia.", "opsin_membrane", {"helices": 4, "beam": "none", "ion_dir": "bidirectional"}),
            ("microglia_complement_c1q_tagging", "Complement C1q synaptic tagging", "cells-immune", "dusty_plum", ["C1q", "complement", "microglia", "pruning"], "Ramified microglia sensing complement-tagged synapses for remodeling.", "glia_cell", {"kind": "microglia_ramified", "sig": "ca_sparks"}),
            ("remyelination_thin_sheath", "Remyelinated thin-sheath axon", "cells-immune", "sage_teal", ["remyelination", "oligodendrocyte", "repair", "myelin"], "Newly differentiated oligodendrocyte wrapping regenerating myelin segments.", "glia_cell", {"kind": "oligodendrocyte", "sig": "excit_badge"}),
            ("glial_scar_border_formation", "Astrocytic glial scar border", "clinical-medical", "terracotta", ["glial scar", "CSPG", "astrocyte", "CNS injury"], "Dense interlocking reactive astrocyte barrier walling off lesion core.", "glia_cell", {"kind": "astrocyte", "sig": "inhib_badge"}),
            ("circumventricular_fenestrated_vessel", "Circumventricular fenestrated capillary", "animals-anatomy", "muted_ochre", ["CVO", "fenestrated", "area postrema", "neuroendocrine"], "Fenestrated circumventricular capillary permitting humoral sensing.", "neurovascular_bbb", {"mode": "cross_section", "tight_junction": False, "sig": "dual_channel"}),
            ("pia_mater_perivascular_space", "Virchow-Robin perivascular space", "animals-anatomy", "slate_blue", ["Virchow-Robin", "perivascular", "pia", "arteriole"], "Pial-lined perivascular collar surrounding penetrating cortical arteriole.", "neurovascular_bbb", {"mode": "longitudinal", "flow": False, "sig": "scale_bar"}),
            ("choroid_epithelial_tight_barrier", "Blood-CSF choroid epithelial barrier", "receptors-membranes", "dusty_plum", ["blood-CSF barrier", "choroid plexus", "epithelium", "tight junction"], "Polarized choroid epithelial row with apical tight junctions and cilia.", "glia_cell", {"kind": "ependymal", "sig": "receptor_pair"}),
        ],
    ),
    # =========================================================================
    # Batch 100: Synapses & Plasticity (50)
    # =========================================================================
    (
        "eb100_synapses_plasticity",
        "Synapses, Spines & Plasticity",
        [
            ("excitatory_asymmetric_synapse", "Excitatory asymmetric synapse", "receptors-membranes", "slate_blue", ["excitatory", "glutamate", "PSD-95", "Gray type I"], "Presynaptic vesicle bouton facing a thick postsynaptic density.", "synapse_cleft", {"kind": "asymmetric", "vesicles": 5}),
            ("inhibitory_symmetric_synapse", "Inhibitory symmetric synapse", "receptors-membranes", "terracotta", ["inhibitory", "GABA", "gephyrin", "Gray type II"], "Presynaptic terminal facing a thin symmetric postsynaptic density.", "synapse_cleft", {"kind": "symmetric", "vesicles": 4}),
            ("tripartite_astrocyte_synapse", "Tripartite astrocyte-ensheathed synapse", "receptors-membranes", "sage_teal", ["tripartite synapse", "astrocyte", "glia", "cleft"], "Chemical synapse cradled laterally by perisynaptic astrocytic processes.", "synapse_cleft", {"kind": "tripartite", "vesicles": 5}),
            ("electrical_gap_junction_synapse", "Electrical gap-junction synapse", "receptors-membranes", "muted_ochre", ["electrical synapse", "Cx36", "gap junction", "connexon"], "Two closely apposed membranes bridged by paired connexon channels.", "synapse_cleft", {"kind": "electrical"}),
            ("neuromuscular_junction_endplate", "Neuromuscular junction motor endplate", "animals-anatomy", "slate_blue", ["NMJ", "motor endplate", "nAChR", "acetylcholine"], "Motor axon bouton over deeply invaginated muscle junctional folds.", "synapse_cleft", {"kind": "nmj", "vesicles": 6}),
            ("retrograde_endocannabinoid_synapse", "Retrograde endocannabinoid signaling", "signaling-arrows", "dusty_plum", ["endocannabinoid", "CB1", "2-AG", "retrograde"], "Synaptic cleft with upward retrograde arrow from postsynapse to CB1.", "synapse_cleft", {"kind": "asymmetric", "vesicles": 4, "retrograde": True}),
            ("retrograde_nitric_oxide_synapse", "Retrograde nitric oxide synaptic signaling", "signaling-arrows", "sage_teal", ["nitric oxide", "nNOS", "retrograde", "plasticity"], "Diffusible retrograde gas messenger feeding back onto presynaptic bouton.", "synapse_cleft", {"kind": "symmetric", "vesicles": 3, "retrograde": True}),
            ("ribbon_photoreceptor_synapse", "Sensory ribbon synapse", "receptors-membranes", "muted_ochre", ["ribbon synapse", "RIBEYE", "retina", "hair cell"], "Specialized tonic-release synapse with vesicle-tethered active zone.", "synapse_cleft", {"kind": "asymmetric", "vesicles": 6, "sig": "vesicle_cluster"}),
            ("calyx_of_held_giant_synapse", "Giant calyceal auditory synapse", "receptors-membranes", "slate_blue", ["calyx of Held", "auditory", "giant synapse", "fidelity"], "High-fidelity multi-release-site synapse with high-frequency wave tag.", "synapse_cleft", {"kind": "tripartite", "vesicles": 6, "sig": "wave_tag"}),
            ("silent_nmda_only_synapse", "Silent NMDA-only synapse", "receptors-membranes", "lab_graphite", ["silent synapse", "NMDA", "unsilencing", "development"], "Excitatory synapse lacking surface AMPA receptors prior to LTP.", "synapse_cleft", {"kind": "symmetric", "vesicles": 3, "sig": "inhib_badge"}),
            ("dendritic_spine_mushroom", "Mature mushroom dendritic spine", "organelles", "slate_blue", ["mushroom spine", "PSD", "memory", "dendrite"], "Large bulbous spine head on narrow neck with broad postsynaptic density.", "dendritic_spine", {"shape": "mushroom", "receptors": 5}),
            ("dendritic_spine_thin", "Plastic thin dendritic spine", "organelles", "sage_teal", ["thin spine", "learning", "plasticity", "dendrite"], "Slender elongated neck topped by small dynamic spine head.", "dendritic_spine", {"shape": "thin", "receptors": 2}),
            ("dendritic_spine_stubby", "Stubby neckless dendritic spine", "organelles", "muted_ochre", ["stubby spine", "dendrite", "development", "morphology"], "Broad-based dome-shaped spine directly fused to dendritic shaft.", "dendritic_spine", {"shape": "stubby", "receptors": 3}),
            ("dendritic_spine_filopodia", "Exploratory dendritic filopodium", "organelles", "dusty_plum", ["filopodia", "synaptogenesis", "motile", "dendrite"], "Long finger-like nascent protrusion probing for presynaptic partners.", "dendritic_spine", {"shape": "filopodia", "receptors": 0}),
            ("dendritic_spine_branched", "Branched bifurcated dendritic spine", "organelles", "terracotta", ["branched spine", "multi-headed", "plasticity", "dendrite"], "Single spine neck splitting into two independent synaptic heads.", "dendritic_spine", {"shape": "branched", "receptors": 4}),
            ("dendritic_spine_actin_cytoskeleton", "Spine F-actin cytoskeleton remodeling", "organelles", "sage_teal", ["F-actin", "cofilin", "spine enlargement", "LTP"], "Mushroom spine showing branched actin filament mesh driving expansion.", "dendritic_spine", {"shape": "mushroom", "receptors": 4, "actin": True}),
            ("spine_apparatus_smooth_er", "Dendritic spine apparatus smooth ER", "organelles", "dusty_plum", ["spine apparatus", "SER", "calcium store", "synaptopodin"], "Mature spine containing internal calcium-handling membrane lamellae.", "dendritic_spine", {"shape": "mushroom", "receptors": 3, "sig": "ca_sparks"}),
            ("synaptic_vesicle_snare_fusion", "SNARE complex vesicle fusion", "proteins-molecules", "terracotta", ["SNARE", "synaptobrevin", "syntaxin", "SNAP-25", "exocytosis"], "Docked synaptic vesicle zippered to active zone by coiled SNARE bundles.", "dendritic_spine", {"shape": "snare_fusion"}),
            ("synaptotagmin_ca2_trigger", "Synaptotagmin calcium-triggered fusion", "proteins-molecules", "muted_ochre", ["synaptotagmin", "Ca2+", "exocytosis", "SNARE"], "SNARE-docked vesicle triggered by localized calcium influx sparks.", "dendritic_spine", {"shape": "snare_fusion", "sig": "ca_sparks"}),
            ("clathrin_vesicle_endocytosis", "Clathrin-mediated vesicle recycling", "organelles", "slate_blue", ["clathrin", "endocytosis", "dynamin", "vesicle cycle"], "Presynaptic membrane invagination recycling fused vesicle membrane.", "dendritic_spine", {"shape": "snare_fusion", "sig": "ring_target"}),
            ("kiss_and_run_vesicle_release", "Kiss-and-run transient fusion pore", "organelles", "sage_teal", ["kiss-and-run", "fusion pore", "vesicle", "exocytosis"], "Transient narrow fusion pore releasing neurotransmitter without collapse.", "dendritic_spine", {"shape": "snare_fusion", "sig": "flow_arrows"}),
            ("vesicular_glutamate_transporter", "Vesicular glutamate transporter loading", "receptors-membranes", "slate_blue", ["VGLUT", "synaptic vesicle", "glutamate", "proton gradient"], "Membrane transporter loading neurotransmitter into synaptic vesicles.", "opsin_membrane", {"helices": 6, "beam": "none", "ion_dir": "in", "sig": "vesicle_cluster"}),
            ("ltp_ampa_receptor_insertion", "LTP AMPA receptor exocytosis", "signaling-arrows", "sage_teal", ["LTP", "AMPA", "GluA1", "potentiation"], "Enlarged mushroom spine incorporating dense surface AMPA receptors.", "dendritic_spine", {"shape": "mushroom", "receptors": 6, "sig": "excit_badge"}),
            ("ltd_ampa_receptor_endocytosis", "LTD AMPA receptor internalization", "signaling-arrows", "terracotta", ["LTD", "AMPA", "depression", "endocytosis"], "Shrinking thin spine losing surface AMPA receptors during depression.", "dendritic_spine", {"shape": "thin", "receptors": 1, "sig": "inhib_badge"}),
            ("nmda_coincidence_detector", "NMDA receptor Mg2+ coincidence gate", "receptors-membranes", "dusty_plum", ["NMDA", "Mg2+ block", "coincidence", "Ca2+"], "Voltage-gated ionotropic channel admitting calcium upon depolarization.", "opsin_membrane", {"helices": 4, "beam": "ligand", "ion_dir": "in", "sig": "ca_sparks"}),
            ("ampa_ionotropic_glutamate_channel", "AMPA ionotropic glutamate receptor", "receptors-membranes", "slate_blue", ["AMPA", "GluA", "Na+", "fast EPSP"], "Tetrameric ligand-gated glutamate channel conducting fast sodium influx.", "opsin_membrane", {"helices": 4, "beam": "ligand", "ion_dir": "in"}),
            ("gaba_a_chloride_channel", "GABA-A inhibitory chloride channel", "receptors-membranes", "terracotta", ["GABA-A", "Cl-", "inhibitory", "pentamer"], "Pentameric ligand-gated chloride channel hyperpolarizing postsynapse.", "opsin_membrane", {"helices": 5, "beam": "ligand", "ion_dir": "in", "sig": "inhib_badge"}),
            ("gaba_b_metabotropic_gpcr", "GABA-B metabotropic GPCR", "receptors-membranes", "dusty_plum", ["GABA-B", "GPCR", "GIRK", "slow IPSP"], "Heptahelical metabotropic GABA receptor coupled to intracellular G-protein.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "out", "effector": "gprotein"}),
            ("mglur_metabotropic_glutamate", "Metabotropic glutamate receptor mGluR", "receptors-membranes", "muted_ochre", ["mGluR", "GPCR", "Gq", "plasticity"], "7-TM metabotropic glutamate receptor driving intracellular IP3 signaling.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "in", "effector": "gprotein"}),
            ("nicotinic_ach_receptor_channel", "Nicotinic acetylcholine receptor", "receptors-membranes", "sage_teal", ["nAChR", "acetylcholine", "cation channel", "NMJ"], "Pentameric nicotinic receptor opening to sodium and calcium upon ACh binding.", "opsin_membrane", {"helices": 5, "beam": "ligand", "ion_dir": "bidirectional"}),
            ("dopamine_d1_gs_receptor", "Dopamine D1 Gs-coupled receptor", "receptors-membranes", "sage_teal", ["D1R", "dopamine", "Gs", "cAMP"], "7-TM dopamine receptor stimulating cAMP-PKA intracellular cascade.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "in", "effector": "gprotein", "sig": "excit_badge"}),
            ("dopamine_d2_gi_receptor", "Dopamine D2 Gi-coupled receptor", "receptors-membranes", "terracotta", ["D2R", "dopamine", "Gi", "striatum"], "7-TM dopamine D2 receptor inhibiting adenylyl cyclase via Gi protein.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "out", "effector": "gprotein", "sig": "inhib_badge"}),
            ("serotonin_5ht2a_receptor", "Serotonin 5-HT2A receptor", "receptors-membranes", "dusty_plum", ["5-HT2A", "serotonin", "GPCR", "cortex"], "Cortical serotonergic GPCR coupled to Gq intracellular signaling.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "in", "effector": "gprotein", "sig": "ring_target"}),
            ("presynaptic_cav2_calcium_channel", "Presynaptic Cav2.1 P/Q calcium channel", "receptors-membranes", "muted_ochre", ["Cav2.1", "voltage-gated", "Ca2+", "active zone"], "Voltage-gated active-zone calcium channel triggering vesicle release.", "opsin_membrane", {"helices": 6, "beam": "none", "ion_dir": "in", "sig": "ca_sparks"}),
            ("camkii_holoenzyme_switch", "CaMKII synaptic memory switch", "proteins-molecules", "muted_ochre", ["CaMKII", "autophosphorylation", "LTP", "spine"], "Postsynaptic spine enriched with calcium-activated kinase signaling.", "dendritic_spine", {"shape": "mushroom", "receptors": 5, "actin": True, "sig": "ca_sparks"}),
            ("stdp_timing_plasticity_curve", "Spike-timing-dependent plasticity window", "labware-assays", "slate_blue", ["STDP", "Hebbian", "LTP", "LTD", "timing"], "Biphasic asymmetric potentiation/depression curve across pre-post spike lag.", "ephys_trace", {"kind": "iv_curve", "nmda_j": True}),
            ("paired_pulse_facilitation_trace", "Paired-pulse facilitation trace", "labware-assays", "sage_teal", ["PPF", "short-term plasticity", "residual Ca2+", "release"], "Two closely spaced synaptic responses showing second-pulse enhancement.", "ephys_trace", {"kind": "calcium_trace", "sig": "excit_badge"}),
            ("paired_pulse_depression_trace", "Paired-pulse depression trace", "labware-assays", "terracotta", ["PPD", "vesicle depletion", "short-term plasticity", "synapse"], "Paired synaptic currents showing vesicle-depletion attenuation.", "ephys_trace", {"kind": "mini_epsc", "sig": "inhib_badge"}),
            ("homeostatic_synaptic_scaling", "Homeostatic synaptic scaling", "signaling-arrows", "slate_blue", ["synaptic scaling", "homeostasis", "AMPA", "plasticity"], "Coordinated multiplicative scaling of postsynaptic spine receptors.", "dendritic_spine", {"shape": "branched", "receptors": 5, "sig": "scale_bar"}),
            ("structural_spine_potentiation", "Structural spine head enlargement", "signaling-arrows", "sage_teal", ["sLTP", "spine growth", "actin", "memory"], "Actin-driven structural expansion of dendritic spine head.", "dendritic_spine", {"shape": "mushroom", "receptors": 5, "actin": True, "sig": "flow_arrows"}),
            ("spine_elimination_retraction", "Activity-dependent spine elimination", "signaling-arrows", "terracotta", ["spine pruning", "retraction", "LTD", "remodeling"], "Retracting stubby spine losing postsynaptic density and receptors.", "dendritic_spine", {"shape": "stubby", "receptors": 1, "sig": "inhib_badge"}),
            ("neurexin_neuroligin_adhesion", "Neurexin-neuroligin synaptic adhesion", "receptors-membranes", "slate_blue", ["neurexin", "neuroligin", "synaptic adhesion", "cleft"], "Trans-synaptic adhesion complex aligning active zone and PSD.", "synapse_cleft", {"kind": "asymmetric", "vesicles": 4, "sig": "receptor_pair"}),
            ("active_zone_rim_munc13_scaffold", "Presynaptic active-zone RIM scaffold", "proteins-molecules", "dusty_plum", ["active zone", "RIM", "Munc13", "priming"], "Vesicle-priming active-zone cytomatrix docking release-ready vesicles.", "synapse_cleft", {"kind": "asymmetric", "vesicles": 6, "sig": "synapse_bar"}),
            ("postsynaptic_density_psd95_mesh", "Postsynaptic density PSD-95 scaffold", "proteins-molecules", "slate_blue", ["PSD-95", "Shank", "Homer", "scaffold"], "Dense proteinaceous PSD mesh anchoring glutamate receptors in spine.", "dendritic_spine", {"shape": "mushroom", "receptors": 6, "sig": "synapse_bar"}),
            ("local_dendritic_mrna_translation", "Local dendritic mRNA translation", "organelles", "dusty_plum", ["local translation", "polyribosome", "L-LTP", "spine"], "Spine base polyribosome cluster synthesizing plasticity proteins.", "dendritic_spine", {"shape": "stubby", "receptors": 4, "actin": True}),
            ("synaptic_tag_and_capture", "Synaptic tagging and capture", "signaling-arrows", "muted_ochre", ["synaptic tagging", "L-LTP", "PRPs", "memory"], "Branched spine capturing plasticity-related proteins for consolidation.", "dendritic_spine", {"shape": "branched", "receptors": 4, "sig": "vesicle_cluster"}),
            ("axosomatic_inhibitory_synapse", "Axosomatic perisomatic synapse", "receptors-membranes", "terracotta", ["axosomatic", "perisomatic", "basket", "inhibition"], "Inhibitory symmetric synapse directly controlling somatic spike output.", "synapse_cleft", {"kind": "symmetric", "vesicles": 5, "sig": "ring_target"}),
            ("axoaxonic_presynaptic_inhibition", "Axo-axonic presynaptic inhibition", "receptors-membranes", "dusty_plum", ["axo-axonic", "presynaptic inhibition", "GABA", "gating"], "Inhibitory terminal gating neurotransmitter release at a target bouton.", "synapse_cleft", {"kind": "tripartite", "vesicles": 4, "sig": "inhib_badge"}),
            ("en_passant_varicosity_bouton", "En passant axonal varicosity", "receptors-membranes", "muted_ochre", ["en passant", "varicosity", "neuromodulation", "bouton"], "Beaded axonal swelling releasing neuromodulators along fiber shaft.", "synapse_cleft", {"kind": "asymmetric", "vesicles": 3, "sig": "flow_arrows"}),
            ("acetylcholinesterase_cleft_clearance", "Synaptic acetylcholinesterase clearance", "proteins-molecules", "sage_teal", ["AChE", "NMJ", "hydrolysis", "synaptic cleft"], "Neuromuscular endplate rapidly hydrolyzing cleft acetylcholine.", "synapse_cleft", {"kind": "nmj", "vesicles": 4, "sig": "flow_arrows"}),
        ],
    ),
    # =========================================================================
    # Batch 101: Optogenetics & Chemogenetics (50)
    # =========================================================================
    (
        "eb101_optogenetics_chemogenetics",
        "Optogenetics, Chemogenetics & Optical Imaging",
        [
            ("channelrhodopsin2_blue_opsin", "Channelrhodopsin-2 blue-light opsin", "receptors-membranes", "slate_blue", ["ChR2", "optogenetics", "473 nm", "depolarization"], "7-TM blue-light-gated cation channel driving rapid neuronal excitation.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "in"}),
            ("halorhodopsin_yellow_inhibition", "Halorhodopsin yellow-light chloride pump", "receptors-membranes", "muted_ochre", ["eNpHR", "halorhodopsin", "590 nm", "inhibition"], "Yellow-light-driven inward chloride pump silencing action potentials.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "in", "sig": "inhib_badge"}),
            ("archaerhodopsin_proton_pump", "Archaerhodopsin outward proton pump", "receptors-membranes", "sage_teal", ["ArchT", "archaerhodopsin", "H+ pump", "silencing"], "Green-yellow light-activated outward proton pump hyperpolarizing neurons.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "out"}),
            ("red_shifted_chrimson_opsin", "Red-shifted excitatory opsin", "receptors-membranes", "terracotta", ["red-shifted", "620 nm", "optogenetics", "deep tissue"], "Deep-penetrating red-light-activated cation channel in lipid bilayer.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "in", "sig": "excit_badge"}),
            ("anion_channelrhodopsin_gtacr", "Light-gated anion channelrhodopsin", "receptors-membranes", "dusty_plum", ["ACR", "anion channel", "shunting inhibition", "optogenetics"], "High-conductance light-gated chloride channel for shunting inhibition.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "bidirectional", "sig": "inhib_badge"}),
            ("step_function_bistable_opsin", "Bistable step-function opsin", "receptors-membranes", "slate_blue", ["SFO", "bistable", "optogenetics", "subthreshold"], "Step-function opsin toggled open and closed by two light wavelengths.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "in", "sig": "dual_channel"}),
            ("ultrafast_chronos_opsin", "Ultrafast kinetics excitatory opsin", "receptors-membranes", "sage_teal", ["fast opsin", "high frequency", "optogenetics", "cation"], "Rapidly closing light-gated channel supporting high-frequency pacing.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "in", "sig": "wave_tag"}),
            ("opto_xr_light_gpcr", "Opto-GPCR chimeric light receptor", "receptors-membranes", "dusty_plum", ["OptoXR", "GPCR", "cAMP", "optogenetics"], "Light-activated rhodopsin-GPCR chimera triggering intracellular G-protein.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "in", "effector": "gprotein"}),
            ("soma_targeted_opsin_construct", "Soma-targeted optogenetic channel", "receptors-membranes", "slate_blue", ["soma-targeted", "Kv2.1", "single-cell", "optogenetics"], "Somatic-restricted opsin preventing off-target axonal photostimulation.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "in", "sig": "ring_target"}),
            ("two_photon_holographic_opsin", "Two-photon holographic photostimulation", "labware-assays", "terracotta", ["2P optogenetics", "holography", "SLM", "single-cell"], "Two-photon cranial window focusing patterned laser beams onto target soma.", "implant_headstage", {"device": "two_photon_window", "sig": "stim_pulse"}),
            ("optic_fiber_cannula_implant", "Implanted optic fiber cannula", "labware-assays", "slate_blue", ["optic fiber", "ferrule", "cannula", "optogenetics"], "Ceramic ferrule and implanted optical fiber illuminating deep brain cone.", "implant_headstage", {"device": "optic_cannula"}),
            ("bilateral_optic_cannula_rig", "Bilateral dual-hemisphere optic cannula", "labware-assays", "sage_teal", ["bilateral", "optic fiber", "optogenetics", "cannula"], "Dual-channel optical stimulation implant targeting bilateral nuclei.", "implant_headstage", {"device": "optic_cannula", "sig": "bilateral_dots"}),
            ("tapered_lambda_optic_fiber", "Tapered depth-selective optic fiber", "labware-assays", "muted_ochre", ["tapered fiber", "optogenetics", "depth-selective", "photonics"], "Optical cannula emitting spatially selectable illumination along taper.", "implant_headstage", {"device": "optic_cannula", "sig": "scale_bar"}),
            ("wireless_micro_led_implant", "Wireless subdermal micro-LED implant", "labware-assays", "terracotta", ["wireless", "micro-LED", "RF coil", "optogenetics"], "Battery-free RF-powered subdermal coil driving an injectable micro-LED.", "implant_headstage", {"device": "wireless_led"}),
            ("dual_color_wireless_micro_led", "Dual-wavelength wireless micro-LED", "labware-assays", "dusty_plum", ["dual-color", "micro-LED", "wireless", "optogenetics"], "Wireless micro-LED probe delivering independent blue and red wavelengths.", "implant_headstage", {"device": "wireless_led", "sig": "dual_channel"}),
            ("dreadd_gq_excitatory_chemogenetics", "Excitatory Gq DREADD chemogenetics", "receptors-membranes", "sage_teal", ["DREADD", "hM3Dq", "chemogenetics", "Gq"], "Engineered 7-TM muscarinic receptor activated by inert designer ligand.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "in", "effector": "gprotein", "sig": "ca_sparks"}),
            ("dreadd_gi_inhibitory_chemogenetics", "Inhibitory Gi DREADD chemogenetics", "receptors-membranes", "terracotta", ["DREADD", "hM4Di", "chemogenetics", "Gi"], "Designer Gi-coupled receptor silencing neuronal firing via GIRK activation.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "out", "effector": "gprotein", "sig": "inhib_badge"}),
            ("dreadd_gs_camp_chemogenetics", "Gs-coupled cAMP DREADD receptor", "receptors-membranes", "muted_ochre", ["DREADD", "rM3Ds", "Gs", "cAMP"], "Chemogenetic receptor elevating intracellular cAMP upon ligand binding.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "in", "effector": "gprotein", "sig": "excit_badge"}),
            ("kord_kappa_opioid_dreadd", "Salvinorin-gated KORD inhibitory receptor", "receptors-membranes", "dusty_plum", ["KORD", "multiplexed", "chemogenetics", "Gi"], "Orthogonal kappa-opioid chemogenetic silencer for multiplexed control.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "out", "effector": "gprotein", "sig": "dual_channel"}),
            ("psam_psem_ionotropic_chemogenetics", "Ligand-gated ionotropic PSAM channel", "receptors-membranes", "slate_blue", ["PSAM", "PSEM", "ionotropic", "chemogenetics"], "Engineered ligand-gated ion channel for rapid chemogenetic perturbation.", "opsin_membrane", {"helices": 5, "beam": "ligand", "ion_dir": "in", "sig": "stim_pulse"}),
            ("fiber_photometry_dual_setup", "Dual-wavelength fiber photometry setup", "labware-assays", "sage_teal", ["fiber photometry", "470 nm", "405 nm", "isosbestic"], "Bifurcated optical patch cord coupling excitation and isosbestic emission.", "implant_headstage", {"device": "photometry_coupler"}),
            ("multifiber_photometry_array", "Multi-site fiber photometry array", "labware-assays", "slate_blue", ["multi-fiber", "photometry", "circuits", "fluorescence"], "Coupled multi-region photometry probe recording simultaneous population signals.", "implant_headstage", {"device": "photometry_coupler", "sig": "bilateral_dots"}),
            ("two_photon_cranial_window", "Chronic two-photon cranial window", "labware-assays", "slate_blue", ["two-photon", "cranial window", "coverslip", "in vivo"], "Glass coverslip cranial window beneath high-NA two-photon objective.", "implant_headstage", {"device": "two_photon_window"}),
            ("three_photon_deep_imaging", "Three-photon deep-cortex imaging window", "labware-assays", "dusty_plum", ["three-photon", "1300 nm", "deep imaging", "hippocampus"], "Long-wavelength multiphoton objective penetrating through white matter.", "implant_headstage", {"device": "two_photon_window", "sig": "scale_bar"}),
            ("two_photon_prism_laminar_window", "Cortical microprism laminar imaging window", "labware-assays", "sage_teal", ["microprism", "laminar", "two-photon", "columns"], "Cranial window with optical relay viewing all cortical layers simultaneously.", "implant_headstage", {"device": "two_photon_window", "sig": "flow_arrows"}),
            ("miniscope_head_mounted_1p", "Head-mounted one-photon miniscope", "labware-assays", "lab_graphite", ["miniscope", "GRIN lens", "freely moving", "calcium"], "Miniature head-mounted fluorescence microscope coupled to implanted GRIN lens.", "implant_headstage", {"device": "miniscope"}),
            ("miniscope_dual_color_imaging", "Dual-color head-mounted miniscope", "labware-assays", "terracotta", ["miniscope", "dual-color", "GRIN", "imaging"], "Head-mounted miniaturized microscope resolving two spectral fluorophores.", "implant_headstage", {"device": "miniscope", "sig": "dual_channel"}),
            ("miniscope_wirefree_logger", "Wire-free onboard-logging miniscope", "labware-assays", "muted_ochre", ["wire-free", "miniscope", "social behavior", "GRIN"], "Untethered head-mounted fluorescence scope for social and maze assays.", "implant_headstage", {"device": "miniscope", "sig": "wave_tag"}),
            ("grin_lens_deep_brain_relay", "Implanted GRIN relay lens", "labware-assays", "slate_blue", ["GRIN lens", "deep brain", "endoscope", "imaging"], "Gradient-index optical relay cannula accessing deep subcortical nuclei.", "implant_headstage", {"device": "miniscope", "sig": "ring_target"}),
            ("calcium_indicator_trace_dff", "Genetically encoded calcium indicator trace", "labware-assays", "sage_teal", ["calcium imaging", "dF/F", "GECI", "fluorescence"], "Fast-rise exponential-decay optical calcium fluorescence transient trace.", "ephys_trace", {"kind": "calcium_trace"}),
            ("red_calcium_indicator_trace", "Red-shifted calcium indicator trace", "labware-assays", "terracotta", ["red GECI", "jRGECO", "calcium", "fluorescence"], "Red-shifted optical calcium fluorescence transients with stimulus ticks.", "ephys_trace", {"kind": "calcium_trace", "sig": "stim_pulse"}),
            ("voltage_indicator_gevi_trace", "Genetically encoded voltage indicator trace", "labware-assays", "dusty_plum", ["GEVI", "voltage imaging", "subthreshold", "optical"], "Millisecond-resolution optical action potential waveform from voltage sensor.", "ephys_trace", {"kind": "action_potential", "sig": "stim_pulse"}),
            ("dopamine_optical_sensor_trace", "Optical dopamine biosensor trace", "labware-assays", "muted_ochre", ["dopamine sensor", "GRAB-DA", "photometry", "biosensor"], "Phasic optical neuromodulator fluorescence peaks locked to reward cues.", "ephys_trace", {"kind": "calcium_trace", "sig": "vesicle_cluster"}),
            ("glutamate_optical_sensor_trace", "Optical glutamate biosensor trace", "labware-assays", "slate_blue", ["iGluSnFR", "glutamate sensor", "synaptic", "optical"], "Rapid synaptic glutamate release transients recorded optically.", "ephys_trace", {"kind": "mini_epsc", "sig": "ca_sparks"}),
            ("acetylcholine_optical_sensor_trace", "Optical acetylcholine biosensor trace", "labware-assays", "sage_teal", ["ACh sensor", "GRAB-ACh", "cholinergic", "photometry"], "Tonic and phasic cholinergic fluorescence oscillations during arousal.", "ephys_trace", {"kind": "lfp_wave", "cycles": 2.5, "amp": 18, "sig": "vesicle_cluster"}),
            ("serotonin_optical_sensor_trace", "Optical serotonin biosensor trace", "labware-assays", "dusty_plum", ["5-HT sensor", "serotonin", "photometry", "neuromodulator"], "Slow optical serotonergic fluorescence wave during behavioral state shift.", "ephys_trace", {"kind": "lfp_wave", "cycles": 1.5, "amp": 20, "sig": "ring_target"}),
            ("widefield_mesoscale_calcium_map", "Widefield mesoscale cortical calcium map", "labware-assays", "sage_teal", ["widefield", "mesoscale", "calcium", "cortex"], "Dorsal cortex widefield fluorescence map showing bilateral active zones.", "neuroimaging_slice", {"modality": "fmri_bold", "sig": "ca_sparks"}),
            ("optotagging_laser_spike_raster", "Optotagging light-evoked spike raster", "labware-assays", "slate_blue", ["optotagging", "photoidentification", "raster", "ChR2"], "Short-latency spike raster aligned tightly to blue optical pulse bar.", "ephys_trace", {"kind": "spike_raster", "sig": "stim_pulse"}),
            ("optrode_fiber_silicon_probe", "Integrated optrode fiber-electrode probe", "labware-assays", "slate_blue", ["optrode", "silicon probe", "optic fiber", "electrophysiology"], "Multi-site silicon recording shank co-mounted with optical waveguide.", "electrode_probe", {"kind": "silicon_shank", "shanks": 2, "sig": "stim_pulse"}),
            ("closed_loop_optogenetic_feedback", "Closed-loop real-time optogenetic trigger", "signaling-arrows", "terracotta", ["closed-loop", "optogenetics", "feedback", "seizure"], "Real-time circuit loop triggering light pulse upon neural state detection.", "circuit_loop", {"layout": "recurrent", "sig": "stim_pulse"}),
            ("stereotaxic_viral_injection_rig", "Stereotaxic AAV viral vector injection", "labware-assays", "lab_graphite", ["stereotaxic", "AAV", "viral injection", "micropipette"], "Precision glass micropipette delivering optogenetic viral vector into cortex.", "implant_headstage", {"device": "optic_cannula", "sig": "vesicle_cluster"}),
            ("retrograde_aav_circuit_tracing", "Retrograde viral circuit tracing", "signaling-arrows", "dusty_plum", ["AAV-retro", "rabies tracing", "connectome", "projection"], "Feedforward projection map labeled retrogradely from axon terminals.", "circuit_loop", {"layout": "feedforward", "sig": "flow_arrows"}),
            ("transsynaptic_rabies_monosynaptic", "Monosynaptic rabies circuit tracing", "signaling-arrows", "terracotta", ["monosynaptic rabies", "starter cell", "tracing", "inputs"], "Starter neuron circuit revealing direct monosynaptic presynaptic partners.", "circuit_loop", {"layout": "trisynaptic", "sig": "ring_target"}),
            ("engram_activity_dependent_tagging", "Activity-dependent engram cell tagging", "cells-immune", "muted_ochre", ["engram", "c-Fos", "TRAP", "memory"], "Fos-tagged pyramidal engram neuron reactivated by optical stimulation.", "neuron_morphology", {"kind": "pyramidal", "sig": "stim_pulse"}),
            ("light_sheet_cleared_whole_brain", "Cleared whole-brain light-sheet imaging", "labware-assays", "sage_teal", ["light-sheet", "tissue clearing", "3D brain", "fluorescence"], "Hydrogel-cleared whole brain illuminated by a thin horizontal laser sheet.", "neuroimaging_slice", {"modality": "light_sheet"}),
            ("sonogenetics_ultrasound_channel", "Sonogenetic mechanosensitive channel", "receptors-membranes", "slate_blue", ["sonogenetics", "ultrasound", "Piezo", "MscL"], "Acoustic-wave-gated mechanosensitive ion channel in neuronal membrane.", "opsin_membrane", {"helices": 5, "beam": "light_cone", "ion_dir": "in", "sig": "wave_tag"}),
            ("magnetogenetics_ferritin_channel", "Magnetogenetic nanoparticle-gated channel", "receptors-membranes", "lab_graphite", ["magnetogenetics", "TRPV", "ferritin", "remote"], "Magnetic-field-responsive membrane ion channel for wireless modulation.", "opsin_membrane", {"helices": 6, "beam": "ligand", "ion_dir": "in", "sig": "ring_target"}),
            ("photopharmacology_azobenzene_switch", "Photopharmacological tethered ligand switch", "receptors-membranes", "muted_ochre", ["photopharmacology", "azobenzene", "photoswitch", "receptor"], "Light-isomerizable tethered ligand reversibly gating native receptor.", "opsin_membrane", {"helices": 4, "beam": "light_cone", "ion_dir": "bidirectional"}),
            ("osmotic_minipump_cannula_infusion", "Intracerebral osmotic minipump infusion", "labware-assays", "lab_graphite", ["osmotic pump", "cannula", "pharmacology", "infusion"], "Chronic cranial infusion cannula delivering steady-state neuromodulators.", "implant_headstage", {"device": "photometry_coupler", "sig": "flow_arrows"}),
            ("microdialysis_neurochemical_probe", "In vivo microdialysis sampling probe", "labware-assays", "sage_teal", ["microdialysis", "neurochemistry", "probe", "HPLC"], "Semi-permeable concentric brain probe sampling extracellular transmitters.", "implant_headstage", {"device": "photometry_coupler", "sig": "scale_bar"}),
        ],
    ),
]


BATCH_SPECS.extend([
    # =========================================================================
    # Batch 102: Electrophysiology & Neural Probes (50)
    # =========================================================================
    (
        "eb102_electrophysiology_probes",
        "Electrophysiology, Probes & Signal Traces",
        [
            ("whole_cell_patch_clamp", "Whole-cell patch-clamp recording", "labware-assays", "slate_blue", ["patch clamp", "whole-cell", "micropipette", "electrophysiology"], "Glass micropipette sealed onto ruptured soma with bath ground reference.", "patch_clamp", {"mode": "whole_cell"}),
            ("cell_attached_patch_clamp", "Cell-attached patch-clamp configuration", "labware-assays", "sage_teal", ["cell-attached", "gigaseal", "single-channel", "patch clamp"], "Intact cell membrane gigaseal recording single-channel currents.", "patch_clamp", {"mode": "cell_attached"}),
            ("inside_out_excised_patch", "Inside-out excised membrane patch", "labware-assays", "dusty_plum", ["inside-out", "excised patch", "intracellular", "patch clamp"], "Excised concave membrane patch exposing cytosolic face to bath.", "patch_clamp", {"mode": "inside_out"}),
            ("outside_out_excised_patch", "Outside-out excised membrane patch", "labware-assays", "terracotta", ["outside-out", "excised patch", "extracellular", "patch clamp"], "Excised convex membrane vesicle exposing extracellular receptor face.", "patch_clamp", {"mode": "outside_out"}),
            ("perforated_patch_clamp", "Perforated amphotericin patch clamp", "labware-assays", "muted_ochre", ["perforated patch", "gramicidin", "intact cytosol", "electrophysiology"], "Cell-attached patch with pore-forming ionophores preserving cytoplasm.", "patch_clamp", {"mode": "cell_attached", "sig": "vesicle_cluster"}),
            ("dual_paired_patch_recording", "Dual paired-neuron patch recording", "labware-assays", "slate_blue", ["paired recording", "synaptic connection", "dual patch", "electrophysiology"], "Two opposing micropipettes simultaneously probing pre- and postsynaptic cells.", "patch_clamp", {"mode": "dual_patch"}),
            ("whole_cell_current_clamp", "Whole-cell current-clamp mode", "labware-assays", "sage_teal", ["current clamp", "membrane potential", "patch clamp", "spikes"], "Whole-cell patch configuration injecting step current to record voltage.", "patch_clamp", {"mode": "whole_cell", "sig": "stim_pulse"}),
            ("whole_cell_voltage_clamp", "Whole-cell voltage-clamp mode", "labware-assays", "dusty_plum", ["voltage clamp", "holding potential", "ionic current", "patch clamp"], "Whole-cell patch holding membrane potential constant to measure current.", "patch_clamp", {"mode": "whole_cell", "sig": "wave_tag"}),
            ("juxtacellular_loose_patch", "Juxtacellular loose-patch recording", "labware-assays", "muted_ochre", ["juxtacellular", "loose patch", "in vivo", "labeling"], "Loose-seal glass pipette recording single-unit extracellular spikes.", "patch_clamp", {"mode": "cell_attached", "sig": "ring_target"}),
            ("sharp_intracellular_microelectrode", "Sharp intracellular microelectrode", "labware-assays", "lab_graphite", ["sharp electrode", "intracellular", "impale", "electrophysiology"], "Fine-tip glass electrode impaling soma for intracellular voltage recording.", "patch_clamp", {"mode": "whole_cell", "sig": "scale_bar"}),
            ("multi_electrode_array_planar", "Planar multi-electrode array chip", "labware-assays", "lab_graphite", ["MEA", "planar array", "culture", "organoid", "electrophysiology"], "Square glass-substrate MEA chip with central 4x4 electrode well and leads.", "electrode_probe", {"kind": "mea_grid"}),
            ("high_density_cmos_mea", "High-density CMOS multi-electrode array", "labware-assays", "slate_blue", ["HD-MEA", "CMOS", "axon tracking", "electrophysiology"], "High-density planar microelectrode chip resolving subcellular propagation.", "electrode_probe", {"kind": "mea_grid", "sig": "scale_bar"}),
            ("high_density_silicon_probe", "High-density linear silicon probe", "labware-assays", "slate_blue", ["silicon probe", "linear shank", "single-unit", "electrophysiology"], "Single-shank silicon probe with dense column of microelectrode sites.", "electrode_probe", {"kind": "silicon_shank", "shanks": 1}),
            ("dual_shank_silicon_probe", "Dual-shank laminar silicon probe", "labware-assays", "sage_teal", ["silicon probe", "dual shank", "laminar", "LFP"], "Two-shank silicon microelectrode array spanning cortical columns.", "electrode_probe", {"kind": "silicon_shank", "shanks": 2}),
            ("four_shank_silicon_probe", "Four-shank high-channel silicon probe", "labware-assays", "lab_graphite", ["silicon probe", "four shank", "population", "electrophysiology"], "Four-shank silicon probe sampling hundreds of neurons across layers.", "electrode_probe", {"kind": "silicon_shank", "shanks": 4}),
            ("tetrode_microdrive_bundle", "Chronic tetrode microdrive bundle", "labware-assays", "muted_ochre", ["tetrode", "microdrive", "hippocampus", "spike sorting"], "Adjustable screw microdrive advancing four twisted recording microwires.", "electrode_probe", {"kind": "tetrode_drive"}),
            ("hyperdrive_multi_tetrode", "Multi-tetrode chronic hyperdrive", "labware-assays", "terracotta", ["hyperdrive", "tetrode", "chronic", "in vivo"], "Multi-bundle tetrode drive for chronic freely behaving recordings.", "electrode_probe", {"kind": "tetrode_drive", "sig": "bilateral_dots"}),
            ("subdural_ecog_grid", "Subdural electrocorticography grid", "clinical-medical", "slate_blue", ["ECoG", "subdural grid", "cortical surface", "epilepsy"], "Flexible 4x3 cortical surface disc electrode grid for ECoG mapping.", "electrode_probe", {"kind": "ecog_grid"}),
            ("penetrating_microelectrode_array", "Penetrating intracortical needle array", "labware-assays", "lab_graphite", ["intracortical array", "BCI", "motor cortex", "spikes"], "Grid of penetrating microelectrode tips interfacing with motor cortex.", "electrode_probe", {"kind": "ecog_grid", "sig": "ring_target"}),
            ("flexible_polymer_neural_mesh", "Flexible polymer intracortical probe", "labware-assays", "sage_teal", ["flexible probe", "polyimide", "chronic", "biocompatible"], "Ultra-compliant thin-film neural probe minimizing glial scarring.", "electrode_probe", {"kind": "silicon_shank", "shanks": 2, "sig": "flow_arrows"}),
            ("deep_brain_stimulation_lead", "Deep brain stimulation ring lead", "clinical-medical", "slate_blue", ["DBS", "STN", "neuromodulation", "clinical"], "Stereotactic cylindrical lead with four ring contacts and stimulation field.", "electrode_probe", {"kind": "dbs_lead"}),
            ("directional_segmented_dbs_lead", "Directional segmented DBS lead", "clinical-medical", "sage_teal", ["directional DBS", "current steering", "neuromodulation", "lead"], "Segmented deep brain stimulation electrode steering current fields.", "electrode_probe", {"kind": "dbs_lead", "sig": "flow_arrows"}),
            ("peripheral_nerve_cuff_electrode", "Peripheral nerve cuff electrode", "clinical-medical", "muted_ochre", ["nerve cuff", "vagus nerve", "VNS", "peripheral"], "Wrap-around cylindrical cuff electrode interfacing with peripheral nerve.", "electrode_probe", {"kind": "dbs_lead", "sig": "ring_target"}),
            ("carbon_fiber_voltammetry_probe", "Fast-scan cyclic voltammetry probe", "labware-assays", "dusty_plum", ["FSCV", "carbon fiber", "dopamine", "electrochemistry"], "Microscale carbon-fiber electrode detecting sub-second catecholamines.", "electrode_probe", {"kind": "silicon_shank", "shanks": 1, "sig": "vesicle_cluster"}),
            ("bipolar_concentric_stimulator", "Bipolar concentric stimulating electrode", "labware-assays", "terracotta", ["stimulating electrode", "bipolar", "evoked potential", "slice"], "Concentric metal stimulating probe delivering focal electrical pulses.", "electrode_probe", {"kind": "tetrode_drive", "sig": "stim_pulse"}),
            ("spike_raster_trial_plot", "Multi-trial spike raster plot", "labware-assays", "slate_blue", ["spike raster", "single-unit", "trials", "electrophysiology"], "Six aligned trial rows of vertical action-potential tick marks under stimulus bar.", "ephys_trace", {"kind": "spike_raster"}),
            ("peristimulus_time_histogram", "Peristimulus time histogram", "labware-assays", "sage_teal", ["PSTH", "firing rate", "evoked response", "histogram"], "Binned spike-count histogram peaking sharply after dashed stimulus onset.", "ephys_trace", {"kind": "psth"}),
            ("action_potential_waveform", "Canonical action potential waveform", "labware-assays", "terracotta", ["action potential", "depolarization", "repolarization", "AHP"], "Membrane potential trace showing threshold, overshoot peak, and AHP trough.", "ephys_trace", {"kind": "action_potential"}),
            ("fast_spiking_narrow_waveform", "Narrow fast-spiking interneuron waveform", "labware-assays", "dusty_plum", ["fast-spiking", "narrow spike", "waveform", "PV"], "Action potential waveform marked with inhibitory fast-spiking signature.", "ephys_trace", {"kind": "action_potential", "sig": "inhib_badge"}),
            ("burst_firing_spike_train", "Thalamic burst-firing spike train", "labware-assays", "muted_ochre", ["burst firing", "T-type Ca2+", "thalamus", "spikes"], "High-frequency clustered spike train aligned across repeated trials.", "ephys_trace", {"kind": "spike_raster", "sig": "wave_tag"}),
            ("lfp_delta_oscillation_band", "LFP delta oscillation 1-4 Hz", "labware-assays", "slate_blue", ["delta wave", "LFP", "slow wave", "sleep"], "High-amplitude slow sinusoidal delta band field potential oscillation.", "ephys_trace", {"kind": "lfp_wave", "cycles": 1.5, "amp": 28}),
            ("lfp_theta_oscillation_band", "LFP theta oscillation 4-8 Hz", "labware-assays", "sage_teal", ["theta rhythm", "hippocampus", "navigation", "LFP"], "Rhythmic medium-frequency theta oscillation driving spatial coding.", "ephys_trace", {"kind": "lfp_wave", "cycles": 3.0, "amp": 22}),
            ("lfp_alpha_oscillation_band", "LFP alpha oscillation 8-12 Hz", "labware-assays", "muted_ochre", ["alpha wave", "occipital", "idle", "LFP"], "Regular alpha-band cortical oscillation prominent during quiet rest.", "ephys_trace", {"kind": "lfp_wave", "cycles": 4.5, "amp": 18}),
            ("lfp_beta_oscillation_band", "LFP beta oscillation 13-30 Hz", "labware-assays", "dusty_plum", ["beta band", "motor cortex", "basal ganglia", "LFP"], "Sustained beta-band sensorimotor oscillation with harmonic texture.", "ephys_trace", {"kind": "lfp_wave", "cycles": 6.0, "amp": 14, "harm": 0.2}),
            ("lfp_gamma_oscillation_band", "LFP gamma oscillation 30-80 Hz", "labware-assays", "terracotta", ["gamma rhythm", "PV interneuron", "binding", "LFP"], "Fast low-amplitude gamma oscillation associated with local processing.", "ephys_trace", {"kind": "lfp_wave", "cycles": 9.0, "amp": 11}),
            ("sharp_wave_ripple_oscillation", "Hippocampal sharp-wave ripple 150 Hz", "labware-assays", "slate_blue", ["SWR", "ripple", "memory consolidation", "hippocampus"], "High-frequency ripple oscillation nested on a slow sharp-wave envelope.", "ephys_trace", {"kind": "lfp_wave", "cycles": 8.0, "amp": 16, "harm": 0.35}),
            ("theta_gamma_phase_coupling", "Theta-gamma cross-frequency coupling", "labware-assays", "sage_teal", ["PAC", "theta-gamma", "coupling", "oscillation"], "Fast gamma cycles nested onto peaks of a slower theta carrier wave.", "ephys_trace", {"kind": "lfp_wave", "cycles": 2.5, "amp": 20, "harm": 0.45}),
            ("iv_curve_ohmic_linear", "Linear ohmic I-V current-voltage curve", "labware-assays", "slate_blue", ["I-V curve", "conductance", "reversal potential", "patch clamp"], "Crosshair current-voltage plot with linear reversal-potential crossing.", "ephys_trace", {"kind": "iv_curve", "nmda_j": False}),
            ("iv_curve_nmda_rectifying", "NMDA J-shaped magnesium-block I-V curve", "labware-assays", "dusty_plum", ["NMDA", "I-V curve", "Mg2+ block", "rectification"], "Non-linear J-shaped I-V curve showing negative slope conductance.", "ephys_trace", {"kind": "iv_curve", "nmda_j": True, "sig": "ca_sparks"}),
            ("miniature_epsc_trace", "Miniature excitatory postsynaptic currents", "labware-assays", "slate_blue", ["mEPSC", "quantal", "AMPA", "synaptic current"], "Downward fast-decaying quantal inward synaptic current events.", "ephys_trace", {"kind": "mini_epsc"}),
            ("miniature_ipsc_trace", "Miniature inhibitory postsynaptic currents", "labware-assays", "terracotta", ["mIPSC", "GABA-A", "quantal", "inhibitory"], "Spontaneous quantal inhibitory synaptic currents with scale bar.", "ephys_trace", {"kind": "mini_epsc", "sig": "scale_bar"}),
            ("evoked_field_epsp_slope", "Evoked field EPSP slice trace", "labware-assays", "sage_teal", ["fEPSP", "LTP", "hippocampal slice", "field recording"], "Extracellular field synaptic potential following Schaffer stimulation.", "ephys_trace", {"kind": "mini_epsc", "sig": "stim_pulse"}),
            ("spike_sorting_cluster_waveforms", "Spike-sorting unit cluster histogram", "labware-assays", "dusty_plum", ["spike sorting", "single-unit", "ISI", "refractory"], "Inter-spike interval histogram displaying clean refractory period gap.", "ephys_trace", {"kind": "psth", "sig": "ring_target"}),
            ("current_source_density_laminar", "Laminar current source density profile", "labware-assays", "slate_blue", ["CSD", "laminar", "sink-source", "LFP"], "Multi-layer cortical depth profile separating synaptic sinks and sources.", "cortical_layers", {"layers": 6, "highlight": 3, "cell_style": "granule", "sig": "scale_bar"}),
            ("orientation_tuning_curve", "Visual cortex orientation tuning curve", "labware-assays", "muted_ochre", ["tuning curve", "V1", "orientation", "receptive field"], "Bell-shaped firing-rate histogram peaking at preferred stimulus angle.", "ephys_trace", {"kind": "psth", "sig": "excit_badge"}),
            ("population_firing_rate_psth", "Population peristimulus firing rate", "labware-assays", "terracotta", ["population code", "PSTH", "neural dynamics", "rate"], "Ensemble firing-rate histogram showing sharp stimulus-locked transient.", "ephys_trace", {"kind": "psth", "sig": "stim_pulse"}),
            ("extracellular_single_unit_probe", "Extracellular single-unit tungsten electrode", "labware-assays", "lab_graphite", ["tungsten electrode", "single-unit", "in vivo", "recording"], "Insulated microelectrode shaft recording extracellular action potentials.", "electrode_probe", {"kind": "silicon_shank", "shanks": 1, "sig": "wave_tag"}),
            ("brain_slice_interface_chamber", "Acute brain slice recording chamber", "labware-assays", "sage_teal", ["brain slice", "aCSF", "perfusion", "electrophysiology"], "Perfused recording well holding acute brain slice over array contacts.", "electrode_probe", {"kind": "mea_grid", "sig": "flow_arrows"}),
            ("patch_seq_transcriptomic_pipette", "Patch-seq combined ephys and RNA harvest", "labware-assays", "dusty_plum", ["Patch-seq", "single-cell RNA", "patch clamp", "cell type"], "Whole-cell recording pipette aspirating somatic mRNA after firing test.", "patch_clamp", {"mode": "whole_cell", "sig": "dual_channel"}),
            ("closed_loop_responsive_neurostim", "Closed-loop responsive neurostimulator", "clinical-medical", "terracotta", ["RNS", "closed-loop", "epilepsy", "DBS"], "Implanted stimulation lead triggered automatically by seizure detection.", "electrode_probe", {"kind": "dbs_lead", "sig": "stim_pulse"}),
        ],
    ),
    # =========================================================================
    # Batch 103: Neuroimaging & Connectomics (50)
    # =========================================================================
    (
        "eb103_neuroimaging_connectomics",
        "Neuroimaging, Scalp Sensing & Connectomics",
        [
            ("structural_mri_t1_axial", "Structural T1-weighted MRI brain slice", "clinical-medical", "lab_graphite", ["MRI", "T1-weighted", "structural", "axial"], "Axial structural MRI brain slice distinguishing cortex, white matter, and ventricles.", "neuroimaging_slice", {"modality": "mri_axial"}),
            ("structural_mri_t2_flair", "T2-FLAIR structural MRI slice", "clinical-medical", "slate_blue", ["T2-FLAIR", "MRI", "CSF suppression", "clinical"], "Fluid-attenuated inversion recovery axial MRI brain section.", "neuroimaging_slice", {"modality": "mri_axial", "sig": "scale_bar"}),
            ("diffusion_weighted_mri_dwi", "Diffusion-weighted MRI acute slice", "clinical-medical", "terracotta", ["DWI", "ADC", "MRI", "ischemia"], "Diffusion-weighted axial brain MRI highlighting restricted diffusion.", "neuroimaging_slice", {"modality": "fmri_bold", "sig": "ring_target"}),
            ("fmri_bold_activation_map", "Task fMRI BOLD activation map", "clinical-medical", "terracotta", ["fMRI", "BOLD", "hemodynamic", "activation"], "Axial brain slice overlaid with bilateral focal BOLD activation clusters.", "neuroimaging_slice", {"modality": "fmri_bold"}),
            ("resting_state_fmri_network", "Resting-state fMRI functional map", "clinical-medical", "slate_blue", ["rs-fMRI", "resting state", "DMN", "BOLD"], "Resting-state functional MRI showing correlated bilateral cortical nodes.", "neuroimaging_slice", {"modality": "fmri_bold", "sig": "bilateral_dots"}),
            ("ultra_high_field_7t_laminar_fmri", "7T laminar high-resolution fMRI", "clinical-medical", "dusty_plum", ["7T MRI", "laminar fMRI", "high field", "cortex"], "Ultra-high-field MRI slice resolving depth-dependent cortical activity.", "neuroimaging_slice", {"modality": "fmri_bold", "sig": "scale_bar"}),
            ("diffusion_tensor_tractography", "Diffusion tensor white-matter tractography", "clinical-medical", "slate_blue", ["DTI", "tractography", "white matter", "FA"], "Axial brain slice displaying directional white-matter fiber tract bundles.", "neuroimaging_slice", {"modality": "dti_tracts"}),
            ("dti_callosal_commissure_tracts", "DTI callosal interhemispheric fibers", "animals-anatomy", "sage_teal", ["DTI", "corpus callosum", "tractography", "commissure"], "Tractography map highlighting anterior and posterior callosal forceps.", "neuroimaging_slice", {"modality": "dti_tracts", "sig": "flow_arrows"}),
            ("dti_corticospinal_tractography", "DTI corticospinal projection bundles", "animals-anatomy", "dusty_plum", ["DTI", "corticospinal", "pyramidal tract", "white matter"], "Longitudinal white-matter fiber reconstruction across internal capsule.", "neuroimaging_slice", {"modality": "dti_tracts", "sig": "bilateral_dots"}),
            ("amyloid_pet_brain_scan", "Amyloid-beta PET cortical uptake", "clinical-medical", "terracotta", ["amyloid PET", "Alzheimer", "radiotracer", "cortical"], "Axial PET brain scan displaying elevated bilateral cortical amyloid retention.", "neuroimaging_slice", {"modality": "pet_uptake"}),
            ("tau_pet_braak_staging_scan", "Tau PET temporal-parietal uptake", "clinical-medical", "dusty_plum", ["tau PET", "Braak", "neurofibrillary", "molecular imaging"], "Positron emission tomography slice showing medial temporal tau uptake.", "neuroimaging_slice", {"modality": "pet_uptake", "sig": "ring_target"}),
            ("fdg_pet_glucose_metabolism", "FDG-PET cerebral glucose metabolism", "clinical-medical", "muted_ochre", ["FDG-PET", "metabolism", "glucose", "hypometabolism"], "Metabolic FDG-PET slice mapping regional cerebral glucose consumption.", "neuroimaging_slice", {"modality": "pet_uptake", "sig": "excit_badge"}),
            ("dopamine_dat_spect_scan", "Striatal dopamine transporter SPECT", "clinical-medical", "sage_teal", ["DaTscan", "SPECT", "striatum", "dopamine"], "Nuclear brain scan evaluating bilateral striatal dopamine uptake.", "neuroimaging_slice", {"modality": "fmri_bold", "sig": "vesicle_cluster"}),
            ("tsop_neuroinflammation_pet", "TSPO microglial neuroinflammation PET", "clinical-medical", "terracotta", ["TSPO PET", "neuroinflammation", "microglia", "radiotracer"], "Molecular PET slice highlighting activated glial neuroinflammatory zones.", "neuroimaging_slice", {"modality": "pet_uptake", "sig": "ca_sparks"}),
            ("arterial_spin_labeling_perfusion", "Arterial spin labeling CBF perfusion", "clinical-medical", "sage_teal", ["ASL", "perfusion", "CBF", "MRI"], "Non-contrast MRI perfusion map measuring regional cerebral blood flow.", "neuroimaging_slice", {"modality": "mri_axial", "sig": "flow_arrows"}),
            ("susceptibility_weighted_swi_mri", "Susceptibility-weighted venous MRI", "clinical-medical", "lab_graphite", ["SWI", "iron", "microbleed", "MRI"], "High-contrast susceptibility-weighted axial slice sensitive to iron and veins.", "neuroimaging_slice", {"modality": "mri_axial", "sig": "ring_target"}),
            ("mr_spectroscopy_voxel_brain", "Magnetic resonance spectroscopy voxel", "clinical-medical", "muted_ochre", ["MRS", "NAA", "choline", "metabolites"], "Brain MRI slice with localized spectroscopy voxel targeting gray matter.", "neuroimaging_slice", {"modality": "mri_axial", "sig": "dual_channel"}),
            ("eeg_10_20_scalp_montage", "EEG 10-20 scalp electrode montage", "clinical-medical", "slate_blue", ["EEG", "10-20 system", "scalp", "electrodes"], "Top-down head schematic with nose, ears, and standardized 10-20 electrodes.", "scalp_headgear", {"kind": "eeg_montage"}),
            ("high_density_eeg_cap", "High-density 128-channel EEG cap", "labware-assays", "sage_teal", ["HD-EEG", "source localization", "scalp", "montage"], "Dense scalp electrode array enabling cortical source localization.", "scalp_headgear", {"kind": "eeg_montage", "sig": "wave_tag"}),
            ("event_related_potential_erp", "Scalp event-related potential ERP", "labware-assays", "slate_blue", ["ERP", "P300", "N400", "EEG"], "Time-locked EEG evoked response waveform following sensory stimulus.", "ephys_trace", {"kind": "action_potential", "sig": "wave_tag"}),
            ("meg_squid_magnetometer_helmet", "MEG SQUID magnetometer helmet", "clinical-medical", "lab_graphite", ["MEG", "SQUID", "magnetoencephalography", "helmet"], "Cryogenic Dewar helmet lined with magnetic field sensors around head.", "scalp_headgear", {"kind": "meg_helmet"}),
            ("opm_wearable_meg_helmet", "Wearable optically pumped MEG helmet", "labware-assays", "sage_teal", ["OPM-MEG", "wearable", "magnetometer", "neuroimaging"], "Room-temperature conformal wearable magnetometer helmet for naturalistic MEG.", "scalp_headgear", {"kind": "meg_helmet", "sig": "wave_tag"}),
            ("fnirs_optode_head_cap", "Functional near-infrared spectroscopy cap", "labware-assays", "terracotta", ["fNIRS", "optode", "hemoglobin", "optical"], "Scalp optode cap showing emitter-detector pairs and banana light paths.", "scalp_headgear", {"kind": "fnirs_cap"}),
            ("hd_dot_diffuse_optical_tomography", "High-density diffuse optical tomography", "labware-assays", "muted_ochre", ["HD-DOT", "fNIRS", "optical imaging", "cortex"], "Overlapping multi-distance scalp optode array reconstructing cortical blood flow.", "scalp_headgear", {"kind": "fnirs_cap", "sig": "dual_channel"}),
            ("tms_figure_of_eight_coil", "Transcranial magnetic stimulation coil", "clinical-medical", "slate_blue", ["TMS", "rTMS", "figure-of-eight", "neuromodulation"], "Figure-of-eight magnetic coil inducing focal electric field into cortex.", "scalp_headgear", {"kind": "tms_coil"}),
            ("theta_burst_tms_protocol", "Intermittent theta-burst TMS stimulation", "clinical-medical", "terracotta", ["iTBS", "TMS", "plasticity", "neuromodulation"], "TMS coil delivering patterned theta-burst magnetic pulses to prefrontal cortex.", "scalp_headgear", {"kind": "tms_coil", "sig": "stim_pulse"}),
            ("tdcs_transcranial_direct_current", "Transcranial direct current stimulation", "clinical-medical", "sage_teal", ["tDCS", "anode", "cathode", "neuromodulation"], "Bipolar scalp sponge electrodes applying weak polarizing direct current.", "scalp_headgear", {"kind": "fnirs_cap", "sig": "excit_badge"}),
            ("tacs_alternating_current_stim", "Transcranial alternating current stimulation", "clinical-medical", "dusty_plum", ["tACS", "entrainment", "oscillation", "neuromodulation"], "Scalp current montage entraining endogenous cortical frequency bands.", "scalp_headgear", {"kind": "fnirs_cap", "sig": "wave_tag"}),
            ("focused_ultrasound_bbb_opening", "Transcranial focused ultrasound array", "clinical-medical", "muted_ochre", ["FUS", "ultrasound", "neuromodulation", "BBB"], "Acoustic phased-array helmet focusing ultrasonic energy to deep brain target.", "scalp_headgear", {"kind": "meg_helmet", "sig": "ring_target"}),
            ("tissue_clearing_hydrogel_brain", "Hydrogel tissue-cleared whole brain", "labware-assays", "slate_blue", ["tissue clearing", "CLARITY", "iDISCO", "light-sheet"], "Optically transparent whole brain illuminated by planar light-sheet beam.", "neuroimaging_slice", {"modality": "light_sheet", "sig": "scale_bar"}),
            ("light_sheet_whole_brain_axons", "Light-sheet whole-brain axonome", "labware-assays", "dusty_plum", ["light-sheet", "axon tracing", "3D microscopy", "cleared"], "Cleared whole-brain imaging volume capturing long-range axonal projections.", "neuroimaging_slice", {"modality": "light_sheet", "sig": "flow_arrows"}),
            ("expansion_microscopy_synapse", "Nanoscale expansion microscopy tissue", "labware-assays", "sage_teal", ["expansion microscopy", "ExM", "super-resolution", "synapse"], "Isotropically expanded cleared brain volume resolving nanoscale circuits.", "neuroimaging_slice", {"modality": "light_sheet", "sig": "excit_badge"}),
            ("connectome_adjacency_matrix", "Structural connectome adjacency matrix", "labware-assays", "slate_blue", ["connectome", "adjacency matrix", "graph theory", "modularity"], "Symmetric block-diagonal connectivity matrix encoding regional edge weights.", "connectome_atlas", {"mode": "matrix"}),
            ("functional_connectivity_matrix", "Functional connectivity correlation matrix", "labware-assays", "terracotta", ["functional connectivity", "fMRI", "correlation", "modules"], "Region-by-region correlation matrix revealing modular resting-state networks.", "connectome_atlas", {"mode": "matrix", "sig": "wave_tag"}),
            ("connectome_circular_chord_diagram", "Circular connectome chord diagram", "signaling-arrows", "dusty_plum", ["connectome", "chord diagram", "long-range", "hubs"], "Circular brain-region ring connected by weighted curved inter-regional chords.", "connectome_atlas", {"mode": "chord"}),
            ("rich_club_hub_connectome", "Rich-club cortical hub network", "signaling-arrows", "terracotta", ["rich club", "hub", "connectome", "small-world"], "Circular connectome highlighting densely interconnected central hub nodes.", "connectome_atlas", {"mode": "chord", "sig": "ring_target"}),
            ("cortical_parcellation_atlas", "Multimodal cortical parcellation atlas", "animals-anatomy", "sage_teal", ["parcellation", "atlas", "Brodmann", "cortex"], "Lateral brain hemisphere subdivided into distinct cytoarchitectural parcels.", "connectome_atlas", {"mode": "parcellation"}),
            ("subcortical_probabilistic_atlas", "Probabilistic brain parcellation map", "animals-anatomy", "slate_blue", ["brain atlas", "parcellation", "registration", "MNI"], "Standardized lateral cortical parcellation with bilateral reference hubs.", "connectome_atlas", {"mode": "parcellation", "sig": "bilateral_dots"}),
            ("connectome_gradient_axis", "Cortical functional connectivity gradient", "animals-anatomy", "dusty_plum", ["cortical gradient", "sensory-association", "connectome", "atlas"], "Hemispheric parcellation mapping primary-to-transmodal functional hierarchy.", "connectome_atlas", {"mode": "parcellation", "sig": "flow_arrows"}),
            ("electron_microscopy_connectome", "Serial EM nanoscale connectome", "labware-assays", "lab_graphite", ["EM connectomics", "3D reconstruction", "synaptome", "volume EM"], "Dense adjacency matrix reconstructed from serial electron microscopy.", "connectome_atlas", {"mode": "matrix", "sig": "scale_bar"}),
            ("bci_motor_decoding_interface", "Brain-computer interface motor decoder", "clinical-medical", "sage_teal", ["BCI", "neural decoding", "EEG", "neuroprosthetics"], "Scalp EEG montage coupled to real-time motor intention decoding.", "scalp_headgear", {"kind": "eeg_montage", "sig": "flow_arrows"}),
            ("functional_ultrasound_f_us_brain", "Functional ultrasound Doppler brain map", "labware-assays", "slate_blue", ["fUS", "Doppler", "cerebral blood volume", "imaging"], "High-spatiotemporal functional ultrasound vascular activation map.", "neuroimaging_slice", {"modality": "fmri_bold", "sig": "flow_arrows"}),
            ("ct_head_axial_hemorrhage", "Clinical head CT axial slice", "clinical-medical", "lab_graphite", ["CT scan", "head CT", "clinical", "radiology"], "Non-contrast axial computed tomography brain slice for rapid triage.", "neuroimaging_slice", {"modality": "mri_axial", "sig": "excit_badge"}),
            ("mri_cortical_thickness_surface", "Cortical thickness surface morphometry", "clinical-medical", "muted_ochre", ["cortical thickness", "morphometry", "MRI", "atrophy"], "Lateral cortical surface parcellation quantifying gray-matter thickness.", "connectome_atlas", {"mode": "parcellation", "sig": "scale_bar"}),
            ("eeg_sleep_spindle_topography", "Scalp EEG sleep-spindle topography", "clinical-medical", "dusty_plum", ["EEG", "sleep spindle", "topography", "N2"], "Top-down EEG montage highlighting central-parietal spindle distribution.", "scalp_headgear", {"kind": "eeg_montage", "sig": "ring_target"}),
            ("eeg_alpha_asymmetry_montage", "Frontal EEG alpha asymmetry montage", "clinical-medical", "muted_ochre", ["EEG", "alpha asymmetry", "frontal", "affective"], "Bilateral frontal scalp montage measuring interhemispheric power balance.", "scalp_headgear", {"kind": "eeg_montage", "sig": "bilateral_dots"}),
            ("dynamic_fc_sliding_window", "Dynamic functional connectivity states", "labware-assays", "sage_teal", ["dynamic FC", "brain states", "fMRI", "connectome"], "Time-varying connectivity matrix capturing transitions across network states.", "connectome_atlas", {"mode": "matrix", "sig": "dual_channel"}),
            ("structural_functional_coupling", "Structure-function connectome coupling", "signaling-arrows", "slate_blue", ["structure-function", "DTI", "fMRI", "connectome"], "Chord diagram aligning anatomical white-matter edges with functional hubs.", "connectome_atlas", {"mode": "chord", "sig": "dual_channel"}),
            ("cerebral_angiography_circle_willis", "Cerebral vascular Circle of Willis", "animals-anatomy", "terracotta", ["Circle of Willis", "angiography", "cerebral arteries", "perfusion"], "Anastomotic arterial ring supplying anterior and posterior brain circulation.", "connectome_atlas", {"mode": "chord", "sig": "flow_arrows"}),
            ("pet_mri_hybrid_neuroimaging", "Simultaneous hybrid PET-MRI brain scan", "clinical-medical", "dusty_plum", ["PET-MRI", "hybrid imaging", "molecular", "structural"], "Combined structural MRI and molecular PET tracer uptake brain slice.", "neuroimaging_slice", {"modality": "pet_uptake", "sig": "dual_channel"}),
        ],
    ),
    # =========================================================================
    # Batch 104: Sensory Systems (50)
    # =========================================================================
    (
        "eb104_sensory_systems",
        "Sensory Systems & Transducers",
        [
            ("vertebrate_eye_cross_section", "Vertebrate eye sagittal cross-section", "animals-anatomy", "slate_blue", ["eye", "cornea", "lens", "retina", "optic nerve"], "Sagittal eyeball showing protruding cornea, lens, vitreous, and optic nerve.", "sensory_organ", {"organ": "eye"}),
            ("eye_accommodation_lens_focus", "Ocular lens accommodation optics", "animals-anatomy", "sage_teal", ["accommodation", "lens", "ciliary", "optics"], "Eye cross-section illustrating optical focusing onto central fovea.", "sensory_organ", {"organ": "eye", "sig": "flow_arrows"}),
            ("eye_optic_disc_blind_spot", "Optic disc and retinal nerve head", "animals-anatomy", "terracotta", ["optic disc", "papilla", "optic nerve", "retina"], "Sagittal eye highlighting optic nerve head exit and vascular entry.", "sensory_organ", {"organ": "eye", "sig": "ring_target"}),
            ("retina_laminar_photoreceptors", "Retinal rod and cone photoreceptor layers", "animals-anatomy", "dusty_plum", ["retina", "rods", "cones", "bipolar", "ganglion"], "Vertical retinal slice from pigmented epithelium through rods, cones, and RGCs.", "sensory_organ", {"organ": "retina_layers"}),
            ("retina_fovea_cone_mosaic", "Foveal high-acuity cone mosaic", "animals-anatomy", "muted_ochre", ["fovea", "cones", "visual acuity", "macula"], "Retinal photoreceptor array emphasizing high-density color-sensing cones.", "sensory_organ", {"organ": "retina_layers", "sig": "ring_target"}),
            ("retina_on_off_bipolar_pathway", "Retinal ON and OFF bipolar pathways", "signaling-arrows", "slate_blue", ["ON-OFF", "bipolar cell", "retina", "contrast"], "Parallel retinal bipolar channels encoding light increments and decrements.", "sensory_organ", {"organ": "retina_layers", "sig": "dual_channel"}),
            ("rod_photoreceptor_rhodopsin", "Rod photoreceptor phototransduction", "receptors-membranes", "dusty_plum", ["rod", "rhodopsin", "transducin", "scotopic"], "Light-activated rhodopsin GPCR closing cGMP channels in rod disc membrane.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "out", "effector": "gprotein"}),
            ("cone_photoreceptor_opsin", "Cone photoreceptor trichromatic opsin", "receptors-membranes", "terracotta", ["cone", "photopsin", "color vision", "photopic"], "Chromatic cone opsin mediating high-acuity daylight phototransduction.", "opsin_membrane", {"helices": 7, "beam": "light_cone", "ion_dir": "in", "effector": "gprotein", "sig": "dual_channel"}),
            ("cochlea_spiral_inner_ear", "Spiral cochlea and inner ear", "animals-anatomy", "muted_ochre", ["cochlea", "inner ear", "tonotopy", "auditory"], "Coiled spiral cochlea shell joined to oval window and semicircular arc.", "sensory_organ", {"organ": "cochlea"}),
            ("cochlea_tonotopic_frequency_map", "Cochlear basilar tonotopic map", "animals-anatomy", "slate_blue", ["tonotopy", "basilar membrane", "cochlea", "frequency"], "Spiral cochlea annotated for high-to-low frequency sound decomposition.", "sensory_organ", {"organ": "cochlea", "sig": "wave_tag"}),
            ("organ_of_corti_cross_section", "Organ of Corti auditory epithelium", "animals-anatomy", "sage_teal", ["Organ of Corti", "tectorial membrane", "hair cells", "cochlea"], "Laminated cochlear sensory strip with inner and outer hair cell rows.", "cortical_layers", {"layers": 4, "highlight": 2, "cell_style": "purkinje", "curved": True}),
            ("inner_hair_cell_stereocilia", "Inner hair cell stereocilia staircase", "cells-immune", "sage_teal", ["hair cell", "stereocilia", "tip links", "mechanotransduction"], "Auditory hair cell topped by graded stereocilia linked by tip-link filaments.", "mechanoreceptor_hair", {"kind": "hair_cell"}),
            ("outer_hair_cell_electromotility", "Outer hair cell prestin electromotility", "cells-immune", "slate_blue", ["outer hair cell", "prestin", "cochlear amplifier", "auditory"], "Electromotile outer hair cell amplifying basilar membrane vibrations.", "mechanoreceptor_hair", {"kind": "hair_cell", "sig": "wave_tag"}),
            ("hair_cell_tip_link_tmc1", "Stereocilia tip-link TMC1 channel", "receptors-membranes", "muted_ochre", ["TMC1", "tip link", "mechanotransduction", "K+"], "Deflection-gated mechanotransduction channel opening at stereocilia tip.", "mechanoreceptor_hair", {"kind": "hair_cell", "sig": "flow_arrows"}),
            ("vestibular_semicircular_canals", "Vestibular three semicircular canals", "animals-anatomy", "slate_blue", ["vestibular", "semicircular canals", "balance", "angular"], "Three orthogonal semicircular canals meeting utricle and vestibular nerve.", "sensory_organ", {"organ": "vestibular"}),
            ("vestibular_otolith_utricle_saccule", "Vestibular otolith utricle and saccule", "animals-anatomy", "muted_ochre", ["otolith", "utricle", "saccule", "linear acceleration"], "Vestibular labyrinth sensing gravity and linear head acceleration.", "sensory_organ", {"organ": "vestibular", "sig": "flow_arrows"}),
            ("vestibular_cupula_ampulla", "Ampullary crista and cupula deflection", "cells-immune", "dusty_plum", ["cupula", "ampulla", "vestibular", "hair cell"], "Vestibular hair cell bundle deflected by endolymph fluid inertia.", "mechanoreceptor_hair", {"kind": "hair_cell", "sig": "ring_target"}),
            ("olfactory_epithelium_glomerulus", "Olfactory epithelium and bulb glomeruli", "animals-anatomy", "sage_teal", ["olfactory", "glomerulus", "cribriform plate", "OSN"], "Ciliated olfactory neurons projecting across cribriform plate into glomeruli.", "sensory_organ", {"organ": "olfactory"}),
            ("olfactory_receptor_gpcr_cilia", "Olfactory odorant GPCR transduction", "receptors-membranes", "muted_ochre", ["olfactory receptor", "Golf", "cAMP", "CNG channel"], "Odorant-gated 7-TM olfactory receptor activating ciliary cation influx.", "opsin_membrane", {"helices": 7, "beam": "ligand", "ion_dir": "in", "effector": "gprotein", "sig": "wave_tag"}),
            ("vomeronasal_pheromone_organ", "Vomeronasal pheromone sensing organ", "animals-anatomy", "dusty_plum", ["VNO", "pheromone", "accessory olfactory", "TRPC2"], "Accessory olfactory sensory epithelium projecting to glomerular targets.", "sensory_organ", {"organ": "olfactory", "sig": "bilateral_dots"}),
            ("taste_bud_lingual_papilla", "Gustatory taste bud in lingual papilla", "animals-anatomy", "terracotta", ["taste bud", "papilla", "gustatory", "taste pore"], "Onion-shaped cluster of gustatory receptor cells beneath apical taste pore.", "sensory_organ", {"organ": "taste_bud"}),
            ("sweet_umami_t1r_receptor", "Sweet and umami T1R heterodimer", "receptors-membranes", "muted_ochre", ["T1R", "sweet", "umami", "gustatory", "GPCR"], "Gustatory GPCR signaling sweet and umami tastants via gustducin.", "sensory_organ", {"organ": "taste_bud", "sig": "excit_badge"}),
            ("bitter_t2r_gustatory_receptor", "Bitter T2R defensive taste receptor", "receptors-membranes", "dusty_plum", ["T2R", "bitter", "taste", "gustatory"], "Taste bud receptor cell triggering aversive bitter signaling.", "sensory_organ", {"organ": "taste_bud", "sig": "inhib_badge"}),
            ("salty_enac_taste_channel", "Salty ENaC epithelial sodium taste", "receptors-membranes", "slate_blue", ["ENaC", "salty", "sodium", "taste"], "Direct sodium influx channel mediating appetitive salt taste transduction.", "sensory_organ", {"organ": "taste_bud", "sig": "dual_channel"}),
            ("sour_otop1_proton_taste", "Sour OTOP1 proton taste channel", "receptors-membranes", "sage_teal", ["OTOP1", "sour", "proton", "taste"], "Acid-sensing proton channel depolarizing type III sour taste cells.", "sensory_organ", {"organ": "taste_bud", "sig": "flow_arrows"}),
            ("pacinian_lamellar_corpuscle", "Pacinian deep-vibration corpuscle", "animals-anatomy", "slate_blue", ["Pacinian", "vibration", "RA2", "mechanoreceptor"], "Concentric onion-like lamellar capsule surrounding central nerve terminal.", "mechanoreceptor_hair", {"kind": "pacinian"}),
            ("meissner_light_touch_corpuscle", "Meissner light-touch corpuscle", "animals-anatomy", "sage_teal", ["Meissner", "flutter", "RA1", "glabrous skin"], "Encapsulated dermal papilla corpuscle with stacked Schwann lamellae.", "mechanoreceptor_hair", {"kind": "meissner"}),
            ("merkel_cell_neurite_complex", "Merkel disc slow-adapting touch complex", "cells-immune", "muted_ochre", ["Merkel cell", "SA1", "Piezo2", "fine texture"], "Epidermal Merkel mechanoreceptor complex encoding edges and texture.", "mechanoreceptor_hair", {"kind": "meissner", "sig": "vesicle_cluster"}),
            ("ruffini_skin_stretch_ending", "Ruffini dermal stretch corpuscle", "animals-anatomy", "dusty_plum", ["Ruffini", "SA2", "skin stretch", "mechanoreceptor"], "Spindle-shaped collagen-entwined mechanoreceptor detecting tangential stretch.", "mechanoreceptor_hair", {"kind": "muscle_spindle", "sig": "flow_arrows"}),
            ("piezo2_mechanosensitive_channel", "Piezo2 gentle-touch ion channel", "receptors-membranes", "sage_teal", ["Piezo2", "mechanotransduction", "touch", "proprioception"], "Membrane-tension-gated cation channel mediating gentle touch and proprioception.", "opsin_membrane", {"helices": 6, "beam": "none", "ion_dir": "in", "sig": "ring_target"}),
            ("nociceptor_free_nerve_ending", "Cutaneous nociceptor free nerve ending", "animals-anatomy", "terracotta", ["nociceptor", "pain", "free nerve ending", "epidermis"], "Unencapsulated branching pain nerve terminals penetrating epidermis.", "mechanoreceptor_hair", {"kind": "nociceptor"}),
            ("trpv1_heat_capsaicin_channel", "TRPV1 noxious heat and capsaicin channel", "receptors-membranes", "terracotta", ["TRPV1", "heat", "capsaicin", "nociception"], "Tetrameric thermo-TRP channel opening above 43 C or to capsaicin.", "opsin_membrane", {"helices": 4, "beam": "ligand", "ion_dir": "in", "sig": "excit_badge"}),
            ("trpm8_cold_menthol_channel", "TRPM8 cold and menthol receptor", "receptors-membranes", "slate_blue", ["TRPM8", "cold", "menthol", "thermoreceptor"], "Cool-temperature-activated cation channel mediating cold sensation.", "opsin_membrane", {"helices": 4, "beam": "ligand", "ion_dir": "in", "sig": "inhib_badge"}),
            ("trpa1_irritant_pain_channel", "TRPA1 chemical irritant nociceptor", "receptors-membranes", "muted_ochre", ["TRPA1", "irritant", "nociception", "TRP channel"], "Electrophile-gated TRP channel detecting noxious chemical irritants.", "opsin_membrane", {"helices": 4, "beam": "ligand", "ion_dir": "in", "sig": "ring_target"}),
            ("pruriceptor_itch_free_ending", "Cutaneous pruriceptor itch nerve ending", "animals-anatomy", "dusty_plum", ["pruriceptor", "itch", "Mrgpr", "epidermis"], "Epidermal itch-selective free nerve fibers signaling pruritogens.", "mechanoreceptor_hair", {"kind": "nociceptor", "sig": "vesicle_cluster"}),
            ("muscle_spindle_proprioceptor", "Muscle spindle intrafusal proprioceptor", "animals-anatomy", "slate_blue", ["muscle spindle", "intrafusal", "Ia afferent", "stretch"], "Fusiform capsule wrapping intrafusal muscle fibers with annulospiral coils.", "mechanoreceptor_hair", {"kind": "muscle_spindle"}),
            ("golgi_tendon_organ_force", "Golgi tendon organ tension sensor", "animals-anatomy", "sage_teal", ["Golgi tendon organ", "Ib afferent", "force", "proprioception"], "Encapsulated tendon collagen bundle entwined by Ib force-sensing afferents.", "mechanoreceptor_hair", {"kind": "muscle_spindle", "sig": "scale_bar"}),
            ("baroreceptor_carotid_stretch", "Arterial baroreceptor stretch ending", "animals-anatomy", "terracotta", ["baroreceptor", "blood pressure", "interoception", "vagus"], "Vascular-wall mechanoreceptor terminals monitoring arterial blood pressure.", "mechanoreceptor_hair", {"kind": "nociceptor", "sig": "wave_tag"}),
            ("chemoreceptor_carotid_body", "Carotid body hypoxia chemoreceptor", "animals-anatomy", "muted_ochre", ["carotid body", "glomus cell", "O2 sensing", "chemoreceptor"], "Vascular chemosensory cluster sensing arterial oxygen and CO2 tension.", "neurovascular_bbb", {"mode": "cross_section", "tight_junction": False, "nvu": False, "sig": "ca_sparks"}),
            ("whisker_follicle_vibrissa_sensor", "Rodent vibrissa whisker mechanosensor", "animals-anatomy", "lab_graphite", ["vibrissa", "whisker", "follicle", "trigeminal"], "Specialized tactile follicle housing dense circumferential mechanoreceptors.", "mechanoreceptor_hair", {"kind": "meissner", "sig": "ring_target"}),
            ("visual_pathway_lgn_v1", "Retinogeniculate visual pathway", "signaling-arrows", "slate_blue", ["optic tract", "LGN", "V1", "visual pathway"], "Feedforward visual circuit from retina through LGN to primary visual cortex.", "circuit_loop", {"layout": "feedforward", "sig": "ring_target"}),
            ("auditory_brainstem_pathway", "Ascending auditory brainstem pathway", "signaling-arrows", "muted_ochre", ["auditory pathway", "superior olive", "IC", "A1"], "Binaural auditory relay from cochlear nucleus through inferior colliculus.", "circuit_loop", {"layout": "feedforward", "sig": "wave_tag"}),
            ("dorsal_column_medial_lemniscus", "Dorsal column touch-proprioception pathway", "signaling-arrows", "sage_teal", ["DCML", "touch", "proprioception", "somatosensory"], "Ascending lemniscal pathway conveying fine touch from cord to S1.", "circuit_loop", {"layout": "feedforward", "sig": "excit_badge"}),
            ("vestibulo_ocular_reflex_arc", "Vestibulo-ocular reflex gaze circuit", "signaling-arrows", "dusty_plum", ["VOR", "vestibular", "oculomotor", "gaze"], "Three-neuron stabilizing reflex linking semicircular canals to eye muscles.", "circuit_loop", {"layout": "recurrent", "sig": "bilateral_dots"}),
            ("gate_control_pain_circuit", "Spinal dorsal-horn pain gate circuit", "signaling-arrows", "terracotta", ["gate control", "dorsal horn", "pain", "interneuron"], "Spinal circuit where touch afferents inhibit nociceptive projection neurons.", "circuit_loop", {"layout": "feedforward", "inhib": [2, 3]}),
            ("retina_direction_selective_rgc", "Direction-selective retinal ganglion circuit", "signaling-arrows", "sage_teal", ["DSGC", "starburst amacrine", "motion", "retina"], "Asymmetric amacrine inhibition tuning retinal ganglion cells to motion direction.", "circuit_loop", {"layout": "recurrent", "inhib": [0], "sig": "flow_arrows"}),
            ("cochlear_spiral_ganglion_bipolar", "Cochlear spiral ganglion bipolar neuron", "cells-immune", "muted_ochre", ["spiral ganglion", "auditory nerve", "bipolar", "cochlea"], "Bipolar auditory afferent linking inner hair cells to cochlear nucleus.", "neuron_morphology", {"kind": "bipolar", "sig": "scale_bar"}),
            ("thermoreceptor_skin_free_ending", "Cutaneous thermoreceptor nerve plexus", "animals-anatomy", "slate_blue", ["thermoreceptor", "skin", "warm-cold", "somatosensory"], "Superficial epidermal nerve arbor encoding innocuous temperature shifts.", "mechanoreceptor_hair", {"kind": "nociceptor", "sig": "dual_channel"}),
            ("proprioceptive_muscle_afferent", "Proprioceptive Ia muscle spindle loop", "animals-anatomy", "terracotta", ["proprioception", "Ia afferent", "stretch reflex", "spindle"], "Activated muscle spindle transmitting stretch velocity along Ia fiber.", "mechanoreceptor_hair", {"kind": "muscle_spindle", "sig": "excit_badge"}),
            ("photoreceptor_outer_segment_discs", "Photoreceptor stacked outer segment discs", "organelles", "dusty_plum", ["outer segment", "membrane discs", "photoreceptor", "retina"], "Compact stack of opsin-rich phototransduction discs inside photoreceptor.", "mechanoreceptor_hair", {"kind": "meissner", "sig": "scale_bar"}),
        ],
    ),
    # =========================================================================
    # Batch 105: Neurodegeneration & Neuropathology (50)
    # =========================================================================
    (
        "eb105_neurodegeneration_pathology",
        "Neurodegeneration & Neuropathology",
        [
            ("amyloid_beta_neuritic_plaque", "Amyloid-beta neuritic plaque", "proteins-molecules", "terracotta", ["amyloid-beta", "plaque", "Alzheimer", "fibrils"], "Dense extracellular amyloid core surrounded by radiating fibrillar halo.", "protein_aggregate", {"kind": "amyloid_plaque"}),
            ("amyloid_beta_oligomer_synaptotoxic", "Soluble amyloid-beta synaptotoxic oligomers", "proteins-molecules", "muted_ochre", ["Abeta oligomer", "synaptotoxicity", "Alzheimer", "aggregate"], "Diffusible amyloid fibril cluster disrupting nearby synaptic terminals.", "protein_aggregate", {"kind": "amyloid_plaque", "sig": "vesicle_cluster"}),
            ("cerebral_amyloid_angiopathy", "Cerebral amyloid angiopathy vessel", "clinical-medical", "terracotta", ["CAA", "amyloid", "arteriole", "microbleed"], "Cortical vessel wall thickened by circumferential amyloid-beta deposition.", "neurovascular_bbb", {"mode": "cross_section", "tight_junction": False, "sig": "ring_target"}),
            ("neurofibrillary_tau_tangle", "Intracellular neurofibrillary tau tangle", "proteins-molecules", "dusty_plum", ["tau", "NFT", "paired helical filament", "Alzheimer"], "Pyramidal soma packed with flame-shaped hyperphosphorylated tau filaments.", "protein_aggregate", {"kind": "tau_tangle"}),
            ("tau_prion_like_transsynaptic_spread", "Trans-synaptic tau seeding propagation", "signaling-arrows", "dusty_plum", ["tau spread", "seeding", "Braak", "tauopathy"], "Flame-shaped tau tangle releasing seed fibrils across synaptic network.", "protein_aggregate", {"kind": "tau_tangle", "sig": "flow_arrows"}),
            ("pick_body_3r_tau_inclusion", "Pick body 3R tau cytoplasmic inclusion", "proteins-molecules", "terracotta", ["Pick body", "FTD", "3R tau", "inclusion"], "Round argyrophilic cytoplasmic tau inclusion displacing neuronal nucleus.", "protein_aggregate", {"kind": "lewy_body", "sig": "ring_target"}),
            ("alpha_synuclein_lewy_body", "Alpha-synuclein concentric Lewy body", "proteins-molecules", "terracotta", ["Lewy body", "alpha-synuclein", "Parkinson", "inclusion"], "Concentric dense-core Lewy body with pale halo inside dopaminergic soma.", "protein_aggregate", {"kind": "lewy_body"}),
            ("alpha_synuclein_lewy_neurite", "Dystrophic alpha-synuclein Lewy neurite", "cells-immune", "dusty_plum", ["Lewy neurite", "alpha-synuclein", "axonopathy", "Parkinson"], "Swollen beaded axonal process stuffed with fibrillar alpha-synuclein.", "axon_pathology", {"kind": "wallerian", "sig": "vesicle_cluster"}),
            ("tdp43_cytoplasmic_inclusion", "TDP-43 cytoplasmic skein inclusion", "proteins-molecules", "dusty_plum", ["TDP-43", "ALS", "FTLD", "nuclear clearance"], "Cleared empty nucleus paired with dense cytoplasmic TDP-43 aggregate.", "protein_aggregate", {"kind": "tdp43_inclusion"}),
            ("fus_cytoplasmic_stress_inclusion", "FUS cytoplasmic basophilic inclusion", "proteins-molecules", "slate_blue", ["FUS", "ALS", "RNA-binding", "inclusion"], "Nuclear-depleted motor neuron harboring aggregated cytoplasmic FUS mass.", "protein_aggregate", {"kind": "tdp43_inclusion", "sig": "ring_target"}),
            ("c9orf72_dipeptide_repeat_aggregate", "C9orf72 dipeptide-repeat inclusion", "proteins-molecules", "muted_ochre", ["C9orf72", "DPR", "ALS-FTD", "repeat expansion"], "Perinuclear dipeptide-repeat protein aggregate with cleared nuclear margin.", "protein_aggregate", {"kind": "tdp43_inclusion", "sig": "vesicle_cluster"}),
            ("polyq_huntingtin_nuclear_aggregate", "PolyQ mutant huntingtin nuclear inclusion", "proteins-molecules", "terracotta", ["Huntington", "polyQ", "mHTT", "intranuclear"], "Dense intranuclear polyglutamine aggregate inside striatal neuron nucleus.", "protein_aggregate", {"kind": "polyq_nuclear"}),
            ("prion_prpsc_amyloid_fibril", "Misfolded prion PrPSc template aggregate", "proteins-molecules", "dusty_plum", ["prion", "PrPSc", "spongiform", "misfolding"], "Self-templating beta-sheet prion aggregate seeding conformational conversion.", "protein_aggregate", {"kind": "amyloid_plaque", "sig": "flow_arrows"}),
            ("sod1_misfolded_motor_aggregate", "Misfolded SOD1 motor neuron aggregate", "proteins-molecules", "slate_blue", ["SOD1", "ALS", "motor neuron", "proteinopathy"], "Intracellular misfolded superoxide dismutase aggregate in ventral horn cell.", "protein_aggregate", {"kind": "polyq_nuclear", "sig": "excit_badge"}),
            ("demyelinated_axon_ms_lesion", "Demyelinated axon focal MS lesion", "clinical-medical", "terracotta", ["demyelination", "multiple sclerosis", "bare axon", "myelin"], "Axon stripped of central myelin internode surrounded by myelin debris.", "axon_pathology", {"kind": "demyelination"}),
            ("chronic_demyelination_conduction_block", "Demyelination conduction block", "clinical-medical", "slate_blue", ["conduction block", "demyelination", "Nav redistribution", "MS"], "Exposed demyelinated internode halting saltatory impulse propagation.", "axon_pathology", {"kind": "demyelination", "sig": "inhib_badge"}),
            ("wallerian_axonal_degeneration", "Wallerian distal axonal degeneration", "clinical-medical", "terracotta", ["Wallerian degeneration", "SARM1", "ovoids", "axotomy"], "Severed axon fragmenting distally into beaded myelin-axon ovoids.", "axon_pathology", {"kind": "wallerian"}),
            ("traumatic_axonal_retraction_bulb", "Traumatic diffuse axonal injury bulb", "clinical-medical", "dusty_plum", ["TAI", "TBI", "retraction bulb", "axon"], "Sheared axon swelling into terminal retraction bulb with distal debris.", "axon_pathology", {"kind": "wallerian", "sig": "excit_badge"}),
            ("ischemic_stroke_core_penumbra", "Acute ischemic stroke core and penumbra", "clinical-medical", "terracotta", ["ischemic stroke", "infarct core", "penumbra", "MCA"], "Coronal hemisphere displaying necrotic infarct core ringed by salvageable penumbra.", "axon_pathology", {"kind": "stroke_penumbra"}),
            ("hemorrhagic_intracerebral_stroke", "Intracerebral hemorrhagic stroke", "clinical-medical", "dusty_plum", ["hemorrhagic stroke", "ICH", "hematoma", "clinical"], "Coronal brain section showing deep parenchymal hematoma with mass effect.", "axon_pathology", {"kind": "stroke_penumbra", "sig": "ring_target"}),
            ("cortical_spreading_depolarization", "Cortical spreading depolarization wave", "clinical-medical", "muted_ochre", ["CSD", "migraine", "stroke", "depolarization"], "Slow propagating wave of massive cortical depolarization across hemisphere.", "axon_pathology", {"kind": "stroke_penumbra", "sig": "wave_tag"}),
            ("epileptic_spike_wave_discharge", "Epileptic 3-Hz spike-wave discharge", "clinical-medical", "terracotta", ["epilepsy", "spike-wave", "seizure", "EEG"], "High-amplitude hypersynchronous rhythmic spike-and-slow-wave EEG burst.", "ephys_trace", {"kind": "lfp_wave", "cycles": 3.5, "amp": 26, "harm": 0.55}),
            ("interictal_epileptiform_spike", "Interictal epileptiform sharp spike", "clinical-medical", "dusty_plum", ["interictal spike", "epilepsy", "EEG", "focus"], "Sharp high-voltage paroxysmal discharge interrupting background rhythm.", "ephys_trace", {"kind": "action_potential", "sig": "ring_target"}),
            ("status_epilepticus_polyspike", "High-frequency ictal polyspike burst", "clinical-medical", "terracotta", ["ictal", "polyspike", "seizure", "electrophysiology"], "Sustained high-frequency hypersynchronous ictal firing across trials.", "ephys_trace", {"kind": "spike_raster", "sig": "excit_badge"}),
            ("glioblastoma_invasive_margin", "Glioblastoma multiforme invasive margin", "clinical-medical", "dusty_plum", ["glioblastoma", "GBM", "necrosis", "invasion"], "Irregular necrotic tumor core infiltrating adjacent brain parenchyma.", "axon_pathology", {"kind": "gbm_margin"}),
            ("glioblastoma_microvascular_prolif", "GBM microvascular proliferation", "clinical-medical", "terracotta", ["GBM", "angiogenesis", "glioma", "necrosis"], "High-grade glioma margin with necrotic focus and infiltrating cells.", "axon_pathology", {"kind": "gbm_margin", "sig": "ring_target"}),
            ("oligodendroglioma_fried_egg_cells", "Low-grade glioma infiltrative nest", "clinical-medical", "slate_blue", ["glioma", "IDH-mutant", "tumor", "neuro-oncology"], "Infiltrating glial tumor mass with perinuclear halo architecture.", "axon_pathology", {"kind": "gbm_margin", "sig": "scale_bar"}),
            ("microglial_synaptic_pruning", "Microglial phagocytic synaptic pruning", "cells-immune", "terracotta", ["synaptic pruning", "microglia", "complement", "spine loss"], "Activated microglial phagocytic cup engulfing a tagged dendritic spine.", "axon_pathology", {"kind": "synaptic_pruning"}),
            ("excessive_synapse_loss_dementia", "Pathological dendritic spine loss", "clinical-medical", "dusty_plum", ["synapse loss", "Alzheimer", "pruning", "dendrite"], "Microglial engulfment of mature spine driving cognitive decline.", "axon_pathology", {"kind": "synaptic_pruning", "sig": "inhib_badge"}),
            ("glutamate_excitotoxicity_ca2", "Glutamate excitotoxicity calcium overload", "clinical-medical", "terracotta", ["excitotoxicity", "NMDA", "Ca2+ overload", "stroke"], "Sustained NMDA receptor calcium influx triggering neuronal death.", "opsin_membrane", {"helices": 4, "beam": "ligand", "ion_dir": "in", "sig": "excit_badge"}),
            ("dopaminergic_snc_degeneration", "Substantia nigra dopaminergic loss", "clinical-medical", "dusty_plum", ["Parkinson", "SNc", "dopamine loss", "midbrain"], "Degenerating midbrain dopaminergic neuron with intracellular Lewy inclusion.", "protein_aggregate", {"kind": "lewy_body", "sig": "inhib_badge"}),
            ("hippocampal_atrophy_alzheimer", "Medial temporal hippocampal atrophy", "clinical-medical", "slate_blue", ["hippocampal atrophy", "Alzheimer", "MRI", "ventriculomegaly"], "Coronal MRI showing shrunken hippocampus and enlarged temporal horns.", "brain_region", {"view": "coronal", "region": "hippocampus", "sig": "inhib_badge"}),
            ("frontotemporal_lobar_atrophy", "Frontotemporal lobar degeneration atrophy", "clinical-medical", "dusty_plum", ["FTLD", "knife-edge atrophy", "frontal", "dementia"], "Sagittal hemisphere highlighting focal prefrontal lobar degeneration.", "brain_region", {"view": "sagittal", "region": "prefrontal", "sig": "inhib_badge"}),
            ("hydrocephalus_ventriculomegaly", "Communicating hydrocephalus ventricles", "clinical-medical", "slate_blue", ["hydrocephalus", "ventriculomegaly", "CSF", "ICP"], "Enlarged cerebral ventricular cavities compressing cortical mantle.", "brain_region", {"view": "sagittal", "region": "ventricles", "sig": "excit_badge"}),
            ("neuroinflammation_cytokine_storm", "CNS neuroinflammatory microglial activation", "cells-immune", "terracotta", ["neuroinflammation", "IL-1b", "TNF", "microglia"], "Amoeboid microglia releasing pro-inflammatory cytokines in injured brain.", "glia_cell", {"kind": "microglia_amoeboid", "sig": "excit_badge"}),
            ("chronic_traumatic_encephalopathy", "Perivascular sulcal tau pathology", "clinical-medical", "muted_ochre", ["CTE", "tau", "perivascular", "trauma"], "Tau neurofibrillary tangle accumulation clustered in cortical depths.", "protein_aggregate", {"kind": "tau_tangle", "sig": "ring_target"}),
            ("spongiform_vacuolation_cortex", "Cortical spongiform vacuolation", "clinical-medical", "lab_graphite", ["spongiform", "prion", "vacuoles", "neuropathology"], "Cortical gray-matter layers disrupted by coalescing neuropil vacuoles.", "cortical_layers", {"layers": 5, "highlight": 2, "cell_style": "granule", "sig": "inhib_badge"}),
            ("white_matter_hyperintensity_lesion", "Periventricular white-matter lesion", "clinical-medical", "muted_ochre", ["WMH", "small vessel disease", "FLAIR", "leukoaraiosis"], "Axial MRI displaying focal periventricular white-matter hyperintensities.", "neuroimaging_slice", {"modality": "fmri_bold", "sig": "scale_bar"}),
            ("spinal_cord_compression_injury", "Traumatic spinal cord contusion lesion", "clinical-medical", "terracotta", ["SCI", "spinal cord injury", "contusion", "axotomy"], "Spinal cord cross-section highlighting focal dorsal-column and central lesion.", "spinal_cross_section", {"rx": 42, "ry": 34, "tract": "dorsal_column", "roots": False, "sig": "excit_badge"}),
            ("als_ventral_horn_motor_loss", "ALS ventral horn motor neuron loss", "clinical-medical", "dusty_plum", ["ALS", "motor neuron", "ventral horn", "corticospinal"], "Spinal cord section highlighting corticospinal and ventral horn degeneration.", "spinal_cross_section", {"rx": 42, "ry": 34, "tract": "ventral_horn", "roots": True, "sig": "inhib_badge"}),
            ("charcot_marie_tooth_onion_bulb", "Peripheral neuropathy onion-bulb myelin", "clinical-medical", "muted_ochre", ["CMT", "onion bulb", "demyelination", "PNS"], "Concentric supernumerary Schwann lamellae from repeated demyelination.", "mechanoreceptor_hair", {"kind": "pacinian", "sig": "inhib_badge"}),
            ("myasthenia_gravis_nmj_block", "Myasthenia gravis NMJ receptor loss", "clinical-medical", "terracotta", ["myasthenia gravis", "nAChR", "autoantibody", "NMJ"], "Flattened neuromuscular endplate with autoantibody-blocked receptors.", "synapse_cleft", {"kind": "nmj", "vesicles": 4, "sig": "inhib_badge"}),
            ("mitochondrial_axonal_transport_jam", "Impaired axonal mitochondrial transport", "organelles", "muted_ochre", ["axonal transport", "mitochondria", "kinesin", "neurodegeneration"], "Beaded degenerating axon with stalled cargo accumulations.", "axon_pathology", {"kind": "wallerian", "sig": "scale_bar"}),
            ("lipofuscin_aging_neuron_granules", "Intraneuronal lipofuscin aging granules", "organelles", "muted_ochre", ["lipofuscin", "brain aging", "lysosome", "autophagy"], "Aged neuronal soma accumulating dense perinuclear lipofuscin granules.", "protein_aggregate", {"kind": "polyq_nuclear", "sig": "vesicle_cluster"}),
            ("autophagy_lysosome_failure", "Impaired neuronal autophagosome clearance", "organelles", "dusty_plum", ["autophagy", "lysosome", "proteostasis", "neurodegeneration"], "Cytoplasmic protein inclusion failing to clear via autolysosomal pathway.", "protein_aggregate", {"kind": "tdp43_inclusion", "sig": "inhib_badge"}),
            ("blood_brain_barrier_leukocyte_diap", "Neuroinflammatory leukocyte diapedesis", "cells-immune", "terracotta", ["diapedesis", "T cell", "BBB", "EAE", "MS"], "Peripheral immune cells breaching compromised brain capillary endothelium.", "neurovascular_bbb", {"mode": "longitudinal", "flow": True, "sig": "excit_badge"}),
            ("cerebral_edema_astrocyte_swelling", "Cytotoxic cerebral edema astrocyte", "clinical-medical", "slate_blue", ["cerebral edema", "AQP4", "swelling", "stroke"], "Swollen perivascular astrocyte endfeet compressing capillary lumen.", "glia_cell", {"kind": "astrocyte", "sig": "ring_target"}),
            ("optic_neuritis_demyelination", "Optic neuritis retinal nerve demyelination", "clinical-medical", "dusty_plum", ["optic neuritis", "MS", "demyelination", "optic nerve"], "Demyelinated optic nerve segment with inflammatory debris.", "axon_pathology", {"kind": "demyelination", "sig": "ring_target"}),
            ("cerebellar_purkinje_degeneration", "Spinocerebellar Purkinje cell atrophy", "clinical-medical", "terracotta", ["ataxia", "Purkinje loss", "cerebellum", "degeneration"], "Cerebellar folium showing thinned molecular layer and Purkinje dropout.", "cortical_layers", {"layers": 3, "highlight": 1, "cell_style": "purkinje", "curved": True, "sig": "inhib_badge"}),
            ("neurodegenerative_biomarker_csf", "CSF neurodegeneration biomarker panel", "clinical-medical", "sage_teal", ["NfL", "p-tau", "CSF biomarker", "diagnostics"], "Periventricular CSF compartment sampled for neurofilament and tau markers.", "brain_region", {"view": "sagittal", "region": "ventricles", "sig": "vesicle_cluster"}),
        ],
    ),
    # =========================================================================
    # Batch 106: Behavioral Neuroscience & Sleep Assays (50)
    # =========================================================================
    (
        "eb106_behavioral_neuroscience",
        "Behavioral Neuroscience, Motor & Sleep Assays",
        [
            ("morris_water_maze_pool", "Morris water maze spatial navigation", "labware-assays", "slate_blue", ["Morris water maze", "spatial memory", "hippocampus", "platform"], "Circular water pool divided into quadrants with hidden platform and swim track.", "maze_arena", {"maze": "morris_water"}),
            ("morris_water_maze_probe_trial", "Morris water maze probe trial", "labware-assays", "sage_teal", ["probe trial", "quadrant preference", "Morris maze", "memory"], "Spatial memory probe trial tracking target-quadrant search trajectory.", "maze_arena", {"maze": "morris_water", "sig": "ring_target"}),
            ("morris_water_maze_reversal", "Morris water maze reversal learning", "labware-assays", "dusty_plum", ["reversal learning", "flexibility", "water maze", "PFC"], "Spatial water maze assay testing cognitive flexibility after platform move.", "maze_arena", {"maze": "morris_water", "sig": "flow_arrows"}),
            ("elevated_plus_maze_anxiety", "Elevated plus maze anxiety assay", "labware-assays", "sage_teal", ["elevated plus maze", "EPM", "anxiety", "open arm"], "Cruciform elevated apparatus contrasting high-walled closed and open arms.", "maze_arena", {"maze": "elevated_plus"}),
            ("elevated_zero_maze_ring", "Elevated zero maze circular track", "labware-assays", "slate_blue", ["elevated zero maze", "EZM", "anxiety", "rodent"], "Annular elevated anxiety assay eliminating central ambiguity zone.", "maze_arena", {"maze": "barnes_maze", "sig": "bilateral_dots"}),
            ("open_field_arena_locomotion", "Open field locomotion and thigmotaxis", "labware-assays", "slate_blue", ["open field", "thigmotaxis", "anxiety", "locomotion"], "Square arena with inner center zone and tracked perimeter exploration path.", "maze_arena", {"maze": "open_field"}),
            ("novel_object_recognition_arena", "Novel object recognition arena", "labware-assays", "muted_ochre", ["NOR", "recognition memory", "open field", "perirhinal"], "Square behavioral arena testing exploration preference for novel object.", "maze_arena", {"maze": "open_field", "sig": "dual_channel"}),
            ("object_location_memory_arena", "Object location spatial memory arena", "labware-assays", "sage_teal", ["OLM", "spatial memory", "hippocampus", "arena"], "Open-field arena evaluating sensitivity to displaced object geometry.", "maze_arena", {"maze": "open_field", "sig": "ring_target"}),
            ("light_dark_transition_box", "Light-dark box anxiety assay", "labware-assays", "lab_graphite", ["light-dark box", "anxiety", "photophobia", "rodent"], "Partitioned behavioral box contrasting illuminated and dark chambers.", "maze_arena", {"maze": "three_chamber", "sig": "dual_channel"}),
            ("y_maze_spontaneous_alternation", "Y-maze spontaneous alternation assay", "labware-assays", "sage_teal", ["Y-maze", "working memory", "alternation", "spatial"], "Three-arm 120-degree Y-maze assessing spatial working memory.", "maze_arena", {"maze": "y_maze"}),
            ("t_maze_delayed_alternation", "T-maze delayed alternation task", "labware-assays", "slate_blue", ["T-maze", "working memory", "decision", "PFC"], "Bifurcating choice maze testing delayed rewarded arm alternation.", "maze_arena", {"maze": "y_maze", "sig": "dual_channel"}),
            ("radial_arm_spatial_maze", "Eight-arm radial spatial maze", "labware-assays", "dusty_plum", ["radial arm maze", "reference memory", "working memory", "spatial"], "Multi-hole circular radial choice apparatus assessing reference memory.", "maze_arena", {"maze": "barnes_maze", "sig": "flow_arrows"}),
            ("barnes_maze_escape_board", "Barnes circular hole-board maze", "labware-assays", "muted_ochre", ["Barnes maze", "spatial learning", "escape box", "dry maze"], "Circular brightly lit table ringed by 12 holes with one dark escape box.", "maze_arena", {"maze": "barnes_maze"}),
            ("barnes_maze_spatial_probe", "Barnes maze target-hole probe", "labware-assays", "terracotta", ["Barnes maze", "probe", "hippocampus", "memory"], "Circular hole-board spatial memory probe targeting shaded escape hole.", "maze_arena", {"maze": "barnes_maze", "sig": "ring_target"}),
            ("three_chamber_social_assay", "Three-chamber social interaction assay", "labware-assays", "slate_blue", ["three-chamber", "sociability", "social novelty", "autism"], "Three-compartment arena with doorway partitions and wire interaction cups.", "maze_arena", {"maze": "three_chamber"}),
            ("social_novelty_preference_test", "Social novelty preference chamber", "labware-assays", "sage_teal", ["social novelty", "CA2", "three-chamber", "behavior"], "Three-chamber apparatus testing preference for unfamiliar conspecific.", "maze_arena", {"maze": "three_chamber", "sig": "excit_badge"}),
            ("resident_intruder_aggression_box", "Resident-intruder social arena", "labware-assays", "terracotta", ["resident-intruder", "social behavior", "VMH", "aggression"], "Home-cage arena evaluating territorial and social interaction bouts.", "maze_arena", {"maze": "open_field", "sig": "excit_badge"}),
            ("fear_conditioning_shock_chamber", "Contextual and cued fear conditioning box", "labware-assays", "terracotta", ["fear conditioning", "freezing", "amygdala", "shock grid"], "Sound-attenuated conditioning chamber with floor shock grid, speaker, and cue light.", "operant_motor", {"rig": "fear_conditioning"}),
            ("fear_extinction_context_box", "Fear extinction recall chamber", "labware-assays", "sage_teal", ["fear extinction", "mPFC", "amygdala", "conditioning"], "Conditioning chamber presenting unreinforced auditory cue to extinguish fear.", "operant_motor", {"rig": "fear_conditioning", "sig": "inhib_badge"}),
            ("active_avoidance_shuttle_box", "Two-way active avoidance shuttle box", "labware-assays", "muted_ochre", ["active avoidance", "shuttle box", "instrumental", "behavior"], "Divided conditioning chamber measuring cue-triggered escape shuttling.", "maze_arena", {"maze": "three_chamber", "sig": "flow_arrows"}),
            ("passive_avoidance_step_through", "Step-through passive avoidance box", "labware-assays", "dusty_plum", ["passive avoidance", "inhibitory avoidance", "memory", "conditioning"], "Chamber pairing dark-compartment entry with mild aversive conditioning.", "operant_motor", {"rig": "fear_conditioning", "sig": "ring_target"}),
            ("conditioned_place_preference", "Conditioned place preference chamber", "labware-assays", "muted_ochre", ["CPP", "reward", "addiction", "striatum"], "Three-chamber preference apparatus pairing distinct contexts with reward.", "maze_arena", {"maze": "three_chamber", "sig": "vesicle_cluster"}),
            ("operant_conditioning_lever_box", "Operant lever-press conditioning box", "labware-assays", "slate_blue", ["operant box", "lever press", "reward", "reinforcement"], "Behavioral chamber equipped with response lever, cue lamps, and food magazine.", "operant_motor", {"rig": "operant_box"}),
            ("operant_nose_poke_five_choice", "Five-choice serial reaction time box", "labware-assays", "sage_teal", ["5-CSRTT", "attention", "impulsivity", "operant"], "Operant chamber testing visual attention and premature response inhibition.", "operant_motor", {"rig": "operant_box", "sig": "dual_channel"}),
            ("operant_progressive_ratio_box", "Progressive-ratio motivation operant box", "labware-assays", "muted_ochre", ["progressive ratio", "motivation", "dopamine", "operant"], "Operant lever chamber measuring breakpoint effort for food reward.", "operant_motor", {"rig": "operant_box", "sig": "excit_badge"}),
            ("operant_self_administration_rig", "Intravenous self-administration chamber", "labware-assays", "terracotta", ["self-administration", "reinforcement", "operant", "reward"], "Operant lever box paired with cue-locked reinforcer delivery.", "operant_motor", {"rig": "operant_box", "sig": "stim_pulse"}),
            ("two_alternative_forced_choice", "Two-alternative forced-choice task box", "labware-assays", "dusty_plum", ["2AFC", "decision making", "psychophysics", "operant"], "Dual-port operant chamber quantifying perceptual decision thresholds.", "operant_motor", {"rig": "operant_box", "sig": "bilateral_dots"}),
            ("rotarod_motor_coordination", "Accelerating rotarod motor assay", "labware-assays", "lab_graphite", ["rotarod", "motor coordination", "cerebellum", "balance"], "Horizontal rotating drum partitioned into lanes measuring fall latency.", "operant_motor", {"rig": "rotarod"}),
            ("rotarod_motor_learning_curve", "Rotarod multi-day motor learning", "labware-assays", "sage_teal", ["rotarod", "motor learning", "striatum", "cerebellum"], "Accelerating rotarod drum tracking skill acquisition across trials.", "operant_motor", {"rig": "rotarod", "sig": "excit_badge"}),
            ("gait_analysis_walkway", "Automated optical gait analysis walkway", "labware-assays", "slate_blue", ["gait analysis", "stride length", "paw print", "locomotion"], "Illuminated glass corridor capturing alternating paw-print cadence and stride.", "operant_motor", {"rig": "gait_walkway"}),
            ("gait_ataxia_irregular_stride", "Ataxic irregular gait walkway trace", "clinical-medical", "terracotta", ["ataxia", "gait", "cerebellum", "base of support"], "Gait walkway revealing widened base of support and asymmetric paw placement.", "operant_motor", {"rig": "gait_walkway", "sig": "scale_bar"}),
            ("beam_walk_balance_assay", "Narrow balance-beam motor assay", "labware-assays", "muted_ochre", ["balance beam", "foot slips", "motor", "cerebellum"], "Narrow elevated corridor quantifying fine balance and hindlimb slips.", "operant_motor", {"rig": "gait_walkway", "sig": "flow_arrows"}),
            ("voluntary_running_wheel", "Voluntary cage running wheel", "labware-assays", "sage_teal", ["running wheel", "exercise", "circadian", "neurogenesis"], "Spoked exercise wheel mounted on stand recording voluntary locomotor bouts.", "operant_motor", {"rig": "running_wheel"}),
            ("head_fixed_spherical_treadmill", "Head-fixed virtual-reality treadmill wheel", "labware-assays", "slate_blue", ["virtual reality", "treadmill", "head-fixed", "navigation"], "Rotary treadmill wheel supporting head-fixed two-photon navigation.", "operant_motor", {"rig": "running_wheel", "sig": "ring_target"}),
            ("motorized_endurance_treadmill", "Motorized forced-running treadmill", "labware-assays", "lab_graphite", ["treadmill", "endurance", "motor", "exercise"], "Controlled-speed running wheel assay measuring neuromuscular fatigue.", "operant_motor", {"rig": "running_wheel", "sig": "scale_bar"}),
            ("grip_strength_forelimb_meter", "Forelimb neuromuscular grip strength", "labware-assays", "terracotta", ["grip strength", "neuromuscular", "ALS", "motor"], "Force-measuring horizontal bar assay quantifying forelimb muscle tension.", "operant_motor", {"rig": "rotarod", "sig": "scale_bar"}),
            ("acoustic_startle_ppi_chamber", "Acoustic startle and prepulse inhibition", "labware-assays", "dusty_plum", ["PPI", "startle", "sensorimotor gating", "auditory"], "Sound chamber with accelerometer floor measuring prepulse startle gating.", "operant_motor", {"rig": "fear_conditioning", "sig": "wave_tag"}),
            ("hot_plate_thermal_nociception", "Thermal nociception latency chamber", "labware-assays", "terracotta", ["hot plate", "nociception", "analgesia", "pain"], "Temperature-controlled behavioral floor measuring nociceptive withdrawal.", "operant_motor", {"rig": "fear_conditioning", "sig": "scale_bar"}),
            ("sucrose_preference_anhedonia", "Two-bottle sucrose preference assay", "labware-assays", "muted_ochre", ["sucrose preference", "anhedonia", "reward", "depression"], "Dual-choice home-cage assay quantifying hedonic reward preference.", "operant_motor", {"rig": "operant_box", "sig": "vesicle_cluster"}),
            ("forced_swim_immobility_assay", "Behavioral despair immobility cylinder", "labware-assays", "slate_blue", ["immobility", "stress", "antidepressant", "behavior"], "Circular water test arena quantifying active swimming versus immobility.", "maze_arena", {"maze": "morris_water", "sig": "inhib_badge"}),
            ("sleep_polysomnography_hypnogram", "Sleep polysomnography hypnogram", "clinical-medical", "slate_blue", ["polysomnography", "hypnogram", "REM", "NREM", "sleep"], "Overnight stair-step sleep architecture plot across Wake, REM, and N1-N3.", "sleep_hypnogram", {"mode": "hypnogram"}),
            ("rem_sleep_architecture_hypnogram", "REM sleep fragmentation hypnogram", "clinical-medical", "dusty_plum", ["REM sleep", "hypnogram", "sleep disorder", "polysomnography"], "Sleep stage hypnogram highlighting cyclic REM episodes and arousals.", "sleep_hypnogram", {"mode": "hypnogram", "sig": "ring_target"}),
            ("sleep_deprivation_recovery_plot", "Sleep deprivation slow-wave rebound", "clinical-medical", "terracotta", ["sleep deprivation", "SWA rebound", "homeostasis", "N3"], "Recovery hypnogram showing deepened slow-wave N3 rebound after sleep loss.", "sleep_hypnogram", {"mode": "hypnogram", "sig": "excit_badge"}),
            ("circadian_double_plot_actogram", "Circadian rhythm double-plot actogram", "labware-assays", "sage_teal", ["actogram", "circadian", "free-running", "SCN"], "Multi-day double-plotted locomotor activity bars showing circadian phase shift.", "sleep_hypnogram", {"mode": "actogram"}),
            ("circadian_jet_lag_reentrainment", "Circadian light-pulse phase shift", "labware-assays", "muted_ochre", ["phase shift", "jet lag", "entrainment", "circadian"], "Actogram demonstrating progressive re-entrainment after light-dark shift.", "sleep_hypnogram", {"mode": "actogram", "sig": "flow_arrows"}),
            ("circadian_constant_darkness_tau", "Free-running circadian period tau", "labware-assays", "dusty_plum", ["free-running", "constant darkness", "tau", "actogram"], "Double-plotted actogram tracking endogenous circadian drift in darkness.", "sleep_hypnogram", {"mode": "actogram", "sig": "scale_bar"}),
            ("sleep_spindle_k_complex_eeg", "N2 sleep spindle and K-complex trace", "clinical-medical", "slate_blue", ["sleep spindle", "K-complex", "N2 sleep", "EEG"], "Waxing-waning 12-14 Hz thalamocortical spindle burst on slow background.", "ephys_trace", {"kind": "lfp_wave", "cycles": 7.0, "amp": 15, "harm": 0.3, "sig": "ring_target"}),
            ("ultrasonic_vocalization_spectrog", "Rodent ultrasonic vocalization bouts", "labware-assays", "sage_teal", ["USV", "vocalization", "social", "communication"], "High-frequency acoustic call burst histogram during social interaction.", "ephys_trace", {"kind": "psth", "sig": "wave_tag"}),
            ("pose_estimation_open_field_track", "Markerless pose-tracking open field", "labware-assays", "dusty_plum", ["pose estimation", "tracking", "open field", "ethology"], "Open-field trajectory segmented into behavioral syllables and zone occupancy.", "maze_arena", {"maze": "open_field", "sig": "flow_arrows"}),
            ("automated_home_cage_ethogram", "Automated 24-hour home-cage ethogram", "labware-assays", "lab_graphite", ["home cage", "ethogram", "circadian", "phenotyping"], "Continuous multi-day behavioral activity actogram from home-cage monitoring.", "sleep_hypnogram", {"mode": "actogram", "sig": "dual_channel"}),
        ],
    ),
])


def build_shard_09() -> Dict[str, Any]:
    batches_data: List[Dict[str, Any]] = []
    svg_map: Dict[str, str] = {}

    for b_idx, (batch_id, batch_title, items) in enumerate(BATCH_SPECS):
        bnum = 97 + b_idx
        icons_meta: List[Dict[str, Any]] = []
        for i_idx, (slug, title, category, palette, tags, brief, archetype, cfg) in enumerate(items):
            iid = f"fs_ed_neu_{slug}"
            p = _pal(palette, category)
            render_fn = ARCHETYPES[archetype]
            els = render_fn(p, cfg)
            els = _apply_variant_signature(els, p, cfg, i_idx)
            svg_text = svg_doc(f"{title} ({iid})", els)
            svg_map[iid] = svg_text

            colors = palette_colors(palette)
            if category == "animals-anatomy" and (TISSUE_HEXES[0] in svg_text or TISSUE_HEXES[1] in svg_text):
                colors = list(colors) + [h for h in TISSUE_HEXES if h in svg_text]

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
        batches_data.append(
            {
                "batch_id": batch_id,
                "batch_number": bnum,
                "title": batch_title,
                "icons": icons_meta,
            }
        )

    return write_shard(
        shard_index=9,
        batches_data=batches_data,
        svg_map=svg_map,
        expected_prefix="fs_ed_neu_",
        expected_start_batch=97,
        expected_batch_count=10,
        expected_per_batch=50,
    )


def main() -> int:
    summary = build_shard_09()
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
