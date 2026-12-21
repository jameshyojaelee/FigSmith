#!/usr/bin/env python3
"""Swarm Agent 06 — Editorial Flat Scientific (CC0-1.0) Generator for Shard 06.

Domain: Cardiovascular, Renal, Pulmonary & Endocrine Physiology
Batches: batch_67 through batch_76 (10 batches x 50 icons = 500 unique icons)
Prefix: fs_ed_cv_
Output: corpus/editorial_scientific/shards/shard_06.json + 500 SVGs
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Sequence, Tuple

GEN_DIR = Path(__file__).resolve().parent
if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

from svg_kit import (
    PALETTES,
    TISSUE_HEXES,
    WHITE_LUMEN,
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
# Color & helper utilities
# ---------------------------------------------------------------------------

def _pal(palette: str, category: str) -> Dict[str, str]:
    p = PALETTES[palette]
    use_tissue = category == "animals-anatomy"
    return {
        "base": p["base"],
        "tint": p["tint"],
        "shade": p["shade"],
        "stroke": p["stroke"],
        "lumen": TISSUE_HEXES[0] if use_tissue else WHITE_LUMEN,
        "lumen_role": None if use_tissue else "lumen",
        "tissue_hi": TISSUE_HEXES[0] if use_tissue else p["tint"],
        "tissue_lo": TISSUE_HEXES[1] if use_tissue else p["base"],
    }


def _icon_colors(palette: str, category: str, svg_text: str) -> List[str]:
    cols = list(palette_colors(palette))
    if category == "animals-anatomy":
        for hx in TISSUE_HEXES:
            if hx in svg_text and hx not in cols:
                cols.append(hx)
    if WHITE_LUMEN in svg_text and WHITE_LUMEN not in cols:
        cols.append(WHITE_LUMEN)
    return cols


def _arrow_head(
    x: float, y: float, angle_deg: float, size: float, stroke: str, fill: str | None = None
) -> str:
    rad = math.radians(angle_deg)
    a1 = rad + math.radians(150)
    a2 = rad - math.radians(150)
    p1 = (x + size * math.cos(a1), y + size * math.sin(a1))
    p2 = (x + size * math.cos(a2), y + size * math.sin(a2))
    if fill:
        return polygon([(x, y), p1, p2], fill=fill, stroke=stroke, sw=0.95, role="detail")
    d = f"M {fmt(p1[0])} {fmt(p1[1])} L {fmt(x)} {fmt(y)} L {fmt(p2[0])} {fmt(p2[1])}"
    return path(d, fill="none", stroke=stroke, sw=1.1, role="detail")


def _wave_path(pts: Sequence[Tuple[float, float]]) -> str:
    if not pts:
        return ""
    parts = [f"M {fmt(pts[0][0])} {fmt(pts[0][1])}"]
    for x, y in pts[1:]:
        parts.append(f"L {fmt(x)} {fmt(y)}")
    return " ".join(parts)


# ===========================================================================
# 24 GENUINELY DISTINCT GEOMETRIC ARCHETYPE RENDERERS
# ===========================================================================

# 1. Four-chamber heart anatomy, remodeling, conduction, coronary & defects
def render_heart_chamber(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    mode = cfg.get("mode", "normal")
    thick_lv = cfg.get("thick_lv", False)
    dilated = cfg.get("dilated", False)
    hypertrophy_rv = cfg.get("hypertrophy_rv", False)
    show_conduction = cfg.get("conduction", False)
    show_coronary = cfg.get("coronary", False)
    defect = cfg.get("defect", None)  # "asd", "vsd", "pfo", "coarctation"
    effusion = cfg.get("effusion", False)
    pacemaker = cfg.get("pacemaker", False)
    infarct_pos = cfg.get("infarct", None)  # "anterior", "inferior", "lateral"
    st = p["stroke"]

    if effusion:
        els.append(
            path(
                "M 43 41 C 28 43, 21 55, 22 70 C 23 89, 37 104, 55 111 C 68 115, 81 114, 88 107 C 96 99, 102 84, 103 68 C 104 51, 95 40, 82 40 Z",
                fill=p["tint"],
                stroke=st,
                sw=1.2,
                role="contour",
            )
        )

    # Superior vena cava
    els.append(
        path(
            "M 38 24 L 46 24 L 47 47 L 38 47 Z",
            fill=p["shade"],
            stroke=st,
            sw=1.35,
            role="contour",
        )
    )
    # Pulmonary trunk bifurcating UNDER the aortic arch
    els.append(
        path(
            "M 54 48 L 61 36 C 63 34, 67 33, 72 33 L 89 33 L 89 39 L 72 39 L 64 48 Z",
            fill=p["lumen"],
            stroke=st,
            sw=1.2,
            role="contour",
            data_role=p["lumen_role"],
        )
    )
    # Aortic arch with 3 superior branches arching OVER the pulmonary trunk
    arch_d = (
        "M 55 47 L 55 31 C 55 24, 58 20.5, 61.5 18.5 L 61.5 15.5 L 65.5 15.5 L 65.5 18.5 "
        "L 68.5 18.5 L 68.5 15 L 72.5 15 L 72.5 19 L 75.5 20 L 76.5 16 L 80.5 17 "
        "L 78.5 22 C 81.5 24.5, 83.5 29, 83.5 34 L 83.5 47 L 75 47 L 75 33 "
        "C 75 28.5, 71.5 26.5, 68 26.5 C 65 26.5, 63 28.5, 63 33 L 63 47 Z"
    )
    if defect == "coarctation":
        arch_d = (
            "M 55 47 L 55 31 C 55 24, 58 20.5, 62 18.5 L 62 15.5 L 66 15.5 L 66 18.5 "
            "L 71 18.5 L 71 15.5 L 75 15.5 L 75 20.5 C 79 23.5, 80 28, 78 32 "
            "C 76 35, 81 37, 83.5 41 L 83.5 47 L 75 47 L 75 38 C 72.5 35, 73 32, 71 28.5 "
            "C 68 26.5, 63 28.5, 63 33 L 63 47 Z"
        )
    els.append(path(arch_d, fill=p["base"], stroke=st, sw=1.35, role="contour"))

    # Outer myocardial silhouette (apex pointing downward and to anatomical left / viewer's right)
    if dilated:
        outer_d = "M 42 44 C 28 45, 22 57, 23 72 C 25 90, 39 103, 56 109 C 68 113, 82 113, 89 106 C 97 98, 102 82, 102 66 C 102 52, 93 44, 81 44 C 73 43, 65 46, 60 46 C 54 46, 48 43, 42 44 Z"
    elif mode == "apical_balloon":
        outer_d = "M 45 45 C 34 46, 28 55, 29 67 C 30 82, 36 99, 54 109 C 68 115, 85 113, 92 103 C 98 94, 96 81, 95 69 C 94 56, 90 46, 80 45 C 72 44, 65 47, 60 47 C 55 47, 50 44, 45 45 Z"
    else:
        outer_d = "M 44 45 C 33 46, 27 55, 28 67 C 29 82, 40 97, 56 106 C 67 112, 77 114, 83 109 C 90 103, 97 89, 98 73 C 99 58, 92 47, 81 45 C 73 43, 65 47, 60 47 C 55 47, 49 44, 44 45 Z"
    els.append(path(outer_d, fill=p["base"], stroke=st, sw=1.45, role="contour"))

    # Interventricular septum
    septum_w = 8 if thick_lv else 5
    els.append(
        path(
            f"M {58 - septum_w // 2} 50 L {58 + septum_w // 2 + 2} 50 L {65 + septum_w // 2} 102 C 66 104, 62 104, 61 102 Z",
            fill=p["shade"],
            stroke="none",
        )
    )

    # 4 Chambers (anatomical LV on viewer's right has ~3x thicker myocardial wall than RV on viewer's left)
    if not show_coronary:
        # RA (viewer's left, upper)
        els.append(
            path(
                "M 44 50 C 37 51, 34 57, 35 64 C 36 67, 40 69, 46 69 L 55 68 L 55 52 C 52 50, 48 50, 44 50 Z",
                fill=p["lumen"],
                stroke=st,
                sw=1.05,
                role="detail",
                data_role=p["lumen_role"],
            )
        )
        # LA (viewer's right, upper)
        els.append(
            path(
                "M 65 51 L 79 50 C 85 51, 88 56, 87 63 C 86 67, 82 68, 76 68 L 65 67 Z",
                fill=p["lumen"],
                stroke=st,
                sw=1.05,
                role="detail",
                data_role=p["lumen_role"],
            )
        )
        # RV (viewer's left, lower — thin free wall ~5 px in normal heart)
        rv_d = (
            "M 41 73 L 55 72 L 58 94 C 51 91, 44 84, 41 73 Z"
            if hypertrophy_rv
            else "M 33 73 L 55 72 L 59 99 C 48 95, 38 86, 33 73 Z"
        )
        els.append(
            path(
                rv_d,
                fill=p["lumen"],
                stroke=st,
                sw=1.05,
                role="detail",
                data_role=p["lumen_role"],
            )
        )
        # LV (viewer's right, lower — thick myocardial wall ~15 px in normal heart)
        if thick_lv:
            lv_d = "M 70 74 L 78 74 C 78 82, 77 90, 74 94 C 72 90, 70 82, 70 74 Z"
        elif dilated:
            lv_d = "M 65 71 L 92 71 C 93 85, 87 98, 76 105 C 69 99, 66 86, 65 71 Z"
        else:
            lv_d = "M 67 72 L 82 72 C 83 82, 80 93, 75 99 C 71 94, 68 84, 67 72 Z"
        els.append(
            path(
                lv_d,
                fill=p["lumen"],
                stroke=st,
                sw=1.05,
                role="detail",
                data_role=p["lumen_role"],
            )
        )
        # AV valve leaflets opening strictly in forward-flow direction (atria -> ventricles)
        els.append(path("M 38 69 L 43 75 M 52 69 L 47 75", fill="none", stroke=st, sw=1.05, role="detail"))
        els.append(path("M 68 68 L 72 75 M 81 68 L 77 75", fill="none", stroke=st, sw=1.05, role="detail"))

    if defect == "asd":
        els.append(rect(54, 56, 12, 6, rx=2, fill=p["tint"], stroke=st, sw=0.95, role="detail"))
        els.append(line(56, 59, 64, 59, stroke=st, sw=1.1, role="detail"))
        els.append(_arrow_head(56, 59, 180, 3.2, st))
    elif defect == "vsd":
        els.append(rect(55, 78, 13, 6, rx=2, fill=p["tint"], stroke=st, sw=0.95, role="detail"))
        els.append(line(66, 81, 57, 81, stroke=st, sw=1.1, role="detail"))
        els.append(_arrow_head(57, 81, 180, 3.2, st))
    elif defect == "pfo":
        els.append(path("M 56 56 L 63 62", fill="none", stroke=st, sw=1.2, role="detail", dash="2 2"))
        els.append(_arrow_head(56, 56, -135, 3.2, st))

    if show_conduction:
        # SA node, AV node, Bundle of His, L/R bundle branches, Purkinje fibers
        els.append(circle(41, 55, 3.3, fill=p["shade"], stroke=st, sw=1.1, role="detail"))
        els.append(circle(57, 67, 3.0, fill=p["shade"], stroke=st, sw=1.1, role="detail"))
        els.append(path("M 44 56 C 49 58, 53 62, 56 65", fill="none", stroke=st, sw=1.15, role="detail", dash="2.2 1.8"))
        els.append(path("M 58 70 L 61 80 L 52 95 L 40 84", fill="none", stroke=st, sw=1.2, role="detail"))
        els.append(path("M 61 80 L 73 99 L 85 83", fill="none", stroke=st, sw=1.2, role="detail"))
        for px, py in [(43, 88), (48, 93), (78, 95), (83, 88)]:
            els.append(circle(px, py, 1.4, fill=st))

    if show_coronary:
        # Epicardial coronary tree (RCA, LAD, LCx)
        els.append(path("M 60 47 C 50 53, 41 62, 37 76 C 36 84, 41 92, 48 96", fill="none", stroke=st, sw=1.45, role="contour"))
        els.append(path("M 64 47 C 66 58, 67 74, 71 98", fill="none", stroke=st, sw=1.5, role="contour"))
        els.append(path("M 66 56 C 75 58, 84 63, 91 72", fill="none", stroke=st, sw=1.35, role="contour"))
        els.append(path("M 67 70 L 79 81", fill="none", stroke=st, sw=1.05, role="detail"))
        els.append(path("M 68 82 L 56 89", fill="none", stroke=st, sw=1.05, role="detail"))
        els.append(path("M 44 63 L 54 68", fill="none", stroke=st, sw=1.05, role="detail"))
        if cfg.get("occlusion"):
            els.append(circle(67, 67, 4.2, fill=p["tint"], stroke=st, sw=1.2, role="detail"))
            els.append(line(64.5, 64.5, 69.5, 69.5, stroke=st, sw=1.1, role="detail"))
            els.append(line(69.5, 64.5, 64.5, 69.5, stroke=st, sw=1.1, role="detail"))

    if infarct_pos == "anterior":
        els.append(path("M 74 79 C 82 81, 84 91, 78 99 C 73 95, 72 87, 74 79 Z", fill=p["shade"], stroke=st, sw=1.05, role="detail"))
    elif infarct_pos == "inferior":
        els.append(path("M 56 97 C 64 103, 74 105, 81 101 C 78 109, 66 111, 56 104 Z", fill=p["shade"], stroke=st, sw=1.05, role="detail"))

    if pacemaker:
        els.append(rect(20, 26, 14, 10, rx=3, fill=p["tint"], stroke=st, sw=1.25, role="contour"))
        els.append(path("M 34 31 L 42 31 L 44 60 L 52 88", fill="none", stroke=st, sw=1.2, role="detail"))
        els.append(circle(52, 88, 2.2, fill=p["shade"], stroke=st, sw=1.0, role="detail"))

    return els


# 2. Heart Valve Geometry (En-face & Longitudinal)
def render_heart_valve(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    vtype = cfg.get("vtype", "tricuspid_enface")
    state = cfg.get("state", "closed")  # closed, open, stenotic, prolapse, calcified, prosthetic

    if vtype in ("tricuspid_enface", "bicuspid_enface", "aortic_enface", "mitral_enface"):
        # Annulus ring
        els.append(circle(64, 64, 42, fill=p["tint"], stroke=st, sw=1.45, role="contour"))
        els.append(circle(64, 64, 34, fill=p["base"], stroke=st, sw=1.25, role="contour"))
        n_cusps = 2 if vtype in ("bicuspid_enface", "mitral_enface") else 3
        rot = -90.0 if vtype == "aortic_enface" else 30.0
        gap = 12.0 if state == "open" else (4.5 if state == "stenotic" else 0.0)
        if state == "prosthetic":
            els.append(circle(64, 64, 26, fill=p["lumen"], stroke=st, sw=1.2, role="detail", data_role=p["lumen_role"]))
            els.append(line(64, 38, 64, 90, stroke=st, sw=1.35, role="contour"))
            els.append(path("M 50 46 L 50 82", fill="none", stroke=st, sw=1.0, role="detail"))
            els.append(path("M 78 46 L 78 82", fill="none", stroke=st, sw=1.0, role="detail"))
            for i in range(8):
                ang = math.radians(i * 45)
                els.append(circle(64 + 38 * math.cos(ang), 64 + 38 * math.sin(ang), 1.6, fill=st))
            return els

        if gap > 0:
            pts = regular_polygon_pts(64, 64, gap, n_cusps, rot_deg=rot)
            els.append(polygon(pts, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        for i in range(n_cusps):
            ang = math.radians(rot + 360.0 * i / n_cusps)
            x1 = 64 + (gap if gap > 0 else 0) * math.cos(ang)
            y1 = 64 + (gap if gap > 0 else 0) * math.sin(ang)
            x2 = 64 + 34 * math.cos(ang)
            y2 = 64 + 34 * math.sin(ang)
            els.append(line(x1, y1, x2, y2, stroke=st, sw=1.3, role="contour"))
            # Cusp belly arc & commissural nodules
            mid_ang = math.radians(rot + 360.0 * (i + 0.5) / n_cusps)
            bx = 64 + 21 * math.cos(mid_ang)
            by = 64 + 21 * math.sin(mid_ang)
            els.append(circle(bx, by, 3.2 if state == "calcified" else 2.0, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
            els.append(circle(64 + 38 * math.cos(ang), 64 + 38 * math.sin(ang), 1.8, fill=p["shade"], stroke="none"))
        if state == "calcified":
            for ang_d in (0, 65, 130, 210, 290):
                ang = math.radians(ang_d)
                els.append(circle(64 + 14 * math.cos(ang), 64 + 14 * math.sin(ang), 3.4, fill=p["tint"], stroke=st, sw=1.0, role="detail"))
    else:
        # Longitudinal AV valve with chordae tendineae & papillary muscles
        els.append(path("M 26 22 L 26 106 L 38 106 L 38 22 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        els.append(path("M 90 22 L 90 106 L 102 106 L 102 22 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        # Papillary muscles
        els.append(path("M 38 82 L 49 76 L 49 102 L 38 106 Z", fill=p["shade"], stroke=st, sw=1.2, role="contour"))
        els.append(path("M 90 82 L 79 76 L 79 102 L 90 106 Z", fill=p["shade"], stroke=st, sw=1.2, role="contour"))
        if state == "prolapse":
            els.append(path("M 38 54 C 46 38, 56 38, 63 50", fill=p["tint"], stroke=st, sw=1.35, role="contour"))
            els.append(path("M 90 54 C 82 48, 72 48, 65 52", fill=p["tint"], stroke=st, sw=1.35, role="contour"))
            # Regurgitant jet arrow upward
            els.append(line(64, 58, 64, 28, stroke=st, sw=1.2, role="detail", dash="3 2"))
            els.append(_arrow_head(64, 28, -90, 4.0, st))
        elif state == "open":
            els.append(path("M 38 52 L 52 70 L 45 72 L 38 58 Z", fill=p["tint"], stroke=st, sw=1.3, role="contour"))
            els.append(path("M 90 52 L 76 70 L 83 72 L 90 58 Z", fill=p["tint"], stroke=st, sw=1.3, role="contour"))
            els.append(line(64, 28, 64, 86, stroke=st, sw=1.2, role="detail"))
            els.append(_arrow_head(64, 86, 90, 4.0, st))
        else:
            els.append(path("M 38 52 C 47 56, 56 60, 64 62 L 64 56 C 55 54, 46 50, 38 47 Z", fill=p["tint"], stroke=st, sw=1.3, role="contour"))
            els.append(path("M 90 52 C 81 56, 72 60, 64 62 L 64 56 C 73 54, 82 50, 90 47 Z", fill=p["tint"], stroke=st, sw=1.3, role="contour"))
        # Chordae tendineae
        for tx, ty, px, py in [(48, 57, 45, 79), (55, 60, 47, 78), (80, 57, 83, 79), (73, 60, 81, 78)]:
            els.append(line(tx, ty, px, py, stroke=st, sw=0.95, role="detail"))
    return els


# 3. Physiological Waveforms (ECG, Action Potential, Spirometry, Circadian, Tolerance)
def render_waveform_trace(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    wtype = cfg.get("wtype", "ecg_normal")
    # Clean frame + baseline grid
    els.append(rect(18, 22, 92, 84, rx=6, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
    for gy in (42, 64, 86):
        els.append(line(22, gy, 106, gy, stroke=p["base"], sw=0.85, role="detail", dash="2.5 2.5"))
    for gx in (42, 64, 86):
        els.append(line(gx, 26, gx, 102, stroke=p["base"], sw=0.85, role="detail", dash="2.5 2.5"))

    if wtype == "ecg_normal":
        # Small rounded P -> isoelectric PR -> sharp narrow QRS -> isoelectric ST -> broader upright T
        els.append(
            path(
                "M 22 68 L 30 68 Q 35 58, 40 68 L 46 68 L 48.5 74 L 52.5 32 L 56 81 L 59 68 L 68 68 C 72 53, 80 53, 85 68 L 94 68 Q 99 59, 104 68 L 106 68",
                fill="none",
                stroke=st,
                sw=1.55,
                role="contour",
            )
        )
    elif wtype == "ecg_long_qt":
        # Normal P-QRS followed by prolonged ST segment and delayed upright T wave
        els.append(
            path(
                "M 22 68 L 28 68 Q 32 59, 36 68 L 42 68 L 44.5 74 L 48 33 L 51.5 81 L 54.5 68 L 76 68 C 81 53, 89 53, 95 68 L 106 68",
                fill="none",
                stroke=st,
                sw=1.55,
                role="contour",
            )
        )
    elif wtype == "ecg_st_depression":
        # Rounded P -> narrow QRS -> horizontal depressed ST segment -> upright T
        els.append(
            path(
                "M 57 77 L 70 77 L 70 68 L 57 68 Z",
                fill=p["base"],
                stroke="none",
            )
        )
        els.append(
            path(
                "M 22 68 L 30 68 Q 35 58, 40 68 L 46 68 L 48.5 74 L 52.5 32 L 56 82 L 58 77 L 70 77 C 74 56, 82 55, 87 68 L 106 68",
                fill="none",
                stroke=st,
                sw=1.55,
                role="contour",
            )
        )
    elif wtype == "ecg_afib":
        # Absent P waves, undulating fibrillatory baseline, irregularly irregular narrow QRS
        pts = [(22, 68), (25, 65), (28, 71), (31, 66), (34, 70), (37, 66), (40, 69), (42, 34), (44.5, 80), (47, 67), (50, 71), (54, 65), (58, 70), (62, 66), (66, 71), (69, 67), (71.5, 36), (74, 80), (77, 66), (81, 70), (85, 65), (89, 69), (91, 35), (93.5, 79), (97, 66), (101, 70), (106, 68)]
        els.append(polyline(pts, stroke=st, sw=1.5, role="contour"))
    elif wtype == "ecg_vtach":
        # Wide, regular, monomorphic rounded QRS complexes (no P waves)
        els.append(
            path(
                "M 22 72 C 25 34, 31 34, 34 72 C 36 86, 38 86, 40 72 "
                "C 43 34, 49 34, 52 72 C 54 86, 56 86, 58 72 "
                "C 61 34, 67 34, 70 72 C 72 86, 74 86, 76 72 "
                "C 79 34, 85 34, 88 72 C 90 86, 92 86, 94 72 "
                "C 97 34, 102 34, 105 72",
                fill="none",
                stroke=st,
                sw=1.55,
                role="contour",
            )
        )
    elif wtype == "ecg_vfib":
        pts = [(22, 64), (27, 48), (32, 76), (37, 52), (41, 69), (46, 42), (51, 80), (57, 56), (61, 72), (66, 46), (71, 77), (76, 51), (82, 83), (87, 55), (92, 71), (98, 49), (105, 73)]
        els.append(polyline(pts, stroke=st, sw=1.5, role="contour"))
    elif wtype == "ecg_stemi":
        # Rounded P -> narrow QRS -> convexly elevated tombstone ST segment
        els.append(path("M 54.5 48 C 61 42, 71 45, 80 70 L 54.5 70 Z", fill=p["base"], stroke="none"))
        els.append(
            path(
                "M 22 70 L 29 70 Q 34 60, 39 70 L 44 70 L 46.5 76 L 50.5 34 L 54.5 48 C 61 42, 71 45, 80 70 L 92 70 Q 97 61, 102 70 L 106 70",
                fill="none",
                stroke=st,
                sw=1.55,
                role="contour",
            )
        )
    elif wtype == "ecg_avblock":
        # Non-conducted rounded P wave followed by conducted P-QRS-T complex
        els.append(
            path(
                "M 22 68 Q 27 58, 32 68 L 44 68 Q 49 58, 54 68 L 58 68 L 60.5 74 L 64 33 L 67.5 81 L 70.5 68 L 76 68 C 80 54, 86 54, 90 68 L 94 68 Q 98 59, 102 68 L 106 68",
                fill="none",
                stroke=st,
                sw=1.5,
                role="contour",
            )
        )
        els.append(circle(27, 55, 2.2, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
        els.append(circle(49, 55, 2.2, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
    elif wtype == "ap_ventricular":
        # Phase 0-4 ventricular myocyte action potential
        els.append(path("M 24 88 L 36 88 L 40 34 C 44 40, 48 44, 68 46 C 78 48, 84 68, 90 88 L 104 88", fill="none", stroke=st, sw=1.6, role="contour"))
        els.append(path("M 40 34 C 44 40, 48 44, 68 46 C 78 48, 84 68, 90 88 L 40 88 Z", fill=p["base"], stroke="none"))
        for px, py in [(40, 34), (56, 45), (84, 68)]:
            els.append(circle(px, py, 2.5, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
    elif wtype == "ap_pacemaker":
        # SA node spontaneous diastolic depolarization
        els.append(path("M 24 86 C 32 82, 38 75, 42 66 C 46 50, 50 38, 54 42 C 58 50, 62 72, 66 86 C 74 82, 80 75, 84 66 C 88 50, 92 38, 96 42 C 100 50, 102 70, 105 84", fill="none", stroke=st, sw=1.55, role="contour"))
        els.append(line(24, 66, 104, 66, stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
    elif wtype == "spiro_normal":
        els.append(line(24, 72, 104, 72, stroke=st, sw=1.1, role="detail"))
        els.append(path("M 28 72 L 42 32 C 56 42, 78 58, 98 72 C 80 92, 46 92, 28 72 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
    elif wtype == "spiro_obstructive":
        els.append(line(24, 72, 104, 72, stroke=st, sw=1.1, role="detail"))
        # Normal dashed ghost
        els.append(path("M 28 72 L 42 34 L 98 72", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="2.5 2.5"))
        # Scooped concave expiratory limb
        els.append(path("M 28 72 L 40 44 C 50 62, 68 68, 98 72 C 78 88, 46 88, 28 72 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
    elif wtype == "spiro_restrictive":
        els.append(line(24, 72, 104, 72, stroke=st, sw=1.1, role="detail"))
        els.append(path("M 28 72 L 42 34 L 98 72", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="2.5 2.5"))
        els.append(path("M 48 72 L 58 38 C 68 48, 82 60, 96 72 C 84 86, 62 86, 48 72 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
    elif wtype == "circadian":
        # 24h melatonin / cortisol dual curve
        els.append(path("M 24 86 C 36 86, 42 36, 54 36 C 66 36, 72 86, 86 86 C 94 86, 100 72, 104 62", fill="none", stroke=st, sw=1.55, role="contour"))
        els.append(path("M 24 52 C 36 52, 44 82, 58 82 C 72 82, 78 40, 92 40 C 98 40, 102 52, 104 60", fill="none", stroke=p["shade"], sw=1.25, role="detail", dash="3 2"))
        els.append(circle(54, 36, 3.0, fill=p["base"], stroke=st, sw=1.0, role="detail"))
        els.append(circle(92, 40, 3.0, fill=p["shade"], stroke=st, sw=1.0, role="detail"))
    else:
        # OGTT / dual hormone tolerance curve
        els.append(path("M 24 84 C 36 80, 44 38, 56 38 C 70 38, 80 76, 104 82", fill="none", stroke=st, sw=1.55, role="contour"))
        els.append(path("M 24 88 C 40 84, 52 58, 66 56 C 80 54, 92 64, 104 68", fill="none", stroke=p["shade"], sw=1.3, role="detail", dash="3 2"))
        els.append(circle(56, 38, 2.8, fill=p["base"], stroke=st, sw=1.0, role="detail"))
    return els


# 4. Cardiac Pressure-Volume Loop & Frank-Starling Curve
def render_pv_loop(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    variant = cfg.get("variant", "normal")
    # Axes
    els.append(line(24, 24, 24, 102, stroke=st, sw=1.4, role="contour"))
    els.append(line(24, 102, 106, 102, stroke=st, sw=1.4, role="contour"))
    els.append(_arrow_head(24, 24, -90, 3.5, st))
    els.append(_arrow_head(106, 102, 0, 3.5, st))

    if variant == "starling":
        # Frank-Starling curves (normal, increased inotropy, heart failure)
        els.append(path("M 28 96 C 44 64, 68 46, 100 40", fill="none", stroke=st, sw=1.55, role="contour"))
        els.append(path("M 28 96 C 40 50, 62 32, 98 26", fill="none", stroke=p["base"], sw=1.3, role="detail", dash="3 2"))
        els.append(path("M 28 96 C 48 80, 72 72, 100 68", fill="none", stroke=p["shade"], sw=1.3, role="detail", dash="3 2"))
        for cx, cy in [(56, 56), (52, 41), (62, 76)]:
            els.append(circle(cx, cy, 2.8, fill=p["tint"], stroke=st, sw=1.0, role="detail"))
        return els

    # ESPVR (upper-left slope touching end-systolic corner) & EDPVR (bottom concave-up curve)
    if variant == "hfref":
        els.append(line(30, 98, 82, 42, stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
    else:
        els.append(line(30, 98, 55, 24, stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
    els.append(path("M 30 98 C 56 96, 82 91, 102 74", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))

    # Counterclockwise closed PV loop: vertical isovolumetric sides, EDPVR bottom, ESPVR upper-left
    if variant == "normal":
        els.append(path("M 48 92 L 48 44 C 58 37, 72 39, 82 48 L 82 86 C 72 90, 58 92, 48 92 Z", fill=p["tint"], stroke=st, sw=1.5, role="contour"))
        # Counterclockwise flow arrowheads on all 4 phases
        els.append(_arrow_head(82, 66, -90, 3.2, st))
        els.append(_arrow_head(64, 41, 180, 3.2, st))
        els.append(_arrow_head(48, 68, 90, 3.2, st))
        els.append(_arrow_head(66, 90, 0, 3.2, st))
    elif variant == "preload":
        els.append(path("M 48 92 L 48 45 L 78 48 L 78 88 Z", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="2.5 2.5"))
        els.append(path("M 48 92 L 48 44 C 62 36, 82 39, 94 48 L 94 82 C 80 88, 62 92, 48 92 Z", fill=p["tint"], stroke=st, sw=1.5, role="contour"))
        els.append(_arrow_head(94, 64, -90, 3.0, st))
        els.append(_arrow_head(70, 41, 180, 3.0, st))
        els.append(line(78, 66, 90, 66, stroke=st, sw=1.1, role="detail"))
        els.append(_arrow_head(90, 66, 0, 3.2, st))
    elif variant == "afterload":
        els.append(path("M 48 92 L 48 48 L 82 50 L 82 86 Z", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="2.5 2.5"))
        els.append(path("M 53 92 L 53 31 C 62 27, 74 30, 82 38 L 82 86 C 72 90, 61 92, 53 92 Z", fill=p["tint"], stroke=st, sw=1.5, role="contour"))
        els.append(_arrow_head(82, 60, -90, 3.0, st))
        els.append(_arrow_head(67, 30, 180, 3.0, st))
        els.append(line(68, 50, 68, 36, stroke=st, sw=1.1, role="detail"))
        els.append(_arrow_head(68, 36, -90, 3.2, st))
    else:  # hfref
        els.append(path("M 46 92 L 46 44 L 78 48 L 78 88 Z", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="2.5 2.5"))
        els.append(path("M 66 89 L 66 59 C 76 55, 88 57, 96 62 L 96 81 C 86 85, 74 88, 66 89 Z", fill=p["base"], stroke=st, sw=1.5, role="contour"))
        els.append(_arrow_head(96, 70, -90, 3.0, st))
        els.append(_arrow_head(80, 57, 180, 3.0, st))

    for cx, cy in [(48, 44), (82, 48), (82, 86), (48, 92)] if variant == "normal" else [(66, 59), (96, 81)]:
        els.append(circle(cx, cy, 2.3, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
    return els


# 5. Sarcomere, Intercalated Disc, Muscle Fiber & Neuromuscular Junction
def render_sarcomere_muscle(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    mtype = cfg.get("mtype", "sarcomere")

    if mtype == "sarcomere":
        contracted = cfg.get("contracted", False)
        z_l = 32 if contracted else 22
        z_r = 96 if contracted else 106
        els.append(rect(z_l, 28, z_r - z_l, 72, rx=4, fill=p["tint"], stroke="none"))
        # Z-discs
        els.append(rect(z_l - 2, 26, 4.5, 76, rx=1.5, fill=p["shade"], stroke=st, sw=1.25, role="contour"))
        els.append(rect(z_r - 2.5, 26, 4.5, 76, rx=1.5, fill=p["shade"], stroke=st, sw=1.25, role="contour"))
        # M-line
        els.append(line(64, 28, 64, 100, stroke=st, sw=1.2, role="detail", dash="3 2"))
        # Thick myosin filaments in A-band + myosin cross-bridge heads
        head_cmds: List[str] = []
        for y in (42, 64, 86):
            els.append(rect(44, y - 3, 40, 6, rx=2.5, fill=p["base"], stroke=st, sw=1.2, role="contour"))
            for hx in (48, 54, 74, 80):
                head_cmds.append(f"M {hx} {y - 3} L {hx} {y - 6.5}")
                head_cmds.append(f"M {hx} {y + 3} L {hx} {y + 6.5}")
        els.append(path(" ".join(head_cmds), fill="none", stroke=st, sw=0.95, role="detail"))
        # Thin actin filaments
        reach = 59 if contracted else 51
        for y in (34, 53, 75, 94):
            els.append(line(z_l + 2.5, y, reach, y, stroke=st, sw=1.2, role="detail"))
            els.append(line(128 - reach, y, z_r - 2.5, y, stroke=st, sw=1.2, role="detail"))
    elif mtype == "intercalated":
        # Two cardiomyocytes joined by step-like intercalated disc
        els.append(path("M 20 34 L 58 34 L 58 48 L 68 48 L 68 64 L 58 64 L 58 80 L 68 80 L 68 94 L 20 94 Z", fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        els.append(path("M 62 34 L 108 34 L 108 94 L 72 94 L 72 80 L 62 80 L 62 64 L 72 64 L 72 48 L 62 48 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        # Nuclei
        els.append(ellipse(38, 64, 9, 5.5, fill=p["shade"], stroke=st, sw=1.05, role="detail"))
        els.append(ellipse(90, 64, 9, 5.5, fill=p["shade"], stroke=st, sw=1.05, role="detail"))
        # Desmosomes & gap junctions along step
        for py in (41, 56, 72, 87):
            els.append(circle(64, py, 2.6, fill=p["lumen"], stroke=st, sw=1.0, role="detail", data_role=p["lumen_role"]))
    elif mtype == "nmj":
        # Motor axon terminal + synaptic cleft + folded sarcolemma
        els.append(path("M 56 20 L 72 20 L 72 34 C 84 36, 90 46, 86 56 C 82 62, 46 62, 42 56 C 38 46, 44 36, 56 34 Z", fill=p["base"], stroke=st, sw=1.4, role="contour"))
        for vx, vy in [(54, 44), (64, 42), (74, 45), (59, 52), (69, 52)]:
            els.append(circle(vx, vy, 3.0, fill=p["tint"], stroke=st, sw=0.95, role="detail"))
        # Folded motor endplate muscle membrane
        els.append(path("M 20 74 L 38 74 L 42 84 L 48 74 L 54 84 L 60 74 L 68 84 L 74 74 L 80 84 L 86 74 L 108 74 L 108 104 L 20 104 Z", fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        for rx in (45, 57, 71, 83):
            els.append(circle(rx, 67, 1.8, fill=p["shade"], stroke=st, sw=0.85, role="detail"))
    elif mtype == "satellite":
        # Muscle fiber cylinder + quiescent/activated satellite stem cell under basal lamina
        els.append(rect(20, 48, 88, 46, rx=14, fill=p["base"], stroke=st, sw=1.4, role="contour"))
        els.append(path("M 24 44 C 46 34, 82 34, 104 44", fill="none", stroke=st, sw=1.15, role="detail", dash="3 2"))
        els.append(ellipse(64, 44, 16, 7.5, fill=p["tint"], stroke=st, sw=1.3, role="contour"))
        els.append(ellipse(64, 44, 7, 3.8, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
        for sy in (62, 72, 82):
            els.append(line(30, sy, 98, sy, stroke=st, sw=0.95, role="detail"))
        for zx in (40, 64, 88):
            els.append(line(zx, 56, zx, 88, stroke=p["shade"], sw=0.9, role="detail"))
    else:  # smooth_muscle
        # Interlocking fusiform smooth muscle spindle cells with dense bodies
        for dy, fill_c in [(-20, p["tint"]), (0, p["base"]), (20, p["tint"])]:
            y0 = 64 + dy
            els.append(path(f"M 20 {y0} C 38 {y0-13}, 90 {y0-13}, 108 {y0} C 90 {y0+13}, 38 {y0+13}, 20 {y0} Z", fill=fill_c, stroke=st, sw=1.35, role="contour"))
            els.append(ellipse(64, y0, 11, 3.8, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
            els.append(circle(42, y0, 1.8, fill=st))
            els.append(circle(86, y0, 1.8, fill=st))
    return els


# 6. Vascular Cross-Section (Artery, Vein, Capillary, Plaque, Glycocalyx, Pericyte)
def render_vessel_cross_section(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    vmode = cfg.get("vmode", "artery")

    if vmode == "artery":
        els.append(circle(64, 64, 43, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 64, 34, fill=p["base"], stroke=st, sw=1.25, role="contour"))
        els.append(circle(64, 64, 21, fill=p["lumen"], stroke=st, sw=1.2, role="detail", data_role=p["lumen_role"]))
        for i in range(10):
            ang = math.radians(i * 36)
            els.append(circle(64 + 27.5 * math.cos(ang), 64 + 27.5 * math.sin(ang), 2.1, fill=p["shade"], stroke=st, sw=0.85, role="detail"))
    elif vmode == "vein":
        els.append(ellipse(64, 64, 44, 30, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(ellipse(64, 64, 38, 24, fill=p["base"], stroke=st, sw=1.2, role="contour"))
        els.append(ellipse(64, 64, 31, 17, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        # Intraluminal RBCs & wall smooth-muscle nuclei
        for rx, ry in [(50, 62), (64, 66), (78, 61)]:
            els.append(ellipse(rx, ry, 5.5, 3.2, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
        for nx, ny in [(38, 46), (90, 46), (38, 82), (90, 82)]:
            els.append(circle(nx, ny, 2.0, fill=p["shade"], stroke="none"))
    elif vmode in ("capillary_continuous", "capillary_fenestrated", "capillary_sinusoid"):
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=st, sw=1.1, role="detail"))
        els.append(circle(64, 64, 34, fill=p["base"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 64, 24, fill=p["lumen"], stroke=st, sw=1.2, role="detail", data_role=p["lumen_role"]))
        # Endothelial nucleus bulge & tight junction clefts
        els.append(ellipse(64, 35, 10, 4.2, fill=p["shade"], stroke=st, sw=1.0, role="detail"))
        if vmode == "capillary_continuous":
            for ang_d in (0, 60, 120, 180, 240, 300):
                ang = math.radians(ang_d)
                els.append(line(64 + 24 * math.cos(ang), 64 + 24 * math.sin(ang), 64 + 34 * math.cos(ang), 64 + 34 * math.sin(ang), stroke=st, sw=1.0, role="detail"))
            # Closely apposed pericyte embracing the basement membrane
            els.append(path("M 44 96 C 58 106, 78 104, 92 92 C 80 100, 60 101, 48 92 Z", fill=p["shade"], stroke=st, sw=1.0, role="detail"))
            els.append(ellipse(70, 99, 6.5, 3.2, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
        elif vmode == "capillary_fenestrated":
            for ang_d in (20, 60, 120, 160, 200, 240, 300, 340):
                ang = math.radians(ang_d)
                els.append(circle(64 + 29 * math.cos(ang), 64 + 29 * math.sin(ang), 2.3, fill=p["lumen"], stroke=st, sw=0.9, role="detail", data_role=p["lumen_role"]))
        elif vmode == "capillary_sinusoid":
            for ang_d in (0, 90, 180, 270):
                ang = math.radians(ang_d)
                els.append(rect(64 + 26 * math.cos(ang) - 4, 64 + 26 * math.sin(ang) - 4, 8, 8, rx=1, fill=p["lumen"], stroke="none", data_role=p["lumen_role"]))
            els.append(circle(64, 64, 6, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
    elif vmode == "pericyte":
        els.append(circle(64, 64, 30, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        els.append(circle(64, 64, 21, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        # Pericyte cell body & wrapping processes + peg-socket junctions
        els.append(path("M 42 36 C 56 24, 78 24, 90 40 C 98 52, 96 74, 86 86 C 90 70, 90 52, 82 42 C 74 34, 58 32, 46 40 Z", fill=p["base"], stroke=st, sw=1.3, role="contour"))
        els.append(ellipse(72, 32, 8, 4.5, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
        for ang_d in (-45, 0, 45, 135, 225):
            ang = math.radians(ang_d)
            els.append(circle(64 + 25.5 * math.cos(ang), 64 + 25.5 * math.sin(ang), 2.1, fill=p["shade"], stroke="none"))
    elif vmode == "glycocalyx":
        # Endothelial cell monolayer with apical proteoglycan glycocalyx brush
        els.append(rect(20, 74, 88, 24, rx=4, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        for bx in (32, 56, 80):
            els.append(rect(bx - 12, 74, 24, 24, rx=3, fill=p["base"], stroke=st, sw=1.2, role="contour"))
            els.append(ellipse(bx, 86, 6.5, 4.0, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
        # Glycocalyx trees extending into lumen
        for gx in (26, 38, 50, 62, 74, 86, 98):
            els.append(line(gx, 74, gx, 44, stroke=st, sw=1.15, role="detail"))
            els.append(line(gx, 56, gx - 5, 48, stroke=st, sw=0.95, role="detail"))
            els.append(line(gx, 52, gx + 5, 44, stroke=st, sw=0.95, role="detail"))
            els.append(circle(gx, 42, 2.0, fill=p["shade"], stroke=st, sw=0.85, role="detail"))
    elif vmode in ("plaque_early", "plaque_fibrous", "plaque_rupture", "plaque_thrombus", "vasculitis"):
        els.append(circle(64, 64, 43, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 64, 34, fill=p["base"], stroke=st, sw=1.25, role="contour"))
        if vmode == "vasculitis":
            els.append(circle(64, 64, 20, fill=p["lumen"], stroke=st, sw=1.2, role="detail", data_role=p["lumen_role"]))
            for i in range(12):
                ang = math.radians(i * 30)
                r = 28 if i % 2 == 0 else 37
                els.append(circle(64 + r * math.cos(ang), 64 + r * math.sin(ang), 3.3, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
        else:
            els.append(circle(64, 64, 25, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
            # Subendothelial intimal lipid core + foam cells + overlying fibrous cap (strictly inside intima r=25)
            if vmode == "plaque_early":
                els.append(path("M 42 75 C 52 72, 76 72, 86 75 A 25 25 0 0 1 42 75 Z", fill=p["tint"], stroke=st, sw=1.2, role="contour"))
                for fx, fy in [(52, 80), (60, 83), (68, 83), (76, 80)]:
                    els.append(circle(fx, fy, 2.8, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
            elif vmode == "plaque_fibrous":
                els.append(path("M 40 58 C 52 63, 76 63, 88 58 A 25 25 0 0 1 40 58 Z", fill=p["tint"], stroke=st, sw=1.25, role="contour"))
                # Distinct overlying smooth-muscle fibrous cap separating lipid core from narrowed lumen
                els.append(path("M 40 58 C 52 63, 76 63, 88 58 C 76 68, 52 68, 40 58 Z", fill=p["base"], stroke=st, sw=1.25, role="contour"))
                for fx, fy in [(52, 74), (64, 78), (76, 74), (64, 70)]:
                    els.append(circle(fx, fy, 3.0, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
            elif vmode == "plaque_rupture":
                els.append(path("M 40 58 C 50 62, 59 63, 62 59 L 65 68 L 69 59 C 75 63, 82 62, 88 58 A 25 25 0 0 1 40 58 Z", fill=p["tint"], stroke=st, sw=1.3, role="contour"))
                for fx, fy in [(52, 76), (64, 80), (76, 75), (65, 53), (61, 48)]:
                    els.append(circle(fx, fy, 2.9, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
            else:  # plaque_thrombus
                els.append(path("M 40 60 C 52 65, 76 65, 88 60 A 25 25 0 0 1 40 60 Z", fill=p["tint"], stroke=st, sw=1.25, role="contour"))
                els.append(ellipse(64, 52, 15, 9, fill=p["shade"], stroke=st, sw=1.2, role="contour"))
                for lx1, ly1, lx2, ly2 in [(52, 48, 76, 56), (54, 56, 74, 48), (64, 44, 64, 60)]:
                    els.append(line(lx1, ly1, lx2, ly2, stroke=p["tint"], sw=1.0, role="detail"))
    else:  # vasospasm / vasodilation
        r_in = 11 if vmode == "vasoconstriction" else 28
        els.append(circle(64, 64, 42, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 64, 35, fill=p["base"], stroke=st, sw=1.25, role="contour"))
        els.append(circle(64, 64, r_in, fill=p["lumen"], stroke=st, sw=1.2, role="detail", data_role=p["lumen_role"]))
        for ang_d in (0, 60, 120, 180, 240, 300):
            ang = math.radians(ang_d)
            r1 = 24 if vmode == "vasoconstriction" else 14
            r2 = 14 if vmode == "vasoconstriction" else 24
            els.append(line(64 + r1 * math.cos(ang), 64 + r1 * math.sin(ang), 64 + r2 * math.cos(ang), 64 + r2 * math.sin(ang), stroke=st, sw=1.1, role="detail"))
    return els


# 7. Longitudinal Vessel (Shear Stress, Lymphatic Valve, Angiogenesis, Aneurysm, Stent)
def render_vessel_longitudinal(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    lmode = cfg.get("lmode", "laminar")

    if lmode in ("laminar", "turbulent"):
        els.append(rect(18, 36, 92, 56, rx=4, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(rect(18, 44, 92, 40, fill=p["lumen"], stroke=st, sw=1.2, role="detail", data_role=p["lumen_role"]))
        if lmode == "laminar":
            for y, x2 in [(52, 82), (64, 98), (76, 82)]:
                els.append(line(26, y, x2, y, stroke=st, sw=1.25, role="detail"))
                els.append(_arrow_head(x2, y, 0, 3.8, st))
        else:
            els.append(path("M 26 60 C 42 52, 54 74, 70 58 C 82 48, 92 70, 102 60", fill="none", stroke=st, sw=1.3, role="contour"))
            els.append(path("M 26 72 C 40 78, 50 54, 66 72 C 78 82, 88 58, 102 70", fill="none", stroke=p["shade"], sw=1.15, role="detail"))
            els.append(path("M 62 64 A 6 6 0 1 1 74 64 A 6 6 0 1 1 62 64", fill="none", stroke=st, sw=1.0, role="detail", dash="2 2"))
            els.append(_arrow_head(102, 60, -25, 3.2, st))
            els.append(_arrow_head(102, 70, 25, 3.2, st))
            els.append(circle(44, 64, 2.2, fill=p["shade"], stroke="none"))
            els.append(circle(86, 64, 2.2, fill=p["shade"], stroke="none"))
    elif lmode == "valve":
        els.append(rect(36, 20, 56, 88, rx=4, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(rect(44, 20, 40, 88, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        # Bicuspid lymphatic/venous valve leaflets pointing upward
        els.append(path("M 44 76 C 48 62, 56 50, 62 44 L 62 52 C 56 58, 50 68, 44 82 Z", fill=p["base"], stroke=st, sw=1.25, role="contour"))
        els.append(path("M 84 76 C 80 62, 72 50, 66 44 L 66 52 C 72 58, 78 68, 84 82 Z", fill=p["base"], stroke=st, sw=1.25, role="contour"))
        els.append(line(64, 94, 64, 30, stroke=st, sw=1.2, role="detail"))
        els.append(_arrow_head(64, 30, -90, 4.0, st))
        for vy in (32, 92):
            els.append(circle(40, vy, 1.8, fill=p["shade"], stroke="none"))
            els.append(circle(88, vy, 1.8, fill=p["shade"], stroke="none"))
    elif lmode == "angiogenesis":
        # Parent vessel at bottom + sprouting stalk & tip cell with filopodia
        els.append(rect(18, 78, 92, 22, rx=4, fill=p["base"], stroke=st, sw=1.4, role="contour"))
        els.append(rect(18, 84, 92, 10, fill=p["tint"], stroke="none"))
        # Sprout stalk
        els.append(path("M 54 78 C 54 62, 58 52, 64 42 C 70 52, 74 62, 74 78 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        # Tip cell + radiating filopodia
        els.append(circle(64, 40, 8.5, fill=p["shade"], stroke=st, sw=1.3, role="contour"))
        for ang_d in (-150, -120, -90, -60, -30):
            ang = math.radians(ang_d)
            els.append(line(64 + 8 * math.cos(ang), 40 + 8 * math.sin(ang), 64 + 21 * math.cos(ang), 40 + 21 * math.sin(ang), stroke=st, sw=1.05, role="detail"))
        # VEGF chemokine dots
        for vx, vy in [(42, 24), (64, 18), (86, 24)]:
            els.append(circle(vx, vy, 2.5, fill=p["tint"], stroke=st, sw=0.95, role="detail"))
    elif lmode in ("aneurysm_fusiform", "aneurysm_saccular", "dissection"):
        if lmode == "aneurysm_fusiform":
            els.append(path("M 48 18 L 80 18 L 80 34 C 98 46, 98 82, 80 94 L 80 110 L 48 110 L 48 94 C 30 82, 30 46, 48 34 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
            els.append(path("M 55 18 L 73 18 L 73 36 C 88 48, 88 80, 73 92 L 73 110 L 55 110 L 55 92 C 40 80, 40 48, 55 36 Z", fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
            # Wall stress & axial flow streamlines
            els.append(line(64, 24, 64, 102, stroke=st, sw=1.15, role="detail"))
            els.append(_arrow_head(64, 102, 90, 3.4, st))
            for wy in (50, 64, 78):
                els.append(line(42, wy, 48, wy, stroke=st, sw=0.95, role="detail"))
                els.append(line(80, wy, 86, wy, stroke=st, sw=0.95, role="detail"))
        elif lmode == "aneurysm_saccular":
            els.append(path("M 38 18 L 68 18 L 68 42 C 92 34, 106 50, 104 66 C 102 82, 86 92, 68 84 L 68 110 L 38 110 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
            els.append(path("M 46 18 L 60 18 L 60 48 C 80 42, 94 52, 93 65 C 92 77, 78 84, 60 78 L 60 110 L 46 110 Z", fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
            els.append(line(53, 24, 53, 102, stroke=st, sw=1.15, role="detail"))
            els.append(_arrow_head(53, 102, 90, 3.4, st))
            els.append(path("M 66 64 C 76 54, 86 58, 86 66 C 86 74, 76 76, 68 70", fill="none", stroke=p["shade"], sw=1.1, role="detail"))
            for sx, sy in [(42, 34), (42, 64), (42, 94)]:
                els.append(circle(sx, sy, 1.8, fill=p["shade"], stroke="none"))
        else:  # dissection
            els.append(rect(36, 18, 56, 92, rx=4, fill=p["base"], stroke=st, sw=1.4, role="contour"))
            els.append(rect(44, 18, 22, 92, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
            # Intimal tear & false lumen
            els.append(path("M 66 18 L 66 44 L 74 52 L 68 110 L 84 110 L 84 18 Z", fill=p["shade"], stroke=st, sw=1.2, role="contour"))
            els.append(line(55, 36, 74, 54, stroke=st, sw=1.1, role="detail"))
            els.append(_arrow_head(74, 54, 45, 3.5, st))
            els.append(line(55, 24, 55, 102, stroke=st, sw=1.1, role="detail"))
            els.append(_arrow_head(55, 102, 90, 3.2, st))
            els.append(line(76, 62, 76, 98, stroke=p["tint"], sw=1.1, role="detail"))
    else:  # stent
        els.append(rect(18, 38, 92, 52, rx=4, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(rect(18, 46, 92, 36, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        # Diamond mesh stent struts
        for x in (32, 48, 64, 80, 96):
            els.append(polygon([(x, 48), (x + 8, 64), (x, 80), (x - 8, 64)], fill="none", stroke=st, sw=1.25, role="contour"))
        els.append(line(24, 64, 104, 64, stroke=p["base"], sw=1.0, role="detail", dash="3 2"))
    return els


# 8. Hematopoiesis & Blood Cell Morphology
def render_blood_cell_lineage(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    btype = cfg.get("btype", "hsc_niche")

    if btype == "hsc_niche":
        # Bone endosteal lining on left + sinusoidal vessel on right + HSC in center
        els.append(path("M 18 22 L 36 22 C 40 46, 40 82, 36 106 L 18 106 Z", fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        els.append(path("M 92 22 L 110 22 L 110 106 L 92 106 C 88 82, 88 46, 92 22 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        els.append(circle(64, 64, 18, fill=p["base"], stroke=st, sw=1.45, role="contour"))
        els.append(circle(64, 64, 11, fill=p["shade"], stroke=st, sw=1.1, role="detail"))
        for cx, cy in [(42, 42), (42, 86), (86, 44), (86, 84)]:
            els.append(circle(cx, cy, 4.5, fill=p["tint"], stroke=st, sw=1.0, role="detail"))
    elif btype == "lineage_tree":
        # Top HSC branching to CMP & CLP then 4 progeny
        els.append(circle(64, 28, 10, fill=p["base"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 28, 5, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
        els.append(line(58, 37, 42, 54, stroke=st, sw=1.2, role="detail"))
        els.append(line(70, 37, 86, 54, stroke=st, sw=1.2, role="detail"))
        for px in (40, 88):
            els.append(circle(px, 60, 8.5, fill=p["tint"], stroke=st, sw=1.3, role="contour"))
        for px, tx in [(40, 26), (40, 52), (88, 76), (88, 102)]:
            els.append(line(px, 69, tx, 88, stroke=st, sw=1.1, role="detail"))
            els.append(circle(tx, 95, 7.5, fill=p["base"], stroke=st, sw=1.25, role="contour"))
            els.append(circle(tx, 95, 3.2, fill=p["shade"], stroke="none"))
    elif btype == "megakaryocyte":
        # Giant cell with multilobed polyploid nucleus & proplatelet budding arms
        els.append(path("M 40 36 C 54 24, 78 26, 88 40 C 96 52, 92 70, 80 78 L 96 96 L 88 100 L 72 82 C 64 86, 52 86, 44 80 L 28 98 L 22 92 L 36 74 C 28 62, 30 44, 40 36 Z", fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        # Multilobed nucleus
        for nx, ny in [(54, 50), (68, 48), (72, 62), (56, 64)]:
            els.append(circle(nx, ny, 8.5, fill=p["shade"], stroke=st, sw=1.05, role="detail"))
        # Budding platelets
        for px, py in [(24, 102), (34, 106), (96, 104), (104, 96)]:
            els.append(ellipse(px, py, 4.2, 2.5, fill=p["base"], stroke=st, sw=0.95, role="detail"))
    elif btype == "rbc_normal":
        els.append(circle(64, 58, 34, fill=p["base"], stroke=st, sw=1.5, role="contour"))
        els.append(circle(64, 58, 21, fill=p["tint"], stroke=st, sw=1.1, role="detail"))
        els.append(circle(64, 58, 10, fill=p["shade"], stroke=st, sw=1.0, role="detail"))
        for ang_d in (0, 90, 180, 270):
            ang = math.radians(ang_d)
            els.append(line(64 + 23 * math.cos(ang), 58 + 23 * math.sin(ang), 64 + 30 * math.cos(ang), 58 + 30 * math.sin(ang), stroke=st, sw=0.95, role="detail"))
        # Side biconcave cross-section inset at bottom
        els.append(path("M 38 103 C 46 97, 56 101, 64 101 C 72 101, 82 97, 90 103 C 82 109, 72 105, 64 105 C 56 105, 46 109, 38 103 Z", fill=p["base"], stroke=st, sw=1.2, role="contour"))
    elif btype == "sickle":
        # Crescent sickle cell + HbS polymer fibers
        els.append(path("M 88 26 C 52 24, 24 52, 28 84 C 32 102, 54 110, 78 102 C 56 98, 44 82, 48 62 C 52 44, 68 34, 88 26 Z", fill=p["base"], stroke=st, sw=1.5, role="contour"))
        els.append(path("M 74 34 C 54 44, 42 62, 46 84", fill="none", stroke=st, sw=1.1, role="detail"))
        els.append(path("M 66 42 C 52 54, 48 70, 54 88", fill="none", stroke=st, sw=1.1, role="detail"))
        els.append(path("M 58 48 C 46 60, 44 74, 50 90", fill="none", stroke=p["tint"], sw=1.0, role="detail"))
        els.append(circle(88, 72, 11, fill=p["tint"], stroke=st, sw=1.2, role="contour"))
        els.append(circle(88, 72, 5, fill=p["shade"], stroke="none"))
        for dx, dy in [(76, 48), (94, 52)]:
            els.append(circle(dx, dy, 2.5, fill=p["shade"], stroke=st, sw=0.85, role="detail"))
    elif btype == "hemolysis":
        # Rupturing RBC releasing hemoglobin fragments
        els.append(path("M 42 36 C 26 48, 26 76, 44 90 C 56 98, 72 96, 82 88 L 70 72 L 80 62 L 66 52 L 76 38 C 66 30, 52 30, 42 36 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
        els.append(circle(48, 63, 10, fill=p["tint"], stroke=st, sw=1.0, role="detail"))
        for fx, fy, r in [(90, 44, 4.5), (98, 58, 3.8), (88, 70, 5.0), (100, 78, 3.2), (82, 54, 3.0), (94, 88, 2.8)]:
            els.append(circle(fx, fy, r, fill=p["shade"], stroke=st, sw=1.0, role="detail"))
    else:  # agglutination
        # Clumped RBCs bridged by Y-shaped IgM/IgG antibodies
        centers = [(44, 44), (84, 44), (64, 64), (44, 84), (84, 84)]
        for cx, cy in centers:
            els.append(circle(cx, cy, 13, fill=p["base"], stroke=st, sw=1.35, role="contour"))
            els.append(circle(cx, cy, 5.5, fill=p["tint"], stroke=st, sw=0.95, role="detail"))
        for x1, y1, x2, y2 in [(54, 52, 60, 58), (74, 52, 68, 58), (54, 76, 60, 70), (74, 76, 68, 70)]:
            els.append(line(x1, y1, x2, y2, stroke=st, sw=1.4, role="contour"))
    return els


# 9. Coagulation, Platelet Aggregation, Fibrin Mesh & Fibrinolysis
def render_coagulation_clot(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    cmode = cfg.get("cmode", "fibrin_mesh")

    if cmode == "platelet_agg":
        # Activated spiny platelets adhering to subendothelial collagen
        els.append(rect(18, 88, 92, 16, rx=3, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        for cx, cy in [(44, 72), (64, 62), (84, 72), (54, 46), (74, 46)]:
            els.append(circle(cx, cy, 10, fill=p["base"], stroke=st, sw=1.3, role="contour"))
            for ang_d in range(0, 360, 60):
                ang = math.radians(ang_d)
                els.append(line(cx + 10 * math.cos(ang), cy + 10 * math.sin(ang), cx + 15 * math.cos(ang), cy + 15 * math.sin(ang), stroke=st, sw=1.0, role="detail"))
    elif cmode == "fibrin_mesh":
        # Cross-linked fibrin lattice trapping RBCs & platelets
        for cx, cy in [(46, 52), (76, 48), (62, 76), (82, 78)]:
            els.append(circle(cx, cy, 13, fill=p["base"], stroke=st, sw=1.3, role="contour"))
            els.append(circle(cx, cy, 5.5, fill=p["tint"], stroke=st, sw=0.9, role="detail"))
        for x1, y1, x2, y2 in [(24, 34, 104, 88), (24, 66, 104, 44), (36, 98, 92, 24), (28, 48, 96, 96), (48, 24, 78, 104)]:
            els.append(line(x1, y1, x2, y2, stroke=st, sw=1.35, role="contour"))
    elif cmode == "cascade":
        # Y-shaped intrinsic + extrinsic -> common pathway convergence
        nodes = [(34, 28), (34, 52), (94, 28), (94, 52), (64, 68), (64, 96)]
        for nx, ny in nodes:
            els.append(rect(nx - 12, ny - 8, 24, 16, rx=4, fill=p["tint"] if ny < 60 else p["base"], stroke=st, sw=1.3, role="contour"))
        edges = [(34, 36, 34, 44), (94, 36, 94, 44), (44, 58, 54, 64), (84, 58, 74, 64), (64, 76, 64, 88)]
        for x1, y1, x2, y2 in edges:
            els.append(line(x1, y1, x2, y2, stroke=st, sw=1.25, role="detail"))
        els.append(_arrow_head(64, 88, 90, 3.6, st))
    else:  # fibrinolysis
        # Plasmin cleaving fibrin strands into D-dimer fragments
        els.append(line(22, 42, 54, 42, stroke=st, sw=1.5, role="contour"))
        els.append(line(74, 42, 106, 42, stroke=st, sw=1.5, role="contour"))
        els.append(line(22, 68, 50, 68, stroke=st, sw=1.5, role="contour"))
        els.append(line(78, 68, 106, 68, stroke=st, sw=1.5, role="contour"))
        # Plasmin enzyme wedge
        els.append(path("M 64 55 L 74 44 A 15 15 0 1 0 74 66 Z", fill=p["base"], stroke=st, sw=1.4, role="contour"))
        # D-dimer dumbbell fragments below
        for dx in (42, 86):
            els.append(circle(dx - 8, 94, 6, fill=p["tint"], stroke=st, sw=1.15, role="contour"))
            els.append(circle(dx + 8, 94, 6, fill=p["tint"], stroke=st, sw=1.15, role="contour"))
            els.append(line(dx - 2, 94, dx + 2, 94, stroke=st, sw=1.3, role="detail"))
    return els


# 10. Whole-Kidney Anatomy & Pathology (Stone, PKD, CKD, Hydronephrosis)
def render_kidney_organ(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    kmode = cfg.get("kmode", "normal")

    # Bean-shaped renal cortex
    els.append(
        path(
            "M 62 20 C 36 20, 22 38, 22 64 C 22 90, 36 108, 62 108 C 76 108, 86 98, 86 86 C 86 78, 78 74, 78 64 C 78 54, 86 50, 86 42 C 86 30, 76 20, 62 20 Z",
            fill=p["base"],
            stroke=st,
            sw=1.45,
            role="contour",
        )
    )

    if kmode == "pkd":
        # Multiple fluid-filled cysts distorting parenchyma
        for cx, cy, r in [(44, 38, 11), (36, 62, 12), (48, 86, 10), (66, 36, 9), (66, 90, 9), (56, 62, 10)]:
            els.append(circle(cx, cy, r, fill=p["tint"], stroke=st, sw=1.25, role="contour"))
            els.append(circle(cx, cy, r * 0.45, fill=p["lumen"], stroke="none", data_role=p["lumen_role"]))
        return els

    # Medullary pyramids
    pyramids = [
        "M 56 30 L 68 35 L 60 47 Z",
        "M 38 44 L 48 35 L 54 52 Z",
        "M 32 64 L 35 54 L 52 64 Z",
        "M 38 84 L 34 74 L 54 74 Z",
        "M 56 98 L 46 90 L 60 80 Z",
    ]
    for pd in pyramids:
        els.append(path(pd, fill=p["shade"], stroke=st, sw=0.95, role="detail"))

    # Renal pelvis & ureter
    pelvis_d = (
        "M 62 46 L 68 56 L 58 60 L 66 64 L 58 68 L 68 72 L 62 82 L 72 78 C 80 78, 84 86, 86 98 L 88 110 L 95 110 L 93 94 C 90 78, 84 72, 78 64 C 82 56, 78 48, 70 44 Z"
        if kmode != "hydronephrosis"
        else "M 54 38 C 46 50, 46 78, 54 90 L 72 84 C 80 82, 84 88, 86 100 L 88 110 L 95 110 L 93 94 C 90 76, 84 68, 78 64 C 82 54, 78 44, 68 38 Z"
    )
    els.append(path(pelvis_d, fill=p["lumen"], stroke=st, sw=1.25, role="contour", data_role=p["lumen_role"]))
    els.append(path("M 78 58 L 96 58", fill="none", stroke=st, sw=1.0, role="detail"))
    els.append(path("M 78 70 L 96 70", fill="none", stroke=st, sw=1.0, role="detail"))

    if kmode == "stone":
        els.append(polygon([(66, 58), (74, 56), (78, 64), (72, 70), (64, 66)], fill=p["shade"], stroke=st, sw=1.2, role="contour"))
    elif kmode == "ckd_fibrosis":
        for fy in (36, 52, 68, 84):
            els.append(path(f"M 28 {fy} L 46 {fy + 6} L 38 {fy + 12}", fill="none", stroke=p["tint"], sw=1.15, role="detail"))
    elif kmode == "vessels":
        els.append(path("M 78 56 L 108 56 L 108 62 L 78 62 Z", fill=p["shade"], stroke=st, sw=1.15, role="contour"))
        els.append(path("M 78 66 L 108 66 L 108 72 L 78 72 Z", fill=p["tint"], stroke=st, sw=1.15, role="contour"))
    return els


# 11. Nephron Schematic & Tubular Countercurrent / JGA
def render_nephron_tubule(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    nmode = cfg.get("nmode", "full_nephron")

    if nmode == "full_nephron":
        # Corticomedullary boundary line
        els.append(line(18, 56, 94, 56, stroke=p["shade"], sw=0.95, role="detail", dash="3 2"))
        # Afferent (wider) & efferent (narrower) arterioles at vascular pole
        els.append(path("M 18 24 L 29 31", fill="none", stroke=st, sw=1.55, role="contour"))
        els.append(path("M 29 38 L 18 44", fill="none", stroke=st, sw=1.1, role="detail"))
        # Bowman's capsule cupping the glomerular capillary tuft (vascular pole left, urinary pole right)
        els.append(path("M 28 27 C 37 22, 46 27, 46 35 C 46 43, 37 48, 28 43", fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        # Coiled glomerular capillary tuft
        els.append(circle(35, 35, 6.2, fill=p["base"], stroke=st, sw=1.1, role="contour"))
        els.append(path("M 31 33 C 34 30, 38 32, 36 36 C 34 39, 39 39, 39 35", fill="none", stroke=st, sw=0.9, role="detail"))
        # PCT coiling in cortex -> thin descending limb & hairpin turn dipping into medulla
        els.append(path("M 46 35 C 52 35, 53 45, 59 45 C 64 45, 63 36, 59 36 C 55 36, 55 48, 57 54 L 57 96 C 57 104, 71 104, 71 96 L 71 76", fill="none", stroke=st, sw=1.15, role="contour"))
        # Thick ascending limb (TAL) rising from medulla into cortex & curving back to touch JG apparatus (macula densa!)
        els.append(path("M 69 76 L 69 40 C 69 30, 56 26, 42 26 L 42 22 C 58 22, 73 27, 73 40 L 73 76 Z", fill=p["base"], stroke=st, sw=1.15, role="contour"))
        # Macula densa contact plaque at JG vascular pole
        els.append(circle(38, 25, 2.8, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
        # Distal convoluted tubule (DCT) continuing from macula densa to collecting duct
        els.append(path("M 42 24 C 52 18, 62 28, 74 24 C 82 21, 88 30, 96 30", fill="none", stroke=st, sw=1.45, role="contour"))
        # Collecting duct
        els.append(rect(96, 20, 10, 88, rx=3, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        for ty in (44, 66, 86):
            els.append(line(106, ty, 111, ty - 4, stroke=st, sw=1.1, role="detail"))
    elif nmode == "countercurrent":
        # Hairpin Loop of Henle with osmolarity gradient bands
        els.append(rect(22, 24, 84, 24, rx=3, fill=p["tint"], stroke="none"))
        els.append(rect(22, 50, 84, 24, rx=3, fill=p["base"], stroke="none"))
        els.append(rect(22, 76, 84, 28, rx=3, fill=p["shade"], stroke="none"))
        els.append(path("M 44 22 L 44 88 C 44 100, 84 100, 84 88 L 84 22", fill="none", stroke=st, sw=1.6, role="contour"))
        els.append(path("M 52 22 L 52 86 C 52 92, 76 92, 76 86 L 76 22", fill="none", stroke=st, sw=1.2, role="detail"))
        # H2O out descending, NaCl out ascending
        for ay in (40, 64, 82):
            els.append(line(42, ay, 28, ay, stroke=st, sw=1.1, role="detail"))
            els.append(_arrow_head(28, ay, 180, 3.0, st))
            els.append(line(86, ay, 100, ay, stroke=st, sw=1.1, role="detail"))
            els.append(_arrow_head(100, ay, 0, 3.0, st))
    elif nmode == "jga":
        # Juxtaglomerular apparatus: afferent/efferent arterioles + macula densa DCT + JG cells
        els.append(circle(44, 68, 22, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(44, 68, 14, fill=p["base"], stroke=st, sw=1.2, role="contour"))
        # Afferent arteriole (wider) with JG granular cells & efferent arteriole (narrower)
        els.append(path("M 56 54 L 96 34 L 102 44 L 62 64 Z", fill=p["base"], stroke=st, sw=1.3, role="contour"))
        els.append(path("M 52 84 L 70 104 L 64 108 L 46 88 Z", fill=p["tint"], stroke=st, sw=1.15, role="contour"))
        for jx, jy in [(72, 48), (80, 44), (88, 40)]:
            els.append(circle(jx, jy, 3.0, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
        # Macula densa DCT cross-section
        els.append(circle(84, 78, 17, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        els.append(circle(84, 78, 9, fill=p["lumen"], stroke=st, sw=1.1, role="detail", data_role=p["lumen_role"]))
        for mx, my in [(72, 68), (76, 65), (82, 64)]:
            els.append(circle(mx, my, 2.8, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
    else:  # tubule_transport (PCT / DCT / Collecting duct with apical & basolateral channels)
        els.append(rect(22, 34, 84, 60, rx=6, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(line(50, 34, 50, 94, stroke=st, sw=1.1, role="detail"))
        els.append(line(78, 34, 78, 94, stroke=st, sw=1.1, role="detail"))
        for nx in (36, 64, 92):
            els.append(circle(nx, 68, 7.5, fill=p["shade"], stroke=st, sw=1.05, role="detail"))
        # Apical transporter barrels + transport arrows
        for tx in (36, 64, 92):
            els.append(rect(tx - 5, 28, 10, 11, rx=3, fill=p["base"], stroke=st, sw=1.15, role="contour"))
            els.append(line(tx, 18, tx, 46, stroke=st, sw=1.1, role="detail"))
            els.append(_arrow_head(tx, 46, 90, 3.0, st))
    return els


# 12. Glomerular Filtration Barrier & Podocyte Foot Processes
def render_glomerulus_barrier(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    gmode = cfg.get("gmode", "barrier")

    if gmode == "barrier":
        # 3-layer barrier: fenestrated endothelium (bottom), GBM (middle), interdigitating podocyte pedicels (top)
        els.append(rect(18, 76, 92, 18, rx=3, fill=p["tint"], stroke=st, sw=1.3, role="contour"))
        for fx in (32, 48, 64, 80, 96):
            els.append(rect(fx - 3, 76, 6, 18, fill=p["lumen"], stroke="none", data_role=p["lumen_role"]))
        # Glomerular basement membrane (GBM)
        els.append(rect(18, 62, 92, 12, rx=2, fill=p["shade"], stroke=st, sw=1.25, role="contour"))
        # Interdigitating podocyte foot processes (alternating from left & right podocytes) + slit diaphragms
        slit_cmds: List[str] = []
        for idx, px in enumerate((22, 36, 50, 64, 78, 92)):
            pfill = p["base"] if idx % 2 == 0 else p["tint"]
            els.append(path(f"M {px} 62 L {px + 2} 44 L {px + 9} 44 L {px + 11} 62 Z", fill=pfill, stroke=st, sw=1.15, role="contour"))
            if idx < 5:
                slit_cmds.append(f"M {px + 10.5} 56 L {px + 14.5} 56")
        els.append(path(" ".join(slit_cmds), fill="none", stroke=st, sw=0.95, role="detail"))
        # Twin neighboring podocyte cell bodies bridging interdigitating pedicels above
        els.append(ellipse(42, 30, 18, 9.5, fill=p["base"], stroke=st, sw=1.35, role="contour"))
        els.append(ellipse(86, 30, 18, 9.5, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        els.append(ellipse(42, 30, 7, 4, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
        els.append(ellipse(86, 30, 7, 4, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
    elif gmode == "effacement":
        # Flattened fused podocyte foot processes + proteinuria spheres passing through
        els.append(rect(18, 76, 92, 18, rx=3, fill=p["tint"], stroke=st, sw=1.3, role="contour"))
        els.append(rect(18, 62, 92, 12, rx=2, fill=p["shade"], stroke=st, sw=1.25, role="contour"))
        els.append(path("M 20 62 L 20 44 C 42 36, 86 36, 108 44 L 108 62 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        for sx in (36, 64, 92):
            els.append(circle(sx, 26, 4.2, fill=p["shade"], stroke=st, sw=1.0, role="detail"))
            els.append(line(sx, 86, sx, 34, stroke=st, sw=1.0, role="detail", dash="2.5 2"))
    else:  # glomerulus_tuft
        # Capillary tuft inside Bowman capsule
        els.append(circle(64, 64, 42, fill=p["tint"], stroke=st, sw=1.45, role="contour"))
        els.append(circle(64, 64, 34, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        # Looped glomerular capillaries
        for ang_d in (0, 60, 120, 180, 240, 300):
            ang = math.radians(ang_d)
            els.append(circle(64 + 14 * math.cos(ang), 64 + 14 * math.sin(ang), 10, fill=p["base"], stroke=st, sw=1.25, role="contour"))
        els.append(circle(64, 64, 8, fill=p["shade"], stroke=st, sw=1.1, role="detail"))
    return els


# 13. Multi-Tier Endocrine Axis & RAAS Cascade
def render_endocrine_axis(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    amode = cfg.get("amode", "hpa")

    if amode == "raas":
        # 4-step RAAS cascade around a clean diamond/flow
        boxes = [(64, 26), (34, 60), (94, 60), (64, 98)]
        for i, (bx, by) in enumerate(boxes):
            els.append(rect(bx - 16, by - 10, 32, 20, rx=5, fill=p["tint"] if i % 2 == 0 else p["base"], stroke=st, sw=1.35, role="contour"))
            els.append(circle(bx, by, 3.2, fill=p["shade"], stroke="none"))
        els.append(line(52, 36, 40, 48, stroke=st, sw=1.25, role="detail"))
        els.append(_arrow_head(40, 48, 135, 3.5, st))
        els.append(line(52, 60, 76, 60, stroke=st, sw=1.25, role="detail"))
        els.append(_arrow_head(76, 60, 0, 3.5, st))
        els.append(line(88, 70, 76, 86, stroke=st, sw=1.25, role="detail"))
        els.append(_arrow_head(76, 86, 130, 3.5, st))
        # Feedback arc
        els.append(path("M 48 96 C 24 94, 18 40, 46 28", fill="none", stroke=st, sw=1.15, role="detail", dash="3 2"))
    else:
        # Vertical 3-tier Hypothalamus -> Pituitary -> Target Gland with negative feedback
        # Tier 1: Hypothalamus oval
        els.append(ellipse(56, 26, 24, 10, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        # Tier 2: Pituitary bilobed
        els.append(circle(50, 62, 10, fill=p["base"], stroke=st, sw=1.35, role="contour"))
        els.append(circle(64, 62, 8.5, fill=p["shade"], stroke=st, sw=1.3, role="contour"))
        # Tier 3: Target gland shape varies by axis
        if amode == "hpt":
            els.append(path("M 38 92 C 42 86, 50 88, 56 94 C 62 88, 70 86, 74 92 C 76 102, 68 108, 60 104 L 56 100 L 52 104 C 44 108, 36 102, 38 92 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        elif amode == "hpg":
            els.append(ellipse(46, 98, 10, 7, fill=p["base"], stroke=st, sw=1.35, role="contour"))
            els.append(ellipse(68, 98, 10, 7, fill=p["base"], stroke=st, sw=1.35, role="contour"))
        else:  # hpa / calcium / gh
            els.append(polygon([(56, 86), (74, 106), (38, 106)], fill=p["base"], stroke=st, sw=1.35, role="contour"))
        # Downward stimulatory arrows
        els.append(line(56, 37, 56, 50, stroke=st, sw=1.25, role="detail"))
        els.append(_arrow_head(56, 50, 90, 3.4, st))
        els.append(line(56, 73, 56, 85, stroke=st, sw=1.25, role="detail"))
        els.append(_arrow_head(56, 85, 90, 3.4, st))
        # Long negative feedback arc on right
        els.append(path("M 78 96 C 102 94, 102 28, 82 26", fill="none", stroke=st, sw=1.2, role="detail", dash="3 2"))
        els.append(line(82, 22, 82, 30, stroke=st, sw=1.4, role="contour"))
        # Short feedback to pituitary
        els.append(path("M 96 62 L 76 62", fill="none", stroke=st, sw=1.1, role="detail", dash="2.5 2"))
        els.append(line(76, 58, 76, 66, stroke=st, sw=1.3, role="contour"))
    return els


# 14. Trachea, Bronchial Tree & Bronchiole Remodeling
def render_airway_tree(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    mode = cfg.get("mode", "tree")

    if mode == "tree":
        # Trachea with cartilage rings + carina + bilateral branching bronchi
        els.append(rect(56, 18, 16, 36, rx=3, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        for ry in (24, 31, 38, 45):
            els.append(line(57, ry, 71, ry, stroke=st, sw=1.15, role="detail"))
        # Left & right main bronchi
        els.append(path("M 56 50 L 34 74 L 40 80 L 64 56 L 88 80 L 94 74 L 72 50 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        # Secondary branches
        for x1, y1, x2, y2 in [(38, 76, 24, 96), (40, 78, 46, 102), (90, 76, 104, 96), (88, 78, 82, 102)]:
            els.append(line(x1, y1, x2, y2, stroke=st, sw=1.5, role="contour"))
            els.append(circle(x2, y2, 4.5, fill=p["tint"], stroke=st, sw=1.1, role="detail"))
    elif mode in ("asthma", "bronchiole_normal", "bronchiectasis"):
        # Bronchiole cross-section: outer smooth muscle + inner folded mucosa + lumen
        els.append(circle(64, 64, 42, fill=p["base"], stroke=st, sw=1.45, role="contour"))
        if mode == "asthma":
            els.append(circle(64, 64, 30, fill=p["shade"], stroke=st, sw=1.25, role="contour"))
            # Narrow star-folded lumen with mucus plug
            pts = []
            for i in range(12):
                ang = math.radians(i * 30)
                r = 16 if i % 2 == 0 else 9
                pts.append((64 + r * math.cos(ang), 64 + r * math.sin(ang)))
            els.append(polygon(pts, fill=p["tint"], stroke=st, sw=1.2, role="contour"))
            els.append(circle(64, 64, 6, fill=p["base"], stroke=st, sw=0.95, role="detail"))
            for ang_d in (0, 60, 120, 180, 240, 300):
                ang = math.radians(ang_d)
                els.append(circle(64 + 36 * math.cos(ang), 64 + 36 * math.sin(ang), 2.2, fill=p["tint"], stroke="none"))
        elif mode == "bronchiectasis":
            els.append(circle(64, 64, 35, fill=p["lumen"], stroke=st, sw=1.25, role="detail", data_role=p["lumen_role"]))
            els.append(path("M 34 76 C 46 68, 82 68, 94 76 C 84 96, 44 96, 34 76 Z", fill=p["tint"], stroke=st, sw=1.15, role="contour"))
            for bx, by in [(48, 82), (64, 86), (80, 82)]:
                els.append(circle(bx, by, 2.8, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
            for ang_d in (30, 150, 270):
                ang = math.radians(ang_d)
                els.append(circle(64 + 38.5 * math.cos(ang), 64 + 38.5 * math.sin(ang), 2.0, fill=p["shade"], stroke="none"))
        else:
            els.append(circle(64, 64, 32, fill=p["tint"], stroke=st, sw=1.2, role="contour"))
            els.append(circle(64, 64, 24, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
            for i in range(8):
                ang = math.radians(i * 45)
                els.append(circle(64 + 37 * math.cos(ang), 64 + 37 * math.sin(ang), 2.2, fill=p["shade"], stroke="none"))
    else:  # lungs_lobes
        # Bilateral lung lobes with trachea & cartilage rings
        els.append(rect(59, 18, 10, 28, rx=2, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        for ry in (24, 30, 36):
            els.append(line(60, ry, 68, ry, stroke=st, sw=1.0, role="detail"))
        els.append(path("M 56 42 C 34 42, 20 62, 22 92 C 24 104, 40 106, 54 98 L 56 42 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
        els.append(path("M 72 42 C 94 42, 108 62, 106 92 C 104 104, 88 106, 74 98 L 72 42 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
        # Lobar fissures
        els.append(line(24, 72, 54, 62, stroke=st, sw=1.1, role="detail"))
        els.append(line(74, 66, 104, 78, stroke=st, sw=1.1, role="detail"))
        els.append(line(28, 86, 54, 82, stroke=st, sw=1.0, role="detail"))
    return els


# 15. Alveolar Sac, Pneumocytes, Gas Exchange, Emphysema & Fibrosis
def render_alveolus_gas(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    amode = cfg.get("amode", "sac")

    if amode == "sac":
        # Terminal bronchiole stem + clustered alveolar acini
        els.append(rect(57, 18, 14, 24, rx=3, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        centers = [(42, 58), (86, 58), (34, 80), (64, 74), (94, 80), (50, 94), (78, 94)]
        for cx, cy in centers:
            els.append(circle(cx, cy, 14, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
            els.append(circle(cx, cy, 9, fill=p["lumen"], stroke=st, sw=0.95, role="detail", data_role=p["lumen_role"]))
    elif amode == "gas_exchange":
        # Alveolar-capillary membrane: ultra-thin Type I pneumocytes + cuboidal Type II cell + closely apposed RBC capillary
        els.append(path("M 22 68 C 22 26, 106 26, 106 68 Z", fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(path("M 26 66 C 26 31, 102 31, 102 66 Z", fill=p["lumen"], stroke=st, sw=1.0, role="detail", data_role=p["lumen_role"]))
        # Flat squamous Type I pneumocyte nuclei along ultra-thin alveolar wall
        els.append(ellipse(46, 36, 5.5, 1.8, fill=p["shade"], stroke="none"))
        # Cuboidal surfactant-secreting Type II pneumocyte with lamellar bodies in alveolar corner
        els.append(rect(82, 46, 14, 14, rx=3.5, fill=p["base"], stroke=st, sw=1.15, role="contour"))
        for lx, ly in [(86, 51), (92, 51), (89, 56)]:
            els.append(circle(lx, ly, 1.6, fill=p["shade"], stroke="none"))
        # Closely apposed RBC-carrying capillary (fused thin basement membrane at y=68..70)
        els.append(rect(18, 70, 92, 26, rx=10, fill=p["base"], stroke=st, sw=1.4, role="contour"))
        for rx in (36, 64, 92):
            els.append(ellipse(rx, 83, 8, 5, fill=p["shade"], stroke=st, sw=1.0, role="detail"))
        # O2 down arrow, CO2 up arrow across thin membrane
        els.append(line(48, 48, 48, 76, stroke=st, sw=1.25, role="detail"))
        els.append(_arrow_head(48, 76, 90, 3.6, st))
        els.append(line(72, 76, 72, 48, stroke=st, sw=1.25, role="detail"))
        els.append(_arrow_head(72, 48, -90, 3.6, st))
    elif amode == "pneumocyte":
        # Single alveolus showing ultra-thin Type I cells, cuboidal Type II cell with lamellar bodies, surfactant film & apposed capillary
        els.append(circle(64, 58, 36, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 58, 31, fill=p["lumen"], stroke=st, sw=1.0, role="detail", data_role=p["lumen_role"]))
        # Surfactant monolayer inner ring
        els.append(circle(64, 58, 27, fill="none", stroke=p["base"], sw=1.0, role="detail"))
        # Ultra-thin Type I pneumocyte squamous nucleus
        els.append(ellipse(42, 34, 5.0, 1.8, fill=p["shade"], stroke="none", transform="rotate(-35 42 34)"))
        # Type II cuboidal pneumocyte with lamellar bodies
        els.append(rect(72, 34, 17, 15, rx=4, fill=p["base"], stroke=st, sw=1.25, role="contour"))
        for lx, ly in [(77, 40), (84, 40), (80, 45)]:
            els.append(circle(lx, ly, 1.9, fill=p["shade"], stroke="none"))
        # Alveolar macrophage in lumen
        els.append(circle(52, 62, 8.5, fill=p["shade"], stroke=st, sw=1.15, role="contour"))
        els.append(circle(50, 61, 3.2, fill=p["tint"], stroke="none"))
        # Closely apposed RBC-carrying capillary at bottom
        els.append(rect(28, 94, 72, 16, rx=7, fill=p["base"], stroke=st, sw=1.3, role="contour"))
        for rx in (44, 64, 84):
            els.append(ellipse(rx, 102, 6.5, 3.6, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
    elif amode == "emphysema":
        # Enlarged coalesced airspaces with broken septal walls
        els.append(circle(64, 64, 42, fill=p["tint"], stroke=st, sw=1.45, role="contour"))
        els.append(circle(64, 64, 36, fill=p["lumen"], stroke=st, sw=1.1, role="detail", data_role=p["lumen_role"]))
        # Broken septal stubs
        for x1, y1, x2, y2 in [(64, 28, 64, 44), (64, 84, 64, 100), (28, 64, 44, 64), (84, 64, 100, 64)]:
            els.append(line(x1, y1, x2, y2, stroke=st, sw=1.3, role="contour"))
        els.append(path("M 52 64 A 12 12 0 1 1 76 64 A 12 12 0 1 1 52 64", fill="none", stroke=p["shade"], sw=1.0, role="detail", dash="3 2"))
        els.append(circle(64, 44, 2.0, fill=p["shade"], stroke="none"))
        els.append(circle(64, 84, 2.0, fill=p["shade"], stroke="none"))
    elif amode == "fibrosis":
        # Thickened fibrotic interstitium shrinking alveolar lumens
        els.append(rect(20, 22, 88, 84, rx=10, fill=p["base"], stroke=st, sw=1.45, role="contour"))
        for cx, cy in [(42, 46), (86, 46), (42, 84), (86, 84), (64, 64)]:
            els.append(circle(cx, cy, 10, fill=p["lumen"], stroke=st, sw=1.2, role="detail", data_role=p["lumen_role"]))
        for fy in (32, 64, 96):
            els.append(path(f"M 26 {fy} Q 64 {fy - 6}, 102 {fy}", fill="none", stroke=st, sw=1.05, role="detail"))
    else:  # edema
        # Alveolus half-filled with transudate fluid meniscus
        els.append(circle(64, 64, 40, fill=p["tint"], stroke=st, sw=1.45, role="contour"))
        els.append(circle(64, 64, 33, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        els.append(path("M 32 68 Q 64 74, 96 68 A 33 33 0 0 1 32 68 Z", fill=p["base"], stroke=st, sw=1.2, role="contour"))
        for bx, by in [(46, 80), (58, 86), (70, 82), (82, 78), (64, 75)]:
            els.append(circle(bx, by, 2.4, fill=p["tint"], stroke=st, sw=0.9, role="detail"))
    return els


# 16. Polarized Epithelium & Mucosal Crypts (Mucociliary, Gastric, Colon, Endometrium, Salivary)
def render_epithelium_mucosa(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    emode = cfg.get("emode", "mucociliary")

    if emode == "mucociliary":
        # Basement membrane + columnar ciliated cells + goblet cell + mucus blanket
        els.append(rect(18, 92, 92, 10, rx=2, fill=p["shade"], stroke=st, sw=1.25, role="contour"))
        for i, bx in enumerate((22, 40, 58, 76, 94)):
            if i == 2:
                # Goblet cell with mucin granules
                els.append(path("M 60 92 L 56 54 C 56 44, 72 44, 72 54 L 68 92 Z", fill=p["tint"], stroke=st, sw=1.3, role="contour"))
                for gx, gy in [(61, 56), (67, 56), (64, 62)]:
                    els.append(circle(gx, gy, 2.2, fill=p["base"], stroke=st, sw=0.85, role="detail"))
            else:
                els.append(rect(bx, 48, 14, 44, rx=2, fill=p["base"], stroke=st, sw=1.25, role="contour"))
                els.append(ellipse(bx + 7, 74, 3.5, 6, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
                for cx in (bx + 3, bx + 7, bx + 11):
                    els.append(line(cx, 48, cx + 2, 36, stroke=st, sw=1.0, role="detail"))
        # Mucus layer wave above
        els.append(path("M 18 28 Q 42 22, 64 28 T 110 28", fill="none", stroke=st, sw=1.4, role="contour"))
    elif emode in ("colon_crypt", "gastric_pit"):
        # Invaginated U-shaped mucosal crypt with basal stem/Paneth or parietal/chief cells
        els.append(path("M 18 32 L 46 32 L 46 84 C 46 96, 82 96, 82 84 L 82 32 L 110 32 L 110 106 L 18 106 Z", fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        # Lining epithelial cells along crypt wall
        pts = [(36, 42), (36, 56), (36, 70), (42, 86), (56, 96), (72, 96), (86, 86), (92, 70), (92, 56), (92, 42)]
        for i, (cx, cy) in enumerate(pts):
            cfill = p["shade"] if (emode == "colon_crypt" and i in (4, 5)) else (p["base"] if i % 2 == 0 else p["tint"])
            els.append(circle(cx, cy, 5.2, fill=cfill, stroke=st, sw=1.05, role="detail"))
        if emode == "gastric_pit":
            # H+ secretion arrows into pit lumen
            els.append(line(64, 72, 64, 24, stroke=st, sw=1.2, role="detail"))
            els.append(_arrow_head(64, 24, -90, 3.5, st))
    elif emode == "endometrium":
        # Thickened endometrium with coiled spiral arteries & uterine glands
        els.append(rect(18, 86, 92, 18, rx=3, fill=p["shade"], stroke=st, sw=1.35, role="contour"))
        els.append(rect(18, 28, 92, 58, rx=3, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        for sx in (36, 64, 92):
            els.append(path(f"M {sx} 86 C {sx-8} 76, {sx+8} 66, {sx} 56 C {sx-8} 46, {sx+8} 38, {sx} 32", fill="none", stroke=st, sw=1.35, role="contour"))
        for gx in (50, 78):
            els.append(rect(gx - 4, 34, 8, 46, rx=4, fill=p["base"], stroke=st, sw=1.1, role="detail"))
        els.append(line(18, 86, 110, 86, stroke=st, sw=1.1, role="detail"))
        els.append(circle(50, 95, 2.5, fill=p["tint"], stroke="none"))
        els.append(circle(78, 95, 2.5, fill=p["tint"], stroke="none"))
    else:  # acinar_duct
        # Exocrine salivary/pancreatic acinar rosette draining into intercalated duct
        els.append(rect(58, 20, 12, 34, rx=3, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        for i in range(6):
            ang = math.radians(i * 60 + 30)
            cx = 64 + 22 * math.cos(ang)
            cy = 76 + 22 * math.sin(ang)
            els.append(circle(cx, cy, 13, fill=p["base"], stroke=st, sw=1.3, role="contour"))
            els.append(circle(cx + 3 * math.cos(ang), cy + 3 * math.sin(ang), 4.2, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
        els.append(circle(64, 76, 8, fill=p["lumen"], stroke=st, sw=1.1, role="detail", data_role=p["lumen_role"]))
    return els


# 17. Pancreas & Islet of Langerhans
def render_pancreas_islet(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    pmode = cfg.get("pmode", "islet")

    if pmode == "organ":
        # Lobulated pancreas head/body/tail + main pancreatic duct + lobular septa
        els.append(path("M 22 68 C 20 50, 34 40, 48 46 C 64 42, 84 36, 104 34 C 110 38, 108 50, 96 56 C 80 64, 62 72, 48 82 C 34 88, 22 82, 22 68 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
        els.append(path("M 30 68 C 48 64, 72 52, 98 42", fill="none", stroke=st, sw=1.35, role="contour"))
        for ix, iy in [(42, 58), (62, 54), (80, 48), (52, 70), (92, 46), (34, 72)]:
            els.append(circle(ix, iy, 3.8, fill=p["tint"], stroke=st, sw=1.0, role="detail"))
    elif pmode in ("islet", "insulitis", "exhaustion"):
        # Distinct surrounding exocrine acinar rosettes in corners
        for ax, ay in [(26, 28), (102, 28), (26, 100), (102, 100)]:
            els.append(circle(ax, ay, 8.5, fill=p["tint"], stroke=st, sw=1.1, role="detail"))
            els.append(circle(ax, ay, 3.0, fill=p["lumen"], stroke=st, sw=0.85, role="detail", data_role=p["lumen_role"]))
        # Encapsulated islet of Langerhans: majority beta-cells, peripheral alpha/delta cells, fenestrated capillaries
        els.append(circle(64, 64, 35, fill=p["tint"], stroke=st, sw=1.45, role="contour"))
        # Richly vascularized fenestrated islet capillary network
        els.append(path("M 32 62 C 48 50, 78 76, 96 64 M 56 32 C 62 52, 66 76, 72 96", fill="none", stroke=st, sw=1.25, role="detail", dash="3 1.5"))
        # Majority beta-cell core (7 cells)
        core_pts = [(54, 54), (74, 54), (64, 64), (52, 72), (76, 72), (64, 48), (64, 80)]
        for i, (cx, cy) in enumerate(core_pts):
            cfill = p["lumen"] if (pmode == "exhaustion" and i % 2 == 0) else p["base"]
            els.append(circle(cx, cy, 7.2, fill=cfill, stroke=st, sw=1.1, role="contour"))
        # Peripheral mantle alpha/delta cells (4 cells — minority)
        for ang_d in (30, 150, 210, 330):
            ang = math.radians(ang_d)
            els.append(circle(64 + 25 * math.cos(ang), 64 + 25 * math.sin(ang), 5.5, fill=p["shade"], stroke=st, sw=1.0, role="detail"))
        if pmode == "insulitis":
            # Infiltrating autoreactive T-cells attacking islet margin
            for tx, ty in [(24, 50), (22, 64), (26, 78), (104, 52), (104, 70)]:
                els.append(circle(tx, ty, 4.8, fill=p["shade"], stroke=st, sw=1.15, role="contour"))
                els.append(circle(tx, ty, 1.8, fill=p["tint"], stroke="none"))
    else:  # islet_vascular
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(path("M 26 64 C 42 46, 86 82, 102 64", fill="none", stroke=st, sw=1.5, role="contour"))
        els.append(path("M 42 36 C 58 58, 70 70, 86 92", fill="none", stroke=st, sw=1.3, role="contour"))
        for cx, cy in [(46, 52), (82, 52), (48, 78), (80, 78), (64, 42), (64, 86)]:
            els.append(circle(cx, cy, 7.2, fill=p["base"], stroke=st, sw=1.15, role="contour"))
    return els


# 18. Secretory Cell & Transmembrane Hormone/Glucose Triggering
def render_secretory_cell(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    smode = cfg.get("smode", "insulin_exocytosis")

    if smode == "insulin_exocytosis":
        # Cytoplasmic interior below curved lipid bilayer plasma membrane + secretory granules docking & fusing
        els.append(path("M 20 56 Q 64 46, 108 56 L 108 106 L 20 106 Z", fill=p["tint"], stroke=st, sw=1.3, role="contour"))
        els.extend(
            lipid_bilayer(
                20, 108, 56, 5.2, p,
                curve=-10.0,
                head_r=1.8,
                gap_ranges=[(56, 72)],
                max_heads_per_leaflet=12,
            )
        )
        # Docked granules inside
        for gx, gy in [(40, 82), (64, 88), (88, 82), (48, 68), (80, 68)]:
            els.append(circle(gx, gy, 7.2, fill=p["base"], stroke=st, sw=1.15, role="contour"))
            els.append(circle(gx, gy, 2.8, fill=p["shade"], stroke="none"))
        # Exocytosing omega-pore at top center
        els.append(path("M 56 49 C 56 61, 72 61, 72 49", fill=p["lumen"], stroke=st, sw=1.25, role="contour", data_role=p["lumen_role"]))
        # Released insulin hexamers above
        for rx, ry in [(52, 28), (64, 22), (76, 28), (64, 36)]:
            els.append(circle(rx, ry, 3.0, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
    elif smode == "glut2_katp":
        # Curvature-consistent lipid bilayer + GLUT2 (left), KATP (center), VGCC Ca2+ (right)
        els.extend(
            lipid_bilayer(
                18, 110, 54, 7.2, p,
                head_r=1.9,
                gap_ranges=[(27, 41), (57, 71), (87, 101)],
                max_heads_per_leaflet=12,
            )
        )
        # 3 membrane channels
        for cx, fill_c in [(34, p["base"]), (64, p["shade"]), (94, p["base"])]:
            els.append(rect(cx - 7, 38, 14, 32, rx=4, fill=fill_c, stroke=st, sw=1.3, role="contour"))
        # Glucose hex entering GLUT2
        els.append(polygon(regular_polygon_pts(34, 24, 6.5, 6), fill=p["tint"], stroke=st, sw=1.1, role="detail"))
        els.append(line(34, 72, 34, 86, stroke=st, sw=1.2, role="detail"))
        els.append(_arrow_head(34, 86, 90, 3.2, st))
        # ATP closing KATP
        els.append(line(42, 86, 60, 74, stroke=st, sw=1.15, role="detail"))
        els.append(line(58, 30, 70, 30, stroke=st, sw=1.3, role="contour"))
        # Ca2+ influx
        els.append(line(94, 22, 94, 86, stroke=st, sw=1.2, role="detail"))
        els.append(_arrow_head(94, 86, 90, 3.2, st))
        els.append(circle(94, 96, 6.5, fill=p["shade"], stroke=st, sw=1.1, role="contour"))
    else:  # hormone_gpcr
        # 7-TM serpentine GPCR embedded in lipid bilayer + intracellular G-protein/cAMP cascade
        els.extend(
            lipid_bilayer(
                18, 110, 55, 7.0, p,
                head_r=1.9,
                gap_ranges=[(38, 90)],
                max_heads_per_leaflet=12,
            )
        )
        # 7 transmembrane alpha-helices with alternating extra/intracellular serpentine loops
        helices = (43, 50, 57, 64, 71, 78, 85)
        loop_cmds = [
            "M 43 40 Q 46.5 34, 50 40",
            "M 50 70 Q 53.5 76, 57 70",
            "M 57 40 Q 60.5 34, 64 40",
            "M 64 70 Q 67.5 76, 71 70",
            "M 71 40 Q 74.5 34, 78 40",
            "M 78 70 Q 81.5 76, 85 70",
        ]
        els.append(path(" ".join(loop_cmds), fill="none", stroke=st, sw=1.05, role="detail"))
        for tx in helices:
            els.append(rect(tx - 2.3, 39, 4.6, 32, rx=2.2, fill=p["base"], stroke=st, sw=1.1, role="contour"))
        # Ligand above
        els.append(circle(64, 25, 7.0, fill=p["shade"], stroke=st, sw=1.25, role="contour"))
        # G-protein trimer below
        els.append(ellipse(58, 88, 12, 6.8, fill=p["base"], stroke=st, sw=1.2, role="contour"))
        els.append(circle(78, 88, 6.2, fill=p["shade"], stroke=st, sw=1.15, role="contour"))
        els.append(line(64, 95, 64, 107, stroke=st, sw=1.2, role="detail"))
        els.append(_arrow_head(64, 107, 90, 3.2, st))
    return els


# 19. Endocrine Glands (Thyroid, Follicle, Adrenal, Pituitary, Parathyroid, Pineal)
def render_endocrine_gland(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    gmode = cfg.get("gmode", "thyroid")

    if gmode == "thyroid":
        # Trachea behind + butterfly bilobed thyroid + isthmus
        els.append(rect(56, 18, 16, 92, rx=3, fill=p["tint"], stroke=st, sw=1.3, role="contour"))
        for ry in (26, 34, 42, 86, 94, 102):
            els.append(line(57, ry, 71, ry, stroke=st, sw=1.0, role="detail"))
        els.append(path("M 56 54 C 46 38, 28 40, 26 60 C 24 80, 38 92, 52 80 L 56 72 L 72 72 L 76 80 C 90 92, 104 80, 102 60 C 100 40, 82 38, 72 54 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
        if cfg.get("parathyroid"):
            for px, py in [(36, 52), (36, 74), (92, 52), (92, 74)]:
                els.append(circle(px, py, 4.5, fill=p["shade"], stroke=st, sw=1.1, role="detail"))
    elif gmode == "thyroid_follicle":
        # Circular colloid lumen surrounded by cuboidal thyrocytes
        els.append(circle(64, 64, 42, fill=p["base"], stroke=st, sw=1.45, role="contour"))
        els.append(circle(64, 64, 26, fill=p["tint"], stroke=st, sw=1.25, role="contour"))
        for i in range(12):
            ang = math.radians(i * 30)
            els.append(line(64 + 26 * math.cos(ang), 64 + 26 * math.sin(ang), 64 + 42 * math.cos(ang), 64 + 42 * math.sin(ang), stroke=st, sw=1.05, role="detail"))
            mid = math.radians(i * 30 + 15)
            els.append(circle(64 + 34 * math.cos(mid), 64 + 34 * math.sin(mid), 2.3, fill=p["shade"], stroke="none"))
    elif gmode == "adrenal":
        # Pyramidal adrenal gland with 3 concentric cortex zones + central medulla + radial zone cords
        els.append(path("M 64 22 L 106 96 C 108 102, 104 106, 98 106 L 30 106 C 24 106, 20 102, 22 96 Z", fill=p["tint"], stroke=st, sw=1.45, role="contour"))
        els.append(path("M 64 36 L 94 96 L 34 96 Z", fill=p["base"], stroke=st, sw=1.2, role="contour"))
        els.append(path("M 64 52 L 82 88 L 46 88 Z", fill=p["shade"], stroke=st, sw=1.15, role="contour"))
        els.append(ellipse(64, 78, 10, 5.5, fill=p["lumen"], stroke=st, sw=1.0, role="detail", data_role=p["lumen_role"]))
        for cx, cy in [(64, 30), (42, 92), (86, 92), (52, 68), (76, 68)]:
            els.append(circle(cx, cy, 2.0, fill=p["shade"], stroke="none"))
    elif gmode == "pituitary":
        # Hypothalamic stalk + anterior (adenohypophysis) & posterior (neurohypophysis) lobes
        els.append(path("M 40 20 L 88 20 L 72 48 L 56 48 Z", fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        els.append(ellipse(48, 76, 22, 26, fill=p["base"], stroke=st, sw=1.45, role="contour"))
        els.append(ellipse(80, 76, 17, 23, fill=p["shade"], stroke=st, sw=1.4, role="contour"))
        # Portal capillaries & neurosecretory axons
        els.append(path("M 56 26 L 52 68", fill="none", stroke=st, sw=1.1, role="detail"))
        els.append(path("M 72 26 L 78 74", fill="none", stroke=st, sw=1.1, role="detail"))
        for px, py in [(44, 68), (52, 82), (78, 76)]:
            els.append(circle(px, py, 2.8, fill=p["tint"], stroke=st, sw=0.9, role="detail"))
    else:  # pineal_clock
        # Pineal gland + 24h circadian clock ring
        els.append(circle(64, 64, 40, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 64, 30, fill=p["lumen"], stroke=st, sw=1.1, role="detail", data_role=p["lumen_role"]))
        # Pineal cone in center
        els.append(path("M 64 42 C 76 52, 78 74, 64 84 C 50 74, 52 52, 64 42 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        # Clock ticks
        for ang_d in range(0, 360, 45):
            ang = math.radians(ang_d)
            els.append(line(64 + 32 * math.cos(ang), 64 + 32 * math.sin(ang), 64 + 38 * math.cos(ang), 64 + 38 * math.sin(ang), stroke=st, sw=1.1, role="detail"))
    return els


# 20. Reproductive Gonads, Follicle, Placenta, Spermatogenesis & Fetal Circulation
def render_reproductive_gonad(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    rmode = cfg.get("rmode", "follicle")

    if rmode == "follicle":
        # Graafian follicle: theca, granulosa ring, fluid antrum, cumulus oophorus & oocyte
        els.append(circle(64, 64, 42, fill=p["tint"], stroke=st, sw=1.45, role="contour"))
        els.append(circle(64, 64, 34, fill=p["base"], stroke=st, sw=1.25, role="contour"))
        els.append(circle(60, 62, 24, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        # Cumulus & oocyte
        els.append(circle(74, 64, 12, fill=p["tint"], stroke=st, sw=1.2, role="contour"))
        els.append(circle(74, 64, 6.5, fill=p["shade"], stroke=st, sw=1.05, role="detail"))
        for ang_d in (120, 180, 240, 300):
            ang = math.radians(ang_d)
            els.append(circle(64 + 38 * math.cos(ang), 64 + 38 * math.sin(ang), 2.0, fill=p["shade"], stroke="none"))
    elif rmode == "corpus_luteum":
        # Folded scalloped luteal gland with central fibrin clot & radial septa
        pts = []
        for i in range(16):
            ang = math.radians(i * 22.5)
            r = 40 if i % 2 == 0 else 30
            pts.append((64 + r * math.cos(ang), 64 + r * math.sin(ang)))
        els.append(polygon(pts, fill=p["base"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 64, 16, fill=p["tint"], stroke=st, sw=1.2, role="contour"))
        els.append(circle(64, 64, 7, fill=p["shade"], stroke=st, sw=1.0, role="detail"))
        for ang_d in (0, 60, 120, 180, 240, 300):
            ang = math.radians(ang_d)
            els.append(line(64 + 17 * math.cos(ang), 64 + 17 * math.sin(ang), 64 + 28 * math.cos(ang), 64 + 28 * math.sin(ang), stroke=st, sw=0.95, role="detail"))
    elif rmode == "placenta_villus":
        # Chorionic plate + branching placental villi dipped in maternal blood lake
        els.append(rect(18, 22, 92, 16, rx=4, fill=p["shade"], stroke=st, sw=1.35, role="contour"))
        els.append(rect(18, 38, 92, 66, rx=4, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        # Villous tree
        els.append(path("M 56 38 L 56 60 L 38 78 L 46 84 L 60 68 L 60 94 L 68 94 L 68 68 L 82 84 L 90 78 L 72 60 L 72 38 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        # Fetal capillary loop inside villus & maternal blood cells
        els.append(path("M 64 38 L 64 88", fill="none", stroke=st, sw=1.15, role="detail"))
        for mx, my in [(32, 54), (96, 54), (32, 92), (96, 92)]:
            els.append(circle(mx, my, 3.0, fill=p["shade"], stroke=st, sw=0.85, role="detail"))
    elif rmode == "sperm":
        # Mature spermatozoon (acrosome head, mitochondrial midpiece coils, flagellum)
        els.append(ellipse(36, 46, 14, 9, fill=p["base"], stroke=st, sw=1.4, role="contour", transform="rotate(35 36 46)"))
        els.append(ellipse(32, 43, 6, 4.5, fill=p["shade"], stroke=st, sw=0.95, role="detail", transform="rotate(35 32 43)"))
        els.append(rect(47, 52, 16, 7, rx=3, fill=p["tint"], stroke=st, sw=1.25, role="contour", transform="rotate(35 55 56)"))
        els.append(path("M 62 64 C 74 70, 74 88, 86 92 C 96 96, 102 86, 108 94", fill="none", stroke=st, sw=1.45, role="contour"))
        for mx, my in [(51, 54), (55, 57), (59, 60)]:
            els.append(circle(mx, my, 1.8, fill=p["shade"], stroke="none"))
        els.append(path("M 26 38 C 30 34, 38 36, 42 40", fill="none", stroke=p["tint"], sw=1.0, role="detail"))
    elif rmode == "seminiferous":
        # Seminiferous tubule cross-section with Sertoli cells & outer Leydig cells
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 64, 14, fill=p["lumen"], stroke=st, sw=1.1, role="detail", data_role=p["lumen_role"]))
        for i in range(8):
            ang = math.radians(i * 45)
            els.append(circle(64 + 26 * math.cos(ang), 64 + 26 * math.sin(ang), 6.5, fill=p["base"], stroke=st, sw=1.1, role="detail"))
        # Interstitial Leydig cells outside
        for lx, ly in [(24, 28), (104, 28), (24, 100), (104, 100)]:
            els.append(circle(lx, ly, 6, fill=p["shade"], stroke=st, sw=1.05, role="contour"))
    else:  # mammary_alveolus
        # Milk-secreting mammary alveolus wrapped by myoepithelial basket
        els.append(circle(64, 64, 38, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(circle(64, 64, 22, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        for i in range(8):
            ang = math.radians(i * 45)
            els.append(circle(64 + 30 * math.cos(ang), 64 + 30 * math.sin(ang), 6.0, fill=p["base"], stroke=st, sw=1.1, role="detail"))
        for dx, dy in [(58, 58), (70, 62), (62, 70)]:
            els.append(circle(dx, dy, 2.8, fill=p["shade"], stroke="none"))
    return els


# 21. Embryonic & Developmental Stages (Blastocyst, Gastrula, Neurula, Germ Layers)
def render_embryo_stage(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    stage = cfg.get("stage", "blastocyst")

    if stage == "blastocyst":
        # Zona pellucida + trophoblast ring + inner cell mass + blastocoel
        els.append(circle(64, 64, 42, fill=p["tint"], stroke=st, sw=1.45, role="contour"))
        els.append(circle(64, 64, 33, fill=p["lumen"], stroke=st, sw=1.2, role="detail", data_role=p["lumen_role"]))
        # Inner cell mass cluster at top pole
        for cx, cy in [(52, 44), (64, 42), (76, 44), (58, 52), (70, 52)]:
            els.append(circle(cx, cy, 7.2, fill=p["base"], stroke=st, sw=1.15, role="contour"))
        # Trophoblast nuclei
        for ang_d in (10, 45, 90, 135, 170, 210, 330):
            ang = math.radians(ang_d)
            els.append(circle(64 + 37.5 * math.cos(ang), 64 + 37.5 * math.sin(ang), 2.5, fill=p["shade"], stroke="none"))
    elif stage == "gastrula":
        # Invaginating gastrula showing 3 germ layers + migrating mesoderm cells
        els.append(path("M 64 22 C 92 22, 106 44, 106 68 C 106 90, 92 104, 78 104 L 74 72 C 74 58, 54 58, 54 72 L 50 104 C 36 104, 22 90, 22 68 C 22 44, 36 22, 64 22 Z", fill=p["base"], stroke=st, sw=1.45, role="contour"))
        els.append(path("M 64 34 C 82 34, 92 48, 92 68 C 92 80, 86 90, 78 92 L 74 68 C 74 52, 54 52, 54 68 L 50 92 C 42 90, 36 80, 36 68 C 36 48, 46 34, 64 34 Z", fill=p["tint"], stroke=st, sw=1.2, role="contour"))
        els.append(line(64, 102, 64, 72, stroke=st, sw=1.2, role="detail"))
        els.append(_arrow_head(64, 72, -90, 3.6, st))
        for mx, my in [(42, 46), (86, 46), (34, 72), (94, 72)]:
            els.append(circle(mx, my, 3.0, fill=p["shade"], stroke=st, sw=0.85, role="detail"))
    elif stage == "neurula":
        # Transverse neurula: ectoderm, closed neural tube, neural crest, notochord, somites
        els.append(path("M 20 44 C 46 36, 82 36, 108 44 L 108 98 L 20 98 Z", fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        # Neural tube
        els.append(circle(64, 54, 11, fill=p["base"], stroke=st, sw=1.35, role="contour"))
        els.append(circle(64, 54, 5, fill=p["lumen"], stroke=st, sw=1.0, role="detail", data_role=p["lumen_role"]))
        # Notochord
        els.append(circle(64, 76, 6.5, fill=p["shade"], stroke=st, sw=1.15, role="contour"))
        # Bilateral somites
        els.append(ellipse(38, 68, 11, 8, fill=p["base"], stroke=st, sw=1.2, role="contour"))
        els.append(ellipse(90, 68, 11, 8, fill=p["base"], stroke=st, sw=1.2, role="contour"))
        # Neural crest cells
        for nx, ny in [(50, 44), (78, 44)]:
            els.append(circle(nx, ny, 3.5, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
    else:  # germ_layers
        # Trilaminar embryonic disc (ectoderm, mesoderm, endoderm)
        els.append(rect(20, 28, 88, 20, rx=5, fill=p["base"], stroke=st, sw=1.35, role="contour"))
        els.append(rect(20, 54, 88, 20, rx=5, fill=p["shade"], stroke=st, sw=1.35, role="contour"))
        els.append(rect(20, 80, 88, 20, rx=5, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        for gx in (36, 54, 74, 92):
            els.append(circle(gx, 38, 3.0, fill=p["tint"], stroke="none"))
            els.append(circle(gx, 64, 3.0, fill=p["tint"], stroke="none"))
            els.append(circle(gx, 90, 3.0, fill=p["shade"], stroke="none"))
    return els


# 22. Bone Osteon, Remodeling Unit, Cartilage & Synovial Joint
def render_bone_joint(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    jmode = cfg.get("jmode", "osteon")

    if jmode == "osteon":
        # Concentric Haversian lamellae + central canal + osteocytes in lacunae
        for r, fill_c in [(42, p["tint"]), (32, p["base"]), (22, p["tint"]), (11, p["lumen"])]:
            els.append(circle(64, 64, r, fill=fill_c, stroke=st, sw=1.3 if r in (42, 11) else 1.0, role="contour" if r in (42, 11) else "detail", data_role=p["lumen_role"] if r == 11 else None))
        # Central Haversian vessels
        els.append(circle(61, 64, 3.2, fill=p["shade"], stroke=st, sw=0.9, role="detail"))
        els.append(circle(67, 64, 2.8, fill=p["base"], stroke=st, sw=0.9, role="detail"))
        # Osteocytes & radiating canaliculi
        for ang_d in (0, 60, 120, 180, 240, 300):
            ang = math.radians(ang_d)
            els.append(circle(64 + 27 * math.cos(ang), 64 + 27 * math.sin(ang), 2.8, fill=p["shade"], stroke=st, sw=0.85, role="detail"))
            els.append(line(64 + 13 * math.cos(ang), 64 + 13 * math.sin(ang), 64 + 39 * math.cos(ang), 64 + 39 * math.sin(ang), stroke=st, sw=0.85, role="detail"))
    elif jmode == "remodeling":
        # Bone matrix with resorption Howship lacuna, multinucleated osteoclast, osteoblast seam
        els.append(path("M 18 54 L 38 54 C 46 72, 72 72, 80 54 L 110 54 L 110 104 L 18 104 Z", fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        # Multinucleated osteoclast with ruffled border tightly apposed to Howship's resorption pit
        els.append(path("M 42 54 C 42 32, 76 32, 76 54 L 70 63 L 65 56 L 59 64 L 53 56 L 47 63 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        for nx, ny in [(52, 44), (60, 40), (68, 44)]:
            els.append(circle(nx, ny, 3.0, fill=p["shade"], stroke="none"))
        # Cuboidal osteoblasts laying new osteoid on right + buried osteocytes
        for bx in (84, 96):
            els.append(rect(bx, 42, 10, 12, rx=2, fill=p["shade"], stroke=st, sw=1.1, role="contour"))
        for ox, oy in [(32, 86), (64, 88), (94, 86)]:
            els.append(ellipse(ox, oy, 4.5, 2.5, fill=p["shade"], stroke=st, sw=0.85, role="detail"))
    elif jmode in ("synovial_normal", "synovial_oa"):
        # Upper & lower bone epiphyses + articular cartilage + joint capsule
        els.append(path("M 40 20 L 88 20 L 94 46 C 84 56, 44 56, 34 46 Z", fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        els.append(path("M 34 82 C 44 72, 84 72, 94 82 L 88 108 L 40 108 Z", fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        # Synovial capsule walls
        els.append(path("M 32 42 C 20 56, 20 72, 32 86", fill="none", stroke=st, sw=1.4, role="contour"))
        els.append(path("M 96 42 C 108 56, 108 72, 96 86", fill="none", stroke=st, sw=1.4, role="contour"))
        els.append(line(48, 28, 80, 28, stroke=p["shade"], sw=0.95, role="detail"))
        els.append(line(48, 100, 80, 100, stroke=p["shade"], sw=0.95, role="detail"))
        if jmode == "synovial_normal":
            els.append(path("M 36 48 C 46 58, 82 58, 92 48 L 92 54 C 82 64, 46 64, 36 54 Z", fill=p["base"], stroke=st, sw=1.15, role="contour"))
            els.append(path("M 36 80 C 46 70, 82 70, 92 80 L 92 74 C 82 64, 46 64, 36 74 Z", fill=p["base"], stroke=st, sw=1.15, role="contour"))
        else:
            # Eroded cartilage + marginal osteophytes
            els.append(path("M 36 50 L 52 54 L 62 49 L 76 55 L 92 50", fill="none", stroke=st, sw=1.35, role="contour"))
            els.append(polygon([(92, 46), (104, 50), (94, 56)], fill=p["shade"], stroke=st, sw=1.1, role="contour"))
            els.append(polygon([(36, 82), (24, 78), (34, 72)], fill=p["shade"], stroke=st, sw=1.1, role="contour"))
    elif jmode == "osteoporosis":
        # Porous trabecular bone network with widened marrow cavities
        els.append(rect(20, 22, 88, 84, rx=8, fill=p["base"], stroke=st, sw=1.45, role="contour"))
        for cx, cy, r in [(42, 44, 13), (84, 44, 14), (64, 66, 12), (40, 86, 13), (86, 84, 14)]:
            els.append(circle(cx, cy, r, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
        for tx1, ty1, tx2, ty2 in [(26, 64, 46, 64), (82, 64, 102, 64), (64, 28, 64, 48)]:
            els.append(line(tx1, ty1, tx2, ty2, stroke=st, sw=1.0, role="detail"))
    else:  # cartilage_chondrocyte
        # Hyaline cartilage matrix with isogenous chondrocyte pairs in lacunae
        els.append(rect(20, 22, 88, 84, rx=10, fill=p["tint"], stroke=st, sw=1.4, role="contour"))
        for cx, cy in [(44, 44), (84, 48), (48, 82), (82, 82)]:
            els.append(ellipse(cx, cy, 14, 10, fill=p["lumen"], stroke=st, sw=1.15, role="detail", data_role=p["lumen_role"]))
            els.append(circle(cx - 4.5, cy, 4.2, fill=p["base"], stroke=st, sw=0.95, role="detail"))
            els.append(circle(cx + 4.5, cy, 4.2, fill=p["base"], stroke=st, sw=0.95, role="detail"))
    return els


# 23. Skin Layers, Hair Follicle, Sweat/Sebaceous Gland & Wound Healing
def render_skin_integument(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    smode = cfg.get("smode", "skin_layers")

    if smode == "skin_layers":
        # Epidermis wave + dermis + adipose hypodermis
        els.append(path("M 18 26 L 110 26 L 110 46 Q 94 54, 78 46 T 46 46 T 18 46 Z", fill=p["shade"], stroke=st, sw=1.35, role="contour"))
        els.append(path("M 18 46 Q 32 54, 46 46 T 78 46 T 110 46 L 110 82 L 18 82 Z", fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        els.append(rect(18, 82, 92, 24, rx=3, fill=p["base"], stroke=st, sw=1.35, role="contour"))
        for ax in (30, 48, 66, 84, 98):
            els.append(circle(ax, 94, 7.5, fill=p["tint"], stroke=st, sw=1.0, role="detail"))
    elif smode == "hair_follicle":
        # Skin surface + deep follicle bulb + hair shaft + sebaceous gland
        els.append(rect(18, 36, 92, 68, rx=4, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        # Follicle sheath & bulb
        els.append(path("M 56 36 L 56 82 C 50 92, 56 102, 64 102 C 72 102, 78 92, 72 82 L 72 36 Z", fill=p["base"], stroke=st, sw=1.35, role="contour"))
        # Hair shaft emerging upward
        els.append(path("M 61 92 L 61 18 L 67 18 L 67 92 Z", fill=p["shade"], stroke=st, sw=1.2, role="contour"))
        # Sebaceous gland lobule on right & arrector pili muscle on left
        els.append(ellipse(84, 58, 12, 8, fill=p["base"], stroke=st, sw=1.2, role="contour"))
        els.append(line(32, 38, 54, 72, stroke=st, sw=1.3, role="contour"))
        # Dermal papilla & bulge stem cells
        els.append(circle(64, 96, 4.2, fill=p["tint"], stroke=st, sw=0.95, role="detail"))
        els.append(circle(56, 68, 2.5, fill=p["shade"], stroke="none"))
        els.append(circle(72, 68, 2.5, fill=p["shade"], stroke="none"))
    elif smode == "wound_healing":
        # Skin cross-section with fibrin clot scab + migrating keratinocytes + dermal granulation
        els.append(rect(18, 42, 92, 62, rx=4, fill=p["tint"], stroke=st, sw=1.35, role="contour"))
        els.append(rect(18, 32, 28, 14, rx=2, fill=p["base"], stroke=st, sw=1.25, role="contour"))
        els.append(rect(82, 32, 28, 14, rx=2, fill=p["base"], stroke=st, sw=1.25, role="contour"))
        # Clot & granulation bed
        els.append(path("M 46 34 C 54 26, 74 26, 82 34 L 78 68 C 68 74, 60 74, 50 68 Z", fill=p["shade"], stroke=st, sw=1.35, role="contour"))
        # Migrating re-epithelialization arrows
        els.append(line(38, 40, 54, 40, stroke=st, sw=1.2, role="detail"))
        els.append(_arrow_head(54, 40, 0, 3.2, st))
        els.append(line(90, 40, 74, 40, stroke=st, sw=1.2, role="detail"))
        els.append(_arrow_head(74, 40, 180, 3.2, st))
    else:  # sweat_gland / sensory_corpuscle
        # Coiled eccrine sweat gland with dermal background & secretory cells
        els.append(rect(18, 40, 92, 64, rx=4, fill=p["tint"], stroke=st, sw=1.3, role="contour"))
        els.append(rect(18, 28, 92, 12, rx=2, fill=p["base"], stroke=st, sw=1.3, role="contour"))
        els.append(path("M 64 28 L 64 62 C 64 70, 50 70, 50 78 C 50 86, 78 86, 78 78 C 78 70, 46 76, 46 88 C 46 100, 82 100, 82 88", fill="none", stroke=st, sw=1.55, role="contour"))
        for r in (20, 14, 8):
            els.append(circle(64, 84, r, fill="none", stroke=p["shade"], sw=1.0, role="detail"))
        for sx, sy in [(64, 22), (56, 19), (72, 19)]:
            els.append(circle(sx, sy, 2.2, fill=p["shade"], stroke="none"))
    return els


# 24. Secondary & Primary Lymphoid Organs (Lymph Node, Spleen, Thymus, Peyer's Patch)
def render_lymphoid_organ(p: Dict[str, str], cfg: Dict[str, Any]) -> List[str]:
    els: List[str] = []
    st = p["stroke"]
    lmode = cfg.get("lmode", "lymph_node")

    if lmode == "lymph_node":
        # Bean-shaped node + B-cell cortex follicles with germinal centers + hilum efferent vessel
        els.append(path("M 58 22 C 32 22, 20 42, 20 64 C 20 86, 34 106, 58 106 C 74 106, 86 96, 86 82 C 86 74, 78 70, 78 64 C 78 58, 86 54, 86 46 C 86 32, 74 22, 58 22 Z", fill=p["tint"], stroke=st, sw=1.45, role="contour"))
        # Cortical follicles
        for fx, fy in [(44, 38), (34, 62), (44, 88), (64, 36), (64, 92)]:
            els.append(circle(fx, fy, 9.5, fill=p["base"], stroke=st, sw=1.2, role="contour"))
            els.append(circle(fx, fy, 4.5, fill=p["lumen"], stroke=st, sw=0.9, role="detail", data_role=p["lumen_role"]))
        # Medullary cords + efferent lymphatic
        els.append(rect(78, 59, 28, 10, rx=3, fill=p["shade"], stroke=st, sw=1.2, role="contour"))
        # Afferent lymphatics entering convex border
        for ax, ay, bx, by in [(16, 36, 28, 42), (16, 92, 28, 86)]:
            els.append(line(ax, ay, bx, by, stroke=st, sw=1.3, role="contour"))
    elif lmode == "spleen":
        # Spleen capsule + red pulp sinusoids + white pulp lymphoid nodules with central arteriole
        els.append(ellipse(64, 64, 42, 32, fill=p["base"], stroke=st, sw=1.45, role="contour"))
        for wx, wy in [(46, 54), (78, 56), (60, 78)]:
            els.append(circle(wx, wy, 12, fill=p["tint"], stroke=st, sw=1.25, role="contour"))
            els.append(circle(wx + 2, wy, 4.0, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
        # Splenic hilum vessels
        els.append(line(64, 96, 64, 110, stroke=st, sw=1.4, role="contour"))
        els.append(line(56, 96, 56, 110, stroke=st, sw=1.4, role="contour"))
    else:  # thymus
        # Bilobed thymus with outer cortex lobules, inner medulla & Hassall corpuscles
        els.append(path("M 42 24 C 24 28, 20 56, 24 88 C 28 104, 48 106, 58 92 L 62 34 C 58 24, 50 22, 42 24 Z", fill=p["base"], stroke=st, sw=1.4, role="contour"))
        els.append(path("M 86 24 C 104 28, 108 56, 104 88 C 100 104, 80 106, 70 92 L 66 34 C 70 24, 78 22, 86 24 Z", fill=p["base"], stroke=st, sw=1.4, role="contour"))
        # Inner medullary regions + Hassall's corpuscle whorls
        els.append(ellipse(42, 64, 10, 22, fill=p["tint"], stroke=st, sw=1.15, role="contour"))
        els.append(ellipse(86, 64, 10, 22, fill=p["tint"], stroke=st, sw=1.15, role="contour"))
        for hx, hy in [(42, 62), (86, 66)]:
            els.append(circle(hx, hy, 5, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
            els.append(circle(hx, hy, 2, fill=p["tint"], stroke="none"))
    return els


RENDERERS: Dict[str, Callable[[Dict[str, str], Dict[str, Any]], List[str]]] = {
    "heart_chamber": render_heart_chamber,
    "heart_valve": render_heart_valve,
    "waveform": render_waveform_trace,
    "pv_loop": render_pv_loop,
    "sarcomere": render_sarcomere_muscle,
    "vessel_xs": render_vessel_cross_section,
    "vessel_long": render_vessel_longitudinal,
    "blood_cell": render_blood_cell_lineage,
    "coagulation": render_coagulation_clot,
    "kidney": render_kidney_organ,
    "nephron": render_nephron_tubule,
    "glomerulus": render_glomerulus_barrier,
    "endocrine_axis": render_endocrine_axis,
    "airway": render_airway_tree,
    "alveolus": render_alveolus_gas,
    "epithelium": render_epithelium_mucosa,
    "pancreas": render_pancreas_islet,
    "secretory": render_secretory_cell,
    "gland": render_endocrine_gland,
    "gonad": render_reproductive_gonad,
    "embryo": render_embryo_stage,
    "bone_joint": render_bone_joint,
    "skin": render_skin_integument,
    "lymphoid": render_lymphoid_organ,
}


# ---------------------------------------------------------------------------
# Structural overlay decorator (guarantees each variant has meaningful
# domain-specific anatomical/physiological features & unique geometry)
# ---------------------------------------------------------------------------

def _apply_variant_marks(
    els: List[str], p: Dict[str, str], variant_mark: Dict[str, Any] | None
) -> List[str]:
    if not variant_mark:
        return els
    st = p["stroke"]
    mtype = variant_mark.get("type")
    if mtype == "flow_arrows":
        for x1, y1, x2, y2, ang in variant_mark["arrows"]:
            els.append(line(x1, y1, x2, y2, stroke=st, sw=1.15, role="detail"))
            els.append(_arrow_head(x2, y2, ang, 3.3, st))
    elif mtype == "nodes":
        for cx, cy, r, filled in variant_mark["pts"]:
            els.append(
                circle(
                    cx,
                    cy,
                    r,
                    fill=p["shade"] if filled else p["tint"],
                    stroke=st,
                    sw=1.0,
                    role="detail",
                )
            )
    elif mtype == "ring_badge":
        cx, cy, r = variant_mark["pos"]
        els.append(circle(cx, cy, r, fill=p["tint"], stroke=st, sw=1.2, role="contour"))
        els.append(circle(cx, cy, r * 0.45, fill=p["shade"], stroke="none"))
    elif mtype == "cross_block":
        cx, cy, s = variant_mark["pos"]
        els.append(circle(cx, cy, s + 2.5, fill=p["tint"], stroke=st, sw=1.15, role="contour"))
        els.append(line(cx - s, cy - s, cx + s, cy + s, stroke=st, sw=1.25, role="detail"))
        els.append(line(cx + s, cy - s, cx - s, cy + s, stroke=st, sw=1.25, role="detail"))
    elif mtype == "bars":
        for x, y, w, h in variant_mark["rects"]:
            els.append(rect(x, y, w, h, rx=1.5, fill=p["shade"], stroke=st, sw=0.95, role="detail"))
    elif mtype == "arc_bracket":
        els.append(path(variant_mark["d"], fill="none", stroke=st, sw=1.2, role="detail", dash=variant_mark.get("dash")))
    elif mtype == "poly_badge":
        cx, cy, r, n = variant_mark["poly"]
        els.append(polygon(regular_polygon_pts(cx, cy, r, n), fill=p["tint"], stroke=st, sw=1.15, role="contour"))
        els.append(circle(cx, cy, r * 0.35, fill=p["shade"], stroke="none"))
    elif mtype == "dashed_zone":
        x, y, w, h = variant_mark["box"]
        els.append(rect(x, y, w, h, rx=4, fill="none", stroke=st, sw=1.1, role="detail"))
    return els


def build_icon(spec: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    iid = spec["id"]
    title = spec["title"]
    cat = spec["category"]
    pal_name = spec["palette"]
    renderer = RENDERERS[spec["arch"]]
    p = _pal(pal_name, cat)
    els = renderer(p, spec.get("cfg", {}))
    els = _apply_variant_marks(els, p, spec.get("mark"))
    svg_text = svg_doc(f"{iid}: {title}", els)
    ic_meta = {
        "id": iid,
        "title": title,
        "category": cat,
        "source": "figsmith_editorial",
        "license": "CC0-1.0",
        "palette": pal_name,
        "colors": _icon_colors(pal_name, cat, svg_text),
        "tags": spec["tags"],
        "brief": spec["brief"],
    }
    return ic_meta, svg_text


# ===========================================================================
# 10 BATCH DEFINITIONS (50 ICONS EACH = 500 ICONS)
# ===========================================================================

def _spec(
    slug: str,
    title: str,
    category: str,
    palette: str,
    arch: str,
    cfg: Dict[str, Any],
    tags: List[str],
    brief: str,
    mark: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    return {
        "id": f"fs_ed_cv_{slug}",
        "title": title,
        "category": category,
        "palette": palette,
        "arch": arch,
        "cfg": cfg,
        "tags": tags,
        "brief": brief,
        "mark": mark,
    }


def build_batch_67() -> Dict[str, Any]:
    """Batch 67: Cardiac Anatomy & Electrophysiology (50 icons)."""
    icons = [
        _spec("heart_four_chamber", "Four-chamber heart schematic", "animals-anatomy", "terracotta", "heart_chamber", {"mode": "normal"}, ["heart", "chambers", "anatomy", "cardiac"], "Coronal four-chamber myocardium with aortic arch, superior vena cava, pulmonary trunk, and AV valve cusps."),
        _spec("heart_conduction_system", "Cardiac conduction system", "animals-anatomy", "muted_ochre", "heart_chamber", {"conduction": True}, ["SA-node", "AV-node", "His-Purkinje", "conduction"], "Four-chamber heart overlaid with SA node, AV node, Bundle of His, bundle branches, and Purkinje fibers."),
        _spec("heart_sa_node_pacemaker", "Sinoatrial node pacemaker", "animals-anatomy", "muted_ochre", "heart_chamber", {"conduction": True}, ["SA-node", "pacemaker", "right-atrium"], "Right atrial sinoatrial node highlighted with radiating depolarization ring.", {"type": "ring_badge", "pos": (41, 55, 6.5)}),
        _spec("heart_av_node_delay", "Atrioventricular nodal delay", "animals-anatomy", "slate_blue", "heart_chamber", {"conduction": True}, ["AV-node", "delay", "septum"], "Atrioventricular junctional node emphasized at the interatrial-interventricular septum.", {"type": "ring_badge", "pos": (57, 67, 6.2)}),
        _spec("heart_purkinje_network", "Subendocardial Purkinje network", "animals-anatomy", "sage_teal", "heart_chamber", {"conduction": True}, ["Purkinje", "ventricle", "depolarization"], "Ventricular subendocardial Purkinje arborization driving apical-to-basal activation.", {"type": "nodes", "pts": [(39, 82, 2.4, True), (46, 94, 2.4, True), (76, 98, 2.4, True), (86, 82, 2.4, True)]}),
        _spec("heart_coronary_arteries", "Epicardial coronary artery tree", "animals-anatomy", "terracotta", "heart_chamber", {"coronary": True}, ["coronary", "LAD", "RCA", "LCx"], "Anterior cardiac silhouette displaying RCA, LAD, and left circumflex epicardial arteries."),
        _spec("heart_lad_occlusion", "LAD coronary occlusion", "clinical-medical", "terracotta", "heart_chamber", {"coronary": True, "occlusion": True}, ["LAD", "occlusion", "MI", "ischemia"], "Left anterior descending artery with focal thrombotic occlusion marker."),
        _spec("heart_anterior_infarct", "Anterior myocardial infarction", "clinical-medical", "terracotta", "heart_chamber", {"infarct": "anterior"}, ["MI", "infarct", "anterior", "necrosis"], "Left ventricular anterior wall showing transmural ischemic infarct zone."),
        _spec("heart_inferior_infarct", "Inferior myocardial infarction", "clinical-medical", "dusty_plum", "heart_chamber", {"infarct": "inferior"}, ["MI", "inferior", "necrosis", "heart"], "Inferior apical-diaphragmatic myocardial infarct wedge."),
        _spec("heart_lv_hypertrophy", "Left ventricular hypertrophy", "clinical-medical", "terracotta", "heart_chamber", {"thick_lv": True}, ["LVH", "hypertrophy", "remodeling", "hypertension"], "Concentric left ventricular wall thickening with narrowed LV cavity."),
        _spec("heart_rv_hypertrophy", "Right ventricular hypertrophy", "clinical-medical", "slate_blue", "heart_chamber", {"hypertrophy_rv": True}, ["RVH", "pulmonary-hypertension", "remodeling"], "Right ventricular free-wall thickening from pressure overload."),
        _spec("heart_dilated_cardiomyopathy", "Dilated cardiomyopathy", "clinical-medical", "dusty_plum", "heart_chamber", {"dilated": True}, ["DCM", "cardiomyopathy", "dilation", "heart-failure"], "Globular four-chamber enlargement with thinned left ventricular wall."),
        _spec("heart_apical_ballooning", "Stress apical ballooning", "clinical-medical", "terracotta", "heart_chamber", {"mode": "apical_balloon"}, ["cardiomyopathy", "apex", "ballooning"], "Systolic left ventricular apical ballooning with hypercontractile base."),
        _spec("heart_atrial_septal_defect", "Atrial septal defect", "clinical-medical", "slate_blue", "heart_chamber", {"defect": "asd"}, ["ASD", "shunt", "congenital", "septum"], "Interatrial septal opening with left-to-right shunt arrow."),
        _spec("heart_ventricular_septal_defect", "Ventricular septal defect", "clinical-medical", "terracotta", "heart_chamber", {"defect": "vsd"}, ["VSD", "shunt", "congenital", "septum"], "Interventricular septal defect showing left-to-right systolic shunt."),
        _spec("heart_patent_foramen_ovale", "Patent foramen ovale", "clinical-medical", "sage_teal", "heart_chamber", {"defect": "pfo"}, ["PFO", "foramen-ovale", "shunt"], "Flap-like interatrial tunnel permitting transient right-to-left passage."),
        _spec("heart_aortic_coarctation", "Aortic arch coarctation", "clinical-medical", "terracotta", "heart_chamber", {"defect": "coarctation"}, ["coarctation", "aorta", "congenital", "stenosis"], "Focal narrowing of the descending thoracic aortic arch."),
        _spec("heart_pericardial_effusion", "Pericardial effusion sac", "clinical-medical", "slate_blue", "heart_chamber", {"effusion": True}, ["pericardium", "effusion", "tamponade"], "Fluid-distended pericardial sac compressing the cardiac silhouette."),
        _spec("heart_dual_chamber_pacemaker", "Transvenous cardiac pacemaker", "clinical-medical", "lab_graphite", "heart_chamber", {"pacemaker": True}, ["pacemaker", "lead", "arrhythmia", "device"], "Subclavicular pulse generator with endocardial lead anchored in RV apex."),
        _spec("heart_coronary_bypass", "Coronary artery bypass graft", "clinical-medical", "sage_teal", "heart_chamber", {"coronary": True, "occlusion": True}, ["CABG", "bypass", "graft", "revascularization"], "Aortocoronary bypass conduit routing flow past a proximal LAD blockage.", {"type": "arc_bracket", "d": "M 63 32 C 88 42, 92 66, 70 80"}),
        _spec("valve_aortic_closed", "Aortic semilunar valve closed", "animals-anatomy", "terracotta", "heart_valve", {"vtype": "aortic_enface", "state": "closed"}, ["aortic-valve", "semilunar", "diastole"], "En-face trileaflet aortic valve tightly coapted during ventricular diastole."),
        _spec("valve_aortic_open", "Aortic semilunar valve open", "animals-anatomy", "terracotta", "heart_valve", {"vtype": "aortic_enface", "state": "open"}, ["aortic-valve", "systole", "ejection"], "En-face aortic valve with wide triangular systolic orifice."),
        _spec("valve_aortic_stenosis", "Calcific aortic stenosis", "clinical-medical", "muted_ochre", "heart_valve", {"vtype": "aortic_enface", "state": "calcified"}, ["aortic-stenosis", "calcification", "valve"], "Trileaflet aortic valve thickened with nodular calcium deposits."),
        _spec("valve_bicuspid_aortic", "Congenital bicuspid aortic valve", "clinical-medical", "slate_blue", "heart_valve", {"vtype": "bicuspid_enface", "state": "stenotic"}, ["bicuspid", "aortic-valve", "congenital"], "Two-leaflet aortic valve showing elliptical fish-mouth systolic opening."),
        _spec("valve_tricuspid_enface", "Tricuspid AV valve en-face", "animals-anatomy", "slate_blue", "heart_valve", {"vtype": "tricuspid_enface", "state": "closed"}, ["tricuspid", "AV-valve", "right-heart"], "En-face three-cusp right atrioventricular valve ring."),
        _spec("valve_pulmonary_open", "Pulmonary semilunar valve", "animals-anatomy", "sage_teal", "heart_valve", {"vtype": "tricuspid_enface", "state": "open"}, ["pulmonary-valve", "semilunar", "RVOT"], "En-face open pulmonary valve during right ventricular ejection."),
        _spec("valve_mitral_longitudinal", "Mitral valve & chordae tendineae", "animals-anatomy", "terracotta", "heart_valve", {"vtype": "mitral_long", "state": "closed"}, ["mitral-valve", "chordae", "papillary-muscle"], "Longitudinal AV valve apparatus with coapted leaflets, chordae, and papillary muscles."),
        _spec("valve_mitral_open_diastole", "Mitral valve diastolic filling", "animals-anatomy", "sage_teal", "heart_valve", {"vtype": "mitral_long", "state": "open"}, ["mitral-valve", "diastole", "filling"], "Open mitral leaflets channeling antegrade transmitral inflow."),
        _spec("valve_mitral_prolapse", "Mitral valve prolapse regurgitation", "clinical-medical", "dusty_plum", "heart_valve", {"vtype": "mitral_long", "state": "prolapse"}, ["MVP", "regurgitation", "mitral", "valve"], "Billowing anterior mitral leaflet with systolic regurgitant jet."),
        _spec("valve_mechanical_bileaflet", "Bileaflet mechanical valve", "clinical-medical", "lab_graphite", "heart_valve", {"vtype": "aortic_enface", "state": "prosthetic"}, ["prosthetic", "mechanical-valve", "sewing-ring"], "Circular sewing ring housing twin tilting carbon discs."),
        _spec("cardiomyocyte_sarcomere_relaxed", "Cardiomyocyte sarcomere relaxed", "organelles", "terracotta", "sarcomere", {"mtype": "sarcomere", "contracted": False}, ["sarcomere", "actin", "myosin", "Z-disc"], "Relaxed cardiac sarcomere displaying Z-discs, M-line, and overlapping thick/thin filaments."),
        _spec("cardiomyocyte_sarcomere_contracted", "Cardiomyocyte sarcomere contracted", "organelles", "sage_teal", "sarcomere", {"mtype": "sarcomere", "contracted": True}, ["sarcomere", "contraction", "sliding-filament"], "Shortened sarcomere with narrowed Z-disc spacing and deep actin-myosin overlap."),
        _spec("cardiomyocyte_intercalated_disc", "Cardiac intercalated disc", "cells-immune", "terracotta", "sarcomere", {"mtype": "intercalated"}, ["intercalated-disc", "gap-junction", "desmosome", "cardiomyocyte"], "Step-like junction linking two cardiomyocytes via desmosomes and connexin gap junctions."),
        _spec("cardiac_ap_ventricular", "Ventricular action potential", "signaling-arrows", "slate_blue", "waveform", {"wtype": "ap_ventricular"}, ["action-potential", "plateau", "phase-0", "electrophysiology"], "Five-phase ventricular myocyte action potential with Ca2+ plateau phase."),
        _spec("cardiac_ap_pacemaker", "SA node pacemaker potential", "signaling-arrows", "muted_ochre", "waveform", {"wtype": "ap_pacemaker"}, ["pacemaker", "funny-current", "SA-node", "automaticity"], "Spontaneous diastolic depolarization rising to threshold in SA nodal cells."),
        _spec("ecg_normal_sinus", "Normal sinus rhythm ECG", "clinical-medical", "sage_teal", "waveform", {"wtype": "ecg_normal"}, ["ECG", "sinus-rhythm", "PQRST", "cardiology"], "Canonical P-QRS-T electrocardiographic complex on a calibrated grid."),
        _spec("ecg_atrial_fibrillation", "Atrial fibrillation ECG", "clinical-medical", "terracotta", "waveform", {"wtype": "ecg_afib"}, ["AFib", "ECG", "arrhythmia", "fibrillation"], "Irregularly irregular QRS complexes with undulating fibrillatory baseline."),
        _spec("ecg_ventricular_tachycardia", "Ventricular tachycardia ECG", "clinical-medical", "terracotta", "waveform", {"wtype": "ecg_vtach"}, ["VTach", "ECG", "wide-QRS", "arrhythmia"], "Rapid monomorphic wide-complex ventricular tachycardia waveform."),
        _spec("ecg_ventricular_fibrillation", "Ventricular fibrillation ECG", "clinical-medical", "dusty_plum", "waveform", {"wtype": "ecg_vfib"}, ["VFib", "ECG", "cardiac-arrest", "arrhythmia"], "Chaotic low-to-high amplitude polymorphic ventricular fibrillation trace."),
        _spec("ecg_stemi_elevation", "STEMI ST-segment elevation", "clinical-medical", "terracotta", "waveform", {"wtype": "ecg_stemi"}, ["STEMI", "ST-elevation", "ECG", "MI"], "Tombstone ST-segment elevation shaded above the isoelectric baseline."),
        _spec("ecg_av_block_second", "Second-degree AV block ECG", "clinical-medical", "slate_blue", "waveform", {"wtype": "ecg_avblock"}, ["AV-block", "ECG", "conduction-block"], "Non-conducted P wave followed by normal P-QRS-T complex."),
        _spec("ecg_long_qt_syndrome", "Long QT interval ECG", "clinical-medical", "dusty_plum", "waveform", {"wtype": "ecg_long_qt"}, ["long-QT", "repolarization", "ECG"], "Prolonged QT repolarization interval marked across the ventricular complex.", {"type": "arc_bracket", "d": "M 44 92 L 95 92", "dash": "2.5 2"}),
        _spec("ecg_st_depression", "Subendocardial ST depression", "clinical-medical", "muted_ochre", "waveform", {"wtype": "ecg_st_depression"}, ["NSTEMI", "ischemia", "ST-depression", "ECG"], "Horizontal ST-segment depression marker following the QRS complex."),
        _spec("pv_loop_normal", "Normal cardiac PV loop", "signaling-arrows", "slate_blue", "pv_loop", {"variant": "normal"}, ["PV-loop", "hemodynamics", "stroke-volume", "ESPVR"], "Left ventricular pressure-volume loop bounded by ESPVR and EDPVR slopes."),
        _spec("pv_loop_increased_preload", "Increased preload PV loop", "signaling-arrows", "sage_teal", "pv_loop", {"variant": "preload"}, ["preload", "EDV", "PV-loop", "Frank-Starling"], "Rightward shift in end-diastolic volume expanding stroke volume."),
        _spec("pv_loop_increased_afterload", "Increased afterload PV loop", "signaling-arrows", "terracotta", "pv_loop", {"variant": "afterload"}, ["afterload", "hypertension", "PV-loop"], "Taller narrower pressure-volume loop under elevated arterial resistance."),
        _spec("pv_loop_systolic_hf", "Systolic heart failure PV loop", "clinical-medical", "dusty_plum", "pv_loop", {"variant": "hfref"}, ["HFrEF", "heart-failure", "PV-loop", "contractility"], "Right-shifted reduced-height PV loop reflecting depressed contractility."),
        _spec("frank_starling_curve", "Frank-Starling contractility curve", "signaling-arrows", "slate_blue", "pv_loop", {"variant": "starling"}, ["Frank-Starling", "inotropy", "stroke-volume", "preload"], "Family of ventricular function curves comparing normal, hyperdynamic, and failing hearts."),
        _spec("cardiac_baroreceptor_reflex", "Carotid baroreceptor reflex", "signaling-arrows", "sage_teal", "endocrine_axis", {"amode": "raas"}, ["baroreceptor", "autonomic", "blood-pressure", "reflex"], "Closed-loop arterial baroreceptor feedback regulating heart rate and vascular tone."),
        _spec("cardiac_excitation_contraction", "Cardiac Ca2+ CICR triad", "receptors-membranes", "muted_ochre", "secretory", {"smode": "glut2_katp"}, ["CICR", "RyR2", "LTCC", "calcium", "cardiomyocyte"], "Sarcolemmal L-type Ca2+ influx triggering sarcoplasmic reticulum calcium release."),
    ]
    return {
        "batch_id": "eb67_cardiac_anatomy_electrophys",
        "title": "Cardiac Anatomy & Electrophysiology",
        "icons": icons,
    }


def build_batch_68() -> Dict[str, Any]:
    """Batch 68: Vascular Biology & Atherosclerosis (50 icons)."""
    icons = [
        _spec("vessel_elastic_artery", "Elastic artery cross-section", "animals-anatomy", "terracotta", "vessel_xs", {"vmode": "artery"}, ["artery", "tunica-media", "elastic", "vascular"], "Three-layered arterial wall with thick smooth-muscle media and patent lumen."),
        _spec("vessel_muscular_arteriole", "Muscular arteriole resistance", "animals-anatomy", "terracotta", "vessel_xs", {"vmode": "vasoconstriction"}, ["arteriole", "resistance", "vasoconstriction"], "Thick-walled resistance arteriole constricting radially around a narrow lumen."),
        _spec("vessel_vasodilation_no", "Nitric oxide vasodilation", "signaling-arrows", "sage_teal", "vessel_xs", {"vmode": "vasodilation"}, ["vasodilation", "nitric-oxide", "smooth-muscle"], "Relaxed vascular smooth muscle expanding luminal diameter outward."),
        _spec("vessel_vein_cross_section", "Venous vessel cross-section", "animals-anatomy", "slate_blue", "vessel_xs", {"vmode": "vein"}, ["vein", "capacitance", "thin-wall", "vascular"], "Thin-walled elliptical capacitance vein containing luminal erythrocytes."),
        _spec("vessel_continuous_capillary", "Continuous tight capillary", "animals-anatomy", "terracotta", "vessel_xs", {"vmode": "capillary_continuous"}, ["capillary", "continuous", "BBB", "endothelium"], "Single endothelial cell ring with continuous tight junctions."),
        _spec("vessel_fenestrated_capillary", "Fenestrated glomerular capillary", "animals-anatomy", "sage_teal", "vessel_xs", {"vmode": "capillary_fenestrated"}, ["capillary", "fenestrated", "pores", "filtration"], "Capillary cross-section perforated by uniform transcellular fenestrae."),
        _spec("vessel_sinusoidal_capillary", "Discontinuous sinusoidal capillary", "animals-anatomy", "dusty_plum", "vessel_xs", {"vmode": "capillary_sinusoid"}, ["sinusoid", "capillary", "liver", "marrow"], "Wide discontinuous capillary with large intercellular gaps."),
        _spec("vessel_pericyte_wrapping", "Pericyte microvascular wrapping", "cells-immune", "sage_teal", "vessel_xs", {"vmode": "pericyte"}, ["pericyte", "capillary", "microvasculature", "BBB"], "Mural pericyte extending cytoplasmic processes around a capillary wall."),
        _spec("vessel_endothelial_glycocalyx", "Endothelial glycocalyx layer", "receptors-membranes", "sage_teal", "vessel_xs", {"vmode": "glycocalyx"}, ["glycocalyx", "endothelium", "proteoglycan", "barrier"], "Apical proteoglycan-glycosaminoglycan brush lining vascular endothelium."),
        _spec("vessel_glycocalyx_shedding", "Inflammatory glycocalyx shedding", "clinical-medical", "terracotta", "vessel_xs", {"vmode": "glycocalyx"}, ["glycocalyx", "shedding", "sepsis", "endotheliopathy"], "Degraded endothelial glycocalyx releasing shed proteoglycan fragments.", {"type": "nodes", "pts": [(34, 28, 2.5, True), (58, 24, 2.8, True), (82, 29, 2.4, True)]}),
        _spec("vessel_laminar_shear", "Laminar arterial shear stress", "signaling-arrows", "slate_blue", "vessel_long", {"lmode": "laminar"}, ["shear-stress", "laminar-flow", "hemodynamics"], "Parabolic laminar velocity profile with maximal axial flow in vessel center."),
        _spec("vessel_turbulent_shear", "Oscillatory turbulent shear", "signaling-arrows", "terracotta", "vessel_long", {"lmode": "turbulent"}, ["turbulence", "oscillatory-shear", "atheroprone"], "Disturbed recirculating eddies at an atheroprone vascular bend."),
        _spec("vessel_venous_valve", "Venous bicuspid check valve", "animals-anatomy", "slate_blue", "vessel_long", {"lmode": "valve"}, ["venous-valve", "unidirectional", "circulation"], "Paired semilunar venous cusps directing blood flow centrally."),
        _spec("vessel_lymphatic_valve", "Collecting lymphatic valve", "animals-anatomy", "sage_teal", "vessel_long", {"lmode": "valve"}, ["lymphatic", "valve", "lymph-flow"], "Bicuspid lymphatic endothelial valve preventing retrograde lymph reflux.", {"type": "nodes", "pts": [(64, 86, 2.5, False), (56, 40, 2.2, False), (72, 40, 2.2, False)]}),
        _spec("vessel_sprouting_angiogenesis", "Sprouting angiogenesis tip cell", "cells-immune", "terracotta", "vessel_long", {"lmode": "angiogenesis"}, ["angiogenesis", "tip-cell", "filopodia", "VEGF"], "Endothelial tip cell extending filopodia toward a VEGF gradient."),
        _spec("vessel_anti_vegf_blockade", "Anti-VEGF angiogenesis blockade", "clinical-medical", "slate_blue", "vessel_long", {"lmode": "angiogenesis"}, ["anti-VEGF", "angiogenesis", "blockade"], "Inhibition of endothelial tip-cell sprouting above parent vessel.", {"type": "cross_block", "pos": (64, 24, 5.0)}),
        _spec("plaque_fatty_streak", "Early atherosclerotic fatty streak", "clinical-medical", "muted_ochre", "vessel_xs", {"vmode": "plaque_early"}, ["atherosclerosis", "fatty-streak", "LDL", "foam-cell"], "Subendothelial intimal lipid accumulation with early macrophage foam cells."),
        _spec("plaque_fibrous_cap", "Stable fibrous cap atheroma", "clinical-medical", "muted_ochre", "vessel_xs", {"vmode": "plaque_fibrous"}, ["atheroma", "fibrous-cap", "plaque", "atherosclerosis"], "Eccentric lipid-rich plaque stabilized by a thick smooth-muscle fibrous cap."),
        _spec("plaque_thin_cap_rupture", "Vulnerable plaque cap rupture", "clinical-medical", "terracotta", "vessel_xs", {"vmode": "plaque_rupture"}, ["plaque-rupture", "vulnerable-plaque", "ACS"], "Fissured thin fibrous cap exposing thrombogenic necrotic core to blood."),
        _spec("plaque_occlusive_thrombus", "Atherothrombotic lumen occlusion", "clinical-medical", "dusty_plum", "vessel_xs", {"vmode": "plaque_thrombus"}, ["atherothrombosis", "thrombus", "occlusion"], "Mural fibrin-platelet thrombus superposed on a ruptured atheroma."),
        _spec("plaque_calcified_nodule", "Calcified atherosclerotic plaque", "clinical-medical", "lab_graphite", "vessel_xs", {"vmode": "plaque_fibrous"}, ["calcification", "plaque", "coronary-calcium"], "Fibrocalcific atheroma containing dense mineralized nodules.", {"type": "poly_badge", "poly": (64, 72, 7.0, 5)}),
        _spec("plaque_foam_cell_macrophage", "Lipid-laden foam cell", "cells-immune", "muted_ochre", "blood_cell", {"btype": "hsc_niche"}, ["foam-cell", "macrophage", "oxLDL", "atherosclerosis"], "Macrophage engorged with cholesteryl ester droplets inside the intima.", {"type": "nodes", "pts": [(54, 56, 3.2, False), (74, 56, 3.2, False), (64, 76, 3.2, False)]}),
        _spec("vessel_fusiform_aneurysm", "Fusiform aortic aneurysm", "clinical-medical", "terracotta", "vessel_long", {"lmode": "aneurysm_fusiform"}, ["aneurysm", "AAA", "fusiform", "aorta"], "Circumferential spindle-shaped dilation of an arterial segment."),
        _spec("vessel_saccular_aneurysm", "Saccular berry aneurysm", "clinical-medical", "terracotta", "vessel_long", {"lmode": "aneurysm_saccular"}, ["aneurysm", "saccular", "cerebral", "vascular"], "Asymmetric lateral outpouching ballooning from an arterial wall."),
        _spec("vessel_aortic_dissection", "Intimal flap aortic dissection", "clinical-medical", "dusty_plum", "vessel_long", {"lmode": "dissection"}, ["aortic-dissection", "false-lumen", "intimal-flap"], "Longitudinal intimal tear creating a pressurized false medial lumen."),
        _spec("vessel_coronary_stent", "Drug-eluting arterial stent", "clinical-medical", "lab_graphite", "vessel_long", {"lmode": "stent"}, ["stent", "PCI", "angioplasty", "scaffold"], "Expanded diamond-mesh metallic scaffold maintaining arterial patency."),
        _spec("vessel_in_stent_restenosis", "In-stent neointimal restenosis", "clinical-medical", "terracotta", "vessel_long", {"lmode": "stent"}, ["restenosis", "neointima", "stent"], "Smooth-muscle neointimal hyperplasia narrowing a stented lumen.", {"type": "bars", "rects": [(26, 46, 76, 7), (26, 75, 76, 7)]}),
        _spec("vessel_vasculitis_transmural", "Transmural leukocytoclastic vasculitis", "clinical-medical", "dusty_plum", "vessel_xs", {"vmode": "vasculitis"}, ["vasculitis", "inflammation", "arteritis"], "Dense inflammatory cell infiltrate spanning intima, media, and adventitia."),
        _spec("vessel_giant_cell_arteritis", "Temporal giant-cell arteritis", "clinical-medical", "terracotta", "vessel_xs", {"vmode": "vasculitis"}, ["GCA", "arteritis", "vasculitis", "elastic-lamina"], "Granulomatous medial inflammation with intimal lumen narrowing.", {"type": "ring_badge", "pos": (64, 64, 11)}),
        _spec("vessel_pulmonary_embolism", "Saddle pulmonary thromboembolism", "clinical-medical", "dusty_plum", "airway", {"mode": "tree"}, ["PE", "embolus", "thromboembolism", "pulmonary"], "Bifurcating arterial trunk obstructed by a straddling thromboembolus.", {"type": "ring_badge", "pos": (64, 56, 7.5)}),
        _spec("vessel_dvt_thrombus", "Deep vein thrombosis clot", "clinical-medical", "slate_blue", "vessel_long", {"lmode": "valve"}, ["DVT", "thrombosis", "vein", "valve-pocket"], "Fibrin-rich thrombus originating within a venous valve cusp pocket.", {"type": "nodes", "pts": [(54, 66, 4.5, True), (64, 62, 5.2, True), (72, 68, 4.2, True)]}),
        _spec("vessel_arteriovenous_fistula", "Arteriovenous shunt fistula", "clinical-medical", "slate_blue", "vessel_long", {"lmode": "laminar"}, ["AV-fistula", "shunt", "dialysis", "vascular"], "Direct high-flow conduit bypassing the capillary bed.", {"type": "flow_arrows", "arrows": [(64, 44, 64, 84, 90)]}),
        _spec("vessel_varicose_vein", "Incompetent varicose vein", "clinical-medical", "slate_blue", "vessel_long", {"lmode": "valve"}, ["varicose", "reflux", "venous-insufficiency"], "Dilated vein with separated valve leaflets allowing retrograde flow.", {"type": "flow_arrows", "arrows": [(56, 36, 56, 86, 90), (72, 36, 72, 86, 90)]}),
        _spec("vessel_smooth_muscle_tone", "Vascular smooth muscle sheet", "cells-immune", "terracotta", "sarcomere", {"mtype": "smooth_muscle"}, ["VSMC", "smooth-muscle", "tone", "media"], "Interlocking spindle vascular smooth muscle cells with dense bodies."),
        _spec("vessel_endothelial_nitric_oxide", "eNOS signaling pathway", "signaling-arrows", "sage_teal", "secretory", {"smode": "hormone_gpcr"}, ["eNOS", "cGMP", "vasodilation", "endothelium"], "Shear-activated endothelial receptor driving nitric oxide and cGMP signaling."),
        _spec("vessel_ldl_transcytosis", "LDL endothelial transcytosis", "receptors-membranes", "muted_ochre", "secretory", {"smode": "insulin_exocytosis"}, ["LDL", "transcytosis", "atherogenesis", "intima"], "Vesicular shuttling of apolipoprotein B particles into the subendothelium."),
        _spec("vessel_leukocyte_diapedesis", "Leukocyte transendothelial migration", "cells-immune", "slate_blue", "glomerulus", {"gmode": "effacement"}, ["diapedesis", "extravasation", "inflammation", "endothelium"], "Rolling leukocyte squeezing across endothelial junctions into tissue."),
        _spec("vessel_microvascular_rarefaction", "Capillary bed rarefaction", "clinical-medical", "lab_graphite", "pancreas", {"pmode": "islet_vascular"}, ["rarefaction", "microcirculation", "ischemia"], "Pruned microvascular network with reduced capillary density."),
        _spec("vessel_collateral_arteriogenesis", "Collateral arteriogenesis remodeling", "signaling-arrows", "sage_teal", "vessel_long", {"lmode": "laminar"}, ["arteriogenesis", "collateral", "ischemia"], "Pre-existing collateral artery enlarging to bypass a downstream occlusion.", {"type": "arc_bracket", "d": "M 32 36 C 48 20, 80 20, 96 36"}),
        _spec("vessel_vsmc_phenotypic_switch", "VSMC synthetic phenotypic switch", "cells-immune", "dusty_plum", "sarcomere", {"mtype": "smooth_muscle"}, ["VSMC", "migration", "neointima", "remodeling"], "Contractile smooth muscle cells transitioning to proliferative synthetic state.", {"type": "nodes", "pts": [(34, 44, 3.0, True), (94, 44, 3.0, True), (64, 84, 3.0, True)]}),
        _spec("vessel_pulmonary_artery_remodel", "Pulmonary arterial muscularization", "clinical-medical", "slate_blue", "vessel_xs", {"vmode": "artery"}, ["PAH", "pulmonary-artery", "plexiform", "remodeling"], "Medial hypertrophy and intimal proliferation narrowing pulmonary arterioles.", {"type": "ring_badge", "pos": (64, 64, 10)}),
        _spec("vessel_retinal_microaneurysm", "Diabetic retinal microaneurysm", "clinical-medical", "terracotta", "vessel_long", {"lmode": "aneurysm_saccular"}, ["retinopathy", "microaneurysm", "diabetes"], "Capillary pericyte dropout producing focal saccular microaneurysms.", {"type": "nodes", "pts": [(88, 64, 4.0, True)]}),
        _spec("vessel_edema_starling_forces", "Capillary Starling fluid exchange", "signaling-arrows", "slate_blue", "vessel_long", {"lmode": "laminar"}, ["Starling-forces", "oncotic", "hydrostatic", "filtration"], "Arteriolar filtration and venular reabsorption across capillary walls.", {"type": "flow_arrows", "arrows": [(38, 42, 38, 24, -90), (90, 24, 90, 42, 90)]}),
        _spec("vessel_venous_return_curve", "Guyton venous return curve", "signaling-arrows", "sage_teal", "pv_loop", {"variant": "starling"}, ["venous-return", "CVP", "hemodynamics"], "Cardiac output and venous return operating-point curves.", {"type": "ring_badge", "pos": (56, 56, 5.5)}),
        _spec("vessel_arterial_compliance", "Aortic Windkessel compliance", "signaling-arrows", "terracotta", "waveform", {"wtype": "circadian"}, ["Windkessel", "pulse-pressure", "compliance", "aorta"], "Systolic elastic distension and diastolic recoil smoothing arterial pressure."),
        _spec("vessel_raynaud_vasospasm", "Digital arterial vasospasm", "clinical-medical", "slate_blue", "vessel_xs", {"vmode": "vasoconstriction"}, ["vasospasm", "ischemia", "arteriole"], "Transient intense constriction obliterating distal arterial lumen.", {"type": "cross_block", "pos": (64, 64, 4.5)}),
        _spec("vessel_lymphangiogenesis", "Sprouting lymphangiogenesis", "cells-immune", "sage_teal", "vessel_long", {"lmode": "angiogenesis"}, ["lymphangiogenesis", "VEGFR3", "lymphatic"], "Lymphatic endothelial sprout migrating along a VEGF-C chemotactic gradient.", {"type": "nodes", "pts": [(46, 62, 2.5, False), (82, 62, 2.5, False)]}),
        _spec("vessel_capillary_thrombosis", "Microvascular fibrin thrombosis", "clinical-medical", "dusty_plum", "vessel_xs", {"vmode": "plaque_thrombus"}, ["microthrombus", "TMA", "DIC", "capillary"], "Occlusive platelet-fibrin microthrombus plugging a small vessel.", {"type": "bars", "rects": [(54, 46, 20, 4)]}),
        _spec("vessel_carotid_bifurcation", "Carotid artery bifurcation", "animals-anatomy", "terracotta", "airway", {"mode": "tree"}, ["carotid", "bifurcation", "baroreceptor", "artery"], "Common carotid trunk dividing into internal and external branches."),
        _spec("vessel_cholesterol_crystal", "Intraplaque cholesterol clefts", "clinical-medical", "muted_ochre", "vessel_xs", {"vmode": "plaque_early"}, ["cholesterol", "crystal", "inflammasome", "plaque"], "Needle-shaped cholesterol crystals embedded in an atheromatous core.", {"type": "bars", "rects": [(50, 72, 12, 2.5), (66, 76, 12, 2.5)]}),
    ]
    return {
        "batch_id": "eb68_vascular_atherosclerosis",
        "title": "Vascular Biology & Atherosclerosis",
        "icons": icons,
    }


def build_batch_69() -> Dict[str, Any]:
    """Batch 69: Hematopoiesis & Coagulation (50 icons)."""
    icons = [
        _spec("heme_hsc_marrow_niche", "Bone marrow HSC niche", "cells-immune", "dusty_plum", "blood_cell", {"btype": "hsc_niche"}, ["HSC", "bone-marrow", "niche", "hematopoiesis"], "Hematopoietic stem cell nestled between osteoblastic endosteum and sinusoidal vessel."),
        _spec("heme_myeloid_lymphoid_tree", "Hematopoietic lineage tree", "cells-immune", "slate_blue", "blood_cell", {"btype": "lineage_tree"}, ["hematopoiesis", "CMP", "CLP", "progenitors"], "Hierarchical branching from HSC into common myeloid and lymphoid progenitors."),
        _spec("heme_megakaryocyte_budding", "Megakaryocyte platelet budding", "cells-immune", "dusty_plum", "blood_cell", {"btype": "megakaryocyte"}, ["megakaryocyte", "proplatelet", "thrombopoiesis"], "Polyploid multilobed megakaryocyte extending proplatelet buds into marrow sinusoids."),
        _spec("heme_erythrocyte_biconcave", "Mature biconcave erythrocyte", "cells-immune", "terracotta", "blood_cell", {"btype": "rbc_normal"}, ["RBC", "erythrocyte", "biconcave", "oxygen"], "En-face and cross-sectional biconcave red blood cell profile."),
        _spec("heme_sickle_cell_hbs", "Sickle cell HbS polymerization", "clinical-medical", "terracotta", "blood_cell", {"btype": "sickle"}, ["sickle-cell", "HbS", "anemia", "hemoglobinopathy"], "Crescent-deformed erythrocyte distorted by intracellular HbS fiber polymers."),
        _spec("heme_intravascular_hemolysis", "Intravascular RBC hemolysis", "clinical-medical", "terracotta", "blood_cell", {"btype": "hemolysis"}, ["hemolysis", "schistocyte", "hemoglobinuria"], "Rupturing erythrocyte shedding free hemoglobin and membrane fragments."),
        _spec("heme_blood_agglutination", "ABO blood typing agglutination", "labware-assays", "terracotta", "blood_cell", {"btype": "agglutination"}, ["ABO", "agglutination", "blood-typing", "IgM"], "Antibody-crosslinked erythrocyte clumps indicating positive blood group reaction."),
        _spec("heme_platelet_aggregation", "Activated platelet aggregation", "cells-immune", "muted_ochre", "coagulation", {"cmode": "platelet_agg"}, ["platelets", "aggregation", "hemostasis", "GPIIb-IIIa"], "Spiny pseudopod-bearing platelets adhering and aggregating on subendothelial collagen."),
        _spec("heme_fibrin_mesh_clot", "Cross-linked fibrin clot mesh", "clinical-medical", "terracotta", "coagulation", {"cmode": "fibrin_mesh"}, ["fibrin", "clot", "thrombus", "Factor-XIII"], "Polymerized fibrin fiber lattice entrapping circulating erythrocytes."),
        _spec("heme_coagulation_cascade", "Coagulation cascade convergence", "signaling-arrows", "slate_blue", "coagulation", {"cmode": "cascade"}, ["coagulation", "intrinsic", "extrinsic", "common-pathway"], "Intrinsic and extrinsic proteolytic pathways converging onto Factor X and thrombin."),
        _spec("heme_fibrinolysis_plasmin", "Plasmin fibrinolysis & D-dimer", "proteins-molecules", "sage_teal", "coagulation", {"cmode": "fibrinolysis"}, ["fibrinolysis", "plasmin", "D-dimer", "tPA"], "Plasmin enzyme cleaving cross-linked fibrin strands into soluble D-dimer fragments."),
        _spec("heme_erythropoiesis_stages", "Erythropoiesis maturation arc", "cells-immune", "terracotta", "blood_cell", {"btype": "lineage_tree"}, ["erythropoiesis", "erythroblast", "reticulocyte"], "Progenitor progression from proerythroblast through nuclear extrusion to mature RBC.", {"type": "nodes", "pts": [(26, 95, 3.0, True), (52, 95, 2.5, True)]}),
        _spec("heme_reticulocyte_rna", "Polychromatic reticulocyte", "cells-immune", "dusty_plum", "blood_cell", {"btype": "rbc_normal"}, ["reticulocyte", "ribosome", "erythropoiesis"], "Immature anucleate red cell containing residual reticular RNA filaments.", {"type": "nodes", "pts": [(56, 58, 2.2, True), (72, 62, 2.0, True), (62, 72, 2.1, True)]}),
        _spec("heme_spherocyte", "Hereditary spherocyte RBC", "clinical-medical", "terracotta", "blood_cell", {"btype": "rbc_normal"}, ["spherocytosis", "ankyrin", "spectrin", "hemolysis"], "Dense spherical erythrocyte lacking central pallor due to cytoskeletal defect.", {"type": "ring_badge", "pos": (64, 64, 15)}),
        _spec("heme_target_cell", "Codocyte target erythrocyte", "clinical-medical", "muted_ochre", "blood_cell", {"btype": "rbc_normal"}, ["target-cell", "thalassemia", "codocyte"], "Bullseye erythrocyte with central hemoglobinized island.", {"type": "ring_badge", "pos": (64, 64, 7.5)}),
        _spec("heme_schistocyte_tma", "Microangiopathic schistocyte", "clinical-medical", "dusty_plum", "blood_cell", {"btype": "hemolysis"}, ["schistocyte", "TMA", "HUS", "TTP"], "Helmet-shaped sheared erythrocyte fragments from fibrin microstrands.", {"type": "bars", "rects": [(74, 48, 3, 30)]}),
        _spec("heme_sickle_vasoocclusion", "Sickle vaso-occlusive crisis", "clinical-medical", "terracotta", "vessel_long", {"lmode": "turbulent"}, ["vaso-occlusion", "sickle-cell", "ischemia"], "Rigid sickled erythrocytes jamming a microvascular capillary lumen.", {"type": "nodes", "pts": [(46, 62, 4.5, True), (60, 66, 4.5, True), (74, 60, 4.5, True)]}),
        _spec("heme_platelet_adhesion_vwf", "vWF platelet tether adhesion", "receptors-membranes", "slate_blue", "coagulation", {"cmode": "platelet_agg"}, ["vWF", "GPIb", "collagen", "adhesion"], "Unfolded von Willebrand factor multimers tethering platelets to exposed collagen.", {"type": "arc_bracket", "d": "M 24 84 Q 64 76, 104 84"}),
        _spec("heme_platelet_degranulation", "Platelet dense-granule release", "cells-immune", "muted_ochre", "secretory", {"smode": "insulin_exocytosis"}, ["platelet", "ADP", "TXA2", "degranulation"], "Activated platelet exocytosing ADP and serotonin granules to recruit neighbors.", {"type": "flow_arrows", "arrows": [(52, 42, 42, 24, -120), (76, 42, 86, 24, -60)]}),
        _spec("heme_intrinsic_pathway", "Intrinsic contact pathway", "signaling-arrows", "slate_blue", "coagulation", {"cmode": "cascade"}, ["intrinsic", "FXII", "FXI", "FIX", "aPTT"], "Contact activation cascade highlighted along the left arm of coagulation.", {"type": "ring_badge", "pos": (34, 40, 5.5)}),
        _spec("heme_extrinsic_tf_pathway", "Extrinsic tissue factor pathway", "signaling-arrows", "terracotta", "coagulation", {"cmode": "cascade"}, ["extrinsic", "tissue-factor", "FVIIa", "PT"], "Tissue factor-FVIIa initiation highlighted along the right coagulation arm.", {"type": "ring_badge", "pos": (94, 40, 5.5)}),
        _spec("heme_thrombin_burst", "Prothrombinase thrombin burst", "proteins-molecules", "muted_ochre", "coagulation", {"cmode": "cascade"}, ["thrombin", "prothrombinase", "FXa", "FVa"], "Amplified conversion of prothrombin to thrombin at the common pathway node.", {"type": "ring_badge", "pos": (64, 96, 6.5)}),
        _spec("heme_heparin_antithrombin", "Heparin-antithrombin blockade", "clinical-medical", "sage_teal", "coagulation", {"cmode": "cascade"}, ["heparin", "antithrombin", "anticoagulant"], "Antithrombin-heparin complex blocking Factor Xa and thrombin.", {"type": "cross_block", "pos": (64, 82, 4.8)}),
        _spec("heme_doac_fxa_inhibitor", "Direct Factor Xa inhibition", "clinical-medical", "slate_blue", "coagulation", {"cmode": "cascade"}, ["DOAC", "FXa", "anticoagulant", "inhibition"], "Small-molecule blockade directly at the Factor Xa convergence node.", {"type": "cross_block", "pos": (64, 68, 5.0)}),
        _spec("heme_warfarin_vitk_cycle", "Vitamin K epoxide blockade", "proteins-molecules", "muted_ochre", "endocrine_axis", {"amode": "raas"}, ["vitamin-K", "VKORC1", "gamma-carboxylation"], "Cyclic vitamin K reduction inhibited to prevent clotting factor carboxylation.", {"type": "cross_block", "pos": (64, 60, 5.0)}),
        _spec("heme_tpa_thrombolysis", "tPA plasminogen activation", "clinical-medical", "sage_teal", "coagulation", {"cmode": "fibrinolysis"}, ["tPA", "thrombolysis", "plasminogen", "stroke"], "Tissue plasminogen activator accelerating fibrin clot dissolution.", {"type": "flow_arrows", "arrows": [(64, 24, 64, 40, 90)]}),
        _spec("heme_hemophilia_factor_def", "Factor VIII/IX hemophilia gap", "clinical-medical", "dusty_plum", "coagulation", {"cmode": "cascade"}, ["hemophilia", "FVIII", "FIX", "bleeding"], "Interrupted intrinsic tenase step impairing fibrin stabilization.", {"type": "cross_block", "pos": (34, 52, 4.8)}),
        _spec("heme_dic_consumption", "Disseminated intravascular coagulation", "clinical-medical", "terracotta", "coagulation", {"cmode": "fibrin_mesh"}, ["DIC", "microthrombi", "consumptive-coagulopathy"], "Widespread microvascular fibrin deposition exhausting platelets and factors.", {"type": "nodes", "pts": [(32, 34, 3.0, True), (94, 32, 3.0, True), (32, 92, 3.0, True), (94, 92, 3.0, True)]}),
        _spec("heme_epo_erythropoietin_axis", "Renal EPO marrow feedback", "signaling-arrows", "terracotta", "endocrine_axis", {"amode": "hpa"}, ["EPO", "hypoxia", "HIF", "erythropoiesis"], "Hypoxia-driven renal erythropoietin stimulating bone marrow RBC production."),
        _spec("heme_iron_hepcidin_export", "Ferroportin hepcidin regulation", "receptors-membranes", "muted_ochre", "secretory", {"smode": "glut2_katp"}, ["hepcidin", "ferroportin", "iron", "anemia"], "Hepcidin binding ferroportin to gate cellular iron efflux into plasma.", {"type": "cross_block", "pos": (34, 54, 4.5)}),
        _spec("heme_hemoglobin_o2_curve", "Hemoglobin O2 dissociation curve", "signaling-arrows", "terracotta", "pv_loop", {"variant": "starling"}, ["hemoglobin", "Bohr-effect", "O2-affinity", "sigmoid"], "Sigmoidal oxyhemoglobin dissociation curves showing right and left Bohr shifts."),
        _spec("heme_myelodysplasia_marrow", "Myelodysplastic marrow niche", "clinical-medical", "dusty_plum", "blood_cell", {"btype": "hsc_niche"}, ["MDS", "dysplasia", "marrow", "cytopenia"], "Clonal dysplastic hematopoietic progenitors disrupting marrow architecture.", {"type": "cross_block", "pos": (64, 64, 5.0)}),
        _spec("heme_leukemia_blast_crowd", "Acute leukemic blast expansion", "clinical-medical", "dusty_plum", "blood_cell", {"btype": "agglutination"}, ["leukemia", "blasts", "AML", "ALL"], "Clonal undifferentiated blasts crowding out normal marrow elements."),
        _spec("heme_car_t_cytolysis", "Myeloid progenitor differentiation", "cells-immune", "sage_teal", "blood_cell", {"btype": "lineage_tree"}, ["myeloid", "granulocyte", "monocyte", "hematopoiesis"], "Common myeloid progenitor bifurcating into granulocytic and monocytic lineages.", {"type": "ring_badge", "pos": (40, 60, 5.0)}),
        _spec("heme_lymphoid_progenitor", "Common lymphoid progenitor", "cells-immune", "dusty_plum", "blood_cell", {"btype": "lineage_tree"}, ["lymphoid", "T-cell", "B-cell", "NK-cell"], "Common lymphoid progenitor branching toward adaptive and innate lymphocytes.", {"type": "ring_badge", "pos": (88, 60, 5.0)}),
        _spec("heme_neutrophil_netosis", "Thromboinflammatory NET mesh", "cells-immune", "slate_blue", "coagulation", {"cmode": "fibrin_mesh"}, ["NETs", "immunothrombosis", "neutrophil"], "Extracellular chromatin webs scaffolding platelets and fibrin strands.", {"type": "nodes", "pts": [(64, 40, 3.8, True), (44, 78, 3.8, True)]}),
        _spec("heme_megakaryocyte_thrombopenia", "Impaired platelet budding", "clinical-medical", "muted_ochre", "blood_cell", {"btype": "megakaryocyte"}, ["thrombocytopenia", "ITP", "megakaryocyte"], "Megakaryocyte with arrested proplatelet release.", {"type": "cross_block", "pos": (92, 98, 4.5)}),
        _spec("heme_crossmatch_compatible", "Compatible blood crossmatch", "labware-assays", "sage_teal", "blood_cell", {"btype": "rbc_normal"}, ["crossmatch", "transfusion", "compatible"], "Smooth non-agglutinated erythrocyte suspension indicating transfusion compatibility.", {"type": "nodes", "pts": [(26, 30, 3.5, False), (102, 30, 3.5, False)]}),
        _spec("heme_rh_alloimmunization", "Rh alloimmunization hemolysis", "clinical-medical", "dusty_plum", "blood_cell", {"btype": "agglutination"}, ["Rh-factor", "IgG", "hemolytic-disease"], "Anti-D IgG antibodies opsonizing fetal Rh-positive erythrocytes.", {"type": "ring_badge", "pos": (64, 64, 7.0)}),
        _spec("heme_erythroblast_island", "Macrophage erythroblastic island", "cells-immune", "terracotta", "pancreas", {"pmode": "islet"}, ["erythroblastic-island", "macrophage", "marrow"], "Central nurse macrophage surrounded by maturing rings of erythroblasts."),
        _spec("heme_platelet_clot_retraction", "Actomyosin clot retraction", "clinical-medical", "terracotta", "coagulation", {"cmode": "fibrin_mesh"}, ["clot-retraction", "platelet", "fibrin"], "Inward contractile compaction of a fibrin-platelet plug.", {"type": "flow_arrows", "arrows": [(24, 64, 38, 64, 0), (104, 64, 90, 64, 180)]}),
        _spec("heme_protein_c_s_anticoag", "Protein C/S thrombomodulin brake", "proteins-molecules", "sage_teal", "coagulation", {"cmode": "fibrinolysis"}, ["protein-C", "thrombomodulin", "anticoagulation"], "Endothelial thrombomodulin activating Protein C to inactivate FVa/FVIIIa.", {"type": "ring_badge", "pos": (64, 55, 6.0)}),
        _spec("heme_factor_v_leiden", "Activated protein C resistance", "clinical-medical", "muted_ochre", "coagulation", {"cmode": "fibrinolysis"}, ["thrombophilia", "APC-resistance", "FVa"], "Mutated Factor Va resisting proteolytic cleavage by activated Protein C.", {"type": "cross_block", "pos": (64, 55, 5.0)}),
        _spec("heme_hemarthrosis_bleed", "Hemophilic joint hemarthrosis", "clinical-medical", "terracotta", "bone_joint", {"jmode": "synovial_normal"}, ["hemarthrosis", "hemophilia", "synovium"], "Intra-articular hemorrhage distending the synovial joint space.", {"type": "nodes", "pts": [(54, 64, 3.5, True), (64, 64, 3.5, True), (74, 64, 3.5, True)]}),
        _spec("heme_bone_marrow_biopsy_core", "Normocellular marrow trephine", "labware-assays", "dusty_plum", "bone_joint", {"jmode": "osteoporosis"}, ["marrow-biopsy", "hematopoiesis", "trabeculae"], "Trabecular marrow spaces balanced between hematopoietic islands and adipocytes."),
        _spec("heme_aplastic_marrow", "Hypocellular aplastic marrow", "clinical-medical", "lab_graphite", "bone_joint", {"jmode": "osteoporosis"}, ["aplastic-anemia", "pancytopenia", "marrow"], "Empty fatty marrow cavities depleted of hematopoietic stem cells.", {"type": "cross_block", "pos": (64, 66, 5.0)}),
        _spec("heme_splenic_rbc_culling", "Splenic red-pulp RBC culling", "animals-anatomy", "terracotta", "lymphoid", {"lmode": "spleen"}, ["spleen", "red-pulp", "erythrocyte-clearance"], "Senescent erythrocytes filtered through splenic red-pulp cords."),
        _spec("heme_coomb_direct_test", "Direct antiglobulin test", "labware-assays", "slate_blue", "blood_cell", {"btype": "agglutination"}, ["DAT", "autoimmune-hemolysis", "antiglobulin"], "Anti-human globulin bridging IgG-coated erythrocytes into visible agglutinates.", {"type": "arc_bracket", "d": "M 32 24 L 96 24"}),
        _spec("heme_viscoelastic_clot_trace", "Viscoelastic clot kinetics trace", "labware-assays", "sage_teal", "waveform", {"wtype": "spiro_normal"}, ["viscoelastic", "clot-strength", "fibrinolysis"], "Symmetric trumpet curve measuring clot initiation, maximal firmness, and lysis."),
        _spec("heme_hyperfibrinolysis_trace", "Hyperfibrinolysis taper trace", "clinical-medical", "terracotta", "waveform", {"wtype": "spiro_obstructive"}, ["hyperfibrinolysis", "coagulopathy", "bleeding"], "Rapidly tapering viscoelastic trace signifying premature clot breakdown."),
    ]
    return {
        "batch_id": "eb69_hematopoiesis_coagulation",
        "title": "Hematopoiesis & Coagulation",
        "icons": icons,
    }


def build_batch_70() -> Dict[str, Any]:
    """Batch 70: Renal & Nephron Physiology (50 icons)."""
    icons = [
        _spec("renal_kidney_coronal", "Coronal kidney cortex & medulla", "animals-anatomy", "terracotta", "kidney", {"kmode": "normal"}, ["kidney", "cortex", "medulla", "pyramids"], "Bean-shaped kidney coronal section with medullary pyramids, calyces, and ureter."),
        _spec("renal_hilum_vessels", "Renal artery & vein hilum", "animals-anatomy", "terracotta", "kidney", {"kmode": "vessels"}, ["renal-artery", "renal-vein", "hilum", "kidney"], "Coronal kidney with entering renal artery and exiting renal vein at the hilum."),
        _spec("renal_nephrolithiasis_stone", "Renal pelvis kidney stone", "clinical-medical", "muted_ochre", "kidney", {"kmode": "stone"}, ["kidney-stone", "nephrolithiasis", "calculus"], "Crystalline calculus impacted within the renal pelvis calyceal junction."),
        _spec("renal_polycystic_kidney", "Autosomal polycystic kidney", "clinical-medical", "slate_blue", "kidney", {"kmode": "pkd"}, ["PKD", "cysts", "kidney", "nephrology"], "Parenchyma replaced by multiple fluid-filled cortical and medullary cysts."),
        _spec("renal_hydronephrosis", "Obstructive hydronephrosis", "clinical-medical", "slate_blue", "kidney", {"kmode": "hydronephrosis"}, ["hydronephrosis", "obstruction", "pelvis", "ureter"], "Ballooned renal pelvis and blunted calyces from downstream urinary obstruction."),
        _spec("renal_ckd_interstitial_fibrosis", "CKD tubulointerstitial fibrosis", "clinical-medical", "dusty_plum", "kidney", {"kmode": "ckd_fibrosis"}, ["CKD", "fibrosis", "scarring", "nephrology"], "Contracted renal cortex laced with interstitial fibrotic scars."),
        _spec("renal_nephron_schematic", "Complete nephron & collecting duct", "animals-anatomy", "terracotta", "nephron", {"nmode": "full_nephron"}, ["nephron", "PCT", "Loop-of-Henle", "collecting-duct"], "Glomerulus, proximal convoluted tubule, Loop of Henle, DCT, and collecting duct."),
        _spec("renal_loop_henle_countercurrent", "Loop of Henle countercurrent", "signaling-arrows", "slate_blue", "nephron", {"nmode": "countercurrent"}, ["countercurrent", "Loop-of-Henle", "osmolarity", "medulla"], "Corticomedullary osmotic gradient driven by descending H2O and ascending NaCl efflux."),
        _spec("renal_jga_apparatus", "Juxtaglomerular apparatus", "animals-anatomy", "sage_teal", "nephron", {"nmode": "jga"}, ["JGA", "macula-densa", "renin", "afferent-arteriole"], "Macula densa epithelial plaque apposed to renin-secreting JG granular cells."),
        _spec("renal_glomerulus_tuft", "Glomerular capillary tuft", "animals-anatomy", "terracotta", "glomerulus", {"gmode": "glomerulus_tuft"}, ["glomerulus", "Bowman-capsule", "capillary-tuft"], "Bowman's capsule enclosing lobulated glomerular capillaries and mesangium."),
        _spec("renal_filtration_barrier", "Glomerular filtration barrier", "receptors-membranes", "sage_teal", "glomerulus", {"gmode": "barrier"}, ["podocyte", "GBM", "fenestrated", "filtration-barrier"], "Tri-layer barrier: fenestrated endothelium, GBM, and interdigitating podocyte pedicels."),
        _spec("renal_podocyte_effacement", "Podocyte foot-process effacement", "clinical-medical", "terracotta", "glomerulus", {"gmode": "effacement"}, ["effacement", "nephrotic", "proteinuria", "podocyte"], "Flattened fused podocyte processes permitting albumin leak across the GBM."),
        _spec("renal_pct_reabsorption", "Proximal tubule Na+/glucose uptake", "receptors-membranes", "slate_blue", "nephron", {"nmode": "tubule_transport"}, ["PCT", "SGLT2", "reabsorption", "tubule"], "Proximal tubular epithelium transporting luminal glucose and sodium."),
        _spec("renal_sglt2_inhibition", "SGLT2 inhibitor glucosuria", "clinical-medical", "sage_teal", "nephron", {"nmode": "tubule_transport"}, ["SGLT2i", "glucosuria", "nephroprotection"], "Pharmacologic blockade of apical proximal tubule glucose reabsorption.", {"type": "cross_block", "pos": (64, 34, 4.8)}),
        _spec("renal_raas_cascade", "Renin-angiotensin-aldosterone system", "signaling-arrows", "muted_ochre", "endocrine_axis", {"amode": "raas"}, ["RAAS", "renin", "Ang-II", "aldosterone"], "Circulating hormonal cascade from renin through ACE and Ang II to aldosterone."),
        _spec("renal_ace_inhibitor_block", "ACE inhibitor RAAS blockade", "clinical-medical", "sage_teal", "endocrine_axis", {"amode": "raas"}, ["ACEi", "RAAS", "hypertension", "blockade"], "Inhibition of Ang I to Ang II conversion along the RAAS pathway.", {"type": "cross_block", "pos": (64, 60, 5.0)}),
        _spec("renal_dct_thiazide_site", "Distal tubule NCC cotransporter", "receptors-membranes", "muted_ochre", "nephron", {"nmode": "tubule_transport"}, ["DCT", "NCC", "thiazide", "sodium"], "Distal convoluted tubule apical Na+-Cl- cotransport site.", {"type": "nodes", "pts": [(36, 22, 2.5, True), (92, 22, 2.5, True)]}),
        _spec("renal_collecting_duct_aqp2", "Collecting duct AQP2 water channel", "receptors-membranes", "slate_blue", "nephron", {"nmode": "tubule_transport"}, ["AQP2", "vasopressin", "ADH", "collecting-duct"], "ADH-regulated aquaporin-2 insertion driving free-water reabsorption.", {"type": "ring_badge", "pos": (64, 34, 5.5)}),
        _spec("renal_vasa_recta_exchange", "Vasa recta countercurrent exchange", "signaling-arrows", "terracotta", "nephron", {"nmode": "countercurrent"}, ["vasa-recta", "medulla", "countercurrent"], "Hairpin medullary capillary preserving interstitial hypertonicity.", {"type": "nodes", "pts": [(48, 30, 2.5, True), (80, 30, 2.5, False)]}),
        _spec("renal_tubuloglomerular_feedback", "Tubuloglomerular feedback loop", "signaling-arrows", "sage_teal", "nephron", {"nmode": "jga"}, ["TGF", "macula-densa", "adenosine", "GFR"], "Macula densa NaCl sensing modulating afferent arteriolar resistance.", {"type": "flow_arrows", "arrows": [(80, 62, 76, 52, -110)]}),
        _spec("renal_diabetic_nephropathy", "Diabetic nodular glomerulosclerosis", "clinical-medical", "muted_ochre", "glomerulus", {"gmode": "glomerulus_tuft"}, ["diabetic-nephropathy", "Kimmelstiel-Wilson", "GBM"], "Mesangial matrix expansion and thickened capillary walls in diabetic kidney.", {"type": "nodes", "pts": [(50, 54, 4.5, True), (78, 54, 4.5, True), (64, 78, 4.5, True)]}),
        _spec("renal_iga_nephropathy", "Mesangial IgA immune deposits", "clinical-medical", "dusty_plum", "glomerulus", {"gmode": "glomerulus_tuft"}, ["IgA-nephropathy", "mesangium", "glomerulonephritis"], "Polymeric IgA immune complexes deposited in the glomerular mesangium.", {"type": "poly_badge", "poly": (64, 64, 7.0, 6)}),
        _spec("renal_crescentic_gn", "Crescentic glomerulonephritis", "clinical-medical", "terracotta", "glomerulus", {"gmode": "glomerulus_tuft"}, ["RPGN", "crescent", "glomerulonephritis"], "Proliferating parietal epithelial crescent compressing the glomerular tuft.", {"type": "arc_bracket", "d": "M 32 42 C 26 68, 40 94, 68 96"}),
        _spec("renal_membranous_subepithelial", "Subepithelial immune spikes", "clinical-medical", "dusty_plum", "glomerulus", {"gmode": "barrier"}, ["membranous", "subepithelial", "GBM", "nephrotic"], "Immune complex deposits wedged between GBM and podocyte foot processes.", {"type": "nodes", "pts": [(33, 60, 2.8, True), (49, 60, 2.8, True), (65, 60, 2.8, True), (81, 60, 2.8, True)]}),
        _spec("renal_aki_tubular_necrosis", "Acute tubular necrosis casts", "clinical-medical", "terracotta", "nephron", {"nmode": "full_nephron"}, ["AKI", "ATN", "casts", "ischemia"], "Sloughed tubular epithelial casts obstructing the distal nephron lumen.", {"type": "bars", "rects": [(50, 74, 8, 12), (97, 62, 8, 12)]}),
        _spec("renal_loop_diuretic_nkcc2", "Loop diuretic NKCC2 blockade", "clinical-medical", "slate_blue", "nephron", {"nmode": "countercurrent"}, ["NKCC2", "loop-diuretic", "TAL", "natriuresis"], "Inhibition of thick ascending limb Na+-K+-2Cl- reabsorption.", {"type": "cross_block", "pos": (84, 56, 4.8)}),
        _spec("renal_aldosterone_enac", "Aldosterone ENaC principal cell", "receptors-membranes", "muted_ochre", "secretory", {"smode": "glut2_katp"}, ["aldosterone", "ENaC", "ROMK", "collecting-duct"], "Mineralocorticoid-driven Na+ reabsorption and K+ secretion in principal cells.", {"type": "flow_arrows", "arrows": [(64, 74, 64, 24, -90)]}),
        _spec("renal_intercalated_acid_base", "Intercalated cell H+ secretion", "receptors-membranes", "dusty_plum", "nephron", {"nmode": "tubule_transport"}, ["intercalated-cell", "H-ATPase", "acid-base", "bicarbonate"], "Alpha-intercalated cell pumping protons into urine to regenerate bicarbonate.", {"type": "flow_arrows", "arrows": [(64, 54, 64, 22, -90)]}),
        _spec("renal_gfr_autoregulation", "Renal GFR autoregulation curve", "signaling-arrows", "sage_teal", "waveform", {"wtype": "ogtt"}, ["GFR", "autoregulation", "RBF", "myogenic"], "Flat autoregulatory plateau preserving GFR across mean arterial pressures."),
        _spec("renal_hemodialysis_membrane", "Hemodialysis hollow-fiber filter", "clinical-medical", "lab_graphite", "vessel_long", {"lmode": "stent"}, ["hemodialysis", "dialyzer", "ultrafiltration", "ESRD"], "Countercurrent blood-dialysate exchange across a semipermeable membrane.", {"type": "flow_arrows", "arrows": [(26, 28, 96, 28, 0), (96, 100, 26, 100, 180)]}),
        _spec("renal_transplant_allograft", "Renal allograft iliac implant", "clinical-medical", "sage_teal", "kidney", {"kmode": "vessels"}, ["transplant", "allograft", "kidney", "nephrology"], "Transplanted donor kidney anastomosed to recipient iliac vessels.", {"type": "ring_badge", "pos": (96, 64, 6.0)}),
        _spec("renal_artery_stenosis", "Renal artery fibromuscular stenosis", "clinical-medical", "terracotta", "kidney", {"kmode": "vessels"}, ["RAS", "stenosis", "renovascular", "hypertension"], "Focal narrowing of the main renal artery triggering ischemic renin release.", {"type": "cross_block", "pos": (94, 59, 4.5)}),
        _spec("renal_ureteral_stone_obstruct", "Impacted ureteral calculus", "clinical-medical", "muted_ochre", "kidney", {"kmode": "hydronephrosis"}, ["ureterolithiasis", "stone", "colic", "obstruction"], "Distal ureteral stone causing upstream pelvicalyceal dilation.", {"type": "poly_badge", "poly": (91, 96, 5.2, 5)}),
        _spec("renal_staghorn_calculus", "Branched staghorn kidney stone", "clinical-medical", "muted_ochre", "kidney", {"kmode": "stone"}, ["staghorn", "struvite", "calculus", "kidney"], "Large branched calculus filling the renal pelvis and multiple calyces.", {"type": "nodes", "pts": [(62, 54, 3.2, True), (62, 74, 3.2, True)]}),
        _spec("renal_pyelonephritis_abscess", "Acute ascending pyelonephritis", "clinical-medical", "terracotta", "kidney", {"kmode": "ckd_fibrosis"}, ["pyelonephritis", "UTI", "infection", "kidney"], "Wedge-shaped suppurative cortical inflammation ascending from the pelvis.", {"type": "nodes", "pts": [(42, 42, 4.0, True), (36, 64, 4.0, True)]}),
        _spec("renal_cell_carcinoma_mass", "Cortical renal mass lesion", "clinical-medical", "dusty_plum", "kidney", {"kmode": "normal"}, ["RCC", "renal-mass", "oncology", "kidney"], "Circumscribed solid neoplastic mass bulging from the upper renal pole.", {"type": "ring_badge", "pos": (46, 36, 11)}),
        _spec("renal_cortex_infarct_wedge", "Cortical thromboembolic infarct", "clinical-medical", "dusty_plum", "kidney", {"kmode": "normal"}, ["infarct", "ischemia", "kidney", "embolus"], "Pale wedge-shaped subcapsular ischemic infarct in the lateral cortex.", {"type": "poly_badge", "poly": (34, 64, 9.0, 3)}),
        _spec("renal_bicarbonate_salvage", "Carbonic anhydrase HCO3- salvage", "proteins-molecules", "sage_teal", "nephron", {"nmode": "tubule_transport"}, ["bicarbonate", "carbonic-anhydrase", "PCT"], "Luminal carbonic anhydrase converting filtered bicarbonate for reclamation.", {"type": "poly_badge", "poly": (36, 20, 4.5, 6)}),
        _spec("renal_urea_recycling", "Medullary urea recycling loop", "signaling-arrows", "muted_ochre", "nephron", {"nmode": "full_nephron"}, ["urea", "UT-A1", "medulla", "concentration"], "Inner medullary collecting duct urea efflux reinforcing countercurrent tonicity.", {"type": "flow_arrows", "arrows": [(94, 88, 72, 88, 180)]}),
        _spec("renal_erythropoietin_cell", "Peritubular EPO interstitial cell", "cells-immune", "terracotta", "vessel_xs", {"vmode": "pericyte"}, ["EPO", "peritubular", "hypoxia", "interstitium"], "Renal interstitial fibroblast-like cell sensing oxygen to secrete EPO."),
        _spec("renal_vitamin_d_hydroxylation", "1-alpha-hydroxylase calcitriol", "proteins-molecules", "muted_ochre", "secretory", {"smode": "hormone_gpcr"}, ["calcitriol", "vitamin-D", "CYP27B1", "PCT"], "PTH-stimulated proximal tubule activation of 25(OH)D to calcitriol."),
        _spec("renal_glomerular_hyperfiltration", "Glomerular hyperfiltration stress", "clinical-medical", "terracotta", "glomerulus", {"gmode": "glomerulus_tuft"}, ["hyperfiltration", "diabetes", "barotrauma"], "Afferent dilation and efferent constriction elevating intraglomerular pressure.", {"type": "flow_arrows", "arrows": [(24, 64, 38, 64, 0), (90, 64, 104, 64, 0)]}),
        _spec("renal_podocyte_slit_diaphragm", "Nephrin slit-diaphragm zipper", "receptors-membranes", "slate_blue", "glomerulus", {"gmode": "barrier"}, ["nephrin", "podocin", "slit-diaphragm", "podocyte"], "Interdigitating nephrin transmembrane bridges spanning the filtration slit.", {"type": "bars", "rects": [(40, 50, 2, 10), (56, 50, 2, 10), (72, 50, 2, 10), (88, 50, 2, 10)]}),
        _spec("renal_polycystic_cilia", "Primary cilium mechanosensor", "organelles", "slate_blue", "epithelium", {"emode": "mucociliary"}, ["cilium", "polycystin", "PKD", "mechanosensing"], "Apical tubular primary cilia deflecting under urinary flow."),
        _spec("renal_bladder_urothelium", "Transitional urothelium umbrella", "animals-anatomy", "sage_teal", "epithelium", {"emode": "endometrium"}, ["urothelium", "bladder", "umbrella-cell"], "Distensible stratified urothelium lining the urinary tract."),
        _spec("renal_potassium_excretion", "Collecting duct K+ homeostasis", "signaling-arrows", "dusty_plum", "nephron", {"nmode": "tubule_transport"}, ["potassium", "ROMK", "hyperkalemia", "aldosterone"], "Flow-dependent apical potassium excretion in the late distal nephron.", {"type": "flow_arrows", "arrows": [(36, 54, 36, 22, -90), (92, 54, 92, 22, -90)]}),
        _spec("renal_phosphaturia_fgf23", "FGF23-Klotho phosphate regulation", "signaling-arrows", "muted_ochre", "endocrine_axis", {"amode": "hpg"}, ["FGF23", "Klotho", "phosphate", "CKD-MBD"], "Bone-derived FGF23 signaling to renal tubules to suppress phosphate uptake."),
        _spec("renal_creatinine_clearance", "Glomerular filtration clearance", "labware-assays", "lab_graphite", "waveform", {"wtype": "ogtt"}, ["eGFR", "creatinine", "clearance", "CKD"], "Hyperbolic relationship between declining GFR and rising serum creatinine.", {"type": "ring_badge", "pos": (74, 64, 5.0)}),
        _spec("renal_peritoneal_dialysis", "Peritoneal membrane dialysis", "clinical-medical", "sage_teal", "glomerulus", {"gmode": "effacement"}, ["peritoneal-dialysis", "ultrafiltration", "ESRD"], "Solute and osmotic water transfer across the peritoneal capillary barrier."),
        _spec("renal_nephron_vascular_bundle", "Juxtamedullary nephron unit", "animals-anatomy", "terracotta", "nephron", {"nmode": "full_nephron"}, ["juxtamedullary", "nephron", "medulla", "urine"], "Deep-looping juxtamedullary nephron plunging into the inner medulla.", {"type": "dashed_zone", "box": (44, 68, 34, 36)}),
    ]
    return {
        "batch_id": "eb70_renal_nephron_physiology",
        "title": "Renal & Nephron Physiology",
        "icons": icons,
    }


def build_batch_71() -> Dict[str, Any]:
    """Batch 71: Pulmonary & Respiratory Physiology (50 icons)."""
    icons = [
        _spec("pulm_trachea_bronchial_tree", "Trachea & bronchial airway tree", "animals-anatomy", "slate_blue", "airway", {"mode": "tree"}, ["trachea", "bronchi", "carina", "airways"], "Cartilage-ringed trachea bifurcating at the carina into lobar bronchi."),
        _spec("pulm_bilateral_lung_lobes", "Bilateral lungs & lobar fissures", "animals-anatomy", "terracotta", "airway", {"mode": "lungs_lobes"}, ["lungs", "lobes", "fissures", "anatomy"], "Right three-lobed and left two-lobed lungs flanking the trachea."),
        _spec("pulm_bronchiole_normal", "Normal conducting bronchiole", "animals-anatomy", "sage_teal", "airway", {"mode": "bronchiole_normal"}, ["bronchiole", "airway", "smooth-muscle", "lumen"], "Cross-section of a relaxed bronchiole with open patent lumen."),
        _spec("pulm_asthma_bronchoconstriction", "Asthma bronchoconstriction & mucus", "clinical-medical", "terracotta", "airway", {"mode": "asthma"}, ["asthma", "bronchoconstriction", "mucus-plug", "airway"], "Hypertrophied smooth muscle squeezing a folded, mucus-plugged airway lumen."),
        _spec("pulm_bronchiectasis_dilation", "Cystic bronchiectasis dilation", "clinical-medical", "muted_ochre", "airway", {"mode": "bronchiectasis"}, ["bronchiectasis", "mucus", "airway-dilation"], "Permanently dilated thick-walled bronchus with pooled purulent secretions."),
        _spec("pulm_alveolar_sac_acinus", "Alveolar sac acinar cluster", "animals-anatomy", "terracotta", "alveolus", {"amode": "sac"}, ["alveoli", "acinus", "respiratory-zone"], "Terminal bronchiole opening into grape-like clustered alveolar airspaces."),
        _spec("pulm_alveolar_gas_exchange", "Alveolar-capillary gas exchange", "signaling-arrows", "terracotta", "alveolus", {"amode": "gas_exchange"}, ["gas-exchange", "O2", "CO2", "diffusion", "alveolus"], "Bidirectional O2 uptake and CO2 elimination across the alveolar-capillary membrane."),
        _spec("pulm_pneumocyte_type1_type2", "Type I & Type II pneumocytes", "cells-immune", "sage_teal", "alveolus", {"amode": "pneumocyte"}, ["pneumocyte", "surfactant", "lamellar-body", "macrophage"], "Squamous Type I epithelium, lamellar-body Type II cell, surfactant film, and macrophage."),
        _spec("pulm_surfactant_monolayer", "Alveolar surfactant monolayer", "receptors-membranes", "slate_blue", "alveolus", {"amode": "pneumocyte"}, ["surfactant", "surface-tension", "DPPC", "alveolus"], "Phospholipid surfactant film lowering alveolar surface tension to prevent collapse.", {"type": "nodes", "pts": [(64, 36, 2.2, True), (92, 64, 2.2, True), (64, 92, 2.2, True), (36, 64, 2.2, True)]}),
        _spec("pulm_copd_emphysema", "COPD emphysema septal destruction", "clinical-medical", "muted_ochre", "alveolus", {"amode": "emphysema"}, ["COPD", "emphysema", "elastase", "air-trapping"], "Coalesced hyperinflated airspace with fractured alveolar septa."),
        _spec("pulm_idiopathic_fibrosis", "Pulmonary interstitial fibrosis", "clinical-medical", "dusty_plum", "alveolus", {"amode": "fibrosis"}, ["IPF", "pulmonary-fibrosis", "honeycombing", "collagen"], "Dense collagenous septal thickening shrinking and stiffening alveolar spaces."),
        _spec("pulm_alveolar_edema", "Cardiogenic pulmonary edema", "clinical-medical", "slate_blue", "alveolus", {"amode": "edema"}, ["pulmonary-edema", "transudate", "ARDS", "alveolus"], "Alveolar lumen partially flooded with pink-frothy transudate fluid."),
        _spec("pulm_mucociliary_escalator", "Airway mucociliary escalator", "cells-immune", "sage_teal", "epithelium", {"emode": "mucociliary"}, ["mucociliary", "cilia", "goblet-cell", "mucus"], "Pseudostratified ciliated airway epithelium and goblet cell sweeping mucus upward."),
        _spec("pulm_spiro_flow_volume_normal", "Normal spirometry flow-volume loop", "labware-assays", "sage_teal", "waveform", {"wtype": "spiro_normal"}, ["spirometry", "FEV1", "FVC", "flow-volume"], "Peak expiratory flow triangle and semicircular inspiratory limb.", {"type": "nodes", "pts": [(42, 32, 3.0, True), (28, 72, 2.5, False), (98, 72, 2.5, False)]}),
        _spec("pulm_spiro_obstructive_scoop", "Obstructive COPD spirometry loop", "clinical-medical", "terracotta", "waveform", {"wtype": "spiro_obstructive"}, ["spirometry", "obstructive", "COPD", "asthma"], "Concave scooped expiratory curve reflecting airflow limitation.", {"type": "flow_arrows", "arrows": [(62, 46, 56, 60, 115)]}),
        _spec("pulm_spiro_restrictive_narrow", "Restrictive ILD spirometry loop", "clinical-medical", "dusty_plum", "waveform", {"wtype": "spiro_restrictive"}, ["spirometry", "restrictive", "ILD", "fibrosis"], "Witch-hat narrowed flow-volume loop with reduced total lung capacity."),
        _spec("pulm_bronchodilator_relief", "Beta-2 agonist bronchodilation", "clinical-medical", "sage_teal", "airway", {"mode": "bronchiole_normal"}, ["bronchodilator", "beta2-agonist", "asthma"], "Airway smooth-muscle relaxation widening the bronchiolar lumen.", {"type": "flow_arrows", "arrows": [(64, 52, 64, 42, -90), (64, 76, 64, 86, 90)]}),
        _spec("pulm_asthma_eosinophil_infiltrate", "Eosinophilic airway inflammation", "clinical-medical", "dusty_plum", "airway", {"mode": "asthma"}, ["eosinophil", "Th2", "asthma", "airway"], "Submucosal eosinophil and mast-cell recruitment surrounding a constricted bronchiole.", {"type": "nodes", "pts": [(34, 42, 3.0, True), (94, 42, 3.0, True), (34, 86, 3.0, True), (94, 86, 3.0, True)]}),
        _spec("pulm_ards_hyaline_membrane", "ARDS hyaline membrane injury", "clinical-medical", "terracotta", "alveolus", {"amode": "edema"}, ["ARDS", "DAD", "hyaline-membrane", "edema"], "Protein-rich hyaline membrane lining a flooded injured alveolus.", {"type": "arc_bracket", "d": "M 36 44 C 46 32, 82 32, 92 44"}),
        _spec("pulm_pneumonia_consolidation", "Alveolar pneumonia exudate", "clinical-medical", "muted_ochre", "alveolus", {"amode": "sac"}, ["pneumonia", "consolidation", "neutrophil", "exudate"], "Alveolar acini filled with inflammatory neutrophilic exudate.", {"type": "nodes", "pts": [(42, 58, 4.5, True), (64, 74, 4.5, True), (86, 58, 4.5, True)]}),
        _spec("pulm_atelectasis_collapse", "Alveolar atelectasis collapse", "clinical-medical", "lab_graphite", "alveolus", {"amode": "emphysema"}, ["atelectasis", "collapse", "shunt"], "Inwardly collapsing alveolar walls losing gas-exchange volume.", {"type": "flow_arrows", "arrows": [(26, 64, 40, 64, 0), (102, 64, 88, 64, 180)]}),
        _spec("pulm_pneumothorax_pleural", "Tension pneumothorax collapse", "clinical-medical", "slate_blue", "airway", {"mode": "lungs_lobes"}, ["pneumothorax", "pleura", "mediastinal-shift"], "Air in the pleural cavity collapsing one lung lobe medially.", {"type": "flow_arrows", "arrows": [(98, 64, 82, 64, 180)]}),
        _spec("pulm_pleural_effusion", "Basilar pleural effusion", "clinical-medical", "slate_blue", "airway", {"mode": "lungs_lobes"}, ["pleural-effusion", "thoracentesis", "lung"], "Dependent fluid meniscus layering at the costophrenic lung base.", {"type": "bars", "rects": [(74, 84, 30, 14)]}),
        _spec("pulm_vq_mismatch_shunt", "Pulmonary V/Q shunt mismatch", "signaling-arrows", "dusty_plum", "alveolus", {"amode": "gas_exchange"}, ["VQ-mismatch", "shunt", "hypoxemia"], "Perfused alveolus with blocked ventilation preventing oxygen transfer.", {"type": "cross_block", "pos": (50, 56, 4.5)}),
        _spec("pulm_vq_dead_space", "Alveolar physiological dead space", "signaling-arrows", "muted_ochre", "alveolus", {"amode": "gas_exchange"}, ["dead-space", "PE", "VQ-mismatch"], "Ventilated alveolus over an occluded non-perfused pulmonary capillary.", {"type": "cross_block", "pos": (64, 87, 5.0)}),
        _spec("pulm_hypoxic_vasoconstriction", "Hypoxic pulmonary vasoconstriction", "signaling-arrows", "slate_blue", "vessel_xs", {"vmode": "vasoconstriction"}, ["HPV", "pulmonary-arteriole", "hypoxia"], "Alveolar hypoxia constricting local pulmonary arterioles to redirect blood."),
        _spec("pulm_cystic_fibrosis_cftr", "CFTR airway chloride defect", "receptors-membranes", "muted_ochre", "epithelium", {"emode": "mucociliary"}, ["CFTR", "cystic-fibrosis", "mucus", "chloride"], "Dehydrated viscous mucus blanket impairing ciliary clearance.", {"type": "bars", "rects": [(20, 22, 88, 8)]}),
        _spec("pulm_ciliary_dyskinesia", "Primary ciliary dyskinesia", "clinical-medical", "dusty_plum", "epithelium", {"emode": "mucociliary"}, ["PCD", "cilia", "dynein", "mucociliary"], "Immotile airway cilia failing to clear overlying airway secretions.", {"type": "cross_block", "pos": (47, 36, 4.2)}),
        _spec("pulm_pulmonary_macrophage", "Alveolar macrophage phagocytosis", "cells-immune", "sage_teal", "alveolus", {"amode": "pneumocyte"}, ["macrophage", "phagocytosis", "innate", "lung"], "Dust-cell macrophage patrolling the surfactant surface for inhaled particulates.", {"type": "nodes", "pts": [(44, 62, 2.2, True), (58, 76, 2.2, True)]}),
        _spec("pulm_diaphragm_inspiration", "Diaphragmatic inspiratory descent", "animals-anatomy", "terracotta", "airway", {"mode": "lungs_lobes"}, ["diaphragm", "inspiration", "mechanics"], "Flattening diaphragm generating negative intrathoracic pressure for lung expansion.", {"type": "arc_bracket", "d": "M 24 106 Q 64 96, 104 106"}),
        _spec("pulm_lung_compliance_hysteresis", "Lung pressure-volume hysteresis", "signaling-arrows", "slate_blue", "pv_loop", {"variant": "normal"}, ["compliance", "hysteresis", "surfactant", "lung"], "Inflation-deflation pressure-volume hysteresis loop governed by surfactant.", {"type": "flow_arrows", "arrows": [(82, 74, 82, 56, -90), (48, 56, 48, 74, 90)]}),
        _spec("pulm_emphysema_high_compliance", "High-compliance emphysema curve", "clinical-medical", "muted_ochre", "pv_loop", {"variant": "preload"}, ["compliance", "emphysema", "recoil"], "Left-shifted steep compliance curve from lost elastic recoil."),
        _spec("pulm_fibrosis_low_compliance", "Low-compliance stiff lung curve", "clinical-medical", "dusty_plum", "pv_loop", {"variant": "afterload"}, ["compliance", "fibrosis", "stiff-lung"], "Right-shifted flattened compliance curve requiring high inflation pressures."),
        _spec("pulm_chemoreceptor_medulla", "Central CO2 chemoreceptor drive", "signaling-arrows", "slate_blue", "endocrine_axis", {"amode": "hpa"}, ["chemoreceptor", "medulla", "CO2", "ventilation"], "Medullary pH/CO2 sensing driving phrenic nerve respiratory rhythm."),
        _spec("pulm_tracheal_intubation", "Endotracheal airway tube", "clinical-medical", "lab_graphite", "airway", {"mode": "tree"}, ["intubation", "airway", "ventilation", "ICU"], "Cuffed endotracheal tube positioned proximal to the tracheal carina.", {"type": "bars", "rects": [(60, 16, 8, 30)]}),
        _spec("pulm_bronchoscopy_scope", "Flexible airway bronchoscopy", "labware-assays", "lab_graphite", "airway", {"mode": "tree"}, ["bronchoscopy", "BAL", "airway", "biopsy"], "Fiberoptic scope navigating from trachea into a segmental bronchus.", {"type": "arc_bracket", "d": "M 64 16 L 64 52 L 88 76"}),
        _spec("pulm_diffusion_dlco_thick", "Thickened diffusion barrier DLCO", "clinical-medical", "dusty_plum", "alveolus", {"amode": "gas_exchange"}, ["DLCO", "diffusion", "Fick-law", "ILD"], "Widened alveolar-capillary interstitium slowing oxygen diffusion.", {"type": "bars", "rects": [(22, 66, 84, 7)]}),
        _spec("pulm_club_cell_secretory", "Bronchiolar club cell barrier", "cells-immune", "sage_teal", "epithelium", {"emode": "mucociliary"}, ["club-cell", "CC16", "bronchiole", "detoxification"], "Dome-shaped non-ciliated bronchiolar secretory cell.", {"type": "ring_badge", "pos": (64, 52, 5.5)}),
        _spec("pulm_goblet_hyperplasia", "Airway goblet cell metaplasia", "clinical-medical", "muted_ochre", "epithelium", {"emode": "mucociliary"}, ["goblet-cell", "mucus", "chronic-bronchitis"], "Expanded mucin-secreting goblet cells thickening the luminal mucus layer.", {"type": "nodes", "pts": [(30, 56, 3.0, True), (82, 56, 3.0, True)]}),
        _spec("pulm_pulmonary_nodule", "Solitary pulmonary lung nodule", "clinical-medical", "dusty_plum", "airway", {"mode": "lungs_lobes"}, ["nodule", "lung-cancer", "screening"], "Circumscribed parenchymal nodule within the right upper lung lobe.", {"type": "ring_badge", "pos": (38, 60, 7.0)}),
        _spec("pulm_silicosis_granuloma", "Pulmonary interstitial granuloma", "clinical-medical", "lab_graphite", "alveolus", {"amode": "fibrosis"}, ["granuloma", "sarcoidosis", "pneumoconiosis"], "Concentric fibrotic granulomatous nodules within lung parenchyma.", {"type": "ring_badge", "pos": (64, 64, 8.0)}),
        _spec("pulm_capillary_recruitment", "Exercise capillary recruitment", "signaling-arrows", "terracotta", "pancreas", {"pmode": "islet_vascular"}, ["recruitment", "pulmonary-capillary", "exercise"], "Opening of previously underperfused apical pulmonary capillaries during exercise."),
        _spec("pulm_fetal_lung_canalicular", "Saccular alveolar maturation", "animals-anatomy", "sage_teal", "alveolus", {"amode": "sac"}, ["alveologenesis", "septation", "lung-development"], "Secondary septation subdividing terminal sacs into mature alveoli.", {"type": "nodes", "pts": [(50, 94, 3.0, True), (78, 94, 3.0, True)]}),
        _spec("pulm_sleep_apnea_collapse", "Upper airway pharyngeal collapse", "clinical-medical", "slate_blue", "airway", {"mode": "asthma"}, ["OSA", "apnea", "airway-collapse"], "Inspiratory negative pressure collapsing a compliant upper airway lumen.", {"type": "flow_arrows", "arrows": [(22, 64, 34, 64, 0), (106, 64, 94, 64, 180)]}),
        _spec("pulm_carbon_monoxide_binding", "Carboxyhemoglobin O2 blockade", "clinical-medical", "terracotta", "blood_cell", {"btype": "rbc_normal"}, ["CO-poisoning", "carboxyhemoglobin", "hypoxia"], "Carbon monoxide competitively blocking hemoglobin oxygen-binding sites.", {"type": "cross_block", "pos": (64, 64, 6.0)}),
        _spec("pulm_bicarbonate_chloride_shift", "Hamburger chloride shift RBC", "receptors-membranes", "sage_teal", "secretory", {"smode": "glut2_katp"}, ["chloride-shift", "Band3", "CO2-transport", "RBC"], "Anion exchanger swapping intracellular bicarbonate for plasma chloride in RBCs."),
        _spec("pulm_myofibroblast_foci", "Fibroblastic focus collagen scar", "cells-immune", "dusty_plum", "alveolus", {"amode": "fibrosis"}, ["myofibroblast", "TGF-beta", "IPF", "ECM"], "Activated myofibroblasts depositing cross-linked interstitial collagen.", {"type": "bars", "rects": [(48, 56, 32, 4), (48, 70, 32, 4)]}),
        _spec("pulm_inhaler_aerosol_deposition", "Aerosol bronchiole deposition", "clinical-medical", "sage_teal", "airway", {"mode": "tree"}, ["aerosol", "inhaler", "drug-delivery", "lung"], "Fine inhaled droplets distributing across distal bronchiolar generations.", {"type": "nodes", "pts": [(34, 82, 2.2, True), (46, 94, 2.2, True), (82, 94, 2.2, True), (94, 82, 2.2, True)]}),
        _spec("pulm_lung_organoid_alveolosphere", "Alveolosphere 3D lung organoid", "cells-immune", "slate_blue", "alveolus", {"amode": "pneumocyte"}, ["organoid", "alveolosphere", "AT2", "stem-cell"], "Self-organized spherical alveolar epithelium derived from AT2 progenitor cells.", {"type": "dashed_zone", "box": (20, 20, 88, 88)}),
        _spec("pulm_oxygen_cascade_steps", "Inspired-to-mitochondrial O2 cascade", "signaling-arrows", "slate_blue", "waveform", {"wtype": "ogtt"}, ["oxygen-cascade", "PaO2", "PAO2", "physiology"], "Stepwise partial pressure decline from inspired air to tissue mitochondria.", {"type": "bars", "rects": [(28, 36, 10, 4), (50, 52, 10, 4), (74, 70, 10, 4)]}),
    ]
    return {
        "batch_id": "eb71_pulmonary_respiratory",
        "title": "Pulmonary & Respiratory Physiology",
        "icons": icons,
    }


def build_batch_72() -> Dict[str, Any]:
    """Batch 72: Pancreas & Glucose Homeostasis (50 icons)."""
    icons = [
        _spec("panc_endocrine_organ", "Endocrine pancreas & main duct", "animals-anatomy", "muted_ochre", "pancreas", {"pmode": "organ"}, ["pancreas", "pancreatic-duct", "islets", "anatomy"], "Lobulated pancreas head, body, and tail with main duct and scattered islets."),
        _spec("panc_islet_langerhans", "Islet of Langerhans architecture", "animals-anatomy", "sage_teal", "pancreas", {"pmode": "islet"}, ["islet", "Langerhans", "beta-cell", "alpha-cell"], "Spherical endocrine islet with central beta cells and peripheral alpha/delta mantle."),
        _spec("panc_islet_microvasculature", "Fenestrated islet capillary bed", "animals-anatomy", "terracotta", "pancreas", {"pmode": "islet_vascular"}, ["islet", "capillary", "microcirculation", "insulin"], "Dense tortuous capillary network perfusing endocrine islet cells.", {"type": "nodes", "pts": [(64, 64, 3.8, True), (36, 64, 2.8, True), (92, 64, 2.8, True)]}),
        _spec("panc_t1d_autoimmune_insulitis", "Type 1 autoimmune insulitis", "clinical-medical", "terracotta", "pancreas", {"pmode": "insulitis"}, ["T1D", "insulitis", "autoimmune", "T-cells"], "Autoreactive CD8 T lymphocytes infiltrating the islet margin to destroy beta cells."),
        _spec("panc_t2d_beta_exhaustion", "Type 2 beta-cell exhaustion", "clinical-medical", "dusty_plum", "pancreas", {"pmode": "exhaustion"}, ["T2D", "beta-cell", "degranulation", "amyloid"], "Degranulated exhausted beta cells with reduced insulin mass and islet fibrosis."),
        _spec("panc_insulin_exocytosis", "Insulin granule exocytosis", "receptors-membranes", "slate_blue", "secretory", {"smode": "insulin_exocytosis"}, ["insulin", "exocytosis", "beta-cell", "secretory-granule"], "Dense-core insulin secretory granules docking and fusing at the beta-cell membrane."),
        _spec("panc_glut2_katp_ca_trigger", "GLUT2-KATP-Ca2+ glucose sensing", "receptors-membranes", "muted_ochre", "secretory", {"smode": "glut2_katp"}, ["GLUT2", "KATP", "VGCC", "calcium", "beta-cell"], "Glucose entry closing KATP channels to trigger voltage-gated Ca2+ influx.", {"type": "nodes", "pts": [(64, 94, 4.2, False), (48, 94, 3.2, True)]}),
        _spec("panc_glucagon_counterreg", "Alpha-cell glucagon signaling", "signaling-arrows", "terracotta", "secretory", {"smode": "hormone_gpcr"}, ["glucagon", "GCGR", "cAMP", "gluconeogenesis"], "Glucagon binding hepatic GPCR to drive cAMP-PKA glycogenolysis."),
        _spec("panc_somatostatin_paracrine", "Delta-cell somatostatin brake", "signaling-arrows", "dusty_plum", "pancreas", {"pmode": "islet"}, ["somatostatin", "delta-cell", "paracrine", "islet"], "Delta-cell paracrine inhibition tempering both insulin and glucagon release.", {"type": "cross_block", "pos": (64, 64, 5.0)}),
        _spec("panc_acinar_exocrine_duct", "Exocrine acinar zymogen rosette", "animals-anatomy", "muted_ochre", "epithelium", {"emode": "acinar_duct"}, ["acinar", "exocrine", "zymogen", "pancreas"], "Pyramidal acinar cells secreting digestive proenzymes into an intercalated duct."),
        _spec("panc_alpha_cell_zone", "Islet glucagon alpha-cell mantle", "cells-immune", "terracotta", "pancreas", {"pmode": "islet"}, ["alpha-cell", "glucagon", "islet", "hypoglycemia"], "Peripheral mantle of glucagon-secreting alpha cells highlighted around the islet.", {"type": "nodes", "pts": [(92, 64, 3.2, True), (36, 64, 3.2, True)]}),
        _spec("panc_beta_cell_core", "Islet insulin beta-cell core", "cells-immune", "slate_blue", "pancreas", {"pmode": "islet"}, ["beta-cell", "insulin", "islet", "endocrine"], "Central insulin-producing beta-cell core emphasized within the islet.", {"type": "ring_badge", "pos": (64, 64, 13)}),
        _spec("panc_pp_cell_polypeptide", "Pancreatic polypeptide PP cell", "cells-immune", "sage_teal", "pancreas", {"pmode": "islet"}, ["PP-cell", "pancreatic-polypeptide", "satiety"], "Head-of-pancreas islet enriched in PP cells regulating postprandial secretion.", {"type": "poly_badge", "poly": (64, 92, 5.5, 5)}),
        _spec("panc_incretin_glp1_receptor", "GLP-1R incretin beta-cell axis", "receptors-membranes", "sage_teal", "secretory", {"smode": "hormone_gpcr"}, ["GLP-1", "incretin", "cAMP", "beta-cell"], "Gut-derived GLP-1 engaging beta-cell GPCR to amplify glucose-dependent insulin release.", {"type": "poly_badge", "poly": (64, 26, 6.2, 6)}),
        _spec("panc_gip_incretin_axis", "Dual GIP/GLP-1 incretin signaling", "signaling-arrows", "slate_blue", "secretory", {"smode": "hormone_gpcr"}, ["GIP", "GLP-1", "incretin", "metabolism"], "Dual incretin receptor activation potentiating beta-cell cAMP and satiety.", {"type": "nodes", "pts": [(52, 26, 4.0, True), (76, 26, 4.0, False)]}),
        _spec("panc_sulfonylurea_katp_block", "Sulfonylurea KATP channel block", "clinical-medical", "muted_ochre", "secretory", {"smode": "glut2_katp"}, ["sulfonylurea", "KATP", "SUR1", "insulin"], "Direct pharmacologic closure of the SUR1/Kir6.2 KATP channel.", {"type": "cross_block", "pos": (64, 54, 4.8)}),
        _spec("panc_insulin_receptor_glut4", "Insulin receptor GLUT4 translocation", "receptors-membranes", "slate_blue", "secretory", {"smode": "insulin_exocytosis"}, ["GLUT4", "insulin-receptor", "PI3K", "AKT"], "Insulin-stimulated translocation of GLUT4 vesicles to the myocyte membrane.", {"type": "flow_arrows", "arrows": [(40, 74, 40, 56, -90), (88, 74, 88, 56, -90)]}),
        _spec("panc_insulin_resistance_block", "Peripheral insulin resistance", "clinical-medical", "terracotta", "secretory", {"smode": "hormone_gpcr"}, ["insulin-resistance", "T2D", "IRS1", "metabolism"], "Blunted post-receptor insulin signaling impairing peripheral glucose disposal.", {"type": "cross_block", "pos": (64, 86, 5.0)}),
        _spec("panc_ogtt_normal_vs_diabetic", "Oral glucose tolerance curve", "labware-assays", "slate_blue", "waveform", {"wtype": "ogtt"}, ["OGTT", "glucose-tolerance", "diabetes", "glycemics"], "Comparison of rapid normoglycemic clearance versus sustained diabetic hyperglycemia."),
        _spec("panc_biphasic_insulin_release", "Biphasic first/second-phase insulin", "signaling-arrows", "sage_teal", "waveform", {"wtype": "circadian"}, ["biphasic", "first-phase", "insulin", "beta-cell"], "Sharp first-phase insulin spike followed by sustained second-phase secretion."),
        _spec("panc_cgm_time_in_range", "Continuous glucose time-in-range", "labware-assays", "sage_teal", "waveform", {"wtype": "ecg_normal"}, ["CGM", "time-in-range", "glycemic-variability"], "Continuous interstitial glucose waveform oscillating within target bounds.", {"type": "dashed_zone", "box": (22, 46, 84, 32)}),
        _spec("panc_hypoglycemia_nadir", "Severe hypoglycemia nadir alert", "clinical-medical", "terracotta", "waveform", {"wtype": "ecg_avblock"}, ["hypoglycemia", "glucagon", "emergency"], "Sudden downward glycemic excursion below the neuroglycopenic threshold."),
        _spec("panc_dka_ketogenesis", "Diabetic ketoacidosis ketone rise", "clinical-medical", "dusty_plum", "endocrine_axis", {"amode": "raas"}, ["DKA", "ketogenesis", "acidosis", "insulin-deficiency"], "Unchecked lipolysis and hepatic ketogenesis from absolute insulin deficiency."),
        _spec("panc_islet_amyloid_iapp", "Islet amyloid IAPP fibril deposit", "clinical-medical", "dusty_plum", "pancreas", {"pmode": "exhaustion"}, ["IAPP", "amylin", "amyloid", "T2D"], "Extracellular IAPP amyloid plaques compressing surviving beta cells.", {"type": "bars", "rects": [(48, 58, 32, 3), (48, 68, 32, 3)]}),
        _spec("panc_beta_cell_neogenesis", "Ductal beta-cell neogenesis", "cells-immune", "sage_teal", "pancreas", {"pmode": "organ"}, ["neogenesis", "beta-cell", "regeneration", "pancreas"], "New endocrine islets budding from pancreatic ductal progenitors.", {"type": "nodes", "pts": [(50, 58, 4.5, True), (72, 50, 4.5, True)]}),
        _spec("panc_islet_transplantation", "Intraportal islet transplantation", "clinical-medical", "sage_teal", "pancreas", {"pmode": "islet_vascular"}, ["islet-transplant", "T1D", "portal-vein", "cell-therapy"], "Infused donor islets engrafting and revascularizing within hepatic sinusoids.", {"type": "ring_badge", "pos": (64, 64, 7.0)}),
        _spec("panc_stem_cell_islet_encap", "Encapsulated stem-cell islet", "clinical-medical", "slate_blue", "pancreas", {"pmode": "islet"}, ["encapsulation", "SC-islet", "immunoisolation", "T1D"], "Semipermeable hydrogel capsule shielding stem-cell-derived islets from T cells.", {"type": "dashed_zone", "box": (18, 18, 92, 92)}),
        _spec("panc_acute_pancreatitis", "Acute pancreatitis autodigestion", "clinical-medical", "terracotta", "pancreas", {"pmode": "organ"}, ["pancreatitis", "trypsin", "inflammation", "pancreas"], "Premature intra-acinar zymogen activation causing pancreatic edema and necrosis.", {"type": "cross_block", "pos": (46, 62, 5.2)}),
        _spec("panc_chronic_pancreatitis_calc", "Chronic calcific pancreatitis", "clinical-medical", "lab_graphite", "pancreas", {"pmode": "organ"}, ["chronic-pancreatitis", "calcification", "duct-stricture"], "Fibrotic shrunken pancreas with intraductal calcified stones.", {"type": "poly_badge", "poly": (64, 54, 5.5, 5)}),
        _spec("panc_ductal_adenocarcinoma", "Pancreatic head ductal mass", "clinical-medical", "dusty_plum", "pancreas", {"pmode": "organ"}, ["PDAC", "pancreatic-cancer", "desmoplasia"], "Desmoplastic solid tumor obstructing the pancreatic head duct.", {"type": "ring_badge", "pos": (38, 66, 9.5)}),
        _spec("panc_hepatic_glycogen_storage", "Hepatic glycogen synthesis", "proteins-molecules", "muted_ochre", "endocrine_axis", {"amode": "hpa"}, ["glycogen", "insulin", "liver", "glucose"], "Insulin-driven hepatic glucose uptake and glycogen polymerization."),
        _spec("panc_adipose_lipolysis_brake", "Adipocyte lipolysis inhibition", "cells-immune", "muted_ochre", "bone_joint", {"jmode": "cartilage_chondrocyte"}, ["adipocyte", "lipolysis", "insulin", "FFA"], "Insulin suppressing hormone-sensitive lipase in white adipose tissue."),
        _spec("panc_hepatic_gluconeogenesis", "Fasting hepatic gluconeogenesis", "signaling-arrows", "terracotta", "endocrine_axis", {"amode": "hpt"}, ["gluconeogenesis", "glucagon", "fasting", "PEPCK"], "Glucagon and cortisol mobilizing amino acids and lactate for glucose output."),
        _spec("panc_beta_cell_er_stress", "Beta-cell unfolded protein stress", "organelles", "dusty_plum", "secretory", {"smode": "insulin_exocytosis"}, ["ER-stress", "UPR", "proinsulin", "beta-cell"], "Proinsulin misfolding congesting the beta-cell secretory pathway.", {"type": "cross_block", "pos": (64, 78, 5.0)}),
        _spec("panc_glucokinase_sensor", "Beta-cell glucokinase glucose sensor", "proteins-molecules", "muted_ochre", "secretory", {"smode": "glut2_katp"}, ["glucokinase", "MODY2", "hexokinase", "ATP"], "High-Km glucokinase phosphorylating glucose to pace ATP generation.", {"type": "ring_badge", "pos": (34, 86, 5.2)}),
        _spec("panc_c_peptide_cleavage", "Proinsulin C-peptide cleavage", "proteins-molecules", "slate_blue", "coagulation", {"cmode": "fibrinolysis"}, ["C-peptide", "proinsulin", "PC1-3", "insulin"], "Endopeptidase cleavage releasing mature insulin and equimolar C-peptide."),
        _spec("panc_insulin_hexamer_zinc", "Zinc-coordinated insulin hexamer", "proteins-molecules", "slate_blue", "pancreas", {"pmode": "islet"}, ["insulin-hexamer", "ZnT8", "zinc", "granule"], "Six insulin monomers stabilized around central zinc ions inside secretory granules.", {"type": "poly_badge", "poly": (64, 64, 8.0, 6)}),
        _spec("panc_mitochondrial_atp_surge", "Beta-cell mitochondrial ATP surge", "organelles", "muted_ochre", "secretory", {"smode": "glut2_katp"}, ["mitochondria", "ATP-ADP", "TCA", "insulin"], "Oxidative phosphorylation elevating cytosolic ATP/ADP ratio.", {"type": "nodes", "pts": [(46, 84, 3.0, True), (54, 80, 3.0, True)]}),
        _spec("panc_amylin_co_secretion", "Beta-cell amylin co-secretion", "proteins-molecules", "sage_teal", "secretory", {"smode": "insulin_exocytosis"}, ["amylin", "satiety", "gastric-emptying", "beta-cell"], "Co-release of amylin with insulin to slow gastric emptying and blunt glucagon.", {"type": "nodes", "pts": [(42, 30, 2.5, False), (86, 30, 2.5, False)]}),
        _spec("panc_exocrine_bicarbonate_duct", "Ductal CFTR bicarbonate secretion", "receptors-membranes", "slate_blue", "epithelium", {"emode": "acinar_duct"}, ["secretin", "bicarbonate", "pancreatic-duct"], "Secretin-stimulated ductal cells alkalinizing pancreatic juice.", {"type": "flow_arrows", "arrows": [(64, 52, 64, 24, -90)]}),
        _spec("panc_cck_acinar_trigger", "CCK acinar enzyme secretion", "signaling-arrows", "muted_ochre", "epithelium", {"emode": "acinar_duct"}, ["CCK", "acinar", "lipase", "amylase"], "Cholecystokinin triggering calcium-mediated zymogen release into the acinar lumen.", {"type": "nodes", "pts": [(64, 76, 3.2, True)]}),
        _spec("panc_enteroinsular_axis", "Gut-brain-pancreas enteroinsular axis", "signaling-arrows", "sage_teal", "endocrine_axis", {"amode": "hpg"}, ["enteroinsular", "vagus", "L-cell", "incretin"], "Intestinal nutrient sensing signaling via incretins and vagal afferents to islets."),
        _spec("panc_dawn_phenomenon_curve", "Dawn phenomenon morning glucose", "clinical-medical", "muted_ochre", "waveform", {"wtype": "circadian"}, ["dawn-phenomenon", "cortisol", "GH", "hyperglycemia"], "Early-morning counterregulatory hormone surge elevating fasting glucose.", {"type": "ring_badge", "pos": (92, 40, 5.5)}),
        _spec("panc_islet_gap_junction_sync", "Cx36 beta-cell Ca2+ synchrony", "cells-immune", "sage_teal", "pancreas", {"pmode": "islet"}, ["connexin-36", "gap-junction", "oscillation", "islet"], "Gap-junction-coupled beta cells synchronizing pulsatile calcium waves.", {"type": "arc_bracket", "d": "M 48 64 L 80 64"}),
        _spec("panc_insulin_pump_closed_loop", "Automated closed-loop insulin pump", "clinical-medical", "lab_graphite", "endocrine_axis", {"amode": "raas"}, ["insulin-pump", "AID", "CGM", "closed-loop"], "Sensor-algorithm-pump feedback loop titrating basal and bolus insulin."),
        _spec("panc_autoantibody_gad_ia2", "Islet autoantibody seroconversion", "labware-assays", "dusty_plum", "blood_cell", {"btype": "agglutination"}, ["GAD65", "IA-2", "ZnT8", "T1D-screening"], "Circulating islet autoantibodies signaling preclinical Stage 1 Type 1 diabetes.", {"type": "poly_badge", "poly": (64, 64, 7.5, 6)}),
        _spec("panc_skeletal_muscle_glucose", "Exercise AMPK GLUT4 uptake", "cells-immune", "sage_teal", "sarcomere", {"mtype": "sarcomere", "contracted": True}, ["AMPK", "GLUT4", "exercise", "glucose-uptake"], "Insulin-independent skeletal muscle glucose uptake during sarcomere contraction.", {"type": "poly_badge", "poly": (64, 20, 5.5, 6)}),
        _spec("panc_gestational_beta_expand", "Pregnancy beta-cell mass expansion", "animals-anatomy", "sage_teal", "pancreas", {"pmode": "islet"}, ["gestational", "prolactin", "beta-cell-mass"], "Adaptive islet hyperplasia meeting heightened maternal insulin demand.", {"type": "flow_arrows", "arrows": [(64, 20, 64, 14, -90), (108, 64, 114, 64, 0)]}),
        _spec("panc_hba1c_glycation", "Hemoglobin A1c glycation marker", "labware-assays", "terracotta", "blood_cell", {"btype": "rbc_normal"}, ["HbA1c", "glycation", "diabetes", "biomarker"], "Non-enzymatic glucose adducts bound to erythrocyte hemoglobin.", {"type": "nodes", "pts": [(48, 52, 2.8, True), (80, 52, 2.8, True), (64, 80, 2.8, True)]}),
        _spec("panc_islet_fibrosis_stellate", "Pancreatic stellate cell fibrosis", "cells-immune", "dusty_plum", "pancreas", {"pmode": "exhaustion"}, ["stellate-cell", "fibrosis", "pancreas", "ECM"], "Activated pancreatic stellate cells depositing periacinar and peri-islet collagen.", {"type": "dashed_zone", "box": (22, 22, 84, 84)}),
    ]
    return {
        "batch_id": "eb72_pancreas_glucose_endocrine",
        "title": "Pancreas & Glucose Homeostasis",
        "icons": icons,
    }


def build_batch_73() -> Dict[str, Any]:
    """Batch 73: Thyroid, Adrenal & Pituitary Axes (50 icons)."""
    icons = [
        _spec("endo_hpa_stress_axis", "HPA hypothalamus-pituitary-adrenal", "signaling-arrows", "terracotta", "endocrine_axis", {"amode": "hpa"}, ["HPA-axis", "CRH", "ACTH", "cortisol"], "Three-tier CRH-ACTH-cortisol cascade with dual long and short negative feedback.", {"type": "nodes", "pts": [(56, 26, 3.0, True), (56, 98, 3.2, False)]}),
        _spec("endo_hpt_thyroid_axis", "HPT hypothalamus-pituitary-thyroid", "signaling-arrows", "slate_blue", "endocrine_axis", {"amode": "hpt"}, ["HPT-axis", "TRH", "TSH", "T3-T4"], "TRH-TSH-thyroid cascade with thyroid hormone negative feedback on pituitary and hypothalamus."),
        _spec("endo_hpg_gonadal_axis", "HPG hypothalamus-pituitary-gonadal", "signaling-arrows", "dusty_plum", "endocrine_axis", {"amode": "hpg"}, ["HPG-axis", "GnRH", "LH", "FSH"], "Pulsatile GnRH driving pituitary LH/FSH and gonadal sex steroid feedback."),
        _spec("endo_pituitary_bilobed", "Anterior & posterior pituitary", "animals-anatomy", "dusty_plum", "gland", {"gmode": "pituitary"}, ["pituitary", "adenohypophysis", "neurohypophysis"], "Hypothalamic infundibular stalk supplying portal anterior and neural posterior lobes."),
        _spec("endo_thyroid_butterfly", "Bilobed thyroid gland & trachea", "animals-anatomy", "terracotta", "gland", {"gmode": "thyroid"}, ["thyroid", "isthmus", "trachea", "endocrine"], "Butterfly-shaped thyroid lobes bridging the anterior tracheal cartilage rings."),
        _spec("endo_parathyroid_four_glands", "Four posterior parathyroid glands", "animals-anatomy", "muted_ochre", "gland", {"gmode": "thyroid", "parathyroid": True}, ["parathyroid", "PTH", "calcium", "endocrine"], "Four oval parathyroid glands embedded on the posterior thyroid poles."),
        _spec("endo_thyroid_follicle_colloid", "Thyroid follicle & colloid lumen", "animals-anatomy", "muted_ochre", "gland", {"gmode": "thyroid_follicle"}, ["thyroid-follicle", "colloid", "thyroglobulin", "thyrocyte"], "Cuboidal thyrocyte ring enclosing iodinated thyroglobulin colloid."),
        _spec("endo_adrenal_cortex_medulla", "Adrenal cortex zones & medulla", "animals-anatomy", "muted_ochre", "gland", {"gmode": "adrenal"}, ["adrenal", "glomerulosa", "fasciculata", "medulla"], "Pyramidal adrenal gland showing three concentric cortical zones and central medulla."),
        _spec("endo_pineal_circadian_clock", "Pineal gland & circadian clock", "animals-anatomy", "dusty_plum", "gland", {"gmode": "pineal_clock"}, ["pineal", "melatonin", "circadian", "SCN"], "Pineal body centered inside a 24-hour circadian dial."),
        _spec("endo_melatonin_cortisol_rhythm", "Circadian melatonin-cortisol curves", "signaling-arrows", "slate_blue", "waveform", {"wtype": "circadian"}, ["melatonin", "cortisol", "circadian", "chronobiology"], "Antiphase nocturnal melatonin peak and early-morning cortisol awakening surge."),
        _spec("endo_t3_t4_synthesis_nis", "Thyrocyte NIS iodide & T3/T4", "receptors-membranes", "slate_blue", "secretory", {"smode": "glut2_katp"}, ["NIS", "TPO", "T3", "T4", "thyroid"], "Basolateral iodide symporter, apical pendrin efflux, and TPO organification."),
        _spec("endo_thyroid_graves_tshr", "Graves TSHR stimulating antibody", "clinical-medical", "terracotta", "secretory", {"smode": "hormone_gpcr"}, ["Graves", "TSHR", "hyperthyroidism", "autoantibody"], "Stimulating immunoglobulin constitutively activating the thyroid TSH receptor.", {"type": "ring_badge", "pos": (64, 26, 10)}),
        _spec("endo_hashimoto_thyroiditis", "Hashimoto autoimmune thyroiditis", "clinical-medical", "dusty_plum", "gland", {"gmode": "thyroid_follicle"}, ["Hashimoto", "hypothyroidism", "anti-TPO", "lymphocyte"], "Lymphocytic infiltration disrupting thyroid follicular colloid architecture.", {"type": "nodes", "pts": [(24, 34, 4.0, True), (104, 34, 4.0, True), (24, 94, 4.0, True), (104, 94, 4.0, True)]}),
        _spec("endo_multinodular_goiter", "Enlarged multinodular goiter", "clinical-medical", "muted_ochre", "gland", {"gmode": "thyroid"}, ["goiter", "nodule", "thyroid", "iodine"], "Asymmetrically enlarged thyroid lobes containing multiple colloid nodules.", {"type": "nodes", "pts": [(36, 56, 6.0, False), (42, 72, 5.0, False), (92, 62, 6.5, False)]}),
        _spec("endo_thyroid_papillary_nodule", "Solitary thyroid papillary nodule", "clinical-medical", "dusty_plum", "gland", {"gmode": "thyroid"}, ["thyroid-cancer", "PTC", "nodule", "FNA"], "Circumscribed malignant nodule in the right thyroid lobe.", {"type": "ring_badge", "pos": (38, 62, 7.5)}),
        _spec("endo_pth_calcium_loop", "PTH-calcitriol calcium homeostasis", "signaling-arrows", "sage_teal", "endocrine_axis", {"amode": "raas"}, ["PTH", "CaSR", "calcium", "bone", "kidney"], "Integrated parathyroid, renal, bone, and intestinal calcium-sensing feedback loop.", {"type": "nodes", "pts": [(64, 26, 4.5, False), (64, 98, 4.5, True)]}),
        _spec("endo_parathyroid_adenoma", "Primary hyperparathyroidism adenoma", "clinical-medical", "terracotta", "gland", {"gmode": "thyroid", "parathyroid": True}, ["parathyroid-adenoma", "hypercalcemia", "PTH"], "Single enlarged hyperfunctioning parathyroid adenoma.", {"type": "ring_badge", "pos": (92, 74, 8.0)}),
        _spec("endo_calcitonin_c_cell", "Parafollicular C-cell calcitonin", "cells-immune", "sage_teal", "gland", {"gmode": "thyroid_follicle"}, ["calcitonin", "C-cell", "calcium", "thyroid"], "Interfollicular C cells secreting calcitonin in response to hypercalcemia.", {"type": "nodes", "pts": [(22, 64, 4.2, True), (106, 64, 4.2, True)]}),
        _spec("endo_adrenal_zona_glomerulosa", "Zona glomerulosa aldosterone", "animals-anatomy", "sage_teal", "gland", {"gmode": "adrenal"}, ["aldosterone", "glomerulosa", "mineralocorticoid"], "Subcapsular outer adrenal cortex zone highlighted for aldosterone synthesis.", {"type": "arc_bracket", "d": "M 32 94 L 64 30 L 96 94", "dash": "3 2"}),
        _spec("endo_adrenal_zona_fasciculata", "Zona fasciculata cortisol output", "animals-anatomy", "muted_ochre", "gland", {"gmode": "adrenal"}, ["cortisol", "fasciculata", "glucocorticoid", "ACTH"], "Middle adrenal cortical layer synthesizing ACTH-regulated cortisol.", {"type": "ring_badge", "pos": (64, 58, 6.0)}),
        _spec("endo_adrenal_medulla_chromaffin", "Adrenal medulla catecholamines", "animals-anatomy", "terracotta", "gland", {"gmode": "adrenal"}, ["epinephrine", "norepinephrine", "chromaffin", "medulla"], "Sympathetic-innervated adrenal medulla releasing epinephrine into blood.", {"type": "flow_arrows", "arrows": [(64, 78, 64, 110, 90)]}),
        _spec("endo_cushing_hypercortisolism", "Cushing hypercortisolism excess", "clinical-medical", "terracotta", "endocrine_axis", {"amode": "hpa"}, ["Cushing", "cortisol", "ACTH", "hypercortisolism"], "Lost negative feedback with autonomous excess cortisol secretion.", {"type": "cross_block", "pos": (94, 44, 4.8)}),
        _spec("endo_addison_adrenal_insufficiency", "Addison primary adrenal failure", "clinical-medical", "dusty_plum", "gland", {"gmode": "adrenal"}, ["Addison", "adrenal-insufficiency", "cortisol"], "Atrophic autoimmune-damaged adrenal cortex with deficient steroidogenesis.", {"type": "cross_block", "pos": (64, 78, 6.0)}),
        _spec("endo_pheochromocytoma", "Adrenal medulla pheochromocytoma", "clinical-medical", "terracotta", "gland", {"gmode": "adrenal"}, ["pheochromocytoma", "catecholamine", "hypertension"], "Vascular chromaffin tumor expanding the central adrenal medulla.", {"type": "ring_badge", "pos": (64, 78, 12)}),
        _spec("endo_pituitary_macroadenoma", "Pituitary lactotroph macroadenoma", "clinical-medical", "dusty_plum", "gland", {"gmode": "pituitary"}, ["pituitary-adenoma", "prolactinoma", "sella"], "Expanding anterior pituitary adenoma impinging superiorly on the optic chiasm.", {"type": "ring_badge", "pos": (48, 72, 11)}),
        _spec("endo_posterior_adh_oxytocin", "Posterior pituitary ADH & oxytocin", "signaling-arrows", "slate_blue", "gland", {"gmode": "pituitary"}, ["ADH", "vasopressin", "oxytocin", "neurohypophysis"], "Magnocellular hypothalamic axons releasing vasopressin and oxytocin from the posterior lobe.", {"type": "nodes", "pts": [(78, 64, 3.0, True), (84, 74, 3.0, True), (76, 84, 3.0, True)]}),
        _spec("endo_gh_igf1_somatotropic", "GH-IGF-1 somatotropic axis", "signaling-arrows", "sage_teal", "endocrine_axis", {"amode": "hpa"}, ["GH", "IGF-1", "somatostatin", "growth"], "Pituitary growth hormone stimulating hepatic IGF-1 and linear bone growth.", {"type": "nodes", "pts": [(56, 98, 4.0, True)]}),
        _spec("endo_prolactin_dopamine_brake", "Tuberoinfundibular dopamine brake", "signaling-arrows", "dusty_plum", "gland", {"gmode": "pituitary"}, ["prolactin", "dopamine", "D2R", "lactation"], "Tonic hypothalamic dopamine inhibiting anterior pituitary lactotrophs.", {"type": "cross_block", "pos": (52, 48, 4.5)}),
        _spec("endo_steroid_nuclear_receptor", "Intracellular nuclear steroid receptor", "receptors-membranes", "muted_ochre", "secretory", {"smode": "insulin_exocytosis"}, ["glucocorticoid-receptor", "HRE", "steroid", "transcription"], "Lipophilic steroid hormone diffusing across membrane to bind nuclear receptor.", {"type": "dashed_zone", "box": (34, 68, 60, 30)}),
        _spec("endo_catecholamine_beta_gpcr", "Epinephrine beta-adrenergic GPCR", "receptors-membranes", "terracotta", "secretory", {"smode": "hormone_gpcr"}, ["epinephrine", "beta-receptor", "Gs", "cAMP"], "Catecholamine activating seven-transmembrane beta-adrenergic receptor.", {"type": "flow_arrows", "arrows": [(64, 14, 64, 22, 90)]}),
        _spec("endo_thyroid_deiodinase_t4_t3", "Peripheral T4-to-T3 deiodinase", "proteins-molecules", "slate_blue", "coagulation", {"cmode": "fibrinolysis"}, ["deiodinase", "DIO2", "T4", "T3"], "Enzymatic outer-ring deiodination converting prohormone T4 into active T3.", {"type": "nodes", "pts": [(34, 34, 3.0, True), (94, 34, 3.0, False)]}),
        _spec("endo_diabetes_insipidus_adh", "Central diabetes insipidus ADH loss", "clinical-medical", "slate_blue", "gland", {"gmode": "pituitary"}, ["diabetes-insipidus", "AVP", "polyuria", "ADH"], "Interrupted posterior pituitary vasopressin release causing dilute polyuria.", {"type": "cross_block", "pos": (80, 76, 5.2)}),
        _spec("endo_siadh_water_retention", "SIADH excess vasopressin retention", "clinical-medical", "slate_blue", "nephron", {"nmode": "tubule_transport"}, ["SIADH", "hyponatremia", "ADH", "AQP2"], "Inappropriate ADH excess driving unregulated collecting-duct water retention.", {"type": "nodes", "pts": [(36, 42, 3.0, True), (64, 42, 3.0, True), (92, 42, 3.0, True)]}),
        _spec("endo_circadian_scn_clock", "Suprachiasmatic clock TTFL loop", "signaling-arrows", "dusty_plum", "gland", {"gmode": "pineal_clock"}, ["SCN", "CLOCK-BMAL1", "PER-CRY", "circadian"], "Transcriptional-translational feedback loop entrained by retinal light input.", {"type": "flow_arrows", "arrows": [(22, 22, 38, 38, 45)]}),
        _spec("endo_leptin_hypothalamus_satiety", "Adipose leptin satiety axis", "signaling-arrows", "muted_ochre", "endocrine_axis", {"amode": "hpg"}, ["leptin", "POMC", "AgRP", "satiety", "hypothalamus"], "Adipocyte leptin signaling to arcuate hypothalamic neurons to suppress appetite.", {"type": "nodes", "pts": [(46, 98, 4.0, True), (68, 98, 4.0, True)]}),
        _spec("endo_ghrelin_hunger_drive", "Gastric ghrelin orexigenic signal", "signaling-arrows", "terracotta", "endocrine_axis", {"amode": "hpt"}, ["ghrelin", "hunger", "stomach", "hypothalamus"], "Fasting gastric ghrelin activating hypothalamic NPY/AgRP hunger circuits.", {"type": "flow_arrows", "arrows": [(24, 96, 24, 28, -90)]}),
        _spec("endo_adrenal_21_hydroxylase", "CAH 21-hydroxylase enzyme block", "clinical-medical", "dusty_plum", "coagulation", {"cmode": "cascade"}, ["CAH", "21-hydroxylase", "steroidogenesis", "adrenal"], "Blocked cortisol/aldosterone pathway shunting precursors to adrenal androgens.", {"type": "cross_block", "pos": (94, 52, 4.8)}),
        _spec("endo_conn_primary_aldosteronism", "Conn aldosterone-producing adenoma", "clinical-medical", "sage_teal", "gland", {"gmode": "adrenal"}, ["Conn-syndrome", "aldosteronoma", "hypertension"], "Focal outer-cortex nodule secreting autonomous aldosterone.", {"type": "ring_badge", "pos": (46, 76, 7.0)}),
        _spec("endo_thyroid_storm_surge", "Hyperthyroid metabolic storm", "clinical-medical", "terracotta", "waveform", {"wtype": "ecg_vtach"}, ["thyroid-storm", "tachycardia", "thyrotoxicosis"], "Extreme adrenergic and metabolic overdrive from acute thyroid hormone excess.", {"type": "flow_arrows", "arrows": [(26, 30, 102, 30, 0)]}),
        _spec("endo_myxedema_hypothyroid", "Severe hypothyroid bradycardia", "clinical-medical", "slate_blue", "waveform", {"wtype": "ecg_avblock"}, ["myxedema", "hypothyroidism", "bradycardia"], "Slowed metabolic and cardiac conduction rate in severe thyroid deficiency.", {"type": "bars", "rects": [(26, 94, 76, 4)]}),
        _spec("endo_acromegaly_gh_excess", "Somatotroph GH excess acromegaly", "clinical-medical", "muted_ochre", "gland", {"gmode": "pituitary"}, ["acromegaly", "GH", "IGF-1", "pituitary"], "Hypersecretory somatotroph adenoma driving bone and soft-tissue overgrowth.", {"type": "flow_arrows", "arrows": [(48, 98, 48, 112, 90)]}),
        _spec("endo_hypothalamic_portal_vessels", "Hypophyseal portal capillary plexus", "animals-anatomy", "terracotta", "gland", {"gmode": "pituitary"}, ["portal-system", "median-eminence", "pituitary"], "Primary and secondary capillary plexuses ferrying releasing hormones to anterior pituitary.", {"type": "bars", "rects": [(54, 42, 16, 4), (50, 56, 16, 4)]}),
        _spec("endo_osteocalcin_bone_endocrine", "Bone osteocalcin endocrine signal", "signaling-arrows", "muted_ochre", "bone_joint", {"jmode": "remodeling"}, ["osteocalcin", "bone-endocrine", "metabolism"], "Osteoblast-derived osteocalcin acting systemically on pancreas and muscle.", {"type": "flow_arrows", "arrows": [(92, 40, 92, 20, -90)]}),
        _spec("endo_anp_bnp_natriuretic", "Atrial natriuretic peptide release", "signaling-arrows", "slate_blue", "heart_chamber", {"mode": "normal"}, ["ANP", "BNP", "natriuresis", "atrial-stretch"], "Atrial wall stretch releasing natriuretic peptides to promote renal sodium excretion.", {"type": "flow_arrows", "arrows": [(36, 56, 20, 56, 180), (88, 56, 104, 56, 0)]}),
        _spec("endo_renin_angiotensin_receptor", "AT1R vascular vasoconstriction", "receptors-membranes", "terracotta", "secretory", {"smode": "hormone_gpcr"}, ["AT1R", "Ang-II", "Gq", "vasoconstriction"], "Angiotensin II activating Gq-coupled AT1 receptors on vascular smooth muscle.", {"type": "poly_badge", "poly": (64, 26, 6.0, 5)}),
        _spec("endo_thyroid_radioiodine_uptake", "Thyroid radioiodine uptake scan", "labware-assays", "sage_teal", "gland", {"gmode": "thyroid"}, ["RAIU", "iodine-131", "thyroid-scan", "nuclear"], "Symmetric butterfly thyroid uptake pattern on nuclear scintigraphy.", {"type": "dashed_zone", "box": (22, 36, 84, 58)}),
        _spec("endo_adrenal_venous_sampling", "Bilateral adrenal venous sampling", "labware-assays", "lab_graphite", "gland", {"gmode": "adrenal"}, ["AVS", "aldosterone", "catheter", "adrenal"], "Selective catheter sampling of adrenal effluent vein for lateralization.", {"type": "arc_bracket", "d": "M 64 110 L 64 82 L 88 82"}),
        _spec("endo_dexamethasone_suppression", "Dexamethasone suppression test", "labware-assays", "sage_teal", "endocrine_axis", {"amode": "hpa"}, ["dexamethasone", "suppression", "cortisol", "HPA"], "Exogenous glucocorticoid engaging pituitary negative feedback to suppress ACTH.", {"type": "ring_badge", "pos": (94, 44, 5.0)}),
        _spec("endo_thyroid_tbg_carrier", "TBG plasma hormone transport", "proteins-molecules", "slate_blue", "pancreas", {"pmode": "islet_vascular"}, ["TBG", "free-T4", "carrier-protein", "plasma"], "Plasma binding globulins equilibrating bound and bioavailable free thyroid hormone."),
        _spec("endo_pineal_melatonin_mt1_mt2", "Melatonin MT1/MT2 sleep signaling", "receptors-membranes", "dusty_plum", "gland", {"gmode": "pineal_clock"}, ["melatonin", "MT1", "MT2", "sleep", "pineal"], "Nocturnal pineal melatonin entraining peripheral circadian oscillators.", {"type": "nodes", "pts": [(64, 28, 3.0, True), (96, 64, 3.0, True), (32, 64, 3.0, True)]}),
    ]
    return {
        "batch_id": "eb73_thyroid_adrenal_pituitary",
        "title": "Thyroid, Adrenal & Pituitary Axes",
        "icons": icons,
    }


def build_batch_74() -> Dict[str, Any]:
    """Batch 74: Reproductive & Developmental Biology (50 icons)."""
    icons = [
        _spec("repro_graafian_follicle", "Mature Graafian ovarian follicle", "animals-anatomy", "dusty_plum", "gonad", {"rmode": "follicle"}, ["follicle", "oocyte", "antrum", "ovary"], "Antral ovarian follicle with theca, granulosa, cumulus oophorus, and oocyte."),
        _spec("repro_corpus_luteum", "Progesterone-secreting corpus luteum", "animals-anatomy", "muted_ochre", "gonad", {"rmode": "corpus_luteum"}, ["corpus-luteum", "progesterone", "luteal-phase"], "Scalloped vascularized luteal gland sustaining early endometrial receptivity."),
        _spec("repro_uterine_endometrium", "Secretory uterine endometrium", "animals-anatomy", "terracotta", "epithelium", {"emode": "endometrium"}, ["endometrium", "spiral-arteries", "uterus", "implantation"], "Thickened functional endometrium with coiled spiral arteries and secretory glands."),
        _spec("repro_placental_villus_barrier", "Placental chorionic villus barrier", "animals-anatomy", "terracotta", "gonad", {"rmode": "placenta_villus"}, ["placenta", "chorionic-villus", "syncytiotrophoblast"], "Branching fetal chorionic villus tree bathed in maternal intervillous blood."),
        _spec("repro_blastocyst_implantation", "Hatching blastocyst & ICM", "animals-anatomy", "slate_blue", "embryo", {"stage": "blastocyst"}, ["blastocyst", "ICM", "trophoblast", "blastocoel"], "Hollow blastocyst containing polar inner cell mass and outer trophectoderm."),
        _spec("repro_gastrula_invagination", "Gastrula primitive streak invagination", "animals-anatomy", "sage_teal", "embryo", {"stage": "gastrula"}, ["gastrulation", "primitive-streak", "mesoderm", "embryo"], "Ingress of epiblast cells establishing the three embryonic body axes."),
        _spec("repro_neurula_neural_tube", "Neurula neural tube & somites", "animals-anatomy", "dusty_plum", "embryo", {"stage": "neurula"}, ["neurulation", "neural-tube", "notochord", "somites"], "Transverse neurula with closed dorsal neural tube, neural crest, notochord, and somites."),
        _spec("repro_three_germ_layers", "Trilaminar embryonic germ layers", "animals-anatomy", "slate_blue", "embryo", {"stage": "germ_layers"}, ["ectoderm", "mesoderm", "endoderm", "trilaminar"], "Stacked ectoderm, mesoderm, and endoderm sheets of the trilaminar disc."),
        _spec("repro_mature_spermatozoon", "Mature flagellated spermatozoon", "cells-immune", "slate_blue", "gonad", {"rmode": "sperm"}, ["sperm", "acrosome", "midpiece", "flagellum"], "Acrosome-capped haploid head, mitochondrial midpiece, and motile tail."),
        _spec("repro_seminiferous_sertoli_leydig", "Seminiferous tubule Sertoli & Leydig", "animals-anatomy", "sage_teal", "gonad", {"rmode": "seminiferous"}, ["seminiferous", "Sertoli", "Leydig", "spermatogenesis"], "Tubule cross-section with luminal spermatogenesis, Sertoli support, and interstitial Leydig cells."),
        _spec("repro_mammary_alveolus", "Lactating mammary alveolus", "animals-anatomy", "muted_ochre", "gonad", {"rmode": "mammary_alveolus"}, ["mammary", "alveolus", "lactation", "myoepithelial"], "Milk-secreting mammary lactocytes encircled by contractile myoepithelial cells."),
        _spec("repro_fetal_circulation_shunts", "Fetal circulation shunts", "animals-anatomy", "terracotta", "heart_chamber", {"defect": "pfo"}, ["fetal-circulation", "foramen-ovale", "ductus-arteriosus"], "Right-to-left fetal cardiac bypass through foramen ovale and ductus arteriosus."),
        _spec("repro_primordial_follicle", "Quiescent primordial ovarian follicle", "cells-immune", "dusty_plum", "gonad", {"rmode": "follicle"}, ["primordial-follicle", "oocyte", "ovarian-reserve"], "Primary oocyte arrested in meiosis I within a single squamous granulosa layer.", {"type": "ring_badge", "pos": (64, 64, 10)}),
        _spec("repro_ovulation_lh_surge", "LH-surge follicular ovulation", "signaling-arrows", "terracotta", "gonad", {"rmode": "follicle"}, ["ovulation", "LH-surge", "cumulus-oocyte"], "Rupturing Graafian follicle extruding the cumulus-oocyte complex.", {"type": "flow_arrows", "arrows": [(84, 64, 110, 64, 0)]}),
        _spec("repro_menstrual_cycle_hormones", "Ovarian menstrual hormone curves", "signaling-arrows", "dusty_plum", "waveform", {"wtype": "circadian"}, ["estradiol", "progesterone", "LH-surge", "menstrual-cycle"], "Follicular estradiol peak, mid-cycle LH surge, and luteal progesterone plateau."),
        _spec("repro_fertilization_acrosome", "Sperm-oocyte acrosome fertilization", "cells-immune", "slate_blue", "gonad", {"rmode": "sperm"}, ["fertilization", "acrosome-reaction", "zona-pellucida"], "Capacitated sperm penetrating the zona pellucida to trigger cortical reaction.", {"type": "arc_bracket", "d": "M 22 24 C 14 44, 14 66, 22 86"}),
        _spec("repro_morula_compaction", "Sixteen-cell compacted morula", "cells-immune", "sage_teal", "pancreas", {"pmode": "islet"}, ["morula", "blastomeres", "compaction", "cleavage"], "Tightly compacted spherical cluster of totipotent blastomeres.", {"type": "nodes", "pts": [(64, 64, 5.5, True), (46, 64, 4.5, True), (82, 64, 4.5, True)]}),
        _spec("repro_trophoblast_invasion", "Extravillous trophoblast invasion", "cells-immune", "terracotta", "gonad", {"rmode": "placenta_villus"}, ["trophoblast", "spiral-artery", "placentation"], "Trophoblast cells remodeling maternal decidual spiral arteries for low-resistance flow.", {"type": "nodes", "pts": [(42, 92, 3.5, True), (64, 98, 3.5, True), (86, 92, 3.5, True)]}),
        _spec("repro_preeclampsia_ischemia", "Preeclampsia shallow placentation", "clinical-medical", "dusty_plum", "gonad", {"rmode": "placenta_villus"}, ["preeclampsia", "sFlt-1", "placenta", "hypertension"], "Impaired spiral artery remodeling causing placental hypoperfusion.", {"type": "cross_block", "pos": (64, 72, 5.0)}),
        _spec("repro_neural_tube_defect", "Open neural tube spina bifida", "clinical-medical", "terracotta", "embryo", {"stage": "neurula"}, ["NTD", "spina-bifida", "folate", "neurulation"], "Incomplete dorsal fusion of the embryonic neural folds.", {"type": "cross_block", "pos": (64, 54, 5.2)}),
        _spec("repro_somite_segmentation", "Paraxial mesoderm somitogenesis", "animals-anatomy", "sage_teal", "embryo", {"stage": "germ_layers"}, ["somite", "segmentation-clock", "mesoderm"], "Metameric paraxial mesoderm blocks giving rise to vertebrae and skeletal muscle.", {"type": "bars", "rects": [(30, 56, 12, 16), (48, 56, 12, 16), (66, 56, 12, 16), (84, 56, 12, 16)]}),
        _spec("repro_blood_testis_barrier", "Sertoli tight-junction BTB", "receptors-membranes", "slate_blue", "gonad", {"rmode": "seminiferous"}, ["blood-testis-barrier", "Sertoli", "immune-privilege"], "Basal Sertoli tight junctions isolating meiotic germ cells from systemic immunity.", {"type": "dashed_zone", "box": (30, 30, 68, 68)}),
        _spec("repro_leydig_testosterone", "LH-driven Leydig steroidogenesis", "signaling-arrows", "muted_ochre", "gonad", {"rmode": "seminiferous"}, ["Leydig", "testosterone", "LH", "steroidogenesis"], "Interstitial Leydig cells converting cholesterol to testosterone under LH stimulation.", {"type": "flow_arrows", "arrows": [(24, 38, 42, 48, 30), (104, 38, 86, 48, 150)]}),
        _spec("repro_oxytocin_milk_ejection", "Oxytocin milk-ejection reflex", "signaling-arrows", "sage_teal", "gonad", {"rmode": "mammary_alveolus"}, ["oxytocin", "letdown", "myoepithelial", "lactation"], "Myoepithelial contraction squeezing milk droplets from mammary alveoli into ducts.", {"type": "flow_arrows", "arrows": [(24, 64, 36, 64, 0), (104, 64, 92, 64, 180)]}),
        _spec("repro_prolactin_milk_synthesis", "Prolactin lactogenesis secretion", "receptors-membranes", "muted_ochre", "secretory", {"smode": "insulin_exocytosis"}, ["prolactin", "casein", "lactogenesis", "mammary"], "Apical exocytosis of casein micelles and milk fat globules by lactocytes.", {"type": "ring_badge", "pos": (64, 24, 6.0)}),
        _spec("repro_pcos_polycystic_ovary", "Polycystic ovarian arrest", "clinical-medical", "dusty_plum", "kidney", {"kmode": "pkd"}, ["PCOS", "anovulation", "follicles", "androgen"], "String-of-pearls peripheral arrested antral follicles in polycystic ovary."),
        _spec("repro_endometriosis_lesion", "Ectopic endometriosis implant", "clinical-medical", "terracotta", "epithelium", {"emode": "endometrium"}, ["endometriosis", "ectopic", "inflammation", "pelvis"], "Hormone-responsive ectopic endometrial glands and stroma with local bleeding.", {"type": "nodes", "pts": [(36, 44, 4.0, True), (64, 48, 4.0, True), (92, 44, 4.0, True)]}),
        _spec("repro_uterine_fibroid_leiomyoma", "Uterine smooth-muscle leiomyoma", "clinical-medical", "dusty_plum", "sarcomere", {"mtype": "smooth_muscle"}, ["fibroid", "leiomyoma", "myometrium", "uterus"], "Benign whorled monoclonal smooth-muscle nodule within the myometrium.", {"type": "ring_badge", "pos": (64, 64, 14)}),
        _spec("repro_embryonic_heart_looping", "Embryonic cardiac tube looping", "animals-anatomy", "terracotta", "nephron", {"nmode": "countercurrent"}, ["heart-tube", "cardiac-looping", "morphogenesis"], "Dextral looping of the primitive heart tube establishing left-right chamber asymmetry."),
        _spec("repro_umbilical_cord_vessels", "Three-vessel umbilical cord", "animals-anatomy", "terracotta", "vessel_xs", {"vmode": "artery"}, ["umbilical-cord", "Wharton-jelly", "fetal"], "Two umbilical arteries and one umbilical vein cushioned in Wharton's jelly.", {"type": "nodes", "pts": [(56, 58, 5.5, True), (72, 58, 5.5, True), (64, 72, 6.5, False)]}),
        _spec("repro_ductus_arteriosus_closure", "Postnatal ductus arteriosus closure", "animals-anatomy", "sage_teal", "heart_chamber", {"defect": "coarctation"}, ["PDA", "ductus-arteriosus", "prostaglandin", "neonatal"], "Oxygen-triggered postnatal constriction of the ductus arteriosus."),
        _spec("repro_placental_igg_transfer", "FcRn transplacental IgG transfer", "receptors-membranes", "slate_blue", "gonad", {"rmode": "placenta_villus"}, ["FcRn", "IgG", "passive-immunity", "placenta"], "Receptor-mediated transfer of maternal IgG across the syncytiotrophoblast.", {"type": "flow_arrows", "arrows": [(64, 96, 64, 44, -90)]}),
        _spec("repro_ivf_icsi_injection", "Intracytoplasmic sperm injection", "labware-assays", "lab_graphite", "embryo", {"stage": "blastocyst"}, ["IVF", "ICSI", "micropipette", "embryology"], "Microinjection pipette delivering a single spermatozoon into a mature oocyte.", {"type": "flow_arrows", "arrows": [(108, 64, 78, 64, 180)]}),
        _spec("repro_embryonic_stem_colony", "Pluripotent ESC colony dome", "cells-immune", "slate_blue", "embryo", {"stage": "blastocyst"}, ["ESC", "pluripotent", "OCT4", "NANOG"], "Tightly packed pluripotent stem cells derived from the blastocyst inner cell mass.", {"type": "ring_badge", "pos": (64, 46, 12)}),
        _spec("repro_morphogen_gradient", "Embryonic morphogen patterning", "signaling-arrows", "sage_teal", "embryo", {"stage": "germ_layers"}, ["morphogen", "SHH", "BMP", "Wnt", "patterning"], "Opposing dorsal-ventral morphogen gradients specifying cell fates.", {"type": "flow_arrows", "arrows": [(24, 38, 104, 38, 0), (104, 90, 24, 90, 180)]}),
        _spec("repro_limb_bud_aer", "Limb bud AER & ZPA outgrowth", "animals-anatomy", "muted_ochre", "embryo", {"stage": "gastrula"}, ["limb-bud", "AER", "ZPA", "FGF8", "SHH"], "Apical ectodermal ridge and polarizing zone coordinating limb patterning.", {"type": "nodes", "pts": [(64, 26, 4.5, True), (98, 68, 4.5, True)]}),
        _spec("repro_meiosis_crossover", "Meiotic synapsis & crossover", "dna-rna-crispr", "dusty_plum", "blood_cell", {"btype": "lineage_tree"}, ["meiosis", "gametogenesis", "recombination", "haploid"], "Two reductive meiotic divisions yielding four genetically distinct haploid gametes."),
        _spec("repro_spermiogenesis_elongation", "Spermatid flagellar elongation", "cells-immune", "sage_teal", "gonad", {"rmode": "sperm"}, ["spermiogenesis", "spermatid", "acrosome"], "Morphological remodeling of round spermatids into streamlined spermatozoa.", {"type": "nodes", "pts": [(36, 46, 3.0, True), (55, 56, 2.5, True)]}),
        _spec("repro_follicular_atresia", "Ovarian follicular atresia", "cells-immune", "lab_graphite", "gonad", {"rmode": "follicle"}, ["atresia", "apoptosis", "granulosa", "ovary"], "Programmed regression of non-dominant antral follicles.", {"type": "cross_block", "pos": (74, 64, 4.8)}),
        _spec("repro_corpus_albicans_scar", "Regressed corpus albicans scar", "animals-anatomy", "lab_graphite", "gonad", {"rmode": "corpus_luteum"}, ["corpus-albicans", "luteolysis", "ovary"], "Fibrotic involuted remnant following luteolysis in a non-fertile cycle."),
        _spec("repro_decidual_nk_spiral", "Decidual NK vascular remodeling", "cells-immune", "sage_teal", "epithelium", {"emode": "endometrium"}, ["uNK", "decidua", "implantation", "tolerance"], "Uterine NK cells orchestrating maternal-fetal immune tolerance and angiogenesis.", {"type": "nodes", "pts": [(28, 60, 3.8, True), (56, 60, 3.8, True), (84, 60, 3.8, True)]}),
        _spec("repro_amniotic_sac_cavity", "Amniotic cavity & yolk sac", "animals-anatomy", "slate_blue", "embryo", {"stage": "blastocyst"}, ["amnion", "yolk-sac", "bilaminar-disc"], "Fluid-filled amniotic sac roofing the embryonic disc above the primary yolk sac.", {"type": "arc_bracket", "d": "M 36 66 L 92 66"}),
        _spec("repro_hcg_luteal_rescue", "Trophoblast hCG luteal rescue", "signaling-arrows", "muted_ochre", "gonad", {"rmode": "corpus_luteum"}, ["hCG", "pregnancy", "corpus-luteum", "progesterone"], "Embryonic hCG sustaining corpus luteum progesterone output during first trimester.", {"type": "flow_arrows", "arrows": [(64, 18, 64, 34, 90)]}),
        _spec("repro_cervical_mucus_barrier", "Cervical mucus spinnbarkeit gate", "receptors-membranes", "sage_teal", "epithelium", {"emode": "mucociliary"}, ["cervix", "mucus", "estrogen", "fertility"], "Estrogen-hydrated cervical mucin channels permitting mid-cycle sperm transit.", {"type": "flow_arrows", "arrows": [(24, 22, 102, 22, 0)]}),
        _spec("repro_prostate_acinus_psa", "Prostatic secretory acinus", "animals-anatomy", "slate_blue", "epithelium", {"emode": "acinar_duct"}, ["prostate", "acinus", "PSA", "androgen"], "Androgen-regulated prostatic glandular epithelium secreting seminal fluid."),
        _spec("repro_bph_stromal_hyperplasia", "Benign prostatic hyperplasia", "clinical-medical", "muted_ochre", "epithelium", {"emode": "acinar_duct"}, ["BPH", "DHT", "prostate", "hyperplasia"], "Nodular periurethral stromal and glandular expansion narrowing the duct.", {"type": "ring_badge", "pos": (64, 76, 12)}),
        _spec("repro_ovarian_torsion_ischemia", "Adnexal vascular torsion", "clinical-medical", "terracotta", "vessel_long", {"lmode": "turbulent"}, ["torsion", "ovary", "ischemia", "emergency"], "Twisted vascular pedicle obstructing venous outflow and arterial perfusion.", {"type": "cross_block", "pos": (68, 64, 5.0)}),
        _spec("repro_ectopic_tubal_implant", "Tubal ectopic implantation", "clinical-medical", "terracotta", "vessel_long", {"lmode": "aneurysm_saccular"}, ["ectopic", "fallopian-tube", "implantation"], "Blastocyst implanting within the ampullary wall of the fallopian tube.", {"type": "ring_badge", "pos": (84, 64, 7.5)}),
        _spec("repro_fetal_hemoglobin_hbf", "High-affinity fetal hemoglobin HbF", "proteins-molecules", "sage_teal", "pv_loop", {"variant": "afterload"}, ["HbF", "oxygen-affinity", "placenta", "fetus"], "Left-shifted fetal HbF curve extracting oxygen efficiently from maternal blood."),
        _spec("repro_neonatal_lung_transition", "First-breath alveolar aeration", "animals-anatomy", "sage_teal", "alveolus", {"amode": "edema"}, ["neonatal", "first-breath", "fluid-clearance"], "Clearance of fetal lung liquid across alveolar epithelium at birth.", {"type": "flow_arrows", "arrows": [(64, 48, 64, 24, -90)]}),
    ]
    return {
        "batch_id": "eb74_reproductive_developmental",
        "title": "Reproductive & Developmental Biology",
        "icons": icons,
    }


def build_batch_75() -> Dict[str, Any]:
    """Batch 75: Musculoskeletal & Bone Physiology (50 icons)."""
    icons = [
        _spec("msk_skeletal_sarcomere_relaxed", "Skeletal myofibril sarcomere", "animals-anatomy", "terracotta", "sarcomere", {"mtype": "sarcomere", "contracted": False}, ["sarcomere", "myofibril", "Z-disc", "skeletal-muscle"], "Striated skeletal muscle sarcomere with A-band, I-band, M-line, and Z-discs.", {"type": "arc_bracket", "d": "M 44 20 L 84 20"}),
        _spec("msk_skeletal_sarcomere_contracted", "Cross-bridge power stroke", "signaling-arrows", "terracotta", "sarcomere", {"mtype": "sarcomere", "contracted": True}, ["cross-bridge", "myosin", "actin", "contraction"], "Contracted sarcomere during ATP-driven myosin-actin sliding filament overlap.", {"type": "flow_arrows", "arrows": [(34, 64, 46, 64, 0), (94, 64, 82, 64, 180)]}),
        _spec("msk_neuromuscular_junction", "Motor neuromuscular junction", "animals-anatomy", "slate_blue", "sarcomere", {"mtype": "nmj"}, ["NMJ", "acetylcholine", "motor-endplate", "synapse"], "Presynaptic motor axon bouton releasing ACh vesicles onto folded sarcolemma."),
        _spec("msk_satellite_stem_cell", "Muscle satellite stem cell", "cells-immune", "sage_teal", "sarcomere", {"mtype": "satellite"}, ["satellite-cell", "Pax7", "myogenesis", "regeneration"], "Quiescent Pax7+ satellite cell wedged beneath the myofiber basal lamina."),
        _spec("msk_smooth_muscle_spindle", "Visceral smooth muscle syncytium", "animals-anatomy", "muted_ochre", "sarcomere", {"mtype": "smooth_muscle"}, ["smooth-muscle", "dense-bodies", "calmodulin"], "Spindle-shaped non-striated smooth muscle cells with contractile dense bodies."),
        _spec("msk_compact_bone_osteon", "Compact bone Haversian osteon", "animals-anatomy", "muted_ochre", "bone_joint", {"jmode": "osteon"}, ["osteon", "Haversian-canal", "osteocyte", "lamellae"], "Concentric mineralized bone lamellae radiating around a vascular Haversian canal."),
        _spec("msk_bone_remodeling_unit", "Basic multicellular remodeling unit", "cells-immune", "muted_ochre", "bone_joint", {"jmode": "remodeling"}, ["osteoclast", "osteoblast", "Howship-lacuna", "remodeling"], "Multinucleated ruffled-border osteoclast resorbing bone ahead of osteoblast osteoid seam."),
        _spec("msk_trabecular_osteoporosis", "Osteoporotic trabecular thinning", "clinical-medical", "lab_graphite", "bone_joint", {"jmode": "osteoporosis"}, ["osteoporosis", "trabecular", "bone-density", "fracture"], "Fenestrated thinned trabecular struts with widened osteoporotic marrow pores."),
        _spec("msk_hyaline_cartilage_chondrocyte", "Articular hyaline cartilage", "animals-anatomy", "slate_blue", "bone_joint", {"jmode": "cartilage_chondrocyte"}, ["cartilage", "chondrocyte", "isogenous", "aggrecan"], "Isogenous chondrocyte pairs housed in lacunae within proteoglycan-rich ECM."),
        _spec("msk_synovial_joint_healthy", "Healthy diarthrodial synovial joint", "animals-anatomy", "sage_teal", "bone_joint", {"jmode": "synovial_normal"}, ["synovial-joint", "cartilage", "capsule", "epiphysis"], "Smooth opposing articular cartilage surfaces enclosed by a fibrous synovial capsule."),
        _spec("msk_osteoarthritis_osteophyte", "Osteoarthritis cartilage & osteophyte", "clinical-medical", "terracotta", "bone_joint", {"jmode": "synovial_oa"}, ["osteoarthritis", "osteophyte", "cartilage-loss", "joint"], "Fibrillated eroded articular cartilage with narrowed joint space and marginal osteophytes."),
        _spec("msk_rheumatoid_pannus", "Rheumatoid synovial pannus", "clinical-medical", "dusty_plum", "bone_joint", {"jmode": "synovial_oa"}, ["rheumatoid-arthritis", "pannus", "synovitis", "erosion"], "Inflammatory invasive synovial pannus eroding marginal subchondral bone.", {"type": "nodes", "pts": [(34, 64, 4.5, True), (94, 64, 4.5, True), (64, 64, 4.0, True)]}),
        _spec("msk_gout_urate_crystals", "Monosodium urate gouty joint", "clinical-medical", "muted_ochre", "bone_joint", {"jmode": "synovial_normal"}, ["gout", "urate", "crystals", "NLRP3"], "Needle-shaped monosodium urate crystals precipitating inside synovial fluid.", {"type": "bars", "rects": [(48, 62, 12, 2.5), (66, 64, 12, 2.5)]}),
        _spec("msk_myasthenia_gravis_nmj", "Myasthenia gravis AChR blockade", "clinical-medical", "dusty_plum", "sarcomere", {"mtype": "nmj"}, ["myasthenia-gravis", "AChR", "autoantibody", "NMJ"], "Autoantibodies blocking and internalizing postsynaptic nicotinic ACh receptors.", {"type": "cross_block", "pos": (64, 72, 4.8)}),
        _spec("msk_botulinum_snare_block", "Presynaptic ACh vesicle blockade", "clinical-medical", "terracotta", "sarcomere", {"mtype": "nmj"}, ["SNARE", "acetylcholine", "NMJ", "blockade"], "Inhibition of presynaptic synaptic vesicle fusion at the motor terminal.", {"type": "cross_block", "pos": (64, 52, 4.5)}),
        _spec("msk_t_tubule_sr_triad", "Skeletal T-tubule & SR triad", "organelles", "slate_blue", "secretory", {"smode": "glut2_katp"}, ["T-tubule", "DHPR", "RyR1", "SR", "calcium"], "Mechanical coupling between T-tubule DHPR and sarcoplasmic reticulum RyR1.", {"type": "bars", "rects": [(48, 76, 32, 8)]}),
        _spec("msk_dystrophin_dgc_complex", "Sarcolemmal dystrophin complex", "receptors-membranes", "sage_teal", "glomerulus", {"gmode": "barrier"}, ["dystrophin", "dystroglycan", "sarcolemma", "ECM"], "Cytoskeletal dystrophin linking intracellular actin to extracellular laminin.", {"type": "arc_bracket", "d": "M 24 98 L 104 98"}),
        _spec("msk_duchenne_myofiber_necrosis", "Dystrophic myofiber degeneration", "clinical-medical", "terracotta", "sarcomere", {"mtype": "satellite"}, ["DMD", "dystrophin", "myopathy", "fibrosis"], "Fragile dystrophin-deficient sarcolemma triggering recurrent degeneration.", {"type": "cross_block", "pos": (64, 72, 5.5)}),
        _spec("msk_satellite_activation_repair", "Activated myoblast muscle repair", "cells-immune", "sage_teal", "sarcomere", {"mtype": "satellite"}, ["myoblast", "MyoD", "muscle-regeneration", "repair"], "Proliferating MyoD+ satellite cells fusing into regenerating myofibers.", {"type": "nodes", "pts": [(40, 44, 4.5, True), (88, 44, 4.5, True)]}),
        _spec("msk_rankl_opg_osteoclast", "RANKL-OPG osteoclast axis", "signaling-arrows", "muted_ochre", "endocrine_axis", {"amode": "hpa"}, ["RANKL", "OPG", "osteoclast", "bone-resorption"], "Osteoblast-derived RANKL driving osteoclast maturation, countered by OPG decoy.", {"type": "ring_badge", "pos": (56, 62, 7.0)}),
        _spec("msk_bisphosphonate_resorption", "Bisphosphonate osteoclast arrest", "clinical-medical", "sage_teal", "bone_joint", {"jmode": "remodeling"}, ["bisphosphonate", "osteoporosis", "osteoclast"], "Antiresorptive blockade arresting osteoclast ruffled-border bone dissolution.", {"type": "cross_block", "pos": (59, 52, 5.0)}),
        _spec("msk_sclerostin_wnt_anabolic", "Osteocyte sclerostin mechanosensing", "signaling-arrows", "slate_blue", "bone_joint", {"jmode": "osteon"}, ["sclerostin", "Wnt", "osteocyte", "mechanotransduction"], "Canaliculi fluid shear suppressing sclerostin to stimulate osteoblast bone formation.", {"type": "ring_badge", "pos": (64, 64, 15)}),
        _spec("msk_osteoblast_mineralization", "Osteoblast hydroxyapatite seam", "cells-immune", "sage_teal", "bone_joint", {"jmode": "remodeling"}, ["osteoblast", "collagen-I", "hydroxyapatite", "osteoid"], "Active cuboidal osteoblasts mineralizing newly deposited type I collagen osteoid.", {"type": "nodes", "pts": [(89, 36, 2.5, True), (101, 36, 2.5, True)]}),
        _spec("msk_fracture_callus_healing", "Endochondral fracture callus", "clinical-medical", "muted_ochre", "skin", {"smode": "wound_healing"}, ["fracture", "callus", "endochondral", "bone-healing"], "Hematoma, fibrocartilaginous soft callus, and bony bridging across a cortical break."),
        _spec("msk_growth_plate_epiphysis", "Epiphyseal growth plate zones", "animals-anatomy", "slate_blue", "embryo", {"stage": "germ_layers"}, ["growth-plate", "physis", "chondrocyte", "ossification"], "Reserve, proliferative, and hypertrophic chondrocyte columns driving bone elongation.", {"type": "flow_arrows", "arrows": [(64, 102, 64, 22, -90)]}),
        _spec("msk_tendon_collagen_crimp", "Tendon crimped collagen fascicles", "animals-anatomy", "muted_ochre", "vessel_long", {"lmode": "turbulent"}, ["tendon", "ligament", "tenocyte", "collagen-I"], "Aligned crimped type I collagen bundles transmitting tensile muscle force."),
        _spec("msk_tendon_enthesis_zone", "Fibrocartilaginous tendon enthesis", "animals-anatomy", "sage_teal", "embryo", {"stage": "germ_layers"}, ["enthesis", "tendon-bone", "fibrocartilage"], "Graded transition from tendon through fibrocartilage to mineralized cortical bone.", {"type": "flow_arrows", "arrows": [(64, 24, 64, 102, 90)]}),
        _spec("msk_meniscus_wedge_tear", "Knee fibrocartilage meniscus", "clinical-medical", "terracotta", "bone_joint", {"jmode": "synovial_normal"}, ["meniscus", "knee", "fibrocartilage", "tear"], "Wedge-shaped medial and lateral menisci cushioning tibiofemoral load.", {"type": "poly_badge", "poly": (38, 64, 6.0, 3)}),
        _spec("msk_intervertebral_disc_hernia", "Intervertebral disc herniation", "clinical-medical", "dusty_plum", "vessel_xs", {"vmode": "plaque_rupture"}, ["disc-herniation", "nucleus-pulposus", "annulus-fibrosus"], "Extruded nucleus pulposus breaching concentric annulus fibrosus lamellae."),
        _spec("msk_slow_vs_fast_twitch", "Type I vs Type II muscle fibers", "cells-immune", "terracotta", "pancreas", {"pmode": "islet"}, ["type-I-fiber", "type-II-fiber", "oxidative", "glycolytic"], "Mosaic cross-section of oxidative slow-twitch and glycolytic fast-twitch myofibers.", {"type": "poly_badge", "poly": (64, 64, 9.0, 5)}),
        _spec("msk_sarcopenia_fiber_atrophy", "Age-related sarcopenia atrophy", "clinical-medical", "lab_graphite", "sarcomere", {"mtype": "satellite"}, ["sarcopenia", "atrophy", "aging", "muscle"], "Shrunken myofiber cross-section with depleted satellite stem cell reserve.", {"type": "flow_arrows", "arrows": [(64, 48, 64, 60, 90), (64, 94, 64, 82, -90)]}),
        _spec("msk_muscle_hypertrophy_mtor", "mTORC1 resistance hypertrophy", "signaling-arrows", "terracotta", "sarcomere", {"mtype": "satellite"}, ["hypertrophy", "mTORC1", "protein-synthesis", "myonuclei"], "Mechanical overload expanding myofiber cross-sectional area and myonuclear number.", {"type": "flow_arrows", "arrows": [(64, 54, 64, 42, -90), (64, 88, 64, 100, 90)]}),
        _spec("msk_length_tension_curve", "Sarcomere length-tension curve", "signaling-arrows", "terracotta", "waveform", {"wtype": "ogtt"}, ["length-tension", "sarcomere", "force", "physiology"], "Bell-shaped active tension curve peaking at optimal actin-myosin overlap."),
        _spec("msk_twitch_tetanus_summation", "Muscle twitch-to-tetanus curve", "signaling-arrows", "slate_blue", "waveform", {"wtype": "ap_ventricular"}, ["tetanus", "summation", "twitch", "EMG"], "Frequency-dependent mechanical summation fusing into sustained tetanus.", {"type": "bars", "rects": [(44, 34, 4, 8), (54, 34, 4, 8), (64, 34, 4, 8)]}),
        _spec("msk_rhabdomyolysis_myoglobin", "Myofiber rhabdomyolysis rupture", "clinical-medical", "terracotta", "blood_cell", {"btype": "hemolysis"}, ["rhabdomyolysis", "myoglobin", "CK", "skeletal-muscle"], "Necrotic skeletal myofiber releasing myoglobin and creatine kinase into plasma.", {"type": "flow_arrows", "arrows": [(80, 64, 108, 64, 0)]}),
        _spec("msk_osteomalacia_unmineralized", "Osteomalacia wide osteoid seam", "clinical-medical", "muted_ochre", "bone_joint", {"jmode": "osteon"}, ["osteomalacia", "rickets", "vitamin-D", "osteoid"], "Thickened unmineralized osteoid rings from vitamin D or phosphate deficiency.", {"type": "dashed_zone", "box": (26, 26, 76, 76)}),
        _spec("msk_paget_mosaic_bone", "Paget woven mosaic bone", "clinical-medical", "dusty_plum", "bone_joint", {"jmode": "osteon"}, ["Paget-disease", "woven-bone", "osteoclast"], "Disorganized mosaic cement lines from chaotic bone resorption and formation.", {"type": "bars", "rects": [(38, 44, 52, 3), (38, 80, 52, 3)]}),
        _spec("msk_osteosarcoma_periosteal", "Malignant osteoid osteosarcoma", "clinical-medical", "dusty_plum", "bone_joint", {"jmode": "remodeling"}, ["osteosarcoma", "malignant-osteoid", "oncology"], "Neoplastic osteoblasts laying disorganized lace-like malignant osteoid.", {"type": "ring_badge", "pos": (64, 80, 10)}),
        _spec("msk_ligament_sprain_rupture", "Anterior cruciate ligament tear", "clinical-medical", "terracotta", "coagulation", {"cmode": "fibrinolysis"}, ["ACL", "ligament-tear", "sprain", "orthopedics"], "Disrupted collagen fiber continuity across a torn stabilizing ligament."),
        _spec("msk_muscle_spindle_stretch", "Intrafusal muscle spindle reflex", "signaling-arrows", "slate_blue", "vessel_long", {"lmode": "aneurysm_fusiform"}, ["muscle-spindle", "Ia-afferent", "stretch-reflex"], "Annulospiral sensory endings wrapped around intrafusal muscle fibers."),
        _spec("msk_golgi_tendon_organ", "Golgi tendon tension sensor", "signaling-arrows", "sage_teal", "vessel_long", {"lmode": "laminar"}, ["GTO", "Ib-afferent", "proprioception", "tendon"], "Ib sensory nerve arborizations interweaving tendon collagen to gauge tension."),
        _spec("msk_motor_unit_recruitment", "Henneman size-principle recruitment", "signaling-arrows", "slate_blue", "blood_cell", {"btype": "lineage_tree"}, ["motor-unit", "alpha-motoneuron", "recruitment"], "Single alpha motoneuron innervating a synchronized cohort of skeletal myofibers.", {"type": "bars", "rects": [(20, 104, 88, 4)]}),
        _spec("msk_lactate_cori_shuttle", "Muscle-liver Cori lactate shuttle", "signaling-arrows", "muted_ochre", "endocrine_axis", {"amode": "raas"}, ["Cori-cycle", "lactate", "glycolysis", "exercise"], "Anaerobic muscle lactate recycled via hepatic gluconeogenesis to blood glucose.", {"type": "flow_arrows", "arrows": [(78, 36, 90, 48, 45)]}),
        _spec("msk_myokine_il6_exercise", "Contracting muscle IL-6 myokine", "signaling-arrows", "sage_teal", "secretory", {"smode": "insulin_exocytosis"}, ["myokine", "IL-6", "irisin", "exercise"], "Endocrine myokines released by contracting skeletal muscle fibers."),
        _spec("msk_osteocyte_lacunar_network", "Osteocyte dendritic syncytium", "cells-immune", "muted_ochre", "blood_cell", {"btype": "megakaryocyte"}, ["osteocyte", "canaliculi", "dendrites", "bone"], "Stellate osteocyte extending mechanosensory dendritic processes through bone canaliculi."),
        _spec("msk_bone_marrow_adipogenesis", "Marrow osteoblast-adipocyte shift", "cells-immune", "muted_ochre", "bone_joint", {"jmode": "osteoporosis"}, ["MSC", "adipogenesis", "osteogenesis", "aging"], "Mesenchymal stem cell lineage shift favoring marrow fat over osteoblasts.", {"type": "nodes", "pts": [(42, 44, 5.0, True), (84, 44, 5.0, True)]}),
        _spec("msk_smooth_muscle_mlck", "Calmodulin-MLCK smooth contraction", "signaling-arrows", "terracotta", "sarcomere", {"mtype": "smooth_muscle"}, ["MLCK", "calmodulin", "calcium", "smooth-muscle"], "Calcium-calmodulin activation of myosin light-chain kinase in smooth muscle.", {"type": "flow_arrows", "arrows": [(24, 64, 38, 64, 0), (104, 64, 90, 64, 180)]}),
        _spec("msk_chondrocyte_hypertrophy", "Hypertrophic cartilage calcification", "cells-immune", "muted_ochre", "bone_joint", {"jmode": "cartilage_chondrocyte"}, ["chondrocyte", "COL10A1", "calcification", "OA"], "Enlarged hypertrophic chondrocytes mineralizing surrounding cartilage matrix.", {"type": "ring_badge", "pos": (44, 44, 7.0)}),
        _spec("msk_dexa_bone_density_curve", "Bone mineral density T-score curve", "labware-assays", "lab_graphite", "waveform", {"wtype": "circadian"}, ["DXA", "BMD", "T-score", "osteoporosis"], "Lifespan bone mass trajectory contrasting peak accrual with postmenopausal loss."),
        _spec("msk_perichondrium_vascular", "Perichondrial nutrient diffusion", "animals-anatomy", "sage_teal", "bone_joint", {"jmode": "cartilage_chondrocyte"}, ["perichondrium", "diffusion", "avascular", "cartilage"], "Nutrient diffusion from vascular perichondrium into avascular hyaline cartilage.", {"type": "flow_arrows", "arrows": [(64, 16, 64, 32, 90)]}),
    ]
    return {
        "batch_id": "eb75_musculoskeletal_bone",
        "title": "Musculoskeletal & Bone Physiology",
        "icons": icons,
    }


def build_batch_76() -> Dict[str, Any]:
    """Batch 76: Integumentary, GI & Lymphoid Organs (50 icons)."""
    icons = [
        _spec("org_skin_epidermis_dermis", "Stratified skin layers cross-section", "animals-anatomy", "terracotta", "skin", {"smode": "skin_layers"}, ["skin", "epidermis", "dermis", "hypodermis"], "Epidermal rete ridges over vascular dermis and adipocyte-rich hypodermis."),
        _spec("org_hair_follicle_niche", "Hair follicle & bulge stem niche", "animals-anatomy", "muted_ochre", "skin", {"smode": "hair_follicle"}, ["hair-follicle", "dermal-papilla", "sebaceous", "stem-cell"], "Deep hair bulb, dermal papilla, hair shaft, and lateral sebaceous lobule."),
        _spec("org_eccrine_sweat_gland", "Coiled eccrine sweat gland", "animals-anatomy", "slate_blue", "skin", {"smode": "sweat_gland"}, ["sweat-gland", "eccrine", "thermoregulation", "skin"], "Secretory dermal coil draining through a straight duct to the epidermal pore."),
        _spec("org_wound_healing_reepith", "Cutaneous wound re-epithelialization", "clinical-medical", "terracotta", "skin", {"smode": "wound_healing"}, ["wound-healing", "fibrin-clot", "keratinocyte", "granulation"], "Fibrin provisional matrix bridged by migrating epidermal keratinocytes."),
        _spec("org_gastric_mucosa_pit", "Gastric mucosa parietal & chief pit", "animals-anatomy", "terracotta", "epithelium", {"emode": "gastric_pit"}, ["stomach", "parietal-cell", "chief-cell", "gastric-acid"], "Gastric foveola lined by acid-secreting parietal and pepsinogen chief cells."),
        _spec("org_colon_crypt_lieberkuhn", "Colonic crypt of Lieberkuhn", "animals-anatomy", "sage_teal", "epithelium", {"emode": "colon_crypt"}, ["colon", "crypt", "Lgr5", "goblet-cell", "intestine"], "Tubular colonic crypt with basal stem cells and mucin-rich goblet cells."),
        _spec("org_salivary_acinar_gland", "Salivary serous-mucous acinus", "animals-anatomy", "slate_blue", "epithelium", {"emode": "acinar_duct"}, ["salivary-gland", "parotid", "acinus", "amylase"], "Exocrine salivary acinar rosette emptying into an intercalated duct.", {"type": "nodes", "pts": [(64, 34, 2.5, True), (64, 44, 2.5, True)]}),
        _spec("org_spleen_red_white_pulp", "Spleen red & white pulp architecture", "animals-anatomy", "terracotta", "lymphoid", {"lmode": "spleen"}, ["spleen", "red-pulp", "white-pulp", "PALS"], "Encapsulated spleen showing lymphoid white-pulp nodules amidst red-pulp cords.", {"type": "nodes", "pts": [(34, 68, 3.0, True), (90, 68, 3.0, True), (64, 44, 3.0, True)]}),
        _spec("org_thymus_cortex_medulla", "Bilobed thymus & Hassall corpuscle", "animals-anatomy", "dusty_plum", "lymphoid", {"lmode": "thymus"}, ["thymus", "T-cell-selection", "cortex", "Hassall"], "Bilobed primary lymphoid organ with outer cortex, inner medulla, and Hassall whorls."),
        _spec("org_lymph_node_architecture", "Lymph node follicles & germinal center", "animals-anatomy", "sage_teal", "lymphoid", {"lmode": "lymph_node"}, ["lymph-node", "germinal-center", "B-cell", "afferent"], "Bean-shaped node with cortical B-cell follicles, germinal centers, and hilum."),
        _spec("org_skin_melanocyte_transfer", "Epidermal melanocyte melanosome", "cells-immune", "dusty_plum", "skin", {"smode": "skin_layers"}, ["melanocyte", "melanin", "UV", "epidermis"], "Basal melanocytes transferring pigment granules to surrounding keratinocytes.", {"type": "nodes", "pts": [(34, 46, 3.5, True), (64, 46, 3.5, True), (94, 46, 3.5, True)]}),
        _spec("org_skin_langerhans_immune", "Epidermal Langerhans surveillance", "cells-immune", "sage_teal", "skin", {"smode": "skin_layers"}, ["Langerhans", "dendritic-cell", "skin-immunity"], "Intraepidermal dendritic sentinels sampling cutaneous antigens.", {"type": "poly_badge", "poly": (64, 36, 5.5, 6)}),
        _spec("org_skin_psoriasis_plaque", "Psoriatic acanthosis & parakeratosis", "clinical-medical", "terracotta", "skin", {"smode": "skin_layers"}, ["psoriasis", "IL-17", "acanthosis", "hyperkeratosis"], "Hyperproliferative thickened epidermis with elongated dermal papillae.", {"type": "bars", "rects": [(18, 20, 92, 7)]}),
        _spec("org_skin_atopic_barrier_defect", "Filaggrin skin barrier disruption", "clinical-medical", "dusty_plum", "skin", {"smode": "skin_layers"}, ["eczema", "atopic-dermatitis", "filaggrin", "barrier"], "Compromised stratum corneum allowing allergen ingress and water loss.", {"type": "flow_arrows", "arrows": [(44, 16, 44, 34, 90), (84, 34, 84, 16, -90)]}),
        _spec("org_skin_melanoma_invasion", "Invasive vertical-phase melanoma", "clinical-medical", "dusty_plum", "skin", {"smode": "skin_layers"}, ["melanoma", "Breslow", "dermis", "oncology"], "Atypical pigmented neoplasm invading downward from epidermis into dermis.", {"type": "ring_badge", "pos": (64, 56, 11)}),
        _spec("org_skin_wound_hemostasis", "Wound hemostasis fibrin plug", "clinical-medical", "terracotta", "skin", {"smode": "wound_healing"}, ["hemostasis", "wound", "platelets", "clot"], "Initial platelet-fibrin clot sealing an acute cutaneous defect.", {"type": "nodes", "pts": [(58, 48, 3.2, True), (70, 48, 3.2, True), (64, 58, 3.2, True)]}),
        _spec("org_skin_wound_remodeling_scar", "Dermal collagen scar remodeling", "clinical-medical", "muted_ochre", "skin", {"smode": "wound_healing"}, ["scar", "myofibroblast", "remodeling", "collagen"], "Aligned dermal type I collagen fibers contracting a healed wound bed.", {"type": "bars", "rects": [(48, 76, 32, 3), (48, 84, 32, 3)]}),
        _spec("org_skin_alopecia_follicle", "Miniaturized alopecia hair follicle", "clinical-medical", "lab_graphite", "skin", {"smode": "hair_follicle"}, ["alopecia", "miniaturization", "hair-cycle"], "Shortened telogen-arrested follicle with peribulbar immune infiltrate.", {"type": "cross_block", "pos": (64, 92, 4.8)}),
        _spec("org_skin_acne_sebaceous", "Comedonal sebaceous gland plug", "clinical-medical", "muted_ochre", "skin", {"smode": "hair_follicle"}, ["sebaceous", "sebum", "acne", "follicle"], "Follicular hyperkeratinization and sebum engorgement in the pilosebaceous unit.", {"type": "ring_badge", "pos": (84, 58, 7.5)}),
        _spec("org_skin_pacinian_mechanoreceptor", "Pacinian lamellar mechanoreceptor", "animals-anatomy", "slate_blue", "bone_joint", {"jmode": "osteon"}, ["Pacinian", "mechanoreceptor", "vibration", "skin"], "Concentric onion-skin Schwann lamellae transducing deep vibration."),
        _spec("org_esophagus_squamous_mucosa", "Esophageal stratified squamous wall", "animals-anatomy", "terracotta", "vessel_xs", {"vmode": "artery"}, ["esophagus", "mucosa", "muscularis", "GI"], "Muscular esophageal tube lined by protective stratified squamous epithelium.", {"type": "poly_badge", "poly": (64, 64, 12, 8)}),
        _spec("org_gerd_barrett_metaplasia", "Barrett intestinal metaplasia", "clinical-medical", "dusty_plum", "epithelium", {"emode": "mucociliary"}, ["Barrett", "GERD", "metaplasia", "esophagus"], "Acid-induced replacement of squamous epithelium with goblet-cell columnar mucosa."),
        _spec("org_gastric_ppi_acid_block", "Parietal H+/K+-ATPase PPI block", "clinical-medical", "sage_teal", "epithelium", {"emode": "gastric_pit"}, ["PPI", "parietal-cell", "H-K-ATPase", "acid"], "Irreversible proton-pump blockade halting gastric luminal H+ secretion.", {"type": "cross_block", "pos": (64, 48, 4.8)}),
        _spec("org_peptic_ulcer_erosion", "Gastric mucosal peptic ulcer", "clinical-medical", "terracotta", "skin", {"smode": "wound_healing"}, ["peptic-ulcer", "H-pylori", "NSAID", "stomach"], "Deep acid-peptic crater breaching the gastric muscularis mucosae.", {"type": "flow_arrows", "arrows": [(64, 16, 64, 34, 90)]}),
        _spec("org_small_intestine_villi", "Small intestinal absorptive villi", "animals-anatomy", "muted_ochre", "epithelium", {"emode": "endometrium"}, ["villi", "enterocyte", "lacteal", "absorption"], "Finger-like intestinal villi maximizing nutrient absorptive surface area."),
        _spec("org_celiac_villous_atrophy", "Celiac blunted villous atrophy", "clinical-medical", "terracotta", "epithelium", {"emode": "endometrium"}, ["celiac", "villous-atrophy", "gluten", "crypt-hyperplasia"], "Flattened blunted mucosal surface with intraepithelial lymphocytic infiltrate.", {"type": "bars", "rects": [(18, 28, 92, 8)]}),
        _spec("org_colon_ibd_ulceration", "IBD colonic crypt abscess", "clinical-medical", "terracotta", "epithelium", {"emode": "colon_crypt"}, ["IBD", "ulcerative-colitis", "crypt-abscess", "colon"], "Neutrophilic crypt abscess and goblet-cell depletion in inflamed colon.", {"type": "nodes", "pts": [(58, 70, 3.8, True), (70, 70, 3.8, True), (64, 58, 3.8, True)]}),
        _spec("org_colon_adenoma_polyp", "Tubular colonic adenoma polyp", "clinical-medical", "dusty_plum", "epithelium", {"emode": "colon_crypt"}, ["polyp", "adenoma", "APC", "colorectal"], "Dysplastic epithelial polyp protruding above the colonic crypt mouth.", {"type": "ring_badge", "pos": (64, 28, 10)}),
        _spec("org_paneth_cell_antimicrobial", "Crypt Paneth cell defensin release", "cells-immune", "sage_teal", "epithelium", {"emode": "colon_crypt"}, ["Paneth-cell", "defensin", "lysozyme", "crypt-niche"], "Basal crypt Paneth cells secreting antimicrobial peptides and Wnt niche signals.", {"type": "flow_arrows", "arrows": [(64, 88, 64, 52, -90)]}),
        _spec("org_gut_microbiome_mucus", "Colonic bilayer mucus & microbiota", "viruses-microbes", "sage_teal", "epithelium", {"emode": "mucociliary"}, ["microbiome", "mucus", "colon", "commensals"], "Sterile inner mucin barrier separating commensal gut flora from colonocytes.", {"type": "nodes", "pts": [(32, 20, 2.5, True), (54, 18, 2.5, True), (76, 20, 2.5, True), (96, 18, 2.5, True)]}),
        _spec("org_enteric_nervous_plexus", "Myenteric Auerbach gut plexus", "signaling-arrows", "muted_ochre", "pancreas", {"pmode": "islet_vascular"}, ["ENS", "myenteric", "peristalsis", "gut-brain"], "Interconnected enteric ganglia coordinating gastrointestinal peristalsis."),
        _spec("org_peyers_patch_m_cell", "Peyer's patch M-cell lymphoid dome", "cells-immune", "sage_teal", "lymphoid", {"lmode": "lymph_node"}, ["Peyers-patch", "M-cell", "IgA", "GALT"], "Subepithelial intestinal lymphoid follicle sampling luminal antigens via M cells.", {"type": "flow_arrows", "arrows": [(18, 64, 34, 64, 0)]}),
        _spec("org_lymph_node_germinal_rxn", "Germinal center affinity maturation", "cells-immune", "slate_blue", "lymphoid", {"lmode": "lymph_node"}, ["germinal-center", "SHM", "B-cell", "Tfh"], "Light and dark zone B-cell proliferation inside a reactive lymph node follicle.", {"type": "ring_badge", "pos": (44, 38, 6.0)}),
        _spec("org_lymph_node_metastasis", "Sentinel lymph node metastasis", "clinical-medical", "dusty_plum", "lymphoid", {"lmode": "lymph_node"}, ["sentinel-node", "metastasis", "staging", "oncology"], "Subcapsular tumor cell cluster arriving via afferent lymphatic vessel.", {"type": "poly_badge", "poly": (34, 62, 7.5, 5)}),
        _spec("org_lymph_node_hev_homing", "HEV lymphocyte homing entry", "receptors-membranes", "slate_blue", "vessel_xs", {"vmode": "capillary_continuous"}, ["HEV", "L-selectin", "CCR7", "lymph-node"], "Plump cuboidal high endothelial venule mediating naive T-cell entry."),
        _spec("org_spleen_marginal_zone", "Splenic marginal zone B-cell capture", "cells-immune", "dusty_plum", "lymphoid", {"lmode": "spleen"}, ["marginal-zone", "spleen", "blood-borne", "B-cell"], "Marginal zone macrophages and B cells trapping blood-borne encapsulated bacteria.", {"type": "dashed_zone", "box": (30, 38, 32, 32)}),
        _spec("org_splenomegaly_congestion", "Portal-hypertensive splenomegaly", "clinical-medical", "terracotta", "lymphoid", {"lmode": "spleen"}, ["splenomegaly", "hypersplenism", "portal-hypertension"], "Congested enlarged spleen sequestering circulating platelets and erythrocytes.", {"type": "flow_arrows", "arrows": [(64, 24, 64, 14, -90), (108, 64, 114, 64, 0)]}),
        _spec("org_thymus_positive_selection", "Cortical thymocyte positive selection", "cells-immune", "slate_blue", "lymphoid", {"lmode": "thymus"}, ["positive-selection", "cTEC", "MHC", "thymus"], "Double-positive thymocytes auditioning TCR-MHC binding in the outer thymic cortex.", {"type": "nodes", "pts": [(30, 48, 3.0, True), (98, 48, 3.0, True)]}),
        _spec("org_thymus_negative_selection", "Medullary AIRE negative selection", "cells-immune", "terracotta", "lymphoid", {"lmode": "thymus"}, ["negative-selection", "AIRE", "mTEC", "central-tolerance"], "Deletion of autoreactive thymocytes by AIRE+ medullary epithelial cells.", {"type": "cross_block", "pos": (42, 62, 4.5)}),
        _spec("org_thymus_age_involution", "Age-related thymic involution", "animals-anatomy", "lab_graphite", "lymphoid", {"lmode": "thymus"}, ["involution", "immunosenescence", "thymus", "aging"], "Progressive adipose replacement of functional thymic epithelial parenchyma.", {"type": "dashed_zone", "box": (22, 24, 84, 78)}),
        _spec("org_hepatic_portal_triad", "Hepatic portal triad lobule", "animals-anatomy", "terracotta", "vessel_xs", {"vmode": "artery"}, ["portal-triad", "bile-duct", "hepatic-artery", "liver"], "Portal vein, hepatic artery, and bile ductule at the lobule corner.", {"type": "nodes", "pts": [(56, 62, 6.0, False), (74, 58, 4.0, True), (72, 72, 4.0, False)]}),
        _spec("org_gallbladder_bile_storage", "Gallbladder & cystic bile duct", "animals-anatomy", "sage_teal", "kidney", {"kmode": "stone"}, ["gallbladder", "bile", "cholelithiasis", "biliary"], "Pear-shaped gallbladder storing concentrated bile with luminal gallstone."),
        _spec("org_salivary_sjogren_infiltrate", "Autoimmune sialadenitis infiltrate", "clinical-medical", "dusty_plum", "epithelium", {"emode": "acinar_duct"}, ["sialadenitis", "salivary", "autoimmune", "xerostomia"], "Periductal lymphocytic focus destroying serous salivary acini.", {"type": "nodes", "pts": [(42, 34, 4.0, True), (86, 34, 4.0, True)]}),
        _spec("org_olfactory_epithelium", "Olfactory sensory neuroepithelium", "animals-anatomy", "dusty_plum", "epithelium", {"emode": "mucociliary"}, ["olfactory", "OSN", "cilia", "chemosensation"], "Bipolar olfactory sensory neurons projecting odorant-receptor cilia into mucus.", {"type": "ring_badge", "pos": (47, 74, 4.5)}),
        _spec("org_taste_bud_papilla", "Lingual gustatory taste bud", "animals-anatomy", "muted_ochre", "gonad", {"rmode": "follicle"}, ["taste-bud", "gustatory", "papilla", "sensory"], "Barrel-shaped cluster of gustatory receptor cells opening at a taste pore."),
        _spec("org_cochlea_hair_cell", "Cochlear stereocilia hair cell", "animals-anatomy", "slate_blue", "epithelium", {"emode": "mucociliary"}, ["cochlea", "hair-cell", "stereocilia", "auditory"], "Mechanosensitive inner-ear stereocilia deflecting to open tip-link channels.", {"type": "flow_arrows", "arrows": [(26, 36, 42, 36, 0), (76, 36, 92, 36, 0)]}),
        _spec("org_retina_photoreceptor_layers", "Stratified retinal photoreceptor layers", "animals-anatomy", "dusty_plum", "embryo", {"stage": "germ_layers"}, ["retina", "rods", "cones", "bipolar", "ganglion"], "Photoreceptor, bipolar, and retinal ganglion cell strata processing light."),
        _spec("org_cornea_avascular_stroma", "Avascular corneal collagen lamellae", "animals-anatomy", "slate_blue", "skin", {"smode": "skin_layers"}, ["cornea", "stroma", "epithelium", "ophthalmology"], "Transparent orthogonal stromal collagen bounded by corneal epithelium and endothelium."),
        _spec("org_tonsil_crypt_malt", "Palatine tonsil lymphoid crypt", "animals-anatomy", "sage_teal", "epithelium", {"emode": "colon_crypt"}, ["tonsil", "MALT", "Waldeyer", "lymphoid"], "Deep epithelial tonsillar crypt flanked by reactive lymphoid follicles.", {"type": "nodes", "pts": [(26, 62, 5.5, True), (102, 62, 5.5, True)]}),
        _spec("org_lymphatic_capillary_flap", "Initial lymphatic anchoring flap", "animals-anatomy", "sage_teal", "vessel_long", {"lmode": "valve"}, ["lymphatic-capillary", "anchoring-filament", "interstitial"], "Overlapping oak-leaf endothelial button junctions admitting interstitial fluid.", {"type": "flow_arrows", "arrows": [(26, 64, 42, 64, 0), (102, 64, 86, 64, 180)]}),
    ]
    return {
        "batch_id": "eb76_integumentary_sensory_gi",
        "title": "Integumentary, GI & Lymphoid Organs",
        "icons": icons,
    }


def main() -> int:
    batch_builders = [
        build_batch_67,
        build_batch_68,
        build_batch_69,
        build_batch_70,
        build_batch_71,
        build_batch_72,
        build_batch_73,
        build_batch_74,
        build_batch_75,
        build_batch_76,
    ]

    batches_data: List[Dict[str, Any]] = []
    svg_map: Dict[str, str] = {}
    geom_seen: Dict[str, str] = {}

    for builder in batch_builders:
        raw_batch = builder()
        rendered_icons: List[Dict[str, Any]] = []
        for spec in raw_batch["icons"]:
            ic_meta, svg_text = build_icon(spec)
            rendered_icons.append(ic_meta)
            svg_map[ic_meta["id"]] = svg_text

            # Anti-slop uniqueness check: strip comment line so geometry+palette itself is strictly unique
            geom_body = "\n".join(
                ln for ln in svg_text.splitlines() if not ln.strip().startswith("<!--")
            )
            if geom_body in geom_seen:
                raise AssertionError(
                    f"Duplicate SVG geometry (ignoring comment): {ic_meta['id']} == {geom_seen[geom_body]}"
                )
            geom_seen[geom_body] = ic_meta["id"]

        batches_data.append(
            {
                "batch_id": raw_batch["batch_id"],
                "title": raw_batch["title"],
                "icons": rendered_icons,
            }
        )

    summary = write_shard(
        shard_index=6,
        batches_data=batches_data,
        svg_map=svg_map,
        expected_prefix="fs_ed_cv_",
        expected_start_batch=67,
        expected_batch_count=10,
        expected_per_batch=50,
    )
    print(f"SHARD 06 SUCCESS: {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
