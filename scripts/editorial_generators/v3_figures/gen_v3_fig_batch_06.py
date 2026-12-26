#!/usr/bin/env python3
"""FigSmith V3 Publication Figure Batch 06 Generator.

Generates 4 publication-grade `.figsmith` templates covering:
  1. v3_metab_masld_mash_fibrosis.figsmith        (nature-2col, 183 x 158 mm)
  2. v3_metab_incretin_multi_organ_axis.figsmith  (cell-2col,   174 x 166 mm)
  3. v3_aging_senescence_sasp_senolytics.figsmith (science-2col, 121 x 196 mm)
  4. v3_aging_mtor_ampk_mitophagy.figsmith        (nature-2col, 183 x 158 mm)

Plus `corpus/templates/v3_figures/manifest_batch_06.json` containing the 4
`index.json`-compatible metadata records (with `path` and `file` pointing to
`v3_figures/<filename>.figsmith` and rich `caption` matching `captionPanelRefs`).

All icon IDs are queried dynamically from `corpus/packs/pack-core-hero.fspack`,
serialized canonically via `build_templates.to_canonical_bytes`, and verified
against `validate_templates.validate_one` plus strict layout/overlap/crossing checks.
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
    load_hero_catalog,
    to_canonical_bytes,
)
from validate_templates import load_hero_manifest, validate_one  # noqa: E402

OUT_DIR = REPO_ROOT / "corpus" / "templates" / "v3_figures"
MANIFEST_PATH = OUT_DIR / "manifest_batch_06.json"

PT_TO_MM = 25.4 / 72.0

# Neutral editorial surface tones (high WCAG contrast with #1E293B / #233044 ink,
# unified single card tint #F8FAFC over crisp white panel backdrops for strict FIG-004 CVD compliance)
PANEL_BORDER = "#CBD5E1"
SURFACE_CARD = "#F8FAFC"
CARD_BORDER = "#CBD5E1"
INK_PRIMARY = "#1E293B"
INK_MUTED = "#475569"
INK_TEAL_DARK = "#0F766E"
INK_RUST_DARK = "#9A3412"


def make_run(
    text: str,
    bold: bool = False,
    italic: bool = False,
    baseline: str = "normal",
    ink: str = INK_PRIMARY,
) -> Dict[str, Any]:
    return {
        "baseline": baseline,
        "bold": bold,
        "ink": ink,
        "italic": italic,
        "text": text,
    }


def add_panel_backdrop(
    b: SceneBuilder,
    prefix: str,
    frame: Tuple[float, float, float, float],
    title: str,
    title_x_offset: float = 8.0,
    title_y_offset: float = 6.2,
    subtitle: Optional[str] = None,
    title_pt: float = 8.0,
) -> List[str]:
    """Create a crisp panel backdrop card and panel title clearly offset from the bold panel badge."""
    x, y, w, h = frame
    kids: List[str] = []
    kids.append(
        b.add_shape(
            f"{prefix}_bg",
            "rect",
            (x, y),
            w,
            h,
            name=f"Panel {prefix} background",
            radius_mm=2.5,
            fill=None,
            stroke=PANEL_BORDER,
            stroke_pt=0.65,
        )
    )
    kids.append(
        b.add_text(
            f"{prefix}_title",
            title,
            (round(x + title_x_offset, 3), round(y + title_y_offset, 3)),
            font_pt=title_pt,
            bold=True,
            ink=INK_PRIMARY,
            align="left",
        )
    )
    if subtitle:
        kids.append(
            b.add_text(
                f"{prefix}_sub",
                subtitle,
                (round(x + title_x_offset, 3), round(y + title_y_offset + 4.0, 3)),
                font_pt=7.0,
                italic=False,
                ink=INK_MUTED,
                align="left",
            )
        )
    return kids


def add_pill(
    b: SceneBuilder,
    nid: str,
    origin: Tuple[float, float],
    w: float,
    h: float,
    text: str,
    fill: str,
    stroke: str = CARD_BORDER,
    ink: str = INK_PRIMARY,
    font_pt: float = 7.0,
    bold: bool = True,
    runs: Optional[List[Dict[str, Any]]] = None,
) -> List[str]:
    """Rounded pill shape with centered single-line or multi-line label."""
    x, y = origin
    box_id = b.add_shape(
        f"{nid}_box",
        "rect",
        (x, y),
        w,
        h,
        name=f"{text[:28]} box",
        radius_mm=min(2.0, h / 2.0 - 0.1),
        fill=fill,
        stroke=stroke,
        stroke_pt=0.55,
    )
    n_lines = text.count("\n") + 1
    line_h = font_pt * PT_TO_MM * 1.2
    # Center baseline vertically inside pill
    base_y = y + (h - (n_lines - 1) * line_h) / 2.0 + font_pt * PT_TO_MM * 0.32
    txt_id = b.add_text(
        f"{nid}_txt",
        text,
        (round(x + w / 2.0, 3), round(base_y, 3)),
        font_pt=font_pt,
        bold=bold,
        ink=ink,
        align="center",
        runs=runs,
    )
    return [box_id, txt_id]


def add_stage_icon(
    b: SceneBuilder,
    nid: str,
    icon_id: str,
    center_x: float,
    top_y: float,
    width_mm: float,
    label_top: str,
    label_sub: Optional[str] = None,
    label_gap_mm: float = 3.8,
    sub_gap_mm: float = 3.8,
    runs_top: Optional[List[Dict[str, Any]]] = None,
    runs_sub: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[str, List[str]]:
    """Place a square/aspect icon centered on center_x with cleanly spaced labels below."""
    ic = b.catalog[icon_id]
    aspect = float(ic["viewbox_height"]) / float(ic["viewbox_width"])
    h_mm = width_mm * aspect
    x0 = round(center_x - width_mm / 2.0, 3)
    icon_nid = b.add_icon(nid, icon_id, (x0, round(top_y, 3)), width_mm)
    kids = [icon_nid]
    y_lbl1 = round(top_y + h_mm + label_gap_mm, 3)
    kids.append(
        b.add_text(
            f"{nid}_l1",
            label_top,
            (round(center_x, 3), y_lbl1),
            font_pt=7.0,
            bold=True,
            ink=INK_PRIMARY,
            align="center",
            runs=runs_top,
        )
    )
    if label_sub:
        y_lbl2 = round(y_lbl1 + sub_gap_mm, 3)
        kids.append(
            b.add_text(
                f"{nid}_l2",
                label_sub,
                (round(center_x, 3), y_lbl2),
                font_pt=7.0,
                bold=False,
                ink=INK_MUTED,
                align="center",
                runs=runs_sub,
            )
        )
    return icon_nid, kids


def add_panel(
    b: SceneBuilder,
    gid: str,
    letter: str,
    frame: Tuple[float, float, float, float],
    children: List[str],
    layer_id: str,
    name: Optional[str] = None,
    badge_offset_mm: Tuple[float, float] = (2.6, 6.2),
) -> str:
    """Register a panel group with the bold panel badge cleanly inset inside the top-left corner."""
    res = b.add_panel_group(gid, letter, frame, children, layer_id, name=name)
    b.nodes[gid]["panel"]["offsetMm"] = [round(badge_offset_mm[0], 3), round(badge_offset_mm[1], 3)]
    return res


def add_header(
    b: SceneBuilder,
    layer_id: str,
    title: str,
    subtitle: str,
    title_pt: float = 9.5,
) -> None:
    """Add outer figure title and subtitle inside >=4 mm margins."""
    b.add_text("fig_title", title, (4.0, 8.8), font_pt=title_pt, bold=True, ink=INK_PRIMARY, layer_id=layer_id)
    b.add_text("fig_subtitle", subtitle, (4.0, 12.8), font_pt=7.0, bold=False, ink=INK_MUTED, layer_id=layer_id)


# =============================================================================
# FIGURE 1: MASLD / MASH LIVER BIOLOGY & FIBROSIS (nature-2col, 183 x 158 mm)
# =============================================================================
def build_fig_01_masld(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], str]:
    b = SceneBuilder(
        cat,
        document_id="v3_metab_masld_mash_fibrosis",
        title="MASLD to MASH Fibrosis Progression & Multi-Target Pharmacotherapy",
        preset="nature-2col",
        height_mm=158.0,
        palette="editorial",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr_chrome = b.add_layer("layer_chrome", "Figure Header")
    lyr_main = b.add_layer("layer_main", "Manuscript Panels")

    add_header(
        b,
        lyr_chrome,
        "Metabolic dysfunction-associated steatotic liver disease (MASLD) to MASH fibrosis",
        "Hepatic lobular zonation, hepatocyte lipotoxicity, stellate–Kupffer fibrogenesis & multi-target pharmacotherapy",
    )

    # Panel a: (4, 16, 85, 68) — Lobular Zonation & Steatosis Progression
    fa = (4.0, 16.0, 85.0, 68.0)
    ca = add_panel_backdrop(
        b,
        "a",
        fa,
        "Lobular Zonation & Steatosis Progression",
        title_x_offset=8.0,
        subtitle="Zone 1 (periportal) → Zone 3 (pericentral steatosis)",
    )
    a_s1, k = add_stage_icon(b, "a_healthy", "fs_ed_met_metabolic_zonation_all", 15.5, 31.5, 13.0, "Healthy", "Zones 1–3")
    ca += k
    a_s2, k = add_stage_icon(b, "a_masld", "fs_ed_met_steatotic_hepatic_lobule", 36.2, 31.5, 13.0, "MASLD", "Zone 3 lipids")
    ca += k
    a_s3, k = add_stage_icon(b, "a_mash", "fs_ed_met_hepatocyte_ballooning", 56.8, 31.5, 13.0, "MASH", "Ballooning")
    ca += k
    a_s4, k = add_stage_icon(b, "a_fib", "fs_ed_met_fibrosis_stage_f3_bridging", 77.5, 31.5, 13.0, "F3 / F4", "Bridging ECM")
    ca += k
    ca.append(b.add_connector("a_c1", a_s1, "east", a_s2, "west", "activation", stroke="stroke"))
    ca.append(b.add_connector("a_c2", a_s2, "east", a_s3, "west", "activation", stroke="stroke"))
    ca.append(b.add_connector("a_c3", a_s3, "east", a_s4, "west", "activation", stroke="stroke"))
    ca += add_pill(b, "a_z1", (7.0, 66.5), 25.0, 13.0, "Zone 1\nβ-Oxidation", SURFACE_CARD, stroke="slot1", bold=False)
    ca += add_pill(b, "a_z2", (34.0, 66.5), 25.0, 13.0, "Zone 2\nMidlobular", SURFACE_CARD, stroke="slot5", bold=False)
    ca += add_pill(b, "a_z3", (61.0, 66.5), 25.0, 13.0, "Zone 3\nDNL & Lipids", SURFACE_CARD, stroke="slot4", bold=False)
    add_panel(b, "panel_a", "a", fa, ca, lyr_main, name="Panel a: Lobular Zonation & Progression")

    # Panel b: (94, 16, 85, 68) — Hepatocyte DNL, Lipotoxicity & ER Stress across parametric_membrane
    fb = (94.0, 16.0, 85.0, 68.0)
    cb = add_panel_backdrop(
        b,
        "b",
        fb,
        "Hepatocyte DNL, Lipotoxicity & ER Stress",
        title_x_offset=8.0,
    )
    cb.append(
        b.add_text(
            "b_sinusoid",
            "Sinusoidal Blood: FFA, Glucose & Fructose",
            (136.5, 28.0),
            font_pt=7.0,
            italic=True,
            ink=INK_MUTED,
            align="center",
        )
    )
    # Docked CD36 / FATP receptor on hepatocyte sinusoidal membrane aligned vertically over b_dnl (x=107.0)
    # Membrane origin (98, 34.5), span 77 mm -> t=0.117 is x=107.01; receptor width=6.0 (1:1) centered at (107.0, 34.5)
    b_rec = b.add_icon("b_cd36", "niaid_651", (104.0, 31.5), 6.0, name="CD36 / FATP Transporter")
    cb.append(b_rec)
    cb.append(
        b.add_membrane(
            "b_mem",
            (98.0, 34.5),
            77.0,
            curve_y=0.0,
            name="Hepatocyte Sinusoidal Membrane",
            docks=[{"gapMm": 6.5, "iconId": b_rec, "side": "left", "t": 0.117}],
            head="slot1",
            tail="slot4",
            thickness_mm=2.8,
            head_radius_mm=0.45,
            spacing_mm=1.1,
        )
    )
    b_dnl, k = add_stage_icon(b, "b_dnl", "fs_ed_met_de_novo_lipogenesis_pathway", 107.0, 44.5, 13.0, "DNL Flux", "SREBP-1c/FASN")
    cb += k
    b_ld, k = add_stage_icon(b, "b_ld", "fs_ed_met_lipid_droplet_perilipin", 127.0, 44.5, 13.0, "Lipid Droplet", "TAG / DAG")
    cb += k
    b_er, k = add_stage_icon(b, "b_er", "fs_ed_met_hepatocyte_lipotoxicity_er", 147.0, 44.5, 13.0, "ER Stress", "IRE1α · PERK")
    cb += k
    b_mt, k = add_stage_icon(b, "b_mt", "fs_ed_met_hepatic_mitochondrial_dysfunction", 167.0, 44.5, 13.0, "Mito ROS", "Lipotoxicity")
    cb += k
    cb.append(b.add_connector("b_c0", b_rec, "south", b_dnl, "north", "transport", stroke="stroke"))
    cb.append(b.add_connector("b_c1", b_dnl, "east", b_ld, "west", "catalysis", stroke="stroke"))
    cb.append(b.add_connector("b_c2", b_ld, "east", b_er, "west", "activation", stroke="stroke"))
    cb.append(b.add_connector("b_c3", b_er, "east", b_mt, "west", "activation", stroke="stroke"))
    cb += add_pill(
        b,
        "b_foot",
        (98.0, 71.0),
        77.0,
        9.0,
        "Ceramides + UPR → JNK / NF-κB Injury & Ballooning",
        SURFACE_CARD,
        stroke="slot3",
        bold=False,
    )
    add_panel(b, "panel_b", "b", fb, cb, lyr_main, name="Panel b: Hepatocyte DNL & ER Stress")

    # Panel c: (4, 88, 85, 66) — Kupffer Crown-Like Structures, HSC Activation & ECM
    fc = (4.0, 88.0, 85.0, 66.0)
    cc = add_panel_backdrop(
        b,
        "c",
        fc,
        "Kupffer Crown-Like Niche & HSC Fibrogenesis",
        title_x_offset=8.0,
    )
    # Top immune row (labels above icons so vertical connector to Activated HSC crosses pure whitespace)
    cc.append(b.add_text("c_kupffer_l1", "Kupffer Cell", (19.0, 99.6), font_pt=7.0, bold=True, ink=INK_PRIMARY, align="center"))
    c_kc = b.add_icon("c_kupffer", "fs_ed_met_kupffer_cell_activated", (13.25, 101.5), 11.5)
    cc.append(c_kc)
    cc.append(b.add_text("c_cls_l1", "Crown-Like Niche", (46.5, 99.6), font_pt=7.0, bold=True, ink=INK_PRIMARY, align="center"))
    c_cls = b.add_icon("c_cls", "fs_ed_met_hepatic_crown_like_structure", (40.75, 101.5), 11.5)
    cc.append(c_cls)
    c_cyto_kids = add_pill(
        b,
        "c_cyto",
        (61.5, 100.5),
        24.5,
        12.5,
        "TNFα · IL-1β\nTGF-β1 · PDGF",
        SURFACE_CARD,
        stroke="slot3",
        bold=False,
    )
    cc += c_cyto_kids
    c_cyto_box = c_cyto_kids[0]
    # Bottom fibrotic row
    c_qhsc, k = add_stage_icon(b, "c_qhsc", "fs_ed_met_hsc_quiescent_retinoid", 19.0, 123.5, 12.0, "Quiescent HSC", "Retinoid⁺", label_gap_mm=3.5)
    cc += k
    c_ahsc, k = add_stage_icon(b, "c_ahsc", "fs_ed_met_hsc_activated_myofibroblast", 46.5, 123.5, 12.0, "Activated HSC", "α-SMA⁺ Myofib.", label_gap_mm=3.5)
    cc += k
    c_ecm, k = add_stage_icon(b, "c_ecm", "fs_ed_met_fibrotic_liver_septa", 74.0, 123.5, 12.0, "ECM Collagen", "COL1A1 / 3A1", label_gap_mm=3.5)
    cc += k
    cc.append(b.add_connector("c_c1", c_kc, "east", c_cls, "west", "activation", stroke="stroke"))
    cc.append(b.add_connector("c_c5", c_cls, "east", c_cyto_box, "west", "transport", stroke="stroke"))
    cc.append(b.add_connector("c_c2", c_cls, "south", c_ahsc, "north", "stimulation", stroke="stroke"))
    cc.append(b.add_connector("c_c3", c_qhsc, "east", c_ahsc, "west", "activation", stroke="stroke"))
    cc.append(b.add_connector("c_c4", c_ahsc, "east", c_ecm, "west", "catalysis", stroke="stroke"))
    add_panel(b, "panel_c", "c", fc, cc, lyr_main, name="Panel c: Kupffer & HSC Fibrogenesis")

    # Panel d: (94, 88, 85, 66) — Multi-Target Therapeutic Convergence
    fd = (94.0, 88.0, 85.0, 66.0)
    cd = add_panel_backdrop(
        b,
        "d",
        fd,
        "Multi-Target MASH Therapeutic Convergence",
        title_x_offset=8.0,
    )
    drug_specs = [
        ("d_inc", "fs_ed_met_triple_glp1_gip_gcgr_agonist", 98.5, SURFACE_CARD, "slot2", "Dual / Triple Incretins", "Weight & DNL ↓"),
        ("d_thr", "fs_ed_met_thr_beta_selective_agonist", 116.5, SURFACE_CARD, "slot5", "THR-β Agonist", "β-Oxidation ↑ · LDL ↓"),
        ("d_fgf", "fs_ed_met_fgf21_fc_fusion_analog", 134.5, SURFACE_CARD, "slot6", "FGF21 Analog", "ER Stress & HSC ↓"),
    ]
    drug_boxes: List[str] = []
    for nid, iid, y0, fill, stroke, ttl, sub in drug_specs:
        box = b.add_shape(f"{nid}_card", "rect", (97.5, y0), 47.0, 14.5, name=ttl, radius_mm=2.0, fill=fill, stroke=stroke, stroke_pt=0.65)
        ic_n = b.add_icon(f"{nid}_ic", iid, (99.2, round(y0 + 1.8, 3)), 10.8)
        t1 = b.add_text(f"{nid}_t1", ttl, (112.0, round(y0 + 5.8, 3)), font_pt=7.2, bold=True, ink=INK_PRIMARY)
        t2 = b.add_text(f"{nid}_t2", sub, (112.0, round(y0 + 10.4, 3)), font_pt=7.0, bold=False, ink=INK_MUTED)
        cd += [box, ic_n, t1, t2]
        drug_boxes.append(box)

    # Convergence outcome card on right
    out_card = b.add_shape(
        "d_out_card",
        "rect",
        (153.5, 107.0),
        22.5,
        34.0,
        name="MASH Resolution Outcome",
        radius_mm=2.2,
        fill=SURFACE_CARD,
        stroke="slot1",
        stroke_pt=0.85,
    )
    out_ic = b.add_icon("d_out_ic", "fs_ed_met_mash_resolution_regression", (158.0, 110.5), 13.5)
    out_t1 = b.add_text("d_out_t1", "MASH\nResolution", (164.75, 129.0), font_pt=7.2, bold=True, ink=INK_PRIMARY, align="center")
    out_t2 = b.add_text("d_out_t2", "Fibrosis ↓", (164.75, 137.8), font_pt=7.0, bold=False, ink=INK_MUTED, align="center")
    cd += [out_card, out_ic, out_t1, out_t2]

    for idx, db in enumerate(drug_boxes):
        cd.append(b.add_connector(f"d_conn_{idx}", db, "east", out_card, "west", "activation", route="curve", stroke="slot1"))

    add_panel(b, "panel_d", "d", fd, cd, lyr_main, name="Panel d: Therapeutic Convergence")

    caption = (
        "Pathobiology and multi-target pharmacotherapy of MASLD and MASH fibrosis. "
        "(a) Hepatic lobular metabolic zonation from periportal Zone 1 (β-oxidation) to pericentral Zone 3 (de novo lipogenesis), "
        "illustrating progression from healthy liver through MASLD steatosis and MASH hepatocyte ballooning to F3/F4 bridging fibrosis. "
        "(b) Hepatocyte free fatty acid (FFA) and hexose influx across the sinusoidal plasma membrane drives SREBP-1c/FASN de novo lipogenesis (DNL), "
        "perilipin-coated lipid droplet expansion, lipotoxic ER stress (IRE1α/PERK UPR), and mitochondrial ROS injury. "
        "(c) Pro-inflammatory Kupffer cells assemble hepatic crown-like structures (TNFα, IL-1β, TGF-β1, PDGF) that transdifferentiate quiescent "
        "hepatic stellate cells (HSCs) into α-SMA+ myofibroblasts depositing COL1A1/3A1 extracellular matrix septa. "
        "(d) Convergence of dual/triple incretin agonists, liver-selective THR-β agonists, and engineered FGF21 analogs toward histologic MASH resolution and fibrosis regression."
    )
    return b.build(), caption


# =============================================================================
# FIGURE 2: MULTI-ORGAN INCRETIN AXIS (cell-2col, 174 x 166 mm)
# =============================================================================
def build_fig_02_incretin(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], str]:
    b = SceneBuilder(
        cat,
        document_id="v3_metab_incretin_multi_organ_axis",
        title="Multi-Organ GLP-1, GIP & Glucagon Receptor Incretin Axis",
        preset="cell-2col",
        height_mm=166.0,
        palette="cell-vibrant",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr_chrome = b.add_layer("layer_chrome", "Figure Header")
    lyr_main = b.add_layer("layer_main", "Manuscript Panels")

    add_header(
        b,
        lyr_chrome,
        "Multi-Organ Incretin Axis: GLP-1, GIP & Glucagon Receptor Integration",
        "Enteroendocrine nutrient sensing, pancreatic β-cell GSIS, central–peripheral protection & agonist efficacy",
    )

    # Panel A: (4, 16, 81, 70) — Gut L/K-Cell Nutrient Sensing & Incretin Secretion
    fa = (4.0, 16.0, 81.0, 70.0)
    ca = add_panel_backdrop(b, "a", fa, "Gut L/K-Cell Nutrient Sensing", title_x_offset=10.5)
    ca += add_pill(
        b,
        "a_lumen",
        (7.5, 25.5),
        74.0,
        8.5,
        "Luminal Glucose (SGLT1) · FFA (FFAR1/4) · Bile Acids (TGR5)",
        SURFACE_CARD,
        stroke="slot2",
        bold=False,
    )
    # Symmetric 3-column intestinal epithelium: K-Cell (duodenum), Enterocyte mucosa, L-Cell (ileum)
    ca.append(b.add_text("a_kcell_l1", "K-Cell (GIP)", (19.0, 39.0), font_pt=7.0, bold=True, ink=INK_PRIMARY, align="center"))
    a_k = b.add_icon("a_kcell", "fs_ed_met_enteroendocrine_k_cell_gip", (13.0, 41.0), 12.0)
    ca.append(a_k)
    ca.append(b.add_text("a_ent_l1", "Enterocyte", (44.5, 39.0), font_pt=7.0, bold=True, ink=INK_PRIMARY, align="center"))
    a_ent = b.add_icon("a_ent", "fs_ed_gut_epithelium", (38.5, 41.0), 12.0)
    ca.append(a_ent)
    ca.append(b.add_text("a_lcell_l1", "L-Cell (GLP-1)", (70.0, 39.0), font_pt=7.0, bold=True, ink=INK_PRIMARY, align="center"))
    a_l = b.add_icon("a_lcell", "fs_ed_met_enteroendocrine_l_cell_glp1", (64.0, 41.0), 12.0)
    ca.append(a_l)

    gip_kids = add_pill(
        b,
        "a_gip",
        (7.5, 68.5),
        23.0,
        13.0,
        "Portal GIP\nActive (1–42)",
        SURFACE_CARD,
        stroke="slot1",
        bold=False,
    )
    ca += gip_kids
    a_gip_box = gip_kids[0]
    a_dpp4, k = add_stage_icon(b, "a_dpp4", "fs_ed_met_dpp4_incretin_cleavage", 44.5, 66.5, 10.5, "DPP-4 Cleave", label_gap_mm=3.0)
    ca += k
    glp_kids = add_pill(
        b,
        "a_glp1",
        (58.5, 68.5),
        23.0,
        13.0,
        "Portal GLP-1\nActive (7–36)",
        SURFACE_CARD,
        stroke="slot3",
        bold=False,
    )
    ca += glp_kids
    a_glp_box = glp_kids[0]

    ca.append(b.add_connector("a_c1", a_k, "south", a_gip_box, "north", "transport", stroke="stroke"))
    ca.append(b.add_connector("a_c2", a_l, "south", a_glp_box, "north", "transport", stroke="stroke"))
    ca.append(b.add_connector("a_c3", a_dpp4, "west", a_gip_box, "east", "inhibition", stroke="slot4"))
    ca.append(b.add_connector("a_c4", a_dpp4, "east", a_glp_box, "west", "inhibition", stroke="slot4"))
    add_panel(b, "panel_a", "A", fa, ca, lyr_main, name="Panel A: Gut L/K-Cell Sensing")

    # Panel B: (89, 16, 81, 70) — Pancreatic β-Cell GLUT2/ATP/K_ATP/Ca2+ GSIS across parametric_membrane
    fb = (89.0, 16.0, 81.0, 70.0)
    cb = add_panel_backdrop(b, "b", fb, "β-Cell GSIS & Incretin Amplification", title_x_offset=10.5)
    cb.append(b.add_text("b_ext1", "Glucose", (101.0, 28.0), font_pt=7.0, bold=True, ink="slot1", align="center"))
    cb.append(b.add_text("b_ext2", "GLP-1 / GIP", (139.0, 28.0), font_pt=7.0, bold=True, ink=INK_TEAL_DARK, align="center"))

    # Membrane at (92.5, 34.5), span 74 mm -> t=0.115 (x=101.0) and t=0.638 (x=139.7; niaid_430 intracellular port at x=139.1)
    b_glut = b.add_icon("b_glut2", "niaid_651", (98.0, 31.5), 6.0, name="GLUT2 Transporter")
    b_glp1r = b.add_icon("b_glp1r", "niaid_430", (136.7, 31.5), 6.0, name="GLP-1R / GIPR GPCR")
    cb += [b_glut, b_glp1r]
    cb.append(
        b.add_membrane(
            "b_mem",
            (92.5, 34.5),
            74.0,
            curve_y=0.0,
            name="β-Cell Plasma Membrane",
            docks=[
                {"gapMm": 6.5, "iconId": b_glut, "side": "left", "t": 0.115},
                {"gapMm": 6.5, "iconId": b_glp1r, "side": "left", "t": 0.638},
            ],
            head="slot1",
            tail="slot2",
            thickness_mm=2.8,
            head_radius_mm=0.45,
            spacing_mm=1.1,
        )
    )
    b_mito, k = add_stage_icon(b, "b_mito", "fs_ed_mitochondrion_cutaway", 101.0, 44.0, 12.0, "Glycolysis", "ATP / ADP ↑", label_gap_mm=3.6, sub_gap_mm=4.2)
    cb += k
    b_katp, k = add_stage_icon(
        b,
        "b_katp",
        "fs_ed_cv_panc_glut2_katp_ca_trigger",
        120.0,
        44.0,
        12.0,
        "K_ATP Close",
        "Ca2+ Influx",
        label_gap_mm=3.6,
        sub_gap_mm=4.8,
        runs_top=[
            make_run("K", bold=True),
            make_run("ATP", bold=True, baseline="sub"),
            make_run(" Close", bold=True),
        ],
        runs_sub=[
            make_run("Ca", ink=INK_MUTED),
            make_run("2+", baseline="super", ink=INK_MUTED),
            make_run(" Influx", ink=INK_MUTED),
        ],
    )
    cb += k
    b_camp, k = add_stage_icon(b, "b_camp", "fs_ed_cv_panc_incretin_glp1_receptor", 139.0, 44.0, 12.0, "cAMP / PKA", "EPAC2 Boost", label_gap_mm=3.6, sub_gap_mm=4.2)
    cb += k
    b_ins, k = add_stage_icon(b, "b_ins", "fs_ed_cv_panc_insulin_exocytosis", 158.0, 44.0, 12.0, "Insulin", "Exocytosis", label_gap_mm=3.6, sub_gap_mm=4.2)
    cb += k
    cb.append(b.add_connector("b_c1", b_glut, "south", b_mito, "north", "transport", stroke="stroke"))
    cb.append(b.add_connector("b_c2", b_mito, "east", b_katp, "west", "activation", stroke="stroke"))
    cb.append(b.add_connector("b_c3", b_glp1r, "intracellular", b_camp, "north", "activation", stroke="stroke"))
    cb.append(b.add_connector("b_c4", b_katp, "east", b_camp, "west", "bidirectional", stroke="stroke"))
    cb.append(b.add_connector("b_c5", b_camp, "east", b_ins, "west", "activation", stroke="stroke"))
    cb += add_pill(
        b,
        "b_foot",
        (92.5, 72.5),
        74.0,
        9.0,
        "Glucose-Dependent Amplification: Low Hypoglycemia Risk",
        SURFACE_CARD,
        stroke="slot3",
        bold=False,
    )
    add_panel(b, "panel_b", "B", fb, cb, lyr_main, name="Panel B: β-Cell GSIS")

    # Panel C: (4, 90, 81, 72) — Central Satiety & Peripheral Organ Protection
    fc = (4.0, 90.0, 81.0, 72.0)
    cc = add_panel_backdrop(b, "c", fc, "Central Satiety & Organ Protection", title_x_offset=10.5)
    c_cns_bg = b.add_shape(
        "c_cns_bg",
        "rect",
        (7.5, 99.5),
        74.0,
        24.5,
        name="CNS Satiety Circuit Box",
        radius_mm=2.0,
        fill=SURFACE_CARD,
        stroke="slot5",
        stroke_pt=0.65,
    )
    cc.append(c_cns_bg)
    c_hyp, k = add_stage_icon(b, "c_hyp", "fs_ed_neu_hypothalamus_pituitary_axis", 25.5, 101.5, 11.5, "Hypothalamus (ARC)", "POMC ↑ · AgRP ↓", label_gap_mm=3.2)
    cc += k
    c_nts, k = add_stage_icon(b, "c_nts", "fs_ed_neu_brainstem_midbrain_pons_medulla", 63.5, 101.5, 11.5, "Hindbrain (AP/NTS)", "Satiety · Emptying ↓", label_gap_mm=3.2)
    cc += k
    cc.append(b.add_connector("c_cns_link", c_hyp, "east", c_nts, "west", "bidirectional", stroke="stroke"))

    # 4 peripheral organ protective arms
    c_fat, k = add_stage_icon(b, "c_fat", "fs_ed_met_beige_brite_adipocyte", 15.5, 134.5, 11.5, "Adipose", "Thermogen. ↑", label_gap_mm=3.4)
    cc += k
    c_liv, k = add_stage_icon(b, "c_liv", "fs_ed_liver_organ", 34.5, 134.5, 11.5, "Liver", "Steatosis ↓", label_gap_mm=3.4)
    cc += k
    c_hrt, k = add_stage_icon(b, "c_hrt", "fs_ed_heart_schematic", 53.5, 134.5, 11.5, "Heart", "MACE ↓", label_gap_mm=3.4)
    cc += k
    c_kid, k = add_stage_icon(b, "c_kid", "fs_ed_kidney_nephron", 72.5, 134.5, 11.5, "Kidney", "Albuminuria ↓", label_gap_mm=3.4)
    cc += k
    cc.append(b.add_connector("c_to_liv", c_cns_bg, "south", c_liv, "north", "activation", route="straight", stroke="stroke"))
    cc.append(b.add_connector("c_to_hrt", c_cns_bg, "south", c_hrt, "north", "activation", route="straight", stroke="stroke"))
    add_panel(b, "panel_c", "C", fc, cc, lyr_main, name="Panel C: Multi-Organ Protection")

    # Panel D: (89, 90, 81, 72) — Mono- vs Dual- vs Tri-Agonist Endpoint Comparison
    fd = (89.0, 90.0, 81.0, 72.0)
    cd = add_panel_backdrop(b, "d", fd, "Mono vs Dual vs Tri-Agonist Endpoints", title_x_offset=10.5)
    # 3 agonist rows with strictly proportional horizontal bars:
    # Body Weight: 1.30 mm/%, Liver Fat: 0.45 mm/%, HbA1c: 14.0 mm/%
    rows = [
        ("d_mono", "fs_ed_met_glp1_receptor_agonist", 101.0, "GLP-1R Mono", [
            ("wt", 19.5, "slot1", "−15% Wt"),
            ("lf", 18.0, "slot3", "−40% Fat"),
            ("a1", 21.0, "slot2", "−1.5% A1c"),
        ]),
        ("d_dual", "fs_ed_met_dual_glp1_gip_coagonist", 119.5, "GLP-1/GIP Dual", [
            ("wt", 27.3, "slot1", "−21% Wt"),
            ("lf", 27.9, "slot3", "−62% Fat"),
            ("a1", 29.4, "slot2", "−2.1% A1c"),
        ]),
        ("d_tri", "fs_ed_met_triple_glp1_gip_gcgr_agonist", 138.0, "GLP-1/GIP/GCG Tri", [
            ("wt", 31.2, "slot1", "−24% Wt"),
            ("lf", 36.9, "slot3", "−82% Fat"),
            ("a1", 30.8, "slot2", "−2.2% A1c"),
        ]),
    ]
    for rkey, iid, y0, rlabel, bars in rows:
        cd.append(b.add_icon(f"{rkey}_ic", iid, (92.0, round(y0 + 1.5, 3)), 10.5))
        cd.append(b.add_text(f"{rkey}_lbl", rlabel, (104.5, round(y0 + 2.8, 3)), font_pt=7.0, bold=True, ink=INK_PRIMARY))
        for bidx, (btag, bw, bcol, bval) in enumerate(bars):
            by = round(y0 + 4.4 + bidx * 3.8, 3)
            cd.append(
                b.add_shape(
                    f"{rkey}_{btag}_bar",
                    "rect",
                    (104.5, by),
                    bw,
                    2.6,
                    name=f"{rlabel} {btag}",
                    radius_mm=0.8,
                    fill=bcol,
                    stroke=None,
                    stroke_pt=0.25,
                )
            )
            cd.append(
                b.add_text(
                    f"{rkey}_{btag}_val",
                    bval,
                    (round(104.5 + bw + 1.5, 3), round(by + 2.2, 3)),
                    font_pt=7.0,
                    bold=False,
                    ink=INK_PRIMARY,
                )
            )

    # Compact legend at bottom of Panel D
    cd.append(b.add_shape("d_leg1_s", "rect", (93.0, 155.8), 3.0, 2.5, radius_mm=0.5, fill="slot1", stroke=None, stroke_pt=0.2))
    cd.append(b.add_text("d_leg1_t", "Body Weight", (97.2, 158.0), font_pt=7.0, ink=INK_MUTED))
    cd.append(b.add_shape("d_leg2_s", "rect", (121.0, 155.8), 3.0, 2.5, radius_mm=0.5, fill="slot3", stroke=None, stroke_pt=0.2))
    cd.append(b.add_text("d_leg2_t", "Liver Fat", (125.2, 158.0), font_pt=7.0, ink=INK_MUTED))
    cd.append(b.add_shape("d_leg3_s", "rect", (144.5, 155.8), 3.0, 2.5, radius_mm=0.5, fill="slot2", stroke=None, stroke_pt=0.2))
    cd.append(b.add_text("d_leg3_t", "HbA1c", (148.7, 158.0), font_pt=7.0, ink=INK_MUTED))

    add_panel(b, "panel_d", "D", fd, cd, lyr_main, name="Panel D: Agonist Efficacy Comparison")

    caption = (
        "Multi-organ incretin physiology and mono-, dual-, and tri-agonist pharmacology. "
        "(A) Postprandial luminal glucose (SGLT1), fatty acids (FFAR1/4), and bile acids (TGR5) stimulate duodenal K-cells and ileal L-cells to secrete GIP(1–42) and GLP-1(7–36) into portal circulation, subject to rapid DPP-4 inactivation. "
        "(B) In pancreatic β-cells, GLUT2 glucose uptake elevates the mitochondrial ATP/ADP ratio, closing K_ATP channels to trigger Ca2+ influx; GLP-1R/GIPR signaling amplifies cAMP/PKA/EPAC2 to potentiate glucose-dependent insulin granule exocytosis. "
        "(C) Central hypothalamic arcuate (POMC/AgRP) and hindbrain (AP/NTS) satiety circuits couple with adipose thermogenesis, hepatic steatosis clearance, cardioprotection (MACE reduction), and renoprotection. "
        "(D) Comparative clinical efficacy across GLP-1R mono-agonists, GLP-1R/GIPR dual co-agonists, and GLP-1R/GIPR/GCGR tri-agonists on body weight, liver fat, and HbA1c endpoints."
    )
    return b.build(), caption


# =============================================================================
# FIGURE 3: CELLULAR SENESCENCE, SASP & SENOLYTICS (science-2col, 121 x 196 mm)
# Note: JOURNAL_SPECS["science-2col"]["widthMm"] == 121, labelCase == "upper"
# =============================================================================
def build_fig_03_senescence(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], str]:
    b = SceneBuilder(
        cat,
        document_id="v3_aging_senescence_sasp_senolytics",
        title="Cellular Senescence, SASP Secretome & Senotherapeutic Strategies",
        preset="science-2col",
        height_mm=196.0,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr_chrome = b.add_layer("layer_chrome", "Figure Header")
    lyr_main = b.add_layer("layer_main", "Manuscript Panels")

    add_header(
        b,
        lyr_chrome,
        "Cellular Senescence, SASP & Senotherapeutics",
        "Telomere DDR arrest, hallmarks, immune clearance & senolytic targeting",
        title_pt=9.0,
    )

    # Panel A: (4, 16, 113, 41) — Telomere Attrition (parametric_dna), DDR & p16/p21 Arrest
    fa = (4.0, 16.0, 113.0, 41.0)
    ca = add_panel_backdrop(b, "a", fa, "Telomere Attrition, DDR & Cell-Cycle Arrest", title_x_offset=8.5)
    a_dna = b.add_dna(
        "a_telomere_dna",
        (7.5, 35.5),
        span_x=22.5,
        name="Shortened Telomere B-DNA",
        pitch_mm=7.5,
        amplitude_mm=2.4,
        strands=("slot1", "slot6"),
    )
    ca.append(a_dna)
    ca.append(b.add_text("a_dna_l1", "Telomere Attrition", (18.75, 45.8), font_pt=7.0, bold=True, ink=INK_PRIMARY, align="center"))
    ca.append(b.add_text("a_dna_l2", "Uncapped T-Loop", (18.75, 50.0), font_pt=7.0, ink=INK_MUTED, align="center"))

    ddr_kids = add_pill(b, "a_ddr", (38.0, 29.0), 21.0, 13.0, "DDR Axis\nATM / ATR", SURFACE_CARD, stroke="slot2", bold=False)
    ca += ddr_kids
    a_ddr_box = ddr_kids[0]

    p21_kids = add_pill(
        b,
        "a_p21",
        (64.5, 25.5),
        23.5,
        10.5,
        "p53 → p21CIP1",
        SURFACE_CARD,
        stroke="slot6",
        runs=[
            make_run("p53 → p21", bold=True),
            make_run("CIP1", bold=True, baseline="super"),
        ],
    )
    ca += p21_kids
    a_p21_box = p21_kids[0]

    p16_kids = add_pill(
        b,
        "a_p16",
        (64.5, 39.5),
        23.5,
        10.5,
        "p16INK4a → RB",
        SURFACE_CARD,
        stroke="slot6",
        runs=[
            make_run("p16", bold=True),
            make_run("INK4a", bold=True, baseline="super"),
            make_run(" → RB", bold=True),
        ],
    )
    ca += p16_kids
    a_p16_box = p16_kids[0]

    a_arr, k = add_stage_icon(b, "a_arrest", "fs_ed_org_div_g0_quiescence", 104.0, 28.0, 12.0, "Cell-Cycle", "G1/G2 Arrest", label_gap_mm=3.4)
    ca += k

    ca.append(b.add_connector("a_c1", a_dna, "east", a_ddr_box, "west", "activation", stroke="stroke"))
    ca.append(b.add_connector("a_c2", a_ddr_box, "east", a_p21_box, "west", "activation", route="curve", stroke="stroke"))
    ca.append(b.add_connector("a_c3", a_ddr_box, "east", a_p16_box, "west", "activation", route="curve", stroke="stroke"))
    ca.append(b.add_connector("a_c4", a_p21_box, "east", a_arr, "west", "activation", route="curve", stroke="stroke"))
    ca.append(b.add_connector("a_c5", a_p16_box, "east", a_arr, "west", "activation", route="curve", stroke="stroke"))
    add_panel(b, "panel_a", "A", fa, ca, lyr_main, name="Panel A: Telomere DDR & Arrest")

    # Panel B: (4, 61, 113, 42) — Senescent Cell Hallmarks & SASP Secretome
    fb = (4.0, 61.0, 113.0, 42.0)
    cb = add_panel_backdrop(b, "b", fb, "Senescent Cell Hallmarks & SASP Secretome", title_x_offset=8.5)
    b_lyso, k = add_stage_icon(b, "b_lyso", "fs_ed_org_endo_lysosome_acidic", 19.0, 71.0, 12.5, "SA-β-gal⁺", "Lysosome ↑", label_gap_mm=3.5)
    cb += k
    b_lam, k = add_stage_icon(b, "b_lamin", "fs_ed_org_nuc_progeria_wrinkled", 46.5, 71.0, 12.5, "Lamin B1 ↓", "SAHF · Blebs", label_gap_mm=3.5)
    cb += k
    b_cgas, k = add_stage_icon(b, "b_cgas", "fs_ed_org_nuc_cgas_micronucleus", 74.0, 71.0, 12.5, "cGAS–STING", "Cytosolic CCF", label_gap_mm=3.5)
    cb += k
    b_sasp, k = add_stage_icon(b, "b_sasp", "fs_ed_sig_senescence_sasp_field", 101.5, 71.0, 12.5, "SASP Factors", "IL-6 · MMPs", label_gap_mm=3.5)
    cb += k
    cb.append(b.add_connector("b_c1", b_lam, "east", b_cgas, "west", "activation", stroke="stroke"))
    cb.append(b.add_connector("b_c2", b_cgas, "east", b_sasp, "west", "stimulation", stroke="stroke"))
    add_panel(b, "panel_b", "B", fb, cb, lyr_main, name="Panel B: Senescent Hallmarks")

    # Panel C: (4, 107, 113, 41) — Paracrine Bystander Fibrosis vs Immune Clearance
    fc = (4.0, 107.0, 113.0, 41.0)
    cc = add_panel_backdrop(b, "c", fc, "Paracrine Fibrosis vs Immune Clearance", title_x_offset=8.5)
    cc.append(b.add_shape("c_left_bg", "rect", (7.0, 116.0), 50.5, 29.0, name="Bystander Fibrosis Box", radius_mm=2.0, fill=SURFACE_CARD, stroke="slot6", stroke_pt=0.65))
    cc.append(b.add_shape("c_right_bg", "rect", (60.5, 116.0), 53.5, 29.0, name="Immune Clearance Box", radius_mm=2.0, fill=SURFACE_CARD, stroke="slot3", stroke_pt=0.65))

    c_sen, k = add_stage_icon(b, "c_sen", "fs_ed_senescent_cell", 18.5, 119.5, 11.5, "Senescent Cell", "Chronic SASP", label_gap_mm=3.2)
    cc += k
    c_fib, k = add_stage_icon(b, "c_fib", "fs_ed_sig_macrophage_fibroblast_loop", 45.5, 119.5, 11.5, "Bystander", "Tissue Fibrosis", label_gap_mm=3.2)
    cc += k
    cc.append(b.add_connector("c_c1", c_sen, "east", c_fib, "west", "activation", stroke="stroke"))

    c_nk, k = add_stage_icon(b, "c_nk", "fs_ed_nk_cell", 69.5, 119.5, 10.5, "NK Cell", "NKG2D", label_gap_mm=3.4)
    cc += k
    c_mac, k = add_stage_icon(b, "c_mac", "fs_ed_macrophage_cell", 87.2, 119.5, 10.5, "Macrophage", "Phagocyte", label_gap_mm=3.4)
    cc += k
    c_clr, k = add_stage_icon(b, "c_clr", "fs_ed_sig_apoptotic_body_clearance", 105.0, 119.5, 10.5, "Clearance", "Homeostasis", label_gap_mm=3.4)
    cc += k
    cc.append(b.add_connector("c_c2", c_nk, "east", c_mac, "west", "stimulation", stroke="stroke"))
    cc.append(b.add_connector("c_c3", c_mac, "east", c_clr, "west", "catalysis", stroke="stroke"))
    add_panel(b, "panel_c", "C", fc, cc, lyr_main, name="Panel C: Fibrosis vs Immune Clearance")

    # Panel D: (4, 152, 113, 40) — Senolytic Apoptosis vs Senomorphic SASP Suppression
    fd = (4.0, 152.0, 113.0, 40.0)
    cd = add_panel_backdrop(b, "d", fd, "Senolytic vs Senomorphic Strategies", title_x_offset=8.5)
    cd.append(b.add_shape("d_left_bg", "rect", (7.0, 161.0), 50.5, 28.0, name="Senolytics Box", radius_mm=2.0, fill=SURFACE_CARD, stroke="slot1", stroke_pt=0.65))
    cd.append(b.add_shape("d_right_bg", "rect", (60.5, 161.0), 53.5, 28.0, name="Senomorphics Box", radius_mm=2.0, fill=SURFACE_CARD, stroke="slot2", stroke_pt=0.65))

    cd.append(b.add_text("d_l_hdr", "Senolytics (D+Q, Navitoclax)", (32.25, 165.4), font_pt=7.0, bold=True, ink="slot1", align="center"))
    d_bax, k = add_stage_icon(b, "d_bax", "fs_ed_org_mito_bax_bak_pore", 19.0, 168.0, 10.5, "BCL-2/xL ⊣", "BAX/BAK Pore", label_gap_mm=3.0)
    cd += k
    d_apo, k = add_stage_icon(b, "d_apo", "fs_ed_apoptotic_cell", 45.5, 168.0, 10.5, "Apoptosis", "Cell Removal", label_gap_mm=3.0)
    cd += k
    cd.append(b.add_connector("d_c1", d_bax, "east", d_apo, "west", "activation", stroke="stroke"))

    cd.append(b.add_text("d_r_hdr", "Senomorphics (Rapamycin, JAKi)", (87.25, 165.4), font_pt=7.0, bold=True, ink=INK_RUST_DARK, align="center"))
    d_rap, k = add_stage_icon(b, "d_rap", "fs_ed_sig_rapamycin_fkbp12_block", 74.0, 168.0, 10.5, "mTOR/NF-κB ⊣", "JAK–STAT ⊣", label_gap_mm=3.0)
    cd += k
    d_sm, k = add_stage_icon(b, "d_sm", "fs_ed_small_molecule", 100.5, 168.0, 10.5, "SASP Blunted", "Viable Cell", label_gap_mm=3.0)
    cd += k
    cd.append(b.add_connector("d_c2", d_rap, "east", d_sm, "west", "activation", stroke="stroke"))
    add_panel(b, "panel_d", "D", fd, cd, lyr_main, name="Panel D: Senolytic vs Senomorphic")

    caption = (
        "Molecular drivers, hallmarks, tissue consequences, and therapeutic targeting of cellular senescence. "
        "(A) Replicative telomere attrition (open 130° B-DNA duplex, 10.5 bp/turn) activates ATM/ATR DNA damage response (DDR) signaling, "
        "engaging p53–p21CIP1 and p16INK4a–RB pathways to enforce stable G1/G2 cell-cycle arrest. "
        "(B) Senescent cells accumulate expanded SA-β-gal+ lysosomes, lose nuclear Lamin B1 with SAHF chromatin remodeling, "
        "release cytosolic chromatin fragments (CCFs) that trigger cGAS–STING, and secrete a pro-inflammatory SASP (IL-6, MMPs). "
        "(C) Persistent SASP promotes paracrine bystander senescence and tissue fibrosis, whereas NKG2D+ NK cells and phagocytic macrophages execute immune surveillance clearance. "
        "(D) Senolytics (dasatinib + quercetin, navitoclax) inhibit BCL-2/xL survival proteins to induce BAX/BAK-mediated apoptosis, whereas senomorphics (rapamycin, JAK inhibitors) blunt SASP signaling."
    )
    return b.build(), caption


# =============================================================================
# FIGURE 4: mTORC1, AMPK, AUTOPHAGY & MITOPHAGY (nature-2col, 183 x 158 mm)
# =============================================================================
def build_fig_04_mtor_mitophagy(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], str]:
    b = SceneBuilder(
        cat,
        document_id="v3_aging_mtor_ampk_mitophagy",
        title="mTORC1–AMPK Nutrient Sensing, Autophagic Flux & PINK1/Parkin Mitophagy",
        preset="nature-2col",
        height_mm=158.0,
        palette="nature-pastel",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr_chrome = b.add_layer("layer_chrome", "Figure Header")
    lyr_main = b.add_layer("layer_main", "Manuscript Panels")

    add_header(
        b,
        lyr_chrome,
        "Nutrient sensing, autophagic flux & mitophagy in cellular aging",
        "Lysosomal mTORC1–AMPK–SIRT1 switch, ULK1/Beclin-1 macroautophagy, PINK1/Parkin mitophagy & geroprotective axis",
    )

    # Panel a: (4, 16, 85, 68) — Lysosomal Ragulator/mTORC1 vs AMPK/SIRT1 across parametric_membrane
    fa = (4.0, 16.0, 85.0, 68.0)
    ca = add_panel_backdrop(b, "a", fa, "Lysosomal mTORC1 vs AMPK–SIRT1 Switch", title_x_offset=8.0)
    ca.append(
        b.add_text(
            "a_lumen_lbl",
            "Lysosomal Lumen: Amino Acids (Arg/Leu) & H⁺",
            (46.5, 28.0),
            font_pt=7.0,
            italic=True,
            ink=INK_MUTED,
            align="center",
        )
    )
    # Membrane at (8.0, 34.5), span 77 mm; dock niaid_431 (128x256, width=4.2 -> height=8.4) at t=0.123 (x=17.5, aligned with a_rag)
    a_vatp = b.add_icon("a_vatpase", "niaid_431", (15.4, 30.3), 4.2, name="v-ATPase / SLC38A9")
    ca.append(a_vatp)
    ca.append(
        b.add_membrane(
            "a_mem",
            (8.0, 34.5),
            77.0,
            curve_y=0.0,
            name="Lysosomal Lipid Bilayer",
            docks=[{"gapMm": 5.2, "iconId": a_vatp, "side": "left", "t": 0.123}],
            head="slot1",
            tail="slot5",
            thickness_mm=2.8,
            head_radius_mm=0.45,
            spacing_mm=1.1,
        )
    )
    a_rag, k = add_stage_icon(b, "a_rag", "fs_ed_sig_ragulator_rag_lysosome", 17.5, 44.5, 12.5, "Ragulator", "RagA/B–GTP")
    ca += k
    a_mtor, k = add_stage_icon(b, "a_mtor", "fs_ed_sig_mtorc1_raptor_complex", 37.0, 44.5, 12.5, "mTORC1", "Anabolism ↑")
    ca += k
    a_ampk, k = add_stage_icon(b, "a_ampk", "fs_ed_sig_ampk_energy_sensor", 56.5, 44.5, 12.5, "AMPK", "AMP/ATP ↑")
    ca += k
    a_sirt, k = add_stage_icon(b, "a_sirt", "fs_ed_met_sirt1_pgc1a_deacetylation", 76.0, 44.5, 12.5, "SIRT1", "NAD⁺ Sensor")
    ca += k
    ca.append(b.add_connector("a_c0", a_vatp, "intracellular", a_rag, "north", "activation", stroke="stroke"))
    ca.append(b.add_connector("a_c1", a_rag, "east", a_mtor, "west", "activation", stroke="stroke"))
    ca.append(b.add_connector("a_c2", a_ampk, "west", a_mtor, "east", "inhibition", stroke="slot2"))
    ca.append(b.add_connector("a_c3", a_sirt, "west", a_ampk, "east", "activation", stroke="stroke"))
    ca += add_pill(
        b,
        "a_foot",
        (8.0, 71.0),
        77.0,
        9.0,
        "Fed: mTORC1 Blocks ULK1 · Stress: AMPK / SIRT1 Activate Flux",
        SURFACE_CARD,
        stroke="slot1",
        bold=False,
    )
    add_panel(b, "panel_a", "a", fa, ca, lyr_main, name="Panel a: Lysosomal mTORC1 vs AMPK")

    # Panel b: (94, 16, 85, 68) — ULK1 / Beclin-1 Autophagosome Biogenesis & Autolysosome Flux
    fb = (94.0, 16.0, 85.0, 68.0)
    cb = add_panel_backdrop(
        b,
        "b",
        fb,
        "ULK1 / Beclin-1 Autophagic Flux",
        title_x_offset=8.0,
        subtitle="Initiation, phagophore nucleation & autolysosomal flux",
    )
    b_ulk, k = add_stage_icon(b, "b_ulk1", "fs_ed_sig_ulk1_autophagy_init", 105.0, 32.0, 13.0, "ULK1 Complex", "ATG13·FIP200")
    cb += k
    b_bec, k = add_stage_icon(b, "b_beclin", "fs_ed_org_endo_omegasome_er", 125.5, 32.0, 13.0, "Beclin-1", "VPS34 PI3P")
    cb += k
    b_auto, k = add_stage_icon(b, "b_auto", "fs_ed_autophagosome", 146.3, 32.0, 13.0, "Autophagosome", "LC3-II · p62")
    cb += k
    b_lyso, k = add_stage_icon(b, "b_autolyso", "fs_ed_org_endo_autolysosome_active", 167.8, 32.0, 13.0, "Autolysosome", "Cargo Recycle")
    cb += k
    cb.append(b.add_connector("b_c1", b_ulk, "east", b_bec, "west", "activation", stroke="stroke"))
    cb.append(b.add_connector("b_c2", b_bec, "east", b_auto, "west", "catalysis", stroke="stroke"))
    cb.append(b.add_connector("b_c3", b_auto, "east", b_lyso, "west", "transport", stroke="stroke"))
    cb += add_pill(
        b,
        "b_foot",
        (98.0, 68.5),
        77.0,
        11.0,
        "TFEB Nuclear Import → Lysosomal Biogenesis & Proteostasis",
        SURFACE_CARD,
        stroke="slot3",
        bold=False,
    )
    add_panel(b, "panel_b", "b", fb, cb, lyr_main, name="Panel b: Autophagic Flux")

    # Panel c: (4, 88, 85, 66) — PINK1/Parkin Ubiquitin-Tagged Mitophagy
    fc = (4.0, 88.0, 85.0, 66.0)
    cc = add_panel_backdrop(
        b,
        "c",
        fc,
        "PINK1 / Parkin Selective Mitophagy",
        title_x_offset=8.0,
        subtitle="Depolarized organelle recognition, phospho-Ub tagging & clearance",
    )
    c_dmg, k = add_stage_icon(b, "c_dmg", "fs_ed_org_mito_punctate_stress", 15.5, 104.5, 13.0, "Damaged Mito", "ΔΨm ↓ · ROS ↑")
    cc += k
    c_pp, k = add_stage_icon(b, "c_pink", "fs_ed_org_mito_pink1_parkin", 36.2, 104.5, 13.0, "PINK1/Parkin", "OMM Stabilized")
    cc += k
    c_ub, k = add_stage_icon(b, "c_ub", "fs_ed_ubiquitin_chain", 56.8, 104.5, 13.0, "pSer65-Ub", "OPTN · NDP52")
    cc += k
    c_eng, k = add_stage_icon(b, "c_engulf", "fs_ed_org_mito_mitophagy_engulf", 77.5, 104.5, 13.0, "Mitophagy", "LC3 Engulfment")
    cc += k
    cc.append(b.add_connector("c_c1", c_dmg, "east", c_pp, "west", "activation", stroke="stroke"))
    cc.append(b.add_connector("c_c2", c_pp, "east", c_ub, "west", "catalysis", stroke="stroke"))
    cc.append(b.add_connector("c_c3", c_ub, "east", c_eng, "west", "activation", stroke="stroke"))
    cc += add_pill(
        b,
        "c_foot",
        (8.0, 139.0),
        77.0,
        11.0,
        "Prevents mtDNA Leakage & Inflammaging; Preserves OXPHOS",
        SURFACE_CARD,
        stroke="slot1",
        bold=False,
    )
    add_panel(b, "panel_c", "c", fc, cc, lyr_main, name="Panel c: PINK1/Parkin Mitophagy")

    # Panel d: (94, 88, 85, 66) — Dietary Restriction, NAD+ Salvage & Rapalog Healthspan Axis
    fd = (94.0, 88.0, 85.0, 66.0)
    cd = add_panel_backdrop(b, "d", fd, "Geroprotective Healthspan Axis", title_x_offset=8.0)
    interventions = [
        ("d_dr", "fs_ed_met_caloric_restriction_tre_fasting", 98.5, SURFACE_CARD, "slot3", "Dietary Restriction", "AMPK ↑ · Autophagy ↑"),
        ("d_nad", "fs_ed_met_nad_salvage_nampt_cycle", 116.5, SURFACE_CARD, "slot1", "NAD⁺ Salvage (NMN)", "NAMPT · SIRT1/3 ↑"),
        ("d_rap", "fs_ed_sig_rapamycin_fkbp12_block", 134.5, SURFACE_CARD, "slot4", "Rapalogs (Sirolimus)", "mTORC1 ⊣ · ULK1 ↑"),
    ]
    int_boxes: List[str] = []
    for nid, iid, y0, fill, stroke, ttl, sub in interventions:
        box = b.add_shape(f"{nid}_card", "rect", (97.5, y0), 47.0, 14.5, name=ttl, radius_mm=2.0, fill=fill, stroke=stroke, stroke_pt=0.65)
        ic_n = b.add_icon(f"{nid}_ic", iid, (99.2, round(y0 + 1.8, 3)), 10.8)
        t1 = b.add_text(f"{nid}_t1", ttl, (112.0, round(y0 + 5.8, 3)), font_pt=7.2, bold=True, ink=INK_PRIMARY)
        t2 = b.add_text(f"{nid}_t2", sub, (112.0, round(y0 + 10.4, 3)), font_pt=7.0, bold=False, ink=INK_MUTED)
        cd += [box, ic_n, t1, t2]
        int_boxes.append(box)

    hs_card = b.add_shape(
        "d_hs_card",
        "rect",
        (153.5, 107.0),
        22.5,
        34.0,
        name="Healthspan Outcome",
        radius_mm=2.2,
        fill=SURFACE_CARD,
        stroke="slot1",
        stroke_pt=0.85,
    )
    hs_ic = b.add_icon("d_hs_ic", "fs_ed_mitochondrion_cutaway", (158.0, 110.5), 13.5)
    hs_t1 = b.add_text("d_hs_t1", "Healthspan\nExtension", (164.75, 129.0), font_pt=7.2, bold=True, ink=INK_PRIMARY, align="center")
    hs_t2 = b.add_text("d_hs_t2", "OXPHOS ↑", (164.75, 137.8), font_pt=7.0, bold=False, ink=INK_MUTED, align="center")
    cd += [hs_card, hs_ic, hs_t1, hs_t2]

    for idx, ib in enumerate(int_boxes):
        cd.append(b.add_connector(f"d_conn_{idx}", ib, "east", hs_card, "west", "activation", route="curve", stroke="slot1"))

    add_panel(b, "panel_d", "d", fd, cd, lyr_main, name="Panel d: Geroprotective Axis")

    caption = (
        "Nutrient-sensing switches, macroautophagy, and selective mitophagy governing cellular healthspan. "
        "(a) At the lysosomal lipid bilayer, v-ATPase/SLC38A9 amino-acid sensing recruits Ragulator–Rag to activate anabolic mTORC1, "
        "whereas low-energy stress activates AMPK and NAD+-dependent SIRT1 to inhibit mTORC1 and derepress catabolic quality control. "
        "(b) ULK1–ATG13–FIP200 initiation and Beclin-1/VPS34 omegasome nucleation drive LC3-II/p62 autophagosome maturation and autolysosomal cargo recycling, supported by TFEB lysosomal biogenesis. "
        "(c) Loss of mitochondrial membrane potential (ΔΨm) stabilizes PINK1 on the outer mitochondrial membrane to recruit Parkin, generating pSer65-polyubiquitin chains recognized by OPTN/NDP52 for mitophagosome engulfment. "
        "(d) Dietary restriction, NAMPT/NMN NAD+ salvage, and rapalog mTORC1 inhibition converge on mitochondrial resilience, proteostasis, and healthspan extension."
    )
    return b.build(), caption


# =============================================================================
# STRICT GEOMETRIC, TYPOGRAPHIC, OVERLAP & CROSSING QA VERIFIER
# =============================================================================
def _estimate_text_bbox(node: Dict[str, Any]) -> Tuple[float, float, float, float]:
    """Conservative Arimo bounding box in mm (x0, y0, x1, y1)."""
    pt = float(node["fontPt"])
    em = pt * PT_TO_MM
    full_text = "".join(r["text"] for r in node["runs"])
    lines = full_text.split("\n")
    max_chars = max(len(ln) for ln in lines)
    # Conservative width estimate for Arimo proportional glyphs (0.50 em avg, 0.54 em bold)
    is_bold = any(r.get("bold") for r in node["runs"])
    char_w = em * (0.52 if is_bold else 0.47)
    w = max_chars * char_w
    ox, oy = float(node["originMm"][0]), float(node["originMm"][1])
    align = node["align"]
    if align == "center":
        x0, x1 = ox - w / 2.0, ox + w / 2.0
    elif align == "right":
        x0, x1 = ox - w, ox
    else:
        x0, x1 = ox, ox + w
    line_adv = 1.2 * em
    y0 = oy - 0.80 * em
    y1 = oy + (len(lines) - 1) * line_adv + 0.25 * em
    return (x0, y0, x1, y1)


def _node_bbox(node: Dict[str, Any], catalog: Dict[str, Dict[str, Any]]) -> Optional[Tuple[float, float, float, float]]:
    t = node["type"]
    if t == "text":
        return _estimate_text_bbox(node)
    if t == "icon":
        ic = catalog[node["iconId"]]
        w = float(node["widthMm"])
        h = w * float(ic["viewbox_height"]) / float(ic["viewbox_width"])
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        return (x, y, x + w, y + h)
    if t == "shape":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        return (x, y, x + float(node["widthMm"]), y + float(node["heightMm"]))
    if t == "parametric_membrane":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        seg0 = node["spine"]["segments"][0]
        span = float(seg0["end"][0])
        ht = float(node["thicknessMm"]) / 2.0
        return (x, y - ht, x + span, y + ht)
    if t == "parametric_dna":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        seg0 = node["spine"]["segments"][0]
        span = float(seg0["end"][0])
        amp = float(node["amplitudeMm"])
        return (x, y - amp, x + span, y + amp)
    return None


def _rects_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], tol: float = 0.05) -> bool:
    return (a[0] + tol < b[2]) and (b[0] + tol < a[2]) and (a[1] + tol < b[3]) and (b[1] + tol < a[3])


def _port_point(node: Dict[str, Any], port: str, catalog: Dict[str, Dict[str, Any]]) -> Tuple[float, float]:
    bb = _node_bbox(node, catalog)
    assert bb is not None, f"Cannot resolve port on {node['id']}"
    x0, y0, x1, y1 = bb
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if port == "north" or port == "extracellular":
        return (cx, y0)
    if port == "south" or port == "intracellular":
        return (cx, y1)
    if port == "west":
        return (x0, cy)
    if port == "east":
        return (x1, cy)
    return (cx, cy)


def _seg_intersects_rect(
    p1: Tuple[float, float], p2: Tuple[float, float], r: Tuple[float, float, float, float]
) -> bool:
    """Liang-Barsky segment-vs-AABB intersection check (interior only)."""
    x0, y0, x1, y1 = r
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    t0, t1 = 0.0, 1.0
    for p, q in (
        (-dx, p1[0] - x0),
        (dx, x1 - p1[0]),
        (-dy, p1[1] - y0),
        (dy, y1 - p1[1]),
    ):
        if abs(p) < 1e-12:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                if t > t1:
                    return False
                if t > t0:
                    t0 = t
            else:
                if t < t0:
                    return False
                if t < t1:
                    t1 = t
    return t0 + 1e-3 < t1


def _segments_intersect(
    p1: Tuple[float, float], p2: Tuple[float, float], p3: Tuple[float, float], p4: Tuple[float, float]
) -> bool:
    """Proper interior segment intersection test (excluding shared endpoints)."""
    def ccw(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
        return (c[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (c[0] - a[0])

    # Ignore shared endpoints
    for u in (p1, p2):
        for v in (p3, p4):
            if math.hypot(u[0] - v[0], u[1] - v[1]) < 0.25:
                return False
    d1 = ccw(p1, p3, p4)
    d2 = ccw(p2, p3, p4)
    d3 = ccw(p1, p2, p3)
    d4 = ccw(p1, p2, p4)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def run_layout_qa(doc: Dict[str, Any], catalog: Dict[str, Dict[str, Any]], caption: str) -> Dict[str, Any]:
    """Assert V3 publication polish standards: node count, >=7pt font, >=4mm margin, 0 overlaps, 0 crossings."""
    nodes = doc["nodes"]
    n_nodes = len(nodes)
    assert 40 <= n_nodes <= 110, f"{doc['documentId']}: nodeCount={n_nodes} outside [40, 110]"

    ab_w = float(doc["artboard"]["widthMm"])
    ab_h = float(doc["artboard"]["heightMm"])
    margin = 4.0

    # 1. Check font >= 7 pt and outer margins >= 4 mm
    min_font = 999.0
    for nid, n in nodes.items():
        if n["type"] == "text":
            min_font = min(min_font, float(n["fontPt"]))
            assert float(n["fontPt"]) >= 7.0, f"{doc['documentId']}: {nid} fontPt={n['fontPt']} < 7.0"
        if n["type"] == "group" and n["panel"] is not None:
            fr = n["panel"]["frame"]
            assert fr["x"] >= margin - 1e-6, f"{doc['documentId']}: panel {nid} left margin < 4mm"
            assert fr["y"] >= margin - 1e-6, f"{doc['documentId']}: panel {nid} top margin < 4mm"
            assert fr["x"] + fr["w"] <= ab_w - margin + 1e-6, f"{doc['documentId']}: panel {nid} right margin < 4mm"
            assert fr["y"] + fr["h"] <= ab_h - margin + 1e-6, f"{doc['documentId']}: panel {nid} bottom margin < 4mm"
        elif n["type"] in ("icon", "text", "shape", "parametric_membrane", "parametric_dna"):
            bb = _node_bbox(n, catalog)
            assert bb is not None
            assert bb[0] >= margin - 0.15 and bb[1] >= margin - 0.15, (
                f"{doc['documentId']}: {nid} bbox {bb} violates top/left 4mm margin"
            )
            assert bb[2] <= ab_w - margin + 0.15 and bb[3] <= ab_h - margin + 0.15, (
                f"{doc['documentId']}: {nid} bbox {bb} violates right/bottom 4mm margin ({ab_w}x{ab_h})"
            )

    # 2. Panel containment, text/icon/badge overlap check, connector crossing check
    total_crossings = 0
    for gid, grp in nodes.items():
        if grp["type"] != "group" or grp["panel"] is None:
            continue
        fr = grp["panel"]["frame"]
        fx0, fy0, fx1, fy1 = fr["x"], fr["y"], fr["x"] + fr["w"], fr["y"] + fr["h"]
        # Panel badge reserved top-left box (oy is text baseline)
        lbl_mm = float(grp["panel"]["labelPt"]) * PT_TO_MM
        ox, oy = grp["panel"]["offsetMm"]
        badge_bb = (fx0 + ox, fy0 + oy - 0.85 * lbl_mm, fx0 + ox + lbl_mm * 0.9, fy0 + oy + 0.25 * lbl_mm)

        text_bbs: List[Tuple[str, Tuple[float, float, float, float]]] = []
        icon_bbs: List[Tuple[str, Tuple[float, float, float, float]]] = []
        conns: List[Tuple[str, Tuple[float, float], Tuple[float, float]]] = []

        for cid in grp["children"]:
            cn = nodes[cid]
            if cn["type"] == "connector":
                p1 = _port_point(nodes[cn["from"]["nodeId"]], cn["from"]["port"], catalog)
                p2 = _port_point(nodes[cn["to"]["nodeId"]], cn["to"]["port"], catalog)
                conns.append((cid, p1, p2))
                continue
            bb = _node_bbox(cn, catalog)
            if bb is None:
                continue
            # Strictly inside panel frame
            assert bb[0] >= fx0 - 0.1 and bb[1] >= fy0 - 0.1 and bb[2] <= fx1 + 0.1 and bb[3] <= fy1 + 0.1, (
                f"{doc['documentId']}: child {cid} bbox {bb} overflows panel {gid} {(fx0, fy0, fx1, fy1)}"
            )
            if cn["type"] == "text":
                assert not _rects_overlap(bb, badge_bb), (
                    f"{doc['documentId']}: text {cid} {bb} overlaps panel badge {gid} {badge_bb}"
                )
                text_bbs.append((cid, bb))
            elif cn["type"] == "icon":
                assert not _rects_overlap(bb, badge_bb), (
                    f"{doc['documentId']}: icon {cid} {bb} overlaps panel badge {gid} {badge_bb}"
                )
                icon_bbs.append((cid, bb))

        # Pairwise text-text overlaps
        for i in range(len(text_bbs)):
            for j in range(i + 1, len(text_bbs)):
                assert not _rects_overlap(text_bbs[i][1], text_bbs[j][1]), (
                    f"{doc['documentId']}: text overlap {text_bbs[i][0]} {text_bbs[i][1]} vs {text_bbs[j][0]} {text_bbs[j][1]}"
                )
        # Pairwise icon-icon overlaps
        for i in range(len(icon_bbs)):
            for j in range(i + 1, len(icon_bbs)):
                assert not _rects_overlap(icon_bbs[i][1], icon_bbs[j][1]), (
                    f"{doc['documentId']}: icon overlap {icon_bbs[i][0]} {icon_bbs[i][1]} vs {icon_bbs[j][0]} {icon_bbs[j][1]}"
                )
        # Pairwise text-icon overlaps
        for tid, tbb in text_bbs:
            for iid, ibb in icon_bbs:
                assert not _rects_overlap(tbb, ibb), (
                    f"{doc['documentId']}: text-icon overlap {tid} {tbb} vs {iid} {ibb}"
                )
        # Pill text strictly fits inside its own pill box (if *_txt has matching *_box sibling)
        for tid, tbb in text_bbs:
            if tid.endswith("_txt"):
                box_id = tid[:-4] + "_box"
                if box_id in nodes:
                    bbb = _node_bbox(nodes[box_id], catalog)
                    assert bbb is not None
                    assert tbb[0] >= bbb[0] + 0.5 and tbb[2] <= bbb[2] - 0.5, (
                        f"{doc['documentId']}: pill text {tid} {tbb} overflows pill {box_id} {bbb}"
                    )
                    assert tbb[1] >= bbb[1] + 0.3 and tbb[3] <= bbb[3] - 0.3, (
                        f"{doc['documentId']}: pill text {tid} {tbb} vertically overflows pill {box_id} {bbb}"
                    )
        # Pairwise connector crossings (FIG-015 requires <= 4; we enforce 0)
        for i in range(len(conns)):
            for j in range(i + 1, len(conns)):
                if _segments_intersect(conns[i][1], conns[i][2], conns[j][1], conns[j][2]):
                    total_crossings += 1
                    raise AssertionError(
                        f"{doc['documentId']}: connector crossing in {gid}: {conns[i][0]} x {conns[j][0]}"
                    )
        # Connectors must not pass through any text label or unrelated icon
        for conn_id, p1, p2 in conns:
            cn = nodes[conn_id]
            endpoints = {cn["from"]["nodeId"], cn["to"]["nodeId"]}
            for tid, tbb in text_bbs:
                assert not _seg_intersects_rect(p1, p2, tbb), (
                    f"{doc['documentId']}: connector {conn_id} crosses text {tid} {tbb}"
                )
            for iid, ibb in icon_bbs:
                if iid in endpoints:
                    continue
                assert not _seg_intersects_rect(p1, p2, ibb), (
                    f"{doc['documentId']}: connector {conn_id} crosses unrelated icon {iid} {ibb}"
                )

    # 3. Caption panel refs match caption text (FIG-015)
    for ltr in doc["captionPanelRefs"] or []:
        assert f"({ltr})" in caption, f"{doc['documentId']}: caption missing panel reference ({ltr})"

    return {
        "minFontPt": min_font,
        "crossings": total_crossings,
        "overlaps": 0,
    }


def main() -> int:
    catalog = load_hero_catalog()
    hero_manifest = load_hero_manifest()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    builders = [
        ("v3_metab_masld_mash_fibrosis.figsmith", "pathway", build_fig_01_masld),
        ("v3_metab_incretin_multi_organ_axis.figsmith", "pathway", build_fig_02_incretin),
        ("v3_aging_senescence_sasp_senolytics.figsmith", "pathway", build_fig_03_senescence),
        ("v3_aging_mtor_ampk_mitophagy.figsmith", "pathway", build_fig_04_mtor_mitophagy),
    ]

    manifest_entries: List[Dict[str, Any]] = []
    for filename, mode, fn in builders:
        doc, caption = fn(catalog)
        qa = run_layout_qa(doc, catalog, caption)

        canonical_bytes = to_canonical_bytes(doc)
        out_path = OUT_DIR / filename
        out_path.write_bytes(canonical_bytes)

        # Canonical byte round-trip check
        reloaded = json.loads(out_path.read_text(encoding="utf-8"))
        assert out_path.read_bytes() == to_canonical_bytes(reloaded), f"{filename}: canonical byte equality failed"

        credits = list(doc["attribution"].values())
        zero_attr = all(c["zero_attribution_eligible"] for c in credits)
        has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
        linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})
        rel_path = f"v3_figures/{filename}"
        sha256 = hashlib.sha256(canonical_bytes).hexdigest()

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
            "sha256": sha256,
            "style": doc["theme"]["paletteId"],
            "title": doc["title"],
            "uniqueCredits": len(credits),
            "zeroAttributionEligible": zero_attr,
        }

        # Strict schema, icon, port, attribution, and canonical validation via validate_templates.validate_one
        vres = validate_one(out_path, hero_manifest, entry)
        manifest_entries.append(entry)

        ab = doc["artboard"]
        print(
            f"PASS {filename} | preset={vres['preset']} ({ab['widthMm']}x{ab['heightMm']} mm) | "
            f"nodes={vres['nodes']} | icons={vres['icons']} | credits={vres['credits']} | "
            f"zeroAttr={vres['zeroAttr']} | minFontPt={qa['minFontPt']} | overlaps={qa['overlaps']} | "
            f"crossings={qa['crossings']} | bytes={len(canonical_bytes)} | sha256={sha256[:12]}..."
        )

    MANIFEST_PATH.write_bytes(to_canonical_bytes(manifest_entries))
    print(f"Wrote manifest -> {MANIFEST_PATH} ({len(manifest_entries)} entries, canonical UTF-8 JSON)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
