#!/usr/bin/env python3
"""Generate FigSmith V3 Publication Figure Batch 03:
Genome Editing, Epigenome Editing & RNA Therapeutics (4 publication-grade `.figsmith` templates).

Outputs (exclusively):
  1. corpus/templates/v3_figures/v3_genome_prime_base_editing.figsmith     (nature-2col, 183 x 134 mm)
  2. corpus/templates/v3_figures/v3_genome_epigenome_silencing.figsmith    (cell-2col,   174 x 134 mm)
  3. corpus/templates/v3_figures/v3_rna_lnp_delivery_translation.figsmith  (science-2col, 121 x 174 mm)
  4. corpus/templates/v3_figures/v3_rna_adar_aso_splicing.figsmith         (nature-2col, 183 x 134 mm)
  5. corpus/templates/v3_figures/manifest_batch_03.json

Validates all 4 templates via `validate_templates.validate_one(...)`, canonical byte equality,
dynamic `pack-core-hero.fspack` icon resolution, node-count bounds (40-110), >= 4 mm margins,
>= 7 pt typography, and zero bounding-box overlaps before exiting.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_templates import (  # noqa: E402
    HERO_PACK,
    JOURNAL_SPECS,
    PALETTES,
    SceneBuilder,
    TEMPLATES_DIR,
    load_hero_catalog,
    to_canonical_bytes,
)
from validate_templates import validate_one  # noqa: E402

OUT_DIR = TEMPLATES_DIR / "v3_figures"
MANIFEST_PATH = OUT_DIR / "manifest_batch_03.json"
MM_PER_PT = 0.352778

# Editorial neutrals (high-contrast WCAG AA/AAA, CVD-safe)
CARD_BG = "#F8FAFC"
CARD_BORDER = "#CBD5E1"
GRID_STROKE = "#CBD5E1"
INK_DARK = "#0F172A"
INK_MUTED = "#475569"
CONN_INK = "#334155"

# Publication-grade WCAG AA+ (>= 5.5:1 on #FFFFFF and #F8FAFC) semantic text inks
INK_BLUE = "#005A8D"
INK_COBALT = "#24478F"
INK_TEAL = "#0F6B5C"
INK_VERMILION = "#A83800"
INK_PLUM = "#5B2D8B"
INK_AMBER = "#92400E"


def query_hero_icon(
    catalog: Dict[str, Dict[str, Any]],
    preferred_id: str,
    keywords: Sequence[str],
    require_membrane_mid: bool = False,
) -> str:
    """Dynamically resolve a verified, zero-attribution iconId from pack-core-hero.fspack."""
    def _ok(ic: Dict[str, Any]) -> bool:
        if not ic.get("zero_attribution_eligible"):
            return False
        if float(ic.get("silhouette_iou", 1.0)) < 0.94 and ic.get("tier") != "PreserveVerbatimSanitized":
            return False
        if require_membrane_mid:
            ports = {p["name"] for p in (ic.get("anchor_ports") or [])}
            if "membrane_mid" not in ports:
                return False
        return True

    if preferred_id in catalog and _ok(catalog[preferred_id]):
        return preferred_id

    best: Optional[Tuple[int, str]] = None
    for iid, ic in catalog.items():
        if not _ok(ic):
            continue
        hay = (iid + " " + ic.get("title", "")).lower()
        hits = sum(1 for kw in keywords if kw.lower() in hay)
        if hits > 0:
            score = hits * 100 - len(iid)
            if best is None or score > best[0]:
                best = (score, iid)
    if best is None:
        raise KeyError(f"No matching icon in {HERO_PACK} for {preferred_id} / {keywords}")
    return best[1]


class V3SceneBuilder(SceneBuilder):
    """SceneBuilder extension supporting dashed shapes, connector badges/bends, and baseline panel offsets."""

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
        stroke_pt: float = 0.65,
        opacity: float = 1,
        stroke_dash: Optional[str] = None,
    ) -> str:
        if stroke is not None:
            assert stroke_pt >= 0.5, f"{nid}: strokePt {stroke_pt} < 0.5 (hairline)"
        if kind == "rect" and radius_mm > 0:
            radius_mm = min(radius_mm, round(min(width_mm, height_mm) / 2.0, 3))
        res = super().add_shape(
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
            assert stroke_dash in ("solid", "dashed", "dotted")
            self.nodes[res]["strokeDash"] = stroke_dash
        return res

    def add_connector(
        self,
        nid: str,
        from_node: str,
        from_port: str,
        to_node: str,
        to_port: str,
        kind: str = "activation",
        route: str = "straight",
        stroke: str = CONN_INK,
        stroke_pt: float = 0.75,
        layer_id: Optional[str] = None,
        name: str = "Pathway Connector",
        bend_mm: Optional[float] = None,
        badge: Optional[str] = None,
    ) -> str:
        assert stroke_pt >= 0.5, f"{nid}: connector strokePt {stroke_pt} < 0.5"
        res = super().add_connector(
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
            self.nodes[res]["bendMm"] = bend_mm
        if badge is not None:
            assert len(badge) <= 24
            self.nodes[res]["badge"] = badge
        return res

    def add_text_strict(
        self,
        nid: str,
        text: str,
        origin_mm: Tuple[float, float],
        font_pt: float = 7.0,
        bold: bool = False,
        italic: bool = False,
        ink: str = INK_DARK,
        align: str = "left",
        runs: Optional[List[Dict[str, Any]]] = None,
        name: Optional[str] = None,
    ) -> str:
        assert font_pt >= 7.0, f"{nid}: fontPt {font_pt} < 7.0 V3 typography standard"
        res = self.add_text(
            nid=nid,
            text=text,
            origin_mm=origin_mm,
            font_pt=font_pt,
            bold=bold,
            italic=italic,
            ink=ink,
            align=align,
            runs=runs,
        )
        if name:
            self.nodes[res]["name"] = name
        return res

    def add_panel(
        self,
        gid: str,
        letter: str,
        frame: Tuple[float, float, float, float],
        children: List[str],
        layer_id: str,
        offset_mm: Tuple[float, float],
        name: Optional[str] = None,
    ) -> str:
        res = self.add_panel_group(gid, letter, frame, children, layer_id, name=name)
        self.nodes[res]["panel"]["offsetMm"] = [offset_mm[0], offset_mm[1]]
        return res


# ---------------------------------------------------------------------------
# Figure 1: Nature 2-col (183 x 134 mm) — Prime & Base Editing + Large-Cargo
# ---------------------------------------------------------------------------
def build_fig1_genome_prime_base_editing(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, Dict[str, Any], str]:
    filename = "v3_genome_prime_base_editing.figsmith"
    b = V3SceneBuilder(
        cat,
        document_id="v3_genome_prime_base_editing",
        title="Precision DNA Base Editing, Prime Editing, and Programmable Large-Cargo Integration",
        preset="nature-2col",
        height_mm=134.0,
        palette="editorial",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature Mechanism Plate")

    ic_cbe = query_hero_icon(cat, "fs_ed_epi_cytosine_base_editor_cbe", ["cytosine", "base_editor"])
    ic_abe = query_hero_icon(cat, "fs_ed_epi_adenine_base_editor_abe", ["adenine", "base_editor"])
    ic_peg = query_hero_icon(cat, "fs_ed_epi_pegrna_engineered_epegrna", ["pegrna", "engineered"])
    ic_pe = query_hero_icon(cat, "fs_ed_prime_editor", ["prime", "editor"])
    ic_paste = query_hero_icon(cat, "fs_ed_epi_paste_serine_integrase", ["paste", "integrase"])
    ic_bxb1 = query_hero_icon(cat, "fs_ed_epi_bxb1_serine_integrase", ["bxb1", "integrase"])
    ic_is110 = query_hero_icon(cat, "fs_ed_epi_bridge_rna_is110_recombinase", ["bridge_rna", "is110"])

    # ---- Panel a: CBE / ABE on Displaced R-Loop (4, 4, 85.5, 61) ----
    c_a: List[str] = [
        b.add_text_strict("a_title", "CBE & ABE deamination on R-loop", (10.0, 8.5), 7.5, bold=True),
        b.add_shape("a_card", "rect", (4.5, 11.0), 84.5, 53.0, name="Panel a compartment", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_shape("a_rloop_box", "rect", (27.0, 40.0), 39.0, 13.5, name="R-loop editing window", radius_mm=1.5, fill=None, stroke=INK_AMBER, stroke_pt=0.8, opacity=1.0, stroke_dash="dashed"),
        b.add_text_strict("a_lbl_cbe", "CBE (C·G → T·A)", (19.0, 15.5), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("a_sub_cbe", "rAPOBEC1 + UGI", (19.0, 19.3), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("a_lbl_abe", "ABE (A·T → G·C)", (74.5, 15.5), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text_strict("a_sub_abe", "TadA-8e + nCas9", (74.5, 19.3), 7.0, ink=INK_MUTED, align="center"),
        b.add_icon("a_ic_cbe", ic_cbe, (12.5, 21.5), 13.0, name="Cytosine Base Editor (CBE)"),
        b.add_icon("a_ic_abe", ic_abe, (68.0, 21.5), 13.0, name="Adenine Base Editor (ABE)"),
        b.add_text_strict("a_lbl_win", "Window nt 4–8 (ssDNA)", (46.5, 26.5), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text_strict("a_sub_win", "nCas9(D10A) nick · No DSB", (46.5, 30.8), 7.0, ink=INK_MUTED, align="center"),
        b.add_dna("a_dna", (11.0, 46.8), 71.0, name="Target genomic DNA R-loop", pitch_mm=11.0, amplitude_mm=2.2, strands=("#0072B2", "#D55E00")),
        b.add_connector("a_conn_cbe", "a_ic_cbe", "south", "a_rloop_box", "west", kind="catalysis", route="curve", stroke="#0072B2", stroke_pt=0.85, bend_mm=3.5),
        b.add_connector("a_conn_abe", "a_ic_abe", "south", "a_rloop_box", "east", kind="catalysis", route="curve", stroke="#D55E00", stroke_pt=0.85, bend_mm=-3.5),
        b.add_text_strict("a_lbl_dna", "5′-NGG PAM · Displaced non-target strand", (46.5, 59.8), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_a", "a", (4.0, 4.0, 85.5, 61.0), c_a, lyr, offset_mm=(1.5, 4.5), name="Panel a: Base Editing")

    # ---- Panel b: Prime Editing PE3 / PEmax (93.5, 4, 85.5, 61) ----
    c_b: List[str] = [
        b.add_text_strict("b_title", "Prime editing (PEmax) & 3′-flap resolution", (99.5, 8.5), 7.5, bold=True),
        b.add_shape("b_card", "rect", (94.0, 11.0), 84.5, 53.0, name="Panel b compartment", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_icon("b_ic_peg", ic_peg, (99.0, 15.0), 14.0, name="Engineered pegRNA (PBS + RTT)"),
        b.add_icon("b_ic_pe", ic_pe, (129.0, 15.0), 14.0, name="PEmax (nCas9-H840A + RT)"),
        b.add_shape("b_flap_box", "rect", (156.0, 15.0), 19.0, 14.0, name="3-flap resolution module", radius_mm=2.0, fill=None, stroke=INK_TEAL, stroke_pt=0.8),
        b.add_text_strict("b_flap_txt1", "3′/5′-Flap", (165.5, 20.8), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text_strict("b_flap_txt2", "FEN1 eq.", (165.5, 25.5), 7.0, ink=INK_DARK, align="center"),
        b.add_dna("b_dna", (101.0, 47.0), 61.0, name="Prime-edited target duplex", pitch_mm=11.0, amplitude_mm=2.2, strands=("#0072B2", "#D55E00")),
        b.add_connector("b_c1", "b_ic_peg", "east", "b_ic_pe", "west", kind="binding", route="straight", stroke=CONN_INK, stroke_pt=0.8),
        b.add_connector("b_c2", "b_ic_pe", "east", "b_flap_box", "west", kind="catalysis", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_connector("b_c3", "b_flap_box", "south", "b_dna", "east", kind="activation", route="curve", stroke=CONN_INK, stroke_pt=0.8, bend_mm=-5.0),
        b.add_text_strict("b_lbl_peg", "epegRNA", (106.0, 33.2), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text_strict("b_sub_peg", "PBS + RTT", (106.0, 37.2), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("b_lbl_pe", "PEmax RT", (136.0, 33.2), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("b_sub_pe", "cDNA copy", (136.0, 37.2), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("b_lbl_res", "PE3 nick", (156.0, 35.8), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text_strict("b_lbl_foot", "Substitutions, indels & tags via MMR evasion", (136.2, 59.5), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_b", "b", (93.5, 4.0, 85.5, 61.0), c_b, lyr, offset_mm=(1.5, 4.5), name="Panel b: Prime Editing")

    # ---- Panel c: PASTE / Bxb1 Integrase & IS110 Bridge-RNA (4, 69, 85.5, 61) ----
    c_c: List[str] = [
        b.add_text_strict("c_title", "Programmable large-cargo insertion (>10 kb)", (10.0, 73.5), 7.5, bold=True),
        b.add_shape("c_card_top", "rect", (4.5, 76.0), 84.5, 25.0, name="PASTE integrase track", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_shape("c_card_bot", "rect", (4.5, 103.5), 84.5, 25.5, name="IS110 bridge-RNA track", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        # Upper track: PASTE + Bxb1 -> DNA
        b.add_icon("c_ic_paste", ic_paste, (8.0, 79.0), 13.0, name="PASTE attB Beacon Writer"),
        b.add_icon("c_ic_bxb1", ic_bxb1, (31.0, 79.0), 13.0, name="Bxb1 Serine Integrase"),
        b.add_dna("c_dna_cargo", (54.0, 85.5), 30.0, name="Integrated >10 kb cargo DNA", pitch_mm=9.0, amplitude_mm=1.8, strands=("#0072B2", "#D55E00")),
        b.add_connector("c_ct1", "c_ic_paste", "east", "c_ic_bxb1", "west", kind="activation", route="straight", stroke=CONN_INK, stroke_pt=0.8),
        b.add_connector("c_ct2", "c_ic_bxb1", "east", "c_dna_cargo", "west", kind="catalysis", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_text_strict("c_lbl_t1", "PASTE attB", (14.5, 97.0), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("c_lbl_t2", "Bxb1 Integrase", (37.5, 97.0), 7.0, bold=True, ink=INK_PLUM, align="center"),
        b.add_text_strict("c_lbl_t3", "10–36 kb cargo", (69.0, 97.0), 7.0, ink=INK_MUTED, align="center"),
        # Lower track: IS110 Bridge-RNA Recombinase
        b.add_icon("c_ic_is110", ic_is110, (12.0, 106.5), 14.0, name="IS110 Bridge-RNA Recombinase"),
        b.add_shape("c_box_syn", "rect", (38.0, 107.0), 46.0, 14.0, name="Synaptic bridge-RNA summary", radius_mm=1.8, fill=None, stroke=INK_COBALT, stroke_pt=0.75),
        b.add_connector("c_cb1", "c_ic_is110", "east", "c_box_syn", "west", kind="catalysis", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_text_strict("c_lbl_b1", "IS110 Bridge", (19.0, 125.5), 7.0, bold=True, ink=INK_COBALT, align="center"),
        b.add_text_strict("c_lbl_b2", "Dual target + donor RNA loops", (61.0, 112.5), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text_strict("c_lbl_b3", "Insertion, excision or inversion", (61.0, 117.5), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("c_lbl_b4", "Scarless · DSB-free recombination", (61.0, 125.5), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_c", "c", (4.0, 69.0, 85.5, 61.0), c_c, lyr, offset_mm=(1.5, 4.5), name="Panel c: Large-Cargo Insertion")

    # ---- Panel d: Editing Efficiency vs Indel/Bystander Purity (93.5, 69, 85.5, 61) ----
    # Clean vector grouped bar chart: 4 modalities x 2 series (On-target % vs Indel/Bystander %)
    x0, y_base, plot_w, plot_h = 109.0, 116.0, 65.0, 31.0
    c_d: List[str] = [
        b.add_text_strict("d_title", "Editing efficiency vs. indel/bystander rate", (99.5, 73.5), 7.5, bold=True),
        b.add_shape("d_card", "rect", (94.0, 76.0), 84.5, 53.0, name="Panel d chart card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        # Legend row inside top of card
        b.add_shape("d_leg1_sw", "rect", (103.0, 78.2), 3.6, 2.6, name="Legend on-target", radius_mm=0.5, fill="slot1", stroke=None, stroke_pt=0.5),
        b.add_text_strict("d_leg1_tx", "On-target (%)", (108.0, 80.5), 7.0, bold=True, ink=INK_DARK),
        b.add_shape("d_leg2_sw", "rect", (137.0, 78.2), 3.6, 2.6, name="Legend unwanted", radius_mm=0.5, fill="slot4", stroke=None, stroke_pt=0.5),
        b.add_text_strict("d_leg2_tx", "Indel / bystander (%)", (142.0, 80.5), 7.0, bold=True, ink=INK_DARK),
        # Gridlines (50% and 100%)
        b.add_shape("d_grid_100", "line", (x0, y_base - plot_h), plot_w, 0.0, name="Grid 100%", stroke=GRID_STROKE, stroke_pt=0.5, stroke_dash="dashed"),
        b.add_shape("d_grid_50", "line", (x0, y_base - plot_h * 0.5), plot_w, 0.0, name="Grid 50%", stroke=GRID_STROKE, stroke_pt=0.5, stroke_dash="dashed"),
        # Axes
        b.add_shape("d_yaxis", "line", (x0, y_base - plot_h), 0.0, plot_h, name="Y axis", stroke=INK_DARK, stroke_pt=0.75),
        b.add_shape("d_xaxis", "line", (x0, y_base), plot_w, 0.0, name="X axis", stroke=INK_DARK, stroke_pt=0.75),
        b.add_text_strict("d_y100", "100", (x0 - 2.0, y_base - plot_h + 1.2), 7.0, ink=INK_MUTED, align="right"),
        b.add_text_strict("d_y50", "50", (x0 - 2.0, y_base - plot_h * 0.5 + 1.2), 7.0, ink=INK_MUTED, align="right"),
        b.add_text_strict("d_y0", "0", (x0 - 2.0, y_base + 1.0), 7.0, ink=INK_MUTED, align="right"),
    ]
    bars = [
        ("cbe", "CBE", 72, 6),
        ("abe", "ABE", 81, 3),
        ("pe", "PEmax", 58, 3),
        ("paste", "PASTE", 46, 2),
    ]
    for i, (slug, lbl, eff, err) in enumerate(bars):
        cx = x0 + 8.5 + i * 16.0
        h_eff = round(plot_h * (eff / 100.0), 3)
        h_err = max(1.2, round(plot_h * (err / 100.0), 3))
        c_d.extend([
            b.add_shape(f"d_bar_e_{slug}", "rect", (cx - 5.2, y_base - h_eff), 4.8, h_eff, name=f"{lbl} efficiency", radius_mm=0.6, fill="slot1", stroke=INK_DARK, stroke_pt=0.5),
            b.add_shape(f"d_bar_u_{slug}", "rect", (cx + 0.4, y_base - h_err), 4.8, h_err, name=f"{lbl} indel/bystander", radius_mm=0.6, fill="slot4", stroke=INK_DARK, stroke_pt=0.5),
            b.add_text_strict(f"d_val_{slug}", f"{eff}%", (cx - 2.8, y_base - h_eff - 1.2), 7.0, bold=True, ink=INK_BLUE, align="center"),
            b.add_text_strict(f"d_xlbl_{slug}", lbl, (cx, y_base + 4.4), 7.0, bold=True, ink=INK_DARK, align="center"),
        ])
    c_d.append(
        b.add_text_strict("d_foot", "Representative human-cell ranges (low bystander/indel)", (136.2, 126.2), 7.0, ink=INK_MUTED, align="center")
    )
    b.add_panel("panel_d", "d", (93.5, 69.0, 85.5, 61.0), c_d, lyr, offset_mm=(1.5, 4.5), name="Panel d: Efficiency & Purity")

    caption = (
        "Precision genome-editing mechanisms and performance profiles. "
        "(a) Cytosine (CBE) and adenine (ABE) base editors catalyze single-strand C·G-to-T·A or A·T-to-G·C "
        "deamination within a 4–8 nt displaced R-loop window via nCas9(D10A) without double-strand breaks. "
        "(b) Prime editing (PE3/PEmax) couples an engineered pegRNA (PBS + RTT) to nCas9(H840A)–reverse transcriptase, "
        "followed by 3′-flap equilibration, FEN1 5′-flap excision, and MMR evasion. "
        "(c) Programmable large-cargo insertion (>10 kb) via PASTE attB beacon writing with Bxb1 serine integrase "
        "or scarless IS110 bridge-RNA recombinase synapsis. "
        "(d) Comparative editing efficiency versus indel/bystander rates across the four precision editing modalities."
    )
    return filename, b.build(), caption


# ---------------------------------------------------------------------------
# Figure 2: Cell 2-col (174 x 134 mm) — Heritable Epigenome Silencing
# ---------------------------------------------------------------------------
def build_fig2_epigenome_silencing(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, Dict[str, Any], str]:
    filename = "v3_genome_epigenome_silencing.figsmith"
    b = V3SceneBuilder(
        cat,
        document_id="v3_genome_epigenome_silencing",
        title="Heritable Epigenome Editing: CRISPRoff Silencing and Reversible CRISPRon Reactivation",
        preset="cell-2col",
        height_mm=134.0,
        palette="cell-vibrant",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Cell Chromatin Plate")

    ic_off = query_hero_icon(cat, "fs_ed_epi_crisproff_epigenetic_silencer", ["crisproff", "silencer"])
    ic_cpg_u = query_hero_icon(cat, "fs_ed_epi_cpg_island_unmethylated", ["cpg_island", "unmethylated"])
    ic_cpg_m = query_hero_icon(cat, "fs_ed_epi_cpg_island_hypermethylated", ["cpg_island", "hypermethylated"])
    ic_h3k9 = query_hero_icon(cat, "fs_ed_epi_histone_h3k9me3_silencing", ["h3k9me3", "silencing"])
    ic_het = query_hero_icon(cat, "fs_ed_epi_heterochromatin_compact", ["heterochromatin", "compact"])
    ic_dnmt1 = query_hero_icon(cat, "fs_ed_epi_dnmt1_maintenance_clamp", ["dnmt1", "maintenance"])
    ic_on = query_hero_icon(cat, "fs_ed_epi_crispron_epigenetic_reactivate", ["crispron", "reactivate"])
    ic_tet1 = query_hero_icon(cat, "fs_ed_epi_tet1_dioxygenase_demethyl", ["tet1", "demethyl"])
    ic_euch = query_hero_icon(cat, "fs_ed_epi_euchromatin_open_fiber", ["euchromatin", "open"])

    # ---- Panel A: CRISPRoff Recruitment to CpG Island Promoter (4, 4, 81, 61) ----
    c_a: List[str] = [
        b.add_text_strict("a_title", "CRISPRoff transient CpG recruitment", (12.0, 9.5), 7.5, bold=True),
        b.add_shape("a_card", "rect", (4.5, 12.0), 80.0, 52.0, name="Panel A compartment", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_text_strict("a_lbl1", "dCas9–DNMT3A/3L", (20.0, 16.5), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("a_sub1", "+ KRAB (72 h pulse)", (20.0, 20.3), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("a_lbl2", "CpG Island", (67.0, 16.5), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text_strict("a_sub2", "De novo 5mC", (67.0, 20.3), 7.0, ink=INK_MUTED, align="center"),
        b.add_icon("a_ic_off", ic_off, (13.0, 22.8), 14.0, name="CRISPRoff (DNMT3A/3L-dCas9-KRAB)"),
        b.add_icon("a_ic_cpg", ic_cpg_u, (60.0, 22.8), 14.0, name="Unmethylated CpG Island Promoter"),
        b.add_dna("a_dna", (11.0, 49.0), 61.0, name="Promoter CpG DNA duplex", pitch_mm=10.5, amplitude_mm=2.2, strands=("#0077BB", "#EE7733")),
        b.add_connector("a_c1", "a_ic_off", "east", "a_ic_cpg", "west", kind="catalysis", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_text_strict("a_c1_lbl", "5mC + KRAB", (43.5, 27.6), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_connector("a_c2", "a_ic_cpg", "south", "a_dna", "east", kind="activation", route="curve", stroke=CONN_INK, stroke_pt=0.8, bend_mm=-3.5),
        b.add_text_strict("a_foot", "Zero DNA sequence cut · Transient mRNA delivery", (44.5, 60.0), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_a", "A", (4.0, 4.0, 81.0, 61.0), c_a, lyr, offset_mm=(1.5, 5.5), name="Panel A: CRISPRoff Recruitment")

    # ---- Panel B: 5mC + H3K9me3 Spreading & Mitotic Inheritance (89, 4, 81, 61) ----
    c_b: List[str] = [
        b.add_text_strict("b_title", "Heterochromatin spread & inheritance", (97.0, 9.5), 7.5, bold=True),
        b.add_shape("b_card", "rect", (89.5, 12.0), 80.0, 52.0, name="Panel B compartment", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_icon("b_ic_m", ic_cpg_m, (93.0, 16.0), 13.0, name="Hypermethylated CpG"),
        b.add_icon("b_ic_h3", ic_h3k9, (113.5, 16.0), 13.0, name="H3K9me3 Nucleosome Array"),
        b.add_icon("b_ic_het", ic_het, (134.0, 16.0), 13.0, name="Compact Heterochromatin"),
        b.add_icon("b_ic_dnmt1", ic_dnmt1, (154.0, 16.0), 13.0, name="DNMT1 Mitotic Maintenance"),
        b.add_connector("b_c1", "b_ic_m", "east", "b_ic_h3", "west", kind="activation", route="straight", stroke=CONN_INK, stroke_pt=0.8),
        b.add_connector("b_c2", "b_ic_h3", "east", "b_ic_het", "west", kind="activation", route="straight", stroke=CONN_INK, stroke_pt=0.8),
        b.add_connector("b_c3", "b_ic_het", "east", "b_ic_dnmt1", "west", kind="catalysis", route="straight", stroke=CONN_INK, stroke_pt=0.8),
        b.add_text_strict("b_l1", "5mC CpG", (99.5, 33.8), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text_strict("b_l2", "H3K9me3", (120.0, 33.8), 7.0, bold=True, ink=INK_PLUM, align="center"),
        b.add_text_strict("b_l3", "HP1α", (140.5, 33.8), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text_strict("b_l4", "DNMT1", (160.5, 33.8), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_shape("b_pill", "rect", (95.5, 41.5), 68.0, 15.0, name="Mitotic inheritance summary", radius_mm=2.0, fill=None, stroke=INK_PLUM, stroke_pt=0.75),
        b.add_text_strict("b_p1", "Self-reinforcing 5mC ↔ H3K9me3 loop", (129.5, 47.4), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text_strict("b_p2", "Maintained >450 mitoses after pulse loss", (129.5, 53.0), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_b", "B", (89.0, 4.0, 81.0, 61.0), c_b, lyr, offset_mm=(1.5, 5.5), name="Panel B: Heterochromatin Spreading")

    # ---- Panel C: Reversible CRISPRon (TET1 + VP64) Reactivation (4, 69, 81, 61) ----
    c_c: List[str] = [
        b.add_text_strict("c_title", "CRISPRon demethylation & reactivation", (12.0, 74.5), 7.5, bold=True),
        b.add_shape("c_card", "rect", (4.5, 77.0), 80.0, 52.0, name="Panel C compartment", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_text_strict("c_l1", "TET1 + VP64", (16.0, 82.8), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text_strict("c_l2", "5mC → 5hmC", (44.5, 82.8), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("c_l3", "Pol II ON", (73.0, 82.8), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_icon("c_ic_on", ic_on, (9.2, 85.2), 13.5, name="CRISPRon (TET1-dCas9 + VP64)"),
        b.add_icon("c_ic_tet", ic_tet1, (37.8, 85.2), 13.5, name="TET1 5mC-to-5hmC Erasure"),
        b.add_icon("c_ic_eu", ic_euch, (66.2, 85.2), 13.5, name="Open Euchromatin Fiber"),
        b.add_dna("c_dna", (11.0, 113.5), 61.0, name="Reactivated promoter DNA", pitch_mm=10.5, amplitude_mm=2.0, strands=("#0077BB", "#EE7733")),
        b.add_connector("c_c1", "c_ic_on", "east", "c_ic_tet", "west", kind="catalysis", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_connector("c_c2", "c_ic_tet", "east", "c_ic_eu", "west", kind="activation", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_connector("c_c3", "c_ic_eu", "south", "c_dna", "east", kind="activation", route="curve", stroke=CONN_INK, stroke_pt=0.8, bend_mm=-3.5),
        b.add_text_strict("c_foot", "Full reversible transcriptional restoration", (44.5, 125.0), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_c", "C", (4.0, 69.0, 81.0, 61.0), c_c, lyr, offset_mm=(1.5, 5.5), name="Panel C: Reversible CRISPRon")

    # ---- Panel D: Longitudinal Durability & Off-Target Specificity (89, 69, 81, 61) ----
    x0, y_base, plot_w, plot_h = 104.0, 116.5, 62.0, 30.0
    c_d: List[str] = [
        b.add_text_strict("d_title", "Silencing durability & specificity", (97.0, 74.5), 7.5, bold=True),
        b.add_shape("d_card", "rect", (89.5, 77.0), 80.0, 52.0, name="Panel D plot card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_shape("d_leg1_sw", "rect", (96.0, 79.2), 3.4, 2.5, name="Legend target expr", radius_mm=0.5, fill="slot1", stroke=None, stroke_pt=0.5),
        b.add_text_strict("d_leg1_tx", "Target mRNA (%)", (100.8, 81.4), 7.0, bold=True, ink=INK_DARK),
        b.add_shape("d_leg2_sw", "rect", (134.5, 79.2), 3.4, 2.5, name="Legend off-target", radius_mm=0.5, fill="slot2", stroke=None, stroke_pt=0.5),
        b.add_text_strict("d_leg2_tx", "Off-target Δ (%)", (139.3, 81.4), 7.0, bold=True, ink=INK_DARK),
        b.add_shape("d_g100", "line", (x0, y_base - plot_h), plot_w, 0.0, name="Grid 100%", stroke=GRID_STROKE, stroke_pt=0.5, stroke_dash="dashed"),
        b.add_shape("d_g50", "line", (x0, y_base - plot_h * 0.5), plot_w, 0.0, name="Grid 50%", stroke=GRID_STROKE, stroke_pt=0.5, stroke_dash="dashed"),
        b.add_shape("d_yaxis", "line", (x0, y_base - plot_h), 0.0, plot_h, name="Y axis", stroke=INK_DARK, stroke_pt=0.75),
        b.add_shape("d_xaxis", "line", (x0, y_base), plot_w, 0.0, name="X axis", stroke=INK_DARK, stroke_pt=0.75),
        b.add_text_strict("d_y100", "100", (x0 - 2.0, y_base - plot_h + 1.2), 7.0, ink=INK_MUTED, align="right"),
        b.add_text_strict("d_y50", "50", (x0 - 2.0, y_base - plot_h * 0.5 + 1.2), 7.0, ink=INK_MUTED, align="right"),
        b.add_text_strict("d_y0", "0", (x0 - 2.0, y_base + 1.0), 7.0, ink=INK_MUTED, align="right"),
    ]
    timepoints = [
        ("d0", "D0", 100, 0),
        ("d14", "D14", 4, 1),
        ("d60", "D60", 3, 1),
        ("d180", "D180", 5, 1),
        ("on", "+ON", 92, 1),
    ]
    for i, (slug, lbl, expr, offt) in enumerate(timepoints):
        cx = x0 + 7.0 + i * 12.2
        he = max(1.0, round(plot_h * (expr / 100.0), 3))
        c_d.append(
            b.add_shape(f"d_be_{slug}", "rect", (cx - 4.2, y_base - he), 3.8, he, name=f"{lbl} expression", radius_mm=0.5, fill="slot1", stroke=INK_DARK, stroke_pt=0.5)
        )
        if offt > 0:
            ho = max(0.8, round(plot_h * (offt / 100.0), 3))
            c_d.append(
                b.add_shape(f"d_bo_{slug}", "rect", (cx + 0.4, y_base - ho), 3.8, ho, name=f"{lbl} off-target", radius_mm=0.5, fill="slot2", stroke=INK_DARK, stroke_pt=0.5)
            )
        c_d.append(
            b.add_text_strict(f"d_x_{slug}", lbl, (cx, y_base + 4.3), 7.0, bold=True, ink=INK_DARK, align="center")
        )
    c_d.append(
        b.add_text_strict("d_foot", "Durable >95% silencing (D180); <1.5% off-target", (129.5, 126.2), 7.0, ink=INK_MUTED, align="center")
    )
    b.add_panel("panel_d", "D", (89.0, 69.0, 81.0, 61.0), c_d, lyr, offset_mm=(1.5, 5.5), name="Panel D: Durability & Specificity")

    caption = (
        "Heritable epigenome silencing and reversible reactivation by CRISPRoff and CRISPRon. "
        "(A) Transient mRNA expression of dCas9–DNMT3A/3L–KRAB (CRISPRoff) recruits de novo CpG DNA methylation "
        "and repressive cofactors to an unmethylated promoter CpG island without DNA cleavage. "
        "(B) Coupled 5mC and H3K9me3–HP1α spreading compacts flanking nucleosome arrays into heterochromatin "
        "that is stably propagated across >450 cell divisions by DNMT1 maintenance methylation. "
        "(C) Subsequent delivery of CRISPRon (TET1–dCas9 plus VP64) oxidizes 5mC to 5hmC, restores open "
        "euchromatin, and reinitiates RNA Pol II transcription. "
        "(D) Longitudinal readout demonstrating >95% target knockdown through day 180, minimal (<1.5%) "
        "off-target methylation change, and near-complete transcriptional recovery upon CRISPRon (+ON) treatment."
    )
    return filename, b.build(), caption


# ---------------------------------------------------------------------------
# Figure 3: Science 2-col (121 x 174 mm) — LNP Delivery, Escape & SORT Tropism
# Note: JOURNAL_SPECS["science-2col"]["widthMm"] == 121 (validated strictly by validate_one).
# ---------------------------------------------------------------------------
def build_fig3_rna_lnp_delivery(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, Dict[str, Any], str]:
    filename = "v3_rna_lnp_delivery_translation.figsmith"
    b = V3SceneBuilder(
        cat,
        document_id="v3_rna_lnp_delivery_translation",
        title="Ionizable LNP Formulation, Endosomal Escape, Translation, and Extrahepatic SORT Tropism",
        preset="science-2col",
        height_mm=174.0,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Science LNP Delivery Plate")

    ic_lnp = query_hero_icon(cat, "fs_ed_str_ionizable_mrna_lnp", ["ionizable", "lnp"])
    ic_mrna = query_hero_icon(cat, "fs_ed_epi_mrna_5prime_m7g_cap", ["mrna", "cap"])
    ic_circ = query_hero_icon(cat, "fs_ed_epi_circrna_backsplice_circle", ["circrna", "circle"])
    ic_ldlr = query_hero_icon(cat, "niaid_651", ["receptor"], require_membrane_mid=True)
    ic_endo = query_hero_icon(cat, "fs_ed_early_endosome", ["early_endosome"])
    ic_esc = query_hero_icon(cat, "fs_ed_mat2_ionizable_lnp_fusion_escape", ["fusion_escape", "lnp"])
    ic_ribo = query_hero_icon(cat, "fs_ed_epi_ribosome_80s_elongating", ["ribosome", "80s"])
    ic_golgi = query_hero_icon(cat, "fs_ed_golgi_apparatus", ["golgi"])
    ic_tlr_s = query_hero_icon(cat, "fs_ed_sig_tlr7_tlr8_ssrna", ["tlr7", "ssrna"])
    ic_liver = query_hero_icon(cat, "fs_ed_liver_organ", ["liver", "organ"])
    ic_spleen = query_hero_icon(cat, "niaid_243", ["spleen"])
    ic_lung = query_hero_icon(cat, "fs_ed_lungs_airways", ["lungs", "airways"])

    # ---- Panel A: Ionizable LNP Formulation & RNA Cargo (4, 4, 113, 35) ----
    c_a: List[str] = [
        b.add_text_strict("a_title", "Ionizable LNP formulation & modified RNA", (11.0, 8.8), 7.5, bold=True),
        b.add_shape("a_card", "rect", (4.5, 11.2), 112.0, 27.0, name="Panel A card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_icon("a_ic_lnp", ic_lnp, (8.0, 13.5), 14.0, name="4-Component Ionizable LNP"),
        b.add_icon("a_ic_mrna", ic_mrna, (42.0, 13.5), 14.0, name="m1Psi-Modified mRNA"),
        b.add_icon("a_ic_circ", ic_circ, (72.0, 13.5), 14.0, name="Circular RNA (circRNA)"),
        b.add_shape("a_comp_box", "rect", (91.5, 13.5), 23.0, 22.0, name="Lipid molar ratio box", radius_mm=1.6, fill=None, stroke=INK_BLUE, stroke_pt=0.7),
        b.add_connector("a_c1", "a_ic_lnp", "east", "a_ic_mrna", "west", kind="binding", route="straight", stroke=CONN_INK, stroke_pt=0.8),
        b.add_connector("a_c2", "a_ic_mrna", "east", "a_ic_circ", "west", kind="modulation", route="straight", stroke=CONN_INK, stroke_pt=0.8),
        b.add_text_strict("a_l1", "Ionizable LNP", (15.0, 31.8), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("a_l2", "m1Ψ mRNA", (49.0, 31.8), 7.0, bold=True, ink=INK_AMBER, align="center"),
        b.add_text_strict("a_l3", "circRNA", (79.0, 31.8), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text_strict("a_r1", "50% Ionizable", (103.0, 18.2), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("a_r2", "10% DSPC", (103.0, 23.2), 7.0, ink=INK_DARK, align="center"),
        b.add_text_strict("a_r3", "38.5% Chol", (103.0, 28.2), 7.0, ink=INK_DARK, align="center"),
        b.add_text_strict("a_r4", "1.5% PEG", (103.0, 33.2), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_a", "A", (4.0, 4.0, 113.0, 35.0), c_a, lyr, offset_mm=(1.5, 4.8), name="Panel A: LNP Formulation")

    # ---- Panel B: Endocytic Uptake & pH-Triggered Endosomal Escape (4, 43, 113, 45) ----
    # Parametric plasma membrane with docked ApoE/LDLR (niaid_651)
    c_b: List[str] = [
        b.add_text_strict("b_title", "Endocytic uptake & pH-triggered escape", (11.0, 47.8), 7.5, bold=True),
        b.add_shape("b_card", "rect", (4.5, 50.2), 112.0, 37.2, name="Panel B card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_text_strict("b_l_ldlr", "ApoE / LDLR", (10.0, 54.4), 7.0, bold=True, ink=INK_BLUE),
        b.add_text_strict("b_l_tlr", "Plasma membrane (pH 7.4)", (110.0, 54.4), 7.0, ink=INK_MUTED, align="right"),
        b.add_icon("b_ic_ldlr", ic_ldlr, (26.5, 55.2), 10.5, name="Docked ApoE/LDLR Receptor"),
        b.add_membrane(
            "b_mem",
            (10.0, 60.6),
            span_x=100.0,
            curve_y=-0.8,
            name="Cell Plasma Membrane",
            docks=[
                {"gapMm": 9.5, "iconId": "b_ic_ldlr", "side": "left", "t": 0.22},
            ],
            head="slot1",
            tail="slot2",
            thickness_mm=3.0,
            head_radius_mm=0.48,
            spacing_mm=1.35,
        ),
        b.add_icon("b_ic_endo", ic_endo, (28.5, 68.2), 12.5, name="Acidifying Endosome (pH 5.5)"),
        b.add_icon("b_ic_esc", ic_esc, (75.5, 68.2), 12.5, name="HII-Phase Endosomal Escape"),
        b.add_connector("b_c1", "b_ic_ldlr", "intracellular", "b_ic_endo", "north", kind="transport", route="straight", stroke=CONN_INK, stroke_pt=0.8),
        b.add_connector("b_c2", "b_ic_endo", "east", "b_ic_esc", "west", kind="activation", route="straight", stroke="#D55E00", stroke_pt=0.85),
        b.add_text_strict("b_c2_lbl", "pH 5.5 < pKa 6.4", (58.2, 72.5), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text_strict("b_l_endo", "Early → Late endosome", (34.8, 84.6), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text_strict("b_l_esc", "Protonated +H⁺ → HII escape", (81.8, 84.6), 7.0, bold=True, ink=INK_VERMILION, align="center"),
    ]
    b.add_panel("panel_b", "B", (4.0, 43.0, 113.0, 45.0), c_b, lyr, offset_mm=(1.5, 4.8), name="Panel B: Endosomal Escape")

    # ---- Panel C: Ribosomal Translation, Secretion & Innate Evasion (4, 91, 113, 38) ----
    # Cytosolic m1Psi-mRNA branches left (evading TLR7/8 & RIG-I) and right (80S translation -> ER-Golgi secretion)
    c_c: List[str] = [
        b.add_text_strict("c_title", "Translation, secretion & TLR/RIG-I evasion", (11.0, 95.8), 7.5, bold=True),
        b.add_shape("c_card", "rect", (4.5, 98.2), 112.0, 30.0, name="Panel C card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_icon("c_ic_tlr", ic_tlr_s, (9.0, 101.8), 12.0, name="TLR7/8 & RIG-I Innate Sensors"),
        b.add_icon("c_ic_mrna", ic_mrna, (39.5, 101.8), 12.0, name="Cytosolic m1Psi-mRNA"),
        b.add_icon("c_ic_ribo", ic_ribo, (67.5, 101.8), 12.0, name="80S Translating Ribosome"),
        b.add_icon("c_ic_golgi", ic_golgi, (96.0, 101.8), 12.0, name="ER-Golgi Secretory Pathway"),
        b.add_connector("c_c0", "c_ic_mrna", "west", "c_ic_tlr", "east", kind="inhibition", route="straight", stroke="#D55E00", stroke_pt=0.85),
        b.add_text_strict("c_c0_lbl", "evades", (30.2, 105.5), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_connector("c_c1", "c_ic_mrna", "east", "c_ic_ribo", "west", kind="activation", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_connector("c_c2", "c_ic_ribo", "east", "c_ic_golgi", "west", kind="catalysis", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_text_strict("c_l0", "TLR7/8 · RIG-I", (15.5, 118.8), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text_strict("c_s0", "Low IFN-I", (15.5, 123.8), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("c_l1", "m1Ψ-mRNA", (45.5, 118.8), 7.0, bold=True, ink=INK_AMBER, align="center"),
        b.add_text_strict("c_s1", "Cytosol", (45.5, 123.8), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("c_l2", "80S Ribosome", (73.5, 118.8), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text_strict("c_s2", "High yield", (73.5, 123.8), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("c_l3", "ER–Golgi", (102.0, 118.8), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("c_s3", "MHC / secret.", (102.0, 123.8), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_c", "C", (4.0, 91.0, 113.0, 38.0), c_c, lyr, offset_mm=(1.5, 4.8), name="Panel C: Translation & Immune Evasion")

    # ---- Panel D: Extrahepatic Organ Tropism via SORT Lipids (4, 133, 113, 37) ----
    c_d: List[str] = [
        b.add_text_strict("d_title", "Extrahepatic organ tropism (SORT lipids)", (11.0, 137.8), 7.5, bold=True),
        b.add_shape("d_card", "rect", (4.5, 140.2), 112.0, 29.0, name="Panel D SORT card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
    ]
    organs = [
        ("liver", ic_liver, "Liver", "ApoE / 0% SORT", 86, "slot1", INK_BLUE, 8.0),
        ("spleen", ic_spleen, "Spleen", "Anionic 18PA", 74, "slot2", INK_AMBER, 44.5),
        ("lung", ic_lung, "Lung", "Cationic DOTAP", 82, "slot3", INK_TEAL, 81.0),
    ]
    for slug, ic_id, org_name, lipid_tag, pct, slot, ink_col, ox in organs:
        bar_max = 26.0
        bar_w = round(bar_max * (pct / 100.0), 3)
        c_d.extend([
            b.add_icon(f"d_ic_{slug}", ic_id, (ox, 142.5), 11.0, name=f"{org_name} tropism target"),
            b.add_text_strict(f"d_nm_{slug}", org_name, (ox + 13.0, 147.0), 7.0, bold=True, ink=INK_DARK),
            b.add_text_strict(f"d_pct_{slug}", f"{pct}%", (ox + 13.0, 152.0), 7.0, bold=True, ink=ink_col),
            b.add_shape(f"d_bg_{slug}", "rect", (ox, 156.0), bar_max, 3.2, name=f"{org_name} bar track", radius_mm=0.8, fill=None, stroke="#94A3B8", stroke_pt=0.55),
            b.add_shape(f"d_fg_{slug}", "rect", (ox, 156.0), bar_w, 3.2, name=f"{org_name} tropism bar", radius_mm=0.8, fill=slot, stroke=INK_DARK, stroke_pt=0.5),
            b.add_text_strict(f"d_tag_{slug}", lipid_tag, (ox + 13.0, 165.0), 7.0, ink=INK_MUTED, align="center"),
        ])
    b.add_panel("panel_d", "D", (4.0, 133.0, 113.0, 37.0), c_d, lyr, offset_mm=(1.5, 4.8), name="Panel D: SORT Organ Tropism")

    caption = (
        "Ionizable lipid nanoparticle (LNP) mRNA and circRNA delivery, endosomal escape, and organ tropism. "
        "(A) Four-component LNP formulation (50% ionizable lipid, 10% DSPC, 38.5% cholesterol, 1.5% PEG-lipid) "
        "encapsulating N1-methylpseudouridine (m1Ψ)-modified mRNA or exonuclease-resistant circular RNA (circRNA). "
        "(B) ApoE-mediated LDLR endocytosis followed by endosomal acidification (pH 7.4 to 5.5), protonation of "
        "ionizable lipids (pKa ~6.4), and inverted hexagonal (HII) phase disruption driving cytosolic escape. "
        "(C) Cytosolic 80S ribosomal translation and ER–Golgi secretion of antigen or therapeutic protein while "
        "evading innate TLR7/8 and RIG-I type-I interferon activation. "
        "(D) Selective organ targeting (SORT) fifth-lipid compositions redirecting tissue expression across "
        "liver (baseline ApoE), spleen (anionic 18PA), and lung (cationic DOTAP)."
    )
    return filename, b.build(), caption


# ---------------------------------------------------------------------------
# Figure 4: Nature Biotechnology (nature-2col, 183 x 134 mm) — siRNA, ASO & ADAR
# ---------------------------------------------------------------------------
def build_fig4_rna_adar_aso_splicing(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, Dict[str, Any], str]:
    filename = "v3_rna_adar_aso_splicing.figsmith"
    b = V3SceneBuilder(
        cat,
        document_id="v3_rna_adar_aso_splicing",
        title="RNA Therapeutics: GalNAc-siRNA, Splice-Switching & Gapmer ASOs, and Programmable ADAR Editing",
        preset="nature-2col",
        height_mm=134.0,
        palette="nature-pastel",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature Biotechnology RNA Plate")

    ic_asgpr = query_hero_icon(cat, "niaid_945", ["surface", "receptor"], require_membrane_mid=True)
    ic_galnac = query_hero_icon(cat, "fs_ed_met_pcsk9_galnac_sirna", ["galnac", "sirna"])
    ic_ago2 = query_hero_icon(cat, "fs_ed_epi_sirna_ago2_slicing", ["sirna", "ago2"])
    ic_skip = query_hero_icon(cat, "fs_ed_epi_exon_skipping_alt_splicing", ["exon_skipping", "splicing"])
    ic_splice = query_hero_icon(cat, "fs_ed_str_spliceosome_snrnp_core", ["spliceosome", "snrnp"])
    ic_gapmer = query_hero_icon(cat, "fs_ed_epi_aso_gapmer_rnaseh_cleave", ["aso", "gapmer"])
    ic_rnaseh = query_hero_icon(cat, "fs_ed_epi_rnase_h1_rloop_resolution", ["rnase_h1"])
    ic_circ = query_hero_icon(cat, "fs_ed_epi_circrna_backsplice_circle", ["circrna", "circle"])
    ic_adar = query_hero_icon(cat, "fs_ed_epi_adar_a_to_i_editing", ["adar", "editing"])
    ic_mrna = query_hero_icon(cat, "fs_ed_epi_mrna_5prime_m7g_cap", ["mrna", "cap"])

    # ---- Panel a: GalNAc-siRNA ASGPR Uptake & AGO2/RISC Cleavage (4, 4, 85.5, 61) ----
    c_a: List[str] = [
        b.add_text_strict("a_title", "GalNAc–siRNA uptake & AGO2/RISC slicing", (10.0, 8.5), 7.5, bold=True),
        b.add_shape("a_card", "rect", (4.5, 11.0), 84.5, 53.0, name="Panel a card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_icon("a_ic_galnac", ic_galnac, (10.0, 14.0), 13.0, name="Triantennary GalNAc-siRNA"),
        b.add_icon("a_ic_asgpr", ic_asgpr, (31.5, 25.0), 11.0, name="Hepatocyte ASGPR Receptor"),
        b.add_membrane(
            "a_mem",
            (8.0, 30.5),
            span_x=76.0,
            curve_y=-1.0,
            name="Hepatocyte Plasma Membrane",
            docks=[{"gapMm": 9.5, "iconId": "a_ic_asgpr", "side": "left", "t": 0.38}],
            head="slot1",
            tail="slot5",
            thickness_mm=3.2,
            head_radius_mm=0.5,
            spacing_mm=1.35,
        ),
        b.add_icon("a_ic_ago2", ic_ago2, (58.0, 39.5), 14.0, name="AGO2/RISC Catalytic Slicing"),
        b.add_connector("a_c1", "a_ic_galnac", "east", "a_ic_asgpr", "extracellular", kind="binding", route="curve", stroke=CONN_INK, stroke_pt=0.85, bend_mm=-3.0),
        b.add_connector("a_c2", "a_ic_asgpr", "intracellular", "a_ic_ago2", "west", kind="transport", route="curve", stroke=CONN_INK, stroke_pt=0.85, bend_mm=4.0),
        b.add_text_strict("a_l1", "GalNAc₃–siRNA", (56.0, 18.5), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("a_s1", "2′-F / 2′-OMe stabilized", (56.0, 23.0), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("a_l2", "ASGPR", (23.0, 41.5), 7.0, bold=True, ink=INK_PLUM, align="center"),
        b.add_text_strict("a_s2", "Endosomal depot", (23.0, 46.2), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("a_l3", "AGO2 / RISC", (65.0, 57.6), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text_strict("a_foot", "Multi-turnover mRNA cleavage", (27.0, 59.5), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_a", "a", (4.0, 4.0, 85.5, 61.0), c_a, lyr, offset_mm=(1.5, 4.5), name="Panel a: GalNAc-siRNA & RISC")

    # ---- Panel b: Splice-Switching ASO vs RNase H1 Gapmer (93.5, 4, 85.5, 61) ----
    c_b: List[str] = [
        b.add_text_strict("b_title", "Splice-switching ASO vs. RNase H1 gapmer", (99.5, 8.5), 7.5, bold=True),
        b.add_shape("b_card_top", "rect", (94.0, 11.0), 84.5, 25.0, name="Steric splice-switching track", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_shape("b_card_bot", "rect", (94.0, 38.5), 84.5, 25.5, name="RNase H1 gapmer track", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        # Upper track: Steric-blocking splice-switching ASO
        b.add_icon("b_ic_spl", ic_splice, (98.0, 14.0), 13.0, name="Spliceosome snRNP"),
        b.add_icon("b_ic_skip", ic_skip, (124.0, 14.0), 13.0, name="Exon Inclusion or Skipping"),
        b.add_connector("b_ct", "b_ic_spl", "east", "b_ic_skip", "west", kind="modulation", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_text_strict("b_ct_lbl", "Steric", (117.5, 18.2), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text_strict("b_lt1", "2′-MOE / PMO ASO", (158.0, 18.0), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text_strict("b_lt2", "Steric ISS/ESE block", (158.0, 22.8), 7.0, ink=INK_DARK, align="center"),
        b.add_text_strict("b_lt3", "Exon inclusion / skip", (158.0, 27.6), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("b_lt4", "Intact restored mRNA", (117.5, 32.5), 7.0, bold=True, ink=INK_TEAL, align="center"),
        # Lower track: RNase H1 gapmer cleavage
        b.add_icon("b_ic_gap", ic_gapmer, (98.0, 41.5), 13.0, name="5-10-5 DNA Gapmer ASO"),
        b.add_icon("b_ic_rnh", ic_rnaseh, (124.0, 41.5), 13.0, name="RNase H1 Cleavage"),
        b.add_connector("b_cb", "b_ic_gap", "east", "b_ic_rnh", "west", kind="catalysis", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_text_strict("b_cb_lbl", "Cleave", (117.5, 45.7), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text_strict("b_lb1", "5–10–5 Gapmer", (158.0, 45.5), 7.0, bold=True, ink=INK_VERMILION, align="center"),
        b.add_text_strict("b_lb2", "RNA:DNA duplex", (158.0, 50.3), 7.0, ink=INK_DARK, align="center"),
        b.add_text_strict("b_lb3", "RNase H1 degradation", (158.0, 55.1), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("b_lb4", "Nuclear + cytosolic KD", (117.5, 60.0), 7.0, bold=True, ink=INK_VERMILION, align="center"),
    ]
    b.add_panel("panel_b", "b", (93.5, 4.0, 85.5, 61.0), c_b, lyr, offset_mm=(1.5, 4.5), name="Panel b: ASO Mechanisms")

    # ---- Panel c: Programmable ADAR1/2 A-to-I Editing via Circular Guide (4, 69, 85.5, 61) ----
    c_c: List[str] = [
        b.add_text_strict("c_title", "ADAR1/2 A-to-I editing via circular guide", (10.0, 73.5), 7.5, bold=True),
        b.add_shape("c_card", "rect", (4.5, 76.0), 84.5, 53.0, name="Panel c card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_icon("c_ic_circ", ic_circ, (9.5, 81.0), 14.0, name="Circular Recruiting Guide RNA"),
        b.add_icon("c_ic_adar", ic_adar, (39.5, 81.0), 14.0, name="Endogenous ADAR1/2 Deaminase"),
        b.add_icon("c_ic_mrna", ic_mrna, (69.5, 81.0), 14.0, name="Edited Mature mRNA (I read as G)"),
        b.add_connector("c_c1", "c_ic_circ", "east", "c_ic_adar", "west", kind="binding", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_connector("c_c2", "c_ic_adar", "east", "c_ic_mrna", "west", kind="catalysis", route="straight", stroke=CONN_INK, stroke_pt=0.85),
        b.add_text_strict("c_l1", "Circular arRNA", (16.5, 100.0), 7.0, bold=True, ink=INK_PLUM, align="center"),
        b.add_text_strict("c_s1", "C–A mismatch", (16.5, 104.2), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("c_l2", "Endog. ADAR1/2", (46.5, 100.0), 7.0, bold=True, ink=INK_BLUE, align="center"),
        b.add_text_strict("c_s2", "A → Inosine (G)", (46.5, 104.2), 7.0, ink=INK_MUTED, align="center"),
        b.add_text_strict("c_l3", "Repaired mRNA", (76.5, 100.0), 7.0, bold=True, ink=INK_TEAL, align="center"),
        b.add_text_strict("c_s3", "UAG → UGG (Trp)", (76.5, 104.2), 7.0, ink=INK_MUTED, align="center"),
        b.add_shape("c_pill", "rect", (10.5, 110.5), 72.5, 13.5, name="ADAR clinical advantage pill", radius_mm=1.8, fill=None, stroke=INK_PLUM, stroke_pt=0.75),
        b.add_text_strict("c_p1", "No exogenous protein · Zero DNA edits", (46.8, 116.0), 7.0, bold=True, ink=INK_DARK, align="center"),
        b.add_text_strict("c_p2", "Reversible transcript-level correction", (46.8, 121.2), 7.0, ink=INK_MUTED, align="center"),
    ]
    b.add_panel("panel_c", "c", (4.0, 69.0, 85.5, 61.0), c_c, lyr, offset_mm=(1.5, 4.5), name="Panel c: ADAR RNA Editing")

    # ---- Panel d: Clinical Durability & Biomarker Knockdown (93.5, 69, 85.5, 61) ----
    x0, y_base, plot_w, plot_h = 107.0, 117.2, 58.0, 28.0
    c_d: List[str] = [
        b.add_text_strict("d_title", "Clinical durability & biomarker knockdown", (99.5, 73.5), 7.5, bold=True),
        b.add_shape("d_card", "rect", (94.0, 76.0), 84.5, 53.0, name="Panel d chart card", radius_mm=2.0, fill=CARD_BG, stroke=CARD_BORDER, stroke_pt=0.55),
        b.add_shape("d_leg1_sw", "rect", (99.5, 78.2), 3.4, 2.5, name="Legend knockdown", radius_mm=0.5, fill="slot1", stroke=None, stroke_pt=0.5),
        b.add_text_strict("d_leg1_tx", "Biomarker KD/edit (%)", (104.2, 80.5), 7.0, bold=True, ink=INK_DARK),
        b.add_shape("d_leg2_sw", "rect", (143.0, 78.2), 3.4, 2.5, name="Legend interval", radius_mm=0.5, fill="slot2", stroke=None, stroke_pt=0.5),
        b.add_text_strict("d_leg2_tx", "Dosing interval (wk)", (147.7, 80.5), 7.0, bold=True, ink=INK_DARK),
        b.add_shape("d_g100", "line", (x0, y_base - plot_h), plot_w, 0.0, name="Grid 100%", stroke=GRID_STROKE, stroke_pt=0.5, stroke_dash="dashed"),
        b.add_shape("d_g50", "line", (x0, y_base - plot_h * 0.5), plot_w, 0.0, name="Grid 50%", stroke=GRID_STROKE, stroke_pt=0.5, stroke_dash="dashed"),
        b.add_shape("d_yaxis", "line", (x0, y_base - plot_h), 0.0, plot_h, name="Left Y axis (%)", stroke=INK_DARK, stroke_pt=0.75),
        b.add_shape("d_ryaxis", "line", (x0 + plot_w, y_base - plot_h), 0.0, plot_h, name="Right Y axis (wk)", stroke=INK_VERMILION, stroke_pt=0.75),
        b.add_shape("d_xaxis", "line", (x0, y_base), plot_w, 0.0, name="X axis", stroke=INK_DARK, stroke_pt=0.75),
        b.add_text_strict("d_y100", "100%", (x0 - 1.8, y_base - plot_h + 1.2), 7.0, ink=INK_BLUE, align="right"),
        b.add_text_strict("d_y50", "50%", (x0 - 1.8, y_base - plot_h * 0.5 + 1.2), 7.0, ink=INK_BLUE, align="right"),
        b.add_text_strict("d_y0", "0%", (x0 - 1.8, y_base + 1.0), 7.0, ink=INK_BLUE, align="right"),
        b.add_text_strict("d_ry24", "24w", (x0 + plot_w + 1.8, y_base - plot_h + 1.2), 7.0, ink=INK_VERMILION, align="left"),
        b.add_text_strict("d_ry12", "12w", (x0 + plot_w + 1.8, y_base - plot_h * 0.5 + 1.2), 7.0, ink=INK_VERMILION, align="left"),
        b.add_text_strict("d_ry0", "0w", (x0 + plot_w + 1.8, y_base + 1.0), 7.0, ink=INK_VERMILION, align="left"),
    ]
    modalities = [
        ("sirna", "siRNA", 90, 24),
        ("gap", "Gapmer", 78, 4),
        ("spl", "Splice", 74, 16),
        ("adar", "ADAR", 62, 6),
    ]
    for i, (slug, lbl, kd, wks) in enumerate(modalities):
        cx = x0 + 7.6 + i * 14.3
        h_kd = round(plot_h * (kd / 100.0), 3)
        h_wk = round(plot_h * (wks / 24.0), 3)
        c_d.extend([
            b.add_shape(f"d_bk_{slug}", "rect", (cx - 4.9, y_base - h_kd), 4.1, h_kd, name=f"{lbl} knockdown", radius_mm=0.6, fill="slot1", stroke=INK_DARK, stroke_pt=0.5),
            b.add_shape(f"d_bw_{slug}", "rect", (cx + 0.8, y_base - h_wk), 4.1, h_wk, name=f"{lbl} durability", radius_mm=0.6, fill="slot2", stroke=INK_DARK, stroke_pt=0.5),
            b.add_text_strict(f"d_vw_{slug}", f"{wks}w", (cx + 3.0, y_base - h_wk - 1.3), 7.0, bold=True, ink=INK_VERMILION, align="center"),
            b.add_text_strict(f"d_x_{slug}", lbl, (cx, y_base + 4.3), 7.0, bold=True, ink=INK_DARK, align="center"),
        ])
    c_d.append(
        b.add_text_strict("d_foot", "Clinical hepatic/CNS benchmark ranges (q4w–q24w)", (136.2, 126.5), 7.0, ink=INK_MUTED, align="center")
    )
    b.add_panel("panel_d", "d", (93.5, 69.0, 85.5, 61.0), c_d, lyr, offset_mm=(1.5, 4.5), name="Panel d: Clinical Durability")

    caption = (
        "Clinical RNA therapeutics spanning siRNA, antisense oligonucleotides, and programmable ADAR editing. "
        "(a) Triantennary GalNAc–siRNA binds hepatocyte ASGPR receptors on the plasma membrane, establishing an "
        "endosomal depot that feeds multi-turnover AGO2/RISC catalytic mRNA cleavage. "
        "(b) Comparison of steric-blocking splice-switching ASOs (2′-MOE/PMO inducing exon inclusion or skipping "
        "on intact pre-mRNA) versus 5–10–5 DNA gapmer ASOs recruiting RNase H1 to degrade target transcripts. "
        "(c) Engineered circular recruiting guide RNAs (arRNA) harness endogenous ADAR1/2 across a C–A mismatch "
        "bubble to catalyze programmable A-to-I (read as G) mRNA editing without exogenous protein delivery. "
        "(d) Clinical biomarker knockdown/correction percentages and typical dosing-interval durability (4–24 weeks) "
        "across GalNAc–siRNA, gapmer ASO, splice-switching ASO, and ADAR guide-RNA modalities."
    )
    return filename, b.build(), caption


# ---------------------------------------------------------------------------
# Strict Geometry, Overlap, Margin & Typography Auditor
# ---------------------------------------------------------------------------
def _text_box(n: Dict[str, Any]) -> Tuple[float, float, float, float]:
    txt = "".join(r["text"] for r in n["runs"])
    pt = float(n["fontPt"])
    em = pt * MM_PER_PT
    # Conservative Arimo character advance width
    char_w = 0.50 * em if not any(r.get("bold") for r in n["runs"]) else 0.53 * em
    w = max(em * 0.6, len(txt) * char_w)
    h = em * 1.05
    x, y = float(n["originMm"][0]), float(n["originMm"][1])
    align = n.get("align", "left")
    if align == "center":
        x0 = x - w / 2.0
    elif align == "right":
        x0 = x - w
    else:
        x0 = x
    # y is SVG baseline -> top is y - 0.85*h, bottom is y + 0.2*h
    return (x0, y - 0.85 * h, x0 + w, y + 0.20 * h)


def _icon_box(n: Dict[str, Any], cat: Dict[str, Dict[str, Any]]) -> Tuple[float, float, float, float]:
    ic = cat[n["iconId"]]
    w = float(n["widthMm"])
    h = w * (float(ic["viewbox_height"]) / float(ic["viewbox_width"]))
    x, y = float(n["originMm"][0]), float(n["originMm"][1])
    return (x, y, x + w, y + h)


def _dna_box(n: Dict[str, Any]) -> Tuple[float, float, float, float]:
    x, y = float(n["originMm"][0]), float(n["originMm"][1])
    span = float(n["spine"]["segments"][0]["end"][0])
    amp = float(n["amplitudeMm"])
    return (x, y - amp - 0.5, x + span, y + amp + 0.5)


def _boxes_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 0.0) -> bool:
    return not (a[2] <= b[0] - pad or b[2] <= a[0] - pad or a[3] <= b[1] - pad or b[3] <= a[1] - pad)


def audit_v3_figure(
    doc: Dict[str, Any],
    cat: Dict[str, Dict[str, Any]],
    caption: str,
) -> Dict[str, Any]:
    nodes = doc["nodes"]
    ab = doc["artboard"]
    W, H = float(ab["widthMm"]), float(ab["heightMm"])
    n_nodes = len(nodes)
    assert 40 <= n_nodes <= 110, f"{doc['documentId']}: nodeCount {n_nodes} outside [40, 110]"

    # Caption panel ref check (FIG-015)
    refs = doc["captionPanelRefs"]
    assert refs is not None and len(refs) == 4, f"{doc['documentId']}: expected 4 panel refs"
    for r in refs:
        assert f"({r})" in caption, f"{doc['documentId']}: caption missing ({r}) ref"

    overlaps: List[str] = []
    min_font = 999.0

    for nid, n in nodes.items():
        if n["type"] == "text":
            min_font = min(min_font, float(n["fontPt"]))
            assert float(n["fontPt"]) >= 7.0, f"{doc['documentId']}: {nid} fontPt {n['fontPt']} < 7.0"
        if n["type"] == "group" and n["panel"] is not None:
            p = n["panel"]
            fr = p["frame"]
            fx, fy, fw, fh = float(fr["x"]), float(fr["y"]), float(fr["w"]), float(fr["h"])
            assert fx >= 4.0 - 1e-6 and fy >= 4.0 - 1e-6, f"{doc['documentId']}: {nid} margin < 4 mm"
            assert fx + fw <= W - 4.0 + 1e-6 and fy + fh <= H - 4.0 + 1e-6, f"{doc['documentId']}: {nid} exceeds 4 mm outer margin"

            # Panel badge bounding box
            em = float(p["labelPt"]) * MM_PER_PT
            bx = fx + float(p["offsetMm"][0])
            by = fy + float(p["offsetMm"][1])
            badge_box = (bx, by - 0.85 * em, bx + 0.75 * em, by + 0.15 * em)

            texts: List[Tuple[str, Tuple[float, float, float, float]]] = []
            icons: List[Tuple[str, Tuple[float, float, float, float]]] = []
            dnas: List[Tuple[str, Tuple[float, float, float, float]]] = []

            for cid in n["children"]:
                ch = nodes[cid]
                ct = ch["type"]
                if ct == "text":
                    tb = _text_box(ch)
                    assert tb[0] >= fx - 0.2 and tb[2] <= fx + fw + 0.2, f"{doc['documentId']}: text {cid} clips X frame ({tb} vs {fx}..{fx+fw})"
                    assert tb[1] >= fy - 0.2 and tb[3] <= fy + fh + 0.2, f"{doc['documentId']}: text {cid} clips Y frame ({tb} vs {fy}..{fy+fh})"
                    if _boxes_overlap(tb, badge_box):
                        overlaps.append(f"badge({nid}) vs {cid}")
                    texts.append((cid, tb))
                elif ct == "icon":
                    ib = _icon_box(ch, cat)
                    assert ib[0] >= fx - 0.1 and ib[2] <= fx + fw + 0.1, f"{doc['documentId']}: icon {cid} clips X frame"
                    assert ib[1] >= fy - 0.1 and ib[3] <= fy + fh + 0.1, f"{doc['documentId']}: icon {cid} clips Y frame"
                    icons.append((cid, ib))
                elif ct == "parametric_dna":
                    db = _dna_box(ch)
                    assert db[0] >= fx and db[2] <= fx + fw, f"{doc['documentId']}: dna {cid} clips X frame"
                    assert db[1] >= fy and db[3] <= fy + fh, f"{doc['documentId']}: dna {cid} clips Y frame"
                    dnas.append((cid, db))

            # Pairwise overlap assertions within each panel
            for i in range(len(texts)):
                for j in range(i + 1, len(texts)):
                    if _boxes_overlap(texts[i][1], texts[j][1]):
                        overlaps.append(f"text-text {texts[i][0]} vs {texts[j][0]}: {texts[i][1]} vs {texts[j][1]}")
            for i in range(len(icons)):
                for j in range(i + 1, len(icons)):
                    if _boxes_overlap(icons[i][1], icons[j][1]):
                        overlaps.append(f"icon-icon {icons[i][0]} vs {icons[j][0]}")
            for tid, tb in texts:
                for iid, ib in icons:
                    if _boxes_overlap(tb, ib):
                        overlaps.append(f"text-icon {tid} vs {iid}: {tb} vs {ib}")
                for did, db in dnas:
                    if _boxes_overlap(tb, db):
                        overlaps.append(f"text-dna {tid} vs {did}: {tb} vs {db}")

    assert not overlaps, f"{doc['documentId']} geometry overlaps detected:\n  " + "\n  ".join(overlaps)
    return {
        "documentId": doc["documentId"],
        "nodeCount": n_nodes,
        "minFontPt": min_font,
        "overlaps": 0,
    }


def main() -> int:
    catalog = load_hero_catalog()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    builders = [
        ("pathway", build_fig1_genome_prime_base_editing),
        ("pathway", build_fig2_epigenome_silencing),
        ("pathway", build_fig3_rna_lnp_delivery),
        ("pathway", build_fig4_rna_adar_aso_splicing),
    ]

    manifest_records: List[Dict[str, Any]] = []
    report_rows: List[str] = []

    for mode, fn in builders:
        filename, doc, caption = fn(catalog)
        rel_path = f"v3_figures/{filename}"
        out_path = OUT_DIR / filename

        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

        # Canonical round-trip check
        re_read = out_path.read_bytes()
        assert re_read == to_canonical_bytes(json.loads(re_read.decode("utf-8"))), (
            f"{filename}: canonical byte equality failed"
        )

        credits = list(doc["attribution"].values())
        zero_attr = all(c["zero_attribution_eligible"] for c in credits)
        has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
        linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})
        sha256_hex = hashlib.sha256(canonical_bytes).hexdigest()

        entry: Dict[str, Any] = {
            "bytes": len(canonical_bytes),
            "caption": caption,
            "captionPanelRefs": doc["captionPanelRefs"],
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
            "sha256": sha256_hex,
            "style": "editorial",
            "title": doc["title"],
            "uniqueCredits": len(credits),
            "zeroAttributionEligible": zero_attr,
        }

        # Run strict official validator + geometry/typography/overlap audit
        val_res = validate_one(out_path, catalog, entry)
        geom_res = audit_v3_figure(doc, catalog, caption)
        manifest_records.append(entry)

        ab = doc["artboard"]
        report_rows.append(
            f"PASS {rel_path} | preset={val_res['preset']} ({ab['widthMm']}x{ab['heightMm']} mm) | "
            f"nodes={val_res['nodes']} | icons={val_res['icons']} | credits={val_res['credits']} | "
            f"minFont={geom_res['minFontPt']}pt | zeroAttr={val_res['zeroAttr']} | "
            f"bytes={len(canonical_bytes)} | sha256={sha256_hex[:12]}"
        )

    MANIFEST_PATH.write_bytes(to_canonical_bytes(manifest_records))
    print("\n".join(report_rows))
    print(f"MANIFEST WRITTEN: {MANIFEST_PATH} ({len(manifest_records)} records, 0 validation errors)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
