//! `rstar`-accelerated obstacle-avoiding connector router.
//!
//! Supports both [`RouteStyle::AutoOrthogonal`] (visibility-graph A* with
//! deterministic bend penalties, parallel-bus nudging, and crossing-jump bridge
//! arcs) and [`RouteStyle::AutoOrganic`] (corridor-constrained smooth cubic
//! Bézier routing with obstacle collision verification).
//!
//! Coordinates follow FigSmith's millimeter y-down canvas convention:
//! `North = (0, -1)`, `South = (0, +1)`, `East = (+1, 0)`, `West = (-1, 0)`.

use std::cmp::Ordering;
use std::collections::{BTreeMap, BinaryHeap};

use kurbo::{BezPath, CubicBez, Line, ParamCurve, ParamCurveArclen, ParamCurveExtrema, Point, Vec2};
use rstar::{RTree, RTreeObject, AABB};
use serde::{Deserialize, Serialize};

use crate::{check_finite_scalar, GeomError, GeomResult};

const INTERIOR_EPS: f64 = 1e-7;
const COORD_DEDUP_EPS: f64 = 1e-5;
const CLEARANCE_PENALTY_FACTOR: f64 = 40.0;

/// Maximum visibility-graph grid cells (`nx * ny`) permitted before rejecting as unroutable.
pub const MAX_GRID_CELLS: usize = 250_000;
/// Maximum A* state expansions permitted per connector before rejecting as unroutable.
pub const MAX_ASTAR_EXPANSIONS: usize = 100_000;

/// Visual routing style for connectors.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RouteStyle {
    /// Axis-aligned Manhattan routing with visibility-graph A*, bus nudging, and crossing jumps.
    AutoOrthogonal,
    /// Corridor-constrained smooth cubic Bézier routing avoiding all obstacle interiors.
    AutoOrganic,
}

/// Cardinal departure/arrival direction for a port anchor (y-down canvas frame).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PortDir {
    North,
    South,
    East,
    West,
    /// Let the router choose the optimal unblocked cardinal direction.
    Auto,
}

impl PortDir {
    /// Unit direction vector in y-down coordinates (or `(0, 0)` for [`PortDir::Auto`]).
    pub fn unit_vec(self) -> Vec2 {
        match self {
            PortDir::North => Vec2::new(0.0, -1.0),
            PortDir::South => Vec2::new(0.0, 1.0),
            PortDir::East => Vec2::new(1.0, 0.0),
            PortDir::West => Vec2::new(-1.0, 0.0),
            PortDir::Auto => Vec2::ZERO,
        }
    }

    fn opposite(self) -> Self {
        match self {
            PortDir::North => PortDir::South,
            PortDir::South => PortDir::North,
            PortDir::East => PortDir::West,
            PortDir::West => PortDir::East,
            PortDir::Auto => PortDir::Auto,
        }
    }

    fn cardinal_index(self) -> Option<usize> {
        match self {
            PortDir::North => Some(0),
            PortDir::South => Some(1),
            PortDir::East => Some(2),
            PortDir::West => Some(3),
            PortDir::Auto => None,
        }
    }

    fn from_cardinal_index(idx: usize) -> Self {
        match idx {
            0 => PortDir::North,
            1 => PortDir::South,
            2 => PortDir::East,
            _ => PortDir::West,
        }
    }
}

/// Axis-aligned rectangular obstacle with an optional personal clearance halo.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ObstacleRect {
    pub id: String,
    pub min_x: f64,
    pub min_y: f64,
    pub max_x: f64,
    pub max_y: f64,
    pub clearance_mm: f64,
}

impl ObstacleRect {
    /// Construct a new obstacle rectangle (normalizing `min <= max` while preserving `NaN`
    /// so validation rejects non-finite inputs instead of silently dropping `NaN`).
    pub fn new(
        id: impl Into<String>,
        min_x: f64,
        min_y: f64,
        max_x: f64,
        max_y: f64,
        clearance_mm: f64,
    ) -> Self {
        let (lo_x, hi_x) = if max_x < min_x {
            (max_x, min_x)
        } else {
            (min_x, max_x)
        };
        let (lo_y, hi_y) = if max_y < min_y {
            (max_y, min_y)
        } else {
            (min_y, max_y)
        };
        Self {
            id: id.into(),
            min_x: lo_x,
            min_y: lo_y,
            max_x: hi_x,
            max_y: hi_y,
            clearance_mm,
        }
    }

    fn validate(&self) -> GeomResult<()> {
        check_finite_scalar(self.min_x, "ObstacleRect.min_x")?;
        check_finite_scalar(self.min_y, "ObstacleRect.min_y")?;
        check_finite_scalar(self.max_x, "ObstacleRect.max_x")?;
        check_finite_scalar(self.max_y, "ObstacleRect.max_y")?;
        check_finite_scalar(self.clearance_mm, "ObstacleRect.clearance_mm")?;
        if self.clearance_mm < 0.0 {
            return Err(GeomError::InvalidParameter(format!(
                "ObstacleRect '{}' clearance_mm must be non-negative",
                self.id
            )));
        }
        Ok(())
    }

    /// Test whether a point lies strictly inside this obstacle's hard interior.
    #[inline]
    pub fn contains_interior_point(&self, p: Point) -> bool {
        p.x > self.min_x + INTERIOR_EPS
            && p.x < self.max_x - INTERIOR_EPS
            && p.y > self.min_y + INTERIOR_EPS
            && p.y < self.max_y - INTERIOR_EPS
    }

    /// Test whether a straight line segment intersects this obstacle's hard interior.
    pub fn intersects_segment_interior(&self, a: Point, b: Point) -> bool {
        let min_x = self.min_x + INTERIOR_EPS;
        let max_x = self.max_x - INTERIOR_EPS;
        let min_y = self.min_y + INTERIOR_EPS;
        let max_y = self.max_y - INTERIOR_EPS;
        if min_x >= max_x || min_y >= max_y {
            return false;
        }
        // Liang–Barsky clipping against open interior box.
        let dx = b.x - a.x;
        let dy = b.y - a.y;
        let mut t0 = 0.0_f64;
        let mut t1 = 1.0_f64;

        let checks = [
            (-dx, a.x - min_x),
            (dx, max_x - a.x),
            (-dy, a.y - min_y),
            (dy, max_y - a.y),
        ];
        for (p, q) in checks {
            if p.abs() < 1e-15 {
                if q <= 0.0 {
                    return false;
                }
            } else {
                let r = q / p;
                if p < 0.0 {
                    if r > t1 {
                        return false;
                    }
                    if r > t0 {
                        t0 = r;
                    }
                } else {
                    if r < t0 {
                        return false;
                    }
                    if r < t1 {
                        t1 = r;
                    }
                }
            }
        }
        t0 < t1 - 1e-12
    }
}

/// Connection endpoint position and preferred exit/entry direction.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct PortAnchor {
    pub x: f64,
    pub y: f64,
    pub dir: PortDir,
}

impl PortAnchor {
    pub fn new(x: f64, y: f64, dir: PortDir) -> Self {
        Self { x, y, dir }
    }

    #[inline]
    pub fn point(&self) -> Point {
        Point::new(self.x, self.y)
    }

    fn validate(&self, label: &str) -> GeomResult<()> {
        check_finite_scalar(self.x, &format!("{label}.x"))?;
        check_finite_scalar(self.y, &format!("{label}.y"))?;
        Ok(())
    }
}

/// Configuration parameters for obstacle-avoiding connector routing.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct RouteOptions {
    /// Default clearance distance around obstacles (mm, default `2.0`).
    pub grid_clearance_mm: f64,
    /// Equivalent length penalty per 90° bend in A* search (mm, default `8.0`).
    pub bend_penalty: f64,
    /// Center-to-center spacing when nudging parallel connectors sharing a corridor (mm, default `1.5`).
    pub bus_spacing_mm: f64,
    /// Bridge arc radius at orthogonal crossings (mm, default `1.2`; `0.0` disables jump arcs).
    pub crossing_jump_radius_mm: f64,
}

impl Default for RouteOptions {
    fn default() -> Self {
        Self {
            grid_clearance_mm: 2.0,
            bend_penalty: 8.0,
            bus_spacing_mm: 1.5,
            crossing_jump_radius_mm: 1.2,
        }
    }
}

impl RouteOptions {
    fn validate(&self) -> GeomResult<()> {
        check_finite_scalar(self.grid_clearance_mm, "grid_clearance_mm")?;
        check_finite_scalar(self.bend_penalty, "bend_penalty")?;
        check_finite_scalar(self.bus_spacing_mm, "bus_spacing_mm")?;
        check_finite_scalar(self.crossing_jump_radius_mm, "crossing_jump_radius_mm")?;
        if self.grid_clearance_mm < 0.0
            || self.bend_penalty < 0.0
            || self.bus_spacing_mm < 0.0
            || self.crossing_jump_radius_mm < 0.0
        {
            return Err(GeomError::InvalidParameter(
                "RouteOptions parameters must be non-negative".to_string(),
            ));
        }
        Ok(())
    }
}

/// Specification for one connector in a [`route_batch`] call.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ConnectorSpec {
    pub id: String,
    pub source: PortAnchor,
    pub target: PortAnchor,
    pub style: RouteStyle,
}

/// Exact crossing location where two routed orthogonal connectors intersect.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CrossingJump {
    pub x: f64,
    pub y: f64,
    pub over_connector: String,
    pub under_connector: String,
    pub radius_mm: f64,
}

/// Result of routing a single connector.
#[derive(Debug, Clone)]
pub struct RoutedConnector {
    pub id: String,
    pub path: BezPath,
    pub waypoints: Vec<Point>,
    pub jumps: Vec<CrossingJump>,
    pub bend_count: usize,
    pub length_mm: f64,
}

// -----------------------------------------------------------------------------
// rstar Spatial Index over Obstacles
// -----------------------------------------------------------------------------

#[derive(Debug, Clone)]
struct IndexedObstacle {
    rect: ObstacleRect,
    eff_clearance: f64,
    expanded_aabb: AABB<[f64; 2]>,
}

impl RTreeObject for IndexedObstacle {
    type Envelope = AABB<[f64; 2]>;

    fn envelope(&self) -> Self::Envelope {
        self.expanded_aabb
    }
}

/// Prebuilt `rstar::RTree` spatial index over expanded obstacle AABBs.
#[derive(Debug, Clone)]
pub struct ObstacleIndex {
    obstacles: Vec<ObstacleRect>,
    tree: RTree<IndexedObstacle>,
    base_xs: Vec<f64>,
    base_ys: Vec<f64>,
    world_bounds: Option<(f64, f64, f64, f64)>,
    frame_pad: f64,
}

