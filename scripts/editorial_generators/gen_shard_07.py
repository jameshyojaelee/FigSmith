#!/usr/bin/env python3
"""Shard 07 generator for FigSmith Editorial Flat-Scientific (CC0-1.0) expansion.

Domain: Spatial Omics, Single-Cell Multi-Omics, Proteomics & Computational Biology
Batches: 77..86 (10 batches x 50 icons = 500 unique icons)
Prefix: fs_ed_omx_
"""
from __future__ import annotations

import hashlib
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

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
# Deterministic geometry helpers (strictly within [16, 16, 112, 112])
# ---------------------------------------------------------------------------


def _clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def _seed_float(seed: int, salt: int = 0) -> float:
    h = hashlib.md5(f"{seed}:{salt}".encode("utf-8")).digest()
    return int.from_bytes(h[:4], "big") / 0xFFFFFFFF


def _arrow_head(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    stroke: str,
    size: float = 4.5,
    sw: float = 1.1,
    role: str = "detail",
) -> str:
    ang = math.atan2(y2 - y1, x2 - x1)
    a1 = ang + math.radians(148)
    a2 = ang - math.radians(148)
    p1 = (x2 + size * math.cos(a1), y2 + size * math.sin(a1))
    p2 = (x2 + size * math.cos(a2), y2 + size * math.sin(a2))
    d = f"M{fmt(p1[0])},{fmt(p1[1])} L{fmt(x2)},{fmt(y2)} L{fmt(p2[0])},{fmt(p2[1])}"
    return path(d, stroke=stroke, sw=sw, role=role)


def _axes(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    stroke: str,
    *,
    ticks: int = 0,
    frame: bool = False,
) -> List[str]:
    els: List[str] = []
    if frame:
        els.append(rect(x0, y0, x1 - x0, y1 - y0, fill=WHITE_LUMEN, stroke=stroke, sw=1.35, role="contour", data_role="lumen"))
    else:
        els.append(
            path(
                f"M{fmt(x0)},{fmt(y0)} V{fmt(y1)} H{fmt(x1)}",
                stroke=stroke,
                sw=1.4,
                role="contour",
            )
        )
    if ticks > 0:
        for i in range(1, ticks + 1):
            tx = x0 + (x1 - x0) * i / (ticks + 1)
            ty = y0 + (y1 - y0) * i / (ticks + 1)
            els.append(line(tx, y1, tx, y1 + 2.5, stroke=stroke, sw=0.95))
            els.append(line(x0 - 2.5, ty, x0, ty, stroke=stroke, sw=0.95))
    return els


# ---------------------------------------------------------------------------
# 1. SPATIAL TRANSCRIPTOMICS RENDERERS (Batch 77)
# ---------------------------------------------------------------------------


