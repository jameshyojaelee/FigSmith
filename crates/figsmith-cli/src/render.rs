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
use figsmith_bio::nucleic::{build_bdna, DnaParams};
use figsmith_bio::{BioTheme, Rgb};
use figsmith_core::auditor::{EncodedOutput, Report, Target, TargetFormat};
use figsmith_core::color::{hex_to_linear, linear_to_srgb, simulate_linear, CvdMode};
use figsmith_core::schema::{
    Baseline, BoxMm, ConnectorKind, Corner, FigSmithDocV1, HexColor, Id, LabwareKind, Mime, Paint,
    PaletteId, PathAnchor, SceneNode, SceneTree, ShapeKind, Spine, StrokeDash, StrokeMarker,
    TextAlign, WellStatus, MM_PER_PT, PLATE_ASPECT,
};
use figsmith_core::spatial::{scale_bar_local_box, Affine, SceneGeometry};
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

fn scope_svg_style_blocks(body: &str, scope_id: &str, id_prefix: &str) -> String {
    if scope_id.is_empty() || !body.to_ascii_lowercase().contains("<style") {
        return body.to_owned();
    }
    let lower = body.to_ascii_lowercase();
    let mut out = String::with_capacity(body.len() + 64);
    let mut cursor = 0usize;
    while let Some(rel) = lower[cursor..].find("<style") {
        let tag_start = cursor + rel;
        let Some(open_end_rel) = lower[tag_start..].find('>') else {
            break;
        };
        let content_start = tag_start + open_end_rel + 1;
        let Some(close_rel) = lower[content_start..].find("</style>") else {
            break;
        };
        let content_end = content_start + close_rel;
        out.push_str(&body[cursor..content_start]);
        let scoped = scope_css_block(&body[content_start..content_end], scope_id, id_prefix);
        out.push_str(&scoped);
        out.push_str(&body[content_end..content_end + 8]);
        cursor = content_end + 8;
    }
    out.push_str(&body[cursor..]);
    out
}