impl ObstacleIndex {
    /// Build an [`ObstacleIndex`] from a slice of obstacles and default grid clearance.
    pub fn build(obstacles: &[ObstacleRect], grid_clearance_mm: f64) -> GeomResult<Self> {
        check_finite_scalar(grid_clearance_mm, "grid_clearance_mm")?;
        if grid_clearance_mm < 0.0 {
            return Err(GeomError::InvalidParameter(
                "grid_clearance_mm must be non-negative".to_string(),
            ));
        }

        let mut normalized = Vec::with_capacity(obstacles.len());
        let mut entries = Vec::with_capacity(obstacles.len());
        let mut xs = Vec::with_capacity(obstacles.len() * 3 + 4);
        let mut ys = Vec::with_capacity(obstacles.len() * 3 + 4);

        let mut w_min_x = f64::INFINITY;
        let mut w_min_y = f64::INFINITY;
        let mut w_max_x = f64::NEG_INFINITY;
        let mut w_max_y = f64::NEG_INFINITY;
        let mut max_clr = grid_clearance_mm;

        for obs in obstacles {
            obs.validate()?;
            let norm = ObstacleRect::new(
                obs.id.clone(),
                obs.min_x,
                obs.min_y,
                obs.max_x,
                obs.max_y,
                obs.clearance_mm,
            );
            let c = norm.clearance_mm.max(grid_clearance_mm);
            max_clr = max_clr.max(c);

            w_min_x = w_min_x.min(norm.min_x);
            w_min_y = w_min_y.min(norm.min_y);
            w_max_x = w_max_x.max(norm.max_x);
            w_max_y = w_max_y.max(norm.max_y);

            xs.push(norm.min_x - c);
            xs.push(norm.max_x + c);
            ys.push(norm.min_y - c);
            ys.push(norm.max_y + c);

            let expanded_aabb = AABB::from_corners(
                [norm.min_x - c, norm.min_y - c],
                [norm.max_x + c, norm.max_y + c],
            );
            entries.push(IndexedObstacle {
                rect: norm.clone(),
                eff_clearance: c,
                expanded_aabb,
            });
            normalized.push(norm);
        }

        let tree = RTree::bulk_load(entries);

        // Insert centered alley channels ONLY between obstacle pairs that actually
        // overlap in the orthogonal axis and form a tight gap (< 2 * max_clr).
        let alley_span = 2.0 * max_clr + 1e-3;
        for obs in &normalized {
            // Neighbors to the East overlapping in Y.
            let qx = AABB::from_corners(
                [obs.max_x, obs.min_y],
                [obs.max_x + alley_span, obs.max_y],
            );
            for nb in tree.locate_in_envelope_intersecting(qx) {
                let r = &nb.rect;
                if r.max_y > obs.min_y + INTERIOR_EPS && r.min_y < obs.max_y - INTERIOR_EPS {
                    let gap = r.min_x - obs.max_x;
                    if gap > 1e-4 && gap < alley_span {
                        xs.push(0.5 * (obs.max_x + r.min_x));
                    }
                }
            }
            // Neighbors to the South overlapping in X.
            let qy = AABB::from_corners(
                [obs.min_x, obs.max_y],
                [obs.max_x, obs.max_y + alley_span],
            );
            for nb in tree.locate_in_envelope_intersecting(qy) {
                let r = &nb.rect;
                if r.max_x > obs.min_x + INTERIOR_EPS && r.min_x < obs.max_x - INTERIOR_EPS {
                    let gap = r.min_y - obs.max_y;
                    if gap > 1e-4 && gap < alley_span {
                        ys.push(0.5 * (obs.max_y + r.min_y));
                    }
                }
            }
        }

        let frame_pad = (max_clr * 2.5).max(6.0);
        let world_bounds = if normalized.is_empty() {
            None
        } else {
            xs.push(w_min_x - frame_pad);
            xs.push(w_max_x + frame_pad);
            ys.push(w_min_y - frame_pad);
            ys.push(w_max_y + frame_pad);
            Some((w_min_x, w_min_y, w_max_x, w_max_y))
        };

        sort_and_dedup(&mut xs, COORD_DEDUP_EPS);
        sort_and_dedup(&mut ys, COORD_DEDUP_EPS);

        Ok(Self {
            obstacles: normalized,
            tree,
            base_xs: xs,
            base_ys: ys,
            world_bounds,
            frame_pad,
        })
    }

    /// Return the normalized obstacles stored in this index.
    pub fn obstacles(&self) -> &[ObstacleRect] {
        &self.obstacles
    }

    /// Test whether a straight segment intersects any obstacle's hard interior.
    pub fn segment_intersects_any_interior(&self, a: Point, b: Point) -> bool {
        let query = AABB::from_corners(
            [a.x.min(b.x) - INTERIOR_EPS, a.y.min(b.y) - INTERIOR_EPS],
            [a.x.max(b.x) + INTERIOR_EPS, a.y.max(b.y) + INTERIOR_EPS],
        );
        self.tree
            .locate_in_envelope_intersecting(query)
            .any(|entry| entry.rect.intersects_segment_interior(a, b))
    }

    /// Test whether an entire polyline intersects any obstacle's hard interior.
    pub fn polyline_intersects_any_interior(&self, pts: &[Point]) -> bool {
        pts.windows(2)
            .any(|w| self.segment_intersects_any_interior(w[0], w[1]))
    }

    /// Test whether a straight segment intersects any obstacle's expanded clearance box.
    pub(crate) fn segment_intersects_any_expanded(&self, a: Point, b: Point) -> bool {
        let query = AABB::from_corners(
            [a.x.min(b.x) - INTERIOR_EPS, a.y.min(b.y) - INTERIOR_EPS],
            [a.x.max(b.x) + INTERIOR_EPS, a.y.max(b.y) + INTERIOR_EPS],
        );
        self.tree.locate_in_envelope_intersecting(query).any(|entry| {
            let c = entry.eff_clearance;
            let expanded = ObstacleRect {
                id: String::new(),
                min_x: entry.rect.min_x - c,
                min_y: entry.rect.min_y - c,
                max_x: entry.rect.max_x + c,
                max_y: entry.rect.max_y + c,
                clearance_mm: 0.0,
            };
            expanded.intersects_segment_interior(a, b)
        })
    }

    /// Test whether a cubic Bézier curve intersects any obstacle's hard interior
    /// using exact algebraic cubic–AABB root finding (zero sampling blind spots).
    pub fn cubic_intersects_any_interior(&self, c: CubicBez) -> bool {
        let bb = c.bounding_box();
        let query = AABB::from_corners(
            [bb.x0 - INTERIOR_EPS, bb.y0 - INTERIOR_EPS],
            [bb.x1 + INTERIOR_EPS, bb.y1 + INTERIOR_EPS],
        );
        self.tree
            .locate_in_envelope_intersecting(query)
            .any(|e| cubic_intersects_rect_interior(c, &e.rect))
    }

    /// Cast an axis-aligned ray from `origin` along cardinal `dir` and return
    /// the distance to the nearest hard obstacle wall strictly in front (`> 0`).
    fn ray_distance_to_wall(&self, origin: Point, dir: PortDir) -> f64 {
        let Some((wx0, wy0, wx1, wy1)) = self.world_bounds else {
            return f64::INFINITY;
        };
        let query = match dir {
            PortDir::East => AABB::from_corners(
                [origin.x - INTERIOR_EPS, origin.y - INTERIOR_EPS],
                [wx1 + self.frame_pad, origin.y + INTERIOR_EPS],
            ),
            PortDir::West => AABB::from_corners(
                [wx0 - self.frame_pad, origin.y - INTERIOR_EPS],
                [origin.x + INTERIOR_EPS, origin.y + INTERIOR_EPS],
            ),
            PortDir::South => AABB::from_corners(
                [origin.x - INTERIOR_EPS, origin.y - INTERIOR_EPS],
                [origin.x + INTERIOR_EPS, wy1 + self.frame_pad],
            ),
            PortDir::North => AABB::from_corners(
                [origin.x - INTERIOR_EPS, wy0 - self.frame_pad],
                [origin.x + INTERIOR_EPS, origin.y + INTERIOR_EPS],
            ),
            PortDir::Auto => return f64::INFINITY,
        };

        let mut best = f64::INFINITY;
        for entry in self.tree.locate_in_envelope_intersecting(query) {
            let r = &entry.rect;
            match dir {
                PortDir::East => {
                    if origin.y > r.min_y + INTERIOR_EPS && origin.y < r.max_y - INTERIOR_EPS {
                        if r.min_x >= origin.x - INTERIOR_EPS {
                            best = best.min((r.min_x - origin.x).max(0.0));
                        } else if r.max_x > origin.x + INTERIOR_EPS {
                            // Origin is strictly inside this obstacle.
                            return 0.0;
                        }
                    }
                }
                PortDir::West => {
                    if origin.y > r.min_y + INTERIOR_EPS && origin.y < r.max_y - INTERIOR_EPS {
                        if r.max_x <= origin.x + INTERIOR_EPS {
                            best = best.min((origin.x - r.max_x).max(0.0));
                        } else if r.min_x < origin.x - INTERIOR_EPS {
                            return 0.0;
                        }
                    }
                }
                PortDir::South => {
                    if origin.x > r.min_x + INTERIOR_EPS && origin.x < r.max_x - INTERIOR_EPS {
                        if r.min_y >= origin.y - INTERIOR_EPS {
                            best = best.min((r.min_y - origin.y).max(0.0));
                        } else if r.max_y > origin.y + INTERIOR_EPS {
                            return 0.0;
                        }
                    }
                }
                PortDir::North => {
                    if origin.x > r.min_x + INTERIOR_EPS && origin.x < r.max_x - INTERIOR_EPS {
                        if r.max_y <= origin.y + INTERIOR_EPS {
                            best = best.min((origin.y - r.max_y).max(0.0));
                        } else if r.min_y < origin.y - INTERIOR_EPS {
                            return 0.0;
                        }
                    }
                }
                PortDir::Auto => {}
            }
        }
        best
    }

