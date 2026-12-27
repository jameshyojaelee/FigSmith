//! Curve-preserving live 2D boolean operations on [`kurbo::BezPath`].
//!
//! Unlike rasterized or polygonized CSG libraries, this kernel preserves true
//! cubic Bézier geometry end-to-end:
//!
//! 1. Input subpaths are validated for finiteness, implicitly closed, elevated
//!    to `Line` / `CubicBez`, and split at x/y extrema into strictly monotone
//!    sub-segments.
//! 2. An `rstar::RTree` accelerates candidate pair pruning; exact Line–Line,
//!    monotone-bracketed Line–Cubic, and Sederberg–Nishita fat-line Bézier
//!    clipping + de Casteljau subdivision compute all self- and mutual-
//!    intersections and coincident overlaps to `tol_mm` (default `1e-6 mm`).
//! 3. Segments are split at intersection parameters, endpoints snapped into
//!    canonical vertices, coincident edges deduplicated, and a planar half-edge
//!    graph constructed with exact tangent/curvature angular ordering.
//! 4. Each undirected edge is classified via adaptive collision-free left/right
//!    face probing against analytical monotone winding numbers of inputs `A`
//!    and `B`, ensuring exact handling of holes, concentric contours, tangents,
//!    and overlapping boundaries.
//! 5. Boundary loops are extracted with interior-hugging pinch-vertex ordering
//!    and coalesced via collinear line merging and G1-continuous cubic
//!    re-fitting bounded by `merge_tol_mm`.

use std::cmp::Ordering;
use std::collections::BTreeMap;

use kurbo::{
    Affine, BezPath, CubicBez, Line, ParamCurve, ParamCurveArclen, ParamCurveDeriv,
    ParamCurveExtrema, ParamCurveNearest, PathEl, Point, Rect, Vec2,
};
use rstar::{RTree, RTreeObject, AABB};
use serde::{Deserialize, Serialize};

use crate::{check_finite_path, check_finite_point, check_finite_scalar, GeomError, GeomResult};

/// Supported 2D boolean set operations.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum BooleanOp {
    /// Union (`A ∪ B`).
    Unite,
    /// Difference (`A \ B`).
    Subtract,
    /// Intersection (`A ∩ B`).
    Intersect,
    /// Symmetric difference / XOR (`A △ B`).
    Exclude,
}

/// Winding / fill rule used to determine path interiors.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum FillRule {
    /// Non-zero winding rule (`winding != 0`).
    NonZero,
    /// Even-odd parity rule (`winding % 2 != 0`).
    EvenOdd,
}

/// Tuning tolerances and fill rules for [`boolean_op_with_options`].
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct BooleanOptions {
    /// Intersection & clipping tolerance in millimeters (default `1e-6 mm`).
    pub tol_mm: f64,
    /// Maximum allowed geometric error when coalescing G1-continuous cubic
    /// segments into fewer anchors (default `1.8e-3 mm`).
    pub merge_tol_mm: f64,
    /// Fill rule applied to operand `A`.
    pub fill_rule_a: FillRule,
    /// Fill rule applied to operand `B`.
    pub fill_rule_b: FillRule,
}

impl Default for BooleanOptions {
    fn default() -> Self {
        Self {
            tol_mm: 1e-6,
            merge_tol_mm: 1.8e-3,
            fill_rule_a: FillRule::NonZero,
            fill_rule_b: FillRule::NonZero,
        }
    }
}

/// Execute a curve-preserving 2D boolean operation on two [`kurbo::BezPath`]s.
///
/// Outer contours are emitted counter-clockwise (positive signed area) and
/// interior holes clockwise (negative signed area), compatible with both
/// `NonZero` and `EvenOdd` fill rules.
pub fn boolean_op(
    a: &BezPath,
    b: &BezPath,
    op: BooleanOp,
    fill_rule: FillRule,
) -> GeomResult<BezPath> {
    let opts = BooleanOptions {
        fill_rule_a: fill_rule,
        fill_rule_b: fill_rule,
        ..BooleanOptions::default()
    };
    boolean_op_with_options(a, b, op, &opts)
}

/// Compute the shared bounding-box midpoint of two paths using overflow-safe halving.
fn combined_centroid(a: &BezPath, b: &BezPath) -> Option<Vec2> {
    let mut min_x = f64::INFINITY;
    let mut min_y = f64::INFINITY;
    let mut max_x = f64::NEG_INFINITY;
    let mut max_y = f64::NEG_INFINITY;
    let mut visit = |p: Point| {
        min_x = min_x.min(p.x);
        min_y = min_y.min(p.y);
        max_x = max_x.max(p.x);
        max_y = max_y.max(p.y);
    };
    for path in [a, b] {
        for el in path.elements() {
            match *el {
                PathEl::MoveTo(p) | PathEl::LineTo(p) => visit(p),
                PathEl::QuadTo(c, p) => {
                    visit(c);
                    visit(p);
                }
                PathEl::CurveTo(c1, c2, p) => {
                    visit(c1);
                    visit(c2);
                    visit(p);
                }
                PathEl::ClosePath => {}
            }
        }
    }
    if !(min_x.is_finite() && min_y.is_finite() && max_x.is_finite() && max_y.is_finite()) {
        return None;
    }
    let cx = 0.5 * min_x + 0.5 * max_x;
    let cy = 0.5 * min_y + 0.5 * max_y;
    if cx.is_finite() && cy.is_finite() {
        Some(Vec2::new(cx, cy))
    } else {
        None
    }
}

/// Execute a curve-preserving 2D boolean operation with custom options.
pub fn boolean_op_with_options(
    a: &BezPath,
    b: &BezPath,
    op: BooleanOp,
    options: &BooleanOptions,
) -> GeomResult<BezPath> {
    check_finite_path(a, "boolean operand A")?;
    check_finite_path(b, "boolean operand B")?;
    let tol = check_finite_scalar(options.tol_mm, "tol_mm")?;
    let merge_tol = check_finite_scalar(options.merge_tol_mm, "merge_tol_mm")?;
    if tol <= 0.0 {
        return Err(GeomError::InvalidParameter(
            "tol_mm must be strictly positive".to_string(),
        ));
    }
    if merge_tol < 0.0 {
        return Err(GeomError::InvalidParameter(
            "merge_tol_mm must be non-negative".to_string(),
        ));
    }

    // Translate operands to their shared centroid before evaluation (eliminates both ULP collapse
    // at large offsets like 1e12 and i64 spatial-grid overflow at 1e16), then translate back.
    let Some(centroid) = combined_centroid(a, b) else {
        return Ok(BezPath::new());
    };
    let mut a_centered = a.clone();
    let mut b_centered = b.clone();
    if centroid.x != 0.0 || centroid.y != 0.0 {
        let to_origin = Affine::translate(-centroid);
        a_centered.apply_affine(to_origin);
        b_centered.apply_affine(to_origin);
    }
    check_finite_path(&a_centered, "centered boolean operand A")?;
    check_finite_path(&b_centered, "centered boolean operand B")?;

    let raw_a = extract_closed_segments(&a_centered);
    let raw_b = extract_closed_segments(&b_centered);

    // Fast empty-operand handling.
    if raw_a.is_empty() && raw_b.is_empty() {
        return Ok(BezPath::new());
    }
    match op {
        BooleanOp::Intersect if raw_a.is_empty() || raw_b.is_empty() => {
            return Ok(BezPath::new());
        }
        BooleanOp::Subtract if raw_a.is_empty() => {
            return Ok(BezPath::new());
        }
        _ => {}
    }

    // Stage 1: Split into strictly x- and y-monotone sub-segments.
    let mono_a = split_all_monotone(&raw_a);
    let mono_b = split_all_monotone(&raw_b);

    let mut all_mono: Vec<Seg> = Vec::with_capacity(mono_a.len() + mono_b.len());
    all_mono.extend_from_slice(&mono_a);
    all_mono.extend_from_slice(&mono_b);

    if all_mono.is_empty() {
        return Ok(BezPath::new());
    }

    // Stage 2: Spatial R-tree candidate pruning & pairwise intersection finding.
    let seg_tree = build_seg_rtree(&all_mono, tol * 4.0);
    let mut split_params: Vec<Vec<f64>> = vec![Vec::new(); all_mono.len()];

    for (i, seg_i) in all_mono.iter().enumerate() {
        let bb = seg_i.bbox();
        let pad = tol * 4.0;
        let query = AABB::from_corners([bb.x0 - pad, bb.y0 - pad], [bb.x1 + pad, bb.y1 + pad]);
        for entry in seg_tree.locate_in_envelope_intersecting(query) {
            let j = entry.index;
            if j <= i {
                continue;
            }
            let hits = intersect_segs(*seg_i, all_mono[j], tol);
            for (ti, tj) in hits {
                if ti > 1e-9 && ti < 1.0 - 1e-9 {
                    split_params[i].push(ti);
                }
                if tj > 1e-9 && tj < 1.0 - 1e-9 {
                    split_params[j].push(tj);
                }
            }
        }
    }

    // Stage 3: Split segments into atomic pieces and snap endpoints into vertices.
    let snap_tol = (tol * 20.0).max(2e-5);
    let mut raw_pieces: Vec<Seg> = Vec::with_capacity(all_mono.len() * 2);
    for (seg, params) in all_mono.iter().zip(split_params.iter_mut()) {
        params.sort_by(f64::total_cmp);
        let mut cuts: Vec<f64> = Vec::with_capacity(params.len() + 2);
        cuts.push(0.0);
        let mut last_pt = seg.start();
        for &t in params.iter() {
            let p = seg.eval(t);
            if p.distance(last_pt) > snap_tol * 0.25 && p.distance(seg.end()) > snap_tol * 0.25 {
                cuts.push(t);
                last_pt = p;
            }
        }
        cuts.push(1.0);
        for w in cuts.windows(2) {
            let piece = seg.subsegment(w[0], w[1]);
            if piece.arclen() > snap_tol * 0.5 {
                raw_pieces.push(piece);
            }
        }
    }

    if raw_pieces.is_empty() {
        return Ok(BezPath::new());
    }

    // Cluster endpoints into canonical vertices.
    let mut vertices = VertexPool::new(snap_tol);
    let mut edges: Vec<GraphEdge> = Vec::with_capacity(raw_pieces.len());
    for piece in raw_pieces {
        let u = vertices.intern(piece.start());
        let v = vertices.intern(piece.end());
        let pu = vertices.pos(u);
        let pv = vertices.pos(v);
        let snapped = piece.snap_endpoints(pu, pv);
        if u == v && snapped.arclen() < snap_tol * 4.0 {
            continue;
        }
        edges.push(GraphEdge {
            u,
            v,
            seg: snapped,
        });
    }

    // Deduplicate geometrically coincident edges between the same vertex pair.
    let dedup_tol = (snap_tol * 4.0).max(1e-4);
    let unique_edges = deduplicate_edges(edges, dedup_tol);
    if unique_edges.is_empty() {
        return Ok(BezPath::new());
    }

    // Stage 4: Classify each unique undirected edge via adaptive left/right face probes.
    let arr_segs: Vec<Seg> = unique_edges.iter().map(|e| e.seg).collect();
    let arr_tree = build_seg_rtree(&arr_segs, tol * 4.0);
    let mono_a_index = WindingIndex::new(&mono_a);
    let mono_b_index = WindingIndex::new(&mono_b);

    let mut kept_half_edges: Vec<DirectedEdge> = Vec::new();
    for (idx, edge) in unique_edges.iter().enumerate() {
        let Some((p_left, p_right)) = compute_safe_side_probes(edge.seg, idx, &arr_segs, &arr_tree)
        else {
            continue;
        };

        let in_a_l = mono_a_index.contains(p_left, options.fill_rule_a);
        let in_b_l = mono_b_index.contains(p_left, options.fill_rule_b);
        let out_l = eval_bool_op(op, in_a_l, in_b_l);

        let in_a_r = mono_a_index.contains(p_right, options.fill_rule_a);
        let in_b_r = mono_b_index.contains(p_right, options.fill_rule_b);
        let out_r = eval_bool_op(op, in_a_r, in_b_r);

        if out_l && !out_r {
            kept_half_edges.push(DirectedEdge {
                u: edge.u,
                v: edge.v,
                seg: edge.seg,
            });
        } else if !out_l && out_r {
            kept_half_edges.push(DirectedEdge {
                u: edge.v,
                v: edge.u,
                seg: edge.seg.reversed(),
            });
        }
    }

    if kept_half_edges.is_empty() {
        return Ok(BezPath::new());
    }

    // Stage 5: Extract closed non-crossing loops using exact angular ordering at vertices.
    let loops = extract_boundary_loops(&kept_half_edges);

    // Stage 6: Coalesce collinear lines and G1-continuous cubics within merge_tol_mm.
    let mut out = BezPath::new();
    for raw_loop in loops {
        let merged = merge_loop_segments(raw_loop, merge_tol);
        if merged.is_empty() {
            continue;
        }
        // Discard zero-area numerical sliver loops.
        if loop_signed_area(&merged).abs() < 1e-8 {
            continue;
        }
        emit_loop_to_bezpath(&merged, &mut out);
    }

    if centroid.x != 0.0 || centroid.y != 0.0 {
        out.apply_affine(Affine::translate(centroid));
    }

    Ok(out)
}

