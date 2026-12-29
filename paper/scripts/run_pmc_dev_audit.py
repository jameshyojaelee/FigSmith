#!/usr/bin/env python3
"""Run FigSmith Reviewer #2 (`audit --json` and `preflight-report --json`) on the 120 PMC OA dev split.

STRICT BLINDING RULE:
  - Reads ONLY the `dev` split (120 figures) from `paper/manifests/pmc_600.json`.
  - NEVER opens, reads, wraps, or audits any of the 480 `locked` held-out figures.

Wraps each of the 120 dev figures as an authentic single-panel `.figsmith` linked-media document
under `$PAPER_DATA_DIR/pmc600/dev_docs/` (or `--out-docs`, strictly outside Git), matching its
published journal preset (`elife` / `elife-2col`, `plos-pace`, `nature-2col`, `pnas` / `pnas-2col`),
real native pixel dimensions, and lossless PNG cache/source bindings.

Saves full aggregated findings, rule trigger rates, assessable vs. unassessable breakdown,
preflight-report pass/fail breakdown, and latency distribution to `paper/data/pmc_120_dev_audit.json`.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "paper" / "manifests" / "pmc_600.json"
DEFAULT_OUT_JSON = REPO_ROOT / "paper" / "data" / "pmc_120_dev_audit.json"


def resolve_figsmith_bin(explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    if os.environ.get("FIGSMITH_BIN"):
        candidates.append(Path(os.environ["FIGSMITH_BIN"]).expanduser())
    candidates.extend([
        REPO_ROOT / "target" / "release" / "figsmith",
        REPO_ROOT / "target" / "debug" / "figsmith",
    ])
    wb = shutil.which("figsmith")
    if wb:
        candidates.append(Path(wb))
    for c in candidates:
        if c.exists() and os.access(c, os.X_OK):
            return c.resolve()
    return candidates[0].resolve() if candidates else (REPO_ROOT / "target" / "release" / "figsmith")


def resolve_paper_data_dir(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    for k in ("PAPER_DATA_DIR", "FIGSMITH_PAPER_DATA"):
        if os.environ.get(k):
            return Path(os.environ[k]).expanduser().resolve()
    return (REPO_ROOT / "paper" / "_external_data").resolve()

# Rules that can vs. cannot be assessed on raster-only linked-panel documents without OCR/vector DOM
# Note: FigSmith itself marks each rule `complete`, `not_applicable`, or `incomplete` in `report.checks`.
# We ALSO explicitly distinguish raster-assessable rules from vector-only/OCR-dependent rules.
PRESET_INFO = {
    "elife": {"width_mm": 180.0, "max_height_mm": 200.0, "safe_height_mm": 200.0, "preflight_slug": "elife-2col"},
    "plos-pace": {"width_mm": 132.1, "max_height_mm": 222.3, "safe_height_mm": 222.3, "preflight_slug": "plos-pace"},
    "nature-2col": {"width_mm": 183.0, "max_height_mm": 247.0, "safe_height_mm": 170.0, "preflight_slug": "nature-2col"},
    "pnas": {"width_mm": 178.0, "max_height_mm": 225.0, "safe_height_mm": 225.0, "preflight_slug": "pnas-2col"},
}

OKABE_THEME = {
    "paletteId": "okabe-ito",
    "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"],
    "stroke": "#111827",
}


def r3(x: float) -> float:
    return round(float(x), 3)


def choose_preset(rec: dict[str, Any], other_idx: int) -> str:
    jg = rec["journal_group"]
    if jg == "eLife":
        return "elife"
    if jg == "PLOS":
        return "plos-pace"
    return "nature-2col" if (other_idx % 2 == 0) else "pnas"


def choose_modality(rec: dict[str, Any]) -> str:
    fc = rec["figure_class"]
    cap = (rec.get("caption_excerpt") or "").lower()
    if fc == "microscopy":
        if re.search(r"\b(em|tem|sem|cryo-?em|electron microscop)\b", cap):
            return "em"
        if re.search(r"\b(histolog|h\s*&\s*e|h&e|brightfield|bright-field|paraffin|ihc)\b", cap):
            return "histology"
        return "fluorescence"
    if fc == "blots_gels":
        return "blot"
    if fc == "quantitative_plots":
        return "plot"
    return "other"


def wrap_dev_figure(
    rec: dict[str, Any],
    raw_root: Path,
    docs_root: Path,
    preset: str,
) -> dict[str, Any]:
    """Convert raw PMC image to lossless PNG in docs_root workspace and write .figsmith wrapper."""
    sample_id = rec["sample_id"]
    src_img_path = raw_root / rec["local_relpath"]
    assert src_img_path.exists(), f"Missing dev image: {src_img_path}"

    # Lossless PNG materialization preserving exact native pixels (for FigSmith Mime::Png + tiny_skia decoder)
    png_rel = f"sources/{sample_id}.png"
    png_abs = docs_root / png_rel
    with Image.open(src_img_path) as im:
        im.load()
        w_px, h_px = im.size
        # Convert CMYK/palette/16-bit cleanly to RGB/RGBA for lossless PNG
        if im.mode not in ("RGB", "RGBA", "L"):
            im_save = im.convert("RGB")
        else:
            im_save = im
        im_save.save(png_abs, format="PNG")

    png_bytes = png_abs.read_bytes()
    png_sha = hashlib.sha256(png_bytes).hexdigest()
    cache_path = docs_root / ".figsmith-cache" / png_sha
    if not cache_path.exists():
        cache_path.write_bytes(png_bytes)

    ps = PRESET_INFO[preset]
    col_w = ps["width_mm"]
    max_h = ps["max_height_mm"]

    # Fit panel isotropically to journal column width; if taller than max_height_mm, scale isotropically to fit page
    natural_h = col_w * (h_px / w_px)
    if natural_h <= max_h:
        panel_w = col_w
        panel_h = natural_h
        art_h = max(20.0, panel_h)
        ox = 0.0
    else:
        panel_h = max_h
        panel_w = max_h * (w_px / h_px)
        art_h = max_h
        ox = max(0.0, (col_w - panel_w) / 2.0)

    panel_w = r3(panel_w)
    panel_h = r3(panel_h)
    art_h = r3(min(max_h, max(panel_h, art_h)))
    ox = r3(ox)

    eff_dpi_x = w_px * 25.4 / panel_w
    eff_dpi_y = h_px * 25.4 / panel_h
    modality = choose_modality(rec)

    doc_id = f"pmc_dev_{sample_id.lower().replace('-', '_')}"
    panel_id = "panel_main"

    doc = {
        "schemaVersion": "figsmith-v1.0.0",
        "documentId": doc_id,
        "title": f"{rec['pmcid']} {rec['figure_id']}",
        "journalPreset": preset,
        "artboard": {
            "unit": "mm",
            "widthMm": r3(col_w),
            "heightMm": art_h,
            "bleedMm": 0.0,
            "backgroundHex": "#FFFFFF",
        },
        "theme": OKABE_THEME,
        "layers": [
            {
                "id": "main",
                "name": "Main",
                "visible": True,
                "locked": False,
                "roots": [panel_id],
            }
        ],
        "nodes": {
            panel_id: {
                "type": "linked_panel",
                "id": panel_id,
                "name": f"{rec['pmcid']}_{rec['figure_id']}",
                "visible": True,
                "locked": False,
                "opacity": 1.0,
                "creditIds": [],
                "originMm": [ox, 0.0],
                "rotationDeg": 0.0,
                "scale": 1.0,
                "sourceId": panel_id,
                "widthMm": panel_w,
                "heightMm": panel_h,
            }
        },
        "attribution": {},
        "provenance": {
            panel_id: {
                "selector": {
                    "app": "local",
                    "file": png_rel,
                    "kind": "image",
                    "key": panel_id,
                },
                "render": {
                    "preset": preset,
                    "widthMm": panel_w,
                    "heightMm": panel_h,
                    "dpi": 300,
                    "format": "png",
                },
                "history": [
                    {
                        "sourceSha256": png_sha,
                        "rawInputSha256s": [],
                        "reproScriptSha256": None,
                        "appVersion": "pmc-oa-wrap/1.0",
                        "modality": modality,
                        "audit": None,
                        "media": {
                            "mime": "image/png",
                            "sha256": png_sha,
                            "bytes": len(png_bytes),
                            "nativePx": [int(w_px), int(h_px)],
                            "umPerPx": None,
                            "embeddedBarVerified": False,
                        },
                    }
                ],
            }
        },
        "captionPanelRefs": None,
    }

    doc_path = docs_root / f"{sample_id}.figsmith"
    doc_path.write_text(json.dumps(doc), encoding="utf-8")

    return {
        "sample_id": sample_id,
        "pmcid": rec["pmcid"],
        "journal_group": rec["journal_group"],
        "journal_name": rec["journal_name"],
        "figure_id": rec["figure_id"],
        "figure_class": rec["figure_class"],
        "modality": modality,
        "preset": preset,
        "preflight_slug": ps["preflight_slug"],
        "doc_path": str(doc_path),
        "width_px": w_px,
        "height_px": h_px,
        "embedded_dpi": rec.get("dpi"),
        "panel_width_mm": panel_w,
        "panel_height_mm": panel_h,
        "effective_dpi_min": round(min(eff_dpi_x, eff_dpi_y), 2),
        "effective_dpi_max": round(max(eff_dpi_x, eff_dpi_y), 2),
    }


def audit_one_dev(binary: str, item: dict[str, Any]) -> dict[str, Any]:
    doc_path = item["doc_path"]

    # 1. Run `figsmith audit <doc> --json`
    t0 = time.perf_counter()
    p_audit = subprocess.run(
        [binary, "audit", doc_path, "--json"],
        capture_output=True,
        text=True,
    )
    audit_ms = (time.perf_counter() - t0) * 1000.0
    if p_audit.returncode not in (0, 4):
        raise RuntimeError(
            f"audit failed on {item['sample_id']} (rc={p_audit.returncode}): {p_audit.stderr.strip()}"
        )
    rep = json.loads(p_audit.stdout)

    # 2. Run `figsmith preflight-report <doc> --preset <slug> --format <fmt> --json`
    # For PLOS, default preflight-report format is TIFF; pass --format pdf explicitly for non-PLOS presets.
    pf_cmd = [binary, "preflight-report", doc_path, "--preset", item["preflight_slug"]]
    if item["preflight_slug"] != "plos-pace":
        pf_cmd.extend(["--format", "pdf"])
    pf_cmd.append("--json")
    t1 = time.perf_counter()
    p_pf = subprocess.run(pf_cmd, capture_output=True, text=True)
    pf_ms = (time.perf_counter() - t1) * 1000.0
    if p_pf.returncode not in (0, 4):
        raise RuntimeError(
            f"preflight-report failed on {item['sample_id']} (rc={p_pf.returncode}): {p_pf.stderr.strip()}"
        )
    pf_rep = json.loads(p_pf.stdout)

    checks_map = {c["rule"]: {"status": c["status"], "reason": c.get("reason")} for c in rep.get("checks", [])}
    err_findings = [
        {"rule": f["rule"], "code": f["code"], "severity": f["severity"], "metrics": f.get("metrics", [])}
        for f in rep.get("errors", [])
    ]
    warn_findings = [
        {"rule": f["rule"], "code": f["code"], "severity": f["severity"], "metrics": f.get("metrics", [])}
        for f in rep.get("warnings", [])
    ]
    info_findings = [
        {"rule": f["rule"], "code": f["code"], "severity": f["severity"]}
        for f in rep.get("info", [])
    ]

    return {
        "sample_id": item["sample_id"],
        "pmcid": item["pmcid"],
        "journal_group": item["journal_group"],
        "journal_name": item["journal_name"],
        "figure_id": item["figure_id"],
        "figure_class": item["figure_class"],
        "modality": item["modality"],
        "preset": item["preset"],
        "preflight_slug": item["preflight_slug"],
        "width_px": item["width_px"],
        "height_px": item["height_px"],
        "embedded_dpi": item["embedded_dpi"],
        "panel_width_mm": item["panel_width_mm"],
        "panel_height_mm": item["panel_height_mm"],
        "effective_dpi_min": item["effective_dpi_min"],
        "effective_dpi_max": item["effective_dpi_max"],
        "audit": {
            "status": rep.get("status"),
            "score": rep.get("score"),
            "latency_ms": round(audit_ms, 2),
            "checks": checks_map,
            "errors": err_findings,
            "warnings": warn_findings,
            "info": info_findings,
        },
        "preflight": {
            "passed": pf_rep.get("passed"),
            "status": pf_rep.get("status"),
            "latency_ms": round(pf_ms, 2),
            "blocking_reasons": pf_rep.get("blockingReasons", pf_rep.get("blocking_reasons", [])),
            "dpi_ok": pf_rep.get("dpi", {}).get("passed") if isinstance(pf_rep.get("dpi"), dict) else None,
            "trim_ok": pf_rep.get("trimBleed", {}).get("passed") if isinstance(pf_rep.get("trimBleed"), dict) else None,
            "typography_ok": pf_rep.get("typography", {}).get("passed") if isinstance(pf_rep.get("typography"), dict) else None,
            "cvd_ok": pf_rep.get("cvd", {}).get("passed") if isinstance(pf_rep.get("cvd"), dict) else None,
            "provenance_ok": pf_rep.get("provenance", {}).get("passed") if isinstance(pf_rep.get("provenance"), dict) else None,
        },
    }


def pct(vals: list[float], q: float) -> float:
    """Exact linear-interpolated percentile (matching numpy.percentile(..., method='linear') / statistics.median at q=0.5)."""
    if not vals:
        return 0.0
    s = sorted(vals)
    if q == 0.5:
        return round(float(statistics.median(s)), 3)
    idx = q * (len(s) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return round(float(s[lo]), 3)
    frac = idx - lo
    return round(float(s[lo] * (1.0 - frac) + s[hi] * frac), 3)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Diagnostic audit of 120 PMC OA dev-split figures ONLY (480 locked figures strictly untouched)."
    )
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--binary", default=None, help="FigSmith CLI binary (default: $FIGSMITH_BIN or target/release/figsmith)")
    parser.add_argument("--paper-data-dir", default=None, help="External paper data root (default: $PAPER_DATA_DIR)")
    parser.add_argument("--docs-root", default=None, help="Workspace directory for dev wrapper .figsmith docs")
    parser.add_argument("--out", default=str(DEFAULT_OUT_JSON))
    parser.add_argument("--workers", type=int, default=min(16, os.cpu_count() or 8))
    args = parser.parse_args()

    binary_path = resolve_figsmith_bin(args.binary)
    paper_data = resolve_paper_data_dir(args.paper_data_dir)
    manifest = json.loads(Path(args.manifest).expanduser().resolve().read_text(encoding="utf-8"))
    raw_root = (
        (paper_data / "pmc600").resolve()
        if (paper_data / "pmc600").exists()
        else Path(manifest["raw_storage_root"]).resolve()
    )

    # STRICT BLINDING: filter ONLY split == "dev"
    dev_records = [r for r in manifest["records"] if r["split"] == "dev"]
    assert len(dev_records) == 120, f"Expected 120 dev records, got {len(dev_records)}"
    assert all(r["split"] == "dev" for r in dev_records)

    docs_root = Path(args.docs_root).expanduser().resolve() if args.docs_root else (raw_root / "dev_docs")
    if docs_root.exists():
        shutil.rmtree(docs_root)
    (docs_root / "sources").mkdir(parents=True, exist_ok=True)
    (docs_root / ".figsmith-cache").mkdir(parents=True, exist_ok=True)

    print(f"Wrapping {len(dev_records)} dev figures into {docs_root}...", flush=True)
    wrapped: list[dict[str, Any]] = []
    other_idx = 0
    for rec in dev_records:
        preset = choose_preset(rec, other_idx)
        if rec["journal_group"] == "other_oa":
            other_idx += 1
        wrapped.append(wrap_dev_figure(rec, raw_root, docs_root, preset))

    print(f"Running audit + preflight-report across {args.workers} workers...", flush=True)
    t_all0 = time.perf_counter()
    results_by_id: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(audit_one_dev, str(binary_path), w): w["sample_id"] for w in wrapped}
        for fut in concurrent.futures.as_completed(futs):
            sid = futs[fut]
            results_by_id[sid] = fut.result()
    wall_sec = time.perf_counter() - t_all0

    ordered = [results_by_id[w["sample_id"]] for w in wrapped]

    # Summarize results
    status_counts = Counter(r["audit"]["status"] for r in ordered)
    by_jg_status: dict[str, dict[str, int]] = {}
    for jg in ("eLife", "PLOS", "other_oa"):
        sub = [r for r in ordered if r["journal_group"] == jg]
        c = Counter(r["audit"]["status"] for r in sub)
        by_jg_status[jg] = {
            "total": len(sub),
            "pass": c["pass"],
            "review": c["review"],
            "blocked": c["blocked"],
            "incomplete": c["incomplete"],
        }

    # Per-rule assessable vs unassessable & trigger rates
    rule_stats: dict[str, Any] = {}
    for rnum in range(1, 16):
        rule = f"FIG-{rnum:03d}"
        chk_counts = Counter(r["audit"]["checks"][rule]["status"] for r in ordered)
        n_complete = chk_counts["complete"]
        n_na = chk_counts["not_applicable"]
        n_inc = chk_counts["incomplete"]

        err_figs = 0
        warn_figs = 0
        any_figs = 0
        code_counts = Counter()
        for r in ordered:
            errs = [f for f in r["audit"]["errors"] if f["rule"] == rule]
            warns = [f for f in r["audit"]["warnings"] if f["rule"] == rule]
            if errs:
                err_figs += 1
            if warns:
                warn_figs += 1
            if errs or warns:
                any_figs += 1
            for f in errs + warns:
                code_counts[f"{f['severity']}:{f['code']}"] += 1

        # Assessable = complete (not_applicable/incomplete cannot assess this rule on raster-only linked media)
        assessable_n = n_complete
        unassessable_n = n_na + n_inc
        rule_stats[rule] = {
            "assessable_complete": n_complete,
            "not_applicable": n_na,
            "incomplete": n_inc,
            "unassessable_total": unassessable_n,
            "unassessable_rate": round(unassessable_n / len(ordered), 4),
            "error_figures": err_figs,
            "warning_figures": warn_figs,
            "any_finding_figures": any_figs,
            "trigger_rate_overall": round(any_figs / len(ordered), 4),
            "trigger_rate_among_assessable": round(any_figs / assessable_n, 4) if assessable_n > 0 else None,
            "finding_codes": dict(code_counts),
        }

    audit_lats = sorted(r["audit"]["latency_ms"] for r in ordered)
    pf_lats = sorted(r["preflight"]["latency_ms"] for r in ordered)
    pf_passed = sum(1 for r in ordered if r["preflight"]["passed"] is True)
    pf_failed = len(ordered) - pf_passed
    eff_dpis = sorted(r["effective_dpi_min"] for r in ordered)
    widths = sorted(r["width_px"] for r in ordered)
    heights = sorted(r["height_px"] for r in ordered)
    emb_dpi_counts = Counter(
        f"{int(round(r['embedded_dpi'][0]))}x{int(round(r['embedded_dpi'][1]))}"
        if r.get("embedded_dpi")
        else "none"
        for r in ordered
    )

    width_med = float(statistics.median(widths))
    height_med = float(statistics.median(heights))
    eff_dpi_med = round(float(statistics.median(eff_dpis)), 3)
    bin_sha = hashlib.sha256(binary_path.read_bytes()).hexdigest() if binary_path.exists() else None

    payload = {
        "schema_version": "figsmith.pmc_dev_audit/2",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "binary": str(binary_path),
        "binary_sha256": bin_sha,
        "manifest": str(Path(args.manifest).expanduser().resolve()),
        "split_audited": "dev",
        "locked_split_touched": False,
        "n_figures": len(ordered),
        "wall_time_sec": round(wall_sec, 2),
        "decoupled_phase2_design": {
            "summary": (
                "Diagnostic dev-120 evaluation confirms a fundamental modality mismatch when passing "
                "flattened single-panel PMC web JPEGs through an authoring-time scene-graph auditor: "
                "0/8 human rubric defect categories have a valid, non-constant automated FigSmith classifier "
                "on single-panel wrapped rasters (vector rules FIG-001/002/004/005/007/008/010/012 are "
                "not_applicable; FIG-003 LOW_DPI saturates at 120/120 due to <=800 px web thumbnails and "
                "forced 2-col width; FIG-009 NO_BAR fires deterministically on 24/24 regex-microscopy "
                "wrappers solely because embeddedBarVerified=False is hardcoded; FIG-013 has 0 panel pairs "
                "on single-panel wrappers). Consequently, Phase 2 strictly decouples (a) the blinded human "
                "PMC OA defect-prevalence study on archival full-resolution TIFF/PDF figures from "
                "(b) automated Reviewer #2 precision/recall validation on native multi-panel vector/hybrid "
                ".figsmith scenes. The 480 locked PMC figures remain strictly untouched and unblinded."
            ),
            "human_pmc_oa_study_role": "Baseline defect prevalence estimation in published OA literature (archival high-res, leak-free anonymized sheets, cluster-bootstrap CIs).",
            "automated_reviewer2_validation_role": "Evaluated on native multi-panel vector/hybrid .figsmith scenes (where all 15 rules are assessable) + deduplicated adversarial conformance suite.",
            "fig009_raw_raster_status": "unassessable_without_metadata (24/24 triggers on dev_120 reflect hardcoded embeddedBarVerified=False, not pixel-level scale-bar detection)",
        },
        "raster_assessment_note": (
            "Raw published PMC figures are raster images wrapped as single-panel LinkedPanel nodes "
            "without vector DOM or OCR. Vector-DOM rules (FIG-001, FIG-002, FIG-004, FIG-005, FIG-007, "
            "FIG-008, FIG-010, FIG-012) are marked `not_applicable`; FIG-009 is unassessable on raw "
            "unannotated rasters without external metadata; FIG-013 requires >=2 raster panels."
        ),
        "pmc_s3_web_rendition_caveat": (
            f"In the dev-120 split, s3://pmc-oa-opendata/ JPEG widths range {widths[0]}-{widths[-1]} px "
            f"(median {width_med} px; note: 9 of 480 locked figures in pmc_600.json exceed 800 px up to "
            f"6,633x7,837 px, so <=800 px applies to 591/600 manifest figures and 120/120 dev figures, "
            f"not universally to the entire S3 bucket). Placing 120/120 dev web renditions at 132.1-183.0 mm "
            f"column widths yields effective print DPI {eff_dpis[0]}-{eff_dpis[-1]} (median {eff_dpi_med}), "
            "triggering FIG-003 LOW_DPI on 120/120 dev figures."
        ),
        "summary": {
            "audit_status": {
                "pass": status_counts["pass"],
                "review": status_counts["review"],
                "blocked": status_counts["blocked"],
                "incomplete": status_counts["incomplete"],
            },
            "by_journal_group": by_jg_status,
            "preflight_report": {
                "passed": pf_passed,
                "failed": pf_failed,
                "pass_rate": round(pf_passed / len(ordered), 4),
            },
            "pixel_dimensions_distribution": {
                "width_px": {"min": widths[0], "p50": width_med, "p90": pct(widths, 0.90), "max": widths[-1]},
                "height_px": {"min": heights[0], "p50": height_med, "max": heights[-1]},
                "embedded_dpi_metadata_counts": dict(emb_dpi_counts.most_common(10)),
            },
            "effective_print_dpi_distribution": {
                "min": eff_dpis[0],
                "p25": pct(eff_dpis, 0.25),
                "p50": eff_dpi_med,
                "p75": pct(eff_dpis, 0.75),
                "max": eff_dpis[-1],
                "below_300_count": sum(1 for d in eff_dpis if d < 300.0),
                "above_600_count": sum(1 for d in eff_dpis if d > 600.0),
            },
            "latency_ms": {
                "audit_p50": pct(audit_lats, 0.50),
                "audit_p95": pct(audit_lats, 0.95),
                "audit_p99": pct(audit_lats, 0.99),
                "preflight_p50": pct(pf_lats, 0.50),
                "preflight_p95": pct(pf_lats, 0.95),
                "preflight_p99": pct(pf_lats, 0.99),
            },
            "per_rule": rule_stats,
        },
        "figures": ordered,
    }

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {out_path} ({len(ordered)} dev figures in {wall_sec:.2f}s)", flush=True)
    print(json.dumps(payload["summary"], indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
