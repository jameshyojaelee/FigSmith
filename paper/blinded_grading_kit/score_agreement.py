#!/usr/bin/env python3
"""Inter-rater reliability (Cohen's kappa, Gwet's AC1, assessability agreement) and
post-adjudication FigSmith evaluation with stratified figure-level cluster-bootstrap 95% CIs.

Fixes all statistical and blinding defects identified in R01 (FATAL-01, FATAL-05, MAJOR-01, MAJOR-03):
  1. Strict schema assertions: duplicate keys, missing/unaligned rows, or illegal cell values
     outside {'0', '1', 'U'} raise ValueError instead of silently overwriting/dropping data.
  2. Exact (rule, code) mapping: `aspect_distortion` matches only (`FIG-003`, `STRETCH`) and
     (`FIG-015`, `DISTORTION`) — never `FIG-003 LOW_DPI`!
  3. Zero-variance Cohen's kappa (0/0 when pe == 1.0) returns None ("undefined_zero_variance"),
     never fabricating 1.0.
  4. Naive raw-concatenation pooled kappa/AC1 (Simpson/mixture inflation across heterogeneous
     columns) is removed and replaced with per-defect + macro-averaged metrics AND explicit
     assessability agreement (`U` vs `{0, 1}`) with dropped `(0/1 vs U)` discordance counts.
  5. Full 3x3 evaluation contingency table (Human in {0, 1, U} x FigSmith in {Triggered, Pass,
     Unassessable}): never silently deletes FigSmith FPs on Human=U rows; reports BOTH
     conditional (both-assessable) and end-to-end Precision/Recall/F1; fixes Python falsy
     `f1 = null` when TP == 0 so F1 = 0.0 when Precision == 0.0 or Recall == 0.0.
  6. Unweighted i.i.d. binomial Wilson CIs are removed and replaced with stratified figure-level
     cluster-bootstrap 95% CIs (resampling figures stratified by journal group).
  7. Leak-free `init-sheets`: strips `pmcid`, `figure_id`, journal name, and `dev`/`locked` path
     cues from annotator CSVs, emits anonymized `blind_image` names (`BLIND-A-0001.jpg`) alongside
     a separate sealed key file, and preserves full untruncated captions (with journal/copyright
     identifiers redacted).

Usage:
  1. Generate strictly anonymized annotator CSVs + sealed blinding key:
       python score_agreement.py init-sheets --manifest ../manifests/pmc_600.json --out-dir .

  2. Compute pre-adjudication inter-rater agreement between Annotator A and Annotator B:
       python score_agreement.py agreement --annotator-a annotator_A_dev_120.csv \\
         --annotator-b annotator_B_dev_120.csv --key-file sealed_blinding_key_dev_120.json

  3. Evaluate automated FigSmith audit JSON against adjudicated human consensus CSV:
       python score_agreement.py eval --adjudicated adjudicated_dev_120.csv \\
         --audit-json ../data/pmc_120_dev_audit.json --key-file sealed_blinding_key_dev_120.json
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

SEED = 20261228
DEFAULT_BOOTSTRAPS = 2000

DEFECT_COLUMNS = [
    "low_dpi_pixelation",
    "missing_illegible_scale_bar",
    "cvd_red_green_ambiguity",
    "clipped_overlapping_tiny_labels",
    "contrast_failure",
    "aspect_distortion",
    "missing_incomplete_panel_labels",
    "potential_panel_duplication",
]

# Exact (rule, code) mapping from human rubric columns to FigSmith Reviewer #2 findings.
# NEVER match on rule ID alone (e.g., FIG-003 LOW_DPI must NOT trigger aspect_distortion!).
RUBRIC_TO_FIGSMITH_RULE_CODES: dict[str, list[tuple[str, str]]] = {
    "low_dpi_pixelation": [("FIG-003", "LOW_DPI"), ("FIG-003", "LINE_DPI")],
    "missing_illegible_scale_bar": [("FIG-009", "NO_BAR"), ("FIG-009", "BAD_BAR")],
    "cvd_red_green_ambiguity": [("FIG-004", "RED_GREEN"), ("FIG-004", "COLOR_PAIR")],
    "clipped_overlapping_tiny_labels": [
        ("FIG-001", "SMALL_TYPE"),
        ("FIG-001", "NEAR_FLOOR"),
        ("FIG-002", "FAMILY"),
        ("FIG-002", "MISSING_GLYPH"),
        ("FIG-005", "OVERLAP"),
        ("FIG-005", "CLIP"),
        ("FIG-005", "OBSCURED"),
        ("FIG-005", "INVALID_BOUNDS"),
    ],
    "contrast_failure": [
        ("FIG-008", "CONTRAST"),
        ("FIG-008", "LOW_CONTRAST"),
        ("FIG-008", "HAIRLINE"),
        ("FIG-008", "THIN"),
    ],
    "aspect_distortion": [("FIG-003", "STRETCH"), ("FIG-015", "DISTORTION")],
    "missing_incomplete_panel_labels": [
        ("FIG-007", "LETTER"),
        ("FIG-007", "LABEL_SIZE"),
        ("FIG-007", "GRID"),
        ("FIG-015", "CAPTION"),
    ],
    "potential_panel_duplication": [("FIG-013", "DUPLICATE"), ("FIG-013", "SEAM")],
}

# Rules whose `status == "complete"` certifies the rubric column was actually evaluated
# (for single-panel figures FIG-013 is not assessable for cross-panel duplication).
RUBRIC_ASSESSABLE_RULES: dict[str, list[str]] = {
    col: sorted({r for r, _ in pairs}) for col, pairs in RUBRIC_TO_FIGSMITH_RULE_CODES.items()
}

RE_CAPTION_REDACT = re.compile(
    r"(?:"
    r"\b(?:eLife|PLOS\s+(?:ONE|Biology|Genetics|Pathogens|Computational\s+Biology)|"
    r"MDPI|Nature|Science|Cell|PNAS|Biorender(?:\.com)?|BioRender)\b"
    r"|https?://\S+"
    r"|doi\s*[:/]\s*\S+"
    r"|10\.\d{4,9}/\S+"
    r"|PMC\d+"
    r"|Copyright\s*(?:©|\(c\))?[^.;\n]*"
    r")",
    re.IGNORECASE,
)


def redact_caption(text: str) -> str:
    """Remove journal/publisher/DOI/PMCID/tool identifiers from caption without truncating scale bars."""
    cleaned = RE_CAPTION_REDACT.sub("[REDACTED]", text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def validate_label(val: str | None, *, row_key: str, col: str, allow_blank: bool = False) -> str:
    """Strictly validate annotation codes; raise ValueError on any typo or illegal value."""
    s = (val or "").strip().upper()
    if s == "":
        if allow_blank:
            return ""
        raise ValueError(f"Blank cell for key={row_key!r}, column={col!r} (expected '0', '1', or 'U')")
    if s not in ("0", "1", "U"):
        raise ValueError(
            f"Illegal annotation value {val!r} for key={row_key!r}, column={col!r} "
            "(allowed strictly: '0', '1', 'U')"
        )
    return s


def cohens_kappa(a: list[str], b: list[str], categories: list[str]) -> float | None:
    """Cohen's kappa; returns None when chance agreement pe == 1.0 (0/0 zero-variance undefined)."""
    n = len(a)
    if n == 0:
        return None
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca = Counter(a)
    cb = Counter(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in categories)
    if abs(1.0 - pe) < 1e-12:
        return None
    return (po - pe) / (1.0 - pe)


