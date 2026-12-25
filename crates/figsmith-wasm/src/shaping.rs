//! Real text engines injected into the auditor and the frame builder (feature `export`).
//!
//! * [`ShapedMetrics`]: `TextMetrics` from actual usvg 0.51 shaping with the bundled Arimo +
//!   STIX Two Math faces (`is_shaped() == true`, required for FIG-005 completeness).
//! * [`Coverage`]: `GlyphCoverage` from the faces' cmaps (skrifa 0.50) for FIG-002.
//! * [`outline_text`]: glyph outlines for the §5 `Frame` (the display list has no text op).

use std::sync::Arc;

use figsmith_core::auditor::GlyphCoverage;
use figsmith_core::schema::{BoxMm, TextNode, MM_PER_PT};
use figsmith_core::spatial::{
    area_text_extent, Affine, FaceQuery, HeuristicTextMetrics, TextMetrics,
};
use figsmith_core::typeset::layout_lines;
use figsmith_export::figsmith_pdf::FontBundle;
use skrifa::instance::{LocationRef, Size};
use skrifa::attribute::Style;
use skrifa::string::StringId;
use skrifa::{FontRef, MetadataProvider};
use usvg::tiny_skia_path::PathSegment;

use crate::bioflat::normalize_hex;
use crate::display::{TextPrim, TextStyle};
use crate::geom::{num, Seg};
use crate::lower::run_prim;
use crate::svg_out::text_element;

/// Loaded font bundle plus raw face bytes for cmap lookups.
#[derive(Clone)]
pub struct Fonts {
    pub bundle: FontBundle,
    faces: Vec<Arc<Vec<u8>>>,
    styles: Vec<FaceStyle>,
}

/// Family and style of one loaded face (same order as `Fonts::faces`).
#[derive(Clone, Default)]
struct FaceStyle {
    family: String,
    bold: bool,
    italic: bool,
}

impl FaceStyle {
    fn read(data: &[u8]) -> FaceStyle {
        let Ok(f) = FontRef::new(data) else {
            return FaceStyle::default();
        };
        let a = f.attributes();
        FaceStyle {
            family: f
                .localized_strings(StringId::FAMILY_NAME)
                .english_or_first()
                .map(|s| s.to_string())
                .unwrap_or_default(),
            bold: a.weight.value() >= 600.0,
            italic: a.style != Style::Normal,
        }
    }
}

impl Fonts {
    pub fn new(bundle: FontBundle) -> Fonts {
        let faces: Vec<_> = bundle.faces().iter().map(|f| f.data.clone()).collect();
        let styles = faces.iter().map(|d| FaceStyle::read(d)).collect();
        Fonts {
            bundle,
            faces,
            styles,
        }
    }

    pub fn families(&self) -> Vec<String> {
        self.bundle.families()
    }

    /// True when any face maps the scalar.
    pub fn covers(&self, ch: char) -> bool {
        self.faces.iter().any(|d| {
            FontRef::new(d)
                .map(|f| f.charmap().map(ch).is_some())
                .unwrap_or(false)
        })
    }

    /// Advance of one scalar in em: requested family, Arimo, then any face that has it.
    fn advance_em(&self, ch: char, q: FaceQuery<'_>) -> f64 {
        let em = |bytes: &[u8]| {
            let f = FontRef::new(bytes).ok()?;
            let gid = f.charmap().map(ch)?;
            let (size, loc) = (Size::unscaled(), LocationRef::default());
            let adv = f.glyph_metrics(size, loc).advance_width(gid)?;
            Some(f64::from(adv) / f64::from(f.metrics(size, loc).units_per_em))
        };
        let family = |name: &str| {
            let hits = || {
                let both = self.styles.iter().zip(&self.faces);
                both.filter(|(s, _)| s.family.eq_ignore_ascii_case(name))
            };
            // Exact style first, then whatever the family offers.
            hits()
                .find(|(s, _)| s.bold == q.bold && s.italic == q.italic)
                .or_else(|| hits().next())
                .and_then(|(_, d)| em(d))
        };
        q.family
            .and_then(family)
            .or_else(|| family("Arimo"))
            .or_else(|| self.faces.iter().find_map(|d| em(d)))
            .unwrap_or(0.6)
    }

    /// Parse a one-text SVG in local units (1 user unit = 1 local unit; text at its anchor).
    fn parse_text(&self, t: &TextPrim) -> Option<usvg::Tree> {
        let svg = format!(
            "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"1\" height=\"1\" viewBox=\"0 0 1 1\">{}</svg>",
            text_element(t, "fs-textpath")
        );
        self.bundle.parse_svg(&svg).ok()
    }
}

/// Text prim for a scene text node at its first-baseline anchor (local mm); measurement only.
pub fn node_text_prim(node: &TextNode, metrics: &dyn TextMetrics) -> TextPrim {
    let lines = layout_lines(node, metrics)
        .into_iter()
        .map(|l| l.into_iter().map(|r| run_prim(r, "#000000".into())).collect())
        .collect();
    TextPrim {
        lines,
        size: node.font_pt * MM_PER_PT,
        align: node.align,
        at: [0.0, 0.0],
        style: TextStyle {
            family: node.font_family.clone(),
            line_height: node.line_height_em(),
            spacing: node.letter_spacing(),
            ..TextStyle::default()
        },
    }
}

