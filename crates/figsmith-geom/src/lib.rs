//! Pure-Rust Illustrator-grade 2D geometry kernel for FigSmith.
//!
//! All coordinates are expressed in millimeters (`mm`) using standard finite
//! IEEE-754 `f64` values, with zero I/O, zero clocks, and full determinism so
//! the crate compiles cleanly for both native targets and `wasm32`.
//!
//! # Modules
//!
//! * [`boolean`] — Curve-preserving live 2D booleans (`Unite`, `Subtract`,
//!   `Intersect`, `Exclude`) operating directly on [`kurbo::BezPath`] without
//!   destructive polygonization.
//! * [`width`] — Variable-width and calligraphic stroke expansion using
//!   Fritsch–Carlson monotone cubic interpolation of width stops and cubic
//!   Bézier outline fitting.
//! * [`routing`] — `rstar`-accelerated obstacle-avoiding connector routing
//!   (`AutoOrthogonal` and `AutoOrganic`) with parallel-bus nudging and exact
//!   crossing-jump detection.

pub mod boolean;
pub mod routing;
pub mod width;

use kurbo::{BezPath, PathEl, Point};
use thiserror::Error;

pub use boolean::{
    boolean_op, boolean_op_with_options, hausdorff_distance, path_area, point_in_path,
    winding_number, BooleanOp, BooleanOptions, FillRule,
};
pub use routing::{
    route_batch, route_connector, ConnectorSpec, CrossingJump, ObstacleIndex, ObstacleRect,
    PortAnchor, PortDir, RouteOptions, RouteStyle, RoutedConnector,
};
pub use width::{
    expand_stroke, expand_stroke_with_profile, StrokeCap, StrokeJoin, StrokeOptions, WidthProfile,
    WidthStop,
};

/// Crate version string.
pub const CRATE_VERSION: &str = env!("CARGO_PKG_VERSION");

/// Errors returned by `figsmith-geom` operations.
///
/// Every public entry point validates finite inputs and geometric invariants
/// and returns a structured [`GeomError`] instead of panicking.
#[derive(Debug, Clone, PartialEq, Error)]
pub enum GeomError {
    /// A coordinate or scalar parameter was NaN or infinite.
    #[error("non-finite value in {0}")]
    NonFinite(String),

    /// A caller-supplied parameter violated domain constraints.
    #[error("invalid geometry parameter: {0}")]
    InvalidParameter(String),

    /// An operation received a degenerate or unsupported geometric configuration.
    #[error("degenerate geometry: {0}")]
    DegenerateGeometry(String),

    /// No collision-free route could be found between the requested ports.
    #[error("unroutable connector: {0}")]
    Unroutable(String),
}

/// Crate-wide result alias.
pub type GeomResult<T> = Result<T, GeomError>;

/// Validate that a scalar `f64` is finite.
#[inline]
pub(crate) fn check_finite_scalar(v: f64, label: &str) -> GeomResult<f64> {
    if v.is_finite() {
        Ok(v)
    } else {
        Err(GeomError::NonFinite(label.to_string()))
    }
}

/// Validate that a `kurbo::Point` has finite coordinates.
#[inline]
pub(crate) fn check_finite_point(p: Point, label: &str) -> GeomResult<Point> {
    if p.x.is_finite() && p.y.is_finite() {
        Ok(p)
    } else {
        Err(GeomError::NonFinite(label.to_string()))
    }
}

/// Validate that every coordinate in a `kurbo::BezPath` is finite.
pub(crate) fn check_finite_path(path: &BezPath, label: &str) -> GeomResult<()> {
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) | PathEl::LineTo(p) => {
                check_finite_point(p, label)?;
            }
            PathEl::QuadTo(p1, p2) => {
                check_finite_point(p1, label)?;
                check_finite_point(p2, label)?;
            }
            PathEl::CurveTo(p1, p2, p3) => {
                check_finite_point(p1, label)?;
                check_finite_point(p2, label)?;
                check_finite_point(p3, label)?;
            }
            PathEl::ClosePath => {}
        }
    }
    Ok(())
}
