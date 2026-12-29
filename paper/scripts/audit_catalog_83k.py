#!/usr/bin/env python3
"""Full 8-Pack & Web 2-Pack Catalog Reconciliation, Raw-vs-Idempotency Normalization
IoU Separation, and 287-Query Ontology Search Scaling & Chemistry-Dilution Benchmark.

Outputs:
  paper/data/catalog_83k_audit.json

All paths are configurable via CLI flags or environment variables (`FIGSMITH_BIN`,
`PAPER_DATA_DIR`, `FIGSMITH_NORM_BENCH`) with portable repo-relative defaults.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import hashlib
import io
import json
import math
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from lxml import etree

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]


def resolve_figsmith_bin(repo_root: Path, explicit: Optional[str] = None) -> Path:
    candidates: List[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    if os.environ.get("FIGSMITH_BIN"):
        candidates.append(Path(os.environ["FIGSMITH_BIN"]).expanduser())
    candidates.extend([
        repo_root / "target" / "release" / "figsmith",
        repo_root / "target" / "debug" / "figsmith",
    ])
    which_bin = shutil.which("figsmith")
    if which_bin:
        candidates.append(Path(which_bin))
    for cand in candidates:
        if cand.exists() and os.access(cand, os.X_OK):
            return cand.resolve()
    return candidates[0].resolve() if candidates else (repo_root / "target" / "release" / "figsmith")


def resolve_paper_data_dir(repo_root: Path, explicit: Optional[str] = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    for env_key in ("PAPER_DATA_DIR", "FIGSMITH_PAPER_DATA"):
        if os.environ.get(env_key):
            return Path(os.environ[env_key]).expanduser().resolve()
    return (repo_root / "paper" / "_external_data").resolve()


REPO_ROOT = DEFAULT_REPO_ROOT
CORPUS_PACKS = REPO_ROOT / "corpus" / "packs"
WEB_PACKS = REPO_ROOT / "apps" / "web" / "public" / "packs"
EXT_ROOT = resolve_paper_data_dir(REPO_ROOT) / "external"
FIGSMITH_BIN = resolve_figsmith_bin(REPO_ROOT)
NORM_BENCH_BIN = EXT_ROOT / "norm_target" / "release" / "norm_bench"
OUT_JSON = REPO_ROOT / "paper" / "data" / "catalog_83k_audit.json"
SCRATCH_WORK_DIR: Optional[Path] = None

ZERO_ATTRIBUTION_LICENSES = {"CC0-1.0", "US-Gov-PD", "PDM-1.0"}
ALLOWED_SPDX = {
    "CC0-1.0",
    "US-Gov-PD",
    "PDM-1.0",
    "MIT",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "CC-BY-4.0",
    "CC-BY-3.0",
}


def log(msg: str) -> None:
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def quantile(vals: List[float], q: float) -> Optional[float]:
    if not vals:
        return None
    s = sorted(vals)
    idx = q * (len(s) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return round(s[lo], 6)
    frac = idx - lo
    return round(s[lo] * (1.0 - frac) + s[hi] * frac, 6)


def summarize_floats(vals: List[float]) -> Dict[str, Any]:
    if not vals:
        return {"n": 0}
    return {
        "n": len(vals),
        "mean": round(statistics.fmean(vals), 6),
        "median": quantile(vals, 0.50),
        "p10": quantile(vals, 0.10),
        "p25": quantile(vals, 0.25),
        "p75": quantile(vals, 0.75),
        "p90": quantile(vals, 0.90),
        "min": round(min(vals), 6),
        "max": round(max(vals), 6),
    }


def load_trademark_denylist() -> Tuple[List[List[str]], List[List[str]], List[List[str]]]:
    """Parse crates/figsmith-svg/data/trademark_denylist.toml using exact FigSmith normalization."""
    toml_path = REPO_ROOT / "crates" / "figsmith-svg" / "data" / "trademark_denylist.toml"
    text = toml_path.read_text()

    def norm_brand(s: str) -> List[str]:
        out = []
        cur = []
        for ch in s.strip().lower():
            if ch.isascii() and ch.isalnum():
                cur.append(ch)
            elif ch in "-_ \t/.":
                if cur:
                    out.append("".join(cur))
                    cur = []
        if cur:
            out.append("".join(cur))
        return out

    def extract_array(key: str) -> List[List[str]]:
        m = re.search(rf"^{key}\s*=\s*\[(.*?)\]", text, re.MULTILINE | re.DOTALL)
        if not m:
            return []
        vals = re.findall(r'"([^"]+)"', m.group(1))
        return [norm_brand(v) for v in vals if norm_brand(v)]

    return (
        extract_array("exact_brands"),
        extract_array("software_logos"),
        extract_array("hardware_trade_dress"),
    )


def normalize_tokens(s: str) -> List[str]:
    out = []
    cur = []
    for ch in s.strip().lower():
        if ch.isascii() and ch.isalnum():
            cur.append(ch)
        elif ch in "-_ \t/.":
            if cur:
                out.append("".join(cur))
                cur = []
    if cur:
        out.append("".join(cur))
    return out


def check_trademark_fields(
    icon_id: str,
    title: str,
    author: str,
    synonyms: List[str],
    exact_brands: List[List[str]],
    software_logos: List[List[str]],
    hardware_td: List[List[str]],
) -> Optional[str]:
    """Mirror crates/figsmith-svg/src/license.rs check_trademark_firewall + scan public synonyms."""
    id_toks = normalize_tokens(icon_id)
    title_toks = normalize_tokens(title)
    author_toks = normalize_tokens(author)
    syn_toks_list = [normalize_tokens(s) for s in synonyms if s]

    def has_phrase(hay: List[str], phrase: List[str]) -> bool:
        n = len(phrase)
        if n == 0 or n > len(hay):
            return False
        return any(hay[i : i + n] == phrase for i in range(len(hay) - n + 1))

    # Exact brands checked against standalone id/title/synonym
    for phrase in exact_brands:
        if id_toks == phrase or title_toks == phrase or any(st == phrase for st in syn_toks_list):
            return " ".join(phrase)
    # Software logos checked in id, title, and public synonyms
    for phrase in software_logos:
        if has_phrase(id_toks, phrase) or has_phrase(title_toks, phrase) or any(has_phrase(st, phrase) for st in syn_toks_list):
            return " ".join(phrase)
    # Hardware trade dress checked in id, title, author, and public synonyms
    for phrase in hardware_td:
        if (
            has_phrase(id_toks, phrase)
            or has_phrase(title_toks, phrase)
            or has_phrase(author_toks, phrase)
            or any(has_phrase(st, phrase) for st in syn_toks_list)
        ):
            return " ".join(phrase)
    return None


def audit_svg_xml(svg_bytes: bytes, parser: etree.XMLParser) -> Tuple[bool, List[str]]:
    """Strict XML well-formedness & active-content firewall check."""
    issues: List[str] = []
    try:
        root = etree.fromstring(svg_bytes, parser=parser)
    except Exception as exc:
        return False, [f"xml_parse_error:{str(exc)[:120]}"]

    local_root = etree.QName(root).localname if isinstance(root.tag, str) else ""
    if local_root != "svg":
        issues.append(f"non_svg_root:{local_root}")

    for el in root.iter():
        if not isinstance(el.tag, str):
            continue
        lname = etree.QName(el).localname.lower()
        if lname in ("script", "foreignobject"):
            issues.append(f"forbidden_element:{lname}")
        for k, v in el.attrib.items():
            kl = etree.QName(k).localname.lower() if "}" in k else k.lower()
            vl = (v or "").strip().lower()
            if kl.startswith("on"):
                issues.append(f"event_handler:{kl}")
            if "javascript:" in vl or "data:text/html" in vl:
                issues.append(f"unsafe_uri:{kl}")
            if lname == "image" and (vl.startswith("http://") or vl.startswith("https://") or vl.startswith("file://")):
                issues.append(f"external_image:{kl}")
    return len(issues) == 0, issues


def classify_collision_group(rows: List[Dict[str, Any]]) -> Tuple[str, str]:
    """Classify WHY a group of distinct icon IDs shares an identical normalized SVG hash."""
    ids = [r["id"] for r in rows]
    packs = sorted({r["pack_id"] for r in rows})
    if len(packs) > 1:
        return "cross_pack_distinct_id_duplicate", "multi_pack"

    if all(i.startswith("fs_ed_chm_") for i in ids):
        submods = sorted({"_".join(i.split("_")[:4]) for i in ids})
        titles_lower = [r["title"].strip().lower() for r in rows]
        if len(set(titles_lower)) == 1:
            return "chemical_exact_synonym_cross_submodule", "+".join(submods)
        return "chemical_synonym_or_isomer_cross_submodule", "+".join(submods)

    if all(i.startswith("fs_ed_") for i in ids):
        submods = sorted({"_".join(i.split("_")[:3]) for i in ids})
        cats = sorted({r["category"] for r in rows})
        detail = "+".join(submods) + ("|same_cat" if len(cats) == 1 else "|cross_cat")
        return "editorial_parametric_template_reuse", detail

    return "other_duplicate_artwork", "+".join(sorted({r["source"] for r in rows}))


def part1_catalog_reconciliation() -> Tuple[Dict[str, Any], List[Dict[str, Any]], Path]:
    """Audit all 8 .fspack archives + web manifests + 184 shared hashes, and extract
    stratified 500 SVGs + build bio-only pack-core-hero for Task 1.3."""
    log("=== PART 1: Full 8-Pack & Web 2-Pack Catalog Reconciliation ===")
    packs_index = json.loads((CORPUS_PACKS / "packs-index.json").read_text())
    web_manifest = json.loads((WEB_PACKS / "packs-manifest.json").read_text())
    v4_index = json.loads((WEB_PACKS / "v4-search-index.json").read_text())

    index_sha = {p["filename"]: p["sha256"] for p in packs_index["packs"]}
    web_sha = {p["filename"]: p["sha256"] for p in web_manifest["packs"]}

    exact_brands, software_logos, hardware_td = load_trademark_denylist()
    xml_parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)

    pack_summaries: List[Dict[str, Any]] = []
    all_entries: List[Dict[str, Any]] = []
    unique_svg_audit: Dict[str, Tuple[bool, List[str]]] = {}
    sha_mismatches = 0
    missing_svg_files = 0
    disallowed_licenses: List[Dict[str, Any]] = []
    trademark_hits: List[Dict[str, Any]] = []

    # Keep SVG bytes for stratified 500 sample selection (by pack)
    rng = random.Random(20261228)
    sample_candidates_by_pack: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    # Always build fresh scratch packs for the bio-only vs full search arms so stale packs are never reused
    work_tmp = SCRATCH_WORK_DIR if SCRATCH_WORK_DIR is not None else Path(tempfile.mkdtemp(prefix="figsmith_cat83k_"))
    bio_packs_dir = work_tmp / "bio_only_8_packs"
    bio_web_dir = work_tmp / "bio_only_web_2_packs"
    web_2_dir = work_tmp / "web_2_packs"
    for d in (bio_packs_dir, bio_web_dir, web_2_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    pack_files = sorted(CORPUS_PACKS.glob("*.fspack"))
    assert len(pack_files) == 8, f"Expected 8 packs, found {len(pack_files)}"

    # Decide stratified target counts per pack totaling 500 SVGs
    pack_sample_quota = {
        "pack-core-hero": 140,
        "pack-editorial-v3": 80,
        "pack-bioicons-community": 70,
        "pack-niaid-bioart": 50,
        "pack-reactome-molecular": 50,
        "pack-health-clinical-cc0": 40,
        "pack-scidraw-models": 40,
        "pack-zero-attribution-cc0": 30,
    }

    for pf in pack_files:
        t0 = time.perf_counter()
        comp_bytes = pf.read_bytes()
        comp_sha = sha256_bytes(comp_bytes)
        idx_ok = index_sha.get(pf.name) == comp_sha

        raw_tar = subprocess.check_output(["zstd", "-dc", str(pf)])
        members: Dict[str, bytes] = {}
        with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as tf:
            for m in tf.getmembers():
                if m.isfile():
                    f = tf.extractfile(m)
                    if f is not None:
                        members[m.name] = f.read()

        manifest = json.loads(members["manifest.v1.json"])
        pack_id = manifest["pack_id"]
        icons = manifest["icons"]
        lic_counts = Counter()
        src_counts = Counter()
        cat_counts = Counter()
        tier_counts = Counter()
        pack_sha_bad = 0
        pack_xml_bad = 0
        chm_count = 0

        # Pre-select sample indices for this pack deterministically
        quota = pack_sample_quota.get(pack_id, 30)
        if pack_id == "pack-core-hero":
            # Stratify within pack-core-hero across sources (chem vs non-chem editorial vs servier vs niaid vs studio)
            by_grp = defaultdict(list)
            for idx, ic in enumerate(icons):
                if ic["id"].startswith("fs_ed_chm_"):
                    grp = "chm"
                else:
                    grp = ic.get("source", "other")
                by_grp[grp].append(idx)
            chosen_indices = set()
            grp_quotas = {"chm": 40, "figsmith_editorial": 40, "bioicons_servier": 25, "niaid_bioart": 20, "figsmith_studio": 15}
            for grp, q in grp_quotas.items():
                pool = by_grp.get(grp, [])
                if pool:
                    chosen_indices.update(rng.sample(pool, min(q, len(pool))))
        else:
            chosen_indices = set(rng.sample(range(len(icons)), min(quota, len(icons))))

        for idx, ic in enumerate(icons):
            ic_id = ic["id"]
            spdx = ic["spdx"]
            src = ic.get("source", "")
            cat = ic.get("category", "")
            tier = ic.get("tier", "")
            sha_norm = ic["sha256_norm"]
            svg_path = ic["svg_path"]
            if ic_id.startswith("fs_ed_chm_"):
                chm_count += 1

            lic_counts[spdx] += 1
            src_counts[src] += 1
            cat_counts[cat] += 1
            tier_counts[tier] += 1

            if spdx not in ALLOWED_SPDX:
                disallowed_licenses.append({"pack_id": pack_id, "id": ic_id, "spdx": spdx})

            pub_syns = ic.get("semantics", {}).get("synonyms", []) if isinstance(ic.get("semantics"), dict) else []
            tm = check_trademark_fields(
                ic_id,
                ic.get("title", ""),
                ic.get("author", ""),
                pub_syns,
                exact_brands,
                software_logos,
                hardware_td,
            )
            if tm is not None:
                trademark_hits.append({"pack_id": pack_id, "id": ic_id, "title": ic.get("title", ""), "matched": tm})

            svg_b = members.get(svg_path)
            if svg_b is None:
                missing_svg_files += 1
                pack_sha_bad += 1
                xml_ok = False
            else:
                if sha256_bytes(svg_b) != sha_norm:
                    sha_mismatches += 1
                    pack_sha_bad += 1
                if sha_norm not in unique_svg_audit:
                    unique_svg_audit[sha_norm] = audit_svg_xml(svg_b, xml_parser)
                xml_ok, _ = unique_svg_audit[sha_norm]
                if not xml_ok:
                    pack_xml_bad += 1

                if idx in chosen_indices:
                    sample_candidates_by_pack[pack_id].append({
                        "id": ic_id,
                        "title": ic.get("title", ""),
                        "source": src or "figsmith_editorial",
                        "source_url": ic.get("source_url", "https://figsmith.bioforhumanity.org"),
                        "author": ic.get("author", "FigSmith"),
                        "raw_license": spdx,
                        "category": cat or "proteins-molecules",
                        "preserve_semantic_colors": ic_id.startswith("fs_ed_chm_"),
                        "svg": svg_b.decode("utf-8", errors="replace"),
                        "pack": pack_id,
                        "cohort": "corpus_stratified_500",
                    })

            all_entries.append({
                "pack_id": pack_id,
                "id": ic_id,
                "title": ic.get("title", ""),
                "source": src,
                "category": cat,
                "spdx": spdx,
                "tier": tier,
                "sha256_norm": sha_norm,
                "zero_attribution": spdx in ZERO_ATTRIBUTION_LICENSES,
            })

        # Build fresh bio-only pack-core-hero.fspack (excluding 40,000 fs_ed_chm_* chemistry icons)
        if pack_id == "pack-core-hero":
            bio_hero_path = bio_packs_dir / pf.name
            log("  Building fresh bio-only pack-core-hero.fspack (excluding fs_ed_chm_*)...")
            bio_icons = [ic for ic in icons if not ic["id"].startswith("fs_ed_chm_")]
            bio_id_set = {ic["id"] for ic in bio_icons}
            bio_manifest = dict(manifest)
            bio_manifest["icons"] = bio_icons
            bio_manifest["icon_count"] = len(bio_icons)

            bio_ont = {}
            if "ontology_index.json" in members:
                ont = json.loads(members["ontology_index.json"])
                for field in ("term_to_icons", "ontology_to_icons", "hidden_alias_to_icons"):
                    filtered = {}
                    for k, v in ont.get(field, {}).items():
                        fv = [x for x in v if x in bio_id_set]
                        if fv:
                            filtered[k] = fv
                    bio_ont[field] = filtered

            tar_buf = io.BytesIO()
            with tarfile.open(fileobj=tar_buf, mode="w:") as out_tf:
                def add_bytes(name: str, data: bytes) -> None:
                    ti = tarfile.TarInfo(name=name)
                    ti.size = len(data)
                    ti.mtime = 0
                    out_tf.addfile(ti, io.BytesIO(data))

                add_bytes("manifest.v1.json", json.dumps(bio_manifest).encode("utf-8"))
                if bio_ont:
                    add_bytes("ontology_index.json", json.dumps(bio_ont).encode("utf-8"))
                for ic in bio_icons:
                    sp = ic["svg_path"]
                    add_bytes(sp, members[sp])

            subprocess.run(
                ["zstd", "-q", "-3", "-f", "-o", str(bio_hero_path)],
                input=tar_buf.getvalue(),
                check=True,
            )
            shutil.copy2(bio_hero_path, bio_web_dir / pf.name)
            shutil.copy2(pf, web_2_dir / pf.name)
        else:
            shutil.copy2(pf, bio_packs_dir / pf.name)
            if pack_id == "pack-editorial-v3":
                shutil.copy2(pf, bio_web_dir / pf.name)
                shutil.copy2(pf, web_2_dir / pf.name)

        dt = time.perf_counter() - t0
        log(f"  Audited {pf.name}: {len(icons)} icons (chm={chm_count}), sha_bad={pack_sha_bad}, xml_bad={pack_xml_bad} ({dt:.1f}s)")
        pack_summaries.append({
            "pack_id": pack_id,
            "filename": pf.name,
            "compressed_bytes": len(comp_bytes),
            "uncompressed_tar_bytes": len(raw_tar),
            "sha256": comp_sha,
            "packs_index_sha256_match": idx_ok,
            "web_manifest_sha256_match": (web_sha.get(pf.name) == comp_sha) if pf.name in web_sha else None,
            "icon_count": len(icons),
            "chemistry_fs_ed_chm_count": chm_count,
            "sha256_norm_mismatches": pack_sha_bad,
            "xml_or_firewall_failures": pack_xml_bad,
            "license_counts": dict(sorted(lic_counts.items())),
            "zero_attribution_count": sum(v for k, v in lic_counts.items() if k in ZERO_ATTRIBUTION_LICENSES),
            "source_counts": dict(sorted(src_counts.items())),
            "category_counts": dict(sorted(cat_counts.items())),
            "tier_counts": dict(sorted(tier_counts.items())),
        })

    # Verify apps/web/public/packs copies match corpus/packs byte-for-byte
    web_pack_parity = {}
    for fname in ("pack-core-hero.fspack", "pack-editorial-v3.fspack"):
        c_sha = sha256_bytes((CORPUS_PACKS / fname).read_bytes())
        w_sha = sha256_bytes((WEB_PACKS / fname).read_bytes())
        web_pack_parity[fname] = {"corpus_sha256": c_sha, "web_sha256": w_sha, "exact_match": c_sha == w_sha}

    # Reconcile counts across 8 packs vs unique IDs vs web 2-pack vs v4-search-index
    by_id_8: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in all_entries:
        by_id_8[row["id"]].append(row)

    multi_pack_ids = {k: v for k, v in by_id_8.items() if len(v) > 1}
    multi_pack_combos = Counter("+".join(sorted(r["pack_id"] for r in v)) for v in multi_pack_ids.values())
    # Verify whether multi-pack duplicate IDs have identical sha256_norm across packs
    multi_pack_hash_divergence = sum(1 for v in multi_pack_ids.values() if len({r["sha256_norm"] for r in v}) > 1)

    dedup_8 = [v[0] for v in by_id_8.values()]
    web_entries = [r for r in all_entries if r["pack_id"] in ("pack-core-hero", "pack-editorial-v3")]
    web_ids = {r["id"] for r in web_entries}
    v4_ids = {item[0] for item in v4_index["items"]}
    specialty_only_ids = set(by_id_8.keys()) - web_ids

    # Shared normalized SVG hash analysis (on dedup_8 and web_entries)
    def analyze_hash_collisions(entries: List[Dict[str, Any]]) -> Dict[str, Any]:
        by_h: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in entries:
            by_h[r["sha256_norm"]].append(r)
        groups = {h: rows for h, rows in by_h.items() if len(rows) > 1}
        cat_groups = Counter()
        cat_entries = Counter()
        cat_extra = Counter()
        sub_breakdown = Counter()
        size_dist = Counter()
        detailed_groups = []
        for h, rows in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            cls, detail = classify_collision_group(rows)
            cat_groups[cls] += 1
            cat_entries[cls] += len(rows)
            cat_extra[cls] += len(rows) - 1
            sub_breakdown[f"{cls}::{detail}"] += 1
            size_dist[str(len(rows))] += 1
            detailed_groups.append({
                "sha256_norm": h,
                "count": len(rows),
                "extra_entries": len(rows) - 1,
                "classification": cls,
                "detail": detail,
                "members": [
                    {"pack_id": r["pack_id"], "id": r["id"], "title": r["title"], "category": r["category"], "source": r["source"]}
                    for r in rows
                ],
            })
        return {
            "total_entries": len(entries),
            "unique_sha256_norm": len(by_h),
            "collision_group_count": len(groups),
            "total_entries_in_collision_groups": sum(len(v) for v in groups.values()),
            "shared_hash_extra_entries": len(entries) - len(by_h),
            "group_size_distribution": dict(sorted(size_dist.items())),
            "classification_groups": dict(sorted(cat_groups.items())),
            "classification_total_entries": dict(sorted(cat_entries.items())),
            "classification_extra_entries": dict(sorted(cat_extra.items())),
            "submodule_pattern_counts": dict(sub_breakdown.most_common(30)),
            "all_collision_groups": detailed_groups,
        }

    web_collisions = analyze_hash_collisions(web_entries)
    all8_dedup_collisions = analyze_hash_collisions(dedup_8)

    # License breakdown across all 3 scopes
    def license_summary(entries: List[Dict[str, Any]]) -> Dict[str, Any]:
        lc = Counter(r["spdx"] for r in entries)
        za = sum(v for k, v in lc.items() if k in ZERO_ATTRIBUTION_LICENSES)
        n = len(entries)
        return {
            "total": n,
            "by_spdx": dict(sorted(lc.items())),
            "zero_attribution_count": za,
            "zero_attribution_share": round(za / max(1, n), 6),
            "cc_by_3_count": lc.get("CC-BY-3.0", 0),
        }

    xml_failures = [
        {"sha256_norm": h, "issues": issues}
        for h, (ok, issues) in unique_svg_audit.items()
        if not ok
    ]

    stratified_500 = []
    for pack_id in sorted(sample_candidates_by_pack.keys()):
        stratified_500.extend(sample_candidates_by_pack[pack_id])

    reconciliation = {
        "reconciliation_counts": {
            "all_8_packs_total_entries": len(all_entries),
            "cross_pack_duplicate_id_extra_entries": len(all_entries) - len(by_id_8),
            "multi_pack_unique_ids_count": len(multi_pack_ids),
            "multi_pack_hash_divergence_count": multi_pack_hash_divergence,
            "multi_pack_combinations": dict(multi_pack_combos.most_common()),
            "all_8_packs_unique_ids": len(by_id_8),
            "all_8_packs_unique_sha256_norm": all8_dedup_collisions["unique_sha256_norm"],
            "web_2_packs_total_entries": len(web_entries),
            "web_2_packs_unique_ids": len(web_ids),
            "web_2_packs_unique_sha256_norm": web_collisions["unique_sha256_norm"],
            "web_2_packs_shared_hash_extra_entries": web_collisions["shared_hash_extra_entries"],
            "web_2_packs_collision_groups": web_collisions["collision_group_count"],
            "v4_search_index_total_icons": v4_index["totalIcons"],
            "v4_search_index_items_len": len(v4_index["items"]),
            "v4_search_index_exact_id_match_with_web_2_packs": web_ids == v4_ids,
            "specialty_only_unique_ids_not_in_web_2_packs": len(specialty_only_ids),
            "specialty_only_by_pack": dict(Counter(by_id_8[i][0]["pack_id"] for i in specialty_only_ids)),
            "chemistry_fs_ed_chm_icons_in_core_hero": sum(1 for r in web_entries if r["id"].startswith("fs_ed_chm_")),
            "non_chemistry_icons_in_web_2_packs": sum(1 for r in web_entries if not r["id"].startswith("fs_ed_chm_")),
        },
        "web_pack_sha256_parity": web_pack_parity,
        "packs": pack_summaries,
        "license_audit": {
            "all_8_packs_total_entries": license_summary(all_entries),
            "all_8_packs_unique_ids": license_summary(dedup_8),
            "web_2_packs_unique_ids": license_summary(web_entries),
            "disallowed_spdx_count": len(disallowed_licenses),
            "disallowed_spdx_examples": disallowed_licenses[:20],
        },
        "trademark_firewall_audit": {
            "total_entries_checked": len(all_entries),
            "fields_checked": ["id", "title", "author", "semantics.synonyms"],
            "brand_leak_count": len(trademark_hits),
            "brand_leaks": trademark_hits[:50],
        },
        "xml_and_integrity_audit": {
            "total_entries_verified": len(all_entries),
            "unique_svgs_xml_parsed": len(unique_svg_audit),
            "missing_svg_files": missing_svg_files,
            "sha256_norm_mismatches": sha_mismatches,
            "xml_wellformed_and_firewall_pass_unique": sum(1 for ok, _ in unique_svg_audit.values() if ok),
            "xml_or_firewall_failures_unique": len(xml_failures),
            "xml_failure_examples": xml_failures[:20],
        },
        "shared_normalized_hashes_analysis": {
            "note": (
                f"Web 2-pack catalog has {web_collisions['collision_group_count']} shared-hash groups "
                f"({web_collisions['shared_hash_extra_entries']} extra entries); all-8-pack unique-ID catalog has "
                f"{all8_dedup_collisions['collision_group_count']} groups ({all8_dedup_collisions['shared_hash_extra_entries']} extra entries)."
            ),
            "web_and_all8_collision_groups_identical": (
                web_collisions["collision_group_count"] == all8_dedup_collisions["collision_group_count"]
                and web_collisions["shared_hash_extra_entries"] == all8_dedup_collisions["shared_hash_extra_entries"]
            ),
            "summary": {
                k: v for k, v in web_collisions.items() if k != "all_collision_groups"
            },
            "all_collision_groups": web_collisions["all_collision_groups"],
        },
    }
    return reconciliation, stratified_500, work_tmp


def part2_normalization_iou_separation(stratified_500: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Separate active restyling IoU/recall from identity fallback (kill-switch & pre-classified verbatim)
    both on corpus/ingest_report.json (1,206 original raw->norm) AND live Rust process_icon() on
    500 stratified corpus SVGs + 30 raw unseen external SVGs (PhyloPic + Reactome)."""
    log("=== PART 2: Normalization IoU Separation (Attempted vs Identity Fallback) ===")

    # 2A: Re-analyze corpus/ingest_report.json (1,206 original raw->normalized icons)
    ir = json.loads((REPO_ROOT / "corpus" / "ingest_report.json").read_text())
    ir_icons = ir["icons"]
    ir_active = [x for x in ir_icons if (not x["kill_switch"]) and x["tier"] != "PreserveVerbatimSanitized"]
    ir_ks = [x for x in ir_icons if x["kill_switch"]]
    ir_pre_verb = [x for x in ir_icons if (not x["kill_switch"]) and x["tier"] == "PreserveVerbatimSanitized"]

    ir_by_tier = defaultdict(list)
    for x in ir_active:
        ir_by_tier[x["tier"]].append(x["silhouette_iou"])

    ingest_report_separation = {
        "total_icons": len(ir_icons),
        "reported_overall_median_iou_including_identity_fallbacks": ir["median_silhouette_iou"],
        "actively_restyled": {
            "count": len(ir_active),
            "share": round(len(ir_active) / len(ir_icons), 4),
            "silhouette_iou": summarize_floats([x["silhouette_iou"] for x in ir_active]),
            "with_contour_keyline": summarize_floats([x["silhouette_iou"] for x in ir_active if x["added_contour"]]),
            "without_contour_keyline": summarize_floats([x["silhouette_iou"] for x in ir_active if not x["added_contour"]]),
            "by_tier": {t: summarize_floats(vs) for t, vs in sorted(ir_by_tier.items())},
        },
        "kill_switch_identity_fallback": {
            "count": len(ir_ks),
            "share": round(len(ir_ks) / len(ir_icons), 4),
            "post_fallback_reported_iou": summarize_floats([x["silhouette_iou"] for x in ir_ks]),
            "note": "In normalizer.rs, kill-switch sets normalized_svg = verbatim_svg, forcing post-fallback IoU = 1.000.",
        },
        "pre_classified_verbatim_identity": {
            "count": len(ir_pre_verb),
            "share": round(len(ir_pre_verb) / len(ir_icons), 4),
            "reported_iou": summarize_floats([x["silhouette_iou"] for x in ir_pre_verb]),
        },
    }

    # 2B: Live Rust figsmith_svg::normalizer::process_icon on 500 stratified + 30 unseen raw SVGs
    ds_manifest = json.loads((REPO_ROOT / "paper" / "manifests" / "datasets.json").read_text())
    unseen_items: List[Dict[str, Any]] = []
    for rec in ds_manifest["datasets"]:
        if rec["category"] == "unseen_svg":
            src = "phylopic" if "phylopic" in rec["id"] else "reactome"
            cat = "animals-anatomy" if src == "phylopic" else "proteins-molecules"
            unseen_items.append({
                "id": rec["id"],
                "title": rec["description"],
                "source": src,
                "source_url": rec["url"],
                "author": rec["source"],
                "raw_license": rec["license"],
                "category": cat,
                "preserve_semantic_colors": False,
                "svg_path": str(EXT_ROOT / rec["local_rel_path"]),
                "pack": f"unseen_{src}",
                "cohort": "unseen_public_raw_30",
            })

    all_inputs = stratified_500 + unseen_items
    log(f"  Running live Rust norm_bench on {len(stratified_500)} stratified corpus SVGs + {len(unseen_items)} unseen raw SVGs...")
    jsonl_in = "\n".join(json.dumps(x) for x in all_inputs) + "\n"
    t0 = time.perf_counter()
    proc = subprocess.run(
        [str(NORM_BENCH_BIN)],
        input=jsonl_in.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    elapsed_s = round(time.perf_counter() - t0, 3)
    results = [json.loads(line) for line in proc.stdout.decode("utf-8").splitlines() if line.strip()]
    log(f"  norm_bench finished {len(results)} icons in {elapsed_s}s")

    def summarize_cohort(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        ok_rows = [r for r in rows if r["ok"]]
        err_rows = [r for r in rows if not r["ok"]]
        active = [r for r in ok_rows if (not r["kill_switch_triggered"]) and r["tier"] != "PreserveVerbatimSanitized"]
        ks = [r for r in ok_rows if r["kill_switch_triggered"]]
        pre_verb = [r for r in ok_rows if (not r["kill_switch_triggered"]) and r["tier"] == "PreserveVerbatimSanitized"]

        def metric_block(sub: List[Dict[str, Any]]) -> Dict[str, Any]:
            return {
                "count": len(sub),
                "true_foreground_recall": summarize_floats([r["true_foreground_recall"] for r in sub if r["true_foreground_recall"] is not None]),
                "silhouette_iou": summarize_floats([r["true_silhouette_iou"] for r in sub if r["true_silhouette_iou"] is not None]),
                "foreground_precision": summarize_floats([r["true_foreground_precision"] for r in sub if r["true_foreground_precision"] is not None]),
                "verbatim_equals_normalized_count": sum(1 for r in sub if r["verbatim_equals_normalized"]),
            }

        by_tier = defaultdict(list)
        for r in active:
            by_tier[r["tier"]].append(r)

        return {
            "total_tested": len(rows),
            "passed_firewall_and_parse": len(ok_rows),
            "rejected_or_error_count": len(err_rows),
            "error_breakdown": dict(Counter((r["error"] or "")[:80] for r in err_rows)),
            "overall_pooled_including_identity_fallbacks": metric_block(ok_rows),
            "actively_restyled": {
                **metric_block(active),
                "with_contour_keyline": metric_block([r for r in active if r["added_contour_keyline"]]),
                "without_contour_keyline": metric_block([r for r in active if not r["added_contour_keyline"]]),
                "by_tier": {t: metric_block(sub) for t, sub in sorted(by_tier.items())},
            },
            "kill_switch_identity_fallback": {
                **metric_block(ks),
                "pre_fallback_foreground_recall": summarize_floats([r["pre_fallback_recall"] for r in ks if r["pre_fallback_recall"] is not None]),
                "pre_fallback_silhouette_iou": summarize_floats([r["pre_fallback_iou"] for r in ks if r["pre_fallback_iou"] is not None]),
            },
            "pre_classified_verbatim_identity": metric_block(pre_verb),
        }

    corpus_rows = [r for r in results if r["cohort"] == "corpus_stratified_500"]
    unseen_rows = [r for r in results if r["cohort"] == "unseen_public_raw_30"]
    corpus_summary = summarize_cohort(corpus_rows)
    unseen_summary = summarize_cohort(unseen_rows)
    ks_renorm = corpus_summary["kill_switch_identity_fallback"]["count"]
    renorm_total = corpus_summary["passed_firewall_and_parse"]
    return {
        "methodology_separation_note": (
            "Raw upstream SVG normalization fidelity (`raw_to_norm_fidelity`) is strictly separated from "
            "second-pass re-normalization idempotency (`renormalization_idempotency_norm_of_norm`, running "
            "`norm(norm(x))` on already-normalized `.fspack` SVGs) so idempotency scores are never conflated "
            "with raw->normalized restyling accuracy."
        ),
        "normalizer_fallback_mechanism": {
            "source_file": "crates/figsmith-svg/src/normalizer.rs",
            "pre_classified_verbatim_rule": "preserve_semantic_colors || category contains 'amino-acid'/'chemistry' || title contains 'artery'/'vein' || path_count > 450",
            "kill_switch_trigger_rule": "before_recall < 0.96 || iou < effective_iou_floor (0.55 if stroke_lifted or add_contour else 0.90) || (light_ink < 0.01 && dark_ink < 0.01)",
            "kill_switch_action": "Downgrades tier to PreserveVerbatimSanitized, sets normalized_svg = verbatim_svg.clone(), and re-evaluates silhouette_iou (which trivially becomes 1.000).",
        },
        "raw_to_norm_fidelity": {
            "ingest_report_1206_raw_to_norm": ingest_report_separation,
            "live_unseen_public_raw_30": unseen_summary,
        },
        "renormalization_idempotency_norm_of_norm": {
            "description": "Second-pass idempotency check `process_icon(norm(x))` across 500 stratified already-normalized `.fspack` SVGs.",
            "kill_switch_drift_count": ks_renorm,
            "kill_switch_drift_rate": round(ks_renorm / max(1, renorm_total), 6),
            "live_corpus_stratified_500": corpus_summary,
        },
        "live_norm_bench_binary": str(NORM_BENCH_BIN),
        "live_norm_bench_elapsed_s": elapsed_s,
    }


def extract_287_queries() -> Tuple[List[Tuple[str, List[str]]], List[str]]:
    """Load exact build_track_7_queries() from scripts/validate_public_data.py."""
    src = (REPO_ROOT / "scripts" / "validate_public_data.py").read_text()
    m = re.search(
        r"(def build_track_7_queries\(\).*?return gold, extra_terms)",
        src,
        re.DOTALL,
    )
    assert m, "Could not find build_track_7_queries in scripts/validate_public_data.py"
    ns: Dict[str, Any] = {"Tuple": Tuple, "List": List}
    exec(m.group(1), ns)
    gold, extra = ns["build_track_7_queries"]()
    return gold, extra


def _token_boundary_match(blob: str, kw: str) -> bool:
    """Match keyword on token boundaries so short tokens like 'er' never match 'servier'/'cancer'."""
    kw_l = kw.strip().lower()
    if not kw_l:
        return False
    words = re.sub(r"[_\-/]+", " ", blob.lower())
    if len(kw_l) <= 3 and " " not in kw_l:
        return bool(re.search(rf"\b{re.escape(kw_l)}\b", words))
    return bool(re.search(rf"\b{re.escape(kw_l)}", words))


def run_mcp_search_arm(
    arm_name: str,
    pack_dir: Path,
    gold: List[Tuple[str, List[str]]],
    extra: List[str],
    work_tmp: Path,
) -> Dict[str, Any]:
    """Run all queries through a persistent live `figsmith mcp stdio` session."""
    extra_brand_probes = ["illumina", "sybr", "matrigel", "ficoll", "sephadex", "tween-80"]
    all_queries = [q for q, _ in gold] + extra + [b for b in extra_brand_probes if b not in extra]
    gold_map = {q: kws for q, kws in gold}
    ws = work_tmp / f"search_ws_{arm_name}"
    ws.mkdir(parents=True, exist_ok=True)

    t_start = time.perf_counter()
    proc = subprocess.Popen(
        [str(FIGSMITH_BIN), "--workspace", str(ws), "--pack", str(pack_dir), "mcp", "stdio"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdin and proc.stdout

    def rpc(rid: int, method: str, params: Dict[str, Any]) -> Dict[str, Any]:
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params}) + "\n")
        proc.stdin.flush()
        while True:
            line = proc.stdout.readline()
            if not line:
                err = proc.stderr.read() if proc.stderr else ""
                raise RuntimeError(f"MCP EOF on {arm_name}: {err}")
            obj = json.loads(line)
            if obj.get("id") == rid:
                return obj

    rpc(1, "initialize", {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "audit-catalog-83k", "version": "2.0"},
    })
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}) + "\n")
    proc.stdin.flush()
    startup_s = round(time.perf_counter() - t_start, 3)

    latencies_ms: List[float] = []
    hits_nonzero = 0
    p1_hits = 0
    hit5_hits = 0
    true_p5_sum = 0.0
    mrr_sum = 0.0
    gold_top5_total_slots = 0
    gold_top5_chem_slots = 0
    all_top5_total_slots = 0
    all_top5_chem_slots = 0
    trademark_leaks: List[Dict[str, Any]] = []
    gold_details: List[Dict[str, Any]] = []

    brand_terms = (
        "eppendorf", "biorender", "thermofisher", "corning", "beckman",
        "falcon", "illumina", "sybr", "matrigel", "ficoll", "sephadex", "tween-80",
    )
    brand_probes = {
        "eppendorf", "falcon", "biorender", "thermofisher",
        "illumina", "sybr", "matrigel", "ficoll", "sephadex", "tween-80",
    }

    def is_rel(it: Dict[str, Any], kws: List[str]) -> bool:
        # Hit struct exposes iconId and title (no tags field); evaluate with token-boundary matching
        blob = f"{it.get('iconId','')} {it.get('title','')}"
        return any(_token_boundary_match(blob, k) for k in kws)

    rid = 2
    for q in all_queries:
        t0 = time.perf_counter()
        resp = rpc(rid, "tools/call", {"name": "search_icons", "arguments": {"query": q, "zeroOnly": False, "limit": 5}})
        dt_ms = (time.perf_counter() - t0) * 1000.0
        rid += 1
        latencies_ms.append(dt_ms)

        content = resp.get("result", {}).get("content", [])
        data = json.loads(content[0]["text"]) if content else {}
        items = data.get("data", {}).get("items", [])

        if items:
            hits_nonzero += 1
        for it in items[:5]:
            all_top5_total_slots += 1
            if str(it.get("iconId", "")).startswith("fs_ed_chm_"):
                all_top5_chem_slots += 1

        if q in gold_map:
            kws = gold_map[q]
            rel_flags = [is_rel(it, kws) for it in items[:5]]
            rel_cnt = sum(1 for f in rel_flags if f)
            p1 = bool(rel_flags and rel_flags[0])
            h5 = rel_cnt > 0
            rr = 0.0
            for rank_idx, f in enumerate(rel_flags, 1):
                if f:
                    rr = 1.0 / rank_idx
                    break
            if p1:
                p1_hits += 1
            if h5:
                hit5_hits += 1
            true_p5_sum += rel_cnt / 5.0
            mrr_sum += rr
            chem_in_q = sum(1 for it in items[:5] if str(it.get("iconId", "")).startswith("fs_ed_chm_"))
            gold_top5_total_slots += len(items[:5])
            gold_top5_chem_slots += chem_in_q
            gold_details.append({
                "query": q,
                "p_at_1": p1,
                "relevant_in_top_5": rel_cnt,
                "true_p_at_5": round(rel_cnt / 5.0, 2),
                "hit_at_5": h5,
                "rr": round(rr, 4),
                "chem_in_top_5": chem_in_q,
                "top_ids": [it.get("iconId") for it in items[:5]],
            })

        if q in brand_probes:
            for it in items:
                blob = f"{it.get('iconId','')} {it.get('title','')}"
                for bt in brand_terms:
                    if _token_boundary_match(blob, bt):
                        trademark_leaks.append({"query": q, "iconId": it.get("iconId"), "title": it.get("title"), "brand": bt})

    proc.stdin.close()
    proc.wait(timeout=15)

    lat_sorted = sorted(latencies_ms)
    n_lat = len(lat_sorted)
    n_gold = len(gold)
    res = {
        "arm": arm_name,
        "pack_dir": str(pack_dir),
        "startup_load_s": startup_s,
        "queries_total": len(all_queries),
        "hits_nonzero": hits_nonzero,
        "hit_rate": round(hits_nonzero / max(1, len(all_queries)), 4),
        "gold_queries": n_gold,
        "true_p_at_1": round(p1_hits / max(1, n_gold), 4),
        "true_p_at_5": round(true_p5_sum / max(1, n_gold), 4),
        "hit_at_5": round(hit5_hits / max(1, n_gold), 4),
        "mrr_at_5": round(mrr_sum / max(1, n_gold), 4),
        "gold_top5_chem_slots": gold_top5_chem_slots,
        "gold_top5_total_slots": gold_top5_total_slots,
        "gold_top5_chem_dilution_rate": round(gold_top5_chem_slots / max(1, gold_top5_total_slots), 4),
        "all_queries_top5_chem_slots": all_top5_chem_slots,
        "all_queries_top5_total_slots": all_top5_total_slots,
        "all_queries_top5_chem_dilution_rate": round(all_top5_chem_slots / max(1, all_top5_total_slots), 4),
        "trademark_leak_count": len(trademark_leaks),
        "trademark_leaks": trademark_leaks,
        "latency_ms_p50": round(statistics.median(lat_sorted), 3) if lat_sorted else 0.0,
        "latency_ms_p95": round(lat_sorted[min(n_lat - 1, int(n_lat * 0.95))], 3) if lat_sorted else 0.0,
        "latency_ms_p99": round(lat_sorted[min(n_lat - 1, int(n_lat * 0.99))], 3) if lat_sorted else 0.0,
        "latency_ms_mean": round(statistics.fmean(latencies_ms), 3) if latencies_ms else 0.0,
        "gold_query_details": gold_details,
    }
    log(
        f"  [{arm_name}] hit={res['hit_rate']*100:.1f}% P@1={res['true_p_at_1']*100:.1f}% "
        f"true_P@5={res['true_p_at_5']*100:.1f}% Hit@5={res['hit_at_5']*100:.1f}% MRR={res['mrr_at_5']:.3f} "
        f"chem_dil(gold)={res['gold_top5_chem_dilution_rate']*100:.1f}% "
        f"p50={res['latency_ms_p50']}ms p95={res['latency_ms_p95']}ms p99={res['latency_ms_p99']}ms "
        f"leaks={res['trademark_leak_count']}"
    )
    return res


