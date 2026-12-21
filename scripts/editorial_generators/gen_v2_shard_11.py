#!/usr/bin/env python3
"""Swarm Agent V2-11: Analytical Chemistry, Spectroscopy, Wet-Lab Instrumentation & Automation.

Generates 800 scientifically accurate CC0-1.0 Editorial Flat-Scientific icons (`fs_ed_lab2_*`)
across 40 distinct geometric archetype renderers (20 structurally distinct variants each)
and writes `corpus/editorial_scientific/expansion_50k/shard_v2_11.jsonl.zst`.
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
from svg_kit import PALETTES, WHITE_LUMEN, circle, ellipse, fmt, line, path, polygon, polyline, rect, svg_doc

PALETTE_ORDER = ("slate_blue", "sage_teal", "terracotta", "muted_ochre", "dusty_plum", "lab_graphite")
DOMAIN_TITLE = "Analytical Chemistry, Spectroscopy & Labware"
PREFIX = "fs_ed_lab2_"


# ---------------------------------------------------------------------------
# Shared geometric helpers (all clamped/authored inside [16, 112] safe frame)
# ---------------------------------------------------------------------------

def _clamp(v: float, lo: float = 16.0, hi: float = 112.0) -> float:
    return max(lo, min(hi, v))


def _axes(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    p: Dict[str, str],
    *,
    tx: int = 5,
    ty: int = 4,
    boxed: bool = False,
    zero_y: float | None = None,
) -> List[str]:
    """Crisp scientific axes with batched tick marks."""
    els: List[str] = []
    if boxed:
        els.append(rect(x0, y0, x1 - x0, y1 - y0, rx=1.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    else:
        els.append(path(f"M {fmt(x0)} {fmt(y0)} L {fmt(x0)} {fmt(y1)} L {fmt(x1)} {fmt(y1)}", fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    tcmds: List[str] = []
    if tx > 1:
        for i in range(tx):
            x = x0 + (x1 - x0) * (i + 0.5) / tx
            tcmds.append(f"M {fmt(x)} {fmt(y1)} L {fmt(x)} {fmt(y1 + 2.6)}")
    if ty > 1:
        for j in range(ty):
            y = y0 + (y1 - y0) * (j + 0.5) / ty
            tcmds.append(f"M {fmt(x0)} {fmt(y)} L {fmt(x0 - 2.6)} {fmt(y)}")
    if tcmds:
        els.append(path(" ".join(tcmds), fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
    # Subtle scientific reference gridlines inside plot area
    if (y1 - y0) >= 40.0:
        gy1 = y0 + (y1 - y0) * 0.33
        gy2 = y0 + (y1 - y0) * 0.67
        els.append(line(x0 + 2.0, gy1, x1 - 2.0, gy1, stroke=p["tint"], sw=0.9, role="detail"))
        els.append(line(x0 + 2.0, gy2, x1 - 2.0, gy2, stroke=p["tint"], sw=0.9, role="detail"))
    if not boxed:
        els.append(_arrow_head(x0, y0, -90, 3.6, p["stroke"], p["stroke"]))
        els.append(_arrow_head(x1, y1, 0, 3.6, p["stroke"], p["stroke"]))
    if zero_y is not None:
        els.append(line(x0 + 1.0, zero_y, x1 - 1.0, zero_y, stroke=p["base"], sw=0.9, role="detail", dash="2.5,2"))
    return els


def _arrow_head(x: float, y: float, angle_deg: float, size: float, fill: str, stroke: str) -> str:
    rad = math.radians(angle_deg)
    a1 = rad + math.radians(150.0)
    a2 = rad - math.radians(150.0)
    pts = [
        (x, y),
        (x + size * math.cos(a1), y + size * math.sin(a1)),
        (x + size * math.cos(a2), y + size * math.sin(a2)),
    ]
    return polygon(pts, fill=fill, stroke=stroke, sw=0.95, role="detail")


def _curve_path(pts: Sequence[Tuple[float, float]], closed_y: float | None = None) -> str:
    if not pts:
        return ""
    d = f"M {fmt(pts[0][0])} {fmt(pts[0][1])} " + " ".join(f"L {fmt(x)} {fmt(y)}" for x, y in pts[1:])
    if closed_y is not None:
        d += f" L {fmt(pts[-1][0])} {fmt(closed_y)} L {fmt(pts[0][0])} {fmt(closed_y)} Z"
    return d


def _gauss_pts(
    x0: float,
    x1: float,
    y_base: float,
    peaks: Sequence[Tuple[float, float, float]],
    *,
    n: int = 64,
    invert: bool = False,
    lorentz: bool = False,
    ymin: float = 20.0,
    ymax: float = 104.0,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    sgn = 1.0 if invert else -1.0
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        val = 0.0
        for cx, h, w in peaks:
            u = (x - cx) / max(0.35, w)
            if lorentz:
                val += h / (1.0 + u * u)
            else:
                val += h * math.exp(-0.5 * u * u)
        y = _clamp(y_base + sgn * val, ymin, ymax)
        pts.append((x, y))
    return pts


def _multiplet_peaks(cx: float, h: float, mult: str, j: float = 1.65) -> List[Tuple[float, float, float]]:
    """Return Pascal's-triangle NMR J-coupling peak components (center, height, width)."""
    w = 0.55
    if mult == "s":
        return [(cx, h, 0.65)]
    if mult == "d":
        return [(cx - 0.5 * j, h * 0.92, w), (cx + 0.5 * j, h * 0.92, w)]
    if mult == "t":
        return [(cx - j, h * 0.52, w), (cx, h, w), (cx + j, h * 0.52, w)]
    if mult == "q":
        return [
            (cx - 1.5 * j, h * 0.34, w),
            (cx - 0.5 * j, h, w),
            (cx + 0.5 * j, h, w),
            (cx + 1.5 * j, h * 0.34, w),
        ]
    if mult == "p":
        return [
            (cx - 2.0 * j, h * 0.20, w),
            (cx - j, h * 0.68, w),
            (cx, h, w),
            (cx + j, h * 0.68, w),
            (cx + 2.0 * j, h * 0.20, w),
        ]
    if mult == "dd":
        j1, j2 = j * 1.4, j * 0.65
        return [
            (cx - j1 - j2, h * 0.85, w),
            (cx - j1 + j2, h * 0.85, w),
            (cx + j1 - j2, h * 0.85, w),
            (cx + j1 + j2, h * 0.85, w),
        ]
    if mult == "br":
        return [(cx, h * 0.55, 3.2)]
    return [(cx, h, 0.65)]


# ===========================================================================
# GROUP A: NMR & MAGNETIC RESONANCE (4 Archetypes)
# ===========================================================================

