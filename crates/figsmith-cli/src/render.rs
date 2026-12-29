//! Scene → SVG lowering (one display list for SVG, PDF, PNG, TIFF and both previews) and the
//! encoded-output pipeline over `figsmith-export` / `figsmith-pdf`.
//!
//! Every leaf is emitted with its resolved world affine (`geom.world`) so derived connectors
//! and scale bars share one coordinate system. Groups only carry opacity and panel clipping.
//! Paints are resolved to opaque `#RRGGBB` (no `var()` reaches the exporter). Parametric
//! membranes and DNA are evaluated by `figsmith-bio` through the §1 pixel-space adapter.

use std::collections::{BTreeMap, BTreeSet};
use std::f64::consts::{FRAC_PI_2, PI};
use std::fmt::Write as _;

use base64::Engine as _;
use figsmith_bio::membrane::{build_bilayer, DockInterval, MembraneParams};
use figsmith_bio::microplate::{row_label, PlateFormat, PLATE_HEIGHT_MM, PLATE_WIDTH_MM};
use figsmith_bio::nucleic::{build_bdna, DnaParams};
use figsmith_bio::{BioTheme, Rgb};
use figsmith_core::appearance::{
    bezpath_to_segs, crop_placement, panel_clip, rich_fill, segs_to_bezpath, zoom_marks,
};
use figsmith_core::auditor::{EncodedOutput, Report, Target, TargetFormat};
use figsmith_core::bio_typeset::sub_sup_metrics;
use figsmith_core::color::{hex_to_linear, linear_to_srgb, oklab_lerp_hex, simulate_linear, CvdMode};
use figsmith_core::editorial_shaders::{
    ambient_contact_shadow, bridson_blue_noise_stipple, bridson_blue_noise_stipple_in_ellipse,
    directional_rim_bevel, directional_rim_bevel_ellipse, directional_rim_bevel_for_outline,
    DEFAULT_LIGHT_ANGLE_DEG,
};
use figsmith_core::outline::{
    line, map, node_outline, rounded_rect, shape_segs, svg_d, vector_path_segs, Seg,
};
use figsmith_core::schema::{
    Baseline, BoxMm, ConnectorKind, Corner, ExtraStroke, FigSmithDocV1, FillGradient, FillPattern,
    GroupNode, HexColor, Id, LabwareKind, LinkedPanelNode, MicroplateColorEncoding, Mime, Paint,
    PaletteId, PathAnchor, PathLineCap, PathLineJoin, Preset, SceneNode, ShapeKind, Spine,
    StrokeDash, StrokeMarker, TextAlign, TextNode, Theme, WellStatus, MM_PER_PT,
};
use figsmith_core::spatial::{scale_bar_local_box, Affine, SceneGeometry};
use figsmith_core::typeset::{explicit_lines, path_runs, LineRun};
use figsmith_core::{Failure, FailureCode};
use figsmith_export::{
    ArtboardMm, EpsColorSpace, EpsOptions, Exporter, GcrParams, IllustratorSvgOptions, PptxOptions,
    RasterOptions, RasterTarget, SvgExportOptions,
};
use figsmith_pdf::{AttributionEntry, PdfMetadata, PdfOptions};

use crate::catalog::Catalog;
use crate::fonts::{font_bundle, ShapedMetrics};
use crate::workspace::{CacheRead, Workspace};

/// §1 membrane adapter constant: pixels per millimetre.
pub const PX_PER_MM: f64 = 96.0 / 25.4;

/// Proof overlays (never exported).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Overlay {
    None,
    Bounds,
    AuditHighlights,
    Grid,
}

/// Lowered scene plus the nodes whose bytes were unavailable.
#[derive(Debug, Clone)]
pub struct Lowered {
    pub svg: String,
    pub unavailable: Vec<Id>,
    pub quarantined: Vec<Id>,
}

/// Inputs to the lowering besides the document.
pub struct RenderInputs<'a> {
    pub catalog: Option<&'a Catalog>,
    pub workspace: Option<&'a Workspace>,
    pub overlay: Overlay,
    pub report: Option<&'a Report>,
}

fn n(v: f64) -> String {
    if !v.is_finite() {
        return "0".into();
    }
    figsmith_bio::svg_emit::fmt_num(v)
}

fn esc(s: &str) -> String {
    figsmith_bio::svg_emit::xml_escape(s)
}

fn matrix(t: &Affine) -> String {
    format!(
        "matrix({} {} {} {} {} {})",
        fmt6(t.a),
        fmt6(t.b),
        fmt6(t.c),
        fmt6(t.d),
        fmt6(t.e),
        fmt6(t.f)
    )
}

fn fmt6(v: f64) -> String {
    if !v.is_finite() {
        return "0".into();
    }
    let s = format!("{:.6}", if v.abs() < 1e-12 { 0.0 } else { v });
    let s = s.trim_end_matches('0').trim_end_matches('.').to_owned();
    if s == "-0" || s.is_empty() {
        "0".into()
    } else {
        s
    }
}

fn editorial_slots() -> ([String; 6], String) {
    let t = PaletteId::Editorial.theme();
    (
        t.slots.clone().map(|h| h.as_str().to_ascii_lowercase()),
        t.stroke.as_str().to_ascii_lowercase(),
    )
}

/// True when the document targets a dark presentation surface (either `DarkPresentation`
/// palette or a dark artboard background with WCAG luminance < 0.2).
fn is_dark_surface(doc: &FigSmithDocV1) -> bool {
    if doc.theme.palette_id == PaletteId::DarkPresentation {
        return true;
    }
    rgb_of(&doc.artboard.background_hex.effective_hex(doc.theme.palette_id)).luminance() < 0.2
}

/// Perceptual light-to-dark remapping for FigSmith's 6 Editorial Flat / Chemistry palettes
/// (`fs_ed_*`, `fs_ed_chm_*`), lifting dark structural inks (`#2B4663`, `#24534C`, `#783526`,
/// `#73531D`, `#47355B`, `#334155`) to luminous dark-surface inks and converting bright
/// pastel ring/body tints into deep dark-surface fills.
const EDITORIAL_DARK_REMAP: &[(&str, &str)] = &[
    // slate_blue (carbon skeletons, primary axes, structural contours)
    ("#2b4663", "#DCE8F8"),
    ("#3f648c", "#7DD3FC"),
    ("#5b84b1", "#60A5FA"),
    ("#dce7f3", "#172538"),
    // sage_teal (N / F heteroatoms, membranes, bio accents)
    ("#24534c", "#5EEAD4"),
    ("#36766d", "#2DD4BF"),
    ("#4e9a8f", "#34D399"),
    ("#d6ece8", "#122D2B"),
    // terracotta (O / carbonyls, inhibitors, alerts)
    ("#783526", "#FDA4AF"),
    ("#a14d3a", "#F87171"),
    ("#c86d58", "#FB923C"),
    ("#f3ddd7", "#311B1E"),
    // muted_ochre (P / S / Cl, energy highlights)
    ("#73531d", "#FDE68A"),
    ("#9e742b", "#FBBF24"),
    ("#c99a49", "#F59E0B"),
    ("#f4ead2", "#2E2414"),
    // dusty_plum (Mg / aromatic cores, spectroscopy)
    ("#47355b", "#DDD6FE"),
    ("#634c7c", "#C4B5FD"),
    ("#846b9e", "#A78BFA"),
    ("#e6dfee", "#241C38"),
    // lab_graphite (neutral scaffolds, bilayer tails)
    ("#334155", "#CBD5E1"),
    ("#64748b", "#94A3B8"),
    ("#94a3b8", "#64748B"),
    ("#e2e8f0", "#1E293B"),
    // tissue backdrops
    ("#efe8df", "#262320"),
    ("#d6c8b8", "#3F3830"),
];

/// Recolor a catalog icon normalized to the Editorial theme into the document theme and apply
/// per-icon slot overrides. Verbatim-tier icons are never recolored (protected paints).
fn recolor_icon(svg: &str, doc: &FigSmithDocV1, overrides: &BTreeMap<String, String>, verbatim: bool) -> String {
    let (slots, stroke) = editorial_slots();
    let mut map: Vec<(String, String)> = Vec::new();
    for (i, from) in slots.iter().enumerate() {
        let key = format!("slot{}", i + 1);
        let to = overrides
            .get(&key)
            .cloned()
            .or_else(|| (!verbatim).then(|| doc.theme.slots[i].as_str().to_owned()));
        if let Some(to) = to {
            map.push((from.clone(), to));
        }
    }
    let to = overrides
        .get("stroke")
        .cloned()
        .or_else(|| (!verbatim).then(|| doc.theme.stroke.as_str().to_owned()));
    if let Some(to) = to {
        map.push((stroke, to));
    }
    if !verbatim && is_dark_surface(doc) {
        for &(from, to) in EDITORIAL_DARK_REMAP {
            if !map.iter().any(|(k, _)| k == from) {
                map.push((from.to_owned(), to.to_owned()));
            }
        }
    }
    let mut out = String::with_capacity(svg.len());
    let lower = svg.to_ascii_lowercase();
    let bytes = svg.as_bytes();
    let mut i = 0;
    'outer: while i < bytes.len() {
        if bytes[i] == b'#' {
            for (from, to) in &map {
                if lower[i..].starts_with(from.as_str())
                    && !lower[i + from.len()..]
                        .chars()
                        .next()
                        .is_some_and(|c| c.is_ascii_hexdigit())
                {
                    out.push_str(to);
                    i += from.len();
                    continue 'outer;
                }
            }
        }
        let ch = svg[i..].chars().next().expect("char boundary");
        out.push(ch);
        i += ch.len_utf8();
    }
    out
}

/// Optional 0–25% chroma-only Oklab tint for catalog icon artwork (`IconNode.tint_hex` / `tint_amount`).
/// Preserves lightness, white highlights (`L > 0.96`), and dark ink outlines (`L < 0.22`), matching
/// Web Studio (`apps/web/src/render/displayList.ts::tintSvg`).
fn tint_icon_svg(svg: &str, tint_hex: &str, amount: f64) -> String {
    use figsmith_core::figsmith_svg::color_oklab::{oklab_to_rgb, rgb_to_oklab, Oklab, Rgb8};

    let amt = amount.clamp(0.0, 0.25);
    if amt <= 1e-4 {
        return svg.to_owned();
    }
    let Some(tint_c) = HexColor::new(tint_hex.to_ascii_uppercase()).ok() else {
        return svg.to_owned();
    };
    let [tr, tg, tb] = tint_c.rgb8();
    let tint_lab = rgb_to_oklab(Rgb8::new(tr, tg, tb));

    let blend_hex = |raw: &str| -> Option<String> {
        let b = raw.as_bytes();
        let hex6 = if b.len() == 7 && b[0] == b'#' && b[1..].iter().all(|c| c.is_ascii_hexdigit()) {
            raw.to_ascii_uppercase()
        } else if b.len() == 4 && b[0] == b'#' && b[1..].iter().all(|c| c.is_ascii_hexdigit()) {
            format!(
                "#{}{}{}{}{}{}",
                b[1] as char, b[1] as char, b[2] as char, b[2] as char, b[3] as char, b[3] as char
            )
            .to_ascii_uppercase()
        } else {
            return None;
        };
        let orig = HexColor::new(hex6).ok()?;
        let [r, g, bl] = orig.rgb8();
        let lab = rgb_to_oklab(Rgb8::new(r, g, bl));
        if lab.l > 0.96 || lab.l < 0.22 {
            return None;
        }
        let mixed = Oklab {
            l: lab.l,
            a: lab.a * (1.0 - amt) + tint_lab.a * amt,
            b: lab.b * (1.0 - amt) + tint_lab.b * amt,
        };
        Some(oklab_to_rgb(mixed).to_hex())
    };

    // Rewrite hex colors inside `fill`, `stop-color`, `stroke` attributes without touching `<text>`.
    let mut out = String::with_capacity(svg.len());
    let bytes = svg.as_bytes();
    let mut i = 0usize;
    let mut in_tag = false;
    while i < bytes.len() {
        if bytes[i] == b'<' {
            in_tag = true;
            out.push('<');
            i += 1;
            continue;
        }
        if bytes[i] == b'>' {
            in_tag = false;
            out.push('>');
            i += 1;
            continue;
        }
        if in_tag && bytes[i] == b'#' {
            let mut end = i + 1;
            while end < bytes.len() && bytes[end].is_ascii_hexdigit() {
                end += 1;
            }
            let raw = &svg[i..end];
            if (raw.len() == 7 || raw.len() == 4)
                && !matches!(bytes.get(end), Some(c) if c.is_ascii_alphanumeric() || *c == b'_')
            {
                if let Some(replaced) = blend_hex(raw) {
                    out.push_str(&replaced);
                    i = end;
                    continue;
                }
            }
        }
        let ch = svg[i..].chars().next().expect("char boundary");
        out.push(ch);
        i += ch.len_utf8();
    }
    out
}

/// Scope CSS rules inside a `<style>` block to `#<scope_id>` so panel styles never leak
/// globally into sibling panels (`P0-FS-1`), while also prefixing internal `#id` selectors.
fn scope_css_block(css: &str, scope_id: &str, id_prefix: &str) -> String {
    fn prefix_id_refs(selector: &str, id_prefix: &str) -> String {
        if id_prefix.is_empty() || !selector.contains('#') {
            return selector.to_owned();
        }
        let mut out = String::with_capacity(selector.len() + 16);
        let bytes = selector.as_bytes();
        let mut i = 0;
        while i < bytes.len() {
            if bytes[i] == b'#' {
                out.push('#');
                i += 1;
                let start = i;
                while i < bytes.len()
                    && (bytes[i].is_ascii_alphanumeric() || bytes[i] == b'_' || bytes[i] == b'-')
                {
                    i += 1;
                }
                let ident = &selector[start..i];
                if !ident.is_empty() && !ident.starts_with(id_prefix) {
                    out.push_str(id_prefix);
                }
                out.push_str(ident);
            } else {
                let ch = selector[i..].chars().next().expect("char boundary");
                out.push(ch);
                i += ch.len_utf8();
            }
        }
        out
    }

    fn scope_selector_list(prelude: &str, scope_id: &str, id_prefix: &str) -> String {
        let mut parts = Vec::new();
        let mut cur = String::new();
        let mut paren = 0usize;
        let mut bracket = 0usize;
        for ch in prelude.chars() {
            match ch {
                '(' => {
                    paren += 1;
                    cur.push(ch);
                }
                ')' => {
                    paren = paren.saturating_sub(1);
                    cur.push(ch);
                }
                '[' => {
                    bracket += 1;
                    cur.push(ch);
                }
                ']' => {
                    bracket = bracket.saturating_sub(1);
                    cur.push(ch);
                }
                ',' if paren == 0 && bracket == 0 => {
                    parts.push(std::mem::take(&mut cur));
                }
                _ => cur.push(ch),
            }
        }
        parts.push(cur);

        let scope_sel = format!("#{scope_id}");
        parts
            .into_iter()
            .map(|raw| {
                let s = raw.trim();
                if s.is_empty()
                    || s.eq_ignore_ascii_case("from")
                    || s.eq_ignore_ascii_case("to")
                    || s.ends_with('%')
                    || s.starts_with(&scope_sel)
                {
                    return s.to_owned();
                }
                let s = prefix_id_refs(s, id_prefix);
                if s.eq_ignore_ascii_case("svg") || s.eq_ignore_ascii_case(":root") {
                    scope_sel.clone()
                } else if let Some(rest) = s.strip_prefix("svg ").or_else(|| s.strip_prefix(":root ")) {
                    format!("{scope_sel} {}", rest.trim())
                } else {
                    format!("{scope_sel} {s}")
                }
            })
            .collect::<Vec<_>>()
            .join(", ")
    }

    fn walk(src: &str, scope_id: &str, id_prefix: &str, out: &mut String) {
        let bytes = src.as_bytes();
        let mut i = 0;
        while i < bytes.len() {
            // Preserve whitespace & comments outside rules
            if bytes[i].is_ascii_whitespace() {
                out.push(bytes[i] as char);
                i += 1;
                continue;
            }
            if i + 1 < bytes.len() && bytes[i] == b'/' && bytes[i + 1] == b'*' {
                if let Some(end) = src[i + 2..].find("*/") {
                    out.push_str(&src[i..i + 2 + end + 2]);
                    i += 2 + end + 2;
                    continue;
                }
                out.push_str(&src[i..]);
                break;
            }
            // Scan rule prelude up to '{' or ';'
            let start = i;
            let mut quote: Option<u8> = None;
            while i < bytes.len() {
                let b = bytes[i];
                if let Some(q) = quote {
                    if b == q && (i == 0 || bytes[i - 1] != b'\\') {
                        quote = None;
                    }
                    i += 1;
                    continue;
                }
                if b == b'"' || b == b'\'' {
                    quote = Some(b);
                    i += 1;
                    continue;
                }
                if b == b'{' || b == b';' {
                    break;
                }
                i += 1;
            }
            if i >= bytes.len() {
                out.push_str(&src[start..]);
                break;
            }
            if bytes[i] == b';' {
                out.push_str(&src[start..=i]);
                i += 1;
                continue;
            }
            let prelude = src[start..i].trim();
            // Find matching '}'
            i += 1;
            let body_start = i;
            let mut depth = 1usize;
            quote = None;
            while i < bytes.len() && depth > 0 {
                let b = bytes[i];
                if let Some(q) = quote {
                    if b == q && (i == 0 || bytes[i - 1] != b'\\') {
                        quote = None;
                    }
                    i += 1;
                    continue;
                }
                if b == b'"' || b == b'\'' {
                    quote = Some(b);
                } else if b == b'{' {
                    depth += 1;
                } else if b == b'}' {
                    depth -= 1;
                }
                i += 1;
            }
            let body_end = if depth == 0 { i - 1 } else { i };
            let inner = &src[body_start..body_end];
            if prelude.starts_with("@media") || prelude.starts_with("@supports") || prelude.starts_with("@layer") {
                out.push_str(prelude);
                out.push_str(" {");
                walk(inner, scope_id, id_prefix, out);
                out.push('}');
            } else if prelude.starts_with('@') {
                out.push_str(prelude);
                out.push_str(" {");
                out.push_str(inner);
                out.push('}');
            } else {
                out.push_str(&scope_selector_list(prelude, scope_id, id_prefix));
                out.push_str(" {");
                out.push_str(inner);
                out.push('}');
            }
        }
    }

    let mut out = String::with_capacity(css.len() + 64);
    walk(css, scope_id, id_prefix, &mut out);
    out
}

/// Collect all actual XML `id` attribute values from `svg` via `roxmltree` (never scanning `<text>`).
fn collect_svg_element_ids(svg: &str) -> Vec<String> {
    let Ok(doc) = roxmltree::Document::parse(svg) else {
        return Vec::new();
    };
    doc.descendants()
        .filter(|n| n.is_element())
        .filter_map(|el| el.attribute("id").filter(|s| !s.is_empty()).map(str::to_owned))
        .collect()
}

/// Prefix fragment references inside CSS `url(#id)`, `url("#id")`, and `url('#id')` values
/// (case-insensitive `url(`, whitespace-tolerant, idempotent).
fn prefix_css_urls(input: &str, prefix: &str) -> String {
    if prefix.is_empty() {
        return input.to_owned();
    }
    let lower = input.to_ascii_lowercase();
    if !lower.contains("url(") {
        return input.to_owned();
    }
    let bytes = input.as_bytes();
    let mut out = String::with_capacity(input.len() + 32);
    let mut i = 0usize;
    while i < bytes.len() {
        if i + 4 <= bytes.len() && lower[i..i + 4].eq("url(") {
            out.push_str(&input[i..i + 4]);
            i += 4;
            while i < bytes.len() && bytes[i].is_ascii_whitespace() {
                out.push(bytes[i] as char);
                i += 1;
            }
            let quote = if i < bytes.len() && (bytes[i] == b'"' || bytes[i] == b'\'') {
                let q = bytes[i];
                out.push(q as char);
                i += 1;
                Some(q)
            } else {
                None
            };
            if i < bytes.len() && bytes[i] == b'#' {
                out.push('#');
                i += 1;
                if !input[i..].starts_with(prefix) {
                    out.push_str(prefix);
                }
            }
            // Copy up to matching closing quote or `)`
            while i < bytes.len() {
                let b = bytes[i];
                let ch = input[i..].chars().next().expect("char boundary");
                out.push(ch);
                i += ch.len_utf8();
                if let Some(q) = quote {
                    if b == q {
                        break;
                    }
                } else if b == b')' {
                    break;
                }
            }
        } else {
            let ch = input[i..].chars().next().expect("char boundary");
            out.push(ch);
            i += ch.len_utf8();
        }
    }
    out
}

/// Escape `<style>` text for safe XML emission without mangling CSS quotes `"` / `'`.
fn esc_style_text(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut prev2 = ('\0', '\0');
    for ch in s.chars() {
        match ch {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' if prev2 == (']', ']') => out.push_str("&gt;"),
            _ => out.push(ch),
        }
        prev2 = (prev2.1, ch);
    }
    out
}

/// Emit one XML child node of an embedded `<svg>`, prefixing ONLY element `id` attributes,
/// `#fragment` `href`/`xlink:href`/`aria-*` attributes, and CSS `url(#...)` references —
/// leaving `<text>` / `<tspan>` character data strictly untouched (`C2-MAJOR-8`).
fn emit_prefixed_svg_node(
    node: roxmltree::Node<'_, '_>,
    scope_id: &str,
    prefix: &str,
    in_style: bool,
    out: &mut String,
) {
    match node.node_type() {
        roxmltree::NodeType::Text => {
            if let Some(text) = node.text() {
                if in_style {
                    let urls_fixed = prefix_css_urls(text, prefix);
                    let scoped = if scope_id.is_empty() {
                        urls_fixed
                    } else {
                        scope_css_block(&urls_fixed, scope_id, prefix)
                    };
                    out.push_str(&esc_style_text(&scoped));
                } else {
                    out.push_str(&esc(text));
                }
            }
        }
        roxmltree::NodeType::Element => {
            let tag = node.tag_name().name();
            let is_style = tag.eq_ignore_ascii_case("style");
            out.push('<');
            out.push_str(tag);
            let mut has_href = false;
            for attr in node.attributes() {
                if attr.name() == "href" && attr.namespace().is_none() {
                    has_href = true;
                    break;
                }
            }
            for attr in node.attributes() {
                let local = attr.name();
                let ns = attr.namespace();
                let qname = match ns {
                    None => local.to_owned(),
                    Some("http://www.w3.org/1999/xlink") if local == "href" => {
                        if has_href {
                            continue;
                        }
                        "href".to_owned()
                    }
                    Some("http://www.w3.org/XML/1998/namespace") => format!("xml:{local}"),
                    Some("http://www.w3.org/2000/svg") => local.to_owned(),
                    Some(_) => continue,
                };
                let val = attr.value();
                let rewritten = if qname == "id" {
                    if !val.is_empty() && !prefix.is_empty() && !val.starts_with(prefix) {
                        format!("{prefix}{val}")
                    } else {
                        val.to_owned()
                    }
                } else if qname == "href" {
                    if let Some(frag) = val.strip_prefix('#') {
                        if !frag.is_empty() && !prefix.is_empty() && !frag.starts_with(prefix) {
                            format!("#{prefix}{frag}")
                        } else {
                            val.to_owned()
                        }
                    } else {
                        val.to_owned()
                    }
                } else if matches!(qname.as_str(), "aria-labelledby" | "aria-describedby") {
                    val.split_whitespace()
                        .map(|tok| {
                            if !prefix.is_empty() && !tok.starts_with(prefix) {
                                format!("{prefix}{tok}")
                            } else {
                                tok.to_owned()
                            }
                        })
                        .collect::<Vec<_>>()
                        .join(" ")
                } else {
                    prefix_css_urls(val, prefix)
                };
                let _ = write!(out, " {qname}=\"{}\"", esc(&rewritten));
            }
            if node.first_child().is_none() {
                out.push_str("/>");
            } else {
                out.push('>');
                for child in node.children() {
                    emit_prefixed_svg_node(child, scope_id, prefix, is_style, out);
                }
                let _ = write!(out, "</{tag}>");
            }
        }
        _ => {}
    }
}

