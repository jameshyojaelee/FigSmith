#!/usr/bin/env python3
"""Resumable NIH NIAID BioArt Source ingestor (V1.0 native-SVG source #1).
- Dynamically extracts Next.js `discoverSearch` Server Action hash from /discover chunks.
- Parses Next.js RSC Flight stream (`T<hexlen>,` chunks) cleanly across all 971 records.
- Strictly separates Collection 1 (US-Gov-PD, ~943) vs Collection 2 HRA (CC-BY-4.0, ~28) per Ruling R-17.
- Skips .ai-only brushes and raster-only items; logs all skips/rejects to rejected_audit.jsonl.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ingest_common import (
    RAW_DIR,
    check_disk_budget,
    check_trademark,
    classify_visual_category,
    fetch_bytes,
    find_cached_raw_svg,
    parse_rsc_flight,
    preflight_svg_bytes,
    save_resumable_svg,
    sha256_hex,
    write_jsonl,
)
from ontology_synonyms import enrich_semantics

OUT_DIR = RAW_DIR / "niaid"
SVG_DIR = OUT_DIR / "svgs"


def extract_discover_action_hash() -> str:
    """Dynamically extract Next.js Server Action hash for `discoverSearch` from live chunks."""
    html = fetch_bytes("https://bioart.niaid.nih.gov/discover", timeout=20).decode("utf-8", "ignore")
    chunks = sorted(set(re.findall(r"/_next/static/chunks/[^\"']+\.js", html)))
    for ch in chunks:
        try:
            js = fetch_bytes("https://bioart.niaid.nih.gov" + ch, timeout=20).decode("utf-8", "ignore")
        except Exception:
            continue
        m = re.search(
            r'createServerReference\)\("([0-9a-f]{32,64})"[^)]{0,120}"discoverSearch"', js
        ) or re.search(r'"([0-9a-f]{32,64})"[^;\n]{0,140}"discoverSearch"', js)
        if m:
            return m.group(1)
    raise RuntimeError("Failed to dynamically extract discoverSearch hash from bioart.niaid.nih.gov chunks")


def query_discover(action_hash: str, query_str: str) -> Dict[str, Any]:
    raw = fetch_bytes(
        "https://bioart.niaid.nih.gov/discover",
        data=json.dumps([query_str]).encode("utf-8"),
        headers={
            "Accept": "text/x-component",
            "Content-Type": "text/plain;charset=UTF-8",
            "Next-Action": action_hash,
        },
        timeout=25,
    )
    rows = parse_rsc_flight(raw)
    if "1" not in rows:
        raise RuntimeError(f"Unexpected RSC Flight rows for {query_str}: keys={list(rows.keys())}")
    return json.loads(rows["1"])


def enumerate_all_bioart(action_hash: str) -> List[Dict[str, Any]]:
    """Paginate ALL indexed BioArt records (size=50 per page)."""
    hits_all: List[Dict[str, Any]] = []
    seen_ids = set()
    start = 0
    total = 1000
    while start < total:
        obj = query_discover(action_hash, f"type:bioart?start={start}&size=50&sort=created desc")
        hits_block = obj.get("hits", {})
        total = int(hits_block.get("found", 0))
        page_hits = hits_block.get("hit", [])
        if not page_hits:
            break
        for h in page_hits:
            fields = h.get("fields", {})
            bid = str((fields.get("id") or [""])[0])
            if bid and bid not in seen_ids:
                seen_ids.add(bid)
                hits_all.append(fields)
        start += len(page_hits)
    return hits_all


def parse_svg_file_ids(filesinfo: str) -> List[str]:
    """Parse `SVG:2474659,2474664` from CloudSearch `filesinfo` pipe-delimited field."""
    for part in (filesinfo or "").split("|"):
        if part.startswith("SVG:"):
            return [x.strip() for x in part[4:].split(",") if x.strip().isdigit()]
    return []


def classify_bioart_record(fields: Dict[str, Any]) -> Tuple[str, str, bool, str]:
    """Strictly separate Collection 1 (US-Gov-PD) vs Collection 2 (Human Reference Atlas, CC-BY-4.0).
    Returns (raw_license, collection_name, zero_attribution_eligible, primary_category).
    """
    col_id = str((fields.get("collectionid") or [""])[0]).strip()
    lic_raw = str((fields.get("license") or [""])[0]).strip()
    lic_l = lic_raw.lower()

    # Fail-closed separation: ONLY collection 1 + explicit "Public Domain" enters US-Gov-PD!
    if col_id == "2" or "cc-by" in lic_l or "human reference atlas" in json.dumps(fields).lower():
        raw_license = "CC-BY-4.0"
        collection = "Human Reference Atlas"
        zero_attr = False
    elif col_id == "1" and lic_l == "public domain":
        raw_license = "US-Gov-PD"
        collection = "NIAID Visual & Medical Arts"
        zero_attr = True
    else:
        raw_license = f"UNKNOWN:{lic_raw or 'empty'}:col={col_id}"
        collection = f"Collection-{col_id or 'unknown'}"
        zero_attr = False

    # Extract biological category from ontologytype/ontologykey pairs
    ont_types = fields.get("ontologytype") or []
    ont_keys = fields.get("ontologykey") or []
    category = "Biology"
    for ot, ok in zip(ont_types, ont_keys):
        if str(ot).lower() == "category":
            category = str(ok).strip()
            break
    if category == "Biology" and ont_keys:
        category = str(ont_keys[-1]).strip()

    return raw_license, collection, zero_attr, category


def select_stratified(
    records: List[Dict[str, Any]],
    limit: int,
    hra_target: int,
) -> List[Dict[str, Any]]:
    """Stratify across biological categories while guaranteeing both Col-1 PD and Col-2 HRA."""
    col1: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    col2: List[Dict[str, Any]] = []
    for r in records:
        if r["_collection"] == "Human Reference Atlas":
            col2.append(r)
        else:
            col1[r["_category"]].append(r)

    if limit <= 0 or limit >= len(records):
        return records

    picked: List[Dict[str, Any]] = []
    # Guarantee HRA CC-BY-4.0 separation specimens first (capped at hra_target)
    hra_take = min(hra_target, len(col2), max(1, limit // 10))
    picked.extend(col2[:hra_take])

    # Round-robin across all Col-1 biological categories (prioritizing core bio categories first)
    priority_cats = [
        "Cells and Organelles",
        "Proteins",
        "Equipment",
        "Viruses",
        "Bacteria",
        "Molecules",
        "Anatomy",
        "Animals",
        "Techniques",
        "Cell Scenes",
        "Cellular Processes",
        "Parasites",
        "Arthropods",
        "People",
        "Data Visualization",
        "Plants",
        "Fungi",
        "Shapes",
        "Environments",
        "Other Organisms",
    ]
    cat_order = [c for c in priority_cats if c in col1] + [
        c for c in sorted(col1.keys()) if c not in priority_cats
    ]
    cursors = {c: 0 for c in cat_order}
    while len(picked) < limit:
        progressed = False
        for c in cat_order:
            if len(picked) >= limit:
                break
            idx = cursors[c]
            if idx < len(col1[c]):
                picked.append(col1[c][idx])
                cursors[c] += 1
                progressed = True
        if not progressed:
            break
    return picked


def download_one(rec: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    bid = rec["_bid"]
    title = rec["_title"]
    svg_ids = rec["_svg_ids"]
    raw_license = rec["_raw_license"]
    collection = rec["_collection"]
    category = rec["_category"]
    author = rec["_author"]
    icon_id = f"niaid_{bid}"

    tm = check_trademark(icon_id, title, author)
    if tm:
        return None, {
            "source": "niaid_bioart",
            "id": icon_id,
            "title": title,
            "raw_license": raw_license,
            "reason": f"reject_trademark:{tm}",
        }

    svg_path = SVG_DIR / f"{icon_id}.svg"
    rel_file = f"niaid/svgs/{icon_id}.svg"

    cached = find_cached_raw_svg(rel_file)
    if cached is not None:
        cleaned_ok, rej = preflight_svg_bytes(cached)
        if rej or cleaned_ok is None:
            return None, {
                "source": "niaid_bioart",
                "id": icon_id,
                "title": title,
                "raw_license": raw_license,
                "reason": f"reject_{rej}",
            }
        cleaned = cleaned_ok
    else:
        # Try canonical color SVG (first ID in SVG list)
        file_id = svg_ids[0]
        url = f"https://bioart.niaid.nih.gov/api/bioarts/{bid}/files/{file_id}"
        try:
            raw_bytes = fetch_bytes(url, timeout=20)
        except Exception as e:
            return None, {
                "source": "niaid_bioart",
                "id": icon_id,
                "title": title,
                "raw_license": raw_license,
                "reason": f"download_error:{e}",
            }
        cleaned, rej = preflight_svg_bytes(raw_bytes)
        if rej or cleaned is None:
            return None, {
                "source": "niaid_bioart",
                "id": icon_id,
                "title": title,
                "raw_license": raw_license,
                "reason": f"reject_{rej}",
            }
        save_resumable_svg(svg_path, cleaned)

    kw_tags = list(rec.get("_keywords", []))
    if category and category not in kw_tags:
        kw_tags.append(category)
    sem = enrich_semantics(title, category, "niaid_bioart", kw_tags)
    visual_cat = classify_visual_category("niaid_bioart", category, title, kw_tags)
    entry = {
        "file": rel_file,
        "visual_category": visual_cat,
        "meta": {
            "id": icon_id,
            "title": title[:48],
            "source": "niaid_bioart",
            "source_url": f"https://bioart.niaid.nih.gov/bioart/{bid}",
            "author": author,
            "raw_license": raw_license,
            "collection": collection,
            "category": category,
            "prior_modifications": [f"Ingested verbatim from NIAID BioArt ({collection})"],
            "preserve_semantic_colors": False,
        },
        "semantics": sem,
        "sha256_raw": sha256_hex(cleaned),
        "raw_bytes": len(cleaned),
    }
    return entry, None


def run(limit: int = 0, hra_target: int = 999, workers: int = 6) -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    check_disk_budget()

    print("[NIAID] Extracting dynamic discoverSearch hash from Next.js chunks...")
    action_hash = extract_discover_action_hash()
    print(f"[NIAID] Dynamic discoverSearch hash = {action_hash}")

    all_fields = enumerate_all_bioart(action_hash)
    print(f"[NIAID] Enumerated {len(all_fields)} live records")

    census_counts = Counter()
    eligible: List[Dict[str, Any]] = []
    rejects: List[Dict[str, Any]] = []

    for f in all_fields:
        bid = str((f.get("id") or [""])[0]).strip()
        title = str((f.get("title") or [f"BioArt {bid}"])[0]).strip()
        raw_license, collection, zero_attr, category = classify_bioart_record(f)
        census_counts[f"{collection}|{raw_license}"] += 1

        if raw_license.startswith("UNKNOWN"):
            rejects.append({
                "source": "niaid_bioart",
                "id": f"niaid_{bid}",
                "title": title,
                "raw_license": raw_license,
                "reason": "reject_unknown_license",
            })
            continue

        svg_ids = parse_svg_file_ids(str((f.get("filesinfo") or [""])[0]))
        if not svg_ids:
            rejects.append({
                "source": "niaid_bioart",
                "id": f"niaid_{bid}",
                "title": title,
                "raw_license": raw_license,
                "reason": "skip_no_svg_brush_or_raster_only",
            })
            continue

        creators = [str(c).strip() for c in (f.get("creator") or []) if str(c).strip()]
        author = ", ".join(creators) if creators else (
            "Human Reference Atlas (NIAID BioArt)" if collection == "Human Reference Atlas" else "NIAID Visual & Medical Arts"
        )
        keywords = [str(k).strip() for k in (f.get("keywords") or []) if str(k).strip()]
        ont_keys = [str(k).strip() for k in (f.get("ontologykey") or []) if str(k).strip()]

        eligible.append({
            "_bid": bid,
            "_title": title,
            "_svg_ids": svg_ids,
            "_raw_license": raw_license,
            "_collection": collection,
            "_zero_attr": zero_attr,
            "_category": category,
            "_author": author,
            "_keywords": (keywords + ont_keys)[:12],
        })

    selected = select_stratified(eligible, limit=limit, hra_target=hra_target)
    print(f"[NIAID] Census: {dict(census_counts)} | eligible SVGs={len(eligible)} | downloading {len(selected)}")

    manifest: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for entry, rej in ex.map(download_one, selected):
            if entry:
                manifest.append(entry)
            elif rej:
                rejects.append(rej)

    # Sort deterministically
    manifest.sort(key=lambda x: x["meta"]["id"])
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    write_jsonl(OUT_DIR / "rejected.jsonl", rejects)

    summary = {
        "source": "niaid_bioart",
        "discover_action_hash": action_hash,
        "live_total_records": len(all_fields),
        "live_census_by_collection_license": dict(census_counts),
        "eligible_svg_records": len(eligible),
        "ingested_count": len(manifest),
        "ingested_col1_us_gov_pd": sum(1 for x in manifest if x["meta"]["raw_license"] == "US-Gov-PD"),
        "ingested_col2_hra_cc_by_4": sum(1 for x in manifest if x["meta"]["raw_license"] == "CC-BY-4.0"),
        "rejected_or_skipped_count": len(rejects),
    }
    (OUT_DIR / "census.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"[NIAID] Done: ingested={summary['ingested_count']} "
        f"(Col1 PD={summary['ingested_col1_us_gov_pd']}, Col2 HRA CC-BY-4.0={summary['ingested_col2_hra_cc_by_4']}) "
        f"rejects/skips={summary['rejected_or_skipped_count']}"
    )
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Ingest NIH NIAID BioArt native SVGs")
    ap.add_argument("--limit", type=int, default=0, help="Max icons to ingest (0 = all)")
    ap.add_argument("--hra-target", type=int, default=999, help="Target Collection 2 HRA icons (CC-BY-4.0)")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    run(limit=args.limit, hra_target=args.hra_target, workers=args.workers)
