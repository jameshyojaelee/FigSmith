#!/usr/bin/env python3
"""Generate FigSmith V3 Publication Figure Batch 04:
Next-Gen Immunotherapy, CAR-T & Precision Oncology (4 complete publication-grade `.figsmith` templates).

Outputs (strictly scoped):
  1. corpus/templates/v3_figures/v3_immuno_logic_gated_cart.figsmith        (nature-2col, 183 x 156 mm)
  2. corpus/templates/v3_figures/v3_immuno_adc_bystander_mechanism.figsmith (cell-2col,   174 x 158 mm)
  3. corpus/templates/v3_figures/v3_onc_liquid_biopsy_ctdna_mrd.figsmith    (science-2col,121 x 198 mm)
  4. corpus/templates/v3_figures/v3_onc_tme_ferroptosis_checkpoint.figsmith (nature-2col, 183 x 158 mm)
  5. corpus/templates/v3_figures/manifest_batch_04.json
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_templates import (  # noqa: E402
    JOURNAL_SPECS,
    PALETTES,
    SceneBuilder,
    TEMPLATES_DIR,
    load_hero_catalog,
    to_canonical_bytes,
)
import validate_templates  # noqa: E402

OUT_DIR = TEMPLATES_DIR / "v3_figures"
MANIFEST_PATH = OUT_DIR / "manifest_batch_04.json"

# WCAG AA (>= 4.5:1 on #FFFFFF) editorial text inks (uppercase hex per validate_templates.py)
INK_DARK = "stroke"
INK_MUTED = "#475569"   # 7.58:1 on #FFFFFF
INK_BLUE = "#005A8D"    # 7.18:1 on #FFFFFF
INK_TEAL = "#0F6B5B"    # 6.18:1 on #FFFFFF
INK_AMBER = "#9A4A00"   # 6.32:1 on #FFFFFF
INK_RED = "#B42318"     # 6.11:1 on #FFFFFF
INK_VIOLET = "#5B3B8C"  # 8.43:1 on #FFFFFF
INK_PLUM = "#8C2D62"    # 7.45:1 on #FFFFFF

# Mutually CVD-safe (Protan/Deutan deltaE2000 >= 12, incl. vs #FFFFFF) semantic fills & accents
CVD_BLUE = "#0072B2"
CVD_AMBER = "#E69F00"
CVD_TEAL = "#009E73"
CVD_SKY = "#56B4E9"
CVD_VERMILION = "#D55E00"
CVD_CRIMSON = "#B03A00"  # dark vermilion: WCAG 6.7:1 with #FFFFFF text, CVD-safe vs blues/teals/amber


class V3SceneBuilder(SceneBuilder):
    """Extends SceneBuilder with optional V2 styling keys allowed by validate_templates.py."""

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
        stroke_dash: Optional[str] = None,
        shadow: Optional[bool] = None,
    ) -> str:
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
            self.nodes[nid]["strokeDash"] = stroke_dash
        if shadow is not None:
            self.nodes[nid]["shadow"] = shadow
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
        stroke: str = "stroke",
        stroke_pt: float = 0.85,
        layer_id: Optional[str] = None,
        name: str = "Pathway Connector",
        bend_mm: Optional[float] = None,
        badge: Optional[str] = None,
    ) -> str:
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
            self.nodes[nid]["bendMm"] = bend_mm
        if badge is not None:
            self.nodes[nid]["badge"] = badge
        return res

    def add_microplate_styled(
        self,
        nid: str,
        fmt: int,
        origin_mm: Tuple[float, float],
        width_mm: float,
        layer_id: Optional[str] = None,
        name: str = "Assay Microplate",
        color_encoding: str = "continuous",
        color_ramp: Optional[Dict[str, str]] = None,
        show_colorbar: bool = False,
        units: Optional[str] = None,
    ) -> str:
        res = super().add_microplate(
            nid=nid,
            fmt=fmt,
            origin_mm=origin_mm,
            width_mm=width_mm,
            source_id=None,
            layer_id=layer_id,
            name=name,
        )
        self.nodes[nid]["colorEncoding"] = color_encoding
        if color_ramp is not None:
            self.nodes[nid]["colorRamp"] = color_ramp
        self.nodes[nid]["showColorbar"] = show_colorbar
        if units is not None:
            self.nodes[nid]["units"] = units
        return res

    def add_panel_group(
        self,
        gid: str,
        letter: str,
        frame: Tuple[float, float, float, float],
        children: List[str],
        layer_id: str,
        name: Optional[str] = None,
        offset_mm: Tuple[float, float] = (1.5, 4.2),
    ) -> str:
        res = super().add_panel_group(
            gid=gid,
            letter=letter,
            frame=frame,
            children=children,
            layer_id=layer_id,
            name=name,
        )
        self.nodes[gid]["panel"]["offsetMm"] = [offset_mm[0], offset_mm[1]]
        return res


def panel_shell(
    b: V3SceneBuilder,
    prefix: str,
    frame: Tuple[float, float, float, float],
    title: str,
    title_dx: float,
    accent: str,
    title_pt: float = 8.0,
) -> List[str]:
    """Create a clean editorial panel card, opaque accent top bar, header divider, and panel title."""
    x, y, w, h = frame
    return [
        b.add_shape(
            f"{prefix}_bg",
            "rect",
            (x, y),
            w,
            h,
            name="Panel Background",
            radius_mm=2.0,
            fill="#FFFFFF",
            stroke="#CBD5E1",
            stroke_pt=0.65,
        ),
        b.add_shape(
            f"{prefix}_hdr",
            "rect",
            (x + 1.2, y + 0.5),
            w - 2.4,
            1.0,
            name="Panel Accent Bar",
            radius_mm=0.45,
            fill=accent,
            stroke=None,
            stroke_pt=0.0,
            opacity=1,
        ),
        b.add_shape(
            f"{prefix}_div",
            "line",
            (x + 1.5, y + 7.6),
            w - 3.0,
            0.0,
            name="Panel Header Divider",
            stroke="#CBD5E1",
            stroke_pt=0.55,
        ),
        b.add_text(
            f"{prefix}_title",
            title,
            (x + title_dx, y + 5.6),
            title_pt,
            bold=True,
            ink="stroke",
            align="left",
        ),
    ]


# ---------------------------------------------------------------------------
# Figure 1: Logic-Gated & Armored CAR-T (Nature Medicine, nature-2col 183mm)
# ---------------------------------------------------------------------------
def build_fig01_cart(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_immuno_logic_gated_cart",
        title="Logic-Gated & Armored CAR-T Engineering for Solid Tumors",
        preset="nature-2col",
        height_mm=156.0,
        palette="editorial",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature Medicine Plate")

    # ---- Panel a: Solid-tumor CAR-T architectural generations across membrane (4, 4, 175, 50) ----
    fa = (4.0, 4.0, 175.0, 50.0)
    ca = panel_shell(
        b, "pa", fa,
        "Solid-Tumor CAR-T Architectural Generations Across the T-Cell Membrane",
        title_dx=7.5, accent=CVD_BLUE, title_pt=8.2,
    )
    # Zone markers & bilayer midline reference in dedicated left margin lane (x=5..18)
    ca.append(b.add_text("pa_ext", "Extra-\ncellular", (11.5, 24.5), 7.0, italic=True, ink=INK_MUTED, align="center"))
    ca.append(b.add_shape("pa_mid", "line", (6.2, 30.5), 11.2, 0.0, name="Bilayer Midline", stroke="#94A3B8", stroke_pt=0.6, stroke_dash="dashed"))
    ca.append(b.add_text("pa_int", "Intra-\ncellular", (11.5, 35.8), 7.0, italic=True, ink=INK_MUTED, align="center"))

    gen_specs = [
        ("pa_g1", 36.5, "fs_ed_imm2_car_t_second_gen_41bb", "2nd-Gen CAR", "4-1BB · CD3ζ", "Single TAA lysis", CVD_BLUE, INK_BLUE),
        ("pa_g2", 76.5, "fs_ed_imm2_car_t_fourth_gen_il18_armored", "Armored TRUCK", "NFAT → IL-18/12", "Reprograms TME", CVD_TEAL, INK_TEAL),
        ("pa_g3", 116.5, "fs_ed_imm2_car_if_then_synthetic_notch", "synNotch AND", "Ag-A primes CAR-B", "Dual-Ag logic gate", CVD_AMBER, INK_AMBER),
        ("pa_g4", 156.5, "fs_ed_imm2_car_not_gate_icar_pd1", "iCAR NOT-Gate", "Healthy → PD-1 ITIM", "Spares healthy cells", CVD_VERMILION, INK_RED),
    ]
    for gid, cx, ic_id, hdr, sub, foot, col, ink_col in gen_specs:
        # Clean white column backdrop with colored border (opaque for FIG-008)
        ca.append(
            b.add_shape(
                f"{gid}_card",
                "rect",
                (cx - 17.5, 13.0),
                35.0,
                38.5,
                name=f"{hdr} Card",
                radius_mm=1.8,
                fill="#FFFFFF",
                stroke=col,
                stroke_pt=0.75,
                opacity=1,
            )
        )
        # Header badge pill (connector anchor)
        ca.append(
            b.add_shape(
                f"{gid}_pill",
                "rect",
                (cx - 16.0, 13.8),
                32.0,
                5.4,
                name=f"{hdr} Header",
                radius_mm=1.2,
                fill="#FFFFFF",
                stroke=col,
                stroke_pt=0.85,
            )
        )
        ca.append(b.add_text(f"{gid}_hdr", hdr, (cx, 17.5), 7.2, bold=True, ink=ink_col, align="center"))
        ca.append(b.add_icon(f"{gid}_ic", ic_id, (cx - 8.5, 22.0), 17.0, name=hdr))
        ca.append(b.add_text(f"{gid}_sub", sub, (cx, 43.2), 7.0, bold=True, ink=ink_col, align="center"))
        ca.append(b.add_text(f"{gid}_foot", foot, (cx, 48.0), 7.0, ink="#334155", align="center"))

    # Sibling connectors across generation header pills
    ca.append(b.add_connector("pa_c12", "pa_g1_pill", "east", "pa_g2_pill", "west", "transport", stroke="stroke", stroke_pt=0.8))
    ca.append(b.add_connector("pa_c23", "pa_g2_pill", "east", "pa_g3_pill", "west", "transport", stroke="stroke", stroke_pt=0.8))
    ca.append(b.add_connector("pa_c34", "pa_g3_pill", "east", "pa_g4_pill", "west", "modulation", stroke="stroke", stroke_pt=0.8))
    b.add_panel_group("panel_a", "a", fa, ca, lyr, name="Panel a: CAR-T Generations", offset_mm=(1.8, 5.2))

    # ---- Panel b: Immunological synapse, perforin/granzyme & tumor cytolysis (4, 58, 85.5, 46) ----
    fb = (4.0, 58.0, 85.5, 46.0)
    cb = panel_shell(
        b, "pb", fb,
        "Immunological Synapse & Tumor Cytolysis",
        title_dx=7.5, accent=CVD_VERMILION, title_pt=8.0,
    )
    # Level all 4 icons on exact y_center = 79.0 mm
    cb.append(b.add_icon("pb_cart", "fs_ed_cd8_t_cell", (8.0, 71.0), 16.0, name="CAR-T Effector"))
    cb.append(b.add_icon("pb_syn", "fs_ed_imm2_smac_ctl_perforin_exocytosis", (30.5, 71.0), 16.0, name="Lytic Synapse cSMAC"))
    cb.append(b.add_icon("pb_pore", "fs_ed_imm2_nk_perforin_granzyme_b_pore", (53.0, 72.0), 14.0, name="Perforin/Granzyme B Pore"))
    cb.append(b.add_icon("pb_lysis", "fs_ed_apoptotic_cell", (72.5, 72.0), 14.0, name="Tumor Cell Apoptosis"))

    cb.append(b.add_text("pb_l1", "CAR-T", (16.0, 91.5), 7.0, bold=True, align="center"))
    cb.append(b.add_text("pb_l2", "cSMAC", (38.5, 91.5), 7.0, bold=True, align="center"))
    cb.append(b.add_text("pb_l3", "Prf / GzmB", (60.0, 91.5), 7.0, bold=True, ink=INK_RED, align="center"))
    cb.append(b.add_text("pb_l4", "Cytolysis", (79.5, 91.5), 7.0, bold=True, ink=INK_RED, align="center"))

    cb.append(b.add_connector("pb_c1", "pb_cart", "east", "pb_syn", "west", "activation", stroke=CVD_BLUE, stroke_pt=0.85))
    cb.append(b.add_text("pb_c1_lbl", "TAA", (27.25, 76.2), 7.0, bold=True, ink=INK_BLUE, align="center"))
    cb.append(b.add_connector("pb_c2", "pb_syn", "east", "pb_pore", "west", "transport", stroke="stroke", stroke_pt=0.85))
    cb.append(b.add_connector("pb_c3", "pb_pore", "east", "pb_lysis", "west", "activation", stroke=CVD_VERMILION, stroke_pt=0.9))

    cb.append(
        b.add_shape(
            "pb_foot_bg", "rect", (7.5, 94.5), 78.5, 7.0,
            name="Synapse Summary Strip", radius_mm=1.2, fill="#FFFFFF", stroke=CVD_VERMILION, stroke_pt=0.65, opacity=1,
        )
    )
    cb.append(
        b.add_text(
            "pb_foot",
            "Ca²⁺ degranulation → Bid/Casp3 apoptosis & IFN-γ",
            (46.75, 99.1),
            7.0,
            ink="stroke",
            align="center",
        )
    )
    b.add_panel_group("panel_b", "b", fb, cb, lyr, name="Panel b: Cytolytic Synapse", offset_mm=(1.8, 5.2))

    # ---- Panel c: Metabolic & epigenetic T-cell exhaustion trajectory (93.5, 58, 85.5, 46) ----
    fc = (93.5, 58.0, 85.5, 46.0)
    cc = panel_shell(
        b, "pc", fc,
        "Metabolic & Epigenetic T-Cell Exhaustion",
        title_dx=7.5, accent=CVD_AMBER, title_pt=8.0,
    )
    cc.append(b.add_icon("pc_tpex", "fs_ed_imm2_tex_tpex_tcf1_progenitor", (99.0, 69.5), 16.0, name="TCF1+ Progenitor Tpex"))
    cc.append(b.add_icon("pc_mito", "fs_ed_imm2_tex_mito_depolarization_ros", (128.5, 69.5), 16.0, name="Mitochondrial ROS Stress"))
    cc.append(b.add_icon("pc_tex", "fs_ed_imm2_tex_terminal_tox_pd1_tim3", (158.0, 69.5), 16.0, name="TOX+ Terminal Tex"))

    cc.append(b.add_text("pc_l1", "TCF1⁺ Tpex\nOXPHOS↑", (107.0, 89.2), 7.0, bold=True, ink=INK_TEAL, align="center"))
    cc.append(b.add_text("pc_l2", "Chronic Ag\nROS↑ · NFAT", (136.5, 89.2), 7.0, bold=True, ink=INK_AMBER, align="center"))
    cc.append(b.add_text("pc_l3", "TOX⁺ Tex\nPD-1ʰⁱ TIM-3⁺", (166.0, 89.2), 7.0, bold=True, ink=INK_RED, align="center"))

    cc.append(b.add_connector("pc_c1", "pc_tpex", "east", "pc_mito", "west", "activation", stroke="stroke", stroke_pt=0.85))
    cc.append(b.add_connector("pc_c2", "pc_mito", "east", "pc_tex", "west", "activation", stroke=CVD_VERMILION, stroke_pt=0.85))

    cc.append(
        b.add_shape(
            "pc_rescue_bg", "rect", (97.5, 95.5), 77.5, 6.4,
            name="Stemness Rescue Strip", radius_mm=1.2, fill="#FFFFFF", stroke=CVD_TEAL, stroke_pt=0.7, opacity=1,
        )
    )
    cc.append(
        b.add_text(
            "pc_rescue",
            "Armored IL-18 / c-Jun / DNMT3A-KO preserves Tpex",
            (136.25, 99.8),
            7.0,
            bold=True,
            ink=INK_TEAL,
            align="center",
        )
    )
    b.add_panel_group("panel_c", "c", fc, cc, lyr, name="Panel c: T-Cell Exhaustion", offset_mm=(1.8, 5.2))

    # ---- Panel d: Efficacy & on-target/off-tumor safety window (4, 108, 175, 44) ----
    fd = (4.0, 108.0, 175.0, 44.0)
    cd = panel_shell(
        b, "pd", fd,
        "Armored & Logic-Gated CAR-T: Efficacy vs On-Target / Off-Tumor Safety Window",
        title_dx=7.5, accent=CVD_TEAL, title_pt=8.2,
    )
    # Left grouped bar chart (x=10..112)
    # Legend at top of chart
    cd.append(b.add_shape("pd_leg1_s", "rect", (42.0, 117.5), 4.0, 2.6, name="Efficacy Swatch", radius_mm=0.5, fill=CVD_BLUE, stroke=None, stroke_pt=0.0))
    cd.append(b.add_text("pd_leg1_t", "Relative Efficacy", (47.5, 119.8), 7.0, bold=True, ink=INK_BLUE))
    cd.append(b.add_shape("pd_leg2_s", "rect", (78.0, 117.5), 4.0, 2.6, name="Safety Swatch", radius_mm=0.5, fill=CVD_TEAL, stroke=None, stroke_pt=0.0))
    cd.append(b.add_text("pd_leg2_t", "On-Target Safety (Index)", (83.5, 119.8), 7.0, bold=True, ink=INK_TEAL))

    # Vertical baseline axis at x=42
    cd.append(b.add_shape("pd_axis", "line", (42.0, 122.0), 0.0, 26.5, name="Bar Axis", stroke="stroke", stroke_pt=0.75))

    rows = [
        ("pd_r1", 123.0, "2nd-Gen CAR", 0.54, 0.42),
        ("pd_r2", 129.8, "Armored IL-18", 0.88, 0.58),
        ("pd_r3", 136.6, "synNotch AND", 0.82, 0.91),
        ("pd_r4", 143.4, "Armored + iCAR", 0.92, 0.95),
    ]
    max_bar_w = 52.0
    for rid, ry, lbl, eff, saf in rows:
        cd.append(b.add_text(f"{rid}_lbl", lbl, (40.0, ry + 3.6), 7.0, bold=True, align="right"))
        ew = round(eff * max_bar_w, 2)
        sw = round(saf * max_bar_w, 2)
        cd.append(b.add_shape(f"{rid}_eb", "rect", (42.4, ry), ew, 2.2, name=f"{lbl} Efficacy", radius_mm=0.5, fill=CVD_BLUE, stroke=None, stroke_pt=0.0))
        cd.append(b.add_shape(f"{rid}_sb", "rect", (42.4, ry + 2.6), sw, 2.2, name=f"{lbl} Safety", radius_mm=0.5, fill=CVD_TEAL, stroke=None, stroke_pt=0.0))
        cd.append(b.add_text(f"{rid}_val", f"{round(eff*100)}% / {round(saf*100)}%", (42.4 + max(ew, sw) + 2.0, ry + 3.6), 7.0, ink="#334155"))

    # Right summary card (x=119..175.5)
    cd.append(
        b.add_shape(
            "pd_sum_card", "rect", (119.0, 117.5), 56.5, 31.5,
            name="Clinical Window Card", radius_mm=1.8, fill="#FFFFFF", stroke=CVD_BLUE, stroke_pt=0.75,
        )
    )
    cd.append(b.add_icon("pd_efftox", "fs_ed_sta2_dose_efftox_phase1_2", (121.0, 126.0), 14.0, name="Efficacy-Toxicity Curve"))
    cd.append(b.add_text("pd_stitle", "Therapeutic Index", (137.0, 123.5), 7.4, bold=True, ink=INK_BLUE))
    cd.append(b.add_text("pd_sb1", "• AND/NOT widens TI >4×", (137.0, 130.5), 7.0, ink="stroke"))
    cd.append(b.add_text("pd_sb2", "• IL-18 sustains Tpex pool", (137.0, 137.5), 7.0, ink="stroke"))
    cd.append(b.add_text("pd_sb3", "• iCasp9 switch halts CRS", (137.0, 144.5), 7.0, ink="stroke"))
    b.add_panel_group("panel_d", "d", fd, cd, lyr, name="Panel d: Therapeutic Window", offset_mm=(1.8, 5.2))

    doc = b.build()
    caption = (
        "Logic-gated and armored CAR-T engineering for solid tumors. "
        "(a) Evolution of CAR-T receptor designs across the T-cell lipid bilayer comparing 2nd-generation 4-1BB·CD3ζ, "
        "NFAT-inducible IL-18/IL-12 armored TRUCKs, dual-antigen synNotch AND-gates, and PD-1 ITIM inhibitory iCAR NOT-gates. "
        "(b) Formation of the cytolytic immunological synapse (cSMAC), Ca2+-dependent perforin pore assembly, granzyme B delivery, "
        "and Bid/caspase-3 tumor apoptosis. "
        "(c) Metabolic and epigenetic progression from TCF1+ progenitor exhausted (Tpex) cells through mitochondrial ROS stress to "
        "epigenetically locked TOX+ PD-1hi TIM-3+ terminal exhaustion (Tex), with stemness-preserving rescue strategies. "
        "(d) Comparative solid-tumor efficacy and on-target/off-tumor safety index demonstrating >4-fold therapeutic window expansion "
        "with combined armoring and logic gating."
    )
    meta = _build_manifest_meta(doc, "v3_immuno_logic_gated_cart.figsmith", "pathway", caption)
    return doc, meta


# ---------------------------------------------------------------------------
# Figure 2: ADC Bystander & Bispecific T-Cell Engager (Cell, cell-2col 174mm)
# ---------------------------------------------------------------------------
def build_fig02_adc(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_immuno_adc_bystander_mechanism",
        title="Antibody–Drug Conjugate Bystander Killing & Bispecific T-Cell Engagers",
        preset="cell-2col",
        height_mm=158.0,
        palette="cell-vibrant",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Cell Mechanism Plate")

    # ---- Panel A: Modular ADC design (4, 4, 81, 68) ----
    fa = (4.0, 4.0, 81.0, 68.0)
    ca = panel_shell(
        b, "pa", fa,
        "Modular Antibody–Drug Conjugate Design",
        title_dx=9.5, accent=CVD_BLUE, title_pt=8.2,
    )
    ca.append(b.add_icon("pa_adc1", "fs_ed_imm2_adc_cleavable_val_cit_mmae", (10.0, 14.5), 18.0, name="Val-Cit MMAE ADC"))
    ca.append(b.add_icon("pa_adc2", "fs_ed_imm2_adc_topoisomerase_inhibitor_dar8", (57.0, 14.5), 18.0, name="DAR-8 Topo-I ADC"))
    ca.append(b.add_text("pa_lbl1", "Protease Linker\n(MMAE · DAR 4)", (19.0, 35.8), 7.0, bold=True, ink=INK_BLUE, align="center"))
    ca.append(b.add_text("pa_lbl2", "High-DAR Topo-I\n(DXd · DAR 8)", (66.0, 35.8), 7.0, bold=True, ink=INK_VIOLET, align="center"))
    ca.append(b.add_connector("pa_cmp", "pa_adc1", "east", "pa_adc2", "west", "bidirectional", stroke="stroke", stroke_pt=0.8))
    ca.append(b.add_text("pa_cmp_t", "DAR 4–8", (42.5, 20.8), 7.0, bold=True, ink=INK_MUTED, align="center"))

    # 3 component spec strips (opaque white with colored border for FIG-008 & FIG-004)
    adc_parts = [
        ("pa_m1", 43.0, "1. IgG1 mAb:", "High-affinity TAA targeting & FcRn", CVD_BLUE, INK_BLUE),
        ("pa_m2", 52.0, "2. Linker:", "Cathepsin-B Val-Cit / GGFG", CVD_AMBER, INK_AMBER),
        ("pa_m3", 61.0, "3. Payload:", "Topo-I (DXd) or tubulin (MMAE)", "slot5", INK_VIOLET),
    ]
    for pid, py, k, v, col, ink_col in adc_parts:
        ca.append(
            b.add_shape(
                f"{pid}_bg", "rect", (7.5, py), 74.0, 7.2,
                name=k, radius_mm=1.2, fill="#FFFFFF", stroke=col, stroke_pt=0.75, opacity=1,
            )
        )
        ca.append(b.add_text(f"{pid}_k", k, (9.5, py + 4.8), 7.0, bold=True, ink=ink_col))
        ca.append(b.add_text(f"{pid}_v", v, (30.0, py + 4.8), 7.0, ink="stroke"))

    b.add_panel_group("panel_a", "A", fa, ca, lyr, name="Panel A: Modular ADC", offset_mm=(1.6, 5.8))

    # ---- Panel B: Antigen-mediated endocytosis, lysosomal cleavage & bystander killing (89, 4, 81, 68) ----
    fb = (89.0, 4.0, 81.0, 68.0)
    cb = panel_shell(
        b, "pb", fb,
        "Endocytosis, Cleavage & Bystander Killing",
        title_dx=9.5, accent=CVD_TEAL, title_pt=8.2,
    )
    # Real transmembrane docking with niaid_651 vertically aligned on endocytosis axis x=106.5
    cb.append(b.add_icon("pb_rec", "niaid_651", (102.0, 23.0), 9.0, name="TAA Surface Receptor"))
    cb.append(
        b.add_membrane(
            "pb_mem",
            (93.0, 28.5),
            73.0,
            curve_y=0.0,
            name="Tumor Plasma Membrane",
            docks=[{"gapMm": 7.5, "iconId": "pb_rec", "side": "left", "t": 0.185}],
            head="slot1",
            tail="slot2",
            thickness_mm=2.8,
            head_radius_mm=0.42,
            spacing_mm=1.15,
        )
    )
    cb.append(b.add_icon("pb_adc", "fs_ed_adc_conjugate", (101.5, 12.2), 10.0, name="Extracellular ADC"))
    cb.append(b.add_text("pb_ext", "TAA⁺ Cell Surface", (126.0, 21.5), 7.0, italic=True, ink=INK_MUTED))
    # Level intracellular cascade on exact y_center = 45.5 mm
    cb.append(b.add_icon("pb_endo", "fs_ed_early_endosome", (99.5, 38.5), 14.0, name="Early Endosome"))
    cb.append(b.add_icon("pb_lyso", "fs_ed_lysosome", (122.0, 38.5), 14.0, name="Lysosomal Cleavage"))
    cb.append(b.add_icon("pb_byst", "fs_ed_apoptotic_cell", (150.5, 38.0), 15.0, name="TAA-Low Neighbor Lysis"))

    cb.append(b.add_text("pb_l1", "Endocytosis", (106.5, 56.5), 7.0, bold=True, align="center"))
    cb.append(b.add_text("pb_l2", "Protease\nCleavage", (129.0, 56.5), 7.0, bold=True, ink=INK_AMBER, align="center"))
    cb.append(b.add_text("pb_l3", "Bystander\nKilling (TAA⁻)", (158.0, 56.5), 7.0, bold=True, ink=INK_RED, align="center"))

    cb.append(b.add_connector("pb_c1", "pb_adc", "south", "pb_rec", "extracellular", "activation", stroke=CVD_BLUE, stroke_pt=0.85))
    cb.append(b.add_connector("pb_c2", "pb_rec", "intracellular", "pb_endo", "north", "transport", stroke="stroke", stroke_pt=0.85))
    cb.append(b.add_connector("pb_c3", "pb_endo", "east", "pb_lyso", "west", "transport", stroke="stroke", stroke_pt=0.85))
    cb.append(b.add_connector("pb_c4", "pb_lyso", "east", "pb_byst", "west", "activation", stroke=CVD_VERMILION, stroke_pt=0.9))
    cb.append(b.add_text("pb_c4_lbl", "Diffuse", (143.25, 42.8), 7.0, bold=True, ink=INK_RED, align="center"))

    cb.append(
        b.add_text(
            "pb_foot",
            "Membrane-permeable payload kills antigen-low neighbors",
            (129.5, 68.5),
            7.0,
            ink="#334155",
            align="center",
        )
    )
    b.add_panel_group("panel_b", "B", fb, cb, lyr, name="Panel B: ADC Endocytosis & Bystander", offset_mm=(1.6, 5.8))

    # ---- Panel C: Bispecific T-cell engager (CD3 x TAA) immune synapse bridging (4, 76, 81, 78) ----
    fc = (4.0, 76.0, 81.0, 78.0)
    cc = panel_shell(
        b, "pc", fc,
        "Bispecific T-Cell Engager (CD3 × TAA)",
        title_dx=9.5, accent=CVD_AMBER, title_pt=8.2,
    )
    cc.append(b.add_icon("pc_tcell", "fs_ed_cd8_t_cell", (8.0, 91.0), 17.5, name="Polyclonal CD8+ T Cell"))
    cc.append(b.add_icon("pc_bite", "fs_ed_imm2_half_life_ext_t_cell_engager", (36.5, 91.75), 16.0, name="CD3 x TAA Engager"))
    cc.append(b.add_icon("pc_tumor", "fs_ed_tumor_cell", (63.5, 91.0), 17.5, name="TAA+ Tumor Cell"))

    cc.append(b.add_text("pc_l1", "CD8⁺ T Cell\n(CD3ε)", (16.75, 113.0), 7.0, bold=True, ink=INK_BLUE, align="center"))
    cc.append(b.add_text("pc_l2", "CD3×TAA\nBridge", (44.5, 113.0), 7.0, bold=True, ink=INK_VIOLET, align="center"))
    cc.append(b.add_text("pc_l3", "Tumor Cell\n(MHC-indep.)", (72.25, 113.0), 7.0, bold=True, ink=INK_RED, align="center"))

    cc.append(b.add_connector("pc_c1", "pc_tcell", "east", "pc_bite", "west", "bidirectional", stroke=CVD_BLUE, stroke_pt=0.9))
    cc.append(b.add_text("pc_c1_lbl", "CD3ε", (31.0, 96.8), 7.0, bold=True, ink=INK_BLUE, align="center"))
    cc.append(b.add_connector("pc_c2", "pc_bite", "east", "pc_tumor", "west", "bidirectional", stroke=CVD_VERMILION, stroke_pt=0.9))
    cc.append(b.add_text("pc_c2_lbl", "TAA", (58.0, 96.8), 7.0, bold=True, ink=INK_RED, align="center"))

    # Format comparison & clinical cadence box
    cc.append(
        b.add_shape(
            "pc_fmt_bg", "rect", (7.5, 122.0), 74.0, 28.5,
            name="Engager Formats Card", radius_mm=1.6, fill="#FFFFFF", stroke="slot5", stroke_pt=0.75,
        )
    )
    cc.append(b.add_icon("pc_scfv", "fs_ed_imm2_tandem_scfv_t_cell_engager", (10.0, 125.0), 14.0, name="Tandem scFv BiTE"))
    cc.append(b.add_text("pc_fh", "Format & Safety Engineering", (27.0, 127.5), 7.4, bold=True, ink=INK_VIOLET))
    cc.append(b.add_text("pc_fb1", "• Tandem scFv: rapid penetration", (27.0, 133.2), 7.0, ink="stroke"))
    cc.append(b.add_text("pc_fb2", "• Fc-silenced IgG: extended t½", (27.0, 138.8), 7.0, ink="stroke"))
    cc.append(b.add_text("pc_fb3", "• Step-up dosing mitigates CRS", (27.0, 144.4), 7.0, ink="stroke"))

    b.add_panel_group("panel_c", "C", fc, cc, lyr, name="Panel C: Bispecific Engager", offset_mm=(1.6, 5.8))

    # ---- Panel D: Resistance mechanisms (89, 76, 81, 78) ----
    fd = (89.0, 76.0, 81.0, 78.0)
    cd = panel_shell(
        b, "pd", fd,
        "ADC & Engager Resistance Mechanisms",
        title_dx=9.5, accent=CVD_VERMILION, title_pt=8.2,
    )
    res_cards = [
        ("pd_r1", 87.5, "fs_ed_sig_microvesicle_shedding", "Antigen Shedding / Loss", "Soluble TAA decoy & clonal escape", "Counter: biparatopic / dual-TAA", CVD_AMBER, INK_AMBER),
        ("pd_r2", 107.0, "fs_ed_abc_transporter", "Efflux Pumps (ABCB1/G2)", "MDR1 active export of MMAE/DM1", "Counter: P-gp–evading / polar linker", CVD_VERMILION, INK_RED),
        ("pd_r3", 126.5, "fs_ed_imm2_nk_serpinb9_granzyme_shield", "Payload / Lysis Tolerance", "SLFN11 loss, BCL-2↑, SerpinB9↑", "Counter: dual-payload + DDRi", "slot5", INK_VIOLET),
    ]
    for rid, ry, ic_id, hdr, mech, fix, col, ink_col in res_cards:
        cd.append(
            b.add_shape(
                f"{rid}_bg", "rect", (92.5, ry), 74.0, 17.0,
                name=hdr, radius_mm=1.6, fill="#FFFFFF", stroke=col, stroke_pt=0.75,
            )
        )
        cd.append(b.add_icon(f"{rid}_ic", ic_id, (94.5, ry + 2.0), 13.0, name=hdr))
        cd.append(b.add_text(f"{rid}_h", hdr, (110.0, ry + 5.2), 7.3, bold=True, ink=ink_col))
        cd.append(b.add_text(f"{rid}_m", mech, (110.0, ry + 10.2), 7.0, ink="stroke"))
        cd.append(b.add_text(f"{rid}_f", fix, (110.0, ry + 14.8), 7.0, italic=True, ink=INK_MUTED))

    cd.append(
        b.add_text(
            "pd_foot",
            "Overcoming resistance: linker tuning & combo therapy",
            (129.5, 150.2),
            7.0,
            bold=True,
            ink=INK_RED,
            align="center",
        )
    )
    b.add_panel_group("panel_d", "D", fd, cd, lyr, name="Panel D: Resistance Mechanisms", offset_mm=(1.6, 5.8))

    doc = b.build()
    caption = (
        "Antibody-drug conjugate (ADC) bystander killing and bispecific T-cell engager mechanisms. "
        "(A) Modular ADC architecture contrasting protease-cleavable Val-Cit MMAE (DAR 4) and high-DAR topoisomerase-I "
        "inhibitor (DAR 8) conjugates built from IgG1 targeting backbones, tumor-cleavable linkers, and cytotoxic payloads. "
        "(B) Antigen-mediated receptor docking across the tumor lipid bilayer, clathrin endocytosis into early endosomes, "
        "lysosomal linker cleavage, and trans-membrane bystander killing of antigen-low tumor neighbors. "
        "(C) MHC-independent bridging of polyclonal CD8+ T cells (CD3ε) and TAA+ tumor targets by bispecific T-cell engagers "
        "(tandem scFv and half-life-extended Fc-silenced formats) with step-up dosing to mitigate cytokine release syndrome. "
        "(D) Primary resistance mechanisms—antigen shedding, ABCB1/ABCG2 efflux pumps, and payload/apoptosis tolerance—paired "
        "with next-generation translational counter-strategies."
    )
    meta = _build_manifest_meta(doc, "v3_immuno_adc_bystander_mechanism.figsmith", "pathway", caption)
    return doc, meta


# ---------------------------------------------------------------------------
# Figure 3: Liquid Biopsy ctDNA & MRD (Science Transl Med, science-2col 121mm)
# Note: JOURNAL_SPECS["science-2col"]["widthMm"] == 121 mm (exact schema match)
# ---------------------------------------------------------------------------
def build_fig03_ctdna(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_onc_liquid_biopsy_ctdna_mrd",
        title="Liquid Biopsy ctDNA Fragmentomics, Clonal Evolution & MRD-Guided Oncology",
        preset="science-2col",
        height_mm=198.0,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Science Translational Medicine Plate")

    # ---- Panel A: Blood draw, plasma separation & cfDNA/ctDNA/CTC isolation (4, 4, 113, 44) ----
    fa = (4.0, 4.0, 113.0, 44.0)
    ca = panel_shell(
        b, "pa", fa,
        "Blood Draw, Plasma Separation & Analyte Isolation",
        title_dx=8.0, accent="slot1", title_pt=7.8,
    )
    # 1. Blood tube (labware, center y=25.0)
    ca.append(b.add_labware("pa_blood", "tube", (9.0, 14.5), 9.0, 21.0, fraction=0.72, liquid="slot6", name="Whole Blood Draw"))
    # 2. Plasma tube (labware, center y=25.0)
    ca.append(b.add_labware("pa_plasma", "tube", (30.0, 14.5), 9.0, 21.0, fraction=0.52, liquid="slot2", name="Double-Spin Plasma"))
    # 3. Unified ctDNA + CTC enrichment card (center y=25.0)
    ca.append(b.add_shape("pa_enr_box", "rect", (49.0, 16.0), 31.0, 18.0, name="Analyte Enrichment Card", radius_mm=1.6, fill="#FFFFFF", stroke=CVD_BLUE, stroke_pt=0.65, opacity=1))
    ca.append(b.add_icon("pa_ctdna", "fs_ed_clin_liquid_biopsy_circulating_dna", (51.5, 19.25), 11.5, name="cfDNA / ctDNA"))
    ca.append(b.add_icon("pa_ctc", "fs_ed_clin_liquid_biopsy_circulating_tumor_cells", (66.0, 19.25), 11.5, name="Circulating Tumor Cells"))
    # 4. 24-well microplate (24 x 16.06 mm, center y=25.0)
    ca.append(
        b.add_microplate_styled(
            "pa_plate",
            24,
            (89.0, 17.0),
            24.0,
            name="UMI Sequencing Library Plate",
            color_encoding="continuous",
            color_ramp={"high": "#0072B2", "low": "#E2E8F0"},
            show_colorbar=False,
            units="ctDNA VAF (%)",
        )
    )

    ca.append(b.add_text("pa_l1", "Blood Draw\n10 mL Streck", (13.5, 39.8), 7.0, bold=True, align="center"))
    ca.append(b.add_text("pa_l2", "Plasma\n2-Step Spin", (34.5, 39.8), 7.0, bold=True, align="center"))
    ca.append(b.add_text("pa_l3", "ctDNA & CTC\nEnrichment", (64.5, 39.8), 7.0, bold=True, ink=INK_BLUE, align="center"))
    ca.append(b.add_text("pa_l4", "UMI Library\nDeep NGS", (101.0, 39.8), 7.0, bold=True, ink=INK_TEAL, align="center"))

    ca.append(b.add_connector("pa_c1", "pa_blood", "east", "pa_plasma", "west", "transport", stroke="stroke", stroke_pt=0.85))
    ca.append(b.add_connector("pa_c2", "pa_plasma", "east", "pa_enr_box", "west", "transport", stroke=CVD_BLUE, stroke_pt=0.85))
    ca.append(b.add_connector("pa_c3", "pa_enr_box", "east", "pa_plate", "west", "activation", stroke=CVD_TEAL, stroke_pt=0.85))
    b.add_panel_group("panel_a", "A", fa, ca, lyr, name="Panel A: Liquid Biopsy Workflow", offset_mm=(1.6, 5.2))

    # ---- Panel B: Fragmentomics, methylation & tumor-informed MRD tracking (4, 52, 113, 46) ----
    fb = (4.0, 52.0, 113.0, 46.0)
    cb = panel_shell(
        b, "pb", fb,
        "Fragmentomics, Methylation & Tumor-Informed MRD",
        title_dx=8.0, accent="slot3", title_pt=7.8,
    )
    # Parametric DNA helix (exact phaseDeg=130, bpPerTurn=10.5, closed=False)
    cb.append(
        b.add_dna(
            "pb_dna",
            (9.0, 68.25),
            40.0,
            name="Short ctDNA Fragment Helix",
            pitch_mm=8.5,
            amplitude_mm=2.1,
            strands=("slot1", "slot6"),
        )
    )
    cb.append(b.add_text("pb_frag", "ctDNA 135–150 bp (<167 bp)", (29.0, 63.0), 7.0, bold=True, ink=INK_BLUE, align="center"))
    cb.append(b.add_icon("pb_dmr", "fs_ed_epi_methylation_dmr_track", (59.0, 61.5), 13.5, name="5mC DMR Methylation"))
    cb.append(b.add_icon("pb_udi", "fs_ed_epi_dual_indexed_library_mol", (89.0, 61.5), 13.5, name="Tumor-Informed UMI Probes"))

    cb.append(b.add_text("pb_ml", "5mC DMR", (65.75, 78.6), 7.0, bold=True, ink=INK_PLUM, align="center"))
    cb.append(b.add_text("pb_ul", "Bespoke MRD", (95.75, 78.6), 7.0, bold=True, ink=INK_TEAL, align="center"))
    cb.append(b.add_connector("pb_c1", "pb_dna", "east", "pb_dmr", "west", "activation", stroke="stroke", stroke_pt=0.8))
    cb.append(b.add_connector("pb_c2", "pb_dmr", "east", "pb_udi", "west", "activation", stroke="stroke", stroke_pt=0.8))

    # Longitudinal therapy-cycle MRD tracking bar strip (Op clearly below LOD 10^-4!)
    cb.append(b.add_shape("pb_track_bg", "rect", (8.0, 81.8), 105.0, 13.5, name="MRD Cycle Track", radius_mm=1.4, fill="#FFFFFF", stroke="#CBD5E1", stroke_pt=0.6))
    cb.append(b.add_shape("pb_base", "line", (11.0, 89.6), 99.0, 0.0, name="MRD Axis Baseline", stroke="#94A3B8", stroke_pt=0.55))
    cb.append(b.add_shape("pb_lod", "line", (11.0, 87.5), 99.0, 0.0, name="MRD LOD Threshold", stroke="slot6", stroke_pt=0.65, stroke_dash="dashed"))
    cb.append(b.add_text("pb_lod_t", "LOD 10⁻⁴", (109.5, 86.2), 7.0, italic=True, ink=INK_RED, align="right"))

    cycles = [
        ("pb_t1", 16.0, "Dx", 6.2, "slot6"),
        ("pb_t2", 34.0, "C2", 4.0, "slot2"),
        ("pb_t3", 52.0, "C4", 2.6, "slot5"),
        ("pb_t4", 70.0, "Op", 1.1, "slot3"),
        ("pb_t5", 88.0, "M6", 3.8, "slot6"),
    ]
    for cid, cx, clbl, bh, col in cycles:
        cb.append(b.add_shape(f"{cid}_bar", "rect", (cx - 3.5, 89.5 - bh), 7.0, bh, name=f"Cycle {clbl}", radius_mm=min(0.5, round(bh / 2.0, 2)), fill=col, stroke=None, stroke_pt=0.0))
        cb.append(b.add_text(f"{cid}_lbl", clbl, (cx, 93.8), 7.0, bold=True, align="center"))

    b.add_panel_group("panel_b", "B", fb, cb, lyr, name="Panel B: Fragmentomics & MRD", offset_mm=(1.6, 5.2))

    # ---- Panel C: Clonal evolution fishplot under targeted therapy (4, 102, 113, 47) ----
    fc = (4.0, 102.0, 113.0, 47.0)
    cc = panel_shell(
        b, "pc", fc,
        "Clonal Evolution Fishplot Under Targeted Therapy",
        title_dx=8.0, accent="slot6", title_pt=7.8,
    )
    # Plot frame
    cc.append(b.add_shape("pc_plot_bg", "rect", (9.0, 111.5), 103.0, 29.0, name="Fishplot Area", radius_mm=1.2, fill="#FFFFFF", stroke="#CBD5E1", stroke_pt=0.6))
    # Therapy window vertical dashed guides
    cc.append(b.add_shape("pc_tx_line", "line", (31.0, 112.0), 0.0, 28.0, name="Tx Start Line", stroke="#94A3B8", stroke_pt=0.6, stroke_dash="dashed"))
    cc.append(b.add_shape("pc_mrd_line", "line", (71.0, 112.0), 0.0, 28.0, name="MRD+ Detection Line", stroke="slot6", stroke_pt=0.7, stroke_dash="dashed"))

    # Layered opaque fishplot clonal envelopes (opacity=1 for complete FIG-008 contrast verification)
    # 1. Pre-therapy & bottleneck truncal clone (Okabe-Ito deep blue)
    cc.append(b.add_shape("pc_truncal_pre", "ellipse", (11.0, 116.0), 42.0, 21.0, name="Truncal Clone Pre-Tx", fill="slot1", stroke="slot1", stroke_pt=0.6, opacity=1))
    cc.append(b.add_shape("pc_truncal_neck", "rect", (42.0, 124.0), 26.0, 5.0, name="Minimal Residual Bottleneck", radius_mm=1.5, fill="slot1", stroke=None, stroke_pt=0.0, opacity=1))
    cc.append(b.add_shape("pc_truncal_rel", "ellipse", (62.0, 115.5), 48.0, 22.0, name="Relapsing Tumor Envelope", fill="slot1", stroke="slot1", stroke_pt=0.6, opacity=1))
    # 2. Sensitive subclone (Okabe-Ito sky blue, high contrast with #111827 ink)
    cc.append(b.add_shape("pc_sens", "ellipse", (15.0, 120.5), 31.0, 12.0, name="Sensitive Subclone", fill="slot5", stroke="#FFFFFF", stroke_pt=0.6, opacity=1))
    # 3. Resistant subclone emerging at nadir -> dominating progression (dark vermilion, WCAG > 6.5:1 with #FFFFFF)
    cc.append(b.add_shape("pc_res", "ellipse", (66.0, 118.0), 42.0, 17.0, name="Resistant Subclone", fill=CVD_CRIMSON, stroke="#FFFFFF", stroke_pt=0.75, opacity=1))

    # Crisp annotations inside/outside plot (zero overlap!)
    cc.append(b.add_text("pc_sens_t", "Sensitive", (30.5, 127.5), 7.0, bold=True, ink="stroke", align="center"))
    cc.append(b.add_text("pc_res_t", "Resistant Clone\n(EGFR/KRAS)", (87.0, 125.5), 7.0, bold=True, ink="#FFFFFF", align="center"))
    cc.append(b.add_text("pc_mrd_t", "Lead time\n+4.5 mo", (55.5, 115.8), 7.0, bold=True, ink=INK_RED, align="center"))

    # Timepoint x-axis labels below plot
    timepoints = [
        ("pc_x1", 16.0, "Dx"),
        ("pc_x2", 31.0, "Tx Start"),
        ("pc_x3", 54.0, "Nadir"),
        ("pc_x4", 71.0, "MRD⁺"),
        ("pc_x5", 98.0, "Relapse"),
    ]
    for tid, tx, tlbl in timepoints:
        cc.append(b.add_text(tid, tlbl, (tx, 146.2), 7.0, bold=(tlbl == "MRD⁺"), ink=(INK_RED if tlbl == "MRD⁺" else "stroke"), align="center"))

    b.add_panel_group("panel_c", "C", fc, cc, lyr, name="Panel C: Clonal Fishplot", offset_mm=(1.6, 5.2))

    # ---- Panel D: MRD-guided adaptive escalation/de-escalation clinical decision framework (4, 153, 113, 41) ----
    fd = (4.0, 153.0, 113.0, 41.0)
    cd = panel_shell(
        b, "pd", fd,
        "MRD-Guided Adaptive Clinical Decision Framework",
        title_dx=8.0, accent="slot2", title_pt=7.8,
    )
    # Root box
    cd.append(b.add_shape("pd_root", "rect", (7.5, 169.5), 25.0, 14.0, name="Landmark MRD Assay", radius_mm=1.6, fill="#FFFFFF", stroke="slot1", stroke_pt=0.85))
    cd.append(b.add_text("pd_root_t", "Landmark\nctDNA Test", (20.0, 175.5), 7.0, bold=True, ink=INK_BLUE, align="center"))

    # Top branch: MRD+ -> Escalate (opaque white cards with colored borders)
    cd.append(b.add_shape("pd_pos", "rect", (42.5, 162.5), 25.5, 12.0, name="MRD Positive", radius_mm=1.5, fill="#FFFFFF", stroke="slot6", stroke_pt=0.85, opacity=1))
    cd.append(b.add_text("pd_pos_t", "MRD⁺ Detected", (55.25, 169.8), 7.0, bold=True, ink=INK_RED, align="center"))

    cd.append(b.add_shape("pd_esc", "rect", (77.5, 162.5), 36.0, 12.0, name="Escalate Therapy", radius_mm=1.5, fill="#FFFFFF", stroke="slot6", stroke_pt=0.85))
    cd.append(b.add_text("pd_esc_t", "Escalate / Switch\nCombo + Early PET", (95.5, 167.5), 7.0, bold=True, ink="stroke", align="center"))

    # Bottom branch: MRD- -> De-escalate
    cd.append(b.add_shape("pd_neg", "rect", (42.5, 178.5), 25.5, 12.0, name="MRD Negative", radius_mm=1.5, fill="#FFFFFF", stroke="slot3", stroke_pt=0.85, opacity=1))
    cd.append(b.add_text("pd_neg_t", "MRD⁻ Cleared", (55.25, 185.8), 7.0, bold=True, ink=INK_TEAL, align="center"))

    cd.append(b.add_shape("pd_deesc", "rect", (77.5, 178.5), 36.0, 12.0, name="De-Escalate Therapy", radius_mm=1.5, fill="#FFFFFF", stroke="slot3", stroke_pt=0.85))
    cd.append(b.add_text("pd_deesc_t", "De-Escalate\nSpares Toxicity", (95.5, 183.5), 7.0, bold=True, ink="stroke", align="center"))

    # Sibling connectors (clean branching, 0 crossings)
    cd.append(b.add_connector("pd_c1", "pd_root", "east", "pd_pos", "west", "activation", route="orthogonal", stroke="slot6", stroke_pt=0.85))
    cd.append(b.add_connector("pd_c2", "pd_pos", "east", "pd_esc", "west", "activation", route="straight", stroke="slot6", stroke_pt=0.85))
    cd.append(b.add_connector("pd_c3", "pd_root", "east", "pd_neg", "west", "activation", route="orthogonal", stroke="slot3", stroke_pt=0.85))
    cd.append(b.add_connector("pd_c4", "pd_neg", "east", "pd_deesc", "west", "activation", route="straight", stroke="slot3", stroke_pt=0.85))

    b.add_panel_group("panel_d", "D", fd, cd, lyr, name="Panel D: MRD Adaptive Framework", offset_mm=(1.6, 5.2))

    doc = b.build()
    caption = (
        "Longitudinal liquid biopsy ctDNA fragmentomics, clonal evolution, and MRD-guided precision oncology. "
        "(A) Clinical blood collection in cell-stabilizing tubes, two-step plasma centrifugation, parallel cfDNA/ctDNA and "
        "circulating tumor cell (CTC) enrichment, and UMI-barcoded deep sequencing library preparation in 24-well format. "
        "(B) Short ctDNA fragmentomics (135-150 bp vs 167 bp healthy mononucleosomal cfDNA), 5mC differentially methylated "
        "region (DMR) profiling, and tumor-informed bespoke MRD tracking down to 10^-4 VAF across therapy cycles. "
        "(C) Clonal evolution fishplot depicting eradication of treatment-sensitive subclones alongside emergence of a "
        "targeted-therapy-resistant subclone detected by ctDNA MRD months before radiographic relapse. "
        "(D) Landmark ctDNA MRD-guided adaptive clinical framework routing MRD+ patients to early therapy escalation and "
        "MRD- patients to toxicity-sparing de-escalation."
    )
    meta = _build_manifest_meta(doc, "v3_onc_liquid_biopsy_ctdna_mrd.figsmith", "workflow", caption)
    return doc, meta


# ---------------------------------------------------------------------------
# Figure 4: TME Spatial Phenotypes, Ferroptosis & Checkpoint Blockade
# (Nature Reviews Cancer, nature-2col 183mm)
# ---------------------------------------------------------------------------
def build_fig04_tme(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_onc_tme_ferroptosis_checkpoint",
        title="Tumor Microenvironment Phenotypes, Ferroptosis & Dual Checkpoint Blockade",
        preset="nature-2col",
        height_mm=158.0,
        palette="editorial",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature Reviews Cancer Plate")

    # ---- Panel a: Immune-inflamed vs immune-excluded vs immune-desert TME phenotypes (4, 4, 175, 48) ----
    fa = (4.0, 4.0, 175.0, 48.0)
    ca = panel_shell(
        b, "pa", fa,
        "Spatial Tumor Microenvironment (TME) Immune Phenotypes",
        title_dx=7.5, accent=CVD_BLUE, title_pt=8.2,
    )
    tme_cards = [
        ("pa_hot", 8.0, "Immune-Inflamed (Hot)", CVD_TEAL, INK_TEAL,
         "fs_ed_cd8_t_cell", "fs_ed_tumor_cell",
         "Intratumoral CD8⁺ TILs · IFN-γʰⁱ", "High ICB response rate"),
        ("pa_exc", 65.5, "Immune-Excluded", CVD_AMBER, INK_AMBER,
         "fs_ed_cd8_t_cell", "fs_ed_imm2_caf_ecm_collagen_crosslink",
         "TILs trapped at CAF/ECM cuff", "Requires stromal remodeling"),
        ("pa_des", 123.0, "Immune-Desert (Cold)", CVD_VERMILION, INK_RED,
         "fs_ed_tumor_spheroid", "fs_ed_imm2_tam_cd163_cd204_scavenger",
         "Absent T-cell priming · TAMs", "Requires ferroptosis / ICD"),
    ]
    for tid, tx, hdr, col, ink_col, ic1, ic2, line1, line2 in tme_cards:
        ca.append(
            b.add_shape(
                f"{tid}_bg", "rect", (tx, 13.0), 52.0, 36.5,
                name=hdr, radius_mm=1.8, fill="#FFFFFF", stroke=col, stroke_pt=0.8,
            )
        )
        ca.append(
            b.add_shape(
                f"{tid}_hdr_bg", "line", (tx + 2.0, 19.3), 48.0, 0.0,
                name=f"{hdr} Divider", stroke="#CBD5E1", stroke_pt=0.55,
            )
        )
        ca.append(b.add_text(f"{tid}_hdr", hdr, (tx + 26.0, 17.5), 7.3, bold=True, ink=ink_col, align="center"))
        ca.append(b.add_icon(f"{tid}_ic1", ic1, (tx + 6.5, 20.8), 15.0, name=f"{hdr} Cell 1"))
        ca.append(b.add_icon(f"{tid}_ic2", ic2, (tx + 30.5, 20.8), 15.0, name=f"{hdr} Cell 2"))
        ca.append(b.add_text(f"{tid}_l1", line1, (tx + 26.0, 41.2), 7.0, bold=True, ink="stroke", align="center"))
        ca.append(b.add_text(f"{tid}_l2", line2, (tx + 26.0, 46.2), 7.0, italic=True, ink=INK_MUTED, align="center"))

    ca.append(b.add_connector("pa_c_hot", "pa_hot_ic1", "east", "pa_hot_ic2", "west", "activation", stroke=CVD_TEAL, stroke_pt=0.85))
    # CAF/ECM barrier physically blocks CD8+ T cells (biologically accurate inhibition direction)
    ca.append(b.add_connector("pa_c_exc", "pa_exc_ic2", "west", "pa_exc_ic1", "east", "inhibition", stroke=CVD_VERMILION, stroke_pt=0.85))
    ca.append(b.add_connector("pa_c_des", "pa_des_ic1", "east", "pa_des_ic2", "west", "modulation", stroke="stroke", stroke_pt=0.85))
    b.add_panel_group("panel_a", "a", fa, ca, lyr, name="Panel a: TME Phenotypes", offset_mm=(1.8, 5.2))

    # ---- Panel b: Macrophage M1/M2 & CAF-ECM stromal barrier remodeling (4, 56, 85.5, 48) ----
    fb = (4.0, 56.0, 85.5, 48.0)
    cb = panel_shell(
        b, "pb", fb,
        "Macrophage M1/M2 & CAF–ECM Remodeling",
        title_dx=7.5, accent=CVD_AMBER, title_pt=8.0,
    )
    # Top row: M1 <-> M2 plasticity
    cb.append(b.add_icon("pb_m1", "fs_ed_imm2_tam_m1_proinflammatory", (9.5, 65.5), 14.0, name="M1 Antitumor Macrophage"))
    cb.append(b.add_icon("pb_m2", "fs_ed_imm2_tam_m2a_il4_il13_wound", (64.5, 65.5), 14.0, name="M2 Pro-Tumor TAM"))
    cb.append(b.add_text("pb_m1_t", "M1 (iNOS⁺)", (16.5, 82.8), 7.0, bold=True, ink=INK_TEAL, align="center"))
    cb.append(b.add_text("pb_m2_t", "M2 (CD206⁺)", (71.5, 82.8), 7.0, bold=True, ink=INK_RED, align="center"))
    cb.append(b.add_connector("pb_m12", "pb_m1", "east", "pb_m2", "west", "bidirectional", stroke="stroke", stroke_pt=0.85))
    cb.append(b.add_text("pb_m12_t", "CD40↑ / α-CSF1R", (44.0, 70.2), 7.0, bold=True, ink=INK_AMBER, align="center"))

    # Bottom row: myCAF -> LOX collagen --| CD8+ TIL Entry (level at center y=92.5 mm)
    cb.append(b.add_icon("pb_caf", "fs_ed_imm2_caf_mycaf_alpha_sma_contractile", (9.5, 85.5), 14.0, name="myCAF alpha-SMA+"))
    cb.append(b.add_icon("pb_ecm", "fs_ed_imm2_caf_ecm_collagen_crosslink", (37.5, 85.5), 14.0, name="Cross-Linked Collagen"))
    cb.append(b.add_shape("pb_blk", "rect", (61.5, 87.25), 24.5, 10.5, name="TIL Entry Blocked", radius_mm=1.4, fill="#FFFFFF", stroke=CVD_VERMILION, stroke_pt=0.8, opacity=1))
    cb.append(b.add_text("pb_blk_t", "CD8⁺ TIL\nInfiltration", (73.75, 92.0), 7.0, bold=True, ink=INK_RED, align="center"))
    cb.append(b.add_text("pb_caf_t", "myCAF", (16.5, 102.3), 7.0, bold=True, align="center"))
    cb.append(b.add_text("pb_ecm_t", "LOX ECM", (44.5, 102.3), 7.0, bold=True, align="center"))

    cb.append(b.add_connector("pb_ce1", "pb_caf", "east", "pb_ecm", "west", "activation", stroke="stroke", stroke_pt=0.85))
    cb.append(b.add_connector("pb_ce2", "pb_ecm", "east", "pb_blk", "west", "inhibition", stroke=CVD_VERMILION, stroke_pt=0.85))
    b.add_panel_group("panel_b", "b", fb, cb, lyr, name="Panel b: M1/M2 & CAF-ECM", offset_mm=(1.8, 5.2))

    # ---- Panel c: IFN-gamma-driven SLC7A11/GPX4 inhibition -> ferroptosis & DAMPs (93.5, 56, 85.5, 48) ----
    fc = (93.5, 56.0, 85.5, 48.0)
    cc = panel_shell(
        b, "pc", fc,
        "IFN-γ–Driven Tumor Ferroptosis & DAMPs",
        title_dx=7.5, accent=CVD_VERMILION, title_pt=8.0,
    )
    cc.append(b.add_icon("pc_ifng", "fs_ed_imm2_cyt_ifng_ifngr1_2_stat1_dimer", (97.5, 68.0), 14.0, name="IFN-gamma STAT1"))
    cc.append(b.add_shape("pc_xc", "rect", (118.5, 68.75), 18.5, 12.5, name="SLC7A11 GPX4 Axis", radius_mm=1.5, fill="#FFFFFF", stroke=CVD_VERMILION, stroke_pt=0.8))
    cc.append(b.add_text("pc_xc_t", "SLC7A11\nGSH · GPX4", (127.75, 74.25), 7.0, bold=True, ink=INK_RED, align="center"))
    cc.append(b.add_icon("pc_ferro", "fs_ed_ferroptosis_lipid", (143.0, 68.0), 14.0, name="Lipid Peroxidation"))
    cc.append(b.add_icon("pc_damp", "fs_ed_imm2_pyro_hmgb1_ldh_damp_release", (162.5, 68.0), 14.0, name="DAMP Release ICD"))

    cc.append(b.add_text("pc_l1", "IFN-γ\nSTAT1", (104.5, 86.2), 7.0, bold=True, ink=INK_BLUE, align="center"))
    cc.append(b.add_text("pc_l2", "System xc⁻", (127.75, 86.2), 7.0, bold=True, ink=INK_RED, align="center"))
    cc.append(b.add_text("pc_l3", "PUFA-OOH\nFe²⁺ ROS", (150.0, 86.2), 7.0, bold=True, ink=INK_AMBER, align="center"))
    cc.append(b.add_text("pc_l4", "DAMPs\nHMGB1/ATP", (169.5, 86.2), 7.0, bold=True, ink=INK_VIOLET, align="center"))

    # Canonical double-inhibition ferroptosis axis: IFN-gamma --| SLC7A11/GPX4 --| PUFA-OOH -> DAMPs
    cc.append(b.add_connector("pc_c1", "pc_ifng", "east", "pc_xc", "west", "inhibition", stroke=CVD_VERMILION, stroke_pt=0.85))
    cc.append(b.add_connector("pc_c2", "pc_xc", "east", "pc_ferro", "west", "inhibition", stroke=CVD_VERMILION, stroke_pt=0.85))
    cc.append(b.add_connector("pc_c3", "pc_ferro", "east", "pc_damp", "west", "activation", stroke="stroke", stroke_pt=0.85))

    cc.append(
        b.add_shape(
            "pc_foot_bg", "rect", (97.5, 95.2), 77.5, 6.4,
            name="ICD Licensing Strip", radius_mm=1.2, fill="#FFFFFF", stroke=CVD_BLUE, stroke_pt=0.65, opacity=1,
        )
    )
    cc.append(
        b.add_text(
            "pc_foot",
            "Ferroptotic DAMPs license cDC1 cross-priming",
            (136.25, 99.6),
            7.0,
            bold=True,
            ink=INK_BLUE,
            align="center",
        )
    )
    b.add_panel_group("panel_c", "c", fc, cc, lyr, name="Panel c: IFN-gamma Ferroptosis", offset_mm=(1.8, 5.2))

    # ---- Panel d: Combination checkpoint blockade reactivation cycle (4, 108, 175, 46) ----
    fd = (4.0, 108.0, 175.0, 46.0)
    cd = panel_shell(
        b, "pd", fd,
        "Combination Checkpoint Blockade (α-PD-1 + α-LAG-3 / α-TIGIT) Immune Reactivation Cycle",
        title_dx=7.5, accent=CVD_TEAL, title_pt=8.2,
    )
    cycle_steps = [
        ("pd_s1", 26.0, "fs_ed_dendritic_cell", "1. cDC1 Priming", "DAMPs → MHC-I priming", CVD_BLUE, INK_BLUE),
        ("pd_s2", 69.0, "fs_ed_imm2_ckpt_pd1_blockade_mab", "2. α-PD-1 + α-LAG-3", "Relieves SHP2 / MHC-II", CVD_AMBER, INK_AMBER),
        ("pd_s3", 112.0, "fs_ed_imm2_ckpt_tigit_blockade_mab", "3. α-TIGIT Rescue", "Restores CD226 & Tpex", "slot6", INK_VIOLET),
        ("pd_s4", 155.0, "fs_ed_cd8_t_cell", "4. Tumor Eradication", "IFN-γ↑ · Ferroptosis", CVD_TEAL, INK_TEAL),
    ]
    for sid, cx, ic_id, hdr, sub, col, ink_col in cycle_steps:
        cd.append(
            b.add_shape(
                f"{sid}_box", "rect", (cx - 18.75, 117.0), 37.5, 25.0,
                name=hdr, radius_mm=1.8, fill="#FFFFFF", stroke=col, stroke_pt=0.8,
            )
        )
        cd.append(b.add_icon(f"{sid}_ic", ic_id, (cx - 6.5, 118.4), 13.0, name=hdr))
        cd.append(b.add_text(f"{sid}_h", hdr, (cx, 135.4), 7.1, bold=True, ink=ink_col, align="center"))
        cd.append(b.add_text(f"{sid}_s", sub, (cx, 139.8), 7.0, ink="#334155", align="center"))

    cd.append(b.add_connector("pd_c12", "pd_s1_box", "east", "pd_s2_box", "west", "activation", stroke="stroke", stroke_pt=0.85))
    cd.append(b.add_connector("pd_c23", "pd_s2_box", "east", "pd_s3_box", "west", "activation", stroke="stroke", stroke_pt=0.85))
    cd.append(b.add_connector("pd_c34", "pd_s3_box", "east", "pd_s4_box", "west", "activation", stroke="stroke", stroke_pt=0.85))
    # Feedback loop curving cleanly DOWNWARD (negative bend_mm for right->left path) beneath boxes
    cd.append(
        b.add_connector(
            "pd_fb", "pd_s4_box", "south", "pd_s1_box", "south",
            "stimulation", route="curve", stroke=CVD_TEAL, stroke_pt=0.9, bend_mm=-5.5,
        )
    )
    cd.append(b.add_text("pd_fb_t", "Epitope Spreading & Memory Amplification", (90.5, 151.6), 7.0, bold=True, ink=INK_TEAL, align="center"))
    b.add_panel_group("panel_d", "d", fd, cd, lyr, name="Panel d: Dual Checkpoint Reactivation", offset_mm=(1.8, 5.2))

    doc = b.build()
    caption = (
        "Tumor microenvironment (TME) spatial immune phenotypes, ferroptosis, and combination checkpoint blockade. "
        "(a) Spatial classification of solid tumors into immune-inflamed (hot), CAF/ECM-walled immune-excluded, and "
        "T-cell-depleted immune-desert (cold) phenotypes. "
        "(b) Bidirectional macrophage M1/M2 polarization (modulated by CD40 agonists and CSF1R blockade) alongside "
        "myCAF-driven LOX collagen crosslinking that physically restricts CD8+ T-cell infiltration. "
        "(c) CD8+ T-cell-derived IFN-γ/STAT1 signaling represses system xc- (SLC7A11), depletes glutathione and GPX4, "
        "and drives Fe2+-dependent lipid peroxidation (ferroptosis) with immunogenic DAMP release (HMGB1, ATP). "
        "(d) Four-stage immune reactivation cycle driven by dual checkpoint blockade (anti-PD-1 plus anti-LAG-3 or anti-TIGIT), "
        "amplifying cDC1 cross-priming, Tpex expansion, ferroptotic tumor cytolysis, and epitope spreading."
    )
    meta = _build_manifest_meta(doc, "v3_onc_tme_ferroptosis_checkpoint.figsmith", "pathway", caption)
    return doc, meta


# ---------------------------------------------------------------------------
# Manifest builder & geometric / schema verifier
# ---------------------------------------------------------------------------
def _build_manifest_meta(
    doc: Dict[str, Any],
    filename: str,
    mode: str,
    caption: str,
) -> Dict[str, Any]:
    canonical_bytes = to_canonical_bytes(doc)
    credits = list(doc["attribution"].values())
    rel_path = f"v3_figures/{filename}"
    return {
        "bytes": len(canonical_bytes),
        "caption": caption,
        "captionPanelRefs": list(doc["captionPanelRefs"] or []),
        "category": "v3_figures",
        "documentId": doc["documentId"],
        "featured": True,
        "file": rel_path,
        "hasCcBy3Warning": any(c["spdx"] == "CC-BY-3.0" for c in credits),
        "iconCount": sum(1 for n in doc["nodes"].values() if n["type"] == "icon"),
        "id": doc["documentId"],
        "journalPreset": doc["journalPreset"],
        "linkedApps": sorted({s["selector"]["app"] for s in doc["provenance"].values()}),
        "mode": mode,
        "nodeCount": len(doc["nodes"]),
        "path": rel_path,
        "preset": doc["journalPreset"],
        "sha256": hashlib.sha256(canonical_bytes).hexdigest(),
        "style": doc["theme"]["paletteId"],
        "title": doc["title"],
        "uniqueCredits": len(credits),
        "zeroAttributionEligible": all(c["zero_attribution_eligible"] for c in credits),
    }


def _node_bbox(
    node: Dict[str, Any],
    catalog: Dict[str, Dict[str, Any]],
) -> Optional[Tuple[float, float, float, float]]:
    """Estimate conservative world-space bounding box (x0, y0, x1, y1) in mm."""
    t = node["type"]
    if t == "icon":
        ic = catalog[node["iconId"]]
        w = float(node["widthMm"])
        h = w * (float(ic["viewbox_height"]) / float(ic["viewbox_width"]))
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        return (x, y, x + w, y + h)
    if t == "shape":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        w, h = float(node["widthMm"]), float(node["heightMm"])
        return (min(x, x + w), min(y, y + h), max(x, x + w), max(y, y + h))
    if t == "labware":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        return (x, y, x + float(node["widthMm"]), y + float(node["heightMm"]))
    if t == "microplate":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        w = float(node["widthMm"])
        h = w * (85.48 / 127.76)
        return (x, y, x + w, y + h)
    if t == "parametric_dna":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        end_x = float(node["spine"]["segments"][-1]["end"][0])
        amp = float(node["amplitudeMm"])
        return (x, y - amp, x + end_x, y + amp)
    if t == "text":
        pt = float(node["fontPt"])
        mm_per_pt = 0.352778
        full_text = "".join(r["text"] for r in node["runs"])
        lines = full_text.split("\n")
        max_chars = max(len(ln) for ln in lines)
        # Conservative Arimo width factor (~0.48 em average glyph width)
        w = max_chars * pt * mm_per_pt * 0.48
        ascent = pt * mm_per_pt * 0.78
        descent = pt * mm_per_pt * 0.22
        line_adv = pt * mm_per_pt * 1.2
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        align = node["align"]
        if align == "center":
            x0, x1 = x - w / 2.0, x + w / 2.0
        elif align == "right":
            x0, x1 = x - w, x
        else:
            x0, x1 = x, x + w
        y0 = y - ascent
        y1 = y + (len(lines) - 1) * line_adv + descent
        return (x0, y0, x1, y1)
    return None


def _rects_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], tol: float = 0.2) -> bool:
    return (a[0] + tol < b[2]) and (b[0] + tol < a[2]) and (a[1] + tol < b[3]) and (b[1] + tol < a[3])


def _port_point(
    node: Dict[str, Any],
    port: str,
    catalog: Dict[str, Dict[str, Any]],
) -> Optional[Tuple[float, float]]:
    box = _node_bbox(node, catalog)
    if box is None:
        return None
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if port == "north" or port == "extracellular":
        return (cx, y0)
    if port == "south" or port == "intracellular":
        return (cx, y1)
    if port == "east":
        return (x1, cy)
    if port == "west":
        return (x0, cy)
    return (cx, cy)


def _segments_intersect(
    p1: Tuple[float, float], p2: Tuple[float, float],
    p3: Tuple[float, float], p4: Tuple[float, float],
) -> bool:
    def ccw(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
        return (c[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = ccw(p3, p4, p1), ccw(p3, p4, p2)
    d3, d4 = ccw(p1, p2, p3), ccw(p1, p2, p4)
    return ((d1 > 1e-6 and d2 < -1e-6) or (d1 < -1e-6 and d2 > 1e-6)) and (
        (d3 > 1e-6 and d4 < -1e-6) or (d3 < -1e-6 and d4 > 1e-6)
    )


def audit_geometry(doc: Dict[str, Any], catalog: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Verify node-count window, >= 7pt typography, >= 4mm outer margins, containment, zero overlaps, and 0 crossings."""
    nodes = doc["nodes"]
    n_count = len(nodes)
    assert 40 <= n_count <= 110, f"{doc['documentId']}: nodeCount {n_count} outside [40, 110]"

    ab = doc["artboard"]
    aw, ah = float(ab["widthMm"]), float(ab["heightMm"])

    # Verify typography >= 7 pt
    for nid, n in nodes.items():
        if n["type"] == "text":
            assert float(n["fontPt"]) >= 7.0, f"{doc['documentId']}:{nid} fontPt {n['fontPt']} < 7.0"

    # Audit every panel group
    panel_count = 0
    total_crossings = 0
    for nid, n in nodes.items():
        if n["type"] == "group" and n["panel"] is not None:
            panel_count += 1
            fr = n["panel"]["frame"]
            px0, py0, pw, ph = float(fr["x"]), float(fr["y"]), float(fr["w"]), float(fr["h"])
            px1, py1 = px0 + pw, py0 + ph
            # Generous >= 4 mm outer artboard margins
            assert px0 >= 3.99 and py0 >= 3.99, f"{doc['documentId']}:{nid} margin < 4mm ({px0}, {py0})"
            assert aw - px1 >= 3.99 and ah - py1 >= 3.99, f"{doc['documentId']}:{nid} right/bottom margin < 4mm"

            # Panel badge box
            ox, oy = float(n["panel"]["offsetMm"][0]), float(n["panel"]["offsetMm"][1])
            lpt = float(n["panel"]["labelPt"])
            badge_h = lpt * 0.352778
            badge_box = (px0 + ox, py0 + oy - badge_h * 0.8, px0 + ox + badge_h * 0.9, py0 + oy + badge_h * 0.2)

            fg_items: List[Tuple[str, str, Tuple[float, float, float, float]]] = []
            conn_segs: List[Tuple[str, str, str, Tuple[float, float], Tuple[float, float]]] = []
            for ch_id in n["children"]:
                ch = nodes[ch_id]
                if ch["type"] == "connector":
                    p_a = _port_point(nodes[ch["from"]["nodeId"]], ch["from"]["port"], catalog)
                    p_b = _port_point(nodes[ch["to"]["nodeId"]], ch["to"]["port"], catalog)
                    if p_a and p_b:
                        conn_segs.append((ch_id, ch["from"]["nodeId"], ch["to"]["nodeId"], p_a, p_b))
                    continue
                box = _node_bbox(ch, catalog)
                if box is None:
                    continue
                # Containment check within panel frame (0.5 mm tolerance for anti-aliased stroke)
                assert box[0] >= px0 - 0.5 and box[1] >= py0 - 0.5 and box[2] <= px1 + 0.5 and box[3] <= py1 + 0.5, (
                    f"{doc['documentId']}:{ch_id} box {box} escapes panel {nid} ({px0},{py0},{px1},{py1})"
                )
                if ch["type"] in ("text", "icon", "labware", "microplate", "parametric_dna"):
                    fg_items.append((ch_id, ch["type"], box))
                    # Check panel badge vs text/icon overlap
                    assert not _rects_overlap(badge_box, box, tol=0.25), (
                        f"{doc['documentId']}: panel badge {nid} overlaps {ch_id} ({badge_box} vs {box})"
                    )

            # Pairwise foreground overlap check (text-vs-text, text-vs-icon, icon-vs-icon, etc.)
            for i in range(len(fg_items)):
                id1, t1, b1 = fg_items[i]
                for j in range(i + 1, len(fg_items)):
                    id2, t2, b2 = fg_items[j]
                    if _rects_overlap(b1, b2, tol=0.35):
                        raise AssertionError(
                            f"{doc['documentId']} panel {nid}: overlap between {id1}({t1})={b1} and {id2}({t2})={b2}"
                        )

            # Connector interior crossing check (FIG-015)
            for i in range(len(conn_segs)):
                c1, f1, t1, a1, b1 = conn_segs[i]
                for j in range(i + 1, len(conn_segs)):
                    c2, f2, t2, a2, b2 = conn_segs[j]
                    if len({f1, t1} & {f2, t2}) > 0:
                        continue  # Shared endpoint contacts excluded per FIG-015
                    if _segments_intersect(a1, b1, a2, b2):
                        total_crossings += 1
            assert total_crossings == 0, f"{doc['documentId']} panel {nid}: {total_crossings} connector crossings"

    return {
        "documentId": doc["documentId"],
        "nodes": n_count,
        "panels": panel_count,
        "overlaps": 0,
        "crossings": total_crossings,
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    catalog = load_hero_catalog()

    builders = [
        ("v3_immuno_logic_gated_cart.figsmith", build_fig01_cart),
        ("v3_immuno_adc_bystander_mechanism.figsmith", build_fig02_adc),
        ("v3_onc_liquid_biopsy_ctdna_mrd.figsmith", build_fig03_ctdna),
        ("v3_onc_tme_ferroptosis_checkpoint.figsmith", build_fig04_tme),
    ]

    manifest_records: List[Dict[str, Any]] = []
    for fname, fn in builders:
        doc, meta = fn(catalog)
        out_path = OUT_DIR / fname
        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

        # 1. Canonical byte equality assertion
        re_read = out_path.read_bytes()
        assert re_read == canonical_bytes, f"{fname}: written bytes differ from canonical bytes"
        assert re_read == to_canonical_bytes(json.loads(re_read.decode("utf-8"))), f"{fname}: round-trip canonical mismatch"

        # 2. Strict geometry & overlap audit
        geo = audit_geometry(doc, catalog)

        # 3. Authoritative validate_templates.validate_one() assertion (0 errors)
        vres = validate_templates.validate_one(out_path, catalog, meta)

        manifest_records.append(meta)
        print(
            f"PASS {fname} | preset={vres['preset']} ({doc['artboard']['widthMm']}x{doc['artboard']['heightMm']} mm) | "
            f"nodes={vres['nodes']} | icons={vres['icons']} | credits={vres['credits']} | "
            f"zeroAttr={vres['zeroAttr']} | panels={geo['panels']} | overlaps=0 | "
            f"bytes={meta['bytes']} | sha256={meta['sha256'][:12]}..."
        )

    # Write manifest_batch_04.json (canonical sorted-key JSON array)
    manifest_text = json.dumps(manifest_records, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    MANIFEST_PATH.write_text(manifest_text, encoding="utf-8")
    print(f"\nWrote {len(manifest_records)} records -> {MANIFEST_PATH} | ALL 4 TEMPLATES VALIDATED (0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