/// Hands out the element IDs of one SVG document in emission order. `figsmith-*` and `layer-*`
/// belong to the renderer, so user IDs from those namespaces move to `node-*`.
#[derive(Default)]
struct ElementIds {
    used: BTreeSet<String>,
}

impl ElementIds {
    const RESERVED: [&'static str; 2] = ["figsmith-", "layer-"];

    /// Unique element ID for a user-chosen ID (itself unless reserved or taken).
    fn node(&mut self, id: &str) -> String {
        // `layer` alone is reserved as well: its embedded IDs would read `layer-…`.
        let reserved = Self::RESERVED
            .iter()
            .any(|r| id.starts_with(r) || id == r.trim_end_matches('-'));
        let base = if reserved { format!("node-{id}") } else { id.to_owned() };
        let mut out = base.clone();
        let mut k = 2usize;
        while !self.used.insert(out.clone()) {
            out = format!("{base}_{k}");
            k += 1;
        }
        out
    }

    /// Prefix for the IDs inside `svg`, embedded under element `scope`, that keeps them apart
    /// from every ID emitted so far or still to come (`nodes`).
    fn content(&mut self, scope: &str, svg: &str, nodes: &BTreeMap<Id, SceneNode>) -> String {
        let inner = collect_svg_element_ids(svg);
        let taken = |p: &str| {
            inner.iter().any(|i| {
                let id = format!("{p}{i}");
                self.used.contains(&id) || Id::new(id).is_ok_and(|id| nodes.contains_key(&id))
            })
        };
        let mut prefix = format!("{scope}-");
        let mut k = 2usize;
        while taken(&prefix) {
            prefix = format!("{scope}-{k}-");
            k += 1;
        }
        self.used.extend(inner.iter().map(|i| format!("{prefix}{i}")));
        prefix
    }
}

/// Inner content and viewBox of a (sanitized) SVG document, with element IDs prefixed via XML AST
/// (preserving `<text>` content verbatim) and `<style>` blocks scoped to `#<scope_id>`.
fn svg_inner(svg: &str, scope_id: &str, prefix: &str) -> Option<(String, [f64; 4])> {
    let doc = roxmltree::Document::parse(svg).ok()?;
    let root = doc.root_element();
    if !root.tag_name().name().eq_ignore_ascii_case("svg") {
        return None;
    }
    let vb = root
        .attribute("viewBox")
        .and_then(|raw| {
            let nums: Vec<f64> = raw
                .split(|c: char| c.is_ascii_whitespace() || c == ',')
                .filter(|s| !s.is_empty())
                .filter_map(|s| s.parse::<f64>().ok())
                .collect();
            (nums.len() == 4 && nums.iter().all(|v| v.is_finite()) && nums[2] > 0.0 && nums[3] > 0.0)
                .then(|| [nums[0], nums[1], nums[2], nums[3]])
        })
        .unwrap_or([0.0, 0.0, 128.0, 128.0]);
    let mut body = String::with_capacity(svg.len() + 64);
    for child in root.children() {
        emit_prefixed_svg_node(child, scope_id, prefix, false, &mut body);
    }
    Some((body, vb))
}

fn rgb_of(h: &HexColor) -> Rgb {
    let [r, g, b] = h.rgb8();
    Rgb::new(r, g, b)
}

fn core_spine_to_bio(s: &Spine, k: f64) -> Option<figsmith_bio::Spine> {
    use kurbo::{CubicBez, Point};
    let p = |q: [f64; 2]| Point::new(q[0] * k, q[1] * k);
    let mut segs = Vec::new();
    let mut cur = s.start;
    for seg in &s.segments {
        segs.push(CubicBez::new(p(cur), p(seg.c1), p(seg.c2), p(seg.end)));
        cur = seg.end;
    }
    if s.closed {
        figsmith_bio::Spine::closed(segs).ok()
    } else {
        figsmith_bio::Spine::open(segs).ok()
    }
}

/// `<defs>` target of a text node that follows a path: element ID and start offset (0..=1).
struct Guide {
    id: String,
    offset: f64,
}

/// Default SVG font stack: bundled `Arimo` first for deterministic `usvg`/`resvg` print parity,
/// followed by crisp system sans-serif + `STIX Two Math` + generic `sans-serif` so sandboxed
/// `<img src="...svg">` renders in Chrome/Safari/iOS never fall back to Times New Roman.
const DEFAULT_FONT_STACK: &str =
    "Arimo, -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Helvetica Neue', 'STIX Two Math', sans-serif";

/// Text node → `<text>` with positioned tspans (one per line, per run), or one `<textPath>`.
/// `k` scales every size (text on a path is laid out in page space).
fn text_svg(t: &TextNode, lines: &[Vec<LineRun>], guide: Option<&Guide>, k: f64, theme: &Theme) -> String {
    let mut out = String::new();
    let em = t.font_pt * MM_PER_PT * k;
    let anchor = match t.align {
        TextAlign::Left => "start",
        TextAlign::Center => "middle",
        TextAlign::Right => "end",
    };
    let family = match t.font_family.as_deref() {
        Some(f) if f != "Arimo" => format!("'{}', ", esc(f)),
        _ => String::new(),
    };
    let spacing = |size: f64| match t.letter_spacing() {
        0.0 => String::new(),
        ls => format!(" letter-spacing=\"{}\"", fmt6(ls * size)),
    };
    let halo = match t.halo() {
        // `data-halo` lets writers for hosts without `paint-order` split the element.
        Some((hex, w)) => format!(
            " stroke=\"{hex}\" stroke-width=\"{}\" stroke-linejoin=\"round\" paint-order=\"stroke fill\" data-halo=\"true\"",
            n(w * k)
        ),
        None => String::new(),
    };
    let _ = write!(
        out,
        "<text font-family=\"{family}{DEFAULT_FONT_STACK}\" font-size=\"{}\" text-anchor=\"{anchor}\"{}{halo} xml:space=\"preserve\">",
        n(em),
        spacing(em)
    );
    if let Some(g) = guide {
        let _ = write!(
            out,
            "<textPath href=\"#{}\" startOffset=\"{}%\">",
            g.id,
            fmt6(g.offset * 100.0)
        );
    }
    for (li, line) in lines.iter().enumerate() {
        if guide.is_none() {
            let y = li as f64 * t.line_height_em() * em;
            let _ = write!(out, "<tspan x=\"0\" y=\"{}\">", n(y));
        }
        // Track running baseline shift across visible runs so `dy` resets are always attached
        // to the next non-empty `<tspan>` (usvg/SVG drops `dy` on empty `<tspan></tspan>`).
        let mut cur_shift = 0.0_f64;
        for r in line {
            if r.text.is_empty() {
                continue;
            }
            let (shift, size, extra_ls) = if t.bio_typeset == Some(true) && r.baseline != Baseline::Normal {
                let m = sub_sup_metrics(r.baseline, t.font_pt);
                (m.baseline_shift_mm * k, m.font_size_pt * MM_PER_PT * k, m.letter_spacing_em)
            } else {
                let sh = match r.baseline {
                    Baseline::Normal => 0.0,
                    Baseline::Sub => 0.2 * em,
                    Baseline::Super => -0.35 * em,
                };
                (sh, em * r.size_factor(), 0.0)
            };
            let fill = theme.resolve(&r.ink);
            let mut attrs = format!("fill=\"{}\"", fill.as_str());
            if r.bold {
                attrs.push_str(" font-weight=\"bold\"");
            }
            if r.italic {
                attrs.push_str(" font-style=\"italic\"");
            }
            if r.baseline != Baseline::Normal {
                let ls_total = t.letter_spacing() + extra_ls;
                let ls_attr = if ls_total.abs() > 1e-9 {
                    format!(" letter-spacing=\"{}\"", fmt6(ls_total * size))
                } else {
                    String::new()
                };
                let _ = write!(attrs, " font-size=\"{}\"{ls_attr}", n(size));
            }
            if guide.is_some() {
                if shift.abs() > 1e-6 {
                    let _ = write!(attrs, " baseline-shift=\"{}\"", n(-shift));
                }
                let _ = write!(out, "<tspan {attrs}>{}</tspan>", esc(&r.text));
            } else {
                let dy = shift - cur_shift;
                cur_shift = shift;
                if dy.abs() > 1e-6 {
                    let _ = write!(out, "<tspan {attrs} dy=\"{}\">{}</tspan>", n(dy), esc(&r.text));
                } else {
                    let _ = write!(out, "<tspan {attrs}>{}</tspan>", esc(&r.text));
                }
            }
        }
        if guide.is_none() {
            out.push_str("</tspan>");
        }
    }
    if guide.is_some() {
        out.push_str("</textPath>");
    }
    out.push_str("</text>");
    out
}

fn tip(out: &mut String, at: [f64; 2], dir: [f64; 2], kind: &str, w: f64, color: &str) {
    let l = (dir[0] * dir[0] + dir[1] * dir[1]).sqrt().max(1e-9);
    let (ux, uy) = (dir[0] / l, dir[1] / l);
    let (px, py) = (-uy, ux);
    let s = (w * 4.0).max(1.2);
    match kind {
        "arrow" => {
            let b = [at[0] - ux * s, at[1] - uy * s];
            let _ = write!(
                out,
                "<path d=\"M{} {}L{} {}L{} {}Z\" fill=\"{color}\" stroke=\"none\"/>",
                n(at[0]),
                n(at[1]),
                n(b[0] + px * s * 0.45),
                n(b[1] + py * s * 0.45),
                n(b[0] - px * s * 0.45),
                n(b[1] - py * s * 0.45)
            );
        }
        "bar" => {
            let _ = write!(
                out,
                "<path d=\"M{} {}L{} {}\" fill=\"none\" stroke=\"{color}\" stroke-width=\"{}\"/>",
                n(at[0] + px * s * 0.6),
                n(at[1] + py * s * 0.6),
                n(at[0] - px * s * 0.6),
                n(at[1] - py * s * 0.6),
                n(w * 1.5)
            );
        }
        "circle" => {
            let r = s * 0.35;
            let _ = write!(
                out,
                "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"#FFFFFF\" stroke=\"{color}\" stroke-width=\"{}\"/>",
                n(at[0] - ux * r),
                n(at[1] - uy * r),
                n(r),
                n(w)
            );
        }
        "open_arrow" => {
            let b = [at[0] - ux * s, at[1] - uy * s];
            let _ = write!(
                out,
                "<path d=\"M{} {}L{} {}L{} {}Z\" fill=\"#FFFFFF\" stroke=\"{color}\" stroke-width=\"{}\"/>",
                n(at[0]),
                n(at[1]),
                n(b[0] + px * s * 0.45),
                n(b[1] + py * s * 0.45),
                n(b[0] - px * s * 0.45),
                n(b[1] - py * s * 0.45),
                n(w)
            );
        }
        "open_diamond" => {
            let m = [at[0] - ux * s * 0.5, at[1] - uy * s * 0.5];
            let b = [at[0] - ux * s, at[1] - uy * s];
            let _ = write!(
                out,
                "<path d=\"M{} {}L{} {}L{} {}L{} {}Z\" fill=\"#FFFFFF\" stroke=\"{color}\" stroke-width=\"{}\"/>",
                n(at[0]),
                n(at[1]),
                n(m[0] + px * s * 0.42),
                n(m[1] + py * s * 0.42),
                n(b[0]),
                n(b[1]),
                n(m[0] - px * s * 0.42),
                n(m[1] - py * s * 0.42),
                n(w)
            );
        }
        "necessary_stimulation" => {
            let bc = [at[0] - ux * s * 1.35, at[1] - uy * s * 1.35];
            let _ = write!(
                out,
                "<path d=\"M{} {}L{} {}\" fill=\"none\" stroke=\"{color}\" stroke-width=\"{}\"/>",
                n(bc[0] + px * s * 0.55),
                n(bc[1] + py * s * 0.55),
                n(bc[0] - px * s * 0.55),
                n(bc[1] - py * s * 0.55),
                n(w * 1.3)
            );
            let b = [at[0] - ux * s, at[1] - uy * s];
            let _ = write!(
                out,
                "<path d=\"M{} {}L{} {}L{} {}Z\" fill=\"#FFFFFF\" stroke=\"{color}\" stroke-width=\"{}\"/>",
                n(at[0]),
                n(at[1]),
                n(b[0] + px * s * 0.45),
                n(b[1] + py * s * 0.45),
                n(b[0] - px * s * 0.45),
                n(b[1] - py * s * 0.45),
                n(w)
            );
        }
        _ => {}
    }
}

const KAPPA: f64 = 0.552_284_749_830_793_4;

fn polygon_d(sides: u32, w: f64, h: f64) -> String {
    let count = sides.clamp(3, 64) as usize;
    let (cx, cy, rx, ry) = (w / 2.0, h / 2.0, w / 2.0, h / 2.0);
    let mut d = String::with_capacity(count * 16);
    for i in 0..count {
        let theta = -FRAC_PI_2 + (i as f64) * 2.0 * PI / (count as f64);
        let cmd = if i == 0 { 'M' } else { 'L' };
        let _ = write!(d, "{cmd}{} {}", n(cx + rx * theta.cos()), n(cy + ry * theta.sin()));
    }
    d.push('Z');
    d
}

fn star_d(points: u32, inner_ratio: f64, w: f64, h: f64) -> String {
    let count = points.clamp(3, 64) as usize;
    let ratio = inner_ratio.clamp(0.05, 0.95);
    let (cx, cy, rx, ry) = (w / 2.0, h / 2.0, w / 2.0, h / 2.0);
    let total = count * 2;
    let mut d = String::with_capacity(total * 16);
    for i in 0..total {
        let theta = -FRAC_PI_2 + (i as f64) * PI / (count as f64);
        let scale = if i % 2 == 0 { 1.0 } else { ratio };
        let cmd = if i == 0 { 'M' } else { 'L' };
        let _ = write!(
            d,
            "{cmd}{} {}",
            n(cx + rx * scale * theta.cos()),
            n(cy + ry * scale * theta.sin())
        );
    }
    d.push('Z');
    d
}

fn callout_d(w: f64, h: f64, radius_mm: f64) -> String {
    let w = w.max(4.0);
    let h = h.max(4.0);
    let tail_h = (h * 0.45).clamp(1.0, 5.0);
    let box_h = h - tail_h;
    let r = radius_mm.min(w.min(box_h) / 2.0).max(0.0);
    let tail_x0 = (w * 0.22).min(w - r - 2.0).max(r + 1.0);
    let tail_w = 4.0_f64.min(w - r - tail_x0 - 1.0).max(1.0);
    let tail_tip_x = (tail_x0 - tail_w * 0.25).max(r * 0.5);
    if r <= 1e-6 {
        return format!(
            "M0 0L{} 0L{} {}L{} {}L{} {}L{} {}L0 {}Z",
            n(w),
            n(w),
            n(box_h),
            n(tail_x0 + tail_w),
            n(box_h),
            n(tail_tip_x),
            n(h),
            n(tail_x0),
            n(box_h),
            n(box_h)
        );
    }
    let k = r * (1.0 - KAPPA);
    format!(
        "M{} 0L{} 0C{} 0 {} {} {} {}L{} {}C{} {} {} {} {} {}L{} {}L{} {}L{} {}L{} {}C{} {} 0 {} 0 {}L0 {}C0 {} {} 0 {} 0Z",
        n(r),
        n(w - r),
        n(w - k),
        n(w),
        n(k),
        n(w),
        n(r),
        n(w),
        n(box_h - r),
        n(w),
        n(box_h - k),
        n(w - k),
        n(box_h),
        n(w - r),
        n(box_h),
        n(tail_x0 + tail_w),
        n(box_h),
        n(tail_tip_x),
        n(h),
        n(tail_x0),
        n(box_h),
        n(r),
        n(box_h),
        n(k),
        n(box_h),
        n(box_h - k),
        n(box_h - r),
        n(r),
        n(k),
        n(k),
        n(r)
    )
}

fn bracket_curly_d(w: f64, h: f64) -> String {
    let w = w.max(1e-3);
    let h = h.max(1e-3);
    let mid_x = w / 2.0;
    let mid_y = h / 2.0;
    let shoulder = (w * 0.18).min(h * 0.8);
    format!(
        "M0 {}C0 {} 0 {} {} {}C{} {} {} {} {} 0C{} {} {} {} {} {}C{} {} {} {} {} {}",
        n(h),
        n(mid_y),
        n(mid_y),
        n(shoulder),
        n(mid_y),
        n(mid_x - shoulder),
        n(mid_y),
        n(mid_x),
        n(mid_y),
        n(mid_x),
        n(mid_x),
        n(mid_y),
        n(mid_x + shoulder),
        n(mid_y),
        n(w - shoulder),
        n(mid_y),
        n(w),
        n(mid_y),
        n(w),
        n(mid_y),
        n(w),
        n(h)
    )
}

fn vector_path_d(anchors: &[PathAnchor], closed: bool) -> String {
    let len = anchors.len();
    if len == 0 {
        return String::new();
    }
    let mut d = format!("M{} {}", n(anchors[0].x), n(anchors[0].y));
    let seg_count = if closed && len >= 2 { len } else { len.saturating_sub(1) };
    for i in 0..seg_count {
        let a = &anchors[i];
        let b = &anchors[(i + 1) % len];
        let c1 = [a.out_x.unwrap_or(a.x), a.out_y.unwrap_or(a.y)];
        let c2 = [b.in_x.unwrap_or(b.x), b.in_y.unwrap_or(b.y)];
        let straight = (c1[0] - a.x).hypot(c1[1] - a.y) <= 1e-7
            && (c2[0] - b.x).hypot(c2[1] - b.y) <= 1e-7;
        if straight {
            let _ = write!(d, "L{} {}", n(b.x), n(b.y));
        } else {
            let _ = write!(
                d,
                "C{} {} {} {} {} {}",
                n(c1[0]),
                n(c1[1]),
                n(c2[0]),
                n(c2[1]),
                n(b.x),
                n(b.y)
            );
        }
    }
    if closed && len >= 2 {
        d.push('Z');
    }
    d
}

fn emit_vector_marker(
    out: &mut String,
    marker: StrokeMarker,
    from: [f64; 2],
    tip_pt: [f64; 2],
    size_mm: f64,
    color: &str,
    stroke_mm: f64,
) {
    if marker == StrokeMarker::None {
        return;
    }
    let dx = tip_pt[0] - from[0];
    let dy = tip_pt[1] - from[1];
    let len = dx.hypot(dy);
    let (ux, uy) = if len > 1e-6 {
        (dx / len, dy / len)
    } else {
        (1.0, 0.0)
    };
    let (px, py) = (-uy, ux);
    match marker {
        StrokeMarker::None => {}
        StrokeMarker::Arrow => {
            let l = size_mm * 1.4;
            let hw = size_mm * 0.45;
            let b = [tip_pt[0] - ux * l, tip_pt[1] - uy * l];
            let _ = write!(
                out,
                "<path d=\"M{} {}L{} {}L{} {}Z\" fill=\"{color}\" stroke=\"none\"/>",
                n(tip_pt[0]),
                n(tip_pt[1]),
                n(b[0] + px * hw),
                n(b[1] + py * hw),
                n(b[0] - px * hw),
                n(b[1] - py * hw)
            );
        }
        StrokeMarker::Tbar => {
            let h = size_mm * 0.575;
            let sw = stroke_mm.max(0.75 * MM_PER_PT);
            let _ = write!(
                out,
                "<path d=\"M{} {}L{} {}\" fill=\"none\" stroke=\"{color}\" stroke-width=\"{}\" stroke-linecap=\"round\"/>",
                n(tip_pt[0] - px * h),
                n(tip_pt[1] - py * h),
                n(tip_pt[0] + px * h),
                n(tip_pt[1] + py * h),
                n(sw)
            );
        }
        StrokeMarker::Circle => {
            let r = size_mm * 0.45;
            let _ = write!(
                out,
                "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{color}\" stroke=\"none\"/>",
                n(tip_pt[0]),
                n(tip_pt[1]),
                n(r)
            );
        }
        StrokeMarker::Diamond => {
            let l = size_mm * 1.3;
            let hw = size_mm * 0.4;
            let m = [tip_pt[0] - ux * (l * 0.5), tip_pt[1] - uy * (l * 0.5)];
            let b = [tip_pt[0] - ux * l, tip_pt[1] - uy * l];
            let _ = write!(
                out,
                "<path d=\"M{} {}L{} {}L{} {}L{} {}Z\" fill=\"{color}\" stroke=\"none\"/>",
                n(tip_pt[0]),
                n(tip_pt[1]),
                n(m[0] + px * hw),
                n(m[1] + py * hw),
                n(b[0]),
                n(b[1]),
                n(m[0] - px * hw),
                n(m[1] - py * hw)
            );
        }
    }
}

/// Split a `kurbo::BezPath` contour along arc length into visible dash sub-paths
/// `(dash_path, t_start, t_end)` matching SVG `stroke-dasharray` semantics.
fn dash_bezpath(bp: &kurbo::BezPath, raw_dash: &[f64]) -> Vec<(kurbo::BezPath, f64, f64)> {
    use kurbo::{ParamCurve, ParamCurveArclen, PathEl, PathSeg};

    let mut pattern: Vec<f64> = raw_dash
        .iter()
        .copied()
        .filter(|v| v.is_finite() && *v > 0.0)
        .collect();
    if pattern.is_empty() {
        return vec![(bp.clone(), 0.0, 1.0)];
    }
    if pattern.len() % 2 == 1 {
        let dup = pattern.clone();
        pattern.extend(dup);
    }

    let segs: Vec<(PathSeg, f64)> = bp
        .segments()
        .map(|s| {
            let l = s.arclen(1e-3);
            (s, l)
        })
        .filter(|(_, l)| *l > 1e-9)
        .collect();
    let total_len: f64 = segs.iter().map(|(_, l)| *l).sum();
    if total_len <= 1e-9 {
        return vec![(bp.clone(), 0.0, 1.0)];
    }

    // Build visible `[s0, s1]` intervals along `[0, total_len]`.
    let mut intervals: Vec<(f64, f64)> = Vec::new();
    let mut s = 0.0_f64;
    let mut idx = 0usize;
    let mut draw = true;
    while s < total_len - 1e-9 && intervals.len() < 2048 {
        let step = pattern[idx % pattern.len()];
        let next = (s + step).min(total_len);
        if draw && next - s > 1e-6 {
            intervals.push((s, next));
        }
        s = next;
        draw = !draw;
        idx += 1;
    }

    let mut out = Vec::with_capacity(intervals.len());
    for (s0, s1) in intervals {
        let mut sub = kurbo::BezPath::new();
        let mut started = false;
        let mut acc = 0.0_f64;
        for &(seg, slen) in &segs {
            let seg_end = acc + slen;
            if seg_end <= s0 + 1e-9 {
                acc = seg_end;
                continue;
            }
            if acc >= s1 - 1e-9 {
                break;
            }
            let u0 = ((s0 - acc) / slen).clamp(0.0, 1.0);
            let u1 = ((s1 - acc) / slen).clamp(0.0, 1.0);
            if u1 > u0 + 1e-9 {
                let piece = seg.subsegment(u0..u1);
                if !started {
                    sub.push(PathEl::MoveTo(piece.start()));
                    started = true;
                }
                match piece {
                    PathSeg::Line(l) => sub.push(PathEl::LineTo(l.p1)),
                    PathSeg::Quad(q) => sub.push(PathEl::QuadTo(q.p1, q.p2)),
                    PathSeg::Cubic(c) => sub.push(PathEl::CurveTo(c.p1, c.p2, c.p3)),
                }
            }
            acc = seg_end;
        }
        if started {
            out.push((sub, (s0 / total_len).clamp(0.0, 1.0), (s1 / total_len).clamp(0.0, 1.0)));
        }
    }
    out
}

/// Slice a `WidthProfile` onto sub-interval `[t0, t1]` reparameterized to `[0.0, 1.0]`.
fn slice_width_profile(
    prof: &figsmith_geom::WidthProfile,
    t0: f64,
    t1: f64,
) -> Option<figsmith_geom::WidthProfile> {
    const SAMPLES: usize = 9;
    let mut stops = Vec::with_capacity(SAMPLES);
    for i in 0..SAMPLES {
        let u = i as f64 / (SAMPLES - 1) as f64;
        let t = t0 + u * (t1 - t0);
        let (l, r) = prof.eval(t);
        stops.push(figsmith_geom::WidthStop {
            t: u,
            left_mm: l.max(0.0),
            right_mm: r.max(0.0),
        });
    }
    figsmith_geom::WidthProfile::new(stops).ok()
}

/// Midpoint along a connector route (for placing `Connector.badge`).
fn route_midpoint(segs: Option<&[Seg]>, fallback: &[[f64; 2]], is_curve: bool) -> [f64; 2] {
    if let Some(segs) = segs {
        let bp = segs_to_bezpath(segs);
        let parts: Vec<(kurbo::PathSeg, f64)> = bp
            .segments()
            .map(|s| {
                let l = kurbo::ParamCurveArclen::arclen(&s, 1e-3);
                (s, l)
            })
            .filter(|(_, l)| *l > 1e-9)
            .collect();
        let total: f64 = parts.iter().map(|(_, l)| *l).sum();
        if total > 1e-9 {
            let half = total * 0.5;
            let mut acc = 0.0;
            for (seg, len) in parts {
                if acc + len >= half {
                    let u = ((half - acc) / len).clamp(0.0, 1.0);
                    let pt = kurbo::ParamCurve::eval(&seg, u);
                    return [pt.x, pt.y];
                }
                acc += len;
            }
        }
    }
    if is_curve && fallback.len() == 4 {
        return figsmith_core::schema::cubic_point(
            fallback[0],
            fallback[1],
            fallback[2],
            fallback[3],
            0.5,
        );
    }
    let mut total = 0.0;
    for w in fallback.windows(2) {
        total += (w[1][0] - w[0][0]).hypot(w[1][1] - w[0][1]);
    }
    if total > 1e-9 {
        let half = total * 0.5;
        let mut acc = 0.0;
        for w in fallback.windows(2) {
            let len = (w[1][0] - w[0][0]).hypot(w[1][1] - w[0][1]);
            if acc + len >= half && len > 1e-9 {
                let u = (half - acc) / len;
                return [
                    w[0][0] + u * (w[1][0] - w[0][0]),
                    w[0][1] + u * (w[1][1] - w[0][1]),
                ];
            }
            acc += len;
        }
    }
    let a = fallback[0];
    let b = fallback[fallback.len() - 1];
    [(a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5]
}

struct Emitter<'a> {
    doc: &'a FigSmithDocV1,
    geom: &'a SceneGeometry,
    inputs: &'a RenderInputs<'a>,
    defs: String,
    ids: ElementIds,
    clip_seq: usize,
    paint_seq: usize,
    guide_seq: usize,
    /// Number of panel frames clipping the current node.
    frames: usize,
    /// Accumulated opacity of the open groups.
    opacity: f64,
    /// Zoom marks waiting for the panel frames to close, since they join separate panels.
    marks: String,
    /// The current node is a clipping mask: paint its strokes only.
    strokes_only: bool,
    unavailable: BTreeSet<Id>,
    quarantined: BTreeSet<Id>,
}

impl<'a> Emitter<'a> {
    fn paint(&self, p: &Paint) -> String {
        self.doc.theme.resolve(p).as_str().to_owned()
    }