    /// Measure maximum collision-free transverse shift `[min_neg, max_pos]` for
    /// an axis-aligned segment (`horizontal = true` -> fixed `y`, span `[s0, s1]` in x).
    fn transverse_clearance_bounds(
        &self,
        horizontal: bool,
        coord: f64,
        span_lo: f64,
        span_hi: f64,
        search_range: f64,
    ) -> (f64, f64) {
        let query = if horizontal {
            AABB::from_corners(
                [span_lo + INTERIOR_EPS, coord - search_range],
                [span_hi - INTERIOR_EPS, coord + search_range],
            )
        } else {
            AABB::from_corners(
                [coord - search_range, span_lo + INTERIOR_EPS],
                [coord + search_range, span_hi - INTERIOR_EPS],
            )
        };

        let mut max_neg = search_range;
        let mut max_pos = search_range;
        for entry in self.tree.locate_in_envelope_intersecting(query) {
            let r = &entry.rect;
            let (obs_span_lo, obs_span_hi, obs_t_lo, obs_t_hi) = if horizontal {
                (r.min_x, r.max_x, r.min_y, r.max_y)
            } else {
                (r.min_y, r.max_y, r.min_x, r.max_x)
            };
            if obs_span_hi <= span_lo + INTERIOR_EPS || obs_span_lo >= span_hi - INTERIOR_EPS {
                continue;
            }
            if obs_t_hi <= coord + INTERIOR_EPS {
                max_neg = max_neg.min((coord - obs_t_hi).max(0.0));
            } else if obs_t_lo >= coord - INTERIOR_EPS {
                max_pos = max_pos.min((obs_t_lo - coord).max(0.0));
            } else {
                // Already overlapping transversely.
                return (0.0, 0.0);
            }
        }
        (-max_neg, max_pos)
    }
}

// -----------------------------------------------------------------------------
// Public Entry Points
// -----------------------------------------------------------------------------

/// Route a single connector around obstacles.
pub fn route_connector(
    source: &PortAnchor,
    target: &PortAnchor,
    style: RouteStyle,
    obstacles: &[ObstacleRect],
    options: &RouteOptions,
) -> GeomResult<RoutedConnector> {
    options.validate()?;
    source.validate("source")?;
    target.validate("target")?;
    let index = ObstacleIndex::build(obstacles, options.grid_clearance_mm)?;
    let spec = ConnectorSpec {
        id: "connector".to_string(),
        source: *source,
        target: *target,
        style,
    };
    let mut routed = route_batch_with_index(&[spec], &index, options)?;
    Ok(routed.remove(0))
}

/// Route a batch of connectors around shared obstacles with parallel-bus
/// nudging and exact crossing-jump detection.
pub fn route_batch(
    specs: &[ConnectorSpec],
    obstacles: &[ObstacleRect],
    options: &RouteOptions,
) -> GeomResult<Vec<RoutedConnector>> {
    options.validate()?;
    for (i, s) in specs.iter().enumerate() {
        s.source.validate(&format!("specs[{i}].source"))?;
        s.target.validate(&format!("specs[{i}].target"))?;
    }
    let index = ObstacleIndex::build(obstacles, options.grid_clearance_mm)?;
    route_batch_with_index(specs, &index, options)
}

fn route_batch_with_index(
    specs: &[ConnectorSpec],
    index: &ObstacleIndex,
    options: &RouteOptions,
) -> GeomResult<Vec<RoutedConnector>> {
    let mut waypoints_list: Vec<Vec<Point>> = Vec::with_capacity(specs.len());
    for spec in specs {
        let wps = route_orthogonal_single(&spec.source, &spec.target, index, options)?;
        waypoints_list.push(simplify_orthogonal_waypoints(wps));
    }

    // Apply parallel-bus nudging across all AutoOrthogonal connectors in the batch.
    if options.bus_spacing_mm > 0.0 && specs.len() >= 2 {
        apply_parallel_bus_nudging(specs, &mut waypoints_list, index, options);
        for wps in &mut waypoints_list {
            *wps = simplify_orthogonal_waypoints(std::mem::take(wps));
        }
    }

    // Detect orthogonal crossings between connectors (later index jumps over earlier).
    let mut jumps_per_connector: Vec<Vec<CrossingJump>> = vec![Vec::new(); specs.len()];
    for i in 0..specs.len() {
        if specs[i].style != RouteStyle::AutoOrthogonal {
            continue;
        }
        for j in (i + 1)..specs.len() {
            if specs[j].style != RouteStyle::AutoOrthogonal {
                continue;
            }
            let crossings = detect_orthogonal_crossings(
                &waypoints_list[i],
                &waypoints_list[j],
                &specs[i].id,
                &specs[j].id,
                options.crossing_jump_radius_mm,
            );
            jumps_per_connector[j].extend(crossings);
        }
    }

    // Emit final BezPath & metrics for every connector.
    let mut out = Vec::with_capacity(specs.len());
    for (idx, spec) in specs.iter().enumerate() {
        let wps = std::mem::take(&mut waypoints_list[idx]);
        let candidate_jumps = std::mem::take(&mut jumps_per_connector[idx]);
        let (path, jumps) = match spec.style {
            RouteStyle::AutoOrthogonal => {
                emit_orthogonal_path(&wps, &candidate_jumps, index, options.crossing_jump_radius_mm)
            }
            RouteStyle::AutoOrganic => (emit_organic_corridor_path(&wps, index), Vec::new()),
        };
        let bend_count = wps.len().saturating_sub(2);
        let length_mm = path_arclen(&path);
        out.push(RoutedConnector {
            id: spec.id.clone(),
            path,
            waypoints: wps,
            jumps,
            bend_count,
            length_mm,
        });
    }

    Ok(out)
}

/// Exact algebraic test for whether `c([0, 1])` intersects the open interior of `obs`.
///
/// Finds all exact real roots of `cx(t) = x0/x1` and `cy(t) = y0/y1` in `(0, 1)`,
/// partitions `[0, 1]` at those roots, and tests interval midpoints. Because the curve
/// cannot cross any interior box boundary inside an open sub-interval, this test has
/// zero sagitta or chord-sampling blind spots.
fn cubic_intersects_rect_interior(c: CubicBez, obs: &ObstacleRect) -> bool {
    let x0 = obs.min_x + INTERIOR_EPS;
    let x1 = obs.max_x - INTERIOR_EPS;
    let y0 = obs.min_y + INTERIOR_EPS;
    let y1 = obs.max_y - INTERIOR_EPS;
    if x0 >= x1 || y0 >= y1 {
        return false;
    }
    if obs.contains_interior_point(c.p0) || obs.contains_interior_point(c.p3) {
        return true;
    }
    let bb = c.bounding_box();
    if bb.x1 <= x0 || bb.x0 >= x1 || bb.y1 <= y0 || bb.y0 >= y1 {
        return false;
    }

    // Power-basis coefficients for cx(t) and cy(t).
    let ax = c.p3.x - 3.0 * c.p2.x + 3.0 * c.p1.x - c.p0.x;
    let bx = 3.0 * (c.p2.x - 2.0 * c.p1.x + c.p0.x);
    let cx = 3.0 * (c.p1.x - c.p0.x);
    let dx = c.p0.x;

    let ay = c.p3.y - 3.0 * c.p2.y + 3.0 * c.p1.y - c.p0.y;
    let by = 3.0 * (c.p2.y - 2.0 * c.p1.y + c.p0.y);
    let cy = 3.0 * (c.p1.y - c.p0.y);
    let dy = c.p0.y;

    let mut ts = Vec::with_capacity(16);
    ts.push(0.0_f64);
    solve_cubic_roots_unit(ax, bx, cx, dx - x0, &mut ts);
    solve_cubic_roots_unit(ax, bx, cx, dx - x1, &mut ts);
    solve_cubic_roots_unit(ay, by, cy, dy - y0, &mut ts);
    solve_cubic_roots_unit(ay, by, cy, dy - y1, &mut ts);
    ts.push(1.0_f64);
    ts.sort_by(f64::total_cmp);

    for w in ts.windows(2) {
        if w[1] - w[0] > 1e-12 {
            let mid = 0.5 * (w[0] + w[1]);
            if obs.contains_interior_point(c.eval(mid)) {
                return true;
            }
        }
    }
    false
}

fn solve_cubic_roots_unit(a: f64, b: f64, c: f64, d: f64, out: &mut Vec<f64>) {
    let eval = |t: f64| ((a * t + b) * t + c) * t + d;
    let mut breaks = [0.0_f64, 1.0, 1.0, 1.0];
    let mut nb = 1usize;

    // Bracket using real roots of derivative 3*a*t^2 + 2*b*t + c = 0.
    let qa = 3.0 * a;
    let qb = 2.0 * b;
    let qc = c;
    if qa.abs() < 1e-14 {
        if qb.abs() > 1e-14 {
            let r = -qc / qb;
            if r > 1e-9 && r < 1.0 - 1e-9 {
                breaks[nb] = r;
                nb += 1;
            }
        }
    } else {
        let disc = qb * qb - 4.0 * qa * qc;
        if disc >= 0.0 {
            let sq = disc.sqrt();
            let mut r1 = (-qb - sq) / (2.0 * qa);
            let mut r2 = (-qb + sq) / (2.0 * qa);
            if r1 > r2 {
                std::mem::swap(&mut r1, &mut r2);
            }
            if r1 > 1e-9 && r1 < 1.0 - 1e-9 {
                breaks[nb] = r1;
                nb += 1;
            }
            if r2 > 1e-9 && r2 < 1.0 - 1e-9 && (r2 - r1).abs() > 1e-12 {
                breaks[nb] = r2;
                nb += 1;
            }
        }
    }
    breaks[nb] = 1.0;
    nb += 1;

    for i in 0..(nb - 1) {
        let mut lo = breaks[i];
        let mut hi = breaks[i + 1];
        let ylo = eval(lo);
        let yhi = eval(hi);
        if ylo.abs() < 1e-13 {
            if lo > 1e-9 && lo < 1.0 - 1e-9 {
                out.push(lo);
            }
            continue;
        }
        if (ylo < 0.0 && yhi > 0.0) || (ylo > 0.0 && yhi < 0.0) {
            let inc = yhi > ylo;
            for _ in 0..52 {
                let mid = 0.5 * (lo + hi);
                let ym = eval(mid);
                if ym.abs() < 1e-14 || (hi - lo) < 1e-13 {
                    lo = mid;
                    hi = mid;
                    break;
                }
                if (ym < 0.0) == inc {
                    lo = mid;
                } else {
                    hi = mid;
                }
            }
            let r = 0.5 * (lo + hi);
            if r > 1e-9 && r < 1.0 - 1e-9 {
                out.push(r);
            }
        }
    }
}