/// Compute the exact signed area of a closed [`kurbo::BezPath`] (in mm²).
///
/// Positive for counter-clockwise contours, negative for clockwise contours.
/// Translates to the path centroid before applying Green's theorem so large coordinate
/// offsets (e.g. `1e12`) do not suffer catastrophic cancellation.
pub fn path_area(path: &BezPath) -> GeomResult<f64> {
    check_finite_path(path, "path_area")?;
    let Some(centroid) = combined_centroid(path, path) else {
        return Ok(0.0);
    };
    let mut centered = path.clone();
    if centroid.x != 0.0 || centroid.y != 0.0 {
        centered.apply_affine(Affine::translate(-centroid));
    }
    let segs = extract_closed_segments(&centered);
    Ok(segs.iter().map(Seg::signed_area).sum())
}

/// Compute the exact analytical winding number of a closed [`kurbo::BezPath`] at `p`.
pub fn winding_number(path: &BezPath, p: Point) -> GeomResult<i32> {
    check_finite_path(path, "winding_number path")?;
    check_finite_point(p, "winding_number point")?;
    let raw = extract_closed_segments(path);
    let mono = split_all_monotone(&raw);
    let idx = WindingIndex::new(&mono);
    Ok(idx.winding(p))
}

/// Test whether `p` lies inside `path` under the given [`FillRule`].
pub fn point_in_path(path: &BezPath, p: Point, fill_rule: FillRule) -> GeomResult<bool> {
    let w = winding_number(path, p)?;
    Ok(fill_matches(w, fill_rule))
}

/// Estimate symmetric Hausdorff distance (in mm) between two [`kurbo::BezPath`] boundaries.
pub fn hausdorff_distance(a: &BezPath, b: &BezPath, samples_per_seg: usize) -> GeomResult<f64> {
    check_finite_path(a, "hausdorff path A")?;
    check_finite_path(b, "hausdorff path B")?;
    let segs_a = extract_closed_segments(a);
    let segs_b = extract_closed_segments(b);
    if segs_a.is_empty() && segs_b.is_empty() {
        return Ok(0.0);
    }
    if segs_a.is_empty() || segs_b.is_empty() {
        return Ok(f64::INFINITY);
    }
    let n = samples_per_seg.max(4);
    let d_ab = directed_hausdorff(&segs_a, &segs_b, n);
    let d_ba = directed_hausdorff(&segs_b, &segs_a, n);
    Ok(d_ab.max(d_ba))
}

fn directed_hausdorff(from: &[Seg], to: &[Seg], samples_per_seg: usize) -> f64 {
    let mut worst = 0.0_f64;
    for s in from {
        for k in 0..=samples_per_seg {
            let t = k as f64 / samples_per_seg as f64;
            let p = s.eval(t);
            let mut best = f64::INFINITY;
            for target in to {
                let d = target.distance_to_point(p);
                if d < best {
                    best = d;
                }
            }
            if best > worst {
                worst = best;
            }
        }
    }
    worst
}

#[inline]
fn eval_bool_op(op: BooleanOp, a: bool, b: bool) -> bool {
    match op {
        BooleanOp::Unite => a || b,
        BooleanOp::Subtract => a && !b,
        BooleanOp::Intersect => a && b,
        BooleanOp::Exclude => a ^ b,
    }
}

#[inline]
fn fill_matches(winding: i32, rule: FillRule) -> bool {
    match rule {
        FillRule::NonZero => winding != 0,
        FillRule::EvenOdd => winding.rem_euclid(2) != 0,
    }
}

// -----------------------------------------------------------------------------
// Segment primitives
// -----------------------------------------------------------------------------

#[derive(Debug, Clone, Copy)]
enum Seg {
    Line(Line),
    Cubic(CubicBez),
}

impl Seg {
    #[inline]
    fn start(self) -> Point {
        match self {
            Seg::Line(l) => l.p0,
            Seg::Cubic(c) => c.p0,
        }
    }

    #[inline]
    fn end(self) -> Point {
        match self {
            Seg::Line(l) => l.p1,
            Seg::Cubic(c) => c.p3,
        }
    }

    #[inline]
    fn eval(self, t: f64) -> Point {
        match self {
            Seg::Line(l) => l.eval(t),
            Seg::Cubic(c) => c.eval(t),
        }
    }

    #[inline]
    fn deriv(self, t: f64) -> Vec2 {
        match self {
            Seg::Line(l) => l.p1 - l.p0,
            Seg::Cubic(c) => c.deriv().eval(t).to_vec2(),
        }
    }

    #[inline]
    fn subsegment(self, t0: f64, t1: f64) -> Seg {
        match self {
            Seg::Line(l) => Seg::Line(l.subsegment(t0..t1)),
            Seg::Cubic(c) => Seg::Cubic(c.subsegment(t0..t1)),
        }
    }

    #[inline]
    fn reversed(self) -> Seg {
        match self {
            Seg::Line(l) => Seg::Line(Line::new(l.p1, l.p0)),
            Seg::Cubic(c) => Seg::Cubic(CubicBez::new(c.p3, c.p2, c.p1, c.p0)),
        }
    }

    #[inline]
    fn bbox(self) -> Rect {
        match self {
            Seg::Line(l) => Rect::from_points(l.p0, l.p1),
            Seg::Cubic(c) => c.bounding_box(),
        }
    }

    #[inline]
    fn arclen(self) -> f64 {
        match self {
            Seg::Line(l) => l.p0.distance(l.p1),
            Seg::Cubic(c) => c.arclen(1e-6),
        }
    }

    fn snap_endpoints(self, new_start: Point, new_end: Point) -> Seg {
        match self {
            Seg::Line(_) => Seg::Line(Line::new(new_start, new_end)),
            Seg::Cubic(c) => {
                let d0 = new_start - c.p0;
                let d3 = new_end - c.p3;
                Seg::Cubic(CubicBez::new(new_start, c.p1 + d0, c.p2 + d3, new_end))
            }
        }
    }