    fn world(&self, nid: &Id) -> Affine {
        self.geom.world.get(nid).copied().unwrap_or(Affine::IDENTITY)
    }

    fn world_flipped(&self, nid: &Id, node: &SceneNode) -> Affine {
        let w = self.world(nid);
        if node.flip_x() || node.flip_y() {
            let b = self.geom.local.get(nid).copied().unwrap_or(BoxMm {
                x: 0.0,
                y: 0.0,
                w: 0.0,
                h: 0.0,
            });
            w.then_local(&Affine::flip_in_box(&b, node.flip_x(), node.flip_y()))
        } else {
            w
        }
    }

    /// `fill` attribute value of a closed shape, defining its gradient or pattern if it has one.
    fn fill(
        &mut self,
        flat: &Option<Paint>,
        gradient: &Option<FillGradient>,
        pattern: &Option<FillPattern>,
        b: Option<BoxMm>,
        m: &Affine,
    ) -> String {
        if self.strokes_only {
            return "none".into();
        }
        let theme = &self.doc.theme;
        let rich = b.and_then(|b| rich_fill(theme, gradient.as_ref(), pattern.as_ref(), &b));
        match rich {
            Some(r) => {
                self.paint_seq += 1;
                let id = format!("figsmith-paint-{}", self.paint_seq);
                self.defs.push_str(&r.def_svg(&id, m));
                format!("url(#{id})")
            }
            None => flat.as_ref().map(|p| self.paint(p)).unwrap_or_else(|| "none".into()),
        }
    }

    /// Extra appearance strokes painted beneath (`under`) or above the main element.
    fn extra_strokes(
        &self,
        out: &mut String,
        d: &str,
        extra: &Option<Vec<ExtraStroke>>,
        under: bool,
        (cap, join): (&str, &str),
    ) {
        for e in extra
            .iter()
            .flatten()
            .filter(|e| e.under_fill.unwrap_or(false) == under)
        {
            let _ = write!(
                out,
                "<path d=\"{d}\" fill=\"none\" stroke=\"{}\" stroke-width=\"{}\" stroke-linecap=\"{cap}\" stroke-linejoin=\"{join}\"",
                self.paint(&e.stroke),
                n(e.stroke_pt * MM_PER_PT)
            );
            if let Some(o) = e.opacity.filter(|o| *o < 1.0) {
                let _ = write!(out, " stroke-opacity=\"{}\"", fmt6(o));
            }
            if let Some(dash) = e.dash.as_ref().filter(|d| !d.is_empty()) {
                let parts: Vec<String> = dash.iter().map(|v| n(*v)).collect();
                let _ = write!(out, " stroke-dasharray=\"{}\"", parts.join(" "));
            }
            out.push_str("/>");
        }
    }

    /// Define a page-space clip path and return its ID.
    fn clip_path(&mut self, segs: &[Seg], evenodd: bool) -> String {
        self.clip_seq += 1;
        let id = format!("figsmith-clip-{}", self.clip_seq);
        let rule = if evenodd { " clip-rule=\"evenodd\"" } else { "" };
        let _ = write!(
            self.defs,
            "<clipPath id=\"{id}\"><path d=\"{}\"{rule}/></clipPath>",
            svg_d(segs)
        );
        id
    }

    /// Children back to front. A clip child masks its siblings and paints only its strokes.
    fn children(&mut self, out: &mut String, g: &GroupNode) {
        let mask = g.clip_child_id.as_ref().and_then(|c| {
            let node = self.doc.nodes.get(c)?;
            Some((c, map(&node_outline(node)?.segs, &self.world(c)), node_outline(node)?.evenodd))
        });
        let Some((clip, segs, evenodd)) = mask else {
            for c in &g.children {
                self.node(out, c);
            }
            return;
        };
        let id = self.clip_path(&segs, evenodd);
        let _ = write!(out, "<g clip-path=\"url(#{id})\">");
        for c in g.children.iter().filter(|c| *c != clip) {
            self.node(out, c);
        }
        out.push_str("</g>");
        self.strokes_only = true;
        self.node(out, clip);
        self.strokes_only = false;
    }

    /// Source box, callout lines and border of a zoom inset.
    fn zoom_marks(&mut self, out: &mut String, nid: &Id, p: &LinkedPanelNode) {
        let Some(zoom) = &p.zoom_source else { return };
        let Some(SceneNode::LinkedPanel(src)) = self.doc.nodes.get(&zoom.panel_id) else {
            return;
        };
        let m = self.world_flipped(nid, &SceneNode::LinkedPanel(p.clone()));
        let src_m = self.world_flipped(&zoom.panel_id, &SceneNode::LinkedPanel(src.clone()));
        let z = zoom_marks(zoom, src, &src_m, p, &m);
        let ink = match &zoom.stroke {
            Some(c) => self.paint(c),
            None => self.doc.theme.stroke.as_str().to_owned(),
        };
        let width = zoom.stroke_pt.unwrap_or(0.75) * MM_PER_PT * m.mean_scale();
        let mut s = String::from("<g");
        let deferred = self.frames > 0;
        if deferred && self.opacity < 1.0 {
            let _ = write!(s, " opacity=\"{}\"", fmt6(self.opacity));
        }
        let _ = write!(
            s,
            " fill=\"none\" stroke=\"{ink}\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\">",
            n(width)
        );
        let lines = z.callouts.iter().map(|[a, b]| line(*a, *b));
        for segs in [z.source_box, z.border].into_iter().chain(lines) {
            let _ = write!(s, "<path d=\"{}\"/>", svg_d(&segs));
        }
        s.push_str("</g>");
        if deferred {
            self.marks.push_str(&s);
        } else {
            out.push_str(&s);
        }
    }

    fn media_bytes(&mut self, nid: &Id, hash: &figsmith_core::schema::HashHex) -> Option<Vec<u8>> {
        let ws = self.inputs.workspace?;
        match ws.media_get(self.doc, hash) {
            CacheRead::Ok(b) => Some(b),
            CacheRead::Missing => {
                self.unavailable.insert(nid.clone());
                None
            }
            CacheRead::Mismatch => {
                self.quarantined.insert(nid.clone());
                None
            }
        }
    }

    /// Emit pure-vector filter-free editorial shader BEFORE node artwork (e.g. ambient contact shadow).
    fn emit_shader_under(&self, out: &mut String, node: &SceneNode, bounds: BoxMm, radius_mm: f64) {
        if node.shadow() || node.editorial_shader() == Some("ambient_contact") {
            let elev = (bounds.w.min(bounds.h) * 0.06).clamp(0.45, 1.8);
            let shadow = ambient_contact_shadow(bounds, radius_mm, elev);
            out.push_str(&shadow.to_svg());
        }
    }

    /// Emit pure-vector filter-free editorial shader AFTER node artwork (rim bevel or stipple),
    /// using the canonical 45° top-left key light and silhouette clipping (`R05-M03`, `R14-M6`).
    fn emit_shader_over(
        &mut self,
        out: &mut String,
        node: &SceneNode,
        bounds: BoxMm,
        radius_mm: f64,
        outline: Option<&[Seg]>,
    ) {
        let is_ellipse = matches!(node, SceneNode::Shape(s) if s.kind == ShapeKind::Ellipse);
        match node.editorial_shader() {
            Some("rim_bevel") => {
                let bevel = if let Some(segs) = outline.filter(|s| !s.is_empty()) {
                    directional_rim_bevel_for_outline(segs, bounds, DEFAULT_LIGHT_ANGLE_DEG)
                } else if is_ellipse {
                    directional_rim_bevel_ellipse(bounds, DEFAULT_LIGHT_ANGLE_DEG)
                } else {
                    directional_rim_bevel(bounds, radius_mm, DEFAULT_LIGHT_ANGLE_DEG)
                };
                let cid = self.clip_path(&bevel.clip_path, false);
                let _ = write!(
                    out,
                    "<g data-shader=\"directional-rim-bevel\" clip-path=\"url(#{cid})\"><path d=\"{}\" fill=\"{}\" fill-opacity=\"{}\" fill-rule=\"evenodd\"/><path d=\"{}\" fill=\"{}\" fill-opacity=\"{}\" fill-rule=\"evenodd\"/></g>",
                    svg_d(&bevel.highlight_crescent),
                    bevel.highlight_hex,
                    n(bevel.highlight_opacity),
                    svg_d(&bevel.rim_shadow_crescent),
                    bevel.shadow_hex,
                    n(bevel.shadow_opacity)
                );
            }
            Some("stipple") => {
                let min_dist = (bounds.w.min(bounds.h) * 0.08).clamp(0.45, 2.0);
                let mut field = if is_ellipse {
                    bridson_blue_noise_stipple_in_ellipse(bounds, min_dist, 0x05EE_D571)
                } else {
                    bridson_blue_noise_stipple(bounds, min_dist, 0x05EE_D571)
                };
                field.modulate_by_light(DEFAULT_LIGHT_ANGLE_DEG, 0.08, 0.28);
                let clip_segs = match outline.filter(|s| !s.is_empty()) {
                    Some(segs) => segs.to_vec(),
                    None => rounded_rect(bounds.x, bounds.y, bounds.w, bounds.h, radius_mm),
                };
                let cid = self.clip_path(&clip_segs, false);
                let dots_d = field.to_svg_path_d();
                if !dots_d.is_empty() {
                    let _ = write!(
                        out,
                        "<g data-shader=\"blue-noise-stipple\" clip-path=\"url(#{cid})\"><path d=\"{dots_d}\" fill=\"#2E3540\" fill-opacity=\"0.22\"/></g>"
                    );
                }
            }
            _ => {}
        }
    }

    /// Try evaluating a live curve-preserving boolean group (`GroupNode.boolean_op`).
    /// Returns `true` when >= 2 closed path/shape children were combined into a boolean result,
    /// while preserving `clip_child_id` masking, lead-operand styling (`opacity`, `blend_mode`,
    /// `dash`/`stroke_dash`, `extra_strokes`, `shadow`, `editorial_shader`), and rendering all
    /// non-path/open-path children normally in z-order.
    fn try_emit_boolean_group(&mut self, out: &mut String, g: &GroupNode) -> bool {
        let Some(op) = g.boolean_op else {
            return false;
        };
        if g.children.len() < 2 {
            return false;
        }
        let clip_id = g.clip_child_id.as_ref();
        let mut operands: Vec<(&Id, kurbo::BezPath, &SceneNode, bool)> = Vec::new();
        let mut operand_ids: std::collections::HashSet<&Id> = std::collections::HashSet::new();
        for cid in &g.children {
            if Some(cid) == clip_id {
                continue;
            }
            let Some(child) = self.doc.nodes.get(cid) else {
                continue;
            };
            if !child.visible() {
                continue;
            }
            let Some(outline) = node_outline(child) else {
                continue;
            };
            if !outline.closed {
                continue;
            }
            // `node_outline(child)` already applied `flip_in_box`, so map by `self.world(cid)`.
            let w = self.world(cid);
            let page_segs = map(&outline.segs, &w);
            operands.push((cid, segs_to_bezpath(&page_segs), child, outline.evenodd));
            operand_ids.insert(cid);
        }
        if operands.len() < 2 {
            return false;
        }
        let mut acc = operands[0].1.clone();
        let mut acc_rule = if operands[0].3 {
            figsmith_geom::FillRule::EvenOdd
        } else {
            figsmith_geom::FillRule::NonZero
        };
        for (_, bp, _, evenodd) in &operands[1..] {
            let opts = figsmith_geom::boolean::BooleanOptions {
                fill_rule_a: acc_rule,
                fill_rule_b: if *evenodd {
                    figsmith_geom::FillRule::EvenOdd
                } else {
                    figsmith_geom::FillRule::NonZero
                },
                ..figsmith_geom::boolean::BooleanOptions::default()
            };
            match figsmith_geom::boolean::boolean_op_with_options(&acc, bp, op.to_geom(), &opts) {
                Ok(next) => {
                    acc = next;
                    acc_rule = figsmith_geom::FillRule::NonZero;
                }
                Err(_) => return false,
            }
        }
        let segs = bezpath_to_segs(&acc);
        let d = svg_d(&segs);
        let lead = operands[0].2.clone();
        let first_op_id = operands[0].0.clone();
        let bbox = self.geom.bounds.get(&g.id).copied();
        let (fill, stroke, sw, dash_attr, extra_strokes, caps) = match &lead {
            SceneNode::Shape(s) => {
                let sw = s.stroke_pt * MM_PER_PT;
                let dash = if let Some(da) = s.dash.as_ref().filter(|d| !d.is_empty()) {
                    let parts: Vec<String> = da.iter().map(|v| n(*v)).collect();
                    format!(" stroke-dasharray=\"{}\"", parts.join(" "))
                } else {
                    match s.stroke_dash {
                        Some(StrokeDash::Dashed) => {
                            format!(" stroke-dasharray=\"{} {}\"", n(sw * 3.0), n(sw * 2.0))
                        }
                        Some(StrokeDash::Dotted) => {
                            format!(" stroke-dasharray=\"{} {}\"", n(sw), n(sw * 2.0))
                        }
                        Some(StrokeDash::Solid) | None => String::new(),
                    }
                };
                (
                    self.fill(&s.fill, &s.fill_gradient, &s.fill_pattern, bbox, &Affine::IDENTITY),
                    if s.stroke_pt > 0.0 {
                        s.stroke.as_ref().map(|p| self.paint(p))
                    } else {
                        None
                    },
                    sw,
                    dash,
                    s.extra_strokes.clone(),
                    ("round", "round"),
                )
            }
            SceneNode::VectorPath(vp) => {
                let sw = vp.stroke_pt * MM_PER_PT;
                let dash = if let Some(da) = vp.dash.as_ref().filter(|d| !d.is_empty()) {
                    let parts: Vec<String> = da.iter().map(|v| n(*v)).collect();
                    format!(" stroke-dasharray=\"{}\"", parts.join(" "))
                } else {
                    String::new()
                };
                (
                    self.fill(&vp.fill, &vp.fill_gradient, &vp.fill_pattern, bbox, &Affine::IDENTITY),
                    if vp.stroke_pt > 0.0 {
                        vp.stroke.as_ref().map(|p| self.paint(p))
                    } else {
                        None
                    },
                    sw,
                    dash,
                    vp.extra_strokes.clone(),
                    (
                        vp.line_cap.map_or("round", |x| x.as_str()),
                        vp.line_join.map_or("round", |x| x.as_str()),
                    ),
                )
            }
            _ => ("none".into(), None, 0.0, String::new(), None, ("round", "round")),
        };
        let mut lead_attrs = String::new();
        if lead.opacity() < 1.0 {
            let _ = write!(lead_attrs, " opacity=\"{}\"", fmt6(lead.opacity()));
        }
        if let Some(bm) = lead.blend_mode() {
            let _ = write!(lead_attrs, " style=\"mix-blend-mode:{}\"", bm.as_str());
        }
        let shader_node = if lead.shadow() || lead.editorial_shader().is_some() {
            lead.clone()
        } else {
            SceneNode::Group(g.clone())
        };
        let mut bool_svg = String::new();
        if !d.is_empty() {
            if !lead_attrs.is_empty() {
                let _ = write!(bool_svg, "<g{lead_attrs}>");
            }
            if let Some(bb) = bbox {
                self.emit_shader_under(&mut bool_svg, &shader_node, bb, 0.5);
            }
            self.extra_strokes(&mut bool_svg, &d, &extra_strokes, true, caps);
            let _ = write!(
                bool_svg,
                "<path data-boolean-op=\"{}\" d=\"{d}\" fill=\"{fill}\"",
                op.as_str()
            );
            match stroke {
                Some(c) => {
                    let (cap, join) = caps;
                    let _ = write!(
                        bool_svg,
                        " stroke=\"{c}\" stroke-width=\"{}\" stroke-linecap=\"{cap}\" stroke-linejoin=\"{join}\"{dash_attr}",
                        n(sw)
                    );
                }
                None => bool_svg.push_str(" stroke=\"none\""),
            }
            bool_svg.push_str("/>");
            self.extra_strokes(&mut bool_svg, &d, &extra_strokes, false, caps);
            if let Some(bb) = bbox {
                self.emit_shader_over(&mut bool_svg, &shader_node, bb, 0.5, Some(&segs));
            }
            if !lead_attrs.is_empty() {
                bool_svg.push_str("</g>");
            }
        }

        let clip_mask = clip_id.and_then(|c| {
            let node = self.doc.nodes.get(c)?;
            let o = node_outline(node)?;
            Some((c, map(&o.segs, &self.world(c)), o.evenodd))
        });
        if let Some((_, ref csegs, cevenodd)) = clip_mask {
            let id = self.clip_path(csegs, cevenodd);
            let _ = write!(out, "<g clip-path=\"url(#{id})\">");
        }
        for cid in &g.children {
            if Some(cid) == clip_id {
                continue;
            }
            if *cid == first_op_id {
                out.push_str(&bool_svg);
            } else if operand_ids.contains(cid) {
                continue;
            } else {
                self.node(out, cid);
            }
        }
        if let Some((clip, _, _)) = clip_mask {
            out.push_str("</g>");
            self.strokes_only = true;
            self.node(out, clip);
            self.strokes_only = false;
        }
        true
    }

    fn placeholder(&self, out: &mut String, w: f64, h: f64) {
        let _ = write!(
            out,
            "<rect x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" fill=\"#F1F5F9\" stroke=\"#94A3B8\" stroke-width=\"0.2\" stroke-dasharray=\"1 1\"/>",
            n(w),
            n(h)
        );
    }

