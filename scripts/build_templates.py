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

REPO_ROOT = Path(__file__).resolve().parents[1]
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
        strands: Tuple[str, str] = ("slot1", "slot4"),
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

    def add_data_plot(
        self,
        nid: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        height_mm: float,
        plot_kind: str,
        series: List[Dict[str, Any]],
        layer_id: Optional[str] = None,
        name: Optional[str] = None,
        title: Optional[str] = None,
        x_label: Optional[str] = None,
        y_label: Optional[str] = None,
        x_range: Optional[Tuple[float, float]] = None,
        y_range: Optional[Tuple[float, float]] = None,
        reference_lines: Optional[List[Dict[str, Any]]] = None,
        show_individuals: bool = True,
        show_legend: bool = True,
        show_trend: bool = False,
        font_size_pt: Optional[float] = None,
    ) -> str:
        min_safe_pt = max(float(self.spec["minFontPt"]) + 1.0, 7.0)
        fpt = float(font_size_pt) if font_size_pt is not None else min_safe_pt
        assert fpt >= float(self.spec["minFontPt"]), f"{nid} fontSizePt {fpt} < minFontPt"
        node: Dict[str, Any] = {
            **self._base(nid, name or title or f"Plot ({plot_kind})"),
            "fontSizePt": fpt,
            "heightMm": height_mm,
            "originMm": [origin_mm[0], origin_mm[1]],
            "plotKind": plot_kind,
            "rotationDeg": 0,
            "scale": 1,
            "series": series,
            "showIndividuals": bool(show_individuals),
            "showLegend": bool(show_legend),
            "showTrend": bool(show_trend),
            "type": "data_plot",
            "widthMm": width_mm,
        }
        if title is not None:
            node["title"] = title
        if x_label is not None:
            node["xLabel"] = x_label
        if y_label is not None:
            node["yLabel"] = y_label
        if x_range is not None:
            node["xRange"] = [x_range[0], x_range[1]]
        if y_range is not None:
            node["yRange"] = [y_range[0], y_range[1]]
        if reference_lines is not None:
            node["referenceLines"] = reference_lines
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
                    wells.append({"fill": "#D55E00", "status": "overflow", "value": None})
                else:
                    # Realistic sigmoidal dose-response gradient across columns (Okabe-Ito CVD-safe fills)
                    norm = round(1.0 / (1.0 + math.exp(-0.8 * (c - cols / 2.0))), 4)
                    fill = "#0072B2" if norm > 0.66 else ("#E69F00" if norm > 0.33 else "#CC79A7")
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


def _dose_response_series(
    label_a: str = "Drug A (IC50 18 nM)",
    label_b: str = "Vehicle / Control",
    ic50_log: float = -7.75,
) -> List[Dict[str, Any]]:
    xs = [-10.0, -9.5, -9.0, -8.5, -8.0, -7.5, -7.0, -6.5, -6.0]
    pts_a = []
    pts_b = []
    for x in xs:
        y = round(100.0 / (1.0 + 10.0 ** ((x - ic50_log) * 1.15)), 2)
        sd = round(max(1.8, 0.06 * y + 1.5), 2)
        pts_a.append({"x": x, "y": y, "yHigh": round(min(105.0, y + sd), 2), "yLow": round(max(0.0, y - sd), 2)})
        yb = round(97.0 - 0.8 * (x + 10.0), 2)
        pts_b.append({"x": x, "y": yb, "yHigh": round(min(105.0, yb + 2.5), 2), "yLow": round(max(0.0, yb - 2.5), 2)})
    return [
        {"color": "#0072B2", "id": "treated", "label": label_a, "points": pts_a, "shape": "circle"},
        {"color": "#D55E00", "id": "control", "label": label_b, "points": pts_b, "shape": "square"},
    ]


def _gated_scatter_series(
    label_pos: str = "Gated Positive (68%)",
    label_neg: str = "Background (32%)",
) -> List[Dict[str, Any]]:
    pts_neg = [
        {"x": 1.1, "y": 1.2}, {"x": 1.4, "y": 1.6}, {"x": 1.8, "y": 1.3},
        {"x": 2.0, "y": 1.9}, {"x": 1.5, "y": 2.1}, {"x": 2.2, "y": 1.5},
        {"x": 1.3, "y": 1.8}, {"x": 1.9, "y": 2.2},
    ]
    pts_pos = [
        {"x": 3.4, "y": 3.6}, {"x": 3.8, "y": 4.1}, {"x": 4.2, "y": 3.9},
        {"x": 4.0, "y": 4.5}, {"x": 3.6, "y": 4.3}, {"x": 4.4, "y": 4.2},
        {"x": 3.9, "y": 3.7}, {"x": 4.5, "y": 4.6},
    ]
    return [
        {"color": "#0072B2", "id": "gated_pos", "label": label_pos, "points": pts_pos, "shape": "circle"},
        {"color": "#D55E00", "id": "background", "label": label_neg, "points": pts_neg, "shape": "triangle"},
    ]


def _bar_points_series(
    label_a: str = "Control",
    label_b: str = "Treated",
) -> List[Dict[str, Any]]:
    return [
        {
            "color": "#0072B2",
            "id": "ctrl",
            "label": label_a,
            "points": [
                {"x": 1, "y": 1.0, "yHigh": 1.18, "yLow": 0.82},
                {"x": 2, "y": 1.05, "yHigh": 1.22, "yLow": 0.88},
                {"x": 3, "y": 0.98, "yHigh": 1.15, "yLow": 0.81},
            ],
            "shape": "circle",
        },
        {
            "color": "#D55E00",
            "id": "trt",
            "label": label_b,
            "points": [
                {"x": 1, "y": 2.4, "yHigh": 2.75, "yLow": 2.05},
                {"x": 2, "y": 3.8, "yHigh": 4.2, "yLow": 3.4},
                {"x": 3, "y": 5.1, "yHigh": 5.55, "yLow": 4.65},
            ],
            "shape": "square",
        },
    ]


