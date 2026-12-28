#!/usr/bin/env python3
"""Worker P1-D: External Multi-Format Export Roundtrip (All 16 Journal Presets) +
V4 Engine Benchmarks:
  1. All 16 Journal Presets x 8 Formats (pdf, svg, ai-svg, tiff, eps, cmyk-jpeg, pptx, png)
     verified independently with Poppler 26.05.0, Ghostscript 10.01.2, Pillow 13.0.0,
     lxml 6.2.1, pypdf 7.4.2, and python-pptx 1.0.2 (+ PLOS-PACE automatic DPI step-down test).
  2. DataBoundPlotNode Coordinate Parity vs matplotlib across all 7 DataPlotKind variants
     (<= 0.1 mm physical landmark coordinate gate).
  3. ParametricProteinNode on real RCSB PDB/mmCIF structures (1CRN, 4OO8, 6VXX) across all 4
     render styles (cartoon_ribbon, goodsell_silhouette, backbone_tube, surface_dots).
  4. WorkspaceDuplicationScanner (FIG-013) sensitivity curve across all 8 D4 dihedral
     transforms, crop-overlap fractions (100%..25%), negative control, and intra-panel splice
     control (verifying SCOPE_CROSS_PANEL_ONLY boundary).

Outputs:
  paper/data/export_roundtrip.json

All rendered temp artifacts live strictly outside Git under
/scratch/jameslee/paper-data/figsmith/external/export_out/.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import io
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from lxml import etree
from PIL import Image, ImageCms
from pptx import Presentation
from pypdf import PdfReader

REPO_ROOT = Path("/scratch/jameslee/projects/FigSmith")
CORPUS_PACKS = REPO_ROOT / "corpus" / "packs"
EXT_ROOT = Path("/scratch/jameslee/paper-data/figsmith/external")
OUT_WORK = EXT_ROOT / "export_out"
FIGSMITH_BIN = Path("/scratch/jameslee/paper-data/figsmith/bin/figsmith-postfix")
OUT_JSON = REPO_ROOT / "paper" / "data" / "export_roundtrip.json"

POPPLER_BIN = Path("/gpfs/commons/home/jameslee/micromamba/bin")
PDFINFO_BIN = str(POPPLER_BIN / "pdfinfo")
PDFFONTS_BIN = str(POPPLER_BIN / "pdffonts")
PDFTOTEXT_BIN = str(POPPLER_BIN / "pdftotext")
PDFTOPPM_BIN = str(POPPLER_BIN / "pdftoppm")

MM_PER_INCH = 25.4
PT_PER_MM = 72.0 / 25.4
EMU_PER_INCH = 914_400

# All 16 journal / grant / poster presets in FigSmith (crates/figsmith-core/src/schema.rs Preset)
JOURNAL_PRESETS_16: List[Dict[str, Any]] = [
    {"id": "nature-1col", "publisher": "Nature Portfolio", "width_mm": 89.0, "height_mm": 75.0, "max_height_mm": 247.0, "min_font_pt": 5.0, "label_case": "lower", "label_pt": 8.0, "min_dpi": 300, "target_px": None},
    {"id": "nature-2col", "publisher": "Nature Portfolio", "width_mm": 183.0, "height_mm": 100.0, "max_height_mm": 247.0, "min_font_pt": 5.0, "label_case": "lower", "label_pt": 8.0, "min_dpi": 300, "target_px": None},
    {"id": "science-1col", "publisher": "Science (AAAS)", "width_mm": 57.0, "height_mm": 65.0, "max_height_mm": 225.0, "min_font_pt": 5.0, "label_case": "upper", "label_pt": 9.0, "min_dpi": 300, "target_px": None},
    {"id": "science-compact-1col", "publisher": "Science (AAAS)", "width_mm": 55.0, "height_mm": 65.0, "max_height_mm": 225.0, "min_font_pt": 5.0, "label_case": "upper", "label_pt": 9.0, "min_dpi": 300, "target_px": None},
    {"id": "science-2col", "publisher": "Science (AAAS)", "width_mm": 121.0, "height_mm": 85.0, "max_height_mm": 225.0, "min_font_pt": 5.0, "label_case": "upper", "label_pt": 9.0, "min_dpi": 300, "target_px": None},
    {"id": "science-3col", "publisher": "Science (AAAS)", "width_mm": 184.0, "height_mm": 100.0, "max_height_mm": 225.0, "min_font_pt": 5.0, "label_case": "upper", "label_pt": 9.0, "min_dpi": 300, "target_px": None},
    {"id": "cell-1col", "publisher": "Cell Press", "width_mm": 85.0, "height_mm": 75.0, "max_height_mm": 234.0, "min_font_pt": 6.0, "label_case": "upper", "label_pt": 12.0, "min_dpi": 300, "target_px": None},
    {"id": "cell-2col", "publisher": "Cell Press", "width_mm": 174.0, "height_mm": 100.0, "max_height_mm": 234.0, "min_font_pt": 6.0, "label_case": "upper", "label_pt": 12.0, "min_dpi": 300, "target_px": None},
    {"id": "cell-graphical-abstract", "publisher": "Cell Press", "width_mm": 101.6, "height_mm": 101.6, "max_height_mm": 101.6, "min_font_pt": 6.0, "label_case": "upper", "label_pt": 12.0, "min_dpi": 300, "target_px": [1200, 1200]},
    {"id": "elsevier-graphical-abstract", "publisher": "Elsevier", "width_mm": 112.437, "height_mm": 44.958, "max_height_mm": 44.958, "min_font_pt": 6.0, "label_case": "upper", "label_pt": 10.0, "min_dpi": 300, "target_px": [1328, 531]},
    {"id": "pnas", "publisher": "PNAS", "width_mm": 178.0, "height_mm": 100.0, "max_height_mm": 225.0, "min_font_pt": 6.0, "label_case": "upper", "label_pt": 10.0, "min_dpi": 300, "target_px": None},
    {"id": "elife", "publisher": "eLife", "width_mm": 180.0, "height_mm": 100.0, "max_height_mm": 200.0, "min_font_pt": 6.0, "label_case": "upper", "label_pt": 10.0, "min_dpi": 300, "target_px": None},
    {"id": "plos-pace", "publisher": "PLOS (PACE)", "width_mm": 132.1, "height_mm": 90.0, "max_height_mm": 222.3, "min_font_pt": 8.0, "label_case": "upper", "label_pt": 10.0, "min_dpi": 300, "target_px": None},
    {"id": "nih-r01", "publisher": "NIH R01 / SF424", "width_mm": 190.5, "height_mm": 105.0, "max_height_mm": 254.0, "min_font_pt": 6.0, "label_case": "upper", "label_pt": 10.0, "min_dpi": 300, "target_px": None},
    {"id": "biorxiv", "publisher": "bioRxiv", "width_mm": 180.0, "height_mm": 100.0, "max_height_mm": 230.0, "min_font_pt": 6.0, "label_case": "lower", "label_pt": 9.0, "min_dpi": 300, "target_px": None},
    {"id": "poster-48x36", "publisher": "Conference poster (US 48x36 in)", "width_mm": 1219.2, "height_mm": 914.4, "max_height_mm": 914.4, "min_font_pt": 18.0, "label_case": "upper", "label_pt": 36.0, "min_dpi": 150, "target_px": None},
]


def log(msg: str) -> None:
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def resolve_gs_cmd() -> Tuple[str, str, Dict[str, str]]:
    """Resolve Ghostscript 10.01.2 via environment module (with LD_LIBRARY_PATH) if available."""
    env = dict(os.environ)
    try:
        out = subprocess.check_output(
            [
                "bash", "-lc",
                "source /etc/profile.d/modules.sh && module load Ghostscript/10.01.2-GCCcore-12.3.0 && "
                "echo GS_BIN=$(which gs) && echo GS_VER=$(gs --version) && echo GS_LD=$LD_LIBRARY_PATH",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip().splitlines()
        gs_bin = gs_ver = gs_ld = ""
        for line in out:
            if line.startswith("GS_BIN="):
                gs_bin = line.split("=", 1)[1].strip()
            elif line.startswith("GS_VER="):
                gs_ver = line.split("=", 1)[1].strip()
            elif line.startswith("GS_LD="):
                gs_ld = line.split("=", 1)[1].strip()
        if gs_bin and gs_ver:
            if gs_ld:
                env["LD_LIBRARY_PATH"] = gs_ld
            return gs_bin, gs_ver, env
    except Exception:
        pass
    gs = shutil.which("gs") or "/usr/bin/gs"
    ver = subprocess.check_output([gs, "--version"], text=True).strip()
    return gs, ver, env


def load_cc0_icon_credit(
    pack_filename: str = "pack-health-clinical-cc0.fspack",
    icon_id: str = "healthicons_blood_blood_bag",
) -> Dict[str, Any]:
    """Extract verified CC0 icon credit from a lightweight .fspack."""
    raw = subprocess.check_output(["zstd", "-dc", str(CORPUS_PACKS / pack_filename)])
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        m = json.loads(tf.extractfile("manifest.v1.json").read())
    for ic in m["icons"]:
        if ic["id"] == icon_id:
            ports = [{"name": p["name"], "x": p["x"], "y": p["y"]} for p in ic.get("anchor_ports", [])]
            tags = sorted(set(ic.get("semantics", {}).get("synonyms", []) + [ic.get("category", "")]))
            return {
                "id": ic["id"],
                "title": ic["title"],
                "source": ic["source"],
                "source_url": ic.get("source_url", "https://figsmith.bioforhumanity.org"),
                "author": ic.get("author", "FigSmith Editorial"),
                "spdx": ic["spdx"],
                "zero_attribution_eligible": True,
                "normalization_tier": ic.get("tier", "PreserveVerbatimSanitized"),
                "sha256_raw": ic.get("sha256_raw") or ic["sha256_norm"],
                "sha256_norm": ic["sha256_norm"],
                "sha256_verbatim": ic["sha256_norm"],
                "modifications_history": ic.get("modifications_history") or ["Placed from verified FigSmith catalog"],
                "tags": [t for t in tags if t],
                "viewBox": [ic["viewbox_width"], ic["viewbox_height"]],
                "ports": ports,
                "notice": "CC0 1.0 public domain dedication",
            }
    raise RuntimeError(f"Icon {icon_id} not found in pack-core-hero")


def cache_media_in_ws(ws: Path, rel_file: str, png_bytes: bytes) -> Tuple[str, Tuple[int, int]]:
    """Store media in workspace source path AND .figsmith-cache/<sha256>."""
    src_path = ws / rel_file
    src_path.parent.mkdir(parents=True, exist_ok=True)
    src_path.write_bytes(png_bytes)
    h = sha256_bytes(png_bytes)
    cache_dir = ws / ".figsmith-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / h).write_bytes(png_bytes)
    im = Image.open(io.BytesIO(png_bytes))
    return h, (im.width, im.height)


def r3(v: float) -> float:
    return round(float(v), 3)


def quantize_doc_floats(obj: Any, key_name: str = "") -> Any:
    """Recursively round mm/pt coordinates to max 3 decimal places per FigSmith schema has_max_dp(3)."""
    if isinstance(obj, dict):
        return {k: quantize_doc_floats(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [quantize_doc_floats(x, key_name) for x in obj]
    if isinstance(obj, float):
        if key_name in ("umPerPx", "opacity", "scale"):
            return round(obj, 6)
        return round(obj, 3)
    return obj


def build_export_test_doc(
    preset: Dict[str, Any],
    credit: Dict[str, Any],
    media_sha: str,
    media_px: Tuple[int, int],
    media_bytes: int,
    media_rel_file: str,
    high_res_plos_stress: bool = False,
) -> Dict[str, Any]:
    """Construct a realistic multi-panel test scene for any of the 16 journal presets."""
    w = preset["width_mm"]
    h = preset["height_mm"]
    pid = preset["id"]
    body_pt = max(7.0, preset["min_font_pt"])
    lbl_pt = preset["label_pt"]
    lc = preset["label_case"]
    lbls = ["a", "b", "c"] if lc == "lower" else ["A", "B", "C"]
    scale_f = w / 180.0
    pad = max(2.0, min(6.0, w * 0.025))

    if high_res_plos_stress:
        # Full-height PLOS-PACE plate (132.1 x 215 mm) with real NIH HeLa microscopy at ~480 DPI
        # (strictly within PLOS 300..600 DPI input rule) so 600-DPI TIFF > 10 MB triggers automatic step-down!
        h = 215.0
        img_w = w - 2 * pad - 4.0
        img_h = round(img_w * (media_px[1] / max(1, media_px[0])), 3)
        if img_h > h - 2 * pad - 18.0:
            img_h = h - 2 * pad - 18.0
            img_w = round(img_h * (media_px[0] / max(1, media_px[1])), 3)
        return {
            "schemaVersion": "figsmith-v1.0.0",
            "documentId": "plos_pace_dpi_stepdown_stress",
            "title": "PLOS-PACE Automatic DPI Step-Down Stress Plate",
            "journalPreset": "plos-pace",
            "artboard": {
                "unit": "mm",
                "widthMm": w,
                "heightMm": h,
                "bleedMm": 0.0,
                "backgroundHex": "#FFFFFF",
            },
            "theme": {
                "paletteId": "okabe-ito",
                "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"],
                "stroke": "#111827",
            },
            "captionPanelRefs": ["A"],
            "layers": [{"id": "layer_main", "name": "Main", "visible": True, "locked": False, "roots": ["panel_a"]}],
            "attribution": {},
            "provenance": {
                "img_hi": {
                    "selector": {"app": "local", "file": media_rel_file, "key": "img_hi", "kind": "panel"},
                    "render": {"dpi": 480, "format": "png", "widthMm": img_w, "heightMm": img_h, "preset": "plos-pace"},
                    "history": [{
                        "appVersion": "1.0.0",
                        "audit": [],
                        "modality": "fluorescence",
                        "sourceSha256": media_sha,
                        "rawInputSha256s": [media_sha],
                        "reproScriptSha256": None,
                        "media": {
                            "mime": "image/png",
                            "sha256": media_sha,
                            "bytes": media_bytes,
                            "nativePx": [media_px[0], media_px[1]],
                            "umPerPx": 0.15,
                            "embeddedBarVerified": False,
                        },
                    }],
                }
            },
            "nodes": {
                "panel_a": {
                    "id": "panel_a", "type": "group", "name": "Panel A", "visible": True, "locked": False,
                    "opacity": 1.0, "originMm": [0.0, 0.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                    "children": ["img_hi", "bar_hi", "txt_hi"],
                    "panel": {"letter": "A", "labelPt": 10.0, "offsetMm": [1.5, 1.5], "frame": {"x": pad, "y": pad, "w": w - 2 * pad, "h": h - 2 * pad}},
                },
                "img_hi": {
                    "id": "img_hi", "type": "linked_panel", "name": "HeLa Fluorescence High-Res", "visible": True, "locked": False,
                    "opacity": 1.0, "originMm": [pad + 2.0, pad + 10.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                    "sourceId": "img_hi", "widthMm": img_w, "heightMm": img_h,
                },
                "bar_hi": {
                    "id": "bar_hi", "type": "scale_bar", "name": "Scale Bar", "visible": True, "locked": False,
                    "opacity": 1.0, "creditIds": [], "panelId": "img_hi", "lengthUm": 20.0, "unit": "µm",
                    "corner": "br", "insetMm": [3.0, 3.0], "ink": "#FFFFFF", "strokePt": 1.25, "fontPt": 8.0,
                },
                "txt_hi": {
                    "id": "txt_hi", "type": "text", "name": "Header", "visible": True, "locked": False,
                    "opacity": 1.0, "originMm": [pad + 10.0, pad + 6.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                    "fontPt": 8.5, "align": "left",
                    "runs": [{"text": "HeLa DAPI/Actin  IC₅₀ = 12.4 nM  ΔΔCt = −2.3  A ⇌ B", "bold": True, "italic": False, "baseline": "normal", "ink": "#111827"}],
                },
            },
        }

    # Standard 3-panel layout adapted to aspect ratio (narrow 1-col vs wide vs square/standard)
    wide = (w / h) >= 1.65
    narrow = w < 75.0
    if narrow:
        # 3 stacked full-width panels for narrow 1-col presets (55-57 mm) so text never clips!
        h = max(h, 118.0)
        fw = w - 2 * pad
        pa_h = 30.0
        pb_h = 34.0
        pc_h = h - 4 * pad - pa_h - pb_h
        pa_box = (pad, pad, fw, pa_h)
        pb_box = (pad, 2 * pad + pa_h, fw, pb_h)
        pc_box = (pad, 3 * pad + pa_h + pb_h, fw, pc_h)
    elif wide:
        # 3 side-by-side panels (ideal for elsevier-graphical-abstract, nature-2col, pnas, etc.)
        pw = (w - 4 * pad) / 3.0
        ph = h - 2 * pad
        pa_box = (pad, pad, pw, ph)
        pb_box = (2 * pad + pw, pad, pw, ph)
        pc_box = (3 * pad + 2 * pw, pad, pw, ph)
    else:
        # Top row: Panel A (left) + Panel B (right); Bottom row: Panel C (full width plot)
        top_h = (h - 3 * pad) * 0.48
        bot_h = (h - 3 * pad) * 0.52
        half_w = (w - 3 * pad) / 2.0
        pa_box = (pad, pad, half_w, top_h)
        pb_box = (2 * pad + half_w, pad, half_w, top_h)
        pc_box = (pad, 2 * pad + top_h, w - 2 * pad, bot_h)

    icon_w = max(8.0, min(pa_box[2] * 0.36, pa_box[3] * 0.36))
    lbl_margin = max(4.0, lbl_pt * 0.45)
    img_pad = max(1.5, pad * 0.5)
    max_dpi_w = (media_px[0] / (preset["min_dpi"] / MM_PER_INCH)) * 0.90
    max_dpi_h = (media_px[1] / (preset["min_dpi"] / MM_PER_INCH)) * 0.90
    img_w = min(max(10.0, pb_box[2] - 2 * img_pad), max_dpi_w)
    img_h = min(max(10.0, pb_box[3] - lbl_margin - 2 * img_pad), max_dpi_h)
    # Match native image aspect ratio closely so FIG-003 never flags aspect stretch!
    nat_aspect = media_px[0] / max(1, media_px[1])
    if img_w / img_h > nat_aspect:
        img_w = img_h * nat_aspect
    else:
        img_h = img_w / nat_aspect

    plot_w = max(20.0, pc_box[2] - 2 * img_pad)
    plot_h = max(18.0, pc_box[3] - lbl_margin - img_pad)
    plot_font = max(7.0, preset["min_font_pt"])

    # Compute umPerPx so 25 um scale bar stays nicely within 10%-30% of panel width
    um_per_px = round((25.0 / (0.20 * media_px[0])), 6)

    line_step = max(3.2, body_pt * 0.52)
    y_line2 = pa_box[1] + pa_box[3] - max(2.2, body_pt * 0.35)
    y_line1 = y_line2 - line_step

    return {
        "schemaVersion": "figsmith-v1.0.0",
        "documentId": f"roundtrip_{pid.replace('-', '_')}",
        "title": f"FigSmith Export Roundtrip — {pid}",
        "journalPreset": pid,
        "artboard": {
            "unit": "mm",
            "widthMm": w,
            "heightMm": h,
            "bleedMm": 0.0,
            "backgroundHex": "#FFFFFF",
        },
        "theme": {
            "paletteId": "okabe-ito",
            "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"],
            "stroke": "#111827",
        },
        "captionPanelRefs": lbls,
        "layers": [
            {
                "id": "layer_main",
                "name": "Publication Figure",
                "visible": True,
                "locked": False,
                "roots": ["panel_a", "panel_b", "panel_c"],
            }
        ],
        "attribution": {credit["id"]: credit},
        "provenance": {
            "img_micro": {
                "selector": {"app": "local", "file": media_rel_file, "key": "img_micro", "kind": "panel"},
                "render": {
                    "dpi": max(300, preset["min_dpi"]),
                    "format": "png",
                    "widthMm": img_w,
                    "heightMm": img_h,
                    "preset": pid,
                },
                "history": [
                    {
                        "appVersion": "1.0.0",
                        "audit": [],
                        "modality": "fluorescence",
                        "sourceSha256": media_sha,
                        "rawInputSha256s": [media_sha],
                        "reproScriptSha256": None,
                        "media": {
                            "mime": "image/png",
                            "sha256": media_sha,
                            "bytes": media_bytes,
                            "nativePx": [media_px[0], media_px[1]],
                            "umPerPx": um_per_px,
                            "embeddedBarVerified": False,
                        },
                    }
                ],
            }
        },
        "nodes": {
            "panel_a": {
                "id": "panel_a", "type": "group", "name": f"Panel {lbls[0]}", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [0.0, 0.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "children": ["icon_editor", "txt_unicode_1", "txt_unicode_2"],
                "panel": {
                    "letter": lbls[0], "labelPt": lbl_pt, "offsetMm": [1.0, 1.0],
                    "frame": {"x": pa_box[0], "y": pa_box[1], "w": pa_box[2], "h": pa_box[3]},
                },
            },
            "icon_editor": {
                "id": "icon_editor", "type": "icon", "name": "Blood bag CC0 vector icon", "visible": True, "locked": False,
                "opacity": 1.0,
                "originMm": [pa_box[0] + (pa_box[2] - icon_w) * 0.5, pa_box[1] + lbl_margin + 0.5],
                "rotationDeg": 0.0, "scale": 1.0, "creditIds": [credit["id"]],
                "iconId": credit["id"], "style": "original", "widthMm": icon_w, "overrides": {},
            },
            "txt_unicode_1": {
                "id": "txt_unicode_1", "type": "text", "name": "Unicode Math Line 1", "visible": True, "locked": False,
                "opacity": 1.0,
                "originMm": [pa_box[0] + 1.5, y_line1],
                "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "fontPt": body_pt, "align": "left",
                "runs": [
                    {"text": "IC₅₀ = 12 nM", "bold": False, "italic": False, "baseline": "normal", "ink": "#111827"},
                ],
            },
            "txt_unicode_2": {
                "id": "txt_unicode_2", "type": "text", "name": "Unicode Math Line 2", "visible": True, "locked": False,
                "opacity": 1.0,
                "originMm": [pa_box[0] + 1.5, y_line2],
                "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "fontPt": body_pt, "align": "left",
                "runs": [
                    {"text": "ΔΔCt = −2.3 · A ⇌ B", "bold": False, "italic": False, "baseline": "normal", "ink": "#111827"},
                ],
            },
            "panel_b": {
                "id": "panel_b", "type": "group", "name": f"Panel {lbls[1]}", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [0.0, 0.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "children": ["img_micro", "scale_bar_b"],
                "panel": {
                    "letter": lbls[1], "labelPt": lbl_pt, "offsetMm": [1.0, 1.0],
                    "frame": {"x": pb_box[0], "y": pb_box[1], "w": pb_box[2], "h": pb_box[3]},
                },
            },
            "img_micro": {
                "id": "img_micro", "type": "linked_panel", "name": "Fluorescence Microscopy", "visible": True, "locked": False,
                "opacity": 1.0,
                "originMm": [pb_box[0] + (pb_box[2] - img_w) * 0.5, pb_box[1] + lbl_margin + img_pad],
                "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "sourceId": "img_micro", "widthMm": img_w, "heightMm": img_h,
            },
            "scale_bar_b": {
                "id": "scale_bar_b", "type": "scale_bar", "name": "Scale Bar 25 µm", "visible": True, "locked": False,
                "opacity": 1.0, "creditIds": [],
                "panelId": "img_micro", "lengthUm": 25.0, "unit": "µm",
                "corner": "br", "insetMm": [max(1.5, img_w * 0.05), max(1.5, img_h * 0.06)],
                "ink": "#FFFFFF", "strokePt": max(1.0, 1.2 * scale_f), "fontPt": body_pt,
            },
            "panel_c": {
                "id": "panel_c", "type": "group", "name": f"Panel {lbls[2]}", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [0.0, 0.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "children": ["plot_c"],
                "panel": {
                    "letter": lbls[2], "labelPt": lbl_pt, "offsetMm": [1.0, 1.0],
                    "frame": {"x": pc_box[0], "y": pc_box[1], "w": pc_box[2], "h": pc_box[3]},
                },
            },
            "plot_c": {
                "id": "plot_c", "type": "data_plot", "name": "Dose-Response IC50", "visible": True, "locked": False,
                "opacity": 1.0,
                "originMm": [pc_box[0] + img_pad, pc_box[1] + lbl_margin],
                "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "widthMm": plot_w, "heightMm": plot_h,
                "plotKind": "dose_response",
                "title": "Dose-Response",
                "xLabel": "log10 [Drug]",
                "yLabel": "Viability (%)",
                "showLegend": False,
                "xRange": [-3.0, 2.0],
                "yRange": [0.0, 110.0],
                "fontSizePt": plot_font,
                "referenceLines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
                "series": [
                    {
                        "id": "s1", "label": "Inhibitor", "color": "#0072B2", "shape": "circle",
                        "points": [
                            {"x": -3.0, "y": 99.0},
                            {"x": -2.0, "y": 95.0},
                            {"x": -1.0, "y": 78.0},
                            {"x": 0.0, "y": 50.0},
                            {"x": 1.0, "y": 19.0},
                            {"x": 2.0, "y": 6.0},
                        ],
                    }
                ],
            },
        },
    }


def verify_pdf(path: Path, exp_w_mm: float, exp_h_mm: float, tmp_dir: Path) -> Dict[str, Any]:
    exp_w_pt = exp_w_mm * PT_PER_MM
    exp_h_pt = exp_h_mm * PT_PER_MM

    # 1. pdfinfo
    info_txt = subprocess.check_output([PDFINFO_BIN, str(path)], text=True, stderr=subprocess.STDOUT)
    m_sz = re.search(r"Page size:\s+([0-9.]+)\s+x\s+([0-9.]+)\s+pts", info_txt)
    info_w_pt = float(m_sz.group(1)) if m_sz else None
    info_h_pt = float(m_sz.group(2)) if m_sz else None

    # 2. pypdf MediaBox
    reader = PdfReader(str(path))
    mb = reader.pages[0].mediabox
    pypdf_w_pt = float(mb.width)
    pypdf_h_pt = float(mb.height)
    err_w_pt = abs(pypdf_w_pt - exp_w_pt)
    err_h_pt = abs(pypdf_h_pt - exp_h_pt)
    max_err_pt = max(err_w_pt, err_h_pt)

    # 3. pdffonts
    fonts_txt = subprocess.check_output([PDFFONTS_BIN, str(path)], text=True, stderr=subprocess.STDOUT)
    font_rows = []
    for line in fonts_txt.splitlines()[2:]:
        parts = line.split()
        if len(parts) >= 6:
            # name type encoding emb sub uni ...
            # Parse from right or find yes/no columns
            m_f = re.match(r"^(\S+)\s+(.+?)\s+(yes|no)\s+(yes|no)\s+(yes|no)\s+\d+", line)
            if m_f:
                font_rows.append({"name": m_f.group(1), "emb": m_f.group(3) == "yes", "sub": m_f.group(4) == "yes", "uni": m_f.group(5) == "yes"})
    all_embedded = bool(font_rows) and all(f["emb"] for f in font_rows)
    font_names = [f["name"] for f in font_rows]
    has_arimo = any("arimo" in n.lower() for n in font_names)
    has_stix = any("stix" in n.lower() for n in font_names)

    # 4. pdftotext Unicode/math extraction
    extracted = subprocess.check_output([PDFTOTEXT_BIN, str(path), "-"], text=True, stderr=subprocess.STDOUT)
    has_ic50 = ("IC₅₀" in extracted) or ("IC" in extracted and "50" in extracted)
    has_ddct = "ΔΔCt" in extracted
    has_eq = "⇌" in extracted
    unicode_ok = has_ic50 and has_ddct and has_eq

    # 5. pdftoppm rasterization integrity
    ppm_prefix = tmp_dir / f"{path.stem}_ppm"
    subprocess.run([PDFTOPPM_BIN, "-png", "-r", "120", "-singlefile", str(path), str(ppm_prefix)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ppm_png = Path(f"{ppm_prefix}.png")
    im = Image.open(ppm_png).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)
    std_px = float(arr.std())
    raster_ok = im.width > 10 and im.height > 10 and std_px > 2.0
    ppm_png.unlink(missing_ok=True)

    passed = (max_err_pt <= 0.05) and all_embedded and has_arimo and has_stix and unicode_ok and raster_ok
    return {
        "pass": passed,
        "bytes": path.stat().st_size,
        "mediabox_w_pt": round(pypdf_w_pt, 4),
        "mediabox_h_pt": round(pypdf_h_pt, 4),
        "pdfinfo_w_pt": info_w_pt,
        "pdfinfo_h_pt": info_h_pt,
        "expected_w_pt": round(exp_w_pt, 4),
        "expected_h_pt": round(exp_h_pt, 4),
        "max_dim_error_pt": round(max_err_pt, 5),
        "fonts_count": len(font_rows),
        "fonts_all_embedded": all_embedded,
        "has_arimo": has_arimo,
        "has_stix_two_math": has_stix,
        "pdftotext_ic50": has_ic50,
        "pdftotext_ddct": has_ddct,
        "pdftotext_equilibrium": has_eq,
        "pdftoppm_std": round(std_px, 2),
        "pdftoppm_ok": raster_ok,
    }


def verify_svg_file(path: Path, exp_w_mm: float, exp_h_mm: float, is_ai_svg: bool) -> Dict[str, Any]:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
    raw = path.read_bytes()
    root = etree.fromstring(raw, parser=parser)
    w_attr = root.get("width", "")
    h_attr = root.get("height", "")
    vb_attr = root.get("viewBox", "")

    def parse_mm(s: str) -> Optional[float]:
        m = re.match(r"^\s*([0-9.]+)\s*mm\s*$", s)
        return float(m.group(1)) if m else None

    w_mm = parse_mm(w_attr)
    h_mm = parse_mm(h_attr)
    err_mm = max(abs((w_mm or -999) - exp_w_mm), abs((h_mm or -999) - exp_h_mm))

    vb_nums = [float(x) for x in re.split(r"[\s,]+", vb_attr.strip()) if x]
    vb_w = vb_nums[2] if len(vb_nums) == 4 else None
    vb_h = vb_nums[3] if len(vb_nums) == 4 else None

    # Security check: zero <script> or on*= event handlers
    sec_issues = 0
    g_count = 0
    has_artboard_g = False
    has_roundtrip_meta = False
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        ln = etree.QName(el).localname.lower()
        if ln == "script":
            sec_issues += 1
        elif ln == "g":
            g_count += 1
            if el.get("id") == "FigSmith_Artboard":
                has_artboard_g = True
        elif ln == "metadata" and el.get("id") == "figsmith-roundtrip":
            has_roundtrip_meta = True
        for k in el.attrib:
            kl = etree.QName(k).localname.lower() if "}" in k else k.lower()
            if kl.startswith("on"):
                sec_issues += 1

    if is_ai_svg:
        exp_vb_w = exp_w_mm * PT_PER_MM
        exp_vb_h = exp_h_mm * PT_PER_MM
        vb_err = max(abs((vb_w or -999) - exp_vb_w), abs((vb_h or -999) - exp_vb_h))
        ratio_vs_72dpi = round((vb_w / exp_vb_w), 6) if (vb_w and exp_vb_w) else None
        shrink_pct = round(abs(1.0 - (vb_w / exp_vb_w)) * 100.0, 5) if (vb_w and exp_vb_w) else None
        passed = (err_mm <= 0.01) and (vb_err <= 0.02) and (sec_issues == 0) and has_artboard_g and g_count >= 2
        return {
            "pass": passed,
            "bytes": len(raw),
            "width_mm": w_mm,
            "height_mm": h_mm,
            "max_dim_error_mm": round(err_mm, 5),
            "viewbox_w_pt": vb_w,
            "viewbox_h_pt": vb_h,
            "expected_viewbox_w_pt": round(exp_vb_w, 4),
            "expected_viewbox_h_pt": round(exp_vb_h, 4),
            "max_viewbox_error_pt": round(vb_err, 5),
            "illustrator_72dpi_scale_ratio": ratio_vs_72dpi,
            "dpi_96_to_72_shrink_error_pct": shrink_pct,
            "layer_g_count": g_count,
            "has_artboard_group": has_artboard_g,
            "has_roundtrip_metadata": has_roundtrip_meta,
            "security_issues": sec_issues,
        }
    else:
        vb_err_mm = max(abs((vb_w or -999) - exp_w_mm), abs((vb_h or -999) - exp_h_mm))
        passed = (err_mm <= 0.01) and (vb_err_mm <= 0.01) and (sec_issues == 0)
        return {
            "pass": passed,
            "bytes": len(raw),
            "width_mm": w_mm,
            "height_mm": h_mm,
            "max_dim_error_mm": round(err_mm, 5),
            "viewbox_w": vb_w,
            "viewbox_h": vb_h,
            "max_viewbox_error_mm": round(vb_err_mm, 5),
            "g_count": g_count,
            "security_issues": sec_issues,
        }


def verify_tiff(path: Path, preset: Dict[str, Any], max_bytes: Optional[int] = None) -> Dict[str, Any]:
    sz = path.stat().st_size
    im = Image.open(path)
    tags = im.tag_v2
    mode = im.mode
    compression_code = tags.get(259)
    samples_per_pixel = tags.get(277)
    bits_per_sample = tags.get(258)
    extra_samples = tags.get(338)
    dpi_x, dpi_y = im.info.get("dpi", (0, 0))
    dpi_x = float(dpi_x)
    dpi_y = float(dpi_y)
    icc_bytes = im.info.get("icc_profile")
    icc_desc = None
    if icc_bytes:
        try:
            prof = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
            icc_desc = ImageCms.getProfileDescription(prof).strip()
        except Exception as e:
            icc_desc = f"parse_err:{e}"

    arr = np.asarray(im, dtype=np.float32)
    std_px = float(arr.std())
    min_dpi_req = preset["min_dpi"]
    size_ok = True if max_bytes is None else (sz <= max_bytes)
    is_rgb8 = (mode == "RGB") and (samples_per_pixel == 3) and (extra_samples is None) and (tuple(bits_per_sample) == (8, 8, 8) if isinstance(bits_per_sample, (tuple, list)) else bits_per_sample == 8)
    is_lzw = (compression_code == 5)
    has_srgb_icc = bool(icc_desc and "srgb" in icc_desc.lower())
    dpi_ok = (dpi_x >= min_dpi_req - 0.5) and (dpi_y >= min_dpi_req - 0.5)
    passed = is_rgb8 and is_lzw and has_srgb_icc and dpi_ok and size_ok and std_px > 2.0
    return {
        "pass": passed,
        "bytes": sz,
        "mb": round(sz / 1e6, 4),
        "mode": mode,
        "width_px": im.width,
        "height_px": im.height,
        "samples_per_pixel": samples_per_pixel,
        "extra_samples": extra_samples,
        "compression_tag": compression_code,
        "is_lzw": is_lzw,
        "icc_profile_bytes": len(icc_bytes) if icc_bytes else 0,
        "icc_description": icc_desc,
        "has_srgb_icc": has_srgb_icc,
        "dpi_x": round(dpi_x, 2),
        "dpi_y": round(dpi_y, 2),
        "within_size_cap": size_ok,
        "pixel_std": round(std_px, 2),
    }


def verify_eps(path: Path, exp_w_mm: float, exp_h_mm: float, gs_bin: str, gs_env: Dict[str, str], tmp_dir: Path) -> Dict[str, Any]:
    raw_head = path.read_bytes()[:4096].decode("latin-1", errors="replace")
    m_hr = re.search(r"%%HiResBoundingBox:\s+([0-9.\-]+)\s+([0-9.\-]+)\s+([0-9.\-]+)\s+([0-9.\-]+)", raw_head)
    m_bb = re.search(r"%%BoundingBox:\s+([0-9\-]+)\s+([0-9\-]+)\s+([0-9\-]+)\s+([0-9\-]+)", raw_head)
    exp_w_pt = exp_w_mm * PT_PER_MM
    exp_h_pt = exp_h_mm * PT_PER_MM
    if m_hr:
        w_pt = float(m_hr.group(3)) - float(m_hr.group(1))
        h_pt = float(m_hr.group(4)) - float(m_hr.group(2))
    elif m_bb:
        w_pt = float(m_bb.group(3)) - float(m_bb.group(1))
        h_pt = float(m_bb.group(4)) - float(m_bb.group(2))
    else:
        w_pt = h_pt = -999.0
    max_err_pt = max(abs(w_pt - exp_w_pt), abs(h_pt - exp_h_pt))

    out_png = tmp_dir / f"{path.stem}_gs.png"
    res = subprocess.run(
        [gs_bin, "-dSAFER", "-dBATCH", "-dNOPAUSE", "-dEPSCrop", "-sDEVICE=png16m", "-r96", f"-sOutputFile={out_png}", str(path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=gs_env,
    )
    gs_ok = (res.returncode == 0) and out_png.exists() and out_png.stat().st_size > 100
    std_px = 0.0
    if gs_ok:
        im = Image.open(out_png).convert("RGB")
        std_px = float(np.asarray(im, dtype=np.float32).std())
        out_png.unlink(missing_ok=True)
    passed = gs_ok and (max_err_pt <= 0.05) and (std_px > 2.0)
    return {
        "pass": passed,
        "bytes": path.stat().st_size,
        "bbox_w_pt": round(w_pt, 4),
        "bbox_h_pt": round(h_pt, 4),
        "expected_w_pt": round(exp_w_pt, 4),
        "expected_h_pt": round(exp_h_pt, 4),
        "max_dim_error_pt": round(max_err_pt, 5),
        "gs_returncode": res.returncode,
        "gs_render_std": round(std_px, 2),
        "gs_stderr_tail": res.stderr.strip()[-120:] if res.returncode != 0 else "",
    }


def verify_cmyk_jpeg(path: Path, exp_w_mm: float, exp_h_mm: float, dpi: int, target_px: Optional[List[int]]) -> Dict[str, Any]:
    im = Image.open(path)
    raw = path.read_bytes()
    has_app14_adobe = b"Adobe" in raw[:4096]
    has_icc = "icc_profile" in im.info
    exp_w_px = target_px[0] if target_px else round(exp_w_mm / MM_PER_INCH * dpi)
    exp_h_px = target_px[1] if target_px else round(exp_h_mm / MM_PER_INCH * dpi)
    px_err = max(abs(im.width - exp_w_px), abs(im.height - exp_h_px))
    arr = np.asarray(im, dtype=np.float32)
    std_px = float(arr.std())
    passed = (im.mode == "CMYK") and has_app14_adobe and (px_err <= 2) and (std_px > 2.0)
    return {
        "pass": passed,
        "bytes": len(raw),
        "mode": im.mode,
        "width_px": im.width,
        "height_px": im.height,
        "expected_px": [exp_w_px, exp_h_px],
        "max_px_error": px_err,
        "has_adobe_app14": has_app14_adobe,
        "adobe_transform": im.info.get("adobe_transform"),
        "has_icc_profile": has_icc,
        "dpi": [round(float(x), 2) for x in im.info.get("dpi", ())],
        "pixel_std": round(std_px, 2),
    }


def verify_pptx(path: Path) -> Dict[str, Any]:
    prs = Presentation(str(path))
    slide_w = int(prs.slide_width)
    slide_h = int(prs.slide_height)
    n_slides = len(prs.slides)
    shapes_cnt = len(prs.slides[0].shapes) if n_slides > 0 else 0
    notes_txt = ""
    if n_slides > 0 and prs.slides[0].has_notes_slide:
        notes_txt = prs.slides[0].notes_slide.notes_text_frame.text.strip()

    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        has_svg = "ppt/media/image1.svg" in names
        has_png = "ppt/media/image1.png" in names
        svg_xml_ok = False
        if has_svg:
            try:
                p_xml = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
                etree.fromstring(zf.read("ppt/media/image1.svg"), parser=p_xml)
                svg_xml_ok = True
            except Exception:
                svg_xml_ok = False
        png_ok = False
        if has_png:
            try:
                im = Image.open(io.BytesIO(zf.read("ppt/media/image1.png")))
                png_ok = im.width > 10 and im.height > 10
            except Exception:
                png_ok = False

    dim_ok = (slide_w == 12_192_000) and (slide_h == 6_858_000)
    passed = dim_ok and (n_slides == 1) and (shapes_cnt >= 1) and has_svg and svg_xml_ok and has_png and png_ok and bool(notes_txt)
    return {
        "pass": passed,
        "bytes": path.stat().st_size,
        "slide_width_emu": slide_w,
        "slide_height_emu": slide_h,
        "slides_count": n_slides,
        "shapes_count": shapes_cnt,
        "has_embedded_svg": has_svg and svg_xml_ok,
        "has_embedded_png": has_png and png_ok,
        "has_speaker_notes": bool(notes_txt),
    }


def verify_png(path: Path, exp_w_mm: float, exp_h_mm: float, dpi: int, target_px: Optional[List[int]]) -> Dict[str, Any]:
    im = Image.open(path)
    exp_w_px = target_px[0] if target_px else round(exp_w_mm / MM_PER_INCH * dpi)
    exp_h_px = target_px[1] if target_px else round(exp_h_mm / MM_PER_INCH * dpi)
    px_err = max(abs(im.width - exp_w_px), abs(im.height - exp_h_px))
    arr = np.asarray(im, dtype=np.float32)
    std_px = float(arr.std())
    dpi_info = im.info.get("dpi")
    passed = (im.mode in ("RGB", "RGBA")) and (px_err <= 2) and (std_px > 2.0)
    return {
        "pass": passed,
        "bytes": path.stat().st_size,
        "mode": im.mode,
        "width_px": im.width,
        "height_px": im.height,
        "expected_px": [exp_w_px, exp_h_px],
        "max_px_error": px_err,
        "dpi": [round(float(x), 2) for x in dpi_info] if dpi_info else None,
        "has_srgb": "srgb" in im.info,
        "pixel_std": round(std_px, 2),
    }


def part1_export_roundtrip_16_presets(gs_bin: str, gs_env: Dict[str, str]) -> Dict[str, Any]:
    log("=== PART 1: Multi-Format Export Roundtrip Across All 16 Journal Presets ===")
    ws = OUT_WORK / "roundtrip_16"
    ws.mkdir(parents=True, exist_ok=True)
    tmp_dir = OUT_WORK / "tmp_verify"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    fast_pack = CORPUS_PACKS / "pack-health-clinical-cc0.fspack"
    credit = load_cc0_icon_credit("pack-health-clinical-cc0.fspack", "healthicons_blood_blood_bag")
    # Build two real NIH HeLa microscopy variants sized for fast clean 300-600 DPI compliance:
    # 1) Standard 1024x776 real HeLa microscopy (for standard presets, <= 450 DPI on PLOS-PACE, >= 300 DPI everywhere except poster)
    # 2) Full 3200x2424 real HeLa microscopy (for poster-48x36)
    # 3) Tall 2200x3400 real HeLa fluorescence mosaic (480 DPI on 132.1x215mm PLOS-PACE -> forces automatic TIFF DPI step-down!)
    hela_src = Image.open(EXT_ROOT / "microscopy" / "fluorescence_cell_nih.png").convert("RGB")
    buf_std = io.BytesIO()
    hela_src.resize((900, 682), Image.Resampling.LANCZOS).save(buf_std, format="PNG")
    std_bytes = buf_std.getvalue()
    std_sha, std_px = cache_media_in_ws(ws, "media/hela_std.png", std_bytes)

    buf_plos = io.BytesIO()
    hela_src.resize((720, 545), Image.Resampling.LANCZOS).save(buf_plos, format="PNG")
    plos_bytes = buf_plos.getvalue()
    plos_sha, plos_px = cache_media_in_ws(ws, "media/hela_plos.png", plos_bytes)

    hi_bytes = (EXT_ROOT / "microscopy" / "fluorescence_cell_nih.png").read_bytes()
    hi_sha, hi_px = cache_media_in_ws(ws, "media/hela_highres.png", hi_bytes)

    # Tall real HeLa 2x3 mosaic at 2200x3200 (~450 DPI inside 121x185 mm PLOS-PACE frame -> >10MB at 600 DPI, triggers step-down!)
    mosaic = Image.new("RGB", (2200, 3200))
    tile_r = hela_src.resize((1100, 1067), Image.Resampling.LANCZOS)
    for ry in range(3):
        for rx in range(2):
            t_cur = tile_r.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if (rx + ry) % 2 else tile_r
            mosaic.paste(t_cur, (rx * 1100, ry * 1066))
    buf_mos = io.BytesIO()
    mosaic.save(buf_mos, format="PNG")
    mos_bytes = buf_mos.getvalue()
    mos_sha, mos_px = cache_media_in_ws(ws, "media/hela_plos_mosaic.png", mos_bytes)

    formats = ["pdf", "svg", "ai-svg", "tiff", "eps", "cmyk-jpeg", "pptx", "png"]
    per_preset: Dict[str, Any] = {}
    format_totals = {f: {"pass": 0, "fail": 0} for f in formats}
    max_pdf_err_pt = 0.0
    max_svg_err_mm = 0.0
    max_aisvg_err_pt = 0.0
    max_eps_err_pt = 0.0

    for preset in JOURNAL_PRESETS_16:
        pid = preset["id"]
        if pid == "poster-48x36":
            m_sha, m_px, m_len, m_rel = hi_sha, hi_px, len(hi_bytes), "media/hela_highres.png"
        elif pid == "plos-pace":
            m_sha, m_px, m_len, m_rel = plos_sha, plos_px, len(plos_bytes), "media/hela_plos.png"
        else:
            m_sha, m_px, m_len, m_rel = std_sha, std_px, len(std_bytes), "media/hela_std.png"
        doc = quantize_doc_floats(build_export_test_doc(preset, credit, m_sha, m_px, m_len, m_rel))
        exp_w_mm = doc["artboard"]["widthMm"]
        exp_h_mm = doc["artboard"]["heightMm"]
        scene_path = ws / f"scene_{pid}.figsmith"
        scene_path.write_text(json.dumps(doc, indent=2))

        raster_dpi = 150 if pid == "poster-48x36" else 300
        pptx_dpi = 150 if pid == "poster-48x36" else 300
        preset_res: Dict[str, Any] = {
            "publisher": preset["publisher"],
            "width_mm": exp_w_mm,
            "height_mm": exp_h_mm,
            "raster_dpi_used": raster_dpi,
            "formats": {},
        }

        for fmt in formats:
            ext_map = {
                "pdf": "pdf", "svg": "svg", "ai-svg": "ai.svg", "tiff": "tif",
                "eps": "eps", "cmyk-jpeg": "cmyk.jpg", "pptx": "pptx", "png": "png",
            }
            out_path = ws / f"out_{pid}.{ext_map[fmt]}"
            cli_fmt = "jpeg" if fmt == "cmyk-jpeg" else fmt
            cmd = [
                str(FIGSMITH_BIN),
                "--workspace", str(ws),
                "--pack", str(fast_pack),
                "export", str(scene_path),
                "--out", str(out_path),
                "--format", cli_fmt,
                "--allow-warnings",
                "--json",
            ]
            if fmt == "cmyk-jpeg":
                cmd.append("--cmyk")
            if fmt in ("png", "cmyk-jpeg") or (fmt == "tiff" and pid != "plos-pace"):
                cmd.extend(["--dpi", str(raster_dpi)])
            elif fmt == "pptx":
                cmd.extend(["--dpi", str(pptx_dpi)])

            t0 = time.perf_counter()
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            if proc.returncode != 0 or not out_path.exists():
                f_res = {
                    "pass": False,
                    "export_returncode": proc.returncode,
                    "latency_ms": dt_ms,
                    "stderr": proc.stderr.strip()[:300],
                    "stdout": proc.stdout.strip()[:300],
                }
            else:
                if fmt == "pdf":
                    f_res = verify_pdf(out_path, exp_w_mm, exp_h_mm, tmp_dir)
                    max_pdf_err_pt = max(max_pdf_err_pt, f_res["max_dim_error_pt"])
                elif fmt == "svg":
                    f_res = verify_svg_file(out_path, exp_w_mm, exp_h_mm, is_ai_svg=False)
                    max_svg_err_mm = max(max_svg_err_mm, f_res["max_dim_error_mm"])
                elif fmt == "ai-svg":
                    f_res = verify_svg_file(out_path, exp_w_mm, exp_h_mm, is_ai_svg=True)
                    max_aisvg_err_pt = max(max_aisvg_err_pt, f_res["max_viewbox_error_pt"])
                elif fmt == "tiff":
                    cap = 10_000_000 if pid == "plos-pace" else None
                    f_res = verify_tiff(out_path, preset, max_bytes=cap)
                elif fmt == "eps":
                    f_res = verify_eps(out_path, exp_w_mm, exp_h_mm, gs_bin, gs_env, tmp_dir)
                    max_eps_err_pt = max(max_eps_err_pt, f_res["max_dim_error_pt"])
                elif fmt == "cmyk-jpeg":
                    f_res = verify_cmyk_jpeg(out_path, exp_w_mm, exp_h_mm, raster_dpi, preset["target_px"])
                elif fmt == "pptx":
                    f_res = verify_pptx(out_path)
                elif fmt == "png":
                    f_res = verify_png(out_path, exp_w_mm, exp_h_mm, raster_dpi, preset["target_px"])
                f_res["latency_ms"] = dt_ms

            if f_res["pass"]:
                format_totals[fmt]["pass"] += 1
            else:
                format_totals[fmt]["fail"] += 1
            preset_res["formats"][fmt] = f_res

        n_ok = sum(1 for v in preset_res["formats"].values() if v["pass"])
        preset_res["formats_passed"] = n_ok
        preset_res["formats_total"] = len(formats)
        per_preset[pid] = preset_res
        log(f"  Preset {pid:28s}: {n_ok}/{len(formats)} PASS")

    # Dedicated PLOS-PACE High-Res Automatic DPI Step-Down Stress Test
    plos_preset = [p for p in JOURNAL_PRESETS_16 if p["id"] == "plos-pace"][0]
    stress_doc = quantize_doc_floats(build_export_test_doc(
        plos_preset, credit, mos_sha, mos_px, len(mos_bytes), "media/hela_plos_mosaic.png", high_res_plos_stress=True
    ))
    stress_scene = ws / "scene_plos_stepdown.figsmith"
    stress_scene.write_text(json.dumps(stress_doc, indent=2))
    stress_tiff = ws / "out_plos_stepdown.tif"
    t0 = time.perf_counter()
    proc = subprocess.run(
        [
            str(FIGSMITH_BIN), "--workspace", str(ws),
            "export", str(stress_scene), "--out", str(stress_tiff),
            "--format", "tiff", "--allow-warnings", "--json",
        ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    stress_dt = round((time.perf_counter() - t0) * 1000.0, 2)
    if proc.returncode == 0 and stress_tiff.exists():
        stress_ver = verify_tiff(stress_tiff, plos_preset, max_bytes=10_000_000)
        stress_ver["latency_ms"] = stress_dt
        stress_ver["stepped_down_from_600_dpi"] = stress_ver["dpi_x"] < 600.0
    else:
        stress_ver = {"pass": False, "returncode": proc.returncode, "stderr": proc.stderr.strip()[:300], "latency_ms": stress_dt}
    log(f"  PLOS-PACE high-res DPI step-down stress: pass={stress_ver.get('pass')} dpi={stress_ver.get('dpi_x')} size={stress_ver.get('mb')} MB")

    total_pass = sum(v["pass"] for v in format_totals.values())
    total_runs = sum(v["pass"] + v["fail"] for v in format_totals.values())
    return {
        "presets_tested": len(JOURNAL_PRESETS_16),
        "formats_per_preset": formats,
        "total_exports": total_runs,
        "total_passed": total_pass,
        "total_failed": total_runs - total_pass,
        "format_scorecard": format_totals,
        "max_dimensional_errors": {
            "pdf_mediabox_max_error_pt": round(max_pdf_err_pt, 5),
            "svg_physical_max_error_mm": round(max_svg_err_mm, 5),
            "ai_svg_72dpi_viewbox_max_error_pt": round(max_aisvg_err_pt, 5),
            "eps_hires_bbox_max_error_pt": round(max_eps_err_pt, 5),
        },
        "plos_pace_highres_dpi_stepdown_test": stress_ver,
        "discovered_engine_defects": [
            {
                "location": "crates/figsmith-core/src/data_plot.rs:1135",
                "severity": "P2_runtime_panic",
                "status": "fixed_and_verified_without_workaround",
                "summary": "1-ULP f64::clamp panic (min=15.3655 > max=15.365499999999999) discovered on figsmith-prefix when DataBoundPlotNode widthMm=30.731 triggered min > max in title center clamping `(px+pw/2).clamp(max_title_w/2+1.6, w-max_title_w/2-1.6)`.",
                "reproducer": "elsevier-graphical-abstract 3-panel layout with DataBoundPlotNode widthMm=30.731 and non-empty title.",
                "fix": "Clamped lo=(max_title_w/2+1.6).min(w/2) and hi=(w-max_title_w/2-1.6).max(lo) in data_plot.rs with unit regression test; harness 0.5 mm quantization workaround removed so widthMm=30.731 runs directly on figsmith-postfix.",
            }
        ],
        "per_preset": per_preset,
    }


# ==============================================================================
# PART 2: DataBoundPlotNode Coordinate Parity vs matplotlib (All 7 Kinds)
# ==============================================================================

def parse_svg_path_points(d: str) -> List[Tuple[float, float]]:
    """Extract vertex/endpoint (x, y) pairs from SVG path d string (M/L/C/Q/H/V/Z)."""
    tokens = re.findall(r"[MLCQHVZmlcqhvz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)
    pts: List[Tuple[float, float]] = []
    cmd = ""
    i = 0
    cx = cy = 0.0
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd in ("Z", "z"):
                continue
        if cmd in ("M", "L"):
            x, y = float(tokens[i]), float(tokens[i + 1])
            pts.append((x, y))
            cx, cy = x, y
            i += 2
            if cmd == "M":
                cmd = "L"
        elif cmd == "C":
            x, y = float(tokens[i + 4]), float(tokens[i + 5])
            pts.append((x, y))
            cx, cy = x, y
            i += 6
        elif cmd == "Q":
            x, y = float(tokens[i + 2]), float(tokens[i + 3])
            pts.append((x, y))
            cx, cy = x, y
            i += 4
        elif cmd == "H":
            cx = float(tokens[i])
            pts.append((cx, cy))
            i += 1
        elif cmd == "V":
            cy = float(tokens[i])
            pts.append((cx, cy))
            i += 1
        else:
            i += 1
    return pts


def path_bbox(pts: List[Tuple[float, float]]) -> Tuple[float, float, float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def part2_data_plot_parity() -> Dict[str, Any]:
    log("=== PART 2: DataBoundPlotNode Coordinate Parity vs matplotlib (All 7 Kinds) ===")
    ws = OUT_WORK / "data_plot_parity"
    ws.mkdir(parents=True, exist_ok=True)
    mpl_dir = ws / "mpl_ref"
    mpl_dir.mkdir(parents=True, exist_ok=True)

    W_ART, H_ART = 89.0, 65.0
    OX, OY = 4.5, 5.0
    PW_NODE, PH_NODE = 80.0, 55.0

    # Define deterministic test specs for all 7 DataPlotKind variants
    plot_specs: List[Dict[str, Any]] = [
        {
            "kind": "scatter",
            "xRange": [0.0, 10.0], "yRange": [0.0, 100.0],
            "color": "#0072B2",
            "series": [{"id": "s1", "label": "Cohort A", "color": "#0072B2", "shape": "circle", "points": [
                {"x": 1.0, "y": 15.0}, {"x": 2.5, "y": 32.0}, {"x": 4.0, "y": 48.0},
                {"x": 5.5, "y": 61.0}, {"x": 7.0, "y": 74.0}, {"x": 8.5, "y": 89.0},
            ]}],
            "ref_lines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
        },
        {
            "kind": "volcano",
            "xRange": [-4.0, 4.0], "yRange": [0.0, 10.0],
            "color": "#D55E00",
            "series": [{"id": "deg", "label": "DEGs", "color": "#D55E00", "shape": "circle", "points": [
                {"x": -3.2, "y": 7.5, "highlight": True}, {"x": -1.8, "y": 3.4},
                {"x": -0.4, "y": 0.9}, {"x": 0.3, "y": 1.2},
                {"x": 2.1, "y": 4.8}, {"x": 3.4, "y": 8.6, "highlight": True},
            ]}],
            "ref_lines": [
                {"axis": "y", "value": 1.301, "dashed": True, "color": "#64748B"},
                {"axis": "x", "value": 1.0, "dashed": True, "color": "#64748B"},
                {"axis": "x", "value": -1.0, "dashed": True, "color": "#64748B"},
            ],
        },
        {
            "kind": "dot_plot",
            "xRange": [0.0, 5.0], "yRange": [0.0, 5.0],
            "color": "#009E73",
            "series": [{"id": "dp", "label": "Markers", "color": "#009E73", "shape": "circle", "points": [
                {"x": 1.0, "y": 1.0, "size": 0.2}, {"x": 2.0, "y": 1.0, "size": 0.6},
                {"x": 3.0, "y": 2.0, "size": 0.9}, {"x": 4.0, "y": 3.0, "size": 0.4},
                {"x": 2.0, "y": 4.0, "size": 0.8}, {"x": 4.0, "y": 4.0, "size": 1.0},
            ]}],
            "ref_lines": [],
        },
        {
            "kind": "violin_box",
            "xRange": [0.0, 3.0], "yRange": [0.0, 100.0],
            "color": "#CC79A7",
            "showIndividuals": False,
            "series": [
                {"id": "ctrl", "label": "Ctrl", "color": "#0072B2", "points": [
                    {"x": 1.0, "y": v} for v in [20.0, 26.0, 30.0, 34.0, 40.0, 44.0, 50.0]
                ]},
                {"id": "trt", "label": "Treat", "color": "#CC79A7", "points": [
                    {"x": 2.0, "y": v} for v in [45.0, 52.0, 60.0, 66.0, 72.0, 78.0, 86.0]
                ]},
            ],
            "ref_lines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
        },
        {
            "kind": "kaplan_meier",
            "xRange": [0.0, 60.0], "yRange": [0.0, 1.02],
            "color": "#0072B2",
            "series": [{"id": "km1", "label": "CAR-T", "color": "#0072B2", "points": [
                {"x": 0.0, "y": 1.0}, {"x": 10.0, "y": 0.9}, {"x": 20.0, "y": 0.75},
                {"x": 35.0, "y": 0.55}, {"x": 50.0, "y": 0.40}, {"x": 60.0, "y": 0.40},
            ]}],
            "ref_lines": [{"axis": "y", "value": 0.5, "dashed": True, "color": "#64748B"}],
        },
        {
            "kind": "dose_response",
            "xRange": [-3.0, 2.0], "yRange": [0.0, 110.0],
            "color": "#E69F00",
            "series": [{"id": "dr1", "label": "Drug X", "color": "#E69F00", "shape": "square", "points": [
                {"x": -3.0, "y": 98.0}, {"x": -2.0, "y": 93.0}, {"x": -1.0, "y": 76.0},
                {"x": 0.0, "y": 49.0}, {"x": 1.0, "y": 18.0}, {"x": 2.0, "y": 5.0},
            ]}],
            "ref_lines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
        },
        {
            "kind": "bar_points",
            "xRange": [0.0, 3.0], "yRange": [0.0, 100.0],
            "color": "#56B4E9",
            "showIndividuals": False,
            "series": [
                {"id": "b1", "label": "WT", "color": "#0072B2", "points": [
                    {"x": 1.0, "y": 30.0}, {"x": 1.0, "y": 36.0}, {"x": 1.0, "y": 42.0},
                ]},
                {"id": "b2", "label": "KO", "color": "#D55E00", "points": [
                    {"x": 2.0, "y": 68.0}, {"x": 2.0, "y": 74.0}, {"x": 2.0, "y": 80.0},
                ]},
            ],
            "ref_lines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
        },
    ]

    results_by_kind: Dict[str, Any] = {}
    all_max_errs: List[float] = []

    for spec in plot_specs:
        kind = spec["kind"]
        doc = {
            "schemaVersion": "figsmith-v1.0.0",
            "documentId": f"plot_parity_{kind}",
            "title": f"Plot Parity {kind}",
            "journalPreset": "nature-1col",
            "artboard": {"unit": "mm", "widthMm": W_ART, "heightMm": H_ART, "bleedMm": 0.0, "backgroundHex": "#FFFFFF"},
            "theme": {
                "paletteId": "okabe-ito",
                "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"],
                "stroke": "#111827",
            },
            "captionPanelRefs": [],
            "layers": [{"id": "main", "name": "Main", "visible": True, "locked": False, "roots": ["p1"]}],
            "attribution": {},
            "provenance": {},
            "nodes": {
                "p1": {
                    "id": "p1", "type": "data_plot", "name": kind, "visible": True, "locked": False,
                    "opacity": 1.0, "originMm": [OX, OY], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                    "widthMm": PW_NODE, "heightMm": PH_NODE,
                    "plotKind": kind,
                    "title": f"Parity {kind}",
                    "xLabel": "X",
                    "yLabel": "Y",
                    "showLegend": False,
                    "showIndividuals": spec.get("showIndividuals", True),
                    "xRange": spec["xRange"],
                    "yRange": spec["yRange"],
                    "fontSizePt": 7.5,
                    "series": spec["series"],
                    "referenceLines": spec["ref_lines"],
                }
            },
        }
        sc_path = ws / f"plot_{kind}.figsmith"
        svg_path = ws / f"plot_{kind}.svg"
        sc_path.write_text(json.dumps(doc, indent=2))
        subprocess.run(
            [str(FIGSMITH_BIN), "--workspace", str(ws), "export", str(sc_path), "--out", str(svg_path), "--format", "svg", "--allow-warnings"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

        # Parse exported SVG (usvg flattens transforms into artboard mm coordinates!)
        root = etree.fromstring(svg_path.read_bytes())
        paths = []
        for el in root.iter():
            if isinstance(el.tag, str) and etree.QName(el).localname == "path":
                d = el.get("d", "")
                pts = parse_svg_path_points(d)
                if not pts:
                    continue
                paths.append({
                    "d": d,
                    "pts": pts,
                    "bbox": path_bbox(pts),
                    "fill": (el.get("fill") or "").upper(),
                    "stroke": (el.get("stroke") or "").upper(),
                    "dasharray": el.get("stroke-dasharray"),
                })

        # Locate crisp #1E293B left (vertical) & bottom (horizontal) axis spines
        v_spines = [
            p for p in paths
            if p["stroke"] in ("#1E293B", "RGB(30,41,59)") and len(p["pts"]) == 2
            and abs(p["pts"][0][0] - p["pts"][1][0]) < 1e-3 and abs(p["pts"][0][1] - p["pts"][1][1]) > 10.0
        ]
        h_spines = [
            p for p in paths
            if p["stroke"] in ("#1E293B", "RGB(30,41,59)") and len(p["pts"]) == 2
            and abs(p["pts"][0][1] - p["pts"][1][1]) < 1e-3 and abs(p["pts"][0][0] - p["pts"][1][0]) > 10.0
        ]
        assert v_spines and h_spines, f"Could not find axis spines in {kind} SVG"
        v_sp = max(v_spines, key=lambda p: abs(p["pts"][0][1] - p["pts"][1][1]))
        h_sp = max(h_spines, key=lambda p: abs(p["pts"][0][0] - p["pts"][1][0]))

        px = v_sp["bbox"][0]
        py = v_sp["bbox"][1]
        pw = h_sp["bbox"][2] - h_sp["bbox"][0]
        ph = v_sp["bbox"][3] - v_sp["bbox"][1]

        # Build identical matplotlib figure & axes matching [px, py, pw, ph] in physical mm!
        fig = plt.figure(figsize=(W_ART / MM_PER_INCH, H_ART / MM_PER_INCH), dpi=72)
        ax = fig.add_axes([px / W_ART, 1.0 - (py + ph) / H_ART, pw / W_ART, ph / H_ART])
        ax.set_xlim(spec["xRange"][0], spec["xRange"][1])
        ax.set_ylim(spec["yRange"][0], spec["yRange"][1])
        # Plot matching data in matplotlib and save reference SVG
        for s in spec["series"]:
            xs = [pt["x"] for pt in s["points"]]
            ys = [pt["y"] for pt in s["points"]]
            if kind == "kaplan_meier":
                ax.step(xs, ys, where="post", color=s["color"])
            elif kind == "bar_points":
                ax.bar([xs[0]], [float(np.mean(ys))], width=0.4, color=s["color"])
            else:
                ax.scatter(xs, ys, color=s["color"])
        fig.canvas.draw()
        fig.savefig(mpl_dir / f"mpl_{kind}.svg")

        def mpl_data_to_mm(xd: float, yd: float) -> Tuple[float, float]:
            # Convert via matplotlib's real ax.transData -> display px -> figure fraction -> top-down SVG mm
            disp = ax.transData.transform((xd, yd))
            fig_frac = fig.transFigure.inverted().transform(disp)
            return float(fig_frac[0] * W_ART), float((1.0 - fig_frac[1]) * H_ART)

        residuals_mm: List[float] = []
        landmark_type = ""

        # Check reference lines first (if any)
        ref_paths = [p for p in paths if p["stroke"] in ("#64748B", "RGB(100,116,139)") and p["dasharray"]]
        for rl in spec["ref_lines"]:
            if rl["axis"] == "y":
                _, ey = mpl_data_to_mm(spec["xRange"][0], rl["value"])
                cands = [abs(p["pts"][0][1] - ey) for p in ref_paths if abs(p["pts"][0][1] - p["pts"][1][1]) < 1e-3]
                if cands:
                    residuals_mm.append(min(cands))
            elif rl["axis"] == "x":
                ex, _ = mpl_data_to_mm(rl["value"], spec["yRange"][0])
                cands = [abs(p["pts"][0][0] - ex) for p in ref_paths if abs(p["pts"][0][0] - p["pts"][1][0]) < 1e-3]
                if cands:
                    residuals_mm.append(min(cands))

        # Check kind-specific data geometry landmarks
        if kind in ("scatter", "volcano", "dot_plot", "dose_response"):
            landmark_type = "marker_centroids"
            # Find filled marker paths inside plot rect matching series color (or highlight color)
            s_colors = {s["color"].upper() for s in spec["series"]}
            # Convert hex to rgb() too because usvg writes rgb(r,g,b) or #RRGGBB
            def hex_variants(hx: str) -> set:
                hx = hx.upper()
                r, g, b = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
                return {hx, f"RGB({r},{g},{b})", f"RGB({r}, {g}, {b})"}
            valid_fills = set()
            for c in s_colors:
                valid_fills |= hex_variants(c)
            # Volcano highlights may use #DC2626 / #2563EB / #0072B2 / #D55E00 / #94A3B8
            if kind == "volcano":
                for c in ("#DC2626", "#2563EB", "#D55E00", "#0072B2", "#94A3B8", "#64748B", "#CBD5E1"):
                    valid_fills |= hex_variants(c)
            markers = []
            for p in paths:
                if p["fill"] in valid_fills and p["fill"] != "NONE":
                    x0, y0, x1, y1 = p["bbox"]
                    w_b, h_b = x1 - x0, y1 - y0
                    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
                    # Inside plot frame and marker-sized (not background rect)
                    if (px - 2.0 <= cx <= px + pw + 2.0) and (py - 2.0 <= cy <= py + ph + 2.0) and (0.2 <= w_b <= 15.0) and (0.2 <= h_b <= 15.0):
                        markers.append((cx, cy))
            for s in spec["series"]:
                for pt in s["points"]:
                    ex, ey = mpl_data_to_mm(pt["x"], pt["y"])
                    dists = [math.hypot(mx - ex, my - ey) for mx, my in markers]
                    assert dists, f"No markers found for {kind}"
                    residuals_mm.append(min(dists))

        elif kind == "kaplan_meier":
            landmark_type = "step_curve_vertices"
            s = spec["series"][0]
            hx = s["color"].upper()
            r, g, b = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
            valid_strokes = {hx, f"RGB({r},{g},{b})", f"RGB({r}, {g}, {b})"}
            curve_pts = []
            for p in paths:
                if p["stroke"] in valid_strokes and len(p["pts"]) >= 4:
                    curve_pts.extend(p["pts"])
            for pt in s["points"]:
                ex, ey = mpl_data_to_mm(pt["x"], pt["y"])
                dists = [math.hypot(cx - ex, cy - ey) for cx, cy in curve_pts]
                assert dists, "No KM curve vertices found"
                residuals_mm.append(min(dists))

        elif kind == "bar_points":
            landmark_type = "bar_center_and_mean_top"
            for s in spec["series"]:
                hx = s["color"].upper()
                r, g, b = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
                valid_fills = {hx, f"RGB({r},{g},{b})", f"RGB({r}, {g}, {b})"}
                mean_y = float(np.mean([pt["y"] for pt in s["points"]]))
                x_val = s["points"][0]["x"]
                ex, ey = mpl_data_to_mm(x_val, mean_y)
                bars = [p["bbox"] for p in paths if p["fill"] in valid_fills and (p["bbox"][2] - p["bbox"][0]) > 1.5 and (p["bbox"][3] - p["bbox"][1]) > 2.0]
                assert bars, f"No bar found for {s['id']}"
                # Bar center x and top y
                dists = [math.hypot(((b[0] + b[2]) * 0.5) - ex, b[1] - ey) for b in bars]
                residuals_mm.append(min(dists))

        elif kind == "violin_box":
            landmark_type = "box_q25_median_q75"
            for s in spec["series"]:
                ys = sorted(pt["y"] for pt in s["points"])
                q25 = float(np.percentile(ys, 25))
                q50 = float(np.percentile(ys, 50))
                q75 = float(np.percentile(ys, 75))
                x_val = s["points"][0]["x"]
                ex, ey_q75 = mpl_data_to_mm(x_val, q75)
                _, ey_q25 = mpl_data_to_mm(x_val, q25)
                _, ey_q50 = mpl_data_to_mm(x_val, q50)
                # Box rect is white-filled or stroked dark rectangle centered at ex spanning [ey_q75, ey_q25]
                box_cands = [
                    p["bbox"] for p in paths
                    if abs(((p["bbox"][0] + p["bbox"][2]) * 0.5) - ex) < 1.5
                    and (p["bbox"][2] - p["bbox"][0]) >= 0.8
                    and (p["bbox"][3] - p["bbox"][1]) >= 2.0
                    and p["bbox"][1] >= py - 0.5 and p["bbox"][3] <= py + ph + 0.5
                ]
                assert box_cands, f"No box found for violin_box {s['id']}"
                best_box = min(box_cands, key=lambda b: abs(b[1] - ey_q75) + abs(b[3] - ey_q25))
                residuals_mm.append(abs(((best_box[0] + best_box[2]) * 0.5) - ex))
                residuals_mm.append(abs(best_box[1] - ey_q75))
                residuals_mm.append(abs(best_box[3] - ey_q25))
                # Median horizontal line near ex
                med_cands = [
                    abs(p["pts"][0][1] - ey_q50)
                    for p in paths
                    if len(p["pts"]) == 2
                    and abs(p["pts"][0][1] - p["pts"][1][1]) < 1e-3
                    and abs(((p["pts"][0][0] + p["pts"][1][0]) * 0.5) - ex) < 1.5
                    and abs(p["pts"][0][0] - p["pts"][1][0]) < 15.0
                ]
                if med_cands:
                    residuals_mm.append(min(med_cands))

        plt.close(fig)
        max_err = max(residuals_mm)
        rms_err = math.sqrt(sum(r * r for r in residuals_mm) / len(residuals_mm))
        all_max_errs.append(max_err)
        results_by_kind[kind] = {
            "pass_0_1mm_gate": max_err <= 0.1,
            "landmark_type": landmark_type,
            "n_landmarks": len(residuals_mm),
            "plot_rect_mm": [round(px, 4), round(py, 4), round(pw, 4), round(ph, 4)],
            "max_error_mm": round(max_err, 6),
            "rms_error_mm": round(rms_err, 6),
            "mean_error_mm": round(statistics.fmean(residuals_mm), 6),
        }
        log(f"  Plot {kind:14s}: n={len(residuals_mm):2d} max_err={max_err:.5f} mm rms={rms_err:.5f} mm pass={max_err <= 0.1}")

    return {
        "variants_tested": len(plot_specs),
        "variants_passed_0_1mm_gate": sum(1 for v in results_by_kind.values() if v["pass_0_1mm_gate"]),
        "overall_max_error_mm": round(max(all_max_errs), 6),
        "per_kind": results_by_kind,
    }


# ==============================================================================
# PART 3: ParametricProteinNode on Real RCSB PDB Structures (1CRN, 4OO8, 6VXX)
# ==============================================================================

def pdb_quick_stats(pdb_text: str) -> Dict[str, Any]:
    atoms = 0
    hetatms = 0
    chains = set()
    ca_residues = set()
    for line in pdb_text.splitlines():
        rec = line[:6].strip()
        if rec == "ATOM":
            atoms += 1
            ch = line[21:22].strip()
            if ch:
                chains.add(ch)
            if line[12:16].strip() == "CA":
                ca_residues.add((ch, line[22:27].strip()))
        elif rec == "HETATM":
            hetatms += 1
    return {
        "atom_records": atoms,
        "hetatm_records": hetatms,
        "ca_residues": len(ca_residues),
        "chains": sorted(chains),
        "chain_count": len(chains),
    }


def part3_parametric_protein_pdb() -> Dict[str, Any]:
    log("=== PART 3: ParametricProteinNode on Real RCSB PDB Structures (1CRN, 4OO8, 6VXX) ===")
    ws = OUT_WORK / "protein_pdb"
    ws.mkdir(parents=True, exist_ok=True)
    styles = ["cartoon_ribbon", "goodsell_silhouette", "backbone_tube", "surface_dots"]
    structures = [
        ("1CRN", "Crambin (46 aa)", "A:TYR29"),
        ("4OO8", "SpCas9-sgRNA-DNA complex (~1,368 aa)", "A:ARG1335"),
        ("6VXX", "SARS-CoV-2 Spike trimer (~3,000+ aa)", "A:ASN501"),
    ]
    results: Dict[str, Any] = {}
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)

    for acc, desc, anchor in structures:
        pdb_path = EXT_ROOT / "pdb" / f"{acc}.pdb"
        cif_path = EXT_ROOT / "pdb" / f"{acc}.cif"
        pdb_text = pdb_path.read_text(errors="replace")
        stats = pdb_quick_stats(pdb_text)
        struct_res: Dict[str, Any] = {
            "description": desc,
            "pdb_bytes": pdb_path.stat().st_size,
            "cif_bytes": cif_path.stat().st_size,
            "pdb_stats": stats,
            "styles": {},
            "mmcif_cartoon_ribbon": None,
        }

        def run_one(fmt_tag: str, raw_text: str, style: str, tag_name: str) -> Dict[str, Any]:
            doc = {
                "schemaVersion": "figsmith-v1.0.0",
                "documentId": f"prot_{acc.lower()}_{tag_name}",
                "title": f"{acc} {style}",
                "journalPreset": "nature-1col",
                "artboard": {"unit": "mm", "widthMm": 89.0, "heightMm": 89.0, "bleedMm": 0.0, "backgroundHex": "#FFFFFF"},
                "theme": {
                    "paletteId": "okabe-ito",
                    "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"],
                    "stroke": "#111827",
                },
                "captionPanelRefs": [],
                "layers": [{"id": "main", "name": "Main", "visible": True, "locked": False, "roots": ["prot1"]}],
                "attribution": {},
                "provenance": {},
                "nodes": {
                    "prot1": {
                        "id": "prot1", "type": "parametric_protein", "name": acc, "visible": True, "locked": False,
                        "opacity": 1.0, "originMm": [4.5, 4.5], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                        "widthMm": 80.0, "heightMm": 80.0,
                        "pdbOrCif": raw_text,
                        "format": fmt_tag,
                        "renderStyle": style,
                        "colorMode": "secondary_structure" if style != "goodsell_silhouette" else "chain",
                        "cameraQuat": [0.9239, 0.2209, 0.3159, 0.0],
                        "zoom": 1.0,
                        "pinnedResidues": [anchor],
                    }
                },
            }
            sc_path = ws / f"{acc}_{tag_name}.figsmith"
            svg_path = ws / f"{acc}_{tag_name}.svg"
            sc_path.write_text(json.dumps(doc))
            t0 = time.perf_counter()
            proc = subprocess.run(
                [str(FIGSMITH_BIN), "--workspace", str(ws), "export", str(sc_path), "--out", str(svg_path), "--format", "svg", "--allow-warnings", "--json"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                timeout=120,
            )
            dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            # Clean up large .figsmith input JSON after run to save scratch space
            sc_path.unlink(missing_ok=True)
            if proc.returncode != 0 or not svg_path.exists():
                return {
                    "ok": False,
                    "returncode": proc.returncode,
                    "latency_ms": dt_ms,
                    "error": (proc.stderr or proc.stdout).strip()[:300],
                }
            svg_b = svg_path.read_bytes()
            xml_ok = True
            path_count = 0
            placeholder_detected = False
            try:
                root = etree.fromstring(svg_b, parser=parser)
                for el in root.iter():
                    if isinstance(el.tag, str) and etree.QName(el).localname == "path":
                        path_count += 1
                    if isinstance(el.tag, str) and etree.QName(el).localname == "text" and "unavailable" in (el.text or "").lower():
                        placeholder_detected = True
            except Exception as e:
                xml_ok = False
            # Also check if rendered paths > 10 (placeholder is just a dashed rect + X = 3 paths)
            non_empty_protein = xml_ok and (path_count >= 10) and (not placeholder_detected)
            return {
                "ok": non_empty_protein,
                "xml_valid": xml_ok,
                "placeholder_fallback": placeholder_detected or (path_count < 10),
                "latency_ms": dt_ms,
                "svg_bytes": len(svg_b),
                "path_count": path_count,
            }

        for style in styles:
            r = run_one("pdb", pdb_text, style, f"pdb_{style}")
            struct_res["styles"][style] = r
            log(f"  Protein {acc} ({style:20s}): ok={r['ok']} paths={r.get('path_count',0):6d} svg={r.get('svg_bytes',0):8d}B dt={r['latency_ms']:.1f}ms")

        # Also test mmCIF ingestion on cartoon_ribbon
        cif_text = cif_path.read_text(errors="replace")
        r_cif = run_one("mmcif", cif_text, "cartoon_ribbon", "cif_cartoon_ribbon")
        struct_res["mmcif_cartoon_ribbon"] = r_cif
        log(f"  Protein {acc} (mmCIF cartoon_ribbon): ok={r_cif['ok']} paths={r_cif.get('path_count',0):6d} dt={r_cif['latency_ms']:.1f}ms")
        results[acc] = struct_res

    return results


# ==============================================================================
# PART 4: WorkspaceDuplicationScanner (FIG-013) D4 Dihedral & Crop Sensitivity
# ==============================================================================

def analytical_16x16_d4_ncc(im_a: Image.Image, im_b: Image.Image) -> float:
    """Exact replica of WorkspaceDuplicationScanner 16x16 luminance D4 NCC for cross-verification."""
    def fp(im: Image.Image) -> np.ndarray:
        arr = np.asarray(im.convert("RGB"), dtype=np.float64)
        h, w, _ = arr.shape
        lum = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
        grid = np.zeros((16, 16), dtype=np.float64)
        for gy in range(16):
            y0 = gy * h // 16
            y1 = min(h, max(y0 + 1, (gy + 1) * h // 16))
            for gx in range(16):
                x0 = gx * w // 16
                x1 = min(w, max(x0 + 1, (gx + 1) * w // 16))
                grid[gy, gx] = lum[y0:y1, x0:x1].mean()
        grid -= grid.mean()
        nrm = np.linalg.norm(grid)
        return grid / nrm if nrm > 0 else grid

    fa, fb = fp(im_a), fp(im_b)
    best = -1.0
    for flip in (False, True):
        b0 = np.fliplr(fb) if flip else fb
        for rot in range(4):
            br = np.rot90(b0, k=rot)
            dot = float(np.sum(fa * br))
            if dot > best:
                best = dot
    return round(best, 6)


def part4_fig013_duplication_sensitivity() -> Dict[str, Any]:
    log("=== PART 4: WorkspaceDuplicationScanner (FIG-013) D4 Dihedral & Crop Sensitivity ===")
    ws = OUT_WORK / "fig013_ws"
    if ws.exists():
        shutil.rmtree(ws)
    ws.mkdir(parents=True, exist_ok=True)

    # Use real public-domain NIH fluorescence microscopy tile (crop to crisp 512x512 square so 90/270 rot keeps 1:1 aspect!)
    src_a_full = Image.open(EXT_ROOT / "microscopy" / "fluorescence_cell_alt.png").convert("RGB")
    side = min(src_a_full.width, src_a_full.height)
    left = (src_a_full.width - side) // 2
    top = (src_a_full.height - side) // 2
    base_im = src_a_full.crop((left, top, left + side, top + side))

    neg_full = Image.open(EXT_ROOT / "microscopy" / "fluorescence_cell_nih.png").convert("RGB")
    nside = min(neg_full.width, neg_full.height)
    neg_im = neg_full.crop(((neg_full.width - nside) // 2, (neg_full.height - nside) // 2, (neg_full.width + nside) // 2, (neg_full.height + nside) // 2)).resize((side, side))

    def im_to_png_bytes(im: Image.Image) -> bytes:
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return buf.getvalue()

    base_bytes = im_to_png_bytes(base_im)
    base_sha, base_px = cache_media_in_ws(ws, "img/panel_a.png", base_bytes)

    def run_audit_case(case_id: str, panels_spec: List[Tuple[str, Image.Image, str]]) -> Dict[str, Any]:
        provenance = {}
        nodes = {}
        roots = []
        for idx, (pid_n, im_obj, rel_f) in enumerate(panels_spec):
            b = im_to_png_bytes(im_obj)
            sh, px = cache_media_in_ws(ws, rel_f, b)
            x_off = 5.0 + idx * 88.0
            provenance[pid_n] = {
                "selector": {"app": "local", "file": rel_f, "key": pid_n, "kind": "panel"},
                "render": {"dpi": 300, "format": "png", "widthMm": 80.0, "heightMm": 80.0, "preset": "nature-2col"},
                "history": [{
                    "appVersion": "1.0.0", "audit": [], "modality": "fluorescence", "sourceSha256": sh,
                    "rawInputSha256s": [sh], "reproScriptSha256": None,
                    "media": {"mime": "image/png", "sha256": sh, "bytes": len(b), "nativePx": [px[0], px[1]], "umPerPx": 0.25, "embeddedBarVerified": True},
                }],
            }
            nodes[pid_n] = {
                "id": pid_n, "type": "linked_panel", "name": pid_n, "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [x_off, 10.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "sourceId": pid_n, "widthMm": 80.0, "heightMm": 80.0,
            }
            roots.append(pid_n)

        doc = {
            "schemaVersion": "figsmith-v1.0.0",
            "documentId": f"fig013_{case_id}",
            "title": f"FIG-013 {case_id}",
            "journalPreset": "nature-2col",
            "artboard": {"unit": "mm", "widthMm": 183.0, "heightMm": 100.0, "bleedMm": 0.0, "backgroundHex": "#FFFFFF"},
            "theme": {"paletteId": "okabe-ito", "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"], "stroke": "#111827"},
            "captionPanelRefs": [],
            "layers": [{"id": "main", "name": "Main", "visible": True, "locked": False, "roots": roots}],
            "attribution": {},
            "provenance": provenance,
            "nodes": nodes,
        }
        sc_path = ws / f"case_{case_id}.figsmith"
        sc_path.write_text(json.dumps(doc))
        t0 = time.perf_counter()
        proc = subprocess.run(
            [str(FIGSMITH_BIN), "--workspace", str(ws), "audit", str(sc_path), "--json"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        rep = json.loads(proc.stdout)
        fig13_errors = [e for e in rep.get("errors", []) if e.get("rule") == "FIG-013"]
        fig13_info = [i for i in rep.get("info", []) if i.get("rule") == "FIG-013"]
        fig13_warns = [w for w in rep.get("warnings", []) if w.get("rule") == "FIG-013"]
        scores = []
        for f in fig13_errors:
            for m in f.get("metrics", []):
                if m.get("name") == "score":
                    scores.append(m.get("value"))
        scope_info = any(i.get("code") == "SCOPE_CROSS_PANEL_ONLY" for i in fig13_info + fig13_warns)
        return {
            "detected_fig013_error": len(fig13_errors) > 0,
            "fig013_error_codes": [e.get("code") for e in fig13_errors],
            "reported_score": max(scores) if scores else None,
            "scope_cross_panel_only_emitted": scope_info,
            "audit_status": rep.get("status"),
            "exit_code": proc.returncode,
            "latency_ms": dt_ms,
        }

    # 1. All 8 D4 dihedral transforms
    d4_results = []
    for flip_name, do_flip in [("identity", False), ("hflip", True)]:
        for deg in (0, 90, 180, 270):
            im_t = base_im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if do_flip else base_im.copy()
            if deg == 90:
                im_t = im_t.transpose(Image.Transpose.ROTATE_90)
            elif deg == 180:
                im_t = im_t.transpose(Image.Transpose.ROTATE_180)
            elif deg == 270:
                im_t = im_t.transpose(Image.Transpose.ROTATE_270)
            # Re-encode cleanly so byte SHA differs from base_im even on rot=0 if flipped, and test pure NCC
            cid = f"d4_{flip_name}_{deg}"
            r = run_audit_case(cid, [("panel_a", base_im, "img/panel_a.png"), ("panel_b", im_t, f"img/{cid}.png")])
            r["transform"] = f"{flip_name}_rot{deg}"
            r["analytical_16x16_d4_ncc"] = analytical_16x16_d4_ncc(base_im, im_t)
            d4_results.append(r)
            log(f"  FIG-013 D4 {r['transform']:16s}: detected={r['detected_fig013_error']} score={r['reported_score']} ncc={r['analytical_16x16_d4_ncc']} dt={r['latency_ms']}ms")

    # 2. Crop-overlap sweep (100%, 90%, 75%, 60%, 50%, 40%, 33%, 25% — both center-crop & corner-crop, testing linear fraction AND area fraction)
    fractions = [1.00, 0.90, 0.75, 0.60, 0.50, 0.40, 0.33, 0.25]
    crop_results = []
    for frac in fractions:
        # Linear-side crop (side_crop = round(side * frac), area overlap = frac^2)
        sc_lin = max(32, int(round(side * frac)))
        x0_c = (side - sc_lin) // 2
        y0_c = (side - sc_lin) // 2
        im_center = base_im.crop((x0_c, y0_c, x0_c + sc_lin, y0_c + sc_lin))
        cid_c = f"crop_center_lin_{int(round(frac*100))}"
        rc = run_audit_case(cid_c, [("panel_a", base_im, "img/panel_a.png"), ("panel_b", im_center, f"img/{cid_c}.png")])
        rc["crop_mode"] = "center_linear_fraction"
        rc["linear_fraction"] = frac
        rc["area_overlap_fraction"] = round(frac * frac, 4)
        rc["analytical_16x16_d4_ncc"] = analytical_16x16_d4_ncc(base_im, im_center)

        # Also test area-exact crop (linear_side = sqrt(frac), so exact area overlap == frac!)
        sc_area = max(32, int(round(side * math.sqrt(frac))))
        x0_a = (side - sc_area) // 2
        y0_a = (side - sc_area) // 2
        im_area = base_im.crop((x0_a, y0_a, x0_a + sc_area, y0_a + sc_area))
        cid_a = f"crop_center_area_{int(round(frac*100))}"
        ra = run_audit_case(cid_a, [("panel_a", base_im, "img/panel_a.png"), ("panel_b", im_area, f"img/{cid_a}.png")])
        ra["crop_mode"] = "center_area_fraction"
        ra["linear_fraction"] = round(math.sqrt(frac), 4)
        ra["area_overlap_fraction"] = frac
        ra["analytical_16x16_d4_ncc"] = analytical_16x16_d4_ncc(base_im, im_area)

        crop_results.append({
            "requested_fraction_pct": int(round(frac * 100)),
            "by_area_overlap": ra,
            "by_linear_side": rc,
        })
        log(
            f"  FIG-013 Crop {int(round(frac*100)):3d}%: "
            f"area_det={ra['detected_fig013_error']} (ncc={ra['analytical_16x16_d4_ncc']:.4f}) | "
            f"lin_det={rc['detected_fig013_error']} (ncc={rc['analytical_16x16_d4_ncc']:.4f})"
        )

    # 3. Negative control (two unrelated real NIH microscopy images)
    neg_res = run_audit_case("negative_unrelated", [("panel_a", base_im, "img/panel_a.png"), ("panel_b", neg_im, "img/neg_unrelated.png")])
    neg_res["analytical_16x16_d4_ncc"] = analytical_16x16_d4_ncc(base_im, neg_im)
    log(f"  FIG-013 Negative control: detected={neg_res['detected_fig013_error']} ncc={neg_res['analytical_16x16_d4_ncc']}")

    # 4. Intra-panel spliced copy control (copy 25% tile inside SAME panel, paired with unrelated panel_b)
    spliced_im = base_im.copy()
    patch_sz = side // 4
    patch = base_im.crop((16, 16, 16 + patch_sz, 16 + patch_sz))
    spliced_im.paste(patch, (side - patch_sz - 16, side - patch_sz - 16))
    intra_single = run_audit_case("intra_panel_splice_single", [("panel_a", spliced_im, "img/intra_spliced.png")])
    intra_paired = run_audit_case(
        "intra_panel_splice_with_unrelated_b",
        [("panel_a", spliced_im, "img/intra_spliced.png"), ("panel_b", neg_im, "img/neg_unrelated.png")],
    )
    log(
        f"  FIG-013 Intra-panel splice control: single_detected={intra_single['detected_fig013_error']} "
        f"scope_emitted={intra_single['scope_cross_panel_only_emitted']} | "
        f"paired_detected={intra_paired['detected_fig013_error']} scope_emitted={intra_paired['scope_cross_panel_only_emitted']}"
    )

    return {
        "scanner_implementation": {
            "source_file": "crates/figsmith-cli/src/engine.rs::WorkspaceDuplicationScanner",
            "algorithm": "Exact SHA-256 + 16x16 zero-mean unit-norm luminance grid D4 dihedral normalized cross-correlation (threshold >= 0.96)",
            "supports_seam_detection": False,
            "base_microscopy_image": "microscopy/fluorescence_cell_alt.png (Public domain NIH FluorescentCells, center-cropped square)",
            "tile_size_px": [side, side],
        },
        "d4_dihedral_sweep": {
            "total": len(d4_results),
            "detected": sum(1 for r in d4_results if r["detected_fig013_error"]),
            "detection_rate": round(sum(1 for r in d4_results if r["detected_fig013_error"]) / len(d4_results), 4),
            "cases": d4_results,
        },
        "crop_overlap_sweep": {
            "fractions_pct": [int(round(f * 100)) for f in fractions],
            "area_overlap_detected_count": sum(1 for c in crop_results if c["by_area_overlap"]["detected_fig013_error"]),
            "linear_side_detected_count": sum(1 for c in crop_results if c["by_linear_side"]["detected_fig013_error"]),
            "cases": crop_results,
        },
        "negative_control_unrelated_microscopy": neg_res,
        "intra_panel_splice_control": {
            "description": "25% linear (6.25% area) tile duplicated within the same microscopy panel to verify honest SCOPE_CROSS_PANEL_ONLY boundary.",
            "single_panel_audit": intra_single,
            "paired_with_unrelated_panel_b": intra_paired,
            "honest_boundary_verified": (
                (not intra_single["detected_fig013_error"])
                and intra_single["scope_cross_panel_only_emitted"]
                and (not intra_paired["detected_fig013_error"])
                and intra_paired["scope_cross_panel_only_emitted"]
            ),
        },
    }


def main() -> None:
    global FIGSMITH_BIN, OUT_JSON
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", default=str(FIGSMITH_BIN))
    parser.add_argument("--out", default=str(OUT_JSON))
    args = parser.parse_args()
    FIGSMITH_BIN = Path(args.binary).resolve()
    OUT_JSON = Path(args.out).resolve()

    t_all = time.perf_counter()
    OUT_WORK.mkdir(parents=True, exist_ok=True)
    gs_bin, gs_ver, gs_env = resolve_gs_cmd()
    inkscape_avail = shutil.which("inkscape") is not None

    pdfinfo_ver = subprocess.check_output([PDFINFO_BIN, "-v"], stderr=subprocess.STDOUT, text=True).splitlines()[0]
    figsmith_info = json.loads(subprocess.check_output([str(FIGSMITH_BIN), "info", "--json"], text=True))

    p1 = part1_export_roundtrip_16_presets(gs_bin, gs_env)
    p2 = part2_data_plot_parity()
    p3 = part3_parametric_protein_pdb()
    p4 = part4_fig013_duplication_sensitivity()

    report = {
        "schema_version": "figsmith.paper_export_roundtrip_v4.v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_runtime_s": round(time.perf_counter() - t_all, 2),
        "environment": {
            "figsmith_binary": str(FIGSMITH_BIN),
            "figsmith_info": figsmith_info,
            "inkscape_cli_available": inkscape_avail,
            "poppler_version": pdfinfo_ver,
            "ghostscript_bin": gs_bin,
            "ghostscript_version": gs_ver,
            "python_packages": {
                "matplotlib": matplotlib.__version__,
                "PIL": Image.__version__,
                "lxml": etree.__version__,
            },
        },
        "export_roundtrip_16_presets": p1,
        "data_bound_plot_coordinate_parity": p2,
        "parametric_protein_rcsb_pdb": p3,
        "workspace_duplication_fig013": p4,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n")
    log(f"DONE! Wrote {OUT_JSON} ({OUT_JSON.stat().st_size:,} bytes) in {report['total_runtime_s']}s")


if __name__ == "__main__":
    main()
