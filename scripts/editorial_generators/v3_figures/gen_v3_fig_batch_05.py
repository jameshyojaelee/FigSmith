#!/usr/bin/env python3
"""Generate FigSmith V3 Publication Figure Batch 05:
Neuroscience, Synaptic Plasticity, Glia & Neurodegeneration (4 publication-grade `.figsmith` templates).

Outputs (ONLY):
  - corpus/templates/v3_figures/v3_neuro_tripartite_synapse_ltp.figsmith       (nature-2col, 183 mm)
  - corpus/templates/v3_figures/v3_neuro_microglia_tau_amyloid.figsmith        (cell-2col,   174 mm)
  - corpus/templates/v3_figures/v3_neuro_bbb_glymphatic_clearance.figsmith     (science-2col, 121 mm)
  - corpus/templates/v3_figures/v3_neuro_circuit_optogenetics_recording.figsmith (nature-2col, 183 mm)
  - corpus/templates/v3_figures/manifest_batch_05.json

Validates every template via `validate_templates.validate_one(...)`, canonical byte equality,
node-count bounds (40-110), typography floor (>= 7 pt), margin/frame containment, zero text-box
overlaps, zero connector crossings, and FIG-015 caption/panel parity.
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
    credit_from_hero,
    load_hero_catalog,
    to_canonical_bytes,
)
from validate_templates import load_hero_manifest, validate_one  # noqa: E402

OUT_DIR = REPO_ROOT / "corpus" / "templates" / "v3_figures"
MANIFEST_PATH = OUT_DIR / "manifest_batch_05.json"

PT_TO_MM = 25.4 / 72.0


def resolve_icon(
    catalog: Dict[str, Dict[str, Any]],
    preferred_id: str,
    fallback_keywords: Sequence[str] = (),
) -> str:
    """Dynamically verify and resolve an iconId against pack-core-hero.fspack."""
    if preferred_id in catalog:
        return preferred_id
    kws = [k.lower() for k in fallback_keywords]
    for iid, ic in catalog.items():
        if not ic.get("zero_attribution_eligible"):
            continue
        blob = f"{iid} {ic.get('title', '')}".lower()
        if all(k in blob for k in kws):
            return iid
    raise KeyError(f"Icon {preferred_id!r} (fallbacks={fallback_keywords}) not found in pack-core-hero.fspack")


class EditorialSceneBuilder(SceneBuilder):
    """SceneBuilder extended with clean V2 optional fields (strokeDash, bendMm, badge) and panel helpers."""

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
        resolved = resolve_icon(self.catalog, icon_id)
        return super().add_icon(
            nid=nid,
            icon_id=resolved,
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
        rotation_deg: float = 0,
    ) -> str:
        node = {
            **self._base(nid, name, opacity=opacity),
            "fill": fill,
            "heightMm": height_mm,
            "kind": kind,
            "originMm": [origin_mm[0], origin_mm[1]],
            "radiusMm": radius_mm if kind == "rect" else 0,
            "rotationDeg": rotation_deg,
            "scale": 1,
            "stroke": stroke,
            "strokePt": stroke_pt,
            "type": "shape",
            "widthMm": width_mm,
        }
        if stroke_dash is not None:
            node["strokeDash"] = stroke_dash
        return self._register(node, layer_id)

    def add_line_seg(
        self,
        nid: str,
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        stroke: str = "stroke",
        stroke_pt: float = 1.0,
        layer_id: Optional[str] = None,
        name: str = "Line segment",
        stroke_dash: Optional[str] = None,
    ) -> str:
        """Emit a schema-valid ShapeKind::Line with non-negative widthMm/heightMm via rotationDeg."""
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        length = round(math.hypot(dx, dy), 3)
        angle = round(math.degrees(math.atan2(dy, dx)), 3)
        if angle >= 180.0:
            angle = -180.0
        return self.add_shape(
            nid=nid,
            kind="line",
            origin_mm=(round(p1[0], 3), round(p1[1], 3)),
            width_mm=length,
            height_mm=0.0,
            layer_id=layer_id,
            name=name,
            fill=None,
            stroke=stroke,
            stroke_pt=stroke_pt,
            stroke_dash=stroke_dash,
            rotation_deg=angle,
        )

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
        if bend_mm is not None:
            node["bendMm"] = bend_mm
        if badge is not None:
            assert len(badge) <= 24, f"Connector badge too long: {badge!r}"
            node["badge"] = badge
        return self._register(node, layer_id)

    def add_panel_group(
        self,
        gid: str,
        letter: str,
        frame: Tuple[float, float, float, float],
        children: List[str],
        layer_id: str,
        name: Optional[str] = None,
        offset_mm: Tuple[float, float] = (0.0, 4.0),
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
                "offsetMm": [offset_mm[0], offset_mm[1]],
            },
            "rotationDeg": 0,
            "scale": 1,
            "type": "group",
        }
        return self._register(node, layer_id)


def mk_runs(parts: Sequence[Tuple[str, bool, bool, str, str]]) -> List[Dict[str, Any]]:
    """Build rich formatted text runs: tuples of (text, bold, italic, baseline, ink)."""
    return [
        {"baseline": bl, "bold": bo, "ink": ink, "italic": it, "text": txt}
        for (txt, bo, it, bl, ink) in parts
    ]


# ---------------------------------------------------------------------------
# Figure 1: Tripartite Synapse & LTP (nature-2col, 183 x 150 mm)
# ---------------------------------------------------------------------------
def build_fig1_tripartite_synapse_ltp(catalog: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    b = EditorialSceneBuilder(
        catalog,
        document_id="v3_neuro_tripartite_synapse_ltp",
        title="Tripartite Synapse Vesicle Fusion, Postsynaptic LTP Signaling & Astrocytic Clearance",
        preset="nature-2col",
        height_mm=150,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Manuscript Plate")

    # Panel a: (4, 4, 85.5, 69) — Presynaptic vesicle docking, SNARE fusion & glutamate release
    pa: List[str] = []
    pa.append(b.add_shape("a_bg_bouton", "rect", (5.5, 11.5), 82.5, 36.5, name="Presynaptic bouton", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pa.append(b.add_shape("a_bg_cleft", "rect", (5.5, 51.5), 82.5, 19.5, name="Synaptic cleft", radius_mm=1.5, fill=None, stroke="#94A3B8", stroke_pt=0.55, stroke_dash="dashed"))
    pa.append(b.add_membrane("a_presyn_mem", (7.5, 49.5), 78.5, curve_y=0.0, name="Presynaptic plasma membrane", head="slot1", tail="slot2", thickness_mm=2.4, head_radius_mm=0.35, spacing_mm=0.9))
    pa.append(b.add_icon("a_cav", "fs_ed_neu_presynaptic_cav2_calcium_channel", (9.5, 25.0), 14.5, name="Cav2.1 P/Q Ca2+ channel"))
    pa.append(b.add_icon("a_rim", "fs_ed_neu_active_zone_rim_munc13_scaffold", (29.5, 25.0), 14.5, name="RIM/Munc13 active zone"))
    pa.append(b.add_icon("a_syt", "fs_ed_neu_synaptotagmin_ca2_trigger", (49.5, 25.0), 14.5, name="Synaptotagmin-1 Ca2+ sensor"))
    pa.append(b.add_icon("a_snare", "fs_ed_neu_synaptic_vesicle_snare_fusion", (69.5, 25.0), 14.5, name="SNARE vesicle fusion pore"))
    # Glutamate release cloud in synaptic cleft
    pa.append(b.add_shape("a_glu1", "ellipse", (69.0, 56.0), 2.4, 2.4, name="Glutamate vesicle quantum 1", fill="slot1", stroke="stroke", stroke_pt=0.5))
    pa.append(b.add_shape("a_glu2", "ellipse", (74.5, 58.0), 2.4, 2.4, name="Glutamate vesicle quantum 2", fill="slot1", stroke="stroke", stroke_pt=0.5))
    pa.append(b.add_shape("a_glu3", "ellipse", (80.0, 55.8), 2.4, 2.4, name="Glutamate vesicle quantum 3", fill="slot1", stroke="stroke", stroke_pt=0.5))
    # Connectors (0 crossings)
    pa.append(b.add_connector("a_c1", "a_cav", "east", "a_rim", "west", "activation", "straight", "slot6", 0.85, name="Ca2+ influx to active zone", badge="Ca2+"))
    pa.append(b.add_connector("a_c2", "a_rim", "east", "a_syt", "west", "binding", "straight", "stroke", 0.85, name="Vesicle priming"))
    pa.append(b.add_connector("a_c3", "a_syt", "east", "a_snare", "west", "catalysis", "straight", "slot1", 0.85, name="Ca2+ fusion trigger"))
    pa.append(b.add_connector("a_c4", "a_snare", "south", "a_glu2", "north", "transport", "straight", "slot1", 0.9, name="Glutamate exocytosis", badge="Glu"))
    # Text labels (registered last, >= 7 pt, WCAG >= 4.5:1; placed cleanly above icons so a_c4 never crosses SNARE)
    pa.append(b.add_text("a_title", "Presynaptic SNARE fusion & release", (11.0, 8.0), 8.0, bold=True, ink="#0F172A"))
    pa.append(b.add_text("a_z_btn", "Presynaptic bouton", (8.0, 15.5), 7.0, italic=True, ink="#475569"))
    pa.append(b.add_text("a_l_cav", "Cav2.1", (16.75, 22.5), 7.0, bold=True, align="center", ink="#1E293B", runs=mk_runs([("Ca", True, False, "normal", "#1E293B"), ("v", True, False, "sub", "#1E293B"), ("2.1", True, False, "normal", "#1E293B")])))
    pa.append(b.add_text("a_l_rim", "RIM/Munc13", (36.75, 22.5), 7.0, align="center", ink="#1E293B"))
    pa.append(b.add_text("a_l_syt", "Syt1", (56.75, 22.5), 7.0, align="center", ink="#1E293B"))
    pa.append(b.add_text("a_l_snare", "SNARE", (76.75, 22.5), 7.0, bold=True, align="center", ink="#1E293B"))
    pa.append(b.add_text("a_e_ca", "Ca2+", (26.8, 43.0), 7.0, bold=True, align="center", ink="#A84400", runs=mk_runs([("Ca", True, False, "normal", "#A84400"), ("2+", True, False, "super", "#A84400")])))
    pa.append(b.add_text("a_e_glu", "Glu", (68.0, 44.5), 7.0, bold=True, align="right", ink="#005282"))
    pa.append(b.add_text("a_z_cleft", "Synaptic cleft (Glu exocytosis)", (8.0, 66.5), 7.0, italic=True, ink="#475569"))
    b.add_panel_group("panel_a", "a", (4, 4, 85.5, 69), pa, lyr, name="Panel a: Presynaptic release")

    # Panel b: (93.5, 4, 85.5, 69) — Postsynaptic NMDA Mg2+ unblock, Ca2+ influx, CaMKII & AMPA trafficking
    pb: List[str] = []
    pb.append(b.add_shape("b_bg_cleft", "rect", (95.0, 11.5), 82.5, 13.5, name="Extracellular cleft", radius_mm=1.5, fill=None, stroke="#94A3B8", stroke_pt=0.55, stroke_dash="dashed"))
    pb.append(b.add_shape("b_bg_spine", "rect", (95.0, 28.5), 82.5, 42.5, name="Postsynaptic spine", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pb.append(b.add_membrane("b_postsyn_mem", (97.0, 26.5), 78.5, curve_y=0.0, name="Postsynaptic membrane", head="slot1", tail="slot2", thickness_mm=2.4, head_radius_mm=0.35, spacing_mm=0.9))
    pb.append(b.add_icon("b_ampa", "fs_ed_neu_ampa_ionotropic_glutamate_channel", (101.0, 31.0), 15.0, name="AMPA receptor"))
    pb.append(b.add_icon("b_nmda", "fs_ed_neu_nmda_coincidence_detector", (127.0, 31.0), 15.0, name="NMDA receptor (Mg2+ unblock)"))
    pb.append(b.add_icon("b_camkii", "fs_ed_neu_camkii_holoenzyme_switch", (127.0, 52.0), 14.0, name="CaMKII holoenzyme"))
    pb.append(b.add_icon("b_traff", "fs_ed_neu_ltp_ampa_receptor_insertion", (157.0, 40.0), 16.0, name="AMPA receptor insertion"))
    # Connectors (0 crossings)
    pb.append(b.add_connector("b_c1", "b_ampa", "east", "b_nmda", "west", "stimulation", "straight", "slot6", 0.85, name="AMPA depolarization unblocks Mg2+", badge="Depol."))
    pb.append(b.add_connector("b_c2", "b_nmda", "south", "b_camkii", "north", "activation", "straight", "slot6", 0.9, name="Ca2+ activates CaMKII", badge="Ca2+"))
    pb.append(b.add_connector("b_c3", "b_camkii", "east", "b_traff", "south", "catalysis", "curve", "slot1", 0.9, name="CaMKII drives GluA1 trafficking", bend_mm=-4.0, badge="p-GluA1"))
    # Text labels
    pb.append(b.add_text("b_title", "Postsynaptic NMDA, CaMKII & AMPA LTP", (100.5, 8.0), 8.0, bold=True, ink="#0F172A"))
    pb.append(b.add_text("b_z_cleft", "Glutamate binding & Mg2+ unblock", (97.5, 19.5), 7.0, italic=True, ink="#475569", runs=mk_runs([("Glutamate binding & Mg", False, True, "normal", "#475569"), ("2+", False, True, "super", "#475569"), (" unblock", False, True, "normal", "#475569")])))
    pb.append(b.add_text("b_l_ampa", "AMPAR (Na+)", (108.5, 51.5), 7.0, align="center", ink="#1E293B", runs=mk_runs([("AMPAR (Na", True, False, "normal", "#1E293B"), ("+", True, False, "super", "#1E293B"), (")", True, False, "normal", "#1E293B")])))
    pb.append(b.add_text("b_l_nmda", "NMDAR", (143.5, 36.5), 7.0, bold=True, align="left", ink="#1E293B"))
    pb.append(b.add_text("b_e_dep", "Depol.", (121.5, 35.5), 7.0, italic=True, align="center", ink="#A84400"))
    pb.append(b.add_text("b_e_ca", "Ca2+", (138.0, 50.0), 7.0, bold=True, align="left", ink="#A84400", runs=mk_runs([("Ca", True, False, "normal", "#A84400"), ("2+", True, False, "super", "#A84400")])))
    pb.append(b.add_text("b_l_camkii", "p-CaMKII", (123.5, 60.5), 7.0, bold=True, align="right", ink="#005282"))
    pb.append(b.add_text("b_l_traff", "AMPAR exocytosis", (164.0, 64.5), 7.0, align="center", ink="#1E293B"))
    b.add_panel_group("panel_b", "b", (93.5, 4, 85.5, 69), pb, lyr, name="Panel b: Postsynaptic LTP signaling")

    # Panel c: (4, 77, 85.5, 69) — Astrocytic EAAT2 clearance & gliotransmission
    pc: List[str] = []
    pc.append(b.add_shape("c_bg_zone", "rect", (5.5, 85.0), 82.5, 58.5, name="Perisynaptic astrocyte cradle", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pc.append(b.add_icon("c_tri", "fs_ed_neu_tripartite_astrocyte_synapse", (9.5, 96.0), 18.0, name="Tripartite synapse"))
    pc.append(b.add_icon("c_eaat", "fs_ed_neu_astrocyte_glutamate_reuptake", (38.0, 96.0), 18.0, name="EAAT2 glutamate clearance"))
    pc.append(b.add_icon("c_ca", "fs_ed_neu_astrocyte_calcium_wave_syncytium", (66.5, 96.0), 18.0, name="Astrocyte Ca2+ wave & gliotransmission"))
    # Connectors (0 crossings; negative bend arcs cleanly BELOW icons for right-to-left path)
    pc.append(b.add_connector("c_c1", "c_tri", "east", "c_eaat", "west", "transport", "straight", "slot1", 0.9, name="EAAT2 glutamate uptake", badge="Glu"))
    pc.append(b.add_connector("c_c2", "c_eaat", "east", "c_ca", "west", "activation", "straight", "slot6", 0.9, name="Astrocytic Ca2+ wave"))
    pc.append(b.add_connector("c_c3", "c_ca", "south", "c_tri", "south", "modulation", "curve", "slot1", 0.85, name="Gliotransmitter feedback", bend_mm=-10.0, badge="D-Ser / ATP"))
    # Text labels
    pc.append(b.add_text("c_title", "Astrocytic EAAT2 clearance & gliotransmission", (11.0, 81.0), 8.0, bold=True, ink="#0F172A"))
    pc.append(b.add_text("c_l_tri", "Tripartite cleft", (18.5, 91.5), 7.0, bold=True, align="center", ink="#1E293B"))
    pc.append(b.add_text("c_l_eaat", "EAAT2 uptake", (47.0, 91.5), 7.0, bold=True, align="center", ink="#00664B"))
    pc.append(b.add_text("c_l_ca", "Ca2+ signaling", (75.5, 91.5), 7.0, bold=True, align="center", ink="#1E293B", runs=mk_runs([("Ca", True, False, "normal", "#1E293B"), ("2+", True, False, "super", "#1E293B"), (" wave", True, False, "normal", "#1E293B")])))
    pc.append(b.add_text("c_e_glu", "Glu", (32.75, 102.0), 7.0, bold=True, align="center", ink="#005282"))
    pc.append(b.add_text("c_e_fb", "D-Ser / ATP feedback", (47.0, 129.8), 7.0, bold=True, align="center", ink="#005282"))
    pc.append(b.add_text("c_l_note", "Glu \u2192 Gln shuttle prevents excitotoxicity; D-Ser gates NMDAR", (46.75, 139.0), 7.0, italic=True, align="center", ink="#475569"))
    b.add_panel_group("panel_c", "c", (4, 77, 85.5, 69), pc, lyr, name="Panel c: Astrocytic tripartite synapse")

    # Panel d: (93.5, 77, 85.5, 69) — Early vs late LTP EPSP potentiation time-course
    pd: List[str] = []
    # Plot box: x in [111.0, 173.0] (w=62), y in [94.0, 130.0] (h=36)
    # Time t in [-20, 180] min -> x = 111 + (t + 20) / 200 * 62
    # fEPSP in [80, 220] % -> y = 130 - (val - 80) / 140 * 36
    def tx(t: float) -> float:
        return round(111.0 + (t + 20.0) / 200.0 * 62.0, 3)

    def ty(v: float) -> float:
        return round(130.0 - (v - 80.0) / 140.0 * 36.0, 3)

    pd.append(b.add_shape("d_plot_bg", "rect", (111.0, 94.0), 62.0, 36.0, name="Plot area", fill=None, stroke="#CBD5E1", stroke_pt=0.55))
    # Horizontal 100% baseline guide
    pd.append(b.add_shape("d_base_ref", "line", (111.0, ty(100)), 62.0, 0.0, name="100% baseline", fill=None, stroke="#64748B", stroke_pt=0.6, stroke_dash="dashed"))
    # Axes
    pd.append(b.add_shape("d_xaxis", "line", (111.0, 130.0), 62.0, 0.0, name="Time axis", fill=None, stroke="#111827", stroke_pt=0.8))
    pd.append(b.add_shape("d_yaxis", "line", (111.0, 94.0), 0.0, 36.0, name="fEPSP axis", fill=None, stroke="#111827", stroke_pt=0.8))
    # HFS tetanus vertical marker at t=0 (achromatic dark slate so stroke:shape:Line has clean 2-series encoding)
    pd.append(b.add_shape("d_hfs_line", "line", (tx(0), 94.0), 0.0, 36.0, name="HFS tetanus marker", fill=None, stroke="#475569", stroke_pt=0.75, stroke_dash="dotted"))

    # Late LTP series (slot1 #0072B2 Okabe-Ito blue)
    l_pts = [(-20, 100), (0, 101), (10, 206), (40, 194), (90, 188), (140, 184), (180, 182)]
    for i in range(len(l_pts) - 1):
        p1 = (tx(l_pts[i][0]), ty(l_pts[i][1]))
        p2 = (tx(l_pts[i + 1][0]), ty(l_pts[i + 1][1]))
        pd.append(b.add_line_seg(f"d_l_seg_{i}", p1, p2, stroke="slot1", stroke_pt=1.35, name=f"Late LTP seg {i}"))
    for i, (t, v) in enumerate(l_pts[1:]):
        pd.append(b.add_shape(f"d_l_pt_{i}", "ellipse", (round(tx(t) - 1.1, 3), round(ty(v) - 1.1, 3)), 2.2, 2.2, name=f"Late LTP pt {i}", fill="slot1", stroke="#FFFFFF", stroke_pt=0.5))

    # Early LTP series (slot2 #E69F00 Okabe-Ito amber; high CVD + grayscale deltaE vs #0072B2!)
    e_pts = [(-20, 100), (0, 99), (10, 192), (40, 162), (90, 132), (140, 114), (180, 106)]
    for i in range(len(e_pts) - 1):
        p1 = (tx(e_pts[i][0]), ty(e_pts[i][1]))
        p2 = (tx(e_pts[i + 1][0]), ty(e_pts[i + 1][1]))
        pd.append(b.add_line_seg(f"d_e_seg_{i}", p1, p2, stroke="slot2", stroke_pt=1.25, stroke_dash="dashed", name=f"Early LTP seg {i}"))
    for i, (t, v) in enumerate(e_pts[1:]):
        pd.append(b.add_shape(f"d_e_pt_{i}", "ellipse", (round(tx(t) - 1.0, 3), round(ty(v) - 1.0, 3)), 2.0, 2.0, name=f"Early LTP pt {i}", fill="slot2", stroke="#FFFFFF", stroke_pt=0.5))

    # Legend swatches
    pd.append(b.add_shape("d_leg_l", "rect", (112.0, 84.8), 4.0, 1.8, name="Late LTP swatch", fill="slot1", stroke=None, stroke_pt=0.0))
    pd.append(b.add_shape("d_leg_e", "rect", (141.0, 84.8), 4.0, 1.8, name="Early LTP swatch", fill="slot2", stroke=None, stroke_pt=0.0))

    # Text labels (all >= 7 pt, WCAG >= 4.5:1)
    pd.append(b.add_text("d_title", "Early vs late LTP fEPSP potentiation", (100.5, 81.0), 8.0, bold=True, ink="#0F172A"))
    pd.append(b.add_text("d_leg_lt", "Late LTP", (117.5, 86.8), 7.0, bold=True, ink="#005282"))
    pd.append(b.add_text("d_leg_et", "Early LTP (+Aniso)", (146.5, 86.8), 7.0, bold=True, ink="#9A4E00"))
    pd.append(b.add_text("d_hfs_lbl", "HFS", (tx(0) + 1.5, 128.0), 7.0, bold=True, ink="#334155"))
    pd.append(b.add_text("d_yt_200", "200", (109.5, ty(200) + 1.0), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_yt_150", "150", (109.5, ty(150) + 1.0), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_yt_100", "100", (109.5, ty(100) + 1.0), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_xt_0", "0", (tx(0), 135.2), 7.0, align="center", ink="#475569"))
    pd.append(b.add_text("d_xt_60", "60", (tx(60), 135.2), 7.0, align="center", ink="#475569"))
    pd.append(b.add_text("d_xt_120", "120", (tx(120), 135.2), 7.0, align="center", ink="#475569"))
    pd.append(b.add_text("d_xt_180", "180", (tx(180), 135.2), 7.0, align="center", ink="#475569"))
    pd.append(b.add_text("d_xlabel", "Time after HFS (min)", (142.0, 141.5), 7.0, bold=True, align="center", ink="#1E293B"))
    pd.append(b.add_text("d_ylabel", "fEPSP (%)", (95.5, 92.2), 7.0, bold=True, align="left", ink="#1E293B"))
    b.add_panel_group("panel_d", "d", (93.5, 77, 85.5, 69), pd, lyr, name="Panel d: Early vs late LTP time-course")

    doc = b.build()
    caption = (
        "Tripartite synapse vesicle fusion, postsynaptic LTP signaling, and astrocytic clearance. "
        "(a) Presynaptic depolarization opens Cav2.1 channels, triggering RIM/Munc13 priming, "
        "Synaptotagmin-1 Ca2+ sensing, SNARE-mediated vesicle fusion, and glutamate release across the presynaptic membrane. "
        "(b) Postsynaptic AMPA receptor depolarization relieves NMDA Mg2+ block, driving Ca2+ influx, "
        "CaMKII autophosphorylation, and GluA1 AMPA receptor exocytosis. "
        "(c) Perisynaptic astrocytes clear cleft glutamate via EAAT2 transporters and propagate Ca2+ waves "
        "to release gliotransmitters (D-serine, ATP) that tune synaptic gain. "
        "(d) Representative fEPSP slope time-course contrasting persistent protein-synthesis-dependent late LTP "
        "against decaying early LTP under anisomycin blockade."
    )
    meta = {
        "mode": "pathway",
        "caption": caption,
        "file": "v3_figures/v3_neuro_tripartite_synapse_ltp.figsmith",
    }
    return doc, meta


# ---------------------------------------------------------------------------
# Figure 2: Microglia, Tau & Amyloid Cascade (cell-2col, 174 x 150 mm)
# ---------------------------------------------------------------------------
def build_fig2_microglia_tau_amyloid(catalog: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    b = EditorialSceneBuilder(
        catalog,
        document_id="v3_neuro_microglia_tau_amyloid",
        title="Microglial TREM2/APOE Transition, Amyloid-Beta Pruning, Tau Spreading & Therapeutic Clearance",
        preset="cell-2col",
        height_mm=150,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Manuscript Plate")

    # Panel A: (4, 4, 81, 69) — Homeostatic -> Stage 1 -> TREM2/APOE Stage 2 DAM
    pa: List[str] = []
    pa.append(b.add_shape("a_bg", "rect", (5.5, 12.0), 78.0, 58.5, name="Microglial activation stage box", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pa.append(b.add_icon("a_homeo", "fs_ed_neu_ramified_homeostatic_microglia", (8.0, 24.0), 17.0, name="Homeostatic microglia"))
    pa.append(b.add_icon("a_stage1", "fs_ed_neu_hypertrophic_primed_microglia", (36.0, 24.0), 17.0, name="Stage 1 DAM"))
    pa.append(b.add_icon("a_stage2", "fs_ed_neu_disease_associated_microglia_dam", (64.0, 24.0), 17.0, name="Stage 2 DAM"))
    pa.append(b.add_connector("a_c1", "a_homeo", "east", "a_stage1", "west", "activation", "straight", "slot2", 0.9, name="APOE induction", badge="APOE"))
    pa.append(b.add_connector("a_c2", "a_stage1", "east", "a_stage2", "west", "necessary_stimulation", "straight", "slot6", 0.9, name="TREM2 signaling", badge="TREM2"))
    # Text (>= 7 pt, WCAG >= 4.5:1)
    pa.append(b.add_text("a_title", "TREM2/APOE DAM state transition", (12.5, 8.5), 8.0, bold=True, ink="#111827"))
    pa.append(b.add_text("a_e_apoe", "APOE", (30.5, 29.5), 7.0, bold=True, align="center", ink="#9A4E00"))
    pa.append(b.add_text("a_e_trem", "TREM2", (58.5, 29.5), 7.0, bold=True, align="center", ink="#A84400"))
    pa.append(b.add_text("a_l1", "Homeostatic", (16.5, 47.0), 7.0, bold=True, align="center", ink="#111827"))
    pa.append(b.add_text("a_s1", "P2RY12+", (16.5, 52.5), 7.0, italic=True, align="center", ink="#475569"))
    pa.append(b.add_text("a_l2", "Stage 1 DAM", (44.5, 47.0), 7.0, bold=True, align="center", ink="#9A4E00"))
    pa.append(b.add_text("a_s2", "TREM2-indep.", (44.5, 52.5), 7.0, italic=True, align="center", ink="#475569"))
    pa.append(b.add_text("a_l3", "Stage 2 DAM", (72.5, 47.0), 7.0, bold=True, align="center", ink="#A84400"))
    pa.append(b.add_text("a_s3", "LPL / CST7+", (72.5, 52.5), 7.0, italic=True, align="center", ink="#475569"))
    pa.append(b.add_text("a_foot", "TREM2–DAP12 drives DAM phagocytic state", (44.5, 65.5), 7.0, italic=True, align="center", ink="#475569"))
    b.add_panel_group("panel_a", "A", (4, 4, 81, 69), pa, lyr, name="Panel A: Microglial DAM transition")

    # Panel B: (89, 4, 81, 69) — A-beta plaque compaction vs C1q/C3 synaptic tagging & pruning
    pb: List[str] = []
    pb.append(b.add_shape("b_bg_top", "rect", (90.5, 12.0), 78.0, 27.0, name="Protective compaction arm", radius_mm=1.8, fill=None, stroke="#0072B2", stroke_pt=0.65, stroke_dash="dashed"))
    pb.append(b.add_shape("b_bg_bot", "rect", (90.5, 41.5), 78.0, 29.0, name="Complement synaptic pruning arm", radius_mm=1.8, fill=None, stroke="#D55E00", stroke_pt=0.65, stroke_dash="dashed"))
    pb.append(b.add_icon("b_plaque", "fs_ed_neu_amyloid_beta_neuritic_plaque", (93.5, 30.0), 17.0, name="Amyloid-beta neuritic plaque"))
    pb.append(b.add_icon("b_bar", "fs_ed_neu_disease_associated_microglia_dam", (147.0, 15.0), 15.0, name="Microglial plaque barrier"))
    pb.append(b.add_icon("b_c1q", "fs_ed_neu_microglia_complement_c1q_tagging", (121.0, 45.0), 15.0, name="Complement C1q/C3 tagging"))
    pb.append(b.add_icon("b_prune", "fs_ed_neu_microglial_synaptic_pruning", (149.0, 45.0), 15.0, name="CR3-mediated synaptic pruning"))
    pb.append(b.add_connector("b_c1", "b_plaque", "north", "b_bar", "west", "modulation", "curve", "slot1", 0.9, name="Plaque compaction barrier", bend_mm=-4.0, badge="Barrier"))
    pb.append(b.add_connector("b_c2", "b_plaque", "east", "b_c1q", "west", "activation", "curve", "slot6", 0.9, name="Oligomers trigger C1q", bend_mm=3.5, badge="C1q/C3"))
    pb.append(b.add_connector("b_c3", "b_c1q", "east", "b_prune", "west", "catalysis", "straight", "slot6", 0.9, name="Microglial engulfment", badge="CR3"))
    # Text (WCAG >= 4.5:1; b_c2 routes from east so A-beta plaque label below is 100% unobstructed)
    pb.append(b.add_text("b_title", "A\u03b2 compaction vs C1q/C3 pruning", (97.5, 8.5), 8.0, bold=True, ink="#111827"))
    pb.append(b.add_text("b_e_bar", "Plaque barrier", (124.0, 17.5), 7.0, italic=True, align="center", ink="#005282"))
    pb.append(b.add_text("b_e_cr3", "CR3", (142.5, 50.0), 7.0, bold=True, align="center", ink="#A84400"))
    pb.append(b.add_text("b_l_plq", "A\u03b2 plaque", (102.0, 53.5), 7.0, bold=True, align="center", ink="#111827"))
    pb.append(b.add_text("b_l_bar", "Compaction", (154.5, 35.5), 7.0, bold=True, align="center", ink="#005282"))
    pb.append(b.add_text("b_l_c1q", "C1q/C3 tag", (128.5, 65.5), 7.0, bold=True, align="center", ink="#A84400"))
    pb.append(b.add_text("b_l_prn", "Synapse loss", (156.5, 65.5), 7.0, bold=True, align="center", ink="#A84400"))
    b.add_panel_group("panel_b", "B", (89, 4, 81, 69), pb, lyr, name="Panel B: Plaque compaction vs pruning")

    # Panel C: (4, 77, 81, 69) — Prion-like trans-synaptic tau fibril spreading & MT destabilization
    pc: List[str] = []
    pc.append(b.add_shape("c_bg", "rect", (5.5, 85.0), 78.0, 58.5, name="Axonal tau cascade", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pc.append(b.add_icon("c_mt", "fs_ed_org_cyto_tau_mt_stabilizer", (8.0, 96.5), 17.0, name="Tau-stabilized microtubule"))
    pc.append(b.add_icon("c_nft", "fs_ed_neu_neurofibrillary_tau_tangle", (36.0, 96.5), 17.0, name="Hyperphosphorylated tau fibril"))
    pc.append(b.add_icon("c_spread", "fs_ed_neu_tau_prion_like_transsynaptic_spread", (64.0, 96.5), 17.0, name="Trans-synaptic tau spread"))
    pc.append(b.add_connector("c_c1", "c_mt", "east", "c_nft", "west", "catalysis", "straight", "slot4", 0.9, name="Tau hyperphosphorylation & MT collapse", badge="p-Tau"))
    pc.append(b.add_connector("c_c2", "c_nft", "east", "c_spread", "west", "transport", "straight", "slot6", 0.9, name="Prion-like trans-synaptic seeding", badge="Seed"))
    # Text (WCAG >= 4.5:1)
    pc.append(b.add_text("c_title", "Trans-synaptic tau spread & MT collapse", (12.5, 81.5), 8.0, bold=True, ink="#111827"))
    pc.append(b.add_text("c_e_tau", "p-Tau", (30.5, 102.0), 7.0, bold=True, align="center", ink="#8A2E62"))
    pc.append(b.add_text("c_e_seed", "Seed", (58.5, 102.0), 7.0, bold=True, align="center", ink="#A84400"))
    pc.append(b.add_text("c_l1", "Healthy MT", (16.5, 119.5), 7.0, bold=True, align="center", ink="#005282"))
    pc.append(b.add_text("c_s1", "Tau-bound", (16.5, 125.0), 7.0, italic=True, align="center", ink="#475569"))
    pc.append(b.add_text("c_l2", "PHF / NFT", (44.5, 119.5), 7.0, bold=True, align="center", ink="#8A2E62"))
    pc.append(b.add_text("c_s2", "MT collapse", (44.5, 125.0), 7.0, italic=True, align="center", ink="#475569"))
    pc.append(b.add_text("c_l3", "Braak spread", (72.5, 119.5), 7.0, bold=True, align="center", ink="#A84400"))
    pc.append(b.add_text("c_s3", "Synaptic hop", (72.5, 125.0), 7.0, italic=True, align="center", ink="#475569"))
    pc.append(b.add_text("c_foot", "Axonal collapse drives Braak trans-synaptic spread", (44.5, 139.0), 7.0, italic=True, align="center", ink="#475569"))
    b.add_panel_group("panel_c", "C", (4, 77, 81, 69), pc, lyr, name="Panel C: Tau spreading and MT collapse")

    # Panel D: (89, 77, 81, 69) — Therapeutic antibody clearance & biomarker comparison
    pd: List[str] = []
    pd.append(b.add_icon("d_mab", "fs_ed_str_igg1_monoclonal_antibody", (91.5, 88.5), 11.5, name="Anti-Abeta IgG1 mAb"))
    # Grouped bar chart: x in [109.0, 166.0] (w=57), y in [94.0, 129.0] (h=35, range 0..100)
    def by(v: float) -> float:
        return round(129.0 - (v / 100.0) * 35.0, 3)

    pd.append(b.add_shape("d_plot_bg", "rect", (109.0, 94.0), 57.0, 35.0, name="Biomarker plot frame", fill=None, stroke="#CBD5E1", stroke_pt=0.55))
    pd.append(b.add_shape("d_grid_50", "line", (109.0, by(50)), 57.0, 0.0, name="50% gridline", fill=None, stroke="#CBD5E1", stroke_pt=0.55, stroke_dash="dashed"))
    pd.append(b.add_shape("d_xaxis", "line", (109.0, 129.0), 57.0, 0.0, name="Biomarker x-axis", fill=None, stroke="#111827", stroke_pt=0.8))
    pd.append(b.add_shape("d_yaxis", "line", (109.0, 94.0), 0.0, 35.0, name="Biomarker y-axis", fill=None, stroke="#111827", stroke_pt=0.8))

    # 3 biomarker groups: A-beta PET (78 vs 21), p-Tau217 (92 vs 54), SV2A synaptic (62 vs 84)
    bars = [
        ("ab", 113.5, 78, 21),
        ("tau", 132.5, 92, 54),
        ("sv2a", 151.5, 62, 84),
    ]
    for tag, x0, v_ctrl, v_mab in bars:
        h_c = round(129.0 - by(v_ctrl), 3)
        h_m = round(129.0 - by(v_mab), 3)
        pd.append(b.add_shape(f"d_bar_{tag}_c", "rect", (x0, by(v_ctrl)), 5.8, h_c, name=f"{tag} placebo", radius_mm=0.5, fill="#94A3B8", stroke="#475569", stroke_pt=0.55))
        pd.append(b.add_shape(f"d_bar_{tag}_m", "rect", (round(x0 + 6.6, 3), by(v_mab)), 5.8, h_m, name=f"{tag} mAb", radius_mm=0.5, fill="slot1", stroke="#111827", stroke_pt=0.55))

    # Legend swatches
    pd.append(b.add_shape("d_leg_c", "rect", (110.0, 86.2), 3.8, 2.0, name="Placebo swatch", fill="#94A3B8", stroke="#475569", stroke_pt=0.5))
    pd.append(b.add_shape("d_leg_m", "rect", (136.0, 86.2), 3.8, 2.0, name="Anti-Abeta mAb swatch", fill="slot1", stroke="#111827", stroke_pt=0.5))

    # Text (>= 7 pt, WCAG >= 4.5:1)
    pd.append(b.add_text("d_title", "Anti-A\u03b2 mAb biomarker response", (97.5, 81.5), 8.0, bold=True, ink="#111827"))
    pd.append(b.add_text("d_mab_lbl", "Anti-A\u03b2", (97.25, 105.0), 7.0, bold=True, align="center", ink="#005282"))
    pd.append(b.add_text("d_mab_sub", "IgG1", (97.25, 110.0), 7.0, align="center", ink="#475569"))
    pd.append(b.add_text("d_leg_ct", "Placebo", (115.2, 88.2), 7.0, ink="#475569"))
    pd.append(b.add_text("d_leg_mt", "Anti-A\u03b2 mAb", (141.2, 88.2), 7.0, bold=True, ink="#005282"))
    pd.append(b.add_text("d_yt_100", "100", (107.8, by(100) + 1.5), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_yt_50", "50", (107.8, by(50) + 1.0), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_yt_0", "0", (107.8, by(0) + 0.5), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_xl_ab", "A\u03b2 PET", (119.7, 134.8), 7.0, bold=True, align="center", ink="#111827"))
    pd.append(b.add_text("d_xl_tau", "p-Tau217", (138.7, 134.8), 7.0, bold=True, align="center", ink="#111827"))
    pd.append(b.add_text("d_xl_sv2", "SV2A", (157.7, 134.8), 7.0, bold=True, align="center", ink="#111827"))
    pd.append(b.add_text("d_foot", "Biomarker index (% max; 18-mo readout)", (137.5, 141.5), 7.0, italic=True, align="center", ink="#475569"))
    b.add_panel_group("panel_d", "D", (89, 77, 81, 69), pd, lyr, name="Panel D: Therapeutic antibody biomarkers")

    doc = b.build()
    caption = (
        "Microglial state transitions, amyloid-beta synaptic pathology, tau propagation, and immunotherapy response. "
        "(A) Homeostatic P2RY12+ microglia transition via APOE-driven Stage 1 priming into TREM2-dependent Stage 2 "
        "disease-associated microglia (DAM). "
        "(B) Microglial plaque compaction forms a protective barrier around amyloid-beta cores, whereas soluble oligomers "
        "drive complement C1q/C3 synaptic tagging and CR3-mediated synaptic pruning. "
        "(C) Tau hyperphosphorylation dissociates tau from axonal microtubules, seeding neurofibrillary tangles and "
        "prion-like trans-synaptic Braak propagation. "
        "(D) Anti-amyloid-beta IgG1 monoclonal antibody clearance reduces cortical amyloid PET and CSF p-Tau217 while "
        "preserving SV2A synaptic density relative to placebo."
    )
    meta = {
        "mode": "pathway",
        "caption": caption,
        "file": "v3_figures/v3_neuro_microglia_tau_amyloid.figsmith",
    }
    return doc, meta


# ---------------------------------------------------------------------------
# Figure 3: Neurovascular Unit, BBB & Glymphatic Clearance (science-2col, 121 x 176 mm)
# Note: JOURNAL_SPECS["science-2col"]["widthMm"] == 121 mm (enforced by validate_one).
# ---------------------------------------------------------------------------
def build_fig3_bbb_glymphatic_clearance(catalog: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    b = EditorialSceneBuilder(
        catalog,
        document_id="v3_neuro_bbb_glymphatic_clearance",
        title="Neurovascular Unit Architecture, TfR/CD98hc Brain-Shuttle Transcytosis & Glymphatic Clearance",
        preset="science-2col",
        height_mm=176,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Manuscript Plate")

    # Panel A: (4, 4, 113, 52) — Blood-brain barrier cross-section on parametric_membrane
    pa: List[str] = []
    pa.append(b.add_shape("a_bg_lumen", "rect", (5.5, 11.5), 110.0, 12.5, name="Capillary lumen", radius_mm=1.5, fill=None, stroke="#D55E00", stroke_pt=0.55, stroke_dash="dashed"))
    pa.append(b.add_shape("a_bg_bm", "rect", (5.5, 27.5), 110.0, 5.5, name="Basement membrane", radius_mm=0.8, fill=None, stroke="#94A3B8", stroke_pt=0.5, stroke_dash="dotted"))
    pa.append(b.add_shape("a_bg_par", "rect", (5.5, 34.0), 110.0, 20.5, name="Brain parenchyma", radius_mm=1.5, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.55))
    pa.append(b.add_membrane("a_bbb_mem", (7.5, 25.5), 106.0, curve_y=0.0, name="Endothelial BBB membrane", head="slot1", tail="slot2", thickness_mm=2.4, head_radius_mm=0.35, spacing_mm=0.9))
    pa.append(b.add_icon("a_endo", "fs_ed_endothelial_cell", (28.5, 12.0), 11.5, name="Endothelial cell"))
    pa.append(b.add_icon("a_tj", "fs_ed_neu_blood_brain_barrier_tight_junction", (53.0, 12.2), 11.2, name="Tight junction (CLDN5/ZO-1)"))
    pa.append(b.add_icon("a_peri", "fs_ed_neu_bbb_pericyte_capillary_wrap", (76.0, 35.0), 12.5, name="Vascular pericyte"))
    pa.append(b.add_icon("a_aqp4", "fs_ed_neu_glymphatic_aqp4_endfoot_channel", (99.0, 35.0), 12.5, name="AQP4 astrocyte endfoot"))
    pa.append(b.add_connector("a_c1", "a_endo", "east", "a_tj", "west", "binding", "straight", "stroke", 0.8, name="Endothelial junction seal"))
    pa.append(b.add_connector("a_c2", "a_peri", "west", "a_tj", "south", "modulation", "curve", "slot6", 0.8, name="Pericyte barrier support", bend_mm=3.0))
    pa.append(b.add_connector("a_c3", "a_aqp4", "west", "a_peri", "east", "transport", "straight", "slot1", 0.85, name="Perivascular H2O flux", badge="H2O"))
    # Text (>= 7 pt, WCAG >= 4.5:1; Endothelium placed inside Lumen zone, Basement memb. labeled cleanly)
    pa.append(b.add_text("a_title", "Blood–brain barrier & neurovascular unit", (11.5, 8.2), 8.0, bold=True, ink="#0F172A"))
    pa.append(b.add_text("a_z_lum", "Lumen", (7.5, 16.0), 7.0, italic=True, ink="#475569"))
    pa.append(b.add_text("a_l_endo", "Endothelium", (7.5, 22.0), 7.0, bold=True, align="left", ink="#1E293B"))
    pa.append(b.add_text("a_z_bm", "Basement memb.", (7.5, 31.3), 7.0, italic=True, ink="#475569"))
    pa.append(b.add_text("a_z_par", "Parenchyma", (7.5, 44.5), 7.0, italic=True, ink="#475569"))
    pa.append(b.add_text("a_l_tj", "Tight jct.", (67.0, 18.8), 7.0, bold=True, align="left", ink="#1E293B"))
    pa.append(b.add_text("a_e_sup", "Barrier support", (54.0, 44.5), 7.0, italic=True, align="center", ink="#A84400"))
    pa.append(b.add_text("a_e_h2o", "H2O", (93.75, 38.2), 7.0, bold=True, align="center", ink="#005282", runs=mk_runs([("H", True, False, "normal", "#005282"), ("2", True, False, "sub", "#005282"), ("O", True, False, "normal", "#005282")])))
    pa.append(b.add_text("a_l_peri", "Pericyte", (82.25, 52.3), 7.0, align="center", ink="#1E293B"))
    pa.append(b.add_text("a_l_aqp4", "AQP4 endfoot", (105.25, 52.3), 7.0, bold=True, align="center", ink="#005282"))
    b.add_panel_group("panel_a", "A", (4, 4, 113, 52), pa, lyr, name="Panel A: Blood-brain barrier")

    # Panel B: (4, 60, 113, 46) — Receptor-mediated transcytosis (TfR / CD98hc) brain shuttle
    pb: List[str] = []
    pb.append(b.add_shape("b_bg", "rect", (5.5, 68.0), 110.0, 36.0, name="RMT brain shuttle box", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pb.append(b.add_icon("b_mab", "fs_ed_str_igg1_monoclonal_antibody", (9.0, 73.5), 14.5, name="Brain-shuttle biologic"))
    pb.append(b.add_icon("b_tfr", "fs_ed_mat2_transferrin_bbb_targeted_np", (37.5, 73.5), 14.5, name="TfR / CD98hc engagement"))
    pb.append(b.add_icon("b_ves", "fs_ed_hem2_caveolar_receptor_transcytosis_shuttle", (66.5, 73.5), 14.5, name="Endosomal transcytosis"))
    pb.append(b.add_icon("b_cns", "fs_ed_astrocyte", (95.5, 73.5), 14.5, name="CNS parenchymal delivery"))
    pb.append(b.add_connector("b_c1", "b_mab", "east", "b_tfr", "west", "binding", "straight", "slot1", 0.85, name="TfR/CD98hc receptor engagement", badge="TfR/CD98"))
    pb.append(b.add_connector("b_c2", "b_tfr", "east", "b_ves", "west", "transport", "straight", "slot1", 0.85, name="Endosomal vesicular sorting", badge="Sorting"))
    pb.append(b.add_connector("b_c3", "b_ves", "east", "b_cns", "west", "activation", "straight", "slot3", 0.85, name="Abluminal release into CNS", badge="Release"))
    # Text (WCAG >= 4.5:1)
    pb.append(b.add_text("b_title", "TfR / CD98hc receptor-mediated transcytosis", (11.5, 64.2), 8.0, bold=True, ink="#0F172A"))
    pb.append(b.add_text("b_e1", "Bind", (30.5, 78.2), 7.0, italic=True, align="center", ink="#005282"))
    pb.append(b.add_text("b_e2", "Sort", (59.25, 78.2), 7.0, italic=True, align="center", ink="#005282"))
    pb.append(b.add_text("b_e3", "Release", (88.25, 78.2), 7.0, italic=True, align="center", ink="#00664B"))
    pb.append(b.add_text("b_l1", "Bispecific mAb", (16.25, 93.8), 7.0, bold=True, align="center", ink="#1E293B"))
    pb.append(b.add_text("b_l2", "TfR / CD98hc", (44.75, 93.8), 7.0, bold=True, align="center", ink="#005282"))
    pb.append(b.add_text("b_l3", "Transcytosis", (73.75, 93.8), 7.0, bold=True, align="center", ink="#005282"))
    pb.append(b.add_text("b_l4", "Brain target", (102.75, 93.8), 7.0, bold=True, align="center", ink="#00664B"))
    pb.append(b.add_text("b_foot", "Monovalent low-affinity TfR binding avoids lysosomal trapping", (60.5, 101.0), 7.0, italic=True, align="center", ink="#475569"))
    b.add_panel_group("panel_b", "B", (4, 60, 113, 46), pb, lyr, name="Panel B: Receptor-mediated transcytosis")

    # Panel C: (4, 110, 54.5, 62) — Sleep-state convective CSF-ISF glymphatic exchange
    pc: List[str] = []
    pc.append(b.add_shape("c_bg", "rect", (5.5, 118.0), 51.5, 52.0, name="Glymphatic flow box", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pc.append(b.add_icon("c_art", "fs_ed_neu_glymphatic_perivascular_flow", (8.0, 121.0), 13.5, name="Periarterial CSF influx"))
    pc.append(b.add_icon("c_isf", "fs_ed_neu_glymphatic_sleep_clearance", (8.0, 138.0), 13.5, name="Convective CSF-ISF exchange"))
    pc.append(b.add_icon("c_ven", "fs_ed_neu_meningeal_lymphatic_vessel", (8.0, 155.0), 13.5, name="Perivenous & lymphatic efflux"))
    pc.append(b.add_connector("c_c1", "c_art", "south", "c_isf", "north", "transport", "straight", "slot1", 0.85, name="Periarterial influx"))
    pc.append(b.add_connector("c_c2", "c_isf", "south", "c_ven", "north", "transport", "straight", "slot1", 0.85, name="Perivenous efflux"))
    # Text (>= 7 pt, WCAG >= 4.5:1)
    pc.append(b.add_text("c_title", "Glymphatic CSF–ISF flow", (11.5, 114.2), 8.0, bold=True, ink="#0F172A"))
    pc.append(b.add_text("c_l1", "Periarterial CSF", (24.0, 126.8), 7.0, bold=True, ink="#005282"))
    pc.append(b.add_text("c_s1", "Pulsatile influx", (24.0, 131.8), 7.0, italic=True, ink="#475569"))
    pc.append(b.add_text("c_l2", "AQP4 ISF wash", (24.0, 143.8), 7.0, bold=True, ink="#005282"))
    pc.append(b.add_text("c_s2", "NREM slow waves", (24.0, 148.8), 7.0, italic=True, ink="#475569"))
    pc.append(b.add_text("c_l3", "Perivenous exit", (24.0, 160.8), 7.0, bold=True, ink="#00664B"))
    pc.append(b.add_text("c_s3", "Cervical lymph", (24.0, 165.8), 7.0, italic=True, ink="#475569"))
    b.add_panel_group("panel_c", "C", (4, 110, 54.5, 62), pc, lyr, name="Panel C: Glymphatic exchange")

    # Panel D: (62.5, 110, 54.5, 62) — Wake vs NREM sleep interstitial metabolite clearance
    pd: List[str] = []
    # Plot box: x in [74.5, 114.0] (w=39.5), y in [127.0, 157.0] (h=30, range 0..2.5)
    def cy(v: float) -> float:
        return round(157.0 - (v / 2.5) * 30.0, 3)

    pd.append(b.add_shape("d_plot_bg", "rect", (74.5, 127.0), 39.5, 30.0, name="Clearance chart area", fill=None, stroke="#CBD5E1", stroke_pt=0.55))
    pd.append(b.add_shape("d_grid_1", "line", (74.5, cy(1.0)), 39.5, 0.0, name="1.0x reference", fill=None, stroke="#94A3B8", stroke_pt=0.55, stroke_dash="dashed"))
    pd.append(b.add_shape("d_xaxis", "line", (74.5, 157.0), 39.5, 0.0, name="State x-axis", fill=None, stroke="#111827", stroke_pt=0.8))
    pd.append(b.add_shape("d_yaxis", "line", (74.5, 127.0), 0.0, 30.0, name="Clearance y-axis", fill=None, stroke="#111827", stroke_pt=0.8))

    # 2 metrics: ISF vol (1.0x vs 1.6x), Abeta efflux (1.0x vs 2.1x)
    g_bars = [
        ("isf", 78.0, 1.0, 1.6),
        ("ab", 97.5, 1.0, 2.1),
    ]
    for tag, x0, v_w, v_s in g_bars:
        pd.append(b.add_shape(f"d_bar_{tag}_w", "rect", (x0, cy(v_w)), 6.2, round(157.0 - cy(v_w), 3), name=f"{tag} wake", radius_mm=0.5, fill="#94A3B8", stroke="#475569", stroke_pt=0.55))
        pd.append(b.add_shape(f"d_bar_{tag}_s", "rect", (round(x0 + 7.2, 3), cy(v_s)), 6.2, round(157.0 - cy(v_s), 3), name=f"{tag} NREM", radius_mm=0.5, fill="slot1", stroke="#111827", stroke_pt=0.55))

    pd.append(b.add_shape("d_leg_w", "rect", (66.0, 119.5), 3.6, 2.0, name="Wake swatch", fill="#94A3B8", stroke="#475569", stroke_pt=0.5))
    pd.append(b.add_shape("d_leg_s", "rect", (88.0, 119.5), 3.6, 2.0, name="NREM swatch", fill="slot1", stroke="#111827", stroke_pt=0.5))

    # Text (>= 7 pt, WCAG >= 4.5:1)
    pd.append(b.add_text("d_title", "Wake vs NREM clearance", (70.0, 114.2), 8.0, bold=True, ink="#0F172A"))
    pd.append(b.add_text("d_leg_wt", "Wake", (70.8, 121.6), 7.0, ink="#475569"))
    pd.append(b.add_text("d_leg_st", "NREM sleep", (92.8, 121.6), 7.0, bold=True, ink="#005282"))
    pd.append(b.add_text("d_yt_2", "2.0", (73.0, cy(2.0) + 1.0), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_yt_1", "1.0", (73.0, cy(1.0) + 1.0), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_yt_0", "0", (73.0, cy(0.0) + 0.5), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_v_isf", "1.6x", (88.3, cy(1.6) - 1.5), 7.0, bold=True, align="center", ink="#005282"))
    pd.append(b.add_text("d_v_ab", "2.1x", (107.8, cy(2.1) - 1.5), 7.0, bold=True, align="center", ink="#005282"))
    pd.append(b.add_text("d_xl_isf", "ISF vol.", (84.7, 162.8), 7.0, bold=True, align="center", ink="#1E293B"))
    pd.append(b.add_text("d_xl_ab", "A\u03b2 efflux", (104.2, 162.8), 7.0, bold=True, align="center", ink="#1E293B"))
    pd.append(b.add_text("d_foot", "Fold vs wake (relative)", (94.2, 169.0), 7.0, italic=True, align="center", ink="#475569"))
    b.add_panel_group("panel_d", "D", (62.5, 110, 54.5, 62), pd, lyr, name="Panel D: Wake vs NREM clearance")

    doc = b.build()
    caption = (
        "Neurovascular unit architecture, receptor-mediated biologic delivery, and sleep-state glymphatic clearance. "
        "(A) Cross-section of the blood-brain barrier highlighting endothelial tight junctions (CLDN5/ZO-1), "
        "vascular pericytes, basement membrane, and AQP4-polarized astrocytic endfeet across the endothelial membrane. "
        "(B) Receptor-mediated transcytosis via transferrin receptor (TfR) or CD98hc shuttles bispecific biologics "
        "from capillary lumen into brain parenchyma while minimizing lysosomal degradation. "
        "(C) Convective CSF-ISF exchange flows from periarterial spaces through AQP4 endfeet into perivenous and "
        "meningeal lymphatic efflux pathways. "
        "(D) NREM sleep expands interstitial space volume (~1.6-fold) and accelerates amyloid-beta efflux (~2.1-fold) "
        "relative to the awake state."
    )
    meta = {
        "mode": "pathway",
        "caption": caption,
        "file": "v3_figures/v3_neuro_bbb_glymphatic_clearance.figsmith",
    }
    return doc, meta


# ---------------------------------------------------------------------------
# Figure 4: Systems Neuroscience Optogenetics & Recording (nature-2col, 183 x 150 mm)
# ---------------------------------------------------------------------------
def build_fig4_circuit_optogenetics_recording(catalog: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    b = EditorialSceneBuilder(
        catalog,
        document_id="v3_neuro_circuit_optogenetics_recording",
        title="Optogenetic Circuit Targeting, In Vivo Electrophysiology/2P Imaging & Closed-Loop Perturbation",
        preset="nature-2col",
        height_mm=150,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Manuscript Plate")

    # Panel a: (4, 4, 85.5, 69) — Viral opsin (ChR2/GtACR) & GCaMP stereotaxic delivery
    pa: List[str] = []
    pa.append(b.add_shape("a_bg", "rect", (5.5, 11.5), 82.5, 59.5, name="Viral targeting box", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pa.append(b.add_icon("a_rig", "fs_ed_neu_stereotaxic_viral_injection_rig", (8.0, 29.0), 16.5, name="Stereotaxic AAV injection"))
    pa.append(b.add_icon("a_aav", "fs_ed_aav_capsid", (33.5, 30.5), 14.0, name="AAV-DIO viral capsid"))
    pa.append(b.add_icon("a_chr2", "fs_ed_neu_channelrhodopsin2_blue_opsin", (58.0, 14.0), 13.0, name="ChR2 excitatory opsin"))
    pa.append(b.add_icon("a_gtacr", "fs_ed_neu_anion_channelrhodopsin_gtacr", (58.0, 32.0), 13.0, name="GtACR inhibitory opsin"))
    pa.append(b.add_icon("a_gcamp", "fs_ed_sig_calcium_gcamp_sensor", (58.0, 50.0), 13.0, name="GCaMP8s Ca2+ sensor"))
    pa.append(b.add_connector("a_c1", "a_rig", "east", "a_aav", "west", "transport", "straight", "stroke", 0.85, name="Stereotaxic infusion"))
    pa.append(b.add_connector("a_c2", "a_aav", "east", "a_chr2", "west", "activation", "curve", "slot1", 0.85, name="ChR2 expression", bend_mm=-4.0))
    pa.append(b.add_connector("a_c3", "a_aav", "east", "a_gtacr", "west", "activation", "straight", "slot6", 0.85, name="GtACR expression"))
    pa.append(b.add_connector("a_c4", "a_aav", "east", "a_gcamp", "west", "activation", "curve", "slot3", 0.85, name="GCaMP8s expression", bend_mm=4.0))
    # Text (>= 7 pt, WCAG >= 4.5:1)
    pa.append(b.add_text("a_title", "Viral opsin & GCaMP circuit targeting", (11.0, 8.0), 8.0, bold=True, ink="#111827"))
    pa.append(b.add_text("a_l_rig", "Stereotaxic", (16.25, 51.0), 7.0, bold=True, align="center", ink="#111827"))
    pa.append(b.add_text("a_l_aav", "AAV-DIO", (40.5, 51.0), 7.0, bold=True, align="center", ink="#111827"))
    pa.append(b.add_text("a_l_chr", "ChR2", (73.0, 19.5), 7.0, bold=True, ink="#005282"))
    pa.append(b.add_text("a_s_chr", "473 nm", (73.0, 24.5), 7.0, italic=True, ink="#475569"))
    pa.append(b.add_text("a_l_gta", "GtACR", (73.0, 37.5), 7.0, bold=True, ink="#A84400"))
    pa.append(b.add_text("a_s_gta", "Cl- inhib.", (73.0, 42.5), 7.0, italic=True, ink="#475569", runs=mk_runs([("Cl", False, True, "normal", "#475569"), ("\u2212", False, True, "super", "#475569"), (" inhib.", False, True, "normal", "#475569")])))
    pa.append(b.add_text("a_l_gca", "GCaMP8s", (73.0, 55.5), 7.0, bold=True, ink="#00664B"))
    pa.append(b.add_text("a_s_gca", "Ca2+ \u0394F/F", (73.0, 60.5), 7.0, italic=True, ink="#475569", runs=mk_runs([("Ca", False, True, "normal", "#475569"), ("2+", False, True, "super", "#475569"), (" \u0394F/F", False, True, "normal", "#475569")])))
    b.add_panel_group("panel_a", "a", (4, 4, 85.5, 69), pa, lyr, name="Panel a: Stereotaxic viral delivery")

    # Panel b: (93.5, 4, 85.5, 69) — In vivo optical stim + High-Density Silicon Probe / 2P setup
    pb: List[str] = []
    pb.append(b.add_shape("b_bg", "rect", (95.0, 11.5), 82.5, 59.5, name="In vivo recording rig box", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pb.append(b.add_icon("b_fiber", "fs_ed_neu_optic_fiber_cannula_implant", (99.0, 28.0), 15.0, name="Optic fiber cannula"))
    pb.append(b.add_icon("b_rig", "fs_ed_neu_head_fixed_spherical_treadmill", (126.0, 26.5), 18.0, name="Head-fixed VR treadmill"))
    pb.append(b.add_icon("b_npx", "fs_ed_neu_high_density_silicon_probe", (157.0, 15.5), 14.5, name="High-Density Silicon Probe"))
    pb.append(b.add_icon("b_2p", "fs_ed_neu_two_photon_cranial_window", (157.0, 44.5), 14.5, name="2-photon cranial window"))
    pb.append(b.add_connector("b_c1", "b_fiber", "east", "b_rig", "west", "stimulation", "straight", "slot1", 0.9, name="Optical stimulation", badge="473 nm"))
    pb.append(b.add_connector("b_c2", "b_rig", "east", "b_npx", "west", "transport", "curve", "slot1", 0.9, name="Silicon probe spikes", bend_mm=-4.0, badge="384 ch"))
    pb.append(b.add_connector("b_c3", "b_rig", "east", "b_2p", "west", "transport", "curve", "slot2", 0.9, name="2-photon Ca2+ imaging", bend_mm=4.0, badge="920 nm"))
    # Text (WCAG >= 4.5:1)
    pb.append(b.add_text("b_title", "In vivo optogenetics, silicon probe & 2P", (100.5, 8.0), 8.0, bold=True, ink="#111827"))
    pb.append(b.add_text("b_e_473", "473 nm", (120.0, 32.5), 7.0, italic=True, align="center", ink="#005282"))
    pb.append(b.add_text("b_e_384", "384 ch", (148.0, 21.5), 7.0, italic=True, align="center", ink="#005282"))
    pb.append(b.add_text("b_e_920", "920 nm", (148.0, 53.5), 7.0, italic=True, align="center", ink="#9A4E00"))
    pb.append(b.add_text("b_l_fib", "Optic fiber", (106.5, 49.0), 7.0, bold=True, align="center", ink="#005282"))
    pb.append(b.add_text("b_l_rig", "Head-fixed VR", (135.0, 50.5), 7.0, bold=True, align="center", ink="#111827"))
    pb.append(b.add_text("b_l_npx", "Silicon probe", (164.25, 35.5), 7.0, bold=True, align="center", ink="#00664B"))
    pb.append(b.add_text("b_l_2p", "2P imaging", (164.25, 64.5), 7.0, bold=True, align="center", ink="#005282"))
    b.add_panel_group("panel_b", "b", (93.5, 4, 85.5, 69), pb, lyr, name="Panel b: In vivo multimodal recording")

    # Panel c: (4, 77, 85.5, 69) — Spike raster, peri-stimulus firing rate & latent manifold trajectory
    pc: List[str] = []
    pc.append(b.add_shape("c_bg", "rect", (5.5, 85.0), 82.5, 58.5, name="Neural dynamics analysis box", radius_mm=2.0, fill="#F8FAFC", stroke="#CBD5E1", stroke_pt=0.6))
    pc.append(b.add_icon("c_rast", "fs_ed_neu_optotagging_laser_spike_raster", (9.5, 92.5), 18.0, name="Laser-aligned spike raster"))
    pc.append(b.add_icon("c_psth", "fs_ed_neu_calcium_indicator_trace_dff", (9.5, 118.0), 18.0, name="Peri-stimulus firing & dF/F trace"))
    pc.append(b.add_icon("c_man", "fs_ed_dev2_cell_state_manifold_geodesic", (55.5, 96.5), 24.0, name="Latent neural state manifold"))
    pc.append(b.add_connector("c_c1", "c_rast", "east", "c_man", "west", "catalysis", "curve", "slot1", 0.9, name="Population dimensionality reduction", bend_mm=-3.0, badge="PCA"))
    pc.append(b.add_connector("c_c2", "c_psth", "east", "c_man", "south", "transport", "curve", "slot2", 0.9, name="Latent trajectory decoding", bend_mm=3.5, badge="GPFA"))
    # Text (WCAG >= 4.5:1)
    pc.append(b.add_text("c_title", "Spike raster, PSTH & latent manifold", (11.0, 81.0), 8.0, bold=True, ink="#111827"))
    pc.append(b.add_text("c_l_r", "Spike raster", (18.5, 90.0), 7.0, bold=True, align="center", ink="#005282"))
    pc.append(b.add_text("c_l_p", "PSTH / \u0394F/F", (18.5, 140.5), 7.0, bold=True, align="center", ink="#00664B"))
    pc.append(b.add_text("c_e_pca", "PCA", (42.5, 100.5), 7.0, bold=True, align="center", ink="#005282"))
    pc.append(b.add_text("c_e_gpfa", "GPFA", (44.0, 125.0), 7.0, bold=True, align="center", ink="#9A4E00"))
    pc.append(b.add_text("c_l_m", "Latent manifold", (67.5, 93.0), 7.0, bold=True, align="center", ink="#111827"))
    pc.append(b.add_text("c_s_m", "Stim vs baseline trajectory", (67.5, 138.0), 7.0, italic=True, align="center", ink="#475569"))
    b.add_panel_group("panel_c", "c", (4, 77, 85.5, 69), pc, lyr, name="Panel c: Neural population manifold")

    # Panel d: (93.5, 77, 85.5, 69) — Causal behavioral perturbation & closed-loop readout
    pd: List[str] = []
    pd.append(b.add_icon("d_loop", "fs_ed_neu_closed_loop_optogenetic_feedback", (96.0, 96.0), 15.0, name="Closed-loop optogenetic trigger"))

    # Bar chart: x in [121.0, 175.0] (w=54), y in [93.0, 129.0] (h=36, headroom 0..112% so 92% label stays well inside frame)
    def py(v: float) -> float:
        return round(129.0 - (v / 112.0) * 36.0, 3)

    pd.append(b.add_shape("d_plot_bg", "rect", (121.0, 93.0), 54.0, 36.0, name="Behavior readout frame", fill=None, stroke="#CBD5E1", stroke_pt=0.55))
    pd.append(b.add_shape("d_chance", "line", (121.0, py(50)), 54.0, 0.0, name="50% chance level", fill=None, stroke="#64748B", stroke_pt=0.55, stroke_dash="dashed"))
    pd.append(b.add_shape("d_xaxis", "line", (121.0, 129.0), 54.0, 0.0, name="Condition x-axis", fill=None, stroke="#111827", stroke_pt=0.8))
    pd.append(b.add_shape("d_yaxis", "line", (121.0, 93.0), 0.0, 36.0, name="Accuracy y-axis", fill=None, stroke="#111827", stroke_pt=0.8))

    # OFF (#94A3B8 neutral slate), ChR2 (slot1 #0072B2 blue), GtACR (slot6 #D55E00 vermilion) -> high CVD + grayscale deltaE
    arms = [
        ("off", 125.0, 76, "#94A3B8", "#475569", "OFF"),
        ("chr", 143.0, 92, "slot1", "#111827", "ChR2"),
        ("gta", 161.0, 53, "slot6", "#111827", "GtACR"),
    ]
    for tag, x0, val, fill_c, str_c, _lbl in arms:
        pd.append(b.add_shape(f"d_bar_{tag}", "rect", (x0, py(val)), 10.0, round(129.0 - py(val), 3), name=f"{tag} bar", radius_mm=0.6, fill=fill_c, stroke=str_c, stroke_pt=0.55))

    # Text (>= 7 pt, WCAG >= 4.5:1)
    pd.append(b.add_text("d_title", "Causal perturbation & closed-loop readout", (100.5, 81.0), 8.0, bold=True, ink="#111827"))
    pd.append(b.add_text("d_l_loop", "Closed-loop", (103.5, 116.5), 7.0, bold=True, align="center", ink="#A84400"))
    pd.append(b.add_text("d_s_loop", "<5 ms", (103.5, 121.8), 7.0, italic=True, align="center", ink="#475569"))
    pd.append(b.add_text("d_yt_100", "100", (119.5, py(100) + 1.5), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_yt_50", "50", (119.5, py(50) + 1.0), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_yt_0", "0", (119.5, py(0) + 0.5), 7.0, align="right", ink="#475569"))
    pd.append(b.add_text("d_v_off", "76%", (130.0, py(76) - 1.5), 7.0, align="center", ink="#475569"))
    pd.append(b.add_text("d_v_chr", "92%", (148.0, py(92) - 1.5), 7.0, bold=True, align="center", ink="#005282"))
    pd.append(b.add_text("d_v_gta", "53%", (166.0, py(53) - 1.5), 7.0, bold=True, align="center", ink="#A84400"))
    pd.append(b.add_text("d_xl_off", "OFF", (130.0, 134.8), 7.0, bold=True, align="center", ink="#475569"))
    pd.append(b.add_text("d_xl_chr", "ChR2", (148.0, 134.8), 7.0, bold=True, align="center", ink="#005282"))
    pd.append(b.add_text("d_xl_gta", "GtACR", (166.0, 134.8), 7.0, bold=True, align="center", ink="#A84400"))
    pd.append(b.add_text("d_foot", "Choice accuracy (%; dashed = 50% chance)", (148.0, 141.5), 7.0, italic=True, align="center", ink="#475569"))
    b.add_panel_group("panel_d", "d", (93.5, 77, 85.5, 69), pd, lyr, name="Panel d: Causal behavioral readout")

    doc = b.build()
    caption = (
        "Systems neuroscience optogenetic targeting, multimodal in vivo recording, and closed-loop causal readout. "
        "(a) Stereotaxic AAV-DIO delivery targets excitatory ChR2 (473 nm), inhibitory GtACR, and calcium indicator "
        "GCaMP8s to genetically defined circuit populations. "
        "(b) Head-fixed mice on a virtual-reality treadmill undergo optical stimulation paired with a high-density "
        "384-channel silicon probe for electrophysiology and two-photon (920 nm) calcium imaging. "
        "(c) Optotagged spike rasters and peri-stimulus firing / dF/F traces are projected via PCA/GPFA onto low-dimensional "
        "latent neural state manifolds. "
        "(d) Sub-5 ms closed-loop perturbation demonstrates bidirectional causal control of task choice accuracy "
        "(ChR2 enhancement vs GtACR suppression toward chance relative to laser-OFF baseline)."
    )
    meta = {
        "mode": "workflow",
        "caption": caption,
        "file": "v3_figures/v3_neuro_circuit_optogenetics_recording.figsmith",
    }
    return doc, meta


# ---------------------------------------------------------------------------
# Geometric, typography, FIG-015 & overlap verifier
# ---------------------------------------------------------------------------
def _text_bbox(node: Dict[str, Any]) -> Tuple[float, float, float, float]:
    """Conservative axis-aligned bounding box (x0, y0, x1, y1) in mm for a TextNode."""
    text = "".join(r["text"] for r in node["runs"])
    font_mm = float(node["fontPt"]) * PT_TO_MM
    bold_mult = 1.06 if any(r["bold"] for r in node["runs"]) else 1.0
    w = max(1.0, len(text) * font_mm * 0.56 * bold_mult)
    h = font_mm * 1.15
    ox, oy = float(node["originMm"][0]), float(node["originMm"][1])
    align = node["align"]
    if align == "center":
        x0, x1 = ox - w / 2.0, ox + w / 2.0
    elif align == "right":
        x0, x1 = ox - w, ox
    else:
        x0, x1 = ox, ox + w
    # Baseline is at oy; ascent ~0.82*font_mm, descent ~0.22*font_mm
    y0 = oy - font_mm * 0.85
    y1 = oy + font_mm * 0.25
    return (x0, y0, x1, y1)


def _rect_intersect_area(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> float:
    ix0 = max(a[0], b[0])
    iy0 = max(a[1], b[1])
    ix1 = min(a[2], b[2])
    iy1 = min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0
    return (ix1 - ix0) * (iy1 - iy0)


def _node_port_xy(node: Dict[str, Any], port: str, catalog: Dict[str, Dict[str, Any]]) -> Tuple[float, float]:
    ox, oy = float(node["originMm"][0]), float(node["originMm"][1])
    t = node["type"]
    if t == "icon":
        ic = catalog[node["iconId"]]
        w = float(node["widthMm"])
        h = w * float(ic["viewbox_height"]) / float(ic["viewbox_width"])
    elif t == "shape":
        w = float(node["widthMm"])
        h = float(node["heightMm"])
    else:
        w, h = 4.0, 4.0
    if port == "north":
        return (ox + w / 2.0, oy)
    if port == "south":
        return (ox + w / 2.0, oy + h)
    if port == "west":
        return (ox, oy + h / 2.0)
    if port == "east":
        return (ox + w, oy + h / 2.0)
    return (ox + w / 2.0, oy + h / 2.0)


def _seg_strict_cross(
    p1: Tuple[float, float], p2: Tuple[float, float],
    p3: Tuple[float, float], p4: Tuple[float, float],
) -> bool:
    d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0])
    if abs(d) < 1e-9:
        return False
    ua = ((p4[0] - p3[0]) * (p1[1] - p3[1]) - (p4[1] - p3[1]) * (p1[0] - p3[0])) / d
    ub = ((p2[0] - p1[0]) * (p1[1] - p3[1]) - (p2[1] - p1[1]) * (p1[0] - p3[0])) / d
    return 0.02 < ua < 0.98 and 0.02 < ub < 0.98


def audit_polish(doc: Dict[str, Any], caption: str, catalog: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Assert publication-grade layout, margins, >=7pt typography, zero overlaps, and FIG-015 checks."""
    nodes = doc["nodes"]
    ab = doc["artboard"]
    w_mm, h_mm = float(ab["widthMm"]), float(ab["heightMm"])

    # 1. Node count range: 40-110
    assert 40 <= len(nodes) <= 110, f"{doc['documentId']}: node count {len(nodes)} outside [40, 110]"

    # 2. Typography >= 7.0 pt
    min_pt = min(float(n["fontPt"]) for n in nodes.values() if n["type"] == "text")
    assert min_pt >= 7.0, f"{doc['documentId']}: min fontPt {min_pt} < 7.0"

    # 3. Panel margins >= 4.0 mm, non-overlapping panels, caption refs match caption string
    panels = [n for n in nodes.values() if n["type"] == "group" and n["panel"] is not None]
    assert len(panels) == 4, f"{doc['documentId']}: expected 4 panels, got {len(panels)}"
    panel_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
    for p in panels:
        fr = p["panel"]["frame"]
        x, y, pw, ph = float(fr["x"]), float(fr["y"]), float(fr["w"]), float(fr["h"])
        assert x >= 4.0 - 1e-6 and y >= 4.0 - 1e-6, f"{doc['documentId']} {p['id']}: margin < 4 mm ({x}, {y})"
        assert x + pw <= w_mm - 4.0 + 1e-6 and y + ph <= h_mm - 4.0 + 1e-6, (
            f"{doc['documentId']} {p['id']}: right/bottom margin < 4 mm ({x+pw}/{w_mm}, {y+ph}/{h_mm})"
        )
        panel_boxes.append((p["id"], (x, y, x + pw, y + ph)))
        ltr = p["panel"]["letter"]
        assert f"({ltr})" in caption, f"{doc['documentId']}: caption missing panel reference ({ltr})"

    for i in range(len(panel_boxes)):
        for j in range(i + 1, len(panel_boxes)):
            area = _rect_intersect_area(panel_boxes[i][1], panel_boxes[j][1])
            assert area == 0.0, f"{doc['documentId']}: overlapping panels {panel_boxes[i][0]} & {panel_boxes[j][0]}"

    # 4. Text containment inside panel frame + zero text-vs-text overlaps + zero text-vs-icon overlaps
    text_overlaps = 0
    total_crossings = 0
    for p in panels:
        fr = p["panel"]["frame"]
        fx0, fy0, fx1, fy1 = float(fr["x"]), float(fr["y"]), float(fr["x"] + fr["w"]), float(fr["y"] + fr["h"])
        t_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        i_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        c_segs: List[Tuple[str, Tuple[float, float], Tuple[float, float]]] = []

        for cid in p["children"]:
            n = nodes[cid]
            if n["type"] == "text":
                tb = _text_bbox(n)
                assert tb[0] >= fx0 - 0.1 and tb[1] >= fy0 - 0.1 and tb[2] <= fx1 + 0.1 and tb[3] <= fy1 + 0.1, (
                    f"{doc['documentId']} {cid}: text overflows panel {p['id']} frame: tb={tb} frame={(fx0, fy0, fx1, fy1)}"
                )
                t_boxes.append((cid, tb))
            elif n["type"] == "icon":
                ic = catalog[n["iconId"]]
                iw = float(n["widthMm"])
                ih = iw * float(ic["viewbox_height"]) / float(ic["viewbox_width"])
                ix0, iy0 = float(n["originMm"][0]), float(n["originMm"][1])
                ib = (ix0, iy0, ix0 + iw, iy0 + ih)
                assert ib[0] >= fx0 - 0.1 and ib[1] >= fy0 - 0.1 and ib[2] <= fx1 + 0.1 and ib[3] <= fy1 + 0.1, (
                    f"{doc['documentId']} {cid}: icon overflows panel {p['id']}: ib={ib}"
                )
                i_boxes.append((cid, ib))
            elif n["type"] == "connector":
                p1 = _node_port_xy(nodes[n["from"]["nodeId"]], n["from"]["port"], catalog)
                p2 = _node_port_xy(nodes[n["to"]["nodeId"]], n["to"]["port"], catalog)
                c_segs.append((cid, p1, p2))

        for i in range(len(t_boxes)):
            for j in range(i + 1, len(t_boxes)):
                area = _rect_intersect_area(t_boxes[i][1], t_boxes[j][1])
                if area > 0.05:
                    text_overlaps += 1
                    raise AssertionError(
                        f"{doc['documentId']} {p['id']}: text overlap between {t_boxes[i][0]} {t_boxes[i][1]} "
                        f"and {t_boxes[j][0]} {t_boxes[j][1]} (area={area:.3f} mm^2)"
                    )

        for tid, tb in t_boxes:
            for iid, ib in i_boxes:
                area = _rect_intersect_area(tb, ib)
                if area > 0.25:
                    raise AssertionError(
                        f"{doc['documentId']} {p['id']}: text {tid} overlaps icon {iid} (area={area:.3f} mm^2)"
                    )

        for i in range(len(i_boxes)):
            for j in range(i + 1, len(i_boxes)):
                area = _rect_intersect_area(i_boxes[i][1], i_boxes[j][1])
                if area > 0.25:
                    raise AssertionError(
                        f"{doc['documentId']} {p['id']}: icon {i_boxes[i][0]} overlaps icon {i_boxes[j][0]} (area={area:.3f} mm^2)"
                    )

        for i in range(len(c_segs)):
            for j in range(i + 1, len(c_segs)):
                if _seg_strict_cross(c_segs[i][1], c_segs[i][2], c_segs[j][1], c_segs[j][2]):
                    total_crossings += 1

    assert total_crossings == 0, f"{doc['documentId']}: {total_crossings} connector crossings detected"
    return {
        "minFontPt": min_pt,
        "textOverlaps": text_overlaps,
        "connectorCrossings": total_crossings,
    }


