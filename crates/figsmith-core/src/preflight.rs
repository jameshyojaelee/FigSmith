//! Structured Journal Preflight Report Exporter (`osi.preflight/1`).
//!
//! Evaluates a `FigSmithDocV1` scene against publication column presets (`Nature`, `Science`,
//! `Cell`, `PLOS` single / 1.5 / double-column physical mm bounds, plus all V1 FigSmith presets)
//! and produces a deterministic, closed-schema `osi.preflight/1` JSON report covering:
//! 1. Trim & bleed physical dimensions (`trimWidthMm`, `trimHeightMm`, `bleedMm`, content overflow),
//! 2. Effective raster DPI floor & ceiling (direct PNG panels, embedded `osi.panel.svg-raster/1`
//!    rasters, target raster export DPI, zero-DPI / zero-pixel / `NaN` guards, and PLOS 600 DPI cap),
//! 3. Effective typography floor (`>= 7.0 pt` OSI floor or stricter journal floor such as PLOS `8.0 pt`,
//!    plus missing glyph and uninspected SVG guards),
//! 4. Okabe-Ito & Viénot/Brettel CVD accessibility (`ΔE00 >= 12.0` under protanopia/deuteranopia,
//!    palette compliance, and `FIG-004` `COLOR_PAIR` / `RED_GREEN` pass/fail),
//! 5. `osi-handoff-v2` linked-panel provenance & SHA-256 cache integrity (with R-18 Privacy Shield
//!    digest redaction when `metrics_only_redaction` or `airgapped_local_only` is active).

use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use crate::auditor::{
    audit, AuditInputs, CheckStatus, EmbeddedRasterBox, GateStatus, Rule, Target, TargetFormat,
};
use crate::biosuite::{summarize_document_linked_panels, LinkState};
use crate::canon::round_dp;
use crate::color::{
    ciede2000, hex_to_linear, is_green, is_red, linear_to_lab, oklab_lerp_hex, simulate_linear,
    within_rgb_tolerance, CvdMode,
};
use crate::schema::{
    BoxMm, FigSmithDocV1, HexColor, Id, MicroplateColorEncoding, Mime, PaletteId, Preset,
    SceneNode, SceneTree, WellStatus, MAX_ABS_MM,
};
use crate::spatial::{HeuristicTextMetrics, SceneGeometry, TextMetrics};

pub const OSI_PREFLIGHT_SCHEMA: &str = "osi.preflight/1";
pub const OSI_MIN_FONT_FLOOR_PT: f64 = 7.0;
pub const OSI_MIN_CVD_DELTA_E: f64 = 12.0;
pub const WIDTH_TOLERANCE_MM: f64 = 0.5;
pub const CONTENT_TRIM_TOLERANCE_MM: f64 = 0.05;
pub const MAX_ALLOWED_BLEED_MM: f64 = 10.0;

const OKABE_ITO_REFERENCE_HEX: [&str; 9] = [
    "#E69F00",
    "#56B4E9",
    "#009E73",
    "#F0E442",
    "#0072B2",
    "#D55E00",
    "#CC79A7",
    "#000000",
    "#111827",
];

fn finite_r3(v: f64) -> Option<f64> {
    v.is_finite().then(|| round_dp(v, 3))
}

fn finite_r6(v: f64) -> Option<f64> {
    v.is_finite().then(|| round_dp(v, 6))
}

/// Column span classification for journal submission presets.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ColumnSpan {
    Single,
    #[serde(rename = "1.5")]
    OneAndHalf,
    Double,
    Flexible,
    GraphicalAbstract,
    Poster,
}

/// Authoritative journal & column dimension specification for `osi.preflight/1`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct JournalColumnPresetSpec {
    pub id: String,
    pub journal: String,
    pub column_span: ColumnSpan,
    pub nominal_width_mm: f64,
    pub min_width_mm: f64,
    pub max_width_mm: f64,
    pub max_height_mm: f64,
    pub safe_height_mm: f64,
    pub fixed_height: bool,
    pub min_raster_dpi: u32,
    pub line_art_dpi: u32,
    pub max_raster_dpi: Option<u32>,
    pub journal_min_font_pt: f64,
    pub effective_font_floor_pt: f64,
    pub strict_color: bool,
}

#[allow(clippy::too_many_arguments)]
fn mk_spec(
    id: &str,
    journal: &str,
    column_span: ColumnSpan,
    nominal_w: f64,
    min_w: f64,
    max_w: f64,
    max_h: f64,
    safe_h: f64,
    fixed_height: bool,
    min_dpi: u32,
    max_dpi: Option<u32>,
    journal_min_pt: f64,
    strict_color: bool,
) -> JournalColumnPresetSpec {
    JournalColumnPresetSpec {
        id: id.to_owned(),
        journal: journal.to_owned(),
        column_span,
        nominal_width_mm: nominal_w,
        min_width_mm: min_w,
        max_width_mm: max_w,
        max_height_mm: max_h,
        safe_height_mm: safe_h,
        fixed_height,
        min_raster_dpi: min_dpi,
        line_art_dpi: 600,
        max_raster_dpi: max_dpi,
        journal_min_font_pt: journal_min_pt,
        effective_font_floor_pt: journal_min_pt.max(OSI_MIN_FONT_FLOOR_PT),
        strict_color,
    }
}