    fn start_tangent_dir(self) -> Vec2 {
        let v = match self {
            Seg::Line(l) => l.p1 - l.p0,
            Seg::Cubic(c) => {
                let v1 = c.p1 - c.p0;
                if v1.hypot() > 1e-10 {
                    v1
                } else {
                    let v2 = c.p2 - c.p0;
                    if v2.hypot() > 1e-10 {
                        v2
                    } else {
                        c.p3 - c.p0
                    }
                }
            }
        };
        let len = v.hypot();
        if len > 1e-15 {
            v / len
        } else {
            Vec2::new(1.0, 0.0)
        }
    }

    fn end_tangent_dir(self) -> Vec2 {
        let v = match self {
            Seg::Line(l) => l.p1 - l.p0,
            Seg::Cubic(c) => {
                let v1 = c.p3 - c.p2;
                if v1.hypot() > 1e-10 {
                    v1
                } else {
                    let v2 = c.p3 - c.p1;
                    if v2.hypot() > 1e-10 {
                        v2
                    } else {
                        c.p3 - c.p0
                    }
                }
            }
        };
        let len = v.hypot();
        if len > 1e-15 {
            v / len
        } else {
            Vec2::new(1.0, 0.0)
        }
    }

    /// Signed curvature at `t = 0` (used to break angular ties on tangent edges).
    fn start_curvature(self) -> f64 {
        match self {
            Seg::Line(_) => 0.0,
            Seg::Cubic(c) => {
                let d1 = 3.0 * (c.p1 - c.p0);
                let d2 = 6.0 * ((c.p2 - c.p1) - (c.p1 - c.p0));
                let speed = d1.hypot();
                if speed < 1e-9 {
                    0.0
                } else {
                    d1.cross(d2) / (speed * speed * speed)
                }
            }
        }
    }

    /// Signed curvature magnitude at `t = 0.5`.
    fn mid_curvature_abs(self) -> f64 {
        match self {
            Seg::Line(_) => 0.0,
            Seg::Cubic(c) => {
                let q = c.deriv();
                let d1 = q.eval(0.5).to_vec2();
                let d2 = q.deriv().eval(0.5).to_vec2();
                let speed = d1.hypot();
                if speed < 1e-9 {
                    0.0
                } else {
                    d1.cross(d2).abs() / (speed * speed * speed)
                }
            }
        }
    }

    /// Green's theorem contribution `0.5 * ∫ (x dy - y dx)`.
    fn signed_area(&self) -> f64 {
        match *self {
            Seg::Line(l) => 0.5 * (l.p0.x * l.p1.y - l.p1.x * l.p0.y),
            Seg::Cubic(c) => {
                // Exact cubic Green's theorem formula.
                let (x0, y0) = (c.p0.x, c.p0.y);
                let (x1, y1) = (c.p1.x, c.p1.y);
                let (x2, y2) = (c.p2.x, c.p2.y);
                let (x3, y3) = (c.p3.x, c.p3.y);
                (x0 * (6.0 * y1 + 3.0 * y2 + y3)
                    + x1 * (-6.0 * y0 + 3.0 * y2 + 3.0 * y3)
                    + x2 * (-3.0 * y0 - 3.0 * y1 + 6.0 * y3)
                    + x3 * (-y0 - 3.0 * y1 - 6.0 * y2))
                    / 20.0
            }
        }
    }

    fn nearest_param(self, p: Point) -> (f64, f64) {
        match self {
            Seg::Line(l) => {
                let d = l.p1 - l.p0;
                let len2 = d.hypot2();
                let t = if len2 > 1e-18 {
                    ((p - l.p0).dot(d) / len2).clamp(0.0, 1.0)
                } else {
                    0.0
                };
                let q = l.eval(t);
                (t, p.distance(q))
            }
            Seg::Cubic(c) => {
                let n = c.nearest(p, 1e-9);
                (n.t, n.distance_sq.sqrt())
            }
        }
    }

    fn distance_to_point(self, p: Point) -> f64 {
        self.nearest_param(p).1
    }
}

fn loop_signed_area(segs: &[Seg]) -> f64 {
    segs.iter().map(Seg::signed_area).sum()
}

fn extract_closed_segments(path: &BezPath) -> Vec<Seg> {
    let mut out = Vec::new();
    let mut subpath_start: Option<Point> = None;
    let mut cur: Option<Point> = None;
    let mut subpath_start_idx = 0usize;

    let close_current = |out: &mut Vec<Seg>,
                         subpath_start: &mut Option<Point>,
                         cur: &mut Option<Point>,
                         subpath_start_idx: usize| {
        if let (Some(s), Some(c)) = (*subpath_start, *cur) {
            if out.len() > subpath_start_idx && s.distance(c) > 1e-9 {
                out.push(Seg::Line(Line::new(c, s)));
            }
        }
        *subpath_start = None;
        *cur = None;
    };

    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => {
                close_current(&mut out, &mut subpath_start, &mut cur, subpath_start_idx);
                subpath_start = Some(p);
                cur = Some(p);
                subpath_start_idx = out.len();
            }
            PathEl::LineTo(p) => {
                if let Some(c) = cur {
                    if c.distance(p) > 1e-9 {
                        out.push(Seg::Line(Line::new(c, p)));
                    }
                    cur = Some(p);
                }
            }
            PathEl::QuadTo(p1, p2) => {
                if let Some(c) = cur {
                    let q = kurbo::QuadBez::new(c, p1, p2);
                    let cb = q.raise();
                    if cb.arclen(1e-6) > 1e-9 {
                        out.push(Seg::Cubic(cb));
                    }
                    cur = Some(p2);
                }
            }
            PathEl::CurveTo(p1, p2, p3) => {
                if let Some(c) = cur {
                    let cb = CubicBez::new(c, p1, p2, p3);
                    if cb.arclen(1e-6) > 1e-9 {
                        out.push(Seg::Cubic(cb));
                    }
                    cur = Some(p3);
                }
            }
            PathEl::ClosePath => {
                close_current(&mut out, &mut subpath_start, &mut cur, subpath_start_idx);
            }
        }
    }
    close_current(&mut out, &mut subpath_start, &mut cur, subpath_start_idx);
    out
}

fn split_all_monotone(segs: &[Seg]) -> Vec<Seg> {
    let mut out = Vec::with_capacity(segs.len() * 2);
    for &seg in segs {
        match seg {
            Seg::Line(l) => {
                if l.p0.distance(l.p1) > 1e-9 {
                    out.push(Seg::Line(l));
                }
            }
            Seg::Cubic(c) => {
                let mut ts: Vec<f64> = c
                    .extrema()
                    .into_iter()
                    .filter(|&t| t > 1e-7 && t < 1.0 - 1e-7)
                    .collect();
                ts.sort_by(f64::total_cmp);
                let mut cuts = Vec::with_capacity(ts.len() + 2);
                cuts.push(0.0);
                for t in ts {
                    if t - *cuts.last().unwrap() > 1e-7 {
                        cuts.push(t);
                    }
                }
                cuts.push(1.0);
                for w in cuts.windows(2) {
                    let sub = c.subsegment(w[0]..w[1]);
                    if sub.arclen(1e-6) > 1e-9 {
                        out.push(Seg::Cubic(sub));
                    }
                }
            }
        }
    }
    out
}

// -----------------------------------------------------------------------------
// R-tree helper
// -----------------------------------------------------------------------------

#[derive(Debug, Clone, Copy)]
struct SegEntry {
    index: usize,
    aabb: AABB<[f64; 2]>,
}

impl RTreeObject for SegEntry {
    type Envelope = AABB<[f64; 2]>;

    fn envelope(&self) -> Self::Envelope {
        self.aabb
    }
}

fn build_seg_rtree(segs: &[Seg], pad: f64) -> RTree<SegEntry> {
    let entries: Vec<SegEntry> = segs
        .iter()
        .enumerate()
        .map(|(index, s)| {
            let bb = s.bbox();
            SegEntry {
                index,
                aabb: AABB::from_corners([bb.x0 - pad, bb.y0 - pad], [bb.x1 + pad, bb.y1 + pad]),
            }
        })
        .collect();
    RTree::bulk_load(entries)
}

// -----------------------------------------------------------------------------
// Analytical monotone winding number index
// -----------------------------------------------------------------------------

struct WindingIndex {
    segs: Vec<Seg>,
    ys: Vec<(f64, f64)>,
}

impl WindingIndex {
    fn new(mono_segs: &[Seg]) -> Self {
        let mut segs = Vec::with_capacity(mono_segs.len());
        let mut ys = Vec::with_capacity(mono_segs.len());
        for &s in mono_segs {
            let y0 = s.start().y;
            let y1 = s.end().y;
            // Pure horizontal segments never cross a horizontal ray.
            if (y1 - y0).abs() > 1e-12 {
                segs.push(s);
                ys.push((y0.min(y1), y0.max(y1)));
            }
        }
        Self { segs, ys }
    }

    fn winding(&self, p: Point) -> i32 {
        let mut w = 0i32;
        for (seg, &(ymin, ymax)) in self.segs.iter().zip(self.ys.iter()) {
            // Half-open y-interval [ymin, ymax) prevents vertex double counting.
            if p.y < ymin || p.y >= ymax {
                continue;
            }
            let x_cross = match *seg {
                Seg::Line(l) => {
                    let frac = (p.y - l.p0.y) / (l.p1.y - l.p0.y);
                    l.p0.x + frac * (l.p1.x - l.p0.x)
                }
                Seg::Cubic(c) => {
                    let t = solve_monotone_y(c, p.y);
                    c.eval(t).x
                }
            };
            if x_cross > p.x {
                if seg.end().y > seg.start().y {
                    w += 1;
                } else {
                    w -= 1;
                }
            }
        }
        w
    }

