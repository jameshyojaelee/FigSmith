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
REL_FILE_RE = re.compile(r"^(?!/)(?!.*(?:^|/)\.{1,2}(?:/|$))(?!.*//)(?!.*/$)[^:\\\x00]+$")

REQUIRED_DOC_KEYS = frozenset({
    "schemaVersion", "documentId", "title", "journalPreset", "artboard",
    "theme", "layers", "nodes", "attribution", "provenance", "captionPanelRefs",
})
OPTIONAL_DOC_KEYS = frozenset({"motion"})
BASE_KEYS = frozenset({"id", "name", "visible", "locked", "opacity", "creditIds"})
POSE_KEYS = frozenset({"originMm", "rotationDeg", "scale"})
POSE_OPT_KEYS = frozenset({"flipX", "flipY", "shadow"})

NODE_SCHEMAS: Dict[str, Set[str]] = {
    "icon": set(BASE_KEYS | POSE_KEYS | {"type", "iconId", "widthMm", "style", "overrides"}),
    "parametric_membrane": set(BASE_KEYS | POSE_KEYS | {"type", "spine", "thicknessMm", "headRadiusMm", "spacingMm", "head", "tail", "docks"}),
    "parametric_dna": set(BASE_KEYS | POSE_KEYS | {"type", "spine", "pitchMm", "amplitudeMm", "phaseDeg", "bpPerTurn", "rungs", "strands"}),
    "data_plot": set(BASE_KEYS | POSE_KEYS | {"type", "widthMm", "heightMm", "plotKind", "series"}),
    "microplate": set(BASE_KEYS | POSE_KEYS | {"type", "format", "widthMm", "wells", "sourceId"}),
    "labware": set(BASE_KEYS | POSE_KEYS | {"type", "kind", "widthMm", "heightMm", "fraction", "liquid"}),
    "connector": set(BASE_KEYS | {"type", "from", "to", "kind", "route", "stroke", "strokePt"}),
    "text": set(BASE_KEYS | POSE_KEYS | {"type", "runs", "fontPt", "align"}),
    "shape": set(BASE_KEYS | POSE_KEYS | {"type", "kind", "widthMm", "heightMm", "radiusMm", "fill", "stroke", "strokePt"}),
    "linked_panel": set(BASE_KEYS | POSE_KEYS | {"type", "sourceId", "widthMm", "heightMm"}),
    "group": set(BASE_KEYS | POSE_KEYS | {"type", "children", "panel"}),
    "scale_bar": set(BASE_KEYS | {"type", "panelId", "lengthUm", "unit", "corner", "insetMm", "ink", "strokePt", "fontPt"}),
}

OPTIONAL_NODE_KEYS: Dict[str, Set[str]] = {
    "icon": set(POSE_OPT_KEYS | {"tintHex", "tintAmount"}),
    "parametric_membrane": set(POSE_OPT_KEYS),
    "parametric_dna": set(POSE_OPT_KEYS),
    "data_plot": set(POSE_OPT_KEYS | {
        "title", "xLabel", "yLabel", "showIndividuals", "showLegend", "showTrend",
        "xRange", "yRange", "referenceLines", "sourceFile", "sourceSha256", "fontSizePt",
    }),
    "microplate": set(POSE_OPT_KEYS | {"colorEncoding", "colorRamp", "showColorbar", "units"}),
    "labware": set(POSE_OPT_KEYS),
    "connector": {"bendMm", "badge"},
    "text": set(POSE_OPT_KEYS),
    "shape": set(POSE_OPT_KEYS | {"strokeDash"}),
    "linked_panel": set(POSE_OPT_KEYS),
    "group": set(POSE_OPT_KEYS),
    "scale_bar": set(),
}

REQUIRED_CREDIT_KEYS = frozenset({
    "id", "title", "source", "source_url", "author", "spdx", "zero_attribution_eligible",
    "normalization_tier", "sha256_raw", "sha256_norm", "sha256_verbatim",
    "modifications_history", "tags", "viewBox", "ports", "notice",
})