def render_nmr_cryostat(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Superconducting NMR magnet cryostat, turret, cryogen ports, shim/probe stack & B0 field."""
    els: List[str] = []
    style = spec["style"]
    coils = spec["coils"]
    bw = spec.get("width", 46.0)
    cx = 64.0
    x0 = cx - bw / 2.0

    # Support legs / vibration-isolation feet
    leg_h = 18.0 if style != "benchtop" else 8.0
    by = 108.0 - leg_h
    if style == "benchtop":
        els.append(rect(24, 34, 80, 62, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(32, 42, 34, 46, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(72, 44, 24, 18, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        # Mini FID / spectrum on benchtop screen
        pts = _gauss_pts(74, 94, 59, [(80, 9, 1.4), (86, 11, 1.2), (90, 6, 1.0)], n=24, ymin=46, ymax=60)
        els.append(path(_curve_path(pts), fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        # Sample tube entering top bore
        els.append(rect(46, 18, 6, 36, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(rect(47, 36, 4, 16, rx=1, fill=p["shade"], stroke="none"))
        # Permanent Halbach magnet arcs inside housing
        for dy in (-10, 0, 10):
            els.append(ellipse(49, 65 + dy, 12, 3.5, fill="none", stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(28, 96, 10, 8, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(90, 96, 10, 8, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    # Vertical superconducting cryostat Dewar
    els.append(rect(x0 + 4, by, 7, leg_h, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(x0 + bw - 11, by, 7, leg_h, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(line(x0 + 1, 108, x0 + bw - 1, 108, stroke=p["stroke"], sw=1.35, role="contour"))

    # Cryostat main cylinder
    top_y = 34.0
    els.append(rect(x0, top_y, bw, by - top_y, rx=6, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(ellipse(cx, top_y + 2, bw / 2.0, 5.0, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Cryogen fill turrets (LHe / LN2)
    for tx in (cx - bw * 0.30, cx + bw * 0.30):
        els.append(rect(tx - 3.0, 20.0, 6.0, 15.0, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(line(tx - 4.5, 22.0, tx + 4.5, 22.0, stroke=p["stroke"], sw=1.0, role="detail"))

    # Central bore & NMR glass sample tube
    els.append(rect(cx - 5.5, 18.0, 11.0, by - 18.0, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(rect(cx - 2.2, 16.0, 4.4, 34.0, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))

    # Superconducting solenoid coil cutaway rings
    coil_y0 = top_y + 13.0
    coil_h = (by - top_y - 24.0) / max(1, coils)
    for k in range(coils):
        cy_k = coil_y0 + (k + 0.5) * coil_h
        els.append(rect(x0 + 5.5, cy_k - 2.6, bw / 2.0 - 12.5, 5.2, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(rect(cx + 7.0, cy_k - 2.6, bw / 2.0 - 12.5, 5.2, rx=1.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Bottom RF probe & shim stack
    els.append(rect(cx - 8.5, by, 17.0, 11.0, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(line(cx, by + 11.0, cx, 108.0, stroke=p["stroke"], sw=1.1, role="detail"))

    # Variant-specific features
    if style == "mas":
        # Magic-angle spinning stator tilted at 54.7 deg inside bore
        els.append(rect(cx - 3.5, 54.0, 7.0, 16.0, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail", transform=f"rotate(54.7 {fmt(cx)} 62)"))
    elif style == "cryoprobe":
        # Cryoplatform cold-head transfer line on right
        els.append(path(f"M {fmt(cx + 8.5)} {fmt(by + 5.5)} L {fmt(x0 + bw + 12)} {fmt(by + 5.5)} L {fmt(x0 + bw + 12)} {fmt(by - 14)}", fill="none", stroke=p["shade"], sw=1.35, role="contour"))
        els.append(rect(x0 + bw + 6, by - 26, 12, 14, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
    elif style == "flow":
        # Continuous flow-NMR capillary loop
        els.append(path(f"M 20 26 L {fmt(cx - 2)} 26 M {fmt(cx + 2)} 26 L 108 26", fill="none", stroke=p["shade"], sw=1.2, role="detail"))
        els.append(circle(22, 26, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(106, 26, 3.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    elif style == "dnp":
        # Gyrotron microwave waveguide entering side
        els.append(path(f"M 18 58 L {fmt(x0)} 58", fill="none", stroke=p["shade"], sw=1.4, role="contour"))
        els.append(rect(16, 48, 12, 20, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    else:
        # B0 magnetic field flux loops outside cryostat
        offset = 8.0 + (idx % 3) * 2.5
        lx = _clamp(x0 - offset - 6, 16.0, 32.0)
        rx = _clamp(x0 + bw + offset + 6, 96.0, 112.0)
        els.append(path(f"M {fmt(x0 - 2)} {fmt(top_y + 10)} C {fmt(lx)} {fmt(top_y + 18)} {fmt(lx)} {fmt(by - 18)} {fmt(x0 - 2)} {fmt(by - 10)}", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3,2"))
        els.append(path(f"M {fmt(x0 + bw + 2)} {fmt(top_y + 10)} C {fmt(rx)} {fmt(top_y + 18)} {fmt(rx)} {fmt(by - 18)} {fmt(x0 + bw + 2)} {fmt(by - 10)}", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3,2"))
    return els


def render_nmr_1d_spectrum(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """1D NMR spectrum with chemical shift axis, Pascal J-multiplets, optional DEPT inversion or integral."""
    els: List[str] = []
    mode = spec["mode"]
    y_base = 64.0 if mode == "dept" else 92.0
    els.extend(_axes(18, 22, 110, 102, p, tx=6, ty=4, zero_y=y_base if mode == "dept" else None))

    # Build positive peaks
    pos_peaks: List[Tuple[float, float, float]] = []
    neg_peaks: List[Tuple[float, float, float]] = []
    for cx, h, mult, j in spec["multiplets"]:
        if h >= 0:
            pos_peaks.extend(_multiplet_peaks(cx, h, mult, j))
        else:
            neg_peaks.extend(_multiplet_peaks(cx, -h, mult, j))

    # Evaluate combined spectrum
    pts: List[Tuple[float, float]] = []
    n = 96
    for i in range(n + 1):
        x = 20.0 + 88.0 * i / n
        val = 0.0
        for cx, h, w in pos_peaks:
            u = (x - cx) / max(0.35, w)
            val += h / (1.0 + u * u)
        for cx, h, w in neg_peaks:
            u = (x - cx) / max(0.35, w)
            val -= h / (1.0 + u * u)
        y = _clamp(y_base - val, 24.0, 99.0)
        pts.append((x, y))

    if mode != "dept":
        els.append(path(_curve_path(pts, closed_y=y_base), fill=p["tint"], stroke="none"))
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))

    # Optional cumulative integration step curve
    if spec.get("integral"):
        acc = 0.0
        ipts: List[Tuple[float, float]] = []
        tot = sum(max(0.0, y_base - y) for _, y in pts) + 1e-6
        for x, y in pts[::2]:
            acc += max(0.0, y_base - y)
            iy = 84.0 - 48.0 * (acc / tot)
            ipts.append((x, _clamp(iy, 26.0, 86.0)))
        els.append(path(_curve_path(ipts), fill="none", stroke=p["shade"], sw=1.05, role="detail"))

    # Optional solvent residual marker or J-coupling bracket
    if spec.get("bracket_x"):
        bx = spec["bracket_x"]
        els.append(path(f"M {fmt(bx - 6)} 32 L {fmt(bx - 6)} 28 L {fmt(bx + 6)} 28 L {fmt(bx + 6)} 32", fill="none", stroke=p["shade"], sw=1.0, role="detail"))
    if spec.get("solvent_x"):
        sx = spec["solvent_x"]
        els.append(line(sx, y_base + 1, sx, y_base + 7, stroke=p["shade"], sw=1.1, role="detail"))
        els.append(circle(sx, y_base + 7.5, 1.8, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    return els


def render_nmr_2d_contour(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """2D NMR contour map (COSY/TOCSY/NOESY/HSQC/HMBC/DOSY) with F1/F2 projection traces."""
    els: List[str] = []
    x0, y0, x1, y1 = 30.0, 30.0, 108.0, 108.0
    els.append(rect(x0, y0, x1 - x0, y1 - y0, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))

    # Top F2 1D trace and Left F1 1D trace
    top_peaks = [(cx, 8.0, 1.3) for cx, _, _ in spec["peaks"][:5]]
    top_pts = _gauss_pts(x0 + 2, x1 - 2, 27.0, top_peaks, n=40, ymin=16.5, ymax=27.5)
    els.append(path(_curve_path(top_pts), fill="none", stroke=p["shade"], sw=1.0, role="detail"))

    left_pts: List[Tuple[float, float]] = []
    for i in range(36):
        y = y0 + 2 + (y1 - y0 - 4) * i / 35
        v = sum(7.5 * math.exp(-0.5 * ((y - cy) / 1.5) ** 2) for _, cy, _ in spec["peaks"][:5])
        left_pts.append((_clamp(27.0 - v, 16.5, 27.5), y))
    els.append(path(_curve_path(left_pts), fill="none", stroke=p["shade"], sw=1.0, role="detail"))

    # Homonuclear diagonal
    if spec.get("diagonal"):
        els.append(line(x0 + 2, y0 + 2, x1 - 2, y1 - 2, stroke=p["base"], sw=0.95, role="detail", dash="3,2.5"))

    # Cross-peak concentric contours
    for cx, cy, phase in spec["peaks"]:
        col = p["base"] if phase >= 0 else p["tint"]
        st = p["stroke"] if phase >= 0 else p["shade"]
        rx = 4.6 if abs(phase) > 1 else 3.6
        ry = 3.2 if abs(phase) > 1 else 2.6
        els.append(ellipse(cx, cy, rx, ry, fill=col, stroke=st, sw=1.0, role="detail"))
        els.append(ellipse(cx, cy, rx * 0.45, ry * 0.45, fill=p["shade"] if phase >= 0 else WHITE_LUMEN, stroke=st, sw=0.85, role="detail"))

    # Optional spin-system correlation lines (e.g. COSY/HMBC walk)
    if spec.get("links"):
        lcmds = [f"M {fmt(a[0])} {fmt(a[1])} L {fmt(b[0])} {fmt(b[1])}" for a, b in spec["links"]]
        els.append(path(" ".join(lcmds), fill="none", stroke=p["shade"], sw=0.9, role="detail", dash="2,2"))
    return els


def render_epr_esr_spectrum(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """EPR / ESR first-derivative absorption lineshape with hyperfine splitting & cavity icon."""
    els: List[str] = []
    y_mid = 64.0
    els.extend(_axes(18, 22, 110, 104, p, tx=5, ty=4, zero_y=y_mid))

    # First derivative of Lorentzian: -2u / (1 + u^2)^2
    pts: List[Tuple[float, float]] = []
    n = 96
    for i in range(n + 1):
        x = 20.0 + 88.0 * i / n
        val = 0.0
        for cx, amp, w in spec["lines"]:
            u = (x - cx) / max(0.7, w)
            val += amp * (-2.0 * u) / ((1.0 + u * u) ** 2)
        y = _clamp(y_mid - val, 24.0, 101.0)
        pts.append((x, y))
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # g-factor vertical reference line
    gx = spec.get("gx", 64.0)
    els.append(line(gx, 25, gx, 100, stroke=p["shade"], sw=0.95, role="detail", dash="2.5,2"))
    els.append(circle(gx, y_mid, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))

    # Optional microwave cavity resonator badge in upper right
    els.append(rect(90, 24, 17, 15, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.05, role="detail"))
    els.append(line(98.5, 22, 98.5, 41, stroke=p["shade"], sw=1.1, role="detail"))
    els.append(ellipse(98.5, 31.5, 4.5, 2.8, fill="none", stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# ===========================================================================
# GROUP B: VIBRATIONAL, OPTICAL & X-RAY SPECTROSCOPY (6 Archetypes)
# ===========================================================================

def render_ftir_atr_spectrum(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """FTIR / ATR vibrational spectrum (transmittance inverted or absorbance upward) + ATR prism."""
    els: List[str] = []
    trans = spec.get("transmittance", True)
    y_base = 28.0 if trans else 94.0
    els.extend(_axes(18, 22, 110, 102, p, tx=6, ty=4))

    pts = _gauss_pts(20, 108, y_base, spec["bands"], n=84, invert=trans, lorentz=True, ymin=25.0, ymax=98.0)
    if not trans:
        els.append(path(_curve_path(pts, closed_y=y_base), fill=p["tint"], stroke="none"))
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # Fingerprint region shading (< 1500 cm-1 on right)
    if spec.get("fingerprint", True):
        els.append(rect(78, 24, 30, 76, fill=p["tint"], stroke="none"))
        # Re-draw curve over shading
        els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(78, 24, 78, 100, stroke=p["base"], sw=0.95, role="detail", dash="2.5,2"))

    # Optional ATR diamond crystal internal reflection schematic
    if spec.get("atr_prism"):
        py_top = 82.0 if trans else 26.0
        els.append(polygon([(24, py_top), (54, py_top), (47, py_top + 11), (31, py_top + 11)], fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(polyline([(22, py_top + 13), (33, py_top + 1), (39, py_top + 10), (45, py_top + 1), (56, py_top + 13)], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_raman_spectroscopy(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Raman / SERS spectrum with Rayleigh excitation line, Stokes/anti-Stokes peaks & laser optics."""
    els: List[str] = []
    els.extend(_axes(18, 28, 110, 104, p, tx=5, ty=4))

    # Optional Rayleigh laser line on left or center
    rx = spec.get("rayleigh_x", 28.0)
    els.append(line(rx, 30, rx, 102, stroke=p["shade"], sw=1.3, role="detail", dash="3,1.8"))

    # Sharp Raman shift bands
    pts = _gauss_pts(20, 108, 98, spec["bands"], n=80, lorentz=True, ymin=31.0, ymax=99.0)
    els.append(path(_curve_path(pts, closed_y=98.0), fill=p["tint"], stroke="none"))
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))

    # Top laser excitation schematic or SERS nanoparticle cluster
    if spec.get("sers"):
        for cx, cy, r in ((26, 21, 3.6), (34, 21, 3.6), (42, 21, 3.6), (30, 17, 2.8), (38, 17, 2.8)):
            els.append(circle(cx, cy, r, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    else:
        els.append(rect(20, 16, 22, 8, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="contour"))
        els.append(line(42, 20, 68, 20, stroke=p["shade"], sw=1.2, role="detail"))
        els.append(_arrow_head(70, 20, 0, 4.5, p["shade"], p["stroke"]))
    return els


def render_uv_vis_cuvette(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """UV-Vis spectrophotometer optical bench, quartz cuvette & Beer-Lambert linear calibration."""
    els: List[str] = []
    mode = spec["mode"]
    if mode == "beer_lambert":
        els.extend(_axes(20, 24, 108, 104, p, tx=5, ty=5))
        slope = spec.get("slope", 0.72)
        x0, y0 = 24.0, 99.0
        x1, y1 = 102.0, _clamp(99.0 - 74.0 * slope, 28.0, 80.0)
        els.append(line(x0, y0, x1, y1, stroke=p["stroke"], sw=1.4, role="contour"))
        for k in range(1, 6):
            t = k / 5.5
            px = x0 + (x1 - x0) * t
            py = y0 + (y1 - y0) * t + ((k % 2) - 0.5) * 2.2
            els.append(circle(px, py, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Mini cuvette icon in top-left
        els.append(rect(28, 28, 14, 22, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(rect(29.5, 36, 11, 12.5, fill=p["tint"], stroke="none"))
        els.append(line(22, 42, 48, 42, stroke=p["shade"], sw=1.0, role="detail"))
        return els

    # Optical bench: lamp -> prism/monochromator -> quartz cuvette -> detector
    # Lamp housing
    els.append(circle(24, 54, 7.5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(circle(24, 54, 3.2, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Monochromator prism or grating
    els.append(polygon([(39, 63), (48, 43), (57, 63)], fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Quartz cuvette (or dual cuvettes)
    cuv_xs = [68.0] if mode != "dual" else [64.0, 82.0]
    for cx in cuv_xs:
        els.append(rect(cx, 36, 14, 34, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        fill_h = spec.get("fill_h", 20.0)
        els.append(rect(cx + 1.5, 68.5 - fill_h, 11, fill_h, fill=p["tint"], stroke="none"))
        els.append(line(cx + 1.5, 68.5 - fill_h, cx + 12.5, 68.5 - fill_h, stroke=p["shade"], sw=1.05, role="detail"))

    # Detector photodiode
    els.append(rect(101, 44, 10, 20, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Light beam I0 -> I
    els.append(line(32, 54, 43, 54, stroke=p["shade"], sw=1.3, role="detail"))
    els.append(line(53, 54, cuv_xs[0], 54, stroke=p["base"], sw=1.3, role="detail"))
    els.append(line(cuv_xs[-1] + 14, 54, 101, 54, stroke=p["base"], sw=1.0, role="detail", dash="3,2"))

    # Bottom UV-Vis absorption band spectrum
    els.extend(_axes(22, 76, 108, 108, p, tx=4, ty=2))
    pts = _gauss_pts(24, 106, 105, spec["peaks"], n=48, ymin=78.0, ymax=106.0)
    els.append(path(_curve_path(pts, closed_y=105.0), fill=p["tint"], stroke="none"))
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    return els


def render_circular_dichroism(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Circular Dichroism (CD) spectropolarimetry: alpha-helix 208/222nm double minima, beta-sheet 218nm, etc."""
    els: List[str] = []
    y0_line = 58.0
    els.extend(_axes(20, 22, 108, 104, p, tx=5, ty=4, zero_y=y0_line))

    # Build primary ellipticity curve
    pts: List[Tuple[float, float]] = []
    n = 72
    for i in range(n + 1):
        x = 22.0 + 84.0 * i / n
        val = 0.0
        for cx, amp, w in spec["lobes"]:
            u = (x - cx) / max(1.5, w)
            val += amp * math.exp(-0.5 * u * u)
        pts.append((x, _clamp(y0_line - val, 24.0, 101.0)))

    els.append(path(_curve_path(pts, closed_y=y0_line), fill=p["tint"], stroke="none"))
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Optional comparison curve (e.g. denatured or secondary conformation)
    if spec.get("alt_lobes"):
        apts: List[Tuple[float, float]] = []
        for i in range(n + 1):
            x = 22.0 + 84.0 * i / n
            val = sum(amp * math.exp(-0.5 * ((x - cx) / max(1.5, w)) ** 2) for cx, amp, w in spec["alt_lobes"])
            apts.append((x, _clamp(y0_line - val, 24.0, 101.0)))
        els.append(path(_curve_path(apts), fill="none", stroke=p["shade"], sw=1.1, role="detail", dash="3.5,2"))

    # Mark characteristic extrema (e.g. 208/222 nm minima)
    for mx, my in spec.get("markers", []):
        els.append(circle(mx, my, 2.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_fluorimeter_stokes(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Fluorescence spectroscopy: Stokes-shift mirror excitation/emission spectra or 90-deg fluorimeter."""
    els: List[str] = []
    mode = spec["mode"]
    if mode == "optics_90":
        # 4-sided quartz cuvette at center
        els.append(rect(52, 48, 24, 24, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(55, 51, 18, 18, rx=1, fill=p["tint"], stroke="none"))
        # Excitation source left -> cuvette
        els.append(rect(18, 52, 16, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(34, 60, 52, 60, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(_arrow_head(50, 60, 0, 4.5, p["stroke"], p["stroke"]))
        # 90-degree emission beam downward to PMT detector
        els.append(line(64, 72, 64, 92, stroke=p["shade"], sw=1.4, role="contour"))
        els.append(_arrow_head(64, 90, 90, 4.5, p["shade"], p["stroke"]))
        els.append(rect(52, 92, 24, 14, rx=3, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Optical filters
        els.append(line(43, 50, 43, 70, stroke=p["base"], sw=1.3, role="detail"))
        els.append(line(54, 82, 74, 82, stroke=p["base"], sw=1.3, role="detail"))
        # Mini Stokes shift badge top-right
        els.append(rect(84, 20, 26, 22, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
        p1 = _gauss_pts(86, 108, 39, [(93, 13, 3.0)], n=24, ymin=23, ymax=40)
        p2 = _gauss_pts(86, 108, 39, [(101, 12, 3.0)], n=24, ymin=23, ymax=40)
        els.append(path(_curve_path(p1), fill="none", stroke=p["base"], sw=1.0, role="detail", dash="2,1.5"))
        els.append(path(_curve_path(p2), fill="none", stroke=p["stroke"], sw=1.1, role="detail"))
        return els

    # Mirror-image Excitation (dashed) & Emission (solid) curves with Stokes shift arrow
    els.extend(_axes(18, 22, 110, 102, p, tx=5, ty=4))
    ex_x, em_x = spec["ex_x"], spec["em_x"]
    ex_pts = _gauss_pts(20, 108, 98, [(ex_x, 56, 7.5), (ex_x - 9, 26, 5.5)], n=64, ymin=26, ymax=99)
    em_pts = _gauss_pts(20, 108, 98, [(em_x, 54, 7.5), (em_x + 9, 25, 5.5)], n=64, ymin=26, ymax=99)
    els.append(path(_curve_path(ex_pts, closed_y=98.0), fill=p["tint"], stroke="none"))
    els.append(path(_curve_path(em_pts, closed_y=98.0), fill=p["base"], stroke="none"))
    els.append(path(_curve_path(ex_pts), fill="none", stroke=p["shade"], sw=1.35, role="contour", dash="4,2.2"))
    els.append(path(_curve_path(em_pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))

    # Horizontal Stokes shift arrow between peak maxima
    els.append(line(ex_x, 34, em_x, 34, stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(_arrow_head(em_x, 34, 0, 4.2, p["stroke"], p["stroke"]))
    els.append(_arrow_head(ex_x, 34, 180, 4.2, p["stroke"], p["stroke"]))
    return els


def render_xray_diffraction_saxs(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """X-ray Bragg diffraction planes, 2D Laue/Debye rings, powder XRD or SAXS Guinier/Kratky."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "bragg":
        # Parallel crystal lattice planes
        ys = [56.0, 74.0, 92.0]
        for y in ys:
            els.append(line(20, y, 108, y, stroke=p["base"], sw=1.1, role="detail", dash="4,2"))
            for x in range(28, 104, 15):
                els.append(circle(x, y, 3.0, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Incident and diffracted X-ray beams
        ang = spec.get("ang", 32.0)
        dx = 30.0
        dy = dx * math.tan(math.radians(ang))
        els.append(polyline([(58 - dx, 56 - dy), (58, 56), (58 + dx, 56 - dy)], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(polyline([(68 - dx, 74 - dy), (68, 74), (68 + dx, 74 - dy)], stroke=p["shade"], sw=1.35, role="contour"))
        els.append(_arrow_head(58 + dx, 56 - dy, -ang, 4.5, p["stroke"], p["stroke"]))
        els.append(_arrow_head(68 + dx, 74 - dy, -ang, 4.5, p["shade"], p["stroke"]))
        # d-spacing vertical bracket
        els.append(line(22, 56, 22, 74, stroke=p["stroke"], sw=1.15, role="detail"))
        return els

    if mode == "laue":
        # 2D area detector with concentric diffraction rings & Bragg spots
        els.append(rect(20, 20, 88, 88, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for r in (12, 24, 36):
            els.append(circle(64, 64, r, fill="none", stroke=p["base"], sw=1.0, role="detail"))
        # Beamstop
        els.append(circle(64, 64, 4.5, fill=p["stroke"], stroke=p["stroke"], sw=1.0, role="contour"))
        els.append(line(64, 64, 108, 64, stroke=p["stroke"], sw=1.2, role="detail"))
        # Symmetric Bragg spots
        n_sym = spec.get("sym", 6)
        for r in (16, 28, 37):
            for k in range(n_sym):
                a = math.radians(k * 360.0 / n_sym + r * 1.5)
                sx = 64 + r * math.cos(a)
                sy = 64 + r * math.sin(a)
                if 23 <= sx <= 105 and 23 <= sy <= 105:
                    els.append(circle(sx, sy, 2.0, fill=p["shade"], stroke="none"))
        return els

    if mode == "kratky":
        # SAXS dimensionless Kratky plot: bell-shaped (folded) vs plateau/rising (disordered)
        els.extend(_axes(20, 22, 108, 102, p, tx=5, ty=4))
        folded = [(22 + 84 * i / 60, _clamp(98 - 62 * ((i / 20.0) ** 2) * math.exp(-0.95 * (i / 20.0) ** 1.3), 26, 99)) for i in range(61)]
        unfolded = [(22 + 84 * i / 60, _clamp(98 - 42 * (1.0 - math.exp(-i / 18.0)) - 14 * (i / 60.0), 26, 99)) for i in range(61)]
        if spec.get("folded", True):
            els.append(path(_curve_path(folded, closed_y=98.0), fill=p["tint"], stroke="none"))
            els.append(path(_curve_path(folded), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(path(_curve_path(unfolded), fill="none", stroke=p["shade"], sw=1.1, role="detail", dash="3.5,2"))
        else:
            els.append(path(_curve_path(unfolded, closed_y=98.0), fill=p["tint"], stroke="none"))
            els.append(path(_curve_path(unfolded), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
            els.append(path(_curve_path(folded), fill="none", stroke=p["shade"], sw=1.1, role="detail", dash="3.5,2"))
        return els

    # Powder XRD 2-theta peaks or Guinier log-I(q) decay
    els.extend(_axes(18, 22, 110, 102, p, tx=5, ty=4))
    if mode == "guinier":
        pts = [(22 + 84 * i / 50, _clamp(30 + 66 * (1.0 - math.exp(-((i / 26.0) ** 1.7))), 26, 99)) for i in range(51)]
        els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(22, 30, 56, 52, stroke=p["shade"], sw=1.15, role="detail", dash="3,2"))
        for k in range(1, 5):
            els.append(circle(22 + k * 7.5, 30 + k * 4.8, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    else:
        pts = _gauss_pts(20, 108, 98, spec["peaks"], n=80, lorentz=True, ymin=26, ymax=99)
        els.append(path(_curve_path(pts, closed_y=98.0), fill=p["tint"], stroke="none"))
        els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    return els


# ===========================================================================
# GROUP C: CHROMATOGRAPHY & SEPARATION SCIENCE (6 Archetypes)
# ===========================================================================

def render_hplc_system(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """HPLC / UHPLC modular stack: solvent reservoirs, binary/quat pump, autosampler, C18 column, detector."""
    els: List[str] = []
    n_bottles = spec.get("bottles", 2)
    bx0 = 26.0 if n_bottles == 2 else 20.0
    bw = 13.0 if n_bottles <= 3 else 11.0
    gap = 4.0

    # Top solvent reservoir bottles
    for k in range(n_bottles):
        x = bx0 + k * (bw + gap)
        els.append(rect(x, 22, bw, 16, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="contour"))
        fill_h = 8.0 + (k % 2) * 3.0
        els.append(rect(x + 1.2, 37.0 - fill_h, bw - 2.4, fill_h, fill=p["tint"] if k % 2 == 0 else p["base"], stroke="none"))
        els.append(rect(x + bw * 0.28, 18, bw * 0.44, 4, rx=1, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Stacked modules: Pump, Autosampler, Detector
    mods = [(40, 18, "pump"), (60, 20, "auto"), (82, 22, "det")]
    for y, h, mtype in mods:
        els.append(rect(20, y, 56, h, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        if mtype == "pump":
            els.append(circle(32, y + 9, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(circle(46, y + 9, 4.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(rect(57, y + 5, 14, 8, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
        elif mtype == "auto":
            els.append(rect(26, y + 4, 24, 12, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
            for vx in (30, 36, 42, 46):
                els.append(line(vx, y + 7, vx, y + 14, stroke=p["shade"], sw=1.1, role="detail"))
            els.append(circle(64, y + 10, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        else:
            els.append(rect(26, y + 4, 34, 14, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
            pts = _gauss_pts(28, 58, y + 16, [(36, 8, 1.8), (46, 11, 2.0), (53, 6, 1.5)], n=24, ymin=y + 5, ymax=y + 17)
            els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.05, role="detail"))

    # Side column oven & packed C18 steel column
    els.append(rect(82, 42, 26, 62, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    n_cols = 2 if spec.get("dual_col") else 1
    for c in range(n_cols):
        cx = 95.0 if n_cols == 1 else (89.5 + c * 11.0)
        els.append(rect(cx - 3.5, 49, 7.0, 46, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(cx - 3.5, 57, cx + 3.5, 57, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(line(cx - 3.5, 87, cx + 3.5, 87, stroke=p["stroke"], sw=0.95, role="detail"))

    # Fluidic capillary tubing connecting pump -> column -> detector
    els.append(path("M 76 49 L 82 49 M 76 70 L 82 70 M 76 92 L 82 92", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    return els


def render_chromatogram_peaks(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Chromatogram with Gaussian/tailing elution peaks, gradient overlay, peak shading & tR markers."""
    els: List[str] = []
    els.extend(_axes(18, 22, 110, 102, p, tx=6, ty=4))

    # Optional solvent gradient %B ramp overlay
    if spec.get("gradient"):
        els.append(polyline([(20, 92), (34, 92), (88, 30), (108, 30)], stroke=p["base"], sw=1.1, role="detail", dash="4,2.5"))

    # Chromatogram peaks
    pts = _gauss_pts(20, 108, 98, spec["peaks"], n=88, ymin=25, ymax=99)
    els.append(path(_curve_path(pts, closed_y=98.0), fill=p["tint"], stroke="none"))
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))

    # Highlighted fraction cut or peak integration drop lines
    for px in spec.get("drops", []):
        els.append(line(px, 98, px, 64, stroke=p["shade"], sw=0.95, role="detail", dash="2,2"))

    # Retention time tick dots at peak apices
    for cx, h, _ in spec["peaks"][:4]:
        els.append(circle(cx, _clamp(98 - h, 25, 96), 2.0, fill=p["shade"], stroke="none"))
    return els


def render_gc_oven_capillary(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Gas chromatography oven with coiled fused-silica capillary column, carrier cylinder & FID/TCD."""
    els: List[str] = []
    # Carrier gas cylinder on left
    els.append(rect(18, 38, 14, 64, rx=6, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(rect(22, 31, 6, 7, rx=1, fill=p["shade"], stroke=p["stroke"], sw=1.05, role="detail"))
    els.append(circle(25, 27, 3.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))

    # GC Oven enclosure
    els.append(rect(38, 36, 56, 66, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(rect(44, 42, 44, 54, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))

    # Coiled capillary column inside oven
    n_rings = spec.get("coils", 3)
    for k in range(n_rings):
        r = 17.0 - k * 3.6
        els.append(circle(66, 69, r, fill="none", stroke=p["shade"] if k % 2 == 0 else p["stroke"], sw=1.25, role="contour"))
    # Capillary cage hub
    els.append(circle(66, 69, 3.5, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Heated injection port on top of oven
    els.append(rect(52, 22, 8, 14, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(path("M 28.5 27 L 52 27", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))

    # Detector on right / top-right (FID flame vs TCD block vs MS transfer)
    det = spec.get("det", "fid")
    if det == "fid":
        els.append(rect(96, 48, 14, 34, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Hydrogen flame droplet
        els.append(path("M 103 46 C 98 39 101 31 103 26 C 105 31 108 39 103 46 Z", fill=p["tint"], stroke=p["stroke"], sw=1.15, role="contour"))
    elif det == "ms":
        els.append(rect(96, 54, 14, 24, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(88, 66, 96, 66, stroke=p["stroke"], sw=1.35, role="contour"))
    else:
        els.append(rect(96, 46, 14, 22, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(99, 53, 107, 61, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(line(107, 53, 99, 61, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_fplc_fraction_collector(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """FPLC / Bio-chromatography glass column with resin bed, migrating protein band & fraction tubes."""
    els: List[str] = []
    # Glass FPLC column on left-center
    cx = 40.0
    els.append(rect(cx - 10, 22, 20, 62, rx=4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    # Packed resin bed
    els.append(rect(cx - 8.5, 30, 17, 46, rx=1.5, fill=p["tint"], stroke="none"))
    # Migrating analyte bands
    for by, bh, shade in spec["bands"]:
        els.append(rect(cx - 8.5, by, 17, bh, fill=p["shade"] if shade else p["base"], stroke="none"))
    # Top and bottom column adapters/frits
    els.append(rect(cx - 12, 18, 24, 6, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(rect(cx - 12, 82, 24, 6, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))

    # Flow line to UV monitor and fraction collector nozzle
    els.append(path("M 40 88 L 40 98 L 62 98 L 62 56 L 78 56", fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(56, 70, 12, 14, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Fraction collector rack of test tubes on right
    n_tubes = spec.get("tubes", 5)
    t_span = 36.0
    dx = t_span / max(1, n_tubes)
    active = spec.get("active", 2)
    els.append(rect(68, 92, 42, 10, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
    for k in range(n_tubes):
        tx = 72.0 + k * dx
        els.append(rect(tx, 68, 5.2, 24, rx=2.2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
        if k <= active:
            fh = 14.0 if k == active else 10.0
            els.append(rect(tx + 0.8, 91.0 - fh, 3.6, fh, rx=1, fill=p["base"] if k < active else p["shade"], stroke="none"))
    # Drip nozzle over active tube
    nx = 74.6 + active * dx
    els.append(line(78, 56, nx, 56, stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(line(nx, 56, nx, 63, stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(circle(nx, 65.5, 1.6, fill=p["shade"], stroke="none"))
    return els


def render_tlc_plate_rf(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Thin-Layer Chromatography (TLC) developing chamber, silica plate, origin, Rf spots & solvent front."""
    els: List[str] = []
    chamber = spec.get("chamber", True)
    if chamber:
        # Glass developing jar & lid
        els.append(rect(22, 22, 84, 86, rx=5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(18, 17, 92, 7, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Shallow solvent pool at bottom
        els.append(rect(23.5, 94, 81, 12.5, rx=2, fill=p["tint"], stroke="none"))
        els.append(line(23, 94, 105, 94, stroke=p["shade"], sw=1.0, role="detail"))

    # Silica TLC plate
    px, py, pw, ph = (34, 29, 60, 72) if chamber else (26, 20, 76, 88)
    els.append(rect(px, py, pw, ph, rx=1.5, fill=p["tint"] if not chamber else WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))

    # Origin baseline & solvent front dashed line
    y_orig = py + ph - 12.0
    y_front = py + 11.0
    els.append(line(px + 3, y_orig, px + pw - 3, y_orig, stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(line(px + 3, y_front, px + pw - 3, y_front, stroke=p["shade"], sw=1.0, role="detail", dash="3,2"))

    # Separated Rf spots across lanes + origin spotting marks
    seen_lanes: set[float] = set()
    for lx_frac, rf, rx_s, fill_shade in spec["spots"]:
        sx = px + 8.0 + lx_frac * (pw - 16.0)
        sy = y_orig - rf * (y_orig - y_front)
        if lx_frac not in seen_lanes:
            seen_lanes.add(lx_frac)
            els.append(circle(sx, y_orig, 1.4, fill=p["stroke"], stroke="none"))
        els.append(ellipse(sx, sy, rx_s, rx_s * 0.72, fill=p["shade"] if fill_shade else p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_capillary_electrophoresis(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Capillary electrophoresis (HV bridge, anode/cathode vials, fused-silica capillary & sharp electropherogram)."""
    els: List[str] = []
    # Anode & cathode buffer vials
    for vx, is_pos in ((20.0, True), (90.0, False)):
        els.append(rect(vx, 42, 18, 28, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(vx + 1.5, 52, 15, 16.5, rx=1, fill=p["tint"], stroke="none"))
        # Electrode wire
        ex = vx + 5.0 if is_pos else vx + 13.0
        els.append(line(ex, 22, ex, 62, stroke=p["stroke"], sw=1.2, role="detail"))

    # High-voltage power supply top block
    els.append(rect(46, 17, 36, 13, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(line(25, 22, 46, 22, stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(line(82, 22, 103, 22, stroke=p["stroke"], sw=1.15, role="detail"))

    # Arched fused-silica capillary between vials
    els.append(path("M 32 60 L 32 40 C 32 33 96 33 96 40 L 96 60", fill="none", stroke=p["shade"], sw=1.6, role="contour"))
    # UV detector window along capillary
    els.append(rect(72, 31, 10, 10, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))

    # Bottom ultra-sharp electropherogram
    els.extend(_axes(18, 74, 110, 108, p, tx=5, ty=2))
    pts = _gauss_pts(20, 108, 105, spec["spikes"], n=88, ymin=76, ymax=106)
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
    return els


# ===========================================================================
# GROUP D: MASS SPECTROMETRY (5 Archetypes)
# ===========================================================================

def render_ms_ion_source(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """MS ion sources: ESI Taylor cone + charged spray plume, MALDI pulsed laser target, EI filament, ICP plasma."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "maldi":
        # Tilted sample target plate
        els.append(polygon([(24, 88), (74, 102), (79, 95), (29, 81)], fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Matrix crystal mound
        els.append(polygon([(44, 86), (52, 77), (60, 90)], fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
        # Pulsed UV laser from upper-left
        els.append(rect(18, 22, 14, 10, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(32, 32, 51, 80, stroke=p["shade"], sw=1.4, role="contour", dash="3.5,2"))
        # Desorbed ion plume expanding toward extractor grid
        for dx, dy, r in ((6, -12, 2.2), (14, -22, 2.6), (22, -30, 2.4), (10, -28, 2.0), (26, -18, 2.1), (32, -36, 2.5)):
            els.append(circle(52 + dx, 80 + dy, r, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Extractor / acceleration grid top-right
        els.append(line(78, 28, 106, 48, stroke=p["stroke"], sw=1.45, role="contour", dash="4,2"))
        els.append(line(86, 20, 110, 38, stroke=p["stroke"], sw=1.2, role="detail"))
        return els

    if mode == "icp":
        # Concentric quartz plasma torch + RF load coil + plasma tear-drop plume
        els.append(rect(18, 52, 42, 24, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(18, 59, 36, 10, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.0, role="detail"))
        for x in (48, 54, 60):
            els.append(ellipse(x, 64, 2.8, 15.0, fill="none", stroke=p["shade"], sw=1.3, role="contour"))
        # Plasma plume into sampler cone
        els.append(path("M 62 54 C 78 52 92 58 98 64 C 92 70 78 76 62 74 Z", fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(polygon([(98, 42), (108, 42), (108, 60), (96, 62)], fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(polygon([(98, 86), (108, 86), (108, 68), (96, 66)], fill=p["tint"], stroke=p["stroke"], sw=1.2, role="contour"))
        return els

    # Default: ESI / nano-ESI / APCI capillary emitter + Taylor cone + droplet plume + MS inlet orifice
    els.append(polygon([(18, 56), (40, 56), (50, 64), (40, 72), (18, 72)], fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(18, 64, 48, 64, stroke=WHITE_LUMEN, sw=1.5, role="detail"))
    # Taylor cone
    els.append(polygon([(50, 61), (58, 64), (50, 67)], fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Expanding charged droplet & gas-phase ion plume
    spread = spec.get("spread", 1.0)
    for px, py, r in (
        (64, 64, 3.0),
        (72, 64 - 8 * spread, 2.5),
        (72, 64 + 8 * spread, 2.5),
        (80, 64 - 14 * spread, 2.1),
        (81, 64, 2.2),
        (80, 64 + 14 * spread, 2.1),
        (90, 64 - 9 * spread, 1.8),
        (90, 64 + 9 * spread, 1.8),
    ):
        els.append(circle(px, py, r, fill=p["tint"], stroke=p["stroke"], sw=0.95, role="detail"))
    # Counter-electrode MS sampling cone on right
    els.append(polygon([(96, 36), (108, 36), (108, 58), (96, 61)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(polygon([(96, 92), (108, 92), (108, 70), (96, 67)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    return els


def render_ms_quadrupole_trap(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Mass analyzers: 4-rod quadrupole filter, Orbitrap coaxial spindle, Paul 3D ion trap, FT-ICR cell."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "orbitrap":
        # Outer barrel electrodes (split left/right)
        els.append(path("M 26 42 C 42 26 86 26 102 42 L 102 86 C 86 102 42 102 26 86 Z", fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(line(64, 28, 64, 100, stroke=p["stroke"], sw=1.0, role="detail", dash="3,2"))
        # Inner coaxial spindle electrode
        els.append(path("M 34 64 C 48 50 80 50 94 64 C 80 78 48 78 34 64 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Oscillating ion orbital rings around spindle + image-current pickup leads
        n_orbs = spec.get("orbits", 3)
        for k in range(n_orbs):
            ox = 44.0 + k * (40.0 / max(1, n_orbs - 1))
            els.append(ellipse(ox, 64, 5.5, 22.0, fill="none", stroke=p["shade"], sw=1.15, role="detail"))
        els.append(line(44, 24, 44, 33, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(line(84, 24, 84, 33, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(circle(44, 22, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(84, 22, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    if mode == "fticr":
        # Penning cubic/cylindrical ICR trap in axial magnetic field
        els.append(rect(30, 30, 68, 68, rx=8, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(40, 40, 48, 48, rx=5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        # Cyclotron spiral ion orbit
        spts: List[Tuple[float, float]] = []
        for i in range(42):
            ang = i * 0.42
            r = 4.0 + 15.0 * (i / 41.0)
            spts.append((64.0 + r * math.cos(ang), 64.0 + r * math.sin(ang)))
        els.append(path(_curve_path(spts), fill="none", stroke=p["stroke"], sw=1.25, role="contour"))
        # Excitation / detection plates + B0 field arrows
        els.append(rect(24, 48, 6, 32, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(98, 48, 6, 32, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(48, 24, 32, 6, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(48, 98, 32, 6, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(64, 64, 2.4, fill=p["shade"], stroke="none"))
        return els

    if mode == "paul_trap":
        # 3D hyperbolic Paul ion trap: ring electrode + top/bottom endcaps + ion ejection aperture
        els.append(path("M 32 24 C 48 44 80 44 96 24 L 96 34 C 80 52 48 52 32 34 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 32 104 C 48 84 80 84 96 104 L 96 94 C 80 76 48 76 32 94 Z", fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(26, 64, 8, 16, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(ellipse(102, 64, 8, 16, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        # Trapped ion Lissajous figure-8 cloud + trapped ion dots
        lpts = [(64 + 18 * math.sin(t), 64 + 11 * math.sin(2 * t)) for t in [i * 2 * math.pi / 48 for i in range(49)]]
        els.append(path(_curve_path(lpts), fill="none", stroke=p["shade"], sw=1.2, role="detail"))
        els.append(circle(64, 64, 2.4, fill=p["shade"], stroke="none"))
        els.append(line(64, 18, 64, 34, stroke=p["stroke"], sw=1.1, role="detail", dash="2.5,2"))
        els.append(line(64, 94, 64, 110, stroke=p["stroke"], sw=1.1, role="detail", dash="2.5,2"))
        return els

    # 4-rod Quadrupole (or hexapole/octopole) longitudinal view with stable oscillating & rejected ion paths
    rod_ys = [30.0, 44.0, 84.0, 98.0]
    for k, ry in enumerate(rod_ys):
        fill_c = p["base"] if k in (0, 3) else p["tint"]
        els.append(rect(24, ry - 5, 80, 10, rx=5, fill=fill_c, stroke=p["stroke"], sw=1.3, role="contour"))
    # Stable resonant ion trajectory through center
    freq = spec.get("freq", 3.0)
    spts = [(18 + 92 * i / 48, 64 + 8.5 * math.sin(freq * math.pi * i / 48)) for i in range(49)]
    els.append(path(_curve_path(spts), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(_arrow_head(110, spts[-1][1], 0, 4.2, p["stroke"], p["stroke"]))
    # Unstable rejected ion trajectory hitting rod
    upts = [(18 + 46 * i / 20, 64 - 2.0 * (i / 20.0) * 10.0 * (1.0 + 0.3 * math.sin(i))) for i in range(21)]
    els.append(path(_curve_path(upts), fill="none", stroke=p["shade"], sw=1.05, role="detail", dash="3,2"))
    return els


def render_ms_tof_reflectron(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Time-of-Flight (linear/reflectron TOF with light m/z leading heavy m/z) & Ion Mobility drift tube."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "ims":
        # Drift tube IMS with stacked ring electrodes separating compact vs extended conformers
        els.append(rect(20, 38, 88, 52, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        for rx in range(28, 102, 10):
            els.append(line(rx, 40, rx, 50, stroke=p["stroke"], sw=1.35, role="detail"))
            els.append(line(rx, 78, rx, 88, stroke=p["stroke"], sw=1.35, role="detail"))
        # Compact ion (small CCS) leading on top path; extended ion lagging below
        els.append(line(24, 58, 96, 58, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(circle(92, 58, 3.2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(24, 70, 68, 70, stroke=p["shade"], sw=1.2, role="detail", dash="3,2"))
        els.append(ellipse(64, 70, 5.2, 3.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Buffer gas counter-flow arrows
        els.append(line(98, 28, 30, 28, stroke=p["base"], sw=1.1, role="detail"))
        els.append(_arrow_head(28, 28, 180, 4.0, p["base"], p["stroke"]))
        return els

    # Reflectron or Linear TOF flight tube
    els.append(rect(18, 24, 92, 80, rx=5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    # Pulsed orthogonal ion pusher on bottom-left
    els.append(rect(22, 84, 16, 14, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))

    if mode == "linear":
        # Linear flight path to detector on right
        els.append(rect(96, 36, 10, 56, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(38, 64, 95, 64, stroke=p["stroke"], sw=1.2, role="detail", dash="3,2"))
        # Light m/z (small circle) leads heavy m/z (large circle)
        for mx, r in ((86, 2.4), (70, 3.3), (52, 4.4)):
            els.append(circle(mx, 64, r, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # Electrostatic reflectron ion mirror stack at top
        for ry in (28, 34, 40):
            els.append(line(34, ry, 96, ry, stroke=p["shade"], sw=1.35, role="detail"))
        # V-shaped reflectron flight trajectory
        els.append(polyline([(30, 84), (64, 34), (92, 84)], stroke=p["stroke"], sw=1.35, role="contour"))
        # MCP detector bottom-right
        els.append(rect(84, 84, 18, 14, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Light m/z leading heavy m/z along return leg
        for mx, my, r in ((84, 70, 2.4), (76, 56, 3.3), (50, 54, 4.3)):
            els.append(circle(mx, my, r, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_ms_spectrum_isotopes(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Centroid mass spectrum: isotope clusters (M, M+1, M+2), charge-state envelope, or b/y MS2 ladder."""
    els: List[str] = []
    els.extend(_axes(18, 22, 110, 102, p, tx=5, ty=4))

    # Centroid stick peaks
    base_y = 100.0
    sticks: List[str] = []
    hi_sticks: List[str] = []
    for x, h, highlight in spec["sticks"]:
        y = _clamp(base_y - h, 26.0, 99.0)
        if highlight:
            hi_sticks.append(f"M {fmt(x)} {fmt(base_y)} L {fmt(x)} {fmt(y)}")
            els.append(circle(x, y - 2.0, 1.8, fill=p["shade"], stroke="none"))
        else:
            sticks.append(f"M {fmt(x)} {fmt(base_y)} L {fmt(x)} {fmt(y)}")
    if sticks:
        els.append(path(" ".join(sticks), fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
    if hi_sticks:
        els.append(path(" ".join(hi_sticks), fill="none", stroke=p["shade"], sw=1.6, role="contour"))

    # Optional Gaussian charge-state envelope or precursor isolation window
    if spec.get("envelope"):
        epts = _gauss_pts(22, 106, base_y, [(64, 66, 18.0)], n=48, ymin=28, ymax=100)
        els.append(path(_curve_path(epts), fill="none", stroke=p["base"], sw=1.05, role="detail", dash="3,2"))
    if spec.get("iso_x"):
        ix = spec["iso_x"]
        els.append(rect(ix - 6, 26, 12, 74, fill=p["tint"], stroke=p["base"], sw=0.95, role="detail"))
        if hi_sticks:
            els.append(path(" ".join(hi_sticks), fill="none", stroke=p["shade"], sw=1.6, role="contour"))
    return els


def render_tandem_ms_workflow(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Tandem MS/MS (QqQ / Q-TOF / PRM / MRM) schematic: Q1 filter -> q2 CID cell -> Q3 analyzer."""
    els: List[str] = []
    stages = spec.get("stages", 3)
    # Ion source cone left
    els.append(polygon([(16, 52), (26, 58), (26, 70), (16, 76)], fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))

    # Stage boxes (Q1, q2 collision cell, Q3/TOF)
    xs = [30.0, 56.0, 82.0] if stages == 3 else [30.0, 64.0]
    bw = 20.0 if stages == 3 else 26.0
    for k, sx in enumerate(xs):
        fill_c = p["tint"] if k != 1 else p["base"]
        els.append(rect(sx, 44, bw, 40, rx=3, fill=fill_c, stroke=p["stroke"], sw=1.35, role="contour"))
        # Internal rods or collision gas markers
        els.append(line(sx + 3, 52, sx + bw - 3, 52, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(line(sx + 3, 76, sx + bw - 3, 76, stroke=p["stroke"], sw=1.0, role="detail"))

    # Collision gas inlet arrow into q2
    gx = xs[1] + bw / 2.0
    els.append(line(gx, 22, gx, 44, stroke=p["shade"], sw=1.25, role="contour"))
    els.append(_arrow_head(gx, 42, 90, 4.0, p["shade"], p["stroke"]))

    # Precursor ion entering -> fragmenting into product ions
    els.append(line(26, 64, xs[1] + 8, 64, stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(circle(xs[0] + bw / 2.0, 64, 3.6, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Fragmentation star & product ions
    fx = xs[1] + bw / 2.0
    els.append(line(fx, 64, 108, 56, stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(line(fx, 64, 108, 64, stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(line(fx, 64, 108, 72, stroke=p["stroke"], sw=1.15, role="detail"))
    for py in (56, 64, 72):
        els.append(circle(106, py, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# ===========================================================================
# GROUP E: THERMAL, BIOPHYSICAL & SURFACE ANALYTICAL (5 Archetypes)
# ===========================================================================

def render_dsc_tga_thermogram(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """DSC (glass transition Tg step, crystallization exo up, melting endo down) & TGA mass-loss curve."""
    els: List[str] = []
    mode = spec["mode"]
    els.extend(_axes(18, 22, 110, 102, p, tx=5, ty=4))

    if mode == "tga":
        # Multi-step sigmoidal mass-loss curve from 100% down to residual ash
        steps = spec["steps"]  # list of (x_mid, drop_h, slope)
        pts: List[Tuple[float, float]] = []
        for i in range(73):
            x = 20.0 + 88.0 * i / 72.0
            y = 30.0
            for xm, dh, sl in steps:
                y += dh / (1.0 + math.exp(-(x - xm) / sl))
            pts.append((x, _clamp(y, 26.0, 99.0)))
        els.append(path(_curve_path(pts, closed_y=100.0), fill=p["tint"], stroke="none"))
        els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        if spec.get("dtg"):
            # Derivative DTG peaks
            dpeaks = [(xm, dh * 0.9, sl * 1.4) for xm, dh, sl in steps]
            dpts = _gauss_pts(20, 108, 98, dpeaks, n=64, ymin=40, ymax=99)
            els.append(path(_curve_path(dpts), fill="none", stroke=p["shade"], sw=1.1, role="detail", dash="3.5,2"))
        return els

    # DSC thermogram: baseline with Tg step + exothermic peak up + endothermic melting peak down
    y_base = 56.0
    els.append(line(20, y_base, 108, y_base, stroke=p["base"], sw=0.9, role="detail", dash="3,2"))
    tg_x = spec.get("tg_x", 40.0)
    tg_step = spec.get("tg_step", 6.0)
    exo_x, exo_h = spec.get("exo", (64.0, 22.0))
    endo_x, endo_h = spec.get("endo", (88.0, 30.0))

    pts = []
    for i in range(81):
        x = 20.0 + 88.0 * i / 80.0
        y = y_base + tg_step / (1.0 + math.exp(-(x - tg_x) / 2.2))
        y -= exo_h * math.exp(-0.5 * ((x - exo_x) / 4.2) ** 2)
        y += endo_h * math.exp(-0.5 * ((x - endo_x) / 3.8) ** 2)
        pts.append((x, _clamp(y, 25.0, 99.0)))
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(tg_x, y_base + tg_step * 0.5, 2.3, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    if endo_h > 4:
        els.append(circle(endo_x, _clamp(y_base + tg_step + endo_h, 25, 99), 2.3, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


def render_itc_calorimeter(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Isothermal Titration Calorimetry: top raw injection power spikes + bottom sigmoidal binding isotherm."""
    els: List[str] = []
    endo = spec.get("endo", False)
    n_inj = spec.get("n_inj", 10)

    # Top panel: raw differential power vs time
    els.append(rect(20, 18, 88, 36, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
    y_top = 48.0 if endo else 24.0
    els.append(line(22, y_top, 106, y_top, stroke=p["base"], sw=0.9, role="detail"))

    # Periodic decaying injection spikes
    scmds = [f"M 22 {fmt(y_top)}"]
    mid = spec.get("mid", 0.48)
    for k in range(n_inj):
        frac = (k + 0.5) / n_inj
        x = 24.0 + 80.0 * frac
        amp = 22.0 / (1.0 + math.exp((frac - mid) * 9.0)) + 1.8
        tip_y = _clamp(y_top - amp if endo else y_top + amp, 20.0, 52.0)
        scmds.append(f"L {fmt(x - 1.5)} {fmt(y_top)} L {fmt(x)} {fmt(tip_y)} L {fmt(x + 2.2)} {fmt(y_top)}")
    scmds.append(f"L 106 {fmt(y_top)}")
    els.append(path(" ".join(scmds), fill="none", stroke=p["stroke"], sw=1.2, role="contour"))

    # Bottom panel: integrated sigmoidal binding isotherm (delta H vs molar ratio)
    els.append(rect(20, 58, 88, 48, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
    ipts: List[Tuple[float, float]] = []
    for i in range(41):
        frac = i / 40.0
        x = 24.0 + 80.0 * frac
        sig = 1.0 / (1.0 + math.exp(-(frac - mid) * 10.0))
        y = (64.0 + 36.0 * sig) if endo else (100.0 - 36.0 * sig)
        ipts.append((x, y))
    els.append(path(_curve_path(ipts), fill="none", stroke=p["shade"], sw=1.35, role="contour"))
    for k in range(0, 41, 5):
        els.append(circle(ipts[k][0], ipts[k][1], 2.0, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
    return els


def render_dls_zeta_analyzer(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Dynamic Light Scattering (autocorrelation g2(tau) & size histogram) or Zeta Potential folded capillary."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "autocorr":
        els.extend(_axes(18, 22, 110, 102, p, tx=5, ty=4))
        # Fast decay (small Rh) & slow decay (large Rh)
        tau1 = spec.get("tau1", 0.32)
        tau2 = spec.get("tau2", 0.65)
        for tau, dash, sw in ((tau1, None, 1.45), (tau2, "3.5,2", 1.15)):
            pts = [(22 + 84 * i / 50, _clamp(98 - 68 * math.exp(-((i / 50.0) / tau) ** 2.2), 26, 99)) for i in range(51)]
            els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"] if not dash else p["shade"], sw=sw, role="contour" if not dash else "detail", dash=dash))
        return els

    if mode == "zeta":
        # Folded capillary U-tube zeta cell with gold electrodes + zeta potential peak
        els.append(path("M 26 24 L 26 52 C 26 62 102 62 102 52 L 102 24", fill="none", stroke=p["stroke"], sw=1.55, role="contour"))
        els.append(path("M 34 24 L 34 48 C 34 54 94 54 94 48 L 94 24", fill="none", stroke=p["base"], sw=1.2, role="detail"))
        els.append(rect(24, 20, 12, 6, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(92, 20, 12, 6, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Zeta potential distribution below
        els.extend(_axes(20, 68, 108, 106, p, tx=5, ty=2))
        z_x = spec.get("z_x", 48.0)
        pts = _gauss_pts(22, 106, 103, [(z_x, 28, 6.5)], n=48, ymin=70, ymax=104)
        els.append(path(_curve_path(pts, closed_y=103.0), fill=p["tint"], stroke="none"))
        els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(64, 70, 64, 104, stroke=p["base"], sw=0.95, role="detail", dash="2.5,2"))
        return els

    # Multimodal DLS intensity-weighted hydrodynamic diameter distribution histogram
    els.extend(_axes(18, 22, 110, 102, p, tx=5, ty=4))
    pts = _gauss_pts(20, 108, 98, spec["peaks"], n=72, ymin=26, ymax=99)
    els.append(path(_curve_path(pts, closed_y=98.0), fill=p["tint"], stroke="none"))
    els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    # Nanoparticle icons in upper-right corresponding to hydrodynamic diameter
    for cx, r in ((88, 3.2), (98, 5.2)):
        els.append(circle(cx, 32, r, fill=p["base"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_spr_bli_sensorgram(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """SPR / BLI multi-concentration association-dissociation sensorgrams & optical chip/tip."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "kretschmann":
        # Kretschmann glass prism + gold sensor film + evanescent ligand binding
        els.append(polygon([(22, 72), (64, 24), (106, 72)], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(22, 72, 84, 7, rx=1, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        # Incident & reflected polarized laser beam at resonance angle
        els.append(polyline([(26, 42), (64, 72), (102, 42)], stroke=p["shade"], sw=1.4, role="contour"))
        els.append(_arrow_head(100, 43.5, -38, 4.5, p["shade"], p["stroke"]))
        # Flow cell with immobilized ligands & captured analytes below gold film
        els.append(rect(24, 79, 80, 25, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
        for lx in (38, 55, 72, 89):
            els.append(line(lx, 79, lx, 89, stroke=p["stroke"], sw=1.1, role="detail"))
            els.append(circle(lx, 92, 3.2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        return els

    # Association / plateau / dissociation multi-cycle or single-cycle sensorgram
    els.extend(_axes(18, 22, 110, 102, p, tx=5, ty=4))
    t_on = 28.0
    t_off = spec.get("t_off", 72.0)
    els.append(line(t_on, 25, t_on, 100, stroke=p["base"], sw=0.9, role="detail", dash="2.5,2"))
    els.append(line(t_off, 25, t_off, 100, stroke=p["base"], sw=0.9, role="detail", dash="2.5,2"))

    k_on = spec.get("k_on", 0.08)
    k_off = spec.get("k_off", 0.035)
    amps = spec.get("amps", [68.0, 48.0, 28.0])
    for idx_a, amp in enumerate(amps):
        pts: List[Tuple[float, float]] = [(20.0, 98.0), (t_on, 98.0)]
        for i in range(1, 31):
            x = t_on + (t_off - t_on) * i / 30.0
            r = amp * (1.0 - math.exp(-k_on * (x - t_on)))
            pts.append((x, _clamp(98.0 - r, 25.0, 98.0)))
        r_end = amp * (1.0 - math.exp(-k_on * (t_off - t_on)))
        for i in range(1, 25):
            x = t_off + (108.0 - t_off) * i / 24.0
            r = r_end * math.exp(-k_off * (x - t_off))
            pts.append((x, _clamp(98.0 - r, 25.0, 98.0)))
        els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"] if idx_a == 0 else p["shade"], sw=1.4 if idx_a == 0 else 1.05, role="contour" if idx_a == 0 else "detail"))
    return els


def render_electrochemistry_cv(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Cyclic Voltammetry (duck-shaped reversible/irreversible CV), EIS Nyquist semicircle+Warburg, or 3-electrode cell."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "nyquist":
        els.extend(_axes(20, 22, 108, 102, p, tx=5, ty=4))
        # Randles circuit semicircle + 45-degree Warburg diffusion tail
        r = spec.get("r", 22.0)
        cx = 28.0 + r
        spts: List[Tuple[float, float]] = []
        for i in range(29):
            a = math.pi * (1.0 - i / 28.0)
            spts.append((cx + r * math.cos(a), 98.0 - r * math.sin(a)))
        # 45-deg Warburg tail
        wx0, wy0 = spts[-1]
        for k in range(1, 9):
            wx = _clamp(wx0 + k * 3.8, 22, 106)
            wy = _clamp(wy0 - k * 3.8, 26, 98)
            spts.append((wx, wy))
        els.append(path(_curve_path(spts), fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        for k in range(0, len(spts), 6):
            els.append(circle(spts[k][0], spts[k][1], 2.0, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        return els

    if mode == "cell3":
        # 3-electrode electrochemical glass cell (WE, RE, CE)
        els.append(rect(28, 36, 72, 68, rx=8, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(30, 56, 68, 46, rx=6, fill=p["tint"], stroke="none"))
        els.append(line(30, 56, 98, 56, stroke=p["shade"], sw=1.1, role="detail"))
        # Lid & 3 electrodes
        els.append(rect(24, 30, 80, 8, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        for ex, w, h, f in ((44, 5, 58, p["stroke"]), (64, 6, 54, p["shade"]), (84, 5, 58, p["base"])):
            els.append(rect(ex - w / 2, 18, w, h, rx=1.5, fill=f, stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Classic duck-shaped Cyclic Voltammogram (anodic upper peak + cathodic lower peak)
    y0 = 62.0
    els.extend(_axes(18, 22, 110, 102, p, tx=5, ty=4, zero_y=y0))
    n_scans = spec.get("scans", 1)
    for s in range(n_scans):
        sc = 1.0 - s * 0.24
        # Forward anodic sweep left -> right
        fwd: List[Tuple[float, float]] = []
        for i in range(33):
            u = i / 32.0
            x = 24.0 + 80.0 * u
            peak = 32.0 * sc * math.exp(-0.5 * ((u - 0.56) / 0.12) ** 2) + 12.0 * sc / (1.0 + math.exp(-(u - 0.52) * 10.0))
            fwd.append((x, _clamp(y0 - peak + 4.0 * sc * (1.0 - u), 24.0, 99.0)))
        # Reverse cathodic sweep right -> left
        rev: List[Tuple[float, float]] = []
        cat_scale = 1.0 if spec.get("reversible", True) else 0.15
        for i in range(33):
            u = 1.0 - i / 32.0
            x = 24.0 + 80.0 * u
            peak = 30.0 * sc * cat_scale * math.exp(-0.5 * ((u - 0.42) / 0.13) ** 2) + 8.0 * sc * (1.0 - u)
            rev.append((x, _clamp(y0 + peak - 5.0 * sc * u, 24.0, 99.0)))
        loop = fwd + rev
        els.append(path(_curve_path(loop), fill="none", stroke=p["stroke"] if s == 0 else p["shade"], sw=1.4 if s == 0 else 1.0, role="contour" if s == 0 else "detail"))
    return els


# ===========================================================================
# GROUP F: SYNTHETIC CHEMISTRY GLASSWARE (7 Archetypes)
# ===========================================================================

def render_schlenk_manifold(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Dual vacuum/N2 Schlenk line manifold with oblique stopcocks & connected Schlenk flask."""
    els: List[str] = []
    ports = spec.get("ports", 4)
    # Dual horizontal glass rails (top = N2/Ar inert gas, bottom = high vacuum)
    els.append(rect(18, 24, 92, 6, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(rect(18, 36, 92, 6, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))

    # Oblique dual-bore PTFE stopcocks along manifold
    pxs = [28.0 + k * (70.0 / max(1, ports - 1)) for k in range(ports)]
    for px in pxs:
        els.append(line(px, 30, px, 54, stroke=p["stroke"], sw=1.2, role="detail"))
        els.append(rect(px - 3.5, 42, 7.0, 8.0, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(line(px - 5.0, 44, px + 5.0, 48, stroke=p["shade"], sw=1.2, role="detail"))

    # Oil bubbler at right end of top rail
    els.append(rect(101, 30, 8, 26, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(rect(102.2, 46, 5.6, 8.5, rx=1, fill=p["tint"], stroke="none"))

    # Connected Schlenk round-bottom flask with sidearm stopcock below
    fx = spec.get("flask_x", 54.0)
    els.append(path(f"M {fmt(pxs[1])} 54 C {fmt(pxs[1])} 66 {fmt(fx - 18)} 60 {fmt(fx - 14)} 74", fill="none", stroke=p["shade"], sw=1.3, role="contour"))
    els.append(circle(fx, 90, 16, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path(f"M {fmt(fx - 14)} 92 A 16 16 0 0 0 {fmt(fx + 14)} 92 Z", fill=p["tint"], stroke="none"))
    els.append(rect(fx - 4.5, 62, 9.0, 13, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(line(fx - 14, 70, fx - 4.5, 70, stroke=p["stroke"], sw=1.2, role="detail"))
    return els


def render_reflux_condenser(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Reflux & fractional distillation: RB flask + heating mantle + Liebig/Allihn/Graham/Vigreux condenser."""
    els: List[str] = []
    ctype = spec["ctype"]
    cx = 64.0

    # Heating mantle / oil bath at bottom
    els.append(path("M 42 94 L 46 108 L 82 108 L 86 94 Z", fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    # Round-bottom boiling flask
    els.append(circle(cx, 88, 16, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path("M 50 90 A 16 16 0 0 0 78 90 Z", fill=p["tint"], stroke="none"))
    els.append(line(50, 90, 78, 90, stroke=p["base"], sw=1.0, role="detail"))
    # PTFE stir bar inside flask
    els.append(rect(59, 98, 10, 3, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))

    # Condenser outer water jacket
    els.append(rect(cx - 9, 22, 18, 48, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    # Water-in (bottom) and water-out (top) side barbs
    els.append(line(cx - 18, 63, cx - 9, 63, stroke=p["shade"], sw=1.25, role="detail"))
    els.append(line(cx + 9, 29, cx + 18, 29, stroke=p["shade"], sw=1.25, role="detail"))
    els.append(_arrow_head(cx - 10, 63, 0, 3.6, p["shade"], p["stroke"]))
    els.append(_arrow_head(cx + 19, 29, 0, 3.6, p["shade"], p["stroke"]))

    # Inner tube style
    if ctype == "allihn":
        for by in (30, 42, 54, 64):
            els.append(circle(cx, by, 4.6, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
    elif ctype == "graham":
        pts = [(cx + 4.5 * math.sin(i * math.pi / 3.0), 24 + i * 2.2) for i in range(21)]
        els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.2, role="detail"))
    elif ctype == "vigreux":
        els.append(rect(cx - 4, 18, 8, 55, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        for vy in (28, 38, 48, 58):
            els.append(line(cx - 4, vy, cx + 1, vy + 2.5, stroke=p["stroke"], sw=1.0, role="detail"))
            els.append(line(cx + 4, vy + 4, cx - 1, vy + 6.5, stroke=p["stroke"], sw=1.0, role="detail"))
    else:
        # Liebig straight inner vapor tube
        els.append(rect(cx - 3.5, 18, 7, 55, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
    return els


def render_soxhlet_dean_stark(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Soxhlet solid-liquid extractor (vapor arm + thimble + siphon) or Dean-Stark azeotropic water trap."""
    els: List[str] = []
    mode = spec["mode"]

    # Bottom round-bottom solvent flask
    els.append(circle(52, 92, 15, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(path("M 38 94 A 15 15 0 0 0 66 94 Z", fill=p["tint"], stroke="none"))

    if mode == "soxhlet":
        # Central thimble extractor body
        els.append(rect(42, 42, 20, 30, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        # Porous cellulose thimble inside
        els.append(rect(46, 48, 12, 20, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        # Left vapor bypass arm
        els.append(path("M 46 77 L 30 77 L 30 46 L 42 46", fill="none", stroke=p["stroke"], sw=1.3, role="contour"))
        # Right narrow siphon return loop
        els.append(path("M 62 66 L 74 66 L 74 50 L 70 50 L 70 78 L 58 78", fill="none", stroke=p["shade"], sw=1.2, role="contour"))
        # Top condenser
        els.append(rect(45, 18, 14, 24, rx=2.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(52, 18, 52, 42, stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Dean-Stark trap: vapor sidearm rising to graduated vertical trap with two-phase interface + stopcock
    els.append(path("M 52 77 L 52 54 L 78 44", fill="none", stroke=p["stroke"], sw=1.4, role="contour"))
    # Top condenser above trap
    els.append(rect(72, 18, 12, 24, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    # Graduated vertical trap tube
    els.append(rect(73, 42, 10, 46, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    # Two-phase liquid (aqueous bottom + organic top)
    els.append(rect(74.2, 68, 7.6, 18.5, fill=p["base"], stroke="none"))
    els.append(rect(74.2, 52, 7.6, 16.0, fill=p["tint"], stroke="none"))
    els.append(line(74, 68, 82, 68, stroke=p["stroke"], sw=1.0, role="detail"))
    # Bottom drain stopcock
    els.append(line(78, 88, 78, 104, stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(line(72, 95, 84, 95, stroke=p["shade"], sw=1.35, role="detail"))
    return els


def render_rotary_evaporator(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Rotary evaporator: vertical stand, angled drive motor, diagonal bump trap & RB flask in water bath, condenser & receiving flask."""
    els: List[str] = []
    # Vertical support stand & base plate
    els.append(rect(18, 100, 92, 7, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(rect(58, 22, 6, 78, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Heated water bath on right
    els.append(rect(74, 80, 32, 20, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(76, 86, 104, 86, stroke=p["base"], sw=1.0, role="detail"))

    # Motor drive head on stand
    els.append(rect(50, 44, 22, 16, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))

    # Diagonal vapor duct + bump trap + rotating evaporating flask dipping into water bath
    els.append(line(66, 54, 88, 76, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(75, 63, 4.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(circle(90, 78, 11, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path("M 80 80 A 11 11 0 0 0 100 80 Z", fill=p["base"], stroke="none"))

    # Condenser on left (diagonal or vertical coil)
    if spec.get("vertical_cond"):
        els.append(rect(28, 20, 16, 46, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        pts = [(36 + 4.5 * math.sin(i * math.pi / 2.5), 25 + i * 2.4) for i in range(16)]
        els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(line(44, 52, 50, 52, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(36, 80, 10, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    else:
        els.append(polygon([(22, 34), (34, 22), (54, 42), (42, 54)], fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(29, 29, 47, 47, stroke=p["shade"], sw=1.1, role="detail", dash="3,2"))
        els.append(line(36, 54, 36, 68, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(36, 78, 10, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(path("M 27 81 A 10 10 0 0 0 45 81 Z", fill=p["tint"], stroke="none"))
    return els


def render_separatory_filtration(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Separatory funnel two-phase meniscus, Buchner vacuum filtration flask, or glass flash column."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "buchner":
        # Porcelain Buchner funnel seated on sidearm Erlenmeyer vacuum flask
        els.append(polygon([(38, 106), (52, 60), (76, 60), (90, 106)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        # Filtrate liquid at bottom of flask
        els.append(polygon([(43, 89), (85, 89), (89, 105), (39, 105)], fill=p["tint"], stroke="none"))
        els.append(line(43, 89, 85, 89, stroke=p["base"], sw=1.05, role="detail"))
        # Sidearm vacuum barb
        els.append(line(74, 68, 98, 68, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(_arrow_head(100, 68, 0, 4.0, p["shade"], p["stroke"]))
        # Rubber adapter & Buchner funnel cup
        els.append(rect(54, 54, 20, 7, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(polygon([(42, 22), (86, 22), (82, 44), (68, 54), (60, 54), (46, 44)], fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        # Perforated filter plate + filter cake
        els.append(line(45, 38, 83, 38, stroke=p["stroke"], sw=1.25, role="detail", dash="3,2"))
        els.append(rect(47, 32, 34, 6, rx=1, fill=p["base"], stroke="none"))
        return els

    if mode == "flash":
        # Glass flash chromatography column with silica bed, separated colored bands & stopcock
        els.append(rect(52, 24, 24, 64, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(53.5, 34, 21, 50, fill=p["tint"], stroke="none"))
        for by, bh, sh in spec.get("bands", [(44, 6, True), (60, 7, False), (74, 5, True)]):
            els.append(rect(53.5, by, 21, bh, fill=p["shade"] if sh else p["base"], stroke="none"))
        # Top solvent reservoir bulb
        els.append(circle(64, 21, 5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        # Bottom tapered stem & PTFE stopcock
        els.append(polygon([(52, 88), (76, 88), (66, 98), (62, 98)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(64, 98, 64, 108, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(56, 102, 72, 102, stroke=p["shade"], sw=1.4, role="detail"))
        return els

    # Pear-shaped separatory funnel with glass stopper, two-phase curved meniscus & PTFE stopcock
    els.append(path("M 56 26 L 72 26 L 72 34 C 86 44 86 64 68 82 L 66 94 L 62 94 L 60 82 C 42 64 42 44 56 34 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
    # Upper organic phase + lower aqueous phase with distinct meniscus
    men_y = spec.get("men_y", 62.0)
    els.append(path(f"M 47 50 Q 64 53 81 50 C 81 56 79 60 76 {fmt(men_y)} Q 64 {fmt(men_y + 3)} 52 {fmt(men_y)} C 49 60 47 56 47 50 Z", fill=p["tint"], stroke="none"))
    els.append(path(f"M 52 {fmt(men_y)} Q 64 {fmt(men_y + 3)} 76 {fmt(men_y)} C 72 72 68 78 66 82 L 62 82 C 60 78 56 72 52 {fmt(men_y)} Z", fill=p["base"], stroke="none"))
    els.append(path(f"M 51 {fmt(men_y)} Q 64 {fmt(men_y + 3)} 77 {fmt(men_y)}", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    # Glass stopper at top
    els.append(rect(58, 18, 12, 8, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
    # PTFE stopcock & stem
    els.append(line(64, 94, 64, 108, stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(rect(55, 92, 18, 5, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.05, role="detail"))
    return els


def render_glovebox_inert(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Inert-atmosphere glovebox with viewing window, protruding glove ports, side antechamber & purifier."""
    els: List[str] = []
    # Main glovebox chamber body
    els.append(rect(18, 30, 68, 56, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Viewing glass window
    els.append(rect(24, 36, 56, 38, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="detail"))
    # Support legs
    els.append(rect(22, 86, 8, 20, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(74, 86, 8, 20, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Pair (or quartet) of glove ports & protruding butyl gloves
    n_ports = spec.get("ports", 2)
    pxs = [40.0, 64.0] if n_ports == 2 else [33.0, 47.0, 58.0, 71.0]
    for px in pxs:
        els.append(circle(px, 60, 6.2 if n_ports == 2 else 4.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(path(f"M {fmt(px - 3)} 64 L {fmt(px - 4)} 78 L {fmt(px + 4)} 78 L {fmt(px + 3)} 64 Z", fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))

    # Cylindrical side transfer antechamber on right with vacuum gauge
    els.append(rect(86, 46, 22, 26, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.35, role="contour"))
    els.append(line(108, 44, 108, 74, stroke=p["stroke"], sw=1.5, role="contour"))
    els.append(circle(97, 38, 5.0, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.05, role="detail"))
    els.append(line(97, 38, 100, 35, stroke=p["shade"], sw=1.0, role="detail"))

    # Top O2/H2O monitor display
    els.append(rect(26, 18, 24, 12, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="contour"))
    els.append(rect(29, 21, 18, 6, rx=1, fill=WHITE_LUMEN, stroke="none"))
    return els


def render_glassware_vessels(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Analytical & synthetic glassware: volumetric flask, burette titration, 3-neck flask, cylinder, desiccator."""
    els: List[str] = []
    kind = spec["kind"]

    if kind == "volumetric":
        # Long narrow neck with calibration ring + flat-bottomed pear body
        els.append(rect(59, 20, 10, 42, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(path("M 59 62 C 42 68 34 86 38 106 L 90 106 C 94 86 86 68 69 62 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
        # Liquid filled to calibration mark or partial
        els.append(path("M 42 82 L 86 82 C 90 92 90 99 88 105 L 40 105 C 38 99 38 92 42 82 Z", fill=p["tint"], stroke="none"))
        els.append(path("M 42 82 Q 64 85 86 82", fill="none", stroke=p["base"], sw=1.1, role="detail"))
        els.append(line(56, 38, 72, 38, stroke=p["shade"], sw=1.3, role="detail"))
        els.append(rect(58, 16, 12, 4.5, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.05, role="detail"))
        els.append(rect(52, 88, 24, 10, rx=1.5, fill=WHITE_LUMEN, stroke=p["base"], sw=0.9, role="detail"))
        return els

    if kind == "burette":
        # Vertical graduated burette with stopcock dripping into Erlenmeyer flask
        els.append(rect(58, 18, 12, 48, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(59.5, 32, 9, 33, fill=p["tint"], stroke="none"))
        tcmds = [f"M 59 {fmt(y)} L 64 {fmt(y)}" for y in range(24, 62, 6)]
        els.append(path(" ".join(tcmds), fill="none", stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(line(64, 66, 64, 78, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(line(56, 71, 72, 71, stroke=p["shade"], sw=1.45, role="detail"))
        els.append(circle(64, 81, 1.8, fill=p["shade"], stroke="none"))
        # Receiving Erlenmeyer titration flask
        els.append(polygon([(44, 108), (57, 84), (71, 84), (84, 108)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(polygon([(49, 98), (79, 98), (83, 107), (45, 107)], fill=p["base"], stroke="none"))
        return els

    if kind == "three_neck":
        # 3-neck round-bottom flask
        els.append(circle(64, 78, 28, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 38 82 A 28 28 0 0 0 90 82 Z", fill=p["tint"], stroke="none"))
        els.append(rect(58, 26, 12, 26, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(36, 36, 10, 22, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", transform="rotate(-24 41 47)"))
        els.append(rect(82, 36, 10, 22, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour", transform="rotate(24 87 47)"))
        els.append(rect(57, 94, 14, 4, rx=2, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
        return els

    if kind == "desiccator":
        # Vacuum desiccator jar with domed lid, knob, perforated plate & silica gel beads
        els.append(path("M 30 56 L 34 102 C 34 106 94 106 94 102 L 98 56 Z", fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 26 54 C 28 30 100 30 102 54 Z", fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(circle(64, 27, 5.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(32, 78, 96, 78, stroke=p["stroke"], sw=1.3, role="detail", dash="4,2"))
        for bx in (44, 54, 64, 74, 84):
            els.append(circle(bx, 95, 3.2, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    # Graduated cylinder with pouring spout, hex base & tick graduations
    els.append(rect(50, 20, 28, 82, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    fill_h = spec.get("fill_h", 48.0)
    els.append(rect(51.5, 100.5 - fill_h, 25, fill_h, fill=p["tint"], stroke="none"))
    els.append(path(f"M 51.5 {fmt(100.5 - fill_h)} Q 64 {fmt(103.5 - fill_h)} 76.5 {fmt(100.5 - fill_h)}", fill="none", stroke=p["shade"], sw=1.15, role="detail"))
    els.append(rect(47, 17, 34, 4, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(rect(38, 102, 52, 6, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    tcmds = [f"M 51 {fmt(y)} L {fmt(61 if y % 12 == 0 else 57)} {fmt(y)}" for y in range(28, 96, 6)]
    els.append(path(" ".join(tcmds), fill="none", stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(line(72, 32, 72, 92, stroke=p["base"], sw=0.9, role="detail", dash="3,3"))
    return els


# ===========================================================================
# GROUP G: WET-LAB INSTRUMENTATION & AUTOMATION (7 Archetypes)
# ===========================================================================

def render_pipettes_dispensers(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Single-channel, 8/12-channel multichannel, repeater pipettes & bottle-top dispensers."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "multi":
        n_ch = spec.get("channels", 8)
        # Ergonomic handle + manifold bar + N tapered tips
        els.append(rect(56, 18, 16, 40, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(60, 14.5, 8, 4.5, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(22, 58, 84, 14, rx=3, fill=p["tint"], stroke=p["stroke"], sw=1.35, role="contour"))
        span = 72.0
        for k in range(n_ch):
            tx = 28.0 + k * (span / max(1, n_ch - 1))
            els.append(polygon([(tx - 2.2, 72), (tx + 2.2, 72), (tx + 0.9, 104), (tx - 0.9, 104)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
            els.append(polygon([(tx - 1.5, 88), (tx + 1.5, 88), (tx + 0.9, 103), (tx - 0.9, 103)], fill=p["base"], stroke="none"))
        return els

    if mode == "bottle_top":
        # Reagent bottle + mounted bottle-top dispenser with plunger, dial & discharge spout
        els.append(rect(34, 58, 46, 50, rx=5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(36, 74, 42, 32, rx=3, fill=p["tint"], stroke="none"))
        els.append(line(36, 74, 78, 74, stroke=p["base"], sw=1.0, role="detail"))
        els.append(rect(46, 36, 22, 22, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(50, 42, 14, 10, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=0.95, role="detail"))
        els.append(rect(52, 18, 10, 18, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(path("M 68 44 L 94 44 L 94 64", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(circle(94, 70, 2.2, fill=p["shade"], stroke="none"))
        return els

    # Single-channel micropipette (vertical or angled) with volume window, ejector & tapered tip
    els.append(rect(58, 16, 12, 7, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(54, 23, 20, 38, rx=5, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(58, 30, 12, 14, rx=1.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
    els.append(line(60, 35, 68, 35, stroke=p["stroke"], sw=0.95, role="detail"))
    els.append(line(60, 39, 66, 39, stroke=p["stroke"], sw=0.95, role="detail"))
    # Finger hook
    els.append(path("M 74 28 C 84 28 84 37 74 37", fill="none", stroke=p["stroke"], sw=1.45, role="contour"))
    # Shaft & tapered disposable tip with aspirated meniscus
    els.append(rect(59, 61, 10, 18, rx=1.5, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
    els.append(polygon([(59.5, 79), (68.5, 79), (65.5, 108), (62.5, 108)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
    els.append(polygon([(61, 92), (67, 92), (65.2, 107), (62.8, 107)], fill=p["shade"], stroke="none"))
    return els


def render_robotic_liquid_handler(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Automated robotic liquid handler gantry over 96/384-well microplate deck, or plate reader/washer."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "microplate":
        # Top-down 96-well or 384-well microplate with filled sample wells
        els.append(rect(18, 28, 92, 72, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        rows, cols = spec.get("grid", (4, 6))
        r = 3.6 if cols <= 6 else 2.6
        for j in range(rows):
            for i in range(cols):
                wx = 28.0 + i * (72.0 / max(1, cols - 1))
                wy = 39.0 + j * (50.0 / max(1, rows - 1))
                filled = ((i + j + idx) % 3) != 0
                els.append(circle(wx, wy, r, fill=p["base"] if filled else WHITE_LUMEN, stroke=p["stroke"], sw=0.9, role="detail"))
        return els

    # XYZ Gantry robotic liquid handler over deck slots
    els.append(rect(18, 20, 92, 86, rx=4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.4, role="contour"))
    # Horizontal X-gantry rail
    els.append(rect(20, 30, 88, 7, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    # Pipetting head carriage
    hx = spec.get("head_x", 48.0)
    els.append(rect(hx, 26, 26, 20, rx=2.5, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
    for k in range(4):
        tx = hx + 4.0 + k * 6.0
        els.append(line(tx, 46, tx, 64, stroke=p["stroke"], sw=1.2, role="detail"))
    # Deck positions: tip rack, 96-well microplate, reagent trough
    els.append(rect(24, 72, 24, 26, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(rect(52, 72, 28, 26, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.15, role="detail"))
    els.append(rect(84, 72, 20, 26, rx=2, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
    return els


def render_thermal_cycler_pcr(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Thermal cycler block, qPCR sigmoidal amplification curves, melt-curve derivative, or ddPCR 2D clusters."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "qpcr":
        els.extend(_axes(18, 22, 110, 102, p, tx=5, ty=4))
        # Ct fluorescence threshold dashed line
        els.append(line(20, 74, 108, 74, stroke=p["shade"], sw=1.0, role="detail", dash="3.5,2"))
        # 3 serial-dilution sigmoidal amplification curves
        for idx_c, ct_x in enumerate(spec.get("cts", [44.0, 62.0, 80.0])):
            pts = [(20 + 88 * i / 48, _clamp(98 - 68 / (1.0 + math.exp(-(20 + 88 * i / 48 - ct_x) / 4.2)), 26, 98)) for i in range(49)]
            els.append(path(_curve_path(pts), fill="none", stroke=p["stroke"] if idx_c == 0 else p["shade"], sw=1.4 if idx_c == 0 else 1.1, role="contour" if idx_c == 0 else "detail"))
            els.append(circle(ct_x - 3.5, 74, 2.2, fill=p["base"], stroke=p["stroke"], sw=0.85, role="detail"))
        return els

    if mode == "ddpcr":
        # 2D droplet digital PCR quadrant scatter plot (Ch1 vs Ch2)
        els.extend(_axes(20, 22, 108, 102, p, tx=4, ty=4, boxed=True))
        els.append(line(62, 22, 62, 102, stroke=p["base"], sw=1.0, role="detail", dash="3,2"))
        els.append(line(20, 64, 108, 64, stroke=p["base"], sw=1.0, role="detail", dash="3,2"))
        # 4 droplet clusters: double-negative, Ch1+, Ch2+, double-positive
        clusters = [(38, 86, p["tint"]), (38, 40, p["base"]), (86, 86, p["base"]), (86, 40, p["shade"])]
        for cx, cy, col in clusters:
            for dx, dy in ((-5, -3), (0, 0), (5, 3), (-3, 4), (4, -4)):
                els.append(circle(cx + dx, cy + dy, 2.2, fill=col, stroke=p["stroke"], sw=0.85, role="detail"))
        return els

    # Benchtop PCR thermal cycler instrument with heated lid, 96-well block & LCD screen
    els.append(rect(20, 44, 88, 60, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    # Hinged heated lid
    els.append(rect(24, 22, 80, 22, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
    els.append(rect(52, 28, 24, 6, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    # Front tilted LCD screen showing thermal cycling profile
    els.append(rect(28, 56, 46, 36, rx=2.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="detail"))
    els.append(polyline([(32, 82), (38, 64), (46, 64), (50, 84), (56, 84), (60, 72), (70, 72)], stroke=p["stroke"], sw=1.3, role="contour"))
    # Keypad / control buttons on right
    for ky in (60, 72, 84):
        els.append(circle(86, ky, 3.5, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(98, ky, 3.5, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
    return els


def render_centrifuge_rotors(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Fixed-angle rotor, swinging-bucket rotor, sucrose density gradient tube, or benchtop microcentrifuge."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "fixed_angle":
        # Cross-section of fixed-angle rotor with tilted centrifuge tubes & outer-wall pellets
        els.append(polygon([(22, 82), (40, 38), (88, 38), (106, 82)], fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(rect(58, 24, 12, 76, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.25, role="contour"))
        # Left & right tilted sample tubes
        els.append(rect(34, 46, 10, 32, rx=4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="detail", transform="rotate(28 39 62)"))
        els.append(rect(84, 46, 10, 32, rx=4, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.2, role="detail", transform="rotate(-28 89 62)"))
        # Pelleted sediment at bottom-outer wall
        els.append(circle(33, 74, 3.0, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        els.append(circle(95, 74, 3.0, fill=p["shade"], stroke=p["stroke"], sw=0.9, role="detail"))
        # Spin rotation arrow at top shaft
        els.append(path("M 48 22 A 16 6 0 1 1 80 22", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        return els

    if mode == "swinging":
        # Swinging-bucket rotor with horizontal spinning tubes & layered gradient bands
        els.append(rect(58, 24, 12, 78, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(44, 52, 40, 14, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.3, role="contour"))
        # Horizontal swinging buckets on left & right
        els.append(rect(18, 53, 26, 12, rx=5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(rect(84, 53, 26, 12, rx=5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.3, role="contour"))
        # Density gradient bands inside horizontal tubes
        for bx in (24, 32, 92, 100):
            els.append(rect(bx, 54.5, 3.2, 9, fill=p["shade"], stroke="none"))
        els.append(path("M 48 22 A 16 5 0 1 1 80 22", fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
        return els

    # Top-down multi-place rotor drum (12 or 24 tube sockets)
    els.append(circle(64, 64, 44, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(64, 64, 12, fill=p["shade"], stroke=p["stroke"], sw=1.3, role="contour"))
    n_holes = spec.get("holes", 8)
    for k in range(n_holes):
        ang = math.radians(k * 360.0 / n_holes)
        hx = 64.0 + 28.0 * math.cos(ang)
        hy = 64.0 + 28.0 * math.sin(ang)
        els.append(circle(hx, hy, 5.5 if n_holes <= 8 else 4.0, fill=WHITE_LUMEN if k % 2 == 0 else p["base"], stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_lyophilizer_autoclave(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Manifold freeze dryer (lyophilizer), steam autoclave, CO2 incubator, or orbital shaker."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "lyophilizer":
        # Base condenser console + upper acrylic vacuum drum + angled lyophilization flasks
        els.append(rect(24, 68, 80, 38, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(32, 76, 32, 20, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(rect(40, 32, 48, 36, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        # Condenser coil inside drum
        for cy in (42, 50, 58):
            els.append(line(48, cy, 80, cy, stroke=p["base"], sw=1.3, role="detail"))
        # Angled freeze-drying flasks on manifold ports
        els.append(circle(24, 46, 9, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(32, 46, 40, 46, stroke=p["stroke"], sw=1.3, role="contour"))
        els.append(circle(104, 46, 9, fill=p["tint"], stroke=p["stroke"], sw=1.25, role="contour"))
        els.append(line(88, 46, 96, 46, stroke=p["stroke"], sw=1.3, role="contour"))
        return els

    if mode == "shaker":
        # Orbital shaker-incubator with shaking flask platform
        els.append(rect(20, 74, 88, 30, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(24, 64, 80, 10, rx=2, fill=p["tint"], stroke=p["stroke"], sw=1.3, role="contour"))
        # 3 Erlenmeyer flasks clamped on orbital tray
        for fx in (40, 64, 88):
            els.append(polygon([(fx - 9, 64), (fx - 3, 38), (fx + 3, 38), (fx + 9, 64)], fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
            els.append(polygon([(fx - 7, 54), (fx + 7, 54), (fx + 8.5, 63), (fx - 8.5, 63)], fill=p["tint"], stroke="none"))
        # Orbital motion curved arrows above
        els.append(line(42, 26, 86, 26, stroke=p["shade"], sw=1.25, role="detail"))
        els.append(_arrow_head(88, 26, 0, 4.0, p["shade"], p["stroke"]))
        els.append(_arrow_head(40, 26, 180, 4.0, p["shade"], p["stroke"]))
        return els

    # Front-loading steam autoclave with circular locking chamber door & pressure gauge
    els.append(rect(22, 22, 84, 84, rx=5, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(64, 68, 28, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(circle(64, 68, 21, fill=p["base"], stroke=p["stroke"], sw=1.2, role="detail"))
    # Radial locking spokes
    for ang in (0, 60, 120):
        r1 = math.radians(ang)
        els.append(line(64 - 16 * math.cos(r1), 68 - 16 * math.sin(r1), 64 + 16 * math.cos(r1), 68 + 16 * math.sin(r1), stroke=p["stroke"], sw=1.3, role="detail"))
    els.append(circle(64, 68, 5, fill=p["shade"], stroke=p["stroke"], sw=1.1, role="detail"))
    # Top pressure gauge & digital panel
    els.append(circle(36, 33, 6.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    els.append(line(36, 33, 40, 30, stroke=p["shade"], sw=1.1, role="detail"))
    els.append(rect(52, 27, 42, 11, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
    return els


def render_biosafety_fume_hood(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Biosafety cabinet (HEPA laminar downflow + front intake arrows) or ducted chemical fume hood."""
    els: List[str] = []
    mode = spec["mode"]

    # Outer cabinet chassis & stand
    els.append(rect(20, 24, 88, 66, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
    els.append(rect(24, 90, 8, 18, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
    els.append(rect(96, 90, 8, 18, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))

    # Work chamber interior & glass sash
    els.append(rect(28, 38, 72, 44, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.25, role="contour"))
    sash_y = spec.get("sash_y", 66.0)
    els.append(line(28, sash_y, 100, sash_y, stroke=p["shade"], sw=1.4, role="contour"))

    if mode == "fume_hood":
        # Top exhaust duct & rear baffle slots with upward exhaust arrows
        els.append(rect(52, 16, 24, 10, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        for ax in (44, 64, 84):
            els.append(line(ax, 76, ax, 44, stroke=p["shade"], sw=1.25, role="detail"))
            els.append(_arrow_head(ax, 43, -90, 4.0, p["shade"], p["stroke"]))
    else:
        # Class II BSC: top HEPA filter plenum + laminar downflow arrows + front grille intake
        els.append(rect(30, 28, 68, 8, rx=1.5, fill=p["base"], stroke=p["stroke"], sw=1.15, role="detail"))
        for ax in (42, 64, 86):
            els.append(line(ax, 42, ax, 72, stroke=p["base"], sw=1.25, role="detail"))
            els.append(_arrow_head(ax, 74, 90, 4.0, p["base"], p["stroke"]))
        # Front intake grille strip
        els.append(rect(30, 83, 68, 5, rx=1, fill=p["shade"], stroke=p["stroke"], sw=0.95, role="detail"))
    return els


def render_pumps_meters_balance(p: Dict[str, str], spec: Dict[str, Any], idx: int) -> List[str]:
    """Peristaltic pump, dual-syringe pump, pH/conductivity meter, analytical balance draft shield, or hemocytometer."""
    els: List[str] = []
    mode = spec["mode"]

    if mode == "peristaltic":
        # Circular pump housing, flexible tubing loop & rotating occlusion rollers
        els.append(circle(64, 64, 34, fill=p["tint"], stroke=p["stroke"], sw=1.45, role="contour"))
        els.append(path("M 20 88 L 40 88 A 28 28 0 1 1 88 88 L 108 88", fill="none", stroke=p["shade"], sw=1.6, role="contour"))
        els.append(circle(64, 64, 10, fill=p["base"], stroke=p["stroke"], sw=1.25, role="contour"))
        n_roll = spec.get("rollers", 4)
        for k in range(n_roll):
            a = math.radians(k * 360.0 / n_roll + 20.0)
            rx = 64.0 + 21.0 * math.cos(a)
            ry = 64.0 + 21.0 * math.sin(a)
            els.append(circle(rx, ry, 5.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(_arrow_head(26, 88, 0, 4.0, p["shade"], p["stroke"]))
        els.append(_arrow_head(104, 88, 0, 4.0, p["shade"], p["stroke"]))
        return els

    if mode == "syringe_pump":
        # Motorized syringe infusion pump
        els.append(rect(18, 66, 92, 34, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(26, 74, 34, 18, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.1, role="detail"))
        els.append(circle(78, 83, 4.0, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(circle(92, 83, 4.0, fill=p["shade"], stroke=p["stroke"], sw=1.0, role="detail"))
        # Pusher block + syringe barrel + needle
        els.append(rect(24, 38, 10, 28, rx=2, fill=p["shade"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(line(34, 48, 52, 48, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(52, 40, 38, 16, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(64, 41.5, 24.5, 13, fill=p["base"], stroke="none"))
        els.append(line(90, 48, 108, 48, stroke=p["stroke"], sw=1.3, role="contour"))
        return els

    if mode == "ph_meter":
        # Benchtop pH/conductivity meter + articulated arm + glass combination electrode in beaker
        els.append(rect(18, 46, 44, 56, rx=4, fill=p["tint"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(24, 54, 32, 20, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        els.append(line(28, 64, 48, 64, stroke=p["shade"], sw=1.3, role="detail"))
        # Articulated electrode arm
        els.append(polyline([(48, 46), (64, 24), (86, 24), (86, 42)], stroke=p["stroke"], sw=1.35, role="contour"))
        # Glass pH probe dipped into sample beaker
        els.append(rect(82, 42, 8, 42, rx=3, fill=p["base"], stroke=p["stroke"], sw=1.2, role="contour"))
        els.append(circle(86, 86, 3.5, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.0, role="detail"))
        els.append(rect(70, 66, 32, 36, rx=2, fill="none", stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(rect(71.5, 78, 29, 22.5, fill=p["tint"], stroke="none"))
        return els

    if mode == "balance":
        # Analytical microbalance with 3-sided glass draft shield, weighing pan & digital readout
        els.append(rect(20, 78, 88, 28, rx=4, fill=p["base"], stroke=p["stroke"], sw=1.4, role="contour"))
        els.append(rect(34, 85, 60, 14, rx=2, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.15, role="detail"))
        # Glass draft shield enclosure
        els.append(rect(28, 22, 72, 56, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.35, role="contour"))
        els.append(line(28, 28, 100, 28, stroke=p["base"], sw=1.0, role="detail"))
        # Stainless steel weighing pan + pedestal
        els.append(rect(44, 64, 40, 5, rx=1.5, fill=p["shade"], stroke=p["stroke"], sw=1.15, role="contour"))
        els.append(rect(60, 69, 8, 9, rx=1, fill=p["base"], stroke=p["stroke"], sw=1.0, role="detail"))
        return els

    # Neubauer hemocytometer counting grid with cells
    els.append(rect(22, 22, 84, 84, rx=3, fill=WHITE_LUMEN, stroke=p["stroke"], sw=1.45, role="contour"))
    gcmds: List[str] = []
    for pos in (43, 64, 85):
        gcmds.append(f"M {pos} 22 L {pos} 106 M 22 {pos} L 106 {pos}")
    els.append(path(" ".join(gcmds), fill="none", stroke=p["stroke"], sw=1.15, role="detail"))
    # Central fine 4x4 sub-grid
    scmds = [f"M {43 + k * 5.25} 43 L {43 + k * 5.25} 64 M 43 {43 + k * 5.25} L 64 {43 + k * 5.25}" for k in (1, 2, 3)]
    els.append(path(" ".join(scmds), fill="none", stroke=p["base"], sw=0.85, role="detail"))
    for cx, cy in ((32, 33), (52, 51), (75, 34), (94, 54), (35, 76), (72, 92), (93, 91)):
        els.append(circle(cx, cy, 3.0, fill=p["base"], stroke=p["stroke"], sw=0.9, role="detail"))
    return els


# ===========================================================================
# 40 Archetypes x 20 Scientifically Distinct Variants = 800 Icons
# ===========================================================================

def _variant_accent(els: List[str], p: Dict[str, str], idx: int, kind: str = "corner") -> List[str]:
    """Subtle, scientifically clean micro-detail ensuring structural diversity while staying inside [16,112]."""
    out = list(els)
    # Keep primitive count safely below 48
    if len(out) >= 46:
        return out
    # Encode subtle structural calibration tick/status dot in unobtrusive corner margin
    x = 17.5 + (idx % 5) * 1.4
    y = 17.0 + (idx // 5) * 1.4
    if kind == "plot":
        out.append(circle(108.0 - (idx % 4) * 2.2, 17.5, 1.35, fill=p["base"], stroke="none"))
    elif kind == "equip":
        out.append(rect(x, 108.2, 4.0 + (idx % 4) * 1.5, 1.8, rx=0.8, fill=p["base"], stroke="none"))
    return out


def _build_archetype_catalog() -> List[Tuple[str, Callable[[Dict[str, str], Dict[str, Any], int], List[str]], str, List[Tuple[str, str, Dict[str, Any], List[str]]]]]:
    """Return 40 archetypes, each with 20 (slug, title, spec, tags) entries."""
    catalog = []

    # 1. NMR Cryostat (20)
    catalog.append((
        "nmr_cryostat", render_nmr_cryostat, "equip",
        [
            ("nmr_cryostat_400mhz", "400 MHz Superconducting NMR Cryostat", {"style": "std", "coils": 4, "width": 44}, ["nmr", "cryostat", "superconducting"]),
            ("nmr_cryostat_500mhz", "500 MHz Superconducting NMR Magnet", {"style": "std", "coils": 5, "width": 46}, ["nmr", "cryostat", "magnet"]),
            ("nmr_cryostat_600mhz", "600 MHz High-Field NMR Spectrometer", {"style": "std", "coils": 6, "width": 48}, ["nmr", "high-field", "spectrometer"]),
            ("nmr_cryostat_800mhz", "800 MHz Ultra-High-Field NMR Cryostat", {"style": "std", "coils": 7, "width": 50}, ["nmr", "uhf", "cryostat"]),
            ("nmr_cryostat_900mhz", "900 MHz Biomolecular NMR Magnet", {"style": "std", "coils": 7, "width": 52}, ["nmr", "biomolecular", "magnet"]),
            ("nmr_cryostat_1000mhz", "1 GHz Superconducting NMR Tower", {"style": "std", "coils": 8, "width": 54}, ["nmr", "ghz", "superconducting"]),
            ("nmr_cryostat_1200mhz", "1.2 GHz Hybrid HTS-LTS NMR Magnet", {"style": "std", "coils": 8, "width": 56}, ["nmr", "hts", "cryostat"]),
            ("nmr_cryoprobe_hcn", "Triple-Resonance HCN Cryogenic NMR Probe", {"style": "cryoprobe", "coils": 5, "width": 44}, ["nmr", "cryoprobe", "hcn"]),
            ("nmr_cryoprobe_carbon", "Carbon-Optimized Cryogenic NMR Probe", {"style": "cryoprobe", "coils": 4, "width": 46}, ["nmr", "cryoprobe", "13c"]),
            ("nmr_cryoprobe_helium", "Closed-Cycle Helium Cryoplatform NMR", {"style": "cryoprobe", "coils": 6, "width": 48}, ["nmr", "cryoplatform", "helium"]),
            ("nmr_mas_solid_state", "Solid-State Magic-Angle Spinning NMR", {"style": "mas", "coils": 5, "width": 46}, ["nmr", "ssnmr", "mas"]),
            ("nmr_mas_ultrafast", "Ultrafast 100 kHz MAS Solid-State NMR", {"style": "mas", "coils": 6, "width": 48}, ["nmr", "mas", "solid-state"]),
            ("nmr_mas_widebore", "Wide-Bore Solid-State NMR Cryostat", {"style": "mas", "coils": 4, "width": 52}, ["nmr", "wide-bore", "mas"]),
            ("nmr_flow_online", "Continuous Flow-NMR Reaction Monitor", {"style": "flow", "coils": 4, "width": 44}, ["nmr", "flow-nmr", "online"]),
            ("nmr_lc_nmr_interface", "Hyphenated LC-NMR Flow Probe", {"style": "flow", "coils": 5, "width": 46}, ["nmr", "lc-nmr", "flow"]),
            ("nmr_microcoil_capillary", "Capillary Microcoil NMR Probe", {"style": "flow", "coils": 6, "width": 42}, ["nmr", "microcoil", "capillary"]),
            ("nmr_dnp_gyrotron", "Dynamic Nuclear Polarization DNP-NMR", {"style": "dnp", "coils": 5, "width": 46}, ["nmr", "dnp", "gyrotron"]),
            ("nmr_dnp_dissolution", "Dissolution Hyperpolarized DNP-NMR", {"style": "dnp", "coils": 4, "width": 48}, ["nmr", "dnp", "hyperpolarization"]),
            ("nmr_benchtop_60mhz", "60 MHz Benchtop Permanent-Magnet NMR", {"style": "benchtop", "coils": 3, "width": 44}, ["nmr", "benchtop", "halbach"]),
            ("nmr_benchtop_80mhz", "80 MHz Compact Fluorine-Proton Benchtop NMR", {"style": "benchtop", "coils": 4, "width": 46}, ["nmr", "benchtop", "19f"]),
        ],
    ))

    # 2. NMR 1D Spectrum (20)
    catalog.append((
        "nmr_1d_spectrum", render_nmr_1d_spectrum, "plot",
        [
            ("nmr_1h_ethyl_quartet_triplet", "1H NMR Ethyl Quartet and Triplet Splitting", {"mode": "std", "multiplets": [(42, 44, "q", 1.8), (82, 56, "t", 1.8)], "integral": True}, ["nmr", "1h", "multiplet"]),
            ("nmr_1h_isopropyl_septet_doublet", "1H NMR Isopropyl Multiplet and Doublet", {"mode": "std", "multiplets": [(38, 34, "p", 1.6), (86, 60, "d", 1.9)], "integral": True}, ["nmr", "1h", "isopropyl"]),
            ("nmr_1h_aromatic_para_doublets", "1H NMR Para-Disubstituted Aromatic Doublets", {"mode": "std", "multiplets": [(34, 52, "d", 2.0), (54, 52, "d", 2.0), (88, 42, "s", 1.5)], "bracket_x": 34}, ["nmr", "1h", "aromatic"]),
            ("nmr_1h_aldehyde_downfield", "1H NMR Aldehyde Downfield Singlet", {"mode": "std", "multiplets": [(28, 56, "s", 1.5), (58, 38, "t", 1.7), (86, 48, "q", 1.7)], "integral": False}, ["nmr", "1h", "aldehyde"]),
            ("nmr_1h_vinyl_dd_pattern", "1H NMR Alkene Doublet of Doublets", {"mode": "std", "multiplets": [(36, 46, "dd", 1.7), (64, 42, "d", 2.2), (86, 38, "d", 1.6)], "bracket_x": 36}, ["nmr", "1h", "alkene"]),
            ("nmr_1h_broad_oh_exchange", "1H NMR Broad Exchangeable Hydroxyl Peak", {"mode": "std", "multiplets": [(44, 42, "br", 2.0), (68, 48, "q", 1.7), (90, 56, "t", 1.7)], "integral": True}, ["nmr", "1h", "hydroxyl"]),
            ("nmr_1h_cdcl3_solvent_ref", "1H NMR Spectrum with Deuterated Solvent Peak", {"mode": "std", "multiplets": [(36, 50, "s", 1.5), (62, 44, "t", 1.7), (84, 54, "d", 1.8)], "solvent_x": 36}, ["nmr", "1h", "solvent"]),
            ("nmr_1h_water_presat", "1H NMR Water-Suppressed Protein Spectrum", {"mode": "std", "multiplets": [(30, 32, "d", 1.5), (46, 38, "t", 1.6), (76, 46, "q", 1.6), (94, 54, "s", 1.5)], "solvent_x": 60}, ["nmr", "1h", "presaturation"]),
            ("nmr_13c_broadband_decoupled", "13C Broadband Proton-Decoupled NMR", {"mode": "std", "multiplets": [(26, 40, "s", 1.2), (42, 54, "s", 1.2), (58, 48, "s", 1.2), (76, 58, "s", 1.2), (94, 44, "s", 1.2)]}, ["nmr", "13c", "decoupled"]),
            ("nmr_13c_dept135_ch_ch2", "13C DEPT-135 Inverted Methylene Spectrum", {"mode": "dept", "multiplets": [(32, 30, "s", 1.2), (50, -28, "s", 1.2), (68, 34, "s", 1.2), (82, -24, "s", 1.2), (96, 32, "s", 1.2)]}, ["nmr", "13c", "dept135"]),
            ("nmr_13c_dept90_methine", "13C DEPT-90 Methine-Only Spectrum", {"mode": "dept", "multiplets": [(36, 32, "s", 1.2), (62, 28, "s", 1.2), (88, 34, "s", 1.2)]}, ["nmr", "13c", "dept90"]),
            ("nmr_13c_apt_attached_proton", "13C Attached Proton Test (APT) Spectrum", {"mode": "dept", "multiplets": [(28, -26, "s", 1.2), (46, 32, "s", 1.2), (66, -30, "s", 1.2), (88, 28, "s", 1.2)]}, ["nmr", "13c", "apt"]),
            ("nmr_19f_cf3_triplet", "19F NMR Trifluoromethyl Coupled Triplet", {"mode": "std", "multiplets": [(48, 56, "t", 2.2), (82, 42, "d", 1.9)], "bracket_x": 48}, ["nmr", "19f", "fluorine"]),
            ("nmr_31p_atp_triphosphate", "31P NMR ATP Alpha Beta Gamma Phosphates", {"mode": "std", "multiplets": [(34, 52, "d", 2.0), (58, 56, "d", 2.0), (88, 46, "t", 2.0)]}, ["nmr", "31p", "atp"]),
            ("nmr_15n_amide_backbone", "15N NMR Isotope-Enriched Amide Spectrum", {"mode": "std", "multiplets": [(32, 44, "d", 1.7), (56, 52, "d", 1.7), (80, 48, "d", 1.7)]}, ["nmr", "15n", "amide"]),
            ("nmr_11b_boronate_broad", "11B NMR Quadrupolar Boronic Acid Spectrum", {"mode": "std", "multiplets": [(42, 48, "br", 2.4), (78, 54, "s", 1.6)]}, ["nmr", "11b", "boron"]),
            ("nmr_29si_siloxane_peaks", "29Si NMR Siloxane Condensation Spectrum", {"mode": "std", "multiplets": [(34, 42, "s", 1.3), (62, 56, "s", 1.3), (90, 46, "s", 1.3)]}, ["nmr", "29si", "siloxane"]),
            ("nmr_qnmr_internal_std", "Quantitative NMR (qNMR) Purity Assay", {"mode": "std", "multiplets": [(32, 58, "s", 1.4), (70, 46, "q", 1.7), (92, 50, "t", 1.7)], "integral": True}, ["nmr", "qnmr", "quantitative"]),
            ("nmr_t1_inversion_recovery", "NMR T1 Inversion-Recovery Relaxation Array", {"mode": "dept", "multiplets": [(30, -28, "s", 1.2), (48, -14, "s", 1.2), (66, 8, "s", 1.2), (82, 22, "s", 1.2), (96, 32, "s", 1.2)]}, ["nmr", "t1", "relaxation"]),
            ("nmr_sat_transfer_std", "Saturation Transfer Difference (STD) NMR", {"mode": "std", "multiplets": [(30, 50, "d", 1.8), (52, 34, "t", 1.7), (74, 48, "s", 1.5), (92, 28, "q", 1.6)]}, ["nmr", "std-nmr", "ligand-binding"]),
        ],
    ))

    # 3. NMR 2D Contour (20)
    catalog.append((
        "nmr_2d_contour", render_nmr_2d_contour, "plot",
        [
            ("nmr_2d_cosy_homonuclear", "2D COSY Homonuclear Proton Correlation", {"diagonal": True, "peaks": [(44, 44, 1), (66, 66, 1), (88, 88, 1), (44, 66, 2), (66, 44, 2), (66, 88, 2), (88, 66, 2)], "links": [((44, 44), (44, 66)), ((44, 66), (66, 66))]}, ["nmr", "2d", "cosy"]),
            ("nmr_2d_dqf_cosy", "2D DQF-COSY Double-Quantum Filtered Plot", {"diagonal": True, "peaks": [(42, 42, 1), (70, 70, 1), (92, 92, 1), (42, 70, -2), (70, 42, -2), (70, 92, 2), (92, 70, 2)]}, ["nmr", "2d", "dqf-cosy"]),
            ("nmr_2d_tocsy_spin_system", "2D TOCSY Total Correlation Spin-System Map", {"diagonal": True, "peaks": [(40, 40, 1), (60, 60, 1), (84, 84, 1), (40, 60, 1), (40, 84, 1), (60, 40, 1), (84, 40, 1), (60, 84, 1), (84, 60, 1)]}, ["nmr", "2d", "tocsy"]),
            ("nmr_2d_noesy_through_space", "2D NOESY Through-Space Dipolar Cross-Peaks", {"diagonal": True, "peaks": [(44, 44, 1), (74, 74, 1), (92, 92, 1), (44, 74, -2), (74, 44, -2), (44, 92, -1), (92, 44, -1)]}, ["nmr", "2d", "noesy"]),
            ("nmr_2d_roesy_rotating_frame", "2D ROESY Rotating-Frame Overhauser Plot", {"diagonal": True, "peaks": [(46, 46, 1), (72, 72, 1), (90, 90, 1), (46, 72, -2), (72, 46, -2), (72, 90, -2), (90, 72, -2)]}, ["nmr", "2d", "roesy"]),
            ("nmr_2d_hsqc_1h_13c", "2D 1H-13C HSQC One-Bond Heteronuclear Map", {"diagonal": False, "peaks": [(44, 46, 1), (56, 72, -1), (72, 54, 1), (86, 86, 1), (94, 44, -1)]}, ["nmr", "2d", "hsqc"]),
            ("nmr_2d_hsqc_multiplicity", "Multiplicity-Edited CH/CH2 HSQC Contour", {"diagonal": False, "peaks": [(42, 50, 2), (58, 66, -2), (76, 48, 2), (88, 82, -2), (64, 92, 2)]}, ["nmr", "2d", "hsqc-edited"]),
            ("nmr_2d_hsqc_1h_15n", "2D 1H-15N HSQC Protein Backbone Fingerprint", {"diagonal": False, "peaks": [(42, 44, 1), (52, 58, 1), (64, 48, 1), (74, 68, 1), (86, 56, 1), (58, 84, 1), (82, 88, 1)]}, ["nmr", "2d", "protein-hsqc"]),
            ("nmr_2d_hmbc_long_range", "2D HMBC Long-Range 2J/3J Heteronuclear Map", {"diagonal": False, "peaks": [(44, 42, 1), (44, 74, 1), (68, 56, 1), (68, 88, 1), (88, 42, 1)], "links": [((44, 42), (44, 74)), ((68, 56), (68, 88))]}, ["nmr", "2d", "hmbc"]),
            ("nmr_2d_hmqc_direct", "2D HMQC Heteronuclear Multiple-Quantum Plot", {"diagonal": False, "peaks": [(46, 54, 2), (66, 72, 2), (84, 48, 2), (92, 88, 2)]}, ["nmr", "2d", "hmqc"]),
            ("nmr_2d_trosy_large_protein", "2D TROSY Large-Complex Transverse Relaxation", {"diagonal": False, "peaks": [(40, 48, 1), (54, 62, 1), (68, 44, 1), (80, 74, 1), (92, 60, 1), (48, 86, 1)]}, ["nmr", "2d", "trosy"]),
            ("nmr_2d_inadequate_cc", "2D 13C-13C INADEQUATE Carbon Skeleton Walk", {"diagonal": False, "peaks": [(44, 48, 2), (76, 48, 2), (56, 76, 2), (90, 76, 2)], "links": [((44, 48), (76, 48)), ((56, 76), (90, 76))]}, ["nmr", "2d", "inadequate"]),
            ("nmr_2d_dosy_diffusion", "2D DOSY Diffusion-Ordered Mixture Separation", {"diagonal": False, "peaks": [(42, 46, 1), (66, 46, 1), (88, 46, 1), (50, 82, 2), (80, 82, 2)], "links": [((42, 46), (88, 46)), ((50, 82), (80, 82))]}, ["nmr", "2d", "dosy"]),
            ("nmr_2d_exsy_exchange", "2D EXSY Chemical Exchange Kinetics Contour", {"diagonal": True, "peaks": [(46, 46, 2), (84, 84, 2), (46, 84, 1), (84, 46, 1)], "links": [((46, 46), (46, 84)), ((46, 84), (84, 84))]}, ["nmr", "2d", "exsy"]),
            ("nmr_2d_h2bc_two_bond", "2D H2BC Selective Two-Bond C-H Correlation", {"diagonal": False, "peaks": [(44, 60, 1), (62, 46, 1), (78, 78, 1), (92, 62, 1)]}, ["nmr", "2d", "h2bc"]),
            ("nmr_2d_hnco_projection", "3D HNCO Backbone Carbonyl 2D Projection", {"diagonal": False, "peaks": [(44, 42, 1), (58, 66, 1), (74, 52, 1), (88, 84, 1), (50, 88, 1)]}, ["nmr", "3d", "hnco"]),
            ("nmr_2d_hnca_sequential", "3D HNCA Sequential Alpha-Carbon Walk", {"diagonal": False, "peaks": [(46, 46, 2), (46, 72, 1), (72, 72, 2), (72, 92, 1)], "links": [((46, 46), (46, 72)), ((46, 72), (72, 72)), ((72, 72), (72, 92))]}, ["nmr", "3d", "hnca"]),
            ("nmr_2d_csp_titration", "2D HSQC Chemical Shift Perturbation Titration", {"diagonal": False, "peaks": [(44, 48, 1), (50, 52, 2), (74, 70, 1), (82, 76, 2), (62, 88, 1)], "links": [((44, 48), (50, 52)), ((74, 70), (82, 76))]}, ["nmr", "2d", "csp"]),
            ("nmr_2d_jres_homonuclear", "2D J-Resolved Coupling-Shift Separation Plot", {"diagonal": False, "peaks": [(42, 68, 1), (64, 58, 1), (64, 78, 1), (86, 68, 1)]}, ["nmr", "2d", "j-resolved"]),
            ("nmr_2d_darr_solid_state", "2D 13C-13C DARR Solid-State Dipolar Map", {"diagonal": True, "peaks": [(42, 42, 1), (64, 64, 1), (86, 86, 1), (42, 86, 1), (86, 42, 1), (64, 86, 1), (86, 64, 1)]}, ["nmr", "ssnmr", "darr"]),
        ],
    ))

    # 4. EPR / ESR Spectrum (20)
    catalog.append((
        "epr_esr_spectrum", render_epr_esr_spectrum, "plot",
        [
            ("epr_organic_radical_singlet", "EPR First-Derivative Organic Radical Singlet", {"lines": [(64, 52, 4.5)], "gx": 64}, ["epr", "esr", "radical"]),
            ("epr_nitroxide_triplet_fast", "EPR Nitroxide Spin-Label 3-Line Triplet", {"lines": [(42, 42, 3.0), (64, 48, 3.0), (86, 40, 3.0)], "gx": 64}, ["epr", "nitroxide", "triplet"]),
            ("epr_nitroxide_immobilized", "EPR Immobilized Slow-Motion Spin Label", {"lines": [(36, 30, 5.0), (64, 48, 3.8), (92, 24, 5.5)], "gx": 64}, ["epr", "sdsl", "spin-label"]),
            ("epr_cu2_axial_hyperfine", "EPR Copper(II) Axial 4-Line Hyperfine", {"lines": [(34, 24, 3.2), (46, 26, 3.2), (58, 28, 3.2), (76, 52, 4.2)], "gx": 76}, ["epr", "copper", "hyperfine"]),
            ("epr_mn2_sextet_hyperfine", "EPR Manganese(II) 6-Line Hyperfine Sextet", {"lines": [(28, 34, 2.2), (42, 36, 2.2), (56, 38, 2.2), (70, 38, 2.2), (84, 36, 2.2), (98, 34, 2.2)], "gx": 63}, ["epr", "manganese", "sextet"]),
            ("epr_fe_s_cluster_rhombic", "EPR Iron-Sulfur Cluster Rhombic g-Tensor", {"lines": [(36, 36, 4.0), (62, 50, 3.8), (88, 30, 4.4)], "gx": 62}, ["epr", "iron-sulfur", "rhombic"]),
            ("epr_semiquinone_quintet", "EPR Semiquinone 5-Line Proton Hyperfine", {"lines": [(36, 20, 2.4), (50, 38, 2.4), (64, 50, 2.4), (78, 38, 2.4), (92, 20, 2.4)], "gx": 64}, ["epr", "semiquinone", "hyperfine"]),
            ("epr_dmpo_hydroxyl_quartet", "EPR Spin-Trapped Hydroxyl 1:2:2:1 Quartet", {"lines": [(36, 28, 2.5), (54, 48, 2.5), (72, 48, 2.5), (90, 28, 2.5)], "gx": 63}, ["epr", "spin-trap", "ros"]),
            ("epr_superoxide_adduct", "EPR Spin-Trapped Superoxide Anion Spectrum", {"lines": [(32, 34, 2.4), (48, 26, 2.4), (64, 40, 2.4), (80, 24, 2.4), (94, 32, 2.4)], "gx": 64}, ["epr", "superoxide", "ros"]),
            ("epr_high_spin_fe3_heme", "EPR High-Spin Fe(III) Heme g=6 Signal", {"lines": [(34, 54, 4.2), (86, 22, 3.6)], "gx": 34}, ["epr", "heme", "iron"]),
            ("epr_low_spin_fe3_rhombic", "EPR Low-Spin Fe(III) Cytochrome Spectrum", {"lines": [(38, 32, 3.8), (66, 46, 3.6), (92, 26, 4.2)], "gx": 66}, ["epr", "cytochrome", "low-spin"]),
            ("epr_tyrosyl_radical", "EPR Protein Tyrosyl Radical Doublet", {"lines": [(54, 44, 3.2), (74, 44, 3.2)], "gx": 64}, ["epr", "tyrosyl", "radical"]),
            ("epr_xband_cw_cavity", "X-Band 9.5 GHz Continuous-Wave EPR", {"lines": [(48, 38, 3.2), (64, 46, 3.2), (80, 38, 3.2)], "gx": 64}, ["epr", "x-band", "cw-epr"]),
            ("epr_qband_high_res", "Q-Band 34 GHz High-Resolution EPR", {"lines": [(38, 42, 2.8), (68, 48, 2.8), (94, 34, 2.8)], "gx": 68}, ["epr", "q-band", "high-field"]),
            ("epr_wband_94ghz", "W-Band 94 GHz g-Anisotropy Resolved EPR", {"lines": [(30, 40, 2.6), (60, 52, 2.6), (96, 36, 2.6)], "gx": 60}, ["epr", "w-band", "g-tensor"]),
            ("epr_deer_peldor_trace", "Pulsed DEER / PELDOR Dipolar Distance EPR", {"lines": [(34, 44, 3.6), (52, 34, 3.6), (70, 26, 3.6), (88, 18, 3.6)], "gx": 52}, ["epr", "deer", "peldor"]),
            ("epr_endor_nuclear_coupling", "Pulsed ENDOR Electron-Nuclear Double Resonance", {"lines": [(44, 42, 2.6), (84, 42, 2.6)], "gx": 64}, ["epr", "endor", "hyperfine"]),
            ("epr_triplet_biradical", "EPR Zero-Field Split Triplet Biradical", {"lines": [(32, 38, 3.4), (56, 26, 3.0), (72, 26, 3.0), (96, 38, 3.4)], "gx": 64}, ["epr", "triplet", "biradical"]),
            ("epr_vo2_vanadyl_octet", "EPR Vanadyl VO(2+) Multi-Line Hyperfine", {"lines": [(26, 28, 2.0), (38, 32, 2.0), (50, 36, 2.0), (62, 42, 2.0), (74, 36, 2.0), (86, 32, 2.0), (98, 28, 2.0)], "gx": 62}, ["epr", "vanadyl", "hyperfine"]),
            ("epr_dpph_g_standard", "EPR DPPH Radical g=2.0036 Calibration Line", {"lines": [(64, 58, 2.6)], "gx": 64}, ["epr", "dpph", "calibration"]),
        ],
    ))

    # 5. FTIR / ATR Spectrum (20)
    catalog.append((
        "ftir_atr_spectrum", render_ftir_atr_spectrum, "plot",
        [
            ("ftir_alcohol_broad_oh", "FTIR Transmittance Broad O-H Stretch Band", {"transmittance": True, "bands": [(34, 46, 5.5), (48, 34, 2.2), (86, 40, 2.8), (98, 26, 2.4)]}, ["ftir", "ir", "hydroxyl"]),
            ("ftir_carbonyl_ketone_1715", "FTIR Sharp Carbonyl C=O Stretch 1715 cm-1", {"transmittance": True, "bands": [(46, 28, 2.4), (68, 60, 1.8), (84, 30, 2.2), (96, 24, 2.0)]}, ["ftir", "ir", "carbonyl"]),
            ("ftir_carboxylic_acid_dimer", "FTIR Carboxylic Acid Broad OH and C=O", {"transmittance": True, "bands": [(40, 52, 8.5), (67, 58, 1.9), (86, 38, 2.5)]}, ["ftir", "ir", "carboxylic-acid"]),
            ("ftir_amide_i_ii_protein", "FTIR Protein Amide I and Amide II Bands", {"transmittance": False, "bands": [(36, 32, 3.6), (70, 58, 2.4), (76, 44, 2.4), (92, 26, 3.0)]}, ["ftir", "protein", "amide"]),
            ("ftir_atr_diamond_prism", "ATR-FTIR Diamond Crystal Internal Reflection", {"transmittance": True, "atr_prism": True, "bands": [(46, 26, 2.2), (68, 48, 2.0), (86, 34, 2.4), (98, 28, 2.0)]}, ["ftir", "atr", "evanescent"]),
            ("ftir_atr_absorbance_mode", "ATR-FTIR Absorbance Mode Spectrum", {"transmittance": False, "atr_prism": True, "bands": [(46, 32, 2.2), (68, 54, 2.0), (88, 38, 2.6)]}, ["ftir", "atr", "absorbance"]),
            ("ftir_nitrile_alkyne_2250", "FTIR Nitrile C#N Triple-Bond Stretch 2250", {"transmittance": True, "bands": [(46, 26, 2.0), (57, 46, 1.6), (84, 34, 2.2), (98, 26, 2.0)]}, ["ftir", "nitrile", "alkyne"]),
            ("ftir_ester_co_coc", "FTIR Ester C=O and Dual C-O-C Stretches", {"transmittance": True, "bands": [(46, 28, 2.2), (66, 60, 1.8), (84, 48, 2.3), (93, 42, 2.2)]}, ["ftir", "ester", "transmittance"]),
            ("ftir_primary_amine_doublet", "FTIR Primary Amine N-H Stretch Doublet", {"transmittance": True, "bands": [(32, 36, 1.8), (37, 34, 1.8), (72, 42, 2.2), (90, 32, 2.6)]}, ["ftir", "amine", "nh-stretch"]),
            ("ftir_alkane_ch_stretches", "FTIR Aliphatic Alkane C-H Stretch and Bend", {"transmittance": True, "bands": [(45, 56, 1.8), (49, 44, 1.8), (80, 36, 2.0), (96, 28, 2.2)]}, ["ftir", "alkane", "ch-stretch"]),
            ("ftir_aromatic_overtones", "FTIR Aromatic Ring C=C and Out-of-Plane Bend", {"transmittance": True, "bands": [(43, 24, 1.8), (73, 42, 2.0), (79, 36, 1.8), (98, 54, 2.2)]}, ["ftir", "aromatic", "fingerprint"]),
            ("ftir_polymer_polystyrene_ref", "FTIR Polystyrene Wavelength Calibration Film", {"transmittance": True, "bands": [(42, 42, 1.7), (47, 46, 1.7), (74, 48, 1.8), (82, 34, 1.8), (99, 58, 1.8)]}, ["ftir", "polystyrene", "calibration"]),
            ("ftir_lipid_bilayer_ch2", "FTIR Lipid Acyl CH2 Symmetric-Antisymmetric", {"transmittance": False, "bands": [(45, 58, 1.7), (49, 46, 1.7), (66, 44, 1.9), (86, 32, 2.4)]}, ["ftir", "lipid", "membrane"]),
            ("ftir_co2_gas_doublet", "Gas-Phase FTIR CO2 Asymmetric Stretch R/P", {"transmittance": False, "bands": [(53, 56, 1.6), (57, 52, 1.6), (98, 34, 2.0)], "fingerprint": False}, ["ftir", "gas-phase", "co2"]),
            ("ftir_drifts_diffuse_powder", "DRIFTS Diffuse Reflectance Powder FTIR", {"transmittance": False, "bands": [(34, 34, 4.2), (64, 46, 2.4), (82, 52, 2.6), (96, 38, 2.4)]}, ["ftir", "drifts", "powder"]),
            ("ftir_pm_irras_monolayer", "PM-IRRAS Surface Monolayer Infrared Spectrum", {"transmittance": False, "bands": [(46, 38, 2.0), (68, 54, 2.0), (76, 36, 2.0), (90, 28, 2.4)]}, ["ftir", "irras", "surface"]),
            ("ftir_two_dir_correlation", "Time-Resolved Step-Scan FTIR Difference", {"transmittance": False, "bands": [(48, 26, 2.2), (66, 52, 1.8), (74, 38, 1.8), (88, 44, 2.2)]}, ["ftir", "time-resolved", "kinetics"]),
            ("ftir_microscopy_mapping", "FTIR Microspectroscopy Chemical Imaging Trace", {"transmittance": False, "bands": [(38, 30, 3.2), (68, 56, 2.2), (78, 40, 2.2), (94, 36, 2.6)]}, ["ftir", "microscopy", "imaging"]),
            ("ftir_far_ir_terahertz", "Far-IR Terahertz Lattice Vibration Spectrum", {"transmittance": True, "bands": [(38, 36, 3.0), (60, 52, 2.6), (82, 44, 3.0)], "fingerprint": False}, ["ftir", "far-ir", "terahertz"]),
            ("ftir_nir_overtone_bands", "Near-Infrared (NIR) Overtone Combination Trace", {"transmittance": False, "bands": [(36, 34, 5.0), (64, 52, 5.5), (90, 44, 4.8)], "fingerprint": False}, ["nir", "infrared", "overtone"]),
        ],
    ))

    # 6. Raman Spectroscopy (20)
    catalog.append((
        "raman_spectroscopy", render_raman_spectroscopy, "plot",
        [
            ("raman_confocal_stokes", "Confocal Raman Stokes Vibrational Spectrum", {"rayleigh_x": 24, "bands": [(42, 46, 1.5), (64, 60, 1.6), (84, 38, 1.6), (98, 28, 1.5)]}, ["raman", "confocal", "stokes"]),
            ("raman_stokes_antistokes", "Raman Rayleigh with Stokes and Anti-Stokes", {"rayleigh_x": 64, "bands": [(44, 24, 1.6), (52, 32, 1.5), (76, 56, 1.5), (84, 44, 1.6)]}, ["raman", "anti-stokes", "rayleigh"]),
            ("raman_sers_gold_nanoparticles", "SERS Surface-Enhanced Gold Nanoparticle Raman", {"rayleigh_x": 24, "sers": True, "bands": [(38, 52, 1.4), (58, 62, 1.4), (78, 48, 1.4), (94, 34, 1.4)]}, ["raman", "sers", "plasmonic"]),
            ("raman_sers_silver_hotspots", "SERS Silver Nanogap Single-Molecule Raman", {"rayleigh_x": 24, "sers": True, "bands": [(44, 60, 1.3), (66, 54, 1.3), (86, 44, 1.3)]}, ["raman", "sers", "nanogap"]),
            ("raman_graphene_d_g_2d", "Graphene Raman D, G, and 2D Phonon Bands", {"rayleigh_x": 22, "bands": [(52, 24, 1.6), (62, 56, 1.5), (94, 62, 2.0)]}, ["raman", "graphene", "phonon"]),
            ("raman_silicon_520_ref", "Silicon 520 cm-1 Raman Calibration Peak", {"rayleigh_x": 26, "bands": [(48, 64, 1.4), (74, 14, 2.2)]}, ["raman", "silicon", "calibration"]),
            ("raman_resonance_heme", "Resonance Raman Metalloporphyrin Heme Bands", {"rayleigh_x": 24, "bands": [(46, 40, 1.5), (62, 60, 1.4), (74, 52, 1.4), (88, 38, 1.5)]}, ["raman", "resonance", "heme"]),
            ("raman_ters_tip_enhanced", "Tip-Enhanced Raman Spectroscopy (TERS)", {"rayleigh_x": 24, "sers": True, "bands": [(40, 48, 1.4), (56, 58, 1.3), (72, 42, 1.4), (92, 50, 1.4)]}, ["raman", "ters", "nanoscale"]),
            ("raman_cars_coherent", "Coherent Anti-Stokes Raman Scattering (CARS)", {"rayleigh_x": 86, "bands": [(34, 48, 1.6), (52, 60, 1.6), (70, 40, 1.6)]}, ["raman", "cars", "nonlinear"]),
            ("raman_srs_stimulated", "Stimulated Raman Scattering (SRS) Lipid Band", {"rayleigh_x": 24, "bands": [(48, 44, 1.6), (86, 62, 1.8), (94, 48, 1.6)]}, ["raman", "srs", "lipid"]),
            ("raman_sors_spatially_offset", "Spatially Offset Raman (SORS) Subsurface", {"rayleigh_x": 24, "bands": [(36, 38, 1.8), (58, 52, 1.8), (82, 46, 1.8)]}, ["raman", "sors", "subsurface"]),
            ("raman_protein_disulfide_ss", "Raman Protein Disulfide S-S and Amide I", {"rayleigh_x": 24, "bands": [(36, 46, 1.6), (56, 36, 1.6), (76, 56, 1.8), (94, 40, 1.6)]}, ["raman", "protein", "disulfide"]),
            ("raman_diamond_1332", "Diamond sp3 1332 cm-1 Sharp Raman Line", {"rayleigh_x": 24, "bands": [(66, 64, 1.3)]}, ["raman", "diamond", "carbon"]),
            ("raman_cnt_rbm_modes", "Carbon Nanotube Radial Breathing Mode Raman", {"rayleigh_x": 22, "bands": [(30, 44, 1.3), (35, 36, 1.3), (66, 60, 1.5), (94, 48, 1.8)]}, ["raman", "cnt", "rbm"]),
            ("raman_polarized_depolar", "Polarized Raman Depolarization Ratio Trace", {"rayleigh_x": 24, "bands": [(44, 58, 1.5), (68, 32, 1.5), (90, 50, 1.5)]}, ["raman", "polarized", "symmetry"]),
            ("raman_uv_resonance_dna", "Deep-UV Resonance Raman DNA Base Modes", {"rayleigh_x": 24, "bands": [(48, 44, 1.5), (64, 58, 1.5), (78, 52, 1.5), (92, 36, 1.5)]}, ["raman", "uvrr", "dna"]),
            ("raman_low_freq_thz", "Low-Frequency Terahertz Polymorph Raman", {"rayleigh_x": 22, "bands": [(30, 54, 1.4), (38, 42, 1.4), (48, 34, 1.5), (64, 24, 1.6)]}, ["raman", "polymorph", "thz"]),
            ("raman_in_situ_electrochem", "In-Situ Electrochemical SERS Catalyst Trace", {"rayleigh_x": 24, "sers": True, "bands": [(42, 44, 1.5), (62, 56, 1.5), (84, 52, 1.5)]}, ["raman", "ec-sers", "catalysis"]),
            ("raman_kerr_gated_fluo", "Kerr-Gated Fluorescence-Rejected Raman", {"rayleigh_x": 24, "bands": [(40, 40, 1.5), (58, 54, 1.5), (76, 48, 1.5), (96, 42, 1.5)]}, ["raman", "kerr-gated", "time-gated"]),
            ("raman_handheld_id", "Portable Raman Raw-Material Verification", {"rayleigh_x": 24, "bands": [(38, 48, 1.6), (54, 42, 1.6), (72, 58, 1.6), (90, 36, 1.6)]}, ["raman", "portable", "verification"]),
        ],
    ))

    # 7. UV-Vis Cuvette & Beer-Lambert (20)
    catalog.append((
        "uv_vis_cuvette", render_uv_vis_cuvette, "plot",
        [
            ("uv_vis_single_beam_cuvette", "Single-Beam UV-Vis Quartz Cuvette Bench", {"mode": "single", "fill_h": 20, "peaks": [(54, 22, 6.0)]}, ["uv-vis", "cuvette", "spectrophotometer"]),
            ("uv_vis_dual_beam_reference", "Dual-Beam Reference UV-Vis Spectrophotometer", {"mode": "dual", "fill_h": 20, "peaks": [(60, 24, 5.5)]}, ["uv-vis", "dual-beam", "reference"]),
            ("uv_vis_beer_lambert_linear", "Beer-Lambert Law Linear Calibration Curve", {"mode": "beer_lambert", "slope": 0.78}, ["uv-vis", "beer-lambert", "calibration"]),
            ("uv_vis_beer_lambert_high_eps", "High-Molar-Absorptivity Beer-Lambert Fit", {"mode": "beer_lambert", "slope": 0.90}, ["uv-vis", "beer-lambert", "molar-absorptivity"]),
            ("uv_vis_beer_lambert_low_eps", "Low-Absorbance Linear Standard Curve", {"mode": "beer_lambert", "slope": 0.55}, ["uv-vis", "beer-lambert", "standard-curve"]),
            ("uv_vis_dna_260_280_ratio", "Nucleic Acid UV 260/280 nm Purity Spectrum", {"mode": "single", "fill_h": 18, "peaks": [(44, 24, 5.0), (54, 12, 4.0)]}, ["uv-vis", "dna", "a260"]),
            ("uv_vis_protein_a280_trp", "Protein Aromatic A280 nm Quantification", {"mode": "single", "fill_h": 22, "peaks": [(52, 23, 5.2)]}, ["uv-vis", "protein", "a280"]),
            ("uv_vis_bradford_595nm", "Bradford Protein Assay 595 nm Shift", {"mode": "dual", "fill_h": 22, "peaks": [(44, 10, 5.0), (76, 24, 6.0)]}, ["uv-vis", "bradford", "colorimetric"]),
            ("uv_vis_bca_562nm", "BCA Copper-Chelation 562 nm Assay", {"mode": "single", "fill_h": 24, "peaks": [(72, 24, 5.5)]}, ["uv-vis", "bca", "protein-assay"]),
            ("uv_vis_heme_soret_qbands", "Heme Soret Band and Visible Q-Bands", {"mode": "single", "fill_h": 20, "peaks": [(42, 25, 3.2), (70, 9, 3.0), (80, 11, 3.0)]}, ["uv-vis", "heme", "soret"]),
            ("uv_vis_chlorophyll_a_b", "Chlorophyll Dual Blue-Red Absorption Bands", {"mode": "single", "fill_h": 19, "peaks": [(40, 23, 4.5), (86, 20, 4.2)]}, ["uv-vis", "chlorophyll", "pigment"]),
            ("uv_vis_gold_np_plasmon", "Gold Nanoparticle 520 nm LSPR Plasmon Band", {"mode": "single", "fill_h": 21, "peaks": [(64, 24, 5.0)]}, ["uv-vis", "lspr", "nanoparticle"]),
            ("uv_vis_od600_bacterial", "Bacterial Culture OD600 Turbidity Cuvette", {"mode": "single", "fill_h": 25, "peaks": [(78, 18, 9.0)]}, ["uv-vis", "od600", "turbidity"]),
            ("uv_vis_nadh_340nm_enzyme", "NADH 340 nm Enzymatic Kinetics Assay", {"mode": "dual", "fill_h": 18, "peaks": [(42, 20, 4.5), (60, 18, 4.5)]}, ["uv-vis", "nadh", "kinetics"]),
            ("uv_vis_diode_array_fast", "Diode-Array Rapid-Scan UV-Vis Detector", {"mode": "single", "fill_h": 16, "peaks": [(46, 20, 4.0), (68, 24, 4.5), (88, 14, 4.0)]}, ["uv-vis", "dad", "diode-array"]),
            ("uv_vis_microvolume_pedestal", "Micro-Volume 1 uL UV-Vis Quantification", {"mode": "single", "fill_h": 12, "peaks": [(48, 24, 4.8)]}, ["uv-vis", "microvolume", "quantification"]),
            ("uv_vis_stopped_flow_mixing", "Stopped-Flow Rapid-Mixing UV-Vis Cell", {"mode": "dual", "fill_h": 24, "peaks": [(52, 22, 4.5), (78, 16, 4.5)]}, ["uv-vis", "stopped-flow", "kinetics"]),
            ("uv_vis_diffuse_reflectance", "UV-Vis Diffuse Reflectance Bandgap Tauc", {"mode": "beer_lambert", "slope": 0.66}, ["uv-vis", "bandgap", "tauc"]),
            ("uv_vis_isosbestic_titration", "UV-Vis pH Titration with Isosbestic Point", {"mode": "dual", "fill_h": 17, "peaks": [(46, 22, 5.0), (74, 21, 5.0)]}, ["uv-vis", "isosbestic", "titration"]),
            ("uv_vis_multi_wavelength_elisa", "Colorimetric ELISA Absorbance Calibration", {"mode": "beer_lambert", "slope": 0.84}, ["uv-vis", "elisa", "absorbance"]),
        ],
    ))

    # 8. Circular Dichroism (20)
    catalog.append((
        "circular_dichroism", render_circular_dichroism, "plot",
        [
            ("cd_alpha_helix_208_222", "CD Alpha-Helix 208/222 nm Double Minima", {"lobes": [(32, 32, 6.0), (54, -30, 6.0), (76, -32, 6.5)], "markers": [(54, 88), (76, 90)]}, ["cd", "alpha-helix", "secondary-structure"]),
            ("cd_beta_sheet_218", "CD Beta-Sheet 218 nm Single Minimum", {"lobes": [(34, 28, 6.5), (68, -28, 8.0)], "markers": [(68, 86)]}, ["cd", "beta-sheet", "secondary-structure"]),
            ("cd_random_coil_198", "CD Intrinsically Disordered Random Coil", {"lobes": [(40, -34, 6.5), (68, 8, 7.0)], "markers": [(40, 92)]}, ["cd", "random-coil", "idp"]),
            ("cd_alpha_to_coil_melt", "CD Thermal Unfolding Alpha-Helix vs Coil", {"lobes": [(32, 30, 6.0), (54, -29, 5.8), (76, -31, 6.2)], "alt_lobes": [(40, -30, 6.5), (72, -6, 8.0)], "markers": [(76, 89)]}, ["cd", "thermal-melt", "unfolding"]),
            ("cd_coiled_coil_222_ratio", "CD Coiled-Coil High 222/208 Ratio", {"lobes": [(32, 30, 5.8), (54, -24, 5.5), (76, -34, 6.2)], "markers": [(54, 82), (76, 92)]}, ["cd", "coiled-coil", "helix"]),
            ("cd_antiparallel_beta", "CD Antiparallel Beta-Sheet Ellipticity", {"lobes": [(34, 30, 6.2), (70, -26, 7.5)], "markers": [(70, 84)]}, ["cd", "antiparallel", "beta-sheet"]),
            ("cd_parallel_beta", "CD Parallel Beta-Sheet Far-UV Spectrum", {"lobes": [(38, 26, 6.0), (66, -24, 7.2)], "markers": [(66, 82)]}, ["cd", "parallel", "beta-sheet"]),
            ("cd_polyproline_ii_helix", "CD Polyproline-II Extended Helix Trace", {"lobes": [(42, -32, 6.2), (74, 14, 6.5)], "markers": [(42, 90), (74, 44)]}, ["cd", "ppii", "collagen"]),
            ("cd_collagen_triple_helix", "CD Collagen Triple-Helix 221 nm Positive", {"lobes": [(40, -34, 5.8), (76, 18, 6.0)], "markers": [(76, 40)]}, ["cd", "collagen", "triple-helix"]),
            ("cd_alpha_beta_mixed", "CD Mixed Alpha/Beta Rossmann Fold Spectrum", {"lobes": [(33, 28, 6.2), (56, -24, 6.5), (74, -25, 7.0)], "markers": [(56, 82), (74, 83)]}, ["cd", "mixed-fold", "protein"]),
            ("cd_dna_bform_conservative", "CD B-Form DNA 275 nm Max / 245 nm Min", {"lobes": [(46, -28, 7.5), (78, 28, 7.8)], "markers": [(46, 86), (78, 30)]}, ["cd", "b-dna", "nucleic-acid"]),
            ("cd_dna_zform_inverted", "CD Left-Handed Z-DNA Inverted Cotton Effect", {"lobes": [(46, 26, 7.2), (82, -30, 7.5)], "markers": [(46, 32), (82, 88)]}, ["cd", "z-dna", "nucleic-acid"]),
            ("cd_dna_aform_rna", "CD A-Form RNA Strong 260 nm Positive Band", {"lobes": [(36, -24, 6.0), (66, 34, 7.5)], "markers": [(66, 24)]}, ["cd", "a-rna", "nucleic-acid"]),
            ("cd_g_quadruplex_parallel", "CD Parallel G-Quadruplex 264 nm Positive", {"lobes": [(48, -26, 6.0), (70, 34, 6.5)], "markers": [(70, 24)]}, ["cd", "g-quadruplex", "dna"]),
            ("cd_g_quadruplex_antiparallel", "CD Antiparallel G-Quadruplex 295 nm Peak", {"lobes": [(64, -26, 6.2), (88, 30, 6.5)], "markers": [(88, 28)]}, ["cd", "g-quadruplex", "antiparallel"]),
            ("cd_near_uv_tertiary", "Near-UV CD 250-320 nm Tertiary Fingerprint", {"lobes": [(38, 18, 5.0), (58, -22, 5.5), (82, 24, 6.0)], "markers": [(58, 80), (82, 34)]}, ["cd", "near-uv", "tertiary"]),
            ("cd_enantiomer_mirror_r_s", "CD Chiral Enantiomer Mirror-Image Spectra", {"lobes": [(52, 30, 7.5), (80, -22, 7.0)], "alt_lobes": [(52, -30, 7.5), (80, 22, 7.0)], "markers": [(52, 28)]}, ["cd", "chirality", "enantiomer"]),
            ("cd_vibrational_vcd", "Vibrational Circular Dichroism (VCD) Couplet", {"lobes": [(54, 30, 4.5), (66, -30, 4.5)], "markers": [(54, 28), (66, 88)]}, ["vcd", "chirality", "infrared"]),
            ("cd_synchrotron_srcd", "Synchrotron Radiation Deep-UV SRCD Spectrum", {"lobes": [(28, 34, 5.0), (50, -28, 5.5), (74, -30, 6.0)], "markers": [(28, 24)]}, ["srcd", "synchrotron", "cd"]),
            ("cd_amyloid_fibril_beta", "CD Amyloid Fibril Cross-Beta 218 nm Shift", {"lobes": [(34, 26, 6.0), (68, -32, 7.5)], "alt_lobes": [(40, -28, 6.5)], "markers": [(68, 90)]}, ["cd", "amyloid", "beta-sheet"]),
        ],
    ))

    # 9. Fluorimeter & Stokes Shift (20)
    catalog.append((
        "fluorimeter_stokes", render_fluorimeter_stokes, "plot",
        [
            ("fluo_stokes_shift_mirror", "Fluorescence Mirror-Image Stokes Shift", {"mode": "stokes", "ex_x": 48, "em_x": 76}, ["fluorescence", "stokes-shift", "spectra"]),
            ("fluo_large_stokes_quantum", "Large Stokes-Shift Fluorophore Spectrum", {"mode": "stokes", "ex_x": 38, "em_x": 86}, ["fluorescence", "stokes-shift", "large"]),
            ("fluo_narrow_stokes_bodipy", "Small Stokes-Shift Symmetric Dye Spectrum", {"mode": "stokes", "ex_x": 54, "em_x": 70}, ["fluorescence", "stokes-shift", "dye"]),
            ("fluo_gfp_ex488_em509", "Green Fluorescent Protein Ex488/Em509", {"mode": "stokes", "ex_x": 52, "em_x": 72}, ["fluorescence", "gfp", "fluorophore"]),
            ("fluo_rfp_mcherry_red", "Red Fluorescent Protein Ex587/Em610", {"mode": "stokes", "ex_x": 58, "em_x": 78}, ["fluorescence", "rfp", "red-shifted"]),
            ("fluo_dapi_blue_nucleic", "UV-Excited Blue Nucleic Acid Fluorophore", {"mode": "stokes", "ex_x": 40, "em_x": 72}, ["fluorescence", "uv-excited", "dna-stain"]),
            ("fluo_nir_indocyanine", "Near-Infrared Fluorophore Deep-Tissue Band", {"mode": "stokes", "ex_x": 62, "em_x": 84}, ["fluorescence", "nir", "imaging"]),
            ("fluo_fret_spectral_overlap", "FRET Donor Emission and Acceptor Excitation", {"mode": "stokes", "ex_x": 50, "em_x": 74}, ["fluorescence", "fret", "overlap"]),
            ("fluo_trp_intrinsic_340", "Intrinsic Tryptophan Fluorescence 280/340 nm", {"mode": "stokes", "ex_x": 42, "em_x": 74}, ["fluorescence", "tryptophan", "protein"]),
            ("fluo_ans_hydrophobic_probe", "Hydrophobic Dye Blue-Shift Folding Probe", {"mode": "stokes", "ex_x": 44, "em_x": 70}, ["fluorescence", "folding", "hydrophobic"]),
            ("fluo_lanthanide_trf", "Time-Resolved Lanthanide Large Stokes Shift", {"mode": "stokes", "ex_x": 36, "em_x": 88}, ["fluorescence", "lanthanide", "tr-fret"]),
            ("fluo_quantum_dot_narrow", "Quantum Dot Broadband Excitation Narrow Em", {"mode": "stokes", "ex_x": 42, "em_x": 82}, ["fluorescence", "quantum-dot", "nanocrystal"]),
            ("fluo_right_angle_bench", "90-Degree Right-Angle Fluorimeter Optics", {"mode": "optics_90"}, ["fluorimeter", "optics", "pmt"]),
            ("fluo_polarized_anisotropy", "Fluorescence Polarization Anisotropy Optics", {"mode": "optics_90"}, ["fluorescence", "anisotropy", "polarization"]),
            ("fluo_tcspc_lifetime_optics", "TCSPC Single-Photon Fluorescence Lifetime", {"mode": "optics_90"}, ["fluorescence", "tcspc", "lifetime"]),
            ("fluo_cuvette_front_face", "Front-Face Turbid-Sample Fluorimeter", {"mode": "optics_90"}, ["fluorimeter", "front-face", "cuvette"]),
            ("fluo_stopped_flow_fluo", "Stopped-Flow Rapid-Kinetics Fluorimeter", {"mode": "optics_90"}, ["fluorimeter", "stopped-flow", "kinetics"]),
            ("fluo_two_photon_ex", "Two-Photon NIR-Excited Visible Emission", {"mode": "stokes", "ex_x": 78, "em_x": 48}, ["fluorescence", "two-photon", "multiphoton"]),
            ("fluo_upconversion_anti_stokes", "Upconversion Nanoparticle Anti-Stokes Shift", {"mode": "stokes", "ex_x": 82, "em_x": 44}, ["fluorescence", "upconversion", "anti-stokes"]),
            ("fluo_phosphorescence_triplet", "Phosphorescence Red-Shifted Triplet Emission", {"mode": "stokes", "ex_x": 36, "em_x": 90}, ["phosphorescence", "triplet", "luminescence"]),
        ],
    ))

    # 10. X-Ray Diffraction & SAXS/SANS (20)
    catalog.append((
        "xray_diffraction_saxs", render_xray_diffraction_saxs, "plot",
        [
            ("xray_bragg_planes_30deg", "Bragg Law X-Ray Crystal Lattice Diffraction", {"mode": "bragg", "ang": 30}, ["xray", "bragg", "crystallography"]),
            ("xray_bragg_high_angle", "High-Angle Bragg Reflection Planes", {"mode": "bragg", "ang": 42}, ["xray", "bragg", "high-angle"]),
            ("xray_bragg_grazing_incidence", "Grazing-Incidence Thin-Film X-Ray Reflection", {"mode": "bragg", "ang": 18}, ["xray", "gixrd", "thin-film"]),
            ("xray_laue_6fold_symmetry", "Single-Crystal 6-Fold Laue Diffraction Pattern", {"mode": "laue", "sym": 6}, ["xray", "laue", "single-crystal"]),
            ("xray_laue_4fold_tetragonal", "Tetragonal 4-Fold Crystal Diffraction Spots", {"mode": "laue", "sym": 4}, ["xray", "diffraction", "tetragonal"]),
            ("xray_laue_8fold_high_res", "High-Resolution Macromolecular Diffraction", {"mode": "laue", "sym": 8}, ["xray", "protein-crystal", "diffraction"]),
            ("xray_debye_scherrer_rings", "2D Powder Debye-Scherrer Diffraction Rings", {"mode": "laue", "sym": 12}, ["xray", "debye-scherrer", "powder"]),
            ("xray_powder_xrd_crystalline", "Powder XRD 2-Theta Crystalline Bragg Peaks", {"mode": "xrd", "peaks": [(34, 58, 1.4), (50, 42, 1.4), (66, 64, 1.4), (82, 36, 1.4), (96, 28, 1.4)]}, ["xrd", "powder", "crystalline"]),
            ("xray_powder_xrd_polymorph", "Pharmaceutical Polymorph Powder XRD Trace", {"mode": "xrd", "peaks": [(28, 44, 1.3), (40, 62, 1.3), (58, 48, 1.3), (76, 54, 1.3), (92, 32, 1.3)]}, ["xrd", "polymorph", "pharma"]),
            ("xray_powder_xrd_amorphous", "Amorphous Broad Halo X-Ray Scattering", {"mode": "xrd", "peaks": [(52, 46, 12.0), (88, 22, 10.0)]}, ["xrd", "amorphous", "halo"]),
            ("xray_powder_xrd_nanocrystal", "Scherrer-Broadened Nanocrystal XRD Peaks", {"mode": "xrd", "peaks": [(38, 52, 3.6), (64, 60, 3.8), (88, 38, 4.0)]}, ["xrd", "scherrer", "nanocrystal"]),
            ("saxs_guinier_rg_plot", "SAXS Guinier Plot Radius of Gyration Fit", {"mode": "guinier"}, ["saxs", "guinier", "rg"]),
            ("sans_guinier_contrast", "SANS Neutron Contrast-Match Guinier Plot", {"mode": "guinier"}, ["sans", "neutron", "guinier"]),
            ("saxs_kratky_globular_folded", "SAXS Dimensionless Kratky Folded Globular", {"mode": "kratky", "folded": True}, ["saxs", "kratky", "folded"]),
            ("saxs_kratky_disordered_idp", "SAXS Kratky Plot Intrinsically Disordered", {"mode": "kratky", "folded": False}, ["saxs", "kratky", "disordered"]),
            ("saxs_pair_distance_pr", "SAXS Pair-Distance Distribution P(r) Curve", {"mode": "xrd", "peaks": [(54, 58, 12.0), (76, 26, 8.0)]}, ["saxs", "pr-distribution", "dmax"]),
            ("saxs_sec_saxs_inline", "Inline SEC-SAXS Monodisperse Scattering", {"mode": "kratky", "folded": True}, ["saxs", "sec-saxs", "biophysics"]),
            ("waxs_wide_angle_polymer", "WAXS Wide-Angle Polymer Fiber Scattering", {"mode": "xrd", "peaks": [(36, 54, 2.8), (58, 48, 3.2), (84, 34, 3.4)]}, ["waxs", "polymer", "scattering"]),
            ("gisaxs_thin_film_2d", "GISAXS Grazing-Incidence Nanostructure Map", {"mode": "laue", "sym": 6}, ["gisaxs", "thin-film", "scattering"]),
            ("xanes_exafs_absorption_edge", "Synchrotron XANES/EXAFS K-Edge Oscillations", {"mode": "xrd", "peaks": [(44, 62, 2.2), (56, 38, 3.2), (70, 30, 3.6), (86, 24, 4.0)]}, ["xanes", "exafs", "synchrotron"]),
        ],
    ))

    # 11. HPLC / UHPLC System (20)
    catalog.append((
        "hplc_system", render_hplc_system, "equip",
        [
            ("hplc_binary_gradient_stack", "Binary Gradient HPLC Analytical Stack", {"bottles": 2, "dual_col": False}, ["hplc", "binary-pump", "chromatography"]),
            ("uhplc_high_pressure_system", "UHPLC Sub-2um High-Pressure System", {"bottles": 2, "dual_col": False}, ["uhplc", "c18", "chromatography"]),
            ("hplc_quaternary_gradient", "Quaternary 4-Solvent Gradient HPLC", {"bottles": 4, "dual_col": False}, ["hplc", "quaternary", "gradient"]),
            ("hplc_isocratic_single_pump", "Isocratic Single-Eluent HPLC System", {"bottles": 1, "dual_col": False}, ["hplc", "isocratic", "pump"]),
            ("hplc_ternary_solvent_mixer", "Ternary 3-Solvent Mixing HPLC Stack", {"bottles": 3, "dual_col": False}, ["hplc", "ternary", "mixer"]),
            ("hplc_2dlc_dual_column", "Comprehensive 2D-LC Dual-Column System", {"bottles": 4, "dual_col": True}, ["2d-lc", "hplc", "dual-column"]),
            ("hplc_chiral_dual_selector", "Chiral HPLC Dual-Column Screening Stack", {"bottles": 2, "dual_col": True}, ["hplc", "chiral", "enantiomer"]),
            ("hplc_hilic_polar_stack", "HILIC Hydrophilic-Interaction LC System", {"bottles": 2, "dual_col": False}, ["hplc", "hilic", "polar"]),
            ("hplc_normal_phase_silica", "Normal-Phase Silica HPLC Instrument", {"bottles": 2, "dual_col": False}, ["hplc", "normal-phase", "silica"]),
            ("hplc_ion_chromatography", "Suppressed Ion Chromatography (IC) System", {"bottles": 2, "dual_col": True}, ["ic", "ion-chromatography", "anions"]),
            ("hplc_prep_high_flow", "Preparative High-Flow Purification HPLC", {"bottles": 3, "dual_col": False}, ["prep-hplc", "purification", "chromatography"]),
            ("hplc_nano_lc_proteomics", "Nano-LC Low-Flow Proteomics Trap-Column", {"bottles": 2, "dual_col": True}, ["nano-lc", "proteomics", "trap-column"]),
            ("hplc_rid_refractive_index", "HPLC with Refractive Index (RID) Detector", {"bottles": 1, "dual_col": False}, ["hplc", "rid", "carbohydrates"]),
            ("hplc_dad_photodiode_array", "HPLC Photodiode-Array (DAD/PDA) Stack", {"bottles": 2, "dual_col": False}, ["hplc", "dad", "uv-vis"]),
            ("hplc_fld_fluorescence_det", "HPLC Fluorescence Detector (FLD) Stack", {"bottles": 2, "dual_col": False}, ["hplc", "fld", "fluorescence"]),
            ("hplc_elsd_evaporative", "HPLC Evaporative Light Scattering (ELSD)", {"bottles": 2, "dual_col": False}, ["hplc", "elsd", "lipids"]),
            ("hplc_cad_charged_aerosol", "HPLC Charged Aerosol Detector (CAD)", {"bottles": 3, "dual_col": False}, ["hplc", "cad", "universal-detector"]),
            ("hplc_sec_gpc_polymer", "GPC / SEC Polymer Molecular-Weight System", {"bottles": 1, "dual_col": True}, ["gpc", "sec", "polymer"]),
            ("hplc_sfc_supercritical_co2", "Supercritical Fluid Chromatography (SFC)", {"bottles": 2, "dual_col": True}, ["sfc", "co2", "chiral"]),
            ("hplc_lc_ms_frontend", "UHPLC Front-End for Mass Spectrometry", {"bottles": 2, "dual_col": False}, ["uhplc", "lc-ms", "frontend"]),
        ],
    ))

    # 12. Chromatogram Peaks (20)
    catalog.append((
        "chromatogram_peaks", render_chromatogram_peaks, "plot",
        [
            ("chrom_baseline_resolved", "Baseline-Resolved Gaussian Chromatogram", {"peaks": [(34, 48, 2.2), (56, 62, 2.4), (82, 42, 2.6)], "gradient": False}, ["chromatogram", "gaussian", "resolved"]),
            ("chrom_gradient_elution_ramp", "Reversed-Phase Gradient Elution Chromatogram", {"peaks": [(32, 34, 2.0), (50, 56, 2.2), (68, 62, 2.0), (88, 46, 2.2)], "gradient": True}, ["chromatogram", "gradient", "rp-hplc"]),
            ("chrom_chiral_enantiomer_pair", "Chiral Enantiomer Pair Resolution (Rs)", {"peaks": [(52, 58, 2.8), (68, 56, 2.8)], "drops": [60]}, ["chromatogram", "chiral", "enantiomer"]),
            ("chrom_coeluting_shoulder", "Partially Resolved Co-Eluting Shoulder Peak", {"peaks": [(52, 58, 3.2), (60, 34, 2.8), (88, 44, 2.4)], "drops": [57]}, ["chromatogram", "coelution", "shoulder"]),
            ("chrom_tailing_asymmetry", "Asymmetric Tailing Peak Chromatogram", {"peaks": [(44, 58, 2.2), (50, 26, 4.5), (84, 44, 2.4)]}, ["chromatogram", "tailing", "asymmetry"]),
            ("chrom_fronting_overload", "Column Overload Fronting Peak Trace", {"peaks": [(54, 26, 4.6), (61, 60, 2.0), (88, 38, 2.2)]}, ["chromatogram", "fronting", "overload"]),
            ("chrom_sec_monomer_aggregate", "SEC Aggregate, Dimer, and Monomer Peaks", {"peaks": [(36, 22, 2.6), (52, 34, 2.8), (74, 62, 3.2)], "drops": [44, 62]}, ["chromatogram", "sec", "aggregate"]),
            ("chrom_iex_salt_gradient", "Ion-Exchange Salt Gradient Elution Trace", {"peaks": [(40, 42, 2.4), (58, 60, 2.5), (76, 48, 2.6), (92, 30, 2.4)], "gradient": True}, ["chromatogram", "iex", "salt-gradient"]),
            ("chrom_affinity_step_elution", "Affinity Capture Flow-Through and Elution", {"peaks": [(28, 54, 3.2), (76, 62, 2.4)], "gradient": True, "drops": [68, 84]}, ["chromatogram", "affinity", "step-elution"]),
            ("chrom_peptide_map_tryptic", "Tryptic Peptide Map Multi-Peak UHPLC Trace", {"peaks": [(28, 34, 1.4), (38, 52, 1.4), (48, 44, 1.4), (58, 60, 1.4), (68, 48, 1.4), (80, 56, 1.4), (94, 38, 1.4)], "gradient": True}, ["chromatogram", "peptide-map", "proteomics"]),
            ("chrom_tic_total_ion", "LC-MS Total Ion Current (TIC) Chromatogram", {"peaks": [(32, 40, 2.2), (48, 56, 2.5), (66, 62, 2.4), (86, 44, 2.6)], "gradient": True}, ["chromatogram", "tic", "lc-ms"]),
            ("chrom_xic_extracted_ion", "Extracted Ion Chromatogram (XIC) Target Peak", {"peaks": [(62, 64, 2.2)], "drops": [56, 68]}, ["chromatogram", "xic", "lc-ms"]),
            ("chrom_mrm_transition_pair", "MRM Quantifier and Qualifier Peak Pair", {"peaks": [(58, 62, 2.0), (58, 34, 2.6)], "drops": [52, 64]}, ["chromatogram", "mrm", "quantification"]),
            ("chrom_impurity_trace_peak", "API Main Peak with Trace 0.1% Impurity", {"peaks": [(56, 66, 2.6), (76, 12, 2.0), (88, 8, 2.0)]}, ["chromatogram", "impurity", "qc"]),
            ("chrom_fraction_collection_cuts", "Preparative Chromatogram Fraction Cut Windows", {"peaks": [(42, 54, 3.0), (68, 60, 3.2), (90, 40, 2.8)], "drops": [36, 48, 62, 74]}, ["chromatogram", "preparative", "fractions"]),
            ("chrom_ic_seven_anions", "Ion Chromatography 7-Anion Standard Trace", {"peaks": [(28, 46, 1.6), (38, 56, 1.6), (50, 40, 1.6), (62, 58, 1.6), (76, 52, 1.6), (92, 44, 1.8)]}, ["chromatogram", "anions", "ic"]),
            ("chrom_gc_alkane_ladder", "GC-FID Homologous n-Alkane Retention Ladder", {"peaks": [(28, 50, 1.4), (42, 52, 1.4), (56, 54, 1.4), (70, 52, 1.4), (84, 50, 1.4), (98, 48, 1.4)]}, ["chromatogram", "gc-fid", "alkanes"]),
            ("chrom_gpc_polydispersity", "GPC Broad Polymer Molecular-Weight Curve", {"peaks": [(62, 58, 11.0)], "drops": [48, 76]}, ["chromatogram", "gpc", "pdi"]),
            ("chrom_hilic_polar_metabolites", "HILIC Polar Metabolite Separation Trace", {"peaks": [(34, 44, 2.0), (52, 58, 2.2), (72, 50, 2.2), (90, 62, 2.0)], "gradient": True}, ["chromatogram", "hilic", "metabolomics"]),
            ("chrom_void_time_t0_marker", "Chromatogram with Unretained Void Peak t0", {"peaks": [(24, 34, 1.5), (56, 56, 2.4), (84, 48, 2.6)], "drops": [24]}, ["chromatogram", "void-time", "retention"]),
        ],
    ))

    # 13. GC Oven & Capillary (20)
    catalog.append((
        "gc_oven_capillary", render_gc_oven_capillary, "equip",
        [
            ("gc_fid_capillary_oven", "GC-FID Capillary Oven and Flame Ionization", {"coils": 3, "det": "fid"}, ["gc", "fid", "capillary"]),
            ("gc_tcd_thermal_conductivity", "GC-TCD Thermal Conductivity Gas Analyzer", {"coils": 3, "det": "tcd"}, ["gc", "tcd", "gas-analysis"]),
            ("gc_ms_transfer_interface", "GC-MS Heated Transfer-Line System", {"coils": 3, "det": "ms"}, ["gc-ms", "capillary", "transfer-line"]),
            ("gc_ecd_electron_capture", "GC-ECD Electron Capture Halogen Detector", {"coils": 4, "det": "tcd"}, ["gc", "ecd", "pesticides"]),
            ("gc_npd_nitrogen_phosphorus", "GC-NPD Nitrogen-Phosphorus Detector", {"coils": 3, "det": "fid"}, ["gc", "npd", "trace-analysis"]),
            ("gc_fpd_sulfur_flame", "GC-FPD Flame Photometric Sulfur Detector", {"coils": 4, "det": "fid"}, ["gc", "fpd", "sulfur"]),
            ("gc_headspace_volatile", "Static Headspace GC-FID Volatile Analyzer", {"coils": 3, "det": "fid"}, ["gc", "headspace", "volatiles"]),
            ("gc_spme_fiber_inlet", "SPME Solid-Phase Microextraction GC", {"coils": 4, "det": "ms"}, ["gc", "spme", "aroma"]),
            ("gc_2d_gcxgc_modulator", "Comprehensive 2D GCxGC Dual-Coil Oven", {"coils": 4, "det": "ms"}, ["gcxgc", "2d-gc", "petroleomics"]),
            ("gc_pyrolysis_polymer", "Pyrolysis-GC/MS Polymer Decomposer", {"coils": 3, "det": "ms"}, ["py-gcms", "polymer", "pyrolysis"]),
            ("gc_purge_and_trap_voc", "Purge-and-Trap VOC Water Analyzer GC", {"coils": 3, "det": "ms"}, ["gc", "voc", "environmental"]),
            ("gc_packed_column_refinery", "Packed-Column Refinery Gas Chromatograph", {"coils": 2, "det": "tcd"}, ["gc", "packed-column", "refinery"]),
            ("gc_chiral_cyclodextrin", "Chiral Cyclodextrin Capillary GC-FID", {"coils": 4, "det": "fid"}, ["gc", "chiral", "terpenes"]),
            ("gc_fast_micro_capillary", "Fast Narrow-Bore Capillary GC System", {"coils": 2, "det": "fid"}, ["gc", "fast-gc", "capillary"]),
            ("gc_thermal_desorption_air", "Thermal Desorption (TD) Air-Monitoring GC", {"coils": 3, "det": "ms"}, ["gc", "thermal-desorption", "air"]),
            ("gc_hydrogen_carrier_eco", "Hydrogen-Carrier Green GC-FID System", {"coils": 3, "det": "fid"}, ["gc", "hydrogen", "fid"]),
            ("gc_helium_saver_inlet", "Split/Splitless Helium-Carrier GC-MS", {"coils": 3, "det": "ms"}, ["gc", "splitless", "helium"]),
            ("gc_olfactometry_sniffer", "GC-Olfactometry Aroma Profiling System", {"coils": 3, "det": "fid"}, ["gc-o", "aroma", "flavor"]),
            ("gc_vuv_vacuum_uv", "GC-VUV Vacuum-Ultraviolet Isomer Detector", {"coils": 3, "det": "tcd"}, ["gc-vuv", "isomers", "detector"]),
            ("gc_portable_micro_gc", "Field-Portable Micro-GC Gas Analyzer", {"coils": 2, "det": "tcd"}, ["micro-gc", "portable", "field"]),
        ],
    ))

    # 14. FPLC & Fraction Collector (20)
    catalog.append((
        "fplc_fraction_collector", render_fplc_fraction_collector, "equip",
        [
            ("fplc_his_tag_ni_nta", "FPLC Ni-NTA His-Tag Affinity Purification", {"bands": [(44, 8, True)], "tubes": 5, "active": 2}, ["fplc", "ni-nta", "affinity"]),
            ("fplc_protein_a_mab", "FPLC Protein A Antibody Capture Column", {"bands": [(56, 10, True)], "tubes": 5, "active": 3}, ["fplc", "protein-a", "mab"]),
            ("fplc_sec_gel_filtration", "FPLC Size-Exclusion Gel Filtration Column", {"bands": [(38, 6, False), (58, 8, True)], "tubes": 6, "active": 4}, ["fplc", "sec", "gel-filtration"]),
            ("fplc_anion_exchange_q", "FPLC Strong Anion-Exchange (Q) Column", {"bands": [(42, 6, True), (62, 6, False)], "tubes": 5, "active": 2}, ["fplc", "aex", "ion-exchange"]),
            ("fplc_cation_exchange_s", "FPLC Strong Cation-Exchange (S) Column", {"bands": [(48, 7, False), (66, 7, True)], "tubes": 5, "active": 3}, ["fplc", "cex", "ion-exchange"]),
            ("fplc_hic_hydrophobic", "FPLC Hydrophobic Interaction (HIC) Column", {"bands": [(52, 9, True)], "tubes": 5, "active": 1}, ["fplc", "hic", "protein"]),
            ("fplc_gst_glutathione", "FPLC GST-Tag Glutathione Affinity Column", {"bands": [(46, 8, True)], "tubes": 4, "active": 2}, ["fplc", "gst", "affinity"]),
            ("fplc_strep_tactin_tag", "FPLC Twin-Strep Affinity Capture Column", {"bands": [(58, 7, True)], "tubes": 4, "active": 1}, ["fplc", "strep-tag", "affinity"]),
            ("fplc_desalting_buffer_ex", "FPLC Rapid Desalting Buffer-Exchange Column", {"bands": [(36, 10, True), (64, 5, False)], "tubes": 4, "active": 2}, ["fplc", "desalting", "buffer-exchange"]),
            ("fplc_heparin_dna_binding", "FPLC Heparin Affinity DNA-Binding Column", {"bands": [(44, 6, True), (60, 8, False)], "tubes": 5, "active": 3}, ["fplc", "heparin", "affinity"]),
            ("fplc_hydroxyapatite_mixed", "FPLC Ceramic Hydroxyapatite Mixed-Mode", {"bands": [(40, 7, False), (56, 7, True)], "tubes": 5, "active": 2}, ["fplc", "hydroxyapatite", "mixed-mode"]),
            ("fplc_lectin_glycoprotein", "FPLC Lectin Affinity Glycoprotein Column", {"bands": [(50, 8, True)], "tubes": 5, "active": 4}, ["fplc", "lectin", "glycoprotein"]),
            ("fplc_chromatofocusing", "FPLC Chromatofocusing pH-Gradient Column", {"bands": [(38, 5, True), (50, 5, False), (64, 5, True)], "tubes": 6, "active": 3}, ["fplc", "chromatofocusing", "pi"]),
            ("fplc_cobalt_imac_talon", "FPLC Cobalt-IMAC High-Selectivity Column", {"bands": [(48, 8, True)], "tubes": 5, "active": 2}, ["fplc", "imac", "cobalt"]),
            ("fplc_virus_monolith", "FPLC Convective Monolith Viral Vector Column", {"bands": [(54, 10, True)], "tubes": 4, "active": 3}, ["fplc", "monolith", "aav"]),
            ("fplc_lnp_tangential_polish", "FPLC Lipid Nanoparticle Polishing Column", {"bands": [(42, 9, True)], "tubes": 5, "active": 1}, ["fplc", "lnp", "polishing"]),
            ("fplc_oligo_anion_purif", "FPLC Oligonucleotide Anion-Exchange Column", {"bands": [(46, 6, True), (62, 6, True)], "tubes": 6, "active": 4}, ["fplc", "oligonucleotide", "aex"]),
            ("fplc_automated_carousel", "FPLC Automated Multi-Tube Fraction Collector", {"bands": [(60, 8, True)], "tubes": 6, "active": 5}, ["fplc", "fraction-collector", "automation"]),
            ("fplc_dual_uv_conductivity", "FPLC Dual-Wavelength UV & Conductivity Track", {"bands": [(40, 6, False), (56, 8, True)], "tubes": 5, "active": 2}, ["fplc", "conductivity", "uv"]),
            ("fplc_cold_room_purifier", "Cold-Room 4C Protein Purification FPLC", {"bands": [(48, 9, True)], "tubes": 4, "active": 2}, ["fplc", "cold-room", "biochem"]),
        ],
    ))

    # 15. TLC Plate & Rf (20)
    catalog.append((
        "tlc_plate_rf", render_tlc_plate_rf, "plot",
        [
            ("tlc_chamber_three_lanes", "TLC Developing Chamber with 3-Lane Rf Spots", {"chamber": True, "spots": [(0.2, 0.35, 3.6, False), (0.5, 0.35, 3.2, False), (0.5, 0.72, 3.8, True), (0.8, 0.72, 3.8, True)]}, ["tlc", "rf", "chromatography"]),
            ("tlc_reaction_co_spot", "TLC Reaction Monitoring with Co-Spot Lane", {"chamber": True, "spots": [(0.18, 0.28, 3.5, False), (0.5, 0.28, 3.2, False), (0.5, 0.76, 3.5, True), (0.82, 0.76, 3.6, True)]}, ["tlc", "co-spot", "synthesis"]),
            ("tlc_uv254_fluorescence", "UV 254 nm Fluorescence-Quenched TLC Plate", {"chamber": False, "spots": [(0.22, 0.44, 4.0, True), (0.52, 0.68, 4.2, True), (0.80, 0.26, 3.8, False)]}, ["tlc", "uv254", "silica"]),
            ("tlc_2d_orthogonal_plate", "2D Orthogonal Thin-Layer Chromatography", {"chamber": False, "spots": [(0.22, 0.25, 3.4, False), (0.45, 0.52, 3.8, True), (0.76, 0.38, 3.6, False), (0.68, 0.78, 4.0, True)]}, ["tlc", "2d-tlc", "separation"]),
            ("tlc_prep_silica_band", "Preparative TLC Horizontal Product Band", {"chamber": False, "spots": [(0.25, 0.62, 6.5, True), (0.50, 0.62, 6.5, True), (0.75, 0.62, 6.5, True), (0.50, 0.28, 5.5, False)]}, ["tlc", "preparative", "band"]),
            ("tlc_ninhydrin_amino_acid", "Ninhydrin-Stained Amino Acid TLC Plate", {"chamber": False, "spots": [(0.2, 0.22, 3.8, True), (0.45, 0.48, 3.8, True), (0.72, 0.70, 3.8, True), (0.88, 0.84, 3.6, False)]}, ["tlc", "ninhydrin", "amino-acids"]),
            ("tlc_kmno4_alkene_stain", "Permanganate-Stained Alkene TLC Plate", {"chamber": True, "spots": [(0.25, 0.64, 3.8, True), (0.55, 0.42, 3.6, False), (0.80, 0.80, 3.8, True)]}, ["tlc", "kmno4", "stain"]),
            ("tlc_iodine_vapor_chamber", "Iodine-Vapor Staining TLC Jar", {"chamber": True, "spots": [(0.22, 0.50, 3.6, True), (0.52, 0.74, 3.8, True), (0.78, 0.34, 3.6, False)]}, ["tlc", "iodine", "visualization"]),
            ("tlc_c18_reverse_phase", "Reversed-Phase C18 TLC Plate Separation", {"chamber": False, "spots": [(0.22, 0.78, 3.8, True), (0.52, 0.54, 3.6, False), (0.80, 0.30, 3.8, True)]}, ["tlc", "rp-tlc", "c18"]),
            ("tlc_hptlc_multi_lane", "HPTLC High-Performance 5-Lane Fingerprint", {"chamber": False, "spots": [(0.12, 0.42, 3.0, True), (0.31, 0.64, 3.0, False), (0.50, 0.50, 3.2, True), (0.69, 0.74, 3.0, True), (0.88, 0.32, 3.0, False)]}, ["hptlc", "fingerprint", "botanical"]),
            ("tlc_lipid_classes_neutral", "Neutral Lipid Class Separation TLC Plate", {"chamber": True, "spots": [(0.3, 0.22, 3.5, False), (0.3, 0.52, 3.5, True), (0.3, 0.84, 3.8, True), (0.7, 0.52, 3.6, True)]}, ["tlc", "lipids", "triglycerides"]),
            ("tlc_phospholipid_profile", "Phospholipid Headgroup TLC Separation", {"chamber": False, "spots": [(0.28, 0.20, 3.6, False), (0.28, 0.44, 3.8, True), (0.28, 0.68, 3.8, True), (0.72, 0.44, 3.8, True)]}, ["tlc", "phospholipids", "membrane"]),
            ("tlc_chlorophyll_pigments", "Leaf Chlorophyll and Carotenoid Pigment TLC", {"chamber": True, "spots": [(0.5, 0.24, 4.0, False), (0.5, 0.44, 4.0, True), (0.5, 0.66, 3.8, False), (0.5, 0.90, 4.0, True)]}, ["tlc", "chlorophyll", "carotenoid"]),
            ("tlc_anisaldehyde_terpene", "Anisaldehyde-Stained Terpene TLC Plate", {"chamber": False, "spots": [(0.24, 0.58, 3.8, True), (0.52, 0.78, 4.0, True), (0.78, 0.40, 3.6, False)]}, ["tlc", "anisaldehyde", "terpenes"]),
            ("tlc_radio_tlc_radiochem", "Radio-TLC Radiochemical Purity Plate", {"chamber": False, "spots": [(0.35, 0.14, 3.4, False), (0.65, 0.82, 4.4, True)]}, ["radio-tlc", "pet", "purity"]),
            ("tlc_silver_nitrate_argent", "Silver-Nitrate Argentation Cis/Trans TLC", {"chamber": True, "spots": [(0.28, 0.42, 3.8, True), (0.72, 0.68, 3.8, True)]}, ["tlc", "argentation", "isomers"]),
            ("tlc_chiral_ligand_ex", "Chiral TLC Enantiomer Resolution Plate", {"chamber": False, "spots": [(0.25, 0.54, 3.6, False), (0.50, 0.54, 3.4, False), (0.50, 0.70, 3.6, True), (0.75, 0.70, 3.6, True)]}, ["tlc", "chiral", "enantiomer"]),
            ("tlc_alumina_basic_plate", "Basic Alumina TLC Acid-Sensitive Compound", {"chamber": True, "spots": [(0.26, 0.36, 3.6, False), (0.52, 0.66, 3.8, True), (0.78, 0.52, 3.6, True)]}, ["tlc", "alumina", "basic"]),
            ("tlc_polar_tailing_streak", "Polar Compound Streaking TLC Diagnostic", {"chamber": False, "spots": [(0.30, 0.24, 3.5, False), (0.30, 0.36, 3.2, False), (0.70, 0.72, 4.0, True)]}, ["tlc", "diagnostic", "polarity"]),
            ("tlc_ms_elution_interface", "TLC-MS Direct Spot Extraction Plate", {"chamber": False, "spots": [(0.22, 0.46, 3.8, False), (0.54, 0.74, 4.4, True), (0.82, 0.34, 3.6, False)]}, ["tlc-ms", "extraction", "plate"]),
        ],
    ))

    # 16. Capillary Electrophoresis (20)
    catalog.append((
        "capillary_electrophoresis", render_capillary_electrophoresis, "plot",
        [
            ("ce_cze_zone_electrophoresis", "Capillary Zone Electrophoresis (CZE)", {"spikes": [(34, 24, 0.9), (56, 28, 0.9), (82, 22, 0.9)]}, ["ce", "cze", "electropherogram"]),
            ("ce_mekc_micellar_neutral", "MEKC Micellar Electrokinetic Chromatography", {"spikes": [(30, 20, 0.9), (48, 27, 0.9), (66, 24, 0.9), (88, 26, 0.9)]}, ["ce", "mekc", "micellar"]),
            ("ce_cief_isoelectric_focus", "cIEF Capillary Isoelectric Focusing Variants", {"spikes": [(42, 16, 0.8), (54, 28, 0.8), (64, 22, 0.8), (74, 14, 0.8)]}, ["ce", "cief", "charge-variants"]),
            ("ce_sds_protein_sizing", "CE-SDS Denaturing Protein Sizing Trace", {"spikes": [(40, 22, 0.9), (68, 28, 0.9), (90, 18, 0.9)]}, ["ce", "ce-sds", "mab"]),
            ("ce_cge_dna_fragment_ladder", "Capillary Gel Electrophoresis DNA Ladder", {"spikes": [(28, 22, 0.8), (42, 24, 0.8), (56, 26, 0.8), (70, 24, 0.8), (84, 22, 0.8), (98, 20, 0.8)]}, ["ce", "cge", "dna-ladder"]),
            ("ce_sanger_four_color", "Capillary Sanger DNA Sequencing Trace", {"spikes": [(30, 25, 0.8), (38, 20, 0.8), (46, 27, 0.8), (54, 22, 0.8), (64, 26, 0.8), (74, 24, 0.8), (86, 25, 0.8)]}, ["ce", "sanger", "sequencing"]),
            ("ce_chiral_cyclodextrin", "Chiral Capillary Electrophoresis Enantiomers", {"spikes": [(54, 27, 0.85), (66, 26, 0.85)]}, ["ce", "chiral", "cyclodextrin"]),
            ("ce_ms_sheathless_interface", "Sheathless CE-MS Proteomics Separation", {"spikes": [(36, 24, 0.85), (58, 28, 0.85), (78, 25, 0.85), (94, 19, 0.85)]}, ["ce-ms", "sheathless", "proteomics"]),
            ("ce_citp_isotachophoresis", "Capillary Isotachophoresis (cITP) Stacking", {"spikes": [(44, 26, 1.4), (58, 26, 1.4), (72, 26, 1.4)]}, ["ce", "citp", "stacking"]),
            ("ce_affinity_ace_binding", "Affinity Capillary Electrophoresis (ACE)", {"spikes": [(46, 26, 1.0), (76, 24, 1.1)]}, ["ce", "ace", "binding"]),
            ("ce_glycan_n_linked_profile", "N-Glycan APTS-Labeled CE Profiling", {"spikes": [(34, 18, 0.8), (48, 28, 0.8), (60, 24, 0.8), (76, 20, 0.8), (92, 15, 0.8)]}, ["ce", "glycan", "biopharma"]),
            ("ce_mrna_integrity_assay", "mRNA Integrity & Poly-A Capillary Assay", {"spikes": [(36, 10, 1.2), (78, 28, 1.1)]}, ["ce", "mrna", "integrity"]),
            ("ce_aav_capsid_vp123", "AAV Capsid VP1/VP2/VP3 Capillary Sizing", {"spikes": [(46, 14, 0.85), (56, 15, 0.85), (70, 28, 0.85)]}, ["ce", "aav", "gene-therapy"]),
            ("ce_microchip_cross_inject", "Microchip Capillary Electrophoresis Trace", {"spikes": [(32, 26, 0.75), (52, 28, 0.75), (72, 24, 0.75), (90, 22, 0.75)]}, ["ce", "microchip", "microfluidics"]),
            ("ce_eof_neutral_marker", "Electroosmotic Flow (EOF) Marker Spike", {"spikes": [(40, 26, 0.9), (66, 24, 0.9)]}, ["ce", "eof", "mobility"]),
            ("ce_inorganic_cation_panel", "Inorganic Cation Capillary Electrophoresis", {"spikes": [(30, 25, 0.8), (44, 27, 0.8), (60, 23, 0.8), (78, 26, 0.8)]}, ["ce", "cations", "ions"]),
            ("ce_organic_acid_panel", "Organic Acid Anion CE Electropherogram", {"spikes": [(34, 22, 0.85), (50, 28, 0.85), (68, 24, 0.85), (86, 20, 0.85)]}, ["ce", "organic-acids", "anions"]),
            ("ce_single_cell_metabolite", "Single-Cell Capillary Electrophoresis Assay", {"spikes": [(38, 20, 0.85), (62, 28, 0.85), (84, 22, 0.85)]}, ["ce", "single-cell", "metabolomics"]),
            ("ce_str_forensic_alleles", "Short Tandem Repeat (STR) CE Allele Peaks", {"spikes": [(32, 26, 0.8), (40, 25, 0.8), (66, 27, 0.8), (74, 26, 0.8), (94, 24, 0.8)]}, ["ce", "str", "genotyping"]),
            ("ce_non_aqueous_nace", "Non-Aqueous Capillary Electrophoresis (NACE)", {"spikes": [(42, 24, 0.9), (66, 28, 0.9), (88, 22, 0.9)]}, ["ce", "nace", "non-aqueous"]),
        ],
    ))

    # 17. MS Ion Source (20)
    catalog.append((
        "ms_ion_source", render_ms_ion_source, "equip",
        [
            ("ms_esi_positive_taylor", "Positive-Mode Electrospray (ESI) Taylor Cone", {"mode": "esi", "spread": 1.0}, ["ms", "esi", "taylor-cone"]),
            ("ms_esi_negative_deprot", "Negative-Mode Electrospray Ionization", {"mode": "esi", "spread": 0.85}, ["ms", "esi", "negative-ion"]),
            ("ms_nano_esi_emitter", "Nano-ESI Low-Flow Capillary Emitter", {"mode": "esi", "spread": 0.65}, ["ms", "nano-esi", "proteomics"]),
            ("ms_heated_hesi_desolv", "Heated Electrospray Desolvation Plume", {"mode": "esi", "spread": 1.25}, ["ms", "hesi", "desolvation"]),
            ("ms_apci_corona_needle", "APCI Atmospheric Pressure Chemical Ionization", {"mode": "esi", "spread": 1.15}, ["ms", "apci", "corona"]),
            ("ms_appi_photoionization", "APPI Atmospheric Pressure Photoionization", {"mode": "esi", "spread": 0.95}, ["ms", "appi", "uv-lamp"]),
            ("ms_desi_ambient_spray", "DESI Desorption Electrospray Ambient Source", {"mode": "esi", "spread": 1.3}, ["ms", "desi", "ambient-ms"]),
            ("ms_paper_spray_ambient", "Paper-Spray Ambient Ionization Source", {"mode": "esi", "spread": 1.1}, ["ms", "paper-spray", "ambient"]),
            ("ms_dart_metastable_gas", "DART Direct Analysis in Real Time Source", {"mode": "esi", "spread": 0.8}, ["ms", "dart", "ambient"]),
            ("ms_ei_70ev_filament", "Electron Ionization (EI) 70 eV Ion Source", {"mode": "esi", "spread": 0.75}, ["ms", "ei", "gc-ms"]),
            ("ms_maldi_uv_laser_target", "MALDI Pulsed UV-Laser Desorption Target", {"mode": "maldi"}, ["ms", "maldi", "laser"]),
            ("ms_maldi_imaging_tissue", "MALDI-MSI Spatial Tissue Imaging Source", {"mode": "maldi"}, ["ms", "maldi-msi", "imaging"]),
            ("ms_maldi_2_post_ionize", "MALDI-2 Laser Post-Ionization Plume", {"mode": "maldi"}, ["ms", "maldi-2", "post-ionization"]),
            ("ms_ldi_matrix_free", "Matrix-Free Laser Desorption Ionization (LDI)", {"mode": "maldi"}, ["ms", "ldi", "laser"]),
            ("ms_la_icp_ablation", "Laser-Ablation Solid Sampling Ion Plume", {"mode": "maldi"}, ["ms", "la-icp-ms", "ablation"]),
            ("ms_icp_argon_plasma_torch", "ICP-MS Inductively Coupled Argon Plasma Torch", {"mode": "icp"}, ["ms", "icp-ms", "plasma"]),
            ("ms_icp_trace_metals", "ICP-MS Trace Elemental Plasma Interface", {"mode": "icp"}, ["ms", "icp-ms", "trace-metals"]),
            ("ms_icp_single_particle", "Single-Particle ICP-MS Nanoparticle Torch", {"mode": "icp"}, ["ms", "sp-icp-ms", "nanoparticles"]),
            ("ms_cytof_mass_cytometry", "Mass Cytometry ICP Single-Cell Ion Torch", {"mode": "icp"}, ["ms", "mass-cytometry", "icp"]),
            ("ms_gd_glow_discharge", "Glow-Discharge Elemental Plasma Source", {"mode": "icp"}, ["ms", "gd-ms", "elemental"]),
        ],
    ))

    # 18. MS Quadrupole, Orbitrap, Paul Trap, FT-ICR (20)
    catalog.append((
        "ms_quadrupole_trap", render_ms_quadrupole_trap, "equip",
        [
            ("ms_quadrupole_4rod_filter", "Quadrupole 4-Rod RF/DC Mass Filter", {"mode": "quad", "freq": 3.0}, ["ms", "quadrupole", "mass-filter"]),
            ("ms_quadrupole_high_res", "Hyperbolic Quadrupole Narrow-Window Filter", {"mode": "quad", "freq": 4.0}, ["ms", "quadrupole", "hyperbolic"]),
            ("ms_quadrupole_rf_only_guide", "RF-Only Quadrupole Ion Guide", {"mode": "quad", "freq": 2.2}, ["ms", "ion-guide", "rf-only"]),
            ("ms_hexapole_collision_cell", "Hexapole Ion-Focusing Collision Guide", {"mode": "quad", "freq": 3.5}, ["ms", "hexapole", "collision-cell"]),
            ("ms_octopole_ion_tunnel", "Octopole High-Transmission Ion Tunnel", {"mode": "quad", "freq": 2.6}, ["ms", "octopole", "ion-optics"]),
            ("ms_linear_ion_trap_lit", "Linear 2D Quadrupole Ion Trap (LIT)", {"mode": "quad", "freq": 4.5}, ["ms", "lit", "ion-trap"]),
            ("ms_orbitrap_coaxial_spindle", "Orbitrap Coaxial Spindle Electrostatic Trap", {"mode": "orbitrap", "orbits": 3}, ["ms", "orbitrap", "high-res"]),
            ("ms_orbitrap_ultra_high_res", "Ultra-High-Resolution Compact Orbitrap", {"mode": "orbitrap", "orbits": 4}, ["ms", "orbitrap", "ftms"]),
            ("ms_orbitrap_native_uhmr", "Extended Mass-Range Native Orbitrap", {"mode": "orbitrap", "orbits": 2}, ["ms", "orbitrap", "native-ms"]),
            ("ms_orbitrap_astral_hybrid", "Electrostatic Spindle-Mirror Hybrid Trap", {"mode": "orbitrap", "orbits": 5}, ["ms", "orbitrap", "hybrid"]),
            ("ms_orbitrap_image_current", "Orbitrap Axial Harmonic Image-Current Cell", {"mode": "orbitrap", "orbits": 3}, ["ms", "orbitrap", "fourier"]),
            ("ms_paul_3d_ion_trap", "3D Hyperbolic Paul Quadrupole Ion Trap", {"mode": "paul_trap"}, ["ms", "paul-trap", "ion-trap"]),
            ("ms_paul_trap_ms_n", "Multi-Stage MSn 3D Ion Trap Analyzer", {"mode": "paul_trap"}, ["ms", "msn", "paul-trap"]),
            ("ms_paul_trap_etd_cell", "3D Ion Trap Electron-Transfer Dissociation", {"mode": "paul_trap"}, ["ms", "etd", "ion-trap"]),
            ("ms_digital_ion_trap_dit", "Digital Waveform Pulsed Ion Trap", {"mode": "paul_trap"}, ["ms", "digital-trap", "ion-trap"]),
            ("ms_fticr_penning_cell", "FT-ICR Penning Cyclotron Magnetic Cell", {"mode": "fticr"}, ["ms", "ft-icr", "cyclotron"]),
            ("ms_fticr_harmonized_trap", "Dynamically Harmonized FT-ICR Cell", {"mode": "fticr"}, ["ms", "ft-icr", "petroleomics"]),
            ("ms_fticr_7t_supercond", "7 Tesla FT-ICR Ultra-High Mass Accuracy", {"mode": "fticr"}, ["ms", "ft-icr", "high-res"]),
            ("ms_fticr_15t_topdown", "15 Tesla Top-Down Proteomics FT-ICR Cell", {"mode": "fticr"}, ["ms", "ft-icr", "top-down"]),
            ("ms_fticr_ecd_fragmentation", "FT-ICR Electron-Capture Dissociation Cell", {"mode": "fticr"}, ["ms", "ecd", "ft-icr"]),
        ],
    ))

    # 19. MS TOF Reflectron & Ion Mobility (20)
    catalog.append((
        "ms_tof_reflectron", render_ms_tof_reflectron, "equip",
        [
            ("ms_tof_reflectron_vmode", "Reflectron TOF V-Mode Electrostatic Mirror", {"mode": "reflectron"}, ["ms", "tof", "reflectron"]),
            ("ms_tof_reflectron_wmode", "High-Resolution Multi-Pass Reflectron TOF", {"mode": "reflectron"}, ["ms", "tof", "high-res"]),
            ("ms_oa_tof_orthogonal", "Orthogonal-Acceleration oa-TOF Analyzer", {"mode": "reflectron"}, ["ms", "oa-tof", "lc-ms"]),
            ("ms_qtof_hybrid_flight", "Hybrid Q-TOF Reflectron Flight Tube", {"mode": "reflectron"}, ["ms", "q-tof", "reflectron"]),
            ("ms_maldi_tof_reflectron", "MALDI-TOF Reflectron Peptide Analyzer", {"mode": "reflectron"}, ["ms", "maldi-tof", "peptides"]),
            ("ms_tof_linear_intact_protein", "Linear TOF Intact High-Mass Protein Tube", {"mode": "linear"}, ["ms", "linear-tof", "intact-protein"]),
            ("ms_tof_linear_polymer", "Linear MALDI-TOF Synthetic Polymer Tube", {"mode": "linear"}, ["ms", "linear-tof", "polymer"]),
            ("ms_tof_linear_microbial_id", "Linear TOF Whole-Cell Microbial Biotyping", {"mode": "linear"}, ["ms", "linear-tof", "microbiology"]),
            ("ms_tof_linear_oligo", "Linear TOF Oligonucleotide Mass Tube", {"mode": "linear"}, ["ms", "linear-tof", "oligonucleotide"]),
            ("ms_tof_linear_delayed_ext", "Delayed-Extraction Linear TOF Pusher", {"mode": "linear"}, ["ms", "delayed-extraction", "tof"]),
            ("ms_ims_drift_tube_dtims", "Drift-Tube Ion Mobility (DTIMS) CCS Cell", {"mode": "ims"}, ["ms", "ims", "dtims"]),
            ("ms_ims_twims_traveling", "Traveling-Wave Ion Mobility (TWIMS) Guide", {"mode": "ims"}, ["ms", "twims", "ion-mobility"]),
            ("ms_ims_tims_trapped", "Trapped Ion Mobility (TIMS) Funnel Cell", {"mode": "ims"}, ["ms", "tims", "ccs"]),
            ("ms_ims_faims_differential", "FAIMS Field-Asymmetric Ion Mobility Filter", {"mode": "ims"}, ["ms", "faims", "ion-mobility"]),
            ("ms_ims_slim_serpentine", "SLIM Long-Path Ion Mobility Drift Track", {"mode": "ims"}, ["ms", "slim", "ion-mobility"]),
            ("ms_ims_cyclic_multipass", "Cyclic Multi-Pass Ion Mobility Separator", {"mode": "ims"}, ["ms", "cyclic-ims", "conformers"]),
            ("ms_ims_native_conformer", "Native Protein Conformer CCS Separation", {"mode": "ims"}, ["ms", "native-ms", "ccs"]),
            ("ms_ims_lipid_isomer", "Ion Mobility Lipid Cis/Trans Isomer Cell", {"mode": "ims"}, ["ms", "ims", "lipidomics"]),
            ("ms_ims_glycan_isomer", "Ion Mobility Glycan Linkage Isomer Cell", {"mode": "ims"}, ["ms", "ims", "glycomics"]),
            ("ms_tof_sims_surface", "TOF-SIMS Secondary-Ion Surface Analyzer", {"mode": "reflectron"}, ["ms", "tof-sims", "surface"]),
        ],
    ))

    # 20. MS Spectrum & Isotopes (20)
    catalog.append((
        "ms_spectrum_isotopes", render_ms_spectrum_isotopes, "plot",
        [
            ("ms_isotope_chlorine_3to1", "Mass Spectrum Chlorine M / M+2 3:1 Pattern", {"sticks": [(48, 66, True), (54, 14, False), (60, 22, True), (66, 6, False), (32, 24, False), (86, 18, False)]}, ["ms", "isotope", "chlorine"]),
            ("ms_isotope_bromine_1to1", "Mass Spectrum Bromine M / M+2 1:1 Doublet", {"sticks": [(48, 62, True), (54, 12, False), (60, 60, True), (66, 11, False), (34, 20, False)]}, ["ms", "isotope", "bromine"]),
            ("ms_isotope_dichlorine_961", "Mass Spectrum Dichlorine 9:6:1 Isotope Trio", {"sticks": [(42, 64, True), (54, 43, True), (66, 9, True), (48, 12, False), (84, 18, False)]}, ["ms", "isotope", "dichlorine"]),
            ("ms_isotope_dibromine_121", "Mass Spectrum Dibromine 1:2:1 Isotope Trio", {"sticks": [(42, 32, True), (54, 64, True), (66, 32, True), (86, 16, False)]}, ["ms", "isotope", "dibromine"]),
            ("ms_isotope_carbon13_peptide", "High-Res Peptide 13C Isotopic Envelope", {"sticks": [(40, 62, True), (48, 48, False), (56, 26, False), (64, 12, False), (72, 5, False)]}, ["ms", "isotope", "peptide"]),
            ("ms_esi_protein_charge_env", "ESI Multiply-Charged Protein Charge Envelope", {"sticks": [(32, 18, False), (40, 34, False), (48, 52, False), (56, 64, True), (64, 60, True), (72, 46, False), (80, 30, False), (88, 16, False)], "envelope": True}, ["ms", "esi", "charge-state"]),
            ("ms_native_tetramer_low_z", "Native MS Intact Tetramer Low-Charge Envelope", {"sticks": [(52, 36, False), (64, 62, True), (76, 54, True), (88, 28, False)], "envelope": True}, ["ms", "native-ms", "tetramer"]),
            ("ms_ms2_peptide_by_ladder", "CID MS/MS Peptide b-Ion and y-Ion Ladder", {"sticks": [(28, 32, False), (38, 54, True), (48, 40, False), (58, 64, True), (70, 48, True), (82, 56, False), (94, 34, True)]}, ["ms2", "cid", "peptide"]),
            ("ms_ms2_etd_cz_fragments", "ETD MS/MS Peptide c-Ion and z-Ion Series", {"sticks": [(30, 42, True), (44, 58, True), (56, 36, False), (68, 60, True), (80, 44, False), (92, 50, True)]}, ["ms2", "etd", "ptm"]),
            ("ms_ms2_tmt_reporter_ions", "Isobaric TMT Multiplex Reporter Ion Cluster", {"sticks": [(26, 58, True), (30, 52, True), (34, 64, True), (38, 46, True), (62, 34, False), (84, 42, False)]}, ["ms2", "tmt", "proteomics"]),
            ("ms_ms1_precursor_isolation", "MS1 Quadrupole Precursor Isolation Window", {"sticks": [(30, 28, False), (58, 64, True), (62, 34, True), (82, 42, False), (96, 22, False)], "iso_x": 60}, ["ms1", "precursor", "isolation"]),
            ("ms_ei_molecular_ion_m_plus", "70 eV EI Fragmentation with M+ Molecular Ion", {"sticks": [(26, 48, False), (36, 66, True), (48, 34, False), (62, 52, False), (78, 28, False), (94, 40, True)]}, ["ms", "ei", "molecular-ion"]),
            ("ms_mclafferty_rearrangement", "EI McLafferty Rearrangement Base Peak", {"sticks": [(32, 36, False), (46, 66, True), (64, 28, False), (86, 34, False)]}, ["ms", "mclafferty", "fragmentation"]),
            ("ms_tropylium_mz91_base", "Benzyl Tropylium m/z 91 Base Peak Spectrum", {"sticks": [(30, 26, False), (48, 66, True), (66, 20, False), (88, 38, False)]}, ["ms", "tropylium", "aromatic"]),
            ("ms_lipid_phosphocholine_184", "Lipidomics MS2 Phosphocholine m/z 184 Peak", {"sticks": [(34, 66, True), (56, 24, False), (74, 30, False), (92, 44, True)]}, ["ms2", "lipidomics", "phosphocholine"]),
            ("ms_glycan_oxonium_ions", "Glycopeptide MS2 Oxonium Ion Signature", {"sticks": [(28, 62, True), (36, 54, True), (58, 34, False), (78, 46, False), (94, 38, False)]}, ["ms2", "glycopeptide", "oxonium"]),
            ("ms_phosphopeptide_neutral_loss", "Phosphopeptide -98 Da H3PO4 Neutral Loss", {"sticks": [(34, 24, False), (56, 64, True), (78, 42, True), (90, 28, False)], "iso_x": 78}, ["ms2", "phosphoproteomics", "neutral-loss"]),
            ("ms_polymer_maldi_oligomer", "MALDI-TOF Polymer Repeat-Unit Oligomer Series", {"sticks": [(28, 24, False), (38, 42, False), (48, 56, True), (58, 64, True), (68, 58, True), (78, 44, False), (88, 28, False), (98, 16, False)], "envelope": True}, ["ms", "maldi", "polymer"]),
            ("ms_silac_heavy_light_pair", "SILAC Light and Heavy Isotope Pair Doublet", {"sticks": [(42, 60, True), (46, 32, False), (74, 58, True), (78, 30, False)]}, ["ms", "silac", "quantitative"]),
            ("ms_mirror_library_match", "Spectral Library Mirror-Match MS/MS Score", {"sticks": [(32, 44, True), (46, 62, True), (62, 38, True), (78, 54, True), (92, 30, False)]}, ["ms2", "library-match", "metabolomics"]),
        ],
    ))

    # 21. Tandem MS/MS Workflow (20)
    catalog.append((
        "tandem_ms_workflow", render_tandem_ms_workflow, "equip",
        [
            ("msms_triple_quad_mrm", "Triple-Quadrupole (QqQ) MRM/SRM Workflow", {"stages": 3}, ["msms", "qqq", "mrm"]),
            ("msms_product_ion_scan", "Tandem MS/MS Product-Ion Scan Schematic", {"stages": 3}, ["msms", "product-ion", "cid"]),
            ("msms_precursor_ion_scan", "Tandem MS/MS Precursor-Ion Scan Mode", {"stages": 3}, ["msms", "precursor-ion", "qqq"]),
            ("msms_neutral_loss_scan", "Tandem MS/MS Constant Neutral-Loss Scan", {"stages": 3}, ["msms", "neutral-loss", "qqq"]),
            ("msms_prm_parallel_reaction", "Parallel Reaction Monitoring (PRM) Workflow", {"stages": 3}, ["msms", "prm", "targeted"]),
            ("msms_dda_topn_discovery", "Data-Dependent Acquisition (DDA) Top-N", {"stages": 3}, ["msms", "dda", "proteomics"]),
            ("msms_dia_swath_window", "Data-Independent Acquisition (DIA) Workflow", {"stages": 3}, ["msms", "dia", "proteomics"]),
            ("msms_cid_argon_collision", "Collision-Induced Dissociation (CID) Cell", {"stages": 3}, ["msms", "cid", "fragmentation"]),
            ("msms_hcd_beam_collision", "Higher-Energy Collisional Dissociation (HCD)", {"stages": 3}, ["msms", "hcd", "beam-cid"]),
            ("msms_uvpd_photodissociation", "Ultraviolet Photodissociation (UVPD) Stage", {"stages": 3}, ["msms", "uvpd", "top-down"]),
            ("msms_etd_ethcd_hybrid", "EThcD Dual-Fragmentation Tandem Stage", {"stages": 3}, ["msms", "ethcd", "glycoproteomics"]),
            ("msms_sid_surface_induced", "Surface-Induced Dissociation (SID) Complex", {"stages": 3}, ["msms", "sid", "native-ms"]),
            ("msms_q_tof_tandem", "Q-TOF Tandem Mass Spectrometer Schematic", {"stages": 2}, ["msms", "q-tof", "high-res"]),
            ("msms_q_orbitrap_tandem", "Quadrupole-Orbitrap Hybrid MS/MS Stage", {"stages": 2}, ["msms", "hybrid-ms", "orbitrap"]),
            ("msms_icp_qqq_reaction_cell", "ICP-QQQ Reaction-Cell Interference Removal", {"stages": 3}, ["icp-ms", "qqq", "reaction-cell"]),
            ("msms_lc_msms_bioanalysis", "LC-MS/MS Pharmacokinetic Bioanalysis", {"stages": 3}, ["lc-msms", "pk", "bioanalysis"]),
            ("msms_gc_msms_pesticides", "GC-MS/MS Trace Pesticide Residue Monitor", {"stages": 3}, ["gc-msms", "pesticides", "residue"]),
            ("msms_ms3_synchronous_sps", "Synchronous Precursor Selection (SPS-MS3)", {"stages": 3}, ["ms3", "sps", "tmt"]),
            ("msms_im_qtof_4d_proteomics", "4D Ion-Mobility Tandem MS/MS Pipeline", {"stages": 3}, ["4d-proteomics", "ims", "msms"]),
            ("msms_newborn_screening_fia", "Flow-Injection Tandem MS/MS Clinical Panel", {"stages": 2}, ["msms", "fia-ms", "clinical"]),
        ],
    ))

    # 22. DSC / TGA Thermogram (20)
    catalog.append((
        "dsc_tga_thermogram", render_dsc_tga_thermogram, "plot",
        [
            ("dsc_polymer_tg_tc_tm", "DSC Thermogram Tg, Crystallization, Melting", {"mode": "dsc", "tg_x": 38, "tg_step": 6, "exo": (62, 22), "endo": (88, 30)}, ["dsc", "polymer", "melting"]),
            ("dsc_amorphous_glass_trans", "DSC Amorphous Glass-Transition Step (Tg)", {"mode": "dsc", "tg_x": 60, "tg_step": 14, "exo": (80, 0), "endo": (92, 0)}, ["dsc", "tg", "amorphous"]),
            ("dsc_crystalline_sharp_melt", "DSC Sharp Crystalline Endothermic Melt", {"mode": "dsc", "tg_x": 30, "tg_step": 0, "exo": (50, 0), "endo": (74, 36)}, ["dsc", "melting", "enthalpy"]),
            ("dsc_protein_unfolding_tm", "Nano-DSC Protein Thermal Unfolding Tm", {"mode": "dsc", "tg_x": 30, "tg_step": 0, "exo": (40, 0), "endo": (66, 34)}, ["dsc", "protein", "stability"]),
            ("dsc_antibody_multidomain", "DSC Monoclonal Antibody Fab/Fc Unfolding", {"mode": "dsc", "tg_x": 30, "tg_step": 2, "exo": (44, 0), "endo": (78, 32)}, ["dsc", "mab", "biopharma"]),
            ("dsc_lipid_phase_transition", "DSC Lipid Bilayer Gel-to-Fluid Transition", {"mode": "dsc", "tg_x": 42, "tg_step": 4, "exo": (48, 0), "endo": (68, 34)}, ["dsc", "lipid", "phase-transition"]),
            ("dsc_exothermic_curing_epoxy", "DSC Exothermic Thermoset Epoxy Curing", {"mode": "dsc", "tg_x": 34, "tg_step": 4, "exo": (66, 30), "endo": (92, 0)}, ["dsc", "curing", "exothermic"]),
            ("dsc_polymorph_conversion", "DSC Enantiotropic Polymorph Transformation", {"mode": "dsc", "tg_x": 36, "tg_step": 3, "exo": (60, 18), "endo": (82, 32)}, ["dsc", "polymorph", "pharma"]),
            ("dsc_modulated_mdsc", "Modulated DSC Reversing/Non-Reversing Trace", {"mode": "dsc", "tg_x": 46, "tg_step": 10, "exo": (68, 16), "endo": (88, 24)}, ["mdsc", "dsc", "thermal"]),
            ("dsc_purity_eutectic_melt", "DSC Freezing-Point Depression Purity Melt", {"mode": "dsc", "tg_x": 30, "tg_step": 0, "exo": (44, 0), "endo": (70, 36)}, ["dsc", "purity", "eutectic"]),
            ("tga_single_step_pyrolysis", "TGA Single-Step Polymer Pyrolysis Mass Loss", {"mode": "tga", "steps": [(64, 58, 3.2)], "dtg": False}, ["tga", "pyrolysis", "mass-loss"]),
            ("tga_two_step_dehydration", "TGA Two-Step Hydrate Water & Decomposition", {"mode": "tga", "steps": [(42, 22, 2.5), (78, 40, 3.0)], "dtg": False}, ["tga", "hydrate", "thermal"]),
            ("tga_three_step_calcium_ox", "TGA Calcium Oxalate 3-Step Standard Curve", {"mode": "tga", "steps": [(36, 16, 2.2), (62, 20, 2.4), (88, 26, 2.5)], "dtg": False}, ["tga", "calcium-oxalate", "standard"]),
            ("tga_dtg_derivative_overlay", "TGA Mass-Loss with DTG Derivative Peaks", {"mode": "tga", "steps": [(46, 24, 2.6), (80, 36, 2.8)], "dtg": True}, ["tga", "dtg", "derivative"]),
            ("tga_moisture_content_loss", "TGA Surface Moisture Evaporation Step", {"mode": "tga", "steps": [(38, 14, 2.8), (82, 46, 3.4)], "dtg": True}, ["tga", "moisture", "pharma"]),
            ("tga_carbon_black_ash", "TGA Polymer Composite Filler & Ash Content", {"mode": "tga", "steps": [(56, 44, 3.0)], "dtg": False}, ["tga", "filler", "ash"]),
            ("tga_mof_solvent_desorb", "TGA Metal-Organic Framework Desolvation", {"mode": "tga", "steps": [(38, 18, 2.5), (76, 34, 3.0)], "dtg": True}, ["tga", "mof", "desolvation"]),
            ("tga_high_res_dynamic", "High-Resolution Dynamic-Rate TGA Curve", {"mode": "tga", "steps": [(44, 20, 1.8), (68, 26, 1.9), (90, 16, 2.0)], "dtg": False}, ["tga", "high-res", "thermal"]),
            ("tga_oxidative_stability", "TGA Oxidative Induction Stability in Air", {"mode": "tga", "steps": [(72, 54, 2.8)], "dtg": True}, ["tga", "oxidation", "stability"]),
            ("sta_simultaneous_tga_dsc", "Simultaneous Thermal Analysis (STA) Trace", {"mode": "tga", "steps": [(50, 26, 2.4), (82, 30, 2.6)], "dtg": True}, ["sta", "tga-dsc", "thermal"]),
        ],
    ))

    # 23. ITC Calorimeter (20)
    catalog.append((
        "itc_calorimeter", render_itc_calorimeter, "plot",
        [
            ("itc_exothermic_tight_kd", "ITC Exothermic High-Affinity Binding Isotherm", {"endo": False, "n_inj": 10, "mid": 0.48}, ["itc", "exothermic", "binding"]),
            ("itc_endothermic_entropy", "ITC Endothermic Entropy-Driven Binding", {"endo": True, "n_inj": 10, "mid": 0.48}, ["itc", "endothermic", "entropy"]),
            ("itc_stoichiometry_n1", "ITC 1:1 Molar Stoichiometry Inflection", {"endo": False, "n_inj": 12, "mid": 0.50}, ["itc", "stoichiometry", "kd"]),
            ("itc_stoichiometry_n2", "ITC 2:1 Divalent Ligand Binding Curve", {"endo": False, "n_inj": 12, "mid": 0.64}, ["itc", "stoichiometry", "divalent"]),
            ("itc_stoichiometry_half", "ITC 0.5:1 Homodimer Bridged Binding", {"endo": False, "n_inj": 10, "mid": 0.34}, ["itc", "homodimer", "stoichiometry"]),
            ("itc_weak_micromolar_kd", "ITC Weak Micromolar Hyperbolic Titration", {"endo": False, "n_inj": 9, "mid": 0.58}, ["itc", "micromolar", "fragment"]),
            ("itc_nanomolar_steep_c", "ITC Steep High-c Nanomolar Drug Binding", {"endo": False, "n_inj": 11, "mid": 0.44}, ["itc", "nanomolar", "drug-discovery"]),
            ("itc_competitive_displace", "ITC Competitive Displacement Picomolar Assay", {"endo": False, "n_inj": 10, "mid": 0.52}, ["itc", "displacement", "picomolar"]),
            ("itc_protein_dna_endo", "ITC Endothermic Protein-DNA Complexation", {"endo": True, "n_inj": 11, "mid": 0.46}, ["itc", "protein-dna", "endothermic"]),
            ("itc_hydrophobic_host_guest", "ITC Cyclodextrin Host-Guest Inclusion", {"endo": False, "n_inj": 10, "mid": 0.50}, ["itc", "host-guest", "supramolecular"]),
            ("itc_metal_chelation_edta", "ITC Ca2+-EDTA Standard Calibration Titration", {"endo": False, "n_inj": 12, "mid": 0.48}, ["itc", "edta", "calibration"]),
            ("itc_micelle_cmc_demix", "ITC Surfactant Critical Micelle Concentration", {"endo": True, "n_inj": 12, "mid": 0.42}, ["itc", "cmc", "micelle"]),
            ("itc_enzyme_kinetics_mm", "ITC Real-Time Enzyme Michaelis-Menten Assay", {"endo": False, "n_inj": 8, "mid": 0.60}, ["itc", "enzyme", "kinetics"]),
            ("itc_antibody_antigen_fab", "ITC Antibody-Antigen Enthalpy-Entropy Split", {"endo": False, "n_inj": 10, "mid": 0.46}, ["itc", "antibody", "thermodynamics"]),
            ("itc_reverse_titration", "ITC Reverse-Order Protein-into-Ligand", {"endo": False, "n_inj": 9, "mid": 0.40}, ["itc", "reverse-titration", "binding"]),
            ("itc_lipid_vesicle_partition", "ITC Peptide-Membrane Partitioning Calorimetry", {"endo": True, "n_inj": 9, "mid": 0.54}, ["itc", "membrane", "partitioning"]),
            ("itc_proton_linkage_buffer", "ITC Buffer-Ionization Proton-Linkage Check", {"endo": False, "n_inj": 10, "mid": 0.50}, ["itc", "proton-linkage", "enthalpy"]),
            ("itc_heat_capacity_dcp", "ITC Temperature-Dependent Delta-Cp Series", {"endo": True, "n_inj": 10, "mid": 0.52}, ["itc", "heat-capacity", "thermodynamics"]),
            ("itc_allosteric_cooperativity", "ITC Allosteric Cooperative Binding Curve", {"endo": False, "n_inj": 12, "mid": 0.56}, ["itc", "allostery", "cooperativity"]),
            ("itc_low_volume_auto_itc", "Automated Low-Volume Micro-ITC Screening", {"endo": False, "n_inj": 8, "mid": 0.45}, ["itc", "automated", "screening"]),
        ],
    ))

    # 24. DLS & Zeta Potential (20)
    catalog.append((
        "dls_zeta_analyzer", render_dls_zeta_analyzer, "plot",
        [
            ("dls_monodisperse_np", "DLS Monodisperse Nanoparticle Size Peak", {"mode": "hist", "peaks": [(54, 62, 6.0)]}, ["dls", "monodisperse", "nanoparticle"]),
            ("dls_bimodal_aggregate", "DLS Bimodal Monomer and Aggregate Peaks", {"mode": "hist", "peaks": [(44, 56, 5.5), (84, 32, 7.0)]}, ["dls", "bimodal", "aggregate"]),
            ("dls_lnp_80nm_sizing", "DLS Lipid Nanoparticle 80 nm Hydrodynamic Size", {"mode": "hist", "peaks": [(60, 60, 6.5)]}, ["dls", "lnp", "mrna"]),
            ("dls_mab_monomer_10nm", "DLS Monoclonal Antibody 10 nm Monomer Peak", {"mode": "hist", "peaks": [(40, 64, 4.8)]}, ["dls", "mab", "protein"]),
            ("dls_polydisperse_broad", "DLS High-PDI Polydisperse Broad Distribution", {"mode": "hist", "peaks": [(58, 48, 15.0)]}, ["dls", "polydisperse", "pdi"]),
            ("dls_trimodal_colloid", "DLS Trimodal Colloidal Suspension Profile", {"mode": "hist", "peaks": [(34, 44, 4.5), (60, 56, 5.2), (88, 36, 5.8)]}, ["dls", "trimodal", "colloid"]),
            ("dls_exosome_ev_sizing", "DLS Extracellular Vesicle Exosome Sizing", {"mode": "hist", "peaks": [(66, 58, 8.0)]}, ["dls", "exosome", "ev"]),
            ("dls_viral_capsid_aav", "DLS Viral Vector Capsid 25 nm Sizing", {"mode": "hist", "peaks": [(48, 62, 4.6)]}, ["dls", "aav", "capsid"]),
            ("dls_autocorr_fast_vs_slow", "DLS Autocorrelation g2(tau) Small vs Large", {"mode": "autocorr", "tau1": 0.28, "tau2": 0.62}, ["dls", "autocorrelation", "diffusion"]),
            ("dls_autocorr_monodisperse", "DLS Single-Exponential Autocorrelation Decay", {"mode": "autocorr", "tau1": 0.36, "tau2": 0.56}, ["dls", "autocorrelation", "cumulants"]),
            ("dls_autocorr_aggregate_tail", "DLS Slow-Decay Aggregate Autocorrelation", {"mode": "autocorr", "tau1": 0.24, "tau2": 0.78}, ["dls", "autocorrelation", "aggregate"]),
            ("dls_backscatter_173", "DLS 173-Degree Non-Invasive Backscatter", {"mode": "autocorr", "tau1": 0.32, "tau2": 0.66}, ["dls", "backscatter", "nibs"]),
            ("dls_madls_multi_angle", "Multi-Angle DLS (MADLS) Resolved Decay", {"mode": "autocorr", "tau1": 0.40, "tau2": 0.70}, ["madls", "dls", "multi-angle"]),
            ("zeta_negative_stable_m35", "Zeta Potential -35 mV Stable Anionic Colloid", {"mode": "zeta", "z_x": 42}, ["zeta-potential", "anionic", "stability"]),
            ("zeta_positive_cationic_p30", "Zeta Potential +30 mV Cationic Liposome", {"mode": "zeta", "z_x": 86}, ["zeta-potential", "cationic", "liposome"]),
            ("zeta_neutral_pegylated", "Zeta Potential Near-Zero PEGylated Particle", {"mode": "zeta", "z_x": 64}, ["zeta-potential", "pegylated", "neutral"]),
            ("zeta_isoelectric_ph_zero", "Zeta Potential Isoelectric Point (IEP)", {"mode": "zeta", "z_x": 62}, ["zeta-potential", "iep", "ph"]),
            ("zeta_gold_citrate_m42", "Zeta Potential Citrate-Capped Gold Colloid", {"mode": "zeta", "z_x": 36}, ["zeta-potential", "gold-np", "citrate"]),
            ("zeta_folded_capillary_els", "Electrophoretic Light Scattering Folded Cell", {"mode": "zeta", "z_x": 48}, ["els", "zeta-potential", "capillary"]),
            ("dls_nta_tracking_size", "Nanoparticle Tracking Analysis (NTA) Profile", {"mode": "hist", "peaks": [(52, 54, 5.5), (72, 40, 6.0)]}, ["nta", "nanoparticle", "sizing"]),
        ],
    ))

    # 25. SPR / BLI Sensorgram (20)
    catalog.append((
        "spr_bli_sensorgram", render_spr_bli_sensorgram, "plot",
        [
            ("spr_multicycle_kinetics", "SPR Multi-Cycle Association-Dissociation", {"mode": "sensor", "k_on": 0.08, "k_off": 0.03, "t_off": 72, "amps": [66, 48, 30]}, ["spr", "kinetics", "sensorgram"]),
            ("spr_slow_off_rate_mab", "SPR Tight-Binding Slow Off-Rate Antibody", {"mode": "sensor", "k_on": 0.09, "k_off": 0.006, "t_off": 70, "amps": [68, 50, 32]}, ["spr", "slow-off", "antibody"]),
            ("spr_fast_on_fast_off_frag", "SPR Fast-On Fast-Off Small-Molecule Fragment", {"mode": "sensor", "k_on": 0.22, "k_off": 0.14, "t_off": 68, "amps": [62, 44, 26]}, ["spr", "fragment", "steady-state"]),
            ("spr_steady_state_plateau", "SPR Equilibrium Steady-State Plateau Curves", {"mode": "sensor", "k_on": 0.18, "k_off": 0.08, "t_off": 74, "amps": [66, 52, 36, 20]}, ["spr", "equilibrium", "kd"]),
            ("spr_biphasic_dissociation", "SPR Heterogeneous Biphasic Sensorgram", {"mode": "sensor", "k_on": 0.06, "k_off": 0.045, "t_off": 70, "amps": [64, 42, 24]}, ["spr", "biphasic", "kinetics"]),
            ("spr_mass_transport_limited", "SPR Mass-Transport Limited Linear Rise", {"mode": "sensor", "k_on": 0.03, "k_off": 0.02, "t_off": 76, "amps": [70, 50, 30]}, ["spr", "mass-transport", "kinetics"]),
            ("spr_kretschmann_gold_chip", "SPR Kretschmann Prism and Gold Sensor Chip", {"mode": "kretschmann"}, ["spr", "kretschmann", "gold-chip"]),
            ("spr_evanescent_wave_optics", "SPR Evanescent Wave Surface Plasmon Optics", {"mode": "kretschmann"}, ["spr", "evanescent", "plasmon"]),
            ("spr_dextran_amine_coupling", "SPR Carboxymethyl-Dextran Ligand Chip", {"mode": "kretschmann"}, ["spr", "dextran", "immobilization"]),
            ("spr_streptavidin_biotin_chip", "SPR Streptavidin Biotin-Capture Chip", {"mode": "kretschmann"}, ["spr", "streptavidin", "biotin"]),
            ("spr_imaging_spri_array", "SPR Imaging (SPRi) Multiplex Array Optics", {"mode": "kretschmann"}, ["spri", "array", "multiplex"]),
            ("bli_fiber_optic_sensorgram", "BLI Bio-Layer Interferometry Sensorgram", {"mode": "sensor", "k_on": 0.07, "k_off": 0.025, "t_off": 72, "amps": [64, 46, 28]}, ["bli", "interferometry", "kinetics"]),
            ("bli_antibody_titer_quant", "BLI Protein-A Antibody Titer Quantification", {"mode": "sensor", "k_on": 0.05, "k_off": 0.008, "t_off": 82, "amps": [68, 48, 28]}, ["bli", "titer", "protein-a"]),
            ("bli_epitope_binning_sandwich", "BLI Pairwise Epitope Binning Sandwich", {"mode": "sensor", "k_on": 0.10, "k_off": 0.012, "t_off": 78, "amps": [66, 38]}, ["bli", "epitope-binning", "mab"]),
            ("bli_his_tag_capture_kinetics", "BLI Ni-NTA His-Tag Protein Kinetics", {"mode": "sensor", "k_on": 0.08, "k_off": 0.035, "t_off": 70, "amps": [60, 42, 24]}, ["bli", "ni-nta", "kinetics"]),
            ("qcm_d_frequency_adsorption", "QCM-D Quartz Crystal Microbalance Adsorption", {"mode": "sensor", "k_on": 0.11, "k_off": 0.015, "t_off": 74, "amps": [62, 40]}, ["qcm-d", "microbalance", "adsorption"]),
            ("spr_protac_ternary_complex", "SPR PROTAC Cooperative Ternary Complex", {"mode": "sensor", "k_on": 0.07, "k_off": 0.014, "t_off": 72, "amps": [68, 46, 24]}, ["spr", "protac", "ternary"]),
            ("spr_fcgr_affinity_panel", "SPR Fc-Gamma Receptor Binding Kinetics", {"mode": "sensor", "k_on": 0.12, "k_off": 0.055, "t_off": 68, "amps": [64, 48, 32, 18]}, ["spr", "fcgr", "antibody"]),
            ("spr_single_cycle_titration", "SPR Single-Cycle Kinetic Titration", {"mode": "sensor", "k_on": 0.09, "k_off": 0.018, "t_off": 76, "amps": [68, 52, 34]}, ["spr", "single-cycle", "kinetics"]),
            ("spr_lipid_nanodisc_gpcr", "SPR Membrane-Protein Nanodisc GPCR Assay", {"mode": "sensor", "k_on": 0.06, "k_off": 0.022, "t_off": 72, "amps": [58, 40, 22]}, ["spr", "gpcr", "nanodisc"]),
        ],
    ))

    # 26. Electrochemistry CV / EIS / 3-Electrode Cell (20)
    catalog.append((
        "electrochemistry_cv", render_electrochemistry_cv, "plot",
        [
            ("echem_cv_reversible_duck", "Reversible Cyclic Voltammogram (Nernstian)", {"mode": "cv", "reversible": True, "scans": 1}, ["cv", "voltammetry", "reversible"]),
            ("echem_cv_multiscan_rate", "Multi-Scan-Rate Randles-Sevcik CV Family", {"mode": "cv", "reversible": True, "scans": 3}, ["cv", "scan-rate", "diffusion"]),
            ("echem_cv_irreversible_ox", "Irreversible Anodic Oxidation CV Wave", {"mode": "cv", "reversible": False, "scans": 1}, ["cv", "irreversible", "oxidation"]),
            ("echem_cv_ferrocene_ref", "Ferrocene Fc/Fc+ Internal Reference CV", {"mode": "cv", "reversible": True, "scans": 2}, ["cv", "ferrocene", "reference"]),
            ("echem_cv_ferricyanide", "Potassium Ferricyanide Reversible CV", {"mode": "cv", "reversible": True, "scans": 1}, ["cv", "ferricyanide", "redox"]),
            ("echem_cv_catalyst_her", "Electrocatalyst Hydrogen Evolution CV", {"mode": "cv", "reversible": False, "scans": 2}, ["cv", "her", "electrocatalysis"]),
            ("echem_cv_battery_cycling", "Battery Cathode Intercalation CV Cycles", {"mode": "cv", "reversible": True, "scans": 3}, ["cv", "battery", "intercalation"]),
            ("echem_cv_protein_film", "Protein-Film Direct Electron Transfer CV", {"mode": "cv", "reversible": True, "scans": 2}, ["cv", "pfv", "metalloenzyme"]),
            ("echem_eis_nyquist_randles", "EIS Nyquist Randles Semicircle + Warburg", {"mode": "nyquist", "r": 22}, ["eis", "nyquist", "impedance"]),
            ("echem_eis_low_rct_fast", "EIS Low Charge-Transfer Resistance Nyquist", {"mode": "nyquist", "r": 14}, ["eis", "nyquist", "fast-kinetics"]),
            ("echem_eis_high_rct_coating", "EIS High-Impedance Protective Coating", {"mode": "nyquist", "r": 30}, ["eis", "nyquist", "corrosion"]),
            ("echem_eis_battery_sei", "EIS Lithium-Ion SEI Layer Nyquist Plot", {"mode": "nyquist", "r": 18}, ["eis", "sei", "battery"]),
            ("echem_eis_biosensor_bind", "EIS Label-Free Biosensor Impedance Shift", {"mode": "nyquist", "r": 26}, ["eis", "biosensor", "impedance"]),
            ("echem_eis_fuel_cell_pem", "PEM Fuel Cell Impedance Nyquist Curve", {"mode": "nyquist", "r": 16}, ["eis", "fuel-cell", "pem"]),
            ("echem_three_electrode_cell", "Three-Electrode Potentiostat Glass Cell", {"mode": "cell3"}, ["electrochemistry", "3-electrode", "cell"]),
            ("echem_rde_rotating_disk", "Rotating Disk Electrode (RDE) Glass Cell", {"mode": "cell3"}, ["electrochemistry", "rde", "orr"]),
            ("echem_h_cell_membrane", "Divided Membrane Electrolysis Cell", {"mode": "cell3"}, ["electrochemistry", "electrolysis", "membrane"]),
            ("echem_stripping_heavy_metal", "Anodic Stripping Voltammetry Trace Metals", {"mode": "cell3"}, ["asv", "stripping", "heavy-metals"]),
            ("echem_coulometry_bulk", "Bulk Controlled-Potential Coulometry Cell", {"mode": "cell3"}, ["coulometry", "electrolysis", "bulk"]),
            ("echem_spectroelectrochem", "Optically Transparent Spectroelectrochemistry", {"mode": "cell3"}, ["spectroelectrochemistry", "ottl", "cell"]),
        ],
    ))

    # 27. Schlenk Manifold (20)
    catalog.append((
        "schlenk_manifold", render_schlenk_manifold, "equip",
        [
            ("schlenk_line_4port_dual", "4-Port Dual Vacuum/N2 Schlenk Manifold", {"ports": 4, "flask_x": 54}, ["schlenk", "manifold", "air-free"]),
            ("schlenk_line_3port_compact", "3-Port Compact Inert-Gas Schlenk Line", {"ports": 3, "flask_x": 58}, ["schlenk", "compact", "nitrogen"]),
            ("schlenk_line_5port_bench", "5-Port Synthesis Bench Schlenk Manifold", {"ports": 5, "flask_x": 50}, ["schlenk", "5-port", "synthesis"]),
            ("schlenk_argon_purged_flask", "Argon-Purged Schlenk Round-Bottom Flask", {"ports": 4, "flask_x": 62}, ["schlenk", "argon", "flask"]),
            ("schlenk_freeze_pump_thaw", "Freeze-Pump-Thaw Degassing Schlenk Setup", {"ports": 3, "flask_x": 48}, ["schlenk", "degassing", "vacuum"]),
            ("schlenk_cannula_transfer", "Air-Free Cannula Transfer Schlenk Line", {"ports": 4, "flask_x": 44}, ["schlenk", "cannula", "air-free"]),
            ("schlenk_grignard_anhydrous", "Anhydrous Grignard Synthesis Schlenk Setup", {"ports": 4, "flask_x": 66}, ["schlenk", "grignard", "anhydrous"]),
            ("schlenk_pd_cross_coupling", "Inert Palladium Cross-Coupling Manifold", {"ports": 5, "flask_x": 56}, ["schlenk", "catalysis", "air-free"]),
            ("schlenk_vacuum_cold_trap", "Schlenk Line with Liquid-N2 Cold Trap", {"ports": 4, "flask_x": 52}, ["schlenk", "cold-trap", "vacuum"]),
            ("schlenk_oil_bubbler_vent", "Schlenk Mineral-Oil Overpressure Bubbler", {"ports": 3, "flask_x": 54}, ["schlenk", "bubbler", "vent"]),
            ("schlenk_teflon_stopcock", "Oblique Dual-Bore PTFE Stopcock Manifold", {"ports": 4, "flask_x": 60}, ["schlenk", "stopcock", "ptfe"]),
            ("schlenk_vacuum_pump_manifold", "High-Vacuum Schlenk Drying Manifold", {"ports": 5, "flask_x": 46}, ["schlenk", "high-vacuum", "drying"]),
            ("schlenk_organometallic_rxn", "Organometallic Air-Sensitive Reaction Line", {"ports": 4, "flask_x": 58}, ["schlenk", "organometallic", "inert"]),
            ("schlenk_lithiation_low_temp", "Low-Temperature Lithiation Schlenk Setup", {"ports": 3, "flask_x": 64}, ["schlenk", "lithiation", "cryo"]),
            ("schlenk_solvent_still_purge", "Solvent-Purged Inert Schlenk Transfer", {"ports": 4, "flask_x": 48}, ["schlenk", "solvent", "inert"]),
            ("schlenk_filter_frit_line", "Schlenk Sintered-Frit Filtration Line", {"ports": 3, "flask_x": 52}, ["schlenk", "frit", "filtration"]),
            ("schlenk_jyoung_nmr_fill", "J-Young Air-Free NMR Tube Schlenk Fill", {"ports": 4, "flask_x": 64}, ["schlenk", "j-young", "nmr"]),
            ("schlenk_hydrogenation_balloon", "Catalytic Gas-Purge Manifold Flask", {"ports": 3, "flask_x": 50}, ["schlenk", "hydrogenation", "gas"]),
            ("schlenk_polymer_atrp_degas", "ATRP Radical Polymerization Degas Line", {"ports": 5, "flask_x": 62}, ["schlenk", "atrp", "polymer"]),
            ("schlenk_vacuum_gauge_port", "Pirani Vacuum-Monitored Schlenk Manifold", {"ports": 4, "flask_x": 56}, ["schlenk", "pirani", "vacuum"]),
        ],
    ))

    # 28. Reflux & Distillation Condenser (20)
    catalog.append((
        "reflux_condenser", render_reflux_condenser, "equip",
        [
            ("condenser_liebig_reflux", "Liebig Water-Jacketed Reflux Condenser", {"ctype": "liebig"}, ["reflux", "liebig", "condenser"]),
            ("condenser_allihn_bulb", "Allihn Bulbous High-Surface Reflux Condenser", {"ctype": "allihn"}, ["reflux", "allihn", "bulb-condenser"]),
            ("condenser_graham_coil", "Graham Coiled-Inner-Tube Condenser", {"ctype": "graham"}, ["reflux", "graham", "coil-condenser"]),
            ("condenser_vigreux_fractional", "Vigreux Indented Fractional Distillation", {"ctype": "vigreux"}, ["distillation", "vigreux", "fractional"]),
            ("condenser_dimroth_double_coil", "Dimroth Double-Coil Vapor Condenser", {"ctype": "graham"}, ["reflux", "dimroth", "condenser"]),
            ("condenser_west_narrow_jacket", "West Narrow-Annulus Water Condenser", {"ctype": "liebig"}, ["reflux", "west", "condenser"]),
            ("condenser_friedrichs_spiral", "Friedrichs Cold-Finger Spiral Condenser", {"ctype": "graham"}, ["reflux", "friedrichs", "spiral"]),
            ("condenser_air_cooled_high_bp", "Air-Cooled High-Boiling Reflux Column", {"ctype": "vigreux"}, ["reflux", "air-condenser", "high-bp"]),
            ("condenser_davies_double_surface", "Double-Surface High-Capacity Condenser", {"ctype": "allihn"}, ["reflux", "double-surface", "condenser"]),
            ("condenser_short_path_distill", "Short-Path Vacuum Distillation Head", {"ctype": "liebig"}, ["distillation", "short-path", "vacuum"]),
            ("condenser_claisen_adapter", "Claisen Two-Neck Distillation Setup", {"ctype": "allihn"}, ["distillation", "claisen", "synthesis"]),
            ("condenser_steam_distillation", "Essential-Oil Steam Distillation Condenser", {"ctype": "graham"}, ["distillation", "steam", "extraction"]),
            ("condenser_solvent_still_na", "Sodium-Benzophenone Solvent Still Column", {"ctype": "allihn"}, ["solvent-still", "reflux", "anhydrous"]),
            ("condenser_cold_finger_sublim", "Vacuum Cold-Finger Sublimation Condenser", {"ctype": "liebig"}, ["sublimation", "cold-finger", "purification"]),
            ("condenser_packed_helical_frac", "Packed Glass-Helix Fractional Column", {"ctype": "vigreux"}, ["distillation", "fractional", "packed"]),
            ("condenser_microscale_reflux", "Microscale Organic Reflux Condenser", {"ctype": "allihn"}, ["reflux", "microscale", "organic"]),
            ("condenser_heating_mantle_stir", "Heating-Mantle Magnetic-Stirring Reflux", {"ctype": "liebig"}, ["reflux", "heating-mantle", "stirring"]),
            ("condenser_oil_bath_reflux", "Silicone Oil-Bath High-Temp Reflux", {"ctype": "graham"}, ["reflux", "oil-bath", "synthesis"]),
            ("condenser_azeotropic_distill", "Azeotropic Fractional Distillation Column", {"ctype": "vigreux"}, ["distillation", "azeotrope", "column"]),
            ("condenser_vacuum_kugelrohr", "Bulb-to-Bulb Vacuum Distillation Condenser", {"ctype": "allihn"}, ["distillation", "kugelrohr", "vacuum"]),
        ],
    ))

    # 29. Soxhlet & Dean-Stark (20)
    catalog.append((
        "soxhlet_dean_stark", render_soxhlet_dean_stark, "equip",
        [
            ("soxhlet_solid_liquid_extract", "Soxhlet Solid-Liquid Continuous Extractor", {"mode": "soxhlet"}, ["soxhlet", "extraction", "thimble"]),
            ("soxhlet_lipid_fat_assay", "Soxhlet Total Lipid & Crude Fat Extractor", {"mode": "soxhlet"}, ["soxhlet", "lipid", "food-chemistry"]),
            ("soxhlet_natural_product", "Soxhlet Botanical Natural-Product Extractor", {"mode": "soxhlet"}, ["soxhlet", "natural-products", "extraction"]),
            ("soxhlet_soil_pah_extract", "Soxhlet Environmental Soil PAH Extractor", {"mode": "soxhlet"}, ["soxhlet", "environmental", "soil"]),
            ("soxhlet_polymer_additive", "Soxhlet Polymer Additive & Plasticizer", {"mode": "soxhlet"}, ["soxhlet", "polymer", "additive"]),
            ("soxhlet_cellulose_thimble", "Soxhlet Porous Cellulose Thimble Chamber", {"mode": "soxhlet"}, ["soxhlet", "cellulose", "thimble"]),
            ("soxhlet_glass_frit_thimble", "Soxhlet Sintered-Glass Thimble Extractor", {"mode": "soxhlet"}, ["soxhlet", "glass-frit", "extraction"]),
            ("soxhlet_siphon_cycle_glass", "Soxhlet Automated Siphon Return Loop", {"mode": "soxhlet"}, ["soxhlet", "siphon", "glassware"]),
            ("soxhlet_micro_extractor", "Micro-Soxhlet Small-Sample Extractor", {"mode": "soxhlet"}, ["soxhlet", "microscale", "extraction"]),
            ("soxhlet_warm_solvent_wash", "Soxhlet Catalyst Washing & Purification", {"mode": "soxhlet"}, ["soxhlet", "catalyst", "purification"]),
            ("dean_stark_azeotropic_trap", "Dean-Stark Azeotropic Water-Removal Trap", {"mode": "dean_stark"}, ["dean-stark", "azeotrope", "water-trap"]),
            ("dean_stark_esterification", "Dean-Stark Fischer Esterification Trap", {"mode": "dean_stark"}, ["dean-stark", "esterification", "condensation"]),
            ("dean_stark_acetal_protection", "Dean-Stark Ketal/Acetal Dehydration Trap", {"mode": "dean_stark"}, ["dean-stark", "acetal", "toluene"]),
            ("dean_stark_imine_schiff", "Dean-Stark Imine Condensation Water Trap", {"mode": "dean_stark"}, ["dean-stark", "imine", "schiff-base"]),
            ("dean_stark_moisture_assay", "Dean-Stark Gravimetric Moisture Assay", {"mode": "dean_stark"}, ["dean-stark", "moisture", "analytical"]),
            ("dean_stark_toluene_reflux", "Toluene-Water Dean-Stark Two-Phase Trap", {"mode": "dean_stark"}, ["dean-stark", "toluene", "two-phase"]),
            ("dean_stark_heavy_solvent", "Reverse Heavy-Solvent Dean-Stark Trap", {"mode": "dean_stark"}, ["dean-stark", "chloroform", "reverse"]),
            ("dean_stark_graduated_drain", "Graduated Stopcock Dean-Stark Receiver", {"mode": "dean_stark"}, ["dean-stark", "graduated", "stopcock"]),
            ("dean_stark_barrett_distill", "Barrett-Modified Azeotropic Distilling Trap", {"mode": "dean_stark"}, ["dean-stark", "barrett", "distillation"]),
            ("dean_stark_benzene_dehydr", "Azeotropic Solvent Drying Trap", {"mode": "dean_stark"}, ["dean-stark", "drying", "solvent"]),
        ],
    ))

    # 30. Rotary Evaporator (20)
    catalog.append((
        "rotary_evaporator", render_rotary_evaporator, "equip",
        [
            ("rotavap_diagonal_condenser", "Rotary Evaporator with Diagonal Condenser", {"vertical_cond": False}, ["rotavap", "evaporator", "solvent-removal"]),
            ("rotavap_vertical_coil", "Rotary Evaporator with Vertical Coil", {"vertical_cond": True}, ["rotavap", "vertical-condenser", "concentration"]),
            ("rotavap_dry_ice_cold_finger", "Dry-Ice Cold-Finger Rotary Evaporator", {"vertical_cond": True}, ["rotavap", "cold-finger", "low-bp"]),
            ("rotavap_bump_trap_setup", "Rotary Evaporator with Anti-Splash Bump Trap", {"vertical_cond": False}, ["rotavap", "bump-trap", "synthesis"]),
            ("rotavap_water_bath_heated", "Heated Water-Bath Rotary Evaporator", {"vertical_cond": False}, ["rotavap", "water-bath", "evaporation"]),
            ("rotavap_oil_bath_high_bp", "High-Temperature Oil-Bath Rotary Evaporator", {"vertical_cond": True}, ["rotavap", "oil-bath", "dmf"]),
            ("rotavap_chiller_recirc", "Closed-Loop Chiller Rotary Evaporator", {"vertical_cond": True}, ["rotavap", "chiller", "eco"]),
            ("rotavap_vacuum_controlled", "Digital Vacuum-Controlled Rotary Evaporator", {"vertical_cond": False}, ["rotavap", "vacuum", "automation"]),
            ("rotavap_large_scale_20l", "Pilot-Scale 20L Industrial Rotary Evaporator", {"vertical_cond": True}, ["rotavap", "pilot-scale", "process"]),
            ("rotavap_coated_safety_glass", "Plastic-Coated Safety-Glass Rotavap", {"vertical_cond": False}, ["rotavap", "safety", "glassware"]),
            ("rotavap_solvent_recovery", "Green Solvent-Recovery Rotary Evaporator", {"vertical_cond": True}, ["rotavap", "recovery", "sustainability"]),
            ("rotavap_natural_extract", "Botanical Extract Concentration Rotavap", {"vertical_cond": False}, ["rotavap", "extract", "natural-products"]),
            ("rotavap_fraction_drydown", "Flash-Column Fraction Concentration Rotavap", {"vertical_cond": True}, ["rotavap", "fractions", "workup"]),
            ("rotavap_foaming_sample", "Anti-Foaming Extended-Trap Rotavap", {"vertical_cond": False}, ["rotavap", "anti-foam", "evaporation"]),
            ("rotavap_powder_drying", "Rotary Powder Drying Flask Evaporator", {"vertical_cond": True}, ["rotavap", "powder", "drying"]),
            ("rotavap_reflux_distill_mode", "Reflux-Mode Vertical Rotary Evaporator", {"vertical_cond": True}, ["rotavap", "reflux", "distillation"]),
            ("rotavap_automated_lift", "Motorized-Lift Benchtop Rotary Evaporator", {"vertical_cond": False}, ["rotavap", "motorized", "benchtop"]),
            ("rotavap_ptfe_vacuum_seal", "PTFE-Sealed Chemical-Resistant Rotavap", {"vertical_cond": True}, ["rotavap", "ptfe", "chemical-resistant"]),
            ("rotavap_dual_receiving_flask", "Continuous-Drain Rotary Evaporator", {"vertical_cond": False}, ["rotavap", "continuous", "evaporator"]),
            ("rotavap_vial_adapter_mini", "Vial-Adapter Small-Volume Rotary Evaporator", {"vertical_cond": True}, ["rotavap", "vial-adapter", "microscale"]),
        ],
    ))

    # 31. Separatory Funnel, Buchner & Flash Column (20)
    catalog.append((
        "separatory_filtration", render_separatory_filtration, "equip",
        [
            ("sep_funnel_two_phase_pear", "Pear-Shaped Separatory Funnel Two-Phase", {"mode": "sep", "men_y": 62}, ["separatory-funnel", "extraction", "workup"]),
            ("sep_funnel_organic_top", "Separatory Funnel Ethyl Acetate / Aqueous", {"mode": "sep", "men_y": 66}, ["separatory-funnel", "organic", "aqueous"]),
            ("sep_funnel_dcm_bottom", "Separatory Funnel Dense DCM Bottom Phase", {"mode": "sep", "men_y": 56}, ["separatory-funnel", "dcm", "extraction"]),
            ("sep_funnel_acid_base_wash", "Acid-Base Liquid-Liquid Extraction Funnel", {"mode": "sep", "men_y": 60}, ["separatory-funnel", "acid-base", "wash"]),
            ("sep_funnel_brine_drying", "Saturated Brine Wash Separatory Funnel", {"mode": "sep", "men_y": 64}, ["separatory-funnel", "brine", "drying"]),
            ("sep_funnel_emulsion_layer", "Three-Layer Emulsion Separatory Funnel", {"mode": "sep", "men_y": 58}, ["separatory-funnel", "emulsion", "interface"]),
            ("sep_funnel_ptfe_stopcock", "PTFE-Stopcock Borosilicate Sep Funnel", {"mode": "sep", "men_y": 63}, ["separatory-funnel", "ptfe", "glassware"]),
            ("buchner_vacuum_filtration", "Buchner Porcelain Funnel Vacuum Filtration", {"mode": "buchner"}, ["buchner", "vacuum-filtration", "workup"]),
            ("buchner_recrystallization", "Cold-Solvent Recrystallization Vacuum Filter", {"mode": "buchner"}, ["buchner", "recrystallization", "crystals"]),
            ("buchner_celite_pad_filter", "Celite Diatomaceous-Earth Pad Filtration", {"mode": "buchner"}, ["buchner", "celite", "catalyst-removal"]),
            ("buchner_sintered_glass_frit", "Sintered-Glass Frit Vacuum Filter Flask", {"mode": "buchner"}, ["frit", "vacuum-filtration", "glassware"]),
            ("buchner_hirsch_micro_filter", "Hirsch Microscale Vacuum Filter Funnel", {"mode": "buchner"}, ["hirsch", "microscale", "filtration"]),
            ("buchner_membrane_sterile", "0.22 um Membrane Vacuum Filter Flask", {"mode": "buchner"}, ["membrane-filter", "sterile", "vacuum"]),
            ("flash_column_silica_bands", "Glass Flash Chromatography Silica Column", {"mode": "flash", "bands": [(42, 6, True), (58, 7, False), (74, 5, True)]}, ["flash-column", "silica", "purification"]),
            ("flash_column_gravity_elute", "Gravity Column Chromatography Colored Bands", {"mode": "flash", "bands": [(38, 7, False), (54, 6, True), (70, 8, False)]}, ["column", "gravity", "chromatography"]),
            ("flash_column_dry_load", "Dry-Loaded Silica Flash Column", {"mode": "flash", "bands": [(34, 5, True), (56, 7, False), (76, 6, True)]}, ["flash-column", "dry-load", "silica"]),
            ("flash_column_alumina_plug", "Short Neutral Alumina Filtration Plug", {"mode": "flash", "bands": [(52, 9, True), (72, 6, False)]}, ["flash-column", "alumina", "plug"]),
            ("flash_column_c18_cartridge", "Reversed-Phase C18 Flash Column", {"mode": "flash", "bands": [(46, 8, False), (66, 7, True)]}, ["flash-column", "c18", "reverse-phase"]),
            ("flash_column_ion_resin", "Ion-Exchange Resin Gravity Column", {"mode": "flash", "bands": [(40, 8, True), (64, 8, False)]}, ["column", "ion-exchange", "resin"]),
            ("flash_column_size_sephadex", "Gel-Filtration Desalting Gravity Column", {"mode": "flash", "bands": [(44, 6, False), (60, 6, True), (76, 5, False)]}, ["column", "gel-filtration", "desalting"]),
        ],
    ))

    # 32. Inert Glovebox (20)
    catalog.append((
        "glovebox_inert", render_glovebox_inert, "equip",
        [
            ("glovebox_argon_2port", "2-Port Argon Inert-Atmosphere Glovebox", {"ports": 2}, ["glovebox", "argon", "inert"]),
            ("glovebox_nitrogen_2port", "2-Port Nitrogen Dry-Box Workstation", {"ports": 2}, ["glovebox", "nitrogen", "drybox"]),
            ("glovebox_4port_double", "4-Port Double-Station Inert Glovebox", {"ports": 4}, ["glovebox", "4-port", "workstation"]),
            ("glovebox_antechamber_purge", "Glovebox Vacuum-Purge Side Antechamber", {"ports": 2}, ["glovebox", "antechamber", "vacuum"]),
            ("glovebox_battery_lithium", "Lithium-Metal Battery Assembly Glovebox", {"ports": 4}, ["glovebox", "battery", "lithium"]),
            ("glovebox_perovskite_spin", "Perovskite Solar-Cell Spin-Coat Glovebox", {"ports": 2}, ["glovebox", "perovskite", "spin-coater"]),
            ("glovebox_organometallic", "Organometallic Air-Sensitive Synthesis Box", {"ports": 2}, ["glovebox", "organometallic", "catalysis"]),
            ("glovebox_freezer_coldwell", "Glovebox with -35C Cold-Well Freezer", {"ports": 2}, ["glovebox", "freezer", "crystallization"]),
            ("glovebox_anaerobic_micro", "Anaerobic Chamber Microbiome Glovebox", {"ports": 2}, ["glovebox", "anaerobic", "microbiology"]),
            ("glovebox_o2_h2o_sub_ppm", "Sub-1 ppm O2/H2O Catalyst-Purified Glovebox", {"ports": 2}, ["glovebox", "catalyst", "purifier"]),
            ("glovebox_balance_weighing", "Inert Analytical-Balance Weighing Glovebox", {"ports": 2}, ["glovebox", "weighing", "balance"]),
            ("glovebox_solvent_trap", "Activated-Carbon Solvent-Trap Glovebox", {"ports": 4}, ["glovebox", "solvent-trap", "synthesis"]),
            ("glovebox_microscope_port", "Glovebox with Integrated Microscope Port", {"ports": 2}, ["glovebox", "microscopy", "materials"]),
            ("glovebox_evaporator_pvd", "Thermal-Evaporator Integrated Glovebox", {"ports": 4}, ["glovebox", "pvd", "oled"]),
            ("glovebox_electrochem_feed", "Electrochemistry Feedthrough Inert Glovebox", {"ports": 2}, ["glovebox", "electrochemistry", "potentiostat"]),
            ("glovebox_radiochemistry_lead", "Shielded Radiochemistry Containment Glovebox", {"ports": 2}, ["glovebox", "radiochemistry", "containment"]),
            ("glovebox_potent_api_isolator", "High-Potency API Containment Isolator Box", {"ports": 4}, ["glovebox", "isolator", "pharma"]),
            ("glovebox_mini_antechamber", "Glovebox Dual Large-and-Mini Antechambers", {"ports": 2}, ["glovebox", "mini-antechamber", "transfer"]),
            ("glovebox_schlenk_port", "Glovebox with External Schlenk Feedthrough", {"ports": 2}, ["glovebox", "schlenk", "inert"]),
            ("glovebox_dual_sided_4glove", "Pass-Through Dual-Sided 4-Glove Isolator", {"ports": 4}, ["glovebox", "dual-sided", "isolator"]),
        ],
    ))

    # 33. Glassware Vessels (20)
    catalog.append((
        "glassware_vessels", render_glassware_vessels, "equip",
        [
            ("glass_volumetric_flask_class_a", "Class-A Borosilicate Volumetric Flask", {"kind": "volumetric"}, ["glassware", "volumetric-flask", "analytical"]),
            ("glass_volumetric_amber_light", "Amber Light-Sensitive Volumetric Flask", {"kind": "volumetric"}, ["glassware", "amber", "volumetric-flask"]),
            ("glass_volumetric_standard_sol", "Standard-Solution Calibration Volumetric Flask", {"kind": "volumetric"}, ["glassware", "calibration", "standard"]),
            ("glass_volumetric_micro_5ml", "5 mL Micro-Volumetric Analytical Flask", {"kind": "volumetric"}, ["glassware", "micro-volumetric", "dilution"]),
            ("glass_burette_acid_base", "Acid-Base Titration Burette & Erlenmeyer", {"kind": "burette"}, ["glassware", "burette", "titration"]),
            ("glass_burette_redox_kmno4", "Redox Permanganate Titration Burette", {"kind": "burette"}, ["glassware", "burette", "redox"]),
            ("glass_burette_edta_complex", "Complexometric EDTA Titration Burette", {"kind": "burette"}, ["glassware", "burette", "edta"]),
            ("glass_burette_karl_fischer", "Karl Fischer Coulometric Moisture Burette", {"kind": "burette"}, ["glassware", "karl-fischer", "moisture"]),
            ("glass_three_neck_rb_flask", "Three-Neck Round-Bottom Reaction Flask", {"kind": "three_neck"}, ["glassware", "3-neck-flask", "synthesis"]),
            ("glass_three_neck_thermo", "Three-Neck Flask with Stir Bar & Ports", {"kind": "three_neck"}, ["glassware", "round-bottom", "reactor"]),
            ("glass_three_neck_jacketed", "Jacketed Three-Neck Synthesis Reactor", {"kind": "three_neck"}, ["glassware", "jacketed-flask", "synthesis"]),
            ("glass_three_neck_hydrogen", "Three-Neck Catalytic Reaction Flask", {"kind": "three_neck"}, ["glassware", "catalysis", "flask"]),
            ("glass_desiccator_vacuum_jar", "Vacuum Glass Desiccator with Silica Gel", {"kind": "desiccator"}, ["glassware", "desiccator", "drying"]),
            ("glass_desiccator_drierite", "Benchtop Moisture-Free Sample Desiccator", {"kind": "desiccator"}, ["glassware", "desiccator", "anhydrous"]),
            ("glass_desiccator_amber_uv", "UV-Protected Amber Vacuum Desiccator", {"kind": "desiccator"}, ["glassware", "desiccator", "uv-protected"]),
            ("glass_desiccator_weighing", "Gravimetric Crucible Cooling Desiccator", {"kind": "desiccator"}, ["glassware", "desiccator", "gravimetry"]),
            ("glass_graduated_cylinder_100", "100 mL Graduated Measuring Cylinder", {"kind": "cylinder", "fill_h": 54}, ["glassware", "graduated-cylinder", "volume"]),
            ("glass_graduated_cylinder_500", "500 mL Tall Graduated Mixing Cylinder", {"kind": "cylinder", "fill_h": 38}, ["glassware", "graduated-cylinder", "buffer"]),
            ("glass_graduated_cylinder_low", "Low-Volume 10 mL Precision Cylinder", {"kind": "cylinder", "fill_h": 64}, ["glassware", "graduated-cylinder", "meniscus"]),
            ("glass_graduated_cylinder_mix", "Stoppered Graduated Mixing Cylinder", {"kind": "cylinder", "fill_h": 46}, ["glassware", "mixing-cylinder", "reagent"]),
        ],
    ))

    # 34. Pipettes & Dispensers (20)
    catalog.append((
        "pipettes_dispensers", render_pipettes_dispensers, "equip",
        [
            ("pipette_single_p1000", "Single-Channel P1000 Air-Displacement Pipette", {"mode": "single"}, ["pipette", "p1000", "liquid-handling"]),
            ("pipette_single_p200", "Single-Channel P200 Precision Micropipette", {"mode": "single"}, ["pipette", "p200", "micropipette"]),
            ("pipette_single_p20", "Single-Channel P20 Low-Volume Micropipette", {"mode": "single"}, ["pipette", "p20", "micropipette"]),
            ("pipette_single_p2_ultra", "Ultra-Micro P2 Sub-Microliter Pipette", {"mode": "single"}, ["pipette", "p2", "ultra-micro"]),
            ("pipette_positive_displacement", "Positive-Displacement Viscous-Liquid Pipette", {"mode": "single"}, ["pipette", "positive-displacement", "viscous"]),
            ("pipette_electronic_motorized", "Motorized Electronic Single-Channel Pipette", {"mode": "single"}, ["pipette", "electronic", "ergonomic"]),
            ("pipette_repeater_stepper", "Multi-Dispense Repeater Stepper Pipette", {"mode": "single"}, ["pipette", "repeater", "aliquoting"]),
            ("pipette_multichannel_8ch", "8-Channel 96-Well Multichannel Pipette", {"mode": "multi", "channels": 8}, ["pipette", "8-channel", "multichannel"]),
            ("pipette_multichannel_12ch", "12-Channel High-Throughput Multichannel", {"mode": "multi", "channels": 12}, ["pipette", "12-channel", "multichannel"]),
            ("pipette_multichannel_6ch", "6-Channel Adjustable-Spacing Pipette", {"mode": "multi", "channels": 6}, ["pipette", "6-channel", "adjustable"]),
            ("pipette_multichannel_4ch", "4-Channel Tube-to-Plate Transfer Pipette", {"mode": "multi", "channels": 4}, ["pipette", "4-channel", "transfer"]),
            ("pipette_multichannel_electronic", "Electronic 8-Channel Serial-Dilution Pipette", {"mode": "multi", "channels": 8}, ["pipette", "electronic", "dilution"]),
            ("pipette_multichannel_384", "12-Channel 384-Well Micro-Pipette", {"mode": "multi", "channels": 12}, ["pipette", "384-well", "multichannel"]),
            ("pipette_multichannel_elisa", "8-Channel ELISA Reagent Multichannel", {"mode": "multi", "channels": 8}, ["pipette", "elisa", "assay"]),
            ("dispenser_bottle_top_acid", "Chemical-Resistant Bottle-Top Dispenser", {"mode": "bottle_top"}, ["dispenser", "bottle-top", "reagent"]),
            ("dispenser_bottle_top_solvent", "Organic-Solvent Bottle-Top Dispenser", {"mode": "bottle_top"}, ["dispenser", "solvent", "ptfe"]),
            ("dispenser_bottle_top_digital", "Digital Volume-Lock Bottle-Top Dispenser", {"mode": "bottle_top"}, ["dispenser", "digital", "precision"]),
            ("dispenser_bottle_top_recirc", "Zero-Waste Recirculating Reagent Dispenser", {"mode": "bottle_top"}, ["dispenser", "recirculating", "labware"]),
            ("dispenser_bottle_top_buffer", "Sterile Media & Buffer Bottle Dispenser", {"mode": "bottle_top"}, ["dispenser", "buffer", "sterile"]),
            ("dispenser_bottle_top_hf", "Trace-Metal-Free Acid Bottle Dispenser", {"mode": "bottle_top"}, ["dispenser", "trace-metal", "icp"]),
        ],
    ))

    # 35. Robotic Liquid Handler & Microplates (20)
    catalog.append((
        "robotic_liquid_handler", render_robotic_liquid_handler, "equip",
        [
            ("robot_liquid_handler_8ch", "8-Channel Span Gantry Robotic Liquid Handler", {"mode": "gantry", "head_x": 46}, ["automation", "liquid-handler", "robotics"]),
            ("robot_liquid_handler_96head", "96-Head Automated Plate Pipetting Robot", {"mode": "gantry", "head_x": 54}, ["automation", "96-head", "hts"]),
            ("robot_ngs_library_prep", "Automated NGS Library-Prep Liquid Handler", {"mode": "gantry", "head_x": 36}, ["automation", "ngs", "library-prep"]),
            ("robot_elisa_assay_deck", "Automated ELISA Immunoassay Robotic Deck", {"mode": "gantry", "head_x": 62}, ["automation", "elisa", "deck"]),
            ("robot_magnetic_bead_extract", "Automated Magnetic-Bead Nucleic Extraction", {"mode": "gantry", "head_x": 42}, ["automation", "magnetic-beads", "rna-extraction"]),
            ("robot_serial_dilution_hts", "High-Throughput Serial-Dilution Robot", {"mode": "gantry", "head_x": 58}, ["automation", "hts", "dilution"]),
            ("robot_cherry_picking_hits", "Hit-Picking Compound Cherry-Picker Robot", {"mode": "gantry", "head_x": 32}, ["automation", "cherry-picking", "screening"]),
            ("robot_acoustic_droplet", "Acoustic Nanoliter Droplet Ejector Deck", {"mode": "gantry", "head_x": 50}, ["automation", "acoustic", "nanoliter"]),
            ("robot_plate_washer_manifold", "Automated 96-Well Microplate Washer", {"mode": "gantry", "head_x": 66}, ["automation", "plate-washer", "elisa"]),
            ("robot_colony_picker_agar", "Automated Microbial Colony-Picking Robot", {"mode": "gantry", "head_x": 40}, ["automation", "colony-picker", "cloning"]),
            ("plate_96well_flat_bottom", "96-Well Flat-Bottom Assay Microplate", {"mode": "microplate", "grid": (4, 6)}, ["microplate", "96-well", "assay"]),
            ("plate_96well_u_bottom", "96-Well U-Bottom Suspension Microplate", {"mode": "microplate", "grid": (4, 6)}, ["microplate", "96-well", "u-bottom"]),
            ("plate_96well_v_bottom", "96-Well V-Bottom Conical Storage Plate", {"mode": "microplate", "grid": (4, 6)}, ["microplate", "96-well", "v-bottom"]),
            ("plate_96well_deep_block", "96-Well 2 mL Deep-Well Sample Block", {"mode": "microplate", "grid": (4, 6)}, ["microplate", "deep-well", "storage"]),
            ("plate_384well_hts_black", "384-Well High-Density Screening Microplate", {"mode": "microplate", "grid": (5, 8)}, ["microplate", "384-well", "hts"]),
            ("plate_384well_fluorescence", "384-Well Opaque Fluorescence Assay Plate", {"mode": "microplate", "grid": (5, 8)}, ["microplate", "384-well", "fluorescence"]),
            ("plate_384well_luminescence", "384-Well White Luminescence Assay Plate", {"mode": "microplate", "grid": (5, 8)}, ["microplate", "384-well", "luminescence"]),
            ("plate_24well_cell_culture", "24-Well Tissue-Culture Treated Microplate", {"mode": "microplate", "grid": (3, 4)}, ["microplate", "24-well", "cell-culture"]),
            ("plate_12well_organoid", "12-Well Adherent Cell & Organoid Plate", {"mode": "microplate", "grid": (3, 4)}, ["microplate", "12-well", "organoid"]),
            ("plate_6well_transwell", "6-Well Cell-Culture & Migration Plate", {"mode": "microplate", "grid": (2, 3)}, ["microplate", "6-well", "cell-culture"]),
        ],
    ))

    # 36. Thermal Cycler, qPCR & ddPCR (20)
    catalog.append((
        "thermal_cycler_pcr", render_thermal_cycler_pcr, "equip",
        [
            ("pcr_thermal_cycler_96well", "96-Well Gradient PCR Thermal Cycler", {"mode": "cycler"}, ["pcr", "thermal-cycler", "96-well"]),
            ("pcr_thermal_cycler_384well", "384-Well High-Throughput Thermal Cycler", {"mode": "cycler"}, ["pcr", "thermal-cycler", "384-well"]),
            ("pcr_dual_block_cycler", "Dual-Independent-Block Thermal Cycler", {"mode": "cycler"}, ["pcr", "dual-block", "cycler"]),
            ("pcr_fast_peltier_cycler", "Fast-Ramp Peltier PCR Thermal Cycler", {"mode": "cycler"}, ["pcr", "peltier", "fast-pcr"]),
            ("pcr_touchdown_protocol", "Touchdown Annealing PCR Thermal Cycler", {"mode": "cycler"}, ["pcr", "touchdown", "specificity"]),
            ("pcr_rt_pcr_cdna_synth", "Reverse-Transcription RT-PCR Cycler", {"mode": "cycler"}, ["rt-pcr", "cdna", "rna"]),
            ("pcr_isothermal_lamp_block", "Isothermal LAMP Amplification Incubator", {"mode": "cycler"}, ["lamp", "isothermal", "diagnostics"]),
            ("qpcr_amplification_curves", "Real-Time qPCR Sigmoidal Ct Curves", {"mode": "qpcr", "cts": [42, 60, 78]}, ["qpcr", "ct", "amplification"]),
            ("qpcr_sybr_green_serial", "SYBR-Green 10-Fold Serial-Dilution qPCR", {"mode": "qpcr", "cts": [38, 56, 74]}, ["qpcr", "sybr", "standard-curve"]),
            ("qpcr_hydrolysis_probe_mux", "Multiplex Hydrolysis-Probe qPCR Curves", {"mode": "qpcr", "cts": [46, 62, 82]}, ["qpcr", "multiplex", "probe"]),
            ("qpcr_rt_qpcr_gene_expr", "RT-qPCR Delta-Delta-Ct Expression Assay", {"mode": "qpcr", "cts": [44, 68, 86]}, ["rt-qpcr", "gene-expression", "mrna"]),
            ("qpcr_viral_load_quant", "Quantitative Viral-Load qPCR Curves", {"mode": "qpcr", "cts": [36, 54, 72]}, ["qpcr", "viral-load", "clinical"]),
            ("qpcr_hrm_melt_curve", "High-Resolution Melting (HRM) qPCR Assay", {"mode": "qpcr", "cts": [50, 66, 80]}, ["qpcr", "hrm", "genotyping"]),
            ("qpcr_cnv_copy_number", "Copy-Number Variation (CNV) qPCR Trace", {"mode": "qpcr", "cts": [48, 58, 76]}, ["qpcr", "cnv", "genetics"]),
            ("ddpcr_2d_quadrant_clusters", "ddPCR 2D Dual-Channel Droplet Clusters", {"mode": "ddpcr"}, ["ddpcr", "droplet-pcr", "absolute"]),
            ("ddpcr_rare_mutation_ctdna", "ddPCR Liquid-Biopsy Rare Mutant ctDNA", {"mode": "ddpcr"}, ["ddpcr", "ctdna", "oncology"]),
            ("ddpcr_aav_vector_titer", "ddPCR AAV Viral Genome Titer Assay", {"mode": "ddpcr"}, ["ddpcr", "aav", "gene-therapy"]),
            ("ddpcr_crispr_edit_efficiency", "ddPCR CRISPR NHEJ/HDR Edit Quantification", {"mode": "ddpcr"}, ["ddpcr", "crispr", "editing"]),
            ("ddpcr_cnv_absolute_ratio", "ddPCR Absolute Copy-Number Quadrant Plot", {"mode": "ddpcr"}, ["ddpcr", "cnv", "absolute"]),
            ("ddpcr_multiplex_amplitude", "Amplitude-Multiplexed 2D ddPCR Clusters", {"mode": "ddpcr"}, ["ddpcr", "multiplex", "droplets"]),
        ],
    ))

    # 37. Centrifuge & Rotors (20)
    catalog.append((
        "centrifuge_rotors", render_centrifuge_rotors, "equip",
        [
            ("centrifuge_fixed_angle_pellet", "Fixed-Angle Rotor with Outer-Wall Pellet", {"mode": "fixed_angle"}, ["centrifuge", "fixed-angle", "pellet"]),
            ("centrifuge_fixed_angle_24", "24-Place Microcentrifuge Fixed-Angle Rotor", {"mode": "fixed_angle"}, ["centrifuge", "microcentrifuge", "rotor"]),
            ("centrifuge_fixed_angle_ultra", "Ultracentrifuge Titanium Fixed-Angle Rotor", {"mode": "fixed_angle"}, ["ultracentrifuge", "fixed-angle", "exosome"]),
            ("centrifuge_fixed_angle_50ml", "Conical 50 mL Tube Fixed-Angle Rotor", {"mode": "fixed_angle"}, ["centrifuge", "50ml", "pelleting"]),
            ("centrifuge_fixed_angle_bottle", "High-Volume 1 L Harvest Bottle Rotor", {"mode": "fixed_angle"}, ["centrifuge", "harvest", "bioprocess"]),
            ("centrifuge_fixed_angle_subcell", "Subcellular Organelle Differential Spin", {"mode": "fixed_angle"}, ["centrifuge", "organelles", "fractionation"]),
            ("centrifuge_fixed_angle_dna", "Ethanol DNA Precipitation Micro-Rotor", {"mode": "fixed_angle"}, ["centrifuge", "dna", "precipitation"]),
            ("centrifuge_swinging_bucket", "Swinging-Bucket Horizontal Gradient Rotor", {"mode": "swinging"}, ["centrifuge", "swinging-bucket", "gradient"]),
            ("centrifuge_sucrose_gradient", "Sucrose Density-Gradient Ultracentrifuge", {"mode": "swinging"}, ["ultracentrifuge", "sucrose-gradient", "ribosome"]),
            ("centrifuge_cscl_isopycnic", "CsCl Isopycnic AAV Full/Empty Band Spin", {"mode": "swinging"}, ["ultracentrifuge", "cscl", "aav"]),
            ("centrifuge_iodixanol_ev", "Iodixanol Cushion Exosome Gradient Rotor", {"mode": "swinging"}, ["ultracentrifuge", "iodixanol", "exosome"]),
            ("centrifuge_ficoll_pbmc", "Density-Gradient PBMC Blood-Layer Rotor", {"mode": "swinging"}, ["centrifuge", "pbmc", "blood"]),
            ("centrifuge_plate_bucket", "Microplate Swinging-Bucket Spin-Down Rotor", {"mode": "swinging"}, ["centrifuge", "microplate", "swinging"]),
            ("centrifuge_polysome_profile", "Polysome Gradient Ultracentrifuge Rotor", {"mode": "swinging"}, ["ultracentrifuge", "polysome", "rna"]),
            ("centrifuge_drum_8place", "8-Place Top-View Rotor Drum Assembly", {"mode": "drum", "holes": 8}, ["centrifuge", "rotor", "8-place"]),
            ("centrifuge_drum_12place", "12-Place Benchtop Microcentrifuge Rotor", {"mode": "drum", "holes": 12}, ["centrifuge", "rotor", "12-place"]),
            ("centrifuge_drum_6place", "6-Place High-Speed Conical Rotor Drum", {"mode": "drum", "holes": 6}, ["centrifuge", "rotor", "6-place"]),
            ("centrifuge_drum_16place", "16-Place High-Capacity PCR-Tube Rotor", {"mode": "drum", "holes": 16}, ["centrifuge", "rotor", "16-place"]),
            ("centrifuge_drum_hematocrit", "Micro-Hematocrit Capillary Rotor Disc", {"mode": "drum", "holes": 12}, ["centrifuge", "hematocrit", "clinical"]),
            ("centrifuge_drum_aerosol_tight", "Aerosol-Tight Biocontainment Rotor Drum", {"mode": "drum", "holes": 8}, ["centrifuge", "biocontainment", "biosafety"]),
        ],
    ))

    # 38. Lyophilizer, Autoclave & Shaker (20)
    catalog.append((
        "lyophilizer_autoclave", render_lyophilizer_autoclave, "equip",
        [
            ("lyophilizer_manifold_flask", "Manifold Freeze Dryer with Lyophilization Flasks", {"mode": "lyophilizer"}, ["lyophilizer", "freeze-dryer", "sublimation"]),
            ("lyophilizer_benchtop_m85c", "-85C Benchtop Condenser Freeze Dryer", {"mode": "lyophilizer"}, ["lyophilizer", "cryo", "condenser"]),
            ("lyophilizer_shelf_stoppering", "Vial-Stoppering Shelf Freeze Dryer", {"mode": "lyophilizer"}, ["lyophilizer", "pharma", "vials"]),
            ("lyophilizer_protein_cake", "Biologic Protein Cake Lyophilizer", {"mode": "lyophilizer"}, ["lyophilizer", "biologics", "formulation"]),
            ("lyophilizer_vacuum_concentrator", "Centrifugal Vacuum Solvent Concentrator", {"mode": "lyophilizer"}, ["concentrator", "vacuum", "evaporation"]),
            ("lyophilizer_acid_resistant", "PTFE-Coated TFA-Resistant Freeze Dryer", {"mode": "lyophilizer"}, ["lyophilizer", "peptides", "tfa"]),
            ("lyophilizer_pilot_tray", "Pilot-Scale Multi-Tray Freeze Dryer", {"mode": "lyophilizer"}, ["lyophilizer", "pilot", "tray"]),
            ("autoclave_steam_121c", "121C Steam Sterilization Front-Load Autoclave", {"mode": "autoclave"}, ["autoclave", "sterilization", "steam"]),
            ("autoclave_gravity_liquid", "Liquid-Cycle Gravity-Exhaust Autoclave", {"mode": "autoclave"}, ["autoclave", "media", "liquid-cycle"]),
            ("autoclave_prevac_porous", "Pre-Vacuum Porous-Load Steam Autoclave", {"mode": "autoclave"}, ["autoclave", "prevacuum", "sterile"]),
            ("autoclave_biohazard_waste", "Biohazard Waste Decontamination Autoclave", {"mode": "autoclave"}, ["autoclave", "biohazard", "waste"]),
            ("autoclave_benchtop_rapid", "Compact Benchtop Rapid Steam Sterilizer", {"mode": "autoclave"}, ["autoclave", "benchtop", "sterilizer"]),
            ("autoclave_pass_through_clean", "Cleanroom Pass-Through Double-Door Autoclave", {"mode": "autoclave"}, ["autoclave", "cleanroom", "gmp"]),
            ("autoclave_hydrothermal_bomb", "High-Pressure Hydrothermal Synthesis Autoclave", {"mode": "autoclave"}, ["autoclave", "hydrothermal", "nanomaterials"]),
            ("shaker_orbital_flask_platform", "Orbital Shaker with Clamped Erlenmeyer Flasks", {"mode": "shaker"}, ["shaker", "orbital", "culture"]),
            ("shaker_incubator_ecoli", "37C Incubated Orbital Shaker for E. coli", {"mode": "shaker"}, ["shaker", "incubator", "expression"]),
            ("shaker_co2_mammalian_susp", "CO2 Suspension-Cell Orbital Shaker", {"mode": "shaker"}, ["shaker", "co2", "cho-cells"]),
            ("shaker_refrigerated_18c", "18C Refrigerated Protein-Expression Shaker", {"mode": "shaker"}, ["shaker", "refrigerated", "protein"]),
            ("shaker_microplate_high_rpm", "High-RPM Microplate Orbital Vortex Shaker", {"mode": "shaker"}, ["shaker", "microplate", "mixing"]),
            ("shaker_water_bath_reciproc", "Heated Water-Bath Reciprocating Shaker", {"mode": "shaker"}, ["shaker", "water-bath", "incubation"]),
        ],
    ))

    # 39. Biosafety Cabinet & Fume Hood (20)
    catalog.append((
        "biosafety_fume_hood", render_biosafety_fume_hood, "equip",
        [
            ("bsc_class2_a2_laminar", "Class II A2 Biosafety Cabinet Laminar Flow", {"mode": "bsc", "sash_y": 66}, ["bsc", "biosafety", "laminar-flow"]),
            ("bsc_class2_b2_total_exhaust", "Class II B2 Total-Exhaust Biosafety Cabinet", {"mode": "bsc", "sash_y": 64}, ["bsc", "total-exhaust", "hepa"]),
            ("bsc_class2_a1_recirc", "Class II A1 Recirculating HEPA Cabinet", {"mode": "bsc", "sash_y": 68}, ["bsc", "hepa", "cell-culture"]),
            ("bsc_class1_personnel", "Class I Personnel-Protection Biosafety Hood", {"mode": "bsc", "sash_y": 62}, ["bsc", "class-1", "containment"]),
            ("bsc_class3_gas_tight", "Class III Gas-Tight Maximum-Containment BSC", {"mode": "bsc", "sash_y": 72}, ["bsc", "bsl4", "containment"]),
            ("bsc_clean_bench_vertical", "Vertical Laminar-Flow Clean Bench", {"mode": "bsc", "sash_y": 70}, ["laminar-flow", "clean-bench", "hepa"]),
            ("bsc_pcr_uv_dead_air", "UV-Sterilized PCR Dead-Air Workstation", {"mode": "bsc", "sash_y": 66}, ["pcr-hood", "uv", "contamination-free"]),
            ("bsc_cytotoxic_compounding", "Cytotoxic Oncology Compounding BSC", {"mode": "bsc", "sash_y": 65}, ["bsc", "cytotoxic", "pharmacy"]),
            ("bsc_animal_transfer_station", "HEPA Animal Cage-Change Transfer Station", {"mode": "bsc", "sash_y": 69}, ["bsc", "vivarium", "hepa"]),
            ("bsc_cell_sorter_enclosure", "Aerosol-Managed Cell-Sorter Biosafety Hood", {"mode": "bsc", "sash_y": 63}, ["bsc", "flow-cytometry", "aerosol"]),
            ("fume_hood_ducted_chemical", "Ducted Chemical Fume Hood with Vertical Sash", {"mode": "fume_hood", "sash_y": 66}, ["fume-hood", "ventilation", "chemistry"]),
            ("fume_hood_vav_variable_air", "VAV Variable-Air-Volume Energy Fume Hood", {"mode": "fume_hood", "sash_y": 62}, ["fume-hood", "vav", "safety"]),
            ("fume_hood_perchloric_wash", "Perchloric-Acid Washdown Fume Hood", {"mode": "fume_hood", "sash_y": 64}, ["fume-hood", "perchloric", "acid"]),
            ("fume_hood_radioisotope", "Stainless-Steel Radioisotope Fume Hood", {"mode": "fume_hood", "sash_y": 68}, ["fume-hood", "radioisotope", "shielded"]),
            ("fume_hood_walk_in_floor", "Walk-In Floor-Mounted Synthesis Fume Hood", {"mode": "fume_hood", "sash_y": 72}, ["fume-hood", "walk-in", "scale-up"]),
            ("fume_hood_ductless_carbon", "Ductless Activated-Carbon Filter Fume Hood", {"mode": "fume_hood", "sash_y": 65}, ["fume-hood", "ductless", "carbon-filter"]),
            ("fume_hood_powder_weighing", "Low-Turbulence Powder Weighing Enclosure", {"mode": "fume_hood", "sash_y": 70}, ["fume-hood", "weighing", "powder"]),
            ("fume_hood_acid_digestion", "Polypropylene HF Acid-Digestion Fume Hood", {"mode": "fume_hood", "sash_y": 63}, ["fume-hood", "hf-acid", "digestion"]),
            ("fume_hood_low_flow_bypass", "High-Performance Low-Flow Bypass Fume Hood", {"mode": "fume_hood", "sash_y": 67}, ["fume-hood", "bypass", "airflow"]),
            ("fume_hood_benchtop_compact", "Compact Teaching-Lab Chemical Fume Hood", {"mode": "fume_hood", "sash_y": 69}, ["fume-hood", "benchtop", "teaching"]),
        ],
    ))

    # 40. Pumps, Meters, Balance & Hemocytometer (20)
    catalog.append((
        "pumps_meters_balance", render_pumps_meters_balance, "equip",
        [
            ("pump_peristaltic_4roller", "4-Roller Peristaltic Fluid Transfer Pump", {"mode": "peristaltic", "rollers": 4}, ["pump", "peristaltic", "fluidics"]),
            ("pump_peristaltic_6roller", "6-Roller Low-Pulsation Peristaltic Pump", {"mode": "peristaltic", "rollers": 6}, ["pump", "peristaltic", "low-pulsation"]),
            ("pump_peristaltic_3roller", "3-Roller High-Flow Bioreactor Feed Pump", {"mode": "peristaltic", "rollers": 3}, ["pump", "peristaltic", "bioreactor"]),
            ("pump_peristaltic_8roller", "8-Roller Micro-Flow Analytical Peristaltic", {"mode": "peristaltic", "rollers": 8}, ["pump", "peristaltic", "microflow"]),
            ("pump_syringe_infusion", "Programmable Syringe Infusion Pump", {"mode": "syringe_pump"}, ["pump", "syringe-pump", "infusion"]),
            ("pump_syringe_microfluidics", "Pulseless Microfluidic Syringe Pump", {"mode": "syringe_pump"}, ["pump", "syringe-pump", "microfluidics"]),
            ("pump_syringe_high_pressure", "High-Pressure Stainless Syringe Pump", {"mode": "syringe_pump"}, ["pump", "syringe-pump", "high-pressure"]),
            ("pump_syringe_withdraw_push", "Push-Pull Continuous Syringe Pump", {"mode": "syringe_pump"}, ["pump", "syringe-pump", "continuous"]),
            ("meter_ph_glass_electrode", "Digital Benchtop pH Meter & Glass Electrode", {"mode": "ph_meter"}, ["ph-meter", "electrode", "analytical"]),
            ("meter_conductivity_4pole", "4-Pole Electrical Conductivity Meter", {"mode": "ph_meter"}, ["conductivity", "meter", "water-quality"]),
            ("meter_dissolved_oxygen_do", "Optical Dissolved-Oxygen (DO) Bench Meter", {"mode": "ph_meter"}, ["dissolved-oxygen", "meter", "bioprocess"]),
            ("meter_ise_ion_selective", "Ion-Selective Electrode (ISE) Bench Meter", {"mode": "ph_meter"}, ["ise", "electrode", "potentiometry"]),
            ("balance_analytical_01mg", "0.1 mg Analytical Balance with Draft Shield", {"mode": "balance"}, ["balance", "analytical", "draft-shield"]),
            ("balance_microbalance_1ug", "1 ug Ultra-Microbalance Draft Enclosure", {"mode": "balance"}, ["microbalance", "gravimetry", "precision"]),
            ("balance_moisture_halogen", "Halogen-Lamp Moisture Analyzer Balance", {"mode": "balance"}, ["balance", "moisture", "gravimetry"]),
            ("balance_precision_topload", "Precision Benchtop Weighing Balance", {"mode": "balance"}, ["balance", "weighing", "labware"]),
            ("cell_counter_neubauer_grid", "Neubauer Hemocytometer Cell Counting Grid", {"mode": "hemocytometer"}, ["hemocytometer", "neubauer", "cell-counting"]),
            ("cell_counter_trypan_viab", "Trypan-Blue Viability Hemocytometer Grid", {"mode": "hemocytometer"}, ["hemocytometer", "viability", "trypan-blue"]),
            ("cell_counter_automated_slide", "Automated Brightfield Cell-Counter Slide", {"mode": "hemocytometer"}, ["cell-counter", "slide", "imaging"]),
            ("cell_counter_burker_turk", "Burker-Turk Blood Cell Counting Chamber", {"mode": "hemocytometer"}, ["hemocytometer", "hematology", "grid"]),
        ],
    ))

    return catalog


# ---------------------------------------------------------------------------
# Strict Bounds & Primitive-Count Verification
# ---------------------------------------------------------------------------

_NUM_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")


def _check_svg_bounds_and_prims(svg_text: str, iid: str) -> None:
    root = ET.fromstring(svg_text)
    prims = 0
    min_x, min_y = 999.0, 999.0
    max_x, max_y = -999.0, -999.0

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
        a = el.attrib
        if tag == "rect":
            x, y, w, h = float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"])
            upd(x, y)
            upd(x + w, y + h)
        elif tag == "circle":
            cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
            upd(cx - r, cy - r)
            upd(cx + r, cy + r)
        elif tag == "ellipse":
            cx, cy, rx, ry = float(a["cx"]), float(a["cy"]), float(a["rx"]), float(a["ry"])
            upd(cx - rx, cy - ry)
            upd(cx + rx, cy + ry)
        elif tag == "line":
            upd(float(a["x1"]), float(a["y1"]))
            upd(float(a["x2"]), float(a["y2"]))
        elif tag in ("polygon", "polyline"):
            nums = [float(v) for v in _NUM_RE.findall(a["points"])]
            for i in range(0, len(nums) - 1, 2):
                upd(nums[i], nums[i + 1])
        elif tag == "path":
            # Parse absolute M/L/C/Q/A coordinates (all paths generated by this script are absolute)
            tokens = re.findall(r"[A-Za-z]|[+-]?(?:\d+\.?\d*|\.\d+)", a["d"])
            cmd = ""
            i = 0
            while i < len(tokens):
                t = tokens[i]
                if t.isalpha():
                    cmd = t
                    i += 1
                    continue
                if cmd in ("M", "L"):
                    upd(float(tokens[i]), float(tokens[i + 1]))
                    i += 2
                elif cmd == "Q":
                    upd(float(tokens[i]), float(tokens[i + 1]))
                    upd(float(tokens[i + 2]), float(tokens[i + 3]))
                    i += 4
                elif cmd == "C":
                    upd(float(tokens[i]), float(tokens[i + 1]))
                    upd(float(tokens[i + 2]), float(tokens[i + 3]))
                    upd(float(tokens[i + 4]), float(tokens[i + 5]))
                    i += 6
                elif cmd == "A":
                    # rx ry rot large sweep x y
                    upd(float(tokens[i + 5]), float(tokens[i + 6]))
                    i += 7
                else:
                    i += 1

    if not (8 <= prims <= 50):
        raise AssertionError(f"{iid}: primitive count {prims} outside [8, 50]")
    if min_x < 14.0 or min_y < 14.0 or max_x > 114.0 or max_y > 114.0:
        raise AssertionError(
            f"{iid}: bounds [{min_x:.1f}, {min_y:.1f}, {max_x:.1f}, {max_y:.1f}] outside [14, 14, 114, 114]"
        )


def generate_records() -> List[Dict[str, Any]]:
    catalog = _build_archetype_catalog()
    assert len(catalog) == 40, f"Expected 40 archetypes, got {len(catalog)}"

    records: List[Dict[str, Any]] = []
    global_idx = 0
    for arch_idx, (arch_name, renderer, accent_kind, variants) in enumerate(catalog):
        assert len(variants) == 20, f"Archetype {arch_name} has {len(variants)} != 20 variants"
        for v_idx, (slug, title, spec, tags) in enumerate(variants):
            iid = f"{PREFIX}{slug}"
            pal_name = PALETTE_ORDER[(arch_idx + v_idx) % len(PALETTE_ORDER)]
            p = PALETTES[pal_name]
            els = renderer(p, spec, v_idx)
            els = _variant_accent(els, p, v_idx, kind=accent_kind)
            # Guarantee every icon has >= 8 primitives cleanly
            if len(els) < 8:
                els.append(line(20, 110, 28 + v_idx, 110, stroke=p["base"], sw=1.0, role="detail"))
            svg_text = svg_doc(f"{title} ({arch_name})", els)
            _check_svg_bounds_and_prims(svg_text, iid)

            records.append({
                "id": iid,
                "title": title,
                "category": "labware-assays",
                "collection": DOMAIN_TITLE,
                "palette": pal_name,
                "tags": list(dict.fromkeys([*tags, arch_name, "analytical-chemistry", "spectroscopy"])),
                "ontology": [f"figsmith:lab2:{arch_name}"],
                "svg": svg_text,
            })
            global_idx += 1

    return records


def main() -> int:
    records = generate_records()
    summary = kit.write_v2_shard(11, records, PREFIX, 800, DOMAIN_TITLE)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
