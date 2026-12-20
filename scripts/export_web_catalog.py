#!/usr/bin/env python3
"""Export a compact, browser-ready V1.0 starter catalog (`corpus/packs/core-web-catalog.json`)
from `corpus/packs/pack-core-hero.fspack`:
  1. Compact searchable metadata index for ALL 900 hero icons.
  2. Inline normalized SVG strings for the top ~150 lightest, highest-demand hero icons
     balanced across all 5 native-SVG sources & core biomedical domains.
  3. Hard size & legal/security verification:
     - <= 1.2 MB uncompressed (<= 1,200,000 B) and <= 300 KB gzipped (<= 300,000 B).
     - 0% CC-BY-SA/NC/ND/GPL/trademark/HRA-PD leaks, 100% valid XML & JSON.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from ingest_common import CORPUS_DIR, check_trademark, normalize_spdx

HERO_PACK = CORPUS_DIR / "packs" / "pack-core-hero.fspack"
OUT_JSON = CORPUS_DIR / "packs" / "core-web-catalog.json"
TEMPLATES_INDEX = CORPUS_DIR / "templates" / "index.json"

MAX_UNCOMPRESSED_BYTES = 1_200_000  # Strictly <= 1.2 MB
MAX_GZIPPED_BYTES = 300_000         # Strictly <= 300 KB

HIGH_DEMAND_KEYWORDS = (
    "t_cell", "t-cell", "lymphocyte", "macrophage", "neutrophil", "dendritic", "cancer", "tumor",
    "receptor", "antibody", "mhc", "cd4", "cd8", "cytokine", "antigen", "channel", "protein",
    "virus", "bacteria", "dna", "rna", "plasmid", "crispr", "chromosome", "mitochondri", "golgi",
    "autophag", "phospholipid", "neuron", "mouse", "zebrafish", "human", "heart", "lung", "organ",
    "syringe", "pipet", "microscope", "plate", "well", "tube", "blot", "pcr", "flask", "petri",
    "cytomet", "seq", "vaccine", "pill", "blood", "clinical", "arrow",
)


def load_template_icon_ids() -> Set[str]:
    used: Set[str] = set()
    if not TEMPLATES_INDEX.exists():
        return used
    idx = json.loads(TEMPLATES_INDEX.read_text(encoding="utf-8"))
    for ent in idx.get("templates", []):
        p = CORPUS_DIR / "templates" / ent["file"]
        if p.exists():
            doc = json.loads(p.read_text(encoding="utf-8"))
            used.update(doc.get("attribution", {}).keys())
    return used


def load_hero_pack() -> Tuple[str, Dict[str, Any], Dict[str, str]]:
    pack_bytes = HERO_PACK.read_bytes()
    pack_sha = hashlib.sha256(pack_bytes).hexdigest()
    raw_tar = subprocess.run(
        ["zstd", "-d", "-c", str(HERO_PACK)],
        check=True,
        capture_output=True,
    ).stdout
    svgs: Dict[str, str] = {}
    manifest = None
    with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            data = tf.extractfile(member).read()
            if member.name == "manifest.v1.json":
                manifest = json.loads(data.decode("utf-8"))
            elif member.name.startswith("svgs/") and member.name.endswith(".svg"):
                svgs[member.name] = data.decode("utf-8")
    assert manifest is not None, "missing manifest.v1.json in pack-core-hero.fspack"
    return pack_sha, manifest, svgs


def demand_score(ic: Dict[str, Any], svg_len: int, template_ids: Set[str]) -> Tuple[int, int, str]:
    """Lower tuple = higher priority for inline inclusion."""
    hay = f"{ic['id']} {ic['title']} {ic['category']}".lower()
    in_template = 0 if ic["id"] in template_ids else 1
    kw_hits = sum(1 for kw in HIGH_DEMAND_KEYWORDS if kw in hay)
    has_tm_port = any(p["name"] == "membrane_mid" for p in ic.get("anchor_ports", []))
    # Strongly prefer lightweight, high-demand, template-used, and transmembrane-dockable icons
    demand_tier = 0 if (in_template == 0 or kw_hits >= 2 or has_tm_port) else (1 if kw_hits == 1 else 2)
    # Weight byte size cleanly so we stay well under the 1.2 MB total cap
    return (demand_tier, svg_len, ic["id"])


def select_inline_icons(
    icons: List[Dict[str, Any]],
    svgs: Dict[str, str],
    template_ids: Set[str],
    target_count: int,
    max_svg_budget_bytes: int,
) -> Dict[str, str]:
    """Select ~150 lightest, highest-demand hero SVGs balanced across all 5 sources."""
    by_source: Dict[str, List[Tuple[Tuple[int, int, str], Dict[str, Any], str]]] = defaultdict(list)
    for ic in icons:
        svg = svgs[ic["svg_path"]]
        slen = len(svg.encode("utf-8"))
        # Individual inline icon cap keeps all 150 icons snappy for instant browser DOM/Canvas decode
        if slen <= 7_000:
            by_source[ic["source"]].append((demand_score(ic, slen, template_ids), ic, svg))

    for src in by_source:
        by_source[src].sort(key=lambda x: x[0])

    # Balanced source quotas summing to target_count across all 5 sources
    source_order = [
        "niaid_bioart",
        "reactome",
        "healthicons",
        "scidraw",
        "bioicons_servier",
        "bioicons_community",
    ]
    sources = [s for s in source_order if s in by_source] + [s for s in sorted(by_source) if s not in source_order]
    cursors = {s: 0 for s in sources}
    selected: Dict[str, str] = {}
    used_svg_bytes = 0

    # Round-robin across all sources so every source is evenly represented (~20-35 each)
    while len(selected) < target_count:
        progressed = False
        for src in sources:
            if len(selected) >= target_count:
                break
            pool = by_source[src]
            cur = cursors[src]
            while cur < len(pool):
                _score, ic, svg = pool[cur]
                cur += 1
                slen = len(svg.encode("utf-8"))
                # Account for JSON escaping overhead (~1.06x)
                est_bytes = int(slen * 1.06) + len(ic["id"]) + 8
                if used_svg_bytes + est_bytes <= max_svg_budget_bytes:
                    selected[ic["id"]] = svg
                    used_svg_bytes += est_bytes
                    progressed = True
                    break
            cursors[src] = cur
        if not progressed:
            break

    return dict(sorted(selected.items()))


def build_compact_icon_row(ic: Dict[str, Any], has_inline: bool) -> Dict[str, Any]:
    sem = ic.get("semantics") or {}
    tags = sorted(set((sem.get("ontology_ids") or []) + (sem.get("synonyms") or [])))[:10]
    hidden_aliases = sorted(set(sem.get("hidden_search_aliases") or []))[:6]
    ports = [
        {"name": p["name"], "x": round(float(p["x"]), 1), "y": round(float(p["y"]), 1)}
        for p in (ic.get("anchor_ports") or [])
    ]
    row: Dict[str, Any] = {
        "id": ic["id"],
        "title": ic["title"],
        "source": ic["source"],
        "author": ic["author"],
        "spdx": ic["spdx"],
        "zero_attribution_eligible": bool(ic["zero_attribution_eligible"]),
        "cc_by_3_strict_warning": bool(ic["cc_by_3_strict_warning"]),
        "category": ic["category"],
        "tier": ic["tier"],
        "viewbox": [round(float(ic["viewbox_width"]), 2), round(float(ic["viewbox_height"]), 2)],
        "tags": tags,
        "anchor_ports": ports,
        "modifications_history": ic["modifications_history"],
        "has_inline_svg": has_inline,
    }
    if hidden_aliases:
        row["hidden_search_aliases"] = hidden_aliases
    return row


def validate_catalog(catalog_path: Path, hero_manifest: Dict[str, Any], hero_svgs: Dict[str, str]) -> Dict[str, Any]:
    raw_bytes = catalog_path.read_bytes()
    gz_bytes = gzip.compress(raw_bytes, compresslevel=9)
    assert len(raw_bytes) <= MAX_UNCOMPRESSED_BYTES, (
        f"core-web-catalog.json too large: {len(raw_bytes):,} B > {MAX_UNCOMPRESSED_BYTES:,} B"
    )
    assert len(gz_bytes) <= MAX_GZIPPED_BYTES, (
        f"core-web-catalog.json.gz too large: {len(gz_bytes):,} B > {MAX_GZIPPED_BYTES:,} B"
    )

    def no_dup_hook(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError(f"Duplicate JSON key: {k}")
            d[k] = v
        return d

    obj = json.loads(raw_bytes.decode("utf-8"), object_pairs_hook=no_dup_hook)
    assert obj["schema_version"] == "figsmith.web_catalog.v1"
    icons = obj["icons"]
    svgs_map = obj["svgs"]
    hero_by_id = {ic["id"]: ic for ic in hero_manifest["icons"]}

    assert len(icons) == len(hero_by_id) == 900, f"Expected 900 icons, got {len(icons)}"
    assert obj["total_icons"] == 900
    assert obj["inline_svg_count"] == len(svgs_map) >= 150, f"Expected >=150 inline SVGs, got {len(svgs_map)}"

    inline_flagged = 0
    for row in icons:
        iid = row["id"]
        assert iid in hero_by_id
        hc = hero_by_id[iid]
        spdx_res = normalize_spdx(row["spdx"])
        assert spdx_res is not None, f"Disallowed SPDX leak: {iid} ({row['spdx']})"
        assert row["zero_attribution_eligible"] == spdx_res[1]
        col = (hc.get("collection") or "").lower()
        if "human reference atlas" in col:
            assert not row["zero_attribution_eligible"], f"NIAID HRA PD leak: {iid}"
        assert check_trademark(iid, row["title"], row["author"]) is None, f"Trademark leak: {iid}"
        assert len(row["modifications_history"]) >= 1
        minor = min(float(row["viewbox"][0]), float(row["viewbox"][1]))
        assert abs(minor - 128.0) <= 0.5, f"Non-128 canonical viewbox on {iid}: {row['viewbox']}"
        if row["has_inline_svg"]:
            inline_flagged += 1
            assert iid in svgs_map, f"Missing inline SVG for {iid}"

    assert inline_flagged == len(svgs_map)

    # Validate every inline SVG parses cleanly as XML, has <svg root, zero XSS/raster, exact hero SHA-256
    unsafe_re = re.compile(r"<script\b|<foreignObject\b|<image\b|javascript:|data:image/", re.IGNORECASE)
    for iid, svg_text in svgs_map.items():
        assert not unsafe_re.search(svg_text), f"Unsafe construct in inline SVG {iid}"
        root = ET.fromstring(svg_text)
        assert root.tag.endswith("svg"), f"Inline SVG root is not <svg>: {iid}"
        expected_svg = hero_svgs[hero_by_id[iid]["svg_path"]]
        assert svg_text == expected_svg, f"Inline SVG differs from pack-core-hero.fspack for {iid}"

    return {
        "path": str(catalog_path),
        "uncompressed_bytes": len(raw_bytes),
        "uncompressed_kb": round(len(raw_bytes) / 1024.0, 2),
        "uncompressed_mb": round(len(raw_bytes) / (1024.0 * 1024.0), 3),
        "gzipped_bytes": len(gz_bytes),
        "gzipped_kb": round(len(gz_bytes) / 1024.0, 2),
        "total_icons": len(icons),
        "inline_svg_count": len(svgs_map),
        "source_counts": obj["source_counts"],
        "inline_source_counts": obj["inline_source_counts"],
        "license_counts": obj["license_counts"],
        "inline_license_counts": obj["inline_license_counts"],
        "zero_attribution_count": obj["zero_attribution_count"],
        "cc_by_3_count": obj["cc_by_3_count"],
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "leaks": 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Export browser-ready core-web-catalog.json from pack-core-hero.fspack")
    ap.add_argument("--inline-count", type=int, default=155, help="Target inline SVG count (~150)")
    ap.add_argument("--out", type=Path, default=OUT_JSON)
    args = ap.parse_args()

    pack_sha, manifest, hero_svgs = load_hero_pack()
    icons = sorted(manifest["icons"], key=lambda x: x["id"])
    template_ids = load_template_icon_ids()

    # Measure exact metadata overhead first so we can budget inline SVGs strictly under 1.2 MB
    probe_rows = [build_compact_icon_row(ic, False) for ic in icons]
    meta_est = len(json.dumps(probe_rows, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    svg_budget = MAX_UNCOMPRESSED_BYTES - meta_est - 8_000
    assert svg_budget > 200_000, f"Metadata alone too large: {meta_est} B"

    inline_svgs = select_inline_icons(
        icons, hero_svgs, template_ids, target_count=args.inline_count, max_svg_budget_bytes=svg_budget
    )
    rows = [build_compact_icon_row(ic, ic["id"] in inline_svgs) for ic in icons]

    source_counts = dict(sorted(Counter(r["source"] for r in rows).items()))
    inline_source_counts = dict(sorted(Counter(r["source"] for r in rows if r["has_inline_svg"]).items()))
    license_counts = dict(sorted(Counter(r["spdx"] for r in rows).items()))
    inline_license_counts = dict(sorted(Counter(r["spdx"] for r in rows if r["has_inline_svg"]).items()))

    payload = {
        "schema_version": "figsmith.web_catalog.v1",
        "pack_id": manifest["pack_id"],
        "pack_sha256": pack_sha,
        "total_icons": len(rows),
        "inline_svg_count": len(inline_svgs),
        "zero_attribution_count": sum(1 for r in rows if r["zero_attribution_eligible"]),
        "cc_by_3_count": sum(1 for r in rows if r["cc_by_3_strict_warning"]),
        "source_counts": source_counts,
        "inline_source_counts": inline_source_counts,
        "license_counts": license_counts,
        "inline_license_counts": inline_license_counts,
        "icons": rows,
        "svgs": inline_svgs,
    }

    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, sort_keys=True).encode("utf-8")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(encoded)

    report = validate_catalog(args.out, manifest, hero_svgs)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
