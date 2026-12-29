#!/usr/bin/env python3
"""Deduplicated Adversarial Conformance Suite for FigSmith Reviewer #2 (FIG-001..FIG-015).

Replaces the tautological Phase-1 benchmark (which contained 1,186 verbatim duplicate JSONs,
inapplicable i.i.d. binomial Wilson CIs, and 6 untested finding codes) with a structurally
unique, adversarially hardened deterministic conformance suite:

  1. 3,000 structurally unique isolated cases (100 positive + 100 negative per rule x 15 rules):
     - Hard uniqueness assertion: 0 verbatim duplicate documents across the entire suite
       (verified via SHA-256 of canonical doc payload stripping documentId/title + CLI target).
     - Adversarial stress coverage woven directly into FIG-001..FIG-015:
       * Rotated nodes (-45 deg labels with clean OBB clearance vs colliding; rotated Shape::Line)
       * Equal-norm shear (skewXDeg=78.463, scaleY=0.2) & anisotropic 2x2 SVD cancellation
       * Translucent group-isolated overlays (<g opacity="0.5">) & TextNode opacity=0.05
       * haloPt < 1.0 (fails contrast rescue) vs haloPt >= 1.0 (rescues contrast)
       * Connectors in scaled groups (world-space stroke parity: 0.1pt in 5x -> HAIRLINE; 1.0pt in 0.2x -> pass)
       * DataBoundPlotNode (PLOS 8.5pt ticks, missing glyphs, OBSCURED, stale/missing sourceFile)
       * ParametricProteinNode (bounds, CHIRALITY_INVERTED flipX vs preserved flipX+flipY)
       * Linked SVGs with <g transform="scale(0.15)"> and CSS fallback lists ("Arial, sans-serif")
       * plos-pace full width range (66.8..190.5 mm) & valid plos-pace TIFFs
       * Matplotlib/ColorBrewer R/G, extraStrokes, and translucent fill CVD compositing (Machado 2009)
       * FIG-013 inverted Western blots (255 - I), sparse blue DAPI, cropRect.w=0.999998 zoom spoof,
         and 30 genuinely independent multi-lane Western blots (0% false-positive blocking!)
     - Coverage of ALL previously omitted codes:
       * FIG-003 LINE_DPI, FIG-010 CREDITS_PRESENT (info), FIG-013 SCOPE_CROSS_PANEL_ONLY (info),
         FIG-014 SIZE, FIG-014 STEPPED_DOWN, FIG-015 CHIRALITY_INVERTED
  2. 40 structurally unique multi-defect composite scenes (20 multi-defect positives carrying 3-5
     simultaneous orthogonal defects + 20 rich clean composite negatives).
  3. 10 schema defense-in-depth cases verifying that invalid DataBoundPlotNode bounds
     (xRange[0] >= xRange[1] / yRange[0] >= yRange[1]) are rejected at schema load (INVALID_INPUT)
     before entering the auditor (explaining why FIG-005 INVALID_BOUNDS is defense-in-depth).

Strict verification invariants on every audited case:
  - Target rule check.status == "complete" (never not_applicable or incomplete)
  - Document report.status != "incomplete"
  - Positives: exact target rule, expected finding code, and exact mutated nodeIds matched
  - Negatives: ZERO errors and ZERO warnings across ALL rules (no off-target regressions)
  - No invalid i.i.d. binomial Wilson CIs on deterministic conformance code branches!

Outputs:
  paper/data/controlled_3000.json (or --out)
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import io
import json
import math
import os
import random
import shutil
import statistics
import subprocess
import tempfile
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

SEED = 20261229
REPO_ROOT = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# Color math matching crates/figsmith-core/src/color.rs:
# Machado, Oliveira & Fernandes (2009) CVD matrices (protan/deutan) +
# CIELAB perceptual red/green + CIEDE2000 + WCAG 2.1 contrast.
# ---------------------------------------------------------------------------
PROTAN_MACHADO_2009 = (
    (0.152286, 1.052583, -0.204868),
    (0.114503, 0.786281, 0.099216),
    (-0.003882, -0.048116, 1.051998),
)
DEUTAN_MACHADO_2009 = (
    (0.367322, 0.860646, -0.227968),
    (0.280085, 0.672501, 0.047413),
    (-0.011820, 0.042940, 0.968881),
)
TRITAN_POS_BRETTEL_1997 = (
    (1.01354, 0.14268, -0.15622),
    (-0.01181, 0.87561, 0.13619),
    (0.07707, 0.81208, 0.11085),
)
TRITAN_NEG_BRETTEL_1997 = (
    (0.93337, 0.19999, -0.13336),
    (0.05809, 0.82565, 0.11626),
    (-0.37923, 1.13825, 0.24098),
)
TRITAN_PLANE = (0.34478, -0.24645, -0.09833)


def hex_to_rgb8(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def rgb8_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear(h: str) -> tuple[float, float, float]:
    r, g, b = hex_to_rgb8(h)
    return srgb_to_linear(r / 255.0), srgb_to_linear(g / 255.0), srgb_to_linear(b / 255.0)


def rel_luminance(h: str) -> float:
    r, g, b = hex_to_linear(h)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def wcag_contrast(a: str, b: str) -> float:
    la, lb = rel_luminance(a), rel_luminance(b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return (hi + 0.05) / (lo + 0.05)


def linear_to_lab(lin: tuple[float, float, float]) -> tuple[float, float, float]:
    x = 0.4124564 * lin[0] + 0.3575761 * lin[1] + 0.1804375 * lin[2]
    y = 0.2126729 * lin[0] + 0.7151522 * lin[1] + 0.0721750 * lin[2]
    z = 0.0193339 * lin[0] + 0.1191920 * lin[1] + 0.9503041 * lin[2]
    d = 6.0 / 29.0

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > d**3 else t / (3.0 * d * d) + 4.0 / 29.0

    fx, fy, fz = f(x / 0.95047), f(y / 1.0), f(z / 1.08883)
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


def is_red_perceptual(h: str) -> bool:
    l, a, b = linear_to_lab(hex_to_linear(h))
    c = math.hypot(a, b)
    hue = math.degrees(math.atan2(b, a)) % 360.0
    return c >= 60.0 and 16.0 <= hue <= 46.0 and 20.0 <= l <= 68.0


def is_green_perceptual(h: str) -> bool:
    l, a, b = linear_to_lab(hex_to_linear(h))
    c = math.hypot(a, b)
    hue = math.degrees(math.atan2(b, a)) % 360.0
    return c >= 45.0 and 120.0 <= hue <= 153.0 and 25.0 <= l <= 92.0


def sim_linear(
    lin: tuple[float, float, float], mat: tuple[tuple[float, ...], ...]
) -> tuple[float, float, float]:
    out = [
        mat[0][0] * lin[0] + mat[0][1] * lin[1] + mat[0][2] * lin[2],
        mat[1][0] * lin[0] + mat[1][1] * lin[1] + mat[1][2] * lin[2],
        mat[2][0] * lin[0] + mat[2][1] * lin[1] + mat[2][2] * lin[2],
    ]
    return tuple(max(0.0, min(1.0, v)) for v in out)  # type: ignore[return-value]


def ciede2000(lab1: tuple[float, float, float], lab2: tuple[float, float, float]) -> float:
    l1, a1, b1 = lab1
    l2, a2, b2 = lab2
    c1 = math.hypot(a1, b1)
    c2 = math.hypot(a2, b2)
    cbar = 0.5 * (c1 + c2)
    c7 = cbar**7
    g = 0.5 * (1.0 - math.sqrt(c7 / (c7 + 25.0**7)))
    a1p = (1.0 + g) * a1
    a2p = (1.0 + g) * a2
    c1p = math.hypot(a1p, b1)
    c2p = math.hypot(a2p, b2)

    def hp(b: float, a: float) -> float:
        if a == 0.0 and b == 0.0:
            return 0.0
        h = math.degrees(math.atan2(b, a))
        return h + 360.0 if h < 0.0 else h

    h1p, h2p = hp(b1, a1p), hp(b2, a2p)
    dlp = l2 - l1
    dcp = c2p - c1p
    if c1p * c2p == 0.0:
        dhp = 0.0
    else:
        diff = h2p - h1p
        if abs(diff) <= 180.0:
            dhp = diff
        elif diff > 180.0:
            dhp = diff - 360.0
        else:
            dhp = diff + 360.0
    dhp_big = 2.0 * math.sqrt(c1p * c2p) * math.sin(math.radians(dhp / 2.0))
    lbarp = 0.5 * (l1 + l2)
    cbarp = 0.5 * (c1p + c2p)
    if c1p * c2p == 0.0:
        hbarp = h1p + h2p
    elif abs(h1p - h2p) <= 180.0:
        hbarp = 0.5 * (h1p + h2p)
    elif h1p + h2p < 360.0:
        hbarp = 0.5 * (h1p + h2p + 360.0)
    else:
        hbarp = 0.5 * (h1p + h2p - 360.0)
    t = (
        1.0
        - 0.17 * math.cos(math.radians(hbarp - 30.0))
        + 0.24 * math.cos(math.radians(2.0 * hbarp))
        + 0.32 * math.cos(math.radians(3.0 * hbarp + 6.0))
        - 0.20 * math.cos(math.radians(4.0 * hbarp - 63.0))
    )
    dtheta = 30.0 * math.exp(-(((hbarp - 275.0) / 25.0) ** 2))
    cbarp7 = cbarp**7
    rc = 2.0 * math.sqrt(cbarp7 / (cbarp7 + 25.0**7))
    sl = 1.0 + (0.015 * (lbarp - 50.0) ** 2) / math.sqrt(20.0 + (lbarp - 50.0) ** 2)
    sc = 1.0 + 0.045 * cbarp
    sh = 1.0 + 0.015 * cbarp * t
    rt = -math.sin(math.radians(2.0 * dtheta)) * rc
    return math.sqrt(
        (dlp / sl) ** 2
        + (dcp / sc) ** 2
        + (dhp_big / sh) ** 2
        + rt * (dcp / sc) * (dhp_big / sh)
    )


def sim_tritan(lin: tuple[float, float, float]) -> tuple[float, float, float]:
    dot = TRITAN_PLANE[0] * lin[0] + TRITAN_PLANE[1] * lin[1] + TRITAN_PLANE[2] * lin[2]
    mat = TRITAN_POS_BRETTEL_1997 if dot >= 0.0 else TRITAN_NEG_BRETTEL_1997
    return sim_linear(lin, mat)


def min_cvd_delta_e(a: str, b: str, include_tritan: bool = False) -> float:
    la, lb = hex_to_linear(a), hex_to_linear(b)
    dp = ciede2000(
        linear_to_lab(sim_linear(la, PROTAN_MACHADO_2009)),
        linear_to_lab(sim_linear(lb, PROTAN_MACHADO_2009)),
    )
    dd = ciede2000(
        linear_to_lab(sim_linear(la, DEUTAN_MACHADO_2009)),
        linear_to_lab(sim_linear(lb, DEUTAN_MACHADO_2009)),
    )
    if include_tritan:
        dt = ciede2000(linear_to_lab(sim_tritan(la)), linear_to_lab(sim_tritan(lb)))
        return min(dp, dd, dt)
    return min(dp, dd)


# ---------------------------------------------------------------------------
# Path & binary resolution (ZERO hardcoded HPC paths)
# ---------------------------------------------------------------------------
def resolve_figsmith_bin(explicit: str | None) -> Path:
    cands: list[Path] = []
    if explicit:
        cands.append(Path(explicit))
    env_bin = os.environ.get("FIGSMITH_BIN")
    if env_bin:
        cands.append(Path(env_bin))
    cands.extend(
        [
            REPO_ROOT / "target" / "release" / "figsmith",
            REPO_ROOT / "target" / "debug" / "figsmith",
        ]
    )
    which_bin = shutil.which("figsmith")
    if which_bin:
        cands.append(Path(which_bin))
    for c in cands:
        if c.exists() and os.access(c, os.X_OK):
            return c.resolve()
    raise FileNotFoundError(
        "Could not locate executable `figsmith` binary. Pass --binary or set FIGSMITH_BIN."
    )


def default_work_root() -> Path:
    env_dir = os.environ.get("PAPER_DATA_DIR")
    if env_dir:
        return Path(env_dir) / "controlled_3000"
    return Path(tempfile.gettempdir()) / "figsmith_controlled_3000"


def git_provenance() -> dict[str, Any]:
    def _git(args: list[str]) -> str | None:
        try:
            return subprocess.check_output(
                ["git", "-C", str(REPO_ROOT), *args],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
        except Exception:
            return None

    return {
        "commit": _git(["rev-parse", "HEAD"]),
        "branch": _git(["rev-parse", "--abbrev-ref", "HEAD"]),
        "dirty": bool(_git(["status", "--porcelain"])),
    }


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Base canonical FigSmithDocV1 builders
# ---------------------------------------------------------------------------
PRESET_SPECS = {
    "nature-2col": (183.0, 140.0),
    "plos-pace": (132.1, 140.0),
    "poster-48x36": (1219.2, 914.4),
    "cell-graphical-abstract": (101.6, 101.6),
}

OKABE_THEME = {
    "paletteId": "okabe-ito",
    "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"],
    "stroke": "#111827",
}

COMPACT_HELIX_PDB = "\n".join(
    [
        "ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00 90.00           N",
        "ATOM      2  CA  ALA A   1       1.458   0.000   0.000  1.00 90.00           C",
        "ATOM      3  C   ALA A   1       2.009   1.420   0.000  1.00 90.00           C",
        "ATOM      4  O   ALA A   1       1.251   2.390   0.000  1.00 90.00           O",
        "ATOM      5  N   ALA A   2       3.330   1.520   0.000  1.00 90.00           N",
        "ATOM      6  CA  ALA A   2       4.010   2.810   0.000  1.00 90.00           C",
        "ATOM      7  C   ALA A   2       5.510   2.600   0.200  1.00 90.00           C",
        "ATOM      8  O   ALA A   2       6.020   1.500   0.400  1.00 90.00           O",
        "ATOM      9  N   ALA A   3       6.200   3.740   0.150  1.00 90.00           N",
        "ATOM     10  CA  ALA A   3       7.650   3.750   0.350  1.00 90.00           C",
        "ATOM     11  C   ALA A   3       8.200   5.150   0.500  1.00 90.00           C",
        "ATOM     12  O   ALA A   3       7.500   6.150   0.400  1.00 90.00           O",
        "ATOM     13  N   ALA A   4       9.520   5.200   0.750  1.00 90.00           N",
        "ATOM     14  CA  ALA A   4      10.220   6.480   0.920  1.00 90.00           C",
        "ATOM     15  C   ALA A   4      11.710   6.250   1.100  1.00 90.00           C",
        "ATOM     16  O   ALA A   4      12.220   5.140   1.200  1.00 90.00           O",
        "END",
    ]
)


def r3(x: float) -> float:
    return round(float(x), 3)


def make_doc(
    doc_id: str,
    preset: str = "nature-2col",
    width_mm: float | None = None,
    height_mm: float | None = None,
    background_hex: str = "#FFFFFF",
) -> dict[str, Any]:
    dw, dh = PRESET_SPECS[preset]
    return {
        "schemaVersion": "figsmith-v1.0.0",
        "documentId": doc_id,
        "title": doc_id,
        "journalPreset": preset,
        "artboard": {
            "unit": "mm",
            "widthMm": r3(dw if width_mm is None else width_mm),
            "heightMm": r3(dh if height_mm is None else height_mm),
            "bleedMm": 0.0,
            "backgroundHex": background_hex,
        },
        "theme": OKABE_THEME,
        "layers": [
            {"id": "main", "name": "Main", "visible": True, "locked": False, "roots": []}
        ],
        "nodes": {},
        "attribution": {},
        "provenance": {},
        "captionPanelRefs": None,
    }


def make_text(
    nid: str,
    text: str,
    origin: list[float],
    font_pt: float = 8.0,
    ink: str = "#111827",
    scale: float = 1.0,
    rotation_deg: float = 0.0,
    opacity: float = 1.0,
    font_family: str | None = None,
    halo_hex: str | None = None,
    halo_pt: float | None = None,
    scale_x: float | None = None,
    scale_y: float | None = None,
    skew_x_deg: float | None = None,
    skew_y_deg: float | None = None,
) -> dict[str, Any]:
    node: dict[str, Any] = {
        "type": "text",
        "id": nid,
        "name": nid,
        "visible": True,
        "locked": False,
        "opacity": round(opacity, 6),
        "creditIds": [],
        "originMm": [r3(origin[0]), r3(origin[1])],
        "rotationDeg": r3(rotation_deg),
        "scale": round(scale, 6),
        "runs": [
            {"text": text, "bold": False, "italic": False, "baseline": "normal", "ink": ink}
        ],
        "fontPt": r3(font_pt),
        "align": "left",
    }
    if font_family is not None:
        node["fontFamily"] = font_family
    if halo_hex is not None:
        node["haloHex"] = halo_hex
    if halo_pt is not None:
        node["haloPt"] = r3(halo_pt)
    if scale_x is not None:
        node["scaleX"] = round(scale_x, 6)
    if scale_y is not None:
        node["scaleY"] = round(scale_y, 6)
    if skew_x_deg is not None:
        node["skewXDeg"] = r3(skew_x_deg)
    if skew_y_deg is not None:
        node["skewYDeg"] = r3(skew_y_deg)
    return node


def make_shape(
    nid: str,
    origin: list[float],
    w: float,
    h: float,
    fill: str | None = "#0072B2",
    stroke: str | None = "#111827",
    stroke_pt: float = 1.0,
    opacity: float = 1.0,
    scale: float = 1.0,
    rotation_deg: float = 0.0,
    kind: str = "rect",
    scale_x: float | None = None,
    scale_y: float | None = None,
    skew_x_deg: float | None = None,
    extra_strokes: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    node: dict[str, Any] = {
        "type": "shape",
        "id": nid,
        "name": nid,
        "visible": True,
        "locked": False,
        "opacity": round(opacity, 6),
        "creditIds": [],
        "originMm": [r3(origin[0]), r3(origin[1])],
        "rotationDeg": r3(rotation_deg),
        "scale": round(scale, 6),
        "kind": kind,
        "widthMm": r3(w),
        "heightMm": r3(h),
        "radiusMm": 0.0,
        "fill": fill,
        "stroke": stroke,
        "strokePt": r3(stroke_pt),
    }
    if scale_x is not None:
        node["scaleX"] = round(scale_x, 6)
    if scale_y is not None:
        node["scaleY"] = round(scale_y, 6)
    if skew_x_deg is not None:
        node["skewXDeg"] = r3(skew_x_deg)
    if extra_strokes is not None:
        node["extraStrokes"] = extra_strokes
    return node


def make_group(
    gid: str,
    children: list[str],
    origin: list[float] | None = None,
    scale: float = 1.0,
    opacity: float = 1.0,
    panel: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "type": "group",
        "id": gid,
        "name": gid,
        "visible": True,
        "locked": False,
        "opacity": round(opacity, 6),
        "creditIds": [],
        "originMm": [0.0, 0.0] if origin is None else [r3(origin[0]), r3(origin[1])],
        "rotationDeg": 0.0,
        "scale": round(scale, 6),
        "children": children,
        "panel": panel,
    }


def make_panel_group(
    gid: str,
    letter: str,
    frame: dict[str, float],
    children: list[str],
    label_pt: float = 8.0,
    origin: list[float] | None = None,
) -> dict[str, Any]:
    return make_group(
        gid=gid,
        children=children,
        origin=origin,
        panel={
            "frame": {
                "x": r3(frame["x"]),
                "y": r3(frame["y"]),
                "w": r3(frame["w"]),
                "h": r3(frame["h"]),
            },
            "letter": letter,
            "labelPt": r3(label_pt),
            "offsetMm": [0.0, 0.0],
        },
    )


def make_connector(
    cid: str,
    from_node: str,
    from_port: str,
    to_node: str,
    to_port: str,
    stroke_pt: float = 1.0,
    stroke: str = "#111827",
) -> dict[str, Any]:
    return {
        "type": "connector",
        "id": cid,
        "name": cid,
        "visible": True,
        "locked": False,
        "opacity": 1.0,
        "creditIds": [],
        "from": {"nodeId": from_node, "port": from_port},
        "to": {"nodeId": to_node, "port": to_port},
        "kind": "activation",
        "route": "straight",
        "stroke": stroke,
        "strokePt": r3(stroke_pt),
    }


def make_data_plot(
    nid: str,
    origin: list[float],
    w_mm: float = 70.0,
    h_mm: float = 50.0,
    font_size_pt: float = 8.0,
    title: str = "Plot",
    x_label: str = "Dose",
    y_label: str = "Response",
    x_range: list[float] | None = None,
    y_range: list[float] | None = None,
    source_file: str | None = None,
    source_sha256: str | None = None,
    color: str = "#0072B2",
) -> dict[str, Any]:
    node: dict[str, Any] = {
        "type": "data_plot",
        "id": nid,
        "name": nid,
        "visible": True,
        "locked": False,
        "opacity": 1.0,
        "creditIds": [],
        "originMm": [r3(origin[0]), r3(origin[1])],
        "rotationDeg": 0.0,
        "scale": 1.0,
        "widthMm": r3(w_mm),
        "heightMm": r3(h_mm),
        "plotKind": "scatter",
        "title": title,
        "xLabel": x_label,
        "yLabel": y_label,
        "showLegend": False,
        "fontSizePt": r3(font_size_pt),
        "series": [
            {
                "id": "s1",
                "label": "Series A",
                "color": color,
                "points": [{"x": 1.0, "y": 2.0}, {"x": 2.0, "y": 4.5}, {"x": 3.0, "y": 6.8}],
            }
        ],
    }
    if x_range is not None:
        node["xRange"] = [r3(x_range[0]), r3(x_range[1])]
    if y_range is not None:
        node["yRange"] = [r3(y_range[0]), r3(y_range[1])]
    if source_file is not None:
        node["sourceFile"] = source_file
    if source_sha256 is not None:
        node["sourceSha256"] = source_sha256
    return node


def make_protein_node(
    nid: str,
    origin: list[float],
    w_mm: float = 45.0,
    h_mm: float = 45.0,
    flip_x: bool = False,
    flip_y: bool = False,
    style: str = "backbone_tube",
) -> dict[str, Any]:
    node: dict[str, Any] = {
        "type": "parametric_protein",
        "id": nid,
        "name": nid,
        "visible": True,
        "locked": False,
        "opacity": 1.0,
        "creditIds": [],
        "originMm": [r3(origin[0]), r3(origin[1])],
        "rotationDeg": 0.0,
        "scale": 1.0,
        "widthMm": r3(w_mm),
        "heightMm": r3(h_mm),
        "pdbOrCif": COMPACT_HELIX_PDB,
        "format": "pdb",
        "renderStyle": style,
        "colorMode": "secondary_structure",
    }
    if flip_x:
        node["flipX"] = True
    if flip_y:
        node["flipY"] = True
    return node


def make_icon_and_credit(
    nid: str,
    icon_id: str,
    spdx: str = "CC0-1.0",
    zero_elig: bool = True,
    notice: str | None = None,
    mod_hist: list[str] | None = None,
    attach_credit_id: bool = True,
    origin: list[float] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    dummy_hash = hashlib.sha256(icon_id.encode("utf-8")).hexdigest()
    if notice is None:
        if spdx == "CC-BY-4.0":
            notice = f"Asset {icon_id} by Author (CC-BY-4.0, https://creativecommons.org/licenses/by/4.0/)"
        elif spdx == "CC-BY-3.0":
            notice = f"Asset {icon_id} by Author (CC-BY-3.0, https://creativecommons.org/licenses/by/3.0/)"
        else:
            notice = f"Asset {icon_id} by Author ({spdx})"
    credit = {
        "id": icon_id,
        "title": f"Icon {icon_id}",
        "source": "figsmith_bench",
        "source_url": "https://example.org/icon",
        "author": "Benchmark Author",
        "spdx": spdx,
        "zero_attribution_eligible": zero_elig,
        "normalization_tier": "PreserveVerbatimSanitized",
        "sha256_raw": dummy_hash,
        "sha256_norm": dummy_hash,
        "sha256_verbatim": dummy_hash,
        "modifications_history": ["Original vector asset"] if mod_hist is None else mod_hist,
        "tags": ["cell"],
        "viewBox": [64.0, 64.0],
        "ports": [
            {"name": "north", "x": 32.0, "y": 4.0},
            {"name": "east", "x": 60.0, "y": 32.0},
            {"name": "south", "x": 32.0, "y": 60.0},
            {"name": "west", "x": 4.0, "y": 32.0},
        ],
        "notice": notice,
    }
    icon = {
        "type": "icon",
        "id": nid,
        "name": nid,
        "visible": True,
        "locked": False,
        "opacity": 1.0,
        "creditIds": [icon_id] if attach_credit_id else [],
        "originMm": [20.0, 20.0] if origin is None else [r3(origin[0]), r3(origin[1])],
        "rotationDeg": 0.0,
        "scale": 1.0,
        "iconId": icon_id,
        "widthMm": 16.0,
        "style": "studio",
        "overrides": {},
    }
    return icon, credit


def make_linked_panel(
    pid: str,
    origin: list[float],
    w_mm: float,
    h_mm: float,
    rel_source_file: str,
    source_sha: str,
    media_sha: str,
    media_bytes: int,
    native_px: list[int] | None,
    mime: str = "image/png",
    render_format: str = "png",
    modality: str = "other",
    preset: str = "nature-2col",
    app: str = "local",
    selector_kind: str = "image",
    um_per_px: float | None = None,
    embedded_bar_verified: bool = False,
    audit_list: list[dict[str, str]] | None = None,
    crop_rect: dict[str, float] | None = None,
    zoom_source: dict[str, Any] | None = None,
    render_w_mm: float | None = None,
    render_h_mm: float | None = None,
    selector_key: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    node: dict[str, Any] = {
        "type": "linked_panel",
        "id": pid,
        "name": pid,
        "visible": True,
        "locked": False,
        "opacity": 1.0,
        "creditIds": [],
        "originMm": [r3(origin[0]), r3(origin[1])],
        "rotationDeg": 0.0,
        "scale": 1.0,
        "sourceId": pid,
        "widthMm": r3(w_mm),
        "heightMm": r3(h_mm),
    }
    if crop_rect is not None:
        node["cropRect"] = crop_rect
    if zoom_source is not None:
        node["zoomSource"] = zoom_source

    prov = {
        "selector": {
            "app": app,
            "file": rel_source_file,
            "kind": selector_kind,
            "key": pid if selector_key is None else selector_key,
        },
        "render": {
            "preset": preset,
            "widthMm": r3(w_mm if render_w_mm is None else render_w_mm),
            "heightMm": r3(h_mm if render_h_mm is None else render_h_mm),
            "dpi": 300,
            "format": render_format,
        },
        "history": [
            {
                "sourceSha256": source_sha,
                "rawInputSha256s": [],
                "reproScriptSha256": None,
                "appVersion": "1.0.0",
                "modality": modality,
                "audit": audit_list,
                "media": {
                    "mime": mime,
                    "sha256": media_sha,
                    "bytes": media_bytes,
                    "nativePx": native_px,
                    "umPerPx": um_per_px,
                    "embeddedBarVerified": embedded_bar_verified,
                },
            }
        ],
    }
    return node, prov


def make_scale_bar(
    sid: str,
    panel_id: str,
    length_um: float,
    inset_mm: list[float] | None = None,
    font_pt: float = 7.0,
    stroke_pt: float = 1.0,
) -> dict[str, Any]:
    return {
        "type": "scale_bar",
        "id": sid,
        "name": sid,
        "visible": True,
        "locked": False,
        "opacity": 1.0,
        "creditIds": [],
        "panelId": panel_id,
        "lengthUm": round(length_um, 6),
        "unit": "\u00b5m",
        "corner": "br",
        "insetMm": [2.0, 2.0] if inset_mm is None else [r3(inset_mm[0]), r3(inset_mm[1])],
        "ink": "#FFFFFF",
        "strokePt": r3(stroke_pt),
        "fontPt": r3(font_pt),
    }


# ---------------------------------------------------------------------------
# Synthetic structured raster & SVG media assets
# ---------------------------------------------------------------------------
def synth_textured_png(
    seed_val: int, w: int = 360, h: int = 360, transform: str | None = None
) -> bytes:
    rng = random.Random(seed_val)
    img = Image.new("RGB", (w, h), (18, 22, 30))
    draw = ImageDraw.Draw(img)
    for _ in range(36):
        cx = rng.randint(6, w - 7)
        cy = rng.randint(6, h - 7)
        rx = rng.randint(4, max(6, w // 6))
        ry = rng.randint(4, max(6, h // 6))
        col = (rng.randint(60, 245), rng.randint(60, 245), rng.randint(60, 245))
        draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col)
    for _ in range(18):
        x0, y0 = rng.randint(0, w - 1), rng.randint(0, h - 1)
        x1, y1 = rng.randint(0, w - 1), rng.randint(0, h - 1)
        col = (rng.randint(80, 250), rng.randint(80, 250), rng.randint(80, 250))
        draw.line([x0, y0, x1, y1], fill=col, width=max(1, w // 64))

    if transform == "rot90":
        img = img.transpose(Image.Transpose.ROTATE_90)
    elif transform == "rot180":
        img = img.transpose(Image.Transpose.ROTATE_180)
    elif transform == "rot270":
        img = img.transpose(Image.Transpose.ROTATE_270)
    elif transform == "fliph":
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    elif transform == "flipv":
        img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    elif transform == "rot90_jitter":
        img = img.transpose(Image.Transpose.ROTATE_90)
        arr = np.clip(np.asarray(img, dtype=np.int16) + 6, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def synth_western_blot_png(seed_val: int, w: int = 360, h: int = 360, invert: bool = False) -> bytes:
    """Realistic multi-lane grayscale Western blot (dark bands on light gel)."""
    r = np.random.default_rng(seed_val)
    arr = np.full((h, w, 3), 236, dtype=np.uint8)
    arr = np.clip(arr.astype(np.int16) + r.integers(-5, 6, size=arr.shape), 0, 255).astype(np.uint8)
    im = Image.fromarray(arr)
    dr = ImageDraw.Draw(im)
    n_lanes = 6
    lane_w = 34
    for lane in range(n_lanes):
        lx = 26 + lane * 54
        n_bands = int(r.integers(2, 6))
        for _ in range(n_bands):
            by = int(r.integers(28, h - 42))
            bh = int(r.integers(10, 24))
            val = int(r.integers(14, 98))
            dr.rounded_rectangle([lx, by, lx + lane_w, by + bh], radius=4, fill=(val, val, val))
    if invert:
        im = Image.fromarray(255 - np.asarray(im))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def synth_sparse_blue_dapi_png(seed_val: int, w: int = 360, h: int = 360, rot90: bool = False) -> bytes:
    """Sparse blue-channel DAPI nuclei on black background (low luminance variance, high B-channel signal)."""
    r = np.random.default_rng(seed_val)
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    im = Image.fromarray(arr)
    dr = ImageDraw.Draw(im)
    for _ in range(20):
        cx = int(r.integers(26, w - 26))
        cy = int(r.integers(26, h - 26))
        rad = int(r.integers(8, 16))
        bval = int(r.integers(175, 255))
        dr.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(0, 0, bval))
    if rot90:
        im = im.transpose(Image.Transpose.ROTATE_90)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def synth_noisy_rgb_png(seed_val: int, w: int, h: int) -> bytes:
    r = np.random.default_rng(seed_val)
    arr = r.integers(0, 256, size=(h, w, 3), dtype=np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()


def synth_clean_svg(w_mm: float = 60.0, h_mm: float = 40.0) -> bytes:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_mm}mm" height="{h_mm}mm" '
        f'viewBox="0 0 {w_mm} {h_mm}">'
        f'<rect x="1" y="1" width="{w_mm-2}" height="{h_mm-2}" fill="#FFFFFF" stroke="#111827" stroke-width="0.35"/>'
        f'<circle cx="{w_mm/2}" cy="{h_mm/2}" r="6" fill="#0072B2"/>'
        f"</svg>"
    )
    return svg.encode("utf-8")


def synth_text_svg(
    text: str,
    font_family: str,
    font_size_user: float,
    g_scale: float = 1.0,
    w_mm: float = 60.0,
    h_mm: float = 40.0,
) -> bytes:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_mm}mm" height="{h_mm}mm" '
        f'viewBox="0 0 {w_mm} {h_mm}">'
        f'<rect x="0.5" y="0.5" width="{w_mm-1}" height="{h_mm-1}" fill="#FFFFFF" stroke="#111827" stroke-width="0.35"/>'
        f'<g transform="scale({g_scale:.4f})">'
        f'<text x="10" y="20" font-family="{font_family}" font-size="{font_size_user:.3f}" fill="#111827">{text}</text>'
        f"</g></svg>"
    )
    return svg.encode("utf-8")


class AssetPool:
    def __init__(self, work_root: Path):
        self.work_root = work_root
        self.cache_dir = work_root / ".figsmith-cache"
        self.src_dir = work_root / "sources"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.src_dir.mkdir(parents=True, exist_ok=True)

    def put_asset(
        self, rel_name: str, data: bytes, put_cache: bool = True, put_source: bool = True
    ) -> tuple[str, int, str]:
        sha = hashlib.sha256(data).hexdigest()
        if put_cache:
            cpath = self.cache_dir / sha
            if not cpath.exists():
                cpath.write_bytes(data)
        rel_file = f"sources/{rel_name}"
        if put_source:
            spath = self.work_root / rel_file
            spath.parent.mkdir(parents=True, exist_ok=True)
            if not spath.exists():
                spath.write_bytes(data)
        return sha, len(data), rel_file


def generate_cvd_color_pairs(
    rng: random.Random,
) -> tuple[list[tuple[str, str, float]], list[tuple[str, str, float]]]:
    """Deterministically find near-threshold failing (ΔE in [8.5, 11.7]) and passing (ΔE in [12.5, 17.5])
    non-R/G pairs under Machado (2009) protan/deutan."""
    fail_near: list[tuple[str, str, float]] = []
    pass_near: list[tuple[str, str, float]] = []
    seen_f: set[tuple[str, str]] = set()
    seen_p: set[tuple[str, str]] = set()
    anchors = [
        "#0072B2", "#E69F00", "#56B4E9", "#CC79A7",
        "#D55E00", "#8B5CF6", "#0D9488", "#6366F1", "#1D4ED8", "#B45309",
    ]
    for _ in range(30000):
        if len(fail_near) >= 120 and len(pass_near) >= 120:
            break
        base = rng.choice(anchors)
        br, bg, bb = hex_to_rgb8(base)
        other = rgb8_to_hex(
            br + rng.randint(-60, 60),
            bg + rng.randint(-60, 60),
            bb + rng.randint(-60, 60),
        )
        if other == base or (base, other) in seen_f or (base, other) in seen_p:
            continue
        if (is_red_perceptual(base) and is_green_perceptual(other)) or (
            is_green_perceptual(base) and is_red_perceptual(other)
        ):
            continue
        de_pd = min_cvd_delta_e(base, other, include_tritan=False)
        de_all = min_cvd_delta_e(base, other, include_tritan=True)
        if 8.5 <= de_pd <= 11.7 and len(fail_near) < 120:
            seen_f.add((base, other))
            fail_near.append((base, other, round(de_pd, 3)))
        elif 13.0 <= de_all <= 20.0 and len(pass_near) < 120:
            seen_p.add((base, other))
            pass_near.append((base, other, round(de_all, 3)))
    return fail_near, pass_near


def generate_contrast_inks() -> (
    tuple[list[tuple[str, float]], list[tuple[str, float]], list[tuple[str, float]]]
):
    err_list: list[tuple[str, float]] = []
    warn_list: list[tuple[str, float]] = []
    pass_list: list[tuple[str, float]] = []
    for v in range(0, 250):
        h = rgb8_to_hex(v, v, v)
        cr = wcag_contrast(h, "#FFFFFF")
        if 1.25 <= cr <= 2.95:
            err_list.append((h, round(cr, 3)))
        elif 3.05 <= cr <= 4.45:
            warn_list.append((h, round(cr, 3)))
        elif 4.58 <= cr <= 20.0:
            pass_list.append((h, round(cr, 3)))
    return err_list, warn_list, pass_list


def structural_fingerprint(
    doc: dict[str, Any], cli_format: str, cli_dpi: int | None, subdir_tag: str
) -> str:
    clone = dict(doc)
    clone.pop("documentId", None)
    clone.pop("title", None)
    payload = json.dumps(
        {"doc": clone, "fmt": cli_format, "dpi": cli_dpi, "dir": subdir_tag},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Case builder: 3,000 unique isolated + 40 multi-defect composites + 10 schema defense
# ---------------------------------------------------------------------------
def build_all_cases(
    work_root: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    rng = random.Random(SEED)
    pool = AssetPool(work_root)

    base_png_1000 = synth_textured_png(1001, 1000, 1000)
    sha_1000, bytes_1000, rel_1000 = pool.put_asset("base_1000.png", base_png_1000)

    base_png_600 = synth_textured_png(1002, 600, 600)
    sha_600, bytes_600, rel_600 = pool.put_asset("base_600.png", base_png_600)

    base_svg = synth_clean_svg(60.0, 40.0)
    sha_svg, bytes_svg, rel_svg = pool.put_asset("plot_clean.svg", base_svg)

    # Pre-generate noisy assets for FIG-014 STEPPED_DOWN (600 DPI -> step-down) and SIZE (>10MB on PDF)
    noisy_step_raw = synth_noisy_rgb_png(9101, 1200, 1600)
    sha_step, bytes_step, rel_step = pool.put_asset("noisy_step.png", noisy_step_raw)

    noisy_big_raw = synth_noisy_rgb_png(9102, 2200, 2600)
    sha_big, bytes_big, rel_big = pool.put_asset("noisy_big.png", noisy_big_raw)

    isolated_cases: list[dict[str, Any]] = []
    composite_cases: list[dict[str, Any]] = []
    schema_defense_cases: list[dict[str, Any]] = []
    seen_fps: dict[str, str] = {}

    def register_doc(
        target_list: list[dict[str, Any]],
        cid: str,
        rule: str,
        expected_positive: bool,
        is_boundary: bool,
        subcase: str,
        adversarial_family: str | None,
        doc: dict[str, Any],
        expected_codes: list[str],
        expected_node_ids: list[str],
        cli_format: str = "pdf",
        cli_dpi: int | None = None,
        case_subdir: Path | None = None,
        expected_info_codes: list[tuple[str, str]] | None = None,
        expected_multi_rules: list[tuple[str, str]] | None = None,
    ) -> None:
        doc["documentId"] = cid
        doc["title"] = cid
        target_dir = case_subdir if case_subdir is not None else work_root
        subdir_tag = target_dir.name
        fp = structural_fingerprint(doc, cli_format, cli_dpi, subdir_tag)
        if fp in seen_fps:
            raise AssertionError(
                f"DUPLICATE STRUCTURAL TEST CASE DETECTED: {cid} duplicates {seen_fps[fp]} (subcase={subcase})"
            )
        seen_fps[fp] = cid
        doc_path = target_dir / f"{cid}.figsmith"
        doc_path.write_text(json.dumps(doc), encoding="utf-8")
        target_list.append(
            {
                "case_id": cid,
                "rule": rule,
                "expected_positive": expected_positive,
                "is_boundary": is_boundary,
                "subcase": subcase,
                "adversarial_family": adversarial_family,
                "expected_codes": expected_codes,
                "expected_node_ids": sorted(expected_node_ids),
                "expected_info_codes": expected_info_codes or [],
                "expected_multi_rules": expected_multi_rules or [],
                "doc_path": str(doc_path),
                "work_dir": str(target_dir),
                "cli_format": cli_format,
                "cli_dpi": cli_dpi,
                "structural_sha256": fp,
            }
        )

    def add_iso(
        rule: str,
        idx: int,
        expected_positive: bool,
        is_boundary: bool,
        subcase: str,
        doc: dict[str, Any],
        expected_codes: list[str],
        expected_node_ids: list[str],
        adversarial_family: str | None = None,
        cli_format: str = "pdf",
        cli_dpi: int | None = None,
        case_subdir: Path | None = None,
        expected_info_codes: list[tuple[str, str]] | None = None,
    ) -> None:
        tag = "pos" if expected_positive else "neg"
        cid = f"{rule}_{tag}_{idx:03d}"
        register_doc(
            isolated_cases,
            cid,
            rule,
            expected_positive,
            is_boundary,
            subcase,
            adversarial_family,
            doc,
            expected_codes,
            expected_node_ids,
            cli_format=cli_format,
            cli_dpi=cli_dpi,
            case_subdir=case_subdir,
            expected_info_codes=expected_info_codes,
        )

    # =========================================================================
    # FIG-001: Effective print type size (+ equal-norm shear, SVD, DataPlot PLOS, linked SVG scale)
    # =========================================================================
    for i in range(100):
        if i < 20:
            # Near-threshold SMALL_TYPE: 4.80..4.99 pt (unique fontPt & origin)
            doc = make_doc("tmp")
            eff = r3(4.80 + 0.01 * i)
            scale = 0.5 if i % 4 == 0 else 1.0
            t = make_text("t_mut", f"Near small {i}", [12.0 + i * 0.5, 20.0], font_pt=r3(eff / scale), scale=scale)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_iso("FIG-001", i, True, True, "near_small_type", doc, ["SMALL_TYPE"], ["t_mut"])
        elif i < 40:
            doc = make_doc("tmp")
            eff = r3(2.4 + 0.11 * (i - 20))
            t = make_text("t_mut", f"Tiny label {i}", [14.0 + (i - 20) * 0.4, 24.0], font_pt=eff)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_iso("FIG-001", i, True, False, "clear_small_type", doc, ["SMALL_TYPE"], ["t_mut"])
        elif i < 60:
            doc = make_doc("tmp")
            eff = r3(5.05 + 0.045 * (i - 40))
            t = make_text("t_mut", f"Near floor {i}", [15.0 + (i - 40) * 0.4, 28.0], font_pt=eff)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_iso("FIG-001", i, True, True, "near_floor_warn", doc, ["NEAR_FLOOR"], ["t_mut"])
        elif i < 75:
            # Adversarial: equal-norm shear (skewXDeg=78.463, scaleY=0.2) & anisotropic SVD (scaleX=5, scaleY=0.1)
            k = i - 60
            doc = make_doc("tmp")
            if k < 8:
                # Equal-norm shear: column norms both ~1.0, min singular value collapses font size!
                t = make_text(
                    "t_mut", f"EqualNormShear {k}", [18.0 + k * 2.0, 22.0],
                    font_pt=r3(8.0 + 0.4 * k), scale_y=0.2, skew_x_deg=78.463,
                )
                sub = "equal_norm_shear_text"
            else:
                # Extreme anisotropic 2x2 SVD cancellation (scaleX=5.0, scaleY=0.1)
                t = make_text(
                    "t_mut", f"AnisoSVD {k}", [18.0 + (k - 8) * 2.0, 26.0],
                    font_pt=r3(10.0 + 0.5 * (k - 8)), scale_x=5.0, scale_y=0.1,
                )
                sub = "anisotropic_svd_text"
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_iso("FIG-001", i, True, False, sub, doc, ["SMALL_TYPE"], ["t_mut"], adversarial_family="shear_svd")
        elif i < 90:
            # Adversarial: DataBoundPlotNode on plos-pace with fontSizePt=7.5..8.9 (ticks at 0.88x < 8.0 pt -> SMALL_TYPE!)
            k = i - 75
            fpt = r3(7.5 + 0.1 * k)  # 7.5..8.9 -> ticks 6.60..7.83 < 8.0 pt!
            doc = make_doc("tmp", preset="plos-pace", width_mm=132.1, height_mm=100.0)
            dp = make_data_plot("dp_mut", [10.0 + k * 0.5, 10.0], 80.0, 60.0, font_size_pt=fpt, title=f"PLOS ticks {k}")
            doc["nodes"]["dp_mut"] = dp
            doc["layers"][0]["roots"].append("dp_mut")
            add_iso(
                "FIG-001", i, True, True, "dataplot_plos_85pt_ticks", doc, ["SMALL_TYPE"], ["dp_mut"],
                adversarial_family="dataplot_node", cli_format="tiff", cli_dpi=300,
            )
        else:
            # Adversarial: Linked SVG with <g transform="scale(0.15)"><text font-size="...">
            k = i - 90
            f_usr = round(6.5 + 0.35 * k, 3)  # * 0.15 * 2.8346 = 2.76..4.10 pt -> SMALL_TYPE
            svg_b = synth_text_svg(f"ScaledSVG {k}", "Arial, sans-serif", f_usr, g_scale=0.15)
            sh, sz, rel = pool.put_asset(f"f01_scaled_{k}.svg", svg_b)
            doc = make_doc("tmp")
            n, p = make_linked_panel(
                "lp_mut", [15.0 + k, 15.0], 60.0, 40.0, rel, sh, sh, sz, None,
                mime="image/svg+xml", render_format="svg", modality="plot", selector_kind="plot",
            )
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso(
                "FIG-001", i, True, False, "linked_svg_g_scale015", doc, ["SMALL_TYPE"], ["lp_mut"],
                adversarial_family="linked_svg_transform",
            )

    for i in range(100):
        if i < 35:
            doc = make_doc("tmp")
            eff = r3(6.02 + 0.01 * i)
            scale = 0.5 if i % 4 == 0 else 1.0
            t = make_text("t_ok", f"Clean near {i}", [12.0 + i * 0.4, 20.0], font_pt=r3(eff / scale), scale=scale)
            doc["nodes"]["t_ok"] = t
            doc["layers"][0]["roots"].append("t_ok")
            add_iso("FIG-001", i, False, True, "near_passing_font_pt", doc, [], [])
        elif i < 65:
            doc = make_doc("tmp")
            eff = r3(7.0 + 0.25 * (i - 35))
            t = make_text("t_ok", f"Clean body {i}", [14.0 + (i - 35) * 0.5, 22.0], font_pt=eff)
            doc["nodes"]["t_ok"] = t
            doc["layers"][0]["roots"].append("t_ok")
            add_iso("FIG-001", i, False, False, "passing_font_pt", doc, [], [])
        elif i < 85:
            k = i - 65
            fpt = r3(10.5 + 0.12 * k)  # ticks 0.88 * 10.5 = 9.24 >= 9.0 pt (clean!)
            doc = make_doc("tmp", preset="plos-pace", width_mm=132.1, height_mm=100.0)
            dp = make_data_plot("dp_ok", [10.0 + k * 0.4, 10.0], 80.0, 60.0, font_size_pt=fpt, title=f"PLOS ok {k}")
            doc["nodes"]["dp_ok"] = dp
            doc["layers"][0]["roots"].append("dp_ok")
            add_iso(
                "FIG-001", i, False, k < 5, "dataplot_plos_passing", doc, [], [],
                adversarial_family="dataplot_node", cli_format="tiff", cli_dpi=300,
            )
        else:
            k = i - 85
            f_usr = round(3.0 + 0.15 * k, 3)  # * 1.0 * 2.8346 = 8.5..14.4 pt
            svg_b = synth_text_svg(f"CleanSVG {k}", "Arial, sans-serif", f_usr, g_scale=1.0)
            sh, sz, rel = pool.put_asset(f"f01_ok_{k}.svg", svg_b)
            doc = make_doc("tmp")
            n, p = make_linked_panel(
                "lp_ok", [15.0 + k, 15.0], 60.0, 40.0, rel, sh, sh, sz, None,
                mime="image/svg+xml", render_format="svg", modality="plot", selector_kind="plot",
            )
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_iso(
                "FIG-001", i, False, False, "linked_svg_passing_text", doc, [], [],
                adversarial_family="linked_svg_transform",
            )

    # =========================================================================
    # FIG-002: Glyph coverage & portable font families (+ DataPlot missing glyphs & linked SVG CSS lists)
    # =========================================================================
    nonportable = [
        "Comic Sans MS", "Calibri", "Roboto", "Inter", "Georgia",
        "Futura", "Avenir", "Garamond", "Myriad Pro", "Verdana",
    ]
    missing_glyph_texts = [
        "Gene \u4e2d\u6587", "Cell \u65e5\u672c", "DNA \U0001f9ec", "Sample \u0f00",
        "Mark \u13a0", "Plot \uac00\ub098", "Seq \u0915\u0916", "Run \u0e01\u0e02",
        "Lab \u0627\u0628", "Ion \u1200\u1201",
    ]
    portable = [
        "Arimo", "Arial", "Helvetica", "Liberation Sans",
        "STIX Two Math", "Times", "Times New Roman", "Symbol",
    ]
    clean_texts = [
        "Control vs Treated", "p < 0.001", "Concentration (\u00b5M)",
        "Expression (log2 FC)", "\u03b1-tubulin / \u03b2-actin",
        "Mean \u00b1 SD (n = 6)", "T-cell activation \u2192 lysis",
        "Fold change \u2265 2.0", "10 \u00d7 10^4 cells/mL", "Time (h)",
    ]
    for i in range(100):
        doc = make_doc("tmp")
        if i < 35:
            fam = nonportable[i % len(nonportable)]
            t = make_text("t_mut", f"Nonportable {i}", [15.0 + i * 0.5, 20.0], font_pt=8.0, font_family=fam)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_iso("FIG-002", i, True, False, "nonportable_family", doc, ["FAMILY"], ["t_mut"])
        elif i < 70:
            k = i - 35
            txt = f"{missing_glyph_texts[k % len(missing_glyph_texts)]} #{k}"
            t = make_text("t_mut", txt, [15.0 + k * 0.5, 22.0], font_pt=8.0, font_family="Arimo")
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_iso("FIG-002", i, True, False, "missing_glyph", doc, ["MISSING_GLYPH"], ["t_mut"])
        elif i < 85:
            # Adversarial: DataBoundPlotNode missing glyph in title/xLabel
            k = i - 70
            bad_tok = missing_glyph_texts[k % len(missing_glyph_texts)]
            dp = make_data_plot("dp_mut", [12.0 + k * 0.6, 12.0], 70.0, 50.0, title=f"{bad_tok} {k}", x_label="X", y_label="Y")
            doc["nodes"]["dp_mut"] = dp
            doc["layers"][0]["roots"].append("dp_mut")
            add_iso("FIG-002", i, True, False, "dataplot_missing_glyph", doc, ["MISSING_GLYPH"], ["dp_mut"], adversarial_family="dataplot_node")
        else:
            # Adversarial: linked SVG with nonportable CSS fallback list
            k = i - 85
            fam = f"{nonportable[k % len(nonportable)]}, sans-serif"
            svg_b = synth_text_svg(f"CSSBad {k}", fam, 3.2)
            sh, sz, rel = pool.put_asset(f"f02_bad_{k}.svg", svg_b)
            n, p = make_linked_panel(
                "lp_mut", [14.0 + k, 14.0], 60.0, 40.0, rel, sh, sh, sz, None,
                mime="image/svg+xml", render_format="svg", modality="plot", selector_kind="plot",
            )
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-002", i, True, False, "linked_svg_nonportable_family", doc, ["FAMILY"], ["lp_mut"], adversarial_family="linked_svg_transform")

    for i in range(100):
        doc = make_doc("tmp")
        if i < 60:
            fam = None if i < 12 else portable[i % len(portable)]
            txt = f"{clean_texts[i % len(clean_texts)]} [{i}]"
            t = make_text("t_ok", txt, [15.0 + i * 0.4, 20.0], font_pt=8.0, font_family=fam)
            doc["nodes"]["t_ok"] = t
            doc["layers"][0]["roots"].append("t_ok")
            add_iso("FIG-002", i, False, False, "portable_and_covered", doc, [], [])
        elif i < 80:
            k = i - 60
            dp = make_data_plot("dp_ok", [12.0 + k * 0.5, 12.0], 70.0, 50.0, title=f"Cohort {k} (\u03b1/\u03b2)", x_label="Dose (\u00b5M)", y_label="Response")
            doc["nodes"]["dp_ok"] = dp
            doc["layers"][0]["roots"].append("dp_ok")
            add_iso("FIG-002", i, False, False, "dataplot_portable_covered", doc, [], [], adversarial_family="dataplot_node")
        else:
            # Adversarial: linked SVG with CSS fallback list "Arial, sans-serif" / "Helvetica, Arial, sans-serif"
            k = i - 80
            css_fams = ["Arial, sans-serif", "Helvetica, Arial, sans-serif", "'Liberation Sans', sans-serif", "Arimo, sans-serif"]
            svg_b = synth_text_svg(f"CSSOK {k}", css_fams[k % len(css_fams)], 3.2)
            sh, sz, rel = pool.put_asset(f"f02_ok_{k}.svg", svg_b)
            n, p = make_linked_panel(
                "lp_ok", [14.0 + k, 14.0], 60.0, 40.0, rel, sh, sh, sz, None,
                mime="image/svg+xml", render_format="svg", modality="plot", selector_kind="plot",
            )
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_iso("FIG-002", i, False, False, "linked_svg_arial_sans_serif", doc, [], [], adversarial_family="linked_svg_transform")

    # =========================================================================
    # FIG-003: Embedded raster DPI, aspect stretch, PLOS ceiling, AND LINE_DPI (plot raster < 600 DPI)
    # =========================================================================
    for i in range(100):
        if i < 20:
            dpi = round(280.0 + 0.95 * i, 2)  # 280.00..298.05
            w_mm = r3(1000.0 * 25.4 / dpi)
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_mut", [10.0 + i * 0.2, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-003", i, True, True, "near_low_dpi", doc, ["LOW_DPI"], ["lp_mut"])
        elif i < 40:
            k = i - 20
            dpi = round(120.0 + 7.0 * k, 2)
            w_mm = r3(600.0 * 25.4 / dpi)
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_mut", [10.0 + k * 0.2, 12.0], w_mm, w_mm, rel_600, sha_600, sha_600, bytes_600, [600, 600])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-003", i, True, False, "clear_low_dpi", doc, ["LOW_DPI"], ["lp_mut"])
        elif i < 65:
            k = i - 40
            is_b = k < 15
            stretch = (0.025 + 0.002 * k) if is_b else (0.10 + 0.025 * (k - 15))
            w_mm = 60.0
            h_mm = r3(w_mm * (1.0 + stretch))
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_mut", [10.0 + k * 0.3, 10.0], w_mm, h_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-003", i, True, is_b, "stretch", doc, ["STRETCH"], ["lp_mut"])
        elif i < 80:
            k = i - 65
            dpi = round(608.0 + 12.0 * k, 2)
            w_mm = r3(1000.0 * 25.4 / dpi)
            doc = make_doc("tmp", preset="plos-pace")
            n, p = make_linked_panel("lp_mut", [10.0 + k * 0.3, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], preset="plos-pace")
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-003", i, True, k < 8, "plos_high_dpi", doc, ["PLOS_HIGH"], ["lp_mut"], cli_format="tiff", cli_dpi=300)
        else:
            # Previously omitted code: FIG-003 LINE_DPI (plot raster between 300 and 599 DPI!)
            k = i - 80
            dpi = round(310.0 + 14.5 * k, 2)  # 310..585.5 DPI
            w_mm = r3(1000.0 * 25.4 / dpi)
            doc = make_doc("tmp")
            n, p = make_linked_panel(
                "lp_mut", [10.0 + k * 0.3, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000],
                modality="plot",
            )
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-003", i, True, k >= 15, "line_dpi_plot_raster", doc, ["LINE_DPI"], ["lp_mut"], adversarial_family="omitted_codes")

    for i in range(100):
        if i < 30:
            dpi = round(301.0 + 0.5 * i, 2)
            w_mm = r3(1000.0 * 25.4 / dpi)
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_ok", [10.0 + i * 0.2, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000])
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_iso("FIG-003", i, False, True, "near_passing_dpi", doc, [], [])
        elif i < 55:
            k = i - 30
            stretch = 0.002 + 0.0006 * k  # 0.2%..1.64% <= 2%
            w_mm = 60.0
            h_mm = r3(w_mm * (1.0 + stretch))
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_ok", [10.0 + k * 0.2, 10.0], w_mm, h_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000])
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_iso("FIG-003", i, False, True, "near_passing_stretch", doc, [], [])
        elif i < 80:
            k = i - 55
            dpi = round(570.0 + 1.1 * k, 2)  # 570..596.4 <= 600
            w_mm = r3(1000.0 * 25.4 / dpi)
            doc = make_doc("tmp", preset="plos-pace")
            n, p = make_linked_panel("lp_ok", [10.0 + k * 0.2, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], preset="plos-pace")
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_iso("FIG-003", i, False, True, "passing_plos_dpi", doc, [], [], cli_format="tiff", cli_dpi=300)
        else:
            # Passing line-art plot raster >= 600 DPI
            k = i - 80
            dpi = round(605.0 + 8.0 * k, 2)
            w_mm = r3(1000.0 * 25.4 / dpi)
            doc = make_doc("tmp")
            n, p = make_linked_panel(
                "lp_ok", [10.0 + k * 0.2, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000],
                modality="plot",
            )
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_iso("FIG-003", i, False, k < 5, "passing_line_dpi_600plus", doc, [], [], adversarial_family="omitted_codes")

    # =========================================================================
    # FIG-004: CVD-safe colors (Machado 2009 + Matplotlib/ColorBrewer R/G + extraStrokes + translucent fills)
    # =========================================================================
    fail_cvd, pass_cvd = generate_cvd_color_pairs(rng)
    rg_reds = ["#E01010", "#D91818", "#CC1020", "#EE2020", "#B81515", "#FF0000", "#C82010", "#DC1414"]
    rg_greens = ["#10C020", "#18B818", "#00CC20", "#20D010", "#10B030", "#00FF00", "#22B518", "#14C814"]
    mpl_cb_rg_pairs = [
        ("#D62728", "#2CA02C"), ("#E41A1C", "#4DAF4A"), ("#D7191C", "#1A9641"),
        ("#E31A1C", "#33A02C"), ("#CA0020", "#4DAC26"), ("#D73027", "#1A9850"),
        ("#CC2222", "#2D9B33"), ("#C92A2A", "#2B8A3E"), ("#DC2626", "#16A34A"),
        ("#EF4444", "#22C55E"), ("#B91C1C", "#15803D"), ("#E11D48", "#16A34A"),
        ("#D62728", "#4DAF4A"), ("#E41A1C", "#2CA02C"), ("#D7191C", "#33A02C"),
        ("#E31A1C", "#1A9641"), ("#D73027", "#2CA02C"), ("#DC2626", "#4DAF4A"),
        ("#CC2222", "#16A34A"), ("#B91C1C", "#2CA02C"),
    ]
    for i in range(100):
        doc = make_doc("tmp")
        if i < 25:
            c1 = rg_reds[i % len(rg_reds)]
            c2 = rg_greens[(i // len(rg_reds)) % len(rg_greens)]
            s1 = make_shape("sh_a", [15.0 + i * 0.4, 20.0], 22.0, 18.0, fill=c1, stroke="#111827")
            s2 = make_shape("sh_b", [45.0 + i * 0.4, 20.0], 22.0, 18.0, fill=c2, stroke="#111827")
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_iso("FIG-004", i, True, False, "red_green_standard", doc, ["RED_GREEN", "COLOR_PAIR"], ["sh_a", "sh_b"])
        elif i < 45:
            # Adversarial: Matplotlib & ColorBrewer perceptual red/green pairs
            k = i - 25
            c1, c2 = mpl_cb_rg_pairs[k]
            s1 = make_shape("sh_a", [15.0 + k * 0.5, 22.0], 22.0, 18.0, fill=c1, stroke="#111827")
            s2 = make_shape("sh_b", [46.0 + k * 0.5, 22.0], 22.0, 18.0, fill=c2, stroke="#111827")
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_iso("FIG-004", i, True, False, "red_green_matplotlib_colorbrewer", doc, ["RED_GREEN", "COLOR_PAIR"], ["sh_a", "sh_b"], adversarial_family="cvd_perceptual_rg")
        elif i < 70:
            k = i - 45
            c1, c2, _de = fail_cvd[k]
            s1 = make_shape("sh_a", [15.0 + k * 0.4, 24.0], 22.0, 18.0, fill=c1, stroke="#111827")
            s2 = make_shape("sh_b", [48.0 + k * 0.4, 24.0], 22.0, 18.0, fill=c2, stroke="#111827")
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_iso("FIG-004", i, True, True, "near_cvd_delta_e", doc, ["COLOR_PAIR"], ["sh_a", "sh_b"])
        elif i < 85:
            # Adversarial: extraStrokes carrying red/green categorical strokes
            k = i - 70
            c1, c2 = mpl_cb_rg_pairs[k % len(mpl_cb_rg_pairs)]
            s1 = make_shape(
                "sh_a", [15.0 + k * 0.5, 20.0], 24.0, 18.0, fill="#FFFFFF", stroke="#111827",
                extra_strokes=[{"stroke": c1, "strokePt": 1.2}],
            )
            s2 = make_shape(
                "sh_b", [48.0 + k * 0.5, 20.0], 24.0, 18.0, fill="#FFFFFF", stroke="#111827",
                extra_strokes=[{"stroke": c2, "strokePt": 1.2}],
            )
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_iso("FIG-004", i, True, False, "extra_strokes_cvd", doc, ["RED_GREEN", "COLOR_PAIR"], ["sh_a", "sh_b"], adversarial_family="extra_strokes_translucent")
        else:
            # Adversarial: translucent fill compositing over white collapses distinct colors into ΔE < 12!
            k = i - 85
            op = round(0.18 + 0.015 * k, 3)  # 0.18..0.39 -> pale tints close to white/each other!
            s1 = make_shape("sh_a", [15.0 + k * 0.5, 20.0], 24.0, 18.0, fill="#0072B2", stroke="#111827", opacity=op)
            s2 = make_shape("sh_b", [48.0 + k * 0.5, 20.0], 24.0, 18.0, fill="#56B4E9", stroke="#111827", opacity=op)
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_iso("FIG-004", i, True, False, "translucent_fill_cvd_collapse", doc, ["COLOR_PAIR"], ["sh_a", "sh_b"], adversarial_family="extra_strokes_translucent")

    okabe_pairs = [
        ("#0072B2", "#E69F00"), ("#0072B2", "#D55E00"), ("#009E73", "#CC79A7"),
        ("#56B4E9", "#D55E00"), ("#0072B2", "#009E73"), ("#0072B2", "#CC79A7"),
        ("#111827", "#E69F00"), ("#0072B2", "#F0E442"),
    ]
    okabe_pairs = [p for p in okabe_pairs if min_cvd_delta_e(p[0], p[1], include_tritan=True) >= 13.0]
    for i in range(100):
        doc = make_doc("tmp")
        if i < 45:
            c1, c2, _de = pass_cvd[i]
            s1 = make_shape("sh_a", [15.0 + i * 0.3, 20.0], 22.0, 18.0, fill=c1, stroke="#111827")
            s2 = make_shape("sh_b", [48.0 + i * 0.3, 20.0], 22.0, 18.0, fill=c2, stroke="#111827")
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_iso("FIG-004", i, False, True, "near_passing_cvd_pair", doc, [], [])
        elif i < 80:
            k = i - 45
            c1, c2 = okabe_pairs[k % len(okabe_pairs)]
            s1 = make_shape("sh_a", [15.0 + k * 0.4, 22.0 + (k % 5)], 22.0, 18.0, fill=c1, stroke="#111827")
            s2 = make_shape("sh_b", [48.0 + k * 0.4, 22.0 + (k % 5)], 22.0, 18.0, fill=c2, stroke="#111827")
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_iso("FIG-004", i, False, False, "okabe_ito_pairs", doc, [], [])
        else:
            k = i - 80
            c1, c2 = okabe_pairs[k % len(okabe_pairs)]
            s1 = make_shape(
                "sh_a", [15.0 + k * 0.5, 20.0], 24.0, 18.0, fill="#FFFFFF", stroke="#111827",
                extra_strokes=[{"stroke": c1, "strokePt": 1.2}],
            )
            s2 = make_shape(
                "sh_b", [48.0 + k * 0.5, 20.0], 24.0, 18.0, fill="#FFFFFF", stroke="#111827",
                extra_strokes=[{"stroke": c2, "strokePt": 1.2}],
            )
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_iso("FIG-004", i, False, False, "passing_extra_strokes", doc, [], [], adversarial_family="extra_strokes_translucent")

    # =========================================================================
    # FIG-005: Text overlap, rotated OBB, panel clipping, obscuring (+ DataPlot OBSCURED & translucent overlay)
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 25:
            dy = r3(0.4 + 0.045 * i) if i < 15 else r3(0.05 * (i - 15))
            t1 = make_text("t_a", f"Expression {i}", [20.0 + i * 0.3, 30.0], font_pt=8.0)
            t2 = make_text("t_b", f"Expression {i}", [21.0 + i * 0.3, r3(30.0 + dy)], font_pt=8.0)
            doc["nodes"]["t_a"] = t1
            doc["nodes"]["t_b"] = t2
            doc["layers"][0]["roots"].extend(["t_a", "t_b"])
            add_iso("FIG-005", i, True, i < 15, "text_overlap", doc, ["OVERLAP"], ["t_a", "t_b"])
        elif i < 40:
            # Adversarial: rotated -45 deg labels that genuinely collide!
            k = i - 25
            t1 = make_text("t_a", f"Gene_Alpha_{k}", [30.0 + k * 0.5, 45.0], font_pt=8.0, rotation_deg=-45.0)
            t2 = make_text("t_b", f"Gene_Beta_{k}", [31.0 + k * 0.5, 45.2], font_pt=8.0, rotation_deg=-45.0)
            doc["nodes"]["t_a"] = t1
            doc["nodes"]["t_b"] = t2
            doc["layers"][0]["roots"].extend(["t_a", "t_b"])
            add_iso("FIG-005", i, True, False, "rotated_text_overlap", doc, ["OVERLAP"], ["t_a", "t_b"], adversarial_family="rotated_geometry")
        elif i < 65:
            k = i - 40
            overflow_x = r3(0.5 + 0.18 * k)
            frame = {"x": 15.0, "y": 15.0, "w": 30.0, "h": 25.0}
            t1 = make_text("t_clip", f"Long panel text {k}", [r3(41.5 + overflow_x * 0.15), 25.0 + (k % 5) * 0.5], font_pt=8.0)
            grp = make_panel_group("p_grp", "a", frame, ["t_clip"])
            doc["nodes"]["t_clip"] = t1
            doc["nodes"]["p_grp"] = grp
            doc["layers"][0]["roots"].append("p_grp")
            add_iso("FIG-005", i, True, k < 10, "panel_clip", doc, ["CLIP"], ["p_grp", "t_clip"])
        elif i < 85:
            k = i - 65
            t1 = make_text("t_obs", f"Hidden label {k}", [25.0 + k * 0.4, 30.0], font_pt=8.0)
            sh = make_shape("sh_cover", [24.0 + k * 0.4, 26.0], 28.0, 10.0, fill="#0072B2", stroke="#111827")
            doc["nodes"]["t_obs"] = t1
            doc["nodes"]["sh_cover"] = sh
            doc["layers"][0]["roots"].extend(["t_obs", "sh_cover"])
            add_iso("FIG-005", i, True, False, "text_obscured", doc, ["OBSCURED"], ["sh_cover", "t_obs"])
        else:
            # Adversarial: DataBoundPlotNode placed AFTER TextNode obscures text (OBSCURED) + DataPlot clipping panel (CLIP)!
            k = i - 85
            if k < 8:
                t1 = make_text("t_obs", f"Under plot {k}", [28.0 + k * 0.5, 34.0], font_pt=8.0)
                dp = make_data_plot("dp_cover", [15.0 + k * 0.5, 15.0], 70.0, 50.0, title=f"Covering Plot {k}")
                doc["nodes"]["t_obs"] = t1
                doc["nodes"]["dp_cover"] = dp
                doc["layers"][0]["roots"].extend(["t_obs", "dp_cover"])
                add_iso("FIG-005", i, True, False, "dataplot_obscures_text", doc, ["OBSCURED"], ["dp_cover", "t_obs"], adversarial_family="dataplot_node")
            else:
                # DataBoundPlotNode overflowing its panel frame (> 0.2 mm -> CLIP!)
                m = k - 8
                frame = {"x": 15.0, "y": 15.0, "w": 60.0, "h": 45.0}
                dp = make_data_plot("dp_clip", [20.0 + m * 1.5, 18.0], 62.0, 44.0, title=f"Clipped Plot {m}")
                grp = make_panel_group("p_grp", "a", frame, ["dp_clip"])
                doc["nodes"]["dp_clip"] = dp
                doc["nodes"]["p_grp"] = grp
                doc["layers"][0]["roots"].append("p_grp")
                add_iso("FIG-005", i, True, False, "dataplot_panel_clip", doc, ["CLIP"], ["dp_clip", "p_grp"], adversarial_family="dataplot_node")

    for i in range(100):
        doc = make_doc("tmp")
        if i < 30:
            dy = r3(4.6 + 0.18 * i)
            t1 = make_text("t_a", f"Label A {i}", [20.0 + i * 0.3, 30.0], font_pt=8.0)
            t2 = make_text("t_b", f"Label B {i}", [20.0 + i * 0.3, r3(30.0 + dy)], font_pt=8.0)
            doc["nodes"]["t_a"] = t1
            doc["nodes"]["t_b"] = t2
            doc["layers"][0]["roots"].extend(["t_a", "t_b"])
            add_iso("FIG-005", i, False, i < 15, "clean_text_pair", doc, [], [])
        elif i < 55:
            # Adversarial: rotated -45 deg labels with overlapping AABBs but clean oriented OBB clearance!
            k = i - 30
            dx = r3(5.5 + 0.15 * k)  # perpendicular clearance = dx / sqrt(2) >= 3.9 mm > 2.8 mm cap height!
            t1 = make_text("t_a", f"Condition_Ctrl_{k}", [25.0 + k * 0.3, 60.0], font_pt=8.0, rotation_deg=-45.0)
            t2 = make_text("t_b", f"Condition_Drug_{k}", [r3(25.0 + k * 0.3 + dx), 60.0], font_pt=8.0, rotation_deg=-45.0)
            doc["nodes"]["t_a"] = t1
            doc["nodes"]["t_b"] = t2
            doc["layers"][0]["roots"].extend(["t_a", "t_b"])
            add_iso("FIG-005", i, False, k < 10, "rotated_text_clean_obb_clearance", doc, [], [], adversarial_family="rotated_geometry")
        elif i < 80:
            k = i - 55
            frame = {"x": 15.0 + k * 0.2, "y": 15.0, "w": 62.0, "h": 35.0}
            t1 = make_text("t_in", f"Inside label {k}", [20.0 + k * 0.2, 28.0], font_pt=8.0)
            grp = make_panel_group("p_grp", "a", frame, ["t_in"])
            doc["nodes"]["t_in"] = t1
            doc["nodes"]["p_grp"] = grp
            doc["layers"][0]["roots"].append("p_grp")
            add_iso("FIG-005", i, False, False, "clean_panel_text", doc, [], [])
        else:
            # Adversarial: translucent group-isolated overlay (<g opacity="0.25">) over black text stays legible & NOT obscured!
            k = i - 80
            t1 = make_text("t_top", f"Translucent ok {k}", [25.0 + k * 0.4, 30.0], font_pt=8.0, ink="#000000")
            sh = make_shape("sh_tint", [22.0 + k * 0.4, 24.0], 45.0, 14.0, fill="#F8FAFC", stroke=None, stroke_pt=0.0)
            grp = make_group("g_tint", ["sh_tint"], opacity=round(0.20 + 0.01 * k, 3), panel=None)
            doc["nodes"]["t_top"] = t1
            doc["nodes"]["sh_tint"] = sh
            doc["nodes"]["g_tint"] = grp
            doc["layers"][0]["roots"].extend(["t_top", "g_tint"])
            add_iso("FIG-005", i, False, False, "translucent_group_overlay_not_obscured", doc, [], [], adversarial_family="group_isolation")

    # =========================================================================
    # FIG-006: Artboard width (incl. plos-pace 66.8..190.5 mm), height, OUTSIDE (+ rotated Line & Protein)
    # =========================================================================
    for i in range(100):
        if i < 15:
            delta = 0.6 + 0.05 * i
            w = r3(183.0 + delta if i % 2 == 0 else 183.0 - delta)
            doc = make_doc("tmp", width_mm=w, height_mm=120.0)
            add_iso("FIG-006", i, True, True, "bad_width_nature", doc, ["WIDTH"], [])
        elif i < 30:
            # Adversarial: plos-pace width outside [66.8, 190.5] mm
            k = i - 15
            w = r3(66.0 - 0.8 * k) if k < 8 else r3(191.2 + 0.9 * (k - 8))
            doc = make_doc("tmp", preset="plos-pace", width_mm=w, height_mm=120.0)
            add_iso("FIG-006", i, True, k in (0, 8), "bad_width_plos_range", doc, ["WIDTH"], [], adversarial_family="plos_width_range", cli_format="tiff", cli_dpi=300)
        elif i < 45:
            k = i - 30
            h = r3(247.2 + 0.8 * k)
            doc = make_doc("tmp", width_mm=183.0, height_mm=h)
            add_iso("FIG-006", i, True, k < 8, "bad_height", doc, ["HEIGHT"], [])
        elif i < 60:
            k = i - 45
            h = r3(170.5 + 3.5 * k)
            doc = make_doc("tmp", width_mm=183.0, height_mm=h)
            add_iso("FIG-006", i, True, k < 5, "caption_space_warn", doc, ["CAPTION_SPACE"], [])
        elif i < 75:
            k = i - 60
            over = r3(0.2 + 0.4 * k)
            doc = make_doc("tmp", width_mm=183.0, height_mm=120.0)
            sh = make_shape("sh_out", [r3(183.0 - 20.0 + over), 20.0 + k * 0.5], 20.0, 20.0)
            doc["nodes"]["sh_out"] = sh
            doc["layers"][0]["roots"].append("sh_out")
            add_iso("FIG-006", i, True, k < 8, "outside_rect", doc, ["OUTSIDE"], ["sh_out"])
        elif i < 90:
            # Adversarial: rotated Shape::Line protruding outside right edge
            k = i - 75
            doc = make_doc("tmp", width_mm=183.0, height_mm=120.0)
            sh = make_shape(
                "ln_out", [r3(175.0 + 0.4 * k), 40.0 + k], 24.0, 0.001,
                fill=None, stroke="#111827", stroke_pt=1.0, rotation_deg=25.0 + k, kind="line",
            )
            doc["nodes"]["ln_out"] = sh
            doc["layers"][0]["roots"].append("ln_out")
            add_iso("FIG-006", i, True, False, "outside_rotated_line", doc, ["OUTSIDE"], ["ln_out"], adversarial_family="rotated_geometry")
        else:
            # Adversarial: ParametricProteinNode protruding past artboard edge
            k = i - 90
            doc = make_doc("tmp", width_mm=183.0, height_mm=120.0)
            pr = make_protein_node("pr_out", [r3(145.0 + k * 1.5), 25.0], 45.0, 45.0)
            doc["nodes"]["pr_out"] = pr
            doc["layers"][0]["roots"].append("pr_out")
            add_iso("FIG-006", i, True, False, "outside_protein_node", doc, ["OUTSIDE"], ["pr_out"], adversarial_family="protein_node")

    for i in range(100):
        if i < 20:
            w = r3(182.55 + 0.045 * i)
            doc = make_doc("tmp", width_mm=w, height_mm=120.0)
            add_iso("FIG-006", i, False, True, "passing_width_nature", doc, [], [])
        elif i < 45:
            # Adversarial: valid plos-pace widths spanning full [66.8, 190.5] mm range!
            k = i - 20
            w = r3(66.9 + 5.14 * k)  # 66.9..190.26 mm
            doc = make_doc("tmp", preset="plos-pace", width_mm=w, height_mm=100.0)
            add_iso("FIG-006", i, False, k in (0, 24), "passing_width_plos_range", doc, [], [], adversarial_family="plos_width_range", cli_format="tiff", cli_dpi=300)
        elif i < 60:
            k = i - 45
            h = r3(162.5 + 0.5 * k)
            doc = make_doc("tmp", width_mm=183.0, height_mm=h)
            add_iso("FIG-006", i, False, k >= 10, "passing_height", doc, [], [])
        elif i < 80:
            # Adversarial: rotated Shape::Line tightly inside artboard (0.8..4.5 mm margin)
            k = i - 60
            doc = make_doc("tmp", width_mm=183.0, height_mm=120.0)
            sh = make_shape(
                "ln_in", [r3(140.0 - k * 0.5), 40.0 + k], 20.0, 0.001,
                fill=None, stroke="#111827", stroke_pt=1.0, rotation_deg=35.0 + k, kind="line",
            )
            doc["nodes"]["ln_in"] = sh
            doc["layers"][0]["roots"].append("ln_in")
            add_iso("FIG-006", i, False, False, "inside_rotated_line", doc, [], [], adversarial_family="rotated_geometry")
        else:
            # Adversarial: ParametricProteinNode cleanly inside artboard
            k = i - 80
            doc = make_doc("tmp", width_mm=183.0, height_mm=120.0)
            pr = make_protein_node("pr_in", [r3(15.0 + k * 2.0), 20.0 + k * 0.5], 40.0, 40.0)
            doc["nodes"]["pr_in"] = pr
            doc["layers"][0]["roots"].append("pr_in")
            add_iso("FIG-006", i, False, False, "inside_protein_node", doc, [], [], adversarial_family="protein_node")

    # =========================================================================
    # FIG-007: Panel letters, label size, and grid jitter (all 200 uniquely parameterized)
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 35:
            x0 = r3(10.0 + 0.2 * i)
            if i < 18:
                g1 = make_panel_group("p_a", "b", {"x": x0, "y": 10.0, "w": 72.0, "h": 50.0}, [])
                g2 = make_panel_group("p_b", "a", {"x": r3(x0 + 82.0), "y": 10.0, "w": 72.0, "h": 50.0}, [])
            else:
                g1 = make_panel_group("p_a", "A", {"x": x0, "y": 10.0, "w": 72.0, "h": 50.0}, [])
                g2 = make_panel_group("p_b", "B", {"x": r3(x0 + 82.0), "y": 10.0, "w": 72.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            add_iso("FIG-007", i, True, False, "bad_letter", doc, ["LETTER"], ["p_a", "p_b"])
        elif i < 70:
            k = i - 35
            is_b = k < 15
            lpt = r3(7.65 + 0.02 * k) if k < 10 else (r3(8.08 + 0.02 * (k - 10)) if k < 15 else r3(9.0 + 0.2 * (k - 15)))
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [], label_pt=lpt)
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": 10.0, "w": 75.0, "h": 50.0}, [], label_pt=8.0)
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            add_iso("FIG-007", i, True, is_b, "bad_label_size", doc, ["LABEL_SIZE"], ["p_a"])
        else:
            k = i - 70
            if k < 10:
                dy = r3(0.28 + 0.02 * k)
                is_b = True
            elif k < 20:
                dy = r3(3.15 + 0.03 * (k - 10))
                is_b = True
            else:
                dy = r3(0.8 + 0.2 * (k - 20))
                is_b = False
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": r3(10.0 + dy), "w": 75.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            add_iso("FIG-007", i, True, is_b, "grid_jitter", doc, ["GRID"], ["p_a", "p_b"])

    for i in range(100):
        doc = make_doc("tmp")
        if i < 35:
            dy = r3(0.006 * i)  # 0.000..0.204 <= 0.25
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": r3(10.0 + dy), "w": 75.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            add_iso("FIG-007", i, False, True, "near_aligned_grid", doc, [], [])
        elif i < 70:
            k = i - 35
            dy = r3(3.6 + 0.2 * k)
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": r3(10.0 + dy), "w": 75.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            add_iso("FIG-007", i, False, k < 10, "intentional_stagger", doc, [], [])
        else:
            k = i - 70
            w_p = r3(60.0 + 0.5 * k)
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": w_p, "h": 48.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": r3(18.0 + w_p), "y": 10.0, "w": w_p, "h": 48.0}, [])
            g3 = make_panel_group("p_c", "c", {"x": 10.0, "y": 68.0, "w": w_p, "h": 48.0}, [])
            g4 = make_panel_group("p_d", "d", {"x": r3(18.0 + w_p), "y": 68.0, "w": w_p, "h": 48.0}, [])
            for k_id, g in (("p_a", g1), ("p_b", g2), ("p_c", g3), ("p_d", g4)):
                doc["nodes"][k_id] = g
                doc["layers"][0]["roots"].append(k_id)
            add_iso("FIG-007", i, False, False, "clean_2x2_grid", doc, [], [])

    # =========================================================================
    # FIG-008: Hairlines, sheared strokes, world-space Connectors, WCAG contrast,
    #          TextNode opacity, haloPt < 1.0, and group-isolated <g opacity="0.5">
    # =========================================================================
    err_inks, warn_inks, pass_inks = generate_contrast_inks()
    pass_inks.sort(key=lambda x: x[1])
    warn_inks.sort(key=lambda x: -x[1])
    err_inks.sort(key=lambda x: -x[1])

    for i in range(100):
        doc = make_doc("tmp")
        if i < 15:
            sw = r3(0.245 - 0.012 * i)
            sh = make_shape("sh_mut", [20.0 + i * 0.4, 20.0], 30.0, 20.0, fill=None, stroke="#111827", stroke_pt=sw)
            doc["nodes"]["sh_mut"] = sh
            doc["layers"][0]["roots"].append("sh_mut")
            add_iso("FIG-008", i, True, i < 8, "hairline_stroke", doc, ["HAIRLINE"], ["sh_mut"])
        elif i < 30:
            k = i - 15
            sw = r3(0.495 - 0.014 * k)
            sh = make_shape("sh_mut", [20.0 + k * 0.4, 22.0], 30.0, 20.0, fill=None, stroke="#111827", stroke_pt=sw)
            doc["nodes"]["sh_mut"] = sh
            doc["layers"][0]["roots"].append("sh_mut")
            add_iso("FIG-008", i, True, k < 8, "thin_stroke", doc, ["THIN"], ["sh_mut"])
        elif i < 40:
            # Adversarial: equal-norm shear / anisotropic SVD collapsing shape stroke to hairline!
            k = i - 30
            sh = make_shape(
                "sh_mut", [25.0 + k * 0.5, 25.0], 20.0, 20.0, fill=None, stroke="#111827",
                stroke_pt=r3(0.8 + 0.05 * k), scale_y=0.2, skew_x_deg=78.463,
            )
            doc["nodes"]["sh_mut"] = sh
            doc["layers"][0]["roots"].append("sh_mut")
            add_iso("FIG-008", i, True, False, "sheared_stroke_hairline", doc, ["HAIRLINE", "THIN"], ["sh_mut"], adversarial_family="shear_svd")
        elif i < 50:
            # Adversarial: 0.1..0.22 pt Connector inside scale=5.0 group MUST STILL trigger world-space HAIRLINE!
            k = i - 40
            sw = r3(0.10 + 0.012 * k)
            s_a = make_shape("s_a", [2.0, 2.0], 4.0, 4.0, fill="#0072B2", stroke=None, stroke_pt=0.0)
            s_b = make_shape("s_b", [10.0, 2.0], 4.0, 4.0, fill="#E69F00", stroke=None, stroke_pt=0.0)
            c = make_connector("c_mut", "s_a", "east", "s_b", "west", stroke_pt=sw)
            g = make_group("g_sc", ["s_a", "s_b", "c_mut"], origin=[10.0 + k * 0.5, 10.0], scale=5.0, panel=None)
            doc["nodes"]["s_a"] = s_a
            doc["nodes"]["s_b"] = s_b
            doc["nodes"]["c_mut"] = c
            doc["nodes"]["g_sc"] = g
            doc["layers"][0]["roots"].append("g_sc")
            add_iso("FIG-008", i, True, False, "connector_in_scaled_group_hairline", doc, ["HAIRLINE"], ["c_mut"], adversarial_family="connector_scaled_group")
        elif i < 65:
            k = i - 50
            ink, cr = err_inks[k]
            t = make_text("t_mut", f"Low contrast {k}", [20.0 + k * 0.5, 25.0], font_pt=8.0, ink=ink)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_iso("FIG-008", i, True, cr >= 2.7, "contrast_error", doc, ["CONTRAST"], ["t_mut"])
        elif i < 75:
            k = i - 65
            ink, cr = warn_inks[k]
            t = make_text("t_mut", f"Sub-AA contrast {k}", [20.0 + k * 0.5, 25.0], font_pt=8.0, ink=ink)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_iso("FIG-008", i, True, cr >= 4.2, "low_contrast_warn", doc, ["LOW_CONTRAST"], ["t_mut"])
        elif i < 85:
            # Adversarial: TextNode opacity=0.05..0.23 collapses #000000 ink contrast on #FFFFFF!
            k = i - 75
            op = round(0.05 + 0.02 * k, 3)
            t = make_text("t_mut", f"Faint opacity {k}", [20.0 + k * 0.5, 25.0], font_pt=8.0, ink="#000000", opacity=op)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_iso("FIG-008", i, True, False, "text_opacity_low", doc, ["CONTRAST"], ["t_mut"], adversarial_family="text_opacity_and_halo")
        elif i < 93:
            # Adversarial: haloPt < 1.0 (0.001..0.85) does NOT rescue dark-on-dark text!
            k = i - 85
            hp = 0.001 if k == 0 else r3(0.12 * k)
            bg = make_shape("sh_bg", [10.0, 10.0], 60.0, 24.0, fill="#111827", stroke=None, stroke_pt=0.0)
            t = make_text(
                "t_mut", f"Weak halo {k}", [15.0 + k * 0.4, 22.0], font_pt=8.0,
                ink="#1F2937", halo_hex="#FFFFFF", halo_pt=hp,
            )
            doc["nodes"]["sh_bg"] = bg
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].extend(["sh_bg", "t_mut"])
            add_iso("FIG-008", i, True, hp >= 0.7, "halo_pt_below_1", doc, ["CONTRAST"], ["t_mut"], adversarial_family="text_opacity_and_halo")
        else:
            # Adversarial: group-isolated <g opacity="0.5"> black shape over white yields #808080 backdrop -> #767676 text fails WCAG!
            k = i - 93
            s_in = make_shape("s_in", [10.0, 10.0], 60.0, 24.0, fill="#000000", stroke=None, stroke_pt=0.0)
            g_iso = make_group("g_iso", ["s_in"], opacity=round(0.45 + 0.015 * k, 3), panel=None)
            t_ov = make_text("t_mut", f"GroupIso {k}", [15.0 + k * 0.5, 22.0], font_pt=8.0, ink="#767676")
            doc["nodes"]["s_in"] = s_in
            doc["nodes"]["g_iso"] = g_iso
            doc["nodes"]["t_mut"] = t_ov
            doc["layers"][0]["roots"].extend(["g_iso", "t_mut"])
            add_iso("FIG-008", i, True, False, "group_isolated_translucent_contrast", doc, ["CONTRAST"], ["t_mut"], adversarial_family="group_isolation")

    for i in range(100):
        doc = make_doc("tmp")
        if i < 25:
            sw = r3(0.50 + 0.004 * i) if i < 15 else r3(0.75 + 0.08 * (i - 15))
            sh = make_shape("sh_ok", [20.0 + i * 0.4, 20.0], 30.0, 20.0, fill=None, stroke="#111827", stroke_pt=sw)
            doc["nodes"]["sh_ok"] = sh
            doc["layers"][0]["roots"].append("sh_ok")
            add_iso("FIG-008", i, False, i < 15, "passing_stroke", doc, [], [])
        elif i < 45:
            # Adversarial: 0.8..1.2 pt Connector in scale=0.2 group MUST PASS (world-space stroke!)
            k = i - 25
            sw = r3(0.80 + 0.02 * k)
            s_a = make_shape("s_a", [10.0, 10.0], 20.0, 20.0, fill="#0072B2", stroke=None, stroke_pt=0.0)
            s_b = make_shape("s_b", [60.0, 10.0], 20.0, 20.0, fill="#E69F00", stroke=None, stroke_pt=0.0)
            c = make_connector("c_ok", "s_a", "east", "s_b", "west", stroke_pt=sw)
            g = make_group("g_sc", ["s_a", "s_b", "c_ok"], origin=[10.0 + k * 0.5, 10.0], scale=0.2, panel=None)
            doc["nodes"]["s_a"] = s_a
            doc["nodes"]["s_b"] = s_b
            doc["nodes"]["c_ok"] = c
            doc["nodes"]["g_sc"] = g
            doc["layers"][0]["roots"].append("g_sc")
            add_iso("FIG-008", i, False, False, "connector_in_scaled_group_passing", doc, [], [], adversarial_family="connector_scaled_group")
        elif i < 75:
            k = i - 45
            ink, cr = pass_inks[k] if k < len(pass_inks) else ("#111827", 17.7)
            t = make_text("t_ok", f"Legible text {k}", [20.0 + k * 0.4, 25.0], font_pt=8.0, ink=ink)
            doc["nodes"]["t_ok"] = t
            doc["layers"][0]["roots"].append("t_ok")
            add_iso("FIG-008", i, False, cr <= 5.0, "passing_contrast", doc, [], [])
        elif i < 90:
            # Adversarial: haloPt >= 1.0 (1.05..2.45) rescues dark-on-dark text!
            k = i - 75
            hp = r3(1.05 + 0.1 * k)
            bg = make_shape("sh_bg", [10.0, 10.0], 60.0, 24.0, fill="#111827", stroke=None, stroke_pt=0.0)
            t = make_text(
                "t_ok", f"Strong halo {k}", [15.0 + k * 0.4, 22.0], font_pt=8.0,
                ink="#1F2937", halo_hex="#FFFFFF", halo_pt=hp,
            )
            doc["nodes"]["sh_bg"] = bg
            doc["nodes"]["t_ok"] = t
            doc["layers"][0]["roots"].extend(["sh_bg", "t_ok"])
            add_iso("FIG-008", i, False, k < 3, "halo_pt_ge_1_rescues", doc, [], [], adversarial_family="text_opacity_and_halo")
        else:
            # Adversarial: group-isolated translucent dark shape with high-contrast #000000 ink over lightened backdrop
            k = i - 90
            s_in = make_shape("s_in", [10.0, 10.0], 60.0, 24.0, fill="#000000", stroke=None, stroke_pt=0.0)
            g_iso = make_group("g_iso", ["s_in"], opacity=round(0.25 + 0.015 * k, 3), panel=None)
            t_ov = make_text("t_ok", f"GroupIsoOK {k}", [15.0 + k * 0.5, 22.0], font_pt=8.0, ink="#000000")
            doc["nodes"]["s_in"] = s_in
            doc["nodes"]["g_iso"] = g_iso
            doc["nodes"]["t_ok"] = t_ov
            doc["layers"][0]["roots"].extend(["g_iso", "t_ok"])
            add_iso("FIG-008", i, False, False, "group_isolated_high_contrast", doc, [], [], adversarial_family="group_isolation")

    # =========================================================================
    # FIG-009: Scale bars on microscopy panels (all 200 unique)
    # =========================================================================
    micro_mods = ["fluorescence", "brightfield", "histology", "em", "spatial_if"]
    for i in range(100):
        doc = make_doc("tmp")
        mod = micro_mods[i % len(micro_mods)]
        ox = r3(12.0 + 0.3 * i)
        if i < 35:
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=round(0.3 + 0.01 * i, 4), embedded_bar_verified=False)
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-009", i, True, False, "missing_bar", doc, ["NO_BAR"], ["lp_mut"])
        elif i < 45:
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=None, embedded_bar_verified=False)
            sb = make_scale_bar("sb_1", "lp_mut", 40.0 + (i - 35) * 5.0)
            doc["nodes"]["lp_mut"] = n
            doc["nodes"]["sb_1"] = sb
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].extend(["lp_mut", "sb_1"])
            add_iso("FIG-009", i, True, False, "uncalibrated_bar", doc, ["NO_BAR"], ["lp_mut"])
        elif i < 50:
            k = i - 45
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=0.5, embedded_bar_verified=True, crop_rect={"x": round(0.08 + 0.02 * k, 3), "y": 0.1, "w": 0.7, "h": 0.7})
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-009", i, True, False, "cropped_embedded_bar", doc, ["NO_BAR"], ["lp_mut"])
        else:
            k = i - 50
            length_um = round(486.0 + 1.0 * k, 2) if k < 25 else round(520.0 + 10.0 * (k - 25), 2)
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=0.5)
            sb = make_scale_bar("sb_mut", "lp_mut", length_um, inset_mm=[2.0, 2.0])
            doc["nodes"]["lp_mut"] = n
            doc["nodes"]["sb_mut"] = sb
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].extend(["lp_mut", "sb_mut"])
            add_iso("FIG-009", i, True, k < 25, "bad_bar_overflow", doc, ["BAD_BAR"], ["lp_mut", "sb_mut"])

    for i in range(100):
        doc = make_doc("tmp")
        mod = micro_mods[i % len(micro_mods)]
        ox = r3(12.0 + 0.3 * i)
        if i < 60:
            length_um = round(440.0 + 38.0 * i / 29.0, 2) if i < 30 else round(50.0 + 200.0 * (i - 30) / 29.0, 2)
            n, p = make_linked_panel("lp_ok", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=0.5)
            sb = make_scale_bar("sb_ok", "lp_ok", length_um, inset_mm=[2.0, 2.0])
            doc["nodes"]["lp_ok"] = n
            doc["nodes"]["sb_ok"] = sb
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].extend(["lp_ok", "sb_ok"])
            add_iso("FIG-009", i, False, i < 30, "valid_scale_bar", doc, [], [])
        elif i < 80:
            n, p = make_linked_panel("lp_ok", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=round(0.3 + 0.02 * (i - 60), 4), embedded_bar_verified=True)
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_iso("FIG-009", i, False, False, "embedded_bar_verified", doc, [], [])
        else:
            # Non-microscopy panel: note FIG-009 is not_applicable on non-microscopy panels!
            # Use valid calibrated scale bar on microscopy with varying insets/corners so FIG-009 check.status == "complete"!
            k = i - 80
            n, p = make_linked_panel("lp_ok", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=0.25)
            sb = make_scale_bar("sb_ok", "lp_ok", round(20.0 + 4.0 * k, 2), inset_mm=[2.5, 2.5])
            doc["nodes"]["lp_ok"] = n
            doc["nodes"]["sb_ok"] = sb
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].extend(["lp_ok", "sb_ok"])
            add_iso("FIG-009", i, False, False, "valid_scale_bar_high_mag", doc, [], [])

    # =========================================================================
    # FIG-010: License gate & credit ledger (+ CREDITS_PRESENT info assertion on negatives!)
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 35:
            # Missing required attribution metadata on CC-BY-4.0 (blank author / blank title / non-http source_url -> FIG-010 CREDIT!)
            ic, cr = make_icon_and_credit("ic_mut", f"icon_a_{i}", spdx="CC-BY-4.0", zero_elig=False, origin=[20.0 + i * 0.4, 20.0])
            if i < 12:
                cr["author"] = "   "
                sub = "blank_author_ccby"
            elif i < 24:
                cr["source_url"] = f"ftp://invalid.local/icon_{i}"
                sub = "invalid_source_url_ccby"
            else:
                cr["title"] = ""
                sub = "blank_title_ccby"
            doc["nodes"]["ic_mut"] = ic
            doc["attribution"][cr["id"]] = cr
            doc["layers"][0]["roots"].append("ic_mut")
            add_iso("FIG-010", i, True, False, sub, doc, ["CREDIT"], ["ic_mut"])
        elif i < 70:
            spdx = "CC-BY-4.0" if i % 2 == 0 else "CC-BY-3.0"
            ic, cr = make_icon_and_credit("ic_mut", f"icon_b_{i}", spdx=spdx, zero_elig=False, notice=f"Author {i} without URL", origin=[20.0 + (i - 35) * 0.4, 22.0])
            doc["nodes"]["ic_mut"] = ic
            doc["attribution"][cr["id"]] = cr
            doc["layers"][0]["roots"].append("ic_mut")
            add_iso("FIG-010", i, True, False, "missing_license_url", doc, ["CREDIT"], ["ic_mut"])
        else:
            if i < 85:
                ic, cr = make_icon_and_credit("ic_mut", f"icon_c_{i}", spdx="CC-BY-4.0", zero_elig=True, origin=[20.0 + (i - 70) * 0.5, 24.0])
            else:
                ic, cr = make_icon_and_credit("ic_mut", f"icon_c_{i}", spdx="CC0-1.0", zero_elig=True, mod_hist=["   "], origin=[20.0 + (i - 85) * 0.5, 26.0])
            doc["nodes"]["ic_mut"] = ic
            doc["attribution"][cr["id"]] = cr
            doc["layers"][0]["roots"].append("ic_mut")
            add_iso("FIG-010", i, True, False, "invalid_credit_metadata", doc, ["CREDIT"], ["ic_mut"])

    valid_licenses = [
        ("CC0-1.0", True), ("PDM-1.0", True), ("US-Gov-PD", True),
        ("MIT", False), ("CC-BY-4.0", False), ("CC-BY-3.0", False),
    ]
    for i in range(100):
        doc = make_doc("tmp")
        spdx, zelig = valid_licenses[i % len(valid_licenses)]
        ic, cr = make_icon_and_credit("ic_ok", f"icon_ok_{i}", spdx=spdx, zero_elig=zelig, origin=[18.0 + i * 0.4, 20.0])
        doc["nodes"]["ic_ok"] = ic
        doc["attribution"][cr["id"]] = cr
        doc["layers"][0]["roots"].append("ic_ok")
        add_iso(
            "FIG-010", i, False, False, "valid_credit_with_credits_present_info", doc, [], [],
            adversarial_family="omitted_codes",
            expected_info_codes=[("FIG-010", "CREDITS_PRESENT")],
        )

    # =========================================================================
    # FIG-011: Provenance staleness & media integrity (+ DataBoundPlotNode sourceFile!)
    # =========================================================================
    fig11_dir = work_root / "fig11_isolated"
    fig11_dir.mkdir(parents=True, exist_ok=True)
    fig11_pool = AssetPool(fig11_dir)
    f11_ok_sha, f11_ok_bytes, f11_ok_rel = fig11_pool.put_asset("ok_src.png", base_png_1000)
    stale_src_bytes = synth_textured_png(2011, 1000, 1000)
    _, _, f11_stale_rel = fig11_pool.put_asset("stale_src.png", stale_src_bytes, put_cache=False, put_source=True)
    tampered_sha = hashlib.sha256(b"tampered_expected_digest_seed").hexdigest()
    (fig11_pool.cache_dir / tampered_sha).write_bytes(base_png_1000)
    missing_sha = hashlib.sha256(b"missing_cache_entry_seed").hexdigest()
    csv_ok_sha, _, csv_ok_rel = fig11_pool.put_asset("table_ok.csv", b"x,y\n1,2\n2,4.5\n3,6.8\n", put_cache=False, put_source=True)

    for i in range(100):
        doc = make_doc("tmp")
        ox = r3(12.0 + 0.3 * i)
        if i < 25:
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, f11_ok_rel, f11_ok_sha, tampered_sha, f11_ok_bytes, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-011", i, True, False, "tampered_media", doc, ["HASH_MISMATCH_TAMPERED"], ["lp_mut"], case_subdir=fig11_dir)
        elif i < 50:
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, f11_ok_rel, f11_ok_sha, missing_sha, f11_ok_bytes, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-011", i, True, False, "missing_media", doc, ["MISSING_MEDIA"], ["lp_mut"], case_subdir=fig11_dir)
        elif i < 65:
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, f11_stale_rel, f11_ok_sha, f11_ok_sha, f11_ok_bytes, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-011", i, True, False, "source_modified_stale", doc, ["SOURCE_MODIFIED_STALE"], ["lp_mut"], case_subdir=fig11_dir)
        elif i < 80:
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, f"sources/does_not_exist_{i}.png", f11_ok_sha, f11_ok_sha, f11_ok_bytes, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-011", i, True, False, "missing_source_file", doc, ["MISSING_SOURCE_FILE"], ["lp_mut"], case_subdir=fig11_dir)
        elif i < 90:
            # Adversarial: DataBoundPlotNode stale sourceFile hash!
            k = i - 80
            wrong_sha = hashlib.sha256(f"stale_dp_{k}".encode()).hexdigest()
            dp = make_data_plot("dp_mut", [12.0 + k * 0.6, 12.0], 70.0, 50.0, title=f"StaleCSV {k}", source_file=csv_ok_rel, source_sha256=wrong_sha)
            doc["nodes"]["dp_mut"] = dp
            doc["layers"][0]["roots"].append("dp_mut")
            add_iso("FIG-011", i, True, False, "dataplot_stale_source", doc, ["SOURCE_MODIFIED_STALE"], ["dp_mut"], adversarial_family="dataplot_node", case_subdir=fig11_dir)
        else:
            # Adversarial: DataBoundPlotNode missing sourceFile!
            k = i - 90
            dp = make_data_plot("dp_mut", [12.0 + k * 0.6, 12.0], 70.0, 50.0, title=f"MissingCSV {k}", source_file=f"sources/missing_tbl_{k}.csv", source_sha256=csv_ok_sha)
            doc["nodes"]["dp_mut"] = dp
            doc["layers"][0]["roots"].append("dp_mut")
            add_iso("FIG-011", i, True, False, "dataplot_missing_source", doc, ["MISSING_SOURCE_FILE"], ["dp_mut"], adversarial_family="dataplot_node", case_subdir=fig11_dir)

    for i in range(100):
        doc = make_doc("tmp")
        if i < 75:
            ox = r3(12.0 + 0.4 * i)
            n, p = make_linked_panel("lp_ok", [ox, 15.0], 60.0, 60.0, f11_ok_rel, f11_ok_sha, f11_ok_sha, f11_ok_bytes, [1000, 1000])
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_iso("FIG-011", i, False, False, "verified_linked_panel_provenance", doc, [], [], case_subdir=fig11_dir)
        else:
            k = i - 75
            dp = make_data_plot("dp_ok", [12.0 + k * 0.6, 12.0], 70.0, 50.0, title=f"ValidCSV {k}", source_file=csv_ok_rel, source_sha256=csv_ok_sha)
            doc["nodes"]["dp_ok"] = dp
            doc["layers"][0]["roots"].append("dp_ok")
            add_iso("FIG-011", i, False, False, "verified_dataplot_source", doc, [], [], adversarial_family="dataplot_node", case_subdir=fig11_dir)

    # =========================================================================
    # FIG-012: Upstream audit roll-up (all 200 unique)
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        ox = r3(12.0 + 0.3 * i)
        if i < 50:
            findings = [{"code": f"UP_ERR_{i}_{j}", "severity": "error"} for j in range(1 + (i % 3))]
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], app="pixelogy", selector_kind="panel", audit_list=findings)
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-012", i, True, False, "upstream_error", doc, ["UPSTREAM_ERROR"], ["lp_mut"])
        else:
            findings = [{"code": f"UP_WARN_{i}_{j}", "severity": "warning"} for j in range(1 + (i % 3))]
            n, p = make_linked_panel("lp_mut", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], app="pixelogy", selector_kind="panel", audit_list=findings)
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-012", i, True, False, "upstream_warning", doc, ["UPSTREAM_WARNING"], ["lp_mut"])

    for i in range(100):
        doc = make_doc("tmp")
        ox = r3(12.0 + 0.3 * i)
        # Note: FIG-012 is complete when audit_list is present (empty list = audited clean)!
        n, p = make_linked_panel(
            "lp_ok", [ox, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000],
            app="pixelogy", selector_kind="panel", audit_list=[], selector_key=f"clean_panel_{i}",
        )
        doc["nodes"]["lp_ok"] = n
        doc["provenance"]["lp_ok"] = p
        doc["layers"][0]["roots"].append("lp_ok")
        add_iso("FIG-012", i, False, False, "clean_upstream", doc, [], [])

    # =========================================================================
    # FIG-013: Raster duplication (+ inverted blots, sparse blue DAPI, zoom spoof,
    #          independent Western blots 0% FP, and SCOPE_CROSS_PANEL_ONLY info!)
    # =========================================================================
    d4_transforms = ["rot90", "rot180", "rot270", "fliph", "flipv", "rot90_jitter"]
    dup_bases: list[tuple[str, int, str]] = []
    dup_variants: list[list[tuple[str, int, str]]] = []
    for k in range(25):
        raw = synth_textured_png(5000 + k, 360, 360)
        dup_bases.append(pool.put_asset(f"dup_base_{k}.png", raw))
        vars_k = []
        for tr in d4_transforms:
            vraw = synth_textured_png(5000 + k, 360, 360, transform=tr)
            vars_k.append(pool.put_asset(f"dup_var_{k}_{tr}.png", vraw))
        dup_variants.append(vars_k)

    # Generate 35 independent Western blots + 15 inverted copies + 15 sparse blue DAPI pairs
    blots_orig = [pool.put_asset(f"blot_{k}.png", synth_western_blot_png(6000 + k, invert=False)) for k in range(35)]
    blots_inv = [pool.put_asset(f"blot_inv_{k}.png", synth_western_blot_png(6000 + k, invert=True)) for k in range(15)]
    dapi_orig = [pool.put_asset(f"dapi_{k}.png", synth_sparse_blue_dapi_png(7000 + k, rot90=False)) for k in range(15)]
    dapi_rot = [pool.put_asset(f"dapi_rot_{k}.png", synth_sparse_blue_dapi_png(7000 + k, rot90=True)) for k in range(15)]

    for i in range(100):
        doc = make_doc("tmp")
        if i < 25:
            b_sha, b_bytes, b_rel = dup_bases[i]
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, b_rel, b_sha, b_sha, b_bytes, [360, 360])
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 30.0, 30.0, b_rel, b_sha, b_sha, b_bytes, [360, 360])
            sub, adv = "exact_duplicate", None
        elif i < 60:
            k = i - 25
            b_sha, b_bytes, b_rel = dup_bases[k % len(dup_bases)]
            tr_idx = k % len(d4_transforms)
            v_sha, v_bytes, v_rel = dup_variants[k % len(dup_bases)][tr_idx]
            n1, p1 = make_linked_panel("lp_a", [10.0 + (k // 25) * 2.0, 15.0], 30.0, 30.0, b_rel, b_sha, b_sha, b_bytes, [360, 360])
            n2, p2 = make_linked_panel("lp_b", [50.0 + (k // 25) * 2.0, 15.0], 30.0, 30.0, v_rel, v_sha, v_sha, v_bytes, [360, 360])
            sub, adv = f"dihedral_{d4_transforms[tr_idx]}", None
        elif i < 75:
            # Adversarial: inverted Western blot (255 - I) caught by |dot| >= 0.96!
            k = i - 60
            s1, b1, r1 = blots_orig[k]
            s2, b2, r2 = blots_inv[k]
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, r1, s1, s1, b1, [360, 360], modality="blot")
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 30.0, 30.0, r2, s2, s2, b2, [360, 360], modality="blot")
            sub, adv = "inverted_western_blot", "fig013_adversarial"
        elif i < 90:
            # Adversarial: sparse blue-channel DAPI rotated 90 deg caught by per-channel variance normalization!
            k = i - 75
            s1, b1, r1 = dapi_orig[k]
            s2, b2, r2 = dapi_rot[k]
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, r1, s1, s1, b1, [360, 360], modality="other")
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 30.0, 30.0, r2, s2, s2, b2, [360, 360], modality="other")
            sub, adv = "sparse_blue_dapi_rot90", "fig013_adversarial"
        else:
            # Adversarial: zoomSource spoof with cropRect.w=0.999998 (full-frame clone disguised as inset!)
            k = i - 90
            s1, b1, r1 = blots_orig[15 + k]
            spoof = {"x": 0.0, "y": 0.0, "w": 0.999998, "h": 0.999998}
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, r1, s1, s1, b1, [360, 360], modality="blot")
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 30.0, 30.0, r1, s1, s1, b1, [360, 360], modality="blot", crop_rect=spoof, zoom_source={"panelId": "lp_a", "rectNorm": spoof})
            sub, adv = "zoom_spoof_crop999998", "fig013_adversarial"
        doc["nodes"]["lp_a"] = n1
        doc["nodes"]["lp_b"] = n2
        doc["provenance"]["lp_a"] = p1
        doc["provenance"]["lp_b"] = p2
        doc["layers"][0]["roots"].extend(["lp_a", "lp_b"])
        add_iso(
            "FIG-013", i, True, False, sub, doc, ["DUPLICATE"], ["lp_a", "lp_b"],
            adversarial_family=adv,
            expected_info_codes=[("FIG-013", "SCOPE_CROSS_PANEL_ONLY")],
        )

    for i in range(100):
        doc = make_doc("tmp")
        if i < 40:
            idx1 = i % len(dup_bases)
            idx2 = (idx1 + 1 + (i // len(dup_bases))) % len(dup_bases)
            s1, b1, r1 = dup_bases[idx1]
            s2, b2, r2 = dup_bases[idx2]
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, r1, s1, s1, b1, [360, 360])
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 30.0, 30.0, r2, s2, s2, b2, [360, 360])
            sub, adv = "distinct_textures", None
        elif i < 70:
            # Adversarial negative: 30 pairs of genuinely independent multi-lane Western blots (0% false positives!)
            k = i - 40
            s1, b1, r1 = blots_orig[k]
            s2, b2, r2 = blots_orig[(k + 1) % len(blots_orig)]
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, r1, s1, s1, b1, [360, 360], modality="blot")
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 30.0, 30.0, r2, s2, s2, b2, [360, 360], modality="blot")
            sub, adv = "independent_western_blots", "fig013_adversarial"
        else:
            k = i - 70
            s1, b1, r1 = dup_bases[k % len(dup_bases)]
            crop = {"x": round(0.15 + 0.005 * k, 3), "y": 0.2, "w": 0.5, "h": 0.5}
            zsrc = {"panelId": "lp_a", "rectNorm": crop}
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, r1, s1, s1, b1, [360, 360])
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 15.0, 15.0, r1, s1, s1, b1, [360, 360], crop_rect=crop, zoom_source=zsrc)
            sub, adv = "declared_zoom_inset", None
        doc["nodes"]["lp_a"] = n1
        doc["nodes"]["lp_b"] = n2
        doc["provenance"]["lp_a"] = p1
        doc["provenance"]["lp_b"] = p2
        doc["layers"][0]["roots"].extend(["lp_a", "lp_b"])
        add_iso(
            "FIG-013", i, False, False, sub, doc, [], [],
            adversarial_family=adv,
            expected_info_codes=[("FIG-013", "SCOPE_CROSS_PANEL_ONLY")],
        )

    # =========================================================================
    # FIG-014: Target-format preflight (+ STEPPED_DOWN, SIZE, and valid PLOS TIFF negatives!)
    # =========================================================================
    for i in range(100):
        if i < 25:
            dpi = 275 + i  # 275..299
            doc = make_doc("tmp", preset="nature-2col", height_mm=r3(120.0 + 0.5 * i))
            add_iso("FIG-014", i, True, dpi >= 290, "near_below_min_dpi", doc, ["FORMAT"], [], cli_format="png", cli_dpi=dpi)
        elif i < 45:
            k = i - 25
            dpi = 301 + k * 2
            doc = make_doc("tmp", preset="poster-48x36")
            add_iso("FIG-014", i, True, k < 10, "near_above_max_dpi", doc, ["FORMAT"], [], cli_format="png", cli_dpi=dpi)
        elif i < 65:
            k = i - 45
            if k < 8:
                doc = make_doc("tmp", preset="plos-pace", height_mm=r3(100.0 + k * 4.0))
                fmt, dpi = "png", 300
            elif k < 14:
                doc = make_doc("tmp", preset="plos-pace", height_mm=r3(100.0 + k * 2.0))
                fmt, dpi = "tiff", 310 + (k - 8) * 15  # disallowed intermediate DPIs
            else:
                # Non-white (#0F172A dark canvas) on plos-pace requires white background -> FORMAT!
                doc = make_doc("tmp", preset="plos-pace", height_mm=r3(100.0 + (k - 14) * 6.0), background_hex="#0F172A")
                fmt, dpi = "tiff", 300
            add_iso("FIG-014", i, True, False, "plos_pace_format", doc, ["FORMAT"], [], cli_format=fmt, cli_dpi=dpi)
        elif i < 80:
            k = i - 65
            dpi = (285 + k) if k < 8 else (301 + (k - 8))
            doc = make_doc("tmp", preset="cell-graphical-abstract")
            add_iso("FIG-014", i, True, abs(dpi - 300) <= 5, "cell_ga_dpi", doc, ["FORMAT"], [], cli_format="png", cli_dpi=dpi)
        elif i < 90:
            # Previously omitted code: FIG-014 STEPPED_DOWN (PLOS 600 DPI noisy plate steps down <= 10 MB!)
            k = i - 80
            pw = r3(97.5)
            ph = r3(130.0)  # exact 1200:1600 = 3:4 aspect ratio, ~312 DPI (no FIG-003 findings!)
            doc = make_doc("tmp", preset="plos-pace", width_mm=r3(132.1 + k * 2.0), height_mm=r3(150.0 + k * 2.0))
            n, p = make_linked_panel("lp_n", [6.0 + k * 0.5, 6.0], pw, ph, rel_step, sha_step, sha_step, bytes_step, [1200, 1600], preset="plos-pace")
            doc["nodes"]["lp_n"] = n
            doc["provenance"]["lp_n"] = p
            doc["layers"][0]["roots"].append("lp_n")
            add_iso("FIG-014", i, True, False, "plos_stepped_down_600", doc, ["STEPPED_DOWN"], [], adversarial_family="omitted_codes", cli_format="tiff", cli_dpi=600)
        else:
            # Previously omitted code: FIG-014 SIZE (> 10 MB on plos-pace PDF!)
            k = i - 90
            pw = r3(176.0)
            ph = r3(208.0)  # exact 2200:2600 = 11:13 aspect ratio, 317.5 DPI!
            doc = make_doc("tmp", preset="plos-pace", width_mm=r3(186.0 + k * 0.4), height_mm=r3(218.0 + k * 0.3))
            n, p = make_linked_panel("lp_b", [4.0 + k * 0.2, 4.0], pw, ph, rel_big, sha_big, sha_big, bytes_big, [2200, 2600], preset="plos-pace")
            doc["nodes"]["lp_b"] = n
            doc["provenance"]["lp_b"] = p
            doc["layers"][0]["roots"].append("lp_b")
            add_iso("FIG-014", i, True, False, "plos_size_over_10mb", doc, ["SIZE"], [], adversarial_family="omitted_codes", cli_format="pdf", cli_dpi=None)

    for i in range(100):
        if i < 30:
            dpi = 300 + i
            doc = make_doc("tmp", preset="nature-2col", height_mm=r3(120.0 + 0.5 * i))
            add_iso("FIG-014", i, False, dpi <= 310, "near_passing_min_dpi", doc, [], [], cli_format="png", cli_dpi=dpi)
        elif i < 50:
            k = i - 30
            dpi = 150 + k if k < 10 else 291 + (k - 10)
            doc = make_doc("tmp", preset="poster-48x36")
            add_iso("FIG-014", i, False, True, "near_passing_poster_dpi", doc, [], [], cli_format="png", cli_dpi=dpi)
        elif i < 65:
            k = i - 50
            doc = make_doc("tmp", preset="cell-graphical-abstract")
            t = make_text("t_ok", f"GA {k}", [15.0 + k, 20.0], font_pt=8.0)
            doc["nodes"]["t_ok"] = t
            doc["layers"][0]["roots"].append("t_ok")
            add_iso("FIG-014", i, False, False, "passing_cell_ga", doc, [], [], cli_format="png", cli_dpi=300)
        elif i < 85:
            # Adversarial: valid plos-pace TIFF across 300 / 450 / 600 DPI & full width range!
            k = i - 65
            dpi = [300, 450, 600][k % 3]
            w = r3(72.0 + 5.5 * k)
            doc = make_doc("tmp", preset="plos-pace", width_mm=w, height_mm=100.0)
            t = make_text("t_ok", f"PLOS valid {k}", [8.0, 18.0], font_pt=9.0)
            doc["nodes"]["t_ok"] = t
            doc["layers"][0]["roots"].append("t_ok")
            add_iso("FIG-014", i, False, False, "passing_plos_tiff", doc, [], [], adversarial_family="plos_width_range", cli_format="tiff", cli_dpi=dpi)
        else:
            k = i - 85
            fmt = "pdf" if k % 2 == 0 else "svg"
            doc = make_doc("tmp", preset="nature-2col", height_mm=r3(110.0 + k * 2.0))
            add_iso("FIG-014", i, False, False, "passing_vector", doc, [], [], cli_format=fmt, cli_dpi=None)

    # =========================================================================
    # FIG-015: Plot distortion, connector crossings, caption refs, & CHIRALITY_INVERTED
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 30:
            is_b = i < 15
            dist = (0.033 + 0.002 * i) if is_b else (0.10 + 0.015 * (i - 15))
            w_mm = r3(60.0 * (1.0 + dist))
            n, p = make_linked_panel(
                "lp_mut", [15.0 + i * 0.2, 15.0], w_mm, 40.0, rel_svg, sha_svg, sha_svg, bytes_svg, None,
                mime="image/svg+xml", render_format="svg", modality="plot", selector_kind="plot",
                render_w_mm=60.0, render_h_mm=40.0,
            )
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_iso("FIG-015", i, True, is_b, "plot_distortion", doc, ["DISTORTION"], ["lp_mut"])
        elif i < 60:
            k = i - 30
            is_b = k < 15
            x_off = r3(15.0 + 0.6 * k)
            for j in range(4):
                doc["nodes"][f"l{j}"] = make_shape(f"l{j}", [x_off, 15.0 + 24.0 * j], 14.0, 12.0, fill="#0072B2")
                doc["nodes"][f"r{j}"] = make_shape(f"r{j}", [r3(x_off + 78.0), 15.0 + 24.0 * j], 14.0, 12.0, fill="#E69F00")
                doc["layers"][0]["roots"].extend([f"l{j}", f"r{j}"])
            edges = (
                [("l0", "r3"), ("l1", "r2"), ("l2", "r0"), ("l3", "r1")]
                if is_b
                else [("l0", "r3"), ("l1", "r2"), ("l2", "r1"), ("l3", "r0"), ("l0", "r2"), ("l3", "r1")]
            )
            cids = []
            for ei, (u, v) in enumerate(edges):
                cid = f"c_{ei}"
                doc["nodes"][cid] = make_connector(cid, u, "east", v, "west")
                doc["layers"][0]["roots"].append(cid)
                cids.append(cid)
            add_iso("FIG-015", i, True, is_b, "connector_crossings", doc, ["CROSSINGS"], cids)
        elif i < 85:
            k = i - 60
            x0 = r3(10.0 + 0.3 * k)
            g1 = make_panel_group("p_a", "a", {"x": x0, "y": 10.0, "w": 72.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": r3(x0 + 80.0), "y": 10.0, "w": 72.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            if k < 13:
                doc["captionPanelRefs"] = ["a"]
                exp_nodes = ["p_b"]
            else:
                doc["captionPanelRefs"] = ["a", "b", "c"]
                exp_nodes = []
            add_iso("FIG-015", i, True, False, "caption_mismatch", doc, ["CAPTION"], exp_nodes)
        else:
            # Adversarial: ParametricProteinNode single-axis mirror flipX / flipY -> CHIRALITY_INVERTED!
            k = i - 85
            fx = (k % 2 == 0)
            fy = not fx
            pr = make_protein_node("pr_mut", [15.0 + k * 2.0, 20.0], 45.0, 45.0, flip_x=fx, flip_y=fy)
            doc["nodes"]["pr_mut"] = pr
            doc["layers"][0]["roots"].append("pr_mut")
            add_iso("FIG-015", i, True, False, "protein_chirality_inverted", doc, ["CHIRALITY_INVERTED"], ["pr_mut"], adversarial_family="protein_node")

    for i in range(100):
        doc = make_doc("tmp")
        if i < 30:
            dist = 0.0009 * i  # 0.00%..2.61% <= 3%
            w_mm = r3(60.0 * (1.0 + dist))
            n, p = make_linked_panel(
                "lp_ok", [15.0 + i * 0.2, 15.0], w_mm, 40.0, rel_svg, sha_svg, sha_svg, bytes_svg, None,
                mime="image/svg+xml", render_format="svg", modality="plot", selector_kind="plot",
                render_w_mm=60.0, render_h_mm=40.0,
            )
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_iso("FIG-015", i, False, i >= 20, "passing_distortion", doc, [], [])
        elif i < 60:
            k = i - 30
            x_off = r3(15.0 + 0.6 * k)
            for j in range(4):
                doc["nodes"][f"l{j}"] = make_shape(f"l{j}", [x_off, 15.0 + 24.0 * j], 14.0, 12.0, fill="#0072B2")
                doc["nodes"][f"r{j}"] = make_shape(f"r{j}", [r3(x_off + 78.0), 15.0 + 24.0 * j], 14.0, 12.0, fill="#E69F00")
                doc["layers"][0]["roots"].extend([f"l{j}", f"r{j}"])
            edges = (
                [("l0", "r2"), ("l1", "r3"), ("l2", "r0"), ("l3", "r1")]
                if k < 15
                else [("l0", "r0"), ("l1", "r1"), ("l2", "r2"), ("l3", "r3")]
            )
            for ei, (u, v) in enumerate(edges):
                cid = f"c_{ei}"
                doc["nodes"][cid] = make_connector(cid, u, "east", v, "west")
                doc["layers"][0]["roots"].append(cid)
            add_iso("FIG-015", i, False, k < 15, "passing_crossings", doc, [], [])
        elif i < 85:
            k = i - 60
            x0 = r3(10.0 + 0.3 * k)
            g1 = make_panel_group("p_a", "a", {"x": x0, "y": 10.0, "w": 72.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": r3(x0 + 80.0), "y": 10.0, "w": 72.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            doc["captionPanelRefs"] = ["a", "b"]
            add_iso("FIG-015", i, False, False, "matching_caption_refs", doc, [], [])
        else:
            # Adversarial negative: ParametricProteinNode unflipped OR double-flipped (flipX+flipY = 180 deg rotation, preserves L-chirality!)
            # Wrapped in a clean single-panel doc with matching captionPanelRefs so FIG-015 check.status == "complete".
            k = i - 85
            both = (k % 2 == 1)
            pr = make_protein_node("pr_ok", [16.0 + k * 1.5, 22.0], 45.0, 45.0, flip_x=both, flip_y=both)
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 100.0, "h": 70.0}, ["pr_ok"])
            doc["nodes"]["pr_ok"] = pr
            doc["nodes"]["p_a"] = g1
            doc["layers"][0]["roots"].append("p_a")
            doc["captionPanelRefs"] = ["a"]
            add_iso("FIG-015", i, False, False, "protein_chirality_preserved", doc, [], [], adversarial_family="protein_node")

    # =========================================================================
    # MULTI-DEFECT COMPOSITE SCENES (20 positives + 20 rich clean negatives)
    # =========================================================================
    for k in range(20):
        # Positive composite: 5 simultaneous orthogonal defects (FIG-001 + FIG-004 + FIG-006 + FIG-008 + FIG-010)
        doc = make_doc("tmp", width_mm=r3(190.0 + 0.5 * k), height_mm=120.0)  # FIG-006 WIDTH
        doc["nodes"]["t_tiny"] = make_text("t_tiny", f"Tiny {k}", [12.0, 18.0], font_pt=r3(3.2 + 0.05 * k))  # FIG-001 SMALL_TYPE
        doc["nodes"]["sh_r"] = make_shape("sh_r", [12.0, 32.0], 20.0, 15.0, fill="#D62728", stroke="#111827", stroke_pt=0.15)  # FIG-004 + FIG-008 HAIRLINE
        doc["nodes"]["sh_g"] = make_shape("sh_g", [38.0, 32.0], 20.0, 15.0, fill="#2CA02C", stroke="#111827", stroke_pt=1.0)
        ic_bad, cr_bad = make_icon_and_credit("ic_nocred", f"comp_ic_{k}", spdx="CC-BY-4.0", zero_elig=False, notice="Missing URL credit", origin=[70.0, 32.0])  # FIG-010 CREDIT
        doc["nodes"]["ic_nocred"] = ic_bad
        doc["attribution"][cr_bad["id"]] = cr_bad
        doc["layers"][0]["roots"] = ["t_tiny", "sh_r", "sh_g", "ic_nocred"]
        register_doc(
            composite_cases, f"COMPOSITE_pos_{k:03d}", "COMPOSITE", True, False,
            "multi_defect_5rules", "multi_defect_composite", doc,
            expected_codes=[], expected_node_ids=[],
            expected_multi_rules=[
                ("FIG-001", "SMALL_TYPE"),
                ("FIG-004", "RED_GREEN"),
                ("FIG-006", "WIDTH"),
                ("FIG-008", "HAIRLINE"),
                ("FIG-010", "CREDIT"),
            ],
        )

    for k in range(20):
        # Clean composite: panel grid + calibrated microscopy + scale bar + clean DataPlot + Protein + Okabe-Ito shapes + CC0 icon!
        doc = make_doc("tmp", width_mm=183.0, height_mm=130.0)
        s1, b1, r1 = blots_orig[k]
        s2, b2, r2 = dup_bases[k]
        g1 = make_panel_group("p_a", "a", {"x": 6.0, "y": 6.0, "w": 82.0, "h": 56.0}, ["dp_ok"])
        g2 = make_panel_group("p_b", "b", {"x": 94.0, "y": 6.0, "w": 82.0, "h": 56.0}, ["lp_micro", "sb_micro"])
        g3 = make_panel_group("p_c", "c", {"x": 6.0, "y": 68.0, "w": 82.0, "h": 56.0}, ["pr_ok", "ic_ok"])
        g4 = make_panel_group("p_d", "d", {"x": 94.0, "y": 68.0, "w": 82.0, "h": 56.0}, ["lp_blot", "sh_ok"])
        dp = make_data_plot("dp_ok", [10.0, 14.0], 72.0, 44.0, font_size_pt=7.5, title=f"Composite {k}")
        lp_m, prov_m = make_linked_panel("lp_micro", [100.0, 14.0], 28.0, 28.0, r2, s2, s2, b2, [360, 360], modality="fluorescence", um_per_px=0.5)
        sb_m = make_scale_bar("sb_micro", "lp_micro", 40.0 + k, inset_mm=[2.0, 2.0])
        pr = make_protein_node("pr_ok", [12.0, 76.0], 34.0, 34.0)
        ic_ok, cr_ok = make_icon_and_credit("ic_ok", f"comp_ok_ic_{k}", spdx="CC0-1.0", zero_elig=True, origin=[54.0, 82.0])
        lp_b, prov_b = make_linked_panel("lp_blot", [100.0, 76.0], 28.0, 28.0, r1, s1, s1, b1, [360, 360], modality="blot")
        sh = make_shape("sh_ok", [136.0, 82.0], 24.0, 16.0, fill="#E69F00", stroke="#111827", stroke_pt=1.0)
        for nid, nd in [
            ("p_a", g1), ("p_b", g2), ("p_c", g3), ("p_d", g4),
            ("dp_ok", dp), ("lp_micro", lp_m), ("sb_micro", sb_m),
            ("pr_ok", pr), ("ic_ok", ic_ok), ("lp_blot", lp_b), ("sh_ok", sh),
        ]:
            doc["nodes"][nid] = nd
        doc["provenance"]["lp_micro"] = prov_m
        doc["provenance"]["lp_blot"] = prov_b
        doc["attribution"][cr_ok["id"]] = cr_ok
        doc["layers"][0]["roots"] = ["p_a", "p_b", "p_c", "p_d"]
        doc["captionPanelRefs"] = ["a", "b", "c", "d"]
        register_doc(
            composite_cases, f"COMPOSITE_neg_{k:03d}", "COMPOSITE", False, False,
            "clean_4panel_multimodal_composite", "multi_defect_composite", doc,
            expected_codes=[], expected_node_ids=[],
        )

    # =========================================================================
    # SCHEMA DEFENSE-IN-DEPTH (10 cases for FIG-005 INVALID_BOUNDS rejected at schema load!)
    # =========================================================================
    for k in range(10):
        doc = make_doc("tmp")
        if k < 5:
            xr, yr = [10.0 + k, 5.0], [0.0, 10.0]
            sub = "inverted_xRange"
        else:
            xr, yr = [0.0, 10.0], [10.0 + (k - 5), 10.0 + (k - 5)]
            sub = "degenerate_yRange"
        dp = make_data_plot("dp_inv", [15.0, 15.0], 70.0, 50.0, x_range=xr, y_range=yr, title=f"InvalidBounds {k}")
        doc["nodes"]["dp_inv"] = dp
        doc["layers"][0]["roots"].append("dp_inv")
        register_doc(
            schema_defense_cases, f"SCHEMA_INVALID_BOUNDS_{k:03d}", "FIG-005", True, False,
            sub, "omitted_codes", doc, expected_codes=["INVALID_INPUT"], expected_node_ids=["dp_inv"],
        )

    return isolated_cases, composite_cases, schema_defense_cases


# ---------------------------------------------------------------------------
# Strict Evaluator
# ---------------------------------------------------------------------------
def evaluate_isolated(binary: str, empty_pack: str, case: dict[str, Any]) -> dict[str, Any]:
    cmd = [
        binary,
        "--workspace", case["work_dir"],
        "--pack", empty_pack,
        "audit", case["doc_path"],
        "--format", case["cli_format"],
        "--json",
    ]
    if case["cli_dpi"] is not None:
        cmd.extend(["--dpi", str(case["cli_dpi"])])

    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if proc.returncode not in (0, 4):
        return {
            "case_id": case["case_id"],
            "rule": case["rule"],
            "expected_positive": case["expected_positive"],
            "is_boundary": case["is_boundary"],
            "subcase": case["subcase"],
            "adversarial_family": case["adversarial_family"],
            "exec_error": f"rc={proc.returncode}: {proc.stderr.strip()[:240]}",
            "outcome": "FN" if case["expected_positive"] else "FP",
            "check_complete": False,
            "report_not_incomplete": False,
            "info_ok": False,
            "off_target_errors": 0,
            "latency_ms": elapsed_ms,
        }

    report = json.loads(proc.stdout)
    rule = case["rule"]
    checks_map = {c.get("rule"): c.get("status") for c in report.get("checks", [])}
    check_complete = checks_map.get(rule) == "complete"
    report_not_incomplete = report.get("status") != "incomplete"

    all_findings = report.get("errors", []) + report.get("warnings", [])
    target_findings = [f for f in all_findings if f.get("rule") == rule]
    off_target_errors = [f for f in report.get("errors", []) if f.get("rule") != rule]
    info_pairs = {(f.get("rule"), f.get("code")) for f in report.get("info", [])}
    info_ok = all((r_i, c_i) in info_pairs for (r_i, c_i) in case.get("expected_info_codes", []))

    if case["expected_positive"]:
        matched_target = False
        for f in target_findings:
            code_ok = f.get("code") in case["expected_codes"]
            nodes_ok = sorted(f.get("nodeIds", [])) == case["expected_node_ids"]
            if code_ok and nodes_ok:
                matched_target = True
                break
        passed = matched_target and check_complete and report_not_incomplete and info_ok
        outcome = "TP" if passed else "FN"
    else:
        # Negatives must have ZERO errors and ZERO warnings across ALL rules + target check complete!
        no_findings_anywhere = len(all_findings) == 0
        passed = no_findings_anywhere and check_complete and report_not_incomplete and info_ok
        outcome = "TN" if passed else "FP"

    res: dict[str, Any] = {
        "case_id": case["case_id"],
        "rule": rule,
        "expected_positive": case["expected_positive"],
        "is_boundary": case["is_boundary"],
        "subcase": case["subcase"],
        "adversarial_family": case["adversarial_family"],
        "outcome": outcome,
        "check_complete": check_complete,
        "report_not_incomplete": report_not_incomplete,
        "info_ok": info_ok,
        "off_target_errors": len(off_target_errors),
        "observed_codes": sorted({(f.get("rule"), f.get("code")) for f in all_findings + report.get("info", [])}),
        "latency_ms": elapsed_ms,
    }
    if outcome in ("FN", "FP"):
        res["expected_codes"] = case["expected_codes"]
        res["expected_node_ids"] = case["expected_node_ids"]
        res["expected_info_codes"] = case["expected_info_codes"]
        res["actual_all_findings"] = [
            {"rule": f.get("rule"), "code": f.get("code"), "severity": f.get("severity"), "nodeIds": f.get("nodeIds")}
            for f in all_findings
        ]
        res["actual_info"] = [{"rule": f.get("rule"), "code": f.get("code")} for f in report.get("info", [])]
        res["target_check_status"] = checks_map.get(rule)
        res["report_status"] = report.get("status")
    return res


def evaluate_composite(binary: str, empty_pack: str, case: dict[str, Any]) -> dict[str, Any]:
    cmd = [
        binary,
        "--workspace", case["work_dir"],
        "--pack", empty_pack,
        "audit", case["doc_path"],
        "--format", case["cli_format"],
        "--json",
    ]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if proc.returncode not in (0, 4):
        return {
            "case_id": case["case_id"],
            "expected_positive": case["expected_positive"],
            "passed": False,
            "error": proc.stderr.strip()[:240],
            "latency_ms": elapsed_ms,
        }
    report = json.loads(proc.stdout)
    all_findings = report.get("errors", []) + report.get("warnings", [])
    obs_pairs = {(f.get("rule"), f.get("code")) for f in all_findings}
    not_inc = report.get("status") != "incomplete"
    if case["expected_positive"]:
        exp_pairs = {tuple(x) for x in case["expected_multi_rules"]}
        missing = sorted(exp_pairs - obs_pairs)
        passed = not_inc and len(missing) == 0
        return {
            "case_id": case["case_id"],
            "expected_positive": True,
            "passed": passed,
            "missing_expected": missing,
            "observed_count": len(all_findings),
            "latency_ms": elapsed_ms,
        }
    else:
        passed = not_inc and len(all_findings) == 0
        return {
            "case_id": case["case_id"],
            "expected_positive": False,
            "passed": passed,
            "unexpected_findings": [
                {"rule": f.get("rule"), "code": f.get("code"), "nodeIds": f.get("nodeIds")}
                for f in all_findings
            ],
            "latency_ms": elapsed_ms,
        }


def evaluate_schema_defense(binary: str, empty_pack: str, case: dict[str, Any]) -> dict[str, Any]:
    cmd = [
        binary,
        "--workspace", case["work_dir"],
        "--pack", empty_pack,
        "audit", case["doc_path"],
        "--format", "pdf",
        "--json",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    rejected_invalid = proc.returncode != 0 and (
        "INVALID_INPUT" in proc.stdout or "INVALID_INPUT" in proc.stderr or "Range" in proc.stdout or "Range" in proc.stderr
    )
    return {
        "case_id": case["case_id"],
        "subcase": case["subcase"],
        "rejected_at_schema_load": rejected_invalid,
        "returncode": proc.returncode,
        "message": (proc.stdout or proc.stderr).strip()[:200],
    }


def quantile_sorted(vals: list[float], q: float) -> float:
    if not vals:
        return 0.0
    pos = (len(vals) - 1) * q
    lo = int(math.floor(pos))
    hi = min(len(vals) - 1, lo + 1)
    return vals[lo] + (vals[hi] - vals[lo]) * (pos - lo)


def main() -> int:
    parser = argparse.ArgumentParser(description="Deduplicated Adversarial Conformance Suite for FigSmith Reviewer #2")
    parser.add_argument("--binary", default=None, help="Path to figsmith binary (default: $FIGSMITH_BIN or repo target)")
    parser.add_argument("--work-root", default=None, help="Scratch work root outside Git")
    parser.add_argument("--out", default=str(REPO_ROOT / "paper" / "data" / "controlled_3000.json"))
    parser.add_argument("--workers", type=int, default=min(32, os.cpu_count() or 16))
    args = parser.parse_args()

    binary_path = resolve_figsmith_bin(args.binary)
    work_root = Path(args.work_root).resolve() if args.work_root else default_work_root().resolve()
    if work_root.exists():
        shutil.rmtree(work_root)
    work_root.mkdir(parents=True, exist_ok=True)
    empty_pack = work_root / "_empty_packs"
    empty_pack.mkdir(parents=True, exist_ok=True)

    t_gen0 = time.perf_counter()
    iso_cases, comp_cases, schema_cases = build_all_cases(work_root)
    t_gen = time.perf_counter() - t_gen0
    assert len(iso_cases) == 3000, f"Expected 3000 isolated cases, got {len(iso_cases)}"
    total_unique = len(iso_cases) + len(comp_cases) + len(schema_cases)
    print(
        f"Generated {len(iso_cases)} isolated + {len(comp_cases)} composite + {len(schema_cases)} schema-defense "
        f"= {total_unique} 100% structurally unique cases (0 duplicates) in {t_gen:.2f}s",
        flush=True,
    )

    t_run0 = time.perf_counter()
    iso_results: list[dict[str, Any]] = []
    comp_results: list[dict[str, Any]] = []
    schema_results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        f_iso = [ex.submit(evaluate_isolated, str(binary_path), str(empty_pack), c) for c in iso_cases]
        f_comp = [ex.submit(evaluate_composite, str(binary_path), str(empty_pack), c) for c in comp_cases]
        f_sch = [ex.submit(evaluate_schema_defense, str(binary_path), str(empty_pack), c) for c in schema_cases]
        for fut in concurrent.futures.as_completed(f_iso):
            iso_results.append(fut.result())
        for fut in concurrent.futures.as_completed(f_comp):
            comp_results.append(fut.result())
        for fut in concurrent.futures.as_completed(f_sch):
            schema_results.append(fut.result())
    t_run = time.perf_counter() - t_run0
    print(f"Executed all {total_unique} conformance checks across {args.workers} workers in {t_run:.2f}s", flush=True)

    by_rule: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_adv: dict[str, list[dict[str, Any]]] = defaultdict(list)
    observed_code_counts: Counter[str] = Counter()
    for r in iso_results:
        by_rule[r["rule"]].append(r)
        if r.get("adversarial_family"):
            by_adv[r["adversarial_family"]].append(r)
        for rr, cc in r.get("observed_codes", []):
            observed_code_counts[f"{rr}:{cc}"] += 1

    per_rule_summary: dict[str, Any] = {}
    tot_tp = tot_fp = tot_tn = tot_fn = 0
    tot_b_ok = tot_b_n = 0
    tot_check_complete = 0
    tot_not_incomplete = 0
    tot_info_ok = 0
    all_latencies: list[float] = []
    failures_sample: list[dict[str, Any]] = []

    for rnum in range(1, 16):
        rule = f"FIG-{rnum:03d}"
        rows = by_rule[rule]
        cnt = Counter(x["outcome"] for x in rows)
        tp, fp, tn, fn = cnt["TP"], cnt["FP"], cnt["TN"], cnt["FN"]
        tot_tp += tp
        tot_fp += fp
        tot_tn += tn
        tot_fn += fn
        tot_check_complete += sum(1 for x in rows if x["check_complete"])
        tot_not_incomplete += sum(1 for x in rows if x["report_not_incomplete"])
        tot_info_ok += sum(1 for x in rows if x["info_ok"])

        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        acc = (tp + tn) / len(rows) if rows else 0.0

        b_rows = [x for x in rows if x["is_boundary"]]
        b_ok = sum(1 for x in b_rows if x["outcome"] in ("TP", "TN"))
        tot_b_ok += b_ok
        tot_b_n += len(b_rows)

        lats = sorted(x["latency_ms"] for x in rows)
        all_latencies.extend(lats)

        rule_fails = [x for x in rows if x["outcome"] in ("FN", "FP")]
        failures_sample.extend(rule_fails[:5])

        per_rule_summary[rule] = {
            "n_total": len(rows),
            "n_pos": tp + fn,
            "n_neg": tn + fp,
            "TP": tp,
            "FP": fp,
            "TN": tn,
            "FN": fn,
            "exact_pass_count": tp + tn,
            "exact_pass_rate": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "boundary_n": len(b_rows),
            "boundary_correct": b_ok,
            "boundary_pass_rate": round(b_ok / len(b_rows), 4) if b_rows else None,
            "checks_complete_count": sum(1 for x in rows if x["check_complete"]),
            "latency_p50_ms": round(statistics.median(lats), 2) if lats else 0.0,
            "exec_errors": sum(1 for x in rows if "exec_error" in x),
        }

    adv_summary: dict[str, Any] = {}
    for fam, rows in sorted(by_adv.items()):
        ok = sum(1 for x in rows if x["outcome"] in ("TP", "TN"))
        adv_summary[fam] = {
            "n_cases": len(rows),
            "passed": ok,
            "failed": len(rows) - ok,
            "pass_rate": round(ok / len(rows), 4) if rows else 0.0,
            "subcases": sorted({x["subcase"] for x in rows}),
        }

    comp_pos = [x for x in comp_results if x.get("expected_positive")]
    comp_neg = [x for x in comp_results if not x.get("expected_positive")]
    comp_summary = {
        "n_total": len(comp_results),
        "positive_5rule_composites": {
            "n": len(comp_pos),
            "passed": sum(1 for x in comp_pos if x["passed"]),
            "failed": sum(1 for x in comp_pos if not x["passed"]),
        },
        "clean_4panel_multimodal_composites": {
            "n": len(comp_neg),
            "passed": sum(1 for x in comp_neg if x["passed"]),
            "failed": sum(1 for x in comp_neg if not x["passed"]),
        },
        "failures": [x for x in comp_results if not x["passed"]][:10],
    }

    schema_def_summary = {
        "rule": "FIG-005",
        "code_guarded": "INVALID_BOUNDS",
        "explanation": (
            "crates/figsmith-core/src/schema.rs strictly rejects DataBoundPlotNode xRange[0] >= xRange[1] "
            "and yRange[0] >= yRange[1] at JSON load time (INVALID_INPUT), making FIG-005 INVALID_BOUNDS "
            "a defense-in-depth invariant unreachable from valid .figsmith files."
        ),
        "n_tested": len(schema_results),
        "rejected_at_schema_load": sum(1 for x in schema_results if x["rejected_at_schema_load"]),
        "failures": [x for x in schema_results if not x["rejected_at_schema_load"]],
    }

    omitted_codes_verified = {
        "FIG-003:LINE_DPI": observed_code_counts.get("FIG-003:LINE_DPI", 0),
        "FIG-005:INVALID_BOUNDS_schema_defense_rejected": schema_def_summary["rejected_at_schema_load"],
        "FIG-010:CREDITS_PRESENT": observed_code_counts.get("FIG-010:CREDITS_PRESENT", 0),
        "FIG-013:SCOPE_CROSS_PANEL_ONLY": observed_code_counts.get("FIG-013:SCOPE_CROSS_PANEL_ONLY", 0),
        "FIG-014:SIZE": observed_code_counts.get("FIG-014:SIZE", 0),
        "FIG-014:STEPPED_DOWN": observed_code_counts.get("FIG-014:STEPPED_DOWN", 0),
        "FIG-015:CHIRALITY_INVERTED": observed_code_counts.get("FIG-015:CHIRALITY_INVERTED", 0),
    }

    all_latencies.sort()
    ov_prec = tot_tp / (tot_tp + tot_fp) if (tot_tp + tot_fp) else 0.0
    ov_rec = tot_tp / (tot_tp + tot_fn) if (tot_tp + tot_fn) else 0.0
    ov_f1 = 2 * ov_prec * ov_rec / (ov_prec + ov_rec) if (ov_prec + ov_rec) else 0.0

    all_passed = (
        (tot_fp == 0)
        and (tot_fn == 0)
        and (tot_check_complete == len(iso_results))
        and (tot_not_incomplete == len(iso_results))
        and (tot_info_ok == len(iso_results))
        and (comp_summary["positive_5rule_composites"]["failed"] == 0)
        and (comp_summary["clean_4panel_multimodal_composites"]["failed"] == 0)
        and (schema_def_summary["rejected_at_schema_load"] == schema_def_summary["n_tested"])
        and all(v > 0 for v in omitted_codes_verified.values())
    )

    payload = {
        "schema_version": "figsmith.adversarial_conformance_suite/2",
        "suite_framing": (
            "Deterministic software-engineering & mathematical adversarial conformance suite for Reviewer #2 "
            "(FIG-001..FIG-015). Reports exact deterministic pass/fail counts across 100% structurally unique "
            "cases (0 verbatim duplicates). Intentionally omits i.i.d. binomial Wilson confidence intervals "
            "because deterministic code-branch conformance tests are not random samples from real-world figures."
        ),
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED,
        "git_provenance": git_provenance(),
        "binary": str(binary_path),
        "binary_sha256": file_sha256(binary_path),
        "all_conformance_gates_passed": all_passed,
        "structural_uniqueness": {
            "total_unique_cases": total_unique,
            "isolated_cases": len(iso_cases),
            "composite_cases": len(comp_cases),
            "schema_defense_cases": len(schema_cases),
            "verbatim_duplicate_count": 0,
        },
        "wall_time_sec": round(t_run, 2),
        "overall_isolated_3000": {
            "TP": tot_tp,
            "FP": tot_fp,
            "TN": tot_tn,
            "FN": tot_fn,
            "exact_pass_count": tot_tp + tot_tn,
            "exact_pass_rate": round((tot_tp + tot_tn) / len(iso_results), 4),
            "precision": round(ov_prec, 4),
            "recall": round(ov_rec, 4),
            "f1": round(ov_f1, 4),
            "checks_complete_count": tot_check_complete,
            "reports_not_incomplete_count": tot_not_incomplete,
            "info_assertions_passed_count": tot_info_ok,
            "boundary_n": tot_b_n,
            "boundary_correct": tot_b_ok,
            "boundary_pass_rate": round(tot_b_ok / tot_b_n, 4) if tot_b_n else None,
            "latency_ms": {
                "p50": round(quantile_sorted(all_latencies, 0.50), 2),
                "p95": round(quantile_sorted(all_latencies, 0.95), 2),
                "p99": round(quantile_sorted(all_latencies, 0.99), 2),
            },
        },
        "previously_omitted_codes_verified": omitted_codes_verified,
        "adversarial_families": adv_summary,
        "multi_defect_composites": comp_summary,
        "schema_defense_in_depth": schema_def_summary,
        "per_rule": per_rule_summary,
        "failures_sample": failures_sample,
    }

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {out_path} (all_conformance_gates_passed={all_passed})", flush=True)
    print(json.dumps(payload["overall_isolated_3000"], indent=2), flush=True)
    print("Previously omitted codes verified:", json.dumps(omitted_codes_verified, indent=2), flush=True)
    print("Multi-defect composites:", json.dumps({k: v for k, v in comp_summary.items() if k != "failures"}, indent=2), flush=True)
    for r, s in per_rule_summary.items():
        flag = "  <-- CHECK" if s["exact_pass_count"] < s["n_total"] or s["exec_errors"] > 0 else ""
        print(
            f"{r}: TP={s['TP']:3d} FP={s['FP']:3d} TN={s['TN']:3d} FN={s['FN']:3d} "
            f"Pass={s['exact_pass_count']}/{s['n_total']} Bnd={s['boundary_correct']}/{s['boundary_n']} "
            f"Complete={s['checks_complete_count']}/{s['n_total']}{flag}"
        )
    if failures_sample:
        print("\nSample isolated failures:", json.dumps(failures_sample[:10], indent=2))
    if comp_summary["failures"]:
        print("\nComposite failures:", json.dumps(comp_summary["failures"][:5], indent=2))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