def render_spatial_array(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Capture array slide with hex/grid spots, fiducials, optional tissue blob or oligo zoom."""
    mode = cfg.get("mode", "hex")
    seed = cfg.get("seed", 1)
    els: List[str] = [
        rect(18, 20, 92, 88, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"),
        rect(25, 27, 78, 74, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"),
    ]
    # Fiducial corner squares or circles
    fid_r = 2.0
    for fx, fy in ((21.5, 23.5), (106.5, 23.5), (21.5, 104.5), (106.5, 104.5)):
        els.append(circle(fx, fy, fid_r, fill=p["shade"], stroke="none"))

    if mode == "hex":
        rows, cols = cfg.get("rows", 4), cfg.get("cols", 5)
        for r in range(rows):
            for c in range(cols):
                cx = 35 + c * 13.5 + (6.5 if r % 2 == 1 else 0)
                if cx > 97:
                    continue
                cy = 37 + r * 14.5
                v = _seed_float(seed, r * 10 + c)
                fill = p["shade"] if v > 0.65 else (p["base"] if v > 0.3 else p["tint"])
                els.append(circle(cx, cy, 4.0, fill=fill, stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "square_grid":
        n = cfg.get("n", 4)
        step = 62.0 / n
        for r in range(n):
            for c in range(n):
                x = 33 + c * step
                y = 33 + r * step
                v = _seed_float(seed, r * 7 + c)
                fill = p["shade"] if v > 0.66 else (p["base"] if v > 0.33 else p["tint"])
                els.append(rect(x + 1.5, y + 1.5, step - 3.0, step - 3.0, rx=1.8, fill=fill, stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "tissue_overlay":
        # Organic tissue section contour over spot array
        els.append(
            path(
                "M34,62 C32,42 50,33 68,36 C86,39 96,52 94,70 C92,86 76,94 58,92 C40,90 36,78 34,62 Z",
                fill=p["tint"],
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
            )
        )
        for r in range(4):
            for c in range(4):
                cx = 42 + c * 14
                cy = 43 + r * 14
                if (cx - 64) ** 2 + (cy - 64) ** 2 <= 28 ** 2:
                    v = _seed_float(seed, r * 5 + c)
                    fill = p["shade"] if v > 0.55 else p["base"]
                    els.append(circle(cx, cy, 3.6, fill=fill, stroke=p["stroke"], sw=0.95))
    elif mode == "oligo_capture":
        # Cross-section of glass slide with vertical barcoded capture probes + mRNA poly-A
        els = [
            rect(18, 86, 92, 16, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"),
            rect(26, 80, 76, 6, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"),
        ]
        n_probes = cfg.get("n", 5)
        for i in range(n_probes):
            x = 34 + i * (60.0 / max(1, n_probes - 1))
            els.append(line(x, 80, x, 44, stroke=p["stroke"], sw=1.2, role="detail"))
            # Barcode bands
            els.append(rect(x - 3.2, 64, 6.4, 5, rx=1, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=0.9))
            els.append(rect(x - 3.2, 54, 6.4, 5, rx=1, fill=p["tint"], stroke=p["stroke"], sw=0.9))
            # Captured transcript wavy loop
            els.append(path(f"M{fmt(x)},44 Q{fmt(x+5)},36 {fmt(x)},28 Q{fmt(x-5)},24 {fmt(x+2)},20", stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(circle(x, 28, 2.3, fill=p["shade"], stroke="none"))
    elif mode == "deconvolution":
        # Pie-like segmented spots inside array showing mixed cell-type proportions
        centers = [(44, 46), (84, 46), (64, 64), (44, 82), (84, 82)]
        for idx, (cx, cy) in enumerate(centers):
            r = 10.5 if idx == 2 else 8.5
            els.append(circle(cx, cy, r, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            ang1 = math.radians(-90 + (seed * 37 + idx * 55) % 120)
            ang2 = ang1 + math.radians(130)
            x1, y1 = cx + r * math.cos(ang1), cy + r * math.sin(ang1)
            x2, y2 = cx + r * math.cos(ang2), cy + r * math.sin(ang2)
            els.append(
                path(
                    f"M{fmt(cx)},{fmt(cy)} L{fmt(x1)},{fmt(y1)} A{fmt(r)},{fmt(r)} 0 0 1 {fmt(x2)},{fmt(y2)} Z",
                    fill=p["shade"],
                    stroke=p["stroke"],
                    sw=0.95,
                    role="detail",
                )
            )
            ang3 = ang2 + math.radians(110)
            x3, y3 = cx + r * math.cos(ang3), cy + r * math.sin(ang3)
            els.append(
                path(
                    f"M{fmt(cx)},{fmt(cy)} L{fmt(x2)},{fmt(y2)} A{fmt(r)},{fmt(r)} 0 0 1 {fmt(x3)},{fmt(y3)} Z",
                    fill=p["base"],
                    stroke=p["stroke"],
                    sw=0.95,
                    role="detail",
                )
            )
    return svg_doc(title, els)


def render_bead_puck(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Circular barcoded bead puck or zoomed single barcoded micro-bead."""
    mode = cfg.get("mode", "puck")
    seed = cfg.get("seed", 1)
    els: List[str] = []
    if mode == "puck":
        els.append(circle(64, 64, 44, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 38, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))
        # Concentric rings of beads
        els.append(circle(64, 64, 4.8, fill=p["shade"], stroke=p["stroke"], sw=0.95))
        ring1 = cfg.get("ring1", 6)
        ring2 = cfg.get("ring2", 12)
        for i in range(ring1):
            a = math.radians(i * 360.0 / ring1 + seed * 15)
            bx, by = 64 + 14 * math.cos(a), 64 + 14 * math.sin(a)
            els.append(circle(bx, by, 4.2, fill=p["base"] if i % 2 == 0 else p["shade"], stroke=p["stroke"], sw=0.95))
        for i in range(ring2):
            a = math.radians(i * 360.0 / ring2 + seed * 9)
            bx, by = 64 + 28 * math.cos(a), 64 + 28 * math.sin(a)
            f = p["tint"] if i % 3 == 0 else (p["base"] if i % 3 == 1 else p["shade"])
            els.append(circle(bx, by, 3.8, fill=f, stroke=p["stroke"], sw=0.95))
    else:
        # Zoomed single bead with radiating oligo barcode stems
        els.append(circle(64, 64, 22, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 14, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        n_rays = cfg.get("rays", 8)
        for i in range(n_rays):
            a = math.radians(i * 360.0 / n_rays + seed * 12)
            x1, y1 = 64 + 22 * math.cos(a), 64 + 22 * math.sin(a)
            x2, y2 = 64 + 41 * math.cos(a), 64 + 41 * math.sin(a)
            xm, ym = 64 + 32 * math.cos(a), 64 + 32 * math.sin(a)
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.15, role="detail"))
            els.append(circle(xm, ym, 2.8, fill=p["shade"] if i % 2 == 0 else p["tint"], stroke=p["stroke"], sw=0.9))
            els.append(circle(x2, y2, 3.2, fill=p["base"] if i % 2 == 0 else p["shade"], stroke=p["stroke"], sw=0.95))
    return svg_doc(title, els)


def render_in_situ_probe(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """In situ hybridization probe, padlock RCA amplicon, or cyclic optical barcode imaging."""
    mode = cfg.get("mode", "cyclic")
    seed = cfg.get("seed", 1)
    els: List[str] = []
    if mode == "cyclic":
        # Optical objective cone over tissue plane with multi-cycle fluorescent barcode dots
        els.append(polygon([(46, 18), (82, 18), (74, 34), (54, 34)], fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(52, 34, 24, 5, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(polygon([(54, 39), (74, 39), (94, 72), (34, 72)], fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(20, 72, 88, 12, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Cyclic barcode strip underneath (4 rounds x 5 spots)
        for c in range(5):
            cx = 32 + c * 16
            els.append(circle(cx, 78, 3.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, data_role="lumen"))
            for r in range(2):
                ry = 92 + r * 10
                v = _seed_float(seed, c * 4 + r)
                fill = p["shade"] if v > 0.6 else (p["base"] if v > 0.3 else p["tint"])
                els.append(rect(cx - 5, ry, 10, 6.5, rx=1.5, fill=fill, stroke=p["stroke"], sw=0.95))
    elif mode == "padlock":
        # Target mRNA strand + circularized padlock probe + rolling circle amplicon
        els.append(path("M18,78 Q42,70 64,78 T110,78", stroke=p["stroke"], sw=1.45, role="contour"))
        for i in range(6):
            tx = 26 + i * 15
            els.append(line(tx, 78, tx, 84, stroke=p["stroke"], sw=1.0))
        els.append(circle(64, 54, 22, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 54, 13, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"))
        # Fluorophore tags around padlock
        n_tags = cfg.get("tags", 5)
        for i in range(n_tags):
            a = math.radians(-160 + i * (140.0 / max(1, n_tags - 1)))
            x1, y1 = 64 + 22 * math.cos(a), 54 + 22 * math.sin(a)
            x2, y2 = 64 + 33 * math.cos(a), 54 + 33 * math.sin(a)
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.05))
            els.append(circle(x2, y2, 3.6, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=0.95))
        els.append(rect(56, 70, 16, 6, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    else:
        # Split-probe / HCR hairpin cascade
        els.append(line(18, 92, 110, 92, stroke=p["stroke"], sw=1.45, role="contour"))
        for i in range(4):
            bx = 30 + i * 22
            els.append(path(f"M{fmt(bx)},92 V68 Q{fmt(bx)},58 {fmt(bx+8)},58 Q{fmt(bx+16)},58 {fmt(bx+16)},68 V82", stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(circle(bx + 8, 48 - (i % 2) * 10, 5.5, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.0))
            els.append(line(bx + 8, 58, bx + 8, 53.5 - (i % 2) * 10, stroke=p["stroke"], sw=1.0))
        els.append(rect(24, 22, 80, 12, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        for j in range(6):
            els.append(circle(34 + j * 12, 28, 2.6, fill=p["shade"] if (j + seed) % 2 == 0 else p["base"], stroke="none"))
    return svg_doc(title, els)


def render_tissue_segmentation(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Voronoi cell segmentation mask, spatial neighborhood graph, or ligand-receptor field."""
    mode = cfg.get("mode", "voronoi")
    seed = cfg.get("seed", 1)
    els: List[str] = [
        rect(18, 18, 92, 92, rx=7, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"),
    ]
    # 7 polygonal cell tiles covering interior cleanly
    cells = [
        [(22, 22), (56, 22), (60, 48), (38, 56), (22, 46)],
        [(56, 22), (106, 22), (106, 50), (80, 54), (60, 48)],
        [(22, 46), (38, 56), (44, 82), (22, 86)],
        [(38, 56), (60, 48), (80, 54), (76, 80), (44, 82)],
        [(80, 54), (106, 50), (106, 84), (76, 80)],
        [(22, 86), (44, 82), (66, 106), (22, 106)],
        [(44, 82), (76, 80), (106, 84), (106, 106), (66, 106)],
    ]
    centroids = [(41, 38), (83, 37), (31, 68), (60, 65), (92, 68), (38, 95), (78, 94)]
    fills = [p["tint"], p["base"], p["base"], p["shade"], p["tint"], p["shade"], p["base"]]

    if mode == "voronoi":
        for idx, poly_pts in enumerate(cells):
            f = fills[(idx + seed) % len(fills)]
            els.append(polygon(poly_pts, fill=f, stroke=p["stroke"], sw=1.2, role="detail"))
            cx, cy = centroids[idx]
            els.append(circle(cx, cy, 4.2, fill=WHITE_LUMEN if f == p["shade"] else p["tint"], stroke=p["stroke"], sw=0.95, data_role="lumen" if f == p["shade"] else None))
    elif mode == "graph":
        for idx, poly_pts in enumerate(cells):
            els.append(polygon(poly_pts, fill=WHITE_LUMEN if idx % 2 == 0 else p["tint"], stroke=p["stroke"], sw=0.95, role="detail", data_role="lumen" if idx % 2 == 0 else None))
        edges = [(0, 1), (0, 2), (0, 3), (1, 3), (1, 4), (2, 3), (3, 4), (2, 5), (3, 5), (3, 6), (4, 6), (5, 6)]
        for u, v in edges:
            x1, y1 = centroids[u]
            x2, y2 = centroids[v]
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.15, dash="3 2" if (u + v + seed) % 3 == 0 else None))
        for idx, (cx, cy) in enumerate(centroids):
            r = 5.6 if idx == 3 else 4.3
            els.append(circle(cx, cy, r, fill=p["shade"] if idx in (0, 3, 6) else p["base"], stroke=p["stroke"], sw=1.0))
    elif mode == "ligand_field":
        # Two spatial domains with directional ligand-receptor signaling arrows across boundary
        els.append(path("M20,20 H66 C60,44 72,72 60,108 H20 Z", fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(path("M66,20 H108 V108 H60 C72,72 60,44 66,20 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="detail", data_role="lumen"))
        for idx, y in enumerate((34, 54, 74, 94)):
            x_left = 40 + (idx % 2) * 6
            x_right = 88 - (idx % 2) * 6
            els.append(circle(x_left, y, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
            els.append(circle(x_right, y, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
            els.append(line(x_left + 7, y, x_right - 8, y, stroke=p["stroke"], sw=1.2))
            els.append(_arrow_head(x_left + 7, y, x_right - 7, y, stroke=p["stroke"], size=4.2))
            els.append(circle((x_left + x_right) / 2, y - 4, 2.0, fill=p["shade"], stroke="none"))
    return svg_doc(title, els)


def render_serial_section_stack(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Isometric 3D stack of serial tissue sections with Z-registration pins."""
    n_slices = cfg.get("slices", 4)
    has_pins = cfg.get("pins", True)
    has_roi = cfg.get("roi", False)
    els: List[str] = []
    dy = 16.0 if n_slices == 4 else (20.0 if n_slices == 3 else 13.0)
    top_y = 26.0
    for i in range(n_slices - 1, -1, -1):
        y = top_y + i * dy
        pts = [(64, y), (106, y + 14), (64, y + 28), (22, y + 14)]
        fill = p["tint"] if i % 2 == 0 else WHITE_LUMEN
        els.append(polygon(pts, fill=fill, stroke=p["stroke"], sw=1.35, role="contour", data_role="lumen" if fill == WHITE_LUMEN else None))
        # Tissue blob silhouette on each slice
        els.append(ellipse(64, y + 14, 18 - i * 1.2, 7.5 - i * 0.4, fill=p["base"] if i == 0 else p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    if has_pins:
        for px in (44, 84):
            els.append(line(px, top_y + 14, px, top_y + (n_slices - 1) * dy + 14, stroke=p["stroke"], sw=1.1, dash="3 2"))
            els.append(circle(px, top_y + 14, 2.5, fill=p["shade"], stroke=p["stroke"], sw=0.9))
    if has_roi:
        els.append(rect(56, top_y + 6, 16, (n_slices - 1) * dy + 16, rx=2, fill="none", stroke=p["stroke"], sw=1.25, role="detail"))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# 2. SINGLE-CELL MULTI-OMICS RENDERERS (Batch 78)
# ---------------------------------------------------------------------------


def render_droplet_microfluidic(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Microfluidic droplet encapsulation chip with junction variants."""
    mode = cfg.get("mode", "cross")
    els: List[str] = [
        rect(16, 20, 96, 88, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"),
    ]
    if mode == "cross":
        els.append(
            path(
                "M16,56 H42 V20 H54 V56 H112 V72 H54 V108 H42 V72 H16 Z",
                fill=WHITE_LUMEN,
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
                data_role="lumen",
            )
        )
        # Incoming cell + bead
        els.append(circle(28, 64, 4.8, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(circle(48, 34, 4.4, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        # Encapsulated droplets
        for dx in (68, 86, 102):
            els.append(circle(dx, 64, 6.2, fill=p["tint"], stroke=p["stroke"], sw=1.1))
            els.append(circle(dx - 1.6, 64, 2.2, fill=p["base"], stroke="none"))
            els.append(circle(dx + 1.8, 64, 1.8, fill=p["shade"], stroke="none"))
    elif mode == "y_merge":
        els.append(
            path(
                "M16,34 L48,56 H112 V72 H48 L16,94 V80 L38,64 L16,48 Z",
                fill=WHITE_LUMEN,
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
                data_role="lumen",
            )
        )
        els.append(circle(26, 44, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(circle(26, 84, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        for dx in (62, 82, 100):
            els.append(ellipse(dx, 64, 6.8, 5.6, fill=p["tint"], stroke=p["stroke"], sw=1.1))
            els.append(circle(dx, 64, 2.4, fill=p["shade"], stroke="none"))
    elif mode == "double_emulsion":
        els.append(rect(16, 48, 96, 32, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour", data_role="lumen"))
        for dx in (34, 64, 94):
            els.append(circle(dx, 64, 11.5, fill=p["tint"], stroke=p["stroke"], sw=1.2))
            els.append(circle(dx, 64, 7.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, data_role="lumen"))
            els.append(circle(dx, 64, 3.2, fill=p["shade"], stroke="none"))
    else:
        # Droplet sorting fork
        els.append(
            path(
                "M16,56 H60 L112,30 V46 L72,64 L112,82 V98 L60,72 H16 Z",
                fill=WHITE_LUMEN,
                stroke=p["stroke"],
                sw=1.3,
                role="contour",
                data_role="lumen",
            )
        )
        els.append(circle(32, 64, 5.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(circle(50, 64, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.append(circle(84, 46, 5.0, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.append(circle(98, 39, 5.0, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.append(circle(86, 81, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(rect(56, 38, 12, 8, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    return svg_doc(title, els)


def render_split_pool_plates(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Combinatorial split-pool indexing with microplates, pooling funnel, and barcode ribbon."""
    rounds = cfg.get("rounds", 3)
    els: List[str] = []
    # Top microplate
    els.append(rect(22, 18, 84, 30, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    for r in range(2):
        for c in range(6):
            els.append(circle(32 + c * 12.8, 28 + r * 11, 3.5, fill=p["shade"] if (r + c) % 2 == 0 else WHITE_LUMEN, stroke=p["stroke"], sw=0.9, data_role="well" if (r + c) % 2 != 0 else None))
    # Pooling arrows into central tube/pool
    for sx in (36, 64, 92):
        els.append(line(sx, 48, 64, 66, stroke=p["stroke"], sw=1.15))
    els.append(circle(64, 70, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(64, 70, 3.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, data_role="lumen"))
    # Multi-segment combinatorial barcode ribbon at bottom
    seg_w = 80.0 / rounds
    for i in range(rounds):
        x = 24 + i * seg_w
        fill = [p["shade"], p["base"], p["tint"], p["shade"]][i % 4]
        els.append(rect(x, 90, seg_w - 2, 14, rx=2.5, fill=fill, stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(line(64, 78.5, 64, 88, stroke=p["stroke"], sw=1.2))
    els.append(_arrow_head(64, 78.5, 64, 89, stroke=p["stroke"], size=4.0))
    return svg_doc(title, els)


def render_multiome_nucleus(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Single-cell multiome: cell/nucleus with chromatin ATAC peaks, mRNA, or surface ADT/HTO tags."""
    mode = cfg.get("mode", "joint")
    els: List[str] = []
    if mode in ("joint", "cite", "hto"):
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 18, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Right-handed B-DNA chromatin helix inside nucleus (130 deg major/minor groove)
        els.extend(bdna_helix(51, 64, 77, 64, amp=4.8, turns=1.35, p=p, n_rungs=5, sw=1.15))
    else:
        # Isolated nucleus with pores
        els.append(circle(64, 64, 32, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 24, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(64, 64, 9, fill=p["shade"], stroke=p["stroke"], sw=1.0))

    if mode == "joint":
        # Open chromatin accessibility peaks on top + mRNA squiggles on bottom
        els.append(path("M36,24 L46,24 L52,16 L58,24 L68,24 L74,17 L80,24 L92,24", stroke=p["stroke"], sw=1.3, role="contour"))
        for i in range(4):
            mx = 36 + i * 18
            els.append(path(f"M{fmt(mx)},102 Q{fmt(mx+5)},96 {fmt(mx+10)},102", stroke=p["stroke"], sw=1.2))
            els.append(circle(mx + 10, 102, 2.2, fill=p["shade"], stroke="none"))
    elif mode in ("cite", "hto"):
        # Y-shaped antibody-oligo conjugates around plasma membrane
        n_ab = cfg.get("n_ab", 6)
        for i in range(n_ab):
            a = math.radians(i * 360.0 / n_ab - 90)
            x1, y1 = 64 + 34 * math.cos(a), 64 + 34 * math.sin(a)
            x2, y2 = 64 + 44 * math.cos(a), 64 + 44 * math.sin(a)
            els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.25))
            els.append(circle(x2, y2, 3.6, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=0.95))
    else:
        # Nuclear pore complexes around envelope
        for i in range(8):
            a = math.radians(i * 45)
            px, py = 64 + 32 * math.cos(a), 64 + 32 * math.sin(a)
            els.append(circle(px, py, 3.4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, data_role="lumen"))
    return svg_doc(title, els)


def render_repertoire_clones(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """TCR/BCR receptor heterodimer paired with clonal repertoire distribution."""
    mode = cfg.get("mode", "tcr")
    els: List[str] = []
    if mode == "tcr":
        # Two transmembrane chains embedded in a true lipid bilayer with clean receptor gaps
        els.extend(
            lipid_bilayer(
                18,
                110,
                93,
                6.0,
                p,
                head_r=1.7,
                gap_ranges=[(44, 52), (76, 84)],
                max_heads_per_leaflet=14,
            )
        )
        for cx, fill in ((48, p["base"]), (80, p["shade"])):
            els.append(line(cx, 102, cx, 74, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(rect(cx - 8, 52, 16, 22, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(rect(cx - 9, 26, 18, 24, rx=6, fill=fill, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(56, 66, 72, 66, stroke=p["stroke"], sw=1.1, dash="2 2"))
        els.append(path("M48,26 Q64,16 80,26", stroke=p["stroke"], sw=1.3, role="detail"))
    else:
        # Clonal expansion treemap / bubble pack
        els.append(rect(18, 18, 92, 92, rx=7, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour", data_role="lumen"))
        bubbles = [(44, 46, 18, p["shade"]), (80, 42, 13, p["base"]), (76, 76, 15, p["base"]), (40, 82, 10, p["tint"]), (94, 62, 7, p["tint"]), (58, 92, 7, p["shade"]), (28, 66, 6, p["tint"])]
        for bx, by, br, bf in bubbles:
            els.append(circle(bx, by, br, fill=bf, stroke=p["stroke"], sw=1.15, role="detail"))
    return svg_doc(title, els)


def render_lineage_perturb_tree(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Lineage barcoding phylogenetic tree or CRISPR Perturb-seq guide-cell screen."""
    mode = cfg.get("mode", "tree")
    els: List[str] = []
    if mode == "tree":
        # Root at top branching to 4 clades with barcode scar marks
        els.append(circle(64, 24, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        l1 = [(40, 52), (88, 52)]
        l2 = [(26, 84), (52, 84), (76, 84), (102, 84)]
        for x, y in l1:
            els.append(path(f"M64,30.5 V40 H{fmt(x)} V{fmt(y-6)}", stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(circle(x, y, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.2))
        for i, (x, y) in enumerate(l2):
            px, py = l1[i // 2]
            els.append(path(f"M{fmt(px)},{fmt(py+5.5)} V68 H{fmt(x)} V{fmt(y-5)}", stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(circle(x, y, 5.0, fill=p["tint"] if i % 2 == 0 else p["shade"], stroke=p["stroke"], sw=1.1))
            # Barcode scar strip beneath each leaf
            els.append(rect(x - 7, 94, 14, 10, rx=2, fill=p["base"] if i % 2 == 0 else p["tint"], stroke=p["stroke"], sw=0.95))
            els.append(line(x - 2 + (i % 3) * 2, 94, x - 2 + (i % 3) * 2, 104, stroke=p["stroke"], sw=1.1))
    else:
        # Perturb-seq: guide library arrows entering cell pool -> transcriptome phenotype clusters
        for i, y in enumerate((28, 48, 68, 88)):
            els.append(rect(18, y - 5, 22, 10, rx=3, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.15))
            els.append(line(40, y, 58, 60, stroke=p["stroke"], sw=1.1))
        els.append(circle(66, 60, 14, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(66, 60, 6, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        for i, y in enumerate((34, 60, 86)):
            els.append(line(80, 60, 94, y, stroke=p["stroke"], sw=1.15))
            els.append(circle(100, y, 7.5, fill=p["base"] if i == 1 else p["tint"], stroke=p["stroke"], sw=1.2))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# 3. MASS SPEC PROTEOMICS RENDERERS (Batch 79)
# ---------------------------------------------------------------------------


def render_ion_source(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """ESI Taylor cone spray emitter or MALDI laser-desorption target plate."""
    mode = cfg.get("mode", "esi")
    els: List[str] = []
    if mode == "esi":
        # Emitter capillary + Taylor cone + charged plume + MS inlet orifice
        els.append(polygon([(18, 56), (48, 56), (56, 64), (48, 72), (18, 72)], fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(56, 64), (88, 36), (88, 92)], fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Charged droplets decreasing in size
        for dx, dy, r in ((64, 64, 3.6), (72, 56, 3.0), (72, 72, 3.0), (80, 48, 2.4), (80, 64, 2.4), (80, 80, 2.4)):
            els.append(circle(dx, dy, r, fill=p["shade"], stroke="none"))
        # MS inlet cone
        els.append(polygon([(92, 42), (110, 42), (110, 86), (92, 86), (92, 70), (98, 64), (92, 58)], fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    else:
        # MALDI target plate + angled laser beam + desorbed ion plume
        els.append(polygon([(22, 88), (106, 88), (112, 100), (16, 100)], fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Matrix crystal spots
        for sx in (36, 64, 92):
            els.append(ellipse(sx, 93, 9, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0))
        # Laser beam from upper left
        els.append(line(24, 24, 64, 90, stroke=p["stroke"], sw=1.4, dash="4 2", role="contour"))
        els.append(polygon([(18, 18), (30, 18), (28, 28), (20, 28)], fill=p["shade"], stroke=p["stroke"], sw=1.2))
        # Rising ion plume
        els.append(path("M64,90 C54,70 48,50 52,30 C64,22 76,22 86,30 C90,50 76,70 64,90 Z", fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        for ix, iy in ((60, 62), (70, 56), (62, 44), (74, 40), (66, 32)):
            els.append(circle(ix, iy, 2.8, fill=p["shade"], stroke="none"))
    return svg_doc(title, els)


def render_mass_analyzer(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Quadrupole rods, electrostatic mass trap, TOF flight tube, or MS/MS collision cell."""
    mode = cfg.get("mode", "quadrupole")
    els: List[str] = []
    if mode == "quadrupole":
        # 4 parallel cylindrical rods + oscillating filtered ion path
        for y, fill in ((26, p["base"]), (42, p["shade"]), (78, p["shade"]), (94, p["base"])):
            els.append(rect(24, y, 80, 11, rx=5, fill=fill, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M18,64 Q32,52 46,64 T74,64 T102,64 L110,64", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(_arrow_head(98, 64, 110, 64, stroke=p["stroke"], size=4.5))
        for ix in (38, 64, 90):
            els.append(circle(ix, 64, 2.8, fill=p["shade"], stroke="none"))
    elif mode == "electrostatic_trap":
        # Outer barrel electrodes + central coaxial spindle + orbital ion rings
        els.append(ellipse(64, 64, 44, 28, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64, 64, 34, 19, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"))
        els.append(ellipse(64, 64, 24, 9, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Axial orbital trajectories around spindle
        for ox in (44, 54, 64, 74, 84):
            els.append(ellipse(ox, 64, 3.2, 16, fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(20, 64, 108, 64, stroke=p["stroke"], sw=1.0, dash="3 2"))
    elif mode == "tof":
        # Field-free flight tube + reflectron ion mirror at right + detector
        # Physics: smaller m/z ions travel faster (v ~ sqrt(z/m)) and lead/arrive FIRST
        els.append(rect(18, 40, 92, 48, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(24, 46, 80, 36, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"))
        # Reflectron rings on right
        for rx in (86, 92, 98):
            els.append(line(rx, 48, rx, 80, stroke=p["stroke"], sw=1.3))
        # Ion path reflecting back to detector
        els.append(path("M26,56 H94 Q102,64 94,72 H38", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(_arrow_head(46, 72, 36, 72, stroke=p["stroke"], size=4.2))
        # Forward drift (left -> right): heavy m/z lags behind (left), light m/z leads ahead (right)
        for ix, r in ((44, 4.2), (62, 3.2), (78, 2.2)):
            els.append(circle(ix, 56, r, fill=p["shade"], stroke="none"))
        # Reflected return (right -> left): smallest m/z arrives at detector FIRST
        els.append(circle(50, 72, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.85))
        els.append(circle(68, 72, 3.2, fill=p["shade"], stroke="none"))
        els.append(rect(26, 66, 8, 12, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1))
    else:
        # Tandem MS/MS collision cell fragmenting precursor ion into product ions
        els.append(rect(34, 34, 60, 60, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(22, 64, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.2))
        els.append(line(28, 64, 56, 64, stroke=p["stroke"], sw=1.3))
        els.append(circle(62, 64, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        for py in (42, 64, 86):
            els.append(line(66, 64, 102, py, stroke=p["stroke"], sw=1.2))
            els.append(_arrow_head(86, 64 + (py - 64) * 0.6, 103, py, stroke=p["stroke"], size=4.0))
            els.append(circle(106, py, 3.6, fill=p["shade"] if py == 64 else p["base"], stroke=p["stroke"], sw=0.95))
    return svg_doc(title, els)


def render_chromatogram_spectrum(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """LC-MS chromatogram, MS/MS stick spectrum, DIA swath windows, or TMT reporter peaks."""
    mode = cfg.get("mode", "spectrum")
    seed = cfg.get("seed", 1)
    els: List[str] = _axes(22, 22, 108, 102, p["stroke"], ticks=3)
    if mode == "spectrum":
        # Stick spectrum with precursor + b/y fragment peaks
        n_peaks = cfg.get("peaks", 11)
        for i in range(n_peaks):
            x = 28 + i * (74.0 / max(1, n_peaks - 1))
            h = 14 + _seed_float(seed, i) * 62
            is_major = h > 52
            els.append(line(x, 102, x, 102 - h, stroke=p["stroke"], sw=1.45 if is_major else 1.1, role="contour" if is_major else "detail"))
            if is_major:
                els.append(circle(x, 102 - h - 2.5, 2.5, fill=p["shade"], stroke="none"))
    elif mode == "chromatogram":
        # Smooth Gaussian elution peaks
        d = "M24,102 L32,102 C36,102 39,58 43,58 C47,58 50,102 54,102 L60,102 C65,102 69,30 74,30 C79,30 83,102 88,102 L92,102 C95,102 97,72 100,72 C103,72 105,102 108,102 Z"
        els.append(path(d, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(74, 30, 74, 102, stroke=p["stroke"], sw=1.0, dash="3 2"))
        els.append(circle(74, 30, 3.0, fill=p["shade"], stroke=p["stroke"], sw=0.9))
    elif mode == "dia_windows":
        # Stepped DIA m/z isolation window staircase
        n_win = cfg.get("windows", 6)
        w = 78.0 / n_win
        h = 66.0 / n_win
        for i in range(n_win):
            x = 26 + i * w
            y = 94 - (i + 1) * h
            els.append(rect(x, y, w + 1.5, h, rx=1.5, fill=p["base"] if i % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.1))
    else:
        # TMT isobaric reporter ion cluster (tight group of 6 equal-spaced reporter bars)
        for i in range(6):
            x = 30 + i * 7.5
            h = 34 + ((i * 19 + seed * 11) % 38)
            els.append(rect(x, 102 - h, 5.0, h, rx=1, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=0.95))
        els.append(rect(80, 34, 22, 68, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.1))
        for j in range(3):
            els.append(line(84, 50 + j * 18, 98, 50 + j * 18, stroke=p["stroke"], sw=1.2))
    return svg_doc(title, els)


def render_protein_ms_assay(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Phosphopeptide enrichment, crosslinking MS, native MS complex, or HDX backbone."""
    mode = cfg.get("mode", "crosslink")
    els: List[str] = []
    if mode == "crosslink":
        # Two protein domain bars with arc crosslinks between lysine residues
        els.append(rect(18, 72, 38, 16, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(72, 72, 38, 16, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        arcs = [(28, 84, 34), (42, 98, 24), (36, 78, 46), (48, 88, 56)]
        for x1, x2, top in arcs:
            mx = (x1 + x2) / 2
            els.append(path(f"M{fmt(x1)},72 Q{fmt(mx)},{fmt(top)} {fmt(x2)},72", stroke=p["stroke"], sw=1.2, role="detail"))
            els.append(circle(x1, 72, 2.4, fill=p["shade"], stroke="none"))
            els.append(circle(x2, 72, 2.4, fill=p["shade"], stroke="none"))
    elif mode == "phospho":
        # Peptide backbone with enriched phosphate groups bound to TiO2 bead
        els.append(circle(64, 84, 22, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M20,44 Q42,32 64,44 T108,44", stroke=p["stroke"], sw=1.45, role="contour"))
        for px in (36, 64, 92):
            els.append(line(px, 44, px, 60, stroke=p["stroke"], sw=1.2))
            els.append(circle(px, 60, 6.2, fill=p["shade"], stroke=p["stroke"], sw=1.1))
            els.append(circle(px, 60, 2.2, fill=WHITE_LUMEN, stroke="none", data_role="lumen"))
    elif mode == "native":
        # Intact tetrameric protein complex + charge-state envelope curve below
        for cx, cy, f in ((52, 42, p["base"]), (76, 42, p["shade"]), (52, 62, p["shade"]), (76, 62, p["base"])):
            els.append(circle(cx, cy, 13, fill=f, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(20, 104, 108, 104, stroke=p["stroke"], sw=1.3, role="contour"))
        for i, h in enumerate((12, 22, 28, 20, 10)):
            x = 34 + i * 15
            els.append(line(x, 104, x, 104 - h, stroke=p["stroke"], sw=1.4, role="detail"))
    else:
        # HDX-MS deuterium uptake curve + peptide segments
        els.extend(_axes(22, 22, 106, 82, p["stroke"], ticks=3))
        els.append(path("M24,80 C36,44 60,32 104,28", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M24,80 C44,68 72,58 104,54", stroke=p["stroke"], sw=1.2, dash="3 2", role="detail"))
        for px, py in ((42, 46), (68, 34), (96, 29)):
            els.append(circle(px, py, 2.5, fill=p["shade"], stroke=p["stroke"], sw=0.9))
        for i in range(4):
            els.append(rect(24 + i * 21, 92, 17, 10, rx=3, fill=p["shade"] if i < 2 else p["tint"], stroke=p["stroke"], sw=1.1))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# 4. FLOW & MASS CYTOMETRY RENDERERS (Batch 80)
# ---------------------------------------------------------------------------


def render_cytometry_nozzle(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Hydrodynamic/acoustic focusing nozzle + laser interrogation + FSC/SSC optics."""
    mode = cfg.get("mode", "hydro")
    els: List[str] = []
    # Outer sheath-fluid funnel nozzle
    els.append(polygon([(34, 18), (94, 18), (74, 52), (54, 52)], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(56, 52, 16, 54, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour", data_role="lumen"))
    # Narrow central sample core funneled by outer sheath fluid into single-file stream
    els.append(
        polygon(
            [(57, 18), (71, 18), (66.5, 52), (66.5, 106), (61.5, 106), (61.5, 52)],
            fill=p["tint"],
            stroke=p["stroke"],
            sw=0.95,
            role="detail",
        )
    )
    # Outer sheath-fluid converging streamlines
    els.append(path("M42,22 Q46,38 58,50", stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(path("M86,22 Q82,38 70,50", stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(_arrow_head(46, 38, 58, 50, stroke=p["stroke"], size=3.4))
    els.append(_arrow_head(82, 38, 70, 50, stroke=p["stroke"], size=3.4))
    # Single-file cells crossing laser interrogation point
    for cy in (32, 46, 64, 80, 96):
        els.append(circle(64, cy, 3.8, fill=p["shade"] if cy == 64 else p["base"], stroke=p["stroke"], sw=0.95))
    if mode == "hydro":
        # Laser beam from left + forward scatter (FSC) detector on right
        els.append(line(26, 64, 104, 64, stroke=p["stroke"], sw=1.3, dash="4 2", role="detail"))
        els.append(rect(16, 58, 12, 12, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2))
        els.append(polygon([(102, 54), (112, 58), (112, 70), (102, 74)], fill=p["base"], stroke=p["stroke"], sw=1.2))
    elif mode == "acoustic":
        # Acoustic standing-wave nodes flanking capillary
        for sx in (42, 86):
            els.append(path(f"M{fmt(sx)},54 Q{fmt(sx-6)},64 {fmt(sx)},74 T{fmt(sx)},94", stroke=p["stroke"], sw=1.25))
            els.append(rect(sx - 5, 56, 10, 36, rx=3, fill="none", stroke=p["stroke"], sw=1.0))
    else:
        # Spectral dichroic mirrors splitting emission into 3 detectors
        els.append(line(18, 64, 60, 64, stroke=p["stroke"], sw=1.3))
        for dy in (44, 64, 84):
            els.append(line(72, 64, 98, dy, stroke=p["stroke"], sw=1.15))
            els.append(rect(98, dy - 5, 12, 10, rx=2, fill=p["base"] if dy == 64 else p["tint"], stroke=p["stroke"], sw=1.1))
    return svg_doc(title, els)


def render_droplet_sorter(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Electrostatic droplet cell sorter with deflection plates and collection tubes."""
    ways = cfg.get("ways", 3)
    els: List[str] = [
        polygon([(48, 16), (80, 16), (70, 36), (58, 36)], fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"),
        # Deflection plates
        rect(30, 44, 8, 28, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"),
        rect(90, 44, 8, 28, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"),
    ]
    # Droplet stream + deflected trajectories
    els.append(circle(64, 42, 3.6, fill=p["base"], stroke=p["stroke"], sw=0.95))
    targets = [34, 64, 94] if ways == 3 else ([42, 86] if ways == 2 else [26, 52, 76, 102])
    for idx, tx in enumerate(targets):
        els.append(path(f"M64,46 Q{fmt((64+tx)/2)},66 {fmt(tx)},86", stroke=p["stroke"], sw=1.15, dash="3 2"))
        els.append(circle((64 + tx) / 2, 66, 3.2, fill=p["shade"] if idx == 0 else p["base"], stroke="none"))
        els.append(rect(tx - 7, 88, 14, 22, rx=4, fill=p["tint"] if idx % 2 == 0 else WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", data_role="lumen" if idx % 2 != 0 else None))
    return svg_doc(title, els)


def render_mass_cytometry_torch(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Inductively coupled plasma (ICP) torch with RF coils and metal-tag ion cloud."""
    els: List[str] = [
        # Quartz torch body
        rect(18, 48, 56, 32, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"),
        rect(18, 58, 50, 12, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail", data_role="lumen"),
    ]
    # RF induction coils wrapped around torch
    for cx in (46, 54, 62):
        els.append(rect(cx, 42, 5, 44, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    # Plasma flame + metal-isotope ion cloud
    els.append(path("M74,48 C90,48 106,56 112,64 C106,72 90,80 74,80 Z", fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path("M74,56 C86,56 96,60 100,64 C96,68 86,72 74,72 Z", fill=p["tint"], stroke=p["stroke"], sw=1.0))
    # Metal-tagged cell entering from left
    els.append(circle(30, 64, 4.5, fill=p["shade"], stroke=p["stroke"], sw=0.95))
    for ix, iy in ((84, 58), (92, 64), (86, 70), (102, 56), (104, 72)):
        els.append(circle(ix, iy, 2.2, fill=p["shade"], stroke="none"))
    return svg_doc(title, els)


def render_cytometry_gating(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Biaxial contour plot with gates, compensation matrix, or spectral unmixing curves."""
    mode = cfg.get("mode", "biaxial")
    els: List[str] = []
    if mode == "biaxial":
        els.extend(_axes(20, 20, 108, 108, p["stroke"], frame=True))
        # Quadrant dividers
        els.append(line(62, 20, 62, 108, stroke=p["stroke"], sw=1.0, dash="3 2"))
        els.append(line(20, 66, 108, 66, stroke=p["stroke"], sw=1.0, dash="3 2"))
        # Two contour populations
        els.append(ellipse(42, 86, 14, 10, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(ellipse(42, 86, 7, 5, fill=p["base"], stroke=p["stroke"], sw=0.95))
        els.append(ellipse(84, 44, 16, 12, fill=p["tint"], stroke=p["stroke"], sw=1.15))
        els.append(ellipse(84, 44, 8, 6, fill=p["shade"], stroke=p["stroke"], sw=0.95))
        # Polygonal gate around upper-right population
        els.append(polygon([(66, 26), (104, 26), (104, 60), (70, 60)], fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    elif mode == "compensation":
        # 4x4 spillover compensation matrix with strong diagonal
        for r in range(4):
            for c in range(4):
                x, y = 24 + c * 20, 24 + r * 20
                fill = p["shade"] if r == c else (p["base"] if abs(r - c) == 1 else p["tint"])
                els.append(rect(x, y, 18, 18, rx=2, fill=fill, stroke=p["stroke"], sw=1.1))
    else:
        # Overlapping spectral emission curves with wavelength bandpass guides
        els.extend(_axes(20, 22, 108, 102, p["stroke"], ticks=3))
        els.append(path("M24,102 C34,102 40,36 50,36 C60,36 66,102 76,102", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M48,102 C58,102 64,46 74,46 C84,46 90,102 104,102", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M36,102 C46,102 52,60 62,60 C72,60 78,102 90,102", fill="none", stroke=p["stroke"], sw=1.2, dash="3 2"))
        for px, py in ((50, 36), (62, 60), (74, 46)):
            els.append(line(px, py, px, 102, stroke=p["stroke"], sw=0.95, dash="2 2"))
            els.append(circle(px, py, 2.8, fill=p["shade"], stroke=p["stroke"], sw=0.9))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# 5. SEQUENCING PLATFORMS & EPIGENOMICS RENDERERS (Batch 81)
# ---------------------------------------------------------------------------


def render_flowcell_clusters(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Flow-cell lane with bridge-amplified DNA clusters and right-handed B-DNA library duplex."""
    lanes = cfg.get("lanes", 2)
    seed = cfg.get("seed", 1)
    els: List[str] = [
        # Right-handed B-DNA library duplex feeding into flow cell
        *bdna_helix(30, 21, 98, 21, amp=4.0, turns=2.0, p=p, n_rungs=8, sw=1.15),
        rect(18, 30, 92, 78, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"),
    ]
    lane_h = 58.0 / lanes
    for l in range(lanes):
        ly = 37 + l * (lane_h + 4)
        els.append(rect(26, ly, 76, lane_h - 4, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail", data_role="lumen"))
        for c in range(5):
            cx = 36 + c * 14
            cy = ly + (lane_h - 4) / 2
            r = 3.0 + (_seed_float(seed, l * 8 + c) * 1.6)
            els.append(circle(cx, cy, r, fill=p["shade"] if (c + l) % 2 == 0 else p["base"], stroke=p["stroke"], sw=0.9))
    # Inlet / outlet ports
    els.append(circle(22, 69, 2.6, fill=p["shade"], stroke="none"))
    els.append(circle(106, 69, 2.6, fill=p["shade"], stroke="none"))
    return svg_doc(title, els)


def render_waveguide_pore(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Zero-mode waveguide nanowell OR transmembrane protein pore with ionic squiggle."""
    mode = cfg.get("mode", "zmw")
    els: List[str] = []
    if mode == "zmw":
        # Metallic cladding walls + glass substrate + polymerase + SMRTbell B-DNA template
        els.append(rect(18, 86, 92, 16, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(22, 26, 26, 60, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(80, 26, 26, 60, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Right-handed B-DNA SMRTbell insert + top hairpin adapter inside nanowell
        els.append(path("M58,28 C58,18 70,18 70,28", stroke=p["stroke"], sw=1.25, role="contour"))
        els.extend(bdna_helix(64, 28, 64, 68, amp=5.8, turns=1.5, p=p, n_rungs=6, sw=1.2))
        # Polymerase immobilized at bottom of nanowell
        els.append(circle(64, 76, 8.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Evanescent light cone from bottom
        els.append(polygon([(52, 86), (76, 86), (70, 72), (58, 72)], fill=p["tint"], stroke="none"))
        els.append(line(64, 108, 64, 92, stroke=p["stroke"], sw=1.3))
        els.append(_arrow_head(64, 108, 64, 91, stroke=p["stroke"], size=4.0))
    else:
        # True lipid bilayer membrane with clean pore exclusion gap + barrel pore + dsDNA -> ssDNA
        els.extend(
            lipid_bilayer(
                18,
                110,
                61,
                8.0,
                p,
                head_r=1.9,
                gap_ranges=[(50, 78)],
                max_heads_per_leaflet=14,
            )
        )
        # Barrel pore walls
        els.append(polygon([(50, 42), (59, 46), (59, 78), (50, 82)], fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(78, 42), (69, 46), (69, 78), (78, 82)], fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Incoming right-handed B-DNA duplex unwinding above pore
        els.extend(bdna_helix(64, 16, 64, 42, amp=5.4, turns=1.2, p=p, n_rungs=5, sw=1.2))
        # Single-stranded nucleic acid translocating through pore constriction
        els.append(path("M64,42 V86 C64,94 72,96 72,104", stroke=p["stroke"], sw=1.45, role="contour"))
        for by in (54, 64, 74):
            els.append(circle(64, by, 2.0, fill=p["shade"], stroke="none"))
        # Ionic current squiggle trace on bottom-left
        els.append(polyline([(20, 98), (28, 98), (30, 90), (36, 90), (38, 104), (44, 104), (46, 94), (54, 94)], stroke=p["stroke"], sw=1.25))
    return svg_doc(title, els)


def render_epigenome_track(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """ChIP/ATAC/CUT&Tag signal peak track, nucleosome periodicity, or ribosome footprint."""
    mode = cfg.get("mode", "peaks")
    els: List[str] = []
    if mode == "peaks":
        # Two stacked signal tracks + right-handed B-DNA chromatin axis + gene exons below
        for ty, heights in ((46, (8, 22, 10, 26, 6)), (76, (14, 10, 24, 8, 18))):
            els.append(line(20, ty, 108, ty, stroke=p["stroke"], sw=1.3, role="contour"))
            pts = [f"M22,{fmt(ty)}"]
            for i, h in enumerate(heights):
                cx = 30 + i * 17
                pts.append(f"L{fmt(cx-6)},{fmt(ty)} Q{fmt(cx)},{fmt(ty-h)} {fmt(cx+6)},{fmt(ty)}")
            pts.append(f"L106,{fmt(ty)} Z")
            els.append(path(" ".join(pts), fill=p["base"] if ty == 46 else p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Underlying right-handed B-DNA axis + exon blocks
        els.extend(bdna_helix(20, 96, 108, 96, amp=4.0, turns=2.5, p=p, n_rungs=9, sw=1.1))
        for ex, ew in ((28, 14), (58, 18), (88, 12)):
            els.append(rect(ex, 92, ew, 8, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    elif mode == "nucleosome":
        # ATAC-seq fragment size periodicity curve: NFR (<100bp) + mono (~200bp) + di (~400bp) + tri (~600bp)
        els.extend(_axes(20, 22, 108, 102, p["stroke"], ticks=4))
        d = (
            "M22,102 C25,102 27,26 32,26 C37,26 40,86 45,86 "
            "C49,86 52,48 56,48 C60,48 63,89 68,89 "
            "C72,89 74,70 78,70 C82,70 85,94 89,94 "
            "C93,94 95,84 98,84 C101,84 104,102 108,102 Z"
        )
        els.append(path(d, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for nx, ny in ((32, 26), (56, 48), (78, 70), (98, 84)):
            els.append(line(nx, ny, nx, 102, stroke=p["stroke"], sw=0.95, dash="2 2"))
            els.append(circle(nx, ny, 2.7, fill=p["shade"], stroke=p["stroke"], sw=0.9))
    else:
        # Ribosome profiling 3-nt periodicity footprint over mRNA
        els.append(line(18, 76, 110, 76, stroke=p["stroke"], sw=1.45, role="contour"))
        for rx in (38, 64, 90):
            els.append(ellipse(rx, 64, 11, 7, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(ellipse(rx, 76, 8, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.1))
        for i in range(9):
            bx = 24 + i * 10
            bh = 18 if i % 3 == 0 else 7
            els.append(rect(bx, 104 - bh, 5.5, bh, rx=1, fill=p["shade"] if i % 3 == 0 else p["tint"], stroke=p["stroke"], sw=0.95))
    return svg_doc(title, els)


def render_hic_contact_map(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Triangular Hi-C 3D chromatin contact matrix with TADs on main diagonal, or optical map."""
    mode = cfg.get("mode", "triangle")
    els: List[str] = []
    if mode == "triangle":
        # True 45-deg rotated upper-right Hi-C contact matrix (dx == dy)
        els.append(polygon([(20, 84), (64, 40), (108, 84)], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Square TAD blocks (45-45-90 right triangles) sitting directly on main diagonal y=84
        els.append(polygon([(20, 84), (42, 62), (64, 84)], fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(polygon([(64, 84), (86, 62), (108, 84)], fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
        # Nested sub-TADs on the diagonal
        els.append(polygon([(24, 84), (36, 72), (48, 84)], fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.append(polygon([(72, 84), (84, 72), (96, 84)], fill=p["shade"], stroke=p["stroke"], sw=1.0))
        # Strongest contact intensity band right along the entire main diagonal
        els.append(rect(20, 80, 88, 4.5, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Chromatin loop apex spot at corner of TAD interaction + genomic anchor arc below
        els.append(circle(64, 52, 3.6, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.append(path("M30,86 Q64,112 98,86", stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(circle(30, 86, 2.5, fill=p["shade"], stroke="none"))
        els.append(circle(98, 86, 2.5, fill=p["shade"], stroke="none"))
    else:
        # Optical genome mapping linearized right-handed B-DNA fibers with nick-label barcodes
        for row, y in enumerate((34, 60, 86)):
            els.extend(bdna_helix(18, y, 110, y, amp=4.4, turns=2.6, p=p, n_rungs=9, sw=1.1))
            marks = [28, 44, 56, 72, 88, 98] if row != 1 else [28, 44, 62, 72, 92]
            for mx in marks:
                els.append(circle(mx, y, 2.7, fill=p["shade"], stroke=p["stroke"], sw=0.85))
        els.append(line(44, 39, 44, 81, stroke=p["stroke"], sw=1.0, dash="2 2"))
        els.append(line(72, 39, 72, 81, stroke=p["stroke"], sw=1.0, dash="2 2"))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# 6. DIMENSIONALITY REDUCTION & EMBEDDINGS RENDERERS (Batch 82)
# ---------------------------------------------------------------------------


def render_embedding_scatter(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """UMAP / t-SNE / diffusion-map / cross-modal manifold scatter with distinct clusters."""
    mode = cfg.get("mode", "clusters")
    seed = cfg.get("seed", 1)
    els: List[str] = _axes(18, 20, 108, 108, p["stroke"])
    if mode == "clusters":
        centers = [(42, 44, p["shade"]), (84, 40, p["base"]), (52, 82, p["base"]), (88, 80, p["tint"])]
        for ci, (cx, cy, fill) in enumerate(centers):
            els.append(ellipse(cx, cy, 15, 11, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
            for j in range(5):
                ang = math.radians(j * 72 + seed * 19 + ci * 25)
                dist = 4 + _seed_float(seed, ci * 10 + j) * 7
                els.append(circle(cx + dist * math.cos(ang), cy + dist * math.sin(ang), 2.7, fill=fill, stroke=p["stroke"], sw=0.9))
    elif mode == "bridge":
        # Two aligned manifolds connected by cross-modal anchor bridges
        els.append(ellipse(42, 64, 18, 30, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(88, 64, 18, 30, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour", data_role="lumen"))
        for y in (46, 64, 82):
            els.append(circle(42, y, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
            els.append(circle(88, y, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0))
            els.append(line(46.5, y, 83.5, y, stroke=p["stroke"], sw=1.2, dash="3 2"))
    else:
        # Curved latent manifold ribbon
        els.append(path("M24,88 C36,42 58,34 72,56 C84,74 96,60 106,32", stroke=p["stroke"], sw=1.45, role="contour"))
        pts = [(30, 74), (40, 52), (54, 42), (66, 48), (78, 62), (90, 58), (100, 42)]
        for i, (px, py) in enumerate(pts):
            els.append(circle(px, py, 4.0, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.0))
    return svg_doc(title, els)


def render_trajectory_velocity(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Pseudotime branching trajectory, RNA velocity streamlines, or optimal transport coupling."""
    mode = cfg.get("mode", "pseudotime")
    els: List[str] = _axes(18, 20, 108, 108, p["stroke"])
    if mode == "pseudotime":
        # Root -> branch point -> 2 fate trajectories with cell beads along curves
        els.append(path("M28,94 Q46,72 60,64", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M60,64 Q76,48 100,32", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M60,64 Q80,72 100,90", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(_arrow_head(90, 39, 101, 31, stroke=p["stroke"], size=4.5))
        els.append(_arrow_head(90, 81, 101, 91, stroke=p["stroke"], size=4.5))
        for i, (nx, ny) in enumerate(((28, 94), (44, 76), (60, 64), (78, 48), (78, 76))):
            els.append(circle(nx, ny, 4.8 if i == 2 else 4.0, fill=p["shade"] if i in (0, 2) else p["base"], stroke=p["stroke"], sw=1.05))
    elif mode == "velocity":
        # Curved vector field arrows across embedding
        for row in range(3):
            for col in range(3):
                x1 = 28 + col * 24
                y1 = 88 - row * 24
                x2 = x1 + 14
                y2 = y1 - 10 + (col - 1) * 4
                els.append(line(x1, y1, x2, y2, stroke=p["stroke"], sw=1.25, role="detail"))
                els.append(_arrow_head(x1, y1, x2, y2, stroke=p["stroke"], size=3.8))
                els.append(circle(x1, y1, 2.5, fill=p["base"] if (row + col) % 2 == 0 else p["shade"], stroke="none"))
    else:
        # Optimal transport coupling arcs between source distribution (left) and target (right)
        src = [(32, 36), (32, 62), (32, 88)]
        dst = [(96, 36), (96, 62), (96, 88)]
        for i, (x1, y1) in enumerate(src):
            els.append(circle(x1, y1, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.2))
            for j, (x2, y2) in enumerate(dst):
                if abs(i - j) <= 1:
                    els.append(path(f"M{fmt(x1+6)},{fmt(y1)} Q64,{fmt((y1+y2)/2-6)} {fmt(x2-6)},{fmt(y2)}", stroke=p["stroke"], sw=1.3 if i == j else 0.95))
        for x2, y2 in dst:
            els.append(circle(x2, y2, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.2))
    return svg_doc(title, els)


def render_pca_alignment(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """PCA scree/biplot or batch-integration alignment diagram."""
    mode = cfg.get("mode", "scree")
    els: List[str] = []
    if mode == "scree":
        els.extend(_axes(20, 22, 108, 102, p["stroke"]))
        heights = [68, 44, 24, 15, 11, 8]
        pts: List[Tuple[float, float]] = []
        for i, h in enumerate(heights):
            x = 26 + i * 13
            els.append(rect(x, 102 - h, 9, h, rx=1.5, fill=p["shade"] if i < 2 else p["tint"], stroke=p["stroke"], sw=1.1))
            pts.append((x + 4.5, 102 - h))
        els.append(polyline(pts, stroke=p["stroke"], sw=1.35, role="contour"))
        for px, py in pts:
            els.append(circle(px, py, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9))
    else:
        # Biplot loading vectors radiating from origin
        els.append(line(64, 20, 64, 108, stroke=p["stroke"], sw=1.1, dash="3 2"))
        els.append(line(20, 64, 108, 64, stroke=p["stroke"], sw=1.1, dash="3 2"))
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        vecs = [(94, 42), (92, 80), (36, 46), (42, 92), (76, 30)]
        for vx, vy in vecs:
            els.append(line(64, 64, vx, vy, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(_arrow_head(64, 64, vx, vy, stroke=p["stroke"], size=4.5))
            els.append(circle(vx, vy, 2.6, fill=p["shade"], stroke="none"))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# 7. STATISTICAL GENOMICS PLOTS RENDERERS (Batch 83)
# ---------------------------------------------------------------------------


def render_volcano_manhattan(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Volcano plot, Manhattan plot, QQ plot, or MA funnel plot."""
    mode = cfg.get("mode", "volcano")
    seed = cfg.get("seed", 1)
    els: List[str] = _axes(20, 20, 108, 104, p["stroke"])
    if mode == "volcano":
        # Horizontal p-value threshold + symmetric vertical ±log2FC thresholds
        els.append(line(20, 64, 108, 64, stroke=p["stroke"], sw=1.0, dash="3 2"))
        els.append(line(52, 20, 52, 104, stroke=p["stroke"], sw=1.0, dash="3 2"))
        els.append(line(76, 20, 76, 104, stroke=p["stroke"], sw=1.0, dash="3 2"))
        # Symmetric U/V-shaped volcano cloud centered at log2FC=0 (x=64)
        # Rising steeply on BOTH left (downregulated) and right (upregulated)
        down_pts = [(26, 28), (31, 37), (36, 45), (41, 52), (46, 58), (33, 50), (44, 42)]
        up_pts = [(102, 28), (97, 37), (92, 45), (87, 52), (82, 58), (95, 50), (84, 42)]
        ns_pts = [
            (64, 98), (59, 95), (69, 95), (55, 89), (64, 88), (73, 89),
            (51, 81), (60, 79), (68, 79), (77, 81), (56, 71), (64, 70), (72, 71),
        ]
        for px, py in down_pts:
            els.append(circle(px, py, 2.9, fill=p["shade"], stroke=p["stroke"], sw=0.85))
        for px, py in up_pts:
            els.append(circle(px, py, 2.9, fill=p["base"], stroke=p["stroke"], sw=0.85))
        for px, py in ns_pts:
            els.append(circle(px, py, 2.4, fill=p["tint"], stroke=p["stroke"], sw=0.8))
    elif mode == "manhattan":
        # Genome-wide significance threshold line (p = 5e-8)
        els.append(line(20, 44, 108, 44, stroke=p["stroke"], sw=1.1, dash="4 2"))
        # Alternating chromosome color bands along x-axis baseline
        chr_bands = [
            (22, 14, p["base"]),
            (36, 14, p["shade"]),
            (50, 14, p["base"]),
            (64, 14, p["shade"]),
            (78, 14, p["base"]),
            (92, 14, p["shade"]),
        ]
        for bx, bw, bf in chr_bands:
            els.append(rect(bx, 86, bw - 1.5, 16, rx=1.5, fill=bf, stroke=p["stroke"], sw=0.8))
        # Discrete vertical SNP "skyscrapers" rising above genome-wide significance
        peak_xs = (42, 84) if seed % 2 == 1 else (30, 70)
        for pi, px in enumerate(peak_xs):
            f = p["shade"] if (px in (42, 70)) else p["base"]
            top_y = 26 if pi == 0 else 32
            for sy in range(top_y, 85, 8):
                r = 2.9 if sy == top_y else 2.2
                els.append(circle(px, sy, r, fill=f, stroke=p["stroke"], sw=0.85 if sy == top_y else 0.7))
            # Shoulder SNPs in linkage disequilibrium
            els.append(circle(px - 3.5, top_y + 18, 2.0, fill=f, stroke="none"))
            els.append(circle(px + 3.5, top_y + 22, 2.0, fill=f, stroke="none"))
        # Background baseline noise dots
        for i in range(10):
            nx = 25 + i * 8.5
            ny = 76 + ((i * 11 + seed * 5) % 9)
            els.append(circle(nx, ny, 2.0, fill=p["base"] if i % 2 == 0 else p["shade"], stroke="none"))
    elif mode == "qq":
        # 95% null confidence wedge + exact 45-deg expected diagonal
        els.append(polygon([(22, 102), (102, 26), (102, 18)], fill=p["tint"], stroke="none"))
        els.append(line(22, 102, 102, 22, stroke=p["stroke"], sw=1.15, dash="3 2"))
        # Monotonic points hugging 45-deg diagonal at low expected values, curving UPWARD at right tail
        pts = [
            (26, 98), (33, 91), (40, 84), (47, 77), (54, 70),
            (61, 63), (68, 54), (75, 43), (82, 31), (89, 22),
        ]
        for i, (px, py) in enumerate(pts):
            els.append(circle(px, py, 2.9, fill=p["shade"] if i >= 6 else p["base"], stroke=p["stroke"], sw=0.9))
    else:
        # MA plot: funnel-shaped distribution centered around M=0 (y=62) narrowing at high A (right)
        els.append(line(20, 62, 108, 62, stroke=p["stroke"], sw=1.25))
        els.append(line(20, 44, 108, 44, stroke=p["stroke"], sw=0.95, dash="3 2"))
        els.append(line(20, 80, 108, 80, stroke=p["stroke"], sw=0.95, dash="3 2"))
        # Subtle funnel envelope guides narrowing left -> right
        els.append(path("M24,30 Q60,52 104,57", stroke=p["stroke"], sw=0.9, dash="2 2"))
        els.append(path("M24,94 Q60,72 104,67", stroke=p["stroke"], sw=0.9, dash="2 2"))
        # Funnel-distributed points: wide variance at low A (left), tight around M=0 at high A (right)
        ma_pts = [
            (26, 36), (28, 88), (32, 48), (34, 76), (38, 60),
            (44, 44), (46, 80), (50, 56), (54, 68),
            (60, 52), (64, 70), (68, 60),
            (74, 56), (78, 67), (84, 59), (88, 65),
            (94, 61), (100, 63),
            # Highlighted DE hits at moderate/high expression
            (70, 34), (82, 86),
        ]
        for idx, (px, py) in enumerate(ma_pts):
            is_de = abs(py - 62) > 18 and px > 55
            els.append(circle(px, py, 2.9 if is_de else 2.4, fill=p["shade"] if is_de else p["base"], stroke=p["stroke"], sw=0.85))
    return svg_doc(title, els)


def render_distribution_plot(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Violin plot, raincloud plot, ridge/joy plot, or dot-plot matrix."""
    mode = cfg.get("mode", "violin")
    seed = cfg.get("seed", 1)
    els: List[str] = []
    if mode == "violin":
        els.extend(_axes(20, 20, 108, 104, p["stroke"]))
        # Horizontally symmetric mirrored KDE violin curves with inner whisker + IQR box + median
        specs = (
            (38, 28, 94, 10.5, 58, p["tint"]),
            (64, 24, 90, 11.5, 52, p["base"]),
            (90, 36, 98, 10.0, 68, p["shade"]),
        )
        for cx, top, bot, w, mode_y, f in specs:
            h = bot - top
            d = (
                f"M{fmt(cx)},{fmt(top)} "
                f"C{fmt(cx+w*0.25)},{fmt(top+h*0.18)} {fmt(cx+w)},{fmt(mode_y-h*0.18)} {fmt(cx+w)},{fmt(mode_y)} "
                f"C{fmt(cx+w)},{fmt(mode_y+h*0.18)} {fmt(cx+w*0.25)},{fmt(bot-h*0.18)} {fmt(cx)},{fmt(bot)} "
                f"C{fmt(cx-w*0.25)},{fmt(bot-h*0.18)} {fmt(cx-w)},{fmt(mode_y+h*0.18)} {fmt(cx-w)},{fmt(mode_y)} "
                f"C{fmt(cx-w)},{fmt(mode_y-h*0.18)} {fmt(cx-w*0.25)},{fmt(top+h*0.18)} {fmt(cx)},{fmt(top)} Z"
            )
            els.append(path(d, fill=f, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(line(cx, top + 8, cx, bot - 8, stroke=p["stroke"], sw=1.05))
            els.append(rect(cx - 2.6, mode_y - 8, 5.2, 16, rx=1, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, data_role="lumen"))
            els.append(circle(cx, mode_y, 2.0, fill=p["stroke"], stroke="none"))
    elif mode == "ridge":
        # Stacked ridge / joy density curves with vertical median markers
        els.append(line(20, 22, 20, 104, stroke=p["stroke"], sw=1.25, role="contour"))
        for i, y0 in enumerate((46, 66, 86, 104)):
            pk = 42 + ((i * 17 + seed * 9) % 44)
            d = f"M20,{fmt(y0)} C{fmt(pk-18)},{fmt(y0)} {fmt(pk-10)},{fmt(y0-24)} {fmt(pk)},{fmt(y0-24)} C{fmt(pk+10)},{fmt(y0-24)} {fmt(pk+18)},{fmt(y0)} 108,{fmt(y0)} Z"
            fill = [p["tint"], p["base"], p["shade"], p["tint"]][i % 4]
            els.append(path(d, fill=fill, stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(line(pk, y0 - 24, pk, y0, stroke=p["stroke"], sw=0.95, dash="2 2"))
            els.append(circle(pk, y0 - 24, 2.3, fill=p["shade"], stroke=p["stroke"], sw=0.9))
    elif mode == "dotplot":
        els.extend(_axes(22, 22, 106, 104, p["stroke"], frame=True))
        for r in range(4):
            for c in range(4):
                cx = 34 + c * 20
                cy = 34 + r * 20
                v = _seed_float(seed, r * 5 + c)
                rad = 2.6 + v * 5.0
                fill = p["shade"] if v > 0.65 else (p["base"] if v > 0.35 else p["tint"])
                els.append(circle(cx, cy, rad, fill=fill, stroke=p["stroke"], sw=0.95))
    else:
        # Raincloud: half-violin + horizontal boxplot + jittered rain dots
        els.extend(_axes(20, 22, 108, 102, p["stroke"]))
        els.append(path("M28,62 C40,62 48,28 64,28 C80,28 88,62 102,62 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(48, 68, 34, 10, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.2))
        els.append(line(64, 68, 64, 78, stroke=p["stroke"], sw=1.4))
        els.append(line(34, 73, 48, 73, stroke=p["stroke"], sw=1.1))
        els.append(line(82, 73, 96, 73, stroke=p["stroke"], sw=1.1))
        for i, rx in enumerate((36, 46, 54, 62, 68, 76, 86, 94)):
            els.append(circle(rx, 88 + (i % 3) * 4, 2.4, fill=p["shade"], stroke="none"))
    return svg_doc(title, els)


def render_heatmap_circos(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Clustered heatmap, Circos chord diagram, UpSet plot, Venn, or Sankey flow."""
    mode = cfg.get("mode", "circos")
    seed = cfg.get("seed", 1)
    els: List[str] = []
    if mode == "circos":
        els.append(circle(64, 64, 44, fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 64, 36, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"))
        # Outer ideogram segments (6 wedges)
        for i in range(6):
            a1 = math.radians(i * 60 + 4)
            a2 = math.radians((i + 1) * 60 - 4)
            x1, y1 = 64 + 44 * math.cos(a1), 64 + 44 * math.sin(a1)
            x2, y2 = 64 + 44 * math.cos(a2), 64 + 44 * math.sin(a2)
            x3, y3 = 64 + 36 * math.cos(a2), 64 + 36 * math.sin(a2)
            x4, y4 = 64 + 36 * math.cos(a1), 64 + 36 * math.sin(a1)
            fill = [p["shade"], p["base"], p["tint"]][i % 3]
            d = f"M{fmt(x1)},{fmt(y1)} A44,44 0 0 1 {fmt(x2)},{fmt(y2)} L{fmt(x3)},{fmt(y3)} A36,36 0 0 0 {fmt(x4)},{fmt(y4)} Z"
            els.append(path(d, fill=fill, stroke=p["stroke"], sw=1.0))
        # Internal chord ribbons
        chords = [(30, 150), (90, 270), (210, 330), (150, 300)]
        for a_deg, b_deg in chords:
            a, b = math.radians(a_deg), math.radians(b_deg)
            xa, ya = 64 + 35 * math.cos(a), 64 + 35 * math.sin(a)
            xb, yb = 64 + 35 * math.cos(b), 64 + 35 * math.sin(b)
            els.append(path(f"M{fmt(xa)},{fmt(ya)} Q64,64 {fmt(xb)},{fmt(yb)}", stroke=p["stroke"], sw=1.35, role="detail"))
    elif mode == "upset":
        # Top intersection bars + bottom dot-matrix connectors
        bar_h = [42, 32, 24, 18, 12]
        for c, h in enumerate(bar_h):
            x = 42 + c * 14
            els.append(rect(x - 4, 62 - h, 8, h, rx=1.5, fill=p["shade"] if c < 2 else p["base"], stroke=p["stroke"], sw=1.05))
        els.append(line(20, 64, 108, 64, stroke=p["stroke"], sw=1.25))
        for r in range(3):
            ry = 74 + r * 13
            els.append(rect(20, ry - 3, 14, 6, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=0.95))
            for c in range(5):
                cx = 42 + c * 14
                active = ((c + r + seed) % 2 == 0)
                els.append(circle(cx, ry, 3.2, fill=p["shade"] if active else p["tint"], stroke=p["stroke"], sw=0.9))
    elif mode == "venn":
        els.append(circle(50, 56, 26, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(78, 56, 26, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 78, 24, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(50, 56, 26, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(78, 56, 26, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        for cx, cy in ((44, 52), (84, 52), (64, 84), (64, 62)):
            els.append(circle(cx, cy, 2.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, data_role="lumen"))
    elif mode == "sankey":
        # Left nodes -> flowing ribbons -> right nodes
        for y, h, f in ((22, 30, p["shade"]), (58, 22, p["base"]), (86, 20, p["tint"])):
            els.append(rect(20, y, 12, h, rx=2, fill=f, stroke=p["stroke"], sw=1.3, role="contour"))
        for y, h, f in ((24, 24, p["base"]), (54, 28, p["shade"]), (88, 18, p["tint"])):
            els.append(rect(96, y, 12, h, rx=2, fill=f, stroke=p["stroke"], sw=1.3, role="contour"))
        ribbons = [
            "M32,24 C64,24 64,26 96,26 V44 C64,44 64,42 32,42 Z",
            "M32,44 C64,44 64,56 96,56 V70 C64,70 64,52 32,52 Z",
            "M32,62 C64,62 64,70 96,70 V80 C64,80 64,76 32,76 Z",
            "M32,88 C64,88 64,90 96,90 V104 C64,104 64,104 32,104 Z",
        ]
        for i, d in enumerate(ribbons):
            els.append(path(d, fill=p["tint"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.05))
    else:
        # Clustered heatmap with top dendrogram
        els.append(path("M42,32 V24 H64 V32 M86,32 V24 H100 V32 M53,24 V18 H93 V24", stroke=p["stroke"], sw=1.25, role="contour"))
        for r in range(4):
            for c in range(4):
                x, y = 34 + c * 18, 36 + r * 17
                v = _seed_float(seed, r * 7 + c)
                fill = p["shade"] if v > 0.65 else (p["base"] if v > 0.35 else p["tint"])
                els.append(rect(x, y, 17, 16, fill=fill, stroke=p["stroke"], sw=0.95))
    return svg_doc(title, els)


def render_roc_calibration(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """ROC curve, Precision-Recall curve, calibration curve, or forest plot."""
    mode = cfg.get("mode", "roc")
    els: List[str] = []
    if mode == "roc":
        els.extend(_axes(20, 20, 108, 104, p["stroke"], ticks=3, frame=True))
        els.append(line(20, 104, 108, 20, stroke=p["stroke"], sw=1.05, dash="3 2"))
        # Monotonically non-decreasing concave ROC curve from (0,0) to (1,1) above diagonal
        els.append(path("M20,104 C22,52 34,26 108,20 L108,104 Z", fill=p["tint"], stroke="none"))
        els.append(path("M20,104 C22,52 34,26 108,20", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M20,104 C28,70 50,42 108,20", stroke=p["stroke"], sw=1.2, dash="4 2"))
        # Exact operating point on the ROC curve at t=0.5 (x=36.5, y=44.5)
        els.append(circle(36.5, 44.5, 3.6, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    elif mode == "pr":
        els.extend(_axes(20, 20, 108, 104, p["stroke"], ticks=3, frame=True))
        # PR curve starts at (0, 1) -> (20, 22) and decreases smoothly to baseline prevalence at recall=1 (108, 82)
        els.append(path("M20,22 H56 C78,22 94,44 108,82 L108,104 H20 Z", fill=p["tint"], stroke="none"))
        els.append(path("M20,22 H56 C78,22 94,44 108,82", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M20,34 H46 C68,34 86,56 108,82", stroke=p["stroke"], sw=1.15, dash="3 2"))
        # Baseline prevalence horizontal dashed line
        els.append(line(20, 82, 108, 82, stroke=p["stroke"], sw=1.0, dash="3 2"))
        for px, py in ((44, 22), (83.5, 37.5), (108, 82)):
            els.append(circle(px, py, 2.8, fill=p["shade"], stroke=p["stroke"], sw=0.95))
    elif mode == "calibration":
        els.extend(_axes(20, 20, 108, 104, p["stroke"], frame=True))
        els.append(line(20, 104, 108, 20, stroke=p["stroke"], sw=1.1, dash="3 2"))
        pts = [(28, 96), (44, 82), (62, 66), (80, 44), (98, 26)]
        els.append(polyline(pts, stroke=p["stroke"], sw=1.45, role="contour"))
        for px, py in pts:
            els.append(circle(px, py, 3.4, fill=p["shade"], stroke=p["stroke"], sw=0.95))
    else:
        # Forest plot with vertical null line and diamond summary
        els.append(line(64, 20, 64, 106, stroke=p["stroke"], sw=1.2, dash="3 2"))
        rows = [(32, 48, 72, 60), (48, 66, 98, 82), (64, 58, 90, 74), (80, 70, 104, 88)]
        for y, x1, x2, xm in rows:
            els.append(line(x1, y, x2, y, stroke=p["stroke"], sw=1.3))
            els.append(rect(xm - 4, y - 4, 8, 8, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
        els.append(polygon([(66, 98), (78, 92), (90, 98), (78, 104)], fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# 8. NETWORK & SYSTEMS BIOLOGY RENDERERS (Batch 84)
# ---------------------------------------------------------------------------


def render_network_graph(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """GRN, PPI hub, bipartite drug-target graph, or Bayesian/causal DAG."""
    mode = cfg.get("mode", "grn")
    els: List[str] = []
    if mode == "grn":
        # Directed gene regulatory network with activation arrows and blunt T-bar repression
        nodes = [(64, 26, p["shade"]), (32, 62, p["base"]), (96, 62, p["base"]), (44, 98, p["tint"]), (84, 98, p["tint"])]
        edges = [(0, 1, "act"), (0, 2, "rep"), (1, 3, "act"), (1, 4, "act"), (2, 4, "rep"), (3, 4, "act")]
        for u, v, kind in edges:
            x1, y1, _ = nodes[u]
            x2, y2, _ = nodes[v]
            dx, dy = x2 - x1, y2 - y1
            d = math.hypot(dx, dy)
            sx, sy = x1 + dx * 10 / d, y1 + dy * 10 / d
            ex, ey = x2 - dx * 11 / d, y2 - dy * 11 / d
            els.append(line(sx, sy, ex, ey, stroke=p["stroke"], sw=1.25))
            if kind == "act":
                els.append(_arrow_head(sx, sy, ex, ey, stroke=p["stroke"], size=4.2))
            else:
                # Blunt T-bar
                px, py = -dy / d * 4.2, dx / d * 4.2
                els.append(line(ex - px, ey - py, ex + px, ey + py, stroke=p["stroke"], sw=1.4))
        for nx, ny, f in nodes:
            els.append(circle(nx, ny, 8.5, fill=f, stroke=p["stroke"], sw=1.35, role="contour"))
    elif mode == "hub":
        # Scale-free PPI hub-and-spoke
        spokes = regular_polygon_pts(64, 64, 38, 7)
        for sx, sy in spokes:
            els.append(line(64, 64, sx, sy, stroke=p["stroke"], sw=1.2))
        els.append(line(spokes[0][0], spokes[0][1], spokes[1][0], spokes[1][1], stroke=p["stroke"], sw=1.0, dash="2 2"))
        els.append(line(spokes[3][0], spokes[3][1], spokes[4][0], spokes[4][1], stroke=p["stroke"], sw=1.0, dash="2 2"))
        els.append(circle(64, 64, 13, fill=p["shade"], stroke=p["stroke"], sw=1.45, role="contour"))
        for i, (sx, sy) in enumerate(spokes):
            els.append(circle(sx, sy, 6.5 if i % 2 == 0 else 5.2, fill=p["base"] if i % 2 == 0 else p["tint"], stroke=p["stroke"], sw=1.2))
    elif mode == "bipartite":
        left = [(30, 30), (30, 64), (30, 98)]
        right = [(98, 26), (98, 52), (98, 76), (98, 102)]
        links = [(0, 0), (0, 1), (1, 1), (1, 2), (2, 2), (2, 3), (0, 2)]
        for u, v in links:
            els.append(line(left[u][0] + 8, left[u][1], right[v][0] - 8, right[v][1], stroke=p["stroke"], sw=1.15))
        for lx, ly in left:
            els.append(rect(lx - 8, ly - 8, 16, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        for rx, ry in right:
            els.append(circle(rx, ry, 7.2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    else:
        # Causal DAG with intervention do-node
        pts = [(28, 64), (64, 30), (64, 98), (100, 64)]
        for u, v in ((0, 1), (0, 2), (1, 3), (2, 3), (1, 2)):
            x1, y1 = pts[u]
            x2, y2 = pts[v]
            dx, dy = x2 - x1, y2 - y1
            d = math.hypot(dx, dy)
            els.append(line(x1 + dx * 10 / d, y1 + dy * 10 / d, x2 - dx * 11 / d, y2 - dy * 11 / d, stroke=p["stroke"], sw=1.25))
            els.append(_arrow_head(x1, y1, x2 - dx * 11 / d, y2 - dy * 11 / d, stroke=p["stroke"], size=4.2))
        for i, (nx, ny) in enumerate(pts):
            els.append(circle(nx, ny, 9.5, fill=p["shade"] if i == 0 else (p["base"] if i == 3 else p["tint"]), stroke=p["stroke"], sw=1.35, role="contour"))
    return svg_doc(title, els)


def render_flux_boolean(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Metabolic flux balance network or Boolean state-space attractor cycle."""
    mode = cfg.get("mode", "flux")
    els: List[str] = []
    if mode == "flux":
        # Stoichiometric flux arrows of varying thickness through central metabolite hub
        els.append(rect(18, 22, 92, 84, rx=8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail", data_role="lumen"))
        els.append(line(24, 64, 52, 64, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(_arrow_head(24, 64, 52, 64, stroke=p["stroke"], size=4.5))
        els.append(line(72, 56, 98, 38, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(_arrow_head(72, 56, 98, 38, stroke=p["stroke"], size=4.5))
        els.append(line(72, 72, 98, 90, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(_arrow_head(72, 72, 98, 90, stroke=p["stroke"], size=4.0))
        els.append(circle(62, 64, 11, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(96, 30, 12, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.2))
        els.append(rect(96, 82, 12, 16, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.2))
    else:
        # Boolean state-space attractor ring with converging basin states
        els.append(circle(64, 64, 24, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        ring_pts = regular_polygon_pts(64, 64, 24, 4, rot_deg=-45)
        outer_pts = regular_polygon_pts(64, 64, 44, 4, rot_deg=-45)
        for i in range(4):
            ox, oy = outer_pts[i]
            rx, ry = ring_pts[i]
            els.append(line(ox, oy, rx, ry, stroke=p["stroke"], sw=1.15))
            els.append(circle(ox, oy, 5.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, data_role="lumen"))
            els.append(circle(rx, ry, 6.2, fill=p["shade"] if i % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    return svg_doc(title, els)


def render_dendrogram_gsea(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """WGCNA co-expression dendrogram, GSEA enrichment barcode, or pathway lollipop chart."""
    mode = cfg.get("mode", "gsea")
    els: List[str] = []
    if mode == "gsea":
        # Running enrichment score mountain curve: starts at 0, peaks at leading edge, returns to 0
        els.extend(_axes(20, 20, 108, 76, p["stroke"]))
        els.append(line(20, 68, 108, 68, stroke=p["stroke"], sw=0.95, dash="3 2"))
        els.append(
            path(
                "M20,68 L25,58 L28,60 L33,44 L36,46 L42,26 L56,42 L72,54 L90,63 L108,68",
                stroke=p["stroke"],
                sw=1.5,
                role="contour",
            )
        )
        # Leading-edge ES peak marker + drop-line to barcode rug
        els.append(line(42, 26, 42, 84, stroke=p["stroke"], sw=0.9, dash="2 2"))
        els.append(circle(42, 26, 2.8, fill=p["shade"], stroke=p["stroke"], sw=0.9))
        # Barcode rug: densest hits under the rising leading edge, sparse in tail
        els.append(rect(20, 84, 88, 18, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        for bx in (24, 27, 31, 34, 38, 41, 45, 58, 76, 95):
            els.append(line(bx, 85, bx, 101, stroke=p["stroke"], sw=1.2))
    elif mode == "wgcna":
        # Hierarchical tree + leaf ticks + module color bar below
        els.append(path("M26,70 V42 H46 V70 M62,70 V50 H78 V70 M92,70 V38 H104 V70", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M36,42 V28 H70 V50 M53,28 V20 H98 V38", stroke=p["stroke"], sw=1.35, role="contour"))
        for lx in (26, 36, 46, 62, 70, 78, 92, 104):
            els.append(line(lx, 70, lx, 78, stroke=p["stroke"], sw=1.0))
        # Module assignment strips
        segs = [(20, 32, p["shade"]), (54, 28, p["base"]), (84, 24, p["tint"])]
        for sx, sw_, f in segs:
            els.append(rect(sx, 82, sw_, 12, rx=2, fill=f, stroke=p["stroke"], sw=1.2))
            els.append(rect(sx, 98, sw_, 7, rx=1.5, fill=WHITE_LUMEN if f == p["shade"] else p["tint"], stroke=p["stroke"], sw=0.95, data_role="lumen" if f == p["shade"] else None))
    else:
        # Pathway enrichment lollipop chart
        els.extend(_axes(24, 20, 108, 104, p["stroke"]))
        for i, (y, x, r) in enumerate(((32, 98, 6.2), (50, 86, 5.4), (68, 74, 4.8), (86, 60, 4.0))):
            els.append(line(24, y, x - r, y, stroke=p["stroke"], sw=1.3))
            els.append(circle(x, y, r, fill=p["shade"] if i < 2 else p["base"], stroke=p["stroke"], sw=1.15))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# 9. AI / ML FOR BIOLOGY RENDERERS (Batch 85)
# ---------------------------------------------------------------------------


def render_neural_architecture(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """MLP layers, convolutional filter grid, or variational autoencoder hourglass."""
    mode = cfg.get("mode", "mlp")
    els: List[str] = []
    if mode == "mlp":
        layers = [(28, [34, 54, 74, 94]), (64, [28, 52, 76, 100]), (100, [44, 64, 84])]
        for li in range(len(layers) - 1):
            x1, ys1 = layers[li]
            x2, ys2 = layers[li + 1]
            for y1 in ys1:
                for y2 in ys2:
                    if abs(y1 - y2) <= 32:
                        els.append(line(x1 + 6, y1, x2 - 6, y2, stroke=p["stroke"], sw=0.95))
        for li, (x, ys) in enumerate(layers):
            f = [p["tint"], p["base"], p["shade"]][li]
            for y in ys:
                els.append(circle(x, y, 6.2, fill=f, stroke=p["stroke"], sw=1.25, role="contour"))
    elif mode == "conv":
        # Input feature grid + sliding 2x2 kernel + output feature map
        for r in range(4):
            for c in range(4):
                x, y = 18 + c * 11, 34 + r * 11
                in_k = r < 2 and c < 2
                els.append(rect(x, y, 10, 10, fill=p["base"] if in_k else p["tint"], stroke=p["stroke"], sw=0.95))
        els.append(rect(18, 34, 21, 21, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(42, 44, 76, 54, stroke=p["stroke"], sw=1.2, dash="3 2"))
        els.append(_arrow_head(42, 44, 76, 54, stroke=p["stroke"], size=4.0))
        for r in range(3):
            for c in range(3):
                els.append(rect(80 + c * 10, 46 + r * 10, 9, 9, fill=p["shade"] if (r == 0 and c == 0) else WHITE_LUMEN, stroke=p["stroke"], sw=0.95, data_role="lumen" if not (r == 0 and c == 0) else None))
    else:
        # VAE / Autoencoder hourglass with latent Gaussian bottleneck
        els.append(polygon([(18, 26), (52, 46), (52, 82), (18, 102)], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(110, 26), (76, 46), (76, 82), (110, 102)], fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(58, 42, 12, 44, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        for zy in (52, 64, 76):
            els.append(circle(64, zy, 2.8, fill=WHITE_LUMEN, stroke="none", data_role="lumen"))
        els.append(line(52, 64, 58, 64, stroke=p["stroke"], sw=1.2))
        els.append(line(70, 64, 76, 64, stroke=p["stroke"], sw=1.2))
    return svg_doc(title, els)


def render_transformer_gnn(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Attention head matrix, GNN message passing, or protein language model token strip."""
    mode = cfg.get("mode", "attention")
    seed = cfg.get("seed", 1)
    els: List[str] = []
    if mode == "attention":
        # 4x4 self-attention weight grid + Q/K bars
        els.append(rect(20, 36, 10, 68, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(38, 20, 68, 10, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        for r in range(4):
            for c in range(4):
                v = _seed_float(seed, r * 6 + c)
                fill = p["shade"] if (r == c or v > 0.72) else (p["base"] if v > 0.4 else p["tint"])
                els.append(rect(38 + c * 17, 36 + r * 17, 16, 16, rx=1.5, fill=fill, stroke=p["stroke"], sw=0.95))
    elif mode == "gnn":
        # Central target node receiving message-passing arrows from 1-hop neighbors
        nbrs = regular_polygon_pts(64, 64, 36, 5)
        for nx, ny in nbrs:
            dx, dy = 64 - nx, 64 - ny
            d = math.hypot(dx, dy)
            els.append(line(nx + dx * 9 / d, ny + dy * 9 / d, 64 - dx * 14 / d, 64 - dy * 14 / d, stroke=p["stroke"], sw=1.3))
            els.append(_arrow_head(nx, ny, 64 - dx * 14 / d, 64 - dy * 14 / d, stroke=p["stroke"], size=4.2))
            els.append(circle(nx, ny, 8.0, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(64, 64, 13, fill=p["shade"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 6.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, data_role="lumen"))
    else:
        # Protein language model residue token strip + contextual embedding vectors
        for i in range(5):
            x = 22 + i * 17.5
            els.append(rect(x, 26, 14, 14, rx=3, fill=p["shade"] if i == 2 else p["base"], stroke=p["stroke"], sw=1.2))
            els.append(line(x + 7, 40, x + 7, 54, stroke=p["stroke"], sw=1.1))
            els.append(rect(x, 56, 14, 46, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.15))
            for k in range(3):
                bh = 4 + ((i * 5 + k * 7 + seed) % 6)
                els.append(rect(x + 3, 62 + k * 12, 8, bh, rx=1, fill=p["shade"] if (i + k) % 2 == 0 else p["base"], stroke="none"))
    return svg_doc(title, els)


def render_generative_ml(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Diffusion denoising steps, active learning loop, decision tree, or hyperparam grid."""
    mode = cfg.get("mode", "diffusion")
    seed = cfg.get("seed", 1)
    els: List[str] = []
    if mode == "diffusion":
        # 3 sequential panels: noisy cloud -> structured -> clean folded structure
        for idx, x0 in enumerate((16, 50, 84)):
            els.append(rect(x0, 34, 28, 60, rx=4, fill=p["tint"] if idx < 2 else WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour", data_role="lumen" if idx == 2 else None))
            if idx == 0:
                for k in range(6):
                    px = x0 + 6 + _seed_float(seed, k) * 16
                    py = 42 + _seed_float(seed, k + 10) * 44
                    els.append(circle(px, py, 2.2, fill=p["shade"], stroke="none"))
            elif idx == 1:
                els.append(path(f"M{fmt(x0+6)},78 Q{fmt(x0+14)},46 {fmt(x0+22)},64", stroke=p["stroke"], sw=1.3))
                els.append(circle(x0 + 14, 54, 4.5, fill=p["base"], stroke=p["stroke"], sw=0.95))
            else:
                els.append(polygon([(x0 + 14, 44), (x0 + 23, 64), (x0 + 14, 84), (x0 + 5, 64)], fill=p["shade"], stroke=p["stroke"], sw=1.2))
            if idx < 2:
                els.append(line(x0 + 28, 64, x0 + 34, 64, stroke=p["stroke"], sw=1.2))
    elif mode == "active_loop":
        # 4-stage cyclic active learning loop
        nodes = [(64, 26, p["shade"]), (100, 64, p["base"]), (64, 102, p["tint"]), (28, 64, p["base"])]
        els.append(circle(64, 64, 36, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        for nx, ny, f in nodes:
            els.append(rect(nx - 11, ny - 8, 22, 16, rx=4, fill=f, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(_arrow_head(86, 36, 92, 46, stroke=p["stroke"], size=4.5))
        els.append(_arrow_head(92, 82, 82, 92, stroke=p["stroke"], size=4.5))
        els.append(_arrow_head(42, 92, 36, 82, stroke=p["stroke"], size=4.5))
        els.append(_arrow_head(36, 46, 46, 36, stroke=p["stroke"], size=4.5))
        els.append(circle(64, 64, 8.0, fill=p["tint"], stroke=p["stroke"], sw=1.15))
    elif mode == "tree":
        # Decision tree / random forest split nodes
        els.append(rect(52, 20, 24, 14, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(58, 34, 40, 54, stroke=p["stroke"], sw=1.25))
        els.append(line(70, 34, 88, 54, stroke=p["stroke"], sw=1.25))
        els.append(rect(28, 54, 24, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(76, 54, 24, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        for lx, px in ((26, 36), (52, 44), (76, 84), (102, 92)):
            els.append(line(px, 68, lx, 88, stroke=p["stroke"], sw=1.15))
            els.append(circle(lx, 94, 6.5, fill=p["tint"] if lx in (26, 76) else p["shade"], stroke=p["stroke"], sw=1.15))
    else:
        # Hyperparameter grid search / Bayesian optimization contour
        els.extend(_axes(20, 20, 108, 104, p["stroke"], frame=True))
        for r in range(3):
            for c in range(3):
                cx, cy = 38 + c * 26, 38 + r * 26
                is_best = (r == 0 and c == 2)
                els.append(circle(cx, cy, 7.5 if is_best else 4.5, fill=p["shade"] if is_best else p["tint"], stroke=p["stroke"], sw=1.2))
        els.append(ellipse(90, 38, 16, 12, fill="none", stroke=p["stroke"], sw=1.0))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# 10. BIOINFORMATICS PIPELINES & COMPUTE RENDERERS (Batch 86)
# ---------------------------------------------------------------------------


def render_sequence_qc_bam(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """FASTQ quality track, BAM read alignment pileup, VCF variant bars, or genome browser."""
    mode = cfg.get("mode", "bam")
    els: List[str] = []
    if mode == "bam":
        # Reference track at top + stacked aligned reads with SNP mismatch ticks
        els.append(rect(18, 22, 92, 12, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        reads = [(20, 42, 42), (66, 42, 42), (30, 58, 48), (22, 74, 38), (64, 74, 44), (36, 90, 52)]
        for rx, ry, rw in reads:
            els.append(rect(rx, ry, rw, 10, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.15))
            if rx < 64 < rx + rw:
                els.append(rect(62, ry, 4, 10, fill=p["shade"], stroke="none"))
        els.append(line(64, 34, 64, 106, stroke=p["stroke"], sw=1.0, dash="2 2"))
    elif mode == "fastq":
        # Per-base Phred quality boxplots across read length
        els.extend(_axes(20, 20, 108, 104, p["stroke"]))
        els.append(line(20, 54, 108, 54, stroke=p["stroke"], sw=1.0, dash="3 2"))
        ys = [30, 28, 30, 34, 42, 54, 66]
        for i, y in enumerate(ys):
            x = 26 + i * 12
            els.append(line(x + 4, y - 6, x + 4, y + 20, stroke=p["stroke"], sw=1.05))
            els.append(rect(x, y, 8, 12, rx=1.5, fill=p["base"] if y < 50 else p["shade"], stroke=p["stroke"], sw=1.1))
    elif mode == "vcf":
        # Variant calling locus with ref/alt allele frequency bars
        els.append(rect(18, 24, 92, 16, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        for bx in (38, 64, 88):
            els.append(rect(bx - 3, 24, 6, 16, fill=p["shade"], stroke=p["stroke"], sw=0.95))
            els.append(line(bx, 40, bx, 56, stroke=p["stroke"], sw=1.15))
        els.append(rect(24, 58, 80, 44, rx=4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour", data_role="lumen"))
        els.append(rect(34, 68, 42, 10, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.0))
        els.append(rect(34, 84, 24, 10, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    else:
        # Multi-track genome browser window
        els.append(rect(18, 20, 92, 88, rx=5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour", data_role="lumen"))
        els.append(rect(18, 20, 92, 14, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M24,62 L36,42 L48,62 L62,48 L76,62 L92,38 L104,62 Z", fill=p["base"], stroke=p["stroke"], sw=1.15))
        els.append(line(24, 78, 104, 78, stroke=p["stroke"], sw=1.2))
        for ex, ew in ((28, 18), (58, 20), (88, 14)):
            els.append(rect(ex, 73, ew, 10, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.0))
        els.append(rect(24, 92, 80, 8, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.0))
    return svg_doc(title, els)


def render_workflow_dag(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Containerized workflow DAG, QC filter funnel, or benchmark leaderboard."""
    mode = cfg.get("mode", "dag")
    els: List[str] = []
    if mode == "dag":
        # Containerized pipeline DAG: 1 -> 2 -> 1
        nodes = [(28, 64, p["tint"]), (64, 34, p["base"]), (64, 94, p["base"]), (100, 64, p["shade"])]
        for u, v in ((0, 1), (0, 2), (1, 3), (2, 3)):
            x1, y1, _ = nodes[u]
            x2, y2, _ = nodes[v]
            els.append(line(x1 + 10, y1, x2 - 12, y2, stroke=p["stroke"], sw=1.25))
            els.append(_arrow_head(x1 + 10, y1, x2 - 12, y2, stroke=p["stroke"], size=4.0))
        for nx, ny, f in nodes:
            els.append(rect(nx - 11, ny - 11, 22, 22, rx=4, fill=f, stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(rect(nx - 6, ny - 6, 12, 12, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.9, data_role="lumen"))
    elif mode == "funnel":
        # QC filter funnel narrowing top to bottom with retained/filtered particles
        tiers = [
            [(20, 24), (108, 24), (96, 44), (32, 44), p["tint"]],
            [(34, 48), (94, 48), (82, 68), (46, 68), p["base"]],
            [(48, 72), (80, 72), (72, 92), (56, 92), p["shade"]],
        ]
        for p1, p2, p3, p4, f in tiers:
            els.append(polygon([p1, p2, p3, p4], fill=f, stroke=p["stroke"], sw=1.35, role="contour"))
        for dx in (38, 54, 72, 88):
            els.append(circle(dx, 18, 2.6, fill=p["shade"] if dx in (54, 72) else p["tint"], stroke=p["stroke"], sw=0.9))
        els.append(rect(58, 96, 12, 12, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, data_role="lumen"))
        els.append(circle(64, 102, 2.5, fill=p["shade"], stroke="none"))
    else:
        # Versioned benchmark leaderboard
        els.append(rect(18, 20, 92, 88, rx=6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour", data_role="lumen"))
        for i, w in enumerate((62, 50, 38, 26)):
            y = 30 + i * 18
            els.append(circle(30, y + 6, 4.5, fill=p["shade"] if i == 0 else p["tint"], stroke=p["stroke"], sw=1.0))
            els.append(rect(40, y, w, 12, rx=2.5, fill=p["shade"] if i == 0 else (p["base"] if i == 1 else p["tint"]), stroke=p["stroke"], sw=1.1))
    return svg_doc(title, els)


def render_compute_infra(p: Dict[str, str], cfg: Dict[str, Any], title: str) -> str:
    """Cloud compute cluster, GPU tensor core, federated learning ring, or FAIR repository."""
    mode = cfg.get("mode", "cluster")
    els: List[str] = []
    if mode == "cluster":
        # Stacked compute blade nodes with status indicators
        for i, y in enumerate((22, 50, 78)):
            els.append(rect(22, y, 84, 22, rx=4, fill=p["tint"] if i != 1 else p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(34, y + 11, 3.6, fill=p["shade"], stroke=p["stroke"], sw=0.95))
            els.append(circle(46, y + 11, 3.6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, data_role="lumen"))
            for sx in (68, 78, 88, 96):
                els.append(line(sx, y + 6, sx, y + 16, stroke=p["stroke"], sw=1.2))
    elif mode == "tensor":
        # GPU tensor core systolic array chip with pins
        els.append(rect(28, 28, 72, 72, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for r in range(3):
            for c in range(3):
                els.append(rect(36 + c * 19, 36 + r * 19, 16, 16, rx=2, fill=p["shade"] if (r == c) else p["base"], stroke=p["stroke"], sw=1.0))
        for k in range(4):
            pos = 38 + k * 17
            els.append(line(pos, 18, pos, 28, stroke=p["stroke"], sw=1.3))
            els.append(line(pos, 100, pos, 110, stroke=p["stroke"], sw=1.3))
            els.append(line(18, pos, 28, pos, stroke=p["stroke"], sw=1.3))
            els.append(line(100, pos, 110, pos, stroke=p["stroke"], sw=1.3))
    elif mode == "federated":
        # Central aggregator connected to 4 isolated local sites
        sites = [(30, 30), (98, 30), (30, 98), (98, 98)]
        for sx, sy in sites:
            els.append(line(64, 64, sx, sy, stroke=p["stroke"], sw=1.2, dash="3 2"))
            els.append(rect(sx - 12, sy - 10, 24, 20, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(circle(sx, sy, 3.5, fill=p["base"], stroke="none"))
        els.append(circle(64, 64, 14, fill=p["shade"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, data_role="lumen"))
    else:
        # FAIR data repository cylinder + metadata badge
        els.append(ellipse(64, 30, 34, 11, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M30,30 V94 A34,11 0 0 0 98,94 V30", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M30,52 A34,11 0 0 0 98,52", stroke=p["stroke"], sw=1.2))
        els.append(path("M30,74 A34,11 0 0 0 98,74", stroke=p["stroke"], sw=1.2))
        for dy in (46, 68, 88):
            els.append(circle(44, dy, 2.4, fill=p["shade"], stroke="none"))
        els.append(circle(88, 88, 12, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polyline([(83, 88), (87, 92), (94, 84)], stroke=WHITE_LUMEN, sw=1.4, role="detail"))
    return svg_doc(title, els)


# ---------------------------------------------------------------------------
# STRUCTURAL VARIATION DISPATCHER (ensures zero duplicate geometries)
# ---------------------------------------------------------------------------

RENDERERS = {
    "spatial_array": render_spatial_array,
    "bead_puck": render_bead_puck,
    "in_situ_probe": render_in_situ_probe,
    "tissue_seg": render_tissue_segmentation,
    "serial_stack": render_serial_section_stack,
    "droplet_chip": render_droplet_microfluidic,
    "split_pool": render_split_pool_plates,
    "multiome_nuc": render_multiome_nucleus,
    "repertoire": render_repertoire_clones,
    "lineage_tree": render_lineage_perturb_tree,
    "ion_source": render_ion_source,
    "mass_analyzer": render_mass_analyzer,
    "chrom_spec": render_chromatogram_spectrum,
    "protein_ms": render_protein_ms_assay,
    "cyto_nozzle": render_cytometry_nozzle,
    "droplet_sorter": render_droplet_sorter,
    "mass_torch": render_mass_cytometry_torch,
    "cyto_gating": render_cytometry_gating,
    "flowcell": render_flowcell_clusters,
    "waveguide_pore": render_waveguide_pore,
    "epigenome": render_epigenome_track,
    "hic_map": render_hic_contact_map,
    "embedding": render_embedding_scatter,
    "trajectory": render_trajectory_velocity,
    "pca_align": render_pca_alignment,
    "volcano_manh": render_volcano_manhattan,
    "dist_plot": render_distribution_plot,
    "heatmap_circos": render_heatmap_circos,
    "roc_cal": render_roc_calibration,
    "net_graph": render_network_graph,
    "flux_bool": render_flux_boolean,
    "dendro_gsea": render_dendrogram_gsea,
    "neural_arch": render_neural_architecture,
    "trans_gnn": render_transformer_gnn,
    "gen_ml": render_generative_ml,
    "seq_qc_bam": render_sequence_qc_bam,
    "workflow_dag": render_workflow_dag,
    "compute_infra": render_compute_infra,
}


def _apply_structural_motif(svg_text: str, p: Dict[str, str], motif_idx: int) -> str:
    """Add a clean, meaningful domain-appropriate geometric badge/indicator when two concepts
    share a base archetype, ensuring unique visual silhouettes and SHA-256 hashes."""
    if motif_idx == 0:
        return svg_text
    # Place subtle geometric structural markers cleanly inside [16, 16, 112, 112]
    m = motif_idx % 12
    extra: List[str] = []
    if m == 1:
        extra.append(circle(102, 24, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.1))
    elif m == 2:
        extra.append(rect(96, 18, 12, 12, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
    elif m == 3:
        extra.append(polygon([(102, 18), (108, 28), (96, 28)], fill=p["shade"], stroke=p["stroke"], sw=1.1))
    elif m == 4:
        extra.append(polygon([(102, 18), (108, 24), (102, 30), (96, 24)], fill=p["base"], stroke=p["stroke"], sw=1.1))
    elif m == 5:
        extra.append(circle(24, 24, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.1))
    elif m == 6:
        extra.append(rect(18, 18, 12, 12, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
    elif m == 7:
        extra.append(circle(102, 102, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.1))
    elif m == 8:
        extra.append(rect(96, 96, 12, 12, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.1))
    elif m == 9:
        extra.append(polygon([(24, 96), (30, 106), (18, 106)], fill=p["shade"], stroke=p["stroke"], sw=1.1))
    elif m == 10:
        extra.append(circle(102, 24, 5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, data_role="lumen"))
        extra.append(circle(102, 24, 2.2, fill=p["shade"], stroke="none"))
    elif m == 11:
        extra.append(rect(96, 18, 12, 12, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.1))
        extra.append(line(99, 24, 105, 24, stroke=p["stroke"], sw=1.1))
    else:
        extra.append(polygon(regular_polygon_pts(102, 24, 6.0, 6), fill=p["shade"], stroke=p["stroke"], sw=1.1))

    # Add a secondary distinguishing tick for higher motif_idx values (>=12)
    tier = motif_idx // 12
    if tier >= 1:
        tx = 20 + (tier * 9) % 72
        extra.append(circle(tx, 108, 2.4, fill=p["shade"], stroke="none"))
    if tier >= 2:
        ty = 20 + (tier * 13) % 72
        extra.append(rect(16, ty, 3.5, 7.0, rx=1, fill=p["base"], stroke="none"))

    return svg_text.replace("</svg>", "\n".join(extra) + "\n</svg>")


# ---------------------------------------------------------------------------
# 500 UNIQUE ICON SPECIFICATIONS ACROSS BATCHES 77..86
# Each tuple: (id_suffix, title, category, palette, renderer_key, cfg, tags, brief)
# ---------------------------------------------------------------------------

BATCH_SPECS: List[Tuple[str, str, List[Tuple[str, str, str, str, str, Dict[str, Any], List[str], str]]]] = [
    # ==================== BATCH 77: SPATIAL TRANSCRIPTOMICS ====================
    (
        "eb77_spatial_transcriptomics",
        "Spatial Transcriptomics",
        [
            ("barcoded_spatial_array", "Barcoded spatial capture array", "labware-assays", "slate_blue", "spatial_array", {"mode": "hex", "rows": 4, "cols": 5, "seed": 1}, ["spatial", "transcriptomics", "array", "barcodes"], "Hexagonal capture spot array on glass slide with corner fiducials."),
            ("high_density_capture_grid", "High-density capture spot grid", "labware-assays", "sage_teal", "spatial_array", {"mode": "square_grid", "n": 4, "seed": 2}, ["spatial", "grid", "capture", "spots"], "Square high-density spatial capture grid showing graded transcript abundance."),
            ("subcellular_capture_grid", "Subcellular spatial capture grid", "labware-assays", "dusty_plum", "spatial_array", {"mode": "square_grid", "n": 5, "seed": 3}, ["spatial", "subcellular", "binning", "array"], "Fine 5x5 subcellular resolution spatial capture grid."),
            ("tissue_section_overlay", "Tissue section spatial overlay", "cells-immune", "terracotta", "spatial_array", {"mode": "tissue_overlay", "seed": 4}, ["spatial", "tissue", "histology", "overlay"], "Histological tissue section contour aligned over barcoded capture spots."),
            ("capture_oligo_lawn", "Poly-dT spatial capture oligo lawn", "dna-rna-crispr", "slate_blue", "spatial_array", {"mode": "oligo_capture", "n": 5, "seed": 5}, ["spatial", "oligo", "poly-dT", "mRNA"], "Cross-section of glass slide functionalized with barcoded poly-dT capture probes."),
            ("spot_deconvolution_pie", "Spatial spot cell-type deconvolution", "cells-immune", "sage_teal", "spatial_array", {"mode": "deconvolution", "seed": 6}, ["spatial", "deconvolution", "cell-types", "spots"], "Capture spots rendered as fractional cell-type proportion sectors."),
            ("barcoded_bead_puck", "Barcoded spatial bead puck", "labware-assays", "muted_ochre", "bead_puck", {"mode": "puck", "ring1": 6, "ring2": 12, "seed": 7}, ["spatial", "bead", "puck", "barcoding"], "Circular spatial puck densely packed with uniquely barcoded micro-beads."),
            ("dense_bead_array_puck", "Dense micro-bead capture puck", "labware-assays", "slate_blue", "bead_puck", {"mode": "puck", "ring1": 7, "ring2": 14, "seed": 8}, ["spatial", "beads", "high-density", "puck"], "High-density radial spatial capture bead puck."),
            ("single_barcoded_bead", "Zoomed barcoded capture bead", "dna-rna-crispr", "dusty_plum", "bead_puck", {"mode": "single", "rays": 8, "seed": 9}, ["spatial", "bead", "barcode", "oligo"], "Single micro-bead displaying radiating spatial barcode oligonucleotide stems."),
            ("dual_index_capture_bead", "Dual-index spatial capture bead", "dna-rna-crispr", "sage_teal", "bead_puck", {"mode": "single", "rays": 10, "seed": 10}, ["spatial", "bead", "dual-index", "capture"], "Capture micro-bead with ten dual-indexed oligonucleotide capture probes."),
            ("cyclic_fish_barcode", "Cyclic fluorescent barcode imaging", "dna-rna-crispr", "dusty_plum", "in_situ_probe", {"mode": "cyclic", "seed": 11}, ["spatial", "FISH", "cyclic", "barcode"], "Optical objective illuminating tissue section with multi-round fluorescent barcode readout."),
            ("mer_optical_barcoding", "Multiplexed optical error-robust barcoding", "dna-rna-crispr", "slate_blue", "in_situ_probe", {"mode": "cyclic", "seed": 12}, ["spatial", "optical", "barcoding", "multiplex"], "Cyclic optical fluorescence barcoding readout strip under microscope objective."),
            ("padlock_probe_rca", "Padlock probe rolling-circle amplicon", "dna-rna-crispr", "terracotta", "in_situ_probe", {"mode": "padlock", "tags": 5, "seed": 13}, ["spatial", "padlock", "RCA", "in-situ"], "Circularized padlock probe bound to target mRNA with fluorescent decoding tags."),
            ("in_situ_sequencing_amplicon", "In situ sequencing amplicon cluster", "dna-rna-crispr", "muted_ochre", "in_situ_probe", {"mode": "padlock", "tags": 6, "seed": 14}, ["spatial", "in-situ", "amplicon", "sequencing"], "Rolling-circle amplification nanoball labeled with six decoding probes."),
            ("split_hybridization_probe", "Split in situ hybridization probe", "dna-rna-crispr", "sage_teal", "in_situ_probe", {"mode": "hcr", "seed": 15}, ["spatial", "hybridization", "HCR", "probe"], "Split-initiator hybridization probes triggering hairpin amplification cascade on mRNA."),
            ("branched_dna_amplifier", "Branched DNA spatial signal amplifier", "dna-rna-crispr", "slate_blue", "in_situ_probe", {"mode": "hcr", "seed": 16}, ["spatial", "bDNA", "amplifier", "probe"], "Branched hybridization tree amplifying single-molecule spatial RNA signal."),
            ("cell_segmentation_mask", "Voronoi cell segmentation mask", "cells-immune", "sage_teal", "tissue_seg", {"mode": "voronoi", "seed": 17}, ["spatial", "segmentation", "mask", "Voronoi"], "Polygonal single-cell segmentation boundaries and nuclei over tissue section."),
            ("nuclear_expansion_mask", "Nuclear expansion segmentation mask", "cells-immune", "dusty_plum", "tissue_seg", {"mode": "voronoi", "seed": 18}, ["spatial", "nuclei", "segmentation", "mask"], "Expanded nuclear contour masks partitioning tissue transcripts into cells."),
            ("spatial_neighborhood_graph", "Spatial cell neighborhood graph", "signaling-arrows", "slate_blue", "tissue_seg", {"mode": "graph", "seed": 19}, ["spatial", "graph", "Delaunay", "neighborhood"], "Delaunay triangulation graph connecting adjacent segmented tissue cells."),
            ("knn_spatial_network", "K-nearest spatial adjacency network", "signaling-arrows", "terracotta", "tissue_seg", {"mode": "graph", "seed": 20}, ["spatial", "kNN", "adjacency", "network"], "Local spatial adjacency edges linking neighboring cell centroids."),
            ("niche_clustering_domains", "Spatial tissue niche clustering", "cells-immune", "terracotta", "tissue_seg", {"mode": "voronoi", "seed": 21}, ["spatial", "niche", "domains", "clustering"], "Contiguous spatial tissue micro-domains grouped by transcriptional niche."),
            ("tumor_stroma_interface", "Tumor-stroma spatial boundary", "cells-immune", "terracotta", "tissue_seg", {"mode": "ligand_field", "seed": 22}, ["spatial", "tumor", "stroma", "interface"], "Directional paracrine interactions across a tumor-stroma spatial boundary."),
            ("ligand_receptor_spatial_field", "Ligand-receptor spatial signaling field", "signaling-arrows", "sage_teal", "tissue_seg", {"mode": "ligand_field", "seed": 23}, ["spatial", "ligand-receptor", "signaling", "field"], "Directional ligand-receptor communication vectors spanning adjacent niches."),
            ("juxtacrine_contact_field", "Juxtacrine cell-contact spatial field", "signaling-arrows", "dusty_plum", "tissue_seg", {"mode": "ligand_field", "seed": 24}, ["spatial", "juxtacrine", "contact", "signaling"], "Short-range contact-dependent signaling across segmented tissue interface."),
            ("serial_section_3d_stack", "3D serial tissue section stack", "cells-immune", "slate_blue", "serial_stack", {"slices": 4, "pins": True, "roi": False}, ["spatial", "3D", "serial-section", "stack"], "Four isometric serial tissue slices aligned by vertical registration pins."),
            ("volumetric_spatial_roi", "Volumetric 3D spatial ROI column", "cells-immune", "terracotta", "serial_stack", {"slices": 4, "pins": False, "roi": True}, ["spatial", "3D", "ROI", "volume"], "Aligned 3D serial tissue sections with highlighted volumetric region of interest."),
            ("multimodal_spatial_stack", "Multi-modal spatial registration stack", "labware-assays", "dusty_plum", "serial_stack", {"slices": 3, "pins": True, "roi": True}, ["spatial", "multimodal", "registration", "stack"], "Three co-registered spatial omics layers combining histology, RNA, and protein."),
            ("z_plane_optical_stack", "Optical Z-plane transcript stack", "labware-assays", "sage_teal", "serial_stack", {"slices": 5, "pins": True, "roi": False}, ["spatial", "z-stack", "optical", "imaging"], "Five closely spaced optical Z-planes capturing 3D transcript coordinates."),
            ("spatial_proteomics_array", "Spatial multiplexed antibody array", "proteins-molecules", "muted_ochre", "spatial_array", {"mode": "hex", "rows": 4, "cols": 5, "seed": 29}, ["spatial", "proteomics", "antibody", "array"], "Hexagonal spatial array profiling multiplexed protein expression across tissue."),
            ("spatial_epigenome_array", "Spatial chromatin accessibility array", "dna-rna-crispr", "dusty_plum", "spatial_array", {"mode": "square_grid", "n": 4, "seed": 30}, ["spatial", "ATAC", "epigenome", "array"], "Spatial grid mapping open chromatin accessibility across tissue coordinates."),
            ("spatial_metabolomics_grid", "Spatial imaging metabolomics grid", "proteins-molecules", "muted_ochre", "spatial_array", {"mode": "square_grid", "n": 5, "seed": 31}, ["spatial", "metabolomics", "MSI", "grid"], "Pixel-by-pixel mass spectrometry imaging grid of tissue metabolites."),
            ("fiducial_frame_alignment", "Spatial slide fiducial frame alignment", "labware-assays", "lab_graphite", "spatial_array", {"mode": "hex", "rows": 3, "cols": 4, "seed": 32}, ["spatial", "fiducial", "alignment", "slide"], "Capture array frame anchored by four high-contrast corner fiducial markers."),
            ("tissue_permeabilization_slide", "Tissue permeabilization release array", "labware-assays", "sage_teal", "spatial_array", {"mode": "oligo_capture", "n": 4, "seed": 33}, ["spatial", "permeabilization", "mRNA", "diffusion"], "Controlled mRNA release from permeabilized tissue onto surface capture oligos."),
            ("ffpe_probe_ligation", "FFPE templated probe ligation", "dna-rna-crispr", "terracotta", "spatial_array", {"mode": "oligo_capture", "n": 6, "seed": 34}, ["spatial", "FFPE", "ligation", "probe"], "Paired probe hybridization and ligation for degraded FFPE tissue transcripts."),
            ("spatial_variable_gene_map", "Spatially variable gene expression map", "cells-immune", "slate_blue", "spatial_array", {"mode": "tissue_overlay", "seed": 35}, ["spatial", "SVG", "expression", "gradient"], "Tissue overlay highlighting a spatially structured gene expression gradient."),
            ("spatial_autocorrelation_grid", "Spatial autocorrelation hotspot map", "signaling-arrows", "terracotta", "spatial_array", {"mode": "tissue_overlay", "seed": 36}, ["spatial", "Moran", "autocorrelation", "hotspot"], "Localized transcriptional hotspot detected by spatial autocorrelation."),
            ("spot_proportion_pie_map", "Multi-lineage spot proportion map", "cells-immune", "dusty_plum", "spatial_array", {"mode": "deconvolution", "seed": 37}, ["spatial", "proportion", "deconvolution", "lineage"], "Spatial spots annotated with multi-lineage cell-type composition wedges."),
            ("immune_infiltration_spots", "Immune infiltration spatial map", "cells-immune", "terracotta", "spatial_array", {"mode": "deconvolution", "seed": 38}, ["spatial", "immune", "infiltration", "niche"], "Capture spots quantifying immune cell infiltration across tissue zones."),
            ("microfluidic_barcode_channels", "Crossed microfluidic spatial barcoding", "labware-assays", "slate_blue", "spatial_array", {"mode": "square_grid", "n": 4, "seed": 39}, ["spatial", "microfluidic", "deterministic", "barcoding"], "Orthogonal microfluidic channel intersections delivering X-Y spatial barcodes."),
            ("photocleavable_roi_capture", "Photocleavable spatial ROI capture", "labware-assays", "muted_ochre", "in_situ_probe", {"mode": "cyclic", "seed": 40}, ["spatial", "photocleavable", "UV", "ROI"], "Focused UV illumination releasing barcoded probes from a targeted tissue ROI."),
            ("single_molecule_transcript_dots", "Subcellular transcript localization dots", "dna-rna-crispr", "sage_teal", "tissue_seg", {"mode": "voronoi", "seed": 41}, ["spatial", "subcellular", "mRNA", "localization"], "Segmented cells showing polarized intracellular transcript localization."),
            ("tissue_microenvironment_hub", "Spatial microenvironment interaction hub", "signaling-arrows", "muted_ochre", "tissue_seg", {"mode": "graph", "seed": 42}, ["spatial", "microenvironment", "hub", "graph"], "Central niche hub cell connected to surrounding stromal and immune neighbors."),
            ("tertiary_lymphoid_niche", "Spatial lymphoid aggregate niche", "cells-immune", "sage_teal", "bead_puck", {"mode": "puck", "ring1": 6, "ring2": 10, "seed": 43}, ["spatial", "lymphoid", "niche", "aggregate"], "Concentric spatial organization of a lymphoid tissue aggregate."),
            ("cortical_layer_laminar_stack", "Laminar cortical layer spatial stack", "cells-immune", "slate_blue", "serial_stack", {"slices": 5, "pins": False, "roi": True}, ["spatial", "laminar", "cortex", "layers"], "Five laminar tissue layers stacked with vertical cortical column ROI."),
            ("spatial_rna_velocity_field", "Spatial tissue RNA velocity field", "signaling-arrows", "dusty_plum", "tissue_seg", {"mode": "ligand_field", "seed": 45}, ["spatial", "velocity", "differentiation", "vector"], "Directional differentiation vectors mapped across a spatial tissue axis."),
            ("spatial_clonal_expansion_map", "Spatial clonal territory map", "cells-immune", "terracotta", "tissue_seg", {"mode": "voronoi", "seed": 46}, ["spatial", "clones", "territory", "lineage"], "Contiguous clonal cell territories mapped onto segmented tissue histology."),
            ("spatial_receptor_colocalization", "Receptor-ligand spatial colocalization", "receptors-membranes", "sage_teal", "bead_puck", {"mode": "single", "rays": 6, "seed": 47}, ["spatial", "colocalization", "receptor", "ligand"], "Spatial spot showing radially colocalized ligand and receptor transcripts."),
            ("histology_tile_embedding", "Histology patch spatial embedding", "labware-assays", "lab_graphite", "spatial_array", {"mode": "square_grid", "n": 4, "seed": 48}, ["spatial", "histology", "tiles", "patch"], "Tiled H&E tissue patches aligned with spatial gene expression spots."),
            ("spatial_batch_alignment", "Cross-slice spatial coordinate alignment", "signaling-arrows", "slate_blue", "serial_stack", {"slices": 3, "pins": True, "roi": False}, ["spatial", "alignment", "registration", "slices"], "Three serial sections warped into a shared spatial coordinate frame."),
            ("spatial_multiomics_puck", "Joint RNA-protein spatial bead puck", "labware-assays", "terracotta", "bead_puck", {"mode": "puck", "ring1": 5, "ring2": 11, "seed": 50}, ["spatial", "multiomics", "RNA", "protein"], "Dual-capture spatial bead puck co-profiling transcripts and surface proteins."),
        ],
    ),
    # ==================== BATCH 78: SINGLE-CELL MULTI-OMICS ====================
    (
        "eb78_single_cell_multiomics",
        "Single-Cell Multi-Omics",
        [
            ("droplet_cell_encapsulation", "Microfluidic droplet cell encapsulation", "labware-assays", "sage_teal", "droplet_chip", {"mode": "cross"}, ["single-cell", "microfluidic", "droplet", "encapsulation"], "Cross-junction microfluidic chip co-encapsulating single cells with barcoded beads."),
            ("droplet_y_junction_merge", "Y-junction droplet reagent merge", "labware-assays", "slate_blue", "droplet_chip", {"mode": "y_merge"}, ["single-cell", "droplet", "merge", "microfluidic"], "Y-junction microfluidic channel merging single-cell suspension with lysis reagents."),
            ("double_emulsion_droplet", "Water-oil-water double emulsion droplet", "labware-assays", "dusty_plum", "droplet_chip", {"mode": "double_emulsion"}, ["single-cell", "double-emulsion", "droplet", "sorting"], "Concentric double-emulsion droplets compatible with aqueous flow sorting."),
            ("microfluidic_droplet_sorter", "Microfluidic dielectrophoretic droplet sorter", "labware-assays", "terracotta", "droplet_chip", {"mode": "sort"}, ["single-cell", "droplet", "sorter", "microfluidic"], "Bifurcated microfluidic channel deflecting target droplets into collection arm."),
            ("split_pool_3round_index", "Three-round split-pool combinatorial indexing", "labware-assays", "slate_blue", "split_pool", {"rounds": 3}, ["single-cell", "split-pool", "combinatorial", "indexing"], "Microplate split-and-pool barcoding assembling a three-segment cellular index."),
            ("split_pool_4round_index", "Four-round combinatorial cell indexing", "labware-assays", "dusty_plum", "split_pool", {"rounds": 4}, ["single-cell", "split-pool", "barcoding", "plate"], "High-throughput four-round combinatorial split-pool barcoding workflow."),
            ("scrna_poly_a_capture", "Single-cell 3-prime mRNA capture", "dna-rna-crispr", "slate_blue", "bead_puck", {"mode": "single", "rays": 8, "seed": 57}, ["scRNA-seq", "mRNA", "barcoding", "capture"], "Barcoded gel bead capturing polyadenylated single-cell transcripts."),
            ("full_length_scrna_plate", "Full-length single-cell plate assay", "labware-assays", "muted_ochre", "split_pool", {"rounds": 2}, ["scRNA-seq", "full-length", "plate", "isoform"], "Plate-based full-length single-cell transcriptomic library preparation."),
            ("scatac_open_chromatin", "Single-cell ATAC open chromatin assay", "dna-rna-crispr", "dusty_plum", "multiome_nuc", {"mode": "joint"}, ["scATAC-seq", "chromatin", "accessibility", "nucleus"], "Single nucleus assayed for open chromatin accessibility and tagmentation."),
            ("multiome_joint_rna_atac", "Single-cell joint RNA and ATAC multiome", "cells-immune", "slate_blue", "multiome_nuc", {"mode": "joint"}, ["multiome", "scRNA-seq", "scATAC-seq", "joint"], "Dual-modality single-cell assay pairing nuclear ATAC peaks with mRNA."),
            ("cite_seq_adt_antibody", "Antibody-derived tag surface profiling", "receptors-membranes", "terracotta", "multiome_nuc", {"mode": "cite", "n_ab": 6}, ["CITE-seq", "ADT", "antibody", "surface-protein"], "Cell labeled with DNA-barcoded antibodies for joint RNA and surface protein readout."),
            ("high_plex_adt_panel", "High-plex barcoded antibody panel", "receptors-membranes", "sage_teal", "multiome_nuc", {"mode": "cite", "n_ab": 8}, ["CITE-seq", "multiplex", "antibody", "oligo"], "Single cell decorated with eight distinct oligonucleotide-tagged antibodies."),
            ("cell_hashtag_multiplexing", "Cell hash-tag oligonucleotide multiplexing", "receptors-membranes", "muted_ochre", "multiome_nuc", {"mode": "hto", "n_ab": 5}, ["HTO", "hashtag", "multiplexing", "demultiplex"], "Sample-specific hash-tag oligonucleotides enabling pooled single-cell runs."),
            ("lipid_tag_sample_plex", "Lipid-anchored sample multiplexing tag", "receptors-membranes", "dusty_plum", "multiome_nuc", {"mode": "hto", "n_ab": 7}, ["multiplexing", "lipid-tag", "membrane", "single-cell"], "Membrane-anchored lipid-oligonucleotide tags barcoding pooled samples."),
            ("nuclei_isolation_prep", "Single-nucleus isolation with nuclear pores", "organelles", "dusty_plum", "multiome_nuc", {"mode": "nuclei"}, ["snRNA-seq", "nuclei", "isolation", "organelle"], "Intact isolated nucleus showing nuclear pore complexes for snRNA-seq."),
            ("nuclear_envelope_sorting", "Intact nucleus suspension prep", "organelles", "slate_blue", "multiome_nuc", {"mode": "nuclei"}, ["nuclei", "suspension", "single-nucleus", "prep"], "Purified single nucleus prepared from frozen tissue for nuclear multi-omics."),
            ("tcr_alpha_beta_repertoire", "Paired TCR alpha-beta clonal receptor", "receptors-membranes", "sage_teal", "repertoire", {"mode": "tcr"}, ["TCR", "VDJ", "repertoire", "T-cell"], "Paired T-cell receptor alpha and beta heterodimer with hypervariable CDR3 loop."),
            ("bcr_heavy_light_repertoire", "Paired BCR heavy-light immunoglobulin", "receptors-membranes", "slate_blue", "repertoire", {"mode": "tcr"}, ["BCR", "VDJ", "immunoglobulin", "B-cell"], "Paired B-cell receptor heavy and light chains for single-cell V(D)J profiling."),
            ("clonal_expansion_bubbles", "Single-cell clonal expansion repertoire", "cells-immune", "terracotta", "repertoire", {"mode": "clones"}, ["clonotype", "repertoire", "expansion", "immune"], "Proportional bubble packing depicting dominant and rare expanded T-cell clones."),
            ("repertoire_diversity_pack", "Immune repertoire clonotype diversity", "cells-immune", "sage_teal", "repertoire", {"mode": "clones"}, ["repertoire", "diversity", "clonotype", "VDJ"], "Polyclonal repertoire bubble distribution illustrating clonotype richness."),
            ("perturb_seq_crispr_screen", "Pooled CRISPR single-cell perturbation screen", "dna-rna-crispr", "terracotta", "lineage_tree", {"mode": "perturb"}, ["Perturb-seq", "CRISPR", "screen", "single-cell"], "Pooled guide-RNA library transduced into cells and read out by single-cell states."),
            ("dual_guide_perturb_screen", "Combinatorial dual-guide perturbation screen", "dna-rna-crispr", "dusty_plum", "lineage_tree", {"mode": "perturb"}, ["Perturb-seq", "combinatorial", "CRISPR", "epistasis"], "Combinatorial gene-pair CRISPR perturbation screen mapped to transcriptional states."),
            ("lineage_barcoding_tree", "Single-cell lineage barcoding tree", "cells-immune", "slate_blue", "lineage_tree", {"mode": "tree"}, ["lineage", "barcoding", "phylogeny", "clonal"], "Phylogenetic lineage tree reconstructed from heritable CRISPR barcode scars."),
            ("somatic_clone_phylogeny", "Somatic clonal mutation phylogeny", "cells-immune", "sage_teal", "lineage_tree", {"mode": "tree"}, ["lineage", "somatic", "phylogeny", "clones"], "Branching clonal phylogeny linking single-cell mitochondrial or somatic variants."),
            ("doublet_encapsulation_qc", "Microfluidic cell doublet detection", "labware-assays", "terracotta", "droplet_chip", {"mode": "cross"}, ["doublet", "QC", "droplet", "single-cell"], "Microfluidic encapsulation highlighting co-encapsulated doublet detection."),
            ("ambient_rna_soup_filter", "Ambient RNA background decontamination", "dna-rna-crispr", "lab_graphite", "droplet_chip", {"mode": "double_emulsion"}, ["ambient-RNA", "QC", "droplet", "decontamination"], "Separating true cellular droplets from ambient cell-free RNA background."),
            ("sc_methylation_bisulfite", "Single-cell DNA methylation assay", "dna-rna-crispr", "dusty_plum", "multiome_nuc", {"mode": "nuclei"}, ["scBS-seq", "methylation", "epigenome", "single-cell"], "Single-nucleus bisulfite conversion profiling CpG methylation states."),
            ("sc_cut_tag_histone", "Single-cell histone modification profiling", "dna-rna-crispr", "muted_ochre", "multiome_nuc", {"mode": "joint"}, ["scCUT&Tag", "histone", "chromatin", "single-cell"], "Antibody-tethered transposase profiling histone marks in single nuclei."),
            ("sc_rna_protein_atac_trimodal", "Trimodal RNA-ATAC-protein single cell", "cells-immune", "terracotta", "multiome_nuc", {"mode": "cite", "n_ab": 6}, ["trimodal", "TEA-seq", "multiome", "single-cell"], "Simultaneous measurement of surface epitopes, chromatin accessibility, and mRNA."),
            ("sc_isoform_long_read", "Single-cell full-length isoform barcoding", "dna-rna-crispr", "slate_blue", "split_pool", {"rounds": 3}, ["isoform", "splicing", "single-cell", "long-read"], "Barcoded full-length cDNA libraries resolving single-cell transcript isoforms."),
            ("sc_mitochondrial_lineage", "Mitochondrial variant lineage tracing", "organelles", "terracotta", "lineage_tree", {"mode": "tree"}, ["mtDNA", "lineage", "tracing", "single-cell"], "Clonal lineage reconstruction using endogenous mitochondrial DNA mutations."),
            ("sc_patch_seq_electrophys", "Single-cell transcriptomic patch assay", "cells-immune", "muted_ochre", "droplet_chip", {"mode": "y_merge"}, ["Patch-seq", "neuron", "single-cell", "transcriptome"], "Aspiration of single-cell cytosol linking cellular physiology to gene expression."),
            ("sc_crispri_repression_pool", "Single-cell CRISPRi knockdown screen", "dna-rna-crispr", "slate_blue", "lineage_tree", {"mode": "perturb"}, ["CRISPRi", "knockdown", "Perturb-seq", "screen"], "Transcriptional repression screen linking enhancer guides to single-cell states."),
            ("sc_crispra_activation_pool", "Single-cell CRISPRa activation screen", "dna-rna-crispr", "sage_teal", "lineage_tree", {"mode": "perturb"}, ["CRISPRa", "activation", "Perturb-seq", "screen"], "Gene activation perturbation library profiled at single-cell resolution."),
            ("sc_intracellular_epitope", "Intracellular phospho-protein barcoding", "proteins-molecules", "dusty_plum", "multiome_nuc", {"mode": "cite", "n_ab": 5}, ["phospho-protein", "intracellular", "barcoding", "single-cell"], "Fixed-cell barcoded antibody profiling of intracellular signaling proteins."),
            ("sc_metabolic_labeling_rna", "Metabolic nascent RNA labeling assay", "dna-rna-crispr", "sage_teal", "bead_puck", {"mode": "single", "rays": 7, "seed": 86}, ["nascent-RNA", "4sU", "labeling", "single-cell"], "Pulse-chase nucleotide analog labeling separating newly transcribed single-cell RNA."),
            ("sc_fixed_rna_probe_capture", "Fixed-cell probe-based RNA profiling", "dna-rna-crispr", "lab_graphite", "droplet_chip", {"mode": "cross"}, ["fixed-cell", "probe", "scRNA-seq", "FFPE"], "Probe hybridization workflow enabling single-cell RNA profiling of fixed tissues."),
            ("sc_dna_cnv_profiling", "Single-cell copy-number DNA profiling", "dna-rna-crispr", "slate_blue", "multiome_nuc", {"mode": "nuclei"}, ["scDNA-seq", "CNV", "genome", "single-cell"], "Single-nucleus whole-genome amplification for clonal copy-number profiling."),
            ("sc_immune_antigen_tetramer", "Barcoded antigen-multimer T-cell capture", "receptors-membranes", "terracotta", "repertoire", {"mode": "tcr"}, ["pMHC", "tetramer", "antigen", "TCR"], "DNA-barcoded peptide-MHC multimer linking TCR sequence to antigen specificity."),
            ("sc_barcoded_nanowell_array", "Picowell single-cell capture array", "labware-assays", "lab_graphite", "split_pool", {"rounds": 3}, ["picowell", "nanowell", "single-cell", "capture"], "Gravity-settled single cells paired with barcoded beads inside micro-wells."),
            ("sc_droplet_picoinjection", "Microfluidic droplet pico-injection", "labware-assays", "muted_ochre", "droplet_chip", {"mode": "y_merge"}, ["pico-injection", "droplet", "microfluidic", "assay"], "Electric-field-assisted reagent injection into moving single-cell droplets."),
            ("sc_droplet_demulsification", "Droplet emulsion breaking and recovery", "labware-assays", "sage_teal", "droplet_chip", {"mode": "sort"}, ["demulsification", "recovery", "droplet", "cDNA"], "Breaking single-cell oil emulsion to recover pooled barcoded cDNA."),
            ("sc_cell_hashing_demux", "Demultiplexed donor hash-tag clusters", "cells-immune", "slate_blue", "repertoire", {"mode": "clones"}, ["demultiplex", "HTO", "donors", "single-cell"], "Separating pooled donor samples using hash-tag barcode counts."),
            ("sc_genotype_demultiplex", "Natural genetic variant demultiplexing", "dna-rna-crispr", "dusty_plum", "split_pool", {"rounds": 4}, ["SNP", "demultiplexing", "donors", "single-cell"], "Assigning pooled cells to donors via natural expressed SNP genotypes."),
            ("sc_cross_species_barnyard", "Two-species barnyard multiplet QC", "cells-immune", "muted_ochre", "repertoire", {"mode": "clones"}, ["barnyard", "QC", "multiplet", "species"], "Mixed-species single-cell experiment verifying low droplet multiplet rate."),
            ("sc_chromatin_rna_linkage", "Cis-regulatory peak-to-gene linkage", "dna-rna-crispr", "sage_teal", "multiome_nuc", {"mode": "joint"}, ["cis-regulatory", "enhancer", "multiome", "linkage"], "Correlating single-cell ATAC peaks with target gene expression in the same nucleus."),
            ("sc_tcr_clonal_tracking", "Longitudinal TCR clonal tracking", "cells-immune", "terracotta", "lineage_tree", {"mode": "tree"}, ["TCR", "longitudinal", "tracking", "clones"], "Tracking persistent and expanding T-cell clonotypes across treatment time points."),
            ("sc_spatial_dissociation_bridge", "Dissociated-to-spatial cell bridge", "cells-immune", "slate_blue", "droplet_chip", {"mode": "double_emulsion"}, ["single-cell", "spatial", "bridge", "reference"], "Single-cell suspension reference atlas paired with spatial tissue profiling."),
            ("sc_umi_deduplication_bar", "Unique molecular identifier deduplication", "dna-rna-crispr", "lab_graphite", "split_pool", {"rounds": 2}, ["UMI", "deduplication", "counting", "barcode"], "Collapsing PCR duplicate reads sharing identical cell barcode and UMI."),
            ("sc_atac_tn5_tagmentation", "Single-nucleus transposase tagmentation", "dna-rna-crispr", "terracotta", "bead_puck", {"mode": "single", "rays": 6, "seed": 100}, ["Tn5", "tagmentation", "scATAC-seq", "barcoding"], "Barcoded transposome complex inserting sequencing adapters into open chromatin."),
        ],
    ),
    # ==================== BATCH 79: MASS SPEC PROTEOMICS ====================
    (
        "eb79_mass_spec_proteomics",
        "Mass Spectrometry & Proteomics",
        [
            ("electrospray_ionization", "Electrospray ionization Taylor cone", "labware-assays", "slate_blue", "ion_source", {"mode": "esi"}, ["ESI", "electrospray", "ionization", "mass-spec"], "Capillary emitter forming a charged Taylor cone spray into mass spectrometer inlet."),
            ("nano_esi_emitter", "Nano-electrospray ionization emitter", "labware-assays", "sage_teal", "ion_source", {"mode": "esi"}, ["nanoESI", "proteomics", "emitter", "spray"], "Low-flow nano-electrospray emitter generating fine charged peptide droplets."),
            ("maldi_target_plate", "MALDI laser desorption target plate", "labware-assays", "terracotta", "ion_source", {"mode": "maldi"}, ["MALDI", "laser", "desorption", "matrix"], "Pulsed laser desorbing analyte ions from crystalline matrix spots on a target plate."),
            ("maldi_imaging_source", "MALDI tissue imaging ion source", "labware-assays", "dusty_plum", "ion_source", {"mode": "maldi"}, ["MALDI-MSI", "imaging", "laser", "plume"], "Rastered laser desorption source generating spatial ion plumes from tissue."),
            ("quadrupole_mass_filter", "Quadrupole hyperbolic mass filter", "labware-assays", "slate_blue", "mass_analyzer", {"mode": "quadrupole"}, ["quadrupole", "mass-filter", "m/z", "MS"], "Four parallel quadrupole rods transmitting a resonant m/z ion trajectory."),
            ("triple_quadrupole_srm", "Triple quadrupole selected reaction monitor", "labware-assays", "lab_graphite", "mass_analyzer", {"mode": "quadrupole"}, ["QQQ", "SRM", "MRM", "targeted-MS"], "Mass-filtering quadrupole stage isolating targeted precursor-to-product transitions."),
            ("electrostatic_mass_trap", "Electrostatic spindle orbital mass trap", "labware-assays", "dusty_plum", "mass_analyzer", {"mode": "electrostatic_trap"}, ["mass-trap", "high-resolution", "FT-MS", "analyzer"], "Coaxial spindle electrostatic trap measuring axial ion oscillation frequencies."),
            ("ft_ion_trap_analyzer", "Fourier-transform electrostatic analyzer", "labware-assays", "slate_blue", "mass_analyzer", {"mode": "electrostatic_trap"}, ["FT-MS", "electrostatic", "high-res", "proteomics"], "High-resolution orbital ion trap separating closely spaced isotopic peaks."),
            ("tof_reflectron_tube", "Time-of-flight reflectron flight tube", "labware-assays", "sage_teal", "mass_analyzer", {"mode": "tof"}, ["TOF", "reflectron", "flight-tube", "MS"], "Field-free time-of-flight tube with electrostatic ion mirror focusing arrival times."),
            ("linear_tof_analyzer", "Linear time-of-flight mass analyzer", "labware-assays", "lab_graphite", "mass_analyzer", {"mode": "tof"}, ["TOF", "linear", "high-mass", "MS"], "Drift tube separating accelerated ions by mass-to-charge velocity."),
            ("tandem_ms_collision_cell", "Tandem MS/MS collision fragmentation cell", "labware-assays", "terracotta", "mass_analyzer", {"mode": "collision"}, ["MS/MS", "CID", "HCD", "fragmentation"], "Collision cell fragmenting an isolated precursor peptide ion into product ions."),
            ("etd_fragmentation_cell", "Electron-transfer dissociation cell", "labware-assays", "muted_ochre", "mass_analyzer", {"mode": "collision"}, ["ETD", "fragmentation", "PTM", "MS/MS"], "Soft fragmentation cell preserving labile post-translational modifications."),
            ("lc_ms_chromatogram", "LC-MS total ion chromatogram", "labware-assays", "slate_blue", "chrom_spec", {"mode": "chromatogram", "seed": 113}, ["LC-MS", "chromatogram", "TIC", "elution"], "Reversed-phase liquid chromatography elution trace of separated peptides."),
            ("extracted_ion_chromatogram", "Extracted ion chromatogram peak", "labware-assays", "sage_teal", "chrom_spec", {"mode": "chromatogram", "seed": 114}, ["XIC", "chromatogram", "quantification", "LC-MS"], "Narrow m/z extracted ion chromatogram quantifying a target peptide elution peak."),
            ("ms2_fragment_spectrum", "Tandem MS/MS b-y fragment spectrum", "proteins-molecules", "terracotta", "chrom_spec", {"mode": "spectrum", "peaks": 11, "seed": 115}, ["MS2", "spectrum", "b-ions", "y-ions"], "Peptide fragment ion stick spectrum encoding amino acid sequence ladder."),
            ("ms1_isotopic_envelope", "MS1 peptide isotopic envelope spectrum", "proteins-molecules", "slate_blue", "chrom_spec", {"mode": "spectrum", "peaks": 9, "seed": 116}, ["MS1", "isotope", "envelope", "charge-state"], "High-resolution MS1 precursor spectrum resolving 13C isotopic spacing."),
            ("dia_swath_windows", "Data-independent acquisition m/z windows", "labware-assays", "dusty_plum", "chrom_spec", {"mode": "dia_windows", "windows": 6, "seed": 117}, ["DIA", "isolation-windows", "proteomics", "MS"], "Stepped sequential m/z isolation windows covering the full precursor range."),
            ("variable_dia_windows", "Variable-width DIA isolation schedule", "labware-assays", "sage_teal", "chrom_spec", {"mode": "dia_windows", "windows": 7, "seed": 118}, ["DIA", "variable-windows", "proteomics", "acquisition"], "Density-matched variable-width isolation windows for deep DIA proteomics."),
            ("tmt_isobaric_reporters", "Isobaric tandem mass tag reporter cluster", "proteins-molecules", "muted_ochre", "chrom_spec", {"mode": "tmt", "seed": 119}, ["TMT", "isobaric", "multiplex", "reporter-ions"], "Low-m/z reporter ion cluster quantifying multiplexed isobaric-labeled samples."),
            ("silac_heavy_light_pairs", "Metabolic heavy-light isotopic peptide pairs", "proteins-molecules", "slate_blue", "chrom_spec", {"mode": "tmt", "seed": 120}, ["SILAC", "isotopic", "quantification", "proteomics"], "Paired light and heavy stable-isotope-labeled peptide peaks."),
            ("phosphopeptide_enrichment", "Phosphopeptide metal-oxide enrichment", "proteins-molecules", "terracotta", "protein_ms", {"mode": "phospho"}, ["phosphoproteomics", "TiO2", "IMAC", "enrichment"], "Phosphorylated peptide selectively captured on a titanium-oxide affinity bead."),
            ("imac_phospho_capture", "Immobilized metal affinity phosphopeptide", "proteins-molecules", "muted_ochre", "protein_ms", {"mode": "phospho"}, ["IMAC", "phosphate", "enrichment", "proteomics"], "Affinity bead capturing multi-phosphorylated signaling peptides."),
            ("native_ms_complex", "Native MS intact protein complex", "proteins-molecules", "slate_blue", "protein_ms", {"mode": "native"}, ["native-MS", "complex", "stoichiometry", "structural"], "Intact non-covalent tetrameric protein complex with low-charge MS envelope."),
            ("membrane_complex_native_ms", "Native MS detergent-micelle complex", "proteins-molecules", "sage_teal", "protein_ms", {"mode": "native"}, ["native-MS", "membrane-protein", "complex", "assembly"], "Intact multi-subunit complex released in native mass spectrometry."),
            ("crosslinking_ms_domains", "Chemical crosslinking MS domain map", "proteins-molecules", "dusty_plum", "protein_ms", {"mode": "crosslink"}, ["XL-MS", "crosslinking", "structural", "interactions"], "Inter- and intra-protein lysine crosslink arcs mapping 3D domain proximity."),
            ("cleavable_crosslinker_ms", "MS-cleavable crosslinker contact arcs", "proteins-molecules", "terracotta", "protein_ms", {"mode": "crosslink"}, ["XL-MS", "cleavable", "structural", "proteomics"], "MS-cleavable crosslink restraints connecting interacting protein subunits."),
            ("hdx_ms_uptake_curve", "Hydrogen-deuterium exchange uptake curve", "proteins-molecules", "sage_teal", "protein_ms", {"mode": "hdx"}, ["HDX-MS", "deuterium", "dynamics", "conformation"], "Deuterium uptake kinetics comparing solvent-exposed versus protected peptides."),
            ("differential_hdx_binding", "Differential HDX-MS epitope protection", "proteins-molecules", "slate_blue", "protein_ms", {"mode": "hdx"}, ["HDX-MS", "epitope", "binding", "protection"], "Reduced deuterium uptake curve mapping ligand-induced backbone protection."),
            ("ion_mobility_drift_cell", "Ion mobility collision cross-section cell", "labware-assays", "muted_ochre", "mass_analyzer", {"mode": "tof"}, ["IMS", "ion-mobility", "CCS", "separation"], "Gas-phase drift cell separating isobaric ions by shape and cross-section."),
            ("trapped_ion_mobility", "Trapped ion mobility separation funnel", "labware-assays", "slate_blue", "mass_analyzer", {"mode": "quadrupole"}, ["TIMS", "ion-mobility", "proteomics", "separation"], "Electric-field gradient trapping and eluting peptide ions by mobility."),
            ("top_down_intact_proteoform", "Top-down intact proteoform spectrum", "proteins-molecules", "dusty_plum", "chrom_spec", {"mode": "spectrum", "peaks": 13, "seed": 131}, ["top-down", "proteoform", "intact", "MS"], "Intact protein fragmentation spectrum resolving combinatorial proteoforms."),
            ("bottom_up_tryptic_digest", "Bottom-up tryptic peptide chromatogram", "proteins-molecules", "sage_teal", "chrom_spec", {"mode": "chromatogram", "seed": 132}, ["bottom-up", "trypsin", "peptides", "LC-MS"], "Liquid chromatography gradient separating complex tryptic peptide digests."),
            ("glycopeptide_enrichment_ms", "Glycopeptide HILIC enrichment assay", "proteins-molecules", "muted_ochre", "protein_ms", {"mode": "phospho"}, ["glycoproteomics", "HILIC", "glycan", "MS"], "Affinity capture of glycosylated peptides prior to oxonium-ion MS/MS."),
            ("ubiquitin_remnant_enrich", "Ubiquitin di-Gly remnant peptide capture", "proteins-molecules", "terracotta", "protein_ms", {"mode": "phospho"}, ["ubiquitomics", "di-Gly", "enrichment", "PTM"], "Immunoaffinity enrichment of K-GG remnant peptides for ubiquitomics."),
            ("affinity_purification_ms", "Affinity purification MS interactome", "proteins-molecules", "slate_blue", "protein_ms", {"mode": "native"}, ["AP-MS", "interactome", "pull-down", "complex"], "Bait-prey protein complex purified for quantitative interaction proteomics."),
            ("proximity_labeling_ms", "Proximity-labeling biotinylation proteomics", "proteins-molecules", "dusty_plum", "protein_ms", {"mode": "crosslink"}, ["BioID", "APEX", "proximity-labeling", "proteomics"], "Spatial proximity biotinylation mapping local protein neighborhoods."),
            ("single_cell_proteomics_ms", "Ultra-sensitive single-cell proteomics MS", "proteins-molecules", "sage_teal", "ion_source", {"mode": "esi"}, ["scProteomics", "nanoESI", "single-cell", "MS"], "Ultra-low-flow nano-electrospray emitter for single-cell mass spectrometry."),
            ("thermal_proteome_profiling", "Thermal proteome melting curve MS", "proteins-molecules", "terracotta", "protein_ms", {"mode": "hdx"}, ["TPP", "CETSA", "melting-curve", "drug-target"], "Temperature-dependent protein solubility curves detecting ligand stabilization."),
            ("limited_proteolysis_ms", "Limited proteolysis conformational MS", "proteins-molecules", "muted_ochre", "protein_ms", {"mode": "crosslink"}, ["LiP-MS", "conformation", "proteolysis", "structural"], "Structure-sensitive cleavage sites reporting conformational changes proteome-wide."),
            ("spectral_library_matching", "MS2 spectral library mirror match", "proteins-molecules", "lab_graphite", "chrom_spec", {"mode": "spectrum", "peaks": 10, "seed": 140}, ["spectral-library", "PSM", "matching", "proteomics"], "Experimental MS/MS fragment peaks aligned against reference peptide library."),
            ("prm_targeted_quant", "Parallel reaction monitoring transition set", "labware-assays", "slate_blue", "chrom_spec", {"mode": "dia_windows", "windows": 5, "seed": 141}, ["PRM", "targeted", "quantification", "MS"], "High-resolution targeted product-ion transitions for clinical proteomics."),
            ("dda_topn_precursor_select", "Data-dependent Top-N precursor selection", "labware-assays", "terracotta", "chrom_spec", {"mode": "spectrum", "peaks": 8, "seed": 142}, ["DDA", "Top-N", "precursor", "MS1"], "Automated selection of the most intense MS1 precursor ions for fragmentation."),
            ("label_free_quant_peak_area", "Label-free MS1 peak area integration", "proteins-molecules", "sage_teal", "chrom_spec", {"mode": "chromatogram", "seed": 143}, ["LFQ", "peak-area", "quantification", "LC-MS"], "Integrating chromatographic elution peak areas for label-free proteomics."),
            ("c18_trap_analytical_column", "C18 reversed-phase trap and column", "labware-assays", "lab_graphite", "mass_analyzer", {"mode": "quadrupole"}, ["C18", "HPLC", "nanoLC", "column"], "Reversed-phase C18 capillary column separating hydrophobic peptide mixtures."),
            ("de_novo_peptide_sequencing", "De novo MS/MS peptide ladder", "proteins-molecules", "dusty_plum", "chrom_spec", {"mode": "spectrum", "peaks": 12, "seed": 145}, ["de-novo", "peptide", "sequencing", "MS/MS"], "Mass-difference ladder reconstructing peptide sequence without a database."),
            ("immunopeptidomics_hla_ms", "HLA immunopeptidomics ligandome MS", "cells-immune", "terracotta", "ion_source", {"mode": "esi"}, ["immunopeptidomics", "HLA", "MHC", "neoantigen"], "Eluted MHC-bound antigenic peptides profiled by high-resolution LC-MS/MS."),
            ("lipidomics_lc_ms_profile", "Untargeted lipidomics LC-MS profile", "proteins-molecules", "muted_ochre", "chrom_spec", {"mode": "chromatogram", "seed": 147}, ["lipidomics", "LC-MS", "lipids", "chromatogram"], "Chromatographic separation of phospholipid and sphingolipid classes."),
            ("metabolomics_ms2_network", "Metabolomics MS/MS fragmentation fingerprint", "proteins-molecules", "sage_teal", "mass_analyzer", {"mode": "collision"}, ["metabolomics", "MS/MS", "fragmentation", "small-molecule"], "Collision-induced dissociation of small-molecule metabolites for annotation."),
            ("ion_trap_ms3_synchronous", "Synchronous precursor selection MS3", "labware-assays", "dusty_plum", "chrom_spec", {"mode": "tmt", "seed": 149}, ["SPS-MS3", "TMT", "reporter", "ion-trap"], "Multi-notch MS3 fragmentation eliminating ratio compression in isobaric tagging."),
            ("faims_compensation_voltage", "Differential ion mobility CV filter", "labware-assays", "slate_blue", "mass_analyzer", {"mode": "electrostatic_trap"}, ["FAIMS", "ion-mobility", "filtering", "proteomics"], "High-field asymmetric waveform ion mobility filtering background singly charged ions."),
        ],
    ),
    # ==================== BATCH 80: FLOW & MASS CYTOMETRY ====================
    (
        "eb80_flow_mass_cytometry",
        "Flow & Mass Cytometry",
        [
            ("hydrodynamic_focusing_nozzle", "Hydrodynamic sheath focusing nozzle", "labware-assays", "slate_blue", "cyto_nozzle", {"mode": "hydro"}, ["flow-cytometry", "hydrodynamic", "focusing", "sheath"], "Sheath fluid focusing cells into a single-file stream through a laser beam."),
            ("laser_interrogation_point", "Flow cytometer laser interrogation point", "labware-assays", "terracotta", "cyto_nozzle", {"mode": "hydro"}, ["laser", "interrogation", "FSC", "SSC"], "Coaxial laser beam illuminating single cells with forward and side scatter detectors."),
            ("acoustic_focusing_capillary", "Acoustic standing-wave cell focusing", "labware-assays", "sage_teal", "cyto_nozzle", {"mode": "acoustic"}, ["acoustic", "focusing", "cytometry", "standing-wave"], "Ultrasonic standing waves aligning cells along the capillary centerline."),
            ("spectral_dichroic_optics", "Spectral cytometry dichroic optics train", "labware-assays", "dusty_plum", "cyto_nozzle", {"mode": "spectral"}, ["spectral-cytometry", "dichroic", "optics", "detectors"], "Multi-detector optical array capturing full fluorescence emission spectra."),
            ("spectral_unmixing_curves", "Spectral cytometry emission unmixing", "labware-assays", "dusty_plum", "cyto_gating", {"mode": "spectral"}, ["spectral", "unmixing", "fluorophores", "cytometry"], "Deconvolving overlapping fluorophore emission signatures across detector channels."),
            ("mass_cytometry_icp_torch", "Mass cytometry metal-tag plasma torch", "labware-assays", "muted_ochre", "mass_torch", {}, ["mass-cytometry", "ICP", "plasma", "metal-tag"], "Inductively coupled plasma torch atomizing lanthanide-tagged single cells."),
            ("lanthanide_ion_cloud_torch", "Lanthanide-isotope ion cloud atomizer", "labware-assays", "terracotta", "mass_torch", {}, ["lanthanide", "isotope", "mass-cytometry", "torch"], "High-temperature plasma converting metal-conjugated antibodies into an ion cloud."),
            ("droplet_cell_sorter_3way", "Three-way electrostatic droplet cell sorter", "labware-assays", "slate_blue", "droplet_sorter", {"ways": 3}, ["FACS", "cell-sorter", "electrostatic", "droplet"], "Charged cell-containing droplets deflected between plates into three collection tubes."),
            ("droplet_cell_sorter_2way", "Two-way electrostatic cell sorter", "labware-assays", "sage_teal", "droplet_sorter", {"ways": 2}, ["cell-sorter", "2-way", "electrostatic", "sorting"], "Bipolar electrostatic deflection separating target cells from waste stream."),
            ("droplet_cell_sorter_4way", "Four-way high-speed cell sorter", "labware-assays", "dusty_plum", "droplet_sorter", {"ways": 4}, ["cell-sorter", "4-way", "high-speed", "FACS"], "Four-way electrostatic deflection sorting four distinct immune subpopulations."),
            ("microfluidic_impedance_sorter", "Microfluidic impedance cell sorter", "labware-assays", "lab_graphite", "droplet_chip", {"mode": "sort"}, ["impedance", "microfluidic", "label-free", "sorter"], "Label-free microfluidic channel sorting cells by electrical impedance."),
            ("biaxial_contour_gate", "Biaxial density contour plot with gate", "cells-immune", "slate_blue", "cyto_gating", {"mode": "biaxial"}, ["gating", "biaxial", "contour", "cytometry"], "Two-parameter fluorescence density contour plot with polygonal positive gate."),
            ("quadrant_gating_plot", "Four-quadrant cytometry gating plot", "cells-immune", "sage_teal", "cyto_gating", {"mode": "biaxial"}, ["quadrant", "gating", "double-positive", "cytometry"], "Biaxial plot partitioned into single-positive, double-positive, and negative quadrants."),
            ("fluorescence_compensation_matrix", "Fluorescence spillover compensation matrix", "labware-assays", "dusty_plum", "cyto_gating", {"mode": "compensation"}, ["compensation", "spillover", "matrix", "cytometry"], "4x4 spillover matrix correcting spectral overlap between fluorochrome channels."),
            ("gating_hierarchy_cascade", "Hierarchical immune gating cascade", "cells-immune", "terracotta", "lineage_tree", {"mode": "tree"}, ["gating", "hierarchy", "immunophenotyping", "cascade"], "Sequential parent-to-child gating hierarchy isolating rare immune subsets."),
            ("fsc_ssc_singlet_gate", "Forward versus side scatter singlet gate", "cells-immune", "lab_graphite", "cyto_gating", {"mode": "biaxial"}, ["FSC", "SSC", "singlet", "debris"], "Light-scatter biaxial plot separating intact singlets from debris and doublets."),
            ("fmo_control_threshold", "Fluorescence-minus-one gate control", "labware-assays", "muted_ochre", "cyto_gating", {"mode": "spectral"}, ["FMO", "control", "threshold", "gating"], "Fluorescence-minus-one control curve establishing accurate positivity boundary."),
            ("imaging_flow_cytometry", "Imaging flow cytometry optical cell", "labware-assays", "slate_blue", "cyto_nozzle", {"mode": "spectral"}, ["imaging-cytometry", "morphology", "optics", "flow"], "High-throughput flow cytometer capturing brightfield and fluorescence cell images."),
            ("imaging_mass_cytometry", "Imaging mass cytometry laser ablation", "labware-assays", "terracotta", "ion_source", {"mode": "maldi"}, ["IMC", "laser-ablation", "mass-cytometry", "tissue"], "Pulsed laser ablating metal-tagged tissue spots into a mass cytometry torch."),
            ("phospho_flow_signaling", "Phospho-flow intracellular kinase assay", "cells-immune", "dusty_plum", "cyto_gating", {"mode": "biaxial"}, ["phospho-flow", "signaling", "kinase", "cytometry"], "Biaxial shift measuring stimulus-induced intracellular protein phosphorylation."),
            ("viability_dye_exclusion", "Live-dead viability dye exclusion gate", "cells-immune", "sage_teal", "cyto_gating", {"mode": "biaxial"}, ["viability", "live-dead", "gate", "QC"], "Excluding permeable dead cells using amine-reactive viability staining."),
            ("cell_cycle_dna_histogram", "Cell cycle G1-S-G2 DNA content peaks", "cells-immune", "slate_blue", "epigenome", {"mode": "nucleosome"}, ["cell-cycle", "G1", "S-phase", "G2M"], "DNA-intercalating dye distribution resolving diploid G1, S, and tetraploid G2/M peaks."),
            ("proliferation_dye_dilution", "Cell division dye dilution peaks", "cells-immune", "terracotta", "epigenome", {"mode": "nucleosome"}, ["CFSE", "proliferation", "dilution", "divisions"], "Halving fluorescence intensity peaks tracking sequential cell divisions."),
            ("barcoded_mass_cytometry", "Palladium-barcoded mass cytometry pool", "labware-assays", "muted_ochre", "split_pool", {"rounds": 3}, ["barcoding", "palladium", "mass-cytometry", "multiplex"], "Combinatorial metal-isotope barcoding pooling multiple samples into one tube."),
            ("bead_normalization_cyto", "Calibration bead signal normalization", "labware-assays", "lab_graphite", "bead_puck", {"mode": "puck", "ring1": 5, "ring2": 10, "seed": 175}, ["normalization", "beads", "QC", "cytometry"], "Internal four-element calibration beads correcting instrument signal drift."),
            ("autofluorescence_extraction", "Spectral autofluorescence extraction", "labware-assays", "sage_teal", "cyto_gating", {"mode": "spectral"}, ["autofluorescence", "spectral", "unmixing", "background"], "Separating intrinsic cellular autofluorescence signature from fluorochrome signal."),
            ("high_dim_cytometry_panel", "High-parameter 40-color antibody panel", "receptors-membranes", "dusty_plum", "multiome_nuc", {"mode": "cite", "n_ab": 8}, ["high-parameter", "panel", "antibodies", "cytometry"], "Deep immunophenotyping panel combining dozens of spectrally distinct antibodies."),
            ("doublet_pulse_width_qc", "Pulse-area versus pulse-height doublet QC", "labware-assays", "lab_graphite", "roc_cal", {"mode": "calibration"}, ["pulse-width", "doublet", "singlet", "QC"], "Diagonal area-versus-height pulse geometry filtering cell aggregates."),
            ("sort_purity_post_check", "Post-sort purity verification plot", "cells-immune", "sage_teal", "cyto_gating", {"mode": "biaxial"}, ["sort-purity", "verification", "FACS", "QC"], "Re-analysis of sorted fraction confirming >98% target population enrichment."),
            ("index_sorting_96well", "Single-cell index sorting into plates", "labware-assays", "slate_blue", "droplet_sorter", {"ways": 4}, ["index-sorting", "single-cell", "plate", "FACS"], "Recording fluorescence coordinates of each single cell sorted into plate wells."),
            ("nano_flow_ev_cytometry", "Nanoscale extracellular vesicle cytometry", "organelles", "muted_ochre", "cyto_nozzle", {"mode": "hydro"}, ["EV", "exosome", "nano-flow", "cytometry"], "High-sensitivity side-scatter detection of sub-200 nm extracellular vesicles."),
            ("cytokine_bead_multiplex", "Multiplexed cytokine capture bead array", "proteins-molecules", "terracotta", "bead_puck", {"mode": "puck", "ring1": 6, "ring2": 12, "seed": 182}, ["cytokine", "CBA", "bead-array", "multiplex"], "Fluorescently encoded capture beads quantifying soluble cytokines by flow."),
            ("calcium_flux_kinetics", "Intracellular calcium flux kinetics", "signaling-arrows", "sage_teal", "protein_ms", {"mode": "hdx"}, ["calcium-flux", "kinetics", "activation", "flow"], "Real-time ratiometric fluorescence surge following receptor stimulation."),
            ("intracellular_cytokine_ics", "Intracellular cytokine staining assay", "cells-immune", "terracotta", "multiome_nuc", {"mode": "cite", "n_ab": 5}, ["ICS", "cytokine", "T-cell", "flow"], "Secretion-blocked immune cells stained for intracellular effector cytokines."),
            ("minimal_residual_disease_gate", "Rare-event minimal residual disease gate", "clinical-medical", "dusty_plum", "cyto_gating", {"mode": "biaxial"}, ["MRD", "rare-event", "leukemia", "clinical-flow"], "High-event-count gating identifying rare aberrant leukemic blasts."),
            ("spectral_similarity_matrix", "Fluorochrome spectral similarity matrix", "labware-assays", "slate_blue", "cyto_gating", {"mode": "compensation"}, ["similarity-index", "panel-design", "spectral", "matrix"], "Pairwise cosine similarity matrix guiding low-spread spectral panel design."),
            ("spillover_spreading_matrix", "Spillover spreading error matrix", "labware-assays", "terracotta", "cyto_gating", {"mode": "compensation"}, ["SSM", "spreading", "panel-design", "cytometry"], "Quantifying photon-counting spread introduced by bright fluorochromes."),
            ("acoustic_droplet_ejector", "Acoustic droplet single-cell dispensing", "labware-assays", "sage_teal", "cyto_nozzle", {"mode": "acoustic"}, ["acoustic", "dispensing", "single-cell", "sorter"], "Focused acoustic pulse gently dispensing viable single cells without shear."),
            ("magnetic_column_pre_enrich", "Magnetic bead pre-enrichment column", "labware-assays", "lab_graphite", "droplet_sorter", {"ways": 2}, ["MACS", "magnetic", "enrichment", "sorting"], "Immunomagnetic separation enriching rare cell subsets prior to sorting."),
            ("mass_cyto_tof_detector", "Mass cytometry time-of-flight detector", "labware-assays", "muted_ochre", "mass_analyzer", {"mode": "tof"}, ["mass-cytometry", "TOF", "detector", "isotopes"], "Fast time-of-flight mass analyzer resolving 100+ atomic mass channels per cell."),
            ("mass_cyto_quadrupole_filter", "Low-mass ion filter for mass cytometry", "labware-assays", "slate_blue", "mass_analyzer", {"mode": "quadrupole"}, ["mass-cytometry", "quadrupole", "filter", "argon"], "Quadrupole filter removing abundant argon and biological matrix ions."),
            ("tandem_dye_integrity_check", "Tandem fluorochrome integrity check", "labware-assays", "terracotta", "cyto_gating", {"mode": "spectral"}, ["tandem-dye", "degradation", "QC", "cytometry"], "Detecting donor-channel leakage from degraded tandem fluorochrome conjugates."),
            ("microfluidic_valveless_sort", "Microfluidic pneumatic cell switch", "labware-assays", "sage_teal", "droplet_chip", {"mode": "sort"}, ["microfluidic", "gentle-sort", "cell-sorter", "chip"], "Low-pressure microfluidic actuator gently diverting fragile cells."),
            ("cyto_time_stability_qc", "Acquisition flow-rate stability QC", "labware-assays", "lab_graphite", "volcano_manh", {"mode": "ma"}, ["flow-rate", "time-QC", "cytometry", "stability"], "Monitoring fluorescence intensity versus acquisition time to flag clogs."),
            ("t_cell_memory_quadrants", "Memory T-cell differentiation quadrants", "cells-immune", "slate_blue", "cyto_gating", {"mode": "biaxial"}, ["T-cell", "memory", "naive", "effector"], "Four-quadrant separation of naive, central memory, and effector memory T cells."),
            ("b_cell_maturation_gate", "B-cell maturation trajectory gate", "cells-immune", "dusty_plum", "cyto_gating", {"mode": "biaxial"}, ["B-cell", "maturation", "plasmablast", "cytometry"], "Gating transitional, naive, memory, and plasmablast B-cell compartments."),
            ("myeloid_surface_panel", "Myeloid monocyte-dendritic cell panel", "cells-immune", "muted_ochre", "repertoire", {"mode": "clones"}, ["myeloid", "monocyte", "dendritic", "panel"], "Relative abundance clusters of classical, intermediate, and non-classical monocytes."),
            ("nk_cell_degranulation", "NK cell cytotoxicity degranulation assay", "cells-immune", "terracotta", "cyto_nozzle", {"mode": "hydro"}, ["NK-cell", "degranulation", "CD107a", "cytometry"], "Flow cytometric readout of surface degranulation markers on cytotoxic NK cells."),
            ("spectral_virtual_filter", "Virtual bandpass optical filter bank", "labware-assays", "slate_blue", "cyto_nozzle", {"mode": "spectral"}, ["virtual-filter", "spectral", "optics", "cytometry"], "Software-defined spectral bandpass regions replacing fixed dichroic mirrors."),
            ("automated_gating_clusters", "Unsupervised cytometry population clustering", "cells-immune", "sage_teal", "embedding", {"mode": "clusters", "seed": 200}, ["FlowSOM", "clustering", "unsupervised", "cytometry"], "Automated unsupervised clustering of high-dimensional cytometry populations."),
        ],
    ),
    # ==================== BATCH 81: SEQUENCING PLATFORMS ====================
    (
        "eb81_sequencing_platforms",
        "Sequencing Platforms & Epigenomics",
        [
            ("short_read_flowcell_2lane", "Two-lane short-read sequencing flow cell", "labware-assays", "slate_blue", "flowcell", {"lanes": 2, "seed": 201}, ["sequencing", "flow-cell", "short-read", "clusters"], "Glass flow cell containing two parallel lanes of bridge-amplified DNA clusters."),
            ("patterned_flowcell_4lane", "High-density patterned four-lane flow cell", "labware-assays", "sage_teal", "flowcell", {"lanes": 3, "seed": 202}, ["sequencing", "patterned", "flow-cell", "high-throughput"], "Multi-lane patterned nanowell flow cell for high-throughput short-read sequencing."),
            ("bridge_amplification_cluster", "Bridge-amplified clonal DNA cluster", "dna-rna-crispr", "dusty_plum", "in_situ_probe", {"mode": "hcr", "seed": 203}, ["bridge-amplification", "cluster", "sequencing", "DNA"], "Surface-tethered DNA bridge amplification forming clonal sequencing clusters."),
            ("reversible_terminator_cycle", "Reversible-terminator base incorporation", "dna-rna-crispr", "terracotta", "in_situ_probe", {"mode": "cyclic", "seed": 204}, ["SBS", "terminator", "cycling", "sequencing"], "Cyclic optical imaging of fluorescent reversible-terminator nucleotides."),
            ("zero_mode_waveguide_well", "Long-read zero-mode waveguide nanowell", "labware-assays", "muted_ochre", "waveguide_pore", {"mode": "zmw"}, ["ZMW", "long-read", "waveguide", "polymerase"], "Sub-wavelength metallic nanowell confining excitation to a single immobilized polymerase."),
            ("circular_consensus_smrt", "Circular consensus long-read template", "dna-rna-crispr", "slate_blue", "waveguide_pore", {"mode": "zmw"}, ["CCS", "HiFi", "long-read", "circular"], "Hairpin-ligated circular DNA template read repeatedly for high-accuracy consensus."),
            ("transmembrane_pore_sequencer", "Transmembrane protein pore DNA sequencer", "receptors-membranes", "sage_teal", "waveguide_pore", {"mode": "pore"}, ["protein-pore", "long-read", "ionic-current", "bilayer"], "Membrane-embedded biological pore measuring ionic current shifts as DNA translocates."),
            ("direct_rna_pore_sequencing", "Direct native RNA pore sequencing", "dna-rna-crispr", "dusty_plum", "waveguide_pore", {"mode": "pore"}, ["direct-RNA", "epitranscriptomics", "pore", "native"], "Native RNA strand translocating through a protein pore with modification squiggle."),
            ("adaptive_sampling_pore", "Real-time adaptive pore enrichment", "receptors-membranes", "terracotta", "waveguide_pore", {"mode": "pore"}, ["adaptive-sampling", "pore", "enrichment", "real-time"], "Voltage-controlled real-time ejection of off-target molecules from a protein pore."),
            ("optical_genome_mapping", "Optical genome mapping nick-labeled fiber", "dna-rna-crispr", "slate_blue", "hic_map", {"mode": "optical"}, ["optical-mapping", "structural-variant", "DNA-fiber", "barcode"], "Linearized ultra-long DNA molecules with fluorescent sequence-motif barcode labels."),
            ("nanochannel_dna_linearize", "Nanochannel linearized genomic fiber", "labware-assays", "sage_teal", "hic_map", {"mode": "optical"}, ["nanochannel", "optical-mapping", "fiber", "SV"], "Parallel nanochannels stretching megabase DNA fibers for structural variant mapping."),
            ("hic_contact_matrix_tad", "Hi-C 3D chromatin contact matrix", "dna-rna-crispr", "terracotta", "hic_map", {"mode": "triangle"}, ["Hi-C", "TAD", "3D-genome", "chromatin"], "Triangular chromatin interaction heatmap revealing nested TADs and loop anchors."),
            ("micro_c_nucleosome_map", "Micro-C nucleosome-resolution contact map", "dna-rna-crispr", "dusty_plum", "hic_map", {"mode": "triangle"}, ["Micro-C", "chromatin-loop", "enhancer-promoter", "3D-genome"], "Ultra-high-resolution contact matrix resolving fine enhancer-promoter loops."),
            ("chip_seq_peak_track", "ChIP-seq transcription factor peak track", "dna-rna-crispr", "slate_blue", "epigenome", {"mode": "peaks"}, ["ChIP-seq", "peaks", "transcription-factor", "track"], "Aligned enrichment signal peaks over genomic exon-intron gene structure."),
            ("cut_and_tag_chromatin", "CUT-and-Tag tethered chromatin profile", "dna-rna-crispr", "sage_teal", "epigenome", {"mode": "peaks"}, ["CUT&Tag", "chromatin", "low-input", "epigenome"], "Low-background antibody-tethered tagmentation signal tracks across a locus."),
            ("cut_and_run_nuclease", "CUT-and-RUN targeted chromatin cleavage", "dna-rna-crispr", "dusty_plum", "epigenome", {"mode": "peaks"}, ["CUT&RUN", "MNase", "chromatin", "epigenome"], "Sharp nuclease-released transcription factor footprints along a genomic locus."),
            ("atac_seq_fragment_sizes", "ATAC-seq nucleosome fragment periodicity", "dna-rna-crispr", "terracotta", "epigenome", {"mode": "nucleosome"}, ["ATAC-seq", "nucleosome", "fragment-size", "periodicity"], "Characteristic insert-size curve showing nucleosome-free, mono-, and di-nucleosome peaks."),
            ("mnase_seq_nucleosome_pos", "MNase-seq phased nucleosome positioning", "dna-rna-crispr", "muted_ochre", "epigenome", {"mode": "nucleosome"}, ["MNase-seq", "nucleosome", "positioning", "chromatin"], "Periodic nucleosome occupancy peaks flanking a transcription start site."),
            ("ribosome_profiling_footprint", "Ribosome profiling 3-nt footprint track", "organelles", "slate_blue", "epigenome", {"mode": "ribo"}, ["Ribo-seq", "ribosome", "footprint", "translation"], "Ribosome-protected mRNA footprints displaying 3-nucleotide codon periodicity."),
            ("polysome_gradient_profile", "Polysome sucrose gradient translation track", "organelles", "sage_teal", "epigenome", {"mode": "ribo"}, ["polysome", "translation", "mRNA", "ribosome"], "Multi-ribosome occupancy along translating mRNA open reading frames."),
            ("paired_end_insert_reads", "Paired-end short-read sequencing insert", "dna-rna-crispr", "lab_graphite", "flowcell", {"lanes": 2, "seed": 221}, ["paired-end", "insert", "short-read", "sequencing"], "Forward and reverse sequencing reads spanning a defined DNA library fragment."),
            ("dual_unique_index_library", "Unique dual-indexed sequencing library", "dna-rna-crispr", "slate_blue", "split_pool", {"rounds": 4}, ["UDI", "index-hopping", "library", "multiplex"], "Dual-indexed adapter design preventing index hopping on patterned flow cells."),
            ("whole_exome_hybrid_capture", "Whole-exome biotinylated bait capture", "dna-rna-crispr", "muted_ochre", "spatial_array", {"mode": "oligo_capture", "n": 5, "seed": 223}, ["WES", "exome", "hybrid-capture", "baits"], "Solution-phase biotinylated probes enriching coding exons for deep sequencing."),
            ("ctdna_liquid_biopsy_duplex", "Duplex-barcoded cell-free DNA sequencing", "clinical-medical", "terracotta", "flowcell", {"lanes": 2, "seed": 224}, ["ctDNA", "liquid-biopsy", "duplex", "UMI"], "Double-strand molecular barcoding achieving ultra-low error rates in cfDNA."),
            ("bisulfite_cpg_methylome", "Whole-genome CpG methylome track", "dna-rna-crispr", "dusty_plum", "epigenome", {"mode": "peaks"}, ["WGBS", "methylome", "CpG", "epigenetics"], "Base-resolution CpG methylation levels across promoters and CpG islands."),
            ("enzymatic_methyl_seq", "Enzymatic gentle DNA methylation track", "dna-rna-crispr", "sage_teal", "epigenome", {"mode": "peaks"}, ["EM-seq", "methylation", "epigenetics", "gentle"], "Damage-free enzymatic conversion preserving long fragments for methylomics."),
            ("m6a_rna_epitranscriptome", "m6A RNA modification peak profile", "dna-rna-crispr", "terracotta", "epigenome", {"mode": "peaks"}, ["m6A", "MeRIP", "epitranscriptome", "RNA"], "Enriched N6-methyladenosine modification peaks near stop codons and 3-prime UTRs."),
            ("clip_seq_rbp_binding", "CLIP-seq RNA-binding protein footprint", "proteins-molecules", "muted_ochre", "epigenome", {"mode": "ribo"}, ["CLIP-seq", "RBP", "crosslink", "RNA"], "UV-crosslinked RNA-binding protein footprints mapped at nucleotide resolution."),
            ("pro_seq_nascent_pol2", "PRO-seq nascent RNA polymerase run-on", "dna-rna-crispr", "slate_blue", "epigenome", {"mode": "peaks"}, ["PRO-seq", "GRO-seq", "PolII", "nascent-RNA"], "Strand-specific active RNA polymerase II pausing and elongation tracks."),
            ("cage_seq_tss_peaks", "CAGE-seq 5-prime transcription start peaks", "dna-rna-crispr", "sage_teal", "epigenome", {"mode": "peaks"}, ["CAGE", "TSS", "promoter", "cap-analysis"], "Sharp 5-prime cap-trapped clusters mapping active transcription start sites."),
            ("hi_chip_enhancer_loops", "HiChIP protein-centric chromatin loops", "dna-rna-crispr", "dusty_plum", "hic_map", {"mode": "triangle"}, ["HiChIP", "PLAC-seq", "chromatin-loops", "enhancer"], "Histone- or factor-enriched 3D chromatin loops linking enhancers to promoters."),
            ("capture_c_viewpoint_arc", "Capture-C locus viewpoint interaction arcs", "dna-rna-crispr", "slate_blue", "hic_map", {"mode": "triangle"}, ["Capture-C", "4C", "viewpoint", "chromatin"], "Targeted 3D interaction profile radiating from a single promoter viewpoint."),
            ("pore_c_multiway_concatemer", "Multi-way chromatin concatemer long read", "dna-rna-crispr", "terracotta", "waveguide_pore", {"mode": "pore"}, ["Pore-C", "multi-way", "3D-genome", "long-read"], "Single ultra-long read capturing multi-way simultaneous chromatin contacts."),
            ("telomere_to_telomere_assembly", "Gapless telomere-to-telomere contig", "dna-rna-crispr", "sage_teal", "hic_map", {"mode": "optical"}, ["T2T", "assembly", "centromere", "telomere"], "Continuous gapless chromosome assembly spanning repetitive centromeric arrays."),
            ("haplotype_phased_diploid", "Haplotype-phased maternal-paternal contigs", "dna-rna-crispr", "dusty_plum", "hic_map", {"mode": "optical"}, ["phasing", "haplotype", "diploid", "long-read"], "Long-read phasing separating maternal and paternal homologous chromosomes."),
            ("structural_variant_inversion", "Long-read structural variant resolution", "dna-rna-crispr", "terracotta", "hic_map", {"mode": "optical"}, ["SV", "inversion", "long-read", "rearrangement"], "Direct spanning reads resolving balanced chromosomal inversions and deletions."),
            ("amplicon_panel_targeted", "Targeted multiplex PCR amplicon sequencing", "labware-assays", "lab_graphite", "flowcell", {"lanes": 3, "seed": 237}, ["amplicon", "targeted", "PCR", "panel"], "High-depth targeted amplicon sequencing panel for hotspot variant detection."),
            ("metagenomic_shotgun_reads", "Shotgun metagenomic microbial sequencing", "viruses-microbes", "sage_teal", "flowcell", {"lanes": 2, "seed": 238}, ["metagenomics", "shotgun", "microbiome", "sequencing"], "Culture-free shotgun sequencing profiling diverse microbial community genomes."),
            ("16s_rrna_amplicon_bar", "16S rRNA taxonomic amplicon profiling", "viruses-microbes", "muted_ochre", "epigenome", {"mode": "nucleosome"}, ["16S", "rRNA", "microbiome", "amplicon"], "Hypervariable rRNA amplicon peaks profiling bacterial community composition."),
            ("viral_hybrid_capture_seq", "Viral metagenomic hybrid-capture sequencing", "viruses-microbes", "terracotta", "flowcell", {"lanes": 2, "seed": 240}, ["viromics", "capture", "sequencing", "pathogen"], "Broad-spectrum probe capture enriching low-abundance viral genomes."),
            ("crispr_amplicon_indel_seq", "CRISPR editing amplicon indel profile", "dna-rna-crispr", "slate_blue", "epigenome", {"mode": "nucleosome"}, ["CRISPR", "indel", "editing-efficiency", "amplicon"], "Deep amplicon sequencing quantifying NHEJ indel and HDR repair outcomes."),
            ("poly_a_tail_length_pore", "Direct RNA poly-A tail length readout", "dna-rna-crispr", "dusty_plum", "waveguide_pore", {"mode": "pore"}, ["poly-A", "tail-length", "direct-RNA", "pore"], "Ionic current dwell time measuring native mRNA poly-A tail length."),
            ("native_5mc_modification_call", "Direct long-read 5mC base-modification call", "dna-rna-crispr", "sage_teal", "waveguide_pore", {"mode": "zmw"}, ["5mC", "epigenetics", "polymerase-kinetics", "long-read"], "Real-time kinetic pulse variation calling native 5-methylcytosine bases."),
            ("single_molecule_fiber_seq", "Single-molecule chromatin fiber-seq read", "dna-rna-crispr", "muted_ochre", "waveguide_pore", {"mode": "zmw"}, ["Fiber-seq", "chromatin", "long-read", "nucleosome"], "Methyltransferase stenciling of nucleosome footprints along single DNA fibers."),
            ("dna_nanoball_patterned_array", "DNA nanoball patterned sequencing array", "labware-assays", "slate_blue", "flowcell", {"lanes": 3, "seed": 245}, ["DNB", "nanoball", "patterned", "sequencing"], "Rolling-circle DNA nanoballs loaded into an ordered patterned sequencing array."),
            ("semiconductor_ion_well", "Semiconductor pH-sensing sequencing well", "labware-assays", "lab_graphite", "waveguide_pore", {"mode": "zmw"}, ["semiconductor", "pH-sensing", "proton", "sequencing"], "Micro-well sensor detecting hydrogen ions released during nucleotide incorporation."),
            ("total_rna_ribo_depleted", "Ribosomal-depleted total RNA sequencing", "dna-rna-crispr", "terracotta", "epigenome", {"mode": "peaks"}, ["total-RNA", "lncRNA", "circRNA", "RNA-seq"], "Whole-transcriptome coverage capturing coding mRNAs and non-coding RNAs."),
            ("small_rna_mirna_profile", "Small RNA and microRNA size profile", "dna-rna-crispr", "dusty_plum", "epigenome", {"mode": "nucleosome"}, ["miRNA", "small-RNA", "piRNA", "sequencing"], "Short 22-nucleotide peak profiling microRNA and piRNA expression."),
            ("circular_rna_backsplicing", "Circular RNA backsplicing junction", "dna-rna-crispr", "sage_teal", "in_situ_probe", {"mode": "padlock", "tags": 4, "seed": 249}, ["circRNA", "backsplicing", "RNA-seq", "junction"], "Closed circular RNA isoform identified by divergent back-splice junction reads."),
            ("spatial_long_read_isoform", "Long-read spatial isoform barcoding", "dna-rna-crispr", "muted_ochre", "flowcell", {"lanes": 2, "seed": 250}, ["spatial", "long-read", "isoform", "barcoding"], "Combining spatial tissue barcodes with full-length long-read isoform sequencing."),
        ],
    ),
    # ==================== BATCH 82: DIM REDUCTION & EMBEDDINGS ====================
    (
        "eb82_dim_reduction_embeddings",
        "Dimensionality Reduction & Embeddings",
        [
            ("umap_cell_clusters", "UMAP 2D cell-type embedding clusters", "cells-immune", "slate_blue", "embedding", {"mode": "clusters", "seed": 251}, ["UMAP", "embedding", "clusters", "single-cell"], "Uniform manifold approximation separating distinct single-cell transcriptional clusters."),
            ("tsne_island_embedding", "t-SNE local neighborhood islands", "cells-immune", "sage_teal", "embedding", {"mode": "clusters", "seed": 252}, ["t-SNE", "islands", "embedding", "clusters"], "Non-linear t-SNE projection emphasizing tight local cell-state islands."),
            ("pca_scree_elbow_plot", "PCA variance explained scree elbow plot", "labware-assays", "slate_blue", "pca_align", {"mode": "scree"}, ["PCA", "scree", "elbow", "variance"], "Ordered principal component eigenvalues showing variance-explained elbow cutoff."),
            ("pca_biplot_loadings", "PCA biplot with gene loading vectors", "signaling-arrows", "terracotta", "pca_align", {"mode": "biplot"}, ["PCA", "biplot", "loadings", "vectors"], "Principal component biplot displaying directional feature loading arrows."),
            ("diffusion_map_manifold", "Diffusion map continuous cell manifold", "signaling-arrows", "dusty_plum", "embedding", {"mode": "manifold", "seed": 255}, ["diffusion-map", "manifold", "differentiation", "continuous"], "Smooth low-dimensional diffusion component manifold tracing continuous cell states."),
            ("pseudotime_branching_tree", "Pseudotime branching differentiation tree", "signaling-arrows", "sage_teal", "trajectory", {"mode": "pseudotime"}, ["pseudotime", "trajectory", "bifurcation", "differentiation"], "Principal trajectory graph branching from progenitor root into two terminal fates."),
            ("rna_velocity_vector_field", "RNA velocity spliced-unspliced vector field", "signaling-arrows", "terracotta", "trajectory", {"mode": "velocity"}, ["RNA-velocity", "vector-field", "streamlines", "dynamics"], "Directed streamline arrows predicting future transcriptional cell states."),
            ("optimal_transport_coupling", "Optimal transport temporal cell coupling", "signaling-arrows", "dusty_plum", "trajectory", {"mode": "ot"}, ["optimal-transport", "Wasserstein", "coupling", "time-series"], "Minimum-cost transport coupling matching cell distributions across time points."),
            ("latent_manifold_ribbon", "Variational latent space cell manifold", "cells-immune", "slate_blue", "embedding", {"mode": "manifold", "seed": 259}, ["latent-space", "manifold", "VAE", "embedding"], "Continuous curved manifold learned in a deep generative latent space."),
            ("batch_integration_bridge", "Multi-batch anchor integration alignment", "signaling-arrows", "sage_teal", "embedding", {"mode": "bridge", "seed": 260}, ["batch-correction", "integration", "anchors", "alignment"], "Mutual nearest-neighbor anchors aligning two batch-shifted single-cell manifolds."),
            ("cross_modal_bridge_align", "Cross-modal RNA-ATAC bridge integration", "signaling-arrows", "dusty_plum", "embedding", {"mode": "bridge", "seed": 261}, ["cross-modal", "bridge", "multiome", "integration"], "Shared multiome bridge aligning unpaired scRNA-seq and scATAC-seq embeddings."),
            ("cell_type_label_transfer", "Reference-to-query cell annotation transfer", "cells-immune", "terracotta", "embedding", {"mode": "bridge", "seed": 262}, ["label-transfer", "reference-mapping", "annotation", "atlas"], "Projecting query cells onto a curated reference atlas for automated annotation."),
            ("phate_branching_embedding", "PHATE global-local trajectory embedding", "signaling-arrows", "muted_ochre", "trajectory", {"mode": "pseudotime"}, ["PHATE", "embedding", "trajectory", "progression"], "Potential-of-heat-diffusion embedding preserving both local clusters and global branches."),
            ("force_directed_layout", "Force-directed kNN cell-state graph", "signaling-arrows", "slate_blue", "embedding", {"mode": "clusters", "seed": 264}, ["force-directed", "FA2", "kNN", "layout"], "Force-directed spring layout of a single-cell k-nearest-neighbor graph."),
            ("leiden_community_clusters", "Leiden modularity cluster partitioning", "cells-immune", "sage_teal", "embedding", {"mode": "clusters", "seed": 265}, ["Leiden", "clustering", "modularity", "communities"], "Graph-based Leiden community detection partitioning cells into discrete states."),
            ("subclustering_refinement", "Hierarchical cell-state subclustering", "cells-immune", "dusty_plum", "embedding", {"mode": "clusters", "seed": 266}, ["subclustering", "fine-grained", "states", "single-cell"], "High-resolution subclustering resolving rare transitional phenotypes."),
            ("gene_module_score_map", "Signature module score on embedding", "cells-immune", "terracotta", "embedding", {"mode": "clusters", "seed": 267}, ["module-score", "signature", "pathway", "UMAP"], "Continuous pathway signature score overlaid onto 2D cell embedding."),
            ("milo_differential_abundance", "Neighborhood differential abundance graph", "signaling-arrows", "terracotta", "trajectory", {"mode": "ot"}, ["differential-abundance", "neighborhoods", "Milo", "case-control"], "Overlapping cell neighborhoods testing compositional shifts between conditions."),
            ("fate_probability_absorption", "Markov fate probability absorption map", "signaling-arrows", "muted_ochre", "trajectory", {"mode": "pseudotime"}, ["Markov", "fate-probability", "CellRank", "terminal-states"], "Markov chain transition probabilities assigning progenitor cells to terminal fates."),
            ("splicing_phase_portrait", "Unspliced-versus-spliced phase portrait", "signaling-arrows", "slate_blue", "embedding", {"mode": "manifold", "seed": 270}, ["phase-portrait", "RNA-velocity", "induction", "repression"], "Steady-state diagonal separating transcriptional induction and repression arcs."),
            ("multivelo_chromatin_velocity", "Chromatin-to-RNA multi-omic velocity", "signaling-arrows", "dusty_plum", "trajectory", {"mode": "velocity"}, ["MultiVelo", "chromatin-velocity", "multiome", "dynamics"], "Joint chromatin accessibility and mRNA splicing velocity vector field."),
            ("gromov_wasserstein_align", "Gromov-Wasserstein cross-species alignment", "signaling-arrows", "sage_teal", "trajectory", {"mode": "ot"}, ["Gromov-Wasserstein", "optimal-transport", "cross-species", "alignment"], "Metric-space optimal transport aligning homologous cell types across species."),
            ("harmony_centroid_correction", "Iterative soft-cluster batch harmonization", "signaling-arrows", "slate_blue", "embedding", {"mode": "bridge", "seed": 273}, ["harmonization", "batch-correction", "centroids", "PCA"], "Iterative linear centroid alignment mixing donor batches in PCA space."),
            ("nmf_expression_programs", "Non-negative matrix factorization programs", "labware-assays", "muted_ochre", "pca_align", {"mode": "scree"}, ["NMF", "cNMF", "gene-programs", "factors"], "Additive non-negative gene expression programs decomposing cell-state variation."),
            ("mofa_multiomic_factors", "Multi-omics latent factor decomposition", "labware-assays", "dusty_plum", "pca_align", {"mode": "biplot"}, ["MOFA", "multi-omics", "factor-analysis", "latent"], "Shared and modality-specific latent factors spanning RNA, ATAC, and protein."),
            ("cca_canonical_alignment", "Canonical correlation subspace alignment", "signaling-arrows", "sage_teal", "pca_align", {"mode": "biplot"}, ["CCA", "canonical-correlation", "alignment", "subspace"], "Maximally correlated linear projections aligning paired omics datasets."),
            ("spectral_clustering_eigenvectors", "Laplacian spectral embedding eigenvectors", "labware-assays", "lab_graphite", "pca_align", {"mode": "scree"}, ["spectral", "Laplacian", "eigenvectors", "manifold"], "Graph Laplacian eigenspectrum revealing connected manifold components."),
            ("isomap_geodesic_manifold", "Isomap geodesic distance preservation", "signaling-arrows", "slate_blue", "embedding", {"mode": "manifold", "seed": 278}, ["Isomap", "geodesic", "manifold", "non-linear"], "Geodesic shortest-path distances unfolding a curved biological manifold."),
            ("metacell_aggregation_nodes", "Metacell fine-grained aggregation graph", "cells-immune", "sage_teal", "embedding", {"mode": "clusters", "seed": 279}, ["metacell", "aggregation", "denoising", "single-cell"], "Partitioning noisy single cells into homogeneous, denoised metacell nodes."),
            ("sketch_subsampling_leverage", "Geometric sketching rare-cell subsampling", "cells-immune", "muted_ochre", "embedding", {"mode": "clusters", "seed": 280}, ["sketching", "subsampling", "rare-cells", "atlas"], "Density-balanced geometric sketching preserving rare subpopulations in large atlases."),
            ("hyperbolic_poincare_tree", "Hyperbolic Poincare disk lineage embedding", "signaling-arrows", "dusty_plum", "pca_align", {"mode": "biplot"}, ["hyperbolic", "Poincare", "hierarchy", "lineage"], "Negatively curved disk geometry embedding deep hierarchical cell lineages."),
            ("perturbation_shift_vectors", "Perturbation latent-space shift vectors", "signaling-arrows", "terracotta", "trajectory", {"mode": "velocity"}, ["perturbation", "shift-vector", "latent", "counterfactual"], "Directional displacement vectors comparing perturbed versus control cell states."),
            ("counterfactual_transport_map", "Counterfactual perturbation transport map", "signaling-arrows", "slate_blue", "trajectory", {"mode": "ot"}, ["counterfactual", "optimal-transport", "drug-response", "prediction"], "Transport map predicting unseen drug-response states from baseline cells."),
            ("spatial_embedding_domain_map", "Spatially aware graph-autoencoder embedding", "cells-immune", "sage_teal", "embedding", {"mode": "clusters", "seed": 284}, ["spatial-embedding", "GNN", "domains", "clustering"], "Joint expression-and-coordinate embedding delineating coherent tissue domains."),
            ("cell_cycle_regression_loop", "Circular cell-cycle manifold projection", "cells-immune", "muted_ochre", "embedding", {"mode": "manifold", "seed": 285}, ["cell-cycle", "periodic", "manifold", "regression"], "Periodic circular trajectory capturing G1-S-G2-M cell cycle progression."),
            ("trajectory_gene_dynamics", "Pseudotime gene expression wave cascade", "signaling-arrows", "dusty_plum", "trajectory", {"mode": "pseudotime"}, ["pseudotime", "cascade", "gene-dynamics", "waves"], "Sequential waves of transcription factor activation along developmental pseudotime."),
            ("trajectory_alignment_dtw", "Dynamic time warping trajectory alignment", "signaling-arrows", "slate_blue", "embedding", {"mode": "bridge", "seed": 287}, ["DTW", "trajectory-alignment", "comparison", "pseudotime"], "Non-linear alignment comparing developmental trajectories across conditions."),
            ("velocity_confidence_coherence", "RNA velocity local coherence vectors", "signaling-arrows", "lab_graphite", "trajectory", {"mode": "velocity"}, ["velocity", "coherence", "confidence", "QC"], "Evaluating local directional agreement across neighboring velocity vectors."),
            ("density_contour_embedding", "2D kernel density embedding contours", "cells-immune", "sage_teal", "embedding", {"mode": "clusters", "seed": 289}, ["density", "KDE", "contours", "embedding"], "Iso-density contours highlighting population shifts in low-dimensional embeddings."),
            ("atlas_query_uncertainty", "Query projection uncertainty halo", "cells-immune", "terracotta", "embedding", {"mode": "bridge", "seed": 290}, ["uncertainty", "novel-state", "query-mapping", "atlas"], "Flagging novel disease cell states with high reference-mapping uncertainty."),
            ("svd_low_rank_denoising", "Truncated SVD low-rank expression denoising", "labware-assays", "lab_graphite", "pca_align", {"mode": "scree"}, ["SVD", "denoising", "low-rank", "imputation"], "Low-rank singular value decomposition filtering technical dropout noise."),
            ("magic_markov_imputation", "Markov diffusion expression imputation", "signaling-arrows", "slate_blue", "trajectory", {"mode": "velocity"}, ["imputation", "diffusion", "denoising", "gene-gene"], "Data diffusion along the cell-affinity graph restoring gene-gene relationships."),
            ("wnn_multimodal_neighbors", "Weighted nearest-neighbor multimodal graph", "signaling-arrows", "dusty_plum", "embedding", {"mode": "bridge", "seed": 293}, ["WNN", "multimodal", "neighbors", "weighting"], "Cell-specific modality weights combining RNA and surface-protein neighborhoods."),
            ("tcr_transcriptome_coembed", "Joint TCR-sequence and transcriptome space", "cells-immune", "terracotta", "embedding", {"mode": "bridge", "seed": 294}, ["TCR", "co-embedding", "multimodal", "clonotype"], "Shared latent representation integrating T-cell receptor sequence and gene expression."),
            ("developmental_waddington_ridge", "Epigenetic landscape bifurcation potential", "signaling-arrows", "sage_teal", "trajectory", {"mode": "pseudotime"}, ["Waddington", "landscape", "bifurcation", "potential"], "Bifurcating developmental valley separating alternative lineage fates."),
            ("entropy_stemness_gradient", "Signaling entropy differentiation gradient", "cells-immune", "muted_ochre", "embedding", {"mode": "manifold", "seed": 296}, ["entropy", "stemness", "potency", "gradient"], "Decreasing transcriptional entropy from pluripotent progenitors to mature cells."),
            ("procrustes_manifold_rotation", "Procrustes orthogonal manifold alignment", "signaling-arrows", "lab_graphite", "pca_align", {"mode": "biplot"}, ["Procrustes", "rotation", "alignment", "embedding"], "Rigid rotation and scaling minimizing disparity between two embeddings."),
            ("silhouette_cluster_qc", "Silhouette cluster separation index", "labware-assays", "slate_blue", "pca_align", {"mode": "scree"}, ["silhouette", "clustering", "QC", "benchmark"], "Cluster cohesion versus separation width assessing embedding quality."),
            ("kbet_batch_mixing_metric", "Local neighborhood batch-mixing metric", "labware-assays", "sage_teal", "embedding", {"mode": "clusters", "seed": 299}, ["batch-mixing", "LISI", "benchmark", "integration"], "Local inverse Simpson index quantifying batch mixing within neighborhoods."),
            ("consensus_atlas_embedding", "Integrated multi-study cell atlas", "cells-immune", "slate_blue", "embedding", {"mode": "clusters", "seed": 300}, ["cell-atlas", "consensus", "multi-study", "reference"], "Harmonized multi-study reference embedding unifying dozens of cohorts."),
        ],
    ),
    # ==================== BATCH 83: STATISTICAL GENOMICS PLOTS ====================
    (
        "eb83_statistical_genomics_plots",
        "Statistical Genomics & Data Plots",
        [
            ("volcano_differential_plot", "Differential expression volcano plot", "labware-assays", "terracotta", "volcano_manh", {"mode": "volcano", "seed": 301}, ["volcano", "DEG", "log2FC", "p-value"], "Scatter of log2 fold-change versus negative log10 p-value with significance cutoffs."),
            ("volcano_labeled_hits", "Volcano plot with asymmetric up-regulation", "labware-assays", "slate_blue", "volcano_manh", {"mode": "volcano", "seed": 302}, ["volcano", "upregulated", "significance", "omics"], "Volcano plot highlighting strongly enriched positive and negative hits."),
            ("ma_mean_difference_plot", "MA log-ratio versus mean-expression plot", "labware-assays", "sage_teal", "volcano_manh", {"mode": "ma", "seed": 303}, ["MA-plot", "logFC", "mean-expression", "RNA-seq"], "Bland-Altman style MA plot displaying log fold-change against average abundance."),
            ("bland_altman_agreement", "Bland-Altman assay agreement plot", "clinical-medical", "lab_graphite", "volcano_manh", {"mode": "ma", "seed": 304}, ["Bland-Altman", "agreement", "bias", "limits"], "Difference-versus-mean plot with dashed 95% limits of agreement."),
            ("manhattan_gwas_plot", "GWAS Manhattan chromosome peak plot", "dna-rna-crispr", "slate_blue", "volcano_manh", {"mode": "manhattan", "seed": 305}, ["Manhattan", "GWAS", "loci", "significance"], "Alternating chromosome bands with genome-wide significant association towers."),
            ("miami_mirrored_manhattan", "Mirrored GWAS association plot", "dna-rna-crispr", "dusty_plum", "volcano_manh", {"mode": "manhattan", "seed": 306}, ["Miami-plot", "GWAS", "comparison", "loci"], "Multi-chromosome association peaks comparing genetic risk architecture."),
            ("qq_genomic_inflation", "GWAS quantile-quantile inflation plot", "dna-rna-crispr", "terracotta", "volcano_manh", {"mode": "qq", "seed": 307}, ["QQ-plot", "p-value", "inflation", "GWAS"], "Observed versus expected negative log10 p-values departing at true-positive tail."),
            ("qq_calibrated_null", "Well-calibrated null QQ plot", "labware-assays", "sage_teal", "volcano_manh", {"mode": "qq", "seed": 308}, ["QQ-plot", "calibration", "null", "statistics"], "Quantile-quantile diagnostic closely tracking the expected null diagonal."),
            ("violin_expression_plot", "Multi-group violin distribution plot", "labware-assays", "slate_blue", "dist_plot", {"mode": "violin", "seed": 309}, ["violin-plot", "distribution", "expression", "single-cell"], "Mirrored kernel density violins with embedded interquartile boxplots."),
            ("split_violin_comparison", "Case-control grouped violin plot", "labware-assays", "terracotta", "dist_plot", {"mode": "violin", "seed": 310}, ["violin-plot", "case-control", "comparison", "distribution"], "Three-arm violin distributions comparing gene expression across conditions."),
            ("raincloud_distribution", "Raincloud half-violin and jitter plot", "labware-assays", "sage_teal", "dist_plot", {"mode": "raincloud", "seed": 311}, ["raincloud", "half-violin", "boxplot", "jitter"], "Combined density cloud, summary boxplot, and raw individual data points."),
            ("ridge_joy_density_plot", "Stacked ridge-line density joy plot", "labware-assays", "dusty_plum", "dist_plot", {"mode": "ridge", "seed": 312}, ["ridge-plot", "joy-plot", "density", "distributions"], "Vertically stacked overlapping density curves comparing group distributions."),
            ("dot_plot_marker_matrix", "Single-cell marker gene dot-plot matrix", "cells-immune", "slate_blue", "dist_plot", {"mode": "dotplot", "seed": 313}, ["dot-plot", "markers", "percent-expressed", "single-cell"], "Matrix encoding fraction of expressing cells by radius and mean level by shade."),
            ("ligand_receptor_dotplot", "Cell-cell interaction dot-plot matrix", "signaling-arrows", "terracotta", "dist_plot", {"mode": "dotplot", "seed": 314}, ["dot-plot", "ligand-receptor", "interactions", "matrix"], "Bubble matrix ranking significant ligand-receptor pairs across cell pairs."),
            ("clustered_heatmap_dendro", "Hierarchically clustered expression heatmap", "labware-assays", "dusty_plum", "heatmap_circos", {"mode": "heatmap", "seed": 315}, ["heatmap", "clustering", "dendrogram", "expression"], "Matrix heatmap ordered by hierarchical column dendrogram."),
            ("correlation_matrix_heatmap", "Pairwise correlation matrix heatmap", "labware-assays", "slate_blue", "heatmap_circos", {"mode": "heatmap", "seed": 316}, ["correlation", "heatmap", "matrix", "clustered"], "Clustered symmetric correlation blocks across samples or gene modules."),
            ("circos_chord_diagram", "Circos circular genomic chord diagram", "dna-rna-crispr", "terracotta", "heatmap_circos", {"mode": "circos", "seed": 317}, ["Circos", "chord", "translocation", "genomics"], "Circular chromosome ideogram ring linked by internal translocation chord arcs."),
            ("cell_communication_chord", "Cell-cell signaling Circos chord plot", "signaling-arrows", "sage_teal", "heatmap_circos", {"mode": "circos", "seed": 318}, ["chord-diagram", "signaling", "interactions", "Circos"], "Circular ribbon diagram quantifying directional communication between cell types."),
            ("upset_intersection_plot", "UpSet multi-set intersection plot", "labware-assays", "slate_blue", "heatmap_circos", {"mode": "upset", "seed": 319}, ["UpSet", "intersections", "sets", "overlap"], "Matrix of connected set-membership dots paired with intersection size bars."),
            ("venn_three_set_overlap", "Three-set Venn overlap diagram", "labware-assays", "sage_teal", "heatmap_circos", {"mode": "venn", "seed": 320}, ["Venn", "overlap", "sets", "comparison"], "Three overlapping circles illustrating shared and unique gene sets."),
            ("sankey_alluvial_flow", "Sankey alluvial cluster flow diagram", "signaling-arrows", "dusty_plum", "heatmap_circos", {"mode": "sankey", "seed": 321}, ["Sankey", "alluvial", "flow", "transitions"], "Proportional flow ribbons tracking cluster reassignments across annotations."),
            ("roc_auc_classifier_curve", "ROC curve with shaded AUC region", "clinical-medical", "slate_blue", "roc_cal", {"mode": "roc"}, ["ROC", "AUC", "sensitivity", "specificity"], "Receiver operating characteristic curve comparing classifier against random diagonal."),
            ("precision_recall_curve", "Precision-Recall imbalanced class curve", "clinical-medical", "terracotta", "roc_cal", {"mode": "pr"}, ["PR-curve", "AUPRC", "precision", "recall"], "Precision-recall curve with baseline prevalence line for rare-event classification."),
            ("calibration_reliability_plot", "Model probability calibration curve", "clinical-medical", "sage_teal", "roc_cal", {"mode": "calibration"}, ["calibration", "reliability", "Brier", "clinical"], "Predicted versus observed event frequency verifying well-calibrated risk scores."),
            ("meta_analysis_forest_plot", "Meta-analysis effect-size forest plot", "clinical-medical", "dusty_plum", "roc_cal", {"mode": "forest"}, ["forest-plot", "meta-analysis", "odds-ratio", "CI"], "Horizontal confidence intervals per cohort with pooled diamond effect estimate."),
            ("eqtl_box_violin_locus", "eQTL genotype-expression violin plot", "dna-rna-crispr", "muted_ochre", "dist_plot", {"mode": "violin", "seed": 326}, ["eQTL", "genotype", "expression", "violin"], "Allele-dosage dependent gene expression across reference, het, and alt genotypes."),
            ("phewas_association_plot", "Phenome-wide PheWAS association plot", "clinical-medical", "terracotta", "volcano_manh", {"mode": "manhattan", "seed": 327}, ["PheWAS", "phenome", "associations", "clinical"], "Association peaks scanning a genetic variant across clinical phenotype categories."),
            ("colocalization_locus_plot", "GWAS-eQTL locus colocalization scatter", "dna-rna-crispr", "sage_teal", "volcano_manh", {"mode": "qq", "seed": 328}, ["colocalization", "GWAS", "eQTL", "fine-mapping"], "Joint locus association evidence confirming shared causal genetic signal."),
            ("polygenic_risk_ridge", "Polygenic risk score decile ridge plot", "clinical-medical", "slate_blue", "dist_plot", {"mode": "ridge", "seed": 329}, ["PRS", "risk-score", "ridge", "stratification"], "Shifted liability distributions across polygenic risk score strata."),
            ("cnv_segmentation_track", "Copy-number log2-ratio segmentation plot", "dna-rna-crispr", "terracotta", "volcano_manh", {"mode": "ma", "seed": 330}, ["CNV", "amplification", "deletion", "log2-ratio"], "Segmented chromosomal gain and loss bands around diploid baseline."),
            ("oncoprint_mutation_matrix", "Somatic alteration OncoPrint matrix", "clinical-medical", "dusty_plum", "heatmap_circos", {"mode": "heatmap", "seed": 331}, ["OncoPrint", "mutations", "cohort", "cancer"], "Sample-by-gene matrix summarizing recurrent somatic mutations and copy alterations."),
            ("mutational_signature_bars", "Trinucleotide mutational signature spectrum", "dna-rna-crispr", "muted_ochre", "chrom_spec", {"mode": "spectrum", "peaks": 12, "seed": 332}, ["mutational-signature", "SBS", "trinucleotide", "cancer"], "96-context substitution spectrum revealing underlying DNA damage signatures."),
            ("clonal_fishplot_evolution", "Clonal evolution stacked alluvial plot", "cells-immune", "terracotta", "heatmap_circos", {"mode": "sankey", "seed": 333}, ["fishplot", "clonal-evolution", "tumor", "subclones"], "Longitudinal subclonal expansion and replacement across treatment intervals."),
            ("survival_hazard_forest", "Multivariable Cox hazard-ratio forest", "clinical-medical", "slate_blue", "roc_cal", {"mode": "forest"}, ["Cox", "hazard-ratio", "survival", "forest"], "Adjusted hazard ratios and 95% confidence intervals across clinical covariates."),
            ("decision_curve_net_benefit", "Clinical decision curve net-benefit plot", "clinical-medical", "sage_teal", "roc_cal", {"mode": "roc"}, ["decision-curve", "net-benefit", "clinical-utility", "model"], "Evaluating clinical net benefit across risk probability thresholds."),
            ("power_sample_size_curve", "Statistical power versus sample-size curve", "labware-assays", "muted_ochre", "roc_cal", {"mode": "pr"}, ["power-analysis", "sample-size", "study-design", "statistics"], "Power saturation curve guiding cohort sizing for genomics studies."),
            ("fdr_pvalue_histogram", "P-value histogram for FDR diagnostics", "labware-assays", "lab_graphite", "pca_align", {"mode": "scree"}, ["FDR", "p-value", "histogram", "multiple-testing"], "Anti-conservative p-value distribution with uniform null floor and signal spike."),
            ("mean_variance_trend", "RNA-seq mean-variance dispersion trend", "labware-assays", "slate_blue", "roc_cal", {"mode": "calibration"}, ["dispersion", "mean-variance", "negative-binomial", "RNA-seq"], "Fitted gene-wise dispersion trend for empirical Bayes variance shrinkage."),
            ("pca_sample_outlier_qc", "Sample-level outlier detection plot", "labware-assays", "terracotta", "volcano_manh", {"mode": "volcano", "seed": 339}, ["outlier", "QC", "sample-swap", "diagnostics"], "Identifying technical outlier samples deviating from cohort distribution."),
            ("batch_effect_rle_plot", "Relative log-expression normalization plot", "labware-assays", "sage_teal", "dist_plot", {"mode": "raincloud", "seed": 340}, ["RLE", "normalization", "batch-effect", "QC"], "Centered relative log-expression distribution verifying cross-sample normalization."),
            ("confusion_matrix_classifier", "Multi-class classifier confusion matrix", "labware-assays", "dusty_plum", "cyto_gating", {"mode": "compensation"}, ["confusion-matrix", "classification", "accuracy", "ML"], "Normalized confusion matrix highlighting diagonal recall and off-diagonal errors."),
            ("shap_feature_importance", "SHAP feature attribution dot summary", "labware-assays", "terracotta", "dist_plot", {"mode": "dotplot", "seed": 342}, ["SHAP", "explainability", "feature-importance", "ML"], "Ranked feature impact dots illustrating positive and negative model contributions."),
            ("partial_dependence_curve", "Partial dependence covariate effect plot", "labware-assays", "slate_blue", "protein_ms", {"mode": "hdx"}, ["partial-dependence", "PDP", "marginal-effect", "ML"], "Marginal predicted response curve across a continuous biological predictor."),
            ("bootstrap_ci_raincloud", "Bootstrap confidence interval distribution", "labware-assays", "muted_ochre", "dist_plot", {"mode": "raincloud", "seed": 344}, ["bootstrap", "resampling", "confidence-interval", "statistics"], "Empirical resampling distribution with median and 95% interval summary."),
            ("bayesian_posterior_ridge", "Bayesian posterior credible-interval ridges", "labware-assays", "dusty_plum", "dist_plot", {"mode": "ridge", "seed": 345}, ["Bayesian", "posterior", "credible-interval", "MCMC"], "Stacked posterior parameter densities inferred via hierarchical Bayesian modeling."),
            ("multivariate_venn_upset", "Cross-cohort DEG intersection UpSet plot", "labware-assays", "sage_teal", "heatmap_circos", {"mode": "upset", "seed": 346}, ["UpSet", "DEG", "cross-cohort", "replication"], "Quantifying replicated and cohort-specific differential expression hits."),
            ("splicing_psi_violin", "Alternative splicing PSI violin plot", "dna-rna-crispr", "slate_blue", "dist_plot", {"mode": "violin", "seed": 347}, ["splicing", "PSI", "exon-inclusion", "RNA-seq"], "Percent-spliced-in exon inclusion distributions across tissue groups."),
            ("isoform_switch_sankey", "Transcript isoform switch alluvial flow", "dna-rna-crispr", "terracotta", "heatmap_circos", {"mode": "sankey", "seed": 348}, ["isoform-switch", "splicing", "alluvial", "transcript"], "Proportional shift from canonical to alternative transcript isoforms."),
            ("proteogenomic_concordance", "RNA-protein concordance scatter plot", "proteins-molecules", "muted_ochre", "roc_cal", {"mode": "calibration"}, ["proteogenomics", "concordance", "mRNA", "protein"], "Correlation between transcript abundance and matched protein expression."),
            ("spatial_domain_enrichment_dot", "Spatial niche enrichment dot-plot", "cells-immune", "dusty_plum", "dist_plot", {"mode": "dotplot", "seed": 350}, ["spatial", "enrichment", "niche", "dot-plot"], "Dot-plot matrix mapping enriched pathways and cell types across spatial niches."),
        ],
    ),
    # ==================== BATCH 84: NETWORK & SYSTEMS BIOLOGY ====================
    (
        "eb84_network_systems_biology",
        "Network & Systems Biology",
        [
            ("gene_regulatory_network", "Directed gene regulatory network (GRN)", "signaling-arrows", "slate_blue", "net_graph", {"mode": "grn"}, ["GRN", "transcription-factor", "regulation", "network"], "Directed transcription factor network with activation arrows and blunt repression bars."),
            ("transcriptional_cascade_grn", "Hierarchical TF regulatory cascade", "signaling-arrows", "dusty_plum", "net_graph", {"mode": "grn"}, ["TF", "cascade", "GRN", "epigenetics"], "Master regulator controlling downstream target genes via positive and negative edges."),
            ("ppi_scale_free_hub", "Protein-protein interaction scale-free hub", "proteins-molecules", "sage_teal", "net_graph", {"mode": "hub"}, ["PPI", "hub", "interactome", "scale-free"], "High-degree central hub protein connected to peripheral interaction partners."),
            ("disease_module_interactome", "Disease-associated PPI network module", "proteins-molecules", "terracotta", "net_graph", {"mode": "hub"}, ["disease-module", "PPI", "interactome", "systems"], "Localized interactome subnetwork enriched for disease-risk proteins."),
            ("bipartite_drug_target_graph", "Bipartite drug-target interaction graph", "proteins-molecules", "muted_ochre", "net_graph", {"mode": "bipartite"}, ["bipartite", "drug-target", "polypharmacology", "network"], "Two-layer graph linking small-molecule compounds to protein targets."),
            ("bipartite_tf_enhancer_graph", "Bipartite TF-to-enhancer binding graph", "dna-rna-crispr", "slate_blue", "net_graph", {"mode": "bipartite"}, ["bipartite", "enhancer", "TF", "cis-regulatory"], "Bipartite network mapping transcription factors to cis-regulatory enhancers."),
            ("bayesian_causal_dag", "Bayesian directed acyclic causal graph", "signaling-arrows", "dusty_plum", "net_graph", {"mode": "causal"}, ["Bayesian", "DAG", "causal-inference", "network"], "Directed acyclic graph encoding conditional dependencies and causal pathways."),
            ("mendelian_randomization_dag", "Instrumental variable causal DAG", "clinical-medical", "sage_teal", "net_graph", {"mode": "causal"}, ["Mendelian-randomization", "causal", "DAG", "genetics"], "Genetic instrument DAG separating causal exposure effects from confounding."),
            ("metabolic_flux_balance", "Metabolic flux balance analysis graph", "proteins-molecules", "sage_teal", "flux_bool", {"mode": "flux"}, ["FBA", "metabolism", "flux", "stoichiometry"], "Constraint-based stoichiometric flux distribution through a metabolic branch point."),
            ("overflow_metabolism_flux", "Rewired overflow metabolic flux map", "proteins-molecules", "terracotta", "flux_bool", {"mode": "flux"}, ["Warburg", "flux", "metabolism", "systems"], "Asymmetric carbon flux rerouting between oxidative and fermentative branches."),
            ("boolean_attractor_space", "Boolean network state-space attractor", "signaling-arrows", "slate_blue", "flux_bool", {"mode": "boolean"}, ["Boolean", "attractor", "state-space", "dynamics"], "Converging basin states transitioning into a stable cyclic Boolean attractor."),
            ("bistable_toggle_attractor", "Bistable genetic switch state space", "signaling-arrows", "dusty_plum", "flux_bool", {"mode": "boolean"}, ["bistable", "toggle-switch", "attractor", "dynamics"], "Two-state regulatory attractor landscape governing cell-fate commitment."),
            ("wgcna_coexpression_dendro", "WGCNA co-expression module dendrogram", "dna-rna-crispr", "slate_blue", "dendro_gsea", {"mode": "wgcna"}, ["WGCNA", "co-expression", "modules", "dendrogram"], "Hierarchical gene clustering tree paired with color-coded co-expression modules."),
            ("consensus_coexpression_tree", "Cross-tissue consensus module dendrogram", "dna-rna-crispr", "sage_teal", "dendro_gsea", {"mode": "wgcna"}, ["co-expression", "consensus", "modules", "WGCNA"], "Conserved gene co-expression modules preserved across multiple tissues."),
            ("gsea_enrichment_barcode", "GSEA running enrichment score and barcode", "labware-assays", "sage_teal", "dendro_gsea", {"mode": "gsea"}, ["GSEA", "enrichment", "pathway", "barcode"], "Running enrichment score peak over a ranked gene-list barcode rug."),
            ("gsea_negative_depletion", "GSEA pathway depletion enrichment curve", "labware-assays", "terracotta", "dendro_gsea", {"mode": "gsea"}, ["GSEA", "depletion", "downregulated", "pathway"], "Enrichment score profile capturing coordinated pathway suppression."),
            ("pathway_enrichment_lollipop", "Pathway over-representation lollipop chart", "labware-assays", "slate_blue", "dendro_gsea", {"mode": "lollipop"}, ["GO", "KEGG", "enrichment", "lollipop"], "Ranked functional pathways encoding gene ratio by stem length and count by dot size."),
            ("hallmark_enrichment_lollipop", "Hallmark signature enrichment lollipop", "labware-assays", "terracotta", "dendro_gsea", {"mode": "lollipop"}, ["Hallmark", "pathway", "enrichment", "lollipop"], "Top activated biological hallmark gene sets ranked by normalized enrichment score."),
            ("feedforward_loop_motif", "Coherent feed-forward signaling motif", "signaling-arrows", "muted_ochre", "net_graph", {"mode": "causal"}, ["FFL", "motif", "network", "signaling"], "Three-node feed-forward loop filtering transient upstream signaling noise."),
            ("negative_feedback_oscillator", "Negative feedback regulatory oscillator", "signaling-arrows", "terracotta", "flux_bool", {"mode": "boolean"}, ["feedback", "oscillator", "homeostasis", "motif"], "Closed negative feedback circuit sustaining rhythmic transcriptional oscillations."),
            ("synthetic_lethality_network", "Genetic synthetic-lethality interaction map", "dna-rna-crispr", "terracotta", "net_graph", {"mode": "bipartite"}, ["synthetic-lethality", "epistasis", "CRISPR", "cancer"], "Bipartite epistasis graph pairing tumor vulnerabilities with lethal drug targets."),
            ("ligand_receptor_cell_graph", "Multicellular ligand-receptor communication graph", "signaling-arrows", "sage_teal", "net_graph", {"mode": "hub"}, ["cell-cell", "communication", "network", "signaling"], "Central sender cell broadcasting paracrine signals to surrounding immune types."),
            ("regulon_activity_network", "Single-cell regulon activity network", "dna-rna-crispr", "dusty_plum", "net_graph", {"mode": "grn"}, ["regulon", "SCENIC", "TF-target", "GRN"], "Transcription factor regulon linking motif-supported enhancers to target genes."),
            ("kinase_substrate_network", "Kinase-substrate phosphorylation network", "proteins-molecules", "muted_ochre", "net_graph", {"mode": "bipartite"}, ["kinase", "phosphoproteomics", "substrate", "signaling"], "Directed bipartite map inferring active kinases from phosphosite substrates."),
            ("metabolite_enzyme_graph", "Enzyme-metabolite reaction hypergraph", "proteins-molecules", "sage_teal", "flux_bool", {"mode": "flux"}, ["enzyme", "metabolite", "pathway", "biochemistry"], "Coupled enzymatic reactions balancing cofactor and substrate stoichiometry."),
            ("microbiome_cooccurrence_net", "Microbiome species co-occurrence network", "viruses-microbes", "sage_teal", "net_graph", {"mode": "hub"}, ["microbiome", "co-occurrence", "ecology", "network"], "Ecological interaction network capturing microbial mutualism and competition."),
            ("host_pathogen_ppi_graph", "Host-pathogen protein interaction bipartite", "viruses-microbes", "terracotta", "net_graph", {"mode": "bipartite"}, ["host-pathogen", "viral", "PPI", "interactome"], "Bipartite interaction graph mapping viral proteins to targeted host complexes."),
            ("drug_repurposing_proximity", "Network-proximity drug repurposing graph", "clinical-medical", "slate_blue", "net_graph", {"mode": "hub"}, ["drug-repurposing", "network-medicine", "proximity", "targets"], "Measuring shortest-path network proximity between drug targets and disease genes."),
            ("causal_perturbation_dag", "Perturbation-inferred causal gene DAG", "signaling-arrows", "terracotta", "net_graph", {"mode": "causal"}, ["causal-discovery", "Perturb-seq", "DAG", "intervention"], "Interventional causal graph oriented using single-cell CRISPR knockouts."),
            ("ode_kinetics_compartment", "ODE compartmental signaling kinetics", "signaling-arrows", "slate_blue", "flux_bool", {"mode": "flux"}, ["ODE", "kinetics", "systems-biology", "dynamics"], "Rate-law mass-action flow between active and inactive signaling compartments."),
            ("stochastic_gillespie_burst", "Stochastic transcriptional bursting trace", "dna-rna-crispr", "dusty_plum", "epigenome", {"mode": "peaks"}, ["stochastic", "bursting", "Gillespie", "transcription"], "Discrete stochastic mRNA copy-number bursts driven by promoter switching."),
            ("flux_variability_bounds", "Flux variability feasible solution cone", "proteins-molecules", "muted_ochre", "flux_bool", {"mode": "flux"}, ["FVA", "FBA", "constraints", "metabolism"], "Bounding minimum and maximum allowable reaction fluxes at optimal growth."),
            ("epistasis_interaction_matrix", "Pairwise genetic epistasis interaction matrix", "dna-rna-crispr", "dusty_plum", "heatmap_circos", {"mode": "heatmap", "seed": 383}, ["epistasis", "genetic-interaction", "matrix", "CRISPR"], "Clustered genetic interaction scores grouping functionally coherent complexes."),
            ("pathway_crosstalk_chord", "Inter-pathway signaling crosstalk chord", "signaling-arrows", "terracotta", "heatmap_circos", {"mode": "circos", "seed": 384}, ["crosstalk", "pathways", "signaling", "chord"], "Shared effector nodes mediating crosstalk between distinct signaling pathways."),
            ("multiomic_network_fusion", "Similarity network fusion multi-omics", "signaling-arrows", "slate_blue", "net_graph", {"mode": "hub"}, ["SNF", "network-fusion", "multi-omics", "subtyping"], "Fusing patient similarity networks across transcriptomic and methylomic layers."),
            ("community_modularity_graph", "Modular biological network communities", "signaling-arrows", "sage_teal", "net_graph", {"mode": "grn"}, ["modularity", "communities", "systems", "graph"], "Densely connected functional modules linked by sparse inter-module bridges."),
            ("centrality_bottleneck_node", "Betweenness-centrality bottleneck node", "proteins-molecules", "terracotta", "net_graph", {"mode": "causal"}, ["centrality", "bottleneck", "druggability", "network"], "High-betweenness bridge protein controlling information flow across modules."),
            ("random_walk_restart_diff", "Network propagation random-walk diffusion", "signaling-arrows", "dusty_plum", "flux_bool", {"mode": "boolean"}, ["network-propagation", "RWR", "diffusion", "prioritization"], "Spreading genetic risk scores from seed genes across the interactome."),
            ("ssgsea_sample_enrichment", "Single-sample pathway enrichment lollipop", "labware-assays", "muted_ochre", "dendro_gsea", {"mode": "lollipop"}, ["ssGSEA", "GSVA", "pathway-activity", "scoring"], "Per-sample pathway activity scores comparing immune and metabolic signatures."),
            ("tf_footprint_motif_net", "ATAC-footprint transcription factor network", "dna-rna-crispr", "slate_blue", "net_graph", {"mode": "grn"}, ["footprint", "motif", "ATAC", "GRN"], "Chromatin-footprint validated TF-to-gene regulatory network."),
            ("enhancer_promoter_hub", "Super-enhancer multi-promoter contact hub", "dna-rna-crispr", "terracotta", "net_graph", {"mode": "hub"}, ["super-enhancer", "promoter", "3D-hub", "regulation"], "Central enhancer hub coordinating simultaneous transcription of multiple genes."),
            ("circadian_feedback_loop", "Circadian transcriptional-translational loop", "signaling-arrows", "muted_ochre", "flux_bool", {"mode": "boolean"}, ["circadian", "clock", "feedback", "oscillation"], "24-hour interlocked positive and negative transcriptional feedback circuit."),
            ("immune_checkpoint_circuit", "Immune checkpoint inhibitory circuit", "cells-immune", "terracotta", "net_graph", {"mode": "grn"}, ["checkpoint", "immune", "inhibition", "signaling"], "Co-stimulatory and co-inhibitory receptor circuit governing T-cell activation."),
            ("cytokine_storm_feedback", "Positive-feedback cytokine amplification", "cells-immune", "terracotta", "flux_bool", {"mode": "flux"}, ["cytokine", "positive-feedback", "inflammation", "circuit"], "Self-amplifying inflammatory feedback loop between myeloid and lymphoid cells."),
            ("autophagy_flux_balance", "Autophagic vesicle turnover flux network", "organelles", "sage_teal", "flux_bool", {"mode": "flux"}, ["autophagy", "flux", "lysosome", "turnover"], "Balanced synthesis and lysosomal degradation flux maintaining proteostasis."),
            ("wgcna_trait_module_bar", "Module eigengene clinical-trait correlation", "clinical-medical", "dusty_plum", "dendro_gsea", {"mode": "wgcna"}, ["eigengene", "WGCNA", "clinical-trait", "modules"], "Co-expression module dendrogram linked to clinical severity phenotypes."),
            ("gsea_leading_edge_subset", "GSEA leading-edge core enrichment genes", "labware-assays", "slate_blue", "dendro_gsea", {"mode": "gsea"}, ["leading-edge", "GSEA", "core-genes", "enrichment"], "Highlighting the leading-edge gene subset driving the maximum enrichment peak."),
            ("metabolic_auxotrophy_cross", "Microbial cross-feeding metabolic graph", "viruses-microbes", "sage_teal", "net_graph", {"mode": "bipartite"}, ["cross-feeding", "auxotrophy", "microbiome", "metabolism"], "Bipartite metabolite exchange sustaining syntrophic microbial consortia."),
            ("drug_combination_synergy", "Combinatorial drug synergy response network", "clinical-medical", "muted_ochre", "net_graph", {"mode": "causal"}, ["synergy", "combination-therapy", "Bliss", "systems"], "Dual-pathway blockade producing synergistic downstream growth suppression."),
            ("digital_twin_systems_model", "Whole-cell mechanistic systems model", "cells-immune", "slate_blue", "net_graph", {"mode": "hub"}, ["whole-cell", "digital-twin", "systems-biology", "simulation"], "Integrated multi-scale systems model coupling signaling, metabolism, and gene regulation."),
        ],
    ),
    # ==================== BATCH 85: AI & ML FOR BIOLOGY ====================
    (
        "eb85_ai_ml_bio_models",
        "AI & Machine Learning for Biology",
        [
            ("neural_network_mlp", "Multi-layer perceptron neural network", "signaling-arrows", "slate_blue", "neural_arch", {"mode": "mlp"}, ["MLP", "neural-network", "deep-learning", "layers"], "Fully connected three-layer perceptron mapping input features to biological predictions."),
            ("deep_residual_mlp", "Deep residual feedforward bio-network", "signaling-arrows", "dusty_plum", "neural_arch", {"mode": "mlp"}, ["ResNet", "MLP", "deep-learning", "architecture"], "Multi-layer neural architecture with dense inter-layer weight connections."),
            ("convolutional_motif_filter", "Convolutional DNA sequence motif filter", "dna-rna-crispr", "sage_teal", "neural_arch", {"mode": "conv"}, ["CNN", "convolution", "motif", "genomics"], "Sliding convolutional kernel scanning sequence matrices into feature maps."),
            ("histopathology_cnn_grid", "2D convolutional pathology image filter", "clinical-medical", "terracotta", "neural_arch", {"mode": "conv"}, ["CNN", "pathology", "histology", "computer-vision"], "Spatial 2D convolutional filter extracting morphological tissue features."),
            ("variational_autoencoder", "Variational autoencoder latent bottleneck", "signaling-arrows", "dusty_plum", "neural_arch", {"mode": "vae"}, ["VAE", "autoencoder", "latent-space", "generative"], "Symmetric encoder-decoder hourglass compressing omics profiles into a Gaussian latent code."),
            ("conditional_sc_vae", "Conditional single-cell generative VAE", "cells-immune", "slate_blue", "neural_arch", {"mode": "vae"}, ["scVI", "VAE", "conditional", "single-cell"], "Conditional variational autoencoder disentangling batch effects from cell state."),
            ("attention_head_matrix", "Self-attention weight matrix head", "signaling-arrows", "terracotta", "trans_gnn", {"mode": "attention", "seed": 407}, ["attention", "transformer", "self-attention", "matrix"], "Pairwise query-key self-attention weight grid capturing long-range dependencies."),
            ("multihead_genomic_attention", "Long-range genomic enhancer attention", "dna-rna-crispr", "slate_blue", "trans_gnn", {"mode": "attention", "seed": 408}, ["transformer", "genomics", "enhancer", "attention"], "Transformer attention matrix linking distant regulatory elements to promoters."),
            ("transformer_encoder_decoder", "Sequence-to-structure transformer block", "proteins-molecules", "dusty_plum", "trans_gnn", {"mode": "attention", "seed": 409}, ["transformer", "encoder-decoder", "protein", "folding"], "Cross-attention architecture mapping amino acid sequences to 3D residue contacts."),
            ("gnn_message_passing", "Graph neural network message passing", "signaling-arrows", "sage_teal", "trans_gnn", {"mode": "gnn"}, ["GNN", "message-passing", "molecular-graph", "aggregation"], "Neighborhood message aggregation updating a central node representation."),
            ("equivariant_3d_gnn", "3D equivariant molecular graph network", "proteins-molecules", "slate_blue", "trans_gnn", {"mode": "gnn"}, ["EGNN", "equivariant", "3D-graph", "molecules"], "SE(3)-equivariant message passing over atomic coordinates in a binding pocket."),
            ("protein_language_model", "Protein language model residue embeddings", "proteins-molecules", "dusty_plum", "trans_gnn", {"mode": "plm", "seed": 412}, ["pLM", "protein-LLM", "embeddings", "tokens"], "Masked-language-model token strip generating contextual amino acid embeddings."),
            ("dna_foundation_model_tokens", "Genomic DNA foundation model token strip", "dna-rna-crispr", "slate_blue", "trans_gnn", {"mode": "plm", "seed": 413}, ["DNA-LM", "foundation-model", "k-mer", "embeddings"], "Nucleotide token sequence projected into dense contextual foundation embeddings."),
            ("single_cell_foundation_model", "Single-cell gene-token foundation model", "cells-immune", "sage_teal", "trans_gnn", {"mode": "plm", "seed": 414}, ["scFoundation", "foundation-model", "gene-tokens", "transformer"], "Rank-ordered gene tokens embedded by a pretrained single-cell foundation model."),
            ("diffusion_denoising_process", "Generative diffusion denoising trajectory", "proteins-molecules", "terracotta", "gen_ml", {"mode": "diffusion", "seed": 415}, ["diffusion", "generative", "protein-design", "denoising"], "Iterative reverse-diffusion panels transforming Gaussian noise into a folded scaffold."),
            ("molecular_docking_diffusion", "Ligand pose diffusion generative model", "proteins-molecules", "muted_ochre", "gen_ml", {"mode": "diffusion", "seed": 416}, ["diffusion", "docking", "ligand", "structure"], "Score-based diffusion progressively refining small-molecule binding geometry."),
            ("active_learning_lab_loop", "Closed-loop active learning lab cycle", "signaling-arrows", "sage_teal", "gen_ml", {"mode": "active_loop"}, ["active-learning", "closed-loop", "oracle", "optimization"], "Iterative design-build-test-learn loop selecting informative experiments."),
            ("bayesian_protein_opt_loop", "Bayesian optimization protein engineering", "proteins-molecules", "dusty_plum", "gen_ml", {"mode": "active_loop"}, ["Bayesian-opt", "protein-engineering", "directed-evolution", "loop"], "Surrogate-guided active acquisition loop optimizing enzyme fitness."),
            ("decision_tree_classifier", "Interpretable clinical decision tree", "clinical-medical", "slate_blue", "gen_ml", {"mode": "tree"}, ["decision-tree", "interpretable", "classifier", "clinical"], "Binary rule-splitting tree stratifying patients into risk leaf nodes."),
            ("random_forest_ensemble", "Random forest ensemble feature splitter", "labware-assays", "sage_teal", "gen_ml", {"mode": "tree"}, ["random-forest", "ensemble", "bagging", "ML"], "Tree-based ensemble modeling non-linear biomarker interactions."),
            ("hyperparameter_grid_search", "Hyperparameter grid-search optimization", "labware-assays", "muted_ochre", "gen_ml", {"mode": "hparam"}, ["hyperparameter", "grid-search", "tuning", "ML"], "Evaluating hyperparameter configurations to locate the optimal validation contour."),
            ("foundation_model_finetune", "Foundation model LoRA fine-tuning adapter", "signaling-arrows", "terracotta", "neural_arch", {"mode": "vae"}, ["fine-tuning", "LoRA", "adapter", "foundation-model"], "Low-rank bottleneck adapter specializing a frozen foundation model to a new assay."),
            ("contrastive_clip_multimodal", "Contrastive multimodal alignment encoder", "signaling-arrows", "slate_blue", "embedding", {"mode": "bridge", "seed": 423}, ["contrastive", "CLIP", "multimodal", "alignment"], "Dual encoders aligning histology images and spatial transcriptomes in shared space."),
            ("self_supervised_masked_gene", "Masked gene-expression self-supervision", "dna-rna-crispr", "dusty_plum", "trans_gnn", {"mode": "plm", "seed": 424}, ["self-supervised", "masked-modeling", "foundation", "omics"], "Reconstructing randomly masked gene expression tokens to learn regulatory grammar."),
            ("protein_contact_map_pred", "Predicted residue-residue distance matrix", "proteins-molecules", "sage_teal", "trans_gnn", {"mode": "attention", "seed": 425}, ["contact-map", "distogram", "structure-prediction", "protein"], "Symmetric residue pair representation predicting 3D folding contacts."),
            ("inverse_folding_sequence", "Structure-conditioned inverse folding GNN", "proteins-molecules", "terracotta", "trans_gnn", {"mode": "gnn"}, ["inverse-folding", "protein-design", "backbone", "GNN"], "Graph network designing novel amino acid sequences for a fixed 3D backbone."),
            ("antibody_cdr_diffusion", "De novo antibody CDR loop diffusion", "receptors-membranes", "slate_blue", "gen_ml", {"mode": "diffusion", "seed": 427}, ["antibody-design", "CDR", "diffusion", "generative"], "Generative diffusion designing antigen-specific antibody complementarity loops."),
            ("flow_matching_conformation", "Flow-matching protein conformation sampler", "proteins-molecules", "dusty_plum", "gen_ml", {"mode": "diffusion", "seed": 428}, ["flow-matching", "conformations", "ensemble", "generative"], "Continuous normalizing flow sampling equilibrium protein conformational ensembles."),
            ("variant_effect_predictor", "Zero-shot missense variant effect scorer", "dna-rna-crispr", "terracotta", "trans_gnn", {"mode": "plm", "seed": 429}, ["VEP", "missense", "pathogenicity", "zero-shot"], "Evolutionary language model scoring deleteriousness of amino acid substitutions."),
            ("splice_site_deep_cnn", "Deep dilated CNN splice-site predictor", "dna-rna-crispr", "slate_blue", "neural_arch", {"mode": "conv"}, ["splicing", "dilated-CNN", "variant-effect", "genomics"], "Convolutional sequence model predicting cryptic exon splice-site activation."),
            ("chromatin_accessibility_cnn", "Sequence-to-chromatin accessibility CNN", "dna-rna-crispr", "muted_ochre", "neural_arch", {"mode": "conv"}, ["chromatin", "sequence-to-function", "CNN", "regulatory"], "Predicting cell-type-specific ATAC-seq tracks directly from DNA sequence."),
            ("gradient_boosted_trees", "Gradient-boosted tabular biomarker trees", "clinical-medical", "terracotta", "gen_ml", {"mode": "tree"}, ["GBDT", "boosting", "tabular", "biomarker"], "Sequentially boosted decision trees modeling structured clinical lab panels."),
            ("survival_deep_risk_mlp", "Deep survival hazard neural network", "clinical-medical", "dusty_plum", "neural_arch", {"mode": "mlp"}, ["DeepSurv", "survival", "prognosis", "neural-network"], "Feedforward risk network predicting time-to-event clinical survival curves."),
            ("multiple_instance_pathology", "Attention-based multiple-instance WSI", "clinical-medical", "sage_teal", "trans_gnn", {"mode": "attention", "seed": 434}, ["MIL", "WSI", "pathology", "attention"], "Slide-level attention pooling over thousands of gigapixel pathology tiles."),
            ("perturbation_response_vae", "Compositional perturbation autoencoder", "cells-immune", "terracotta", "neural_arch", {"mode": "vae"}, ["CPA", "perturbation", "autoencoder", "drug-response"], "Disentangled latent space predicting unseen drug-combination transcriptional effects."),
            ("knowledge_graph_gnn", "Biomedical knowledge-graph link predictor", "proteins-molecules", "muted_ochre", "trans_gnn", {"mode": "gnn"}, ["knowledge-graph", "link-prediction", "GNN", "drug-discovery"], "Heterogeneous GNN inferring novel gene-disease-compound therapeutic links."),
            ("reinforcement_molecule_opt", "Reinforcement learning de novo molecule loop", "proteins-molecules", "slate_blue", "gen_ml", {"mode": "active_loop"}, ["RL", "de-novo-drug", "optimization", "reward"], "Policy-gradient reward loop optimizing potency, selectivity, and ADMET properties."),
            ("federated_clinical_ml_model", "Privacy-preserving federated bio-model", "clinical-medical", "sage_teal", "compute_infra", {"mode": "federated"}, ["federated-ML", "privacy", "multi-hospital", "clinical"], "Collaborative model training across hospitals without centralizing patient data."),
            ("uncertainty_conformal_grid", "Conformal prediction uncertainty region", "clinical-medical", "lab_graphite", "gen_ml", {"mode": "hparam"}, ["conformal-prediction", "uncertainty", "calibration", "safety"], "Distribution-free prediction sets providing finite-sample coverage guarantees."),
            ("cross_validation_k_fold", "Stratified k-fold cross-validation grid", "labware-assays", "slate_blue", "gen_ml", {"mode": "hparam"}, ["cross-validation", "k-fold", "evaluation", "ML"], "Out-of-fold validation splits preventing data leakage across donor cohorts."),
            ("transfer_learning_domain", "Cross-species transfer learning encoder", "signaling-arrows", "sage_teal", "neural_arch", {"mode": "vae"}, ["transfer-learning", "domain-adaptation", "cross-species", "ML"], "Adapting pretrained murine representations to human clinical cohorts."),
            ("sparse_autoencoder_interp", "Mechanistic sparse autoencoder features", "signaling-arrows", "muted_ochre", "neural_arch", {"mode": "mlp"}, ["SAE", "interpretability", "mechanistic", "sparse"], "Overcomplete sparse latent dictionary isolating monosemantic biological concepts."),
            ("neural_ode_cell_dynamics", "Neural ODE continuous cell-state dynamics", "signaling-arrows", "dusty_plum", "trajectory", {"mode": "velocity"}, ["Neural-ODE", "dynamics", "continuous-time", "ML"], "Learned continuous differential equation vector field governing differentiation."),
            ("in_silico_knockout_sim", "In silico gene-knockout foundation sim", "dna-rna-crispr", "terracotta", "gen_ml", {"mode": "active_loop"}, ["in-silico", "knockout", "virtual-cell", "simulation"], "Simulating transcriptional state shifts after virtual gene deletion."),
            ("spatial_gnn_niche_classifier", "Spatial graph neural niche classifier", "cells-immune", "sage_teal", "trans_gnn", {"mode": "gnn"}, ["spatial-GNN", "niche", "classification", "tissue"], "Aggregating local tissue-neighbor features to classify microenvironments."),
            ("peptide_ms2_deep_predictor", "Deep transformer MS/MS intensity predictor", "proteins-molecules", "slate_blue", "trans_gnn", {"mode": "plm", "seed": 446}, ["Prosit", "MS2-prediction", "proteomics", "transformer"], "Predicting fragment-ion intensities and retention times from peptide sequence."),
            ("crispr_guide_efficacy_cnn", "CRISPR guide-RNA on-target efficacy CNN", "dna-rna-crispr", "terracotta", "neural_arch", {"mode": "conv"}, ["CRISPR", "guide-design", "efficacy", "CNN"], "Sequence convolutional network scoring guide-RNA cleavage efficiency and specificity."),
            ("bayesian_neural_ensemble", "Deep ensemble epistemic uncertainty", "labware-assays", "lab_graphite", "gen_ml", {"mode": "tree"}, ["ensemble", "uncertainty", "epistemic", "deep-learning"], "Multi-seed model ensemble quantifying prediction disagreement on novel inputs."),
            ("multimodal_foundation_hub", "Unified omics-imaging foundation hub", "signaling-arrows", "dusty_plum", "neural_arch", {"mode": "mlp"}, ["multimodal", "foundation-model", "virtual-cell", "AI"], "Unified neural architecture fusing sequence, structure, imaging, and clinical records."),
            ("automl_pipeline_search", "Automated neural architecture search grid", "labware-assays", "slate_blue", "gen_ml", {"mode": "hparam"}, ["AutoML", "NAS", "optimization", "search"], "Automated search over model architectures and regularization schedules."),
        ],
    ),
    # ==================== BATCH 86: BIOINFORMATICS PIPELINES ====================
    (
        "eb86_bioinformatics_pipelines",
        "Bioinformatics Pipelines & Compute",
        [
            ("fastq_quality_check", "FASTQ per-base Phred quality profile", "dna-rna-crispr", "sage_teal", "seq_qc_bam", {"mode": "fastq"}, ["FASTQ", "Phred", "QC", "reads"], "Per-cycle base-calling Phred quality boxplots with Q30 threshold line."),
            ("adapter_trimming_qc", "Read adapter trimming and quality filter", "dna-rna-crispr", "slate_blue", "seq_qc_bam", {"mode": "fastq"}, ["trimming", "adapters", "FASTQ", "preprocessing"], "Clipping low-quality 3-prime read tails and residual sequencing adapters."),
            ("read_alignment_bam_pileup", "Reference read alignment BAM pileup", "dna-rna-crispr", "slate_blue", "seq_qc_bam", {"mode": "bam"}, ["BAM", "alignment", "pileup", "reads"], "Stacked short reads aligned against a reference genome highlighting a SNP column."),
            ("spliced_rna_alignment_bam", "Splice-aware RNA-seq read alignment", "dna-rna-crispr", "dusty_plum", "seq_qc_bam", {"mode": "bam"}, ["splice-aware", "BAM", "RNA-seq", "alignment"], "Gapped exon-junction read alignments mapping transcripts across introns."),
            ("variant_calling_vcf_locus", "Variant calling VCF allele-depth locus", "dna-rna-crispr", "terracotta", "seq_qc_bam", {"mode": "vcf"}, ["VCF", "variant-calling", "SNV", "allele-frequency"], "Genomic variant call record displaying reference and alternate allele read support."),
            ("somatic_tumor_normal_vcf", "Paired tumor-normal somatic variant call", "clinical-medical", "terracotta", "seq_qc_bam", {"mode": "vcf"}, ["somatic", "VCF", "tumor-normal", "oncology"], "Filtering germline polymorphisms to isolate somatic tumor driver mutations."),
            ("genome_browser_multitrack", "Multi-track interactive genome browser", "dna-rna-crispr", "slate_blue", "seq_qc_bam", {"mode": "browser"}, ["genome-browser", "tracks", "annotations", "genomics"], "Aligned signal coverage, exon-intron gene model, and regulatory annotation tracks."),
            ("epigenome_browser_window", "Epigenomic chromatin-state browser view", "dna-rna-crispr", "sage_teal", "seq_qc_bam", {"mode": "browser"}, ["epigenome", "browser", "tracks", "ChIP-ATAC"], "Coordinated multi-assay signal tracks spanning promoters and distal enhancers."),
            ("containerized_workflow_dag", "Containerized reproducible workflow DAG", "signaling-arrows", "slate_blue", "workflow_dag", {"mode": "dag"}, ["workflow", "DAG", "container", "reproducible"], "Directed acyclic pipeline graph executing isolated containerized compute tasks."),
            ("scatter_gather_pipeline", "Scatter-gather parallel genomics DAG", "signaling-arrows", "sage_teal", "workflow_dag", {"mode": "dag"}, ["scatter-gather", "parallel", "pipeline", "DAG"], "Fan-out per-chromosome parallel processing merging into a joint cohort callset."),
            ("qc_filter_funnel_matrix", "Quality-control filtering funnel", "labware-assays", "terracotta", "workflow_dag", {"mode": "funnel"}, ["QC", "filtering", "funnel", "preprocessing"], "Sequential QC funnel removing low-UMI droplets, doublets, and high-mito cells."),
            ("variant_prioritization_funnel", "Clinical variant prioritization funnel", "clinical-medical", "dusty_plum", "workflow_dag", {"mode": "funnel"}, ["variant-filtering", "clinical", "ACMG", "funnel"], "Stepwise filtering from millions of raw calls to actionable pathogenic variants."),
            ("benchmark_leaderboard_bars", "Versioned bioinformatics benchmark board", "labware-assays", "muted_ochre", "workflow_dag", {"mode": "leaderboard"}, ["benchmark", "leaderboard", "evaluation", "methods"], "Ranked method performance bars on standardized open genomics benchmarks."),
            ("cloud_compute_cluster", "Elastic cloud HPC compute cluster", "labware-assays", "lab_graphite", "compute_infra", {"mode": "cluster"}, ["cloud", "HPC", "cluster", "compute"], "Stacked elastic compute nodes executing high-throughput bioinformatics jobs."),
            ("slurm_hpc_node_rack", "High-performance batch compute rack", "labware-assays", "slate_blue", "compute_infra", {"mode": "cluster"}, ["HPC", "batch-scheduler", "cluster", "nodes"], "Multi-node high-memory compute rack for large-scale genome assembly."),
            ("gpu_tensor_core_array", "GPU tensor-core systolic compute chip", "labware-assays", "dusty_plum", "compute_infra", {"mode": "tensor"}, ["GPU", "tensor-core", "accelerator", "deep-learning"], "Parallel matrix-multiply tensor core array accelerating biological AI models."),
            ("fpga_genomic_accelerator", "Hardware genomic alignment accelerator", "labware-assays", "sage_teal", "compute_infra", {"mode": "tensor"}, ["FPGA", "hardware-acceleration", "alignment", "compute"], "Dedicated silicon compute grid accelerating rapid secondary genomic analysis."),
            ("federated_learning_node", "Federated multi-site learning network", "clinical-medical", "slate_blue", "compute_infra", {"mode": "federated"}, ["federated", "privacy", "multi-site", "consortium"], "Central weight aggregator coordinating isolated institutional genomic nodes."),
            ("federated_biobank_query", "Federated biobank cohort query mesh", "clinical-medical", "sage_teal", "compute_infra", {"mode": "federated"}, ["biobank", "federated", "beacon", "privacy"], "Distributed genomic query network returning aggregate counts without moving raw data."),
            ("fair_data_repository", "FAIR compliant omics data repository", "labware-assays", "sage_teal", "compute_infra", {"mode": "fair"}, ["FAIR", "repository", "metadata", "open-science"], "Verified structured data archive enforcing Findable, Accessible, Interoperable, Reusable standards."),
            ("controlled_access_vault", "Controlled-access clinical genomics vault", "clinical-medical", "lab_graphite", "compute_infra", {"mode": "fair"}, ["controlled-access", "biobank", "security", "HIPAA"], "Audited clinical omics data repository with verified governance compliance."),
            ("cram_reference_compression", "Reference-based CRAM alignment archive", "dna-rna-crispr", "lab_graphite", "seq_qc_bam", {"mode": "bam"}, ["CRAM", "compression", "alignment", "storage"], "Reference-compressed read alignments reducing long-term sequencing storage footprint."),
            ("h5ad_anndata_container", "Annotated single-cell matrix container", "labware-assays", "dusty_plum", "compute_infra", {"mode": "fair"}, ["AnnData", "HDF5", "Zarr", "single-cell"], "Chunked hierarchical storage container unifying sparse counts, obs, var, and embeddings."),
            ("zarr_cloud_native_array", "Cloud-native chunked Zarr omics array", "labware-assays", "slate_blue", "compute_infra", {"mode": "tensor"}, ["Zarr", "cloud-native", "chunked", "spatial"], "Chunked N-dimensional array layout enabling streaming cloud access to spatial images."),
            ("pangenome_reference_graph", "Human pangenome variation reference graph", "dna-rna-crispr", "terracotta", "workflow_dag", {"mode": "dag"}, ["pangenome", "variation-graph", "reference", "haplotypes"], "Branching haplotype reference graph reducing reference bias across ancestries."),
            ("kmer_hash_index_table", "Pseudo-alignment k-mer hash index", "dna-rna-crispr", "muted_ochre", "compute_infra", {"mode": "tensor"}, ["k-mer", "pseudo-alignment", "index", "RNA-seq"], "Compact hashed k-mer index enabling rapid alignment-free transcript quantification."),
            ("count_matrix_quantification", "Gene-by-cell sparse count matrix", "labware-assays", "slate_blue", "heatmap_circos", {"mode": "heatmap", "seed": 477}, ["count-matrix", "sparse", "quantification", "scRNA-seq"], "Feature-by-barcode expression matrix generated after UMI collapsing."),
            ("joint_cohort_genotyping", "Population-scale joint VCF genotyping", "dna-rna-crispr", "sage_teal", "seq_qc_bam", {"mode": "vcf"}, ["gVCF", "joint-calling", "population", "cohort"], "Merging per-sample genomic VCFs into a harmonized population-scale callset."),
            ("sv_breakpoint_assembly", "Split-read structural variant caller", "dna-rna-crispr", "dusty_plum", "seq_qc_bam", {"mode": "bam"}, ["SV-calling", "split-read", "breakpoint", "genomics"], "Discordant pair and split-read pileup pinpointing structural variant breakpoints."),
            ("metagenome_binning_mag", "Metagenome-assembled genome binning", "viruses-microbes", "sage_teal", "workflow_dag", {"mode": "funnel"}, ["MAG", "binning", "metagenomics", "contigs"], "Filtering and clustering metagenomic contigs into high-completeness draft genomes."),
            ("proteomics_fdr_decoy_filter", "Target-decoy peptide FDR filtering", "proteins-molecules", "terracotta", "workflow_dag", {"mode": "funnel"}, ["target-decoy", "FDR", "PSM", "proteomics"], "Filtering peptide-spectrum matches against reversed decoy sequences at 1% FDR."),
            ("provenance_audit_graph", "Immutable computational provenance DAG", "signaling-arrows", "lab_graphite", "workflow_dag", {"mode": "dag"}, ["provenance", "audit", "reproducibility", "DAG"], "Cryptographically versioned lineage tracking inputs, containers, and parameters."),
            ("continuous_benchmark_ci", "Automated method regression benchmark", "labware-assays", "slate_blue", "workflow_dag", {"mode": "leaderboard"}, ["CI", "regression", "benchmark", "testing"], "Continuous validation dashboard tracking accuracy and runtime across releases."),
            ("metadata_schema_validator", "Biospecimen metadata schema check", "labware-assays", "muted_ochre", "compute_infra", {"mode": "fair"}, ["metadata", "ontology", "schema", "validation"], "Automated validation of biospecimen annotations against controlled ontologies."),
            ("read_duplication_qc_track", "PCR duplicate rate diagnostic track", "dna-rna-crispr", "terracotta", "seq_qc_bam", {"mode": "fastq"}, ["duplicates", "complexity", "library-QC", "sequencing"], "Monitoring library complexity and optical/PCR duplication across sequencing depth."),
            ("coverage_uniformity_browser", "Exome target coverage uniformity view", "dna-rna-crispr", "sage_teal", "seq_qc_bam", {"mode": "browser"}, ["coverage", "uniformity", "exome", "QC"], "Inspecting read depth uniformity across captured coding exons."),
            ("multiqc_summary_dashboard", "Multi-sample pipeline QC leaderboard", "labware-assays", "slate_blue", "workflow_dag", {"mode": "leaderboard"}, ["QC-report", "summary", "pipeline", "dashboard"], "Aggregated cohort-level sequencing and alignment quality metrics."),
            ("distributed_object_store", "Scalable cloud omics object storage", "labware-assays", "lab_graphite", "compute_infra", {"mode": "cluster"}, ["object-storage", "cloud", "bucket", "petabyte"], "Tiered cloud object storage hosting petabyte-scale raw sequencing archives."),
            ("spot_instance_autoscaler", "Elastic spot-node pipeline autoscaler", "labware-assays", "muted_ochre", "compute_infra", {"mode": "cluster"}, ["autoscaling", "cloud", "cost-optimization", "compute"], "Dynamic compute pool scaling worker nodes to match pipeline queue depth."),
            ("gpu_basecalling_pipeline", "GPU-accelerated real-time basecalling", "dna-rna-crispr", "dusty_plum", "compute_infra", {"mode": "tensor"}, ["basecalling", "GPU", "real-time", "long-read"], "Neural basecaller running on tensor cores to convert raw signal into FASTQ."),
            ("de_identification_pipeline", "Clinical PHI de-identification funnel", "clinical-medical", "sage_teal", "workflow_dag", {"mode": "funnel"}, ["de-identification", "privacy", "clinical", "governance"], "Stripping protected health identifiers before research data release."),
            ("schema_harmonization_dag", "Multi-cohort schema harmonization DAG", "signaling-arrows", "dusty_plum", "workflow_dag", {"mode": "dag"}, ["harmonization", "ETL", "cohorts", "biobank"], "Transforming heterogeneous study formats into a unified common data model."),
            ("reference_genome_bundle", "Versioned reference genome index bundle", "dna-rna-crispr", "slate_blue", "compute_infra", {"mode": "fair"}, ["reference-genome", "GRCh38", "T2T", "bundle"], "Checksummed reference assembly and aligner index package."),
            ("clinical_variant_report", "Clinical molecular tumor board report", "clinical-medical", "terracotta", "seq_qc_bam", {"mode": "vcf"}, ["clinical-report", "actionable", "oncology", "VCF"], "Tiered clinically actionable genomic findings linked to targeted therapies."),
            ("allele_specific_expr_bam", "Allele-specific expression phased pileup", "dna-rna-crispr", "muted_ochre", "seq_qc_bam", {"mode": "bam"}, ["ASE", "imprinting", "phased", "RNA-seq"], "Phased read pileup quantifying maternal versus paternal transcript imbalance."),
            ("fusion_gene_chimeric_view", "Chimeric gene-fusion browser junction", "clinical-medical", "terracotta", "seq_qc_bam", {"mode": "browser"}, ["gene-fusion", "chimeric", "oncology", "RNA-seq"], "Split-read junction browser view confirming an oncogenic chromosomal gene fusion."),
            ("single_cell_atlas_portal", "Interactive cell-atlas query repository", "cells-immune", "sage_teal", "compute_infra", {"mode": "fair"}, ["atlas-portal", "single-cell", "repository", "query"], "Open-access single-cell atlas repository supporting programmatic gene queries."),
            ("reproducible_notebook_env", "Pinned computational environment stack", "labware-assays", "lab_graphite", "workflow_dag", {"mode": "dag"}, ["environment", "lockfile", "reproducibility", "container"], "Immutable software dependency lockfile ensuring bit-reproducible analysis."),
            ("federated_model_leaderboard", "Cross-institution federated benchmark", "clinical-medical", "dusty_plum", "workflow_dag", {"mode": "leaderboard"}, ["federated", "benchmark", "leaderboard", "clinical-AI"], "Comparing external-validation performance across multi-center clinical cohorts."),
            ("end_to_end_omics_pipeline", "End-to-end raw-to-insight omics pipeline", "signaling-arrows", "slate_blue", "workflow_dag", {"mode": "dag"}, ["end-to-end", "pipeline", "automation", "omics"], "Automated production workflow connecting raw sequencing reads to curated figures."),
        ],
    ),
]


def _silhouette_hash(svg_text: str) -> str:
    """Hash geometry independent of XML comment and palette hexes so no two icons share a silhouette."""
    no_comment = re.sub(r"<!--.*?-->", "", svg_text, flags=re.S)
    no_hex = re.sub(r"#[0-9A-Fa-f]{6}", "#HEX", no_comment)
    return hashlib.sha256(no_hex.encode("utf-8")).hexdigest()


def build_all() -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    batches_data: List[Dict[str, Any]] = []
    svg_map: Dict[str, str] = {}
    seen_silhouettes: Dict[str, str] = {}

    for offset, (batch_id, batch_title, specs) in enumerate(BATCH_SPECS):
        bnum = 77 + offset
        icons_meta: List[Dict[str, Any]] = []
        for idx, (suffix, title, category, palette, renderer_key, cfg, tags, brief) in enumerate(specs):
            iid = f"fs_ed_omx_{suffix}"
            p = PALETTES[palette]
            renderer = RENDERERS[renderer_key]
            # Base render
            svg_text = renderer(p, cfg, title)

            # Guarantee globally unique silhouette (no trivial recolors or identical geometries)
            motif_idx = 0
            while _silhouette_hash(svg_text) in seen_silhouettes:
                motif_idx += 1
                svg_text = _apply_structural_motif(renderer(p, cfg, title), p, motif_idx)

            sh = _silhouette_hash(svg_text)
            seen_silhouettes[sh] = iid
            svg_map[iid] = svg_text

            icons_meta.append(
                {
                    "id": iid,
                    "title": title,
                    "category": category,
                    "source": "figsmith_editorial",
                    "license": "CC0-1.0",
                    "palette": palette,
                    "colors": palette_colors(palette),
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

    return batches_data, svg_map


def main() -> int:
    batches_data, svg_map = build_all()
    summary = write_shard(
        shard_index=7,
        batches_data=batches_data,
        svg_map=svg_map,
        expected_prefix="fs_ed_omx_",
        expected_start_batch=77,
        expected_batch_count=10,
        expected_per_batch=50,
    )
    print("SHARD 07 VALIDATION PASSED:", summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