/// Complete registry of `osi.preflight/1` journal presets, including `Nature`, `Science`, `Cell`,
/// and `PLOS` single / 1.5 / double-column specs plus all 16 V1 FigSmith presets.
pub fn preflight_preset_registry() -> Vec<JournalColumnPresetSpec> {
    vec![
        // Nature Portfolio (single = 89 mm, 1.5 = 120–136 mm, double = 183 mm, max height = 247 mm)
        mk_spec("nature-1col", "Nature", ColumnSpan::Single, 89.0, 89.0, 89.0, 247.0, 170.0, false, 300, None, 5.0, true),
        mk_spec("nature-1.5col", "Nature", ColumnSpan::OneAndHalf, 120.0, 120.0, 136.0, 247.0, 170.0, false, 300, None, 5.0, true),
        mk_spec("nature-2col", "Nature", ColumnSpan::Double, 183.0, 183.0, 183.0, 247.0, 170.0, false, 300, None, 5.0, true),
        // Science / AAAS (single = 55–57 mm, 1.5 / 2-of-3 col = 121 mm, double / full 3-col = 184 mm, max height = 225 mm)
        mk_spec("science-1col", "Science", ColumnSpan::Single, 57.0, 55.0, 57.0, 225.0, 220.0, false, 300, None, 5.0, false),
        mk_spec("science-compact-1col", "Science", ColumnSpan::Single, 55.0, 55.0, 55.0, 225.0, 220.0, false, 300, None, 5.0, false),
        mk_spec("science-1.5col", "Science", ColumnSpan::OneAndHalf, 121.0, 121.0, 121.0, 225.0, 220.0, false, 300, None, 5.0, false),
        mk_spec("science-2col", "Science", ColumnSpan::OneAndHalf, 121.0, 121.0, 121.0, 225.0, 220.0, false, 300, None, 5.0, false),
        mk_spec("science-3col", "Science", ColumnSpan::Double, 184.0, 184.0, 184.0, 225.0, 220.0, false, 300, None, 5.0, false),
        // Cell Press (single = 85 mm, 1.5 = 114 mm, double = 174 mm, max height = 234 mm)
        mk_spec("cell-1col", "Cell", ColumnSpan::Single, 85.0, 85.0, 85.0, 234.0, 200.0, false, 300, None, 6.0, true),
        mk_spec("cell-1.5col", "Cell", ColumnSpan::OneAndHalf, 114.0, 114.0, 114.0, 234.0, 200.0, false, 300, None, 6.0, true),
        mk_spec("cell-2col", "Cell", ColumnSpan::Double, 174.0, 174.0, 174.0, 234.0, 200.0, false, 300, None, 6.0, true),
        mk_spec("cell-graphical-abstract", "Cell", ColumnSpan::GraphicalAbstract, 101.6, 101.6, 101.6, 101.6, 101.6, true, 300, None, 6.0, true),
        // PLOS (single = 66.8–83.0 mm, 1.5 = 132.1 mm, double = 190.5 mm, PACE range = 66.8–190.5 mm, max height = 222.3 mm, 300–600 DPI, >= 8 pt)
        mk_spec("plos-1col", "PLOS", ColumnSpan::Single, 83.0, 66.8, 83.0, 222.3, 222.3, false, 300, Some(600), 8.0, false),
        mk_spec("plos-1.5col", "PLOS", ColumnSpan::OneAndHalf, 132.1, 132.1, 132.1, 222.3, 222.3, false, 300, Some(600), 8.0, false),
        mk_spec("plos-2col", "PLOS", ColumnSpan::Double, 190.5, 190.5, 190.5, 222.3, 222.3, false, 300, Some(600), 8.0, false),
        mk_spec("plos-pace", "PLOS", ColumnSpan::Flexible, 132.1, 66.8, 190.5, 222.3, 222.3, false, 300, Some(600), 8.0, false),
        // Remaining V1 FigSmith presets & aliases
        mk_spec("elsevier-graphical-abstract", "Elsevier", ColumnSpan::GraphicalAbstract, 112.437, 112.437, 112.437, 44.958, 44.958, true, 300, None, 6.0, false),
        mk_spec("pnas-1col", "PNAS", ColumnSpan::Single, 87.0, 87.0, 87.0, 225.0, 225.0, false, 300, None, 6.0, false),
        mk_spec("pnas-2col", "PNAS", ColumnSpan::Double, 178.0, 178.0, 178.0, 225.0, 225.0, false, 300, None, 6.0, false),
        mk_spec("pnas", "PNAS", ColumnSpan::Double, 178.0, 178.0, 178.0, 225.0, 225.0, false, 300, None, 6.0, false),
        mk_spec("elife-1col", "eLife", ColumnSpan::Single, 90.0, 90.0, 90.0, 200.0, 200.0, false, 300, None, 6.0, false),
        mk_spec("elife-2col", "eLife", ColumnSpan::Double, 180.0, 180.0, 180.0, 200.0, 200.0, false, 300, None, 6.0, false),
        mk_spec("elife", "eLife", ColumnSpan::Double, 180.0, 180.0, 180.0, 200.0, 200.0, false, 300, None, 6.0, false),
        mk_spec("nih-r01-half", "NIH R01", ColumnSpan::Single, 89.0, 89.0, 89.0, 254.0, 254.0, false, 300, None, 7.0, true),
        mk_spec("nih-r01-full", "NIH R01", ColumnSpan::Double, 190.5, 190.5, 190.5, 254.0, 254.0, false, 300, None, 7.0, true),
        mk_spec("nih-r01", "NIH R01", ColumnSpan::Double, 190.5, 190.5, 190.5, 254.0, 254.0, false, 300, None, 7.0, true),
        mk_spec("biorxiv-1col", "bioRxiv", ColumnSpan::Single, 89.0, 89.0, 89.0, 230.0, 230.0, false, 300, None, 6.0, false),
        mk_spec("biorxiv-2col", "bioRxiv", ColumnSpan::Double, 180.0, 180.0, 180.0, 230.0, 230.0, false, 300, None, 6.0, false),
        mk_spec("biorxiv", "bioRxiv", ColumnSpan::Double, 180.0, 180.0, 180.0, 230.0, 230.0, false, 300, None, 6.0, false),
        mk_spec("poster-48x36", "Poster", ColumnSpan::Poster, 1219.2, 1219.2, 1219.2, 914.4, 914.4, true, 150, Some(300), 18.0, false),
    ]
}

