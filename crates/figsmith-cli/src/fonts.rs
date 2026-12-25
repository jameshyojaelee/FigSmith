//! Bundled, unmodified SIL OFL-1.1 fonts (`assets/fonts/{arimo,stix-two-math}`, Ruling R-04)
//! plus the advance-width text engine used by the auditor (FIG-001/002/005) and the
//! semantic composition macros.
//!
//! Shaping model: per-scalar advance widths from the real `hmtx` tables (Arimo face by
//! weight/style, STIX Two Math fallback for scalars Arimo lacks), explicit LF breaks only,
//! 1.2 em line advance, sub/super scale 0.7. No kerning or ligatures (Arimo has no `liga`
//! for Latin; kerning is ignored), so boxes are conservative within a few percent.

use std::sync::OnceLock;

use figsmith_core::auditor::GlyphCoverage;
use figsmith_core::schema::{Baseline, BoxMm, TextNode, MM_PER_PT};
use figsmith_core::spatial::{area_text_extent, FaceQuery, TextMetrics};
use figsmith_core::typeset::{layout_lines, line_width};
use figsmith_pdf::FontBundle;
use skrifa::instance::{LocationRef, Size};
use skrifa::{FontRef, MetadataProvider};

pub const ARIMO_REGULAR: &[u8] = include_bytes!("../../../assets/fonts/arimo/Arimo-Regular.ttf");
pub const ARIMO_BOLD: &[u8] = include_bytes!("../../../assets/fonts/arimo/Arimo-Bold.ttf");
pub const ARIMO_ITALIC: &[u8] = include_bytes!("../../../assets/fonts/arimo/Arimo-Italic.ttf");
pub const ARIMO_BOLD_ITALIC: &[u8] =
    include_bytes!("../../../assets/fonts/arimo/Arimo-BoldItalic.ttf");
pub const STIX_TWO_MATH: &[u8] =
    include_bytes!("../../../assets/fonts/stix-two-math/STIXTwoMath-Regular.ttf");

/// `(file name, bytes)` of every bundled face, in deterministic load order.
pub fn bundled_faces() -> [(&'static str, &'static [u8]); 5] {
    [
        ("arimo/Arimo-Regular.ttf", ARIMO_REGULAR),
        ("arimo/Arimo-Bold.ttf", ARIMO_BOLD),
        ("arimo/Arimo-Italic.ttf", ARIMO_ITALIC),
        ("arimo/Arimo-BoldItalic.ttf", ARIMO_BOLD_ITALIC),
        ("stix-two-math/STIXTwoMath-Regular.ttf", STIX_TWO_MATH),
    ]
}

/// The process-wide export font bundle (parsed once).
pub fn font_bundle() -> &'static FontBundle {
    static B: OnceLock<FontBundle> = OnceLock::new();
    B.get_or_init(|| {
        FontBundle::from_faces(bundled_faces().iter().map(|(n, b)| (*n, b.to_vec())))
            .expect("bundled OFL fonts are valid sfnt files")
    })
}

struct Face {
    font: FontRef<'static>,
    upem: f32,
    ascent: f32,
    descent: f32,
}

impl Face {
    fn new(bytes: &'static [u8]) -> Face {
        let font = FontRef::new(bytes).expect("bundled font parses");
        let m = font.metrics(Size::unscaled(), LocationRef::default());
        Face {
            upem: m.units_per_em as f32,
            ascent: m.ascent,
            descent: -m.descent,
            font,
        }
    }
    fn has(&self, c: char) -> bool {
        self.font.charmap().map(c).is_some()
    }
    /// Advance in em, or None when the face lacks the scalar.
    fn advance_em(&self, c: char) -> Option<f64> {
        let gid = self.font.charmap().map(c)?;
        let adv = self
            .font
            .glyph_metrics(Size::unscaled(), LocationRef::default())
            .advance_width(gid)?;
        Some((adv / self.upem) as f64)
    }
}

struct Faces {
    regular: Face,
    bold: Face,
    italic: Face,
    bold_italic: Face,
    math: Face,
}

fn faces() -> &'static Faces {
    static F: OnceLock<Faces> = OnceLock::new();
    F.get_or_init(|| Faces {
        regular: Face::new(ARIMO_REGULAR),
        bold: Face::new(ARIMO_BOLD),
        italic: Face::new(ARIMO_ITALIC),
        bold_italic: Face::new(ARIMO_BOLD_ITALIC),
        math: Face::new(STIX_TWO_MATH),
    })
}

fn arimo(bold: bool, italic: bool) -> &'static Face {
    let f = faces();
    match (bold, italic) {
        (false, false) => &f.regular,
        (true, false) => &f.bold,
        (false, true) => &f.italic,
        (true, true) => &f.bold_italic,
    }
}

/// Advance of one scalar in em (Arimo, then STIX Two Math, else 0.6 em notdef box).
pub fn advance_em(c: char, bold: bool, italic: bool) -> f64 {
    if c == '\n' {
        return 0.0;
    }
    arimo(bold, italic)
        .advance_em(c)
        .or_else(|| faces().math.advance_em(c))
        .unwrap_or(0.6)
}

