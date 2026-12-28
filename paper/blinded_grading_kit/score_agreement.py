#!/usr/bin/env python3
"""Inter-rater reliability (Cohen's kappa, Gwet's AC1) and post-adjudication FigSmith evaluation.

Usage:
  1. Generate strictly blinded annotator CSVs from paper/manifests/pmc_600.json:
       python score_agreement.py init-sheets --manifest ../manifests/pmc_600.json --out-dir .

  2. Compute pre-adjudication inter-rater agreement between Annotator A and Annotator B:
       python score_agreement.py agreement --annotator-a annotator_A_dev_120.csv --annotator-b annotator_B_dev_120.csv

  3. Evaluate automated FigSmith audit JSON against adjudicated human consensus CSV:
       python score_agreement.py eval --adjudicated adjudicated_dev_120.csv --audit-json ../data/pmc_120_dev_audit.json
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
from collections import Counter
from pathlib import Path
from typing import Any

SEED = 20261228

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

# Mapping from human rubric defect columns to corresponding FigSmith Reviewer #2 rule(s)
RUBRIC_TO_FIGSMITH_RULES: dict[str, list[str]] = {
    "low_dpi_pixelation": ["FIG-003"],
    "missing_illegible_scale_bar": ["FIG-009"],
    "cvd_red_green_ambiguity": ["FIG-004"],
    "clipped_overlapping_tiny_labels": ["FIG-001", "FIG-005"],
    "contrast_failure": ["FIG-008"],
    "aspect_distortion": ["FIG-003", "FIG-015"],
    "missing_incomplete_panel_labels": ["FIG-007", "FIG-015"],
    "potential_panel_duplication": ["FIG-013"],
}


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> list[float]:
    if n <= 0:
        return [0.0, 0.0]
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def norm_label(val: str | None) -> str:
    s = (val or "").strip().upper()
    if s in ("0", "1", "U"):
        return s
    return ""


def cohens_kappa(a: list[str], b: list[str], categories: list[str]) -> float | None:
    n = len(a)
    if n == 0:
        return None
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca = Counter(a)
    cb = Counter(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in categories)
    if abs(1.0 - pe) < 1e-12:
        return 1.0 if abs(po - 1.0) < 1e-12 else 0.0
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
        return 1.0 if abs(po - 1.0) < 1e-12 else 0.0
    return (po - pe) / (1.0 - pe)


def load_sheet(path: Path) -> dict[str, dict[str, str]]:
    """Index sheet by (pmcid, figure_id) so independently randomized A/B sheets align cleanly."""
    rows: dict[str, dict[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            key = f"{row['pmcid']}::{row['figure_id']}"
            rows[key] = row
    return rows


def cmd_init_sheets(manifest_path: Path, out_dir: Path) -> int:
    """Generate strictly blinded annotator A and B CSVs for dev (120) and locked (480).

    ZERO FigSmith outputs, scores, or predictions are included anywhere.
    """
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    raw_root = Path(manifest["raw_storage_root"]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "blind_id",
        "pmcid",
        "figure_id",
        "image_path",
        "caption_excerpt",
        *DEFECT_COLUMNS,
        "notes",
    ]

    for split, expected_n in (("dev", 120), ("locked", 480)):
        recs = [r for r in manifest["records"] if r["split"] == split]
        assert len(recs) == expected_n, f"Expected {expected_n} for {split}, got {len(recs)}"
        for annotator in ("A", "B"):
            rng = random.Random(f"{SEED}:blind:{split}:{annotator}")
            shuffled = list(recs)
            rng.shuffle(shuffled)
            csv_path = out_dir / f"annotator_{annotator}_{split}_{expected_n}.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=fieldnames)
                writer.writeheader()
                for idx, r in enumerate(shuffled, start=1):
                    row = {
                        "blind_id": f"{split.upper()}-{annotator}-{idx:04d}",
                        "pmcid": r["pmcid"],
                        "figure_id": r["figure_id"],
                        "image_path": str(raw_root / r["local_relpath"]),
                        "caption_excerpt": r.get("caption_excerpt", ""),
                        "notes": "",
                    }
                    for col in DEFECT_COLUMNS:
                        row[col] = ""
                    writer.writerow(row)
            print(f"Wrote blinded sheet: {csv_path} ({len(shuffled)} rows)")
    return 0


def cmd_agreement(path_a: Path, path_b: Path, out_json: Path | None) -> int:
    sa = load_sheet(path_a)
    sb = load_sheet(path_b)
    common_keys = sorted(set(sa) & set(sb))
    if not common_keys:
        raise RuntimeError("No overlapping (pmcid, figure_id) rows between Annotator A and B!")

    report: dict[str, Any] = {
        "n_aligned_figures": len(common_keys),
        "annotator_a": str(path_a),
        "annotator_b": str(path_b),
        "per_defect": {},
    }

    pooled_bin_a: list[str] = []
    pooled_bin_b: list[str] = []
    pooled_tri_a: list[str] = []
    pooled_tri_b: list[str] = []

    for col in DEFECT_COLUMNS:
        tri_a, tri_b = [], []
        bin_a, bin_b = [], []
        missing = 0
        for k in common_keys:
            va = norm_label(sa[k].get(col))
            vb = norm_label(sb[k].get(col))
            if not va or not vb:
                missing += 1
                continue
            tri_a.append(va)
            tri_b.append(vb)
            if va in ("0", "1") and vb in ("0", "1"):
                bin_a.append(va)
                bin_b.append(vb)

        pooled_tri_a.extend(tri_a)
        pooled_tri_b.extend(tri_b)
        pooled_bin_a.extend(bin_a)
        pooled_bin_b.extend(bin_b)

        k_tri = cohens_kappa(tri_a, tri_b, ["0", "1", "U"])
        ac1_tri = gwets_ac1(tri_a, tri_b, ["0", "1", "U"])
        k_bin = cohens_kappa(bin_a, bin_b, ["0", "1"])
        ac1_bin = gwets_ac1(bin_a, bin_b, ["0", "1"])
        raw_bin = (
            sum(1 for x, y in zip(bin_a, bin_b) if x == y) / len(bin_a) if bin_a else None
        )
        raw_tri = (
            sum(1 for x, y in zip(tri_a, tri_b) if x == y) / len(tri_a) if tri_a else None
        )
        report["per_defect"][col] = {
            "n_graded_both": len(tri_a),
            "n_missing": missing,
            "n_both_assessable_binary": len(bin_a),
            "raw_agreement_3class": round(raw_tri, 4) if raw_tri is not None else None,
            "cohens_kappa_3class": round(k_tri, 4) if k_tri is not None else None,
            "gwets_ac1_3class": round(ac1_tri, 4) if ac1_tri is not None else None,
            "raw_agreement_binary": round(raw_bin, 4) if raw_bin is not None else None,
            "cohens_kappa_binary": round(k_bin, 4) if k_bin is not None else None,
            "gwets_ac1_binary": round(ac1_bin, 4) if ac1_bin is not None else None,
            "prevalence_pos_a": sum(1 for x in bin_a if x == "1"),
            "prevalence_pos_b": sum(1 for x in bin_b if x == "1"),
            "discordant_count": sum(1 for x, y in zip(tri_a, tri_b) if x != y),
        }

    report["pooled"] = {
        "n_pairs_3class": len(pooled_tri_a),
        "cohens_kappa_3class": (
            round(cohens_kappa(pooled_tri_a, pooled_tri_b, ["0", "1", "U"]) or 0.0, 4)
            if pooled_tri_a
            else None
        ),
        "gwets_ac1_3class": (
            round(gwets_ac1(pooled_tri_a, pooled_tri_b, ["0", "1", "U"]) or 0.0, 4)
            if pooled_tri_a
            else None
        ),
        "n_pairs_binary": len(pooled_bin_a),
        "cohens_kappa_binary": (
            round(cohens_kappa(pooled_bin_a, pooled_bin_b, ["0", "1"]) or 0.0, 4)
            if pooled_bin_a
            else None
        ),
        "gwets_ac1_binary": (
            round(gwets_ac1(pooled_bin_a, pooled_bin_b, ["0", "1"]) or 0.0, 4)
            if pooled_bin_a
            else None
        ),
    }

    text = json.dumps(report, indent=2)
    print(text)
    if out_json:
        out_json.write_text(text + "\n", encoding="utf-8")
    return 0


def cmd_eval(adjudicated_csv: Path, audit_json: Path, out_json: Path | None) -> int:
    """Compute post-adjudication Precision/Recall/F1 with 95% Wilson CIs vs FigSmith audit output."""
    human = load_sheet(adjudicated_csv)
    audit_data = json.loads(audit_json.read_text(encoding="utf-8"))
    by_key = {f"{f['pmcid']}::{f['figure_id']}": f for f in audit_data.get("figures", [])}

    common = sorted(set(human) & set(by_key))
    results: dict[str, Any] = {
        "n_evaluated": len(common),
        "adjudicated_csv": str(adjudicated_csv),
        "audit_json": str(audit_json),
        "per_defect": {},
    }

    for col, rules in RUBRIC_TO_FIGSMITH_RULES.items():
        tp = fp = tn = fn = n_human_u = n_auto_u = 0
        for k in common:
            hl = norm_label(human[k].get(col))
            if hl not in ("0", "1"):
                n_human_u += 1
                continue
            fig_audit = by_key[k]["audit"]
            checks = fig_audit.get("checks", {})
            # Check if at least one mapped FigSmith rule was assessable (`complete`)
            assessable = any(checks.get(r, {}).get("status") == "complete" for r in rules)
            if not assessable:
                n_auto_u += 1
                continue
            triggered = any(
                f["rule"] in rules
                for f in (fig_audit.get("errors", []) + fig_audit.get("warnings", []))
            )
            pos = hl == "1"
            if pos and triggered:
                tp += 1
            elif not pos and triggered:
                fp += 1
            elif not pos and not triggered:
                tn += 1
            else:
                fn += 1

        prec = tp / (tp + fp) if (tp + fp) > 0 else None
        rec = tp / (tp + fn) if (tp + fn) > 0 else None
        f1 = (2 * prec * rec / (prec + rec)) if (prec and rec and (prec + rec) > 0) else None
        results["per_defect"][col] = {
            "mapped_rules": rules,
            "n_scored": tp + fp + tn + fn,
            "n_human_unassessable": n_human_u,
            "n_figsmith_unassessable": n_auto_u,
            "TP": tp,
            "FP": fp,
            "TN": tn,
            "FN": fn,
            "precision": round(prec, 4) if prec is not None else None,
            "precision_ci95": wilson_ci(tp, tp + fp) if (tp + fp) > 0 else None,
            "recall": round(rec, 4) if rec is not None else None,
            "recall_ci95": wilson_ci(tp, tp + fn) if (tp + fn) > 0 else None,
            "f1": round(f1, 4) if f1 is not None else None,
        }

    text = json.dumps(results, indent=2)
    print(text)
    if out_json:
        out_json.write_text(text + "\n", encoding="utf-8")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Blinded dual-annotator kit & scoring utility.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init-sheets", help="Generate strictly blinded CSV sheets from manifest")
    p_init.add_argument("--manifest", required=True)
    p_init.add_argument("--out-dir", required=True)

    p_agr = sub.add_parser("agreement", help="Compute Cohen's kappa and Gwet's AC1")
    p_agr.add_argument("--annotator-a", required=True)
    p_agr.add_argument("--annotator-b", required=True)
    p_agr.add_argument("--out", default=None)

    p_eval = sub.add_parser("eval", help="Score FigSmith audit JSON against adjudicated ground truth")
    p_eval.add_argument("--adjudicated", required=True)
    p_eval.add_argument("--audit-json", required=True)
    p_eval.add_argument("--out", default=None)

    args = parser.parse_args()
    if args.cmd == "init-sheets":
        return cmd_init_sheets(Path(args.manifest), Path(args.out_dir))
    if args.cmd == "agreement":
        return cmd_agreement(
            Path(args.annotator_a), Path(args.annotator_b), Path(args.out) if args.out else None
        )
    if args.cmd == "eval":
        return cmd_eval(
            Path(args.adjudicated), Path(args.audit_json), Path(args.out) if args.out else None
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
