#!/usr/bin/env python3
"""Generate FigSmith V3 Publication Figure Batch 02:
AI Biology, Bio Foundation Models & Generative Protein/Genome Design.

Outputs (4 canonical figsmith-v1.0.0 templates + index.json-compatible manifest):
  1. corpus/templates/v3_figures/v3_aibio_multimodal_cell_fm.figsmith         (nature-2col, 183 mm)
  2. corpus/templates/v3_figures/v3_aibio_generative_protein_design.figsmith  (science-2col, 121 mm per JOURNAL_SPECS)
  3. corpus/templates/v3_figures/v3_aibio_genome_lm_regulatory.figsmith       (cell-2col, 174 mm)
  4. corpus/templates/v3_figures/v3_aibio_virtual_cell_perturbation.figsmith  (nature-2col, 183 mm)
  5. corpus/templates/v3_figures/manifest_batch_02.json

Strictly validates every generated file via `validate_templates.validate_one(...)`,
asserts canonical byte equality (`to_canonical_bytes`), ensures CVD-safe Okabe-Ito
categorical separation (`FIG-004` deltaE >= 12), and audits geometry
(>= 4 mm margins, >= 7 pt type, 40-110 nodes, zero text/icon overlaps).
"""
from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_templates as bt  # noqa: E402
import validate_templates as vt  # noqa: E402

OUT_DIR = bt.TEMPLATES_DIR / "v3_figures"
MANIFEST_PATH = OUT_DIR / "manifest_batch_02.json"

# Accessible, high-contrast neutral & Okabe-Ito-harmonized ink constants (UPPERCASE hex per PAINT_RE)
INK_DARK = "#0F172A"
INK_BODY = "#1E293B"
INK_MUTED = "#475569"
ARROW_INK = "#334155"     # Achromatic editorial workflow arrow (exempt from FIG-004 stroke collisions)
CARD_BG = "#F8FAFC"       # Unified clean off-white card surface (ΔE >= 12 vs all Okabe-Ito fills)
CARD_STROKE = "#CBD5E1"
BASELINE_BAR = "#475569"  # Dark slate baseline bar (ΔE >= 14.78 vs all Okabe-Ito slots & CARD_BG)
FUNNEL_NAVY = "#1E3A8A"   # Deep navy funnel stage 1 (CR 10.36 vs #FFFFFF, ΔE >= 14.55 vs slot1/teal)
FUNNEL_BLUE = "#0072B2"   # Okabe-Ito blue funnel stage 2 (CR 5.19 vs #FFFFFF)
FUNNEL_TEAL = "#006B4F"   # Deep teal funnel stage 3 (CR 6.53 vs #FFFFFF, ΔE >= 29.6 vs blue/navy)

# High-contrast semantic text inks (all WCAG AA >= 4.96 on both #FFFFFF and #F8FAFC)
INK_BLUE = "#005A8D"
INK_TEAL = "#006B4F"
INK_AMBER = "#9A3412"
INK_PURPLE = "#6B21A8"
INK_VERMILION = "#9A3412"


def _srgb_u8_to_lin(c: int) -> float:
    x = c / 255.0
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def _lin_to_srgb_u8(x: float) -> int:
    x = max(0.0, min(1.0, x))
    y = 12.92 * x if x <= 0.0031308 else 1.055 * (x ** (1.0 / 2.4)) - 0.055
    return int(round(max(0.0, min(1.0, y)) * 255.0))


def oklab_lerp_hex(low_hex: str, high_hex: str, t: float) -> str:
    """Exact Björn Ottosson OKLab linear interpolation matching `figsmith-core::color::oklab_lerp_hex`."""
    def to_oklab(hx: str) -> Tuple[float, float, float]:
        r = _srgb_u8_to_lin(int(hx[1:3], 16))
        g = _srgb_u8_to_lin(int(hx[3:5], 16))
        b = _srgb_u8_to_lin(int(hx[5:7], 16))
        l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
        m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
        s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
        l_, m_, s_ = math.copysign(abs(l) ** (1.0 / 3.0), l), math.copysign(abs(m) ** (1.0 / 3.0), m), math.copysign(abs(s) ** (1.0 / 3.0), s)
        return (
            0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
        )

    c = max(0.0, min(1.0, t))
    lo = to_oklab(low_hex)
    hi = to_oklab(high_hex)
    L = lo[0] + (hi[0] - lo[0]) * c
    a = lo[1] + (hi[1] - lo[1]) * c
    b = lo[2] + (hi[2] - lo[2]) * c

    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    bl = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return f"#{_lin_to_srgb_u8(r):02X}{_lin_to_srgb_u8(g):02X}{_lin_to_srgb_u8(bl):02X}"


def mk_runs(
    parts: List[Tuple[str, str]],
    bold: bool = False,
    italic: bool = False,
    ink: str = INK_DARK,
) -> List[Dict[str, Any]]:
    """Build schema-valid text runs with explicit baseline ('normal' | 'sub' | 'super')."""
    return [
        {"baseline": base, "bold": bold, "ink": ink, "italic": italic, "text": txt}
        for txt, base in parts
    ]


class V3SceneBuilder(bt.SceneBuilder):
    """Schema-strict builder extending SceneBuilder with V2 optional fields and editorial helpers."""

    def add_icon(
        self,
        nid: str,
        icon_id: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        layer_id: Optional[str] = None,
        name: Optional[str] = None,
        rotation_deg: float = 0,
        style: str = "original",
    ) -> str:
        return super().add_icon(
            nid=nid,
            icon_id=icon_id,
            origin_mm=origin_mm,
            width_mm=width_mm,
            layer_id=layer_id,
            name=name,
            rotation_deg=rotation_deg,
            style=style,
        )

    def add_text(
        self,
        nid: str,
        text: str,
        origin_mm: Tuple[float, float],
        font_pt: Optional[float] = None,
        layer_id: Optional[str] = None,
        bold: bool = False,
        italic: bool = False,
        ink: str = INK_DARK,
        align: str = "left",
        runs: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        pt = font_pt if font_pt is not None else max(7.0, float(self.spec["bodyPt"]))
        assert pt >= 7.0, f"{nid}: V3 typography requires fontPt >= 7.0, got {pt}"
        return super().add_text(
            nid=nid,
            text=text,
            origin_mm=origin_mm,
            font_pt=pt,
            layer_id=layer_id,
            bold=bold,
            italic=italic,
            ink=ink,
            align=align,
            runs=runs,
        )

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
        stroke_pt: float = 0.6,
        opacity: float = 1,
        stroke_dash: Optional[str] = None,
    ) -> str:
        if stroke is not None:
            assert stroke_pt >= 0.5, f"{nid}: strokePt {stroke_pt} < 0.5 (FIG-008)"
        node_id = super().add_shape(
            nid=nid,
            kind=kind,
            origin_mm=origin_mm,
            width_mm=width_mm,
            height_mm=height_mm,
            layer_id=layer_id,
            name=name,
            radius_mm=radius_mm,
            fill=fill,
            stroke=stroke,
            stroke_pt=stroke_pt,
            opacity=opacity,
        )
        if stroke_dash is not None:
            self.nodes[node_id]["strokeDash"] = stroke_dash
        return node_id

    def add_connector(
        self,
        nid: str,
        from_node: str,
        from_port: str,
        to_node: str,
        to_port: str,
        kind: str = "activation",
        route: str = "straight",
        stroke: str = ARROW_INK,
        stroke_pt: float = 0.85,
        layer_id: Optional[str] = None,
        name: str = "Pathway Connector",
        bend_mm: Optional[float] = None,
        badge: Optional[str] = None,
    ) -> str:
        assert stroke_pt >= 0.5, f"{nid}: connector strokePt {stroke_pt} < 0.5"
        node_id = super().add_connector(
            nid=nid,
            from_node=from_node,
            from_port=from_port,
            to_node=to_node,
            to_port=to_port,
            kind=kind,
            route=route,
            stroke=stroke,
            stroke_pt=stroke_pt,
            layer_id=layer_id,
            name=name,
        )
        if bend_mm is not None:
            self.nodes[node_id]["bendMm"] = bend_mm
        if badge is not None:
            assert len(badge) <= 24, f"{nid}: connector badge too long: {badge}"
            self.nodes[node_id]["badge"] = badge
        return node_id

    def add_microplate_continuous(
        self,
        nid: str,
        fmt: int,
        origin_mm: Tuple[float, float],
        width_mm: float,
        low_hex: str = "#EFF6FF",
        high_hex: str = "#0072B2",
        units: str = "ELISA OD450",
        layer_id: Optional[str] = None,
        name: str = "Screening Microplate",
    ) -> str:
        cols = {6: 3, 12: 4, 24: 6, 48: 8, 96: 12, 384: 24}[fmt]
        rows = fmt // cols
        wells: List[Dict[str, Any]] = []
        for r in range(rows):
            for c in range(cols):
                # Synthetic sigmoidal binder hit-enrichment ELISA signal across columns/rows in [0, 1]
                val = round(0.10 + 0.86 / (1.0 + math.exp(-1.15 * (c - (cols - 1) * 0.48 + 0.18 * (r - 1.5)))), 4)
                fill = oklab_lerp_hex(low_hex, high_hex, val)
                wells.append({"fill": fill, "status": "ok", "value": val})
        node = {
            **self._base(nid, name),
            "colorEncoding": "continuous",
            "colorRamp": {"high": high_hex, "low": low_hex},
            "format": fmt,
            "originMm": [origin_mm[0], origin_mm[1]],
            "rotationDeg": 0,
            "scale": 1,
            "showColorbar": False,
            "sourceId": None,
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
        offset_mm: Tuple[float, float] = (1.2, 4.4),
    ) -> str:
        nid = super().add_panel_group(gid, letter, frame, children, layer_id, name)
        self.nodes[nid]["panel"]["offsetMm"] = [offset_mm[0], offset_mm[1]]
        return nid


def add_panel_backdrop(
    b: V3SceneBuilder,
    prefix: str,
    frame: Tuple[float, float, float, float],
    title: str,
    title_x_offset: float = 8.5,
) -> List[str]:
    """Crisp transparent publication panel frame (artboard is white) + header rule + bold title."""
    x, y, w, h = frame
    return [
        b.add_shape(
            f"{prefix}_frame_bg",
            "rect",
            (x, y),
            w,
            h,
            name=f"Panel {prefix} frame",
            radius_mm=2.0,
            fill=None,
            stroke="#CBD5E1",
            stroke_pt=0.6,
        ),
        b.add_shape(
            f"{prefix}_hdr_rule",
            "line",
            (x + 2.0, y + 7.4),
            w - 4.0,
            0.0,
            name=f"Panel {prefix} header divider",
            fill=None,
            stroke="#CBD5E1",
            stroke_pt=0.5,
        ),
        b.add_text(
            f"{prefix}_title",
            title,
            (x + title_x_offset, y + 5.2),
            font_pt=7.8,
            bold=True,
            ink=INK_DARK,
        ),
    ]