    fn node(&mut self, out: &mut String, nid: &Id) {
        let Some(node) = self.doc.nodes.get(nid).cloned() else {
            return;
        };
        if !node.visible() {
            return;
        }
        let opacity = node.opacity();
        let mut op = if opacity < 1.0 {
            format!(" opacity=\"{}\"", fmt6(opacity))
        } else {
            String::new()
        };
        if let Some(b) = node.blend_mode() {
            let _ = write!(op, " style=\"mix-blend-mode:{}\"", b.as_str());
        }
        let world = self.world(nid);
        // Unique among element IDs; embedded SVG scopes its IDs and CSS to it.
        let eid = self.ids.node(nid.as_str());
        match &node {
            SceneNode::Group(g) => {
                let mut clip = String::new();
                if let Some(p) = &g.panel {
                    self.clip_seq += 1;
                    let cid = format!("figsmith-clip-{}", self.clip_seq);
                    let _ = write!(
                        self.defs,
                        "<clipPath id=\"{cid}\"><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" transform=\"{}\"/></clipPath>",
                        n(p.frame.x),
                        n(p.frame.y),
                        n(p.frame.w),
                        n(p.frame.h),
                        matrix(&world)
                    );
                    clip = format!(" clip-path=\"url(#{cid})\"");
                }
                let _ = write!(out, "<g id=\"{}\"{op}>", esc(&eid));
                let group_bounds = self.geom.bounds.get(nid).copied();
                let is_bool = g.boolean_op.is_some();
                if !is_bool {
                    if let Some(gb) = group_bounds {
                        self.emit_shader_under(out, &node, gb, 1.0);
                    }
                }
                let _ = write!(out, "<g{clip}>");
                let outer = self.opacity;
                self.opacity *= opacity;
                self.frames += usize::from(g.panel.is_some());
                let emitted_bool = self.try_emit_boolean_group(out, g);
                if !emitted_bool {
                    self.children(out, g);
                }
                self.frames -= usize::from(g.panel.is_some());
                self.opacity = outer;
                out.push_str("</g>");
                if !emitted_bool {
                    if let Some(gb) = group_bounds {
                        self.emit_shader_over(out, &node, gb, 1.0, None);
                    }
                }
                if self.frames == 0 {
                    out.push_str(&std::mem::take(&mut self.marks));
                }
                if let Some(p) = &g.panel {
                    let em = p.label_pt * MM_PER_PT;
                    let _ = write!(
                        out,
                        "<text transform=\"{}\" x=\"{}\" y=\"{}\" font-family=\"{DEFAULT_FONT_STACK}\" font-weight=\"bold\" font-size=\"{}\" fill=\"{}\">{}</text>",
                        matrix(&world),
                        n(p.frame.x + p.offset_mm[0]),
                        n(p.frame.y + p.offset_mm[1]),
                        n(em),
                        self.doc.theme.stroke.as_str(),
                        esc(&p.letter)
                    );
                }
                out.push_str("</g>");
            }
            SceneNode::Icon(ic) => {
                let wf = self.world_flipped(nid, &node);
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(&eid), matrix(&wf));
                let h = figsmith_core::spatial::icon_height(self.doc, &ic.icon_id, ic.width_mm);
                let icon_local = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: ic.width_mm,
                    h,
                };
                self.emit_shader_under(out, &node, icon_local, 1.0);
                let found = self.inputs.catalog.and_then(|c| c.get(ic.icon_id.as_str()));
                match found {
                    Some(cat) => {
                        let svg = String::from_utf8_lossy(&cat.svg).into_owned();
                        let overrides: BTreeMap<String, String> = ic
                            .overrides
                            .iter()
                            .map(|(k, v)| (k.as_str().to_owned(), v.as_str().to_owned()))
                            .collect();
                        let is_editorial_flat = ic.icon_id.as_str().starts_with("fs_ed_");
                        let is_protected_verbatim = matches!(
                            cat.tier,
                            figsmith_core::schema::NormalizationTier::PreserveVerbatimSanitized
                        ) && !(is_editorial_flat && is_dark_surface(self.doc));
                        let verbatim = is_protected_verbatim
                            || ic.style == figsmith_core::schema::IconStyle::Original;
                        let mut svg = recolor_icon(&svg, self.doc, &overrides, verbatim);
                        if !is_protected_verbatim {
                            if let Some(tint_hex) = ic.tint_hex.as_deref() {
                                let amt = ic.tint_amount.unwrap_or(0.2).clamp(0.0, 0.25);
                                svg = tint_icon_svg(&svg, tint_hex, amt);
                            }
                        }
                        let prefix = self.ids.content(&eid, &svg, &self.doc.nodes);
                        match svg_inner(&svg, &eid, &prefix) {
                            Some((body, vb)) => {
                                let k = ic.width_mm / vb[2];
                                let ky = h / vb[3];
                                let _ = write!(
                                    out,
                                    "<g transform=\"scale({} {}) translate({} {})\">{body}</g>",
                                    fmt6(k),
                                    fmt6(ky),
                                    n(-vb[0]),
                                    n(-vb[1])
                                );
                            }
                            None => {
                                self.unavailable.insert(nid.clone());
                                self.placeholder(out, ic.width_mm, h);
                            }
                        }
                    }
                    None => {
                        self.unavailable.insert(nid.clone());
                        self.placeholder(out, ic.width_mm, h);
                    }
                }
                self.emit_shader_over(out, &node, icon_local, 1.0, None);
                out.push_str("</g>");
            }
            SceneNode::Membrane(m) => {
                let wf = self.world_flipped(nid, &node);
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(&eid), matrix(&wf));
                let mem_local = self.geom.local.get(nid).copied();
                if let Some(lb) = mem_local {
                    self.emit_shader_under(out, &node, lb, 1.0);
                }
                if let Some(sp) = core_spine_to_bio(&m.spine, PX_PER_MM) {
                    let params = MembraneParams {
                        half_thickness: PX_PER_MM * m.thickness_mm / 2.0,
                        head_radius: PX_PER_MM * m.head_radius_mm,
                        pitch_factor: (m.spacing_mm / (2.0 * m.head_radius_mm)).max(1.0),
                        tail_sway: 0.28,
                        unsaturated_fraction: 0.0,
                        seed: 0x05EE_DB10,
                        lumen_fill: true,
                        core_band: true,
                        specular: false,
                        tails: true,
                    };
                    let len = sp.length();
                    let docks: Vec<DockInterval> = m
                        .docks
                        .iter()
                        .map(|d| DockInterval::centered(d.t * len, d.gap_mm * PX_PER_MM))
                        .collect();
                    let theme = BioTheme {
                        fill_primary: rgb_of(&self.doc.theme.resolve(&m.head)),
                        fill_secondary: rgb_of(&self.doc.theme.resolve(&m.head)),
                        stroke: rgb_of(&self.doc.theme.resolve(&m.tail)),
                        canvas: rgb_of(
                            &self
                                .doc
                                .artboard
                                .background_hex
                                .effective_hex(self.doc.theme.palette_id),
                        ),
                        ..BioTheme::default()
                    };
                    if let Ok(frag) = build_bilayer(&sp, &params, &docks)
                        .map(|b| b.to_group(&theme))
                        .and_then(|g| g.to_fragment())
                    {
                        let _ = write!(out, "<g transform=\"scale({})\">{frag}</g>", fmt6(1.0 / PX_PER_MM));
                    }
                }
                if let Some(lb) = mem_local {
                    self.emit_shader_over(out, &node, lb, 1.0, None);
                }
                out.push_str("</g>");
            }
            SceneNode::Dna(d) => {
                let wf = self.world_flipped(nid, &node);
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(&eid), matrix(&wf));
                let dna_local = self.geom.local.get(nid).copied();
                if let Some(lb) = dna_local {
                    self.emit_shader_under(out, &node, lb, 1.0);
                }
                if let Some(sp) = core_spine_to_bio(&d.spine, PX_PER_MM) {
                    let params = DnaParams {
                        amplitude: d.amplitude_mm * PX_PER_MM,
                        pitch: d.pitch_mm * PX_PER_MM,
                        phase0: 0.0,
                        groove_offset: d.phase_deg.to_radians(),
                        ribbon_width: (d.amplitude_mm * PX_PER_MM * 0.35).max(0.5),
                        bp_per_turn: d.bp_per_turn,
                        rungs: d.rungs,
                        halo: true,
                        ..DnaParams::default()
                    };
                    let theme = BioTheme {
                        fill_primary: rgb_of(&self.doc.theme.resolve(&d.strands[0])),
                        fill_secondary: rgb_of(&self.doc.theme.resolve(&d.strands[1])),
                        stroke: rgb_of(&self.doc.theme.stroke),
                        canvas: rgb_of(
                            &self
                                .doc
                                .artboard
                                .background_hex
                                .effective_hex(self.doc.theme.palette_id),
                        ),
                        ..BioTheme::default()
                    };
                    if let Ok(frag) = build_bdna(&sp, &params)
                        .map(|h| h.to_group(&theme))
                        .and_then(|g| g.to_fragment())
                    {
                        let _ = write!(out, "<g transform=\"scale({})\">{frag}</g>", fmt6(1.0 / PX_PER_MM));
                    }
                }
                if let Some(lb) = dna_local {
                    self.emit_shader_over(out, &node, lb, 1.0, None);
                }
                out.push_str("</g>");
            }
            SceneNode::ParametricProtein(prot) => {
                let wf = self.world_flipped(nid, &node);
                let _ = write!(
                    out,
                    "<g id=\"{}\" transform=\"{}\"{op} data-node-type=\"parametric_protein\">",
                    esc(&eid),
                    matrix(&wf)
                );
                let local = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: prot.width_mm,
                    h: prot.height_mm,
                };
                self.emit_shader_under(out, &node, local, 1.5);
                match prot.to_protein_spec().and_then(|spec| {
                    figsmith_bio::protein::project_protein(&spec, prot.width_mm, prot.height_mm)
                        .map_err(|e| e.to_string())
                }) {
                    Ok(projected) => {
                        for shape in &projected.paths {
                            let fill = shape.fill.as_deref().unwrap_or("none");
                            let _ = write!(
                                out,
                                "<path d=\"{}\" fill=\"{fill}\" data-token=\"{}\"",
                                shape.svg_d,
                                esc(&shape.token)
                            );
                            if shape.fill.is_some() && (shape.fill_opacity - 1.0).abs() > 1e-3 {
                                let _ = write!(out, " fill-opacity=\"{}\"", fmt6(shape.fill_opacity));
                            }
                            if let Some(s) = &shape.stroke {
                                if shape.stroke_width_mm > 0.0 {
                                    let _ = write!(
                                        out,
                                        " stroke=\"{s}\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"",
                                        n(shape.stroke_width_mm)
                                    );
                                } else {
                                    out.push_str(" stroke=\"none\"");
                                }
                            } else {
                                out.push_str(" stroke=\"none\"");
                            }
                            out.push_str("/>");
                        }
                    }
                    Err(_) => {
                        self.unavailable.insert(nid.clone());
                        self.placeholder(out, prot.width_mm, prot.height_mm);
                    }
                }
                self.emit_shader_over(out, &node, local, 1.5, None);
                out.push_str("</g>");
            }
            SceneNode::DataPlot(plot) => {
                let wf = self.world_flipped(nid, &node);
                let _ = write!(
                    out,
                    "<g id=\"{}\" transform=\"{}\"{op} data-node-type=\"data_plot\">",
                    esc(&eid),
                    matrix(&wf)
                );
                let local = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: plot.width_mm,
                    h: plot.height_mm,
                };
                self.emit_shader_under(out, &node, local, 1.0);
                out.push_str(&figsmith_core::data_plot::render_data_plot_svg(plot));
                self.emit_shader_over(out, &node, local, 1.0, None);
                out.push_str("</g>");
            }
            SceneNode::Microplate(p) => {
                let wf = self.world_flipped(nid, &node);
                let fmt = PlateFormat::from_well_count(p.format as usize).unwrap_or(PlateFormat::W96);
                let scale = p.width_mm / PLATE_WIDTH_MM;
                let w = p.width_mm;
                let h = PLATE_HEIGHT_MM * scale;
                let local = BoxMm { x: 0.0, y: 0.0, w, h };
                let _ = write!(
                    out,
                    "<g id=\"{}\" transform=\"{}\"{op} data-bio-kind=\"microplate\" data-bio-format=\"{}\">",
                    esc(&eid),
                    matrix(&wf),
                    fmt.well_count()
                );
                self.emit_shader_under(out, &node, local, 2.5 * scale);
                let stroke = self.doc.theme.stroke.as_str().to_owned();
                let ch = 4.0 * scale;
                let rr = 2.5 * scale;
                // ANSI/SLAS 1-2004 footprint with chamfered A1 corner (`figsmith_bio::microplate`).
                let _ = write!(
                    out,
                    "<path d=\"M{ch} 0L{wrr} 0Q{w} 0 {w} {rr}L{w} {hrr}Q{w} {h} {wrr} {h}L{rr} {h}Q0 {h} 0 {hrr}L0 {ch}Z\" fill=\"#FBFCFD\" stroke=\"{stroke}\" stroke-width=\"{}\"/>",
                    n(0.5 * MM_PER_PT),
                    ch = n(ch),
                    wrr = n(w - rr),
                    w = n(w),
                    rr = n(rr),
                    hrr = n(h - rr),
                    h = n(h),
                );

                // Row (A..H / A..P) and column (1..12 / 1..24) headers using SLAS offsets.
                let well_size = fmt.well_size_mm() * scale;
                let rad = well_size / 2.0;
                let fs = (0.42 * fmt.pitch_mm()).min(3.4) * scale;
                let (a1x, a1y) = fmt.a1_offset_mm();
                let lx = (a1x * scale - rad) * 0.5;
                let ly = (a1y * scale - rad) * 0.5;
                let rows = fmt.rows();
                let cols = fmt.cols();
                for r_idx in 0..rows {
                    let (_, cy_mm) = fmt.well_center_mm(r_idx, 0);
                    let _ = write!(
                        out,
                        "<text x=\"{}\" y=\"{}\" font-family=\"{DEFAULT_FONT_STACK}\" font-weight=\"bold\" font-size=\"{}\" text-anchor=\"middle\" dominant-baseline=\"central\" fill=\"{stroke}\">{}</text>",
                        n(lx),
                        n(cy_mm * scale),
                        n(fs),
                        esc(&row_label(r_idx))
                    );
                }
                for c_idx in 0..cols {
                    let (cx_mm, _) = fmt.well_center_mm(0, c_idx);
                    let _ = write!(
                        out,
                        "<text x=\"{}\" y=\"{}\" font-family=\"{DEFAULT_FONT_STACK}\" font-weight=\"bold\" font-size=\"{}\" text-anchor=\"middle\" dominant-baseline=\"central\" fill=\"{stroke}\">{}</text>",
                        n(cx_mm * scale),
                        n(ly),
                        n(fs),
                        c_idx + 1
                    );
                }

                // Resolve continuous OKLab color ramp (`colorEncoding == Continuous` or `colorRamp`).
                let is_continuous = p.color_encoding == Some(MicroplateColorEncoding::Continuous)
                    || (p.color_ramp.is_some()
                        && p.wells.iter().any(|w| w.status == WellStatus::Ok && w.value.is_some()));
                let (obs_min, obs_max) = p
                    .wells
                    .iter()
                    .filter(|w| w.status == WellStatus::Ok)
                    .filter_map(|w| w.value.filter(|v| v.is_finite()))
                    .fold((f64::INFINITY, f64::NEG_INFINITY), |(lo, hi), v| {
                        (lo.min(v), hi.max(v))
                    });
                let low_hex = p
                    .color_ramp
                    .as_ref()
                    .map(|r| r.low.clone())
                    .unwrap_or_else(|| HexColor::new("#FFFFFF").expect("hex"));
                let high_hex = p
                    .color_ramp
                    .as_ref()
                    .map(|r| r.high.clone())
                    .unwrap_or_else(|| self.doc.theme.slots[0].clone());
                let vmin = p
                    .color_ramp
                    .as_ref()
                    .and_then(|r| r.min)
                    .or_else(|| obs_min.is_finite().then_some(obs_min))
                    .unwrap_or(0.0);
                let vmax = p
                    .color_ramp
                    .as_ref()
                    .and_then(|r| r.max)
                    .or_else(|| obs_max.is_finite().then_some(obs_max))
                    .unwrap_or(1.0);
                let (vmin, vmax) = if vmin <= vmax { (vmin, vmax) } else { (vmax, vmin) };

                let slot1 = self.doc.theme.slots[0].as_str().to_owned();
                let well_sw = n(0.25 * MM_PER_PT);
                let is_square = fmt.square_wells();
                for (i, well) in p.wells.iter().enumerate() {
                    let (row, col) = (i / cols, i % cols);
                    if row >= rows || col >= cols {
                        break;
                    }
                    let (cx_mm, cy_mm) = fmt.well_center_mm(row, col);
                    let cx = cx_mm * scale;
                    let cy = cy_mm * scale;
                    let fill = match (well.status, &well.fill) {
                        (WellStatus::Ok, Some(f)) => self.paint(f),
                        (WellStatus::Ok, None) if is_continuous => {
                            if let Some(val) = well.value.filter(|v| v.is_finite()) {
                                let t = if (vmax - vmin).abs() > 1e-12 {
                                    ((val - vmin) / (vmax - vmin)).clamp(0.0, 1.0)
                                } else {
                                    0.5
                                };
                                oklab_lerp_hex(&low_hex, &high_hex, t).as_str().to_owned()
                            } else {
                                "#F3F5F7".to_owned()
                            }
                        }
                        (WellStatus::Ok, None) => slot1.clone(),
                        (WellStatus::Overflow, _) => "#F6C343".to_owned(),
                        _ => "#FFFFFF".to_owned(),
                    };
                    if is_square {
                        let _ = write!(
                            out,
                            "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" rx=\"{}\" fill=\"{fill}\" stroke=\"{stroke}\" stroke-width=\"{well_sw}\"/>",
                            n(cx - rad),
                            n(cy - rad),
                            n(well_size),
                            n(well_size),
                            n(0.25 * well_size),
                        );
                    } else {
                        let _ = write!(
                            out,
                            "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{fill}\" stroke=\"{stroke}\" stroke-width=\"{well_sw}\"/>",
                            n(cx),
                            n(cy),
                            n(rad),
                        );
                    }
                    match well.status {
                        WellStatus::Overflow => {
                            let _ = write!(
                                out,
                                "<path d=\"M{} {}L{} {}M{} {}L{} {}\" stroke=\"{stroke}\" stroke-width=\"{well_sw}\" fill=\"none\"/>",
                                n(cx - rad * 0.7),
                                n(cy + rad * 0.2),
                                n(cx - rad * 0.2),
                                n(cy - rad * 0.7),
                                n(cx - rad * 0.2),
                                n(cy + rad * 0.7),
                                n(cx + rad * 0.7),
                                n(cy - rad * 0.2),
                            );
                        }
                        WellStatus::Undetermined => {
                            let _ = write!(
                                out,
                                "<path d=\"M{} {}L{} {}M{} {}L{} {}\" stroke=\"{stroke}\" stroke-width=\"{well_sw}\" fill=\"none\"/>",
                                n(cx - rad * 0.6),
                                n(cy - rad * 0.6),
                                n(cx + rad * 0.6),
                                n(cy + rad * 0.6),
                                n(cx - rad * 0.6),
                                n(cy + rad * 0.6),
                                n(cx + rad * 0.6),
                                n(cy - rad * 0.6),
                            );
                        }
                        _ => {}
                    }
                }

                // Emit continuous OKLab colorbar + units legend when requested (`R14-M6`, `C1-M04`).
                if p.show_colorbar == Some(true) && is_continuous {
                    self.paint_seq += 1;
                    let grad_id = format!("figsmith-paint-{}", self.paint_seq);
                    let _ = write!(
                        self.defs,
                        "<linearGradient id=\"{grad_id}\" x1=\"0\" y1=\"0\" x2=\"0\" y2=\"1\">"
                    );
                    const STOPS: usize = 8;
                    for si in 0..=STOPS {
                        let frac = si as f64 / STOPS as f64;
                        let col = oklab_lerp_hex(&low_hex, &high_hex, 1.0 - frac);
                        let _ = write!(
                            self.defs,
                            "<stop offset=\"{}%\" stop-color=\"{}\"/>",
                            n(frac * 100.0),
                            col.as_str()
                        );
                    }
                    self.defs.push_str("</linearGradient>");
                    let cb_x = w + (2.5 * scale).max(1.2);
                    let cb_y = h * 0.14;
                    let cb_w = (3.5 * scale).max(1.8);
                    let cb_h = h * 0.72;
                    let tick_fs = (fs * 0.95).max(1.4);
                    let _ = write!(
                        out,
                        "<g data-microplate-colorbar=\"true\"><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"url(#{grad_id})\" stroke=\"{stroke}\" stroke-width=\"{well_sw}\"/>",
                        n(cb_x),
                        n(cb_y),
                        n(cb_w),
                        n(cb_h),
                    );
                    if let Some(units) = p.units.as_deref().map(str::trim).filter(|u| !u.is_empty()) {
                        let _ = write!(
                            out,
                            "<text x=\"{}\" y=\"{}\" font-family=\"{DEFAULT_FONT_STACK}\" font-weight=\"bold\" font-size=\"{}\" text-anchor=\"start\" fill=\"{stroke}\">{}</text>",
                            n(cb_x),
                            n((cb_y - tick_fs * 0.45).max(tick_fs)),
                            n(tick_fs),
                            esc(units)
                        );
                    }
                    let tx = cb_x + cb_w + (1.0 * scale).max(0.6);
                    let _ = write!(
                        out,
                        "<text x=\"{}\" y=\"{}\" font-family=\"{DEFAULT_FONT_STACK}\" font-size=\"{}\" text-anchor=\"start\" dominant-baseline=\"hanging\" fill=\"{stroke}\">{}</text>",
                        n(tx),
                        n(cb_y),
                        n(tick_fs),
                        esc(&trim_num(vmax))
                    );
                    let _ = write!(
                        out,
                        "<text x=\"{}\" y=\"{}\" font-family=\"{DEFAULT_FONT_STACK}\" font-size=\"{}\" text-anchor=\"start\" dominant-baseline=\"alphabetic\" fill=\"{stroke}\">{}</text></g>",
                        n(tx),
                        n(cb_y + cb_h),
                        n(tick_fs),
                        esc(&trim_num(vmin))
                    );
                }

                self.emit_shader_over(out, &node, local, 2.5 * scale, None);
                out.push_str("</g>");
            }
            SceneNode::Labware(l) => {
                let wf = self.world_flipped(nid, &node);
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(&eid), matrix(&wf));
                let (w, h) = (l.width_mm, l.height_mm);
                let lab_local = BoxMm { x: 0.0, y: 0.0, w, h };
                self.emit_shader_under(out, &node, lab_local, 1.0);
                let stroke = self.doc.theme.stroke.as_str().to_owned();
                let liquid = self.paint(&l.liquid);
                let sw = n(0.5 * MM_PER_PT);
                let frac = l.fraction.clamp(0.0, 1.0);
                // Keep Dish liquid fill strictly inside the dish bowl `[0.5*h, h]` (`R05-M07`).
                let level = if l.kind == LabwareKind::Dish {
                    h - (h * 0.5) * frac * 0.9
                } else {
                    h - h * frac * 0.9
                };
                // Clamp short-tube bottom arc start so `b >= 0.0` when `h < w/2` (`R05-M07`).
                let outline = match l.kind {
                    LabwareKind::Tube => format!(
                        "M0 0L{w} 0L{w} {b}Q{w} {h} {cx} {h}Q0 {h} 0 {b}Z",
                        w = n(w),
                        b = n((h - w / 2.0).max(0.0)),
                        h = n(h),
                        cx = n(w / 2.0)
                    ),
                    LabwareKind::Flask => format!(
                        "M{a} 0L{b} 0L{b} {neck}L{w} {h}L0 {h}L{a} {neck}Z",
                        a = n(w * 0.35),
                        b = n(w * 0.65),
                        neck = n(h * 0.35),
                        w = n(w),
                        h = n(h)
                    ),
                    LabwareKind::Beaker => format!(
                        "M0 0L{w} 0L{w} {h}L0 {h}Z",
                        w = n(w),
                        h = n(h)
                    ),
                    LabwareKind::Syringe => format!(
                        "M{a} 0L{b} 0L{b} {bh}L{c} {bh}L{c} {h}L{d} {h}L{d} {bh}L{a} {bh}Z",
                        a = n(w * 0.2),
                        b = n(w * 0.8),
                        bh = n(h * 0.85),
                        c = n(w * 0.55),
                        d = n(w * 0.45),
                        h = n(h)
                    ),
                    LabwareKind::Dish => format!(
                        "M0 {t}L{w} {t}L{w} {h}L0 {h}Z",
                        t = n(h * 0.5),
                        w = n(w),
                        h = n(h)
                    ),
                };
                self.clip_seq += 1;
                let cid = format!("figsmith-clip-{}", self.clip_seq);
                // Referenced INSIDE `<g transform="matrix(&wf)">`, so `<clipPath>` MUST stay in
                // local coordinates without applying `world` a second time (`R14-F2`, `R05-F-05`)!
                let _ = write!(self.defs, "<clipPath id=\"{cid}\"><path d=\"{outline}\"/></clipPath>");
                if l.kind == LabwareKind::Syringe {
                    if frac > 0.0 {
                        let travel = h * 0.85 * (1.0 - frac);
                        let _ = write!(
                            out,
                            "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{liquid}\" clip-path=\"url(#{cid})\"/>",
                            n(w * 0.2),
                            n(travel),
                            n(w * 0.6),
                            n(h * 0.85 - travel)
                        );
                    }
                } else if frac > 0.0 {
                    let _ = write!(
                        out,
                        "<g clip-path=\"url(#{cid})\"><rect x=\"0\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{liquid}\"/></g>",
                        n(level),
                        n(w),
                        n(h - level)
                    );
                }
                let _ = write!(
                    out,
                    "<path d=\"{outline}\" fill=\"none\" stroke=\"{stroke}\" stroke-width=\"{sw}\" stroke-linejoin=\"round\"/>"
                );
                self.emit_shader_over(out, &node, lab_local, 1.0, None);
                out.push_str("</g>");
            }
            SceneNode::Text(t) => {
                // A guide path lives in page space, so text following one does too.
                let mut rail = String::new();
                let (m, k, guide) = match self.geom.guide_path(self.doc, t) {
                    Some(segs) => {
                        self.guide_seq += 1;
                        let id = format!("figsmith-textpath-{}", self.guide_seq);
                        rail = format!("<path id=\"{id}\" d=\"{}\"/>", svg_d(&segs));
                        let offset = t.path_offset.unwrap_or(0.0);
                        (Affine::IDENTITY, world.mean_scale(), Some(Guide { id, offset }))
                    }
                    None => (self.world_flipped(nid, &node), 1.0, None),
                };
                let lines = match self.geom.text_lines.get(nid) {
                    _ if guide.is_some() => vec![path_runs(t)],
                    Some(l) => l.clone(),
                    None => explicit_lines(t),
                };
                let live = text_svg(t, &lines, guide.as_ref(), k, &self.doc.theme);
                let outlines = t.outlined.unwrap_or(false).then(|| {
                    let source = format!("<defs>{rail}</defs>{live}");
                    figsmith_export::svg::outline_text_markup(font_bundle(), &source)
                });
                // Only live text refers to the guide; outlines leave no use for it.
                let text = outlines.flatten().unwrap_or_else(|| {
                    self.defs.push_str(&rail);
                    live
                });
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(&eid), matrix(&m));
                if guide.is_none() {
                    if let Some(tb) = self.geom.local.get(nid).copied() {
                        self.emit_shader_under(out, &node, tb, 0.5);
                    }
                }
                out.push_str(&text);
                if guide.is_none() {
                    if let Some(tb) = self.geom.local.get(nid).copied() {
                        self.emit_shader_over(out, &node, tb, 0.5, None);
                    }
                }
                out.push_str("</g>");
            }
            SceneNode::Shape(s) => {
                let wf = self.world_flipped(nid, &node);
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(&eid), matrix(&wf));
                let local = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: s.width_mm,
                    h: s.height_mm,
                };
                let corner_r = s.corner_radius_mm.unwrap_or(s.radius_mm);
                let shader_r = match s.kind {
                    ShapeKind::Ellipse => s.width_mm.min(s.height_mm) / 2.0,
                    _ => corner_r,
                };
                self.emit_shader_under(out, &node, local, shader_r);
                let fill = match s.kind {
                    ShapeKind::Line | ShapeKind::Bracket => "none".into(),
                    _ => self.fill(&s.fill, &s.fill_gradient, &s.fill_pattern, Some(local), &wf),
                };
                let extra_d = match &s.extra_strokes {
                    Some(_) => svg_d(&shape_segs(s)),
                    None => String::new(),
                };
                self.extra_strokes(out, &extra_d, &s.extra_strokes, true, ("round", "round"));
                let stroke = if s.stroke_pt > 0.0 {
                    s.stroke.as_ref().map(|p| self.paint(p))
                } else {
                    None
                };
                let sattr = match &stroke {
                    Some(c) => {
                        let sw = s.stroke_pt * MM_PER_PT;
                        let dash = if let Some(d) = s.dash.as_ref().filter(|d| !d.is_empty()) {
                            let parts: Vec<String> = d.iter().map(|v| n(*v)).collect();
                            format!(" stroke-dasharray=\"{}\"", parts.join(" "))
                        } else {
                            match s.stroke_dash {
                                Some(StrokeDash::Dashed) => {
                                    format!(" stroke-dasharray=\"{} {}\"", n(sw * 3.0), n(sw * 2.0))
                                }
                                Some(StrokeDash::Dotted) => {
                                    format!(" stroke-dasharray=\"{} {}\"", n(sw), n(sw * 2.0))
                                }
                                Some(StrokeDash::Solid) | None => String::new(),
                            }
                        };
                        format!(" stroke=\"{c}\" stroke-width=\"{}\"{dash}", n(sw))
                    }
                    None => String::new(),
                };
                let _ = corner_r;
                match s.kind {
                    ShapeKind::Rect => {
                        let _ = write!(
                            out,
                            "<rect x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" rx=\"{}\" fill=\"{fill}\"{sattr}/>",
                            n(s.width_mm),
                            n(s.height_mm),
                            n(corner_r)
                        );
                    }
                    ShapeKind::Ellipse => {
                        let _ = write!(
                            out,
                            "<ellipse cx=\"{}\" cy=\"{}\" rx=\"{}\" ry=\"{}\" fill=\"{fill}\"{sattr}/>",
                            n(s.width_mm / 2.0),
                            n(s.height_mm / 2.0),
                            n(s.width_mm / 2.0),
                            n(s.height_mm / 2.0)
                        );
                    }
                    ShapeKind::Line => {
                        let _ = write!(
                            out,
                            "<path d=\"M0 0L{} {}\" fill=\"none\"{sattr} stroke-linecap=\"round\"/>",
                            n(s.width_mm),
                            n(s.height_mm)
                        );
                    }
                    ShapeKind::Polygon => {
                        let d = polygon_d(s.sides.unwrap_or(6), s.width_mm, s.height_mm);
                        let _ = write!(
                            out,
                            "<path d=\"{d}\" fill=\"{fill}\"{sattr} stroke-linejoin=\"round\"/>"
                        );
                    }
                    ShapeKind::Star => {
                        let d = star_d(
                            s.sides.unwrap_or(5),
                            s.inner_radius_ratio.unwrap_or(0.45),
                            s.width_mm,
                            s.height_mm,
                        );
                        let _ = write!(
                            out,
                            "<path d=\"{d}\" fill=\"{fill}\"{sattr} stroke-linejoin=\"round\"/>"
                        );
                    }
                    ShapeKind::Callout => {
                        let d = callout_d(
                            s.width_mm,
                            s.height_mm,
                            if corner_r > 0.0 { corner_r } else { 2.5 },
                        );
                        let _ = write!(
                            out,
                            "<path d=\"{d}\" fill=\"{fill}\"{sattr} stroke-linejoin=\"round\"/>"
                        );
                    }
                    ShapeKind::Bracket => {
                        let d = bracket_curly_d(s.width_mm, s.height_mm);
                        let _ = write!(
                            out,
                            "<path d=\"{d}\" fill=\"none\"{sattr} stroke-linecap=\"round\" stroke-linejoin=\"round\"/>"
                        );
                    }
                }
                self.extra_strokes(out, &extra_d, &s.extra_strokes, false, ("round", "round"));
                let shape_outline = if !matches!(s.kind, ShapeKind::Line | ShapeKind::Bracket) {
                    Some(shape_segs(s))
                } else {
                    None
                };
                self.emit_shader_over(out, &node, local, shader_r, shape_outline.as_deref());
                out.push_str("</g>");
            }
            SceneNode::VectorPath(vp) => {
                if vp.anchors.is_empty() {
                    return;
                }
                let wf = self.world_flipped(nid, &node);
                let d: String = vp
                    .contours()
                    .map(|(anchors, closed)| vector_path_d(anchors, closed))
                    .collect();
                let fill = self.fill(
                    &vp.fill,
                    &vp.fill_gradient,
                    &vp.fill_pattern,
                    vp.local_bounds(),
                    &wf,
                );
                let caps = (
                    vp.line_cap.map_or("round", |x| x.as_str()),
                    vp.line_join.map_or("round", |x| x.as_str()),
                );
                let stroke = if vp.stroke_pt > 0.0 {
                    vp.stroke.as_ref().map(|p| self.paint(p))
                } else {
                    None
                };
                let sw = vp.stroke_pt * MM_PER_PT;
                let _ = write!(
                    out,
                    "<g id=\"{}\" transform=\"{}\"{op}>",
                    esc(&eid),
                    matrix(&wf)
                );
                let vp_local = vp.local_bounds();
                if let Some(lb) = vp_local {
                    self.emit_shader_under(out, &node, lb, 0.5);
                }
                self.extra_strokes(out, &d, &vp.extra_strokes, true, caps);
                let has_var_width = vp.width_profile.as_ref().is_some_and(|w| !w.is_empty())
                    || vp.nib_angle_deg.is_some();
                if has_var_width {
                    if fill != "none" {
                        let _ = write!(out, "<path d=\"{d}\" fill=\"{fill}\"");
                        if vp.is_evenodd() {
                            out.push_str(" fill-rule=\"evenodd\"");
                        }
                        out.push_str(" stroke=\"none\"/>");
                    }
                    if let Some(c) = &stroke {
                        let profile = match &vp.width_profile {
                            Some(stops) if !stops.is_empty() => figsmith_geom::WidthProfile::new(
                                stops.iter().map(|s| s.to_geom()).collect(),
                            ),
                            _ => figsmith_geom::WidthProfile::uniform(sw),
                        };
                        let stroke_opts = figsmith_geom::StrokeOptions {
                            join: match vp.line_join {
                                Some(PathLineJoin::Miter) => figsmith_geom::StrokeJoin::Miter,
                                Some(PathLineJoin::Bevel) => figsmith_geom::StrokeJoin::Bevel,
                                _ => figsmith_geom::StrokeJoin::Round,
                            },
                            cap: match vp.line_cap {
                                Some(PathLineCap::Butt) => figsmith_geom::StrokeCap::Butt,
                                Some(PathLineCap::Square) => figsmith_geom::StrokeCap::Square,
                                _ => figsmith_geom::StrokeCap::Round,
                            },
                            nib_angle_deg: vp.nib_angle_deg,
                            ..figsmith_geom::StrokeOptions::default()
                        };
                        let dash_slice = vp.dash.as_deref().filter(|da| !da.is_empty());
                        let dash_attr = dash_slice.map(|da| {
                            let parts: Vec<String> = da.iter().map(|v| n(*v)).collect();
                            format!(" stroke-dasharray=\"{}\"", parts.join(" "))
                        });
                        let mut expanded_any = false;
                        if let Ok(prof) = profile {
                            for (anchors, closed) in vp.contours() {
                                let bp = segs_to_bezpath(&vector_path_segs(anchors, closed));
                                if let Some(dash) = dash_slice {
                                    // Pure-vector dash splitting along arc length with sliced width profile (`R14-M6`).
                                    let pieces = dash_bezpath(&bp, dash);
                                    for (sub_bp, t0, t1) in pieces {
                                        let sub_prof = slice_width_profile(&prof, t0, t1)
                                            .unwrap_or_else(|| prof.clone());
                                        if let Ok(expanded) =
                                            figsmith_geom::width::expand_stroke_with_profile(
                                                &sub_bp,
                                                &sub_prof,
                                                &stroke_opts,
                                            )
                                        {
                                            let exp_d = svg_d(&bezpath_to_segs(&expanded));
                                            if !exp_d.is_empty() {
                                                let _ = write!(
                                                    out,
                                                    "<path data-variable-width=\"true\" data-dashed=\"true\" d=\"{exp_d}\" fill=\"{c}\" stroke=\"none\"/>"
                                                );
                                                expanded_any = true;
                                            }
                                        }
                                    }
                                } else if let Ok(expanded) =
                                    figsmith_geom::width::expand_stroke_with_profile(
                                        &bp,
                                        &prof,
                                        &stroke_opts,
                                    )
                                {
                                    let exp_d = svg_d(&bezpath_to_segs(&expanded));
                                    if !exp_d.is_empty() {
                                        let _ = write!(
                                            out,
                                            "<path data-variable-width=\"true\" d=\"{exp_d}\" fill=\"{c}\" stroke=\"none\"/>"
                                        );
                                        expanded_any = true;
                                    }
                                }
                            }
                        }
                        if !expanded_any {
                            let (cap, join) = caps;
                            let da = dash_attr.as_deref().unwrap_or("");
                            let _ = write!(
                                out,
                                "<path d=\"{d}\" fill=\"none\" stroke=\"{c}\" stroke-width=\"{}\" stroke-linecap=\"{cap}\" stroke-linejoin=\"{join}\"{da}/>",
                                n(sw)
                            );
                        }
                    }
                } else {
                    let _ = write!(out, "<path d=\"{d}\" fill=\"{fill}\"");
                    if vp.is_evenodd() {
                        out.push_str(" fill-rule=\"evenodd\"");
                    }
                    match &stroke {
                        Some(c) => {
                            let (cap, join) = caps;
                            let _ = write!(
                                out,
                                " stroke=\"{c}\" stroke-width=\"{}\" stroke-linecap=\"{cap}\" stroke-linejoin=\"{join}\"",
                                n(sw)
                            );
                            if let Some(dash) = vp.dash.as_ref().filter(|d| !d.is_empty()) {
                                let parts: Vec<String> = dash.iter().map(|v| n(*v)).collect();
                                let _ = write!(out, " stroke-dasharray=\"{}\"", parts.join(" "));
                            }
                        }
                        None => {
                            out.push_str(" stroke=\"none\"");
                        }
                    }
                    out.push_str("/>");
                }
                self.extra_strokes(out, &d, &vp.extra_strokes, false, caps);
                if !self.strokes_only && !vp.closed && vp.anchors.len() >= 2 {
                    if let Some(c) = &stroke {
                        let marker_scale = (sw * 3.2).max(1.2);
                        if let Some(marker) = vp.marker_start.filter(|m| *m != StrokeMarker::None)
                        {
                            let a0 = &vp.anchors[0];
                            let a1 = &vp.anchors[1];
                            let tip_pt = [a0.x, a0.y];
                            let from_pt = match (a0.out_x, a0.out_y) {
                                (Some(ox), Some(oy)) if (ox - a0.x).hypot(oy - a0.y) > 1e-4 => {
                                    [ox, oy]
                                }
                                _ => match (a1.in_x, a1.in_y) {
                                    (Some(ix), Some(iy))
                                        if (ix - a0.x).hypot(iy - a0.y) > 1e-4 =>
                                    {
                                        [ix, iy]
                                    }
                                    _ => [a1.x, a1.y],
                                },
                            };
                            emit_vector_marker(out, marker, from_pt, tip_pt, marker_scale, c, sw);
                        }
                        if let Some(marker) = vp.marker_end.filter(|m| *m != StrokeMarker::None) {
                            let last = &vp.anchors[vp.anchors.len() - 1];
                            let prev = &vp.anchors[vp.anchors.len() - 2];
                            let tip_pt = [last.x, last.y];
                            let from_pt = match (last.in_x, last.in_y) {
                                (Some(ix), Some(iy))
                                    if (ix - last.x).hypot(iy - last.y) > 1e-4 =>
                                {
                                    [ix, iy]
                                }
                                _ => match (prev.out_x, prev.out_y) {
                                    (Some(ox), Some(oy))
                                        if (ox - last.x).hypot(oy - last.y) > 1e-4 =>
                                    {
                                        [ox, oy]
                                    }
                                    _ => [prev.x, prev.y],
                                },
                            };
                            emit_vector_marker(out, marker, from_pt, tip_pt, marker_scale, c, sw);
                        }
                    }
                }
                if let Some(lb) = vp_local {
                    let vp_outline = vp.closed.then(|| vector_path_segs(&vp.anchors, true));
                    self.emit_shader_over(out, &node, lb, 0.5, vp_outline.as_deref());
                }
                out.push_str("</g>");
            }
            SceneNode::LinkedPanel(p) => {
                // Marks paint above the panel, outside its transform; both share one opacity group.
                let marked = p.zoom_source.is_some() && !op.is_empty();
                if marked {
                    let _ = write!(out, "<g{op}>");
                }
                let own = if marked { "" } else { op.as_str() };
                let wf = self.world_flipped(nid, &node);
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{own}>", esc(&eid), matrix(&wf));
                let lp_local = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: p.width_mm,
                    h: p.height_mm,
                };
                self.emit_shader_under(out, &node, lp_local, p.clip_radius_mm.unwrap_or(0.0));
                let clip = panel_clip(p);
                if let Some(segs) = &clip {
                    // Referenced inside the panel's transform, hence local coordinates.
                    let id = self.clip_path(segs, false);
                    let _ = write!(out, "<g clip-path=\"url(#{id})\">");
                }
                // The crop magnifies the artwork; the clip above trims what falls outside.
                let at = crop_placement(p.crop_rect.as_ref(), p.width_mm, p.height_mm);
                let ev = self
                    .doc
                    .provenance
                    .get(&p.source_id)
                    .and_then(|s| s.current())
                    .cloned();
                let bytes = ev.as_ref().and_then(|e| self.media_bytes(nid, &e.media.sha256));
                match (ev, bytes) {
                    (Some(e), Some(b)) if e.media.mime == Mime::Png => {
                        let data = base64::engine::general_purpose::STANDARD.encode(&b);
                        let _ = write!(out, "<image x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" preserveAspectRatio=\"none\" href=\"data:image/png;base64,{data}\"/>",
                            n(at.x), n(at.y), n(at.w), n(at.h));
                    }
                    (Some(e), Some(b)) if e.media.mime == Mime::Svg => {
                        let raw_svg = String::from_utf8_lossy(&b);
                        let cfg = figsmith_core::figsmith_svg::firewall::FirewallConfig {
                            allow_embedded_raster: true,
                            max_raw_bytes: 48 * 1024 * 1024,
                            ..Default::default()
                        };
                        match figsmith_core::figsmith_svg::firewall::sanitize_and_validate(&raw_svg, &cfg)
                            .ok()
                            .and_then(|clean| {
                                let prefix =
                                    self.ids.content(&eid, &clean.clean_xml, &self.doc.nodes);
                                svg_inner(&clean.clean_xml, &eid, &prefix)
                            })
                        {
                            Some((body, mut vb)) => {
                                if let Some(c) = p.crop_rect {
                                    vb = [
                                        vb[0] + c.x * vb[2],
                                        vb[1] + c.y * vb[3],
                                        c.w * vb[2],
                                        c.h * vb[3],
                                    ];
                                }
                                // Uniform aspect-preserving scaling (`P0-FS-1`): never stretch linked SVGs non-uniformly.
                                let _ = write!(
                                    out,
                                    "<svg x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" viewBox=\"{} {} {} {}\" preserveAspectRatio=\"xMidYMid meet\">{body}</svg>",
                                    n(p.width_mm),
                                    n(p.height_mm),
                                    n(vb[0]),
                                    n(vb[1]),
                                    n(vb[2]),
                                    n(vb[3]),
                                );
                            }
                            None => {
                                self.unavailable.insert(nid.clone());
                                self.placeholder(out, p.width_mm, p.height_mm);
                            }
                        }
                    }
                    _ => {
                        self.unavailable.insert(nid.clone());
                        self.placeholder(out, p.width_mm, p.height_mm);
                    }
                }
                if clip.is_some() {
                    out.push_str("</g>");
                }
                self.emit_shader_over(
                    out,
                    &node,
                    lp_local,
                    p.clip_radius_mm.unwrap_or(0.0),
                    clip.as_deref(),
                );
                out.push_str("</g>");
                let outer = self.opacity;
                self.opacity *= opacity;
                self.zoom_marks(out, nid, p);
                self.opacity = outer;
                if marked {
                    out.push_str("</g>");
                }
            }
            SceneNode::Connector(c) => {
                let Some(route) = self.geom.routes.get(nid).cloned() else {
                    return;
                };
                if route.len() < 2 {
                    return;
                }
                let color = self.paint(&c.stroke);
                let w = c.stroke_pt * MM_PER_PT;
                let route_segs = self.geom.route_paths.get(nid).cloned();
                let is_curve = c.route == figsmith_core::schema::Route::Curve && route.len() == 4;
                let (d, first, start_dir, last, end_dir) =
                    if let Some(segs) = route_segs.as_deref() {
                        let (f, sd, l, ed) = route_seg_endpoints(segs, &route);
                        (svg_d(segs), f, sd, l, ed)
                    } else {
                        let mut d = format!("M{} {}", n(route[0][0]), n(route[0][1]));
                        if is_curve {
                            let _ = write!(
                                d,
                                "C{} {} {} {} {} {}",
                                n(route[1][0]),
                                n(route[1][1]),
                                n(route[2][0]),
                                n(route[2][1]),
                                n(route[3][0]),
                                n(route[3][1])
                            );
                        } else {
                            for p in &route[1..] {
                                let _ = write!(d, "L{} {}", n(p[0]), n(p[1]));
                            }
                        }
                        let last = route[route.len() - 1];
                        let prev = route[route.len() - 2];
                        let end_dir = [last[0] - prev[0], last[1] - prev[1]];
                        let first = route[0];
                        let second = route[1];
                        let start_dir = [first[0] - second[0], first[1] - second[1]];
                        (d, first, start_dir, last, end_dir)
                    };
                let dash = if c.kind == ConnectorKind::Transport {
                    format!(" stroke-dasharray=\"{} {}\"", n(w * 4.0), n(w * 3.0))
                } else {
                    String::new()
                };
                let _ = write!(out, "<g id=\"{}\"{op}><path d=\"{d}\" fill=\"none\" stroke=\"{color}\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"{dash}/>",
                    esc(&eid), n(w));
                match c.kind {
                    ConnectorKind::Activation | ConnectorKind::Transport => tip(out, last, end_dir, "arrow", w, &color),
                    ConnectorKind::Inhibition => tip(out, last, end_dir, "bar", w, &color),
                    ConnectorKind::Catalysis => tip(out, last, end_dir, "circle", w, &color),
                    ConnectorKind::Binding => {}
                    ConnectorKind::Bidirectional => {
                        tip(out, last, end_dir, "arrow", w, &color);
                        tip(out, first, start_dir, "arrow", w, &color);
                    }
                    ConnectorKind::Stimulation => tip(out, last, end_dir, "open_arrow", w, &color),
                    ConnectorKind::Modulation => tip(out, last, end_dir, "open_diamond", w, &color),
                    ConnectorKind::NecessaryStimulation => {
                        tip(out, last, end_dir, "necessary_stimulation", w, &color)
                    }
                }
                // Render optional connector badge pill at path midpoint (`R14-M6`).
                if let Some(badge) = c.badge.as_deref().map(str::trim).filter(|s| !s.is_empty()) {
                    let mid = route_midpoint(route_segs.as_deref(), &route, is_curve);
                    let em = 6.0 * MM_PER_PT;
                    let bw = (badge.chars().count() as f64 * em * 0.62 + 1.8).max(3.6);
                    let bh = em + 1.4;
                    let bg = self
                        .doc
                        .artboard
                        .background_hex
                        .effective_hex(self.doc.theme.palette_id);
                    let _ = write!(
                        out,
                        "<g data-connector-badge=\"true\"><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" rx=\"{}\" fill=\"{}\" stroke=\"{color}\" stroke-width=\"{}\"/><text x=\"{}\" y=\"{}\" font-family=\"{DEFAULT_FONT_STACK}\" font-weight=\"bold\" font-size=\"{}\" text-anchor=\"middle\" dominant-baseline=\"central\" fill=\"{color}\">{}</text></g>",
                        n(mid[0] - bw * 0.5),
                        n(mid[1] - bh * 0.5),
                        n(bw),
                        n(bh),
                        n(bh * 0.45),
                        bg.as_str(),
                        n(w.max(0.35 * MM_PER_PT)),
                        n(mid[0]),
                        n(mid[1]),
                        n(em),
                        esc(badge)
                    );
                }
                out.push_str("</g>");
            }
            SceneNode::ScaleBar(b) => {
                let Some(bx) = scale_bar_local_box(self.doc, b) else {
                    return;
                };
                let pw = self.world(&b.panel_id);
                let ink = self.paint(&b.ink);
                let sw = b.stroke_pt * MM_PER_PT;
                let label = format!("{} {}", trim_num(match b.unit {
                    figsmith_core::schema::ScaleUnit::Nm => b.length_um * 1000.0,
                    figsmith_core::schema::ScaleUnit::Um => b.length_um,
                    figsmith_core::schema::ScaleUnit::Mm => b.length_um / 1000.0,
                }), b.unit.as_str());
                let em = b.font_pt * MM_PER_PT;
                let below = matches!(b.corner, Corner::Tl | Corner::Tr);
                let (ly, ty) = if below {
                    (bx.y + sw / 2.0, bx.y + sw + em)
                } else {
                    (bx.y + bx.h - sw / 2.0, bx.y + em * 0.95)
                };
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}><path d=\"M{} {}L{} {}\" stroke=\"{ink}\" stroke-width=\"{}\" fill=\"none\"/><text x=\"{}\" y=\"{}\" font-family=\"{DEFAULT_FONT_STACK}\" font-size=\"{}\" text-anchor=\"middle\" fill=\"{ink}\">{}</text></g>",
                    esc(&eid), matrix(&pw), n(bx.x), n(ly), n(bx.x + bx.w), n(ly), n(sw), n(bx.x + bx.w / 2.0), n(ty), n(em), esc(&label));
            }
        }
    }
}

