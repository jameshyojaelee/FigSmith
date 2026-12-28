#!/usr/bin/env python3
"""3,000-case isolated single-mutation controlled defect benchmark for FigSmith Reviewer #2 (FIG-001..FIG-015).

Generates 100 positive (defect-injected) + 100 negative (clean / near-threshold passing boundary)
isolated .figsmith documents per rule x 15 rules = 3,000 cases under:
  /scratch/jameslee/paper-data/figsmith/controlled_3000/  (strictly outside Git)

Runs figsmith-prefix audit <doc> --json in parallel across CPU cores, verifying BOTH:
  - exact target rule code (and expected finding code), AND
  - exact mutated node ID(s) (or empty nodeIds for document-level findings)

Outputs compact per-rule TP/FP/TN/FN, Precision, Recall, F1, 95% Wilson CIs, near-threshold
boundary accuracy, and any failure diagnostics to paper/data/controlled_3000.json.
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
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

SEED = 20261228

# ---------------------------------------------------------------------------
# Color math matching crates/figsmith-core/src/color.rs (Viénot 1999 + CIEDE2000 + WCAG)
# ---------------------------------------------------------------------------
PROTAN = (
    (0.152286, 1.052583, -0.204868),
    (0.114503, 0.786281, 0.099216),
    (-0.003882, -0.048116, 1.051998),
)
DEUTAN = (
    (0.367322, 0.860646, -0.227968),
    (0.280085, 0.672501, 0.047413),
    (-0.011820, 0.042940, 0.968881),
)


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


def is_red_hex(h: str) -> bool:
    r, g, b = [c / 255.0 for c in hex_to_rgb8(h)]
    return r >= 0.70 and g <= 0.25 and b <= 0.25


def is_green_hex(h: str) -> bool:
    r, g, b = [c / 255.0 for c in hex_to_rgb8(h)]
    return g >= 0.65 and r <= 0.25 and b <= 0.25


def sim_linear(lin: tuple[float, float, float], mat: tuple[tuple[float, ...], ...]) -> tuple[float, float, float]:
    out = [
        mat[0][0] * lin[0] + mat[0][1] * lin[1] + mat[0][2] * lin[2],
        mat[1][0] * lin[0] + mat[1][1] * lin[1] + mat[1][2] * lin[2],
        mat[2][0] * lin[0] + mat[2][1] * lin[1] + mat[2][2] * lin[2],
    ]
    return tuple(max(0.0, min(1.0, v)) for v in out)  # type: ignore[return-value]


def linear_to_lab(lin: tuple[float, float, float]) -> tuple[float, float, float]:
    x = 0.4124564 * lin[0] + 0.3575761 * lin[1] + 0.1804375 * lin[2]
    y = 0.2126729 * lin[0] + 0.7151522 * lin[1] + 0.0721750 * lin[2]
    z = 0.0193339 * lin[0] + 0.1191920 * lin[1] + 0.9503041 * lin[2]
    d = 6.0 / 29.0

    def f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > d**3 else t / (3.0 * d * d) + 4.0 / 29.0

    fx, fy, fz = f(x / 0.95047), f(y / 1.0), f(z / 1.08883)
    return 116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz)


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


def min_cvd_delta_e(a: str, b: str) -> float:
    la, lb = hex_to_linear(a), hex_to_linear(b)
    dp = ciede2000(linear_to_lab(sim_linear(la, PROTAN)), linear_to_lab(sim_linear(lb, PROTAN)))
    dd = ciede2000(linear_to_lab(sim_linear(la, DEUTAN)), linear_to_lab(sim_linear(lb, DEUTAN)))
    return min(dp, dd)


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> list[float]:
    if n <= 0:
        return [0.0, 0.0]
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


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
            {
                "id": "main",
                "name": "Main",
                "visible": True,
                "locked": False,
                "roots": [],
            }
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
    font_family: str | None = None,
    halo_hex: str | None = None,
    halo_pt: float | None = None,
) -> dict[str, Any]:
    node: dict[str, Any] = {
        "type": "text",
        "id": nid,
        "name": nid,
        "visible": True,
        "locked": False,
        "opacity": 1.0,
        "creditIds": [],
        "originMm": [r3(origin[0]), r3(origin[1])],
        "rotationDeg": 0.0,
        "scale": round(scale, 6),
        "runs": [
            {
                "text": text,
                "bold": False,
                "italic": False,
                "baseline": "normal",
                "ink": ink,
            }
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
    kind: str = "rect",
) -> dict[str, Any]:
    return {
        "type": "shape",
        "id": nid,
        "name": nid,
        "visible": True,
        "locked": False,
        "opacity": round(opacity, 6),
        "creditIds": [],
        "originMm": [r3(origin[0]), r3(origin[1])],
        "rotationDeg": 0.0,
        "scale": round(scale, 6),
        "kind": kind,
        "widthMm": r3(w),
        "heightMm": r3(h),
        "radiusMm": 0.0,
        "fill": fill,
        "stroke": stroke,
        "strokePt": r3(stroke_pt),
    }


def make_panel_group(
    gid: str,
    letter: str,
    frame: dict[str, float],
    children: list[str],
    label_pt: float = 8.0,
    origin: list[float] | None = None,
) -> dict[str, Any]:
    return {
        "type": "group",
        "id": gid,
        "name": gid,
        "visible": True,
        "locked": False,
        "opacity": 1.0,
        "creditIds": [],
        "originMm": [0.0, 0.0] if origin is None else [r3(origin[0]), r3(origin[1])],
        "rotationDeg": 0.0,
        "scale": 1.0,
        "children": children,
        "panel": {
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
    }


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


def make_icon_and_credit(
    nid: str,
    icon_id: str,
    spdx: str = "CC0-1.0",
    zero_elig: bool = True,
    notice: str | None = None,
    mod_hist: list[str] | None = None,
    attach_credit_id: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    dummy_hash = "a" * 64
    if notice is None:
        if spdx == "CC-BY-4.0":
            notice = "Asset by Author (CC-BY-4.0, https://creativecommons.org/licenses/by/4.0/)"
        elif spdx == "CC-BY-3.0":
            notice = "Asset by Author (CC-BY-3.0, https://creativecommons.org/licenses/by/3.0/)"
        else:
            notice = f"Asset by Author ({spdx})"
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
        "originMm": [20.0, 20.0],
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
            "key": pid,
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
def synth_textured_png(seed_val: int, w: int = 128, h: int = 128, transform: str | None = None) -> bytes:
    """Create a rich, high-variance asymmetric biological texture PNG (for FIG-003/009/011/013)."""
    rng = random.Random(seed_val)
    img = Image.new("RGB", (w, h), (18, 22, 30))
    draw = ImageDraw.Draw(img)
    # Asymmetric gradient + cell-like blobs so D4 orientations are well-separated unless truly duplicated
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
        # Mild brightness offset (+6) -> different SHA-256, near-1.0 zero-mean NCC!
        px = img.load()
        for yy in range(h):
            for xx in range(w):
                r, g, b = px[xx, yy]
                px[xx, yy] = (min(255, r + 6), min(255, g + 6), min(255, b + 6))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def synth_clean_svg(w_mm: float = 60.0, h_mm: float = 40.0) -> bytes:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_mm}mm" height="{h_mm}mm" '
        f'viewBox="0 0 {w_mm} {h_mm}">'
        f'<rect x="1" y="1" width="{w_mm-2}" height="{h_mm-2}" fill="#FFFFFF" stroke="#111827" stroke-width="0.35"/>'
        f'<circle cx="{w_mm/2}" cy="{h_mm/2}" r="6" fill="#0072B2"/>'
        f'</svg>'
    )
    return svg.encode("utf-8")


# ---------------------------------------------------------------------------
# Case builder across all 15 rules (100 positive + 100 negative per rule)
# ---------------------------------------------------------------------------
class AssetPool:
    def __init__(self, work_root: Path):
        self.work_root = work_root
        self.cache_dir = work_root / ".figsmith-cache"
        self.src_dir = work_root / "sources"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.src_dir.mkdir(parents=True, exist_ok=True)

    def put_asset(self, rel_name: str, data: bytes, put_cache: bool = True, put_source: bool = True) -> tuple[str, int, str]:
        sha = hashlib.sha256(data).hexdigest()
        if put_cache:
            cpath = self.cache_dir / sha
            if not cpath.exists():
                cpath.write_bytes(data)
        rel_file = f"sources/{rel_name}"
        if put_source:
            spath = self.work_root / rel_file
            if not spath.exists():
                spath.write_bytes(data)
        return sha, len(data), rel_file


def generate_cvd_color_pairs(rng: random.Random) -> tuple[list[tuple[str, str, float]], list[tuple[str, str, float]]]:
    """Deterministically find near-threshold failing (ΔE in [9.5, 11.8]) and passing (ΔE in [12.3, 15.5]) non-R/G pairs."""
    fail_near: list[tuple[str, str, float]] = []
    pass_near: list[tuple[str, str, float]] = []
    anchors = ["#0072B2", "#E69F00", "#56B4E9", "#CC79A7", "#D55E00", "#8B5CF6", "#0D9488", "#6366F1"]
    for _ in range(12000):
        if len(fail_near) >= 60 and len(pass_near) >= 60:
            break
        base = rng.choice(anchors)
        br, bg, bb = hex_to_rgb8(base)
        dr = rng.randint(-55, 55)
        dg = rng.randint(-55, 55)
        db = rng.randint(-55, 55)
        other = rgb8_to_hex(br + dr, bg + dg, bb + db)
        if other == base:
            continue
        if (is_red_hex(base) and is_green_hex(other)) or (is_green_hex(base) and is_red_hex(other)):
            continue
        de = min_cvd_delta_e(base, other)
        if 9.0 <= de <= 11.8 and len(fail_near) < 60:
            fail_near.append((base, other, round(de, 3)))
        elif 12.3 <= de <= 16.0 and len(pass_near) < 60:
            pass_near.append((base, other, round(de, 3)))
    return fail_near, pass_near


def generate_contrast_inks() -> tuple[list[tuple[str, float]], list[tuple[str, float]], list[tuple[str, float]]]:
    """Generate grayscale hex colors on #FFFFFF in exact WCAG contrast bands:
    err (< 3.0), warn (3.0..4.5), pass (>= 4.5, with near-threshold 4.55..5.2)."""
    err_list: list[tuple[str, float]] = []
    warn_list: list[tuple[str, float]] = []
    pass_list: list[tuple[str, float]] = []
    for v in range(0, 250):
        h = rgb8_to_hex(v, v, v)
        cr = wcag_contrast(h, "#FFFFFF")
        if 1.3 <= cr <= 2.96:
            err_list.append((h, round(cr, 3)))
        elif 3.04 <= cr <= 4.46:
            warn_list.append((h, round(cr, 3)))
        elif 4.55 <= cr <= 18.0:
            pass_list.append((h, round(cr, 3)))
    return err_list, warn_list, pass_list


def build_all_cases(work_root: Path) -> list[dict[str, Any]]:
    rng = random.Random(SEED)
    pool = AssetPool(work_root)
    cases_dir = work_root / "cases"
    cases_dir.mkdir(parents=True, exist_ok=True)

    # Pre-generate reusable clean raster & SVG assets
    base_png_1000 = synth_textured_png(1001, 1000, 1000)
    sha_1000, bytes_1000, rel_1000 = pool.put_asset("base_1000.png", base_png_1000)

    base_png_600 = synth_textured_png(1002, 600, 600)
    sha_600, bytes_600, rel_600 = pool.put_asset("base_600.png", base_png_600)

    base_svg = synth_clean_svg(60.0, 40.0)
    sha_svg, bytes_svg, rel_svg = pool.put_asset("plot_clean.svg", base_svg)

    all_cases: list[dict[str, Any]] = []

    def add_case(
        rule: str,
        idx: int,
        expected_positive: bool,
        is_boundary: bool,
        subcase: str,
        doc: dict[str, Any],
        expected_codes: list[str],
        expected_node_ids: list[str],
        cli_format: str = "pdf",
        cli_dpi: int | None = None,
        case_subdir: Path | None = None,
    ) -> None:
        tag = "pos" if expected_positive else "neg"
        cid = f"{rule}_{tag}_{idx:03d}"
        doc["documentId"] = cid
        target_dir = case_subdir if case_subdir is not None else work_root
        doc_path = target_dir / f"{cid}.figsmith"
        doc_path.write_text(json.dumps(doc), encoding="utf-8")
        all_cases.append(
            {
                "case_id": cid,
                "rule": rule,
                "expected_positive": expected_positive,
                "is_boundary": is_boundary,
                "subcase": subcase,
                "expected_codes": expected_codes,
                "expected_node_ids": sorted(expected_node_ids),
                "doc_path": str(doc_path),
                "cli_format": cli_format,
                "cli_dpi": cli_dpi,
            }
        )

    # =========================================================================
    # FIG-001: Effective print type size (nature-2col: min=5.0 error, <6.0 warn)
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 40:
            # Near-threshold SMALL_TYPE error: 4.80..4.99 pt (including exact 4.95 pt)
            eff = 4.95 if i < 10 else round(4.80 + 0.19 * (i - 10) / 29.0, 3)
            scale = 0.5 if i % 4 == 0 else 1.0
            t = make_text("t_mut", "Sample label", [15.0, 20.0], font_pt=r3(eff / scale), scale=scale)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_case("FIG-001", i, True, True, "near_small_type", doc, ["SMALL_TYPE"], ["t_mut"])
        elif i < 70:
            # Clear SMALL_TYPE error: 2.5..4.6 pt
            eff = round(2.5 + 2.1 * (i - 40) / 29.0, 3)
            t = make_text("t_mut", "Tiny label", [15.0, 20.0], font_pt=eff)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_case("FIG-001", i, True, False, "clear_small_type", doc, ["SMALL_TYPE"], ["t_mut"])
        else:
            # NEAR_FLOOR warning: 5.05..5.95 pt (explicitly testing 5.05 and 5.95!)
            eff = 5.05 if i < 80 else (5.95 if i < 90 else round(5.10 + 0.80 * (i - 90) / 9.0, 3))
            t = make_text("t_mut", "Near floor label", [15.0, 20.0], font_pt=eff)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_case("FIG-001", i, True, True, "near_floor_warn", doc, ["NEAR_FLOOR"], ["t_mut"])

    for i in range(100):
        doc = make_doc("tmp")
        if i < 40:
            # Near-threshold passing: 6.01..6.20 pt (including 6.00 and 6.05 pt)
            eff = 6.05 if i < 15 else round(6.00 + 0.20 * (i - 15) / 24.0, 3)
            scale = 0.5 if i % 4 == 0 else 1.0
            t = make_text("t_ok", "Clean label", [15.0, 20.0], font_pt=r3(eff / scale), scale=scale)
            is_b = True
        else:
            eff = round(6.5 + 7.5 * (i - 40) / 59.0, 3)
            t = make_text("t_ok", "Clean label", [15.0, 20.0], font_pt=eff)
            is_b = False
        doc["nodes"]["t_ok"] = t
        doc["layers"][0]["roots"].append("t_ok")
        add_case("FIG-001", i, False, is_b, "passing_font_pt", doc, [], [])

    # =========================================================================
    # FIG-002: Glyph coverage & portable font families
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
        if i < 50:
            fam = nonportable[i % len(nonportable)]
            t = make_text("t_mut", f"Label {i}", [15.0, 20.0], font_pt=8.0, font_family=fam)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_case("FIG-002", i, True, False, "nonportable_family", doc, ["FAMILY"], ["t_mut"])
        else:
            txt = missing_glyph_texts[i % len(missing_glyph_texts)]
            t = make_text("t_mut", txt, [15.0, 20.0], font_pt=8.0, font_family="Arimo")
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_case("FIG-002", i, True, False, "missing_glyph", doc, ["MISSING_GLYPH"], ["t_mut"])

    for i in range(100):
        doc = make_doc("tmp")
        fam = None if i < 20 else portable[i % len(portable)]
        txt = clean_texts[i % len(clean_texts)]
        t = make_text("t_ok", txt, [15.0, 20.0], font_pt=8.0, font_family=fam)
        doc["nodes"]["t_ok"] = t
        doc["layers"][0]["roots"].append("t_ok")
        add_case("FIG-002", i, False, False, "portable_and_covered", doc, [], [])

    # =========================================================================
    # FIG-003: Embedded raster DPI & aspect ratio (min 300, stretch > 2%, PLOS > 600)
    # =========================================================================
    for i in range(100):
        if i < 30:
            # Near-threshold LOW_DPI: 285..299 DPI (including exact 295 DPI)
            dpi = 295.0 if i < 10 else round(285.0 + 14.0 * (i - 10) / 19.0, 2)
            w_mm = r3(1000.0 * 25.4 / dpi)
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_mut", [10.0, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-003", i, True, True, "near_low_dpi", doc, ["LOW_DPI"], ["lp_mut"])
        elif i < 55:
            # Clear LOW_DPI: 120..260 DPI
            dpi = round(120.0 + 140.0 * (i - 30) / 24.0, 2)
            w_mm = r3(600.0 * 25.4 / dpi)
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_mut", [10.0, 10.0], w_mm, w_mm, rel_600, sha_600, sha_600, bytes_600, [600, 600])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-003", i, True, False, "clear_low_dpi", doc, ["LOW_DPI"], ["lp_mut"])
        elif i < 80:
            # STRETCH: ratio > 1.02 (near-threshold 2.4%..5% for first 15, clear 10%..35% for rest)
            is_b = i < 70
            stretch = (0.025 + 0.025 * (i - 55) / 14.0) if is_b else (0.10 + 0.25 * (i - 70) / 9.0)
            w_mm = 60.0
            h_mm = r3(w_mm * (1.0 + stretch))
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_mut", [10.0, 10.0], w_mm, h_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-003", i, True, is_b, "stretch", doc, ["STRETCH"], ["lp_mut"])
        else:
            # PLOS_HIGH: DPI > 600 on plos-pace (near-threshold 605..630 DPI)
            dpi = round(605.0 + 200.0 * (i - 80) / 19.0, 2)
            w_mm = r3(1000.0 * 25.4 / dpi)
            doc = make_doc("tmp", preset="plos-pace")
            n, p = make_linked_panel("lp_mut", [10.0, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], preset="plos-pace")
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-003", i, True, i < 90, "plos_high_dpi", doc, ["PLOS_HIGH"], ["lp_mut"])

    for i in range(100):
        if i < 40:
            # Near-threshold passing DPI: 301..315 DPI (including exact 305 DPI)
            dpi = 305.0 if i < 10 else round(301.0 + 14.0 * (i - 10) / 29.0, 2)
            w_mm = r3(1000.0 * 25.4 / dpi)
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_ok", [10.0, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000])
            is_b = True
        elif i < 70:
            # Near-threshold passing stretch: 0.3%..1.8% (<= 2%)
            stretch = 0.003 + 0.015 * (i - 40) / 29.0
            w_mm = 60.0
            h_mm = r3(w_mm * (1.0 + stretch))
            doc = make_doc("tmp")
            n, p = make_linked_panel("lp_ok", [10.0, 10.0], w_mm, h_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000])
            is_b = True
        else:
            # Clean high DPI including plos-pace near 600 ceiling (580..598 DPI)
            is_plos = i >= 85
            dpi = round(580.0 + 18.0 * (i - 85) / 14.0, 2) if is_plos else round(350.0 + 200.0 * (i - 70) / 14.0, 2)
            w_mm = r3(1000.0 * 25.4 / dpi)
            preset = "plos-pace" if is_plos else "nature-2col"
            doc = make_doc("tmp", preset=preset)
            n, p = make_linked_panel("lp_ok", [10.0, 10.0], w_mm, w_mm, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], preset=preset)
            is_b = is_plos
        doc["nodes"]["lp_ok"] = n
        doc["provenance"]["lp_ok"] = p
        doc["layers"][0]["roots"].append("lp_ok")
        add_case("FIG-003", i, False, is_b, "passing_raster", doc, [], [])

    # =========================================================================
    # FIG-004: CVD-safe categorical colors & red/green adjacency
    # =========================================================================
    fail_cvd, pass_cvd = generate_cvd_color_pairs(rng)
    rg_reds = ["#E01010", "#D91818", "#CC1020", "#EE2020", "#B81515", "#FF0000", "#C82010", "#DC1414"]
    rg_greens = ["#10C020", "#18B818", "#00CC20", "#20D010", "#10B030", "#00FF00", "#22B518", "#14C814"]

    for i in range(100):
        doc = make_doc("tmp")
        if i < 40:
            c1 = rg_reds[i % len(rg_reds)]
            c2 = rg_greens[(i // len(rg_reds)) % len(rg_greens)]
            s1 = make_shape("sh_a", [15.0, 20.0], 25.0, 20.0, fill=c1, stroke="#111827")
            s2 = make_shape("sh_b", [45.0, 20.0], 25.0, 20.0, fill=c2, stroke="#111827")
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_case("FIG-004", i, True, False, "red_green", doc, ["RED_GREEN", "COLOR_PAIR"], ["sh_a", "sh_b"])
        else:
            c1, c2, _de = fail_cvd[(i - 40) % len(fail_cvd)]
            s1 = make_shape("sh_a", [15.0, 20.0], 25.0, 20.0, fill=c1, stroke="#111827")
            s2 = make_shape("sh_b", [50.0, 20.0], 25.0, 20.0, fill=c2, stroke="#111827")
            doc["nodes"]["sh_a"] = s1
            doc["nodes"]["sh_b"] = s2
            doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
            add_case("FIG-004", i, True, True, "near_cvd_delta_e", doc, ["COLOR_PAIR"], ["sh_a", "sh_b"])

    okabe_pairs = [
        ("#0072B2", "#E69F00"), ("#0072B2", "#D55E00"), ("#009E73", "#CC79A7"),
        ("#56B4E9", "#D55E00"), ("#0072B2", "#009E73"), ("#E69F00", "#CC79A7"),
        ("#111827", "#E69F00"), ("#0072B2", "#F0E442"),
    ]
    for i in range(100):
        doc = make_doc("tmp")
        if i < 50:
            c1, c2, _de = pass_cvd[i % len(pass_cvd)]
            is_b = True
        else:
            c1, c2 = okabe_pairs[i % len(okabe_pairs)]
            is_b = False
        s1 = make_shape("sh_a", [15.0, 20.0], 25.0, 20.0, fill=c1, stroke="#111827")
        s2 = make_shape("sh_b", [50.0, 20.0], 25.0, 20.0, fill=c2, stroke="#111827")
        doc["nodes"]["sh_a"] = s1
        doc["nodes"]["sh_b"] = s2
        doc["layers"][0]["roots"].extend(["sh_a", "sh_b"])
        add_case("FIG-004", i, False, is_b, "passing_cvd_pair", doc, [], [])

    # =========================================================================
    # FIG-005: Text overlap, clipping, and obscuring
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 40:
            # OVERLAP: two texts colliding (near-threshold offset 0.5..1.5 mm in Y vs clear 0 mm)
            dy = round(0.5 + 1.0 * i / 39.0, 3) if i < 20 else 0.0
            t1 = make_text("t_a", "Expression level", [20.0, 30.0], font_pt=8.0)
            t2 = make_text("t_b", "Expression level", [21.0, r3(30.0 + dy)], font_pt=8.0)
            doc["nodes"]["t_a"] = t1
            doc["nodes"]["t_b"] = t2
            doc["layers"][0]["roots"].extend(["t_a", "t_b"])
            add_case("FIG-005", i, True, i < 20, "text_overlap", doc, ["OVERLAP"], ["t_a", "t_b"])
        elif i < 70:
            # CLIP: text inside panel group overflowing panel frame (> 0.2 mm)
            overflow_x = round(0.4 + 4.0 * (i - 40) / 29.0, 3)
            frame = {"x": 15.0, "y": 15.0, "w": 30.0, "h": 25.0}
            # Put text near right edge so it overflows frame.x + frame.w = 45.0
            t1 = make_text("t_clip", "Long panel annotation text", [r3(42.0 + overflow_x * 0.2), 25.0], font_pt=8.0)
            grp = make_panel_group("p_grp", "a", frame, ["t_clip"])
            doc["nodes"]["t_clip"] = t1
            doc["nodes"]["p_grp"] = grp
            doc["layers"][0]["roots"].append("p_grp")
            add_case("FIG-005", i, True, i < 55, "panel_clip", doc, ["CLIP"], ["p_grp", "t_clip"])
        else:
            # OBSCURED: opaque shape placed AFTER text in paint order covering text
            t1 = make_text("t_obs", "Hidden label", [25.0, 30.0], font_pt=8.0)
            sh = make_shape("sh_cover", [24.0, 26.0], 25.0, 10.0, fill="#0072B2", stroke="#111827")
            doc["nodes"]["t_obs"] = t1
            doc["nodes"]["sh_cover"] = sh
            doc["layers"][0]["roots"].extend(["t_obs", "sh_cover"])
            add_case("FIG-005", i, True, False, "text_obscured", doc, ["OBSCURED"], ["sh_cover", "t_obs"])

    for i in range(100):
        doc = make_doc("tmp")
        if i < 40:
            # Well-separated text pairs (including near-threshold 4.0..5.5 mm vertical spacing for 8pt text)
            dy = round(4.5 + 4.0 * i / 39.0, 3)
            t1 = make_text("t_a", "Label A", [20.0, 30.0], font_pt=8.0)
            t2 = make_text("t_b", "Label B", [20.0, r3(30.0 + dy)], font_pt=8.0)
            doc["nodes"]["t_a"] = t1
            doc["nodes"]["t_b"] = t2
            doc["layers"][0]["roots"].extend(["t_a", "t_b"])
            add_case("FIG-005", i, False, i < 20, "clean_text_pair", doc, [], [])
        elif i < 70:
            # Text strictly inside panel frame
            frame = {"x": 15.0, "y": 15.0, "w": 60.0, "h": 35.0}
            t1 = make_text("t_in", "Inside label", [20.0, 28.0], font_pt=8.0)
            grp = make_panel_group("p_grp", "a", frame, ["t_in"])
            doc["nodes"]["t_in"] = t1
            doc["nodes"]["p_grp"] = grp
            doc["layers"][0]["roots"].append("p_grp")
            add_case("FIG-005", i, False, False, "clean_panel_text", doc, [], [])
        else:
            # Shape BEFORE text (background) with high contrast
            sh = make_shape("sh_bg", [20.0, 22.0], 45.0, 15.0, fill="#FFFFFF", stroke="#111827")
            t1 = make_text("t_top", "Visible label", [25.0, 30.0], font_pt=8.0, ink="#111827")
            doc["nodes"]["sh_bg"] = sh
            doc["nodes"]["t_top"] = t1
            doc["layers"][0]["roots"].extend(["sh_bg", "t_top"])
            add_case("FIG-005", i, False, False, "background_before_text", doc, [], [])

    # =========================================================================
    # FIG-006: Artboard width/height/caption_space and OUTSIDE geometry
    # =========================================================================
    for i in range(100):
        if i < 25:
            # WIDTH (|w - 183.0| > 0.5; near-threshold 182.3..182.45 or 183.55..183.7)
            delta = (0.55 + 0.25 * i / 14.0) if i < 15 else (2.0 + 15.0 * (i - 15) / 9.0)
            w = r3(183.0 + delta if i % 2 == 0 else 183.0 - delta)
            doc = make_doc("tmp", width_mm=w, height_mm=120.0)
            add_case("FIG-006", i, True, i < 15, "bad_width", doc, ["WIDTH"], [])
        elif i < 50:
            # HEIGHT (> 247.0; near-threshold 247.1..248.5)
            h = r3(247.1 + 1.4 * (i - 25) / 14.0) if i < 40 else r3(250.0 + 30.0 * (i - 40) / 9.0)
            doc = make_doc("tmp", width_mm=183.0, height_mm=h)
            add_case("FIG-006", i, True, i < 40, "bad_height", doc, ["HEIGHT"], [])
        elif i < 70:
            # CAPTION_SPACE warning (170.0 < h <= 247.0; near-threshold 170.2..172.0)
            h = r3(170.2 + 1.8 * (i - 50) / 9.0) if i < 60 else r3(180.0 + 60.0 * (i - 60) / 9.0)
            doc = make_doc("tmp", width_mm=183.0, height_mm=h)
            add_case("FIG-006", i, True, i < 60, "caption_space_warn", doc, ["CAPTION_SPACE"], [])
        else:
            # OUTSIDE node (shape extending past right edge x=183.0 by 0.1..15 mm)
            over = r3(0.1 + 0.5 * (i - 70) / 14.0) if i < 85 else r3(2.0 + 15.0 * (i - 85) / 14.0)
            doc = make_doc("tmp", width_mm=183.0, height_mm=120.0)
            sh = make_shape("sh_out", [r3(183.0 - 20.0 + over), 20.0], 20.0, 20.0)
            doc["nodes"]["sh_out"] = sh
            doc["layers"][0]["roots"].append("sh_out")
            add_case("FIG-006", i, True, i < 85, "outside_node", doc, ["OUTSIDE"], ["sh_out"])

    for i in range(100):
        if i < 30:
            # Near-threshold valid width (182.55..183.45 mm)
            w = r3(182.55 + 0.90 * i / 29.0)
            doc = make_doc("tmp", width_mm=w, height_mm=120.0)
            is_b = True
        elif i < 60:
            # Near-threshold valid height (167.0..170.0 mm)
            h = r3(167.0 + 3.0 * (i - 30) / 29.0)
            doc = make_doc("tmp", width_mm=183.0, height_mm=h)
            is_b = True
        else:
            # Shape tightly inside artboard (0.1..5.0 mm margin)
            margin = r3(0.15 + 4.85 * (i - 60) / 39.0)
            doc = make_doc("tmp", width_mm=183.0, height_mm=120.0)
            sh = make_shape("sh_in", [r3(183.0 - 20.0 - margin), 20.0], 20.0, 20.0)
            doc["nodes"]["sh_in"] = sh
            doc["layers"][0]["roots"].append("sh_in")
            is_b = i < 80
        add_case("FIG-006", i, False, is_b, "passing_artboard", doc, [], [])

    # =========================================================================
    # FIG-007: Panel letters, label size, and grid jitter (nature-2col: lower, 8.0pt, jitter 0.25..3.5mm)
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 35:
            # LETTER: swapped ('b', 'a') or wrong case ('A', 'B')
            if i < 18:
                g1 = make_panel_group("p_a", "b", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
                g2 = make_panel_group("p_b", "a", {"x": 95.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
                exp = ["p_a", "p_b"]
            else:
                g1 = make_panel_group("p_a", "A", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
                g2 = make_panel_group("p_b", "B", {"x": 95.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
                exp = ["p_a", "p_b"]
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            add_case("FIG-007", i, True, False, "bad_letter", doc, ["LETTER"], exp)
        elif i < 70:
            # LABEL_SIZE: label_pt != 8.0 (near-threshold 7.8..7.95 and 8.05..8.2; keep >= 6.0 so FIG-001 stays clean)
            is_b = i < 55
            lpt = r3(7.85 + 0.1 * ((i - 35) % 2) if is_b else 10.0 + (i - 55) * 0.2)
            if lpt == 8.0:
                lpt = 8.1
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [], label_pt=lpt)
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": 10.0, "w": 75.0, "h": 50.0}, [], label_pt=8.0)
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            add_case("FIG-007", i, True, is_b, "bad_label_size", doc, ["LABEL_SIZE"], ["p_a"])
        else:
            # GRID: row offset in (0.25, 3.5) mm (near-threshold 0.28..0.5 and 3.1..3.45)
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
            add_case("FIG-007", i, True, is_b, "grid_jitter", doc, ["GRID"], ["p_a", "p_b"])

    for i in range(100):
        doc = make_doc("tmp")
        if i < 40:
            # Near-threshold aligned grid (dy in [0.0, 0.24] mm)
            dy = r3(0.24 * i / 39.0)
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": r3(10.0 + dy), "w": 75.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            add_case("FIG-007", i, False, True, "near_aligned_grid", doc, [], [])
        elif i < 70:
            # Intentional stagger (dy >= 3.6 mm -> outside [0.25, 3.5] jitter window)
            dy = r3(3.6 + 5.0 * (i - 40) / 29.0)
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": r3(10.0 + dy), "w": 75.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            add_case("FIG-007", i, False, i < 55, "intentional_stagger", doc, [], [])
        else:
            # Clean 2x2 grid (a, b, c, d)
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            g3 = make_panel_group("p_c", "c", {"x": 10.0, "y": 70.0, "w": 75.0, "h": 50.0}, [])
            g4 = make_panel_group("p_d", "d", {"x": 95.0, "y": 70.0, "w": 75.0, "h": 50.0}, [])
            for k_id, g in (("p_a", g1), ("p_b", g2), ("p_c", g3), ("p_d", g4)):
                doc["nodes"][k_id] = g
                doc["layers"][0]["roots"].append(k_id)
            add_case("FIG-007", i, False, False, "clean_2x2_grid", doc, [], [])

    # =========================================================================
    # FIG-008: Hairline strokes (<0.25 err, <0.5 warn) & WCAG contrast (<3.0 err, <4.5 warn)
    # =========================================================================
    err_inks, warn_inks, pass_inks = generate_contrast_inks()
    # Sort pass_inks ascending by contrast so first entries are near 4.55..4.8:1
    pass_inks.sort(key=lambda x: x[1])
    warn_inks.sort(key=lambda x: -x[1])  # highest near 4.46:1 first
    err_inks.sort(key=lambda x: -x[1])   # highest near 2.96:1 first

    for i in range(100):
        doc = make_doc("tmp")
        if i < 25:
            # HAIRLINE (< 0.25 pt; near-threshold 0.22..0.245)
            sw = r3(0.245 - 0.002 * i) if i < 15 else r3(0.05 + 0.015 * (i - 15))
            sh = make_shape("sh_mut", [20.0, 20.0], 30.0, 20.0, fill=None, stroke="#111827", stroke_pt=sw)
            doc["nodes"]["sh_mut"] = sh
            doc["layers"][0]["roots"].append("sh_mut")
            add_case("FIG-008", i, True, i < 15, "hairline_stroke", doc, ["HAIRLINE"], ["sh_mut"])
        elif i < 50:
            # THIN (0.25 <= w < 0.50; near-threshold 0.47..0.495)
            k = i - 25
            sw = r3(0.495 - 0.002 * k) if k < 15 else r3(0.26 + 0.015 * (k - 15))
            sh = make_shape("sh_mut", [20.0, 20.0], 30.0, 20.0, fill=None, stroke="#111827", stroke_pt=sw)
            doc["nodes"]["sh_mut"] = sh
            doc["layers"][0]["roots"].append("sh_mut")
            add_case("FIG-008", i, True, k < 15, "thin_stroke", doc, ["THIN"], ["sh_mut"])
        elif i < 75:
            # CONTRAST error (< 3.0:1 on #FFFFFF)
            k = i - 50
            ink, cr = err_inks[k % len(err_inks)]
            t = make_text("t_mut", "Low contrast text", [20.0, 25.0], font_pt=8.0, ink=ink)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_case("FIG-008", i, True, cr >= 2.7, "contrast_error", doc, ["CONTRAST"], ["t_mut"])
        else:
            # LOW_CONTRAST warning (3.0 <= cr < 4.5:1; including 4.35..4.46:1!)
            k = i - 75
            ink, cr = warn_inks[k % len(warn_inks)]
            t = make_text("t_mut", "Sub-AA contrast text", [20.0, 25.0], font_pt=8.0, ink=ink)
            doc["nodes"]["t_mut"] = t
            doc["layers"][0]["roots"].append("t_mut")
            add_case("FIG-008", i, True, cr >= 4.2, "low_contrast_warn", doc, ["LOW_CONTRAST"], ["t_mut"])

    for i in range(100):
        doc = make_doc("tmp")
        if i < 50:
            # Passing stroke (>= 0.5 pt; near-threshold 0.50..0.55)
            sw = r3(0.50 + 0.002 * i) if i < 25 else r3(0.6 + 0.06 * (i - 25))
            sh = make_shape("sh_ok", [20.0, 20.0], 30.0, 20.0, fill=None, stroke="#111827", stroke_pt=sw)
            doc["nodes"]["sh_ok"] = sh
            doc["layers"][0]["roots"].append("sh_ok")
            add_case("FIG-008", i, False, i < 25, "passing_stroke", doc, [], [])
        else:
            # Passing WCAG contrast (>= 4.5:1; near-threshold 4.55..4.95:1)
            k = i - 50
            ink, cr = pass_inks[k % len(pass_inks)] if k < 25 else pass_inks[min(len(pass_inks) - 1, 25 + k)]
            t = make_text("t_ok", "Legible text", [20.0, 25.0], font_pt=8.0, ink=ink)
            doc["nodes"]["t_ok"] = t
            doc["layers"][0]["roots"].append("t_ok")
            add_case("FIG-008", i, False, cr <= 5.0, "passing_contrast", doc, [], [])

    # =========================================================================
    # FIG-009: Scale bars on microscopy panels
    # =========================================================================
    micro_mods = ["fluorescence", "brightfield", "histology", "em", "spatial_if"]
    for i in range(100):
        doc = make_doc("tmp")
        mod = micro_mods[i % len(micro_mods)]
        if i < 50:
            # NO_BAR: missing scale bar (35), missing um_per_px with bar (10), or cropped embedded bar (5)
            if i < 35:
                n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=0.5, embedded_bar_verified=False)
                doc["nodes"]["lp_mut"] = n
                doc["provenance"]["lp_mut"] = p
                doc["layers"][0]["roots"].append("lp_mut")
                sub = "missing_bar"
            elif i < 45:
                n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=None, embedded_bar_verified=False)
                sb = make_scale_bar("sb_1", "lp_mut", 50.0)
                doc["nodes"]["lp_mut"] = n
                doc["nodes"]["sb_1"] = sb
                doc["provenance"]["lp_mut"] = p
                doc["layers"][0]["roots"].extend(["lp_mut", "sb_1"])
                sub = "uncalibrated_bar"
            else:
                n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=0.5, embedded_bar_verified=True, crop_rect={"x": 0.1, "y": 0.1, "w": 0.7, "h": 0.7})
                doc["nodes"]["lp_mut"] = n
                doc["provenance"]["lp_mut"] = p
                doc["layers"][0]["roots"].append("lp_mut")
                sub = "cropped_embedded_bar"
            add_case("FIG-009", i, True, False, sub, doc, ["NO_BAR"], ["lp_mut"])
        else:
            # BAD_BAR: scale bar length overflows panel width (panel=60mm, 1000px * 0.5um/px = 500um FOV; inset=2mm -> max fit=483.33um)
            # Near-threshold: 486..500 um overflows by ~0.3..2mm!
            k = i - 50
            length_um = round(486.0 + 1.0 * k, 2) if k < 25 else round(520.0 + 10.0 * (k - 25), 2)
            n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=0.5)
            sb = make_scale_bar("sb_mut", "lp_mut", length_um, inset_mm=[2.0, 2.0])
            doc["nodes"]["lp_mut"] = n
            doc["nodes"]["sb_mut"] = sb
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].extend(["lp_mut", "sb_mut"])
            add_case("FIG-009", i, True, k < 25, "bad_bar_overflow", doc, ["BAD_BAR"], ["lp_mut", "sb_mut"])

    for i in range(100):
        doc = make_doc("tmp")
        mod = micro_mods[i % len(micro_mods)]
        if i < 60:
            # Calibrated microscopy panel + fitting scale bar (near-threshold 440..478 um inside 483 um available!)
            length_um = round(440.0 + 38.0 * i / 29.0, 2) if i < 30 else round(50.0 + 200.0 * (i - 30) / 29.0, 2)
            n, p = make_linked_panel("lp_ok", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=0.5)
            sb = make_scale_bar("sb_ok", "lp_ok", length_um, inset_mm=[2.0, 2.0])
            doc["nodes"]["lp_ok"] = n
            doc["nodes"]["sb_ok"] = sb
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].extend(["lp_ok", "sb_ok"])
            add_case("FIG-009", i, False, i < 30, "valid_scale_bar", doc, [], [])
        elif i < 80:
            # Uncropped embedded bar verified
            n, p = make_linked_panel("lp_ok", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality=mod, um_per_px=0.5, embedded_bar_verified=True)
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_case("FIG-009", i, False, False, "embedded_bar_verified", doc, [], [])
        else:
            # Non-microscopy panel (blot / other)
            n, p = make_linked_panel("lp_ok", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], modality="blot")
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_case("FIG-009", i, False, False, "non_microscopy", doc, [], [])

    # =========================================================================
    # FIG-010: License gate & credit ledger
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 35:
            # Missing credit on IconNode (creditIds=[], attribution={})
            ic, _cr = make_icon_and_credit("ic_mut", f"icon_a_{i}", attach_credit_id=False)
            doc["nodes"]["ic_mut"] = ic
            doc["layers"][0]["roots"].append("ic_mut")
            add_case("FIG-010", i, True, False, "missing_credit", doc, ["CREDIT"], ["ic_mut"])
        elif i < 70:
            # CC-BY-4.0 / CC-BY-3.0 missing required license URL in notice
            spdx = "CC-BY-4.0" if i % 2 == 0 else "CC-BY-3.0"
            ic, cr = make_icon_and_credit("ic_mut", f"icon_b_{i}", spdx=spdx, zero_elig=False, notice="Author credit without URL")
            doc["nodes"]["ic_mut"] = ic
            doc["attribution"][cr["id"]] = cr
            doc["layers"][0]["roots"].append("ic_mut")
            add_case("FIG-010", i, True, False, "missing_license_url", doc, ["CREDIT"], ["ic_mut"])
        else:
            # Wrong zero_attribution_eligible OR blank modifications_history entry
            if i < 85:
                ic, cr = make_icon_and_credit("ic_mut", f"icon_c_{i}", spdx="CC-BY-4.0", zero_elig=True)
            else:
                ic, cr = make_icon_and_credit("ic_mut", f"icon_c_{i}", spdx="CC0-1.0", zero_elig=True, mod_hist=["   "])
            doc["nodes"]["ic_mut"] = ic
            doc["attribution"][cr["id"]] = cr
            doc["layers"][0]["roots"].append("ic_mut")
            add_case("FIG-010", i, True, False, "invalid_credit_metadata", doc, ["CREDIT"], ["ic_mut"])

    valid_licenses = [
        ("CC0-1.0", True), ("PDM-1.0", True), ("US-Gov-PD", True),
        ("MIT", False), ("CC-BY-4.0", False), ("CC-BY-3.0", False),
    ]
    for i in range(100):
        doc = make_doc("tmp")
        spdx, zelig = valid_licenses[i % len(valid_licenses)]
        ic, cr = make_icon_and_credit("ic_ok", f"icon_ok_{i}", spdx=spdx, zero_elig=zelig)
        doc["nodes"]["ic_ok"] = ic
        doc["attribution"][cr["id"]] = cr
        doc["layers"][0]["roots"].append("ic_ok")
        add_case("FIG-010", i, False, False, "valid_credit", doc, [], [])

    # =========================================================================
    # FIG-011: Provenance staleness & media integrity
    # =========================================================================
    # Use a dedicated isolated subdirectory for FIG-011 tampered/missing cache tests so they never pollute shared cache!
    fig11_dir = work_root / "fig11_isolated"
    fig11_dir.mkdir(parents=True, exist_ok=True)
    fig11_pool = AssetPool(fig11_dir)
    # Valid source file in fig11_dir
    f11_ok_sha, f11_ok_bytes, f11_ok_rel = fig11_pool.put_asset("ok_src.png", base_png_1000)
    # Stale source file: on disk has different bytes than recorded source_sha
    stale_src_bytes = synth_textured_png(2011, 1000, 1000)
    _, _, f11_stale_rel = fig11_pool.put_asset("stale_src.png", stale_src_bytes, put_cache=False, put_source=True)
    # Tampered cache entry: filename is fake_sha, content is different bytes!
    tampered_sha = hashlib.sha256(b"tampered_expected_digest_seed").hexdigest()
    (fig11_pool.cache_dir / tampered_sha).write_bytes(base_png_1000)
    # Missing cache entry: sha not written to cache
    missing_sha = hashlib.sha256(b"missing_cache_entry_seed").hexdigest()

    for i in range(100):
        doc = make_doc("tmp")
        if i < 35:
            # HASH_MISMATCH_TAMPERED
            n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, f11_ok_rel, f11_ok_sha, tampered_sha, f11_ok_bytes, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-011", i, True, False, "tampered_media", doc, ["HASH_MISMATCH_TAMPERED"], ["lp_mut"], case_subdir=fig11_dir)
        elif i < 70:
            # MISSING_MEDIA
            n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, f11_ok_rel, f11_ok_sha, missing_sha, f11_ok_bytes, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-011", i, True, False, "missing_media", doc, ["MISSING_MEDIA"], ["lp_mut"], case_subdir=fig11_dir)
        elif i < 85:
            # SOURCE_MODIFIED_STALE (cache valid, source file changed on disk)
            n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, f11_stale_rel, f11_ok_sha, f11_ok_sha, f11_ok_bytes, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-011", i, True, False, "source_modified_stale", doc, ["SOURCE_MODIFIED_STALE"], ["lp_mut"], case_subdir=fig11_dir)
        else:
            # MISSING_SOURCE_FILE (cache valid, source file absent)
            n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, "sources/does_not_exist.png", f11_ok_sha, f11_ok_sha, f11_ok_bytes, [1000, 1000])
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-011", i, True, False, "missing_source_file", doc, ["MISSING_SOURCE_FILE"], ["lp_mut"], case_subdir=fig11_dir)

    for i in range(100):
        doc = make_doc("tmp")
        n, p = make_linked_panel("lp_ok", [15.0, 15.0], 60.0, 60.0, f11_ok_rel, f11_ok_sha, f11_ok_sha, f11_ok_bytes, [1000, 1000])
        doc["nodes"]["lp_ok"] = n
        doc["provenance"]["lp_ok"] = p
        doc["layers"][0]["roots"].append("lp_ok")
        add_case("FIG-011", i, False, False, "verified_provenance", doc, [], [], case_subdir=fig11_dir)

    # =========================================================================
    # FIG-012: Upstream audit roll-up
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 50:
            findings = [{"code": f"UP_ERR_{j}", "severity": "error"} for j in range(1 + (i % 3))]
            n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], app="pixelogy", selector_kind="panel", audit_list=findings)
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-012", i, True, False, "upstream_error", doc, ["UPSTREAM_ERROR"], ["lp_mut"])
        else:
            findings = [{"code": f"UP_WARN_{j}", "severity": "warning"} for j in range(1 + (i % 3))]
            n, p = make_linked_panel("lp_mut", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], app="pixelogy", selector_kind="panel", audit_list=findings)
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-012", i, True, False, "upstream_warning", doc, ["UPSTREAM_WARNING"], ["lp_mut"])

    for i in range(100):
        doc = make_doc("tmp")
        if i < 60:
            n, p = make_linked_panel("lp_ok", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], app="pixelogy", selector_kind="panel", audit_list=[])
        else:
            n, p = make_linked_panel("lp_ok", [15.0, 15.0], 60.0, 60.0, rel_1000, sha_1000, sha_1000, bytes_1000, [1000, 1000], app="local", selector_kind="image", audit_list=None)
        doc["nodes"]["lp_ok"] = n
        doc["provenance"]["lp_ok"] = p
        doc["layers"][0]["roots"].append("lp_ok")
        add_case("FIG-012", i, False, False, "clean_upstream", doc, [], [])

    # =========================================================================
    # FIG-013: Raster duplication screening (exact + 8-orientation dihedral D4 NCC)
    # =========================================================================
    # Pre-generate 25 distinct base textures + their dihedral variants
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

    for i in range(100):
        doc = make_doc("tmp")
        b_sha, b_bytes, b_rel = dup_bases[i % len(dup_bases)]
        if i < 40:
            # Exact duplicate (same media SHA-256 in two panels without zoomSource)
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, b_rel, b_sha, b_sha, b_bytes, [360, 360])
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 30.0, 30.0, b_rel, b_sha, b_sha, b_bytes, [360, 360])
            sub = "exact_duplicate"
        else:
            # Dihedral D4 duplicate (rotated / flipped / rotated+brightness-jitter, different SHA-256!)
            tr_idx = (i - 40) % len(d4_transforms)
            v_sha, v_bytes, v_rel = dup_variants[i % len(dup_bases)][tr_idx]
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, b_rel, b_sha, b_sha, b_bytes, [360, 360])
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 30.0, 30.0, v_rel, v_sha, v_sha, v_bytes, [360, 360])
            sub = f"dihedral_{d4_transforms[tr_idx]}"
        doc["nodes"]["lp_a"] = n1
        doc["nodes"]["lp_b"] = n2
        doc["provenance"]["lp_a"] = p1
        doc["provenance"]["lp_b"] = p2
        doc["layers"][0]["roots"].extend(["lp_a", "lp_b"])
        add_case("FIG-013", i, True, False, sub, doc, ["DUPLICATE"], ["lp_a", "lp_b"])

    for i in range(100):
        doc = make_doc("tmp")
        if i < 60:
            # Two genuinely distinct biological textures
            idx1 = i % len(dup_bases)
            idx2 = (i + 1 + (i // len(dup_bases))) % len(dup_bases)
            if idx2 == idx1:
                idx2 = (idx1 + 1) % len(dup_bases)
            s1, b1, r1 = dup_bases[idx1]
            s2, b2, r2 = dup_bases[idx2]
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, r1, s1, s1, b1, [360, 360])
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 30.0, 30.0, r2, s2, s2, b2, [360, 360])
            sub = "distinct_textures"
        else:
            # Declared legitimate zoom inset (same file, strict cropRect + zoomSource)
            s1, b1, r1 = dup_bases[i % len(dup_bases)]
            n1, p1 = make_linked_panel("lp_a", [10.0, 15.0], 30.0, 30.0, r1, s1, s1, b1, [360, 360])
            crop = {"x": 0.2, "y": 0.2, "w": 0.5, "h": 0.5}
            zsrc = {"panelId": "lp_a", "rectNorm": crop}
            n2, p2 = make_linked_panel("lp_b", [50.0, 15.0], 15.0, 15.0, r1, s1, s1, b1, [360, 360], crop_rect=crop, zoom_source=zsrc)
            sub = "declared_zoom_inset"
        doc["nodes"]["lp_a"] = n1
        doc["nodes"]["lp_b"] = n2
        doc["provenance"]["lp_a"] = p1
        doc["provenance"]["lp_b"] = p2
        doc["layers"][0]["roots"].extend(["lp_a", "lp_b"])
        add_case("FIG-013", i, False, False, sub, doc, [], [])

    # =========================================================================
    # FIG-014: Target-format preflight (DPI floor/ceiling, PLOS TIFF/bg, Cell GA px)
    # =========================================================================
    for i in range(100):
        if i < 35:
            # Near-threshold below min_dpi on nature-2col (285..299, including 295 & 299)
            dpi = 295 if i < 10 else (299 if i < 20 else 285 + (i - 20))
            doc = make_doc("tmp", preset="nature-2col")
            add_case("FIG-014", i, True, True, "near_below_min_dpi", doc, ["FORMAT"], [], cli_format="png", cli_dpi=dpi)
        elif i < 60:
            # Near-threshold above max_dpi=300 on poster-48x36 (301..330)
            dpi = 301 + (i - 35)
            doc = make_doc("tmp", preset="poster-48x36")
            add_case("FIG-014", i, True, i < 50, "near_above_max_dpi", doc, ["FORMAT"], [], cli_format="png", cli_dpi=dpi)
        elif i < 80:
            # plos-pace wrong format (PNG instead of TIFF) or disallowed DPI (350) or non-white bg
            if i < 68:
                doc = make_doc("tmp", preset="plos-pace")
                fmt, dpi = "png", 300
            elif i < 74:
                doc = make_doc("tmp", preset="plos-pace")
                fmt, dpi = "tiff", 350
            else:
                doc = make_doc("tmp", preset="plos-pace", background_hex="#0F172A")
                fmt, dpi = "tiff", 300
            add_case("FIG-014", i, True, False, "plos_pace_format", doc, ["FORMAT"], [], cli_format=fmt, cli_dpi=dpi)
        else:
            # cell-graphical-abstract wrong DPI (299 or 301 instead of 300)
            dpi = 299 if i % 2 == 0 else 301
            doc = make_doc("tmp", preset="cell-graphical-abstract")
            add_case("FIG-014", i, True, True, "cell_ga_dpi", doc, ["FORMAT"], [], cli_format="png", cli_dpi=dpi)

    for i in range(100):
        if i < 40:
            # Near-threshold passing nature-2col raster DPI (300..315, including exact 300 & 305)
            dpi = 305 if i < 10 else (300 if i < 20 else 301 + (i - 20))
            doc = make_doc("tmp", preset="nature-2col")
            add_case("FIG-014", i, False, True, "near_passing_min_dpi", doc, [], [], cli_format="png", cli_dpi=dpi)
        elif i < 70:
            # Near-threshold passing poster-48x36 (150..164 and 286..300)
            dpi = 150 + (i - 40) if i < 55 else 286 + (i - 55)
            doc = make_doc("tmp", preset="poster-48x36")
            add_case("FIG-014", i, False, True, "near_passing_poster_dpi", doc, [], [], cli_format="png", cli_dpi=dpi)
        elif i < 85:
            # Passing cell-graphical-abstract exact 300 DPI (1200x1200 px)
            doc = make_doc("tmp", preset="cell-graphical-abstract")
            add_case("FIG-014", i, False, False, "passing_cell_ga", doc, [], [], cli_format="png", cli_dpi=300)
        else:
            # Passing vector PDF/SVG
            fmt = "pdf" if i % 2 == 0 else "svg"
            doc = make_doc("tmp", preset="nature-2col")
            add_case("FIG-014", i, False, False, "passing_vector", doc, [], [], cli_format=fmt, cli_dpi=None)

    # =========================================================================
    # FIG-015: Plot distortion (>3%), connector crossings (>4), caption mismatches
    # =========================================================================
    for i in range(100):
        doc = make_doc("tmp")
        if i < 35:
            # DISTORTION on linked SVG plot (near-threshold 3.3%..5.5% for first 20, clear 10%..30% for rest)
            is_b = i < 20
            dist = (0.033 + 0.022 * i / 19.0) if is_b else (0.10 + 0.20 * (i - 20) / 14.0)
            w_mm = r3(60.0 * (1.0 + dist))
            n, p = make_linked_panel(
                "lp_mut", [15.0, 15.0], w_mm, 40.0, rel_svg, sha_svg, sha_svg, bytes_svg, None,
                mime="image/svg+xml", render_format="svg", modality="plot", selector_kind="plot",
                render_w_mm=60.0, render_h_mm=40.0,
            )
            doc["nodes"]["lp_mut"] = n
            doc["provenance"]["lp_mut"] = p
            doc["layers"][0]["roots"].append("lp_mut")
            add_case("FIG-015", i, True, is_b, "plot_distortion", doc, ["DISTORTION"], ["lp_mut"])
        elif i < 70:
            # CROSSINGS: > 4 interior crossings between straight connectors (near-threshold 5-6 vs clear 10)
            # 4 nodes on left col, 4 nodes on right col; connecting L_k -> R_(3-k) gives C(4,2) = 6 crossings!
            # Removing one diagonal gives 3 crossings; 4 reversed pairs = 6 crossings (all pairwise cross!).
            # Even better: 4 pairs reversed = 6 crossings; or 5 nodes -> 10 crossings; or 4 pairs where 1 doesn't cross = 5 crossings!
            is_b = i < 55
            # Left column nodes l0..l3, right column nodes r0..r3
            for k in range(4):
                doc["nodes"][f"l{k}"] = make_shape(f"l{k}", [15.0, 15.0 + 25.0 * k], 14.0, 12.0, fill="#0072B2")
                doc["nodes"][f"r{k}"] = make_shape(f"r{k}", [95.0, 15.0 + 25.0 * k], 14.0, 12.0, fill="#E69F00")
                doc["layers"][0]["roots"].extend([f"l{k}", f"r{k}"])
            if is_b:
                # 4 reversed edges: (0->3, 1->2, 2->1, 3->0) = 6 crossings; tweak endpoints to get 5 crossings!
                # Edges: (l0->r3), (l1->r2), (l2->r1), (l3->r0) -> 6 crossings; (l0->r3, l1->r2, l2->r0, l3->r1) -> 5 crossings!
                edges = [("l0", "r3"), ("l1", "r2"), ("l2", "r0"), ("l3", "r1")]
            else:
                # 6 crossings + extra diagonal = 9+ crossings
                edges = [("l0", "r3"), ("l1", "r2"), ("l2", "r1"), ("l3", "r0"), ("l0", "r2"), ("l3", "r1")]
            cids = []
            for ei, (u, v) in enumerate(edges):
                cid = f"c_{ei}"
                doc["nodes"][cid] = make_connector(cid, u, "east", v, "west")
                doc["layers"][0]["roots"].append(cid)
                cids.append(cid)
            add_case("FIG-015", i, True, is_b, "connector_crossings", doc, ["CROSSINGS"], cids)
        else:
            # CAPTION mismatch: missing panel in captionPanelRefs or dangling ref
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            if i < 85:
                doc["captionPanelRefs"] = ["a"]  # missing 'b' -> bad_nodes = ["p_b"]
                exp_nodes = ["p_b"]
            else:
                doc["captionPanelRefs"] = ["a", "b", "c"]  # dangling 'c' -> bad_nodes = []
                exp_nodes = []
            add_case("FIG-015", i, True, False, "caption_mismatch", doc, ["CAPTION"], exp_nodes)

    for i in range(100):
        doc = make_doc("tmp")
        if i < 35:
            # Near-threshold passing plot distortion (0.0%..2.7%)
            dist = 0.027 * i / 34.0
            w_mm = r3(60.0 * (1.0 + dist))
            n, p = make_linked_panel(
                "lp_ok", [15.0, 15.0], w_mm, 40.0, rel_svg, sha_svg, sha_svg, bytes_svg, None,
                mime="image/svg+xml", render_format="svg", modality="plot", selector_kind="plot",
                render_w_mm=60.0, render_h_mm=40.0,
            )
            doc["nodes"]["lp_ok"] = n
            doc["provenance"]["lp_ok"] = p
            doc["layers"][0]["roots"].append("lp_ok")
            add_case("FIG-015", i, False, i >= 15, "passing_plot_aspect", doc, [], [])
        elif i < 70:
            # Passing connector crossings (near-threshold 3 or 4 crossings, <= 4!)
            for k in range(4):
                doc["nodes"][f"l{k}"] = make_shape(f"l{k}", [15.0, 15.0 + 25.0 * k], 14.0, 12.0, fill="#0072B2")
                doc["nodes"][f"r{k}"] = make_shape(f"r{k}", [95.0, 15.0 + 25.0 * k], 14.0, 12.0, fill="#E69F00")
                doc["layers"][0]["roots"].extend([f"l{k}", f"r{k}"])
            if i < 55:
                # Exact 4 crossings: (l0->r2), (l1->r3), (l2->r0), (l3->r1) -> pairs crossing: (0,2),(0,3),(1,2),(1,3) = 4!
                edges = [("l0", "r2"), ("l1", "r3"), ("l2", "r0"), ("l3", "r1")]
                is_b = True
            else:
                # 0 crossings (parallel)
                edges = [("l0", "r0"), ("l1", "r1"), ("l2", "r2"), ("l3", "r3")]
                is_b = False
            for ei, (u, v) in enumerate(edges):
                cid = f"c_{ei}"
                doc["nodes"][cid] = make_connector(cid, u, "east", v, "west")
                doc["layers"][0]["roots"].append(cid)
            add_case("FIG-015", i, False, is_b, "passing_crossings", doc, [], [])
        else:
            # Exact matching captionPanelRefs
            g1 = make_panel_group("p_a", "a", {"x": 10.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            g2 = make_panel_group("p_b", "b", {"x": 95.0, "y": 10.0, "w": 75.0, "h": 50.0}, [])
            doc["nodes"]["p_a"] = g1
            doc["nodes"]["p_b"] = g2
            doc["layers"][0]["roots"].extend(["p_a", "p_b"])
            doc["captionPanelRefs"] = ["a", "b"]
            add_case("FIG-015", i, False, False, "matching_caption_refs", doc, [], [])

    return all_cases


def evaluate_one(binary: str, case: dict[str, Any]) -> dict[str, Any]:
    cmd = [binary, "audit", case["doc_path"], "--format", case["cli_format"], "--json"]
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
            "exec_error": f"rc={proc.returncode}: {proc.stderr.strip()[:240]}",
            "outcome": "FN" if case["expected_positive"] else "FP",
            "latency_ms": elapsed_ms,
        }

    report = json.loads(proc.stdout)
    rule = case["rule"]
    # Collect ONLY error + warning findings for the target rule (info findings like CREDITS_PRESENT / SCOPE_CROSS_PANEL_ONLY are informational!)
    target_findings = [
        f
        for f in (report.get("errors", []) + report.get("warnings", []))
        if f.get("rule") == rule
    ]

    if case["expected_positive"]:
        # Strict verification: target rule triggered AND expected code matched AND exact mutated node IDs matched!
        matched = False
        for f in target_findings:
            code_ok = f.get("code") in case["expected_codes"]
            f_nodes = sorted(f.get("nodeIds", []))
            nodes_ok = f_nodes == case["expected_node_ids"]
            if code_ok and nodes_ok:
                matched = True
                break
        outcome = "TP" if matched else "FN"
    else:
        # Negative case: ZERO error/warning findings for target rule
        matched = len(target_findings) == 0
        outcome = "TN" if matched else "FP"

    res: dict[str, Any] = {
        "case_id": case["case_id"],
        "rule": rule,
        "expected_positive": case["expected_positive"],
        "is_boundary": case["is_boundary"],
        "subcase": case["subcase"],
        "outcome": outcome,
        "latency_ms": elapsed_ms,
    }
    if outcome in ("FN", "FP"):
        res["expected_codes"] = case["expected_codes"]
        res["expected_node_ids"] = case["expected_node_ids"]
        res["actual_findings"] = [
            {"code": f.get("code"), "severity": f.get("severity"), "nodeIds": f.get("nodeIds")}
            for f in target_findings
        ]
        res["report_status"] = report.get("status")
    return res


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--binary",
        default="/scratch/jameslee/paper-data/figsmith/bin/figsmith-postfix",
    )
    parser.add_argument(
        "--work-root",
        default="/scratch/jameslee/paper-data/figsmith/controlled_3000",
    )
    parser.add_argument(
        "--out",
        default="/scratch/jameslee/projects/FigSmith/paper/data/controlled_3000.json",
    )
    parser.add_argument("--workers", type=int, default=min(32, os.cpu_count() or 16))
    args = parser.parse_args()

    work_root = Path(args.work_root).resolve()
    if work_root.exists():
        shutil.rmtree(work_root)
    work_root.mkdir(parents=True, exist_ok=True)

    t_gen0 = time.perf_counter()
    cases = build_all_cases(work_root)
    t_gen = time.perf_counter() - t_gen0
    assert len(cases) == 3000, f"Expected 3000 cases, got {len(cases)}"
    print(f"Generated {len(cases)} controlled .figsmith cases in {t_gen:.2f}s under {work_root}", flush=True)

    t_run0 = time.perf_counter()
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(evaluate_one, args.binary, c) for c in cases]
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())
    t_run = time.perf_counter() - t_run0
    print(f"Executed 3,000 audits across {args.workers} workers in {t_run:.2f}s", flush=True)

    # Aggregate per-rule stats
    by_rule: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in results:
        by_rule[r["rule"]].append(r)

    per_rule_summary: dict[str, Any] = {}
    tot_tp = tot_fp = tot_tn = tot_fn = 0
    tot_b_ok = tot_b_n = 0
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
            "precision": round(prec, 4),
            "precision_ci95": wilson_ci(tp, tp + fp),
            "recall": round(rec, 4),
            "recall_ci95": wilson_ci(tp, tp + fn),
            "f1": round(f1, 4),
            "accuracy": round(acc, 4),
            "accuracy_ci95": wilson_ci(tp + tn, len(rows)),
            "boundary_n": len(b_rows),
            "boundary_correct": b_ok,
            "boundary_accuracy": round(b_ok / len(b_rows), 4) if b_rows else None,
            "latency_p50_ms": round(lats[len(lats) // 2], 2) if lats else 0.0,
            "exec_errors": sum(1 for x in rows if "exec_error" in x),
        }

    all_latencies.sort()
    ov_prec = tot_tp / (tot_tp + tot_fp) if (tot_tp + tot_fp) else 0.0
    ov_rec = tot_tp / (tot_tp + tot_fn) if (tot_tp + tot_fn) else 0.0
    ov_f1 = 2 * ov_prec * ov_rec / (ov_prec + ov_rec) if (ov_prec + ov_rec) else 0.0

    payload = {
        "schema_version": "figsmith.controlled_defect_benchmark/1",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED,
        "binary": str(Path(args.binary).resolve()),
        "work_root": str(work_root),
        "total_cases": len(results),
        "wall_time_sec": round(t_run, 2),
        "overall": {
            "TP": tot_tp,
            "FP": tot_fp,
            "TN": tot_tn,
            "FN": tot_fn,
            "precision": round(ov_prec, 4),
            "precision_ci95": wilson_ci(tot_tp, tot_tp + tot_fp),
            "recall": round(ov_rec, 4),
            "recall_ci95": wilson_ci(tot_tp, tot_tp + tot_fn),
            "f1": round(ov_f1, 4),
            "accuracy": round((tot_tp + tot_tn) / len(results), 4),
            "accuracy_ci95": wilson_ci(tot_tp + tot_tn, len(results)),
            "boundary_n": tot_b_n,
            "boundary_correct": tot_b_ok,
            "boundary_accuracy": round(tot_b_ok / tot_b_n, 4) if tot_b_n else None,
            "latency_ms": {
                "p50": round(all_latencies[int(0.50 * len(all_latencies))], 2),
                "p95": round(all_latencies[int(0.95 * len(all_latencies))], 2),
                "p99": round(all_latencies[int(0.99 * len(all_latencies))], 2),
            },
        },
        "per_rule": per_rule_summary,
        "failures_sample": failures_sample,
    }

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {out_path}", flush=True)
    print(json.dumps(payload["overall"], indent=2), flush=True)
    for r, s in per_rule_summary.items():
        flag = "  <-- CHECK" if s["f1"] < 0.95 or s["exec_errors"] > 0 else ""
        print(
            f"{r}: TP={s['TP']:3d} FP={s['FP']:3d} TN={s['TN']:3d} FN={s['FN']:3d} "
            f"P={s['precision']:.4f} R={s['recall']:.4f} F1={s['f1']:.4f} "
            f"Bnd={s['boundary_correct']}/{s['boundary_n']} Err={s['exec_errors']}{flag}"
        )
    if failures_sample:
        print("\nSample failures:", json.dumps(failures_sample[:10], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