def part3_search_benchmark(work_tmp: Path, recon_counts: Dict[str, Any]) -> Dict[str, Any]:
    log("=== PART 3: Ontology Search Scaling & Chemistry-Dilution Benchmark (Token-Bounded Scoring) ===")
    gold, extra = extract_287_queries()
    assert len(gold) == 50 and len(gold) + len(extra) == 287, f"Unexpected query count: {len(gold)} + {len(extra)}"

    n_all8 = recon_counts["all_8_packs_total_entries"]
    n_chm = recon_counts["chemistry_fs_ed_chm_icons_in_core_hero"]
    n_bio8 = n_all8 - n_chm
    n_web2 = recon_counts["web_2_packs_total_entries"]
    n_web2_bio = recon_counts["non_chemistry_icons_in_web_2_packs"]

    k_all8 = f"full_8_packs_{n_all8}"
    k_bio8 = f"bio_only_8_packs_{n_bio8}"
    k_web2 = f"web_2_packs_{n_web2}"
    k_web2_bio = f"web_2_packs_bio_only_{n_web2_bio}"

    arms = [
        (k_all8, CORPUS_PACKS),
        (k_bio8, work_tmp / "bio_only_8_packs"),
        (k_web2, work_tmp / "web_2_packs"),
        (k_web2_bio, work_tmp / "bio_only_web_2_packs"),
    ]

    results: Dict[str, Any] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(run_mcp_search_arm, name, pdir, gold, extra, work_tmp): name for name, pdir in arms}
        for fut in concurrent.futures.as_completed(futs):
            name = futs[fut]
            results[name] = fut.result()

    def delta_block(full_k: str, bio_k: str) -> Dict[str, Any]:
        f = results[full_k]
        b = results[bio_k]
        return {
            "full_arm": full_k,
            "bio_only_arm": bio_k,
            "delta_true_p_at_1": round(f["true_p_at_1"] - b["true_p_at_1"], 4),
            "delta_true_p_at_5": round(f["true_p_at_5"] - b["true_p_at_5"], 4),
            "delta_hit_at_5": round(f["hit_at_5"] - b["hit_at_5"], 4),
            "delta_mrr_at_5": round(f["mrr_at_5"] - b["mrr_at_5"], 4),
            "latency_p50_ratio_full_over_bio": round(f["latency_ms_p50"] / max(0.001, b["latency_ms_p50"]), 3),
            "latency_p95_ratio_full_over_bio": round(f["latency_ms_p95"] / max(0.001, b["latency_ms_p95"]), 3),
            "gold_queries_changed_in_top5": sum(
                1 for gf, gb in zip(f["gold_query_details"], b["gold_query_details"])
                if gf["top_ids"] != gb["top_ids"]
            ),
            "gold_queries_degraded_in_p1": [
                gf["query"] for gf, gb in zip(f["gold_query_details"], b["gold_query_details"])
                if (not gf["p_at_1"]) and gb["p_at_1"]
            ],
            "gold_queries_improved_in_p1": [
                gf["query"] for gf, gb in zip(f["gold_query_details"], b["gold_query_details"])
                if gf["p_at_1"] and (not gb["p_at_1"])
            ],
        }

    total_q = results[k_all8]["queries_total"]
    return {
        "query_set": {
            "source": "scripts/validate_public_data.py::build_track_7_queries + 6 reagent/sequencer trademark probes",
            "total_queries": total_q,
            "gold_labeled_queries": len(gold),
            "extra_cl_go_mesh_wetlab_queries": len(extra) - 4,
            "hidden_trademark_probes": 10,
            "scoring_rule": "token_boundary_anchored (short <=3-char tokens require whole-word match; eliminates 'er' matching 'servier')",
        },
        "metric_definitions": {
            "true_p_at_1": "Fraction of 50 gold queries where rank-1 returned icon matches ground-truth biomedical keywords on token boundaries.",
            "true_p_at_5": "Mean over 50 gold queries of (count of relevant icons in top 5) / 5.0.",
            "hit_at_5": "Fraction of 50 gold queries with at least 1 relevant icon in top 5.",
            "mrr_at_5": "Mean Reciprocal Rank over top-5 results across 50 gold queries.",
        },
        "arms": results,
        "chemistry_dilution_comparison": {
            "all_8_packs_full_vs_bio_only": delta_block(k_all8, k_bio8),
            "web_2_packs_full_vs_bio_only": delta_block(k_web2, k_web2_bio),
        },
    }


