#!/usr/bin/env python3
"""Full Independent RDKit + InChI Stereochemical & Graph Audit of FigSmith's Chemical Corpus.

Independently parses rendered SVG geometry (paths, arcs, wedges, dashed hashes, vector
micro-glyphs) using lxml, reconstructs an RDKit RWMol purely from SVG 2D coordinates
(flipping SVG y-down to right-handed chemistry y-up), assigns stereochemistry via
RDKit's AssignChiralTypesFromBondDirs + DetectBondStereochemistry + AssignStereochemistry,
computes Standard InChI / InChIKey, and compares layer-by-layer against the source SMILES.

Audits all 40,000 V2 chemistry structures (shard_v2_13..20) plus the 1,000 V3 chemistry
structures (shard_v3_16) = 41,000 total records.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import multiprocessing as mp
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from lxml import etree
from rdkit import Chem, RDLogger
from rdkit.Chem import rdMolDescriptors

RDLogger.DisableLog("rdApp.*")

# ---------------------------------------------------------------------------
# Pure-vector micro-glyph font reference (for SVG-only OCR of heteroatom badges)
# ---------------------------------------------------------------------------

GLYPH_STROKES: Dict[str, List[List[Tuple[float, float]]]] = {
    "A": [[(0.10, 1.0), (0.50, 0.0), (0.90, 1.0)], [(0.24, 0.66), (0.76, 0.66)]],
    "B": [[(0.15, 0.0), (0.15, 1.0), (0.68, 1.0), (0.85, 0.85), (0.85, 0.62), (0.68, 0.48), (0.15, 0.48)],
          [(0.15, 0.0), (0.64, 0.0), (0.80, 0.14), (0.80, 0.34), (0.64, 0.48)]],
    "C": [[(0.86, 0.22), (0.68, 0.02), (0.34, 0.02), (0.14, 0.24), (0.14, 0.76), (0.34, 0.98), (0.68, 0.98), (0.86, 0.78)]],
    "D": [[(0.15, 0.0), (0.15, 1.0), (0.60, 1.0), (0.86, 0.75), (0.86, 0.25), (0.60, 0.0), (0.15, 0.0)]],
    "E": [[(0.85, 0.0), (0.18, 0.0), (0.18, 1.0), (0.85, 1.0)], [(0.18, 0.50), (0.72, 0.50)]],
    "F": [[(0.85, 0.0), (0.18, 0.0), (0.18, 1.0)], [(0.18, 0.50), (0.72, 0.50)]],
    "G": [[(0.85, 0.22), (0.66, 0.02), (0.34, 0.02), (0.14, 0.24), (0.14, 0.76), (0.34, 0.98), (0.70, 0.98), (0.86, 0.78), (0.86, 0.52), (0.52, 0.52)]],
    "H": [[(0.16, 0.0), (0.16, 1.0)], [(0.84, 0.0), (0.84, 1.0)], [(0.16, 0.50), (0.84, 0.50)]],
    "I": [[(0.28, 0.0), (0.72, 0.0)], [(0.50, 0.0), (0.50, 1.0)], [(0.28, 1.0), (0.72, 1.0)]],
    "K": [[(0.18, 0.0), (0.18, 1.0)], [(0.84, 0.0), (0.20, 0.52), (0.86, 1.0)]],
    "L": [[(0.20, 0.0), (0.20, 1.0), (0.85, 1.0)]],
    "M": [[(0.10, 1.0), (0.10, 0.0), (0.50, 0.58), (0.90, 0.0), (0.90, 1.0)]],
    "N": [[(0.15, 1.0), (0.15, 0.0), (0.85, 1.0), (0.85, 0.0)]],
    "O": [[(0.50, 0.02), (0.82, 0.20), (0.86, 0.50), (0.82, 0.80), (0.50, 0.98), (0.18, 0.80), (0.14, 0.50), (0.18, 0.20), (0.50, 0.02)]],
    "P": [[(0.18, 1.0), (0.18, 0.0), (0.68, 0.0), (0.86, 0.16), (0.86, 0.38), (0.68, 0.54), (0.18, 0.54)]],
    "R": [[(0.18, 1.0), (0.18, 0.0), (0.68, 0.0), (0.86, 0.16), (0.86, 0.38), (0.68, 0.54), (0.18, 0.54)], [(0.56, 0.54), (0.86, 1.0)]],
    "S": [[(0.84, 0.18), (0.66, 0.02), (0.34, 0.02), (0.16, 0.18), (0.16, 0.36), (0.34, 0.48), (0.68, 0.54), (0.84, 0.68), (0.84, 0.84), (0.66, 0.98), (0.34, 0.98), (0.16, 0.82)]],
    "T": [[(0.10, 0.0), (0.90, 0.0)], [(0.50, 0.0), (0.50, 1.0)]],
    "U": [[(0.16, 0.0), (0.16, 0.74), (0.36, 0.98), (0.64, 0.98), (0.84, 0.74), (0.84, 0.0)]],
    "V": [[(0.12, 0.0), (0.50, 1.0), (0.88, 0.0)]],
    "W": [[(0.08, 0.0), (0.28, 1.0), (0.50, 0.44), (0.72, 1.0), (0.92, 0.0)]],
    "X": [[(0.14, 0.0), (0.86, 1.0)], [(0.86, 0.0), (0.14, 1.0)]],
    "Z": [[(0.16, 0.0), (0.84, 0.0), (0.16, 1.0), (0.84, 1.0)]],
    "a": [[(0.24, 0.44), (0.54, 0.34), (0.78, 0.46), (0.78, 1.0)], [(0.78, 0.64), (0.34, 0.64), (0.20, 0.78), (0.34, 0.98), (0.78, 0.92)]],
    "d": [[(0.80, 0.0), (0.80, 1.0)], [(0.80, 0.50), (0.42, 0.38), (0.20, 0.58), (0.20, 0.82), (0.42, 0.98), (0.80, 0.86)]],
    "e": [[(0.22, 0.68), (0.82, 0.68), (0.80, 0.46), (0.54, 0.34), (0.24, 0.48), (0.20, 0.76), (0.44, 0.98), (0.80, 0.92)]],
    "g": [[(0.80, 0.38), (0.80, 1.15), (0.56, 1.28), (0.26, 1.20)], [(0.80, 0.48), (0.46, 0.36), (0.22, 0.54), (0.22, 0.78), (0.46, 0.94), (0.80, 0.82)]],
    "h": [[(0.22, 0.0), (0.22, 1.0)], [(0.22, 0.52), (0.50, 0.38), (0.78, 0.52), (0.78, 1.0)]],
    "i": [[(0.50, 0.36), (0.50, 1.0)], [(0.50, 0.06), (0.50, 0.16)]],
    "l": [[(0.46, 0.0), (0.46, 0.94), (0.64, 1.0)]],
    "n": [[(0.22, 0.38), (0.22, 1.0)], [(0.22, 0.52), (0.50, 0.38), (0.78, 0.52), (0.78, 1.0)]],
    "o": [[(0.50, 0.36), (0.78, 0.52), (0.78, 0.82), (0.50, 0.98), (0.22, 0.82), (0.22, 0.52), (0.50, 0.36)]],
    "r": [[(0.26, 0.38), (0.26, 1.0)], [(0.26, 0.54), (0.52, 0.38), (0.80, 0.44)]],
    "s": [[(0.78, 0.46), (0.52, 0.36), (0.24, 0.46), (0.26, 0.62), (0.74, 0.72), (0.78, 0.88), (0.50, 0.98), (0.22, 0.88)]],
    "t": [[(0.46, 0.08), (0.46, 0.88), (0.68, 0.98)], [(0.22, 0.38), (0.74, 0.38)]],
    "u": [[(0.22, 0.38), (0.22, 0.84), (0.48, 0.98), (0.78, 0.84), (0.78, 0.38), (0.78, 1.0)]],
    "+": [[(0.20, 0.50), (0.80, 0.50)], [(0.50, 0.20), (0.50, 0.80)]],
    "-": [[(0.20, 0.50), (0.80, 0.50)]],
    "2": [[(0.20, 0.22), (0.48, 0.02), (0.78, 0.20), (0.76, 0.44), (0.20, 0.98), (0.82, 0.98)]],
    "3": [[(0.20, 0.16), (0.50, 0.02), (0.78, 0.20), (0.52, 0.48), (0.80, 0.72), (0.50, 0.98), (0.20, 0.82)]],
}

ELEMENTS = [
    "H", "B", "C", "N", "O", "F", "Na", "Mg", "Al", "Si", "P", "S", "Cl", "K", "Ca",
    "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn", "Ga", "As", "Se", "Br", "Mo",
    "Ru", "Rh", "Pd", "Ag", "Sn", "I", "Gd", "W", "Re", "Os", "Ir", "Pt", "Au", "Li", "Zr",
]

PT = Chem.GetPeriodicTable()
ELEMENT_TO_Z = {sym: PT.GetAtomicNumber(sym) for sym in ELEMENTS}

# Build candidate label table indexed by stroke vertex-count signature
def _expected_polylines(label: str, cx: float, cy: float, hr: float) -> List[List[Tuple[float, float]]]:
    n = len(label)
    height = hr * (1.10 if n == 1 else 0.88)
    char_w = height * 0.66
    gap = height * 0.14
    total_w = n * char_w + (n - 1) * gap
    x0 = cx - total_w * 0.5
    y0 = cy - height * 0.5
    out: List[List[Tuple[float, float]]] = []
    for idx, ch in enumerate(label):
        strokes = GLYPH_STROKES.get(ch)
        if not strokes:
            continue
        ox = x0 + idx * (char_w + gap)
        if idx > 0 and ch in ("+", "-"):
            scale_h = height * 0.58
            oy = y0 - height * 0.14
        elif idx > 0 and ch in ("2", "3"):
            scale_h = height * 0.56
            oy = y0 + height * 0.44
        else:
            scale_h = height
            oy = y0
        for poly in strokes:
            out.append([(ox + px * char_w, oy + py * scale_h) for px, py in poly])
    return out


CANDIDATE_LABELS: List[str] = []
for _el in ELEMENTS:
    CANDIDATE_LABELS.append(_el)
    CANDIDATE_LABELS.append(_el + "+")
    CANDIDATE_LABELS.append(_el + "-")
for _extra in (
    "OH", "OH-", "SH", "NH", "NH2", "NH3", "NH3+", "PH", "PH2", "CH", "CH2", "CH3",
    "CN", "CO", "NO", "NO2", "H2O", "O2", "N2", "OH2", "OR", "OMe", "OAc", "NHAc",
    "F2", "Cl2", "Br2", "I2", "CH2OH", "COOH", "SO3", "PO3",
):
    if _extra not in CANDIDATE_LABELS:
        CANDIDATE_LABELS.append(_extra)

# Map stroke vertex-count tuple -> list of candidate labels
SIG_TO_LABELS: Dict[Tuple[int, ...], List[str]] = defaultdict(list)
for _lbl in CANDIDATE_LABELS:
    _sig = tuple(len(p) for p in _expected_polylines(_lbl, 0.0, 0.0, 1.0))
    if _sig:
        SIG_TO_LABELS[_sig].append(_lbl)


def decode_badge_glyph(
    cx: float, cy: float, hr: float, polys: List[List[Tuple[float, float]]]
) -> Optional[str]:
    """Decode pure-vector micro-glyph polylines inside a heteroatom badge to exact label."""
    if not polys:
        return None
    sig = tuple(len(p) for p in polys)
    cands = SIG_TO_LABELS.get(sig, [])
    best_lbl: Optional[str] = None
    best_err = 1e9
    for lbl in cands:
        exp = _expected_polylines(lbl, cx, cy, hr)
        if len(exp) != len(polys):
            continue
        max_err = 0.0
        for p_act, p_exp in zip(polys, exp):
            for (ax, ay), (ex, ey) in zip(p_act, p_exp):
                d = abs(ax - ex) + abs(ay - ey)
                if d > max_err:
                    max_err = d
                    if max_err >= best_err:
                        break
            if max_err >= best_err:
                break
        if max_err < best_err:
            best_err = max_err
            best_lbl = lbl
    if best_lbl is not None and best_err < max(0.35, hr * 0.15):
        return best_lbl
    return None


def label_to_atom_spec(lbl: str) -> Tuple[str, int, Optional[int]]:
    """Convert decoded glyph label (e.g., 'O', 'O-', 'N+', 'Cl', 'OH', 'NH3+') to (symbol, charge, explicit_h)."""
    if not lbl:
        return "C", 0, None
    charge = 0
    core = lbl
    if core.endswith("+"):
        charge = 1
        core = core[:-1]
    elif core.endswith("-"):
        charge = -1
        core = core[:-1]
    if core in ELEMENT_TO_Z:
        return core, charge, None
    # Explicit-H shorthand labels used in textbook builders (OH, NH2, NH3+, SH, CH3, etc.)
    m = re.match(r"^([A-Z][a-z]?)H(\d?)$", core)
    if m and m.group(1) in ELEMENT_TO_Z:
        sym = m.group(1)
        nh = int(m.group(2)) if m.group(2) else 1
        return sym, charge, nh
    if core.startswith("CH"):
        return "C", charge, None
    if core.startswith("O"):
        return "O", charge, None
    if core.startswith("N"):
        return "N", charge, None
    if core.startswith("S"):
        return "S", charge, None
    if core.startswith("P"):
        return "P", charge, None
    # Fallback: first 2 or 1 letters
    if len(core) >= 2 and core[:2] in ELEMENT_TO_Z:
        return core[:2], charge, None
    if core[:1] in ELEMENT_TO_Z:
        return core[:1], charge, None
    return "C", charge, None


# ---------------------------------------------------------------------------
# SVG Path Parsing & Independent Molecular Graph Reconstruction
# ---------------------------------------------------------------------------

_ARC_RE = re.compile(
    r"M\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)\s+a\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)"
)
_TOKEN_RE = re.compile(r"[MLZ]|[+-]?\d+(?:\.\d+)?")


def parse_arc_circles(d: str) -> List[Tuple[float, float, float]]:
    """Parse circle arcs 'M (cx-r) cy a r r ...' -> list of (cx, cy, r)."""
    out: List[Tuple[float, float, float]] = []
    for m in _ARC_RE.finditer(d):
        x = float(m.group(1))
        y = float(m.group(2))
        r = float(m.group(3))
        out.append((x + r, y, r))
    return out


def parse_polylines(d: str) -> List[Tuple[List[Tuple[float, float]], bool]]:
    """Parse M/L/Z subpaths into list of (points, closed)."""
    toks = _TOKEN_RE.findall(d)
    out: List[Tuple[List[Tuple[float, float]], bool]] = []
    cur: List[Tuple[float, float]] = []
    i = 0
    n = len(toks)
    while i < n:
        t = toks[i]
        if t == "M":
            if cur:
                out.append((cur, False))
                cur = []
            cur.append((float(toks[i + 1]), float(toks[i + 2])))
            i += 3
        elif t == "L":
            cur.append((float(toks[i + 1]), float(toks[i + 2])))
            i += 3
        elif t == "Z":
            if cur:
                out.append((cur, True))
                cur = []
            i += 1
        else:
            # implicit L pair
            cur.append((float(toks[i]), float(toks[i + 1])))
            i += 2
    if cur:
        out.append((cur, False))
    return out


def _seg_geom(p1: Tuple[float, float], p2: Tuple[float, float]):
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    L = math.hypot(dx, dy)
    if L < 1e-9:
        return 0.0, 0.0, 0.0, 0.5 * (p1[0] + p2[0]), 0.5 * (p1[1] + p2[1])
    return L, dx / L, dy / L, 0.5 * (p1[0] + p2[0]), 0.5 * (p1[1] + p2[1])


def parse_svg_to_graph(svg_str: str) -> Dict[str, Any]:
    """Independently parse FigSmith chemical SVG into atoms, bonds, aromatic rings & geometry stats."""
    root = etree.fromstring(svg_str.encode("utf-8"))

    pi_circles: List[Tuple[float, float, float]] = []
    single_segs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    multi_segs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    coord_segs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    wedge_bonds: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []  # (tip, wide)
    dash_bars: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    carbon_dots: List[Tuple[float, float]] = []
    badges: List[Tuple[float, float, float, Optional[str]]] = []  # (hx, hy, hr, decoded_label)

    pending_badge_group: Optional[Tuple[str, List[Tuple[float, float, float]]]] = None
    all_coords: List[Tuple[float, float]] = []
    has_polymer_brackets = False
    unknown_glyph_count = 0

    for el in root:
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.split("}")[-1]
        if tag == "circle":
            cx = float(el.get("cx", "0"))
            cy = float(el.get("cy", "0"))
            r = float(el.get("r", "0"))
            # r=3.2 at (106, 22) is badge_accent corner dot; r=1.8 is carbon vertex dot
            if abs(r - 1.8) < 0.3:
                carbon_dots.append((cx, cy))
                all_coords.append((cx, cy))
            continue
        if tag != "path":
            continue

        d = el.get("d") or ""
        fill = el.get("fill") or ""
        stroke = el.get("stroke") or ""
        sw = el.get("stroke-width") or ""
        role = el.get("data-stroke-role") or ""
        has_dash = el.get("stroke-dasharray") is not None
        has_arc = " a " in d

        # 1. Decorative ring interior fills
        if stroke == "none":
            continue

        # 2. Aromatic inner pi-rings
        if fill == "none" and sw == "0.95" and role == "detail" and has_arc:
            pi_circles.extend(parse_arc_circles(d))
            continue

        # 3. Solid wedges
        if fill != "none" and fill == stroke and sw == "0.8" and role == "contour":
            for pts, closed in parse_polylines(d):
                if len(pts) == 3:
                    tip = pts[0]
                    wide = (0.5 * (pts[1][0] + pts[2][0]), 0.5 * (pts[1][1] + pts[2][1]))
                    wedge_bonds.append((tip, wide))
                    all_coords.extend([tip, wide])
            continue

        # 4. Polymer brackets
        if fill == "none" and sw == "1.35" and role == "contour":
            has_polymer_brackets = True
            continue

        # 5. Single/perimeter/triple-centerline bonds
        if fill == "none" and role == "contour" and sw in ("1.45", "1.25", "1.05"):
            for pts, _ in parse_polylines(d):
                if len(pts) == 2:
                    single_segs.append((pts[0], pts[1]))
                    all_coords.extend(pts)
            continue

        # 6. Double/triple multi-bond strokes
        if fill == "none" and role == "contour" and sw in ("1.3", "1.1", "0.95"):
            for pts, _ in parse_polylines(d):
                if len(pts) == 2:
                    multi_segs.append((pts[0], pts[1]))
                    all_coords.extend(pts)
            continue

        # 7. Coordination bonds
        if fill == "none" and role == "detail" and has_dash:
            for pts, _ in parse_polylines(d):
                if len(pts) == 2:
                    coord_segs.append((pts[0], pts[1]))
                    all_coords.extend(pts)
            continue

        # 8. Dashed wedges (2-point hash bars) vs framing corner brackets (3-point polylines)
        if fill == "none" and role == "detail" and sw in ("1", "1.0"):
            for pts, _ in parse_polylines(d):
                if len(pts) == 2:
                    dash_bars.append((pts[0], pts[1]))
            continue

        # 9. Heteroatom badge circles
        if fill != "none" and stroke != "none" and sw == "1.05" and role == "detail" and has_arc:
            if pending_badge_group is not None:
                # Previous badge group had no glyph path (shouldn't happen, flush as unknown)
                for bx, by, br in pending_badge_group[1]:
                    badges.append((bx, by, br, None))
                    unknown_glyph_count += 1
            circles = parse_arc_circles(d)
            for bx, by, br in circles:
                all_coords.append((bx, by))
            pending_badge_group = (stroke, circles)
            continue

        # 10. Heteroatom micro-glyph strokes (or polymer 'n' glyph)
        if fill == "none" and sw == "1.05" and role == "detail" and not has_arc:
            if pending_badge_group is not None and stroke == pending_badge_group[0]:
                _, circles = pending_badge_group
                pending_badge_group = None
                polys = [pts for pts, _ in parse_polylines(d) if len(pts) >= 2]
                assigned: List[List[List[Tuple[float, float]]]] = [[] for _ in circles]
                for poly in polys:
                    px = sum(p[0] for p in poly) / len(poly)
                    py = sum(p[1] for p in poly) / len(poly)
                    best_i = -1
                    best_d = 1e9
                    for ci, (bx, by, br) in enumerate(circles):
                        dist = math.hypot(px - bx, py - by)
                        if dist < best_d:
                            best_d = dist
                            best_i = ci
                    if best_i >= 0 and best_d <= max(3.5, circles[best_i][2] * 1.65):
                        assigned[best_i].append(poly)
                for ci, (bx, by, br) in enumerate(circles):
                    lbl = decode_badge_glyph(bx, by, br, assigned[ci])
                    if lbl is None:
                        unknown_glyph_count += 1
                    badges.append((bx, by, br, lbl))
            continue

    if pending_badge_group is not None:
        for bx, by, br in pending_badge_group[1]:
            badges.append((bx, by, br, None))
            unknown_glyph_count += 1

    # Reconstruct dashed wedges from 4-bar groups
    dash_bonds: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []  # (tip, wide)
    for k in range(0, len(dash_bars) - 3, 4):
        grp = dash_bars[k : k + 4]
        lens = [math.hypot(b[1][0] - b[0][0], b[1][1] - b[0][1]) for b in grp]
        mids = [(0.5 * (b[0][0] + b[1][0]), 0.5 * (b[0][1] + b[1][1])) for b in grp]
        if lens[0] > lens[3]:
            mids = list(reversed(mids))
        step_x = (mids[3][0] - mids[0][0]) / 3.0
        step_y = (mids[3][1] - mids[0][1]) / 3.0
        tip = (mids[0][0] - step_x, mids[0][1] - step_y)
        wide = (mids[3][0] + step_x, mids[3][1] + step_y)
        dash_bonds.append((tip, wide))
        all_coords.extend([tip, wide])

    # Match multi_segs to single_segs (ring double bonds + triple bonds)
    single_geoms = [_seg_geom(a, b) for a, b in single_segs]
    single_orders = [1] * len(single_segs)
    multi_used = [False] * len(multi_segs)

    for mi, (ma, mb) in enumerate(multi_segs):
        mL, mux, muy, mmx, mmy = _seg_geom(ma, mb)
        if mL < 1e-4:
            multi_used[mi] = True
            continue
        best_si = -1
        best_score = 1e9
        for si, (sL, sux, suy, smx, smy) in enumerate(single_geoms):
            if sL < mL + 0.12:
                continue
            dot = abs(mux * sux + muy * suy)
            if dot < 0.992:
                continue
            dx = mmx - smx
            dy = mmy - smy
            long_off = abs(dx * sux + dy * suy)
            if long_off > max(0.55, sL * 0.08):
                continue
            perp_off = abs(-dx * suy + dy * sux)
            if 0.6 <= perp_off <= 3.6:
                score = long_off * 3.0 + abs(perp_off - 2.0) * 0.2
                if score < best_score:
                    best_score = score
                    best_si = si
        if best_si >= 0:
            single_orders[best_si] = min(3, single_orders[best_si] + 1)
            multi_used[mi] = True

    # Pair remaining unconsumed multi_segs into acyclic double bonds
    unmatched_mi = [mi for mi, u in enumerate(multi_used) if not u]
    multi_geoms = {mi: _seg_geom(*multi_segs[mi]) for mi in unmatched_mi}
    pair_cands: List[Tuple[float, int, int]] = []
    for idx_i in range(len(unmatched_mi)):
        mi = unmatched_mi[idx_i]
        L1, ux1, uy1, mx1, my1 = multi_geoms[mi]
        for idx_j in range(idx_i + 1, len(unmatched_mi)):
            mj = unmatched_mi[idx_j]
            L2, ux2, uy2, mx2, my2 = multi_geoms[mj]
            if abs(L1 - L2) > max(0.25, 0.05 * max(L1, L2)):
                continue
            if abs(ux1 * ux2 + uy1 * uy2) < 0.992:
                continue
            dx = mx2 - mx1
            dy = my2 - my1
            long_off = abs(dx * ux1 + dy * uy1)
            if long_off > max(0.45, 0.08 * L1):
                continue
            perp_off = abs(-dx * uy1 + dy * ux1)
            if 1.0 <= perp_off <= 3.6:
                score = long_off * 4.0 + abs(L1 - L2) * 3.0 + abs(perp_off - 2.2) * 0.15
                pair_cands.append((score, mi, mj))
    pair_cands.sort()

    acyclic_double_bonds: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    paired: Set[int] = set()
    for _, mi, mj in pair_cands:
        if mi in paired or mj in paired:
            continue
        paired.add(mi)
        paired.add(mj)
        a1, a2 = multi_segs[mi]
        b1, b2 = multi_segs[mj]
        # Align endpoints so a1 pairs with closest of b1/b2
        if math.hypot(a1[0] - b1[0], a1[1] - b1[1]) > math.hypot(a1[0] - b2[0], a1[1] - b2[1]):
            b1, b2 = b2, b1
        c1 = (0.5 * (a1[0] + b1[0]), 0.5 * (a1[1] + b1[1]))
        c2 = (0.5 * (a2[0] + b2[0]), 0.5 * (a2[1] + b2[1]))
        acyclic_double_bonds.append((c1, c2))

    unpaired_multi = len(unmatched_mi) - len(paired)

    # Assemble raw bonds: (p1, p2, order, stereo) where stereo in (None, "wedge", "dash", "coord")
    raw_bonds: List[Tuple[Tuple[float, float], Tuple[float, float], int, Optional[str]]] = []
    for (p1, p2), order in zip(single_segs, single_orders):
        raw_bonds.append((p1, p2, order, None))
    for p1, p2 in acyclic_double_bonds:
        raw_bonds.append((p1, p2, 2, None))
    for tip, wide in wedge_bonds:
        raw_bonds.append((tip, wide, 1, "wedge"))
    for tip, wide in dash_bonds:
        raw_bonds.append((tip, wide, 1, "dash"))
    for p1, p2 in coord_segs:
        raw_bonds.append((p1, p2, 1, "coord"))

    # Spatial vertex clustering (tight 0.25 px snapping: fmt() rounds to 0.01 px)
    SNAP_TOL = 0.25
    verts: List[Tuple[float, float]] = []

    def get_or_add_vert(pt: Tuple[float, float]) -> int:
        best_i = -1
        best_d = SNAP_TOL
        for vi, (vx, vy) in enumerate(verts):
            d = math.hypot(pt[0] - vx, pt[1] - vy)
            if d < best_d:
                best_d = d
                best_i = vi
        if best_i >= 0:
            return best_i
        verts.append(pt)
        return len(verts) - 1

    edge_map: Dict[Tuple[int, int], Tuple[int, int, int, Optional[str]]] = {}
    self_loops = 0
    for p1, p2, order, stereo in raw_bonds:
        u = get_or_add_vert(p1)
        v = get_or_add_vert(p2)
        if u == v:
            self_loops += 1
            continue
        key = (min(u, v), max(u, v))
        if key not in edge_map:
            edge_map[key] = (u, v, order, stereo)
        else:
            eu, ev, eord, est = edge_map[key]
            # Preserve higher bond order or stereo cue if duplicated
            edge_map[key] = (
                u if stereo else eu,
                v if stereo else ev,
                max(eord, order),
                stereo or est,
            )

    # Map heteroatom badges onto vertices (or create isolated vertices for salts/monoatomic ions)
    atom_labels: Dict[int, str] = {}
    for bx, by, br, lbl in badges:
        best_i = -1
        best_d = 0.40
        for vi, (vx, vy) in enumerate(verts):
            d = math.hypot(bx - vx, by - vy)
            if d < best_d:
                best_d = d
                best_i = vi
        if best_i < 0:
            best_i = len(verts)
            verts.append((bx, by))
        atom_labels[best_i] = lbl or "C"

    # Monoatomic pure-carbon fallback (e.g. methane CH4 has 0 bonds and 1 carbon_dot)
    if not verts and carbon_dots:
        for cx, cy in carbon_dots:
            get_or_add_vert((cx, cy))

    bonds_list = list(edge_map.values())  # (u, v, order, stereo) preserving u=tip -> v=wide!

    # Match aromatic pi-circles to 5- or 6-membered cycles in the reconstructed graph
    n_v = len(verts)
    adj: List[List[int]] = [[] for _ in range(n_v)]
    for u, v, _, _ in bonds_list:
        adj[u].append(v)
        adj[v].append(u)

    aromatic_edges: Set[Tuple[int, int]] = set()
    aromatic_atoms: Set[int] = set()
    matched_pi = 0
    if pi_circles and n_v >= 5:
        # Enumerate all simple 5- and 6-cycles
        cycles: List[List[int]] = []
        seen_c: Set[frozenset] = set()
        for start in range(n_v):
            stack = [(start, [start])]
            while stack:
                cur, path = stack.pop()
                plen = len(path)
                for nxt in adj[cur]:
                    if nxt == start and plen in (5, 6):
                        key = frozenset(path)
                        if key not in seen_c:
                            seen_c.add(key)
                            cycles.append(path)
                    elif nxt > start and plen < 6 and nxt not in path:
                        stack.append((nxt, path + [nxt]))
        for pcx, pcy, pr in pi_circles:
            best_cyc = None
            best_score = 1e9
            for cyc in cycles:
                rcx = sum(verts[v][0] for v in cyc) / len(cyc)
                rcy = sum(verts[v][1] for v in cyc) / len(cyc)
                avg_r = sum(math.hypot(verts[v][0] - rcx, verts[v][1] - rcy) for v in cyc) / len(cyc)
                cdist = math.hypot(pcx - rcx, pcy - rcy)
                exp_pr = max(2.2, avg_r * 0.56)
                rerr = abs(pr - exp_pr)
                if cdist < max(2.0, avg_r * 0.40) and rerr < max(1.5, avg_r * 0.30):
                    sc = cdist + rerr
                    if sc < best_score:
                        best_score = sc
                        best_cyc = cyc
            if best_cyc is not None:
                matched_pi += 1
                L = len(best_cyc)
                for k in range(L):
                    a_i, b_i = best_cyc[k], best_cyc[(k + 1) % L]
                    aromatic_edges.add((min(a_i, b_i), max(a_i, b_i)))
                    aromatic_atoms.add(a_i)

    # Geometry sanity metrics
    bond_lens = [
        math.hypot(verts[v][0] - verts[u][0], verts[v][1] - verts[u][1])
        for u, v, _, _ in bonds_list
    ]
    med_bl = sorted(bond_lens)[len(bond_lens) // 2] if bond_lens else 0.0
    min_bl = min(bond_lens) if bond_lens else 0.0
    max_bl = max(bond_lens) if bond_lens else 0.0
    bl_ratio = (max_bl / min_bl) if min_bl > 1e-6 else (999.0 if bond_lens else 1.0)
    zero_len_bonds = sum(1 for L in bond_lens if L < 0.5) + self_loops

    bonded_set = {(min(u, v), max(u, v)) for u, v, _, _ in bonds_list}
    min_nonbond_d = 1e9
    for i in range(n_v):
        xi, yi = verts[i]
        for j in range(i + 1, n_v):
            if (i, j) in bonded_set:
                continue
            d = math.hypot(verts[j][0] - xi, verts[j][1] - yi)
            if d < min_nonbond_d:
                min_nonbond_d = d
    if min_nonbond_d == 1e9:
        min_nonbond_d = med_bl if med_bl > 0 else 10.0
    overlap_ratio = (min_nonbond_d / med_bl) if med_bl > 1e-6 else 1.0

    xs = [p[0] for p in all_coords] if all_coords else [64.0]
    ys = [p[1] for p in all_coords] if all_coords else [64.0]
    clipped_vb = (min(xs) < 0.0 or max(xs) > 128.0 or min(ys) < 0.0 or max(ys) > 128.0)

    return {
        "verts": verts,
        "atom_labels": atom_labels,
        "bonds": bonds_list,
        "aromatic_edges": aromatic_edges,
        "aromatic_atoms": aromatic_atoms,
        "pi_circles_total": len(pi_circles),
        "pi_circles_matched": matched_pi,
        "unpaired_multi": unpaired_multi,
        "unknown_glyphs": unknown_glyph_count,
        "has_polymer_brackets": has_polymer_brackets,
        "n_wedges": len(wedge_bonds),
        "n_dashes": len(dash_bonds),
        "geom": {
            "med_bond_len": round(med_bl, 3),
            "min_bond_len": round(min_bl, 3),
            "max_bond_len": round(max_bl, 3),
            "bond_len_ratio": round(bl_ratio, 3),
            "zero_len_bonds": zero_len_bonds,
            "min_nonbond_dist": round(min_nonbond_d, 3),
            "min_nonbond_ratio": round(overlap_ratio, 3),
            "overlap_lt_015": overlap_ratio < 0.15 and n_v >= 3,
            "overlap_lt_030": overlap_ratio < 0.30 and n_v >= 3,
            "distorted_gt_25": bl_ratio > 2.5 and len(bond_lens) >= 2,
            "clipped_viewbox": clipped_vb,
        },
    }


# ---------------------------------------------------------------------------
# Build RDKit RWMol from Parsed SVG Graph (with Strict & Lenient Wedge Modes)
# ---------------------------------------------------------------------------

def _try_sanitize_with_nh_inference(rw: Chem.RWMol, arom_atoms: Set[int]) -> Tuple[Optional[Chem.Mol], bool, int]:
    """Sanitize reconstructed RWMol. If aromatic circle-in-ring bare N fails kekulization,
    try assigning explicit H=1 to subsets of 2-coordinate neutral aromatic N atoms
    (purely from the SVG graph, zero SMILES leakage!).
    Returns (mol_or_None, needed_nh_inference, valid_tautomer_count).
    """
    m0 = Chem.Mol(rw)
    try:
        Chem.SanitizeMol(m0)
        return m0, False, 1
    except Exception:
        pass

    # Identify candidate 2-coordinate neutral N (or B/P) atoms in aromatic rings
    cand_n: List[int] = []
    for idx in sorted(arom_atoms):
        a = rw.GetAtomWithIdx(idx)
        if a.GetAtomicNum() == 7 and a.GetFormalCharge() == 0 and a.GetDegree() == 2:
            cand_n.append(idx)
    if not cand_n or len(cand_n) > 10:
        # Also try clearing aromaticity if a non-aromatic ring was spuriously marked
        return None, False, 0

    # Try increasing numbers of pyrrolic/lactam [nH] assignments (1..min(len, 6))
    from itertools import combinations
    valid_mols: List[Chem.Mol] = []
    for k in range(1, len(cand_n) + 1):
        found_at_k = False
        for subset in combinations(cand_n, k):
            m_try = Chem.RWMol(rw)
            for idx in subset:
                m_try.GetAtomWithIdx(idx).SetNumExplicitHs(1)
            mol_c = m_try.GetMol()
            try:
                Chem.SanitizeMol(mol_c)
                valid_mols.append(mol_c)
                found_at_k = True
            except Exception:
                continue
        if found_at_k:
            break

    if not valid_mols:
        return None, False, 0
    # Count distinct canonical InChIs among valid tautomers
    distinct = set()
    for vm in valid_mols:
        try:
            distinct.add(Chem.MolToInchi(vm))
        except Exception:
            pass
    return valid_mols[0], True, max(1, len(distinct))


def build_rdkit_from_svg_graph(
    g: Dict[str, Any],
    *,
    reorient_backwards_wedges: bool = False,
) -> Tuple[Optional[Chem.Mol], Dict[str, Any]]:
    """Construct RDKit Mol from parsed SVG graph, flip y_svg -> -y_svg, and perceive 2D stereochem."""
    verts = g["verts"]
    atom_labels = g["atom_labels"]
    bonds = g["bonds"]
    arom_edges = g["aromatic_edges"]
    arom_atoms = g["aromatic_atoms"]

    if not verts:
        return None, {"error": "empty_svg_graph"}

    rw = Chem.RWMol()
    for vi in range(len(verts)):
        lbl = atom_labels.get(vi, "C")
        sym, chg, exp_h = label_to_atom_spec(lbl)
        z = ELEMENT_TO_Z.get(sym, 6)
        atom = Chem.Atom(z)
        if chg != 0:
            atom.SetFormalCharge(chg)
        if exp_h is not None:
            atom.SetNumExplicitHs(exp_h)
            atom.SetNoImplicit(True)
        if vi in arom_atoms:
            atom.SetIsAromatic(True)
        rw.AddAtom(atom)

    # First pass: add bonds preserving u -> v (tip -> wide for wedges/dashes)
    stereo_bonds_meta: List[Tuple[int, int, str]] = []  # (u_tip, v_wide, "wedge"/"dash")
    for u, v, order, stereo in bonds:
        ekey = (min(u, v), max(u, v))
        if stereo == "coord":
            bt = Chem.BondType.SINGLE
        elif ekey in arom_edges:
            bt = Chem.BondType.AROMATIC
        elif order == 2:
            bt = Chem.BondType.DOUBLE
        elif order == 3:
            bt = Chem.BondType.TRIPLE
        else:
            bt = Chem.BondType.SINGLE
        rw.AddBond(u, v, bt)
        if stereo in ("wedge", "dash"):
            stereo_bonds_meta.append((u, v, stereo))

    # Add 2D conformer with y-axis flipped: SVG y-down -> Chemistry right-handed y-up!
    conf = Chem.Conformer(len(verts))
    for vi, (xs, ys) in enumerate(verts):
        conf.SetAtomPosition(vi, (xs, -ys, 0.0))
    rw.AddConformer(conf)

    # Sanitize (with optional aromatic [nH] inference for circle-in-ring bare N)
    mol, needed_nh, n_taut = _try_sanitize_with_nh_inference(rw, arom_atoms)
    if mol is None:
        return None, {"error": "rdkit_sanitize_failed"}

    # Check which atoms are potential tetrahedral centers before applying wedges
    pot_centers = {
        s.centeredOn
        for s in Chem.FindPotentialStereo(mol)
        if s.type == Chem.StereoType.Atom_Tetrahedral
    }

    # Count forward vs backwards wedges directly on the SVG!
    n_wedge_forward = 0
    n_wedge_backwards = 0
    n_wedge_neither = 0
    n_wedge_both = 0

    # Rebuild with bond dirs (needed because AddBond order determines begin/end atom)
    rw2 = Chem.RWMol(mol)
    # Pre-count already-forward outgoing wedges so lenient flipping never double-wedges an atom
    existing_out_wedges: Counter = Counter()
    for u_tip, v_wide, _ in stereo_bonds_meta:
        if u_tip in pot_centers:
            existing_out_wedges[u_tip] += 1

    for u_tip, v_wide, st in stereo_bonds_meta:
        u_is_ch = u_tip in pot_centers
        v_is_ch = v_wide in pot_centers
        if u_is_ch and v_is_ch:
            n_wedge_both += 1
        elif u_is_ch:
            n_wedge_forward += 1
        elif v_is_ch:
            n_wedge_backwards += 1
        else:
            n_wedge_neither += 1

        use_u, use_v = u_tip, v_wide
        if reorient_backwards_wedges and (not u_is_ch) and v_is_ch and existing_out_wedges[v_wide] == 0:
            use_u, use_v = v_wide, u_tip
            existing_out_wedges[v_wide] += 1

        b = rw2.GetBondBetweenAtoms(use_u, use_v)
        if b is not None:
            # Ensure begin atom is use_u!
            if b.GetBeginAtomIdx() != use_u:
                bt = b.GetBondType()
                rw2.RemoveBond(use_u, use_v)
                rw2.AddBond(use_u, use_v, bt)
                b = rw2.GetBondBetweenAtoms(use_u, use_v)
            b.SetBondDir(Chem.BondDir.BEGINWEDGE if st == "wedge" else Chem.BondDir.BEGINDASH)

    final_mol = rw2.GetMol()
    # Keep conformer
    Chem.AssignChiralTypesFromBondDirs(final_mol)
    Chem.DetectBondStereochemistry(final_mol)
    Chem.AssignStereochemistry(final_mol, cleanIt=True, force=True)

    meta = {
        "needed_nh_inference": needed_nh,
        "valid_tautomer_count": n_taut,
        "n_wedge_forward": n_wedge_forward,
        "n_wedge_backwards": n_wedge_backwards,
        "n_wedge_both_chiral": n_wedge_both,
        "n_wedge_neither_chiral": n_wedge_neither,
    }
    return final_mol, meta


# ---------------------------------------------------------------------------
# InChI Layer Parsing & Stereochemical Comparison
# ---------------------------------------------------------------------------

def parse_inchi_layers(inchi: str) -> Dict[str, str]:
    """Split Standard InChI string into its canonical layers."""
    if not inchi or not inchi.startswith("InChI="):
        return {}
    parts = inchi.split("/")
    layers: Dict[str, str] = {"version": parts[0]}
    if len(parts) >= 2:
        layers["formula"] = parts[1]
    for p in parts[2:]:
        if not p:
            continue
        prefix = p[0]
        if prefix in ("c", "h", "q", "p", "b", "t", "m", "s", "i"):
            layers[prefix] = p[1:]
    return layers


def constitutional_inchi_key(layers: Dict[str, str]) -> str:
    """Constitutional identity: formula + connectivity + H + charge + protonation + isotope."""
    return "|".join(
        f"{k}:{layers.get(k, '')}" for k in ("formula", "c", "h", "q", "p", "i")
    )


def compare_stereo_centers(
    src_mol: Chem.Mol,
    svg_mol: Chem.Mol,
    src_layers: Dict[str, str],
    svg_layers: Dict[str, str],
) -> Dict[str, Any]:
    """Compare tetrahedral R/S and double-bond E/Z stereochemistry between source and SVG mols."""
    src_cc = dict(Chem.FindMolChiralCenters(src_mol, includeUnassigned=True))
    svg_cc = dict(Chem.FindMolChiralCenters(svg_mol, includeUnassigned=True))

    src_assigned = {i: v for i, v in src_cc.items() if v in ("R", "S")}
    svg_assigned = {i: v for i, v in svg_cc.items() if v in ("R", "S")}

    # Per-center alignment via graph isomorphism (only when same atom/bond count & formula)
    per_center = {"exact": 0, "inverted": 0, "lost_unassigned": 0, "spurious": 0, "mapped": False}
    if (
        src_layers.get("formula") == svg_layers.get("formula")
        and src_layers.get("c", "") == svg_layers.get("c", "")
        and src_mol.GetNumAtoms() == svg_mol.GetNumAtoms()
    ):
        matches = svg_mol.GetSubstructMatches(src_mol, uniquify=False, maxMatches=256)
        if matches:
            best_score = (-1, -1, -1)
            best_counts = None
            for m in matches:
                # m[src_idx] = svg_idx
                ex = inv = lost = spur = 0
                for si, slab in src_assigned.items():
                    vi = m[si]
                    vlab = svg_cc.get(vi, "?")
                    if vlab == slab:
                        ex += 1
                    elif vlab in ("R", "S"):
                        inv += 1
                    else:
                        lost += 1
                for si in range(src_mol.GetNumAtoms()):
                    if si not in src_assigned and m[si] in svg_assigned:
                        spur += 1
                sc = (ex, -inv, -spur)
                if sc > best_score:
                    best_score = sc
                    best_counts = (ex, inv, lost, spur)
            if best_counts is not None:
                per_center = {
                    "exact": best_counts[0],
                    "inverted": best_counts[1],
                    "lost_unassigned": best_counts[2],
                    "spurious": best_counts[3],
                    "mapped": True,
                }

    # Molecule-level tetrahedral classification using InChI /t, /m, /s
    src_t = (src_layers.get("t", ""), src_layers.get("m", ""), src_layers.get("s", ""))
    svg_t = (svg_layers.get("t", ""), svg_layers.get("m", ""), svg_layers.get("s", ""))
    has_src_tet = bool(src_assigned) or bool(src_layers.get("t"))
    has_svg_tet = bool(svg_assigned) or bool(svg_layers.get("t"))

    if not has_src_tet:
        tet_status = "spurious" if has_svg_tet else "achiral_ok"
    else:
        if src_t == svg_t and src_t[0] != "":
            tet_status = "exact_match"
        elif not has_svg_tet:
            tet_status = "completely_unassigned"
        elif (
            src_t[0] == svg_t[0]
            and src_t[0] != ""
            and src_t[1] != svg_t[1]
            and {src_t[1], svg_t[1]} == {"0", "1"}
        ):
            tet_status = "enantiomer_inverted"
        elif per_center["mapped"] and per_center["lost_unassigned"] > 0:
            tet_status = "partially_unassigned"
        elif per_center["mapped"] and per_center["inverted"] > 0 and per_center["exact"] == 0 and per_center["lost_unassigned"] == 0:
            tet_status = "all_centers_inverted"
        elif per_center["mapped"] and per_center["inverted"] > 0:
            tet_status = "diastereomer_mismatch"
        elif src_t[0] == svg_t[0] and src_t[1] == svg_t[1]:
            tet_status = "exact_match"
        else:
            tet_status = "diastereomer_mismatch"

    # Double-bond E/Z comparison using InChI /b layer AND FindPotentialStereo
    src_b = src_layers.get("b", "")
    svg_b = svg_layers.get("b", "")
    src_pot_db = [s for s in Chem.FindPotentialStereo(src_mol) if s.type == Chem.StereoType.Bond_Double]
    src_ez_bonds = [s for s in src_pot_db if s.specified == Chem.StereoSpecified.Specified]
    src_unspec_ez_bonds = [s for s in src_pot_db if s.specified == Chem.StereoSpecified.Unspecified]
    svg_ez_bonds = [
        s for s in Chem.FindPotentialStereo(svg_mol)
        if s.type == Chem.StereoType.Bond_Double and s.specified == Chem.StereoSpecified.Specified
    ]
    has_src_ez = bool(src_b) or bool(src_ez_bonds)
    has_svg_ez = bool(svg_b) or bool(svg_ez_bonds)

    if not has_src_ez:
        if has_svg_ez and src_unspec_ez_bonds:
            ez_status = "unspecified_in_src_2d_assigned"
        elif has_svg_ez:
            ez_status = "spurious"
        else:
            ez_status = "no_ez_ok"
    else:
        if src_b and src_b == svg_b:
            ez_status = "exact_match"
        elif not svg_b:
            ez_status = "lost_unassigned"
        else:
            # Check exact inversion vs partial mismatch on /b segments
            s_parts = src_b.split(",")
            v_parts = svg_b.split(",")
            if len(s_parts) == len(v_parts):
                n_inv = sum(
                    1 for sp, vp in zip(s_parts, v_parts)
                    if sp[:-1] == vp[:-1] and sp[-1] != vp[-1]
                )
                n_same = sum(1 for sp, vp in zip(s_parts, v_parts) if sp == vp)
                if n_inv == len(s_parts):
                    ez_status = "all_inverted"
                elif n_same + n_inv == len(s_parts):
                    ez_status = "partial_mismatch"
                else:
                    ez_status = "mismatch"
            else:
                ez_status = "partial_or_lost"

    return {
        "n_src_chiral_assigned": len(src_assigned),
        "n_src_chiral_unassigned": sum(1 for v in src_cc.values() if v == "?"),
        "n_svg_chiral_assigned": len(svg_assigned),
        "tet_status": tet_status,
        "per_center": per_center,
        "n_src_ez": len(src_ez_bonds),
        "n_svg_ez": len(svg_ez_bonds),
        "ez_status": ez_status,
    }


# ---------------------------------------------------------------------------
# Chemical Class Stratification Helpers
# ---------------------------------------------------------------------------

STEROID_SMARTS = Chem.MolFromSmarts("[#6]1~[#6]~[#6]~[#6]2~[#6](~[#6]~1)~[#6]~[#6]~[#6]1~[#6]~2~[#6]~[#6]~[#6]2~[#6]~[#6]~[#6]~[#6]~1~2")


def classify_record(
    rec: Dict[str, Any],
    shard_name: str,
    src_mol: Optional[Chem.Mol],
    n_chiral_assigned: int,
    n_ez_assigned: int,
) -> List[str]:
    classes: List[str] = []
    col = (rec.get("collection") or "").lower()
    title = (rec.get("title") or "").lower()
    tags = {t.lower() for t in (rec.get("tags") or [])}

    if src_mol is None:
        return classes

    # Chirality strata
    if n_chiral_assigned == 0 and n_ez_assigned == 0:
        classes.append("achiral_no_stereo")
    if n_chiral_assigned == 1:
        classes.append("single_chiral_center")
    elif n_chiral_assigned >= 2:
        classes.append("multi_chiral_center")

    if n_ez_assigned >= 1:
        classes.append("ez_alkenes")

    # Sugars / carbohydrates
    if (
        shard_name == "shard_v2_15.jsonl.zst"
        or any(k in col for k in ("sugar", "aldose", "pentose", "alditol", "aldonic", "glucuronide", "glycan", "saccharide", "carbohydrate", "nucleoside", "nucleotide"))
        or any(k in tags for k in ("carbohydrate", "monosaccharide", "disaccharide", "glycan", "sugar"))
    ):
        classes.append("sugars_carbohydrates")

    # Amino acids / peptides
    if (
        any(k in col for k in ("amino acid", "dipeptide", "tripeptide", "acylalanine", "acylaspartate", "acylglutam", "acylglycine", "acylisoleucine", "acylleucine", "acylmethionine", "acylphenylalanine", "acylproline", "acylserine", "acyltryptophan", "acyltyrosine", "acylvaline", "diketopiperazine", "polypeptide"))
        or any(k in tags for k in ("amino_acid", "peptide", "dipeptide", "tripeptide"))
    ):
        classes.append("amino_acids_peptides")

    # Steroids / fused ring systems
    is_steroid = (
        any(k in col for k in ("steroid", "sterol", "androgen", "estrogen", "corticosteroid", "pregnane", "progestogen", "bile acid"))
        or (STEROID_SMARTS is not None and src_mol.HasSubstructMatch(STEROID_SMARTS))
    )
    if is_steroid:
        classes.append("steroids")

    ri = src_mol.GetRingInfo()
    atom_rings = ri.AtomRings()
    has_fused = False
    if len(atom_rings) >= 2:
        rsets = [set(r) for r in atom_rings]
        for i in range(len(rsets)):
            for j in range(i + 1, len(rsets)):
                if len(rsets[i] & rsets[j]) >= 2:
                    has_fused = True
                    break
            if has_fused:
                break
    if has_fused:
        classes.append("fused_ring_systems")

    # Charged & zwitterionic
    charges = [a.GetFormalCharge() for a in src_mol.GetAtoms()]
    has_pos = any(c > 0 for c in charges)
    has_neg = any(c < 0 for c in charges)
    if has_pos or has_neg:
        classes.append("charged")
    if has_pos and has_neg:
        classes.append("zwitterionic")

    return classes


# ---------------------------------------------------------------------------
# Per-Record Audit Worker
# ---------------------------------------------------------------------------

def audit_record(item: Tuple[str, str]) -> Dict[str, Any]:
    shard_name, raw_line = item
    rec = json.loads(raw_line)
    rid = rec["id"]
    title = rec.get("title", "")
    collection = rec.get("collection", "")
    smiles = rec.get("smiles")
    svg = rec["svg"]
    corpus_version = "v3" if "v3" in shard_name else "v2"

    # Hash SVG body without XML comment (for detecting identical renderings of distinct stereoisomers!)
    svg_no_comment = re.sub(r"<!--.*?-->", "", svg, count=1, flags=re.S).strip()
    svg_hash = hashlib.sha256(svg_no_comment.encode("utf-8")).hexdigest()[:16]

    # Step 1: Independently parse SVG
    try:
        g = parse_svg_to_graph(svg)
        svg_parse_ok = True
    except Exception as exc:
        return {
            "id": rid,
            "title": title,
            "collection": collection,
            "shard": shard_name,
            "corpus_version": corpus_version,
            "has_smiles": bool(smiles),
            "smiles": smiles,
            "svg_hash": svg_hash,
            "svg_parse_ok": False,
            "svg_parse_error": str(exc),
        }

    # Non-SMILES custom builder records (lipids, Haworth/chair glycans, coordination complexes)
    if not smiles:
        return {
            "id": rid,
            "title": title,
            "collection": collection,
            "shard": shard_name,
            "corpus_version": corpus_version,
            "has_smiles": False,
            "smiles": None,
            "svg_hash": svg_hash,
            "svg_parse_ok": True,
            "n_svg_atoms": len(g["verts"]),
            "n_svg_bonds": len(g["bonds"]),
            "unknown_glyphs": g["unknown_glyphs"],
            "unpaired_multi": g["unpaired_multi"],
            "geom": g["geom"],
            "reported_formula": rec.get("formula"),
        }

    # Step 2: Parse source SMILES in RDKit
    src_mol = Chem.MolFromSmiles(smiles)
    if src_mol is None:
        # Categorize why RDKit rejected the SMILES
        err_kind = "other_invalid"
        if "//" in smiles or "\\/" in smiles or "/\\" in smiles or "\\\\" in smiles:
            err_kind = "double_slash_ez_syntax"
        else:
            m_no_san = Chem.MolFromSmiles(smiles, sanitize=False)
            if m_no_san is None:
                err_kind = "smiles_syntax_error"
            else:
                try:
                    Chem.SanitizeMol(m_no_san)
                except Chem.KekulizeException:
                    err_kind = "kekulization_error"
                except Chem.AtomValenceException:
                    err_kind = "valence_error"
                except Exception as exc:
                    err_kind = f"sanitize:{type(exc).__name__}"
        return {
            "id": rid,
            "title": title,
            "collection": collection,
            "shard": shard_name,
            "corpus_version": corpus_version,
            "has_smiles": True,
            "smiles": smiles,
            "src_rdkit_valid": False,
            "src_invalid_reason": err_kind,
            "svg_hash": svg_hash,
            "svg_parse_ok": svg_parse_ok,
            "geom": g["geom"],
        }

    Chem.AssignStereochemistry(src_mol, cleanIt=True, force=True)
    src_inchi = Chem.MolToInchi(src_mol) or ""
    src_inchikey = Chem.MolToInchiKey(src_mol) or ""
    src_layers = parse_inchi_layers(src_inchi)
    src_formula = rdMolDescriptors.CalcMolFormula(src_mol)
    src_const_key = constitutional_inchi_key(src_layers)

    src_n_atoms = src_mol.GetNumHeavyAtoms()
    src_n_bonds = src_mol.GetNumBonds()
    src_n_rings = src_mol.GetRingInfo().NumRings()
    src_has_charge = any(a.GetFormalCharge() != 0 for a in src_mol.GetAtoms())
    src_has_isotope = any(a.GetIsotope() != 0 for a in src_mol.GetAtoms())
    src_cc = Chem.FindMolChiralCenters(src_mol, includeUnassigned=True)
    n_chiral_assigned = sum(1 for _, v in src_cc if v in ("R", "S"))
    n_ez_assigned = sum(
        1
        for s in Chem.FindPotentialStereo(src_mol)
        if s.type == Chem.StereoType.Bond_Double and s.specified == Chem.StereoSpecified.Specified
    )
    classes = classify_record(rec, shard_name, src_mol, n_chiral_assigned, n_ez_assigned)

    # Step 3: Reconstruct RDKit Mol strictly from SVG (exact rendered wedge direction)
    n_svg_atoms = len(g["verts"])
    n_svg_bonds = len(g["bonds"])
    collapsed_atom_collision = n_svg_atoms < src_n_atoms
    g["geom"]["collapsed_atom_collision"] = collapsed_atom_collision

    svg_mol_strict, meta_strict = build_rdkit_from_svg_graph(g, reorient_backwards_wedges=False)
    if svg_mol_strict is None:
        san_reason = "superimposed_atom_collision" if collapsed_atom_collision else (
            "spurious_aromatic_circle_or_kekulize" if g["pi_circles_total"] > 0 else "other_sanitize_error"
        )
        return {
            "id": rid,
            "title": title,
            "collection": collection,
            "shard": shard_name,
            "corpus_version": corpus_version,
            "has_smiles": True,
            "smiles": smiles,
            "src_rdkit_valid": True,
            "src_inchi": src_inchi,
            "src_const_key": src_const_key,
            "src_formula": src_formula,
            "reported_formula": rec.get("formula"),
            "src_n_atoms": src_n_atoms,
            "src_n_bonds": src_n_bonds,
            "n_svg_atoms": n_svg_atoms,
            "n_svg_bonds": n_svg_bonds,
            "classes": classes,
            "n_src_chiral_assigned": n_chiral_assigned,
            "n_src_ez": n_ez_assigned,
            "svg_hash": svg_hash,
            "svg_parse_ok": True,
            "svg_rdkit_ok": False,
            "svg_rdkit_error": san_reason,
            "unknown_glyphs": g["unknown_glyphs"],
            "unpaired_multi": g["unpaired_multi"],
            "pi_circles_total": g["pi_circles_total"],
            "pi_circles_matched": g["pi_circles_matched"],
            "geom": g["geom"],
        }

    svg_inchi_strict = Chem.MolToInchi(svg_mol_strict) or ""
    svg_layers_strict = parse_inchi_layers(svg_inchi_strict)
    svg_formula = rdMolDescriptors.CalcMolFormula(svg_mol_strict)

    conn_match = (
        src_layers.get("formula") == svg_layers_strict.get("formula")
        and src_layers.get("c", "") == svg_layers_strict.get("c", "")
    )
    skeleton_match = (
        src_mol.GetNumHeavyAtoms() == svg_mol_strict.GetNumHeavyAtoms()
        and src_mol.GetNumBonds() == svg_mol_strict.GetNumBonds()
        and src_layers.get("c", "") == svg_layers_strict.get("c", "")
    )
    bond_h_chg_iso_match = (
        conn_match
        and src_layers.get("h", "") == svg_layers_strict.get("h", "")
        and src_layers.get("q", "") == svg_layers_strict.get("q", "")
        and src_layers.get("p", "") == svg_layers_strict.get("p", "")
        and src_layers.get("i", "") == svg_layers_strict.get("i", "")
    )
    const_mismatch_reason = None
    if not bond_h_chg_iso_match:
        src_has_radical = any(a.GetNumRadicalElectrons() > 0 for a in src_mol.GetAtoms())
        if collapsed_atom_collision:
            const_mismatch_reason = "superimposed_atom_collision"
        elif src_has_radical and skeleton_match:
            const_mismatch_reason = "radical_unpaired_electron_omitted"
        elif skeleton_match and src_layers.get("q", "") != svg_layers_strict.get("q", ""):
            const_mismatch_reason = "charge_mismatch"
        elif skeleton_match and g["pi_circles_total"] > 0:
            const_mismatch_reason = "aromatic_circle_omitted_nh_or_bond_order_loss"
        elif skeleton_match:
            const_mismatch_reason = "hydrogen_or_bond_order_mismatch"
        else:
            const_mismatch_reason = "connectivity_graph_mismatch"
    full_inchi_match_strict = bool(src_inchi) and (src_inchi == svg_inchi_strict)

    stereo_strict = compare_stereo_centers(src_mol, svg_mol_strict, src_layers, svg_layers_strict)
    spec_stereo_match_strict = (
        bond_h_chg_iso_match
        and stereo_strict["tet_status"] in ("achiral_ok", "exact_match")
        and stereo_strict["ez_status"] in ("no_ez_ok", "exact_match", "unspecified_in_src_2d_assigned")
    )

    # Step 4: Lenient diagnostic — what if backwards wedges were flipped to originate on the chiral center?
    if meta_strict.get("n_wedge_backwards", 0) > 0:
        svg_mol_lenient, _ = build_rdkit_from_svg_graph(g, reorient_backwards_wedges=True)
        if svg_mol_lenient is not None:
            svg_inchi_lenient = Chem.MolToInchi(svg_mol_lenient) or ""
            svg_layers_lenient = parse_inchi_layers(svg_inchi_lenient)
            stereo_lenient = compare_stereo_centers(src_mol, svg_mol_lenient, src_layers, svg_layers_lenient)
            full_inchi_match_lenient = bool(src_inchi) and (src_inchi == svg_inchi_lenient)
        else:
            svg_inchi_lenient = svg_inchi_strict
            stereo_lenient = stereo_strict
            full_inchi_match_lenient = full_inchi_match_strict
    else:
        svg_inchi_lenient = svg_inchi_strict
        stereo_lenient = stereo_strict
        full_inchi_match_lenient = full_inchi_match_strict

    spec_stereo_match_lenient = (
        bond_h_chg_iso_match
        and stereo_lenient["tet_status"] in ("achiral_ok", "exact_match")
        and stereo_lenient["ez_status"] in ("no_ez_ok", "exact_match", "unspecified_in_src_2d_assigned")
    )

    return {
        "id": rid,
        "title": title,
        "collection": collection,
        "shard": shard_name,
        "corpus_version": corpus_version,
        "has_smiles": True,
        "smiles": smiles,
        "src_rdkit_valid": True,
        "src_inchi": src_inchi,
        "src_const_key": src_const_key,
        "src_formula": src_formula,
        "svg_formula": svg_formula,
        "reported_formula": rec.get("formula"),
        "reported_formula_matches_rdkit": (rec.get("formula") == src_formula) if rec.get("formula") else None,
        "src_n_atoms": src_n_atoms,
        "src_n_bonds": src_n_bonds,
        "n_svg_atoms": n_svg_atoms,
        "n_svg_bonds": n_svg_bonds,
        "src_n_rings": src_n_rings,
        "src_has_charge": src_has_charge,
        "src_has_isotope": src_has_isotope,
        "classes": classes,
        "svg_hash": svg_hash,
        "svg_parse_ok": True,
        "svg_rdkit_ok": True,
        "svg_inchi_strict": svg_inchi_strict,
        "svg_inchi_lenient": svg_inchi_lenient,
        "conn_match": conn_match,
        "skeleton_match": skeleton_match,
        "bond_h_chg_iso_match": bond_h_chg_iso_match,
        "const_mismatch_reason": const_mismatch_reason,
        "full_inchi_match_strict": full_inchi_match_strict,
        "full_inchi_match_lenient": full_inchi_match_lenient,
        "spec_stereo_match_strict": spec_stereo_match_strict,
        "spec_stereo_match_lenient": spec_stereo_match_lenient,
        "stereo_strict": stereo_strict,
        "stereo_lenient": stereo_lenient,
        "wedge_meta": meta_strict,
        "unknown_glyphs": g["unknown_glyphs"],
        "unpaired_multi": g["unpaired_multi"],
        "pi_circles_total": g["pi_circles_total"],
        "pi_circles_matched": g["pi_circles_matched"],
        "geom": g["geom"],
    }


# ---------------------------------------------------------------------------
# Aggregation & Reporting
# ---------------------------------------------------------------------------

def pct(num: int, den: int) -> float:
    return round(100.0 * num / den, 3) if den > 0 else 0.0


def aggregate_subset(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(rows)
    with_smiles = [r for r in rows if r.get("has_smiles")]
    no_smiles = [r for r in rows if not r.get("has_smiles")]
    valid_src = [r for r in with_smiles if r.get("src_rdkit_valid")]
    invalid_src = [r for r in with_smiles if not r.get("src_rdkit_valid")]
    svg_parsed = [r for r in valid_src if r.get("svg_parse_ok")]
    svg_rdkit_ok = [r for r in valid_src if r.get("svg_rdkit_ok")]

    conn_ok = sum(1 for r in svg_rdkit_ok if r["conn_match"])
    skel_ok = sum(1 for r in svg_rdkit_ok if r["skeleton_match"])
    const_ok = sum(1 for r in svg_rdkit_ok if r["bond_h_chg_iso_match"])
    full_strict = sum(1 for r in svg_rdkit_ok if r["full_inchi_match_strict"])
    full_lenient = sum(1 for r in svg_rdkit_ok if r["full_inchi_match_lenient"])
    spec_strict = sum(1 for r in svg_rdkit_ok if r["spec_stereo_match_strict"])
    spec_lenient = sum(1 for r in svg_rdkit_ok if r["spec_stereo_match_lenient"])
    needed_nh = sum(1 for r in svg_rdkit_ok if r["wedge_meta"].get("needed_nh_inference"))
    ambig_taut = sum(1 for r in svg_rdkit_ok if r["wedge_meta"].get("valid_tautomer_count", 1) > 1)
    rep_f_checked = sum(1 for r in valid_src if r.get("reported_formula_matches_rdkit") is not None)
    rep_f_match = sum(1 for r in valid_src if r.get("reported_formula_matches_rdkit") is True)

    # Wedge orientation counts
    w_fwd = sum(r["wedge_meta"].get("n_wedge_forward", 0) for r in svg_rdkit_ok)
    w_bwd = sum(r["wedge_meta"].get("n_wedge_backwards", 0) for r in svg_rdkit_ok)
    w_both = sum(r["wedge_meta"].get("n_wedge_both_chiral", 0) for r in svg_rdkit_ok)
    w_neither = sum(r["wedge_meta"].get("n_wedge_neither_chiral", 0) for r in svg_rdkit_ok)
    w_tot = w_fwd + w_bwd + w_both + w_neither

    # Tetrahedral stereo (molecules with >= 1 assigned chiral center in source SMILES, constitutionally matched)
    def summarize_tet(key: str) -> Dict[str, Any]:
        chiral_mols = [r for r in svg_rdkit_ok if r[key]["n_src_chiral_assigned"] > 0]
        chiral_const_ok = [r for r in chiral_mols if r["bond_h_chg_iso_match"]]
        st_cnt = Counter(r[key]["tet_status"] for r in chiral_const_ok)
        # Per-center counts across all constitutionally-matched chiral mols
        c_ex = sum(r[key]["per_center"]["exact"] for r in chiral_const_ok if r[key]["per_center"]["mapped"])
        c_inv = sum(r[key]["per_center"]["inverted"] for r in chiral_const_ok if r[key]["per_center"]["mapped"])
        c_lost = sum(r[key]["per_center"]["lost_unassigned"] for r in chiral_const_ok if r[key]["per_center"]["mapped"])
        c_spur = sum(r[key]["per_center"]["spurious"] for r in svg_rdkit_ok if r["bond_h_chg_iso_match"] and r[key]["per_center"]["mapped"])
        c_tot = c_ex + c_inv + c_lost
        # Also include chiral mols where svg failed sanitize in total denominator for brutal honesty
        chiral_all_valid_src = [r for r in valid_src if (r.get("stereo_strict", {}).get("n_src_chiral_assigned", r.get("n_src_chiral_assigned", 0))) > 0]
        return {
            "n_chiral_mols_valid_src": len(chiral_all_valid_src),
            "n_chiral_mols_svg_rdkit_ok": len(chiral_mols),
            "n_chiral_mols_const_ok": len(chiral_const_ok),
            "mol_level_counts": dict(st_cnt),
            "mol_exact_match_pct_of_const_ok": pct(st_cnt["exact_match"], len(chiral_const_ok)),
            "mol_exact_match_pct_of_all_chiral_src": pct(st_cnt["exact_match"], len(chiral_all_valid_src)),
            "per_center_total": c_tot,
            "per_center_exact": c_ex,
            "per_center_inverted": c_inv,
            "per_center_lost_unassigned": c_lost,
            "per_center_spurious": c_spur,
            "per_center_exact_pct": pct(c_ex, c_tot),
            "per_center_inverted_pct": pct(c_inv, c_tot),
            "per_center_lost_pct": pct(c_lost, c_tot),
            "per_center_exact_among_assigned_pct": pct(c_ex, c_ex + c_inv),
        }

    # Double-bond E/Z stereo
    ez_mols_all_src = [r for r in valid_src if (r.get("stereo_strict", {}).get("n_src_ez", r.get("n_src_ez", 0))) > 0]
    ez_mols_const_ok = [r for r in svg_rdkit_ok if r["bond_h_chg_iso_match"] and r["stereo_strict"]["n_src_ez"] > 0]
    ez_cnt = Counter(r["stereo_strict"]["ez_status"] for r in ez_mols_const_ok)
    ez_spur = sum(1 for r in svg_rdkit_ok if r["bond_h_chg_iso_match"] and r["stereo_strict"]["ez_status"] == "spurious")
    ez_unspec_2d = sum(1 for r in svg_rdkit_ok if r["bond_h_chg_iso_match"] and r["stereo_strict"]["ez_status"] == "unspecified_in_src_2d_assigned")

    # Geometry sanity across ALL parsed records (including non-SMILES builders!)
    all_geom = [r["geom"] for r in rows if r.get("svg_parse_ok") and "geom" in r]
    geom_summary = {
        "n_checked": len(all_geom),
        "collapsed_atom_collision_count": sum(1 for gm in all_geom if gm.get("collapsed_atom_collision")),
        "collapsed_atom_collision_pct": pct(sum(1 for gm in all_geom if gm.get("collapsed_atom_collision")), len(all_geom)),
        "overlap_lt_015_count": sum(1 for gm in all_geom if gm["overlap_lt_015"]),
        "overlap_lt_015_pct": pct(sum(1 for gm in all_geom if gm["overlap_lt_015"]), len(all_geom)),
        "overlap_lt_030_count": sum(1 for gm in all_geom if gm["overlap_lt_030"]),
        "overlap_lt_030_pct": pct(sum(1 for gm in all_geom if gm["overlap_lt_030"]), len(all_geom)),
        "distorted_gt_25_count": sum(1 for gm in all_geom if gm["distorted_gt_25"]),
        "distorted_gt_25_pct": pct(sum(1 for gm in all_geom if gm["distorted_gt_25"]), len(all_geom)),
        "zero_len_bonds_mols": sum(1 for gm in all_geom if gm["zero_len_bonds"] > 0),
        "clipped_viewbox_count": sum(1 for gm in all_geom if gm["clipped_viewbox"]),
    }

    const_mismatch_reasons = Counter(
        r["const_mismatch_reason"]
        for r in svg_rdkit_ok
        if not r["bond_h_chg_iso_match"] and r.get("const_mismatch_reason")
    )
    parser_diag = {
        "unknown_glyph_records_on_valid_smiles": sum(1 for r in valid_src if r.get("unknown_glyphs", 0) > 0),
        "unpaired_multi_records_on_valid_smiles": sum(1 for r in valid_src if r.get("unpaired_multi", 0) > 0),
        "unmatched_pi_circle_records_on_valid_smiles": sum(
            1 for r in valid_src if r.get("pi_circles_matched", 0) < r.get("pi_circles_total", 0)
        ),
    }

    return {
        "total_records": total,
        "with_smiles": len(with_smiles),
        "without_smiles_custom_builders": len(no_smiles),
        "src_smiles_rdkit_valid": len(valid_src),
        "src_smiles_rdkit_invalid": len(invalid_src),
        "src_smiles_rdkit_valid_pct": pct(len(valid_src), len(with_smiles)),
        "src_invalid_reasons": dict(Counter(r.get("src_invalid_reason", "unknown") for r in invalid_src)),
        "reported_formula_checked": rep_f_checked,
        "reported_formula_matches_rdkit": rep_f_match,
        "reported_formula_match_pct": pct(rep_f_match, rep_f_checked),
        "svg_parse_ok": len(svg_parsed),
        "svg_rdkit_sanitized": len(svg_rdkit_ok),
        "svg_rdkit_sanitized_pct": pct(len(svg_rdkit_ok), len(valid_src)),
        "svg_rdkit_errors": dict(Counter(r.get("svg_rdkit_error", "unknown") for r in valid_src if not r.get("svg_rdkit_ok"))),
        "needed_aromatic_nh_inference": needed_nh,
        "ambiguous_aromatic_nh_tautomers": ambig_taut,
        "connectivity_formula_match": conn_ok,
        "connectivity_formula_match_pct_of_sanitized": pct(conn_ok, len(svg_rdkit_ok)),
        "connectivity_formula_match_pct_of_valid_src": pct(conn_ok, len(valid_src)),
        "skeleton_connectivity_match": skel_ok,
        "bond_h_charge_iso_match": const_ok,
        "bond_h_charge_iso_match_pct_of_sanitized": pct(const_ok, len(svg_rdkit_ok)),
        "bond_h_charge_iso_match_pct_of_valid_src": pct(const_ok, len(valid_src)),
        "const_mismatch_reasons": dict(const_mismatch_reasons),
        "svg_parser_diagnostics": parser_diag,
        "full_inchi_match_strict": full_strict,
        "full_inchi_match_strict_pct_of_valid_src": pct(full_strict, len(valid_src)),
        "full_inchi_match_strict_pct_of_all_smiles": pct(full_strict, len(with_smiles)),
        "full_inchi_match_lenient": full_lenient,
        "full_inchi_match_lenient_pct_of_valid_src": pct(full_lenient, len(valid_src)),
        "specified_stereo_and_constitution_match_strict": spec_strict,
        "specified_stereo_and_constitution_match_strict_pct_of_valid_src": pct(spec_strict, len(valid_src)),
        "specified_stereo_and_constitution_match_strict_pct_of_all_smiles": pct(spec_strict, len(with_smiles)),
        "specified_stereo_and_constitution_match_lenient": spec_lenient,
        "specified_stereo_and_constitution_match_lenient_pct_of_valid_src": pct(spec_lenient, len(valid_src)),
        "wedge_orientation_audit": {
            "total_rendered_wedges_and_dashes": w_tot,
            "tip_on_chiral_center_forward": w_fwd,
            "tip_on_nonchiral_backwards_iupac_violation": w_bwd,
            "both_ends_chiral": w_both,
            "neither_end_chiral": w_neither,
            "backwards_pct": pct(w_bwd, w_tot),
        },
        "tetrahedral_stereo_strict": summarize_tet("stereo_strict"),
        "tetrahedral_stereo_lenient_reoriented": summarize_tet("stereo_lenient"),
        "ez_double_bond_stereo": {
            "n_ez_mols_valid_src": len(ez_mols_all_src),
            "n_ez_mols_const_ok": len(ez_mols_const_ok),
            "status_counts": dict(ez_cnt),
            "exact_match_pct_of_const_ok": pct(ez_cnt["exact_match"], len(ez_mols_const_ok)),
            "exact_match_pct_of_all_ez_src": pct(ez_cnt["exact_match"], len(ez_mols_all_src)),
            "spurious_ez_count": ez_spur,
            "unspecified_src_alkenes_2d_assigned_count": ez_unspec_2d,
        },
        "geometry_sanity": geom_summary,
    }


def audit_stereoisomer_families(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Group all RDKit-valid SMILES records by constitutional InChI and check whether distinct
    stereoisomers (enantiomers, diastereomers, E/Z isomers) render distinctly & accurately!"""
    by_const: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r.get("src_rdkit_valid") and r.get("src_const_key"):
            by_const[r["src_const_key"]].append(r)

    n_families = 0
    n_records_in_families = 0
    n_pairs_total = 0
    n_pairs_identical_svg = 0
    n_pairs_identical_svg_inchi_strict = 0
    n_pairs_identical_svg_inchi_lenient = 0
    n_pairs_both_exact_strict = 0
    n_pairs_both_exact_lenient = 0
    n_pairs_swapped_enantiomers_strict = 0
    n_pairs_swapped_enantiomers_lenient = 0
    example_families: List[Dict[str, Any]] = []

    for ckey, members in by_const.items():
        # Deduplicate exact duplicate source InChIs within the same family
        by_src_inchi: Dict[str, Dict[str, Any]] = {}
        for m in members:
            si = m["src_inchi"]
            if si not in by_src_inchi:
                by_src_inchi[si] = m
        if len(by_src_inchi) < 2:
            continue
        uniq = list(by_src_inchi.values())
        n_families += 1
        n_records_in_families += len(uniq)
        for i in range(len(uniq)):
            for j in range(i + 1, len(uniq)):
                a, b = uniq[i], uniq[j]
                n_pairs_total += 1
                if a["svg_hash"] == b["svg_hash"]:
                    n_pairs_identical_svg += 1
                if a.get("svg_rdkit_ok") and b.get("svg_rdkit_ok"):
                    ai_s, bi_s = a["svg_inchi_strict"], b["svg_inchi_strict"]
                    ai_l, bi_l = a["svg_inchi_lenient"], b["svg_inchi_lenient"]
                    if ai_s == bi_s:
                        n_pairs_identical_svg_inchi_strict += 1
                    if ai_l == bi_l:
                        n_pairs_identical_svg_inchi_lenient += 1
                    if a["full_inchi_match_strict"] and b["full_inchi_match_strict"]:
                        n_pairs_both_exact_strict += 1
                    if a["full_inchi_match_lenient"] and b["full_inchi_match_lenient"]:
                        n_pairs_both_exact_lenient += 1
                    if ai_s == b["src_inchi"] and bi_s == a["src_inchi"]:
                        n_pairs_swapped_enantiomers_strict += 1
                    if ai_l == b["src_inchi"] and bi_l == a["src_inchi"]:
                        n_pairs_swapped_enantiomers_lenient += 1
        if len(example_families) < 15:
            # Prefer informative examples (collapsed, swapped, or classic amino acids / sugars)
            has_issue = any(not u.get("full_inchi_match_strict") for u in uniq)
            if has_issue:
                example_families.append(
                    {
                        "constitutional_key": ckey,
                        "members": [
                            {
                                "id": u["id"],
                                "title": u["title"],
                                "smiles": u["smiles"],
                                "svg_hash": u["svg_hash"],
                                "src_inchi": u["src_inchi"],
                                "svg_inchi_strict": u.get("svg_inchi_strict"),
                                "svg_inchi_lenient": u.get("svg_inchi_lenient"),
                                "tet_status_strict": (u.get("stereo_strict") or {}).get("tet_status"),
                                "ez_status": (u.get("stereo_strict") or {}).get("ez_status"),
                            }
                            for u in uniq[:4]
                        ],
                    }
                )

    return {
        "n_distinct_stereoisomer_families": n_families,
        "n_unique_stereoisomers_in_families": n_records_in_families,
        "n_stereoisomer_pairs_total": n_pairs_total,
        "pairs_identical_svg_pixels": n_pairs_identical_svg,
        "pairs_identical_svg_pixels_pct": pct(n_pairs_identical_svg, n_pairs_total),
        "pairs_collapsed_same_reconstructed_inchi_strict": n_pairs_identical_svg_inchi_strict,
        "pairs_collapsed_same_reconstructed_inchi_strict_pct": pct(n_pairs_identical_svg_inchi_strict, n_pairs_total),
        "pairs_collapsed_same_reconstructed_inchi_lenient": n_pairs_identical_svg_inchi_lenient,
        "pairs_collapsed_same_reconstructed_inchi_lenient_pct": pct(n_pairs_identical_svg_inchi_lenient, n_pairs_total),
        "pairs_swapped_enantiomers_strict": n_pairs_swapped_enantiomers_strict,
        "pairs_swapped_enantiomers_lenient": n_pairs_swapped_enantiomers_lenient,
        "pairs_both_exact_strict": n_pairs_both_exact_strict,
        "pairs_both_exact_strict_pct": pct(n_pairs_both_exact_strict, n_pairs_total),
        "pairs_both_exact_lenient": n_pairs_both_exact_lenient,
        "pairs_both_exact_lenient_pct": pct(n_pairs_both_exact_lenient, n_pairs_total),
        "representative_families": example_families,
    }


