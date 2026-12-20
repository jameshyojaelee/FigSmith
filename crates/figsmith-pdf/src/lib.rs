//! Lean internal `usvg 0.51` -> `krilla 0.8.2` vector PDF bridge (`Ruling R-01`).
//!
//! Avoids `krilla-svg 0.8.1` (which pulls `usvg 0.47` + `fontdb 0.23` + `memmap2`)
//! so Desktop, CLI, and Web Studio WASM share one `usvg 0.51` + `fontdb 0.24`
//! (`default-features = false`) pipeline over shared `tiny-skia-path 0.12`.

pub use figsmith_core;

use thiserror::Error;

/// Errors emitted during `usvg 0.51` -> `krilla 0.8.2` PDF conversion.
#[derive(Debug, Error)]
pub enum PdfBridgeError {
    #[error("PDF serialization failed: {0}")]
    EncodeFailed(String),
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
