#!/usr/bin/env python3
"""Run figsmith audit --json across all 95 corpus templates and emit compact JSON report."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]


def resolve_figsmith_bin(repo_root: Path, explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    if os.environ.get("FIGSMITH_BIN"):
        candidates.append(Path(os.environ["FIGSMITH_BIN"]).expanduser())
    candidates.extend([
        repo_root / "target" / "release" / "figsmith",
        repo_root / "target" / "debug" / "figsmith",
    ])
    wb = shutil.which("figsmith")
    if wb:
        candidates.append(Path(wb))
    for c in candidates:
        if c.exists() and os.access(c, os.X_OK):
            return c.resolve()
    return candidates[0].resolve() if candidates else (repo_root / "target" / "release" / "figsmith")


V1_DIRS = {"pathways", "plates", "workflows"}


def directory_to_category(directory: str) -> str:
    if directory in V1_DIRS:
        return "v1"
    return directory


def audit_one(binary: str, repo_root: Path, rel_path: str) -> dict[str, Any]:
    abs_path = repo_root / "corpus" / "templates" / rel_path
    proc = subprocess.run(
        [binary, "audit", str(abs_path), "--json"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    if proc.returncode not in (0, 4):
        raise RuntimeError(
            f"Audit failed unexpectedly for {rel_path} (rc={proc.returncode}): {proc.stderr.strip()}"
        )
    report = json.loads(proc.stdout)
    directory = rel_path.split("/", 1)[0]
    errors = report.get("errors", [])
    warnings = report.get("warnings", [])
    checks = report.get("checks", [])

    error_rules = sorted({e["rule"] for e in errors if "rule" in e})
    warning_rules = sorted({w["rule"] for w in warnings if "rule" in w})
    all_rules = sorted(set(error_rules) | set(warning_rules))
    incomplete_reasons = sorted(
        {
            f"{c['rule']}:{c.get('reason') or 'unknown'}"
            for c in checks
            if c.get("status") == "incomplete"
        }
    )

    return {
        "file": rel_path,
        "directory": directory,
        "category": directory_to_category(directory),
        "preset": report.get("preset"),
        "status": report.get("status"),
        "score": report.get("score"),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "rule_codes": all_rules,
        "error_rule_codes": error_rules,
        "warning_rule_codes": warning_rules,
        "incomplete_reasons": incomplete_reasons,
        "_raw_errors": errors,
        "_raw_warnings": warnings,
        "_raw_checks": checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", default=None, help="FigSmith CLI binary (default: $FIGSMITH_BIN or target/release/figsmith)")
    parser.add_argument("--repo-root", default=str(DEFAULT_REPO_ROOT))
    parser.add_argument("--out", default=None, help="Output JSON path (default: <repo-root>/paper/data/templates_95_postfix.json)")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 4))
    args = parser.parse_args()

    repo_root = Path(args.repo_root).expanduser().resolve()
    binary_path = resolve_figsmith_bin(repo_root, args.binary)
    out_path = Path(args.out).expanduser().resolve() if args.out else (repo_root / "paper" / "data" / "templates_95_postfix.json")
    templates_dir = repo_root / "corpus" / "templates"
    rel_paths = sorted(
        str(p.relative_to(templates_dir))
        for p in templates_dir.rglob("*.figsmith")
    )

    commit_full = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=str(repo_root), text=True
    ).strip()
    commit_short = subprocess.check_output(
        ["git", "rev-parse", "--short=7", "HEAD"], cwd=str(repo_root), text=True
    ).strip()
    git_dirty = bool(
        subprocess.check_output(["git", "status", "--porcelain"], cwd=str(repo_root), text=True).strip()
    )
    binary_sha256 = hashlib.sha256(binary_path.read_bytes()).hexdigest() if binary_path.exists() else None

    results_by_file: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        fut_map = {
            ex.submit(audit_one, str(binary_path), repo_root, rp): rp for rp in rel_paths
        }
        for fut in concurrent.futures.as_completed(fut_map):
            rp = fut_map[fut]
            results_by_file[rp] = fut.result()

    ordered_raw = [results_by_file[rp] for rp in rel_paths]

    status_counts = Counter()
    null_score_count = 0
    by_category: dict[str, dict[str, int]] = {}
    by_directory: dict[str, dict[str, int]] = {}

    rule_error_templates = Counter()
    rule_warning_templates = Counter()
    rule_any_templates = Counter()
    rule_incomplete_templates = Counter()
    rule_complete_templates = Counter()
    rule_not_applicable_templates = Counter()
    rule_error_findings = Counter()
    rule_warning_findings = Counter()

    compact_templates: list[dict[str, Any]] = []
    for rec in ordered_raw:
        st = rec["status"]
        cat = rec["category"]
        d = rec["directory"]
        is_null = rec["score"] is None

        status_counts[st] += 1
        if is_null:
            null_score_count += 1

        for bucket_map, key in ((by_category, cat), (by_directory, d)):
            if key not in bucket_map:
                bucket_map[key] = {
                    "total": 0,
                    "pass": 0,
                    "review": 0,
                    "blocked": 0,
                    "incomplete": 0,
                    "null_score": 0,
                }
            bucket_map[key]["total"] += 1
            bucket_map[key][st] = bucket_map[key].get(st, 0) + 1
            if is_null:
                bucket_map[key]["null_score"] += 1

        for r in rec["error_rule_codes"]:
            rule_error_templates[r] += 1
        for r in rec["warning_rule_codes"]:
            rule_warning_templates[r] += 1
        for r in rec["rule_codes"]:
            rule_any_templates[r] += 1
        for c in rec["_raw_checks"]:
            cr = c.get("rule")
            cs = c.get("status")
            if not cr:
                continue
            if cs == "complete":
                rule_complete_templates[cr] += 1
            elif cs == "not_applicable":
                rule_not_applicable_templates[cr] += 1
            elif cs == "incomplete":
                rule_incomplete_templates[cr] += 1

        for e in rec["_raw_errors"]:
            if "rule" in e:
                rule_error_findings[e["rule"]] += 1
        for w in rec["_raw_warnings"]:
            if "rule" in w:
                rule_warning_findings[w["rule"]] += 1

        compact_templates.append(
            {
                "file": rec["file"],
                "directory": rec["directory"],
                "category": rec["category"],
                "preset": rec["preset"],
                "status": rec["status"],
                "score": rec["score"],
                "error_count": rec["error_count"],
                "warning_count": rec["warning_count"],
                "rule_codes": rec["rule_codes"],
                "error_rule_codes": rec["error_rule_codes"],
                "warning_rule_codes": rec["warning_rule_codes"],
                "incomplete_reasons": rec["incomplete_reasons"],
            }
        )

    all_rule_ids = [f"FIG-{i:03d}" for i in range(1, 16)]
    extra_rules = sorted(
        (
            set(rule_any_templates)
            | set(rule_incomplete_templates)
            | set(rule_error_findings)
            | set(rule_warning_findings)
        )
        - set(all_rule_ids)
    )
    rule_summary: dict[str, dict[str, int]] = {}
    for r in all_rule_ids + extra_rules:
        if (
            rule_any_templates[r]
            or rule_incomplete_templates[r]
            or rule_error_findings[r]
            or rule_warning_findings[r]
        ):
            rule_summary[r] = {
                "error_templates": rule_error_templates[r],
                "warning_templates": rule_warning_templates[r],
                "any_finding_templates": rule_any_templates[r],
                "incomplete_templates": rule_incomplete_templates[r],
                "error_findings": rule_error_findings[r],
                "warning_findings": rule_warning_findings[r],
            }

    rule_applicability: dict[str, dict[str, int]] = {}
    for r in all_rule_ids:
        rule_applicability[r] = {
            "complete": rule_complete_templates[r],
            "not_applicable": rule_not_applicable_templates[r],
            "incomplete": rule_incomplete_templates[r],
        }

    # Inventory corpus template composition directly from disk
    total_nodes = 0
    total_icons = 0
    zero_attr_templates = 0
    templates_with_linked_panel = 0
    templates_with_scale_bar = 0
    templates_with_provenance = 0
    templates_with_data_plot = 0
    templates_with_protein = 0
    for rp in rel_paths:
        d = json.loads((templates_dir / rp).read_text(encoding="utf-8"))
        nodes = d.get("nodes", {})
        total_nodes += len(nodes)
        total_icons += sum(1 for n in nodes.values() if n.get("type") == "icon")
        if any(n.get("type") == "linked_panel" for n in nodes.values()):
            templates_with_linked_panel += 1
        if any(n.get("type") == "scale_bar" for n in nodes.values()):
            templates_with_scale_bar += 1
        if any(n.get("type") == "data_plot" for n in nodes.values()):
            templates_with_data_plot += 1
        if any(n.get("type") == "parametric_protein" for n in nodes.values()):
            templates_with_protein += 1
        if d.get("provenance"):
            templates_with_provenance += 1
        attrs = d.get("attribution", {})
        if all(bool(a.get("zero_attribution_eligible", False)) for a in attrs.values()):
            zero_attr_templates += 1

    payload = {
        "commit_sha": commit_short,
        "commit_sha_full": commit_full,
        "git_dirty": git_dirty,
        "binary": str(binary_path),
        "binary_sha256": binary_sha256,
        "total_templates": len(compact_templates),
        "corpus_inventory": {
            "total_nodes": total_nodes,
            "total_icon_placements": total_icons,
            "zero_attribution_templates": zero_attr_templates,
            "templates_with_linked_panel": templates_with_linked_panel,
            "templates_with_scale_bar": templates_with_scale_bar,
            "templates_with_provenance": templates_with_provenance,
            "templates_with_data_plot": templates_with_data_plot,
            "templates_with_parametric_protein": templates_with_protein,
        },
        "summary": {
            "by_status": {
                "pass": status_counts["pass"],
                "review": status_counts["review"],
                "blocked": status_counts["blocked"],
                "incomplete": status_counts["incomplete"],
                "null_score": null_score_count,
            },
            "by_category": dict(sorted(by_category.items())),
            "by_directory": dict(sorted(by_directory.items())),
            "by_rule_code": rule_summary,
            "per_rule_applicability": rule_applicability,
        },
        "templates": compact_templates,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(compact_templates)} templates)")
    print(json.dumps(payload["summary"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
