#!/usr/bin/env python3
"""Resumable Bioicons (duerrsimon/bioicons) firewall-filtered ingestor (V1.0 native-SVG source #5).
- Ingests strictly from `icons.json` (2,804 indexed records; never globs unlisted orphan files!).
- Fail-closed legal firewall across ALL 2,804 records:
    * Hard-rejects all 39 CC-BY-SA (35 cc-by-sa-4.0 + 4 cc-by-sa-3.0).
    * Hard-rejects trademarked software/corporate/hardware icons (Ruling R-17).
    * Hard-rejects embedded base64 PNG raster bombs (Chromatin_structure, Nicotiana_benthamiana, CASA, etc.).
    * Hard-rejects >2,000-path scatter plots (Generic_GWAS.svg, etc.).
- Stratifies across `bioicons_servier` (CC-BY-3.0) and `bioicons_community` (CC0/MIT/CC-BY-4.0).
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
    MAX_SVG_PATH_PRIMITIVES,
    RAW_DIR,
    check_disk_budget,
    check_trademark,
    classify_visual_category,
    fetch_bytes,
    fetch_json,
    find_cached_raw_svg,
    normalize_spdx,
    preflight_svg_bytes,
    safe_slug,
    save_resumable_svg,
    sha256_hex,
    write_jsonl,
)
from ontology_synonyms import enrich_semantics

OUT_DIR = RAW_DIR / "bioicons"
SVG_DIR = OUT_DIR / "svgs"

# Known multi-MB raster bombs & scatter-plot path bombs audited in Dossier 02 (pre-logged even if skipped by quota)
KNOWN_RASTER_OR_PATH_BOMBS = {
    ("DBCLS", "Chromatin_structure"): "reject_embedded_raster_bomb:96_pngs_known",
    ("Connor-Tansley", "Nicotiana_benthamiana"): "reject_embedded_raster_bomb:4.66MB_png_known",
    ("Paulina-Betancur", "CASA"): "reject_embedded_raster_bomb:2_pngs_known",
    ("Ana-Viñuela", "Generic_GWAS"): "reject_path_count_exceeded:26033_paths_known",
}

# Biological categories prioritized for hero/scientific figure quality
PREFERRED_BIO_CATEGORIES = [
    "Blood_Immunology",
    "Intracellular_components",
    "Cell_membrane",
    "Lab_apparatus",
    "Microbiology",
    "Nucleic_acids",
    "Genetics",
    "Human_physiology",
    "Animals",
    "Oncology",
    "Cell_lines",
    "Chemistry",
    "Neuroscience",
    "Parasitology",
    "Plants_Algae",
    "Safety_symbols",
    "General_items",
    "Receptors_channels",
]


def bioicon_rel_repo_path(entry: Dict[str, Any]) -> str:
    author = str(entry["author"]).replace(" ", "_")
    return f"static/icons/{entry['license']}/{entry['category']}/{author}/{entry['name']}.svg"


def bioicon_url(entry: Dict[str, Any]) -> str:
    author = str(entry["author"]).replace(" ", "_")
    path = f"{entry['license']}/{entry['category']}/{author}/{entry['name']}.svg"
    encoded = urllib.parse.quote(path, safe="/")
    return f"https://raw.githubusercontent.com/duerrsimon/bioicons/main/static/icons/{encoded}"


def select_stratified(candidates: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    if limit <= 0 or limit >= len(candidates):
        return candidates
    by_cat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for c in candidates:
        by_cat[str(c.get("category") or "Other")].append(c)

    cat_order = [c for c in PREFERRED_BIO_CATEGORIES if c in by_cat] + [
        c for c in sorted(by_cat) if c not in PREFERRED_BIO_CATEGORIES
    ]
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


def build_bioicon_entry(
    source_tag: str,
    e: Dict[str, Any],
    icon_id: str,
    raw_bytes: bytes,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    name = str(e["name"])
    author = str(e["author"])
    cat = str(e["category"])
    spdx_pair = normalize_spdx(str(e["license"]))
    if not spdx_pair:
        return None, {
            "source": source_tag,
            "id": icon_id,
            "title": name,
            "author": author,
            "raw_license": str(e["license"]),
            "reason": f"reject_disallowed_spdx:{e['license']}",
        }
    canonical_spdx, _ = spdx_pair
    title = name.replace("_", " ").replace("-", " ").strip()
    url = bioicon_url(e)
    svg_path = SVG_DIR / f"{icon_id}.svg"
    rel_file = f"bioicons/svgs/{icon_id}.svg"

    cleaned, rej = preflight_svg_bytes(raw_bytes, max_paths=MAX_SVG_PATH_PRIMITIVES)
    if rej or cleaned is None:
        return None, {
            "source": source_tag,
            "id": icon_id,
            "title": title,
            "author": author,
            "raw_license": canonical_spdx,
            "reason": f"reject_{rej}",
        }
    if not svg_path.exists() or svg_path.stat().st_size != len(cleaned):
        save_resumable_svg(svg_path, cleaned)

    sem = enrich_semantics(title, cat, source_tag, [cat, author])
    preserve_sem = cat.lower() in ("amino-acids", "chemistry", "cheminformatics")
    visual_cat = classify_visual_category(source_tag, cat, title, [cat, author])

    entry = {
        "file": rel_file,
        "visual_category": visual_cat,
        "meta": {
            "id": icon_id,
            "title": title[:48],
            "source": source_tag,
            "source_url": url,
            "author": author,
            "raw_license": canonical_spdx,
            "collection": "Bioicons (Servier)" if source_tag == "bioicons_servier" else "Bioicons Community",
            "category": cat,
            "prior_modifications": ["Ingested verbatim from Bioicons (firewall-cleared)"],
            "preserve_semantic_colors": preserve_sem,
        },
        "semantics": sem,
        "sha256_raw": sha256_hex(cleaned),
        "raw_bytes": len(cleaned),
    }
    return entry, None


def download_one(item: Tuple[str, Dict[str, Any], str]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    source_tag, e, icon_id = item
    name = str(e["name"])
    author = str(e["author"])
    spdx_pair = normalize_spdx(str(e["license"]))
    if not spdx_pair:
        return None, {
            "source": source_tag,
            "id": icon_id,
            "title": name,
            "author": author,
            "raw_license": str(e["license"]),
            "reason": f"reject_disallowed_spdx:{e['license']}",
        }
    canonical_spdx, _ = spdx_pair
    title = name.replace("_", " ").replace("-", " ").strip()
    url = bioicon_url(e)
    rel_file = f"bioicons/svgs/{icon_id}.svg"

    cached = find_cached_raw_svg(rel_file)
    if cached is not None:
        return build_bioicon_entry(source_tag, e, icon_id, cached)

    try:
        raw_bytes = fetch_bytes(url, timeout=18)
    except Exception as exc:
        return None, {
            "source": source_tag,
            "id": icon_id,
            "title": title,
            "author": author,
            "raw_license": canonical_spdx,
            "reason": f"download_error:{exc}",
        }
    return build_bioicon_entry(source_tag, e, icon_id, raw_bytes)


def assign_unique_ids(work: List[Tuple[str, Dict[str, Any]]]) -> List[Tuple[str, Dict[str, Any], str]]:
    """Preserve exact canonical IDs for first occurrences; disambiguate only rare collisions."""
    used: set[str] = set()
    assigned: List[Tuple[str, Dict[str, Any], str]] = []
    for source_tag, e in work:
        base_id = f"{source_tag}_{safe_slug(str(e['author']), 16)}_{safe_slug(str(e['name']), 36)}"
        icon_id = base_id
        if icon_id in used:
            h4 = sha256_hex(f"{e['license']}/{e['category']}/{e['author']}/{e['name']}".encode())[:4]
            icon_id = f"{base_id[:58]}_{h4}"
        used.add(icon_id)
        assigned.append((source_tag, e, icon_id))
    return assigned


def run_tarball_fetch(
    work: List[Tuple[str, Dict[str, Any], str]],
    workers: int,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Use cached SVGs first, then stream GitHub archive tarball once for all remaining icons."""
    manifest: List[Dict[str, Any]] = []
    rejects: List[Dict[str, Any]] = []
    need_fetch: Dict[str, Tuple[str, Dict[str, Any], str]] = {}

    for source_tag, e, icon_id in work:
        rel_file = f"bioicons/svgs/{icon_id}.svg"
        cached = find_cached_raw_svg(rel_file)
        if cached is not None:
            ent, rej = build_bioicon_entry(source_tag, e, icon_id, cached)
            if ent:
                manifest.append(ent)
            elif rej:
                rejects.append(rej)
        else:
            need_fetch[bioicon_rel_repo_path(e)] = (source_tag, e, icon_id)

    if need_fetch:
        print(f"[Bioicons] Streaming Bioicons tarball for {len(need_fetch)} uncached SVGs (cached={len(manifest)})...")
        tar_bytes = fetch_bytes(
            "https://codeload.github.com/duerrsimon/bioicons/tar.gz/refs/heads/main",
            timeout=120,
        )
        matched_keys: set[str] = set()
        with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tf:
            for member in tf.getmembers():
                if not member.isfile() or not member.name.endswith(".svg"):
                    continue
                parts = member.name.split("/", 1)
                if len(parts) < 2:
                    continue
                rel = parts[1]
                item = need_fetch.get(rel)
                if item is None:
                    continue
                matched_keys.add(rel)
                fobj = tf.extractfile(member)
                if fobj is None:
                    continue
                source_tag, e, icon_id = item
                ent, rej = build_bioicon_entry(source_tag, e, icon_id, fobj.read())
                if ent:
                    manifest.append(ent)
                elif rej:
                    rejects.append(rej)
        # Fallback to raw HTTP API for any entry whose tarball path differed slightly (e.g. URL encoding)
        remaining = [v for k, v in need_fetch.items() if k not in matched_keys]
        if remaining:
            print(f"[Bioicons] Falling back to raw HTTP for {len(remaining)} unmatched tarball paths...")
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                for ent, rej in ex.map(download_one, remaining):
                    if ent:
                        manifest.append(ent)
                    elif rej:
                        rejects.append(rej)

    return manifest, rejects