def gwets_ac1(a: list[str], b: list[str], categories: list[str]) -> float | None:
    """Gwet's AC1 (2008) for q nominal categories; robust to prevalence paradox."""
    n = len(a)
    q = len(categories)
    if n == 0 or q < 2:
        return None
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca = Counter(a)
    cb = Counter(b)
    pi_k = {c: 0.5 * ((ca[c] / n) + (cb[c] / n)) for c in categories}
    pe = (1.0 / (q - 1.0)) * sum(pi_k[c] * (1.0 - pi_k[c]) for c in categories)
    if abs(1.0 - pe) < 1e-12:
        return None
    return (po - pe) / (1.0 - pe)


def compute_f1(prec: float | None, rec: float | None) -> float | None:
    """Exact harmonic mean F1; returns 0.0 (not None) when TP==0 and prec/rec are defined as 0.0."""
    if prec is None or rec is None:
        return None
    if (prec + rec) <= 0.0:
        return 0.0
    return (2.0 * prec * rec) / (prec + rec)


def quantile_linear(vals: list[float], q: float) -> float:
    s = sorted(vals)
    idx = q * (len(s) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return s[lo]
    frac = idx - lo
    return s[lo] * (1.0 - frac) + s[hi] * frac


def stratified_bootstrap_ci(
    keys: list[str],
    strata_by_key: dict[str, str],
    metric_fn: Any,
    n_boot: int = DEFAULT_BOOTSTRAPS,
    seed: int = SEED,
) -> list[float] | None:
    """Stratified figure-level cluster bootstrap 95% percentile CI."""
    if len(keys) < 2:
        return None
    rng = random.Random(seed)
    by_stratum: dict[str, list[str]] = defaultdict(list)
    for k in keys:
        by_stratum[strata_by_key.get(k, "all")].append(k)
    strata_lists = [sorted(v) for _, v in sorted(by_stratum.items())]

    boot_vals: list[float] = []
    for _ in range(n_boot):
        sample_keys: list[str] = []
        for s_list in strata_lists:
            sample_keys.extend(rng.choices(s_list, k=len(s_list)))
        val = metric_fn(sample_keys)
        if val is not None and math.isfinite(val):
            boot_vals.append(float(val))
    if len(boot_vals) < max(20, int(0.1 * n_boot)):
        return None
    return [
        round(quantile_linear(boot_vals, 0.025), 4),
        round(quantile_linear(boot_vals, 0.975), 4),
    ]


def load_key_map(key_file: Path | None) -> tuple[dict[str, str], dict[str, str]]:
    """Load sealed blinding key mapping blind_id -> canonical key and canonical key -> journal_group."""
    if key_file is None:
        return {}, {}
    payload = json.loads(key_file.read_text(encoding="utf-8"))
    blind_to_canon: dict[str, str] = {}
    strata_by_key: dict[str, str] = {}
    for entry in payload.get("mapping", []):
        canon = f"{entry['pmcid']}::{entry['figure_id']}"
        strata_by_key[canon] = entry.get("journal_group", "all")
        for bk in ("blind_id", "blind_id_A", "blind_id_B"):
            if entry.get(bk):
                blind_to_canon[entry[bk]] = canon
    return blind_to_canon, strata_by_key


def load_sheet(
    path: Path,
    blind_to_canon: dict[str, str] | None = None,
    allow_blank: bool = False,
) -> dict[str, dict[str, str]]:
    """Load and strictly validate a grading CSV sheet.

    Raises ValueError on:
      - missing required columns (`blind_id` or `pmcid`+`figure_id`, and all DEFECT_COLUMNS),
      - duplicate figure keys (never silently overwrites),
      - illegal cell labels outside {'0', '1', 'U'}.
    """
    blind_to_canon = blind_to_canon or {}
    rows: dict[str, dict[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError(f"Empty CSV or missing header: {path}")
        fields = set(reader.fieldnames)
        missing_cols = [c for c in DEFECT_COLUMNS if c not in fields]
        if missing_cols:
            raise ValueError(f"Sheet {path} missing required defect columns: {missing_cols}")
        has_blind = "blind_id" in fields
        has_pmcid = ("pmcid" in fields) and ("figure_id" in fields)
        if not (has_blind or has_pmcid):
            raise ValueError(f"Sheet {path} must contain 'blind_id' or ('pmcid', 'figure_id')")

        for lineno, row in enumerate(reader, start=2):
            if has_blind and row.get("blind_id") in blind_to_canon:
                key = blind_to_canon[row["blind_id"]]
            elif has_pmcid and row.get("pmcid") and row.get("figure_id"):
                key = f"{row['pmcid']}::{row['figure_id']}"
            elif has_blind and row.get("blind_id"):
                key = row["blind_id"].strip()
            else:
                raise ValueError(f"Sheet {path}:{lineno} missing resolvable figure key")

            if key in rows:
                raise ValueError(f"Duplicate figure key {key!r} at {path}:{lineno}")

            clean_row = dict(row)
            for col in DEFECT_COLUMNS:
                clean_row[col] = validate_label(
                    row.get(col), row_key=key, col=col, allow_blank=allow_blank
                )
            rows[key] = clean_row

    if not rows:
        raise ValueError(f"Sheet {path} contains 0 data rows")
    return rows


def cmd_init_sheets(
    manifest_path: Path,
    out_dir: Path,
    splits: tuple[str, ...] = ("dev", "locked"),
    symlink_images: bool = False,
    sealed_key_dir: Path | None = None,
) -> int:
    """Generate strictly leak-free blinded annotator A and B CSVs + sealed blinding key JSON.

    Leak-free guarantees (R01 MAJOR-01):
      - ZERO FigSmith audit outputs, scores, or rule predictions.
      - ZERO `pmcid`, `figure_id`, `journal_name`, `journal_group`, or `dev`/`locked` path cues
        inside annotator CSVs.
      - Full untruncated captions (using `caption_full` when available, else `caption_excerpt`)
        with publisher/journal/DOI/PMCID identifiers redacted so end-of-caption scale bars survive.
      - Sealed blinding key stored outside the annotator worksheet filenames.
    """
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    raw_root = Path(manifest.get("raw_storage_root", ""))
    out_dir.mkdir(parents=True, exist_ok=True)
    key_dir = sealed_key_dir if sealed_key_dir is not None else (out_dir / ".sealed_keys")
    key_dir.mkdir(parents=True, exist_ok=True)

    # Leak-free annotator CSV schema (no pmcid, no figure_id, no journal/split paths!)
    fieldnames = [
        "blind_id",
        "blind_image",
        "caption_text",
        *DEFECT_COLUMNS,
        "notes",
    ]

    expected_sizes = {"dev": 120, "locked": 480}
    for split in splits:
        expected_n = expected_sizes[split]
        recs = [r for r in manifest["records"] if r["split"] == split]
        assert len(recs) == expected_n, f"Expected {expected_n} for {split}, got {len(recs)}"

        # Build independent deterministic shuffles for Annotator A and B with opaque blind IDs
        # (NOTE: blind_id intentionally omits split name 'DEV'/'LOCKED' to prevent split leakage!)
        mapping_by_canon: dict[str, dict[str, Any]] = {}
        for r in recs:
            canon = f"{r['pmcid']}::{r['figure_id']}"
            mapping_by_canon[canon] = {
                "sample_id": r["sample_id"],
                "pmcid": r["pmcid"],
                "figure_id": r["figure_id"],
                "journal_group": r["journal_group"],
                "journal_name": r["journal_name"],
                "figure_class": r["figure_class"],
                "split": split,
                "local_relpath": r["local_relpath"],
            }

        for annotator in ("A", "B"):
            rng = random.Random(f"{SEED}:blind_v2:{split}:{annotator}")
            shuffled = list(recs)
            rng.shuffle(shuffled)
            csv_path = out_dir / f"annotator_{annotator}_{split}_{expected_n}.csv"
            anon_img_dir = out_dir / f"blind_images_{annotator}_{split}"
            if symlink_images:
                anon_img_dir.mkdir(parents=True, exist_ok=True)

            with csv_path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=fieldnames)
                writer.writeheader()
                for idx, r in enumerate(shuffled, start=1):
                    ext = Path(r.get("local_relpath", ".jpg")).suffix.lower() or ".jpg"
                    blind_id = f"FIG-{annotator}-{idx:04d}"
                    blind_img = f"{blind_id}{ext}"
                    canon = f"{r['pmcid']}::{r['figure_id']}"
                    mapping_by_canon[canon][f"blind_id_{annotator}"] = blind_id
                    mapping_by_canon[canon][f"blind_image_{annotator}"] = blind_img

                    if symlink_images and raw_root.exists():
                        src = raw_root / r["local_relpath"]
                        dst = anon_img_dir / blind_img
                        if src.exists() and not dst.exists():
                            os.symlink(src, dst)

                    raw_cap = r.get("caption_full") or r.get("caption_excerpt") or ""
                    row = {
                        "blind_id": blind_id,
                        "blind_image": blind_img,
                        "caption_text": redact_caption(raw_cap),
                        "notes": "",
                    }
                    for col in DEFECT_COLUMNS:
                        row[col] = ""
                    writer.writerow(row)
            print(f"Wrote leak-free blinded sheet: {csv_path} ({len(shuffled)} rows)")

        key_path = key_dir / f"sealed_blinding_key_{split}_{expected_n}.json"
        key_payload = {
            "warning": "SEALED BLINDING KEY — DO NOT OPEN UNTIL DUAL ANNOTATION AND ADJUDICATION ARE COMPLETE.",
            "split": split,
            "n_figures": len(recs),
            "mapping": [mapping_by_canon[k] for k in sorted(mapping_by_canon)],
        }
        key_path.write_text(json.dumps(key_payload, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote sealed blinding key: {key_path}")
    return 0


def cmd_agreement(
    path_a: Path,
    path_b: Path,
    key_file: Path | None,
    out_json: Path | None,
    n_boot: int = DEFAULT_BOOTSTRAPS,
    allow_partial: bool = False,
) -> int:
    blind_to_canon, strata_by_key = load_key_map(key_file)
    sa = load_sheet(path_a, blind_to_canon=blind_to_canon, allow_blank=allow_partial)
    sb = load_sheet(path_b, blind_to_canon=blind_to_canon, allow_blank=allow_partial)

    keys_a, keys_b = set(sa.keys()), set(sb.keys())
    if keys_a != keys_b:
        only_a = sorted(keys_a - keys_b)[:10]
        only_b = sorted(keys_b - keys_a)[:10]
        raise ValueError(
            f"Annotator key mismatch: |A|={len(keys_a)}, |B|={len(keys_b)}, "
            f"only_in_A={only_a}, only_in_B={only_b}"
        )
    all_keys = sorted(keys_a)

    report: dict[str, Any] = {
        "schema_version": "figsmith.agreement_report/2",
        "n_aligned_figures": len(all_keys),
        "bootstrap_resamples": n_boot,
        "bootstrap_stratified_by_journal_group": bool(strata_by_key),
        "annotator_a": str(path_a),
        "annotator_b": str(path_b),
        "per_defect": {},
    }

    macro_k3: list[float] = []
    macro_ac1_3: list[float] = []
    macro_k_bin: list[float] = []
    macro_ac1_bin: list[float] = []
    macro_assess_k: list[float] = []

    for col in DEFECT_COLUMNS:
        graded_keys = [k for k in all_keys if sa[k][col] and sb[k][col]]
        missing = len(all_keys) - len(graded_keys)

        def _extract(ks: list[str], c: str = col) -> tuple[list[str], list[str], list[str], list[str], list[str], list[str]]:
            ta, tb, ba, bb, aa, ab = [], [], [], [], [], []
            for k in ks:
                va, vb = sa[k][c], sb[k][c]
                ta.append(va)
                tb.append(vb)
                aa.append("U" if va == "U" else "A")
                ab.append("U" if vb == "U" else "A")
                if va in ("0", "1") and vb in ("0", "1"):
                    ba.append(va)
                    bb.append(vb)
            return ta, tb, ba, bb, aa, ab

        tri_a, tri_b, bin_a, bin_b, ass_a, ass_b = _extract(graded_keys)
        dropped_u_discord = sum(
            1 for va, vb in zip(tri_a, tri_b) if (va == "U") != (vb == "U")
        )
        both_u = sum(1 for va, vb in zip(tri_a, tri_b) if va == "U" and vb == "U")

        k_tri = cohens_kappa(tri_a, tri_b, ["0", "1", "U"])
        ac1_tri = gwets_ac1(tri_a, tri_b, ["0", "1", "U"])
        k_bin = cohens_kappa(bin_a, bin_b, ["0", "1"])
        ac1_bin = gwets_ac1(bin_a, bin_b, ["0", "1"])
        k_ass = cohens_kappa(ass_a, ass_b, ["A", "U"])
        ac1_ass = gwets_ac1(ass_a, ass_b, ["A", "U"])
        raw_tri = sum(1 for x, y in zip(tri_a, tri_b) if x == y) / len(tri_a) if tri_a else None
        raw_bin = sum(1 for x, y in zip(bin_a, bin_b) if x == y) / len(bin_a) if bin_a else None
        raw_ass = sum(1 for x, y in zip(ass_a, ass_b) if x == y) / len(ass_a) if ass_a else None

        ci_k_tri = stratified_bootstrap_ci(
            graded_keys, strata_by_key,
            lambda ks, c=col: cohens_kappa(*_extract(ks, c)[:2], ["0", "1", "U"]),
            n_boot=n_boot, seed=SEED + 11,
        )
        ci_ac1_tri = stratified_bootstrap_ci(
            graded_keys, strata_by_key,
            lambda ks, c=col: gwets_ac1(*_extract(ks, c)[:2], ["0", "1", "U"]),
            n_boot=n_boot, seed=SEED + 12,
        )
        ci_k_bin = stratified_bootstrap_ci(
            graded_keys, strata_by_key,
            lambda ks, c=col: cohens_kappa(*_extract(ks, c)[2:4], ["0", "1"]),
            n_boot=n_boot, seed=SEED + 13,
        )
        ci_ac1_bin = stratified_bootstrap_ci(
            graded_keys, strata_by_key,
            lambda ks, c=col: gwets_ac1(*_extract(ks, c)[2:4], ["0", "1"]),
            n_boot=n_boot, seed=SEED + 14,
        )

        if k_tri is not None:
            macro_k3.append(k_tri)
        if ac1_tri is not None:
            macro_ac1_3.append(ac1_tri)
        if k_bin is not None:
            macro_k_bin.append(k_bin)
        if ac1_bin is not None:
            macro_ac1_bin.append(ac1_bin)
        if k_ass is not None:
            macro_assess_k.append(k_ass)

        report["per_defect"][col] = {
            "n_graded_both": len(tri_a),
            "n_missing": missing,
            "n_both_assessable_binary": len(bin_a),
            "n_both_unassessable_u": both_u,
            "n_dropped_assessability_discordant": dropped_u_discord,
            "raw_agreement_3class": round(raw_tri, 4) if raw_tri is not None else None,
            "cohens_kappa_3class": round(k_tri, 4) if k_tri is not None else None,
            "cohens_kappa_3class_ci95": ci_k_tri,
            "gwets_ac1_3class": round(ac1_tri, 4) if ac1_tri is not None else None,
            "gwets_ac1_3class_ci95": ci_ac1_tri,
            "raw_agreement_binary": round(raw_bin, 4) if raw_bin is not None else None,
            "cohens_kappa_binary": round(k_bin, 4) if k_bin is not None else None,
            "cohens_kappa_binary_ci95": ci_k_bin,
            "gwets_ac1_binary": round(ac1_bin, 4) if ac1_bin is not None else None,
            "gwets_ac1_binary_ci95": ci_ac1_bin,
            "assessability_raw_agreement": round(raw_ass, 4) if raw_ass is not None else None,
            "assessability_cohens_kappa": round(k_ass, 4) if k_ass is not None else None,
            "assessability_gwets_ac1": round(ac1_ass, 4) if ac1_ass is not None else None,
            "prevalence_pos_a": sum(1 for x in bin_a if x == "1"),
            "prevalence_pos_b": sum(1 for x in bin_b if x == "1"),
            "discordant_count_3class": sum(1 for x, y in zip(tri_a, tri_b) if x != y),
        }

    # Macro averages across defined defect columns (NEVER raw pooled concatenation across columns!)
    report["macro_average_across_defects"] = {
        "note": "Unweighted mean of defined per-defect metrics (raw cross-column pooling removed to prevent within-figure pseudoreplication and Simpson/mixture kappa inflation).",
        "n_defects_defined_kappa_3class": len(macro_k3),
        "macro_cohens_kappa_3class": round(sum(macro_k3) / len(macro_k3), 4) if macro_k3 else None,
        "macro_gwets_ac1_3class": round(sum(macro_ac1_3) / len(macro_ac1_3), 4) if macro_ac1_3 else None,
        "n_defects_defined_kappa_binary": len(macro_k_bin),
        "macro_cohens_kappa_binary": round(sum(macro_k_bin) / len(macro_k_bin), 4) if macro_k_bin else None,
        "macro_gwets_ac1_binary": round(sum(macro_ac1_bin) / len(macro_ac1_bin), 4) if macro_ac1_bin else None,
        "macro_assessability_kappa": round(sum(macro_assess_k) / len(macro_assess_k), 4) if macro_assess_k else None,
    }

    text = json.dumps(report, indent=2)
    print(text)
    if out_json:
        out_json.write_text(text + "\n", encoding="utf-8")
    return 0


def _figsmith_state_for_column(fig_audit: dict[str, Any], col: str) -> str:
    """Return 'triggered', 'pass', or 'unassessable' using exact (rule, code) matching."""
    rule_codes = set(RUBRIC_TO_FIGSMITH_RULE_CODES[col])
    rules = RUBRIC_ASSESSABLE_RULES[col]
    checks_raw = fig_audit.get("checks", {})
    if isinstance(checks_raw, list):
        checks = {c.get("rule"): c for c in checks_raw if isinstance(c, dict) and c.get("rule")}
    elif isinstance(checks_raw, dict):
        checks = checks_raw
    else:
        checks = {}

    # Special guard: FIG-013 on single-panel figures has 0 pairs to compare -> unassessable
    if col == "potential_panel_duplication":
        info = fig_audit.get("info", [])
        for f in info:
            if f.get("rule") == "FIG-013" and f.get("code") == "SCOPE_CROSS_PANEL_ONLY":
                for m in f.get("metrics", []):
                    if m.get("name") == "panelsScreened" and float(m.get("value", 0)) < 2:
                        return "unassessable"

    findings = fig_audit.get("errors", []) + fig_audit.get("warnings", [])
    triggered = any((f.get("rule"), f.get("code")) in rule_codes for f in findings)
    if triggered:
        return "triggered"
    assessable = any(checks.get(r, {}).get("status") == "complete" for r in rules)
    return "pass" if assessable else "unassessable"


def cmd_eval(
    adjudicated_csv: Path,
    audit_json: Path,
    key_file: Path | None,
    out_json: Path | None,
    n_boot: int = DEFAULT_BOOTSTRAPS,
) -> int:
    """Evaluate FigSmith audit output vs adjudicated consensus ground truth using exact
    (rule, code) matching, full 3x3 contingency accounting, and stratified cluster-bootstrap CIs."""
    blind_to_canon, strata_by_key = load_key_map(key_file)
    human = load_sheet(adjudicated_csv, blind_to_canon=blind_to_canon, allow_blank=False)
    audit_data = json.loads(audit_json.read_text(encoding="utf-8"))
    by_key: dict[str, dict[str, Any]] = {}
    for fig in audit_data.get("figures", []):
        k = f"{fig['pmcid']}::{fig['figure_id']}"
        if k in by_key:
            raise ValueError(f"Duplicate figure key {k!r} in audit JSON {audit_json}")
        by_key[k] = fig
        if k not in strata_by_key and fig.get("journal_group"):
            strata_by_key[k] = fig["journal_group"]

    missing_in_audit = sorted(set(human) - set(by_key))
    if missing_in_audit:
        raise ValueError(
            f"Adjudicated rows missing from audit JSON ({len(missing_in_audit)}): {missing_in_audit[:10]}"
        )
    eval_keys = sorted(human.keys())

    results: dict[str, Any] = {
        "schema_version": "figsmith.eval_report/2",
        "n_evaluated": len(eval_keys),
        "bootstrap_resamples": n_boot,
        "bootstrap_stratified_by_journal_group": bool(strata_by_key),
        "adjudicated_csv": str(adjudicated_csv),
        "audit_json": str(audit_json),
        "per_defect": {},
    }

    for col in DEFECT_COLUMNS:
        rule_codes = RUBRIC_TO_FIGSMITH_RULE_CODES[col]
        states = {
            k: (human[k][col], _figsmith_state_for_column(by_key[k]["audit"], col))
            for k in eval_keys
        }

        def _metrics_for(ks: list[str]) -> dict[str, Any]:
            c = Counter(states[k] for k in ks)
            tp = c[("1", "triggered")]
            fn_cond = c[("1", "pass")]
            fn_unass = c[("1", "unassessable")]
            fp_cond = c[("0", "triggered")]
            tn_cond = c[("0", "pass")]
            tn_unass = c[("0", "unassessable")]
            spurious_u = c[("U", "triggered")]
            u_pass = c[("U", "pass")]
            u_unass = c[("U", "unassessable")]

            # Conditional (both assessable)
            prec_c = tp / (tp + fp_cond) if (tp + fp_cond) > 0 else None
            rec_c = tp / (tp + fn_cond) if (tp + fn_cond) > 0 else None
            f1_c = compute_f1(prec_c, rec_c)

            # End-to-end (spurious triggers on Human=U count as FP; Human=1 & FigSmith=U count as FN)
            fp_e2e = fp_cond + spurious_u
            fn_e2e = fn_cond + fn_unass
            prec_e2e = tp / (tp + fp_e2e) if (tp + fp_e2e) > 0 else None
            rec_e2e = tp / (tp + fn_e2e) if (tp + fn_e2e) > 0 else None
            f1_e2e = compute_f1(prec_e2e, rec_e2e)

            return {
                "contingency_3x3": {
                    "human_1_triggered_TP": tp,
                    "human_1_pass_FN": fn_cond,
                    "human_1_unassessable_FN_e2e": fn_unass,
                    "human_0_triggered_FP": fp_cond,
                    "human_0_pass_TN": tn_cond,
                    "human_0_unassessable": tn_unass,
                    "human_U_triggered_spurious_FP_e2e": spurious_u,
                    "human_U_pass": u_pass,
                    "human_U_unassessable": u_unass,
                },
                "prec_c": prec_c,
                "rec_c": rec_c,
                "f1_c": f1_c,
                "prec_e2e": prec_e2e,
                "rec_e2e": rec_e2e,
                "f1_e2e": f1_e2e,
            }

        m = _metrics_for(eval_keys)
        results["per_defect"][col] = {
            "mapped_rule_codes": [f"{r}:{c}" for r, c in rule_codes],
            "contingency_3x3": m["contingency_3x3"],
            "conditional_both_assessable": {
                "precision": round(m["prec_c"], 4) if m["prec_c"] is not None else None,
                "precision_ci95_cluster_boot": stratified_bootstrap_ci(
                    eval_keys, strata_by_key, lambda ks: _metrics_for(ks)["prec_c"], n_boot=n_boot, seed=SEED + 21
                ),
                "recall": round(m["rec_c"], 4) if m["rec_c"] is not None else None,
                "recall_ci95_cluster_boot": stratified_bootstrap_ci(
                    eval_keys, strata_by_key, lambda ks: _metrics_for(ks)["rec_c"], n_boot=n_boot, seed=SEED + 22
                ),
                "f1": round(m["f1_c"], 4) if m["f1_c"] is not None else None,
                "f1_ci95_cluster_boot": stratified_bootstrap_ci(
                    eval_keys, strata_by_key, lambda ks: _metrics_for(ks)["f1_c"], n_boot=n_boot, seed=SEED + 23
                ),
            },
            "end_to_end_including_unassessable_and_spurious_U": {
                "precision": round(m["prec_e2e"], 4) if m["prec_e2e"] is not None else None,
                "precision_ci95_cluster_boot": stratified_bootstrap_ci(
                    eval_keys, strata_by_key, lambda ks: _metrics_for(ks)["prec_e2e"], n_boot=n_boot, seed=SEED + 24
                ),
                "recall": round(m["rec_e2e"], 4) if m["rec_e2e"] is not None else None,
                "recall_ci95_cluster_boot": stratified_bootstrap_ci(
                    eval_keys, strata_by_key, lambda ks: _metrics_for(ks)["rec_e2e"], n_boot=n_boot, seed=SEED + 25
                ),
                "f1": round(m["f1_e2e"], 4) if m["f1_e2e"] is not None else None,
                "f1_ci95_cluster_boot": stratified_bootstrap_ci(
                    eval_keys, strata_by_key, lambda ks: _metrics_for(ks)["f1_e2e"], n_boot=n_boot, seed=SEED + 26
                ),
            },
        }

    text = json.dumps(results, indent=2)
    print(text)
    if out_json:
        out_json.write_text(text + "\n", encoding="utf-8")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Leak-free blinded dual-annotator kit & statistical scorer.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init-sheets", help="Generate strictly leak-free blinded CSV sheets + sealed key")
    p_init.add_argument("--manifest", required=True)
    p_init.add_argument("--out-dir", required=True)
    p_init.add_argument("--sealed-key-dir", default=None)
    p_init.add_argument("--symlink-images", action="store_true")
    p_init.add_argument("--splits", nargs="+", choices=["dev", "locked"], default=["dev", "locked"])

    p_agr = sub.add_parser("agreement", help="Compute per-defect Cohen's kappa, Gwet's AC1 & cluster-bootstrap CIs")
    p_agr.add_argument("--annotator-a", required=True)
    p_agr.add_argument("--annotator-b", required=True)
    p_agr.add_argument("--key-file", default=None, help="Sealed blinding key JSON (required for anonymized blind_id sheets)")
    p_agr.add_argument("--bootstraps", type=int, default=DEFAULT_BOOTSTRAPS)
    p_agr.add_argument("--allow-partial", action="store_true")
    p_agr.add_argument("--out", default=None)

    p_eval = sub.add_parser("eval", help="Score FigSmith audit JSON vs adjudicated truth (3x3 table + cluster-bootstrap CIs)")
    p_eval.add_argument("--adjudicated", required=True)
    p_eval.add_argument("--audit-json", required=True)
    p_eval.add_argument("--key-file", default=None, help="Sealed blinding key JSON (required for anonymized blind_id sheets)")
    p_eval.add_argument("--bootstraps", type=int, default=DEFAULT_BOOTSTRAPS)
    p_eval.add_argument("--out", default=None)

    args = parser.parse_args()
    if args.cmd == "init-sheets":
        return cmd_init_sheets(
            Path(args.manifest),
            Path(args.out_dir),
            splits=tuple(args.splits),
            symlink_images=args.symlink_images,
            sealed_key_dir=Path(args.sealed_key_dir) if args.sealed_key_dir else None,
        )
    if args.cmd == "agreement":
        return cmd_agreement(
            Path(args.annotator_a),
            Path(args.annotator_b),
            Path(args.key_file) if args.key_file else None,
            Path(args.out) if args.out else None,
            n_boot=args.bootstraps,
            allow_partial=args.allow_partial,
        )
    if args.cmd == "eval":
        return cmd_eval(
            Path(args.adjudicated),
            Path(args.audit_json),
            Path(args.key_file) if args.key_file else None,
            Path(args.out) if args.out else None,
            n_boot=args.bootstraps,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