/// Advance of one scalar in em for a requested face: only the bundled math family differs from
/// the default Arimo → STIX Two Math order.
fn face_advance_em(c: char, face: FaceQuery<'_>) -> f64 {
    let math = face
        .family
        .filter(|f| f.eq_ignore_ascii_case(figsmith_pdf::fonts::MATH_FAMILY))
        .and_then(|_| faces().math.advance_em(c));
    math.unwrap_or_else(|| advance_em(c, face.bold, face.italic))
}

/// Width in mm of a plain single-line string at `font_pt`.
pub fn string_width_mm(s: &str, font_pt: f64, bold: bool) -> f64 {
    s.chars().map(|c| advance_em(c, bold, false)).sum::<f64>() * font_pt * MM_PER_PT
}

/// Arimo ascent / descent in em (positive values).
pub fn vertical_em() -> (f64, f64) {
    let r = &faces().regular;
    ((r.ascent / r.upem) as f64, (r.descent / r.upem) as f64)
}

/// Real-advance text metrics (reports `is_shaped() == true`).
#[derive(Debug, Clone, Copy, Default)]
pub struct ShapedMetrics;

impl ShapedMetrics {
    /// Per-line widths in mm.
    pub fn line_widths(node: &TextNode) -> Vec<f64> {
        if node.box_width_mm.is_some() {
            return layout_lines(node, &ShapedMetrics)
                .iter()
                .map(|l| line_width(node, l, &ShapedMetrics))
                .collect();
        }
        let em = node.font_pt * MM_PER_PT;
        let spacing = node.letter_spacing();
        let mut lines = vec![0.0f64];
        for run in &node.runs {
            let k = match run.baseline {
                Baseline::Normal => 1.0,
                _ => 0.7,
            };
            for c in run.text.chars() {
                if c == '\n' {
                    lines.push(0.0);
                } else if let Some(last) = lines.last_mut() {
                    let face = FaceQuery {
                        family: node.font_family.as_deref(),
                        bold: run.bold,
                        italic: run.italic,
                    };
                    *last += (face_advance_em(c, face) + spacing) * em * k;
                }
            }
        }
        lines
    }
}

impl TextMetrics for ShapedMetrics {
    fn text_box(&self, node: &TextNode) -> BoxMm {
        let em = node.font_pt * MM_PER_PT;
        let widths = Self::line_widths(node);
        let w = widths.iter().copied().fold(0.0, f64::max);
        let (asc, desc) = vertical_em();
        let n = widths.len().max(1) as f64;
        let has_super = node.runs.iter().any(|r| r.baseline == Baseline::Super);
        let has_sub = node.runs.iter().any(|r| r.baseline == Baseline::Sub);
        let top_extra = if has_super { 0.35 * em } else { 0.0 };
        let bottom_extra = if has_sub { 0.2 * em } else { 0.0 };
        let top = -asc * em - top_extra;
        let h = asc * em + top_extra + (n - 1.0) * node.line_height_em() * em + desc * em + bottom_extra;
        let (x, w) = area_text_extent(node, w);
        BoxMm { x, y: top, w, h }
    }
    fn is_shaped(&self) -> bool {
        true
    }
    fn advance_mm(&self, text: &str, font_pt: f64, face: FaceQuery<'_>) -> f64 {
        text.chars().map(|c| face_advance_em(c, face)).sum::<f64>() * font_pt * MM_PER_PT
    }
}

/// Glyph coverage after Arimo → STIX Two Math fallback (FIG-002).
#[derive(Debug, Clone, Copy, Default)]
pub struct BundledGlyphs;

impl GlyphCoverage for BundledGlyphs {
    fn missing_glyphs(&self, text: &str, bold: bool, italic: bool) -> Vec<char> {
        let mut out: Vec<char> = text
            .chars()
            .filter(|c| !c.is_control())
            .filter(|c| !arimo(bold, italic).has(*c) && !faces().math.has(*c))
            .collect();
        out.sort_unstable();
        out.dedup();
        out
    }
}

/// True when every scalar in `s` is covered by the bundled faces.
pub fn covered(s: &str, bold: bool) -> bool {
    BundledGlyphs.missing_glyphs(s, bold, false).is_empty()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn arimo_advances_are_real() {
        // Arimo is metric-compatible with Arial: 'M' = 1706/2048 em, space = 569/2048 em.
        assert!((advance_em('M', false, false) - 1706.0 / 2048.0).abs() < 1e-6);
        assert!((advance_em(' ', false, false) - 569.0 / 2048.0).abs() < 1e-6);
        assert!(BundledGlyphs.missing_glyphs("Ca²⁺ ∑ αβ", false, false).is_empty());
        assert_eq!(
            BundledGlyphs.missing_glyphs("\u{1F9EC}", false, false),
            vec!['\u{1F9EC}']
        );
    }
}
