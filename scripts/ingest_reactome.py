#!/usr/bin/env python3
"""Resumable Reactome v99 Icon Library ingestor (V1.0 native-SVG source #2).
- Queries ContentService database version (99) & icon facet census (2,571 CC-BY-4.0 icons).
- Fetches paginated metadata via ContentService and downloads SVGs from download.reactome.org/{ver}/icons/svg/{stId}.svg.
- Stratifies across all 10 biological categories when --limit > 0.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import urllib.parse
from collections import defaultdict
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
    load_template_icon_ids,
    preflight_svg_bytes,
    save_resumable_svg,
    sha256_hex,
    write_jsonl,
)
from ontology_synonyms import enrich_semantics

OUT_DIR = RAW_DIR / "reactome"
SVG_DIR = OUT_DIR / "svgs"


def strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").strip()


def fetch_reactome_catalog(max_pages: int = 30) -> Tuple[str, Dict[str, Any], List[Dict[str, Any]]]:
    ver = fetch_bytes("https://reactome.org/ContentService/data/database/version", timeout=15).decode().strip()
    facet = fetch_json("https://reactome.org/ContentService/search/icon/facet", timeout=20)
    total_found = int(facet.get("totalNumFount") or 2571)

    # Enumerate cleanly via ContentService icon query endpoint (100 per page)
    entries: List[Dict[str, Any]] = []
    seen = set()
    page_size = 100
    needed_pages = min(max_pages, (total_found + page_size - 1) // page_size + 1)

    for page in range(1, needed_pages + 1):
        url = f"https://reactome.org/ContentService/search/icon/query?query=*&page={page}&pageSize={page_size}"
        try:
            data = fetch_json(url, timeout=20)
        except Exception:
            break
        page_entries = data.get("entries") or []
        if not page_entries:
            break
        added = 0
        for e in page_entries:
            stid = str(e.get("stId") or e.get("id") or "").strip()
            if stid.startswith("R-ICO-") and stid not in seen:
                seen.add(stid)
                entries.append(e)
                added += 1
        if added == 0 or len(entries) >= total_found:
            break
    return ver, facet, entries


def select_stratified(entries: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    if limit <= 0 or limit >= len(entries):
        return entries

    # Pin all template-referenced Reactome icons first so 30/30 templates stay 100% intact
    tpl_ids = load_template_icon_ids()
    picked: List[Dict[str, Any]] = []
    seen_stids: set[str] = set()
    for e in entries:
        stid = str(e.get("stId") or e.get("id") or "").strip()
        icon_id = f"reactome_{stid.lower().replace('-', '_')}"
        if icon_id in tpl_ids and stid not in seen_stids:
            seen_stids.add(stid)
            picked.append(e)

    by_cat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for e in entries:
        stid = str(e.get("stId") or e.get("id") or "").strip()
        if stid in seen_stids:
            continue
        cats = e.get("iconCategories") or ["protein"]
        primary = str(cats[0]) if isinstance(cats, list) and cats else "protein"
        by_cat[primary].append(e)

    # Prioritize visual variety across all 10 Reactome categories (avoid letting generic protein ovals dominate)
    priority = [
        "cell_type",
        "cell_element",
        "receptor",
        "transporter",
        "human_tissue",
        "therapeutic",
        "arrow",
        "background",
        "compound",
        "protein",
    ]
    cat_order = [c for c in priority if c in by_cat] + [c for c in sorted(by_cat) if c not in priority]
    cursors = {c: 0 for c in cat_order}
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


def download_one(args: Tuple[str, Dict[str, Any]]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    ver, e = args
    stid = str(e.get("stId") or e.get("id")).strip()
    title = strip_html(str(e.get("iconName") or e.get("name") or stid))
    title = re.sub(r"\s+", " ", title).strip() or stid
    cats = e.get("iconCategories") or ["protein"]
    category = str(cats[0]) if isinstance(cats, list) and cats else "protein"
    designer = str(e.get("iconDesignerName") or "Reactome Icon Library").strip()
    author = f"Reactome Icon Library ({designer})" if designer and designer != "Reactome Icon Library" else "Reactome Icon Library"
    icon_id = f"reactome_{stid.lower().replace('-', '_')}"

    tm = check_trademark(icon_id, title, author)
    if tm:
        return None, {
            "source": "reactome",
            "id": icon_id,
            "title": title,
            "raw_license": "CC-BY-4.0",
            "reason": f"reject_trademark:{tm}",
        }

    svg_path = SVG_DIR / f"{icon_id}.svg"
    rel_file = f"reactome/svgs/{icon_id}.svg"
    svg_url = f"https://download.reactome.org/{ver}/icons/svg/{urllib.parse.quote(stid)}.svg"

    cached = find_cached_raw_svg(rel_file)
    if cached is not None:
        cleaned, rej = preflight_svg_bytes(cached)
        if rej or cleaned is None:
            return None, {
                "source": "reactome",
                "id": icon_id,
                "title": title,
                "raw_license": "CC-BY-4.0",
                "reason": f"reject_{rej}",
            }
    else:
        try:
            raw_bytes = fetch_bytes(svg_url, timeout=15)
        except Exception as exc:
            return None, {
                "source": "reactome",
                "id": icon_id,
                "title": title,
                "raw_license": "CC-BY-4.0",
                "reason": f"download_error:{exc}",
            }
        cleaned, rej = preflight_svg_bytes(raw_bytes)
        if rej or cleaned is None:
            return None, {
                "source": "reactome",
                "id": icon_id,
                "title": title,
                "raw_license": "CC-BY-4.0",
                "reason": f"reject_{rej}",
            }
        save_resumable_svg(svg_path, cleaned)

    extra_tags = [str(c) for c in (cats if isinstance(cats, list) else [])]
    ehlds = e.get("iconEhlds") or []
    if isinstance(ehlds, list):
        extra_tags.extend([str(x) for x in ehlds[:4]])
    sem = enrich_semantics(title, category, "reactome", extra_tags)
    visual_cat = classify_visual_category("reactome", category, title, extra_tags)

    entry = {
        "file": rel_file,
        "visual_category": visual_cat,
        "meta": {
            "id": icon_id,
            "title": title[:48],
            "source": "reactome",
            "source_url": f"https://reactome.org/icon-lib/{stid}",
            "author": author,
            "raw_license": "CC-BY-4.0",
            "collection": f"Reactome v{ver}",
            "category": category,
            "prior_modifications": [f"Ingested verbatim from Reactome Icon Library v{ver}"],
            "preserve_semantic_colors": False,
        },
        "semantics": sem,
        "sha256_raw": sha256_hex(cleaned),
        "raw_bytes": len(cleaned),
    }
    return entry, None


def run(limit: int = 650, workers: int = 8) -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    check_disk_budget()

    print("[Reactome] Querying ContentService version & full icon catalog...")
    ver, facet, entries = fetch_reactome_catalog(max_pages=30)
    total_live = int(facet.get("totalNumFount") or len(entries))
    selected = select_stratified(entries, limit=limit)
    print(f"[Reactome] v{ver} live total={total_live}, indexed={len(entries)}, downloading={len(selected)}")

    manifest: List[Dict[str, Any]] = []
    rejects: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for entry, rej in ex.map(download_one, [(ver, e) for e in selected]):
            if entry:
                manifest.append(entry)
            elif rej:
                rejects.append(rej)

    manifest.sort(key=lambda x: x["meta"]["id"])
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    write_jsonl(OUT_DIR / "rejected.jsonl", rejects)

    summary = {
        "source": "reactome",
        "database_version": ver,
        "live_total_records": total_live,
        "enumerated_records": len(entries),
        "ingested_count": len(manifest),
        "rejected_or_skipped_count": len(rejects),
    }
    (OUT_DIR / "census.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"[Reactome] Done: v{ver} ingested={len(manifest)} rejects/skips={len(rejects)}")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Ingest Reactome v99 CC-BY-4.0 native SVGs")
    ap.add_argument("--limit", type=int, default=650, help="Max icons to ingest (0 = all 2,571)")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    run(limit=args.limit, workers=args.workers)
