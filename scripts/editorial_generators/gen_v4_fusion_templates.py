#!/usr/bin/env python3
"""Generate FigSmith V4 Flagship Data + Schematic CNS Fusion Templates.

Outputs 3 complete, canonical, publication-grade `.figsmith` templates and a
manifest array inside `corpus/templates/v4_fusion/`:
  1. v4_fusion_simpson_cell_subtypes.figsmith (nature-2col, 183 x 118 mm, panels a-c)
  2. v4_fusion_crispr_screen_volcano.figsmith (cell-2col,   174 x 124 mm, panels A-C)
  3. v4_fusion_cart_survival_km.figsmith      (nature-2col, 183 x 122 mm, panels a-c)
  4. manifest_v4_fusion.json                  (3 index.json-compatible metadata records)

Every icon is queried dynamically from `corpus/packs/pack-core-hero.fspack`,
every credit carries exact `sha256_raw`, `sha256_norm`, `sha256_verbatim`,
`ports`, `modifications_history`, and `zero_attribution_eligible: true`,
and every `DataBoundPlotNode` (`type: "data_plot"`) is backed by deterministic
synthetic CSV datasets hashed with real SHA-256 digests and verified for exact
statistical, canonical, and geometric integrity.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_templates import (  # noqa: E402
    JOURNAL_SPECS,
    LICENSE_URLS,
    PALETTES,
    TEMPLATES_DIR,
    SceneBuilder,
    load_hero_catalog,
    to_canonical_bytes,
)
from ingest_common import check_trademark, normalize_spdx  # noqa: E402
from validate_templates import (  # noqa: E402
    BASE_KEYS,
    HASH_RE,
    HEX_RE,
    ID_RE,
    NODE_SCHEMAS,
    OPTIONAL_DOC_KEYS,
    OPTIONAL_NODE_KEYS,
    PAINT_RE,
    REQUIRED_CREDIT_KEYS,
    REQUIRED_DOC_KEYS,
    TINT_HEX_RE,
    parse_no_duplicate_keys,
)

OUT_DIR = TEMPLATES_DIR / "v4_fusion"

# Strict Okabe-Ito CVD-safe palette
OKABE_BLUE = "#0072B2"
OKABE_GREEN = "#009E73"
OKABE_VERMILION = "#D55E00"
OKABE_PURPLE = "#CC79A7"
OKABE_ORANGE = "#E69F00"
OKABE_SKY = "#56B4E9"
# WCAG AA (>= 4.5:1) darkened Okabe-Ito text inks for small 7.5 pt labels on light panels
OKABE_GREEN_TEXT = "#006B4E"
OKABE_VERMILION_TEXT = "#A33E00"
OKABE_PURPLE_TEXT = "#8A2E66"
OKABE_SET = frozenset({
    OKABE_BLUE,
    OKABE_GREEN,
    OKABE_VERMILION,
    OKABE_PURPLE,
    OKABE_ORANGE,
    OKABE_SKY,
})
MUTED_BG = "#94A3B8"
REF_SLATE = "#64748B"

ALLOWED_PLOT_KINDS = frozenset({
    "scatter",
    "volcano",
    "dot_plot",
    "violin_box",
    "kaplan_meier",
    "dose_response",
    "bar_points",
})

ALLOWED_SHAPES = frozenset({"circle", "square", "triangle", "diamond"})


class V4FusionBuilder(SceneBuilder):
    """Canonical V4 scene builder with editorial chrome and DataBoundPlotNode support."""

    def add_text(
        self,
        nid: str,
        text: str,
        origin_mm: Tuple[float, float],
        font_pt: Optional[float] = None,
        layer_id: Optional[str] = None,
        bold: bool = False,
        italic: bool = False,
        ink: str = "stroke",
        align: str = "left",
        runs: Optional[List[Dict[str, Any]]] = None,
        bio_typeset: bool = False,
    ) -> str:
        nid_out = super().add_text(
            nid=nid,
            text=text,
            origin_mm=origin_mm,
            font_pt=font_pt,
            layer_id=layer_id,
            bold=bold,
            italic=italic,
            ink=ink,
            align=align,
            runs=runs,
        )
        if bio_typeset:
            self.nodes[nid_out]["bioTypeset"] = True
        return nid_out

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
        """Clean editorial panel card border, header band, and bold Arimo title."""
        x, y, w, h = frame
        bg = self.add_shape(
            f"{prefix}_bg",
            "rect",
            (round(x + 0.4, 3), round(y + 0.4, 3)),
            round(w - 0.8, 3),
            round(h - 0.8, 3),
            name=f"{prefix} panel background",
            radius_mm=2.0,
            fill=None,
            stroke="#CBD5E1",
            stroke_pt=0.6,
        )
        hdr = self.add_shape(
            f"{prefix}_hdr",
            "rect",
            (round(x + 0.6, 3), round(y + 0.6, 3)),
            round(w - 1.2, 3),
            round(header_h, 3),
            name=f"{prefix} panel header",
            radius_mm=1.6,
            fill="#F8FAFC",
            stroke=None,
            stroke_pt=0.5,
        )
        ttl = self.add_text(
            f"{prefix}_title",
            title,
            (round(x + title_dx, 3), round(y + header_h * 0.68, 3)),
            font_pt=title_pt,
            bold=True,
            ink="#0F172A",
            align="left",
        )
        return [bg, hdr, ttl]

    def add_data_plot(
        self,
        nid: str,
        origin_mm: Tuple[float, float],
        width_mm: float,
        height_mm: float,
        plot_kind: str,
        title: str,
        x_label: str,
        y_label: str,
        series: List[Dict[str, Any]],
        reference_lines: List[Dict[str, Any]],
        x_range: Tuple[float, float],
        y_range: Tuple[float, float],
        source_file: str,
        source_sha256: str,
        show_individuals: bool = True,
        show_legend: bool = True,
        show_trend: bool = False,
        font_size_pt: float = 7.5,
        layer_id: Optional[str] = None,
        name: Optional[str] = None,
    ) -> str:
        assert plot_kind in ALLOWED_PLOT_KINDS, f"Invalid plotKind {plot_kind}"
        assert font_size_pt >= 7.5, f"fontSizePt {font_size_pt} < 7.5"
        assert HASH_RE.match(source_sha256), f"Invalid sourceSha256 {source_sha256}"
        node: Dict[str, Any] = {
            **self._base(nid, name or title),
            "fontSizePt": round(float(font_size_pt), 3),
            "heightMm": round(float(height_mm), 3),
            "originMm": [round(float(origin_mm[0]), 3), round(float(origin_mm[1]), 3)],
            "plotKind": plot_kind,
            "referenceLines": reference_lines,
            "rotationDeg": 0,
            "scale": 1,
            "series": series,
            "showIndividuals": bool(show_individuals),
            "showLegend": bool(show_legend),
            "showTrend": bool(show_trend),
            "sourceFile": source_file,
            "sourceSha256": source_sha256,
            "title": title,
            "type": "data_plot",
            "widthMm": round(float(width_mm), 3),
            "xLabel": x_label,
            "xRange": [round(float(x_range[0]), 3), round(float(x_range[1]), 3)],
            "yLabel": y_label,
            "yRange": [round(float(y_range[0]), 3), round(float(y_range[1]), 3)],
        }
        return self._register(node, layer_id)


# ---------------------------------------------------------------------------
# Deterministic Mathematical Dataset Generators (with real SHA-256 CSV hashing)
# ---------------------------------------------------------------------------
def _pearson_r(xs: List[float], ys: List[float]) -> float:
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return sxy / math.sqrt(sxx * syy)


def _standardize_pair(rng: random.Random, n: int) -> Tuple[List[float], List[float]]:
    """Generate deterministic zero-mean, unit-variance orthogonal vectors (zx, ze)."""
    raw_x = [rng.gauss(0.0, 1.0) for _ in range(n)]
    raw_e = [rng.gauss(0.0, 1.0) for _ in range(n)]
    mx = sum(raw_x) / n
    zx = [v - mx for v in raw_x]
    sx = math.sqrt(sum(v * v for v in zx) / n)
    zx = [v / sx for v in zx]

    me = sum(raw_e) / n
    ze = [v - me for v in raw_e]
    proj = sum(a * b for a, b in zip(zx, ze)) / n
    ze = [b - proj * a for a, b in zip(zx, ze)]
    se = math.sqrt(sum(v * v for v in ze) / n)
    ze = [v / se for v in ze]
    return zx, ze


def _build_simpson_dataset() -> Tuple[Dict[str, List[Dict[str, Any]]], str, str]:
    """Construct exact Simpson's Paradox CD8+ T-cell subtype dataset.

    Within-subtype Pearson correlations:
      - Effector CD8+ (Teff):    r = +0.78
      - Stem-like Memory (Tscm): r = +0.81
      - Exhausted (Tex):         r = +0.74
    Pooled Pearson correlation across all 54 observations:
      - Pooled cohort:           r = -0.64
    """
    rng = random.Random(20260401)
    n_per = 18
    specs = [
        ("effector", "Effector (r = +0.78)", 0.78, -1.0),
        ("stem_memory", "Stem-like Memory (r = +0.81)", 0.81, 0.0),
        ("exhausted", "Exhausted (r = +0.74)", 0.74, 1.0),
    ]
    base_vecs: Dict[str, Tuple[List[float], List[float]]] = {}
    for key, _, _, _ in specs:
        base_vecs[key] = _standardize_pair(rng, n_per)

    sigma_x = 0.62
    sigma_y = 0.78
    mean_x0 = 4.5
    mean_y0 = 5.0
    delta_x = 2.15

    def make_groups(delta_y: float) -> Dict[str, List[Tuple[float, float]]]:
        out: Dict[str, List[Tuple[float, float]]] = {}
        for key, _, r_t, d in specs:
            zx, ze = base_vecs[key]
            mx = mean_x0 + d * delta_x
            my = mean_y0 - d * delta_y
            s_comp = math.sqrt(1.0 - r_t * r_t)
            pts = [
                (
                    round(mx + sigma_x * x, 3),
                    round(my + sigma_y * (r_t * x + s_comp * e), 3),
                )
                for x, e in zip(zx, ze)
            ]
            out[key] = pts
        return out

    # Solve delta_y by bisection so pooled Pearson r hits -0.6400 exactly
    lo, hi = 0.5, 3.5
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        groups = make_groups(mid)
        all_x = [p[0] for pts in groups.values() for p in pts]
        all_y = [p[1] for pts in groups.values() for p in pts]
        r_pool = _pearson_r(all_x, all_y)
        if r_pool > -0.64:
            lo = mid
        else:
            hi = mid

    groups = make_groups(0.5 * (lo + hi))
    all_x = [p[0] for pts in groups.values() for p in pts]
    all_y = [p[1] for pts in groups.values() for p in pts]
    pooled_r = _pearson_r(all_x, all_y)
    assert abs(pooled_r - (-0.64)) < 0.002, f"Pooled r={pooled_r:.4f} != -0.64"

    series_points: Dict[str, List[Dict[str, Any]]] = {}
    csv_lines = ["sample_id,subtype,activation_score_au,cytolytic_potency_au"]
    idx = 1
    for key, _, r_t, _ in specs:
        pts = groups[key]
        r_obs = _pearson_r([p[0] for p in pts], [p[1] for p in pts])
        assert abs(r_obs - r_t) < 0.002, f"{key} r={r_obs:.4f} != {r_t}"
        series_points[key] = [{"x": x, "y": y} for x, y in pts]
        for x, y in pts:
            csv_lines.append(f"CD8_{idx:03d},{key},{x:.3f},{y:.3f}")
            idx += 1

    csv_text = "\n".join(csv_lines) + "\n"
    sha_hex = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
    return series_points, csv_text, sha_hex


def _build_crispr_volcano_dataset() -> Tuple[
    List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], str, str
]:
    """Construct realistic genome-wide CRISPR-Cas9 screen volcano dataset (212 genes)."""
    rng = random.Random(20260402)
    ns_pts: List[Dict[str, Any]] = []
    csv_lines = ["gene,category,log2fc,neg_log10_fdr,highlight"]

    # 126 sub-threshold neutral background genes forming a broad organic volcano base
    for i in range(126):
        x = rng.gauss(0.0, 0.82)
        x = round(max(-2.55, min(2.55, x)), 3)
        # Mild upward arch with realistic variance, strictly below BH FDR = 0.05 (y < 1.28)
        base_y = 0.14 + 0.28 * (abs(x) ** 1.15) + rng.expovariate(3.6)
        y = round(min(1.26, max(0.05, base_y)), 3)
        ns_pts.append({"x": x, "y": y})
        csv_lines.append(f"GENE_BG_{i+1:03d},not_significant,{x:.3f},{y:.3f},false")

    # 34 low-effect central-chimney genes (|log2FC| < 0.96, BH FDR < 0.05 but below |log2FC| cutoff)
    for i in range(34):
        x = rng.gauss(0.0, 0.44)
        x = round(max(-0.94, min(0.94, x)), 3)
        y = round(min(3.15, max(1.33, 1.34 + rng.expovariate(1.9) + 0.35 * abs(x))), 3)
        ns_pts.append({"x": x, "y": y})
        csv_lines.append(f"GENE_BG_{126+i+1:03d},not_significant,{x:.3f},{y:.3f},false")

    # Enriched resistance hits (x > 1.0, y > 1.301): authentic IFN-gamma / MHC-I / death-receptor
    # CTL resistance genes (Patel 2017 Nature, Kearney 2018 Sci Immunol, Lawson 2020 Nature)
    enriched_named = [
        ("IFNGR1", 3.12, 7.05, True),
        ("JAK1", 2.28, 6.20, True),
        ("B2M", 2.96, 5.05, True),
        ("STAT1", 1.82, 4.95, False),
        ("CASP8", 2.05, 4.42, False),
        ("JAK2", 2.68, 4.18, False),
        ("IFNGR2", 1.58, 3.92, False),
        ("TAP1", 2.46, 3.58, False),
        ("FADD", 1.68, 3.36, False),
        ("TAP2", 1.36, 3.18, False),
        ("HLA-A", 2.14, 2.86, False),
        ("IRF1", 1.28, 2.48, False),
        ("APLNR", 1.72, 2.34, False),
        ("NLRC5", 2.52, 2.12, False),
        ("PSMB8", 1.88, 1.82, False),
        ("TAPBP", 1.18, 1.66, False),
        ("CALR", 2.24, 1.58, False),
        ("ERAP1", 1.46, 2.02, False),
        ("PSMB9", 1.98, 2.56, False),
        ("PDIA3", 1.62, 1.52, False),
        ("RFX5", 2.32, 3.14, False),
        ("RFXAP", 1.44, 3.56, False),
        ("RFXANK", 1.22, 2.84, False),
        ("PSME1", 2.06, 1.48, False),
        ("MYD88", 1.34, 1.48, False),
        ("STAT2", 1.12, 2.14, False),
    ]
    enriched_pts: List[Dict[str, Any]] = []
    for gene, x, y, hl in enriched_named:
        pt: Dict[str, Any] = {"x": x, "y": y}
        if hl:
            pt["label"] = gene
            pt["highlight"] = True
            pt["size"] = 3.2
        enriched_pts.append(pt)
        csv_lines.append(f"{gene},enriched,{x:.3f},{y:.3f},{str(hl).lower()}")

    # Depleted sensitizer hits (x < -1.0, y > 1.301): authentic CTL / IFN-gamma KO sensitizers
    # (PTPN2, ADAR, SETDB1, TBK1, TRAF2, BIRC2, RNF31, RBCK1, STUB1, CMTM6, CFLAR, SOCS1)
    depleted_named = [
        ("PTPN2", -3.08, 6.75, True),
        ("ADAR", -2.38, 5.45, True),
        ("SETDB1", -2.64, 4.58, False),
        ("RBCK1", -1.42, 4.28, False),
        ("RNF31", -1.68, 3.74, False),
        ("TBK1", -2.28, 3.42, False),
        ("STUB1", -1.78, 3.24, False),
        ("BIRC2", -1.86, 2.88, False),
        ("TRAF2", -2.44, 2.68, False),
        ("CMTM6", -2.68, 2.62, False),
        ("OTULIN", -1.28, 2.64, False),
        ("FITM2", -2.05, 2.12, False),
        ("ATG12", -1.54, 1.94, False),
        ("PRMT1", -1.18, 1.82, False),
        ("KDM1A", -1.38, 1.54, False),
        ("CFLAR", -2.74, 2.94, False),
        ("SHARPIN", -1.64, 2.38, False),
        ("IKBKG", -1.24, 3.16, False),
        ("RELA", -1.48, 2.74, False),
        ("SOCS3", -2.18, 1.56, False),
        ("SOCS1", -1.78, 1.62, False),
        ("ARID2", -2.56, 2.04, False),
        ("PBRM1", -1.82, 2.26, False),
        ("BRD7", -1.14, 1.44, False),
        ("MAP3K7", -1.62, 1.42, False),
        ("RIPK1", -1.32, 2.18, False),
    ]
    depleted_pts: List[Dict[str, Any]] = []
    for gene, x, y, hl in depleted_named:
        pt = {"x": x, "y": y}
        if hl:
            pt["label"] = gene
            pt["highlight"] = True
            pt["size"] = 3.2
        depleted_pts.append(pt)
        csv_lines.append(f"{gene},depleted,{x:.3f},{y:.3f},{str(hl).lower()}")

    csv_text = "\n".join(csv_lines) + "\n"
    sha_hex = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
    return ns_pts, enriched_pts, depleted_pts, csv_text, sha_hex


def _build_crispr_validation_dataset() -> Tuple[List[Dict[str, Any]], str, str]:
    """Construct orthogonal sgRNA validation dataset (n = 6 biological replicates per sgRNA).

    Ordered resistance -> control -> sensitizer so the right-hand space above y = 50% stays open
    for the '50% sgNTC' dashed baseline label with zero bar/label collision.
    """
    conditions = [
        ("sg_ifngr1", "sgIFNGR1", OKABE_VERMILION, "triangle", 1.0, [85.8, 88.4, 91.2, 87.6, 93.4, 90.6]),
        ("sg_jak1", "sgJAK1", OKABE_ORANGE, "circle", 2.0, [78.4, 81.2, 84.6, 79.8, 85.2, 82.8]),
        ("sg_ntc", "sgNTC", OKABE_SKY, "circle", 3.0, [47.2, 49.6, 51.4, 48.5, 52.8, 50.5]),
        ("sg_adar", "sgADAR", OKABE_GREEN, "diamond", 4.0, [25.2, 27.6, 30.4, 26.8, 29.5, 28.5]),
        ("sg_ptpn2", "sgPTPN2", OKABE_BLUE, "square", 5.0, [19.4, 21.8, 24.1, 20.6, 25.3, 23.2]),
    ]
    series_list: List[Dict[str, Any]] = []
    csv_lines = ["condition,replicate,x_index,relative_survival_pct,group_mean,group_sd"]
    for sid, label, color, shape, x_pos, vals in conditions:
        n = len(vals)
        mean_v = sum(vals) / n
        sd_v = math.sqrt(sum((v - mean_v) ** 2 for v in vals) / (n - 1))
        y_lo = round(max(0.0, mean_v - sd_v), 3)
        y_hi = round(min(115.0, mean_v + sd_v), 3)
        pts: List[Dict[str, Any]] = []
        # Exact shared x_pos per condition so render_bar_points groups all n=6 biological
        # replicates into one summary bar + mean +/- SD error bar + deterministically jittered dots.
        for r_idx, v in enumerate(vals, start=1):
            pt: Dict[str, Any] = {
                "x": round(x_pos, 3),
                "y": round(v, 3),
                "yLow": y_lo,
                "yHigh": y_hi,
            }
            pts.append(pt)
            csv_lines.append(f"{label},{r_idx},{x_pos:.1f},{v:.3f},{mean_v:.3f},{sd_v:.3f}")
        series_list.append({
            "color": color,
            "id": sid,
            "label": label,
            "points": pts,
            "shape": shape,
        })

    csv_text = "\n".join(csv_lines) + "\n"
    sha_hex = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
    return series_list, csv_text, sha_hex


def _km_loglog_ci_pct(surv: float, greenwood_sum: float) -> Optional[Tuple[float, float]]:
    """Kalbfleisch-Prentice complementary log-log 95% CI in percent (strictly bounded in (0, 100))."""
    if surv >= 1.0:
        return (100.0, 100.0)
    if surv <= 0.0:
        return None
    if greenwood_sum <= 0.0:
        p = round(surv * 100.0, 3)
        return (p, p)
    ln_s = math.log(surv)
    se_ll = math.sqrt(greenwood_sum) / abs(ln_s)
    z = 1.959963984540054
    lo = (surv ** math.exp(z * se_ll)) * 100.0
    hi = (surv ** math.exp(-z * se_ll)) * 100.0
    return (round(max(0.0, lo), 3), round(min(100.0, hi), 3))


def _km_curve_from_events(
    event_times: List[Tuple[float, int]],
    max_day: float = 90.0,
) -> List[Dict[str, Any]]:
    """Compute exact Kaplan-Meier step survival + Kalbfleisch-Prentice log-log 95% CI (%) with censoring ticks.

    Emits one point per unique event/censor time because `render_kaplan_meier` draws the
    right-continuous horizontal-then-vertical step segments automatically and renders
    vertical censoring ticks on points with `highlight: true`.
    """
    ordered = sorted(event_times, key=lambda t: t[0])
    n_at_risk = len(ordered)
    surv = 1.0
    greenwood_sum = 0.0

    pts: List[Dict[str, Any]] = [{"x": 0, "y": 100, "yLow": 100, "yHigh": 100}]
    i = 0
    while i < len(ordered):
        t = ordered[i][0]
        d = 0
        c = 0
        while i < len(ordered) and ordered[i][0] == t:
            if ordered[i][1] == 1:
                d += 1
            else:
                c += 1
            i += 1
        if d > 0:
            if n_at_risk > d:
                greenwood_sum += d / (n_at_risk * (n_at_risk - d))
            surv *= (n_at_risk - d) / n_at_risk
            pt: Dict[str, Any] = {"x": round(t, 3), "y": round(surv * 100.0, 3)}
            ci = _km_loglog_ci_pct(surv, greenwood_sum)
            if ci is not None:
                pt["yLow"], pt["yHigh"] = ci[0], ci[1]
            pts.append(pt)
        elif c > 0 and surv > 0:
            pt = {"highlight": True, "x": round(t, 3), "y": round(surv * 100.0, 3)}
            ci = _km_loglog_ci_pct(surv, greenwood_sum)
            if ci is not None:
                pt["yLow"], pt["yHigh"] = ci[0], ci[1]
            pts.append(pt)
        n_at_risk -= (d + c)

    if pts[-1]["x"] < max_day and surv > 0:
        pt = {"x": round(max_day, 3), "y": round(surv * 100.0, 3)}
        ci = _km_loglog_ci_pct(surv, greenwood_sum)
        if ci is not None:
            pt["yLow"], pt["yHigh"] = ci[0], ci[1]
        pts.append(pt)
    return pts


def _build_cart_km_dataset() -> Tuple[List[Dict[str, Any]], str, str]:
    """Construct preclinical xenograft Kaplan-Meier survival dataset (n = 12 mice/arm)."""
    arms = [
        (
            "vehicle",
            "Vehicle (med. 24 d)",
            OKABE_VERMILION,
            "triangle",
            [(14, 1), (17, 1), (19, 1), (21, 1), (23, 1), (24, 1), (26, 1), (28, 1), (31, 1), (34, 1), (37, 1), (41, 1)],
        ),
        (
            "conv_cart",
            "Conv. CAR-T (med. 46 d)",
            OKABE_ORANGE,
            "square",
            [(28, 1), (33, 1), (38, 1), (41, 1), (44, 1), (46, 1), (52, 1), (58, 1), (66, 1), (74, 0), (82, 0), (90, 0)],
        ),
        (
            "logic_cart",
            "Logic CAR-T (med. NR)",
            OKABE_BLUE,
            "circle",
            [(48, 1), (64, 1), (78, 0), (84, 0), (90, 0), (90, 0), (90, 0), (90, 0), (90, 0), (90, 0), (90, 0), (90, 0)],
        ),
    ]
    series_list: List[Dict[str, Any]] = []
    csv_lines = ["arm,mouse_id,day,event_status"]
    for sid, label, color, shape, events in arms:
        pts = _km_curve_from_events(events, max_day=90.0)
        series_list.append({
            "color": color,
            "id": sid,
            "label": label,
            "points": pts,
            "shape": shape,
        })
        for idx, (day, status) in enumerate(events, start=1):
            csv_lines.append(f"{sid},M{idx:02d},{day},{status}")

    csv_text = "\n".join(csv_lines) + "\n"
    sha_hex = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
    return series_list, csv_text, sha_hex


def _build_cart_dose_response_dataset() -> Tuple[List[Dict[str, Any]], str, str]:
    """Construct ex vivo cytotoxicity dose-response curves with real n = 4 human donor replicate rows."""
    et_ratios = [0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0]
    rng = random.Random(20260403)

    def hill(et: float, bottom: float, top: float, ec50: float, slope: float) -> float:
        return bottom + (top - bottom) / (1.0 + (ec50 / et) ** slope)

    arm_specs = [
        ("logic_ab_pos", "Logic CAR-T (Ag A+B+)", OKABE_BLUE, "circle", 3.5, 95.5, 0.48, 1.45, 3.4),
        ("conv_ab_pos", "Conv. CAR-T (Ag A+B+)", OKABE_GREEN, "square", 3.0, 86.0, 1.25, 1.30, 3.8),
        ("logic_self_pos", "Logic CAR-T (Self+ spared)", OKABE_PURPLE, "triangle", 2.0, 11.0, 4.50, 0.90, 1.6),
    ]

    # Realistic zero-mean donor random effects across 4 human donors so SD varies biologically
    # with signal level (heteroscedastic binomial-like variance) rather than constant scalar SD.
    donor_shifts = [-1.15, -0.35, +0.45, +1.05]

    series_list: List[Dict[str, Any]] = []
    csv_lines = ["arm,donor_id,et_ratio,log10_et,lysis_pct"]
    for sid, label, color, shape, bot, top, ec50, slp, base_sd in arm_specs:
        pts: List[Dict[str, Any]] = []
        for et in et_ratios:
            lx = round(math.log10(et), 3)
            mu = hill(et, bot, top, ec50, slp)
            # Variance peaks near EC50 (~50% lysis) and tightens near 0% and 100% floors/ceilings
            local_sd = base_sd * (0.55 + 0.90 * math.sqrt(max(0.02, (mu / 100.0) * (1.0 - mu / 100.0)) * 4.0))
            for d_idx, d_shift in enumerate(donor_shifts, start=1):
                y_val = round(max(0.5, min(99.5, mu + d_shift * local_sd + rng.gauss(0.0, 0.45))), 3)
                pts.append({"x": lx, "y": y_val})
                csv_lines.append(f"{sid},D{d_idx:02d},{et:.2f},{lx:.3f},{y_val:.3f}")
        series_list.append({
            "color": color,
            "id": sid,
            "label": label,
            "points": pts,
            "shape": shape,
        })

    csv_text = "\n".join(csv_lines) + "\n"
    sha_hex = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
    return series_list, csv_text, sha_hex


# ---------------------------------------------------------------------------
# Plate 1: Simpson's Paradox Across CD8+ T-Cell Subtypes (Nature 2-col, 183x118 mm)
# ---------------------------------------------------------------------------
def build_plate_01(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any], Dict[str, str]]:
    b = V4FusionBuilder(
        cat,
        document_id="v4_fusion_simpson_cell_subtypes",
        title="Simpson's paradox in CD8+ T-cell activation versus cytolytic potency",
        preset="nature-2col",
        height_mm=118.0,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c"],
    )
    lyr = b.add_layer("content", "Nature 2-Col Data-Schematic Fusion")

    # Panel a (4, 4, 175, 42): 3 CD8+ T-cell functional states stratified comparison (NO inverted lineage arrows)
    fa = (4.0, 4.0, 175.0, 42.0)
    ca = b.add_panel_chrome("a", fa, "CD8+ T-cell functional state stratification (independent cohort subsets)", title_pt=8.5, title_dx=8.0, header_h=8.5)
    ca += [
        # Card 1: Effector CD8+ T cell
        b.add_shape("a_card_eff", "rect", (7.5, 14.5), 50.0, 29.0, name="Effector CD8+ card", radius_mm=1.8, fill="#F8FAFC", stroke=OKABE_GREEN, stroke_pt=1.0),
        b.add_icon("a_ic_eff", "fs_ed_cd8_t_cell", (10.5, 18.0), 13.0, name="Effector CD8+ T cell"),
        b.add_text("a_t_eff_1", "Effector (Teff)", (26.0, 21.5), 8.0, bold=True, ink="#0F172A", align="left"),
        b.add_text("a_t_eff_2", "GZMB · PRF1 high", (26.0, 26.8), 7.5, ink="#334155", align="left", bio_typeset=True),
        b.add_text("a_t_eff_3", "High basal lysis", (26.0, 32.0), 7.5, ink="#0F172A", align="left"),
        b.add_text("a_t_eff_4", "Within r = +0.78", (32.5, 40.5), 7.5, bold=True, ink=OKABE_GREEN_TEXT, align="center"),

        # Card 2: Stem-like Memory CD8+ T cell
        b.add_shape("a_card_scm", "rect", (66.5, 14.5), 50.0, 29.0, name="Stem-like Memory card", radius_mm=1.8, fill="#F8FAFC", stroke=OKABE_BLUE, stroke_pt=1.0),
        b.add_icon("a_ic_scm", "fs_ed_imm2_tex_tscm_stem_cell_memory", (69.5, 18.0), 13.0, name="Stem-like Memory CD8+ T cell"),
        b.add_text("a_t_scm_1", "Stem-like (Tscm)", (85.0, 21.5), 8.0, bold=True, ink="#0F172A", align="left"),
        b.add_text("a_t_scm_2", "TCF7 · CCR7 high", (85.0, 26.8), 7.5, ink="#334155", align="left", bio_typeset=True),
        b.add_text("a_t_scm_3", "Mid basal lysis", (85.0, 32.0), 7.5, ink="#0F172A", align="left"),
        b.add_text("a_t_scm_4", "Within r = +0.81", (91.5, 40.5), 7.5, bold=True, ink=OKABE_BLUE, align="center"),

        # Card 3: Terminally Exhausted CD8+ T cell
        b.add_shape("a_card_tex", "rect", (125.5, 14.5), 50.0, 29.0, name="Exhausted Tex card", radius_mm=1.8, fill="#F8FAFC", stroke=OKABE_VERMILION, stroke_pt=1.0),
        b.add_icon("a_ic_tex", "fs_ed_imm2_tex_terminal_tox_pd1_tim3", (128.5, 18.0), 13.0, name="Terminally Exhausted CD8+ T cell"),
        b.add_text("a_t_tex_1", "Exhausted (Tex)", (144.0, 21.5), 8.0, bold=True, ink="#0F172A", align="left"),
        b.add_text("a_t_tex_2", "TOX · PDCD1 high", (144.0, 26.8), 7.5, ink="#334155", align="left", bio_typeset=True),
        b.add_text("a_t_tex_3", "Low basal lysis", (144.0, 32.0), 7.5, ink="#0F172A", align="left"),
        b.add_text("a_t_tex_4", "Within r = +0.74", (150.5, 40.5), 7.5, bold=True, ink=OKABE_VERMILION_TEXT, align="center"),
    ]
    b.add_panel_group("panel_a", "a", fa, ca, lyr, name="Panel a: CD8+ T-Cell Functional States")

    # Deterministic Simpson's Paradox dataset
    simpson_pts, simpson_csv, simpson_sha = _build_simpson_dataset()
    pooled_pts = (
        simpson_pts["effector"] + simpson_pts["stem_memory"] + simpson_pts["exhausted"]
    )

    # Panel b (4, 50, 85.5, 64): Pooled negative association (r = −0.64)
    fb = (4.0, 50.0, 85.5, 64.0)
    cb = b.add_panel_chrome("b", fb, "Pooled association (r = −0.64, synthetic)", title_pt=8.0, title_dx=8.0, header_h=8.5)
    cb.append(
        b.add_data_plot(
            nid="b_plot_pooled",
            origin_mm=(6.5, 60.5),
            width_mm=80.5,
            height_mm=51.0,
            plot_kind="scatter",
            title="Pooled CD8+ Cohort (Synthetic, n = 54, r = −0.64)",
            x_label="Chronic Antigen Exposure Score (a.u.)",
            y_label="Cytolytic Potency Index (a.u.)",
            series=[
                {
                    "color": OKABE_BLUE,
                    "id": "pooled_cd8",
                    "label": "Pooled CD8+ (r = −0.64)",
                    "points": pooled_pts,
                    "shape": "circle",
                }
            ],
            reference_lines=[
                {
                    "axis": "y",
                    "color": REF_SLATE,
                    "dashed": True,
                    "label": "Cohort median",
                    "value": 5.0,
                }
            ],
            x_range=(0.0, 9.0),
            y_range=(0.0, 10.0),
            source_file="simpson_cd8_subtypes_data.csv",
            source_sha256=simpson_sha,
            show_individuals=True,
            show_legend=True,
            show_trend=True,
            font_size_pt=7.5,
            name="Pooled Simpson's Paradox Scatter Plot",
        )
    )
    b.add_panel_group("panel_b", "b", fb, cb, lyr, name="Panel b: Pooled Association")

    # Panel c (93.5, 50, 85.5, 64): Stratified positive associations (r = +0.78, +0.81, +0.74)
    fc = (93.5, 50.0, 85.5, 64.0)
    cc = b.add_panel_chrome("c", fc, "Subtype stratification (r > 0, synth.)", title_pt=8.0, title_dx=8.0, header_h=8.5)
    cc.append(
        b.add_data_plot(
            nid="c_plot_stratified",
            origin_mm=(96.0, 60.5),
            width_mm=80.5,
            height_mm=51.0,
            plot_kind="scatter",
            title="Subtype-Stratified CD8+ States (Synthetic, n = 18/state)",
            x_label="Chronic Antigen Exposure Score (a.u.)",
            y_label="Cytolytic Potency Index (a.u.)",
            series=[
                {
                    "color": OKABE_GREEN,
                    "id": "effector",
                    "label": "Effector (r = +0.78)",
                    "points": simpson_pts["effector"],
                    "shape": "square",
                },
                {
                    "color": OKABE_BLUE,
                    "id": "stem_memory",
                    "label": "Stem-like (r = +0.81)",
                    "points": simpson_pts["stem_memory"],
                    "shape": "circle",
                },
                {
                    "color": OKABE_VERMILION,
                    "id": "exhausted",
                    "label": "Exhausted (r = +0.74)",
                    "points": simpson_pts["exhausted"],
                    "shape": "triangle",
                },
            ],
            reference_lines=[
                {
                    "axis": "y",
                    "color": REF_SLATE,
                    "dashed": True,
                    "label": "Cohort median",
                    "value": 5.0,
                }
            ],
            x_range=(0.0, 9.0),
            y_range=(0.0, 10.0),
            source_file="simpson_cd8_subtypes_data.csv",
            source_sha256=simpson_sha,
            show_individuals=True,
            show_legend=True,
            show_trend=True,
            font_size_pt=7.5,
            name="Stratified CD8+ Subtypes Scatter Plot",
        )
    )
    b.add_panel_group("panel_c", "c", fc, cc, lyr, name="Panel c: Stratified Subtypes")

    caption = (
        "Simpson's paradox across CD8+ T-cell functional states (synthetic demonstration dataset). "
        "(a) Stratified cohort overview comparing Effector (Teff; GZMB, PRF1), Stem-like Memory (Tscm; TCF7, CCR7), and Terminally Exhausted (Tex; TOX, PDCD1) CD8+ T-cell subsets with distinct basal cytolytic setpoints. "
        "(b) Synthetic pooled scatter plot across n = 54 observations showing an apparent negative association between chronic antigen exposure score and cytolytic potency (Pearson r = -0.64) before stratifying by functional subset. "
        "(c) Within-subtype stratification across the same n = 54 synthetic observations (n = 18 per subset; Okabe-Ito color and shape encoding) reverses the association slope in every functional state (Effector r = +0.78, Stem-like Memory r = +0.81, Exhausted r = +0.74)."
    )
    csv_map = {"simpson_cd8_subtypes_data.csv": simpson_csv}
    return ("v4_fusion_simpson_cell_subtypes.figsmith", "manuscript-plate", caption, b.build(), csv_map)


# ---------------------------------------------------------------------------
# Plate 2: Genome-Wide CRISPR-Cas9 Pooled Screen (Cell 2-col, 174x124 mm)
# ---------------------------------------------------------------------------
def build_plate_02(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any], Dict[str, str]]:
    b = V4FusionBuilder(
        cat,
        document_id="v4_fusion_crispr_screen_volcano",
        title="Genome-wide CRISPR-Cas9 pooled perturbation screen and hit validation",
        preset="cell-2col",
        height_mm=124.0,
        palette="okabe-ito",
        caption_panel_refs=["A", "B", "C"],
    )
    lyr = b.add_layer("content", "Cell 2-Col CRISPR Fusion Plate")

    # Panel A (4, 4, 166, 42): 4-step CRISPR-Cas9 pooled screen schematic
    fa = (4.0, 4.0, 166.0, 42.0)
    ca = b.add_panel_chrome("a", fa, "Genome-wide CRISPR-Cas9 pooled perturbation workflow", title_pt=8.5, title_dx=9.5, header_h=8.5)
    ca += [
        b.add_icon("a_sgrna", "fs_ed_sgrna_hairpin", (14.0, 15.5), 14.0, name="Pooled sgRNA plasmid library"),
        b.add_icon("a_lenti", "fs_ed_lentivirus_vector", (56.0, 15.5), 14.0, name="Lentiviral library transduction"),
        b.add_icon("a_flask", "fs_studio_t75_culture_flask", (98.0, 15.5), 14.0, name="Phenotypic selection culture"),
        b.add_icon("a_ngs", "fs_studio_benchtop_sequencer", (140.0, 15.5), 14.0, name="NGS sgRNA amplicon readout"),

        b.add_connector("a_c1", "a_sgrna", "east", "a_lenti", "west", "activation", "straight", "#111827", 0.9),
        b.add_connector("a_c2", "a_lenti", "east", "a_flask", "west", "activation", "straight", OKABE_BLUE, 0.9),
        b.add_connector("a_c3", "a_flask", "east", "a_ngs", "west", "activation", "straight", OKABE_GREEN, 0.9),

        b.add_text("a_l1a", "sgRNA library", (21.0, 34.5), 8.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("a_l1b", "76k guides · 4/gene", (21.0, 39.8), 7.5, ink="#334155", align="center"),
        b.add_text("a_l2a", "Lentiviral transduction", (63.0, 34.5), 8.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("a_l2b", "MOI 0.3 · 500x cov.", (63.0, 39.8), 7.5, ink="#334155", align="center"),
        b.add_text("a_l3a", "Phenotypic selection", (105.0, 34.5), 8.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("a_l3b", "CTL / IFN-γ · 14 d", (105.0, 39.8), 7.5, ink="#334155", align="center"),
        b.add_text("a_l4a", "NGS readout", (147.0, 34.5), 8.0, bold=True, ink="#0F172A", align="center"),
        b.add_text("a_l4b", "MAGeCK MLE · BH FDR", (147.0, 39.8), 7.5, ink="#334155", align="center"),
    ]
    b.add_panel_group("panel_a", "A", fa, ca, lyr, name="Panel A: Pooled CRISPR Screen Workflow")

    # Panel B (4, 50, 92, 70): Publication-grade Volcano DataBoundPlotNode (fontSizePt=8.6 for cell-2col >=7 pt floor!)
    ns_pts, enr_pts, dep_pts, vol_csv, vol_sha = _build_crispr_volcano_dataset()
    fb = (4.0, 50.0, 92.0, 70.0)
    cb = b.add_panel_chrome("b", fb, "CRISPR volcano: PTPN2, ADAR, IFNGR1, JAK1", title_pt=7.5, title_dx=9.5, header_h=8.5)
    b.nodes["b_title"]["bioTypeset"] = True
    cb.append(
        b.add_data_plot(
            nid="b_plot_volcano",
            origin_mm=(6.5, 60.5),
            width_mm=87.0,
            height_mm=57.0,
            plot_kind="volcano",
            title="Perturbation Hits (Synthetic, BH FDR < 0.05)",
            x_label="log2 Fold Change (Selected / Input)",
            y_label="-log10(BH-adjusted FDR)",
            series=[
                {
                    "color": MUTED_BG,
                    "id": "not_significant",
                    "label": "Not significant",
                    "points": ns_pts,
                    "shape": "circle",
                },
                {
                    "color": OKABE_VERMILION,
                    "id": "enriched_resistance",
                    "label": "Enriched resistance",
                    "points": enr_pts,
                    "shape": "circle",
                },
                {
                    "color": OKABE_BLUE,
                    "id": "depleted_sensitizer",
                    "label": "Depleted sensitizer",
                    "points": dep_pts,
                    "shape": "diamond",
                },
            ],
            reference_lines=[
                {
                    "axis": "y",
                    "color": REF_SLATE,
                    "dashed": True,
                    "label": "FDR = 0.05",
                    "value": 1.301,
                },
                {
                    "axis": "x",
                    "color": REF_SLATE,
                    "dashed": True,
                    "label": "FC = -1",
                    "value": -1.0,
                },
                {
                    "axis": "x",
                    "color": REF_SLATE,
                    "dashed": True,
                    "label": "FC = +1",
                    "value": 1.0,
                },
            ],
            x_range=(-4.0, 4.0),
            y_range=(0.0, 8.0),
            source_file="crispr_screen_volcano_mageck.csv",
            source_sha256=vol_sha,
            show_individuals=True,
            show_legend=True,
            show_trend=False,
            font_size_pt=8.6,
            name="CRISPR Screen Volcano Plot",
        )
    )
    b.add_panel_group("panel_b", "B", fb, cb, lyr, name="Panel B: CRISPR Screen Volcano")

    # Panel C (100, 50, 70, 70): Orthogonal sgRNA Validation (bar_points, n = 6/sgRNA, mean +/- SD)
    val_series, val_csv, val_sha = _build_crispr_validation_dataset()
    fc = (100.0, 50.0, 70.0, 70.0)
    cc = b.add_panel_chrome("c", fc, "Orthogonal sgRNA validation", title_pt=8.0, title_dx=9.5, header_h=8.5)
    cc.append(
        b.add_data_plot(
            nid="c_plot_validation",
            origin_mm=(102.5, 60.5),
            width_mm=65.0,
            height_mm=57.0,
            plot_kind="bar_points",
            title="KO Survival (Synthetic, n = 6 / sgRNA)",
            x_label="sgRNA Condition",
            y_label="Relative Survival (%)",
            series=val_series,
            reference_lines=[
                {
                    "axis": "y",
                    "color": REF_SLATE,
                    "dashed": True,
                    "label": "50% sgNTC",
                    "value": 50.0,
                }
            ],
            x_range=(0.4, 5.6),
            y_range=(0.0, 115.0),
            source_file="crispr_orthogonal_validation_n6.csv",
            source_sha256=val_sha,
            show_individuals=True,
            show_legend=False,
            show_trend=False,
            font_size_pt=8.6,
            name="Orthogonal sgRNA Validation Bar-Points Plot",
        )
    )
    b.add_panel_group("panel_c", "C", fc, cc, lyr, name="Panel C: Orthogonal Validation")

    caption = (
        "Genome-wide CRISPR-Cas9 pooled perturbation screen and orthogonal hit validation (synthetic dataset). "
        "(A) End-to-end pooled screening pipeline from 76,000-guide sgRNA plasmid library through lentiviral transduction (MOI 0.3, 500x representation), 14-day CTL/IFN-gamma phenotypic selection, and NGS sgRNA readout analyzed by MAGeCK. "
        "(B) Publication volcano plot displaying synthetic log2 fold change versus -log10(BH-adjusted FDR) with FDR = 0.05 (y = 1.301) and |log2FC| = 1.0 reference thresholds, highlighting CTL/IFN-gamma resistance hits (IFNGR1, JAK1, B2M, plus CASP8/FADD; Okabe-Ito vermilion) and sensitizer hits (PTPN2, ADAR, plus STUB1/CMTM6/SETDB1; Okabe-Ito blue) over muted background genes. "
        "(C) Orthogonal single-guide validation across n = 6 synthetic biological replicates per sgRNA showing individual replicate points and mean +/- SD error bars confirming resistance enrichment (sgIFNGR1, sgJAK1) and sensitizer depletion (sgADAR, sgPTPN2) relative to non-targeting control (sgNTC)."
    )
    csv_map = {
        "crispr_screen_volcano_mageck.csv": vol_csv,
        "crispr_orthogonal_validation_n6.csv": val_csv,
    }
    return ("v4_fusion_crispr_screen_volcano.figsmith", "workflow", caption, b.build(), csv_map)


# ---------------------------------------------------------------------------
# Plate 3: Logic-Gated AND/NOT CAR-T Synapse & Survival (Nature 2-col, 183x122 mm)
# ---------------------------------------------------------------------------
def build_plate_03(cat: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str, Dict[str, Any], Dict[str, str]]:
    b = V4FusionBuilder(
        cat,
        document_id="v4_fusion_cart_survival_km",
        title="Logic-gated AND/NOT CAR-T immune synapse, survival, and cytotoxicity",
        preset="nature-2col",
        height_mm=122.0,
        palette="okabe-ito",
        caption_panel_refs=["a", "b", "c"],
    )
    lyr = b.add_layer("content", "Nature 2-Col CAR-T Fusion Plate")

    # Panel a (4, 4, 175, 46): Biologically faithful AND/NOT CAR-T immune synapse schematic
    # Ag A + Ag B -> AND-gate ITAM activation -> Tumor lysis; Self-Ag -> NOT iCAR (PDCD1 ITIM) -| Tumor lysis
    # Zero connectors cross the lipid bilayer!
    fa = (4.0, 4.0, 175.0, 46.0)
    ca = b.add_panel_chrome("a", fa, "Logic-gated AND/NOT CAR-T immune synapse mechanism", title_pt=8.5, title_dx=8.0, header_h=8.5)
    ca += [
        # Left membrane zone: CAR-T lipid bilayer with 3 docked US-Gov-PD receptors (all have membrane_mid)
        b.add_membrane(
            "a_bilayer",
            origin_mm=(10.0, 32.5),
            span_x=78.0,
            curve_y=0.0,
            name="CAR-T plasma membrane lipid bilayer",
            docks=[
                {"iconId": "a_rec_and1", "t": 0.18, "gapMm": 7.0, "side": "left"},
                {"iconId": "a_rec_and2", "t": 0.50, "gapMm": 7.0, "side": "left"},
                {"iconId": "a_rec_not", "t": 0.82, "gapMm": 7.0, "side": "left"},
            ],
            head=OKABE_BLUE,
            tail=OKABE_SKY,
            thickness_mm=3.4,
            head_radius_mm=0.5,
            spacing_mm=1.35,
        ),
        b.add_icon("a_rec_and1", "niaid_510", (20.0, 28.5), 8.0, name="Priming Ag A receptor (AND input 1)"),
        b.add_icon("a_rec_and2", "niaid_430", (45.0, 28.5), 8.0, name="Activating Ag B CAR (AND input 2)"),
        b.add_icon("a_rec_not", "niaid_945", (70.0, 28.5), 8.0, name="Inhibitory Self-Ag iCAR (NOT gate)"),

        b.add_text("a_r1_lbl", "Ag A (AND)", (24.0, 22.0), 7.5, bold=True, ink=OKABE_BLUE, align="center"),
        b.add_text("a_r2_lbl", "Ag B (CAR)", (49.0, 22.0), 7.5, bold=True, ink=OKABE_GREEN_TEXT, align="center"),
        b.add_text("a_r3_lbl", "Self (NOT)", (74.0, 22.0), 7.5, bold=True, ink=OKABE_PURPLE_TEXT, align="center"),
        b.add_text("a_mem_cap", "CAR-T lipid bilayer · CD247 ITAM vs PDCD1 ITIM veto", (49.0, 44.5), 7.5, ink="#334155", align="center", bio_typeset=True),

        # Right logic gate circuit: AND-gate (upper) drives lysis; NOT iCAR (lower) inhibits lysis!
        b.add_icon("a_and_gate", "fs_ed_imm2_car_and_gate_dual_antigen", (102.0, 14.5), 11.0, name="Dual-antigen AND-gate CAR"),
        b.add_text("a_and_t1", "AND-gate", (124.5, 19.2), 7.5, bold=True, ink=OKABE_BLUE, align="center"),
        b.add_text("a_and_t2", "Ag A + Ag B", (124.5, 24.0), 7.5, ink="#334155", align="center"),

        b.add_icon("a_not_gate", "fs_ed_imm2_car_not_gate_icar_pd1", (102.0, 31.5), 11.0, name="NOT-gate inhibitory CAR"),
        b.add_text("a_not_t1", "NOT iCAR", (124.5, 36.2), 7.5, bold=True, ink=OKABE_PURPLE_TEXT, align="center"),
        b.add_text("a_not_t2", "Spares healthy", (124.5, 41.0), 7.5, ink="#334155", align="center"),

        b.add_icon("a_lysis", "fs_ed_apoptotic_cell", (157.0, 18.0), 13.0, name="Selective tumor target lysis"),
        b.add_text("a_lys_t1", "Tumor lysis", (163.5, 36.2), 7.5, bold=True, ink=OKABE_GREEN_TEXT, align="center"),
        b.add_text("a_lys_t2", "Ag A+ B+ only", (163.5, 41.0), 7.5, ink="#334155", align="center"),

        # Biologically accurate non-crossing connectors (zero bilayer crossings!):
        # Ag B CAR (above/east) -> AND-gate (west); Self-Ag iCAR (east, exiting right of bilayer) -> NOT iCAR (west)
        # AND-gate -> Tumor lysis (activation); NOT iCAR -| Tumor lysis (inhibition!)
        b.add_connector("a_c1", "a_rec_and2", "north", "a_and_gate", "west", "activation", "curve", OKABE_BLUE, 0.9, bend_mm=-7.0),
        b.add_connector("a_c2", "a_rec_not", "east", "a_not_gate", "west", "activation", "straight", OKABE_PURPLE, 0.9),
        b.add_connector("a_c3", "a_and_gate", "east", "a_lysis", "west", "activation", "curve", OKABE_GREEN, 0.9, bend_mm=-4.0),
        b.add_connector("a_c4", "a_not_gate", "east", "a_lysis", "west", "inhibition", "curve", OKABE_PURPLE, 0.9, bend_mm=5.0),
    ]
    b.add_panel_group("panel_a", "a", fa, ca, lyr, name="Panel a: Logic-Gated CAR-T Immune Synapse")

    # Panel b (4, 54, 85.5, 64): Preclinical Kaplan-Meier Survival DataBoundPlotNode
    km_series, km_csv, km_sha = _build_cart_km_dataset()
    fb = (4.0, 54.0, 85.5, 64.0)
    cb = b.add_panel_chrome("b", fb, "Preclinical survival (KM, synthetic)", title_pt=8.0, title_dx=8.0, header_h=8.5)
    cb.append(
        b.add_data_plot(
            nid="b_plot_km",
            origin_mm=(6.5, 64.5),
            width_mm=80.5,
            height_mm=51.0,
            plot_kind="kaplan_meier",
            title="Xenograft Survival (Synthetic, n = 12 / arm)",
            x_label="Days Post CAR-T Infusion",
            y_label="Survival Probability (%)",
            series=km_series,
            reference_lines=[
                {
                    "axis": "y",
                    "color": REF_SLATE,
                    "dashed": True,
                    "label": "Median survival (50%)",
                    "value": 50.0,
                }
            ],
            x_range=(0.0, 90.0),
            y_range=(0.0, 105.0),
            source_file="cart_xenograft_survival_km.csv",
            source_sha256=km_sha,
            show_individuals=True,
            show_legend=True,
            show_trend=False,
            font_size_pt=7.5,
            name="Preclinical CAR-T Kaplan-Meier Survival Plot",
        )
    )
    b.add_panel_group("panel_b", "b", fb, cb, lyr, name="Panel b: Kaplan-Meier Survival")

    # Panel c (93.5, 54, 85.5, 64): Ex vivo Cytotoxicity Dose-Response DataBoundPlotNode (real 4-donor replicates)
    dr_series, dr_csv, dr_sha = _build_cart_dose_response_dataset()
    fc = (93.5, 54.0, 85.5, 64.0)
    cc = b.add_panel_chrome("c", fc, "Ex vivo cytotoxicity (E:T, synthetic)", title_pt=8.0, title_dx=8.0, header_h=8.5)
    cc.append(
        b.add_data_plot(
            nid="c_plot_dose_response",
            origin_mm=(96.0, 64.5),
            width_mm=80.5,
            height_mm=51.0,
            plot_kind="dose_response",
            title="Specific Lysis vs E:T (Synthetic, n = 4 donors)",
            x_label="log10(Effector : Target Ratio)",
            y_label="Specific Tumor Lysis (%)",
            series=dr_series,
            reference_lines=[
                {
                    "axis": "y",
                    "color": REF_SLATE,
                    "dashed": True,
                    "label": "50% lysis",
                    "value": 50.0,
                },
                {
                    "axis": "x",
                    "color": OKABE_BLUE,
                    "dashed": True,
                    "label": "EC50 = 0.48:1",
                    "value": -0.319,
                },
            ],
            x_range=(-1.2, 1.2),
            y_range=(0.0, 105.0),
            source_file="cart_cytotoxicity_et_dose_response.csv",
            source_sha256=dr_sha,
            show_individuals=True,
            show_legend=True,
            show_trend=True,
            font_size_pt=7.5,
            name="Ex Vivo CAR-T Cytotoxicity Dose-Response Plot",
        )
    )
    b.add_panel_group("panel_c", "c", fc, cc, lyr, name="Panel c: Ex Vivo Cytotoxicity")

    caption = (
        "Logic-gated AND/NOT CAR-T immune synapse mechanism, preclinical survival, and ex vivo cytotoxicity (synthetic dataset). "
        "(a) Schematic of the AND/NOT CAR-T lipid bilayer displaying docked priming (Ag A) and activating (Ag B) receptors driving AND-gate CD247 ITAM activation of tumor lysis, paired with a Self-antigen-engaged PDCD1 ITIM inhibitory NOT-gate receptor (iCAR) that vetoes cytolysis on healthy self-antigen tissues. "
        "(b) Synthetic Kaplan-Meier overall survival in tumor xenograft mice (n = 12 per arm) comparing Vehicle (median 24 days), Conventional CAR-T (median 46 days), and Logic-Gated CAR-T (median not reached at day 90; 83% survival) with right-continuous step curves, Kalbfleisch-Prentice log-log 95% confidence bands, and 50% median survival reference line. "
        "(c) Synthetic ex vivo specific tumor lysis across effector-to-target (E:T) ratios from 0.1:1 to 10:1 (n = 4 human donor replicates per ratio, mean +/- SD error bars) showing potent Ag A+ B+ killing (EC50 = 0.48:1) alongside sparing of healthy Self+ targets (<11% lysis)."
    )
    csv_map = {
        "cart_xenograft_survival_km.csv": km_csv,
        "cart_cytotoxicity_et_dose_response.csv": dr_csv,
    }
    return ("v4_fusion_cart_survival_km.figsmith", "manuscript-plate", caption, b.build(), csv_map)


# ---------------------------------------------------------------------------
# Strict V4 Fusion Schema, Credit, Data & Geometric Auditor
# ---------------------------------------------------------------------------
DATA_PLOT_REQ_KEYS = frozenset(
    BASE_KEYS
    | {
        "originMm",
        "rotationDeg",
        "scale",
        "type",
        "widthMm",
        "heightMm",
        "plotKind",
        "title",
        "xLabel",
        "yLabel",
        "showIndividuals",
        "showLegend",
        "showTrend",
        "xRange",
        "yRange",
        "fontSizePt",
        "series",
        "referenceLines",
        "sourceFile",
        "sourceSha256",
    }
)


def _text_bbox(node: Dict[str, Any]) -> Tuple[float, float, float, float]:
    font_mm = float(node["fontPt"]) * 25.4 / 72.0
    full_text = "".join(r["text"] for r in node["runs"])
    lines = full_text.split("\n")
    max_chars = max((len(ln) for ln in lines), default=1)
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
    if t == "data_plot":
        x, y = float(node["originMm"][0]), float(node["originMm"][1])
        w, h = float(node["widthMm"]), float(node["heightMm"])
        return (x, y, x + w, y + h)
    x, y = float(node["originMm"][0]), float(node["originMm"][1])
    if t == "shape":
        return (x, y, x + float(node["widthMm"]), y + float(node["heightMm"]))
    if t == "icon":
        ic = cat[node["iconId"]]
        w = float(node["widthMm"])
        h = w * float(ic["viewbox_height"]) / float(ic["viewbox_width"])
        return (x, y, x + w, y + h)
    if t == "parametric_membrane":
        seg0 = node["spine"]["segments"][0]
        half_t = float(node["thicknessMm"]) / 2.0
        return (x, y - half_t, x + float(seg0["end"][0]), y + half_t)
    if t == "text":
        return _text_bbox(node)
    return None


def _rects_overlap(
    a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], pad: float = 0.0
) -> bool:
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

    for u in (p1, p2):
        for v in (p3, p4):
            if math.hypot(u[0] - v[0], u[1] - v[1]) < 1e-3:
                return False
    d1, d2 = ccw(p1, p2, p3), ccw(p1, p2, p4)
    d3, d4 = ccw(p3, p4, p1), ccw(p3, p4, p2)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def validate_v4_fusion(
    path: Path,
    hero_catalog: Dict[str, Dict[str, Any]],
    entry: Dict[str, Any],
    caption: str,
    csv_map: Dict[str, str],
) -> Dict[str, Any]:
    raw_bytes = path.read_bytes()
    assert raw_bytes.startswith(b"{") and raw_bytes.endswith(b"\n") and not raw_bytes.endswith(b"\n\n")
    assert b"\r" not in raw_bytes
    doc = parse_no_duplicate_keys(raw_bytes.decode("utf-8"))

    # 1. Exact canonical byte-for-byte parity
    assert raw_bytes == to_canonical_bytes(doc), f"{path.name}: failed canonical round-trip"
    assert hashlib.sha256(raw_bytes).hexdigest() == entry["sha256"]

    # 2. Top-level schema, artboard, theme, layers, and acyclic ownership
    assert set(doc.keys()) == REQUIRED_DOC_KEYS
    assert doc["schemaVersion"] == "figsmith-v1.0.0"
    assert ID_RE.match(doc["documentId"])
    preset = doc["journalPreset"]
    spec = JOURNAL_SPECS[preset]
    ab = doc["artboard"]
    assert abs(ab["widthMm"] - spec["widthMm"]) < 1e-3
    assert 0 < ab["heightMm"] <= spec["maxHeightMm"]
    assert doc["theme"]["paletteId"] == "okabe-ito"

    nodes = doc["nodes"]
    parent_of: Dict[str, str] = {}
    referenced: List[str] = []
    panel_letters: List[str] = []

    def walk(nid: str, parent_id: str, depth: int, in_panel: bool) -> None:
        assert depth <= 64 and nid in nodes and nid not in parent_of
        parent_of[nid] = parent_id
        referenced.append(nid)
        n = nodes[nid]
        if n["type"] == "group":
            is_p = n["panel"] is not None
            if is_p:
                assert not in_panel
                ltr = n["panel"]["letter"]
                assert ltr == (ltr.lower() if spec["labelCase"] == "lower" else ltr.upper())
                panel_letters.append(ltr)
            for ch in n["children"]:
                walk(ch, nid, depth + 1, in_panel or is_p)

    for lyr in doc["layers"]:
        for r in lyr["roots"]:
            walk(r, lyr["id"], 1, False)

    assert set(referenced) == set(nodes.keys()), f"{path.name}: unreferenced nodes"
    assert doc["captionPanelRefs"] == panel_letters, f"{path.name}: captionPanelRefs mismatch"

    # 3. Node validation (standard FigSmith nodes + DataBoundPlotNode)
    used_credits = set()
    plot_count = 0
    total_points = 0
    for nid, n in nodes.items():
        assert n["id"] == nid and ID_RE.match(nid)
        t = n["type"]
        assert 0 <= n["opacity"] <= 1
        assert n["creditIds"] == sorted(set(n["creditIds"]))
        used_credits.update(n["creditIds"])

        if t == "data_plot":
            plot_count += 1
            assert set(n.keys()) == DATA_PLOT_REQ_KEYS, f"{path.name}/{nid}: data_plot key mismatch {set(n.keys()) ^ DATA_PLOT_REQ_KEYS}"
            assert n["plotKind"] in ALLOWED_PLOT_KINDS
            assert len(n["originMm"]) == 2 and all(math.isfinite(float(v)) for v in n["originMm"])
            assert float(n["widthMm"]) > 0 and float(n["heightMm"]) > 0
            assert n["scale"] > 0 and -180 <= n["rotationDeg"] < 180
            assert float(n["fontSizePt"]) >= 7.5
            assert len(n["xRange"]) == 2 and n["xRange"][0] < n["xRange"][1]
            assert len(n["yRange"]) == 2 and n["yRange"][0] < n["yRange"][1]
            assert n["sourceFile"] in csv_map, f"{path.name}/{nid}: unknown sourceFile {n['sourceFile']}"
            expected_sha = hashlib.sha256(csv_map[n["sourceFile"]].encode("utf-8")).hexdigest()
            assert n["sourceSha256"] == expected_sha, f"{path.name}/{nid}: sourceSha256 mismatch"
            assert len(n["series"]) >= 1
            for s in n["series"]:
                assert set(s.keys()) == {"id", "label", "color", "shape", "points"}
                assert HEX_RE.match(s["color"])
                assert s["color"] in OKABE_SET or s["color"] == MUTED_BG, f"Non-Okabe-Ito color {s['color']}"
                assert s["shape"] in ALLOWED_SHAPES
                assert len(s["points"]) >= 1, f"{path.name}/{nid}/{s['id']}: empty points"
                for pt in s["points"]:
                    assert math.isfinite(float(pt["x"])) and math.isfinite(float(pt["y"]))
                    if "yLow" in pt and "yHigh" in pt:
                        assert math.isfinite(float(pt["yLow"])) and math.isfinite(float(pt["yHigh"]))
                        assert float(pt["yLow"]) <= float(pt["yHigh"]) + 1e-6
                    total_points += 1
            for rl in n["referenceLines"]:
                assert set(rl.keys()) == {"axis", "value", "label", "dashed", "color"}
                assert rl["axis"] in ("x", "y") and math.isfinite(float(rl["value"]))
                assert isinstance(rl["dashed"], bool) and HEX_RE.match(rl["color"])
        else:
            assert t in NODE_SCHEMAS, f"{path.name}: invalid node type {t}"
            req_k = NODE_SCHEMAS[t]
            allow_k = req_k | OPTIONAL_NODE_KEYS[t] | ({"bioTypeset", "speciesMode"} if t == "text" else set())
            assert not (req_k - set(n.keys())) and not (set(n.keys()) - allow_k), f"{path.name}/{nid}: key mismatch"
            if t == "icon":
                iid = n["iconId"]
                assert iid in hero_catalog and iid in n["creditIds"] and iid in doc["attribution"]
            elif t == "parametric_membrane":
                seg0 = n["spine"]["segments"][0]
                span = math.hypot(seg0["end"][0] - n["spine"]["start"][0], seg0["end"][1] - n["spine"]["start"][1])
                intervals = []
                for dk in n["docks"]:
                    ref_nid = dk["iconId"]
                    assert parent_of[ref_nid] == parent_of[nid]
                    hero_ic = hero_catalog[nodes[ref_nid]["iconId"]]
                    port_names = {p["name"] for p in hero_ic.get("anchor_ports", [])}
                    assert "membrane_mid" in port_names, f"Docked icon {hero_ic['id']} missing membrane_mid"
                    c = dk["t"] * span
                    a0, b0 = c - dk["gapMm"] / 2.0, c + dk["gapMm"] / 2.0
                    assert a0 >= 0 and b0 <= span
                    intervals.append((a0, b0))
                intervals.sort()
                for (_, b1), (a2, _) in zip(intervals, intervals[1:]):
                    assert b1 < a2
            elif t == "connector":
                for ek in ("from", "to"):
                    ep = n[ek]
                    assert parent_of[ep["nodeId"]] == parent_of[nid]
                    tn = nodes[ep["nodeId"]]
                    valid_ports = {"north", "south", "east", "west"}
                    if tn["type"] == "icon":
                        valid_ports |= {p["name"] for p in hero_catalog[tn["iconId"]].get("anchor_ports", [])}
                    assert ep["port"] in valid_ports
            elif t == "text":
                assert float(n["fontPt"]) >= 7.5, f"{path.name}/{nid}: fontPt {n['fontPt']} < 7.5"
                full_t = "".join(r["text"] for r in n["runs"])
                assert check_trademark(nid, full_t, "") is None, f"Trademark violation in {nid}"
            elif t == "shape":
                if n.get("stroke") is not None:
                    assert float(n["strokePt"]) >= 0.5

    # 4. Real pack-core-hero attribution ledger & zero-attribution verification
    assert set(doc["attribution"].keys()) == used_credits
    for cid, cr in doc["attribution"].items():
        assert set(cr.keys()) == REQUIRED_CREDIT_KEYS
        hero = hero_catalog[cid]
        spdx_res = normalize_spdx(cr["spdx"])
        assert spdx_res is not None and spdx_res[1] is True
        assert cr["zero_attribution_eligible"] is True
        assert cr["sha256_raw"] == hero["sha256_raw"]
        assert cr["sha256_norm"] == hero["sha256_norm"]
        assert cr["sha256_verbatim"] == hero["sha256_norm"] and HASH_RE.match(cr["sha256_verbatim"])
        assert len(cr["modifications_history"]) >= 1
        assert len(cr["ports"]) >= 1
        assert check_trademark(cid, cr["title"], cr["author"]) is None

    assert check_trademark(doc["documentId"], doc["title"], caption) is None

    # 5. Geometry, margins >= 4.0 mm, zero overlaps, zero connector crossings
    ab_w = float(ab["widthMm"])
    ab_h = float(ab["heightMm"])
    panels = [nodes[nid] for nid in doc["layers"][0]["roots"] if nodes[nid]["type"] == "group" and nodes[nid]["panel"]]
    assert len(panels) == 3

    panel_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
    for p in panels:
        fr = p["panel"]["frame"]
        fx, fy, fw, fh = float(fr["x"]), float(fr["y"]), float(fr["w"]), float(fr["h"])
        assert fx >= 4.0 - 1e-6 and fy >= 4.0 - 1e-6, f"{path.name}/{p['id']}: margin < 4.0 mm"
        assert fx + fw <= ab_w - 4.0 + 1e-6 and fy + fh <= ab_h - 4.0 + 1e-6, f"{path.name}/{p['id']}: margin < 4.0 mm"
        assert f"({p['panel']['letter']})" in caption
        panel_boxes.append((p["id"], (fx, fy, fx + fw, fy + fh)))

    for i in range(len(panel_boxes)):
        for j in range(i + 1, len(panel_boxes)):
            assert not _rects_overlap(panel_boxes[i][1], panel_boxes[j][1])

    order_keys = [(p["panel"]["frame"]["y"], p["panel"]["frame"]["x"]) for p in panels]
    assert order_keys == sorted(order_keys), f"{path.name}: panels not in row-major order"

    for p in panels:
        fr = p["panel"]["frame"]
        px1, py1, px2, py2 = float(fr["x"]), float(fr["y"]), float(fr["x"] + fr["w"]), float(fr["y"] + fr["h"])
        text_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        fg_boxes: List[Tuple[str, Tuple[float, float, float, float]]] = []
        conns: List[Tuple[str, Tuple[float, float], Tuple[float, float]]] = []

        for cid in p["children"]:
            n = nodes[cid]
            t = n["type"]
            if t == "connector":
                conns.append((
                    cid,
                    _port_point(nodes[n["from"]["nodeId"]], n["from"]["port"], cat=hero_catalog),
                    _port_point(nodes[n["to"]["nodeId"]], n["to"]["port"], cat=hero_catalog),
                ))
                continue
            bb = _node_bbox(n, hero_catalog)
            if bb is None:
                continue
            assert bb[0] >= px1 - 0.25 and bb[1] >= py1 - 0.25 and bb[2] <= px2 + 0.25 and bb[3] <= py2 + 0.25, (
                f"{path.name}/{p['id']}/{cid}: bbox {tuple(round(v, 2) for v in bb)} overflows panel {(px1, py1, px2, py2)}"
            )
            if t == "text":
                text_boxes.append((cid, bb))
            elif t in ("icon", "data_plot"):
                fg_boxes.append((cid, bb))

        for i in range(len(text_boxes)):
            for j in range(i + 1, len(text_boxes)):
                assert not _rects_overlap(text_boxes[i][1], text_boxes[j][1], pad=0.1), (
                    f"{path.name}/{p['id']}: text overlap {text_boxes[i][0]} vs {text_boxes[j][0]}"
                )
        for i in range(len(fg_boxes)):
            for j in range(i + 1, len(fg_boxes)):
                assert not _rects_overlap(fg_boxes[i][1], fg_boxes[j][1], pad=0.1), (
                    f"{path.name}/{p['id']}: fg overlap {fg_boxes[i][0]} vs {fg_boxes[j][0]}"
                )
        for tid, tbb in text_boxes:
            for fid, fbb in fg_boxes:
                assert not _rects_overlap(tbb, fbb, pad=0.05), (
                    f"{path.name}/{p['id']}: text-vs-fg overlap {tid} {tuple(round(v,2) for v in tbb)} vs {fid} {tuple(round(v,2) for v in fbb)}"
                )
        for i in range(len(conns)):
            for j in range(i + 1, len(conns)):
                assert not _segments_intersect(conns[i][1], conns[i][2], conns[j][1], conns[j][2]), (
                    f"{path.name}/{p['id']}: connector crossing {conns[i][0]} x {conns[j][0]}"
                )

    return {
        "file": entry["file"],
        "preset": preset,
        "nodes": len(nodes),
        "icons": sum(1 for n in nodes.values() if n["type"] == "icon"),
        "plots": plot_count,
        "points": total_points,
        "credits": len(doc["attribution"]),
        "zeroAttr": all(c["zero_attribution_eligible"] for c in doc["attribution"].values()),
    }


def main() -> int:
    cat = load_hero_catalog()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    builders = [build_plate_01, build_plate_02, build_plate_03]
    manifest_entries: List[Dict[str, Any]] = []

    for fn in builders:
        filename, mode, caption, doc, csv_map = fn(cat)
        rel_path = f"v4_fusion/{filename}"
        out_path = OUT_DIR / filename

        canonical_bytes = to_canonical_bytes(doc)
        out_path.write_bytes(canonical_bytes)
        for csv_name, csv_text in csv_map.items():
            (OUT_DIR / csv_name).write_text(csv_text, encoding="utf-8")

        credits = list(doc["attribution"].values())
        zero_attr = all(c["zero_attribution_eligible"] for c in credits)
        has_cc_by_3 = any(c["spdx"] == "CC-BY-3.0" for c in credits)
        linked_apps = sorted({s["selector"]["app"] for s in doc["provenance"].values()})
        sha256 = hashlib.sha256(canonical_bytes).hexdigest()

        entry: Dict[str, Any] = {
            "bytes": len(canonical_bytes),
            "caption": caption,
            "category": "v4_fusion",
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
            "plotCount": sum(1 for n in doc["nodes"].values() if n["type"] == "data_plot"),
            "preset": doc["journalPreset"],
            "sha256": sha256,
            "style": "editorial",
            "title": doc["title"],
            "uniqueCredits": len(credits),
            "zeroAttributionEligible": zero_attr,
        }

        res = validate_v4_fusion(out_path, cat, entry, caption, csv_map)
        manifest_entries.append(entry)
        print(
            f"PASS {filename:44s} | preset={res['preset']:11s} "
            f"| nodes={res['nodes']:2d} | icons={res['icons']:2d} | plots={res['plots']} "
            f"| pts={res['points']:3d} | credits={res['credits']:2d} "
            f"| zeroAttr={res['zeroAttr']} | bytes={entry['bytes']}"
        )

    manifest_path = OUT_DIR / "manifest_v4_fusion.json"
    manifest_bytes = to_canonical_bytes(manifest_entries)
    manifest_path.write_bytes(manifest_bytes)
    loaded = parse_no_duplicate_keys(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(loaded, list) and len(loaded) == 3
    print(f"\nWrote {manifest_path} ({len(manifest_bytes)} bytes) — ALL 3 V4 fusion templates PASSED with 0 errors!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