fn route_seg_endpoints(
    segs: &[Seg],
    fallback: &[[f64; 2]],
) -> ([f64; 2], [f64; 2], [f64; 2], [f64; 2]) {
    let mut first = fallback[0];
    let mut start_dir = [
        fallback[0][0] - fallback[1][0],
        fallback[0][1] - fallback[1][1],
    ];
    let mut last = fallback[fallback.len() - 1];
    let mut end_dir = [
        last[0] - fallback[fallback.len() - 2][0],
        last[1] - fallback[fallback.len() - 2][1],
    ];
    let mut cur = first;
    let mut got_start = false;
    for s in segs {
        match *s {
            Seg::M(p) => {
                if !got_start {
                    first = p;
                }
                cur = p;
            }
            Seg::L(p) => {
                let d = [p[0] - cur[0], p[1] - cur[1]];
                if !got_start && d[0].hypot(d[1]) > 1e-6 {
                    start_dir = [-d[0], -d[1]];
                    got_start = true;
                }
                if d[0].hypot(d[1]) > 1e-6 {
                    end_dir = d;
                }
                last = p;
                cur = p;
            }
            Seg::C(c1, c2, p) => {
                if !got_start {
                    let sd = if (c1[0] - cur[0]).hypot(c1[1] - cur[1]) > 1e-6 {
                        [cur[0] - c1[0], cur[1] - c1[1]]
                    } else {
                        [cur[0] - p[0], cur[1] - p[1]]
                    };
                    if sd[0].hypot(sd[1]) > 1e-6 {
                        start_dir = sd;
                        got_start = true;
                    }
                }
                let ed = if (p[0] - c2[0]).hypot(p[1] - c2[1]) > 1e-6 {
                    [p[0] - c2[0], p[1] - c2[1]]
                } else {
                    [p[0] - cur[0], p[1] - cur[1]]
                };
                if ed[0].hypot(ed[1]) > 1e-6 {
                    end_dir = ed;
                }
                last = p;
                cur = p;
            }
            Seg::Z => {}
        }
    }
    (first, start_dir, last, end_dir)
}

