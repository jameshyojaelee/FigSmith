#!/usr/bin/env python3
"""Generate FigSmith V3 Publication Figure Batch 01: Single-Cell & Spatial Multi-Omics.

Outputs 4 complete, canonical, publication-grade `.figsmith` templates and a
manifest array inside `corpus/templates/v3_figures/`:
  1. v3_scspatial_multiome_atlas.figsmith   (nature-2col, 183 x 136 mm, panels a-d)
  2. v3_spatial_subcellular_ish_niche.figsmith (cell-2col, 174 x 138 mm, panels A-C)
  3. v3_perturb_seq_pooled_screen.figsmith  (nature-2col, 183 x 138 mm, panels a-d)
  4. v3_spatial_proteomics_tme_plate.figsmith (science-2col, 121 x 166 mm, panels A-D)

Every icon is queried dynamically from `corpus/packs/pack-core-hero.fspack`,
every credit carries exact `sha256_raw`, `sha256_norm`, and `spdx`, and all 4
files are validated via `validate_templates.validate_one(...)` + geometric
overlap/margin/crossing assertions before exit.
"""
from __future__ import annotations

import hashlib
import json
import math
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
    credit_from_hero,
    load_hero_catalog,
    to_canonical_bytes,
)
from validate_templates import (  # noqa: E402
    parse_no_duplicate_keys,
    validate_one,
)

OUT_DIR = TEMPLATES_DIR / "v3_figures"


class V3SceneBuilder(SceneBuilder):
    """Extended canonical builder supporting V2 optional keys (strokeDash, bendMm, badge, colorRamp)."""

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

    def add_panel_group(
        self,
        gid: str,
        letter: str,
        frame: Tuple[float, float, float, float],
        children: List[str],
        layer_id: str,
        name: Optional[str] = None,
        offset_mm: Tuple[float, float] = (2.2, 5.78),
    ) -> str:
        gid_out = super().add_panel_group(
            gid=gid,
            letter=letter,
            frame=frame,
            children=children,
            layer_id=layer_id,
            name=name,
        )
        self.nodes[gid_out]["panel"]["offsetMm"] = [offset_mm[0], offset_mm[1]]
        return gid_out

    def add_panel_chrome(
        self,
        prefix: str,
        frame: Tuple[float, float, float, float],
        title: str,
        title_pt: float = 8.0,
        title_dx: float = 8.0,
        header_h: float = 8.5,
    ) -> List[str]:
        """Clean editorial card border + single neutral header band + bold title."""
        x, y, w, h = frame
        bg = self.add_shape(
            f"{prefix}_bg",
            "rect",
            (x + 0.4, y + 0.4),
            w - 0.8,
            h - 0.8,
            name=f"{prefix} panel background",
            radius_mm=2.0,
            fill=None,
            stroke="#CBD5E1",
            stroke_pt=0.6,
        )
        hdr = self.add_shape(
            f"{prefix}_hdr",
            "rect",
            (x + 0.6, y + 0.6),
            w - 1.2,
            header_h,
            name=f"{prefix} panel header",
            radius_mm=1.6,
            fill="#F8FAFC",
            stroke=None,
            stroke_pt=0.5,
        )
        ttl = self.add_text(
            f"{prefix}_title",
            title,
            (x + title_dx, y + header_h * 0.68),
            font_pt=title_pt,
            bold=True,
            ink="#0F172A",
            align="left",
        )
        return [bg, hdr, ttl]


