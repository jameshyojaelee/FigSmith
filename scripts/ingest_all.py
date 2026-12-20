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
from ingest_common import CORPUS_DIR, MAX_CORPUS_DISK_BYTES, RAW_DIR, check_disk_budget, dir_size_bytes, write_jsonl
from ontology_synonyms import export_synonym_dictionary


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
            merged_manifest.append(ent)

    # Export ontology synonym dictionary
    export_synonym_dictionary(CORPUS_DIR / "ontology_synonyms.json")

    # Write combined raw manifest + audit trail
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_manifest_path = RAW_DIR / "manifest_v1_raw.json"
    raw_manifest_path.write_text(
        json.dumps(merged_manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    write_jsonl(CORPUS_DIR / "rejected_audit.jsonl", all_rejects)

    by_source = Counter(e["meta"]["source"] for e in merged_manifest)
    by_license = Counter(e["meta"]["raw_license"] for e in merged_manifest)
    reject_by_reason = Counter(r.get("reason", "unknown").split(":")[0] for r in all_rejects)
    disk_bytes = dir_size_bytes(CORPUS_DIR)

    census = {
        "schema_version": "figsmith.corpus_census.v1",
        "total_raw_candidates": len(merged_manifest),
        "exact_dedup_skipped": dedup_skipped,
        "by_source": dict(by_source),
        "by_license": dict(by_license),
        "total_rejected_or_skipped": len(all_rejects),
        "reject_breakdown": dict(reject_by_reason),
        "corpus_raw_disk_bytes": disk_bytes,
        "corpus_raw_disk_mb": round(disk_bytes / (1024 * 1024), 2),
        "disk_budget_mb": round(MAX_CORPUS_DISK_BYTES / (1024 * 1024), 1),
        "source_summaries": summaries,
    }
    (CORPUS_DIR / "census_summary.json").write_text(
        json.dumps(census, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return census


def main() -> int:
    ap = argparse.ArgumentParser(description="Run V1.0 FigSmith 5-source native-SVG corpus ingestion")
    ap.add_argument("--niaid", type=int, default=260, help="NIAID BioArt target count (0 = all)")
    ap.add_argument("--niaid-hra", type=int, default=20, help="NIAID Col-2 HRA target count")
    ap.add_argument("--reactome", type=int, default=320, help="Reactome v99 target count (0 = all)")
    ap.add_argument("--healthicons", type=int, default=260, help="Health Icons CC0 target count (0 = all)")
    ap.add_argument("--healthicons-mode", choices=["api", "tarball"], default="api")
    ap.add_argument("--scidraw", type=int, default=180, help="SciDraw vector target count (0 = all)")
    ap.add_argument("--bioicons-servier", type=int, default=140, help="Bioicons Servier target count")
    ap.add_argument("--bioicons-community", type=int, default=160, help="Bioicons Community target count")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    summaries = [
        ingest_niaid.run(limit=args.niaid, hra_target=args.niaid_hra, workers=min(args.workers, 6)),
        ingest_reactome.run(limit=args.reactome, workers=args.workers),
        ingest_healthicons.run(limit=args.healthicons, mode=args.healthicons_mode, workers=args.workers),
        ingest_scidraw.run(limit=args.scidraw, workers=args.workers),
        ingest_bioicons.run(
            servier_limit=args.bioicons_servier,
            community_limit=args.bioicons_community,
            workers=args.workers,
        ),
    ]

    census = merge_outputs(summaries)
    check_disk_budget()
    print("\n=== FigSmith V1.0 Raw Corpus Ingestion Complete ===")
    print(f"Total clean raw SVG candidates: {census['total_raw_candidates']}")
    print(f"By source:  {census['by_source']}")
    print(f"By license: {census['by_license']}")
    print(f"Rejects/skips logged ({census['total_rejected_or_skipped']}): {census['reject_breakdown']}")
    print(f"Raw corpus disk usage: {census['corpus_raw_disk_mb']} MB (budget < 1500 MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