fn trim_num(v: f64) -> String {
    let s = format!("{v:.3}");
    s.trim_end_matches('0').trim_end_matches('.').to_owned()
}

/// Lower the document into a standalone SVG at physical size (mm user units).
pub fn lower(doc: &FigSmithDocV1, inputs: &RenderInputs<'_>) -> Result<Lowered, Failure> {
    let tree = figsmith_core::schema::validate(doc)?;
    let geom = SceneGeometry::build(doc, &tree, &ShapedMetrics);
    // Symbols and repeats render from their expansion; overlays keep addressing page nodes.
    let expanded = geom.expanded.as_deref();
    let w = doc.artboard.width_mm;
    let h = doc.artboard.height_mm;
    let mut em = Emitter {
        doc: expanded.map_or(doc, |x| &x.scene.doc),
        geom: expanded.map_or(&geom, |x| &x.geom),
        inputs,
        defs: String::new(),
        ids: ElementIds::default(),
        clip_seq: 0,
        paint_seq: 0,
        guide_seq: 0,
        frames: 0,
        opacity: 1.0,
        marks: String::new(),
        strokes_only: false,
        unavailable: BTreeSet::new(),
        quarantined: BTreeSet::new(),
    };
    let mut body = String::new();
    // Layer IDs are unique, and no node ID can enter their namespace.
    let layer_id = |l: &figsmith_core::schema::Layer| format!("layer-{}", l.id);
    em.ids.used.extend(doc.layers.iter().map(layer_id));
    for layer in &doc.layers {
        if !layer.visible {
            continue;
        }
        let _ = write!(body, "<g id=\"{}\">", esc(&layer_id(layer)));
        for r in &layer.roots {
            em.node(&mut body, r);
        }
        body.push_str("</g>");
    }
    // Overlays (preview only).
    match inputs.overlay {
        Overlay::None => {}
        Overlay::Bounds => {
            for nid in &tree.order {
                if let Some(b) = geom.bounds.get(nid) {
                    let _ = write!(body, "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"none\" stroke=\"#2563EB\" stroke-width=\"0.15\" stroke-dasharray=\"0.6 0.4\"/>",
                        n(b.x), n(b.y), n(b.w.max(0.01)), n(b.h.max(0.01)));
                }
            }
        }
        Overlay::Grid => {
            let mut x = 0.0;
            while x <= w + 1e-9 {
                let _ = write!(body, "<path d=\"M{} 0L{} {}\" stroke=\"#93C5FD\" stroke-width=\"0.1\" fill=\"none\"/>", n(x), n(x), n(h));
                x += 5.0;
            }
            let mut y = 0.0;
            while y <= h + 1e-9 {
                let _ = write!(body, "<path d=\"M0 {}L{} {}\" stroke=\"#93C5FD\" stroke-width=\"0.1\" fill=\"none\"/>", n(y), n(w), n(y));
                y += 5.0;
            }
        }
        Overlay::AuditHighlights => {
            if let Some(r) = inputs.report {
                for (f, color) in r
                    .errors
                    .iter()
                    .map(|f| (f, "#DC2626"))
                    .chain(r.warnings.iter().map(|f| (f, "#D97706")))
                {
                    if let Some(b) = f.bounds_mm {
                        let _ = write!(body, "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{color}\" fill-opacity=\"0.12\" stroke=\"{color}\" stroke-width=\"0.3\"/>",
                            n(b.x), n(b.y), n(b.w.max(0.2)), n(b.h.max(0.2)));
                    }
                }
            }
        }
    }
    let bleed = if doc.artboard.bleed_mm.is_finite() && doc.artboard.bleed_mm > 0.0 {
        doc.artboard.bleed_mm
    } else {
        0.0
    };
    let mut svg = String::with_capacity(body.len() + 512);
    if bleed > 0.0 {
        let total_w = w + 2.0 * bleed;
        let total_h = h + 2.0 * bleed;
        let _ = write!(
            svg,
            "<svg xmlns=\"http://www.w3.org/2000/svg\" version=\"1.1\" width=\"{}mm\" height=\"{}mm\" viewBox=\"{} {} {} {}\">",
            n(total_w),
            n(total_h),
            n(-bleed),
            n(-bleed),
            n(total_w),
            n(total_h)
        );
        if !em.defs.is_empty() {
            let _ = write!(svg, "<defs>{}</defs>", em.defs);
        }
        if !doc.artboard.background_hex.is_transparent() {
            let _ = write!(
                svg,
                "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\"/>",
                n(-bleed),
                n(-bleed),
                n(total_w),
                n(total_h),
                doc.artboard.background_hex.as_str()
            );
        }
    } else {
        let _ = write!(
            svg,
            "<svg xmlns=\"http://www.w3.org/2000/svg\" version=\"1.1\" width=\"{}mm\" height=\"{}mm\" viewBox=\"0 0 {} {}\">",
            n(w),
            n(h),
            n(w),
            n(h)
        );
        if !em.defs.is_empty() {
            let _ = write!(svg, "<defs>{}</defs>", em.defs);
        }
        if !doc.artboard.background_hex.is_transparent() {
            let _ = write!(
                svg,
                "<rect x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" fill=\"{}\"/>",
                n(w),
                n(h),
                doc.artboard.background_hex.as_str()
            );
        }
    }
    svg.push_str(&body);
    svg.push_str("</svg>\n");
    let page_ids = |ids: BTreeSet<Id>| -> Vec<Id> {
        let page = |id: Id| expanded.map_or_else(|| id.clone(), |x| x.scene.owner_of(&id).clone());
        ids.into_iter()
            .map(page)
            .collect::<BTreeSet<Id>>()
            .into_iter()
            .collect()
    };
    Ok(Lowered {
        svg,
        unavailable: page_ids(em.unavailable),
        quarantined: page_ids(em.quarantined),
    })
}

/// PDF/SVG metadata with the §1 credit adapter mapping.
pub fn metadata_for(doc: &FigSmithDocV1) -> PdfMetadata {
    let attribution = doc
        .attribution
        .values()
        .map(|c| AttributionEntry {
            asset_id: c.id.as_str().to_owned(),
            title: c.title.clone(),
            author: c.author.clone(),
            license_spdx: c.spdx.as_str().to_owned(),
            source_url: Some(c.source_url.clone()),
            modifications: c.modifications_history.clone(),
        })
        .collect();
    let description = {
        let notices: Vec<String> = doc
            .attribution
            .values()
            .filter(|c| !c.notice.is_empty())
            .map(|c| format!("{}: {}", c.id.as_str(), c.notice))
            .collect();
        let sha = figsmith_core::io::document_sha256(doc).unwrap_or_default();
        Some(format!("document_sha256={sha}\n{}", notices.join("\n")))
    };
    PdfMetadata {
        title: Some(doc.title.clone()),
        journal_preset: Some(doc.journal_preset.as_str().to_owned()),
        attribution,
        description,
        embed_attribution_file: !doc.attribution.is_empty(),
        ..PdfMetadata::default()
    }
}

/// External export formats (`svg`, `pdf`, `png`, `tiff`, `plos-tiff`, `eps`, `eps-cmyk`,
/// `pptx`, `jpeg`, `jpeg-cmyk`, `webp`, `ai-svg`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ExportKind {
    Svg,
    Pdf,
    Png,
    Tiff,
    PlosTiff,
    Eps,
    EpsCmyk,
    Pptx,
    Jpeg,
    JpegCmyk,
    Webp,
    AiSvg,
}

impl ExportKind {
    pub fn parse(s: &str) -> Option<ExportKind> {
        Some(match s {
            "svg" => ExportKind::Svg,
            "pdf" => ExportKind::Pdf,
            "png" => ExportKind::Png,
            "tiff" | "tif" => ExportKind::Tiff,
            "plos-tiff" => ExportKind::PlosTiff,
            "eps" => ExportKind::Eps,
            "eps-cmyk" => ExportKind::EpsCmyk,
            "pptx" => ExportKind::Pptx,
            "jpeg" | "jpg" => ExportKind::Jpeg,
            "jpeg-cmyk" | "jpg-cmyk" => ExportKind::JpegCmyk,
            "webp" => ExportKind::Webp,
            "ai-svg" | "illustrator-svg" => ExportKind::AiSvg,
            _ => return None,
        })
    }
    pub fn extension(self) -> &'static str {
        match self {
            ExportKind::Svg | ExportKind::AiSvg => "svg",
            ExportKind::Pdf => "pdf",
            ExportKind::Png => "png",
            ExportKind::Tiff | ExportKind::PlosTiff => "tif",
            ExportKind::Eps | ExportKind::EpsCmyk => "eps",
            ExportKind::Pptx => "pptx",
            ExportKind::Jpeg | ExportKind::JpegCmyk => "jpg",
            ExportKind::Webp => "webp",
        }
    }
    pub fn target(self, dpi: Option<u32>) -> Target {
        match self {
            ExportKind::Svg | ExportKind::AiSvg => Target::svg(),
            ExportKind::Pdf | ExportKind::Eps | ExportKind::EpsCmyk | ExportKind::Pptx => {
                Target::pdf()
            }
            ExportKind::Png | ExportKind::Jpeg | ExportKind::JpegCmyk | ExportKind::Webp => {
                Target::raster(TargetFormat::Png, dpi.unwrap_or(300))
            }
            ExportKind::Tiff | ExportKind::PlosTiff => {
                Target::raster(TargetFormat::Tiff, dpi.unwrap_or(600))
            }
        }
    }
    pub fn from_target(t: Target, plos: bool) -> ExportKind {
        match t.format {
            TargetFormat::Svg => ExportKind::Svg,
            TargetFormat::Pdf => ExportKind::Pdf,
            TargetFormat::Png => ExportKind::Png,
            TargetFormat::Tiff if plos => ExportKind::PlosTiff,
            TargetFormat::Tiff => ExportKind::Tiff,
        }
    }
    /// Honest preset format policy check (`C1-M08`): PLOS-PACE accepts submission TIFF/EPS/PDF/SVG,
    /// never PowerPoint (`pptx`) or lossy web rasters (`png`, `jpeg`, `webp`).
    pub fn allowed_for_preset(self, preset: Preset) -> bool {
        if preset == Preset::PlosPace {
            return !matches!(
                self,
                ExportKind::Pptx
                    | ExportKind::Png
                    | ExportKind::Jpeg
                    | ExportKind::JpegCmyk
                    | ExportKind::Webp
            );
        }
        true
    }
}

/// One encoded figure.
#[derive(Debug, Clone)]
pub struct Encoded {
    pub bytes: Vec<u8>,
    pub kind: ExportKind,
    /// Actual DPI for raster output.
    pub dpi: Option<u32>,
    pub px: Option<[u32; 2]>,
    pub format_ok: bool,
}

impl Encoded {
    pub fn output(&self) -> EncodedOutput {
        EncodedOutput {
            bytes: self.bytes.len() as u64,
            dpi: self.dpi,
            format_ok: self.format_ok,
        }
    }
}

fn exp_err(e: figsmith_export::ExportError) -> Failure {
    match e {
        figsmith_export::ExportError::TiffTooLarge { .. } => Failure::new(FailureCode::Limit, "/target"),
        figsmith_export::ExportError::RasterTooLarge { .. } => Failure::new(FailureCode::Limit, "/target"),
        figsmith_export::ExportError::DpiOutOfRange { .. } => Failure::invalid("/target/dpi"),
        _ => Failure::new(FailureCode::Io, ""),
    }
}

fn verify_encoded(kind: ExportKind, bytes: &[u8]) -> bool {
    match kind {
        ExportKind::Svg | ExportKind::AiSvg => {
            let s = String::from_utf8_lossy(bytes);
            s.contains("<svg")
                && !s.contains("<foreignObject")
                && !s.contains("href=\"http")
                && !s.contains("var(--")
        }
        ExportKind::Pdf => bytes.starts_with(b"%PDF-"),
        ExportKind::Png => bytes.starts_with(b"\x89PNG\r\n\x1a\n"),
        ExportKind::Tiff | ExportKind::PlosTiff => {
            bytes.starts_with(b"II*\0") || bytes.starts_with(b"MM\0*")
        }
        ExportKind::Eps | ExportKind::EpsCmyk => bytes.starts_with(b"%!PS-Adobe-3.0 EPSF-3.0"),
        ExportKind::Pptx => bytes.starts_with(b"PK\x03\x04"),
        ExportKind::Jpeg | ExportKind::JpegCmyk => bytes.starts_with(b"\xFF\xD8"),
        ExportKind::Webp => {
            bytes.len() >= 16 && &bytes[0..4] == b"RIFF" && &bytes[8..12] == b"WEBP"
        }
    }
}

/// Find the byte offset right before the closing `>` or `/>` of an XML element's opening tag.
fn start_tag_insert_pos(xml: &str, range: std::ops::Range<usize>) -> Option<usize> {
    let slice = xml.get(range.start..range.end)?;
    let bytes = slice.as_bytes();
    let mut i = 0usize;
    let mut quote: Option<u8> = None;
    while i < bytes.len() {
        let b = bytes[i];
        if let Some(q) = quote {
            if b == q {
                quote = None;
            }
        } else if b == b'"' || b == b'\'' {
            quote = Some(b);
        } else if b == b'>' {
            let offset = if i > 0 && bytes[i - 1] == b'/' {
                range.start + i - 1
            } else {
                range.start + i
            };
            return Some(offset);
        }
        i += 1;
    }
    None
}

fn element_has_visible_stroke(el: roxmltree::Node<'_, '_>) -> bool {
    if let Some(st) = el.attribute("stroke") {
        let t = st.trim();
        if !t.is_empty() && !t.eq_ignore_ascii_case("none") {
            return true;
        }
    }
    if let Some(style) = el.attribute("style") {
        for decl in style.split(';') {
            if let Some((k, v)) = decl.split_once(':') {
                if k.trim().eq_ignore_ascii_case("stroke") {
                    let tv = v.trim();
                    if !tv.is_empty() && !tv.eq_ignore_ascii_case("none") {
                        return true;
                    }
                }
            }
        }
    }
    false
}

/// Preserve authored `motion_hooks` (`data-motion-key`, `data-motion-role`, optional
/// `data-origin`, and `pathLength="1"` for `"flow"` / `"reveal"` roles) in clean SVG after
/// `usvg` normalization strips custom `data-*` attributes, using `roxmltree` depth-accurate
/// matching (`C4-FATAL-01`, `R14-m4`).
fn inject_motion_hooks(svg: &str, doc: &FigSmithDocV1) -> String {
    let Some(hooks) = &doc.motion_hooks else {
        return svg.to_owned();
    };
    if hooks.is_empty() {
        return svg.to_owned();
    }
    let Ok(parsed) = roxmltree::Document::parse(svg) else {
        return svg.to_owned();
    };
    let mut insertions: Vec<(usize, String)> = Vec::new();
    for (nid, hook) in hooks {
        let raw_id = nid.as_str();
        let reserved = ElementIds::RESERVED
            .iter()
            .any(|r| raw_id.starts_with(r) || raw_id == r.trim_end_matches('-'));
        let primary = if reserved {
            format!("node-{raw_id}")
        } else {
            raw_id.to_owned()
        };
        let fallback = format!("node-{raw_id}");
        let matched = parsed
            .descendants()
            .filter(|n| n.is_element())
            .find(|el| {
                el.attribute("id")
                    .is_some_and(|id| !id.starts_with("layer-") && id == primary)
            })
            .or_else(|| {
                parsed.descendants().filter(|n| n.is_element()).find(|el| {
                    el.attribute("id")
                        .is_some_and(|id| !id.starts_with("layer-") && id == fallback)
                })
            });
        let Some(el) = matched else {
            continue;
        };
        let Some(el_pos) = start_tag_insert_pos(svg, el.range()) else {
            continue;
        };
        let mut extra = format!(
            " data-motion-key=\"{}\" data-motion-role=\"{}\"",
            esc(&hook.key),
            esc(&hook.role)
        );
        if let Some([ox, oy]) = hook.origin_mm {
            let _ = write!(extra, " data-origin=\"{},{}\"", n(ox), n(oy));
        }

        if matches!(hook.role.as_str(), "flow" | "reveal") {
            if el.tag_name().name().eq_ignore_ascii_case("path") {
                if !el.has_attribute("pathLength") {
                    extra.push_str(" pathLength=\"1\"");
                }
            } else {
                // Depth-aware subtree walk: prefer a stroked `<path>` over fill-only shapes.
                let path_descendants: Vec<roxmltree::Node<'_, '_>> = el
                    .descendants()
                    .skip(1)
                    .filter(|d| d.is_element() && d.tag_name().name().eq_ignore_ascii_case("path"))
                    .collect();
                let chosen = path_descendants
                    .iter()
                    .copied()
                    .find(|p| element_has_visible_stroke(*p))
                    .or_else(|| path_descendants.first().copied());
                if let Some(p_el) = chosen {
                    if !p_el.has_attribute("pathLength") {
                        if let Some(p_pos) = start_tag_insert_pos(svg, p_el.range()) {
                            insertions.push((p_pos, " pathLength=\"1\"".to_owned()));
                        }
                    }
                }
            }
        }
        insertions.push((el_pos, extra));
    }

    if insertions.is_empty() {
        return svg.to_owned();
    }
    // Sort descending by byte offset so earlier insertions remain valid.
    insertions.sort_by_key(|a| std::cmp::Reverse(a.0));
    let mut out = svg.to_owned();
    for (pos, text) in insertions {
        if pos <= out.len() {
            out.insert_str(pos, &text);
        }
    }
    out
}