/// Shaped text boxes (ink bounds) relative to the first-baseline anchor.
pub struct ShapedMetrics<'a> {
    pub fonts: &'a Fonts,
}

impl TextMetrics for ShapedMetrics<'_> {
    fn text_box(&self, node: &TextNode) -> BoxMm {
        let fallback = || HeuristicTextMetrics::default().text_box(node);
        let Some(tree) = self.fonts.parse_text(&node_text_prim(node, self)) else {
            return fallback();
        };
        match tree.root().abs_bounding_box() {
            Some(r) if r.width() > 0.0 || r.height() > 0.0 => {
                let ink = BoxMm {
                    x: r.left() as f64,
                    y: r.top() as f64,
                    w: r.width() as f64,
                    h: r.height() as f64,
                };
                if node.box_width_mm.is_none() {
                    return ink;
                }
                let (x, w) = area_text_extent(node, 0.0);
                ink.union(&BoxMm { x, w, ..ink })
            }
            _ => fallback(),
        }
    }
    fn advance_mm(&self, text: &str, font_pt: f64, face: FaceQuery<'_>) -> f64 {
        let em = font_pt * MM_PER_PT;
        text.chars().map(|c| self.fonts.advance_em(c, face)).sum::<f64>() * em
    }
    fn is_shaped(&self) -> bool {
        true
    }
}

/// cmap coverage across Arimo + STIX Two Math.
pub struct Coverage<'a> {
    pub fonts: &'a Fonts,
}

impl GlyphCoverage for Coverage<'_> {
    fn missing_glyphs(&self, text: &str, _bold: bool, _italic: bool) -> Vec<char> {
        let mut out: Vec<char> = text
            .chars()
            .filter(|c| !c.is_control() && !self.fonts.covers(*c))
            .collect();
        out.sort_unstable();
        out.dedup();
        out
    }
}

/// Glyph outline paths `(segments in the prim's local units, fill hex)`.
pub fn outline_text(fonts: &Fonts, t: &TextPrim) -> Vec<(Vec<Seg>, String)> {
    let Some(tree) = fonts.parse_text(t) else {
        return Vec::new();
    };
    let mut out = Vec::new();
    walk(tree.root(), &mut out);
    out
}

fn walk(g: &usvg::Group, out: &mut Vec<(Vec<Seg>, String)>) {
    for n in g.children() {
        match n {
            usvg::Node::Group(c) => walk(c, out),
            usvg::Node::Text(t) => walk(t.flattened(), out),
            usvg::Node::Path(p) => {
                let Some(fill) = p.fill() else { continue };
                let usvg::Paint::Color(c) = fill.paint() else {
                    continue;
                };
                let hex = normalize_hex(&format!("#{:02X}{:02X}{:02X}", c.red, c.green, c.blue))
                    .unwrap_or_else(|| "#000000".into());
                let ts = p.abs_transform();
                let m = Affine {
                    a: ts.sx as f64,
                    b: ts.ky as f64,
                    c: ts.kx as f64,
                    d: ts.sy as f64,
                    e: ts.tx as f64,
                    f: ts.ty as f64,
                };
                let pt = |q: usvg::tiny_skia_path::Point| m.apply([q.x as f64, q.y as f64]);
                let mut segs = Vec::new();
                let mut cur = [0.0, 0.0];
                for s in p.data().segments() {
                    match s {
                        PathSegment::MoveTo(a) => {
                            cur = pt(a);
                            segs.push(Seg::M(cur));
                        }
                        PathSegment::LineTo(a) => {
                            cur = pt(a);
                            segs.push(Seg::L(cur));
                        }
                        PathSegment::QuadTo(q, a) => {
                            let (q, a) = (pt(q), pt(a));
                            let c1 = [cur[0] + 2.0 / 3.0 * (q[0] - cur[0]), cur[1] + 2.0 / 3.0 * (q[1] - cur[1])];
                            let c2 = [a[0] + 2.0 / 3.0 * (q[0] - a[0]), a[1] + 2.0 / 3.0 * (q[1] - a[1])];
                            segs.push(Seg::C(c1, c2, a));
                            cur = a;
                        }
                        PathSegment::CubicTo(a, b, c) => {
                            cur = pt(c);
                            segs.push(Seg::C(pt(a), pt(b), cur));
                        }
                        PathSegment::Close => segs.push(Seg::Z),
                    }
                }
                out.push((segs, hex));
            }
            usvg::Node::Image(_) => {}
        }
    }
}

/// Human-readable face summary (no paths).
pub fn describe(fonts: &Fonts) -> String {
    format!("{} faces / {}", fonts.faces.len(), num(fonts.families().len() as f64))
}
