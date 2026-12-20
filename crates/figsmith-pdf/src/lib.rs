//! Lean internal `usvg 0.51` -> `krilla 0.8.2` vector PDF bridge (`Ruling R-01`).
//!
//! Avoids `krilla-svg 0.8.1` (which pulls `usvg 0.47` + `fontdb 0.23` + `memmap2`)
//! so Desktop, CLI, and Web Studio WASM share one `usvg 0.51` + `fontdb 0.24`
//! (`default-features = false`) pipeline over shared `tiny-skia-path 0.12`.
//!
//! The node-by-node conversion in [`bridge`] is an adaptation of the design of the upstream
//! `krilla-svg 0.8.1` crate (Copyright (c) Laurenz Stampfl, licensed `MIT OR Apache-2.0`,
//! <https://github.com/LaurenzV/krilla>), ported to the `usvg 0.51` `FontResolver` /
//! `FontKey` text API. See the repository `THIRD_PARTY_NOTICES.md`.
//!
//! # Units
//! `usvg` trees are measured in CSS px (96 per inch). PDF pages are measured in points
//! (72 per inch). FigSmith artboards are measured in millimetres, so the page size is
//! `mm * 72 / 25.4` pt and the tree is scaled by `page_pt / tree.size()` onto it.

pub mod bridge;
pub mod fonts;
pub mod metadata;

use krilla::geom::Size;
use krilla::page::PageSettings;
use krilla::{Document, SerializeSettings};
use thiserror::Error;

pub use bridge::{draw_tree, BridgeSettings};
pub use fonts::{FaceRole, FontBundle, FontFace};
pub use metadata::{AttributionEntry, PdfMetadata};

/// Exact millimetre -> PostScript point factor (`1 mm = 72 / 25.4 pt`).
pub const MM_TO_PT: f64 = 72.0 / 25.4;

/// Convert millimetres to PDF points (`1 mm = 72 / 25.4 pt`).
pub fn mm_to_pt(mm: f64) -> f64 {
    mm * MM_TO_PT
}

/// Convert PDF points to millimetres.
pub fn pt_to_mm(pt: f64) -> f64 {
    pt / MM_TO_PT
}

/// Errors emitted during `usvg 0.51` -> `krilla 0.8.2` PDF conversion.
#[derive(Debug, Error)]
pub enum PdfBridgeError {
    #[error("PDF serialization failed: {0}")]
    EncodeFailed(String),
    #[error("invalid page size {width_mm} x {height_mm} mm (must be finite and > 0)")]
    InvalidPageSize { width_mm: f64, height_mm: f64 },
    #[error("SVG parse failed: {0}")]
    SvgParse(String),
    #[error("font error: {0}")]
    Font(String),
}

/// Options for [`svg_tree_to_pdf`].
#[derive(Debug, Clone)]
pub struct PdfOptions {
    /// Physical page width in millimetres.
    pub width_mm: f64,
    /// Physical page height in millimetres.
    pub height_mm: f64,
    /// `false` (default): glyphs are embedded as selectable, searchable TrueType (Type 42 /
    /// CIDFontType2) text with `/ToUnicode` maps. `true`: glyphs are drawn as vector outlines.
    pub outline_text: bool,
    /// Supersampling factor for SVG filter effects that must be rasterized (PDF has no filters).
    pub filter_scale: f32,
    /// Deflate-compress content streams (default `true`).
    pub compress: bool,
    /// Document info + XMP metadata (title, creator, attribution ledger).
    pub metadata: PdfMetadata,
}

impl Default for PdfOptions {
    fn default() -> Self {
        Self {
            width_mm: 89.0,
            height_mm: 60.0,
            outline_text: false,
            filter_scale: 4.0,
            compress: true,
            metadata: PdfMetadata::default(),
        }
    }
}

/// Convert a parsed `usvg 0.51` tree into a single-page vector PDF whose `/MediaBox` is exactly
/// `width_mm x height_mm` (converted with `1 mm = 72/25.4 pt`). The tree is scaled
/// (non-uniformly if aspect ratios differ) to fill the page.
///
/// Output is byte-deterministic for identical inputs: no clock is read and no random IDs are
/// generated.
pub fn svg_tree_to_pdf(tree: &usvg::Tree, options: &PdfOptions) -> Result<Vec<u8>, PdfBridgeError> {
    let (w_mm, h_mm) = (options.width_mm, options.height_mm);
    if !(w_mm.is_finite() && h_mm.is_finite() && w_mm > 0.0 && h_mm > 0.0) {
        return Err(PdfBridgeError::InvalidPageSize {
            width_mm: w_mm,
            height_mm: h_mm,
        });
    }
    let w_pt = mm_to_pt(w_mm) as f32;
    let h_pt = mm_to_pt(h_mm) as f32;

    let serialize_settings = SerializeSettings {
        compress_content_streams: options.compress,
        xmp_metadata: true,
        ..SerializeSettings::default()
    };

    let mut document = Document::new_with(serialize_settings);
    {
        let page_settings =
            PageSettings::from_wh(w_pt, h_pt).ok_or(PdfBridgeError::InvalidPageSize {
                width_mm: w_mm,
                height_mm: h_mm,
            })?;
        let mut page = document.start_page_with(page_settings);
        let mut surface = page.surface();
        let size = Size::from_wh(w_pt, h_pt).ok_or(PdfBridgeError::InvalidPageSize {
            width_mm: w_mm,
            height_mm: h_mm,
        })?;
        let settings = BridgeSettings {
            embed_text: !options.outline_text,
            filter_scale: options.filter_scale,
        };
        draw_tree(&mut surface, tree, size, settings);
        surface.finish();
        page.finish();
    }

    document.set_metadata(options.metadata.to_krilla());
    if let Some(file) = options.metadata.attribution_embedded_file() {
        // Ignored if the configured PDF standard forbids embedded files.
        let _ = document.embed_file(file);
    }

    document
        .finish()
        .map_err(|e| PdfBridgeError::EncodeFailed(format!("{e:?}")))
}

/// Parse SVG text with the bundled fonts (see [`FontBundle::parse_svg`]) and convert it to PDF.
pub fn svg_str_to_pdf(
    svg: &str,
    fonts: &FontBundle,
    options: &PdfOptions,
) -> Result<Vec<u8>, PdfBridgeError> {
    let tree = fonts.parse_svg(svg)?;
    svg_tree_to_pdf(&tree, options)
}

/// Create a fresh in-memory `fontdb 0.24` database with zero filesystem / `memmap2` calls.
pub fn empty_font_database() -> fontdb::Database {
    fontdb::Database::new()
}

/// Create an empty `krilla 0.8.2` PDF document scaffold.
pub fn new_pdf_document() -> krilla::Document {
    krilla::Document::new()
}

/// Return default sandboxed `usvg 0.51` parsing options (`resources_dir = None`).
pub fn default_usvg_options() -> usvg::Options {
    usvg::Options {
        resources_dir: None,
        ..Default::default()
    }
}

/// Return identity `tiny-skia` transform verifying shared `tiny-skia` / `krilla` geometry types.
pub fn identity_transform() -> tiny_skia::Transform {
    tiny_skia::Transform::identity()
}