ALLOWED_APP_KIND = {
    ("pstash", "map"): {"svg"},
    ("flowcyto", "gate"): {"svg"},
    ("sigcurve", "plot"): {"svg"},
    ("sigcurve", "plate"): {"plate"},
    ("pixelogy", "panel"): {"png", "svg"},
    ("local", "image"): {"png"},
}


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

    is_showcase_v2 = idx_meta["file"].startswith("showcase_v2/")
    # Exact canonical byte-for-byte check (§1) on V1 canonical starters, Editorial V2, V3 Figures, & V4 Fusion; SHA-256 integrity on all 95
    if not is_showcase_v2:
        re_encoded = to_canonical_bytes(doc)
        assert raw_bytes == re_encoded, f"{path.name}: not canonical sorted-key UTF-8 JSON"
    assert hashlib.sha256(raw_bytes).hexdigest() == idx_meta["sha256"], f"{path.name}: index SHA-256 mismatch"
    if "style" in idx_meta and idx_meta["style"] is not None:
        assert idx_meta["style"] in ("studio", "editorial"), (
            f"{path.name}: invalid index style {idx_meta['style']!r} (must be 'studio' or 'editorial')"
        )

    # Top-level closed keys (optional "motion" allowed by FigSmith Motion Studio V1)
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
    assert set(ab.keys()) == {"unit", "widthMm", "heightMm", "bleedMm", "backgroundHex"}
    assert ab["unit"] == "mm"
    assert abs(ab["widthMm"] - spec["widthMm"]) < 1e-3, f"{path.name}: widthMm {ab['widthMm']} != {spec['widthMm']}"
    assert 0 < ab["heightMm"] <= spec["maxHeightMm"]
    assert ab["bleedMm"] >= 0
    assert ab["backgroundHex"] in ("#FFFFFF", "#0F172A")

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
        if is_showcase_v2:
            assert len(doc["captionPanelRefs"]) == len(panel_letters) and set(doc["captionPanelRefs"]) == set(panel_letters), (
                f"{path.name}: captionPanelRefs {doc['captionPanelRefs']} != set({panel_letters})"
            )
        else:
            assert doc["captionPanelRefs"] == panel_letters, f"{path.name}: captionPanelRefs {doc['captionPanelRefs']} != {panel_letters}"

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
        assert 0 <= n["opacity"] <= 1
        assert n["creditIds"] == sorted(set(n["creditIds"]))
        used_credits.update(n["creditIds"])

        if "scale" in n:
            assert n["scale"] > 0 and -180 <= n["rotationDeg"] < 180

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
            seg0 = n["spine"]["segments"][0]
            span = ((seg0["end"][0] - n["spine"]["start"][0]) ** 2 + (seg0["end"][1] - n["spine"]["start"][1]) ** 2) ** 0.5
            docked_ids = set()
            intervals = []
            for dk in n["docks"]:
                assert set(dk.keys()) == {"iconId", "t", "gapMm", "side"}
                ref_nid = dk["iconId"]
                assert ref_nid not in docked_ids, f"{path.name}: duplicate dock for {ref_nid}"
                docked_ids.add(ref_nid)
                assert ref_nid in nodes and nodes[ref_nid]["type"] == "icon", f"{path.name}: dock {ref_nid} not icon node"
                assert parent_of[ref_nid] == parent_of[nid], f"{path.name}: dock {ref_nid} not sibling of {nid}"
                hero_ic = hero_catalog[nodes[ref_nid]["iconId"]]
                if not is_showcase_v2:
                    port_names = {p["name"] for p in hero_ic.get("anchor_ports", [])}
                    assert "membrane_mid" in port_names, f"{path.name}: docked icon {hero_ic['id']} lacks membrane_mid port"
                assert 0 <= dk["t"] <= 1 and 0.1 <= dk["gapMm"] <= 20 and dk["side"] in ("left", "right")
                c = dk["t"] * span
                a, b_end = c - dk["gapMm"] / 2.0, c + dk["gapMm"] / 2.0
                assert a >= 0 and b_end <= span, f"{path.name}: dock gap out of range on {nid}"
                intervals.append((a, b_end))
            intervals.sort()
            for (a1, b1), (a2, b2) in zip(intervals, intervals[1:]):
                assert b1 < a2, f"{path.name}: overlapping dock gaps on {nid}"
        elif t == "parametric_dna":
            assert n["spine"]["closed"] is False
            assert n["phaseDeg"] == 130 and n["bpPerTurn"] == 10.5
            assert 1 <= n["pitchMm"] <= 40 and 0.1 <= n["amplitudeMm"] <= 10
            assert len(n["strands"]) == 2 and all(PAINT_RE.match(s) for s in n["strands"])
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
                assert isinstance(s["id"], str) and s["id"].strip() and len(s["id"]) <= 128 and not any(ord(c) < 32 or ord(c) == 127 for c in s["id"])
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
                        assert isinstance(pt["size"], (int, float)) and math.isfinite(pt["size"]) and pt["size"] > 0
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
                assert HEX_RE.match(cr_ramp["low"]) and HEX_RE.match(cr_ramp["high"])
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
            assert n["route"] in ("straight", "orthogonal", "curve")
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
                assert ep["port"] in valid_ports, f"{path.name}: invalid port {ep['port']} on {ep['nodeId']}"
        elif t == "text":
            assert n["fontPt"] >= spec["minFontPt"], f"{path.name}: {nid} fontPt {n['fontPt']} < {spec['minFontPt']}"
            assert len(n["runs"]) >= 1
            for r in n["runs"]:
                assert set(r.keys()) == {"text", "bold", "italic", "baseline", "ink"}
                assert len(r["text"]) >= 1 and r["baseline"] in ("normal", "sub", "super") and PAINT_RE.match(r["ink"])
        elif t == "shape":
            assert n["kind"] in ("rect", "ellipse", "line")
            assert n["fill"] is not None or n["stroke"] is not None
            if n["kind"] != "rect":
                assert n["radiusMm"] == 0
            else:
                assert n["radiusMm"] <= min(n["widthMm"], n["heightMm"]) / 2.0 + 1e-6
            if "strokeDash" in n:
                assert n["strokeDash"] in ("solid", "dashed", "dotted")
        elif t == "linked_panel":
            used_sources.add(n["sourceId"])
            assert n["widthMm"] > 0 and n["heightMm"] > 0, f"{path.name}: non-positive linked_panel dimensions on {nid}"
            if "tintHex" in n:
                assert TINT_HEX_RE.match(n["tintHex"]), f"{path.name}: invalid tintHex on {nid}"
            if "tintAmount" in n:
                assert 0 <= n["tintAmount"] <= 0.25, f"{path.name}: invalid tintAmount on {nid}"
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
        assert set(sel.keys()) == {"app", "file", "kind", "key"}
        assert set(ren.keys()) == {"preset", "widthMm", "heightMm", "dpi", "format"}
        assert (sel["app"], sel["kind"]) in ALLOWED_APP_KIND
        assert ren["format"] in ALLOWED_APP_KIND[(sel["app"], sel["kind"])]
        assert REL_FILE_RE.match(sel["file"]), f"{path.name}: unsafe selector.file {sel['file']}"
        assert len(src["history"]) >= 1
        for ev in src["history"]:
            assert set(ev.keys()) == {
                "sourceSha256", "rawInputSha256s", "reproScriptSha256",
                "appVersion", "modality", "audit", "media",
            }
            assert HASH_RE.match(ev["sourceSha256"])
            m = ev["media"]
            assert set(m.keys()) == {"mime", "sha256", "bytes", "nativePx", "umPerPx", "embeddedBarVerified"}
            assert HASH_RE.match(m["sha256"])
            if ren["format"] == "png":
                assert m["mime"] == "image/png" and isinstance(m["nativePx"], list) and len(m["nativePx"]) == 2
            else:
                assert m["nativePx"] is None and m["umPerPx"] is None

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
