#!/usr/bin/env python3
"""Generate FigSmith V3 Publication Figure Batch 08:
Virology, Pandemic Preparedness, Innate Immunity & Gut Microbiome.

Outputs 4 complete, canonical, publication-grade `.figsmith` templates and a
manifest array inside `corpus/templates/v3_figures/`:
  1. v3_viro_enveloped_entry_replication.figsmith  (nature-2col, 183 x 154 mm, panels a-d)
  2. v3_viro_mosaic_nanoparticle_vaccine.figsmith  (science-2col, 121 x 197 mm, panels A-D)
  3. v3_microbiome_gut_brain_immune_axis.figsmith  (cell-2col, 174 x 154 mm, panels A-D)
  4. v3_micro_amr_phage_therapy_cycle.figsmith     (nature-2col, 183 x 154 mm, panels a-d)

Every icon is queried dynamically from `corpus/packs/pack-core-hero.fspack`,
every credit carries exact `sha256_raw`, `sha256_norm`, and `spdx`, and all 4
files are validated via `validate_templates.validate_one(...)` + strict
geometric/typographic/crossing/caption assertions before exiting.
"""
from __future__ import annotations

import hashlib
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_templates import (  # noqa: E402
    JOURNAL_SPECS,
    PALETTES,
    TEMPLATES_DIR,
    SceneBuilder,
    load_hero_catalog,
    to_canonical_bytes,
)
from validate_templates import (  # noqa: E402
    parse_no_duplicate_keys,
    validate_one,
)

OUT_DIR = TEMPLATES_DIR / "v3_figures"


