#!/usr/bin/env python3
"""Shared SVG builder & strict anti-slop validator for FigSmith Editorial Flat-Scientific (`fs_ed_*`) icons.

All 10 swarm shard generators import this module so every generated icon obeys:
  - viewBox="0 0 128 128", painted bounds cleanly within [14, 14, 114, 114]
  - Exact 6 Nature/Science Editorial Flat palettes (zero gradients, zero filters, zero black strokes)
  - 8..52 primitives per icon, stroke-width 0.9..1.65, data-stroke-role="contour"|"detail"
  - Zero trademark violations and zero duplicate SVG hashes
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark
from lint_editorial_svg import lint_svg_file

EDITORIAL_DIR = REPO_ROOT / "corpus" / "editorial_scientific"
SHARDS_DIR = EDITORIAL_DIR / "shards"

PALETTES: Dict[str, Dict[str, str]] = {
    "slate_blue": {
        "base": "#5B84B1",
        "tint": "#DCE7F3",
        "shade": "#3F648C",
        "stroke": "#2B4663",
    },
    "sage_teal": {
        "base": "#4E9A8F",
        "tint": "#D6ECE8",
        "shade": "#36766D",
        "stroke": "#24534C",
    },
    "terracotta": {
        "base": "#C86D58",
        "tint": "#F3DDD7",
        "shade": "#A14D3A",
        "stroke": "#783526",
    },
    "muted_ochre": {
        "base": "#C99A49",
        "tint": "#F4EAD2",
        "shade": "#9E742B",
        "stroke": "#73531D",
    },
    "dusty_plum": {
        "base": "#846B9E",
        "tint": "#E6DFEE",
        "shade": "#634C7C",
        "stroke": "#47355B",
    },
    "lab_graphite": {
        "base": "#94A3B8",
        "tint": "#E2E8F0",
        "shade": "#64748B",
        "stroke": "#334155",
    },
}

TISSUE_HEXES = ("#EFE8DF", "#D6C8B8")
WHITE_LUMEN = "#FFFFFF"


def palette_colors(palette: str) -> List[str]:
    p = PALETTES[palette]
    return [p["base"], p["tint"], p["shade"], p["stroke"]]


def fmt(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _attrs(extra: Dict[str, Any] | None = None) -> str:
    if not extra:
        return ""
    parts = []
    for k, v in extra.items():
        if v is None:
            continue
        parts.append(f'{k}="{v}"')
    return (" " + " ".join(parts)) if parts else ""


def path(
    d: str,
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
    dash: str | None = None,
    data_role: str | None = None,
) -> str:
    a: Dict[str, Any] = {"d": d, "fill": fill}
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
        if dash:
            a["stroke-dasharray"] = dash
    else:
        a["stroke"] = "none"
    if data_role:
        a["data-role"] = data_role
    return f"  <path{_attrs(a)} />"


def circle(
    cx: float,
    cy: float,
    r: float,
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "detail",
    data_role: str | None = None,
) -> str:
    a: Dict[str, Any] = {"cx": fmt(cx), "cy": fmt(cy), "r": fmt(r), "fill": fill}
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
    else:
        a["stroke"] = "none"
    if data_role:
        a["data-role"] = data_role
    return f"  <circle{_attrs(a)} />"


def ellipse(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
    transform: str | None = None,
    data_role: str | None = None,
) -> str:
    a: Dict[str, Any] = {
        "cx": fmt(cx),
        "cy": fmt(cy),
        "rx": fmt(rx),
        "ry": fmt(ry),
        "fill": fill,
    }
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
    else:
        a["stroke"] = "none"
    if transform:
        a["transform"] = transform
    if data_role:
        a["data-role"] = data_role
    return f"  <ellipse{_attrs(a)} />"


def rect(
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    rx: float = 0.0,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
    transform: str | None = None,
    data_role: str | None = None,
) -> str:
    a: Dict[str, Any] = {"x": fmt(x), "y": fmt(y), "width": fmt(w), "height": fmt(h)}
    if rx > 0:
        a["rx"] = fmt(rx)
    a["fill"] = fill
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
    else:
        a["stroke"] = "none"
    if transform:
        a["transform"] = transform
    if data_role:
        a["data-role"] = data_role
    return f"  <rect{_attrs(a)} />"


def line(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    stroke: str,
    sw: float = 1.1,
    role: str = "detail",
    dash: str | None = None,
) -> str:
    a: Dict[str, Any] = {
        "x1": fmt(x1),
        "y1": fmt(y1),
        "x2": fmt(x2),
        "y2": fmt(y2),
        "stroke": stroke,
        "stroke-width": fmt(sw),
        "stroke-linecap": "round",
        "data-stroke-role": role,
    }
    if dash:
        a["stroke-dasharray"] = dash
    return f"  <line{_attrs(a)} />"


def polygon(
    pts: Sequence[Tuple[float, float]],
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float | None = None,
    role: str = "contour",
    data_role: str | None = None,
) -> str:
    pstr = " ".join(f"{fmt(x)},{fmt(y)}" for x, y in pts)
    a: Dict[str, Any] = {"points": pstr, "fill": fill}
    if stroke != "none":
        a["stroke"] = stroke
        a["stroke-width"] = fmt(sw if sw is not None else (1.4 if role == "contour" else 1.0))
        a["stroke-linecap"] = "round"
        a["stroke-linejoin"] = "round"
        a["data-stroke-role"] = role
    else:
        a["stroke"] = "none"
    if data_role:
        a["data-role"] = data_role
    return f"  <polygon{_attrs(a)} />"


def polyline(
    pts: Sequence[Tuple[float, float]],
    *,
    fill: str = "none",
    stroke: str,
    sw: float = 1.2,
    role: str = "detail",
    dash: str | None = None,
) -> str:
    pstr = " ".join(f"{fmt(x)},{fmt(y)}" for x, y in pts)
    a: Dict[str, Any] = {
        "points": pstr,
        "fill": fill,
        "stroke": stroke,
        "stroke-width": fmt(sw),
        "stroke-linecap": "round",
        "stroke-linejoin": "round",
        "data-stroke-role": role,
    }
    if dash:
        a["stroke-dasharray"] = dash
    return f"  <polyline{_attrs(a)} />"


def regular_polygon_pts(
    cx: float, cy: float, r: float, n: int, rot_deg: float = -90.0
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(n):
        ang = math.radians(rot_deg + 360.0 * i / n)
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return pts


def svg_doc(comment: str, elements: Sequence[str]) -> str:
    safe_comment = comment.replace("--", "-")
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">',
        f"  <!-- {safe_comment} -->",
        *elements,
        "</svg>",
        "",
    ]
    return "\n".join(lines)


def write_shard(
    shard_index: int,
    batches_data: List[Dict[str, Any]],
    svg_map: Dict[str, str],
    expected_prefix: str,
    expected_start_batch: int,
    expected_batch_count: int = 10,
    expected_per_batch: int = 50,
) -> Dict[str, Any]:
    """Write all batch SVGs and shard JSON, then strictly validate every icon."""
    SHARDS_DIR.mkdir(parents=True, exist_ok=True)
    assert len(batches_data) == expected_batch_count, (
        f"Expected {expected_batch_count} batches, got {len(batches_data)}"
    )

    seen_ids: set[str] = set()
    seen_hashes: Dict[str, str] = {}
    lint_errors: List[str] = []
    tm_errors: List[str] = []
    cat_errors: List[str] = []
    total_icons = 0

    for offset, batch in enumerate(batches_data):
        bnum = expected_start_batch + offset
        batch["batch_number"] = bnum
        icons = batch["icons"]
        assert len(icons) == expected_per_batch, (
            f"Batch {bnum} ({batch.get('batch_id')}) has {len(icons)} icons != {expected_per_batch}"
        )
        bdir = EDITORIAL_DIR / f"batch_{bnum:02d}"
        bdir.mkdir(parents=True, exist_ok=True)
        # Clean any stale SVGs in this owned batch dir
        for old in bdir.glob("*.svg"):
            old.unlink()

        for ic in icons:
            iid = ic["id"]
            assert iid.startswith(expected_prefix), f"ID '{iid}' must start with '{expected_prefix}'"
            assert iid not in seen_ids, f"Duplicate icon ID '{iid}'"
            seen_ids.add(iid)

            cat = ic["category"]
            if cat not in VALID_VISUAL_CATEGORIES:
                cat_errors.append(f"{iid}: invalid category '{cat}'")

            tm = check_trademark(iid, ic["title"], "FigSmith Editorial")
            if tm:
                tm_errors.append(f"{iid} ({ic['title']}): trademark '{tm}'")

            svg_text = svg_map.get(iid)
            assert svg_text is not None, f"Missing SVG text for '{iid}'"
            h = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
            if h in seen_hashes:
                lint_errors.append(f"Duplicate SVG geometry: {iid} identical to {seen_hashes[h]}")
            else:
                seen_hashes[h] = iid

            out_svg = bdir / f"{iid}.svg"
            out_svg.write_text(svg_text, encoding="utf-8")
            errs = lint_svg_file(out_svg)
            if errs:
                lint_errors.append(f"{iid}: {'; '.join(errs)}")
            total_icons += 1

    if cat_errors or tm_errors or lint_errors:
        msg = []
        if cat_errors:
            msg.append(f"Category errors ({len(cat_errors)}): {cat_errors[:5]}")
        if tm_errors:
            msg.append(f"Trademark errors ({len(tm_errors)}): {tm_errors[:5]}")
        if lint_errors:
            msg.append(f"Lint/uniqueness errors ({len(lint_errors)}): {lint_errors[:10]}")
        raise AssertionError("\n".join(msg))

    shard_path = SHARDS_DIR / f"shard_{shard_index:02d}.json"
    shard_payload = {
        "shard_index": shard_index,
        "prefix": expected_prefix,
        "start_batch": expected_start_batch,
        "icon_count": total_icons,
        "batches": batches_data,
    }
    shard_path.write_text(json.dumps(shard_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "shard": str(shard_path),
        "batches": len(batches_data),
        "icons": total_icons,
        "unique_hashes": len(seen_hashes),
        "lint_failures": 0,
    }