/// Resolve a journal column preset slug (e.g. `"nature-1.5col"`, `"plos-1col"`, `"cell-2col"`).
pub fn resolve_preflight_preset(slug: &str) -> Option<JournalColumnPresetSpec> {
    let norm = slug.trim().to_ascii_lowercase();
    let canonical = match norm.as_str() {
        "science-double" | "science-full" => "science-3col",
        other => other,
    };
    preflight_preset_registry()
        .into_iter()
        .find(|s| s.id == canonical)
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreflightDimensionsSection {
    pub trim_width_mm: Option<f64>,
    pub trim_height_mm: Option<f64>,
    pub bleed_mm: Option<f64>,
    pub total_width_with_bleed_mm: Option<f64>,
    pub total_height_with_bleed_mm: Option<f64>,
    pub preset_min_width_mm: f64,
    pub preset_max_width_mm: f64,
    pub preset_max_height_mm: f64,
    pub width_tolerance_mm: f64,
    pub content_bounds_mm: Option<BoxMm>,
    pub width_within_bounds: bool,
    pub height_within_bounds: bool,
    pub bleed_valid: bool,
    pub content_within_trim: bool,
    pub content_within_bleed: bool,
    pub issues: Vec<String>,
    pub passed: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreflightRasterViolation {
    pub node_id: Id,
    pub reason: String,
    pub effective_dpi_x: Option<f64>,
    pub effective_dpi_y: Option<f64>,
    pub min_required_dpi: u32,
    pub max_allowed_dpi: Option<u32>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreflightRasterDpiSection {
    pub min_required_dpi: u32,
    pub max_allowed_dpi: Option<u32>,
    pub target_export_dpi: Option<u32>,
    pub target_dpi_allowed: bool,
    pub checked_raster_count: usize,
    pub observed_min_effective_dpi: Option<f64>,
    pub observed_max_effective_dpi: Option<f64>,
    pub unverified_svg_panel_count: usize,
    pub violations: Vec<PreflightRasterViolation>,
    pub passed: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreflightFontViolation {
    pub node_id: Id,
    pub kind: String,
    pub effective_pt: Option<f64>,
    pub floor_pt: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreflightTypographySection {
    pub floor_pt: f64,
    pub journal_min_font_pt: f64,
    pub checked_item_count: usize,
    pub observed_min_effective_pt: Option<f64>,
    pub missing_glyph_count: usize,
    pub unverified_svg_panel_count: usize,
    pub below_floor_items: Vec<PreflightFontViolation>,
    pub passed: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreflightCvdSection {
    pub palette_id: PaletteId,
    pub uses_okabe_ito_palette: bool,
    pub uses_cvd_safe_theme: bool,
    pub all_colors_okabe_ito_or_neutral: bool,
    pub min_delta_e_threshold: f64,
    pub observed_min_protan_deutan_delta_e: Option<f64>,
    pub color_pair_conflict_count: usize,
    pub red_green_conflict_count: usize,
    pub fig004_status: CheckStatus,
    pub passed: bool,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PreflightProvenanceStatus {
    Verified,
    NoLinkedPanels,
    Stale,
    Failed,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreflightPanelProvenanceItem {
    pub node_id: Id,
    pub source_id: Id,
    pub producer_app: String,
    pub app_version: String,
    pub from_handoff_v2: bool,
    pub mime: Mime,
    pub media_sha256: Option<String>,
    pub source_sha256: Option<String>,
    pub raw_input_count: usize,
    pub native_px: Option<[u32; 2]>,
    pub um_per_px: Option<f64>,
    pub link_state: LinkState,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreflightPanelProvenanceSection {
    pub status: PreflightProvenanceStatus,
    pub require_handoff_v2: bool,
    pub total_bound_nodes: usize,
    pub handoff_v2_nodes: usize,
    pub verified_nodes: usize,
    pub stale_nodes: usize,
    pub missing_nodes: usize,
    pub blocked_tampered_nodes: usize,
    pub calibrated_nodes: usize,
    pub privacy_redacted: bool,
    pub items: Vec<PreflightPanelProvenanceItem>,
    pub passed: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PreflightReviewerAuditSummary {
    pub gate_status: GateStatus,
    pub score: Option<i64>,
    pub blocking_error_count: usize,
    pub warning_count: usize,
    pub incomplete_check_count: usize,
    pub error_rules: Vec<Rule>,
    pub warning_rules: Vec<Rule>,
}

/// Complete closed-schema `osi.preflight/1` journal preflight report.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct OsiPreflightReportV1 {
    pub schema_version: String,
    pub document_id: Id,
    pub rev: u32,
    pub document_preset: Preset,
    pub evaluated_preset: JournalColumnPresetSpec,
    pub target: Target,
    pub passed: bool,
    pub status: GateStatus,
    pub dimensions: PreflightDimensionsSection,
    pub raster_dpi: PreflightRasterDpiSection,
    pub typography: PreflightTypographySection,
    pub cvd_accessibility: PreflightCvdSection,
    pub panel_provenance: PreflightPanelProvenanceSection,
    pub reviewer_audit: PreflightReviewerAuditSummary,
}

#[derive(Debug, Clone, Copy, Default)]
pub struct PreflightOptions {
    pub require_handoff_v2: bool,
    pub redact_sensitive: bool,
}

fn is_achromatic_or_okabe_ito(hex: &HexColor) -> bool {
    let [r, g, b] = hex.rgb8();
    if r.max(g).max(b).saturating_sub(r.min(g).min(b)) <= 45 {
        return true;
    }
    OKABE_ITO_REFERENCE_HEX
        .iter()
        .filter_map(|s| HexColor::new(*s).ok())
        .any(|ref_c| within_rgb_tolerance(hex, &ref_c, 2))
}

fn is_achromatic(hex: &HexColor) -> bool {
    let [r, g, b] = hex.rgb8();
    r.max(g).max(b).saturating_sub(r.min(g).min(b)) <= 45
}

fn min_protan_deutan_delta_e(colors: &[HexColor]) -> Option<f64> {
    if colors.len() < 2 {
        return None;
    }
    let mut min_de: Option<f64> = None;
    for i in 0..colors.len() {
        let lin_a = hex_to_linear(&colors[i]);
        let prot_a = linear_to_lab(simulate_linear(lin_a, CvdMode::Protanopia));
        let deut_a = linear_to_lab(simulate_linear(lin_a, CvdMode::Deuteranopia));
        for c_b in &colors[i + 1..] {
            if &colors[i] == c_b {
                continue;
            }
            let lin_b = hex_to_linear(c_b);
            let prot_b = linear_to_lab(simulate_linear(lin_b, CvdMode::Protanopia));
            let deut_b = linear_to_lab(simulate_linear(lin_b, CvdMode::Deuteranopia));
            let de = ciede2000(prot_a, prot_b).min(ciede2000(deut_a, deut_b));
            if de.is_finite() {
                min_de = Some(match min_de {
                    Some(cur) => cur.min(de),
                    None => de,
                });
            }
        }
    }
    min_de.and_then(finite_r3)
}

fn chain_scale(doc: &FigSmithDocV1, tree: &SceneTree, nid: &Id) -> f64 {
    let ancestors = tree.ancestors(nid);
    let all_uniform = std::iter::once(nid).chain(ancestors.iter()).all(|n| {
        doc.nodes
            .get(n)
            .and_then(|n| n.pose())
            .is_none_or(|p| p.is_uniform())
    });
    if all_uniform {
        let own = |n: &Id| {
            doc.nodes
                .get(n)
                .and_then(|n| n.pose())
                .map_or(1.0, |p| p.scale)
        };
        return ancestors.iter().fold(own(nid), |s, a| s * own(a));
    }
    let mut world = crate::spatial::Affine::IDENTITY;
    for a in ancestors.iter().rev() {
        if let Some(p) = doc.nodes.get(a).and_then(|n| n.pose()) {
            world = world.then_local(&crate::spatial::pose_affine(&p));
        }
    }
    if let Some(p) = doc.nodes.get(nid).and_then(|n| n.pose()) {
        world = world.then_local(&crate::spatial::pose_affine(&p));
    }
    world.singular_values().0
}

fn world_linear_for(
    doc: &FigSmithDocV1,
    tree: &SceneTree,
    geom: &SceneGeometry,
    nid: &Id,
) -> crate::spatial::Affine {
    geom.world.get(nid).copied().unwrap_or_else(|| {
        let s = chain_scale(doc, tree, nid);
        crate::spatial::Affine::scale(s)
    })
}

/// Effective `(dpi_min, dpi_max)` computed from the 2x2 pixel-to-mm Jacobian singular values so
/// equal-norm shear (`skewX` + `scaleY`) cannot hide pixel stretching or low effective DPI.
fn jacobian_dpi_bounds(
    px: [u32; 2],
    local_w_mm: f64,
    local_h_mm: f64,
    world: &crate::spatial::Affine,
) -> Option<(f64, f64)> {
    if px[0] == 0
        || px[1] == 0
        || !local_w_mm.is_finite()
        || local_w_mm <= 0.0
        || !local_h_mm.is_finite()
        || local_h_mm <= 0.0
    {
        return None;
    }
    let mx = local_w_mm / (px[0] as f64);
    let my = local_h_mm / (px[1] as f64);
    let jac = crate::spatial::Affine {
        a: world.a * mx,
        b: world.b * mx,
        c: world.c * my,
        d: world.d * my,
        e: 0.0,
        f: 0.0,
    };
    let (j_min, j_max) = jac.singular_values();
    if !(j_min.is_finite() && j_max.is_finite() && j_min > 0.0 && j_max > 0.0) {
        return None;
    }
    Some((25.4 / j_max, 25.4 / j_min))
}

pub fn mapped_v1_preset_for_journal(spec: &JournalColumnPresetSpec, fallback: Preset) -> Preset {
    if let Some(exact) = Preset::parse(&spec.id) {
        return exact;
    }
    match spec.journal.as_str() {
        "Nature" => Preset::Nature2Col,
        "Science" => Preset::Science2Col,
        "Cell" => Preset::Cell2Col,
        "PLOS" => Preset::PlosPace,
        "PNAS" => Preset::Pnas,
        "eLife" => Preset::Elife,
        "NIH R01" => Preset::NihR01,
        "bioRxiv" => Preset::Biorxiv,
        "Poster" => Preset::Poster48x36,
        _ => fallback,
    }
}

/// Evaluate a `FigSmithDocV1` against `preset_spec` and `target`, returning a deterministic,
/// `NaN`-safe `OsiPreflightReportV1` (`osi.preflight/1`).
///
/// Infallible even on adversarial in-memory `FigSmithDocV1` inputs containing `NaN`, `Inf`,
/// negative `bleed_mm`, zero-width panels, or `[0, 0]` raster dimensions: any non-finite or
/// zero-denominator measurement is recorded as a concrete blocking preflight failure rather
/// than panicking or producing non-JSON floats.
pub fn evaluate_preflight_report(
    doc: &FigSmithDocV1,
    preset_spec: JournalColumnPresetSpec,
    target: Target,
    inputs: &AuditInputs<'_>,
    opts: PreflightOptions,
) -> OsiPreflightReportV1 {
    let heuristic = HeuristicTextMetrics::default();
    let metrics: &dyn TextMetrics = inputs.text_metrics.unwrap_or(&heuristic);

    // Evaluate Reviewer #2 rules under the target journal's family conventions (e.g. PLOS 600 DPI cap,
    // Nature/Cell strict color & label case) while `dimensions` enforces the exact column preset bounds.
    let mut audit_doc_cow = doc.clone();
    audit_doc_cow.journal_preset =
        mapped_v1_preset_for_journal(&preset_spec, doc.journal_preset);

    // Run full Reviewer #2 audit when the scene passes structural validation; if structural
    // validation rejects an adversarial in-memory mutation (e.g. NaN/zero/negative bleed),
    // fall back cleanly to direct structural & geometric preflight inspection with Blocked status.
    let audit_rep_opt = audit(&audit_doc_cow, target, inputs).ok();
    let tree_opt = SceneTree::build(doc).ok();

    let mut expanded_holder = tree_opt.as_ref().map(|t| SceneGeometry::build(doc, t, metrics));
    let nested_exp = expanded_holder
        .as_mut()
        .and_then(|g| g.expanded.take());
    let (eval_doc, eval_tree_opt, eval_geom_opt) = match (&nested_exp, &tree_opt, &expanded_holder) {
        (Some(x), _, _) => (&x.scene.doc, Some(&x.tree), Some(&x.geom)),
        (None, Some(t), Some(g)) => (doc, Some(t), Some(g)),
        _ => (doc, None, None),
    };

    // -----------------------------------------------------------------------------------------
    // 1. Physical Trim & Bleed Dimensions
    // -----------------------------------------------------------------------------------------
    let raw_w = doc.artboard.width_mm;
    let raw_h = doc.artboard.height_mm;
    let raw_bleed = doc.artboard.bleed_mm;

    let mut dim_issues = Vec::new();
    let w_valid = raw_w.is_finite() && raw_w > 0.0 && raw_w <= MAX_ABS_MM;
    let h_valid = raw_h.is_finite() && raw_h > 0.0 && raw_h <= MAX_ABS_MM;
    let bleed_valid = raw_bleed.is_finite() && (0.0..=MAX_ALLOWED_BLEED_MM).contains(&raw_bleed);

    if !w_valid {
        dim_issues.push("Artboard trim widthMm is non-finite or out of valid physical bounds".to_owned());
    }
    if !h_valid {
        dim_issues.push("Artboard trim heightMm is non-finite or out of valid physical bounds".to_owned());
    }
    if !bleed_valid {
        dim_issues.push(format!(
            "Artboard bleedMm must be finite and within 0..={MAX_ALLOWED_BLEED_MM} mm"
        ));
    }

    // Continuous range presets like `plos-pace` enforce exact `[66.8, 190.5]` mm bounds
    // matching `auditor.rs` (`FIG-006 WIDTH`), whereas fixed-width presets allow ±0.5 mm.
    let width_tol = if preset_spec.id == "plos-pace" {
        0.0
    } else {
        WIDTH_TOLERANCE_MM
    };
    let width_within_bounds = w_valid
        && raw_w >= preset_spec.min_width_mm - width_tol - 1e-9
        && raw_w <= preset_spec.max_width_mm + width_tol + 1e-9;
    if w_valid && !width_within_bounds {
        dim_issues.push(format!(
            "Artboard width {:.3} mm is outside {} ({}) bounds [{:.3}, {:.3}] mm (±{:.1} mm)",
            raw_w,
            preset_spec.id,
            preset_spec.journal,
            preset_spec.min_width_mm,
            preset_spec.max_width_mm,
            width_tol
        ));
    }

    let height_within_bounds = h_valid
        && if preset_spec.fixed_height {
            (raw_h - preset_spec.max_height_mm).abs() <= WIDTH_TOLERANCE_MM + 1e-9
        } else {
            raw_h <= preset_spec.max_height_mm + 1e-6
        };
    if h_valid && !height_within_bounds {
        dim_issues.push(format!(
            "Artboard height {:.3} mm violates {} ({}) maxHeightMm {:.3} mm",
            raw_h, preset_spec.id, preset_spec.journal, preset_spec.max_height_mm
        ));
    }

    let content_bounds_raw = match (eval_tree_opt, eval_geom_opt) {
        (Some(tree), Some(geom)) => tree
            .order
            .iter()
            .filter(|nid| tree.effective_visible(eval_doc, nid))
            .filter_map(|nid| crate::spatial::world_painted_bounds(eval_doc, geom, nid))
            .filter(|b| b.x.is_finite() && b.y.is_finite() && b.w.is_finite() && b.h.is_finite())
            .reduce(|a, b| a.union(&b)),
        _ => None,
    };

    let content_bounds_mm = content_bounds_raw.and_then(|b| {
        Some(BoxMm {
            x: finite_r3(b.x)?,
            y: finite_r3(b.y)?,
            w: finite_r3(b.w)?,
            h: finite_r3(b.h)?,
        })
    });

    let mut content_within_trim = w_valid && h_valid;
    let mut content_within_bleed = w_valid && h_valid && bleed_valid;
    if let Some(cb) = content_bounds_raw {
        if w_valid && h_valid {
            let tol = CONTENT_TRIM_TOLERANCE_MM;
            content_within_trim = cb.x >= -tol
                && cb.y >= -tol
                && cb.max_x() <= raw_w + tol
                && cb.max_y() <= raw_h + tol;
            if !content_within_trim && (!bleed_valid || raw_bleed <= 0.0) {
                dim_issues.push(format!(
                    "Visible content bounds [{:.3}, {:.3}, {:.3}x{:.3}] mm extend outside trim artboard [0, 0, {:.3}x{:.3}] mm",
                    cb.x, cb.y, cb.w, cb.h, raw_w, raw_h
                ));
            }
            if bleed_valid {
                content_within_bleed = cb.x >= -raw_bleed - tol
                    && cb.y >= -raw_bleed - tol
                    && cb.max_x() <= raw_w + raw_bleed + tol
                    && cb.max_y() <= raw_h + raw_bleed + tol;
                if !content_within_bleed && raw_bleed > 0.0 {
                    dim_issues.push(format!(
                        "Visible content bounds [{:.3}, {:.3}, {:.3}x{:.3}] mm extend beyond bleed box (bleedMm = {:.3} mm)",
                        cb.x, cb.y, cb.w, cb.h, raw_bleed
                    ));
                }
            }
        }
    }

    let total_w = if w_valid && bleed_valid {
        finite_r3(raw_w + 2.0 * raw_bleed)
    } else {
        None
    };
    let total_h = if h_valid && bleed_valid {
        finite_r3(raw_h + 2.0 * raw_bleed)
    } else {
        None
    };

    if audit_rep_opt.is_none() {
        dim_issues.push("Document failed canonical scene validation".to_owned());
    }

    let dimensions_passed = w_valid
        && h_valid
        && bleed_valid
        && width_within_bounds
        && height_within_bounds
        && content_within_bleed
        && audit_rep_opt.is_some();

    let dimensions = PreflightDimensionsSection {
        trim_width_mm: finite_r3(raw_w),
        trim_height_mm: finite_r3(raw_h),
        bleed_mm: finite_r3(raw_bleed),
        total_width_with_bleed_mm: total_w,
        total_height_with_bleed_mm: total_h,
        preset_min_width_mm: round_dp(preset_spec.min_width_mm, 3),
        preset_max_width_mm: round_dp(preset_spec.max_width_mm, 3),
        preset_max_height_mm: round_dp(preset_spec.max_height_mm, 3),
        width_tolerance_mm: width_tol,
        content_bounds_mm,
        width_within_bounds,
        height_within_bounds,
        bleed_valid,
        content_within_trim,
        content_within_bleed,
        issues: dim_issues,
        passed: dimensions_passed,
    };

    // -----------------------------------------------------------------------------------------
    // 2. Effective Raster DPI Floor & Ceiling
    // -----------------------------------------------------------------------------------------
    let min_req_dpi = preset_spec.min_raster_dpi;
    let max_allow_dpi = preset_spec.max_raster_dpi;
    let target_export_dpi = match target.format {
        TargetFormat::Png | TargetFormat::Tiff => target.dpi,
        TargetFormat::Svg | TargetFormat::Pdf => None,
    };
    let target_dpi_allowed = if preset_spec.journal == "PLOS" {
        target.format == TargetFormat::Tiff && matches!(target.dpi, Some(300 | 450 | 600))
    } else {
        match target.format {
            TargetFormat::Svg | TargetFormat::Pdf => target.dpi.is_none(),
            TargetFormat::Png | TargetFormat::Tiff => match target.dpi {
                None => false,
                Some(d) => d >= min_req_dpi && max_allow_dpi.map(|mx| d <= mx).unwrap_or(true),
            },
        }
    };

    let mut checked_raster_count = 0usize;
    let mut min_eff_dpi: Option<f64> = None;
    let mut max_eff_dpi: Option<f64> = None;
    let mut unverified_svg_for_dpi = 0usize;
    let mut raster_violations: Vec<PreflightRasterViolation> = Vec::new();

    let mut record_raster_box =
        |nid: &Id,
         px_opt: Option<[u32; 2]>,
         local_w: f64,
         local_h: f64,
         world: &crate::spatial::Affine| {
            checked_raster_count += 1;
            let Some(px) = px_opt else {
                min_eff_dpi = Some(0.0);
                raster_violations.push(PreflightRasterViolation {
                    node_id: nid.clone(),
                    reason: "missing_native_px".to_owned(),
                    effective_dpi_x: None,
                    effective_dpi_y: None,
                    min_required_dpi: min_req_dpi,
                    max_allowed_dpi: max_allow_dpi,
                });
                return;
            };
            let Some((dmin, dmax)) = jacobian_dpi_bounds(px, local_w, local_h, world) else {
                min_eff_dpi = Some(0.0);
                raster_violations.push(PreflightRasterViolation {
                    node_id: nid.clone(),
                    reason: "zero_or_invalid_dimensions".to_owned(),
                    effective_dpi_x: Some(0.0),
                    effective_dpi_y: Some(0.0),
                    min_required_dpi: min_req_dpi,
                    max_allowed_dpi: max_allow_dpi,
                });
                return;
            };
            min_eff_dpi = Some(min_eff_dpi.map_or(dmin, |c| c.min(dmin)));
            max_eff_dpi = Some(max_eff_dpi.map_or(dmax, |c| c.max(dmax)));

            if dmin + 1e-9 < min_req_dpi as f64 {
                raster_violations.push(PreflightRasterViolation {
                    node_id: nid.clone(),
                    reason: "below_min_dpi".to_owned(),
                    effective_dpi_x: finite_r3(dmin),
                    effective_dpi_y: finite_r3(dmax),
                    min_required_dpi: min_req_dpi,
                    max_allowed_dpi: max_allow_dpi,
                });
            }
            if let Some(mx) = max_allow_dpi {
                if dmax - 1e-9 > mx as f64 {
                    raster_violations.push(PreflightRasterViolation {
                        node_id: nid.clone(),
                        reason: "above_max_dpi".to_owned(),
                        effective_dpi_x: finite_r3(dmin),
                        effective_dpi_y: finite_r3(dmax),
                        min_required_dpi: min_req_dpi,
                        max_allowed_dpi: max_allow_dpi,
                    });
                }
            }
        };

    let node_ids_ordered: Vec<Id> = match eval_tree_opt {
        Some(t) => t.order.clone(),
        None => eval_doc.nodes.keys().cloned().collect(),
    };

    for nid in &node_ids_ordered {
        let is_vis = eval_tree_opt
            .map(|t| t.effective_visible(eval_doc, nid))
            .unwrap_or_else(|| eval_doc.nodes.get(nid).is_some_and(|n| n.visible()));
        if !is_vis {
            continue;
        }
        let Some(SceneNode::LinkedPanel(p)) = eval_doc.nodes.get(nid) else {
            continue;
        };
        let Some(src) = eval_doc.provenance.get(&p.source_id) else {
            continue;
        };
        let Some(ev) = src.current() else {
            continue;
        };
        let world = match (eval_tree_opt, eval_geom_opt) {
            (Some(t), Some(g)) => world_linear_for(eval_doc, t, g, nid),
            _ => crate::spatial::Affine::scale(p.scale),
        };
        let (cw, ch) = p.crop_rect.map_or((1.0, 1.0), |c| (c.w, c.h));
        let valid_geom = cw.is_finite()
            && cw > 0.0
            && ch.is_finite()
            && ch > 0.0
            && p.width_mm.is_finite()
            && p.width_mm > 0.0
            && p.height_mm.is_finite()
            && p.height_mm > 0.0;

        match ev.media.mime {
            Mime::Png => {
                let (lw, lh) = if valid_geom {
                    (p.width_mm / cw, p.height_mm / ch)
                } else {
                    (0.0, 0.0)
                };
                record_raster_box(nid, ev.media.native_px, lw, lh, &world);
            }
            Mime::Svg => match inputs.linked_art {
                None => unverified_svg_for_dpi += 1,
                Some(insp) => match insp.inspect(&ev.media.sha256) {
                    None => unverified_svg_for_dpi += 1,
                    Some(art) => {
                        let boxes: Vec<EmbeddedRasterBox> =
                            if !art.embedded_raster_boxes.is_empty() {
                                art.embedded_raster_boxes
                            } else {
                                art.embedded_rasters
                                    .into_iter()
                                    .map(|px| EmbeddedRasterBox {
                                        px,
                                        frac_w: 1.0,
                                        frac_h: 1.0,
                                    })
                                    .collect()
                            };
                        let fit_ok = valid_geom
                            && src.render.width_mm.is_finite()
                            && src.render.width_mm > 0.0
                            && src.render.height_mm.is_finite()
                            && src.render.height_mm > 0.0;
                        let fit = if fit_ok {
                            (p.width_mm / (src.render.width_mm * cw))
                                .min(p.height_mm / (src.render.height_mm * ch))
                        } else {
                            0.0
                        };
                        for eb in boxes {
                            let fw = if eb.frac_w.is_finite() && eb.frac_w > 0.0 {
                                eb.frac_w
                            } else {
                                0.0
                            };
                            let fh = if eb.frac_h.is_finite() && eb.frac_h > 0.0 {
                                eb.frac_h
                            } else {
                                0.0
                            };
                            let (lw, lh) = if fit_ok && fw > 0.0 && fh > 0.0 {
                                (src.render.width_mm * fw * fit, src.render.height_mm * fh * fit)
                            } else if valid_geom && fw > 0.0 && fh > 0.0 {
                                (p.width_mm * fw / cw, p.height_mm * fh / ch)
                            } else {
                                (0.0, 0.0)
                            };
                            record_raster_box(nid, Some(eb.px), lw, lh, &world);
                        }
                    }
                },
            },
            Mime::Json => {}
        }
    }

    let raster_passed = target_dpi_allowed
        && raster_violations.is_empty()
        && unverified_svg_for_dpi == 0;

    let raster_dpi = PreflightRasterDpiSection {
        min_required_dpi: min_req_dpi,
        max_allowed_dpi: max_allow_dpi,
        target_export_dpi,
        target_dpi_allowed,
        checked_raster_count,
        observed_min_effective_dpi: min_eff_dpi.and_then(finite_r3),
        observed_max_effective_dpi: max_eff_dpi.and_then(finite_r3),
        unverified_svg_panel_count: unverified_svg_for_dpi,
        violations: raster_violations,
        passed: raster_passed,
    };

    // -----------------------------------------------------------------------------------------
    // 3. Typography Floor (`>= 7.0 pt` OSI floor or stricter journal floor)
    // -----------------------------------------------------------------------------------------
    let floor_pt = preset_spec.effective_font_floor_pt;
    let mut checked_font_items = 0usize;
    let mut min_eff_pt: Option<f64> = None;
    let mut missing_glyph_count = 0usize;
    let mut unverified_svg_for_font = 0usize;
    let mut below_floor_items: Vec<PreflightFontViolation> = Vec::new();
    let mut glyph_engine_missing = false;

    let mut record_font_pt = |nid: &Id, kind: &str, raw_pt: f64, scale: f64| {
        checked_font_items += 1;
        if !raw_pt.is_finite() || raw_pt <= 0.0 || !scale.is_finite() || scale <= 0.0 {
            min_eff_pt = Some(0.0);
            below_floor_items.push(PreflightFontViolation {
                node_id: nid.clone(),
                kind: kind.to_owned(),
                effective_pt: Some(0.0),
                floor_pt: round_dp(floor_pt, 3),
            });
            return;
        }
        let eff = raw_pt * scale;
        if !eff.is_finite() || eff <= 0.0 {
            min_eff_pt = Some(0.0);
            below_floor_items.push(PreflightFontViolation {
                node_id: nid.clone(),
                kind: kind.to_owned(),
                effective_pt: Some(0.0),
                floor_pt: round_dp(floor_pt, 3),
            });
            return;
        }
        min_eff_pt = Some(min_eff_pt.map_or(eff, |c| c.min(eff)));
        if eff + 1e-9 < floor_pt {
            below_floor_items.push(PreflightFontViolation {
                node_id: nid.clone(),
                kind: kind.to_owned(),
                effective_pt: finite_r6(eff),
                floor_pt: round_dp(floor_pt, 3),
            });
        }
    };

    for nid in &node_ids_ordered {
        let is_vis = eval_tree_opt
            .map(|t| t.effective_visible(eval_doc, nid))
            .unwrap_or_else(|| eval_doc.nodes.get(nid).is_some_and(|n| n.visible()));
        if !is_vis {
            continue;
        }
        let sc = eval_tree_opt
            .map(|t| chain_scale(eval_doc, t, nid))
            .unwrap_or(1.0);
        let Some(node) = eval_doc.nodes.get(nid) else {
            continue;
        };
        match node {
            SceneNode::Text(t) => {
                let eff_runs = t.effective_runs();
                let has_sub_sup = eff_runs.iter().any(|r| {
                    !r.text.trim().is_empty() && r.baseline != crate::schema::Baseline::Normal
                });
                let min_run_pt = if has_sub_sup {
                    t.font_pt * 0.7
                } else {
                    t.font_pt
                };
                record_font_pt(nid, "text", min_run_pt, sc);
                match inputs.glyphs {
                    Some(g) => {
                        for r in &eff_runs {
                            missing_glyph_count +=
                                g.missing_glyphs(&r.text, r.bold, r.italic).len();
                        }
                    }
                    None => glyph_engine_missing = true,
                }
            }
            SceneNode::DataPlot(dp) => {
                let plot_scene = crate::data_plot::build_plot_scene(dp);
                let min_plot_pt = plot_scene
                    .texts
                    .iter()
                    .filter(|pt| !pt.text.trim().is_empty() && pt.font_pt.is_finite() && pt.font_pt > 0.0)
                    .map(|pt| pt.font_pt)
                    .fold(dp.effective_font_size_pt(), f64::min);
                record_font_pt(nid, "data_plot", min_plot_pt, sc);
                if !plot_scene.texts.is_empty() {
                    match inputs.glyphs {
                        Some(g) => {
                            for pt in &plot_scene.texts {
                                missing_glyph_count +=
                                    g.missing_glyphs(&pt.text, pt.bold, false).len();
                            }
                        }
                        None => glyph_engine_missing = true,
                    }
                }
            }
            SceneNode::Group(g) => {
                if let Some(panel) = &g.panel {
                    if !panel.letter.trim().is_empty() {
                        record_font_pt(nid, "panel_badge", panel.label_pt, sc);
                    }
                }
            }
            SceneNode::ScaleBar(b) => {
                let psc = eval_tree_opt
                    .map(|t| chain_scale(eval_doc, t, &b.panel_id))
                    .unwrap_or(1.0);
                record_font_pt(nid, "scale_bar", b.font_pt, psc);
            }
            SceneNode::LinkedPanel(p) => {
                let Some(src) = eval_doc.provenance.get(&p.source_id) else {
                    continue;
                };
                let Some(ev) = src.current() else {
                    continue;
                };
                if ev.media.mime == Mime::Svg {
                    let (cw, ch) = p.crop_rect.map_or((1.0, 1.0), |c| (c.w, c.h));
                    let fit_valid = cw.is_finite()
                        && cw > 0.0
                        && ch.is_finite()
                        && ch > 0.0
                        && src.render.width_mm.is_finite()
                        && src.render.width_mm > 0.0
                        && src.render.height_mm.is_finite()
                        && src.render.height_mm > 0.0
                        && p.width_mm.is_finite()
                        && p.width_mm > 0.0
                        && p.height_mm.is_finite()
                        && p.height_mm > 0.0;
                    let fit = if fit_valid {
                        (p.width_mm / (src.render.width_mm * cw))
                            .min(p.height_mm / (src.render.height_mm * ch))
                    } else {
                        0.0
                    };
                    match inputs.linked_art {
                        None => unverified_svg_for_font += 1,
                        Some(insp) => match insp.inspect(&ev.media.sha256) {
                            None => unverified_svg_for_font += 1,
                            Some(art) => {
                                missing_glyph_count += art.missing_glyphs;
                                if let Some(svg_pt) = art.min_font_pt {
                                    record_font_pt(nid, "linked_svg_text", svg_pt, fit * sc);
                                } else if !fit_valid {
                                    record_font_pt(nid, "linked_svg_text", 0.0, 0.0);
                                }
                            }
                        },
                    }
                }
            }
            _ => {}
        }
    }

    let typography_passed = below_floor_items.is_empty()
        && missing_glyph_count == 0
        && unverified_svg_for_font == 0
        && !glyph_engine_missing;

    let typography = PreflightTypographySection {
        floor_pt: round_dp(floor_pt, 3),
        journal_min_font_pt: round_dp(preset_spec.journal_min_font_pt, 3),
        checked_item_count: checked_font_items,
        observed_min_effective_pt: min_eff_pt.and_then(finite_r6),
        missing_glyph_count,
        unverified_svg_panel_count: unverified_svg_for_font,
        below_floor_items,
        passed: typography_passed,
    };

    // -----------------------------------------------------------------------------------------
    // 4. Okabe-Ito & Viénot/Brettel CVD Accessibility
    // -----------------------------------------------------------------------------------------
    let palette_id = doc.theme.palette_id;
    let uses_okabe_ito_palette = palette_id == PaletteId::OkabeIto;
    let uses_cvd_safe_theme = matches!(palette_id, PaletteId::OkabeIto | PaletteId::Monochrome);

    let mut categorical_colors: BTreeSet<HexColor> = BTreeSet::new();
    let mut all_active_colors: BTreeSet<HexColor> = BTreeSet::new();
    let mut fallback_rg_red = false;
    let mut fallback_rg_green = false;

    for nid in &node_ids_ordered {
        let is_vis = eval_tree_opt
            .map(|t| t.effective_visible(eval_doc, nid))
            .unwrap_or_else(|| eval_doc.nodes.get(nid).is_some_and(|n| n.visible()));
        if !is_vis {
            continue;
        }
        let Some(node) = eval_doc.nodes.get(nid) else {
            continue;
        };
        let theme = &eval_doc.theme;
        let mut push_cat = |h: HexColor| {
            if is_red(&h) {
                fallback_rg_red = true;
            }
            if is_green(&h) {
                fallback_rg_green = true;
            }
            all_active_colors.insert(h.clone());
            if !is_achromatic(&h) {
                categorical_colors.insert(h);
            }
        };
        match node {
            SceneNode::Shape(s) => {
                if let Some(f) = &s.fill {
                    push_cat(theme.resolve(f));
                }
                if let Some(p) = &s.fill_pattern {
                    push_cat(theme.resolve(&p.color));
                }
                if s.stroke_pt > 0.0 {
                    if let Some(st) = &s.stroke {
                        push_cat(theme.resolve(st));
                    }
                }
                for st in s
                    .extra_strokes
                    .iter()
                    .flatten()
                    .filter(|e| e.stroke_pt > 0.0)
                    .map(|e| &e.stroke)
                {
                    push_cat(theme.resolve(st));
                }
            }
            SceneNode::VectorPath(vp) => {
                if let Some(f) = &vp.fill {
                    push_cat(theme.resolve(f));
                }
                if let Some(p) = &vp.fill_pattern {
                    push_cat(theme.resolve(&p.color));
                }
                if vp.stroke_pt > 0.0 {
                    if let Some(st) = &vp.stroke {
                        push_cat(theme.resolve(st));
                    }
                }
                for st in vp
                    .extra_strokes
                    .iter()
                    .flatten()
                    .filter(|e| e.stroke_pt > 0.0)
                    .map(|e| &e.stroke)
                {
                    push_cat(theme.resolve(st));
                }
            }
            SceneNode::Connector(c) if c.stroke_pt > 0.0 => {
                push_cat(theme.resolve(&c.stroke));
            }
            SceneNode::Labware(l) => {
                push_cat(theme.resolve(&l.liquid));
            }
            SceneNode::Dna(d) => {
                for st in &d.strands {
                    push_cat(theme.resolve(st));
                }
            }
            SceneNode::Microplate(m) => {
                let valid_ramp = if m.color_encoding == Some(MicroplateColorEncoding::Continuous) {
                    m.color_ramp.as_ref().and_then(|r| {
                        let mn = r.min.unwrap_or(0.0);
                        let mx = r.max.unwrap_or(1.0);
                        (mn.is_finite() && mx.is_finite() && mn < mx).then_some((r, mn, mx))
                    })
                } else {
                    None
                };
                for w in &m.wells {
                    let resolved = match (&w.fill, w.status) {
                        (Some(f), _) => Some(theme.resolve(f)),
                        (None, WellStatus::Ok) => Some(theme.slots[0].clone()),
                        _ => None,
                    };
                    if let Some(h) = resolved {
                        let exempt = match (valid_ramp, w.status, w.value) {
                            (Some((ramp, mn, mx)), WellStatus::Ok, Some(v)) if v.is_finite() => {
                                let t = ((v - mn) / (mx - mn)).clamp(0.0, 1.0);
                                let expected = oklab_lerp_hex(&ramp.low, &ramp.high, t);
                                within_rgb_tolerance(&h, &expected, 1)
                            }
                            _ => false,
                        };
                        if !exempt {
                            push_cat(h);
                        }
                    }
                }
            }
            SceneNode::LinkedPanel(p) => {
                if let Some(ev) = eval_doc
                    .provenance
                    .get(&p.source_id)
                    .and_then(|s| s.current())
                {
                    if ev.media.mime == Mime::Svg {
                        if let Some(insp) = inputs.linked_art {
                            if let Some(art) = insp.inspect(&ev.media.sha256) {
                                for c in art.colors {
                                    push_cat(c);
                                }
                            }
                        }
                    }
                }
            }
            _ => {}
        }
    }

    let all_colors_okabe_ito_or_neutral = all_active_colors
        .iter()
        .all(is_achromatic_or_okabe_ito);
    let cat_vec: Vec<HexColor> = categorical_colors.into_iter().collect();
    let observed_min_de = min_protan_deutan_delta_e(&cat_vec);

    let (fig004_status, color_pair_conflicts, red_green_conflicts) = match &audit_rep_opt {
        Some(rep) => {
            let st = rep.check(Rule::Fig004).status;
            let cp = rep
                .all_findings()
                .filter(|f| f.rule == Rule::Fig004 && f.code.as_str() == "COLOR_PAIR")
                .count();
            let rg = rep
                .all_findings()
                .filter(|f| f.rule == Rule::Fig004 && f.code.as_str() == "RED_GREEN")
                .count();
            (st, cp, rg)
        }
        None => {
            let cp = usize::from(observed_min_de.is_some_and(|de| de < OSI_MIN_CVD_DELTA_E));
            let rg = usize::from(fallback_rg_red && fallback_rg_green);
            (
                if unverified_svg_for_font > 0 {
                    CheckStatus::Incomplete
                } else {
                    CheckStatus::Complete
                },
                cp,
                rg,
            )
        }
    };

    let cvd_passed = fig004_status != CheckStatus::Incomplete
        && color_pair_conflicts == 0
        && red_green_conflicts == 0;

    let cvd_accessibility = PreflightCvdSection {
        palette_id,
        uses_okabe_ito_palette,
        uses_cvd_safe_theme,
        all_colors_okabe_ito_or_neutral,
        min_delta_e_threshold: OSI_MIN_CVD_DELTA_E,
        observed_min_protan_deutan_delta_e: observed_min_de,
        color_pair_conflict_count: color_pair_conflicts,
        red_green_conflict_count: red_green_conflicts,
        fig004_status,
        passed: cvd_passed,
    };

    // -----------------------------------------------------------------------------------------
    // 5. `osi-handoff-v2` Linked-Panel Provenance & Integrity
    // -----------------------------------------------------------------------------------------
    let raw_prov = summarize_document_linked_panels(doc, inputs.sources);
    let handoff_requirement_ok = !opts.require_handoff_v2
        || raw_prov.handoff_v2_nodes == raw_prov.total_bound_nodes;
    let prov_passed = raw_prov.blocked_tampered_nodes == 0
        && raw_prov.missing_nodes == 0
        && raw_prov.stale_nodes == 0
        && handoff_requirement_ok;

    let prov_status = if !prov_passed && (raw_prov.blocked_tampered_nodes > 0 || raw_prov.missing_nodes > 0 || !handoff_requirement_ok) {
        PreflightProvenanceStatus::Failed
    } else if raw_prov.stale_nodes > 0 {
        PreflightProvenanceStatus::Stale
    } else if raw_prov.total_bound_nodes == 0 {
        PreflightProvenanceStatus::NoLinkedPanels
    } else {
        PreflightProvenanceStatus::Verified
    };

    let prov_items: Vec<PreflightPanelProvenanceItem> = raw_prov
        .items
        .into_iter()
        .map(|it| PreflightPanelProvenanceItem {
            node_id: it.node_id,
            source_id: it.source_id,
            producer_app: it.producer_app,
            app_version: it.app_version,
            from_handoff_v2: it.from_handoff_v2,
            mime: it.mime,
            media_sha256: (!opts.redact_sensitive).then(|| it.media_sha256.as_str().to_owned()),
            source_sha256: (!opts.redact_sensitive).then(|| it.source_sha256.as_str().to_owned()),
            raw_input_count: it.raw_input_count,
            native_px: it.native_px,
            um_per_px: it.um_per_px.and_then(finite_r6),
            link_state: it.link_state,
        })
        .collect();

    let panel_provenance = PreflightPanelProvenanceSection {
        status: prov_status,
        require_handoff_v2: opts.require_handoff_v2,
        total_bound_nodes: raw_prov.total_bound_nodes,
        handoff_v2_nodes: raw_prov.handoff_v2_nodes,
        verified_nodes: raw_prov.verified_nodes,
        stale_nodes: raw_prov.stale_nodes,
        missing_nodes: raw_prov.missing_nodes,
        blocked_tampered_nodes: raw_prov.blocked_tampered_nodes,
        calibrated_nodes: raw_prov.calibrated_nodes,
        privacy_redacted: opts.redact_sensitive,
        items: prov_items,
        passed: prov_passed,
    };

    // -----------------------------------------------------------------------------------------
    // 6. Reviewer #2 Roll-Up & Overall Gate
    // -----------------------------------------------------------------------------------------
    let reviewer_audit = match &audit_rep_opt {
        Some(rep) => {
            // Filter out `FIG-006` nominal `WIDTH`/`HEIGHT` mismatches when `dimensions` already
            // validated the exact `preset_spec` column/range bounds (e.g. 1.5-column presets or PLOS range).
            let effective_errors: Vec<_> = rep
                .errors
                .iter()
                .filter(|f| {
                    !(f.rule == Rule::Fig006
                        && ((f.code.as_str() == "WIDTH" && dimensions.width_within_bounds)
                            || (f.code.as_str() == "HEIGHT" && dimensions.height_within_bounds)))
                })
                .collect();
            let mut err_rules: Vec<Rule> = effective_errors.iter().map(|f| f.rule).collect();
            err_rules.sort();
            err_rules.dedup();
            let mut warn_rules: Vec<Rule> = rep.warnings.iter().map(|f| f.rule).collect();
            warn_rules.sort();
            warn_rules.dedup();
            // `osi-handoff-v2` envelopes have a closed schema without legacy v1 `Transfer.evidence.audit`,
            // so `FIG-012` marks `Incomplete(Unsupported)` when `audit` is `None`. Do not deadlock
            // verified `osi-handoff-v2` figures on `FIG-012` while keeping all other `Incomplete` checks
            // (and non-handoff-v2 missing upstream audits) strictly fail-closed.
            let all_unreported_audits_are_handoff_v2 = doc.provenance.values().all(|src| {
                src.selector.app == crate::schema::App::Local
                    || src.current().is_none_or(|ev| {
                        ev.audit.is_some() || ev.app_version.starts_with("osi-handoff-v2:")
                    })
            });
            let inc_count = rep
                .checks
                .iter()
                .filter(|c| {
                    c.status == CheckStatus::Incomplete
                        && !(c.rule == Rule::Fig012 && all_unreported_audits_are_handoff_v2)
                })
                .count();
            let eff_gate = if !effective_errors.is_empty() {
                GateStatus::Blocked
            } else if inc_count > 0 {
                GateStatus::Incomplete
            } else if !rep.warnings.is_empty() {
                GateStatus::Review
            } else {
                GateStatus::Pass
            };
            let eff_score = if inc_count > 0 {
                None
            } else {
                Some(
                    (100 - 10 * effective_errors.len() as i64 - 2 * rep.warnings.len() as i64)
                        .max(0),
                )
            };
            PreflightReviewerAuditSummary {
                gate_status: eff_gate,
                score: eff_score,
                blocking_error_count: effective_errors.len(),
                warning_count: rep.warnings.len(),
                incomplete_check_count: inc_count,
                error_rules: err_rules,
                warning_rules: warn_rules,
            }
        }
        None => PreflightReviewerAuditSummary {
            gate_status: GateStatus::Blocked,
            score: None,
            blocking_error_count: 1,
            warning_count: 0,
            incomplete_check_count: 0,
            error_rules: vec![Rule::Fig007],
            warning_rules: vec![],
        },
    };

    let all_sections_passed = dimensions.passed
        && raster_dpi.passed
        && typography.passed
        && cvd_accessibility.passed
        && panel_provenance.passed;

    let overall_passed = all_sections_passed
        && reviewer_audit.blocking_error_count == 0
        && reviewer_audit.incomplete_check_count == 0;

    let status = if !all_sections_passed || reviewer_audit.blocking_error_count > 0 {
        GateStatus::Blocked
    } else if reviewer_audit.incomplete_check_count > 0 {
        GateStatus::Incomplete
    } else if reviewer_audit.warning_count > 0 {
        GateStatus::Review
    } else {
        GateStatus::Pass
    };

    OsiPreflightReportV1 {
        schema_version: OSI_PREFLIGHT_SCHEMA.to_owned(),
        document_id: doc.document_id.clone(),
        rev: inputs.rev,
        document_preset: doc.journal_preset,
        evaluated_preset: preset_spec,
        target,
        passed: overall_passed,
        status,
        dimensions,
        raster_dpi,
        typography,
        cvd_accessibility,
        panel_provenance,
        reviewer_audit,
    }
}