/// Inner content and viewBox of a (sanitized) SVG document, with element IDs prefixed and
/// `<style>` blocks scoped to `#<scope_id>` so repeated/linked placements never collide or leak.
fn svg_inner(svg: &str, prefix: &str) -> Option<(String, [f64; 4])> {
    let start = svg.find("<svg")?;
    let open_end = start + svg[start..].find('>')?;
    let head = &svg[start..open_end];
    let close = svg.rfind("</svg>")?;
    if close < open_end {
        return None;
    }
    let vb = head
        .find("viewBox=\"")
        .and_then(|p| {
            let rest = &head[p + 9..];
            let q = rest.find('"')?;
            let nums: Vec<f64> = rest[..q]
                .split([' ', ','])
                .filter(|s| !s.is_empty())
                .filter_map(|s| s.parse().ok())
                .collect();
            (nums.len() == 4 && nums[2] > 0.0 && nums[3] > 0.0)
                .then(|| [nums[0], nums[1], nums[2], nums[3]])
        })
        .unwrap_or([0.0, 0.0, 128.0, 128.0]);
    let body = &svg[open_end + 1..close];
    let body = body
        .replace("id=\"", &format!("id=\"{prefix}"))
        .replace("url(#", &format!("url(#{prefix}"))
        .replace("href=\"#", &format!("href=\"#{prefix}"));
    let scope_id = prefix.trim_end_matches('-');
    let body = scope_svg_style_blocks(&body, scope_id, prefix);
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

/// Text node → `<text>` with positioned tspans (one per line, per run).
fn text_svg(out: &mut String, t: &figsmith_core::schema::TextNode, theme: &figsmith_core::schema::Theme) {
    let em = t.font_pt * MM_PER_PT;
    let anchor = match t.align {
        TextAlign::Left => "start",
        TextAlign::Center => "middle",
        TextAlign::Right => "end",
    };
    let _ = write!(
        out,
        "<text font-family=\"Arimo, 'STIX Two Math'\" font-size=\"{}\" text-anchor=\"{anchor}\" xml:space=\"preserve\">",
        n(em)
    );
    let mut lines: Vec<Vec<(&figsmith_core::schema::Run, String)>> = vec![Vec::new()];
    for r in &t.runs {
        let mut first = true;
        for piece in r.text.split('\n') {
            if !first {
                lines.push(Vec::new());
            }
            first = false;
            if !piece.is_empty() {
                lines.last_mut().expect("line").push((r, piece.to_owned()));
            }
        }
    }
    for (li, line) in lines.iter().enumerate() {
        let y = li as f64 * 1.2 * em;
        let _ = write!(out, "<tspan x=\"0\" y=\"{}\">", n(y));
        for (r, s) in line {
            let (size, shift) = match r.baseline {
                Baseline::Normal => (em, 0.0),
                Baseline::Sub => (em * 0.7, 0.2 * em),
                Baseline::Super => (em * 0.7, -0.35 * em),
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
                let _ = write!(attrs, " font-size=\"{}\" dy=\"{}\"", n(size), n(shift));
                let _ = write!(out, "<tspan {attrs}>{}</tspan>", esc(s));
                let _ = write!(out, "<tspan dy=\"{}\"></tspan>", n(-shift));
            } else {
                let _ = write!(out, "<tspan {attrs}>{}</tspan>", esc(s));
            }
        }
        out.push_str("</tspan>");
    }
    out.push_str("</text>");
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

fn local_flip_affine(b: Option<BoxMm>, flip_x: bool, flip_y: bool) -> Affine {
    if !flip_x && !flip_y {
        return Affine::IDENTITY;
    }
    let b = b.unwrap_or(BoxMm {
        x: 0.0,
        y: 0.0,
        w: 0.0,
        h: 0.0,
    });
    Affine {
        a: if flip_x { -1.0 } else { 1.0 },
        b: 0.0,
        c: 0.0,
        d: if flip_y { -1.0 } else { 1.0 },
        e: if flip_x { 2.0 * b.x + b.w } else { 0.0 },
        f: if flip_y { 2.0 * b.y + b.h } else { 0.0 },
    }
}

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

struct Emitter<'a> {
    doc: &'a FigSmithDocV1,
    tree: SceneTree,
    geom: SceneGeometry,
    inputs: &'a RenderInputs<'a>,
    defs: String,
    clip_seq: usize,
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
            w.then_local(&local_flip_affine(
                self.geom.local.get(nid).copied(),
                node.flip_x(),
                node.flip_y(),
            ))
        } else {
            w
        }
    }

    fn media_bytes(&mut self, nid: &Id, hash: &figsmith_core::schema::HashHex) -> Option<Vec<u8>> {
        let ws = self.inputs.workspace?;
        match ws.cache_get(hash) {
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
        let op = if opacity < 1.0 {
            format!(" opacity=\"{}\"", fmt6(opacity))
        } else {
            String::new()
        };
        let world = self.world(nid);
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
                let _ = write!(out, "<g id=\"{}\"{op}>", esc(nid.as_str()));
                let _ = write!(out, "<g{clip}>");
                for c in &g.children {
                    self.node(out, c);
                }
                out.push_str("</g>");
                if let Some(p) = &g.panel {
                    let em = p.label_pt * MM_PER_PT;
                    let _ = write!(
                        out,
                        "<text transform=\"{}\" x=\"{}\" y=\"{}\" font-family=\"Arimo\" font-weight=\"bold\" font-size=\"{}\" fill=\"{}\">{}</text>",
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
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(nid.as_str()), matrix(&world));
                let h = figsmith_core::spatial::icon_height(self.doc, &ic.icon_id, ic.width_mm);
                let found = self.inputs.catalog.and_then(|c| c.get(ic.icon_id.as_str()));
                match found {
                    Some(cat) => {
                        let svg = String::from_utf8_lossy(&cat.svg).into_owned();
                        let overrides: BTreeMap<String, String> = ic
                            .overrides
                            .iter()
                            .map(|(k, v)| (k.as_str().to_owned(), v.as_str().to_owned()))
                            .collect();
                        let verbatim = matches!(
                            cat.tier,
                            figsmith_core::schema::NormalizationTier::PreserveVerbatimSanitized
                        ) || ic.style == figsmith_core::schema::IconStyle::Original;
                        let svg = recolor_icon(&svg, self.doc, &overrides, verbatim);
                        match svg_inner(&svg, &format!("{}-", nid.as_str())) {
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
                out.push_str("</g>");
            }
            SceneNode::Membrane(m) => {
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(nid.as_str()), matrix(&world));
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
                        ..BioTheme::default()
                    };
                    if let Ok(frag) = build_bilayer(&sp, &params, &docks)
                        .map(|b| b.to_group(&theme))
                        .and_then(|g| g.to_fragment())
                    {
                        let _ = write!(out, "<g transform=\"scale({})\">{frag}</g>", fmt6(1.0 / PX_PER_MM));
                    }
                }
                out.push_str("</g>");
            }
            SceneNode::Dna(d) => {
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(nid.as_str()), matrix(&world));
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
                        canvas: rgb_of(&self.doc.artboard.background_hex.hex()),
                        ..BioTheme::default()
                    };
                    if let Ok(frag) = build_bdna(&sp, &params)
                        .map(|h| h.to_group(&theme))
                        .and_then(|g| g.to_fragment())
                    {
                        let _ = write!(out, "<g transform=\"scale({})\">{frag}</g>", fmt6(1.0 / PX_PER_MM));
                    }
                }
                out.push_str("</g>");
            }
            SceneNode::Microplate(p) => {
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(nid.as_str()), matrix(&world));
                let w = p.width_mm;
                let h = w / PLATE_ASPECT;
                let (rows, cols) = match p.format {
                    6 => (2, 3),
                    12 => (3, 4),
                    24 => (4, 6),
                    48 => (6, 8),
                    96 => (8, 12),
                    _ => (16, 24),
                };
                let stroke = self.doc.theme.stroke.as_str().to_owned();
                let _ = write!(
                    out,
                    "<rect x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" rx=\"{}\" fill=\"#FFFFFF\" stroke=\"{stroke}\" stroke-width=\"{}\"/>",
                    n(w),
                    n(h),
                    n(w * 0.03),
                    n(0.5 * MM_PER_PT)
                );
                let mx = w * 0.08;
                let my = h * 0.1;
                let cw = (w - 2.0 * mx) / cols as f64;
                let chh = (h - 2.0 * my) / rows as f64;
                let r = cw.min(chh) * 0.4;
                let slot1 = self.doc.theme.slots[0].as_str().to_owned();
                for (i, well) in p.wells.iter().enumerate() {
                    let (row, col) = (i / cols, i % cols);
                    let cx = mx + (col as f64 + 0.5) * cw;
                    let cy = my + (row as f64 + 0.5) * chh;
                    let fill = match (well.status, &well.fill) {
                        (WellStatus::Ok, Some(f)) => self.paint(f),
                        (WellStatus::Ok, None) => slot1.clone(),
                        _ => "#FFFFFF".to_owned(),
                    };
                    let _ = write!(
                        out,
                        "<circle cx=\"{}\" cy=\"{}\" r=\"{}\" fill=\"{fill}\" stroke=\"{stroke}\" stroke-width=\"{}\"/>",
                        n(cx),
                        n(cy),
                        n(r),
                        n(0.25 * MM_PER_PT)
                    );
                    match well.status {
                        WellStatus::Overflow => {
                            let _ = write!(out, "<path d=\"M{} {}L{} {}M{} {}L{} {}\" stroke=\"{stroke}\" stroke-width=\"{}\" fill=\"none\"/>",
                                n(cx - r * 0.7), n(cy + r * 0.2), n(cx - r * 0.2), n(cy - r * 0.7),
                                n(cx - r * 0.2), n(cy + r * 0.7), n(cx + r * 0.7), n(cy - r * 0.2), n(0.25 * MM_PER_PT));
                        }
                        WellStatus::Undetermined => {
                            let _ = write!(out, "<path d=\"M{} {}L{} {}M{} {}L{} {}\" stroke=\"{stroke}\" stroke-width=\"{}\" fill=\"none\"/>",
                                n(cx - r * 0.6), n(cy - r * 0.6), n(cx + r * 0.6), n(cy + r * 0.6),
                                n(cx - r * 0.6), n(cy + r * 0.6), n(cx + r * 0.6), n(cy - r * 0.6), n(0.25 * MM_PER_PT));
                        }
                        _ => {}
                    }
                }
                out.push_str("</g>");
            }
            SceneNode::Labware(l) => {
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(nid.as_str()), matrix(&world));
                let (w, h) = (l.width_mm, l.height_mm);
                let stroke = self.doc.theme.stroke.as_str().to_owned();
                let liquid = self.paint(&l.liquid);
                let sw = n(0.5 * MM_PER_PT);
                let level = h - h * l.fraction * 0.9;
                let outline = match l.kind {
                    LabwareKind::Tube => format!(
                        "M0 0L{w} 0L{w} {b}Q{w} {h} {cx} {h}Q0 {h} 0 {b}Z",
                        w = n(w), b = n(h - w / 2.0), h = n(h), cx = n(w / 2.0)
                    ),
                    LabwareKind::Flask => format!(
                        "M{a} 0L{b} 0L{b} {neck}L{w} {h}L0 {h}L{a} {neck}Z",
                        a = n(w * 0.35), b = n(w * 0.65), neck = n(h * 0.35), w = n(w), h = n(h)
                    ),
                    LabwareKind::Beaker => format!(
                        "M0 0L{w} 0L{w} {h}L0 {h}Z", w = n(w), h = n(h)
                    ),
                    LabwareKind::Syringe => format!(
                        "M{a} 0L{b} 0L{b} {bh}L{c} {bh}L{c} {h}L{d} {h}L{d} {bh}L{a} {bh}Z",
                        a = n(w * 0.2), b = n(w * 0.8), bh = n(h * 0.85), c = n(w * 0.55), d = n(w * 0.45), h = n(h)
                    ),
                    LabwareKind::Dish => format!(
                        "M0 {t}L{w} {t}L{w} {h}L0 {h}Z", t = n(h * 0.5), w = n(w), h = n(h)
                    ),
                };
                self.clip_seq += 1;
                let cid = format!("figsmith-clip-{}", self.clip_seq);
                let _ = write!(self.defs, "<clipPath id=\"{cid}\"><path d=\"{outline}\" transform=\"{}\"/></clipPath>", matrix(&world));
                if l.kind == LabwareKind::Syringe {
                    let travel = h * 0.85 * (1.0 - l.fraction);
                    let _ = write!(out, "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{liquid}\" clip-path=\"url(#{cid})\"/>",
                        n(w * 0.2), n(travel), n(w * 0.6), n(h * 0.85 - travel));
                } else if l.fraction > 0.0 {
                    let _ = write!(out, "<g clip-path=\"url(#{cid})\"><rect x=\"0\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{liquid}\"/></g>",
                        n(level), n(w), n(h - level));
                }
                let _ = write!(out, "<path d=\"{outline}\" fill=\"none\" stroke=\"{stroke}\" stroke-width=\"{sw}\" stroke-linejoin=\"round\"/>");
                out.push_str("</g>");
            }
            SceneNode::Text(t) => {
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(nid.as_str()), matrix(&world));
                text_svg(out, t, &self.doc.theme);
                out.push_str("</g>");
            }
            SceneNode::Shape(s) => {
                let wf = self.world_flipped(nid, &node);
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(nid.as_str()), matrix(&wf));
                let fill = match s.kind {
                    ShapeKind::Line | ShapeKind::Bracket => "none".into(),
                    _ => s.fill.as_ref().map(|p| self.paint(p)).unwrap_or_else(|| "none".into()),
                };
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
                let corner_r = s.corner_radius_mm.unwrap_or(s.radius_mm);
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
                out.push_str("</g>");
            }
            SceneNode::VectorPath(vp) => {
                if vp.anchors.is_empty() {
                    return;
                }
                let wf = self.world_flipped(nid, &node);
                let d = vector_path_d(&vp.anchors, vp.closed);
                let fill = vp
                    .fill
                    .as_ref()
                    .map(|p| self.paint(p))
                    .unwrap_or_else(|| "none".into());
                let stroke = if vp.stroke_pt > 0.0 {
                    vp.stroke.as_ref().map(|p| self.paint(p))
                } else {
                    None
                };
                let sw = vp.stroke_pt * MM_PER_PT;
                let _ = write!(
                    out,
                    "<g id=\"{}\" transform=\"{}\"{op}>",
                    esc(nid.as_str()),
                    matrix(&wf)
                );
                let _ = write!(out, "<path d=\"{d}\" fill=\"{fill}\"");
                match &stroke {
                    Some(c) => {
                        let cap = vp.line_cap.map(|x| x.as_str()).unwrap_or("round");
                        let join = vp.line_join.map(|x| x.as_str()).unwrap_or("round");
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
                if !vp.closed && vp.anchors.len() >= 2 {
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
                out.push_str("</g>");
            }
            SceneNode::LinkedPanel(p) => {
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}>", esc(nid.as_str()), matrix(&world));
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
                        let _ = write!(out, "<image x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" preserveAspectRatio=\"none\" href=\"data:image/png;base64,{data}\"/>",
                            n(p.width_mm), n(p.height_mm));
                    }
                    (Some(e), Some(b)) if e.media.mime == Mime::Svg => {
                        let raw_svg = String::from_utf8_lossy(&b);
                        let cfg = figsmith_core::figsmith_svg::firewall::FirewallConfig {
                            allow_embedded_raster: true,
                            ..Default::default()
                        };
                        match figsmith_core::figsmith_svg::firewall::sanitize_and_validate(&raw_svg, &cfg)
                            .ok()
                            .and_then(|clean| svg_inner(&clean.clean_xml, &format!("{}-", nid.as_str())))
                        {
                            Some((body, vb)) => {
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
                out.push_str("</g>");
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
                let mut d = format!("M{} {}", n(route[0][0]), n(route[0][1]));
                let curve = c.route == figsmith_core::schema::Route::Curve && route.len() == 4;
                if curve {
                    let _ = write!(d, "C{} {} {} {} {} {}", n(route[1][0]), n(route[1][1]), n(route[2][0]), n(route[2][1]), n(route[3][0]), n(route[3][1]));
                } else {
                    for p in &route[1..] {
                        let _ = write!(d, "L{} {}", n(p[0]), n(p[1]));
                    }
                }
                let dash = if c.kind == ConnectorKind::Transport {
                    format!(" stroke-dasharray=\"{} {}\"", n(w * 4.0), n(w * 3.0))
                } else {
                    String::new()
                };
                let _ = write!(out, "<g id=\"{}\"{op}><path d=\"{d}\" fill=\"none\" stroke=\"{color}\" stroke-width=\"{}\" stroke-linecap=\"round\" stroke-linejoin=\"round\"{dash}/>",
                    esc(nid.as_str()), n(w));
                let last = route[route.len() - 1];
                let prev = route[route.len() - 2];
                let end_dir = [last[0] - prev[0], last[1] - prev[1]];
                let first = route[0];
                let second = route[1];
                let start_dir = [first[0] - second[0], first[1] - second[1]];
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
                let _ = write!(out, "<g id=\"{}\" transform=\"{}\"{op}><path d=\"M{} {}L{} {}\" stroke=\"{ink}\" stroke-width=\"{}\" fill=\"none\"/><text x=\"{}\" y=\"{}\" font-family=\"Arimo\" font-size=\"{}\" text-anchor=\"middle\" fill=\"{ink}\">{}</text></g>",
                    esc(nid.as_str()), matrix(&pw), n(bx.x), n(ly), n(bx.x + bx.w), n(ly), n(sw), n(bx.x + bx.w / 2.0), n(ty), n(em), esc(&label));
            }
        }
    }
}

fn trim_num(v: f64) -> String {
    let s = format!("{v:.3}");
    s.trim_end_matches('0').trim_end_matches('.').to_owned()
}

/// Lower the document into a standalone SVG at physical size (mm user units).
pub fn lower(doc: &FigSmithDocV1, inputs: &RenderInputs<'_>) -> Result<Lowered, Failure> {
    let tree = figsmith_core::schema::validate(doc)?;
    let geom = SceneGeometry::build(doc, &tree, &ShapedMetrics);
    let w = doc.artboard.width_mm;
    let h = doc.artboard.height_mm;
    let mut em = Emitter {
        doc,
        tree,
        geom,
        inputs,
        defs: String::new(),
        clip_seq: 0,
        unavailable: BTreeSet::new(),
        quarantined: BTreeSet::new(),
    };
    let mut body = String::new();
    for layer in &doc.layers {
        if !layer.visible {
            continue;
        }
        let _ = write!(body, "<g id=\"layer-{}\">", esc(layer.id.as_str()));
        for r in &layer.roots {
            em.node(&mut body, r);
        }
        body.push_str("</g>");
    }
    // Overlays (preview only).
    match inputs.overlay {
        Overlay::None => {}
        Overlay::Bounds => {
            for nid in &em.tree.order {
                if let Some(b) = em.geom.bounds.get(nid) {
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
    let mut svg = String::with_capacity(body.len() + 512);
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
    let _ = write!(
        svg,
        "<rect x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" fill=\"{}\"/>",
        n(w),
        n(h),
        doc.artboard.background_hex.as_str()
    );
    svg.push_str(&body);
    svg.push_str("</svg>\n");
    Ok(Lowered {
        svg,
        unavailable: em.unavailable.into_iter().collect(),
        quarantined: em.quarantined.into_iter().collect(),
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
    let artboard = ArtboardMm {
        width_mm: w,
        height_mm: h,
    };
    let spec = doc.spec();
    let raster_target = |d: u32| match spec.target_px {
        Some([pw, ph]) => RasterTarget::ExactPixels {
            width_px: pw,
            height_px: ph,
            dpi: 300,
        },
        None => RasterTarget::Dpi(d),
    };
    let (bytes, out_dpi, px) = match kind {
        ExportKind::Svg => {
            let s = exporter
                .export_svg(
                    svg,
                    &SvgExportOptions {
                        width_mm: w,
                        height_mm: h,
                        outline_text,
                        metadata: metadata_for(doc),
                    },
                )
                .map_err(exp_err)?;
            (s.into_bytes(), None, None)
        }
        ExportKind::Pdf => {
            let b = exporter
                .export_pdf(
                    svg,
                    &PdfOptions {
                        width_mm: w,
                        height_mm: h,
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
            let r = exporter
                .export_plos_tiff(svg, artboard, max)
                .map_err(exp_err)?;
            let o = r.output;
            (o.bytes, Some(o.dpi), Some([o.width_px, o.height_px]))
        }
        ExportKind::Eps | ExportKind::EpsCmyk => {
            let md = metadata_for(doc);
            let mut opts = EpsOptions::new(w, h);
            opts.color_space = if kind == ExportKind::EpsCmyk {
                EpsColorSpace::Cmyk
            } else {
                EpsColorSpace::Rgb
            };
            opts.title = md.title;
            opts.attribution = md.attribution;
            let b = exporter.export_eps(svg, &opts).map_err(exp_err)?;
            (b, None, None)
        }
        ExportKind::Pptx => {
            let mut opts = PptxOptions::new(w, h);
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
                width_mm: w,
                height_mm: h,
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
    let format_ok = verify_encoded(kind, &bytes);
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
mod tests {
    use super::*;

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
    fn svg_inner_prefixes_ids() {
        let (body, vb) = svg_inner(
            "<svg viewBox=\"0 0 10 20\"><defs><linearGradient id=\"g\"/></defs><path fill=\"url(#g)\"/></svg>",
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
}
