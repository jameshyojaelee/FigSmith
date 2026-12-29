#!/usr/bin/env python3
"""External Multi-Format Export Roundtrip (All 16 Journal Presets) + V4 Engine Benchmarks:
  1. All 16 Journal Presets x 8 Formats (pdf, svg, ai-svg, tiff, eps, cmyk-jpeg, pptx, png)
     verified independently with Poppler, Ghostscript, Pillow, lxml, pypdf, and python-pptx
     (+ PLOS-PACE automatic DPI step-down stress test, strict IC₅₀ Unicode extraction, SI MB & MiB).
  2. DataBoundPlotNode Coordinate & Statistical Parity vs REAL parsed matplotlib SVGs across all
     7 DataPlotKind variants (<= 0.1 mm physical landmark coordinate gate) + post-fix biostatistical
     checks: bar_points sample SD (n-1) & multi-series dodge, kaplan_meier horizon clipping & broken
     CI on missing bounds, violin_box clipped KDE, dose_response replicate mean±SD aggregation, and
     dot_plot area-proportional radius scaling (Lie Factor ~ 1.0).
  3. ParametricProteinNode structural geometry assertions on real RCSB PDB/mmCIF structures
     (1CRN, 4OO8, 6VXX) across all 4 render styles: 1CRN 0 concave/crossing quads + β-strand face-on
     vs edge-on projection ratio, 4OO8 nucleic acid chains (B,C,E,F) rendered + 75/75 3_10 helix
     PDB==mmCIF parity + Goodsell culling, 6VXX 66/66 3_10 helix parity + LYS444->GLY447 loop break.
  4. WorkspaceDuplicationScanner (FIG-013) validation: 8/8 D4 dihedral transforms, inverted Western
     blot (255-I), sparse blue DAPI, cropRect.w=0.999998 zoom spoof, 0% false-positive blocking on
     10 independent multi-lane Western blot pairs, crop-overlap sweep, unrelated microscopy control,
     and intra-panel splice boundary (SCOPE_CROSS_PANEL_ONLY).

Outputs:
  paper/data/export_roundtrip.json (or --out)
Exits non-zero if ANY verification gate fails.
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
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pptx
import pypdf
from lxml import etree
from PIL import Image, ImageCms, ImageDraw
from pptx import Presentation
from pypdf import PdfReader

REPO_ROOT = Path(__file__).resolve().parents[2]
CORPUS_PACKS = REPO_ROOT / "corpus" / "packs"

MM_PER_INCH = 25.4
PT_PER_MM = 72.0 / 25.4
MM_PER_PT = 25.4 / 72.0
EMU_PER_INCH = 914_400

# Resolved at runtime via CLI args / env vars (ZERO hardcoded HPC paths)
FIGSMITH_BIN: Path = Path()
EXT_ROOT: Path = Path()
OUT_WORK: Path = Path()
OUT_JSON: Path = REPO_ROOT / "paper" / "data" / "export_roundtrip.json"
PDFINFO_BIN: str = ""
PDFFONTS_BIN: str = ""
PDFTOTEXT_BIN: str = ""
PDFTOPPM_BIN: str = ""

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
    {"id": "nih-r01", "publisher": "NIH R01 / SF424", "width_mm": 190.5, "height_mm": 105.0, "max_height_mm": 254.0, "min_font_pt": 7.0, "label_case": "upper", "label_pt": 10.0, "min_dpi": 300, "target_px": None},
    {"id": "biorxiv", "publisher": "bioRxiv", "width_mm": 180.0, "height_mm": 100.0, "max_height_mm": 230.0, "min_font_pt": 6.0, "label_case": "upper", "label_pt": 9.0, "min_dpi": 300, "target_px": None},
    {"id": "poster-48x36", "publisher": "Conference poster (US 48x36 in)", "width_mm": 1219.2, "height_mm": 914.4, "max_height_mm": 914.4, "min_font_pt": 18.0, "label_case": "upper", "label_pt": 36.0, "min_dpi": 150, "target_px": None},
]


def log(msg: str) -> None:
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def git_provenance() -> Dict[str, Any]:
    def _git(args: List[str]) -> Optional[str]:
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


def resolve_figsmith_bin(explicit: Optional[str]) -> Path:
    cands: List[Path] = []
    if explicit:
        cands.append(Path(explicit))
    env_bin = os.environ.get("FIGSMITH_BIN")
    if env_bin:
        cands.append(Path(env_bin))
    cands.extend([
        REPO_ROOT / "target" / "release" / "figsmith",
        REPO_ROOT / "target" / "debug" / "figsmith",
    ])
    w = shutil.which("figsmith")
    if w:
        cands.append(Path(w))
    for c in cands:
        if c.exists() and os.access(c, os.X_OK):
            return c.resolve()
    raise FileNotFoundError("Could not locate executable `figsmith`. Pass --binary or set FIGSMITH_BIN.")


def resolve_tool(name: str, extra_dirs: Optional[List[Path]] = None) -> str:
    hit = shutil.which(name)
    if hit:
        return hit
    search_dirs: List[Path] = list(extra_dirs or [])
    for env_key in ("POPPLER_BIN", "CONDA_PREFIX", "MAMBA_ROOT_PREFIX"):
        val = os.environ.get(env_key)
        if val:
            p = Path(val)
            search_dirs.extend([p, p / "bin"])
    search_dirs.extend([Path.home() / "micromamba" / "bin", Path.home() / ".local" / "bin"])
    for d in search_dirs:
        cand = d / name
        if cand.exists() and os.access(cand, os.X_OK):
            return str(cand)
    raise FileNotFoundError(f"Required external verification tool `{name}` not found on PATH.")


def resolve_gs_cmd() -> Tuple[str, str, Dict[str, str]]:
    env = dict(os.environ)
    if Path("/etc/profile.d/modules.sh").exists():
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
    raise RuntimeError(f"Icon {icon_id} not found in {pack_filename}")


def cache_media_in_ws(ws: Path, rel_file: str, png_bytes: bytes) -> Tuple[str, Tuple[int, int]]:
    src_path = ws / rel_file
    src_path.parent.mkdir(parents=True, exist_ok=True)
    src_path.write_bytes(png_bytes)
    h = sha256_bytes(png_bytes)
    cache_dir = ws / ".figsmith-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / h).write_bytes(png_bytes)
    im = Image.open(io.BytesIO(png_bytes))
    return h, (im.width, im.height)


def quantize_doc_floats(obj: Any, key_name: str = "") -> Any:
    if isinstance(obj, dict):
        return {k: quantize_doc_floats(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [quantize_doc_floats(x, key_name) for x in obj]
    if isinstance(obj, float):
        if key_name in ("umPerPx", "opacity", "scale"):
            return round(obj, 6)
        return round(obj, 3)
    return obj


# ==============================================================================
# PART 1: Multi-Format Export Roundtrip Across All 16 Journal Presets
# ==============================================================================
def build_export_test_doc(
    preset: Dict[str, Any],
    credit: Dict[str, Any],
    media_sha: str,
    media_px: Tuple[int, int],
    media_bytes: int,
    media_rel_file: str,
    high_res_plos_stress: bool = False,
) -> Dict[str, Any]:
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
            "artboard": {"unit": "mm", "widthMm": w, "heightMm": h, "bleedMm": 0.0, "backgroundHex": "#FFFFFF"},
            "theme": {"paletteId": "okabe-ito", "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"], "stroke": "#111827"},
            "captionPanelRefs": ["A"],
            "layers": [{"id": "layer_main", "name": "Main", "visible": True, "locked": False, "roots": ["panel_a"]}],
            "attribution": {},
            "provenance": {
                "img_hi": {
                    "selector": {"app": "local", "file": media_rel_file, "key": "img_hi", "kind": "panel"},
                    "render": {"dpi": 480, "format": "png", "widthMm": img_w, "heightMm": img_h, "preset": "plos-pace"},
                    "history": [{
                        "appVersion": "1.0.0", "audit": [], "modality": "fluorescence",
                        "sourceSha256": media_sha, "rawInputSha256s": [media_sha], "reproScriptSha256": None,
                        "media": {"mime": "image/png", "sha256": media_sha, "bytes": media_bytes, "nativePx": [media_px[0], media_px[1]], "umPerPx": 0.15, "embeddedBarVerified": False},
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

    wide = (w / h) >= 1.65
    narrow = w < 75.0
    if narrow:
        h = max(h, 118.0)
        fw = w - 2 * pad
        pa_h, pb_h = 30.0, 34.0
        pc_h = h - 4 * pad - pa_h - pb_h
        pa_box = (pad, pad, fw, pa_h)
        pb_box = (pad, 2 * pad + pa_h, fw, pb_h)
        pc_box = (pad, 3 * pad + pa_h + pb_h, fw, pc_h)
    elif wide:
        pw = (w - 4 * pad) / 3.0
        ph = h - 2 * pad
        pa_box = (pad, pad, pw, ph)
        pb_box = (2 * pad + pw, pad, pw, ph)
        pc_box = (3 * pad + 2 * pw, pad, pw, ph)
    else:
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
    nat_aspect = media_px[0] / max(1, media_px[1])
    if img_w / img_h > nat_aspect:
        img_w = img_h * nat_aspect
    else:
        img_h = img_w / nat_aspect

    plot_w = max(20.0, pc_box[2] - 2 * img_pad)
    plot_h = max(18.0, pc_box[3] - lbl_margin - img_pad)
    # Use font size comfortably above preset min_font_pt even for 0.88x ticks (e.g. PLOS 8 pt -> 9.5 pt)
    plot_font = max(7.0, round(preset["min_font_pt"] / 0.85, 1))
    um_per_px = round((25.0 / (0.20 * media_px[0])), 6)
    line_step = max(3.2, body_pt * 0.52)
    y_line2 = pa_box[1] + pa_box[3] - max(2.2, body_pt * 0.35)
    y_line1 = y_line2 - line_step

    return {
        "schemaVersion": "figsmith-v1.0.0",
        "documentId": f"roundtrip_{pid.replace('-', '_')}",
        "title": f"FigSmith Export Roundtrip — {pid}",
        "journalPreset": pid,
        "artboard": {"unit": "mm", "widthMm": w, "heightMm": h, "bleedMm": 0.0, "backgroundHex": "#FFFFFF"},
        "theme": {"paletteId": "okabe-ito", "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"], "stroke": "#111827"},
        "captionPanelRefs": lbls,
        "layers": [{"id": "layer_main", "name": "Publication Figure", "visible": True, "locked": False, "roots": ["panel_a", "panel_b", "panel_c"]}],
        "attribution": {credit["id"]: credit},
        "provenance": {
            "img_micro": {
                "selector": {"app": "local", "file": media_rel_file, "key": "img_micro", "kind": "panel"},
                "render": {"dpi": max(300, preset["min_dpi"]), "format": "png", "widthMm": img_w, "heightMm": img_h, "preset": pid},
                "history": [{
                    "appVersion": "1.0.0", "audit": [], "modality": "fluorescence",
                    "sourceSha256": media_sha, "rawInputSha256s": [media_sha], "reproScriptSha256": None,
                    "media": {"mime": "image/png", "sha256": media_sha, "bytes": media_bytes, "nativePx": [media_px[0], media_px[1]], "umPerPx": um_per_px, "embeddedBarVerified": False},
                }],
            }
        },
        "nodes": {
            "panel_a": {
                "id": "panel_a", "type": "group", "name": f"Panel {lbls[0]}", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [0.0, 0.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "children": ["icon_editor", "txt_unicode_1", "txt_unicode_2"],
                "panel": {"letter": lbls[0], "labelPt": lbl_pt, "offsetMm": [1.0, 1.0], "frame": {"x": pa_box[0], "y": pa_box[1], "w": pa_box[2], "h": pa_box[3]}},
            },
            "icon_editor": {
                "id": "icon_editor", "type": "icon", "name": "Blood bag CC0 vector icon", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [pa_box[0] + (pa_box[2] - icon_w) * 0.5, pa_box[1] + lbl_margin + 0.5],
                "rotationDeg": 0.0, "scale": 1.0, "creditIds": [credit["id"]],
                "iconId": credit["id"], "style": "original", "widthMm": icon_w, "overrides": {},
            },
            "txt_unicode_1": {
                "id": "txt_unicode_1", "type": "text", "name": "Unicode Math Line 1", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [pa_box[0] + 1.5, y_line1], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "fontPt": body_pt, "align": "left",
                "runs": [{"text": "IC₅₀ = 12 nM", "bold": False, "italic": False, "baseline": "normal", "ink": "#111827"}],
            },
            "txt_unicode_2": {
                "id": "txt_unicode_2", "type": "text", "name": "Unicode Math Line 2", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [pa_box[0] + 1.5, y_line2], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "fontPt": body_pt, "align": "left",
                "runs": [{"text": "ΔΔCt = −2.3 · A ⇌ B", "bold": False, "italic": False, "baseline": "normal", "ink": "#111827"}],
            },
            "panel_b": {
                "id": "panel_b", "type": "group", "name": f"Panel {lbls[1]}", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [0.0, 0.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "children": ["img_micro", "scale_bar_b"],
                "panel": {"letter": lbls[1], "labelPt": lbl_pt, "offsetMm": [1.0, 1.0], "frame": {"x": pb_box[0], "y": pb_box[1], "w": pb_box[2], "h": pb_box[3]}},
            },
            "img_micro": {
                "id": "img_micro", "type": "linked_panel", "name": "Fluorescence Microscopy", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [pb_box[0] + (pb_box[2] - img_w) * 0.5, pb_box[1] + lbl_margin + img_pad],
                "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "sourceId": "img_micro", "widthMm": img_w, "heightMm": img_h,
            },
            "scale_bar_b": {
                "id": "scale_bar_b", "type": "scale_bar", "name": "Scale Bar 25 µm", "visible": True, "locked": False,
                "opacity": 1.0, "creditIds": [], "panelId": "img_micro", "lengthUm": 25.0, "unit": "µm",
                "corner": "br", "insetMm": [max(1.5, img_w * 0.05), max(1.5, img_h * 0.06)],
                "ink": "#FFFFFF", "strokePt": max(1.0, 1.2 * scale_f), "fontPt": body_pt,
            },
            "panel_c": {
                "id": "panel_c", "type": "group", "name": f"Panel {lbls[2]}", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [0.0, 0.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "children": ["plot_c"],
                "panel": {"letter": lbls[2], "labelPt": lbl_pt, "offsetMm": [1.0, 1.0], "frame": {"x": pc_box[0], "y": pc_box[1], "w": pc_box[2], "h": pc_box[3]}},
            },
            "plot_c": {
                "id": "plot_c", "type": "data_plot", "name": "Dose-Response IC50", "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [pc_box[0] + img_pad, pc_box[1] + lbl_margin], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "widthMm": plot_w, "heightMm": plot_h,
                "plotKind": "dose_response", "title": "Dose-Response", "xLabel": "log10 [Drug]", "yLabel": "Viability (%)",
                "showLegend": False, "xRange": [-3.0, 2.0], "yRange": [0.0, 110.0], "fontSizePt": plot_font,
                "referenceLines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
                "series": [{
                    "id": "s1", "label": "Inhibitor", "color": "#0072B2", "shape": "circle",
                    "points": [
                        {"x": -3.0, "y": 99.0}, {"x": -2.0, "y": 95.0}, {"x": -1.0, "y": 78.0},
                        {"x": 0.0, "y": 50.0}, {"x": 1.0, "y": 19.0}, {"x": 2.0, "y": 6.0},
                    ],
                }],
            },
        },
    }


def verify_pdf(path: Path, exp_w_mm: float, exp_h_mm: float, tmp_dir: Path) -> Dict[str, Any]:
    exp_w_pt = exp_w_mm * PT_PER_MM
    exp_h_pt = exp_h_mm * PT_PER_MM

    info_txt = subprocess.check_output([PDFINFO_BIN, str(path)], text=True, stderr=subprocess.STDOUT)
    m_sz = re.search(r"Page size:\s+([0-9.]+)\s+x\s+([0-9.]+)\s+pts", info_txt)
    info_w_pt = float(m_sz.group(1)) if m_sz else None
    info_h_pt = float(m_sz.group(2)) if m_sz else None

    reader = PdfReader(str(path))
    mb = reader.pages[0].mediabox
    pypdf_w_pt = float(mb.width)
    pypdf_h_pt = float(mb.height)
    max_err_pt = max(abs(pypdf_w_pt - exp_w_pt), abs(pypdf_h_pt - exp_h_pt))

    fonts_txt = subprocess.check_output([PDFFONTS_BIN, str(path)], text=True, stderr=subprocess.STDOUT)
    font_rows = []
    for line in fonts_txt.splitlines()[2:]:
        m_f = re.match(r"^(\S+)\s+(.+?)\s+(yes|no)\s+(yes|no)\s+(yes|no)\s+\d+", line)
        if m_f:
            font_rows.append({"name": m_f.group(1), "emb": m_f.group(3) == "yes", "sub": m_f.group(4) == "yes", "uni": m_f.group(5) == "yes"})
    all_embedded = bool(font_rows) and all(f["emb"] for f in font_rows)
    font_names = [f["name"] for f in font_rows]
    has_arimo = any("arimo" in n.lower() for n in font_names)
    has_stix = any("stix" in n.lower() for n in font_names)

    extracted = subprocess.check_output([PDFTOTEXT_BIN, str(path), "-"], text=True, stderr=subprocess.STDOUT)
    # Strict Unicode extraction check (no loose ASCII fallback!)
    has_ic50 = "IC₅₀" in extracted
    has_ddct = "ΔΔCt" in extracted
    has_eq = "⇌" in extracted
    unicode_ok = has_ic50 and has_ddct and has_eq

    ppm_prefix = tmp_dir / f"{path.stem}_ppm"
    subprocess.run([PDFTOPPM_BIN, "-png", "-r", "120", "-singlefile", str(path), str(ppm_prefix)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ppm_png = Path(f"{ppm_prefix}.png")
    im = Image.open(ppm_png).convert("RGB")
    std_px = float(np.asarray(im, dtype=np.float32).std())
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
        "pdftotext_ic50_strict_unicode": has_ic50,
        "pdftotext_ddct": has_ddct,
        "pdftotext_equilibrium": has_eq,
        "pdftoppm_std": round(std_px, 2),
        "pdftoppm_ok": raster_ok,
    }


def verify_svg_file(path: Path, exp_w_mm: float, exp_h_mm: float, is_ai_svg: bool) -> Dict[str, Any]:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
    raw = path.read_bytes()
    root = etree.fromstring(raw, parser=parser)

    def parse_mm(s: str) -> Optional[float]:
        m = re.match(r"^\s*([0-9.]+)\s*mm\s*$", s)
        return float(m.group(1)) if m else None

    w_mm = parse_mm(root.get("width", ""))
    h_mm = parse_mm(root.get("height", ""))
    err_mm = max(abs((w_mm or -999) - exp_w_mm), abs((h_mm or -999) - exp_h_mm))
    vb_nums = [float(x) for x in re.split(r"[\s,]+", (root.get("viewBox") or "").strip()) if x]
    vb_w = vb_nums[2] if len(vb_nums) == 4 else None
    vb_h = vb_nums[3] if len(vb_nums) == 4 else None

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
        exp_vb_w, exp_vb_h = exp_w_mm * PT_PER_MM, exp_h_mm * PT_PER_MM
        vb_err = max(abs((vb_w or -999) - exp_vb_w), abs((vb_h or -999) - exp_vb_h))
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
            "illustrator_72dpi_scale_ratio": round(vb_w / exp_vb_w, 6) if (vb_w and exp_vb_w) else None,
            "dpi_96_to_72_shrink_error_pct": round(abs(1.0 - (vb_w / exp_vb_w)) * 100.0, 5) if (vb_w and exp_vb_w) else None,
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
    dpi_x, dpi_y = [float(x) for x in im.info.get("dpi", (0, 0))]
    icc_bytes = im.info.get("icc_profile")
    icc_desc = None
    if icc_bytes:
        try:
            prof = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
            icc_desc = ImageCms.getProfileDescription(prof).strip()
        except Exception as e:
            icc_desc = f"parse_err:{e}"

    std_px = float(np.asarray(im, dtype=np.float32).std())
    min_dpi_req = preset["min_dpi"]
    size_ok = True if max_bytes is None else (sz <= max_bytes)
    is_rgb8 = (mode == "RGB") and (samples_per_pixel == 3) and (extra_samples is None) and (
        tuple(bits_per_sample) == (8, 8, 8) if isinstance(bits_per_sample, (tuple, list)) else bits_per_sample == 8
    )
    is_lzw = compression_code == 5
    has_srgb_icc = bool(icc_desc and "srgb" in icc_desc.lower())
    dpi_ok = (dpi_x >= min_dpi_req - 0.5) and (dpi_y >= min_dpi_req - 0.5)
    passed = is_rgb8 and is_lzw and has_srgb_icc and dpi_ok and size_ok and std_px > 2.0
    return {
        "pass": passed,
        "bytes": sz,
        "mb_si_decimal": round(sz / 1e6, 4),
        "mib_binary": round(sz / (1024 * 1024), 4),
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
    exp_w_pt, exp_h_pt = exp_w_mm * PT_PER_MM, exp_h_mm * PT_PER_MM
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
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=gs_env,
    )
    gs_ok = (res.returncode == 0) and out_png.exists() and out_png.stat().st_size > 100
    std_px = 0.0
    if gs_ok:
        std_px = float(np.asarray(Image.open(out_png).convert("RGB"), dtype=np.float32).std())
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
    # APP14 Adobe marker may appear after embedded APP2 CMYK ICC profile chunks (> 4 KB)
    has_app14_adobe = (im.info.get("adobe_transform") is not None) or (b"Adobe" in raw[:65536])
    has_icc = "icc_profile" in im.info
    exp_w_px = target_px[0] if target_px else round(exp_w_mm / MM_PER_INCH * dpi)
    exp_h_px = target_px[1] if target_px else round(exp_h_mm / MM_PER_INCH * dpi)
    px_err = max(abs(im.width - exp_w_px), abs(im.height - exp_h_px))
    std_px = float(np.asarray(im, dtype=np.float32).std())
    passed = (im.mode == "CMYK") and has_app14_adobe and has_icc and (px_err <= 2) and (std_px > 2.0)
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
    slide_w, slide_h = int(prs.slide_width), int(prs.slide_height)
    n_slides = len(prs.slides)
    shapes_cnt = len(prs.slides[0].shapes) if n_slides > 0 else 0
    notes_txt = prs.slides[0].notes_slide.notes_text_frame.text.strip() if (n_slides > 0 and prs.slides[0].has_notes_slide) else ""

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
    std_px = float(np.asarray(im, dtype=np.float32).std())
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
    # PLOS PACE strictly permits TIFF/EPS/PDF (+ SVG/AI-SVG vector working masters) and blocks PNG/JPEG/PPTX via FIG-014 FORMAT
    plos_disallowed_formats = {"png", "cmyk-jpeg", "pptx"}
    per_preset: Dict[str, Any] = {}
    format_totals = {f: {"pass": 0, "policy_blocked_expected": 0, "fail": 0} for f in formats}
    max_pdf_err_pt = max_svg_err_mm = max_aisvg_err_pt = max_eps_err_pt = 0.0

    for preset in JOURNAL_PRESETS_16:
        pid = preset["id"]
        if pid == "poster-48x36":
            m_sha, m_px, m_len, m_rel = hi_sha, hi_px, len(hi_bytes), "media/hela_highres.png"
        elif pid == "plos-pace":
            m_sha, m_px, m_len, m_rel = plos_sha, plos_px, len(plos_bytes), "media/hela_plos.png"
        else:
            m_sha, m_px, m_len, m_rel = std_sha, std_px, len(std_bytes), "media/hela_std.png"
        doc = quantize_doc_floats(build_export_test_doc(preset, credit, m_sha, m_px, m_len, m_rel))
        exp_w_mm, exp_h_mm = doc["artboard"]["widthMm"], doc["artboard"]["heightMm"]
        scene_path = ws / f"scene_{pid}.figsmith"
        scene_path.write_text(json.dumps(doc, indent=2))

        raster_dpi = 150 if pid == "poster-48x36" else 300
        pptx_dpi = raster_dpi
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
                str(FIGSMITH_BIN), "--workspace", str(ws), "--pack", str(fast_pack),
                "export", str(scene_path), "--out", str(out_path), "--format", cli_fmt,
                "--allow-warnings", "--json",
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

            if pid == "plos-pace" and fmt in plos_disallowed_formats:
                # Verify FIG-014 FORMAT strictly blocks non-PACE formats (rc=4)
                rep_b = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}
                blocked_by_f14 = (proc.returncode == 4) and any(
                    e.get("rule") == "FIG-014" and e.get("code") == "FORMAT" for e in rep_b.get("errors", [])
                )
                f_res = {
                    "pass": blocked_by_f14,
                    "policy_blocked_expected": True,
                    "export_returncode": proc.returncode,
                    "blocked_by_fig014_format": blocked_by_f14,
                    "latency_ms": dt_ms,
                }
                if blocked_by_f14:
                    format_totals[fmt]["policy_blocked_expected"] += 1
                else:
                    format_totals[fmt]["fail"] += 1
                preset_res["formats"][fmt] = f_res
                continue

            if proc.returncode != 0 or not out_path.exists():
                f_res = {"pass": False, "export_returncode": proc.returncode, "latency_ms": dt_ms, "stderr": proc.stderr.strip()[:300], "stdout": proc.stdout.strip()[:300]}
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
        [str(FIGSMITH_BIN), "--workspace", str(ws), "export", str(stress_scene), "--out", str(stress_tiff), "--format", "tiff", "--allow-warnings", "--json"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    stress_dt = round((time.perf_counter() - t0) * 1000.0, 2)
    if proc.returncode == 0 and stress_tiff.exists():
        stress_ver = verify_tiff(stress_tiff, plos_preset, max_bytes=10_000_000)
        stress_ver["latency_ms"] = stress_dt
        stress_ver["stepped_down_from_600_dpi"] = stress_ver["dpi_x"] < 600.0
        stress_ver["pass"] = stress_ver["pass"] and stress_ver["stepped_down_from_600_dpi"]
    else:
        stress_ver = {"pass": False, "returncode": proc.returncode, "stderr": proc.stderr.strip()[:300], "latency_ms": stress_dt}
    log(
        f"  PLOS-PACE high-res DPI step-down stress: pass={stress_ver.get('pass')} "
        f"dpi={stress_ver.get('dpi_x')} size={stress_ver.get('mb_si_decimal')} MB ({stress_ver.get('mib_binary')} MiB)"
    )

    total_permitted_pass = sum(v["pass"] for v in format_totals.values())
    total_policy_blocked = sum(v["policy_blocked_expected"] for v in format_totals.values())
    total_failed = sum(v["fail"] for v in format_totals.values())
    total_runs = total_permitted_pass + total_policy_blocked + total_failed
    return {
        "presets_tested": len(JOURNAL_PRESETS_16),
        "formats_per_preset": formats,
        "total_matrix_cells": total_runs,
        "permitted_exports_tested": total_permitted_pass + total_failed,
        "permitted_exports_passed": total_permitted_pass,
        "plos_pace_disallowed_formats_blocked_by_fig014": total_policy_blocked,
        "total_passed_including_policy_blocks": total_permitted_pass + total_policy_blocked,
        "total_failed": total_failed,
        "format_scorecard": format_totals,
        "max_dimensional_errors": {
            "pdf_mediabox_max_error_pt": round(max_pdf_err_pt, 5),
            "svg_physical_max_error_mm": round(max_svg_err_mm, 5),
            "ai_svg_72dpi_viewbox_max_error_pt": round(max_aisvg_err_pt, 5),
            "eps_hires_bbox_max_error_pt": round(max_eps_err_pt, 5),
        },
        "plos_pace_highres_dpi_stepdown_test": stress_ver,
        "per_preset": per_preset,
    }


# ==============================================================================
# PART 2: DataBoundPlotNode Coordinate & Statistical Parity vs REAL matplotlib SVGs
# ==============================================================================
def parse_svg_path_points(d: str) -> List[Tuple[float, float]]:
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


def hex_variants(hx: str) -> set:
    hx = hx.upper()
    r, g, b = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
    return {hx, f"RGB({r},{g},{b})", f"RGB({r}, {g}, {b})"}


def parse_matplotlib_svg_geometry(mpl_svg_path: Path) -> Dict[str, Any]:
    """Independently parse REAL rendered matplotlib SVG output (in pt -> physical mm)!"""
    root = etree.fromstring(mpl_svg_path.read_bytes())
    # Matplotlib SVGs are in pt (72 pt/in = 25.4/72 mm/pt)
    use_markers_mm: List[Tuple[float, float]] = []
    line_paths_mm: List[List[Tuple[float, float]]] = []
    rect_bboxes_mm: List[Tuple[float, float, float, float]] = []
    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        ln = etree.QName(el).localname
        if ln == "use":
            x_s, y_s = el.get("x"), el.get("y")
            if x_s is not None and y_s is not None:
                use_markers_mm.append((float(x_s) * MM_PER_PT, float(y_s) * MM_PER_PT))
        elif ln == "path":
            style = (el.get("style") or "").lower()
            d = el.get("d") or ""
            pts_pt = parse_svg_path_points(d)
            if not pts_pt:
                continue
            pts_mm = [(x * MM_PER_PT, y * MM_PER_PT) for x, y in pts_pt]
            if "fill: none" in style or el.get("fill") == "none":
                line_paths_mm.append(pts_mm)
            else:
                bb = path_bbox(pts_mm)
                rect_bboxes_mm.append(bb)
    return {
        "use_markers_mm": use_markers_mm,
        "line_paths_mm": line_paths_mm,
        "rect_bboxes_mm": rect_bboxes_mm,
    }


def parse_figsmith_svg_paths(svg_path: Path) -> List[Dict[str, Any]]:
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
                "fill_opacity": float(el.get("fill-opacity") or 1.0),
                "dasharray": el.get("stroke-dasharray"),
            })
    return paths


def extract_plot_rect(paths: List[Dict[str, Any]]) -> Tuple[float, float, float, float]:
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
    assert v_spines and h_spines, "Could not locate #1E293B plot axis spines"
    v_sp = max(v_spines, key=lambda p: abs(p["pts"][0][1] - p["pts"][1][1]))
    h_sp = max(h_spines, key=lambda p: abs(p["pts"][0][0] - p["pts"][1][0]))
    return v_sp["bbox"][0], v_sp["bbox"][1], h_sp["bbox"][2] - h_sp["bbox"][0], v_sp["bbox"][3] - v_sp["bbox"][1]


def part2_data_plot_parity() -> Dict[str, Any]:
    log("=== PART 2: DataBoundPlotNode Coordinate & Statistical Parity vs REAL matplotlib SVGs ===")
    ws = OUT_WORK / "data_plot_parity"
    ws.mkdir(parents=True, exist_ok=True)
    mpl_dir = ws / "mpl_ref"
    mpl_dir.mkdir(parents=True, exist_ok=True)
    empty_pack = ws / "_empty_pack"
    empty_pack.mkdir(exist_ok=True)

    W_ART, H_ART = 89.0, 65.0
    OX, OY = 4.5, 5.0
    PW_NODE, PH_NODE = 80.0, 55.0

    def render_plot(tag: str, plot_node: Dict[str, Any]) -> Tuple[Path, List[Dict[str, Any]]]:
        doc = {
            "schemaVersion": "figsmith-v1.0.0",
            "documentId": f"plot_parity_{tag}",
            "title": f"Plot Parity {tag}",
            "journalPreset": "nature-1col",
            "artboard": {"unit": "mm", "widthMm": W_ART, "heightMm": H_ART, "bleedMm": 0.0, "backgroundHex": "#FFFFFF"},
            "theme": {"paletteId": "okabe-ito", "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"], "stroke": "#111827"},
            "captionPanelRefs": [],
            "layers": [{"id": "main", "name": "Main", "visible": True, "locked": False, "roots": ["p1"]}],
            "attribution": {},
            "provenance": {},
            "nodes": {"p1": plot_node},
        }
        sc_path = ws / f"plot_{tag}.figsmith"
        svg_path = ws / f"plot_{tag}.svg"
        sc_path.write_text(json.dumps(doc, indent=2))
        subprocess.run(
            [str(FIGSMITH_BIN), "--workspace", str(ws), "--pack", str(empty_pack), "export", str(sc_path), "--out", str(svg_path), "--format", "svg", "--allow-warnings"],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        return svg_path, parse_figsmith_svg_paths(svg_path)

    plot_specs: List[Dict[str, Any]] = [
        {
            "kind": "scatter",
            "xRange": [0.0, 10.0], "yRange": [0.0, 100.0], "showTrend": True,
            "series": [{"id": "s1", "label": "Cohort A", "color": "#0072B2", "shape": "circle", "points": [
                {"x": 1.0, "y": 15.0}, {"x": 2.5, "y": 32.0}, {"x": 4.0, "y": 48.0},
                {"x": 5.5, "y": 61.0}, {"x": 7.0, "y": 74.0}, {"x": 8.5, "y": 89.0},
            ]}],
            "ref_lines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
        },
        {
            "kind": "volcano",
            "xRange": [-4.0, 4.0], "yRange": [0.0, 10.0],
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
            "series": [{"id": "dp", "label": "Markers", "color": "#009E73", "shape": "circle", "points": [
                {"x": 1.0, "y": 1.0, "size": 0.25}, {"x": 2.0, "y": 1.0, "size": 0.50},
                {"x": 3.0, "y": 2.0, "size": 0.75}, {"x": 4.0, "y": 3.0, "size": 0.25},
                {"x": 2.0, "y": 4.0, "size": 1.00}, {"x": 4.0, "y": 4.0, "size": 1.00},
            ]}],
            "ref_lines": [],
        },
        {
            "kind": "violin_box",
            "xRange": [0.0, 3.0], "yRange": [0.0, 100.0], "showIndividuals": False,
            "series": [
                {"id": "ctrl", "label": "Ctrl", "color": "#0072B2", "points": [{"x": 1.0, "y": v} for v in [10.0, 22.0, 30.0, 34.0, 40.0, 46.0, 54.0]]},
                {"id": "trt", "label": "Treat", "color": "#CC79A7", "points": [{"x": 2.0, "y": v} for v in [45.0, 54.0, 62.0, 68.0, 74.0, 82.0, 96.0]]},
            ],
            "ref_lines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
        },
        {
            "kind": "kaplan_meier",
            "xRange": [0.0, 60.0], "yRange": [0.0, 1.02],
            # Include a post-horizon point (80.0, 0.20) to verify clean horizon clipping (NO mortality cliff!)
            # AND a missing (yLow, yHigh) gap at x=35.0 to verify broken CI ribbon segments!
            "series": [{"id": "km1", "label": "CAR-T", "color": "#0072B2", "points": [
                {"x": 0.0, "y": 1.00, "yLow": 0.96, "yHigh": 1.00},
                {"x": 10.0, "y": 0.90, "yLow": 0.82, "yHigh": 0.96},
                {"x": 20.0, "y": 0.75, "yLow": 0.64, "yHigh": 0.85},
                {"x": 35.0, "y": 0.55},  # deliberately omits yLow/yHigh -> CI ribbon must break!
                {"x": 50.0, "y": 0.40, "yLow": 0.28, "yHigh": 0.52},
                {"x": 60.0, "y": 0.40, "yLow": 0.28, "yHigh": 0.52},
                {"x": 80.0, "y": 0.20, "yLow": 0.10, "yHigh": 0.30},
            ]}],
            "ref_lines": [{"axis": "y", "value": 0.5, "dashed": True, "color": "#64748B"}],
        },
        {
            "kind": "dose_response",
            "xRange": [-3.0, 2.0], "yRange": [0.0, 110.0],
            # 3 replicates at each concentration to test replicate aggregation (mean ± sample SD)!
            "series": [{"id": "dr1", "label": "Drug X", "color": "#E69F00", "shape": "square", "points": [
                {"x": -3.0, "y": 96.0}, {"x": -3.0, "y": 98.0}, {"x": -3.0, "y": 100.0},
                {"x": -2.0, "y": 90.0}, {"x": -2.0, "y": 93.0}, {"x": -2.0, "y": 96.0},
                {"x": -1.0, "y": 72.0}, {"x": -1.0, "y": 76.0}, {"x": -1.0, "y": 80.0},
                {"x": 0.0, "y": 44.0},  {"x": 0.0, "y": 50.0},  {"x": 0.0, "y": 56.0},
                {"x": 1.0, "y": 15.0},  {"x": 1.0, "y": 18.0},  {"x": 1.0, "y": 21.0},
                {"x": 2.0, "y": 3.0},   {"x": 2.0, "y": 5.0},   {"x": 2.0, "y": 7.0},
            ]}],
            "ref_lines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
        },
        {
            "kind": "bar_points",
            "xRange": [0.0, 3.0], "yRange": [0.0, 100.0], "showIndividuals": False,
            # Sample SD (n-1): for [24, 36, 48], mean=36.0, s_{n-1}=12.0 (vs s_n=9.798, SEM=6.928)!
            "series": [
                {"id": "b1", "label": "WT", "color": "#0072B2", "points": [{"x": 1.0, "y": 24.0}, {"x": 1.0, "y": 36.0}, {"x": 1.0, "y": 48.0}]},
                {"id": "b2", "label": "KO", "color": "#D55E00", "points": [{"x": 2.0, "y": 60.0}, {"x": 2.0, "y": 72.0}, {"x": 2.0, "y": 84.0}]},
            ],
            "ref_lines": [{"axis": "y", "value": 50.0, "dashed": True, "color": "#64748B"}],
        },
    ]

    results_by_kind: Dict[str, Any] = {}
    all_max_errs: List[float] = []
    all_stat_checks_pass = True

    for spec in plot_specs:
        kind = spec["kind"]
        pnode = {
            "id": "p1", "type": "data_plot", "name": kind, "visible": True, "locked": False,
            "opacity": 1.0, "originMm": [OX, OY], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
            "widthMm": PW_NODE, "heightMm": PH_NODE, "plotKind": kind,
            "title": f"Parity {kind}", "xLabel": "X", "yLabel": "Y",
            "showLegend": False, "showIndividuals": spec.get("showIndividuals", True),
            "showTrend": spec.get("showTrend", False),
            "xRange": spec["xRange"], "yRange": spec["yRange"], "fontSizePt": 7.5,
            "series": spec["series"], "referenceLines": spec["ref_lines"],
        }
        _, paths = render_plot(kind, pnode)
        px, py, pw, ph = extract_plot_rect(paths)

        # Render matching real matplotlib SVG at exact [px, py, pw, ph] physical mm!
        fig = plt.figure(figsize=(W_ART / MM_PER_INCH, H_ART / MM_PER_INCH), dpi=72)
        ax = fig.add_axes([px / W_ART, 1.0 - (py + ph) / H_ART, pw / W_ART, ph / H_ART])
        ax.set_xlim(spec["xRange"][0], spec["xRange"][1])
        ax.set_ylim(spec["yRange"][0], spec["yRange"][1])
        ax.set_axis_off()
        for s in spec["series"]:
            xs = [pt["x"] for pt in s["points"]]
            ys = [pt["y"] for pt in s["points"]]
            if kind == "kaplan_meier":
                in_pts = [(x, y) for x, y in zip(xs, ys) if x <= spec["xRange"][1]]
                ax.step([p[0] for p in in_pts], [p[1] for p in in_pts], where="post", color=s["color"])
            elif kind == "bar_points":
                ax.bar([xs[0]], [float(np.mean(ys))], width=0.4, color=s["color"])
            elif kind == "dose_response":
                by_x: Dict[float, List[float]] = {}
                for x, y in zip(xs, ys):
                    by_x.setdefault(x, []).append(y)
                ax.scatter(sorted(by_x), [float(np.mean(by_x[k])) for k in sorted(by_x)], color=s["color"])
            elif kind == "violin_box":
                ax.boxplot([ys], positions=[xs[0]], widths=0.25)
            else:
                ax.scatter(xs, ys, color=s["color"])
        mpl_svg_path = mpl_dir / f"mpl_{kind}.svg"
        fig.savefig(mpl_svg_path, format="svg")
        plt.close(fig)

        # PARSE THE REAL SAVED MATPLOTLIB SVG (not just ax.transData!)
        mpl_geom = parse_matplotlib_svg_geometry(mpl_svg_path)

        def analytical_to_mm(xd: float, yd: float) -> Tuple[float, float]:
            xr0, xr1 = spec["xRange"]
            yr0, yr1 = spec["yRange"]
            return (px + (xd - xr0) / (xr1 - xr0) * pw), (py + ph - (yd - yr0) / (yr1 - yr0) * ph)

        residuals_vs_mpl_svg: List[float] = []
        residuals_vs_analytical: List[float] = []
        stat_checks: Dict[str, Any] = {}

        # Reference lines check
        ref_paths = [p for p in paths if p["stroke"] in ("#64748B", "RGB(100,116,139)") and p["dasharray"]]
        for rl in spec["ref_lines"]:
            if rl["axis"] == "y":
                _, ey = analytical_to_mm(spec["xRange"][0], rl["value"])
                cands = [abs(p["pts"][0][1] - ey) for p in ref_paths if abs(p["pts"][0][1] - p["pts"][1][1]) < 1e-3]
                if cands:
                    residuals_vs_analytical.append(min(cands))
            elif rl["axis"] == "x":
                ex, _ = analytical_to_mm(rl["value"], spec["yRange"][0])
                cands = [abs(p["pts"][0][0] - ex) for p in ref_paths if abs(p["pts"][0][0] - p["pts"][1][0]) < 1e-3]
                if cands:
                    residuals_vs_analytical.append(min(cands))

        if kind in ("scatter", "volcano", "dot_plot", "dose_response"):
            valid_fills = set()
            for s in spec["series"]:
                valid_fills |= hex_variants(s["color"])
            if kind == "volcano":
                for c in ("#DC2626", "#2563EB", "#D55E00", "#0072B2", "#94A3B8", "#64748B", "#CBD5E1"):
                    valid_fills |= hex_variants(c)
            markers = []
            for p in paths:
                if p["fill"] in valid_fills and p["fill"] != "NONE" and p["fill_opacity"] >= 0.5:
                    x0, y0, x1, y1 = p["bbox"]
                    wb, hb = x1 - x0, y1 - y0
                    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
                    if (px - 2.0 <= cx <= px + pw + 2.0) and (py - 2.0 <= cy <= py + ph + 2.0) and (0.2 <= wb <= 15.0) and (0.2 <= hb <= 15.0):
                        markers.append((cx, cy, wb, hb))
            # Compare FigSmith SVG markers DIRECTLY against parsed matplotlib SVG <use> markers!
            assert mpl_geom["use_markers_mm"], f"Failed to parse <use> markers from real {mpl_svg_path}"
            for mx_m, my_m in mpl_geom["use_markers_mm"]:
                d_min = min(math.hypot(cx - mx_m, cy - my_m) for cx, cy, _, _ in markers)
                residuals_vs_mpl_svg.append(d_min)
            # Also verify analytical coordinates
            if kind == "dose_response":
                by_x_dr: Dict[float, List[float]] = {}
                for pt in spec["series"][0]["points"]:
                    by_x_dr.setdefault(pt["x"], []).append(pt["y"])
                for xv, ylist in sorted(by_x_dr.items()):
                    ex, ey = analytical_to_mm(xv, statistics.fmean(ylist))
                    residuals_vs_analytical.append(min(math.hypot(cx - ex, cy - ey) for cx, cy, _, _ in markers))
                # Verify replicate aggregation: 18 raw points aggregated into 6 concentration means + SD error bars + clipped curve!
                eb_paths = [
                    p for p in paths
                    if len(p["pts"]) == 2 and abs(p["pts"][0][0] - p["pts"][1][0]) < 1e-3
                    and (px + 0.5 < p["pts"][0][0] < px + pw - 0.5)
                    and abs(p["pts"][0][1] - p["pts"][1][1]) >= 0.8
                ]
                # Smooth cubic Bezier curve has 6 dose anchor endpoints spanning [x_min, x_max]
                curve_paths = [
                    p for p in paths
                    if len(p["pts"]) >= 5 and p["stroke"] in hex_variants("#E69F00")
                    and (p["bbox"][2] - p["bbox"][0]) > 20.0
                ]
                curve_clipped = bool(curve_paths) and all(
                    (py - 0.15 <= y <= py + ph + 0.15) for p in curve_paths for _, y in p["pts"]
                )
                stat_checks = {
                    "replicates_aggregated_count": len(markers),
                    "expected_aggregated_doses": 6,
                    "sd_error_bars_found": len(eb_paths),
                    "smooth_curve_clipped_inside_plot_rect": curve_clipped,
                    "pass": (len(markers) == 6) and (len(eb_paths) >= 6) and curve_clipped,
                }
            else:
                for s in spec["series"]:
                    for pt in s["points"]:
                        ex, ey = analytical_to_mm(pt["x"], pt["y"])
                        residuals_vs_analytical.append(min(math.hypot(cx - ex, cy - ey) for cx, cy, _, _ in markers))
                if kind == "dot_plot":
                    # Area-proportional radius scaling: size=1.0 vs size=0.25 -> radius ratio should be sqrt(4) = 2.0 (Lie factor ~1.0)!
                    r_small = [wb * 0.5 for cx, cy, wb, _ in markers if abs(cx - analytical_to_mm(1.0, 1.0)[0]) < 0.3 and abs(cy - analytical_to_mm(1.0, 1.0)[1]) < 0.3]
                    r_large = [wb * 0.5 for cx, cy, wb, _ in markers if abs(cx - analytical_to_mm(4.0, 4.0)[0]) < 0.3 and abs(cy - analytical_to_mm(4.0, 4.0)[1]) < 0.3]
                    ratio = (r_large[0] / r_small[0]) if (r_small and r_large and r_small[0] > 0) else 0.0
                    # Area ratio = ratio^2 vs data ratio = 4.0 -> Lie Factor = (ratio^2) / 4.0
                    area_ratio = ratio * ratio
                    lie_factor = area_ratio / 4.0
                    stat_checks = {
                        "radius_ratio_size1_vs_size025": round(ratio, 4),
                        "expected_sqrt_ratio": 2.0,
                        "area_lie_factor": round(lie_factor, 4),
                        "pass": 0.85 <= lie_factor <= 1.20,
                    }
                elif kind == "scatter":
                    # Verify OLS trend line & translucent 95% t-CI ribbon present!
                    has_ci_band = any(p["fill"] in hex_variants("#0072B2") and p["fill_opacity"] < 0.5 and len(p["pts"]) >= 6 for p in paths)
                    has_trend = any(p["stroke"] in hex_variants("#0072B2") and len(p["pts"]) >= 2 and (p["bbox"][2] - p["bbox"][0]) > 20.0 for p in paths)
                    stat_checks = {"ols_trend_line_present": has_trend, "t95_ci_band_present": has_ci_band, "pass": has_trend and has_ci_band}
                else:
                    stat_checks = {"reference_lines_count": len(ref_paths), "pass": len(ref_paths) >= 3}

        elif kind == "kaplan_meier":
            valid_strokes = hex_variants("#0072B2")
            fs_curve_pts = [pt for p in paths if p["stroke"] in valid_strokes and len(p["pts"]) >= 4 for pt in p["pts"]]
            # Compare against REAL parsed matplotlib step curve path!
            mpl_step = max(mpl_geom["line_paths_mm"], key=len)
            for mx_m, my_m in mpl_step:
                residuals_vs_mpl_svg.append(min(math.hypot(cx - mx_m, cy - my_m) for cx, cy in fs_curve_pts))
            for pt in spec["series"][0]["points"]:
                if pt["x"] <= spec["xRange"][1]:
                    ex, ey = analytical_to_mm(pt["x"], pt["y"])
                    residuals_vs_analytical.append(min(math.hypot(cx - ex, cy - ey) for cx, cy in fs_curve_pts))
            # Check horizon clipping: NO vertex beyond px+pw+0.15 AND NO artificial drop below y=0.40 at x=60!
            _, ey_40 = analytical_to_mm(60.0, 0.40)
            max_x_fs = max(cx for cx, _ in fs_curve_pts)
            max_y_fs = max(cy for _, cy in fs_curve_pts)  # larger SVG y = lower survival!
            no_overflow_x = max_x_fs <= px + pw + 0.15
            no_mortality_cliff = max_y_fs <= ey_40 + 0.25
            # Check broken CI ribbon: translucent blue fill polygons should be >= 2 separate polygons (split around x=35 gap!)
            ci_polys = [p for p in paths if p["fill"] in hex_variants("#0072B2") and p["fill_opacity"] < 0.5 and len(p["pts"]) >= 4]
            stat_checks = {
                "horizon_clipped_no_x_overflow": no_overflow_x,
                "no_artificial_mortality_cliff": no_mortality_cliff,
                "disjoint_ci_ribbon_segments_on_missing_bounds": len(ci_polys),
                "pass": no_overflow_x and no_mortality_cliff and (len(ci_polys) >= 2),
            }

        elif kind == "bar_points":
            # Compare bar centers & tops vs REAL parsed matplotlib SVG bar rects + check SAMPLE SD (n-1) whiskers!
            mpl_bars = [b for b in mpl_geom["rect_bboxes_mm"] if (b[2] - b[0]) > 1.5 and (b[3] - b[1]) > 2.0 and b[0] >= px - 1.0 and b[2] <= px + pw + 1.0]
            assert len(mpl_bars) >= 2, f"Expected >=2 matplotlib SVG bars, found {len(mpl_bars)}"
            sd_errs_mm: List[float] = []
            for s in spec["series"]:
                valid_fills = hex_variants(s["color"])
                ys_s = [pt["y"] for pt in s["points"]]
                mean_y = float(np.mean(ys_s))
                sd_sample = float(np.std(ys_s, ddof=1))  # exact sample SD (n-1) = 12.0!
                xv = s["points"][0]["x"]
                ex, ey = analytical_to_mm(xv, mean_y)
                fs_bars = [p["bbox"] for p in paths if p["fill"] in valid_fills and (p["bbox"][2] - p["bbox"][0]) > 1.5 and (p["bbox"][3] - p["bbox"][1]) > 2.0]
                assert fs_bars, f"No FigSmith bar found for {s['id']}"
                b_fs = min(fs_bars, key=lambda b: math.hypot(((b[0] + b[2]) * 0.5) - ex, b[1] - ey))
                residuals_vs_analytical.append(math.hypot(((b_fs[0] + b_fs[2]) * 0.5) - ex, b_fs[1] - ey))
                # Direct comparison against parsed matplotlib SVG bar bbox!
                b_mpl = min(mpl_bars, key=lambda b: abs(((b[0] + b[2]) * 0.5) - ((b_fs[0] + b_fs[2]) * 0.5)))
                residuals_vs_mpl_svg.append(math.hypot(((b_fs[0] + b_fs[2]) * 0.5) - ((b_mpl[0] + b_mpl[2]) * 0.5), b_fs[1] - b_mpl[1]))
                # Verify sample SD (n-1) error bar vertical line near ex spanning [ey(mean+sd), ey(mean-sd)]!
                _, ey_hi = analytical_to_mm(xv, mean_y + sd_sample)
                _, ey_lo = analytical_to_mm(xv, mean_y - sd_sample)
                eb_cands = [
                    p["bbox"] for p in paths
                    if len(p["pts"]) == 2 and abs(p["pts"][0][0] - p["pts"][1][0]) < 1e-3
                    and abs(p["pts"][0][0] - ex) < 0.5 and (p["bbox"][3] - p["bbox"][1]) > 2.0
                ]
                assert eb_cands, f"No SD error bar found for bar_points {s['id']}"
                eb = min(eb_cands, key=lambda b: abs(b[1] - ey_hi) + abs(b[3] - ey_lo))
                sd_errs_mm.append(max(abs(eb[1] - ey_hi), abs(eb[3] - ey_lo)))
            # Multi-series dodge check: render a 2-series bar_points sharing x=1.0!
            dodge_node = dict(pnode)
            dodge_node["series"] = [
                {"id": "d1", "label": "Ctrl", "color": "#0072B2", "points": [{"x": 1.0, "y": 30.0}, {"x": 1.0, "y": 40.0}]},
                {"id": "d2", "label": "Drug", "color": "#D55E00", "points": [{"x": 1.0, "y": 60.0}, {"x": 1.0, "y": 70.0}]},
            ]
            _, dodge_paths = render_plot("bar_points_dodge", dodge_node)
            b_d1 = [p["bbox"] for p in dodge_paths if p["fill"] in hex_variants("#0072B2") and (p["bbox"][3] - p["bbox"][1]) > 2.0]
            b_d2 = [p["bbox"] for p in dodge_paths if p["fill"] in hex_variants("#D55E00") and (p["bbox"][3] - p["bbox"][1]) > 2.0]
            dodged_ok = bool(b_d1 and b_d2) and ((b_d1[0][2] <= b_d2[0][0] + 0.05) or (b_d2[0][2] <= b_d1[0][0] + 0.05))
            stat_checks = {
                "sample_sd_n_minus_1_whisker_max_err_mm": round(max(sd_errs_mm), 5),
                "multi_series_dodged_non_overlapping": dodged_ok,
                "pass": (max(sd_errs_mm) <= 0.15) and dodged_ok,
            }

        elif kind == "violin_box":
            # Compare Tukey Q25/Q50/Q75 against real matplotlib SVG boxplot lines AND analytical quartiles + clipped KDE check!
            mpl_hlines = [
                (min(p[0] for p in lp), max(p[0] for p in lp), lp[0][1])
                for lp in mpl_geom["line_paths_mm"]
                if len(lp) == 2 and abs(lp[0][1] - lp[1][1]) < 1e-2 and (abs(lp[1][0] - lp[0][0]) > 1.0)
            ]
            for s in spec["series"]:
                ys_s = sorted(pt["y"] for pt in s["points"])
                q25, q50, q75 = float(np.percentile(ys_s, 25)), float(np.percentile(ys_s, 50)), float(np.percentile(ys_s, 75))
                xv = s["points"][0]["x"]
                ex, ey_q75 = analytical_to_mm(xv, q75)
                _, ey_q25 = analytical_to_mm(xv, q25)
                _, ey_q50 = analytical_to_mm(xv, q50)
                box_cands = [
                    p["bbox"] for p in paths
                    if abs(((p["bbox"][0] + p["bbox"][2]) * 0.5) - ex) < 1.5
                    and (p["bbox"][2] - p["bbox"][0]) >= 0.8 and (p["bbox"][3] - p["bbox"][1]) >= 2.0
                    and p["bbox"][1] >= py - 0.5 and p["bbox"][3] <= py + ph + 0.5
                ]
                best_box = min(box_cands, key=lambda b: abs(b[1] - ey_q75) + abs(b[3] - ey_q25))
                residuals_vs_analytical.extend([abs(((best_box[0] + best_box[2]) * 0.5) - ex), abs(best_box[1] - ey_q75), abs(best_box[3] - ey_q25)])
                med_cands = [
                    p["pts"][0][1] for p in paths
                    if len(p["pts"]) == 2 and abs(p["pts"][0][1] - p["pts"][1][1]) < 1e-3
                    and abs(((p["pts"][0][0] + p["pts"][1][0]) * 0.5) - ex) < 1.5
                    and abs(p["pts"][0][0] - p["pts"][1][0]) < 15.0
                ]
                best_med_y = min(med_cands, key=lambda yv: abs(yv - ey_q50))
                residuals_vs_analytical.append(abs(best_med_y - ey_q50))
                # Compare directly against real matplotlib SVG boxplot horizontal segments near ex!
                near_mpl = [y for x0, x1, y in mpl_hlines if abs(((x0 + x1) * 0.5) - ex) < 2.0]
                assert near_mpl, f"No matplotlib SVG boxplot lines parsed near x={ex}"
                residuals_vs_mpl_svg.append(min(abs(best_med_y - ym) for ym in near_mpl))
            # Clipped violin polygon check: every translucent KDE polygon vertex must stay strictly inside [py-0.1, py+ph+0.1]!
            violin_polys = [p for p in paths if p["fill_opacity"] < 0.5 and len(p["pts"]) >= 10]
            clipped_ok = bool(violin_polys) and all((py - 0.15 <= y <= py + ph + 0.15) for p in violin_polys for _, y in p["pts"])
            stat_checks = {"violin_kde_polygons": len(violin_polys), "kde_strictly_clipped_inside_yRange": clipped_ok, "pass": clipped_ok}

        max_err_mpl = max(residuals_vs_mpl_svg)
        max_err_ana = max(residuals_vs_analytical)
        max_err = max(max_err_mpl, max_err_ana)
        all_max_errs.append(max_err)
        stat_ok = bool(stat_checks.get("pass", True))
        all_stat_checks_pass = all_stat_checks_pass and stat_ok
        results_by_kind[kind] = {
            "pass_0_1mm_gate": (max_err <= 0.1) and stat_ok,
            "n_landmarks_vs_real_mpl_svg": len(residuals_vs_mpl_svg),
            "max_error_vs_real_mpl_svg_mm": round(max_err_mpl, 6),
            "max_error_vs_analytical_mm": round(max_err_ana, 6),
            "max_error_mm": round(max_err, 6),
            "rms_error_vs_real_mpl_svg_mm": round(math.sqrt(sum(r * r for r in residuals_vs_mpl_svg) / len(residuals_vs_mpl_svg)), 6),
            "plot_rect_mm": [round(px, 4), round(py, 4), round(pw, 4), round(ph, 4)],
            "statistical_and_clipping_checks": stat_checks,
        }
        log(
            f"  Plot {kind:14s}: mpl_svg_err={max_err_mpl:.5f} mm ana_err={max_err_ana:.5f} mm "
            f"stat_ok={stat_ok} pass={(max_err <= 0.1) and stat_ok}"
        )

    return {
        "variants_tested": len(plot_specs),
        "variants_passed_0_1mm_and_stat_gates": sum(1 for v in results_by_kind.values() if v["pass_0_1mm_gate"]),
        "overall_max_error_mm": round(max(all_max_errs), 6),
        "all_statistical_checks_passed": all_stat_checks_pass,
        "per_kind": results_by_kind,
    }


# ==============================================================================
# PART 3: ParametricProteinNode Structural Geometry Assertions (1CRN, 4OO8, 6VXX)
# ==============================================================================
def pdb_structural_stats(pdb_text: str) -> Dict[str, Any]:
    atoms = hetatms = 0
    chains, ca_res, na_res, h310_res = set(), set(), set(), set()
    na_names = {"A", "C", "G", "U", "DA", "DC", "DG", "DT", "RA", "RC", "RG", "RU", "I", "DI"}
    ca_coords: Dict[Tuple[str, int], Tuple[float, float, float]] = {}
    c_coords: Dict[Tuple[str, int], Tuple[float, float, float]] = {}
    n_coords: Dict[Tuple[str, int], Tuple[float, float, float]] = {}
    for line in pdb_text.splitlines():
        rec = line[:6].strip()
        if rec == "ATOM":
            atoms += 1
            ch = line[21:22].strip()
            resn = line[17:20].strip().upper()
            aname = line[12:16].strip()
            if ch:
                chains.add(ch)
            try:
                rseq = int(line[22:26].strip())
                xyz = (float(line[30:38]), float(line[38:46]), float(line[46:54]))
            except Exception:
                rseq, xyz = None, None
            if aname == "CA" and rseq is not None:
                ca_res.add((ch, line[22:27].strip()))
                ca_coords[(ch, rseq)] = xyz
            elif aname == "C" and rseq is not None:
                c_coords[(ch, rseq)] = xyz
            elif aname == "N" and rseq is not None:
                n_coords[(ch, rseq)] = xyz
            if resn in na_names and aname in ("P", "C4'", "C3'", "O3'"):
                na_res.add((ch, line[22:27].strip()))
        elif rec == "HETATM":
            hetatms += 1
        elif rec == "HELIX":
            try:
                if int(line[38:40].strip()) == 5:
                    ch = line[19:20].strip()
                    s, e = int(line[21:25].strip()), int(line[33:37].strip())
                    for r in range(s, e + 1):
                        h310_res.add((ch, r))
            except Exception:
                pass
    return {
        "atom_records": atoms,
        "hetatm_records": hetatms,
        "ca_residues": len(ca_res),
        "nucleic_acid_residues": len(na_res),
        "pdb_helix_3_10_residues": len(h310_res),
        "chains": sorted(chains),
        "chain_count": len(chains),
        "_ca_coords": ca_coords,
        "_c_coords": c_coords,
        "_n_coords": n_coords,
    }


def cif_helix_3_10_residues(cif_text: str) -> int:
    """Count right-handed 3_10 helix residues (pdbx_PDB_helix_class == 5) in mmCIF _struct_conf."""
    lines = cif_text.splitlines()
    res = set()
    i = 0
    while i < len(lines):
        if lines[i].strip() == "loop_":
            cols = []
            j = i + 1
            while j < len(lines) and lines[j].strip().startswith("_"):
                cols.append(lines[j].strip())
                j += 1
            if cols and cols[0].startswith("_struct_conf."):
                idx_cls = cols.index("_struct_conf.pdbx_PDB_helix_class") if "_struct_conf.pdbx_PDB_helix_class" in cols else -1
                idx_ch = cols.index("_struct_conf.beg_auth_asym_id") if "_struct_conf.beg_auth_asym_id" in cols else cols.index("_struct_conf.beg_label_asym_id")
                idx_beg = cols.index("_struct_conf.beg_auth_seq_id") if "_struct_conf.beg_auth_seq_id" in cols else cols.index("_struct_conf.beg_label_seq_id")
                idx_end = cols.index("_struct_conf.end_auth_seq_id") if "_struct_conf.end_auth_seq_id" in cols else cols.index("_struct_conf.end_label_seq_id")
                if idx_cls >= 0:
                    need = max(idx_cls, idx_ch, idx_beg, idx_end) + 1
                    while j < len(lines) and lines[j].strip() and not lines[j].strip().startswith(("_", "loop_", "#")):
                        toks = lines[j].split()
                        if len(toks) >= need and toks[idx_cls] == "5":
                            try:
                                for r in range(int(toks[idx_beg]), int(toks[idx_end]) + 1):
                                    res.add((toks[idx_ch], r))
                            except Exception:
                                pass
                        j += 1
            i = j
        else:
            i += 1
    return len(res)


def _cross2(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segs_intersect_strict(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float], d: Tuple[float, float]) -> bool:
    c1, c2 = _cross2(a, b, c), _cross2(a, b, d)
    c3, c4 = _cross2(c, d, a), _cross2(c, d, b)
    return (c1 * c2 < -1e-9) and (c3 * c4 < -1e-9)


def analyze_protein_svg_quads(svg_bytes: bytes) -> Dict[str, Any]:
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
    root = etree.fromstring(svg_bytes, parser=parser)
    total_paths = 0
    quads = 0
    concave_strict = 0
    self_crossing = 0
    filled_circles_or_disks = 0
    widths: List[float] = []
    quad_bboxes: List[Tuple[float, float, float, float]] = []
    for el in root.iter():
        if not isinstance(el.tag, str) or etree.QName(el).localname != "path":
            continue
        total_paths += 1
        d = el.get("d", "")
        fill = el.get("fill", "none")
        if fill in ("none", "", None):
            continue
        if "C" in d and d.count("C") >= 4 and "Z" in d:
            filled_circles_or_disks += 1
        toks = re.findall(r"[MLZ]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)
        if len(toks) == 13 and toks[0] == "M" and toks[3] == "L" and toks[6] == "L" and toks[9] == "L" and toks[12] == "Z":
            pts = [
                (float(toks[1]), float(toks[2])),
                (float(toks[4]), float(toks[5])),
                (float(toks[7]), float(toks[8])),
                (float(toks[10]), float(toks[11])),
            ]
            bb = path_bbox(pts)
            # Exclude full-artboard white background rectangle (0,0)-(89,89)
            if fill.lower() in ("#ffffff", "rgb(255,255,255)") and (bb[2] - bb[0]) >= 85.0 and (bb[3] - bb[1]) >= 85.0:
                continue
            quads += 1
            signs = [_cross2(pts[i], pts[(i + 1) % 4], pts[(i + 2) % 4]) for i in range(4)]
            if any(s > 1e-6 for s in signs) and any(s < -1e-6 for s in signs):
                concave_strict += 1
            if _segs_intersect_strict(pts[0], pts[1], pts[2], pts[3]) or _segs_intersect_strict(pts[1], pts[2], pts[3], pts[0]):
                self_crossing += 1
            # Short edge width proxy for ribbon cross-section
            e01 = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
            e12 = math.hypot(pts[2][0] - pts[1][0], pts[2][1] - pts[1][1])
            widths.append(min(e01, e12))
            quad_bboxes.append(path_bbox(pts))
    return {
        "total_paths": total_paths,
        "filled_quads": quads,
        "concave_quads_strict": concave_strict,
        "self_crossing_quads": self_crossing,
        "filled_bezier_disks": filled_circles_or_disks,
        "median_quad_width_mm": round(statistics.median(widths), 4) if widths else 0.0,
        "p90_quad_width_mm": round(sorted(widths)[int(0.9 * len(widths))], 4) if widths else 0.0,
        "_quad_bboxes": quad_bboxes,
    }


def part3_parametric_protein_pdb() -> Dict[str, Any]:
    log("=== PART 3: ParametricProteinNode Structural Geometry Assertions (1CRN, 4OO8, 6VXX) ===")
    ws = OUT_WORK / "protein_pdb"
    ws.mkdir(parents=True, exist_ok=True)
    empty_pack = ws / "_empty_pack"
    empty_pack.mkdir(exist_ok=True)
    styles = ["cartoon_ribbon", "goodsell_silhouette", "backbone_tube", "surface_dots"]
    structures = [
        ("1CRN", "Crambin (46 aa)", "A:TYR29"),
        ("4OO8", "SpCas9-sgRNA-DNA complex (~1,368 aa + 238 nt)", "A:ARG1335"),
        ("6VXX", "SARS-CoV-2 Spike trimer (~3,000+ aa)", "A:ASN501"),
    ]
    results: Dict[str, Any] = {}
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)

    for acc, desc, anchor in structures:
        pdb_path = EXT_ROOT / "pdb" / f"{acc}.pdb"
        cif_path = EXT_ROOT / "pdb" / f"{acc}.cif"
        pdb_text = pdb_path.read_text(errors="replace")
        cif_text = cif_path.read_text(errors="replace")
        raw_stats = pdb_structural_stats(pdb_text)
        cif_310 = cif_helix_3_10_residues(cif_text)
        public_stats = {k: v for k, v in raw_stats.items() if not k.startswith("_")}
        public_stats["mmcif_helix_3_10_residues"] = cif_310
        public_stats["helix_3_10_pdb_mmcif_parity"] = raw_stats["pdb_helix_3_10_residues"] == cif_310

        struct_res: Dict[str, Any] = {
            "description": desc,
            "pdb_bytes": pdb_path.stat().st_size,
            "cif_bytes": cif_path.stat().st_size,
            "structural_stats": public_stats,
            "styles": {},
            "mmcif_cartoon_ribbon": None,
            "structural_geometry_assertions": {},
        }

        def run_one(fmt_tag: str, raw_text: str, style: str, tag_name: str, quat: Optional[List[float]] = None) -> Tuple[Dict[str, Any], Optional[bytes]]:
            q = [1.0, 0.0, 0.0, 0.0] if quat is None else quat
            doc = {
                "schemaVersion": "figsmith-v1.0.0",
                "documentId": f"prot_{acc.lower()}_{tag_name}",
                "title": f"{acc} {style}",
                "journalPreset": "nature-1col",
                "artboard": {"unit": "mm", "widthMm": 89.0, "heightMm": 89.0, "bleedMm": 0.0, "backgroundHex": "#FFFFFF"},
                "theme": {"paletteId": "okabe-ito", "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"], "stroke": "#111827"},
                "captionPanelRefs": [],
                "layers": [{"id": "main", "name": "Main", "visible": True, "locked": False, "roots": ["prot1"]}],
                "attribution": {},
                "provenance": {},
                "nodes": {
                    "prot1": {
                        "id": "prot1", "type": "parametric_protein", "name": acc, "visible": True, "locked": False,
                        "opacity": 1.0, "originMm": [4.5, 4.5], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                        "widthMm": 80.0, "heightMm": 80.0, "pdbOrCif": raw_text, "format": fmt_tag,
                        "renderStyle": style,
                        "colorMode": "secondary_structure" if style != "goodsell_silhouette" else "chain",
                        "cameraQuat": q, "zoom": 1.0, "pinnedResidues": [anchor],
                    }
                },
            }
            sc_path = ws / f"{acc}_{tag_name}.figsmith"
            svg_path = ws / f"{acc}_{tag_name}.svg"
            sc_path.write_text(json.dumps(doc))
            t0 = time.perf_counter()
            proc = subprocess.run(
                [str(FIGSMITH_BIN), "--workspace", str(ws), "--pack", str(empty_pack), "export", str(sc_path), "--out", str(svg_path), "--format", "svg", "--allow-warnings", "--json"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120,
            )
            dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            sc_path.unlink(missing_ok=True)
            if proc.returncode != 0 or not svg_path.exists():
                return {"ok": False, "returncode": proc.returncode, "latency_ms": dt_ms, "error": (proc.stderr or proc.stdout).strip()[:300]}, None
            svg_b = svg_path.read_bytes()
            xml_ok = True
            placeholder_detected = False
            path_count = 0
            try:
                root = etree.fromstring(svg_b, parser=parser)
                for el in root.iter():
                    if isinstance(el.tag, str) and etree.QName(el).localname == "path":
                        path_count += 1
                    if isinstance(el.tag, str) and etree.QName(el).localname == "text" and "unavailable" in (el.text or "").lower():
                        placeholder_detected = True
            except Exception:
                xml_ok = False
            rec = {
                "ok": xml_ok and (path_count >= 10) and (not placeholder_detected),
                "xml_valid": xml_ok,
                "placeholder_fallback": placeholder_detected or (path_count < 10),
                "latency_ms": dt_ms,
                "svg_bytes": len(svg_b),
                "path_count": path_count,
            }
            return rec, svg_b

        svg_cache: Dict[str, bytes] = {}
        for style in styles:
            r, sb = run_one("pdb", pdb_text, style, f"pdb_{style}")
            struct_res["styles"][style] = r
            if sb is not None:
                svg_cache[style] = sb
            log(f"  Protein {acc} ({style:20s}): ok={r['ok']} paths={r.get('path_count',0):6d} svg={r.get('svg_bytes',0):8d}B dt={r['latency_ms']:.1f}ms")

        r_cif, sb_cif = run_one("mmcif", cif_text, "cartoon_ribbon", "cif_cartoon_ribbon")
        struct_res["mmcif_cartoon_ribbon"] = r_cif
        if sb_cif is not None:
            svg_cache["cif_cartoon_ribbon"] = sb_cif
        log(f"  Protein {acc} (mmCIF cartoon_ribbon): ok={r_cif['ok']} paths={r_cif.get('path_count',0):6d} dt={r_cif['latency_ms']:.1f}ms")

        # Real structural geometry assertions per PDB accession!
        qa_pdb = analyze_protein_svg_quads(svg_cache["cartoon_ribbon"])
        qa_cif = analyze_protein_svg_quads(svg_cache["cif_cartoon_ribbon"])
        if acc == "1CRN":
            # Render 90-deg rotated orthogonal view to check face-on vs edge-on beta-strand width projection
            _, sb_rot90 = run_one("pdb", pdb_text, "cartoon_ribbon", "pdb_rot90", quat=[0.7071, 0.0, 0.7071, 0.0])
            qa_rot90 = analyze_protein_svg_quads(sb_rot90) if sb_rot90 else {}
            w_ratio = round(qa_pdb["p90_quad_width_mm"] / max(1e-6, qa_rot90.get("median_quad_width_mm", 1.0)), 4)
            passed_geom = (
                qa_pdb["filled_quads"] > 100
                and qa_pdb["concave_quads_strict"] == 0
                and qa_pdb["self_crossing_quads"] == 0
                and qa_rot90.get("self_crossing_quads", 1) == 0
                and (1.0 <= w_ratio <= 4.0)
            )
            struct_res["structural_geometry_assertions"] = {
                "pass": passed_geom,
                "canonical_filled_quads": qa_pdb["filled_quads"],
                "concave_quads": qa_pdb["concave_quads_strict"],
                "self_crossing_quads": qa_pdb["self_crossing_quads"],
                "ortho_rot90_self_crossing_quads": qa_rot90.get("self_crossing_quads"),
                "face_on_p90_width_mm": qa_pdb["p90_quad_width_mm"],
                "edge_on_median_width_mm": qa_rot90.get("median_quad_width_mm"),
                "face_to_edge_width_ratio": w_ratio,
                "pdb_vs_mmcif_quad_parity": qa_pdb["filled_quads"] == qa_cif["filled_quads"],
            }
        elif acc == "4OO8":
            # Verify nucleic acid chains B, C, E, F actually render by comparing full complex vs protein-only!
            prot_only_pdb = "\n".join(
                l for l in pdb_text.splitlines() if not (l.startswith("ATOM") and l[21:22] in ("B", "C", "E", "F"))
            )
            _, sb_prot_only = run_one("pdb", prot_only_pdb, "cartoon_ribbon", "pdb_prot_only")
            qa_prot_only = analyze_protein_svg_quads(sb_prot_only) if sb_prot_only else {"filled_quads": 0}
            delta_na_quads = qa_pdb["filled_quads"] - qa_prot_only["filled_quads"]
            gs_qa = analyze_protein_svg_quads(svg_cache["goodsell_silhouette"])
            passed_geom = (
                raw_stats["nucleic_acid_residues"] == 238
                and delta_na_quads > 1000
                and raw_stats["pdb_helix_3_10_residues"] == 75
                and cif_310 == 75
                and qa_pdb["filled_quads"] == qa_cif["filled_quads"]
                and gs_qa["filled_bezier_disks"] < 9500
            )
            struct_res["structural_geometry_assertions"] = {
                "pass": passed_geom,
                "nucleic_acid_nucleotides_BCEF": raw_stats["nucleic_acid_residues"],
                "full_complex_quads": qa_pdb["filled_quads"],
                "protein_only_quads": qa_prot_only["filled_quads"],
                "nucleic_acid_ribbon_quads_added": delta_na_quads,
                "helix_3_10_pdb_count": raw_stats["pdb_helix_3_10_residues"],
                "helix_3_10_mmcif_count": cif_310,
                "helix_3_10_parity_75_75": (raw_stats["pdb_helix_3_10_residues"] == 75 and cif_310 == 75),
                "pdb_vs_mmcif_quad_parity": qa_pdb["filled_quads"] == qa_cif["filled_quads"],
                "goodsell_culled_disk_count": gs_qa["filled_bezier_disks"],
            }
        elif acc == "6VXX":
            # Verify 66/66 3_10 helix PDB==mmCIF parity AND missing LYS444->GLY447 RBM loop break!
            c444 = raw_stats["_c_coords"].get(("A", 444))
            n447 = raw_stats["_n_coords"].get(("A", 447))
            cn_gap_angstrom = round(math.dist(c444, n447), 3) if (c444 and n447) else None
            # Also verify via protein-only chain-A mini snippet around 440..452 that 444->447 produces 2 disjoint segments!
            mini_loop_lines = [
                l for l in pdb_text.splitlines()
                if l.startswith("ATOM") and l[21:22] == "A" and 440 <= int(l[22:26].strip()) <= 452
            ] + ["END"]
            _, sb_loop = run_one("pdb", "\n".join(mini_loop_lines), "cartoon_ribbon", "pdb_loop444")
            qa_loop = analyze_protein_svg_quads(sb_loop) if sb_loop else {"filled_quads": 0, "_quad_bboxes": []}
            # Check gap between the two fragment x-extents or connected bbox components in 2D!
            bbs = qa_loop.get("_quad_bboxes", [])
            # Group touching/overlapping quad bboxes into connected components (excluding artboard bg); a clean break yields >= 2 components!
            adj = [set() for _ in range(len(bbs))]
            for a_i in range(len(bbs)):
                ax0, ay0, ax1, ay1 = bbs[a_i]
                for b_i in range(a_i + 1, len(bbs)):
                    bx0, by0, bx1, by1 = bbs[b_i]
                    if (ax0 <= bx1 + 0.5 and bx0 <= ax1 + 0.5) and (ay0 <= by1 + 0.5 and by0 <= ay1 + 0.5):
                        adj[a_i].add(b_i)
                        adj[b_i].add(a_i)
            seen_cc: set = set()
            n_cc = 0
            for idx_cc in range(len(bbs)):
                if idx_cc not in seen_cc:
                    n_cc += 1
                    stack = [idx_cc]
                    while stack:
                        cur = stack.pop()
                        if cur not in seen_cc:
                            seen_cc.add(cur)
                            stack.extend(adj[cur] - seen_cc)
            passed_geom = (
                raw_stats["pdb_helix_3_10_residues"] == 66
                and cif_310 == 66
                and qa_pdb["filled_quads"] == qa_cif["filled_quads"]
                and (cn_gap_angstrom is not None and cn_gap_angstrom > 3.5)
                and (n_cc >= 2)
            )
            struct_res["structural_geometry_assertions"] = {
                "pass": passed_geom,
                "helix_3_10_pdb_count": raw_stats["pdb_helix_3_10_residues"],
                "helix_3_10_mmcif_count": cif_310,
                "helix_3_10_parity_66_66": (raw_stats["pdb_helix_3_10_residues"] == 66 and cif_310 == 66),
                "pdb_vs_mmcif_quad_parity": qa_pdb["filled_quads"] == qa_cif["filled_quads"],
                "lys444_to_gly447_cn_gap_angstrom": cn_gap_angstrom,
                "res440_452_disjoint_ribbon_components": n_cc,
                "lys444_gly447_clean_loop_break_verified": n_cc >= 2,
            }
        log(f"  Protein {acc} structural assertions: {struct_res['structural_geometry_assertions']}")
        results[acc] = struct_res

    return results


# ==============================================================================
# PART 4: WorkspaceDuplicationScanner (FIG-013) D4 + Inverted + Blue DAPI + Western Blots
# ==============================================================================
def synth_western_blot_im(seed: int, size: int = 360, invert: bool = False) -> Image.Image:
    r = np.random.default_rng(seed)
    arr = np.full((size, size, 3), 236, dtype=np.uint8)
    arr = np.clip(arr.astype(np.int16) + r.integers(-5, 6, size=arr.shape), 0, 255).astype(np.uint8)
    im = Image.fromarray(arr)
    dr = ImageDraw.Draw(im)
    for lane in range(6):
        lx = 26 + lane * 54
        for _ in range(int(r.integers(2, 6))):
            by = int(r.integers(28, size - 42))
            bh = int(r.integers(10, 24))
            val = int(r.integers(14, 98))
            dr.rounded_rectangle([lx, by, lx + 34, by + bh], radius=4, fill=(val, val, val))
    return Image.fromarray(255 - np.asarray(im)) if invert else im


def synth_sparse_blue_dapi_im(seed: int, size: int = 360) -> Image.Image:
    r = np.random.default_rng(seed)
    im = Image.fromarray(np.zeros((size, size, 3), dtype=np.uint8))
    dr = ImageDraw.Draw(im)
    for _ in range(20):
        cx, cy = int(r.integers(26, size - 26)), int(r.integers(26, size - 26))
        rad = int(r.integers(8, 16))
        dr.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(0, 0, int(r.integers(180, 255))))
    return im


def analytical_32x32_d4_abs_ncc(im_a: Image.Image, im_b: Image.Image) -> float:
    """32x32 luminance zero-mean unit-norm |NCC| across D4 (matches post-fix signed magnitude check)."""
    def fp(im: Image.Image) -> np.ndarray:
        arr = np.asarray(im.convert("RGB"), dtype=np.float64)
        h, w, _ = arr.shape
        lum = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
        grid = np.zeros((32, 32), dtype=np.float64)
        for gy in range(32):
            y0, y1 = gy * h // 32, min(h, max(gy * h // 32 + 1, (gy + 1) * h // 32))
            for gx in range(32):
                x0, x1 = gx * w // 32, min(w, max(gx * w // 32 + 1, (gx + 1) * w // 32))
                grid[gy, gx] = lum[y0:y1, x0:x1].mean()
        grid -= grid.mean()
        nrm = np.linalg.norm(grid)
        return grid / nrm if nrm > 0 else grid

    fa, fb = fp(im_a), fp(im_b)
    best = 0.0
    for flip in (False, True):
        b0 = np.fliplr(fb) if flip else fb
        for rot in range(4):
            dot = abs(float(np.sum(fa * np.rot90(b0, k=rot))))
            if dot > best:
                best = dot
    return round(best, 6)


def part4_fig013_duplication_sensitivity() -> Dict[str, Any]:
    log("=== PART 4: WorkspaceDuplicationScanner (FIG-013) D4 + Adversarial + Western Blot FP Suite ===")
    ws = OUT_WORK / "fig013_ws"
    if ws.exists():
        shutil.rmtree(ws)
    ws.mkdir(parents=True, exist_ok=True)
    empty_pack = ws / "_empty_pack"
    empty_pack.mkdir(exist_ok=True)

    src_a_full = Image.open(EXT_ROOT / "microscopy" / "fluorescence_cell_alt.png").convert("RGB")
    side = min(src_a_full.width, src_a_full.height)
    base_im = src_a_full.crop(((src_a_full.width - side) // 2, (src_a_full.height - side) // 2, (src_a_full.width + side) // 2, (src_a_full.height + side) // 2))

    neg_full = Image.open(EXT_ROOT / "microscopy" / "fluorescence_cell_nih.png").convert("RGB")
    nside = min(neg_full.width, neg_full.height)
    neg_im = neg_full.crop(((neg_full.width - nside) // 2, (neg_full.height - nside) // 2, (neg_full.width + nside) // 2, (neg_full.height + nside) // 2)).resize((side, side))

    def im_to_png_bytes(im: Image.Image) -> bytes:
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return buf.getvalue()

    def run_audit_case(
        case_id: str,
        panels_spec: List[Tuple[str, Image.Image, str, str, Optional[Dict[str, float]], Optional[Dict[str, Any]]]],
    ) -> Dict[str, Any]:
        provenance, nodes, roots = {}, {}, []
        for idx, (pid_n, im_obj, rel_f, modality, crop_rect, zoom_src) in enumerate(panels_spec):
            b = im_to_png_bytes(im_obj)
            sh, px = cache_media_in_ws(ws, rel_f, b)
            x_off = 5.0 + idx * 88.0
            provenance[pid_n] = {
                "selector": {"app": "local", "file": rel_f, "key": pid_n, "kind": "panel"},
                "render": {"dpi": 300, "format": "png", "widthMm": 80.0, "heightMm": 80.0, "preset": "nature-2col"},
                "history": [{
                    "appVersion": "1.0.0", "audit": [], "modality": modality, "sourceSha256": sh,
                    "rawInputSha256s": [sh], "reproScriptSha256": None,
                    "media": {"mime": "image/png", "sha256": sh, "bytes": len(b), "nativePx": [px[0], px[1]], "umPerPx": 0.25 if modality == "fluorescence" else None, "embeddedBarVerified": True},
                }],
            }
            nd: Dict[str, Any] = {
                "id": pid_n, "type": "linked_panel", "name": pid_n, "visible": True, "locked": False,
                "opacity": 1.0, "originMm": [x_off, 10.0], "rotationDeg": 0.0, "scale": 1.0, "creditIds": [],
                "sourceId": pid_n, "widthMm": 80.0, "heightMm": 80.0,
            }
            if crop_rect is not None:
                nd["cropRect"] = crop_rect
            if zoom_src is not None:
                nd["zoomSource"] = zoom_src
            nodes[pid_n] = nd
            roots.append(pid_n)

        doc = {
            "schemaVersion": "figsmith-v1.0.0", "documentId": f"fig013_{case_id}", "title": f"FIG-013 {case_id}",
            "journalPreset": "nature-2col",
            "artboard": {"unit": "mm", "widthMm": 183.0, "heightMm": 100.0, "bleedMm": 0.0, "backgroundHex": "#FFFFFF"},
            "theme": {"paletteId": "okabe-ito", "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"], "stroke": "#111827"},
            "captionPanelRefs": [],
            "layers": [{"id": "main", "name": "Main", "visible": True, "locked": False, "roots": roots}],
            "attribution": {}, "provenance": provenance, "nodes": nodes,
        }
        sc_path = ws / f"case_{case_id}.figsmith"
        sc_path.write_text(json.dumps(doc))
        t0 = time.perf_counter()
        proc = subprocess.run(
            [str(FIGSMITH_BIN), "--workspace", str(ws), "--pack", str(empty_pack), "audit", str(sc_path), "--json"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        rep = json.loads(proc.stdout)
        fig13_errors = [e for e in rep.get("errors", []) if e.get("rule") == "FIG-013"]
        fig13_warns = [w for w in rep.get("warnings", []) if w.get("rule") == "FIG-013"]
        fig13_info = [i for i in rep.get("info", []) if i.get("rule") == "FIG-013"]
        fig13_all = fig13_errors + fig13_warns
        scores = [m.get("value") for f in fig13_all for m in f.get("metrics", []) if m.get("name") == "score"]
        scope_info = any(i.get("code") == "SCOPE_CROSS_PANEL_ONLY" for i in fig13_info + fig13_warns)
        return {
            "detected_fig013_any": len(fig13_all) > 0,
            "detected_fig013_error": len(fig13_errors) > 0,
            "detected_fig013_warning": len(fig13_warns) > 0,
            "fig013_severities": [f.get("severity") for f in fig13_all],
            "fig013_codes": [f.get("code") for f in fig13_all],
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
            cid = f"d4_{flip_name}_{deg}"
            r = run_audit_case(cid, [("panel_a", base_im, "img/panel_a.png", "fluorescence", None, None), ("panel_b", im_t, f"img/{cid}.png", "fluorescence", None, None)])
            r["transform"] = f"{flip_name}_rot{deg}"
            r["analytical_32x32_d4_abs_ncc"] = analytical_32x32_d4_abs_ncc(base_im, im_t)
            d4_results.append(r)
            log(f"  FIG-013 D4 {r['transform']:16s}: detected={r['detected_fig013_any']} ({r['fig013_severities']}) score={r['reported_score']}")

    # 2. Post-fix adversarial suite: inverted blot (255-I), sparse blue DAPI, zoom spoof, & 10 independent Western blots!
    blot_a = synth_western_blot_im(8001, 360, invert=False)
    blot_a_inv = synth_western_blot_im(8001, 360, invert=True)
    inv_res = run_audit_case("inverted_western_blot", [("panel_a", blot_a, "img/blot_a.png", "blot", None, None), ("panel_b", blot_a_inv, "img/blot_a_inv.png", "blot", None, None)])

    dapi_a = synth_sparse_blue_dapi_im(8002, 360)
    dapi_b = dapi_a.transpose(Image.Transpose.ROTATE_90)
    dapi_res = run_audit_case("sparse_blue_dapi_rot90", [("panel_a", dapi_a, "img/dapi_a.png", "other", None, None), ("panel_b", dapi_b, "img/dapi_b.png", "other", None, None)])

    spoof_rect = {"x": 0.0, "y": 0.0, "w": 0.999998, "h": 0.999998}
    spoof_res = run_audit_case("zoom_spoof_crop999998", [
        ("panel_a", blot_a, "img/blot_a.png", "blot", None, None),
        ("panel_b", blot_a, "img/blot_a.png", "blot", spoof_rect, {"panelId": "panel_a", "rectNorm": spoof_rect}),
    ])

    indep_blot_cases = []
    for k in range(10):
        ba = synth_western_blot_im(8100 + 2 * k, 360, invert=False)
        bb = synth_western_blot_im(8100 + 2 * k + 1, 360, invert=False)
        rb = run_audit_case(f"indep_blot_{k}", [("panel_a", ba, f"img/ib_{k}_a.png", "blot", None, None), ("panel_b", bb, f"img/ib_{k}_b.png", "blot", None, None)])
        indep_blot_cases.append(rb)
    indep_blot_fp = sum(1 for r in indep_blot_cases if r["detected_fig013_any"])
    indep_blot_blocked = sum(1 for r in indep_blot_cases if r["detected_fig013_error"])
    log(
        f"  FIG-013 Adversarial: inverted_blot={inv_res['detected_fig013_any']} sparse_dapi={dapi_res['detected_fig013_any']} "
        f"zoom_spoof={spoof_res['detected_fig013_any']} indep_blots_fp={indep_blot_fp}/10 (blocked={indep_blot_blocked}/10)"
    )

    # 3. Crop-overlap sweep (100%..25%)
    fractions = [1.00, 0.90, 0.75, 0.60, 0.50, 0.40, 0.33, 0.25]
    crop_results = []
    for frac in fractions:
        sc_lin = max(32, int(round(side * frac)))
        im_center = base_im.crop(((side - sc_lin) // 2, (side - sc_lin) // 2, (side + sc_lin) // 2, (side + sc_lin) // 2))
        rc = run_audit_case(f"crop_lin_{int(round(frac*100))}", [("panel_a", base_im, "img/panel_a.png", "fluorescence", None, None), ("panel_b", im_center, f"img/crop_lin_{int(round(frac*100))}.png", "fluorescence", None, None)])
        rc["linear_fraction"] = frac
        rc["area_overlap_fraction"] = round(frac * frac, 4)
        rc["analytical_32x32_d4_abs_ncc"] = analytical_32x32_d4_abs_ncc(base_im, im_center)

        sc_area = max(32, int(round(side * math.sqrt(frac))))
        im_area = base_im.crop(((side - sc_area) // 2, (side - sc_area) // 2, (side + sc_area) // 2, (side + sc_area) // 2))
        ra = run_audit_case(f"crop_area_{int(round(frac*100))}", [("panel_a", base_im, "img/panel_a.png", "fluorescence", None, None), ("panel_b", im_area, f"img/crop_area_{int(round(frac*100))}.png", "fluorescence", None, None)])
        ra["linear_fraction"] = round(math.sqrt(frac), 4)
        ra["area_overlap_fraction"] = frac
        ra["analytical_32x32_d4_abs_ncc"] = analytical_32x32_d4_abs_ncc(base_im, im_area)

        crop_results.append({"requested_fraction_pct": int(round(frac * 100)), "by_area_overlap": ra, "by_linear_side": rc})

    # 4. Unrelated NIH microscopy negative control
    neg_res = run_audit_case("negative_unrelated", [("panel_a", base_im, "img/panel_a.png", "fluorescence", None, None), ("panel_b", neg_im, "img/neg_unrelated.png", "fluorescence", None, None)])
    neg_res["analytical_32x32_d4_abs_ncc"] = analytical_32x32_d4_abs_ncc(base_im, neg_im)

    # 5. Intra-panel spliced copy control (SCOPE_CROSS_PANEL_ONLY boundary)
    spliced_im = base_im.copy()
    patch_sz = side // 4
    spliced_im.paste(base_im.crop((16, 16, 16 + patch_sz, 16 + patch_sz)), (side - patch_sz - 16, side - patch_sz - 16))
    intra_single = run_audit_case("intra_single", [("panel_a", spliced_im, "img/intra_spliced.png", "fluorescence", None, None)])
    intra_paired = run_audit_case("intra_paired", [("panel_a", spliced_im, "img/intra_spliced.png", "fluorescence", None, None), ("panel_b", neg_im, "img/neg_unrelated.png", "fluorescence", None, None)])

    return {
        "scanner_implementation": {
            "source_file": "crates/figsmith-cli/src/engine.rs::WorkspaceDuplicationScanner",
            "algorithm": "Exact SHA-256 + 32x32 per-channel variance-normalized grid (max(std_r,std_g,std_b,std_luma)>=2.0) + doubly-centered 2D Laplacian residual gating + signed D4 dihedral |NCC| >= 0.96 (Error for exact/near-1.0, Warning for cross-file heuristic matches)",
            "supports_intra_panel_seam_detection": False,
            "tile_size_px": [side, side],
        },
        "d4_dihedral_sweep": {
            "total": len(d4_results),
            "detected": sum(1 for r in d4_results if r["detected_fig013_any"]),
            "detection_rate": round(sum(1 for r in d4_results if r["detected_fig013_any"]) / len(d4_results), 4),
            "cases": d4_results,
        },
        "adversarial_duplication_and_fp_controls": {
            "inverted_western_blot_255_minus_I": inv_res,
            "sparse_blue_dapi_rot90": dapi_res,
            "zoom_spoof_crop999998": spoof_res,
            "independent_western_blots_10_pairs": {
                "pairs_tested": len(indep_blot_cases),
                "false_positive_any_count": indep_blot_fp,
                "false_positive_error_blocking_count": indep_blot_blocked,
                "false_positive_rate": round(indep_blot_fp / len(indep_blot_cases), 4),
            },
            "all_adversarial_gates_passed": (
                inv_res["detected_fig013_any"]
                and dapi_res["detected_fig013_any"]
                and spoof_res["detected_fig013_any"]
                and indep_blot_fp == 0
            ),
        },
        "crop_overlap_sweep": {
            "fractions_pct": [int(round(f * 100)) for f in fractions],
            "area_overlap_detected_count": sum(1 for c in crop_results if c["by_area_overlap"]["detected_fig013_any"]),
            "linear_side_detected_count": sum(1 for c in crop_results if c["by_linear_side"]["detected_fig013_any"]),
            "cases": crop_results,
        },
        "negative_control_unrelated_microscopy": neg_res,
        "intra_panel_splice_control": {
            "description": "25% linear (6.25% area) tile duplicated within the same microscopy panel to verify honest SCOPE_CROSS_PANEL_ONLY boundary.",
            "single_panel_audit": intra_single,
            "paired_with_unrelated_panel_b": intra_paired,
            "honest_boundary_verified": (
                (not intra_single["detected_fig013_any"])
                and intra_single["scope_cross_panel_only_emitted"]
                and (not intra_paired["detected_fig013_any"])
                and intra_paired["scope_cross_panel_only_emitted"]
            ),
        },
    }


def main() -> int:
    global FIGSMITH_BIN, EXT_ROOT, OUT_WORK, OUT_JSON
    global PDFINFO_BIN, PDFFONTS_BIN, PDFTOTEXT_BIN, PDFTOPPM_BIN

    parser = argparse.ArgumentParser(description="External Export Roundtrip (16 Presets x 8 Formats) + V4 Engine Benchmarks")
    parser.add_argument("--binary", default=None, help="Path to figsmith binary (default: $FIGSMITH_BIN or repo target)")
    parser.add_argument("--paper-data-dir", default=os.environ.get("PAPER_DATA_DIR"), help="Base directory containing external/{microscopy,pdb}")
    parser.add_argument("--scratch-dir", default=None, help="Temporary output workspace outside Git")
    parser.add_argument("--out", default=str(REPO_ROOT / "paper" / "data" / "export_roundtrip.json"))
    args = parser.parse_args()

    FIGSMITH_BIN = resolve_figsmith_bin(args.binary)
    if args.paper_data_dir:
        EXT_ROOT = Path(args.paper_data_dir).resolve() / "external"
    else:
        EXT_ROOT = (REPO_ROOT / "external").resolve()
    OUT_WORK = Path(args.scratch_dir).resolve() if args.scratch_dir else (Path(tempfile.gettempdir()) / "figsmith_export_out").resolve()
    OUT_JSON = Path(args.out).resolve()

    PDFINFO_BIN = resolve_tool("pdfinfo")
    PDFFONTS_BIN = resolve_tool("pdffonts")
    PDFTOTEXT_BIN = resolve_tool("pdftotext")
    PDFTOPPM_BIN = resolve_tool("pdftoppm")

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

    p1_ok = (p1["total_failed"] == 0) and bool(p1["plos_pace_highres_dpi_stepdown_test"].get("pass"))
    p2_ok = (p2["variants_passed_0_1mm_and_stat_gates"] == p2["variants_tested"]) and p2["all_statistical_checks_passed"]
    p3_ok = all(
        all(sr["ok"] for sr in v["styles"].values())
        and v["mmcif_cartoon_ribbon"]["ok"]
        and bool(v["structural_geometry_assertions"].get("pass"))
        for v in p3.values()
    )
    p4_ok = (
        p4["d4_dihedral_sweep"]["detected"] == p4["d4_dihedral_sweep"]["total"]
        and p4["adversarial_duplication_and_fp_controls"]["all_adversarial_gates_passed"]
        and (not p4["negative_control_unrelated_microscopy"]["detected_fig013_any"])
        and p4["intra_panel_splice_control"]["honest_boundary_verified"]
    )
    all_gates_passed = p1_ok and p2_ok and p3_ok and p4_ok

    report = {
        "schema_version": "figsmith.paper_export_roundtrip_v4.v2",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_runtime_s": round(time.perf_counter() - t_all, 2),
        "all_gates_passed": all_gates_passed,
        "gate_summary": {
            "part1_export_16_presets_and_plos_stepdown": p1_ok,
            "part2_data_plot_real_mpl_svg_and_biostats": p2_ok,
            "part3_protein_structural_geometry": p3_ok,
            "part4_fig013_duplication_and_fp_controls": p4_ok,
        },
        "git_provenance": git_provenance(),
        "environment": {
            "figsmith_binary": str(FIGSMITH_BIN),
            "figsmith_binary_sha256": file_sha256(FIGSMITH_BIN),
            "figsmith_info": figsmith_info,
            "inkscape_cli_available": inkscape_avail,
            "poppler_version": pdfinfo_ver,
            "ghostscript_bin": gs_bin,
            "ghostscript_version": gs_ver,
            "python_packages": {
                "matplotlib": matplotlib.__version__,
                "numpy": np.__version__,
                "PIL": Image.__version__,
                "lxml": etree.__version__,
                "pypdf": pypdf.__version__,
                "python-pptx": pptx.__version__,
            },
        },
        "export_roundtrip_16_presets": p1,
        "data_bound_plot_coordinate_parity": p2,
        "parametric_protein_rcsb_pdb": p3,
        "workspace_duplication_fig013": p4,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n")
    log(
        f"DONE! Wrote {OUT_JSON} ({OUT_JSON.stat().st_size:,} bytes) in {report['total_runtime_s']}s "
        f"| all_gates_passed={all_gates_passed} ({report['gate_summary']})"
    )
    return 0 if all_gates_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