/// Encode the lowered figure for one target (fonts: bundled Arimo + STIX Two Math).
pub fn encode(
    doc: &FigSmithDocV1,
    svg: &str,
    kind: ExportKind,
    dpi: Option<u32>,
    outline_text: bool,
) -> Result<Encoded, Failure> {
    let exporter = Exporter::new(font_bundle().clone());
    let (w, h) = (doc.artboard.width_mm, doc.artboard.height_mm);
    let bleed = if doc.artboard.bleed_mm.is_finite() && doc.artboard.bleed_mm > 0.0 {
        doc.artboard.bleed_mm
    } else {
        0.0
    };
    let (total_w, total_h) = (w + 2.0 * bleed, h + 2.0 * bleed);
    let artboard = ArtboardMm {
        width_mm: total_w,
        height_mm: total_h,
    };
    let spec = doc.spec();
    let raster_target = |d: u32| match spec.target_px {
        Some([pw, ph]) if bleed == 0.0 => RasterTarget::ExactPixels {
            width_px: pw,
            height_px: ph,
            dpi: 300,
        },
        _ => RasterTarget::Dpi(d),
    };
    let (bytes, out_dpi, px) = match kind {
        ExportKind::Svg => {
            let s = exporter
                .export_svg(
                    svg,
                    &SvgExportOptions {
                        width_mm: w,
                        height_mm: h,
                        bleed_mm: bleed,
                        outline_text,
                        metadata: metadata_for(doc),
                    },
                )
                .map_err(exp_err)?;
            let s = inject_motion_hooks(&s, doc);
            (s.into_bytes(), None, None)
        }
        ExportKind::Pdf => {
            let b = exporter
                .export_pdf(
                    svg,
                    &PdfOptions {
                        width_mm: w,
                        height_mm: h,
                        bleed_mm: bleed,
                        outline_text,
                        metadata: metadata_for(doc),
                        ..PdfOptions::default()
                    },
                )
                .map_err(exp_err)?;
            (b, None, None)
        }
        ExportKind::Png => {
            let d = dpi.unwrap_or(spec.target_dpi);
            let o = exporter
                .export_png(svg, &RasterOptions::new(artboard, raster_target(d)))
                .map_err(exp_err)?;
            (o.bytes, Some(o.dpi), Some([o.width_px, o.height_px]))
        }
        ExportKind::Tiff => {
            let d = dpi.unwrap_or(spec.target_dpi);
            let o = exporter
                .export_tiff(svg, &RasterOptions::new(artboard, raster_target(d)))
                .map_err(exp_err)?;
            (o.bytes, Some(o.dpi), Some([o.width_px, o.height_px]))
        }
        ExportKind::PlosTiff => {
            let max = spec
                .max_bytes
                .unwrap_or(figsmith_export::journals::PLOS_MAX_TIFF_BYTES);
            match dpi {
                None | Some(600) => {
                    let r = exporter
                        .export_plos_tiff(svg, artboard, max)
                        .map_err(exp_err)?;
                    let o = r.output;
                    (o.bytes, Some(o.dpi), Some([o.width_px, o.height_px]))
                }
                Some(d) if (300..=600).contains(&d) => {
                    // Honor requested DPI in [300, 600], stepping down only through strictly lower
                    // PLOS rungs if the requested resolution exceeds `max_bytes` (`C1-M08`).
                    let mut ladder = vec![d];
                    for &rung in &figsmith_export::raster::PLOS_DPI_LADDER {
                        if rung < d {
                            ladder.push(rung);
                        }
                    }
                    let mut chosen = None;
                    for &cand in &ladder {
                        let o = exporter
                            .export_tiff(svg, &RasterOptions::new(artboard, RasterTarget::Dpi(cand)))
                            .map_err(exp_err)?;
                        if (o.bytes.len() as u64) <= max {
                            chosen = Some(o);
                            break;
                        }
                    }
                    let o = chosen.ok_or_else(|| Failure::new(FailureCode::Limit, "/target"))?;
                    (o.bytes, Some(o.dpi), Some([o.width_px, o.height_px]))
                }
                Some(_) => return Err(Failure::invalid("/target/dpi")),
            }
        }
        ExportKind::Eps | ExportKind::EpsCmyk => {
            let md = metadata_for(doc);
            let mut opts = EpsOptions::new(total_w, total_h);
            opts.color_space = if kind == ExportKind::EpsCmyk {
                EpsColorSpace::Cmyk
            } else {
                EpsColorSpace::Rgb
            };
            if !doc.artboard.background_hex.is_transparent() {
                opts.background = Some(
                    doc.artboard
                        .background_hex
                        .effective_hex(doc.theme.palette_id)
                        .rgb8(),
                );
            }
            opts.title = md.title;
            opts.attribution = md.attribution;
            let b = exporter.export_eps(svg, &opts).map_err(exp_err)?;
            (b, None, None)
        }
        ExportKind::Pptx => {
            let mut opts = PptxOptions::new(total_w, total_h);
            opts.png_dpi = dpi.unwrap_or(300);
            opts.outline_svg_text = outline_text;
            opts.metadata = metadata_for(doc);
            let o = exporter.export_pptx(svg, &opts).map_err(exp_err)?;
            (o.bytes, Some(opts.png_dpi), Some([o.png_width_px, o.png_height_px]))
        }
        ExportKind::Jpeg => {
            let d = dpi.unwrap_or(spec.target_dpi);
            let o = exporter
                .export_jpeg(svg, &RasterOptions::new(artboard, raster_target(d)), 92)
                .map_err(exp_err)?;
            (o.bytes, Some(o.dpi), Some([o.width_px, o.height_px]))
        }
        ExportKind::JpegCmyk => {
            let d = dpi.unwrap_or(spec.target_dpi);
            let o = exporter
                .export_cmyk_jpeg(
                    svg,
                    &RasterOptions::new(artboard, raster_target(d)),
                    92,
                    GcrParams::offset_coated(),
                )
                .map_err(exp_err)?;
            (o.bytes, Some(o.dpi), Some([o.width_px, o.height_px]))
        }
        ExportKind::Webp => {
            let d = dpi.unwrap_or(spec.target_dpi);
            let o = exporter
                .export_webp(svg, &RasterOptions::new(artboard, raster_target(d)))
                .map_err(exp_err)?;
            (o.bytes, Some(o.dpi), Some([o.width_px, o.height_px]))
        }
        ExportKind::AiSvg => {
            let roundtrip_json = figsmith_core::io::encode_plain(doc)
                .ok()
                .and_then(|b| String::from_utf8(b).ok());
            let opts = IllustratorSvgOptions {
                width_mm: total_w,
                height_mm: total_h,
                title: doc.title.clone(),
                journal_preset: Some(doc.journal_preset.as_str().to_owned()),
                preserve_editable_text: !outline_text,
                embed_figsmith_roundtrip_json: roundtrip_json,
                include_inkscape_layer_attrs: true,
            };
            let s = exporter.export_illustrator_svg(svg, &opts).map_err(exp_err)?;
            (s.into_bytes(), None, None)
        }
    };
    let format_ok = verify_encoded(kind, &bytes) && kind.allowed_for_preset(doc.journal_preset);
    Ok(Encoded {
        bytes,
        kind,
        dpi: out_dpi,
        px,
        format_ok,
    })
}

/// Preview PNG whose longest side is `max_dim`, optionally CVD-simulated (§8 transform).
pub fn preview_png(
    doc: &FigSmithDocV1,
    svg: &str,
    max_dim: u32,
    cvd: Option<CvdMode>,
) -> Result<(Vec<u8>, [u32; 2]), Failure> {
    let exporter = Exporter::new(font_bundle().clone());
    let tree = exporter.parse(svg).map_err(|_| Failure::new(FailureCode::Io, ""))?;
    let (w, h) = (doc.artboard.width_mm, doc.artboard.height_mm);
    let (pw, ph) = if w >= h {
        (max_dim, ((h / w) * max_dim as f64).round().max(1.0) as u32)
    } else {
        (((w / h) * max_dim as f64).round().max(1.0) as u32, max_dim)
    };
    let pix = figsmith_export::raster::render_pixmap(&tree, pw, ph).map_err(exp_err)?;
    let bg = doc.artboard.background_hex.hex().rgb8();
    let mut rgb = figsmith_export::raster::flatten_rgb8(&pix, bg);
    if let Some(mode) = cvd {
        let mut cache: BTreeMap<[u8; 3], [u8; 3]> = BTreeMap::new();
        for px in rgb.as_chunks_mut::<3>().0 {
            let key = *px;
            let out = *cache.entry(key).or_insert_with(|| {
                let lin = hex_to_linear(&HexColor::from_rgb8(key));
                let s = simulate_linear(lin, mode);
                s.map(|c| (linear_to_srgb(c.clamp(0.0, 1.0)) * 255.0).round().clamp(0.0, 255.0) as u8)
            });
            px.copy_from_slice(&out);
        }
    }
    let dpi = ((pw as f64) * 25.4 / w).round().max(1.0) as u32;
    let png = figsmith_export::raster::encode_png(&rgb, 3, pw, ph, dpi).map_err(exp_err)?;
    Ok((png, [pw, ph]))
}

#[cfg(test)]
#[path = "../../figsmith-core/src/pro_fixtures.rs"]
mod pro_fixtures;

#[cfg(test)]
mod tests {
    use super::pro_fixtures as pro;
    use super::*;
    use serde_json::{json, Value};