def make_plates(cat: Dict[str, Dict[str, Any]]) -> List[Tuple[str, str, Dict[str, Any]]]:
    """10 Manuscript Multi-Panel Plates covering Nature, Science, Cell, PNAS, eLife, PLOS PACE, NIH R01.
    Every panel is self-contained (native DataBoundPlotNode + vector/icon/microplate scaffolds) so all
    shipped templates load and pass strict Reviewer #2 audit (FIG-001..FIG-015) out of the box."""
    out: List[Tuple[str, str, Dict[str, Any]]] = []

    # 1. Nature 1-col: CRISPR Construct + Editing Efficiency + Quantitative Knockdown (a, b, c)
    b = SceneBuilder(cat, "tpl_plate_nature_1col_crispr", "Nature 1-Col: CRISPR Editing & Validation", "nature-1col", 142, "editorial", caption_panel_refs=["a", "b", "c"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_plasmid", "bioicons_servier_servier_plasmid", (8, 12), 16),
        b.add_dna("a_dna", (30, 18), 46, strands=("slot1", "slot4")),
        b.add_connector("a_conn", "a_plasmid", "east", "a_dna", "west", "catalysis"),
        b.add_text("a_lbl", "Cas9 / sgRNA Locus Cleavage", (8, 34), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "a", (3, 3, 83, 38), c_a, lyr)
    c_b = [
        b.add_shape("b_vec_bg", "rect", (5, 48), 79, 36, name="Construct Frame", radius_mm=1.5, fill="#F8FAFC", stroke="stroke", stroke_pt=0.6),
        b.add_icon("b_vec_ic", "bioicons_servier_servier_plasmid", (9, 53), 18, name="pX459 Vector"),
        b.add_dna("b_vec_dna", (32, 62), 46, name="U6-sgRNA / SpCas9 Cassette", pitch_mm=9, amplitude_mm=2.0, strands=("slot1", "slot4")),
        b.add_connector("b_vec_c", "b_vec_ic", "east", "b_vec_dna", "west", "catalysis"),
        b.add_text("b_lbl", "pX459 U6-sgRNA / SpCas9 Construct", (6, 89), 6.5, bold=True),
    ]
    b.add_panel_group("panel_b", "b", (3, 44, 83, 48), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_plot", (5, 99), 79, 38, "bar_points",
            _bar_points_series("sgNTC", "sgTarget KO"),
            title="CRISPR Knockout Efficiency",
            x_label="Clone (n = 3)",
            y_label="Indel / Fold",
            x_range=(0.5, 3.5),
            y_range=(0.0, 6.0),
            font_size_pt=6.5,
        ),
    ]
    b.add_panel_group("panel_c", "c", (3, 95, 83, 44), c_c, lyr)
    out.append(("plates/plate_nature_1col_crispr_blot.figsmith", "manuscript-plate", b.build()))

    # 2. Nature 2-col: 4-Panel TME Multi-Omics Plate (a, b, c, d)
    b = SceneBuilder(cat, "tpl_plate_nature_2col_tme", "Nature 2-Col: Tumor Microenvironment Multi-Omics", "nature-2col", 150, "editorial", caption_panel_refs=["a", "b", "c", "d"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_tumor", "bioicons_servier_servier_cancerous_cell_1", (10, 14), 24),
        b.add_icon("a_ctl", "bioicons_servier_servier_t_lymphocyte", (54, 14), 22),
        b.add_connector("a_kill", "a_ctl", "west", "a_tumor", "east", "inhibition"),
        b.add_text("a_lbl", "CD8+ TIL Cytolysis in TME", (10, 56), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "a", (3, 3, 86, 68), c_a, lyr)
    c_b = [
        b.add_data_plot(
            "b_flow", (96, 10), 80, 58, "scatter",
            _gated_scatter_series("CD8+ IFN-γ+ (68%)", "CD8+ Resting"),
            title="TIL Intracellular Cytokine Gate",
            x_label="CD8-BV421 (log10 MFI)",
            y_label="IFN-γ-PE (log10 MFI)",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            reference_lines=[{"axis": "x", "color": "#475569", "dashed": True, "label": "Gate", "value": 2.7}],
            font_size_pt=7.0,
        ),
    ]
    b.add_panel_group("panel_b", "b", (93, 3, 87, 68), c_b, lyr)
    c_c = [
        b.add_shape("c_fov", "rect", (6, 82), 80, 54, name="Spatial IF Field", radius_mm=1.5, fill="#0F172A", stroke="stroke", stroke_pt=0.6),
        b.add_icon("c_t1", "bioicons_servier_servier_cancerous_cell_1", (14, 92), 20, name="Tumor Nest"),
        b.add_icon("c_cd8", "bioicons_servier_servier_t_lymphocyte", (48, 94), 18, name="CD8+ Infiltrate"),
        b.add_shape("c_sbar", "line", (64, 130), 16, 0, name="50 um Scale Bar", fill=None, stroke="#FFFFFF", stroke_pt=1.5),
        b.add_text("c_slbl", "50 µm (Spatial IF)", (52, 128), 6.5, bold=True, ink="#FFFFFF"),
        b.add_text("c_cap", "Spatial Immunofluorescence (CD8 / PanCK)", (6, 142), 7, bold=True),
    ]
    b.add_panel_group("panel_c", "c", (3, 75, 86, 71), c_c, lyr)
    c_d = [
        b.add_data_plot(
            "d_curve", (96, 82), 80, 60, "dose_response",
            _dose_response_series("Anti-PD-1 + Drug", "Isotype Control"),
            title="Checkpoint Blockade 4PL Potency",
            x_label="log10 [Antibody] (M)",
            y_label="Tumor Viability (%)",
            x_range=(-10.2, -5.8),
            y_range=(0.0, 110.0),
            reference_lines=[{"axis": "y", "color": "#475569", "dashed": True, "label": "IC50", "value": 50.0}],
            font_size_pt=7.0,
        ),
    ]
    b.add_panel_group("panel_d", "d", (93, 75, 87, 71), c_d, lyr)
    out.append(("plates/plate_nature_2col_tme_multiomics.figsmith", "manuscript-plate", b.build()))

    # 3. Science 1-col: Compact Single-Cell Sorting Plate (A, B)
    b = SceneBuilder(cat, "tpl_plate_science_1col_sc", "Science 1-Col: Single-Cell Isolation & Gate", "science-1col", 125, "okabe-ito", caption_panel_refs=["A", "B"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_sorter", "niaid_160", (6, 12), 18),
        b.add_icon("a_seq", "niaid_764", (32, 14), 18),
        b.add_connector("a_arr", "a_sorter", "east", "a_seq", "west", "transport"),
        b.add_text("a_lbl", "FACS -> scRNA-seq", (6, 44), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 53, 52), c_a, lyr)
    c_b = [
        b.add_data_plot(
            "b_gate", (4, 65), 49, 54, "scatter",
            _gated_scatter_series("Singlets (94%)", "Doublets"),
            title="FACS Singlet Gate",
            x_label="FSC-A",
            y_label="FSC-H",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            font_size_pt=6.5,
        ),
    ]
    b.add_panel_group("panel_b", "B", (2, 57, 53, 65), c_b, lyr)
    out.append(("plates/plate_science_1col_single_cell.figsmith", "manuscript-plate", b.build()))

    # 4. Science 2-col: Gene Therapy AAV Construct, Tissue Tropism & 96-Well Potency (A, B, C, D)
    b = SceneBuilder(cat, "tpl_plate_science_2col_aav", "Science 2-Col: AAV Vector & Liver Potency", "science-2col", 148, "editorial", caption_panel_refs=["A", "B", "C", "D"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_shape("a_bg", "rect", (4, 10), 54, 46, name="AAV8 Vector Box", radius_mm=1.5, fill="#F8FAFC", stroke="stroke", stroke_pt=0.6),
        b.add_icon("a_pl", "bioicons_servier_servier_plasmid", (7, 16), 16, name="AAV8 ITR Plasmid"),
        b.add_dna("a_dna", (27, 25), 28, name="TBG-Transgene Cassette", pitch_mm=8, amplitude_mm=1.8, strands=("slot1", "slot4")),
        b.add_connector("a_c", "a_pl", "east", "a_dna", "west", "catalysis"),
        b.add_text("a_lbl", "AAV8-TBG Transgene Vector", (5, 62), 6.5, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 57, 66), c_a, lyr)
    c_b = [
        b.add_data_plot(
            "b_hist", (64, 10), 54, 52, "bar_points",
            _bar_points_series("PBS Vehicle", "AAV8-GFP"),
            title="Hepatic Transduction",
            x_label="Dose Cohort",
            y_label="GFP+ Area (%)",
            x_range=(0.5, 3.5),
            y_range=(0.0, 6.0),
            font_size_pt=6.5,
        ),
    ]
    b.add_panel_group("panel_b", "B", (62, 2, 57, 66), c_b, lyr)
    c_c = [
        b.add_microplate("c_plate", 96, (5, 84), 52, source_id=None, name="96-Well Transgene ELISA"),
        b.add_text("c_lbl", "Transgene ELISA (96-well)", (5, 132), 7),
    ]
    b.add_panel_group("panel_c", "C", (2, 72, 57, 72), c_c, lyr)
    c_d = [
        b.add_data_plot(
            "d_plot", (64, 82), 54, 56, "dose_response",
            _dose_response_series("AAV8 Potency", "Null Vector"),
            title="EC50 Vector Potency",
            x_label="log10 MOI (vg/cell)",
            y_label="Activity (%)",
            x_range=(-10.2, -5.8),
            y_range=(0.0, 110.0),
            font_size_pt=6.5,
        ),
    ]
    b.add_panel_group("panel_d", "D", (62, 72, 57, 72), c_d, lyr)
    out.append(("plates/plate_science_2col_gene_therapy.figsmith", "manuscript-plate", b.build()))

    # 5. Cell 1-col: Organoid Drug Screen (A, B, C)
    b = SceneBuilder(cat, "tpl_plate_cell_1col_organoid", "Cell 1-Col: Patient Organoid Screen", "cell-1col", 156, "cell-vibrant", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_org", "niaid_665", (8, 13), 18),
        b.add_icon("a_drug", "bioicons_servier_servier_drug_capsule_1", (34, 15), 14),
        b.add_icon("a_scope", "niaid_86", (56, 13), 18),
        b.add_connector("a_c1", "a_org", "east", "a_drug", "west", "binding"),
        b.add_connector("a_c2", "a_drug", "east", "a_scope", "west", "transport"),
        b.add_text("a_lbl", "3D Organoid Perturbation", (8, 38), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 81, 42), c_a, lyr)
    c_b = [
        b.add_shape("b_fov", "rect", (5, 55), 75, 42, name="Confocal Projection Frame", radius_mm=1.5, fill="#0F172A", stroke="stroke", stroke_pt=0.6),
        b.add_icon("b_org1", "niaid_665", (15, 62), 20, name="Vehicle Organoid"),
        b.add_icon("b_org2", "niaid_665", (48, 65), 14, name="Treated Organoid"),
        b.add_shape("b_sbar", "line", (58, 92), 16, 0, name="25 um Scale Bar", fill=None, stroke="#FFFFFF", stroke_pt=1.5),
        b.add_text("b_slbl", "25 µm", (61, 90), 7, bold=True, ink="#FFFFFF"),
    ]
    b.add_panel_group("panel_b", "B", (2, 47, 81, 55), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_plot", (5, 111), 75, 40, "dose_response",
            _dose_response_series("Patient Organoid", "DMSO Control"),
            title="Organoid Viability 4PL Curve",
            x_label="log10 [Compound] (M)",
            y_label="Viability (%)",
            x_range=(-10.2, -5.8),
            y_range=(0.0, 110.0),
            font_size_pt=7.0,
        ),
    ]
    b.add_panel_group("panel_c", "C", (2, 105, 81, 49), c_c, lyr)
    out.append(("plates/plate_cell_1col_organoid_screen.figsmith", "manuscript-plate", b.build()))

    # 6. Cell 2-col: CAR-T Immunotherapy Atlas (A, B, C, D)
    b = SceneBuilder(cat, "tpl_plate_cell_2col_cart", "Cell 2-Col: CAR-T Immunotherapy Atlas", "cell-2col", 162, "cell-vibrant", caption_panel_refs=["A", "B", "C", "D"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_ctl", "bioicons_servier_servier_t_lymphocyte", (10, 18), 22),
        b.add_icon("a_tcr", "niaid_891", (38, 18), 16),
        b.add_icon("a_tumor", "bioicons_servier_servier_cancerous_cell_1", (58, 18), 22),
        b.add_connector("a_c1", "a_ctl", "east", "a_tcr", "west", "binding"),
        b.add_connector("a_c2", "a_tcr", "east", "a_tumor", "west", "activation"),
        b.add_text("a_lbl", "CAR Synapse Engagement", (10, 58), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 83, 72), c_a, lyr)
    c_b = [
        b.add_shape("b_bg", "rect", (91, 13), 79, 52, name="Lentiviral CAR Frame", radius_mm=1.5, fill="#F8FAFC", stroke="stroke", stroke_pt=0.6),
        b.add_icon("b_pl", "bioicons_servier_servier_plasmid", (96, 22), 20, name="CD19 CAR Vector"),
        b.add_dna("b_dna", (122, 34), 42, name="EF1a-scFv-41BB-CD3z", pitch_mm=9, amplitude_mm=2.0, strands=("slot1", "slot2")),
        b.add_connector("b_c", "b_pl", "east", "b_dna", "west", "catalysis"),
        b.add_text("b_lbl", "Lentiviral CD19-41BB-CD3z CAR", (95, 70), 7, bold=True),
    ]
    b.add_panel_group("panel_b", "B", (88, 2, 84, 72), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_flow", (5, 90), 78, 66, "scatter",
            _gated_scatter_series("CD107a+ CAR-T (72%)", "Untransduced"),
            title="CAR-T Degranulation (CD107a)",
            x_label="CAR-APC (log10 MFI)",
            y_label="CD107a-BV421 (log10 MFI)",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            font_size_pt=7.0,
        ),
    ]
    b.add_panel_group("panel_c", "C", (2, 78, 83, 81), c_c, lyr)
    c_d = [
        b.add_data_plot(
            "d_img", (91, 90), 79, 66, "dose_response",
            _dose_response_series("CD19 CAR-T", "UTD T Cells"),
            title="Specific Tumor Cytolysis",
            x_label="log10 E:T Ratio",
            y_label="Target Lysis (%)",
            x_range=(-10.2, -5.8),
            y_range=(0.0, 110.0),
            font_size_pt=7.0,
        ),
    ]
    b.add_panel_group("panel_d", "D", (88, 78, 84, 81), c_d, lyr)
    out.append(("plates/plate_cell_2col_immunotherapy_atlas.figsmith", "manuscript-plate", b.build()))

    # 7. PNAS: Cortical Pyramidal Neuron Circuit (A, B, C)
    b = SceneBuilder(cat, "tpl_plate_pnas_neuro", "PNAS: Cortical Circuit & Two-Photon Imaging", "pnas", 142, "nature-pastel", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_pyr", "niaid_424", (12, 16), 28),
        b.add_icon("a_ch", "bioicons_servier_servier_calciumsensing_receptor", (50, 26), 18),
        b.add_connector("a_c1", "a_pyr", "east", "a_ch", "west", "activation"),
        b.add_text("a_lbl", "Layer 5 Pyramidal Ca2+ Influx", (8, 62), 8, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 84, 68), c_a, lyr)
    c_b = [
        b.add_shape("b_fov", "rect", (92, 11), 82, 52, name="2P GCaMP6f FOV", radius_mm=1.5, fill="#0F172A", stroke="stroke", stroke_pt=0.6),
        b.add_icon("b_n1", "niaid_424", (100, 15), 18, name="GCaMP6f Soma 1"),
        b.add_icon("b_n2", "niaid_424", (132, 15), 16, name="GCaMP6f Soma 2"),
        b.add_shape("b_sbar", "line", (152, 59), 16, 0, name="50 um Scale Bar", fill=None, stroke="#FFFFFF", stroke_pt=1.5),
        b.add_text("b_slbl", "50 µm (2P)", (150, 56), 7, bold=True, ink="#FFFFFF"),
    ]
    b.add_panel_group("panel_b", "B", (89, 2, 87, 68), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_trace", (5, 84), 168, 52, "dose_response",
            _dose_response_series("GCaMP6f Stimulated", "Baseline"),
            title="Cortical Ca2+ Transient Kinetics (ΔF/F0)",
            x_label="Time (s, log-spaced)",
            y_label="ΔF / F0 (%)",
            x_range=(-10.2, -5.8),
            y_range=(0.0, 110.0),
            font_size_pt=7.5,
        ),
    ]
    b.add_panel_group("panel_c", "C", (2, 74, 174, 65), c_c, lyr)
    out.append(("plates/plate_pnas_neuro_circuit.figsmith", "manuscript-plate", b.build()))

    # 8. eLife: Host-Pathogen Ultrastructure & Immune Response (A, B, C, D)
    b = SceneBuilder(cat, "tpl_plate_elife_pathogen", "eLife: Viral Ultrastructure & Host Immunity", "elife", 150, "editorial", caption_panel_refs=["A", "B", "C", "D"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_vir", "niaid_967", (12, 16), 20),
        b.add_icon("a_rec", "niaid_945", (40, 16), 16),
        b.add_icon("a_dc", "bioicons_servier_servier_dendritic_cell_1", (62, 16), 20),
        b.add_connector("a_c1", "a_vir", "east", "a_rec", "west", "binding"),
        b.add_connector("a_c2", "a_rec", "east", "a_dc", "west", "activation"),
        b.add_text("a_lbl", "Viral Entry & Innate Sensing", (10, 56), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 86, 68), c_a, lyr)
    c_b = [
        b.add_shape("b_fov", "rect", (94, 11), 82, 54, name="Cryo-TEM Micrograph Frame", radius_mm=1.5, fill="#0F172A", stroke="stroke", stroke_pt=0.6),
        b.add_icon("b_v1", "niaid_967", (106, 20), 22, name="Enveloped Virion 1"),
        b.add_icon("b_v2", "niaid_484", (142, 22), 20, name="Budding Virion"),
        b.add_shape("b_sbar", "line", (154, 60), 16, 0, name="200 nm Scale Bar", fill=None, stroke="#FFFFFF", stroke_pt=1.5),
        b.add_text("b_slbl", "200 nm", (154, 57), 7, bold=True, ink="#FFFFFF"),
    ]
    b.add_panel_group("panel_b", "B", (91, 2, 87, 68), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_flow", (5, 84), 80, 60, "scatter",
            _gated_scatter_series("Ly6G+ Neutrophils", "Alveolar Mac."),
            title="Lung Myeloid Infiltrate",
            x_label="CD11b (log10 MFI)",
            y_label="Ly6G (log10 MFI)",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            font_size_pt=7.0,
        ),
    ]
    b.add_panel_group("panel_c", "C", (2, 74, 86, 73), c_c, lyr)
    c_d = [
        b.add_data_plot(
            "d_sig", (94, 84), 82, 60, "bar_points",
            _bar_points_series("Mock", "Infected (PFU)"),
            title="Lung Viral Titer Kinetics",
            x_label="Days Post-Infection",
            y_label="log10 PFU/mL",
            x_range=(0.5, 3.5),
            y_range=(0.0, 6.0),
            font_size_pt=7.0,
        ),
    ]
    b.add_panel_group("panel_d", "D", (91, 74, 87, 73), c_d, lyr)
    out.append(("plates/plate_elife_host_pathogen.figsmith", "manuscript-plate", b.build()))

    # 9. PLOS PACE: Quantitative Assay Plate Validation (A, B, C; >=9 pt safe font!)
    b = SceneBuilder(cat, "tpl_plate_plos_pace_assay", "PLOS PACE: High-Throughput Assay Validation", "plos-pace", 158, "okabe-ito", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_labware("a_tube", "tube", (10, 14), 12, 24, 0.7, "slot1", name="Sample Tube"),
        b.add_icon("a_pip", "niaid_408", (34, 12), 22),
        b.add_icon("a_ab", "bioicons_servier_servier_antibody_1", (68, 14), 20),
        b.add_connector("a_c1", "a_tube", "east", "a_pip", "west", "transport"),
        b.add_connector("a_c2", "a_pip", "east", "a_ab", "west", "binding"),
        b.add_text("a_lbl", "Automated ELISA Prep", (10, 44), 9.5, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 128, 46), c_a, lyr)
    c_b = [
        b.add_microplate("b_plate", 96, (5, 64), 58, source_id=None, name="96-Well QC Assay Plate"),
        b.add_text("b_lbl", "Z' = 0.84 Assay Plate", (5, 110), 9),
    ]
    b.add_panel_group("panel_b", "B", (2, 52, 64, 102), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_curve", (71, 63), 56, 86, "dose_response",
            _dose_response_series("4PL Standard", "Blank"),
            title="ELISA Standard Curve",
            x_label="log10 Conc (M)",
            y_label="OD450 (%)",
            x_range=(-10.2, -5.8),
            y_range=(0.0, 110.0),
            font_size_pt=9.0,
        ),
    ]
    b.add_panel_group("panel_c", "C", (68, 52, 62, 102), c_c, lyr)
    out.append(("plates/plate_plos_pace_assay_validation.figsmith", "manuscript-plate", b.build()))

    # 10. NIH R01: Specific Aims Overview (A, B, C; Okabe-Ito CVD-safe)
    b = SceneBuilder(cat, "tpl_plate_nih_r01_aims", "NIH R01: Specific Aims Experimental Roadmap", "nih-r01", 148, "okabe-ito", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_text("a_hdr", "Aim 1: Genetic Tooling", (5, 16), 9, bold=True),
        b.add_shape("a_box", "rect", (5, 24), 54, 110, name="Aim 1 Construct Card", radius_mm=1.5, fill="#F8FAFC", stroke="stroke", stroke_pt=0.6),
        b.add_icon("a_pl", "bioicons_servier_servier_plasmid", (22, 34), 20, name="Reporter Plasmid"),
        b.add_dna("a_dna", (11, 82), 42, name="Knock-In Locus", pitch_mm=10, amplitude_mm=2.2, strands=("slot1", "slot6")),
        b.add_connector("a_c", "a_pl", "south", "a_dna", "north", "catalysis"),
        b.add_text("a_cap", "CRISPR Reporter Knock-In", (10, 118), 7.5, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 60, 142), c_a, lyr)
    c_b = [
        b.add_text("b_hdr", "Aim 2: In Vivo Phenotype", (68, 16), 9, bold=True),
        b.add_data_plot(
            "b_img", (68, 24), 56, 54, "bar_points",
            _bar_points_series("WT Cohort", "KO Cohort"),
            title="Histology Score",
            x_label="Age (wk)",
            y_label="Pathology Index",
            x_range=(0.5, 3.5),
            y_range=(0.0, 6.0),
            font_size_pt=7.0,
        ),
        b.add_data_plot(
            "b_flow", (68, 84), 56, 54, "scatter",
            _gated_scatter_series("Activated", "Naive"),
            title="Cohort Flow Gate",
            x_label="Marker A",
            y_label="Marker B",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            font_size_pt=7.0,
        ),
    ]
    b.add_panel_group("panel_b", "B", (65, 2, 61, 142), c_b, lyr)
    c_c = [
        b.add_text("c_hdr", "Aim 3: Preclinical Efficacy", (132, 16), 9, bold=True),
        b.add_data_plot(
            "c_sig", (132, 24), 55, 114, "dose_response",
            _dose_response_series("Lead Therapy", "Vehicle"),
            title="In Vivo Efficacy Curve",
            x_label="log10 Dose (mg/kg)",
            y_label="Response (%)",
            x_range=(-10.2, -5.8),
            y_range=(0.0, 110.0),
            font_size_pt=7.5,
        ),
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
    b.add_icon("cyto_rec", "niaid_438", (118, 22), 16, layer_id=lyr, name="Cytokine Receptor")
    b.add_membrane("pm", (12, 36), 158, -4.0, layer_id=lyr, name="T-Cell Plasma Membrane", docks=[
        {"gapMm": 10.0, "iconId": "tcr_rec", "side": "left", "t": 0.34},
        {"gapMm": 9.0, "iconId": "cyto_rec", "side": "left", "t": 0.72},
    ])
    b.add_icon("cd8", "niaid_342", (36, 48), 12, layer_id=lyr, name="CD8 Coreceptor")
    b.add_icon("sig1", "niaid_765", (64, 56), 16, layer_id=lyr, name="ZAP70 / LAT Kinase")
    b.add_icon("sig2", "niaid_873", (112, 56), 16, layer_id=lyr, name="STAT5 Effector")
    b.add_dna("dna_nuc", (52, 92), 82, layer_id=lyr, name="IL-2 / IFNG Promoter DNA")
    b.add_connector("c1", "tcr_rec", "intracellular", "sig1", "north", "activation", "straight", layer_id=lyr)
    b.add_connector("c2", "cd8", "east", "sig1", "west", "catalysis", "straight", layer_id=lyr)
    b.add_connector("c3", "cyto_rec", "intracellular", "sig2", "north", "activation", "straight", layer_id=lyr)
    b.add_connector("c4", "sig1", "south", "dna_nuc", "west", "activation", "curve", layer_id=lyr)
    b.add_connector("c5", "sig2", "south", "dna_nuc", "east", "activation", "curve", layer_id=lyr)
    b.add_text("p_badge", "+P", (74, 50), 7, bold=True, ink="#B42318", layer_id=lyr)
    b.add_text("p_badge2", "+P", (124, 50), 7, bold=True, ink="#B42318", layer_id=lyr)
    b.add_text("nuc_lbl", "NFAT / NF-κB Cytokine Transcription", (60, 105), 7, layer_id=lyr)
    out.append(("pathways/pathway_cart_tcr_signaling.figsmith", "pathway", b.build()))

    # 12. CRISPR-Cas9 Genome Editing
    b = SceneBuilder(cat, "tpl_pathway_crispr_cas9", "CRISPR-Cas9 Double-Strand Break: NHEJ vs HDR", "nature-2col", 108, "cell-vibrant")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "CRISPR-Cas9 RNP Cleavage & Repair Outcomes", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("plasmid", "bioicons_servier_servier_plasmid", (14, 22), 20, layer_id=lyr, name="CRISPR Plasmid")
    b.add_icon("sgrna", "niaid_763", (48, 24), 18, layer_id=lyr, name="sgRNA Guide")
    b.add_icon("cas9", "niaid_765", (82, 22), 20, layer_id=lyr, name="SpCas9 Endonuclease")
    b.add_dna("dna_target", (114, 32), 56, layer_id=lyr, name="Target Genomic DNA", strands=("slot1", "slot2"))
    b.add_dna("dna_nhej", (28, 82), 54, layer_id=lyr, name="NHEJ Indel Knockout", strands=("slot3", "slot4"))
    b.add_dna("dna_hdr", (106, 82), 58, layer_id=lyr, name="HDR Precision Knock-In", strands=("slot1", "slot2"))
    b.add_connector("c1", "plasmid", "east", "sgrna", "west", "catalysis", layer_id=lyr)
    b.add_connector("c2", "sgrna", "east", "cas9", "west", "binding", layer_id=lyr)
    b.add_connector("c3", "cas9", "east", "dna_target", "west", "catalysis", layer_id=lyr)
    b.add_connector("c4", "dna_target", "south", "dna_nhej", "north", "activation", "curve", layer_id=lyr)
    b.add_connector("c5", "dna_target", "south", "dna_hdr", "north", "activation", "curve", layer_id=lyr)
    b.add_text("lbl_nhej", "NHEJ -> Indels / Gene KO", (28, 96), 7, bold=True, ink="#0F766E", layer_id=lyr)
    b.add_text("lbl_hdr", "HDR (+ Donor Template) -> Precision Edit", (104, 96), 7, bold=True, ink="slot1", layer_id=lyr)
    out.append(("pathways/pathway_crispr_cas9_editing.figsmith", "pathway", b.build()))

    # 13. GPCR / MAPK Phosphorylation Cascade
    b = SceneBuilder(cat, "tpl_pathway_gpcr_mapk", "GPCR to RAS-RAF-MEK-ERK MAPK Cascade", "cell-2col", 116, "editorial")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "GPCR Activation & MAPK Phosphorylation Relay", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("ligand", "bioicons_servier_servier_protein_1", (46, 12), 10, layer_id=lyr, name="Agonist Ligand")
    b.add_icon("gpcr", "niaid_651", (44, 24), 16, layer_id=lyr, name="7-TM GPCR (ADRA2)")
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
    b.add_text("p1", "+P", (66, 52), 7, bold=True, ink="#B42318", layer_id=lyr)
    b.add_text("p2", "+P", (104, 52), 7, bold=True, ink="#B42318", layer_id=lyr)
    b.add_text("fb", "Negative Feedback", (82, 44), 7, ink="#B42318", layer_id=lyr)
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
    b.add_icon("capsid", "niaid_447", (52, 56), 20, layer_id=lyr, name="Uncoating Capsid + ssRNA")
    b.add_icon("mrna", "niaid_763", (92, 58), 20, layer_id=lyr, name="Viral mRNA Translation")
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
    b.add_icon("pore", "bioicons_servier_servier_exchanger_protein_blue", (68, 28), 16, layer_id=lyr, name="BAX/BAK MOMP Pore")
    b.add_membrane("omm", (46, 40), 76, -3.0, layer_id=lyr, name="Outer Mitochondrial Membrane", docks=[
        {"gapMm": 9.0, "iconId": "pore", "side": "left", "t": 0.4},
    ])
    b.add_icon("bcl2", "niaid_873", (96, 16), 14, layer_id=lyr, name="BCL-2 Anti-Apoptotic")
    b.add_icon("apop", "bioicons_servier_servier_emptycell_vacuole_pink_1", (64, 62), 20, layer_id=lyr, name="Apoptosome / Cytochrome c")
    b.add_dna("dna_frag", (106, 72), 54, layer_id=lyr, name="Fragmented Genomic DNA", strands=("slot1", "slot4"))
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
    b.add_text("p_ikk", "+P IκBα", (84, 58), 7, bold=True, ink="#B42318", layer_id=lyr)
    out.append(("pathways/pathway_innate_immunity_tlr.figsmith", "pathway", b.build()))

    # 17. Antibody-Drug Conjugate (ADC) Mechanism of Action
    b = SceneBuilder(cat, "tpl_pathway_adc_moa", "Antibody-Drug Conjugate (ADC) Mechanism of Action", "cell-2col", 112, "cell-vibrant")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "ADC Target Binding, Internalization & Payload Release", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("mab", "bioicons_servier_servier_antibody_1", (20, 12), 16, layer_id=lyr, name="Targeted mAb")
    b.add_icon("payload", "bioicons_servier_servier_drug_capsule_1", (42, 14), 10, layer_id=lyr, name="Cytotoxic Payload")
    b.add_icon("ag", "niaid_760", (72, 22), 16, layer_id=lyr, name="Tumor Surface Antigen")
    b.add_membrane("pm", (10, 36), 154, -3.0, layer_id=lyr, name="Tumor Cell Membrane", docks=[
        {"gapMm": 9.0, "iconId": "ag", "side": "left", "t": 0.45},
    ])
    b.add_icon("lyso", "bioicons_servier_servier_emptycell_vacuole_pink_1", (70, 56), 18, layer_id=lyr, name="Lysosomal Linker Cleavage")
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
    b.add_icon("lipid", "bioicons_servier_servier_lipid_yellowblue", (18, 12), 14, layer_id=lyr, name="Ionizable Lipid")
    b.add_icon("mrna_in", "niaid_763", (38, 14), 18, layer_id=lyr, name="Modified mRNA Cargo")
    b.add_icon("ldlr", "niaid_700", (74, 22), 16, layer_id=lyr, name="Endocytic Receptor")
    b.add_membrane("pm", (12, 36), 158, -3.5, layer_id=lyr, name="Target Cell Membrane", docks=[
        {"gapMm": 9.0, "iconId": "ldlr", "side": "left", "t": 0.44},
    ])
    b.add_icon("endo", "bioicons_servier_servier_emptycell_vacuole_pink_1", (70, 56), 20, layer_id=lyr, name="Acidified Endosome (pH 5.5)")
    b.add_icon("ag_prot", "bioicons_servier_servier_protein_1", (110, 58), 16, layer_id=lyr, name="Translated Protein Antigen")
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
    b.add_icon("pre_n", "niaid_424", (12, 16), 20, layer_id=lyr, name="Presynaptic Terminal")
    b.add_icon("ampa", "bioicons_servier_servier_exchanger_protein_green", (48, 42), 14, layer_id=lyr, name="AMPA Receptor")
    b.add_icon("ca_ch", "bioicons_servier_servier_calciumsensing_receptor", (84, 42), 14, layer_id=lyr, name="Voltage-Gated Ca2+ Channel")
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
    b.add_text("p_cdk", "+P Mitotic Entry", (128, 76), 7, bold=True, ink="#B42318", layer_id=lyr)
    out.append(("pathways/pathway_cell_cycle_mitosis.figsmith", "pathway", b.build()))

    return out


def make_workflows(cat: Dict[str, Dict[str, Any]]) -> List[Tuple[str, str, Dict[str, Any]]]:
    """10 Workflows & Graphical Abstracts (including Cell 1200x1200, Elsevier 1328x531, and 100% CC0/PD Zero-Attr)."""
    out: List[Tuple[str, str, Dict[str, Any]]] = []

    # 21. Mouse Immunization Timeline
    b = SceneBuilder(cat, "tpl_workflow_mouse_immunization", "Preclinical Mouse Prime-Boost Immunization Timeline", "nature-2col", 86, "editorial")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Murine Prime-Boost Vaccine Study Timeline (Days 0-28)", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("mouse", "niaid_282", (10, 26), 24, layer_id=lyr, name="C57BL/6 Cohort")
    b.add_icon("vial", "niaid_966", (48, 28), 16, layer_id=lyr, name="Day 0 Prime Dose")
    b.add_icon("syr", "niaid_505", (80, 28), 16, layer_id=lyr, name="Day 14 Boost")
    b.add_icon("blood", "bioicons_servier_servier_testtube_pink", (112, 26), 14, layer_id=lyr, name="Day 28 Serum Bleed")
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
    b.add_icon("facs", "niaid_160", (68, 24), 22, layer_id=lyr, name="FACS Cell Sorter")
    b.add_icon("rnaseq", "niaid_764", (104, 24), 22, layer_id=lyr, name="scRNA-seq Library")
    b.add_icon("hist", "niaid_718", (140, 26), 22, layer_id=lyr, name="Transcriptome Clusters")
    b.add_connector("c1", "lung", "east", "tube", "west", "transport", layer_id=lyr)
    b.add_connector("c2", "tube", "east", "facs", "west", "transport", layer_id=lyr)
    b.add_connector("c3", "facs", "east", "rnaseq", "west", "catalysis", layer_id=lyr)
    b.add_connector("c4", "rnaseq", "east", "hist", "west", "activation", layer_id=lyr)
    b.add_text("s1", "Enzymatic Digest", (36, 58), 7, layer_id=lyr)
    b.add_text("s2", "Live CD45+ Sort", (68, 58), 7, layer_id=lyr)
    b.add_text("s3", "UMAP & Differential Expr.", (130, 58), 7, layer_id=lyr)
    out.append(("workflows/workflow_scrnaseq_flow_cytometry.figsmith", "workflow-abstract", b.build()))

    # 23. 96-Well Dose-Response Plate Assay (self-contained microplate + live 4PL DataBoundPlotNode)
    b = SceneBuilder(cat, "tpl_workflow_96well_dose_response", "96-Well High-Throughput Dose-Response Assay", "nature-2col", 102, "okabe-ito")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Serial Dilution -> 96-Well Plate -> 4PL IC50 Fit", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_labware("stock", "tube", (10, 26), 12, 24, 0.85, "slot1", layer_id=lyr, name="Compound Stock")
    b.add_icon("pip", "niaid_408", (34, 24), 20, layer_id=lyr, name="Multichannel Pipettor")
    b.add_microplate("plate96", 96, (66, 26), 54, source_id=None, layer_id=lyr, name="96-Well Assay Plate")
    b.add_data_plot(
        "curve", (130, 22), 46, 44, "dose_response",
        _dose_response_series("Compound", "DMSO"),
        layer_id=lyr,
        name="4PL Dose-Response Curve",
        title="4PL IC50 Fit",
        x_label="log10 [Drug] (M)",
        y_label="Inhibition (%)",
        x_range=(-10.2, -5.8),
        y_range=(0.0, 110.0),
        font_size_pt=6.5,
    )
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
    b.add_icon("qpcr", "niaid_717", (104, 56), 24, layer_id=lyr, name="RT-qPCR Amplification")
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
    b.add_icon("ctl", "bioicons_servier_servier_t_lymphocyte", (14, 64), 20, layer_id=lyr, name="Activated CD8+ CTL")
    b.add_icon("tumor", "bioicons_servier_servier_cancerous_cell_1", (66, 64), 22, layer_id=lyr, name="Tumor Target Elimination")
    b.add_connector("c1", "ab", "south", "tcr", "extracellular", "inhibition", stroke="slot4", layer_id=lyr)
    b.add_connector("c2", "ctl", "east", "tumor", "west", "activation", layer_id=lyr)
    b.add_text("foot", "Durable Tumor Regression & Immune Memory", (50.8, 94), 7, bold=True, align="center", layer_id=lyr)
    out.append(("workflows/abstract_cell_graphical_1200x1200.figsmith", "workflow-abstract", b.build()))

    # 26. Elsevier Graphical Abstract (112.437 x 44.958 mm = exact 1328x531 px @ 300 DPI)
    b = SceneBuilder(cat, "tpl_abstract_elsevier_banner", "Elsevier Graphical Abstract: Mitochondrial Protection", "elsevier-graphical-abstract", 44.958, "editorial")
    lyr = b.add_layer("layer_main", "Graphical Abstract")
    b.add_icon("drug", "bioicons_servier_servier_drug_capsule_1", (8, 14), 12, layer_id=lyr, name="Lead Compound")
    b.add_icon("mito", "niaid_352", (36, 12), 18, layer_id=lyr, name="Mitochondrial Stabilization")
    b.add_dna("dna", (62, 22), 20, layer_id=lyr, name="OXPHOS Gene Program", pitch_mm=6, amplitude_mm=1.6)
    b.add_icon("heart", "bioicons_servier_servier_heart_one_color", (90, 12), 16, layer_id=lyr, name="Cardioprotection")
    b.add_connector("c1", "drug", "east", "mito", "west", "activation", layer_id=lyr)
    b.add_connector("c2", "mito", "east", "dna", "west", "activation", layer_id=lyr)
    b.add_connector("c3", "dna", "east", "heart", "west", "activation", layer_id=lyr)
    b.add_text("t1", "Compound", (14, 38), 7, bold=True, align="center", layer_id=lyr)
    b.add_text("t2", "OXPHOS Rescue", (58, 38), 7, bold=True, align="center", layer_id=lyr)
    b.add_text("t3", "Cardiac Recovery", (98, 38), 7, bold=True, align="center", layer_id=lyr)
    out.append(("workflows/abstract_elsevier_banner_1328x531.figsmith", "workflow-abstract", b.build()))

    # 27. Clinical Trial Cohort Schematic (CONSORT Flow)
    b = SceneBuilder(cat, "tpl_workflow_clinical_trial", "Translational Phase II Clinical Trial Cohort Flow", "pnas", 94, "nature-pastel")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Biomarker-Stratified Phase II Clinical Trial Schema", (8, 10), 9, bold=True, layer_id=lyr)
    b.add_icon("enroll", "niaid_130", (12, 24), 16, layer_id=lyr, name="Screened Patients (n=120)")
    b.add_icon("arm_a", "bioicons_servier_servier_drug_capsule_1", (56, 20), 14, layer_id=lyr, name="Treatment Arm (n=60)")
    b.add_icon("arm_b", "niaid_501", (56, 54), 14, layer_id=lyr, name="Standard of Care (n=60)")
    b.add_icon("mon", "bioicons_servier_servier_infusion_bag_blue", (102, 34), 18, layer_id=lyr, name="Longitudinal Follow-Up")
    b.add_icon("ep", "niaid_719", (144, 34), 16, layer_id=lyr, name="Primary PFS Endpoint")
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
    b.add_icon("dish", "bioicons_servier_servier_petri_dish_with_colony_red", (10, 26), 20, layer_id=lyr, name="Matrigel Seeding")
    b.add_icon("org1", "niaid_665", (46, 26), 20, layer_id=lyr, name="Organoid Expansion")
    b.add_microplate("plate24", 24, (82, 26), 44, source_id=None, layer_id=lyr, name="24-Well Drug Matrix")
    b.add_icon("scope", "bioicons_servier_servier_microscope", (142, 24), 22, layer_id=lyr, name="High-Content Confocal")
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
    b.add_icon("vec", "niaid_412", (44, 24), 18, layer_id=lyr, name="Expression Vector")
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
    b.add_icon("mouse", "niaid_282", (8, 22), 18, layer_id=lyr, name="Preclinical Model")
    b.add_icon("syr", "niaid_505", (34, 24), 14, layer_id=lyr, name="Therapeutic Dosing")
    b.add_icon("rec", "niaid_651", (64, 34), 14, layer_id=lyr, name="Target Receptor")
    b.add_membrane("pm", (48, 46), 46, -2.0, layer_id=lyr, name="Cell Membrane", docks=[
        {"gapMm": 8.0, "iconId": "rec", "side": "left", "t": 0.5},
    ])
    b.add_icon("mito", "niaid_352", (14, 64), 20, layer_id=lyr, name="Metabolic Rescue")
    b.add_icon("org", "niaid_665", (48, 64), 18, layer_id=lyr, name="Tissue Organoid Readout")
    b.add_icon("scope", "niaid_86", (76, 64), 16, layer_id=lyr, name="Imaging Endpoint")
    b.add_connector("c1", "mouse", "east", "syr", "west", "transport", layer_id=lyr)
    b.add_connector("c2", "syr", "east", "rec", "extracellular", "binding", layer_id=lyr)
    b.add_connector("c3", "rec", "intracellular", "org", "north", "activation", layer_id=lyr)
    b.add_connector("c4", "mito", "east", "org", "west", "activation", layer_id=lyr)
    b.add_connector("c5", "org", "east", "scope", "west", "catalysis", layer_id=lyr)
    b.add_text("foot", "Zero Mandatory Attribution · Patent & Commercial Ready", (50.8, 95), 7, bold=True, align="center", layer_id=lyr)
    out.append(("workflows/abstract_zero_attribution_cc0.figsmith", "workflow-abstract", b.build()))

    return out


def main() -> int:
    catalog = load_hero_catalog()
    all_templates = make_plates(catalog) + make_pathways(catalog) + make_workflows(catalog)
    assert len(all_templates) == 30, f"Expected 30 templates, got {len(all_templates)}"

    v1_entries_by_file: Dict[str, Dict[str, Any]] = {}
    for rel_path, mode, doc in all_templates:
        out_path = TEMPLATES_DIR / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

        credits = list(doc["attribution"].values())
        zero_attr = all(c["zero_attribution_eligible"] for c in credits)
        has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
        linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})

        v1_entries_by_file[rel_path] = {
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
        }

    index_path = TEMPLATES_DIR / "index.json"
    if index_path.exists():
        existing = json.loads(index_path.read_text(encoding="utf-8"))
        merged_entries: List[Dict[str, Any]] = []
        seen: set[str] = set()
        for entry in existing.get("templates", []):
            rel = entry["file"]
            if rel in v1_entries_by_file:
                updated = dict(entry)
                updated.update(v1_entries_by_file[rel])
                merged_entries.append(updated)
            else:
                # Re-sync bytes/sha256 from disk for any non-V1 template
                fp = TEMPLATES_DIR / rel
                if fp.exists():
                    raw = fp.read_bytes()
                    updated = dict(entry)
                    updated["bytes"] = len(raw)
                    updated["sha256"] = hashlib.sha256(raw).hexdigest()
                    doc_obj = json.loads(raw.decode("utf-8"))
                    updated["nodeCount"] = len(doc_obj.get("nodes", {}))
                    merged_entries.append(updated)
                else:
                    merged_entries.append(entry)
            seen.add(rel)
        for rel, ent in v1_entries_by_file.items():
            if rel not in seen:
                merged_entries.append(ent)
        index_entries = merged_entries
    else:
        index_entries = list(v1_entries_by_file.values())

    by_mode: Dict[str, int] = {}
    for e in index_entries:
        by_mode[e["mode"]] = by_mode.get(e["mode"], 0) + 1

    index_obj = {
        "schemaVersion": "figsmith.templates_index.v1",
        "totalTemplates": len(index_entries),
        "byMode": dict(sorted(by_mode.items())),
        "zeroAttributionTemplateCount": sum(1 for e in index_entries if e["zeroAttributionEligible"]),
        "templates": index_entries,
    }
    index_path.write_bytes(to_canonical_bytes(index_obj))
    print(
        f"Generated 30 V1.0 starter templates & updated index ({len(index_entries)} total) -> {TEMPLATES_DIR} "
        f"(zero-attribution={index_obj['zeroAttributionTemplateCount']}/{len(index_entries)}, index={index_path})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