def collect_examples(rows: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    buckets: Dict[str, List[Dict[str, Any]]] = {
        "src_invalid_smiles": [],
        "svg_sanitize_failed": [],
        "connectivity_or_charge_mismatch": [],
        "tetrahedral_backwards_wedge_unassigned": [],
        "tetrahedral_enantiomer_inverted_strict": [],
        "tetrahedral_diastereomer_mismatch_strict": [],
        "tetrahedral_inverted_even_after_lenient_reorient": [],
        "ez_alkene_mismatch": [],
        "geometry_severe_overlap": [],
    }

    def slim(r: Dict[str, Any], cat: str) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "title": r["title"],
            "shard": r["shard"],
            "collection": r["collection"],
            "smiles": r.get("smiles"),
            "src_inchi": r.get("src_inchi"),
            "svg_inchi_strict": r.get("svg_inchi_strict"),
            "svg_inchi_lenient": r.get("svg_inchi_lenient"),
            "failure_category": cat,
            "detail": (
                r.get("src_invalid_reason")
                or r.get("svg_rdkit_error")
                or {
                    "tet_strict": (r.get("stereo_strict") or {}).get("tet_status"),
                    "tet_lenient": (r.get("stereo_lenient") or {}).get("tet_status"),
                    "ez": (r.get("stereo_strict") or {}).get("ez_status"),
                    "wedges": r.get("wedge_meta"),
                    "geom": r.get("geom"),
                }
            ),
        }

    LIMIT = 8
    for r in rows:
        if r.get("has_smiles") and not r.get("src_rdkit_valid"):
            if len(buckets["src_invalid_smiles"]) < LIMIT:
                buckets["src_invalid_smiles"].append(slim(r, r.get("src_invalid_reason", "invalid_smiles")))
            continue
        if not r.get("has_smiles"):
            continue
        if not r.get("svg_rdkit_ok"):
            if len(buckets["svg_sanitize_failed"]) < LIMIT:
                buckets["svg_sanitize_failed"].append(slim(r, r.get("svg_rdkit_error", "sanitize_failed")))
            continue
        if not r["bond_h_chg_iso_match"]:
            if len(buckets["connectivity_or_charge_mismatch"]) < LIMIT:
                buckets["connectivity_or_charge_mismatch"].append(slim(r, "constitutional_mismatch"))
        st_s = r["stereo_strict"]["tet_status"]
        st_l = r["stereo_lenient"]["tet_status"]
        if st_s in ("completely_unassigned", "partially_unassigned") and r["wedge_meta"].get("n_wedge_backwards", 0) > 0:
            if len(buckets["tetrahedral_backwards_wedge_unassigned"]) < LIMIT:
                buckets["tetrahedral_backwards_wedge_unassigned"].append(slim(r, f"strict:{st_s}_lenient:{st_l}"))
        if st_s in ("enantiomer_inverted", "all_centers_inverted"):
            if len(buckets["tetrahedral_enantiomer_inverted_strict"]) < LIMIT:
                buckets["tetrahedral_enantiomer_inverted_strict"].append(slim(r, st_s))
        if st_s == "diastereomer_mismatch":
            if len(buckets["tetrahedral_diastereomer_mismatch_strict"]) < LIMIT:
                buckets["tetrahedral_diastereomer_mismatch_strict"].append(slim(r, st_s))
        if st_l in ("enantiomer_inverted", "all_centers_inverted", "diastereomer_mismatch"):
            if len(buckets["tetrahedral_inverted_even_after_lenient_reorient"]) < LIMIT:
                buckets["tetrahedral_inverted_even_after_lenient_reorient"].append(slim(r, f"lenient:{st_l}"))
        ez = r["stereo_strict"]["ez_status"]
        if ez not in ("no_ez_ok", "exact_match", "spurious", "unspecified_in_src_2d_assigned"):
            if len(buckets["ez_alkene_mismatch"]) < LIMIT:
                buckets["ez_alkene_mismatch"].append(slim(r, f"ez:{ez}"))
        if r["geom"]["overlap_lt_015"]:
            if len(buckets["geometry_severe_overlap"]) < LIMIT:
                buckets["geometry_severe_overlap"].append(slim(r, "overlap_lt_015"))
    return buckets


