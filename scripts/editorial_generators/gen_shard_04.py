#!/usr/bin/env python3
"""Swarm Agent 04 — Editorial Flat Scientific Icon Generator (Shard 04: Batches 47–56).

Domain: Epigenetics, Chromatin, DNA Repair, RNA Biology & Genome Engineering
Ownership:
  - Batches 47..56 (10 batches × 50 icons = 500 unique icons)
  - Required ID prefix: fs_ed_epi_
  - Output shard: corpus/editorial_scientific/shards/shard_04.json
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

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
# Geometric helper utilities (all coordinates stay cleanly inside [16, 112])
# ---------------------------------------------------------------------------

def _pal(name: str) -> Dict[str, str]:
    return PALETTES[name]


def _clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def _rot_pt(cx: float, cy: float, x: float, y: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    dx, dy = x - cx, y - cy
    c, s = math.cos(rad), math.sin(rad)
    return (cx + dx * c - dy * s, cy + dx * s + dy * c)


def _arrow_head(
    x: float, y: float, angle_deg: float, size: float, fill: str, stroke: str
) -> str:
    p1 = (x, y)
    p2 = _rot_pt(x, y, x - size, y - size * 0.55, angle_deg)
    p3 = _rot_pt(x, y, x - size, y + size * 0.55, angle_deg)
    return polygon([p1, p2, p3], fill=fill, stroke=stroke, sw=1.1, role="detail")


def _mark_glyph(
    cx: float, cy: float, kind: str, p: Dict[str, str], r: float = 4.2
) -> List[str]:
    """Distinct epigenetic PTM / chemical mark glyphs (shape-coded, color-independent)."""
    els: List[str] = []
    if kind == "me3":
        # Three tight circles (trimethylation cluster)
        for dx, dy in [(-3.0, 1.5), (3.0, 1.5), (0.0, -3.2)]:
            els.append(circle(cx + dx, cy + dy, 2.7, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    elif kind == "me2":
        for dx in (-2.8, 2.8):
            els.append(circle(cx + dx, cy, 2.9, fill=p["base"], stroke=p["stroke"], sw=1.0))
    elif kind == "me1":
        els.append(circle(cx, cy, 3.6, fill=p["base"], stroke=p["stroke"], sw=1.0))
    elif kind == "ac":
        # Pennant / flag polygon (acetylation)
        pts = [(cx - 4.2, cy - 3.2), (cx + 4.5, cy - 3.2), (cx + 2.2, cy), (cx + 4.5, cy + 3.2), (cx - 4.2, cy + 3.2)]
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "ub":
        # Hexagonal ubiquitin pendant
        pts = regular_polygon_pts(cx, cy, r + 0.8, 6, 0.0)
        els.append(polygon(pts, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "ph":
        # 4-point star / diamond (phosphorylation)
        pts = [
            (cx, cy - r - 1.2), (cx + 2.1, cy - 2.1),
            (cx + r + 1.2, cy), (cx + 2.1, cy + 2.1),
            (cx, cy + r + 1.2), (cx - 2.1, cy + 2.1),
            (cx - r - 1.2, cy), (cx - 2.1, cy - 2.1),
        ]
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "hmc":
        pts = [(cx, cy - r - 0.8), (cx + r + 0.8, cy), (cx, cy + r + 0.8), (cx - r - 0.8, cy)]
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "tri":
        pts = regular_polygon_pts(cx, cy, r + 0.6, 3, -90.0)
        els.append(polygon(pts, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif kind == "open":
        els.append(circle(cx, cy, r, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, data_role="lumen"))
    elif kind == "square":
        els.append(rect(cx - r, cy - r, r * 2, r * 2, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        els.append(circle(cx, cy, r, fill=p["shade"], stroke=p["stroke"], sw=1.0))
    return els


def _dna_duplex_segment(
    x1: float, x2: float, y: float, sep: float, p: Dict[str, str],
    n_rungs: int = 6, rung_stroke: str | None = None, strand_sw: float = 1.4,
) -> List[str]:
    """Mathematically accurate right-handed B-DNA helix segment (130 deg major/minor groove).

    Uses phase0_deg=-65.0 and half-integer turns so both strands arrive cleanly open at
    y +/- sep/2 at x1 and x2 for seamless junctions with forks, bubbles, overhangs, and loops.
    """
    length = x2 - x1
    if length <= 4.0:
        return []
    # Half-integer turn count (~34 px per full 10.5 bp helical turn)
    turns = max(0.5, round(length / 17.0) * 0.5)
    # sin(65 deg) = 0.9063 -> endpoints open cleanly at y +/- sep/2
    amp = max(2.8, (sep / 2.0) / 0.9063)
    return bdna_helix(
        x1, y, x2, y,
        amp=amp,
        turns=turns,
        p=p,
        phase0_deg=-65.0,
        groove_deg=130.0,
        left_handed=False,
        n_rungs=max(3, n_rungs) if n_rungs > 0 else 0,
        sw=strand_sw,
    )


def _nucleosome_mini(
    cx: float, cy: float, r: float, p: Dict[str, str], fill_core: str | None = None,
    wrap_sw: float = 1.3
) -> List[str]:
    """Nucleosome core particle with ~1.65 left-handed superhelical DNA turns (upper-left to lower-right front wrap)."""
    fc = fill_core or p["tint"]
    els = [
        # Histone octamer disc (H2A/H2B/H3/H4 x 2)
        circle(cx, cy, r, fill=fc, stroke=p["stroke"], sw=1.35, role="contour"),
        # Upper front superhelical turn sloping down-right (left-handed wrap)
        path(
            f"M {fmt(cx - r * 0.94)} {fmt(cy - r * 0.44)} "
            f"C {fmt(cx - r * 0.25)} {fmt(cy - r * 0.22)} {fmt(cx + r * 0.35)} {fmt(cy - r * 0.08)} {fmt(cx + r * 0.95)} {fmt(cy + r * 0.06)}",
            fill="none", stroke=p["shade"], sw=wrap_sw, role="contour",
        ),
        # Lower front superhelical turn sloping down-right (~1.65 left-handed turns)
        path(
            f"M {fmt(cx - r * 0.94)} {fmt(cy + r * 0.08)} "
            f"C {fmt(cx - r * 0.25)} {fmt(cy + r * 0.30)} {fmt(cx + r * 0.35)} {fmt(cy + r * 0.44)} {fmt(cx + r * 0.94)} {fmt(cy + r * 0.56)}",
            fill="none", stroke=p["stroke"], sw=wrap_sw, role="contour",
        ),
    ]
    return els


# ---------------------------------------------------------------------------
# 24 Distinct Geometric Archetype Renderers
# ---------------------------------------------------------------------------

def render_nucleosome_array(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """1. Beads-on-a-string, euchromatin, heterochromatin, nucleosome sliding, linker histone."""
    els: List[str] = []
    layout = cfg.get("layout", "open")
    marks = cfg.get("marks", [])
    linker_h1 = cfg.get("linker_h1", False)
    slide_arrow = cfg.get("slide_arrow", False)
    n_cores = cfg.get("n_cores", 3)

    if layout == "open":
        xs = [32, 64, 96] if n_cores == 3 else [28, 52, 76, 100]
        ys = [64 + (6 if i % 2 == 0 else -6) for i in range(len(xs))]
        pts = [(16, ys[0])] + list(zip(xs, ys)) + [(112, ys[-1])]
        d = f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            mx = (x0 + x1) / 2.0
            d += f" C {fmt(mx)} {fmt(y0)} {fmt(mx)} {fmt(y1)} {fmt(x1)} {fmt(y1)}"
        els.append(path(d, fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        r = 10.5 if n_cores == 3 else 8.8
        for i, (cx, cy) in enumerate(zip(xs, ys)):
            fc = p["tint"] if i % 2 == 0 else p["base"]
            els.extend(_nucleosome_mini(cx, cy, r, p, fill_core=fc))
    elif layout == "compact":
        # Tightly packed heterochromatin 30nm-style zig-zag fiber
        coords = [(36, 44), (64, 38), (92, 44), (48, 72), (80, 72), (64, 94)]
        coords = coords[: cfg.get("n_cores", 6)]
        els.append(polyline(coords, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        for i, (cx, cy) in enumerate(coords):
            els.extend(_nucleosome_mini(cx, cy, 10.2, p, fill_core=p["base"] if i % 2 else p["shade"]))
    elif layout == "zigzag":
        coords = [(32, 42), (54, 82), (76, 42), (98, 82)]
        els.append(polyline([(18, 50)] + coords + [(110, 74)], fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        for i, (cx, cy) in enumerate(coords):
            els.extend(_nucleosome_mini(cx, cy, 9.8, p, fill_core=p["tint"] if i % 2 == 0 else p["base"]))
    elif layout == "evicted":
        # Nucleosome-free region (NFR) with flanking nucleosomes and evicted histone above
        els.extend(_dna_duplex_segment(18, 110, 76, 6, p, n_rungs=8))
        els.extend(_nucleosome_mini(32, 76, 11.0, p, fill_core=p["base"]))
        els.extend(_nucleosome_mini(96, 76, 11.0, p, fill_core=p["base"]))
        els.append(circle(64, 36, 11.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(64, 65, 64, 51, stroke=p["shade"], sw=1.2, role="detail", dash="2.5 2"))
        els.append(_arrow_head(64, 49, -90, 5.5, p["shade"], p["stroke"]))
    elif layout == "sliding":
        els.extend(_dna_duplex_segment(18, 110, 68, 5.5, p, n_rungs=8))
        els.append(circle(44, 68, 12.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.extend(_nucleosome_mini(76, 68, 13.0, p, fill_core=p["base"]))
        els.append(path("M 42 44 C 54 34 68 34 78 44", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(_arrow_head(80, 46, 40, 6.0, p["shade"], p["stroke"]))
    elif layout == "variant":
        # Asymmetric nucleosome pair showing specialized variant dimer wedge
        els.extend(_dna_duplex_segment(18, 110, 64, 6.0, p, n_rungs=7))
        els.extend(_nucleosome_mini(44, 64, 14.0, p, fill_core=p["tint"]))
        els.extend(_nucleosome_mini(84, 64, 14.0, p, fill_core=p["base"]))
        # Highlighted variant octant wedge on right core
        els.append(path("M 84 64 L 84 50 A 14 14 0 0 1 98 64 Z", fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    else:
        # Curved chromatin fiber arc
        els.append(path("M 20 88 C 36 32 92 32 108 88", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        for cx, cy in [(32, 68), (52, 48), (76, 48), (96, 68)]:
            els.extend(_nucleosome_mini(cx, cy, 9.5, p, fill_core=p["tint"]))

    if linker_h1:
        # Linker histone H1 globular domain clamping the entry/exit dyad linker DNA of central nucleosome
        els.append(ellipse(64, 72, 6.8, 4.8, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(58, 74, 51, 82, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(70, 74, 77, 82, stroke=p["stroke"], sw=1.0, role="detail"))

    if slide_arrow and layout != "sliding":
        els.append(path("M 46 28 C 58 22 70 22 82 28", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(_arrow_head(84, 29, 25, 5.0, p["shade"], p["stroke"]))

    for mx, my, mkind in marks:
        els.append(line(mx, my + 8, mx, my + 16, stroke=p["stroke"], sw=1.0, role="detail"))
        els.extend(_mark_glyph(mx, my, mkind, p, r=3.8))

    return els


def render_histone_octamer_mark(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """2. Close-up histone octamer (H2A/H2B/H3/H4 x 2 = 8 subunits) with ~1.65 left-handed superhelical DNA wrap & PTM tails."""
    els: List[str] = []
    # Back-turn DNA loops completing the ~1.65 left-handed superhelical turns
    els.append(path("M 36 62 C 24 64 24 74 36 76 L 36 70 C 30 69.5 30 68 36 67 Z",
                    fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(path("M 92 56 C 104 58 104 68 92 70 L 92 64 C 98 63.5 98 62 92 61 Z",
                    fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Back quartet of histone octamer subunits (second copy of H2A/H2B/H3/H4)
    for bx, by in [(46, 52), (82, 52), (46, 80), (82, 80)]:
        els.append(circle(bx, by, 9.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    # Front quartet of histone octamer subunits (H3/H4 tetramer + H2A/H2B dimers = 8 subunits total)
    els.append(circle(53, 56, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(75, 56, 13.0, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(53, 76, 13.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(75, 76, 13.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Two front left-handed superhelical DNA wraps sloping down-right (entry upper-left -> exit lower-right)
    els.append(path(
        "M 18 48 C 28 48 38 56 64 59 C 80 61 88 61 95 62 L 94 67 C 87 66 79 66 63 64 C 37 61 27 53 18 53 Z",
        fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour",
    ))
    els.append(path(
        "M 33 70 C 42 72 54 74 65 76 C 85 79 96 84 110 84 L 110 89 C 95 89 84 84 64 81 C 53 79 41 77 32 75 Z",
        fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour",
    ))
    # Subtle B-DNA groove ticks along the wrapped gyres
    els.append(path("M 46 57 L 45 62 M 64 59 L 63 64 M 82 61 L 81 66 M 48 73 L 47 78 M 66 76 L 65 81 M 84 79 L 83 84",
                    fill="none", stroke=p["tint"], sw=0.95, role="detail"))
    # Protruding N-terminal histone tails + chemical PTM marks
    tails = cfg.get("tails", [("left_up", "me3")])
    tail_anchors = {
        "left_up": ((46, 44), (36, 30), (34, 24)),
        "right_up": ((82, 44), (92, 30), (94, 24)),
        "mid_up": ((64, 45), (64, 30), (64, 23)),
        "left_down": ((46, 88), (34, 98), (30, 102)),
        "right_down": ((82, 88), (94, 98), (98, 102)),
    }
    for pos, mkind in tails:
        (x0, y0), (xc, yc), (x1, y1) = tail_anchors[pos]
        els.append(path(f"M {fmt(x0)} {fmt(y0)} Q {fmt(xc)} {fmt(yc)} {fmt(x1)} {fmt(y1)}",
                        fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.extend(_mark_glyph(x1, y1, mkind, p, r=4.3))

    # Optional docking enzyme badge (reader / writer / eraser)
    dock = cfg.get("dock")
    if dock == "reader":
        els.append(path("M 78 24 C 78 17 104 17 104 28 C 104 35 96 36 92 32 C 88 28 78 30 78 24 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    elif dock == "writer":
        els.append(ellipse(92, 28, 13, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(_arrow_head(78, 30, 165, 5.0, p["shade"], p["stroke"]))
    elif dock == "eraser":
        els.append(rect(80, 19, 24, 15, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(86, 23, 98, 30, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(98, 23, 86, 30, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_chromatin_loop(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """3. TAD loop extrusion, CTCF anchors, cohesin ring, enhancer-promoter, super-enhancer, LAD."""
    els: List[str] = []
    mode = cfg.get("mode", "tad_ring")

    if mode == "tad_ring":
        # Big chromatin loop extruded through a cohesin ring at the base
        els.append(path("M 18 92 L 46 92 C 30 74 28 24 64 24 C 100 24 98 74 82 92 L 110 92",
                        fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Cohesin oval ring clamping the loop neck
        els.append(ellipse(64, 84, 24, 10, fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(ellipse(64, 84, 20, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Convergent CTCF arrowheads
        els.append(_arrow_head(44, 92, 0, 6.5, p["base"], p["stroke"]))
        els.append(_arrow_head(84, 92, 180, 6.5, p["base"], p["stroke"]))
        # Subtle DNA base-pair ticks on flanking stems + loop apex
        for x in (24, 32, 96, 104):
            els.append(line(x, 89, x, 95, stroke=p["stroke"], sw=0.95, role="detail"))
        if cfg.get("extrude_arrows"):
            els.append(path("M 48 56 C 46 44 52 36 60 34", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
            els.append(_arrow_head(61, 34, -10, 4.5, p["shade"], p["stroke"]))
            els.append(path("M 80 56 C 82 44 76 36 68 34", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
            els.append(_arrow_head(67, 34, 190, 4.5, p["shade"], p["stroke"]))
        if cfg.get("inner_nucleosomes"):
            for nx, ny in [(44, 48), (64, 28), (84, 48)]:
                els.append(circle(nx, ny, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == "enhancer_promoter":
        # Sweeping chromatin arc bringing distal enhancer into contact with promoter
        els.append(path("M 18 86 L 44 86 C 44 56 26 30 56 26 C 84 22 92 52 72 72 L 110 72",
                        fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Enhancer box on loop apex
        els.append(rect(44, 22, 22, 9, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Mediator / TF bridge connecting enhancer down to promoter
        els.append(ellipse(64, 52, 14, 18, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(58, 46, 5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(70, 56, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Promoter TSS bent arrow
        els.append(polyline([(80, 72), (80, 58), (94, 58)], fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(_arrow_head(96, 58, 0, 5.5, p["shade"], p["stroke"]))
        els.append(line(48, 26.5, 62, 26.5, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(24, 83, 24, 89, stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "super_enhancer":
        # Cluster of 3 enhancer loops converging in a phase-separated condensate cloud
        els.append(ellipse(64, 56, 42, 28, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(path("M 18 94 C 28 70 36 42 48 64 C 58 84 68 30 80 62 C 90 86 98 68 110 94",
                        fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        for ex, ey in [(38, 54), (64, 44), (88, 56)]:
            els.append(rect(ex - 7, ey - 4.5, 14, 9, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
            els.extend(_mark_glyph(ex, ey - 11, "ac", p, r=3.2))
        els.append(circle(64, 72, 7.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
    elif mode == "lad_lamina":
        # Curved nuclear lamina band at top with chromatin tethered in repressed domains
        els.append(path("M 16 32 Q 64 18 112 32 L 112 42 Q 64 28 16 42 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 18 76 C 28 76 30 42 42 42 C 54 42 54 88 64 88 C 74 88 74 42 86 42 C 98 42 100 76 110 76",
                        fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        for tx in (42, 86):
            els.append(rect(tx - 6, 36, 12, 8, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(64, 88, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Nuclear lamina mesh seams & inner nuclear membrane dashes
        els.append(path("M 22 36 Q 64 24 106 36", fill="none", stroke=p["tint"], sw=1.0, role="detail"))
        for lx in (28, 64, 100):
            els.append(circle(lx, 32, 2.5, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif mode == "insulator_wall":
        # Two separated chromatin loops with a central insulator barrier block
        els.append(path("M 16 86 C 22 40 50 40 56 86 L 72 86 C 78 40 106 40 112 86",
                        fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(59, 30, 10, 66, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        for y in (42, 54, 66, 78):
            els.append(line(61, y, 67, y, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(circle(36, 56, 6, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(92, 56, 6, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == "multi_loop":
        # Rosette of 3 nested loops (condensin / mitotic scaffold)
        els.append(ellipse(64, 64, 14, 14, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        for ang in (-90, 30, 150):
            p1 = _rot_pt(64, 64, 64, 22, ang)
            c1 = _rot_pt(64, 64, 40, 22, ang)
            c2 = _rot_pt(64, 64, 88, 22, ang)
            els.append(path(f"M 64 64 C {fmt(c1[0])} {fmt(c1[1])} {fmt(c2[0])} {fmt(c2[1])} 64 64",
                            fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(p1[0], p1[1], 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(64, 64, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Simple cohesin ring with sister chromatids passing through
        els.append(ellipse(64, 64, 34, 24, fill="none", stroke=p["base"], sw=1.5, role="contour"))
        els.append(ellipse(64, 64, 28, 18, fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(64 - 8, 36, 16, 8, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(20, 56, 108, 56, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(20, 72, 108, 72, stroke=p["shade"], sw=1.5, role="contour"))
        for x in (34, 54, 74, 94):
            els.append(line(x, 56, x, 72, stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_cpg_methylation(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """4. CpG island / 5mC / 5hmC / DNMT / TET / Bisulfite / Imprinting."""
    els: List[str] = []
    y_dna = cfg.get("y_dna", 74.0)
    states = cfg.get("states", ["me1", "me1", "open", "me1", "open"])
    enzyme = cfg.get("enzyme", None)
    bisulfite = cfg.get("bisulfite", False)
    hemi = cfg.get("hemi", False)

    els.extend(_dna_duplex_segment(18, 110, y_dna, 7.0, p, n_rungs=8))

    n = len(states)
    xs = [28 + i * (72.0 / max(1, n - 1)) for i in range(n)]
    for x, st in zip(xs, states):
        els.append(line(x, y_dna - 4, x, y_dna - 20, stroke=p["stroke"], sw=1.1, role="detail"))
        els.extend(_mark_glyph(x, y_dna - 24, st, p, r=4.3))
        if hemi:
            els.append(line(x, y_dna + 4, x, y_dna + 18, stroke=p["stroke"], sw=1.1, role="detail"))
            els.extend(_mark_glyph(x, y_dna + 22, "open", p, r=4.0))

    if enzyme == "dnmt_clamp":
        els.append(path("M 42 54 C 42 26 86 26 86 54 L 86 68 L 76 68 L 76 54 C 76 38 52 38 52 54 L 52 68 L 42 68 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 34, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif enzyme == "tet_dome":
        els.append(path("M 38 66 C 38 30 90 30 90 66 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 48, 7.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(_arrow_head(78, 36, -35, 5.0, p["shade"], p["stroke"]))
    elif enzyme == "mbd_cap":
        els.append(polygon([(48, 42), (64, 24), (80, 42), (74, 54), (54, 54)],
                           fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    elif enzyme == "dimer":
        els.append(ellipse(50, 38, 13, 10, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(78, 38, 13, 10, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(63, 38, 65, 38, stroke=p["stroke"], sw=1.3, role="contour"))

    if bisulfite:
        # Conversion arrow down to converted strand
        els.append(line(64, y_dna + 8, 64, y_dna + 20, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(_arrow_head(64, y_dna + 23, 90, 5.0, p["shade"], p["stroke"]))
        els.extend(_dna_duplex_segment(24, 104, y_dna + 30, 5.0, p, n_rungs=5))
    return els


def render_epigenome_editor(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """5. dCas9-fused epigenome editors (CRISPRa, CRISPRi, dCas9-TET, dCas9-DNMT, dCas9-p300)."""
    els: List[str] = []
    effector = cfg.get("effector", "vp64")
    # dCas9 bilobed body shifted slightly left to make room for tethered effector
    els.append(path(
        "M 22 58 C 22 38 36 28 54 28 C 72 28 84 38 84 56 C 84 60 80 61 76 59 C 69 56 64 46 54 46 C 44 46 39 56 32 59 C 26 61 22 60 22 58 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour",
    ))
    els.append(path(
        "M 28 74 C 37 78 45 79 54 79 C 63 79 71 78 79 74 C 80 90 70 100 54 100 C 38 100 27 90 28 74 Z",
        fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour",
    ))
    # Horizontal B-DNA flanking duplexes with open R-loop inside Cas9 cleft
    els.extend(_dna_duplex_segment(16, 36, 66, 7.0, p, n_rungs=3))
    els.extend(_dna_duplex_segment(74, 112, 66, 7.0, p, n_rungs=4))
    # Displaced non-target ssDNA arching upward & target DNA strand hybridized to sgRNA spacer
    els.append(path("M 36 62.5 C 44 54 66 54 74 62.5", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path("M 36 69.5 C 46 72 64 72 74 69.5", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    # sgRNA spacer-target heteroduplex + 3' scaffold hairpin
    els.append(path("M 40 65 L 68 65 L 70 40 C 70 35 77 35 77 40 L 77 50",
                    fill="none", stroke=p["shade"], sw=1.4, role="contour"))
    els.append(path("M 45 65 L 45 70.5 M 53 65 L 53 71 M 61 65 L 61 70.5",
                    fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    # Flexible linker to effector domain on upper-right
    els.append(path("M 80 42 C 86 38 88 34 92 34", fill="none", stroke=p["stroke"], sw=1.2, role="detail", dash="2 2"))
    if effector == "vp64":
        # Triple activation domains
        for dx, dy in [(96, 26), (104, 34), (96, 42)]:
            els.append(circle(dx, dy, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(_arrow_head(106, 52, -90, 5.0, p["shade"], p["stroke"]))
    elif effector == "krab":
        # Repressor block with flat inhibition bar
        els.append(rect(90, 24, 18, 22, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(99, 46, 99, 57, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(93, 57, 105, 57, stroke=p["stroke"], sw=1.4, role="contour"))
    elif effector == "tet":
        els.append(circle(98, 34, 10.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.extend(_mark_glyph(98, 34, "hmc", p, r=4.2))
    elif effector == "dnmt":
        els.append(polygon(regular_polygon_pts(98, 34, 10.5, 6, 0), fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.extend(_mark_glyph(98, 34, "me1", p, r=3.5))
    elif effector == "hat":
        els.append(ellipse(98, 34, 11, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.extend(_mark_glyph(98, 34, "ac", p, r=3.5))
    elif effector == "suntag":
        # Peptide tail with 3 recruited scFv effector spheres
        els.append(path("M 82 38 C 90 22 104 22 108 38", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        for sx, sy in [(89, 27), (98, 23), (106, 30)]:
            els.append(circle(sx, sy, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    else:
        els.append(rect(88, 25, 20, 18, rx=9, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    return els


def render_replication_fork(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """6. Y-shaped DNA replication fork, MCM helicase, PCNA trimer, Pol, Okazaki fragments, RPA."""
    els: List[str] = []
    feature = cfg.get("feature", "standard")
    # Parental B-DNA duplex on left (x=18..52)
    els.extend(_dna_duplex_segment(18, 52, 64, 8.0, p, n_rungs=5))
    # Forking upper parental template (3'->5' toward fork) & lower parental template (5'->3' toward fork)
    els.append(path("M 52 60 C 66 58 76 34 110 34", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(path("M 52 68 C 66 70 76 94 110 94", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))

    if feature in ("standard", "leading", "pol_epsilon", "pcna"):
        # Continuous leading strand synthesized 5'->3' TOWARD the fork apex
        els.append(path("M 108 42 L 76 42 C 70 42 64 52 60 56", fill="none", stroke=p["shade"], sw=1.45, role="contour"))
        els.append(_arrow_head(58, 58, 135, 5.5, p["shade"], p["stroke"]))
        els.append(path("M 78 34 L 78 42 M 88 34 L 88 42 M 98 34 L 98 42",
                        fill="none", stroke=p["base"], sw=0.95, role="detail"))
    if feature in ("standard", "okazaki", "lagging", "primase"):
        # Discontinuous lagging strand: short Okazaki fragments synthesized 5'->3' AWAY from the fork with 5' RNA primers
        for x1, x2 in [(66, 79), (83, 95), (99, 109)]:
            els.append(line(x1, 86, x2, 86, stroke=p["shade"], sw=1.45, role="contour"))
            els.append(circle(x1, 86, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
            els.append(_arrow_head(x2 + 1, 86, 0, 4.0, p["shade"], p["stroke"]))
        els.append(path("M 72 86 L 72 94 M 89 86 L 89 94 M 104 86 L 104 94",
                        fill="none", stroke=p["base"], sw=0.95, role="detail"))

    if feature == "helicase":
        # Hexameric MCM2-7 helicase ring encircling the leading-strand template at the fork apex
        pts = regular_polygon_pts(58, 55, 14, 6, 30)
        els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(58, 55, 6.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, data_role="lumen"))
        # Leading template threading cleanly through MCM central channel
        els.append(path("M 51 60 C 56 58 61 52 67 47", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        for vx, vy in pts:
            els.append(circle(vx, vy, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif feature == "pcna":
        # Trimeric PCNA sliding clamp ring encircling the nascent leading duplex
        els.append(circle(86, 38, 12, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(86, 38, 5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, data_role="lumen"))
        for ang in (-90, 30, 150):
            p1 = _rot_pt(86, 38, 86, 32.5, ang)
            p2 = _rot_pt(86, 38, 86, 26.0, ang)
            els.append(line(p1[0], p1[1], p2[0], p2[1], stroke=p["stroke"], sw=1.1, role="detail"))
        # Duplex passing through central lumen
        els.append(line(79, 36, 93, 36, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(79, 41, 93, 41, stroke=p["shade"], sw=1.35, role="contour"))
    elif feature == "pol_epsilon":
        els.append(ellipse(76, 48, 13, 10, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(82, 46, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif feature == "rpa":
        # RPA heterotrimer beads coating exposed ssDNA
        for rx, ry in [(72, 48), (84, 42), (96, 42), (76, 82), (90, 86)]:
            els.append(ellipse(rx, ry, 5.2, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif feature == "stalled":
        # Bulky lesion block stalling the fork + reversal arrow
        els.append(polygon(regular_polygon_pts(64, 60, 8, 5, -90), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 48 44 C 40 36 32 36 24 44", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(_arrow_head(23, 45, 135, 5.0, p["shade"], p["stroke"]))
    elif feature == "ligase":
        # Ring-shaped DNA ligase sealing an Okazaki nick
        els.append(path("M 74 74 C 74 64 98 64 98 74 L 98 94 C 98 104 74 104 74 94 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(80, 86, 85, 86, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(87, 86, 93, 86, stroke=p["stroke"], sw=1.5, role="contour"))
    elif feature == "primase":
        els.append(ellipse(72, 78, 10, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    elif feature == "origin_bubble":
        # Bidirectional replication bubble: leading + lagging strands at BOTH diverging forks
        els.clear()
        els.extend(_dna_duplex_segment(16, 34, 64, 7, p, n_rungs=3))
        els.extend(_dna_duplex_segment(94, 112, 64, 7, p, n_rungs=3))
        els.append(path("M 34 60.5 C 46 34 82 34 94 60.5", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 34 67.5 C 46 94 82 94 94 67.5", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Upper-left leading (5'->3' left) + upper-right Okazaki fragments (5'->3' left)
        els.append(path("M 64 46 C 54 46 47 50 43 55", fill="none", stroke=p["shade"], sw=1.35, role="contour"))
        els.append(_arrow_head(42, 56, 145, 4.5, p["shade"], p["stroke"]))
        els.append(line(69, 46, 79, 49, stroke=p["base"], sw=1.3, role="contour"))
        # Lower-right leading (5'->3' right) + lower-left Okazaki fragments (5'->3' right)
        els.append(path("M 64 82 C 74 82 81 78 85 73", fill="none", stroke=p["shade"], sw=1.35, role="contour"))
        els.append(_arrow_head(86, 72, -35, 4.5, p["shade"], p["stroke"]))
        els.append(line(49, 79, 59, 82, stroke=p["base"], sw=1.3, role="contour"))
    return els


def render_dna_topology(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """7. Non-B DNA & topological structures: G4, Z-DNA, A-DNA, cruciform, supercoil, catenane, R-loop, Topo I/II."""
    els: List[str] = []
    mode = cfg.get("mode", "g_quadruplex")

    if mode == "g_quadruplex":
        # Back vertical G-tract backbone pillar behind the 3 G-tetrad planes
        els.append(line(64, 29, 64, 82, stroke=p["base"], sw=1.25, role="detail"))
        # Three stacked planar G-tetrad parallelograms with 4 Hoogsteen-paired guanines each
        for y in (42, 62, 82):
            pts = [(38, y), (64, y - 9), (90, y), (64, y + 9)]
            els.append(polygon(pts, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            for gx, gy in [(48, y), (64, y - 5), (80, y), (64, y + 5)]:
                els.append(circle(gx, gy, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Two central monovalent K+/Na+ cations coordinated between G-tetrad planes
        els.append(circle(64, 52, 3.6, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 72, 3.6, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Left, right, and front G-tract backbone pillars + connecting propeller/lateral loops
        els.append(path("M 38 30 L 38 92 C 38 102 48 102 48 92", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 90 96 L 90 36 C 90 26 80 26 80 36", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 64 51 L 64 95 C 64 103 76 103 76 94", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    elif mode == "cruciform":
        # 4-way DNA cruciform with B-DNA flanking arms + upper & lower stem-loops
        els.extend(_dna_duplex_segment(18, 56, 64, 8, p, n_rungs=4))
        els.extend(_dna_duplex_segment(72, 110, 64, 8, p, n_rungs=4))
        els.append(path("M 58 60 L 58 30 C 58 20 70 20 70 30 L 70 60", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 58 68 L 58 98 C 58 108 70 108 70 98 L 70 68", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for y in (34, 42, 50, 78, 86, 94):
            els.append(line(58, y, 70, y, stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "supercoil":
        # Plectonemic interwound supercoiled plasmid with true over/under strand breaks at every node
        positive = bool(cfg.get("twist_arrow"))
        # Left and right apical hairpin loops of the closed plasmid
        els.append(path("M 34 50 C 16 42 16 86 34 78", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 94 50 C 112 42 112 86 94 78", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Interwound plectonemic crossovers at x=42, x=64, x=86 with clean 3.5px under-breaks
        # Over-strand passes continuously; under-strand stops short on both sides of the crossing
        if not positive:
            # Right-handed plectoneme (negative supercoil): down-right strands OVER, up-right strands UNDER
            els.append(path("M 34 50 C 42 54 44 74 53 78 M 53 50 C 62 50 66 78 75 78 M 75 50 C 84 50 86 74 94 78",
                            fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(path("M 34 78 C 38 76 40 72 41 68 M 45 59 C 47 54 50 50 53 50 "
                            "M 53 78 C 57 78 60 73 62 68 M 66 59 C 68 54 71 50 75 50 "
                            "M 75 78 C 79 78 82 73 84 68 M 88 59 C 90 54 92 52 94 50",
                            fill="none", stroke=p["base"], sw=1.45, role="contour"))
        else:
            # Left-handed plectoneme (positive supercoil): up-right strands OVER, down-right strands UNDER
            els.append(path("M 34 78 C 42 74 44 54 53 50 M 53 78 C 62 78 66 50 75 50 M 75 78 C 84 78 86 54 94 50",
                            fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(path("M 34 50 C 38 52 40 56 41 60 M 45 69 C 47 74 50 78 53 78 "
                            "M 53 50 C 57 50 60 55 62 60 M 66 69 C 68 74 71 78 75 78 "
                            "M 75 50 C 79 50 82 55 84 60 M 88 69 C 90 74 92 76 94 78",
                            fill="none", stroke=p["base"], sw=1.45, role="contour"))
        # Apical loop base-pair accent ticks & writhe axis guides
        els.append(path("M 24 58 L 28 60 M 24 70 L 28 68 M 104 58 L 100 60 M 104 70 L 100 68",
                        fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        for cx in (43, 64, 85):
            els.append(circle(cx, 64, 2.2, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        if positive:
            els.append(path("M 54 26 C 60 20 68 20 74 26", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
            els.append(_arrow_head(76, 27, 35, 4.8, p["shade"], p["stroke"]))
    elif mode == "catenane":
        # Two topologically interlocked DNA rings (Hopf link) with genuine over/under strand breaks
        # Left ring full back/base + right ring with break at top crossing (left OVER right)
        els.append(circle(50, 64, 23, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(50, 64, 18.5, fill="none", stroke=p["base"], sw=1.2, role="detail"))
        # Right ring drawn as arc leaving gap at top intersection (~64, 46) and passing OVER at bottom (~64, 82)
        els.append(path("M 68 43 A 23 23 0 1 1 58 46", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(path("M 68 48 A 18.5 18.5 0 1 1 61 50", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        # Over-bridge white mask + right-ring continuous arc at bottom crossing
        els.append(path("M 59 79 A 23 23 0 0 0 70 86", fill="none", stroke=WHITE_LUMEN, sw=1.8, role="detail"))
        els.append(path("M 59 79 A 23 23 0 0 0 70 86", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(line(27, 64, 32, 64, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(96, 64, 101, 64, stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "z_dna":
        # Genuinely LEFT-HANDED Z-DNA helix with zigzag phosphate backbone (visibly opposite handedness to B-DNA!)
        els.extend(bdna_helix(
            18, 64, 110, 64,
            amp=12.0,
            turns=2.5,
            p=p,
            phase0_deg=-85.0,
            groove_deg=170.0,
            left_handed=True,
            zigzag=0.15,
            n_rungs=14,
            sw=1.5,
        ))
        # Left-handed helical twist arrow & subtle backbone zigzag corner markers
        els.append(path("M 74 30 C 66 24 58 24 52 30", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
        els.append(_arrow_head(50, 31, 145, 4.6, p["shade"], p["stroke"]))
        els.append(circle(36, 52, 2.3, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(92, 76, 2.3, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif mode == "a_dna":
        # Compact right-handed A-DNA: wider diameter, narrower deep major groove, tilted (~20 deg) base pairs, hollow central axis
        els.extend(bdna_helix(
            20, 64, 108, 64,
            amp=15.5,
            turns=3.0,
            p=p,
            phase0_deg=-55.0,
            groove_deg=110.0,
            left_handed=False,
            zigzag=0.0,
            n_rungs=0,
            sw=1.5,
        ))
        # Tilted base-pair rungs (~20 deg inclination characteristic of A-DNA)
        rung_cmds: List[str] = []
        dphi = math.radians(110.0)
        phi0 = math.radians(-55.0)
        for k in range(14):
            u = (k + 0.5) / 14.0
            phi = 2.0 * math.pi * 3.0 * u + phi0
            x_base = 20.0 + u * 88.0
            y1 = 64.0 + 15.5 * math.sin(phi)
            y2 = 64.0 + 15.5 * math.sin(phi + dphi)
            if abs(y2 - y1) >= 3.0:
                tilt_dx = 0.28 * (y2 - y1)
                rung_cmds.append(f"M {fmt(x_base - tilt_dx * 0.5)} {fmt(y1)} L {fmt(x_base + tilt_dx * 0.5)} {fmt(y2)}")
        els.append(path(" ".join(rung_cmds), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        # Hollow central axial channel characteristic of A-DNA
        els.append(line(20, 64, 108, 64, stroke=p["tint"], sw=1.3, role="detail", dash="3 2"))
        # Right-handed twist indicator arrow
        els.append(path("M 54 28 C 60 22 68 22 74 28", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
        els.append(_arrow_head(76, 29, 35, 4.6, p["shade"], p["stroke"]))
    elif mode == "r_loop":
        # dsDNA with displaced ssDNA loop above and RNA:DNA hybrid below
        els.extend(_dna_duplex_segment(16, 38, 66, 8, p, n_rungs=3))
        els.extend(_dna_duplex_segment(90, 112, 66, 8, p, n_rungs=3))
        els.append(path("M 38 62 C 48 30 80 30 90 62", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 38 70 C 52 76 76 76 90 70", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Invading RNA strand with free 5' tail
        els.append(path("M 26 94 C 36 88 42 74 44 68 C 56 71 72 71 84 68", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        for rx in (48, 56, 64, 72, 80):
            els.append(line(rx, 69, rx, 74, stroke=p["shade"], sw=1.0, role="detail"))
    elif mode == "h_dna":
        # Triple-stranded DNA (triplex) with folded third strand
        els.extend(_dna_duplex_segment(18, 110, 66, 9, p, n_rungs=9))
        els.append(path("M 36 61 C 36 38 92 38 92 61 L 92 52 L 36 52", fill="none", stroke=p["shade"], sw=1.45, role="contour"))
        for rx in (44, 56, 68, 80):
            els.append(line(rx, 52, rx, 61, stroke=p["base"], sw=1.0, role="detail", dash="1.5 1.5"))
    elif mode == "topo1":
        # Topoisomerase I clamping duplex and introducing a single-strand swivel nick
        els.append(ellipse(64, 64, 24, 20, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.extend(_dna_duplex_segment(18, 56, 64, 8, p, n_rungs=4))
        els.extend(_dna_duplex_segment(72, 110, 64, 8, p, n_rungs=4))
        els.append(line(56, 68, 72, 68, stroke=p["stroke"], sw=1.45, role="contour"))
        # Nick gap + swivel arc on top strand
        els.append(path("M 54 44 C 60 34 68 34 74 44", fill="none", stroke=p["shade"], sw=1.25, role="contour"))
        els.append(_arrow_head(75, 45, 50, 4.8, p["shade"], p["stroke"]))
    elif mode == "topo2":
        # Topoisomerase II homodimer gate passing one duplex through another
        els.append(path("M 34 32 C 34 22 94 22 94 32 L 90 54 L 38 54 Z", fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 38 74 L 90 74 L 94 96 C 94 106 34 106 34 96 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # G-segment horizontal, T-segment passing vertically through gate
        els.extend(_dna_duplex_segment(16, 56, 64, 6, p, n_rungs=3))
        els.extend(_dna_duplex_segment(72, 112, 64, 6, p, n_rungs=3))
        els.append(line(64, 24, 64, 104, stroke=p["shade"], sw=1.5, role="contour"))
        els.append(_arrow_head(64, 106, 90, 5.0, p["shade"], p["stroke"]))
    else:
        # i-motif intercalated C-rich tetraplex
        for y in (36, 52, 68, 84):
            els.append(line(44, y, 84, y, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(circle(64, y, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path("M 44 26 L 44 96 C 44 104 54 104 54 96 L 54 32", fill="none", stroke=p["shade"], sw=1.3, role="contour"))
        els.append(path("M 84 102 L 84 32 C 84 24 74 24 74 32 L 74 96", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    return els


def render_dna_break_repair(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """8. DNA lesions (DSB, SSB, ICL, dimer, adduct, mismatch) and repair complexes."""
    els: List[str] = []
    lesion = cfg.get("lesion", "dsb_blunt")
    machinery = cfg.get("machinery", None)

    if lesion == "dsb_blunt":
        els.extend(_dna_duplex_segment(16, 54, 64, 9, p, n_rungs=4))
        els.extend(_dna_duplex_segment(74, 112, 64, 9, p, n_rungs=4))
        # Jagged break burst lines
        els.append(polyline([(61, 48), (65, 56), (60, 64), (66, 72), (62, 80)],
                            fill="none", stroke=p["shade"], sw=1.3, role="contour"))
    elif lesion == "dsb_overhang":
        els.extend(_dna_duplex_segment(16, 52, 64, 9, p, n_rungs=4))
        els.extend(_dna_duplex_segment(76, 112, 64, 9, p, n_rungs=4))
        els.append(line(52, 59.5, 66, 59.5, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(62, 68.5, 76, 68.5, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 56 59.5 L 56 62.5 M 62 59.5 L 62 62.5 M 66 68.5 L 66 65.5 M 72 68.5 L 72 65.5",
                        fill="none", stroke=p["shade"], sw=0.95, role="detail"))
    elif lesion == "ssb_nick":
        els.extend(_dna_duplex_segment(16, 58, 64, 9, p, n_rungs=4))
        els.extend(_dna_duplex_segment(70, 112, 64, 9, p, n_rungs=4))
        els.append(line(58, 68.5, 70, 68.5, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(64, 54), (59, 44), (69, 44)], fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif lesion == "icl":
        # Interstrand crosslink staple connecting both strands
        els.extend(_dna_duplex_segment(16, 112, 64, 10, p, n_rungs=9))
        els.append(rect(57, 56, 14, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(60, 60, 68, 68, stroke=p["tint"], sw=1.1, role="detail"))
        els.append(line(68, 60, 60, 68, stroke=p["tint"], sw=1.1, role="detail"))
    elif lesion == "thymine_dimer":
        # Cyclobutane pyrimidine dimer kink on upper strand
        els.extend(_dna_duplex_segment(16, 48, 66, 9, p, n_rungs=3))
        els.extend(_dna_duplex_segment(80, 112, 66, 9, p, n_rungs=3))
        els.append(path("M 48 61.5 L 56 51 L 72 51 L 80 61.5", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(48, 70.5, 80, 70.5, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(57, 45, 14, 11, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
    elif lesion == "mismatch_bulge":
        els.extend(_dna_duplex_segment(16, 48, 64, 9, p, n_rungs=3))
        els.extend(_dna_duplex_segment(80, 112, 64, 9, p, n_rungs=3))
        els.append(path("M 48 59.5 C 56 46 72 46 80 59.5", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 48 68.5 C 56 82 72 82 80 68.5", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 54, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(64, 74, 4.2, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif lesion == "ner_bubble":
        # Nucleotide excision repair 24-32 nt excision bubble with dual incision wedges
        els.extend(_dna_duplex_segment(16, 36, 64, 8, p, n_rungs=3))
        els.extend(_dna_duplex_segment(92, 112, 64, 8, p, n_rungs=3))
        els.append(path("M 36 60 C 48 40 80 40 92 60", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 36 68 C 48 86 80 86 92 68", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polygon([(64, 40), (58, 30), (70, 30)], fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(_arrow_head(44, 46, 130, 4.5, p["base"], p["stroke"]))
        els.append(_arrow_head(84, 46, 50, 4.5, p["base"], p["stroke"]))
    elif lesion == "abasic":
        els.extend(_dna_duplex_segment(16, 112, 64, 9, p, n_rungs=8))
        els.append(circle(64, 59.5, 5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, data_role="lumen"))
        els.append(line(64, 44, 64, 52, stroke=p["shade"], sw=1.2, role="detail"))
    elif lesion == "resection":
        # 5'->3' end resection leaving a clean 3' ssDNA overhang coated by RAD51 nucleoprotein filament
        els.extend(_dna_duplex_segment(16, 52, 64, 9, p, n_rungs=4))
        # Excised 5' nucleotide fragments drifting away from recessed 5' end
        for nx, ny in [(58, 53), (66, 48), (74, 52)]:
            els.append(circle(nx, ny, 2.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
        # 3' single-stranded overhang with 3' directional arrowhead
        els.append(line(52, 68.5, 108, 68.5, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(_arrow_head(110, 68.5, 0, 4.6, p["shade"], p["stroke"]))
        # Helical RAD51 recombinase monomers coating the 3' ssDNA tail
        for fx in (60, 71, 82, 93):
            els.append(ellipse(fx, 68.5, 5.0, 6.8, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    else:
        # Oxidative/alkylation base adduct lesion (e.g. 8-oxoG, O6-meG) on right-handed B-DNA
        els.extend(_dna_duplex_segment(16, 112, 64, 9, p, n_rungs=8))
        els.append(line(64, 48, 64, 59, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(64, 46, 6.2, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(64, 46, 2.4, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Repair machinery overlay
    if machinery == "ku_ring":
        els.append(rect(44, 51, 13, 26, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(71, 51, 13, 26, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    elif machinery == "dna_pkcs":
        els.append(ellipse(46, 44, 14, 11, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(82, 44, 14, 11, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(60, 44, 68, 44, stroke=p["stroke"], sw=1.2, role="detail", dash="2 2"))
    elif machinery == "parp_trap":
        els.append(path("M 48 48 C 48 26 80 26 80 48 L 74 60 L 54 60 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # PAR chain beads
        for bx, by in [(84, 34), (92, 28), (100, 34), (106, 26)]:
            els.append(circle(bx, by, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif machinery == "mrn":
        # MRE11-RAD50-NBS1 coiled-coil tether bridging both ends
        els.append(path("M 48 54 C 48 22 80 22 80 54", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 28, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(48, 54, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(80, 54, 6.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    elif machinery == "brca":
        els.append(path("M 36 38 C 46 24 82 24 92 38 C 92 48 78 52 64 52 C 50 52 36 48 36 38 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        for bx in (48, 64, 80):
            els.append(circle(bx, 39, 4.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif machinery == "mmr_clamp":
        els.append(ellipse(64, 64, 18, 22, fill="none", stroke=p["base"], sw=1.5, role="contour"))
        els.append(circle(64, 34, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    elif machinery == "ber_enzyme":
        els.append(path("M 50 48 C 50 28 78 28 78 48 C 78 56 70 58 64 54 C 58 58 50 56 50 48 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    elif machinery == "fanc":
        # Fanconi core ring around crosslink
        els.append(circle(64, 64, 22, fill="none", stroke=p["base"], sw=1.45, role="contour"))
        for ang in (0, 60, 120, 180, 240, 300):
            fx, fy = _rot_pt(64, 64, 64, 42, ang)
            els.append(circle(fx, fy, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_holliday_junction(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """9. Holliday junction, branch migration, resolvase, D-loop invasion, double HJ."""
    els: List[str] = []
    mode = cfg.get("mode", "open_x")

    if mode == "open_x":
        # 4-way symmetric planar Holliday junction with antiparallel 5'->3' strands
        els.append(path("M 20 58 L 54 58 C 58 58 58 54 58 50 L 58 20", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 70 20 L 70 50 C 70 54 74 58 78 58 L 108 58", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(path("M 108 70 L 78 70 C 74 70 70 74 70 78 L 70 108", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 58 108 L 58 78 C 58 74 54 70 50 70 L 20 70", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        # Antiparallel 3'-end arrowheads on all 4 arms
        els.append(_arrow_head(58, 18, -90, 4.2, p["stroke"], p["stroke"]))
        els.append(_arrow_head(110, 58, 0, 4.2, p["shade"], p["stroke"]))
        els.append(_arrow_head(70, 110, 90, 4.2, p["stroke"], p["stroke"]))
        els.append(_arrow_head(18, 70, 180, 4.2, p["shade"], p["stroke"]))
        # Rungs on all 4 arms (batched cleanly)
        rungs = [f"M {x} 58 L {x} 70" for x in (28, 38, 48, 80, 90, 100)] + [
            f"M 58 {y} L 70 {y}" for y in (28, 38, 48, 80, 90, 100)
        ]
        els.append(path(" ".join(rungs), fill="none", stroke=p["base"], sw=0.95, role="detail"))
        if cfg.get("resolvase"):
            els.append(circle(64, 64, 11, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(line(52, 52, 76, 76, stroke=p["shade"], sw=1.2, role="detail", dash="2.5 2"))
        if cfg.get("migrate"):
            els.append(path("M 42 42 C 54 34 74 34 86 42", fill="none", stroke=p["base"], sw=1.25, role="contour"))
            els.append(_arrow_head(88, 43, 30, 4.8, p["base"], p["stroke"]))
    elif mode == "double_hj":
        # Double Holliday junction (two antiparallel crossovers with over/under breaks linking homologous B-DNA duplexes)
        els.extend(_dna_duplex_segment(16, 44, 46, 7, p, n_rungs=3))
        els.extend(_dna_duplex_segment(84, 112, 46, 7, p, n_rungs=3))
        els.extend(_dna_duplex_segment(16, 44, 82, 7, p, n_rungs=3))
        els.extend(_dna_duplex_segment(84, 112, 82, 7, p, n_rungs=3))
        # Crossover 1 & 2 with clean over/under strand breaks
        els.append(path("M 44 49.5 L 54 78.5 M 74 49.5 L 84 78.5", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 44 78.5 L 47.6 68 M 50.4 60 L 54 49.5 M 74 78.5 L 77.6 68 M 80.4 60 L 84 49.5",
                        fill="none", stroke=p["shade"], sw=1.45, role="contour"))
        els.append(line(44, 42.5, 84, 42.5, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(54, 49.5, 74, 49.5, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(54, 78.5, 74, 78.5, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(44, 85.5, 84, 85.5, stroke=p["stroke"], sw=1.45, role="contour"))
    else:
        # D-loop strand invasion during homologous recombination
        els.extend(_dna_duplex_segment(16, 40, 62, 8, p, n_rungs=3))
        els.extend(_dna_duplex_segment(88, 112, 62, 8, p, n_rungs=3))
        els.append(path("M 40 58 C 50 32 78 32 88 58", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 40 66 C 54 70 74 70 88 66", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Invading 3' strand from lower donor duplex
        els.append(path("M 20 92 L 42 92 C 48 92 48 64 56 64 L 78 64", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(_arrow_head(80, 64, 0, 5.2, p["shade"], p["stroke"]))
        for rx in (56, 64, 72):
            els.append(line(rx, 64, rx, 69, stroke=p["shade"], sw=1.0, role="detail"))
    return els


def render_rna_polymerase(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """10. RNA Polymerase II/I/III crab-claw complex, initiation, elongation, pausing, CTD, Mediator."""
    els: List[str] = []
    variant = cfg.get("variant", "elongation")

    # DNA duplex with central transcription bubble
    els.extend(_dna_duplex_segment(16, 44, 72, 7.5, p, n_rungs=3))
    els.extend(_dna_duplex_segment(84, 112, 72, 7.5, p, n_rungs=3))
    els.append(path("M 44 68.2 C 54 56 74 56 84 68.2", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(path("M 44 75.8 C 54 84 74 84 84 75.8", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Crab-claw Pol core body
    els.append(path(
        "M 38 66 C 36 42 52 34 68 36 C 84 38 92 50 90 66 C 88 86 78 96 62 96 C 46 96 40 84 38 66 Z",
        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour",
    ))
    # Active-site inner cleft arc
    els.append(path("M 48 56 C 56 48 72 48 80 56", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(circle(64, 72, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Nascent RNA emerging to upper-left
    if variant != "preinitiation":
        els.append(path("M 62 70 C 54 68 42 58 34 46 C 28 38 22 36 18 32",
                        fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(circle(18, 32, 3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))

    if variant == "ctd_tail":
        # Phosphorylated CTD tail waving off back of Pol II
        els.append(path("M 42 46 C 32 34 26 24 40 22 C 52 20 56 26 64 24",
                        fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        for px, py in [(34, 28), (46, 22), (58, 24)]:
            els.extend(_mark_glyph(px, py, "ph", p, r=3.2))
    elif variant == "mediator":
        # Large multi-lobed Mediator coactivator sitting atop Pol II
        els.append(path("M 36 34 C 36 18 92 18 92 34 C 92 42 78 44 64 40 C 50 44 36 42 36 34 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        for mx in (48, 64, 80):
            els.append(circle(mx, 29, 4.5, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif variant == "pausing":
        # NELF/DSIF pausing clamp gripping the front edge
        els.append(rect(84, 52, 12, 34, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(90, 58, 90, 80, stroke=p["tint"], sw=1.2, role="detail"))
    elif variant == "preinitiation":
        # Upstream GTFs (TFIID/TFIIB/TFIIH) docked on TATA box
        els.append(rect(22, 66, 14, 12, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(32, 54, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(48, 42, 7.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    elif variant == "termination":
        # Rho/torpedo exonuclease chasing nascent RNA + terminator hairpin
        els.append(path("M 32 42 L 32 24 C 32 18 42 18 42 24 L 42 42", fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        els.append(circle(24, 48, 7.0, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
    elif variant == "elongation":
        els.append(line(86, 48, 104, 48, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(_arrow_head(106, 48, 0, 5.5, p["shade"], p["stroke"]))
    return els


def render_transcription_locus(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """11. Promoter/enhancer elements, TATA box, pioneer factor, transcription factory, bidirectional TSS."""
    els: List[str] = []
    mode = cfg.get("mode", "promoter_tss")

    if mode == "promoter_tss":
        els.extend(_dna_duplex_segment(16, 112, 76, 7, p, n_rungs=9))
        # TATA box
        els.append(rect(28, 71, 20, 10, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Bent TSS arrow
        els.append(polyline([(62, 72), (62, 42), (96, 42)], fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(_arrow_head(98, 42, 0, 6.5, p["shade"], p["stroke"]))
        # TF dimer docked above TATA
        els.append(ellipse(38, 56, 10, 7, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    elif mode == "pioneer_factor":
        # Pioneer TF wedging directly onto a wrapped nucleosome
        els.extend(_dna_duplex_segment(16, 112, 74, 6, p, n_rungs=8))
        els.extend(_nucleosome_mini(64, 70, 18, p, fill_core=p["tint"]))
        els.append(polygon([(48, 32), (64, 22), (80, 32), (72, 54), (56, 54)],
                           fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(64, 28, 64, 48, stroke=p["tint"], sw=1.1, role="detail"))
    elif mode == "factory":
        # Central transcription factory hub with 3 radiating chromatin loops
        els.append(circle(64, 64, 18, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for ang in (-90, 30, 150):
            px, py = _rot_pt(64, 64, 64, 56, ang)
            els.append(circle(px, py, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
            lx, ly = _rot_pt(64, 64, 64, 22, ang)
            c1 = _rot_pt(64, 64, 42, 24, ang)
            c2 = _rot_pt(64, 64, 86, 24, ang)
            els.append(path(f"M {fmt(px)} {fmt(py)} C {fmt(c1[0])} {fmt(c1[1])} {fmt(c2[0])} {fmt(c2[1])} {fmt(px)} {fmt(py)}",
                            fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 64, 6.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 12.0, fill="none", stroke=p["base"], sw=0.95, role="detail"))
    elif mode == "bidirectional":
        els.extend(_dna_duplex_segment(16, 112, 74, 7, p, n_rungs=9))
        els.append(rect(52, 69, 24, 10, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Sense & antisense TSS arrows
        els.append(polyline([(72, 69), (72, 42), (102, 42)], fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(_arrow_head(104, 42, 0, 5.5, p["shade"], p["stroke"]))
        els.append(polyline([(56, 69), (56, 48), (26, 48)], fill="none", stroke=p["shade"], sw=1.45, role="contour"))
        els.append(_arrow_head(24, 48, 180, 5.5, p["base"], p["stroke"]))
    elif mode == "enhanceosome":
        # Curved DNA with cooperative array of 4 TF lobes
        els.append(path("M 18 82 Q 64 62 110 82", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 18 88 Q 64 68 110 88", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        for i, (tx, ty) in enumerate([(34, 60), (54, 52), (74, 52), (94, 60)]):
            els.append(ellipse(tx, ty, 9.5, 13, fill=p["tint"] if i % 2 == 0 else p["base"],
                               stroke=p["stroke"], sw=1.3, role="contour"))
            els.append(line(tx, ty + 13, tx, ty + 20, stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # Cleavage & polyadenylation complex on nascent mRNA
        els.append(path("M 18 64 L 84 64", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(58, 52, 16, 12, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(74, 64, 8, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Poly-A tail pearls
        for ax in (86, 94, 102, 110):
            els.append(circle(ax, 64, 3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(24, 59, 14, 10, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(58, 44, 58, 60, stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_spliceosome(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """12. Spliceosome (U1-U6 snRNPs), intron lariat, exon skipping, alternative splicing, EJC."""
    els: List[str] = []
    mode = cfg.get("mode", "active_spliceosome")

    if mode == "active_spliceosome":
        # Two exon boxes joined by arching intron loop + snRNP spheres
        els.append(rect(16, 74, 24, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(88, 74, 24, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 40 81 C 42 28 86 28 88 81", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        for sx, sy, sr, fc in [(44, 64, 7.5, p["tint"]), (84, 64, 7.5, p["tint"]),
                               (64, 46, 10.0, p["shade"]), (54, 34, 6.5, p["base"]), (74, 34, 6.5, p["base"])]:
            els.append(circle(sx, sy, sr, fill=fc, stroke=p["stroke"], sw=1.2, role="contour"))
    elif mode == "lariat":
        # Excised intron lariat loop + ligated exons below
        els.append(path("M 46 44 C 46 20 82 20 82 44 C 82 62 56 62 56 48 L 56 66",
                        fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(circle(56, 48, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Ligated exons
        els.append(rect(22, 82, 40, 14, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(66, 82, 40, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(62, 89, 66, 89, stroke=p["stroke"], sw=1.5, role="contour"))
        # Exon seam ticks & lariat branch detail
        for ex in (34, 48, 78, 92):
            els.append(line(ex, 84, ex, 94, stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "exon_skipping":
        # Three exons with arc skipping middle exon
        els.append(line(18, 74, 110, 74, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(18, 66, 22, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(53, 66, 22, 16, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(rect(88, 66, 22, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Skip arc above
        els.append(path("M 29 66 C 42 30 86 30 99 66", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        # Include arcs dashed below
        els.append(path("M 29 82 Q 46 98 64 82", fill="none", stroke=p["stroke"], sw=1.1, role="detail", dash="2.5 2"))
        els.append(path("M 64 82 Q 82 98 99 82", fill="none", stroke=p["stroke"], sw=1.1, role="detail", dash="2.5 2"))
        els.append(circle(64, 74, 3.0, fill=p["stroke"], stroke="none"))
        els.append(circle(29, 74, 3.0, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif mode == "mutually_exclusive":
        els.append(line(18, 64, 110, 64, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(18, 57, 16, 14, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(44, 57, 16, 14, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(68, 57, 16, 14, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(94, 57, 16, 14, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 26 57 Q 39 34 52 57 Q 77 30 102 57", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 26 71 Q 51 98 76 71 Q 89 94 102 71", fill="none", stroke=p["shade"], sw=1.3, role="contour"))
        els.append(circle(52, 64, 2.8, fill=p["stroke"], stroke="none"))
        els.append(circle(76, 64, 2.8, fill=p["tint"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif mode == "intron_retention":
        els.append(rect(18, 56, 26, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(44, 59, 40, 10, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(84, 56, 26, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        for rx in (52, 60, 68, 76):
            els.append(line(rx, 59, rx, 69, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(26, 58, 26, 70, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(102, 58, 102, 70, stroke=p["tint"], sw=1.0, role="detail"))
    else:
        # Exon junction complex (EJC) perched 20-24 nt upstream of splice junction
        els.append(rect(18, 70, 44, 14, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(66, 70, 44, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(62, 77, 66, 77, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(48, 54, 14, 10, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(42, 54, 4, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(54, 54, 4, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(48, 64, 48, 70, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(64, 65, 64, 88, stroke=p["shade"], sw=1.0, role="detail", dash="2 2"))
    return els


def render_rna_structure(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """13. Structured/modified RNAs: mRNA cap/poly-A, circRNA, lncRNA, riboswitch, ribozyme, m6A, ADAR, snoRNA."""
    els: List[str] = []
    mode = cfg.get("mode", "mrna_cap_polya")

    if mode == "mrna_cap_polya":
        # 5' m7G cap hexagon + 5'UTR + ORF box + 3'UTR + poly-A beads
        els.append(polygon(regular_polygon_pts(24, 64, 7.5, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(31.5, 64, 42, 64, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(42, 55, 38, 18, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(80, 64, 90, 64, stroke=p["stroke"], sw=1.45, role="contour"))
        for ax in (94, 101, 108):
            els.append(circle(ax, 64, 3.2, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(52, 57, 52, 71, stroke=p["base"], sw=1.0, role="detail"))
        els.append(line(70, 57, 70, 71, stroke=p["base"], sw=1.0, role="detail"))
        if cfg.get("m6a_marks"):
            for mx in (52, 64, 74):
                els.append(line(mx, 55, mx, 44, stroke=p["stroke"], sw=1.0, role="detail"))
                els.extend(_mark_glyph(mx, 39, "ub", p, r=3.5))
    elif mode == "circ_rna":
        # Single-stranded covalently closed circular RNA with inward base ticks & back-splice junction
        els.append(circle(64, 64, 27, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        ticks = []
        for ang in range(0, 360, 30):
            p1 = _rot_pt(64, 64, 64, 37, ang)
            p2 = _rot_pt(64, 64, 64, 42, ang)
            ticks.append(f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p2[0])} {fmt(p2[1])}")
        els.append(path(" ".join(ticks), fill="none", stroke=p["base"], sw=1.05, role="detail"))
        # Back-splice junction diamond at top flanked by exon-exon junction beads
        els.extend(_mark_glyph(64, 37, "hmc", p, r=4.8))
        els.append(circle(54, 39, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(74, 39, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        if cfg.get("sponges"):
            for ang in (45, 165, 285):
                sx, sy = _rot_pt(64, 64, 64, 29, ang)
                els.append(circle(sx, sy, 4.8, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        else:
            els.append(circle(64, 64, 12, fill=p["tint"], stroke=p["base"], sw=1.0, role="detail"))
            els.append(circle(64, 64, 6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, data_role="lumen"))
    elif mode == "lnc_rna":
        # Multi-domain folded lncRNA scaffold with 3 stem-loops + protein partner spheres
        els.append(path(
            "M 20 88 L 40 88 L 40 50 C 40 34 52 34 52 50 L 52 74 L 64 74 L 64 36 C 64 20 76 20 76 36 L 76 74 L 88 74 L 88 52 C 88 38 100 38 100 52 L 100 88 L 110 88",
            fill="none", stroke=p["stroke"], sw=1.45, role="contour",
        ))
        for x, y1, y2 in [(46, 52, 70), (70, 38, 66), (94, 54, 72)]:
            for yy in range(y1, y2, 7):
                els.append(line(x - 5, yy, x + 5, yy, stroke=p["base"], sw=0.95, role="detail"))
        els.append(circle(70, 26, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(46, 40, 6.0, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    elif mode == "riboswitch":
        # Aptamer sensing pocket binding a small metabolite ligand + expression hairpin
        els.append(path("M 20 82 L 38 82 L 38 48 C 38 28 66 28 66 48 L 66 82 L 84 82 L 84 44 C 84 32 98 32 98 44 L 98 82 L 110 82",
                        fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # Metabolite ligand docked inside aptamer pocket
        els.append(polygon(regular_polygon_pts(52, 46, 8.5, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        for y in (50, 58, 66, 74):
            els.append(line(85, y, 97, y, stroke=p["base"], sw=0.95, role="detail"))
        els.append(line(39, 64, 65, 64, stroke=p["base"], sw=0.95, role="detail"))
        els.append(line(39, 72, 65, 72, stroke=p["base"], sw=0.95, role="detail"))
    elif mode == "ribozyme":
        # Hammerhead three-way catalytic RNA junction with cleavage scissor wedge
        els.append(circle(64, 64, 13, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        for ang in (-90, 30, 150):
            p1 = _rot_pt(64, 64, 60, 52, ang)
            p2 = _rot_pt(64, 64, 60, 24, ang)
            p3 = _rot_pt(64, 64, 68, 24, ang)
            p4 = _rot_pt(64, 64, 68, 52, ang)
            els.append(path(f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(p2[0])} {fmt(p2[1])} "
                            f"C {fmt(p2[0])} {fmt(p2[1])} {fmt(p3[0])} {fmt(p3[1])} {fmt(p3[0])} {fmt(p3[1])} "
                            f"L {fmt(p4[0])} {fmt(p4[1])}",
                            fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
            m = _rot_pt(64, 64, 64, 34, ang)
            els.append(circle(m[0], m[1], 3.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(polygon([(64, 58), (58, 69), (70, 69)], fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == "adar_editing":
        # dsRNA stem with A-to-I editing bulge + ADAR homodimer lobes
        els.extend(_dna_duplex_segment(18, 48, 64, 8, p, n_rungs=4))
        els.extend(_dna_duplex_segment(80, 110, 64, 8, p, n_rungs=4))
        els.append(path("M 48 60 C 56 48 72 48 80 60", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 48 68 C 56 80 72 80 80 68", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(54, 42, 13, 10, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(74, 42, 13, 10, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 56, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == "pseudoknot":
        # RNA pseudoknot with crossing base-pair stems
        els.append(path("M 18 76 L 38 76 L 38 36 C 38 24 54 24 54 36 L 54 76 L 74 76 L 74 44 C 74 32 90 32 90 44 L 90 76 L 110 76",
                        fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Crossing H-type pairing arcs
        els.append(path("M 46 28 C 60 18 78 24 82 36", fill="none", stroke=p["shade"], sw=1.35, role="contour"))
        for y in (44, 54, 64):
            els.append(line(39, y, 53, y, stroke=p["base"], sw=0.95, role="detail"))
            els.append(line(75, y, 89, y, stroke=p["base"], sw=0.95, role="detail"))
    else:
        # snoRNA C/D or H/ACA box guide hairpin
        els.append(path("M 24 88 L 44 68 L 44 34 C 44 20 84 20 84 34 L 84 68 L 104 88",
                        fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(36, 62, 14, 10, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(78, 62, 14, 10, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        for y in (36, 44, 52):
            els.append(line(46, y, 82, y, stroke=p["base"], sw=1.0, role="detail"))
        els.append(circle(64, 24, 3.5, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(44, 60, 84, 60, stroke=p["base"], sw=1.0, role="detail"))
    return els


def render_small_rna_risc(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """14. miRNA/RISC, siRNA, piRNA, Dicer/Drosha cleavage, ASO gapmer."""
    els: List[str] = []
    mode = cfg.get("mode", "risc_target")

    if mode == "risc_target":
        # Bilobed Argonaute protein clamping guide RNA paired to target mRNA
        els.append(path(
            "M 28 54 C 28 30 46 22 64 22 C 82 22 100 30 100 54 C 100 60 92 60 84 56 C 72 50 56 50 44 56 C 36 60 28 60 28 54 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour",
        ))
        els.append(path(
            "M 34 74 C 46 78 82 78 94 74 C 94 94 82 104 64 104 C 46 104 34 94 34 74 Z",
            fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour",
        ))
        # Target mRNA horizontal
        els.append(line(16, 68, 112, 68, stroke=p["stroke"], sw=1.5, role="contour"))
        # Guide small RNA docked above target
        els.append(path("M 42 58 L 86 58", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(circle(42, 58, 3.0, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Seed base-pair rungs
        for rx in (48, 56, 64, 72, 80):
            els.append(line(rx, 58, rx, 68, stroke=p["stroke"], sw=1.0, role="detail"))
        if cfg.get("cleave"):
            els.append(polygon([(64, 72), (59, 82), (69, 82)], fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == "dicer":
        # Dicer / Drosha RNase III processing pre-miRNA hairpin
        els.append(path("M 26 70 L 72 70 C 96 70 96 42 72 42 L 26 42", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        for rx in (34, 44, 54, 64, 74):
            els.append(line(rx, 42, rx, 70, stroke=p["base"], sw=1.0, role="detail"))
        # Two RNase III catalytic blades cleaving the stem
        els.append(polygon([(64, 24), (56, 38), (72, 38)], fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(64, 88), (56, 74), (72, 74)], fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(36, 86, 14, 9, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
    elif mode == "sirna_duplex":
        # Short 21-nt siRNA duplex with iconic 2-nt 3' overhangs
        els.append(line(26, 56, 102, 56, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(18, 72, 94, 72, stroke=p["shade"], sw=1.5, role="contour"))
        for rx in (32, 42, 52, 62, 72, 82, 92):
            els.append(line(rx, 56, rx, 72, stroke=p["base"], sw=1.05, role="detail"))
        els.append(circle(26, 56, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(94, 72, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # piRNA ping-pong cycle (two Piwi complexes in circular cycle)
        els.append(circle(42, 52, 16, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(86, 76, 16, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 56 42 C 74 36 90 46 90 58", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(_arrow_head(90, 60, 90, 5.0, p["shade"], p["stroke"]))
        els.append(path("M 72 86 C 54 92 38 82 38 70", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(_arrow_head(38, 68, -90, 5.0, p["shade"], p["stroke"]))
        els.append(line(34, 52, 50, 52, stroke=p["shade"], sw=1.4, role="contour"))
        els.append(line(78, 76, 94, 76, stroke=p["tint"], sw=1.4, role="contour"))
    return els


def render_ribosome_complex(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """15. 40S/60S/80S ribosome, polysome, initiation eIF4F, disome collision, NMD, IRES, SRP translocon."""
    els: List[str] = []
    mode = cfg.get("mode", "80s")

    if mode == "80s":
        # Large 60S/50S dome (PTC + exit tunnel) + Small 40S/30S subunit cradling mRNA + 3 distinct E, P, A sites (E<-P<-A)
        els.append(path("M 26 66 C 24 34 42 22 64 22 C 86 22 104 34 102 66 C 88 69 40 69 26 66 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Large-subunit polypeptide exit tunnel from PTC (64,46) out top of 60S
        els.append(path("M 64 46 L 64 23", fill="none", stroke=p["tint"], sw=1.5, role="detail", dash="2.5 2"))
        # Small 40S/30S subunit cradling the mRNA decoding channel
        els.append(path("M 32 74 C 46 72 82 72 96 74 C 96 94 84 104 64 104 C 44 104 32 94 32 74 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # mRNA strand threading 5'->3' through decoding groove (E <- P <- A)
        els.append(line(16, 70, 112, 70, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(_arrow_head(22, 70, 180, 4.2, p["stroke"], p["stroke"]))
        # 3 distinct ribosomal tRNA sites: E (x=47), P (x=64, PTC), A (x=81)
        # E-site: exiting uncharged tRNA
        els.append(path("M 49 68 L 46 50 L 41 50", fill="none", stroke=p["tint"], sw=1.35, role="contour"))
        # P-site: peptidyl-tRNA anchored in peptidyl transferase center
        els.append(path("M 64 68 L 64 48 L 69 48", fill="none", stroke=p["tint"], sw=1.45, role="contour"))
        # A-site: incoming aminoacyl-tRNA with amino acid bead
        els.append(path("M 79 68 L 81 50 L 86 50", fill="none", stroke=p["tint"], sw=1.45, role="contour"))
        els.append(circle(86, 48, 2.7, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        # Nascent polypeptide chain emerging through the 60S exit tunnel
        for bx, by in [(64, 41), (64, 33), (66, 25), (72, 18)]:
            els.append(circle(bx, by, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "40s":
        els.append(path("M 26 62 C 26 42 44 36 64 36 C 84 36 102 42 102 62 C 102 82 86 92 64 92 C 42 92 26 82 26 62 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 40 52 C 52 46 76 46 88 52", fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(line(18, 66, 110, 66, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(52, 66, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(76, 66, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 66, 3.5, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(path("M 42 78 C 54 84 74 84 86 78", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(64, 42, 64, 52, stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "60s":
        els.append(path("M 26 76 C 24 38 42 22 66 22 C 90 22 104 40 102 76 C 92 86 36 86 26 76 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Central polypeptide exit tunnel
        els.append(path("M 64 78 L 64 36", fill="none", stroke=p["tint"], sw=1.5, role="contour", dash="3 2"))
        els.append(circle(64, 58, 7.0, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(path("M 42 44 C 50 38 78 38 86 44", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(46, 60, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(82, 60, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(42, 74, 86, 74, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 34, 3.5, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "polysome":
        # Curved mRNA strand loaded with 3 translating ribosomes
        els.append(path("M 16 74 C 36 52 92 52 112 74", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        for rx, ry, n_beads in [(34, 62, 1), (64, 54, 2), (94, 62, 3)]:
            els.append(path(f"M {fmt(rx - 11)} {fmt(ry - 2)} C {fmt(rx - 11)} {fmt(ry - 16)} {fmt(rx + 11)} {fmt(ry - 16)} {fmt(rx + 11)} {fmt(ry - 2)} Z",
                            fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(ellipse(rx, ry + 5, 9, 5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
            for b in range(n_beads):
                els.append(circle(rx + b * 4, ry - 18 - b * 4, 2.6, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "disome":
        # Two collided ribosomes pressed tightly together on mRNA
        els.append(line(16, 72, 112, 72, stroke=p["stroke"], sw=1.5, role="contour"))
        for rx in (46, 80):
            els.append(path(f"M {fmt(rx - 16)} 68 C {fmt(rx - 16)} 40 {fmt(rx + 16)} 40 {fmt(rx + 16)} 68 Z",
                            fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
            els.append(ellipse(rx, 79, 14, 8, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Collision spark ticks between them
        els.append(line(63, 38, 63, 28, stroke=p["shade"], sw=1.3, role="detail"))
        els.append(line(56, 40, 52, 32, stroke=p["shade"], sw=1.2, role="detail"))
        els.append(line(70, 40, 74, 32, stroke=p["shade"], sw=1.2, role="detail"))
    elif mode == "eif4f_loop":
        # Closed-loop mRNA translation initiation (5' cap-eIF4E-eIF4G-PABP-3' polyA)
        els.append(path("M 42 84 C 18 76 18 28 64 28 C 110 28 110 76 86 84", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(44, 84, 7.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(64, 86, 13, 8, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(84, 84, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(ellipse(64, 36, 14, 10, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 50 28 C 50 18 78 18 78 28 Z", fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        for ax in (92, 98, 104):
            els.append(circle(ax, 78, 2.5, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    elif mode == "srp_translocon":
        # Ribosome docked on authentic ER phospholipid bilayer + Sec61 translocon channel
        els.extend(lipid_bilayer(16, 112, 81, 6.5, p, head_r=1.8, gap_ranges=[(53, 75)], max_heads_per_leaflet=14))
        els.append(rect(54, 70, 20, 22, rx=4, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(61, 70, 6, 22, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, data_role="lumen"))
        # Ribosome above channel
        els.append(path("M 40 52 C 40 26 88 26 88 52 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(64, 59, 20, 8, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Signal peptide threading through Sec61 into ER lumen
        els.append(path("M 64 56 L 64 102 C 64 108 74 108 78 102", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    elif mode == "nmd":
        # Ribosome arrested at premature stop codon upstream of EJC
        els.append(line(16, 72, 112, 72, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(path("M 26 68 C 26 44 58 44 58 68 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(42, 78, 14, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # PTC stop octagon + downstream EJC + UPF1 bridge
        els.append(polygon(regular_polygon_pts(64, 72, 5.5, 8, 22.5), fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(92, 64, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 52 46 C 64 30 82 34 90 52", fill="none", stroke=p["stroke"], sw=1.25, role="detail", dash="2.5 2"))
        els.append(circle(72, 36, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(92, 72, 92, 82, stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # IRES cap-independent folded RNA recruiting 40S subunit
        els.append(path("M 18 78 L 32 78 L 32 42 C 32 28 46 28 46 42 L 46 78 L 110 78", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(76, 68, 18, 12, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 58 56 C 58 34 94 34 94 56 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        for y in (44, 52, 60, 68):
            els.append(line(33, y, 45, y, stroke=p["shade"], sw=1.0, role="detail"))
        els.append(circle(76, 48, 4.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_trna_charging(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """16. Cloverleaf / L-shaped tRNA, wobble pairing, aminoacyl-tRNA synthetase, peptidyl transfer."""
    els: List[str] = []
    mode = cfg.get("mode", "cloverleaf")

    if mode == "cloverleaf":
        # Canonical 2D tRNA cloverleaf: acceptor stem with unpaired 3'-CCA overhang, D-arm (left),
        # anticodon stem-loop (bottom), variable loop (lower-right bulge), and TpsiC arm (right)
        els.append(path(
            "M 58 26 L 58 46 L 46 46 C 32 42 26 52 30 60 C 34 68 44 64 46 60 L 56 60 "
            "L 56 84 C 56 96 72 96 72 84 L 72 68 "
            "C 77 75 84 74 82 66 C 80 63 77 61 75 60 "
            "L 82 60 C 86 66 98 66 100 56 C 102 46 88 42 82 46 L 70 46 L 70 18",
            fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour",
        ))
        # Base-pair rungs in acceptor stem, D-stem, anticodon stem, and TpsiC stem (batched)
        rungs = [
            "M 58 30 L 70 30", "M 58 36 L 70 36", "M 58 42 L 70 42",
            "M 46 46 L 46 60", "M 51 46 L 51 60",
            "M 77 46 L 77 60", "M 82 46 L 82 60",
            "M 56 68 L 72 68", "M 56 74 L 72 74", "M 56 80 L 72 80",
        ]
        els.append(path(" ".join(rungs), fill="none", stroke=p["base"], sw=0.95, role="detail"))
        # 3'-CCA unpaired overhang ticks on upper right acceptor end
        els.append(path("M 70 20 L 74 20 M 70 23 L 74 23", fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        # D-loop and TpsiC-loop signature modified-base markers + 3 anticodon triplet ticks at bottom loop
        els.append(circle(36, 54, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(93, 54, 2.8, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        for ax in (59, 64, 69):
            els.append(line(ax, 93, ax, 97, stroke=p["shade"], sw=1.05, role="detail"))
        if cfg.get("charged"):
            # Amino acid covalently esterified to 3'-CCA terminus
            els.append(circle(70, 17, 5.2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        if cfg.get("codon"):
            els.append(line(24, 104, 104, 104, stroke=p["stroke"], sw=1.5, role="contour"))
            for cx in (58, 64, 70):
                els.append(line(cx, 94, cx, 104, stroke=p["shade"], sw=1.1, role="detail"))
    elif mode == "synthetase":
        # Aminoacyl-tRNA synthetase cradling L-shaped tRNA + amino acid + ATP
        els.append(path("M 22 46 C 22 24 56 20 68 38 C 76 50 76 86 58 98 C 36 108 22 88 22 46 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # L-shaped tRNA docking from right
        els.append(path("M 64 38 L 96 38 L 96 50 L 76 50 L 76 92 L 64 92 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Amino acid hexagon + ATP diamond in active site
        els.append(polygon(regular_polygon_pts(44, 48, 7.0, 6, 0), fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.extend(_mark_glyph(44, 72, "ph", p, r=4.5))
        for y in (58, 68, 78):
            els.append(line(65, y, 75, y, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(82, 39, 82, 49, stroke=p["tint"], sw=1.0, role="detail"))
    else:
        # Wobble pairing zoom (anticodon stem-loop paired to mRNA with offset 3rd base)
        els.append(path("M 48 22 L 48 56 C 48 70 80 70 80 56 L 80 22", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(18, 92, 110, 92, stroke=p["stroke"], sw=1.5, role="contour"))
        # 2 canonical vertical pairs + 1 slanted wobble pair
        els.append(line(54, 68, 54, 92, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(64, 69, 64, 92, stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(74, 68, 82, 92, stroke=p["shade"], sw=1.3, role="contour", dash="2.5 2"))
        els.append(circle(78, 80, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        for y in (32, 42, 52):
            els.append(line(49, y, 79, y, stroke=p["base"], sw=0.95, role="detail"))
    return els


def render_crispr_nuclease(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """17. Cas12a, Cas13, CasX/CasMini, Cascade-Cas3, Dual-sgRNA, HDR donor, CAST, PASTE, Bridge RNA, DdCBE."""
    els: List[str] = []
    mode = cfg.get("mode", "cas12a")

    if mode == "cas12a":
        # Cas12a (Cpf1): bilobed REC/NUC with single RuvC nuclease producing STAGGERED 5' overhang cuts distal to 5' T-rich PAM
        els.append(path("M 30 56 C 30 30 50 22 68 24 C 86 26 98 38 96 56 C 84 52 44 52 30 56 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 34 74 C 46 78 82 78 94 74 C 94 94 80 104 64 104 C 48 104 34 94 34 74 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Flanking B-DNA duplexes + internal R-loop
        els.extend(_dna_duplex_segment(16, 40, 65, 8, p, n_rungs=3))
        els.extend(_dna_duplex_segment(88, 112, 65, 8, p, n_rungs=3))
        # 5' T-rich PAM recognition block upstream (left) of target
        els.append(rect(34, 60, 9, 10, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # R-loop strands
        els.append(path("M 40 61 C 52 54 76 54 88 61", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 40 69 C 52 72 76 72 88 69", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Single crRNA 5' pseudoknot hairpin + spacer paired to target strand
        els.append(path("M 46 65 L 78 65 L 78 36 C 78 30 86 30 86 36 L 86 48",
                        fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        # Single RuvC active pocket + staggered 5' overhang cleavage wedges distal (right) to PAM
        els.append(polygon([(74, 50), (70, 58), (78, 58)], fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(polygon([(86, 80), (82, 72), (90, 72)], fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "cas13":
        # Cas13: targets SINGLE-STRANDED RNA (ssRNA) — NEVER dsDNA — via crRNA guide + collateral ssRNA cleavage
        els.append(ellipse(64, 56, 30, 24, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64, 56, 16, 12, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Single-stranded target RNA (ssRNA)
        els.append(path("M 18 62 C 34 56 94 56 110 62", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        # crRNA guide hairpin pairing to ssRNA target inside Cas13
        els.append(path("M 46 53 L 78 53 L 78 34 C 78 29 85 29 85 34 L 85 43",
                        fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        els.append(path("M 50 53 L 50 59 M 58 53 L 58 58 M 66 53 L 66 58 M 74 53 L 74 59",
                        fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
        # Collateral cleaved ssRNA pieces below
        els.append(path("M 24 96 Q 36 90 48 96", fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        els.append(path("M 56 98 Q 68 92 80 98", fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        els.append(path("M 88 94 Q 98 88 108 94", fill="none", stroke=p["shade"], sw=1.4, role="contour"))
    elif mode == "prime_editor":
        # Prime Editor: Cas9 nickase (nCas9) + fused Reverse Transcriptase (RT) + extended pegRNA (PBS + RT template looping to nicked strand)
        # nCas9 bilobed core
        els.append(path("M 22 56 C 22 36 38 26 56 26 C 72 26 82 36 82 54 C 72 50 38 50 22 56 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 26 74 C 38 78 68 78 78 74 C 78 92 68 100 52 100 C 36 100 26 92 26 74 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Fused Reverse Transcriptase (RT) domain tethered on right
        els.append(ellipse(96, 46, 13, 15, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 78 40 C 82 36 86 36 88 38", fill="none", stroke=p["stroke"], sw=1.15, role="detail", dash="2 2"))
        # B-DNA flanking duplexes + R-loop with nicked non-target strand
        els.extend(_dna_duplex_segment(16, 36, 65, 7.5, p, n_rungs=3))
        els.extend(_dna_duplex_segment(78, 112, 65, 7.5, p, n_rungs=4))
        # Nicked upper non-target strand (nick at x=62) + intact lower target strand
        els.append(path("M 36 61.2 C 44 55 54 55 60 59", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 66 59 C 70 57 74 59 78 61.2", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 36 68.8 C 48 71.5 66 71.5 78 68.8", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        # Extended pegRNA: spacer on target strand -> scaffold hairpin -> 3' extension (RT template + PBS) looping to nicked 3' flap
        els.append(path("M 40 65 L 68 65 L 68 38 C 68 33 75 33 75 38 L 75 48 C 82 54 92 58 88 64 C 82 68 68 62 60 60",
                        fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        els.append(circle(60, 60, 2.4, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "compact_cas":
        # Ultra-compact CasMini / CasX / CasPhi streamlined bilobe with R-loop & blunt DSB 3 bp upstream of PAM
        els.append(ellipse(64, 64, 22, 20, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(ellipse(64, 56, 15, 9, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.extend(_dna_duplex_segment(16, 44, 66, 7, p, n_rungs=3))
        els.extend(_dna_duplex_segment(84, 112, 66, 7, p, n_rungs=3))
        els.append(path("M 44 62.5 C 54 56 74 56 84 62.5", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 44 69.5 C 54 72 74 72 84 69.5", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 50 65 L 78 65 L 78 36 C 78 31 85 31 85 36 L 85 48",
                        fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        # Blunt DSB cleavage ticks 3 bp upstream of PAM
        els.append(line(70, 56, 70, 74, stroke=p["shade"], sw=1.15, role="detail", dash="2 2"))
    elif mode == "cascade_cas3":
        # Type I-E Cascade seahorse (5 stacked Cas7 subunits + Cas3 helicase-nuclease)
        els.extend(_dna_duplex_segment(16, 112, 82, 7, p, n_rungs=8))
        for i, (cx, cy) in enumerate([(42, 64), (50, 50), (62, 38), (76, 36), (88, 44)]):
            els.append(circle(cx, cy, 8.0, fill=p["tint"] if i % 2 == 0 else p["base"],
                              stroke=p["stroke"], sw=1.25, role="contour"))
        # Cas3 shredder lobe at base
        els.append(ellipse(32, 82, 11, 13, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
    elif mode == "dual_sgrna":
        # Two Cas9 effectors excising a central DNA deletion block
        els.extend(_dna_duplex_segment(16, 44, 68, 7, p, n_rungs=3))
        els.extend(_dna_duplex_segment(84, 112, 68, 7, p, n_rungs=3))
        # Excised floating middle segment
        els.extend(_dna_duplex_segment(48, 80, 38, 6, p, n_rungs=3))
        els.append(ellipse(40, 68, 12, 16, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(88, 68, 12, 16, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 48 56 Q 64 46 80 56", fill="none", stroke=p["shade"], sw=1.2, role="detail", dash="2.5 2"))
    elif mode == "hdr_donor":
        # Cas9 DSB + homologous donor template with left/right homology arms & cargo insert
        els.extend(_dna_duplex_segment(16, 54, 78, 7, p, n_rungs=4))
        els.extend(_dna_duplex_segment(74, 112, 78, 7, p, n_rungs=4))
        # Donor template above with central cargo box
        els.append(line(22, 38, 46, 38, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(46, 32, 36, 12, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(82, 38, 106, 38, stroke=p["stroke"], sw=1.5, role="contour"))
        # Homology crossover X-lines
        els.append(line(34, 42, 42, 72, stroke=p["shade"], sw=1.1, role="detail", dash="2 2"))
        els.append(line(42, 42, 34, 72, stroke=p["shade"], sw=1.1, role="detail", dash="2 2"))
        els.append(line(86, 42, 94, 72, stroke=p["shade"], sw=1.1, role="detail", dash="2 2"))
        els.append(line(94, 42, 86, 72, stroke=p["shade"], sw=1.1, role="detail", dash="2 2"))
    elif mode == "cast_transposase":
        # CRISPR-associated transposase inserting a large cargo downstream of target
        els.extend(_dna_duplex_segment(16, 112, 80, 7, p, n_rungs=9))
        els.append(ellipse(38, 66, 14, 12, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Transposase dimer inserting cargo box at x=76
        els.append(circle(70, 56, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(86, 56, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(64, 26, 28, 14, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(78, 40, 78, 72, stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(_arrow_head(78, 74, 90, 5.0, p["shade"], p["stroke"]))
    elif mode == "bridge_rna":
        # IS110 recombinase tetramer + two-loop bridge RNA joining target & donor duplexes
        els.extend(_dna_duplex_segment(18, 110, 34, 6, p, n_rungs=7))
        els.extend(_dna_duplex_segment(18, 110, 94, 6, p, n_rungs=7))
        els.append(ellipse(64, 64, 24, 18, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Two-loop bridge RNA figure-8 inside recombinase
        els.append(circle(54, 64, 8, fill="none", stroke=p["shade"], sw=1.45, role="contour"))
        els.append(circle(74, 64, 8, fill="none", stroke=p["shade"], sw=1.45, role="contour"))
        els.append(line(64, 38, 64, 90, stroke=p["stroke"], sw=1.1, role="detail", dash="2 2"))
    else:
        # Mitochondrial DdCBE: circular mtDNA + paired TALE arrays + split DddA deaminase
        els.append(circle(64, 72, 28, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 72, 23, fill="none", stroke=p["base"], sw=1.25, role="contour"))
        els.append(rect(34, 28, 18, 11, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(76, 28, 18, 11, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M 54 34 A 10 10 0 0 0 64 44 L 64 24 A 10 10 0 0 0 54 34 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M 74 34 A 10 10 0 0 1 64 44 L 64 24 A 10 10 0 0 1 74 34 Z",
                        fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(43, 39, 50, 48, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(85, 39, 78, 48, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 44, 3.2, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_engineered_nuclease(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """18. TALEN, ZFN, Meganuclease, Cre/Flp recombinase tetramer, Transposase dimer."""
    els: List[str] = []
    mode = cfg.get("mode", "talen")

    if mode == "talen":
        els.extend(_dna_duplex_segment(16, 112, 64, 8, p, n_rungs=9))
        # Left & right TALE repeat arrays (stacked vertical blocks)
        for i in range(4):
            els.append(rect(22 + i * 7, 36, 6, 18, rx=1.5, fill=p["tint"] if i % 2 == 0 else p["base"],
                            stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(rect(78 + i * 7, 74, 6, 18, rx=1.5, fill=p["tint"] if i % 2 == 0 else p["base"],
                            stroke=p["stroke"], sw=1.1, role="detail"))
        # Central FokI homodimer cleaving spacer
        els.append(circle(64, 48, 8.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 80, 8.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    elif mode == "zfn":
        els.extend(_dna_duplex_segment(16, 112, 64, 8, p, n_rungs=9))
        # Paired 3-finger zinc finger domes
        for cx in (28, 38, 48):
            els.append(ellipse(cx, 48, 5.2, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        for cx in (80, 90, 100):
            els.append(ellipse(cx, 80, 5.2, 8.5, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 48, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 80, 8.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    elif mode == "meganuclease":
        els.extend(_dna_duplex_segment(16, 112, 68, 8, p, n_rungs=9))
        # Symmetric homing endonuclease saddle straddling a long 22-bp site
        els.append(path("M 30 62 C 30 28 56 26 64 42 C 72 26 98 28 98 62 C 88 56 74 56 64 62 C 54 56 40 56 30 62 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(48, 44, 5.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(80, 44, 5.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # Site-specific recombinase tetramer synapsing two DNA duplexes
        els.extend(_dna_duplex_segment(18, 110, 44, 6, p, n_rungs=7))
        els.extend(_dna_duplex_segment(18, 110, 84, 6, p, n_rungs=7))
        for cx, cy in [(52, 54), (76, 54), (52, 74), (76, 74)]:
            els.append(circle(cx, cy, 10.5, fill=p["tint"] if cx == 52 else p["base"],
                              stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(polygon([(64, 56), (70, 64), (64, 72), (58, 64)], fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_chromosome_karyotype(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """19. Chromosomes, telomere T-loop, telomerase, centromere, translocation, inversion, deletion, ring, karyotype."""
    els: List[str] = []
    mode = cfg.get("mode", "metaphase")

    def _chromatid_pair(cx: float, top: float, bot: float, cen_y: float, w: float,
                        fill_top: str, fill_bot: str) -> List[str]:
        out: List[str] = []
        # Left & right sister chromatids pinched at centromere
        for dx in (-w, w):
            out.append(path(
                f"M {fmt(cx + dx - 4.5)} {fmt(top + 5)} C {fmt(cx + dx - 4.5)} {fmt(top)} {fmt(cx + dx + 4.5)} {fmt(top)} {fmt(cx + dx + 4.5)} {fmt(top + 5)} "
                f"L {fmt(cx + dx + 3.5)} {fmt(cen_y - 3)} L {fmt(cx + dx - 3.5)} {fmt(cen_y - 3)} Z",
                fill=fill_top, stroke=p["stroke"], sw=1.3, role="contour",
            ))
            out.append(path(
                f"M {fmt(cx + dx - 3.5)} {fmt(cen_y + 3)} L {fmt(cx + dx + 3.5)} {fmt(cen_y + 3)} "
                f"L {fmt(cx + dx + 4.5)} {fmt(bot - 5)} C {fmt(cx + dx + 4.5)} {fmt(bot)} {fmt(cx + dx - 4.5)} {fmt(bot)} {fmt(cx + dx - 4.5)} {fmt(bot - 5)} Z",
                fill=fill_bot, stroke=p["stroke"], sw=1.3, role="contour",
            ))
        out.append(ellipse(cx, cen_y, w + 4, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        return out

    if mode == "metaphase":
        els.extend(_chromatid_pair(64, 20, 108, 52, 7.5, p["tint"], p["base"]))
        for y in (32, 42, 66, 80, 94):
            els.append(line(52, y, 61, y, stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(line(67, y, 76, y, stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "telomere_tloop":
        # Double-stranded telomere looping back into a T-loop with shelterin cap
        els.extend(_dna_duplex_segment(16, 52, 64, 8, p, n_rungs=4))
        els.append(circle(78, 64, 26, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(78, 64, 20, fill="none", stroke=p["base"], sw=1.3, role="contour"))
        # Shelterin protein complex at T-loop invasion junction
        for sx, sy in [(52, 56), (52, 72), (62, 44), (62, 84)]:
            els.append(circle(sx, sy, 4.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == "telomerase":
        # Telomerase TERT + TERC RNA template extending 3' telomeric overhang
        els.append(ellipse(64, 54, 28, 22, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.extend(_dna_duplex_segment(16, 52, 74, 8, p, n_rungs=4))
        els.append(line(52, 78, 108, 78, stroke=p["stroke"], sw=1.5, role="contour"))
        # Internal TERC RNA template hairpin
        els.append(path("M 48 64 L 84 64 C 90 64 90 42 78 42 C 66 42 66 56 54 56",
                        fill="none", stroke=p["shade"], sw=1.45, role="contour"))
        for rx in (58, 66, 74, 82):
            els.append(line(rx, 64, rx, 78, stroke=p["base"], sw=1.0, role="detail"))
    elif mode == "centromere":
        # Centromere constriction with outer kinetochore plates & spindle microtubules
        els.extend(_chromatid_pair(64, 22, 106, 64, 8.0, p["tint"], p["tint"]))
        els.append(rect(44, 54, 6, 20, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(78, 54, 6, 20, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        for y in (58, 64, 70):
            els.append(line(18, y, 44, y, stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(line(84, y, 110, y, stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == "translocation":
        # Reciprocal translocation between two non-homologous chromosomes (swapped distal segments)
        els.extend(_chromatid_pair(40, 22, 106, 54, 6.0, p["tint"], p["base"]))
        els.extend(_chromatid_pair(88, 30, 98, 58, 6.0, p["base"], p["tint"]))
        # Swapped tip blocks
        els.append(rect(30, 86, 20, 14, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(78, 82, 20, 12, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M 54 90 Q 64 78 74 88", fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(_arrow_head(75, 89, 30, 4.5, p["shade"], p["stroke"]))
    elif mode == "ring_chromosome":
        # Circular ring chromosome with centromere knob + lost acentric fragments
        els.append(circle(64, 64, 30, fill="none", stroke=p["base"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 22, fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 34, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        for ang in (45, 135, 225, 315):
            p1 = _rot_pt(64, 64, 64, 42, ang)
            p2 = _rot_pt(64, 64, 64, 34, ang)
            els.append(line(p1[0], p1[1], p2[0], p2[1], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(64, 94, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(34, 64, 3.2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "inversion":
        els.extend(_chromatid_pair(64, 20, 108, 50, 7.5, p["tint"], p["base"]))
        # Inverted segment bracket + curved flip arrows
        els.append(rect(52, 62, 24, 24, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M 86 64 C 98 68 98 80 86 84", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(_arrow_head(85, 84, 160, 4.5, p["shade"], p["stroke"]))
        els.append(path("M 42 84 C 30 80 30 68 42 64", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(_arrow_head(43, 64, -20, 4.5, p["shade"], p["stroke"]))
    elif mode == "deletion":
        els.extend(_chromatid_pair(48, 22, 106, 52, 6.5, p["tint"], p["base"]))
        # Deleted excised segment floating to the right
        els.append(rect(82, 68, 16, 20, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(62, 78, 78, 78, stroke=p["stroke"], sw=1.2, role="detail", dash="2 2"))
        els.append(_arrow_head(80, 78, 0, 4.8, p["shade"], p["stroke"]))
    elif mode == "duplication":
        els.extend(_chromatid_pair(64, 18, 110, 44, 7.5, p["tint"], p["base"]))
        els.append(rect(52, 58, 24, 14, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(52, 76, 24, 14, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(56, 65, 72, 65, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(56, 83, 72, 83, stroke=p["tint"], sw=1.0, role="detail"))
    else:
        # Karyotype ideogram array (3 chromosome pairs in ordered rows)
        for idx, (cx, h) in enumerate([(30, 74), (64, 60), (98, 46)]):
            top = 64 - h / 2.0
            bot = 64 + h / 2.0
            els.append(rect(cx - 10, top, 8, h, rx=3.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(rect(cx + 2, top, 8, h, rx=3.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(line(cx - 10, top + h * 0.38, cx - 2, top + h * 0.38, stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(line(cx + 2, top + h * 0.38, cx + 10, top + h * 0.38, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_nuclear_aberration(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """20. ecDNA hubs, micronucleus, chromothripsis, anaphase bridge, FISH break-apart."""
    els: List[str] = []
    mode = cfg.get("mode", "ecdna")

    if mode == "ecdna":
        # Cluster of acentric extrachromosomal circular DNA rings with oncogene segments
        for cx, cy, r in [(44, 48, 16), (82, 46, 15), (62, 82, 17)]:
            els.append(circle(cx, cy, r, fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
            els.append(circle(cx, cy, r - 4.5, fill="none", stroke=p["tint"], sw=1.1, role="detail"))
            # Oncogene arc highlight bead
            els.append(circle(cx + r * 0.7, cy - r * 0.7, 4.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "micronucleus":
        # Primary large nucleus + small micronucleus bud containing a broken chromosome fragment
        els.append(circle(50, 64, 30, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(50, 64, 24, fill="none", stroke=p["base"], sw=1.0, role="detail"))
        els.append(circle(96, 46, 13, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(90, 44, 102, 48, stroke=p["tint"], sw=1.5, role="contour"))
        els.append(line(92, 50, 100, 42, stroke=p["tint"], sw=1.5, role="contour"))
        els.append(circle(44, 58, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(58, 72, 3.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(78, 54, 84, 51, stroke=p["stroke"], sw=1.0, role="detail", dash="2 2"))
    elif mode == "chromothripsis":
        # Shattered chromosome fragments radiating & stitched in scrambled mosaic
        els.append(rect(22, 24, 14, 26, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(44, 32, 16, 14, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(68, 22, 18, 14, rx=2.5, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(92, 34, 14, 20, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Restitched scrambled derivative chromosome below
        els.append(rect(20, 78, 20, 14, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(42, 78, 22, 14, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(66, 78, 18, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(86, 78, 22, 14, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(64, 54, 64, 72, stroke=p["stroke"], sw=1.25, role="detail"))
        els.append(_arrow_head(64, 74, 90, 5.0, p["shade"], p["stroke"]))
    elif mode == "anaphase_bridge":
        # Two separating daughter nuclei connected by a stretched chromatin bridge
        els.append(circle(34, 64, 18, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(94, 64, 18, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(line(52, 61, 76, 61, stroke=p["shade"], sw=1.5, role="contour"))
        els.append(line(52, 67, 76, 67, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(circle(64, 64, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(30, 58, 4.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(38, 70, 3.5, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(98, 58, 4.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(90, 70, 3.5, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        # FISH dual-probe fluorescence signal on interphase nucleus
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(48, 54, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(56, 54, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(78, 46, 6.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(74, 80, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(64, 64, 31, fill="none", stroke=p["base"], sw=0.95, role="detail"))
        els.append(line(52, 54, 78, 46, stroke=p["stroke"], sw=0.95, role="detail", dash="2 2"))
        els.append(line(56, 54, 74, 80, stroke=p["stroke"], sw=0.95, role="detail", dash="2 2"))
    return els


def render_sequencing_library(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """21. Paired-end Y-adapters, UMI barcode, Tn5 tagmentation, circular consensus, protein pore, ATAC, ChIP."""
    els: List[str] = []
    mode = cfg.get("mode", "paired_end")

    if mode == "paired_end":
        # Central dsDNA insert flanked by forked Y-adapters (P5/P7 style schematic)
        els.extend(_dna_duplex_segment(36, 92, 64, 10, p, n_rungs=7))
        # Left Y-adapter fork
        els.append(polyline([(18, 44), (36, 59)], fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(polyline([(18, 84), (36, 69)], fill="none", stroke=p["base"], sw=1.5, role="contour"))
        # Right Y-adapter fork
        els.append(polyline([(92, 59), (110, 44)], fill="none", stroke=p["base"], sw=1.5, role="contour"))
        els.append(polyline([(92, 69), (110, 84)], fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        # Index bars
        els.append(rect(24, 52, 7, 5, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(97, 71, 7, 5, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif mode == "umi_barcode":
        # Segmented barcoded library molecule: Adapter | Index | UMI stripes | Insert | Adapter
        els.append(rect(16, 56, 16, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(34, 56, 18, 16, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # UMI vertical barcode stripes
        for ux in (38, 42, 46, 50):
            els.append(line(ux, 58, ux, 70, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(54, 56, 40, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(96, 56, 16, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    elif mode == "tn5_tagmentation":
        # Dimeric Tn5 transposome loaded with adapters simultaneously cutting & tagging dsDNA
        els.extend(_dna_duplex_segment(16, 112, 74, 8, p, n_rungs=8))
        els.append(circle(52, 52, 13, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(76, 52, 13, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Loaded mosaic-end adapters waving above
        els.append(path("M 44 40 C 38 28 28 26 24 30", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(path("M 84 40 C 90 28 100 26 104 30", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
        els.append(line(64, 62, 64, 84, stroke=p["shade"], sw=1.2, role="detail", dash="2 2"))
    elif mode == "circular_consensus":
        # Dumbbell hairpin-capped dsDNA molecule with rolling polymerase
        els.extend(_dna_duplex_segment(36, 92, 64, 12, p, n_rungs=6))
        els.append(path("M 36 58 C 18 46 18 82 36 70", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 92 58 C 110 46 110 82 92 70", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        # Rolling polymerase sphere + circular read arrow
        els.append(circle(64, 48, 9.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 48 32 C 58 24 70 24 80 32", fill="none", stroke=p["shade"], sw=1.3, role="contour"))
        els.append(_arrow_head(82, 33, 35, 4.8, p["shade"], p["stroke"]))
    elif mode == "protein_pore":
        # Authentic phospholipid bilayer + transmembrane protein pore channel + motor helicase threading ssDNA
        els.extend(lipid_bilayer(16, 112, 69, 6.5, p, head_r=1.8, gap_ranges=[(53, 75)], max_heads_per_leaflet=14))
        # Hourglass protein pore embedded in membrane
        els.append(path("M 46 46 L 82 46 L 74 62 L 74 88 L 54 88 L 54 62 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(60, 46, 8, 42, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, data_role="lumen"))
        # Helicase motor donut atop pore
        els.append(ellipse(64, 38, 12, 6.5, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        # ssDNA threading vertically through pore
        els.append(path("M 64 18 L 64 106", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(_arrow_head(64, 108, 90, 5.0, p["shade"], p["stroke"]))
    else:
        # ChIP / CUT&RUN antibody + magnetic bead pulling down crosslinked chromatin
        els.extend(_dna_duplex_segment(18, 110, 84, 7, p, n_rungs=8))
        els.append(circle(64, 78, 9.5, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Y-shaped antibody
        els.append(polyline([(56, 68), (64, 58), (72, 68)], fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(64, 58, 64, 42, stroke=p["stroke"], sw=1.45, role="contour"))
        # Magnetic capture bead at top
        els.append(circle(64, 30, 11.5, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    return els


def render_viral_transposon_vector(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """22. Lentiviral provirus, AAV ITR, PiggyBac/Sleeping Beauty, Cre-LoxP, Flp-FRT, Tet-On/Off, IRES/2A."""
    els: List[str] = []
    mode = cfg.get("mode", "lentivirus")

    if mode == "lentivirus":
        # 5'LTR | Psi | Promoter arrow | Transgene | WPRE | 3'LTR
        els.append(line(16, 64, 112, 64, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(18, 52, 12, 24, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(98, 52, 12, 24, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(polyline([(38, 64), (38, 44), (50, 44)], fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(_arrow_head(52, 44, 0, 4.5, p["shade"], p["stroke"]))
        els.append(rect(48, 54, 30, 20, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(82, 56, 12, 16, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(24, 54, 24, 74, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(104, 54, 104, 74, stroke=p["tint"], sw=1.0, role="detail"))
    elif mode == "aav_itr":
        # Authentic T-shaped palindromic 5' and 3' AAV ITR hairpins (A-stem + B/B' and C/C' cross-arm loops) flanking ssDNA genome
        els.append(line(36, 64, 92, 64, stroke=p["stroke"], sw=1.5, role="contour"))
        # Left 5' T-shaped hairpin ITR
        els.append(path(
            "M 36 60 L 26 60 L 26 48 C 26 42 18 42 18 48 L 18 80 C 18 86 26 86 26 80 L 26 68 L 36 68",
            fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour",
        ))
        # Right 3' T-shaped hairpin ITR
        els.append(path(
            "M 92 60 L 102 60 L 102 48 C 102 42 110 42 110 48 L 110 80 C 110 86 102 86 102 80 L 102 68 L 92 68",
            fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour",
        ))
        # Base-pair rungs inside both ITR A-stems & cross-arms
        els.append(path(
            "M 30 60 L 30 68 M 34 60 L 34 68 M 19 54 L 25 54 M 19 74 L 25 74 "
            "M 94 60 L 94 68 M 98 60 L 98 68 M 103 54 L 109 54 M 103 74 L 109 74",
            fill="none", stroke=p["base"], sw=0.95, role="detail",
        ))
        els.append(rect(42, 53, 44, 22, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polyline([(46, 53), (46, 40), (60, 40)], fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(_arrow_head(62, 40, 0, 4.5, p["shade"], p["stroke"]))
        els.append(line(54, 55, 54, 73, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(74, 55, 74, 73, stroke=p["tint"], sw=1.0, role="detail"))
    elif mode == "cre_loxp":
        # Two directional LoxP triangles flanking a floxed exon + excision/inversion arc
        els.append(line(16, 70, 112, 70, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon([(26, 60), (40, 70), (26, 80)], fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(88, 60), (102, 70), (88, 80)], fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(48, 60, 32, 20, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 34 54 C 46 28 82 28 94 54", fill="none", stroke=p["base"], sw=1.4, role="contour"))
        els.append(_arrow_head(95, 55, 65, 5.0, p["base"], p["stroke"]))
        els.append(line(56, 62, 56, 78, stroke=p["base"], sw=1.0, role="detail"))
        els.append(line(72, 62, 72, 78, stroke=p["base"], sw=1.0, role="detail"))
    elif mode == "tet_on_off":
        # TRE operator array + rtTA dimer + small doxycycline diamond effector
        els.append(line(16, 78, 112, 78, stroke=p["stroke"], sw=1.5, role="contour"))
        for tx in (26, 40, 54):
            els.append(rect(tx, 72, 10, 12, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(76, 68, 28, 20, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(45, 48, 16, 11, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(_mark_glyph(45, 32, "hmc", p, r=5.0))
        els.append(polyline([(70, 78), (70, 56), (86, 56)], fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(_arrow_head(88, 56, 0, 4.8, p["shade"], p["stroke"]))
    elif mode == "bicistronic":
        # Gene A + IRES hairpin (or 2A peptide slash) + Gene B
        els.append(line(16, 66, 112, 66, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(rect(18, 56, 30, 20, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(80, 56, 30, 20, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        if cfg.get("is_2a"):
            els.append(rect(54, 58, 20, 16, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(line(58, 52, 70, 80, stroke=p["stroke"], sw=1.4, role="contour"))
            els.append(line(28, 58, 28, 74, stroke=p["base"], sw=1.0, role="detail"))
            els.append(line(38, 58, 38, 74, stroke=p["base"], sw=1.0, role="detail"))
            els.append(line(95, 58, 95, 74, stroke=p["tint"], sw=1.0, role="detail"))
        else:
            els.append(path("M 54 66 L 54 40 C 54 28 74 28 74 40 L 74 66", fill="none", stroke=p["shade"], sw=1.5, role="contour"))
            for y in (42, 50, 58):
                els.append(line(56, y, 72, y, stroke=p["base"], sw=1.0, role="detail"))
            els.append(line(33, 58, 33, 74, stroke=p["base"], sw=1.0, role="detail"))
            els.append(line(95, 58, 95, 74, stroke=p["tint"], sw=1.0, role="detail"))
    else:
        # Transposon ITR arrows flanking cargo + transposase circle
        els.append(line(16, 70, 112, 70, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(polygon([(20, 70), (34, 60), (34, 80)], fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(108, 70), (94, 60), (94, 80)], fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(rect(42, 59, 44, 22, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 36, 11, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(64, 47, 64, 58, stroke=p["stroke"], sw=1.1, role="detail", dash="2 2"))
        els.append(line(54, 61, 54, 79, stroke=p["tint"], sw=1.0, role="detail"))
        els.append(line(74, 61, 74, 79, stroke=p["tint"], sw=1.0, role="detail"))
    return els


def render_chromatin_enzyme_complex(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """23. SWI/SNF remodeler, PRC2, PRC1, HAT, HDAC, COMPASS, BET bromodomain, HP1 dimer, CTCF fingers."""
    els: List[str] = []
    mode = cfg.get("mode", "swi_snf")

    if mode == "swi_snf":
        # C-shaped SWI/SNF ATPase remodeler cradling a nucleosome core
        els.append(path(
            "M 42 30 C 20 38 18 86 42 98 C 56 104 78 104 92 92 C 84 82 74 84 64 84 C 46 84 38 74 38 64 C 38 52 46 44 64 44 C 74 44 84 46 92 36 C 78 24 56 24 42 30 Z",
            fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour",
        ))
        els.extend(_nucleosome_mini(70, 64, 15.5, p, fill_core=p["tint"]))
        els.append(circle(30, 64, 5.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(36, 44, 4.0, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(circle(36, 84, 4.0, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(24, 64, 18, 64, stroke=p["stroke"], sw=1.2, role="detail"))
    elif mode == "prc2":
        # Trilobed PRC2 (EZH2 + SUZ12 + EED) writing H3K27me3 onto nucleosome
        els.append(circle(48, 42, 15, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(80, 42, 15, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(circle(64, 62, 14, fill=p["shade"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.extend(_nucleosome_mini(64, 92, 12.5, p, fill_core=p["tint"]))
        els.extend(_mark_glyph(92, 78, "me3", p, r=3.5))
    elif mode == "bet_reader":
        # Twin bromodomain pockets gripping two acetylated histone tails
        els.extend(_dna_duplex_segment(18, 110, 86, 6, p, n_rungs=7))
        els.append(path("M 28 32 C 28 20 56 20 56 32 L 56 56 L 46 56 L 46 46 L 38 46 L 38 56 L 28 56 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 72 32 C 72 20 100 20 100 32 L 100 56 L 90 56 L 90 46 L 82 46 L 82 56 L 72 56 Z",
                        fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(56, 36, 72, 36, stroke=p["stroke"], sw=1.4, role="contour"))
        els.extend(_mark_glyph(42, 62, "ac", p, r=3.5))
        els.extend(_mark_glyph(86, 62, "ac", p, r=3.5))
    elif mode == "hp1_bridge":
        # HP1 chromodomain dimer bridging two H3K9me3-marked nucleosomes
        els.extend(_nucleosome_mini(36, 80, 14, p, fill_core=p["tint"]))
        els.extend(_nucleosome_mini(92, 80, 14, p, fill_core=p["tint"]))
        els.extend(_mark_glyph(36, 56, "me3", p, r=3.4))
        els.extend(_mark_glyph(92, 56, "me3", p, r=3.4))
        els.append(path("M 36 44 C 36 26 92 26 92 44", fill="none", stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(ellipse(54, 34, 11, 8, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(ellipse(74, 34, 11, 8, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    else:
        # CTCF 11-zinc-finger array gripping DNA consensus motif
        els.extend(_dna_duplex_segment(16, 112, 74, 8, p, n_rungs=9))
        for i in range(6):
            cx = 29 + i * 14
            els.append(ellipse(cx, 54, 6.2, 11.5, fill=p["tint"] if i % 2 == 0 else p["base"],
                               stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(path("M 26 42 Q 64 30 102 42", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
    return els


def render_epigenetic_assay_signal(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    """24. Hi-C contact pyramid, ATAC/ChIP peak track, Waddington valley, epigenetic clock, X-inactivation, imprinting."""
    els: List[str] = []
    mode = cfg.get("mode", "hic_pyramid")

    if mode == "hic_pyramid":
        # Triangular Hi-C contact matrix with nested TAD sub-triangles & corner loop dot
        els.append(polygon([(18, 86), (64, 30), (110, 86)], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(polygon([(24, 86), (44, 60), (64, 86)], fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(64, 86), (84, 60), (104, 86)], fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(circle(64, 42, 4.5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.extend(_dna_duplex_segment(18, 110, 98, 5, p, n_rungs=8))
    elif mode == "peak_track":
        # Genomic accessibility / ChIP-seq peak signal track over DNA baseline
        els.append(line(16, 86, 112, 86, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path(
            "M 18 86 L 28 86 C 34 86 38 42 44 42 C 50 42 54 86 60 86 L 68 86 C 74 86 80 28 86 28 C 92 28 98 86 104 86 L 110 86 Z",
            fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour",
        ))
        els.append(path(
            "M 72 86 C 77 86 81 44 86 44 C 91 44 95 86 100 86 Z",
            fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail",
        ))
        els.append(line(18, 98, 110, 98, stroke=p["shade"], sw=1.3, role="contour"))
        for rx in (38, 46, 82, 90):
            els.append(rect(rx, 94, 5, 8, rx=1, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "epigenetic_clock":
        # Circular methylation clock dial with CpG ticks & hands
        els.append(circle(64, 64, 36, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 28, fill=WHITE_LUMEN, stroke=p["base"], sw=1.1, data_role="lumen"))
        for i in range(8):
            ang = i * 45.0
            p1 = _rot_pt(64, 64, 64, 34, ang)
            p2 = _rot_pt(64, 64, 64, 28, ang)
            els.append(line(p1[0], p1[1], p2[0], p2[1], stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(64, 64, 64, 42, stroke=p["stroke"], sw=1.5, role="contour"))
        els.append(line(64, 64, 80, 72, stroke=p["shade"], sw=1.45, role="contour"))
        els.append(circle(64, 64, 4.0, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif mode == "x_inactivation":
        # Active open X chromosome (left) vs condensed Barr body X coated by Xist RNA (right)
        els.append(path("M 26 28 L 52 98 M 52 28 L 26 98", fill="none", stroke=p["base"], sw=1.5, role="contour"))
        els.append(circle(39, 63, 5.0, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Condensed Xist-coated Barr body
        els.append(ellipse(88, 64, 18, 26, fill=p["shade"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 72 52 C 82 44 96 44 104 54 C 94 64 80 62 72 72 C 82 82 96 80 104 74",
                        fill="none", stroke=p["tint"], sw=1.4, role="contour"))
        for cy in (42, 54, 74, 86):
            els.append(line(32, cy, 46, cy, stroke=p["stroke"], sw=0.95, role="detail"))
    elif mode == "imprinting":
        # Two parental alleles: methylated silenced allele (top) vs unmethylated expressed allele (bottom)
        els.extend(_dna_duplex_segment(18, 110, 44, 6, p, n_rungs=7))
        for mx in (34, 48, 62):
            els.append(line(mx, 41, mx, 30, stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(circle(mx, 27, 3.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(86, 36, 98, 48, stroke=p["stroke"], sw=1.3, role="detail"))
        els.append(line(98, 36, 86, 48, stroke=p["stroke"], sw=1.3, role="detail"))
        els.extend(_dna_duplex_segment(18, 110, 86, 6, p, n_rungs=7))
        for mx in (34, 48, 62):
            els.append(line(mx, 83, mx, 72, stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(circle(mx, 69, 3.8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, data_role="lumen"))
        els.append(polyline([(78, 83), (78, 64), (102, 64)], fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(_arrow_head(104, 64, 0, 5.0, p["base"], p["stroke"]))
    else:
        # Waddington epigenetic landscape (bifurcating valleys + rolling cell sphere)
        els.append(path("M 18 32 Q 64 24 110 32 L 110 98 Q 88 86 64 98 Q 40 86 18 98 Z",
                        fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(path("M 64 32 C 62 56 44 68 38 94", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(path("M 64 32 C 66 56 84 68 90 94", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(64, 30, 8.0, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 26 54 Q 64 46 102 54", fill="none", stroke=p["base"], sw=1.0, role="detail"))
        els.append(path("M 22 74 Q 64 66 106 74", fill="none", stroke=p["base"], sw=1.0, role="detail"))
        els.append(circle(38, 90, 4.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(90, 90, 4.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


ARCHETYPES = {
    "nucleosome_array": render_nucleosome_array,
    "histone_octamer_mark": render_histone_octamer_mark,
    "chromatin_loop": render_chromatin_loop,
    "cpg_methylation": render_cpg_methylation,
    "epigenome_editor": render_epigenome_editor,
    "replication_fork": render_replication_fork,
    "dna_topology": render_dna_topology,
    "dna_break_repair": render_dna_break_repair,
    "holliday_junction": render_holliday_junction,
    "rna_polymerase": render_rna_polymerase,
    "transcription_locus": render_transcription_locus,
    "spliceosome": render_spliceosome,
    "rna_structure": render_rna_structure,
    "small_rna_risc": render_small_rna_risc,
    "ribosome_complex": render_ribosome_complex,
    "trna_charging": render_trna_charging,
    "crispr_nuclease": render_crispr_nuclease,
    "engineered_nuclease": render_engineered_nuclease,
    "chromosome_karyotype": render_chromosome_karyotype,
    "nuclear_aberration": render_nuclear_aberration,
    "sequencing_library": render_sequencing_library,
    "viral_transposon_vector": render_viral_transposon_vector,
    "chromatin_enzyme_complex": render_chromatin_enzyme_complex,
    "epigenetic_assay_signal": render_epigenetic_assay_signal,
}


def _apply_variant_motif(els: List[str], p: Dict[str, str], variant: str | None) -> List[str]:
    """Optional domain-specific secondary motif (e.g., ATP badge, cleavage tick, directional arrow)
    that adds authentic biochemical specificity while preserving clean editorial composition."""
    if not variant:
        return els
    out = list(els)
    if variant == "atp_top_right":
        out.extend(_mark_glyph(102, 24, "ph", p, r=4.0))
    elif variant == "atp_top_left":
        out.extend(_mark_glyph(26, 24, "ph", p, r=4.0))
    elif variant == "me3_badge":
        out.extend(_mark_glyph(100, 24, "me3", p, r=3.5))
    elif variant == "ac_badge":
        out.extend(_mark_glyph(100, 24, "ac", p, r=3.5))
    elif variant == "ub_badge":
        out.extend(_mark_glyph(100, 24, "ub", p, r=3.8))
    elif variant == "hmc_badge":
        out.extend(_mark_glyph(100, 24, "hmc", p, r=4.0))
    elif variant == "arrow_right":
        out.append(line(44, 106, 80, 106, stroke=p["stroke"], sw=1.25, role="detail"))
        out.append(_arrow_head(82, 106, 0, 4.8, p["shade"], p["stroke"]))
    elif variant == "arrow_left":
        out.append(line(84, 106, 48, 106, stroke=p["stroke"], sw=1.25, role="detail"))
        out.append(_arrow_head(46, 106, 180, 4.8, p["shade"], p["stroke"]))
    elif variant == "arrow_bi":
        out.append(line(46, 106, 82, 106, stroke=p["stroke"], sw=1.25, role="detail"))
        out.append(_arrow_head(84, 106, 0, 4.5, p["shade"], p["stroke"]))
        out.append(_arrow_head(44, 106, 180, 4.5, p["shade"], p["stroke"]))
    elif variant == "inhib_bar":
        out.append(line(96, 22, 96, 36, stroke=p["stroke"], sw=1.35, role="contour"))
        out.append(line(90, 36, 102, 36, stroke=p["stroke"], sw=1.45, role="contour"))
    elif variant == "act_arrow":
        out.append(line(98, 36, 98, 22, stroke=p["stroke"], sw=1.35, role="contour"))
        out.append(_arrow_head(98, 20, -90, 4.8, p["shade"], p["stroke"]))
    elif variant == "cut_wedge":
        out.append(polygon([(64, 20), (59, 30), (69, 30)], fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    elif variant == "ring_frame":
        out.append(path("M 64 18 A 46 46 0 1 0 63.9 18 Z", fill="none", stroke=p["base"], sw=1.0, role="detail", dash="3 3"))
    elif variant == "box_locus":
        out.append(rect(20, 102, 88, 6, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif variant == "dual_dot":
        out.append(circle(24, 24, 3.8, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        out.append(circle(104, 24, 3.8, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif variant == "tri_dot":
        for tx in (54, 64, 74):
            out.append(circle(tx, 106, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    elif variant == "star_left":
        out.extend(_mark_glyph(24, 24, "tri", p, r=4.2))
    elif variant == "hex_left":
        out.extend(_mark_glyph(24, 24, "ub", p, r=4.2))
    elif variant == "sq_right":
        out.extend(_mark_glyph(102, 102, "square", p, r=4.0))
    elif variant == "open_right":
        out.extend(_mark_glyph(102, 24, "open", p, r=4.2))
    return out


def render_icon(spec: Dict[str, Any]) -> str:
    p = _pal(spec["palette"])
    arch = spec["arch"]
    cfg = spec.get("cfg", {})
    els = ARCHETYPES[arch](p, cfg)
    els = _apply_variant_motif(els, p, spec.get("mod"))
    comment = f"{spec['title']} ({spec['id']}) | Palette: {spec['palette']}"
    return svg_doc(comment, els)


# ---------------------------------------------------------------------------
# Batch Specifications (Batches 47–56: 10 batches × 50 icons = 500 icons)
# ---------------------------------------------------------------------------

def _mk(
    slug: str,
    title: str,
    cat: str,
    pal: str,
    arch: str,
    cfg: Dict[str, Any] | None = None,
    mod: str | None = None,
    tags: Sequence[str] | None = None,
    brief: str | None = None,
) -> Dict[str, Any]:
    iid = f"fs_ed_epi_{slug}"
    return {
        "id": iid,
        "title": title,
        "category": cat,
        "palette": pal,
        "arch": arch,
        "cfg": cfg or {},
        "mod": mod,
        "tags": list(tags) if tags else slug.split("_")[:5],
        "brief": brief or f"Editorial flat schematic of {title.lower()}.",
    }


BATCHES_SPEC: List[Tuple[str, str, List[Dict[str, Any]]]] = [
    # =========================================================================
    # BATCH 47: Chromatin Architecture & 3D Genome (50)
    # =========================================================================
    (
        "eb47_chromatin_architecture",
        "Chromatin Architecture & 3D Genome",
        [
            _mk("euchromatin_open_fiber", "Open euchromatin fiber", "dna-rna-crispr", "sage_teal", "nucleosome_array", {"layout": "open", "n_cores": 3, "marks": [(32, 36, "ac"), (96, 36, "ac")]}),
            _mk("heterochromatin_compact", "Compact heterochromatin fiber", "dna-rna-crispr", "dusty_plum", "nucleosome_array", {"layout": "compact", "n_cores": 6}),
            _mk("constitutive_heterochromatin", "Constitutive heterochromatin", "dna-rna-crispr", "dusty_plum", "nucleosome_array", {"layout": "compact", "n_cores": 5, "marks": [(64, 22, "me3")]}),
            _mk("facultative_heterochromatin", "Facultative heterochromatin", "dna-rna-crispr", "slate_blue", "nucleosome_array", {"layout": "zigzag", "marks": [(32, 20, "me3"), (76, 20, "me3")]}),
            _mk("nucleosome_beads_string", "Beads-on-a-string 10 nm chromatin", "dna-rna-crispr", "slate_blue", "nucleosome_array", {"layout": "open", "n_cores": 4}),
            _mk("chromatin_30nm_zigzag", "30 nm zig-zag chromatin fiber", "dna-rna-crispr", "dusty_plum", "nucleosome_array", {"layout": "zigzag"}),
            _mk("nucleosome_free_region", "Nucleosome-free promoter region", "dna-rna-crispr", "sage_teal", "nucleosome_array", {"layout": "evicted"}),
            _mk("nucleosome_sliding_remodel", "ATP-dependent nucleosome sliding", "dna-rna-crispr", "muted_ochre", "nucleosome_array", {"layout": "sliding"}),
            _mk("linker_histone_h1_chromatin", "Linker histone H1 chromatosome", "proteins-molecules", "dusty_plum", "nucleosome_array", {"layout": "open", "n_cores": 3, "linker_h1": True}),
            _mk("histone_variant_h2az", "Histone variant H2A.Z nucleosome", "proteins-molecules", "sage_teal", "nucleosome_array", {"layout": "variant"}),
            _mk("histone_variant_h33", "Histone variant H3.3 nucleosome", "proteins-molecules", "slate_blue", "nucleosome_array", {"layout": "variant"}, "act_arrow"),
            _mk("histone_variant_macroh2a", "Histone variant macroH2A nucleosome", "proteins-molecules", "dusty_plum", "nucleosome_array", {"layout": "variant"}, "inhib_bar"),
            _mk("chromatin_curved_solenoid", "Solenoid chromatin fiber arc", "dna-rna-crispr", "lab_graphite", "nucleosome_array", {"layout": "arc"}),
            _mk("histone_h3k4me3_promoter", "H3K4me3 active promoter mark", "proteins-molecules", "sage_teal", "histone_octamer_mark", {"tails": [("left_up", "me3"), ("right_up", "me3")]}),
            _mk("histone_h3k4me1_enhancer", "H3K4me1 primed enhancer mark", "proteins-molecules", "sage_teal", "histone_octamer_mark", {"tails": [("left_up", "me1"), ("right_up", "me1")]}),
            _mk("histone_h3k27ac_active", "H3K27ac active chromatin mark", "proteins-molecules", "muted_ochre", "histone_octamer_mark", {"tails": [("left_up", "ac"), ("right_up", "ac")]}),
            _mk("histone_h3k27me3_repressive", "H3K27me3 Polycomb repressive mark", "proteins-molecules", "terracotta", "histone_octamer_mark", {"tails": [("left_up", "me3"), ("mid_up", "me3")]}),
            _mk("histone_h3k9me3_silencing", "H3K9me3 heterochromatin mark", "proteins-molecules", "dusty_plum", "histone_octamer_mark", {"tails": [("left_up", "me3"), ("right_down", "me3")]}),
            _mk("histone_h3k36me3_elongation", "H3K36me3 gene-body elongation mark", "proteins-molecules", "slate_blue", "histone_octamer_mark", {"tails": [("mid_up", "me3"), ("right_up", "me3")]}),
            _mk("histone_h3k79me2_mark", "H3K79me2 active transcription mark", "proteins-molecules", "slate_blue", "histone_octamer_mark", {"tails": [("left_up", "me2"), ("right_up", "me2")]}),
            _mk("histone_h4k16ac_decompact", "H4K16ac chromatin decompaction mark", "proteins-molecules", "muted_ochre", "histone_octamer_mark", {"tails": [("mid_up", "ac")]}),
            _mk("histone_h2ak119ub_mark", "H2AK119ub1 Polycomb ubiquitin mark", "proteins-molecules", "terracotta", "histone_octamer_mark", {"tails": [("left_down", "ub"), ("right_down", "ub")]}),
            _mk("histone_h2bk120ub_mark", "H2BK120ub1 elongation ubiquitin mark", "proteins-molecules", "sage_teal", "histone_octamer_mark", {"tails": [("right_down", "ub")]}),
            _mk("histone_h3s10ph_mitotic", "H3S10ph mitotic phosphorylation mark", "proteins-molecules", "muted_ochre", "histone_octamer_mark", {"tails": [("left_up", "ph"), ("right_up", "ph")]}),
            _mk("histone_bivalent_poised", "Bivalent H3K4me3 and H3K27me3 domain", "proteins-molecules", "dusty_plum", "histone_octamer_mark", {"tails": [("left_up", "me3"), ("right_up", "ac")]}),
            _mk("histone_reader_docking", "Histone PTM reader domain docking", "proteins-molecules", "slate_blue", "histone_octamer_mark", {"tails": [("left_up", "me3")], "dock": "reader"}),
            _mk("histone_writer_enzyme", "Histone PTM writer enzyme", "proteins-molecules", "sage_teal", "histone_octamer_mark", {"tails": [("left_up", "ac")], "dock": "writer"}),
            _mk("histone_eraser_enzyme", "Histone PTM eraser enzyme", "proteins-molecules", "terracotta", "histone_octamer_mark", {"tails": [("left_up", "me3")], "dock": "eraser"}),
            _mk("swi_snf_remodeler", "SWI/SNF chromatin remodeler complex", "proteins-molecules", "slate_blue", "chromatin_enzyme_complex", {"mode": "swi_snf"}),
            _mk("iswi_spacing_remodeler", "ISWI nucleosome spacing remodeler", "proteins-molecules", "sage_teal", "chromatin_enzyme_complex", {"mode": "swi_snf"}, "arrow_bi"),
            _mk("chd_chromatin_remodeler", "CHD chromodomain remodeler", "proteins-molecules", "dusty_plum", "chromatin_enzyme_complex", {"mode": "swi_snf"}, "atp_top_right"),
            _mk("ino80_histone_exchanger", "INO80 histone exchange remodeler", "proteins-molecules", "muted_ochre", "chromatin_enzyme_complex", {"mode": "swi_snf"}, "arrow_right"),
            _mk("prc2_methyltransferase", "PRC2 H3K27 methyltransferase complex", "proteins-molecules", "dusty_plum", "chromatin_enzyme_complex", {"mode": "prc2"}),
            _mk("prc1_ubiquitin_ligase", "PRC1 H2A ubiquitin ligase complex", "proteins-molecules", "terracotta", "chromatin_enzyme_complex", {"mode": "prc2"}, "ub_badge"),
            _mk("bet_bromodomain_reader", "BET tandem bromodomain reader", "proteins-molecules", "muted_ochre", "chromatin_enzyme_complex", {"mode": "bet_reader"}),
            _mk("hp1_heterochromatin_bridge", "HP1 dimer bridging H3K9me3 nucleosomes", "proteins-molecules", "dusty_plum", "chromatin_enzyme_complex", {"mode": "hp1_bridge"}),
            _mk("ctcf_zinc_finger_insulator", "CTCF 11-zinc-finger DNA binding", "proteins-molecules", "slate_blue", "chromatin_enzyme_complex", {"mode": "ctcf"}),
            _mk("tad_loop_extrusion", "TAD loop extrusion by cohesin", "dna-rna-crispr", "slate_blue", "chromatin_loop", {"mode": "tad_ring", "extrude_arrows": True}),
            _mk("ctcf_convergent_anchors", "Convergent CTCF TAD boundary anchors", "dna-rna-crispr", "sage_teal", "chromatin_loop", {"mode": "tad_ring"}),
            _mk("cohesin_ring_sister_clamp", "Cohesin ring encircling sister chromatids", "proteins-molecules", "muted_ochre", "chromatin_loop", {"mode": "cohesin_ring"}),
            _mk("condensin_mitotic_rosette", "Condensin mitotic loop rosette", "dna-rna-crispr", "dusty_plum", "chromatin_loop", {"mode": "multi_loop"}),
            _mk("enhancer_promoter_loop", "Enhancer-promoter looping interaction", "dna-rna-crispr", "sage_teal", "chromatin_loop", {"mode": "enhancer_promoter"}),
            _mk("super_enhancer_condensate", "Super-enhancer transcriptional condensate", "dna-rna-crispr", "muted_ochre", "chromatin_loop", {"mode": "super_enhancer"}),
            _mk("chromatin_insulator_barrier", "Chromatin insulator boundary barrier", "dna-rna-crispr", "terracotta", "chromatin_loop", {"mode": "insulator_wall"}),
            _mk("lamina_associated_domain", "Lamina-associated chromatin domain (LAD)", "organelles", "dusty_plum", "chromatin_loop", {"mode": "lad_lamina"}),
            _mk("tad_nucleosome_loop", "Chromatinized TAD loop fiber", "dna-rna-crispr", "slate_blue", "chromatin_loop", {"mode": "tad_ring", "inner_nucleosomes": True}),
            _mk("hic_tad_contact_matrix", "Hi-C triangular TAD contact map", "signaling-arrows", "terracotta", "epigenetic_assay_signal", {"mode": "hic_pyramid"}),
            _mk("ab_compartment_boundary", "A/B chromatin compartment segregation", "signaling-arrows", "slate_blue", "epigenetic_assay_signal", {"mode": "hic_pyramid"}, "arrow_bi"),
            _mk("atac_accessibility_peak", "Chromatin accessibility ATAC peak track", "signaling-arrows", "sage_teal", "epigenetic_assay_signal", {"mode": "peak_track"}),
            _mk("waddington_epigenetic_valley", "Waddington epigenetic differentiation landscape", "signaling-arrows", "dusty_plum", "epigenetic_assay_signal", {"mode": "waddington"}),
        ],
    ),

    # =========================================================================
    # BATCH 48: DNA Methylation & Epigenome Editing (50)
    # =========================================================================
    (
        "eb48_dna_methylation_epigenome",
        "DNA Methylation & Epigenome Editing",
        [
            _mk("cpg_island_unmethylated", "Unmethylated CpG island promoter", "dna-rna-crispr", "sage_teal", "cpg_methylation", {"states": ["open", "open", "open", "open", "open"]}),
            _mk("cpg_island_hypermethylated", "Hypermethylated silenced CpG island", "dna-rna-crispr", "terracotta", "cpg_methylation", {"states": ["me1", "me1", "me1", "me1", "me1"]}),
            _mk("cpg_partial_methylation", "Partially methylated CpG domain", "dna-rna-crispr", "slate_blue", "cpg_methylation", {"states": ["me1", "open", "me1", "open", "me1"]}),
            _mk("dna_5mc_methylcytosine", "5-Methylcytosine (5mC) DNA mark", "dna-rna-crispr", "terracotta", "cpg_methylation", {"states": ["me1", "me1", "me1"]}),
            _mk("dna_5hmc_hydroxymethyl", "5-Hydroxymethylcytosine (5hmC) mark", "dna-rna-crispr", "sage_teal", "cpg_methylation", {"states": ["hmc", "hmc", "hmc", "hmc"]}),
            _mk("dna_5fc_formylcytosine", "5-Formylcytosine (5fC) oxidation intermediate", "dna-rna-crispr", "muted_ochre", "cpg_methylation", {"states": ["tri", "hmc", "tri", "hmc"]}),
            _mk("dna_5cac_carboxylcytosine", "5-Carboxylcytosine (5caC) demethylation mark", "dna-rna-crispr", "dusty_plum", "cpg_methylation", {"states": ["square", "tri", "square", "tri"]}),
            _mk("dna_6ma_adenine_methylation", "N6-Methyladenine (6mA) DNA mark", "dna-rna-crispr", "muted_ochre", "cpg_methylation", {"states": ["ub", "open", "ub", "open"]}),
            _mk("hemimethylated_cpg_duplex", "Hemimethylated nascent CpG duplex", "dna-rna-crispr", "slate_blue", "cpg_methylation", {"states": ["me1", "me1", "me1", "me1"], "hemi": True}),
            _mk("dnmt1_maintenance_clamp", "DNMT1 maintenance methyltransferase", "proteins-molecules", "slate_blue", "cpg_methylation", {"states": ["me1", "open", "me1", "open"], "enzyme": "dnmt_clamp"}),
            _mk("dnmt3a_de_novo_dimer", "DNMT3A de novo methyltransferase", "proteins-molecules", "terracotta", "cpg_methylation", {"states": ["me1", "me1", "me1"], "enzyme": "dimer"}),
            _mk("dnmt3b_de_novo_enzyme", "DNMT3B de novo methyltransferase", "proteins-molecules", "dusty_plum", "cpg_methylation", {"states": ["me1", "me1", "me1", "me1"], "enzyme": "dimer"}, "me3_badge"),
            _mk("dnmt3l_regulatory_cofactor", "DNMT3L regulatory cofactor complex", "proteins-molecules", "muted_ochre", "cpg_methylation", {"states": ["me1", "open", "me1"], "enzyme": "dimer"}, "dual_dot"),
            _mk("uhrf1_hemimethyl_reader", "UHRF1 hemimethylated DNA reader", "proteins-molecules", "slate_blue", "cpg_methylation", {"states": ["me1", "me1", "me1"], "hemi": True, "enzyme": "mbd_cap"}),
            _mk("tet1_dioxygenase_demethyl", "TET1 5mC dioxygenase", "proteins-molecules", "sage_teal", "cpg_methylation", {"states": ["hmc", "me1", "hmc"], "enzyme": "tet_dome"}),
            _mk("tet2_epigenetic_demethylase", "TET2 active DNA demethylase", "proteins-molecules", "sage_teal", "cpg_methylation", {"states": ["hmc", "hmc", "hmc"], "enzyme": "tet_dome"}, "act_arrow"),
            _mk("tet3_zygotic_demethylase", "TET3 zygotic reprogramming demethylase", "proteins-molecules", "slate_blue", "cpg_methylation", {"states": ["hmc", "open", "hmc"], "enzyme": "tet_dome"}),
            _mk("mecp2_methyl_cpg_reader", "MeCP2 methyl-CpG binding protein", "proteins-molecules", "dusty_plum", "cpg_methylation", {"states": ["me1", "me1", "me1"], "enzyme": "mbd_cap"}),
            _mk("mbd2_repressor_reader", "MBD2 methyl-CpG repressor reader", "proteins-molecules", "terracotta", "cpg_methylation", {"states": ["me1", "me1", "me1", "me1"], "enzyme": "mbd_cap"}, "inhib_bar"),
            _mk("tdg_base_excision_demethyl", "TDG glycosylase active demethylation", "proteins-molecules", "muted_ochre", "cpg_methylation", {"states": ["tri", "open", "tri"], "enzyme": "mbd_cap"}),
            _mk("bisulfite_c_to_u_conversion", "Bisulfite C-to-U DNA conversion", "labware-assays", "slate_blue", "cpg_methylation", {"y_dna": 56.0, "states": ["me1", "open", "me1", "open"], "bisulfite": True}),
            _mk("enzymatic_methyl_seq_em", "Enzymatic methyl conversion assay", "labware-assays", "sage_teal", "cpg_methylation", {"y_dna": 56.0, "states": ["hmc", "open", "hmc", "open"], "bisulfite": True}),
            _mk("genomic_imprinting_alleles", "Parental genomic imprinting alleles", "dna-rna-crispr", "dusty_plum", "epigenetic_assay_signal", {"mode": "imprinting"}),
            _mk("imprinting_control_region", "Imprinting control region (ICR)", "dna-rna-crispr", "slate_blue", "epigenetic_assay_signal", {"mode": "imprinting"}, "box_locus"),
            _mk("x_inactivation_xist_barr", "X-chromosome inactivation and Barr body", "dna-rna-crispr", "dusty_plum", "epigenetic_assay_signal", {"mode": "x_inactivation"}),
            _mk("xist_lncrna_coating", "Xist lncRNA spreading along X chromosome", "dna-rna-crispr", "terracotta", "epigenetic_assay_signal", {"mode": "x_inactivation"}, "arrow_right"),
            _mk("epigenetic_aging_clock", "Epigenetic DNA methylation clock", "signaling-arrows", "slate_blue", "epigenetic_assay_signal", {"mode": "epigenetic_clock"}),
            _mk("epigenetic_age_acceleration", "Accelerated epigenetic aging clock", "signaling-arrows", "terracotta", "epigenetic_assay_signal", {"mode": "epigenetic_clock"}, "act_arrow"),
            _mk("epigenetic_rejuvenation_reset", "Epigenetic clock rejuvenation reset", "signaling-arrows", "sage_teal", "epigenetic_assay_signal", {"mode": "epigenetic_clock"}, "arrow_left"),
            _mk("crispra_dcas9_vp64", "CRISPRa dCas9-VP64 transcriptional activator", "dna-rna-crispr", "sage_teal", "epigenome_editor", {"effector": "vp64"}),
            _mk("crispra_dcas9_vpr", "CRISPRa dCas9-VPR tripartite activator", "dna-rna-crispr", "sage_teal", "epigenome_editor", {"effector": "vp64"}, "act_arrow"),
            _mk("crispra_suntag_array", "CRISPRa dCas9-SunTag amplification array", "dna-rna-crispr", "muted_ochre", "epigenome_editor", {"effector": "suntag"}),
            _mk("crispri_dcas9_krab", "CRISPRi dCas9-KRAB transcriptional repressor", "dna-rna-crispr", "terracotta", "epigenome_editor", {"effector": "krab"}),
            _mk("crisproff_epigenetic_silencer", "CRISPRoff heritable epigenetic silencer", "dna-rna-crispr", "dusty_plum", "epigenome_editor", {"effector": "krab"}, "me3_badge"),
            _mk("crispron_epigenetic_reactivate", "CRISPRon demethylation reactivator", "dna-rna-crispr", "sage_teal", "epigenome_editor", {"effector": "tet"}, "act_arrow"),
            _mk("dcas9_tet1_demethylase", "dCas9-TET1 targeted DNA demethylase", "dna-rna-crispr", "sage_teal", "epigenome_editor", {"effector": "tet"}),
            _mk("dcas9_dnmt3a_methylase", "dCas9-DNMT3A targeted DNA methyltransferase", "dna-rna-crispr", "dusty_plum", "epigenome_editor", {"effector": "dnmt"}),
            _mk("dcas9_p300_acetyltransferase", "dCas9-p300 histone acetyltransferase", "dna-rna-crispr", "muted_ochre", "epigenome_editor", {"effector": "hat"}),
            _mk("dcas9_hdac_deacetylase", "dCas9-HDAC targeted histone deacetylase", "dna-rna-crispr", "terracotta", "epigenome_editor", {"effector": "generic"}, "inhib_bar"),
            _mk("dcas9_lsd1_demethylase", "dCas9-LSD1 enhancer demethylase", "dna-rna-crispr", "slate_blue", "epigenome_editor", {"effector": "generic"}, "open_right"),
            _mk("hat_p300_cbp_complex", "p300/CBP histone acetyltransferase", "proteins-molecules", "muted_ochre", "histone_octamer_mark", {"tails": [("left_up", "ac"), ("mid_up", "ac")], "dock": "writer"}),
            _mk("hat_saga_gcn5_complex", "SAGA/GCN5 acetyltransferase complex", "proteins-molecules", "sage_teal", "histone_octamer_mark", {"tails": [("right_up", "ac")], "dock": "writer"}),
            _mk("hdac_class1_deacetylase", "Class I HDAC histone deacetylase", "proteins-molecules", "terracotta", "histone_octamer_mark", {"tails": [("left_up", "ac")], "dock": "eraser"}),
            _mk("sirtuin_nad_deacetylase", "Sirtuin NAD-dependent deacetylase", "proteins-molecules", "dusty_plum", "histone_octamer_mark", {"tails": [("mid_up", "ac")], "dock": "eraser"}, "atp_top_left"),
            _mk("kdm_jumonji_demethylase", "Jumonji-C histone demethylase", "proteins-molecules", "sage_teal", "histone_octamer_mark", {"tails": [("mid_up", "me3")], "dock": "eraser"}),
            _mk("set_domain_methyltransferase", "SET-domain lysine methyltransferase", "proteins-molecules", "slate_blue", "histone_octamer_mark", {"tails": [("mid_up", "me3")], "dock": "writer"}),
            _mk("prmt_arginine_methylase", "PRMT histone arginine methyltransferase", "proteins-molecules", "muted_ochre", "histone_octamer_mark", {"tails": [("left_down", "me2")], "dock": "writer"}),
            _mk("dot1l_h3k79_methylase", "DOT1L H3K79 methyltransferase", "proteins-molecules", "slate_blue", "histone_octamer_mark", {"tails": [("right_down", "me2")], "dock": "writer"}),
            _mk("methylation_dmr_track", "Differentially methylated region (DMR) profile", "signaling-arrows", "terracotta", "epigenetic_assay_signal", {"mode": "peak_track"}, "me3_badge"),
            _mk("epigenetic_memory_inheritance", "Mitotic epigenetic memory inheritance", "signaling-arrows", "dusty_plum", "epigenetic_assay_signal", {"mode": "waddington"}, "arrow_right"),
        ],
    ),

    # =========================================================================
    # BATCH 49: DNA Replication & Nucleic Acid Topology (50)
    # =========================================================================
    (
        "eb49_dna_replication_topology",
        "DNA Replication & Nucleic Acid Topology",
        [
            _mk("replication_fork_standard", "DNA replication fork", "dna-rna-crispr", "slate_blue", "replication_fork", {"feature": "standard"}),
            _mk("leading_strand_synthesis", "Continuous leading strand synthesis", "dna-rna-crispr", "sage_teal", "replication_fork", {"feature": "leading"}),
            _mk("lagging_strand_okazaki", "Lagging strand Okazaki fragments", "dna-rna-crispr", "terracotta", "replication_fork", {"feature": "okazaki"}),
            _mk("helicase_mcm_hexamer", "MCM2-7 replicative helicase ring", "proteins-molecules", "muted_ochre", "replication_fork", {"feature": "helicase"}),
            _mk("cmg_helicase_complex", "CMG active replicative helicase", "proteins-molecules", "slate_blue", "replication_fork", {"feature": "helicase"}, "atp_top_right"),
            _mk("pcna_sliding_clamp", "PCNA trimeric sliding clamp", "proteins-molecules", "sage_teal", "replication_fork", {"feature": "pcna"}),
            _mk("rfc_clamp_loader", "RFC sliding clamp loader", "proteins-molecules", "muted_ochre", "replication_fork", {"feature": "pcna"}, "atp_top_left"),
            _mk("dna_pol_epsilon_leading", "DNA polymerase epsilon on leading strand", "proteins-molecules", "slate_blue", "replication_fork", {"feature": "pol_epsilon"}),
            _mk("dna_pol_delta_lagging", "DNA polymerase delta on lagging strand", "proteins-molecules", "dusty_plum", "replication_fork", {"feature": "pol_epsilon"}, "arrow_right"),
            _mk("dna_pol_alpha_primase", "DNA polymerase alpha-primase complex", "proteins-molecules", "muted_ochre", "replication_fork", {"feature": "primase"}),
            _mk("rpa_ssdna_binding_beads", "RPA ssDNA-binding heterotrimer beads", "proteins-molecules", "sage_teal", "replication_fork", {"feature": "rpa"}),
            _mk("dna_ligase_i_okazaki", "DNA ligase I sealing Okazaki nick", "proteins-molecules", "slate_blue", "replication_fork", {"feature": "ligase"}),
            _mk("fen1_flap_endonuclease", "FEN1 5'-flap endonuclease maturation", "proteins-molecules", "terracotta", "replication_fork", {"feature": "ligase"}, "cut_wedge"),
            _mk("rnase_h2_primer_removal", "RNase H2 RNA primer removal", "proteins-molecules", "dusty_plum", "replication_fork", {"feature": "primase"}, "cut_wedge"),
            _mk("replication_origin_bubble", "Bidirectional replication origin bubble", "dna-rna-crispr", "slate_blue", "replication_fork", {"feature": "origin_bubble"}),
            _mk("orc_origin_recognition", "ORC origin recognition complex", "proteins-molecules", "muted_ochre", "replication_fork", {"feature": "origin_bubble"}, "dual_dot"),
            _mk("stalled_replication_fork", "Stalled replication fork at lesion", "dna-rna-crispr", "terracotta", "replication_fork", {"feature": "stalled"}),
            _mk("fork_reversal_chickenfoot", "Replication fork reversal (chicken-foot)", "dna-rna-crispr", "terracotta", "dna_topology", {"mode": "cruciform"}, "arrow_left"),
            _mk("replication_stress_atr", "Replication stress ssDNA-RPA signaling", "signaling-arrows", "terracotta", "replication_fork", {"feature": "rpa"}, "atp_top_right"),
            _mk("translesion_polymerase_bypass", "Translesion synthesis (TLS) bypass", "proteins-molecules", "muted_ochre", "replication_fork", {"feature": "stalled"}, "arrow_right"),
            _mk("topoisomerase_i_swivel", "Topoisomerase I single-strand swivel", "proteins-molecules", "sage_teal", "dna_topology", {"mode": "topo1"}),
            _mk("topoisomerase_ii_gate", "Topoisomerase II duplex strand passage", "proteins-molecules", "slate_blue", "dna_topology", {"mode": "topo2"}),
            _mk("dna_gyrase_supercoiling", "Bacterial DNA gyrase negative supercoiling", "proteins-molecules", "muted_ochre", "dna_topology", {"mode": "topo2"}, "atp_top_right"),
            _mk("topo1_cleavage_complex", "Trapped Topoisomerase I cleavage complex", "proteins-molecules", "terracotta", "dna_topology", {"mode": "topo1"}, "inhib_bar"),
            _mk("topo2_poison_trap", "Trapped Topoisomerase II cleavage complex", "proteins-molecules", "terracotta", "dna_topology", {"mode": "topo2"}, "inhib_bar"),
            _mk("positive_dna_supercoil", "Positively supercoiled plectonemic DNA", "dna-rna-crispr", "terracotta", "dna_topology", {"mode": "supercoil", "twist_arrow": True}),
            _mk("negative_dna_supercoil", "Negatively supercoiled DNA plasmid", "dna-rna-crispr", "slate_blue", "dna_topology", {"mode": "supercoil"}),
            _mk("catenated_dna_rings", "Catenated interlocked DNA circles", "dna-rna-crispr", "dusty_plum", "dna_topology", {"mode": "catenane"}),
            _mk("decatenation_resolution", "Sister chromatid decatenation", "dna-rna-crispr", "sage_teal", "dna_topology", {"mode": "catenane"}, "arrow_bi"),
            _mk("g_quadruplex_parallel", "Parallel G-quadruplex (G4) DNA", "dna-rna-crispr", "muted_ochre", "dna_topology", {"mode": "g_quadruplex"}),
            _mk("g_quadruplex_antiparallel", "Antiparallel G-quadruplex (G4) structure", "dna-rna-crispr", "slate_blue", "dna_topology", {"mode": "g_quadruplex"}, "arrow_bi"),
            _mk("g4_helicase_unwinding", "G-quadruplex unwinding by helicase", "dna-rna-crispr", "sage_teal", "dna_topology", {"mode": "g_quadruplex"}, "act_arrow"),
            _mk("i_motif_cytosine_tetraplex", "Cytosine-rich i-motif DNA tetraplex", "dna-rna-crispr", "dusty_plum", "dna_topology", {"mode": "i_motif"}),
            _mk("z_dna_left_handed_helix", "Left-handed Z-DNA zigzag helix", "dna-rna-crispr", "terracotta", "dna_topology", {"mode": "z_dna"}),
            _mk("a_dna_compact_duplex", "Compact A-form nucleic acid helix", "dna-rna-crispr", "sage_teal", "dna_topology", {"mode": "a_dna"}),
            _mk("dna_cruciform_palindrome", "Inverted-repeat DNA cruciform", "dna-rna-crispr", "slate_blue", "dna_topology", {"mode": "cruciform"}),
            _mk("h_dna_intramolecular_triplex", "H-DNA intramolecular triple helix", "dna-rna-crispr", "dusty_plum", "dna_topology", {"mode": "h_dna"}),
            _mk("r_loop_rna_dna_hybrid", "Co-transcriptional R-loop RNA:DNA hybrid", "dna-rna-crispr", "terracotta", "dna_topology", {"mode": "r_loop"}),
            _mk("rnase_h1_rloop_resolution", "RNase H1 R-loop resolution", "proteins-molecules", "sage_teal", "dna_topology", {"mode": "r_loop"}, "cut_wedge"),
            _mk("d_loop_displacement_strand", "Displacement D-loop triplex structure", "dna-rna-crispr", "slate_blue", "holliday_junction", {"mode": "d_loop"}),
            _mk("slipped_strand_dna_repeat", "Trinucleotide repeat slipped-strand hairpin", "dna-rna-crispr", "muted_ochre", "dna_topology", {"mode": "cruciform"}, "dual_dot"),
            _mk("replication_timing_early", "Early-replicating euchromatin domain", "signaling-arrows", "sage_teal", "epigenetic_assay_signal", {"mode": "peak_track"}, "act_arrow"),
            _mk("replication_timing_late", "Late-replicating heterochromatin domain", "signaling-arrows", "dusty_plum", "epigenetic_assay_signal", {"mode": "peak_track"}, "inhib_bar"),
            _mk("parental_histone_recycling", "Parental histone recycling at fork", "dna-rna-crispr", "dusty_plum", "nucleosome_array", {"layout": "sliding", "marks": [(76, 36, "me3")]}),
            _mk("caf1_histone_deposition", "CAF-1 replication-coupled histone chaperone", "proteins-molecules", "sage_teal", "nucleosome_array", {"layout": "open", "n_cores": 3, "slide_arrow": True}),
            _mk("replication_termination_zone", "Converging forks replication termination", "dna-rna-crispr", "lab_graphite", "replication_fork", {"feature": "origin_bubble"}, "arrow_bi"),
            _mk("rolling_circle_replication", "Rolling-circle DNA replication", "dna-rna-crispr", "slate_blue", "sequencing_library", {"mode": "circular_consensus"}),
            _mk("mitochondrial_dloop_repl", "Mitochondrial D-loop strand replication", "organelles", "muted_ochre", "dna_topology", {"mode": "catenane"}, "arrow_right"),
            _mk("dna_knot_trefoil_topology", "Topologically knotted DNA duplex", "dna-rna-crispr", "lab_graphite", "dna_topology", {"mode": "supercoil"}, "ring_frame"),
            _mk("dna_helicase_unwinding_dir", "3'-to-5' replicative DNA unwinding", "signaling-arrows", "muted_ochre", "replication_fork", {"feature": "helicase"}, "arrow_right"),
        ],
    ),

    # =========================================================================
    # BATCH 50: DNA Damage & Repair Pathways (50)
    # =========================================================================
    (
        "eb50_dna_damage_repair",
        "DNA Damage & Repair Pathways",
        [
            _mk("dna_double_strand_break", "DNA double-strand break (DSB)", "dna-rna-crispr", "terracotta", "dna_break_repair", {"lesion": "dsb_blunt"}),
            _mk("dsb_staggered_overhang", "Staggered-end double-strand break", "dna-rna-crispr", "terracotta", "dna_break_repair", {"lesion": "dsb_overhang"}),
            _mk("dna_single_strand_break", "DNA single-strand break (SSB nick)", "dna-rna-crispr", "muted_ochre", "dna_break_repair", {"lesion": "ssb_nick"}),
            _mk("nhej_ku70_ku80_heterodimer", "NHEJ Ku70/Ku80 DNA-end ring", "proteins-molecules", "slate_blue", "dna_break_repair", {"lesion": "dsb_blunt", "machinery": "ku_ring"}),
            _mk("nhej_dna_pkcs_synapsis", "NHEJ DNA-PKcs end synapsis complex", "proteins-molecules", "slate_blue", "dna_break_repair", {"lesion": "dsb_blunt", "machinery": "dna_pkcs"}),
            _mk("nhej_ligase_iv_xrcc4", "DNA ligase IV-XRCC4 end joining", "proteins-molecules", "sage_teal", "dna_break_repair", {"lesion": "dsb_overhang", "machinery": "ku_ring"}),
            _mk("nhej_artemis_end_processing", "Artemis nuclease NHEJ end processing", "proteins-molecules", "terracotta", "dna_break_repair", {"lesion": "dsb_overhang", "machinery": "dna_pkcs"}, "cut_wedge"),
            _mk("mrn_complex_dsb_sensor", "MRN complex (MRE11-RAD50-NBS1) tether", "proteins-molecules", "muted_ochre", "dna_break_repair", {"lesion": "dsb_blunt", "machinery": "mrn"}),
            _mk("dna_end_resection_53", "5'-to-3' DSB end resection", "dna-rna-crispr", "sage_teal", "dna_break_repair", {"lesion": "resection"}),
            _mk("rad51_nucleoprotein_filament", "RAD51 recombinase nucleoprotein filament", "proteins-molecules", "slate_blue", "dna_break_repair", {"lesion": "resection"}, "arrow_right"),
            _mk("brca1_brca2_hr_scaffold", "BRCA1/BRCA2 homologous recombination loader", "proteins-molecules", "sage_teal", "dna_break_repair", {"lesion": "resection", "machinery": "brca"}),
            _mk("hr_dloop_strand_invasion", "Homologous recombination D-loop invasion", "dna-rna-crispr", "sage_teal", "holliday_junction", {"mode": "d_loop"}),
            _mk("holliday_junction_open_x", "Holliday junction four-way crossover", "dna-rna-crispr", "slate_blue", "holliday_junction", {"mode": "open_x"}),
            _mk("holliday_junction_migration", "Holliday junction branch migration", "dna-rna-crispr", "muted_ochre", "holliday_junction", {"mode": "open_x", "migrate": True}),
            _mk("holliday_junction_resolvase", "Holliday junction resolvase cleavage", "proteins-molecules", "terracotta", "holliday_junction", {"mode": "open_x", "resolvase": True}),
            _mk("double_holliday_junction", "Double Holliday junction intermediate", "dna-rna-crispr", "dusty_plum", "holliday_junction", {"mode": "double_hj"}),
            _mk("blm_top3a_dissolution", "BLM-TOP3A double-HJ dissolution", "proteins-molecules", "sage_teal", "holliday_junction", {"mode": "double_hj"}, "arrow_bi"),
            _mk("sdsa_noncrossover_repair", "Synthesis-dependent strand annealing (SDSA)", "dna-rna-crispr", "slate_blue", "holliday_junction", {"mode": "d_loop"}, "arrow_left"),
            _mk("mmej_microhomology_polq", "MMEJ microhomology-mediated end joining", "dna-rna-crispr", "muted_ochre", "dna_break_repair", {"lesion": "dsb_overhang"}, "dual_dot"),
            _mk("ssa_single_strand_annealing", "Single-strand annealing (SSA) deletion repair", "dna-rna-crispr", "terracotta", "dna_break_repair", {"lesion": "dsb_overhang"}, "arrow_bi"),
            _mk("ber_dna_glycosylase", "Base excision repair (BER) DNA glycosylase", "proteins-molecules", "sage_teal", "dna_break_repair", {"lesion": "abasic", "machinery": "ber_enzyme"}),
            _mk("ber_abasic_ap_site", "Apurinic/apyrimidinic (AP) abasic site", "dna-rna-crispr", "muted_ochre", "dna_break_repair", {"lesion": "abasic"}),
            _mk("ber_ape1_endonuclease", "APE1 apurinic endonuclease incision", "proteins-molecules", "slate_blue", "dna_break_repair", {"lesion": "abasic"}, "cut_wedge"),
            _mk("ber_pol_beta_gap_fill", "DNA polymerase beta short-patch BER", "proteins-molecules", "sage_teal", "dna_break_repair", {"lesion": "ssb_nick", "machinery": "ber_enzyme"}),
            _mk("oxidized_8oxog_lesion", "8-Oxoguanine (8-oxoG) oxidative lesion", "dna-rna-crispr", "terracotta", "dna_break_repair", {"lesion": "adduct"}),
            _mk("ner_excision_bubble", "Nucleotide excision repair (NER) bubble", "dna-rna-crispr", "slate_blue", "dna_break_repair", {"lesion": "ner_bubble"}),
            _mk("ner_global_genome_xpc", "Global-genome NER (GG-NER) recognition", "proteins-molecules", "muted_ochre", "dna_break_repair", {"lesion": "ner_bubble", "machinery": "ber_enzyme"}),
            _mk("ner_transcription_coupled", "Transcription-coupled NER (TC-NER)", "proteins-molecules", "dusty_plum", "rna_polymerase", {"variant": "pausing"}, "cut_wedge"),
            _mk("uv_thymine_dimer_cpd", "UV-induced cyclobutane thymine dimer", "dna-rna-crispr", "terracotta", "dna_break_repair", {"lesion": "thymine_dimer"}),
            _mk("photolyase_dimer_reversal", "Photolyase direct thymine dimer reversal", "proteins-molecules", "muted_ochre", "dna_break_repair", {"lesion": "thymine_dimer", "machinery": "ber_enzyme"}),
            _mk("mmr_base_mismatch_bulge", "DNA base-pair mismatch bulge", "dna-rna-crispr", "terracotta", "dna_break_repair", {"lesion": "mismatch_bulge"}),
            _mk("mmr_msh2_msh6_clamp", "Mismatch repair MutSalpha (MSH2-MSH6) clamp", "proteins-molecules", "slate_blue", "dna_break_repair", {"lesion": "mismatch_bulge", "machinery": "mmr_clamp"}),
            _mk("mmr_mlh1_pms2_nickase", "Mismatch repair MutLalpha (MLH1-PMS2)", "proteins-molecules", "sage_teal", "dna_break_repair", {"lesion": "mismatch_bulge", "machinery": "mmr_clamp"}, "cut_wedge"),
            _mk("microsatellite_instability_loop", "Microsatellite insertion-deletion slippage loop", "dna-rna-crispr", "muted_ochre", "dna_break_repair", {"lesion": "mismatch_bulge"}, "tri_dot"),
            _mk("interstrand_crosslink_icl", "DNA interstrand crosslink (ICL)", "dna-rna-crispr", "terracotta", "dna_break_repair", {"lesion": "icl"}),
            _mk("fanconi_anemia_fanc_ring", "Fanconi anemia core complex at ICL", "proteins-molecules", "dusty_plum", "dna_break_repair", {"lesion": "icl", "machinery": "fanc"}),
            _mk("fancd2_fanci_ubiquitination", "FANCD2-FANCI monoubiquitinated clamp", "proteins-molecules", "muted_ochre", "dna_break_repair", {"lesion": "icl", "machinery": "fanc"}, "ub_badge"),
            _mk("parp1_ssb_sensor_chains", "PARP1 SSB sensor with PARylation chains", "proteins-molecules", "muted_ochre", "dna_break_repair", {"lesion": "ssb_nick", "machinery": "parp_trap"}),
            _mk("parp_inhibitor_trapping", "PARP inhibitor trapping on DNA break", "proteins-molecules", "terracotta", "dna_break_repair", {"lesion": "ssb_nick", "machinery": "parp_trap"}, "inhib_bar"),
            _mk("synthetic_lethality_brca_parp", "BRCA-PARP synthetic lethality collapse", "signaling-arrows", "terracotta", "dna_break_repair", {"lesion": "dsb_blunt", "machinery": "parp_trap"}),
            _mk("gamma_h2ax_dsb_foci", "Phospho-H2AX (gamma-H2AX) DSB chromatin mark", "proteins-molecules", "terracotta", "histone_octamer_mark", {"tails": [("left_down", "ph"), ("right_down", "ph")]}),
            _mk("atm_kinase_dsb_checkpoint", "ATM kinase DSB checkpoint activation", "signaling-arrows", "slate_blue", "dna_break_repair", {"lesion": "dsb_blunt", "machinery": "mrn"}, "atp_top_right"),
            _mk("atr_chk1_ssdna_checkpoint", "ATR-CHK1 replication checkpoint", "signaling-arrows", "muted_ochre", "dna_break_repair", {"lesion": "resection"}, "atp_top_right"),
            _mk("53bp1_shieldin_nhej_choice", "53BP1-Shieldin blocking DSB end resection", "proteins-molecules", "dusty_plum", "dna_break_repair", {"lesion": "dsb_blunt", "machinery": "brca"}, "inhib_bar"),
            _mk("mgmt_direct_alkyl_reversal", "MGMT O6-methylguanine direct reversal", "proteins-molecules", "sage_teal", "dna_break_repair", {"lesion": "adduct", "machinery": "ber_enzyme"}),
            _mk("bulky_dna_adduct_platinum", "Bulky platinum-DNA intrastrand adduct", "dna-rna-crispr", "lab_graphite", "dna_break_repair", {"lesion": "thymine_dimer"}, "hex_left"),
            _mk("dna_protein_crosslink_dpc", "DNA-protein crosslink (DPC) lesion", "dna-rna-crispr", "dusty_plum", "dna_break_repair", {"lesion": "adduct", "machinery": "mmr_clamp"}),
            _mk("xrcc1_ssbr_scaffold", "XRCC1 single-strand break repair scaffold", "proteins-molecules", "sage_teal", "dna_break_repair", {"lesion": "ssb_nick", "machinery": "brca"}),
            _mk("alt_nhej_polq_synapsis", "Pol theta (PolQ) microhomology synapsis", "proteins-molecules", "muted_ochre", "dna_break_repair", {"lesion": "dsb_overhang", "machinery": "mrn"}),
            _mk("bir_break_induced_repl", "Break-induced replication (BIR) fork", "dna-rna-crispr", "slate_blue", "holliday_junction", {"mode": "d_loop"}, "arrow_right"),
        ],
    ),

    # =========================================================================
    # BATCH 51: Transcription Machinery & Regulation (50)
    # =========================================================================
    (
        "eb51_transcription_machinery",
        "Transcription Machinery & Regulation",
        [
            _mk("rna_pol_ii_elongation", "RNA Polymerase II productive elongation", "proteins-molecules", "slate_blue", "rna_polymerase", {"variant": "elongation"}),
            _mk("rna_pol_ii_preinitiation", "RNA Pol II pre-initiation complex (PIC)", "proteins-molecules", "sage_teal", "rna_polymerase", {"variant": "preinitiation"}),
            _mk("rna_pol_ii_promoter_pausing", "RNA Pol II promoter-proximal pausing", "proteins-molecules", "terracotta", "rna_polymerase", {"variant": "pausing"}),
            _mk("rna_pol_ii_ctd_phospho", "RNA Pol II CTD phosphorylation tail", "proteins-molecules", "muted_ochre", "rna_polymerase", {"variant": "ctd_tail"}),
            _mk("mediator_coactivator_complex", "Mediator coactivator complex on Pol II", "proteins-molecules", "dusty_plum", "rna_polymerase", {"variant": "mediator"}),
            _mk("rna_pol_ii_termination", "RNA Pol II termination and cleavage", "proteins-molecules", "terracotta", "rna_polymerase", {"variant": "termination"}),
            _mk("rna_pol_i_rrna_transcription", "RNA Polymerase I rRNA transcription", "proteins-molecules", "dusty_plum", "rna_polymerase", {"variant": "elongation"}, "tri_dot"),
            _mk("rna_pol_iii_trna_transcription", "RNA Polymerase III tRNA/5S transcription", "proteins-molecules", "sage_teal", "rna_polymerase", {"variant": "elongation"}, "hex_left"),
            _mk("bacterial_rnap_sigma_holoenzyme", "Bacterial RNA polymerase sigma holoenzyme", "proteins-molecules", "muted_ochre", "rna_polymerase", {"variant": "preinitiation"}, "dual_dot"),
            _mk("mitochondrial_polrmt", "Mitochondrial RNA polymerase (POLRMT)", "organelles", "slate_blue", "rna_polymerase", {"variant": "elongation"}, "ring_frame"),
            _mk("t7_phage_rna_polymerase", "Single-subunit T7 RNA polymerase", "proteins-molecules", "sage_teal", "rna_polymerase", {"variant": "elongation"}, "act_arrow"),
            _mk("ptefb_pause_release_kinase", "P-TEFb (CDK9) pause-release kinase", "proteins-molecules", "muted_ochre", "rna_polymerase", {"variant": "ctd_tail"}, "act_arrow"),
            _mk("nelf_dsif_pausing_clamp", "NELF-DSIF Pol II pausing clamp", "proteins-molecules", "terracotta", "rna_polymerase", {"variant": "pausing"}, "inhib_bar"),
            _mk("tfiid_tbp_tata_binding", "TFIID and TBP bound to TATA box", "proteins-molecules", "slate_blue", "transcription_locus", {"mode": "promoter_tss"}),
            _mk("tata_box_core_promoter", "Core promoter TATA box and TSS", "dna-rna-crispr", "sage_teal", "transcription_locus", {"mode": "promoter_tss"}, "box_locus"),
            _mk("tfiih_helicase_ctd_kinase", "TFIIH promoter-melting helicase kinase", "proteins-molecules", "muted_ochre", "rna_polymerase", {"variant": "preinitiation"}, "atp_top_right"),
            _mk("tfiib_promoter_bridge", "TFIIB pre-initiation bridge factor", "proteins-molecules", "slate_blue", "rna_polymerase", {"variant": "preinitiation"}, "arrow_right"),
            _mk("pioneer_transcription_factor", "Pioneer transcription factor on nucleosome", "proteins-molecules", "muted_ochre", "transcription_locus", {"mode": "pioneer_factor"}),
            _mk("enhanceosome_tf_assembly", "Cooperative enhanceosome TF assembly", "proteins-molecules", "sage_teal", "transcription_locus", {"mode": "enhanceosome"}),
            _mk("transcription_factory_hub", "Nuclear transcription factory hub", "organelles", "dusty_plum", "transcription_locus", {"mode": "factory"}),
            _mk("bidirectional_promoter_tss", "Bidirectional divergent promoter TSS", "dna-rna-crispr", "slate_blue", "transcription_locus", {"mode": "bidirectional"}),
            _mk("enhancer_rna_erna_locus", "Bidirectional enhancer RNA (eRNA) locus", "dna-rna-crispr", "muted_ochre", "transcription_locus", {"mode": "bidirectional"}, "ac_badge"),
            _mk("cleavage_polyadenylation_cpsf", "CPSF cleavage and polyadenylation complex", "proteins-molecules", "dusty_plum", "transcription_locus", {"mode": "polyadenylation"}),
            _mk("alternative_polyadenylation", "Alternative polyadenylation (APA) site choice", "dna-rna-crispr", "sage_teal", "transcription_locus", {"mode": "polyadenylation"}, "arrow_bi"),
            _mk("xrn2_torpedo_termination", "XRN2 torpedo exonuclease termination", "proteins-molecules", "terracotta", "rna_polymerase", {"variant": "termination"}, "arrow_right"),
            _mk("rho_dependent_termination", "Rho hexameric helicase termination", "proteins-molecules", "muted_ochre", "rna_polymerase", {"variant": "termination"}, "hex_left"),
            _mk("intrinsic_terminator_hairpin", "Rho-independent terminator stem-loop", "dna-rna-crispr", "slate_blue", "rna_polymerase", {"variant": "termination"}, "box_locus"),
            _mk("nascent_rna_5prime_capping", "Co-transcriptional 5'-m7G capping", "dna-rna-crispr", "sage_teal", "rna_polymerase", {"variant": "ctd_tail"}, "hex_left"),
            _mk("fact_histone_chaperone_pol", "FACT chaperone facilitating Pol II elongation", "proteins-molecules", "dusty_plum", "nucleosome_array", {"layout": "evicted"}, "arrow_right"),
            _mk("transcription_bursting_pulse", "Episodic transcriptional bursting pulse", "signaling-arrows", "muted_ochre", "epigenetic_assay_signal", {"mode": "peak_track"}, "dual_dot"),
            _mk("pol_ii_backtracking_tfiis", "Pol II backtracking and TFIIS cleavage", "proteins-molecules", "terracotta", "rna_polymerase", {"variant": "pausing"}, "arrow_left"),
            _mk("r_loop_transcription_stall", "Transcription-induced R-loop arrest", "dna-rna-crispr", "terracotta", "dna_topology", {"mode": "r_loop"}, "inhib_bar"),
            _mk("tf_homodimer_dna_motif", "Transcription factor dimer on DNA motif", "proteins-molecules", "slate_blue", "transcription_locus", {"mode": "enhanceosome"}, "dual_dot"),
            _mk("nuclear_receptor_ligand_tf", "Ligand-activated nuclear receptor TF", "proteins-molecules", "muted_ochre", "transcription_locus", {"mode": "promoter_tss"}, "hmc_badge"),
            _mk("transcriptional_repressor_block", "Transcriptional repressor blocking promoter", "signaling-arrows", "terracotta", "transcription_locus", {"mode": "promoter_tss"}, "inhib_bar"),
            _mk("coactivator_mediator_loop", "Coactivator-Mediator enhancer bridge", "proteins-molecules", "sage_teal", "chromatin_loop", {"mode": "enhancer_promoter"}, "act_arrow"),
            _mk("corepressor_nurd_silencing", "NuRD/SMRT corepressor silencing locus", "proteins-molecules", "terracotta", "chromatin_loop", {"mode": "insulator_wall"}, "inhib_bar"),
            _mk("integrator_complex_attenuate", "Integrator complex premature termination", "proteins-molecules", "dusty_plum", "rna_polymerase", {"variant": "termination"}, "inhib_bar"),
            _mk("super_elongation_complex_sec", "Super elongation complex (SEC)", "proteins-molecules", "sage_teal", "rna_polymerase", {"variant": "mediator"}, "arrow_right"),
            _mk("paf1_elongation_complex", "PAF1 histone-coupled elongation complex", "proteins-molecules", "slate_blue", "rna_polymerase", {"variant": "ctd_tail"}, "ub_badge"),
            _mk("cpg_promoter_broad_tss", "Broad CpG-island dispersed TSS promoter", "dna-rna-crispr", "sage_teal", "cpg_methylation", {"states": ["open", "open", "open", "open"]}, "act_arrow"),
            _mk("poised_promoter_pol_ii", "Poised developmental promoter with Pol II", "dna-rna-crispr", "dusty_plum", "transcription_locus", {"mode": "promoter_tss"}, "me3_badge"),
            _mk("silencer_chromatin_loop", "Distal silencer-promoter repression loop", "dna-rna-crispr", "terracotta", "chromatin_loop", {"mode": "enhancer_promoter"}, "inhib_bar"),
            _mk("locus_control_region_lcr", "Locus control region (LCR) hub", "dna-rna-crispr", "muted_ochre", "chromatin_loop", {"mode": "super_enhancer"}, "arrow_right"),
            _mk("pro_seq_nascent_runon", "Nascent RNA run-on elongation profile", "signaling-arrows", "slate_blue", "epigenetic_assay_signal", {"mode": "peak_track"}, "arrow_right"),
            _mk("tf_footprint_dnase_dip", "Transcription factor DNA footprint profile", "signaling-arrows", "sage_teal", "epigenetic_assay_signal", {"mode": "peak_track"}, "box_locus"),
            _mk("operon_polycistronic_locus", "Bacterial polycistronic operon locus", "dna-rna-crispr", "muted_ochre", "viral_transposon_vector", {"mode": "bicistronic"}),
            _mk("lac_repressor_operator_loop", "Repressor-mediated operator DNA loop", "dna-rna-crispr", "terracotta", "chromatin_loop", {"mode": "tad_ring"}, "inhib_bar"),
            _mk("histone_tail_tf_recruitment", "Histone acetylation recruiting TF complex", "proteins-molecules", "muted_ochre", "chromatin_enzyme_complex", {"mode": "bet_reader"}, "act_arrow"),
            _mk("phase_separated_pol_droplet", "Phase-separated transcriptional droplet", "organelles", "dusty_plum", "transcription_locus", {"mode": "factory"}, "ring_frame"),
        ],
    ),
]


BATCHES_SPEC.extend([
    # =========================================================================
    # BATCH 52: RNA Processing, Epitranscriptomics & Non-Coding RNA (50)
    # =========================================================================
    (
        "eb52_rna_processing_noncoding",
        "RNA Processing, Epitranscriptomics & Non-Coding RNA",
        [
            _mk("spliceosome_active_complex", "Catalytic spliceosome (U1-U6 snRNPs)", "proteins-molecules", "dusty_plum", "spliceosome", {"mode": "active_spliceosome"}),
            _mk("u1_snrnp_5ss_recognition", "U1 snRNP 5'-splice site recognition", "proteins-molecules", "slate_blue", "spliceosome", {"mode": "active_spliceosome"}, "star_left"),
            _mk("u2_snrnp_branchpoint", "U2 snRNP branchpoint adenosine pairing", "proteins-molecules", "sage_teal", "spliceosome", {"mode": "active_spliceosome"}, "dual_dot"),
            _mk("u4_u6_u5_tri_snrnp", "U4/U6.U5 tri-snRNP spliceosome recruitment", "proteins-molecules", "muted_ochre", "spliceosome", {"mode": "active_spliceosome"}, "tri_dot"),
            _mk("intron_lariat_excision", "Excised intron lariat and ligated exons", "dna-rna-crispr", "dusty_plum", "spliceosome", {"mode": "lariat"}),
            _mk("exon_skipping_alt_splicing", "Alternative splicing exon skipping", "dna-rna-crispr", "slate_blue", "spliceosome", {"mode": "exon_skipping"}),
            _mk("mutually_exclusive_exons", "Mutually exclusive alternative exons", "dna-rna-crispr", "sage_teal", "spliceosome", {"mode": "mutually_exclusive"}),
            _mk("intron_retention_isoform", "Intron retention mRNA isoform", "dna-rna-crispr", "terracotta", "spliceosome", {"mode": "intron_retention"}),
            _mk("alt_5prime_splice_site", "Alternative 5'-splice site selection", "dna-rna-crispr", "muted_ochre", "spliceosome", {"mode": "exon_skipping"}, "arrow_left"),
            _mk("alt_3prime_splice_site", "Alternative 3'-splice site selection", "dna-rna-crispr", "dusty_plum", "spliceosome", {"mode": "exon_skipping"}, "arrow_right"),
            _mk("exon_junction_complex_ejc", "Exon junction complex (EJC) on mRNA", "proteins-molecules", "slate_blue", "spliceosome", {"mode": "ejc"}),
            _mk("minor_u12_spliceosome", "Minor U12-dependent spliceosome", "proteins-molecules", "lab_graphite", "spliceosome", {"mode": "active_spliceosome"}, "hex_left"),
            _mk("sr_protein_splicing_enhancer", "SR protein exonic splicing enhancer", "proteins-molecules", "sage_teal", "spliceosome", {"mode": "ejc"}, "act_arrow"),
            _mk("hnrnp_splicing_silencer", "hnRNP splicing silencer blocking exon", "proteins-molecules", "terracotta", "spliceosome", {"mode": "ejc"}, "inhib_bar"),
            _mk("trans_splicing_chimera", "Intermolecular RNA trans-splicing", "dna-rna-crispr", "muted_ochre", "spliceosome", {"mode": "lariat"}, "arrow_bi"),
            _mk("mrna_5prime_m7g_cap", "Mature mRNA with 5'-m7G cap and poly-A tail", "dna-rna-crispr", "slate_blue", "rna_structure", {"mode": "mrna_cap_polya"}),
            _mk("mrna_polya_tail_pabp", "Poly-A tail and deadenylation dynamics", "dna-rna-crispr", "sage_teal", "rna_structure", {"mode": "mrna_cap_polya"}, "arrow_right"),
            _mk("mrna_decapping_dcp2", "mRNA 5'-decapping and decay", "proteins-molecules", "terracotta", "rna_structure", {"mode": "mrna_cap_polya"}, "cut_wedge"),
            _mk("m6a_epitranscriptome_marks", "m6A N6-methyladenosine mRNA marks", "dna-rna-crispr", "muted_ochre", "rna_structure", {"mode": "mrna_cap_polya", "m6a_marks": True}),
            _mk("mettl3_mettl14_m6a_writer", "METTL3-METTL14 m6A methyltransferase", "proteins-molecules", "sage_teal", "rna_structure", {"mode": "mrna_cap_polya", "m6a_marks": True}, "act_arrow"),
            _mk("ythdf_m6a_reader_decay", "YTHDF m6A reader protein complex", "proteins-molecules", "dusty_plum", "rna_structure", {"mode": "mrna_cap_polya", "m6a_marks": True}, "dual_dot"),
            _mk("fto_alkbh5_m6a_eraser", "FTO/ALKBH5 m6A RNA demethylase", "proteins-molecules", "terracotta", "rna_structure", {"mode": "mrna_cap_polya", "m6a_marks": True}, "open_right"),
            _mk("pseudouridine_rna_mod", "Pseudouridine (psi) RNA modification", "dna-rna-crispr", "slate_blue", "rna_structure", {"mode": "mrna_cap_polya"}, "hmc_badge"),
            _mk("m5c_rna_methylation", "5-Methylcytosine (m5C) RNA modification", "dna-rna-crispr", "dusty_plum", "rna_structure", {"mode": "mrna_cap_polya"}, "me3_badge"),
            _mk("adar_a_to_i_editing", "ADAR adenosine-to-inosine RNA editing", "proteins-molecules", "muted_ochre", "rna_structure", {"mode": "adar_editing"}),
            _mk("apobec_c_to_u_rna_editing", "APOBEC cytidine-to-uridine RNA editing", "proteins-molecules", "terracotta", "rna_structure", {"mode": "adar_editing"}, "arrow_right"),
            _mk("lncrna_chromatin_scaffold", "Long non-coding RNA (lncRNA) scaffold", "dna-rna-crispr", "dusty_plum", "rna_structure", {"mode": "lnc_rna"}),
            _mk("lncrna_decoy_sponging", "lncRNA molecular decoy folding", "dna-rna-crispr", "slate_blue", "rna_structure", {"mode": "lnc_rna"}, "inhib_bar"),
            _mk("circrna_backsplice_circle", "Circular RNA (circRNA) back-splice circle", "dna-rna-crispr", "sage_teal", "rna_structure", {"mode": "circ_rna"}),
            _mk("circrna_mirna_sponge", "Circular RNA miRNA-sponging ring", "dna-rna-crispr", "muted_ochre", "rna_structure", {"mode": "circ_rna", "sponges": True}),
            _mk("mirna_risc_repression", "miRNA-loaded RISC translational repression", "dna-rna-crispr", "slate_blue", "small_rna_risc", {"mode": "risc_target"}),
            _mk("sirna_ago2_slicing", "siRNA-guided AGO2 mRNA cleavage", "dna-rna-crispr", "terracotta", "small_rna_risc", {"mode": "risc_target", "cleave": True}),
            _mk("sirna_21nt_overhang_duplex", "21-nt siRNA duplex with 3' overhangs", "dna-rna-crispr", "sage_teal", "small_rna_risc", {"mode": "sirna_duplex"}),
            _mk("dicer_premirna_processing", "Dicer RNase III pre-miRNA cleavage", "proteins-molecules", "muted_ochre", "small_rna_risc", {"mode": "dicer"}),
            _mk("drosha_dgcr8_microprocessor", "Drosha-DGCR8 pri-miRNA microprocessor", "proteins-molecules", "dusty_plum", "small_rna_risc", {"mode": "dicer"}, "star_left"),
            _mk("pirna_ping_pong_cycle", "piRNA-PIWI ping-pong amplification cycle", "signaling-arrows", "terracotta", "small_rna_risc", {"mode": "pirna"}),
            _mk("snorna_cd_box_methylation", "C/D-box snoRNA 2'-O-methylation guide", "dna-rna-crispr", "slate_blue", "rna_structure", {"mode": "snorna"}),
            _mk("snorna_haca_pseudouridine", "H/ACA-box snoRNA pseudouridylation guide", "dna-rna-crispr", "sage_teal", "rna_structure", {"mode": "snorna"}, "hmc_badge"),
            _mk("riboswitch_metabolite_sensor", "Metabolite-sensing RNA riboswitch", "dna-rna-crispr", "muted_ochre", "rna_structure", {"mode": "riboswitch"}),
            _mk("riboswitch_off_terminator", "Ligand-bound OFF riboswitch state", "dna-rna-crispr", "terracotta", "rna_structure", {"mode": "riboswitch"}, "inhib_bar"),
            _mk("hammerhead_ribozyme_core", "Hammerhead catalytic ribozyme core", "dna-rna-crispr", "sage_teal", "rna_structure", {"mode": "ribozyme"}),
            _mk("group_ii_intron_ribozyme", "Self-splicing Group II intron ribozyme", "dna-rna-crispr", "dusty_plum", "rna_structure", {"mode": "ribozyme"}, "ring_frame"),
            _mk("rna_pseudoknot_structure", "H-type RNA pseudoknot tertiary fold", "dna-rna-crispr", "slate_blue", "rna_structure", {"mode": "pseudoknot"}),
            _mk("rna_g_quadruplex_utr", "5'-UTR RNA G-quadruplex regulatory motif", "dna-rna-crispr", "muted_ochre", "dna_topology", {"mode": "g_quadruplex"}, "hex_left"),
            _mk("aso_gapmer_rnaseh_cleave", "Antisense oligonucleotide (ASO) RNase H gapmer", "dna-rna-crispr", "terracotta", "small_rna_risc", {"mode": "sirna_duplex"}, "cut_wedge"),
            _mk("rna_exosome_35_decay", "Nuclear/cytoplasmic RNA exosome complex", "proteins-molecules", "lab_graphite", "chromatin_enzyme_complex", {"mode": "prc2"}, "cut_wedge"),
            _mk("stress_granule_mrnp", "Stress granule mRNP condensate", "organelles", "dusty_plum", "transcription_locus", {"mode": "factory"}, "dual_dot"),
            _mk("p_body_mrna_decay_hub", "Processing body (P-body) mRNA decay hub", "organelles", "terracotta", "transcription_locus", {"mode": "factory"}, "inhib_bar"),
            _mk("exportin5_premirna_export", "Pre-miRNA nuclear export complex", "proteins-molecules", "sage_teal", "small_rna_risc", {"mode": "dicer"}, "arrow_right"),
            _mk("dsrna_innate_sensor_stem", "Long dsRNA duplex hairpin motif", "dna-rna-crispr", "slate_blue", "rna_structure", {"mode": "adar_editing"}, "dual_dot"),
        ],
    ),

    # =========================================================================
    # BATCH 53: Translation, Ribosome Dynamics & Proteostasis (50)
    # =========================================================================
    (
        "eb53_translation_ribosome",
        "Translation, Ribosome Dynamics & Proteostasis",
        [
            _mk("ribosome_80s_elongating", "80S eukaryotic elongating ribosome", "organelles", "slate_blue", "ribosome_complex", {"mode": "80s"}),
            _mk("ribosome_40s_small_subunit", "40S small ribosomal subunit scanning", "organelles", "sage_teal", "ribosome_complex", {"mode": "40s"}),
            _mk("ribosome_60s_large_subunit", "60S large ribosomal subunit exit tunnel", "organelles", "dusty_plum", "ribosome_complex", {"mode": "60s"}),
            _mk("ribosome_70s_prokaryotic", "70S prokaryotic translating ribosome", "organelles", "muted_ochre", "ribosome_complex", {"mode": "80s"}, "box_locus"),
            _mk("mitoribosome_55s_complex", "55S mitochondrial ribosome", "organelles", "terracotta", "ribosome_complex", {"mode": "80s"}, "ring_frame"),
            _mk("polysome_mrna_array", "Polysome translating array on mRNA", "organelles", "slate_blue", "ribosome_complex", {"mode": "polysome"}),
            _mk("circular_polysome_loop", "Circularized polysome translation loop", "organelles", "sage_teal", "ribosome_complex", {"mode": "eif4f_loop"}, "tri_dot"),
            _mk("eif4f_cap_initiation_loop", "eIF4F cap-binding closed-loop initiation", "proteins-molecules", "sage_teal", "ribosome_complex", {"mode": "eif4f_loop"}),
            _mk("43s_preinitiation_complex", "43S pre-initiation scanning complex", "proteins-molecules", "slate_blue", "ribosome_complex", {"mode": "40s"}, "arrow_right"),
            _mk("48s_start_codon_recognition", "48S AUG start-codon recognition complex", "proteins-molecules", "muted_ochre", "ribosome_complex", {"mode": "40s"}, "star_left"),
            _mk("eif2_alpha_stress_block", "Phospho-eIF2alpha integrated stress arrest", "signaling-arrows", "terracotta", "ribosome_complex", {"mode": "40s"}, "atp_top_right"),
            _mk("trna_cloverleaf_secondary", "Cloverleaf tRNA secondary structure", "dna-rna-crispr", "dusty_plum", "trna_charging", {"mode": "cloverleaf"}),
            _mk("aminoacyl_trna_charged", "Charged aminoacyl-tRNA with amino acid", "dna-rna-crispr", "sage_teal", "trna_charging", {"mode": "cloverleaf", "charged": True}),
            _mk("trna_codon_anticodon_pair", "tRNA anticodon-mRNA codon base pairing", "dna-rna-crispr", "slate_blue", "trna_charging", {"mode": "cloverleaf", "charged": True, "codon": True}),
            _mk("aminoacyl_trna_synthetase", "Aminoacyl-tRNA synthetase charging enzyme", "proteins-molecules", "muted_ochre", "trna_charging", {"mode": "synthetase"}),
            _mk("wobble_base_pairing_3rd", "Non-canonical wobble base pairing", "dna-rna-crispr", "terracotta", "trna_charging", {"mode": "wobble"}),
            _mk("initiator_met_trna_i", "Initiator Met-tRNAi scanning complex", "dna-rna-crispr", "sage_teal", "trna_charging", {"mode": "cloverleaf", "charged": True}, "act_arrow"),
            _mk("selenocysteine_trna_sec", "Selenocysteine tRNA UGA recoding", "dna-rna-crispr", "muted_ochre", "trna_charging", {"mode": "cloverleaf", "charged": True}, "hmc_badge"),
            _mk("amber_suppressor_trna", "Amber stop-codon suppressor tRNA", "dna-rna-crispr", "dusty_plum", "trna_charging", {"mode": "wobble"}, "star_left"),
            _mk("peptidyl_transferase_center", "Ribosomal peptidyl transferase center", "proteins-molecules", "slate_blue", "ribosome_complex", {"mode": "60s"}, "act_arrow"),
            _mk("ef1a_trna_delivery_gtp", "eEF1A-GTP aminoacyl-tRNA delivery", "proteins-molecules", "muted_ochre", "ribosome_complex", {"mode": "80s"}, "atp_top_right"),
            _mk("ef2_ribosome_translocation", "eEF2-GTP ribosomal translocation step", "proteins-molecules", "sage_teal", "ribosome_complex", {"mode": "80s"}, "arrow_right"),
            _mk("ribosome_stalling_pause", "Ribosome stalling on rare codon tract", "organelles", "terracotta", "ribosome_complex", {"mode": "80s"}, "inhib_bar"),
            _mk("ribosome_disome_collision", "Collided disome ribosome traffic jam", "organelles", "terracotta", "ribosome_complex", {"mode": "disome"}),
            _mk("rqc_ribosome_quality_ctrl", "Ribosome-associated quality control (RQC)", "proteins-molecules", "dusty_plum", "ribosome_complex", {"mode": "disome"}, "ub_badge"),
            _mk("no_go_mrna_decay_ngd", "No-go mRNA decay (NGD) endonucleolytic cut", "dna-rna-crispr", "terracotta", "ribosome_complex", {"mode": "disome"}, "cut_wedge"),
            _mk("nonstop_mrna_decay_nsd", "Nonstop mRNA decay (NSD) at poly-A tail", "dna-rna-crispr", "muted_ochre", "ribosome_complex", {"mode": "80s"}, "tri_dot"),
            _mk("nmd_nonsense_mediated_decay", "Nonsense-mediated mRNA decay (NMD)", "dna-rna-crispr", "terracotta", "ribosome_complex", {"mode": "nmd"}),
            _mk("upf1_smg_nmd_surveillance", "UPF1-SMG NMD surveillance assembly", "proteins-molecules", "dusty_plum", "ribosome_complex", {"mode": "nmd"}, "atp_top_right"),
            _mk("ires_cap_independent_init", "IRES cap-independent translation initiation", "dna-rna-crispr", "sage_teal", "ribosome_complex", {"mode": "ires"}),
            _mk("programmed_frameshifting", "Programmed -1 ribosomal frameshifting", "dna-rna-crispr", "muted_ochre", "rna_structure", {"mode": "pseudoknot"}, "arrow_left"),
            _mk("uorf_upstream_regulation", "Upstream ORF (uORF) translational repression", "dna-rna-crispr", "slate_blue", "ribosome_complex", {"mode": "nmd"}, "inhib_bar"),
            _mk("srp_er_translocon_docking", "SRP-mediated ribosome docking on Sec61", "organelles", "slate_blue", "ribosome_complex", {"mode": "srp_translocon"}),
            _mk("sec61_cotranslational_insert", "Sec61 co-translational protein translocation", "organelles", "sage_teal", "ribosome_complex", {"mode": "srp_translocon"}, "arrow_right"),
            _mk("cotranslational_chaperone", "Co-translational nascent chain folding", "proteins-molecules", "muted_ochre", "ribosome_complex", {"mode": "80s"}, "dual_dot"),
            _mk("trigger_factor_exit_tunnel", "Exit-tunnel chaperone cradling nascent chain", "proteins-molecules", "sage_teal", "ribosome_complex", {"mode": "60s"}, "dual_dot"),
            _mk("erf1_erf3_termination", "eRF1/eRF3 stop-codon translation termination", "proteins-molecules", "terracotta", "ribosome_complex", {"mode": "80s"}, "cut_wedge"),
            _mk("abce1_ribosome_recycling", "ABCE1 ATP-driven ribosome subunit splitting", "proteins-molecules", "muted_ochre", "ribosome_complex", {"mode": "60s"}, "arrow_bi"),
            _mk("ribosome_profiling_ribo_seq", "Ribosome profiling (Ribo-seq) footprint track", "signaling-arrows", "slate_blue", "epigenetic_assay_signal", {"mode": "peak_track"}, "tri_dot"),
            _mk("polysome_gradient_profile", "Sucrose-gradient polysome fractionation peaks", "labware-assays", "sage_teal", "epigenetic_assay_signal", {"mode": "peak_track"}, "hex_left"),
            _mk("puromycin_nascent_release", "Puromycin premature nascent chain release", "proteins-molecules", "terracotta", "ribosome_complex", {"mode": "60s"}, "open_right"),
            _mk("cycloheximide_elong_block", "Cycloheximide ribosome elongation block", "proteins-molecules", "lab_graphite", "ribosome_complex", {"mode": "80s"}, "sq_right"),
            _mk("ribosome_biogenesis_nucleolus", "Nucleolar pre-ribosome biogenesis", "organelles", "dusty_plum", "ribosome_complex", {"mode": "60s"}, "ring_frame"),
            _mk("trna_epitranscriptome_mod", "Anticodon-loop tRNA base modification", "dna-rna-crispr", "muted_ochre", "trna_charging", {"mode": "cloverleaf"}, "me3_badge"),
            _mk("trna_derived_fragment_trf", "Stress-induced tRNA-derived fragment (tRF)", "dna-rna-crispr", "terracotta", "trna_charging", {"mode": "cloverleaf"}, "cut_wedge"),
            _mk("ribosome_hibernation_dimer", "Hibernating 100S ribosome dimer", "organelles", "lab_graphite", "ribosome_complex", {"mode": "disome"}, "inhib_bar"),
            _mk("codon_optimality_gradient", "Codon optimality translation velocity", "signaling-arrows", "sage_teal", "ribosome_complex", {"mode": "polysome"}, "arrow_right"),
            _mk("ribosome_shunting_bypass", "Ribosome shunting across structured leader", "dna-rna-crispr", "dusty_plum", "ribosome_complex", {"mode": "ires"}, "arrow_right"),
            _mk("stop_codon_readthrough", "Translational stop-codon readthrough", "dna-rna-crispr", "muted_ochre", "ribosome_complex", {"mode": "nmd"}, "act_arrow"),
            _mk("tmrna_trans_translation", "Bacterial tmRNA ribosome rescue", "dna-rna-crispr", "sage_teal", "trna_charging", {"mode": "synthetase"}, "arrow_right"),
        ],
    ),

    # =========================================================================
    # BATCH 54: CRISPR & Precision Genome Engineering (50)
    # =========================================================================
    (
        "eb54_crispr_genome_editing",
        "CRISPR & Precision Genome Engineering",
        [
            _mk("cas12a_cpf1_staggered_cut", "Cas12a (Cpf1) staggered-cut RNP", "dna-rna-crispr", "slate_blue", "crispr_nuclease", {"mode": "cas12a"}),
            _mk("cas12a_multiplex_crrna", "Cas12a multiplex crRNA array processing", "dna-rna-crispr", "sage_teal", "crispr_nuclease", {"mode": "cas12a"}, "tri_dot"),
            _mk("cas13a_rna_collateral_cut", "Cas13a RNA-guided collateral ribonuclease", "dna-rna-crispr", "dusty_plum", "crispr_nuclease", {"mode": "cas13"}),
            _mk("cas13d_rx_rna_knockdown", "Cas13d (CasRx) targeted RNA knockdown", "dna-rna-crispr", "terracotta", "crispr_nuclease", {"mode": "cas13"}, "cut_wedge"),
            _mk("cas13_repair_rna_base_edit", "dCas13-ADAR RNA base editor", "dna-rna-crispr", "muted_ochre", "crispr_nuclease", {"mode": "cas13"}, "hmc_badge"),
            _mk("casx_cas12e_compact_rnp", "CasX (Cas12e) compact genome editor", "dna-rna-crispr", "slate_blue", "crispr_nuclease", {"mode": "compact_cas"}),
            _mk("casmini_cas12f_ultracompact", "CasMini (Cas12f) ultra-compact editor", "dna-rna-crispr", "sage_teal", "crispr_nuclease", {"mode": "compact_cas"}, "star_left"),
            _mk("casphi_cas12j_phage_editor", "CasPhi (Cas12j) hypercompact phage nuclease", "dna-rna-crispr", "dusty_plum", "crispr_nuclease", {"mode": "compact_cas"}, "hex_left"),
            _mk("type1_cascade_cas3_shredder", "Type I-E Cascade-Cas3 long-range deletion", "dna-rna-crispr", "terracotta", "crispr_nuclease", {"mode": "cascade_cas3"}),
            _mk("dual_sgrna_excision", "Dual-sgRNA targeted genomic deletion", "dna-rna-crispr", "terracotta", "crispr_nuclease", {"mode": "dual_sgrna"}),
            _mk("dual_sgrna_inversion", "Dual-sgRNA targeted genomic inversion", "dna-rna-crispr", "dusty_plum", "crispr_nuclease", {"mode": "dual_sgrna"}, "arrow_bi"),
            _mk("hdr_homology_donor_knockin", "CRISPR HDR donor template knock-in", "dna-rna-crispr", "sage_teal", "crispr_nuclease", {"mode": "hdr_donor"}),
            _mk("ssodn_short_repair_template", "Single-stranded oligodeoxynucleotide (ssODN) HDR", "dna-rna-crispr", "slate_blue", "crispr_nuclease", {"mode": "hdr_donor"}, "arrow_right"),
            _mk("hiti_homology_independent", "HITI homology-independent targeted insertion", "dna-rna-crispr", "muted_ochre", "crispr_nuclease", {"mode": "hdr_donor"}, "box_locus"),
            _mk("cast_crispr_transposase", "CRISPR-associated transposase (CAST) insertion", "dna-rna-crispr", "muted_ochre", "crispr_nuclease", {"mode": "cast_transposase"}),
            _mk("paste_serine_integrase", "PASTE programmable serine-integrase knock-in", "dna-rna-crispr", "sage_teal", "crispr_nuclease", {"mode": "cast_transposase"}, "act_arrow"),
            _mk("twin_prime_editing_pe", "Twin prime editing (twinPE) flap replacement", "dna-rna-crispr", "slate_blue", "crispr_nuclease", {"mode": "prime_editor"}, "act_arrow"),
            _mk("bridge_rna_is110_recombinase", "IS110 bridge RNA programmable recombinase", "dna-rna-crispr", "dusty_plum", "crispr_nuclease", {"mode": "bridge_rna"}),
            _mk("bridge_rna_insertion", "Bridge RNA targeted DNA insertion", "dna-rna-crispr", "sage_teal", "crispr_nuclease", {"mode": "bridge_rna"}, "arrow_right"),
            _mk("bridge_rna_inversion", "Bridge RNA targeted DNA inversion", "dna-rna-crispr", "terracotta", "crispr_nuclease", {"mode": "bridge_rna"}, "arrow_bi"),
            _mk("talen_foki_dimer_nuclease", "TALEN paired repeat array and FokI dimer", "proteins-molecules", "slate_blue", "engineered_nuclease", {"mode": "talen"}),
            _mk("zfn_zinc_finger_nuclease", "Zinc-finger nuclease (ZFN) FokI dimer", "proteins-molecules", "sage_teal", "engineered_nuclease", {"mode": "zfn"}),
            _mk("meganuclease_homing_enzyme", "Engineered homing meganuclease", "proteins-molecules", "muted_ochre", "engineered_nuclease", {"mode": "meganuclease"}),
            _mk("mega_tal_hybrid_nuclease", "MegaTAL chimeric TALE-meganuclease", "proteins-molecules", "dusty_plum", "engineered_nuclease", {"mode": "meganuclease"}, "dual_dot"),
            _mk("mitochondrial_ddcbe_editor", "Mitochondrial DdCBE TALE split base editor", "organelles", "terracotta", "crispr_nuclease", {"mode": "ddcbe"}),
            _mk("mitochondrial_tale_a_editor", "Mitochondrial TALED adenine base editor", "organelles", "muted_ochre", "crispr_nuclease", {"mode": "ddcbe"}, "act_arrow"),
            _mk("mito_talen_heteroplasmy", "Mitochondrial mitoTALEN heteroplasmy shift", "organelles", "slate_blue", "crispr_nuclease", {"mode": "ddcbe"}, "cut_wedge"),
            _mk("cytosine_base_editor_cbe", "Cytosine base editor (CBE) C-to-T", "dna-rna-crispr", "slate_blue", "epigenome_editor", {"effector": "dnmt"}, "arrow_right"),
            _mk("adenine_base_editor_abe", "Adenine base editor (ABE) A-to-G", "dna-rna-crispr", "sage_teal", "epigenome_editor", {"effector": "tet"}, "arrow_right"),
            _mk("dual_base_editor_acbe", "Dual adenine-cytosine base editor", "dna-rna-crispr", "dusty_plum", "epigenome_editor", {"effector": "suntag"}, "arrow_bi"),
            _mk("glycosylase_base_editor_cgbe", "C-to-G glycosylase base editor (CGBE)", "dna-rna-crispr", "muted_ochre", "epigenome_editor", {"effector": "hat"}, "arrow_right"),
            _mk("cas9_nickase_paired_offset", "Paired Cas9 nickases offset double nick", "dna-rna-crispr", "sage_teal", "crispr_nuclease", {"mode": "dual_sgrna"}, "cut_wedge"),
            _mk("high_fidelity_cas9_hifi", "High-fidelity engineered Cas9 variant", "dna-rna-crispr", "slate_blue", "crispr_nuclease", {"mode": "compact_cas"}, "act_arrow"),
            _mk("pamless_spry_cas9", "Near-PAMless SpRY Cas9 nuclease", "dna-rna-crispr", "muted_ochre", "crispr_nuclease", {"mode": "compact_cas"}, "dual_dot"),
            _mk("anti_crispr_acr_inhibitor", "Anti-CRISPR (Acr) protein inhibitor", "proteins-molecules", "terracotta", "crispr_nuclease", {"mode": "cas12a"}, "inhib_bar"),
            _mk("split_cas9_inducible", "Chemically inducible split-Cas9", "dna-rna-crispr", "dusty_plum", "crispr_nuclease", {"mode": "cas12a"}, "dual_dot"),
            _mk("opto_crispr_light_gated", "Light-gated optogenetic CRISPR editor", "dna-rna-crispr", "muted_ochre", "epigenome_editor", {"effector": "vp64"}, "atp_top_left"),
            _mk("crispr_pooled_screen_lib", "Pooled CRISPR sgRNA perturbation screen", "labware-assays", "slate_blue", "sequencing_library", {"mode": "umi_barcode"}, "tri_dot"),
            _mk("crispr_off_target_bulge", "sgRNA-DNA off-target mismatch bulge", "dna-rna-crispr", "terracotta", "dna_break_repair", {"lesion": "mismatch_bulge"}, "inhib_bar"),
            _mk("cas9_rnp_electroporation", "Pre-assembled Cas9 RNP complex", "dna-rna-crispr", "sage_teal", "crispr_nuclease", {"mode": "compact_cas"}, "ring_frame"),
            _mk("pegrna_engineered_epegrna", "Engineered pegRNA with 3' protective motif", "dna-rna-crispr", "dusty_plum", "rna_structure", {"mode": "pseudoknot"}, "act_arrow"),
            _mk("bxb1_serine_integrase", "Bxb1 large serine integrase tetramer", "proteins-molecules", "sage_teal", "engineered_nuclease", {"mode": "recombinase"}),
            _mk("phi_c31_integrase_synapse", "PhiC31 integrase attB/attP recombination", "proteins-molecules", "slate_blue", "engineered_nuclease", {"mode": "recombinase"}, "arrow_right"),
            _mk("retrons_msdna_template", "Bacterial retron msDNA editing template", "dna-rna-crispr", "muted_ochre", "crispr_nuclease", {"mode": "hdr_donor"}, "hex_left"),
            _mk("fanzor_eukaryotic_omega", "Fanzor eukaryotic RNA-guided endonuclease", "dna-rna-crispr", "dusty_plum", "crispr_nuclease", {"mode": "compact_cas"}, "open_right"),
            _mk("iscb_omega_ancestor", "IscB ancestral compact RNA-guided nuclease", "dna-rna-crispr", "lab_graphite", "crispr_nuclease", {"mode": "compact_cas"}, "box_locus"),
            _mk("tnpb_compact_transposon_nuc", "TnpB transposon-encoded RNA-guided nuclease", "dna-rna-crispr", "terracotta", "crispr_nuclease", {"mode": "compact_cas"}, "cut_wedge"),
            _mk("gene_drive_homing_cassette", "CRISPR homing gene-drive conversion", "dna-rna-crispr", "terracotta", "crispr_nuclease", {"mode": "hdr_donor"}, "arrow_bi"),
            _mk("base_editing_bystander_win", "Base editor activity window schematic", "signaling-arrows", "muted_ochre", "cpg_methylation", {"states": ["open", "me1", "hmc", "open", "open"]}, "box_locus"),
            _mk("crispr_diagnostic_sherlock", "CRISPR-Cas13 diagnostic collateral reporter", "labware-assays", "sage_teal", "crispr_nuclease", {"mode": "cas13"}, "atp_top_right"),
        ],
    ),

    # =========================================================================
    # BATCH 55: Chromosomes, Telomeres & Cytogenetics (50)
    # =========================================================================
    (
        "eb55_chromosomes_cytogenetics",
        "Chromosomes, Telomeres & Cytogenetics",
        [
            _mk("metaphase_chromosome_banded", "G-banded metaphase chromosome", "dna-rna-crispr", "slate_blue", "chromosome_karyotype", {"mode": "metaphase"}),
            _mk("telomere_tloop_shelterin", "Telomere T-loop with shelterin cap", "dna-rna-crispr", "sage_teal", "chromosome_karyotype", {"mode": "telomere_tloop"}),
            _mk("telomerase_tert_terc", "Telomerase TERT-TERC ribonucleoprotein", "proteins-molecules", "muted_ochre", "chromosome_karyotype", {"mode": "telomerase"}),
            _mk("telomere_attrition_short", "Shortened telomere end-replication crisis", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "telomere_tloop"}, "inhib_bar"),
            _mk("alt_telomere_lengthening", "Alternative lengthening of telomeres (ALT)", "dna-rna-crispr", "dusty_plum", "chromosome_karyotype", {"mode": "telomere_tloop"}, "act_arrow"),
            _mk("telomere_g4_overhang", "Telomeric 3'-overhang G-quadruplex", "dna-rna-crispr", "muted_ochre", "dna_topology", {"mode": "g_quadruplex"}, "box_locus"),
            _mk("centromere_cenpa_kinetochore", "Centromere CENP-A and outer kinetochore", "organelles", "slate_blue", "chromosome_karyotype", {"mode": "centromere"}),
            _mk("centromere_alpha_satellite", "Pericentromeric alpha-satellite chromatin", "dna-rna-crispr", "dusty_plum", "chromosome_karyotype", {"mode": "centromere"}, "me3_badge"),
            _mk("reciprocal_translocation", "Balanced reciprocal chromosomal translocation", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "translocation"}),
            _mk("robertsonian_translocation", "Robertsonian acrocentric fusion translocation", "dna-rna-crispr", "dusty_plum", "chromosome_karyotype", {"mode": "translocation"}, "arrow_bi"),
            _mk("philadelphia_fusion_chr", "Balanced oncogenic fusion chromosome", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "translocation"}, "star_left"),
            _mk("pericentric_inversion", "Pericentric chromosomal inversion", "dna-rna-crispr", "slate_blue", "chromosome_karyotype", {"mode": "inversion"}),
            _mk("paracentric_inversion", "Paracentric single-arm inversion", "dna-rna-crispr", "muted_ochre", "chromosome_karyotype", {"mode": "inversion"}, "box_locus"),
            _mk("interstitial_deletion", "Interstitial chromosomal deletion", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "deletion"}),
            _mk("terminal_chr_deletion", "Terminal chromosomal tip deletion", "dna-rna-crispr", "muted_ochre", "chromosome_karyotype", {"mode": "deletion"}, "cut_wedge"),
            _mk("tandem_chr_duplication", "Tandem chromosomal segment duplication", "dna-rna-crispr", "sage_teal", "chromosome_karyotype", {"mode": "duplication"}),
            _mk("inverted_chr_duplication", "Inverted chromosomal duplication", "dna-rna-crispr", "slate_blue", "chromosome_karyotype", {"mode": "duplication"}, "arrow_bi"),
            _mk("ring_chromosome_aberration", "Ring chromosome with terminal fusion", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "ring_chromosome"}),
            _mk("isochromosome_mirror_arms", "Isochromosome symmetric mirror arms", "dna-rna-crispr", "dusty_plum", "chromosome_karyotype", {"mode": "metaphase"}, "arrow_bi"),
            _mk("dicentric_chromosome_fusion", "Dicentric chromosome with two centromeres", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "duplication"}, "dual_dot"),
            _mk("acentric_chr_fragment", "Acentric broken chromosome fragment", "dna-rna-crispr", "lab_graphite", "chromosome_karyotype", {"mode": "deletion"}, "open_right"),
            _mk("ecdna_oncogene_hub", "Extrachromosomal DNA (ecDNA) oncogene hub", "dna-rna-crispr", "terracotta", "nuclear_aberration", {"mode": "ecdna"}),
            _mk("ecdna_double_minutes", "Paired double-minute acentric rings", "dna-rna-crispr", "dusty_plum", "nuclear_aberration", {"mode": "ecdna"}, "dual_dot"),
            _mk("micronucleus_lagging_chr", "Micronucleus with lagging chromosome", "organelles", "terracotta", "nuclear_aberration", {"mode": "micronucleus"}),
            _mk("micronucleus_rupture_cgas", "Ruptured micronucleus envelope leak", "organelles", "muted_ochre", "nuclear_aberration", {"mode": "micronucleus"}, "cut_wedge"),
            _mk("chromothripsis_shattering", "Chromothripsis catastrophic shattering", "dna-rna-crispr", "terracotta", "nuclear_aberration", {"mode": "chromothripsis"}),
            _mk("chromoplexy_chain_rearrange", "Chromoplexy chained chromosomal rearrangements", "dna-rna-crispr", "dusty_plum", "nuclear_aberration", {"mode": "chromothripsis"}, "arrow_bi"),
            _mk("anaphase_chromatin_bridge", "Mitotic anaphase chromatin bridge", "organelles", "terracotta", "nuclear_aberration", {"mode": "anaphase_bridge"}),
            _mk("ultrafine_anaphase_bridge", "Ultrafine DNA anaphase bridge (UFB)", "organelles", "slate_blue", "nuclear_aberration", {"mode": "anaphase_bridge"}, "arrow_bi"),
            _mk("breakage_fusion_bridge_bfb", "Breakage-fusion-bridge (BFB) cycle", "signaling-arrows", "terracotta", "nuclear_aberration", {"mode": "anaphase_bridge"}, "ring_frame"),
            _mk("karyotype_ideogram_array", "Human karyotype ideogram array", "labware-assays", "slate_blue", "chromosome_karyotype", {"mode": "karyotype"}),
            _mk("trisomy_aneuploidy_trio", "Trisomy aneuploidy chromosome trio", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "karyotype"}, "tri_dot"),
            _mk("monosomy_aneuploidy_loss", "Monosomy chromosome loss", "dna-rna-crispr", "muted_ochre", "chromosome_karyotype", {"mode": "karyotype"}, "open_right"),
            _mk("polyploidy_whole_genome", "Whole-genome doubling polyploidy", "dna-rna-crispr", "dusty_plum", "chromosome_karyotype", {"mode": "karyotype"}, "act_arrow"),
            _mk("fish_break_apart_probe", "Interphase FISH break-apart probe signals", "labware-assays", "sage_teal", "nuclear_aberration", {"mode": "fish"}),
            _mk("fish_dual_fusion_probe", "Interphase FISH dual-fusion signal", "labware-assays", "muted_ochre", "nuclear_aberration", {"mode": "fish"}, "dual_dot"),
            _mk("sister_chromatid_exchange", "Sister chromatid exchange (SCE) crossover", "dna-rna-crispr", "sage_teal", "chromosome_karyotype", {"mode": "metaphase"}, "dual_dot"),
            _mk("meiotic_synaptonemal_bivalent", "Meiotic homologous chromosome synapsis", "dna-rna-crispr", "dusty_plum", "holliday_junction", {"mode": "double_hj"}, "box_locus"),
            _mk("chiasma_meiotic_crossover", "Meiotic chiasma recombination crossover", "dna-rna-crispr", "slate_blue", "holliday_junction", {"mode": "open_x"}, "box_locus"),
            _mk("metacentric_chromosome", "Metacentric chromosome architecture", "dna-rna-crispr", "sage_teal", "chromosome_karyotype", {"mode": "metaphase"}, "star_left"),
            _mk("acrocentric_sat_chromosome", "Acrocentric chromosome with satellite stalk", "dna-rna-crispr", "lab_graphite", "chromosome_karyotype", {"mode": "metaphase"}, "hex_left"),
            _mk("polytene_giant_chromosome", "Polytene banded giant chromosome", "dna-rna-crispr", "muted_ochre", "chromosome_karyotype", {"mode": "duplication"}, "box_locus"),
            _mk("homogeneously_staining_hsr", "Homogeneously staining region (HSR) amplicon", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "duplication"}, "act_arrow"),
            _mk("chromosome_territory_nuc", "Interphase nuclear chromosome territories", "organelles", "slate_blue", "nuclear_aberration", {"mode": "fish"}, "ring_frame"),
            _mk("copy_number_gain_profile", "Copy-number gain (CNV) cytogenetic track", "signaling-arrows", "sage_teal", "epigenetic_assay_signal", {"mode": "peak_track"}, "sq_right"),
            _mk("loss_of_heterozygosity_loh", "Copy-neutral loss of heterozygosity (LOH)", "signaling-arrows", "terracotta", "epigenetic_assay_signal", {"mode": "imprinting"}, "arrow_bi"),
            _mk("fragile_site_chr_gap", "Common fragile site chromatid break", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "deletion"}, "star_left"),
            _mk("spindle_merotelic_attach", "Merotelic kinetochore-spindle attachment", "organelles", "terracotta", "chromosome_karyotype", {"mode": "centromere"}, "inhib_bar"),
            _mk("cohesin_separase_cleavage", "Separase cleavage of centromeric cohesin", "proteins-molecules", "muted_ochre", "chromatin_loop", {"mode": "cohesin_ring"}, "cut_wedge"),
            _mk("telomere_fusion_crisis", "End-to-end dicentric telomere fusion", "dna-rna-crispr", "terracotta", "chromosome_karyotype", {"mode": "ring_chromosome"}, "dual_dot"),
        ],
    ),

    # =========================================================================
    # BATCH 56: Genomics Library Constructs & Synthetic Genetics (50)
    # =========================================================================
    (
        "eb56_genomics_library_constructs",
        "Genomics Library Constructs & Synthetic Genetics",
        [
            _mk("paired_end_y_adapter_lib", "Paired-end forked Y-adapter library molecule", "labware-assays", "slate_blue", "sequencing_library", {"mode": "paired_end"}),
            _mk("dual_indexed_library_mol", "Unique dual-indexed (UDI) sequencing fragment", "labware-assays", "sage_teal", "sequencing_library", {"mode": "paired_end"}, "dual_dot"),
            _mk("umi_molecular_barcode_read", "UMI unique molecular identifier library read", "labware-assays", "muted_ochre", "sequencing_library", {"mode": "umi_barcode"}),
            _mk("cell_barcode_umi_capture", "Single-cell barcode and UMI transcript construct", "labware-assays", "slate_blue", "sequencing_library", {"mode": "umi_barcode"}, "hex_left"),
            _mk("tn5_transposome_tagment", "Tn5 transposome simultaneous tagmentation", "labware-assays", "dusty_plum", "sequencing_library", {"mode": "tn5_tagmentation"}),
            _mk("atac_seq_tn5_insertion", "ATAC-seq open-chromatin Tn5 insertion", "labware-assays", "sage_teal", "sequencing_library", {"mode": "tn5_tagmentation"}, "act_arrow"),
            _mk("cut_and_tag_pA_tn5", "CUT&Tag antibody-tethered pA-Tn5 profiling", "labware-assays", "muted_ochre", "sequencing_library", {"mode": "chip_pulldown"}, "cut_wedge"),
            _mk("chip_seq_immunoprecip", "ChIP-seq crosslinked chromatin pulldown", "labware-assays", "slate_blue", "sequencing_library", {"mode": "chip_pulldown"}),
            _mk("cut_and_run_mnase_cleave", "CUT&RUN targeted chromatin cleavage", "labware-assays", "terracotta", "sequencing_library", {"mode": "chip_pulldown"}, "arrow_right"),
            _mk("circular_consensus_dumbbell", "Circular consensus hairpin-capped dsDNA read", "labware-assays", "sage_teal", "sequencing_library", {"mode": "circular_consensus"}),
            _mk("long_read_rolling_pass", "Multi-pass circular consensus polymerase read", "labware-assays", "dusty_plum", "sequencing_library", {"mode": "circular_consensus"}, "ring_frame"),
            _mk("protein_pore_translocation", "Transmembrane protein pore ssDNA translocation", "labware-assays", "slate_blue", "sequencing_library", {"mode": "protein_pore"}),
            _mk("direct_rna_pore_read", "Direct native RNA strand pore translocation", "labware-assays", "dusty_plum", "sequencing_library", {"mode": "protein_pore"}, "hmc_badge"),
            _mk("hybrid_capture_bait_probe", "Target-enrichment hybrid capture bait", "labware-assays", "muted_ochre", "sequencing_library", {"mode": "chip_pulldown"}, "hmc_badge"),
            _mk("amplicon_pcr_library", "Targeted multiplex PCR amplicon construct", "labware-assays", "terracotta", "sequencing_library", {"mode": "umi_barcode"}, "arrow_bi"),
            _mk("spatial_barcoded_capture", "Spatial transcriptomics barcoded capture oligo", "labware-assays", "sage_teal", "sequencing_library", {"mode": "umi_barcode"}, "sq_right"),
            _mk("lentiviral_provirus_vector", "Integrated lentiviral provirus construct", "dna-rna-crispr", "slate_blue", "viral_transposon_vector", {"mode": "lentivirus"}),
            _mk("sin_lentivirus_3ltr_del", "Self-inactivating (SIN) lentiviral vector", "dna-rna-crispr", "sage_teal", "viral_transposon_vector", {"mode": "lentivirus"}, "cut_wedge"),
            _mk("aav_itr_expression_genome", "Recombinant AAV ITR-flanked vector genome", "dna-rna-crispr", "muted_ochre", "viral_transposon_vector", {"mode": "aav_itr"}),
            _mk("sc_aav_self_complementary", "Self-complementary AAV (scAAV) hairpin genome", "dna-rna-crispr", "dusty_plum", "viral_transposon_vector", {"mode": "aav_itr"}, "arrow_bi"),
            _mk("piggybac_transposon_vector", "PiggyBac ITR transposon cargo vector", "dna-rna-crispr", "sage_teal", "viral_transposon_vector", {"mode": "transposon"}),
            _mk("sleeping_beauty_transposon", "Sleeping Beauty Tc1/mariner transposon vector", "dna-rna-crispr", "slate_blue", "viral_transposon_vector", {"mode": "transposon"}, "star_left"),
            _mk("tol2_transposon_cassette", "Tol2 vertebrate transposon insertion cassette", "dna-rna-crispr", "muted_ochre", "viral_transposon_vector", {"mode": "transposon"}, "arrow_right"),
            _mk("cre_loxp_excision_cassette", "Cre-LoxP conditional excision cassette", "dna-rna-crispr", "terracotta", "viral_transposon_vector", {"mode": "cre_loxp"}),
            _mk("cre_flex_dio_inversion", "Cre-dependent FLEX/DIO inversion switch", "dna-rna-crispr", "dusty_plum", "viral_transposon_vector", {"mode": "cre_loxp"}, "arrow_bi"),
            _mk("flp_frt_recombinase_switch", "Flp-FRT site-specific recombination cassette", "dna-rna-crispr", "sage_teal", "viral_transposon_vector", {"mode": "cre_loxp"}, "dual_dot"),
            _mk("dre_rox_orthogonal_switch", "Dre-Rox orthogonal recombinase cassette", "dna-rna-crispr", "slate_blue", "viral_transposon_vector", {"mode": "cre_loxp"}, "hex_left"),
            _mk("tet_on_dox_inducible", "Tet-On doxycycline-inducible expression cassette", "dna-rna-crispr", "sage_teal", "viral_transposon_vector", {"mode": "tet_on_off"}),
            _mk("tet_off_dox_repressible", "Tet-Off doxycycline-repressible cassette", "dna-rna-crispr", "terracotta", "viral_transposon_vector", {"mode": "tet_on_off"}, "inhib_bar"),
            _mk("bicistronic_ires_cassette", "Bicistronic IRES dual-gene construct", "dna-rna-crispr", "slate_blue", "viral_transposon_vector", {"mode": "bicistronic"}),
            _mk("self_cleaving_2a_peptide", "Self-cleaving P2A/T2A bicistronic construct", "dna-rna-crispr", "muted_ochre", "viral_transposon_vector", {"mode": "bicistronic", "is_2a": True}),
            _mk("tricistronic_2a_array", "Polycistronic multi-2A expression array", "dna-rna-crispr", "sage_teal", "viral_transposon_vector", {"mode": "bicistronic", "is_2a": True}, "tri_dot"),
            _mk("inducible_degron_aid_tag", "Auxin-inducible degron (AID) tagged allele", "proteins-molecules", "terracotta", "viral_transposon_vector", {"mode": "bicistronic", "is_2a": True}, "ub_badge"),
            _mk("attp_landing_pad_locus", "Safe-harbor attP genomic landing pad", "dna-rna-crispr", "dusty_plum", "viral_transposon_vector", {"mode": "cre_loxp"}, "box_locus"),
            _mk("split_intein_protein_splice", "Split-intein trans-splicing dual-vector construct", "proteins-molecules", "slate_blue", "viral_transposon_vector", {"mode": "aav_itr"}, "dual_dot"),
            _mk("bidirectional_dual_promoter", "Bidirectional dual-transgene promoter vector", "dna-rna-crispr", "muted_ochre", "transcription_locus", {"mode": "bidirectional"}, "box_locus"),
            _mk("barcoded_lineage_tracing", "CRISPR evolving barcode lineage-tracing array", "dna-rna-crispr", "dusty_plum", "sequencing_library", {"mode": "umi_barcode"}, "cut_wedge"),
            _mk("mpra_enhancer_reporter", "MPRA barcoded enhancer reporter library", "labware-assays", "sage_teal", "sequencing_library", {"mode": "umi_barcode"}, "act_arrow"),
            _mk("starr_seq_self_transcribing", "STARR-seq self-transcribing enhancer construct", "labware-assays", "muted_ochre", "viral_transposon_vector", {"mode": "lentivirus"}, "act_arrow"),
            _mk("gibson_overlap_assembly", "Homology-overlap seamless DNA assembly", "labware-assays", "slate_blue", "crispr_nuclease", {"mode": "hdr_donor"}, "dual_dot"),
            _mk("golden_gate_typeiis_cloning", "Type IIS Golden Gate modular assembly", "labware-assays", "muted_ochre", "dna_break_repair", {"lesion": "dsb_overhang"}, "tri_dot"),
            _mk("bac_artificial_chromosome", "Bacterial artificial chromosome (BAC) vector", "dna-rna-crispr", "lab_graphite", "dna_topology", {"mode": "catenane"}, "box_locus"),
            _mk("minicircle_dna_vector", "Backbone-free minicircle DNA vector", "dna-rna-crispr", "sage_teal", "rna_structure", {"mode": "circ_rna"}, "act_arrow"),
            _mk("linear_doggybone_dna", "Covalently closed linear hairpin DNA vector", "dna-rna-crispr", "slate_blue", "sequencing_library", {"mode": "circular_consensus"}, "box_locus"),
            _mk("suicide_gene_safety_switch", "Inducible caspase safety-switch cassette", "dna-rna-crispr", "terracotta", "viral_transposon_vector", {"mode": "tet_on_off"}, "cut_wedge"),
            _mk("insulator_flanked_transgene", "cHS4 insulator-flanked expression cassette", "dna-rna-crispr", "dusty_plum", "viral_transposon_vector", {"mode": "lentivirus"}, "box_locus"),
            _mk("lsl_stop_cassette_floxed", "Lox-Stop-Lox (LSL) conditional knock-in", "dna-rna-crispr", "terracotta", "viral_transposon_vector", {"mode": "cre_loxp"}, "inhib_bar"),
            _mk("shrna_mir_pol_ii_vector", "miR-embedded shRNA knockdown vector", "dna-rna-crispr", "sage_teal", "viral_transposon_vector", {"mode": "bicistronic"}, "cut_wedge"),
            _mk("sgrna_u6_pol_iii_cassette", "U6 Pol III sgRNA expression cassette", "dna-rna-crispr", "slate_blue", "viral_transposon_vector", {"mode": "aav_itr"}, "star_left"),
            _mk("synthetic_logic_and_gate", "Dual-input genetic AND-gate circuit", "signaling-arrows", "muted_ochre", "viral_transposon_vector", {"mode": "tet_on_off"}, "dual_dot"),
        ],
    ),
])


def build_all() -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    batches_data: List[Dict[str, Any]] = []
    svg_map: Dict[str, str] = {}

    for batch_id, batch_title, specs in BATCHES_SPEC:
        icons_meta: List[Dict[str, Any]] = []
        for sp in specs:
            svg_text = render_icon(sp)
            svg_map[sp["id"]] = svg_text
            icons_meta.append(
                {
                    "id": sp["id"],
                    "title": sp["title"],
                    "category": sp["category"],
                    "source": "figsmith_editorial",
                    "license": "CC0-1.0",
                    "palette": sp["palette"],
                    "colors": palette_colors(sp["palette"]),
                    "tags": sp["tags"],
                    "brief": sp["brief"],
                }
            )
        batches_data.append(
            {
                "batch_id": batch_id,
                "title": batch_title,
                "icons": icons_meta,
            }
        )
    return batches_data, svg_map


def main() -> int:
    batches_data, svg_map = build_all()
    summary = write_shard(
        shard_index=4,
        batches_data=batches_data,
        svg_map=svg_map,
        expected_prefix="fs_ed_epi_",
        expected_start_batch=47,
        expected_batch_count=10,
        expected_per_batch=50,
    )
    print(f"Shard 04 PASSED: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