# ---------------------------------------------------------------------------
# Figure 1: Single-Cell Multiome Atlas (Nature 2-col, 183 x 136 mm, panels a-d)
# ---------------------------------------------------------------------------
def build_fig_01(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_scspatial_multiome_atlas",
        title="Single-cell joint RNA and ATAC multiome atlas of tissue differentiation",
        preset="nature-2col",
        height_mm=136.0,
        palette="editorial",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature 2-Col Multiome Plate")

    # Panel a (4, 4, 86, 62): Tissue dissociation & joint scRNA+scATAC capture
    fa = (4.0, 4.0, 86.0, 62.0)
    ca = b.add_panel_chrome("a", fa, "Tissue dissociation & joint multiome", title_pt=8.0, title_dx=8.0)
    ca += [
        b.add_icon("a_biopsy", "fs_ed_biopsy_needle", (8.0, 19.0), 13.0, name="Fresh tissue biopsy"),
        b.add_icon("a_nuclei", "fs_ed_omx_nuclei_isolation_prep", (29.0, 19.0), 13.0, name="Intact nuclei isolation"),
        b.add_icon("a_gem", "fs_ed_droplet_microfluidic", (50.0, 19.0), 13.0, name="GEM droplet barcoding"),
        b.add_icon("a_multi", "fs_ed_omx_multiome_joint_rna_atac", (71.0, 19.0), 13.0, name="Joint RNA and ATAC library"),
        b.add_connector("a_c1", "a_biopsy", "east", "a_nuclei", "west", "activation", "straight", "#233044", 0.85),
        b.add_connector("a_c2", "a_nuclei", "east", "a_gem", "west", "activation", "straight", "#233044", 0.85),
        b.add_connector("a_c3", "a_gem", "east", "a_multi", "west", "activation", "straight", "#0072B2", 0.9),
        b.add_text("a_l1", "Biopsy\nlysis", (14.5, 37.5), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l2", "Nuclei +\nTn5 tag", (35.5, 37.5), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l3", "GEM bead\ncapture", (56.5, 37.5), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l4", "scRNA +\nscATAC", (77.5, 37.5), 7.0, ink="#1E293B", align="center"),
        b.add_shape("a_foot_box", "rect", (8.0, 49.0), 78.0, 12.0, name="Modality readout banner", radius_mm=1.8, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("a_foot_t1", "Shared cell barcode (CBC): poly-dT mRNA + open chromatin", (47.0, 54.0), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("a_foot_t2", "10,000 nuclei/lane · median 2,800 genes & 14k ATAC peaks", (47.0, 58.6), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_a", "a", fa, ca, lyr, name="Panel a: Joint Multiome Capture")

    # Panel b (93, 4, 86, 62): Chromatin accessibility & enhancer-to-gene cis-linkage
    fb = (93.0, 4.0, 86.0, 62.0)
    cb = b.add_panel_chrome("b", fb, "Chromatin accessibility & cis-linkage", title_pt=8.0, title_dx=8.0)
    cb += [
        b.add_icon("b_nuc", "fs_ed_nucleosome_chromatin", (98.0, 15.0), 12.0, name="Open chromatin nucleosome"),
        b.add_icon("b_atac", "fs_ed_atac_chip_tracks", (125.0, 15.0), 12.0, name="ATAC peak pileup tracks"),
        b.add_icon("b_mrna", "fs_ed_mrna_transcript", (158.0, 16.4), 12.0, name="Nascent mRNA transcript"),
        b.add_text("b_tl1", "Open peak", (104.0, 30.8), 7.0, ink="#334155", align="center"),
        b.add_text("b_tl2", "H3K27ac/ATAC", (131.0, 30.8), 7.0, ink="#334155", align="center"),
        b.add_text("b_tl3", "SOX9 mRNA", (164.0, 30.8), 7.0, ink="#334155", align="center"),
        b.add_shape("b_e1", "rect", (98.0, 40.0), 16.0, 7.0, name="Distal enhancer E1", radius_mm=1.5, fill="#F8FAFC", stroke="#D55E00", stroke_pt=1.0),
        b.add_text("b_e1_t", "Enh E1", (106.0, 44.7), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("b_e2", "rect", (124.0, 40.0), 16.0, 7.0, name="Proximal enhancer E2", radius_mm=1.5, fill="#F8FAFC", stroke="#E69F00", stroke_pt=1.0),
        b.add_text("b_e2_t", "Enh E2", (132.0, 44.7), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("b_tss", "rect", (156.0, 40.0), 18.0, 7.0, name="Gene promoter TSS", radius_mm=1.5, fill="#0072B2", stroke="#0F172A", stroke_pt=0.8),
        b.add_text("b_tss_t", "TSS", (165.0, 44.7), 7.0, bold=True, ink="#FFFFFF", align="center"),
        b.add_connector("b_loop1", "b_e1", "north", "b_tss", "north", "activation", "curve", "#D55E00", 0.9, bend_mm=-6.0, badge="r=0.81"),
        b.add_text("b_r_lbl", "r = 0.81", (135.5, 38.0), 7.0, bold=True, ink="#9A3412", align="center"),
        b.add_connector("b_loop2", "b_e2", "east", "b_tss", "west", "activation", "straight", "#233044", 0.85),
        b.add_dna("b_dna", (98.0, 54.0), 76.0, name="Cis-regulatory chromatin B-DNA", pitch_mm=9.5, amplitude_mm=2.0, strands=("#0072B2", "#E69F00")),
        b.add_text("b_locus", "chr17q24 cis-regulatory window (120 kb)", (136.0, 62.5), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_b", "b", fb, cb, lyr, name="Panel b: Enhancer-Gene Linkage")

    # Panel c (4, 70, 86, 62): Multimodal UMAP & pseudotime trajectory
    fc = (4.0, 70.0, 86.0, 62.0)
    cc = b.add_panel_chrome("c", fc, "UMAP embedding & pseudotime trajectory", title_pt=8.0, title_dx=8.0)
    cc += [
        b.add_shape("c_plot_bg", "rect", (8.0, 82.0), 50.0, 42.0, name="UMAP coordinate frame", radius_mm=1.2, fill="#F8FAFC", stroke="#94A3B8", stroke_pt=0.65),
        b.add_text("c_ax_y", "UMAP 2", (10.0, 86.2), 7.0, bold=True, ink="#475569", align="left"),
        b.add_shape("c_cl_prog", "ellipse", (11.0, 108.0), 14.0, 10.0, name="Progenitor cluster", fill="#F8FAFC", stroke="#0072B2", stroke_pt=1.1),
        b.add_text("c_cl_prog_t", "Prog", (18.0, 114.2), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("c_cl_cyc", "ellipse", (22.0, 91.0), 14.0, 10.0, name="Cycling transit cluster", fill="#F8FAFC", stroke="#E69F00", stroke_pt=1.1),
        b.add_text("c_cl_cyc_t", "Cyc", (29.0, 97.2), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("c_cl_sec", "ellipse", (41.0, 84.5), 14.0, 10.0, name="Secretory lineage cluster", fill="#F8FAFC", stroke="#8B7ACC", stroke_pt=1.1),
        b.add_text("c_cl_sec_t", "Sec", (48.0, 90.7), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("c_cl_mat", "ellipse", (41.0, 109.0), 14.0, 10.0, name="Mature absorptive cluster", fill="#F8FAFC", stroke="#D55E00", stroke_pt=1.1),
        b.add_text("c_cl_mat_t", "Mat", (48.0, 115.2), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_connector("c_traj1", "c_cl_prog", "north", "c_cl_cyc", "west", "activation", "curve", "#233044", 0.95, bend_mm=-3.0),
        b.add_connector("c_traj2", "c_cl_cyc", "east", "c_cl_sec", "west", "activation", "straight", "#0072B2", 0.9),
        b.add_connector("c_traj3", "c_cl_cyc", "south", "c_cl_mat", "west", "activation", "curve", "#D55E00", 0.9, bend_mm=3.5),
        b.add_text("c_ax_x", "WNN UMAP 1", (33.0, 129.0), 7.0, bold=True, ink="#334155", align="center"),
        b.add_icon("c_ic_umap", "fs_ed_omx_umap_cell_clusters", (66.0, 83.0), 16.0, name="WNN multimodal UMAP"),
        b.add_text("c_ic_umap_t", "WNN clusters", (74.0, 102.6), 7.0, ink="#334155", align="center"),
        b.add_icon("c_ic_pt", "fs_ed_omx_pseudotime_branching_tree", (66.0, 106.5), 16.0, name="Pseudotime bifurcation tree"),
        b.add_text("c_ic_pt_t", "Pseudotime t", (74.0, 126.2), 7.0, ink="#334155", align="center"),
    ]
    b.add_panel_group("panel_c", "c", fc, cc, lyr, name="Panel c: Multimodal UMAP & Trajectory")

    # Panel d (93, 70, 86, 62): Regulon & marker dot-plot summary
    fd = (93.0, 70.0, 86.0, 62.0)
    cd = b.add_panel_chrome("d", fd, "Regulon & marker gene dot-plot summary", title_pt=8.0, title_dx=8.0)
    cd.append(b.add_shape("d_grid_bg", "rect", (107.0, 82.0), 46.0, 34.0, name="Dot plot grid background", radius_mm=1.2, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))

    states = [("Prog", 86.5), ("Cyc", 94.5), ("Sec", 102.5), ("Mat", 110.5)]
    genes = [("SOX9", 113.0), ("MKI67", 124.5), ("MUC2", 136.0), ("KRT20", 147.5)]
    # Unified scalar z-score CVD-safe ramp: low (#F8FAFC), mid (#E69F00), high (#0072B2)
    dot_spec = [
        [(5.2, "#0072B2"), (2.8, "#E69F00"), (1.8, "#F8FAFC"), (1.8, "#F8FAFC")],
        [(3.2, "#E69F00"), (5.4, "#0072B2"), (2.0, "#F8FAFC"), (2.0, "#F8FAFC")],
        [(2.0, "#F8FAFC"), (2.0, "#F8FAFC"), (5.4, "#0072B2"), (3.0, "#E69F00")],
        [(1.8, "#F8FAFC"), (1.8, "#F8FAFC"), (2.6, "#E69F00"), (5.4, "#0072B2")],
    ]
    for r_idx, (st_lbl, ry) in enumerate(states):
        cd.append(b.add_text(f"d_row_{r_idx}", st_lbl, (105.0, ry + 1.2), 7.0, bold=True, ink="#1E293B", align="right"))
        for c_idx, (_, cx) in enumerate(genes):
            diam, col = dot_spec[r_idx][c_idx]
            cd.append(b.add_shape(
                f"d_dot_{r_idx}_{c_idx}",
                "ellipse",
                (cx - diam / 2.0, ry - diam / 2.0),
                diam,
                diam,
                name=f"Dot {st_lbl} x {genes[c_idx][0]}",
                fill=col,
                stroke="#233044",
                stroke_pt=0.55,
            ))
    for c_idx, (g_lbl, cx) in enumerate(genes):
        cd.append(b.add_text(f"d_col_{c_idx}", g_lbl, (cx, 121.0), 7.0, italic=True, ink="#1E293B", align="center"))

    cd += [
        b.add_text("d_leg", "Size: % cells | z: 0 (white) · +1 (amber) · +2 (blue)", (130.0, 128.0), 7.0, ink="#475569", align="center"),
        b.add_icon("d_ic_reg", "fs_ed_omx_regulon_activity_network", (158.0, 86.0), 17.0, name="TF regulon activity network"),
        b.add_text("d_reg_t1", "TF regulons", (166.5, 108.5), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("d_reg_t2", "SOX9 · KLF4", (166.5, 113.5), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_d", "d", fd, cd, lyr, name="Panel d: Regulon & Marker Dot Plot")

    caption = (
        "Single-cell multiome atlas of tissue differentiation. "
        "(a) Fresh biopsy dissociation, intact nuclei isolation with Tn5 transposition, and GEM droplet co-barcoding for paired scRNA-seq and scATAC-seq libraries. "
        "(b) Cis-regulatory chromatin accessibility peaks (Enh E1, Enh E2) linked by positive peak-to-gene correlation (r = 0.81) to the SOX9 promoter across a 120 kb B-DNA locus. "
        "(c) Weighted nearest-neighbor (WNN) multimodal UMAP embedding and bifurcating pseudotime trajectory from progenitor through cycling states to secretory and mature fates. "
        "(d) Cell-state-specific marker gene expression dot plot and inferred transcription factor regulon activity hub."
    )
    return ("v3_scspatial_multiome_atlas.figsmith", "manuscript-plate", caption, b.build())


# ---------------------------------------------------------------------------
# Figure 2: Subcellular Spatial ISH & Niche (Cell 2-col, 174 x 138 mm, A-C)
# ---------------------------------------------------------------------------
def build_fig_02(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_spatial_subcellular_ish_niche",
        title="Subcellular spatial in situ hybridization and tumor–immune niche mapping",
        preset="cell-2col",
        height_mm=138.0,
        palette="cell-vibrant",
        caption_panel_refs=["A", "B", "C"],
    )
    lyr = b.add_layer("layer_main", "Cell 2-Col Spatial ISH Workflow")

    # Panel A (4, 4, 166, 48): Cryosection on capture slide + multi-round cyclic barcoding
    fa = (4.0, 4.0, 166.0, 48.0)
    ca = b.add_panel_chrome("a", fa, "Cryosection capture & cyclic combinatorial barcoding (Round 1..N)", title_pt=8.5, title_dx=11.0, header_h=9.5)
    ca += [
        b.add_icon("a_cryo", "fs_studio_mounted_cryosection", (8.5, 22.5), 14.0, name="Mounted tissue cryosection"),
        b.add_icon("a_slide", "fs_ed_spatial_array_slide", (34.5, 22.5), 14.0, name="Spatial capture slide"),
        b.add_icon("a_rca", "fs_ed_omx_padlock_probe_rca", (60.5, 22.5), 14.0, name="Padlock probe RCA amplification"),
        b.add_shape("a_cyc_box", "rect", (85.0, 15.5), 50.0, 29.0, name="Cyclic fluorescence imaging module", radius_mm=1.8, fill="#F8FAFC", stroke="#94A3B8", stroke_pt=0.65),
        b.add_icon("a_fish", "fs_ed_omx_cyclic_fish_barcode", (88.0, 23.0), 14.0, name="Cyclic FISH fluorescence imaging"),
        b.add_shape("a_r1", "rect", (105.0, 17.8), 27.0, 6.6, name="Imaging round 1", radius_mm=1.2, fill="#F8FAFC", stroke="#0077BB", stroke_pt=1.0),
        b.add_text("a_r1_t", "R1: 488 nm", (118.5, 22.2), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("a_r2", "rect", (105.0, 26.7), 27.0, 6.6, name="Imaging round 2", radius_mm=1.2, fill="#F8FAFC", stroke="#EE7733", stroke_pt=1.0),
        b.add_text("a_r2_t", "R2: 561 nm", (118.5, 31.1), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("a_rn", "rect", (105.0, 35.6), 27.0, 6.6, name="Imaging round N", radius_mm=1.2, fill="#F8FAFC", stroke="#663399", stroke_pt=1.0),
        b.add_text("a_rn_t", "R3..N: 647 nm", (118.5, 40.0), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_icon("a_mer", "fs_ed_omx_mer_optical_barcoding", (147.0, 22.5), 14.0, name="Error-robust optical codebook"),
        b.add_connector("a_c1", "a_cryo", "east", "a_slide", "west", "activation", "straight", "#172033", 0.85),
        b.add_connector("a_c2", "a_slide", "east", "a_rca", "west", "activation", "straight", "#172033", 0.85),
        b.add_connector("a_c3", "a_rca", "east", "a_cyc_box", "west", "activation", "straight", "#172033", 0.85),
        b.add_connector("a_c4", "a_cyc_box", "east", "a_mer", "west", "activation", "straight", "#0077BB", 0.9),
        b.add_text("a_l1", "Cryosection\n10 µm", (15.5, 42.0), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l2", "Capture\nslide", (41.5, 42.0), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l3", "Padlock\nRCA", (67.5, 42.0), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l4", "Hamming\ncodebook", (154.0, 42.0), 7.0, ink="#1E293B", align="center"),
    ]
    b.add_panel_group("panel_a", "A", fa, ca, lyr, name="Panel A: Cyclic Combinatorial Barcoding", offset_mm=(2.2, 6.46))

    # Panel B (4, 56, 81, 78): Subcellular mRNA decoding across plasma membrane + Voronoï segmentation
    fb = (4.0, 56.0, 81.0, 78.0)
    cb = b.add_panel_chrome("b", fb, "Subcellular mRNA & Voronoï segmentation", title_pt=8.0, title_dx=11.0, header_h=9.5)
    # Membrane docked receptors (niaid_429 vb=128x256 -> w=5.0 => h=10.0; niaid_651 vb=128x128 -> w=7.5 => h=7.5)
    cb += [
        b.add_text("b_ext", "Extracellular matrix", (44.5, 71.5), 7.0, italic=True, ink="#475569", align="center"),
        b.add_icon("b_rec1", "niaid_429", (24.5, 76.5), 5.0, name="Docked membrane receptor 1", style="studio"),
        b.add_icon("b_rec2", "niaid_651", (58.0, 77.5), 7.5, name="Docked membrane receptor 2", style="studio"),
        b.add_membrane(
            "b_mem",
            (8.0, 81.5),
            73.0,
            curve_y=0.0,
            name="Plasma membrane lipid bilayer",
            docks=[
                {"gapMm": 7.5, "iconId": "b_rec1", "side": "left", "t": 0.26},
                {"gapMm": 8.5, "iconId": "b_rec2", "side": "left", "t": 0.74},
            ],
            head="slot1",
            tail="slot6",
            thickness_mm=3.2,
            head_radius_mm=0.5,
            spacing_mm=1.3,
        ),
        b.add_icon("b_mrna", "fs_ed_mrna_transcript", (10.0, 90.0), 11.0, name="Decoded cytoplasmic mRNA"),
        b.add_shape("b_sp1", "ellipse", (28.0, 91.5), 3.4, 3.4, name="Transcript spot G1", fill="#0077BB", stroke="#172033", stroke_pt=0.5),
        b.add_shape("b_sp2", "ellipse", (38.0, 95.0), 3.4, 3.4, name="Transcript spot G2", fill="#EE7733", stroke="#172033", stroke_pt=0.5),
        b.add_shape("b_sp3", "ellipse", (49.0, 91.0), 3.4, 3.4, name="Transcript spot G3", fill="#009988", stroke="#172033", stroke_pt=0.5),
        b.add_shape("b_sp4", "ellipse", (61.0, 95.0), 3.4, 3.4, name="Transcript spot G4", fill="#172033", stroke="#172033", stroke_pt=0.5),
        b.add_shape("b_sp5", "ellipse", (72.0, 91.5), 3.4, 3.4, name="Transcript spot G5", fill="#33BBEE", stroke="#172033", stroke_pt=0.5),
        b.add_text("b_cyto", "Subcellular mRNA spots (200 nm xy)", (50.0, 103.5), 7.0, ink="#334155", align="center"),
        b.add_shape("b_vor_card", "rect", (8.0, 107.0), 73.0, 23.0, name="Voronoi segmentation card", radius_mm=1.8, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_icon("b_vor_ic", "fs_ed_omx_cell_segmentation_mask", (11.0, 110.5), 16.0, name="Voronoi cellular segmentation mask"),
        b.add_shape("b_vor_meta", "rect", (35.0, 110.5), 43.0, 16.0, name="Segmentation assignment summary", radius_mm=1.4, fill=None, stroke="#94A3B8", stroke_pt=0.6),
        b.add_connector("b_vor_c", "b_vor_ic", "east", "b_vor_meta", "west", "activation", "straight", "#0077BB", 0.85),
        b.add_text("b_vor_t1", "Voronoï cell boundaries", (56.5, 116.5), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("b_vor_t2", "DAPI + membrane mask", (56.5, 121.8), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_b", "B", fb, cb, lyr, name="Panel B: Subcellular mRNA & Voronoi Segmentation", offset_mm=(2.2, 6.46))

    # Panel C (89, 56, 81, 78): Tumor-immune spatial boundary signaling & niche receptor-ligand map
    fc = (89.0, 56.0, 81.0, 78.0)
    cc = b.add_panel_chrome("c", fc, "Tumor–immune boundary niche signaling", title_pt=8.0, title_dx=11.0, header_h=9.5)
    cc += [
        b.add_shape("c_z_tum", "rect", (93.0, 68.5), 34.0, 45.0, name="Tumor core compartment", radius_mm=1.6, fill="#F8FAFC", stroke="#EE7733", stroke_pt=1.0),
        b.add_text("c_z_tum_t", "Tumor core", (110.0, 73.5), 7.0, bold=True, ink="#9A3412", align="center"),
        b.add_shape("c_z_imm", "rect", (132.0, 68.5), 34.0, 45.0, name="Immune stroma compartment", radius_mm=1.6, fill="#F8FAFC", stroke="#0077BB", stroke_pt=1.0),
        b.add_text("c_z_imm_t", "Immune stroma", (149.0, 73.5), 7.0, bold=True, ink="#1E3A8A", align="center"),
        b.add_shape("c_bound_top", "line", (129.5, 68.5), 0.0, 8.0, name="Invasive margin boundary top", fill=None, stroke="#475569", stroke_pt=0.9, stroke_dash="dashed"),
        b.add_shape("c_bound_bot", "line", (129.5, 90.5), 0.0, 23.0, name="Invasive margin boundary bottom", fill=None, stroke="#475569", stroke_pt=0.9, stroke_dash="dashed"),
        b.add_icon("c_tum", "fs_ed_tumor_cell", (96.0, 76.5), 14.0, name="PD-L1+ tumor cell"),
        b.add_text("c_tum_t", "Tumor", (103.0, 94.0), 7.0, ink="#1E293B", align="center"),
        b.add_icon("c_caf", "fs_ed_fibroblast_caf", (96.0, 96.5), 13.0, name="Cancer-associated fibroblast"),
        b.add_text("c_caf_t", "CAF", (102.5, 112.5), 7.0, ink="#1E293B", align="center"),
        b.add_icon("c_pd", "fs_ed_pd1_pdl1", (124.0, 78.0), 11.0, name="PD-1 PD-L1 checkpoint axis"),
        b.add_icon("c_cd8", "fs_ed_cd8_t_cell", (145.5, 76.5), 14.0, name="CD8+ tumor-infiltrating T cell"),
        b.add_text("c_cd8_t", "CD8+ TIL", (152.5, 94.0), 7.0, ink="#1E293B", align="center"),
        b.add_icon("c_tam", "fs_ed_macrophage_cell", (145.5, 96.5), 13.0, name="SPP1+ tumor macrophage"),
        b.add_text("c_tam_t", "SPP1+ TAM", (152.0, 112.5), 7.0, ink="#1E293B", align="center"),
        b.add_connector("c_r1", "c_tum", "east", "c_pd", "west", "activation", "straight", "#CC3311", 0.9),
        b.add_connector("c_r2", "c_pd", "east", "c_cd8", "west", "inhibition", "straight", "#CC3311", 0.95),
        b.add_connector("c_r3", "c_caf", "east", "c_tam", "west", "activation", "straight", "#EE7733", 0.85, badge="CXCL12"),
        b.add_text("c_cxcl12_t", "CXCL12", (118.5, 100.5), 7.0, bold=True, ink="#9A3412", align="center"),
        b.add_connector("c_r4", "c_tam", "east", "c_cd8", "east", "modulation", "curve", "#663399", 0.85, bend_mm=4.2),
        b.add_shape("c_leg_box", "rect", (93.0, 117.0), 73.0, 13.0, name="Niche ligand-receptor legend", radius_mm=1.6, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.55),
        b.add_text("c_leg_t1", "PD-L1–PD-1 checkpoint inhibition at margin", (129.5, 122.2), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("c_leg_t2", "CXCL12–CXCR4 CAF–TAM exclusion axis", (129.5, 127.0), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_c", "C", fc, cc, lyr, name="Panel C: Tumor-Immune Spatial Niche", offset_mm=(2.2, 6.46))

    caption = (
        "Subcellular spatial in situ hybridization and tumor–immune niche mapping. "
        "(A) Cryosection mounting onto a capture slide, padlock probe rolling-circle amplification (RCA), cyclic multi-round fluorescence barcoding (Round 1..N across 488, 561, and 647 nm channels), and Hamming error-robust codebook decoding. "
        "(B) Subcellular mRNA transcript localization beneath a receptor-docked plasma membrane lipid bilayer paired with Voronoï cellular neighborhood segmentation. "
        "(C) Spatial boundary signaling map across the invasive tumor–immune margin depicting PD-L1–PD-1 checkpoint inhibition and CAF–TAM CXCL12–SPP1 immunomodulation."
    )
    return ("v3_spatial_subcellular_ish_niche.figsmith", "workflow", caption, b.build())


# ---------------------------------------------------------------------------
# Figure 3: Pooled CRISPR Perturb-seq Screen (Nature 2-col, 183 x 138 mm, a-d)
# ---------------------------------------------------------------------------
def build_fig_03(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3SceneBuilder(
        cat,
        document_id="v3_perturb_seq_pooled_screen",
        title="Pooled CRISPR Perturb-seq workflow from lentiviral library to epistatic modules",
        preset="nature-2col",
        height_mm=138.0,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Nature Methods Perturb-seq Workflow")

    # Panel a (4, 4, 86, 63): Lentiviral pooled sgRNA library transduction & selection
    fa = (4.0, 4.0, 86.0, 63.0)
    ca = b.add_panel_chrome("a", fa, "Lentiviral sgRNA library & selection", title_pt=8.0, title_dx=8.0)
    ca += [
        b.add_microplate("a_plate", 24, (7.5, 17.0), 25.0, source_id=None, name="Pooled sgRNA 24-well library"),
        b.add_icon("a_lenti", "fs_ed_lentivirus_vector", (39.5, 18.8), 13.0, name="Lentiviral sgRNA vector"),
        b.add_icon("a_flask", "fs_studio_t75_culture_flask", (57.5, 18.8), 13.0, name="Transduced T75 cell culture flask"),
        b.add_icon("a_tube", "fs_ed_microcentrifuge_tube", (74.5, 19.3), 12.0, name="Selected edited cell pool tube"),
        b.add_connector("a_c1", "a_plate", "east", "a_lenti", "west", "activation", "straight", "#111827", 0.85),
        b.add_connector("a_c2", "a_lenti", "east", "a_flask", "west", "activation", "straight", "#0072B2", 0.9),
        b.add_connector("a_c3", "a_flask", "east", "a_tube", "west", "activation", "straight", "#0072B2", 0.9),
        b.add_text("a_l1", "sgRNA\narray", (20.0, 38.5), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l2", "Lentivirus\nMOI 0.3", (46.0, 38.5), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l3", "Puro\n7 days", (64.0, 38.5), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l4", "Edited\npool", (80.5, 38.5), 7.0, ink="#1E293B", align="center"),
        b.add_shape("a_qc_box", "rect", (7.5, 49.5), 79.0, 13.0, name="Screen coverage QC banner", radius_mm=1.6, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("a_qc_t1", "MOI 0.3 single-copy · 500× sgRNA coverage", (47.0, 54.8), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("a_qc_t2", "300 target loci × 4 sgRNAs + 50 non-targeting controls", (47.0, 59.5), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_a", "a", fa, ca, lyr, name="Panel a: Lentiviral Transduction & Selection")

    # Panel b (93, 4, 86, 63): Single-cell droplet co-encapsulation (poly-A mRNA + direct sgRNA capture)
    fb = (93.0, 4.0, 86.0, 63.0)
    cb = b.add_panel_chrome("b", fb, "Droplet co-encapsulation & dual capture", title_pt=8.0, title_dx=8.0)
    cb += [
        b.add_icon("b_chip", "fs_ed_droplet_microfluidic", (97.0, 23.0), 15.0, name="Microfluidic GEM co-encapsulation"),
        b.add_shape("b_drop", "ellipse", (119.0, 15.0), 32.0, 31.0, name="Single-cell emulsion droplet", fill="#F8FAFC", stroke="#0072B2", stroke_pt=1.0),
        b.add_icon("b_mrna", "fs_ed_mrna_transcript", (123.5, 20.5), 10.0, name="Poly-A mRNA capture"),
        b.add_icon("b_sgrna", "fs_ed_sgrna_hairpin", (136.5, 19.0), 10.0, name="Direct CS1 sgRNA capture"),
        b.add_shape("b_bead", "rect", (123.5, 34.5), 23.0, 7.0, name="Dual-capture barcoded gel bead", radius_mm=3.0, fill="#E69F00", stroke="#111827", stroke_pt=0.75),
        b.add_text("b_bead_t", "CBC + UMI", (135.0, 39.2), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_icon("b_seq", "fs_studio_benchtop_sequencer", (158.5, 23.0), 15.0, name="Paired library sequencer"),
        b.add_connector("b_c1", "b_chip", "east", "b_drop", "west", "activation", "straight", "#111827", 0.85),
        b.add_connector("b_c2", "b_drop", "east", "b_seq", "west", "activation", "straight", "#0072B2", 0.9),
        b.add_text("b_l1", "GEM chip", (104.5, 42.5), 7.0, ink="#1E293B", align="center"),
        b.add_text("b_l2", "Dual seq", (166.0, 42.5), 7.0, ink="#1E293B", align="center"),
        b.add_shape("b_foot", "rect", (97.0, 49.5), 78.0, 13.0, name="Dual capture pairing banner", radius_mm=1.6, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("b_foot_t1", "Matched CBC links sgRNA genotype to scRNA-seq profile", (136.0, 54.8), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("b_foot_t2", "Poly-dT mRNA (GEX) + CS1 scaffold direct guide capture", (136.0, 59.5), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_b", "b", fb, cb, lyr, name="Panel b: Droplet Co-Encapsulation")

    # Panel c (4, 71, 86, 63): Genotype-to-transcriptome perturbation matrix & modules
    fc = (4.0, 71.0, 86.0, 63.0)
    cc = b.add_panel_chrome("c", fc, "Perturbation matrix & regulatory modules", title_pt=8.0, title_dx=8.0)
    pert_rows = ["sgTP53", "sgMYC", "sgIRF1", "sgNTC"]
    mod_cols = ["Cycle", "IFN-γ", "Ribo", "Apop"]
    # Colorblind-safe Okabe-Ito diverging blue/neutral/amber-vermilion (zero red+green clash!)
    mat_colors = [
        ["#D55E00", "#F8FAFC", "#E69F00", "#0072B2"],
        ["#0072B2", "#E69F00", "#0072B2", "#56B4E9"],
        ["#F8FAFC", "#0072B2", "#F8FAFC", "#E69F00"],
        ["#F8FAFC", "#F8FAFC", "#F8FAFC", "#F8FAFC"],
    ]
    gx0, gy0, cw, ch = 22.0, 84.0, 10.0, 8.2
    for r_i, r_name in enumerate(pert_rows):
        ry = gy0 + r_i * ch
        cc.append(b.add_text(f"c_r_{r_i}", r_name, (20.5, ry + 5.2), 7.0, bold=True, italic=(r_i < 3), ink="#1E293B", align="right"))
        for c_i, c_name in enumerate(mod_cols):
            cx = gx0 + c_i * cw
            cc.append(b.add_shape(
                f"c_cell_{r_i}_{c_i}",
                "rect",
                (cx, ry),
                cw - 0.8,
                ch - 0.8,
                name=f"Matrix {r_name} x {c_name}",
                radius_mm=0.6,
                fill=mat_colors[r_i][c_i],
                stroke="#94A3B8",
                stroke_pt=0.55,
            ))
    for c_i, c_name in enumerate(mod_cols):
        cc.append(b.add_text(f"c_col_{c_i}", c_name, (gx0 + c_i * cw + (cw - 0.8) / 2.0, 122.0), 7.0, ink="#1E293B", align="center"))

    cc += [
        b.add_text("c_scale", "LFC z:  −2 (blue)  →  0  →  +2 (orange)", (42.0, 129.0), 7.0, ink="#475569", align="center"),
        b.add_icon("c_shift", "fs_ed_omx_perturbation_shift_vectors", (66.5, 86.0), 17.0, name="Perturbation latent shift vectors"),
        b.add_text("c_sh_t1", "Mixscape QC", (75.0, 108.5), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("c_sh_t2", "BH FDR < 0.05", (75.0, 113.8), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_c", "c", fc, cc, lyr, name="Panel c: Perturbation Matrix & Modules")

    # Panel d (93, 71, 86, 63): Hit validation & epistatic genetic interaction network
    fd = (93.0, 71.0, 86.0, 63.0)
    cd = b.add_panel_chrome("d", fd, "Hit validation & epistatic interaction", title_pt=8.0, title_dx=8.0)
    cd += [
        b.add_shape("d_net_bg", "rect", (97.0, 83.0), 53.0, 39.0, name="Epistasis network frame", radius_mm=1.6, fill=None, stroke="#CBD5E1", stroke_pt=0.6),
        b.add_shape("d_n_tp53", "rect", (99.5, 86.0), 15.0, 7.5, name="TP53 node", radius_mm=2.0, fill="#F8FAFC", stroke="#0072B2", stroke_pt=1.0),
        b.add_text("d_t_tp53", "TP53", (107.0, 91.0), 7.0, bold=True, italic=True, ink="#0F172A", align="center"),
        b.add_shape("d_n_myc", "rect", (116.5, 99.0), 15.0, 7.5, name="MYC hub node", radius_mm=2.0, fill="#E69F00", stroke="#D55E00", stroke_pt=1.1),
        b.add_text("d_t_myc", "MYC", (124.0, 104.0), 7.0, bold=True, italic=True, ink="#0F172A", align="center"),
        b.add_shape("d_n_bcl2", "rect", (133.5, 86.0), 14.5, 7.5, name="BCL2 node", radius_mm=2.0, fill="#F8FAFC", stroke="#CC79A7", stroke_pt=1.0),
        b.add_text("d_t_bcl2", "BCL2", (140.75, 91.0), 7.0, bold=True, italic=True, ink="#0F172A", align="center"),
        b.add_shape("d_n_irf1", "rect", (99.5, 112.0), 15.0, 7.5, name="IRF1 node", radius_mm=2.0, fill="#F8FAFC", stroke="#56B4E9", stroke_pt=1.0),
        b.add_text("d_t_irf1", "IRF1", (107.0, 117.0), 7.0, bold=True, italic=True, ink="#0F172A", align="center"),
        b.add_shape("d_n_stat1", "rect", (133.0, 112.0), 15.0, 7.5, name="STAT1 node", radius_mm=2.0, fill="#F8FAFC", stroke="#0072B2", stroke_pt=1.0),
        b.add_text("d_t_stat1", "STAT1", (140.5, 117.0), 7.0, bold=True, italic=True, ink="#0F172A", align="center"),
        # Non-crossing edges (blue = buffering/positive, vermilion-orange = synthetic lethal/inhibition)
        b.add_connector("d_e1", "d_n_tp53", "south", "d_n_myc", "west", "inhibition", "straight", "#D55E00", 0.9),
        b.add_connector("d_e2", "d_n_myc", "east", "d_n_bcl2", "south", "activation", "straight", "#0072B2", 0.9),
        b.add_connector("d_e3", "d_n_irf1", "east", "d_n_stat1", "west", "activation", "straight", "#0072B2", 0.9, badge="+ε"),
        b.add_text("d_eps_pos", "+ε", (124.0, 114.2), 7.0, bold=True, ink="#0072B2", align="center"),
        b.add_text("d_eps_neg", "−ε", (104.5, 103.5), 7.0, bold=True, ink="#9A3412", align="center"),
        b.add_connector("d_e4", "d_n_myc", "south", "d_n_irf1", "north", "inhibition", "straight", "#D55E00", 0.85),
        b.add_text("d_leg", "Blue: buffering (+ε)  |  Orange: synthetic lethal (−ε)", (136.0, 129.0), 7.0, ink="#475569", align="center"),
        b.add_icon("d_epi_ic", "fs_ed_omx_epistasis_interaction_matrix", (156.0, 86.0), 17.0, name="Pairwise epistasis matrix"),
        b.add_text("d_ep_t1", "Dual-sgRNA", (164.5, 108.5), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("d_ep_t2", "Validation", (164.5, 113.8), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_d", "d", fd, cd, lyr, name="Panel d: Epistatic Interaction Network")

    caption = (
        "Pooled CRISPR Perturb-seq workflow from lentiviral library to epistatic modules. "
        "(a) Arrayed-to-pooled sgRNA plasmid library packaged into lentivirus, transduced at MOI 0.3 (500× coverage), and selected in puromycin for 7 days. "
        "(b) Single-cell GEM droplet co-encapsulation pairing poly-dT mRNA capture with direct CS1-scaffold sgRNA capture via a shared cell barcode (CBC + UMI). "
        "(c) Genotype-to-transcriptome perturbation matrix across four transcriptional modules after Mixscape QC (BH-adjusted FDR < 0.05). "
        "(d) Validated epistatic genetic interaction network distinguishing buffering (+ε) and synthetic lethal (−ε) dual-sgRNA interactions."
    )
    return ("v3_perturb_seq_pooled_screen.figsmith", "workflow", caption, b.build())


# ---------------------------------------------------------------------------
# Figure 4: Spatial Proteomics & TME Plate (Science 2-col, 121 x 166 mm, A-D)
# ---------------------------------------------------------------------------
def build_fig_04(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    # Note: JOURNAL_SPECS["science-2col"]["widthMm"] == 121 mm (enforced strictly by validate_templates.validate_one).
    b = V3SceneBuilder(
        cat,
        document_id="v3_spatial_proteomics_tme_plate",
        title="Multiplexed spatial proteomics and tertiary lymphoid structure microanatomy",
        preset="science-2col",
        height_mm=166.0,
        palette="nature-pastel",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Science 2-Col Multiplex Imaging Plate")

    # Panel A (4, 4, 113, 38): Cyclic antibody staining / heavy-metal tag acquisition on FFPE core
    fa = (4.0, 4.0, 113.0, 38.0)
    ca = b.add_panel_chrome("a", fa, "Cyclic Ab / metal-tag acquisition (FFPE core)", title_pt=8.0, title_dx=9.0, header_h=8.5)
    ca += [
        b.add_icon("a_ffpe", "fs_ed_clin_embedded_tissue_core_biopsy", (8.0, 15.0), 13.0, name="FFPE tissue core"),
        b.add_icon("a_ab", "fs_ed_igg_antibody", (37.0, 15.0), 13.0, name="40-plex lanthanide or DNA antibody"),
        b.add_icon("a_imc", "fs_ed_omx_imaging_mass_cytometry", (66.0, 15.0), 13.0, name="Cyclic fluorescence or IMC ablation"),
        b.add_icon("a_stack", "fs_ed_omx_spatial_proteomics_array", (95.0, 15.0), 13.0, name="Registered multiplex protein stack"),
        b.add_connector("a_c1", "a_ffpe", "east", "a_ab", "west", "activation", "straight", "#233044", 0.85),
        b.add_connector("a_c2", "a_ab", "east", "a_imc", "west", "activation", "straight", "#6BA3BE", 0.9),
        b.add_connector("a_c3", "a_imc", "east", "a_stack", "west", "activation", "straight", "#6BA3BE", 0.9),
        b.add_text("a_l1", "FFPE TMA\ncore", (14.5, 33.2), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l2", "40-plex\nmetal/Ab", (43.5, 33.2), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l3", "Cyclic /\nIMC scan", (72.5, 33.2), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l4", "Aligned\nstack", (101.5, 33.2), 7.0, ink="#1E293B", align="center"),
    ]
    b.add_panel_group("panel_a", "A", fa, ca, lyr, name="Panel A: Multiplex Staining & Acquisition", offset_mm=(2.2, 5.78))

    # Panel B (4, 46, 54.5, 56): Single-cell nuclear/membrane segmentation & neighborhood clustering
    fb = (4.0, 46.0, 54.5, 56.0)
    cb = b.add_panel_chrome("b", fb, "Segmentation & niches", title_pt=7.5, title_dx=9.0, header_h=8.5)
    cb += [
        b.add_icon("b_seg", "fs_ed_omx_cell_segmentation_mask", (8.5, 58.0), 15.0, name="Nuclear and membrane segmentation"),
        b.add_icon("b_knn", "fs_ed_omx_knn_spatial_network", (37.5, 58.0), 15.0, name="Spatial kNN adjacency graph"),
        b.add_connector("b_c1", "b_seg", "east", "b_knn", "west", "activation", "straight", "#233044", 0.85),
        b.add_text("b_l1", "Cell mask", (16.0, 77.2), 7.0, ink="#1E293B", align="center"),
        b.add_text("b_l2", "kNN graph", (45.0, 77.2), 7.0, ink="#1E293B", align="center"),
        b.add_shape("b_p1", "rect", (7.5, 81.0), 47.5, 7.5, name="Marker intensity table step", radius_mm=1.4, fill="#F8FAFC", stroke="#6BA3BE", stroke_pt=0.9),
        b.add_text("b_p1_t", "40-marker MFI per cell", (31.25, 86.0), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("b_p2", "rect", (7.5, 92.0), 47.5, 7.5, name="Cellular neighborhood clustering step", radius_mm=1.4, fill="#F8FAFC", stroke="#9A8CC4", stroke_pt=0.9),
        b.add_text("b_p2_t", "CN1–CN6 niches (r = 30 µm)", (31.25, 97.0), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_connector("b_c2", "b_p1", "south", "b_p2", "north", "activation", "straight", "#233044", 0.85),
    ]
    b.add_panel_group("panel_b", "B", fb, cb, lyr, name="Panel B: Segmentation & Neighborhood Clustering", offset_mm=(2.2, 5.78))

    # Panel C (62.5, 46, 54.5, 56): Tertiary lymphoid structure (TLS) microanatomy
    fc = (62.5, 46.0, 54.5, 56.0)
    cc = b.add_panel_chrome("c", fc, "TLS microanatomy", title_pt=7.5, title_dx=9.0, header_h=8.5)
    cc += [
        b.add_shape("c_tzone", "ellipse", (64.5, 56.0), 50.5, 44.5, name="TLS T-cell zone envelope", fill="#F8FAFC", stroke="#6BA3BE", stroke_pt=0.9, stroke_dash="dashed"),
        b.add_shape("c_bfoll", "ellipse", (69.5, 59.5), 20.0, 19.0, name="B-cell follicle germinal center", fill=None, stroke="#9A8CC4", stroke_pt=1.0),
        b.add_icon("c_bcell", "fs_ed_b_plasma_cell", (74.5, 60.8), 10.0, name="Follicular B cell"),
        b.add_text("c_b_t", "B follicle", (79.5, 75.8), 7.0, bold=True, ink="#4C1D95", align="center"),
        b.add_icon("c_tcell", "fs_ed_cd8_t_cell", (94.5, 60.8), 10.0, name="T-cell zone CD8 T cell"),
        b.add_text("c_t_t", "T zone", (99.5, 75.8), 7.0, bold=True, ink="#1E3A8A", align="center"),
        b.add_icon("c_dc", "fs_ed_dendritic_cell", (74.5, 80.0), 9.5, name="Follicular dendritic cell"),
        b.add_text("c_dc_t", "DC/FDC", (79.25, 93.6), 7.0, ink="#1E293B", align="center"),
        b.add_icon("c_hev", "fs_ed_imm2_tls_pnad_hev_gateway", (94.5, 80.0), 9.5, name="PNAd+ high endothelial venule"),
        b.add_text("c_hev_t", "PNAd+ HEV", (99.25, 93.6), 7.0, ink="#1E293B", align="center"),
        b.add_connector("c_e1", "c_hev", "east", "c_tcell", "east", "activation", "curve", "#6BA3BE", 0.85, bend_mm=5.0),
        b.add_connector("c_e2", "c_dc", "west", "c_bcell", "west", "activation", "curve", "#233044", 0.85, bend_mm=-5.0),
    ]
    b.add_panel_group("panel_c", "C", fc, cc, lyr, name="Panel C: Tertiary Lymphoid Structure Microanatomy", offset_mm=(2.2, 5.78))

    # Panel D (4, 106, 113, 56): Responder vs non-responder spatial biomarker summary
    fd = (4.0, 106.0, 113.0, 56.0)
    cd = b.add_panel_chrome("d", fd, "Responder vs non-responder spatial biomarkers", title_pt=8.0, title_dx=9.0, header_h=8.5)
    cd += [
        b.add_shape("d_chart_bg", "rect", (27.0, 119.0), 40.0, 32.0, name="Biomarker bar chart frame", radius_mm=1.2, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6),
        # Grouped horizontal bars: Responder (#6BA3BE) vs Non-responder (#E58E73)
        b.add_text("d_m1", "TLS density", (25.5, 125.8), 7.0, bold=True, ink="#1E293B", align="right"),
        b.add_shape("d_m1_r", "rect", (28.0, 121.0), 31.0, 3.6, name="TLS density responder", radius_mm=0.6, fill="#6BA3BE", stroke=None, stroke_pt=0.5),
        b.add_shape("d_m1_nr", "rect", (28.0, 125.2), 11.0, 3.6, name="TLS density non-responder", radius_mm=0.6, fill="#E58E73", stroke=None, stroke_pt=0.5),
        b.add_text("d_m2", "CD8+ core", (25.5, 136.3), 7.0, bold=True, ink="#1E293B", align="right"),
        b.add_shape("d_m2_r", "rect", (28.0, 131.5), 27.0, 3.6, name="CD8 infiltration responder", radius_mm=0.6, fill="#6BA3BE", stroke=None, stroke_pt=0.5),
        b.add_shape("d_m2_nr", "rect", (28.0, 135.7), 13.0, 3.6, name="CD8 infiltration non-responder", radius_mm=0.6, fill="#E58E73", stroke=None, stroke_pt=0.5),
        b.add_text("d_m3", "B–T contact", (25.5, 146.8), 7.0, bold=True, ink="#1E293B", align="right"),
        b.add_shape("d_m3_r", "rect", (28.0, 142.0), 34.0, 3.6, name="B-T proximity responder", radius_mm=0.6, fill="#6BA3BE", stroke=None, stroke_pt=0.5),
        b.add_shape("d_m3_nr", "rect", (28.0, 146.2), 14.0, 3.6, name="B-T proximity non-responder", radius_mm=0.6, fill="#E58E73", stroke=None, stroke_pt=0.5),
        b.add_text("d_leg_r", "Blue: R (n=24) | Coral: NR (n=22)", (44.0, 156.5), 7.0, ink="#334155", align="center"),
        b.add_icon("d_tls_ic", "fs_ed_imm2_tls_ici_responder_biomarker", (73.0, 120.0), 16.0, name="TLS ICI responder biomarker"),
        b.add_icon("d_km_ic", "fs_studio_kaplan_meier_survival", (96.0, 120.0), 16.0, name="Kaplan-Meier survival stratification"),
        b.add_connector("d_c1", "d_tls_ic", "east", "d_km_ic", "west", "activation", "straight", "#6BA3BE", 0.85),
        b.add_text("d_st1", "TLS-high", (81.0, 141.0), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("d_st2", "68% ORR", (81.0, 146.0), 7.0, ink="#475569", align="center"),
        b.add_text("d_st3", "OS benefit", (104.0, 141.0), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("d_st4", "FDR < 0.01", (104.0, 146.0), 7.0, ink="#475569", align="center"),
        b.add_text("d_note", "Wilcoxon BH q < 0.01", (92.5, 156.5), 7.0, ink="#475569", align="center"),
    ]
    b.add_panel_group("panel_d", "D", fd, cd, lyr, name="Panel D: Responder vs Non-Responder Summary", offset_mm=(2.2, 5.78))

    caption = (
        "Multiplexed spatial proteomics and tertiary lymphoid structure microanatomy in the tumor microenvironment. "
        "(A) Cyclic antibody staining and lanthanide heavy-metal tag acquisition on FFPE tissue microarray cores yielding registered 40-plex protein stacks. "
        "(B) Single-cell nuclear and membrane segmentation followed by spatial k-nearest-neighbor (kNN) graph construction and cellular neighborhood (CN1–CN6) clustering. "
        "(C) Tertiary lymphoid structure (TLS) microanatomy highlighting the B-cell follicle, surrounding T-cell zone, follicular dendritic cells (DC/FDC), and PNAd+ high endothelial venules (HEV). "
        "(D) Responder (n = 24) versus non-responder (n = 22) spatial biomarker enrichment and overall survival stratification (BH-adjusted FDR < 0.01)."
    )
    return ("v3_spatial_proteomics_tme_plate.figsmith", "manuscript-plate", caption, b.build())


# ---------------------------------------------------------------------------
# Strict Geometric, Typographic, Overlap & Crossing Auditor
# ---------------------------------------------------------------------------
def _text_bbox(node: Dict[str, Any]) -> Tuple[float, float, float, float]:
    font_mm = float(node["fontPt"]) * 25.4 / 72.0
    full_text = "".join(r["text"] for r in node["runs"])
    lines = full_text.split("\n")
    max_chars = max((len(ln) for ln in lines), default=1)
    # Conservative Arimo proportional average advance (~0.55 em; bold ~0.58 em)
    is_bold = any(r.get("bold") for r in node["runs"])
    char_w = font_mm * (0.58 if is_bold else 0.55)
    w = max_chars * char_w
    line_adv = font_mm * 1.2
    ascent = font_mm * 0.78
    descent = font_mm * 0.22
    x0, y0 = float(node["originMm"][0]), float(node["originMm"][1])
    align = node["align"]
    if align == "center":
        left, right = x0 - w / 2.0, x0 + w / 2.0
    elif align == "right":
        left, right = x0 - w, x0
    else:
        left, right = x0, x0 + w
    top = y0 - ascent
    bottom = y0 + (len(lines) - 1) * line_adv + descent
    return (left, top, right, bottom)


def _node_bbox(node: Dict[str, Any], cat: Dict[str, Dict[str, Any]]) -> Optional[Tuple[float, float, float, float]]:
    t = node["type"]
    if t in ("connector", "scale_bar", "group"):
        return None
    x, y = float(node["originMm"][0]), float(node["originMm"][1])
    if t == "shape":
        return (x, y, x + float(node["widthMm"]), y + float(node["heightMm"]))
    if t == "icon":
        ic = cat[node["iconId"]]
        w = float(node["widthMm"])
        h = w * float(ic["viewbox_height"]) / float(ic["viewbox_width"])
        return (x, y, x + w, y + h)
    if t == "labware":
        return (x, y, x + float(node["widthMm"]), y + float(node["heightMm"]))
    if t == "microplate":
        w = float(node["widthMm"])
        h = w * (85.48 / 127.76)
        return (x, y, x + w, y + h)
    if t == "parametric_dna":
        seg0 = node["spine"]["segments"][0]
        amp = float(node["amplitudeMm"])
        return (x, y - amp, x + float(seg0["end"][0]), y + amp)
    if t == "parametric_membrane":
        seg0 = node["spine"]["segments"][0]
        half_t = float(node["thicknessMm"]) / 2.0
        return (x, y - half_t, x + float(seg0["end"][0]), y + half_t)
    if t == "text":
        return _text_bbox(node)
    return None


def _rects_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 0.0) -> bool:
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def _port_point(node: Dict[str, Any], port: str, cat: Dict[str, Dict[str, Any]]) -> Tuple[float, float]:
    bb = _node_bbox(node, cat)
    assert bb is not None, f"Cannot anchor connector to {node['id']}"
    x1, y1, x2, y2 = bb
    mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    if port == "north":
        return (mx, y1)
    if port == "south":
        return (mx, y2)
    if port == "east":
        return (x2, my)
    if port == "west":
        return (x1, my)
    return (mx, my)


def _segments_intersect(
    p1: Tuple[float, float], p2: Tuple[float, float], p3: Tuple[float, float], p4: Tuple[float, float]
) -> bool:
    def ccw(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
        return (c[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (c[0] - a[0])

    # Ignore shared endpoints
    for u in (p1, p2):
        for v in (p3, p4):
            if math.hypot(u[0] - v[0], u[1] - v[1]) < 1e-3:
                return False
    d1, d2 = ccw(p1, p2, p3), ccw(p1, p2, p4)
    d3, d4 = ccw(p3, p4, p1), ccw(p3, p4, p2)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def audit_geometry_and_polish(doc: Dict[str, Any], cat: Dict[str, Dict[str, Any]], caption: str) -> None:
    doc_id = doc["documentId"]
    nodes = doc["nodes"]
    n_count = len(nodes)
    assert 40 <= n_count <= 110, f"{doc_id}: nodeCount {n_count} outside [40, 110]"

    ab_w = float(doc["artboard"]["widthMm"])
    ab_h = float(doc["artboard"]["heightMm"])
    panels = [nodes[nid] for nid in doc["layers"][0]["roots"] if nodes[nid]["type"] == "group" and nodes[nid]["panel"]]
    assert len(panels) >= 3, f"{doc_id}: expected >=3 panels"

    # Check >= 4 mm outer padding, non-overlapping panels, and row-major panel ordering
    panel_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
    for p in panels:
        fr = p["panel"]["frame"]
        fx, fy, fw, fh = float(fr["x"]), float(fr["y"]), float(fr["w"]), float(fr["h"])
        assert fx >= 4.0 - 1e-6 and fy >= 4.0 - 1e-6, f"{doc_id}/{p['id']}: <4mm top/left padding"
        assert fx + fw <= ab_w - 4.0 + 1e-6 and fy + fh <= ab_h - 4.0 + 1e-6, f"{doc_id}/{p['id']}: <4mm right/bottom padding"
        ltr = p["panel"]["letter"]
        assert f"({ltr})" in caption, f"{doc_id}: caption missing panel ref ({ltr})"
        panel_boxes.append((p["id"], (fx, fy, fx + fw, fy + fh)))

    for i in range(len(panel_boxes)):
        for j in range(i + 1, len(panel_boxes)):
            assert not _rects_overlap(panel_boxes[i][1], panel_boxes[j][1]), (
                f"{doc_id}: overlapping panels {panel_boxes[i][0]} and {panel_boxes[j][0]}"
            )

    # Check row-major ordering (top, left)
    order_keys = [(p["panel"]["frame"]["y"], p["panel"]["frame"]["x"]) for p in panels]
    assert order_keys == sorted(order_keys), f"{doc_id}: panels not in row-major order: {order_keys}"

    # Per-panel child checks: containment, font >= 7pt, stroke >= 0.5pt, zero text/icon overlaps, zero connector crossings
    for p in panels:
        fr = p["panel"]["frame"]
        px1, py1, px2, py2 = float(fr["x"]), float(fr["y"]), float(fr["x"] + fr["w"]), float(fr["y"] + fr["h"])
        text_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        fg_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        conns: List[Tuple[str, Tuple[float, float], Tuple[float, float]]] = []

        for cid in p["children"]:
            n = nodes[cid]
            t = n["type"]
            if t == "text":
                assert float(n["fontPt"]) >= 7.0, f"{doc_id}/{cid}: fontPt {n['fontPt']} < 7.0"
            if t in ("shape", "connector"):
                if n.get("stroke") is not None:
                    assert float(n["strokePt"]) >= 0.5, f"{doc_id}/{cid}: strokePt {n['strokePt']} < 0.5"
            if t == "connector":
                p_from = _port_point(nodes[n["from"]["nodeId"]], n["from"]["port"], cat)
                p_to = _port_point(nodes[n["to"]["nodeId"]], n["to"]["port"], cat)
                conns.append((cid, p_from, p_to))
                continue

            bb = _node_bbox(n, cat)
            if bb is None:
                continue
            assert bb[0] >= px1 - 0.5 and bb[1] >= py1 - 0.5 and bb[2] <= px2 + 0.5 and bb[3] <= py2 + 0.5, (
                f"{doc_id}/{p['id']}/{cid}: bbox {tuple(round(v, 2) for v in bb)} overflows panel {(px1, py1, px2, py2)}"
            )
            if t == "text":
                text_boxes.append((cid, bb))
            elif t in ("icon", "labware", "microplate"):
                fg_boxes.append((cid, bb))

        # Check text-vs-text overlap
        for i in range(len(text_boxes)):
            for j in range(i + 1, len(text_boxes)):
                assert not _rects_overlap(text_boxes[i][1], text_boxes[j][1], pad=0.1), (
                    f"{doc_id}/{p['id']}: text overlap {text_boxes[i][0]} {tuple(round(v,2) for v in text_boxes[i][1])} "
                    f"vs {text_boxes[j][0]} {tuple(round(v,2) for v in text_boxes[j][1])}"
                )

        # Check fg-vs-fg overlap
        for i in range(len(fg_boxes)):
            for j in range(i + 1, len(fg_boxes)):
                assert not _rects_overlap(fg_boxes[i][1], fg_boxes[j][1], pad=0.1), (
                    f"{doc_id}/{p['id']}: icon/widget overlap {fg_boxes[i][0]} vs {fg_boxes[j][0]}"
                )

        # Check text-vs-icon/widget overlap
        for tid, tbb in text_boxes:
            for fid, fbb in fg_boxes:
                assert not _rects_overlap(tbb, fbb, pad=0.05), (
                    f"{doc_id}/{p['id']}: text-vs-icon overlap {tid} {tuple(round(v,2) for v in tbb)} "
                    f"vs {fid} {tuple(round(v,2) for v in fbb)}"
                )

        # Check connector interior crossings (must be 0; FIG-015 threshold is 4)
        crossings = 0
        for i in range(len(conns)):
            for j in range(i + 1, len(conns)):
                if _segments_intersect(conns[i][1], conns[i][2], conns[j][1], conns[j][2]):
                    crossings += 1
        assert crossings == 0, f"{doc_id}/{p['id']}: {crossings} connector crossings"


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

        # Verify parse + canonical byte round-trip
        parsed = parse_no_duplicate_keys(out_path.read_text(encoding="utf-8"))
        assert out_path.read_bytes() == to_canonical_bytes(parsed), f"{filename}: canonical round-trip failed"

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
            "style": "editorial",
            "title": doc["title"],
            "uniqueCredits": len(credits),
            "zeroAttributionEligible": zero_attr,
        }

        # Run strict validator + geometric/polish auditor
        val_res = validate_one(out_path, cat, entry)
        audit_geometry_and_polish(parsed, cat, caption)
        manifest_entries.append(entry)

        print(
            f"PASS {filename:42s} | preset={val_res['preset']:12s} "
            f"| nodes={val_res['nodes']:3d} | icons={val_res['icons']:2d} "
            f"| credits={val_res['credits']:2d} | zeroAttr={val_res['zeroAttr']} | bytes={entry['bytes']}"
        )

    manifest_path = OUT_DIR / "manifest_batch_01.json"
    manifest_bytes = to_canonical_bytes(manifest_entries)
    manifest_path.write_bytes(manifest_bytes)

    # Verify manifest parses cleanly as JSON array of 4 records
    loaded_manifest = parse_no_duplicate_keys(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(loaded_manifest, list) and len(loaded_manifest) == 4
    print(f"\nWrote {manifest_path} ({len(manifest_bytes)} bytes) — ALL 4 templates validated with 0 errors!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