    fn contains(&self, p: Point, rule: FillRule) -> bool {
        fill_matches(self.winding(p), rule)
    }
}

/// Solve `c.eval(t).y == target_y` on a strictly y-monotone cubic via bisection + Newton.
fn solve_monotone_y(c: CubicBez, target_y: f64) -> f64 {
    let increasing = c.p3.y >= c.p0.y;
    let mut lo = 0.0_f64;
    let mut hi = 1.0_f64;
    for _ in 0..48 {
        let mid = 0.5 * (lo + hi);
        let ym = c.eval(mid).y;
        if (ym - target_y).abs() < 1e-13 {
            return mid;
        }
        if (ym < target_y) == increasing {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    let mut t = 0.5 * (lo + hi);
    let dc = c.deriv();
    for _ in 0..4 {
        let f = c.eval(t).y - target_y;
        let df = dc.eval(t).y;
        if df.abs() < 1e-15 {
            break;
        }
        t = (t - f / df).clamp(0.0, 1.0);
    }
    t
}

// -----------------------------------------------------------------------------
// Exact Segment–Segment Intersection Engine
// -----------------------------------------------------------------------------

fn intersect_segs(a: Seg, b: Seg, tol: f64) -> Vec<(f64, f64)> {
    let ba = a.bbox();
    let bb = b.bbox();
    let pad = tol * 4.0;
    if ba.x1 + pad < bb.x0 || bb.x1 + pad < ba.x0 || ba.y1 + pad < bb.y0 || bb.y1 + pad < ba.y0 {
        return Vec::new();
    }

    let raw = match (a, b) {
        (Seg::Line(la), Seg::Line(lb)) => intersect_line_line(la, lb, tol),
        (Seg::Line(la), Seg::Cubic(cb)) => intersect_line_cubic(la, cb, tol),
        (Seg::Cubic(ca), Seg::Line(lb)) => intersect_line_cubic(lb, ca, tol)
            .into_iter()
            .map(|(u, t)| (t, u))
            .collect(),
        (Seg::Cubic(ca), Seg::Cubic(cb)) => intersect_cubic_cubic(ca, cb, tol),
    };

    dedup_intersections(a, b, raw, tol * 4.0)
}

fn dedup_intersections(a: Seg, b: Seg, hits: Vec<(f64, f64)>, merge_dist: f64) -> Vec<(f64, f64)> {
    let mut out: Vec<(f64, f64, f64)> = Vec::new();
    for (ta, tb) in hits {
        let ta = ta.clamp(0.0, 1.0);
        let tb = tb.clamp(0.0, 1.0);
        let pa = a.eval(ta);
        let pb = b.eval(tb);
        let err = pa.distance(pb);
        let mut merged = false;
        for existing in &mut out {
            let ea = a.eval(existing.0);
            if ea.distance(pa) <= merge_dist {
                if err < existing.2 {
                    *existing = (ta, tb, err);
                }
                merged = true;
                break;
            }
        }
        if !merged {
            out.push((ta, tb, err));
        }
    }
    out.into_iter().map(|(ta, tb, _)| (ta, tb)).collect()
}

fn intersect_line_line(a: Line, b: Line, tol: f64) -> Vec<(f64, f64)> {
    let d1 = a.p1 - a.p0;
    let d2 = b.p1 - b.p0;
    let len1 = d1.hypot();
    let len2 = d2.hypot();
    if len1 < 1e-12 || len2 < 1e-12 {
        return Vec::new();
    }
    let cross = d1.cross(d2);
    let sin_ang = cross.abs() / (len1 * len2);
    if sin_ang < 1e-9 {
        // Parallel or collinear check.
        let perp = (b.p0 - a.p0).cross(d1).abs() / len1;
        if perp > tol * 2.0 {
            return Vec::new();
        }
        let mut hits = Vec::new();
        let proj = |p: Point, l: Line, d: Vec2, len2_sq: f64| -> f64 { (p - l.p0).dot(d) / len2_sq };
        let l1sq = len1 * len1;
        let l2sq = len2 * len2;
        let eps1 = tol / len1;
        let eps2 = tol / len2;

        let ta0 = proj(b.p0, a, d1, l1sq);
        if ta0 >= -eps1 && ta0 <= 1.0 + eps1 {
            hits.push((ta0.clamp(0.0, 1.0), 0.0));
        }
        let ta1 = proj(b.p1, a, d1, l1sq);
        if ta1 >= -eps1 && ta1 <= 1.0 + eps1 {
            hits.push((ta1.clamp(0.0, 1.0), 1.0));
        }
        let tb0 = proj(a.p0, b, d2, l2sq);
        if tb0 >= -eps2 && tb0 <= 1.0 + eps2 {
            hits.push((0.0, tb0.clamp(0.0, 1.0)));
        }
        let tb1 = proj(a.p1, b, d2, l2sq);
        if tb1 >= -eps2 && tb1 <= 1.0 + eps2 {
            hits.push((1.0, tb1.clamp(0.0, 1.0)));
        }
        return hits;
    }

    let diff = b.p0 - a.p0;
    let t = diff.cross(d2) / cross;
    let u = diff.cross(d1) / cross;
    let eps_t = tol / len1;
    let eps_u = tol / len2;
    if t >= -eps_t && t <= 1.0 + eps_t && u >= -eps_u && u <= 1.0 + eps_u {
        let tc = t.clamp(0.0, 1.0);
        let uc = u.clamp(0.0, 1.0);
        if a.eval(tc).distance(b.eval(uc)) <= tol * 3.0 {
            return vec![(tc, uc)];
        }
    }
    Vec::new()
}

/// Returns `(t_line, t_cubic)` intersection pairs.
fn intersect_line_cubic(line: Line, cubic: CubicBez, tol: f64) -> Vec<(f64, f64)> {
    let d = line.p1 - line.p0;
    let len = d.hypot();
    if len < 1e-12 {
        return Vec::new();
    }
    let ux = d / len;
    let uy = Vec2::new(-ux.y, ux.x);

    let y0 = (cubic.p0 - line.p0).dot(uy);
    let y1 = (cubic.p1 - line.p0).dot(uy);
    let y2 = (cubic.p2 - line.p0).dot(uy);
    let y3 = (cubic.p3 - line.p0).dot(uy);

    // Nearly collinear cubic with line: project endpoints both ways.
    if y0.abs().max(y1.abs()).max(y2.abs()).max(y3.abs()) <= tol * 2.0 {
        let mut hits = Vec::new();
        for &(tl, p) in &[(0.0, line.p0), (1.0, line.p1)] {
            let n = cubic.nearest(p, 1e-9);
            if n.distance_sq.sqrt() <= tol * 2.5 {
                hits.push((tl, n.t));
            }
        }
        for &(tc, p) in &[(0.0, cubic.p0), (1.0, cubic.p3)] {
            let tl = (p - line.p0).dot(ux) / len;
            if tl >= -tol / len && tl <= 1.0 + tol / len {
                let tlc = tl.clamp(0.0, 1.0);
                if p.distance(line.eval(tlc)) <= tol * 2.5 {
                    hits.push((tlc, tc));
                }
            }
        }
        return hits;
    }

    // Power-basis coefficients of Y(t) = a t^3 + b t^2 + c t + d0.
    let d0 = y0;
    let c0 = 3.0 * (y1 - y0);
    let b0 = 3.0 * (y2 - 2.0 * y1 + y0);
    let a0 = y3 - 3.0 * y2 + 3.0 * y1 - y0;

    let eval_y = |t: f64| ((a0 * t + b0) * t + c0) * t + d0;
    let eval_dy = |t: f64| (3.0 * a0 * t + 2.0 * b0) * t + c0;

    // Bracket roots by splitting [0, 1] at all real roots of Y'(t) = 0.
    let mut breaks = vec![0.0_f64];
    for r in solve_quadratic_in_unit(3.0 * a0, 2.0 * b0, c0) {
        if r > 1e-9 && r < 1.0 - 1e-9 {
            breaks.push(r);
        }
    }
    breaks.push(1.0);
    breaks.sort_by(f64::total_cmp);

    let mut candidate_ts: Vec<f64> = Vec::new();
    // Include endpoints and extrema directly (catches tangent touches!).
    for &br in &breaks {
        if eval_y(br).abs() <= tol * 3.0 {
            candidate_ts.push(br);
        }
    }

    for w in breaks.windows(2) {
        let (mut lo, mut hi) = (w[0], w[1]);
        let ylo = eval_y(lo);
        let yhi = eval_y(hi);
        if (ylo < 0.0 && yhi > 0.0) || (ylo > 0.0 && yhi < 0.0) {
            let inc = yhi > ylo;
            for _ in 0..52 {
                let mid = 0.5 * (lo + hi);
                let ym = eval_y(mid);
                if ym.abs() < 1e-14 {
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
            let mut t = 0.5 * (lo + hi);
            for _ in 0..4 {
                let f = eval_y(t);
                let df = eval_dy(t);
                if df.abs() < 1e-15 {
                    break;
                }
                t = (t - f / df).clamp(w[0], w[1]);
            }
            candidate_ts.push(t);
        }
    }

    let mut hits = Vec::new();
    let eps_l = tol / len;
    for tc in candidate_ts {
        let p = cubic.eval(tc);
        let tl = (p - line.p0).dot(ux) / len;
        if tl >= -eps_l && tl <= 1.0 + eps_l {
            let tlc = tl.clamp(0.0, 1.0);
            if p.distance(line.eval(tlc)) <= tol * 3.0 {
                hits.push((tlc, tc));
            }
        }
    }
    hits
}

fn solve_quadratic_in_unit(a: f64, b: f64, c: f64) -> Vec<f64> {
    let mut out = Vec::new();
    if a.abs() < 1e-14 {
        if b.abs() > 1e-14 {
            let r = -c / b;
            if (0.0..=1.0).contains(&r) {
                out.push(r);
            }
        }
        return out;
    }
    let disc = b * b - 4.0 * a * c;
    if disc < -1e-14 {
        return out;
    }
    let sq = disc.max(0.0).sqrt();
    let r1 = (-b - sq) / (2.0 * a);
    let r2 = (-b + sq) / (2.0 * a);
    if (0.0..=1.0).contains(&r1) {
        out.push(r1);
    }
    if (0.0..=1.0).contains(&r2) && (r2 - r1).abs() > 1e-12 {
        out.push(r2);
    }
    out
}

/// Exact cubic–cubic intersection using coincident-overlap detection plus
/// Sederberg–Nishita fat-line Bézier clipping and de Casteljau subdivision.
fn intersect_cubic_cubic(c1: CubicBez, c2: CubicBez, tol: f64) -> Vec<(f64, f64)> {
    // Step 1: Detect coincident or partially overlapping monotone cubics.
    if let Some(overlap_ends) = detect_cubic_overlap(c1, c2, tol) {
        return overlap_ends;
    }

    let mut out = Vec::new();

    // Step 2: Check endpoint-on-curve T-junctions directly.
    for &(t1, p) in &[(0.0, c1.p0), (1.0, c1.p3)] {
        let n = c2.nearest(p, 1e-9);
        if n.distance_sq.sqrt() <= tol * 2.5 {
            out.push((t1, n.t));
        }
    }
    for &(t2, p) in &[(0.0, c2.p0), (1.0, c2.p3)] {
        let n = c1.nearest(p, 1e-9);
        if n.distance_sq.sqrt() <= tol * 2.5 {
            out.push((n.t, t2));
        }
    }

    // Step 3: Recursive fat-line clipping & de Casteljau subdivision.
    clip_cubic_pair(c1, c2, c1, 0.0, 1.0, c2, 0.0, 1.0, false, tol, 0, &mut out);
    out
}

fn detect_cubic_overlap(c1: CubicBez, c2: CubicBez, tol: f64) -> Option<Vec<(f64, f64)>> {
    let check_tol = tol * 3.0;
    let mut pairs: Vec<(f64, f64)> = Vec::new();

    for &(t1, p) in &[(0.0, c1.p0), (1.0, c1.p3)] {
        let n = c2.nearest(p, 1e-9);
        if n.distance_sq.sqrt() <= check_tol {
            pairs.push((t1, n.t));
        }
    }
    for &(t2, p) in &[(0.0, c2.p0), (1.0, c2.p3)] {
        let n = c1.nearest(p, 1e-9);
        if n.distance_sq.sqrt() <= check_tol {
            pairs.push((n.t, t2));
        }
    }

    if pairs.len() < 2 {
        return None;
    }
    pairs.sort_by(|a, b| a.0.total_cmp(&b.0));
    let first = pairs[0];
    let last = *pairs.last().unwrap();
    if (last.0 - first.0).abs() < 1e-4 && (last.1 - first.1).abs() < 1e-4 {
        return None;
    }

    // Verify interior points along the putative overlap match within tolerance.
    for k in 1..=5 {
        let frac = k as f64 / 6.0;
        let t = first.0 + frac * (last.0 - first.0);
        let p = c1.eval(t);
        let n = c2.nearest(p, 1e-9);
        if n.distance_sq.sqrt() > check_tol * 2.0 {
            return None;
        }
    }
    Some(vec![first, last])
}

#[allow(clippy::too_many_arguments)]
fn clip_cubic_pair(
    orig_a: CubicBez,
    orig_b: CubicBez,
    ca: CubicBez,
    ta0: f64,
    ta1: f64,
    cb: CubicBez,
    tb0: f64,
    tb1: f64,
    swapped: bool,
    tol: f64,
    depth: usize,
    out: &mut Vec<(f64, f64)>,
) {
    let ba = ca.bounding_box();
    let bb = cb.bounding_box();
    let pad = tol * 2.0;
    if ba.x1 + pad < bb.x0 || bb.x1 + pad < ba.x0 || ba.y1 + pad < bb.y0 || bb.y1 + pad < ba.y0 {
        return;
    }

    let diag_a = (ba.x1 - ba.x0).hypot(ba.y1 - ba.y0);
    let diag_b = (bb.x1 - bb.x0).hypot(bb.y1 - bb.y0);

    if (diag_a < tol * 0.5 && diag_b < tol * 0.5)
        || ((ta1 - ta0) < 1e-11 && (tb1 - tb0) < 1e-11)
        || depth >= 48
    {
        let (tm, um) = if swapped {
            (0.5 * (tb0 + tb1), 0.5 * (ta0 + ta1))
        } else {
            (0.5 * (ta0 + ta1), 0.5 * (tb0 + tb1))
        };
        if let Some((tr, ur)) = polish_cubic_intersection(orig_a, orig_b, tm, um, tol) {
            out.push((tr, ur));
        }
        return;
    }

    // Attempt fat-line clipping of cb against ca's chord baseline.
    if let Some((s_min, s_max)) = fat_line_clip(ca, cb, tol * 0.5) {
        if s_max - s_min < 0.8 {
            let new_tb0 = tb0 + s_min * (tb1 - tb0);
            let new_tb1 = tb0 + s_max * (tb1 - tb0);
            let sub_b = cb.subsegment(s_min..s_max);
            clip_cubic_pair(
                orig_a,
                orig_b,
                sub_b,
                new_tb0,
                new_tb1,
                ca,
                ta0,
                ta1,
                !swapped,
                tol,
                depth + 1,
                out,
            );
            return;
        }
    } else {
        // Fat-line proved zero intersection.
        return;
    }

    // Bisect the larger sub-curve via exact de Casteljau subdivision.
    if diag_a >= diag_b {
        let t_mid = 0.5 * (ta0 + ta1);
        let left = ca.subsegment(0.0..0.5);
        let right = ca.subsegment(0.5..1.0);
        clip_cubic_pair(
            orig_a,
            orig_b,
            left,
            ta0,
            t_mid,
            cb,
            tb0,
            tb1,
            swapped,
            tol,
            depth + 1,
            out,
        );
        clip_cubic_pair(
            orig_a,
            orig_b,
            right,
            t_mid,
            ta1,
            cb,
            tb0,
            tb1,
            swapped,
            tol,
            depth + 1,
            out,
        );
    } else {
        let u_mid = 0.5 * (tb0 + tb1);
        let left = cb.subsegment(0.0..0.5);
        let right = cb.subsegment(0.5..1.0);
        clip_cubic_pair(
            orig_a,
            orig_b,
            ca,
            ta0,
            ta1,
            left,
            tb0,
            u_mid,
            swapped,
            tol,
            depth + 1,
            out,
        );
        clip_cubic_pair(
            orig_a,
            orig_b,
            ca,
            ta0,
            ta1,
            right,
            u_mid,
            tb1,
            swapped,
            tol,
            depth + 1,
            out,
        );
    }
}

/// Sederberg–Nishita fat-line clip of `cb` against `ca`.
/// Returns `None` if guaranteed disjoint, or `Some((s_min, s_max))` in `[0, 1]`.
fn fat_line_clip(ca: CubicBez, cb: CubicBez, pad: f64) -> Option<(f64, f64)> {
    let chord = ca.p3 - ca.p0;
    let chord_len = chord.hypot();
    if chord_len < 1e-12 {
        return Some((0.0, 1.0));
    }
    let n = Vec2::new(-chord.y / chord_len, chord.x / chord_len);

    let d1 = (ca.p1 - ca.p0).dot(n);
    let d2 = (ca.p2 - ca.p0).dot(n);
    let factor = if d1 * d2 > 0.0 {
        3.0 / 4.0
    } else {
        4.0 / 9.0
    };
    let d_min = factor * d1.min(d2).min(0.0) - pad;
    let d_max = factor * d1.max(d2).max(0.0) + pad;

    let q = [
        (0.0, (cb.p0 - ca.p0).dot(n)),
        (1.0 / 3.0, (cb.p1 - ca.p0).dot(n)),
        (2.0 / 3.0, (cb.p2 - ca.p0).dot(n)),
        (1.0, (cb.p3 - ca.p0).dot(n)),
    ];

    // Check if all control distances lie strictly outside [d_min, d_max].
    let q_min = q.iter().map(|p| p.1).fold(f64::INFINITY, f64::min);
    let q_max = q.iter().map(|p| p.1).fold(f64::NEG_INFINITY, f64::max);
    if q_max < d_min || q_min > d_max {
        return None;
    }

    // Intersect every convex-hull edge of `q` with strip y ∈ [d_min, d_max].
    let mut s_min = f64::INFINITY;
    let mut s_max = f64::NEG_INFINITY;

    for &(x, y) in &q {
        if y >= d_min && y <= d_max {
            s_min = s_min.min(x);
            s_max = s_max.max(x);
        }
    }

    for i in 0..4 {
        for j in (i + 1)..4 {
            let (x0, y0) = q[i];
            let (x1, y1) = q[j];
            let dy = y1 - y0;
            if dy.abs() < 1e-15 {
                continue;
            }
            for &bound in &[d_min, d_max] {
                let alpha = (bound - y0) / dy;
                if (0.0..=1.0).contains(&alpha) {
                    let x = x0 + alpha * (x1 - x0);
                    s_min = s_min.min(x);
                    s_max = s_max.max(x);
                }
            }
        }
    }

    if s_min > s_max {
        None
    } else {
        Some((s_min.clamp(0.0, 1.0), s_max.clamp(0.0, 1.0)))
    }
}

/// Polish `(t, u)` for both transverse crossings (Newton) and tangent contacts
/// (alternating closest-point projection).
fn polish_cubic_intersection(
    c1: CubicBez,
    c2: CubicBez,
    mut t: f64,
    mut u: f64,
    tol: f64,
) -> Option<(f64, f64)> {
    let dc1 = c1.deriv();
    let dc2 = c2.deriv();

    for _ in 0..10 {
        let p1 = c1.eval(t);
        let p2 = c2.eval(u);
        let r = p1 - p2;
        let dist = r.hypot();
        if dist < 1e-13 {
            break;
        }
        let v1 = dc1.eval(t).to_vec2();
        let v2 = dc2.eval(u).to_vec2();
        let det = -v1.x * v2.y + v1.y * v2.x;
        let scale = v1.hypot() * v2.hypot();
        if scale > 1e-14 && det.abs() > 1e-7 * scale {
            // Solve [v1, -v2] [dt, du]^T = -r
            let dt = (r.x * v2.y - r.y * v2.x) / det;
            let du = (v1.x * r.y - v1.y * r.x) / det;
            let nt = (t + dt).clamp(0.0, 1.0);
            let nu = (u + du).clamp(0.0, 1.0);
            if c1.eval(nt).distance(c2.eval(nu)) < dist {
                t = nt;
                u = nu;
                continue;
            }
        }
        // Fallback for tangent/singular Jacobian: alternating exact projection.
        let n2 = c2.nearest(c1.eval(t), 1e-10);
        let n1 = c1.nearest(c2.eval(n2.t), 1e-10);
        let new_dist = c1.eval(n1.t).distance(c2.eval(n2.t));
        if new_dist < dist {
            t = n1.t;
            u = n2.t;
        } else {
            break;
        }
    }

    if c1.eval(t).distance(c2.eval(u)) <= tol * 3.0 {
        Some((t, u))
    } else {
        None
    }
}

// -----------------------------------------------------------------------------
// Planar Graph Construction, Classification & Loop Extraction
// -----------------------------------------------------------------------------

struct VertexPool {
    tol: f64,
    positions: Vec<Point>,
    /// Spatial grid hash bucketed by `cell_size = tol * 4`.
    grid: BTreeMap<(i64, i64), Vec<usize>>,
    cell_size: f64,
}

impl VertexPool {
    fn new(tol: f64) -> Self {
        Self {
            tol,
            positions: Vec::new(),
            grid: BTreeMap::new(),
            cell_size: (tol * 4.0).max(1e-5),
        }
    }

    fn cell(&self, p: Point) -> (i64, i64) {
        // Bound safely inside i64 range so neighbor offsets (-1..=1) can never overflow.
        const MAX_GRID_IDX: f64 = 4_000_000_000_000_000_000.0;
        let ix = (p.x / self.cell_size)
            .floor()
            .clamp(-MAX_GRID_IDX, MAX_GRID_IDX) as i64;
        let iy = (p.y / self.cell_size)
            .floor()
            .clamp(-MAX_GRID_IDX, MAX_GRID_IDX) as i64;
        (ix, iy)
    }

    fn intern(&mut self, p: Point) -> usize {
        let (cx, cy) = self.cell(p);
        let mut best_id = None;
        let mut best_dist = self.tol;
        for dx in -1i64..=1 {
            for dy in -1i64..=1 {
                if let Some(bucket) = self
                    .grid
                    .get(&(cx.saturating_add(dx), cy.saturating_add(dy)))
                {
                    for &vid in bucket {
                        let d = self.positions[vid].distance(p);
                        if d <= best_dist {
                            best_dist = d;
                            best_id = Some(vid);
                        }
                    }
                }
            }
        }
        if let Some(id) = best_id {
            return id;
        }
        let id = self.positions.len();
        self.positions.push(p);
        self.grid.entry((cx, cy)).or_default().push(id);
        id
    }

    #[inline]
    fn pos(&self, id: usize) -> Point {
        self.positions[id]
    }
}

#[derive(Debug, Clone, Copy)]
struct GraphEdge {
    u: usize,
    v: usize,
    seg: Seg,
}

#[derive(Debug, Clone, Copy)]
struct DirectedEdge {
    u: usize,
    v: usize,
    seg: Seg,
}

fn deduplicate_edges(edges: Vec<GraphEdge>, tol: f64) -> Vec<GraphEdge> {
    let mut by_pair: BTreeMap<(usize, usize), Vec<GraphEdge>> = BTreeMap::new();
    let mut out = Vec::with_capacity(edges.len());
    for e in edges {
        let key = if e.u <= e.v { (e.u, e.v) } else { (e.v, e.u) };
        let bucket = by_pair.entry(key).or_default();
        let is_dup = bucket.iter().any(|existing| {
            let aligned = if existing.u == e.u && existing.v == e.v {
                e.seg
            } else {
                e.seg.reversed()
            };
            segments_coincident(existing.seg, aligned, tol)
        });
        if !is_dup {
            bucket.push(e);
            out.push(e);
        }
    }
    out
}

fn segments_coincident(a: Seg, b: Seg, tol: f64) -> bool {
    for &t in &[0.25, 0.5, 0.75] {
        if a.eval(t).distance(b.eval(t)) > tol {
            // Check nearest distance in case of differing parameterization.
            if b.distance_to_point(a.eval(t)) > tol || a.distance_to_point(b.eval(t)) > tol {
                return false;
            }
        }
    }
    true
}

/// Compute guaranteed interior points strictly on the left and right sides of
/// `seg` without crossing any other edge in the planar arrangement.
fn compute_safe_side_probes(
    seg: Seg,
    self_idx: usize,
    all_segs: &[Seg],
    tree: &RTree<SegEntry>,
) -> Option<(Point, Point)> {
    let len = seg.arclen();
    if len < 1e-10 {
        return None;
    }

    // Pick a midpoint with non-zero tangent.
    let mut mid_t = 0.5;
    let mut tan = seg.deriv(mid_t);
    if tan.hypot() < 1e-11 {
        for &cand in &[0.4, 0.6, 0.3, 0.7] {
            let d = seg.deriv(cand);
            if d.hypot() > tan.hypot() {
                tan = d;
                mid_t = cand;
            }
        }
    }
    let tan_len = tan.hypot();
    if tan_len < 1e-12 {
        return None;
    }
    let mid = seg.eval(mid_t);
    let n_left = Vec2::new(-tan.y / tan_len, tan.x / tan_len);

    // Limit step by segment length and local radius of curvature.
    let mut base_delta = (len * 0.15).clamp(1e-5, 0.05);
    let kappa = seg.mid_curvature_abs();
    if kappa > 1e-6 {
        base_delta = base_delta.min(0.25 / kappa);
    }

    let p_left = safe_probe_in_direction(mid, n_left, base_delta, self_idx, all_segs, tree);
    let p_right = safe_probe_in_direction(mid, -n_left, base_delta, self_idx, all_segs, tree);
    Some((p_left, p_right))
}

fn safe_probe_in_direction(
    mid: Point,
    dir: Vec2,
    init_delta: f64,
    self_idx: usize,
    all_segs: &[Seg],
    tree: &RTree<SegEntry>,
) -> Point {
    let mut delta = init_delta;
    for _ in 0..32 {
        let probe_end = mid + dir * delta;
        let probe_line = Line::new(mid, probe_end);
        let bb = Rect::from_points(mid, probe_end);
        let pad = (delta * 0.1).max(1e-8);
        let query = AABB::from_corners([bb.x0 - pad, bb.y0 - pad], [bb.x1 + pad, bb.y1 + pad]);
        let mut blocked = false;
        for entry in tree.locate_in_envelope_intersecting(query) {
            if entry.index == self_idx {
                continue;
            }
            let other = all_segs[entry.index];
            let hits = intersect_segs(Seg::Line(probe_line), other, (delta * 1e-3).min(1e-7));
            if !hits.is_empty() || other.distance_to_point(probe_end) < delta * 0.1 {
                blocked = true;
                break;
            }
        }
        if !blocked {
            return probe_end;
        }
        delta *= 0.5;
        if delta < 1e-10 {
            break;
        }
    }
    mid + dir * delta
}

/// Walk kept directed half-edges into closed non-crossing boundary loops.
///
/// At pinch vertices (out-degree > 1), arriving along `in_edge` and selecting
/// the first outgoing edge encountered sweeping **clockwise** from the incoming
/// backward tangent hugs the face interior on the left without crossing.
fn extract_boundary_loops(edges: &[DirectedEdge]) -> Vec<Vec<Seg>> {
    let mut outgoing: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
    for (idx, e) in edges.iter().enumerate() {
        outgoing.entry(e.u).or_default().push(idx);
    }

    // Sort outgoing edges CCW around each vertex by departure tangent + curvature.
    for list in outgoing.values_mut() {
        list.sort_by(|&ia, &ib| compare_outgoing_ccw(edges[ia].seg, edges[ib].seg));
    }

    let mut visited = vec![false; edges.len()];
    let mut loops = Vec::new();

    for start_idx in 0..edges.len() {
        if visited[start_idx] {
            continue;
        }
        let mut loop_segs = Vec::new();
        let mut cur_idx = start_idx;
        let start_vertex = edges[start_idx].u;

        for _ in 0..=edges.len() {
            if visited[cur_idx] {
                break;
            }
            visited[cur_idx] = true;
            let cur = edges[cur_idx];
            loop_segs.push(cur.seg);

            if cur.v == start_vertex {
                // Close loop immediately when we return to start unless there's an unvisited branch
                // — actually closing immediately at `start_vertex` ensures simple cycles!
                break;
            }

            let Some(candidates) = outgoing.get(&cur.v) else {
                break;
            };
            let back_seg = cur.seg.reversed();
            let next_opt = pick_next_cw_edge(back_seg, candidates, edges, &visited);
            match next_opt {
                Some(nxt) => cur_idx = nxt,
                None => break,
            }
        }

        if !loop_segs.is_empty() {
            loops.push(loop_segs);
        }
    }

    loops
}

fn normalized_angle(v: Vec2) -> f64 {
    let a = v.y.atan2(v.x);
    if a < 0.0 {
        a + std::f64::consts::TAU
    } else {
        a
    }
}

fn compare_outgoing_ccw(a: Seg, b: Seg) -> Ordering {
    let ang_a = normalized_angle(a.start_tangent_dir());
    let ang_b = normalized_angle(b.start_tangent_dir());
    let diff = ang_a - ang_b;
    if diff.abs() > 1e-5 {
        return ang_a.total_cmp(&ang_b);
    }
    // Tie-break tangent curves by signed curvature (higher curvature bends CCW).
    let ka = a.start_curvature();
    let kb = b.start_curvature();
    if (ka - kb).abs() > 1e-6 {
        return ka.total_cmp(&kb);
    }
    // Secondary tie-break: angle to point slightly along curve.
    let probe = a.arclen().min(b.arclen()) * 0.05;
    let ta = (probe / a.arclen().max(1e-9)).clamp(1e-4, 0.25);
    let tb = (probe / b.arclen().max(1e-9)).clamp(1e-4, 0.25);
    let pa = normalized_angle(a.eval(ta) - a.start());
    let pb = normalized_angle(b.eval(tb) - b.start());
    pa.total_cmp(&pb)
}

fn pick_next_cw_edge(
    back_seg: Seg,
    candidates_ccw: &[usize],
    edges: &[DirectedEdge],
    visited: &[bool],
) -> Option<usize> {
    let unvisited: Vec<usize> = candidates_ccw
        .iter()
        .copied()
        .filter(|&i| !visited[i])
        .collect();
    if unvisited.is_empty() {
        return None;
    }
    if unvisited.len() == 1 {
        return Some(unvisited[0]);
    }
    // Find the position where `back_seg` would sit in CCW order; stepping CW
    // means taking the element immediately BEFORE that position (wrapping around).
    let mut insert_pos = unvisited.len();
    for (idx, &edge_id) in unvisited.iter().enumerate() {
        if compare_outgoing_ccw(back_seg, edges[edge_id].seg) == Ordering::Less {
            insert_pos = idx;
            break;
        }
    }
    let chosen_pos = if insert_pos == 0 {
        unvisited.len() - 1
    } else {
        insert_pos - 1
    };
    Some(unvisited[chosen_pos])
}

// -----------------------------------------------------------------------------
// Curve-Preserving Coalescing (Collinear + G1 Cubic Merging)
// -----------------------------------------------------------------------------

fn are_g1_continuous(a: Seg, b: Seg) -> bool {
    a.end_tangent_dir().dot(b.start_tangent_dir()) >= 0.99998
}

fn merge_loop_segments(mut loop_segs: Vec<Seg>, merge_tol: f64) -> Vec<Seg> {
    if loop_segs.len() <= 1 || merge_tol <= 0.0 {
        return loop_segs;
    }

    // Rotate so the loop starts at a corner vertex (non-G1 junction) if one exists.
    let n = loop_segs.len();
    if let Some(corner_idx) = (0..n).find(|&i| {
        let prev = loop_segs[(i + n - 1) % n];
        let curr = loop_segs[i];
        !are_g1_continuous(prev, curr)
    }) {
        loop_segs.rotate_left(corner_idx);
    }

    // Pass 1: Merge consecutive collinear lines.
    let mut pass1: Vec<Seg> = Vec::with_capacity(loop_segs.len());
    for seg in loop_segs {
        if let (Some(Seg::Line(prev)), Seg::Line(curr)) = (pass1.last_mut(), seg) {
            if let Some(merged) = try_merge_lines(*prev, curr, merge_tol) {
                *prev = merged;
                continue;
            }
        }
        pass1.push(seg);
    }
    // Check wrap-around line merge.
    if pass1.len() >= 2 {
        if let (Some(Seg::Line(first)), Some(Seg::Line(last))) = (pass1.first(), pass1.last()) {
            if let Some(merged) = try_merge_lines(*last, *first, merge_tol) {
                pass1[0] = Seg::Line(merged);
                pass1.pop();
            }
        }
    }

    // Pass 2: Pairwise G1 cubic merging (tight tolerance so already-compact arcs stay exact).
    let pair_tol = merge_tol.min(5e-4);
    let mut segs = pass1;
    loop {
        let mut changed = false;
        let mut next: Vec<Seg> = Vec::with_capacity(segs.len());
        let mut i = 0;
        while i < segs.len() {
            if i + 1 < segs.len() {
                if let (Seg::Cubic(c1), Seg::Cubic(c2)) = (segs[i], segs[i + 1]) {
                    if let Some(merged) = try_merge_cubics(c1, c2, pair_tol) {
                        next.push(Seg::Cubic(merged));
                        i += 2;
                        changed = true;
                        continue;
                    }
                }
            }
            next.push(segs[i]);
            i += 1;
        }
        // Check wrap-around cubic merge.
        if next.len() >= 2 {
            if let (Seg::Cubic(last), Seg::Cubic(first)) = (*next.last().unwrap(), next[0]) {
                if let Some(merged) = try_merge_cubics(last, first, pair_tol) {
                    next[0] = merged.into_seg();
                    next.pop();
                    changed = true;
                }
            }
        }
        segs = next;
        if !changed || segs.len() <= 2 {
            break;
        }
    }

    // Pass 3: Re-fit long smooth G1 cubic runs (>= 5 pieces) to fewer uniform cubics
    // within `merge_tol` (handles diagonally-split circle arcs cleanly).
    refit_smooth_cubic_runs(segs, merge_tol)
}

trait IntoSeg {
    fn into_seg(self) -> Seg;
}
impl IntoSeg for CubicBez {
    fn into_seg(self) -> Seg {
        Seg::Cubic(self)
    }
}

fn try_merge_lines(a: Line, b: Line, tol: f64) -> Option<Line> {
    let d1 = a.p1 - a.p0;
    let d2 = b.p1 - b.p0;
    let l1 = d1.hypot();
    let l2 = d2.hypot();
    if l1 < 1e-12 || l2 < 1e-12 {
        return Some(Line::new(a.p0, b.p1));
    }
    if (d1 / l1).dot(d2 / l2) < 1.0 - 1e-7 {
        return None;
    }
    let merged = Line::new(a.p0, b.p1);
    let dm = merged.p1 - merged.p0;
    let lm = dm.hypot();
    if lm < 1e-12 {
        return None;
    }
    let dist = (a.p1 - merged.p0).cross(dm).abs() / lm;
    if dist <= tol {
        Some(merged)
    } else {
        None
    }
}

/// Fit a single G1-preserving cubic Bézier to two tangent-continuous cubics `c1` and `c2`.
fn try_merge_cubics(c1: CubicBez, c2: CubicBez, tol: f64) -> Option<CubicBez> {
    if !are_g1_continuous(Seg::Cubic(c1), Seg::Cubic(c2)) {
        return None;
    }
    let l1 = c1.arclen(1e-6);
    let l2 = c2.arclen(1e-6);
    let total = l1 + l2;
    if total < 1e-9 {
        return None;
    }

    // Sample points along c1 and c2 with chord/arc-length parameterization.
    let mut pts = Vec::with_capacity(17);
    let mut us = Vec::with_capacity(17);
    for k in 0..=8 {
        let s = k as f64 / 8.0;
        pts.push(c1.eval(s));
        us.push((s * l1) / total);
    }
    for k in 1..=8 {
        let s = k as f64 / 8.0;
        pts.push(c2.eval(s));
        us.push((l1 + s * l2) / total);
    }

    let t0 = Seg::Cubic(c1).start_tangent_dir();
    let t1 = Seg::Cubic(c2).end_tangent_dir();
    let cand = fit_single_cubic_refined(c1.p0, c2.p3, t0, t1, &pts, &mut us)?;

    // Measure max bidirectional distance against c1 and c2.
    let mut max_err = 0.0_f64;
    for &p in &pts {
        let d = cand.nearest(p, 1e-8).distance_sq.sqrt();
        max_err = max_err.max(d);
        if max_err > tol {
            return None;
        }
    }
    for k in 1..16 {
        let s = k as f64 / 16.0;
        let p = cand.eval(s);
        let d1 = c1.nearest(p, 1e-8).distance_sq.sqrt();
        let d2 = c2.nearest(p, 1e-8).distance_sq.sqrt();
        max_err = max_err.max(d1.min(d2));
        if max_err > tol {
            return None;
        }
    }
    Some(cand)
}

/// Closed-form 2×2 least squares fit of handle lengths `(alpha, beta)` for a
/// cubic with fixed endpoints `(p0, p3)` and unit tangents `(t0, t1)`.
pub(crate) fn fit_single_cubic_ls(
    p0: Point,
    p3: Point,
    t0: Vec2,
    t1: Vec2,
    pts: &[Point],
    us: &[f64],
) -> Option<CubicBez> {
    let mut c00 = 0.0_f64;
    let mut c01 = 0.0_f64;
    let mut c11 = 0.0_f64;
    let mut x0 = 0.0_f64;
    let mut x1 = 0.0_f64;

    for (&p, &u) in pts.iter().zip(us.iter()) {
        let om = 1.0 - u;
        let b0 = om * om * om;
        let b1 = 3.0 * om * om * u;
        let b2 = 3.0 * om * u * u;
        let b3 = u * u * u;

        let a1 = t0 * b1;
        let a2 = (-t1) * b2;

        // Residual relative to baseline (b0 + b1) * p0 + (b2 + b3) * p3.
        let base = Point::new(
            (b0 + b1) * p0.x + (b2 + b3) * p3.x,
            (b0 + b1) * p0.y + (b2 + b3) * p3.y,
        );
        let rhs = p - base;

        c00 += a1.dot(a1);
        c01 += a1.dot(a2);
        c11 += a2.dot(a2);
        x0 += a1.dot(rhs);
        x1 += a2.dot(rhs);
    }

    let det = c00 * c11 - c01 * c01;
    let chord = p0.distance(p3);
    let (alpha, beta) = if det.abs() > 1e-12 {
        ((x0 * c11 - x1 * c01) / det, (c00 * x1 - c01 * x0) / det)
    } else {
        (chord / 3.0, chord / 3.0)
    };

    if !alpha.is_finite() || !beta.is_finite() || alpha <= 1e-9 || beta <= 1e-9 {
        return None;
    }
    if alpha > chord * 3.0 + 1e-6 || beta > chord * 3.0 + 1e-6 {
        return None;
    }
    Some(CubicBez::new(p0, p0 + t0 * alpha, p3 - t1 * beta, p3))
}

/// Refine a least-squares cubic fit with 3 Schneider re-parameterization iterations.
fn fit_single_cubic_refined(
    p0: Point,
    p3: Point,
    t0: Vec2,
    t1: Vec2,
    pts: &[Point],
    us: &mut [f64],
) -> Option<CubicBez> {
    let mut cb = fit_single_cubic_ls(p0, p3, t0, t1, pts, us)?;
    let n = pts.len();
    for _ in 0..3 {
        for (k, &p) in pts.iter().enumerate() {
            if k > 0 && k + 1 < n {
                us[k] = cb.nearest(p, 1e-8).t;
            }
        }
        if let Some(next_cb) = fit_single_cubic_ls(p0, p3, t0, t1, pts, us) {
            cb = next_cb;
        } else {
            break;
        }
    }
    Some(cb)
}

fn refit_smooth_cubic_runs(segs: Vec<Seg>, merge_tol: f64) -> Vec<Seg> {
    if segs.len() < 5 {
        return segs;
    }
    let mut out = Vec::with_capacity(segs.len());
    let mut i = 0;
    while i < segs.len() {
        let Seg::Cubic(_) = segs[i] else {
            out.push(segs[i]);
            i += 1;
            continue;
        };
        let start = i;
        i += 1;
        while i < segs.len() {
            if matches!(segs[i], Seg::Cubic(_)) && are_g1_continuous(segs[i - 1], segs[i]) {
                i += 1;
            } else {
                break;
            }
        }
        let run: Vec<CubicBez> = segs[start..i]
            .iter()
            .map(|s| match *s {
                Seg::Cubic(c) => c,
                Seg::Line(_) => unreachable!(),
            })
            .collect();
        if run.len() >= 5 {
            if let Some(reduced) = try_refit_cubic_chain(&run, run.len() - 1, merge_tol) {
                out.extend(reduced.into_iter().map(Seg::Cubic));
                continue;
            }
        }
        out.extend(run.into_iter().map(Seg::Cubic));
    }
    out
}

fn try_refit_cubic_chain(
    chain: &[CubicBez],
    target_count: usize,
    tol: f64,
) -> Option<Vec<CubicBez>> {
    if target_count == 0 || target_count >= chain.len() {
        return None;
    }
    let lens: Vec<f64> = chain.iter().map(|c| c.arclen(1e-6)).collect();
    let total_len: f64 = lens.iter().sum();
    if total_len < 1e-9 {
        return None;
    }

    // Evaluate point & unit tangent at any arc-length `s ∈ [0, total_len]`.
    let sample_at = |s: f64| -> (Point, Vec2) {
        let s = s.clamp(0.0, total_len);
        let mut acc = 0.0;
        for (idx, &l) in lens.iter().enumerate() {
            if s <= acc + l || idx + 1 == chain.len() {
                let local = if l > 1e-12 {
                    ((s - acc) / l).clamp(0.0, 1.0)
                } else {
                    0.0
                };
                let c = chain[idx];
                let p = c.eval(local);
                let d = c.deriv().eval(local).to_vec2();
                let t = if d.hypot() > 1e-12 {
                    d.normalize()
                } else {
                    Seg::Cubic(c).start_tangent_dir()
                };
                return (p, t);
            }
            acc += l;
        }
        let last = *chain.last().unwrap();
        (last.p3, Seg::Cubic(last).end_tangent_dir())
    };

    let mut fitted = Vec::with_capacity(target_count);
    for k in 0..target_count {
        let s0 = (k as f64 / target_count as f64) * total_len;
        let s1 = ((k + 1) as f64 / target_count as f64) * total_len;
        let (p0, t0) = if k == 0 {
            (chain[0].p0, Seg::Cubic(chain[0]).start_tangent_dir())
        } else {
            sample_at(s0)
        };
        let (p3, t1) = if k + 1 == target_count {
            let last = *chain.last().unwrap();
            (last.p3, Seg::Cubic(last).end_tangent_dir())
        } else {
            sample_at(s1)
        };

        let mut pts: Vec<Point> = Vec::with_capacity(13);
        let mut us = Vec::with_capacity(13);
        let mut cum = 0.0_f64;
        for m in 0..=12 {
            let frac = m as f64 / 12.0;
            let (pm, _) = sample_at(s0 + frac * (s1 - s0));
            if let Some(&prev) = pts.last() {
                cum += prev.distance(pm);
            }
            pts.push(pm);
            us.push(cum);
        }
        if cum < 1e-12 {
            return None;
        }
        for u in &mut us {
            *u /= cum;
        }
        let cb = fit_single_cubic_refined(p0, p3, t0, t1, &pts, &mut us)?;
        for &p in &pts {
            if cb.nearest(p, 1e-8).distance_sq.sqrt() > tol {
                return None;
            }
        }
        fitted.push(cb);
    }

    // Also verify all original chain midpoints stay within `tol`.
    for orig in chain {
        for &u in &[0.25, 0.5, 0.75] {
            let p = orig.eval(u);
            let best = fitted
                .iter()
                .map(|c| c.nearest(p, 1e-8).distance_sq.sqrt())
                .fold(f64::INFINITY, f64::min);
            if best > tol {
                return None;
            }
        }
    }

    Some(fitted)
}

fn emit_loop_to_bezpath(segs: &[Seg], out: &mut BezPath) {
    if segs.is_empty() {
        return;
    }
    out.move_to(segs[0].start());
    for seg in segs {
        match *seg {
            Seg::Line(l) => out.line_to(l.p1),
            Seg::Cubic(c) => out.curve_to(c.p1, c.p2, c.p3),
        }
    }
    out.close_path();
}

#[cfg(test)]
mod p0_regression_tests {
    use super::*;

    fn rect_path(x0: f64, y0: f64, w: f64, h: f64) -> BezPath {
        let mut p = BezPath::new();
        p.move_to(Point::new(x0, y0));
        p.line_to(Point::new(x0 + w, y0));
        p.line_to(Point::new(x0 + w, y0 + h));
        p.line_to(Point::new(x0, y0 + h));
        p.close_path();
        p
    }

    #[test]
    fn boolean_large_offset_1e12_and_1e16_no_overflow_or_ulp_collapse() {
        // 1e12 offset: centroid translation prevents ULP collapse so 10x10 + 10x10 overlapping by 50% -> area 150
        let a12 = rect_path(1.0e12, 1.0e12, 10.0, 10.0);
        let b12 = rect_path(1.0e12 + 5.0, 1.0e12, 10.0, 10.0);
        let u12 = boolean_op(&a12, &b12, BooleanOp::Unite, FillRule::NonZero)
            .expect("1e12 offset unite must succeed");
        let area12 = path_area(&u12).unwrap().abs();
        assert!(
            (area12 - 150.0).abs() < 1e-2,
            "expected area ~150 at 1e12 offset, got {area12}"
        );

        // 1e16 offset: centroid translation + clamped i64 VertexPool prevents overflow panic
        let a16 = rect_path(1.0e16, 1.0e16, 100.0, 100.0);
        let b16 = rect_path(1.0e16 + 50.0, 1.0e16, 100.0, 100.0);
        let u16 = boolean_op(&a16, &b16, BooleanOp::Unite, FillRule::NonZero)
            .expect("1e16 offset unite must not panic");
        assert!(!u16.elements().is_empty());

        // Huge span (0..1e16): VertexPool must clamp and saturate without panicking
        let mut pool = VertexPool::new(1e-5);
        let id_hi = pool.intern(Point::new(1.0e16, 1.0e16));
        let id_lo = pool.intern(Point::new(-1.0e16, -1.0e16));
        assert_ne!(id_hi, id_lo);
    }
}
