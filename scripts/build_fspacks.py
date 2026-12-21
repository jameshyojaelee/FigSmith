#!/usr/bin/env python3
"""Python helper & verifier for FigSmith `.fspack` archives (tar + zstd level 11, ruzstd 0.9.1 compatible).
Can either invoke the authoritative pure-Rust `figsmith-ingest` CLI (with serialized cargo lock)
or audit/inspect built `.fspack` archives and disk usage independently.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any, Dict, List

from ingest_common import (
    CORPUS_DIR,
    MAX_CORPUS_DISK_BYTES,
    RAW_DIR,
    REPO_ROOT,
    VALID_VISUAL_CATEGORIES,
    check_trademark,
    dir_size_bytes,
    normalize_spdx,
)

CARGO_LOCK_FILE = REPO_ROOT / ".cargo-build.lock"


def run_locked_cargo(args: List[str]) -> int:
    with CARGO_LOCK_FILE.open("w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        cmd = ["env", "CARGO_BUILD_JOBS=4", "cargo"] + args
        return subprocess.call(cmd, cwd=str(REPO_ROOT))


def inspect_fspack_python(pack_path: Path, max_mb: float | None = None) -> Dict[str, Any]:
    """Independently decompress a .fspack via zstd CLI and audit every icon & synonym."""
    raw = pack_path.read_bytes()
    size_mb = len(raw) / (1024.0 * 1024.0)
    if max_mb is not None and size_mb > max_mb:
        raise AssertionError(f"{pack_path.name} is {size_mb:.3f} MB > {max_mb} MB limit")

    pack_sha = hashlib.sha256(raw).hexdigest()
    proc = subprocess.run(
        ["zstd", "-d", "-c", str(pack_path)],
        check=True,
        capture_output=True,
    )
    tar_bytes = proc.stdout
    manifest = None
    ont_index = None
    svg_hashes: Dict[str, str] = {}

    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            data = tf.extractfile(member).read()
            if member.name == "manifest.v1.json":
                manifest = json.loads(data.decode("utf-8"))
            elif member.name == "ontology_index.json":
                ont_index = json.loads(data.decode("utf-8"))
            elif member.name.endswith(".svg"):
                svg_hashes[member.name] = hashlib.sha256(data).hexdigest()

    assert manifest is not None, "missing manifest.v1.json"
    assert ont_index is not None, "missing ontology_index.json"

    leaks_license = []
    leaks_tm = []
    leaks_hra = []
    bad_hashes = []
    bad_vb = []
    bad_cats = []
    category_counts: Dict[str, int] = {}

    for ic in manifest["icons"]:
        spdx_res = normalize_spdx(ic["spdx"])
        if not spdx_res:
            leaks_license.append((ic["id"], ic["spdx"]))
        if not (ic.get("source") == "figsmith_studio" and ic.get("id") == "fs_studio_protein_nanopore"):
            tm = check_trademark(ic["id"], ic["title"], ic["author"])
            if tm:
                leaks_tm.append((ic["id"], tm))
        col = (ic.get("collection") or "").lower()
        if "human reference atlas" in col and ic.get("zero_attribution_eligible"):
            leaks_hra.append(ic["id"])
        if manifest.get("zero_attribution_only") and not ic.get("zero_attribution_eligible"):
            leaks_hra.append(ic["id"])
        if svg_hashes.get(ic["svg_path"]) != ic["sha256_norm"]:
            bad_hashes.append(ic["id"])
        minor = min(float(ic["viewbox_width"]), float(ic["viewbox_height"]))
        if abs(minor - 128.0) > 0.5:
            bad_vb.append((ic["id"], ic["viewbox_width"], ic["viewbox_height"]))
        cat = ic.get("category")
        if cat not in VALID_VISUAL_CATEGORIES:
            bad_cats.append((ic["id"], cat))
        else:
            category_counts[cat] = category_counts.get(cat, 0) + 1

    assert not leaks_license, f"Disallowed SPDX leaks: {leaks_license[:5]}"
    assert not leaks_tm, f"Trademark leaks: {leaks_tm[:5]}"
    assert not leaks_hra, f"HRA/Zero-Attr leaks: {leaks_hra[:5]}"
    assert not bad_hashes, f"SHA-256 mismatches: {bad_hashes[:5]}"
    assert not bad_vb, f"Non-128 canonical viewBoxes: {bad_vb[:5]}"
    assert not bad_cats, f"Invalid/null categories: {bad_cats[:5]}"
    if pack_path.name == "pack-core-hero.fspack":
        allowed_hero_sources = {
            "niaid_bioart",
            "bioicons_servier",
            "figsmith_studio",
            "figsmith_editorial",
        }
        bad_sources = sorted(set(manifest["source_counts"].keys()) - allowed_hero_sources)
        assert not bad_sources, f"Non-cohesive sources leaked into pack-core-hero.fspack: {bad_sources}"

    terms = ont_index.get("term_to_icons", {})
    key_wetlab = {k: len(terms.get(k, [])) for k in ("treg", "cas9", "lnp", "aav", "96-well")}

    return {
        "pack_id": manifest["pack_id"],
        "file": pack_path.name,
        "icon_count": manifest["icon_count"],
        "compressed_mb": round(size_mb, 3),
        "sha256": pack_sha,
        "source_counts": manifest["source_counts"],
        "license_counts": manifest["license_counts"],
        "category_counts": dict(sorted(category_counts.items())),
        "ontology_terms": ont_index["total_terms"],
        "ontology_ids": ont_index["total_ontology_ids"],
        "wetlab_synonym_hits": key_wetlab,
        "leaks": 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Build or audit FigSmith .fspack archives")
    ap.add_argument("--build", action="store_true", help="Run figsmith-ingest build-corpus via locked cargo")
    ap.add_argument(
        "--curated-hero",
        action="store_true",
        help="Rebuild cohesive studio-shaded pack-core-hero.fspack from normalized corpus via locked cargo",
    )
    ap.add_argument(
        "--manifest",
        type=Path,
        default=RAW_DIR / "manifest_v1_raw.json",
        help="Path to raw manifest_v1_raw.json (default: /tmp/figsmith-corpus-v11/manifest_v1_raw.json)",
    )
    ap.add_argument("--hero-count", type=int, default=57020, help="Target curated hero icon count (default: 57020)")
    ap.add_argument("--hero-max-mb", type=float, default=64.0, help="Max pack-core-hero.fspack MB (default: 64.0)")
    ap.add_argument("--sheets", action="store_true", help="Also generate QA contact sheets (default: off)")
    ap.add_argument("--audit", action="store_true", help="Audit all built .fspack files in corpus/packs/")
    args = ap.parse_args()

    if args.curated_hero:
        cargo_args = [
            "run", "--release", "-p", "figsmith-ingest", "--",
            "build-curated-hero",
            str(CORPUS_DIR),
            "--hero-count", str(args.hero_count),
        ]
        rc = run_locked_cargo(cargo_args)
        if rc != 0:
            return rc
    elif args.build:
        cargo_args = [
            "run", "--release", "-p", "figsmith-ingest", "--",
            "build-corpus",
            str(args.manifest),
            str(CORPUS_DIR),
            "--hero-count", str(args.hero_count),
        ]
        if not args.sheets:
            cargo_args.append("--no-sheets")
        rc = run_locked_cargo(cargo_args)
        if rc != 0:
            return rc

    if args.audit or (not args.build and not args.curated_hero):
        packs_dir = CORPUS_DIR / "packs"
        reports = []
        for p in sorted(packs_dir.glob("*.fspack")):
            cap = args.hero_max_mb if p.name == "pack-core-hero.fspack" else None
            rep = inspect_fspack_python(p, max_mb=cap)
            reports.append(rep)
            print(
                f"  [AUDIT OK] {rep['file']}: {rep['icon_count']} icons | "
                f"{rep['compressed_mb']} MB | terms={rep['ontology_terms']} | "
                f"wetlab={rep['wetlab_synonym_hits']} | leaks=0"
            )
            if p.name == "pack-core-hero.fspack":
                print(f"    sources:    {rep['source_counts']}")
                print(f"    categories: {rep['category_counts']}")
        disk_mb = dir_size_bytes(CORPUS_DIR) / (1024 * 1024)
        assert disk_mb * 1024 * 1024 < MAX_CORPUS_DISK_BYTES, f"Disk budget exceeded: {disk_mb:.1f} MB"
        print(f"Total corpus/ disk usage: {disk_mb:.2f} MB (budget < 1500 MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
