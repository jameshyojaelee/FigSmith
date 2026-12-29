use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use thiserror::Error;

use crate::color_oklab::{
    is_skin_tone_oklab, parse_css_rgb, rgb_to_oklab, PaletteHarmonizer, Rgb8, StudioTheme,
};
use crate::firewall::{sanitize_and_validate, FirewallConfig, FirewallError};
use crate::license::{
    check_trademark_firewall, parse_allowed_spdx, validate_source_license_invariants, AllowedSpdx,
    LegalError,
};

/// Binding 4-Tier Per-Icon Normalization classification per Ruling R-16.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum NormalizationTier {
    HarmonizeFull,
    HarmonizePreserveShading,
    CompositeMultiSlot,
    PreserveVerbatimSanitized,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AnchorPort {
    pub name: String,
    pub x: f32,
    pub y: f32,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct IconInputMeta {
    pub id: String,
    pub title: String,
    pub source: String,
    pub source_url: String,
    pub author: String,
    pub raw_license: String,
    pub collection: Option<String>,
    pub category: String,
    pub prior_modifications: Vec<String>,
    /// True if domain semantics forbid hue remapping (e.g., CPK chemistry, arterial/venous).
    #[serde(default)]
    pub preserve_semantic_colors: bool,
    /// Optional override for natural-hue preservation (Animals, Plants, skin-tone anatomy).
    /// `None` = auto-detect from metadata & palette; `Some(true)` = force preserve; `Some(false)` = disable.
    #[serde(default)]
    pub preserve_natural_hue: Option<bool>,
}

#[derive(Debug, Clone)]
pub struct NormalizeOptions {
    pub theme: StudioTheme,
    pub firewall: FirewallConfig,
    /// Canonical minor-axis target (Ruling R-05: 128.0).
    pub canonical_size: f32,
    /// Safe margin on each side (Ruling R-05: 6.0 -> 116x116 safe box).
    pub padding: f32,
    /// Elongated icon major-axis cap (Ruling R-05: 256.0).
    pub max_major_axis: f32,
    /// Minimum silhouette IoU before automated Kill Switch triggers fallback (R-16).
    pub min_silhouette_iou: f32,
}

impl Default for NormalizeOptions {
    fn default() -> Self {
        Self {
            theme: StudioTheme::FigSmithEditorial,
            firewall: FirewallConfig::default(),
            canonical_size: 128.0,
            padding: 6.0,
            max_major_axis: 256.0,
            min_silhouette_iou: 0.90,
        }
    }
}

/// Distinguishes actively restyled outputs from identity fallbacks so downstream metrics
/// never conflate `1.0` verbatim identity fallbacks with actively restyled SVGs.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
pub enum NormalizationMode {
    /// Actively restyled (HarmonizeFull / HarmonizePreserveShading / CompositeMultiSlot) and passed QA.
    #[default]
    Restyled,
    /// Classified up-front as `PreserveVerbatimSanitized` (identity pass; no restyling attempted).
    VerbatimIdentity,
    /// Attempted restyling failed raster QA and fell back to sanitized verbatim identity.
    KillSwitchFallback,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QaMetrics {
    pub path_count: usize,
    pub gradient_count: usize,
    pub distinct_hue_clusters: usize,
    /// Final emitted SVG silhouette IoU against the sanitized verbatim canonical SVG.
    pub silhouette_iou: f32,
    /// Pre-fallback silhouette IoU of the attempted restyle (`None` if up-front `VerbatimIdentity`).
    #[serde(default)]
    pub attempted_silhouette_iou: Option<f32>,
    /// Foreground pixel recall of the final emitted SVG (`intersection / original_foreground_area`).
    #[serde(default)]
    pub before_recall: f32,
    /// Pre-fallback foreground recall of the attempted restyle (`None` if up-front `VerbatimIdentity`).
    #[serde(default)]
    pub attempted_before_recall: Option<f32>,
    /// True whenever the final emitted SVG is an identity fallback rather than an actively restyled SVG.
    #[serde(default)]
    pub fallback_used: bool,
    /// Explicit normalization outcome separating active restyling from identity fallbacks.
    #[serde(default)]
    pub normalization_mode: NormalizationMode,
    pub light_ink_fraction: f32,
    pub dark_ink_fraction: f32,
    pub stroke_min_before_px: Option<f32>,
    pub stroke_min_after_px: Option<f32>,
    pub added_contour_keyline: bool,
    pub kill_switch_triggered: bool,
    pub kill_switch_reason: Option<String>,
    pub raw_bytes: usize,
    pub normalized_bytes: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct NormalizedIcon {
    pub id: String,
    pub title: String,
    pub source: String,
    pub source_url: String,
    pub author: String,
    pub spdx: AllowedSpdx,
    pub zero_attribution_eligible: bool,
    pub cc_by_3_strict_warning: bool,
    pub category: String,
    pub preserve_natural_hue: bool,
    pub viewbox_width: f32,
    pub viewbox_height: f32,
    pub tier: NormalizationTier,
    pub sha256_raw: String,
    pub sha256_norm: String,
    pub modifications_history: Vec<String>,
    pub anchor_ports: Vec<AnchorPort>,
    pub qa: QaMetrics,
    /// Sanitized canonical SVG (original artist palette, safe viewBox & IDs) — enables instant non-destructive toggle.
    pub verbatim_svg: String,
    /// Harmonized canonical SVG in the requested StudioTheme.
    pub normalized_svg: String,
}

#[derive(Debug, Error)]
pub enum NormalizeError {
    #[error("legal firewall rejected icon: {0}")]
    Legal(#[from] LegalError),
    #[error("security firewall rejected icon: {0}")]
    Firewall(#[from] FirewallError),
    #[error("usvg parse failed: {0}")]
    UsvgParse(String),
    #[error("icon contains no visible vector geometry")]
    EmptyGeometry,
    #[error("internal XML rewrite failed: {0}")]
    Rewrite(String),
}

fn sha256_hex(bytes: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(bytes);
    let digest = hasher.finalize();
    let mut s = String::with_capacity(64);
    for b in digest {
        use std::fmt::Write;
        let _ = write!(&mut s, "{b:02x}");
    }
    s
}

/// Strictly sandboxed `usvg::Options` (zero host filesystem access, zero external images).
pub fn sandboxed_usvg_options() -> usvg::Options {
    usvg::Options {
        resources_dir: None,
        ..Default::default()
    }
}

/// Strictly sandboxed `usvg::Resolvers` blocking ALL image loads (data or filesystem).
#[allow(clippy::needless_update)]
pub fn sandboxed_usvg_resolvers() -> usvg::Resolvers<'static> {
    usvg::Resolvers {
        image_href: usvg::ImageHrefResolver {
            resolve_data: Box::new(|_, _, _, _| None),
            resolve_string: Box::new(|_, _, _| None),
        },
        ..Default::default()
    }
}

fn tokenize_lower(text: &str) -> Vec<String> {
    text.split(|c: char| !c.is_ascii_alphanumeric())
        .filter(|tok| !tok.is_empty())
        .map(|tok| tok.to_ascii_lowercase())
        .collect()
}

const NATURAL_ANIMAL_TOKENS: &[&str] = &[
    "animal",
    "animals",
    "mammal",
    "mammals",
    "bird",
    "birds",
    "fish",
    "fishes",
    "reptile",
    "amphibian",
    "insect",
    "insects",
    "arthropod",
    "rodent",
    "mouse",
    "mice",
    "rat",
    "rats",
    "horse",
    "horses",
    "equine",
    "zebrafish",
    "drosophila",
    "elegans",
    "frog",
    "xenopus",
    "monkey",
    "macaque",
    "primate",
    "dog",
    "cat",
    "pig",
    "porcine",
    "sheep",
    "ovine",
    "rabbit",
    "chicken",
    "cow",
    "bovine",
    "bee",
    "butterfly",
    "bat",
    "whale",
    "shark",
    "mosquito",
    "tick",
    "wildlife",
    "fauna",
    "organism",
    "organisms",
    "livestock",
    "phylopic",
];

const NATURAL_PLANT_TOKENS: &[&str] = &[
    "plant",
    "plants",
    "botany",
    "botanical",
    "flora",
    "flower",
    "flowers",
    "sunflower",
    "leaf",
    "leaves",
    "tree",
    "trees",
    "arabidopsis",
    "maize",
    "corn",
    "wheat",
    "rice",
    "seed",
    "seeds",
    "seedling",
    "root",
    "roots",
    "fruit",
    "crop",
    "crops",
    "algae",
    "moss",
    "fern",
    "fungi",
    "fungus",
    "mushroom",
    "chloroplast",
];

const SKIN_ANATOMY_TOKENS: &[&str] = &[
    "human",
    "person",
    "people",
    "patient",
    "doctor",
    "clinician",
    "hand",
    "hands",
    "face",
    "head",
    "skin",
    "epidermis",
    "dermis",
    "arm",
    "leg",
    "foot",
    "feet",
    "body",
    "embryo",
    "fetus",
    "pregnant",
    "pediatric",
    "portrait",
];

const ANATOMY_CONTEXT_TOKENS: &[&str] = &[
    "anatomy",
    "anatomical",
    "human",
    "clinical",
    "medical",
    "organ",
    "organs",
    "body",
    "dermatology",
    "physiology",
];

/// Auto-detect whether an icon depicts realistic Animals, Plants, or skin-tone human anatomy
/// whose natural hues should NOT be arbitrarily re-hued by categorical palettes like Okabe-Ito.
/// Respects explicit `meta.preserve_natural_hue` overrides (`Some(true)` / `Some(false)`).
pub fn detect_preserve_natural_hue(meta: &IconInputMeta, colors: &[Rgb8]) -> bool {
    if let Some(override_val) = meta.preserve_natural_hue {
        return override_val;
    }

    let mut tokens = tokenize_lower(&meta.category);
    tokens.extend(tokenize_lower(&meta.title));
    tokens.extend(tokenize_lower(&meta.id));

    for tok in &tokens {
        if NATURAL_ANIMAL_TOKENS.contains(&tok.as_str())
            || NATURAL_PLANT_TOKENS.contains(&tok.as_str())
            || SKIN_ANATOMY_TOKENS.contains(&tok.as_str())
        {
            return true;
        }
    }

    // Palette-based skin-tone anatomy auto-detection
    let chromatic: Vec<_> = colors
        .iter()
        .map(|&c| rgb_to_oklab(c))
        .filter(|lab| lab.chroma() >= 0.035)
        .collect();
    if chromatic.is_empty() {
        return false;
    }
    let skin_hits = chromatic.iter().filter(|&&lab| is_skin_tone_oklab(lab)).count();
    let skin_ratio = skin_hits as f64 / chromatic.len() as f64;

    let is_anatomy_context = tokens
        .iter()
        .any(|t| ANATOMY_CONTEXT_TOKENS.contains(&t.as_str()));
    if is_anatomy_context && skin_hits >= 1 && skin_ratio >= 0.25 {
        return true;
    }
    // Multi-shade realistic skin palette even without explicit category tag
    skin_hits >= 2 && skin_ratio >= 0.60
}

const TRANSMEMBRANE_TOKENS: &[&str] = &[
    "receptor",
    "receptors",
    "channel",
    "channels",
    "transporter",
    "transporters",
    "transmembrane",
    "gpcr",
    "integrin",
    "porin",
    "pump",
    "atpase",
    "tcr",
    "bcr",
    "tlr",
    "rtk",
    "cadherin",
    "selectin",
    "aquaporin",
    "symporter",
    "antiporter",
    "ionchannel",
];

/// Detect whether an icon represents a transmembrane receptor / channel / transporter
/// warranting `extracellular`, `membrane_mid`, and `intracellular` snap ports.
pub fn is_transmembrane_icon(meta: &IconInputMeta) -> bool {
    let mut tokens = tokenize_lower(&meta.category);
    tokens.extend(tokenize_lower(&meta.title));
    tokens.extend(tokenize_lower(&meta.id));
    tokens
        .iter()
        .any(|t| TRANSMEMBRANE_TOKENS.contains(&t.as_str()))
}

/// Compute tight geometric bounding box of all visible paths in a `usvg::Tree`, including strokes.
fn compute_tight_tree_bounds(tree: &usvg::Tree) -> Option<(f32, f32, f32, f32)> {
    let mut min_x = f32::INFINITY;
    let mut min_y = f32::INFINITY;
    let mut max_x = f32::NEG_INFINITY;
    let mut max_y = f32::NEG_INFINITY;

    fn visit(
        group: &usvg::Group,
        min_x: &mut f32,
        min_y: &mut f32,
        max_x: &mut f32,
        max_y: &mut f32,
    ) {
        for node in group.children() {
            match node {
                usvg::Node::Group(g) => visit(g, min_x, min_y, max_x, max_y),
                usvg::Node::Path(p) => {
                    if !p.is_visible() {
                        continue;
                    }
                    if let Some(b) = p.abs_stroke_bounding_box() {
                        if b.width() > 0.0 || b.height() > 0.0 {
                            *min_x = min_x.min(b.left());
                            *min_y = min_y.min(b.top());
                            *max_x = max_x.max(b.right());
                            *max_y = max_y.max(b.bottom());
                        }
                    }
                }
                usvg::Node::Text(t) => {
                    visit(t.flattened(), min_x, min_y, max_x, max_y);
                }
                usvg::Node::Image(_) => {}
            }
        }
    }

    visit(tree.root(), &mut min_x, &mut min_y, &mut max_x, &mut max_y);
    if min_x.is_finite() && max_x > min_x && max_y > min_y {
        Some((min_x, min_y, max_x - min_x, max_y - min_y))
    } else {
        None
    }
}

/// Compute canonical `(vb_w, vb_h, scale, tx, ty)` so tight content fits cleanly inside safe box.
fn compute_canonical_viewport(
    bx: f32,
    by: f32,
    bw: f32,
    bh: f32,
    opts: &NormalizeOptions,
) -> (f32, f32, f32, f32, f32) {
    let aspect = bw / bh;
    let (vb_w, vb_h) = if aspect > 2.0 {
        let w = (opts.canonical_size * aspect.min(opts.max_major_axis / opts.canonical_size))
            .round();
        (w, opts.canonical_size)
    } else if aspect < 0.5 {
        let h =
            (opts.canonical_size * (1.0 / aspect).min(opts.max_major_axis / opts.canonical_size))
                .round();
        (opts.canonical_size, h)
    } else {
        (opts.canonical_size, opts.canonical_size)
    };

    let safe_w = (vb_w - 2.0 * opts.padding).max(16.0);
    let safe_h = (vb_h - 2.0 * opts.padding).max(16.0);
    let scale = (safe_w / bw).min(safe_h / bh);
    let drawn_w = bw * scale;
    let drawn_h = bh * scale;
    let tx = (vb_w - drawn_w) * 0.5 - bx * scale;
    let ty = (vb_h - drawn_h) * 0.5 - by * scale;
    (vb_w, vb_h, scale, tx, ty)
}

#[derive(Debug, Default)]
struct SvgInventory {
    path_count: usize,
    gradient_count: usize,
    filled_path_count: usize,
    stroked_path_count: usize,
    translucent_path_count: usize,
    colors: Vec<Rgb8>,
    min_stroke_scaled: Option<f32>,
}

/// 2x2 linear part of an SVG Current Transformation Matrix (CTM), tracking cumulative ancestor
/// `<g transform="...">` and element `transform="..."` scales so stroke widths are normalized
/// using true rendered pixels (`effective_scale = ancestor_ctm_scale * outer_scale`, `FATAL-4`).
#[derive(Debug, Clone, Copy)]
struct Ctm2x2 {
    a: f64,
    b: f64,
    c: f64,
    d: f64,
}

impl Ctm2x2 {
    const IDENTITY: Self = Self {
        a: 1.0,
        b: 0.0,
        c: 0.0,
        d: 1.0,
    };

    fn mul(self, rhs: Self) -> Self {
        Self {
            a: self.a * rhs.a + self.c * rhs.b,
            b: self.b * rhs.a + self.d * rhs.b,
            c: self.a * rhs.c + self.c * rhs.d,
            d: self.b * rhs.c + self.d * rhs.d,
        }
    }

    fn concat_transform_attr(self, attr: &str) -> Self {
        let mut cur = self;
        let mut rest = attr;
        while let Some(open) = rest.find('(') {
            let fname = rest[..open]
                .trim()
                .trim_start_matches(',')
                .trim()
                .to_ascii_lowercase();
            let after = &rest[open + 1..];
            let Some(close) = after.find(')') else {
                break;
            };
            let nums: Vec<f64> = after[..close]
                .split(|ch: char| ch == ',' || ch.is_ascii_whitespace())
                .filter(|s| !s.is_empty())
                .filter_map(|s| s.parse::<f64>().ok())
                .collect();
            match fname.as_str() {
                "scale" => {
                    if let Some(&sx) = nums.first() {
                        let sy = nums.get(1).copied().unwrap_or(sx);
                        cur = cur.mul(Self {
                            a: sx,
                            b: 0.0,
                            c: 0.0,
                            d: sy,
                        });
                    }
                }
                "matrix" if nums.len() >= 4 => {
                    cur = cur.mul(Self {
                        a: nums[0],
                        b: nums[1],
                        c: nums[2],
                        d: nums[3],
                    });
                }
                "rotate" => {
                    if let Some(&deg) = nums.first() {
                        let (s, co) = deg.to_radians().sin_cos();
                        cur = cur.mul(Self {
                            a: co,
                            b: s,
                            c: -s,
                            d: co,
                        });
                    }
                }
                "skewx" => {
                    if let Some(&deg) = nums.first() {
                        cur = cur.mul(Self {
                            a: 1.0,
                            b: 0.0,
                            c: deg.to_radians().tan(),
                            d: 1.0,
                        });
                    }
                }
                "skewy" => {
                    if let Some(&deg) = nums.first() {
                        cur = cur.mul(Self {
                            a: 1.0,
                            b: deg.to_radians().tan(),
                            c: 0.0,
                            d: 1.0,
                        });
                    }
                }
                _ => {}
            }
            rest = &after[close + 1..];
        }
        cur
    }

    fn effective_scale(self) -> f32 {
        let sx = self.a.hypot(self.b);
        let sy = self.c.hypot(self.d);
        let s = (sx * sy).sqrt();
        if s.is_finite() && s > 1e-9 {
            s as f32
        } else {
            1.0
        }
    }
}

fn node_stroke_scale(node: roxmltree::Node<'_, '_>, node_ctm: Ctm2x2, outer_scale: f32) -> f32 {
    if node
        .attribute("vector-effect")
        .is_some_and(|v| v.trim().eq_ignore_ascii_case("non-scaling-stroke"))
    {
        return 1.0;
    }
    let s = node_ctm.effective_scale() * outer_scale;
    if s.is_finite() && s > 1e-9 {
        s
    } else {
        outer_scale
    }
}

fn inspect_svg_inventory(svg_xml: &str, outer_scale: f32) -> Result<SvgInventory, NormalizeError> {
    let doc =
        roxmltree::Document::parse(svg_xml).map_err(|e| NormalizeError::Rewrite(e.to_string()))?;
    let mut inv = SvgInventory::default();

    fn walk(
        node: roxmltree::Node<'_, '_>,
        parent_ctm: Ctm2x2,
        outer_scale: f32,
        inv: &mut SvgInventory,
    ) {
        let node_ctm = match node.attribute("transform") {
            Some(t) => parent_ctm.concat_transform_attr(t),
            None => parent_ctm,
        };
        let tag = node.tag_name().name();
        match tag {
            "path" | "rect" | "circle" | "ellipse" | "polygon" | "polyline" | "line" => {
                inv.path_count += 1;
                if let Some(op) = node
                    .attribute("opacity")
                    .or_else(|| node.attribute("fill-opacity"))
                    .and_then(|v| v.parse::<f32>().ok())
                {
                    if op < 0.75 {
                        inv.translucent_path_count += 1;
                    }
                }
                if let Some(fill) = node.attribute("fill") {
                    if !fill.eq_ignore_ascii_case("none")
                        && !fill.eq_ignore_ascii_case("transparent")
                    {
                        inv.filled_path_count += 1;
                    }
                    if let Some(rgb) = parse_css_rgb(fill) {
                        inv.colors.push(rgb);
                    }
                }
                if let Some(stroke) = node.attribute("stroke") {
                    if !stroke.eq_ignore_ascii_case("none") {
                        inv.stroked_path_count += 1;
                        if let Some(rgb) = parse_css_rgb(stroke) {
                            inv.colors.push(rgb);
                        }
                        let sw = node
                            .attribute("stroke-width")
                            .and_then(|v| v.trim_end_matches("px").parse::<f32>().ok())
                            .unwrap_or(1.0);
                        let effective_scale = node_stroke_scale(node, node_ctm, outer_scale);
                        let eff = sw * effective_scale;
                        if eff > 0.0 && eff.is_finite() {
                            inv.min_stroke_scaled = Some(match inv.min_stroke_scaled {
                                Some(prev) => prev.min(eff),
                                None => eff,
                            });
                        }
                    }
                }
            }
            "linearGradient" | "radialGradient" => {
                inv.gradient_count += 1;
            }
            "stop" => {
                if let Some(sc) = node.attribute("stop-color") {
                    if let Some(rgb) = parse_css_rgb(sc) {
                        inv.colors.push(rgb);
                    }
                }
            }
            _ => {}
        }

        for child in node.children().filter(|c| c.is_element()) {
            walk(child, node_ctm, outer_scale, inv);
        }
    }

    walk(doc.root_element(), Ctm2x2::IDENTITY, outer_scale, &mut inv);
    Ok(inv)
}

/// Classify icon into the binding 4-Tier system (Ruling R-16).
fn classify_tier(
    inv: &SvgInventory,
    distinct_hue_clusters: usize,
    meta: &IconInputMeta,
) -> NormalizationTier {
    let cat_l = meta.category.to_ascii_lowercase();
    let title_l = meta.title.to_ascii_lowercase();
    let is_cpk_or_semantic = meta.preserve_semantic_colors
        || cat_l.contains("amino-acid")
        || cat_l.contains("chemistry")
        || title_l.contains("artery")
        || title_l.contains("vein");

    if is_cpk_or_semantic || inv.path_count > 450 {
        return NormalizationTier::PreserveVerbatimSanitized;
    }
    if inv.path_count > 120 || distinct_hue_clusters >= 4 {
        return NormalizationTier::CompositeMultiSlot;
    }
    if inv.gradient_count > 0 || inv.translucent_path_count > 2 {
        return NormalizationTier::HarmonizePreserveShading;
    }
    NormalizationTier::HarmonizeFull
}

/// Idempotent power-law stroke normalization in source units using the full cumulative CTM scale
/// (`effective_scale = ancestor_ctm_scale * outer_scale`, `FATAL-4`).
///
/// - Strokes already inside the target editorial band (`[1.15, 2.05]` px for `HarmonizeFull`,
///   `[0.90, 2.40]` px for shaded/composite tiers) stay unchanged so re-normalization is idempotent.
/// - Thick structural fill-less strokes (`!has_fill`, e.g. `niaid_720` stroked bars) are preserved
///   rather than crushed down to thin outlines.
fn normalize_stroke_width_in_source_units(
    raw_sw: f32,
    effective_scale: f32,
    tier: NormalizationTier,
    has_fill: bool,
) -> f32 {
    let eff = raw_sw * effective_scale;
    if eff <= 0.0 || !eff.is_finite() || effective_scale <= 0.0 || !effective_scale.is_finite() {
        return raw_sw;
    }
    let target_eff = match tier {
        NormalizationTier::PreserveVerbatimSanitized => eff,
        NormalizationTier::HarmonizeFull => {
            if (1.15..=2.05).contains(&eff) || (!has_fill && eff > 2.05) {
                eff
            } else {
                // Pull hairlines up & tame heavy filled-shape outlines smoothly into [1.15, 2.05] px
                (1.55 * (eff / 1.55).powf(0.45)).clamp(1.15, 2.05)
            }
        }
        NormalizationTier::HarmonizePreserveShading | NormalizationTier::CompositeMultiSlot => {
            if eff < 0.90 {
                (0.95 + eff * 0.25).clamp(0.95, 1.35)
            } else if eff > 2.40 && has_fill {
                (1.65 * (eff / 1.65).powf(0.45)).clamp(1.50, 2.25)
            } else {
                eff
            }
        }
    };
    target_eff / effective_scale
}

fn theme_slug(theme: StudioTheme) -> &'static str {
    match theme {
        StudioTheme::FigSmithEditorial => "figsmith-editorial",
        StudioTheme::OkabeItoCvd => "okabe-ito-cvd",
        StudioTheme::NaturePastel => "nature-pastel",
        StudioTheme::MonochromeSlate => "monochrome-slate",
        StudioTheme::DarkPresentation => "dark-presentation",
        StudioTheme::OriginalArtist => "original-artist",
    }
}

fn tier_slug(tier: NormalizationTier) -> &'static str {
    match tier {
        NormalizationTier::HarmonizeFull => "harmonize-full",
        NormalizationTier::HarmonizePreserveShading => "harmonize-preserve-shading",
        NormalizationTier::CompositeMultiSlot => "composite-multi-slot",
        NormalizationTier::PreserveVerbatimSanitized => "preserve-verbatim-sanitized",
    }
}

fn parse_tier_slug(s: &str) -> Option<NormalizationTier> {
    match s {
        "harmonize-full" => Some(NormalizationTier::HarmonizeFull),
        "harmonize-preserve-shading" => Some(NormalizationTier::HarmonizePreserveShading),
        "composite-multi-slot" => Some(NormalizationTier::CompositeMultiSlot),
        "preserve-verbatim-sanitized" => Some(NormalizationTier::PreserveVerbatimSanitized),
        _ => None,
    }
}

fn canvas_spec(opts: &NormalizeOptions) -> String {
    format!(
        "{:.0}:{:.0}:{:.0}",
        opts.canonical_size, opts.padding, opts.max_major_axis
    )
}

struct NormalizationStamp {
    theme: &'static str,
    tier: &'static str,
    canvas: String,
    contour: bool,
    semantic: bool,
    natural_hue: bool,
}

/// Rewrite canonical `usvg`-flattened SVG into normalized `viewBox`, applying tier-specific
/// CTM-aware stroke unification, optional clean contour keyline on flat unstroked silhouettes,
/// and Oklab theme mapping.
#[allow(clippy::too_many_arguments)]
fn rewrite_canonical_svg(
    usvg_xml: &str,
    vb_w: f32,
    vb_h: f32,
    scale: f32,
    tx: f32,
    ty: f32,
    tier: NormalizationTier,
    harmonizer: &PaletteHarmonizer,
    add_silhouette_contour: bool,
    stamp: Option<&NormalizationStamp>,
) -> Result<(String, Option<f32>), NormalizeError> {
    let doc =
        roxmltree::Document::parse(usvg_xml).map_err(|e| NormalizeError::Rewrite(e.to_string()))?;
    let root = doc.root_element();

    let mut w = xmlwriter::XmlWriter::new(xmlwriter::Options {
        indent: xmlwriter::Indent::None,
        ..Default::default()
    });
    w.start_element("svg");
    w.write_attribute("xmlns", "http://www.w3.org/2000/svg");
    w.write_attribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
    w.write_attribute("viewBox", &format!("0 0 {vb_w} {vb_h}"));
    w.write_attribute("width", &format!("{vb_w}"));
    w.write_attribute("height", &format!("{vb_h}"));

    let mut min_stroke_after: Option<f32> = None;

    // Emit <defs> directly (locking each gradient to a single Oklab cluster to prevent rainbow banding!)
    for child in root.children().filter(|c| c.is_element()) {
        if child.tag_name().name() == "defs" {
            emit_rewritten_node(
                child,
                Ctm2x2::IDENTITY,
                scale,
                tier,
                harmonizer,
                false,
                None,
                &mut min_stroke_after,
                &mut w,
            );
        }
    }

    // Wrap all visible drawable geometry in one canonical centering transform group
    w.start_element("g");
    w.write_attribute("id", "figsmith-root");
    w.write_attribute(
        "transform",
        &format!("translate({tx:.4},{ty:.4}) scale({scale:.6})"),
    );
    if let Some(st) = stamp {
        w.write_attribute("data-figsmith-normalized", "v1");
        w.write_attribute("data-figsmith-theme", st.theme);
        w.write_attribute("data-figsmith-tier", st.tier);
        w.write_attribute("data-figsmith-canvas", &st.canvas);
        w.write_attribute(
            "data-figsmith-contour",
            if st.contour { "1" } else { "0" },
        );
        w.write_attribute(
            "data-figsmith-semantic",
            if st.semantic { "1" } else { "0" },
        );
        w.write_attribute(
            "data-figsmith-natural-hue",
            if st.natural_hue { "1" } else { "0" },
        );
    }

    for child in root.children().filter(|c| c.is_element()) {
        if child.tag_name().name() != "defs" {
            emit_rewritten_node(
                child,
                Ctm2x2::IDENTITY,
                scale,
                tier,
                harmonizer,
                add_silhouette_contour,
                None,
                &mut min_stroke_after,
                &mut w,
            );
        }
    }

    w.end_element(); // </g>
    w.end_element(); // </svg>
    Ok((w.end_document(), min_stroke_after))
}

#[allow(clippy::too_many_arguments)]
fn emit_rewritten_node(
    node: roxmltree::Node<'_, '_>,
    parent_ctm: Ctm2x2,
    outer_scale: f32,
    tier: NormalizationTier,
    harmonizer: &PaletteHarmonizer,
    add_silhouette_contour: bool,
    locked_gradient_cluster: Option<usize>,
    min_stroke_after: &mut Option<f32>,
    w: &mut xmlwriter::XmlWriter,
) {
    let node_ctm = match node.attribute("transform") {
        Some(t) => parent_ctm.concat_transform_attr(t),
        None => parent_ctm,
    };
    let effective_scale = node_stroke_scale(node, node_ctm, outer_scale);
    let tag = node.tag_name().name();
    // On DarkPresentation, even high-path monochrome silhouettes invert cleanly (#233044 -> #E2E8F0)
    let monochrome_dark_invert = harmonizer.theme == StudioTheme::DarkPresentation
        && harmonizer.clusters.is_empty();
    let preserve_strength = match tier {
        NormalizationTier::HarmonizeFull => 1.0,
        NormalizationTier::HarmonizePreserveShading => 0.78,
        NormalizationTier::CompositeMultiSlot => 0.85,
        NormalizationTier::PreserveVerbatimSanitized if monochrome_dark_invert => 1.0,
        NormalizationTier::PreserveVerbatimSanitized => 0.0,
    };

    // If this element is a gradient, lock ALL its child <stop> elements to ONE dominant cluster!
    let child_locked_cluster = if matches!(tag, "linearGradient" | "radialGradient") {
        let stop_colors: Vec<Rgb8> = node
            .children()
            .filter(|c| c.is_element() && c.tag_name().name() == "stop")
            .filter_map(|c| c.attribute("stop-color").and_then(parse_css_rgb))
            .collect();
        harmonizer.dominant_cluster_for_colors(&stop_colors)
    } else {
        locked_gradient_cluster
    };

    let is_shape = matches!(
        tag,
        "path" | "rect" | "circle" | "ellipse" | "polygon" | "polyline" | "line"
    );

    w.start_element(tag);

    let has_explicit_stroke = node
        .attribute("stroke")
        .map(|s| !s.eq_ignore_ascii_case("none"))
        .unwrap_or(false);
    let has_explicit_fill = node.attribute("fill").is_some();
    let has_visible_fill = node
        .attribute("fill")
        .map(|f| !f.eq_ignore_ascii_case("none") && !f.eq_ignore_ascii_case("transparent"))
        .unwrap_or(true);
    let has_solid_fill = node.attribute("fill").and_then(parse_css_rgb).is_some();
    let opacity_ok = node
        .attribute("opacity")
        .or_else(|| node.attribute("fill-opacity"))
        .and_then(|v| v.parse::<f32>().ok())
        .unwrap_or(1.0)
        >= 0.75;

    let will_add_contour =
        is_shape && add_silhouette_contour && !has_explicit_stroke && has_solid_fill && opacity_ok;

    let mut wrote_stroke_width = false;
    let mut token_attr: Option<&'static str> = None;

    for attr in node.attributes() {
        let name = attr.name();
        let val = attr.value();
        if name == "xmlns" || name.starts_with("xmlns:") || name.starts_with("data-figsmith-") {
            continue;
        }
        if will_add_contour
            && matches!(
                name,
                "stroke" | "stroke-width" | "stroke-linejoin" | "stroke-linecap" | "stroke-opacity"
            )
        {
            continue;
        }
        if let Some(ns) = attr.namespace() {
            if ns == "http://www.w3.org/1999/xlink" && name == "href" {
                w.write_attribute("xlink:href", val);
                continue;
            }
        }

        match name {
            "fill" | "stop-color" if preserve_strength > 0.0 => {
                if let Some(rgb) = parse_css_rgb(val) {
                    let (mapped, tok) = if let Some(ci) = child_locked_cluster {
                        harmonizer.remap_with_cluster(rgb, ci, false, preserve_strength)
                    } else {
                        harmonizer.remap(rgb, false, preserve_strength)
                    };
                    w.write_attribute(name, &mapped.to_hex());
                    if token_attr.is_none() {
                        token_attr = Some(tok);
                    }
                } else {
                    w.write_attribute(name, val);
                }
            }
            "stroke" if preserve_strength > 0.0 => {
                if let Some(rgb) = parse_css_rgb(val) {
                    let (mapped, _) = harmonizer.remap(rgb, true, preserve_strength);
                    w.write_attribute(name, &mapped.to_hex());
                } else {
                    w.write_attribute(name, val);
                }
            }
            "stroke-width" if is_shape => {
                if let Ok(raw_sw) = val.trim_end_matches("px").parse::<f32>() {
                    let norm_sw = normalize_stroke_width_in_source_units(
                        raw_sw,
                        effective_scale,
                        tier,
                        has_visible_fill,
                    );
                    let eff_after = norm_sw * effective_scale;
                    *min_stroke_after = Some(match *min_stroke_after {
                        Some(prev) => prev.min(eff_after),
                        None => eff_after,
                    });
                    w.write_attribute("stroke-width", &format!("{norm_sw:.4}"));
                    wrote_stroke_width = true;
                } else {
                    w.write_attribute(name, val);
                }
            }
            _ => {
                w.write_attribute(name, val);
            }
        }
    }

    // Defensive: if a shape relies on SVG's implicit black fill under DarkPresentation, invert it too.
    if is_shape
        && !has_explicit_fill
        && !has_explicit_stroke
        && harmonizer.theme == StudioTheme::DarkPresentation
        && preserve_strength > 0.0
    {
        w.write_attribute("fill", &harmonizer.stroke_color.to_hex());
        if token_attr.is_none() {
            token_attr = Some("--bio-fill-primary");
        }
    }

    // If stroked shape omitted explicit stroke-width (SVG default = 1.0 in source units), normalize it!
    if is_shape && has_explicit_stroke && !wrote_stroke_width {
        let norm_sw =
            normalize_stroke_width_in_source_units(1.0, effective_scale, tier, has_visible_fill);
        let eff_after = norm_sw * effective_scale;
        *min_stroke_after = Some(match *min_stroke_after {
            Some(prev) => prev.min(eff_after),
            None => eff_after,
        });
        w.write_attribute("stroke-width", &format!("{norm_sw:.4}"));
    }

    // Add subtle crisp studio ink keyline ONLY on eligible opaque flat unstroked silhouettes (R-16!)
    if will_add_contour {
        let contour_sw = 1.20_f32 / effective_scale;
        w.write_attribute("stroke", &harmonizer.stroke_color.to_hex());
        w.write_attribute("stroke-width", &format!("{contour_sw:.4}"));
        w.write_attribute("stroke-linejoin", "round");
        w.write_attribute("stroke-linecap", "round");
        *min_stroke_after = Some(match *min_stroke_after {
            Some(prev) => prev.min(1.20),
            None => 1.20,
        });
    }

    if let Some(tok) = token_attr {
        w.write_attribute("data-bio-token", tok);
    }

    for child in node.children() {
        if child.is_element() {
            emit_rewritten_node(
                child,
                node_ctm,
                outer_scale,
                tier,
                harmonizer,
                add_silhouette_contour,
                child_locked_cluster,
                min_stroke_after,
                w,
            );
        } else if child.is_text() {
            if let Some(t) = child.text() {
                if !t.trim().is_empty() {
                    w.write_text(t);
                }
            }
        }
    }

    w.end_element();
}

/// Render an SVG string cleanly into an RGBA `Pixmap` of `(w, h)` over an optional background color.
pub fn render_svg_to_pixmap(
    svg_xml: &str,
    width: u32,
    height: u32,
    bg: Option<tiny_skia::Color>,
) -> Result<tiny_skia::Pixmap, NormalizeError> {
    let opts = sandboxed_usvg_options();
    let resolvers = sandboxed_usvg_resolvers();
    let tree = usvg::Tree::from_str(svg_xml, &opts, &resolvers)
        .map_err(|e| NormalizeError::UsvgParse(e.to_string()))?;
    let mut pixmap = tiny_skia::Pixmap::new(width, height)
        .ok_or_else(|| NormalizeError::Rewrite("failed to allocate pixmap".into()))?;
    if let Some(c) = bg {
        pixmap.fill(c);
    }
    let size = tree.size();
    let sx = width as f32 / size.width().max(1.0);
    let sy = height as f32 / size.height().max(1.0);
    let s = sx.min(sy);
    let tx = (width as f32 - size.width() * s) * 0.5;
    let ty = (height as f32 - size.height() * s) * 0.5;
    let xform = tiny_skia::Transform::from_translate(tx, ty).pre_scale(s, s);
    resvg::render(&tree, xform, &mut pixmap.as_mut());
    Ok(pixmap)
}

#[inline]
fn is_opaque_px(pixmap: &tiny_skia::Pixmap, x: u32, y: u32) -> bool {
    let w = pixmap.width();
    let idx = ((y * w + x) * 4 + 3) as usize;
    pixmap.data()[idx] >= 26
}

/// Cast a ray downward from `y = 0` at column `target_x`, falling back symmetrically to the
/// nearest opaque column so the returned pixel is guaranteed to lie on the opaque silhouette.
fn raycast_down(pixmap: &tiny_skia::Pixmap, target_x: u32) -> Option<(u32, u32)> {
    let w = pixmap.width();
    let h = pixmap.height();
    for dx in 0..w {
        let candidates = if dx == 0 {
            [Some(target_x), None]
        } else {
            [
                target_x.checked_sub(dx),
                if target_x + dx < w {
                    Some(target_x + dx)
                } else {
                    None
                },
            ]
        };
        for col in candidates.into_iter().flatten() {
            for y in 0..h {
                if is_opaque_px(pixmap, col, y) {
                    return Some((col, y));
                }
            }
        }
    }
    None
}

/// Cast a ray upward from `y = h - 1` at column `target_x`, with symmetric column fallback.
fn raycast_up(pixmap: &tiny_skia::Pixmap, target_x: u32) -> Option<(u32, u32)> {
    let w = pixmap.width();
    let h = pixmap.height();
    for dx in 0..w {
        let candidates = if dx == 0 {
            [Some(target_x), None]
        } else {
            [
                target_x.checked_sub(dx),
                if target_x + dx < w {
                    Some(target_x + dx)
                } else {
                    None
                },
            ]
        };
        for col in candidates.into_iter().flatten() {
            for y in (0..h).rev() {
                if is_opaque_px(pixmap, col, y) {
                    return Some((col, y));
                }
            }
        }
    }
    None
}

/// Cast a ray rightward from `x = 0` at row `target_y`, with symmetric row fallback.
fn raycast_right(pixmap: &tiny_skia::Pixmap, target_y: u32) -> Option<(u32, u32)> {
    let w = pixmap.width();
    let h = pixmap.height();
    for dy in 0..h {
        let candidates = if dy == 0 {
            [Some(target_y), None]
        } else {
            [
                target_y.checked_sub(dy),
                if target_y + dy < h {
                    Some(target_y + dy)
                } else {
                    None
                },
            ]
        };
        for row in candidates.into_iter().flatten() {
            for x in 0..w {
                if is_opaque_px(pixmap, x, row) {
                    return Some((x, row));
                }
            }
        }
    }
    None
}

/// Cast a ray leftward from `x = w - 1` at row `target_y`, with symmetric row fallback.
fn raycast_left(pixmap: &tiny_skia::Pixmap, target_y: u32) -> Option<(u32, u32)> {
    let w = pixmap.width();
    let h = pixmap.height();
    for dy in 0..h {
        let candidates = if dy == 0 {
            [Some(target_y), None]
        } else {
            [
                target_y.checked_sub(dy),
                if target_y + dy < h {
                    Some(target_y + dy)
                } else {
                    None
                },
            ]
        };
        for row in candidates.into_iter().flatten() {
            for x in (0..w).rev() {
                if is_opaque_px(pixmap, x, row) {
                    return Some((x, row));
                }
            }
        }
    }
    None
}

/// Find the opaque pixel on `row` closest to `target_x` (expanding symmetrically to nearby rows if empty).
fn nearest_opaque_on_row(
    pixmap: &tiny_skia::Pixmap,
    target_x: u32,
    target_y: u32,
) -> Option<(u32, u32)> {
    let w = pixmap.width();
    let h = pixmap.height();
    for dy in 0..h {
        let row_candidates = if dy == 0 {
            [Some(target_y), None]
        } else {
            [
                target_y.checked_sub(dy),
                if target_y + dy < h {
                    Some(target_y + dy)
                } else {
                    None
                },
            ]
        };
        for row in row_candidates.into_iter().flatten() {
            for dx in 0..w {
                if let Some(lx) = target_x.checked_sub(dx) {
                    if is_opaque_px(pixmap, lx, row) {
                        return Some((lx, row));
                    }
                }
                if dx > 0 && target_x + dx < w && is_opaque_px(pixmap, target_x + dx, row) {
                    return Some((target_x + dx, row));
                }
            }
        }
    }
    None
}

/// Project cardinal N/S/E/W (and optional transmembrane `extracellular`/`membrane_mid`/`intracellular`)
/// snap ports directly onto actual rendered opaque silhouette pixels in canonical viewBox coordinates.
pub fn raycast_anchor_ports_from_pixmap(
    pixmap: &tiny_skia::Pixmap,
    vb_w: f32,
    vb_h: f32,
    include_transmembrane: bool,
) -> Vec<AnchorPort> {
    let w = pixmap.width();
    let h = pixmap.height();
    let mut min_x = w;
    let mut max_x = 0u32;
    let mut min_y = h;
    let mut max_y = 0u32;
    let mut found = false;

    for y in 0..h {
        for x in 0..w {
            if is_opaque_px(pixmap, x, y) {
                found = true;
                min_x = min_x.min(x);
                max_x = max_x.max(x);
                min_y = min_y.min(y);
                max_y = max_y.max(y);
            }
        }
    }
    if !found {
        return Vec::new();
    }

    let cx_i = (min_x + max_x) / 2;
    let cy_i = (min_y + max_y) / 2;
    let sx = vb_w / w.max(1) as f32;
    let sy = vb_h / h.max(1) as f32;
    let to_port = |name: &str, (px, py): (u32, u32)| AnchorPort {
        name: name.to_string(),
        x: (px as f32 + 0.5) * sx,
        y: (py as f32 + 0.5) * sy,
    };

    let mut ports = Vec::with_capacity(if include_transmembrane { 7 } else { 4 });
    if let Some(hit) = raycast_down(pixmap, cx_i) {
        ports.push(to_port("north", hit));
    }
    if let Some(hit) = raycast_up(pixmap, cx_i) {
        ports.push(to_port("south", hit));
    }
    if let Some(hit) = raycast_right(pixmap, cy_i) {
        ports.push(to_port("west", hit));
    }
    if let Some(hit) = raycast_left(pixmap, cy_i) {
        ports.push(to_port("east", hit));
    }

    if include_transmembrane {
        // Extracellular face: topmost opaque boundary closest to horizontal center
        if let Some(hit) = nearest_opaque_on_row(pixmap, cx_i, min_y) {
            ports.push(to_port("extracellular", hit));
        }
        // Transmembrane midpoint: opaque silhouette pixel at vertical midline closest to center
        if let Some(hit) = nearest_opaque_on_row(pixmap, cx_i, cy_i) {
            ports.push(to_port("membrane_mid", hit));
        }
        // Intracellular / cytoplasmic face: bottommost opaque boundary closest to horizontal center
        if let Some(hit) = nearest_opaque_on_row(pixmap, cx_i, max_y) {
            ports.push(to_port("intracellular", hit));
        }
    }

    ports
}

/// Render an SVG at its canonical viewBox dimensions and raycast smart anchor ports onto opaque pixels.
pub fn raycast_anchor_ports(
    svg_xml: &str,
    vb_w: f32,
    vb_h: f32,
    include_transmembrane: bool,
) -> Result<Vec<AnchorPort>, NormalizeError> {
    let w = (vb_w.round() as u32).clamp(32, 512);
    let h = (vb_h.round() as u32).clamp(32, 512);
    let pixmap = render_svg_to_pixmap(svg_xml, w, h, None)?;
    Ok(raycast_anchor_ports_from_pixmap(
        &pixmap,
        vb_w,
        vb_h,
        include_transmembrane,
    ))
}

/// Compute `(silhouette_iou, before_recall, light_ink_fraction, dark_ink_fraction, anchor_ports)`.
fn evaluate_raster_qa(
    verbatim_svg: &str,
    normalized_svg: &str,
    vb_w: f32,
    vb_h: f32,
    include_transmembrane: bool,
) -> Result<(f32, f32, f32, f32, Vec<AnchorPort>), NormalizeError> {
    let rw = (vb_w.round() as u32).clamp(64, 256);
    let rh = (vb_h.round() as u32).clamp(64, 256);
    let before = render_svg_to_pixmap(verbatim_svg, rw, rh, None)?;
    let after = render_svg_to_pixmap(normalized_svg, rw, rh, None)?;

    let mut inter = 0u64;
    let mut union = 0u64;
    let mut before_cnt = 0u64;

    let mut light_diff_pixels = 0u64;
    let mut dark_diff_pixels = 0u64;
    let total_pixels = (rw * rh) as f32;

    let b_data = before.data();
    let a_data = after.data();

    for y in 0..rh {
        for x in 0..rw {
            let idx = ((y * rw + x) * 4) as usize;
            let ba = b_data[idx + 3] >= 26;
            let aa = a_data[idx + 3] >= 26;
            if ba {
                before_cnt += 1;
            }
            if ba && aa {
                inter += 1;
            }
            if ba || aa {
                union += 1;
            }
            if aa {
                // Premultiplied RGB over white (255,255,255) and dark (17,24,39)
                let alpha = a_data[idx + 3] as f32 / 255.0;
                let r = a_data[idx] as f32;
                let g = a_data[idx + 1] as f32;
                let b = a_data[idx + 2] as f32;

                let rl = r + 255.0 * (1.0 - alpha);
                let gl = g + 255.0 * (1.0 - alpha);
                let bl = b + 255.0 * (1.0 - alpha);
                if (255.0 - rl).abs() + (255.0 - gl).abs() + (255.0 - bl).abs() > 45.0 {
                    light_diff_pixels += 1;
                }

                let rd = r + 17.0 * (1.0 - alpha);
                let gd = g + 24.0 * (1.0 - alpha);
                let bd = b + 39.0 * (1.0 - alpha);
                if (17.0 - rd).abs() + (24.0 - gd).abs() + (39.0 - bd).abs() > 45.0 {
                    dark_diff_pixels += 1;
                }
            }
        }
    }

    let iou = if union == 0 {
        0.0
    } else {
        inter as f32 / union as f32
    };
    let before_recall = if before_cnt == 0 {
        0.0
    } else {
        inter as f32 / before_cnt as f32
    };

    let ports = raycast_anchor_ports_from_pixmap(&after, vb_w, vb_h, include_transmembrane);

    Ok((
        iou,
        before_recall,
        light_diff_pixels as f32 / total_pixels,
        dark_diff_pixels as f32 / total_pixels,
        ports,
    ))
}

/// Full end-to-end FigSmith icon pipeline:
/// Legal Gate -> Security Firewall -> Tight `usvg` Canonicalization -> 4-Tier Oklab Normalizer -> Raster Kill Switch.
pub fn process_icon(
    raw_svg: &str,
    meta: &IconInputMeta,
    opts: &NormalizeOptions,
) -> Result<NormalizedIcon, NormalizeError> {
    // 1. Fail-closed SPDX & Trademark Firewall (R-17)
    let spdx = parse_allowed_spdx(&meta.raw_license)?;
    validate_source_license_invariants(&meta.source, meta.collection.as_deref(), spdx)?;
    check_trademark_firewall(&meta.id, &meta.title, &meta.author)?;

    let sha256_raw = sha256_hex(raw_svg.as_bytes());

    // 2. Untrusted SVG Security Firewall (R-16: DTD, <script>, <use> bomb, embedded rasters)
    let prepass = sanitize_and_validate(raw_svg, &opts.firewall)?;

    // 2b. Idempotency guard (`FATAL-4`): if the sanitized SVG is already a canonical v1 output
    // for the exact same (theme, canvas, semantic-preservation, natural-hue) parameters, return
    // it unchanged so `process_icon(process_icon(x))` preserves `sha256_norm`, rendered stroke
    // widths, and silhouette IoU = 1.0 with zero drift or double-wrapping.
    let expected_canvas = canvas_spec(opts);
    let expected_theme = theme_slug(opts.theme);
    if let Ok(pre_doc) = roxmltree::Document::parse(&prepass.clean_xml) {
        let pre_root = pre_doc.root_element();
        if let Some(g_root) = pre_root
            .children()
            .find(|c| c.is_element() && c.tag_name().name() == "g" && c.attribute("id") == Some("figsmith-root"))
        {
            if g_root.attribute("data-figsmith-normalized") == Some("v1")
                && g_root.attribute("data-figsmith-theme") == Some(expected_theme)
                && g_root.attribute("data-figsmith-canvas") == Some(expected_canvas.as_str())
                && g_root.attribute("data-figsmith-semantic")
                    == Some(if meta.preserve_semantic_colors { "1" } else { "0" })
            {
                let stamped_natural = g_root.attribute("data-figsmith-natural-hue") == Some("1");
                let natural_matches = match meta.preserve_natural_hue {
                    Some(v) => v == stamped_natural,
                    None => true,
                };
                if natural_matches {
                    if let (Some(stamped_tier), Some(vb_attr)) = (
                        g_root.attribute("data-figsmith-tier").and_then(parse_tier_slug),
                        pre_root.attribute("viewBox"),
                    ) {
                        let vb_nums: Vec<f32> = vb_attr
                            .split(|c: char| c == ',' || c.is_ascii_whitespace())
                            .filter(|s| !s.is_empty())
                            .filter_map(|s| s.parse::<f32>().ok())
                            .collect();
                        if vb_nums.len() == 4 && vb_nums[2] > 0.0 && vb_nums[3] > 0.0 {
                            let usvg_opts = sandboxed_usvg_options();
                            let resolvers = sandboxed_usvg_resolvers();
                            let tree = usvg::Tree::from_str(&prepass.clean_xml, &usvg_opts, &resolvers)
                                .map_err(|e| NormalizeError::UsvgParse(e.to_string()))?;
                            if compute_tight_tree_bounds(&tree).is_some() {
                                let vb_w = vb_nums[2];
                                let vb_h = vb_nums[3];
                                let inv = inspect_svg_inventory(&prepass.clean_xml, 1.0)?;
                                let probe_harm = PaletteHarmonizer::fit(&inv.colors, 6, opts.theme);
                                let distinct_hues = probe_harm.clusters.len();
                                let include_transmembrane = is_transmembrane_icon(meta);
                                let (iou, before_recall, light_ink, dark_ink, ports) =
                                    evaluate_raster_qa(
                                        &prepass.clean_xml,
                                        &prepass.clean_xml,
                                        vb_w,
                                        vb_h,
                                        include_transmembrane,
                                    )?;
                                let used_contour =
                                    g_root.attribute("data-figsmith-contour") == Some("1");
                                let normalization_mode =
                                    if stamped_tier == NormalizationTier::PreserveVerbatimSanitized
                                    {
                                        NormalizationMode::VerbatimIdentity
                                    } else {
                                        NormalizationMode::Restyled
                                    };
                                let restyled = normalization_mode == NormalizationMode::Restyled;
                                let normalized_svg = prepass.clean_xml.clone();
                                let sha256_norm = sha256_hex(normalized_svg.as_bytes());
                                let mut modifications_history = meta.prior_modifications.clone();
                                modifications_history.push(format!(
                                    "FigSmith v1.0: idempotent canonical pass ({}x{} viewBox, tier={:?}, theme={:?}, preserve_natural_hue={})",
                                    vb_w, vb_h, stamped_tier, opts.theme, stamped_natural
                                ));
                                return Ok(NormalizedIcon {
                                    id: meta.id.clone(),
                                    title: meta.title.clone(),
                                    source: meta.source.clone(),
                                    source_url: meta.source_url.clone(),
                                    author: meta.author.clone(),
                                    spdx,
                                    zero_attribution_eligible: spdx.zero_attribution_eligible(),
                                    cc_by_3_strict_warning: spdx
                                        .requires_strict_cc_by_3_warning(),
                                    category: meta.category.clone(),
                                    preserve_natural_hue: stamped_natural,
                                    viewbox_width: vb_w,
                                    viewbox_height: vb_h,
                                    tier: stamped_tier,
                                    sha256_raw,
                                    sha256_norm,
                                    modifications_history,
                                    anchor_ports: ports,
                                    qa: QaMetrics {
                                        path_count: inv.path_count,
                                        gradient_count: inv.gradient_count,
                                        distinct_hue_clusters: distinct_hues,
                                        silhouette_iou: iou,
                                        attempted_silhouette_iou: restyled.then_some(iou),
                                        before_recall,
                                        attempted_before_recall: restyled.then_some(before_recall),
                                        fallback_used: !restyled,
                                        normalization_mode,
                                        light_ink_fraction: light_ink,
                                        dark_ink_fraction: dark_ink,
                                        stroke_min_before_px: inv.min_stroke_scaled,
                                        stroke_min_after_px: inv.min_stroke_scaled,
                                        added_contour_keyline: used_contour,
                                        kill_switch_triggered: false,
                                        kill_switch_reason: None,
                                        raw_bytes: raw_svg.len(),
                                        normalized_bytes: normalized_svg.len(),
                                    },
                                    verbatim_svg: prepass.clean_xml,
                                    normalized_svg,
                                });
                            }
                        }
                    }
                }
            }
        }
    }

    // 3. Sandboxed `usvg 0.51.0` parse & exact tight path bounding box (never trust upstream viewBox!)
    let usvg_opts = sandboxed_usvg_options();
    let resolvers = sandboxed_usvg_resolvers();
    let tree = usvg::Tree::from_str(&prepass.clean_xml, &usvg_opts, &resolvers)
        .map_err(|e| NormalizeError::UsvgParse(e.to_string()))?;
    let (bx, by, bw, bh) =
        compute_tight_tree_bounds(&tree).ok_or(NormalizeError::EmptyGeometry)?;
    let (vb_w, vb_h, scale, tx, ty) = compute_canonical_viewport(bx, by, bw, bh, opts);

    // Emit clean, ID-namespaced intermediate SVG via `usvg` writer (resolves CSS, transforms, <use>, colliding IDs!)
    let id_prefix = format!("fs_{}_", &sha256_raw[..8]);
    let flattened_svg = tree.to_string(&usvg::WriteOptions {
        id_prefix: Some(id_prefix),
        ..Default::default()
    });

    // 4. Inspect structural inventory, auto-detect natural-hue protection, & fit Oklab clusters
    let inv = inspect_svg_inventory(&flattened_svg, scale)?;
    let preserve_natural_hue = detect_preserve_natural_hue(meta, &inv.colors);
    let is_stroke_only_art = inv.filled_path_count == 0 && inv.stroked_path_count > 0;
    let include_transmembrane = is_transmembrane_icon(meta);

    let probe_harm = PaletteHarmonizer::fit(&inv.colors, 6, opts.theme);
    let distinct_hues = probe_harm.clusters.len();
    let mut tier = classify_tier(&inv, distinct_hues, meta);

    let max_k = match tier {
        NormalizationTier::HarmonizeFull | NormalizationTier::HarmonizePreserveShading => 3,
        NormalizationTier::CompositeMultiSlot => 6,
        NormalizationTier::PreserveVerbatimSanitized => 0,
    };
    let harmonizer = PaletteHarmonizer::fit_with_options(
        &inv.colors,
        max_k,
        opts.theme,
        preserve_natural_hue,
        is_stroke_only_art,
    );

    // Always emit a sanitized verbatim canonical SVG (enables non-destructive "Original Artist" toggle + QA baseline)
    let noop_harm = PaletteHarmonizer::fit(&[], 0, StudioTheme::OriginalArtist);
    let (verbatim_svg, _) = rewrite_canonical_svg(
        &flattened_svg,
        vb_w,
        vb_h,
        scale,
        tx,
        ty,
        NormalizationTier::PreserveVerbatimSanitized,
        &noop_harm,
        false,
        None,
    )?;

    // Eligibility gate for crisp studio contour keyline (R-16: ONLY opaque, flat, unstroked, low-path icons!)
    // Also skip artificial keyline on monochrome silhouettes in DarkPresentation so pure silhouettes invert cleanly.
    let add_contour = tier == NormalizationTier::HarmonizeFull
        && inv.stroked_path_count == 0
        && inv.gradient_count == 0
        && inv.translucent_path_count == 0
        && inv.path_count <= 24
        && !(opts.theme == StudioTheme::DarkPresentation && distinct_hues == 0);

    let norm_stamp = NormalizationStamp {
        theme: expected_theme,
        tier: tier_slug(tier),
        canvas: expected_canvas.clone(),
        contour: add_contour,
        semantic: meta.preserve_semantic_colors,
        natural_hue: preserve_natural_hue,
    };
    let (mut normalized_svg, mut stroke_min_after) = rewrite_canonical_svg(
        &flattened_svg,
        vb_w,
        vb_h,
        scale,
        tx,
        ty,
        tier,
        &harmonizer,
        add_contour,
        Some(&norm_stamp),
    )?;

    let initial_tier = tier;
    let restyling_attempted = initial_tier != NormalizationTier::PreserveVerbatimSanitized;

    // 5. Automated Before-vs-After Raster QA & Kill Switch (R-16)
    let (mut iou, mut before_recall, mut light_ink, mut dark_ink, mut ports) = evaluate_raster_qa(
        &verbatim_svg,
        &normalized_svg,
        vb_w,
        vb_h,
        include_transmembrane,
    )?;
    let attempted_silhouette_iou = restyling_attempted.then_some(iou);
    let attempted_before_recall = restyling_attempted.then_some(before_recall);

    let mut kill_switch_triggered = false;
    let mut kill_switch_reason = None;
    let mut used_contour = add_contour;

    // Trigger Kill Switch if original geometry was lost/clipped (before_recall < 0.96),
    // or if stroke-free geometry unexpectedly drifted (iou < min_silhouette_iou), or icon vanished.
    let stroke_lifted = inv.min_stroke_scaled.map(|s| s < 0.95).unwrap_or(false) || add_contour;
    let effective_iou_floor = if stroke_lifted {
        0.55
    } else {
        opts.min_silhouette_iou
    };

    if before_recall < 0.96 || iou < effective_iou_floor || (light_ink < 0.01 && dark_ink < 0.01) {
        kill_switch_triggered = true;
        kill_switch_reason = Some(format!(
            "before_recall={before_recall:.3} iou={iou:.3} light_ink={light_ink:.3} dark_ink={dark_ink:.3} -> fallback PreserveVerbatimSanitized"
        ));
        tier = NormalizationTier::PreserveVerbatimSanitized;
        let fallback_stamp = NormalizationStamp {
            theme: expected_theme,
            tier: tier_slug(tier),
            canvas: expected_canvas,
            contour: false,
            semantic: meta.preserve_semantic_colors,
            natural_hue: preserve_natural_hue,
        };
        let (fallback_svg, _) = rewrite_canonical_svg(
            &flattened_svg,
            vb_w,
            vb_h,
            scale,
            tx,
            ty,
            NormalizationTier::PreserveVerbatimSanitized,
            &noop_harm,
            false,
            Some(&fallback_stamp),
        )?;
        normalized_svg = fallback_svg;
        stroke_min_after = inv.min_stroke_scaled;
        used_contour = false;
        let qa2 = evaluate_raster_qa(
            &verbatim_svg,
            &normalized_svg,
            vb_w,
            vb_h,
            include_transmembrane,
        )?;
        iou = qa2.0;
        before_recall = qa2.1;
        light_ink = qa2.2;
        dark_ink = qa2.3;
        ports = qa2.4;
    }

    let normalization_mode = if kill_switch_triggered {
        NormalizationMode::KillSwitchFallback
    } else if !restyling_attempted {
        NormalizationMode::VerbatimIdentity
    } else {
        NormalizationMode::Restyled
    };
    let fallback_used = normalization_mode != NormalizationMode::Restyled;

    let sha256_norm = sha256_hex(normalized_svg.as_bytes());
    let mut modifications_history = meta.prior_modifications.clone();
    modifications_history.push(format!(
        "FigSmith v1.0: stripped {}B metadata, canonicalized to {}x{} tight viewBox, tier={:?}, theme={:?}, preserve_natural_hue={}",
        prepass.stripped_bytes, vb_w, vb_h, tier, opts.theme, preserve_natural_hue
    ));

    Ok(NormalizedIcon {
        id: meta.id.clone(),
        title: meta.title.clone(),
        source: meta.source.clone(),
        source_url: meta.source_url.clone(),
        author: meta.author.clone(),
        spdx,
        zero_attribution_eligible: spdx.zero_attribution_eligible(),
        cc_by_3_strict_warning: spdx.requires_strict_cc_by_3_warning(),
        category: meta.category.clone(),
        preserve_natural_hue,
        viewbox_width: vb_w,
        viewbox_height: vb_h,
        tier,
        sha256_raw,
        sha256_norm,
        modifications_history,
        anchor_ports: ports,
        qa: QaMetrics {
            path_count: inv.path_count,
            gradient_count: inv.gradient_count,
            distinct_hue_clusters: distinct_hues,
            silhouette_iou: iou,
            attempted_silhouette_iou,
            before_recall,
            attempted_before_recall,
            fallback_used,
            normalization_mode,
            light_ink_fraction: light_ink,
            dark_ink_fraction: dark_ink,
            stroke_min_before_px: inv.min_stroke_scaled,
            stroke_min_after_px: stroke_min_after,
            added_contour_keyline: used_contour,
            kill_switch_triggered,
            kill_switch_reason,
            raw_bytes: raw_svg.len(),
            normalized_bytes: normalized_svg.len(),
        },
        verbatim_svg,
        normalized_svg,
    })
}

#[cfg(test)]
mod p1a_normalizer_tests {
    use super::*;

    fn mk_meta(id: &str, preserve_semantic: bool) -> IconInputMeta {
        IconInputMeta {
            id: id.into(),
            title: "Cell".into(),
            source: "bioicons".into(),
            source_url: "https://example.org/cell.svg".into(),
            author: "Test Author".into(),
            raw_license: "CC0-1.0".into(),
            collection: None,
            category: "cell_biology".into(),
            prior_modifications: vec!["Ingested verbatim".into()],
            preserve_semantic_colors: preserve_semantic,
            preserve_natural_hue: Some(false),
        }
    }

    #[test]
    fn separates_attempted_restyling_iou_from_identity_fallbacks() {
        let flat_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
            <rect x="10" y="10" width="80" height="80" rx="8" fill="#E63946"/>
        </svg>"##;

        // 1. Active restyling -> Restyled mode, fallback_used=false, attempted IoU recorded.
        let out_restyle =
            process_icon(flat_svg, &mk_meta("restyle_cell", false), &NormalizeOptions::default())
                .unwrap();
        assert_eq!(out_restyle.qa.normalization_mode, NormalizationMode::Restyled);
        assert!(!out_restyle.qa.fallback_used);
        assert!(!out_restyle.qa.kill_switch_triggered);
        assert_eq!(
            out_restyle.qa.attempted_silhouette_iou,
            Some(out_restyle.qa.silhouette_iou)
        );
        assert!(out_restyle.qa.before_recall >= 0.96);

        // 2. Up-front PreserveVerbatimSanitized -> VerbatimIdentity mode, fallback_used=true,
        //    attempted_silhouette_iou=None (never mixed with active restyle stats).
        let out_verbatim =
            process_icon(flat_svg, &mk_meta("semantic_cpk", true), &NormalizeOptions::default())
                .unwrap();
        assert_eq!(
            out_verbatim.qa.normalization_mode,
            NormalizationMode::VerbatimIdentity
        );
        assert!(out_verbatim.qa.fallback_used);
        assert!(!out_verbatim.qa.kill_switch_triggered);
        assert_eq!(out_verbatim.qa.attempted_silhouette_iou, None);
        assert_eq!(out_verbatim.qa.attempted_before_recall, None);
        assert!((out_verbatim.qa.silhouette_iou - 1.0).abs() < 1e-6);

        // 3. Kill-switch fallback -> KillSwitchFallback mode, fallback_used=true,
        //    final silhouette_iou=1.0 (verbatim), while attempted_silhouette_iou retains pre-fallback IoU!
        //    A stroked shape (no contour keyline, stroke_lifted=false since stroke >= 0.95 px)
        //    with min_silhouette_iou > 1.0 forces the kill switch deterministically.
        let stroked_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
            <rect x="10" y="10" width="80" height="80" fill="#E63946" stroke="#1D3557" stroke-width="4"/>
        </svg>"##;
        let strict_opts = NormalizeOptions {
            min_silhouette_iou: 1.01,
            ..NormalizeOptions::default()
        };
        let out_ks =
            process_icon(stroked_svg, &mk_meta("ks_cell", false), &strict_opts).unwrap();
        assert!(out_ks.qa.kill_switch_triggered);
        assert_eq!(
            out_ks.qa.normalization_mode,
            NormalizationMode::KillSwitchFallback
        );
        assert!(out_ks.qa.fallback_used);
        assert!((out_ks.qa.silhouette_iou - 1.0).abs() < 1e-6);
        let attempted = out_ks
            .qa
            .attempted_silhouette_iou
            .expect("attempted IoU must be preserved on kill-switch fallback");
        assert!(
            attempted <= 1.0 && attempted > 0.0,
            "unexpected attempted IoU: {attempted}"
        );
    }
}
