//! Canonical `FigSmithDocV1` scene graph, spatial R-tree index, Reviewer #2
//! pre-submission auditor (`FIG-001`..`FIG-015`), pure-Rust `ruzstd` `.fspack`
//! loader, and CC-BY 3.0/4.0 provenance ledger.

pub use figsmith_bio;
pub use figsmith_svg;

use rstar::{RTree, RTreeObject, AABB};
use ruzstd::decoding::FrameDecoder;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use thiserror::Error;

/// Canonical FigSmith document schema version (`Ruling R-03`).
pub const SCENE_SCHEMA_VERSION: &str = "1.0.0";

/// Default multiplexed desktop loopback port (`Ruling R-06`).
pub const LOOPBACK_PORT: u16 = 47861;

/// Canonical icon grid size in SVG user units (`Ruling R-05`).
pub const CANONICAL_ICON_VIEWBOX: u32 = 128;

/// Zstandard frame magic bytes (`0xFD2FB528`, little-endian) for `.fspack` verification.
pub const ZSTD_FRAME_MAGIC: [u8; 4] = [0x28, 0xB5, 0x2F, 0xFD];

/// Core document and `.fspack` runtime errors.
#[derive(Debug, Error)]
pub enum CoreError {
    #[error("invalid .fspack archive: {0}")]
    InvalidPack(String),
    #[error("serialization error: {0}")]
    Serialization(#[from] serde_json::Error),
}

/// Minimal document header stub for `.figsmith` plain-text canonical JSON (`Ruling R-03`).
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

/// Axis-aligned scene node entry stored in the `rstar 0.14` spatial index.
#[derive(Debug, Clone, PartialEq)]
pub struct SpatialBounds {
    pub node_id: String,
    pub min: [f64; 2],
    pub max: [f64; 2],
}

impl RTreeObject for SpatialBounds {
    type Envelope = AABB<[f64; 2]>;

    fn envelope(&self) -> Self::Envelope {
        AABB::from_corners(self.min, self.max)
    }
}

/// Build an empty spatial R-tree scaffold verifying `rstar 0.14` linkage.
pub fn empty_spatial_index() -> RTree<SpatialBounds> {
    RTree::new()
}

/// Construct a pure-Rust `ruzstd` frame decoder (`Ruling R-02`: zero C FFI `zstd-sys`).
pub fn new_fspack_decoder() -> FrameDecoder {
    FrameDecoder::new()
}

/// Compute lowercase hex SHA-256 digest for content-addressed asset and BioSuite provenance.
pub fn sha256_hex(bytes: &[u8]) -> String {
    let digest = Sha256::digest(bytes);
    let mut out = String::with_capacity(64);
    for byte in digest {
        use std::fmt::Write as _;
        let _ = write!(&mut out, "{byte:02x}");
    }
    out
}