# ---------------------------------------------------------------------------
# Figure 1: Multimodal Single-Cell & Spatial Foundation Model (nature-2col, 183 mm)
# ---------------------------------------------------------------------------
def build_fig1_multimodal_cell_fm(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, Dict[str, Any], str]:
    doc_id = "v3_aibio_multimodal_cell_fm"
    title = "Multimodal Single-Cell and Spatial Foundation Model Architecture"
    b = V3SceneBuilder(
        cat,
        doc_id,
        title,
        preset="nature-2col",
        height_mm=158,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature Methods Architecture Plate")

    # Panel a (x=4, y=4, w=85.5, h=72): Multi-modal corpus tokenization
    fa = (4.0, 4.0, 85.5, 72.0)
    ca = add_panel_backdrop(b, "a", fa, "Corpus tokenization: scRNA-seq + spatial")
    ca += [
        # Two input modality cards on left
        b.add_shape("a_card_scrna", "rect", (7.0, 14.0), 34.0, 26.5, name="scRNA-seq corpus", radius_mm=2.0, fill=CARD_BG, stroke="slot3", stroke_pt=0.75),
        b.add_icon("a_ic_scrna", "fs_ed_droplet_microfluidic", (18.5, 16.0), 11.0, name="Dissociated scRNA-seq"),
        b.add_text("a_lbl_scrna1", "Dissociated scRNA-seq", (24.0, 32.0), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("a_lbl_scrna2", "50M cells, 20k genes", (24.0, 36.8), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("a_card_spatial", "rect", (7.0, 45.0), 34.0, 27.0, name="Spatial corpus", radius_mm=2.0, fill=CARD_BG, stroke="slot1", stroke_pt=0.75),
        b.add_icon("a_ic_spatial", "fs_ed_omx_barcoded_spatial_array", (18.5, 47.0), 11.0, name="Spatial transcriptomics array"),
        b.add_text("a_lbl_sp1", "Spatial transcriptomics", (24.0, 63.0), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("a_lbl_sp2", "Spot/cell (x, y) coords", (24.0, 67.8), 7.0, ink=INK_MUTED, align="center"),

        # Right side: rank-ordered token & positional embedding block
        b.add_shape("a_card_tok", "rect", (49.0, 14.0), 37.5, 58.0, name="Tokenization block", radius_mm=2.0, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.7),
        b.add_icon("a_ic_fm", "fs_ed_omx_single_cell_foundation_model", (61.75, 16.2), 12.0, name="Cell FM tokenizer"),
        b.add_text("a_lbl_tok_hdr", "Rank-value tokens", (67.75, 32.5), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_shape("a_tok1", "rect", (52.5, 35.5), 30.5, 6.4, name="CLS token", radius_mm=1.2, fill=None, stroke="slot4", stroke_pt=0.65),
        b.add_text("a_tok1_t", "[CLS] + assay meta", (67.75, 39.9), 7.0, ink=INK_PURPLE, align="center"),
        b.add_shape("a_tok2", "rect", (52.5, 44.1), 30.5, 6.4, name="Gene rank token", radius_mm=1.2, fill=None, stroke="slot3", stroke_pt=0.65),
        b.add_text(
            "a_tok2_t",
            "g1 > g2 > ... > gk",
            (67.75, 48.5),
            7.0,
            ink=INK_TEAL,
            align="center",
            runs=mk_runs([("g", "normal"), ("1", "sub"), (" > g", "normal"), ("2", "sub"), (" > … > g", "normal"), ("k", "sub")], ink=INK_TEAL),
        ),
        b.add_shape("a_tok3", "rect", (52.5, 52.7), 30.5, 6.4, name="Spatial Fourier pos token", radius_mm=1.2, fill=None, stroke="slot1", stroke_pt=0.65),
        b.add_text("a_tok3_t", "2D Fourier pos(x, y)", (67.75, 57.1), 7.0, ink=INK_BLUE, align="center"),
        b.add_text("a_lbl_tok_ft", "Mask 15% tokens", (67.75, 66.2), 7.0, italic=True, ink=INK_MUTED, align="center"),

        b.add_connector("a_c1", "a_card_scrna", "east", "a_card_tok", "west", "activation", "orthogonal", stroke=ARROW_INK, stroke_pt=0.85),
        b.add_connector("a_c2", "a_card_spatial", "east", "a_card_tok", "west", "activation", "orthogonal", stroke=ARROW_INK, stroke_pt=0.85),
    ]
    b.add_panel_group("panel_a", "a", fa, ca, lyr, "Panel a: Multi-modal tokenization")

    # Panel b (x=93.5, y=4, w=85.5, h=72): Masked transformer stack + cross-modal alignment
    fb = (93.5, 4.0, 85.5, 72.0)
    cb = add_panel_backdrop(b, "b", fb, "Masked transformer & cross-modal alignment")
    cb += [
        # Left column: Transformer encoder stack
        b.add_shape("b_enc_box", "rect", (96.5, 14.0), 36.5, 58.0, name="Transformer encoder stack", radius_mm=2.0, fill=CARD_BG, stroke="slot4", stroke_pt=0.75),
        b.add_icon("b_ic_attn", "fs_ed_omx_attention_head_matrix", (108.75, 16.0), 12.0, name="Multi-head self-attention"),
        b.add_text("b_lbl_enc", "Encoder stack (L = 24)", (114.75, 32.3), 7.0, bold=True, ink=INK_PURPLE, align="center"),
        b.add_shape("b_blk1", "rect", (98.75, 35.3), 32.0, 7.2, name="FlashAttention block", radius_mm=1.2, fill=None, stroke="slot4", stroke_pt=0.6),
        b.add_text("b_blk1_t", "FlashAttn (16 heads)", (114.75, 40.1), 7.0, ink=INK_DARK, align="center"),
        b.add_shape("b_blk2", "rect", (98.75, 45.0), 32.0, 7.2, name="SwiGLU FFN block", radius_mm=1.2, fill=None, stroke="#94A3B8", stroke_pt=0.6),
        b.add_text("b_blk2_t", "SwiGLU FFN + RMSNorm", (114.75, 49.8), 7.0, ink=INK_DARK, align="center"),
        b.add_shape("b_blk3", "rect", (98.75, 54.7), 32.0, 7.2, name="Masked gene head", radius_mm=1.2, fill=None, stroke="slot2", stroke_pt=0.65),
        b.add_text(
            "b_blk3_t",
            "L_MLM gene recovery",
            (114.75, 59.5),
            7.0,
            ink=INK_AMBER,
            align="center",
            runs=mk_runs([("L", "normal"), ("MLM", "sub"), (" gene recovery", "normal")], ink=INK_AMBER),
        ),
        b.add_text(
            "b_lbl_dim",
            "d_model = 1024",
            (114.75, 68.0),
            7.0,
            italic=True,
            ink=INK_MUTED,
            align="center",
            runs=mk_runs([("d", "normal"), ("model", "sub"), (" = 1024", "normal")], italic=True, ink=INK_MUTED),
        ),

        # Right column: Cross-modal alignment & latent fusion
        b.add_shape("b_align_box", "rect", (141.0, 14.0), 35.0, 34.0, name="Cross-modal alignment", radius_mm=2.0, fill=CARD_BG, stroke="slot1", stroke_pt=0.75),
        b.add_icon("b_ic_clip", "fs_ed_omx_contrastive_clip_multimodal", (152.5, 16.0), 12.0, name="Contrastive cross-modal encoder"),
        b.add_text("b_lbl_al1", "Spatial–RNA align", (158.5, 32.3), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("b_lbl_al2", "InfoNCE + niche kNN", (158.5, 37.0), 7.0, ink=INK_MUTED, align="center"),
        b.add_text(
            "b_lbl_al3",
            "L = L_MLM + λL_align",
            (158.5, 42.4),
            7.0,
            italic=True,
            ink=INK_BODY,
            align="center",
            runs=mk_runs([("L = L", "normal"), ("MLM", "sub"), (" + λL", "normal"), ("align", "sub")], italic=True, ink=INK_BODY),
        ),

        b.add_shape("b_lat_box", "rect", (141.0, 54.0), 35.0, 18.0, name="Shared cell embedding", radius_mm=2.0, fill=CARD_BG, stroke="slot3", stroke_pt=0.75),
        b.add_text(
            "b_lbl_lat1",
            "Shared latent z_cell",
            (158.5, 61.2),
            7.0,
            bold=True,
            ink=INK_TEAL,
            align="center",
            runs=mk_runs([("Shared latent z", "normal"), ("cell", "sub")], bold=True, ink=INK_TEAL),
        ),
        b.add_text("b_lbl_lat2", "Batch-invariant 512d", (158.5, 67.2), 7.0, ink=INK_MUTED, align="center"),

        b.add_connector("b_c1", "b_enc_box", "east", "b_align_box", "west", "activation", "orthogonal", stroke=ARROW_INK, stroke_pt=0.85),
        b.add_connector("b_c2", "b_align_box", "south", "b_lat_box", "north", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.85),
    ]
    b.add_panel_group("panel_b", "b", fb, cb, lyr, "Panel b: Transformer & alignment")

    # Panel c (x=4, y=80, w=85.5, h=74): Zero-shot downstream transfer tasks
    fc = (4.0, 80.0, 85.5, 74.0)
    cc = add_panel_backdrop(b, "c", fc, "Zero-shot downstream transfer tasks")
    cc += [
        b.add_shape("c_hub", "rect", (14.5, 90.0), 64.5, 10.5, name="Frozen foundation backbone", radius_mm=2.0, fill=CARD_BG, stroke="slot4", stroke_pt=0.8),
        b.add_text(
            "c_hub_t",
            "Frozen CellFM embeddings z_cell (zero-shot)",
            (46.75, 96.5),
            7.2,
            bold=True,
            ink=INK_PURPLE,
            align="center",
            runs=mk_runs([("Frozen CellFM embeddings z", "normal"), ("cell", "sub"), (" (zero-shot)", "normal")], bold=True, ink=INK_PURPLE),
        ),

        # 3 task columns
        b.add_shape("c_t1", "rect", (6.8, 108.5), 25.0, 41.5, name="Niche deconvolution card", radius_mm=2.0, fill=CARD_BG, stroke="slot1", stroke_pt=0.75),
        b.add_icon("c_ic_t1", "fs_ed_omx_niche_clustering_domains", (13.3, 111.0), 12.0, name="Spatial niche deconvolution"),
        b.add_text("c_t1_l1", "Niche deconv.", (19.3, 128.0), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("c_t1_l2", "Cell fractions", (19.3, 134.2), 7.0, ink=INK_BODY, align="center"),
        b.add_text("c_t1_l3", "JSD = 0.08", (19.3, 142.0), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_shape("c_t2", "rect", (34.25, 108.5), 25.0, 41.5, name="Perturbation shift card", radius_mm=2.0, fill=CARD_BG, stroke="slot6", stroke_pt=0.75),
        b.add_icon("c_ic_t2", "fs_ed_omx_counterfactual_transport_map", (40.75, 111.0), 12.0, name="Perturbation shift map"),
        b.add_text("c_t2_l1", "Perturb. shift", (46.75, 128.0), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text("c_t2_l2", "KO / drug Δexpr", (46.75, 134.2), 7.0, ink=INK_BODY, align="center"),
        b.add_text("c_t2_l3", "r = 0.82", (46.75, 142.0), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_shape("c_t3", "rect", (61.7, 108.5), 25.0, 41.5, name="Cell annotation card", radius_mm=2.0, fill=CARD_BG, stroke="slot3", stroke_pt=0.75),
        b.add_icon("c_ic_t3", "fs_ed_omx_cell_type_label_transfer", (68.2, 111.0), 12.0, name="Cell-type label transfer"),
        b.add_text("c_t3_l1", "Cell annotation", (74.2, 128.0), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("c_t3_l2", "Cross-tissue query", (74.2, 134.2), 7.0, ink=INK_BODY, align="center"),
        b.add_text("c_t3_l3", "F1 = 0.91", (74.2, 142.0), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_connector("c_c1", "c_hub", "south", "c_t1", "north", "activation", "orthogonal", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("c_c2", "c_hub", "south", "c_t2", "north", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("c_c3", "c_hub", "south", "c_t3", "north", "activation", "orthogonal", stroke=ARROW_INK, stroke_pt=0.8),
    ]
    b.add_panel_group("panel_c", "c", fc, cc, lyr, "Panel c: Zero-shot transfer")

    # Panel d (x=93.5, y=80, w=85.5, h=74): Benchmark comparison & scaling law
    # Strictly proportional zero-origin horizontal bar lengths: width_mm = value * 41.0
    fd = (93.5, 80.0, 85.5, 74.0)
    cd = add_panel_backdrop(b, "d", fd, "Zero-shot benchmark & compute scaling")
    cd += [
        b.add_shape("d_bench_card", "rect", (96.5, 90.0), 79.5, 33.5, name="Benchmark comparison card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.65),
        b.add_text("d_bench_hdr", "Cross-cohort Macro-F1 (zero-shot, 0–1 scale)", (99.5, 94.8), 7.0, bold=True, ink=INK_DARK),

        b.add_text("d_m1", "CellFM (ours)", (99.5, 101.2), 7.0, bold=True, ink=INK_BLUE),
        b.add_shape("d_b1", "rect", (124.5, 97.6), round(0.91 * 41.0, 2), 4.4, name="CellFM bar", radius_mm=0.9, fill="slot1", stroke=None),
        b.add_text("d_v1", "0.91", (163.5, 101.2), 7.0, bold=True, ink=INK_BLUE),

        b.add_text("d_m2", "scGPT-style", (99.5, 107.6), 7.0, ink=INK_BODY),
        b.add_shape("d_b2", "rect", (124.5, 104.0), round(0.84 * 41.0, 2), 4.4, name="scGPT bar", radius_mm=0.9, fill="slot5", stroke=None),
        b.add_text("d_v2", "0.84", (160.6, 107.6), 7.0, ink=INK_BODY),

        b.add_text("d_m3", "Geneformer", (99.5, 114.0), 7.0, ink=INK_BODY),
        b.add_shape("d_b3", "rect", (124.5, 110.4), round(0.81 * 41.0, 2), 4.4, name="Geneformer bar", radius_mm=0.9, fill="slot2", stroke=None),
        b.add_text("d_v3", "0.81", (159.4, 114.0), 7.0, ink=INK_BODY),

        b.add_text("d_m4", "scVI baseline", (99.5, 120.4), 7.0, ink=INK_MUTED),
        b.add_shape("d_b4", "rect", (124.5, 116.8), round(0.75 * 41.0, 2), 4.4, name="scVI bar", radius_mm=0.9, fill=BASELINE_BAR, stroke=None),
        b.add_text("d_v4", "0.75", (157.0, 120.4), 7.0, ink=INK_MUTED),

        # Bottom subcard: scaling law progression
        b.add_shape("d_scale_card", "rect", (96.5, 127.0), 79.5, 23.0, name="Scaling law card", radius_mm=2.0, fill=CARD_BG, stroke="slot2", stroke_pt=0.75),
        b.add_icon("d_ic_scale", "fs_ed_omx_benchmark_leaderboard_bars", (99.0, 132.5), 11.5, name="Scaling benchmark plot"),
        b.add_text(
            "d_sc_hdr",
            "Power-law scaling (L ~ N^-0.14)",
            (113.5, 133.2),
            7.0,
            bold=True,
            ink=INK_AMBER,
            runs=mk_runs([("Power-law scaling (L ∝ N", "normal"), ("−0.14", "super"), (")", "normal")], bold=True, ink=INK_AMBER),
        ),
        b.add_text("d_sc_1", "10M → 0.79  |  100M → 0.86  |  1B → 0.91", (113.5, 139.4), 7.0, ink=INK_DARK),
        b.add_text(
            "d_sc_2",
            "50M cells + 12M spatial spots (R2 = 0.98)",
            (113.5, 145.6),
            7.0,
            ink=INK_MUTED,
            runs=mk_runs([("50M cells + 12M spatial spots (R", "normal"), ("2", "super"), (" = 0.98)", "normal")], ink=INK_MUTED),
        ),
    ]
    b.add_panel_group("panel_d", "d", fd, cd, lyr, "Panel d: Benchmark & scaling")

    caption = (
        "Multimodal single-cell and spatial transcriptomics foundation model. "
        "(a) Dissociated scRNA-seq profiles and spatially resolved transcriptomics spots are unified into "
        "rank-ordered gene tokens with 2D Fourier spatial coordinate embeddings and 15% random masking. "
        "(b) A 24-layer FlashAttention masked transformer encoder couples masked gene recovery (L_MLM) with "
        "contrastive spatial-transcriptomic alignment (L_align) to produce batch-invariant 512-dimensional cell embeddings. "
        "(c) Frozen embeddings transfer zero-shot to spatial niche deconvolution, genetic/chemical perturbation shift "
        "prediction, and cross-tissue cell-type annotation. "
        "(d) Zero-shot benchmark comparison against specialist and single-modality baselines alongside compute and "
        "parameter scaling laws from 10M to 1B parameters."
    )
    return "v3_figures/v3_aibio_multimodal_cell_fm.figsmith", "workflow", b.build(), caption


# ---------------------------------------------------------------------------
# Figure 2: De Novo Generative Protein Binder Design (science-2col, 121 mm per JOURNAL_SPECS)
# ---------------------------------------------------------------------------
def build_fig2_generative_protein_design(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, Dict[str, Any], str]:
    doc_id = "v3_aibio_generative_protein_design"
    title = "De Novo Protein Binder Design, Confidence Filtering and Validation"
    # JOURNAL_SPECS["science-2col"]: widthMm == 121, labelCase == "upper" (A, B, C, D), safeHeightMm == 220.
    b = V3SceneBuilder(
        cat,
        doc_id,
        title,
        preset="science-2col",
        height_mm=192,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Science De Novo Binder Plate")

    # Panel A (x=4, y=4, w=113, h=42): Target epitope & SE(3) diffusion backbone denoising (t = T → 0)
    fa = (4.0, 4.0, 113.0, 42.0)
    ca = add_panel_backdrop(b, "a", fa, "Target epitope & SE(3) backbone denoising (t = T → 0)", title_x_offset=9.0)
    ca += [
        b.add_shape("a_s1", "rect", (6.5, 14.0), 23.0, 29.0, name="Target epitope card", radius_mm=1.8, fill=CARD_BG, stroke="slot1", stroke_pt=0.7),
        b.add_icon("a_ic1", "fs_ed_str_antiviral_minibinder_complex", (12.5, 15.8), 11.0, name="Target epitope hotspot"),
        b.add_text("a_t1a", "Epitope", (18.0, 31.8), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("a_t1b", "Hotspots", (18.0, 37.0), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("a_s2", "rect", (35.0, 14.0), 23.0, 29.0, name="Noise t=T card", radius_mm=1.8, fill=CARD_BG, stroke="slot4", stroke_pt=0.7),
        b.add_icon("a_ic2", "fs_ed_sta2_diffusion_protein_backbone", (41.0, 15.8), 11.0, name="SE(3) diffusion step"),
        b.add_text("a_t2a", "t = T", (46.5, 31.8), 7.0, bold=True, ink=INK_PURPLE, align="center"),
        b.add_text("a_t2b", "SE(3) prior", (46.5, 37.0), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("a_s3", "rect", (63.5, 14.0), 23.0, 29.0, name="Denoising t=T/2 card", radius_mm=1.8, fill=CARD_BG, stroke="slot5", stroke_pt=0.7),
        b.add_icon("a_ic3", "fs_ed_sta2_equivariant_se3_transformer", (69.5, 15.8), 11.0, name="SE(3)-equivariant IPA"),
        b.add_text("a_t3a", "t = T/2", (75.0, 31.8), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("a_t3b", "IPA frames", (75.0, 37.0), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("a_s4", "rect", (92.0, 14.0), 22.5, 29.0, name="Denoised fold t=0 card", radius_mm=1.8, fill=CARD_BG, stroke="slot3", stroke_pt=0.75),
        b.add_icon("a_ic4", "fs_ed_str_denovo_miniprotein_binder", (97.75, 15.8), 11.0, name="De novo binder backbone"),
        b.add_text("a_t4a", "t = 0", (103.25, 31.8), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("a_t4b", "De novo", (103.25, 37.0), 7.0, ink=INK_MUTED, align="center"),

        b.add_connector("a_c1", "a_s1", "east", "a_s2", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("a_c2", "a_s2", "east", "a_s3", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("a_c3", "a_s3", "east", "a_s4", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
    ]
    b.add_panel_group("panel_a", "A", fa, ca, lyr, "Panel A: SE(3) backbone diffusion")

    # Panel B (x=4, y=50, w=113, h=42): Inverse folding + pLDDT / ipTM confidence funnel
    fb = (4.0, 50.0, 113.0, 42.0)
    cb = add_panel_backdrop(b, "b", fb, "Inverse folding & pLDDT / ipTM filtering funnel", title_x_offset=9.0)
    cb += [
        b.add_shape("b_inv", "rect", (6.5, 60.0), 25.5, 29.0, name="Inverse folding GNN", radius_mm=1.8, fill=CARD_BG, stroke="slot3", stroke_pt=0.7),
        b.add_icon("b_ic_inv", "fs_ed_sta2_equivariant_inverse_folding", (13.75, 61.5), 11.0, name="Inverse folding MPNN"),
        b.add_text("b_inv_t1", "Inverse fold", (19.25, 77.5), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("b_inv_t2", "MPNN seqs", (19.25, 82.8), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("b_fold", "rect", (38.0, 60.0), 26.5, 29.0, name="All-atom structure filter", radius_mm=1.8, fill=CARD_BG, stroke="slot4", stroke_pt=0.7),
        b.add_icon("b_ic_fold", "fs_ed_sta2_equivariant_multimer_complex", (45.75, 61.5), 11.0, name="Complex structure prediction"),
        b.add_text("b_fld_t1", "Complex fold", (51.25, 77.5), 7.0, bold=True, ink=INK_PURPLE, align="center"),
        b.add_text("b_fld_t2", "PAE < 5 Å", (51.25, 82.8), 7.0, ink=INK_MUTED, align="center"),

        # Filtering funnel subcard on right (3 CVD-safe high-contrast stepped bars)
        b.add_shape("b_fun_box", "rect", (70.0, 60.0), 44.5, 29.0, name="Confidence filtering funnel", radius_mm=1.8, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.65),
        b.add_shape("b_f1", "rect", (72.5, 62.5), 39.5, 6.2, name="Stage 1: 10,000 designs", radius_mm=1.0, fill=FUNNEL_NAVY, stroke=None),
        b.add_text("b_f1_t", "10,000 backbones", (92.25, 66.8), 7.0, bold=True, ink="#FFFFFF", align="center"),
        b.add_shape("b_f2", "rect", (75.5, 71.0), 33.5, 6.2, name="Stage 2: pLDDT > 90", radius_mm=1.0, fill=FUNNEL_BLUE, stroke=None),
        b.add_text("b_f2_t", "480 pLDDT > 90", (92.25, 75.3), 7.0, bold=True, ink="#FFFFFF", align="center"),
        b.add_shape("b_f3", "rect", (78.5, 79.5), 27.5, 6.2, name="Stage 3: ipTM > 0.85", radius_mm=1.0, fill=FUNNEL_TEAL, stroke=None),
        b.add_text("b_f3_t", "48 ipTM > 0.85", (92.25, 83.8), 7.0, bold=True, ink="#FFFFFF", align="center"),

        b.add_connector("b_c1", "b_inv", "east", "b_fold", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("b_c2", "b_fold", "east", "b_fun_box", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
    ]
    b.add_panel_group("panel_b", "B", fb, cb, lyr, "Panel B: Inverse folding & funnel")

    # Panel C (x=4, y=96, w=113, h=42): Wet-lab synthesis, display screening & SPR kinetics
    fc = (4.0, 96.0, 113.0, 42.0)
    cc = add_panel_backdrop(b, "c", fc, "Gene synthesis, display screen & SPR affinity", title_x_offset=9.0)
    cc += [
        b.add_shape("c_syn_box", "rect", (6.5, 106.0), 21.0, 29.0, name="Gene synthesis box", radius_mm=1.8, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.7),
        b.add_icon("c_ic_tube", "fs_studio_open_microtube_with_pellet", (11.5, 108.5), 11.0, name="Oligo pool synthesis tube"),
        b.add_text("c_syn_t", "Oligo pool", (17.0, 129.8), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_shape("c_disp_box", "rect", (32.5, 106.0), 21.5, 29.0, name="Display screen box", radius_mm=1.8, fill=CARD_BG, stroke="slot2", stroke_pt=0.7),
        b.add_icon("c_ic_disp", "fs_ed_bacteriophage", (37.75, 108.5), 11.0, name="Phage/yeast display library"),
        b.add_text("c_disp_t", "Display", (43.25, 129.8), 7.0, bold=True, ink=INK_AMBER, align="center"),

        b.add_shape("c_plate_box", "rect", (59.0, 106.0), 26.0, 29.0, name="ELISA screening plate box", radius_mm=1.8, fill=CARD_BG, stroke="slot1", stroke_pt=0.7),
        b.add_microplate_continuous("c_plate", 24, (61.5, 108.5), 21.0, low_hex="#EFF6FF", high_hex="#0072B2", units="ELISA OD450", name="24-Well Binder Screen"),
        b.add_text("c_plate_t", "HT-ELISA", (72.0, 129.8), 7.0, bold=True, ink=INK_BLUE, align="center"),

        b.add_shape("c_spr_box", "rect", (90.0, 106.0), 24.5, 29.0, name="SPR validation box", radius_mm=1.8, fill=CARD_BG, stroke="slot3", stroke_pt=0.75),
        b.add_icon("c_ic_spr", "fs_ed_lab2_spr_multicycle_kinetics", (96.25, 107.8), 12.0, name="SPR multi-cycle kinetics"),
        b.add_text(
            "c_spr_t1",
            "SPR Kd",
            (102.25, 124.8),
            7.0,
            bold=True,
            ink=INK_TEAL,
            align="center",
            runs=mk_runs([("SPR K", "normal"), ("d", "sub")], bold=True, ink=INK_TEAL),
        ),
        b.add_text("c_spr_t2", "1.4 nM", (102.25, 130.8), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_connector("c_c1", "c_syn_box", "east", "c_disp_box", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("c_c2", "c_disp_box", "east", "c_plate_box", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("c_c3", "c_plate_box", "east", "c_spr_box", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
    ]
    b.add_panel_group("panel_c", "C", fc, cc, lyr, "Panel C: Wet-lab screen & SPR")

    # Panel D (x=4, y=142, w=113, h=46): Designed binder-target docking on cell membrane
    fd = (4.0, 142.0, 113.0, 46.0)
    cd = add_panel_backdrop(b, "d", fd, "Binder–target docking at plasma membrane", title_x_offset=9.0)
    cd += [
        # Clean compartment split right along membrane centerline y=170.5 (no white gap, no extra tint fill)
        b.add_shape("d_intra_bg", "rect", (6.5, 170.5), 62.0, 15.0, name="Cytoplasm compartment", radius_mm=1.2, fill=CARD_BG, stroke=None),
        b.add_text("d_lbl_ext", "Extracellular", (8.2, 155.8), 7.0, italic=True, ink=INK_MUTED),
        b.add_text("d_lbl_int", "Cytoplasm", (8.2, 182.8), 7.0, italic=True, ink=INK_MUTED),

        b.add_icon("d_binder", "fs_ed_str_denovo_miniprotein_binder", (26.0, 150.0), 9.5, name="De novo minibinder"),
        b.add_icon("d_receptor", "niaid_651", (24.75, 163.5), 12.0, name="Cell-surface target receptor", style="studio"),
        b.add_membrane(
            "d_mem",
            (8.0, 170.5),
            59.0,
            curve_y=-1.6,
            name="Target cell lipid bilayer",
            docks=[{"gapMm": 9.0, "iconId": "d_receptor", "side": "left", "t": 0.39}],
            head="slot1",
            tail="slot2",
            thickness_mm=3.2,
            head_radius_mm=0.5,
            spacing_mm=1.3,
        ),
        b.add_shape("d_sig_blk", "rect", (40.5, 176.4), 26.5, 7.6, name="Downstream signaling blocked", radius_mm=1.4, fill=CARD_BG, stroke="slot6", stroke_pt=0.75),
        b.add_text("d_sig_t", "Signal blocked", (53.75, 181.4), 7.0, bold=True, ink=INK_VERMILION, align="center"),

        # Clear vertical bidirectional binding arrow aligned to centered north port, clean orthogonal inhibition to Signal blocked
        b.add_connector("d_c_bind", "d_binder", "south", "d_receptor", "north", "bidirectional", "straight", stroke="slot1", stroke_pt=0.85),
        b.add_connector("d_c_inh", "d_receptor", "south", "d_sig_blk", "west", "inhibition", "orthogonal", stroke="slot6", stroke_pt=0.85),

        # Right-hand docking metrics summary card (thermodynamically consistent: ΔG = RT ln(1.4 nM) = -12.1 kcal/mol at 298 K)
        b.add_shape("d_met_card", "rect", (71.5, 151.5), 43.0, 34.0, name="Interface metrics card", radius_mm=1.8, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.7),
        b.add_text("d_m_hdr", "Complex metrics", (74.5, 157.0), 7.2, bold=True, ink=INK_DARK),
        b.add_text(
            "d_m1",
            "Kd = 1.4 nM (SPR)",
            (74.5, 163.5),
            7.0,
            bold=True,
            ink=INK_TEAL,
            runs=mk_runs([("K", "normal"), ("d", "sub"), (" = 1.4 nM (SPR)", "normal")], bold=True, ink=INK_TEAL),
        ),
        b.add_text("d_m2", "ΔG = −12.1 kcal/mol", (74.5, 169.8), 7.0, ink=INK_BODY),
        b.add_text(
            "d_m3",
            "BSA = 1,640 Å2",
            (74.5, 176.1),
            7.0,
            ink=INK_BODY,
            runs=mk_runs([("BSA = 1,640 Å", "normal"), ("2", "super")], ink=INK_BODY),
        ),
        b.add_text(
            "d_m4",
            "IC50 = 3.8 nM",
            (74.5, 182.4),
            7.0,
            bold=True,
            ink=INK_BLUE,
            runs=mk_runs([("IC", "normal"), ("50", "sub"), (" = 3.8 nM", "normal")], bold=True, ink=INK_BLUE),
        ),
    ]
    b.add_panel_group("panel_d", "D", fd, cd, lyr, "Panel D: Membrane binder docking")

    caption = (
        "De novo protein binder generation, in silico confidence filtering, and experimental validation. "
        "(A) Target epitope hotspot selection conditions an SE(3)-equivariant diffusion model that denoises "
        "random rigid-body frames (t = T) through invariant point attention (IPA) steps into folded binder backbones (t = 0). "
        "(B) Structure-conditioned inverse folding designs amino acid sequences evaluated by all-atom complex prediction, "
        "filtering 10,000 candidates to 48 high-confidence designs (pLDDT > 90, ipTM > 0.85, PAE < 5 Å). "
        "(C) Selected designs undergo pooled oligo gene synthesis, surface display panning, 24-well high-throughput ELISA "
        "screening, and multi-cycle surface plasmon resonance (SPR) kinetics (Kd = 1.4 nM). "
        "(D) Top de novo minibinder docks onto the extracellular epitope of a membrane-embedded target receptor "
        "to sterically inhibit downstream signaling (ΔG = -12.1 kcal/mol at 298 K, BSA = 1,640 Å², IC50 = 3.8 nM)."
    )
    return "v3_figures/v3_aibio_generative_protein_design.figsmith", "workflow", b.build(), caption


# ---------------------------------------------------------------------------
# Figure 3: Long-Context DNA Foundation Model (cell-2col, 174 mm)
# ---------------------------------------------------------------------------
def build_fig3_genome_lm_regulatory(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, Dict[str, Any], str]:
    doc_id = "v3_aibio_genome_lm_regulatory"
    title = "Long-Context DNA Foundation Model for Regulatory Genomics and Design"
    b = V3SceneBuilder(
        cat,
        doc_id,
        title,
        preset="cell-2col",
        height_mm=160,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Cell Genomics Foundation Plate")

    # Panel A (x=4, y=4, w=81, h=74): Megabase DNA -> hybrid SSM / dilated attention
    fa = (4.0, 4.0, 81.0, 74.0)
    ca = add_panel_backdrop(b, "a", fa, "Megabase DNA hybrid SSM & attention", title_x_offset=10.5)
    ca += [
        b.add_shape("a_dna_box", "rect", (7.0, 13.5), 75.0, 14.5, name="Megabase genomic DNA track", radius_mm=1.8, fill=CARD_BG, stroke="slot1", stroke_pt=0.7),
        b.add_dna("a_dna", (10.0, 20.5), 48.0, name="Megabase B-DNA locus", pitch_mm=9.6, amplitude_mm=2.2, strands=("slot1", "slot6")),
        b.add_text("a_dna_lbl1", "1 Mb DNA", (70.0, 19.2), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("a_dna_lbl2", "1 bp / k-mer", (70.0, 24.4), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("a_tok_box", "rect", (7.0, 32.5), 32.0, 42.0, name="DNA token embedding", radius_mm=1.8, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.7),
        b.add_icon("a_ic_tok", "fs_ed_omx_dna_foundation_model_tokens", (17.0, 34.5), 12.0, name="DNA foundation tokens"),
        b.add_text("a_tok_t1", "Nucleotide tokens", (23.0, 51.5), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text("a_tok_t2", "A/C/G/T + strand", (23.0, 57.0), 7.0, ink=INK_MUTED, align="center"),
        b.add_text(
            "a_tok_t3",
            "10^6 bp window",
            (23.0, 62.7),
            7.0,
            ink=INK_BLUE,
            align="center",
            runs=mk_runs([("10", "normal"), ("6", "super"), (" bp window", "normal")], ink=INK_BLUE),
        ),
        b.add_text("a_tok_t4", "Self-supervised", (23.0, 68.7), 7.0, italic=True, ink=INK_MUTED, align="center"),

        b.add_shape("a_ssm_box", "rect", (46.0, 32.5), 36.0, 18.0, name="Hybrid SSM layers", radius_mm=1.8, fill=CARD_BG, stroke="slot3", stroke_pt=0.75),
        b.add_text("a_ssm_t1", "Hybrid SSM / Hyena", (64.0, 39.5), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("a_ssm_t2", "Sub-quadr. motifs", (64.0, 45.5), 7.0, ink=INK_BODY, align="center"),

        b.add_shape("a_att_box", "rect", (46.0, 55.5), 36.0, 19.0, name="Dilated attention layers", radius_mm=1.8, fill=CARD_BG, stroke="slot4", stroke_pt=0.75),
        b.add_icon("a_ic_att", "fs_ed_omx_multihead_genomic_attention", (48.0, 59.5), 11.0, name="Long-range genomic attention"),
        b.add_text("a_att_t1", "Dilated attn", (70.5, 63.0), 7.0, bold=True, ink=INK_PURPLE, align="center"),
        b.add_text("a_att_t2", "100 kb loops", (70.5, 69.2), 7.0, ink=INK_BODY, align="center"),

        b.add_connector("a_c1", "a_dna_box", "south", "a_tok_box", "north", "activation", "orthogonal", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("a_c2", "a_tok_box", "east", "a_ssm_box", "west", "activation", "orthogonal", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("a_c3", "a_ssm_box", "south", "a_att_box", "north", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
    ]
    b.add_panel_group("panel_a", "A", fa, ca, lyr, "Panel A: Megabase DNA backbone")

    # Panel B (x=89, y=4, w=81, h=74): Zero-shot variant effect scoring
    fb = (89.0, 4.0, 81.0, 74.0)
    cb = add_panel_backdrop(b, "b", fb, "Zero-shot variant effect scoring (Δ log P)", title_x_offset=10.5)
    cb += [
        # 2x2 regulatory class grid
        b.add_shape("b_p1", "rect", (92.0, 13.5), 36.0, 26.8, name="Promoter disruption card", radius_mm=1.8, fill=CARD_BG, stroke="slot1", stroke_pt=0.7),
        b.add_icon("b_ic1", "fs_ed_epi_cpg_promoter_broad_tss", (94.0, 16.0), 11.0, name="Promoter TSS"),
        b.add_text("b_p1_t1", "Promoter", (116.5, 20.0), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("b_p1_t2", "TSS motif", (116.5, 25.4), 7.0, ink=INK_MUTED, align="center"),
        b.add_text("b_p1_t3", "Δ = −3.8", (110.0, 35.6), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_shape("b_p2", "rect", (131.0, 13.5), 36.0, 26.8, name="Enhancer disruption card", radius_mm=1.8, fill=CARD_BG, stroke="slot2", stroke_pt=0.7),
        b.add_icon("b_ic2", "fs_ed_epi_coactivator_mediator_loop", (133.0, 16.0), 11.0, name="Distal enhancer bridge"),
        b.add_text("b_p2_t1", "Enhancer", (155.5, 20.0), 7.0, bold=True, ink=INK_AMBER, align="center"),
        b.add_text("b_p2_t2", "TF binding", (155.5, 25.4), 7.0, ink=INK_MUTED, align="center"),
        b.add_text("b_p2_t3", "Δ = −2.6", (149.0, 35.6), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_shape("b_p3", "rect", (92.0, 43.2), 36.0, 26.8, name="Splice junction disruption card", radius_mm=1.8, fill=CARD_BG, stroke="slot6", stroke_pt=0.7),
        b.add_icon("b_ic3", "fs_ed_epi_spliceosome_active_complex", (94.0, 45.7), 11.0, name="Spliceosome complex"),
        b.add_text("b_p3_t1", "Splice site", (116.5, 49.7), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text("b_p3_t2", "Donor / acc.", (116.5, 55.1), 7.0, ink=INK_MUTED, align="center"),
        b.add_text("b_p3_t3", "Δ = −4.9", (110.0, 65.3), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_shape("b_p4", "rect", (131.0, 43.2), 36.0, 26.8, name="CTCF anchor disruption card", radius_mm=1.8, fill=CARD_BG, stroke="slot4", stroke_pt=0.7),
        b.add_icon("b_ic4", "fs_ed_epi_ctcf_convergent_anchors", (133.0, 45.7), 11.0, name="CTCF loop anchor"),
        b.add_text("b_p4_t1", "CTCF site", (155.5, 49.7), 7.0, bold=True, ink=INK_PURPLE, align="center"),
        b.add_text("b_p4_t2", "TAD border", (155.5, 55.1), 7.0, ink=INK_MUTED, align="center"),
        b.add_text("b_p4_t3", "Δ = −3.1", (149.0, 65.3), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_text("b_foot", "Zero-shot log P(alt) − log P(ref) across non-coding SNVs", (129.5, 74.8), 7.0, italic=True, ink=INK_MUTED, align="center"),
    ]
    b.add_panel_group("panel_b", "B", fb, cb, lyr, "Panel B: Variant effect scoring")

    # Panel C (x=4, y=82, w=81, h=74): Synthetic enhancer & CRISPR-Cas co-design
    fc = (4.0, 82.0, 81.0, 74.0)
    cc = add_panel_backdrop(b, "c", fc, "Generative enhancer & CRISPR-Cas co-design", title_x_offset=10.5)
    cc += [
        b.add_shape("c_s1", "rect", (7.0, 92.5), 21.5, 38.0, name="Conditional prompt box", radius_mm=1.8, fill=CARD_BG, stroke="slot4", stroke_pt=0.7),
        b.add_text("c_s1_t1", "Cell-type", (17.75, 100.5), 7.0, bold=True, ink=INK_PURPLE, align="center"),
        b.add_text("c_s1_t2", "prompt", (17.75, 106.0), 7.0, bold=True, ink=INK_PURPLE, align="center"),
        b.add_text("c_s1_t3", "HepG2 ON", (17.75, 114.5), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("c_s1_t4", "K562 OFF", (17.75, 121.0), 7.0, bold=True, ink=INK_VERMILION, align="center"),

        b.add_shape("c_s2", "rect", (33.5, 92.5), 22.5, 38.0, name="Synthetic enhancer design", radius_mm=1.8, fill=CARD_BG, stroke="slot3", stroke_pt=0.7),
        b.add_icon("c_ic2", "fs_ed_omx_enhancer_promoter_hub", (39.25, 94.5), 11.0, name="Synthetic enhancer hub"),
        b.add_text("c_s2_t1", "Synth. CRE", (44.75, 111.5), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("c_s2_t2", "200 bp de novo", (44.75, 117.5), 7.0, ink=INK_MUTED, align="center"),
        b.add_text("c_s2_t3", "18× specif.", (44.75, 124.0), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_shape("c_s3", "rect", (61.0, 92.5), 21.5, 38.0, name="CRISPR-Cas co-design", radius_mm=1.8, fill=CARD_BG, stroke="slot1", stroke_pt=0.7),
        b.add_icon("c_ic3", "fs_studio_spcas9_r_loop", (66.25, 94.5), 11.0, name="SpCas9 R-loop co-design"),
        b.add_text("c_s3_t1", "Cas + sgRNA", (71.75, 111.5), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("c_s3_t2", "PAM + locus", (71.75, 117.5), 7.0, ink=INK_MUTED, align="center"),
        b.add_text("c_s3_t3", "94% on-tgt", (71.75, 124.0), 7.0, bold=True, ink=INK_DARK, align="center"),

        b.add_connector("c_c1", "c_s1", "east", "c_s2", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),
        b.add_connector("c_c2", "c_s2", "east", "c_s3", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.8),

        b.add_shape("c_out_bar", "rect", (7.0, 136.0), 75.5, 16.0, name="MPRA & off-target gate", radius_mm=1.8, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.65),
        b.add_text("c_out_t1", "In silico MPRA + off-target screen", (44.75, 142.5), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text("c_out_t2", "Zero high-risk off-target sites → wet-lab library", (44.75, 148.5), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel_group("panel_c", "C", fc, cc, lyr, "Panel C: Enhancer & CRISPR co-design")

    # Panel D (x=89, y=82, w=81, h=74): Chromatin & expression track prediction vs assay
    fd = (89.0, 82.0, 81.0, 74.0)
    cd = add_panel_backdrop(b, "d", fd, "Predicted vs experimental assay tracks", title_x_offset=10.5)
    cd += [
        b.add_shape("d_trk_bg", "rect", (92.0, 92.5), 75.0, 41.5, name="Genomic browser track card", radius_mm=1.8, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.65),
        b.add_text("d_locus", "Locus chr11: 5.20–5.40 Mb (HBB cluster)", (95.0, 97.4), 7.0, bold=True, ink=INK_DARK),

        # Track 1: ATAC Pred (Okabe-Ito Blue slot1)
        b.add_text("d_t1_l", "ATAC pred", (94.0, 105.0), 7.0, bold=True, ink=INK_BLUE),
        b.add_shape("d_t1_b", "line", (115.0, 106.0), 49.0, 0.0, name="ATAC pred baseline", fill=None, stroke="#94A3B8", stroke_pt=0.5),
        b.add_shape("d_t1_p1", "rect", (120.0, 100.5), 5.0, 5.5, name="ATAC pred peak 1", radius_mm=0.6, fill="slot1", stroke=None),
        b.add_shape("d_t1_p2", "rect", (138.0, 99.5), 7.0, 6.5, name="ATAC pred peak 2", radius_mm=0.6, fill="slot1", stroke=None),
        b.add_shape("d_t1_p3", "rect", (154.0, 102.0), 4.5, 4.0, name="ATAC pred peak 3", radius_mm=0.6, fill="slot1", stroke=None),

        # Track 2: ATAC Obs (Okabe-Ito Sky Blue slot5)
        b.add_text("d_t2_l", "ATAC obs", (94.0, 113.5), 7.0, bold=True, ink=INK_TEAL),
        b.add_shape("d_t2_b", "line", (115.0, 114.5), 49.0, 0.0, name="ATAC obs baseline", fill=None, stroke="#94A3B8", stroke_pt=0.5),
        b.add_shape("d_t2_p1", "rect", (120.2, 109.2), 4.8, 5.3, name="ATAC obs peak 1", radius_mm=0.6, fill="slot3", stroke=None),
        b.add_shape("d_t2_p2", "rect", (137.8, 108.2), 7.2, 6.3, name="ATAC obs peak 2", radius_mm=0.6, fill="slot3", stroke=None),
        b.add_shape("d_t2_p3", "rect", (154.2, 110.6), 4.3, 3.9, name="ATAC obs peak 3", radius_mm=0.6, fill="slot3", stroke=None),

        # Track 3: RNA Pred (Okabe-Ito Vermilion slot6)
        b.add_text("d_t3_l", "RNA pred", (94.0, 122.0), 7.0, bold=True, ink=INK_VERMILION),
        b.add_shape("d_t3_b", "line", (115.0, 123.0), 49.0, 0.0, name="RNA pred baseline", fill=None, stroke="#94A3B8", stroke_pt=0.5),
        b.add_shape("d_t3_p1", "rect", (134.0, 118.2), 14.0, 4.8, name="RNA pred exon 1", radius_mm=0.6, fill="slot6", stroke=None),
        b.add_shape("d_t3_p2", "rect", (152.0, 119.4), 9.0, 3.6, name="RNA pred exon 2", radius_mm=0.6, fill="slot6", stroke=None),

        # Track 4: RNA Obs (Okabe-Ito Amber slot2)
        b.add_text("d_t4_l", "RNA obs", (94.0, 130.5), 7.0, bold=True, ink=INK_AMBER),
        b.add_shape("d_t4_b", "line", (115.0, 131.5), 49.0, 0.0, name="RNA obs baseline", fill=None, stroke="#94A3B8", stroke_pt=0.5),
        b.add_shape("d_t4_p1", "rect", (134.2, 126.8), 13.6, 4.7, name="RNA obs exon 1", radius_mm=0.6, fill="slot2", stroke=None),
        b.add_shape("d_t4_p2", "rect", (152.2, 128.0), 8.8, 3.5, name="RNA obs exon 2", radius_mm=0.6, fill="slot2", stroke=None),

        # Bottom summary card with icon
        b.add_shape("d_sum", "rect", (92.0, 137.0), 75.0, 15.0, name="Track correlation summary", radius_mm=1.8, fill=CARD_BG, stroke="slot3", stroke_pt=0.7),
        b.add_icon("d_ic_trk", "fs_ed_atac_chip_tracks", (94.5, 139.0), 10.5, name="ATAC/ChIP alignment profile"),
        b.add_text("d_sum_t1", "ATAC-seq r = 0.87 | CAGE/RNA r = 0.84", (108.0, 143.5), 7.0, bold=True, ink=INK_DARK),
        b.add_text("d_sum_t2", "Held-out chromosomes (128 bp bins)", (108.0, 149.2), 7.0, ink=INK_MUTED),
    ]
    b.add_panel_group("panel_d", "D", fd, cd, lyr, "Panel D: Predicted vs assay tracks")

    caption = (
        "Long-context DNA foundation model for regulatory genomics and cis-regulatory design. "
        "(A) Megabase B-DNA sequences (10^6 bp) are tokenized at single-nucleotide resolution and processed by "
        "hybrid sub-quadratic state-space layers (SSM/Hyena) interleaved with dilated multi-head attention to capture "
        "local motifs and 100 kb-to-1 Mb chromatin interactions. "
        "(B) Zero-shot log-likelihood ratios score non-coding variant disruption across CpG promoters, distal enhancers, "
        "5'/3' splice junctions, and convergent CTCF TAD anchors. "
        "(C) Guided conditional generation co-designs cell-type-specific 200 bp synthetic enhancers and CRISPR-Cas9 "
        "sgRNA payloads screened in silico for MPRA activity and off-target safety. "
        "(D) Predicted ATAC-seq chromatin accessibility and RNA-seq expression tracks align closely with experimental "
        "assays across held-out chromosomes (r = 0.87 ATAC, r = 0.84 RNA)."
    )
    return "v3_figures/v3_aibio_genome_lm_regulatory.figsmith", "workflow", b.build(), caption


# ---------------------------------------------------------------------------
# Figure 4: AI Virtual Cell Graphical Abstract (nature-2col, 183 mm)
# ---------------------------------------------------------------------------
def build_fig4_virtual_cell_perturbation(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, Dict[str, Any], str]:
    doc_id = "v3_aibio_virtual_cell_perturbation"
    title = "AI Virtual Cell: Multi-Scale World Model and Closed-Loop Perturbation"
    b = V3SceneBuilder(
        cat,
        doc_id,
        title,
        preset="nature-2col",
        height_mm=160,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature AI Virtual Cell Plate")

    # Panel a (x=4, y=4, w=85.5, h=74): Multi-scale biological inputs
    fa = (4.0, 4.0, 85.5, 74.0)
    ca = add_panel_backdrop(b, "a", fa, "Multi-scale cellular & perturbation inputs")
    ca += [
        b.add_shape("a_i1", "rect", (7.0, 14.0), 37.5, 25.0, name="Molecular sequence input", radius_mm=1.8, fill=CARD_BG, stroke="slot1", stroke_pt=0.7),
        b.add_icon("a_ic1", "fs_ed_omx_dna_foundation_model_tokens", (9.0, 18.0), 11.0, name="DNA and protein sequence"),
        b.add_text("a_i1_t1", "Sequence", (31.5, 23.0), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("a_i1_t2", "DNA / protein", (31.5, 29.0), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("a_i2", "rect", (48.5, 14.0), 37.5, 25.0, name="Cellular state input", radius_mm=1.8, fill=CARD_BG, stroke="slot3", stroke_pt=0.7),
        b.add_icon("a_ic2", "fs_ed_omx_umap_cell_clusters", (50.5, 18.0), 11.0, name="Single-cell omics state"),
        b.add_text("a_i2_t1", "Cell state", (73.0, 23.0), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("a_i2_t2", "scRNA / ATAC", (73.0, 29.0), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("a_i3", "rect", (7.0, 42.0), 37.5, 25.0, name="Spatial niche input", radius_mm=1.8, fill=CARD_BG, stroke="slot5", stroke_pt=0.7),
        b.add_icon("a_ic3", "fs_ed_omx_barcoded_spatial_array", (9.0, 46.0), 11.0, name="Spatial niche coordinates"),
        b.add_text("a_i3_t1", "Spatial niche", (31.5, 51.0), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("a_i3_t2", "Tissue context", (31.5, 57.0), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("a_i4", "rect", (48.5, 42.0), 37.5, 25.0, name="Perturbation action input", radius_mm=1.8, fill=CARD_BG, stroke="slot2", stroke_pt=0.7),
        b.add_icon("a_ic4", "fs_ed_small_molecule", (50.5, 46.0), 11.0, name="Chemical and genetic perturbations"),
        b.add_text("a_i4_t1", "Perturbation", (73.0, 51.0), 7.0, bold=True, ink=INK_AMBER, align="center"),
        b.add_text("a_i4_t2", "Drug / CRISPR", (73.0, 57.0), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("a_fuse", "rect", (7.0, 69.8), 79.0, 6.4, name="Unified state token strip", radius_mm=1.4, fill=CARD_BG, stroke=ARROW_INK, stroke_pt=0.7),
        b.add_text(
            "a_fuse_t",
            "Unified state z0 + action up -> World Model",
            (46.5, 74.2),
            7.0,
            bold=True,
            ink=INK_DARK,
            align="center",
            runs=mk_runs([("Unified state z", "normal"), ("0", "sub"), (" + action u", "normal"), ("p", "sub"), (" → World Model", "normal")], bold=True, ink=INK_DARK),
        ),
    ]
    b.add_panel_group("panel_a", "a", fa, ca, lyr, "Panel a: Multi-scale inputs")

    # Panel b (x=93.5, y=4, w=85.5, h=74): Latent world-model state transition operator
    fb = (93.5, 4.0, 85.5, 74.0)
    cb = add_panel_backdrop(b, "b", fb, "Latent world-model transition operator")
    cb += [
        b.add_shape("b_in", "rect", (96.5, 16.0), 21.5, 36.0, name="Perturbed input state", radius_mm=1.8, fill=CARD_BG, stroke="slot2", stroke_pt=0.7),
        b.add_icon("b_ic_in", "fs_ed_epi_crispr_pooled_screen_lib", (101.25, 19.5), 12.0, name="Genetic/chemical perturbation"),
        b.add_text(
            "b_in_t1",
            "State zt",
            (107.25, 35.0),
            7.0,
            bold=True,
            ink=INK_DARK,
            align="center",
            runs=mk_runs([("State z", "normal"), ("t", "sub")], bold=True, ink=INK_DARK),
        ),
        b.add_text(
            "b_in_t2",
            "+ action up",
            (107.25, 41.5),
            7.0,
            ink=INK_AMBER,
            align="center",
            runs=mk_runs([("+ action u", "normal"), ("p", "sub")], ink=INK_AMBER),
        ),

        b.add_shape("b_wm", "rect", (123.5, 16.0), 25.5, 36.0, name="Neural world-model operator", radius_mm=2.0, fill=CARD_BG, stroke="slot1", stroke_pt=0.8),
        b.add_icon("b_ic_wm", "fs_ed_omx_multimodal_foundation_hub", (130.25, 18.0), 12.0, name="Multimodal world model"),
        b.add_text(
            "b_wm_t1",
            "Operator Fθ",
            (136.25, 35.5),
            7.0,
            bold=True,
            ink=INK_BLUE,
            align="center",
            runs=mk_runs([("Operator F", "normal"), ("θ", "sub")], bold=True, ink=INK_BLUE),
        ),
        b.add_text(
            "b_wm_t2",
            "zt+1 = Fθ(z, u)",
            (136.25, 42.0),
            7.0,
            italic=True,
            ink=INK_BODY,
            align="center",
            runs=mk_runs([("z", "normal"), ("t+1", "sub"), (" = F", "normal"), ("θ", "sub"), ("(z, u)", "normal")], italic=True, ink=INK_BODY),
        ),

        b.add_shape("b_out", "rect", (154.5, 16.0), 21.5, 36.0, name="Predicted trajectory", radius_mm=1.8, fill=CARD_BG, stroke="slot3", stroke_pt=0.75),
        b.add_icon("b_ic_out", "fs_ed_omx_counterfactual_transport_map", (159.75, 18.0), 11.0, name="Post-perturbation trajectory"),
        b.add_text("b_out_t1", "Rollout", (165.25, 35.0), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("b_out_t2", "ΔExpr & fate", (165.25, 41.5), 7.0, ink=INK_MUTED, align="center"),

        b.add_connector("b_c1", "b_in", "east", "b_wm", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.85),
        b.add_connector("b_c2", "b_wm", "east", "b_out", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.85),

        # Causal mechanistic readout strip below
        b.add_shape("b_dag_card", "rect", (96.5, 57.0), 79.5, 17.5, name="Causal gene regulatory readout", radius_mm=1.8, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.65),
        b.add_icon("b_ic_dag", "fs_ed_omx_causal_perturbation_dag", (99.0, 60.0), 11.0, name="Causal perturbation DAG"),
        b.add_text("b_dag_t1", "Counterfactual trajectory & causal GRN", (113.0, 64.5), 7.0, bold=True, ink=INK_DARK),
        b.add_text("b_dag_t2", "Predicts unseen gene combos & dose–time shifts", (113.0, 70.5), 7.0, ink=INK_MUTED),
    ]
    b.add_panel_group("panel_b", "b", fb, cb, lyr, "Panel b: World-model transition")

    # Panel c (x=4, y=82, w=85.5, h=74): Active-learning closed experimental loop
    fc = (4.0, 82.0, 85.5, 74.0)
    cc = add_panel_backdrop(b, "c", fc, "Active-learning closed experimental loop")
    cc += [
        # 4 loop nodes in 2x2 clockwise cycle
        b.add_shape("c_l1", "rect", (7.5, 93.0), 34.5, 25.5, name="Lab robotics execution", radius_mm=1.8, fill=CARD_BG, stroke="slot1", stroke_pt=0.75),
        b.add_icon("c_ic1", "fs_ed_lab2_robot_liquid_handler_96head", (9.5, 98.5), 11.0, name="Automated lab robotics"),
        b.add_text("c_l1_t1", "1. Robotics", (31.0, 103.5), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("c_l1_t2", "Automated", (31.0, 109.5), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("c_l2", "rect", (51.5, 93.0), 34.5, 25.5, name="High-content assay readout", radius_mm=1.8, fill=CARD_BG, stroke="slot3", stroke_pt=0.75),
        b.add_icon("c_ic2", "fs_ed_sequencing_flowcell", (53.5, 98.5), 11.0, name="Sequencing assay readout"),
        b.add_text("c_l2_t1", "2. Assay", (75.0, 103.5), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text("c_l2_t2", "Perturb-seq", (75.0, 109.5), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("c_l3", "rect", (51.5, 126.5), 34.5, 25.5, name="Uncertainty estimation", radius_mm=1.8, fill=CARD_BG, stroke="slot4", stroke_pt=0.75),
        b.add_icon("c_ic3", "fs_ed_omx_bayesian_neural_ensemble", (53.5, 132.0), 11.0, name="Epistemic uncertainty ensemble"),
        b.add_text("c_l3_t1", "3. Update", (75.0, 137.0), 7.0, bold=True, ink=INK_PURPLE, align="center"),
        b.add_text("c_l3_t2", "Posterior σ", (75.0, 143.0), 7.0, ink=INK_MUTED, align="center"),

        b.add_shape("c_l4", "rect", (7.5, 126.5), 34.5, 25.5, name="Active batch acquisition", radius_mm=1.8, fill=CARD_BG, stroke="slot2", stroke_pt=0.75),
        b.add_icon("c_ic4", "fs_ed_omx_active_learning_lab_loop", (9.5, 132.0), 11.0, name="Active learning acquisition"),
        b.add_text("c_l4_t1", "4. Acquire", (31.0, 137.0), 7.0, bold=True, ink=INK_AMBER, align="center"),
        b.add_text("c_l4_t2", "Max info gain", (31.0, 143.0), 7.0, ink=INK_MUTED, align="center"),

        # Closed clockwise loop connectors (consistent solid directional arrows)
        b.add_connector("c_e1", "c_l1", "east", "c_l2", "west", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.85),
        b.add_connector("c_e2", "c_l2", "south", "c_l3", "north", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.85),
        b.add_connector("c_e3", "c_l3", "west", "c_l4", "east", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.85),
        b.add_connector("c_e4", "c_l4", "north", "c_l1", "south", "activation", "straight", stroke=ARROW_INK, stroke_pt=0.85),
    ]
    b.add_panel_group("panel_c", "c", fc, cc, lyr, "Panel c: Closed-loop active learning")

    # Panel d (x=93.5, y=82, w=85.5, h=74): Calibrated benchmark & failure-mode guardrails
    # Strictly proportional zero-origin horizontal bar lengths: width_mm = value * 26.0
    fd = (93.5, 82.0, 85.5, 74.0)
    cd = add_panel_backdrop(b, "d", fd, "Calibrated benchmark & safety guardrails")
    cd += [
        # Left card: Calibration curve
        b.add_shape("d_cal_card", "rect", (96.5, 92.5), 32.5, 36.0, name="Probability calibration card", radius_mm=1.8, fill=CARD_BG, stroke="slot1", stroke_pt=0.7),
        b.add_icon("d_ic_cal", "fs_ed_sta2_calib_well_calibrated_45deg", (106.25, 94.5), 13.0, name="Reliability calibration diagonal"),
        b.add_text("d_cal_t1", "Calibration", (112.75, 113.0), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text("d_cal_t2", "ECE = 0.031", (112.75, 118.8), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text("d_cal_t3", "95% conformal", (112.75, 124.4), 7.0, ink=INK_MUTED, align="center"),

        # Right card: Perturbation benchmark bars
        b.add_shape("d_bm_card", "rect", (132.0, 92.5), 44.0, 36.0, name="Perturbation benchmark card", radius_mm=1.8, fill=CARD_BG, stroke=CARD_STROKE, stroke_pt=0.65),
        b.add_text(
            "d_bm_hdr",
            "Unseen perturb. R2",
            (134.5, 97.5),
            7.0,
            bold=True,
            ink=INK_DARK,
            runs=mk_runs([("Unseen perturb. R", "normal"), ("2", "super")], bold=True, ink=INK_DARK),
        ),

        b.add_text("d_bm_l1", "VCell", (134.5, 105.0), 7.0, bold=True, ink=INK_BLUE),
        b.add_shape("d_bm_b1", "rect", (147.0, 101.4), round(0.78 * 26.0, 2), 4.4, name="Virtual Cell R2 bar", radius_mm=0.9, fill="slot1", stroke=None),
        b.add_text("d_bm_v1", "0.78", (168.8, 105.0), 7.0, bold=True, ink=INK_BLUE),

        b.add_text("d_bm_l2", "Linear", (134.5, 113.2), 7.0, ink=INK_BODY),
        b.add_shape("d_bm_b2", "rect", (147.0, 109.6), round(0.56 * 26.0, 2), 4.4, name="Linear baseline R2 bar", radius_mm=0.9, fill="slot5", stroke=None),
        b.add_text("d_bm_v2", "0.56", (163.1, 113.2), 7.0, ink=INK_BODY),

        b.add_text("d_bm_l3", "Mean", (134.5, 121.4), 7.0, ink=INK_MUTED),
        b.add_shape("d_bm_b3", "rect", (147.0, 117.8), round(0.41 * 26.0, 2), 4.4, name="Mean shift R2 bar", radius_mm=0.9, fill=BASELINE_BAR, stroke=None),
        b.add_text("d_bm_v3", "0.41", (159.2, 121.4), 7.0, ink=INK_MUTED),

        # Bottom guardrails strip
        b.add_shape("d_gr_card", "rect", (96.5, 132.5), 79.5, 20.0, name="Failure-mode guardrails", radius_mm=1.8, fill=CARD_BG, stroke="slot6", stroke_pt=0.75),
        b.add_text("d_gr_hdr", "Failure-mode guardrails (mandatory abstention)", (136.25, 138.2), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text("d_gr_1", "1. OOD donor  |  2. High σ > τ  |  3. Batch flag", (136.25, 146.2), 7.0, ink=INK_DARK, align="center"),
    ]
    b.add_panel_group("panel_d", "d", fd, cd, lyr, "Panel d: Calibration & guardrails")

    caption = (
        "AI Virtual Cell world model and closed-loop active perturbation framework. "
        "(a) Multi-scale inputs integrating molecular sequence, single-cell omics state, spatial tissue niche, and "
        "chemical or genetic perturbation actions into a unified initial state representation. "
        "(b) A latent world-model transition operator F_theta rolls out post-perturbation trajectories and causal "
        "gene regulatory graphs for unseen genetic combinations and doses. "
        "(c) Active-learning closed experimental loop coupling automated 96-head lab robotics, Perturb-seq readout, "
        "Bayesian ensemble uncertainty updates, and information-gain batch acquisition. "
        "(d) Conformal calibration (ECE = 0.031), unseen-perturbation R^2 benchmarks against linear and mean-shift "
        "baselines, and explicit failure-mode abstention guardrails."
    )
    return "v3_figures/v3_aibio_virtual_cell_perturbation.figsmith", "workflow-abstract", b.build(), caption


# ---------------------------------------------------------------------------
# Strict Geometry, Margin, Typography & Overlap Audit
# ---------------------------------------------------------------------------
def _srgb_to_lin(c: int) -> float:
    x = c / 255.0
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def _rel_luminance(hx: str) -> float:
    return (
        0.2126 * _srgb_to_lin(int(hx[1:3], 16))
        + 0.7152 * _srgb_to_lin(int(hx[3:5], 16))
        + 0.0722 * _srgb_to_lin(int(hx[5:7], 16))
    )


def _contrast_ratio(h1: str, h2: str) -> float:
    l1, l2 = sorted((_rel_luminance(h1), _rel_luminance(h2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _resolve_paint(paint: Optional[str], theme: Dict[str, Any]) -> Optional[str]:
    if paint is None:
        return None
    if paint == "stroke":
        return theme["stroke"]
    if paint.startswith("slot"):
        return theme["slots"][int(paint[4:]) - 1]
    return paint


def _estimate_text_bbox(n: Dict[str, Any]) -> Tuple[float, float, float, float]:
    txt = "".join(r["text"] for r in n["runs"])
    pt = float(n["fontPt"])
    bold = any(r["bold"] for r in n["runs"])
    h = pt * 0.3528 * 1.15
    # Conservative Arimo glyph width (0.56 em bold, 0.52 em regular)
    w = max(2.0, len(txt) * pt * 0.3528 * (0.56 if bold else 0.52))
    ox, oy = float(n["originMm"][0]), float(n["originMm"][1])
    align = n["align"]
    if align == "center":
        x0, x1 = ox - w / 2.0, ox + w / 2.0
    elif align == "right":
        x0, x1 = ox - w, ox
    else:
        x0, x1 = ox, ox + w
    y0, y1 = oy - h * 0.82, oy + h * 0.18
    return (x0, y0, x1, y1)


def _node_bbox(n: Dict[str, Any], cat: Dict[str, Dict[str, Any]]) -> Optional[Tuple[float, float, float, float]]:
    t = n["type"]
    if t == "text":
        return _estimate_text_bbox(n)
    if t == "icon":
        ic = cat[n["iconId"]]
        w = float(n["widthMm"])
        h = w * (float(ic["viewbox_height"]) / float(ic["viewbox_width"]))
        x, y = float(n["originMm"][0]), float(n["originMm"][1])
        return (x, y, x + w, y + h)
    if t == "labware":
        x, y = float(n["originMm"][0]), float(n["originMm"][1])
        return (x, y, x + float(n["widthMm"]), y + float(n["heightMm"]))
    if t == "microplate":
        x, y = float(n["originMm"][0]), float(n["originMm"][1])
        w = float(n["widthMm"])
        return (x, y, x + w, y + w * (2.0 / 3.0))
    return None


def _rects_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], tol: float = 0.25) -> bool:
    ix = min(a[2], b[2]) - max(a[0], b[0])
    iy = min(a[3], b[3]) - max(a[1], b[1])
    return ix > tol and iy > tol


def audit_geometry(doc: Dict[str, Any], cat: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    ab = doc["artboard"]
    theme = doc["theme"]
    W, H = float(ab["widthMm"]), float(ab["heightMm"])
    nodes = doc["nodes"]
    assert 40 <= len(nodes) <= 110, f"{doc['documentId']}: nodeCount {len(nodes)} outside [40, 110]"

    overlaps: List[str] = []
    min_font = 999.0
    min_margin = 999.0
    min_contrast = 999.0

    for nid, n in nodes.items():
        if n["type"] == "text":
            min_font = min(min_font, float(n["fontPt"]))
            assert float(n["fontPt"]) >= 7.0, f"{doc['documentId']}:{nid} fontPt < 7.0"
        if n["type"] == "group" and n["panel"] is not None:
            fr = n["panel"]["frame"]
            px, py, pw, ph = float(fr["x"]), float(fr["y"]), float(fr["w"]), float(fr["h"])
            min_margin = min(min_margin, px, py, W - (px + pw), H - (py + ph))
            assert min_margin >= 3.99, f"{doc['documentId']}:{nid} violates >= 4 mm outer margin (got {min_margin:.2f})"

            # Check children containment, WCAG contrast >= 4.5, & pairwise non-overlap
            fg_boxes: List[Tuple[str, str, Tuple[float, float, float, float]]] = []
            rect_fills: List[Tuple[str, float, float, float, float, str]] = []
            for ch_id in n["children"]:
                ch = nodes[ch_id]
                if ch["type"] == "shape" and ch["kind"] == "rect" and ch["fill"] is not None:
                    sx, sy = float(ch["originMm"][0]), float(ch["originMm"][1])
                    rect_fills.append((ch_id, sx, sy, sx + float(ch["widthMm"]), sy + float(ch["heightMm"]), _resolve_paint(ch["fill"], theme)))
                bb = _node_bbox(ch, cat)
                if bb is None:
                    continue
                assert bb[0] >= px - 0.5 and bb[1] >= py - 0.5 and bb[2] <= px + pw + 0.5 and bb[3] <= py + ph + 0.5, (
                    f"{doc['documentId']}:{ch_id} box {tuple(round(v,2) for v in bb)} overflows panel {nid} {(px,py,px+pw,py+ph)}"
                )
                if ch["type"] == "text":
                    ox, oy = float(ch["originMm"][0]), float(ch["originMm"][1])
                    bg_hex = "#FFFFFF"
                    for sid, sx0, sy0, sx1, sy1, sfill in rect_fills:
                        if sx0 <= ox <= sx1 and sy0 <= oy <= sy1:
                            bg_hex = sfill
                            if not sid.endswith("_frame_bg"):
                                assert bb[0] >= sx0 + 0.3 and bb[2] <= sx1 - 0.3, (
                                    f"{doc['documentId']}:{ch_id} text {bb} spills card {sid} [{sx0},{sx1}]"
                                )
                    ink_hex = _resolve_paint(ch["runs"][0]["ink"], theme)
                    cr = _contrast_ratio(ink_hex, bg_hex)
                    min_contrast = min(min_contrast, cr)
                    assert cr >= 4.5, f"{doc['documentId']}:{ch_id} low contrast {cr:.2f} ({ink_hex} on {bg_hex})"
                fg_boxes.append((ch_id, ch["type"], bb))

            for i in range(len(fg_boxes)):
                id1, t1, b1 = fg_boxes[i]
                for j in range(i + 1, len(fg_boxes)):
                    id2, t2, b2 = fg_boxes[j]
                    if t1 == "icon" and t2 == "icon" and {"d_binder", "d_receptor"} == {id1, id2}:
                        continue
                    if _rects_overlap(b1, b2, tol=0.25):
                        overlaps.append(f"{nid}: {id1}({t1}) {tuple(round(v,1) for v in b1)} vs {id2}({t2}) {tuple(round(v,1) for v in b2)}")

    assert not overlaps, f"{doc['documentId']}: detected overlaps:\n  " + "\n  ".join(overlaps)
    return {
        "nodes": len(nodes),
        "minFontPt": min_font,
        "minOuterMarginMm": round(min_margin, 2),
        "minContrast": round(min_contrast, 2),
        "overlaps": 0,
    }


def make_index_entry(
    rel_path: str,
    mode: str,
    doc: Dict[str, Any],
    canonical_bytes: bytes,
    caption: str,
) -> Dict[str, Any]:
    credits = list(doc["attribution"].values())
    zero_attr = all(c["zero_attribution_eligible"] for c in credits)
    has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
    linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})
    return {
        "bytes": len(canonical_bytes),
        "caption": caption,
        "category": "v3_figures",
        "documentId": doc["documentId"],
        "featured": True,
        "file": rel_path,
        "hasCcBy3Warning": has_cc_by_3,
        "iconCount": sum(1 for n in doc["nodes"].values() if n["type"] == "icon"),
        "id": doc["documentId"],
        "journalPreset": doc["journalPreset"],
        "linkedApps": linked_apps,
        "mode": mode,
        "nodeCount": len(doc["nodes"]),
        "path": rel_path,
        "preset": doc["journalPreset"],
        "sha256": hashlib.sha256(canonical_bytes).hexdigest(),
        "style": "editorial",
        "title": doc["title"],
        "uniqueCredits": len(credits),
        "zeroAttributionEligible": zero_attr,
    }


def main() -> int:
    catalog = bt.load_hero_catalog()
    hero_validator_catalog = vt.load_hero_manifest()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    builders = [
        build_fig1_multimodal_cell_fm,
        build_fig2_generative_protein_design,
        build_fig3_genome_lm_regulatory,
        build_fig4_virtual_cell_perturbation,
    ]

    manifest_entries: List[Dict[str, Any]] = []
    for fn in builders:
        rel_path, mode, doc, caption = fn(catalog)
        geo = audit_geometry(doc, catalog)

        out_path = bt.TEMPLATES_DIR / rel_path
        canonical_bytes = bt.to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

        # Canonical byte equality re-check from disk
        disk_bytes = out_path.read_bytes()
        reparsed = vt.parse_no_duplicate_keys(disk_bytes.decode("utf-8"))
        assert disk_bytes == bt.to_canonical_bytes(reparsed), f"{out_path.name}: canonical round-trip mismatch"

        entry = make_index_entry(rel_path, mode, doc, disk_bytes, caption)
        val_res = vt.validate_one(out_path, hero_validator_catalog, entry)
        manifest_entries.append(entry)

        print(
            f"PASS {out_path.name:44s} | preset={val_res['preset']:12s} | "
            f"WxH={doc['artboard']['widthMm']}x{doc['artboard']['heightMm']}mm | "
            f"nodes={val_res['nodes']:3d} | icons={val_res['icons']:2d} | credits={val_res['credits']:2d} | "
            f"minPt={geo['minFontPt']} | margin={geo['minOuterMarginMm']}mm | minCR={geo['minContrast']} | "
            f"zeroAttr={val_res['zeroAttr']} | bytes={entry['bytes']} | sha256={entry['sha256'][:12]}..."
        )

    MANIFEST_PATH.write_bytes(bt.to_canonical_bytes(manifest_entries))
    print(f"\nWrote manifest ({len(manifest_entries)} entries) -> {MANIFEST_PATH}")
    print("ALL 4 V3 BATCH 02 TEMPLATES PASSED validate_one + CANONICAL BYTES + GEOMETRY AUDIT (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