// -----------------------------------------------------------------------------
// Visibility Graph + Deterministic A* Orthogonal Router
// -----------------------------------------------------------------------------

fn choose_escape_point(
    port: &PortAnchor,
    other: &PortAnchor,
    index: &ObstacleIndex,
    desired_escape: f64,
) -> GeomResult<(Point, PortDir)> {
    let origin = port.point();
    let esc_base = desired_escape.max(0.5);

    let candidate_dirs: Vec<PortDir> = match port.dir {
        PortDir::Auto => {
            let mut dirs = vec![PortDir::East, PortDir::West, PortDir::South, PortDir::North];
            // Sort by alignment toward `other`.
            let to_other = other.point() - origin;
            dirs.sort_by(|a, b| {
                let da = a.unit_vec().dot(to_other);
                let db = b.unit_vec().dot(to_other);
                db.total_cmp(&da)
            });
            dirs
        }
        d => {
            // Prefer the requested direction first; fall back to orthogonal directions only if blocked flush.
            let mut dirs = vec![d];
            for alt in [PortDir::North, PortDir::South, PortDir::East, PortDir::West] {
                if alt != d && alt != d.opposite() {
                    dirs.push(alt);
                }
            }
            dirs.push(d.opposite());
            dirs
        }
    };

    for dir in candidate_dirs {
        let wall_dist = index.ray_distance_to_wall(origin, dir);
        if wall_dist <= 1e-6 {
            continue;
        }
        // Check if `other` sits straight ahead closer than `esc_base`.
        let v = dir.unit_vec();
        let to_other = other.point() - origin;
        let along = to_other.dot(v);
        let perp = to_other.cross(v).abs();
        let mut step = esc_base.min(wall_dist * 0.5);
        if perp < 1e-5 && along > 1e-6 && along < 2.0 * step {
            step = 0.5 * along;
        }
        let esc = origin + v * step;
        if !index.segment_intersects_any_interior(origin, esc) {
            return Ok((esc, dir));
        }
    }

    // If the port sits strictly on open canvas with zero obstacle hit at origin itself, allow zero escape.
    let inside_hard = index
        .obstacles()
        .iter()
        .any(|r| r.contains_interior_point(origin));
    if !inside_hard {
        return Ok((origin, port.dir));
    }

    Err(GeomError::Unroutable(format!(
        "port at ({:.3}, {:.3}) is trapped inside an obstacle interior",
        origin.x, origin.y
    )))
}

fn route_orthogonal_single(
    source: &PortAnchor,
    target: &PortAnchor,
    index: &ObstacleIndex,
    options: &RouteOptions,
) -> GeomResult<Vec<Point>> {
    let sp = source.point();
    let tp = target.point();

    // Reject trapped endpoints even when source == target.
    if index
        .obstacles()
        .iter()
        .any(|o| o.contains_interior_point(sp))
    {
        return Err(GeomError::Unroutable(format!(
            "source port at ({:.3}, {:.3}) is trapped inside an obstacle interior",
            sp.x, sp.y
        )));
    }
    if index
        .obstacles()
        .iter()
        .any(|o| o.contains_interior_point(tp))
    {
        return Err(GeomError::Unroutable(format!(
            "target port at ({:.3}, {:.3}) is trapped inside an obstacle interior",
            tp.x, tp.y
        )));
    }

    if sp.distance(tp) < 1e-7 {
        return Ok(vec![sp]);
    }

    let (src_esc, src_dir) =
        choose_escape_point(source, target, index, options.grid_clearance_mm)?;
    let (dst_esc, dst_dir) =
        choose_escape_point(target, source, index, options.grid_clearance_mm)?;

    // Fast path: directly facing unobstructed straight line that ALSO respects obstacle clearances.
    if (sp.x - tp.x).abs() < 1e-6 || (sp.y - tp.y).abs() < 1e-6 {
        let seg_dir_vec = (tp - sp).normalize();
        let src_ok = source.dir == PortDir::Auto || source.dir.unit_vec().dot(seg_dir_vec) > 0.99;
        let dst_ok =
            target.dir == PortDir::Auto || target.dir.unit_vec().dot(-seg_dir_vec) > 0.99;
        if src_ok && dst_ok && !index.segment_intersects_any_expanded(sp, tp) {
            return Ok(vec![sp, tp]);
        }
    }

    let try_solve_on_grid =
        |xs: &[f64], ys: &[f64], max_exact_expansions: usize| -> GeomResult<Vec<Point>> {
            let nx = xs.len();
            let ny = ys.len();
            if nx.saturating_mul(ny) > MAX_GRID_CELLS {
                return Err(GeomError::Unroutable(format!(
                    "visibility grid ({nx}x{ny} = {} cells) exceeds MAX_GRID_CELLS ({MAX_GRID_CELLS})",
                    nx.saturating_mul(ny)
                )));
            }
            let src_ix = nearest_index(xs, src_esc.x);
            let src_iy = nearest_index(ys, src_esc.y);
            let dst_ix = nearest_index(xs, dst_esc.x);
            let dst_iy = nearest_index(ys, dst_esc.y);
            let (h_cost, v_cost) = build_grid_edge_costs(xs, ys, index);

            match run_astar_grid(
                xs,
                ys,
                &h_cost,
                &v_cost,
                (src_ix, src_iy),
                (dst_ix, dst_iy),
                src_dir,
                dst_dir,
                options.bend_penalty,
                1.0,
                max_exact_expansions,
            ) {
                Ok(pts) => Ok(pts),
                Err(_) if max_exact_expansions < MAX_ASTAR_EXPANSIONS => {
                    // Fallback to weighted A* (still strictly forbids hard obstacle interiors).
                    run_astar_grid(
                        xs,
                        ys,
                        &h_cost,
                        &v_cost,
                        (src_ix, src_iy),
                        (dst_ix, dst_iy),
                        src_dir,
                        dst_dir,
                        options.bend_penalty,
                        1.5,
                        MAX_ASTAR_EXPANSIONS - max_exact_expansions,
                    )
                }
                Err(e) => Err(e),
            }
        };

    let mut grid_pts_opt: Option<Vec<Point>> = None;

    // Stage 1: Fast local ROI visibility grid for dense scenes (> 40 obstacles).
    if index.obstacles().len() > 40 {
        let dist = sp.distance(tp);
        let roi_margin = (dist * 0.35).clamp(25.0, 120.0);
        let (xs, ys) = build_grid_coords(
            index,
            sp,
            src_esc,
            tp,
            dst_esc,
            Some(roi_margin),
            160,
        );
        if let Ok(pts) = try_solve_on_grid(&xs, &ys, 30_000) {
            grid_pts_opt = Some(pts);
        }
    }

    // Stage 2: Exact full-canvas Hanan grid whenever it fits comfortably within 80k cells.
    if grid_pts_opt.is_none() && index.base_xs.len().saturating_mul(index.base_ys.len()) <= 80_000 {
        let (xs, ys) = build_grid_coords(index, sp, src_esc, tp, dst_esc, None, usize::MAX);
        match try_solve_on_grid(&xs, &ys, 50_000) {
            Ok(pts) => grid_pts_opt = Some(pts),
            Err(e) => {
                // If full exact grid failed with exact+weighted A*, no need to compress further.
                return Err(e);
            }
        }
    }

    // Stage 3: Adaptive coordinate-compressed full-canvas grid for 115-500+ staggered obstacles.
    if grid_pts_opt.is_none() {
        let (xs, ys) = build_grid_coords(index, sp, src_esc, tp, dst_esc, None, 180);
        grid_pts_opt = Some(try_solve_on_grid(&xs, &ys, 40_000)?);
    }

    let grid_pts = grid_pts_opt.unwrap();

    let mut full = Vec::with_capacity(grid_pts.len() + 2);
    full.push(sp);
    for p in grid_pts {
        if full.last().is_none_or(|prev| prev.distance(p) > 1e-7) {
            full.push(p);
        }
    }
    if full.last().is_none_or(|prev| prev.distance(tp) > 1e-7) {
        full.push(tp);
    }

    // Ensure orthogonal snap on the first and last stubs if dedup shifted esc by < 1e-5.
    if full.len() >= 3 {
        let p1 = full[1];
        if (p1.x - sp.x).abs() < 1e-4 {
            full[1].x = sp.x;
        } else if (p1.y - sp.y).abs() < 1e-4 {
            full[1].y = sp.y;
        }
        let n = full.len();
        let pm = full[n - 2];
        if (pm.x - tp.x).abs() < 1e-4 {
            full[n - 2].x = tp.x;
        } else if (pm.y - tp.y).abs() < 1e-4 {
            full[n - 2].y = tp.y;
        }
    }

    Ok(full)
}

