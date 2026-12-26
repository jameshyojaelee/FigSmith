#!/usr/bin/env python3
"""Generate FigSmith V3 Publication Figure Batch 10: Animated Motion Studio Graphical Abstracts.

Outputs 4 complete, canonical, publication-grade `.figsmith` templates with valid
declarative `motion` timelines and a manifest array inside `corpus/templates/v3_figures/`:
  1. v3_motion_crispr_prime_edit_abstract.figsmith      (nature-2col, 183 x 136 mm, panels a-d)
  2. v3_motion_cart_synapse_killing_abstract.figsmith   (nature-2col, 183 x 136 mm, panels a-d)
  3. v3_motion_lnp_mrna_delivery_abstract.figsmith      (cell-2col,   174 x 138 mm, panels A-D)
  4. v3_motion_spatial_omics_discovery_abstract.figsmith (science-2col, 121 x 172 mm, panels A-D)

Every icon is queried dynamically from `corpus/packs/pack-core-hero.fspack`,
every credit carries exact `sha256_raw`, `sha256_norm`, and `spdx` (100% CC0-1.0 /
US-Gov-PD zero-attribution eligible), and all 4 files are validated via
`validate_templates.validate_one(...)`, geometric/polish checks, and full
`figsmith-core/src/motion.rs` structural & export-readiness parity checks.
"""
from __future__ import annotations

import hashlib
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_templates import (  # noqa: E402
    TEMPLATES_DIR,
    SceneBuilder,
    load_hero_catalog,
    to_canonical_bytes,
)
from validate_templates import (  # noqa: E402
    ID_RE,
    parse_no_duplicate_keys,
    validate_one,
)

OUT_DIR = TEMPLATES_DIR / "v3_figures"


class V3MotionSceneBuilder(SceneBuilder):
    """Canonical V3 SceneBuilder supporting V2 optional keys and Motion Studio V1 timelines."""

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
        super().__init__(
            catalog=catalog,
            document_id=document_id,
            title=title,
            preset=preset,
            height_mm=height_mm,
            palette=palette,
            background_hex=background_hex,
            caption_panel_refs=caption_panel_refs,
        )
        self.motion: Optional[Dict[str, Any]] = None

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
        offset_mm: Tuple[float, float] = (1.8, 4.8),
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
        accent_hex: str,
        title_pt: float = 8.0,
        title_dx: float = 8.5,
        header_h: float = 8.4,
    ) -> List[str]:
        """Publication-grade panel card with subtle tinted header bar and bold title."""
        x, y, w, h = frame
        bg = self.add_shape(
            f"{prefix}_bg",
            "rect",
            (x + 0.4, y + 0.4),
            w - 0.8,
            h - 0.8,
            name=f"{prefix} panel card",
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
            fill="#F1F5F9",
            stroke=None,
            stroke_pt=0.5,
        )
        bar = self.add_shape(
            f"{prefix}_accent",
            "rect",
            (x + 0.6, y + header_h + 0.2),
            w - 1.2,
            0.7,
            name=f"{prefix} header rule",
            radius_mm=0.3,
            fill=accent_hex,
            stroke=None,
            stroke_pt=0.5,
            opacity=0.85,
        )
        ttl = self.add_text(
            f"{prefix}_title",
            title,
            (x + title_dx, y + header_h * 0.72),
            font_pt=title_pt,
            bold=True,
            ink="#0F172A",
            align="left",
        )
        return [bg, hdr, bar, ttl]

    def set_motion(
        self,
        beats: List[Dict[str, Any]],
        tracks: List[Dict[str, Any]],
        duration_s: float = 20.0,
        preset: str = "journal-abstract-16x9",
        backdrop: str = "paper",
        seamless_loop: bool = False,
        doi: Optional[str] = None,
    ) -> None:
        self.motion = {
            "backdrop": backdrop,
            "beats": beats,
            "citation": {"doi": doi, "title": self.title},
            "durationS": duration_s,
            "preset": preset,
            "seamlessLoop": seamless_loop,
            "tracks": tracks,
            "version": 1,
        }

    def build(self) -> Dict[str, Any]:
        doc = super().build()
        if self.motion is not None:
            doc["motion"] = self.motion
        return doc


# ---------------------------------------------------------------------------
# Motion action helpers (exact figsmith-core/src/motion.rs camelCase schema)
# ---------------------------------------------------------------------------
def act_fade_in(start_s: float, duration_s: float, easing: str = "ease_out") -> Dict[str, Any]:
    return {"durationS": round(duration_s, 3), "easing": easing, "kind": "fade_in", "startS": round(start_s, 3)}


def act_scale_pop(
    start_s: float, duration_s: float, from_scale: float = 0.84, easing: str = "spring"
) -> Dict[str, Any]:
    return {
        "durationS": round(duration_s, 3),
        "easing": easing,
        "fromScale": round(from_scale, 3),
        "kind": "scale_pop",
        "startS": round(start_s, 3),
    }


def act_draw(start_s: float, duration_s: float, easing: str = "ease_out") -> Dict[str, Any]:
    return {"durationS": round(duration_s, 3), "easing": easing, "kind": "draw_connector", "startS": round(start_s, 3)}


def act_move_to(
    start_s: float,
    duration_s: float,
    from_dx: float = 0.0,
    from_dy: float = 0.0,
    dx: float = 0.0,
    dy: float = 0.0,
    arc_mm: Optional[float] = None,
    easing: str = "ease_out",
) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "durationS": round(duration_s, 3),
        "dxMm": round(dx, 2),
        "dyMm": round(dy, 2),
        "easing": easing,
        "fromDxMm": round(from_dx, 2),
        "fromDyMm": round(from_dy, 2),
        "holdEnd": True,
        "kind": "move_to",
        "startS": round(start_s, 3),
    }
    if arc_mm is not None:
        out["arcMm"] = round(arc_mm, 2)
    return out


def act_clip_reveal(
    start_s: float, duration_s: float, direction: str = "left_to_right", easing: str = "ease_out"
) -> Dict[str, Any]:
    return {
        "direction": direction,
        "durationS": round(duration_s, 3),
        "easing": easing,
        "kind": "clip_reveal",
        "startS": round(start_s, 3),
    }


def act_pulse(start_s: float, duration_s: float, strength: float = 0.65, easing: str = "ease_in_out") -> Dict[str, Any]:
    return {
        "durationS": round(duration_s, 3),
        "easing": easing,
        "kind": "pulse_highlight",
        "startS": round(start_s, 3),
        "strength": round(strength, 3),
    }


def act_slide_in(
    start_s: float, duration_s: float, offset_mm: Tuple[float, float], easing: str = "ease_out"
) -> Dict[str, Any]:
    return {
        "durationS": round(duration_s, 3),
        "easing": easing,
        "kind": "slide_in",
        "offsetMm": [round(offset_mm[0], 2), round(offset_mm[1], 2)],
        "startS": round(start_s, 3),
    }


