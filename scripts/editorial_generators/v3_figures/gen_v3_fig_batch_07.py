#!/usr/bin/env python3
"""Generate FigSmith V3 Publication Figure Batch 07:
Structural Biology, Cryo-EM, Proteomics & Targeted Protein Degradation.

Outputs (strictly scoped to Batch 07):
  - corpus/templates/v3_figures/v3_struct_cryoem_to_atomic_model.figsmith
  - corpus/templates/v3_figures/v3_drug_targeted_protein_degrader.figsmith
  - corpus/templates/v3_figures/v3_proteomics_dia_phospho_workflow.figsmith
  - corpus/templates/v3_figures/v3_drug_gpcr_biased_signaling.figsmith
  - corpus/templates/v3_figures/manifest_batch_07.json
"""
from __future__ import annotations

import hashlib
import json
import math
import re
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
import validate_templates  # noqa: E402

OUT_DIR = REPO_ROOT / "corpus" / "templates" / "v3_figures"
MM_PER_PT = 25.4 / 72.0


def _r3(val: float) -> float:
    return round(float(val), 3)


def _norm_deg(deg: float) -> float:
    d = ((deg + 180.0) % 360.0) - 180.0
    if d >= 180.0 - 1e-6:
        d = -180.0
    return _r3(d)


def query_icon(
    catalog: Dict[str, Dict[str, Any]],
    icon_id: str,
    require_membrane_mid: bool = False,
) -> str:
    """Dynamically verify an iconId against pack-core-hero.fspack manifest."""
    if icon_id not in catalog:
        raise KeyError(f"Requested iconId not present in pack-core-hero.fspack: {icon_id}")
    ic = catalog[icon_id]
    if require_membrane_mid:
        ports = {p["name"] for p in ic.get("anchor_ports", [])}
        if "membrane_mid" not in ports:
            raise ValueError(f"Docked icon {icon_id} lacks required membrane_mid port (has {sorted(ports)})")
    return icon_id


