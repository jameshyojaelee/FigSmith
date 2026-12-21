#!/usr/bin/env python3
"""Merge all 10 editorial swarm shards (`corpus/editorial_scientific/shards/shard_01..10.json`)
into `corpus/editorial_scientific/EDITORIAL_SCIENTIFIC_BIBLE.json` after preserving the
original 16 batches (`batch_01..16`, 128 icons).

Performs global cross-shard checks:
  - Exact 116 batches (16 original + 100 new) = 5,128 editorial icons
  - Zero duplicate icon IDs across all 5,128 icons
  - Zero duplicate SVG SHA-256 hashes across all 5,000 new icons
  - Every SVG file exists on disk in `batch_{idx+1:02d}/<id>.svg`
  - Zero trademark violations and 100% valid visual categories
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
from lint_editorial_svg import lint_svg_file

EDITORIAL_DIR = REPO_ROOT / "corpus" / "editorial_scientific"
BIBLE_PATH = EDITORIAL_DIR / "EDITORIAL_SCIENTIFIC_BIBLE.json"
SHARDS_DIR = EDITORIAL_DIR / "shards"


def main() -> int:
    bible = json.loads(BIBLE_PATH.read_text(encoding="utf-8"))
    base_batches: List[Dict[str, Any]] = [
        b for b in bible["batches"] if int(b.get("batch_number", 0)) <= 16
    ]
    assert len(base_batches) == 16, f"Expected 16 original batches, found {len(base_batches)}"

    new_batches: List[Dict[str, Any]] = []
    for shard_idx in range(1, 11):
        sp = SHARDS_DIR / f"shard_{shard_idx:02d}.json"
        if not sp.exists():
            raise FileNotFoundError(f"Missing shard file: {sp}")
        shard = json.loads(sp.read_text(encoding="utf-8"))
        batches = shard["batches"]
        assert len(batches) == 10, f"Shard {shard_idx:02d} has {len(batches)} batches != 10"
        new_batches.extend(batches)

    all_batches = base_batches + new_batches
    assert len(all_batches) == 116, f"Expected 116 total batches, got {len(all_batches)}"

    seen_ids: set[str] = set()
    seen_hashes: Dict[str, str] = {}
    cat_counts: Counter[str] = Counter()
    palette_counts: Counter[str] = Counter()
    lint_fail = 0
    tm_fail = 0
    dup_svg = 0
    total_icons = 0

    for idx, batch in enumerate(all_batches):
        bnum = idx + 1
        batch["batch_number"] = bnum
        bdir = EDITORIAL_DIR / f"batch_{bnum:02d}"
        for ic in batch["icons"]:
            iid = ic["id"]
            assert iid not in seen_ids, f"Global duplicate icon ID: {iid}"
            seen_ids.add(iid)

            cat = ic["category"]
            assert cat in VALID_VISUAL_CATEGORIES, f"{iid}: invalid category {cat}"
            cat_counts[cat] += 1
            palette_counts[ic.get("palette", "unknown")] += 1

            svg_path = bdir / f"{iid}.svg"
            assert svg_path.exists(), f"Missing SVG file: {svg_path}"

            if bnum > 16:
                tm = check_trademark(iid, ic["title"], "FigSmith Editorial")
                if tm:
                    tm_fail += 1
                    print(f"TRADEMARK FAIL {iid}: {tm}", file=sys.stderr)
                errs = lint_svg_file(svg_path)
                if errs:
                    lint_fail += 1
                    if lint_fail <= 10:
                        print(f"LINT FAIL {svg_path}: {errs}", file=sys.stderr)
                h = hashlib.sha256(svg_path.read_bytes()).hexdigest()
                if h in seen_hashes:
                    dup_svg += 1
                    if dup_svg <= 10:
                        print(f"DUP SVG {iid} == {seen_hashes[h]}", file=sys.stderr)
                else:
                    seen_hashes[h] = iid
            total_icons += 1

    assert tm_fail == 0, f"{tm_fail} trademark failures"
    assert lint_fail == 0, f"{lint_fail} lint failures"
    assert dup_svg == 0, f"{dup_svg} duplicate SVGs across shards"

    bible["batches"] = all_batches
    BIBLE_PATH.write_text(json.dumps(bible, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Merged {len(all_batches)} batches ({total_icons} total editorial icons; {total_icons - 128} new)")
    print(f"Categories: {dict(sorted(cat_counts.items()))}")
    print(f"Palettes:   {dict(sorted(palette_counts.items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
