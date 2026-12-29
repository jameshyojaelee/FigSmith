#!/usr/bin/env python3
"""Resumable SciDraw (scidraw.io) native-SVG ingestor (V1.0 native-SVG source #4).
- Paginates all 774 records via https://scidraw.io/api/v1/drawings/ following cursor `next`.
- Explicitly skips and logs all ~160 raster-only entries (PNG/JPG/BMP).
- Preserves Zenodo DOIs, primary author, and exact CC0-1.0 vs CC-BY-4.0 license metadata.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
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
    normalize_spdx,
    preflight_svg_bytes,
    safe_slug,
    save_resumable_svg,
    sha256_hex,
    write_jsonl,
)
from ontology_synonyms import enrich_semantics, match_trademark_term

OUT_DIR = RAW_DIR / "scidraw"
SVG_DIR = OUT_DIR / "svgs"

_GENERIC_SCIDRAW_AUTHORS = frozenset({"", "scidraw", "scidraw contributor", "unknown", "anonymous"})
_SCIDRAW_BRAND_LOGO_SLUGS = frozenset({"scidraw_logo", "scidraw_icon", "logo_v1", "logo_icon"})


def _normalize_zenodo_creator_name(raw_name: str) -> Optional[str]:
    """Convert Zenodo 'Last, First' creator string into clean 'First Last' if non-generic."""
    s = (raw_name or "").strip().strip(",").strip()
    if not s or s.lower() in _GENERIC_SCIDRAW_AUTHORS:
        return None
    if "," in s:
        parts = [p.strip() for p in s.split(",", 1)]
        if parts[0] and parts[1]:
            s = f"{parts[1]} {parts[0]}"
        else:
            s = parts[0] or parts[1]
    if not s or s.lower() in _GENERIC_SCIDRAW_AUTHORS:
        return None
    return s


def resolve_scidraw_attribution(
    raw_author: str,
    doi: Optional[str],
    svg_url: str,
    *,
    fetch_zenodo: bool = True,
) -> Tuple[str, str]:
    """Resolve authoritative (author, source_url) for SciDraw icons without fabricating creators.

    - If `raw_author` is a real creator name, keep it and prefer `https://doi.org/<doi>` when available.
    - If `raw_author` is generic (`"Scidraw"`), check Zenodo API metadata for `doi` (when `fetch_zenodo`
      is enabled) to recover real listed creators (e.g., Federico Claudi for 10.5281/zenodo.3926029).
    - If Zenodo itself lists only `", Scidraw"`, return `"SciDraw (DOI: <doi>)"` with `https://doi.org/<doi>`
      so attribution is legally transparent without fabricating an individual author.
    """
    doi_clean = (doi or "").strip() or None
    canonical_url = f"https://doi.org/{doi_clean}" if doi_clean else svg_url
    author_clean = (raw_author or "").strip()
    if author_clean.lower() not in _GENERIC_SCIDRAW_AUTHORS:
        return author_clean, canonical_url

    if doi_clean and fetch_zenodo and "zenodo." in doi_clean:
        rec_id = doi_clean.split("zenodo.")[-1].strip()
        try:
            zdata = fetch_json(f"https://zenodo.org/api/records/{rec_id}", timeout=10, retries=2)
            creators = (zdata.get("metadata") or {}).get("creators") or []
            names = [
                n for c in creators
                if isinstance(c, dict)
                for n in [_normalize_zenodo_creator_name(str(c.get("name") or ""))]
                if n
            ]
            if names:
                return ", ".join(names), canonical_url
        except Exception:
            pass

    if doi_clean:
        return f"SciDraw (DOI: {doi_clean})", canonical_url
    return "SciDraw Contributor", svg_url


def enumerate_all_scidraw() -> List[Dict[str, Any]]:
    url: Optional[str] = "https://scidraw.io/api/v1/drawings/?limit=100"
    all_items: List[Dict[str, Any]] = []
    seen = set()
    while url:
        url = url.replace("http://scidraw.io/", "https://scidraw.io/")
        page = fetch_json(url, timeout=25)
        items = page.get("results", []) if isinstance(page, dict) else page
        for it in items:
            iid = str(it.get("id") or "")
            if iid and iid not in seen:
                seen.add(iid)
                all_items.append(it)
        nxt = page.get("next") if isinstance(page, dict) else None
        url = nxt if nxt and nxt != url else None
    return all_items


def select_stratified(items: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    if limit <= 0 or limit >= len(items):
        return items
    by_cat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    cc0_items: List[Dict[str, Any]] = []
    for it in items:
        cat = str(it.get("category_name") or it.get("category_slug") or "other")
        by_cat[cat].append(it)
        if str(it.get("license") or "").lower().strip() in ("cc0", "cc-0", "cc0-1.0"):
            cc0_items.append(it)
    # Sort within each category by download popularity so hero neuroscience/model-organism icons come first
    for cat in by_cat:
        by_cat[cat].sort(key=lambda x: int(x.get("times_downloaded") or 0), reverse=True)
    cc0_items.sort(key=lambda x: int(x.get("times_downloaded") or 0), reverse=True)

    picked: List[Dict[str, Any]] = []
    seen_ids = set()
    # Reserve up to ~30% of slots for SciDraw CC0 zero-attribution vectors
    for it in cc0_items[: max(1, limit // 3)]:
        iid = str(it.get("id") or "")
        if iid and iid not in seen_ids:
            seen_ids.add(iid)
            picked.append(it)

    priority = ["cell", "mouse", "rat", "human", "fish", "drosophila", "bird", "other"]
    cat_order = [c for c in priority if c in by_cat] + [c for c in sorted(by_cat) if c not in priority]
    cursors = {c: 0 for c in cat_order}
    while len(picked) < limit:
        progressed = False
        for c in cat_order:
            if len(picked) >= limit:
                break
            idx = cursors[c]
            while idx < len(by_cat[c]):
                cand = by_cat[c][idx]
                idx += 1
                iid = str(cand.get("id") or "")
                if iid and iid not in seen_ids:
                    seen_ids.add(iid)
                    picked.append(cand)
                    progressed = True
                    break
            cursors[c] = idx
        if not progressed:
            break
    return picked


def download_one(item: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    did = str(item.get("id") or "")
    short_id = did.split("-")[0] if "-" in did else did[:8]
    title = str(item.get("name") or f"SciDraw {short_id}").strip()
    cat = str(item.get("category_name") or item.get("category_slug") or "other").strip()
    lic_raw = str(item.get("license") or "").strip()
    spdx_pair = normalize_spdx(lic_raw)
    if not spdx_pair:
        return None, {
            "source": "scidraw",
            "id": f"scidraw_{short_id}",
            "title": title,
            "raw_license": lic_raw,
            "reason": f"reject_disallowed_spdx:{lic_raw}",
        }
    canonical_spdx, _zero_attr = spdx_pair
    author_obj = item.get("primary_author") or {}
    raw_author = (
        str(author_obj.get("full_name") or "").strip()
        if isinstance(author_obj, dict)
        else ""
    )
    doi = str(item.get("doi") or "").strip() or None
    svg_url = str(item.get("image_url") or "").replace("http://scidraw.io/", "https://scidraw.io/")
    author, canonical_source_url = resolve_scidraw_attribution(raw_author, doi, svg_url)

    slug_part = safe_slug(title, max_len=24)
    icon_id = f"scidraw_{short_id}_{slug_part}"

    # Reject third-party brand logos (e.g. Scidraw Logo / Scidraw Icon) and trademarked hardware
    if slug_part in _SCIDRAW_BRAND_LOGO_SLUGS or "scidraw" in title.lower():
        return None, {
            "source": "scidraw",
            "id": icon_id,
            "title": title,
            "raw_license": canonical_spdx,
            "reason": "reject_trademark:scidraw_brand_logo",
        }
    tm = check_trademark(icon_id, title, author)
    tm_toml = match_trademark_term(f"{icon_id} {title}")
    if tm or tm_toml:
        return None, {
            "source": "scidraw",
            "id": icon_id,
            "title": title,
            "raw_license": canonical_spdx,
            "reason": f"reject_trademark:{tm or tm_toml[1]}",
        }
    svg_path = SVG_DIR / f"{icon_id}.svg"
    rel_file = f"scidraw/svgs/{icon_id}.svg"

    cached = find_cached_raw_svg(rel_file)
    if cached is not None:
        cleaned, rej = preflight_svg_bytes(cached)
        if rej or cleaned is None:
            return None, {
                "source": "scidraw",
                "id": icon_id,
                "title": title,
                "raw_license": canonical_spdx,
                "reason": f"reject_{rej}",
            }
    else:
        try:
            raw_bytes = fetch_bytes(svg_url, timeout=20)
        except Exception as exc:
            return None, {
                "source": "scidraw",
                "id": icon_id,
                "title": title,
                "raw_license": canonical_spdx,
                "reason": f"download_error:{exc}",
            }
        cleaned, rej = preflight_svg_bytes(raw_bytes)
        if rej or cleaned is None:
            return None, {
                "source": "scidraw",
                "id": icon_id,
                "title": title,
                "raw_license": canonical_spdx,
                "reason": f"reject_{rej}",
            }
        save_resumable_svg(svg_path, cleaned)

    tags = [cat] + ([f"doi:{doi}"] if doi else [])
    sem = enrich_semantics(title, cat, "scidraw", tags, icon_id=icon_id)
    visual_cat = classify_visual_category("scidraw", cat, title, tags)

    entry = {
        "file": rel_file,
        "visual_category": visual_cat,
        "meta": {
            "id": icon_id,
            "title": title.title()[:120],
            "source": "scidraw",
            "source_url": canonical_source_url,
            "author": author,
            "raw_license": canonical_spdx,
            "collection": "SciDraw",
            "category": cat,
            "prior_modifications": [
                f"Ingested verbatim from SciDraw" + (f" (DOI: {doi})" if doi else "")
            ],
            "preserve_semantic_colors": False,
        },
        "doi": doi,
        "semantics": sem,
        "sha256_raw": sha256_hex(cleaned),
        "raw_bytes": len(cleaned),
    }
    return entry, None


def run(limit: int = 0, workers: int = 8) -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    check_disk_budget()

    print("[SciDraw] Paginating all drawings from scidraw.io/api/v1/drawings/...")
    all_items = enumerate_all_scidraw()

    vectors: List[Dict[str, Any]] = []
    rejects: List[Dict[str, Any]] = []
    raster_types = Counter()
    license_counts = Counter()

    for it in all_items:
        is_vec = bool(it.get("is_vector"))
        img_type = str(it.get("image_type") or "").lower().strip()
        img_url = str(it.get("image_url") or "").lower()
        lic = str(it.get("license") or "unknown")
        license_counts[lic] += 1

        if not is_vec or img_type != "svg" or not img_url.endswith(".svg"):
            raster_types[img_type or "non_svg"] += 1
            rejects.append({
                "source": "scidraw",
                "id": f"scidraw_{str(it.get('id') or '')[:8]}",
                "title": str(it.get("name") or ""),
                "raw_license": lic,
                "reason": f"skip_raster_only:{img_type or 'non_svg'}",
            })
            continue
        vectors.append(it)

    selected = select_stratified(vectors, limit=limit)
    print(
        f"[SciDraw] Live total={len(all_items)} | vectors={len(vectors)} | "
        f"rasters_skipped={sum(raster_types.values())} ({dict(raster_types)}) | downloading={len(selected)}"
    )

    manifest: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for ent, rej in ex.map(download_one, selected):
            if ent:
                manifest.append(ent)
            elif rej:
                rejects.append(rej)

    manifest.sort(key=lambda x: x["meta"]["id"])
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    write_jsonl(OUT_DIR / "rejected.jsonl", rejects)

    summary = {
        "source": "scidraw",
        "live_total_records": len(all_items),
        "live_vector_svgs": len(vectors),
        "live_rasters_skipped": sum(raster_types.values()),
        "live_raster_breakdown": dict(raster_types),
        "live_license_breakdown": dict(license_counts),
        "ingested_count": len(manifest),
        "ingested_cc0": sum(1 for x in manifest if x["meta"]["raw_license"] == "CC0-1.0"),
        "ingested_cc_by_4": sum(1 for x in manifest if x["meta"]["raw_license"] == "CC-BY-4.0"),
        "rejected_or_skipped_count": len(rejects),
    }
    (OUT_DIR / "census.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"[SciDraw] Done: ingested={len(manifest)} "
        f"(CC0={summary['ingested_cc0']}, CC-BY-4.0={summary['ingested_cc_by_4']}) "
        f"rasters_skipped={summary['live_rasters_skipped']}"
    )
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Ingest SciDraw native vector SVGs (skipping rasters)")
    ap.add_argument("--limit", type=int, default=0, help="Max vector SVGs to ingest (0 = all ~614)")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    run(limit=args.limit, workers=args.workers)
