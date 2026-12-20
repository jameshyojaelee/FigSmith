#!/usr/bin/env python3
"""Generate 30 curated, publication-grade V1.0 starter `.figsmith` templates in `corpus/templates/`
strictly conforming to `docs/SCENE_SCHEMA_V1.md` and referencing ONLY verified icon IDs present in
`corpus/packs/pack-core-hero.fspack`.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import subprocess
import tarfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path("/Users/hyojaelee/Projects/FigSmith")
HERO_PACK = REPO_ROOT / "corpus" / "packs" / "pack-core-hero.fspack"
TEMPLATES_DIR = REPO_ROOT / "corpus" / "templates"

# Authoritative JournalSpec registry (docs/SCENE_SCHEMA_V1.md §2)
JOURNAL_SPECS: Dict[str, Dict[str, Any]] = {
    "nature-1col": {"widthMm": 89, "maxHeightMm": 247, "safeHeightMm": 170, "minFontPt": 5, "bodyPt": 7, "labelPt": 8, "labelCase": "lower", "targetDpi": 600},
    "nature-2col": {"widthMm": 183, "maxHeightMm": 247, "safeHeightMm": 170, "minFontPt": 5, "bodyPt": 7, "labelPt": 8, "labelCase": "lower", "targetDpi": 600},
    "science-1col": {"widthMm": 57, "maxHeightMm": 225, "safeHeightMm": 220, "minFontPt": 5, "bodyPt": 7, "labelPt": 9, "labelCase": "upper", "targetDpi": 600},
    "science-compact-1col": {"widthMm": 55, "maxHeightMm": 225, "safeHeightMm": 220, "minFontPt": 5, "bodyPt": 7, "labelPt": 9, "labelCase": "upper", "targetDpi": 600},
    "science-2col": {"widthMm": 121, "maxHeightMm": 225, "safeHeightMm": 220, "minFontPt": 5, "bodyPt": 7, "labelPt": 9, "labelCase": "upper", "targetDpi": 600},
    "science-3col": {"widthMm": 184, "maxHeightMm": 225, "safeHeightMm": 220, "minFontPt": 5, "bodyPt": 7, "labelPt": 9, "labelCase": "upper", "targetDpi": 600},
    "cell-1col": {"widthMm": 85, "maxHeightMm": 234, "safeHeightMm": 200, "minFontPt": 6, "bodyPt": 7, "labelPt": 12, "labelCase": "upper", "targetDpi": 600},
    "cell-2col": {"widthMm": 174, "maxHeightMm": 234, "safeHeightMm": 200, "minFontPt": 6, "bodyPt": 7, "labelPt": 12, "labelCase": "upper", "targetDpi": 600},
    "cell-graphical-abstract": {"widthMm": 101.6, "maxHeightMm": 101.6, "safeHeightMm": 101.6, "minFontPt": 6, "bodyPt": 7, "labelPt": 12, "labelCase": "upper", "targetDpi": 300},
    "elsevier-graphical-abstract": {"widthMm": 112.437, "maxHeightMm": 44.958, "safeHeightMm": 44.958, "minFontPt": 6, "bodyPt": 7, "labelPt": 10, "labelCase": "upper", "targetDpi": 300},
    "pnas": {"widthMm": 178, "maxHeightMm": 225, "safeHeightMm": 225, "minFontPt": 6, "bodyPt": 8, "labelPt": 10, "labelCase": "upper", "targetDpi": 600},
    "elife": {"widthMm": 180, "maxHeightMm": 200, "safeHeightMm": 200, "minFontPt": 6, "bodyPt": 7, "labelPt": 10, "labelCase": "upper", "targetDpi": 600},
    "plos-pace": {"widthMm": 132.1, "maxHeightMm": 222.3, "safeHeightMm": 222.3, "minFontPt": 8, "bodyPt": 10, "labelPt": 10, "labelCase": "upper", "targetDpi": 300},
    "nih-r01": {"widthMm": 190.5, "maxHeightMm": 254, "safeHeightMm": 254, "minFontPt": 6, "bodyPt": 9, "labelPt": 10, "labelCase": "upper", "targetDpi": 300},
    "biorxiv": {"widthMm": 180, "maxHeightMm": 230, "safeHeightMm": 230, "minFontPt": 6, "bodyPt": 7, "labelPt": 9, "labelCase": "lower", "targetDpi": 600},
    "poster-48x36": {"widthMm": 1219.2, "maxHeightMm": 914.4, "safeHeightMm": 914.4, "minFontPt": 18, "bodyPt": 30, "labelPt": 36, "labelCase": "upper", "targetDpi": 300},
}

# Authoritative Palette Registry (docs/SCENE_SCHEMA_V1.md §2)
PALETTES: Dict[str, Dict[str, Any]] = {
    "editorial": {"paletteId": "editorial", "slots": ["#47A3B8", "#5B8CD6", "#E06A65", "#E89C52", "#5EB386", "#8B7ACC"], "stroke": "#233044"},
    "classic": {"paletteId": "classic", "slots": ["#67B7D1", "#87CFA4", "#E98B89", "#F2BE68", "#A694D6", "#D778A1"], "stroke": "#233044"},
    "nature-pastel": {"paletteId": "nature-pastel", "slots": ["#6BA3BE", "#E58E73", "#88B992", "#9A8CC4", "#E6C27A", "#D48CA4"], "stroke": "#233044"},
    "cell-vibrant": {"paletteId": "cell-vibrant", "slots": ["#0077BB", "#EE7733", "#009988", "#CC3311", "#663399", "#33BBEE"], "stroke": "#172033"},
    "okabe-ito": {"paletteId": "okabe-ito", "slots": ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"], "stroke": "#111827"},
    "monochrome": {"paletteId": "monochrome", "slots": ["#475569", "#64748B", "#94A3B8", "#CBD5E1", "#334155", "#E2E8F0"], "stroke": "#111827"},
    "dark-presentation": {"paletteId": "dark-presentation", "slots": ["#60C1D6", "#78AAF0", "#F0827D", "#F4B06A", "#73CB9D", "#A899E6"], "stroke": "#E2E8F0"},
}

LICENSE_URLS: Dict[str, str] = {
    "US-Gov-PD": "https://bioart.niaid.nih.gov/terms",
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "PDM-1.0": "https://creativecommons.org/publicdomain/mark/1.0/",
    "MIT": "https://opensource.org/licenses/MIT",
    "BSD-2-Clause": "https://opensource.org/licenses/BSD-2-Clause",
    "BSD-3-Clause": "https://opensource.org/licenses/BSD-3-Clause",
    "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
}

# Numeric precision keys (docs/SCENE_SCHEMA_V1.md §1: mm/pt/deg <= 3 places, others <= 6)
THREE_DEC_KEYS = frozenset({
    "widthMm", "heightMm", "bleedMm", "x", "y", "w", "h", "originMm", "rotationDeg",
    "start", "c1", "c2", "end", "thicknessMm", "headRadiusMm", "spacingMm", "gapMm",
    "pitchMm", "amplitudeMm", "phaseDeg", "strokePt", "fontPt", "radiusMm", "labelPt",
    "offsetMm", "insetMm",
})


def round_fixed(val: float, places: int) -> Any:
    if isinstance(val, bool) or isinstance(val, int):
        return val
    if not math.isfinite(val):
        raise ValueError(f"Non-finite number: {val}")
    q = Decimal(10) ** -places
    d = Decimal(str(val)).quantize(q, rounding=ROUND_HALF_UP)
    if d == 0:
        return 0
    if d == d.to_integral_value():
        return int(d)
    # Normalize without scientific notation
    s = format(d.normalize(), "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return Decimal(s)


def encode_string(s: str) -> str:
    out = ['"']
    for ch in s:
        o = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif o == 0x08:
            out.append("\\b")
        elif o == 0x09:
            out.append("\\t")
        elif o == 0x0A:
            out.append("\\n")
        elif o == 0x0C:
            out.append("\\f")
        elif o == 0x0D:
            out.append("\\r")
        elif o < 0x20:
            out.append(f"\\u{o:04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def encode_canonical_json(obj: Any, indent: int = 0, key_ctx: Optional[str] = None) -> str:
    """Exact docs/SCENE_SCHEMA_V1.md §1 canonical JSON serializer."""
    sp = "  " * indent
    sp_in = "  " * (indent + 1)
    if obj is None:
        return "null"
    if isinstance(obj, bool):
        return "true" if obj else "false"
    if isinstance(obj, int):
        return str(obj)
    if isinstance(obj, (float, Decimal)):
        places = 3 if key_ctx in THREE_DEC_KEYS else 6
        rv = round_fixed(float(obj), places)
        if isinstance(rv, int):
            return str(rv)
        s = format(rv, "f")
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return "0" if s in ("-0", "") else s
    if isinstance(obj, str):
        return encode_string(obj)
    if isinstance(obj, list):
        if not obj:
            return "[]"
        lines = [f"{sp_in}{encode_canonical_json(v, indent + 1, key_ctx=key_ctx)}" for v in obj]
        return "[\n" + ",\n".join(lines) + f"\n{sp}]"
    if isinstance(obj, dict):
        if not obj:
            return "{}"
        keys_sorted = sorted(obj.keys(), key=lambda k: k.encode("utf-8"))
        lines = [
            f"{sp_in}{encode_string(k)}: {encode_canonical_json(obj[k], indent + 1, key_ctx=k)}"
            for k in keys_sorted
        ]
        return "{\n" + ",\n".join(lines) + f"\n{sp}}}"
    raise TypeError(f"Unsupported type: {type(obj)}")


def to_canonical_bytes(doc: Dict[str, Any]) -> bytes:
    return (encode_canonical_json(doc, 0) + "\n").encode("utf-8")


def det_sha256(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def load_hero_catalog() -> Dict[str, Dict[str, Any]]:
    raw = subprocess.run(
        ["zstd", "-d", "-c", str(HERO_PACK)],
        check=True,
        capture_output=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as tf:
        manifest = json.loads(tf.extractfile("manifest.v1.json").read().decode("utf-8"))
    return {ic["id"]: ic for ic in manifest["icons"]}


def credit_from_hero(ic: Dict[str, Any]) -> Dict[str, Any]:
    spdx = ic["spdx"]
    lic_url = LICENSE_URLS[spdx]
    notice = f"{ic['title']} by {ic['author']} ({spdx}, {lic_url})"
    sem = ic.get("semantics") or {}
    tags = sorted(set((sem.get("ontology_ids") or []) + (sem.get("synonyms") or [])))[:24]
    ports = [
        {
            "name": p["name"],
            "x": round(float(p["x"]), 3),
            "y": round(float(p["y"]), 3),
        }
        for p in (ic.get("anchor_ports") or [])
    ]
    return {
        "author": ic["author"],
        "id": ic["id"],
        "modifications_history": list(ic["modifications_history"]),
        "normalization_tier": ic["tier"],
        "notice": notice,
        "ports": ports,
        "sha256_norm": ic["sha256_norm"],
        "sha256_raw": ic["sha256_raw"],
        "sha256_verbatim": ic["sha256_norm"],
        "source": ic["source"],
        "source_url": ic["source_url"],
        "spdx": spdx,
        "tags": tags,
        "title": ic["title"],
        "viewBox": [round(float(ic["viewbox_width"]), 3), round(float(ic["viewbox_height"]), 3)],
        "zero_attribution_eligible": bool(ic["zero_attribution_eligible"]),
    }


class SceneBuilder:
    def __init__(
        self,
        catalog: Dict[str, Dict[str, Any]],
        document_id: str,
        title: str,
        preset: str,
        height_mm: float,
        palette: str = "editorial",
        background_hex: str = "#FFFFFF",
        caption_panel_refs: Optional[List[str]] = None,
    ) -> None:
        self.catalog = catalog
        self.spec = JOURNAL_SPECS[preset]
        self.preset = preset
        self.width_mm = float(self.spec["widthMm"])
        self.height_mm = float(height_mm)
        assert self.height_mm <= self.spec["maxHeightMm"], f"{document_id} exceeds maxHeightMm"
        self.document_id = document_id
        self.title = title
        self.theme = dict(PALETTES[palette])
        self.background_hex = background_hex
        self.caption_panel_refs = caption_panel_refs
        self.layers: List[Dict[str, Any]] = []
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.attribution: Dict[str, Dict[str, Any]] = {}
        self.provenance: Dict[str, Dict[str, Any]] = {}

    def add_layer(self, layer_id: str, name: str) -> str:
        self.layers.append({
            "id": layer_id,
            "locked": False,
            "name": name,
            "roots": [],
            "visible": True,
        })
        return layer_id

    def _register(self, node: Dict[str, Any], layer_id: Optional[str]) -> str:
        nid = node["id"]
        assert nid not in self.nodes, f"Duplicate node id {nid}"
        self.nodes[nid] = node
        if layer_id is not None:
            for lyr in self.layers:
                if lyr["id"] == layer_id:
                    lyr["roots"].append(nid)
                    return nid
            raise KeyError(f"Unknown layer {layer_id}")
        return nid

    def _base(self, nid: str, name: str, credit_ids: Optional[List[str]] = None, opacity: float = 1) -> Dict[str, Any]:
        return {
            "creditIds": sorted(set(credit_ids or [])),
            "id": nid,
            "locked": False,
            "name": name,
            "opacity": opacity,
            "visible": True,
        }

    def add_icon(
        self,
        nid: str,
        icon_id: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        layer_id: Optional[str] = None,
        name: Optional[str] = None,
        rotation_deg: float = 0,
        style: str = "studio",
    ) -> str:
        assert icon_id in self.catalog, f"Icon ID not in pack-core-hero: {icon_id}"
        ic = self.catalog[icon_id]
        if icon_id not in self.attribution:
            self.attribution[icon_id] = credit_from_hero(ic)
        # docs/SCENE_SCHEMA_V1.md §4: require silhouette_iou >= 0.94 for harmonized studio rendition;
        # otherwise fall back cleanly to sanitized "original" style.
        effective_style = (
            "original"
            if (style == "studio" and float(ic.get("silhouette_iou", 1.0)) < 0.94 and ic.get("tier") != "PreserveVerbatimSanitized")
            else style
        )
        node = {
            **self._base(nid, name or ic["title"], [icon_id]),
            "iconId": icon_id,
            "originMm": [origin_mm[0], origin_mm[1]],
            "overrides": {},
            "rotationDeg": rotation_deg,
            "scale": 1,
            "style": effective_style,
            "type": "icon",
            "widthMm": width_mm,
        }
        return self._register(node, layer_id)

    def add_text(
        self,
        nid: str,
        text: str,
        origin_mm: Tuple[float, float],
        font_pt: Optional[float] = None,
        layer_id: Optional[str] = None,
        bold: bool = False,
        italic: bool = False,
        ink: str = "stroke",
        align: str = "left",
        runs: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        pt = font_pt if font_pt is not None else float(self.spec["bodyPt"])
        assert pt >= float(self.spec["minFontPt"]), f"{nid} fontPt {pt} < minFontPt {self.spec['minFontPt']}"
        final_runs = runs if runs is not None else [
            {"baseline": "normal", "bold": bold, "ink": ink, "italic": italic, "text": text}
        ]
        node = {
            **self._base(nid, f"Label: {text[:24]}"),
            "align": align,
            "fontPt": pt,
            "originMm": [origin_mm[0], origin_mm[1]],
            "rotationDeg": 0,
            "runs": final_runs,
            "scale": 1,
            "type": "text",
        }
        return self._register(node, layer_id)

    def add_shape(
        self,
        nid: str,
        kind: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        height_mm: float,
        layer_id: Optional[str] = None,
        name: str = "Shape",
        radius_mm: float = 0,
        fill: Optional[str] = None,
        stroke: Optional[str] = "stroke",
        stroke_pt: float = 0.75,
        opacity: float = 1,
    ) -> str:
        node = {
            **self._base(nid, name, opacity=opacity),
            "fill": fill,
            "heightMm": height_mm,
            "kind": kind,
            "originMm": [origin_mm[0], origin_mm[1]],
            "radiusMm": radius_mm if kind == "rect" else 0,
            "rotationDeg": 0,
            "scale": 1,
            "stroke": stroke,
            "strokePt": stroke_pt,
            "type": "shape",
            "widthMm": width_mm,
        }
        return self._register(node, layer_id)

    def add_membrane(
        self,
        nid: str,
        origin_mm: Tuple[float, float],
        span_x: float,
        curve_y: float = 0.0,
        layer_id: Optional[str] = None,
        name: str = "Lipid Bilayer",
        docks: Optional[List[Dict[str, Any]]] = None,
        head: str = "slot1",
        tail: str = "slot4",
        thickness_mm: float = 3.6,
        head_radius_mm: float = 0.55,
        spacing_mm: float = 1.35,
    ) -> str:
        spine = {
            "closed": False,
            "segments": [
                {
                    "c1": [round(span_x * 0.33, 3), round(curve_y, 3)],
                    "c2": [round(span_x * 0.67, 3), round(curve_y, 3)],
                    "end": [round(span_x, 3), 0],
                }
            ],
            "start": [0, 0],
        }
        node = {
            **self._base(nid, name),
            "docks": docks or [],
            "head": head,
            "headRadiusMm": head_radius_mm,
            "originMm": [origin_mm[0], origin_mm[1]],
            "rotationDeg": 0,
            "scale": 1,
            "spacingMm": spacing_mm,
            "spine": spine,
            "tail": tail,
            "thicknessMm": thickness_mm,
            "type": "parametric_membrane",
        }
        return self._register(node, layer_id)

    def add_dna(
        self,
        nid: str,
        origin_mm: Tuple[float, float],
        span_x: float,
        layer_id: Optional[str] = None,
        name: str = "B-DNA Double Helix",
        pitch_mm: float = 10.0,
        amplitude_mm: float = 2.4,
        strands: Tuple[str, str] = ("slot1", "slot2"),
    ) -> str:
        spine = {
            "closed": False,
            "segments": [
                {
                    "c1": [round(span_x * 0.33, 3), 0],
                    "c2": [round(span_x * 0.67, 3), 0],
                    "end": [round(span_x, 3), 0],
                }
            ],
            "start": [0, 0],
        }
        node = {
            **self._base(nid, name),
            "amplitudeMm": amplitude_mm,
            "bpPerTurn": 10.5,
            "originMm": [origin_mm[0], origin_mm[1]],
            "phaseDeg": 130,
            "pitchMm": pitch_mm,
            "rotationDeg": 0,
            "rungs": True,
            "scale": 1,
            "spine": spine,
            "strands": [strands[0], strands[1]],
            "type": "parametric_dna",
        }
        return self._register(node, layer_id)

    def add_connector(
        self,
        nid: str,
        from_node: str,
        from_port: str,
        to_node: str,
        to_port: str,
        kind: str = "activation",
        route: str = "straight",
        stroke: str = "stroke",
        stroke_pt: float = 0.85,
        layer_id: Optional[str] = None,
        name: str = "Pathway Connector",
    ) -> str:
        node = {
            **self._base(nid, name),
            "from": {"nodeId": from_node, "port": from_port},
            "kind": kind,
            "route": route,
            "stroke": stroke,
            "strokePt": stroke_pt,
            "to": {"nodeId": to_node, "port": to_port},
            "type": "connector",
        }
        return self._register(node, layer_id)

    def add_labware(
        self,
        nid: str,
        kind: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        height_mm: float,
        fraction: float = 0.65,
        liquid: str = "slot1",
        layer_id: Optional[str] = None,
        name: Optional[str] = None,
    ) -> str:
        node = {
            **self._base(nid, name or f"Labware ({kind})"),
            "fraction": fraction,
            "heightMm": height_mm,
            "kind": kind,
            "liquid": liquid,
            "originMm": [origin_mm[0], origin_mm[1]],
            "rotationDeg": 0,
            "scale": 1,
            "type": "labware",
            "widthMm": width_mm,
        }
        return self._register(node, layer_id)

    def add_source(
        self,
        source_id: str,
        app: str,
        rel_file: str,
        kind: str,
        key: str,
        width_mm: float,
        height_mm: float,
        fmt: str,
        modality: str,
        dpi: int = 300,
        native_px: Optional[Tuple[int, int]] = None,
        um_per_px: Optional[float] = None,
        embedded_bar_verified: bool = False,
    ) -> str:
        mime_map = {
            "svg": "image/svg+xml",
            "png": "image/png",
            "plate": "application/json",
        }
        media: Dict[str, Any] = {
            "bytes": 65536 if fmt == "png" else 18432,
            "embeddedBarVerified": embedded_bar_verified,
            "mime": mime_map[fmt],
            "nativePx": [native_px[0], native_px[1]] if fmt == "png" and native_px else None,
            "sha256": det_sha256(f"{self.document_id}:{source_id}:media"),
            "umPerPx": um_per_px if fmt == "png" else None,
        }
        self.provenance[source_id] = {
            "history": [
                {
                    "appVersion": "1.0.0",
                    "audit": [],
                    "media": media,
                    "modality": modality,
                    "rawInputSha256s": [det_sha256(f"{self.document_id}:{source_id}:raw0")],
                    "reproScriptSha256": det_sha256(f"{self.document_id}:{source_id}:repro"),
                    "sourceSha256": det_sha256(f"{self.document_id}:{source_id}:source"),
                }
            ],
            "render": {
                "dpi": dpi,
                "format": fmt,
                "heightMm": height_mm,
                "preset": self.preset,
                "widthMm": width_mm,
            },
            "selector": {
                "app": app,
                "file": rel_file,
                "key": key,
                "kind": kind,
            },
        }
        return source_id

    def add_linked_panel(
        self,
        nid: str,
        source_id: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        height_mm: float,
        layer_id: Optional[str] = None,
        name: str = "Linked BioSuite Panel",
    ) -> str:
        assert source_id in self.provenance, f"Missing provenance source {source_id}"
        # Scene Schema V1 §3 requires linked_panel.sourceId == node.id (provenance keyed by node id)
        if source_id != nid:
            self.provenance[nid] = self.provenance.pop(source_id)
            source_id = nid
        node = {
            **self._base(nid, name),
            "heightMm": height_mm,
            "originMm": [origin_mm[0], origin_mm[1]],
            "rotationDeg": 0,
            "scale": 1,
            "sourceId": source_id,
            "type": "linked_panel",
            "widthMm": width_mm,
        }
        return self._register(node, layer_id)

    def add_scale_bar(
        self,
        nid: str,
        panel_id: str,
        length_um: float,
        unit: str = "µm",
        corner: str = "br",
        inset_mm: Tuple[float, float] = (2.5, 2.5),
        ink: str = "#FFFFFF",
        stroke_pt: float = 1.25,
        font_pt: Optional[float] = None,
        layer_id: Optional[str] = None,
    ) -> str:
        pt = font_pt if font_pt is not None else max(float(self.spec["minFontPt"]), 6.0)
        node = {
            **self._base(nid, f"Scale Bar ({length_um} {unit})"),
            "corner": corner,
            "fontPt": pt,
            "ink": ink,
            "insetMm": [inset_mm[0], inset_mm[1]],
            "lengthUm": length_um,
            "panelId": panel_id,
            "strokePt": stroke_pt,
            "type": "scale_bar",
            "unit": unit,
        }
        return self._register(node, layer_id)

    def add_microplate(
        self,
        nid: str,
        fmt: int,
        origin_mm: Tuple[float, float],
        width_mm: float,
        source_id: Optional[str] = None,
        layer_id: Optional[str] = None,
        name: str = "Assay Microplate",
    ) -> str:
        cols = {6: 3, 12: 4, 24: 6, 48: 8, 96: 12, 384: 24}[fmt]
        rows = fmt // cols
        wells: List[Dict[str, Any]] = []
        for r in range(rows):
            for c in range(cols):
                if r == rows - 1 and c == cols - 1:
                    wells.append({"fill": None, "status": "missing", "value": None})
                elif r == 0 and c == cols - 1:
                    wells.append({"fill": "slot3", "status": "overflow", "value": None})
                else:
                    # Realistic sigmoidal dose-response gradient across columns
                    norm = round(1.0 / (1.0 + math.exp(-0.8 * (c - cols / 2.0))), 4)
                    fill = "slot1" if norm > 0.66 else ("slot2" if norm > 0.33 else "slot5")
                    wells.append({"fill": fill, "status": "ok", "value": norm})
        if source_id is not None:
            assert source_id in self.provenance, f"Missing provenance source {source_id}"
            if source_id != nid:
                self.provenance[nid] = self.provenance.pop(source_id)
                source_id = nid
        node = {
            **self._base(nid, name),
            "format": fmt,
            "originMm": [origin_mm[0], origin_mm[1]],
            "rotationDeg": 0,
            "scale": 1,
            "sourceId": source_id,
            "type": "microplate",
            "wells": wells,
            "widthMm": width_mm,
        }
        return self._register(node, layer_id)

    def add_panel_group(
        self,
        gid: str,
        letter: str,
        frame: Tuple[float, float, float, float],
        children: List[str],
        layer_id: str,
        name: Optional[str] = None,
    ) -> str:
        expected_case = self.spec["labelCase"]
        if expected_case == "lower":
            assert letter == letter.lower(), f"Preset {self.preset} requires lowercase panel letter, got {letter}"
        else:
            assert letter == letter.upper(), f"Preset {self.preset} requires uppercase panel letter, got {letter}"
        x, y, w, h = frame
        node = {
            **self._base(gid, name or f"Panel {letter}"),
            "children": children,
            "originMm": [0, 0],
            "panel": {
                "frame": {"h": h, "w": w, "x": x, "y": y},
                "labelPt": float(self.spec["labelPt"]),
                "letter": letter,
                "offsetMm": [1.5, 1.5],
            },
            "rotationDeg": 0,
            "scale": 1,
            "type": "group",
        }
        return self._register(node, layer_id)

    def build(self) -> Dict[str, Any]:
        return {
            "artboard": {
                "backgroundHex": self.background_hex,
                "bleedMm": 0,
                "heightMm": self.height_mm,
                "unit": "mm",
                "widthMm": self.width_mm,
            },
            "attribution": self.attribution,
            "captionPanelRefs": self.caption_panel_refs,
            "documentId": self.document_id,
            "journalPreset": self.preset,
            "layers": self.layers,
            "nodes": self.nodes,
            "provenance": self.provenance,
            "schemaVersion": "figsmith-v1.0.0",
            "theme": self.theme,
            "title": self.title,
        }


def make_plates(cat: Dict[str, Dict[str, Any]]) -> List[Tuple[str, str, Dict[str, Any]]]:
    """10 Manuscript Multi-Panel Plates covering Nature, Science, Cell, PNAS, eLife, PLOS PACE, NIH R01."""
    out: List[Tuple[str, str, Dict[str, Any]]] = []

    # 1. Nature 1-col: CRISPR Construct + Microscopy + Western Blot (a, b, c)
    b = SceneBuilder(cat, "tpl_plate_nature_1col_crispr", "Nature 1-Col: CRISPR Editing & Validation", "nature-1col", 142, "editorial", caption_panel_refs=["a", "b", "c"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    # Panel a: CRISPR schematic
    c_a = [
        b.add_icon("a_plasmid", "bioicons_community_marcel_tisch_crispr_plasmid", (8, 12), 16),
        b.add_dna("a_dna", (30, 18), 46),
        b.add_connector("a_conn", "a_plasmid", "east", "a_dna", "west", "catalysis"),
        b.add_text("a_lbl", "Cas9 / sgRNA Locus Cleavage", (8, 34), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "a", (3, 3, 83, 38), c_a, lyr)
    # Panel b: pStash linked plasmid map
    b.add_source("src_pstash_b", "pstash", "data/plasmids/px459_sgrna.gbk", "map", "px459_map", 79, 40, "svg", "map", 600)
    c_b = [
        b.add_linked_panel("b_map", "src_pstash_b", (5, 48), 79, 40, name="pStash Plasmid Map"),
        b.add_text("b_lbl", "pStash Live Vector Construct", (6, 90), 6.5),
    ]
    b.add_panel_group("panel_b", "b", (3, 44, 83, 48), c_b, lyr)
    # Panel c: Pixelogy calibrated fluorescence microscopy + ScaleBarNode
    b.add_source("src_pix_c", "pixelogy", "data/microscopy/crispr_ko_if.tiff", "panel", "ko_if_panel", 79, 40, "png", "fluorescence", 600, native_px=(1600, 810), um_per_px=0.25)
    c_c = [
        b.add_linked_panel("c_img", "src_pix_c", (5, 99), 79, 38, name="Pixelogy IF Panel"),
        b.add_scale_bar("c_bar", "c_img", 25, "µm", "br", (2.5, 2.5)),
    ]
    b.add_panel_group("panel_c", "c", (3, 95, 83, 44), c_c, lyr)
    out.append(("plates/plate_nature_1col_crispr_blot.figsmith", "manuscript-plate", b.build()))

    # 2. Nature 2-col: 4-Panel TME Multi-Omics Plate (a, b, c, d)
    b = SceneBuilder(cat, "tpl_plate_nature_2col_tme", "Nature 2-Col: Tumor Microenvironment Multi-Omics", "nature-2col", 150, "editorial", caption_panel_refs=["a", "b", "c", "d"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_tumor", "bioicons_servier_servier_cancerous_cell_1", (10, 14), 24),
        b.add_icon("a_ctl", "reactome_r_ico_012595", (54, 14), 22),
        b.add_connector("a_kill", "a_ctl", "west", "a_tumor", "east", "inhibition"),
        b.add_text("a_lbl", "CD8+ TIL Cytolysis in TME", (10, 56), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "a", (3, 3, 86, 68), c_a, lyr)
    b.add_source("src_flow_b", "flowcyto", "data/fcs/tme_cd8_gate.fcs", "gate", "cd8_ifng_gate", 80, 58, "svg", "plot", 600)
    c_b = [b.add_linked_panel("b_flow", "src_flow_b", (96, 10), 80, 58, name="FlowCyto CD8+ Gate")]
    b.add_panel_group("panel_b", "b", (93, 3, 87, 68), c_b, lyr)
    b.add_source("src_pix_c", "pixelogy", "data/microscopy/tme_spatial_if.tiff", "panel", "tme_spatial", 80, 60, "png", "spatial_if", 600, native_px=(2048, 1536), um_per_px=0.325)
    c_c = [
        b.add_linked_panel("c_if", "src_pix_c", (6, 82), 80, 60, name="Pixelogy Spatial IF"),
        b.add_scale_bar("c_bar", "c_if", 50, "µm", "br", (3, 3)),
    ]
    b.add_panel_group("panel_c", "c", (3, 75, 86, 71), c_c, lyr)
    b.add_source("src_sig_d", "sigcurve", "data/assays/checkpoint_4pl.csv", "plot", "ic50_curve", 80, 60, "svg", "plot", 600)
    c_d = [b.add_linked_panel("d_curve", "src_sig_d", (96, 82), 80, 60, name="SigCurve 4PL Dose-Response")]
    b.add_panel_group("panel_d", "d", (93, 75, 87, 71), c_d, lyr)
    out.append(("plates/plate_nature_2col_tme_multiomics.figsmith", "manuscript-plate", b.build()))

    # 3. Science 1-col: Compact Single-Cell Sorting Plate (A, B)
    b = SceneBuilder(cat, "tpl_plate_science_1col_sc", "Science 1-Col: Single-Cell Isolation & Gate", "science-1col", 125, "okabe-ito", caption_panel_refs=["A", "B"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_sorter", "bioicons_community_derek_croote_flow_cytometer_cell_sorter", (6, 12), 18),
        b.add_icon("a_seq", "niaid_764", (32, 14), 18),
        b.add_connector("a_arr", "a_sorter", "east", "a_seq", "west", "transport"),
        b.add_text("a_lbl", "FACS -> scRNA-seq", (6, 44), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 53, 52), c_a, lyr)
    b.add_source("src_flow_b", "flowcyto", "data/fcs/sorted_singlets.fcs", "gate", "singlet_gate", 49, 54, "svg", "plot", 600)
    c_b = [b.add_linked_panel("b_gate", "src_flow_b", (4, 65), 49, 54, name="FlowCyto Singlet Gate")]
    b.add_panel_group("panel_b", "B", (2, 57, 53, 65), c_b, lyr)
    out.append(("plates/plate_science_1col_single_cell.figsmith", "manuscript-plate", b.build()))

    # 4. Science 2-col: Gene Therapy AAV Construct, Histology & 96-Well Potency (A, B, C, D)
    b = SceneBuilder(cat, "tpl_plate_science_2col_aav", "Science 2-Col: AAV Vector & Liver Potency", "science-2col", 148, "editorial", caption_panel_refs=["A", "B", "C", "D"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    b.add_source("src_pstash_a", "pstash", "data/plasmids/aav8_transgene.gbk", "map", "aav8_itr", 54, 52, "svg", "map", 600)
    c_a = [b.add_linked_panel("a_map", "src_pstash_a", (4, 10), 54, 52, name="pStash AAV8 Vector")]
    b.add_panel_group("panel_a", "A", (2, 2, 57, 66), c_a, lyr)
    b.add_source("src_pix_b", "pixelogy", "data/microscopy/liver_he_gfp.tiff", "panel", "liver_hist", 54, 52, "png", "histology", 600, native_px=(1800, 1730), um_per_px=0.5)
    c_b = [
        b.add_linked_panel("b_hist", "src_pix_b", (64, 10), 54, 52, name="Pixelogy Liver Section"),
        b.add_scale_bar("b_bar", "b_hist", 100, "µm", "bl", (2.5, 2.5)),
    ]
    b.add_panel_group("panel_b", "B", (62, 2, 57, 66), c_b, lyr)
    b.add_source("src_plate_c", "sigcurve", "data/assays/aav_elisa_96w.json", "plate", "elisa_plate1", 52, 35, "plate", "plate", 300)
    c_c = [
        b.add_microplate("c_plate", 96, (5, 84), 52, source_id="src_plate_c", name="SigCurve 96-Well ELISA"),
        b.add_text("c_lbl", "Transgene ELISA (96-well)", (5, 132), 7),
    ]
    b.add_panel_group("panel_c", "C", (2, 72, 57, 72), c_c, lyr)
    b.add_source("src_sig_d", "sigcurve", "data/assays/aav_potency.csv", "plot", "ec50_fit", 54, 56, "svg", "plot", 600)
    c_d = [b.add_linked_panel("d_plot", "src_sig_d", (64, 82), 54, 56, name="SigCurve EC50 Potency")]
    b.add_panel_group("panel_d", "D", (62, 72, 57, 72), c_d, lyr)
    out.append(("plates/plate_science_2col_gene_therapy.figsmith", "manuscript-plate", b.build()))

    # 5. Cell 1-col: Organoid Drug Screen (A, B, C)
    b = SceneBuilder(cat, "tpl_plate_cell_1col_organoid", "Cell 1-Col: Patient Organoid Screen", "cell-1col", 156, "cell-vibrant", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_org", "niaid_665", (8, 13), 18),
        b.add_icon("a_drug", "healthicons_medications_pill_1", (34, 15), 14),
        b.add_icon("a_scope", "healthicons_devices_microscope", (56, 13), 18),
        b.add_connector("a_c1", "a_org", "east", "a_drug", "west", "binding"),
        b.add_connector("a_c2", "a_drug", "east", "a_scope", "west", "transport"),
        b.add_text("a_lbl", "3D Organoid Perturbation", (8, 38), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 81, 42), c_a, lyr)
    b.add_source("src_pix_b", "pixelogy", "data/microscopy/organoid_zproj.tiff", "panel", "organoid_confocal", 75, 44, "png", "fluorescence", 600, native_px=(1500, 880), um_per_px=0.2)
    c_b = [
        b.add_linked_panel("b_img", "src_pix_b", (5, 55), 75, 44, name="Pixelogy Confocal Max Projection"),
        b.add_scale_bar("b_bar", "b_img", 25, "µm", "br", (2.5, 2.5)),
    ]
    b.add_panel_group("panel_b", "B", (2, 47, 81, 55), c_b, lyr)
    b.add_source("src_sig_c", "sigcurve", "data/assays/organoid_viability.csv", "plot", "viability_4pl", 75, 42, "svg", "plot", 600)
    c_c = [b.add_linked_panel("c_plot", "src_sig_c", (5, 111), 75, 40, name="SigCurve Viability Curve")]
    b.add_panel_group("panel_c", "C", (2, 105, 81, 49), c_c, lyr)
    out.append(("plates/plate_cell_1col_organoid_screen.figsmith", "manuscript-plate", b.build()))

    # 6. Cell 2-col: CAR-T Immunotherapy Atlas (A, B, C, D)
    b = SceneBuilder(cat, "tpl_plate_cell_2col_cart", "Cell 2-Col: CAR-T Immunotherapy Atlas", "cell-2col", 162, "cell-vibrant", caption_panel_refs=["A", "B", "C", "D"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_ctl", "reactome_r_ico_012595", (10, 18), 22),
        b.add_icon("a_tcr", "niaid_891", (38, 18), 16),
        b.add_icon("a_tumor", "bioicons_servier_servier_cancerous_cell_1", (58, 18), 22),
        b.add_connector("a_c1", "a_ctl", "east", "a_tcr", "west", "binding"),
        b.add_connector("a_c2", "a_tcr", "east", "a_tumor", "west", "activation"),
        b.add_text("a_lbl", "CAR Synapse Engagement", (10, 58), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 83, 72), c_a, lyr)
    b.add_source("src_pstash_b", "pstash", "data/plasmids/cd19_car_lv.gbk", "map", "cd19_car_map", 79, 58, "svg", "map", 600)
    c_b = [b.add_linked_panel("b_map", "src_pstash_b", (91, 13), 79, 58, name="pStash Lentiviral CAR")]
    b.add_panel_group("panel_b", "B", (88, 2, 84, 72), c_b, lyr)
    b.add_source("src_flow_c", "flowcyto", "data/fcs/cart_degranulation.fcs", "gate", "cd107a_gate", 78, 66, "svg", "plot", 600)
    c_c = [b.add_linked_panel("c_flow", "src_flow_c", (5, 90), 78, 66, name="FlowCyto CD107a+ Gate")]
    b.add_panel_group("panel_c", "C", (2, 78, 83, 81), c_c, lyr)
    b.add_source("src_pix_d", "pixelogy", "data/microscopy/cart_synapse_live.tiff", "panel", "synapse_live", 79, 66, "png", "fluorescence", 600, native_px=(1600, 1336), um_per_px=0.1)
    c_d = [
        b.add_linked_panel("d_img", "src_pix_d", (91, 90), 79, 66, name="Pixelogy Live Synapse"),
        b.add_scale_bar("d_bar", "d_img", 10, "µm", "br", (3, 3)),
    ]
    b.add_panel_group("panel_d", "D", (88, 78, 84, 81), c_d, lyr)
    out.append(("plates/plate_cell_2col_immunotherapy_atlas.figsmith", "manuscript-plate", b.build()))

    # 7. PNAS: Cortical Pyramidal Neuron Circuit (A, B, C)
    b = SceneBuilder(cat, "tpl_plate_pnas_neuro", "PNAS: Cortical Circuit & Two-Photon Imaging", "pnas", 142, "nature-pastel", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_pyr", "scidraw_187d35e0_pyramidal_neuron", (12, 16), 28),
        b.add_icon("a_ch", "reactome_r_ico_012502", (50, 26), 18),
        b.add_connector("a_c1", "a_pyr", "east", "a_ch", "west", "activation"),
        b.add_text("a_lbl", "Layer 5 Pyramidal Ca2+ Influx", (8, 62), 8, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 84, 68), c_a, lyr)
    b.add_source("src_pix_b", "pixelogy", "data/microscopy/gcamp6f_2p.tiff", "panel", "cortex_2p", 82, 56, "png", "fluorescence", 600, native_px=(1024, 700), um_per_px=0.4)
    c_b = [
        b.add_linked_panel("b_2p", "src_pix_b", (92, 11), 82, 56, name="Pixelogy 2P GCaMP6f"),
        b.add_scale_bar("b_bar", "b_2p", 50, "µm", "br", (3, 3)),
    ]
    b.add_panel_group("panel_b", "B", (89, 2, 87, 68), c_b, lyr)
    b.add_source("src_sig_c", "sigcurve", "data/assays/df_over_f_trace.csv", "plot", "ca_kinetics", 168, 52, "svg", "plot", 600)
    c_c = [b.add_linked_panel("c_trace", "src_sig_c", (5, 84), 168, 52, name="SigCurve Ca2+ Response Curve")]
    b.add_panel_group("panel_c", "C", (2, 74, 174, 65), c_c, lyr)
    out.append(("plates/plate_pnas_neuro_circuit.figsmith", "manuscript-plate", b.build()))

    # 8. eLife: Host-Pathogen Ultrastructure & Immune Response (A, B, C, D)
    b = SceneBuilder(cat, "tpl_plate_elife_pathogen", "eLife: Viral Ultrastructure & Host Immunity", "elife", 150, "editorial", caption_panel_refs=["A", "B", "C", "D"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_vir", "niaid_967", (12, 16), 20),
        b.add_icon("a_rec", "niaid_945", (40, 16), 16),
        b.add_icon("a_dc", "reactome_r_ico_012618", (62, 16), 20),
        b.add_connector("a_c1", "a_vir", "east", "a_rec", "west", "binding"),
        b.add_connector("a_c2", "a_rec", "east", "a_dc", "west", "activation"),
        b.add_text("a_lbl", "Viral Entry & Innate Sensing", (10, 56), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 86, 68), c_a, lyr)
    b.add_source("src_pix_b", "pixelogy", "data/microscopy/virion_tem.tiff", "panel", "tem_virion", 82, 56, "png", "em", 600, native_px=(2048, 1400), um_per_px=0.001)
    c_b = [
        b.add_linked_panel("b_em", "src_pix_b", (94, 11), 82, 56, name="Pixelogy Cryo-TEM"),
        b.add_scale_bar("b_bar", "b_em", 0.2, "nm", "br", (3, 3)),
    ]
    b.add_panel_group("panel_b", "B", (91, 2, 87, 68), c_b, lyr)
    b.add_source("src_flow_c", "flowcyto", "data/fcs/lung_neutrophils.fcs", "gate", "ly6g_gate", 80, 60, "svg", "plot", 600)
    c_c = [b.add_linked_panel("c_flow", "src_flow_c", (5, 84), 80, 60, name="FlowCyto Lung Infiltrate")]
    b.add_panel_group("panel_c", "C", (2, 74, 86, 73), c_c, lyr)
    b.add_source("src_sig_d", "sigcurve", "data/assays/pfu_kinetics.csv", "plot", "viral_titer", 82, 60, "svg", "plot", 600)
    c_d = [b.add_linked_panel("d_sig", "src_sig_d", (94, 84), 82, 60, name="SigCurve Viral Titer")]
    b.add_panel_group("panel_d", "D", (91, 74, 87, 73), c_d, lyr)
    out.append(("plates/plate_elife_host_pathogen.figsmith", "manuscript-plate", b.build()))

    # 9. PLOS PACE: Quantitative Assay Plate Validation (A, B, C; >=8 pt font!)
    b = SceneBuilder(cat, "tpl_plate_plos_pace_assay", "PLOS PACE: High-Throughput Assay Validation", "plos-pace", 158, "okabe-ito", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_labware("a_tube", "tube", (10, 16), 12, 24, 0.7, "slot1", name="Sample Tube"),
        b.add_icon("a_pip", "scidraw_8b47fc24_repeating_pipettor", (34, 14), 22),
        b.add_icon("a_ab", "bioicons_servier_servier_antibody_1", (68, 16), 20),
        b.add_connector("a_c1", "a_tube", "east", "a_pip", "west", "transport"),
        b.add_connector("a_c2", "a_pip", "east", "a_ab", "west", "binding"),
        b.add_text("a_lbl", "Automated ELISA Prep", (94, 24), 10, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 128, 46), c_a, lyr)
    b.add_source("src_plate_b", "sigcurve", "data/assays/plos_96w.json", "plate", "plate_qc", 58, 39, "plate", "plate", 300)
    c_b = [
        b.add_microplate("b_plate", 96, (5, 64), 58, source_id="src_plate_b", name="SigCurve 96-Well QC"),
        b.add_text("b_lbl", "Z' = 0.84 Assay Plate", (5, 110), 9),
    ]
    b.add_panel_group("panel_b", "B", (2, 52, 64, 102), c_b, lyr)
    b.add_source("src_sig_c", "sigcurve", "data/assays/plos_std_curve.csv", "plot", "std_4pl", 56, 86, "svg", "plot", 300)
    c_c = [b.add_linked_panel("c_curve", "src_sig_c", (71, 63), 56, 86, name="SigCurve Standard Curve")]
    b.add_panel_group("panel_c", "C", (68, 52, 62, 102), c_c, lyr)
    out.append(("plates/plate_plos_pace_assay_validation.figsmith", "manuscript-plate", b.build()))

    # 10. NIH R01: Specific Aims Overview (A, B, C; Okabe-Ito CVD-safe)
    b = SceneBuilder(cat, "tpl_plate_nih_r01_aims", "NIH R01: Specific Aims Experimental Roadmap", "nih-r01", 148, "okabe-ito", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    b.add_source("src_pstash_a", "pstash", "data/plasmids/aim1_reporter.gbk", "map", "aim1_map", 54, 96, "svg", "map", 300)
    c_a = [
        b.add_text("a_hdr", "Aim 1: Genetic Tooling", (5, 16), 9, bold=True),
        b.add_linked_panel("a_map", "src_pstash_a", (5, 24), 54, 96, name="pStash Aim 1 Construct"),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 60, 142), c_a, lyr)
    b.add_source("src_pix_b", "pixelogy", "data/microscopy/aim2_tissue.tiff", "panel", "aim2_ihc", 56, 56, "png", "brightfield", 300, native_px=(1400, 1400), um_per_px=0.35)
    b.add_source("src_flow_b", "flowcyto", "data/fcs/aim2_cohort.fcs", "gate", "aim2_gate", 56, 52, "svg", "plot", 300)
    c_b = [
        b.add_text("b_hdr", "Aim 2: In Vivo Phenotype", (68, 16), 9, bold=True),
        b.add_linked_panel("b_img", "src_pix_b", (68, 24), 56, 56, name="Pixelogy Histology"),
        b.add_scale_bar("b_bar", "b_img", 50, "µm", "br", (2.5, 2.5)),
        b.add_linked_panel("b_flow", "src_flow_b", (68, 86), 56, 52, name="FlowCyto Cohort Gate"),
    ]
    b.add_panel_group("panel_b", "B", (65, 2, 61, 142), c_b, lyr)
    b.add_source("src_sig_c", "sigcurve", "data/assays/aim3_efficacy.csv", "plot", "aim3_dose", 55, 114, "svg", "plot", 300)
    c_c = [
        b.add_text("c_hdr", "Aim 3: Preclinical Efficacy", (132, 16), 9, bold=True),
        b.add_linked_panel("c_sig", "src_sig_c", (132, 24), 55, 114, name="SigCurve Efficacy Curve"),
    ]
    b.add_panel_group("panel_c", "C", (129, 2, 60, 142), c_c, lyr)
    out.append(("plates/plate_nih_r01_specific_aims.figsmith", "manuscript-plate", b.build()))

    return out


def make_pathways(cat: Dict[str, Dict[str, Any]]) -> List[Tuple[str, str, Dict[str, Any]]]:
    """10 Pathways & Mechanisms with ParametricMembraneNode (+docked receptors), ParametricDnaNode, SBGN connectors."""
    out: List[Tuple[str, str, Dict[str, Any]]] = []

    # 11. CAR-T / TCR Signaling
    b = SceneBuilder(cat, "tpl_pathway_cart_tcr", "CAR-T & TCR Immunological Synapse Signaling", "nature-2col", 112, "editorial")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "TCR / CAR-T Activation & Cytolytic Signaling", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("tcr_rec", "niaid_891", (56, 20), 18, layer_id=lyr, name="MHC-TCR Complex")
    b.add_icon("cyto_rec", "reactome_r_ico_012594", (118, 22), 16, layer_id=lyr, name="Cytokine Receptor")
    b.add_membrane("pm", (12, 36), 158, -4.0, layer_id=lyr, name="T-Cell Plasma Membrane", docks=[
        {"gapMm": 10.0, "iconId": "tcr_rec", "side": "left", "t": 0.34},
        {"gapMm": 9.0, "iconId": "cyto_rec", "side": "left", "t": 0.72},
    ])
    b.add_icon("cd8", "reactome_r_ico_014832", (36, 48), 12, layer_id=lyr, name="CD8 Coreceptor")
    b.add_icon("sig1", "niaid_765", (64, 56), 16, layer_id=lyr, name="ZAP70 / LAT Kinase")
    b.add_icon("sig2", "niaid_873", (112, 56), 16, layer_id=lyr, name="STAT5 Effector")
    b.add_dna("dna_nuc", (52, 92), 82, layer_id=lyr, name="IL-2 / IFNG Promoter DNA")
    b.add_connector("c1", "tcr_rec", "intracellular", "sig1", "north", "activation", "straight", layer_id=lyr)
    b.add_connector("c2", "cd8", "east", "sig1", "west", "catalysis", "straight", layer_id=lyr)
    b.add_connector("c3", "cyto_rec", "intracellular", "sig2", "north", "activation", "straight", layer_id=lyr)
    b.add_connector("c4", "sig1", "south", "dna_nuc", "west", "activation", "curve", layer_id=lyr)
    b.add_connector("c5", "sig2", "south", "dna_nuc", "east", "activation", "curve", layer_id=lyr)
    b.add_text("p_badge", "+P", (74, 50), 7, bold=True, ink="slot3", layer_id=lyr)
    b.add_text("p_badge2", "+P", (124, 50), 7, bold=True, ink="slot3", layer_id=lyr)
    b.add_text("nuc_lbl", "NFAT / NF-κB Cytokine Transcription", (60, 105), 7, layer_id=lyr)
    out.append(("pathways/pathway_cart_tcr_signaling.figsmith", "pathway", b.build()))

    # 12. CRISPR-Cas9 Genome Editing
    b = SceneBuilder(cat, "tpl_pathway_crispr_cas9", "CRISPR-Cas9 Double-Strand Break: NHEJ vs HDR", "nature-2col", 108, "cell-vibrant")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "CRISPR-Cas9 RNP Cleavage & Repair Outcomes", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("plasmid", "bioicons_community_marcel_tisch_crispr_plasmid", (14, 22), 20, layer_id=lyr, name="CRISPR Plasmid")
    b.add_icon("sgrna", "niaid_763", (48, 24), 18, layer_id=lyr, name="sgRNA Guide")
    b.add_icon("cas9", "niaid_765", (82, 22), 20, layer_id=lyr, name="SpCas9 Endonuclease")
    b.add_dna("dna_target", (114, 32), 56, layer_id=lyr, name="Target Genomic DNA")
    b.add_dna("dna_nhej", (28, 82), 54, layer_id=lyr, name="NHEJ Indel Knockout", strands=("slot3", "slot4"))
    b.add_dna("dna_hdr", (106, 82), 58, layer_id=lyr, name="HDR Precision Knock-In", strands=("slot1", "slot5"))
    b.add_connector("c1", "plasmid", "east", "sgrna", "west", "catalysis", layer_id=lyr)
    b.add_connector("c2", "sgrna", "east", "cas9", "west", "binding", layer_id=lyr)
    b.add_connector("c3", "cas9", "east", "dna_target", "west", "catalysis", layer_id=lyr)
    b.add_connector("c4", "dna_target", "south", "dna_nhej", "north", "activation", "curve", layer_id=lyr)
    b.add_connector("c5", "dna_target", "south", "dna_hdr", "north", "activation", "curve", layer_id=lyr)
    b.add_text("lbl_nhej", "NHEJ -> Indels / Gene KO", (28, 96), 7, bold=True, ink="slot3", layer_id=lyr)
    b.add_text("lbl_hdr", "HDR (+ Donor Template) -> Precision Edit", (104, 96), 7, bold=True, ink="slot1", layer_id=lyr)
    out.append(("pathways/pathway_crispr_cas9_editing.figsmith", "pathway", b.build()))

    # 13. GPCR / MAPK Phosphorylation Cascade
    b = SceneBuilder(cat, "tpl_pathway_gpcr_mapk", "GPCR to RAS-RAF-MEK-ERK MAPK Cascade", "cell-2col", 116, "editorial")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "GPCR Activation & MAPK Phosphorylation Relay", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("ligand", "reactome_r_ico_012427", (46, 12), 10, layer_id=lyr, name="Agonist Ligand")
    b.add_icon("gpcr", "reactome_r_ico_012404", (44, 24), 16, layer_id=lyr, name="7-TM GPCR (ADRA2)")
    b.add_membrane("pm", (10, 36), 154, -3.5, layer_id=lyr, name="Plasma Membrane", docks=[
        {"gapMm": 10.0, "iconId": "gpcr", "side": "left", "t": 0.27},
    ])
    b.add_icon("raf", "niaid_765", (44, 54), 16, layer_id=lyr, name="RAF Kinase")
    b.add_icon("mek", "niaid_873", (82, 54), 16, layer_id=lyr, name="MEK1/2")
    b.add_icon("erk", "niaid_762", (120, 54), 16, layer_id=lyr, name="ERK1/2")
    b.add_dna("dna_creb", (86, 94), 68, layer_id=lyr, name="Target Gene Promoter")
    b.add_connector("c_lig", "ligand", "south", "gpcr", "extracellular", "binding", layer_id=lyr)
    b.add_connector("c_r1", "gpcr", "intracellular", "raf", "north", "activation", layer_id=lyr)
    b.add_connector("c_r2", "raf", "east", "mek", "west", "activation", layer_id=lyr)
    b.add_connector("c_r3", "mek", "east", "erk", "west", "activation", layer_id=lyr)
    b.add_connector("c_fb", "erk", "north", "raf", "north", "inhibition", "curve", stroke="slot3", layer_id=lyr)
    b.add_connector("c_nuc", "erk", "south", "dna_creb", "north", "activation", layer_id=lyr)
    b.add_text("p1", "+P", (66, 52), 7, bold=True, ink="slot3", layer_id=lyr)
    b.add_text("p2", "+P", (104, 52), 7, bold=True, ink="slot3", layer_id=lyr)
    b.add_text("fb", "Negative Feedback", (82, 44), 6.5, ink="slot3", layer_id=lyr)
    out.append(("pathways/pathway_gpcr_mapk_cascade.figsmith", "pathway", b.build()))

    # 14. Viral Entry & Replication
    b = SceneBuilder(cat, "tpl_pathway_viral_entry", "Enveloped RNA Virus Entry & Replication Cycle", "nature-2col", 114, "nature-pastel")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "Enveloped RNA Virus Attachment, Uncoating & Assembly", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("virion", "niaid_967", (22, 12), 18, layer_id=lyr, name="Enveloped Virion")
    b.add_icon("entry_rec", "niaid_945", (54, 24), 16, layer_id=lyr, name="Host Entry Receptor")
    b.add_membrane("pm", (12, 36), 158, -4.0, layer_id=lyr, name="Host Plasma Membrane", docks=[
        {"gapMm": 9.0, "iconId": "entry_rec", "side": "left", "t": 0.31},
    ])
    b.add_icon("capsid", "reactome_r_ico_014736", (52, 56), 20, layer_id=lyr, name="Uncoating Capsid + ssRNA")
    b.add_icon("mrna", "reactome_r_ico_014580", (92, 58), 20, layer_id=lyr, name="Viral mRNA Translation")
    b.add_icon("bud", "niaid_484", (138, 56), 20, layer_id=lyr, name="Progeny Virion Assembly")
    b.add_connector("c1", "virion", "east", "entry_rec", "extracellular", "binding", layer_id=lyr)
    b.add_connector("c2", "entry_rec", "intracellular", "capsid", "north", "transport", layer_id=lyr)
    b.add_connector("c3", "capsid", "east", "mrna", "west", "catalysis", layer_id=lyr)
    b.add_connector("c4", "mrna", "east", "bud", "west", "activation", layer_id=lyr)
    b.add_text("lbl_bud", "RdRp Replication & Budding", (116, 86), 7, bold=True, layer_id=lyr)
    out.append(("pathways/pathway_viral_entry_replication.figsmith", "pathway", b.build()))

    # 15. Mitochondrial Intrinsic Apoptosis
    b = SceneBuilder(cat, "tpl_pathway_mito_apoptosis", "Mitochondrial MOMP & Caspase Apoptosis", "cell-2col", 112, "editorial")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "Intrinsic Mitochondrial Apoptosis (MOMP -> Caspase-3/7)", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("mito", "niaid_352", (14, 22), 26, layer_id=lyr, name="Mitochondrion")
    b.add_icon("pore", "reactome_r_ico_012907", (68, 28), 16, layer_id=lyr, name="BAX/BAK MOMP Pore")
    b.add_membrane("omm", (46, 40), 76, -3.0, layer_id=lyr, name="Outer Mitochondrial Membrane", docks=[
        {"gapMm": 9.0, "iconId": "pore", "side": "left", "t": 0.4},
    ])
    b.add_icon("bcl2", "niaid_873", (96, 16), 14, layer_id=lyr, name="BCL-2 Anti-Apoptotic")
    b.add_icon("apop", "reactome_r_ico_012455", (64, 62), 20, layer_id=lyr, name="Apoptosome / Cytochrome c")
    b.add_dna("dna_frag", (106, 72), 54, layer_id=lyr, name="Fragmented Genomic DNA", strands=("slot3", "slot4"))
    b.add_connector("c1", "mito", "east", "pore", "west", "transport", layer_id=lyr)
    b.add_connector("c2", "bcl2", "west", "pore", "extracellular", "inhibition", stroke="slot3", layer_id=lyr)
    b.add_connector("c3", "pore", "intracellular", "apop", "north", "activation", layer_id=lyr)
    b.add_connector("c4", "apop", "east", "dna_frag", "west", "catalysis", layer_id=lyr)
    b.add_text("lbl_casp", "Caspase-9 -> Caspase-3/7", (60, 90), 7, bold=True, layer_id=lyr)
    out.append(("pathways/pathway_mitochondrial_apoptosis.figsmith", "pathway", b.build()))

    # 16. Innate Immunity & TLR Sensing
    b = SceneBuilder(cat, "tpl_pathway_innate_tlr", "Innate Immunity: TLR PAMP Sensing & NF-κB", "nature-2col", 112, "classic")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "Toll-Like Receptor (TLR) Sensing & Cytokine Induction", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("bact", "niaid_790", (24, 12), 18, layer_id=lyr, name="Bacterial PAMP")
    b.add_icon("tlr", "niaid_651", (64, 22), 16, layer_id=lyr, name="Surface TLR")
    b.add_membrane("pm", (12, 36), 158, -3.5, layer_id=lyr, name="Macrophage / DC Membrane", docks=[
        {"gapMm": 9.0, "iconId": "tlr", "side": "left", "t": 0.38},
    ])
    b.add_icon("myd88", "niaid_765", (64, 54), 16, layer_id=lyr, name="MyD88 / IKK Complex")
    b.add_dna("nfkb_dna", (46, 90), 62, layer_id=lyr, name="TNF / IL-6 / IFNB Locus")
    b.add_icon("neut", "niaid_380", (134, 56), 22, layer_id=lyr, name="Recruited Neutrophil")
    b.add_connector("c1", "bact", "east", "tlr", "extracellular", "binding", layer_id=lyr)
    b.add_connector("c2", "tlr", "intracellular", "myd88", "north", "activation", layer_id=lyr)
    b.add_connector("c3", "myd88", "south", "nfkb_dna", "north", "activation", layer_id=lyr)
    b.add_connector("c4", "nfkb_dna", "east", "neut", "south", "activation", "curve", layer_id=lyr)
    b.add_text("p_ikk", "+P IκBα", (84, 58), 7, bold=True, ink="slot3", layer_id=lyr)
    out.append(("pathways/pathway_innate_immunity_tlr.figsmith", "pathway", b.build()))

    # 17. Antibody-Drug Conjugate (ADC) Mechanism of Action
    b = SceneBuilder(cat, "tpl_pathway_adc_moa", "Antibody-Drug Conjugate (ADC) Mechanism of Action", "cell-2col", 112, "cell-vibrant")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "ADC Target Binding, Internalization & Payload Release", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("mab", "bioicons_servier_servier_antibody_1", (20, 12), 16, layer_id=lyr, name="Targeted mAb")
    b.add_icon("payload", "healthicons_medications_pill_1", (42, 14), 10, layer_id=lyr, name="Cytotoxic Payload")
    b.add_icon("ag", "niaid_760", (72, 22), 16, layer_id=lyr, name="Tumor Surface Antigen")
    b.add_membrane("pm", (10, 36), 154, -3.0, layer_id=lyr, name="Tumor Cell Membrane", docks=[
        {"gapMm": 9.0, "iconId": "ag", "side": "left", "t": 0.45},
    ])
    b.add_icon("lyso", "reactome_r_ico_012455", (70, 56), 18, layer_id=lyr, name="Lysosomal Linker Cleavage")
    b.add_dna("dna_dmg", (108, 66), 48, layer_id=lyr, name="DNA Intercalation / Cleavage", strands=("slot4", "slot2"))
    b.add_icon("tumor", "bioicons_servier_servier_cancerous_cell_1", (18, 60), 22, layer_id=lyr, name="Bystander Tumor Cell")
    b.add_connector("c0", "mab", "east", "payload", "west", "binding", layer_id=lyr)
    b.add_connector("c1", "payload", "east", "ag", "extracellular", "binding", layer_id=lyr)
    b.add_connector("c2", "ag", "intracellular", "lyso", "north", "transport", layer_id=lyr)
    b.add_connector("c3", "lyso", "east", "dna_dmg", "west", "inhibition", stroke="slot4", layer_id=lyr)
    b.add_connector("c4", "lyso", "west", "tumor", "east", "inhibition", "curve", stroke="slot4", layer_id=lyr)
    b.add_text("lbl_byst", "Bystander Killing", (20, 88), 7, bold=True, ink="slot4", layer_id=lyr)
    out.append(("pathways/pathway_antibody_drug_conjugate.figsmith", "pathway", b.build()))

    # 18. LNP-mRNA Delivery & Endosomal Escape
    b = SceneBuilder(cat, "tpl_pathway_lnp_mrna", "LNP-mRNA Endosomal Escape & Antigen Expression", "nature-2col", 112, "editorial")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "Ionizable LNP-mRNA Uptake, Escape & Ribosomal Translation", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("lipid", "bioicons_community_cl_ber_gomes_phospholipid", (18, 12), 14, layer_id=lyr, name="Ionizable Lipid")
    b.add_icon("mrna_in", "reactome_r_ico_014580", (38, 14), 18, layer_id=lyr, name="Modified mRNA Cargo")
    b.add_icon("ldlr", "reactome_r_ico_012445", (74, 22), 16, layer_id=lyr, name="Endocytic Receptor")
    b.add_membrane("pm", (12, 36), 158, -3.5, layer_id=lyr, name="Target Cell Membrane", docks=[
        {"gapMm": 9.0, "iconId": "ldlr", "side": "left", "t": 0.44},
    ])
    b.add_icon("endo", "reactome_r_ico_012455", (70, 56), 20, layer_id=lyr, name="Acidified Endosome (pH 5.5)")
    b.add_icon("ag_prot", "reactome_r_ico_012427", (110, 58), 16, layer_id=lyr, name="Translated Protein Antigen")
    b.add_icon("mhc", "niaid_891", (144, 56), 18, layer_id=lyr, name="MHC Presentation")
    b.add_connector("c0", "lipid", "east", "mrna_in", "west", "binding", layer_id=lyr)
    b.add_connector("c1", "mrna_in", "east", "ldlr", "extracellular", "transport", layer_id=lyr)
    b.add_connector("c2", "ldlr", "intracellular", "endo", "north", "transport", layer_id=lyr)
    b.add_connector("c3", "endo", "east", "ag_prot", "west", "catalysis", layer_id=lyr)
    b.add_connector("c4", "ag_prot", "east", "mhc", "west", "activation", layer_id=lyr)
    b.add_text("lbl_esc", "Endosomal Escape -> Translation", (76, 86), 7, bold=True, layer_id=lyr)
    out.append(("pathways/pathway_lnp_mrna_delivery.figsmith", "pathway", b.build()))

    # 19. Synaptic Transmission
    b = SceneBuilder(cat, "tpl_pathway_synapse", "Glutamatergic Synaptic Transmission & Ca2+ Signaling", "science-2col", 104, "okabe-ito")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "Synaptic Vesicle Release & Postsynaptic Ion Channels", (6, 9), 8, bold=True, layer_id=lyr)
    b.add_icon("pre_n", "scidraw_187d35e0_pyramidal_neuron", (12, 16), 20, layer_id=lyr, name="Presynaptic Terminal")
    b.add_icon("ampa", "reactome_r_ico_012419", (48, 42), 14, layer_id=lyr, name="AMPA Receptor")
    b.add_icon("ca_ch", "reactome_r_ico_012502", (84, 42), 14, layer_id=lyr, name="Voltage-Gated Ca2+ Channel")
    b.add_membrane("post_pm", (10, 54), 102, -2.5, layer_id=lyr, name="Postsynaptic Density Membrane", docks=[
        {"gapMm": 8.0, "iconId": "ampa", "side": "left", "t": 0.44},
        {"gapMm": 8.0, "iconId": "ca_ch", "side": "left", "t": 0.78},
    ])
    b.add_icon("camkii", "niaid_765", (64, 72), 16, layer_id=lyr, name="CaMKII Plasticity Kinase")
    b.add_connector("c1", "pre_n", "east", "ampa", "extracellular", "transport", "curve", layer_id=lyr)
    b.add_connector("c2", "ampa", "intracellular", "camkii", "west", "activation", layer_id=lyr)
    b.add_connector("c3", "ca_ch", "intracellular", "camkii", "east", "activation", layer_id=lyr)
    b.add_text("p_cam", "+P LTP Induction", (64, 94), 7, bold=True, ink="slot1", layer_id=lyr)
    out.append(("pathways/pathway_synaptic_transmission.figsmith", "pathway", b.build()))

    # 20. Cell Cycle & Mitosis Checkpoints
    b = SceneBuilder(cat, "tpl_pathway_cell_cycle", "Eukaryotic Cell Cycle & p53/CDK Checkpoints", "cell-2col", 114, "editorial")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "G1 -> S -> G2 -> M Progression & Checkpoint Control", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_shape("g1_box", "rect", (10, 24), 30, 18, layer_id=lyr, name="G1 Phase", radius_mm=3, fill="slot1", stroke="stroke", opacity=0.2)
    b.add_text("g1_txt", "G1 Growth", (15, 35), 7.5, bold=True, layer_id=lyr)
    b.add_dna("s_dna", (52, 33), 38, layer_id=lyr, name="S-Phase DNA Replication")
    b.add_icon("chr1", "bioicons_servier_servier_chromosome_blue", (106, 22), 16, layer_id=lyr, name="G2 Sister Chromatids")
    b.add_icon("chr2", "bioicons_servier_servier_chromosome_green", (140, 22), 16, layer_id=lyr, name="M-Phase Segregation")
    b.add_icon("p53", "niaid_765", (54, 70), 18, layer_id=lyr, name="p53 / p21 Checkpoint")
    b.add_icon("cdk", "niaid_873", (106, 70), 18, layer_id=lyr, name="CDK1 / Cyclin B")
    b.add_connector("c1", "g1_box", "east", "s_dna", "west", "activation", layer_id=lyr)
    b.add_connector("c2", "s_dna", "east", "chr1", "west", "activation", layer_id=lyr)
    b.add_connector("c3", "chr1", "east", "chr2", "west", "activation", layer_id=lyr)
    b.add_connector("c4", "p53", "north", "g1_box", "south", "inhibition", "curve", stroke="slot3", layer_id=lyr)
    b.add_connector("c5", "cdk", "north", "chr2", "south", "activation", "curve", layer_id=lyr)
    b.add_text("p_cdk", "+P Mitotic Entry", (128, 76), 7, bold=True, ink="slot3", layer_id=lyr)
    out.append(("pathways/pathway_cell_cycle_mitosis.figsmith", "pathway", b.build()))

    return out


def make_workflows(cat: Dict[str, Dict[str, Any]]) -> List[Tuple[str, str, Dict[str, Any]]]:
    """10 Workflows & Graphical Abstracts (including Cell 1200x1200, Elsevier 1328x531, and 100% CC0/PD Zero-Attr)."""
    out: List[Tuple[str, str, Dict[str, Any]]] = []

    # 21. Mouse Immunization Timeline
    b = SceneBuilder(cat, "tpl_workflow_mouse_immunization", "Preclinical Mouse Prime-Boost Immunization Timeline", "nature-2col", 86, "editorial")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Murine Prime-Boost Vaccine Study Timeline (Days 0-28)", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("mouse", "scidraw_2c0b8260_c57_mouse", (10, 26), 24, layer_id=lyr, name="C57BL/6 Cohort")
    b.add_icon("vial", "niaid_966", (48, 28), 16, layer_id=lyr, name="Day 0 Prime Dose")
    b.add_icon("syr", "healthicons_devices_syringe", (80, 28), 16, layer_id=lyr, name="Day 14 Boost")
    b.add_icon("blood", "bioicons_community_marcel_tisch_blood_sample_tube", (112, 26), 14, layer_id=lyr, name="Day 28 Serum Bleed")
    b.add_icon("ab", "bioicons_servier_servier_antibody_1", (144, 26), 18, layer_id=lyr, name="Neutralizing IgG Titer")
    b.add_connector("c1", "mouse", "east", "vial", "west", "transport", layer_id=lyr)
    b.add_connector("c2", "vial", "east", "syr", "west", "activation", layer_id=lyr)
    b.add_connector("c3", "syr", "east", "blood", "west", "transport", layer_id=lyr)
    b.add_connector("c4", "blood", "east", "ab", "west", "catalysis", layer_id=lyr)
    b.add_text("t0", "Day 0: Prime", (46, 56), 7, bold=True, layer_id=lyr)
    b.add_text("t14", "Day 14: Boost", (78, 56), 7, bold=True, layer_id=lyr)
    b.add_text("t28", "Day 28: ELISA / Neutralization", (112, 56), 7, bold=True, layer_id=lyr)
    out.append(("workflows/workflow_mouse_immunization_timeline.figsmith", "workflow-abstract", b.build()))

    # 22. scRNA-seq + Flow Cytometry Workflow
    b = SceneBuilder(cat, "tpl_workflow_scrnaseq_facs", "Tissue Dissociation to FACS & scRNA-seq Pipeline", "cell-2col", 92, "cell-vibrant")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Single-Cell Multi-Omics: Biopsy -> FACS -> scRNA-seq", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("lung", "niaid_231", (10, 26), 20, layer_id=lyr, name="Primary Tissue")
    b.add_labware("tube", "tube", (42, 26), 12, 22, 0.6, "slot1", layer_id=lyr, name="Single-Cell Suspension")
    b.add_icon("facs", "bioicons_community_derek_croote_flow_cytometer_cell_sorter", (68, 24), 22, layer_id=lyr, name="FACS Cell Sorter")
    b.add_icon("rnaseq", "niaid_764", (104, 24), 22, layer_id=lyr, name="scRNA-seq Library")
    b.add_icon("hist", "bioicons_community_marcel_tisch_sequence_histogram", (140, 26), 22, layer_id=lyr, name="Transcriptome Clusters")
    b.add_connector("c1", "lung", "east", "tube", "west", "transport", layer_id=lyr)
    b.add_connector("c2", "tube", "east", "facs", "west", "transport", layer_id=lyr)
    b.add_connector("c3", "facs", "east", "rnaseq", "west", "catalysis", layer_id=lyr)
    b.add_connector("c4", "rnaseq", "east", "hist", "west", "activation", layer_id=lyr)
    b.add_text("s1", "Enzymatic Digest", (36, 58), 7, layer_id=lyr)
    b.add_text("s2", "Live CD45+ Sort", (68, 58), 7, layer_id=lyr)
    b.add_text("s3", "UMAP & Differential Expr.", (130, 58), 7, layer_id=lyr)
    out.append(("workflows/workflow_scrnaseq_flow_cytometry.figsmith", "workflow-abstract", b.build()))

    # 23. 96-Well Dose-Response Plate Assay
    b = SceneBuilder(cat, "tpl_workflow_96well_dose_response", "96-Well High-Throughput Dose-Response Assay", "nature-2col", 102, "okabe-ito")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Serial Dilution -> 96-Well Plate -> 4PL IC50 Fit", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_labware("stock", "tube", (10, 26), 12, 24, 0.85, "slot1", layer_id=lyr, name="Compound Stock")
    b.add_icon("pip", "scidraw_8b47fc24_repeating_pipettor", (34, 24), 20, layer_id=lyr, name="Multichannel Pipettor")
    b.add_source("src_plate", "sigcurve", "data/assays/dose_96w.json", "plate", "plate_ic50", 54, 36, "plate", "plate", 600)
    b.add_microplate("plate96", 96, (66, 26), 54, source_id="src_plate", layer_id=lyr, name="96-Well Assay Plate")
    b.add_source("src_curve", "sigcurve", "data/assays/dose_4pl.csv", "plot", "ic50_fit", 46, 44, "svg", "plot", 600)
    b.add_linked_panel("curve", "src_curve", (130, 22), 46, 44, layer_id=lyr, name="SigCurve 4PL Curve")
    b.add_connector("c1", "stock", "east", "pip", "west", "transport", layer_id=lyr)
    b.add_connector("c2", "pip", "east", "plate96", "west", "transport", layer_id=lyr)
    b.add_connector("c3", "plate96", "east", "curve", "west", "catalysis", layer_id=lyr)
    b.add_text("note", "8-point 3-fold serial dilution (n = 3 technical replicates)", (10, 78), 7, layer_id=lyr)
    out.append(("workflows/workflow_96well_dose_response.figsmith", "workflow-abstract", b.build()))

    # 24. Western Blot + qPCR Dual Validation Workflow
    b = SceneBuilder(cat, "tpl_workflow_wb_qpcr", "Parallel Western Blot & RT-qPCR Validation Workflow", "elife", 96, "editorial")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Dual Protein (Western Blot) & Transcript (RT-qPCR) Validation", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_labware("lysate", "tube", (12, 34), 14, 26, 0.7, "slot2", layer_id=lyr, name="Split Cell Pellet")
    b.add_icon("wb", "niaid_580", (58, 18), 24, layer_id=lyr, name="Western Blot Transfer")
    b.add_icon("ab_det", "bioicons_servier_servier_antibody_1", (104, 20), 18, layer_id=lyr, name="Primary/HRP Antibody")
    b.add_icon("rna", "niaid_763", (58, 58), 20, layer_id=lyr, name="Total RNA Extraction")
    b.add_icon("qpcr", "bioicons_community_marcel_tisch_qpcr_plot", (104, 56), 24, layer_id=lyr, name="RT-qPCR Amplification")
    b.add_connector("c1", "lysate", "east", "wb", "west", "transport", "curve", layer_id=lyr)
    b.add_connector("c2", "wb", "east", "ab_det", "west", "binding", layer_id=lyr)
    b.add_connector("c3", "lysate", "east", "rna", "west", "transport", "curve", layer_id=lyr)
    b.add_connector("c4", "rna", "east", "qpcr", "west", "catalysis", layer_id=lyr)
    b.add_text("lbl_wb", "Protein Level (kDa)", (130, 30), 7.5, bold=True, layer_id=lyr)
    b.add_text("lbl_q", "2^-ΔΔCt Fold Change", (134, 68), 7.5, bold=True, layer_id=lyr)
    out.append(("workflows/workflow_western_blot_qpcr.figsmith", "workflow-abstract", b.build()))

    # 25. Cell Graphical Abstract (101.6 x 101.6 mm = exact 1200x1200 px @ 300 DPI)
    b = SceneBuilder(cat, "tpl_abstract_cell_1200", "Cell Graphical Abstract: Checkpoint Blockade", "cell-graphical-abstract", 101.6, "cell-vibrant")
    lyr = b.add_layer("layer_main", "Graphical Abstract")
    b.add_shape("hdr_bg", "rect", (4, 4), 93.6, 12, layer_id=lyr, name="Header Band", radius_mm=2, fill="slot1", stroke=None, opacity=0.14)
    b.add_text("title", "Checkpoint Blockade Restores Antitumor Immunity", (50.8, 12), 8, bold=True, align="center", layer_id=lyr)
    b.add_icon("ab", "bioicons_servier_servier_antibody_1", (43, 22), 14, layer_id=lyr, name="Anti-PD-1 mAb")
    b.add_icon("tcr", "niaid_891", (44, 42), 14, layer_id=lyr, name="TCR-MHC Synapse")
    b.add_membrane("mem", (10, 52), 81.6, -2.5, layer_id=lyr, name="Immune Synapse Bilayer", docks=[
        {"gapMm": 8.0, "iconId": "tcr", "side": "left", "t": 0.5},
    ])
    b.add_icon("ctl", "reactome_r_ico_012595", (14, 64), 20, layer_id=lyr, name="Activated CD8+ CTL")
    b.add_icon("tumor", "bioicons_servier_servier_cancerous_cell_1", (66, 64), 22, layer_id=lyr, name="Tumor Target Elimination")
    b.add_connector("c1", "ab", "south", "tcr", "extracellular", "inhibition", stroke="slot4", layer_id=lyr)
    b.add_connector("c2", "ctl", "east", "tumor", "west", "activation", layer_id=lyr)
    b.add_text("foot", "Durable Tumor Regression & Immune Memory", (50.8, 94), 7, bold=True, align="center", layer_id=lyr)
    out.append(("workflows/abstract_cell_graphical_1200x1200.figsmith", "workflow-abstract", b.build()))

    # 26. Elsevier Graphical Abstract (112.437 x 44.958 mm = exact 1328x531 px @ 300 DPI)
    b = SceneBuilder(cat, "tpl_abstract_elsevier_banner", "Elsevier Graphical Abstract: Mitochondrial Protection", "elsevier-graphical-abstract", 44.958, "editorial")
    lyr = b.add_layer("layer_main", "Graphical Abstract")
    b.add_icon("drug", "healthicons_medications_pill_1", (8, 14), 12, layer_id=lyr, name="Lead Compound")
    b.add_icon("mito", "niaid_352", (36, 12), 18, layer_id=lyr, name="Mitochondrial Stabilization")
    b.add_dna("dna", (62, 22), 20, layer_id=lyr, name="OXPHOS Gene Program", pitch_mm=6, amplitude_mm=1.6)
    b.add_icon("heart", "healthicons_body_heart_organ", (90, 12), 16, layer_id=lyr, name="Cardioprotection")
    b.add_connector("c1", "drug", "east", "mito", "west", "activation", layer_id=lyr)
    b.add_connector("c2", "mito", "east", "dna", "west", "activation", layer_id=lyr)
    b.add_connector("c3", "dna", "east", "heart", "west", "activation", layer_id=lyr)
    b.add_text("t1", "Compound", (14, 38), 6.5, bold=True, align="center", layer_id=lyr)
    b.add_text("t2", "OXPHOS Rescue", (58, 38), 6.5, bold=True, align="center", layer_id=lyr)
    b.add_text("t3", "Cardiac Recovery", (98, 38), 6.5, bold=True, align="center", layer_id=lyr)
    out.append(("workflows/abstract_elsevier_banner_1328x531.figsmith", "workflow-abstract", b.build()))

    # 27. Clinical Trial Cohort Schematic (CONSORT Flow)
    b = SceneBuilder(cat, "tpl_workflow_clinical_trial", "Translational Phase II Clinical Trial Cohort Flow", "pnas", 94, "nature-pastel")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Biomarker-Stratified Phase II Clinical Trial Schema", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("enroll", "niaid_216", (12, 24), 16, layer_id=lyr, name="Screened Patients (n=120)")
    b.add_icon("arm_a", "healthicons_medications_pill_1", (56, 20), 14, layer_id=lyr, name="Treatment Arm (n=60)")
    b.add_icon("arm_b", "healthicons_specialties_outpatient_department", (56, 54), 14, layer_id=lyr, name="Standard of Care (n=60)")
    b.add_icon("mon", "healthicons_devices_inpatient", (102, 34), 18, layer_id=lyr, name="Longitudinal Follow-Up")
    b.add_icon("ep", "healthicons_symbols_clinical_f", (144, 34), 16, layer_id=lyr, name="Primary PFS Endpoint")
    b.add_connector("c1", "enroll", "east", "arm_a", "west", "transport", "curve", layer_id=lyr)
    b.add_connector("c2", "enroll", "east", "arm_b", "west", "transport", "curve", layer_id=lyr)
    b.add_connector("c3", "arm_a", "east", "mon", "west", "activation", "curve", layer_id=lyr)
    b.add_connector("c4", "arm_b", "east", "mon", "west", "activation", "curve", layer_id=lyr)
    b.add_connector("c5", "mon", "east", "ep", "west", "catalysis", layer_id=lyr)
    b.add_text("l1", "1:1 Randomized", (30, 80), 8, bold=True, layer_id=lyr)
    out.append(("workflows/workflow_clinical_trial_cohort.figsmith", "workflow-abstract", b.build()))

    # 28. Organoid Assay Workflow
    b = SceneBuilder(cat, "tpl_workflow_organoid_assay", "Patient-Derived 3D Organoid Screening Workflow", "nature-2col", 94, "editorial")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Biopsy -> 3D Organoid Expansion -> High-Content Screening", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("dish", "scidraw_26b79ad6_petri_dish", (10, 26), 20, layer_id=lyr, name="Matrigel Seeding")
    b.add_icon("org1", "niaid_665", (46, 26), 20, layer_id=lyr, name="Organoid Expansion")
    b.add_microplate("plate24", 24, (82, 26), 44, source_id=None, layer_id=lyr, name="24-Well Drug Matrix")
    b.add_icon("scope", "bioicons_community_divakar_badal_inverted_microscope", (142, 24), 22, layer_id=lyr, name="High-Content Confocal")
    b.add_connector("c1", "dish", "east", "org1", "west", "activation", layer_id=lyr)
    b.add_connector("c2", "org1", "east", "plate24", "west", "transport", layer_id=lyr)
    b.add_connector("c3", "plate24", "east", "scope", "west", "catalysis", layer_id=lyr)
    b.add_text("t1", "Day 0-7 Culture", (44, 62), 7, bold=True, layer_id=lyr)
    b.add_text("t2", "72 h Compound Screen", (86, 62), 7, bold=True, layer_id=lyr)
    out.append(("workflows/workflow_organoid_assay.figsmith", "workflow-abstract", b.build()))

    # 29. Plasmid Cloning to Recombinant Protein Expression
    b = SceneBuilder(cat, "tpl_workflow_plasmid_cloning", "Molecular Cloning to Recombinant Protein Purification", "biorxiv", 94, "classic")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "PCR Insert -> Plasmid Assembly -> E. coli Expression -> BLI Assay", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_dna("pcr", (10, 34), 24, layer_id=lyr, name="PCR Amplicon", pitch_mm=7, amplitude_mm=1.8)
    b.add_icon("vec", "bioicons_community_emilyadaniel_plasmid_3", (44, 24), 18, layer_id=lyr, name="Expression Vector")
    b.add_icon("ecoli", "niaid_790", (76, 24), 18, layer_id=lyr, name="E. coli Transformation")
    b.add_icon("flask", "niaid_631", (108, 24), 16, layer_id=lyr, name="IPTG Shake Culture")
    b.add_icon("bli", "niaid_917", (140, 24), 22, layer_id=lyr, name="Purified Protein Kinetics")
    b.add_connector("c1", "pcr", "east", "vec", "west", "binding", layer_id=lyr)
    b.add_connector("c2", "vec", "east", "ecoli", "west", "transport", layer_id=lyr)
    b.add_connector("c3", "ecoli", "east", "flask", "west", "activation", layer_id=lyr)
    b.add_connector("c4", "flask", "east", "bli", "west", "catalysis", layer_id=lyr)
    b.add_text("lbl", "Zero-Attribution Open Lab Workflow (100% PD/CC0)", (8, 72), 7, bold=True, layer_id=lyr)
    out.append(("workflows/workflow_plasmid_cloning_expression.figsmith", "workflow-abstract", b.build()))

    # 30. Zero-Attribution CC0/PD-Only Graphical Abstract (100% zero_attribution_eligible!)
    b = SceneBuilder(cat, "tpl_abstract_zero_attr_cc0", "Zero-Attribution Graphical Abstract (100% CC0 / US-Gov-PD)", "cell-graphical-abstract", 101.6, "okabe-ito")
    lyr = b.add_layer("layer_main", "Zero-Attribution Abstract")
    b.add_shape("banner", "rect", (4, 4), 93.6, 12, layer_id=lyr, name="Header", radius_mm=2, fill="slot1", stroke=None, opacity=0.14)
    b.add_text("title", "Attribution-Free Preclinical Mechanism (CC0 / PD Only)", (50.8, 12), 7.5, bold=True, align="center", layer_id=lyr)
    b.add_icon("mouse", "bioicons_community_ben_murrell_mouse", (8, 22), 18, layer_id=lyr, name="Preclinical Model")
    b.add_icon("syr", "healthicons_devices_syringe", (34, 24), 14, layer_id=lyr, name="Therapeutic Dosing")
    b.add_icon("rec", "niaid_651", (64, 34), 14, layer_id=lyr, name="Target Receptor")
    b.add_membrane("pm", (48, 46), 46, -2.0, layer_id=lyr, name="Cell Membrane", docks=[
        {"gapMm": 8.0, "iconId": "rec", "side": "left", "t": 0.5},
    ])
    b.add_icon("mito", "niaid_352", (14, 64), 20, layer_id=lyr, name="Metabolic Rescue")
    b.add_icon("org", "niaid_665", (48, 64), 18, layer_id=lyr, name="Tissue Organoid Readout")
    b.add_icon("scope", "healthicons_devices_microscope", (76, 64), 16, layer_id=lyr, name="Imaging Endpoint")
    b.add_connector("c1", "mouse", "east", "syr", "west", "transport", layer_id=lyr)
    b.add_connector("c2", "syr", "east", "rec", "extracellular", "binding", layer_id=lyr)
    b.add_connector("c3", "rec", "intracellular", "org", "north", "activation", layer_id=lyr)
    b.add_connector("c4", "mito", "east", "org", "west", "activation", layer_id=lyr)
    b.add_connector("c5", "org", "east", "scope", "west", "catalysis", layer_id=lyr)
    b.add_text("foot", "Zero Mandatory Attribution · Patent & Commercial Ready", (50.8, 95), 6.5, bold=True, align="center", layer_id=lyr)
    out.append(("workflows/abstract_zero_attribution_cc0.figsmith", "workflow-abstract", b.build()))

    return out


def main() -> int:
    catalog = load_hero_catalog()
    all_templates = make_plates(catalog) + make_pathways(catalog) + make_workflows(catalog)
    assert len(all_templates) == 30, f"Expected 30 templates, got {len(all_templates)}"

    index_entries: List[Dict[str, Any]] = []
    for rel_path, mode, doc in all_templates:
        out_path = TEMPLATES_DIR / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

        credits = list(doc["attribution"].values())
        zero_attr = all(c["zero_attribution_eligible"] for c in credits)
        has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
        linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})

        index_entries.append({
            "bytes": len(canonical_bytes),
            "documentId": doc["documentId"],
            "file": rel_path,
            "hasCcBy3Warning": has_cc_by_3,
            "iconCount": sum(1 for n in doc["nodes"].values() if n["type"] == "icon"),
            "journalPreset": doc["journalPreset"],
            "linkedApps": linked_apps,
            "mode": mode,
            "nodeCount": len(doc["nodes"]),
            "sha256": hashlib.sha256(canonical_bytes).hexdigest(),
            "title": doc["title"],
            "uniqueCredits": len(credits),
            "zeroAttributionEligible": zero_attr,
        })

    index_obj = {
        "schemaVersion": "figsmith.templates_index.v1",
        "totalTemplates": len(index_entries),
        "byMode": {
            "manuscript-plate": sum(1 for e in index_entries if e["mode"] == "manuscript-plate"),
            "pathway": sum(1 for e in index_entries if e["mode"] == "pathway"),
            "workflow-abstract": sum(1 for e in index_entries if e["mode"] == "workflow-abstract"),
        },
        "zeroAttributionTemplateCount": sum(1 for e in index_entries if e["zeroAttributionEligible"]),
        "templates": index_entries,
    }
    index_path = TEMPLATES_DIR / "index.json"
    index_path.write_bytes(to_canonical_bytes(index_obj))
    print(
        f"Generated {len(index_entries)} V1.0 starter templates -> {TEMPLATES_DIR} "
        f"(zero-attribution={index_obj['zeroAttributionTemplateCount']}/30, index={index_path})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