def run(
    servier_limit: int = 0,
    community_limit: int = 0,
    workers: int = 8,
    mode: str = "tarball",
) -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    check_disk_budget()

    print("[Bioicons] Fetching icons.json (strict catalog-only ingestion, ignoring orphan SVGs)...")
    icons = fetch_json(
        "https://raw.githubusercontent.com/duerrsimon/bioicons/main/static/icons/icons.json",
        timeout=25,
    )

    rejects: List[Dict[str, Any]] = []
    reject_reasons = Counter()
    license_census = Counter()
    servier_clean: List[Dict[str, Any]] = []
    community_clean: List[Dict[str, Any]] = []

    for e in icons:
        name = str(e.get("name") or "")
        author = str(e.get("author") or "")
        cat = str(e.get("category") or "")
        lic = str(e.get("license") or "")
        license_census[lic] += 1

        # 1. Fail-closed SPDX check (catches all 39 CC-BY-SA + any NC/GPL/unknown)
        spdx_pair = normalize_spdx(lic)
        if not spdx_pair:
            reject_reasons["disallowed_spdx"] += 1
            rejects.append({
                "source": "bioicons",
                "id": f"bioicons_{safe_slug(name)}",
                "title": name,
                "author": author,
                "category": cat,
                "raw_license": lic,
                "reason": f"reject_disallowed_spdx:{lic}",
            })
            continue

        # 2. Expanded R-17 trademark & branded biotech hardware denylist
        tm = check_trademark(name, name.replace("_", " ").replace("-", " "), author)
        if tm or cat == "Machine_Learning":
            reason = f"reject_trademark:{tm}" if tm else "reject_trademark_or_ml_logo_category"
            reject_reasons["trademark_denied"] += 1
            rejects.append({
                "source": "bioicons",
                "id": f"bioicons_{safe_slug(name)}",
                "title": name,
                "author": author,
                "category": cat,
                "raw_license": lic,
                "reason": reason,
            })
            continue

        # 3. Known embedded raster bombs & >2000-path scatter plots
        known_bomb = KNOWN_RASTER_OR_PATH_BOMBS.get((author, name))
        if known_bomb:
            bucket = "embedded_raster_bomb" if "raster" in known_bomb else "path_count_exceeded"
            reject_reasons[bucket] += 1
            rejects.append({
                "source": "bioicons",
                "id": f"bioicons_{safe_slug(name)}",
                "title": name,
                "author": author,
                "category": cat,
                "raw_license": lic,
                "reason": known_bomb,
            })
            continue

        # Skip SwissBioPics huge 500KB multi-organelle sheets in V1.0 core (R-05 / R-14)
        if author == "SwissBioPics":
            reject_reasons["deferred_v1_1_swissbiopics"] += 1
            continue

        if author == "Servier":
            servier_clean.append(e)
        else:
            community_clean.append(e)

    sel_servier = select_stratified(servier_clean, servier_limit)
    sel_community = select_stratified(community_clean, community_limit)
    raw_work = [("bioicons_servier", e) for e in sel_servier] + [
        ("bioicons_community", e) for e in sel_community
    ]
    work = assign_unique_ids(raw_work)
    print(
        f"[Bioicons] Live catalog={len(icons)} | pre-firewall rejects={dict(reject_reasons)} | "
        f"ingesting servier={len(sel_servier)} + community={len(sel_community)} (mode={mode})"
    )

    if mode == "tarball":
        manifest, dl_rejects = run_tarball_fetch(work, workers=workers)
    else:
        manifest = []
        dl_rejects = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            for ent, rej in ex.map(download_one, work):
                if ent:
                    manifest.append(ent)
                elif rej:
                    dl_rejects.append(rej)

    for rej in dl_rejects:
        reason = rej.get("reason", "other")
        if "embedded_raster" in reason:
            reject_reasons["embedded_raster_bomb"] += 1
        elif "path_count_exceeded" in reason:
            reject_reasons["path_count_exceeded"] += 1
        elif "raw_size_exceeded" in reason:
            reject_reasons["raw_size_exceeded"] += 1
        else:
            reject_reasons["other_preflight"] += 1
        rejects.append(rej)

    manifest.sort(key=lambda x: x["meta"]["id"])
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    write_jsonl(OUT_DIR / "rejected.jsonl", rejects)

    summary = {
        "source": "bioicons",
        "live_catalog_records": len(icons),
        "live_license_census": dict(license_census),
        "reject_breakdown": dict(reject_reasons),
        "ingested_count": len(manifest),
        "ingested_servier_cc_by_3": sum(1 for x in manifest if x["meta"]["source"] == "bioicons_servier"),
        "ingested_community": sum(1 for x in manifest if x["meta"]["source"] == "bioicons_community"),
        "ingested_cc0": sum(1 for x in manifest if x["meta"]["raw_license"] == "CC0-1.0"),
        "rejected_or_skipped_count": len(rejects),
    }
    (OUT_DIR / "census.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"[Bioicons] Done: ingested={len(manifest)} "
        f"(Servier CC-BY-3.0={summary['ingested_servier_cc_by_3']}, Community={summary['ingested_community']}, CC0={summary['ingested_cc0']}) "
        f"rejects={dict(reject_reasons)}"
    )
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Ingest Bioicons firewall-filtered native SVGs")
    ap.add_argument("--limit", type=int, default=None, help="Override both Servier & Community limits (0 = all)")
    ap.add_argument("--servier-limit", type=int, default=0, help="Max Servier icons (0 = all)")
    ap.add_argument("--community-limit", type=int, default=0, help="Max Community icons (0 = all)")
    ap.add_argument("--mode", choices=["tarball", "api"], default="tarball")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    s_lim = args.limit if args.limit is not None else args.servier_limit
    c_lim = args.limit if args.limit is not None else args.community_limit
    run(servier_limit=s_lim, community_limit=c_lim, workers=args.workers, mode=args.mode)