    const PLAIN: RenderInputs<'static> = RenderInputs {
        catalog: None,
        workspace: None,
        overlay: Overlay::None,
        report: None,
    };

    fn doc_of(v: &Value) -> FigSmithDocV1 {
        serde_json::from_value(v.clone()).expect("fixture parses")
    }

    fn raster(svg: &str) -> Vec<u8> {
        let (w, h) = pro::raster();
        let tree = Exporter::new(font_bundle().clone()).parse(svg).expect("svg parses");
        let pix = figsmith_export::raster::render_pixmap(&tree, w, h).expect("renders");
        figsmith_export::raster::flatten_rgb8(&pix, [255; 3])
    }

    /// The lowered SVG, the exported SVG and (blend modes aside, which Illustrator SVG drops)
    /// the Illustrator SVG must all show the probed picture; vector formats must encode.
    #[test]
    fn pro_fields_render_the_probed_pixels_in_every_svg_flavor() {
        for case in pro::cases() {
            let doc = doc_of(&case.doc);
            let low = lower(&doc, &PLAIN).unwrap_or_else(|e| panic!("{}: {e}", case.name));
            let again = lower(&doc, &PLAIN).unwrap();
            assert_eq!(low.svg, again.svg, "{} is deterministic", case.name);
            let w = pro::raster().0 as usize;
            pro::check(&case, &raster(&low.svg), w);
            for kind in [ExportKind::Svg, ExportKind::AiSvg] {
                if kind == ExportKind::AiSvg && case.name == "blend_modes" {
                    continue;
                }
                let out = encode(&doc, &low.svg, kind, None, false).unwrap();
                pro::check(&case, &raster(std::str::from_utf8(&out.bytes).unwrap()), w);
            }
            for kind in [ExportKind::Pdf, ExportKind::Eps] {
                let out = encode(&doc, &low.svg, kind, None, false).unwrap();
                assert!(out.format_ok, "{} {kind:?}", case.name);
            }
        }
    }

    #[test]
    fn pro_paint_servers_reach_the_pdf_as_vectors() {
        let pdf = |name: &str| {
            let case = pro::cases().into_iter().find(|c| c.name == name).unwrap();
            let doc = doc_of(&case.doc);
            let svg = lower(&doc, &PLAIN).unwrap().svg;
            let bytes = encode(&doc, &svg, ExportKind::Pdf, None, false).unwrap().bytes;
            String::from_utf8_lossy(&bytes).into_owned()
        };
        assert!(pdf("linear_gradient").contains("/ShadingType"));
        assert!(pdf("pattern_and_precedence").contains("/PatternType 1"));
        assert!(pdf("blend_modes").contains("/Multiply"));
        for name in ["linear_gradient", "pattern_and_precedence", "clip_mask", "repeats"] {
            assert!(!pdf(name).contains("/Subtype/Image"), "{name} is not rasterized");
        }
    }

    #[test]
    fn eps_draws_pattern_tiles_instead_of_dropping_the_fill() {
        let case = pro::cases()
            .into_iter()
            .find(|c| c.name == "pattern_and_precedence")
            .unwrap();
        let doc = doc_of(&case.doc);
        let svg = lower(&doc, &PLAIN).unwrap().svg;
        let eps = encode(&doc, &svg, ExportKind::Eps, None, false).unwrap().bytes;
        let eps = String::from_utf8(eps).unwrap();
        assert!(eps.matches("0.0000 0.0000 1.0000 setrgbcolor").count() > 100, "tiles carry blue strokes");
    }

    #[test]
    fn svg_text_carries_typography_attributes() {
        let case = pro::cases().into_iter().find(|c| c.name == "typography").unwrap();
        let mut v = case.doc.clone();
        v["nodes"]["wide"]["fontFamily"] = json!("Georgia");
        let doc = doc_of(&v);
        let svg = lower(&doc, &PLAIN).unwrap().svg;
        assert!(svg.contains(&format!("font-family=\"'Georgia', {DEFAULT_FONT_STACK}\"")));
        assert!(svg.contains("sans-serif\""));
        assert!(svg.contains("paint-order=\"stroke fill\""));
        assert!(svg.contains("<path id=\"figsmith-textpath-1\""));
        assert!(svg.contains("<textPath href=\"#figsmith-textpath-2\" startOffset=\"50%\">"));
        let clean = encode(&doc, &svg, ExportKind::Svg, None, false).unwrap().bytes;
        let clean = String::from_utf8(clean).unwrap();
        assert!(clean.contains("sans-serif"), "sans-serif fallback must survive usvg: {clean}");
        let ai = encode(&doc, &svg, ExportKind::AiSvg, None, false).unwrap().bytes;
        let ai = String::from_utf8(ai).unwrap();
        assert!(ai.contains("Georgia") && !ai.contains("paint-order") && !ai.contains("data-halo"));
    }

    #[test]
    fn outlined_text_becomes_paths_with_the_same_ink() {
        let doc = |outlined: bool| {
            doc_of(&pro::scene(
                vec![
                    pro::path("rail", &[[10.0, 60.0], [150.0, 60.0]], false, json!({"stroke": "#FFFFFF"})),
                    pro::text("a", 10.0, 30.0, "Glyphs", 48.0, json!({
                        "haloHex": "#FF0000", "haloPt": 6, "outlined": outlined})),
                    pro::text("b", 0.0, 0.0, "On a path", 24.0, json!({
                        "pathId": "rail", "pathOffset": 0.25, "outlined": outlined})),
                ],
                json!({}),
            ))
        };
        let live = lower(&doc(false), &PLAIN).unwrap().svg;
        let outlined = lower(&doc(true), &PLAIN).unwrap().svg;
        assert_eq!(live.matches("<text ").count(), 2);
        assert_eq!(outlined.matches("<text ").count(), 0);
        let (a, b) = (raster(&live), raster(&outlined));
        let off = a.iter().zip(&b).filter(|(x, y)| x.abs_diff(**y) > 40).count();
        assert!(off * 1000 < a.len(), "{off} of {} channels differ", a.len());
    }

    /// Quadrant PNG (red, green / blue, black), `4n` px square.
    fn quadrants(n: u32) -> Vec<u8> {
        let side = 4 * n;
        let mut rgb = Vec::new();
        for y in 0..side {
            for x in 0..side {
                rgb.extend(match (x < side / 2, y < side / 2) {
                    (true, true) => [255, 0, 0],
                    (false, true) => [0, 255, 0],
                    (true, false) => [0, 0, 255],
                    (false, false) => [0, 0, 0],
                });
            }
        }
        figsmith_export::raster::encode_png(&rgb, 3, side, side, 300).unwrap()
    }

    #[test]
    fn linked_panels_crop_clip_and_draw_zoom_callouts() {
        let dir = tempfile::tempdir().unwrap();
        let ws = Workspace::new(dir.path());
        let png = quadrants(50);
        let sha = ws.cache_put(&png).unwrap();
        let case = pro::panel_case(sha.as_str(), png.len() as u64, 200);
        let inputs = RenderInputs {
            workspace: Some(&ws),
            ..PLAIN
        };
        let low = lower(&doc_of(&case.doc), &inputs).unwrap();
        assert!(low.unavailable.is_empty() && low.quarantined.is_empty());
        pro::check(&case, &raster(&low.svg), pro::raster().0 as usize);
    }

    /// Every ` id="…"` value of an SVG.
    fn ids_of(svg: &str) -> Vec<&str> {
        svg.split(" id=\"").skip(1).filter_map(|s| s.split('"').next()).collect()
    }

    fn assert_unique_ids(svg: &str) {
        let ids = ids_of(svg);
        let unique: BTreeSet<&&str> = ids.iter().collect();
        assert_eq!(unique.len(), ids.len(), "{ids:?}");
    }

    #[test]
    fn node_ids_stay_out_of_the_renderer_namespace() {
        let dots = json!({"fillPattern": {"kind": "dots", "color": "#FF0000", "spacingMm": 2}});
        let names = ["figsmith-paint-1", "figsmith-clip-1", "layer-main", "node-layer-main", "layer", "ok"];
        let mut nodes: Vec<Value> = names
            .iter()
            .map(|n| pro::rect(n, [10.0, 10.0, 20.0, 20.0], "#00FF00", dots.clone()))
            .collect();
        nodes.push(pro::group("g", 0.0, 0.0, &["figsmith-clip-1", "ok"], json!({
            "clipChildId": "figsmith-clip-1"})));
        let doc = doc_of(&pro::scene(nodes, json!({})));
        let svg = lower(&doc, &PLAIN).unwrap().svg;
        assert_unique_ids(&svg);
        let ids = ids_of(&svg);
        for want in ["layer-main", "node-figsmith-paint-1", "node-layer-main", "node-layer-main_2",
            "node-figsmith-clip-1", "node-layer", "ok", "figsmith-paint-1", "figsmith-clip-1"]
        {
            assert!(ids.contains(&want), "{want} missing in {ids:?}");
        }
        assert_eq!(svg, lower(&doc, &PLAIN).unwrap().svg);
    }

    #[test]
    fn embedded_svg_ids_and_styles_follow_the_allocated_element_id() {
        let dir = tempfile::tempdir().unwrap();
        let ws = Workspace::new(dir.path());
        let art = br##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><style>.k { fill: #FF0000; }</style><rect id="box" class="k" width="10" height="10"/></svg>"##;
        let sha = ws.cache_put(art).unwrap();
        // `p` embeds an element that would be called `p-box`, exactly like its neighbor.
        let mut v = pro::panel_case(sha.as_str(), art.len() as u64, 200).doc;
        let mut panel = v["nodes"]["src"].clone();
        let mut source = v["provenance"]["src"].clone();
        source["history"][0]["media"]["mime"] = json!("image/svg+xml");
        source["history"][0]["media"]["nativePx"] = Value::Null;
        source["render"]["format"] = json!("svg");
        let (mut nodes, mut provenance) = (Vec::new(), serde_json::Map::new());
        for n in ["layer-x", "p"] {
            panel["id"] = json!(n);
            panel["sourceId"] = json!(n);
            nodes.push(panel.clone());
            provenance.insert(n.into(), source.clone());
        }
        nodes.push(pro::rect("p-box", [60.0, 60.0, 5.0, 5.0], "#0000FF", json!({})));
        v = pro::scene(nodes, json!({"provenance": provenance}));
        let inputs = RenderInputs {
            workspace: Some(&ws),
            ..PLAIN
        };
        let low = lower(&doc_of(&v), &inputs).unwrap();
        assert!(low.unavailable.is_empty(), "{:?}", low.unavailable);
        assert_unique_ids(&low.svg);
        assert!(low.svg.contains("<g id=\"node-layer-x\""));
        assert!(low.svg.contains("#node-layer-x .k") && low.svg.contains("#p .k"), "{}", low.svg);
        assert!(low.svg.contains("id=\"p-2-box\"") && low.svg.contains("<g id=\"p-box\""));
    }

    #[test]
    fn numbers_and_families_are_safe_at_emission() {
        for v in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            assert_eq!((n(v), fmt6(v)), ("0".into(), "0".into()));
        }
        assert_eq!((n(1.5), fmt6(-0.25)), ("1.5".into(), "-0.25".into()));
        let v = pro::scene(vec![pro::text("t", 1.0, 9.0, "x", 8.0, json!({}))], json!({}));
        let doc = doc_of(&v);
        let SceneNode::Text(mut t) = doc.nodes.values().next().unwrap().clone() else {
            panic!()
        };
        // Validation refuses this family; the writer must not depend on that.
        t.font_family = Some("a\" onload=\"x<".into());
        let svg = text_svg(&t, &explicit_lines(&t), None, 1.0, &doc.theme);
        assert!(svg.contains("font-family=\"'a&quot; onload=&quot;x&lt;', Arimo"), "{svg}");
    }

    #[test]
    fn guides_are_defined_for_live_text_only_and_lines_join_with_a_space() {
        let svg = |outlined: bool| {
            let doc = doc_of(&pro::scene(
                vec![
                    pro::path("rail", &[[10.0, 60.0], [150.0, 60.0]], false, json!({})),
                    pro::text("t", 0.0, 0.0, "ab\ncd", 24.0, json!({"pathId": "rail", "outlined": outlined})),
                ],
                json!({}),
            ));
            lower(&doc, &PLAIN).unwrap().svg
        };
        let (live, outlined) = (svg(false), svg(true));
        assert!(live.contains("<path id=\"figsmith-textpath-1\""));
        assert!(live.contains(">ab</tspan>") && live.contains("> </tspan>") && live.contains(">cd</tspan>"));
        assert!(!outlined.contains("figsmith-textpath") && !outlined.contains("<text "));
    }

    /// The workspace scanner sees bytes only, so the declaration has to survive it.
    #[test]
    fn workspace_audit_accepts_a_zoom_inset_and_reports_an_undeclared_copy() {
        use figsmith_core::auditor::Rule;
        let dir = tempfile::tempdir().unwrap();
        let ws = Workspace::new(dir.path());
        let png = quadrants(50);
        let sha = ws.cache_put(&png).unwrap();
        let base = pro::panel_case(sha.as_str(), png.len() as u64, 200).doc;
        let duplicates = |ids: &[&str]| {
            let pick = |of: &str| -> Value {
                let all = base[of].as_object().unwrap();
                ids.iter().filter_map(|i| Some((i.to_string(), all.get(*i)?.clone()))).collect::<serde_json::Map<_, _>>().into()
            };
            let nodes = pick("nodes").as_object().unwrap().values().cloned().collect();
            let doc = doc_of(&pro::scene(nodes, json!({"provenance": pick("provenance")})));
            let r = crate::engine::run_audit(&doc, 0, Target::pdf(), &ws, None, false).unwrap();
            let found: Vec<Vec<String>> = r
                .all_findings()
                .filter(|f| f.rule == Rule::Fig013 && f.code.as_str() == "DUPLICATE")
                .map(|f| f.node_ids.iter().map(|i| i.to_string()).collect())
                .collect();
            found
        };
        assert!(duplicates(&["src", "inset"]).is_empty());
        assert_eq!(duplicates(&["src", "inset", "round"]), [["round", "src"]]);
    }

    #[test]
    fn missing_media_in_an_instance_is_reported_on_the_page_node() {
        let case = pro::panel_case(&"0".repeat(64), 10, 200);
        let mut v = case.doc.clone();
        v["nodes"]["frame"]["repeat"] =
            json!({"kind": "grid", "rows": 1, "cols": 2, "gapXMm": 5, "gapYMm": 0});
        let doc = doc_of(&v);
        let dir = tempfile::tempdir().unwrap();
        let ws = Workspace::new(dir.path());
        let inputs = RenderInputs {
            workspace: Some(&ws),
            ..PLAIN
        };
        let low = lower(&doc, &inputs).unwrap();
        assert!(!low.unavailable.is_empty());
        assert!(low.unavailable.iter().all(|i| doc.nodes.contains_key(i)));
    }

    #[test]
    fn recolor_maps_editorial_to_theme_and_respects_verbatim() {
        let mut doc = FigSmithDocV1::new_empty(
            figsmith_core::schema::id("d"),
            "t",
            figsmith_core::schema::Preset::Nature1Col,
            50.0,
        );
        doc.theme = PaletteId::OkabeIto.theme();
        let svg = "<svg viewBox=\"0 0 1 1\"><path fill=\"#47A3B8\" stroke=\"#233044\"/><path fill=\"#47a3b8ff\"/></svg>";
        let out = recolor_icon(svg, &doc, &BTreeMap::new(), false);
        assert!(out.contains("fill=\"#0072B2\""), "{out}");
        assert!(out.contains("stroke=\"#111827\""));
        assert!(out.contains("#47a3b8ff"), "8-digit colors untouched");
        assert_eq!(recolor_icon(svg, &doc, &BTreeMap::new(), true), svg);
    }

    #[test]
    fn recolor_adapts_editorial_and_chem_palettes_for_dark_surfaces() {
        let mut doc = FigSmithDocV1::new_empty(
            figsmith_core::schema::id("d-dark"),
            "dark",
            figsmith_core::schema::Preset::Nature1Col,
            50.0,
        );
        doc.artboard.background_hex = figsmith_core::schema::Background::Slate;
        doc.theme = PaletteId::DarkPresentation.theme();
        let chem = "<svg viewBox=\"0 0 128 128\"><polygon fill=\"#DCE7F3\" stroke=\"#2B4663\"/><circle fill=\"#F3DDD7\" stroke=\"#783526\"/><line stroke=\"#24534C\"/></svg>";
        let out = recolor_icon(chem, &doc, &BTreeMap::new(), false);
        assert!(out.contains("stroke=\"#DCE8F8\""), "carbon bonds lifted: {out}");
        assert!(out.contains("fill=\"#172538\""), "ring tint darkened: {out}");
        assert!(out.contains("stroke=\"#FDA4AF\""), "oxygen ink lifted: {out}");
        assert!(out.contains("stroke=\"#5EEAD4\""), "nitrogen/fluorine ink lifted: {out}");
        // Verbatim Studio icons stay protected.
        assert_eq!(recolor_icon(chem, &doc, &BTreeMap::new(), true), chem);
    }

    #[test]
    fn subscript_dy_resets_on_next_visible_tspan_not_empty_tspan() {
        use figsmith_core::schema::{id, Preset};
        let doc = FigSmithDocV1::new_empty(id("sub-test"), "sub", Preset::Nature1Col, 40.0);
        let t: TextNode = serde_json::from_value(serde_json::json!({
            "id": "tx1", "name": "tx1", "visible": true, "locked": false, "opacity": 1.0,
            "creditIds": [], "originMm": [5.0, 15.0], "rotationDeg": 0.0, "scale": 1.0,
            "fontPt": 12.0, "align": "left",
            "runs": [
                { "text": "Q", "bold": true, "italic": false, "baseline": "normal", "ink": "#000000" },
                { "text": "x", "bold": true, "italic": false, "baseline": "sub", "ink": "#000000" },
                { "text": " to Q", "bold": true, "italic": false, "baseline": "normal", "ink": "#000000" },
                { "text": "y", "bold": true, "italic": false, "baseline": "sub", "ink": "#000000" },
                { "text": " end", "bold": true, "italic": false, "baseline": "normal", "ink": "#000000" }
            ]
        }))
        .unwrap();
        let lines = explicit_lines(&t);
        let svg = text_svg(&t, &lines, None, 1.0, &doc.theme);
        assert!(!svg.contains("<tspan dy="), "must not emit bare empty dy-reset tspan: {svg}");
        assert_eq!(svg.matches("dy=\"0.847\"").count(), 2, "{svg}");
        assert_eq!(svg.matches("dy=\"-0.847\"").count(), 2, "{svg}");
        assert!(svg.contains("dy=\"-0.847\"> to Q</tspan>"), "{svg}");
        assert!(svg.contains("dy=\"-0.847\"> end</tspan>"), "{svg}");
    }

    #[test]
    fn transparent_card_and_motion_hooks_survive_svg_export() {
        let doc: FigSmithDocV1 = serde_json::from_value(serde_json::json!({
            "schemaVersion": "figsmith-v1.0.0",
            "documentId": "card-motion",
            "title": "Card Motion",
            "journalPreset": "card-16x10",
            "artboard": {
                "unit": "mm", "widthMm": 180.0, "heightMm": 112.5,
                "bleedMm": 0.0, "backgroundHex": "transparent"
            },
            "theme": {
                "paletteId": "dark-presentation",
                "slots": ["#60C1D6", "#78AAF0", "#F0827D", "#F4B06A", "#73CB9D", "#A899E6"],
                "stroke": "#E2E8F0"
            },
            "layers": [{"id": "main", "name": "Main", "visible": true, "locked": false, "roots": ["arc"]}],
            "nodes": {
                "arc": {
                    "id": "arc", "name": "Relax arc", "type": "vector_path",
                    "visible": true, "locked": false, "opacity": 1.0,
                    "creditIds": [], "originMm": [0.0, 0.0], "rotationDeg": 0.0, "scale": 1.0,
                    "anchors": [{"x": 20.0, "y": 20.0}, {"x": 80.0, "y": 60.0}],
                    "closed": false, "fill": null, "stroke": "#FF9F0A", "strokePt": 2.0
                }
            },
            "attribution": {},
            "provenance": {},
            "captionPanelRefs": null,
            "motionHooks": {
                "arc": { "key": "chl.relax.arc", "role": "flow", "originMm": [50.0, 40.0] }
            }
        }))
        .unwrap();
        figsmith_core::schema::validate(&doc).unwrap();
        let low = lower(&doc, &RenderInputs { catalog: None, workspace: None, overlay: Overlay::None, report: None }).unwrap();
        assert!(!low.svg.contains("fill=\"transparent\""), "no background rect when transparent");
        let enc = encode(&doc, &low.svg, ExportKind::Svg, None, false).unwrap();
        let out = String::from_utf8(enc.bytes).unwrap();
        assert!(out.contains("data-motion-key=\"chl.relax.arc\""), "{out}");
        assert!(out.contains("data-motion-role=\"flow\""), "{out}");
        assert!(out.contains("data-origin=\"50,40\""), "{out}");
        assert!(out.contains("pathLength=\"1\""), "{out}");
    }

    #[test]
    fn svg_inner_prefixes_ids() {
        let (body, vb) = svg_inner(
            "<svg viewBox=\"0 0 10 20\"><defs><linearGradient id=\"g\"/></defs><path fill=\"url(#g)\"/></svg>",
            "n1",
            "n1-",
        )
        .unwrap();
        assert_eq!(vb, [0.0, 0.0, 10.0, 20.0]);
        assert!(body.contains("id=\"n1-g\"") && body.contains("url(#n1-g)"));
    }

    #[test]
    fn vector_path_and_extended_shapes_render_and_encode_all_expanded_formats() {
        use figsmith_core::schema::{
            id, PathLineCap, PathLineJoin, Preset, ShapeNode, VectorPathNode,
        };

        let mut doc = FigSmithDocV1::new_empty(id("vec-test"), "Vector Test", Preset::Nature1Col, 60.0);
        let layer_id = doc.layers[0].id.clone();

        let vp_id = id("vp1");
        doc.nodes.insert(
            vp_id.clone(),
            SceneNode::VectorPath(VectorPathNode {
                id: vp_id.clone(),
                name: "Path 1".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [10.0, 10.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: true,
                flip_y: false,
                shadow: false,
                anchors: vec![
                    PathAnchor {
                        x: 0.0,
                        y: 0.0,
                        in_x: None,
                        in_y: None,
                        out_x: Some(5.0),
                        out_y: Some(0.0),
                        smooth: Some(true),
                    },
                    PathAnchor {
                        x: 20.0,
                        y: 12.0,
                        in_x: Some(15.0),
                        in_y: Some(12.0),
                        out_x: None,
                        out_y: None,
                        smooth: Some(true),
                    },
                ],
                closed: false,
                fill: None,
                stroke: Some(Paint::new("#DE7454").unwrap()),
                stroke_pt: 1.2,
                dash: Some(vec![2.0, 1.0]),
                line_cap: Some(PathLineCap::Square),
                line_join: Some(PathLineJoin::Bevel),
                marker_start: Some(StrokeMarker::Circle),
                marker_end: Some(StrokeMarker::Arrow),
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
                subpaths: None,
                fill_rule: None,
                width_profile: None,
                nib_angle_deg: None,
                visual_role: None,
                editorial_shader: None,
            }),
        );
        doc.layers[0].roots.push(vp_id);

        for (sid, kind, sides, ratio) in [
            ("poly1", ShapeKind::Polygon, Some(6), None),
            ("star1", ShapeKind::Star, Some(5), Some(0.45)),
            ("call1", ShapeKind::Callout, None, None),
            ("brkt1", ShapeKind::Bracket, None, None),
        ] {
            let nid = id(sid);
            doc.nodes.insert(
                nid.clone(),
                SceneNode::Shape(ShapeNode {
                    id: nid.clone(),
                    name: sid.into(),
                    visible: true,
                    locked: false,
                    opacity: 1.0,
                    credit_ids: vec![],
                    origin_mm: [35.0, 10.0],
                    rotation_deg: 0.0,
                    scale: 1.0,
                    flip_x: false,
                    flip_y: false,
                    shadow: false,
                    kind,
                    width_mm: 16.0,
                    height_mm: 12.0,
                    radius_mm: 0.0,
                    fill: if kind == ShapeKind::Bracket {
                        None
                    } else {
                        Some(Paint::new("#6794B8").unwrap())
                    },
                    stroke: Some(Paint::new("#1A1917").unwrap()),
                    stroke_pt: 1.0,
                    stroke_dash: None,
                    corner_radius_mm: Some(2.0),
                    dash: Some(vec![1.5, 0.75]),
                    sides,
                    inner_radius_ratio: ratio,
                    blend_mode: None,
                    scale_x: None,
                    scale_y: None,
                    skew_x_deg: None,
                    skew_y_deg: None,
                    fill_gradient: None,
                    fill_pattern: None,
                    extra_strokes: None,
                    visual_role: None,
                    editorial_shader: None,
                }),
            );
            doc.layers[0].roots.push(nid);
        }

        let _ = layer_id;
        let inputs = RenderInputs {
            catalog: None,
            workspace: None,
            overlay: Overlay::None,
            report: None,
        };
        let lowered = lower(&doc, &inputs).expect("lower vector + extended shapes");
        assert!(lowered.svg.contains("id=\"vp1\""));
        assert!(lowered.svg.contains("stroke-linecap=\"square\""));
        assert!(lowered.svg.contains("stroke-linejoin=\"bevel\""));
        assert!(lowered.svg.contains("stroke-dasharray=\"2 1\""));
        assert!(lowered.svg.contains("<circle "));
        assert!(lowered.svg.contains("matrix(-1 0 0 1")); // flip_x applied
        assert!(lowered.svg.contains("id=\"poly1\""));
        assert!(lowered.svg.contains("id=\"star1\""));
        assert!(lowered.svg.contains("id=\"call1\""));
        assert!(lowered.svg.contains("id=\"brkt1\""));

        // Verify every expanded ExportKind encodes and passes format verification
        for (kind, dpi) in [
            (ExportKind::Eps, None),
            (ExportKind::EpsCmyk, None),
            (ExportKind::Pptx, Some(150)),
            (ExportKind::Jpeg, Some(150)),
            (ExportKind::JpegCmyk, Some(150)),
            (ExportKind::Webp, Some(150)),
            (ExportKind::AiSvg, None),
        ] {
            let enc = encode(&doc, &lowered.svg, kind, dpi, false)
                .unwrap_or_else(|e| panic!("encode {kind:?} failed: {e:?}"));
            assert!(enc.format_ok, "format_ok failed for {kind:?}");
            assert!(!enc.bytes.is_empty(), "empty bytes for {kind:?}");
        }
    }

    #[test]
    fn v4_renderer_protein_boolean_width_routing_shaders_and_bio_typeset() {
        use figsmith_core::schema::{
            BooleanOpKind, ConnectorNode, Endpoint, ParametricProteinNode, Preset, Route, Run,
            ShapeNode, VectorPathNode, VisualRole, WidthStopSpec, id,
        };

        let mut doc = FigSmithDocV1::new_empty(id("v4-render"), "V4 Integration", Preset::Nature2Col, 120.0);

        // 1. ParametricProtein with pinned residue port
        let mut pdb = String::new();
        for i in 0..10 {
            let theta = (i as f64) * 100.0_f64.to_radians();
            let resseq = i + 1;
            pdb.push_str(&format!(
                "ATOM  {:5}  CA  ALA A{:4}    {:8.3}{:8.3}{:8.3}  1.00 94.00           C  \n",
                resseq,
                resseq,
                2.3 * theta.cos(),
                2.3 * theta.sin(),
                (i as f64) * 1.5
            ));
        }
        doc.nodes.insert(
            id("prot1"),
            SceneNode::ParametricProtein(ParametricProteinNode {
                id: id("prot1"),
                name: "Helix".into(),
                width_mm: 35.0,
                height_mm: 35.0,
                pdb_or_cif: pdb,
                format: Some("pdb".into()),
                render_style: Some("cartoon_ribbon".into()),
                color_mode: Some("alphafold_plddt".into()),
                camera_quat: Some([1.0, 0.0, 0.0, 0.0]),
                zoom: Some(1.0),
                pinned_residues: Some(vec!["A:ALA5".into()]),
                opacity: 1.0,
                visible: true,
                locked: false,
                credit_ids: vec![],
                origin_mm: [10.0, 10.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: true,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: Some(VisualRole::Focal),
                editorial_shader: Some("ambient_contact".into()),
            }),
        );

        // 2. Boolean group (Unite of two overlapping rectangles)
        let mk_rect = |nid: &str, x: f64, y: f64, shadow: bool, shader: Option<&str>| {
            SceneNode::Shape(ShapeNode {
                id: id(nid),
                name: nid.into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [x, y],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: Some(VisualRole::Support),
                editorial_shader: shader.map(str::to_owned),
                kind: ShapeKind::Rect,
                width_mm: 14.0,
                height_mm: 14.0,
                radius_mm: 1.0,
                fill: Some(Paint::new("slot1").unwrap()),
                stroke: Some(Paint::new("stroke").unwrap()),
                stroke_pt: 0.75,
                stroke_dash: None,
                corner_radius_mm: None,
                dash: None,
                sides: None,
                inner_radius_ratio: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
            })
        };
        doc.nodes.insert(id("ba"), mk_rect("ba", 60.0, 10.0, false, None));
        doc.nodes.insert(id("bb"), mk_rect("bb", 68.0, 14.0, false, None));
        doc.nodes.insert(
            id("bool_grp"),
            SceneNode::Group(GroupNode {
                id: id("bool_grp"),
                name: "Boolean Unite".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [0.0, 0.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                children: vec![id("ba"), id("bb")],
                panel: None,
                clip_child_id: None,
                symbol_ref: None,
                repeat: None,
                boolean_op: Some(BooleanOpKind::Unite),
            }),
        );

        // 3. Variable-width calligraphic VectorPath
        doc.nodes.insert(
            id("vw1"),
            SceneNode::VectorPath(VectorPathNode {
                id: id("vw1"),
                name: "Tapered Stroke".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [10.0, 60.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                anchors: vec![
                    PathAnchor {
                        x: 0.0,
                        y: 0.0,
                        in_x: None,
                        in_y: None,
                        out_x: Some(12.0),
                        out_y: Some(-6.0),
                        smooth: Some(true),
                    },
                    PathAnchor {
                        x: 35.0,
                        y: 4.0,
                        in_x: Some(22.0),
                        in_y: Some(10.0),
                        out_x: None,
                        out_y: None,
                        smooth: Some(true),
                    },
                ],
                closed: false,
                fill: None,
                stroke: Some(Paint::new("stroke").unwrap()),
                stroke_pt: 1.5,
                dash: None,
                line_cap: Some(PathLineCap::Round),
                line_join: Some(PathLineJoin::Round),
                marker_start: None,
                marker_end: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
                subpaths: None,
                fill_rule: None,
                width_profile: Some(vec![
                    WidthStopSpec { t: 0.0, left_mm: 0.2, right_mm: 0.2 },
                    WidthStopSpec { t: 0.5, left_mm: 1.1, right_mm: 1.1 },
                    WidthStopSpec { t: 1.0, left_mm: 0.15, right_mm: 0.15 },
                ]),
                nib_angle_deg: Some(35.0),
            }),
        );

        // 4. Obstacle-avoiding AutoOrthogonal & AutoOrganic connectors + rim_bevel shader
        doc.nodes.insert(id("src_box"), mk_rect("src_box", 10.0, 85.0, true, Some("rim_bevel")));
        doc.nodes.insert(id("mid_obs"), mk_rect("mid_obs", 42.0, 82.0, false, None));
        doc.nodes.insert(id("dst_box"), mk_rect("dst_box", 80.0, 85.0, false, None));
        doc.nodes.insert(
            id("conn_auto"),
            SceneNode::Connector(ConnectorNode {
                id: id("conn_auto"),
                name: "Auto Route".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                blend_mode: None,
                visual_role: None,
                editorial_shader: None,
                from: Endpoint { node_id: id("src_box"), port: id("east") },
                to: Endpoint { node_id: id("dst_box"), port: id("west") },
                kind: ConnectorKind::Activation,
                route: Route::AutoOrthogonal,
                stroke: Paint::new("stroke").unwrap(),
                stroke_pt: 0.75,
                bend_mm: None,
                badge: None,
            }),
        );
        doc.nodes.insert(
            id("conn_prot"),
            SceneNode::Connector(ConnectorNode {
                id: id("conn_prot"),
                name: "Residue Callout".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                blend_mode: None,
                visual_role: None,
                editorial_shader: None,
                from: Endpoint { node_id: id("prot1"), port: id("A:ALA5") },
                to: Endpoint { node_id: id("dst_box"), port: id("north") },
                kind: ConnectorKind::Binding,
                route: Route::AutoOrganic,
                stroke: Paint::new("stroke").unwrap(),
                stroke_pt: 0.6,
                bend_mm: None,
                badge: None,
            }),
        );

        // 5. BioTypeset TextNode
        doc.nodes.insert(
            id("bio_txt"),
            SceneNode::Text(TextNode {
                id: id("bio_txt"),
                name: "Nomenclature".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [105.0, 30.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                runs: vec![Run {
                    text: "TP53 mRNA at -20 C, 10 uM".into(),
                    bold: false,
                    italic: false,
                    baseline: Baseline::Normal,
                    ink: Paint::new("stroke").unwrap(),
                }],
                font_pt: 8.0,
                align: TextAlign::Left,
                font_family: None,
                box_width_mm: None,
                line_height: None,
                letter_spacing_em: None,
                path_id: None,
                path_offset: None,
                halo_hex: None,
                halo_pt: None,
                outlined: None,
                bio_typeset: Some(true),
                species_mode: Some("human_hgnc".into()),
            }),
        );

        doc.layers[0].roots = vec![
            id("prot1"),
            id("bool_grp"),
            id("vw1"),
            id("src_box"),
            id("mid_obs"),
            id("dst_box"),
            id("conn_auto"),
            id("conn_prot"),
            id("bio_txt"),
        ];

        let lowered = lower(
            &doc,
            &RenderInputs {
                catalog: None,
                workspace: None,
                overlay: Overlay::None,
                report: None,
            },
        )
        .expect("lower V4 document");

        assert!(lowered.svg.contains("data-node-type=\"parametric_protein\""));
        assert!(lowered.svg.contains("data-boolean-op=\"unite\""));
        assert!(lowered.svg.contains("data-variable-width=\"true\""));
        assert!(lowered.svg.contains("data-shader=\"ambient-contact-shadow\""));
        assert!(lowered.svg.contains("data-shader=\"directional-rim-bevel\""));
        assert!(!lowered.svg.contains("<filter"), "must emit ZERO <filter> tags");
        assert!(lowered.svg.contains("font-style=\"italic\">TP53</tspan>"));
        assert!(lowered.svg.contains('\u{2212}'), "expected true Unicode minus");
        assert!(lowered.svg.contains("id=\"conn_auto\""));
        assert!(lowered.svg.contains("id=\"conn_prot\""));
    }

    #[test]
    fn p1_1_boolean_group_flip_x_no_double_flip_and_preserves_text_and_open_paths() {
        use figsmith_core::schema::{
            id, Baseline, BooleanOpKind, GroupNode, Paint, PathAnchor, Preset, Run, SceneNode,
            ShapeKind, ShapeNode, TextAlign, TextNode, VectorPathNode,
        };

        let mut doc = FigSmithDocV1::new_empty(id("bf"), "BoolFlip", Preset::Nature1Col, 80.0);

        // Asymmetric triangle in [0, 10]x[0, 10] pointing right: (0,0)-(10,5)-(0,10).
        // With flip_x = true, flipped around x=5 it points LEFT: (10,0)-(0,5)-(10,10).
        // Combined with rect [0, 2]x[0, 10] via Subtract (tri - rect):
        //  - Single-flipped triangle has tip at x=0 (only thin tip inside [0,2], bulk in [2,10] -> x=10 edge preserved!)
        //  - Double-flipped triangle would have base at x=0 (clipped at x=2, tip at x=10 -> completely different x=10 vertex!)
        doc.nodes.insert(
            id("tri"),
            SceneNode::VectorPath(VectorPathNode {
                id: id("tri"),
                name: "Tri".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [0.0, 0.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: true,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                anchors: vec![
                    PathAnchor { x: 0.0, y: 0.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
                    PathAnchor { x: 10.0, y: 5.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
                    PathAnchor { x: 0.0, y: 10.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
                ],
                closed: true,
                fill: Some(Paint::new("#2B6CB0").unwrap()),
                stroke: None,
                stroke_pt: 0.0,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
                dash: None,
                line_cap: None,
                line_join: None,
                marker_start: None,
                marker_end: None,
                subpaths: None,
                fill_rule: None,
                width_profile: None,
                nib_angle_deg: None,
            }),
        );
        doc.nodes.insert(
            id("cut"),
            SceneNode::Shape(ShapeNode {
                id: id("cut"),
                name: "Cut".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [0.0, 0.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                kind: ShapeKind::Rect,
                width_mm: 5.0,
                height_mm: 10.0,
                radius_mm: 0.0,
                fill: Some(Paint::new("#E53E3E").unwrap()),
                stroke: None,
                stroke_pt: 0.0,
                stroke_dash: None,
                corner_radius_mm: None,
                dash: None,
                sides: None,
                inner_radius_ratio: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
            }),
        );
        // Open path child and Text child inside the boolean group MUST NOT be dropped
        doc.nodes.insert(
            id("open_line"),
            SceneNode::Shape(ShapeNode {
                id: id("open_line"),
                name: "Line".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [20.0, 2.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                kind: ShapeKind::Line,
                width_mm: 10.0,
                height_mm: 0.0,
                radius_mm: 0.0,
                fill: None,
                stroke: Some(Paint::new("#1E293B").unwrap()),
                stroke_pt: 1.0,
                stroke_dash: None,
                corner_radius_mm: None,
                dash: None,
                sides: None,
                inner_radius_ratio: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
            }),
        );
        doc.nodes.insert(
            id("lbl"),
            SceneNode::Text(TextNode {
                id: id("lbl"),
                name: "Label".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [2.0, 16.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                runs: vec![Run {
                    text: "PRESERVED_LABEL".into(),
                    bold: false,
                    italic: false,
                    baseline: Baseline::Normal,
                    ink: Paint::new("#1E293B").unwrap(),
                }],
                font_pt: 8.0,
                align: TextAlign::Left,
                box_width_mm: None,
                font_family: None,
                line_height: None,
                letter_spacing_em: None,
                halo_hex: None,
                halo_pt: None,
                path_id: None,
                path_offset: None,
                outlined: None,
                bio_typeset: None,
                species_mode: None,
            }),
        );
        doc.nodes.insert(
            id("bg"),
            SceneNode::Group(GroupNode {
                id: id("bg"),
                name: "BoolGrp".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [0.0, 0.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                children: vec![id("tri"), id("cut"), id("open_line"), id("lbl")],
                panel: None,
                clip_child_id: None,
                symbol_ref: None,
                repeat: None,
                boolean_op: Some(BooleanOpKind::Subtract),
            }),
        );
        doc.layers[0].roots.push(id("bg"));

        let lowered = lower(
            &doc,
            &RenderInputs {
                catalog: None,
                workspace: None,
                overlay: Overlay::None,
                report: None,
            },
        )
        .expect("lower boolean group");

        assert!(lowered.svg.contains("data-boolean-op=\"subtract\""));
        assert!(
            lowered.svg.contains("PRESERVED_LABEL"),
            "Text child inside boolean group must not be dropped"
        );
        assert!(
            lowered.svg.contains("id=\"open_line\""),
            "Open line child inside boolean group must not be dropped"
        );
        // Single-flipped triangle (10,0)-(0,5)-(10,10) minus rect [0,5]x[0,10] has trapezoid in x=[5,10]
        // with area = 37.5 mm² (vs double-flipped triangle which would leave tip in x=[5,10] of area 12.5 mm²).
        let d_start = lowered.svg.find("data-boolean-op=\"subtract\" d=\"").unwrap()
            + "data-boolean-op=\"subtract\" d=\"".len();
        let d_end = lowered.svg[d_start..].find('"').unwrap() + d_start;
        let bp = kurbo::BezPath::from_svg(&lowered.svg[d_start..d_end]).unwrap();
        let area = figsmith_geom::path_area(&bp).unwrap().abs();
        assert!(
            (area - 37.5).abs() < 0.5,
            "double-flip bug detected: expected single-flipped area ~37.5, got {area}"
        );
    }
}