class V3Builder(SceneBuilder):
    """Extended publication figure builder adhering strictly to figsmith-v1.0.0."""

    def add_icon_v3(
        self,
        nid: str,
        icon_id: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        name: Optional[str] = None,
        style: Optional[str] = None,
        require_membrane_mid: bool = False,
    ) -> str:
        verified = query_icon(self.catalog, icon_id, require_membrane_mid=require_membrane_mid)
        ic = self.catalog[verified]
        # PreserveVerbatimSanitized editorial icons render best in "original"; harmonized NIAID in "studio".
        if style is None:
            style = "original" if ic.get("tier") == "PreserveVerbatimSanitized" else "studio"
        return self.add_icon(
            nid,
            verified,
            (_r3(origin_mm[0]), _r3(origin_mm[1])),
            _r3(width_mm),
            layer_id=None,
            name=name or ic["title"],
            style=style,
        )

    def add_line(
        self,
        nid: str,
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        stroke: str = "#334155",
        stroke_pt: float = 0.7,
        stroke_dash: Optional[str] = None,
        opacity: float = 1.0,
        name: str = "Line",
    ) -> str:
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        length = math.hypot(dx, dy)
        assert length > 1e-4, f"Zero-length line {nid}"
        deg = _norm_deg(math.degrees(math.atan2(dy, dx)))
        node = {
            **self._base(nid, name, opacity=opacity),
            "fill": None,
            "heightMm": 0,
            "kind": "line",
            "originMm": [_r3(p1[0]), _r3(p1[1])],
            "radiusMm": 0,
            "rotationDeg": deg,
            "scale": 1,
            "stroke": stroke,
            "strokePt": _r3(stroke_pt),
            "type": "shape",
            "widthMm": _r3(length),
        }
        if stroke_dash is not None:
            node["strokeDash"] = stroke_dash
        return self._register(node, None)

    def add_rect(
        self,
        nid: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        height_mm: float,
        fill: Optional[str] = "#F8FAFC",
        stroke: Optional[str] = "#CBD5E1",
        stroke_pt: float = 0.55,
        radius_mm: float = 1.6,
        stroke_dash: Optional[str] = None,
        opacity: float = 1.0,
        name: str = "Panel Box",
    ) -> str:
        node = {
            **self._base(nid, name, opacity=opacity),
            "fill": fill,
            "heightMm": _r3(height_mm),
            "kind": "rect",
            "originMm": [_r3(origin_mm[0]), _r3(origin_mm[1])],
            "radiusMm": _r3(radius_mm),
            "rotationDeg": 0,
            "scale": 1,
            "stroke": stroke,
            "strokePt": _r3(stroke_pt),
            "type": "shape",
            "widthMm": _r3(width_mm),
        }
        if stroke_dash is not None:
            node["strokeDash"] = stroke_dash
        return self._register(node, None)

    def add_dot(
        self,
        nid: str,
        center_mm: Tuple[float, float],
        diameter_mm: float = 1.6,
        fill: str = "slot1",
        stroke: Optional[str] = "#FFFFFF",
        stroke_pt: float = 0.5,
        name: str = "Data Marker",
    ) -> str:
        r = diameter_mm / 2.0
        return self.add_shape(
            nid,
            "ellipse",
            (_r3(center_mm[0] - r), _r3(center_mm[1] - r)),
            _r3(diameter_mm),
            _r3(diameter_mm),
            layer_id=None,
            name=name,
            fill=fill,
            stroke=stroke,
            stroke_pt=_r3(stroke_pt),
        )

    def add_polyline(
        self,
        prefix: str,
        pts: Sequence[Tuple[float, float]],
        stroke: str,
        stroke_pt: float = 1.05,
        stroke_dash: Optional[str] = None,
        marker_indices: Sequence[int] = (),
        marker_diam: float = 1.6,
    ) -> List[str]:
        ids: List[str] = []
        for idx in range(len(pts) - 1):
            ids.append(
                self.add_line(
                    f"{prefix}_s{idx}",
                    pts[idx],
                    pts[idx + 1],
                    stroke=stroke,
                    stroke_pt=stroke_pt,
                    stroke_dash=stroke_dash,
                    name=f"{prefix} segment {idx}",
                )
            )
        for mi in marker_indices:
            ids.append(
                self.add_dot(
                    f"{prefix}_m{mi}",
                    pts[mi],
                    diameter_mm=marker_diam,
                    fill=stroke,
                    stroke="#FFFFFF",
                    stroke_pt=0.55,
                    name=f"{prefix} point {mi}",
                )
            )
        return ids

    def add_conn(
        self,
        nid: str,
        from_node: str,
        from_port: str,
        to_node: str,
        to_port: str,
        kind: str = "activation",
        route: str = "straight",
        stroke: str = "#334155",
        stroke_pt: float = 0.85,
        bend_mm: Optional[float] = None,
        badge: Optional[str] = None,
        name: str = "Connector",
    ) -> str:
        node = {
            **self._base(nid, name),
            "from": {"nodeId": from_node, "port": from_port},
            "kind": kind,
            "route": route,
            "stroke": stroke,
            "strokePt": _r3(stroke_pt),
            "to": {"nodeId": to_node, "port": to_port},
            "type": "connector",
        }
        if bend_mm is not None:
            node["bendMm"] = _r3(bend_mm)
        if badge is not None:
            node["badge"] = badge
        return self._register(node, None)

    def add_label(
        self,
        nid: str,
        text: str,
        origin_mm: Tuple[float, float],
        font_pt: float = 7.0,
        bold: bool = False,
        italic: bool = False,
        ink: str = "#1E293B",
        align: str = "left",
        runs: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        assert font_pt >= 7.0, f"Typography policy requires >= 7 pt, got {font_pt} on {nid}"
        return self.add_text(
            nid,
            text,
            (_r3(origin_mm[0]), _r3(origin_mm[1])),
            font_pt=_r3(font_pt),
            layer_id=None,
            bold=bold,
            italic=italic,
            ink=ink,
            align=align,
            runs=runs,
        )

    def add_panel(
        self,
        gid: str,
        letter: str,
        frame: Tuple[float, float, float, float],
        children: List[str],
        layer_id: str,
        name: str,
        offset_mm: Tuple[float, float] = (1.5, 4.0),
    ) -> str:
        expected_case = self.spec["labelCase"]
        if expected_case == "lower":
            assert letter == letter.lower(), f"{self.preset} expects lowercase badge, got {letter}"
        else:
            assert letter == letter.upper(), f"{self.preset} expects uppercase badge, got {letter}"
        x, y, w, h = frame
        node = {
            **self._base(gid, name),
            "children": children,
            "originMm": [0, 0],
            "panel": {
                "frame": {"h": _r3(h), "w": _r3(w), "x": _r3(x), "y": _r3(y)},
                "labelPt": float(self.spec["labelPt"]),
                "letter": letter,
                "offsetMm": [_r3(offset_mm[0]), _r3(offset_mm[1])],
            },
            "rotationDeg": 0,
            "scale": 1,
            "type": "group",
        }
        return self._register(node, layer_id)

    def add_microplate_v3(
        self,
        nid: str,
        fmt: int,
        origin_mm: Tuple[float, float],
        width_mm: float,
        values: List[Tuple[Optional[float], str, Optional[str]]],
        name: str = "Assay Microplate",
        color_ramp: Optional[Tuple[str, str]] = None,
        units: Optional[str] = None,
    ) -> str:
        assert len(values) == fmt, f"Microplate {nid} expects {fmt} wells, got {len(values)}"
        wells = [{"fill": fill, "status": status, "value": val} for val, status, fill in values]
        node: Dict[str, Any] = {
            **self._base(nid, name),
            "format": fmt,
            "originMm": [_r3(origin_mm[0]), _r3(origin_mm[1])],
            "rotationDeg": 0,
            "scale": 1,
            "sourceId": None,
            "type": "microplate",
            "wells": wells,
            "widthMm": _r3(width_mm),
        }
        if color_ramp is not None:
            node["colorEncoding"] = "continuous"
            node["colorRamp"] = {"high": color_ramp[1], "low": color_ramp[0]}
            node["showColorbar"] = False
        if units is not None:
            node["units"] = units
        return self._register(node, None)


def _run(text: str, bold: bool = False, italic: bool = False, baseline: str = "normal", ink: str = "#1E293B") -> Dict[str, Any]:
    return {"baseline": baseline, "bold": bold, "ink": ink, "italic": italic, "text": text}


# =============================================================================
# Figure 1: Cryo-EM Single-Particle to Atomic Model (Nature 2-col, 183 mm)
# =============================================================================
def build_fig_01_cryoem(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    doc_id = "v3_struct_cryoem_to_atomic_model"
    title = "Single-particle cryo-EM pipeline from vitrification to atomic model"
    b = V3Builder(
        cat,
        doc_id,
        title,
        preset="nature-2col",
        height_mm=138,
        palette="editorial",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Cryo-EM Structural Pipeline")

    # Panel a: (4, 4, 85, 62) — Vitrification & cryo-TEM movie acquisition
    ca: List[str] = []
    ca.append(b.add_label("a_title", "Vitrification & cryo-TEM acquisition", (11.5, 9.0), 8.0, bold=True))
    ca.append(b.add_rect("a_card", (6, 13), 81, 49, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.8, name="Acquisition card"))
    ca.append(b.add_label("a_sub", "300 kV TEM · 50 e⁻/Å² · 40-frame movies · −180 °C", (46.5, 18.2), 7.0, ink="#475569", align="center"))
    ca.append(b.add_labware("a_tube", "tube", (10, 26.5), 8.5, 14, fraction=0.68, liquid="slot1", name="Purified complex"))
    ca.append(b.add_icon_v3("a_blot", "fs_ed_str_blotting_vitrification_rig", (25.5, 26), 15, name="Plunge vitrification"))
    ca.append(b.add_icon_v3("a_grid", "fs_ed_str_cryoem_holey_carbon_grid", (47.5, 26), 15, name="Holey carbon grid"))
    ca.append(b.add_icon_v3("a_tem", "fs_ed_bph2_cryo_et_direct_detector", (69.5, 26), 15, name="Direct electron detector"))
    ca.append(b.add_conn("a_c1", "a_tube", "east", "a_blot", "west", "transport"))
    ca.append(b.add_conn("a_c2", "a_blot", "east", "a_grid", "west", "transport"))
    ca.append(b.add_conn("a_c3", "a_grid", "east", "a_tem", "west", "activation"))
    ca.append(b.add_label("a_l1", "Complex", (14.25, 48.0), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l2", "Blot & freeze", (33.0, 48.0), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l3", "Holey grid", (55.0, 48.0), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l4", "Cryo-TEM", (77.0, 48.0), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_s1", "1.5 mg/mL", (14.25, 55.5), 7.0, ink="#475569", align="center"))
    ca.append(b.add_label("a_s2", "Vitreous ice", (33.0, 55.5), 7.0, ink="#475569", align="center"))
    ca.append(b.add_label("a_s3", "Au/C foil", (55.0, 55.5), 7.0, ink="#475569", align="center"))
    ca.append(b.add_label("a_s4", "DED movies", (77.0, 55.5), 7.0, ink="#475569", align="center"))
    b.add_panel("panel_a", "a", (4, 4, 85, 62), ca, lyr, "Panel a: Vitrification & cryo-TEM")

    # Panel b: (94, 4, 85, 62) — Motion correction, CTF, 2D classes & 3D ab-initio
    cb: List[str] = []
    cb.append(b.add_label("b_title", "CTF, 2D averaging & 3D classification", (101.5, 9.0), 8.0, bold=True))
    cb.append(b.add_rect("b_card", (96, 13), 81, 49, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.8, name="Processing card"))
    cb.append(b.add_label("b_sub", "Patch motion correction → 420,000 picked particles", (136.5, 18.2), 7.0, ink="#475569", align="center"))
    cb.append(b.add_icon_v3("b_ctf", "fs_ed_str_cryo_em_ctf_thons_rings", (102, 25), 17, name="CTF Thon rings"))
    cb.append(b.add_icon_v3("b_2d", "fs_ed_str_cryoem_2d_class_averages", (128, 25), 17, name="2D class averages"))
    cb.append(b.add_icon_v3("b_3d", "fs_ed_str_heterogeneous_2d_classes", (154, 25), 17, name="3D heterogeneous classes"))
    cb.append(b.add_conn("b_c1", "b_ctf", "east", "b_2d", "west", "activation"))
    cb.append(b.add_conn("b_c2", "b_2d", "east", "b_3d", "west", "activation"))
    cb.append(b.add_label("b_l1", "CTF fitting", (110.5, 48.0), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l2", "2D classes", (136.5, 48.0), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l3", "3D ab-initio", (162.5, 48.0), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_s1", "0.8–2.2 µm", (110.5, 55.5), 7.0, ink="#475569", align="center"))
    cb.append(b.add_label("b_s2", "Multi-views", (136.5, 55.5), 7.0, ink="#475569", align="center"))
    cb.append(b.add_label("b_s3", "3 states", (162.5, 55.5), 7.0, ink="#475569", align="center"))
    b.add_panel("panel_b", "b", (94, 4, 85, 62), cb, lyr, "Panel b: Processing & 3D classification")

    # Panel c: (4, 71, 85, 63) — Density map refinement & FSC 0.143 curve
    cc: List[str] = []
    cc.append(b.add_label("c_title", "Map refinement & FSC 0.143 resolution", (11.5, 76.0), 8.0, bold=True))
    cc.append(b.add_rect("c_map_card", (6, 80), 33, 50, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.8, name="Density maps card"))
    cc.append(b.add_icon_v3("c_map", "fs_ed_str_cryoem_3d_coulomb_density", (8.5, 84), 13.5, name="3D Coulomb density map"))
    cc.append(b.add_icon_v3("c_loc", "fs_ed_str_local_resolution_density_map", (23.5, 84), 13.5, name="Local resolution map"))
    cc.append(b.add_label("c_ml1", "3D map", (15.25, 103.5), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_ml2", "Local res.", (30.25, 103.5), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_mstat", "Core: 2.1–2.9 Å", (22.5, 113.0), 7.0, ink="#475569", align="center"))
    cc.append(b.add_label("c_msym", "C2 · B = −58 Å²", (22.5, 121.0), 7.0, ink="#475569", align="center"))

    # Gold-standard FSC plot: x in [48, 84] (w=36), y in [83, 115] (h=32)
    px0, py0, pw, ph = 48.0, 83.0, 36.0, 32.0
    cc.append(b.add_line("c_yaxis", (px0, py0), (px0, py0 + ph), stroke="#233044", stroke_pt=0.75, name="FSC Y axis"))
    cc.append(b.add_line("c_xaxis", (px0, py0 + ph), (px0 + pw, py0 + ph), stroke="#233044", stroke_pt=0.75, name="FSC X axis"))
    # Dashed 0.143 threshold line (y = py0 + ph * (1 - 0.143) = 110.424)
    y_143 = py0 + ph * (1.0 - 0.143)
    x_23 = px0 + pw * (0.435 / 0.5)  # 1/2.3 Å = 0.435 Å^-1
    cc.append(b.add_line("c_fsc_thr", (px0, y_143), (px0 + pw, y_143), stroke="#B91C1C", stroke_pt=0.65, stroke_dash="dashed", name="FSC 0.143 threshold"))
    cc.append(b.add_line("c_fsc_drop", (x_23, y_143), (x_23, py0 + ph), stroke="#B91C1C", stroke_pt=0.6, stroke_dash="dashed", name="2.3 A resolution drop"))

    # FSC curve points (spatial freq 0..0.5 Å^-1 -> FSC 1.0..0.03)
    fsc_data = [
        (0.00, 1.00),
        (0.15, 0.99),
        (0.28, 0.93),
        (0.36, 0.72),
        (0.41, 0.36),
        (0.435, 0.143),
        (0.47, 0.04),
        (0.50, 0.02),
    ]
    fsc_pts = [(px0 + pw * (f / 0.5), py0 + ph * (1.0 - v)) for f, v in fsc_data]
    cc.extend(b.add_polyline("c_fsc", fsc_pts, stroke="#47A3B8", stroke_pt=1.15, marker_indices=(5,), marker_diam=2.0))
    cc.append(b.add_label("c_yl1", "1.0", (46.2, 85.0), 7.0, align="right"))
    cc.append(b.add_label("c_yl0", "0.0", (46.2, 115.5), 7.0, align="right"))
    cc.append(b.add_label("c_yname", "FSC", (46.2, 100.0), 7.0, bold=True, align="right"))
    cc.append(b.add_label("c_xl0", "0", (48.0, 121.0), 7.0, align="center"))
    cc.append(b.add_label("c_xlm", "0.25", (66.0, 121.0), 7.0, align="center"))
    cc.append(b.add_label("c_xl1", "0.5", (84.0, 121.0), 7.0, align="center"))
    cc.append(b.add_label("c_xname", "Spatial freq. (Å⁻¹)", (66.0, 128.5), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_call", "2.3 Å", (67.0, 104.5), 7.0, bold=True, ink="#B91C1C", align="center"))
    cc.append(b.add_label("c_thr_lbl", "0.143", (57.0, 108.5), 7.0, ink="#B91C1C", align="center"))
    b.add_panel("panel_c", "c", (4, 71, 85, 63), cc, lyr, "Panel c: Density map & FSC")

    # Panel d: (94, 71, 85, 63) — Atomic model, conformer landscape & ligand fit
    cd: List[str] = []
    cd.append(b.add_label("d_title", "Atomic model, conformers & ligand fit", (101.5, 76.0), 8.0, bold=True))
    cd.append(b.add_rect("d_card", (96, 80), 81, 50, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.8, name="Atomic model card"))
    cd.append(b.add_icon_v3("d_fit", "fs_ed_str_electron_density_mesh_fit", (102, 86), 17, name="Density mesh atomic fit"))
    cd.append(b.add_icon_v3("d_conf", "fs_ed_str_multi_state_conformer_design", (128, 86), 17, name="Conformational state landscape"))
    cd.append(b.add_icon_v3("d_lig", "fs_ed_str_helix_ligand_pocket", (154, 86), 17, name="Active-site ligand pocket"))
    cd.append(b.add_conn("d_c1", "d_fit", "east", "d_conf", "west", "activation"))
    cd.append(b.add_conn("d_c2", "d_conf", "east", "d_lig", "west", "activation"))
    cd.append(b.add_label("d_l1", "Model fit", (110.5, 109.0), 7.0, bold=True, align="center"))
    cd.append(b.add_label("d_l2", "Conformers", (136.5, 109.0), 7.0, bold=True, align="center"))
    cd.append(b.add_label("d_l3", "Ligand pocket", (162.5, 109.0), 7.0, bold=True, align="center"))
    cd.append(b.add_label("d_s1", "CC = 0.88", (110.5, 116.5), 7.0, ink="#475569", align="center"))
    cd.append(b.add_label("d_s2", "Open / closed", (136.5, 116.5), 7.0, ink="#475569", align="center"))
    cd.append(b.add_label("d_s3", "H-bond + Mg²⁺", (162.5, 116.5), 7.0, ink="#475569", align="center"))
    cd.append(b.add_label("d_qc", "Ramachandran favored 98.4% · Clashscore 1.9 · Q-score 0.76", (136.5, 125.5), 7.0, ink="#233044", align="center"))
    b.add_panel("panel_d", "d", (94, 71, 85, 63), cd, lyr, "Panel d: Atomic model & ligand fit")

    caption = (
        "Single-particle cryo-EM pipeline from vitrified macromolecular complex to validated atomic model. "
        "(a) Purified protein complex (1.5 mg/mL) is blotted and plunge-frozen in vitreous ice on a holey gold/carbon grid "
        "for 300 kV cryo-TEM movie acquisition (50 e-/A^2 across 40 frames). "
        "(b) Patch motion correction, contrast transfer function (CTF) Thon-ring estimation (0.8-2.2 um defocus), "
        "2D class averaging, and 3D ab-initio heterogeneous classification separate three discrete conformational states. "
        "(c) Non-uniform 3D Coulomb potential density map refinement and local-resolution mapping (2.1-2.9 A core) "
        "reach 2.3 A global resolution at the gold-standard Fourier shell correlation (FSC) 0.143 cutoff. "
        "(d) Real-space atomic model fitting (CC_mask = 0.88), multi-state conformer landscape analysis, and active-site "
        "ligand-pocket refinement achieve 98.4% Ramachandran-favored geometry and Clashscore 1.9."
    )
    meta_extra = {"mode": "workflow", "style": "editorial", "caption": caption}
    return b.build(), meta_extra


# =============================================================================
# Figure 2: Targeted Protein Degradation (Cell 2-col, 174 mm)
# =============================================================================
def build_fig_02_degrader(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    doc_id = "v3_drug_targeted_protein_degrader"
    title = "Targeted protein degradation via cooperative ternary complex & 26S proteolysis"
    b = V3Builder(
        cat,
        doc_id,
        title,
        preset="cell-2col",
        height_mm=138,
        palette="cell-vibrant",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Targeted Protein Degradation")

    # Panel A: (4, 4, 80.5, 62) — Cooperative ternary complex & hook effect
    ca: List[str] = []
    ca.append(b.add_label("a_title", "Ternary assembly & hook effect", (12.5, 9.0), 8.0, bold=True))
    ca.append(b.add_rect("a_card", (6, 13), 76.5, 49, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.8, name="Ternary assembly card"))
    ca.append(b.add_icon_v3("a_protac", "fs_ed_str_crbn_recruiting_protac", (9, 16), 13.5, name="Heterobifunctional Degrader"))
    ca.append(b.add_icon_v3("a_glue", "fs_ed_str_molecular_glue_degrader", (9, 40), 13.5, name="Molecular glue degrader"))
    ca.append(b.add_icon_v3("a_tern", "fs_ed_str_protac_ternary_complex", (35, 27), 16, name="E3-degrader-POI ternary complex"))
    ca.append(b.add_icon_v3("a_hook", "fs_ed_str_hook_effect_bell_curve", (63, 27), 16, name="Hook-effect stoichiometry"))
    ca.append(b.add_conn("a_c1", "a_protac", "east", "a_tern", "west", "activation", "curve", bend_mm=-2.0))
    ca.append(b.add_conn("a_c2", "a_glue", "east", "a_tern", "west", "activation", "curve", bend_mm=2.0))
    ca.append(b.add_conn("a_c3", "a_tern", "east", "a_hook", "west", "activation"))
    ca.append(b.add_label("a_l1", "Bifunctional", (15.75, 34.5), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l2", "Mol. glue", (15.75, 58.2), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l3", "E3–Degrader–POI", (43.0, 48.5), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l3b", "CRBN / VHL · α > 1", (43.0, 55.5), 7.0, ink="#475569", align="center"))
    ca.append(b.add_label("a_l4", "Hook zone", (71.0, 48.5), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l4b", "Bell curve", (71.0, 55.5), 7.0, ink="#475569", align="center"))
    b.add_panel("panel_a", "A", (4, 4, 80.5, 62), ca, lyr, "Panel A: Cooperative ternary complex")

    # Panel B: (89.5, 4, 80.5, 62) — E2-mediated K48 polyubiquitination
    cb: List[str] = []
    cb.append(b.add_label("b_title", "E2-mediated K48 polyubiquitination", (98.0, 9.0), 8.0, bold=True))
    cb.append(b.add_rect("b_card", (91.5, 13), 76.5, 49, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.8, name="Ubiquitination card"))
    cb.append(b.add_label("b_sub", "Cullin-RING scaffold aligns E2~Ub to POI surface Lys", (129.75, 18.2), 7.0, ink="#475569", align="center"))
    cb.append(b.add_icon_v3("b_crl", "fs_ed_str_cullin_ring_e3_ligase", (96, 25), 16, name="CRL4/CRL2 E3 ligase"))
    cb.append(b.add_icon_v3("b_e2", "fs_ed_sig_e1_e2_e3_ub_cascade", (122, 25), 16, name="E1-E2-E3 Ub relay"))
    cb.append(b.add_icon_v3("b_k48", "fs_ed_str_protac_polyubiquitination", (148, 25), 16, name="K48 polyubiquitinated POI"))
    cb.append(b.add_conn("b_c1", "b_crl", "east", "b_e2", "west", "activation"))
    cb.append(b.add_conn("b_c2", "b_e2", "east", "b_k48", "west", "activation"))
    cb.append(b.add_label("b_l1", "CRL E3", (104.0, 47.0), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l2", "E2~Ub transfer", (130.0, 47.0), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l3", "K48-Ubₙ–POI", (156.0, 47.0), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_s1", "NEDD8+", (104.0, 54.5), 7.0, ink="#475569", align="center"))
    cb.append(b.add_label("b_s2", "Surface Lys", (130.0, 54.5), 7.0, ink="#475569", align="center"))
    cb.append(b.add_label("b_s3", "n ≥ 4 chain", (156.0, 54.5), 7.0, ink="#475569", align="center"))
    b.add_panel("panel_b", "B", (89.5, 4, 80.5, 62), cb, lyr, "Panel B: E2-mediated K48 ubiquitination")

    # Panel C: (4, 71, 80.5, 63) — 26S proteasome proteolysis & catalytic recycling
    cc: List[str] = []
    cc.append(b.add_label("c_title", "26S proteolysis & degrader recycling", (12.5, 76.0), 8.0, bold=True))
    cc.append(b.add_rect("c_card", (6, 80), 76.5, 50, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.8, name="Proteasome card"))
    cc.append(b.add_label("c_l1", "Ubₙ–POI", (17.0, 85.0), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_l2", "19S / 20S", (44.0, 85.0), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_l3", "Peptides", (71.0, 85.0), 7.0, bold=True, align="center"))
    cc.append(b.add_icon_v3("c_ub", "fs_ed_ubiquitin_chain", (10, 87.5), 14, name="K48-polyUb POI"))
    cc.append(b.add_icon_v3("c_prot", "fs_ed_org_pld_proteasome_26s", (36, 86.5), 16, name="26S proteasome"))
    cc.append(b.add_icon_v3("c_pep", "fs_ed_str_proteasome_20s_core", (64, 87.5), 14, name="Peptide cleavage"))
    cc.append(b.add_icon_v3("c_rec", "fs_ed_small_molecule", (38.5, 112.0), 11, name="Recycled degrader"))
    cc.append(b.add_conn("c_c1", "c_ub", "east", "c_prot", "west", "transport"))
    cc.append(b.add_conn("c_c2", "c_prot", "east", "c_pep", "west", "activation"))
    cc.append(b.add_conn("c_c3", "c_prot", "south", "c_rec", "north", "transport", stroke="#006B5E"))
    cc.append(b.add_conn("c_c4", "c_rec", "west", "c_ub", "south", "transport", "curve", stroke="#006B5E", bend_mm=-7.5))
    cc.append(b.add_label("c_l3b", "ATP unfold", (71.0, 108.5), 7.0, ink="#475569", align="center"))
    cc.append(b.add_label("c_l4", "Catalytic recycling", (44.0, 127.5), 7.0, bold=True, ink="#006B5E", align="center"))
    b.add_panel("panel_c", "C", (4, 71, 80.5, 63), cc, lyr, "Panel C: 26S proteasome & recycling")

    # Panel D: (89.5, 71, 80.5, 63) — Event-driven degradation vs occupancy inhibition
    cd: List[str] = []
    cd.append(b.add_label("d_title", "Event-driven vs occupancy kinetics", (98.0, 76.0), 8.0, bold=True))
    # Clean header legend strictly above plot area (zero curve intersection)
    cd.append(b.add_label("d_leg1", "Degrader (DC₅₀ 2.4 nM)", (93.0, 82.8), 7.0, bold=True, ink="#0066A1", align="left"))
    cd.append(b.add_label("d_leg2", "Inhibitor (IC₅₀ 85 nM)", (167.5, 82.8), 7.0, bold=True, ink="#B84A00", align="right"))
    px0, py0, pw, ph = 104.0, 87.0, 62.0, 29.0
    cd.append(b.add_line("d_yaxis", (px0, py0), (px0, py0 + ph), stroke="#172033", stroke_pt=0.75, name="Y axis"))
    cd.append(b.add_line("d_xaxis", (px0, py0 + ph), (px0 + pw, py0 + ph), stroke="#172033", stroke_pt=0.75, name="X axis"))
    # 50% threshold line
    y_50 = py0 + ph * 0.5
    cd.append(b.add_line("d_mid", (px0, y_50), (px0 + pw, y_50), stroke="#94A3B8", stroke_pt=0.55, stroke_dash="dashed", name="50% reference"))

    # X is log10(nM) from -1 (0.1 nM) to 4 (10 uM), span = 5 log units
    def _pt(log_nm: float, pct: float) -> Tuple[float, float]:
        return (px0 + pw * ((log_nm + 1.0) / 5.0), py0 + ph * (1.0 - pct / 100.0))

    # Event-driven degrader: DC50 = 2.4 nM (log=0.38), Dmax = 94% (6% residual), mild hook upturn at 10 uM
    deg_pts = [_pt(x, y) for x, y in [(-1.0, 99), (-0.3, 92), (0.38, 50), (1.0, 14), (2.0, 6), (3.0, 8), (4.0, 26)]]
    cd.extend(b.add_polyline("d_deg", deg_pts, stroke="#0066A1", stroke_pt=1.2, marker_indices=(2, 4, 6), marker_diam=1.8))

    # Occupancy inhibitor: IC50 = 85 nM (log=1.93), hyperbolic saturation
    inh_pts = [_pt(x, y) for x, y in [(-1.0, 100), (0.0, 98), (1.0, 88), (1.93, 50), (2.8, 18), (4.0, 7)]]
    cd.extend(b.add_polyline("d_inh", inh_pts, stroke="#B84A00", stroke_pt=1.15, stroke_dash="dashed", marker_indices=(3, 5), marker_diam=1.7))

    cd.append(b.add_label("d_yl100", "100", (102.0, 89.0), 7.0, align="right"))
    cd.append(b.add_label("d_yl50", "50", (102.0, 102.5), 7.0, align="right"))
    cd.append(b.add_label("d_yl0", "0", (102.0, 117.0), 7.0, align="right"))
    cd.append(b.add_label("d_yname", "POI (%)", (94.0, 96.0), 7.0, bold=True, align="center"))
    cd.append(b.add_label("d_xl0", "0.1", (104.0, 122.0), 7.0, align="center"))
    cd.append(b.add_label("d_xl1", "10", (128.8, 122.0), 7.0, align="center"))
    cd.append(b.add_label("d_xl2", "10³", (153.6, 122.0), 7.0, align="center"))
    cd.append(b.add_label("d_xname", "[Compound] (nM)", (135.0, 129.5), 7.0, bold=True, align="center"))
    # Clean callout in open cavity between degrader and inhibitor curves
    cd.append(b.add_label("d_dmax", "Dₘₐₓ 94%", (113.5, 113.2), 7.0, bold=True, ink="#0066A1", align="center"))
    b.add_panel("panel_d", "D", (89.5, 71, 80.5, 63), cd, lyr, "Panel D: Event-driven vs occupancy kinetics")

    caption = (
        "Mechanism and quantitative pharmacology of targeted protein degradation by heterobifunctional degraders and molecular glues. "
        "(A) Cooperative ternary complex assembly (E3 ligase CRBN/VHL, heterobifunctional degrader or molecular glue, and protein of interest [POI]; cooperativity alpha > 1) "
        "exhibits classic bell-shaped hook-effect stoichiometry at saturating binary concentrations. "
        "(B) NEDD8-activated Cullin-RING E3 ligase (CRL) positions E2~Ub thioester for processive K48-linked polyubiquitination (n >= 4) on exposed POI surface lysines. "
        "(C) The 26S proteasome recognizes K48-Ub_n chains, drives ATP-dependent unfolding and 20S core peptide proteolysis, and releases the intact degrader for catalytic recycling. "
        "(D) Event-driven degradation achieves sub-stoichiometric potency (DC50 = 2.4 nM, Dmax = 94%, with mild high-dose hook upturn) compared with occupancy-driven inhibition (IC50 = 85 nM)."
    )
    meta_extra = {"mode": "pathway", "style": "editorial", "caption": caption}
    return b.build(), meta_extra


# =============================================================================
# Figure 3: Quantitative DIA Proteomics & Phosphoproteomics (Science 2-col, 121 mm)
# =============================================================================
def build_fig_03_proteomics(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    doc_id = "v3_proteomics_dia_phospho_workflow"
    title = "Quantitative DIA proteomics and phosphoproteomics signaling workflow"
    # JOURNAL_SPECS["science-2col"]["widthMm"] == 121 mm (exact Science 2-column width)
    b = V3Builder(
        cat,
        doc_id,
        title,
        preset="science-2col",
        height_mm=168,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "DIA Proteomics & Phosphoproteomics")

    # Panel A: (4, 4, 113, 36.5) — Perturbed sample lysis, digestion & TiO2/IMAC enrichment
    ca: List[str] = []
    ca.append(b.add_label("a_title", "Lysis, digestion & TiO₂/IMAC enrichment", (11.0, 8.8), 7.8, bold=True))
    ca.append(b.add_rect("a_card", (6, 12), 109, 26.5, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.6, name="Sample prep card"))
    # 24-well continuous perturbation microplate (4 rows x 6 cols)
    plate_vals: List[Tuple[Optional[float], str, Optional[str]]] = []
    for r in range(4):
        for c in range(6):
            v = round(0.15 + 0.14 * c + 0.04 * r, 3)
            fill = "slot1" if v > 0.65 else ("slot5" if v > 0.35 else "slot3")
            plate_vals.append((v, "ok", fill))
    ca.append(
        b.add_microplate_v3(
            "a_plate",
            24,
            (9, 14.5),
            21,
            plate_vals,
            name="24-well perturbation plate",
            color_ramp=("#E6F2FA", "#0072B2"),
            units="Dose",
        )
    )
    ca.append(b.add_labware("a_tube", "tube", (38, 14.75), 7.5, 13.5, fraction=0.72, liquid="slot2", name="Cell/tissue lysate"))
    ca.append(b.add_icon_v3("a_dig", "fs_ed_omx_bottom_up_tryptic_digest", (55, 14.5), 14, name="Trypsin/Lys-C digestion"))
    ca.append(b.add_icon_v3("a_imac", "fs_ed_omx_imac_phospho_capture", (80, 14.5), 14, name="TiO2/IMAC phosphopeptide capture"))
    ca.append(b.add_conn("a_c1", "a_plate", "east", "a_tube", "west", "transport"))
    ca.append(b.add_conn("a_c2", "a_tube", "east", "a_dig", "west", "activation"))
    ca.append(b.add_conn("a_c3", "a_dig", "east", "a_imac", "west", "activation"))
    ca.append(b.add_label("a_l1", "24-well Perturb", (19.5, 35.0), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l2", "Lysis", (41.75, 35.0), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l3", "Trypsin/Lys-C", (62.0, 35.0), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_l4", "TiO₂ / IMAC", (87.0, 35.0), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_stat", ">18k pSites", (104.5, 22.0), 7.0, bold=True, ink="#0072B2", align="center"))
    ca.append(b.add_label("a_pur", "95% enrich", (104.5, 28.5), 7.0, ink="#475569", align="center"))
    b.add_panel("panel_a", "A", (4, 4, 113, 36.5), ca, lyr, "Panel A: Lysis & phospho-enrichment")

    # Panel B: (4, 44.5, 113, 36.5) — Nano-LC, ESI & wide-window DIA MS1/MS2
    cb: List[str] = []
    cb.append(b.add_label("b_title", "Nano-LC, ESI & wide-window DIA MS1/MS2", (11.0, 49.3), 7.8, bold=True))
    cb.append(b.add_rect("b_card", (6, 52.5), 109, 26.5, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.6, name="LC-MS DIA card"))
    cb.append(b.add_icon_v3("b_lc", "fs_ed_omx_lc_ms_chromatogram", (11, 55), 14, name="Nano-LC separation"))
    cb.append(b.add_icon_v3("b_esi", "fs_ed_omx_electrospray_ionization", (37, 55), 14, name="Nano-ESI ionization"))
    cb.append(b.add_icon_v3("b_ms", "fs_ed_omx_electrostatic_mass_trap", (63, 55), 14, name="High-Res Mass Analyzer"))
    cb.append(b.add_icon_v3("b_dia", "fs_ed_omx_dia_swath_windows", (89, 55), 14, name="Wide-window DIA grid"))
    cb.append(b.add_conn("b_c1", "b_lc", "east", "b_esi", "west", "transport"))
    cb.append(b.add_conn("b_c2", "b_esi", "east", "b_ms", "west", "transport"))
    cb.append(b.add_conn("b_c3", "b_ms", "east", "b_dia", "west", "activation"))
    cb.append(b.add_label("b_l1", "Nano-LC C18", (18.0, 75.5), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l2", "Nano-ESI", (44.0, 75.5), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l3", "FT-MS1 / MS2", (70.0, 75.5), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l4", "40× DIA m/z", (96.0, 75.5), 7.0, bold=True, align="center"))
    b.add_panel("panel_b", "B", (4, 44.5, 113, 36.5), cb, lyr, "Panel B: Nano-LC-ESI-DIA acquisition")

    # Panel C: (4, 85, 113, 36.5) — DL spectral deconvolution, volcano & kinase motifs
    cc: List[str] = []
    cc.append(b.add_label("c_title", "DL deconvolution, volcano & kinase motifs", (11.0, 89.8), 7.8, bold=True))
    cc.append(b.add_rect("c_card", (6, 93), 109, 26.5, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.6, name="Bioinformatics card"))
    cc.append(b.add_icon_v3("c_dl", "fs_ed_omx_deep_residual_mlp", (15, 95.5), 14, name="DL spectral library"))
    cc.append(b.add_icon_v3("c_volc", "fs_ed_volcano_motif", (52, 95.5), 14, name="Differential phosphosite volcano"))
    cc.append(b.add_icon_v3("c_kin", "fs_ed_omx_kinase_substrate_network", (89, 95.5), 14, name="Kinase-substrate motif inference"))
    cc.append(b.add_conn("c_c1", "c_dl", "east", "c_volc", "west", "activation"))
    cc.append(b.add_conn("c_c2", "c_volc", "east", "c_kin", "west", "activation"))
    cc.append(b.add_label("c_l1", "DL Library-Free", (22.0, 116.0), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_l2", "Volcano (FDR<1%)", (59.0, 116.0), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_l3", "Kinase Motifs", (96.0, 116.0), 7.0, bold=True, align="center"))
    b.add_panel("panel_c", "C", (4, 85, 113, 36.5), cc, lyr, "Panel C: Spectral deconvolution & motifs")

    # Panel D: (4, 125.5, 113, 38.5) — Temporal signaling pathway kinetics across doses
    cd: List[str] = []
    cd.append(b.add_label("d_title", "Temporal phosphosignaling across doses", (11.0, 130.3), 7.8, bold=True))
    px0, py0, pw, ph = 20.0, 134.5, 62.0, 19.0
    cd.append(b.add_line("d_yaxis", (px0, py0), (px0, py0 + ph), stroke="#111827", stroke_pt=0.75, name="Y axis"))
    cd.append(b.add_line("d_xaxis", (px0, py0 + ph), (px0 + pw, py0 + ph), stroke="#111827", stroke_pt=0.75, name="X axis"))

    # Y: log2 FC from -2 to +3 (span = 5), X: time 0..60 min
    def _dpt(t_min: float, fc: float) -> Tuple[float, float]:
        return (px0 + pw * (t_min / 60.0), py0 + ph * (1.0 - (fc + 2.0) / 5.0))

    y_zero = _dpt(0.0, 0.0)[1]
    cd.append(b.add_line("d_zero", (px0, y_zero), (px0 + pw, y_zero), stroke="#94A3B8", stroke_pt=0.5, stroke_dash="dashed", name="Baseline 0"))

    veh_pts = [_dpt(t, y) for t, y in [(0, 0.0), (5, 1.9), (15, 2.5), (30, 2.2), (60, 1.7)]]
    low_pts = [_dpt(t, y) for t, y in [(0, 0.0), (5, 0.8), (15, 0.4), (30, 0.1), (60, -0.3)]]
    hi_pts = [_dpt(t, y) for t, y in [(0, 0.0), (5, -0.6), (15, -1.4), (30, -1.7), (60, -1.6)]]

    cd.extend(b.add_polyline("d_veh", veh_pts, stroke="#006B4F", stroke_pt=1.1, marker_indices=(1, 2, 3, 4), marker_diam=1.5))
    cd.extend(b.add_polyline("d_low", low_pts, stroke="#0072B2", stroke_pt=1.1, marker_indices=(1, 2, 3, 4), marker_diam=1.5))
    cd.extend(b.add_polyline("d_hi", hi_pts, stroke="#A84300", stroke_pt=1.1, marker_indices=(1, 2, 3, 4), marker_diam=1.5))

    cd.append(b.add_label("d_ylp", "+3", (18.0, 136.5), 7.0, align="right"))
    cd.append(b.add_label("d_yl0", "0", (18.0, y_zero + 1.2), 7.0, align="right"))
    cd.append(b.add_label("d_ylm", "−2", (18.0, 154.0), 7.0, align="right"))
    cd.append(b.add_label("d_yname", "log₂ FC", (10.5, 144.5), 7.0, bold=True, align="center"))
    cd.append(b.add_label("d_xt0", "0", (20.0, 158.0), 7.0, align="center"))
    cd.append(b.add_label("d_xt15", "15", (35.5, 158.0), 7.0, align="center"))
    cd.append(b.add_label("d_xt30", "30", (51.0, 158.0), 7.0, align="center"))
    cd.append(b.add_label("d_xt60", "60", (82.0, 158.0), 7.0, align="center"))
    cd.append(b.add_label("d_xname", "Time post-dose (min)", (51.0, 162.5), 7.0, bold=True, align="center"))

    # Right-side clean legend box (x=86..114)
    cd.append(b.add_rect("d_lbox", (86, 134.5), 28.5, 25.5, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.4, name="Dose legend box"))
    cd.append(b.add_label("d_lhdr", "pERK1/2 (T202)", (100.25, 139.2), 7.0, bold=True, align="center"))
    cd.append(b.add_label("d_lg1", "Vehicle (DMSO)", (88.0, 145.5), 7.0, bold=True, ink="#006B4F"))
    cd.append(b.add_label("d_lg2", "Low (10 nM)", (88.0, 151.5), 7.0, bold=True, ink="#0072B2"))
    cd.append(b.add_label("d_lg3", "High (100 nM)", (88.0, 157.5), 7.0, bold=True, ink="#A84300"))
    b.add_panel("panel_d", "D", (4, 125.5, 113, 38.5), cd, lyr, "Panel D: Temporal signaling kinetics")

    caption = (
        "Quantitative data-independent acquisition (DIA) proteomics and phosphoproteomics workflow for dynamic signaling reconstruction. "
        "(A) Perturbed cells across a 24-well dose matrix undergo lysis, Trypsin/Lys-C proteolysis, and TiO2/Fe3+-IMAC phosphopeptide enrichment (>18,000 localized phosphosites, 95% specificity). "
        "(B) Enriched peptides are separated by nano-LC C18 chromatography, ionized via nano-ESI, and analyzed by a high-resolution FT-MS analyzer (MS1/MS2) across 40 contiguous wide-window DIA m/z isolation windows. "
        "(C) Deep-learning library-free spectral deconvolution quantifies differential phosphosites (volcano FDR < 1%) and infers upstream kinase-substrate motif activity. "
        "(D) Reconstructed temporal pERK1/2 (Thr202) phosphorylation trajectories (0-60 min, log2 fold change) resolve dose-dependent pathway suppression across vehicle, 10 nM, and 100 nM treatments."
    )
    meta_extra = {"mode": "workflow", "style": "editorial", "caption": caption}
    return b.build(), meta_extra


# =============================================================================
# Figure 4: GPCR Allosteric Modulation & Biased Agonism (Nature 2-col, 183 mm)
# =============================================================================
def build_fig_04_gpcr(cat: Dict[str, Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    doc_id = "v3_drug_gpcr_biased_signaling"
    title = "GPCR allosteric modulation, biased effector coupling and therapeutic selectivity"
    b = V3Builder(
        cat,
        doc_id,
        title,
        preset="nature-2col",
        height_mm=138,
        palette="nature-pastel",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "GPCR Biased Signaling")

    # Panel a: (4, 4, 85, 62) — Orthosteric vs allosteric 7TM GPCR in parametric_membrane
    ca: List[str] = []
    ca.append(b.add_label("a_title", "Orthosteric & allosteric 7TM pockets", (11.5, 9.0), 8.0, bold=True))
    ca.append(b.add_rect("a_card", (6, 13), 81, 49, fill="#F8FAFC", stroke="#CBD5E1", radius_mm=1.8, name="Membrane pocket card"))
    ca.append(b.add_icon_v3("a_pam", "fs_ed_sig_allosteric_pam_mod", (19.6, 15.0), 11.5, name="Orthosteric + PAM"))
    ca.append(b.add_icon_v3("a_nam", "fs_ed_sig_allosteric_nam_mod", (61.9, 15.0), 11.5, name="Allosteric NAM"))
    # Docked 7TM GPCRs with verified membrane_mid port (US-Gov-PD, 128x128), aligned to t=0.21 & t=0.79 on membrane (x=10..83)
    ca.append(b.add_icon_v3("a_gpcr_l", "niaid_651", (19.1, 34.0), 12.5, name="7TM GPCR (PAM-bound)", require_membrane_mid=True))
    ca.append(b.add_icon_v3("a_gpcr_r", "niaid_651", (61.4, 34.0), 12.5, name="7TM GPCR (NAM-bound)", require_membrane_mid=True))
    ca.append(
        b.add_membrane(
            "a_mem",
            (10, 41),
            73,
            -2.0,
            layer_id=None,
            name="Plasma Membrane Bilayer",
            docks=[
                {"gapMm": 11.5, "iconId": "a_gpcr_l", "side": "left", "t": 0.21},
                {"gapMm": 11.5, "iconId": "a_gpcr_r", "side": "left", "t": 0.79},
            ],
            head="slot1",
            tail="slot5",
            thickness_mm=3.4,
            head_radius_mm=0.5,
            spacing_mm=1.3,
        )
    )
    ca.append(b.add_conn("a_c1", "a_pam", "south", "a_gpcr_l", "north", "stimulation", stroke="#0072B2"))
    ca.append(b.add_conn("a_c2", "a_nam", "south", "a_gpcr_r", "north", "inhibition", stroke="#B84A00"))
    ca.append(b.add_label("a_ext", "Extracellular", (46.5, 22.0), 7.0, italic=True, ink="#475569", align="center"))
    ca.append(b.add_label("a_cyt", "Cytosol", (46.5, 50.5), 7.0, italic=True, ink="#475569", align="center"))
    ca.append(b.add_label("a_ll", "Orthosteric + PAM", (25.35, 58.0), 7.0, bold=True, align="center"))
    ca.append(b.add_label("a_lr", "Allosteric NAM", (67.65, 58.0), 7.0, bold=True, align="center"))
    b.add_panel("panel_a", "a", (4, 4, 85, 62), ca, lyr, "Panel a: Orthosteric vs allosteric 7TM GPCR")

    # Panel b: (94, 4, 85, 62) — G-protein coupling vs GRK / beta-arrestin recruitment
    cb: List[str] = []
    cb.append(b.add_label("b_title", "G-protein coupling vs β-arrestin bias", (101.5, 9.0), 8.0, bold=True))
    cb.append(b.add_rect("b_top_band", (123, 13.5), 54, 22, fill="#F8FAFC", stroke="#0072B2", stroke_pt=0.65, radius_mm=1.5, name="G-protein arm"))
    cb.append(b.add_rect("b_bot_band", (123, 39.5), 54, 22, fill="#F8FAFC", stroke="#B84A00", stroke_pt=0.65, radius_mm=1.5, name="Arrestin arm"))
    cb.append(b.add_icon_v3("b_gpcr", "fs_ed_sig_gpcr_allosteric_site", (98, 29.5), 16, name="Active GPCR conformation"))
    cb.append(b.add_icon_v3("b_gs", "fs_ed_sig_gpcr_gs_heterotrimer", (127, 15.5), 13.5, name="Gs/Gi heterotrimer"))
    cb.append(b.add_icon_v3("b_gq", "fs_ed_sig_gpcr_gq_coupled", (156, 15.5), 13.5, name="Gq heterotrimer"))
    cb.append(b.add_icon_v3("b_grk", "fs_ed_sig_gpcr_grk_phosphorylation", (127, 41.5), 13.5, name="GRK C-tail phosphorylation"))
    cb.append(b.add_icon_v3("b_arr", "fs_ed_sig_gpcr_beta_arrestin", (156, 41.5), 13.5, name="Beta-arrestin recruitment"))
    cb.append(b.add_conn("b_c1", "b_gpcr", "east", "b_gs", "west", "activation", "curve", stroke="#0072B2", bend_mm=-5))
    cb.append(b.add_conn("b_c2", "b_gpcr", "east", "b_grk", "west", "activation", "curve", stroke="#B84A00", bend_mm=5))
    cb.append(b.add_conn("b_c3", "b_gs", "east", "b_gq", "west", "activation", stroke="#0072B2"))
    cb.append(b.add_conn("b_c4", "b_grk", "east", "b_arr", "west", "activation", stroke="#B84A00"))
    cb.append(b.add_label("b_lg", "Active GPCR*", (106.0, 51.0), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l1", "Gαβγ coupling", (133.75, 33.5), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l2", "Gα-GTP active", (162.75, 33.5), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l3", "GRK2/3 (P)", (133.75, 59.5), 7.0, bold=True, align="center"))
    cb.append(b.add_label("b_l4", "β-Arrestin", (162.75, 59.5), 7.0, bold=True, align="center"))
    b.add_panel("panel_b", "b", (94, 4, 85, 62), cb, lyr, "Panel b: Effector coupling bifurcation")

    # Panel c: (4, 71, 85, 63) — Divergent cAMP/Ca2+ vs ERK/endosomal cascades
    cc: List[str] = []
    cc.append(b.add_label("c_title", "cAMP/Ca²⁺ vs ERK/endosomal cascades", (11.5, 76.0), 8.0, bold=True))
    cc.append(b.add_rect("c_top", (6, 80), 81, 24, fill="#F8FAFC", stroke="#0072B2", stroke_pt=0.65, radius_mm=1.6, name="G-protein signaling band"))
    cc.append(b.add_rect("c_bot", (6, 107), 81, 24, fill="#F8FAFC", stroke="#B84A00", stroke_pt=0.65, radius_mm=1.6, name="Arrestin endosomal band"))
    # Top row: cAMP/IP3 second messengers -> PKA/Ca2+ effectors -> Therapeutic
    cc.append(b.add_icon_v3("c_ac", "fs_ed_sig_adenylyl_cyclase_camp", (10, 82), 13.5, name="Adenylyl cyclase cAMP"))
    cc.append(b.add_icon_v3("c_ca", "fs_ed_sig_calcium_gcamp_sensor", (38, 82), 13.5, name="Intracellular Ca2+ flux"))
    cc.append(b.add_rect("c_out1", (64, 83.0), 20.5, 11.5, fill="#AED2E9", stroke="#0072B2", stroke_pt=0.65, radius_mm=1.5, opacity=1.0, name="Therapeutic outcome pill"))
    cc.append(b.add_conn("c_ct1", "c_ac", "east", "c_ca", "west", "activation", stroke="#0072B2"))
    cc.append(b.add_conn("c_ct2", "c_ca", "east", "c_out1", "west", "activation", stroke="#0072B2"))
    cc.append(b.add_label("c_lt1", "cAMP / IP₃", (16.75, 101.2), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_lt2", "PKA / Ca²⁺", (44.75, 101.2), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_lo1", "Therapeutic", (74.25, 90.0), 7.0, bold=True, align="center"))
    # Bottom row: clathrin pit -> early endosome -> nuclear ERK
    cc.append(b.add_icon_v3("c_pit", "fs_ed_sig_gpcr_endocytic_pit", (10, 109), 13.5, name="Clathrin endocytic pit"))
    cc.append(b.add_icon_v3("c_endo", "fs_ed_early_endosome", (38, 109), 13.5, name="Early signaling endosome"))
    cc.append(b.add_icon_v3("c_erk", "fs_ed_sig_erk_nuclear_import", (66, 109), 13.5, name="ERK1/2 nuclear import"))
    cc.append(b.add_conn("c_cb1", "c_pit", "east", "c_endo", "west", "transport", stroke="#B84A00"))
    cc.append(b.add_conn("c_cb2", "c_endo", "east", "c_erk", "west", "activation", stroke="#B84A00"))
    cc.append(b.add_label("c_lb1", "Internalize", (16.75, 128.2), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_lb2", "Endosome", (44.75, 128.2), 7.0, bold=True, align="center"))
    cc.append(b.add_label("c_lb3", "pERK1/2", (72.75, 128.2), 7.0, bold=True, align="center"))
    b.add_panel("panel_c", "c", (4, 71, 85, 63), cc, lyr, "Panel c: Divergent downstream cascades")

    # Panel d: (94, 71, 85, 63) — Biased efficacy profile & therapeutic window
    cd: List[str] = []
    cd.append(b.add_label("d_title", "Biased efficacy & therapeutic window", (101.5, 76.0), 8.0, bold=True))
    cd.append(b.add_icon_v3("d_bias_ic", "fs_ed_sig_gpcr_biased_agonism", (97, 86), 13, name="Biased agonism schema"))
    cd.append(b.add_label("d_bias_lbl", "ΔΔlog(τ/Kₐ)", (103.5, 105.0), 7.0, bold=True, align="center"))
    cd.append(b.add_label("d_bias_val", "+1.8 (63×)", (103.5, 112.5), 7.0, bold=True, ink="#0072B2", align="center"))

    # Clean header legend strictly above plot area (zero window/curve overlap)
    cd.append(b.add_label("d_leg_g", "G-protein (EC₅₀ 4 nM)", (119.5, 82.4), 7.0, bold=True, ink="#0072B2", align="left"))
    cd.append(b.add_label("d_leg_a", "β-Arrestin (Eₘₐₓ 24%)", (175.0, 82.4), 7.0, bold=True, ink="#B84A00", align="right"))

    # Dose-response efficacy plot: x in [120, 174] (w=54), y in [86, 116] (h=30)
    px0, py0, pw, ph = 120.0, 86.0, 54.0, 30.0
    # Shaded therapeutic window between EC50_G (log=0.6) and adverse onset (log=2.4)
    wx1 = px0 + pw * ((0.6 + 1.0) / 5.0)
    wx2 = px0 + pw * ((2.4 + 1.0) / 5.0)
    cd.append(b.add_rect("d_win", (wx1, py0), wx2 - wx1, ph, fill="#AED2E9", stroke=None, radius_mm=0.0, opacity=1.0, name="Therapeutic window"))
    cd.append(b.add_line("d_yaxis", (px0, py0), (px0, py0 + ph), stroke="#233044", stroke_pt=0.75, name="Y axis"))
    cd.append(b.add_line("d_xaxis", (px0, py0 + ph), (px0 + pw, py0 + ph), stroke="#233044", stroke_pt=0.75, name="X axis"))

    def _gpt(log_nm: float, eff: float) -> Tuple[float, float]:
        return (px0 + pw * ((log_nm + 1.0) / 5.0), py0 + ph * (1.0 - eff / 100.0))

    # G-protein therapeutic curve: EC50 = 4 nM (log=0.6), Emax = 95%
    g_pts = [_gpt(x, y) for x, y in [(-1.0, 2), (0.0, 19), (0.6, 50), (1.3, 84), (2.2, 94), (3.5, 95), (4.0, 95)]]
    cd.extend(b.add_polyline("d_g", g_pts, stroke="#0072B2", stroke_pt=1.25, marker_indices=(2, 4, 6), marker_diam=1.8))

    # Adverse beta-arrestin pathway: right-shifted & partial Emax = 24%
    arr_pts = [_gpt(x, y) for x, y in [(-1.0, 1), (0.5, 2), (1.5, 5), (2.4, 12), (3.2, 20), (4.0, 24)]]
    cd.extend(b.add_polyline("d_arr", arr_pts, stroke="#B84A00", stroke_pt=1.15, stroke_dash="dashed", marker_indices=(3, 5), marker_diam=1.7))

    cd.append(b.add_label("d_yl100", "100", (118.2, 88.0), 7.0, align="right"))
    cd.append(b.add_label("d_yl50", "50", (118.2, 102.0), 7.0, align="right"))
    cd.append(b.add_label("d_yl0", "0", (118.2, 117.0), 7.0, align="right"))
    cd.append(b.add_label("d_xl0", "0.1", (120.0, 122.0), 7.0, align="center"))
    cd.append(b.add_label("d_xl1", "10", (141.6, 122.0), 7.0, align="center"))
    cd.append(b.add_label("d_xl2", "10³", (163.2, 122.0), 7.0, align="center"))
    cd.append(b.add_label("d_xname", "[Biased Agonist] (nM)", (147.0, 129.5), 7.0, bold=True, align="center"))
    cd.append(b.add_label("d_win_lbl", "Window", (147.0, 103.5), 7.0, bold=True, ink="#0F2942", align="center"))
    b.add_panel("panel_d", "d", (94, 71, 85, 63), cd, lyr, "Panel d: Biased efficacy profile")

    caption = (
        "Allosteric modulation and biased agonism across a 7-transmembrane (7TM) G-protein-coupled receptor (GPCR). "
        "(a) Orthosteric agonist co-bound with a positive allosteric modulator (PAM) versus a negative allosteric modulator (NAM) on 7TM GPCRs "
        "embedded in a curvature-continuous plasma membrane bilayer. "
        "(b) Agonist-stabilized receptor conformations differentially couple to heterotrimeric G-proteins (Gαβγ -> active Gα-GTP) or undergo GRK2/3 C-terminal tail phosphorylation and beta-arrestin recruitment. "
        "(c) Divergent downstream signaling separates canonical second-messenger cAMP/IP3 and PKA/Ca2+ therapeutic responses from clathrin-mediated internalization, endosomal trafficking, and nuclear pERK1/2 activation. "
        "(d) A G-protein-biased agonist (DeltaDelta log(tau/KA) = +1.8, 63-fold bias) maximizes therapeutic efficacy (EC50 = 4 nM, Emax = 95%) while sparing the on-target adverse beta-arrestin pathway (Emax = 24%), creating a broad therapeutic window."
    )
    meta_extra = {"mode": "pathway", "style": "editorial", "caption": caption}
    return b.build(), meta_extra


# =============================================================================
# Strict Layout, Polish & FIG-015 Auditor
# =============================================================================
def _estimate_text_bbox(node: Dict[str, Any]) -> Tuple[float, float, float, float]:
    text = "".join(r["text"] for r in node["runs"])
    pt = float(node["fontPt"])
    lines = text.split("\n")
    max_chars = max(len(ln) for ln in lines)
    # Conservative Arimo width metric (~0.52 * em per character)
    w = max_chars * pt * MM_PER_PT * 0.50
    h = len(lines) * pt * MM_PER_PT * 1.15
    x, y = float(node["originMm"][0]), float(node["originMm"][1])
    align = node["align"]
    if align == "center":
        x0 = x - w / 2.0
    elif align == "right":
        x0 = x - w
    else:
        x0 = x
    # Text origin is baseline; top is ~0.82*em above baseline, bottom ~0.22*em below
    y0 = y - pt * MM_PER_PT * 0.85
    return (x0, y0, x0 + w, y0 + h)


def _node_bbox(node: Dict[str, Any], cat: Dict[str, Dict[str, Any]]) -> Optional[Tuple[float, float, float, float]]:
    t = node["type"]
    if t == "icon":
        ic = cat[node["iconId"]]
        w = float(node["widthMm"])
        h = w * (float(ic["viewbox_height"]) / float(ic["viewbox_width"]))
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        return (x, y, x + w, y + h)
    if t == "labware":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        return (x, y, x + float(node["widthMm"]), y + float(node["heightMm"]))
    if t == "microplate":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        w = float(node["widthMm"])
        h = w * (85.48 / 127.76)
        return (x, y, x + w, y + h)
    if t == "text":
        return _estimate_text_bbox(node)
    return None


def _rects_overlap(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 0.0) -> bool:
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


def audit_polish(doc: Dict[str, Any], cat: Dict[str, Dict[str, Any]], caption: str) -> Dict[str, Any]:
    nodes = doc["nodes"]
    n_nodes = len(nodes)
    assert 40 <= n_nodes <= 110, f"{doc['documentId']}: nodeCount {n_nodes} outside [40, 110]"

    ab_w = float(doc["artboard"]["widthMm"])
    ab_h = float(doc["artboard"]["heightMm"])

    # Verify all text >= 7 pt
    min_font = min(float(n["fontPt"]) for n in nodes.values() if n["type"] == "text")
    assert min_font >= 7.0, f"{doc['documentId']}: min_font {min_font} < 7.0 pt"

    # Verify panel margins >= 4 mm and check overlaps inside each panel
    overlaps: List[str] = []
    panel_letters: List[str] = []
    for nid, n in nodes.items():
        if n["type"] != "group" or n["panel"] is None:
            continue
        fr = n["panel"]["frame"]
        fx, fy, fw, fh = float(fr["x"]), float(fr["y"]), float(fr["w"]), float(fr["h"])
        assert fx >= 4.0 - 1e-6, f"{doc['documentId']} {nid}: left margin {fx} < 4 mm"
        assert fy >= 4.0 - 1e-6, f"{doc['documentId']} {nid}: top margin {fy} < 4 mm"
        assert ab_w - (fx + fw) >= 4.0 - 1e-6, f"{doc['documentId']} {nid}: right margin < 4 mm"
        assert ab_h - (fy + fh) >= 4.0 - 1e-6, f"{doc['documentId']} {nid}: bottom margin < 4 mm"
        panel_letters.append(n["panel"]["letter"])

        # Collect foreground visual boxes (icons, labware, microplates, text) + panel badge box
        p_off = n["panel"]["offsetMm"]
        p_pt = float(n["panel"]["labelPt"])
        badge_bb = (
            fx + float(p_off[0]),
            fy + float(p_off[1]) - p_pt * MM_PER_PT * 0.85,
            fx + float(p_off[0]) + p_pt * MM_PER_PT * 0.85,
            fy + float(p_off[1]) + p_pt * MM_PER_PT * 0.25,
        )
        fg_boxes: List[Tuple[str, str, Tuple[float, float, float, float]]] = [("__panel_badge__", "badge", badge_bb)]
        for cid in n["children"]:
            cn = nodes[cid]
            bb = _node_bbox(cn, cat)
            if bb is None:
                continue
            # Check bounds inside panel frame (allow 0.5 mm tolerance for label side overhang near axis ticks)
            assert bb[0] >= fx - 0.5 and bb[2] <= fx + fw + 0.5, (
                f"{doc['documentId']} {cid}: x bbox {bb[0]:.2f}..{bb[2]:.2f} outside panel {fx:.2f}..{fx+fw:.2f}"
            )
            assert bb[1] >= fy - 0.5 and bb[3] <= fy + fh + 0.5, (
                f"{doc['documentId']} {cid}: y bbox {bb[1]:.2f}..{bb[3]:.2f} outside panel {fy:.2f}..{fy+fh:.2f}"
            )
            fg_boxes.append((cid, cn["type"], bb))

        # Check pairwise overlaps among badge/text/icon/labware/microplate nodes
        for i in range(len(fg_boxes)):
            id1, t1, b1 = fg_boxes[i]
            for j in range(i + 1, len(fg_boxes)):
                id2, t2, b2 = fg_boxes[j]
                if _rects_overlap(b1, b2, pad=0.15):
                    overlaps.append(f"{nid}: {id1}({t1}) {tuple(round(v, 1) for v in b1)} vs {id2}({t2}) {tuple(round(v, 1) for v in b2)}")

        # Check connector crossings within panel (FIG-015: must be <= 4; we enforce 0)
        def _port_xy(node_id: str, port_name: str) -> Tuple[float, float]:
            tn = nodes[node_id]
            bb = _node_bbox(tn, cat)
            if bb is None:
                # Fallback for shape rect
                x0, y0 = float(tn["originMm"][0]), float(tn["originMm"][1])
                bb = (x0, y0, x0 + float(tn.get("widthMm", 0)), y0 + float(tn.get("heightMm", 0)))
            mx, my = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
            if port_name in ("north", "extracellular"):
                return (mx, bb[1])
            if port_name in ("south", "intracellular"):
                return (mx, bb[3])
            if port_name == "west":
                return (bb[0], my)
            if port_name == "east":
                return (bb[2], my)
            return (mx, my)

        segs: List[Tuple[str, str, str, Tuple[float, float], Tuple[float, float]]] = []
        for cid in n["children"]:
            cn = nodes[cid]
            if cn["type"] == "connector":
                f_id, t_id = cn["from"]["nodeId"], cn["to"]["nodeId"]
                segs.append((cid, f_id, t_id, _port_xy(f_id, cn["from"]["port"]), _port_xy(t_id, cn["to"]["port"])))

        def _ccw(a: Tuple[float, float], b_: Tuple[float, float], c: Tuple[float, float]) -> float:
            return (c[1] - a[1]) * (b_[0] - a[0]) - (b_[1] - a[1]) * (c[0] - a[0])

        crossings = 0
        for i in range(len(segs)):
            id1, f1, t1, a1, b1 = segs[i]
            for j in range(i + 1, len(segs)):
                id2, f2, t2, a2, b2 = segs[j]
                if {f1, t1} & {f2, t2}:
                    continue
                if (_ccw(a1, a2, b2) * _ccw(b1, a2, b2) < 0) and (_ccw(a1, b1, a2) * _ccw(a1, b1, b2) < 0):
                    crossings += 1
        # Check text-vs-curve clearance inside plot panels
        curve_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        for cid in n["children"]:
            cn = nodes[cid]
            if cn["type"] == "shape" and cn["kind"] == "line" and ("_s" in cid or "_thr" in cid or "_drop" in cid):
                x1, y1 = float(cn["originMm"][0]), float(cn["originMm"][1])
                rad = math.radians(float(cn["rotationDeg"]))
                x2 = x1 + float(cn["widthMm"]) * math.cos(rad)
                y2 = y1 + float(cn["widthMm"]) * math.sin(rad)
                curve_boxes.append((cid, (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))))
        for tid, ttype, tbb in fg_boxes:
            if ttype != "text":
                continue
            for sid, sbb in curve_boxes:
                if _rects_overlap(tbb, sbb, pad=0.0):
                    overlaps.append(f"{nid}: text {tid} overlaps curve {sid}")

        assert crossings == 0, f"{doc['documentId']} {nid}: {crossings} connector crossings!"

    assert not overlaps, f"{doc['documentId']} overlaps detected:\n  " + "\n  ".join(overlaps)

    # FIG-015 caption panel reference completeness check
    refs = doc["captionPanelRefs"] or []
    assert refs == panel_letters, f"{doc['documentId']}: captionPanelRefs {refs} != {panel_letters}"
    for ltr in refs:
        assert re.search(rf"\({re.escape(ltr)}\)", caption), (
            f"{doc['documentId']}: caption missing reference '({ltr})'"
        )

    return {
        "nodes": n_nodes,
        "minFontPt": min_font,
        "panels": len(panel_letters),
        "overlaps": len(overlaps),
    }


def main() -> int:
    hero_catalog = load_hero_catalog()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    builders = [
        build_fig_01_cryoem,
        build_fig_02_degrader,
        build_fig_03_proteomics,
        build_fig_04_gpcr,
    ]

    manifest_entries: List[Dict[str, Any]] = []
    summaries: List[Dict[str, Any]] = []

    for fn in builders:
        doc, extra = fn(hero_catalog)
        filename = f"{doc['documentId']}.figsmith"
        rel_path = f"v3_figures/{filename}"
        out_path = OUT_DIR / filename

        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

        # Verify canonical byte equality round-trip
        written = out_path.read_bytes()
        reparsed = validate_templates.parse_no_duplicate_keys(written.decode("utf-8"))
        assert written == to_canonical_bytes(reparsed), f"{filename}: canonical byte mismatch!"

        sha = hashlib.sha256(written).hexdigest()
        credits = list(doc["attribution"].values())
        zero_attr = all(c["zero_attribution_eligible"] for c in credits)
        has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
        linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})
        icon_count = sum(1 for n in doc["nodes"].values() if n["type"] == "icon")

        entry: Dict[str, Any] = {
            "bytes": len(written),
            "caption": extra["caption"],
            "captionPanelRefs": doc["captionPanelRefs"],
            "category": "v3_figures",
            "documentId": doc["documentId"],
            "featured": True,
            "file": rel_path,
            "hasCcBy3Warning": has_cc_by_3,
            "iconCount": icon_count,
            "id": doc["documentId"],
            "journalPreset": doc["journalPreset"],
            "linkedApps": linked_apps,
            "mode": extra["mode"],
            "nodeCount": len(doc["nodes"]),
            "path": rel_path,
            "preset": doc["journalPreset"],
            "sha256": sha,
            "style": extra["style"],
            "title": doc["title"],
            "uniqueCredits": len(credits),
            "zeroAttributionEligible": zero_attr,
        }

        # Run authoritative validate_templates.validate_one(...)
        val_res = validate_templates.validate_one(out_path, hero_catalog, entry)
        polish_res = audit_polish(doc, hero_catalog, extra["caption"])

        manifest_entries.append(entry)
        summaries.append({**val_res, **polish_res, "bytes": len(written), "sha256": sha[:12]})

    manifest_path = OUT_DIR / "manifest_batch_07.json"
    manifest_bytes = (json.dumps(manifest_entries, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    manifest_path.write_bytes(manifest_bytes)

    print("BATCH 07 VALIDATION PASS (4/4 templates, 0 errors, canonical byte-exact):")
    for s in summaries:
        print(
            f"  - {s['file']} | preset={s['preset']} | nodes={s['nodes']} | icons={s['icons']} | "
            f"credits={s['credits']} | minFontPt={s['minFontPt']} | overlaps={s['overlaps']} | "
            f"zeroAttr={s['zeroAttr']} | bytes={s['bytes']} | sha256={s['sha256']}..."
        )
    print(f"Manifest written: {manifest_path} ({len(manifest_bytes)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
