#!/usr/bin/env python3
"""Strict validator for all 95 starter, Nature/Cell/Science Studio, Editorial Flat V2, V3 Figures, & V4 Fusion `.figsmith` templates in `corpus/templates/`
against `docs/SCENE_SCHEMA_V1.md` §§1-4, V2/V4 optional node extensions, and `corpus/packs/pack-core-hero.fspack`.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from build_templates import (
    JOURNAL_SPECS,
    LICENSE_URLS,
    PALETTES,
    HERO_PACK,
    TEMPLATES_DIR,
    to_canonical_bytes,
)
from ingest_common import check_trademark, normalize_spdx

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
HEX_RE = re.compile(r"^#[0-9A-F]{6}$")
TINT_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
PAINT_RE = re.compile(r"^(#[0-9A-F]{6}|slot[1-6]|stroke)$")
MOTION_TOKEN_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
APP_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
FONT_FAMILY_RE = re.compile(r"^[A-Za-z0-9 _.\-+]{1,64}$")
REL_FILE_RE = re.compile(r"^(?:vault://)?(?!/)(?!.*(?:^|/)\.{1,2}(?:/|$))(?!.*//)(?!.*/$)[^:\\\x00]+$")

REQUIRED_DOC_KEYS = frozenset({
    "schemaVersion", "documentId", "title", "journalPreset", "artboard",
    "theme", "layers", "nodes", "attribution", "provenance", "captionPanelRefs",
})
OPTIONAL_DOC_KEYS = frozenset({"motion", "artboards", "symbols", "motionHooks"})
BASE_KEYS = frozenset({"id", "name", "visible", "locked", "opacity", "creditIds"})
BASE_OPT_KEYS = frozenset({"blendMode", "visualRole", "editorialShader"})
POSE_KEYS = frozenset({"originMm", "rotationDeg", "scale"})
POSE_OPT_KEYS = frozenset({"flipX", "flipY", "shadow", "scaleX", "scaleY", "skewXDeg", "skewYDeg"})

NODE_SCHEMAS: Dict[str, Set[str]] = {
    "icon": set(BASE_KEYS | POSE_KEYS | {"type", "iconId", "widthMm", "style", "overrides"}),
    "parametric_membrane": set(BASE_KEYS | POSE_KEYS | {"type", "spine", "thicknessMm", "headRadiusMm", "spacingMm", "head", "tail", "docks"}),
    "parametric_dna": set(BASE_KEYS | POSE_KEYS | {"type", "spine", "pitchMm", "amplitudeMm", "phaseDeg", "bpPerTurn", "rungs", "strands"}),
    "parametric_protein": set(BASE_KEYS | POSE_KEYS | {"type", "widthMm", "heightMm", "pdbOrCif"}),
    "data_plot": set(BASE_KEYS | POSE_KEYS | {"type", "widthMm", "heightMm", "plotKind", "series"}),
    "microplate": set(BASE_KEYS | POSE_KEYS | {"type", "format", "widthMm", "wells", "sourceId"}),
    "labware": set(BASE_KEYS | POSE_KEYS | {"type", "kind", "widthMm", "heightMm", "fraction", "liquid"}),
    "connector": set(BASE_KEYS | {"type", "from", "to", "kind", "route", "stroke", "strokePt"}),
    "text": set(BASE_KEYS | POSE_KEYS | {"type", "runs", "fontPt", "align"}),
    "shape": set(BASE_KEYS | POSE_KEYS | {"type", "kind", "widthMm", "heightMm", "radiusMm", "fill", "stroke", "strokePt"}),
    "vector_path": set(BASE_KEYS | POSE_KEYS | {"type", "anchors", "closed", "fill", "stroke", "strokePt"}),
    "linked_panel": set(BASE_KEYS | POSE_KEYS | {"type", "sourceId", "widthMm", "heightMm"}),
    "group": set(BASE_KEYS | POSE_KEYS | {"type", "children", "panel"}),
    "scale_bar": set(BASE_KEYS | {"type", "panelId", "lengthUm", "unit", "corner", "insetMm", "ink", "strokePt", "fontPt"}),
}

OPTIONAL_NODE_KEYS: Dict[str, Set[str]] = {
    "icon": set(BASE_OPT_KEYS | POSE_OPT_KEYS | {"tintHex", "tintAmount"}),
    "parametric_membrane": set(BASE_OPT_KEYS | POSE_OPT_KEYS),
    "parametric_dna": set(BASE_OPT_KEYS | POSE_OPT_KEYS),
    "parametric_protein": set(BASE_OPT_KEYS | POSE_OPT_KEYS | {
        "format", "renderStyle", "colorMode", "cameraQuat", "zoom", "pinnedResidues",
    }),
    "data_plot": set(BASE_OPT_KEYS | POSE_OPT_KEYS | {
        "title", "xLabel", "yLabel", "showIndividuals", "showLegend", "showTrend",
        "xRange", "yRange", "referenceLines", "sourceFile", "sourceSha256", "fontSizePt",
    }),
    "microplate": set(BASE_OPT_KEYS | POSE_OPT_KEYS | {"colorEncoding", "colorRamp", "showColorbar", "units"}),
    "labware": set(BASE_OPT_KEYS | POSE_OPT_KEYS),
    "connector": set(BASE_OPT_KEYS | {"bendMm", "badge"}),
    "text": set(BASE_OPT_KEYS | POSE_OPT_KEYS | {
        "fontFamily", "boxWidthMm", "lineHeight", "letterSpacingEm",
        "pathId", "pathOffset", "haloHex", "haloPt", "outlined",
        "bioTypeset", "speciesMode",
    }),
    "shape": set(BASE_OPT_KEYS | POSE_OPT_KEYS | {
        "strokeDash", "cornerRadiusMm", "dash", "sides", "innerRadiusRatio",
        "fillGradient", "fillPattern", "extraStrokes",
    }),
    "vector_path": set(BASE_OPT_KEYS | POSE_OPT_KEYS | {
        "dash", "lineCap", "lineJoin", "markerStart", "markerEnd",
        "fillGradient", "fillPattern", "extraStrokes", "subpaths",
        "fillRule", "widthProfile", "nibAngleDeg",
    }),
    "linked_panel": set(BASE_OPT_KEYS | POSE_OPT_KEYS | {
        "cropRect", "clipShape", "clipRadiusMm", "zoomSource",
    }),
    "group": set(BASE_OPT_KEYS | POSE_OPT_KEYS | {
        "clipChildId", "symbolRef", "repeat", "booleanOp",
    }),
    "scale_bar": set(BASE_OPT_KEYS),
}

VALID_BACKGROUNDS = frozenset({"#FFFFFF", "#0F172A", "#0D1017", "transparent"})
VALID_BLEND_MODES = frozenset({"normal", "multiply", "screen", "overlay", "darken", "lighten"})
VALID_VISUAL_ROLES = frozenset({"context", "support", "focal", "control"})
VALID_EDITORIAL_SHADERS = frozenset({"ambient_contact", "rim_bevel", "stipple"})
VALID_SPECIES_MODES = frozenset({
    "auto", "human_hgnc", "human", "hgnc", "mouse_mgi", "mouse", "mgi", "bacterial", "prokaryotic",
})
VALID_PROTEIN_FORMATS = frozenset({"pdb", "PDB", "mmcif", "cif", "MMCIF", "CIF"})
VALID_PROTEIN_STYLES = frozenset({
    "cartoon_ribbon", "goodsell_silhouette", "backbone_tube", "surface_dots",
})
VALID_PROTEIN_COLOR_MODES = frozenset({
    "secondary_structure", "alphafold_plddt", "chain", "hydrophobicity", "monochrome",
})
VALID_LINE_CAPS = frozenset({"butt", "round", "square"})
VALID_LINE_JOINS = frozenset({"miter", "round", "bevel"})
VALID_STROKE_MARKERS = frozenset({"none", "arrow", "tbar", "circle", "diamond"})
VALID_FILL_RULES = frozenset({"nonzero", "evenodd"})
VALID_PATTERN_KINDS = frozenset({"hatch45", "hatch135", "crosshatch", "dots", "horizontal", "vertical"})
VALID_CLIP_SHAPES = frozenset({"rect", "circle", "rounded_rect"})
VALID_BOOLEAN_OPS = frozenset({"unite", "subtract", "intersect", "exclude"})
VALID_SHAPE_KINDS = frozenset({"rect", "ellipse", "line", "polygon", "star", "callout", "bracket"})
VALID_ROUTES = frozenset({"straight", "orthogonal", "curve", "auto_orthogonal", "auto_organic"})

REQUIRED_CREDIT_KEYS = frozenset({
    "id", "title", "source", "source_url", "author", "spdx", "zero_attribution_eligible",
    "normalization_tier", "sha256_raw", "sha256_norm", "sha256_verbatim",
    "modifications_history", "tags", "viewBox", "ports", "notice",
})

BUILTIN_APP_KINDS: Dict[str, Set[str]] = {
    "pstash": {"map", "panel"},
    "flowcyto": {"gate", "plot", "panel"},
    "sigcurve": {"plot", "plate", "panel"},
    "pixelogy": {"panel", "image"},
    "bondsmith": {"map", "plot", "panel", "image"},
    "cytocount": {"plot", "plate", "panel", "image"},
    "lab-skills": {"plot", "plate", "panel", "image"},
    "local": {"image", "panel", "plot", "map", "gate"},
}

SELECTOR_KIND_FORMATS: Dict[str, Set[str]] = {
    "plate": {"plate"},
    "image": {"png", "svg"},
    "panel": {"png", "svg"},
    "map": {"svg"},
    "gate": {"svg"},
    "plot": {"svg"},
}


def _cubic_point(p0: List[float], c1: List[float], c2: List[float], p3: List[float], t: float) -> Tuple[float, float]:
    u = 1.0 - t
    a = u * u * u
    b = 3.0 * u * u * t
    c = 3.0 * u * t * t
    d = t * t * t
    return (
        a * p0[0] + b * c1[0] + c * c2[0] + d * p3[0],
        a * p0[1] + b * c1[1] + c * c2[1] + d * p3[1],
    )


def _spine_arc_length(spine: Dict[str, Any]) -> float:
    """Arc length of a cubic Bezier spine (64 chords/segment, matching Rust `schema::spine_arc_length`)."""
    total = 0.0
    p0 = spine["start"]
    for seg in spine["segments"]:
        prev = (p0[0], p0[1])
        for i in range(1, 65):
            q = _cubic_point(p0, seg["c1"], seg["c2"], seg["end"], i / 64.0)
            total += math.hypot(q[0] - prev[0], q[1] - prev[1])
            prev = q
        p0 = seg["end"]
    return total


def _validate_norm_rect(path_name: str, nid: str, field: str, r: Any) -> None:
    assert isinstance(r, dict) and set(r.keys()) == {"x", "y", "w", "h"}, f"{path_name}: invalid {nid}.{field}"
    for k in ("x", "y", "w", "h"):
        assert isinstance(r[k], (int, float)) and math.isfinite(r[k]), f"{path_name}: non-finite {nid}.{field}.{k}"
    assert 0.0 <= r["x"] <= 1.0 and 0.0 <= r["y"] <= 1.0
    assert 0.0 < r["w"] <= 1.0 and 0.0 < r["h"] <= 1.0
    assert r["x"] + r["w"] <= 1.0001 and r["y"] + r["h"] <= 1.0001


def _validate_appearance(path_name: str, nid: str, n: Dict[str, Any]) -> None:
    if "fillGradient" in n:
        g = n["fillGradient"]
        assert isinstance(g, dict) and g.get("kind") in ("linear", "radial"), f"{path_name}: invalid {nid}.fillGradient"
        if g["kind"] == "linear":
            assert set(g.keys()) == {"kind", "angleDeg", "stops"}, f"{path_name}: invalid linear fillGradient keys on {nid}"
            assert isinstance(g["angleDeg"], (int, float)) and math.isfinite(g["angleDeg"]) and -180.0 <= g["angleDeg"] <= 360.0
        else:
            req = {"kind", "stops"}
            allow = req | {"cx", "cy", "fx", "fy", "r"}
            assert req <= set(g.keys()) <= allow, f"{path_name}: invalid radial fillGradient keys on {nid}"
            for k in ("cx", "cy", "fx", "fy"):
                if k in g:
                    assert isinstance(g[k], (int, float)) and math.isfinite(g[k]) and 0.0 <= g[k] <= 1.0
            if "r" in g:
                assert isinstance(g["r"], (int, float)) and math.isfinite(g["r"]) and 0.0 < g["r"] <= 1.0
        stops = g["stops"]
        assert isinstance(stops, list) and 2 <= len(stops) <= 16, f"{path_name}: {nid}.fillGradient stops must be 2..16"
        prev_off = -1.0
        for st in stops:
            assert isinstance(st, dict) and {"offset", "color"} <= set(st.keys()) <= {"offset", "color", "opacity"}
            off = st["offset"]
            assert isinstance(off, (int, float)) and math.isfinite(off) and 0.0 <= off <= 1.0 and off >= prev_off
            prev_off = off
            assert isinstance(st["color"], str) and PAINT_RE.match(st["color"])
            if "opacity" in st:
                assert isinstance(st["opacity"], (int, float)) and math.isfinite(st["opacity"]) and 0.0 <= st["opacity"] <= 1.0
    if "fillPattern" in n:
        fp = n["fillPattern"]
        assert isinstance(fp, dict)
        req = {"kind", "color", "spacingMm"}
        allow = req | {"background", "strokePt"}
        assert req <= set(fp.keys()) <= allow, f"{path_name}: invalid {nid}.fillPattern keys"
        assert fp["kind"] in VALID_PATTERN_KINDS
        assert isinstance(fp["color"], str) and PAINT_RE.match(fp["color"])
        if "background" in fp and fp["background"] is not None:
            assert isinstance(fp["background"], str) and PAINT_RE.match(fp["background"])
        assert isinstance(fp["spacingMm"], (int, float)) and math.isfinite(fp["spacingMm"]) and 0.0 < fp["spacingMm"] <= 20.0
        if "strokePt" in fp:
            assert isinstance(fp["strokePt"], (int, float)) and math.isfinite(fp["strokePt"]) and 0.0 < fp["strokePt"] <= 10_000.0
    if "extraStrokes" in n:
        es = n["extraStrokes"]
        assert isinstance(es, list) and len(es) <= 8, f"{path_name}: invalid {nid}.extraStrokes"
        for e in es:
            assert isinstance(e, dict)
            req = {"stroke", "strokePt"}
            allow = req | {"dash", "opacity", "underFill"}
            assert req <= set(e.keys()) <= allow
            assert isinstance(e["stroke"], str) and PAINT_RE.match(e["stroke"])
            assert isinstance(e["strokePt"], (int, float)) and math.isfinite(e["strokePt"]) and 0.0 < e["strokePt"] <= 10_000.0
            if "opacity" in e:
                assert isinstance(e["opacity"], (int, float)) and math.isfinite(e["opacity"]) and 0.0 <= e["opacity"] <= 1.0
            if "underFill" in e:
                assert isinstance(e["underFill"], bool)
            if "dash" in e:
                assert isinstance(e["dash"], list) and len(e["dash"]) <= 16
                for d in e["dash"]:
                    assert isinstance(d, (int, float)) and math.isfinite(d) and 0.001 <= d <= 1000.0


def _validate_anchors(path_name: str, nid: str, anchors: Any) -> None:
    assert isinstance(anchors, list) and 2 <= len(anchors) <= 4096, f"{path_name}: {nid} anchors must have 2..4096 points"
    for a in anchors:
        assert isinstance(a, dict)
        req = {"x", "y"}
        allow = req | {"inX", "inY", "outX", "outY", "smooth"}
        assert req <= set(a.keys()) <= allow, f"{path_name}: invalid anchor keys on {nid}"
        for k in ("x", "y", "inX", "inY", "outX", "outY"):
            if k in a:
                v = a[k]
                assert isinstance(v, (int, float)) and math.isfinite(v) and abs(v) <= 100_000.0
        if "smooth" in a:
            assert isinstance(a["smooth"], bool)


def _validate_guides(path_name: str, guides: Any) -> None:
    assert isinstance(guides, list) and len(guides) <= 256, f"{path_name}: invalid guides list"
    seen_ids: Set[str] = set()
    for g in guides:
        assert isinstance(g, dict) and set(g.keys()) == {"id", "axis", "posMm"}
        assert ID_RE.match(g["id"]) and g["id"] not in seen_ids
        seen_ids.add(g["id"])
        assert g["axis"] in ("x", "y")
        assert isinstance(g["posMm"], (int, float)) and math.isfinite(g["posMm"]) and abs(g["posMm"]) <= 100_000.0


def parse_no_duplicate_keys(raw_text: str) -> Any:
    def hook(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
        obj: Dict[str, Any] = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError(f"Duplicate JSON key: {k}")
            obj[k] = v
        return obj
    return json.loads(raw_text, object_pairs_hook=hook)


def load_hero_manifest() -> Dict[str, Dict[str, Any]]:
    raw = subprocess.run(["zstd", "-d", "-c", str(HERO_PACK)], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as tf:
        m = json.loads(tf.extractfile("manifest.v1.json").read().decode("utf-8"))
    return {ic["id"]: ic for ic in m["icons"]}


def validate_one(path: Path, hero_catalog: Dict[str, Dict[str, Any]], idx_meta: Dict[str, Any]) -> Dict[str, Any]:
    raw_bytes = path.read_bytes()
    assert raw_bytes.startswith(b"{"), f"{path.name}: must start with '{{' (no BOM)"
    assert raw_bytes.endswith(b"\n") and not raw_bytes.endswith(b"\n\n"), f"{path.name}: must end with single LF"
    assert b"\r" not in raw_bytes, f"{path.name}: CR forbidden (LF only)"
    text = raw_bytes.decode("utf-8")
    doc = parse_no_duplicate_keys(text)

    # Exact canonical byte-for-byte check (§1) and SHA-256 integrity across ALL 95 templates (zero exemptions)
    re_encoded = to_canonical_bytes(doc)
    assert raw_bytes == re_encoded, f"{path.name}: not canonical sorted-key UTF-8 JSON"
    assert hashlib.sha256(raw_bytes).hexdigest() == idx_meta["sha256"], f"{path.name}: index SHA-256 mismatch"
    if "style" in idx_meta and idx_meta["style"] is not None:
        assert idx_meta["style"] in ("studio", "editorial"), (
            f"{path.name}: invalid index style {idx_meta['style']!r} (must be 'studio' or 'editorial')"
        )

    # Top-level closed keys (optional V4 keys: motion, artboards, symbols, motionHooks)
    missing_doc_keys = REQUIRED_DOC_KEYS - set(doc.keys())
    unknown_doc_keys = set(doc.keys()) - (REQUIRED_DOC_KEYS | OPTIONAL_DOC_KEYS)
    assert not missing_doc_keys and not unknown_doc_keys, (
        f"{path.name}: key mismatch missing={missing_doc_keys} unknown={unknown_doc_keys}"
    )
    assert doc["schemaVersion"] == "figsmith-v1.0.0"
    assert ID_RE.match(doc["documentId"]), f"invalid documentId {doc['documentId']}"
    preset = doc["journalPreset"]
    assert preset in JOURNAL_SPECS, f"unknown preset {preset}"
    spec = JOURNAL_SPECS[preset]

    # Artboard
    ab = doc["artboard"]
    ab_req = {"unit", "widthMm", "heightMm", "bleedMm", "backgroundHex"}
    ab_allow = ab_req | {"guides"}
    assert ab_req <= set(ab.keys()) <= ab_allow, f"{path.name}: artboard keys mismatch {set(ab.keys())}"
    assert ab["unit"] == "mm"
    if "widthMinMm" in spec and "widthMaxMm" in spec:
        assert spec["widthMinMm"] - 1e-3 <= ab["widthMm"] <= spec["widthMaxMm"] + 1e-3, (
            f"{path.name}: widthMm {ab['widthMm']} outside [{spec['widthMinMm']}, {spec['widthMaxMm']}]"
        )
    else:
        assert abs(ab["widthMm"] - spec["widthMm"]) < 1e-3, f"{path.name}: widthMm {ab['widthMm']} != {spec['widthMm']}"
    assert 0 < ab["heightMm"] <= spec["maxHeightMm"]
    assert ab["bleedMm"] >= 0
    assert ab["backgroundHex"] in VALID_BACKGROUNDS, f"{path.name}: invalid backgroundHex {ab['backgroundHex']!r}"
    if "guides" in ab:
        _validate_guides(path.name, ab["guides"])

    # Optional V4 artboards
    if "artboards" in doc:
        assert isinstance(doc["artboards"], list) and len(doc["artboards"]) <= 64, f"{path.name}: invalid artboards"
        seen_ab_ids: Set[str] = set()
        for ab_spec in doc["artboards"]:
            assert isinstance(ab_spec, dict)
            req_abs = {"id", "name", "preset", "originMm", "widthMm", "heightMm", "bleedMm", "backgroundHex"}
            assert req_abs <= set(ab_spec.keys()) <= (req_abs | {"guides"})
            assert ID_RE.match(ab_spec["id"]) and ab_spec["id"] not in seen_ab_ids
            seen_ab_ids.add(ab_spec["id"])
            assert ab_spec["preset"] in JOURNAL_SPECS
            assert ab_spec["backgroundHex"] in VALID_BACKGROUNDS
            assert ab_spec["widthMm"] > 0 and ab_spec["heightMm"] > 0 and ab_spec["bleedMm"] >= 0
            if "guides" in ab_spec:
                _validate_guides(path.name, ab_spec["guides"])

    # Optional V4 symbols
    symbol_ids: Set[str] = set()
    if "symbols" in doc:
        assert isinstance(doc["symbols"], dict), f"{path.name}: symbols must be object"
        for sym_id, sym_def in doc["symbols"].items():
            assert ID_RE.match(sym_id) and isinstance(sym_def, dict)
            assert set(sym_def.keys()) == {"id", "name", "widthMm", "heightMm", "nodes", "rootIds"}
            assert sym_def["id"] == sym_id
            assert sym_def["widthMm"] > 0 and sym_def["heightMm"] > 0
            symbol_ids.add(sym_id)

    # Theme
    th = doc["theme"]
    assert set(th.keys()) == {"paletteId", "slots", "stroke"}
    assert th["paletteId"] in PALETTES
    assert len(th["slots"]) == 6 and all(HEX_RE.match(c) for c in th["slots"])
    assert HEX_RE.match(th["stroke"])

    # Layers & tree ownership (each node referenced ONCE, acyclic, depth <= 64)
    layers = doc["layers"]
    nodes = doc["nodes"]
    assert len(layers) >= 1
    parent_of: Dict[str, str] = {}
    referenced: List[str] = []
    panel_letters: List[str] = []

    def walk(nid: str, parent_id: str, depth: int, in_panel: bool) -> None:
        assert depth <= 64, f"{path.name}: depth > 64"
        assert nid in nodes, f"{path.name}: dangling node ref {nid}"
        assert nid not in parent_of, f"{path.name}: node {nid} referenced more than once"
        parent_of[nid] = parent_id
        referenced.append(nid)
        n = nodes[nid]
        if n["type"] == "group":
            is_p = n["panel"] is not None
            if is_p:
                assert not in_panel, f"{path.name}: nested panel group {nid}"
                ltr = n["panel"]["letter"]
                if spec["labelCase"] == "lower":
                    assert ltr == ltr.lower(), f"{path.name}: panel {ltr} not lowercase"
                else:
                    assert ltr == ltr.upper(), f"{path.name}: panel {ltr} not uppercase"
                panel_letters.append(ltr)
            for ch in n["children"]:
                walk(ch, nid, depth + 1, in_panel or is_p)

    for lyr in layers:
        assert set(lyr.keys()) == {"id", "name", "visible", "locked", "roots"}
        assert ID_RE.match(lyr["id"])
        for r in lyr["roots"]:
            walk(r, lyr["id"], 1, False)

    assert set(referenced) == set(nodes.keys()), f"{path.name}: unreferenced nodes {set(nodes.keys()) - set(referenced)}"
    if doc["captionPanelRefs"] is not None:
        assert doc["captionPanelRefs"] == panel_letters, f"{path.name}: captionPanelRefs {doc['captionPanelRefs']} != {panel_letters}"

    # Optional V4 motionHooks
    if "motionHooks" in doc:
        hooks = doc["motionHooks"]
        assert isinstance(hooks, dict), f"{path.name}: motionHooks must be object"
        seen_hook_keys: Set[str] = set()
        for hook_nid, hook in hooks.items():
            assert hook_nid in nodes, f"{path.name}: motionHooks references unknown node {hook_nid}"
            assert isinstance(hook, dict)
            assert {"key", "role"} <= set(hook.keys()) <= {"key", "role", "originMm"}, (
                f"{path.name}: invalid motionHooks[{hook_nid}] keys"
            )
            assert isinstance(hook["key"], str) and MOTION_TOKEN_RE.match(hook["key"]), (
                f"{path.name}: invalid motionHooks[{hook_nid}].key"
            )
            assert hook["key"] not in seen_hook_keys, f"{path.name}: duplicate motionHooks key {hook['key']}"
            seen_hook_keys.add(hook["key"])
            assert isinstance(hook["role"], str) and MOTION_TOKEN_RE.match(hook["role"]), (
                f"{path.name}: invalid motionHooks[{hook_nid}].role"
            )
            if "originMm" in hook:
                om = hook["originMm"]
                assert isinstance(om, list) and len(om) == 2
                assert all(isinstance(v, (int, float)) and math.isfinite(v) and abs(v) <= 100_000.0 for v in om)

    # Validate each node variant
    used_credits: Set[str] = set()
    used_sources: Set[str] = set()
    for nid, n in nodes.items():
        assert n["id"] == nid, f"{path.name}: map key {nid} != node.id {n['id']}"
        assert ID_RE.match(nid)
        t = n["type"]
        assert t in NODE_SCHEMAS, f"{path.name}: invalid node type {t}"
        req_keys = NODE_SCHEMAS[t]
        allowed_keys = req_keys | OPTIONAL_NODE_KEYS[t]
        missing_k = req_keys - set(n.keys())
        unknown_k = set(n.keys()) - allowed_keys
        assert not missing_k and not unknown_k, (
            f"{path.name}: node {nid} keys mismatch missing={missing_k} unknown={unknown_k}"
        )
        for opt_b in ("flipX", "flipY", "shadow"):
            if opt_b in n:
                assert isinstance(n[opt_b], bool), f"{path.name}: {nid}.{opt_b} must be bool"
        if "blendMode" in n:
            assert n["blendMode"] in VALID_BLEND_MODES, f"{path.name}: invalid blendMode on {nid}"
        if "visualRole" in n:
            assert n["visualRole"] in VALID_VISUAL_ROLES, f"{path.name}: invalid visualRole on {nid}"
        if "editorialShader" in n:
            assert n["editorialShader"] in VALID_EDITORIAL_SHADERS, f"{path.name}: invalid editorialShader on {nid}"
        assert 0 <= n["opacity"] <= 1
        assert n["creditIds"] == sorted(set(n["creditIds"]))
        used_credits.update(n["creditIds"])

        if "scale" in n:
            assert n["scale"] > 0 and -180 <= n["rotationDeg"] < 180
            for sk in ("scaleX", "scaleY"):
                if sk in n:
                    assert isinstance(n[sk], (int, float)) and math.isfinite(n[sk]) and 0.0 < n[sk] <= 1000.0
            for sk in ("skewXDeg", "skewYDeg"):
                if sk in n:
                    assert isinstance(n[sk], (int, float)) and math.isfinite(n[sk]) and -80.0 <= n[sk] <= 80.0
            if "skewXDeg" in n and "skewYDeg" in n:
                assert 1.0 - math.tan(math.radians(n["skewXDeg"])) * math.tan(math.radians(n["skewYDeg"])) > 0.05

        if t == "icon":
            iid = n["iconId"]
            assert iid in hero_catalog, f"{path.name}: iconId {iid} NOT in pack-core-hero.fspack!"
            assert iid in n["creditIds"], f"{path.name}: icon {nid} missing {iid} in creditIds"
            assert iid in doc["attribution"], f"{path.name}: icon {iid} missing from attribution"
            assert n["style"] in ("studio", "original")
            if n["style"] == "studio":
                hc = hero_catalog[iid]
                assert hc["silhouette_iou"] >= 0.94 or hc["tier"] == "PreserveVerbatimSanitized", (
                    f"{path.name}: {nid} ({iid}) uses studio style with IoU {hc['silhouette_iou']} < 0.94"
                )
            assert n["widthMm"] > 0
            if "tintHex" in n:
                assert TINT_HEX_RE.match(n["tintHex"]), f"{path.name}: invalid tintHex on {nid}"
            if "tintAmount" in n:
                assert 0 <= n["tintAmount"] <= 0.25, f"{path.name}: invalid tintAmount on {nid}"
        elif t == "parametric_membrane":
            assert set(n["spine"].keys()) == {"start", "segments", "closed"}
            assert 0.5 <= n["thicknessMm"] <= 12
            assert 0.1 <= n["headRadiusMm"] <= 2
            assert 0.2 <= n["spacingMm"] <= 6
            assert 2 * n["headRadiusMm"] <= n["thicknessMm"] + 1e-6
            assert 2 * n["headRadiusMm"] <= n["spacingMm"] + 1e-6
            assert PAINT_RE.match(n["head"]) and PAINT_RE.match(n["tail"])
            assert 1 <= len(n["spine"]["segments"]) <= 256
            span = _spine_arc_length(n["spine"])
            assert span > 0.0, f"{path.name}: zero-length membrane spine on {nid}"
            docked_ids = set()
            intervals = []
            for dk in n["docks"]:
                assert set(dk.keys()) == {"iconId", "t", "gapMm", "side"}
                ref_nid = dk["iconId"]
                assert ref_nid not in docked_ids, f"{path.name}: duplicate dock for {ref_nid}"
                docked_ids.add(ref_nid)
                assert ref_nid in nodes and nodes[ref_nid]["type"] in ("icon", "group", "shape", "vector_path"), (
                    f"{path.name}: dock {ref_nid} invalid node type"
                )
                assert parent_of[ref_nid] == parent_of[nid], f"{path.name}: dock {ref_nid} not sibling of {nid}"
                if nodes[ref_nid]["type"] == "icon":
                    hero_ic = hero_catalog[nodes[ref_nid]["iconId"]]
                    port_names = {p["name"] for p in hero_ic.get("anchor_ports", [])}
                    assert "membrane_mid" in port_names, f"{path.name}: docked icon {hero_ic['id']} lacks membrane_mid port"
                assert 0 <= dk["t"] <= 1 and 0.1 <= dk["gapMm"] <= 60 and dk["side"] in ("left", "right")
                c = dk["t"] * span
                a, b_end = c - dk["gapMm"] / 2.0, c + dk["gapMm"] / 2.0
                if not n["spine"]["closed"]:
                    assert a >= 0 and b_end <= span, f"{path.name}: dock gap out of range on {nid}"
                assert dk["gapMm"] < span, f"{path.name}: dock gap >= spine length on {nid}"
                intervals.append((a, b_end))
            intervals.sort()
            for (a1, b1), (a2, b2) in zip(intervals, intervals[1:]):
                assert b1 < a2, f"{path.name}: overlapping dock gaps on {nid}"
        elif t == "parametric_dna":
            assert n["spine"]["closed"] is False
            assert n["phaseDeg"] == 130 and n["bpPerTurn"] == 10.5
            assert 1 <= n["pitchMm"] <= 40 and 0.1 <= n["amplitudeMm"] <= 10
            assert len(n["strands"]) == 2 and all(PAINT_RE.match(s) for s in n["strands"])
        elif t == "parametric_protein":
            w_mm, h_mm = n["widthMm"], n["heightMm"]
            assert isinstance(w_mm, (int, float)) and math.isfinite(w_mm) and 0 < w_mm <= 100_000.0
            assert isinstance(h_mm, (int, float)) and math.isfinite(h_mm) and 0 < h_mm <= 100_000.0
            pdb_s = n["pdbOrCif"]
            assert isinstance(pdb_s, str) and pdb_s.strip() and len(pdb_s.encode("utf-8")) <= 16_000_000
            assert not any(b < 0x20 and b not in (9, 10, 13) for b in pdb_s.encode("utf-8")), (
                f"{path.name}: illegal XML control char in {nid}.pdbOrCif"
            )
            if "format" in n and n["format"] is not None:
                assert n["format"] in VALID_PROTEIN_FORMATS, f"{path.name}: invalid protein format on {nid}"
            if "renderStyle" in n and n["renderStyle"] is not None:
                assert n["renderStyle"] in VALID_PROTEIN_STYLES, f"{path.name}: invalid protein renderStyle on {nid}"
            if "colorMode" in n and n["colorMode"] is not None:
                assert n["colorMode"] in VALID_PROTEIN_COLOR_MODES, f"{path.name}: invalid protein colorMode on {nid}"
            if "cameraQuat" in n and n["cameraQuat"] is not None:
                q = n["cameraQuat"]
                assert isinstance(q, list) and len(q) == 4 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in q)
                norm_sq = sum(float(v) * float(v) for v in q)
                assert math.isfinite(norm_sq) and math.sqrt(norm_sq) > 1e-9, f"{path.name}: degenerate cameraQuat on {nid}"
            if "zoom" in n and n["zoom"] is not None:
                z = n["zoom"]
                assert isinstance(z, (int, float)) and math.isfinite(z) and 0.05 <= z <= 20.0
            if "pinnedResidues" in n and n["pinnedResidues"] is not None:
                assert isinstance(n["pinnedResidues"], list) and all(isinstance(r, str) and r for r in n["pinnedResidues"])
        elif t == "data_plot":
            assert n["plotKind"] in (
                "scatter", "volcano", "dot_plot", "violin_box",
                "kaplan_meier", "dose_response", "bar_points",
            ), f"{path.name}: invalid plotKind {n['plotKind']!r} on {nid}"
            w_mm, h_mm = n["widthMm"], n["heightMm"]
            assert isinstance(w_mm, (int, float)) and math.isfinite(w_mm) and 0 < w_mm <= 100_000.0, (
                f"{path.name}: invalid widthMm on {nid}"
            )
            assert isinstance(h_mm, (int, float)) and math.isfinite(h_mm) and 0 < h_mm <= 100_000.0, (
                f"{path.name}: invalid heightMm on {nid}"
            )
            font_pt = n.get("fontSizePt", 7.5)
            assert isinstance(font_pt, (int, float)) and math.isfinite(font_pt) and 0 < font_pt <= 10_000.0, (
                f"{path.name}: invalid fontSizePt on {nid}"
            )
            assert font_pt >= spec["minFontPt"], (
                f"{path.name}: {nid} fontSizePt {font_pt} < {spec['minFontPt']}"
            )
            for str_field in ("title", "xLabel", "yLabel"):
                if str_field in n and n[str_field] is not None:
                    sv = n[str_field]
                    assert isinstance(sv, str) and len(sv) <= 256 and not any(ord(c) < 32 or ord(c) == 127 for c in sv), (
                        f"{path.name}: invalid {str_field} on {nid}"
                    )
            for bool_field in ("showIndividuals", "showLegend", "showTrend"):
                if bool_field in n and n[bool_field] is not None:
                    assert isinstance(n[bool_field], bool), f"{path.name}: {nid}.{bool_field} must be bool"
            if "sourceFile" in n and n["sourceFile"] is not None:
                sf = n["sourceFile"]
                assert isinstance(sf, str) and len(sf) <= 1024 and not any(ord(c) < 32 or ord(c) == 127 for c in sf), (
                    f"{path.name}: invalid sourceFile on {nid}"
                )
            if "sourceSha256" in n and n["sourceSha256"] is not None:
                sha = n["sourceSha256"]
                assert isinstance(sha, str) and len(sha) == 64 and all(c in "0123456789abcdefABCDEF" for c in sha), (
                    f"{path.name}: invalid sourceSha256 on {nid}"
                )
            for rng_field in ("xRange", "yRange"):
                if rng_field in n and n[rng_field] is not None:
                    rng = n[rng_field]
                    assert isinstance(rng, list) and len(rng) == 2, f"{path.name}: invalid {rng_field} on {nid}"
                    lo, hi = rng[0], rng[1]
                    assert isinstance(lo, (int, float)) and math.isfinite(lo), f"{path.name}: non-finite {rng_field}[0] on {nid}"
                    assert isinstance(hi, (int, float)) and math.isfinite(hi), f"{path.name}: non-finite {rng_field}[1] on {nid}"
                    assert lo < hi, f"{path.name}: {rng_field} lo >= hi on {nid}"
            series = n["series"]
            assert isinstance(series, list) and len(series) <= 64, f"{path.name}: invalid series count on {nid}"
            total_pts = 0
            for si, s in enumerate(series):
                assert isinstance(s, dict)
                s_req = {"id", "label", "color", "points"}
                s_allow = s_req | {"shape"}
                assert s_req <= set(s.keys()) <= s_allow, f"{path.name}: {nid}.series[{si}] keys mismatch"
                assert isinstance(s["id"], str) and ID_RE.match(s["id"]), f"{path.name}: invalid series id on {nid}.series[{si}]"
                assert isinstance(s["label"], str) and len(s["label"]) <= 256 and not any(ord(c) < 32 or ord(c) == 127 for c in s["label"])
                assert isinstance(s["color"], str) and TINT_HEX_RE.match(s["color"]), f"{path.name}: invalid color on {nid}.series[{si}]"
                if "shape" in s and s["shape"] is not None:
                    assert s["shape"] in ("circle", "square", "triangle", "diamond"), f"{path.name}: invalid shape on {nid}.series[{si}]"
                pts = s["points"]
                assert isinstance(pts, list)
                total_pts += len(pts)
                assert total_pts <= 20_000, f"{path.name}: {nid} exceeds MAX_DATA_PLOT_POINTS (20000)"
                for pi, pt in enumerate(pts):
                    assert isinstance(pt, dict)
                    pt_req = {"x", "y"}
                    pt_allow = pt_req | {"size", "label", "highlight", "yLow", "yHigh"}
                    assert pt_req <= set(pt.keys()) <= pt_allow, f"{path.name}: {nid}.series[{si}].points[{pi}] keys mismatch"
                    assert isinstance(pt["x"], (int, float)) and math.isfinite(pt["x"])
                    assert isinstance(pt["y"], (int, float)) and math.isfinite(pt["y"])
                    if "size" in pt and pt["size"] is not None:
                        assert isinstance(pt["size"], (int, float)) and math.isfinite(pt["size"]) and pt["size"] >= 0.0
                    if "highlight" in pt and pt["highlight"] is not None:
                        assert isinstance(pt["highlight"], bool)
                    if "yLow" in pt and pt["yLow"] is not None:
                        assert isinstance(pt["yLow"], (int, float)) and math.isfinite(pt["yLow"])
                    if "yHigh" in pt and pt["yHigh"] is not None:
                        assert isinstance(pt["yHigh"], (int, float)) and math.isfinite(pt["yHigh"])
                    if pt.get("yLow") is not None and pt.get("yHigh") is not None:
                        assert pt["yLow"] <= pt["yHigh"]
                    if "label" in pt and pt["label"] is not None:
                        assert isinstance(pt["label"], str) and len(pt["label"]) <= 256 and not any(ord(c) < 32 or ord(c) == 127 for c in pt["label"])
            if "referenceLines" in n and n["referenceLines"] is not None:
                ref_lines = n["referenceLines"]
                assert isinstance(ref_lines, list) and len(ref_lines) <= 64, f"{path.name}: invalid referenceLines on {nid}"
                for ri, rl in enumerate(ref_lines):
                    assert isinstance(rl, dict)
                    rl_req = {"axis", "value"}
                    rl_allow = rl_req | {"label", "dashed", "color"}
                    assert rl_req <= set(rl.keys()) <= rl_allow, f"{path.name}: {nid}.referenceLines[{ri}] keys mismatch"
                    assert rl["axis"] in ("x", "y")
                    assert isinstance(rl["value"], (int, float)) and math.isfinite(rl["value"])
                    if "label" in rl and rl["label"] is not None:
                        assert isinstance(rl["label"], str) and len(rl["label"]) <= 256 and not any(ord(c) < 32 or ord(c) == 127 for c in rl["label"])
                    if "dashed" in rl and rl["dashed"] is not None:
                        assert isinstance(rl["dashed"], bool)
                    if "color" in rl and rl["color"] is not None:
                        assert isinstance(rl["color"], str) and TINT_HEX_RE.match(rl["color"])
        elif t == "microplate":
            fmt = n["format"]
            assert fmt in (6, 12, 24, 48, 96, 384)
            assert len(n["wells"]) == fmt
            for w in n["wells"]:
                assert set(w.keys()) == {"value", "status", "fill"}
                assert w["status"] in ("ok", "missing", "overflow", "undetermined")
                if w["status"] == "ok":
                    assert isinstance(w["value"], (int, float))
                else:
                    assert w["value"] is None
                if w["fill"] is not None:
                    assert PAINT_RE.match(w["fill"])
            if n["sourceId"] is not None:
                used_sources.add(n["sourceId"])
            if "colorEncoding" in n:
                assert n["colorEncoding"] in ("categorical", "continuous")
            if "colorRamp" in n:
                cr_ramp = n["colorRamp"]
                assert isinstance(cr_ramp, dict) and {"low", "high"} <= set(cr_ramp.keys()) <= {"low", "high", "min", "max"}
                assert HEX_RE.match(cr_ramp["low"]) and HEX_RE.match(cr_ramp["high"])
                if "min" in cr_ramp and "max" in cr_ramp:
                    assert cr_ramp["min"] < cr_ramp["max"]
            if "showColorbar" in n:
                assert isinstance(n["showColorbar"], bool)
            if "units" in n:
                assert isinstance(n["units"], str) and len(n["units"]) <= 64
        elif t == "labware":
            assert n["kind"] in ("tube", "flask", "beaker", "syringe", "dish")
            assert 0 <= n["fraction"] <= 1 and PAINT_RE.match(n["liquid"])
        elif t == "connector":
            assert n["kind"] in (
                "activation", "inhibition", "catalysis", "transport", "binding", "bidirectional",
                "stimulation", "modulation", "necessary_stimulation",
            )
            assert n["route"] in VALID_ROUTES, f"{path.name}: invalid connector route {n['route']!r} on {nid}"
            assert PAINT_RE.match(n["stroke"]) and n["strokePt"] > 0
            if "bendMm" in n:
                assert -120 <= n["bendMm"] <= 120
            if "badge" in n:
                assert isinstance(n["badge"], str) and len(n["badge"]) <= 24
            for end_key in ("from", "to"):
                ep = n[end_key]
                assert set(ep.keys()) == {"nodeId", "port"}
                tn = nodes[ep["nodeId"]]
                assert tn["type"] not in ("connector", "scale_bar")
                assert parent_of[ep["nodeId"]] == parent_of[nid], f"{path.name}: connector {nid} endpoint not sibling"
                valid_ports = {"north", "south", "east", "west"}
                if tn["type"] == "icon":
                    valid_ports |= {p["name"] for p in hero_catalog[tn["iconId"]].get("anchor_ports", [])}
                elif tn["type"] == "parametric_protein":
                    valid_ports |= set(tn.get("pinnedResidues") or [])
                assert ep["port"] in valid_ports, f"{path.name}: invalid port {ep['port']} on {ep['nodeId']}"
        elif t == "text":
            assert n["fontPt"] >= spec["minFontPt"], f"{path.name}: {nid} fontPt {n['fontPt']} < {spec['minFontPt']}"
            assert len(n["runs"]) >= 1
            for r in n["runs"]:
                assert set(r.keys()) == {"text", "bold", "italic", "baseline", "ink"}
                assert len(r["text"]) >= 1 and r["baseline"] in ("normal", "sub", "super") and PAINT_RE.match(r["ink"])
            if "fontFamily" in n:
                assert isinstance(n["fontFamily"], str) and n["fontFamily"].strip() and FONT_FAMILY_RE.match(n["fontFamily"])
            if "boxWidthMm" in n:
                assert isinstance(n["boxWidthMm"], (int, float)) and math.isfinite(n["boxWidthMm"]) and 0.0 < n["boxWidthMm"] <= 100_000.0
            if "lineHeight" in n:
                assert isinstance(n["lineHeight"], (int, float)) and math.isfinite(n["lineHeight"]) and 0.8 <= n["lineHeight"] <= 3.0
            if "letterSpacingEm" in n:
                assert isinstance(n["letterSpacingEm"], (int, float)) and math.isfinite(n["letterSpacingEm"]) and -0.2 <= n["letterSpacingEm"] <= 1.0
            if "pathId" in n:
                assert n["pathId"] in nodes and nodes[n["pathId"]]["type"] in ("shape", "vector_path")
            if "pathOffset" in n:
                assert isinstance(n["pathOffset"], (int, float)) and math.isfinite(n["pathOffset"]) and 0.0 <= n["pathOffset"] <= 1.0
            if "haloHex" in n:
                assert isinstance(n["haloHex"], str) and HEX_RE.match(n["haloHex"])
            if "haloPt" in n:
                assert isinstance(n["haloPt"], (int, float)) and math.isfinite(n["haloPt"]) and 0.0 < n["haloPt"] <= 10_000.0
            if "outlined" in n:
                assert isinstance(n["outlined"], bool)
            if "bioTypeset" in n:
                assert isinstance(n["bioTypeset"], bool)
            if "speciesMode" in n:
                assert isinstance(n["speciesMode"], str) and n["speciesMode"].lower() in VALID_SPECIES_MODES
        elif t == "shape":
            assert n["kind"] in VALID_SHAPE_KINDS, f"{path.name}: invalid shape kind {n['kind']!r} on {nid}"
            assert isinstance(n["strokePt"], (int, float)) and math.isfinite(n["strokePt"]) and 0.0 <= n["strokePt"] <= 10_000.0
            _validate_appearance(path.name, nid, n)
            visible_stroke = (n["stroke"] is not None and n["strokePt"] > 0) or bool(n.get("extraStrokes"))
            if n["kind"] == "line":
                assert visible_stroke, f"{path.name}: line shape {nid} has no visible stroke"
            else:
                assert (
                    n["fill"] is not None
                    or "fillGradient" in n
                    or "fillPattern" in n
                    or visible_stroke
                ), f"{path.name}: shape {nid} has no visible fill or stroke"
            if n["kind"] not in ("rect", "callout"):
                assert n["radiusMm"] == 0
            else:
                assert n["radiusMm"] <= min(n["widthMm"], n["heightMm"]) / 2.0 + 1e-6
            if "cornerRadiusMm" in n:
                assert isinstance(n["cornerRadiusMm"], (int, float)) and n["cornerRadiusMm"] >= 0
                if n["widthMm"] > 0 and n["heightMm"] > 0:
                    assert n["cornerRadiusMm"] <= min(n["widthMm"], n["heightMm"]) / 2.0 + 1e-6
            if "strokeDash" in n:
                assert n["strokeDash"] in ("solid", "dashed", "dotted")
            if "dash" in n:
                assert isinstance(n["dash"], list) and 1 <= len(n["dash"]) <= 64 and any(d > 0 for d in n["dash"])
            if "sides" in n:
                assert isinstance(n["sides"], int) and 3 <= n["sides"] <= 64
            if "innerRadiusRatio" in n:
                assert isinstance(n["innerRadiusRatio"], (int, float)) and 0.0 < n["innerRadiusRatio"] < 1.0
        elif t == "vector_path":
            _validate_anchors(path.name, nid, n["anchors"])
            assert isinstance(n["closed"], bool)
            if n["fill"] is not None:
                assert isinstance(n["fill"], str) and PAINT_RE.match(n["fill"])
            if n["stroke"] is not None:
                assert isinstance(n["stroke"], str) and PAINT_RE.match(n["stroke"])
            assert isinstance(n["strokePt"], (int, float)) and math.isfinite(n["strokePt"]) and 0.0 <= n["strokePt"] <= 10_000.0
            if "dash" in n:
                assert isinstance(n["dash"], list) and 1 <= len(n["dash"]) <= 64 and any(d > 0 for d in n["dash"])
            if "lineCap" in n:
                assert n["lineCap"] in VALID_LINE_CAPS
            if "lineJoin" in n:
                assert n["lineJoin"] in VALID_LINE_JOINS
            if "markerStart" in n:
                assert n["markerStart"] in VALID_STROKE_MARKERS
            if "markerEnd" in n:
                assert n["markerEnd"] in VALID_STROKE_MARKERS
            if "fillRule" in n:
                assert n["fillRule"] in VALID_FILL_RULES
            if "subpaths" in n:
                assert isinstance(n["subpaths"], list) and len(n["subpaths"]) <= 64
                for sp in n["subpaths"]:
                    assert isinstance(sp, dict) and set(sp.keys()) == {"anchors", "closed"}
                    assert isinstance(sp["closed"], bool)
                    _validate_anchors(path.name, nid, sp["anchors"])
            if "widthProfile" in n:
                wp = n["widthProfile"]
                assert isinstance(wp, list) and 2 <= len(wp) <= 128
                prev_t = -1.0
                for st in wp:
                    assert isinstance(st, dict) and set(st.keys()) == {"t", "leftMm", "rightMm"}
                    assert 0.0 <= st["t"] <= 1.0 and st["t"] >= prev_t and st["leftMm"] >= 0.0 and st["rightMm"] >= 0.0
                    prev_t = st["t"]
            if "nibAngleDeg" in n:
                assert isinstance(n["nibAngleDeg"], (int, float)) and math.isfinite(n["nibAngleDeg"]) and -180.0 <= n["nibAngleDeg"] <= 180.0
            _validate_appearance(path.name, nid, n)
            visible_stroke = (n["stroke"] is not None and n["strokePt"] > 0) or bool(n.get("extraStrokes"))
            assert (
                n["fill"] is not None
                or "fillGradient" in n
                or "fillPattern" in n
                or visible_stroke
            ), f"{path.name}: vector_path {nid} has no visible fill or stroke"
        elif t == "linked_panel":
            used_sources.add(n["sourceId"])
            assert n["widthMm"] > 0 and n["heightMm"] > 0, f"{path.name}: non-positive linked_panel dimensions on {nid}"
            if "cropRect" in n:
                _validate_norm_rect(path.name, nid, "cropRect", n["cropRect"])
            if "clipShape" in n:
                assert n["clipShape"] in VALID_CLIP_SHAPES
            if "clipRadiusMm" in n:
                assert isinstance(n["clipRadiusMm"], (int, float)) and math.isfinite(n["clipRadiusMm"]) and 0.0 <= n["clipRadiusMm"] <= 100_000.0
            if "zoomSource" in n:
                zs = n["zoomSource"]
                assert isinstance(zs, dict) and {"panelId", "rectNorm"} <= set(zs.keys()) <= {"panelId", "rectNorm", "showCalloutLines", "stroke", "strokePt"}
                assert zs["panelId"] in nodes and nodes[zs["panelId"]]["type"] == "linked_panel"
                _validate_norm_rect(path.name, nid, "zoomSource.rectNorm", zs["rectNorm"])
                if "strokePt" in zs:
                    assert isinstance(zs["strokePt"], (int, float)) and zs["strokePt"] > 0
        elif t == "group":
            if "clipChildId" in n:
                cc = n["clipChildId"]
                assert cc in n["children"] and nodes[cc]["type"] in ("shape", "vector_path")
            if "symbolRef" in n:
                assert n["symbolRef"] in symbol_ids, f"{path.name}: unknown symbolRef {n['symbolRef']} on {nid}"
            if "booleanOp" in n:
                assert n["booleanOp"] in VALID_BOOLEAN_OPS
            if "repeat" in n:
                rep = n["repeat"]
                assert isinstance(rep, dict) and rep.get("kind") in ("radial", "grid", "path")
                if rep["kind"] == "radial":
                    assert 2 <= rep["count"] <= 64 and rep["radiusMm"] >= 0
                elif rep["kind"] == "grid":
                    assert 1 <= rep["rows"] <= 32 and 1 <= rep["cols"] <= 32 and rep["rows"] * rep["cols"] <= 256
                else:
                    assert rep["pathId"] in nodes and nodes[rep["pathId"]]["type"] in ("shape", "vector_path") and 2 <= rep["count"] <= 64
        elif t == "scale_bar":
            pid = n["panelId"]
            assert pid in nodes and nodes[pid]["type"] == "linked_panel"
            assert parent_of[pid] == parent_of[nid], f"{path.name}: scale_bar {nid} panel {pid} not sibling"
            src = doc["provenance"][nodes[pid]["sourceId"]]
            media = src["history"][-1]["media"]
            assert media["mime"] == "image/png" and media["umPerPx"] and media["nativePx"]
            bar_w_mm = (n["lengthUm"] / media["umPerPx"]) * (nodes[pid]["widthMm"] / media["nativePx"][0])
            assert 0 < bar_w_mm < nodes[pid]["widthMm"] * 0.8, f"{path.name}: scale bar overflow {bar_w_mm} mm"

    # Attribution ledger checks
    assert set(doc["attribution"].keys()) == used_credits, f"{path.name}: unused or missing credits"
    for cid, cr in doc["attribution"].items():
        assert set(cr.keys()) == REQUIRED_CREDIT_KEYS
        assert cr["id"] == cid and cid in hero_catalog
        hero = hero_catalog[cid]
        spdx_res = normalize_spdx(cr["spdx"])
        assert spdx_res is not None, f"{path.name}: disallowed SPDX {cr['spdx']}"
        assert cr["zero_attribution_eligible"] == spdx_res[1]
        assert cr["sha256_raw"] == hero["sha256_raw"] and cr["sha256_norm"] == hero["sha256_norm"]
        assert HASH_RE.match(cr["sha256_verbatim"])
        if not (cr["source"] == "figsmith_studio" and cid == "fs_studio_protein_nanopore"):
            assert check_trademark(cid, cr["title"], cr["author"]) is None
        assert len(cr["modifications_history"]) >= 1
        assert cr["tags"] == sorted(set(cr["tags"]))
        if cr["spdx"].startswith("CC-BY"):
            assert LICENSE_URLS[cr["spdx"]] in cr["notice"], f"{path.name}: missing CC-BY license URL in notice"

    if idx_meta["zeroAttributionEligible"]:
        for cid, cr in doc["attribution"].items():
            assert cr["zero_attribution_eligible"], f"{path.name}: Zero-Attribution template contains {cid} ({cr['spdx']})"

    # Provenance checks
    assert set(doc["provenance"].keys()) == used_sources, f"{path.name}: unused or missing provenance sources"
    for sid, src in doc["provenance"].items():
        assert set(src.keys()) == {"selector", "render", "history"}
        sel = src["selector"]
        ren = src["render"]
        assert {"app", "file", "kind", "key"} <= set(sel.keys()) <= {"app", "file", "kind", "key", "artifactId"}
        assert set(ren.keys()) == {"preset", "widthMm", "heightMm", "dpi", "format"}
        assert isinstance(sel["app"], str) and APP_SLUG_RE.match(sel["app"]), f"{path.name}: invalid app slug {sel['app']!r}"
        assert sel["kind"] in SELECTOR_KIND_FORMATS, f"{path.name}: invalid selector kind {sel['kind']!r}"
        if sel["app"] in BUILTIN_APP_KINDS:
            assert sel["kind"] in BUILTIN_APP_KINDS[sel["app"]], f"{path.name}: disallowed ({sel['app']}, {sel['kind']})"
        assert ren["format"] in SELECTOR_KIND_FORMATS[sel["kind"]], f"{path.name}: disallowed format {ren['format']} for {sel['kind']}"
        assert REL_FILE_RE.match(sel["file"]), f"{path.name}: unsafe selector.file {sel['file']}"
        assert len(src["history"]) >= 1
        for ev in src["history"]:
            assert set(ev.keys()) == {
                "sourceSha256", "rawInputSha256s", "reproScriptSha256",
                "appVersion", "modality", "audit", "media",
            }
            assert HASH_RE.match(ev["sourceSha256"])
            if ev["audit"] is not None:
                assert isinstance(ev["audit"], list)
                for uf in ev["audit"]:
                    assert isinstance(uf, dict) and set(uf.keys()) == {"code", "severity"}
                    assert ID_RE.match(uf["code"]) and uf["severity"] in ("error", "warning")
            m = ev["media"]
            assert set(m.keys()) == {"mime", "sha256", "bytes", "nativePx", "umPerPx", "embeddedBarVerified"}
            assert HASH_RE.match(m["sha256"])
            if ren["format"] == "png":
                assert m["mime"] == "image/png" and isinstance(m["nativePx"], list) and len(m["nativePx"]) == 2
            elif ren["format"] == "svg":
                assert m["mime"] == "image/svg+xml"
            else:
                assert m["mime"] == "application/json" and m["nativePx"] is None and m["umPerPx"] is None

    return {
        "file": idx_meta["file"],
        "preset": preset,
        "nodes": len(nodes),
        "icons": sum(1 for n in nodes.values() if n["type"] == "icon"),
        "credits": len(doc["attribution"]),
        "zeroAttr": idx_meta["zeroAttributionEligible"],
    }


def audit_one_cli(audit_bin: str, repo_root: Path, rel_file: str) -> Tuple[str, Dict[str, Any]]:
    abs_path = TEMPLATES_DIR / rel_file
    proc = subprocess.run(
        [audit_bin, "audit", str(abs_path), "--json"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    if proc.returncode not in (0, 4):
        raise RuntimeError(
            f"figsmith audit crashed for {rel_file} (rc={proc.returncode}): {proc.stderr.strip()}"
        )
    return rel_file, json.loads(proc.stdout)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate all 95 curated .figsmith templates")
    parser.add_argument(
        "--audit-bin",
        default=None,
        help="Optional path to `figsmith` CLI binary; when supplied, runs strict `figsmith audit --json` across all 95 templates and requires 0 errors, 0 warnings, and non-null pass status.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=min(8, os.cpu_count() or 4),
        help="Parallel workers for --audit-bin runs.",
    )
    args = parser.parse_args(argv)

    hero_catalog = load_hero_manifest()
    index_path = TEMPLATES_DIR / "index.json"
    idx = parse_no_duplicate_keys(index_path.read_text(encoding="utf-8"))
    expected_total = 95
    assert idx["totalTemplates"] == expected_total, f"Expected {expected_total} templates, got {idx['totalTemplates']}"
    assert len(idx["templates"]) == expected_total, f"Expected {expected_total} template entries, got {len(idx['templates'])}"

    mode_counts: Dict[str, int] = {}
    for entry in idx["templates"]:
        mode_counts[entry["mode"]] = mode_counts.get(entry["mode"], 0) + 1
    assert idx.get("byMode") == dict(sorted(mode_counts.items())), (
        f"index.json byMode mismatch: {idx.get('byMode')} != {dict(sorted(mode_counts.items()))}"
    )

    results = []
    for entry in idx["templates"]:
        p = TEMPLATES_DIR / entry["file"]
        assert p.exists(), f"Missing template {p}"
        results.append(validate_one(p, hero_catalog, entry))

    total_icons = sum(r["icons"] for r in results)
    total_nodes = sum(r["nodes"] for r in results)
    za_count = sum(1 for r in results if r["zeroAttr"])
    assert idx.get("zeroAttributionTemplateCount") == za_count, (
        f"index.json zeroAttributionTemplateCount {idx.get('zeroAttributionTemplateCount')} != {za_count}"
    )

    audit_summary = ""
    if args.audit_bin:
        repo_root = TEMPLATES_DIR.parents[1]
        failures: List[str] = []
        rel_files = [entry["file"] for entry in idx["templates"]]
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
            for rel_file, report in ex.map(lambda rf: audit_one_cli(args.audit_bin, repo_root, rf), rel_files):
                status = report.get("status")
                score = report.get("score")
                n_err = len(report.get("errors", []))
                n_warn = len(report.get("warnings", []))
                if status != "pass" or score is None or n_err > 0 or n_warn > 0:
                    failures.append(
                        f"{rel_file}: status={status} score={score} errors={n_err} warnings={n_warn}"
                    )
        if failures:
            print("STRICT FIGSMITH AUDIT FAILED:", file=sys.stderr)
            for line in failures:
                print(f"  - {line}", file=sys.stderr)
            return 1
        audit_summary = f" | strict_audit={len(rel_files)}/{expected_total} PASS (0E/0W)"

    print(
        f"VALIDATED {len(results)}/{expected_total} templates PASS | "
        f"total_nodes={total_nodes} | total_icon_placements={total_icons} | "
        f"zero_attribution_templates={za_count} | 0 schema/icon/license errors!{audit_summary}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