class V3SceneBuilder(SceneBuilder):
    """Canonical FigSmith V1/V2 scene builder with optional editorial node attributes."""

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
    ) -> str:
        nid_out = super().add_shape(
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
            self.nodes[nid_out]["strokeDash"] = stroke_dash
        return nid_out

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
        nid_out = super().add_connector(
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
            self.nodes[nid_out]["bendMm"] = bend_mm
        if badge is not None:
            self.nodes[nid_out]["badge"] = badge
        return nid_out

    def add_text_runs(
        self,
        nid: str,
        runs: List[Dict[str, Any]],
        origin_mm: Tuple[float, float],
        font_pt: float = 7.0,
        layer_id: Optional[str] = None,
        align: str = "left",
        name: Optional[str] = None,
    ) -> str:
        plain = "".join(r["text"] for r in runs)
        nid_out = self.add_text(
            nid=nid,
            text=plain,
            origin_mm=origin_mm,
            font_pt=font_pt,
            layer_id=layer_id,
            align=align,
        )
        if name:
            self.nodes[nid_out]["name"] = name
        self.nodes[nid_out]["runs"] = [
            {
                "text": r["text"],
                "bold": bool(r.get("bold", False)),
                "italic": bool(r.get("italic", False)),
                "baseline": r.get("baseline", "normal"),
                "ink": r.get("ink", "#0F172A"),
            }
            for r in runs
        ]
        return nid_out

    def add_panel_group(
        self,
        gid: str,
        letter: str,
        frame: Tuple[float, float, float, float],
        children: List[str],
        layer_id: str,
        name: Optional[str] = None,
        offset_mm: Tuple[float, float] = (1.8, 5.4),
    ) -> str:
        nid_out = super().add_panel_group(
            gid=gid,
            letter=letter,
            frame=frame,
            children=children,
            layer_id=layer_id,
            name=name,
        )
        self.nodes[nid_out]["panel"]["offsetMm"] = [offset_mm[0], offset_mm[1]]
        return nid_out


def require_icon(cat: Dict[str, Dict[str, Any]], icon_id: str, need_membrane: bool = False) -> str:
    """Dynamically verify an icon exists in pack-core-hero.fspack (and has membrane_mid if docking)."""
    assert icon_id in cat, f"Required icon '{icon_id}' not found in pack-core-hero.fspack"
    if need_membrane:
        ports = {p["name"] for p in cat[icon_id].get("anchor_ports", [])}
        assert "membrane_mid" in ports, f"Icon '{icon_id}' lacks required 'membrane_mid' port"
    return icon_id


def add_header(
    b: V3SceneBuilder,
    lyr: str,
    title: str,
    subtitle: str,
    width_mm: float,
    margin: float = 4.5,
) -> None:
    """Add a clean editorial header band within artboard margins."""
    b.add_shape(
        "hdr_bg",
        "rect",
        (margin, 4.5),
        round(width_mm - 2 * margin, 3),
        9.5,
        layer_id=lyr,
        name="Header Band",
        radius_mm=1.5,
        fill="#F8FAFC",
        stroke="#CBD5E1",
        stroke_pt=0.6,
    )
    b.add_text("hdr_title", title, (margin + 2.5, 9.0), 8.5, layer_id=lyr, bold=True, ink="#0F172A")
    b.add_text("hdr_sub", subtitle, (margin + 2.5, 12.6), 7.0, layer_id=lyr, italic=True, ink="#334155")


def add_panel_frame(
    b: V3SceneBuilder,
    prefix: str,
    frame: Tuple[float, float, float, float],
    title: str,
    title_dx: float = 6.5,
    title_dy: float = 5.4,
    accent: str = "slot1",
) -> List[str]:
    """Create a crisp bordered panel background, accent rule, and panel title inside the frame."""
    x, y, w, h = frame
    bg = b.add_shape(
        f"{prefix}_bg",
        "rect",
        (x, y),
        w,
        h,
        name=f"Panel {prefix.upper()} Frame",
        radius_mm=1.5,
        fill=None,
        stroke="#CBD5E1",
        stroke_pt=0.65,
    )
    bar = b.add_shape(
        f"{prefix}_hdr_rule",
        "rect",
        (x + 1.5, y + 7.2),
        round(w - 3.0, 3),
        0.55,
        name=f"Panel {prefix.upper()} Header Rule",
        radius_mm=0.25,
        fill=accent,
        stroke=None,
        opacity=0.85,
    )
    ttl = b.add_text(
        f"{prefix}_title",
        title,
        (round(x + title_dx, 3), round(y + title_dy, 3)),
        7.5,
        bold=True,
        ink="#0F172A",
    )
    return [bg, bar, ttl]


# =============================================================================
# FIGURE 1: Enveloped RNA Virus Lifecycle, Innate Sensing & Antiviral Blockade
# Preset: nature-2col (183 x 154 mm, lowercase panels a, b, c, d)
# =============================================================================
def build_fig_01(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_viro_enveloped_entry_replication",
        title="Enveloped RNA Virus Entry, DMV Replication, Innate Sensing & Antiviral Blockade",
        preset="nature-2col",
        height_mm=154.0,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature Microbiology Plate")
    add_header(
        b,
        lyr,
        "Enveloped RNA Virus Lifecycle, Innate Nucleic-Acid Sensing & Antiviral Blockade",
        "Nature Microbiology 2-col plate: receptor fusion, DMV RdRp factory, PRR-IFN signaling & therapeutic checkpoints",
        183.0,
    )

    # Panel a: Receptor attachment, proteolytic activation & Class I membrane fusion
    fa = (4.5, 16.5, 85.0, 64.0)
    pa: List[str] = add_panel_frame(b, "a", fa, "Entry, Proteolytic Priming & Class I Fusion", accent="slot1")
    pa.append(
        b.add_shape(
            "a_cyto_zone",
            "rect",
            (6.0, 52.0),
            82.0,
            27.0,
            name="Cytosol Zone",
            radius_mm=1.0,
            fill="#F8FAFC",
            stroke=None,
            opacity=1,
        )
    )
    # Membrane spanning x=8.0..61.0 at y=52.0 (span=53.0), stopping cleanly before a_fusion
    # Docked receptors: t=0.28 -> c=14.84 (x=22.84), t=0.76 -> c=40.28 (x=48.28)
    pa.append(
        b.add_icon(
            "a_virion",
            require_icon(cat, "fs_ed_mic2_coronavirus_spike_virion"),
            (15.5, 25.5),
            13.5,
            name="Enveloped Virion (Spike Trimer)",
        )
    )
    pa.append(
        b.add_icon(
            "a_rec_ace2",
            require_icon(cat, "niaid_945", need_membrane=True),
            (17.8, 47.0),
            10.0,
            name="ACE2 Entry Receptor",
        )
    )
    pa.append(
        b.add_icon(
            "a_rec_tmprss2",
            require_icon(cat, "niaid_651", need_membrane=True),
            (43.3, 47.0),
            10.0,
            name="TMPRSS2 Serine Protease",
        )
    )
    pa.append(
        b.add_icon(
            "a_fusion",
            require_icon(cat, "fs_ed_mic2_viral_class_i_fusion_coil"),
            (68.5, 45.0),
            14.0,
            name="Class I Six-Helix Fusion Pore",
        )
    )
    pa.append(
        b.add_membrane(
            "a_pm",
            (8.0, 52.0),
            53.0,
            curve_y=0.0,
            name="Host Plasma Membrane Bilayer",
            docks=[
                {"gapMm": 9.0, "iconId": "a_rec_ace2", "side": "left", "t": 0.28},
                {"gapMm": 9.0, "iconId": "a_rec_tmprss2", "side": "left", "t": 0.76},
            ],
            head="slot1",
            tail="slot2",
            thickness_mm=3.4,
            head_radius_mm=0.5,
            spacing_mm=1.3,
        )
    )
    pa.append(b.add_connector("a_c1", "a_virion", "south", "a_rec_ace2", "north", "activation", "straight", "slot1", 0.85, badge="RBD"))
    pa.append(b.add_connector("a_c2", "a_rec_ace2", "north", "a_rec_tmprss2", "north", "activation", "curve", "slot2", 0.85, bend_mm=-6.0, badge="S2'"))
    pa.append(b.add_connector("a_c3", "a_rec_tmprss2", "north", "a_fusion", "north", "activation", "curve", "slot3", 0.85, bend_mm=-6.0, badge="6-HB"))
    pa.append(b.add_text("a_lbl_ext", "Extracellular", (67.5, 29.0), 7.0, italic=True, ink="#475569"))
    pa.append(b.add_text("a_lbl_vir", "Trimeric Spike", (31.5, 31.5), 7.0, bold=True, ink="#0F172A"))
    pa.append(b.add_text("a_lbl_s2", "S2' prime", (36.0, 38.4), 7.0, italic=True, align="center", ink="#334155"))
    pa.append(b.add_text("a_lbl_6hb", "6-HB", (61.5, 38.4), 7.0, italic=True, align="center", ink="#334155"))
    pa.append(b.add_text("a_lbl_ace2", "ACE2", (22.8, 62.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pa.append(b.add_text("a_lbl_tmp", "TMPRSS2", (48.3, 62.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pa.append(b.add_text("a_lbl_fus", "Fusion Pore", (75.5, 62.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pa.append(b.add_text("a_lbl_cyto", "Cytosol: +ssRNA genome uncoating", (47.0, 75.5), 7.0, italic=True, align="center", ink="#334155"))
    b.add_panel_group("panel_a", "a", fa, pa, lyr, name="Panel a: Viral Entry & Fusion")

    # Panel b: Double-membrane vesicle (DMV) replication organelle & viral RdRp
    fb = (93.5, 16.5, 85.0, 64.0)
    pb: List[str] = add_panel_frame(b, "b", fb, "DMV Replication Organelle & Viral RdRp", accent="slot2")
    pb.append(
        b.add_shape(
            "b_er_zone",
            "rect",
            (96.5, 27.5),
            79.0,
            34.0,
            name="ER-Derived Replication Zone",
            radius_mm=2.5,
            fill="#F8FAFC",
            stroke="slot2",
            stroke_pt=0.75,
            stroke_dash="dashed",
        )
    )
    pb.append(
        b.add_icon(
            "b_dmv",
            require_icon(cat, "fs_ed_mic2_plus_ssrna_dmv_factory"),
            (100.0, 32.0),
            16.0,
            name="ER Double-Membrane Vesicle (DMV)",
        )
    )
    pb.append(
        b.add_icon(
            "b_rdrp",
            require_icon(cat, "fs_ed_mic2_minus_ssrna_rdrp_complex"),
            (128.0, 32.0),
            16.0,
            name="Viral RdRp RTC (nsp12-7-8)",
        )
    )
    pb.append(
        b.add_icon(
            "b_pore",
            require_icon(cat, "fs_ed_mic2_coronavirus_dmv_crown_pore"),
            (156.0, 32.0),
            16.0,
            name="DMV Molecular Crown Pore",
        )
    )
    pb.append(b.add_connector("b_c1", "b_dmv", "east", "b_rdrp", "west", "activation", "straight", "slot2", 0.9, badge="dsRNA"))
    pb.append(b.add_connector("b_c2", "b_rdrp", "east", "b_pore", "west", "transport", "straight", "slot1", 0.9, badge="sgRNA"))
    pb.append(b.add_text("b_lbl_c1", "dsRNA", (122.0, 37.5), 7.0, italic=True, align="center", ink="#334155"))
    pb.append(b.add_text("b_lbl_c2", "sgRNA", (150.0, 37.5), 7.0, italic=True, align="center", ink="#334155"))
    pb.append(b.add_text("b_lbl_dmv", "DMV Shield", (108.0, 52.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pb.append(b.add_text("b_lbl_rdrp", "Viral RdRp", (136.0, 52.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pb.append(b.add_text("b_lbl_pore", "Crown Pore", (164.0, 52.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pb.append(
        b.add_shape(
            "b_rna_pill",
            "rect",
            (98.5, 65.5),
            75.0,
            11.0,
            name="Subgenomic RNA Summary",
            radius_mm=1.5,
            fill="#F8FAFC",
            stroke="slot5",
            stroke_pt=0.65,
        )
    )
    pb.append(b.add_text("b_lbl_sgrna", "Nested 3'-coterminal sgRNAs + full-length +gRNA", (136.0, 70.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pb.append(b.add_text("b_lbl_rib", "Exported via nsp3-nsp4 pore for viral translation", (136.0, 74.8), 7.0, italic=True, align="center", ink="#334155"))
    b.add_panel_group("panel_b", "b", fb, pb, lyr, name="Panel b: DMV & RdRp Transcription")

    # Panel c: Innate viral nucleic-acid sensing driving Type I/III IFN antiviral state
    fc = (4.5, 84.5, 85.0, 64.0)
    pc: List[str] = add_panel_frame(b, "c", fc, "Innate Nucleic-Acid Sensing & IFN State", accent="slot4")
    # 3 PRR sensors stacked cleanly on left with labels BELOW icons (zero connector collisions)
    pc.append(b.add_icon("c_rigi", require_icon(cat, "fs_ed_imm2_prr_rigi_5ppp_rna_mavs"), (10.5, 93.5), 11.0, name="RIG-I / MDA5-MAVS"))
    pc.append(b.add_icon("c_tlr", require_icon(cat, "fs_ed_imm2_prr_tlr3_endosomal_dsrna"), (10.5, 111.5), 11.0, name="Endosomal TLR3 / TLR7"))
    pc.append(b.add_icon("c_cgas", require_icon(cat, "fs_ed_imm2_prr_cgas_sting_cgamp_axis"), (10.5, 129.5), 11.0, name="cGAS-STING Sensor"))
    pc.append(b.add_text("c_t_rigi", "RIG-I/MAVS", (16.0, 108.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pc.append(b.add_text("c_t_tlr", "TLR3/7", (16.0, 126.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pc.append(b.add_text("c_t_cgas", "cGAS-STING", (16.0, 144.0), 7.0, bold=True, align="center", ink="#0F172A"))
    # Central kinase/TF convergence node
    pc.append(
        b.add_shape(
            "c_hub",
            "rect",
            (38.0, 110.0),
            21.0,
            14.0,
            name="TBK1 IRF3/7 Hub",
            radius_mm=2.0,
            fill="#F8FAFC",
            stroke="slot4",
            stroke_pt=0.85,
        )
    )
    pc.append(b.add_text("c_hub_t1", "TBK1 / IKKε", (48.5, 115.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pc.append(b.add_text("c_hub_t2", "IRF3 / IRF7", (48.5, 121.0), 7.0, align="center", ink="#334155"))
    # Two IFN output icons on right
    pc.append(b.add_icon("c_ifn1", require_icon(cat, "fs_ed_imm2_cyt_ifna_ifnar1_2_isgf3"), (70.5, 96.5), 13.0, name="Type I IFN (IFNAR1/2-ISGF3)"))
    pc.append(b.add_icon("c_ifn3", require_icon(cat, "fs_ed_imm2_cyt_ifnl_ifnlr1_mucosal_antivir"), (70.5, 122.0), 13.0, name="Type III IFN-Lambda"))
    pc.append(b.add_text("c_t_ifn1", "IFN-α/β", (77.0, 114.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pc.append(b.add_text("c_t_ifn3", "IFN-λ ISGs", (77.0, 140.0), 7.0, bold=True, align="center", ink="#0F172A"))
    # Non-crossing sibling connectors (clear open corridor x=22..38)
    pc.append(b.add_connector("c_k1", "c_rigi", "east", "c_hub", "north", "activation", "orthogonal", "slot4", 0.85))
    pc.append(b.add_connector("c_k2", "c_tlr", "east", "c_hub", "west", "activation", "straight", "slot4", 0.85))
    pc.append(b.add_connector("c_k3", "c_cgas", "east", "c_hub", "south", "activation", "orthogonal", "slot4", 0.85))
    pc.append(b.add_connector("c_k4", "c_hub", "east", "c_ifn1", "west", "activation", "straight", "slot1", 0.85))
    pc.append(b.add_connector("c_k5", "c_hub", "east", "c_ifn3", "west", "activation", "straight", "slot2", 0.85))
    b.add_panel_group("panel_c", "c", fc, pc, lyr, name="Panel c: Innate PRR & IFN State")

    # Panel d: Virion assembly, ESCRT budding & bnAb vs small-molecule blockade
    fd = (93.5, 84.5, 85.0, 64.0)
    pd: List[str] = add_panel_frame(b, "d", fd, "ESCRT Budding & Antiviral Blockade", accent="slot6")
    # Place top-row labels cleanly ABOVE icons so d_c3 vertical inhibition never crosses text
    pd.append(b.add_text("d_t_small", "DAA (RdRp/Mpro)", (106.7, 96.2), 7.0, bold=True, align="center", ink="#0F172A"))
    pd.append(b.add_text("d_t_bud", "ESCRT Budding", (136.5, 96.2), 7.0, bold=True, align="center", ink="#0F172A"))
    pd.append(b.add_text("d_t_neut", "Virion Entry", (165.5, 96.2), 7.0, bold=True, align="center", ink="#0F172A"))
    pd.append(
        b.add_icon(
            "d_small",
            require_icon(cat, "fs_ed_mic2_nucleoside_analog_chain_term"),
            (99.7, 99.0),
            14.0,
            name="Small-Molecule RdRp / Mpro Antiviral",
        )
    )
    pd.append(
        b.add_icon(
            "d_bud",
            require_icon(cat, "fs_ed_mic2_escrt_viral_budding"),
            (129.5, 99.0),
            14.0,
            name="ESCRT-III Virion Budding & Egress",
        )
    )
    pd.append(
        b.add_icon(
            "d_neut",
            require_icon(cat, "fs_ed_mic2_antibody_neutralization_entry"),
            (158.5, 99.0),
            14.0,
            name="Virion Neutralization & Clearance",
        )
    )
    pd.append(
        b.add_icon(
            "d_bnab",
            require_icon(cat, "fs_ed_imm2_broadly_neutralizing_bnab_igg"),
            (158.5, 124.5),
            14.0,
            name="Broadly Neutralizing Antibody (bnAb)",
        )
    )
    pd.append(b.add_connector("d_c1", "d_small", "east", "d_bud", "west", "inhibition", "straight", "slot6", 0.95, badge="RdRp/Mpro"))
    pd.append(b.add_connector("d_c2", "d_bud", "east", "d_neut", "west", "transport", "straight", "slot1", 0.85, badge="Egress"))
    pd.append(b.add_connector("d_c3", "d_bnab", "north", "d_neut", "south", "inhibition", "straight", "slot6", 0.95, badge="bnAb"))
    pd.append(b.add_text("d_lbl_c1", "Block", (121.6, 104.0), 7.0, italic=True, align="center", ink="#334155"))
    pd.append(b.add_text("d_lbl_c2", "Egress", (151.0, 104.0), 7.0, italic=True, align="center", ink="#334155"))
    pd.append(b.add_text("d_lbl_c3", "bnAb", (162.8, 120.0), 7.0, italic=True, align="right", ink="#334155"))
    pd.append(b.add_text("d_t_bnab", "bnAb IgG", (165.5, 143.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pd.append(
        b.add_shape(
            "d_note_box",
            "rect",
            (97.5, 124.5),
            54.0,
            19.5,
            name="Therapeutic Synergy Box",
            radius_mm=1.5,
            fill="#F8FAFC",
            stroke="slot6",
            stroke_pt=0.65,
        )
    )
    pd.append(b.add_text("d_n1", "Dual Blockade Strategy", (124.5, 130.2), 7.0, bold=True, align="center", ink="#0F172A"))
    pd.append(b.add_text("d_n2", "Direct-acting antivirals halt RTC;", (124.5, 135.5), 7.0, align="center", ink="#334155"))
    pd.append(b.add_text("d_n3", "bnAbs block budding & entry spikes.", (124.5, 140.8), 7.0, align="center", ink="#334155"))
    b.add_panel_group("panel_d", "d", fd, pd, lyr, name="Panel d: Budding & Antiviral Blockade")

    caption = (
        "Enveloped RNA virus lifecycle, innate nucleic-acid sensing, and antiviral blockade points. "
        "(a) Spike trimer engages host entry receptor (ACE2) docked in the plasma membrane bilayer, "
        "followed by TMPRSS2 S2' proteolytic cleavage and Class I six-helix bundle membrane fusion releasing +ssRNA. "
        "(b) ER-derived double-membrane vesicles (DMVs) shield viral dsRNA intermediates during viral RdRp "
        "subgenomic RNA (sgRNA) transcription and export via nsp3-nsp4 molecular crown pores. "
        "(c) Cytosolic RIG-I/MDA5-MAVS, endosomal TLR3/TLR7, and cGAS-STING converge on TBK1/IRF3-IRF7 "
        "to induce Type I (IFN-alpha/beta) and Type III (IFN-lambda) ISG antiviral states. "
        "(d) ESCRT-III mediated virion assembly and budding alongside dual blockade by small-molecule "
        "RdRp/Mpro inhibitors and broadly neutralizing antibodies (bnAbs)."
    )
    return "v3_viro_enveloped_entry_replication.figsmith", "pathway", caption, b.build()


# =============================================================================
# FIGURE 2: Mosaic 60-Mer Nanoparticle Vaccine & Broad Neutralization Breadth
# Preset: science-2col (121 x 197 mm, uppercase panels A, B, C, D)
# =============================================================================
def build_fig_02(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_viro_mosaic_nanoparticle_vaccine",
        title="Heterotypic Mosaic 60-Mer Nanoparticle Vaccine & Germinal Center Breadth",
        preset="science-2col",
        height_mm=197.0,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Science Structural Vaccinology Plate")
    add_header(
        b,
        lyr,
        "Mosaic 60-Mer Nanoparticle Structural Vaccinology",
        "Science 2-col: heterotypic antigen display, BCR avidity, GC SHM & clade breadth",
        121.0,
    )

    # Panel A: Self-assembling 60-mer nanoparticle co-displaying heterotypic RBD/HA trimers
    fA = (4.5, 16.5, 112.0, 41.0)
    pA: List[str] = add_panel_frame(b, "a", fA, "60-Mer Heterotypic Mosaic Nanoparticle", title_dx=7.5, accent="slot1")
    # Vertically centered icons (all center y=34.5)
    pA.append(b.add_icon("a_cage", require_icon(cat, "fs_ed_str_icosahedral_protein_nanocage"), (8.5, 27.0), 15.0, name="60-Mer Icosahedral Scaffold"))
    pA.append(b.add_icon("a_rbd", require_icon(cat, "fs_ed_mic2_coronavirus_spike_virion"), (37.0, 27.25), 14.5, name="Sarbecovirus RBD Panel"))
    pA.append(b.add_icon("a_ha", require_icon(cat, "fs_ed_mic2_influenza_ha_na_virion"), (64.5, 27.25), 14.5, name="Influenza HA Trimers"))
    pA.append(b.add_icon("a_mosaic", require_icon(cat, "fs_ed_str_two_component_vaccine_nanocage"), (94.0, 26.25), 16.5, name="Mosaic-8 60-Mer Nanoparticle"))
    pA.append(b.add_text("a_plus1", "+", (30.2, 36.2), 10.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_plus2", "+", (58.0, 36.2), 10.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_connector("a_c3", "a_ha", "east", "a_mosaic", "west", "activation", "straight", "slot3", 0.9, badge="60x"))
    pA.append(b.add_text("a_lbl_60x", "60×", (86.5, 32.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_t1", "I53-50 Core", (16.0, 47.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_t2", "Clade RBDs", (44.2, 47.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_t3", "HA Trimers", (71.7, 47.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_t4", "Mosaic-8 NP", (102.2, 47.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_sub", "Co-display of 8 distinct sarbecovirus RBDs / HA clades on one SpyCatcher scaffold", (60.5, 54.0), 7.0, italic=True, align="center", ink="#334155"))
    b.add_panel_group("panel_a", "A", fA, pA, lyr, name="Panel A: 60-Mer Mosaic Nanoparticle", offset_mm=(1.8, 5.4))

    # Panel B: Germinal center B-cell BCR cross-linking of conserved epitopes vs strain-specific loops
    fB = (4.5, 61.5, 112.0, 41.0)
    pB: List[str] = add_panel_frame(b, "b", fB, "BCR Cross-Linking: Conserved vs Variable", title_dx=7.5, accent="slot3")
    # Left sub-card: Strain-specific (monovalent/homotypic limitation)
    pB.append(
        b.add_shape(
            "b_var_box",
            "rect",
            (7.5, 71.0),
            44.0,
            28.5,
            name="Strain-Specific Loop Box",
            radius_mm=1.5,
            fill="#F8FAFC",
            stroke="#94A3B8",
            stroke_pt=0.7,
            stroke_dash="dashed",
        )
    )
    pB.append(b.add_text("b_var_h", "Strain-Specific BCR", (29.5, 75.5), 7.0, bold=True, align="center", ink="#334155"))
    pB.append(b.add_icon("b_fdc", require_icon(cat, "fs_ed_imm2_dc_follicular_fdc_bcell_hand"), (9.0, 80.0), 13.0, name="FDC Antigen Relay"))
    pB.append(b.add_text("b_var_1", "Monovalent binding", (23.8, 83.2), 7.0, ink="#334155"))
    pB.append(b.add_text("b_var_2", "Low avidity", (23.8, 88.5), 7.0, italic=True, ink="#475569"))
    pB.append(b.add_text("b_var_3", "Escape-prone loops", (23.8, 93.8), 7.0, ink="#475569"))
    # Right sub-card: Conserved-epitope avidity cross-linking (arrow arches cleanly ABOVE bilayer)
    pB.append(
        b.add_shape(
            "b_con_box",
            "rect",
            (55.5, 71.0),
            58.0,
            28.5,
            name="Conserved Epitope Cross-Linking Box",
            radius_mm=1.5,
            fill="#F8FAFC",
            stroke="slot3",
            stroke_pt=0.8,
        )
    )
    pB.append(b.add_text("b_con_h", "Conserved-Epitope Avidity", (84.5, 75.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pB.append(b.add_icon("b_bcr_sig", require_icon(cat, "fs_ed_imm2_bcr_mig_igalpha_igbeta_complex"), (58.0, 79.0), 12.5, name="Cross-Linked BCR Signalosome"))
    pB.append(b.add_icon("b_bcr_dock", require_icon(cat, "niaid_617", need_membrane=True), (91.0, 82.0), 9.5, name="Membrane-Anchored BCR"))
    pB.append(
        b.add_membrane(
            "b_bcell_mem",
            (80.5, 87.0),
            30.5,
            curve_y=0.0,
            name="B-Cell Plasma Membrane",
            docks=[{"gapMm": 8.5, "iconId": "b_bcr_dock", "side": "left", "t": 0.50}],
            head="slot1",
            tail="slot2",
            thickness_mm=3.0,
            head_radius_mm=0.45,
            spacing_mm=1.2,
        )
    )
    pB.append(b.add_connector("b_c1", "b_bcr_sig", "east", "b_bcr_dock", "north", "activation", "curve", "slot3", 0.85, bend_mm=-3.5, badge="Avidity"))
    pB.append(b.add_text("b_lbl_av", "Avidity", (82.0, 78.8), 7.0, italic=True, align="center", ink="#334155"))
    pB.append(b.add_text("b_con_f", "Syk / BTK signaling selects broad clones", (84.5, 97.2), 7.0, italic=True, align="center", ink="#0F172A"))
    b.add_panel_group("panel_b", "B", fB, pB, lyr, name="Panel B: GC BCR Cross-Linking", offset_mm=(1.8, 5.4))

    # Panel C: Somatic hypermutation & affinity maturation selecting bnAb memory B cells
    fC = (4.5, 106.5, 112.0, 41.0)
    pC: List[str] = add_panel_frame(b, "c", fC, "SHM & Affinity Maturation of Memory B Cells", title_dx=7.5, accent="slot4")
    pC.append(b.add_icon("c_gc", require_icon(cat, "fs_ed_imm2_gc_dark_light_zone_architecture"), (8.5, 117.5), 15.0, name="Germinal Center DZ / LZ"))
    pC.append(b.add_icon("c_aid", require_icon(cat, "fs_ed_imm2_aid_somatic_hypermutation_v_gene"), (36.5, 117.5), 15.0, name="AID Somatic Hypermutation"))
    pC.append(b.add_icon("c_tfh", require_icon(cat, "fs_ed_imm2_gc_tfh_bcell_selection"), (64.5, 117.5), 15.0, name="Tfh Positive Selection"))
    pC.append(b.add_icon("c_mem", require_icon(cat, "fs_ed_imm2_gc_memory_b_cell_exit"), (93.5, 117.5), 15.0, name="Broad Memory B-Cell Exit"))
    pC.append(b.add_connector("c_k1", "c_gc", "east", "c_aid", "west", "activation", "straight", "slot1", 0.85, badge="DZ"))
    pC.append(b.add_connector("c_k2", "c_aid", "east", "c_tfh", "west", "activation", "straight", "slot4", 0.85, badge="LZ"))
    pC.append(b.add_connector("c_k3", "c_tfh", "east", "c_mem", "west", "activation", "straight", "slot3", 0.9, badge="IL-21"))
    pC.append(b.add_text("c_lbl_k1", "DZ", (30.0, 122.5), 7.0, italic=True, align="center", ink="#334155"))
    pC.append(b.add_text("c_lbl_k2", "LZ", (58.0, 122.5), 7.0, italic=True, align="center", ink="#334155"))
    pC.append(b.add_text("c_lbl_k3", "IL-21", (86.5, 122.5), 7.0, italic=True, align="center", ink="#334155"))
    pC.append(b.add_text("c_t1", "GC DZ / LZ", (16.0, 137.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pC.append(b.add_text("c_t2", "AID V-SHM", (44.0, 137.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pC.append(b.add_text("c_t3", "Tfh Selection", (72.0, 137.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pC.append(b.add_text("c_t4", "bnAb Memory B", (101.0, 137.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pC.append(b.add_text("c_sub", "Iterative CXCR4/CXCR5 cycling enriches cross-reactive RBD/HA stem B cells", (60.5, 144.0), 7.0, italic=True, align="center", ink="#334155"))
    b.add_panel_group("panel_c", "C", fC, pC, lyr, name="Panel C: SHM & Affinity Maturation", offset_mm=(1.8, 5.4))

    # Panel D: Neutralization breadth across sarbecovirus / influenza clades summary
    fD = (4.5, 151.5, 112.0, 41.0)
    pD: List[str] = add_panel_frame(b, "d", fD, "Cross-Clade Neutralization Breadth Summary", title_dx=7.5, accent="slot1")
    # Vector grouped bar chart (left 82 mm) + bnAb icon & legend (right 25 mm)
    chart_x0, chart_y0 = 16.5, 184.5  # baseline y=184.5, top y=166.5 -> height 18mm
    chart_w, chart_h = 70.0, 18.0
    pD.append(b.add_text_runs("d_ytitle", [{"text": "ID", "bold": True}, {"text": "50", "bold": True, "baseline": "sub"}, {"text": " titer", "bold": True}], (7.5, 163.5), 7.0, align="left"))
    pD.append(b.add_shape("d_yaxis", "line", (chart_x0, chart_y0 - chart_h), 0.0, chart_h, name="Y-Axis", fill=None, stroke="#0F172A", stroke_pt=0.75))
    pD.append(b.add_shape("d_xaxis", "line", (chart_x0, chart_y0), chart_w, 0.0, name="X-Axis", fill=None, stroke="#0F172A", stroke_pt=0.75))
    # Horizontal reference line (protective threshold)
    pD.append(b.add_shape("d_grid", "line", (chart_x0, chart_y0 - 9.0), chart_w, 0.0, name="Protective Threshold", fill=None, stroke="#94A3B8", stroke_pt=0.55, stroke_dash="dashed"))
    pD.append(b.add_text_runs("d_yt_hi", [{"text": "10", "ink": "#334155"}, {"text": "4", "baseline": "super", "ink": "#334155"}], (15.0, 168.5), 7.0, align="right"))
    pD.append(b.add_text_runs("d_yt_mid", [{"text": "10", "ink": "#334155"}, {"text": "3", "baseline": "super", "ink": "#334155"}], (15.0, 176.5), 7.0, align="right"))
    pD.append(b.add_text_runs("d_yt_lo", [{"text": "10", "ink": "#334155"}, {"text": "2", "baseline": "super", "ink": "#334155"}], (15.0, 184.5), 7.0, align="right"))

    # Clade bars: (label, mosaic_height_mm, homotypic_height_mm)
    clades = [
        ("SC2", 16.5, 15.5),
        ("SC1", 15.0, 5.0),
        ("WIV1", 14.5, 4.2),
        ("SHC14", 14.0, 3.8),
        ("H1N1", 15.5, 14.0),
        ("H5N1", 13.5, 4.2),
    ]
    step = chart_w / len(clades)
    for idx, (clbl, hm, hh) in enumerate(clades):
        gx = round(chart_x0 + 2.0 + idx * step, 3)
        pD.append(b.add_shape(f"d_bm_{idx}", "rect", (gx, round(chart_y0 - hm, 3)), 3.6, hm, name=f"Mosaic {clbl}", radius_mm=0.3, fill="slot1", stroke=None))
        pD.append(b.add_shape(f"d_bh_{idx}", "rect", (round(gx + 4.1, 3), round(chart_y0 - hh, 3)), 3.6, hh, name=f"Homotypic {clbl}", radius_mm=0.3, fill="slot2", stroke=None))
        pD.append(b.add_text(f"d_xl_{idx}", clbl, (round(gx + 3.85, 3), 189.8), 7.0, bold=True, align="center", ink="#0F172A"))

    # Legend + bnAb icon on right side of Panel D
    pD.append(b.add_icon("d_bnab", require_icon(cat, "fs_ed_imm2_broadly_neutralizing_bnab_igg"), (94.0, 161.5), 14.0, name="Cross-Clade bnAb IgG"))
    pD.append(b.add_shape("d_leg_m", "rect", (90.5, 178.5), 3.5, 2.5, name="Legend Mosaic", radius_mm=0.3, fill="slot1", stroke=None))
    pD.append(b.add_text("d_leg_mt", "Mosaic-8", (95.5, 180.8), 7.0, bold=True, ink="#0F172A"))
    pD.append(b.add_shape("d_leg_h", "rect", (90.5, 184.0), 3.5, 2.5, name="Legend Homotypic", radius_mm=0.3, fill="slot2", stroke=None))
    pD.append(b.add_text("d_leg_ht", "Homotypic", (95.5, 186.3), 7.0, ink="#334155"))
    b.add_panel_group("panel_d", "D", fD, pD, lyr, name="Panel D: Cross-Clade Neutralization Breadth", offset_mm=(1.8, 5.4))

    caption = (
        "Heterotypic mosaic 60-mer nanoparticle vaccine design and cross-clade neutralization breadth. "
        "(A) Self-assembling 60-mer icosahedral nanocage (I53-50) co-displaying heterotypic sarbecovirus "
        "receptor-binding domains (RBDs) and influenza hemagglutinin (HA) trimers in a Mosaic-8 format. "
        "(B) In germinal centers, strain-specific BCRs fail to bridge mismatched variable loops on mosaic "
        "particles, whereas conserved-epitope BCRs docked in the B-cell membrane achieve high-avidity "
        "cross-linking and Syk/BTK activation. "
        "(C) Iterative germinal center dark/light zone cycling with AID-mediated V-gene somatic hypermutation "
        "(SHM) and Tfh positive selection expands broadly neutralizing memory B cells. "
        "(D) Neutralization potency (ID50 titers) across sarbecovirus (SARS-CoV-2, SARS-CoV-1, WIV1, SHC014) "
        "and influenza (H1N1, H5N1) clades comparing Mosaic-8 nanoparticle versus homotypic monovalent immunization."
    )
    return "v3_viro_mosaic_nanoparticle_vaccine.figsmith", "pathway", caption, b.build()


# =============================================================================
# FIGURE 3: Gut Microbiome–Epithelial–Immune & Systemic Gut–Liver–Brain Axis
# Preset: cell-2col (174 x 154 mm, uppercase panels A, B, C, D)
# =============================================================================
def build_fig_03(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_microbiome_gut_brain_immune_axis",
        title="Gut Microbiome–Mucosal Barrier, Lamina Propria Immunity & Gut–Brain–Liver Axis",
        preset="cell-2col",
        height_mm=154.0,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Cell Host & Microbe Plate")
    add_header(
        b,
        lyr,
        "Gut Microbiome–Host Barrier, Mucosal Immunity & Systemic Gut–Brain Axis",
        "Cell Host & Microbe 2-col: mucus fermentation, epithelial sIgA, Treg/Th17-ILC3 & vagal-portal axis",
        174.0,
    )

    # Panel A: Colonic mucus bilayer, commensal fermentation into SCFAs & tryptophan indoles
    fA = (4.5, 16.0, 80.5, 65.0)
    pA: List[str] = add_panel_frame(b, "a", fA, "Mucus Bilayer, SCFAs & Indoles", title_dx=8.5, title_dy=5.6, accent="slot3")
    pA.append(b.add_icon("a_mucus", require_icon(cat, "fs_ed_cv_org_gut_microbiome_mucus"), (9.0, 27.5), 14.0, name="Colonic Mucus Bilayer"))
    pA.append(b.add_icon("a_ferm", require_icon(cat, "fs_ed_gas2_colon_fermentation_bioreactor"), (36.5, 27.5), 14.0, name="Fiber Fermentation Consortium"))
    pA.append(b.add_icon("a_scfa", require_icon(cat, "fs_ed_gas2_scfa_butyrate_c4_axis"), (65.0, 27.5), 14.0, name="SCFAs (Butyrate/Propionate/Acetate)"))
    pA.append(b.add_icon("a_trp", require_icon(cat, "fs_ed_gas2_trp_ahr_indole_axis"), (65.0, 54.0), 14.0, name="Tryptophan Indoles (AhR Ligands)"))
    pA.append(b.add_connector("a_c1", "a_mucus", "east", "a_ferm", "west", "activation", "straight", "slot3", 0.85, badge="Fiber"))
    pA.append(b.add_connector("a_c2", "a_ferm", "east", "a_scfa", "west", "activation", "straight", "slot1", 0.85, badge="C2-C4"))
    # Route cleanly from a_ferm east -> a_trp west strictly in x in [50.5, 65.0], 100% outside a_met_box (x <= 51.0)
    pA.append(b.add_connector("a_c3", "a_ferm", "east", "a_trp", "west", "activation", "straight", "slot4", 0.85, badge="Trp"))
    pA.append(b.add_text("a_lbl_c1", "Fiber", (29.8, 32.0), 7.0, italic=True, align="center", ink="#334155"))
    pA.append(b.add_text("a_lbl_c2", "C2–C4", (57.8, 32.0), 7.0, italic=True, align="center", ink="#334155"))
    pA.append(b.add_text("a_lbl_c3", "Trp", (59.5, 49.5), 7.0, italic=True, align="left", ink="#334155"))
    pA.append(b.add_text("a_t1", "Mucus Bilayer", (16.0, 47.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_t2", "Commensals", (43.5, 47.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_t3", "SCFAs (C2–C4)", (72.0, 46.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_t4", "Indole-AhR", (72.0, 73.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(
        b.add_shape(
            "a_met_box",
            "rect",
            (7.5, 56.0),
            44.0,
            21.0,
            name="Metabolite Output Box",
            radius_mm=1.5,
            fill="#F8FAFC",
            stroke="slot3",
            stroke_pt=0.65,
        )
    )
    pA.append(b.add_text("a_m1", "Microbial Metabolites", (29.5, 61.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pA.append(b.add_text("a_m2", "Butyrate fuels colonocytes;", (29.5, 66.8), 7.0, align="center", ink="#334155"))
    pA.append(b.add_text("a_m3", "Indoles activate mucosal AhR.", (29.5, 72.1), 7.0, align="center", ink="#334155"))
    b.add_panel_group("panel_a", "A", fA, pA, lyr, name="Panel A: Mucus Bilayer & Fermentation", offset_mm=(1.8, 5.6))

    # Panel B: Epithelial tight junctions (parametric_membrane), Goblet/Paneth/EEC & sIgA transcytosis
    fB = (89.0, 16.0, 80.5, 65.0)
    pB: List[str] = add_panel_frame(b, "b", fB, "Epithelium, Tight Junctions & sIgA", title_dx=8.5, title_dy=5.6, accent="slot1")
    pB.append(b.add_icon("b_goblet", require_icon(cat, "fs_ed_gas2_goblet_cell_compound_exocytosis"), (93.5, 26.5), 13.0, name="Goblet Cell (MUC2)"))
    pB.append(b.add_icon("b_tj", require_icon(cat, "fs_ed_gas2_enterocyte_tight_junction_seal"), (114.0, 26.5), 13.0, name="Claudin-Occludin Tight Junction"))
    pB.append(b.add_icon("b_paneth", require_icon(cat, "fs_ed_gas2_paneth_alpha_defensin_release"), (134.5, 26.5), 13.0, name="Paneth Cell (Defensins)"))
    pB.append(b.add_icon("b_siga", require_icon(cat, "fs_ed_gas2_siga_plasma_pigr_transcytosis"), (152.5, 26.5), 13.0, name="sIgA Transcytosis"))
    # Epithelial plasma membrane bilayer at y=55.5 (span 72mm, x=93.0..165.0) with docked FFAR2/3 & pIgR
    pB.append(b.add_icon("b_rec_ffar", require_icon(cat, "niaid_757", need_membrane=True), (109.0, 50.5), 10.0, name="FFAR2/3 SCFA Receptor"))
    pB.append(b.add_icon("b_rec_pigr", require_icon(cat, "niaid_651", need_membrane=True), (154.0, 50.5), 10.0, name="pIgR Polymeric Ig Receptor"))
    pB.append(
        b.add_membrane(
            "b_epi_mem",
            (93.0, 55.5),
            72.0,
            curve_y=0.0,
            name="Colonic Epithelial Bilayer",
            docks=[
                {"gapMm": 9.0, "iconId": "b_rec_ffar", "side": "left", "t": 0.29},
                {"gapMm": 9.0, "iconId": "b_rec_pigr", "side": "left", "t": 0.91},
            ],
            head="slot1",
            tail="slot4",
            thickness_mm=3.4,
            head_radius_mm=0.5,
            spacing_mm=1.3,
        )
    )
    pB.append(b.add_connector("b_c1", "b_goblet", "east", "b_tj", "west", "modulation", "straight", "slot3", 0.8))
    pB.append(b.add_connector("b_c2", "b_paneth", "west", "b_tj", "east", "modulation", "straight", "slot2", 0.8))
    # Dead-vertical pIgR -> sIgA transcytosis arrow (x=159.0) with sIgA label cleanly to the LEFT (x=156.5 right-aligned)
    pB.append(b.add_connector("b_c3", "b_rec_pigr", "north", "b_siga", "south", "transport", "straight", "slot1", 0.85, badge="pIgR"))
    pB.append(b.add_text("b_t_gob", "Goblet", (100.0, 44.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pB.append(b.add_text("b_t_tj", "Tight Jxn", (120.5, 44.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pB.append(b.add_text("b_t_pan", "Paneth", (141.0, 44.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pB.append(b.add_text("b_t_siga", "sIgA", (156.8, 45.8), 7.0, bold=True, align="right", ink="#0F172A"))
    pB.append(b.add_text("b_t_ffar", "FFAR2/3 + EEC signaling", (114.0, 66.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pB.append(b.add_text("b_t_pigr", "pIgR", (159.0, 66.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pB.append(b.add_text("b_sub", "Apical barrier seals lumen while transcytosing dimeric sIgA", (129.2, 75.5), 7.0, italic=True, align="center", ink="#334155"))
    b.add_panel_group("panel_b", "B", fB, pB, lyr, name="Panel B: Epithelial Barrier & sIgA", offset_mm=(1.8, 5.6))

    # Panel C: Lamina propria Treg / Th17 differentiation & ILC3 IL-22 barrier reinforcement
    fC = (4.5, 85.0, 80.5, 65.0)
    pC: List[str] = add_panel_frame(b, "c", fC, "Lamina Propria Treg / Th17 & ILC3", title_dx=8.5, title_dy=5.6, accent="slot2")
    pC.append(b.add_icon("c_treg", require_icon(cat, "fs_ed_gas2_mucosal_treg_rorgt_microbiota"), (9.0, 96.5), 14.5, name="RORgt+ Foxp3+ Treg"))
    pC.append(b.add_icon("c_bal", require_icon(cat, "fs_ed_gas2_mucosal_th17_treg_balance"), (38.0, 96.5), 14.5, name="Treg / Th17 Balance"))
    pC.append(b.add_icon("c_ilc3", require_icon(cat, "fs_ed_gas2_mucosal_ilc3_il22_barrier"), (9.0, 123.5), 14.5, name="RORgt+ ILC3"))
    pC.append(b.add_icon("c_stat3", require_icon(cat, "fs_ed_gas2_mucosal_il22_stat3_reg3"), (38.0, 123.5), 14.5, name="IL-22R STAT3 Barrier Repair"))
    pC.append(b.add_connector("c_k1", "c_treg", "east", "c_bal", "west", "modulation", "straight", "slot2", 0.85, badge="IL-10"))
    pC.append(b.add_connector("c_k2", "c_ilc3", "east", "c_stat3", "west", "activation", "straight", "slot3", 0.85, badge="IL-22"))
    pC.append(b.add_text("c_lbl_k1", "IL-10", (30.8, 101.2), 7.0, italic=True, align="center", ink="#334155"))
    pC.append(b.add_text("c_lbl_k2", "IL-22", (30.8, 128.2), 7.0, italic=True, align="center", ink="#334155"))
    pC.append(b.add_text_runs("c_t1", [{"text": "Foxp3", "bold": True}, {"text": "+", "bold": True, "baseline": "super"}, {"text": " Treg", "bold": True}], (16.2, 116.0), 7.0, align="center"))
    pC.append(b.add_text("c_t2", "Treg / Th17", (45.2, 116.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pC.append(b.add_text("c_t3", "ILC3 (AhR)", (16.2, 143.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pC.append(b.add_text("c_t4", "STAT3 / RegIIIγ", (45.2, 143.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pC.append(
        b.add_shape(
            "c_sum_box",
            "rect",
            (58.0, 96.5),
            24.5,
            45.5,
            name="Mucosal Homeostasis Summary",
            radius_mm=1.5,
            fill="#F8FAFC",
            stroke="slot2",
            stroke_pt=0.65,
        )
    )
    pC.append(b.add_text("c_s1", "Tolerance", (70.2, 105.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pC.append(b.add_text("c_s2", "Butyrate", (70.2, 111.5), 7.0, align="center", ink="#334155"))
    pC.append(b.add_text("c_s3", "HDACi → Treg", (70.2, 117.0), 7.0, align="center", ink="#334155"))
    pC.append(b.add_text("c_s4", "Barrier", (70.2, 126.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pC.append(b.add_text("c_s5", "IL-22 → AMP", (70.2, 132.5), 7.0, align="center", ink="#334155"))
    pC.append(b.add_text("c_s6", "& MUC2 repair", (70.2, 138.0), 7.0, align="center", ink="#334155"))
    b.add_panel_group("panel_c", "C", fC, pC, lyr, name="Panel C: Lamina Propria Immunity", offset_mm=(1.8, 5.6))

    # Panel D: Systemic vagal, portal hepatic & neuroimmune signaling axis
    fD = (89.0, 85.0, 80.5, 65.0)
    pD: List[str] = add_panel_frame(b, "d", fD, "Vagal, Portal Hepatic & Neuroimmune Axis", title_dx=8.5, title_dy=5.6, accent="slot4")
    pD.append(b.add_icon("d_eec", require_icon(cat, "fs_ed_gas2_eec_neuropod_vagal_synapse"), (93.5, 107.0), 14.5, name="EEC Neuropod Synapse"))
    pD.append(b.add_icon("d_vagus", require_icon(cat, "fs_ed_gas2_gut_brain_bidirectional_vagus"), (121.0, 95.5), 14.5, name="Bidirectional Vagus Nerve"))
    pD.append(b.add_icon("d_liver", require_icon(cat, "fs_ed_gas2_scfa_portal_liver_propionate"), (121.0, 123.0), 14.5, name="Portal Vein & Liver Axis"))
    pD.append(b.add_icon("d_brain", require_icon(cat, "fs_ed_gas2_gut_brain_microglia_scfa"), (151.0, 107.0), 15.0, name="CNS Microglia & BBB Axis"))
    pD.append(b.add_connector("d_c1", "d_eec", "east", "d_vagus", "west", "activation", "straight", "slot6", 0.85, badge="Vagal"))
    pD.append(b.add_connector("d_c2", "d_eec", "east", "d_liver", "west", "transport", "straight", "slot4", 0.85, badge="Portal"))
    pD.append(b.add_connector("d_c3", "d_vagus", "east", "d_brain", "west", "bidirectional", "straight", "slot6", 0.85, badge="CNS"))
    # Clean straight diagonal d_liver east -> d_brain west (completely clear of CNS Microglia label below d_brain!)
    pD.append(b.add_connector("d_c4", "d_liver", "east", "d_brain", "west", "modulation", "straight", "slot1", 0.85, badge="SCFAs"))
    pD.append(b.add_text("d_lbl_c1", "Vagal", (111.0, 102.5), 7.0, italic=True, align="center", ink="#334155"))
    pD.append(b.add_text("d_lbl_c2", "Portal", (110.5, 130.0), 7.0, italic=True, align="center", ink="#334155"))
    pD.append(b.add_text("d_lbl_c3", "CNS", (146.5, 102.5), 7.0, italic=True, align="center", ink="#334155"))
    pD.append(b.add_text("d_lbl_c4", "SCFAs", (146.5, 131.0), 7.0, italic=True, align="center", ink="#334155"))
    pD.append(b.add_text("d_t_eec", "Neuropod", (100.7, 127.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pD.append(b.add_text("d_t_vag", "Vagus Nerve", (128.2, 115.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pD.append(b.add_text("d_t_liv", "Portal Liver", (128.2, 143.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pD.append(b.add_text("d_t_brn", "CNS Microglia", (158.5, 127.5), 7.0, bold=True, align="center", ink="#0F172A"))
    b.add_panel_group("panel_d", "D", fD, pD, lyr, name="Panel D: Systemic Gut-Liver-Brain Axis", offset_mm=(1.8, 5.6))

    caption = (
        "Gut microbiome-host epithelial, mucosal immune, and systemic neuroimmune signaling axis. "
        "(A) Colonic outer and inner mucus bilayer hosting commensal consortia that ferment dietary fiber "
        "into short-chain fatty acids (butyrate, propionate, acetate) and convert tryptophan into AhR-active indoles. "
        "(B) Polarized colonic epithelium with Claudin-Occludin-ZO-1 tight junctions, Goblet cell MUC2 secretion, "
        "Paneth cell alpha-defensins, enteroendocrine/FFAR2-3 metabolite sensing, and pIgR-mediated dimeric sIgA transcytosis. "
        "(C) Lamina propria RORgt+ Foxp3+ Treg versus Th17 homeostatic balance paired with AhR-driven ILC3 "
        "IL-22 secretion inducing epithelial STAT3 and RegIII-gamma barrier repair. "
        "(D) Systemic propagation from enteroendocrine neuropod synapses along bidirectional vagal afferents "
        "and portal hepatic SCFA flux regulating CNS microglial maturation and neuroimmune tone."
    )
    return "v3_microbiome_gut_brain_immune_axis.figsmith", "pathway", caption, b.build()


# =============================================================================
# FIGURE 4: Antimicrobial Resistance, Horizontal Gene Transfer & Phage Therapy
# Preset: nature-2col (183 x 154 mm, lowercase panels a, b, c, d)
# =============================================================================
def build_fig_04(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_micro_amr_phage_therapy_cycle",
        title="Antimicrobial Resistance Mechanisms, Horizontal Gene Transfer & Phage Therapy",
        preset="nature-2col",
        height_mm=154.0,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature Reviews Microbiology Plate")
    add_header(
        b,
        lyr,
        "Antimicrobial Resistance Mechanisms, Horizontal Gene Transfer & Phage Counter-Strategies",
        "Nature Reviews Microbiology 2-col: canonical AMR, HGT DNA transfer, phage cocktails & resensitization",
        183.0,
    )

    # Panel a: Four canonical bacterial AMR mechanisms across parametric_membrane
    fa = (4.5, 16.5, 85.0, 64.0)
    pa: List[str] = add_panel_frame(b, "a", fa, "Four Canonical Bacterial AMR Mechanisms", accent="slot6")
    # Place labels cleanly ABOVE the 4 mechanism icons so vertical connectors NEVER cross text
    pa.append(b.add_text("a_t1", "1. β-Lactamase", (14.7, 27.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pa.append(b.add_text("a_t2", "2. RND Efflux", (35.2, 27.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pa.append(b.add_text("a_t3", "3. Target Mod", (56.7, 27.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pa.append(b.add_text("a_t4", "4. Porin Loss", (77.7, 27.8), 7.0, bold=True, align="center", ink="#0F172A"))
    pa.append(b.add_icon("a_blact", require_icon(cat, "fs_ed_mic2_esbl_ctxm_ceftriaxone"), (8.2, 30.0), 13.0, name="Beta-Lactamase Hydrolysis"))
    pa.append(b.add_icon("a_rnd", require_icon(cat, "fs_ed_mic2_rnd_acrab_tolc_efflux"), (28.7, 30.0), 13.0, name="RND Efflux Pump (AcrAB-TolC)"))
    pa.append(b.add_icon("a_pbp", require_icon(cat, "fs_ed_mic2_mrsa_pbp2a_meca"), (50.2, 30.0), 13.0, name="Target Modification (PBP2a / 16S)"))
    pa.append(b.add_icon("a_porin", require_icon(cat, "fs_ed_mic2_ompf_porin_loss_ecoli"), (71.2, 30.0), 13.0, name="Porin Loss (OmpF / OmpK36)"))
    # Bacterial envelope parametric_membrane at y=58.0 (span 76mm, x=9.0..85.0) with docked efflux & porin channels
    pa.append(b.add_icon("a_ch_efflux", require_icon(cat, "niaid_430", need_membrane=True), (30.5, 53.0), 10.0, name="RND Trans-Envelope Channel"))
    pa.append(b.add_icon("a_ch_porin", require_icon(cat, "niaid_945", need_membrane=True), (72.7, 53.0), 10.0, name="Outer Membrane Porin"))
    pa.append(
        b.add_membrane(
            "a_bac_mem",
            (9.0, 58.0),
            76.0,
            curve_y=0.0,
            name="Bacterial Envelope Bilayer",
            docks=[
                {"gapMm": 9.0, "iconId": "a_ch_efflux", "side": "left", "t": 0.35},
                {"gapMm": 9.0, "iconId": "a_ch_porin", "side": "left", "t": 0.90},
            ],
            head="slot6",
            tail="slot2",
            thickness_mm=3.4,
            head_radius_mm=0.5,
            spacing_mm=1.3,
        )
    )
    pa.append(b.add_connector("a_c1", "a_rnd", "south", "a_ch_efflux", "north", "transport", "straight", "slot1", 0.85, badge="Efflux"))
    pa.append(b.add_connector("a_c2", "a_porin", "south", "a_ch_porin", "north", "inhibition", "straight", "slot6", 0.85, badge="Loss"))
    pa.append(b.add_text("a_ch_l1", "AcrAB-TolC", (35.2, 67.5), 7.0, italic=True, align="center", ink="#334155"))
    pa.append(b.add_text("a_ch_l2", "OmpF/K36", (77.7, 67.5), 7.0, italic=True, align="center", ink="#334155"))
    pa.append(b.add_text("a_sub", "Hydrolysis, RND efflux, PBP2a/16S remodeling & porin loss", (47.0, 76.0), 7.0, italic=True, align="center", ink="#334155"))
    b.add_panel_group("panel_a", "a", fa, pa, lyr, name="Panel a: Four Bacterial AMR Mechanisms")

    # Panel b: Horizontal gene transfer (conjugation, transduction, natural transformation + parametric_dna)
    fb = (93.5, 16.5, 85.0, 64.0)
    pb: List[str] = add_panel_frame(b, "b", fb, "Horizontal Gene Transfer of AMR Loci", accent="slot2")
    # Labels cleanly ABOVE icons so all 3 vertical arrows drop cleanly into B-DNA with ZERO text collision
    pb.append(b.add_text("b_t1", "Conjugation", (105.5, 28.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pb.append(b.add_text("b_t2", "Transduction", (136.0, 28.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pb.append(b.add_text("b_t3", "Transformation", (165.5, 28.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pb.append(b.add_icon("b_conj", require_icon(cat, "fs_ed_mic2_bacterial_conjugation_hgt"), (98.5, 30.2), 14.0, name="Conjugative Pilus R-Plasmid"))
    pb.append(b.add_icon("b_transd", require_icon(cat, "fs_ed_mic2_generalized_transduction"), (129.0, 30.2), 14.0, name="Phage Generalized Transduction"))
    pb.append(b.add_icon("b_transf", require_icon(cat, "fs_ed_mic2_natural_transformation_uptake"), (158.5, 30.2), 14.0, name="Natural Transformation Uptake"))
    # Required B-DNA parametric_dna (phaseDeg=130, bpPerTurn=10.5, closed=False)
    pb.append(
        b.add_dna(
            "b_dna",
            (108.0, 63.0),
            56.0,
            name="Mobile AMR Cassette B-DNA",
            pitch_mm=8.5,
            amplitude_mm=2.2,
            strands=("slot1", "slot2"),
        )
    )
    pb.append(b.add_connector("b_c1", "b_conj", "south", "b_dna", "west", "transport", "orthogonal", "slot2", 0.85, badge="IncF"))
    pb.append(b.add_connector("b_c2", "b_transd", "south", "b_dna", "north", "transport", "straight", "slot4", 0.85, badge="Phage"))
    pb.append(b.add_connector("b_c3", "b_transf", "south", "b_dna", "east", "transport", "orthogonal", "slot1", 0.85, badge="eDNA"))
    pb.append(b.add_text("b_lbl_c1", "IncF", (108.0, 52.5), 7.0, italic=True, align="left", ink="#334155"))
    pb.append(b.add_text("b_lbl_c2", "Phage", (138.0, 52.5), 7.0, italic=True, align="left", ink="#334155"))
    pb.append(b.add_text("b_lbl_c3", "eDNA", (163.5, 52.5), 7.0, italic=True, align="right", ink="#334155"))
    pb.append(b.add_text("b_dna_lbl", "Mobile AMR genes (blaCTX-M, blaKPC, mecA, mcr-1) — 10.5 bp/turn", (136.0, 75.5), 7.0, italic=True, align="center", ink="#0F172A"))
    b.add_panel_group("panel_b", "b", fb, pb, lyr, name="Panel b: Horizontal Gene Transfer")

    # Panel c: Engineered bacteriophage cocktail lytic cycle & biofilm penetration
    fc = (4.5, 84.5, 85.0, 64.0)
    pc: List[str] = add_panel_frame(b, "c", fc, "Engineered Phage Cocktail & Biofilm Lysis", accent="slot3")
    # Place top-row labels ABOVE icons so vertical arrow c_k3 NEVER crosses "Biofilm Core"
    pc.append(b.add_text("c_t1", "Phage Cocktail", (15.2, 96.2), 7.0, bold=True, align="center", ink="#0F172A"))
    pc.append(b.add_text("c_t2", "Depolymerase", (44.2, 96.2), 7.0, bold=True, align="center", ink="#0F172A"))
    pc.append(b.add_text("c_t3", "Biofilm Core", (75.2, 96.2), 7.0, bold=True, align="center", ink="#0F172A"))
    pc.append(b.add_icon("c_cock", require_icon(cat, "fs_ed_syn_phage_therapy_cocktail"), (8.2, 99.0), 14.0, name="Engineered Phage Cocktail"))
    pc.append(b.add_icon("c_dep", require_icon(cat, "fs_ed_syn_phage_antibiofilm_depolymerase"), (37.2, 99.0), 14.0, name="EPS Depolymerase Clearance"))
    pc.append(b.add_icon("c_bio", require_icon(cat, "fs_ed_mic2_biofilm_antibiotic_shield"), (68.2, 99.0), 14.0, name="Biofilm Matrix Penetration"))
    pc.append(b.add_icon("c_lyt", require_icon(cat, "fs_ed_syn_phage_lytic_cycle"), (68.2, 124.5), 14.0, name="Lytic Amplification & Burst"))
    pc.append(b.add_connector("c_k1", "c_cock", "east", "c_dep", "west", "activation", "straight", "slot3", 0.85, badge="Multi-R"))
    pc.append(b.add_connector("c_k2", "c_dep", "east", "c_bio", "west", "inhibition", "straight", "slot6", 0.85, badge="EPS cut"))
    pc.append(b.add_connector("c_k3", "c_bio", "south", "c_lyt", "north", "activation", "straight", "slot3", 0.9, badge="Burst"))
    pc.append(b.add_text("c_lbl_k1", "Multi-R", (29.7, 103.8), 7.0, italic=True, align="center", ink="#334155"))
    pc.append(b.add_text("c_lbl_k2", "EPS cut", (59.7, 103.8), 7.0, italic=True, align="center", ink="#334155"))
    pc.append(b.add_text("c_lbl_k3", "Burst", (72.5, 119.8), 7.0, italic=True, align="right", ink="#334155"))
    pc.append(b.add_text("c_t4", "Lytic Cycle", (75.2, 143.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pc.append(
        b.add_shape(
            "c_box",
            "rect",
            (8.0, 124.5),
            53.0,
            19.5,
            name="Biofilm Advantage Box",
            radius_mm=1.5,
            fill="#F8FAFC",
            stroke="slot3",
            stroke_pt=0.65,
        )
    )
    pc.append(b.add_text("c_b1", "Self-Amplifying Biofilm Lysis", (34.5, 130.2), 7.0, bold=True, align="center", ink="#0F172A"))
    pc.append(b.add_text("c_b2", "Tail-spike depolymerases degrade EPS;", (34.5, 135.5), 7.0, align="center", ink="#334155"))
    pc.append(b.add_text("c_b3", "local burst clears deep persisters.", (34.5, 140.8), 7.0, align="center", ink="#334155"))
    b.add_panel_group("panel_c", "c", fc, pc, lyr, name="Panel c: Engineered Phage Cocktail & Biofilm")

    # Panel d: Antibiotic-phage evolutionary trade-off (resensitization) clinical workflow
    fd = (93.5, 84.5, 85.0, 64.0)
    pd: List[str] = add_panel_frame(b, "d", fd, "Phage-Antibiotic Evolutionary Trade-Off", accent="slot1")
    pd.append(b.add_icon("d_cyc", require_icon(cat, "fs_ed_eco2_eco_phage_bacteria_cycle"), (98.0, 96.5), 15.0, name="Phage Selection on Efflux/LPS"))
    pd.append(b.add_icon("d_epi", require_icon(cat, "fs_ed_mic2_efflux_pump_inhibitor_epi"), (128.5, 96.5), 15.0, name="Efflux Loss Resensitization"))
    pd.append(b.add_icon("d_ast", require_icon(cat, "fs_ed_mic2_kirby_bauer_disc_diffusion"), (158.0, 96.5), 15.0, name="Restored Antibiotic Susceptibility"))
    pd.append(b.add_connector("d_k1", "d_cyc", "east", "d_epi", "west", "activation", "straight", "slot1", 0.85, badge="Trade-off"))
    pd.append(b.add_connector("d_k2", "d_epi", "east", "d_ast", "west", "activation", "straight", "slot3", 0.9, badge="16x MIC"))
    pd.append(b.add_text("d_lbl_k1", "Trade-off", (120.8, 101.5), 7.0, italic=True, align="center", ink="#334155"))
    pd.append(b.add_text("d_lbl_k2", "16× ↓ MIC", (150.8, 101.5), 7.0, italic=True, align="center", ink="#334155"))
    pd.append(b.add_text("d_t1", "Efflux Selection", (105.5, 116.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pd.append(b.add_text("d_t2", "Pump Loss", (136.0, 116.5), 7.0, bold=True, align="center", ink="#0F172A"))
    pd.append(b.add_text("d_t3", "Resensitized", (165.5, 116.5), 7.0, bold=True, align="center", ink="#0F172A"))
    # Compact horizontal MIC drop comparison card at bottom of panel d
    pd.append(
        b.add_shape(
            "d_mic_box",
            "rect",
            (97.5, 123.0),
            77.0,
            21.0,
            name="Clinical MIC Drop Summary",
            radius_mm=1.5,
            fill="#F8FAFC",
            stroke="#CBD5E1",
            stroke_pt=0.65,
        )
    )
    pd.append(b.add_text("d_m_hdr", "Clinical Synergy: Efflux-Targeting Phage + β-Lactam", (136.0, 128.0), 7.0, bold=True, align="center", ink="#0F172A"))
    pd.append(b.add_text("d_m_l1", "MDR Baseline", (123.5, 134.5), 7.0, align="right", ink="#334155"))
    # Vermilion (slot6) for high-resistance MDR baseline; Blue (slot1) for resensitized MIC
    pd.append(b.add_shape("d_bar_mdr", "rect", (125.5, 131.5), 32.0, 3.6, name="MDR Baseline MIC", radius_mm=0.5, fill="slot6", stroke=None))
    pd.append(b.add_text("d_m_v1", "64 µg/mL", (159.5, 134.5), 7.0, bold=True, ink="#0F172A"))
    pd.append(b.add_text("d_m_l2", "+ Phage Steer", (123.5, 141.0), 7.0, align="right", ink="#334155"))
    pd.append(b.add_shape("d_bar_res", "rect", (125.5, 138.0), 8.5, 3.6, name="Resensitized MIC", radius_mm=0.5, fill="slot1", stroke=None))
    pd.append(b.add_text("d_m_v2", "4 µg/mL (S)", (136.0, 141.0), 7.0, bold=True, ink="#0F172A"))
    b.add_panel_group("panel_d", "d", fd, pd, lyr, name="Panel d: Evolutionary Trade-Off & Resensitization")

    caption = (
        "Bacterial antimicrobial resistance (AMR) mechanisms, horizontal gene transfer, and engineered bacteriophage "
        "counter-strategies. (a) Four canonical AMR mechanisms across the bacterial envelope bilayer: enzymatic "
        "beta-lactamase hydrolysis, tripartite RND efflux pumping (AcrAB-TolC), PBP2a/ribosomal target modification, "
        "and OmpF/OmpK36 outer-membrane porin loss. "
        "(b) Horizontal gene transfer disseminating mobile AMR loci (blaCTX-M, blaKPC, mecA, mcr-1) via conjugative "
        "pilus plasmids, phage-mediated transduction, and natural transformation of B-DNA (10.5 bp/turn). "
        "(c) Engineered multi-receptor bacteriophage cocktails expressing tail-spike EPS depolymerases penetrate "
        "biofilm matrices and drive self-amplifying lytic clearance. "
        "(d) Clinical phage-antibiotic evolutionary trade-off workflow in which efflux-targeting phage selection forces "
        "pump loss and restores beta-lactam susceptibility (16-fold MIC reduction)."
    )
    return "v3_micro_amr_phage_therapy_cycle.figsmith", "pathway", caption, b.build()


# =============================================================================
# Strict Geometric, Typographic, Crossing & Caption Audit
# =============================================================================
def _node_bbox(n: Dict[str, Any], cat: Dict[str, Dict[str, Any]]) -> Optional[Tuple[float, float, float, float]]:
    t = n["type"]
    if t in ("connector", "scale_bar", "group"):
        return None
    ox, oy = float(n["originMm"][0]), float(n["originMm"][1])
    if t == "shape":
        w, h = float(n["widthMm"]), float(n["heightMm"])
        return (ox, oy, ox + w, oy + h)
    if t == "icon":
        ic = cat[n["iconId"]]
        w = float(n["widthMm"])
        h = w * (float(ic["viewbox_height"]) / float(ic["viewbox_width"]))
        return (ox, oy, ox + w, oy + h)
    if t == "parametric_membrane":
        seg = n["spine"]["segments"][0]
        span = float(seg["end"][0]) - float(n["spine"]["start"][0])
        pad = float(n["thicknessMm"]) / 2.0
        return (ox, oy - pad, ox + span, oy + pad)
    if t == "parametric_dna":
        seg = n["spine"]["segments"][0]
        span = float(seg["end"][0]) - float(n["spine"]["start"][0])
        pad = float(n["amplitudeMm"])
        return (ox, oy - pad, ox + span, oy + pad)
    if t == "text":
        # Conservative match of geometry.ts textLocalBox (em = fontPt * 25.4/72)
        em = float(n["fontPt"]) * (25.4 / 72.0)
        full_txt = "".join(r["text"] for r in n["runs"])
        is_bold = any(r.get("bold") for r in n["runs"])
        w = len(full_txt) * em * (0.58 if is_bold else 0.54)
        h = em
        align = n["align"]
        if align == "left":
            x0 = ox
        elif align == "center":
            x0 = ox - w / 2.0
        else:
            x0 = ox - w
        y0 = oy - em * 0.8
        return (x0, y0, x0 + w, y0 + h)
    return None


def _rects_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 0.0) -> bool:
    return (a[0] - pad) < b[2] and (a[2] + pad) > b[0] and (a[1] - pad) < b[3] and (a[3] + pad) > b[1]


def _port_xy(n: Dict[str, Any], port: str, cat: Dict[str, Dict[str, Any]]) -> Tuple[float, float]:
    bb = _node_bbox(n, cat)
    assert bb is not None, f"Cannot get port on {n['id']}"
    x0, y0, x1, y1 = bb
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if port in ("north", "extracellular"):
        return (cx, y0)
    if port in ("south", "intracellular"):
        return (cx, y1)
    if port == "west":
        return (x0, cy)
    if port == "east":
        return (x1, cy)
    return (cx, cy)


def _segments_intersect(p1: Tuple[float, float], p2: Tuple[float, float], p3: Tuple[float, float], p4: Tuple[float, float]) -> bool:
    def ccw(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    # Ignore shared endpoints
    for a in (p1, p2):
        for b in (p3, p4):
            if math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-3:
                return False
    d1, d2 = ccw(p3, p4, p1), ccw(p3, p4, p2)
    d3, d4 = ccw(p1, p2, p3), ccw(p1, p2, p4)
    return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0))


def audit_geometry_and_polish(doc: Dict[str, Any], cat: Dict[str, Dict[str, Any]], caption: str) -> None:
    doc_id = doc["documentId"]
    nodes = doc["nodes"]
    ab = doc["artboard"]
    w_mm, h_mm = float(ab["widthMm"]), float(ab["heightMm"])

    # 1. Node count range (40-110)
    assert 40 <= len(nodes) <= 110, f"{doc_id}: nodeCount={len(nodes)} outside [40, 110]"

    # 2. Caption matches captionPanelRefs (FIG-015)
    refs = doc["captionPanelRefs"] or []
    for ltr in refs:
        assert f"({ltr})" in caption, f"{doc_id}: caption missing panel ref '({ltr})'"

    # 3. Typography floor >= 7 pt & stroke floor >= 0.5 pt
    for nid, n in nodes.items():
        if n["type"] == "text":
            assert float(n["fontPt"]) >= 7.0, f"{doc_id}/{nid}: fontPt {n['fontPt']} < 7.0"
        if n["type"] == "shape" and n["stroke"] is not None:
            assert float(n["strokePt"]) >= 0.5, f"{doc_id}/{nid}: strokePt {n['strokePt']} < 0.5"
        if n["type"] == "connector":
            assert float(n["strokePt"]) >= 0.5, f"{doc_id}/{nid}: connector strokePt {n['strokePt']} < 0.5"

    # 4. Outer artboard margins >= 4.0 mm for all non-panel-child root nodes & panel frames
    for lyr in doc["layers"]:
        for rid in lyr["roots"]:
            rn = nodes[rid]
            if rn["type"] == "group" and rn["panel"] is not None:
                fr = rn["panel"]["frame"]
                x0, y0, x1, y1 = fr["x"], fr["y"], fr["x"] + fr["w"], fr["y"] + fr["h"]
            else:
                bb = _node_bbox(rn, cat)
                if bb is None:
                    continue
                x0, y0, x1, y1 = bb
            assert x0 >= 4.0 - 1e-6 and y0 >= 4.0 - 1e-6 and x1 <= w_mm - 4.0 + 1e-6 and y1 <= h_mm - 4.0 + 1e-6, (
                f"{doc_id}/{rid}: margin < 4mm bbox=({x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f}) artboard=({w_mm},{h_mm})"
            )

    # 5. Per-panel clipping, overlap & connector crossing checks
    for nid, p in nodes.items():
        if p["type"] != "group" or p["panel"] is None:
            continue
        fr = p["panel"]["frame"]
        fx0, fy0, fx1, fy1 = fr["x"], fr["y"], fr["x"] + fr["w"], fr["y"] + fr["h"]

        text_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        fg_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        icon_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        docked_ids = set()
        conns: List[Tuple[str, Tuple[float, float], Tuple[float, float], str, str]] = []

        for cid in p["children"]:
            cn = nodes[cid]
            if cn["type"] == "parametric_membrane":
                for dk in cn["docks"]:
                    docked_ids.add(dk["iconId"])
            if cn["type"] == "connector":
                fn = nodes[cn["from"]["nodeId"]]
                tn = nodes[cn["to"]["nodeId"]]
                p1 = _port_xy(fn, cn["from"]["port"], cat)
                p2 = _port_xy(tn, cn["to"]["port"], cat)
                conns.append((cid, p1, p2, cn["from"]["nodeId"], cn["to"]["nodeId"]))
                continue

            bb = _node_bbox(cn, cat)
            if bb is None:
                continue
            # Ensure inside panel frame
            assert bb[0] >= fx0 - 0.15 and bb[1] >= fy0 - 0.15 and bb[2] <= fx1 + 0.15 and bb[3] <= fy1 + 0.15, (
                f"{doc_id}/{nid}/{cid}: clips panel frame bbox={tuple(round(v,2) for v in bb)} "
                f"frame=({fx0},{fy0},{fx1},{fy1})"
            )
            if cn["type"] == "text":
                text_boxes.append((cid, bb))
            elif cn["type"] == "icon":
                icon_boxes.append((cid, bb))
                fg_boxes.append((cid, bb))
            elif cn["type"] in ("parametric_membrane", "parametric_dna"):
                fg_boxes.append((cid, bb))

        # Text-vs-text zero overlap
        for i in range(len(text_boxes)):
            for j in range(i + 1, len(text_boxes)):
                assert not _rects_overlap(text_boxes[i][1], text_boxes[j][1], pad=0.15), (
                    f"{doc_id}/{nid}: text overlap {text_boxes[i][0]} {tuple(round(v,2) for v in text_boxes[i][1])} "
                    f"vs {text_boxes[j][0]} {tuple(round(v,2) for v in text_boxes[j][1])}"
                )

        # Text-vs-foreground (icons/membranes/dna) zero overlap
        for tid, tbb in text_boxes:
            for fid, fbb in fg_boxes:
                assert not _rects_overlap(tbb, fbb, pad=0.1), (
                    f"{doc_id}/{nid}: text-vs-fg overlap {tid} {tuple(round(v,2) for v in tbb)} "
                    f"vs {fid} {tuple(round(v,2) for v in fbb)}"
                )

        # Icon-vs-icon zero overlap
        for i in range(len(icon_boxes)):
            for j in range(i + 1, len(icon_boxes)):
                assert not _rects_overlap(icon_boxes[i][1], icon_boxes[j][1], pad=0.1), (
                    f"{doc_id}/{nid}: icon overlap {icon_boxes[i][0]} vs {icon_boxes[j][0]}"
                )

        # Connector crossings == 0 (excluding shared endpoints)
        crossings = 0
        for i in range(len(conns)):
            for j in range(i + 1, len(conns)):
                shared = {conns[i][3], conns[i][4]} & {conns[j][3], conns[j][4]}
                if shared:
                    continue
                if _segments_intersect(conns[i][1], conns[i][2], conns[j][1], conns[j][2]):
                    crossings += 1
        assert crossings == 0, f"{doc_id}/{nid}: {crossings} connector crossings detected"


def main() -> int:
    cat = load_hero_catalog()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    builders = [build_fig_01, build_fig_02, build_fig_03, build_fig_04]
    manifest_entries: List[Dict[str, Any]] = []

    for fn in builders:
        filename, mode, caption, doc = fn(cat)
        rel_path = f"v3_figures/{filename}"
        out_path = OUT_DIR / filename

        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

        # Verify canonical byte equality on round-trip
        parsed = parse_no_duplicate_keys(out_path.read_text(encoding="utf-8"))
        assert out_path.read_bytes() == to_canonical_bytes(parsed), f"{filename}: canonical byte equality failed"

        credits = list(doc["attribution"].values())
        zero_attr = all(c["zero_attribution_eligible"] for c in credits)
        has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
        linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})
        sha256 = hashlib.sha256(canonical_bytes).hexdigest()

        entry: Dict[str, Any] = {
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
            "sha256": sha256,
            "style": doc["theme"]["paletteId"],
            "title": doc["title"],
            "uniqueCredits": len(credits),
            "zeroAttributionEligible": zero_attr,
        }

        val_res = validate_one(out_path, cat, entry)
        audit_geometry_and_polish(parsed, cat, caption)
        manifest_entries.append(entry)

        print(
            f"PASS {filename:45s} | preset={val_res['preset']:12s} "
            f"| nodes={val_res['nodes']:3d} | icons={val_res['icons']:2d} "
            f"| credits={val_res['credits']:2d} | zeroAttr={val_res['zeroAttr']} "
            f"| bytes={entry['bytes']} | sha256={sha256[:12]}..."
        )

    manifest_path = OUT_DIR / "manifest_batch_08.json"
    manifest_bytes = to_canonical_bytes(manifest_entries)
    manifest_path.write_bytes(manifest_bytes)

    loaded_manifest = parse_no_duplicate_keys(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(loaded_manifest, list) and len(loaded_manifest) == 4
    print(f"\nWrote {manifest_path} ({len(manifest_bytes)} bytes) — ALL 4 Batch-08 templates validated with 0 errors!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
