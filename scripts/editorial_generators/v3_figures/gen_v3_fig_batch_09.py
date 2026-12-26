#!/usr/bin/env python3
"""FigSmith V3 Publication Figure Batch 09 Generator.

Domain: Biomaterials, Organ-on-Chip, Bioprocessing & Plant/Climate Synthetic Biology.
Produces 4 publication-grade `.figsmith` templates (figsmith-v1.0.0 canonical JSON):
  1. v3_bioeng_multi_organ_chip_pkpd.figsmith       (nature-2col, 183 x 156 mm)
  2. v3_bioeng_hydrogel_3d_bioprinting.figsmith     (science-2col, 121 x 196 mm)
  3. v3_plant_photosynthesis_carbon_capture.figsmith (cell-2col, 174 x 156 mm)
  4. v3_synbio_closed_loop_biofoundry.figsmith      (nature-2col, 183 x 156 mm)

Plus `corpus/templates/v3_figures/manifest_batch_09.json` (JSON array of 4 index.json-compatible
records). Every iconId is dynamically queried from `corpus/packs/pack-core-hero.fspack`,
every referenced icon appears in `creditIds` and `attribution` with exact `sha256_raw`,
`sha256_norm`, and `spdx`, and all 4 files are validated with `validate_templates.validate_one`
plus geometric overlap, clipping, typography (>= 7 pt), stroke (>= 0.5 pt), and canonical byte
equality checks.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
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
MANIFEST_PATH = OUT_DIR / "manifest_batch_09.json"

PT_TO_MM = 25.4 / 72.0
PLATE_ASPECT = 127.76 / 85.48


class EditorialSceneBuilder(SceneBuilder):
    """Extended SceneBuilder supporting optional V2 shape/connector/microplate attributes."""

    def add_shape_styled(
        self,
        nid: str,
        kind: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        height_mm: float,
        layer_id: Optional[str] = None,
        name: str = "Shape",
        radius_mm: float = 0.0,
        fill: Optional[str] = None,
        stroke: Optional[str] = "stroke",
        stroke_pt: float = 0.75,
        stroke_dash: Optional[str] = None,
        opacity: float = 1.0,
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
        if stroke_dash is not None:
            node["strokeDash"] = stroke_dash
        return self._register(node, layer_id)

    def add_connector_styled(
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
        bend_mm: Optional[float] = None,
        badge: Optional[str] = None,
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
        if bend_mm is not None:
            node["bendMm"] = bend_mm
        if badge is not None:
            node["badge"] = badge
        return self._register(node, layer_id)

    def add_cvd_microplate(
        self,
        nid: str,
        fmt: int,
        origin_mm: Tuple[float, float],
        width_mm: float,
        slot_triplet: Tuple[str, str, str] = ("slot1", "slot4", "slot6"),
        layer_id: Optional[str] = None,
        name: str = "Assay Microplate",
    ) -> str:
        """Build a CVD-safe categorical microplate with zero red/green adjacency."""
        cols = {6: 3, 12: 4, 24: 6, 48: 8, 96: 12, 384: 24}[fmt]
        rows = fmt // cols
        s_hi, s_mid, s_lo = slot_triplet
        wells: List[Dict[str, Any]] = []
        for r in range(rows):
            for c in range(cols):
                if r == rows - 1 and c == cols - 1:
                    wells.append({"fill": None, "status": "missing", "value": None})
                else:
                    norm = round(1.0 / (1.0 + math.exp(-0.75 * (c - (cols - 1) / 2.0))), 4)
                    fill = s_hi if norm >= 0.66 else (s_mid if norm >= 0.34 else s_lo)
                    wells.append({"fill": fill, "status": "ok", "value": norm})
        node = {
            **self._base(nid, name),
            "colorEncoding": "categorical",
            "format": fmt,
            "originMm": [origin_mm[0], origin_mm[1]],
            "rotationDeg": 0,
            "scale": 1,
            "sourceId": None,
            "type": "microplate",
            "wells": wells,
            "widthMm": width_mm,
        }
        return self._register(node, layer_id)

    def add_panel_group_editorial(
        self,
        gid: str,
        letter: str,
        frame: Tuple[float, float, float, float],
        children: List[str],
        layer_id: str,
        name: Optional[str] = None,
        offset_mm: Tuple[float, float] = (1.2, 4.4),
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


def query_icon(
    catalog: Dict[str, Dict[str, Any]],
    preferred_ids: Sequence[str],
    fallback_keywords: Sequence[str],
    require_membrane_mid: bool = False,
) -> str:
    """Dynamically resolve a verified zero-attribution icon from pack-core-hero.fspack."""
    def _eligible(ic: Dict[str, Any]) -> bool:
        if not ic.get("zero_attribution_eligible"):
            return False
        if require_membrane_mid:
            ports = {p["name"] for p in ic.get("anchor_ports", [])}
            if "membrane_mid" not in ports:
                return False
        iou = float(ic.get("silhouette_iou", 0.0))
        if iou < 0.94 and ic.get("tier") != "PreserveVerbatimSanitized":
            return False
        return True

    for cid in preferred_ids:
        if cid in catalog and _eligible(catalog[cid]):
            return cid

    for kw in fallback_keywords:
        ql = kw.lower()
        for cid in sorted(catalog.keys()):
            ic = catalog[cid]
            if not _eligible(ic):
                continue
            hay = (cid + " " + ic.get("title", "")).lower()
            if ql in hay:
                return cid

    raise LookupError(
        f"No matching zero-attribution icon in pack-core-hero for preferred={preferred_ids}, "
        f"keywords={fallback_keywords}, membrane_mid={require_membrane_mid}"
    )


def _node_bbox(
    node: Dict[str, Any],
    catalog: Dict[str, Dict[str, Any]],
) -> Optional[Tuple[float, float, float, float]]:
    """Conservative axis-aligned bounding box (x0, y0, x1, y1) in mm for overlap/clipping audits."""
    t = node["type"]
    if t in ("connector", "group", "scale_bar"):
        return None
    ox, oy = float(node["originMm"][0]), float(node["originMm"][1])
    if t == "text":
        full_text = "".join(r["text"] for r in node["runs"])
        lines = full_text.split("\n")
        max_chars = max(len(ln) for ln in lines)
        pt = float(node["fontPt"])
        char_w = 0.54 * pt * PT_TO_MM
        w = max_chars * char_w
        line_h = pt * PT_TO_MM
        ascent = 0.78 * line_h
        descent = 0.22 * line_h
        h_total = ascent + descent + (len(lines) - 1) * (1.2 * line_h)
        align = node["align"]
        if align == "left":
            x0, x1 = ox, ox + w
        elif align == "center":
            x0, x1 = ox - w / 2.0, ox + w / 2.0
        else:
            x0, x1 = ox - w, ox
        y0 = oy - ascent
        y1 = y0 + h_total
        return (x0, y0, x1, y1)
    if t == "icon":
        ic = catalog[node["iconId"]]
        vb_w = float(ic["viewbox_width"])
        vb_h = float(ic["viewbox_height"])
        w = float(node["widthMm"])
        h = w * (vb_h / vb_w) if vb_w > 0 else w
        return (ox, oy, ox + w, oy + h)
    if t == "shape":
        return (ox, oy, ox + float(node["widthMm"]), oy + float(node["heightMm"]))
    if t == "labware":
        return (ox, oy, ox + float(node["widthMm"]), oy + float(node["heightMm"]))
    if t == "microplate":
        w = float(node["widthMm"])
        h = w / PLATE_ASPECT
        return (ox, oy, ox + w, oy + h)
    if t == "parametric_membrane":
        seg = node["spine"]["segments"][0]
        span = float(seg["end"][0]) - float(node["spine"]["start"][0])
        half_t = float(node["thicknessMm"]) / 2.0 + float(node["headRadiusMm"])
        cy = float(seg["c1"][1])
        ymin = oy + min(0.0, cy) - half_t
        ymax = oy + max(0.0, cy) + half_t
        return (ox, ymin, ox + span, ymax)
    if t == "parametric_dna":
        seg = node["spine"]["segments"][0]
        span = float(seg["end"][0]) - float(node["spine"]["start"][0])
        amp = float(node["amplitudeMm"])
        return (ox, oy - amp, ox + span, oy + amp)
    return None


def _intersect_area(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> float:
    dx = min(a[2], b[2]) - max(a[0], b[0])
    dy = min(a[3], b[3]) - max(a[1], b[1])
    return dx * dy if (dx > 0 and dy > 0) else 0.0


def _segments_cross(
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    p3: Tuple[float, float],
    p4: Tuple[float, float],
) -> bool:
    def orient(a: Tuple[float, float], b: Tuple[float, float], c: Tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    o1 = orient(p1, p2, p3)
    o2 = orient(p1, p2, p4)
    o3 = orient(p3, p4, p1)
    o4 = orient(p3, p4, p2)
    return (o1 * o2 < -1e-6) and (o3 * o4 < -1e-6)


def _port_point(node: Dict[str, Any], port: str, catalog: Dict[str, Dict[str, Any]]) -> Tuple[float, float]:
    bb = _node_bbox(node, catalog)
    assert bb is not None, f"Cannot resolve port on {node['id']}"
    x0, y0, x1, y1 = bb
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if port in ("north", "extracellular"):
        return (mx, y0)
    if port in ("south", "intracellular"):
        return (mx, y1)
    if port == "east":
        return (x1, my)
    if port == "west":
        return (x0, my)
    return (mx, my)


def audit_geometry_and_polish(
    doc: Dict[str, Any],
    catalog: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Enforce publication visual polish: node count, margins, font >= 7pt, stroke >= 0.5pt, 0 overlaps, 0 crossings."""
    nodes = doc["nodes"]
    ab = doc["artboard"]
    w_ab, h_ab = float(ab["widthMm"]), float(ab["heightMm"])

    n_nodes = len(nodes)
    assert 40 <= n_nodes <= 110, f"{doc['documentId']}: node count {n_nodes} outside [40, 110]"

    min_font = 999.0
    min_stroke = 999.0
    for nid, n in nodes.items():
        if n["type"] == "text":
            min_font = min(min_font, float(n["fontPt"]))
            assert float(n["fontPt"]) >= 7.0, f"{doc['documentId']}: text {nid} fontPt={n['fontPt']} < 7.0"
        if n["type"] in ("shape", "connector") and n.get("stroke") is not None:
            min_stroke = min(min_stroke, float(n["strokePt"]))
            assert float(n["strokePt"]) >= 0.5, f"{doc['documentId']}: {nid} strokePt={n['strokePt']} < 0.5"

    panels = [n for n in nodes.values() if n["type"] == "group" and n["panel"] is not None]
    assert len(panels) == 4, f"{doc['documentId']}: expected 4 panels, got {len(panels)}"

    total_text_overlaps = 0
    total_crossings = 0

    for p in panels:
        fr = p["panel"]["frame"]
        fx0, fy0, fx1, fy1 = fr["x"], fr["y"], fr["x"] + fr["w"], fr["y"] + fr["h"]
        assert fx0 >= 4.0 - 1e-6 and fy0 >= 4.0 - 1e-6, f"{doc['documentId']} {p['id']}: margin < 4mm"
        assert fx1 <= w_ab - 4.0 + 1e-6 and fy1 <= h_ab - 4.0 + 1e-6, f"{doc['documentId']} {p['id']}: right/bottom margin < 4mm"

        text_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        fg_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        conn_segs: List[Tuple[str, str, str, Tuple[float, float], Tuple[float, float]]] = []

        for cid in p["children"]:
            ch = nodes[cid]
            bb = _node_bbox(ch, catalog)
            if bb is not None:
                # Every node must stay strictly inside panel frame (allow 0.15 mm rounding slack)
                assert bb[0] >= fx0 - 0.15 and bb[1] >= fy0 - 0.15 and bb[2] <= fx1 + 0.15 and bb[3] <= fy1 + 0.15, (
                    f"{doc['documentId']} {p['id']}: child {cid} bbox {tuple(round(v, 2) for v in bb)} "
                    f"overflows panel {(fx0, fy0, fx1, fy1)}"
                )
                if ch["type"] == "text":
                    text_boxes.append((cid, bb))
                elif ch["type"] in ("icon", "labware", "microplate"):
                    fg_boxes.append((cid, bb))
            if ch["type"] == "connector":
                fn = nodes[ch["from"]["nodeId"]]
                tn = nodes[ch["to"]["nodeId"]]
                p_from = _port_point(fn, ch["from"]["port"], catalog)
                p_to = _port_point(tn, ch["to"]["port"], catalog)
                conn_segs.append((cid, ch["from"]["nodeId"], ch["to"]["nodeId"], p_from, p_to))

        # Check text-vs-text overlap
        for i in range(len(text_boxes)):
            id1, b1 = text_boxes[i]
            for j in range(i + 1, len(text_boxes)):
                id2, b2 = text_boxes[j]
                area = _intersect_area(b1, b2)
                if area > 0.1:
                    total_text_overlaps += 1
                    raise AssertionError(
                        f"{doc['documentId']} {p['id']}: text overlap between {id1} {b1} and {id2} {b2} (area={area:.2f} mm2)"
                    )

        # Check text-vs-icon/labware/microplate overlap
        for tid, tb in text_boxes:
            for fid, fb in fg_boxes:
                area = _intersect_area(tb, fb)
                if area > 0.15:
                    raise AssertionError(
                        f"{doc['documentId']} {p['id']}: text {tid} overlaps {fid} (area={area:.2f} mm2)"
                    )

        # Check connector interior crossings
        for i in range(len(conn_segs)):
            c1, f1, t1, a1, a2 = conn_segs[i]
            for j in range(i + 1, len(conn_segs)):
                c2, f2, t2, b1, b2 = conn_segs[j]
                if {f1, t1} & {f2, t2}:
                    continue
                if _segments_cross(a1, a2, b1, b2):
                    total_crossings += 1
                    raise AssertionError(f"{doc['documentId']} {p['id']}: connector crossing {c1} x {c2}")

    return {
        "nodes": n_nodes,
        "minFontPt": min_font,
        "minStrokePt": min_stroke,
        "textOverlaps": total_text_overlaps,
        "connectorCrossings": total_crossings,
    }