/// Build sorted X/Y grid lines for a connector, optionally restricted to an ROI
/// window around `(sp, tp)` and adaptively compressed to at most `max_axis_lines`
/// while preserving pinned port/escape/frame coordinates verbatim.
fn build_grid_coords(
    index: &ObstacleIndex,
    sp: Point,
    src_esc: Point,
    tp: Point,
    dst_esc: Point,
    roi_margin: Option<f64>,
    max_axis_lines: usize,
) -> (Vec<f64>, Vec<f64>) {
    let mut xs: Vec<f64>;
    let mut ys: Vec<f64>;

    if let Some(margin) = roi_margin {
        let bx0 = sp.x.min(src_esc.x).min(tp.x).min(dst_esc.x) - margin;
        let bx1 = sp.x.max(src_esc.x).max(tp.x).max(dst_esc.x) + margin;
        let by0 = sp.y.min(src_esc.y).min(tp.y).min(dst_esc.y) - margin;
        let by1 = sp.y.max(src_esc.y).max(tp.y).max(dst_esc.y) + margin;
        let query = AABB::from_corners([bx0, by0], [bx1, by1]);

        xs = Vec::with_capacity(64);
        ys = Vec::with_capacity(64);
        let mut roi_obs: Vec<(&ObstacleRect, f64)> = Vec::new();
        for entry in index.tree.locate_in_envelope_intersecting(query) {
            let r = &entry.rect;
            let c = entry.eff_clearance;
            xs.push(r.min_x - c);
            xs.push(r.max_x + c);
            ys.push(r.min_y - c);
            ys.push(r.max_y + c);
            roi_obs.push((r, c));
        }
        // Include tight-alley midpoints within the ROI.
        for &(r, c) in &roi_obs {
            let alley = 2.0 * c + 1e-3;
            let qx = AABB::from_corners([r.max_x, r.min_y], [r.max_x + alley, r.max_y]);
            for nb in index.tree.locate_in_envelope_intersecting(qx) {
                let nr = &nb.rect;
                if nr.max_y > r.min_y + INTERIOR_EPS && nr.min_y < r.max_y - INTERIOR_EPS {
                    let gap = nr.min_x - r.max_x;
                    if gap > 1e-4 && gap < alley {
                        xs.push(0.5 * (r.max_x + nr.min_x));
                    }
                }
            }
            let qy = AABB::from_corners([r.min_x, r.max_y], [r.max_x, r.max_y + alley]);
            for nb in index.tree.locate_in_envelope_intersecting(qy) {
                let nr = &nb.rect;
                if nr.max_x > r.min_x + INTERIOR_EPS && nr.min_x < r.max_x - INTERIOR_EPS {
                    let gap = nr.min_y - r.max_y;
                    if gap > 1e-4 && gap < alley {
                        ys.push(0.5 * (r.max_y + nr.min_y));
                    }
                }
            }
        }
        xs.push(bx0);
        xs.push(bx1);
        ys.push(by0);
        ys.push(by1);
    } else {
        xs = index.base_xs.clone();
        ys = index.base_ys.clone();
    }

    let pinned_x = [sp.x, src_esc.x, tp.x, dst_esc.x];
    let pinned_y = [sp.y, src_esc.y, tp.y, dst_esc.y];
    xs.extend_from_slice(&pinned_x);
    ys.extend_from_slice(&pinned_y);

    let min_x = xs.iter().copied().fold(f64::INFINITY, f64::min);
    let max_x = xs.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let min_y = ys.iter().copied().fold(f64::INFINITY, f64::min);
    let max_y = ys.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let pad = index.frame_pad;
    let frame_x0 = min_x - pad;
    let frame_x1 = max_x + pad;
    let frame_y0 = min_y - pad;
    let frame_y1 = max_y + pad;
    xs.push(frame_x0);
    xs.push(frame_x1);
    ys.push(frame_y0);
    ys.push(frame_y1);

    sort_and_dedup(&mut xs, COORD_DEDUP_EPS);
    sort_and_dedup(&mut ys, COORD_DEDUP_EPS);

    if xs.len() > max_axis_lines {
        let mut pins = Vec::from(pinned_x);
        pins.push(frame_x0);
        pins.push(frame_x1);
        xs = compress_axis_coords(&xs, &pins, max_axis_lines);
    }
    if ys.len() > max_axis_lines {
        let mut pins = Vec::from(pinned_y);
        pins.push(frame_y0);
        pins.push(frame_y1);
        ys = compress_axis_coords(&ys, &pins, max_axis_lines);
    }

    (xs, ys)
}

/// Compress a sorted coordinate vector to at most `max_len` entries while preserving
/// every pinned coordinate (ports, escapes, outer frame) verbatim.
fn compress_axis_coords(sorted: &[f64], pins: &[f64], max_len: usize) -> Vec<f64> {
    if sorted.len() <= max_len {
        return sorted.to_vec();
    }
    let span = (*sorted.last().unwrap() - sorted[0]).max(1.0);
    let budget = max_len.saturating_sub(pins.len() + 2).max(16);
    let mut eps = span / budget as f64;

    let mut out = Vec::with_capacity(max_len);
    for _ in 0..8 {
        out.clear();
        let mut last_kept = f64::NEG_INFINITY;
        for &v in sorted {
            let is_pinned = pins.iter().any(|&p| (v - p).abs() <= COORD_DEDUP_EPS * 2.0);
            if is_pinned || (v - last_kept) >= eps {
                out.push(v);
                last_kept = v;
            }
        }
        // Re-ensure every pin is present.
        for &p in pins {
            out.push(p);
        }
        sort_and_dedup(&mut out, COORD_DEDUP_EPS);
        if out.len() <= max_len {
            return out;
        }
        eps *= 1.35;
    }
    out
}

fn build_grid_edge_costs(xs: &[f64], ys: &[f64], index: &ObstacleIndex) -> (Vec<f64>, Vec<f64>) {
    let nx = xs.len();
    let ny = ys.len();
    let mut h_cost = vec![0.0_f64; ny * (nx - 1)];
    let mut v_cost = vec![0.0_f64; (ny - 1) * nx];

    // Initialize base Euclidean lengths.
    for iy in 0..ny {
        for ix in 0..(nx - 1) {
            h_cost[iy * (nx - 1) + ix] = xs[ix + 1] - xs[ix];
        }
    }
    for iy in 0..(ny - 1) {
        let dy = ys[iy + 1] - ys[iy];
        for ix in 0..nx {
            v_cost[iy * nx + ix] = dy;
        }
    }

    let x_min = xs[0];
    let x_max = xs[nx - 1];
    let y_min = ys[0];
    let y_max = ys[ny - 1];

    // Query rstar once per horizontal grid line.
    for (iy, &y) in ys.iter().enumerate() {
        let query = AABB::from_corners([x_min, y - INTERIOR_EPS], [x_max, y + INTERIOR_EPS]);
        for entry in index.tree.locate_in_envelope_intersecting(query) {
            let r = &entry.rect;
            let c = entry.eff_clearance;
            let hard_y = y > r.min_y + INTERIOR_EPS && y < r.max_y - INTERIOR_EPS;
            let halo_y = y > r.min_y - c + INTERIOR_EPS && y < r.max_y + c - INTERIOR_EPS;
            if !halo_y && !hard_y {
                continue;
            }
            let row_off = iy * (nx - 1);
            if hard_y {
                let ix0 = xs.partition_point(|&x| x <= r.min_x + INTERIOR_EPS).saturating_sub(1);
                let ix1 = xs.partition_point(|&x| x < r.max_x - INTERIOR_EPS).min(nx - 1);
                for ix in ix0..ix1 {
                    if xs[ix + 1] > r.min_x + INTERIOR_EPS && xs[ix] < r.max_x - INTERIOR_EPS {
                        h_cost[row_off + ix] = f64::INFINITY;
                    }
                }
            }
            if halo_y {
                let ix0 = xs
                    .partition_point(|&x| x <= r.min_x - c + INTERIOR_EPS)
                    .saturating_sub(1);
                let ix1 = xs
                    .partition_point(|&x| x < r.max_x + c - INTERIOR_EPS)
                    .min(nx - 1);
                for ix in ix0..ix1 {
                    let cell = &mut h_cost[row_off + ix];
                    if cell.is_finite()
                        && xs[ix + 1] > r.min_x - c + INTERIOR_EPS
                        && xs[ix] < r.max_x + c - INTERIOR_EPS
                    {
                        *cell += (xs[ix + 1] - xs[ix]) * CLEARANCE_PENALTY_FACTOR;
                    }
                }
            }
        }
    }

    // Query rstar once per vertical grid line.
    for (ix, &x) in xs.iter().enumerate() {
        let query = AABB::from_corners([x - INTERIOR_EPS, y_min], [x + INTERIOR_EPS, y_max]);
        for entry in index.tree.locate_in_envelope_intersecting(query) {
            let r = &entry.rect;
            let c = entry.eff_clearance;
            let hard_x = x > r.min_x + INTERIOR_EPS && x < r.max_x - INTERIOR_EPS;
            let halo_x = x > r.min_x - c + INTERIOR_EPS && x < r.max_x + c - INTERIOR_EPS;
            if !halo_x && !hard_x {
                continue;
            }
            if hard_x {
                let iy0 = ys.partition_point(|&y| y <= r.min_y + INTERIOR_EPS).saturating_sub(1);
                let iy1 = ys.partition_point(|&y| y < r.max_y - INTERIOR_EPS).min(ny - 1);
                for iy in iy0..iy1 {
                    if ys[iy + 1] > r.min_y + INTERIOR_EPS && ys[iy] < r.max_y - INTERIOR_EPS {
                        v_cost[iy * nx + ix] = f64::INFINITY;
                    }
                }
            }
            if halo_x {
                let iy0 = ys
                    .partition_point(|&y| y <= r.min_y - c + INTERIOR_EPS)
                    .saturating_sub(1);
                let iy1 = ys
                    .partition_point(|&y| y < r.max_y + c - INTERIOR_EPS)
                    .min(ny - 1);
                for iy in iy0..iy1 {
                    let cell = &mut v_cost[iy * nx + ix];
                    if cell.is_finite()
                        && ys[iy + 1] > r.min_y - c + INTERIOR_EPS
                        && ys[iy] < r.max_y + c - INTERIOR_EPS
                    {
                        *cell += (ys[iy + 1] - ys[iy]) * CLEARANCE_PENALTY_FACTOR;
                    }
                }
            }
        }
    }

    (h_cost, v_cost)
}

#[derive(Debug, Clone, Copy)]
struct AStarNode {
    f_cost: f64,
    g_cost: f64,
    state: usize,
}

impl PartialEq for AStarNode {
    fn eq(&self, other: &Self) -> bool {
        self.f_cost.to_bits() == other.f_cost.to_bits() && self.state == other.state
    }
}
impl Eq for AStarNode {}

impl Ord for AStarNode {
    fn cmp(&self, other: &Self) -> Ordering {
        // Min-heap order with deterministic tie-breaking on state id.
        other
            .f_cost
            .total_cmp(&self.f_cost)
            .then_with(|| other.g_cost.total_cmp(&self.g_cost))
            .then_with(|| other.state.cmp(&self.state))
    }
}