def main() -> int:
    catalog = load_hero_catalog()
    hero_manifest = load_hero_manifest()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    builders = [
        build_fig1_tripartite_synapse_ltp,
        build_fig2_microglia_tau_amyloid,
        build_fig3_bbb_glymphatic_clearance,
        build_fig4_circuit_optogenetics_recording,
    ]

    manifest_entries: List[Dict[str, Any]] = []
    for builder_fn in builders:
        doc, meta = builder_fn(catalog)
        rel_file = meta["file"]
        out_path = REPO_ROOT / "corpus" / "templates" / rel_file
        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

        # Verify exact canonical byte round-trip
        assert out_path.read_bytes() == to_canonical_bytes(json.loads(canonical_bytes.decode("utf-8"))), (
            f"{out_path.name}: canonical byte mismatch!"
        )

        credits = list(doc["attribution"].values())
        zero_attr = all(c["zero_attribution_eligible"] for c in credits)
        has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
        linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})
        sha256_hex = hashlib.sha256(canonical_bytes).hexdigest()

        entry: Dict[str, Any] = {
            "bytes": len(canonical_bytes),
            "caption": meta["caption"],
            "category": "v3_figures",
            "documentId": doc["documentId"],
            "featured": True,
            "file": rel_file,
            "hasCcBy3Warning": has_cc_by_3,
            "iconCount": sum(1 for n in doc["nodes"].values() if n["type"] == "icon"),
            "id": doc["documentId"],
            "journalPreset": doc["journalPreset"],
            "linkedApps": linked_apps,
            "mode": meta["mode"],
            "nodeCount": len(doc["nodes"]),
            "path": rel_file,
            "preset": doc["journalPreset"],
            "sha256": sha256_hex,
            "style": "editorial",
            "title": doc["title"],
            "uniqueCredits": len(credits),
            "zeroAttributionEligible": zero_attr,
        }

        # Strict validate_templates.validate_one(...) check
        v_res = validate_one(out_path, hero_manifest, entry)
        polish = audit_polish(doc, meta["caption"], catalog)

        print(
            f"PASS {out_path.name:48s} | preset={v_res['preset']:12s} | "
            f"artboard={doc['artboard']['widthMm']}x{doc['artboard']['heightMm']}mm | "
            f"nodes={v_res['nodes']:3d} | icons={v_res['icons']:2d} | credits={v_res['credits']:2d} | "
            f"minPt={polish['minFontPt']:.1f} | overlaps={polish['textOverlaps']} | "
            f"crossings={polish['connectorCrossings']} | ZA={v_res['zeroAttr']} | bytes={len(canonical_bytes)}"
        )
        manifest_entries.append(entry)

    MANIFEST_PATH.write_bytes(to_canonical_bytes(manifest_entries))
    print(f"\nWrote manifest ({len(manifest_entries)} entries) -> {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