def make_track(node_id: str, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {"actions": actions, "nodeId": node_id}


def make_beat(
    bid: str,
    title: str,
    caption: str,
    start_s: float,
    end_s: float,
    camera: Tuple[float, float, float],
    spotlight_nodes: List[str],
    dim_opacity: float = 0.25,
) -> Dict[str, Any]:
    return {
        "camera": [round(camera[0], 2), round(camera[1], 2), round(camera[2], 3)],
        "caption": caption,
        "endS": round(end_s, 3),
        "id": bid,
        "spotlight": {"dimOpacity": round(dim_opacity, 3), "nodeIds": spotlight_nodes},
        "startS": round(start_s, 3),
        "title": title,
    }


# ---------------------------------------------------------------------------
# Figure 1: CRISPR Prime Editing Animated Graphical Abstract (nature-2col)
# ---------------------------------------------------------------------------
def build_fig_01_prime_edit(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3MotionSceneBuilder(
        cat,
        document_id="v3_motion_crispr_prime_edit_abstract",
        title="Prime editing mechanism: from pegRNA target search to scarless genomic correction",
        preset="nature-2col",
        height_mm=136.0,
        palette="editorial",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Animated Prime Editing Abstract")

    # Panel a (4, 4, 86, 62): Beat 1 — Cas9-nickase + pegRNA target search
    fa = (4.0, 4.0, 86.0, 62.0)
    ca = b.add_panel_chrome("a", fa, "Beat 1 · Cas9-nickase & pegRNA search", "#0072B2")
    ca += [
        # All 3 icons share exact vertical center cy = 22.0 mm so horizontal connectors are dead level
        b.add_icon("a_pegrna", "fs_ed_epi_pegrna_engineered_epegrna", (12.0, 15.5), 13.0, name="Engineered epegRNA"),
        b.add_icon("a_pe", "fs_ed_prime_editor", (40.0, 15.0), 14.0, name="Cas9-H840A–M-MLV RT editor"),
        b.add_icon("a_chrom", "fs_ed_nucleosome_chromatin", (70.0, 16.0), 12.0, name="Accessible target chromatin"),
        b.add_connector("a_c1", "a_pegrna", "east", "a_pe", "west", "binding", "straight", "#0072B2", 0.9, badge="RNP"),
        b.add_connector("a_c2", "a_pe", "east", "a_chrom", "west", "activation", "straight", "#0072B2", 0.9, badge="PAM"),
        b.add_text("a_l1", "epegRNA (PBS+RTT)", (18.5, 32.2), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l2", "Cas9-H840A–RT", (47.0, 32.2), 7.0, ink="#1E293B", align="center"),
        b.add_text("a_l3", "Open locus", (76.0, 32.2), 7.0, ink="#1E293B", align="center"),
        b.add_dna(
            "a_dna",
            (10.0, 41.5),
            74.0,
            name="Target genomic B-DNA duplex",
            pitch_mm=10.5,
            amplitude_mm=2.2,
            strands=("slot1", "slot4"),
        ),
        b.add_shape(
            "a_nick_pill",
            "rect",
            (9.0, 51.0),
            76.0,
            10.5,
            name="Target search summary pill",
            radius_mm=1.8,
            fill=None,
            stroke="#0072B2",
            stroke_pt=0.75,
        ),
        b.add_text(
            "a_nick_t1",
            "NGG PAM scan · Cas9-H840A nicks 3 bp upstream",
            (47.0, 57.3),
            7.0,
            bold=True,
            ink="#0F172A",
            align="center",
        ),
    ]
    b.add_panel_group("panel_a", "a", fa, ca, lyr, name="Panel a: Cas9-nickase and pegRNA target search")

    # Panel b (93, 4, 86, 62): Beat 2 — 3'-flap reverse transcription
    fb = (93.0, 4.0, 86.0, 62.0)
    cb = b.add_panel_chrome("b", fb, "Beat 2 · 3'-flap reverse transcription", "#E69F00")
    cb += [
        # Exact vertical center cy = 22.0 mm across all 3 icons
        b.add_icon("b_rnp", "fs_ed_cas9_rnp", (97.0, 15.5), 13.0, name="Nicked R-loop complex"),
        b.add_icon("b_rtt", "fs_ed_mrna_transcript", (125.0, 15.5), 13.0, name="RT template RNA strand"),
        b.add_icon("b_flap", "fs_ed_epi_twin_prime_editing_pe", (156.0, 15.0), 14.0, name="3'-flap RT synthesis"),
        b.add_connector("b_c1", "b_rnp", "east", "b_rtt", "west", "catalysis", "straight", "#D55E00", 0.9, badge="PBS"),
        b.add_connector("b_c2", "b_rtt", "east", "b_flap", "west", "activation", "straight", "#D55E00", 0.95, badge="RT"),
        b.add_text("b_l1", "3'-OH primer", (103.5, 32.2), 7.0, ink="#1E293B", align="center"),
        b.add_text("b_l2", "RT template", (131.5, 32.2), 7.0, ink="#1E293B", align="center"),
        b.add_text("b_l3", "Edited 3'-flap", (163.0, 32.2), 7.0, ink="#1E293B", align="center"),
        b.add_dna(
            "b_dna",
            (99.0, 41.5),
            74.0,
            name="B-DNA with primed 3'-flap extension",
            pitch_mm=10.5,
            amplitude_mm=2.2,
            strands=("slot2", "slot4"),
        ),
        b.add_shape(
            "b_rt_pill",
            "rect",
            (98.0, 51.0),
            76.0,
            10.5,
            name="RT polymerization pill",
            radius_mm=1.8,
            fill=None,
            stroke="#E69F00",
            stroke_pt=0.75,
        ),
        b.add_text(
            "b_rt_t1",
            "M-MLV RT copies encoded edit onto 3'-DNA flap",
            (136.0, 57.3),
            7.0,
            bold=True,
            ink="#0F172A",
            align="center",
        ),
    ]
    b.add_panel_group("panel_b", "b", fb, cb, lyr, name="Panel b: 3-prime flap reverse transcription")

    # Panel c (4, 70, 86, 62): Beat 3 — Flap equilibration & DNA mismatch repair
    fc = (4.0, 70.0, 86.0, 62.0)
    cc = b.add_panel_chrome("c", fc, "Beat 3 · Flap equilibration & MMR", "#CC79A7")
    cc += [
        # Exact vertical center cy = 88.5 mm across all 4 icons
        b.add_icon("c_fen1", "fs_ed_epi_fen1_flap_endonuclease", (8.0, 82.0), 13.0, name="FEN1 5'-flap excision"),
        b.add_icon("c_lig1", "fs_ed_epi_dna_ligase_i_okazaki", (32.0, 82.0), 13.0, name="DNA ligase I sealing"),
        b.add_icon("c_muts", "fs_ed_epi_mmr_msh2_msh6_clamp", (56.0, 82.5), 12.0, name="MutS-alpha MSH2-MSH6"),
        b.add_icon("c_mutl", "fs_ed_epi_mmr_mlh1_pms2_nickase", (74.0, 82.5), 12.0, name="MutL-alpha MLH1-PMS2"),
        b.add_connector("c_c1", "c_fen1", "east", "c_lig1", "west", "catalysis", "straight", "stroke", 0.9),
        b.add_connector("c_c2", "c_lig1", "east", "c_muts", "west", "modulation", "straight", "stroke", 0.85),
        b.add_connector("c_c3", "c_muts", "east", "c_mutl", "west", "activation", "straight", "stroke", 0.85),
        b.add_text("c_l1", "FEN1 excises\n5' flap", (14.5, 99.0), 7.0, ink="#1E293B", align="center"),
        b.add_text("c_l2", "Ligase I\nseals nick", (38.5, 99.0), 7.0, ink="#1E293B", align="center"),
        b.add_text("c_l3", "MSH2-MSH6\nclamp", (62.0, 99.0), 7.0, ink="#1E293B", align="center"),
        b.add_text("c_l4", "MLH1-PMS2\nMMR", (80.0, 99.0), 7.0, ink="#1E293B", align="center"),
        b.add_shape(
            "c_mmr_pill",
            "rect",
            (9.0, 114.0),
            76.0,
            12.0,
            name="PE4/PE5 MMR evasion pill",
            radius_mm=1.8,
            fill=None,
            stroke="#CC79A7",
            stroke_pt=0.75,
        ),
        b.add_text(
            "c_mmr_t1",
            "PE4/PE5: MLH1dn blocks MMR reversion of edit",
            (47.0, 121.0),
            7.0,
            bold=True,
            ink="#1E293B",
            align="center",
        ),
    ]
    b.add_panel_group("panel_c", "c", fc, cc, lyr, name="Panel c: Flap equilibration and DNA mismatch repair")

    # Panel d (93, 70, 86, 62): Beat 4 — Permanent scarless genomic correction
    fd = (93.0, 70.0, 86.0, 62.0)
    cd = b.add_panel_chrome("d", fd, "Beat 4 · Permanent scarless correction", "#009E73")
    cd += [
        # Exact vertical center cy = 87.0 mm across DNA duplex, NGS flowcell, and cohort icons
        b.add_dna(
            "d_dna",
            (98.0, 87.0),
            38.0,
            name="Corrected genomic B-DNA duplex",
            pitch_mm=9.5,
            amplitude_mm=2.2,
            strands=("slot5", "slot1"),
        ),
        b.add_icon("d_seq", "fs_ed_sequencing_flowcell", (145.0, 81.0), 12.0, name="Amplicon NGS verification"),
        b.add_icon("d_clin", "fs_ed_clinical_cohort", (164.0, 81.0), 12.0, name="Therapeutic genetic rescue"),
        b.add_connector("d_c1", "d_dna", "east", "d_seq", "west", "catalysis", "straight", "stroke", 0.9),
        b.add_connector("d_c2", "d_seq", "east", "d_clin", "west", "stimulation", "straight", "#0072B2", 0.9),
        b.add_text("d_l1", "Scarless edited duplex", (117.0, 96.8), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("d_l2", "NGS QC", (151.0, 96.8), 7.0, ink="#1E293B", align="center"),
        b.add_text("d_l3", "Durable rescue", (170.0, 96.8), 7.0, ink="#1E293B", align="center"),
        # Quantitative summary bar tracks
        b.add_shape("d_bar1_bg", "rect", (98.0, 104.5), 76.0, 5.2, name="PE5 efficiency track", radius_mm=1.2, fill="#F1F5F9", stroke="#CBD5E1", stroke_pt=0.5),
        b.add_shape("d_bar1_fill", "rect", (98.0, 104.5), 52.0, 5.2, name="PE5 efficiency fill", radius_mm=1.2, fill="#009E73", stroke=None, stroke_pt=0.5),
        b.add_text("d_bar1_lbl", "PE5 precise edit: 68%  |  Indels: <0.8%", (136.0, 113.8), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("d_badge", "rect", (98.0, 118.0), 76.0, 9.0, name="DSB-free validation pill", radius_mm=1.8, fill=None, stroke="#009E73", stroke_pt=0.75),
        b.add_text("d_badge_t", "DSB-free · All 12 base substitutions & indels", (136.0, 123.6), 7.0, bold=True, ink="#065F46", align="center"),
    ]
    b.add_panel_group("panel_d", "d", fd, cd, lyr, name="Panel d: Permanent scarless genomic correction")

    # Declarative Motion Studio timeline (4 beats, 20 s @ 30 fps = 600 frames)
    beats = [
        make_beat(
            "beat_1_target_search",
            "Cas9-nickase & pegRNA search",
            "epegRNA loads Cas9-H840A–RT to scan open chromatin and nick the non-target strand 3 bp upstream of PAM.",
            0.0, 5.0, (47.0, 35.0, 1.65),
            ["panel_a"],
        ),
        make_beat(
            "beat_2_rt_flap",
            "3'-flap reverse transcription",
            "PBS hybridizes the nicked 3'-OH primer; M-MLV RT copies the encoded edit onto the 3' DNA flap.",
            5.0, 10.0, (136.0, 35.0, 1.65),
            ["panel_b"],
        ),
        make_beat(
            "beat_3_flap_mmr",
            "Flap equilibration & MMR",
            "FEN1 excises the unedited 5' flap, Ligase I seals the nick, and PE4/PE5 MLH1dn evades MMR reversion.",
            10.0, 15.0, (47.0, 101.0, 1.65),
            ["panel_c"],
        ),
        make_beat(
            "beat_4_scarless_edit",
            "Permanent scarless correction",
            "Heteroduplex resolution yields permanent DSB-free correction (68% PE5 efficiency, <0.8% indels).",
            15.0, 20.0, (136.0, 101.0, 1.65),
            ["panel_d"],
        ),
    ]
    tracks = [
        # Beat 1 (0–5 s)
        make_track("a_dna", [act_draw(0.2, 1.1)]),
        make_track("a_pegrna", [act_fade_in(0.3, 0.4), act_move_to(0.3, 0.8, from_dy=-3.0)]),
        make_track("a_l1", [act_fade_in(0.6, 0.45)]),
        make_track("a_c1", [act_draw(1.1, 0.5)]),
        make_track("a_pe", [act_fade_in(1.4, 0.4), act_move_to(1.4, 0.85, from_dx=4.0), act_pulse(2.5, 0.65, 0.65)]),
        make_track("a_l2", [act_fade_in(1.8, 0.45)]),
        make_track("a_c2", [act_draw(2.1, 0.5)]),
        make_track("a_chrom", [act_scale_pop(2.5, 0.55, 0.82)]),
        make_track("a_l3", [act_fade_in(2.7, 0.45)]),
        make_track("a_nick_pill", [act_fade_in(3.1, 0.55), act_pulse(3.8, 0.65, 0.55)]),
        make_track("a_nick_t1", [act_fade_in(3.2, 0.55)]),
        # Beat 2 (5–10 s)
        make_track("b_dna", [act_draw(5.2, 1.1)]),
        make_track("b_rnp", [act_scale_pop(5.4, 0.55, 0.84)]),
        make_track("b_l1", [act_fade_in(5.6, 0.45)]),
        make_track("b_c1", [act_draw(5.9, 0.5)]),
        make_track("b_rtt", [act_slide_in(6.2, 0.65, (-4.0, 0.0))]),
        make_track("b_l2", [act_fade_in(6.5, 0.45)]),
        make_track("b_c2", [act_draw(6.8, 0.55)]),
        make_track("b_flap", [act_scale_pop(7.2, 0.6, 0.8), act_pulse(7.9, 0.7, 0.7)]),
        make_track("b_l3", [act_fade_in(7.5, 0.45)]),
        make_track("b_rt_pill", [act_clip_reveal(8.2, 0.75, "left_to_right")]),
        make_track("b_rt_t1", [act_fade_in(8.4, 0.55)]),
        # Beat 3 (10–15 s)
        make_track("c_fen1", [act_fade_in(10.3, 0.4), act_move_to(10.3, 0.75, from_dy=-3.0)]),
        make_track("c_l1", [act_fade_in(10.6, 0.45)]),
        make_track("c_c1", [act_draw(11.0, 0.5)]),
        make_track("c_lig1", [act_scale_pop(11.4, 0.55, 0.85)]),
        make_track("c_l2", [act_fade_in(11.6, 0.45)]),
        make_track("c_c2", [act_draw(11.9, 0.5)]),
        make_track("c_muts", [act_fade_in(12.3, 0.5)]),
        make_track("c_l3", [act_fade_in(12.5, 0.45)]),
        make_track("c_c3", [act_draw(12.7, 0.5)]),
        make_track("c_mutl", [act_scale_pop(13.1, 0.5, 0.86)]),
        make_track("c_l4", [act_fade_in(13.3, 0.45)]),
        make_track("c_mmr_pill", [act_fade_in(13.5, 0.55), act_pulse(14.1, 0.65, 0.7)]),
        make_track("c_mmr_t1", [act_fade_in(13.6, 0.55)]),
        # Beat 4 (15–20 s)
        make_track("d_dna", [act_draw(15.2, 1.1), act_pulse(16.4, 0.7, 0.6)]),
        make_track("d_l1", [act_fade_in(15.8, 0.5)]),
        make_track("d_c1", [act_draw(16.2, 0.5)]),
        make_track("d_seq", [act_scale_pop(16.6, 0.55, 0.84)]),
        make_track("d_l2", [act_fade_in(16.8, 0.45)]),
        make_track("d_c2", [act_draw(17.1, 0.5)]),
        make_track("d_clin", [act_scale_pop(17.5, 0.55, 0.84)]),
        make_track("d_l3", [act_fade_in(17.7, 0.45)]),
        make_track("d_bar1_fill", [act_clip_reveal(17.9, 0.85, "left_to_right")]),
        make_track("d_bar1_lbl", [act_fade_in(18.1, 0.55)]),
        make_track("d_badge", [act_fade_in(18.5, 0.55), act_pulse(19.1, 0.7, 0.75)]),
        make_track("d_badge_t", [act_fade_in(18.6, 0.55)]),
    ]
    b.set_motion(beats=beats, tracks=tracks, duration_s=20.0, preset="journal-abstract-16x9", backdrop="paper")

    caption = (
        "Animated graphical abstract of CRISPR prime editing across four narrative beats. "
        "(a) Engineered pegRNA (epegRNA) complexes with Cas9-H840A nickase fused to M-MLV reverse transcriptase to scan an accessible B-DNA locus and nick the non-target strand 3 bp upstream of the NGG PAM. "
        "(b) Primer-binding site (PBS) hybridization initiates 3'-flap reverse transcription directly copying the encoded edit from the RT template. "
        "(c) Competitive 3'/5'-flap equilibration resolves via FEN1 5'-flap excision and DNA ligase I sealing, while dominant-negative MLH1dn (PE4/PE5) suppresses MSH2–MSH6/MLH1–PMS2 mismatch repair reversion. "
        "(d) Permanent, double-strand-break-free genomic correction verified by amplicon sequencing (68% PE5 editing, <0.8% indels)."
    )
    return ("v3_motion_crispr_prime_edit_abstract.figsmith", "workflow-abstract", caption, b.build())


# ---------------------------------------------------------------------------
# Figure 2: CAR-T Immunological Synapse & Solid-Tumor Cytolysis (nature-2col)
# ---------------------------------------------------------------------------
def build_fig_02_cart_synapse(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3MotionSceneBuilder(
        cat,
        document_id="v3_motion_cart_synapse_killing_abstract",
        title="CAR-T immunological synapse formation and solid-tumor cytolysis",
        preset="nature-2col",
        height_mm=136.0,
        palette="cell-vibrant",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Animated CAR-T Synapse Abstract")

    # Panel a (4, 4, 86, 62): Beat 1 — Tumor antigen recognition & CAR clustering
    fa = (4.0, 4.0, 86.0, 62.0)
    ca = b.add_panel_chrome("a", fa, "Beat 1 · Antigen binding & CAR clustering", "#0072B2")
    ca += [
        b.add_icon("a_tumor", "fs_ed_tumor_cell", (8.0, 15.0), 12.0, name="Solid tumor cell"),
        b.add_icon("a_car", "fs_ed_car_receptor", (36.0, 15.0), 12.0, name="CAR scFv–CD28/4-1BB–CD3z"),
        b.add_icon("a_syn", "fs_ed_sig_immunological_synapse", (69.0, 15.0), 12.0, name="cSMAC/pSMAC synapse cluster"),
        b.add_connector("a_c1", "a_tumor", "east", "a_car", "west", "binding", "straight", "#0072B2", 0.9, badge="Ag"),
        b.add_connector("a_c2", "a_car", "east", "a_syn", "west", "activation", "straight", "#D55E00", 0.9, badge="ITAM"),
        b.add_text("a_l1", "Tumor Ag+", (14.0, 30.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("a_l2", "CAR engagement", (42.0, 30.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("a_l3", "cSMAC cluster", (75.0, 30.8), 7.0, ink="#0F172A", align="center"),
        # Parametric CAR-T membrane with 2 docked membrane_mid receptors (niaid_510, niaid_430)
        b.add_icon("a_dock1", "niaid_510", (24.0, 36.5), 9.0, name="Docked CAR-T receptor 1"),
        b.add_icon("a_dock2", "niaid_430", (56.0, 36.5), 9.0, name="Docked CAR-T receptor 2"),
        b.add_membrane(
            "a_mem",
            (10.0, 41.0),
            74.0,
            curve_y=-1.2,
            name="CAR-T plasma membrane bilayer",
            docks=[
                {"gapMm": 7.5, "iconId": "a_dock1", "side": "left", "t": 0.25},
                {"gapMm": 7.5, "iconId": "a_dock2", "side": "left", "t": 0.68},
            ],
            head="slot1",
            tail="slot2",
        ),
        b.add_shape("a_pill", "rect", (9.0, 52.0), 76.0, 9.8, name="Synapse formation note", radius_mm=1.8, fill=None, stroke="#0072B2", stroke_pt=0.75),
        b.add_text("a_pill_t", "CAR clustering recruits Lck & ZAP-70 onto CD3ζ", (47.0, 57.9), 7.0, bold=True, ink="#0F172A", align="center"),
    ]
    b.add_panel_group("panel_a", "a", fa, ca, lyr, name="Panel a: Tumor antigen recognition and CAR clustering")

    # Panel b (93, 4, 86, 62): Beat 2 — Polarized lytic granule docking
    fb = (93.0, 4.0, 86.0, 62.0)
    cb = b.add_panel_chrome("b", fb, "Beat 2 · Polarized lytic granule docking", "#E69F00")
    cb += [
        b.add_icon("b_ctl", "fs_ed_cd8_t_cell", (97.0, 15.0), 12.0, name="Polarized CAR-T effector"),
        b.add_icon("b_gran", "fs_ed_org_spec_cytotoxic_granule", (127.0, 15.0), 12.0, name="Perforin-granzyme lytic granule"),
        b.add_icon("b_exo", "fs_ed_exocytosis_vesicle", (159.0, 15.0), 12.0, name="Secretory cleft exocytosis"),
        b.add_connector("b_c1", "b_ctl", "east", "b_gran", "west", "transport", "straight", "stroke", 0.9, badge="MTOC"),
        b.add_connector("b_c2", "b_gran", "east", "b_exo", "west", "activation", "straight", "#D55E00", 0.9, badge="Ca2+"),
        b.add_text("b_l1", "MTOC reorients", (103.0, 30.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("b_l2", "Lytic granules", (133.0, 30.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("b_l3", "SNARE fusion", (165.0, 30.8), 7.0, ink="#0F172A", align="center"),
        b.add_icon("b_dock", "niaid_651", (131.5, 36.5), 9.0, name="Synaptic secretory cleft receptor"),
        b.add_membrane(
            "b_mem",
            (99.0, 41.0),
            74.0,
            curve_y=1.2,
            name="Secretory domain membrane",
            docks=[{"gapMm": 8.0, "iconId": "b_dock", "side": "right", "t": 0.5}],
            head="slot2",
            tail="slot4",
        ),
        b.add_shape("b_pill", "rect", (98.0, 52.0), 76.0, 9.8, name="Granule polarization note", radius_mm=1.8, fill=None, stroke="#E69F00", stroke_pt=0.75),
        b.add_text("b_pill_t", "Rab27a/Munc13-4 dock granules at secretory cleft", (136.0, 57.9), 7.0, bold=True, ink="#0F172A", align="center"),
    ]
    b.add_panel_group("panel_b", "b", fb, cb, lyr, name="Panel b: Polarized lytic granule docking")

    # Panel c (4, 70, 86, 62): Beat 3 — Perforin pore & granzyme B induction of apoptosis
    fc = (4.0, 70.0, 86.0, 62.0)
    cc = b.add_panel_chrome("c", fc, "Beat 3 · Perforin pore & granzyme B lysis", "#CC79A7")
    cc += [
        b.add_icon("c_pore", "fs_ed_sig_perforin_granzyme_pore", (8.0, 81.5), 12.0, name="Perforin oligomeric pore"),
        b.add_icon("c_gzmb", "fs_ed_imm2_nk_granzyme_b_bid_casp3", (37.0, 81.5), 12.0, name="Granzyme B Bid/Caspase-3 cascade"),
        b.add_icon("c_apop", "fs_ed_apoptotic_cell", (68.0, 81.5), 12.0, name="Apoptotic tumor cell"),
        b.add_connector("c_c1", "c_pore", "east", "c_gzmb", "west", "transport", "straight", "stroke", 0.95, badge="GzmB"),
        b.add_connector("c_c2", "c_gzmb", "east", "c_apop", "west", "activation", "straight", "stroke", 0.95, badge="Casp3"),
        b.add_text("c_l1", "Perforin pore", (14.0, 97.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("c_l2", "tBid / Casp-3", (43.0, 97.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("c_l3", "Tumor apoptosis", (74.0, 97.2), 7.0, ink="#0F172A", align="center"),
        b.add_icon("c_dock", "niaid_700", (42.5, 102.5), 9.0, name="Tumor target membrane receptor"),
        b.add_membrane(
            "c_mem",
            (10.0, 107.0),
            74.0,
            curve_y=-1.0,
            name="Permeabilized tumor plasma membrane",
            docks=[{"gapMm": 8.0, "iconId": "c_dock", "side": "left", "t": 0.5}],
            head="slot4",
            tail="slot5",
        ),
        b.add_shape("c_pill", "rect", (9.0, 118.0), 76.0, 9.8, name="Cytolysis cascade note", radius_mm=1.8, fill=None, stroke="#CC79A7", stroke_pt=0.75),
        b.add_text("c_pill_t", "Ca²⁺ perforin pores deliver granzyme B for lysis", (47.0, 123.9), 7.0, bold=True, ink="#7F1D1D", align="center"),
    ]
    b.add_panel_group("panel_c", "c", fc, cc, lyr, name="Panel c: Perforin pore and granzyme B apoptosis")

    # Panel d (93, 70, 86, 62): Beat 4 — Serial killing & memory T-cell expansion
    fd = (93.0, 70.0, 86.0, 62.0)
    cd = b.add_panel_chrome("d", fd, "Beat 4 · Serial killing & memory pool", "#009E73")
    cd += [
        b.add_icon("d_sph", "fs_ed_tumor_spheroid", (97.0, 81.5), 12.0, name="Cleared tumor spheroid"),
        b.add_icon("d_memt", "fs_ed_sig_cd27_cd70_memory", (127.0, 81.5), 12.0, name="CD27-CD70 memory expansion"),
        b.add_icon("d_quad", "fs_ed_omx_t_cell_memory_quadrants", (159.0, 81.5), 12.0, name="TSCM and TCM persistence quadrants"),
        b.add_connector("d_c1", "d_sph", "east", "d_memt", "west", "activation", "straight", "#009E73", 0.9, badge="3-6/h"),
        b.add_connector("d_c2", "d_memt", "east", "d_quad", "west", "stimulation", "straight", "#0072B2", 0.9, badge="TSCM"),
        b.add_text("d_l1", "Serial lysis", (103.0, 97.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("d_l2", "Memory expansion", (133.0, 97.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("d_l3", "TSCM / TCM fate", (165.0, 97.2), 7.0, ink="#0F172A", align="center"),
        b.add_shape("d_bar_bg", "rect", (98.0, 104.5), 76.0, 5.2, name="Tumor cytolysis KPI bar", radius_mm=1.2, fill="#F1F5F9", stroke="#CBD5E1", stroke_pt=0.5),
        b.add_shape("d_bar_fill", "rect", (98.0, 104.5), 64.0, 5.2, name="Tumor cytolysis fill", radius_mm=1.2, fill="#009E73", stroke=None, stroke_pt=0.5),
        b.add_text("d_bar_lbl", "Specific lysis: 84% (E:T 1:2)  |  TSCM/TCM: +3.4×", (136.0, 113.8), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("d_pill", "rect", (98.0, 118.0), 76.0, 9.8, name="Durable immunity summary", radius_mm=1.8, fill=None, stroke="#009E73", stroke_pt=0.75),
        b.add_text("d_pill_t", "Synapse detachment drives serial lysis & memory", (136.0, 123.9), 7.0, bold=True, ink="#065F46", align="center"),
    ]
    b.add_panel_group("panel_d", "d", fd, cd, lyr, name="Panel d: Serial killing and memory T-cell expansion")

    beats = [
        make_beat(
            "beat_1_car_clustering",
            "Antigen recognition & CAR clustering",
            "Tumor antigen engagement clusters CAR dimers on the T-cell bilayer, triggering CD3ζ phosphorylation.",
            0.0, 5.0, (47.0, 35.0, 1.65),
            ["panel_a"],
        ),
        make_beat(
            "beat_2_granule_docking",
            "Polarized lytic granule docking",
            "MTOC reorientation delivers perforin/granzyme granules to the secretory cleft for Ca2+-dependent fusion.",
            5.0, 10.0, (136.0, 35.0, 1.65),
            ["panel_b"],
        ),
        make_beat(
            "beat_3_perforin_lysis",
            "Perforin pore & granzyme B lysis",
            "Perforin pores permeabilize the tumor membrane, importing granzyme B to cleave Bid and activate caspase-3.",
            10.0, 15.0, (47.0, 101.0, 1.65),
            ["panel_c"],
        ),
        make_beat(
            "beat_4_serial_memory",
            "Serial killing & memory expansion",
            "Detaching CAR-T effectors kill 3–6 targets/h while expanding stem-like TSCM/TCM memory pools.",
            15.0, 20.0, (136.0, 101.0, 1.65),
            ["panel_d"],
        ),
    ]
    tracks = [
        # Beat 1
        make_track("a_mem", [act_draw(0.2, 1.0)]),
        make_track("a_tumor", [act_fade_in(0.4, 0.35), act_move_to(0.4, 0.8, from_dx=-4.0)]),
        make_track("a_l1", [act_fade_in(0.7, 0.45)]),
        make_track("a_c1", [act_draw(1.1, 0.5)]),
        make_track("a_car", [act_scale_pop(1.5, 0.55, 0.82), act_pulse(2.2, 0.65, 0.7)]),
        make_track("a_l2", [act_fade_in(1.7, 0.45)]),
        make_track("a_dock1", [act_scale_pop(1.7, 0.5, 0.85)]),
        make_track("a_dock2", [act_scale_pop(1.9, 0.5, 0.85)]),
        make_track("a_c2", [act_draw(2.2, 0.5)]),
        make_track("a_syn", [act_scale_pop(2.7, 0.55, 0.84)]),
        make_track("a_l3", [act_fade_in(2.9, 0.45)]),
        make_track("a_pill", [act_fade_in(3.3, 0.55)]),
        make_track("a_pill_t", [act_fade_in(3.4, 0.55)]),
        # Beat 2
        make_track("b_mem", [act_draw(5.2, 0.95)]),
        make_track("b_dock", [act_scale_pop(5.5, 0.5, 0.85)]),
        make_track("b_ctl", [act_scale_pop(5.4, 0.5, 0.85)]),
        make_track("b_l1", [act_fade_in(5.6, 0.45)]),
        make_track("b_c1", [act_draw(5.9, 0.5)]),
        make_track("b_gran", [act_fade_in(6.3, 0.35), act_move_to(6.3, 0.8, from_dx=-4.5, arc_mm=-2.5)]),
        make_track("b_l2", [act_fade_in(6.6, 0.45)]),
        make_track("b_c2", [act_draw(7.1, 0.5)]),
        make_track("b_exo", [act_scale_pop(7.6, 0.55, 0.82), act_pulse(8.2, 0.65, 0.7)]),
        make_track("b_l3", [act_fade_in(7.8, 0.45)]),
        make_track("b_pill", [act_clip_reveal(8.5, 0.7, "left_to_right")]),
        make_track("b_pill_t", [act_fade_in(8.7, 0.55)]),
        # Beat 3
        make_track("c_mem", [act_draw(10.2, 0.95)]),
        make_track("c_dock", [act_scale_pop(10.5, 0.5, 0.85)]),
        make_track("c_pore", [act_scale_pop(10.5, 0.55, 0.8), act_pulse(11.1, 0.6, 0.75)]),
        make_track("c_l1", [act_fade_in(10.7, 0.45)]),
        make_track("c_c1", [act_draw(11.3, 0.5)]),
        make_track("c_gzmb", [act_fade_in(11.8, 0.35), act_move_to(11.8, 0.75, from_dy=-3.0)]),
        make_track("c_l2", [act_fade_in(12.0, 0.45)]),
        make_track("c_c2", [act_draw(12.5, 0.5)]),
        make_track("c_apop", [act_scale_pop(13.0, 0.6, 0.84), act_pulse(13.7, 0.65, 0.7)]),
        make_track("c_l3", [act_fade_in(13.2, 0.45)]),
        make_track("c_pill", [act_fade_in(13.9, 0.55)]),
        make_track("c_pill_t", [act_fade_in(14.0, 0.55)]),
        # Beat 4
        make_track("d_sph", [act_scale_pop(15.3, 0.55, 0.86)]),
        make_track("d_l1", [act_fade_in(15.5, 0.45)]),
        make_track("d_c1", [act_draw(15.9, 0.5)]),
        make_track("d_memt", [act_scale_pop(16.4, 0.55, 0.84)]),
        make_track("d_l2", [act_fade_in(16.6, 0.45)]),
        make_track("d_c2", [act_draw(17.0, 0.5)]),
        make_track("d_quad", [act_slide_in(17.4, 0.6, (4.0, 0.0))]),
        make_track("d_l3", [act_fade_in(17.6, 0.45)]),
        make_track("d_bar_fill", [act_clip_reveal(18.0, 0.8, "left_to_right")]),
        make_track("d_bar_lbl", [act_fade_in(18.2, 0.55)]),
        make_track("d_pill", [act_fade_in(18.6, 0.55), act_pulse(19.2, 0.6, 0.65)]),
        make_track("d_pill_t", [act_fade_in(18.7, 0.55)]),
    ]
    b.set_motion(beats=beats, tracks=tracks, duration_s=20.0, preset="journal-abstract-16x9", backdrop="paper")

    caption = (
        "Animated graphical abstract of CAR-T immunological synapse formation and solid-tumor cytolysis. "
        "(a) Antigen engagement on solid tumor cells clusters membrane-docked chimeric antigen receptors (CARs) into cSMAC/pSMAC microdomains, initiating CD3ζ ITAM phosphorylation. "
        "(b) MTOC polarization directs perforin- and granzyme-loaded lytic granules to the actin-cleared secretory cleft for Ca2+- and Munc13-4-mediated SNARE fusion. "
        "(c) Oligomeric perforin pores permeabilize the target tumor membrane to deliver granzyme B, cleaving Bid and activating caspase-3 apoptosis. "
        "(d) Rapid synapse detachment sustains serial tumor spheroid killing (84% specific lysis) alongside CD27–CD70-driven TSCM/TCM memory expansion."
    )
    return ("v3_motion_cart_synapse_killing_abstract.figsmith", "pathway", caption, b.build())


# ---------------------------------------------------------------------------
# Figure 3: LNP-mRNA Cellular Uptake & Protein Translation (cell-2col)
# ---------------------------------------------------------------------------
def build_fig_03_lnp_mrna(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3MotionSceneBuilder(
        cat,
        document_id="v3_motion_lnp_mrna_delivery_abstract",
        title="Ionizable LNP–mRNA cellular uptake, endosomal escape, and therapeutic translation",
        preset="cell-2col",
        height_mm=138.0,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Animated LNP-mRNA Delivery Abstract")

    # Panel A (4, 4, 81, 63): Beat 1 — Circulating ionizable LNP endocytosis
    fa = (4.0, 4.0, 81.0, 63.0)
    ca = b.add_panel_chrome("a", fa, "Beat 1 · Ionizable LNP endocytosis", "#0072B2", title_dx=9.5)
    ca += [
        b.add_icon("a_lnp", "fs_ed_str_ionizable_mrna_lnp", (14.0, 15.5), 13.0, name="Ionizable LNP-mRNA nanoparticle"),
        b.add_icon("a_clath", "fs_ed_clathrin_endocytosis", (57.0, 15.5), 13.0, name="Clathrin-mediated endocytosis"),
        b.add_connector("a_c1", "a_lnp", "east", "a_clath", "west", "transport", "straight", "#0072B2", 0.9, badge="ApoE"),
        b.add_text("a_l1", "Ionizable LNP", (20.5, 32.0), 7.0, ink="#0F172A", align="center"),
        b.add_text("a_l2", "Clathrin pit", (63.5, 32.0), 7.0, ink="#0F172A", align="center"),
        # Single-pass receptor icon (niaid_430) matching LDLR biology
        b.add_icon("a_ldlr", "niaid_430", (40.0, 37.5), 9.0, name="Docked single-pass LDLR uptake receptor"),
        b.add_membrane(
            "a_mem",
            (9.0, 42.0),
            71.0,
            curve_y=-1.2,
            name="Target cell plasma membrane",
            docks=[{"gapMm": 8.0, "iconId": "a_ldlr", "side": "left", "t": 0.5}],
            head="slot1",
            tail="slot5",
        ),
        b.add_shape("a_pill", "rect", (9.0, 53.0), 71.0, 10.0, name="Endocytosis uptake note", radius_mm=1.8, fill=None, stroke="#0072B2", stroke_pt=0.75),
        b.add_text("a_pill_t", "ApoE corona binds LDLR for clathrin uptake", (44.5, 59.0), 7.0, bold=True, ink="#0F172A", align="center"),
    ]
    b.add_panel_group("panel_a", "A", fa, ca, lyr, name="Panel A: Circulating ionizable LNP endocytosis")

    # Panel B (89, 4, 81, 63): Beat 2 — Endosomal acidification & membrane escape
    fb = (89.0, 4.0, 81.0, 63.0)
    cb = b.add_panel_chrome("b", fb, "Beat 2 · Endosomal acidification & escape", "#E69F00", title_dx=9.5)
    cb += [
        # Exact vertical center cy = 21.25 mm across all 3 icons
        b.add_icon("b_early", "fs_ed_early_endosome", (93.0, 15.5), 11.5, name="Early sorting endosome"),
        b.add_icon("b_late", "fs_ed_org_endo_late_rab7", (123.5, 15.5), 11.5, name="Acidified Rab7 endosome"),
        b.add_icon("b_mrna", "fs_ed_mrna_transcript", (153.5, 15.0), 12.5, name="Released cytosolic mRNA"),
        b.add_connector("b_c1", "b_early", "east", "b_late", "west", "activation", "straight", "#D55E00", 0.9, badge="pH5.5"),
        b.add_connector("b_c2", "b_late", "east", "b_mrna", "west", "transport", "straight", "#D55E00", 0.95, badge="HII"),
        b.add_text("b_l1", "pH 6.8 early", (98.8, 30.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("b_l2", "pKa 6.4 proton.", (129.2, 30.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("b_l3", "Cytosol mRNA", (159.8, 30.8), 7.0, ink="#0F172A", align="center"),
        b.add_icon("b_vatp", "niaid_700", (125.0, 37.5), 9.0, name="Endosomal membrane complex"),
        b.add_membrane(
            "b_mem",
            (94.0, 42.0),
            71.0,
            curve_y=1.2,
            name="Endosomal lipid bilayer",
            docks=[{"gapMm": 8.0, "iconId": "b_vatp", "side": "right", "t": 0.5}],
            head="slot2",
            tail="slot6",
        ),
        b.add_shape("b_pill", "rect", (94.0, 53.0), 71.0, 10.0, name="Endosomal escape note", radius_mm=1.8, fill=None, stroke="#E69F00", stroke_pt=0.75),
        b.add_text("b_pill_t", "Protonated lipids form HII phase to release mRNA", (129.5, 59.0), 7.0, bold=True, ink="#0F172A", align="center"),
    ]
    b.add_panel_group("panel_b", "B", fb, cb, lyr, name="Panel B: Endosomal acidification and membrane escape")

    # Panel C (4, 71, 81, 63): Beat 3 — Ribosomal translation into therapeutic protein
    fc = (4.0, 71.0, 81.0, 63.0)
    cc = b.add_panel_chrome("c", fc, "Beat 3 · Ribosomal translation & folding", "#009E73", title_dx=9.5)
    cc += [
        b.add_icon("c_cap", "fs_ed_epi_mrna_5prime_m7g_cap", (7.5, 85.0), 11.5, name="5'-m7G capped N1-mPsi mRNA"),
        b.add_icon("c_ribo", "fs_ed_ribosome_translating", (28.0, 85.0), 11.5, name="80S translating polysome"),
        b.add_icon("c_er", "fs_ed_org_er_srp_docking", (49.0, 85.0), 11.5, name="SRP ER translocation"),
        b.add_icon("c_golgi", "fs_ed_golgi_apparatus", (69.5, 85.0), 11.5, name="Golgi maturation & export"),
        b.add_connector("c_c1", "c_cap", "east", "c_ribo", "west", "binding", "straight", "stroke", 0.9),
        b.add_connector("c_c2", "c_ribo", "east", "c_er", "west", "transport", "straight", "stroke", 0.9),
        b.add_connector("c_c3", "c_er", "east", "c_golgi", "west", "catalysis", "straight", "stroke", 0.9),
        b.add_text("c_l1", "m7G-mRNA", (13.2, 100.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("c_l2", "80S polysome", (33.8, 100.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("c_l3", "ER folding", (54.8, 100.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("c_l4", "Golgi export", (75.2, 100.8), 7.0, ink="#0F172A", align="center"),
        b.add_shape("c_pill", "rect", (9.0, 113.0), 71.0, 15.0, name="Translation metrics box", radius_mm=1.8, fill=None, stroke="#009E73", stroke_pt=0.75),
        b.add_text("c_pill_t1", "N1-methylpseudouridine evades TLR7/8 sensing", (44.5, 118.8), 7.0, bold=True, ink="#065F46", align="center"),
        b.add_text("c_pill_t2", "Peak therapeutic protein expression at 6–24 h", (44.5, 124.5), 7.0, ink="#1E293B", align="center"),
    ]
    b.add_panel_group("panel_c", "C", fc, cc, lyr, name="Panel C: Ribosomal translation into therapeutic protein")

    # Panel D (89, 71, 81, 63): Beat 4 — Durable protective immune / protein response
    fd = (89.0, 71.0, 81.0, 63.0)
    cd = b.add_panel_chrome("d", fd, "Beat 4 · Durable protective response", "#CC79A7", title_dx=9.5)
    cd += [
        b.add_icon("d_sec", "fs_ed_exocytosis_vesicle", (93.0, 84.0), 11.5, name="Secreted antigen or therapeutic protein"),
        b.add_icon("d_plasma", "fs_ed_b_plasma_cell", (113.5, 84.0), 11.5, name="Antibody-secreting plasma cell"),
        b.add_icon("d_igg", "fs_ed_igg_antibody", (134.0, 84.0), 11.5, name="Neutralizing IgG antibody"),
        b.add_icon("d_cohort", "fs_ed_clinical_cohort", (154.5, 84.0), 11.5, name="Systemic durable protection"),
        b.add_connector("d_c1", "d_sec", "east", "d_plasma", "west", "activation", "straight", "stroke", 0.9),
        b.add_connector("d_c2", "d_plasma", "east", "d_igg", "west", "catalysis", "straight", "stroke", 0.9),
        b.add_connector("d_c3", "d_igg", "east", "d_cohort", "west", "stimulation", "straight", "#0072B2", 0.9),
        b.add_text("d_l1", "Ag secretion", (98.8, 99.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("d_l2", "Plasma cell", (119.2, 99.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("d_l3", "Neutralizing IgG", (139.8, 99.8), 7.0, ink="#0F172A", align="center"),
        b.add_text("d_l4", "Protection", (160.2, 99.8), 7.0, ink="#0F172A", align="center"),
        b.add_shape("d_bar_bg", "rect", (94.0, 106.5), 71.0, 5.0, name="Durability KPI bar", radius_mm=1.2, fill="#F1F5F9", stroke="#CBD5E1", stroke_pt=0.5),
        b.add_shape("d_bar_fill", "rect", (94.0, 106.5), 58.0, 5.0, name="Durability KPI fill", radius_mm=1.2, fill="#0072B2", stroke=None, stroke_pt=0.5),
        b.add_text("d_bar_lbl", "Neutralizing IgG >10⁴ · Protein rescue >72 h", (129.5, 116.0), 7.0, bold=True, ink="#0F172A", align="center"),
        b.add_shape("d_pill", "rect", (94.0, 120.0), 71.0, 9.5, name="Clinical readout pill", radius_mm=1.8, fill=None, stroke="#CC79A7", stroke_pt=0.75),
        b.add_text("d_pill_t", "Non-integrating mRNA drives durable protection", (129.5, 125.8), 7.0, bold=True, ink="#831843", align="center"),
    ]
    b.add_panel_group("panel_d", "D", fd, cd, lyr, name="Panel D: Durable protective immune and protein response")

    beats = [
        make_beat(
            "beat_1_lnp_uptake",
            "Circulating ionizable LNP endocytosis",
            "ApoE-opsonized ionizable LNPs bind membrane-docked LDLR and enter target cells via clathrin pits.",
            0.0, 5.0, (44.5, 35.5, 1.65),
            ["panel_a"],
        ),
        make_beat(
            "beat_2_endosomal_escape",
            "Endosomal acidification & escape",
            "Endosomal acidification protonates ionizable lipids (pKa 6.4), driving HII phase fusion and mRNA escape.",
            5.0, 10.0, (129.5, 35.5, 1.65),
            ["panel_b"],
        ),
        make_beat(
            "beat_3_translation",
            "Ribosomal protein translation",
            "Capped N1-mΨ mRNA recruits 80S polysomes, folding and maturing therapeutic proteins across ER and Golgi.",
            10.0, 15.0, (44.5, 102.5, 1.65),
            ["panel_c"],
        ),
        make_beat(
            "beat_4_durable_response",
            "Durable protective response",
            "Secreted antigens drive plasma-cell neutralizing IgG (>10⁴) and durable systemic protection.",
            15.0, 20.0, (129.5, 102.5, 1.65),
            ["panel_d"],
        ),
    ]
    tracks = [
        # Beat 1
        make_track("a_mem", [act_draw(0.2, 1.0)]),
        make_track("a_lnp", [act_fade_in(0.4, 0.35), act_move_to(0.4, 0.9, from_dx=-4.0, from_dy=-2.5)]),
        make_track("a_l1", [act_fade_in(0.7, 0.45)]),
        make_track("a_ldlr", [act_scale_pop(1.2, 0.5, 0.84)]),
        make_track("a_c1", [act_draw(1.6, 0.6)]),
        make_track("a_clath", [act_scale_pop(2.2, 0.55, 0.82), act_pulse(2.8, 0.65, 0.65)]),
        make_track("a_l2", [act_fade_in(2.4, 0.45)]),
        make_track("a_pill", [act_fade_in(3.4, 0.55)]),
        make_track("a_pill_t", [act_fade_in(3.5, 0.55)]),
        # Beat 2
        make_track("b_mem", [act_draw(5.2, 1.0)]),
        make_track("b_vatp", [act_scale_pop(5.5, 0.5, 0.85)]),
        make_track("b_early", [act_scale_pop(5.4, 0.5, 0.85)]),
        make_track("b_l1", [act_fade_in(5.6, 0.45)]),
        make_track("b_c1", [act_draw(5.9, 0.5)]),
        make_track("b_late", [act_scale_pop(6.4, 0.55, 0.82), act_pulse(7.0, 0.6, 0.7)]),
        make_track("b_l2", [act_fade_in(6.6, 0.45)]),
        make_track("b_c2", [act_draw(7.3, 0.55)]),
        make_track("b_mrna", [act_fade_in(7.8, 0.35), act_move_to(7.8, 0.75, from_dx=-4.0, arc_mm=-2.0)]),
        make_track("b_l3", [act_fade_in(8.0, 0.45)]),
        make_track("b_pill", [act_clip_reveal(8.6, 0.7, "left_to_right")]),
        make_track("b_pill_t", [act_fade_in(8.8, 0.55)]),
        # Beat 3
        make_track("c_cap", [act_slide_in(10.2, 0.6, (-4.0, 0.0))]),
        make_track("c_l1", [act_fade_in(10.5, 0.45)]),
        make_track("c_c1", [act_draw(10.8, 0.45)]),
        make_track("c_ribo", [act_scale_pop(11.2, 0.55, 0.82), act_pulse(11.8, 0.55, 0.65)]),
        make_track("c_l2", [act_fade_in(11.4, 0.45)]),
        make_track("c_c2", [act_draw(12.1, 0.45)]),
        make_track("c_er", [act_scale_pop(12.5, 0.5, 0.85)]),
        make_track("c_l3", [act_fade_in(12.7, 0.45)]),
        make_track("c_c3", [act_draw(13.0, 0.45)]),
        make_track("c_golgi", [act_scale_pop(13.4, 0.55, 0.84)]),
        make_track("c_l4", [act_fade_in(13.6, 0.45)]),
        make_track("c_pill", [act_fade_in(14.0, 0.55)]),
        make_track("c_pill_t1", [act_fade_in(14.1, 0.55)]),
        make_track("c_pill_t2", [act_fade_in(14.2, 0.55)]),
        # Beat 4
        make_track("d_sec", [act_fade_in(15.2, 0.35), act_move_to(15.2, 0.65, from_dx=-3.5)]),
        make_track("d_l1", [act_fade_in(15.5, 0.45)]),
        make_track("d_c1", [act_draw(15.8, 0.45)]),
        make_track("d_plasma", [act_scale_pop(16.2, 0.5, 0.84)]),
        make_track("d_l2", [act_fade_in(16.4, 0.45)]),
        make_track("d_c2", [act_draw(16.7, 0.45)]),
        make_track("d_igg", [act_scale_pop(17.1, 0.5, 0.84), act_pulse(17.7, 0.55, 0.7)]),
        make_track("d_l3", [act_fade_in(17.3, 0.45)]),
        make_track("d_c3", [act_draw(17.8, 0.45)]),
        make_track("d_cohort", [act_scale_pop(18.2, 0.5, 0.86)]),
        make_track("d_l4", [act_fade_in(18.4, 0.45)]),
        make_track("d_bar_fill", [act_clip_reveal(18.5, 0.75, "left_to_right")]),
        make_track("d_bar_lbl", [act_fade_in(18.7, 0.55)]),
        make_track("d_pill", [act_fade_in(19.0, 0.55)]),
        make_track("d_pill_t", [act_fade_in(19.1, 0.55)]),
    ]
    b.set_motion(beats=beats, tracks=tracks, duration_s=20.0, preset="journal-abstract-16x9", backdrop="paper")

    caption = (
        "Animated graphical abstract of ionizable LNP–mRNA cellular delivery and therapeutic protein production. "
        "(A) Circulating ionizable lipid nanoparticles adsorb ApoE, bind single-pass membrane-docked LDLR on target cells, and undergo clathrin-mediated endocytosis. "
        "(B) Endosomal acidification (pH 7.4 to 5.5) protonates ionizable lipids (pKa 6.4), inducing inverted hexagonal (HII) membrane destabilization and cytosolic mRNA release. "
        "(C) 5'-m7G-capped N1-methylpseudouridine mRNA drives 80S polysome translation with ER folding and Golgi secretion while evading TLR7/8 sensing. "
        "(D) Secreted antigens engage plasma cells to generate neutralizing IgG titers (>10^4) and durable systemic clinical protection, while the same non-integrating platform supports transient protein-replacement expression (>72 h)."
    )
    return ("v3_motion_lnp_mrna_delivery_abstract.figsmith", "pathway", caption, b.build())


# ---------------------------------------------------------------------------
# Figure 4: Spatial Multi-Omics Tissue-to-Discovery (science-2col, 121 x 172 mm)
# ---------------------------------------------------------------------------
def build_fig_04_spatial_omics(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any]]:
    b = V3MotionSceneBuilder(
        cat,
        document_id="v3_motion_spatial_omics_discovery_abstract",
        title="Spatial multi-omics discovery: from intact tissue barcoding to clinical targets",
        preset="science-2col",
        height_mm=172.0,
        palette="nature-pastel",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Animated Spatial Multi-Omics Abstract")

    # 4 stacked full-width horizontal narrative bands (113 x 38 mm, 4 mm margins & 4 mm gutters)
    # Panel A (4, 4, 113, 38): Beat 1 — Intact tissue section capture & barcoding
    fa = (4.0, 4.0, 113.0, 38.0)
    ca = b.add_panel_chrome("a", fa, "Beat 1 · Intact tissue capture & barcoding", "#0072B2", title_pt=7.8, title_dx=8.8, header_h=7.6)
    ca += [
        b.add_icon("a_tiss", "fs_ed_omx_tissue_section_overlay", (8.0, 15.0), 12.0, name="Intact tissue cryosection"),
        b.add_icon("a_arr", "fs_ed_omx_barcoded_spatial_array", (36.0, 15.0), 12.0, name="Barcoded spatial capture array"),
        b.add_icon("a_oligo", "fs_ed_omx_capture_oligo_lawn", (64.0, 15.0), 12.0, name="Poly-dT spatial oligo lawn"),
        b.add_icon("a_adt", "fs_ed_omx_high_plex_adt_panel", (96.0, 15.0), 12.0, name="High-plex barcoded ADT panel"),
        b.add_connector("a_c1", "a_tiss", "east", "a_arr", "west", "transport", "straight", "stroke", 0.9),
        b.add_connector("a_c2", "a_arr", "east", "a_oligo", "west", "activation", "straight", "stroke", 0.9),
        b.add_connector("a_c3", "a_adt", "west", "a_oligo", "east", "activation", "straight", "#D55E00", 0.9, badge="ADT"),
        b.add_text("a_l1", "Tissue section", (14.0, 31.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("a_l2", "XY barcode grid", (42.0, 31.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("a_l3", "mRNA + oligo", (70.0, 31.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("a_l4", "60-plex Ab", (102.0, 31.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("a_sub", "Preserves native tissue architecture at 2 µm spatial resolution", (60.5, 38.4), 7.0, bold=True, ink="#334155", align="center"),
    ]
    b.add_panel_group("panel_a", "A", fa, ca, lyr, name="Panel A: Intact tissue section capture and barcoding")

    # Panel B (4, 46, 113, 38): Beat 2 — Subcellular multi-omic decoding
    fb = (4.0, 46.0, 113.0, 38.0)
    cb = b.add_panel_chrome("b", fb, "Beat 2 · Subcellular multi-omic decoding", "#E69F00", title_pt=7.8, title_dx=8.8, header_h=7.6)
    cb += [
        b.add_icon("b_fish", "fs_ed_omx_cyclic_fish_barcode", (10.0, 57.0), 12.0, name="Cyclic fluorescence barcode decoding"),
        b.add_icon("b_seq", "fs_ed_sequencing_flowcell", (48.0, 57.0), 12.0, name="Paired spatial sequencing"),
        b.add_icon("b_umap", "fs_ed_umap_clusters", (88.0, 57.0), 12.0, name="Multimodal cell-state embedding"),
        b.add_connector("b_c1", "b_fish", "east", "b_seq", "west", "activation", "straight", "stroke", 0.9, badge="0.3µm"),
        b.add_connector("b_c2", "b_seq", "east", "b_umap", "west", "activation", "straight", "#0072B2", 0.9, badge="WNN"),
        b.add_text("b_l1", "Cyclic imaging", (16.0, 73.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("b_l2", "RNA + ADT reads", (54.0, 73.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("b_l3", "Joint cell states", (94.0, 73.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("b_sub", "Co-registers subcellular RNA, protein & nuclear morphology", (60.5, 80.4), 7.0, bold=True, ink="#334155", align="center"),
    ]
    b.add_panel_group("panel_b", "B", fb, cb, lyr, name="Panel B: Subcellular multi-omic decoding")

    # Panel C (4, 88, 113, 38): Beat 3 — Cell-type niche & receptor-ligand graph inference
    fc = (4.0, 88.0, 113.0, 38.0)
    cc = b.add_panel_chrome("c", fc, "Beat 3 · Niche & ligand–receptor graph", "#009E73", title_pt=7.8, title_dx=8.8, header_h=7.6)
    cc += [
        b.add_icon("c_knn", "fs_ed_omx_knn_spatial_network", (10.0, 99.0), 12.0, name="Spatial kNN niche adjacency graph"),
        b.add_icon("c_chord", "fs_ed_sta2_chord_cell_cell_comm", (48.0, 99.0), 12.0, name="Cell-cell ligand-receptor chord map"),
        b.add_icon("c_lr", "fs_ed_cytokine_receptor", (88.0, 99.0), 12.0, name="Druggable receptor-ligand interface"),
        b.add_connector("c_c1", "c_knn", "east", "c_chord", "west", "activation", "straight", "#0072B2", 0.9, badge="kNN"),
        b.add_connector("c_c2", "c_chord", "east", "c_lr", "west", "activation", "straight", "stroke", 0.9, badge="FDR"),
        b.add_text("c_l1", "Spatial niches", (16.0, 115.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("c_l2", "L–R interactome", (54.0, 115.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("c_l3", "Actionable axis", (94.0, 115.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("c_sub", "Maps immune-excluded borders & paracrine axes (BH FDR < 0.01)", (60.5, 122.4), 7.0, bold=True, ink="#334155", align="center"),
    ]
    b.add_panel_group("panel_c", "C", fc, cc, lyr, name="Panel C: Cell-type niche and receptor-ligand graph inference")

    # Panel D (4, 130, 113, 38): Beat 4 — Clinical therapeutic target discovery
    fd = (4.0, 130.0, 113.0, 38.0)
    cd = b.add_panel_chrome("d", fd, "Beat 4 · Clinical therapeutic discovery", "#CC79A7", title_pt=7.8, title_dx=8.8, header_h=7.6)
    cd += [
        b.add_icon("d_sm", "fs_ed_small_molecule", (8.0, 141.0), 12.0, name="Cytotoxic small-molecule payload"),
        b.add_icon("d_adc", "fs_ed_adc_conjugate", (36.0, 141.0), 12.0, name="Target-guided antibody-drug conjugate"),
        b.add_icon("d_rep", "fs_ed_omx_clinical_variant_report", (66.0, 141.0), 12.0, name="Spatial companion diagnostic report"),
        b.add_icon("d_coh", "fs_ed_clinical_cohort", (96.0, 141.0), 12.0, name="Biomarker-stratified clinical cohort"),
        b.add_connector("d_c1", "d_sm", "east", "d_adc", "west", "activation", "straight", "stroke", 0.9, badge="Linker"),
        b.add_connector("d_c2", "d_adc", "east", "d_rep", "west", "activation", "straight", "#0072B2", 0.9, badge="CDx"),
        b.add_connector("d_c3", "d_rep", "east", "d_coh", "west", "stimulation", "straight", "stroke", 0.9, badge="PhII"),
        b.add_text("d_l1", "Drug payload", (14.0, 157.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("d_l2", "Targeted ADC", (42.0, 157.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("d_l3", "Spatial CDx", (72.0, 157.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("d_l4", "Patient cohort", (102.0, 157.2), 7.0, ink="#0F172A", align="center"),
        b.add_text("d_sub", "Prioritizes spatial targets & CDx biomarkers for clinical trials", (60.5, 164.4), 7.0, bold=True, ink="#334155", align="center"),
    ]
    b.add_panel_group("panel_d", "D", fd, cd, lyr, name="Panel D: Clinical therapeutic target discovery")

    beats = [
        make_beat(
            "beat_1_tissue_capture",
            "Intact tissue capture & barcoding",
            "Fresh or FFPE tissue sections transfer spatially indexed mRNA and 60-plex ADT barcodes onto the capture array.",
            0.0, 5.0, (60.5, 23.0, 2.0),
            ["panel_a"],
        ),
        make_beat(
            "beat_2_subcellular_decode",
            "Subcellular multi-omic decoding",
            "Cyclic fluorescence imaging and paired sequencing resolve subcellular RNA, protein, and morphology cell states.",
            5.0, 10.0, (60.5, 65.0, 2.0),
            ["panel_b"],
        ),
        make_beat(
            "beat_3_niche_graph",
            "Niche & ligand-receptor inference",
            "Spatial kNN graphs map microanatomical niches and statistically enriched paracrine ligand-receptor axes.",
            10.0, 15.0, (60.5, 107.0, 2.0),
            ["panel_c"],
        ),
        make_beat(
            "beat_4_clinical_targets",
            "Clinical therapeutic discovery",
            "Actionable spatial targets guide payload-conjugated ADC leads paired with companion biomarker stratification.",
            15.0, 20.0, (60.5, 149.0, 2.0),
            ["panel_d"],
        ),
    ]
    tracks = [
        # Beat 1
        make_track("a_tiss", [act_fade_in(0.25, 0.35), act_move_to(0.25, 0.75, from_dy=-3.0)]),
        make_track("a_l1", [act_fade_in(0.6, 0.45)]),
        make_track("a_c1", [act_draw(1.0, 0.5)]),
        make_track("a_arr", [act_scale_pop(1.4, 0.55, 0.84)]),
        make_track("a_l2", [act_fade_in(1.6, 0.45)]),
        make_track("a_c2", [act_draw(1.9, 0.5)]),
        make_track("a_oligo", [act_scale_pop(2.3, 0.55, 0.84), act_pulse(3.2, 0.65, 0.65)]),
        make_track("a_l3", [act_fade_in(2.5, 0.45)]),
        make_track("a_adt", [act_slide_in(2.4, 0.6, (4.0, 0.0))]),
        make_track("a_l4", [act_fade_in(2.7, 0.45)]),
        make_track("a_c3", [act_draw(2.9, 0.5)]),
        make_track("a_sub", [act_fade_in(3.6, 0.55)]),
        # Beat 2
        make_track("b_fish", [act_scale_pop(5.3, 0.55, 0.84)]),
        make_track("b_l1", [act_fade_in(5.5, 0.45)]),
        make_track("b_c1", [act_draw(5.9, 0.55)]),
        make_track("b_seq", [act_scale_pop(6.4, 0.55, 0.84)]),
        make_track("b_l2", [act_fade_in(6.6, 0.45)]),
        make_track("b_c2", [act_draw(7.0, 0.55)]),
        make_track("b_umap", [act_scale_pop(7.5, 0.6, 0.82), act_pulse(8.2, 0.65, 0.7)]),
        make_track("b_l3", [act_fade_in(7.7, 0.45)]),
        make_track("b_sub", [act_clip_reveal(8.6, 0.65, "left_to_right")]),
        # Beat 3
        make_track("c_knn", [act_scale_pop(10.3, 0.55, 0.84)]),
        make_track("c_l1", [act_fade_in(10.5, 0.45)]),
        make_track("c_c1", [act_draw(10.9, 0.55)]),
        make_track("c_chord", [act_scale_pop(11.4, 0.55, 0.82), act_pulse(12.1, 0.6, 0.7)]),
        make_track("c_l2", [act_fade_in(11.6, 0.45)]),
        make_track("c_c2", [act_draw(12.5, 0.55)]),
        make_track("c_lr", [act_fade_in(13.0, 0.35), act_move_to(13.0, 0.7, from_dx=3.5)]),
        make_track("c_l3", [act_fade_in(13.3, 0.45)]),
        make_track("c_sub", [act_fade_in(13.8, 0.55)]),
        # Beat 4
        make_track("d_sm", [act_scale_pop(15.3, 0.5, 0.85)]),
        make_track("d_l1", [act_fade_in(15.5, 0.45)]),
        make_track("d_c1", [act_draw(15.8, 0.45)]),
        make_track("d_adc", [act_scale_pop(16.2, 0.5, 0.85)]),
        make_track("d_l2", [act_fade_in(16.4, 0.45)]),
        make_track("d_c2", [act_draw(16.7, 0.45)]),
        make_track("d_rep", [act_scale_pop(17.1, 0.5, 0.85)]),
        make_track("d_l3", [act_fade_in(17.3, 0.45)]),
        make_track("d_c3", [act_draw(17.6, 0.45)]),
        make_track("d_coh", [act_scale_pop(18.0, 0.55, 0.82), act_pulse(18.6, 0.7, 0.75)]),
        make_track("d_l4", [act_fade_in(18.2, 0.45)]),
        make_track("d_sub", [act_fade_in(18.9, 0.55)]),
    ]
    b.set_motion(beats=beats, tracks=tracks, duration_s=20.0, preset="journal-abstract-16x9", backdrop="paper")

    caption = (
        "Animated graphical abstract of spatial multi-omics discovery from intact tissue to clinical targets. "
        "(A) Intact tissue sections mounted on spatially barcoded capture arrays preserve 2 µm histopathology while co-capturing poly-dT mRNA and 60-plex barcoded antibodies. "
        "(B) Cyclic fluorescence barcode decoding and paired sequencing integrate subcellular RNA, protein, and nuclear morphology into unified cell states. "
        "(C) Spatial k-nearest-neighbor (kNN) niche graphs and ligand–receptor interactome modeling pinpoint dysregulated paracrine signaling axes (BH-adjusted FDR < 0.01). "
        "(D) Validated spatial targets guide payload-conjugated antibody–drug conjugate (ADC) leads paired with companion diagnostic (CDx) patient stratification."
    )
    return ("v3_motion_spatial_omics_discovery_abstract.figsmith", "workflow-abstract", caption, b.build())


# ---------------------------------------------------------------------------
# Strict Geometry, Polish & Motion Studio Parity Validators
# ---------------------------------------------------------------------------
def _node_bbox(n: Dict[str, Any], cat: Dict[str, Dict[str, Any]]) -> Optional[Tuple[float, float, float, float]]:
    t = n["type"]
    if t == "icon":
        x, y = float(n["originMm"][0]), float(n["originMm"][1])
        w = float(n["widthMm"])
        ic = cat[n["iconId"]]
        h = w * (float(ic["viewbox_height"]) / max(float(ic["viewbox_width"]), 1e-6))
        return (x, y, x + w, y + h)
    if t == "shape":
        x, y = float(n["originMm"][0]), float(n["originMm"][1])
        return (x, y, x + float(n["widthMm"]), y + float(n["heightMm"]))
    if t == "text":
        x, y = float(n["originMm"][0]), float(n["originMm"][1])
        pt = float(n["fontPt"])
        full = "".join(r["text"] for r in n["runs"])
        lines = full.split("\n")
        max_chars = max((len(ln) for ln in lines), default=1)
        # Conservative Arimo metric estimate (~0.56 em bold, 0.51 em regular, 1.25 em line height)
        is_bold = any(r.get("bold") for r in n["runs"])
        char_w = pt * 0.352778 * (0.56 if is_bold else 0.51)
        line_h = pt * 0.352778 * 1.25
        w = max_chars * char_w
        h = len(lines) * line_h
        align = n["align"]
        if align == "center":
            x1, x2 = x - w / 2.0, x + w / 2.0
        elif align == "right":
            x1, x2 = x - w, x
        else:
            x1, x2 = x, x + w
        # Text origin y is baseline of first line
        y1 = y - pt * 0.352778 * 0.85
        y2 = y1 + h
        return (x1, y1, x2, y2)
    if t == "parametric_dna":
        x, y = float(n["originMm"][0]), float(n["originMm"][1])
        end = n["spine"]["segments"][-1]["end"]
        amp = float(n["amplitudeMm"])
        return (x, y - amp, x + float(end[0]), y + amp)
    if t == "parametric_membrane":
        x, y = float(n["originMm"][0]), float(n["originMm"][1])
        end = n["spine"]["segments"][-1]["end"]
        th = float(n["thicknessMm"]) / 2.0 + float(n["headRadiusMm"])
        return (x, y - th, x + float(end[0]), y + th)
    return None


def _port_point(n: Dict[str, Any], port: str, cat: Dict[str, Dict[str, Any]]) -> Tuple[float, float]:
    bb = _node_bbox(n, cat)
    assert bb is not None, f"Cannot compute port point for {n['id']} ({n['type']})"
    x1, y1, x2, y2 = bb
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    if port == "north":
        return (cx, y1)
    if port == "south":
        return (cx, y2)
    if port == "east":
        return (x2, cy)
    if port == "west":
        return (x1, cy)
    return (cx, cy)


def _rects_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 0.0) -> bool:
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def _segments_intersect(
    p1: Tuple[float, float], p2: Tuple[float, float], p3: Tuple[float, float], p4: Tuple[float, float]
) -> bool:
    def ccw(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
        return (c[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (c[0] - a[0])

    for u in (p1, p2):
        for v in (p3, p4):
            if math.hypot(u[0] - v[0], u[1] - v[1]) < 1e-3:
                return False
    d1, d2 = ccw(p1, p2, p3), ccw(p1, p2, p4)
    d3, d4 = ccw(p3, p4, p1), ccw(p3, p4, p2)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def _has_max_dp(v: float, dp: int) -> bool:
    return math.isfinite(v) and abs(round(v, dp) - v) <= 1e-12


def audit_geometry_and_polish(doc: Dict[str, Any], cat: Dict[str, Dict[str, Any]], caption: str) -> None:
    doc_id = doc["documentId"]
    nodes = doc["nodes"]
    n_count = len(nodes)
    assert 40 <= n_count <= 110, f"{doc_id}: nodeCount {n_count} outside [40, 110]"

    ab_w = float(doc["artboard"]["widthMm"])
    ab_h = float(doc["artboard"]["heightMm"])
    panels = [nodes[nid] for nid in doc["layers"][0]["roots"] if nodes[nid]["type"] == "group" and nodes[nid]["panel"]]
    assert len(panels) == 4, f"{doc_id}: expected 4 panels, got {len(panels)}"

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

    order_keys = [(p["panel"]["frame"]["y"], p["panel"]["frame"]["x"]) for p in panels]
    assert order_keys == sorted(order_keys), f"{doc_id}: panels not row-major: {order_keys}"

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
            if t in ("shape", "connector") and n.get("stroke") is not None:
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
            elif t == "icon":
                fg_boxes.append((cid, bb))

        for i in range(len(text_boxes)):
            for j in range(i + 1, len(text_boxes)):
                assert not _rects_overlap(text_boxes[i][1], text_boxes[j][1], pad=0.1), (
                    f"{doc_id}/{p['id']}: text overlap {text_boxes[i][0]} vs {text_boxes[j][0]}"
                )
        for i in range(len(fg_boxes)):
            for j in range(i + 1, len(fg_boxes)):
                assert not _rects_overlap(fg_boxes[i][1], fg_boxes[j][1], pad=0.1), (
                    f"{doc_id}/{p['id']}: icon overlap {fg_boxes[i][0]} vs {fg_boxes[j][0]}"
                )
        for tid, tbb in text_boxes:
            for fid, fbb in fg_boxes:
                assert not _rects_overlap(tbb, fbb, pad=0.05), (
                    f"{doc_id}/{p['id']}: text-vs-icon overlap {tid} {tuple(round(v,2) for v in tbb)} "
                    f"vs {fid} {tuple(round(v,2) for v in fbb)}"
                )
        # Ensure any text centered inside a stroked pill box fits with >= 1.5 mm horizontal padding
        pill_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        for cid in p["children"]:
            n = nodes[cid]
            if n["type"] == "shape" and n.get("stroke") is not None and not cid.endswith("_bg"):
                sbb = _node_bbox(n, cat)
                if sbb is not None and (sbb[3] - sbb[1]) >= 8.0:
                    pill_boxes.append((cid, sbb))
        for tid, tbb in text_boxes:
            tcx, tcy = (tbb[0] + tbb[2]) / 2.0, (tbb[1] + tbb[3]) / 2.0
            for sid, sbb in pill_boxes:
                if sbb[0] <= tcx <= sbb[2] and sbb[1] <= tcy <= sbb[3]:
                    assert tbb[0] >= sbb[0] + 1.5 and tbb[2] <= sbb[2] - 1.5, (
                        f"{doc_id}/{p['id']}: text {tid} ({tbb[0]:.1f}..{tbb[2]:.1f}) overflows pill {sid} ({sbb[0]:.1f}..{sbb[2]:.1f})"
                    )
        crossings = 0
        for i in range(len(conns)):
            for j in range(i + 1, len(conns)):
                if _segments_intersect(conns[i][1], conns[i][2], conns[j][1], conns[j][2]):
                    crossings += 1
        assert crossings == 0, f"{doc_id}/{p['id']}: {crossings} connector crossings"


def audit_motion_rust_parity(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Strict Python mirror of `crates/figsmith-core/src/motion.rs` structural & export checks."""
    doc_id = doc["documentId"]
    assert "motion" in doc and isinstance(doc["motion"], dict), f"{doc_id}: missing motion object"
    m = doc["motion"]
    expected_m_keys = {"version", "preset", "durationS", "seamlessLoop", "backdrop", "citation", "beats", "tracks"}
    assert set(m.keys()) == expected_m_keys, f"{doc_id}: motion keys mismatch {set(m.keys())}"
    assert m["version"] == 1
    assert m["preset"] in {
        "tweet-16x9", "social-square-1x1", "reel-9x16", "journal-abstract-16x9", "talk-slide-16x9"
    }
    assert m["backdrop"] in {"paper", "obsidian", "warm-desk"}
    assert isinstance(m["seamlessLoop"], bool)
    dur = float(m["durationS"])
    assert 3.0 <= dur <= 120.0 and abs(dur * 30.0 - round(dur * 30.0)) < 1e-6

    cit = m["citation"]
    assert cit is None or set(cit.keys()) == {"title", "doi"}
    if cit is not None and cit["title"] is not None:
        assert len(cit["title"]) <= 240

    nodes = doc["nodes"]
    ab_w, ab_h = float(doc["artboard"]["widthMm"]), float(doc["artboard"]["heightMm"])

    beats = m["beats"]
    assert len(beats) == 4, f"{doc_id}: expected 4 narrative beats, got {len(beats)}"
    beat_ids: Set[str] = set()
    prev_end = 0.0
    for beat in beats:
        assert set(beat.keys()) == {"id", "title", "caption", "startS", "endS", "camera", "spotlight"}
        assert ID_RE.match(beat["id"]) and beat["id"] not in beat_ids
        beat_ids.add(beat["id"])
        assert len(beat["title"]) <= 80
        assert len(beat["caption"]) <= 140, f"{doc_id}/{beat['id']}: caption len {len(beat['caption'])} > 140"
        s, e = float(beat["startS"]), float(beat["endS"])
        assert 0.0 <= s < e <= dur + 1e-6 and s >= prev_end - 1e-6
        assert e - s >= 1.0 / 30.0
        prev_end = e
        if beat["camera"] is not None:
            cx, cy, zoom = beat["camera"]
            assert _has_max_dp(float(cx), 3) and _has_max_dp(float(cy), 3)
            assert 0.0 <= cx <= ab_w and 0.0 <= cy <= ab_h and 1.0 <= zoom <= 8.0
        if beat["spotlight"] is not None:
            sp = beat["spotlight"]
            assert set(sp.keys()) == {"nodeIds", "dimOpacity"}
            assert 0.1 <= float(sp["dimOpacity"]) <= 1.0
            assert len(sp["nodeIds"]) >= 1 and len(set(sp["nodeIds"])) == len(sp["nodeIds"])
            for nid in sp["nodeIds"]:
                assert nid in nodes, f"{doc_id}/{beat['id']}: spotlight missing node {nid}"

    valid_easings = {"linear", "ease_out", "ease_in_out", "spring"}
    channel_of = {
        "reveal": "clip",
        "clip_reveal": "clip",
        "fade_in": "opacity",
        "fade_out": "opacity",
        "draw_connector": "draw",
        "scale_pop": "scale",
        "slide_in": "translate",
        "move_to": "translate",
        "pulse_highlight": "highlight",
        "focus_spotlight": "spotlight",
        "style_toggle": "style",
        "caption_type": "caption",
        "camera_move": "camera",
    }
    seen_tracks: Set[str] = set()
    total_actions = 0
    for tr in m["tracks"]:
        assert set(tr.keys()) == {"nodeId", "actions"}
        nid = tr["nodeId"]
        assert nid in nodes and nid not in seen_tracks, f"{doc_id}: invalid or duplicate track nodeId {nid}"
        seen_tracks.add(nid)
        node = nodes[nid]
        assert len(tr["actions"]) >= 1
        per_chan: Dict[str, List[Tuple[float, float]]] = {}
        for act in tr["actions"]:
            total_actions += 1
            kind = act["kind"]
            assert kind in channel_of, f"{doc_id}/{nid}: unknown action kind {kind}"
            assert act["easing"] in valid_easings
            s, d = float(act["startS"]), float(act["durationS"])
            assert s >= 0.0 and d >= 1.0 / 30.0 and s + d <= dur + 1e-6
            if kind == "draw_connector":
                assert node["type"] in ("connector", "parametric_membrane", "parametric_dna"), (
                    f"{doc_id}/{nid}: draw_connector invalid on {node['type']}"
                )
            elif kind == "scale_pop":
                assert 0.5 <= float(act["fromScale"]) <= 1.5
            elif kind == "move_to":
                for k in ("dxMm", "dyMm", "fromDxMm", "fromDyMm", "arcMm"):
                    if k in act and act[k] is not None:
                        assert _has_max_dp(float(act[k]), 3) and abs(float(act[k])) <= 500.0
            elif kind == "slide_in":
                ox, oy = act["offsetMm"]
                assert _has_max_dp(float(ox), 3) and _has_max_dp(float(oy), 3)
            elif kind == "pulse_highlight":
                assert 0.0 <= float(act["strength"]) <= 1.0
            elif kind == "clip_reveal":
                if "direction" in act:
                    assert act["direction"] in {"left_to_right", "right_to_left", "bottom_to_top", "top_to_bottom"}
            per_chan.setdefault(channel_of[kind], []).append((s, s + d))

        for chan, spans in per_chan.items():
            spans.sort()
            for (s1, e1), (s2, e2) in zip(spans, spans[1:]):
                assert e1 <= s2 + 1e-6, f"{doc_id}/{nid}: overlapping {chan} actions ({s1}-{e1}) vs ({s2}-{e2})"

    return {"beats": len(beats), "tracks": len(seen_tracks), "actions": total_actions, "frames": int(round(dur * 30))}


def main() -> int:
    cat = load_hero_catalog()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    builders = [
        build_fig_01_prime_edit,
        build_fig_02_cart_synapse,
        build_fig_03_lnp_mrna,
        build_fig_04_spatial_omics,
    ]
    manifest_entries: List[Dict[str, Any]] = []

    for fn in builders:
        filename, mode, caption, doc = fn(cat)
        rel_path = f"v3_figures/{filename}"
        out_path = OUT_DIR / filename

        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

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
            "hasMotion": True,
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
        mot_res = audit_motion_rust_parity(parsed)
        manifest_entries.append(entry)

        print(
            f"PASS {filename:48s} | preset={val_res['preset']:12s} "
            f"| nodes={val_res['nodes']:3d} | icons={val_res['icons']:2d} "
            f"| credits={val_res['credits']:2d} | zeroAttr={val_res['zeroAttr']} "
            f"| beats={mot_res['beats']} tracks={mot_res['tracks']} actions={mot_res['actions']} "
            f"| bytes={entry['bytes']}"
        )

    manifest_path = OUT_DIR / "manifest_batch_10.json"
    manifest_bytes = to_canonical_bytes(manifest_entries)
    manifest_path.write_bytes(manifest_bytes)

    loaded_manifest = parse_no_duplicate_keys(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(loaded_manifest, list) and len(loaded_manifest) == 4
    print(f"\nWrote {manifest_path} ({len(manifest_bytes)} bytes) — ALL 4 Motion Studio templates validated with 0 errors!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