def main() -> int:
    parser = argparse.ArgumentParser(description="Full RDKit/InChI stereochemical audit of FigSmith chemical corpus.")
    parser.add_argument("--repo-root", default="/scratch/jameslee/projects/FigSmith")
    parser.add_argument("--out", default="/scratch/jameslee/projects/FigSmith/paper/data/chem_stereochem_audit.json")
    parser.add_argument("--workers", type=int, default=min(20, os.cpu_count() or 8))
    parser.add_argument("--pilot", type=int, default=0, help="If >0, sample N records per shard for quick pilot check.")
    args = parser.parse_args()

    t0 = time.time()
    repo_root = Path(args.repo_root).resolve()
    commit_full = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(repo_root), text=True).strip()
    commit_short = subprocess.check_output(["git", "rev-parse", "--short=7", "HEAD"], cwd=str(repo_root), text=True).strip()

    shard_paths = [
        repo_root / "corpus/editorial_scientific/expansion_50k" / f"shard_v2_{i:02d}.jsonl.zst"
        for i in range(13, 21)
    ]
    shard_paths.append(repo_root / "corpus/editorial_scientific/expansion_v3/shard_v3_16.jsonl.zst")

    work_items: List[Tuple[str, str]] = []
    for sp in shard_paths:
        raw = subprocess.check_output(["zstd", "-dc", str(sp)])
        lines = raw.decode("utf-8").splitlines()
        if args.pilot > 0 and len(lines) > args.pilot:
            step = max(1, len(lines) // args.pilot)
            lines = lines[::step][: args.pilot]
        sname = sp.name
        for ln in lines:
            work_items.append((sname, ln))

    print(f"Auditing {len(work_items)} chemical records across {len(shard_paths)} shards with {args.workers} workers...", flush=True)
    with mp.Pool(processes=args.workers) as pool:
        results = list(pool.imap_unordered(audit_record, work_items, chunksize=64))

    elapsed = round(time.time() - t0, 2)
    print(f"Finished auditing {len(results)} records in {elapsed}s.", flush=True)

    # Sort deterministically by (shard, id)
    results.sort(key=lambda r: (r["shard"], r["id"]))

    v2_rows = [r for r in results if r["corpus_version"] == "v2"]
    v3_rows = [r for r in results if r["corpus_version"] == "v3"]

    by_shard: Dict[str, Any] = {}
    for sp in shard_paths:
        sname = sp.name
        srows = [r for r in results if r["shard"] == sname]
        by_shard[sname] = aggregate_subset(srows)

    # Stratified breakdown by chemical class (across all 41,000 records)
    class_names = [
        "achiral_no_stereo",
        "single_chiral_center",
        "multi_chiral_center",
        "sugars_carbohydrates",
        "amino_acids_peptides",
        "steroids",
        "fused_ring_systems",
        "charged",
        "zwitterionic",
        "ez_alkenes",
    ]
    by_class: Dict[str, Any] = {}
    for cname in class_names:
        crows = [r for r in results if cname in (r.get("classes") or [])]
        by_class[cname] = aggregate_subset(crows)

    # Custom non-SMILES builders summary
    builder_rows = [r for r in results if not r.get("has_smiles")]
    builder_by_shard: Dict[str, Any] = {}
    for sname in sorted({r["shard"] for r in builder_rows}):
        brows = [r for r in builder_rows if r["shard"] == sname]
        hashes = Counter(r["svg_hash"] for r in brows)
        dup_hashes = sum(v - 1 for v in hashes.values() if v > 1)
        builder_by_shard[sname] = {
            "count": len(brows),
            "unique_svg_hashes": len(hashes),
            "duplicate_svg_renderings": dup_hashes,
            "unknown_glyph_records": sum(1 for r in brows if r.get("unknown_glyphs", 0) > 0),
            "overlap_lt_015": sum(1 for r in brows if r.get("geom", {}).get("overlap_lt_015")),
            "distorted_gt_25": sum(1 for r in brows if r.get("geom", {}).get("distorted_gt_25")),
            "clipped_viewbox": sum(1 for r in brows if r.get("geom", {}).get("clipped_viewbox")),
        }

    stereoisomer_audit_all = audit_stereoisomer_families(results)
    stereoisomer_audit_v2 = audit_stereoisomer_families(v2_rows)

    # Root cause code analysis summary
    root_cause = {
        "file": "scripts/editorial_generators/chem_kit.py",
        "primary_bugs": [
            {
                "id": "BUG-1_BACKWARDS_WEDGE_ORIGIN",
                "location": "chem_kit.py:421-433 (_assign_chiral_wedges) + chem_kit.py:1534-1554 (render_molecule_svg)",
                "mechanism": (
                    "_assign_chiral_wedges selects cands[0] from adj[atom.idx], which is usually the incoming "
                    "parent bond (bd.a = prev_atom, bd.b = chiral_center). render_molecule_svg always draws "
                    "the narrow tip at bd.a and wide end at bd.b, drawing wedges/dashes backwards from an "
                    "achiral substituent toward the stereocenter. Both IUPAC 2006 standards and RDKit's "
                    "AssignChiralTypesFromBondDirs treat wedges whose narrow end is not at the stereocenter "
                    "as unassigned (?)."
                ),
            },
            {
                "id": "BUG-2_PARITY_BLIND_AT_MAPPING",
                "location": "chem_kit.py:432 (_assign_chiral_wedges)",
                "mechanism": (
                    "Maps SMILES '@' -> 'dash' and '@@' -> 'wedge' BEFORE 2D layout runs, ignoring the 2D "
                    "clockwise/counterclockwise cyclic order of neighbors around the stereocenter, which "
                    "neighbor index was selected for wedging, implicit H placement, and 2D ring/zigzag "
                    "orientation. Because SMILES @/@@ is defined strictly relative to SMILES traversal order "
                    "and NOT 2D projection, this produces ~50% random R/S inversion even when wedge tip "
                    "orientation is corrected."
                ),
            },
            {
                "id": "BUG-3_ADJACENT_CHIRAL_COLLISION",
                "location": "chem_kit.py:431 (_assign_chiral_wedges)",
                "mechanism": (
                    "When two chiral centers share an acyclic single bond, the first assigns bd.stereo and "
                    "the second encounters cands[0].stereo is not None and skips stereochemical assignment."
                ),
            },
            {
                "id": "BUG-4_EZ_DOUBLE_BOND_PARITY_BLIND",
                "location": "chem_kit.py:345-353 (parse_smiles) + chem_kit.py:888-891 (layout_molecule)",
                "mechanism": (
                    "Maps '/' -> sgn=+1 and '\\' -> sgn=-1 directly on the BFS outgoing branch angle without "
                    "tracking double-bond traversal direction or relative cis/trans parity between the two "
                    "substituents across C=C, and overwrites pending_stereo on malformed '//' or '\\/' tokens."
                ),
            },
            {
                "id": "BUG-5_NO_KEKULIZATION_OR_SMILES_GRAMMAR_VALIDATION",
                "location": "chem_kit.py:299-419 (parse_smiles) + chem_kit.py:474-487 (validate_valence)",
                "mechanism": (
                    "Custom parser accepts invalid SMILES syntax (e.g., /C=C//C=C/ double stereo slashes), "
                    "unkekulizable aromatic heterocycles (e.g., N-methylated purines/pyrimidines missing "
                    "formal charge or [nH]), and hypervalent nitrogen errors without raising."
                ),
            },
            {
                "id": "BUG-6_OMITTED_HETEROATOM_HYDROGENS_WITH_AROMATIC_CIRCLES",
                "location": "chem_kit.py:1480-1500 & 1587-1598 (render_molecule_svg)",
                "mechanism": (
                    "Draws lowercase aromatic 5/6-membered heterocycles (pyrrole, indole, imidazole, purine, "
                    "uracil) with a delocalized inner pi-circle AND bare 'N' badges (no explicit 'NH'), "
                    "creating tautomer/kekulization ambiguity in standard skeletal formula reading."
                ),
            },
        ],
    }

    import rdkit
    payload = {
        "audit_metadata": {
            "commit_sha": commit_short,
            "commit_sha_full": commit_full,
            "rdkit_version": rdkit.__version__,
            "pilot_per_shard": args.pilot,
            "runtime_seconds": elapsed,
            "shards_audited": [str(sp.relative_to(repo_root)) for sp in shard_paths],
        },
        "summary_all_41k": aggregate_subset(results),
        "summary_v2_40k": aggregate_subset(v2_rows),
        "summary_v3_1k": aggregate_subset(v3_rows),
        "by_shard": by_shard,
        "by_chemical_class": by_class,
        "custom_builders_no_smiles": builder_by_shard,
        "stereoisomer_families_all_41k": stereoisomer_audit_all,
        "stereoisomer_families_v2_40k": stereoisomer_audit_v2,
        "representative_failures": collect_examples(results),
        "root_cause_analysis": root_cause,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")

    # Compact console summary
    s = payload["summary_all_41k"]
    print("\n=== HEADLINE SUMMARY (ALL 41,000) ===")
    print(f"Total: {s['total_records']} | SMILES: {s['with_smiles']} | Custom builders: {s['without_smiles_custom_builders']}")
    print(f"RDKit-valid SMILES: {s['src_smiles_rdkit_valid']}/{s['with_smiles']} ({s['src_smiles_rdkit_valid_pct']}%) | Invalid: {s['src_smiles_rdkit_invalid']}")
    print(f"SVG->RDKit sanitized: {s['svg_rdkit_sanitized']}/{s['src_smiles_rdkit_valid']} ({s['svg_rdkit_sanitized_pct']}%) | needed [nH] inference: {s['needed_aromatic_nh_inference']}")
    print(f"Connectivity+Formula match: {s['connectivity_formula_match']}/{s['svg_rdkit_sanitized']} ({s['connectivity_formula_match_pct_of_sanitized']}% of sanitized, {s['connectivity_formula_match_pct_of_valid_src']}% of valid SMILES)")
    print(f"Bond/H/Charge/Iso match:    {s['bond_h_charge_iso_match']}/{s['svg_rdkit_sanitized']} ({s['bond_h_charge_iso_match_pct_of_sanitized']}% of sanitized, {s['bond_h_charge_iso_match_pct_of_valid_src']}% of valid SMILES)")
    print(f"Full InChI match (strict):  {s['full_inchi_match_strict']}/{s['src_smiles_rdkit_valid']} ({s['full_inchi_match_strict_pct_of_valid_src']}%)")
    print(f"Full InChI match (lenient): {s['full_inchi_match_lenient']}/{s['src_smiles_rdkit_valid']} ({s['full_inchi_match_lenient_pct_of_valid_src']}%)")
    ts = s["tetrahedral_stereo_strict"]
    tl = s["tetrahedral_stereo_lenient_reoriented"]
    print(f"Tetrahedral STRICT:  mol exact={ts['mol_level_counts'].get('exact_match',0)}/{ts['n_chiral_mols_const_ok']} ({ts['mol_exact_match_pct_of_const_ok']}%) | centers exact={ts['per_center_exact_pct']}% inv={ts['per_center_inverted_pct']}% lost={ts['per_center_lost_pct']}%")
    print(f"Tetrahedral LENIENT: mol exact={tl['mol_level_counts'].get('exact_match',0)}/{tl['n_chiral_mols_const_ok']} ({tl['mol_exact_match_pct_of_const_ok']}%) | centers exact={tl['per_center_exact_pct']}% inv={tl['per_center_inverted_pct']}% lost={tl['per_center_lost_pct']}%")
    ez = s["ez_double_bond_stereo"]
    print(f"E/Z double bonds:    mol exact={ez['status_counts'].get('exact_match',0)}/{ez['n_ez_mols_const_ok']} ({ez['exact_match_pct_of_const_ok']}%) | status={ez['status_counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