def git_provenance(repo_root: Path) -> Dict[str, Any]:
    try:
        sha_full = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(repo_root), text=True).strip()
        sha_short = subprocess.check_output(["git", "rev-parse", "--short=7", "HEAD"], cwd=str(repo_root), text=True).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=str(repo_root), text=True).strip())
        return {"commit_sha": sha_short, "commit_sha_full": sha_full, "git_dirty": dirty}
    except Exception:
        return {"commit_sha": None, "commit_sha_full": None, "git_dirty": None}


def main() -> None:
    global REPO_ROOT, CORPUS_PACKS, WEB_PACKS, EXT_ROOT, FIGSMITH_BIN, NORM_BENCH_BIN, OUT_JSON, SCRATCH_WORK_DIR
    parser = argparse.ArgumentParser(description="8-pack catalog reconciliation, normalization fidelity/idempotency, and search scaling audit.")
    parser.add_argument("--repo-root", default=str(DEFAULT_REPO_ROOT))
    parser.add_argument("--paper-data-dir", default=None, help="External paper data root (default: $PAPER_DATA_DIR or repo/paper/_external_data)")
    parser.add_argument("--binary", default=None, help="FigSmith CLI binary (default: $FIGSMITH_BIN or target/release/figsmith)")
    parser.add_argument("--norm-bench", default=None, help="Path to norm_bench binary (default: $FIGSMITH_NORM_BENCH or <paper-data-dir>/external/norm_target/release/norm_bench)")
    parser.add_argument("--scratch-dir", default=None, help="Scratch directory for temporary bio-only pack copies (cleaned on exit if created automatically)")
    parser.add_argument("--out", default=None, help="Output JSON path (default: <repo-root>/paper/data/catalog_83k_audit.json)")
    args = parser.parse_args()

    REPO_ROOT = Path(args.repo_root).expanduser().resolve()
    CORPUS_PACKS = REPO_ROOT / "corpus" / "packs"
    WEB_PACKS = REPO_ROOT / "apps" / "web" / "public" / "packs"
    paper_data = resolve_paper_data_dir(REPO_ROOT, args.paper_data_dir)
    EXT_ROOT = paper_data / "external"
    FIGSMITH_BIN = resolve_figsmith_bin(REPO_ROOT, args.binary)
    if args.norm_bench:
        NORM_BENCH_BIN = Path(args.norm_bench).expanduser().resolve()
    elif os.environ.get("FIGSMITH_NORM_BENCH"):
        NORM_BENCH_BIN = Path(os.environ["FIGSMITH_NORM_BENCH"]).expanduser().resolve()
    else:
        NORM_BENCH_BIN = EXT_ROOT / "norm_target" / "release" / "norm_bench"
    OUT_JSON = Path(args.out).expanduser().resolve() if args.out else (REPO_ROOT / "paper" / "data" / "catalog_83k_audit.json")

    auto_scratch = args.scratch_dir is None
    SCRATCH_WORK_DIR = Path(args.scratch_dir).expanduser().resolve() if args.scratch_dir else Path(tempfile.mkdtemp(prefix="figsmith_cat83k_"))
    SCRATCH_WORK_DIR.mkdir(parents=True, exist_ok=True)

    t_all = time.perf_counter()
    try:
        reconciliation, stratified_500, work_tmp = part1_catalog_reconciliation()
        norm_sep = part2_normalization_iou_separation(stratified_500)
        search_bench = part3_search_benchmark(work_tmp, reconciliation["reconciliation_counts"])

        bin_sha = sha256_bytes(FIGSMITH_BIN.read_bytes()) if FIGSMITH_BIN.exists() else None
        report = {
            "schema_version": "figsmith.paper_catalog_83k_audit.v2",
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "total_runtime_s": round(time.perf_counter() - t_all, 2),
            "git_provenance": git_provenance(REPO_ROOT),
            "figsmith_binary": str(FIGSMITH_BIN),
            "figsmith_binary_sha256": bin_sha,
            "catalog_reconciliation": reconciliation,
            "normalization_iou_separation": norm_sep,
            "ontology_search_benchmark": search_bench,
        }
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(report, indent=2) + "\n")
        log(f"DONE! Wrote {OUT_JSON} ({OUT_JSON.stat().st_size:,} bytes) in {report['total_runtime_s']}s")
    finally:
        if auto_scratch and SCRATCH_WORK_DIR.exists():
            shutil.rmtree(SCRATCH_WORK_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
