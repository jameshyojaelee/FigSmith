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
import random
import subprocess
import tarfile
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:  # Optional: only required when regenerating synthetic PNG fixtures.
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageFilter = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parents[1]
HERO_PACK = REPO_ROOT / "corpus" / "packs" / "pack-core-hero.fspack"
TEMPLATES_DIR = REPO_ROOT / "corpus" / "templates"

# Authoritative JournalSpec registry (crates/figsmith-core/src/schema.rs)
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
    "plos-pace": {"widthMm": 132.1, "widthMinMm": 66.8, "widthMaxMm": 190.5, "maxHeightMm": 222.3, "safeHeightMm": 222.3, "minFontPt": 8, "bodyPt": 10, "labelPt": 10, "labelCase": "upper", "targetDpi": 600},
    "nih-r01": {"widthMm": 190.5, "maxHeightMm": 254, "safeHeightMm": 254, "minFontPt": 7, "bodyPt": 9, "labelPt": 10, "labelCase": "upper", "targetDpi": 300},
    "biorxiv": {"widthMm": 180, "maxHeightMm": 230, "safeHeightMm": 230, "minFontPt": 6, "bodyPt": 7, "labelPt": 9, "labelCase": "upper", "targetDpi": 600},
    "poster-48x36": {"widthMm": 1219.2, "maxHeightMm": 914.4, "safeHeightMm": 914.4, "minFontPt": 18, "bodyPt": 30, "labelPt": 36, "labelCase": "upper", "targetDpi": 300},
    "card-16x10": {"widthMm": 180, "maxHeightMm": 112.5, "safeHeightMm": 112.5, "minFontPt": 8, "bodyPt": 12, "labelPt": 18, "labelCase": "upper", "targetDpi": 254},
    "card-4x5": {"widthMm": 120, "maxHeightMm": 150, "safeHeightMm": 150, "minFontPt": 8, "bodyPt": 12, "labelPt": 18, "labelCase": "upper", "targetDpi": 254},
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


def format_canonical_float(val: float) -> str:
    """Lossless shortest IEEE-754 fixed-decimal string matching Rust `canon::format_f64`."""
    if not math.isfinite(val):
        raise ValueError(f"Non-finite number: {val}")
    if val == 0.0:
        return "0"
    if val.is_integer():
        return str(int(val))
    s = repr(float(val))
    if "e" in s or "E" in s:
        d = Decimal(s)
        out = format(d, "f")
        if "." in out:
            out = out.rstrip("0").rstrip(".")
        return "0" if out in ("-0", "") else out
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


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
    """Exact Rust `canon::encode` canonical JSON serializer (bit-for-bit parity)."""
    sp = "  " * indent
    sp_in = "  " * (indent + 1)
    if obj is None:
        return "null"
    if isinstance(obj, bool):
        return "true" if obj else "false"
    if isinstance(obj, int):
        return str(obj)
    if isinstance(obj, (float, Decimal)):
        return format_canonical_float(float(obj))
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


def _srgb_to_lin(u: float) -> float:
    return u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4


def _lin_to_srgb(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return 12.92 * u if u <= 0.0031308 else 1.055 * (u ** (1.0 / 2.4)) - 0.055


def _hex_to_oklab(hx: str) -> Tuple[float, float, float]:
    r = _srgb_to_lin(int(hx[1:3], 16) / 255.0)
    g = _srgb_to_lin(int(hx[3:5], 16) / 255.0)
    b = _srgb_to_lin(int(hx[5:7], 16) / 255.0)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1.0 / 3.0)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1.0 / 3.0)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1.0 / 3.0)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    bk = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return (L, a, bk)


