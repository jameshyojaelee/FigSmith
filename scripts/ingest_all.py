#!/usr/bin/env python3
"""Master V1.0 native-SVG corpus ingestion orchestrator for FigSmith.
Runs all 5 resumable source ingestors (NIAID BioArt, Reactome v99, Health Icons, SciDraw, Bioicons),
exports the ontology & wet-lab synonym index, merges manifests + rejected audit logs,
and enforces the < 1.5 GB corpus disk budget (ZERO .pptx parsing, ZERO LibreOffice).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import ingest_bioicons
import ingest_healthicons
import ingest_niaid
import ingest_reactome
import ingest_scidraw
from ingest_common import (
    CORPUS_DIR,
    MAX_CORPUS_DISK_BYTES,
    RAW_DIR,
    VALID_VISUAL_CATEGORIES,
    check_disk_budget,
    classify_visual_category,
    dir_size_bytes,
    write_jsonl,
)


def merge_outputs(summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
    merged_manifest: List[Dict[str, Any]] = []
    seen_ids = set()
    seen_hashes = set()
    dedup_skipped = 0

    # Canonical source precedence order (Dossier 02 §1.10)
    source_dirs = [
        RAW_DIR / "niaid",
        RAW_DIR / "reactome",
        RAW_DIR / "healthicons",
        RAW_DIR / "scidraw",
        RAW_DIR / "bioicons",
    ]

    all_rejects: List[Dict[str, Any]] = []
    for sdir in source_dirs:
        rej_path = sdir / "rejected.jsonl"
        if rej_path.exists():
            for line in rej_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    all_rejects.append(json.loads(line))

        mpath = sdir / "manifest.json"
        if not mpath.exists():
            continue
        entries = json.loads(mpath.read_text(encoding="utf-8"))
        for ent in entries:
            iid = ent["meta"]["id"]
            h = ent.get("sha256_raw")
            if iid in seen_ids or (h and h in seen_hashes):
                dedup_skipped += 1
                all_rejects.append({
                    "source": ent["meta"]["source"],
                    "id": iid,
                    "title": ent["meta"]["title"],
                    "raw_license": ent["meta"]["raw_license"],
                    "reason": "dedup_exact_sha256_or_id",
                })
                continue
            seen_ids.add(iid)
            if h:
                seen_hashes.add(h)
            vcat = ent.get("visual_category")
            if vcat not in VALID_VISUAL_CATEGORIES:
                vcat = classify_visual_category(
                    ent["meta"]["source"],
                    ent["meta"].get("category", ""),
                    ent["meta"].get("title", ""),
                    (ent.get("semantics") or {}).get("synonyms", []),
                )
                ent["visual_category"] = vcat
            merged_manifest.append(ent)

    # Write combined raw manifest + audit trail inside RAW_DIR (keeps repo lean per R-15)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_manifest_path = RAW_DIR / "manifest_v1_raw.json"
    raw_manifest_path.write_text(
        json.dumps(merged_manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    write_jsonl(RAW_DIR / "rejected_audit.jsonl", all_rejects)

    by_source = Counter(e["meta"]["source"] for e in merged_manifest)
    by_license = Counter(e["meta"]["raw_license"] for e in merged_manifest)
    by_category = Counter(e["visual_category"] for e in merged_manifest)
    reject_by_reason = Counter(r.get("reason", "unknown").split(":")[0] for r in all_rejects)
    repo_corpus_bytes = dir_size_bytes(CORPUS_DIR)
    staging_bytes = dir_size_bytes(RAW_DIR)

    census = {
        "schema_version": "figsmith.corpus_census.v1",
        "staging_dir": str(RAW_DIR),
        "total_raw_candidates": len(merged_manifest),
        "exact_dedup_skipped": dedup_skipped,
        "by_source": dict(sorted(by_source.items())),
        "by_license": dict(sorted(by_license.items())),
        "by_category": dict(sorted(by_category.items())),
        "total_rejected_or_skipped": len(all_rejects),
        "reject_breakdown": dict(reject_by_reason),
        "staging_raw_disk_bytes": staging_bytes,
        "staging_raw_disk_mb": round(staging_bytes / (1024 * 1024), 2),
        "corpus_repo_disk_bytes": repo_corpus_bytes,
        "corpus_repo_disk_mb": round(repo_corpus_bytes / (1024 * 1024), 2),
        "disk_budget_mb": round(MAX_CORPUS_DISK_BYTES / (1024 * 1024), 1),
        "source_summaries": summaries,
    }
    (RAW_DIR / "census_summary.json").write_text(
        json.dumps(census, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return census


def main() -> int:
    ap = argparse.ArgumentParser(description="Run FigSmith 5-source native-SVG corpus ingestion (staged in /tmp)")
    ap.add_argument("--niaid", type=int, default=0, help="NIAID BioArt target count (0 = all)")
    ap.add_argument("--niaid-hra", type=int, default=999, help="NIAID Col-2 HRA target count")
    ap.add_argument("--reactome", type=int, default=650, help="Reactome v99 target count (0 = all)")
    ap.add_argument("--healthicons", type=int, default=0, help="Health Icons CC0 target count (0 = all)")
    ap.add_argument("--healthicons-mode", choices=["api", "tarball"], default="tarball")
    ap.add_argument("--scidraw", type=int, default=0, help="SciDraw vector target count (0 = all)")
    ap.add_argument("--bioicons", type=int, default=None, help="Override both Bioicons Servier & Community (0 = all)")
    ap.add_argument("--bioicons-servier", type=int, default=0, help="Bioicons Servier target count (0 = all)")
    ap.add_argument("--bioicons-community", type=int, default=0, help="Bioicons Community target count (0 = all)")
    ap.add_argument("--bioicons-mode", choices=["tarball", "api"], default="tarball")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    s_lim = args.bioicons if args.bioicons is not None else args.bioicons_servier
    c_lim = args.bioicons if args.bioicons is not None else args.bioicons_community

    summaries = [
        ingest_niaid.run(limit=args.niaid, hra_target=args.niaid_hra, workers=min(args.workers, 6)),
        ingest_reactome.run(limit=args.reactome, workers=args.workers),
        ingest_healthicons.run(limit=args.healthicons, mode=args.healthicons_mode, workers=args.workers),
        ingest_scidraw.run(limit=args.scidraw, workers=args.workers),
        ingest_bioicons.run(
            servier_limit=s_lim,
            community_limit=c_lim,
            workers=args.workers,
            mode=args.bioicons_mode,
        ),
    ]

    census = merge_outputs(summaries)
    check_disk_budget()
    print(f"\n=== FigSmith V1.1 Raw Corpus Ingestion Complete (staged in {RAW_DIR}) ===")
    print(f"Total clean raw SVG candidates: {census['total_raw_candidates']}")
    print(f"By source:   {census['by_source']}")
    print(f"By license:  {census['by_license']}")
    print(f"By category: {census['by_category']}")
    print(f"Rejects/skips logged ({census['total_rejected_or_skipped']}): {census['reject_breakdown']}")
    print(f"Staging disk: {census['staging_raw_disk_mb']} MB | Repo corpus/ disk: {census['corpus_repo_disk_mb']} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
