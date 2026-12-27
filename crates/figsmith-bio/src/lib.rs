//! Pure-Rust parametric biological geometry primitives for FigSmith.
//!
//! V1.0 modules (Ruling R-14 scope lock; PDB/AlphaFold vectorization is V2.0):
//!
//! * [`membrane`]: curvature-adaptive lipid bilayers and vesicles with
//!   transmembrane receptor docking (exclusion-gap carving + tangent transforms).
//! * [`nucleic`]: 130-degree asymmetric-groove B-DNA along arbitrary cubic
//!   spines, dot-bracket RNA stem-loops, and linear gene/plasmid tracks.
//! * [`microplate`]: ANSI/SLAS 6-384 well plates bound to SigCurve's
//!   `ParsedPlateRead` JSON and simple well CSV, with Oklab colormaps.
//! * [`connectors`]: SBGN-style pathway arrows, orthogonal/cubic routing,
//!   experimental timelines, calibrated scale bars, and labware.
//! * [`svg_emit`]: deterministic, Illustrator-ready SVG serialization.
//!
//! Everything is pure Rust (kurbo + serde + thiserror), has no I/O and no
//! clocks, and compiles for both native targets and `wasm32-unknown-unknown`.

pub mod color;
pub mod connectors;
pub mod membrane;
pub mod microplate;
pub mod nucleic;
pub mod protein;
pub mod spine;
pub mod svg_emit;

mod json_lite;

use kurbo::BezPath;
use serde::{Deserialize, Serialize};
use thiserror::Error;

pub use color::{BioTheme, Colormap, Rgb};
pub use spine::{Spine, SpineFrame};
pub use svg_emit::{emit_svg_document, Group, Node, PathData, Style};

/// Crate version string.
pub const CRATE_VERSION: &str = env!("CARGO_PKG_VERSION");

/// Errors produced by parametric biological primitive generators.
#[derive(Debug, Clone, PartialEq, Error)]
pub enum BioGeometryError {
    #[error("invalid biological primitive parameter: {0}")]
    InvalidParameter(String),
    #[error("degenerate spine: {0}")]
    DegenerateSpine(String),
    #[error("non-finite coordinate in {0}")]
    NonFinite(String),
    #[error("parse error: {0}")]
    Parse(String),
    #[error("unsupported topology: {0}")]
    UnsupportedTopology(String),
}

/// Crate-wide result alias.
pub type BioResult<T> = Result<T, BioGeometryError>;

/// Supported V1.0 parametric biological primitive kinds.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum BioPrimitiveKind {
    LipidBilayer,
    BDnaHelix,
    RnaHairpin,
    GeneTrack,
    Microplate,
    SbgnConnector,
    Timeline,
    ScaleBar,
    Labware,
}

/// A connection point exposed by a primitive (position + unit outward normal).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AnchorPort {
    pub id: String,
    pub x: f64,
    pub y: f64,
    /// Unit outward normal (connectors leave/enter along this direction).
    pub nx: f64,
    pub ny: f64,
}

impl AnchorPort {
    pub fn new(id: impl Into<String>, x: f64, y: f64, nx: f64, ny: f64) -> Self {
        let len = (nx * nx + ny * ny).sqrt();
        let (nx, ny) = if len > 1e-12 && len.is_finite() {
            (nx / len, ny / len)
        } else {
            (1.0, 0.0)
        };
        AnchorPort {
            id: id.into(),
            x,
            y,
            nx,
            ny,
        }
    }
}

/// Common interface of every live parametric biological primitive.
pub trait BioPrimitive {
    /// Primitive kind tag.
    fn kind(&self) -> BioPrimitiveKind;
    /// Deterministically evaluate the primitive into an SVG node group.
    fn evaluate(&self, theme: &BioTheme) -> BioResult<Group>;
    /// Live anchor ports for magnetic connector attachment.
    fn anchor_ports(&self) -> BioResult<Vec<AnchorPort>>;
}

/// Return an empty `kurbo::BezPath` scaffold helper verifying `kurbo 0.13` linkage.
pub fn empty_path() -> BezPath {
    BezPath::new()
}