def oklab_lerp_hex(low_hex: str, high_hex: str, t: float) -> str:
    """Exact OKLab linear interpolation matching `crates/figsmith-core/src/color.rs::oklab_lerp_hex`."""
    c = max(0.0, min(1.0, float(t)))
    L0, a0, b0 = _hex_to_oklab(low_hex)
    L1, a1, b1 = _hex_to_oklab(high_hex)
    L = L0 + (L1 - L0) * c
    a = a0 + (a1 - a0) * c
    bk = b0 + (b1 - b0) * c
    l_ = L + 0.3963377774 * a + 0.2158037573 * bk
    m_ = L - 0.1055613458 * a - 0.0638541728 * bk
    s_ = L - 0.0894841775 * a - 1.2914855480 * bk
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    ri = int(round(_lin_to_srgb(r) * 255.0))
    gi = int(round(_lin_to_srgb(g) * 255.0))
    bi = int(round(_lin_to_srgb(b) * 255.0))
    return f"#{ri:02X}{gi:02X}{bi:02X}"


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
        dpi: int = 381,
        native_px: Optional[Tuple[int, int]] = None,
        um_per_px: Optional[float] = None,
        embedded_bar_verified: bool = False,
        media_bytes: Optional[bytes] = None,
    ) -> str:
        mime_map = {
            "svg": "image/svg+xml",
            "png": "image/png",
            "plate": "application/json",
        }
        if media_bytes is not None:
            sha_hex = hashlib.sha256(media_bytes).hexdigest()
            n_bytes = len(media_bytes)
            src_sha = sha_hex
            raw_inputs: List[str] = []
        else:
            sha_hex = det_sha256(f"{self.document_id}:{source_id}:media")
            n_bytes = 65536 if fmt == "png" else 18432
            src_sha = det_sha256(f"{self.document_id}:{source_id}:source")
            raw_inputs = [det_sha256(f"{self.document_id}:{source_id}:raw0")]
        media: Dict[str, Any] = {
            "bytes": n_bytes,
            "embeddedBarVerified": embedded_bar_verified,
            "mime": mime_map[fmt],
            "nativePx": [native_px[0], native_px[1]] if fmt == "png" and native_px else None,
            "sha256": sha_hex,
            "umPerPx": um_per_px if fmt == "png" else None,
        }
        self.provenance[source_id] = {
            "history": [
                {
                    "appVersion": "0.4.0",
                    "audit": [],
                    "media": media,
                    "modality": modality,
                    "rawInputSha256s": raw_inputs,
                    "reproScriptSha256": det_sha256(f"{self.document_id}:{source_id}:repro"),
                    "sourceSha256": src_sha,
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
        units: str = "Signal (%)",
        low_hex: str = "#EDF6FA",
        high_hex: str = "#12486F",
    ) -> str:
        cols = {6: 3, 12: 4, 24: 6, 48: 8, 96: 12, 384: 24}[fmt]
        rows = fmt // cols
        wells: List[Dict[str, Any]] = []
        for r in range(rows):
            for c in range(cols):
                if r == rows - 1 and c == cols - 1:
                    wells.append({"fill": None, "status": "missing", "value": None})
                elif r == 0 and c == cols - 1:
                    wells.append({"fill": None, "status": "overflow", "value": None})
                else:
                    # Monotonic sigmoidal 8-point serial dilution profile across columns with subtle row variation
                    row_shift = (r - (rows - 1) / 2.0) * 0.04
                    t = 1.0 / (1.0 + math.exp(-0.85 * (c - (cols - 1) / 2.0) + row_shift))
                    val = round(t * 100.0, 2)
                    fill = oklab_lerp_hex(low_hex, high_hex, val / 100.0)
                    wells.append({"fill": fill, "status": "ok", "value": val})
        if source_id is not None:
            assert source_id in self.provenance, f"Missing provenance source {source_id}"
            if source_id != nid:
                self.provenance[nid] = self.provenance.pop(source_id)
                source_id = nid
        node = {
            **self._base(nid, name),
            "colorEncoding": "continuous",
            "colorRamp": {"high": high_hex, "low": low_hex, "max": 100, "min": 0},
            "format": fmt,
            "originMm": [origin_mm[0], origin_mm[1]],
            "rotationDeg": 0,
            "scale": 1,
            "showColorbar": True,
            "sourceId": source_id,
            "type": "microplate",
            "units": units,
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


# ---------------------------------------------------------------------------
# Deterministic CC0-1.0 Synthetic Microscopy & Western-Blot PNG Fixtures
# ---------------------------------------------------------------------------
def _encode_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=6)
    return buf.getvalue()


def _make_crispr_western_blot_png(w: int = 1185, h: int = 540) -> bytes:
    """Synthetic CC0-1.0 chemiluminescent Western blot: Target (75 kDa) KO clones vs GAPDH (37 kDa)."""
    rng = random.Random(20261201)
    img = Image.new("RGB", (w, h), (236, 239, 243))
    draw = ImageDraw.Draw(img)

    # Subtle membrane illumination gradient + lane borders
    for y in range(0, h, 4):
        shade = int(234 + 6 * math.sin(y / h * math.pi))
        draw.rectangle([0, y, w, y + 4], fill=(shade, shade + 2, shade + 5))

    # Top blot membrane (Target ~75 kDa) and bottom blot membrane (GAPDH ~37 kDa)
    draw.rectangle([28, 34, w - 28, 250], fill=(242, 244, 247), outline=(196, 203, 214), width=2)
    draw.rectangle([28, 286, w - 28, 502], fill=(242, 244, 247), outline=(196, 203, 214), width=2)

    # Subtle blot background speckles
    for _ in range(1400):
        px = rng.randint(32, w - 32)
        py = rng.randint(38, 246) if rng.random() < 0.5 else rng.randint(290, 498)
        g = rng.randint(218, 236)
        r = rng.randint(1, 2)
        draw.ellipse([px - r, py - r, px + r, py + r], fill=(g, g + 1, g + 3))

    # Molecular weight ladder ticks on left lane (x ~ 115)
    for ly in (78, 142, 204):
        draw.rounded_rectangle([76, ly - 5, 144, ly + 5], radius=3, fill=(118, 128, 142))
    for ly in (340, 404, 464):
        draw.rounded_rectangle([76, ly - 5, 144, ly + 5], radius=3, fill=(118, 128, 142))

    # 4 sample lanes: sgNTC (100%), Clone 1 (14%), Clone 2 (8%), Clone 3 (11%)
    lane_xs = [310, 540, 770, 1000]
    target_strengths = [1.00, 0.14, 0.08, 0.11]
    gapdh_strengths = [0.96, 0.99, 0.95, 0.98]

    band_layer = Image.new("RGB", (w, h), (255, 255, 255))
    bdraw = ImageDraw.Draw(band_layer)

    def draw_band(cx: int, cy: int, bw: int, bh: int, strength: float, seed_off: int) -> None:
        # Realistic curved/smudged gel band
        v = int(242 - 205 * strength)
        bdraw.rounded_rectangle([cx - bw // 2, cy - bh // 2, cx + bw // 2, cy + bh // 2], radius=bh // 2, fill=(v, v + 2, v + 5))
        # Subtle inner dark core for strong bands
        if strength > 0.35:
            vc = max(20, v - 18)
            bdraw.rounded_rectangle([cx - int(bw * 0.42), cy - int(bh * 0.32), cx + int(bw * 0.42), cy + int(bh * 0.32)], radius=max(2, bh // 3), fill=(vc, vc + 2, vc + 4))
        # Tiny vertical lane smear
        smear_v = int(244 - 22 * strength)
        bdraw.rectangle([cx - bw // 3, cy - bh, cx + bw // 3, cy + bh], fill=None, outline=(smear_v, smear_v, smear_v), width=1)

    for idx, (lx, ts, gs) in enumerate(zip(lane_xs, target_strengths, gapdh_strengths)):
        draw_band(lx, 142 + rng.randint(-2, 2), 132 + rng.randint(-6, 6), 28, ts, idx)
        draw_band(lx, 404 + rng.randint(-2, 2), 134 + rng.randint(-6, 6), 30, gs, idx + 10)

    band_blur = band_layer.filter(ImageFilter.GaussianBlur(radius=6.5))
    # Multiply blend onto membrane
    img_px = img.load()
    bl_px = band_blur.load()
    for y in range(h):
        for x in range(w):
            r0, g0, b0 = img_px[x, y]
            r1, g1, b1 = bl_px[x, y]
            img_px[x, y] = (r0 * r1 // 255, g0 * g1 // 255, b0 * b1 // 255)
    return _encode_png_bytes(img)


def _make_tme_spatial_if_png(w: int = 1200, h: int = 810) -> bytes:
    """Synthetic CC0-1.0 3-channel spatial IF micrograph: DAPI (blue) + PanCK (teal) + CD8 (amber)."""
    rng = random.Random(20261202)
    base = Image.new("RGB", (w, h), (7, 11, 20))
    halo = Image.new("RGB", (w, h), (0, 0, 0))
    hdraw = ImageDraw.Draw(halo)
    ndraw = ImageDraw.Draw(base)

    # Background detector specks
    for _ in range(2500):
        px, py = rng.randint(0, w - 1), rng.randint(0, h - 1)
        v = rng.randint(10, 26)
        ndraw.point((px, py), fill=(v // 2, v, int(v * 1.4)))

    # Tumor nest (PanCK+ teal cytoplasm + DAPI nuclei) clustered on left-center
    for _ in range(52):
        cx = int(rng.gauss(w * 0.34, w * 0.16))
        cy = int(rng.gauss(h * 0.48, h * 0.22))
        cx = max(55, min(w - 140, cx))
        cy = max(55, min(h - 90, cy))
        rx, ry = rng.randint(24, 38), rng.randint(20, 34)
        hdraw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(12, 132, 160))
        nrx, nry = int(rx * 0.52), int(ry * 0.52)
        ndraw.ellipse([cx - nrx, cy - nry, cx + nrx, cy + nry], fill=(38, 102, 232))
        ndraw.ellipse([cx - nrx // 2, cy - nry // 2, cx + nrx // 3, cy + nry // 3], fill=(96, 165, 250))

    # Stromal fibroblasts (DAPI-only elongated nuclei on right)
    for _ in range(26):
        cx = rng.randint(int(w * 0.55), w - 60)
        cy = rng.randint(55, h - 110)
        rx, ry = rng.randint(16, 26), rng.randint(8, 13)
        ndraw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(30, 80, 205))

    # Infiltrating CD8+ TILs (bright amber-orange membrane rings around compact DAPI nuclei)
    for _ in range(24):
        cx = int(rng.gauss(w * 0.56, w * 0.18))
        cy = int(rng.gauss(h * 0.45, h * 0.22))
        cx = max(70, min(w - 95, cx))
        cy = max(55, min(h - 120, cy))
        rr = rng.randint(17, 23)
        hdraw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(242, 148, 22))
        nr = int(rr * 0.56)
        ndraw.ellipse([cx - nr, cy - nr, cx + nr, cy + nr], fill=(56, 128, 248))

    halo_blur = halo.filter(ImageFilter.GaussianBlur(radius=9.0))
    nuc_blur = base.filter(ImageFilter.GaussianBlur(radius=2.2))
    out = Image.new("RGB", (w, h))
    opx, hpx, npx = out.load(), halo_blur.load(), nuc_blur.load()
    for y in range(h):
        for x in range(w):
            r0, g0, b0 = npx[x, y]
            r1, g1, b1 = hpx[x, y]
            opx[x, y] = (min(255, r0 + r1), min(255, g0 + g1), min(255, b0 + b1))
    return _encode_png_bytes(out)


def _make_organoid_confocal_png(w: int = 1200, h: int = 672) -> bytes:
    """Synthetic CC0-1.0 confocal MIP: intact vehicle 3D organoid (left) vs drug-treated apoptotic organoid (right)."""
    rng = random.Random(20261203)
    glow = Image.new("RGB", (w, h), (6, 10, 18))
    sharp = Image.new("RGB", (w, h), (0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    sdraw = ImageDraw.Draw(sharp)

    # Vehicle intact organoid (left, large epithelial ring + lumen + radially arranged nuclei)
    vx, vy, vr = int(w * 0.30), int(h * 0.48), 205
    gdraw.ellipse([vx - vr, vy - vr, vx + vr, vy + vr], fill=(16, 152, 140))
    gdraw.ellipse([vx - int(vr * 0.64), vy - int(vr * 0.64), vx + int(vr * 0.64), vy + int(vr * 0.64)], fill=(8, 16, 28))
    # Apical lumen F-actin bright inner ring
    gdraw.ellipse([vx - int(vr * 0.62), vy - int(vr * 0.62), vx + int(vr * 0.62), vy + int(vr * 0.62)], outline=(82, 232, 210), width=10)
    for k in range(28):
        ang = 2.0 * math.pi * k / 28.0 + rng.uniform(-0.04, 0.04)
        rad = vr * rng.uniform(0.76, 0.88)
        nx = int(vx + rad * math.cos(ang))
        ny = int(vy + rad * math.sin(ang))
        sdraw.ellipse([nx - 16, ny - 13, nx + 16, ny + 13], fill=(42, 118, 245))
        sdraw.ellipse([nx - 7, ny - 5, nx + 7, ny + 5], fill=(115, 178, 255))

    # Secondary budding crypt on vehicle organoid
    bx, by, br = vx + 150, vy - 115, 78
    gdraw.ellipse([bx - br, by - br, bx + br, by + br], fill=(18, 148, 138))
    gdraw.ellipse([bx - 42, by - 42, bx + 42, by + 42], fill=(8, 16, 28))
    for k in range(10):
        ang = 2.0 * math.pi * k / 10.0
        nx = int(bx + 58 * math.cos(ang))
        ny = int(by + 58 * math.sin(ang))
        sdraw.ellipse([nx - 12, ny - 11, nx + 12, ny + 11], fill=(42, 118, 245))

    # Treated collapsing organoid (right, shrunken + cleaved-caspase-3 vermilion puncta)
    tx, ty, tr = int(w * 0.72), int(h * 0.46), 118
    gdraw.ellipse([tx - tr, ty - tr, tx + tr, ty + tr], fill=(16, 86, 92))
    gdraw.ellipse([tx - 52, ty - 52, tx + 52, ty + 52], fill=(10, 14, 24))
    for k in range(18):
        ang = rng.uniform(0, 2.0 * math.pi)
        rad = rng.uniform(18, tr * 0.92)
        px = int(tx + rad * math.cos(ang))
        py = int(ty + rad * math.sin(ang))
        if k % 2 == 0:
            gdraw.ellipse([px - 15, py - 15, px + 15, py + 15], fill=(235, 112, 24))
            sdraw.ellipse([px - 6, py - 6, px + 6, py + 6], fill=(255, 198, 92))
        else:
            sdraw.ellipse([px - 10, py - 9, px + 10, py + 9], fill=(54, 120, 232))

    # Subtle imaging noise
    for _ in range(1800):
        px, py = rng.randint(0, w - 1), rng.randint(0, h - 1)
        v = rng.randint(8, 22)
        sdraw.point((px, py), fill=(v // 2, v, v))

    gb = glow.filter(ImageFilter.GaussianBlur(radius=10.0))
    sb = sharp.filter(ImageFilter.GaussianBlur(radius=2.0))
    out = Image.new("RGB", (w, h))
    opx, gpx, spx = out.load(), gb.load(), sb.load()
    for y in range(h):
        for x in range(w):
            r0, g0, b0 = gpx[x, y]
            r1, g1, b1 = spx[x, y]
            opx[x, y] = (min(255, r0 + r1), min(255, g0 + g1), min(255, b0 + b1))
    return _encode_png_bytes(out)


def _make_cortical_2p_gcamp_png(w: int = 1230, h: int = 780) -> bytes:
    """Synthetic CC0-1.0 two-photon GCaMP6f Layer 5 pyramidal neuron somata & apical dendrites."""
    rng = random.Random(20261204)
    img = Image.new("RGB", (w, h), (5, 13, 10))
    draw = ImageDraw.Draw(img)

    # Neuropil subtle green fluorescence speckle
    for _ in range(4200):
        px, py = rng.randint(0, w - 1), rng.randint(0, h - 1)
        g = rng.randint(12, 42)
        draw.point((px, py), fill=(g // 4, g, int(g * 0.65)))

    # 9 Layer 5 pyramidal neurons with apical dendrite shafts & hollow nuclear exclusion
    neurons = [
        (210, 470, 34, 0.98), (380, 310, 30, 0.85), (540, 520, 36, 1.00),
        (690, 270, 28, 0.72), (830, 440, 33, 0.94), (990, 310, 29, 0.78),
        (310, 610, 27, 0.65), (740, 595, 31, 0.88), (1055, 515, 26, 0.62),
    ]
    for cx, cy, rad, bright in neurons:
        g_hi = int(190 * bright + 45)
        r_hi = int(65 * bright + 15)
        b_hi = int(130 * bright + 30)
        # Apical dendrite rising upward with branches
        top_y = max(22, cy - rng.randint(180, 290))
        dx_tip = rng.randint(-45, 45)
        draw.line([(cx, cy - rad), (cx + dx_tip // 2, (cy + top_y) // 2), (cx + dx_tip, top_y)], fill=(r_hi // 2, int(g_hi * 0.78), int(b_hi * 0.72)), width=6)
        draw.line([(cx + dx_tip // 2, (cy + top_y) // 2), (cx + dx_tip // 2 - 48, top_y + 35)], fill=(r_hi // 3, int(g_hi * 0.55), int(b_hi * 0.5)), width=3)
        draw.line([(cx + dx_tip // 2, (cy + top_y) // 2), (cx + dx_tip // 2 + 52, top_y + 28)], fill=(r_hi // 3, int(g_hi * 0.55), int(b_hi * 0.5)), width=3)
        # Basal dendrites
        for bx_off in (-78, -42, 46, 82):
            draw.line([(cx, cy + rad // 2), (cx + bx_off, cy + rad + rng.randint(25, 65))], fill=(r_hi // 3, int(g_hi * 0.5), int(b_hi * 0.45)), width=3)
        # Pyramidal soma polygon + bright cytosolic ring
        soma = [(cx, cy - int(rad * 1.25)), (cx - rad, cy + int(rad * 0.85)), (cx + rad, cy + int(rad * 0.85))]
        draw.polygon(soma, fill=(r_hi, g_hi, b_hi))
        draw.ellipse([cx - int(rad * 0.82), cy - int(rad * 0.68), cx + int(rad * 0.82), cy + int(rad * 0.82)], fill=(r_hi, g_hi, b_hi))
        # Characteristic dark nuclear exclusion inside soma
        nr = int(rad * 0.42)
        draw.ellipse([cx - nr, cy - nr + 4, cx + nr, cy + nr + 4], fill=(12, 46, 36))

    img = img.filter(ImageFilter.GaussianBlur(radius=3.2))
    return _encode_png_bytes(img)


def _make_virion_cryo_tem_png(w: int = 1230, h: int = 810) -> bytes:
    """Synthetic CC0-1.0 cryo-TEM micrograph of enveloped virions in vitreous ice."""
    rng = random.Random(20261205)
    img = Image.new("RGB", (w, h), (176, 182, 190))
    draw = ImageDraw.Draw(img)

    # Subtle carbon support film edge on upper-left
    draw.polygon([(0, 0), (260, 0), (145, 220), (0, 290)], fill=(122, 128, 136))

    # 13 enveloped virions (~86-108 px diameter => ~103-130 nm at 1.2 nm/px)
    virions = [
        (315, 195, 48), (520, 155, 44), (770, 215, 51), (1010, 175, 46),
        (235, 435, 52), (455, 390, 47), (680, 445, 50), (920, 395, 45),
        (1105, 360, 43), (360, 625, 49), (605, 650, 46), (845, 610, 48), (1055, 575, 44),
    ]
    for cx, cy, r in virions:
        # Bright Fresnel phase-contrast fringe
        draw.ellipse([cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6], outline=(202, 208, 214), width=3)
        # Radial trimeric surface spike glycoproteins
        n_spikes = 18
        for k in range(n_spikes):
            ang = 2.0 * math.pi * k / n_spikes + rng.uniform(-0.08, 0.08)
            x0, y0 = cx + (r - 1) * math.cos(ang), cy + (r - 1) * math.sin(ang)
            x1, y1 = cx + (r + 12) * math.cos(ang), cy + (r + 12) * math.sin(ang)
            draw.line([(x0, y0), (x1, y1)], fill=(96, 102, 110), width=3)
            draw.ellipse([x1 - 4, y1 - 4, x1 + 4, y1 + 4], fill=(82, 88, 96))
        # Dark double-leaflet lipid envelope
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(138, 144, 152), outline=(64, 70, 78), width=5)
        draw.ellipse([cx - r + 7, cy - r + 7, cx + r - 7, cy + r - 7], outline=(92, 98, 106), width=2)
        # Internal punctate RNP density
        for _ in range(14):
            a = rng.uniform(0, 2.0 * math.pi)
            d = rng.uniform(0, r * 0.64)
            px, py = int(cx + d * math.cos(a)), int(cy + d * math.sin(a))
            dr = rng.randint(4, 7)
            g = rng.randint(78, 112)
            draw.ellipse([px - dr, py - dr, px + dr, py + dr], fill=(g, g + 3, g + 6))

    # Realistic vitreous-ice defocus grain
    img = img.filter(ImageFilter.GaussianBlur(radius=1.8))
    px = img.load()
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            delta = rng.randint(-14, 14)
            r0, g0, b0 = px[x, y]
            c = (max(0, min(255, r0 + delta)), max(0, min(255, g0 + delta)), max(0, min(255, b0 + delta)))
            px[x, y] = c
            if x + 1 < w:
                px[x + 1, y] = c
            if y + 1 < h:
                px[x, y + 1] = c
    return _encode_png_bytes(img)


def materialize_cc0_fixtures() -> Dict[str, Dict[str, Any]]:
    """Generate deterministic CC0-1.0 PNG fixtures into `plates/fixtures/` + `.figsmith-cache/` + `fixtures/`."""
    plates_fix_dir = TEMPLATES_DIR / "plates" / "fixtures"
    plates_cache_dir = TEMPLATES_DIR / "plates" / ".figsmith-cache"
    top_fix_dir = TEMPLATES_DIR / "fixtures"
    for d in (plates_fix_dir, plates_cache_dir, top_fix_dir):
        d.mkdir(parents=True, exist_ok=True)

    specs = [
        ("crispr_western_blot.png", (1185, 540), None, "blot", _make_crispr_western_blot_png),
        ("tme_spatial_if.png", (1200, 810), 0.25, "spatial_if", _make_tme_spatial_if_png),
        ("organoid_confocal.png", (1200, 672), 0.16, "fluorescence", _make_organoid_confocal_png),
        ("cortical_2p_gcamp.png", (1230, 780), 0.30, "fluorescence", _make_cortical_2p_gcamp_png),
        ("virion_cryo_tem.png", (1230, 810), 0.0012, "em", _make_virion_cryo_tem_png),
    ]
    out: Dict[str, Dict[str, Any]] = {}
    for fname, px_dims, um_per_px, modality, fn in specs:
        png_bytes = fn(px_dims[0], px_dims[1])
        sha_hex = hashlib.sha256(png_bytes).hexdigest()
        (plates_fix_dir / fname).write_bytes(png_bytes)
        (top_fix_dir / fname).write_bytes(png_bytes)
        (plates_cache_dir / sha_hex).write_bytes(png_bytes)
        out[fname] = {
            "rel_file": f"fixtures/{fname}",
            "bytes": png_bytes,
            "sha256": sha_hex,
            "native_px": px_dims,
            "um_per_px": um_per_px,
            "modality": modality,
        }
    return out


# ---------------------------------------------------------------------------
# Assay-Specific, Biologically Accurate Synthetic Dataset Helpers
# ---------------------------------------------------------------------------
def _viability_4pl_series(
    label_a: str,
    label_b: str,
    ic50_log: float = -7.75,
    seed: int = 101,
) -> List[Dict[str, Any]]:
    """Decreasing viability 4PL curve (99% -> 6% viability as drug conc increases; control flat ~97%)."""
    rng = random.Random(seed)
    xs = [-10.0, -9.5, -9.0, -8.5, -8.0, -7.5, -7.0, -6.5, -6.0]
    pts_a, pts_b = [], []
    for x in xs:
        mu_a = 6.0 + 93.0 / (1.0 + 10.0 ** ((x - ic50_log) * 1.15))
        mu_b = 97.5 - 0.5 * (x + 10.0)
        for _ in range(3):
            ya = round(max(1.0, min(104.0, mu_a + rng.gauss(0.0, 2.4))), 2)
            yb = round(max(88.0, min(104.0, mu_b + rng.gauss(0.0, 2.0))), 2)
            pts_a.append({"x": x, "y": ya})
            pts_b.append({"x": x, "y": yb})
    return [
        {"color": "#0072B2", "id": "treated", "label": label_a, "points": pts_a, "shape": "circle"},
        {"color": "#D55E00", "id": "control", "label": label_b, "points": pts_b, "shape": "square"},
    ]


def _rising_4pl_series(
    xs: List[float],
    label_a: str,
    label_b: str,
    ec50: float,
    bottom: float = 4.0,
    top: float = 95.0,
    hill: float = 1.25,
    ctrl_base: float = 3.0,
    ctrl_slope: float = 0.3,
    n_rep: int = 3,
    seed: int = 202,
) -> List[Dict[str, Any]]:
    """Monotonically rising sigmoidal response (cytolysis, inhibition, ELISA OD450, MOI potency, in vivo TGI)."""
    rng = random.Random(seed)
    pts_a, pts_b = [], []
    x0 = xs[0]
    for x in xs:
        mu_a = bottom + (top - bottom) / (1.0 + 10.0 ** ((ec50 - x) * hill))
        mu_b = ctrl_base + ctrl_slope * (x - x0)
        for _ in range(n_rep):
            ya = round(max(0.5, min(102.0, mu_a + rng.gauss(0.0, 2.5))), 2)
            yb = round(max(0.5, min(14.0, mu_b + rng.gauss(0.0, 1.1))), 2)
            pts_a.append({"x": round(x, 3), "y": ya})
            pts_b.append({"x": round(x, 3), "y": yb})
    return [
        {"color": "#0072B2", "id": "treated", "label": label_a, "points": pts_a, "shape": "circle"},
        {"color": "#D55E00", "id": "control", "label": label_b, "points": pts_b, "shape": "square"},
    ]


def _gcamp_calcium_transient_series(seed: int = 303) -> List[Dict[str, Any]]:
    """Physically valid positive-time (0..60 s) evoked GCaMP6f ΔF/F0 transient vs flat baseline."""
    rng = random.Random(seed)
    ts = [0.0, 4.0, 8.0, 10.0, 12.0, 14.0, 18.0, 24.0, 32.0, 42.0, 52.0, 60.0]
    pts_stim, pts_base = [], []
    for t in ts:
        if t < 8.0:
            mu_s = 2.0
        else:
            dt = t - 8.0
            # Bi-exponential rise (tau_on=2.5 s) and decay (tau_off=14 s) peaking ~112% ΔF/F0 at 14 s
            mu_s = 2.0 + 172.0 * (1.0 - math.exp(-dt / 2.5)) * math.exp(-dt / 15.0)
        for _ in range(3):
            ys = round(max(-2.0, min(122.0, mu_s + rng.gauss(0.0, 3.2 if t >= 8.0 else 1.2))), 2)
            yb = round(max(-2.0, min(10.0, 2.0 + rng.gauss(0.0, 1.3))), 2)
            pts_stim.append({"x": t, "y": ys})
            pts_base.append({"x": t, "y": yb})
    return [
        {"color": "#0072B2", "id": "gcamp_stim", "label": "GCaMP6f Stimulated", "points": pts_stim, "shape": "circle"},
        {"color": "#D55E00", "id": "baseline", "label": "Unstimulated Baseline", "points": pts_base, "shape": "square"},
    ]


def _scatter_population_series(
    label_pos: str,
    n_pos: int,
    pos_box: Tuple[float, float, float, float],
    label_neg: str,
    n_neg: int,
    neg_box: Tuple[float, float, float, float],
    seed: int = 404,
) -> List[Dict[str, Any]]:
    """Exact-proportion 2-population flow cytometry scatter plot matching stated gate percentage."""
    rng = random.Random(seed)
    pts_pos = [
        {"x": round(rng.uniform(pos_box[0], pos_box[1]), 2), "y": round(rng.uniform(pos_box[2], pos_box[3]), 2)}
        for _ in range(n_pos)
    ]
    pts_neg = [
        {"x": round(rng.uniform(neg_box[0], neg_box[1]), 2), "y": round(rng.uniform(neg_box[2], neg_box[3]), 2)}
        for _ in range(n_neg)
    ]
    return [
        {"color": "#0072B2", "id": "gated_pos", "label": label_pos, "points": pts_pos, "shape": "circle"},
        {"color": "#D55E00", "id": "background", "label": label_neg, "points": pts_neg, "shape": "triangle"},
    ]


def _facs_singlet_gate_series(seed: int = 405) -> List[Dict[str, Any]]:
    """Biologically faithful FSC-A vs FSC-H gate: 30 singlets along y=x (94%) + 2 doublets with FSC-A > FSC-H."""
    rng = random.Random(seed)
    singlets = []
    for i in range(30):
        fsc_h = 1.15 + (i / 29.0) * 3.15 + rng.gauss(0.0, 0.06)
        fsc_h = round(max(1.0, min(4.45, fsc_h)), 2)
        fsc_a = round(max(1.0, min(4.65, fsc_h + rng.gauss(0.05, 0.09))), 2)
        singlets.append({"x": fsc_a, "y": fsc_h})
    # Doublets have larger FSC-A (pulse area) for a given FSC-H (pulse height) -> shifted below/right of diagonal
    doublets = [
        {"x": 3.85, "y": 2.25},
        {"x": 4.45, "y": 2.65},
    ]
    return [
        {"color": "#0072B2", "id": "singlets", "label": "Singlets (94%)", "points": singlets, "shape": "circle"},
        {"color": "#D55E00", "id": "doublets", "label": "Doublets (6%)", "points": doublets, "shape": "triangle"},
    ]


def _grouped_bar_replicates(
    xs: List[float],
    label_a: str,
    vals_a: List[List[float]],
    label_b: str,
    vals_b: List[List[float]],
) -> List[Dict[str, Any]]:
    """Multi-replicate grouped bar_points series (automatically dodged by Rust render_bar_points)."""
    pts_a = [{"x": x, "y": v} for x, reps in zip(xs, vals_a) for v in reps]
    pts_b = [{"x": x, "y": v} for x, reps in zip(xs, vals_b) for v in reps]
    return [
        {"color": "#0072B2", "id": "ctrl", "label": label_a, "points": pts_a, "shape": "circle"},
        {"color": "#D55E00", "id": "trt", "label": label_b, "points": pts_b, "shape": "square"},
    ]


def make_plates(cat: Dict[str, Dict[str, Any]], fixtures: Dict[str, Dict[str, Any]]) -> List[Tuple[str, str, Dict[str, Any]]]:
    """10 Manuscript Multi-Panel Plates covering Nature, Science, Cell, PNAS, eLife, PLOS PACE, NIH R01.
    Includes real bundled CC0-1.0 microscopy/Western-blot LinkedPanel + calibrated ScaleBarNode fixtures
    so FIG-003, FIG-009, FIG-011, FIG-012, and FIG-013 are genuinely exercised and passing."""
    out: List[Tuple[str, str, Dict[str, Any]]] = []

    # 1. Nature 1-col: CRISPR Construct + Real Western Blot LinkedPanel + Quantitative Knockdown (a, b, c)
    b = SceneBuilder(cat, "tpl_plate_nature_1col_crispr", "Nature 1-Col: CRISPR Editing & Western Blot Validation", "nature-1col", 146, "editorial", caption_panel_refs=["a", "b", "c"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_plasmid", "bioicons_servier_servier_plasmid", (8, 12), 16),
        b.add_dna("a_dna", (30, 18), 46, strands=("slot1", "slot4")),
        b.add_connector("a_conn", "a_plasmid", "east", "a_dna", "west", "catalysis"),
        b.add_text("a_lbl", "SpCas9 / sgRNA Locus Cleavage", (8, 34), 7, bold=True),
    ]
    b.add_panel_group("panel_a", "a", (3, 3, 83, 38), c_a, lyr)
    wb_fx = fixtures["crispr_western_blot.png"]
    b.add_source(
        "b_blot", "local", wb_fx["rel_file"], "image", "b_blot",
        79.0, 36.0, "png", wb_fx["modality"],
        dpi=381, native_px=wb_fx["native_px"], um_per_px=None, media_bytes=wb_fx["bytes"],
    )
    c_b = [
        b.add_linked_panel("b_blot", "b_blot", (5, 48), 79, 36, name="CRISPR KO Western Blot (Synthetic)"),
        b.add_text("b_lbl", "Western Blot: Target (75 kDa) / GAPDH (Synthetic)", (5, 89), 6.5, bold=True),
    ]
    b.add_panel_group("panel_b", "b", (3, 44, 83, 48), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_plot", (5, 99), 79, 42, "bar_points",
            [
                {"color": "#0072B2", "id": "sg_ntc", "label": "sgNTC", "points": [{"x": 1, "y": 96.2}, {"x": 1, "y": 102.4}, {"x": 1, "y": 101.4}], "shape": "circle"},
                {"color": "#D55E00", "id": "clone_1", "label": "KO-1", "points": [{"x": 2, "y": 12.1}, {"x": 2, "y": 15.6}, {"x": 2, "y": 14.3}], "shape": "square"},
                {"color": "#009E73", "id": "clone_2", "label": "KO-2", "points": [{"x": 3, "y": 6.8}, {"x": 3, "y": 9.4}, {"x": 3, "y": 7.8}], "shape": "triangle"},
                {"color": "#CC79A7", "id": "clone_3", "label": "KO-3", "points": [{"x": 4, "y": 9.5}, {"x": 4, "y": 12.8}, {"x": 4, "y": 10.7}], "shape": "diamond"},
            ],
            title="Target Abundance (Synthetic, n = 3)",
            x_label="Clone",
            y_label="Target / GAPDH (%)",
            x_range=(0.4, 4.6),
            y_range=(0.0, 120.0),
            show_legend=False,
            font_size_pt=7.5,
        ),
    ]
    b.add_panel_group("panel_c", "c", (3, 95, 83, 48), c_c, lyr)
    out.append(("plates/plate_nature_1col_crispr_blot.figsmith", "manuscript-plate", b.build()))

    # 2. Nature 2-col: 4-Panel TME Multi-Omics Plate with real Spatial IF LinkedPanel + ScaleBar (a, b, c, d)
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
            _scatter_population_series(
                "CD8+ IFN-γ+ (68%)", 17, (3.2, 4.6, 3.1, 4.7),
                "CD8+ Resting (32%)", 8, (3.2, 4.5, 1.0, 2.2),
                seed=201,
            ),
            title="TIL Cytokine Gate (Synthetic)",
            x_label="CD8-BV421 (log10 MFI)",
            y_label="IFN-γ-PE (log10 MFI)",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            reference_lines=[{"axis": "y", "color": "#475569", "dashed": True, "label": "IFN-γ+ gate", "value": 2.6}],
            font_size_pt=7.5,
        ),
    ]
    b.add_panel_group("panel_b", "b", (93, 3, 87, 68), c_b, lyr)
    if_fx = fixtures["tme_spatial_if.png"]
    b.add_source(
        "c_fov", "local", if_fx["rel_file"], "image", "c_fov",
        80.0, 54.0, "png", if_fx["modality"],
        dpi=381, native_px=if_fx["native_px"], um_per_px=if_fx["um_per_px"], media_bytes=if_fx["bytes"],
    )
    c_c = [
        b.add_linked_panel("c_fov", "c_fov", (6, 82), 80, 54, name="Spatial IF Micrograph (Synthetic)"),
        b.add_scale_bar("c_sbar", "c_fov", 50.0, unit="µm", corner="br", inset_mm=(3.0, 2.5), ink="#FFFFFF", stroke_pt=1.5, font_pt=7.0),
        b.add_text("c_cap", "Spatial IF: DAPI / PanCK / CD8+ TILs (Synthetic)", (6, 142), 7, bold=True),
    ]
    b.add_panel_group("panel_c", "c", (3, 75, 86, 71), c_c, lyr)
    c_d = [
        b.add_data_plot(
            "d_curve", (96, 82), 80, 60, "dose_response",
            _viability_4pl_series("Anti-PD-1 + Drug", "Isotype Control", ic50_log=-7.75, seed=202),
            title="Checkpoint Blockade Viability (Synthetic)",
            x_label="log10 [Drug] (M)",
            y_label="Tumor Viability (%)",
            x_range=(-10.2, -5.8),
            y_range=(0.0, 110.0),
            reference_lines=[{"axis": "y", "color": "#475569", "dashed": True, "label": "IC50", "value": 50.0}],
            font_size_pt=7.5,
        ),
    ]
    b.add_panel_group("panel_d", "d", (93, 75, 87, 71), c_d, lyr)
    out.append(("plates/plate_nature_2col_tme_multiomics.figsmith", "manuscript-plate", b.build()))

    # 3. Science 1-col: Compact Single-Cell Sorting Plate with accurate FSC-A/FSC-H diagonal (A, B)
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
            _facs_singlet_gate_series(seed=301),
            title="FACS Singlet Gate (Synthetic)",
            x_label="FSC-A (x10^5)",
            y_label="FSC-H (x10^5)",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            font_size_pt=7.5,
        ),
    ]
    b.add_panel_group("panel_b", "B", (2, 57, 53, 65), c_b, lyr)
    out.append(("plates/plate_science_1col_single_cell.figsmith", "manuscript-plate", b.build()))

    # 4. Science 2-col: Gene Therapy AAV Construct, Dodged Tropism, Continuous 96-Well & Positive-MOI Potency (A-D)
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
            _grouped_bar_replicates(
                [1.0, 2.0, 3.0],
                "PBS Vehicle", [[1.1, 1.4, 0.9], [1.2, 0.8, 1.5], [1.0, 1.3, 1.1]],
                "AAV8-GFP", [[21.4, 24.8, 26.1], [52.3, 57.6, 59.1], [80.2, 84.5, 87.4]],
            ),
            title="Hepatic Transduction (Synthetic)",
            x_label="Dose Tier (1e11–1e13 vg/kg)",
            y_label="GFP+ Area (%)",
            x_range=(0.4, 3.6),
            y_range=(0.0, 100.0),
            font_size_pt=7.5,
        ),
    ]
    b.add_panel_group("panel_b", "B", (62, 2, 57, 66), c_b, lyr)
    c_c = [
        b.add_microplate("c_plate", 96, (5, 84), 52, source_id=None, name="96-Well Transgene ELISA", units="ELISA (%)"),
        b.add_text("c_lbl", "Transgene ELISA (96-well, Synthetic)", (5, 132), 6.5),
    ]
    b.add_panel_group("panel_c", "C", (2, 72, 57, 72), c_c, lyr)
    c_d = [
        b.add_data_plot(
            "d_plot", (64, 82), 54, 56, "dose_response",
            _rising_4pl_series(
                [2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0],
                "AAV8 Potency", "Null Vector", ec50=3.45,
                bottom=3.5, top=96.0, hill=1.2, ctrl_base=2.2, ctrl_slope=0.35, seed=402,
            ),
            title="AAV8 Potency (Synthetic)",
            x_label="log10 MOI (vg/cell)",
            y_label="Activity (%)",
            x_range=(1.8, 5.2),
            y_range=(0.0, 110.0),
            font_size_pt=7.5,
        ),
    ]
    b.add_panel_group("panel_d", "D", (62, 72, 57, 72), c_d, lyr)
    out.append(("plates/plate_science_2col_gene_therapy.figsmith", "manuscript-plate", b.build()))

    # 5. Cell 1-col: Organoid Drug Screen with real Confocal LinkedPanel + ScaleBar (A, B, C)
    b = SceneBuilder(cat, "tpl_plate_cell_1col_organoid", "Cell 1-Col: Patient Organoid Screen", "cell-1col", 158, "cell-vibrant", caption_panel_refs=["A", "B", "C"])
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
    org_fx = fixtures["organoid_confocal.png"]
    b.add_source(
        "b_fov", "local", org_fx["rel_file"], "image", "b_fov",
        75.0, 42.0, "png", org_fx["modality"],
        dpi=406, native_px=org_fx["native_px"], um_per_px=org_fx["um_per_px"], media_bytes=org_fx["bytes"],
    )
    c_b = [
        b.add_linked_panel("b_fov", "b_fov", (5, 55), 75, 42, name="Confocal Organoid Projection (Synthetic)"),
        b.add_scale_bar("b_sbar", "b_fov", 25.0, unit="µm", corner="br", inset_mm=(3.0, 2.5), ink="#FFFFFF", stroke_pt=1.5, font_pt=7.5),
    ]
    b.add_panel_group("panel_b", "B", (2, 47, 81, 55), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_plot", (5, 111), 75, 42, "dose_response",
            _viability_4pl_series("Patient Organoid", "DMSO Control", ic50_log=-7.6, seed=501),
            title="Organoid Viability (Synthetic)",
            x_label="log10 [Compound] (M)",
            y_label="Viability (%)",
            x_range=(-10.2, -5.8),
            y_range=(0.0, 110.0),
            font_size_pt=8.6,
        ),
    ]
    b.add_panel_group("panel_c", "C", (2, 105, 81, 51), c_c, lyr)
    out.append(("plates/plate_cell_1col_organoid_screen.figsmith", "manuscript-plate", b.build()))

    # 6. Cell 2-col: CAR-T Immunotherapy Atlas with rising cytolysis across E:T = 0.25..8:1 (A, B, C, D)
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
            _scatter_population_series(
                "CD107a+ CAR-T (72%)", 18, (3.2, 4.6, 3.3, 4.7),
                "Untransduced (28%)", 7, (1.0, 2.0, 1.0, 2.0),
                seed=601,
            ),
            title="CAR-T Degranulation (Synthetic)",
            x_label="CAR-APC (log10 MFI)",
            y_label="CD107a-BV421 (log10 MFI)",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            font_size_pt=8.6,
        ),
    ]
    b.add_panel_group("panel_c", "C", (2, 78, 83, 81), c_c, lyr)
    c_d = [
        b.add_data_plot(
            "d_img", (91, 90), 79, 66, "dose_response",
            _rising_4pl_series(
                [-0.602, -0.301, 0.0, 0.301, 0.602, 0.903],
                "CD19 CAR-T", "UTD T Cells", ec50=0.05,
                bottom=5.0, top=94.0, hill=1.65, ctrl_base=3.0, ctrl_slope=4.5, seed=602,
            ),
            title="Specific Cytolysis (Synthetic)",
            x_label="log10(E:T Ratio, 0.25–8:1)",
            y_label="Target Lysis (%)",
            x_range=(-0.8, 1.1),
            y_range=(0.0, 105.0),
            font_size_pt=8.6,
        ),
    ]
    b.add_panel_group("panel_d", "D", (88, 78, 84, 81), c_d, lyr)
    out.append(("plates/plate_cell_2col_immunotherapy_atlas.figsmith", "manuscript-plate", b.build()))

    # 7. PNAS: Cortical Pyramidal Neuron Circuit with real 2P GCaMP6f LinkedPanel + positive-time Ca2+ transient (A, B, C)
    b = SceneBuilder(cat, "tpl_plate_pnas_neuro", "PNAS: Cortical Circuit & Two-Photon Imaging", "pnas", 148, "nature-pastel", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_icon("a_pyr", "niaid_424", (14, 12), 24, name="Layer 5 Pyramidal Neuron"),
        b.add_icon("a_ch", "fs_ed_sig_cav_voltage_calcium", (52, 20), 20, name="Voltage-Gated CaV Channel", style="original"),
        b.add_connector("a_c1", "a_pyr", "east", "a_ch", "west", "activation"),
        b.add_text("a_lbl", "Layer 5 Pyramidal Ca2+ Influx", (8, 66), 8, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 84, 70), c_a, lyr)
    gcamp_fx = fixtures["cortical_2p_gcamp.png"]
    b.add_source(
        "b_fov", "local", gcamp_fx["rel_file"], "image", "b_fov",
        82.0, 52.0, "png", gcamp_fx["modality"],
        dpi=381, native_px=gcamp_fx["native_px"], um_per_px=gcamp_fx["um_per_px"], media_bytes=gcamp_fx["bytes"],
    )
    c_b = [
        b.add_linked_panel("b_fov", "b_fov", (92, 12), 82, 52, name="2P GCaMP6f Micrograph (Synthetic)"),
        b.add_scale_bar("b_sbar", "b_fov", 50.0, unit="µm", corner="br", inset_mm=(3.0, 2.5), ink="#FFFFFF", stroke_pt=1.5, font_pt=7.5),
    ]
    b.add_panel_group("panel_b", "B", (89, 2, 87, 70), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_trace", (5, 86), 168, 56, "dose_response",
            _gcamp_calcium_transient_series(seed=701),
            title="Cortical Ca2+ Transient Kinetics (Synthetic, ΔF/F0)",
            x_label="Time (s)",
            y_label="ΔF / F0 (%)",
            x_range=(0.0, 60.0),
            y_range=(-5.0, 125.0),
            font_size_pt=8.6,
        ),
    ]
    b.add_panel_group("panel_c", "C", (2, 76, 174, 69), c_c, lyr)
    out.append(("plates/plate_pnas_neuro_circuit.figsmith", "manuscript-plate", b.build()))

    # 8. eLife: Host-Pathogen Cryo-TEM LinkedPanel + Calibrated 200 nm ScaleBar + Mock=0 Viral Titer (A-D)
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
    tem_fx = fixtures["virion_cryo_tem.png"]
    b.add_source(
        "b_fov", "local", tem_fx["rel_file"], "image", "b_fov",
        82.0, 54.0, "png", tem_fx["modality"],
        dpi=381, native_px=tem_fx["native_px"], um_per_px=tem_fx["um_per_px"], media_bytes=tem_fx["bytes"],
    )
    c_b = [
        b.add_linked_panel("b_fov", "b_fov", (94, 11), 82, 54, name="Cryo-TEM Virion Micrograph (Synthetic)"),
        b.add_scale_bar("b_sbar", "b_fov", 0.2, unit="nm", corner="br", inset_mm=(3.0, 2.5), ink="#0F172A", stroke_pt=1.5, font_pt=7.5),
    ]
    b.add_panel_group("panel_b", "B", (91, 2, 87, 68), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_flow", (5, 84), 80, 60, "scatter",
            _scatter_population_series(
                "Ly6G+ Neutrophils", 14, (3.4, 4.5, 3.4, 4.6),
                "Alveolar Mac.", 10, (1.5, 2.6, 1.0, 2.0),
                seed=801,
            ),
            title="Lung Myeloid Infiltrate (Synthetic)",
            x_label="CD11b (log10 MFI)",
            y_label="Ly6G (log10 MFI)",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            font_size_pt=8.6,
        ),
    ]
    b.add_panel_group("panel_c", "C", (2, 74, 86, 73), c_c, lyr)
    c_d = [
        b.add_data_plot(
            "d_sig", (94, 84), 82, 60, "bar_points",
            _grouped_bar_replicates(
                [1.0, 2.0, 3.0],
                "Mock (ND)", [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]],
                "Infected (PFU)", [[3.6, 3.9, 4.1], [5.9, 6.2, 6.5], [5.1, 5.4, 5.7]],
            ),
            title="Lung Viral Titer (Synthetic)",
            x_label="Days Post-Infection",
            y_label="log10 PFU/mL",
            x_range=(0.4, 3.6),
            y_range=(0.0, 7.5),
            font_size_pt=8.6,
        ),
    ]
    b.add_panel_group("panel_d", "D", (91, 74, 87, 73), c_d, lyr)
    out.append(("plates/plate_elife_host_pathogen.figsmith", "manuscript-plate", b.build()))

    # 9. PLOS PACE: Quantitative Assay Plate Validation (continuous 96-well + rising ELISA curve, >=11 pt plot font!)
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
        b.add_microplate("b_plate", 96, (5, 64), 58, source_id=None, name="96-Well QC Assay Plate", units="OD450 (%)"),
        b.add_text("b_lbl", "Z' = 0.84 Assay Plate (Synthetic)", (5, 114), 9),
    ]
    b.add_panel_group("panel_b", "B", (2, 52, 64, 102), c_b, lyr)
    c_c = [
        b.add_data_plot(
            "c_curve", (71, 63), 56, 86, "dose_response",
            _rising_4pl_series(
                [-2.0, -1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0],
                "4PL Standard", "Blank", ec50=0.0,
                bottom=3.0, top=98.0, hill=1.05, ctrl_base=2.2, ctrl_slope=0.1, seed=901,
            ),
            title="ELISA Curve (Synthetic)",
            x_label="log10 Conc (ng/mL)",
            y_label="OD450 (% Max)",
            x_range=(-2.2, 2.2),
            y_range=(0.0, 110.0),
            font_size_pt=11.0,
        ),
    ]
    b.add_panel_group("panel_c", "C", (68, 52, 62, 102), c_c, lyr)
    out.append(("plates/plate_plos_pace_assay_validation.figsmith", "manuscript-plate", b.build()))

    # 10. NIH R01: Specific Aims Overview (minFontPt=7 => plot font 9.8 pt, text >=8 pt, rising efficacy!)
    b = SceneBuilder(cat, "tpl_plate_nih_r01_aims", "NIH R01: Specific Aims Experimental Roadmap", "nih-r01", 148, "okabe-ito", caption_panel_refs=["A", "B", "C"])
    lyr = b.add_layer("layer_main", "Manuscript Plate")
    c_a = [
        b.add_text("a_hdr", "Aim 1: Genetic Tooling", (5, 16), 9, bold=True),
        b.add_shape("a_box", "rect", (5, 24), 54, 110, name="Aim 1 Construct Card", radius_mm=1.5, fill="#F8FAFC", stroke="stroke", stroke_pt=0.6),
        b.add_icon("a_pl", "bioicons_servier_servier_plasmid", (22, 34), 20, name="Reporter Plasmid"),
        b.add_dna("a_dna", (11, 82), 42, name="Knock-In Locus", pitch_mm=10, amplitude_mm=2.2, strands=("slot1", "slot6")),
        b.add_connector("a_c", "a_pl", "south", "a_dna", "north", "catalysis"),
        b.add_text("a_cap", "CRISPR Reporter Knock-In", (8, 118), 8.2, bold=True),
    ]
    b.add_panel_group("panel_a", "A", (2, 2, 60, 142), c_a, lyr)
    c_b = [
        b.add_text("b_hdr", "Aim 2: In Vivo Phenotype", (68, 16), 9, bold=True),
        b.add_data_plot(
            "b_img", (68, 24), 56, 54, "bar_points",
            _grouped_bar_replicates(
                [4.0, 8.0, 12.0],
                "WT Cohort", [[0.4, 0.5, 0.6], [0.5, 0.6, 0.4], [0.5, 0.7, 0.6]],
                "KO Cohort", [[1.6, 1.9, 2.1], [3.1, 3.5, 3.8], [4.6, 4.9, 5.3]],
            ),
            title="Histology (Synthetic)",
            x_label="Age (wk)",
            y_label="Pathology Score",
            x_range=(2.0, 14.0),
            y_range=(0.0, 6.0),
            font_size_pt=9.8,
        ),
        b.add_data_plot(
            "b_flow", (68, 84), 56, 54, "scatter",
            _scatter_population_series(
                "Activated", 12, (3.2, 4.5, 3.3, 4.6),
                "Naive", 10, (1.1, 2.2, 1.1, 2.2),
                seed=1001,
            ),
            title="Flow Gate (Synthetic)",
            x_label="CD44 (log10 MFI)",
            y_label="CD69 (log10 MFI)",
            x_range=(0.5, 5.0),
            y_range=(0.5, 5.0),
            font_size_pt=9.8,
        ),
    ]
    b.add_panel_group("panel_b", "B", (65, 2, 61, 142), c_b, lyr)
    c_c = [
        b.add_text("c_hdr", "Aim 3: Preclinical Efficacy", (132, 16), 9, bold=True),
        b.add_data_plot(
            "c_sig", (132, 24), 55, 114, "dose_response",
            _rising_4pl_series(
                [-1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0],
                "Lead Therapy", "Vehicle", ec50=0.45,
                bottom=4.0, top=92.0, hill=1.2, ctrl_base=2.5, ctrl_slope=0.4, seed=1002,
            ),
            title="Efficacy (Synthetic)",
            x_label="log10 Dose (mg/kg)",
            y_label="Tumor Growth Inhib. (%)",
            x_range=(-1.2, 2.2),
            y_range=(0.0, 110.0),
            font_size_pt=9.8,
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
    b.add_icon("cd8", "niaid_762", (36, 48), 12, layer_id=lyr, name="LCK Src Kinase")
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
    b.add_icon("tlr", "niaid_700", (64, 22), 16, layer_id=lyr, name="Surface TLR")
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
    b.add_icon("ldlr", "niaid_945", (74, 22), 16, layer_id=lyr, name="Endocytic Receptor")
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
    b.add_text("lbl_esc", "Endosomal Escape -> Translation", (76, 94), 7, bold=True, layer_id=lyr)
    out.append(("pathways/pathway_lnp_mrna_delivery.figsmith", "pathway", b.build()))

    # 19. Synaptic Transmission
    b = SceneBuilder(cat, "tpl_pathway_synapse", "Glutamatergic Synaptic Transmission & Ca2+ Signaling", "science-2col", 104, "okabe-ito")
    lyr = b.add_layer("layer_main", "Pathway")
    b.add_text("title", "Synaptic Vesicle Release & Postsynaptic Ion Channels", (6, 9), 8, bold=True, layer_id=lyr)
    b.add_icon("pre_n", "niaid_424", (12, 16), 20, layer_id=lyr, name="Presynaptic Terminal")
    b.add_icon("ampa", "bioicons_servier_servier_exchanger_protein_green", (48, 42), 14, layer_id=lyr, name="AMPA Receptor")
    b.add_icon("ca_ch", "bioicons_servier_servier_channel_membrane_red_2", (84, 42), 14, layer_id=lyr, name="Voltage-Gated Ca2+ Channel")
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
    b.add_text("t0", "Day 0: Prime", (46, 68), 7, bold=True, layer_id=lyr)
    b.add_text("t14", "Day 14: Boost", (78, 68), 7, bold=True, layer_id=lyr)
    b.add_text("t28", "Day 28: ELISA / Neutralization", (112, 68), 7, bold=True, layer_id=lyr)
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

    # 23. 96-Well Dose-Response Plate Assay (continuous 96-well + exact 8-point 3-fold serial dilution!)
    b = SceneBuilder(cat, "tpl_workflow_96well_dose_response", "96-Well High-Throughput Dose-Response Assay", "nature-2col", 102, "okabe-ito")
    lyr = b.add_layer("layer_main", "Workflow")
    b.add_text("title", "Serial Dilution -> 96-Well Plate -> 4PL IC50 Fit", (10, 10), 9, bold=True, layer_id=lyr)
    b.add_labware("stock", "tube", (10, 26), 12, 24, 0.85, "slot1", layer_id=lyr, name="Compound Stock")
    b.add_icon("pip", "niaid_408", (34, 24), 20, layer_id=lyr, name="Multichannel Pipettor")
    b.add_microplate("plate96", 96, (66, 26), 54, source_id=None, layer_id=lyr, name="96-Well Assay Plate", units="Inhibition (%)")
    # Exact 8-point 3-fold serial dilution from 10 uM down to 4.57 nM (step = log10(3) = 0.4771)
    xs_8pt_3fold = [round(-5.0 - k * math.log10(3.0), 3) for k in reversed(range(8))]
    b.add_data_plot(
        "curve", (128, 20), 50, 52, "dose_response",
        _rising_4pl_series(
            xs_8pt_3fold,
            "Compound (IC50 120 nM)", "DMSO Vehicle", ec50=-6.92,
            bottom=2.5, top=96.5, hill=1.2, ctrl_base=1.8, ctrl_slope=0.25, n_rep=3, seed=2301,
        ),
        layer_id=lyr,
        name="4PL Dose-Response Curve",
        title="4PL IC50 Fit (Synthetic)",
        x_label="log10 [Drug] (M)",
        y_label="Inhibition (%)",
        x_range=(-8.8, -4.6),
        y_range=(0.0, 110.0),
        font_size_pt=7.5,
    )
    b.add_connector("c1", "stock", "east", "pip", "west", "transport", layer_id=lyr)
    b.add_connector("c2", "pip", "east", "plate96", "west", "transport", layer_id=lyr)
    b.add_connector("c3", "plate96", "east", "curve", "west", "catalysis", layer_id=lyr)
    b.add_text("note", "8-point 3-fold serial dilution (4.6 nM – 10 µM, n = 3 technical replicates, synthetic)", (10, 82), 7, layer_id=lyr)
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
    b.add_icon("dish", "bioicons_servier_servier_petri_dish_with_colony_red", (10, 26), 20, layer_id=lyr, name="Basement Matrix Seeding")
    b.add_icon("org1", "niaid_665", (46, 26), 20, layer_id=lyr, name="Organoid Expansion")
    b.add_microplate("plate24", 24, (82, 26), 44, source_id=None, layer_id=lyr, name="24-Well Drug Matrix", units="Viability (%)")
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
    fixtures = materialize_cc0_fixtures()
    all_templates = make_plates(catalog, fixtures) + make_pathways(catalog) + make_workflows(catalog)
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
