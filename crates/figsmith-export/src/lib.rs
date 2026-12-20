//! Publication-grade vector and raster export pipeline for FigSmith.
//!
//! Supports clean standalone SVG, Type-42 editable-text PDF (`figsmith-pdf`),
//! high-DPI PNG, and PLOS-PACE flat RGB8 LZW TIFF (`<= 10 MB`), backed by the
//! two unmodified `SIL OFL-1.1` font families (`Arimo` and `STIX Two Math`, Ruling R-04).

pub use figsmith_core;
pub use figsmith_pdf;

use serde::{Deserialize, Serialize};
use thiserror::Error;

/// The two unmodified `SIL OFL-1.1` bundled font families (`Ruling R-04`).
pub const BUNDLED_FONT_FAMILIES: [&str; 2] = ["Arimo", "STIX Two Math"];

/// Supported V1.0 publication export formats.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExportFormat {
    Svg,
    Pdf,
    Png,
    TiffPlosPace,
}

/// Export pipeline errors.
#[derive(Debug, Error)]
pub enum ExportError {
    #[error("PDF export error: {0}")]
    Pdf(#[from] figsmith_pdf::PdfBridgeError),
    #[error("core error: {0}")]
    Core(#[from] figsmith_core::CoreError),
}

/// Create an empty in-memory `fontdb 0.24` database ready to receive unmodified OFL-1.1 fonts.
pub fn new_export_font_db() -> fontdb::Database {
    figsmith_pdf::empty_font_database()
}

/// Render an already-parsed `usvg 0.51` tree into a `tiny-skia` pixmap via `resvg 0.51`.
pub fn render_tree_to_pixmap(tree: &usvg::Tree, pixmap: &mut tiny_skia::Pixmap) {
    resvg::render(tree, tiny_skia::Transform::identity(), &mut pixmap.as_mut());
}
