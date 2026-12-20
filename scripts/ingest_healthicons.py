#!/usr/bin/env python3
"""Resumable Health Icons (CC0-1.0) bio/clinical subset ingestor (V1.0 native-SVG source #3).
- Fetches strictly via GitHub raw API (`public/icons/meta-data.json` + filtered SVGs) or
  sparse streaming tarball (`--mode tarball`) — NEVER clones the 600 MB git repository!
- Strictly enforces CC0-1.0 (`zero_attribution_eligible: true`) per Ruling R-17.
- Filters strictly to biomedical/clinical categories (excluding non-bio vehicles/places/typography).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import io
import json
import tarfile
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ingest_common import (
    RAW_DIR,
    check_disk_budget,
    check_trademark,
    classify_visual_category,
    fetch_bytes,
    fetch_json,
    find_cached_raw_svg,
    preflight_svg_bytes,
    safe_slug,
    save_resumable_svg,
    sha256_hex,
    write_jsonl,
)
from ontology_synonyms import enrich_semantics

OUT_DIR = RAW_DIR / "healthicons"
SVG_DIR = OUT_DIR / "svgs"

# Bio/clinical allowlisted Health Icons categories (excludes vehicles/war Tank, places, typography, etc.)
BIO_CLINICAL_CATEGORIES = frozenset({
    "body",
    "blood",
    "conditions",
    "diagnostics",
    "devices",
    "medications",
    "ppe",
    "specialties",
    "zoonoses",
    "graphs",
    "people",
})

# Bio-relevant subset within generic `symbols` category
BIO_SYMBOL_KEYWORDS = (
    "bio", "dna", "cell", "gene", "lab", "clinical", "medical", "health", "virus",
    "micro", "blood", "heart", "brain", "pill", "vaccine", "hazard", "radioactive",
    "molecule", "test", "sample", "cohort", "alert", "check", "data",
)


def is_bio_clinical_entry(entry: Dict[str, Any]) -> bool:
    cat = str(entry.get("category") or "").strip().lower()
    if cat in BIO_CLINICAL_CATEGORIES:
        return True
    if cat == "symbols":
        hay = f"{entry.get('id', '')} {entry.get('title', '')} {' '.join(entry.get('tags') or [])}".lower()
        return any(k in hay for k in BIO_SYMBOL_KEYWORDS)
    return False


def select_stratified(entries: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    if limit <= 0 or limit >= len(entries):
        return entries
    by_cat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for e in entries:
        by_cat[str(e.get("category") or "other")].append(e)

    priority = [
        "body", "blood", "diagnostics", "devices", "conditions",
        "medications", "ppe", "zoonoses", "specialties", "graphs", "people", "symbols",
    ]
    cat_order = [c for c in priority if c in by_cat] + [c for c in sorted(by_cat) if c not in priority]
    cursors = {c: 0 for c in cat_order}
    picked: List[Dict[str, Any]] = []
    while len(picked) < limit:
        progressed = False
        for c in cat_order:
            if len(picked) >= limit:
                break
            idx = cursors[c]
            if idx < len(by_cat[c]):
                picked.append(by_cat[c][idx])
                cursors[c] += 1
                progressed = True
        if not progressed:
            break
    return picked


def build_manifest_entry(
    entry: Dict[str, Any],
    style: str,
    svg_bytes: bytes,
    source_url: str,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    cat = str(entry.get("category") or "clinical").strip()
    raw_id = str(entry.get("id") or "icon").strip()
    title = str(entry.get("title") or raw_id.replace("_", " ").replace("-", " ").title()).strip()
    icon_id = f"healthicons_{safe_slug(cat)}_{safe_slug(raw_id)}"

    tm = check_trademark(icon_id, title, "Health Icons")
    if tm:
        return None, {
            "source": "healthicons",
            "id": icon_id,
            "title": title,
            "raw_license": "CC0-1.0",
            "reason": f"reject_trademark:{tm}",
        }

    cleaned, rej = preflight_svg_bytes(svg_bytes)
    if rej or cleaned is None:
        return None, {
            "source": "healthicons",
            "id": icon_id,
            "title": title,
            "raw_license": "CC0-1.0",
            "reason": f"reject_{rej}",
        }

    svg_path = SVG_DIR / f"{icon_id}.svg"
    if not svg_path.exists() or svg_path.stat().st_size != len(cleaned):
        save_resumable_svg(svg_path, cleaned)

    tags = [str(t) for t in (entry.get("tags") or []) if not str(t).startswith("dhis2:")]
    if cat and cat not in tags:
        tags.append(cat)
    sem = enrich_semantics(title, cat, "healthicons", tags)
    visual_cat = classify_visual_category("healthicons", cat, title, tags)

    return {
        "file": f"healthicons/svgs/{icon_id}.svg",
        "visual_category": visual_cat,
        "meta": {
            "id": icon_id,
            "title": title[:48],
            "source": "healthicons",
            "source_url": source_url,
            "author": "Health Icons (Resolve to Save Lives)",
            "raw_license": "CC0-1.0",
            "collection": f"Health Icons ({style})",
            "category": cat,
            "prior_modifications": ["Ingested verbatim from Health Icons (CC0-1.0)"],
            "preserve_semantic_colors": False,
        },
        "semantics": sem,
        "sha256_raw": sha256_hex(cleaned),
        "raw_bytes": len(cleaned),
    }, None


def run_api_mode(selected: List[Dict[str, Any]], style: str, workers: int) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    def worker(entry: Dict[str, Any]):
        cat = str(entry.get("category") or "clinical").strip()
        raw_id = str(entry.get("id") or "").strip()
        path_rel = str(entry.get("path") or f"{cat}/{raw_id}").strip("/")
        url = (
            "https://raw.githubusercontent.com/resolvetosavelives/healthicons/main/"
            f"public/icons/svg/{style}/{urllib.parse.quote(path_rel, safe='/')}.svg"
        )
        icon_id = f"healthicons_{safe_slug(cat)}_{safe_slug(raw_id)}"
        cached = find_cached_raw_svg(f"healthicons/svgs/{icon_id}.svg")
        if cached is not None:
            raw_bytes = cached
        else:
            try:
                raw_bytes = fetch_bytes(url, timeout=15)
            except Exception as exc:
                return None, {
                    "source": "healthicons",
                    "id": icon_id,
                    "title": str(entry.get("title") or raw_id),
                    "raw_license": "CC0-1.0",
                    "reason": f"download_error:{exc}",
                }
        return build_manifest_entry(entry, style, raw_bytes, url)

    manifest: List[Dict[str, Any]] = []
    rejects: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for ent, rej in ex.map(worker, selected):
            if ent:
                manifest.append(ent)
            elif rej:
                rejects.append(rej)
    return manifest, rejects


def run_tarball_mode(selected: List[Dict[str, Any]], style: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Stream GitHub archive tarball in memory and extract ONLY filtered bio/clinical SVGs (zero .git!)."""
    manifest: List[Dict[str, Any]] = []
    rejects: List[Dict[str, Any]] = []
    wanted: Dict[str, Dict[str, Any]] = {}
    for e in selected:
        cat = str(e.get("category") or "clinical").strip()
        raw_id = str(e.get("id") or "").strip()
        path_rel = str(e.get("path") or f"{cat}/{raw_id}").strip("/")
        rel_repo = f"public/icons/svg/{style}/{path_rel}.svg"
        icon_id = f"healthicons_{safe_slug(cat)}_{safe_slug(raw_id)}"
        cached = find_cached_raw_svg(f"healthicons/svgs/{icon_id}.svg")
        if cached is not None:
            url = f"https://raw.githubusercontent.com/resolvetosavelives/healthicons/main/{rel_repo}"
            ent, rej = build_manifest_entry(e, style, cached, url)
            if ent:
                manifest.append(ent)
            elif rej:
                rejects.append(rej)
        else:
            wanted[rel_repo] = e

    if not wanted:
        return manifest, rejects

    tar_bytes = fetch_bytes(
        "https://codeload.github.com/resolvetosavelives/healthicons/tar.gz/refs/heads/main",
        timeout=60,
    )
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            parts = member.name.split("/", 1)
            if len(parts) < 2:
                continue
            rel = parts[1]
            if rel in wanted:
                e = wanted[rel]
                fobj = tf.extractfile(member)
                if fobj is None:
                    continue
                url = f"https://raw.githubusercontent.com/resolvetosavelives/healthicons/main/{rel}"
                ent, rej = build_manifest_entry(e, style, fobj.read(), url)
                if ent:
                    manifest.append(ent)
                elif rej:
                    rejects.append(rej)
    return manifest, rejects


