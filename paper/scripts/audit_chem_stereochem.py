#!/usr/bin/env python3
"""Hardened Independent RDKit + Fixed-H InChI Stereochemical & IUPAC 2006 Audit (v2).

Independently parses rendered SVG geometry (paths, arcs, wedges, dashed hashes, crossed
alkenes, vector micro-glyphs) using lxml, reconstructs an RDKit RWMol purely from SVG 2D
coordinates (flipping SVG y-down to right-handed chemistry y-up) with ZERO brute-force
[nH] sanitization rescue and ZERO silent implicit-H auto-filling on heteroatoms.

Verifies:
  - 0 RDKit-invalid source SMILES
  - 100% raw RDKit sanitization directly from SVG (no [nH] inference crutch)
  - Fixed-H InChI (-FixedH) constitutional + tautomer exact match
  - Strict IUPAC CIP R/S tetrahedral stereochemistry (exact wedge tip -> wide orientation)
  - Strict E/Z double-bond stereochemistry + IUPAC 2006 ST-4.1 crossed unspecified alkenes
  - Explicit IUPAC 2006 GR-2.1.2 heteroatom-H compliance (OH, NH, NH2, SH, NH3+, ...)
  - Exact multi-charge (|q| >= 2), radical (•), and isotope decoding
  - Exact reported formula & MW verification against RDKit
  - Global cross-shard & in-shard Fixed-H InChIKey, SVG hash, and ID deduplication
  - Inorganic coordination schematic separation & structural verification (Shard 20)
  - Biological stereochemical sanity checks (steroids chirality, Shard 15 (1->3) glycans)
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
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from lxml import etree
from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors, rdMolDescriptors

RDLogger.DisableLog("rdApp.*")

# ---------------------------------------------------------------------------
# Independent Pure-Vector Micro-Glyph Font & Decoder (Complete ASCII + •)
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
    "J": [[(0.26, 0.0), (0.78, 0.0)], [(0.68, 0.0), (0.68, 0.78), (0.48, 0.98), (0.24, 0.94), (0.14, 0.76)]],
    "K": [[(0.18, 0.0), (0.18, 1.0)], [(0.84, 0.0), (0.20, 0.52), (0.86, 1.0)]],
    "L": [[(0.20, 0.0), (0.20, 1.0), (0.85, 1.0)]],
    "M": [[(0.10, 1.0), (0.10, 0.0), (0.50, 0.58), (0.90, 0.0), (0.90, 1.0)]],
    "N": [[(0.15, 1.0), (0.15, 0.0), (0.85, 1.0), (0.85, 0.0)]],
    "O": [[(0.50, 0.02), (0.82, 0.20), (0.86, 0.50), (0.82, 0.80), (0.50, 0.98), (0.18, 0.80), (0.14, 0.50), (0.18, 0.20), (0.50, 0.02)]],
    "P": [[(0.18, 1.0), (0.18, 0.0), (0.68, 0.0), (0.86, 0.16), (0.86, 0.38), (0.68, 0.54), (0.18, 0.54)]],
    "Q": [[(0.50, 0.02), (0.82, 0.20), (0.86, 0.50), (0.82, 0.80), (0.50, 0.98), (0.18, 0.80), (0.14, 0.50), (0.18, 0.20), (0.50, 0.02)],
          [(0.58, 0.68), (0.90, 1.02)]],
    "R": [[(0.18, 1.0), (0.18, 0.0), (0.68, 0.0), (0.86, 0.16), (0.86, 0.38), (0.68, 0.54), (0.18, 0.54)], [(0.56, 0.54), (0.86, 1.0)]],
    "S": [[(0.84, 0.18), (0.66, 0.02), (0.34, 0.02), (0.16, 0.18), (0.16, 0.36), (0.34, 0.48), (0.68, 0.54), (0.84, 0.68), (0.84, 0.84), (0.66, 0.98), (0.34, 0.98), (0.16, 0.82)]],
    "T": [[(0.10, 0.0), (0.90, 0.0)], [(0.50, 0.0), (0.50, 1.0)]],
    "U": [[(0.16, 0.0), (0.16, 0.74), (0.36, 0.98), (0.64, 0.98), (0.84, 0.74), (0.84, 0.0)]],
    "V": [[(0.12, 0.0), (0.50, 1.0), (0.88, 0.0)]],
    "W": [[(0.08, 0.0), (0.28, 1.0), (0.50, 0.44), (0.72, 1.0), (0.92, 0.0)]],
    "X": [[(0.14, 0.0), (0.86, 1.0)], [(0.86, 0.0), (0.14, 1.0)]],
    "Y": [[(0.12, 0.0), (0.50, 0.52), (0.88, 0.0)], [(0.50, 0.52), (0.50, 1.0)]],
    "Z": [[(0.16, 0.0), (0.84, 0.0), (0.16, 1.0), (0.84, 1.0)]],
    "a": [[(0.24, 0.44), (0.54, 0.34), (0.78, 0.46), (0.78, 1.0)], [(0.78, 0.64), (0.34, 0.64), (0.20, 0.78), (0.34, 0.98), (0.78, 0.92)]],
    "b": [[(0.20, 0.0), (0.20, 1.0)], [(0.20, 0.50), (0.56, 0.38), (0.80, 0.56), (0.80, 0.82), (0.56, 0.98), (0.20, 0.88)]],
    "c": [[(0.80, 0.48), (0.56, 0.36), (0.26, 0.48), (0.20, 0.68), (0.26, 0.88), (0.56, 0.98), (0.80, 0.86)]],
    "d": [[(0.80, 0.0), (0.80, 1.0)], [(0.80, 0.50), (0.42, 0.38), (0.20, 0.58), (0.20, 0.82), (0.42, 0.98), (0.80, 0.86)]],
    "e": [[(0.22, 0.68), (0.82, 0.68), (0.80, 0.46), (0.54, 0.34), (0.24, 0.48), (0.20, 0.76), (0.44, 0.98), (0.80, 0.92)]],
    "f": [[(0.76, 0.06), (0.54, 0.0), (0.42, 0.16), (0.42, 1.0)], [(0.22, 0.42), (0.72, 0.42)]],
    "g": [[(0.80, 0.38), (0.80, 1.15), (0.56, 1.28), (0.26, 1.20)], [(0.80, 0.48), (0.46, 0.36), (0.22, 0.54), (0.22, 0.78), (0.46, 0.94), (0.80, 0.82)]],
    "h": [[(0.22, 0.0), (0.22, 1.0)], [(0.22, 0.52), (0.50, 0.38), (0.78, 0.52), (0.78, 1.0)]],
    "i": [[(0.50, 0.36), (0.50, 1.0)], [(0.50, 0.06), (0.50, 0.16)]],
    "j": [[(0.58, 0.36), (0.58, 1.12), (0.40, 1.26), (0.22, 1.18)], [(0.58, 0.06), (0.58, 0.16)]],
    "k": [[(0.22, 0.0), (0.22, 1.0)], [(0.78, 0.38), (0.24, 0.70), (0.80, 1.0)]],
    "l": [[(0.46, 0.0), (0.46, 0.94), (0.64, 1.0)]],
    "m": [[(0.10, 0.38), (0.10, 1.0)], [(0.10, 0.52), (0.30, 0.38), (0.50, 0.52), (0.50, 1.0)], [(0.50, 0.52), (0.70, 0.38), (0.90, 0.52), (0.90, 1.0)]],
    "n": [[(0.22, 0.38), (0.22, 1.0)], [(0.22, 0.52), (0.50, 0.38), (0.78, 0.52), (0.78, 1.0)]],
    "o": [[(0.50, 0.36), (0.78, 0.52), (0.78, 0.82), (0.50, 0.98), (0.22, 0.82), (0.22, 0.52), (0.50, 0.36)]],
    "p": [[(0.22, 0.38), (0.22, 1.26)], [(0.22, 0.50), (0.54, 0.38), (0.80, 0.54), (0.80, 0.80), (0.54, 0.96), (0.22, 0.84)]],
    "q": [[(0.78, 0.38), (0.78, 1.26)], [(0.78, 0.50), (0.46, 0.38), (0.20, 0.54), (0.20, 0.80), (0.46, 0.96), (0.78, 0.84)]],
    "r": [[(0.26, 0.38), (0.26, 1.0)], [(0.26, 0.54), (0.52, 0.38), (0.80, 0.44)]],
    "s": [[(0.78, 0.46), (0.52, 0.36), (0.24, 0.46), (0.26, 0.62), (0.74, 0.72), (0.78, 0.88), (0.50, 0.98), (0.22, 0.88)]],
    "t": [[(0.46, 0.08), (0.46, 0.88), (0.68, 0.98)], [(0.22, 0.38), (0.74, 0.38)]],
    "u": [[(0.22, 0.38), (0.22, 0.84), (0.48, 0.98), (0.78, 0.84), (0.78, 0.38), (0.78, 1.0)]],
    "v": [[(0.18, 0.38), (0.50, 1.0), (0.82, 0.38)]],
    "w": [[(0.10, 0.38), (0.28, 1.0), (0.50, 0.56), (0.72, 1.0), (0.90, 0.38)]],
    "x": [[(0.20, 0.38), (0.80, 1.0)], [(0.80, 0.38), (0.20, 1.0)]],
    "y": [[(0.20, 0.38), (0.50, 0.96)], [(0.82, 0.38), (0.32, 1.26)]],
    "z": [[(0.20, 0.38), (0.80, 0.38), (0.20, 1.0), (0.80, 1.0)]],
    "0": [[(0.50, 0.02), (0.80, 0.18), (0.84, 0.50), (0.80, 0.82), (0.50, 0.98), (0.20, 0.82), (0.16, 0.50), (0.20, 0.18), (0.50, 0.02)],
          [(0.28, 0.78), (0.72, 0.22)]],
    "1": [[(0.28, 0.22), (0.52, 0.02), (0.52, 0.98)], [(0.24, 0.98), (0.80, 0.98)]],
    "2": [[(0.20, 0.22), (0.48, 0.02), (0.78, 0.20), (0.76, 0.44), (0.20, 0.98), (0.82, 0.98)]],
    "3": [[(0.20, 0.16), (0.50, 0.02), (0.78, 0.20), (0.52, 0.48), (0.80, 0.72), (0.50, 0.98), (0.20, 0.82)]],
    "4": [[(0.68, 0.98), (0.68, 0.02), (0.16, 0.68), (0.86, 0.68)]],
    "5": [[(0.80, 0.02), (0.24, 0.02), (0.20, 0.46), (0.54, 0.40), (0.82, 0.58), (0.80, 0.84), (0.50, 0.98), (0.18, 0.86)]],
    "6": [[(0.76, 0.12), (0.48, 0.02), (0.20, 0.24), (0.16, 0.64), (0.34, 0.96), (0.68, 0.96), (0.82, 0.72), (0.66, 0.48), (0.22, 0.54)]],
    "7": [[(0.18, 0.02), (0.84, 0.02), (0.38, 0.98)]],
    "8": [[(0.50, 0.48), (0.22, 0.34), (0.24, 0.12), (0.50, 0.02), (0.76, 0.12), (0.78, 0.34), (0.50, 0.48), (0.18, 0.66), (0.22, 0.88), (0.50, 0.98), (0.78, 0.88), (0.82, 0.66), (0.50, 0.48)]],
    "9": [[(0.24, 0.88), (0.52, 0.98), (0.80, 0.76), (0.84, 0.36), (0.66, 0.04), (0.32, 0.04), (0.18, 0.28), (0.34, 0.52), (0.78, 0.46)]],
    "+": [[(0.20, 0.50), (0.80, 0.50)], [(0.50, 0.20), (0.50, 0.80)]],
    "-": [[(0.20, 0.50), (0.80, 0.50)]],
    "•": [[(0.50, 0.26), (0.74, 0.50), (0.50, 0.74), (0.26, 0.50), (0.50, 0.26)]],
    "(": [[(0.68, 0.02), (0.36, 0.26), (0.36, 0.74), (0.68, 0.98)]],
    ")": [[(0.32, 0.02), (0.64, 0.26), (0.64, 0.74), (0.32, 0.98)]],
    ",": [[(0.54, 0.80), (0.44, 1.08)]],
}

ELEMENTS = [
    "H", "Be", "B", "C", "N", "O", "F", "Na", "Mg", "Al", "Si", "P", "S", "Cl", "K", "Ca",
    "Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Zn", "Ga", "As", "Se", "Br", "Rb", "Sr",
    "Y", "Zr", "Nb", "Mo", "Tc", "Ru", "Rh", "Pd", "Ag", "Cd", "In", "Sn", "Sb", "Te", "I",
    "Cs", "Ba", "La", "Gd", "Lu", "Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au", "Hg", "Tl",
    "Pb", "Bi", "Li", "Ac",
]

PT = Chem.GetPeriodicTable()
ELEMENT_TO_Z = {sym: PT.GetAtomicNumber(sym) for sym in ELEMENTS}

_LABEL_TRAIL_RE = re.compile(r"^(.*?)(\d*[+-])?(•*)$")
_LABEL_HYDRIDE_UNIT_CHG_RE = re.compile(r"^([A-Z][a-z]?H\d+)([+-])(•*)$")


def _parse_label_tokens(label: str) -> List[Tuple[str, str]]:
    if not label:
        return []
    if re.fullmatch(r"\d*[+-]", label):
        return [(ch, "sup") for ch in label]
    iso_m = re.match(r"^(\d+)([A-Za-z].*)$", label)
    if iso_m:
        iso_part, rest = iso_m.group(1), iso_m.group(2)
    else:
        iso_part, rest = "", label
    m_hyd = _LABEL_HYDRIDE_UNIT_CHG_RE.match(rest)
    if m_hyd:
        core, chg_part, rad_part = m_hyd.group(1), m_hyd.group(2), (m_hyd.group(3) or "")
    else:
        m = _LABEL_TRAIL_RE.match(rest)
        if m and m.group(1):
            core, chg_part, rad_part = m.group(1), (m.group(2) or ""), (m.group(3) or "")
        else:
            core, chg_part, rad_part = rest, "", ""
    tokens: List[Tuple[str, str]] = []
    for ch in iso_part:
        tokens.append((ch, "sup"))
    for ch in core:
        tokens.append((ch, "sub" if ch.isdigit() else "base"))
    for ch in chg_part:
        tokens.append((ch, "sup"))
    for ch in rad_part:
        tokens.append((ch, "sup"))
    return tokens


def _expected_polylines(label: str, cx: float, cy: float, hr: float) -> List[List[Tuple[float, float]]]:
    tokens = _parse_label_tokens(label)
    if not tokens:
        return []
    widths = [0.62 if mode == "base" else 0.44 for _, mode in tokens]
    gap = 0.12
    norm_w = sum(widths) + gap * max(0, len(tokens) - 1)
    height = min(hr * (1.12 if len(tokens) == 1 else 0.96), (hr * 1.68) / max(norm_w, 0.50))
    total_w = norm_w * height
    x_cur = cx - total_w * 0.5
    y0 = cy - height * 0.5
    out: List[List[Tuple[float, float]]] = []
    for (ch, mode), nw in zip(tokens, widths):
        strokes = GLYPH_STROKES.get(ch)
        cw = nw * height
        if strokes:
            if mode == "sup":
                sh = height * 0.54
                oy = y0 - height * 0.14
            elif mode == "sub":
                sh = height * 0.54
                oy = y0 + height * 0.48
            else:
                sh = height
                oy = y0
            for poly in strokes:
                out.append([(x_cur + px * cw, oy + py * sh) for px, py in poly])
        x_cur += cw + gap * height
    return out


# Build comprehensive candidate label table (all elements, H counts, multi-charges, radicals, isotopes, coord ligands)
CANDIDATE_LABELS: List[str] = []
_cand_seen: Set[str] = set()

def _add_cand(lbl: str) -> None:
    if lbl and lbl not in _cand_seen:
        _cand_seen.add(lbl)
        CANDIDATE_LABELS.append(lbl)

for _el in ELEMENTS:
    _add_cand(_el)
    for _chg in ("+", "-", "2+", "3+", "4+", "2-", "3-", "4-"):
        _add_cand(_el + _chg)
    _add_cand(_el + "•")
    _add_cand(_el + "••")
    for _hs in ("H", "H2", "H3", "H4"):
        if _el in ("C", "N", "O", "S", "P", "B", "Si", "Se", "As", "Al", "Ge", "Sn", "Sb", "Te", "Pb", "Bi"):
            _add_cand(_el + _hs)
            for _chg in ("+", "-", "2+", "2-"):
                _add_cand(_el + _hs + _chg)
            _add_cand(_el + _hs + "•")

for _extra in (
    "H2O", "H2S", "HF", "HCl", "HBr", "HI",
    "13C", "13CH", "13CH2", "13CH3", "14C", "2H", "3H", "15N", "15NH", "15NH2",
    "18F", "11C", "32P", "35S", "125I", "131I", "64Cu", "68Ga", "177Lu", "99Tc",
    # Shard 20 coordination ligands
    "CN", "CO", "NO", "NO2", "NCS", "SCN", "N3", "N2", "O2", "SO2",
    "PR3", "PH3", "PPh", "SR", "SMe", "SEt", "OR", "OMe", "OEt",
    "Me", "Et", "Ph", "NR3", "CF3", "His", "SeH", "SeR", "AsR", "SiR",
):
    _add_cand(_extra)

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
    if best_lbl is not None and best_err < max(0.35, hr * 0.16):
        return best_lbl
    return None


def label_to_atom_spec(lbl: str) -> Tuple[str, int, int, int, int]:
    """Strictly decode an IUPAC atom badge label to (symbol, charge, explicit_h, n_radicals, isotope).

    CRITICAL HARDENING (R11 F5):
      - NEVER returns explicit_h = None on heteroatoms! Bare 'O' -> explicit_h = 0, 'OH' -> 1,
        'NH2' -> 2, 'NH3+' -> 3, 'O-' -> 0, 'O•' -> (O, 0, 0, 1, 0), 'Cl3+' -> (Cl, +3, 0, 0, 0).
    """
    if not lbl:
        return "C", 0, 0, 0, 0
    s = lbl
    # Trailing radical dots
    n_rad = 0
    while s.endswith("•"):
        n_rad += 1
        s = s[:-1]
    # Leading isotope
    iso = 0
    m_iso = re.match(r"^(\d+)([A-Za-z].*)$", s)
    if m_iso:
        iso = int(m_iso.group(1))
        s = m_iso.group(2)

    # Trailing charge: handle hydride-with-count + unit charge FIRST ('NH3+' -> 'NH3', +1; 'BH3-' -> 'BH3', -1)
    charge = 0
    m_hyd_chg = re.match(r"^([A-Z][a-z]?H\d+)([+-])$", s)
    if m_hyd_chg:
        s = m_hyd_chg.group(1)
        charge = 1 if m_hyd_chg.group(2) == "+" else -1
    else:
        m_chg = re.search(r"(\d*)([+-])$", s)
        if m_chg:
            mag = int(m_chg.group(1)) if m_chg.group(1) else 1
            charge = mag if m_chg.group(2) == "+" else -mag
            s = s[: m_chg.start()]

    # Special standalone hydrides: H2O, H2S, HF, HCl, HBr, HI
    if s == "H2O":
        return "O", charge, 2, n_rad, iso
    if s == "H2S":
        return "S", charge, 2, n_rad, iso
    if s in ("HF", "HCl", "HBr", "HI"):
        return s[1:], charge, 1, n_rad, iso

    # Exact element symbol (0 explicit H!)
    if s in ELEMENT_TO_Z:
        return s, charge, 0, n_rad, iso

    # Element + explicit H count: OH, NH, NH2, NH3, SH, PH2, CH3, CH4, BH4, ...
    m_eh = re.match(r"^([A-Z][a-z]?)H(\d?)$", s)
    if m_eh and m_eh.group(1) in ELEMENT_TO_Z:
        sym = m_eh.group(1)
        nh = int(m_eh.group(2)) if m_eh.group(2) else 1
        return sym, charge, nh, n_rad, iso

    # Fallback (for coordination schematic shorthand ligands)
    if len(s) >= 2 and s[:2] in ELEMENT_TO_Z:
        return s[:2], charge, 0, n_rad, iso
    if s[:1] in ELEMENT_TO_Z:
        return s[:1], charge, 0, n_rad, iso
    return "C", charge, 0, n_rad, iso


# ---------------------------------------------------------------------------
# SVG Path Parsing & Independent Molecular Graph Reconstruction
# ---------------------------------------------------------------------------

_ARC_RE = re.compile(
    r"M\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)\s+a\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)"
)
_TOKEN_RE = re.compile(r"[MLZ]|[+-]?\d+(?:\.\d+)?")


def parse_arc_circles(d: str) -> List[Tuple[float, float, float]]:
    out: List[Tuple[float, float, float]] = []
    for m in _ARC_RE.finditer(d):
        x = float(m.group(1))
        y = float(m.group(2))
        r = float(m.group(3))
        out.append((x + r, y, r))
    return out


def parse_polylines(d: str) -> List[Tuple[List[Tuple[float, float]], bool]]:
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
    """Independently parse FigSmith chemical SVG into atoms, bonds, wedges, crossed alkenes & geometry."""
    root = etree.fromstring(svg_str.encode("utf-8"))

    pi_circles: List[Tuple[float, float, float]] = []
    single_segs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    multi_segs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    coord_segs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    wedge_bonds: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []  # (tip, wide)
    dash_bars: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
    carbon_dots: List[Tuple[float, float]] = []
    badges: List[Tuple[float, float, float, Optional[str]]] = []

    pending_badge_group: Optional[Tuple[str, List[Tuple[float, float, float]]]] = None
    all_coords: List[Tuple[float, float]] = []
    has_polymer_brackets = False
    has_charge_brackets = False
    unknown_glyph_count = 0

    for el in root:
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.split("}")[-1]
        if tag == "circle":
            cx = float(el.get("cx", "0"))
            cy = float(el.get("cy", "0"))
            r = float(el.get("r", "0"))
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

        if stroke == "none":
            continue

        # Aromatic inner pi-rings (should be ZERO in rebuilt corpus!)
        if fill == "none" and sw == "0.95" and role == "detail" and has_arc:
            pi_circles.extend(parse_arc_circles(d))
            continue

        # Solid wedges
        if fill != "none" and fill == stroke and sw == "0.8" and role == "contour":
            for pts, _closed in parse_polylines(d):
                if len(pts) == 3:
                    tip = pts[0]
                    wide = (0.5 * (pts[1][0] + pts[2][0]), 0.5 * (pts[1][1] + pts[2][1]))
                    wedge_bonds.append((tip, wide))
                    all_coords.extend([tip, wide])
            continue

        # Polymer brackets
        if fill == "none" and sw == "1.35" and role == "contour":
            has_polymer_brackets = True
            continue

        # Coordination charge brackets
        if fill == "none" and sw in ("1.3", "1.30") and role == "detail":
            has_charge_brackets = True
            continue

        # Single/perimeter/triple-centerline bonds
        if fill == "none" and role == "contour" and sw in ("1.45", "1.25", "1.05"):
            for pts, _ in parse_polylines(d):
                if len(pts) == 2:
                    single_segs.append((pts[0], pts[1]))
                    all_coords.extend(pts)
            continue

        # Double/triple multi-bond strokes (including crossed ST-4.1 alkenes)
        if fill == "none" and role == "contour" and sw in ("1.3", "1.1", "0.95"):
            for pts, _ in parse_polylines(d):
                if len(pts) == 2:
                    multi_segs.append((pts[0], pts[1]))
                    all_coords.extend(pts)
            continue

        # Coordination bonds
        if fill == "none" and role == "detail" and has_dash:
            for pts, _ in parse_polylines(d):
                if len(pts) == 2:
                    coord_segs.append((pts[0], pts[1]))
                    all_coords.extend(pts)
            continue

        # Dashed wedges (2-point hash bars) vs framing corner brackets (3-point polylines)
        if fill == "none" and role == "detail" and sw in ("1", "1.0"):
            for pts, _ in parse_polylines(d):
                if len(pts) == 2:
                    dash_bars.append((pts[0], pts[1]))
            continue

        # Heteroatom badge circles
        if fill != "none" and stroke != "none" and sw == "1.05" and role == "detail" and has_arc:
            if pending_badge_group is not None:
                for bx, by, br in pending_badge_group[1]:
                    badges.append((bx, by, br, None))
                    unknown_glyph_count += 1
            circles = parse_arc_circles(d)
            for bx, by, br in circles:
                all_coords.append((bx, by))
            pending_badge_group = (stroke, circles)
            continue

        # Heteroatom micro-glyph strokes (or polymer 'n' / bracket charge glyph)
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
    dash_bonds: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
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
            if sL < mL + 0.10:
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
                score = long_off * 3.0 + abs(perp_off - 1.8) * 0.2
                if score < best_score:
                    best_score = score
                    best_si = si
        if best_si >= 0:
            single_orders[best_si] = min(3, single_orders[best_si] + 1)
            multi_used[mi] = True

    # Pair remaining unconsumed multi_segs into (a) parallel acyclic double bonds or (b) IUPAC ST-4.1 crossed double bonds
    unmatched_mi = [mi for mi, u in enumerate(multi_used) if not u]
    multi_geoms = {mi: _seg_geom(*multi_segs[mi]) for mi in unmatched_mi}
    pair_cands: List[Tuple[float, int, int, bool]] = []  # (score, mi, mj, is_crossed)
    for idx_i in range(len(unmatched_mi)):
        mi = unmatched_mi[idx_i]
        L1, ux1, uy1, mx1, my1 = multi_geoms[mi]
        for idx_j in range(idx_i + 1, len(unmatched_mi)):
            mj = unmatched_mi[idx_j]
            L2, ux2, uy2, mx2, my2 = multi_geoms[mj]
            if abs(L1 - L2) > max(0.28, 0.06 * max(L1, L2)):
                continue
            dot = abs(ux1 * ux2 + uy1 * uy2)
            dx = mx2 - mx1
            dy = my2 - my1
            mid_dist = math.hypot(dx, dy)
            # Check crossed double bond (same midpoint, distinct crossing angle)
            if mid_dist < 0.20 and dot < 0.996:
                a1, a2 = multi_segs[mi]
                b1, b2 = multi_segs[mj]
                if math.hypot(a1[0] - b1[0], a1[1] - b1[1]) > math.hypot(a1[0] - b2[0], a1[1] - b2[1]):
                    b1, b2 = b2, b1
                sep1 = math.hypot(a1[0] - b1[0], a1[1] - b1[1])
                sep2 = math.hypot(a2[0] - b2[0], a2[1] - b2[1])
                if 0.6 <= sep1 <= 3.8 and 0.6 <= sep2 <= 3.8 and abs(sep1 - sep2) < 0.30:
                    score = mid_dist * 5.0 + abs(L1 - L2) * 3.0 + abs(sep1 - sep2) * 2.0
                    pair_cands.append((score, mi, mj, True))
                    continue
            # Check parallel double bond
            if dot >= 0.992:
                long_off = abs(dx * ux1 + dy * uy1)
                if long_off > max(0.45, 0.08 * L1):
                    continue
                perp_off = abs(-dx * uy1 + dy * ux1)
                if 0.8 <= perp_off <= 3.8:
                    score = long_off * 4.0 + abs(L1 - L2) * 3.0 + abs(perp_off - 2.0) * 0.15
                    pair_cands.append((score, mi, mj, False))
    pair_cands.sort()

    acyclic_double_bonds: List[Tuple[Tuple[float, float], Tuple[float, float], bool]] = []
    paired: Set[int] = set()
    for _, mi, mj, is_crossed in pair_cands:
        if mi in paired or mj in paired:
            continue
        paired.add(mi)
        paired.add(mj)
        a1, a2 = multi_segs[mi]
        b1, b2 = multi_segs[mj]
        if math.hypot(a1[0] - b1[0], a1[1] - b1[1]) > math.hypot(a1[0] - b2[0], a1[1] - b2[1]):
            b1, b2 = b2, b1
        c1 = (0.5 * (a1[0] + b1[0]), 0.5 * (a1[1] + b1[1]))
        c2 = (0.5 * (a2[0] + b2[0]), 0.5 * (a2[1] + b2[1]))
        acyclic_double_bonds.append((c1, c2, is_crossed))

    unpaired_multi = len(unmatched_mi) - len(paired)

    raw_bonds: List[Tuple[Tuple[float, float], Tuple[float, float], int, Optional[str]]] = []
    for (p1, p2), order in zip(single_segs, single_orders):
        raw_bonds.append((p1, p2, order, None))
    for p1, p2, is_crossed in acyclic_double_bonds:
        raw_bonds.append((p1, p2, 2, "crossed" if is_crossed else None))
    for tip, wide in wedge_bonds:
        raw_bonds.append((tip, wide, 1, "wedge"))
    for tip, wide in dash_bonds:
        raw_bonds.append((tip, wide, 1, "dash"))
    for p1, p2 in coord_segs:
        raw_bonds.append((p1, p2, 1, "coord"))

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
            edge_map[key] = (
                u if stereo in ("wedge", "dash") else eu,
                v if stereo in ("wedge", "dash") else ev,
                max(eord, order),
                stereo or est,
            )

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

    if not verts and carbon_dots:
        for cx, cy in carbon_dots:
            get_or_add_vert((cx, cy))

    bonds_list = list(edge_map.values())
    n_v = len(verts)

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
        "pi_circles_total": len(pi_circles),
        "unpaired_multi": unpaired_multi,
        "unknown_glyphs": unknown_glyph_count,
        "has_polymer_brackets": has_polymer_brackets,
        "has_charge_brackets": has_charge_brackets,
        "n_wedges": len(wedge_bonds),
        "n_dashes": len(dash_bonds),
        "n_crossed_alkenes": sum(1 for _, _, _, st in bonds_list if st == "crossed"),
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
# Strict Raw RDKit Reconstruction (ZERO [nH] Rescue, ZERO Silent Heteroatom-H Fill!)
# ---------------------------------------------------------------------------

def build_rdkit_from_svg_graph(
    g: Dict[str, Any],
    *,
    reorient_backwards_wedges: bool = False,
) -> Tuple[Optional[Chem.Mol], Dict[str, Any]]:
    """Construct RDKit Mol strictly from parsed SVG graph (NO [nH] brute-force rescue!)."""
    verts = g["verts"]
    atom_labels = g["atom_labels"]
    bonds = g["bonds"]

    if not verts:
        return None, {"error": "empty_svg_graph"}

    rw = Chem.RWMol()
    n_heteroatoms_checked = 0
    for vi in range(len(verts)):
        lbl = atom_labels.get(vi)
        if lbl is None:
            # Implicit skeletal carbon vertex (no badge)
            atom = Chem.Atom(6)
        else:
            sym, chg, exp_h, n_rad, iso = label_to_atom_spec(lbl)
            z = ELEMENT_TO_Z.get(sym, 6)
            atom = Chem.Atom(z)
            if chg != 0:
                atom.SetFormalCharge(chg)
            if n_rad != 0:
                atom.SetNumRadicalElectrons(n_rad)
            if iso != 0:
                atom.SetIsotope(iso)
            # STRICT IUPAC 2006 GR-2.1.2 enforcement:
            # Every badged atom (all heteroatoms + badged C) MUST specify its exact H count!
            # RDKit is FORBIDDEN from silently auto-filling missing H on bare O/N/S/P!
            atom.SetNumExplicitHs(exp_h)
            atom.SetNoImplicit(True)
            if z != 6 and z != 1:
                n_heteroatoms_checked += 1
        rw.AddAtom(atom)

    stereo_bonds_meta: List[Tuple[int, int, str]] = []
    crossed_bond_pairs: Set[Tuple[int, int]] = set()
    for u, v, order, stereo in bonds:
        if order == 2:
            bt = Chem.BondType.DOUBLE
        elif order == 3:
            bt = Chem.BondType.TRIPLE
        else:
            bt = Chem.BondType.SINGLE
        rw.AddBond(u, v, bt)
        if stereo in ("wedge", "dash"):
            stereo_bonds_meta.append((u, v, stereo))
        elif stereo == "crossed":
            crossed_bond_pairs.add((min(u, v), max(u, v)))

    # Right-handed conformer: single y-flip (SVG y-down -> Chemistry y-up)
    conf = Chem.Conformer(len(verts))
    for vi, (xs, ys) in enumerate(verts):
        conf.SetAtomPosition(vi, (xs, -ys, 0.0))
    rw.AddConformer(conf)

    # STRICT RAW SANITIZATION — ZERO [nH] brute-force rescue!
    mol = rw.GetMol()
    try:
        Chem.SanitizeMol(mol)
    except Exception as exc:
        return None, {"error": f"raw_sanitize_failed:{type(exc).__name__}"}

    pot_centers = {
        s.centeredOn
        for s in Chem.FindPotentialStereo(mol)
        if s.type == Chem.StereoType.Atom_Tetrahedral
    }

    n_wedge_forward = 0
    n_wedge_backwards = 0
    n_wedge_neither = 0
    n_wedge_both = 0

    rw2 = Chem.RWMol(mol)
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
            if b.GetBeginAtomIdx() != use_u:
                bt = b.GetBondType()
                rw2.RemoveBond(use_u, use_v)
                rw2.AddBond(use_u, use_v, bt)
                b = rw2.GetBondBetweenAtoms(use_u, use_v)
            b.SetBondDir(Chem.BondDir.BEGINWEDGE if st == "wedge" else Chem.BondDir.BEGINDASH)

    final_mol = rw2.GetMol()
    Chem.AssignChiralTypesFromBondDirs(final_mol)
    Chem.DetectBondStereochemistry(final_mol)
    # Restore IUPAC ST-4.1 STEREOANY on crossed double bonds so no spurious E/Z is fabricated
    for b in final_mol.GetBonds():
        ek = (min(b.GetBeginAtomIdx(), b.GetEndAtomIdx()), max(b.GetBeginAtomIdx(), b.GetEndAtomIdx()))
        if ek in crossed_bond_pairs:
            b.SetStereo(Chem.BondStereo.STEREOANY)
    Chem.AssignStereochemistry(final_mol, cleanIt=True, force=True)

    meta = {
        "n_heteroatoms_explicitly_checked": n_heteroatoms_checked,
        "n_wedge_forward": n_wedge_forward,
        "n_wedge_backwards": n_wedge_backwards,
        "n_wedge_both_chiral": n_wedge_both,
        "n_wedge_neither_chiral": n_wedge_neither,
    }
    return final_mol, meta


# ---------------------------------------------------------------------------
# Fixed-H InChI Layer Parsing & Stereochemical Comparison
# ---------------------------------------------------------------------------

def parse_inchi_layers(inchi: str) -> Dict[str, str]:
    """Split Standard or Fixed-H InChI string into canonical layers (preserving /f fixed-H block)."""
    if not inchi or not inchi.startswith("InChI="):
        return {}
    # Separate optional /f fixed-H block from main block
    main_part, fixed_part = (inchi.split("/f/", 1) + [""])[:2]
    parts = main_part.split("/")
    layers: Dict[str, str] = {"version": parts[0]}
    if len(parts) >= 2:
        layers["formula"] = parts[1]
    for p in parts[2:]:
        if not p:
            continue
        prefix = p[0]
        if prefix in ("c", "h", "q", "p", "b", "t", "m", "s", "i"):
            layers[prefix] = p[1:]
    if fixed_part:
        layers["f"] = fixed_part
    return layers


def constitutional_fixed_h_key(layers: Dict[str, str]) -> str:
    """Strict constitutional + tautomer identity: formula + c + h + q + p + i + Fixed-H /f."""
    return "|".join(
        f"{k}:{layers.get(k, '')}" for k in ("formula", "c", "h", "q", "p", "i", "f")
    )


def compare_stereo_centers(
    src_mol: Chem.Mol,
    svg_mol: Chem.Mol,
    src_layers: Dict[str, str],
    svg_layers: Dict[str, str],
) -> Dict[str, Any]:
    """Compare strict CIP R/S and double-bond E/Z between source and SVG mols."""
    # Remove explicit chiral H atoms only for heavy-atom substructure isomorphism mapping
    # (chiral tags on heavy atoms are preserved by RemoveHs in RDKit!)
    svg_heavy = Chem.RemoveHs(svg_mol)
    Chem.AssignStereochemistry(svg_heavy, cleanIt=False, force=False)

    src_cc = dict(Chem.FindMolChiralCenters(src_mol, includeUnassigned=True))
    svg_cc = dict(Chem.FindMolChiralCenters(svg_heavy, includeUnassigned=True))

    src_assigned = {i: v for i, v in src_cc.items() if v in ("R", "S")}
    svg_assigned = {i: v for i, v in svg_cc.items() if v in ("R", "S")}

    per_center = {"exact": 0, "inverted": 0, "lost_unassigned": 0, "spurious": 0, "mapped": False}
    if (
        src_layers.get("formula") == svg_layers.get("formula")
        and src_layers.get("c", "") == svg_layers.get("c", "")
        and src_mol.GetNumAtoms() == svg_heavy.GetNumAtoms()
    ):
        matches = svg_heavy.GetSubstructMatches(src_mol, uniquify=False, maxMatches=256)
        if matches:
            best_score = (-1, -1, -1)
            best_counts = None
            for m in matches:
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
        elif not src_b and src_ez_bonds:
            # InChI suppresses main /b on resonance-symmetric cyanines or puts /b inside Fixed-H /f/.../b.
            # Enforce BOTH exact Fixed-H /f match (if present) AND strict RDKit substructure-mapped
            # bond-by-bond STEREOE/STEREOZ equality on every specified src_ez_bond!
            fixed_b_ok = True
            sf = src_layers.get("f", "")
            vf = svg_layers.get("f", "")
            s_fb = next((p[1:] for p in sf.split("/") if p.startswith("b")), "")
            v_fb = next((p[1:] for p in vf.split("/") if p.startswith("b")), "")
            if s_fb and s_fb != v_fb:
                fixed_b_ok = False
            mapped_ez_ok = False
            if (
                fixed_b_ok
                and src_layers.get("formula") == svg_layers.get("formula")
                and src_layers.get("c", "") == svg_layers.get("c", "")
                and src_mol.GetNumAtoms() == svg_heavy.GetNumAtoms()
            ):
                matches = svg_heavy.GetSubstructMatches(src_mol, uniquify=False, maxMatches=128)
                for m in matches:
                    all_ok = True
                    for si in src_ez_bonds:
                        sb = src_mol.GetBondWithIdx(si.centeredOn)
                        vb = svg_heavy.GetBondBetweenAtoms(m[sb.GetBeginAtomIdx()], m[sb.GetEndAtomIdx()])
                        if vb is None or vb.GetStereo() != sb.GetStereo():
                            all_ok = False
                            break
                    if all_ok:
                        mapped_ez_ok = True
                        break
            if mapped_ez_ok:
                ez_status = "exact_match"
            elif not svg_ez_bonds:
                ez_status = "lost_unassigned"
            else:
                ez_status = "mismatch"
        elif not svg_b:
            ez_status = "lost_unassigned"
        else:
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
    tags = {t.lower() for t in (rec.get("tags") or [])}

    if src_mol is None:
        return classes

    if n_chiral_assigned == 0 and n_ez_assigned == 0:
        classes.append("achiral_no_stereo")
    if n_chiral_assigned == 1:
        classes.append("single_chiral_center")
    elif n_chiral_assigned >= 2:
        classes.append("multi_chiral_center")
    if n_ez_assigned >= 1:
        classes.append("ez_alkenes")

    if (
        shard_name == "shard_v2_15.jsonl.zst"
        or any(k in col for k in ("sugar", "aldose", "pentose", "alditol", "aldonic", "glucuronide", "glycan", "saccharide", "carbohydrate", "nucleoside", "nucleotide"))
        or any(k in tags for k in ("carbohydrate", "monosaccharide", "disaccharide", "glycan", "sugar"))
    ):
        classes.append("sugars_carbohydrates")

    if (
        any(k in col for k in ("amino acid", "dipeptide", "tripeptide", "acylalanine", "acylaspartate", "acylglutam", "acylglycine", "acylisoleucine", "acylleucine", "acylmethionine", "acylphenylalanine", "acylproline", "acylserine", "acyltryptophan", "acyltyrosine", "acylvaline", "diketopiperazine", "polypeptide"))
        or any(k in tags for k in ("amino_acid", "peptide", "dipeptide", "tripeptide"))
    ):
        classes.append("amino_acids_peptides")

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

    charges = [a.GetFormalCharge() for a in src_mol.GetAtoms()]
    has_pos = any(c > 0 for c in charges)
    has_neg = any(c < 0 for c in charges)
    if has_pos or has_neg:
        classes.append("charged")
    if has_pos and has_neg:
        classes.append("zwitterionic")
    if any(abs(c) >= 2 for c in charges):
        classes.append("multicharged")

    return classes


# ---------------------------------------------------------------------------
# Per-Record Hardened Audit Worker
# ---------------------------------------------------------------------------

def audit_record(item: Tuple[str, str]) -> Dict[str, Any]:
    shard_name, raw_line = item
    rec = json.loads(raw_line)
    rid = rec["id"]
    title = rec.get("title", "")
    collection = rec.get("collection", "")
    tags = list(rec.get("tags") or [])
    smiles = rec.get("smiles")
    svg = rec["svg"]
    corpus_version = "v3" if "v3" in shard_name else "v2"

    svg_no_comment = re.sub(r"<!--.*?-->", "", svg, count=1, flags=re.S).strip()
    svg_hash = hashlib.sha256(svg_no_comment.encode("utf-8")).hexdigest()[:16]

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

    # Non-SMILES records: MUST be strictly typed chemistry_inorganic_schematic (Shard 20 coordination complexes)
    if not smiles:
        is_inorg = "chemistry_inorganic_schematic" in tags
        is_porph = "porphyrin" in rid or "porphyrin" in tags
        n_db = sum(1 for _, _, ord_, _ in g["bonds"] if ord_ == 2)
        porph_ok = (n_db == 11) if is_porph else None
        return {
            "id": rid,
            "title": title,
            "collection": collection,
            "shard": shard_name,
            "corpus_version": corpus_version,
            "has_smiles": False,
            "smiles": None,
            "is_inorganic_schematic": is_inorg,
            "porphyrin_11_db_ok": porph_ok,
            "svg_hash": svg_hash,
            "svg_parse_ok": True,
            "n_svg_atoms": len(g["verts"]),
            "n_svg_bonds": len(g["bonds"]),
            "unknown_glyphs": g["unknown_glyphs"],
            "unpaired_multi": g["unpaired_multi"],
            "geom": g["geom"],
            "reported_formula": rec.get("formula"),
            "reported_mw": rec.get("mw"),
        }

    # Parse source SMILES strictly in RDKit
    src_mol = Chem.MolFromSmiles(smiles)
    if src_mol is None:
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
    src_inchi_fh = Chem.MolToInchi(src_mol, options="-FixedH") or ""
    src_inchikey_fh = Chem.InchiToInchiKey(src_inchi_fh) if src_inchi_fh else ""
    src_layers = parse_inchi_layers(src_inchi_fh)
    src_formula = rdMolDescriptors.CalcMolFormula(src_mol)
    src_mw = round(float(Descriptors.MolWt(src_mol)), 2)
    src_const_key = constitutional_fixed_h_key(src_layers)

    src_n_heavy = src_mol.GetNumHeavyAtoms()
    src_n_bonds = src_mol.GetNumBonds()
    src_n_rings = src_mol.GetRingInfo().NumRings()
    src_has_charge = any(a.GetFormalCharge() != 0 for a in src_mol.GetAtoms())
    src_has_multicharge = any(abs(a.GetFormalCharge()) >= 2 for a in src_mol.GetAtoms())
    src_has_radical = any(a.GetNumRadicalElectrons() > 0 for a in src_mol.GetAtoms())
    src_has_isotope = any(a.GetIsotope() != 0 for a in src_mol.GetAtoms())
    src_heteroatoms_with_h = sum(
        1 for a in src_mol.GetAtoms()
        if a.GetAtomicNum() not in (1, 6) and a.GetTotalNumHs() > 0
    )

    src_cc = Chem.FindMolChiralCenters(src_mol, includeUnassigned=True)
    n_chiral_assigned = sum(1 for _, v in src_cc if v in ("R", "S"))
    n_ez_assigned = sum(
        1
        for s in Chem.FindPotentialStereo(src_mol)
        if s.type == Chem.StereoType.Bond_Double and s.specified == Chem.StereoSpecified.Specified
    )
    classes = classify_record(rec, shard_name, src_mol, n_chiral_assigned, n_ez_assigned)
    is_flat_steroid = ("steroids" in classes) and (n_chiral_assigned == 0)

    # Strict raw SVG -> RDKit reconstruction (ZERO [nH] inference, ZERO implicit heteroatom-H fill!)
    svg_mol_strict, meta_strict = build_rdkit_from_svg_graph(g, reorient_backwards_wedges=False)

    # Compute heavy-atom collision check (ignoring explicit chiral H badges)
    n_svg_explicit_h = sum(
        1 for lbl in g["atom_labels"].values()
        if label_to_atom_spec(lbl)[0] == "H"
    )
    n_svg_heavy = len(g["verts"]) - n_svg_explicit_h
    collapsed_atom_collision = n_svg_heavy < src_n_heavy
    g["geom"]["collapsed_atom_collision"] = collapsed_atom_collision

    rep_formula = rec.get("formula")
    rep_mw = rec.get("mw")
    rep_formula_ok = (rep_formula == src_formula) if rep_formula else False
    rep_mw_ok = (rep_mw is not None and abs(float(rep_mw) - src_mw) <= 0.05)

    if svg_mol_strict is None:
        san_reason = "superimposed_atom_collision" if collapsed_atom_collision else meta_strict.get("error", "raw_sanitize_failed")
        return {
            "id": rid,
            "title": title,
            "collection": collection,
            "shard": shard_name,
            "corpus_version": corpus_version,
            "has_smiles": True,
            "smiles": smiles,
            "src_rdkit_valid": True,
            "src_inchi_fh": src_inchi_fh,
            "src_inchikey_fh": src_inchikey_fh,
            "src_const_key": src_const_key,
            "src_formula": src_formula,
            "src_mw": src_mw,
            "reported_formula": rep_formula,
            "reported_formula_matches_rdkit": rep_formula_ok,
            "reported_mw_matches_rdkit": rep_mw_ok,
            "src_n_atoms": src_n_heavy,
            "src_n_bonds": src_n_bonds,
            "n_svg_atoms": n_svg_heavy,
            "n_svg_bonds": len(g["bonds"]),
            "classes": classes,
            "is_flat_steroid": is_flat_steroid,
            "src_has_multicharge": src_has_multicharge,
            "src_has_radical": src_has_radical,
            "src_has_isotope": src_has_isotope,
            "n_src_chiral_assigned": n_chiral_assigned,
            "n_src_ez": n_ez_assigned,
            "svg_hash": svg_hash,
            "svg_parse_ok": True,
            "svg_rdkit_ok": False,
            "svg_rdkit_error": san_reason,
            "iupac_heteroatom_h_compliant": False,
            "unknown_glyphs": g["unknown_glyphs"],
            "unpaired_multi": g["unpaired_multi"],
            "pi_circles_total": g["pi_circles_total"],
            "geom": g["geom"],
        }

    svg_inchi_fh_strict = Chem.MolToInchi(svg_mol_strict, options="-FixedH") or ""
    svg_layers_strict = parse_inchi_layers(svg_inchi_fh_strict)
    svg_formula = rdMolDescriptors.CalcMolFormula(svg_mol_strict)

    conn_match = (
        src_layers.get("formula") == svg_layers_strict.get("formula")
        and src_layers.get("c", "") == svg_layers_strict.get("c", "")
    )
    skeleton_match = (
        src_n_heavy == svg_mol_strict.GetNumHeavyAtoms()
        and src_layers.get("c", "") == svg_layers_strict.get("c", "")
    )
    # STRICT Fixed-H constitutional + tautomer match!
    fixed_h_const_match = (src_const_key == constitutional_fixed_h_key(svg_layers_strict))

    # IUPAC 2006 GR-2.1.2 explicit heteroatom-H verification:
    # Because build_rdkit_from_svg_graph forbids implicit H on all heteroatom badges,
    # passing Fixed-H formula + /h + /f equality proves EVERY heteroatom's explicit H count matches!
    # Also explicitly verify every heteroatom badge with H > 0 in SVG matches src heteroatom H count.
    svg_heteroatoms_with_h = sum(
        1 for a in svg_mol_strict.GetAtoms()
        if a.GetAtomicNum() not in (1, 6) and a.GetTotalNumHs() > 0
    )
    iupac_heteroatom_h_ok = (
        fixed_h_const_match
        and (svg_heteroatoms_with_h == src_heteroatoms_with_h)
        and (g["pi_circles_total"] == 0)
    )

    const_mismatch_reason = None
    if not fixed_h_const_match:
        if collapsed_atom_collision:
            const_mismatch_reason = "superimposed_atom_collision"
        elif src_layers.get("q", "") != svg_layers_strict.get("q", ""):
            const_mismatch_reason = "charge_mismatch"
        elif src_layers.get("f", "") != svg_layers_strict.get("f", ""):
            const_mismatch_reason = "fixed_h_tautomer_mismatch"
        elif src_layers.get("h", "") != svg_layers_strict.get("h", ""):
            const_mismatch_reason = "hydrogen_count_mismatch"
        elif src_layers.get("i", "") != svg_layers_strict.get("i", ""):
            const_mismatch_reason = "isotope_mismatch"
        else:
            const_mismatch_reason = "connectivity_graph_mismatch"

    full_fixed_h_inchi_match_strict = bool(src_inchi_fh) and (src_inchi_fh == svg_inchi_fh_strict)

    stereo_strict = compare_stereo_centers(src_mol, svg_mol_strict, src_layers, svg_layers_strict)
    spec_stereo_match_strict = (
        fixed_h_const_match
        and stereo_strict["tet_status"] in ("achiral_ok", "exact_match")
        and stereo_strict["ez_status"] in ("no_ez_ok", "exact_match", "unspecified_in_src_2d_assigned")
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
        "src_inchi_fh": src_inchi_fh,
        "src_inchikey_fh": src_inchikey_fh,
        "src_const_key": src_const_key,
        "src_formula": src_formula,
        "src_mw": src_mw,
        "svg_formula": svg_formula,
        "reported_formula": rep_formula,
        "reported_formula_matches_rdkit": rep_formula_ok,
        "reported_mw_matches_rdkit": rep_mw_ok,
        "src_n_atoms": src_n_heavy,
        "src_n_bonds": src_n_bonds,
        "n_svg_atoms": n_svg_heavy,
        "n_svg_bonds": len(g["bonds"]),
        "src_n_rings": src_n_rings,
        "src_has_charge": src_has_charge,
        "src_has_multicharge": src_has_multicharge,
        "src_has_radical": src_has_radical,
        "src_has_isotope": src_has_isotope,
        "is_flat_steroid": is_flat_steroid,
        "classes": classes,
        "svg_hash": svg_hash,
        "svg_parse_ok": True,
        "svg_rdkit_ok": True,
        "svg_inchi_fh_strict": svg_inchi_fh_strict,
        "conn_match": conn_match,
        "skeleton_match": skeleton_match,
        "fixed_h_const_match": fixed_h_const_match,
        "iupac_heteroatom_h_compliant": iupac_heteroatom_h_ok,
        "const_mismatch_reason": const_mismatch_reason,
        "full_fixed_h_inchi_match_strict": full_fixed_h_inchi_match_strict,
        "spec_stereo_match_strict": spec_stereo_match_strict,
        "stereo_strict": stereo_strict,
        "wedge_meta": meta_strict,
        "unknown_glyphs": g["unknown_glyphs"],
        "unpaired_multi": g["unpaired_multi"],
        "pi_circles_total": g["pi_circles_total"],
        "n_crossed_alkenes": g["n_crossed_alkenes"],
        "geom": g["geom"],
    }


# ---------------------------------------------------------------------------
# Aggregation & Release Gate Reporting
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
    fh_const_ok = sum(1 for r in svg_rdkit_ok if r["fixed_h_const_match"])
    iupac_h_ok = sum(1 for r in valid_src if r.get("iupac_heteroatom_h_compliant"))
    full_fh_strict = sum(1 for r in svg_rdkit_ok if r["full_fixed_h_inchi_match_strict"])
    spec_strict = sum(1 for r in svg_rdkit_ok if r["spec_stereo_match_strict"])
    pi_circle_records = sum(1 for r in valid_src if r.get("pi_circles_total", 0) > 0)

    rep_f_match = sum(1 for r in valid_src if r.get("reported_formula_matches_rdkit") is True)
    rep_mw_match = sum(1 for r in valid_src if r.get("reported_mw_matches_rdkit") is True)

    mc_rows = [r for r in valid_src if r.get("src_has_multicharge")]
    rad_rows = [r for r in valid_src if r.get("src_has_radical")]
    iso_rows = [r for r in valid_src if r.get("src_has_isotope")]
    flat_steroids = sum(1 for r in valid_src if r.get("is_flat_steroid"))

    w_fwd = sum(r["wedge_meta"].get("n_wedge_forward", 0) for r in svg_rdkit_ok)
    w_bwd = sum(r["wedge_meta"].get("n_wedge_backwards", 0) for r in svg_rdkit_ok)
    w_both = sum(r["wedge_meta"].get("n_wedge_both_chiral", 0) for r in svg_rdkit_ok)
    w_neither = sum(r["wedge_meta"].get("n_wedge_neither_chiral", 0) for r in svg_rdkit_ok)
    w_tot = w_fwd + w_bwd + w_both + w_neither

    chiral_all_valid_src = [
        r for r in valid_src
        if (r.get("stereo_strict", {}).get("n_src_chiral_assigned", r.get("n_src_chiral_assigned", 0))) > 0
    ]
    chiral_mols = [r for r in svg_rdkit_ok if r["stereo_strict"]["n_src_chiral_assigned"] > 0]
    chiral_const_ok = [r for r in chiral_mols if r["fixed_h_const_match"]]
    st_cnt = Counter(r["stereo_strict"]["tet_status"] for r in chiral_const_ok)
    c_ex = sum(r["stereo_strict"]["per_center"]["exact"] for r in chiral_const_ok if r["stereo_strict"]["per_center"]["mapped"])
    c_inv = sum(r["stereo_strict"]["per_center"]["inverted"] for r in chiral_const_ok if r["stereo_strict"]["per_center"]["mapped"])
    c_lost = sum(r["stereo_strict"]["per_center"]["lost_unassigned"] for r in chiral_const_ok if r["stereo_strict"]["per_center"]["mapped"])
    c_spur = sum(r["stereo_strict"]["per_center"]["spurious"] for r in svg_rdkit_ok if r["fixed_h_const_match"] and r["stereo_strict"]["per_center"]["mapped"])
    c_tot = c_ex + c_inv + c_lost

    ez_mols_all_src = [
        r for r in valid_src
        if (r.get("stereo_strict", {}).get("n_src_ez", r.get("n_src_ez", 0))) > 0
    ]
    ez_mols_const_ok = [r for r in svg_rdkit_ok if r["fixed_h_const_match"] and r["stereo_strict"]["n_src_ez"] > 0]
    ez_cnt = Counter(r["stereo_strict"]["ez_status"] for r in ez_mols_const_ok)
    ez_spur = sum(1 for r in svg_rdkit_ok if r["fixed_h_const_match"] and r["stereo_strict"]["ez_status"] == "spurious")
    ez_unspec_2d = sum(1 for r in svg_rdkit_ok if r["fixed_h_const_match"] and r["stereo_strict"]["ez_status"] == "unspecified_in_src_2d_assigned")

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
        if not r["fixed_h_const_match"] and r.get("const_mismatch_reason")
    )
    parser_diag = {
        "unknown_glyph_records_on_valid_smiles": sum(1 for r in valid_src if r.get("unknown_glyphs", 0) > 0),
        "unpaired_multi_records_on_valid_smiles": sum(1 for r in valid_src if r.get("unpaired_multi", 0) > 0),
        "pi_circle_records_on_valid_smiles": pi_circle_records,
        "crossed_alkene_records_on_valid_smiles": sum(1 for r in valid_src if r.get("n_crossed_alkenes", 0) > 0),
    }

    return {
        "total_records": total,
        "with_smiles": len(with_smiles),
        "without_smiles_inorganic_schematics": len(no_smiles),
        "src_smiles_rdkit_valid": len(valid_src),
        "src_smiles_rdkit_invalid": len(invalid_src),
        "src_smiles_rdkit_valid_pct": pct(len(valid_src), len(with_smiles)),
        "src_invalid_reasons": dict(Counter(r.get("src_invalid_reason", "unknown") for r in invalid_src)),
        "reported_formula_matches_rdkit": rep_f_match,
        "reported_formula_match_pct": pct(rep_f_match, len(valid_src)),
        "reported_mw_matches_rdkit": rep_mw_match,
        "reported_mw_match_pct": pct(rep_mw_match, len(valid_src)),
        "svg_parse_ok": len(svg_parsed),
        "svg_raw_rdkit_sanitized": len(svg_rdkit_ok),
        "svg_raw_rdkit_sanitized_pct": pct(len(svg_rdkit_ok), len(valid_src)),
        "svg_rdkit_errors": dict(Counter(r.get("svg_rdkit_error", "unknown") for r in valid_src if not r.get("svg_rdkit_ok"))),
        "connectivity_formula_match": conn_ok,
        "skeleton_connectivity_match": skel_ok,
        "fixed_h_constitutional_match": fh_const_ok,
        "fixed_h_constitutional_match_pct_of_sanitized": pct(fh_const_ok, len(svg_rdkit_ok)),
        "fixed_h_constitutional_match_pct_of_valid_src": pct(fh_const_ok, len(valid_src)),
        "iupac_gr212_heteroatom_h_compliant": iupac_h_ok,
        "iupac_gr212_heteroatom_h_compliant_pct": pct(iupac_h_ok, len(valid_src)),
        "const_mismatch_reasons": dict(const_mismatch_reasons),
        "svg_parser_diagnostics": parser_diag,
        "full_fixed_h_inchi_match_strict": full_fh_strict,
        "full_fixed_h_inchi_match_strict_pct_of_valid_src": pct(full_fh_strict, len(valid_src)),
        "specified_stereo_and_fixed_h_const_match_strict": spec_strict,
        "specified_stereo_and_fixed_h_const_match_strict_pct_of_valid_src": pct(spec_strict, len(valid_src)),
        "multicharge_audit": {
            "total": len(mc_rows),
            "fixed_h_exact": sum(1 for r in mc_rows if r.get("fixed_h_const_match")),
            "exact_pct": pct(sum(1 for r in mc_rows if r.get("fixed_h_const_match")), len(mc_rows)),
        },
        "radical_audit": {
            "total": len(rad_rows),
            "fixed_h_exact": sum(1 for r in rad_rows if r.get("fixed_h_const_match")),
            "exact_pct": pct(sum(1 for r in rad_rows if r.get("fixed_h_const_match")), len(rad_rows)),
        },
        "isotope_audit": {
            "total": len(iso_rows),
            "fixed_h_exact": sum(1 for r in iso_rows if r.get("fixed_h_const_match")),
            "exact_pct": pct(sum(1 for r in iso_rows if r.get("fixed_h_const_match")), len(iso_rows)),
        },
        "flat_steroids_count": flat_steroids,
        "wedge_orientation_audit": {
            "total_rendered_wedges_and_dashes": w_tot,
            "tip_on_chiral_center_forward": w_fwd,
            "tip_on_nonchiral_backwards_iupac_violation": w_bwd,
            "both_ends_chiral": w_both,
            "neither_end_chiral": w_neither,
            "backwards_pct": pct(w_bwd, w_tot),
        },
        "tetrahedral_stereo_strict": {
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
        },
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
    by_const: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r.get("src_rdkit_valid") and r.get("src_const_key"):
            by_const[r["src_const_key"]].append(r)

    n_families = 0
    n_records_in_families = 0
    n_pairs_total = 0
    n_pairs_identical_svg = 0
    n_pairs_identical_svg_inchi_strict = 0
    n_pairs_both_exact_strict = 0
    n_pairs_swapped_enantiomers_strict = 0

    for _ckey, members in by_const.items():
        by_src_inchi: Dict[str, Dict[str, Any]] = {}
        for m in members:
            si = m["src_inchi_fh"]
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
                    ai_s, bi_s = a["svg_inchi_fh_strict"], b["svg_inchi_fh_strict"]
                    if ai_s == bi_s:
                        n_pairs_identical_svg_inchi_strict += 1
                    if a["full_fixed_h_inchi_match_strict"] and b["full_fixed_h_inchi_match_strict"]:
                        n_pairs_both_exact_strict += 1
                    if ai_s == b["src_inchi_fh"] and bi_s == a["src_inchi_fh"]:
                        n_pairs_swapped_enantiomers_strict += 1

    return {
        "n_distinct_stereoisomer_families": n_families,
        "n_unique_stereoisomers_in_families": n_records_in_families,
        "n_stereoisomer_pairs_total": n_pairs_total,
        "pairs_identical_svg_pixels": n_pairs_identical_svg,
        "pairs_collapsed_same_reconstructed_inchi_strict": n_pairs_identical_svg_inchi_strict,
        "pairs_swapped_enantiomers_strict": n_pairs_swapped_enantiomers_strict,
        "pairs_both_exact_strict": n_pairs_both_exact_strict,
        "pairs_both_exact_strict_pct": pct(n_pairs_both_exact_strict, n_pairs_total),
    }


def collect_examples(rows: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    buckets: Dict[str, List[Dict[str, Any]]] = {
        "src_invalid_smiles": [],
        "svg_raw_sanitize_failed": [],
        "fixed_h_constitutional_mismatch": [],
        "tetrahedral_mismatch_strict": [],
        "ez_alkene_mismatch": [],
        "geometry_severe_overlap": [],
    }
    LIMIT = 10

    def slim(r: Dict[str, Any], cat: str) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "title": r["title"],
            "shard": r["shard"],
            "smiles": r.get("smiles"),
            "src_inchi_fh": r.get("src_inchi_fh"),
            "svg_inchi_fh_strict": r.get("svg_inchi_fh_strict"),
            "failure_category": cat,
            "detail": (
                r.get("src_invalid_reason")
                or r.get("svg_rdkit_error")
                or r.get("const_mismatch_reason")
                or {
                    "tet_strict": (r.get("stereo_strict") or {}).get("tet_status"),
                    "ez": (r.get("stereo_strict") or {}).get("ez_status"),
                    "wedges": r.get("wedge_meta"),
                    "geom": r.get("geom"),
                }
            ),
        }

    for r in rows:
        if r.get("has_smiles") and not r.get("src_rdkit_valid"):
            if len(buckets["src_invalid_smiles"]) < LIMIT:
                buckets["src_invalid_smiles"].append(slim(r, r.get("src_invalid_reason", "invalid_smiles")))
            continue
        if not r.get("has_smiles"):
            continue
        if not r.get("svg_rdkit_ok"):
            if len(buckets["svg_raw_sanitize_failed"]) < LIMIT:
                buckets["svg_raw_sanitize_failed"].append(slim(r, r.get("svg_rdkit_error", "raw_sanitize_failed")))
            continue
        if not r["fixed_h_const_match"]:
            if len(buckets["fixed_h_constitutional_mismatch"]) < LIMIT:
                buckets["fixed_h_constitutional_mismatch"].append(slim(r, r.get("const_mismatch_reason", "const_mismatch")))
        st_s = r["stereo_strict"]["tet_status"]
        if st_s not in ("achiral_ok", "exact_match"):
            if len(buckets["tetrahedral_mismatch_strict"]) < LIMIT:
                buckets["tetrahedral_mismatch_strict"].append(slim(r, st_s))
        ez = r["stereo_strict"]["ez_status"]
        if ez not in ("no_ez_ok", "exact_match", "unspecified_in_src_2d_assigned"):
            if len(buckets["ez_alkene_mismatch"]) < LIMIT:
                buckets["ez_alkene_mismatch"].append(slim(r, f"ez:{ez}"))
        if r["geom"]["overlap_lt_015"]:
            if len(buckets["geometry_severe_overlap"]) < LIMIT:
                buckets["geometry_severe_overlap"].append(slim(r, "overlap_lt_015"))
    return buckets


def main() -> int:
    default_repo_root = Path(os.environ.get("FIGSMITH_REPO_ROOT", Path(__file__).resolve().parents[2]))
    parser = argparse.ArgumentParser(description="Hardened RDKit + Fixed-H InChI audit v2 of FigSmith chemical corpus.")
    parser.add_argument("--repo-root", default=str(default_repo_root))
    parser.add_argument("--out", default=str(default_repo_root / "paper/data/chem_stereochem_audit.json"))
    parser.add_argument("--workers", type=int, default=min(28, os.cpu_count() or 8))
    parser.add_argument("--pilot", type=int, default=0)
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

    print(f"[audit-v2] Auditing {len(work_items)} records across {len(shard_paths)} shards ({args.workers} workers)...", flush=True)
    with mp.Pool(processes=args.workers) as pool:
        results = list(pool.imap_unordered(audit_record, work_items, chunksize=64))

    elapsed = round(time.time() - t0, 2)
    print(f"[audit-v2] Completed {len(results)} records in {elapsed}s.", flush=True)
    results.sort(key=lambda r: (r["shard"], r["id"]))

    v2_rows = [r for r in results if r["corpus_version"] == "v2"]
    v3_rows = [r for r in results if r["corpus_version"] == "v3"]

    by_shard: Dict[str, Any] = {}
    for sp in shard_paths:
        sname = sp.name
        by_shard[sname] = aggregate_subset([r for r in results if r["shard"] == sname])

    class_names = [
        "achiral_no_stereo", "single_chiral_center", "multi_chiral_center",
        "sugars_carbohydrates", "amino_acids_peptides", "steroids",
        "fused_ring_systems", "charged", "zwitterionic", "multicharged", "ez_alkenes",
    ]
    by_class = {c: aggregate_subset([r for r in results if c in (r.get("classes") or [])]) for c in class_names}

    # Global deduplication audit across ALL 9 shards
    ik_counter = Counter(r["src_inchikey_fh"] for r in results if r.get("src_inchikey_fh"))
    svg_hash_counter = Counter(r["svg_hash"] for r in results)
    id_counter = Counter(r["id"] for r in results)
    dup_ik_groups = sum(1 for v in ik_counter.values() if v > 1)
    dup_ik_extra = sum(v - 1 for v in ik_counter.values() if v > 1)
    dup_svg_groups = sum(1 for v in svg_hash_counter.values() if v > 1)
    dup_svg_extra = sum(v - 1 for v in svg_hash_counter.values() if v > 1)
    dup_ids = sum(v - 1 for v in id_counter.values() if v > 1)

    global_dedup = {
        "unique_ids": len(id_counter),
        "duplicate_ids": dup_ids,
        "unique_fixed_h_inchikeys": len(ik_counter),
        "duplicate_fixed_h_inchikey_groups": dup_ik_groups,
        "duplicate_fixed_h_inchikey_extra_records": dup_ik_extra,
        "unique_svg_geometry_hashes": len(svg_hash_counter),
        "duplicate_svg_hash_groups": dup_svg_groups,
        "duplicate_svg_hash_extra_records": dup_svg_extra,
    }

    # Inorganic coordination schematics summary (non-SMILES records)
    inorg_rows = [r for r in results if not r.get("has_smiles")]
    inorg_by_shard: Dict[str, Any] = {}
    for sname in sorted({r["shard"] for r in inorg_rows}):
        brows = [r for r in inorg_rows if r["shard"] == sname]
        porphs = [r for r in brows if r.get("porphyrin_11_db_ok") is not None]
        inorg_by_shard[sname] = {
            "count": len(brows),
            "typed_chemistry_inorganic_schematic": sum(1 for r in brows if r.get("is_inorganic_schematic")),
            "with_formula_and_mw": sum(1 for r in brows if r.get("reported_formula") and r.get("reported_mw")),
            "porphyrins_checked": len(porphs),
            "porphyrins_11_double_bonds_ok": sum(1 for r in porphs if r.get("porphyrin_11_db_ok") is True),
            "unknown_glyph_records": sum(1 for r in brows if r.get("unknown_glyphs", 0) > 0),
            "overlap_lt_015": sum(1 for r in brows if r.get("geom", {}).get("overlap_lt_015")),
            "clipped_viewbox": sum(1 for r in brows if r.get("geom", {}).get("clipped_viewbox")),
        }

    summary_all = aggregate_subset(results)
    summary_v2 = aggregate_subset(v2_rows)
    summary_v3 = aggregate_subset(v3_rows)

    # Hard Release Gate Check (R11 §3.4)
    ts_all = summary_all["tetrahedral_stereo_strict"]
    ez_all = summary_all["ez_double_bond_stereo"]
    gates = {
        "zero_invalid_smiles": summary_all["src_smiles_rdkit_invalid"] == 0,
        "raw_svg_sanitization_ge_99_5": summary_all["svg_raw_rdkit_sanitized_pct"] >= 99.5,
        "fixed_h_const_match_ge_99_5": summary_all["fixed_h_constitutional_match_pct_of_valid_src"] >= 99.5,
        "iupac_gr212_heteroatom_h_ge_99_5": summary_all["iupac_gr212_heteroatom_h_compliant_pct"] >= 99.5,
        "strict_cip_rs_ge_99_5": ts_all["mol_exact_match_pct_of_all_chiral_src"] >= 99.5,
        "strict_ez_ge_99_5": ez_all["exact_match_pct_of_all_ez_src"] >= 99.5,
        "reported_formula_match_100": summary_all["reported_formula_match_pct"] == 100.0,
        "reported_mw_match_100": summary_all["reported_mw_match_pct"] == 100.0,
        "zero_cross_shard_inchikey_duplicates": dup_ik_extra == 0,
        "zero_cross_shard_svg_duplicates": dup_svg_extra == 0,
        "zero_flat_steroids": summary_all["flat_steroids_count"] == 0,
    }
    gates["ALL_HARD_GATES_PASSED"] = all(gates.values())

    import rdkit
    payload = {
        "audit_metadata": {
            "audit_version": "v2_hardened_fixed_h_no_nh_rescue",
            "commit_sha": commit_short,
            "commit_sha_full": commit_full,
            "rdkit_version": rdkit.__version__,
            "pilot_per_shard": args.pilot,
            "runtime_seconds": elapsed,
            "shards_audited": [str(sp.relative_to(repo_root)) for sp in shard_paths],
        },
        "release_gate_verdict": gates,
        "global_deduplication": global_dedup,
        "summary_all_41k": summary_all,
        "summary_v2_40k": summary_v2,
        "summary_v3_1k": summary_v3,
        "by_shard": by_shard,
        "by_chemical_class": by_class,
        "inorganic_coordination_schematics": inorg_by_shard,
        "stereoisomer_families_all_41k": audit_stereoisomer_families(results),
        "stereoisomer_families_v2_40k": audit_stereoisomer_families(v2_rows),
        "representative_failures": collect_examples(results),
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"[audit-v2] Wrote {out_path}")

    print("\n=== HARDENED AUDIT V2 HEADLINE SUMMARY (ALL 41,000) ===")
    print(f"Total: {summary_all['total_records']} | SMILES: {summary_all['with_smiles']} | Inorganic schematics: {summary_all['without_smiles_inorganic_schematics']}")
    print(f"RDKit-valid SMILES:   {summary_all['src_smiles_rdkit_valid']}/{summary_all['with_smiles']} ({summary_all['src_smiles_rdkit_valid_pct']}%) | Invalid: {summary_all['src_smiles_rdkit_invalid']}")
    print(f"RAW SVG->RDKit san:   {summary_all['svg_raw_rdkit_sanitized']}/{summary_all['src_smiles_rdkit_valid']} ({summary_all['svg_raw_rdkit_sanitized_pct']}%) [ZERO [nH] rescue!]")
    print(f"Fixed-H Const Match:  {summary_all['fixed_h_constitutional_match']}/{summary_all['src_smiles_rdkit_valid']} ({summary_all['fixed_h_constitutional_match_pct_of_valid_src']}%)")
    print(f"IUPAC GR-2.1.2 H OK:  {summary_all['iupac_gr212_heteroatom_h_compliant']}/{summary_all['src_smiles_rdkit_valid']} ({summary_all['iupac_gr212_heteroatom_h_compliant_pct']}%)")
    print(f"Full Fixed-H InChI:   {summary_all['full_fixed_h_inchi_match_strict']}/{summary_all['src_smiles_rdkit_valid']} ({summary_all['full_fixed_h_inchi_match_strict_pct_of_valid_src']}%)")
    print(f"Strict CIP R/S mol:   {ts_all['mol_level_counts'].get('exact_match',0)}/{ts_all['n_chiral_mols_valid_src']} ({ts_all['mol_exact_match_pct_of_all_chiral_src']}%) | per-center={ts_all['per_center_exact_pct']}%")
    print(f"Strict E/Z alkene:    {ez_all['status_counts'].get('exact_match',0)}/{ez_all['n_ez_mols_valid_src']} ({ez_all['exact_match_pct_of_all_ez_src']}%)")
    print(f"Formula/MW match:     formula={summary_all['reported_formula_match_pct']}% | mw={summary_all['reported_mw_match_pct']}%")
    print(f"Global Dedup:         dup_InChIKey={dup_ik_extra} | dup_SVG={dup_svg_extra} | dup_ID={dup_ids} | flat_steroids={summary_all['flat_steroids_count']}")
    print(f"ALL_HARD_GATES_PASSED: {gates['ALL_HARD_GATES_PASSED']}")
    for k, v in gates.items():
        if not v:
            print(f"  FAILED GATE: {k}")
    return 0 if gates["ALL_HARD_GATES_PASSED"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
