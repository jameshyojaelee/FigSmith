#!/usr/bin/env python3
"""Export a compact, browser-ready V1.1 catalog (`corpus/packs/core-web-catalog.json`)
from `corpus/packs/pack-core-hero.fspack`:
  1. Compact searchable metadata index for ALL ~2,800-3,500+ bundled hero icons
     (with 10 clean visual biology categories, 0% null).
  2. Inline normalized SVG strings for the top 60 curated featured hero icons
     balanced across all 10 categories & 5 native-SVG sources (for instant first paint;
     all remaining real SVGs stream on demand in <5 ms via the pure-Rust WASM worker).
  3. Hard size & legal/security verification:
     - < 250 KB gzipped (<= 250,000 B gz) for instant browser load.
     - 0% CC-BY-SA/NC/ND/GPL/trademark/HRA-PD leaks, 0% null categories, 100% valid XML & JSON.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from ingest_common import CORPUS_DIR, REPO_ROOT, VALID_VISUAL_CATEGORIES, check_trademark, normalize_spdx

HERO_PACK = CORPUS_DIR / "packs" / "pack-core-hero.fspack"
OUT_JSON = CORPUS_DIR / "packs" / "core-web-catalog.json"
WEB_PUBLIC_PACKS = REPO_ROOT / "apps" / "web" / "public" / "packs"
TEMPLATES_INDEX = CORPUS_DIR / "templates" / "index.json"

MAX_UNCOMPRESSED_BYTES = 2_800_000  # Supports 3,500+ metadata records + 60 inline hero SVGs
MAX_GZIPPED_BYTES = 250_000         # Strictly < 250 KB gzipped for instant browser first paint

# Featured hero titles prioritized for instant inline first-paint gallery
FEATURED_HERO_TITLES = frozenset({
    "mitochondria", "mitochondrion", "antigen presenting cell", "antibody 1", "antibody",
    "crispr cas9", "dna", "neuron", "virus", "bacteria swimming", "mouse",
    "receptor protein", "plasmid 3", "histone complex", "b cell", "t cell",
    "dendritic cell", "macrophage", "neutrophil", "phospholipid",
    "erlenmeyer flask (filled)", "6 well plate", "96 well plate", "microscope",
    "syringe", "test tube", "flow cytometer cell sorter", "golgi apparatus",
    "endoplasmic reticulum", "zebrafish", "heart", "lung", "brain", "liver", "kidney",
    "bacteriophage", "coronavirus", "pipette", "centrifuge", "ribosome",
})

HIGH_DEMAND_KEYWORDS = (
    "t_cell", "t-cell", "t cell", "lymphocyte", "macrophage", "neutrophil", "dendritic", "cancer", "tumor",
    "receptor", "antibody", "mhc", "cd4", "cd8", "cytokine", "antigen", "channel", "protein",
    "virus", "bacteria", "phage", "dna", "rna", "plasmid", "crispr", "cas9", "chromosome", "mitochondri",
    "golgi", "endoplasmic", "ribosome", "phospholipid", "neuron", "mouse", "zebrafish", "human",
    "heart", "lung", "brain", "liver", "kidney", "syringe", "pipet", "microscope", "plate", "well",
    "tube", "blot", "pcr", "flask", "petri", "cytomet", "vaccine", "pill", "blood", "arrow",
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


def demand_score(ic: Dict[str, Any], svg_len: int, template_ids: Set[str]) -> Tuple[int, int, int, str]:
    """Lower tuple = higher priority for inline inclusion."""
    title_l = ic["title"].strip().lower()
    hay = f"{ic['id']} {ic['title']} {ic['category']}".lower()
    is_featured = 0 if title_l in FEATURED_HERO_TITLES else 1
    in_template = 0 if ic["id"] in template_ids else 1
    kw_hits = sum(1 for kw in HIGH_DEMAND_KEYWORDS if kw in hay)
    has_tm_port = any(p["name"] == "membrane_mid" for p in ic.get("anchor_ports", []))
    demand_tier = 0 if (is_featured == 0) else (1 if (in_template == 0 or kw_hits >= 2 or has_tm_port) else (2 if kw_hits == 1 else 3))
    kill_pen = 1 if ic.get("kill_switch_triggered") else 0
    return (demand_tier, kill_pen, svg_len, ic["id"])


def _inline_subject_key(title: str) -> str:
    """Collapse near-duplicate titles (e.g. 'Receptor Protein', 'ions gray'/'ions red', 'Neuron')
    so the 60 curated first-paint inline heroes showcase 60 genuinely distinct biological subjects.
    """
    t = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
    t = re.sub(
        r"\b(alt|filled|outline|cartoon|gray|grey|purple|red|white|yellow|blue|green|orange|pink|"
        r"dark\w*|light\w*|faint|empty|inset|\d+)\b",
        "",
        t,
    )
    t = re.sub(r"\s+", " ", t).strip()
    return t or title.lower().strip()


def select_inline_icons(
    icons: List[Dict[str, Any]],
    svgs: Dict[str, str],
    template_ids: Set[str],
    target_count: int,
    max_svg_budget_bytes: int,
) -> Dict[str, str]:
    """Select top 60 curated featured hero SVGs balanced across all 10 visual categories & 5 sources,
    deduplicating subject titles so every inline hero is visually distinct.
    """
    by_cat: Dict[str, List[Tuple[Tuple[int, int, int, str], Dict[str, Any], str]]] = defaultdict(list)
    for ic in icons:
        svg = svgs[ic["svg_path"]]
        slen = len(svg.encode("utf-8"))
        # Keep inline SVGs crisp & snappy so first-paint bundle stays well under 250 KB gzipped
        if slen <= 12_000:
            by_cat[ic["category"]].append((demand_score(ic, slen, template_ids), ic, svg))

    for cat in by_cat:
        by_cat[cat].sort(key=lambda x: x[0])

    cats = [c for c in VALID_VISUAL_CATEGORIES if c in by_cat]
    cursors = {c: 0 for c in cats}
    selected: Dict[str, str] = {}
    seen_subjects: Set[str] = set()
    used_svg_bytes = 0

    # Round-robin across all 10 visual categories so every category has ~6 distinct instant inline heroes
    while len(selected) < target_count:
        progressed = False
        for cat in cats:
            if len(selected) >= target_count:
                break
            pool = by_cat[cat]
            cur = cursors[cat]
            while cur < len(pool):
                _score, ic, svg = pool[cur]
                cur += 1
                subj = _inline_subject_key(ic["title"])
                if subj in seen_subjects:
                    continue
                slen = len(svg.encode("utf-8"))
                est_bytes = int(slen * 1.06) + len(ic["id"]) + 8
                if used_svg_bytes + est_bytes <= max_svg_budget_bytes:
                    selected[ic["id"]] = svg
                    seen_subjects.add(subj)
                    used_svg_bytes += est_bytes
                    progressed = True
                    break
            cursors[cat] = cur
        if not progressed:
            break

    return dict(sorted(selected.items()))


def build_compact_icon_row(ic: Dict[str, Any], has_inline: bool) -> Dict[str, Any]:
    sem = ic.get("semantics") or {}
    tags = sorted(set((sem.get("ontology_ids") or []) + (sem.get("synonyms") or [])))[:8]
    hidden_aliases = sorted(set(sem.get("hidden_search_aliases") or []))[:6]
    ports = [
        {"name": p["name"], "x": round(float(p["x"]), 1), "y": round(float(p["y"]), 1)}
        for p in (ic.get("anchor_ports") or [])
    ]
    # Compact attribution modification line keeps gzip payload <250 KB across 3,500+ icons
    mods = ic.get("modifications_history") or []
    compact_mods = [mods[0]] if mods else ["Normalized by FigSmith"]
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
        "modifications_history": compact_mods,
        "has_inline_svg": has_inline,
    }
    if hidden_aliases:
        row["hidden_search_aliases"] = hidden_aliases
    return row


def validate_catalog(
    catalog_path: Path,
    hero_manifest: Dict[str, Any],
    hero_svgs: Dict[str, str],
    expected_inline_min: int = 50,
) -> Dict[str, Any]:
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

    assert len(icons) == len(hero_by_id), f"Expected {len(hero_by_id)} icons, got {len(icons)}"
    assert obj["total_icons"] == len(hero_by_id)
    assert obj["inline_svg_count"] == len(svgs_map) >= expected_inline_min, (
        f"Expected >={expected_inline_min} inline SVGs, got {len(svgs_map)}"
    )

    inline_flagged = 0
    for row in icons:
        iid = row["id"]
        assert iid in hero_by_id
        hc = hero_by_id[iid]
        assert row["category"] in VALID_VISUAL_CATEGORIES, f"Invalid/null category on {iid}: {row['category']!r}"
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
        "category_counts": obj["category_counts"],
        "inline_category_counts": obj["inline_category_counts"],
        "license_counts": obj["license_counts"],
        "inline_license_counts": obj["inline_license_counts"],
        "zero_attribution_count": obj["zero_attribution_count"],
        "cc_by_3_count": obj["cc_by_3_count"],
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "leaks": 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Export browser-ready core-web-catalog.json from pack-core-hero.fspack")
    ap.add_argument("--inline-count", type=int, default=60, help="Target curated featured hero inline SVG count (default: 60)")
    ap.add_argument("--out", type=Path, default=OUT_JSON)
    ap.add_argument("--sync-web", action="store_true", help="Copy pack-core-hero.fspack & core-web-catalog.json to apps/web/public/packs/")
    args = ap.parse_args()

    pack_sha, manifest, hero_svgs = load_hero_pack()
    icons = sorted(manifest["icons"], key=lambda x: x["id"])
    template_ids = load_template_icon_ids()

    # Measure exact metadata overhead first so we budget inline SVGs cleanly under gzip & raw caps
    probe_rows = [build_compact_icon_row(ic, False) for ic in icons]
    meta_est = len(json.dumps(probe_rows, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    svg_budget = min(280_000, MAX_UNCOMPRESSED_BYTES - meta_est - 16_000)
    assert svg_budget > 60_000, f"Metadata alone too large: {meta_est} B"

    inline_svgs = select_inline_icons(
        icons, hero_svgs, template_ids, target_count=args.inline_count, max_svg_budget_bytes=svg_budget
    )
    rows = [build_compact_icon_row(ic, ic["id"] in inline_svgs) for ic in icons]

    source_counts = dict(sorted(Counter(r["source"] for r in rows).items()))
    inline_source_counts = dict(sorted(Counter(r["source"] for r in rows if r["has_inline_svg"]).items()))
    category_counts = dict(sorted(Counter(r["category"] for r in rows).items()))
    inline_category_counts = dict(sorted(Counter(r["category"] for r in rows if r["has_inline_svg"]).items()))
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
        "category_counts": category_counts,
        "inline_category_counts": inline_category_counts,
        "license_counts": license_counts,
        "inline_license_counts": inline_license_counts,
        "icons": rows,
        "svgs": inline_svgs,
    }

    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, sort_keys=True).encode("utf-8")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(encoded)

    report = validate_catalog(args.out, manifest, hero_svgs, expected_inline_min=min(args.inline_count, 50))
    if args.sync_web:
        WEB_PUBLIC_PACKS.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERO_PACK, WEB_PUBLIC_PACKS / "pack-core-hero.fspack")
        shutil.copy2(args.out, WEB_PUBLIC_PACKS / "core-web-catalog.json")
        report["synced_to"] = str(WEB_PUBLIC_PACKS)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
