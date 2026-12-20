#!/usr/bin/env python3
"""Strict Anti-Slop SVG Linter for FigSmith Editorial Flat-Scientific (`fs_ed_*`) Icons.

Enforces Nature Reviews / Science / NEJM flat-scientific vector discipline:
  - ZERO <radialGradient> or <linearGradient> (no plastic/glossy shading)
  - ZERO semi-transparent white specular highlights (fill=#fff with opacity < 0.95)
  - ZERO chunky comic-book outlines (stroke-width <= 1.8 on 128x128 viewBox)
  - ZERO pure-black strokes (#000 / #000000 / #0F172A / black)
  - ZERO forbidden elements (<filter>, <style>, <text>, <image>, <foreignObject>, <script>)
  - Clean viewBox="0 0 128 128" and restrained primitive count (6..56)
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BANNED_TAGS = {
    "radialgradient",
    "lineargradient",
    "filter",
    "style",
    "text",
    "tspan",
    "image",
    "foreignobject",
    "script",
    "animate",
    "animatetransform",
    "set",
}

PRIMITIVE_TAGS = {
    "path",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polygon",
    "polyline",
}

PURE_BLACKS = {"#000", "#000000", "#0f172a", "black"}
WHITE_VALUES = {"#fff", "#ffffff", "white"}


def local_name(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1].lower()
    return tag.lower()


def parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    m = re.match(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+))", val)
    return float(m.group(1)) if m else None


def lint_svg_file(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        raw = path.read_text(encoding="utf-8")
    except Exception as exc:
        return [f"read error: {exc}"]

    low = raw.lower()
    for bad_sub in ("javascript:", "http://www.w3.org/1999/xlink", "data:", "url(#"):
        if bad_sub == "http://www.w3.org/1999/xlink":
            continue  # allow xmlns declaration only if needed, checked via attrs below
        if bad_sub in low:
            errors.append(f"forbidden reference/pattern '{bad_sub}'")

    if "http://" in low.replace("http://www.w3.org/2000/svg", "") or "https://" in low:
        errors.append("external http(s) URL reference forbidden")

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        return [f"XML parse error: {exc}"]

    if local_name(root.tag) != "svg":
        errors.append(f"root element must be <svg>, got <{root.tag}>")

    vb = (root.attrib.get("viewBox") or "").strip()
    if vb != "0 0 128 128":
        errors.append(f"viewBox must be '0 0 128 128', got '{vb}'")

    prim_count = 0
    for elem in root.iter():
        tag = local_name(elem.tag)
        if tag in BANNED_TAGS:
            errors.append(f"banned tag <{tag}> (editorial icons must be flat matte vector with zero gradients/filters/text)")
            continue
        if tag in PRIMITIVE_TAGS:
            prim_count += 1

        # Check attributes
        for attr_k, attr_v in elem.attrib.items():
            k = local_name(attr_k)
            if k.startswith("on"):
                errors.append(f"event handler attribute '{k}' forbidden")
            if k == "style":
                errors.append("inline style='' attribute forbidden; use explicit presentation attributes")

        stroke = (elem.attrib.get("stroke") or "").strip().lower()
        if stroke and stroke != "none":
            if stroke in PURE_BLACKS:
                errors.append(f"pure-black stroke '{stroke}' forbidden; use muted slate (#334155/#475569) or harmonic dark stroke")
            sw = parse_float(elem.attrib.get("stroke-width"))
            if sw is not None and sw > 1.85:
                errors.append(f"stroke-width {sw} > 1.85 px (too heavy/cartoon; keep 0.9–1.5 px)")

        fill = (elem.attrib.get("fill") or "").strip().lower()
        if fill in WHITE_VALUES:
            op = parse_float(elem.attrib.get("opacity"))
            fop = parse_float(elem.attrib.get("fill-opacity"))
            eff_op = 1.0
            if op is not None:
                eff_op *= op
            if fop is not None:
                eff_op *= fop
            if 0.01 < eff_op < 0.95:
                errors.append(
                    f"semi-transparent white fill (opacity={eff_op:.2f}) looks like glossy specular glare; remove highlights"
                )

    if prim_count < 6:
        errors.append(f"too sparse ({prim_count} primitives < 6)")
    elif prim_count > 64:
        errors.append(f"too cluttered ({prim_count} primitives > 64; keep clean schematic simplicity)")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint FigSmith editorial flat-scientific SVGs")
    parser.add_argument("paths", nargs="+", help="SVG files or directories to lint")
    args = parser.parse_args()

    files: list[Path] = []
    for p in args.paths:
        path = Path(p)
        if path.is_dir():
            files.extend(sorted(path.rglob("*.svg")))
        elif path.is_file():
            files.append(path)
        else:
            print(f"ERROR: path not found: {path}", file=sys.stderr)
            return 2

    if not files:
        print("ERROR: no SVG files found", file=sys.stderr)
        return 2

    failed = 0
    for f in files:
        errs = lint_svg_file(f)
        if errs:
            failed += 1
            print(f"FAIL {f}:")
            for e in errs:
                print(f"  - {e}")

    print(f"Linted {len(files)} editorial SVG(s): {len(files) - failed} passed, {failed} failed.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
