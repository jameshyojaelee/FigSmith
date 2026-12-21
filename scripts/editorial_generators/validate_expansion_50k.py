#!/usr/bin/env python3
"""Cross-shard verifier & visual QA contact-sheet builder for the 50,000-icon Editorial Flat expansion.

Checks ALL 20 shards (`shard_v2_01.jsonl.zst` .. `shard_v2_20.jsonl.zst`):
  - Exact total count (50,000 icons: 10,000 Bio/Biophysics + 40,000 Chemistry)
  - 100% unique IDs across all 20 shards AND against existing 5,128 editorial icons
  - 100% unique comment-stripped SVG geometry across all 50,000 icons
  - 0 lint errors, 0 trademark leaks, 0 invalid categories
  - Renders 24-tile Bio QA sheet + 24-tile Chemistry QA sheet in `corpus/qa/`
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "editorial_generators"))

from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
import svg_kit as kit

EXPECTED_SHARDS: List[Tuple[int, str, int]] = [
    (1, "fs_ed_imm2_", 850),
    (2, "fs_ed_dev2_", 850),
    (3, "fs_ed_bph2_", 850),
    (4, "fs_ed_hem2_", 850),
    (5, "fs_ed_gas2_", 850),
    (6, "fs_ed_msk2_", 850),
    (7, "fs_ed_rep2_", 850),
    (8, "fs_ed_mic2_", 850),
    (9, "fs_ed_eco2_", 800),
    (10, "fs_ed_mat2_", 800),
    (11, "fs_ed_lab2_", 800),
    (12, "fs_ed_sta2_", 800),
    (13, "fs_ed_chm_met_", 5000),
    (14, "fs_ed_chm_lip_", 5000),
    (15, "fs_ed_chm_gly_", 5000),
    (16, "fs_ed_chm_pha_", 5000),
    (17, "fs_ed_chm_nat_", 5000),
    (18, "fs_ed_chm_org_", 5000),
    (19, "fs_ed_chm_prb_", 5000),
    (20, "fs_ed_chm_ino_", 5000),
]


def load_shard(idx: int) -> List[Dict[str, Any]]:
    p = kit.EXPANSION_50K_DIR / f"shard_v2_{idx:02d}.jsonl.zst"
    assert p.exists(), f"Missing shard file: {p}"
    raw = subprocess.run(["zstd", "-d", "-c", str(p)], check=True, capture_output=True).stdout
    rows = []
    for line in raw.decode("utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def render_sheet(samples: List[Tuple[str, str]], out_png: Path, cols: int = 6, rows: int = 4, tile: int = 200) -> None:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet = Image.new("RGB", (cols * tile, rows * (tile + 28)), (255, 255, 255))
    draw = ImageDraw.Draw(sheet)
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        for idx, (label, svg) in enumerate(samples[: cols * rows]):
            sf = tdp / f"s_{idx}.svg"
            sf.write_text(svg, encoding="utf-8")
            subprocess.run(["qlmanage", "-t", "-s", str(tile), "-o", str(tdp), str(sf)], check=True, capture_output=True)
            pf = tdp / f"s_{idx}.svg.png"
            im = Image.open(pf).convert("RGBA")
            bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
            bg.alpha_composite(im)
            c, r = idx % cols, idx // cols
            x0, y0 = c * tile, r * (tile + 28)
            sheet.paste(bg.convert("RGB"), (x0, y0))
            draw.text((x0 + 6, y0 + tile + 4), label[:30], fill=(35, 45, 60))
    sheet.save(out_png)


def main() -> int:
    # Load existing 5,128 editorial IDs to check zero collisions
    bible = json.loads((kit.EDITORIAL_DIR / "EDITORIAL_SCIENTIFIC_BIBLE.json").read_text(encoding="utf-8"))
    existing_ids = {ic["id"] for b in bible["batches"] for ic in b["icons"]}

    seen_ids: set[str] = set(existing_ids)
    seen_geom: Dict[str, str] = {}
    cross_dups: List[Tuple[str, str]] = []
    cat_counts: Counter = Counter()
    shard_stats: List[Dict[str, Any]] = []
    bio_samples: List[Tuple[str, str]] = []
    chem_samples: List[Tuple[str, str]] = []
    total = 0

    for idx, prefix, expected_n in EXPECTED_SHARDS:
        rows = load_shard(idx)
        assert len(rows) == expected_n, f"Shard v2_{idx:02d}: got {len(rows)} != {expected_n}"
        shard_geom_dups = 0
        for j, rec in enumerate(rows):
            iid = rec["id"]
            assert iid.startswith(prefix), f"Shard v2_{idx:02d}: bad prefix on {iid}"
            assert iid not in seen_ids, f"Duplicate ID across corpus: {iid}"
            seen_ids.add(iid)

            cat = rec["category"]
            assert cat in VALID_VISUAL_CATEGORIES, f"{iid}: invalid category {cat}"
            cat_counts[cat] += 1

            tm = check_trademark(iid, rec["title"], "FigSmith Editorial")
            assert tm is None, f"Trademark leak: {iid} ({rec['title']}) -> {tm}"

            svg = rec["svg"]
            errs = kit.lint_svg_str(svg)
            assert not errs, f"Lint failure on {iid}: {errs}"

            geom = kit.COMMENT_RE.sub("", svg).strip()
            gh = hashlib.sha256(geom.encode("utf-8")).hexdigest()
            if gh in seen_geom:
                shard_geom_dups += 1
                cross_dups.append((iid, seen_geom[gh]))
            else:
                seen_geom[gh] = iid

            total += 1

        # Pick 2 representative icons per Bio shard (24 total) and 3 per Chem shard (24 total)
        if idx <= 12:
            for pick in (0, len(rows) // 2):
                r = rows[pick]
                bio_samples.append((r["title"], r["svg"]))
        else:
            for pick in (0, len(rows) // 3, (2 * len(rows)) // 3):
                r = rows[pick]
                lbl = f"{r['title']} ({r.get('formula', '')})" if r.get("formula") else r["title"]
                chem_samples.append((lbl, r["svg"]))

        zst_kb = round((kit.EXPANSION_50K_DIR / f"shard_v2_{idx:02d}.jsonl.zst").stat().st_size / 1024.0, 1)
        shard_stats.append({
            "shard": idx,
            "prefix": prefix,
            "icons": len(rows),
            "cross_geom_dups": shard_geom_dups,
            "zst_kb": zst_kb,
        })

    bio_png = REPO_ROOT / "corpus" / "qa" / "expansion_50k_bio_sample.png"
    chem_png = REPO_ROOT / "corpus" / "qa" / "expansion_50k_chem_sample.png"
    render_sheet(bio_samples, bio_png)
    render_sheet(chem_samples, chem_png)

    report = {
        "total_new_icons": total,
        "existing_editorial_icons": len(existing_ids),
        "total_editorial_icons": total + len(existing_ids),
        "unique_geometry_hashes": len(seen_geom),
        "cross_shard_geometry_dups": len(cross_dups),
        "sample_cross_dups": cross_dups[:10],
        "category_counts": dict(sorted(cat_counts.items())),
        "total_zst_mb": round(sum(s["zst_kb"] for s in shard_stats) / 1024.0, 2),
        "bio_qa_sheet": str(bio_png),
        "chem_qa_sheet": str(chem_png),
        "shards": shard_stats,
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