# ---------------------------------------------------------------------------
# Figure 1: Multi-Organ-on-Chip PK/PD & Cardiotoxicity (Nature 2-col, 183 mm)
# ---------------------------------------------------------------------------
def build_fig_01_multi_organ_chip(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, Dict[str, Any], str]:
    b = EditorialSceneBuilder(
        cat,
        document_id="v3_bioeng_multi_organ_chip_pkpd",
        title="Vascularized Multi-Organ-on-Chip Platform for Human PK/PD & Cardiotoxicity",
        preset="nature-2col",
        height_mm=156,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Manuscript Plate")

    ic_pump = query_icon(cat, ["fs_ed_syn_peristaltic_feed_pump", "fs_ed_lab2_pump_peristaltic_4roller"], ["peristaltic"])
    ic_gut = query_icon(cat, ["fs_ed_mat2_gut_on_chip_peristaltic", "fs_ed_syn_gut_on_chip"], ["gut_on_chip"])
    ic_liver = query_icon(cat, ["fs_ed_syn_liver_on_chip", "fs_ed_liver_organ"], ["liver_on_chip", "liver"])
    ic_heart = query_icon(cat, ["fs_ed_mat2_heart_on_chip_contractile", "fs_ed_syn_heart_on_chip_contractile"], ["heart_on_chip"])
    ic_kidney = query_icon(cat, ["fs_ed_syn_kidney_tubuloid", "fs_ed_kidney_nephron"], ["kidney"])
    ic_teer = query_icon(cat, ["fs_ed_syn_teer_barrier_sensor"], ["teer", "sensor"])
    ic_epi = query_icon(cat, ["fs_ed_org_cil_apical_basal_cell"], ["apical_basal", "epithelial"])
    ic_endo = query_icon(cat, ["fs_ed_endothelial_cell"], ["endothelial"])
    ic_tj1 = query_icon(cat, ["niaid_429", "niaid_430"], ["receptor"], require_membrane_mid=True)
    ic_tj2 = query_icon(cat, ["niaid_430", "niaid_431"], ["receptor"], require_membrane_mid=True)
    ic_cyp = query_icon(cat, ["fs_ed_str_cyp3a4_drug_metabolizer"], ["cyp3a4"])
    ic_ox = query_icon(cat, ["fs_ed_str_cyp450_phase1_oxidation"], ["cyp450"])
    ic_drug = query_icon(cat, ["fs_ed_clin_unit_dose_oral_capsule", "fs_ed_clin_unit_dose_scored_tablet"], ["oral_capsule", "tablet"])
    ic_ap = query_icon(cat, ["fs_ed_cv_cardiac_ap_ventricular", "fs_ed_cv_ecg_long_qt_syndrome"], ["cardiac_ap_ventricular", "long_qt"])

    # --- Panel a: Vascularized multi-organ microphysiological bus (4, 4, 175, 52) ---
    ca: List[str] = [
        b.add_shape_styled("a_bg", "rect", (4, 4), 175, 52, name="Panel a Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("a_title", "Vascularized multi-organ microphysiological bus & inline TEER / O₂ sensing", (11.5, 9.2), 8, bold=True),
        b.add_shape_styled("a_bus_band", "rect", (8, 13.5), 167, 31.5, name="Fluidic Bus Enclosure", radius_mm=2, fill=None, stroke="#94A3B8", stroke_pt=0.65, stroke_dash="dashed"),
        b.add_icon("a_pump", ic_pump, (12, 16.5), 16, name="Peristaltic Perfusion Pump"),
        b.add_icon("a_gut", ic_gut, (40, 16.5), 16, name="Gut-on-Chip"),
        b.add_icon("a_liver", ic_liver, (68, 16.5), 16, name="Liver-on-Chip"),
        b.add_icon("a_heart", ic_heart, (96, 16.5), 16, name="Heart-on-Chip"),
        b.add_icon("a_kidney", ic_kidney, (124, 16.5), 16, name="Kidney-on-Chip"),
        b.add_icon("a_teer", ic_teer, (153, 16.5), 16, name="Inline TEER / O₂ Sensor"),
        b.add_connector_styled("a_c1", "a_pump", "east", "a_gut", "west", "transport", "straight", stroke="slot1", stroke_pt=1.0),
        b.add_connector_styled("a_c2", "a_gut", "east", "a_liver", "west", "transport", "straight", stroke="slot1", stroke_pt=1.0),
        b.add_connector_styled("a_c3", "a_liver", "east", "a_heart", "west", "transport", "straight", stroke="slot2", stroke_pt=1.0),
        b.add_connector_styled("a_c4", "a_heart", "east", "a_kidney", "west", "transport", "straight", stroke="slot2", stroke_pt=1.0),
        b.add_connector_styled("a_c5", "a_kidney", "east", "a_teer", "west", "catalysis", "straight", stroke="slot3", stroke_pt=1.0),
        b.add_text("a_l_pump", "Perfusion\n1.2 dyn/cm²", (20, 36.8), 7, bold=True, align="center"),
        b.add_text("a_l_gut", "Gut-on-Chip\nAbsorption", (48, 36.8), 7, bold=True, align="center"),
        b.add_text("a_l_liver", "Liver-on-Chip\nCYP3A4", (76, 36.8), 7, bold=True, align="center"),
        b.add_text("a_l_heart", "Heart-on-Chip\nContractility", (104, 36.8), 7, bold=True, align="center"),
        b.add_text("a_l_kidney", "Kidney-on-Chip\nClearance", (132, 36.8), 7, bold=True, align="center"),
        b.add_text("a_l_teer", "TEER & O₂\nReal-time", (161, 36.8), 7, bold=True, align="center"),
        b.add_text("a_note", "Closed vascular recirculation loop (common endothelial medium, 37 °C, 5% CO₂, inline dissolved O₂ & impedance)", (91.5, 51.8), 7, ink="#475569", align="center"),
    ]
    b.add_panel_group_editorial("panel_a", "a", (4, 4, 175, 52), ca, lyr)

    # --- Panel b: Porous PDMS membrane cross-section (4, 60, 85.5, 92) ---
    cb: List[str] = [
        b.add_shape_styled("b_bg", "rect", (4, 60), 85.5, 92, name="Panel b Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("b_title", "Porous PDMS membrane & cyclic strain", (11.5, 65.2), 8, bold=True),
        b.add_shape_styled("b_apical_ch", "rect", (16, 70.0), 61.5, 28.0, name="Apical Channel", radius_mm=1.5, fill=None, stroke="slot1", stroke_pt=0.75),
        b.add_shape_styled("b_basal_ch", "rect", (16, 115.0), 61.5, 28.0, name="Vascular Channel", radius_mm=1.5, fill=None, stroke="slot6", stroke_pt=0.75),
        b.add_shape_styled("b_vac_l", "rect", (7, 74), 7, 65, name="Left Vacuum Chamber", radius_mm=1.2, fill=None, stroke="#64748B", stroke_pt=0.65, stroke_dash="dashed"),
        b.add_shape_styled("b_vac_r", "rect", (79.5, 74), 7, 65, name="Right Vacuum Chamber", radius_mm=1.2, fill=None, stroke="#64748B", stroke_pt=0.65, stroke_dash="dashed"),
        b.add_text("b_vac_l_lbl", "Vac", (10.5, 107.5), 7, bold=True, ink="#475569", align="center"),
        b.add_text("b_vac_r_lbl", "Vac", (83.0, 107.5), 7, bold=True, ink="#475569", align="center"),
        b.add_text("b_apical_lbl", "Apical lumen (polarized epithelium)", (46.8, 74.2), 7, bold=True, ink="#0072B2", align="center"),
        b.add_icon("b_epi", ic_epi, (39.3, 77.5), 15, name="Polarized Epithelial Monolayer"),
        b.add_icon("b_tj1", ic_tj1, (30.4, 99.5), 7, name="Tight Junction Transporter"),
        b.add_icon("b_tj2", ic_tj2, (54.5, 102.0), 9, name="Efflux Carrier"),
        b.add_membrane(
            "b_pdms_mem",
            (17.5, 106.5),
            58.5,
            curve_y=0.0,
            name="Porous PDMS / ECM Membrane",
            docks=[
                {"gapMm": 8.0, "iconId": "b_tj1", "side": "left", "t": 0.28},
                {"gapMm": 8.0, "iconId": "b_tj2", "side": "left", "t": 0.71},
            ],
            head="slot1",
            tail="slot2",
            thickness_mm=3.6,
            head_radius_mm=0.55,
            spacing_mm=1.35,
        ),
        b.add_icon("b_endo", ic_endo, (39.3, 117.5), 15, name="Vascular Endothelium"),
        b.add_text("b_basal_lbl", "Vascular channel (shear-aligned endothelium)", (46.8, 139.2), 7, bold=True, ink="#B45309", align="center"),
        b.add_connector_styled("b_c_trans1", "b_epi", "south", "b_tj1", "extracellular", "transport", "straight", stroke="slot1", stroke_pt=0.85),
        b.add_connector_styled("b_c_trans2", "b_tj2", "intracellular", "b_endo", "north", "transport", "straight", stroke="slot2", stroke_pt=0.85),
        b.add_text("b_strain_lbl", "Cyclic vacuum stretch: 10% strain @ 0.2 Hz · 7 µm PDMS pores", (46.8, 148.2), 7, ink="#475569", align="center"),
    ]
    b.add_panel_group_editorial("panel_b", "b", (4, 60, 85.5, 92), cb, lyr)

    # --- Panel c: On-chip drug absorption, hepatic CYP metabolism & cardiotoxicity (93.5, 60, 85.5, 44) ---
    cc: List[str] = [
        b.add_shape_styled("c_bg", "rect", (93.5, 60), 85.5, 44, name="Panel c Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("c_title", "Absorption, hepatic CYP3A4 & cardiotoxicity", (101, 65.2), 8, bold=True),
        b.add_icon("c_drug", ic_drug, (96.0, 73.0), 15, name="Oral Drug Bolus"),
        b.add_icon("c_cyp", ic_cyp, (117.5, 73.0), 15, name="Hepatic CYP3A4"),
        b.add_icon("c_ox", ic_ox, (139.0, 73.0), 15, name="Active Metabolite"),
        b.add_icon("c_pv", ic_ap, (160.5, 73.0), 15, name="Ventricular Action Potential Readout"),
        b.add_connector_styled("c_k1", "c_drug", "east", "c_cyp", "west", "transport", "straight", stroke="slot1", stroke_pt=0.9),
        b.add_connector_styled("c_k2", "c_cyp", "east", "c_ox", "west", "catalysis", "straight", stroke="slot2", stroke_pt=0.9),
        b.add_connector_styled("c_k3", "c_ox", "east", "c_pv", "west", "inhibition", "straight", stroke="slot6", stroke_pt=0.9),
        b.add_text("c_l1", "Oral Uptake\nF = 78%", (103.5, 93.8), 7, bold=True, align="center"),
        b.add_text("c_l2", "CYP3A4\nCLint", (125.0, 93.8), 7, bold=True, align="center"),
        b.add_text("c_l3", "Phase I\nM1-OH", (146.5, 93.8), 7, bold=True, align="center"),
        b.add_text("c_l4", "Cardiotox.\nΔAPD90 +42 ms", (168.0, 93.8), 7, bold=True, ink="#B91C1C", align="center"),
    ]
    b.add_panel_group_editorial("panel_c", "c", (93.5, 60, 85.5, 44), cc, lyr)

    # --- Panel d: Human-on-chip PK/PD translation vs preclinical animal accuracy (93.5, 108, 85.5, 44) ---
    # Horizontal bar chart: x_axis at x=126..168 (42 mm width for 0..100%)
    bar_x0 = 126.0
    bar_scale = 0.41  # 100% -> 41 mm
    cd: List[str] = [
        b.add_shape_styled("d_bg", "rect", (93.5, 108), 85.5, 44, name="Panel d Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("d_title", "Human PK/PD clinical translation accuracy", (101, 113.2), 8, bold=True),
        b.add_shape_styled("d_yaxis", "line", (bar_x0, 117.0), 0, 23.5, name="Y Axis", fill=None, stroke="#334155", stroke_pt=0.75),
        b.add_shape_styled("d_xaxis", "line", (bar_x0, 140.5), 44, 0, name="X Axis", fill=None, stroke="#334155", stroke_pt=0.75),
        b.add_shape_styled("d_grid50", "line", (bar_x0 + 50 * bar_scale, 117.0), 0, 23.5, name="50% Grid", fill=None, stroke="#CBD5E1", stroke_pt=0.5, stroke_dash="dashed"),
        b.add_shape_styled("d_bar_chip", "rect", (bar_x0, 119.0), round(87 * bar_scale, 3), 5.0, name="Human Organ-Chip Bar", radius_mm=0.8, fill="slot1", stroke=None),
        b.add_shape_styled("d_bar_nhp", "rect", (bar_x0, 126.2), round(64 * bar_scale, 3), 5.0, name="Non-Human Primate Bar", radius_mm=0.8, fill="slot5", stroke=None),
        b.add_shape_styled("d_bar_rod", "rect", (bar_x0, 133.4), round(48 * bar_scale, 3), 5.0, name="Rodent Model Bar", radius_mm=0.8, fill="slot2", stroke=None),
        b.add_text("d_lbl_chip", "Human Chip", (124.2, 122.4), 7, bold=True, align="right"),
        b.add_text("d_lbl_nhp", "NHP Model", (124.2, 129.6), 7, align="right"),
        b.add_text("d_lbl_rod", "Rodent", (124.2, 136.8), 7, align="right"),
        b.add_text("d_val_chip", "87%", (bar_x0 + 87 * bar_scale + 1.8, 122.4), 7, bold=True, ink="#0072B2"),
        b.add_text("d_val_nhp", "64%", (bar_x0 + 64 * bar_scale + 1.8, 129.6), 7, bold=True, ink="#0369A1"),
        b.add_text("d_val_rod", "48%", (bar_x0 + 48 * bar_scale + 1.8, 136.8), 7, bold=True, ink="#B45309"),
        b.add_text("d_xt0", "0%", (bar_x0, 144.6), 7, ink="#475569", align="center"),
        b.add_text("d_xt50", "50%", (bar_x0 + 50 * bar_scale, 144.6), 7, ink="#475569", align="center"),
        b.add_text("d_xt100", "100%", (bar_x0 + 100 * bar_scale, 144.6), 7, ink="#475569", align="center"),
        b.add_text("d_xcap", "Clinical PK/PD & toxicity concordance (%)", (136.25, 149.4), 7, ink="#475569", align="center"),
    ]
    b.add_panel_group_editorial("panel_d", "d", (93.5, 108, 85.5, 44), cd, lyr)

    caption = (
        "Vascularized human multi-organ-on-chip platform for translational PK/PD and cardiotoxicity prediction. "
        "(a) Closed-loop fluidic bus linking Gut-, Liver-, Heart-, and Kidney-on-Chip modules under 1.2 dyn/cm² "
        "peristaltic perfusion with inline TEER and dissolved O₂ sensing. "
        "(b) Cross-section of the porous PDMS/ECM membrane separating polarized epithelium and shear-aligned "
        "vascular endothelium under 10% cyclic vacuum strain (0.2 Hz) with docked tight-junction and efflux carriers. "
        "(c) Sequential on-chip oral capsule absorption (F = 78%), hepatic CYP3A4 Phase I oxidation, and downstream "
        "ventricular action-potential prolongation (ΔAPD90 +42 ms). "
        "(d) Clinical human PK/PD and toxicity concordance for the multi-organ chip (87%) versus non-human primate "
        "(64%) and rodent (48%) preclinical models."
    )
    return ("v3_bioeng_multi_organ_chip_pkpd.figsmith", "manuscript-plate", b.build(), caption)


# ---------------------------------------------------------------------------
# Figure 2: Hydrogel Bioinks & 3D Bioprinting (Science 2-col, 121 x 196 mm)
# ---------------------------------------------------------------------------
def build_fig_02_hydrogel_bioprinting(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, Dict[str, Any], str]:
    b = EditorialSceneBuilder(
        cat,
        document_id="v3_bioeng_hydrogel_3d_bioprinting",
        title="Tunable Viscoelastic Hydrogel Bioinks & 3D Vascularized Tissue Bioprinting",
        preset="science-2col",
        height_mm=196,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Manuscript Plate")

    ic_msc = query_icon(cat, ["fs_ed_mesenchymal_stem_cell", "fs_ed_pluripotent_stem_cell"], ["mesenchymal", "stem_cell"])
    ic_gel = query_icon(cat, ["fs_ed_mat2_spaac_azide_dbco_gel", "fs_ed_hydrogel_depot"], ["spaac", "hydrogel"])
    ic_gf = query_icon(cat, ["fs_ed_sig_paracrine_growth_factor"], ["growth_factor"])
    ic_uv = query_icon(cat, ["fs_ed_mat2_gelma_uv_365nm_curing"], ["gelma", "curing"])
    ic_syr = query_icon(cat, ["fs_ed_lab2_pump_syringe_microfluidics", "fs_ed_syn_prefilled_syringe_assembly"], ["syringe"])
    ic_coax = query_icon(cat, ["fs_ed_mat2_coaxial_vascular_bioprint", "fs_ed_syn_dlp_light_bioprinter"], ["coaxial", "bioprint"])
    ic_construct = query_icon(cat, ["fs_ed_bioprinted_construct"], ["bioprinted"])
    ic_int1 = query_icon(cat, ["niaid_651", "niaid_760"], ["receptor"], require_membrane_mid=True)
    ic_int2 = query_icon(cat, ["niaid_760", "niaid_761"], ["receptor"], require_membrane_mid=True)
    ic_yap = query_icon(cat, ["fs_ed_sig_mechano_yap_nuclear", "fs_ed_sig_hippo_off_yap_tead"], ["yap_nuclear", "yap"])
    ic_tead = query_icon(cat, ["fs_ed_sig_hippo_off_yap_tead"], ["hippo_off", "tead"])
    ic_angio = query_icon(cat, ["fs_ed_mat2_angiogenic_vegf_microgels"], ["angiogenic"])
    ic_vasc = query_icon(cat, ["fs_ed_vascular_network"], ["vascular_network"])

    # --- Panel A: Tunable bioink formulation (4, 4, 113, 42) ---
    ca: List[str] = [
        b.add_shape_styled("a_bg", "rect", (4, 4), 113, 42, name="Panel A Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("a_title", "Tunable viscoelastic & photocrosslinkable bioink", (12.5, 9.6), 8, bold=True),
        b.add_icon("a_msc", ic_msc, (9.5, 13.5), 16, name="Stem / Progenitor Cells"),
        b.add_icon("a_gel", ic_gel, (36.5, 13.5), 16, name="Dynamic-Covalent Hydrogel"),
        b.add_icon("a_gf", ic_gf, (63.5, 13.5), 16, name="VEGF / bFGF Cues"),
        b.add_icon("a_uv", ic_uv, (91.5, 13.5), 16, name="365 nm GelMA Crosslink"),
        b.add_connector_styled("a_c1", "a_msc", "east", "a_gel", "west", "activation", "straight", stroke="slot1", stroke_pt=0.9),
        b.add_connector_styled("a_c2", "a_gel", "east", "a_gf", "west", "activation", "straight", stroke="slot3", stroke_pt=0.9),
        b.add_connector_styled("a_c3", "a_gf", "east", "a_uv", "west", "activation", "straight", stroke="slot2", stroke_pt=0.9),
        b.add_text("a_l1", "hMSC / iPSC\n10⁷ cells/mL", (17.5, 33.8), 7, bold=True, align="center"),
        b.add_text("a_l2", "Dynamic Click\nHydrazone", (44.5, 33.8), 7, bold=True, align="center"),
        b.add_text("a_l3", "Heparin-Bound\nVEGF / bFGF", (71.5, 33.8), 7, bold=True, align="center"),
        b.add_text("a_l4", "G' 0.5–25 kPa\nτ½ 60 s", (99.5, 33.8), 7, bold=True, align="center"),
    ]
    b.add_panel_group_editorial("panel_a", "A", (4, 4, 113, 42), ca, lyr, offset_mm=(1.4, 4.8))

    # --- Panel B: Coaxial extrusion & volumetric 3D bioprinting (4, 50, 113, 48) ---
    cb: List[str] = [
        b.add_shape_styled("b_bg", "rect", (4, 50), 113, 48, name="Panel B Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("b_title", "Coaxial vascular bioprinting & array QC", (12.5, 55.6), 8, bold=True),
        b.add_icon("b_syr", ic_syr, (8.5, 63.0), 16, name="Cell-Laden Bioink Syringe Pump"),
        b.add_icon("b_coax", ic_coax, (30.5, 62.5), 17, name="Coaxial Extrusion Head"),
        b.add_icon("b_const", ic_construct, (54.5, 62.5), 17, name="Perfusable 3D Construct"),
        b.add_cvd_microplate("b_plate", 24, (79.5, 60.0), 33, slot_triplet=("slot1", "slot2", "slot5"), name="24-Well Viability Array"),
        b.add_connector_styled("b_c1", "b_syr", "east", "b_coax", "west", "transport", "straight", stroke="slot1", stroke_pt=0.9),
        b.add_connector_styled("b_c2", "b_coax", "east", "b_const", "west", "catalysis", "straight", stroke="slot3", stroke_pt=0.9),
        b.add_connector_styled("b_c3", "b_const", "east", "b_plate", "west", "transport", "straight", stroke="slot5", stroke_pt=0.9),
        b.add_text("b_l1", "Bioink\nCartridge", (16.5, 86.8), 7, bold=True, align="center"),
        b.add_text("b_l2", "Coaxial\nCore-Shell", (39.0, 86.8), 7, bold=True, align="center"),
        b.add_text("b_l3", "Perfusable\nLumen 250 µm", (63.0, 86.8), 7, bold=True, align="center"),
        b.add_text("b_l4", "24-Well Viability\n(>92% Live)", (96.0, 86.8), 7, bold=True, align="center"),
    ]
    b.add_panel_group_editorial("panel_b", "B", (4, 50, 113, 48), cb, lyr, offset_mm=(1.4, 4.8))

    # --- Panel C: Integrin-ECM stiffness mechanotransduction & YAP/TAZ (4, 102, 113, 46) ---
    cc: List[str] = [
        b.add_shape_styled("c_bg", "rect", (4, 102), 113, 46, name="Panel C Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("c_title", "Integrin–ECM stiffness & YAP/TAZ nuclear entry", (12.5, 107.6), 8, bold=True),
        b.add_shape_styled("c_ecm_soft", "rect", (8.0, 111.5), 15.5, 4.5, name="Soft ECM Band", radius_mm=0.8, fill="slot5", stroke=None),
        b.add_shape_styled("c_ecm_mid", "rect", (25.0, 111.5), 15.5, 4.5, name="Mid ECM Band", radius_mm=0.8, fill="slot1", stroke=None),
        b.add_shape_styled("c_ecm_stiff", "rect", (42.0, 111.5), 15.5, 4.5, name="Stiff ECM Band", radius_mm=0.8, fill="slot2", stroke=None),
        b.add_text("c_ecm_lbl", "ECM: 1 → 25 kPa", (61.0, 115.0), 7, bold=True, ink="#1E293B", align="left"),
        b.add_icon("c_int1", ic_int1, (16.5, 120.0), 9, name="Soft-ECM Integrin"),
        b.add_icon("c_int2", ic_int2, (42.5, 117.5), 7, name="Stiff-ECM αvβ3 Integrin"),
        b.add_membrane(
            "c_pm",
            (8.0, 124.5),
            50.0,
            curve_y=0.0,
            name="Cell Plasma Membrane",
            docks=[
                {"gapMm": 7.5, "iconId": "c_int1", "side": "left", "t": 0.26},
                {"gapMm": 7.5, "iconId": "c_int2", "side": "left", "t": 0.76},
            ],
            head="slot1",
            tail="slot2",
            thickness_mm=3.4,
            head_radius_mm=0.5,
            spacing_mm=1.3,
        ),
        b.add_icon("c_yap", ic_yap, (69.5, 124.5), 14, name="YAP/TAZ Nuclear Translocation"),
        b.add_icon("c_tead", ic_tead, (96.0, 124.5), 14, name="Nuclear YAP/TAZ-TEAD"),
        b.add_connector_styled("c_k1", "c_int2", "intracellular", "c_yap", "west", "activation", "straight", stroke="slot2", stroke_pt=0.9),
        b.add_connector_styled("c_k2", "c_yap", "east", "c_tead", "west", "activation", "straight", stroke="slot1", stroke_pt=0.9),
        b.add_text("c_l1", "Soft:\np-YAP", (21.0, 142.2), 7, ink="#0369A1", align="center"),
        b.add_text("c_l2", "Stiff:\nRhoA/ROCK", (46.0, 142.2), 7, bold=True, ink="#B45309", align="center"),
        b.add_text("c_l3", "YAP/TAZ\nNuclear", (76.5, 142.2), 7, bold=True, align="center"),
        b.add_text("c_l4", "TEAD\nLineage", (103.0, 142.2), 7, bold=True, align="center"),
    ]
    b.add_panel_group_editorial("panel_c", "C", (4, 102, 113, 46), cc, lyr, offset_mm=(1.4, 4.8))

    # --- Panel D: 28-day maturation & vascular anastomosis (4, 152, 113, 40) ---
    # Right side mini vertical bar chart: days 1, 7, 14, 28
    base_y = 181.5
    max_h = 20.0
    cd: List[str] = [
        b.add_shape_styled("d_bg", "rect", (4, 152), 113, 40, name="Panel D Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("d_title", "28-day vascular anastomosis & functional maturation", (12.5, 157.6), 8, bold=True),
        b.add_icon("d_angio", ic_angio, (8.5, 162.5), 15, name="VEGF Sprouting Microgels"),
        b.add_icon("d_vasc", ic_vasc, (34.5, 162.5), 15, name="Perfused Vascular Anastomosis"),
        b.add_connector_styled("d_c1", "d_angio", "east", "d_vasc", "west", "activation", "straight", stroke="slot3", stroke_pt=0.9),
        b.add_text("d_l_v1", "VEGF\nMicrogels", (16.0, 182.8), 7, bold=True, align="center"),
        b.add_text("d_l_v2", "Perfused\nAnastomosis", (42.0, 182.8), 7, bold=True, align="center"),
        b.add_shape_styled("d_yaxis", "line", (60.0, 161.5), 0, 20.0, name="Y Axis", fill=None, stroke="#334155", stroke_pt=0.75),
        b.add_shape_styled("d_xaxis", "line", (60.0, base_y), 52.0, 0, name="X Axis", fill=None, stroke="#334155", stroke_pt=0.75),
        b.add_shape_styled("d_b1", "rect", (64.0, round(base_y - 0.14 * max_h, 3)), 8.0, round(0.14 * max_h, 3), name="Day 1 Bar", radius_mm=0.6, fill="slot5", stroke=None),
        b.add_shape_styled("d_b7", "rect", (76.0, round(base_y - 0.41 * max_h, 3)), 8.0, round(0.41 * max_h, 3), name="Day 7 Bar", radius_mm=0.6, fill="slot1", stroke=None),
        b.add_shape_styled("d_b14", "rect", (88.0, round(base_y - 0.72 * max_h, 3)), 8.0, round(0.72 * max_h, 3), name="Day 14 Bar", radius_mm=0.6, fill="slot3", stroke=None),
        b.add_shape_styled("d_b28", "rect", (100.0, round(base_y - 0.94 * max_h, 3)), 8.0, round(0.94 * max_h, 3), name="Day 28 Bar", radius_mm=0.6, fill="slot2", stroke=None),
        b.add_text("d_v1", "14%", (68.0, round(base_y - 0.14 * max_h - 1.2, 3)), 7, align="center"),
        b.add_text("d_v7", "41%", (80.0, round(base_y - 0.41 * max_h - 1.2, 3)), 7, align="center"),
        b.add_text("d_v14", "72%", (92.0, round(base_y - 0.72 * max_h - 1.2, 3)), 7, align="center"),
        b.add_text("d_v28", "94%", (104.0, round(base_y - 0.94 * max_h - 1.2, 3)), 7, bold=True, align="center"),
        b.add_text("d_x1", "D1", (68.0, 185.8), 7, align="center"),
        b.add_text("d_x7", "D7", (80.0, 185.8), 7, align="center"),
        b.add_text("d_x14", "D14", (92.0, 185.8), 7, align="center"),
        b.add_text("d_x28", "D28", (104.0, 185.8), 7, bold=True, align="center"),
        b.add_text("d_cap", "Perfused functional tissue (%)", (86.0, 190.2), 7, ink="#475569", align="center"),
    ]
    b.add_panel_group_editorial("panel_d", "D", (4, 152, 113, 40), cd, lyr, offset_mm=(1.4, 4.8))

    caption = (
        "Tunable viscoelastic hydrogel bioinks and 3D vascularized tissue bioprinting. "
        "(A) Modular bioink formulation combining hMSC/iPSC suspensions (10⁷ cells/mL), dynamic-covalent click "
        "networks, heparin-sequestered VEGF/bFGF cues, and 365 nm GelMA photocrosslinking (G' 0.5–25 kPa, τ½ 60 s). "
        "(B) Coaxial core-shell extrusion bioprinting from cell-laden syringes into perfusable 250 µm vascularized "
        "constructs paired with 24-well viability screening (>92% live cells). "
        "(C) Mechanotransduction across a 1–25 kPa ECM stiffness gradient activating docked αvβ3 integrins, "
        "RhoA/ROCK tension, and YAP/TAZ–TEAD nuclear translocation. "
        "(D) 28-day angiogenic sprouting, host-graft vascular anastomosis, and progressive functional tissue maturation "
        "from Day 1 (14%) to Day 28 (94%)."
    )
    return ("v3_bioeng_hydrogel_3d_bioprinting.figsmith", "manuscript-plate", b.build(), caption)


# ---------------------------------------------------------------------------
# Figure 3: Plant Photosynthesis & Carbon Capture (Cell 2-col, 174 x 156 mm)
# ---------------------------------------------------------------------------
def build_fig_03_plant_photosynthesis(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, Dict[str, Any], str]:
    b = EditorialSceneBuilder(
        cat,
        document_id="v3_plant_photosynthesis_carbon_capture",
        title="Synthetic Photosynthesis, Photorespiratory Bypass & Deep-Root Carbon Sequestration",
        preset="cell-2col",
        height_mm=156,
        palette="cell-vibrant",
        caption_panel_refs=["A", "B", "C", "D"],
    )
    lyr = b.add_layer("layer_main", "Manuscript Plate")

    ic_ps2 = query_icon(cat, ["niaid_431", "niaid_433"], ["receptor"], require_membrane_mid=True)
    ic_cyt = query_icon(cat, ["niaid_434", "niaid_435"], ["receptor"], require_membrane_mid=True)
    ic_ps1 = query_icon(cat, ["niaid_436", "niaid_437"], ["receptor"], require_membrane_mid=True)
    ic_atp = query_icon(cat, ["niaid_761", "niaid_762"], ["receptor"], require_membrane_mid=True)
    ic_stom = query_icon(cat, ["fs_ed_syn_stomatal_co2_influx"], ["stomatal"])
    ic_carb = query_icon(cat, ["fs_ed_org_spec_carboxysome_bact", "fs_ed_syn_carboxysome_microcompartment"], ["carboxysome"])
    ic_rub = query_icon(cat, ["fs_ed_syn_rubisco_carboxylation"], ["rubisco"])
    ic_shut = query_icon(cat, ["fs_ed_syn_photorespiration_shuttle"], ["photorespiration"])
    ic_nod = query_icon(cat, ["fs_ed_syn_rhizobium_root_nodule"], ["rhizobium", "nodule"])
    ic_sub = query_icon(cat, ["fs_ed_syn_suberin_lamella_barrier"], ["suberin"])
    ic_seq = query_icon(cat, ["fs_ed_eco2_eco_soil_carbon_sequestr", "fs_ed_syn_drought_deep_rooting"], ["soil_carbon", "deep_root"])

    # --- Panel A: Chloroplast thylakoid Z-scheme across parametric_membrane (4, 4, 166, 52) ---
    ca: List[str] = [
        b.add_shape_styled("a_bg", "rect", (4, 4), 166, 52, name="Panel A Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("a_title", "Chloroplast thylakoid Z-scheme & proton-motive ATP synthesis", (14.5, 9.8), 8, bold=True),
        b.add_shape_styled("a_stroma", "rect", (9, 12.5), 156, 18.2, name="Chloroplast Stroma", radius_mm=1.2, fill=None, stroke="slot3", stroke_pt=0.75, stroke_dash="dashed"),
        b.add_shape_styled("a_lumen", "rect", (9, 35.3), 156, 18.0, name="Thylakoid Lumen", radius_mm=1.2, fill=None, stroke="slot2", stroke_pt=0.75, stroke_dash="dashed"),
        b.add_text("a_stroma_lbl", "Stroma (pH 8.0 · Fd → NADPH + ATP)", (12, 16.8), 7, bold=True, ink="#166534"),
        b.add_text("a_lumen_lbl", "Thylakoid lumen (pH 5.5 · 2H₂O → O₂ + 4H⁺ + 4e⁻)", (12, 50.8), 7, bold=True, ink="#1E3A8A"),
        b.add_icon("a_ps2", ic_ps2, (33.2, 26.0), 7, name="Photosystem II (P680)"),
        b.add_icon("a_cyt", ic_cyt, (68.7, 26.0), 7, name="Cytochrome b6f Complex"),
        b.add_icon("a_ps1", ic_ps1, (102.7, 26.0), 7, name="Photosystem I (P700)"),
        b.add_icon("a_atp", ic_atp, (138.3, 26.0), 7, name="CF0-CF1 ATP Synthase"),
        b.add_membrane(
            "a_thyl_mem",
            (13, 33.0),
            148,
            curve_y=0.0,
            name="Thylakoid Lipid Bilayer",
            docks=[
                {"gapMm": 9.0, "iconId": "a_ps2", "side": "left", "t": 0.16},
                {"gapMm": 9.0, "iconId": "a_cyt", "side": "left", "t": 0.40},
                {"gapMm": 9.0, "iconId": "a_ps1", "side": "left", "t": 0.63},
                {"gapMm": 9.0, "iconId": "a_atp", "side": "left", "t": 0.87},
            ],
            head="slot3",
            tail="slot2",
            thickness_mm=3.6,
            head_radius_mm=0.55,
            spacing_mm=1.35,
        ),
        b.add_connector_styled("a_e1", "a_ps2", "east", "a_cyt", "west", "transport", "curve", stroke="slot1", stroke_pt=0.95, bend_mm=-3.8),
        b.add_connector_styled("a_e2", "a_cyt", "south", "a_ps1", "south", "transport", "curve", stroke="slot1", stroke_pt=0.95, bend_mm=2.5),
        b.add_connector_styled("a_h1", "a_cyt", "south", "a_atp", "south", "transport", "curve", stroke="slot2", stroke_pt=0.9, bend_mm=7.2),
        b.add_text("a_t_ps2", "PSII (hν 680)", (36.7, 23.2), 7, bold=True, align="center"),
        b.add_text("a_t_pq", "PQH₂", (54.4, 28.0), 7, bold=True, ink="#0077BB", align="center"),
        b.add_text("a_t_cyt", "Cyt b₆f", (72.2, 23.2), 7, bold=True, align="center"),
        b.add_text("a_t_pc", "PC (lumen)", (89.2, 41.2), 7, bold=True, ink="#0077BB", align="center"),
        b.add_text("a_t_ps1", "PSI (hν 700)", (106.2, 23.2), 7, bold=True, align="center"),
        b.add_text("a_t_atp", "ATP Synthase", (141.8, 23.2), 7, bold=True, align="center"),
        b.add_text("a_t_hplus", "H⁺ (ΔpH) → ATP", (141.8, 45.8), 7, bold=True, ink="#B45309", align="center"),
    ]
    b.add_panel_group_editorial("panel_a", "A", (4, 4, 166, 52), ca, lyr, offset_mm=(1.2, 5.2))

    # --- Panel B: Photorespiratory bypass & carboxysome CCM (4, 60, 81, 46) ---
    cb: List[str] = [
        b.add_shape_styled("b_bg", "rect", (4, 60), 81, 46, name="Panel B Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("b_title", "Carboxysome CCM & bypass", (14.5, 65.8), 8, bold=True),
        b.add_icon("b_stom", ic_stom, (8, 72), 14, name="Stomatal CO2 Influx"),
        b.add_icon("b_carb", ic_carb, (28, 72), 14, name="Cyanobacterial Carboxysome"),
        b.add_icon("b_rub", ic_rub, (48, 72), 14, name="RuBisCO Fixation"),
        b.add_icon("b_shut", ic_shut, (67.5, 72), 14, name="Photorespiratory Bypass"),
        b.add_connector_styled("b_c1", "b_stom", "east", "b_carb", "west", "transport", "straight", stroke="slot1", stroke_pt=0.9),
        b.add_connector_styled("b_c2", "b_carb", "east", "b_rub", "west", "catalysis", "straight", stroke="slot3", stroke_pt=0.9),
        b.add_connector_styled("b_c3", "b_rub", "east", "b_shut", "west", "transport", "straight", stroke="slot2", stroke_pt=0.9),
        b.add_text("b_l1", "CO₂\nInflux", (15, 90.8), 7, bold=True, align="center"),
        b.add_text("b_l2", "CCM\n10× CO₂", (35, 90.8), 7, bold=True, align="center"),
        b.add_text("b_l3", "RuBisCO\nCalvin", (55, 90.8), 7, bold=True, align="center"),
        b.add_text("b_l4", "Bypass\n−65% loss", (74.5, 90.8), 7, bold=True, ink="#B45309", align="center"),
        b.add_text("b_note", "Glycolate bypass retains stromal C", (44.5, 102.8), 7, ink="#475569", align="center"),
    ]
    b.add_panel_group_editorial("panel_b", "B", (4, 60, 81, 46), cb, lyr, offset_mm=(1.2, 5.2))

    # --- Panel C: Rhizosphere N2 fixation & deep-root suberin carbon sequestration (89, 60, 81, 46) ---
    cc: List[str] = [
        b.add_shape_styled("c_bg", "rect", (89, 60), 81, 46, name="Panel C Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("c_title", "Rhizosphere N₂ & suberin C lock", (99.5, 65.8), 8, bold=True),
        b.add_icon("c_nod", ic_nod, (95, 72), 16, name="Rhizobium Root Nodule"),
        b.add_icon("c_sub", ic_sub, (121.5, 72), 16, name="Suberin Lamella Barrier"),
        b.add_icon("c_seq", ic_seq, (148, 72), 16, name="Deep-Root Soil Carbon"),
        b.add_connector_styled("c_c1", "c_nod", "east", "c_sub", "west", "catalysis", "straight", stroke="slot3", stroke_pt=0.9),
        b.add_connector_styled("c_c2", "c_sub", "east", "c_seq", "west", "transport", "straight", stroke="slot1", stroke_pt=0.9),
        b.add_text("c_l1", "N₂ → NH₄⁺\nSymbiosis", (103, 92.2), 7, bold=True, align="center"),
        b.add_text("c_l2", "Suberin\nPolyester", (129.5, 92.2), 7, bold=True, align="center"),
        b.add_text("c_l3", "Deep Soil C\n(>1 m depth)", (156, 92.2), 7, bold=True, align="center"),
        b.add_text("c_note", "Suberin polyester & diazotroph N₂ fixation", (129.5, 102.8), 7, ink="#475569", align="center"),
    ]
    b.add_panel_group_editorial("panel_c", "C", (89, 60, 81, 46), cc, lyr, offset_mm=(1.2, 5.2))

    # --- Panel D: Biomass yield & water-use efficiency under heat/drought stress (4, 110, 166, 42) ---
    base_y = 141.0
    max_h = 20.0
    cd: List[str] = [
        b.add_shape_styled("d_bg", "rect", (4, 110), 166, 42, name="Panel D Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("d_title", "Biomass yield & water-use efficiency under +4 °C heat / drought stress", (14.5, 115.8), 8, bold=True),
        # Left subchart: Biomass Yield (% WT, 0..160%)
        b.add_shape_styled("d_y1", "line", (16, 121), 0, 20, name="Biomass Y Axis", fill=None, stroke="#334155", stroke_pt=0.75),
        b.add_shape_styled("d_x1", "line", (16, base_y), 66, 0, name="Biomass X Axis", fill=None, stroke="#334155", stroke_pt=0.75),
        b.add_shape_styled("d_bm_wt", "rect", (21, round(base_y - (100 / 160) * max_h, 3)), 14, round((100 / 160) * max_h, 3), name="WT Biomass", radius_mm=0.6, fill="slot1", stroke=None),
        b.add_shape_styled("d_bm_ccm", "rect", (41, round(base_y - (128 / 160) * max_h, 3)), 14, round((128 / 160) * max_h, 3), name="CCM+Bypass Biomass", radius_mm=0.6, fill="slot3", stroke=None),
        b.add_shape_styled("d_bm_full", "rect", (61, round(base_y - (141 / 160) * max_h, 3)), 14, round((141 / 160) * max_h, 3), name="Full Stack Biomass", radius_mm=0.6, fill="slot2", stroke=None),
        b.add_text("d_bm_v1", "100%", (28, round(base_y - (100 / 160) * max_h - 1.3, 3)), 7, align="center"),
        b.add_text("d_bm_v2", "128%", (48, round(base_y - (128 / 160) * max_h - 1.3, 3)), 7, bold=True, align="center"),
        b.add_text("d_bm_v3", "141%", (68, round(base_y - (141 / 160) * max_h - 1.3, 3)), 7, bold=True, align="center"),
        b.add_text("d_bm_l1", "WT", (28, 145.4), 7, align="center"),
        b.add_text("d_bm_l2", "CCM+Byp", (48, 145.4), 7, align="center"),
        b.add_text("d_bm_l3", "+Suberin", (68, 145.4), 7, bold=True, align="center"),
        b.add_text("d_bm_cap", "Dry biomass yield (% WT)", (48, 149.8), 7, ink="#475569", align="center"),
        # Right subchart: Water-use efficiency (g biomass / kg H2O, 0..6.0)
        b.add_shape_styled("d_y2", "line", (96, 121), 0, 20, name="WUE Y Axis", fill=None, stroke="#334155", stroke_pt=0.75),
        b.add_shape_styled("d_x2", "line", (96, base_y), 66, 0, name="WUE X Axis", fill=None, stroke="#334155", stroke_pt=0.75),
        b.add_shape_styled("d_wue_wt", "rect", (101, round(base_y - (3.2 / 6.0) * max_h, 3)), 14, round((3.2 / 6.0) * max_h, 3), name="WT WUE", radius_mm=0.6, fill="slot1", stroke=None),
        b.add_shape_styled("d_wue_ccm", "rect", (121, round(base_y - (4.1 / 6.0) * max_h, 3)), 14, round((4.1 / 6.0) * max_h, 3), name="CCM+Bypass WUE", radius_mm=0.6, fill="slot3", stroke=None),
        b.add_shape_styled("d_wue_full", "rect", (141, round(base_y - (4.9 / 6.0) * max_h, 3)), 14, round((4.9 / 6.0) * max_h, 3), name="Full Stack WUE", radius_mm=0.6, fill="slot2", stroke=None),
        b.add_text("d_wue_v1", "3.2", (108, round(base_y - (3.2 / 6.0) * max_h - 1.3, 3)), 7, align="center"),
        b.add_text("d_wue_v2", "4.1", (128, round(base_y - (4.1 / 6.0) * max_h - 1.3, 3)), 7, bold=True, align="center"),
        b.add_text("d_wue_v3", "4.9", (148, round(base_y - (4.9 / 6.0) * max_h - 1.3, 3)), 7, bold=True, align="center"),
        b.add_text("d_wue_l1", "WT", (108, 145.4), 7, align="center"),
        b.add_text("d_wue_l2", "CCM+Byp", (128, 145.4), 7, align="center"),
        b.add_text("d_wue_l3", "+Suberin", (148, 145.4), 7, bold=True, align="center"),
        b.add_text("d_wue_cap", "Water-use efficiency (g/kg H₂O)", (128, 149.8), 7, ink="#475569", align="center"),
    ]
    b.add_panel_group_editorial("panel_d", "D", (4, 110, 166, 42), cd, lyr, offset_mm=(1.2, 5.2))

    caption = (
        "Synthetic photosynthesis, photorespiratory bypass, and deep-root soil carbon sequestration for climate-resilient crops. "
        "(A) Chloroplast thylakoid Z-scheme with PSII, plastoquinone (PQH₂), cytochrome b₆f, plastocyanin (PC), PSI, "
        "and CF₀–CF₁ ATP synthase embedded across a parametric thylakoid bilayer coupling water oxidation to ATP/NADPH generation. "
        "(B) Cyanobacterial carboxysome CO₂-concentrating mechanism (10× local CO₂) paired with an engineered stromal "
        "photorespiratory bypass reducing glycolate carbon loss by 65%. "
        "(C) Rhizosphere Rhizobium N₂-fixing nodules coupled to endodermal suberin lamellae for recalcitrant deep-soil "
        "carbon storage (>1 m depth). "
        "(D) Dry biomass yield (+41% vs wild type) and water-use efficiency (3.2 to 4.9 g/kg H₂O) under +4 °C heat and drought stress."
    )
    return ("v3_plant_photosynthesis_carbon_capture.figsmith", "manuscript-plate", b.build(), caption)


# ---------------------------------------------------------------------------
# Figure 4: Closed-Loop Automated Biofoundry (Nature 2-col, 183 x 156 mm)
# ---------------------------------------------------------------------------
def build_fig_04_closed_loop_biofoundry(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, Dict[str, Any], str]:
    b = EditorialSceneBuilder(
        cat,
        document_id="v3_synbio_closed_loop_biofoundry",
        title="Closed-Loop Automated Biofoundry: AI Circuit Design, HTS, Multi-Omic Learning & Scale-Up",
        preset="nature-2col",
        height_mm=156,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c", "d"],
    )
    lyr = b.add_layer("layer_main", "Manuscript Plate")

    ic_ai = query_icon(cat, ["fs_ed_omx_neural_network_mlp", "fs_ed_omx_bayesian_causal_dag"], ["neural_network", "bayesian"])
    ic_prom = query_icon(cat, ["fs_ed_syn_sbol_promoter", "fs_ed_syn_inducible_promoter"], ["sbol_promoter", "promoter"])
    ic_rbs = query_icon(cat, ["fs_ed_syn_rbs_part"], ["rbs_part"])
    ic_cds = query_icon(cat, ["fs_ed_syn_cds_chevron"], ["cds_chevron"])
    ic_robot = query_icon(cat, ["fs_ed_lab2_robot_liquid_handler_96head", "fs_ed_lab2_robot_liquid_handler_8ch"], ["liquid_handler"])
    ic_gg = query_icon(cat, ["fs_ed_epi_golden_gate_typeiis_cloning", "niaid_631"], ["golden_gate", "erlenmeyer"])
    ic_drop = query_icon(cat, ["fs_ed_mat2_t_junction_droplet_chip", "fs_ed_droplet_microfluidic"], ["droplet"])
    ic_yeast = query_icon(cat, ["fs_ed_syn_budding_yeast_cerevisiae"], ["budding_yeast", "yeast"])
    ic_lcms = query_icon(cat, ["fs_ed_lab2_msms_lc_msms_bioanalysis", "fs_ed_omx_lc_ms_chromatogram"], ["lc_ms"])
    ic_flux = query_icon(cat, ["fs_ed_met_13c_glucose_tca_flux"], ["13c_glucose", "flux"])
    ic_seed = query_icon(cat, ["fs_ed_syn_seed_train_expansion", "fs_ed_syn_benchtop_bioreactor"], ["seed_train", "benchtop_bioreactor"])
    ic_fed = query_icon(cat, ["fs_ed_syn_fed_batch_bioreactor", "fs_ed_syn_perfusion_bioreactor"], ["fed_batch", "bioreactor"])
    ic_tff = query_icon(cat, ["fs_ed_syn_tangential_flow_filtration"], ["tangential_flow"])
    ic_imac = query_icon(cat, ["fs_ed_syn_his_tag_imac_column", "fs_ed_lab2_fplc_his_tag_ni_nta"], ["his_tag", "imac"])
    ic_qc = query_icon(cat, ["fs_ed_syn_release_qc_chromatogram"], ["release_qc"])

    # --- Panel a: AI pathway & genetic circuit design + parametric_dna (4, 4, 175, 48) ---
    ca: List[str] = [
        b.add_shape_styled("a_bg", "rect", (4, 4), 175, 48, name="Panel a Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("a_title", "Design: AI pathway optimization, SBOL genetic circuit & B-DNA operon assembly", (11.5, 9.2), 8, bold=True),
        b.add_icon("a_ai", ic_ai, (10, 15.5), 16, name="AI Circuit Designer"),
        b.add_icon("a_prom", ic_prom, (37, 15.5), 16, name="SBOL Promoter"),
        b.add_icon("a_rbs", ic_rbs, (64, 15.5), 16, name="SBOL RBS"),
        b.add_icon("a_cds", ic_cds, (91, 15.5), 16, name="SBOL Enzyme CDS"),
        b.add_dna(
            "a_operon_dna",
            (120, 23.5),
            52,
            name="Synthetic Operon B-DNA",
            pitch_mm=10.5,
            amplitude_mm=2.5,
            strands=("slot1", "slot2"),
        ),
        b.add_connector_styled("a_c1", "a_ai", "east", "a_prom", "west", "activation", "straight", stroke="slot2", stroke_pt=0.95),
        b.add_connector_styled("a_c2", "a_prom", "east", "a_rbs", "west", "binding", "straight", stroke="slot1", stroke_pt=0.95),
        b.add_connector_styled("a_c3", "a_rbs", "east", "a_cds", "west", "binding", "straight", stroke="slot1", stroke_pt=0.95),
        b.add_connector_styled("a_c4", "a_cds", "east", "a_operon_dna", "west", "catalysis", "straight", stroke="slot3", stroke_pt=0.95),
        b.add_text("a_l1", "AI Sequence\n& Flux Model", (18, 36.2), 7, bold=True, align="center"),
        b.add_text("a_l2", "Inducible\nPromoter", (45, 36.2), 7, bold=True, align="center"),
        b.add_text("a_l3", "Tuned RBS\n(TIR Library)", (72, 36.2), 7, bold=True, align="center"),
        b.add_text("a_l4", "Pathway\nEnzyme CDS", (99, 36.2), 7, bold=True, align="center"),
        b.add_text("a_l5", "Synthetic Operon B-DNA\n(130° groove · 10.5 bp/turn)", (146, 36.2), 7, bold=True, align="center"),
    ]
    b.add_panel_group_editorial("panel_a", "a", (4, 4, 175, 48), ca, lyr)

    # --- Panel b: Robotic DNA assembly, chassis & droplet/microplate HTS (4, 56, 85.5, 48) ---
    cb: List[str] = [
        b.add_shape_styled("b_bg", "rect", (4, 56), 85.5, 48, name="Panel b Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("b_title", "Build & Test: robotics, chassis & HTS", (11.5, 61.2), 8, bold=True),
        b.add_icon("b_robot", ic_robot, (7.5, 64.5), 12.5, name="96-Head Assembly Robot"),
        b.add_icon("b_flask", ic_gg, (26.5, 64.5), 12.5, name="Golden Gate DNA Assembly"),
        b.add_icon("b_yeast", ic_yeast, (45.5, 64.5), 12.5, name="Engineered Yeast Chassis"),
        b.add_icon("b_drop", ic_drop, (64.5, 64.5), 12.5, name="Droplet Microfluidics"),
        b.add_cvd_microplate("b_plate", 96, (30.5, 85.2), 24, slot_triplet=("slot1", "slot2", "slot5"), name="96-Well HTS Screen"),
        b.add_connector_styled("b_c1", "b_robot", "east", "b_flask", "west", "transport", "straight", stroke="slot1", stroke_pt=0.85),
        b.add_connector_styled("b_c2", "b_flask", "east", "b_yeast", "west", "transport", "straight", stroke="slot5", stroke_pt=0.85),
        b.add_connector_styled("b_c3", "b_yeast", "east", "b_drop", "west", "catalysis", "straight", stroke="slot2", stroke_pt=0.85),
        b.add_connector_styled("b_c4", "b_drop", "south", "b_plate", "east", "transport", "orthogonal", stroke="slot2", stroke_pt=0.85),
        b.add_text("b_l_rob", "Robotics", (13.75, 80.5), 7, bold=True, align="center"),
        b.add_text("b_l_gg", "Golden Gate", (32.75, 80.5), 7, bold=True, align="center"),
        b.add_text("b_l_chs", "Chassis", (51.75, 80.5), 7, bold=True, align="center"),
        b.add_text("b_l_drp", "Droplet\nSort", (78.2, 69.8), 7, bold=True, align="left"),
        b.add_text("b_l_plt", "96-Well HTS\n10⁴ variants", (17.2, 92.2), 7, bold=True, align="center"),
    ]
    b.add_panel_group_editorial("panel_b", "b", (4, 56, 85.5, 48), cb, lyr)

    # --- Panel c: Multi-omic LC-MS & metabolic flux learning loop (93.5, 56, 85.5, 48) ---
    base_yc = 97.2
    max_hc = 11.5
    cc: List[str] = [
        b.add_shape_styled("c_bg", "rect", (93.5, 56), 85.5, 48, name="Panel c Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("c_title", "Learn: LC-MS metabolomics & flux loop", (101.0, 61.2), 8, bold=True),
        b.add_icon("c_lcms", ic_lcms, (97.5, 64.0), 12.5, name="LC-MS/MS Metabolomics"),
        b.add_icon("c_flux", ic_flux, (122.0, 64.0), 12.5, name="13C Metabolic Flux Balance"),
        b.add_shape_styled("c_ml_box", "rect", (146.5, 64.5), 28, 12.0, name="Bayesian Update Box", radius_mm=1.8, fill=None, stroke="slot1", stroke_pt=0.95),
        b.add_text("c_ml_txt", "Active ML\nNext DBTL", (160.5, 69.8), 7, bold=True, ink="#0072B2", align="center"),
        b.add_text("c_l_lcms", "LC-MS/MS", (103.75, 79.5), 7, bold=True, align="center"),
        b.add_text("c_l_flux", "¹³C Flux", (128.25, 79.5), 7, bold=True, align="center"),
        b.add_connector_styled("c_k1", "c_lcms", "east", "c_flux", "west", "catalysis", "straight", stroke="slot1", stroke_pt=0.9),
        b.add_connector_styled("c_k2", "c_flux", "east", "c_ml_box", "west", "activation", "straight", stroke="slot2", stroke_pt=0.9),
        # DBTL titer progression bars (C1..C4)
        b.add_text("c_ycap", "Titer\n(fold)", (100.5, 92.2), 7, ink="#475569", align="center"),
        b.add_shape_styled("c_axis_x", "line", (107, base_yc), 66, 0, name="Cycle X Axis", fill=None, stroke="#334155", stroke_pt=0.75),
        b.add_shape_styled("c_b1", "rect", (110, round(base_yc - (1.0 / 5.2) * max_hc, 3)), 10, round((1.0 / 5.2) * max_hc, 3), name="Cycle 1", radius_mm=0.5, fill="slot5", stroke=None),
        b.add_shape_styled("c_b2", "rect", (126, round(base_yc - (2.1 / 5.2) * max_hc, 3)), 10, round((2.1 / 5.2) * max_hc, 3), name="Cycle 2", radius_mm=0.5, fill="slot1", stroke=None),
        b.add_shape_styled("c_b3", "rect", (142, round(base_yc - (3.6 / 5.2) * max_hc, 3)), 10, round((3.6 / 5.2) * max_hc, 3), name="Cycle 3", radius_mm=0.5, fill="slot3", stroke=None),
        b.add_shape_styled("c_b4", "rect", (158, round(base_yc - (4.8 / 5.2) * max_hc, 3)), 10, round((4.8 / 5.2) * max_hc, 3), name="Cycle 4", radius_mm=0.5, fill="slot2", stroke=None),
        b.add_text("c_v1", "1.0×", (115, round(base_yc - (1.0 / 5.2) * max_hc - 1.2, 3)), 7, align="center"),
        b.add_text("c_v2", "2.1×", (131, round(base_yc - (2.1 / 5.2) * max_hc - 1.2, 3)), 7, align="center"),
        b.add_text("c_v3", "3.6×", (147, round(base_yc - (3.6 / 5.2) * max_hc - 1.2, 3)), 7, align="center"),
        b.add_text("c_v4", "4.8×", (163, round(base_yc - (4.8 / 5.2) * max_hc - 1.2, 3)), 7, bold=True, align="center"),
        b.add_text("c_x1", "C1", (115, 101.4), 7, align="center"),
        b.add_text("c_x2", "C2", (131, 101.4), 7, align="center"),
        b.add_text("c_x3", "C3", (147, 101.4), 7, align="center"),
        b.add_text("c_x4", "C4", (163, 101.4), 7, bold=True, align="center"),
    ]
    b.add_panel_group_editorial("panel_c", "c", (93.5, 56, 85.5, 48), cc, lyr)

    # --- Panel d: Bioreactor scale-up & downstream TFF / affinity purification (4, 108, 175, 44) ---
    cd: List[str] = [
        b.add_shape_styled("d_bg", "rect", (4, 108), 175, 44, name="Panel d Frame", radius_mm=2, fill="#FAFCFE", stroke="#CBD5E1", stroke_pt=0.6),
        b.add_text("d_title", "Scale-up: micro-bioreactor to continuous fed-batch & TFF / affinity purification", (11.5, 113.2), 8, bold=True),
        b.add_icon("d_seed", ic_seed, (12, 119.0), 16, name="Micro-Bioreactor Seed (10 mL)"),
        b.add_icon("d_fed", ic_fed, (46, 119.0), 16, name="Continuous Fed-Batch Bioreactor"),
        b.add_icon("d_tff", ic_tff, (83, 119.0), 16, name="Tangential Flow Filtration"),
        b.add_icon("d_imac", ic_imac, (120, 119.0), 16, name="IMAC Affinity Column"),
        b.add_icon("d_qc", ic_qc, (156, 119.0), 16, name="Release QC HPLC"),
        b.add_connector_styled("d_c1", "d_seed", "east", "d_fed", "west", "transport", "straight", stroke="slot1", stroke_pt=0.95),
        b.add_connector_styled("d_c2", "d_fed", "east", "d_tff", "west", "transport", "straight", stroke="slot5", stroke_pt=0.95),
        b.add_connector_styled("d_c3", "d_tff", "east", "d_imac", "west", "catalysis", "straight", stroke="slot2", stroke_pt=0.95),
        b.add_connector_styled("d_c4", "d_imac", "east", "d_qc", "west", "catalysis", "straight", stroke="slot3", stroke_pt=0.95),
        b.add_text("d_l1", "Micro-Reactor\n10 mL Seed", (20, 140.2), 7, bold=True, align="center"),
        b.add_text("d_l2", "Fed-Batch\n50 L (18 g/L)", (54, 140.2), 7, bold=True, align="center"),
        b.add_text("d_l3", "TFF 30 kDa\nClarification", (91, 140.2), 7, bold=True, align="center"),
        b.add_text("d_l4", "IMAC Affinity\n≥ 98% Purity", (128, 140.2), 7, bold=True, align="center"),
        b.add_text("d_l5", "SEC-HPLC\nBatch Release", (164, 140.2), 7, bold=True, align="center"),
    ]
    b.add_panel_group_editorial("panel_d", "d", (4, 108, 175, 44), cd, lyr)

    caption = (
        "Closed-loop automated biofoundry for AI-guided Design-Build-Test-Learn (DBTL) biomanufacturing. "
        "(a) AI sequence and metabolic pathway optimization outputting modular SBOL promoter, RBS, and CDS parts "
        "assembled into a parametric B-DNA synthetic operon (130° groove phase, 10.5 bp/turn). "
        "(b) 96-head robotic Golden Gate assembly, microbial chassis transformation, and droplet/96-well "
        "high-throughput screening across 10⁴ pathway variants. "
        "(c) Multi-omic LC-MS/MS metabolite quantification and ¹³C metabolic flux balance modeling driving iterative "
        "active-learning cycles (4.8× titer increase from Cycle 1 to Cycle 4). "
        "(d) Process scale-up from 10 mL micro-bioreactor seeds to 50 L continuous fed-batch fermentation (18 g/L) "
        "followed by 30 kDa tangential flow filtration (TFF), IMAC affinity purification (≥98% purity), and SEC-HPLC release QC."
    )
    return ("v3_synbio_closed_loop_biofoundry.figsmith", "manuscript-plate", b.build(), caption)


def main() -> int:
    catalog = load_hero_catalog()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    builders = [
        build_fig_01_multi_organ_chip,
        build_fig_02_hydrogel_bioprinting,
        build_fig_03_plant_photosynthesis,
        build_fig_04_closed_loop_biofoundry,
    ]

    manifest_entries: List[Dict[str, Any]] = []
    for fn in builders:
        filename, mode, doc, caption = fn(catalog)
        rel_path = f"v3_figures/{filename}"
        out_path = OUT_DIR / filename

        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)

        # Verify exact canonical round-trip
        reloaded = json.loads(out_path.read_text(encoding="utf-8"))
        assert out_path.read_bytes() == to_canonical_bytes(reloaded), f"{filename}: canonical round-trip mismatch"

        # Polish & geometric invariants
        geo = audit_geometry_and_polish(doc, catalog)

        credits = list(doc["attribution"].values())
        zero_attr = all(c["zero_attribution_eligible"] for c in credits)
        has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
        linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})
        sha = hashlib.sha256(canonical_bytes).hexdigest()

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
            "sha256": sha,
            "style": doc["theme"]["paletteId"],
            "title": doc["title"],
            "uniqueCredits": len(credits),
            "zeroAttributionEligible": zero_attr,
        }

        # Strict schema, icon, attribution, provenance, port & canonical byte validation
        val_res = validate_templates.validate_one(out_path, catalog, entry)
        manifest_entries.append(entry)
        print(
            f"PASS {filename} | preset={val_res['preset']} "
            f"({doc['artboard']['widthMm']}x{doc['artboard']['heightMm']} mm) | "
            f"nodes={val_res['nodes']} | icons={val_res['icons']} | credits={val_res['credits']} | "
            f"zeroAttr={val_res['zeroAttr']} | minFont={geo['minFontPt']}pt | "
            f"minStroke={geo['minStrokePt']}pt | overlaps={geo['textOverlaps']} | "
            f"crossings={geo['connectorCrossings']} | bytes={len(canonical_bytes)}"
        )

    MANIFEST_PATH.write_text(json.dumps(manifest_entries, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote manifest: {MANIFEST_PATH} ({len(manifest_entries)} entries) — ALL 4 TEMPLATES VALIDATED WITH 0 ERRORS!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