impl PartialOrd for AStarNode {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

#[allow(clippy::too_many_arguments)]
fn run_astar_grid(
    xs: &[f64],
    ys: &[f64],
    h_cost: &[f64],
    v_cost: &[f64],
    start: (usize, usize),
    goal: (usize, usize),
    src_dir: PortDir,
    dst_dir: PortDir,
    bend_penalty: f64,
    h_weight: f64,
    max_expansions: usize,
) -> GeomResult<Vec<Point>> {
    let nx = xs.len();
    let ny = ys.len();
    if start == goal {
        return Ok(vec![Point::new(xs[start.0], ys[start.1])]);
    }

    let num_states = nx
        .checked_mul(ny)
        .and_then(|c| c.checked_mul(4))
        .ok_or_else(|| GeomError::Unroutable("visibility grid state count overflow".to_string()))?;
    let encode = |ix: usize, iy: usize, d: usize| -> usize { ((iy * nx + ix) << 2) | d };
    let decode = |s: usize| -> (usize, usize, usize) {
        let d = s & 3;
        let cell = s >> 2;
        (cell % nx, cell / nx, d)
    };

    let goal_x = xs[goal.0];
    let goal_y = ys[goal.1];
    let heuristic = |ix: usize, iy: usize| -> f64 {
        let manhattan = (xs[ix] - goal_x).abs() + (ys[iy] - goal_y).abs();
        let min_bend = if ix != goal.0 && iy != goal.1 {
            bend_penalty
        } else {
            0.0
        };
        h_weight * (manhattan + min_bend)
    };

    let mut g_best = vec![f64::INFINITY; num_states];
    let mut parent = vec![usize::MAX; num_states];
    let mut heap = BinaryHeap::new();

    // Seed initial directional states at `start`.
    let preferred_arrival = dst_dir.opposite().cardinal_index();
    let forbidden_backtrack_arrival = dst_dir.cardinal_index();
    let seed_dirs: Vec<usize> = match src_dir.cardinal_index() {
        Some(d) => vec![d],
        None => vec![0, 1, 2, 3],
    };
    for d in seed_dirs {
        let s = encode(start.0, start.1, d);
        g_best[s] = 0.0;
        heap.push(AStarNode {
            f_cost: heuristic(start.0, start.1),
            g_cost: 0.0,
            state: s,
        });
    }

    let mut best_goal_state: Option<usize> = None;
    let mut best_goal_cost = f64::INFINITY;
    let mut best_backtrack_state: Option<usize> = None;
    let mut best_backtrack_cost = f64::INFINITY;
    let mut expansions: usize = 0;

    while let Some(node) = heap.pop() {
        if node.f_cost >= best_goal_cost {
            break;
        }
        if node.g_cost > g_best[node.state] + 1e-12 {
            continue;
        }
        expansions += 1;
        if expansions > max_expansions {
            return Err(GeomError::Unroutable(format!(
                "A* search exceeded MAX_ASTAR_EXPANSIONS ({max_expansions})"
            )));
        }
        let (ix, iy, d_cur) = decode(node.state);
        if (ix, iy) == goal {
            // Forbid 180-degree backtracking arrival (`d_cur == dst_dir`) whenever any
            // clean non-backtracking arrival exists, preventing hairpin overshoot spikes.
            if forbidden_backtrack_arrival == Some(d_cur) {
                let total = node.g_cost + bend_penalty * 2.0;
                if total < best_backtrack_cost {
                    best_backtrack_cost = total;
                    best_backtrack_state = Some(node.state);
                }
                continue;
            }
            let arrival_pen = match preferred_arrival {
                Some(pref) if pref == d_cur => 0.0,
                Some(_) => bend_penalty,
                None => 0.0,
            };
            let total = node.g_cost + arrival_pen;
            if total < best_goal_cost {
                best_goal_cost = total;
                best_goal_state = Some(node.state);
            }
            continue;
        }

        let opp_d = PortDir::from_cardinal_index(d_cur)
            .opposite()
            .cardinal_index()
            .unwrap();

        // Cardinal neighbors: 0=North(iy-1), 1=South(iy+1), 2=East(ix+1), 3=West(ix-1).
        for nd in 0..4usize {
            if nd == opp_d {
                continue;
            }
            let (nix, niy, step_cost) = match nd {
                0 if iy > 0 => (ix, iy - 1, v_cost[(iy - 1) * nx + ix]),
                1 if iy + 1 < ny => (ix, iy + 1, v_cost[iy * nx + ix]),
                2 if ix + 1 < nx => (ix + 1, iy, h_cost[iy * (nx - 1) + ix]),
                3 if ix > 0 => (ix - 1, iy, h_cost[iy * (nx - 1) + (ix - 1)]),
                _ => continue,
            };
            if !step_cost.is_finite() {
                continue;
            }
            let bend = if nd == d_cur { 0.0 } else { bend_penalty };
            let ng = node.g_cost + step_cost + bend;
            let nstate = encode(nix, niy, nd);
            if ng + 1e-12 < g_best[nstate] {
                g_best[nstate] = ng;
                parent[nstate] = node.state;
                heap.push(AStarNode {
                    f_cost: ng + heuristic(nix, niy),
                    g_cost: ng,
                    state: nstate,
                });
            }
        }
    }

    let Some(mut cur) = best_goal_state.or(best_backtrack_state) else {
        return Err(GeomError::Unroutable(format!(
            "no collision-free orthogonal path from ({:.2},{:.2}) to ({:.2},{:.2})",
            xs[start.0], ys[start.1], xs[goal.0], ys[goal.1]
        )));
    };
    let mut rev_pts = Vec::new();
    while cur != usize::MAX {
        let (ix, iy, _) = decode(cur);
        rev_pts.push(Point::new(xs[ix], ys[iy]));
        cur = parent[cur];
    }
    rev_pts.reverse();
    Ok(rev_pts)
}

// -----------------------------------------------------------------------------
// Parallel-Bus Nudging
// -----------------------------------------------------------------------------

#[derive(Debug, Clone, Copy)]
struct MovableSeg {
    conn_idx: usize,
    seg_idx: usize,
    coord: f64,
    span_lo: f64,
    span_hi: f64,
    /// Direction (`-1`, `0`, `+1`) of the adjacent perpendicular leg at `span_lo`.
    side_lo: i8,
    /// Direction (`-1`, `0`, `+1`) of the adjacent perpendicular leg at `span_hi`.
    side_hi: i8,
    guide_key: f64,
}

/// Count exact local crossings introduced if `above` is placed at a smaller transverse
/// coordinate than `below` (`coord(above) < coord(below)`).
fn local_pair_crossings(above: &MovableSeg, below: &MovableSeg) -> usize {
    let mut c = 0usize;
    let eps = 1e-4;
    // `above`'s legs going +1 (downward/rightward) cross `below`'s bar if inside `below`'s span.
    if above.side_lo > 0 && above.span_lo > below.span_lo + eps && above.span_lo < below.span_hi - eps
    {
        c += 1;
    }
    if above.side_hi > 0 && above.span_hi > below.span_lo + eps && above.span_hi < below.span_hi - eps
    {
        c += 1;
    }
    // `below`'s legs going -1 (upward/leftward) cross `above`'s bar if inside `above`'s span.
    if below.side_lo < 0 && below.span_lo > above.span_lo + eps && below.span_lo < above.span_hi - eps
    {
        c += 1;
    }
    if below.side_hi < 0 && below.span_hi > above.span_lo + eps && below.span_hi < above.span_hi - eps
    {
        c += 1;
    }
    c
}

/// Order segments in a parallel bus cluster to minimize avoidable crossings
/// (e.g., nesting outer arches cleanly outside inner arches).
fn order_cluster_min_crossings(cluster: &mut [MovableSeg]) {
    // Deterministic topological initial ordering:
    // segments with both legs going -1 (up/left) prefer lower coord,
    // segments with both legs going +1 (down/right) put WIDER spans at lower coord (outer arch above inner!).
    cluster.sort_by(|a, b| {
        let sa = a.side_lo + a.side_hi;
        let sb = b.side_lo + b.side_hi;
        let len_a = a.span_hi - a.span_lo;
        let len_b = b.span_hi - b.span_lo;
        sa.cmp(&sb)
            .then_with(|| {
                if sa > 0 {
                    len_b.total_cmp(&len_a)
                } else if sa < 0 {
                    len_a.total_cmp(&len_b)
                } else {
                    a.guide_key.total_cmp(&b.guide_key)
                }
            })
            .then_with(|| a.conn_idx.cmp(&b.conn_idx))
    });

    let m = cluster.len();
    if m <= 1 || m > 32 {
        return;
    }

    let total_crossings = |ord: &[MovableSeg]| -> usize {
        let mut sum = 0usize;
        for i in 0..ord.len() {
            for j in (i + 1)..ord.len() {
                sum += local_pair_crossings(&ord[i], &ord[j]);
            }
        }
        sum
    };

    // Local adjacent-swap & pairwise-swap descent until a minimum-crossing order is reached.
    let mut best_cost = total_crossings(cluster);
    if best_cost == 0 {
        return;
    }
    for _pass in 0..m {
        let mut improved = false;
        for i in 0..m {
            for j in (i + 1)..m {
                cluster.swap(i, j);
                let cost = total_crossings(cluster);
                if cost < best_cost {
                    best_cost = cost;
                    improved = true;
                } else {
                    cluster.swap(i, j);
                }
            }
        }
        if !improved || best_cost == 0 {
            break;
        }
    }
}

/// Verify that nudging segment `seg_idx` preserves adjacent leg orientations,
/// positive stub lengths, and both requested `source.dir` and `target.dir`.
fn nudged_candidate_preserves_geometry(
    orig: &[Point],
    cand: &[Point],
    seg_idx: usize,
    spec: &ConnectorSpec,
    index: &ObstacleIndex,
) -> bool {
    if index.polyline_intersects_any_interior(cand) {
        return false;
    }
    let n = cand.len();
    if n < 4 || seg_idx == 0 || seg_idx + 2 >= n {
        return false;
    }
    // Check both legs adjacent to the nudged segment do not collapse or reverse direction.
    for leg in [seg_idx - 1, seg_idx + 1] {
        let ov = orig[leg + 1] - orig[leg];
        let cv = cand[leg + 1] - cand[leg];
        let olen = ov.hypot();
        let clen = cv.hypot();
        let min_len = (olen * 0.25).clamp(1e-4, 0.1);
        if clen < min_len {
            return false;
        }
        if olen > 1e-6 && ov.dot(cv) <= 0.0 {
            return false;
        }
    }
    // Explicitly enforce requested source port exit direction on leg 0.
    if spec.source.dir != PortDir::Auto {
        let v0 = cand[1] - cand[0];
        let l0 = v0.hypot();
        if l0 < 1e-4 || (v0 / l0).dot(spec.source.dir.unit_vec()) < 0.99 {
            return false;
        }
    }
    // Explicitly enforce requested target port arrival direction on last leg.
    if spec.target.dir != PortDir::Auto {
        let vn = cand[n - 1] - cand[n - 2];
        let ln = vn.hypot();
        if ln < 1e-4 || (vn / ln).dot(-spec.target.dir.unit_vec()) < 0.99 {
            return false;
        }
    }
    true
}

fn apply_parallel_bus_nudging(
    specs: &[ConnectorSpec],
    waypoints_list: &mut [Vec<Point>],
    index: &ObstacleIndex,
    options: &RouteOptions,
) {
    // Collect movable interior orthogonal segments (1 ..= len - 3).
    let mut buckets: BTreeMap<(bool, i64), Vec<MovableSeg>> = BTreeMap::new();
    let quant = 1e-3;

    let dir_sign = |d: f64| -> i8 {
        if d > 1e-5 {
            1
        } else if d < -1e-5 {
            -1
        } else {
            0
        }
    };

    for (conn_idx, wps) in waypoints_list.iter().enumerate() {
        if specs[conn_idx].style != RouteStyle::AutoOrthogonal || wps.len() < 4 {
            continue;
        }
        for seg_idx in 1..=(wps.len() - 3) {
            let p0 = wps[seg_idx];
            let p1 = wps[seg_idx + 1];
            let dx = (p1.x - p0.x).abs();
            let dy = (p1.y - p0.y).abs();
            if dx > 1e-4 && dy < 1e-5 {
                let coord = 0.5 * (p0.y + p1.y);
                let q = (coord / quant)
                    .round()
                    .clamp(-4_000_000_000_000_000_000.0, 4_000_000_000_000_000_000.0)
                    as i64;
                let s_prev = dir_sign(wps[seg_idx - 1].y - coord);
                let s_next = dir_sign(wps[seg_idx + 2].y - coord);
                let (span_lo, span_hi, side_lo, side_hi) = if p0.x <= p1.x {
                    (p0.x, p1.x, s_prev, s_next)
                } else {
                    (p1.x, p0.x, s_next, s_prev)
                };
                let guide = 0.5 * (wps[seg_idx - 1].y + wps[seg_idx + 2].y);
                buckets.entry((true, q)).or_default().push(MovableSeg {
                    conn_idx,
                    seg_idx,
                    coord,
                    span_lo,
                    span_hi,
                    side_lo,
                    side_hi,
                    guide_key: guide,
                });
            } else if dy > 1e-4 && dx < 1e-5 {
                let coord = 0.5 * (p0.x + p1.x);
                let q = (coord / quant)
                    .round()
                    .clamp(-4_000_000_000_000_000_000.0, 4_000_000_000_000_000_000.0)
                    as i64;
                let s_prev = dir_sign(wps[seg_idx - 1].x - coord);
                let s_next = dir_sign(wps[seg_idx + 2].x - coord);
                let (span_lo, span_hi, side_lo, side_hi) = if p0.y <= p1.y {
                    (p0.y, p1.y, s_prev, s_next)
                } else {
                    (p1.y, p0.y, s_next, s_prev)
                };
                let guide = 0.5 * (wps[seg_idx - 1].x + wps[seg_idx + 2].x);
                buckets.entry((false, q)).or_default().push(MovableSeg {
                    conn_idx,
                    seg_idx,
                    coord,
                    span_lo,
                    span_hi,
                    side_lo,
                    side_hi,
                    guide_key: guide,
                });
            }
        }
    }

    for ((horizontal, _), mut segs) in buckets {
        if segs.len() < 2 {
            continue;
        }
        // Cluster segments whose longitudinal spans overlap.
        segs.sort_by(|a, b| a.span_lo.total_cmp(&b.span_lo));
        let mut clusters: Vec<Vec<MovableSeg>> = Vec::new();
        for seg in segs {
            if let Some(last) = clusters.last_mut() {
                let cluster_hi = last
                    .iter()
                    .map(|s| s.span_hi)
                    .fold(f64::NEG_INFINITY, f64::max);
                if seg.span_lo < cluster_hi - 1e-4 {
                    last.push(seg);
                    continue;
                }
            }
            clusters.push(vec![seg]);
        }

        for mut cluster in clusters {
            // Deduplicate by connector (if same connector has two fragments, keep first).
            let mut seen_conns = Vec::new();
            cluster.retain(|s| {
                if seen_conns.contains(&s.conn_idx) {
                    false
                } else {
                    seen_conns.push(s.conn_idx);
                    true
                }
            });
            if cluster.len() < 2 {
                continue;
            }

            order_cluster_min_crossings(&mut cluster);

            let m = cluster.len();
            let base_coord = cluster[0].coord;
            let union_lo = cluster
                .iter()
                .map(|s| s.span_lo)
                .fold(f64::INFINITY, f64::min);
            let union_hi = cluster
                .iter()
                .map(|s| s.span_hi)
                .fold(f64::NEG_INFINITY, f64::max);

            let desired_width = (m - 1) as f64 * options.bus_spacing_mm;
            let search = (desired_width + options.grid_clearance_mm * 2.0).max(4.0);
            let (neg_lim, pos_lim) = index.transverse_clearance_bounds(
                horizontal, base_coord, union_lo, union_hi, search,
            );

            // Leave a small safety margin from obstacle walls.
            let safety = (options.bus_spacing_mm * 0.25).min(0.25);
            let mut lo_safe = (neg_lim + safety).min(0.0);
            let mut hi_safe = (pos_lim - safety).max(0.0);

            // Also bound lo_safe / hi_safe so no segment in the cluster reverses its port stub!
            for seg in &cluster {
                let wps = &waypoints_list[seg.conn_idx];
                if seg.seg_idx == 0 || seg.seg_idx + 2 >= wps.len() {
                    continue;
                }
                for adj_pt in [wps[seg.seg_idx - 1], wps[seg.seg_idx + 2]] {
                    let adj_c = if horizontal { adj_pt.y } else { adj_pt.x };
                    let diff = adj_c - base_coord;
                    let keep_stub = (diff.abs() * 0.25).min(0.15);
                    if diff > 1e-4 {
                        hi_safe = hi_safe.min((diff - keep_stub).max(0.0));
                    } else if diff < -1e-4 {
                        lo_safe = lo_safe.max((diff + keep_stub).min(0.0));
                    }
                }
            }

            let avail = (hi_safe - lo_safe).max(0.0);
            if avail < 1e-3 {
                continue;
            }

            let spacing = if desired_width <= avail {
                options.bus_spacing_mm
            } else {
                (avail * 0.9) / (m - 1) as f64
            };
            let span_needed = (m - 1) as f64 * spacing;
            let mut start_off = -0.5 * span_needed;
            if start_off < lo_safe {
                start_off = lo_safe;
            }
            if start_off + span_needed > hi_safe {
                start_off = hi_safe - span_needed;
            }

            for (rank, seg) in cluster.iter().enumerate() {
                let delta = start_off + rank as f64 * spacing;
                if delta.abs() < 1e-5 {
                    continue;
                }
                let orig = &waypoints_list[seg.conn_idx];
                if seg.seg_idx + 1 >= orig.len() {
                    continue;
                }
                let mut candidate = orig.clone();
                if horizontal {
                    candidate[seg.seg_idx].y += delta;
                    candidate[seg.seg_idx + 1].y += delta;
                } else {
                    candidate[seg.seg_idx].x += delta;
                    candidate[seg.seg_idx + 1].x += delta;
                }
                // Commit ONLY if obstacle-interior free AND all port/leg directions are preserved.
                if nudged_candidate_preserves_geometry(
                    orig,
                    &candidate,
                    seg.seg_idx,
                    &specs[seg.conn_idx],
                    index,
                ) {
                    waypoints_list[seg.conn_idx] = candidate;
                }
            }
        }
    }
}

// -----------------------------------------------------------------------------
// Crossing Detection & Path Emission (Orthogonal + Organic)
// -----------------------------------------------------------------------------

fn detect_orthogonal_crossings(
    under_wps: &[Point],
    over_wps: &[Point],
    under_id: &str,
    over_id: &str,
    radius_mm: f64,
) -> Vec<CrossingJump> {
    let mut jumps = Vec::new();
    let margin = 1e-4;

    for u in under_wps.windows(2) {
        let u_horiz = (u[0].y - u[1].y).abs() < 1e-5 && (u[0].x - u[1].x).abs() > margin;
        let u_vert = (u[0].x - u[1].x).abs() < 1e-5 && (u[0].y - u[1].y).abs() > margin;
        for o in over_wps.windows(2) {
            let o_horiz = (o[0].y - o[1].y).abs() < 1e-5 && (o[0].x - o[1].x).abs() > margin;
            let o_vert = (o[0].x - o[1].x).abs() < 1e-5 && (o[0].y - o[1].y).abs() > margin;

            if u_horiz && o_vert {
                let x = 0.5 * (o[0].x + o[1].x);
                let y = 0.5 * (u[0].y + u[1].y);
                let ux0 = u[0].x.min(u[1].x);
                let ux1 = u[0].x.max(u[1].x);
                let oy0 = o[0].y.min(o[1].y);
                let oy1 = o[0].y.max(o[1].y);
                if x > ux0 + margin && x < ux1 - margin && y > oy0 + margin && y < oy1 - margin {
                    jumps.push(CrossingJump {
                        x,
                        y,
                        over_connector: over_id.to_string(),
                        under_connector: under_id.to_string(),
                        radius_mm,
                    });
                }
            } else if u_vert && o_horiz {
                let x = 0.5 * (u[0].x + u[1].x);
                let y = 0.5 * (o[0].y + o[1].y);
                let uy0 = u[0].y.min(u[1].y);
                let uy1 = u[0].y.max(u[1].y);
                let ox0 = o[0].x.min(o[1].x);
                let ox1 = o[0].x.max(o[1].x);
                if x > ox0 + margin && x < ox1 - margin && y > uy0 + margin && y < uy1 - margin {
                    jumps.push(CrossingJump {
                        x,
                        y,
                        over_connector: over_id.to_string(),
                        under_connector: under_id.to_string(),
                        radius_mm,
                    });
                }
            }
        }
    }

    // Deduplicate identical crossing coordinates.
    let mut unique: Vec<CrossingJump> = Vec::with_capacity(jumps.len());
    for j in jumps {
        if !unique
            .iter()
            .any(|e| (e.x - j.x).hypot(e.y - j.y) < 1e-4)
        {
            unique.push(j);
        }
    }
    unique
}

fn emit_orthogonal_path(
    wps: &[Point],
    jumps: &[CrossingJump],
    index: &ObstacleIndex,
    jump_radius: f64,
) -> (BezPath, Vec<CrossingJump>) {
    let mut path = BezPath::new();
    let mut emitted_jumps: Vec<CrossingJump> = Vec::new();
    if wps.is_empty() {
        return (path, emitted_jumps);
    }
    path.move_to(wps[0]);
    if wps.len() == 1 {
        return (path, emitted_jumps);
    }

    let k_arc = (4.0 / 3.0) * (std::f64::consts::FRAC_PI_4 * 0.5).tan();

    for seg in wps.windows(2) {
        let a = seg[0];
        let b = seg[1];
        let d = b - a;
        let seg_len = d.hypot();
        if seg_len < 1e-9 {
            continue;
        }
        if jump_radius <= 1e-6 || jumps.is_empty() {
            path.line_to(b);
            continue;
        }

        let dir = d / seg_len;
        let mut seg_jumps: Vec<(f64, Point, &CrossingJump)> = Vec::new();
        for j in jumps {
            let jp = Point::new(j.x, j.y);
            let rel = jp - a;
            let along = rel.dot(dir);
            let perp = rel.cross(dir).abs();
            if perp < 1e-4 && along > 1e-3 && along < seg_len - 1e-3 {
                seg_jumps.push((along, jp, j));
            }
        }
        if seg_jumps.is_empty() {
            path.line_to(b);
            continue;
        }
        seg_jumps.sort_by(|u, v| u.0.total_cmp(&v.0));

        let mut cursor_s = 0.0_f64;
        for (idx, &(s_center, center, meta)) in seg_jumps.iter().enumerate() {
            let next_limit = if idx + 1 < seg_jumps.len() {
                0.5 * (seg_jumps[idx + 1].0 - s_center)
            } else {
                seg_len - s_center
            };
            let prev_limit = s_center - cursor_s;
            let max_r = jump_radius.min(prev_limit * 0.9).min(next_limit * 0.9);
            if max_r < 1e-3 {
                continue;
            }
            let normal = Vec2::new(-dir.y, dir.x);

            // Construct the EXACT bridge cubics before selecting bulge side, shrinking `r`
            // if an adjacent obstacle corner sits inside the crescent of the full arc.
            let mut chosen: Option<(f64, Point, CubicBez, CubicBez)> = None;
            let mut r = max_r;
            for _ in 0..8 {
                if r < 0.05 && r < max_r {
                    break;
                }
                let p_enter = a + dir * (s_center - r);
                let p_exit = a + dir * (s_center + r);
                for bulge in [normal, -normal] {
                    let apex = center + bulge * r;
                    let c1 = CubicBez::new(
                        p_enter,
                        p_enter + bulge * (r * k_arc),
                        apex - dir * (r * k_arc),
                        apex,
                    );
                    let c2 = CubicBez::new(
                        apex,
                        apex + dir * (r * k_arc),
                        p_exit + bulge * (r * k_arc),
                        p_exit,
                    );
                    if !index.cubic_intersects_any_interior(c1)
                        && !index.cubic_intersects_any_interior(c2)
                    {
                        chosen = Some((r, p_enter, c1, c2));
                        break;
                    }
                }
                if chosen.is_some() {
                    break;
                }
                r *= 0.65;
            }

            if let Some((used_r, p_enter, c1, c2)) = chosen {
                path.line_to(p_enter);
                path.curve_to(c1.p1, c1.p2, c1.p3);
                path.curve_to(c2.p1, c2.p2, c2.p3);
                cursor_s = s_center + used_r;
                emitted_jumps.push(CrossingJump {
                    x: meta.x,
                    y: meta.y,
                    over_connector: meta.over_connector.clone(),
                    under_connector: meta.under_connector.clone(),
                    radius_mm: used_r,
                });
            }
        }
        path.line_to(b);
    }

    (path, emitted_jumps)
}

/// Convert a verified collision-free orthogonal corridor into a smooth
/// $G^1$/$C^1$ cubic Bézier path guaranteed not to enter any obstacle interior.
fn emit_organic_corridor_path(wps: &[Point], index: &ObstacleIndex) -> BezPath {
    let mut path = BezPath::new();
    if wps.is_empty() {
        return path;
    }
    path.move_to(wps[0]);
    if wps.len() == 1 {
        return path;
    }
    if wps.len() == 2 {
        let a = wps[0];
        let b = wps[1];
        let d = b - a;
        path.curve_to(a + d / 3.0, b - d / 3.0, b);
        return path;
    }

    // Standard cubic blend factor for smooth 90° rounded fillets.
    let kappa = 0.552_284_749_830_793_6;
    let n = wps.len();
    let mut cur_pt = wps[0];

    for k in 1..(n - 1) {
        let prev = wps[k - 1];
        let corner = wps[k];
        let next = wps[k + 1];

        let v_in = corner - prev;
        let v_out = next - corner;
        let len_in = v_in.hypot();
        let len_out = v_out.hypot();
        if len_in < 1e-9 || len_out < 1e-9 {
            continue;
        }
        let u_in = v_in / len_in;
        let u_out = v_out / len_out;

        // Guard against 180° reversals producing degenerate zero-area cusp needles (`p_start == p_end`).
        if u_in.dot(u_out) < -0.999 {
            if cur_pt.distance(corner) > 1e-6 {
                path.line_to(corner);
            }
            cur_pt = corner;
            continue;
        }

        // Maximum fillet arm lengths leaving room for neighboring corners.
        let avail_in = if k == 1 { len_in * 0.85 } else { len_in * 0.48 };
        let avail_out = if k == n - 2 {
            len_out * 0.85
        } else {
            len_out * 0.48
        };
        let max_r = avail_in.min(avail_out);

        // Binary-shrink fillet radius if the smooth cubic bulges into an obstacle corner.
        let mut r = max_r;
        let mut chosen_cubic: Option<CubicBez> = None;
        for _ in 0..10 {
            if r < 1e-4 {
                break;
            }
            let p_start = corner - u_in * r;
            let p_end = corner + u_out * r;
            let c1 = p_start + u_in * (r * kappa);
            let c2 = p_end - u_out * (r * kappa);
            let cb = CubicBez::new(p_start, c1, c2, p_end);
            if !index.cubic_intersects_any_interior(cb) {
                chosen_cubic = Some(cb);
                break;
            }
            r *= 0.5;
        }

        if let Some(cb) = chosen_cubic {
            if cur_pt.distance(cb.p0) > 1e-6 {
                let d = cb.p0 - cur_pt;
                path.curve_to(cur_pt + d / 3.0, cb.p0 - d / 3.0, cb.p0);
            }
            path.curve_to(cb.p1, cb.p2, cb.p3);
            cur_pt = cb.p3;
        } else {
            if cur_pt.distance(corner) > 1e-6 {
                path.line_to(corner);
            }
            cur_pt = corner;
        }
    }

    let last = wps[n - 1];
    if cur_pt.distance(last) > 1e-6 {
        let d = last - cur_pt;
        path.curve_to(cur_pt + d / 3.0, last - d / 3.0, last);
    }

    path
}

// -----------------------------------------------------------------------------
// Small utilities
// -----------------------------------------------------------------------------

fn simplify_orthogonal_waypoints(wps: Vec<Point>) -> Vec<Point> {
    if wps.len() <= 2 {
        return wps;
    }
    let mut clean: Vec<Point> = Vec::with_capacity(wps.len());
    for p in wps {
        if clean.last().is_none_or(|prev| prev.distance(p) > 1e-6) {
            clean.push(p);
        }
    }
    let mut out: Vec<Point> = Vec::with_capacity(clean.len());
    for p in clean {
        while out.len() >= 2 {
            let a = out[out.len() - 2];
            let b = out[out.len() - 1];
            let v1 = b - a;
            let v2 = p - b;
            let l1 = v1.hypot();
            let l2 = v2.hypot();
            if l1 < 1e-7 || l2 < 1e-7 {
                out.pop();
                continue;
            }
            let cross = (v1 / l1).cross(v2 / l2).abs();
            let dot = (v1 / l1).dot(v2 / l2);
            if cross < 1e-5 && dot > 0.0 {
                out.pop();
            } else {
                break;
            }
        }
        out.push(p);
    }
    out
}

fn sort_and_dedup(vals: &mut Vec<f64>, eps: f64) {
    vals.sort_by(f64::total_cmp);
    let mut write = 0usize;
    for read in 0..vals.len() {
        if write == 0 || (vals[read] - vals[write - 1]).abs() > eps {
            vals[write] = vals[read];
            write += 1;
        }
    }
    vals.truncate(write);
}

fn nearest_index(sorted: &[f64], target: f64) -> usize {
    let pos = sorted.partition_point(|&v| v < target);
    if pos == 0 {
        0
    } else if pos >= sorted.len() {
        sorted.len() - 1
    } else if (sorted[pos] - target).abs() < (sorted[pos - 1] - target).abs() {
        pos
    } else {
        pos - 1
    }
}

fn path_arclen(path: &BezPath) -> f64 {
    let mut total = 0.0_f64;
    let mut cur = Point::ZERO;
    let mut start = Point::ZERO;
    for el in path.elements() {
        match *el {
            kurbo::PathEl::MoveTo(p) => {
                cur = p;
                start = p;
            }
            kurbo::PathEl::LineTo(p) => {
                total += Line::new(cur, p).arclen(1e-5);
                cur = p;
            }
            kurbo::PathEl::QuadTo(p1, p2) => {
                total += kurbo::QuadBez::new(cur, p1, p2).arclen(1e-5);
                cur = p2;
            }
            kurbo::PathEl::CurveTo(p1, p2, p3) => {
                total += CubicBez::new(cur, p1, p2, p3).arclen(1e-5);
                cur = p3;
            }
            kurbo::PathEl::ClosePath => {
                total += cur.distance(start);
                cur = start;
            }
        }
    }
    total
}

#[cfg(test)]
mod p0_regression_tests {
    use super::*;

    #[test]
    fn routing_grid_cell_cap_returns_unroutable_without_dos() {
        // 300 staggered diagonal obstacles previously blew up the dense Cartesian Hanan grid
        // (> 360k cells > MAX_GRID_CELLS). Adaptive ROI + coordinate compression must route
        // cleanly and quickly with zero obstacle interior intersections and zero DoS.
        let obstacles: Vec<ObstacleRect> = (0..300)
            .map(|i| {
                let x = (i as f64) * 10.0;
                let y = (i as f64) * 10.0;
                ObstacleRect::new(format!("o{i}"), x, y, x + 4.0, y + 4.0, 1.0)
            })
            .collect();
        let src = PortAnchor::new(-20.0, -20.0, PortDir::East);
        let dst = PortAnchor::new(3100.0, 3100.0, PortDir::West);
        let res = route_connector(
            &src,
            &dst,
            RouteStyle::AutoOrthogonal,
            &obstacles,
            &RouteOptions::default(),
        )
        .expect("300 staggered obstacles must route cleanly via adaptive compressed grid");
        let idx = ObstacleIndex::build(&obstacles, 2.0).unwrap();
        assert!(!idx.polyline_intersects_any_interior(&res.waypoints));
    }
}
