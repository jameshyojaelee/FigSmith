//! Canonical `FigSmithDocV1` scene graph (`.figsmith` / `.figsmithz`), `rstar` spatial index,
//! deterministic command dispatcher with undo/redo, Reviewer #2 pre-submission auditor
//! (`FIG-001`..`FIG-015`), pure-Rust `ruzstd` `.fspack` loader, provenance ledger and
//! BioSuite bridge state. Contract: `docs/SCENE_SCHEMA_V1.md`.
//!
//! Pure Rust, no C FFI; builds for native targets and `wasm32-unknown-unknown`.

pub use figsmith_bio;
pub use figsmith_geom;
pub use figsmith_svg;

pub mod appearance;
pub mod auditor;
pub mod bio_typeset;
pub mod biosuite;
pub mod canon;
pub mod color;
pub mod commands;
pub mod data_plot;
pub mod diff;
pub mod editorial_shaders;
pub mod error;
pub mod instances;
pub mod io;
pub mod motion;
pub mod outline;
pub mod pack;
pub mod preflight;
pub mod salience;
pub mod schema;
pub mod spatial;
pub mod svg_inspect;
pub mod typeset;

#[cfg(test)]
mod pro_fixtures;
#[cfg(test)]
mod pro_tests;
#[cfg(test)]
mod tests;

use ruzstd::decoding::FrameDecoder;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

pub use error::{CoreError, Failure, FailureCode};
pub use salience::VisualRole;
pub use schema::FigSmithDocV1;
pub use spatial::SpatialBounds;

/// Canonical FigSmith document schema version (`Ruling R-03`), bare semver.
pub const SCENE_SCHEMA_VERSION: &str = "1.0.0";

/// Default multiplexed desktop loopback port (`Ruling R-06`).
pub const LOOPBACK_PORT: u16 = 47861;

/// Headless-only fallback port when Desktop holds [`LOOPBACK_PORT`].
pub const HEADLESS_FALLBACK_PORT: u16 = 47862;

/// Canonical icon grid size in SVG user units (`Ruling R-05`).
pub const CANONICAL_ICON_VIEWBOX: u32 = 128;

/// Zstandard frame magic bytes (`0xFD2FB528`, little-endian) for `.fspack` verification.
pub const ZSTD_FRAME_MAGIC: [u8; 4] = [0x28, 0xB5, 0x2F, 0xFD];

/// Build metadata header stub (§1 native adapter boundary). Never serialized as a scene;
/// the file DTO writes `schemaVersion = "figsmith-v" + SCENE_SCHEMA_VERSION`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct FigSmithDocHeader {
    pub schema_version: String,
    pub title: String,
}

impl Default for FigSmithDocHeader {
    fn default() -> Self {
        Self {
            schema_version: SCENE_SCHEMA_VERSION.to_string(),
            title: "Untitled Figure".to_string(),
        }
    }
}

/// Build an empty spatial R-tree (kept for API compatibility).
pub fn empty_spatial_index() -> rstar::RTree<SpatialBounds> {
    rstar::RTree::new()
}

/// Construct a pure-Rust `ruzstd` frame decoder (`Ruling R-02`: zero C FFI `zstd-sys`).
pub fn new_fspack_decoder() -> FrameDecoder {
    FrameDecoder::new()
}

/// Lowercase hex SHA-256 digest of exact bytes (§1 `Hash`).
pub fn sha256_hex(bytes: &[u8]) -> String {
    let digest = Sha256::digest(bytes);
    let mut out = String::with_capacity(64);
    for byte in digest {
        use std::fmt::Write as _;
        let _ = write!(&mut out, "{byte:02x}");
    }
    out
}