def run(limit: int = 0, style: str = "filled", mode: str = "tarball", workers: int = 10) -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    check_disk_budget()

    print("[HealthIcons] Fetching public/icons/meta-data.json (zero git clone)...")
    meta_list = fetch_json(
        "https://raw.githubusercontent.com/resolvetosavelives/healthicons/main/public/icons/meta-data.json",
        timeout=20,
    )

    bio_entries: List[Dict[str, Any]] = []
    rejects: List[Dict[str, Any]] = []
    skipped_cats = Counter()

    for e in meta_list:
        if is_bio_clinical_entry(e):
            bio_entries.append(e)
        else:
            cat = str(e.get("category") or "unknown")
            skipped_cats[cat] += 1
            rejects.append({
                "source": "healthicons",
                "id": f"healthicons_{safe_slug(cat)}_{safe_slug(str(e.get('id') or ''))}",
                "title": str(e.get("title") or e.get("id") or ""),
                "raw_license": "CC0-1.0",
                "reason": f"skip_non_bio_category:{cat}",
            })

    selected = select_stratified(bio_entries, limit=limit)
    print(
        f"[HealthIcons] Live total={len(meta_list)} | bio/clinical={len(bio_entries)} "
        f"| skipped_non_bio={len(meta_list) - len(bio_entries)} | ingesting={len(selected)} (mode={mode})"
    )

    if mode == "tarball":
        manifest, dl_rejects = run_tarball_mode(selected, style=style)
    else:
        manifest, dl_rejects = run_api_mode(selected, style=style, workers=workers)
    rejects.extend(dl_rejects)

    manifest.sort(key=lambda x: x["meta"]["id"])
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    write_jsonl(OUT_DIR / "rejected.jsonl", rejects)

    summary = {
        "source": "healthicons",
        "mode": mode,
        "style": style,
        "live_total_records": len(meta_list),
        "bio_clinical_eligible": len(bio_entries),
        "skipped_non_bio_by_category": dict(skipped_cats),
        "ingested_count": len(manifest),
        "rejected_or_skipped_count": len(rejects),
    }
    (OUT_DIR / "census.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[HealthIcons] Done: ingested={len(manifest)} (100% CC0-1.0) rejects/skips={len(rejects)}")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Ingest Health Icons CC0-1.0 bio/clinical subset")
    ap.add_argument("--limit", type=int, default=0, help="Max icons to ingest (0 = all bio/clinical)")
    ap.add_argument("--style", choices=["filled", "outline"], default="filled")
    ap.add_argument("--mode", choices=["api", "tarball"], default="tarball")
    ap.add_argument("--workers", type=int, default=10)
    args = ap.parse_args()
    run(limit=args.limit, style=args.style, mode=args.mode, workers=args.workers)
