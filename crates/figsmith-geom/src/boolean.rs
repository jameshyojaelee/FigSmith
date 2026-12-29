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
    /// When `true`, reject open subpaths (lacking `ClosePath` or unclosed endpoint)
    /// and leading drawing commands without `MoveTo` instead of implicitly closing them.
    #[serde(default)]
    pub require_closed: bool,
}

impl Default for BooleanOptions {
    fn default() -> Self {
        Self {
            tol_mm: 1e-6,
            merge_tol_mm: 1.8e-3,
            fill_rule_a: FillRule::NonZero,
            fill_rule_b: FillRule::NonZero,
            require_closed: false,
        }
    }
}

/// Safe maximum half-span (in mm) for coordinates in boolean operations to prevent
/// floating-point area/product overflow on astronomical spans (e.g. `±1e100`).
const MAX_SAFE_HALF_SPAN_MM: f64 = 1.0e12;

/// Execute a curve-preserving 2D boolean operation on two [`kurbo::BezPath`]s.
///
/// Outer contours are emitted counter-clockwise (positive signed area) and
/// interior holes clockwise (negative signed area), compatible with both
/// `NonZero` and `EvenOdd` fill rules.
///
/// Open subpaths are implicitly closed by a straight line back to their `MoveTo`
/// origin. To reject unclosed paths with [`GeomError::DegenerateGeometry`], call
/// [`boolean_op_with_options`] with `require_closed: true`.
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

/// Compute the shared bounding-box midpoint and half-span of two paths using overflow-safe halving.
fn combined_centroid_and_half_span(a: &BezPath, b: &BezPath) -> Option<(Vec2, f64)> {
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
    let hx = (0.5 * max_x - 0.5 * min_x).abs();
    let hy = (0.5 * max_y - 0.5 * min_y).abs();
    let half_span = hx.max(hy);
    if cx.is_finite() && cy.is_finite() && half_span.is_finite() {
        Some((Vec2::new(cx, cy), half_span))
    } else {
        None
    }
}

/// Validate that every non-empty subpath in `path` starts with `MoveTo` and is explicitly closed.
fn validate_closed_path(path: &BezPath, tol: f64, label: &str) -> GeomResult<()> {
    let mut start: Option<Point> = None;
    let mut cur: Option<Point> = None;
    let mut has_draw = false;
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => {
                if has_draw {
                    if let (Some(s), Some(c)) = (start, cur) {
                        if s.distance(c) > tol * 4.0 {
                            return Err(GeomError::DegenerateGeometry(format!(
                                "{label} contains an unclosed subpath"
                            )));
                        }
                    }
                }
                start = Some(p);
                cur = Some(p);
                has_draw = false;
            }
            PathEl::LineTo(p) => {
                if cur.is_none() {
                    return Err(GeomError::DegenerateGeometry(format!(
                        "{label} has LineTo without preceding MoveTo"
                    )));
                }
                cur = Some(p);
                has_draw = true;
            }
            PathEl::QuadTo(_, p2) => {
                if cur.is_none() {
                    return Err(GeomError::DegenerateGeometry(format!(
                        "{label} has QuadTo without preceding MoveTo"
                    )));
                }
                cur = Some(p2);
                has_draw = true;
            }
            PathEl::CurveTo(_, _, p3) => {
                if cur.is_none() {
                    return Err(GeomError::DegenerateGeometry(format!(
                        "{label} has CurveTo without preceding MoveTo"
                    )));
                }
                cur = Some(p3);
                has_draw = true;
            }
            PathEl::ClosePath => {
                start = None;
                cur = None;
                has_draw = false;
            }
        }
    }
    if has_draw {
        if let (Some(s), Some(c)) = (start, cur) {
            if s.distance(c) > tol * 4.0 {
                return Err(GeomError::DegenerateGeometry(format!(
                    "{label} contains an unclosed subpath"
                )));
            }
        }
    }
    Ok(())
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
    if options.require_closed {
        validate_closed_path(a, tol, "boolean operand A")?;
        validate_closed_path(b, tol, "boolean operand B")?;
    }

    // Translate operands to their shared centroid before evaluation (eliminates both ULP collapse
    // at large offsets like 1e12 and i64 spatial-grid overflow at 1e16), then translate back.
    let Some((centroid, half_span)) = combined_centroid_and_half_span(a, b) else {
        return Ok(BezPath::new());
    };
    if half_span > MAX_SAFE_HALF_SPAN_MM {
        return Err(GeomError::InvalidParameter(format!(
            "boolean operand coordinate half-span ({half_span:.3e} mm) exceeds safe geometric bound ({MAX_SAFE_HALF_SPAN_MM:.1e} mm)"
        )));
    }
    let mut a_centered = a.clone();
    let mut b_centered = b.clone();
    if centroid.x != 0.0 || centroid.y != 0.0 {
        let to_origin = Affine::translate(-centroid);
        a_centered.apply_affine(to_origin);
        b_centered.apply_affine(to_origin);
    }
    check_finite_path(&a_centered, "centered boolean operand A")?;
    check_finite_path(&b_centered, "centered boolean operand B")?;

    let min_seg_len = (tol * 1e-3).clamp(1e-15, 1e-9);
    let raw_a = extract_closed_segments(&a_centered, min_seg_len);
    let raw_b = extract_closed_segments(&b_centered, min_seg_len);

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
    let mono_a = split_all_monotone(&raw_a, min_seg_len);
    let mono_b = split_all_monotone(&raw_b, min_seg_len);

    let mut all_mono: Vec<Seg> = Vec::with_capacity(mono_a.len() + mono_b.len());
    all_mono.extend_from_slice(&mono_a);
    all_mono.extend_from_slice(&mono_b);

    if all_mono.is_empty() {
        return Ok(BezPath::new());
    }

    // Stage 2: Sub-arc R-tree candidate pruning & pairwise intersection finding.
    // Splitting cubics into 8 tight sub-arc AABBs avoids O(N^2) bounding-box
    // false positives on nested/concentric curves.
    let (seg_entries, seg_tree) = build_seg_rtree(&all_mono, tol * 4.0);
    let mut split_params: Vec<Vec<(f64, Point)>> = vec![Vec::new(); all_mono.len()];

    for entry_i in &seg_entries {
        let i = entry_i.index;
        for entry_j in seg_tree.locate_in_envelope_intersecting(entry_i.aabb) {
            let j = entry_j.index;
            if j <= i {
                continue;
            }
            let sub_i = all_mono[i].subsegment(entry_i.t0, entry_i.t1);
            let sub_j = all_mono[j].subsegment(entry_j.t0, entry_j.t1);
            let hits = intersect_segs(sub_i, sub_j, tol);
            for (si, sj) in hits {
                let ti = entry_i.t0 + si * (entry_i.t1 - entry_i.t0);
                let tj = entry_j.t0 + sj * (entry_j.t1 - entry_j.t0);
                let pi = all_mono[i].eval(ti);
                let pj = all_mono[j].eval(tj);
                let p_shared = pi.midpoint(pj);
                if ti > 1e-9 && ti < 1.0 - 1e-9 {
                    split_params[i].push((ti, p_shared));
                }
                if tj > 1e-9 && tj < 1.0 - 1e-9 {
                    split_params[j].push((tj, p_shared));
                }
            }
        }
    }

    // Stage 3: Split segments into atomic pieces and snap endpoints into vertices.
    // Respect caller-supplied `tol_mm` without hardcoded absolute floors that erase slivers.
    let scale = (2.0 * half_span).max(1.0);
    let snap_tol = (tol * 4.0).max(scale * 1e-12);
    let mut raw_pieces: Vec<(Seg, Point, Point)> = Vec::with_capacity(all_mono.len() * 2);
    for (seg, params) in all_mono.iter().zip(split_params.iter_mut()) {
        params.sort_by(|a, b| a.0.total_cmp(&b.0));
        let mut cuts: Vec<(f64, Point)> = Vec::with_capacity(params.len() + 2);
        cuts.push((0.0, seg.start()));
        for &(t, p_shared) in params.iter() {
            let last_pt = cuts.last().unwrap().1;
            if p_shared.distance(last_pt) > snap_tol * 0.25
                && p_shared.distance(seg.end()) > snap_tol * 0.25
            {
                cuts.push((t, p_shared));
            }
        }
        cuts.push((1.0, seg.end()));
        // Keep every sub-piece until vertex interning so we never tear open a closed chain;
        // zero-length collapsed self-loops (`u == v`) are discarded cleanly afterwards.
        for w in cuts.windows(2) {
            let piece = seg.subsegment(w[0].0, w[1].0);
            raw_pieces.push((piece, w[0].1, w[1].1));
        }
    }

    if raw_pieces.is_empty() {
        return Ok(BezPath::new());
    }

    // Cluster endpoints into canonical vertices using the shared intersection coordinates.
    let mut vertices = VertexPool::new(snap_tol);
    let mut edges: Vec<GraphEdge> = Vec::with_capacity(raw_pieces.len());
    for (piece, p_start, p_end) in raw_pieces {
        let u = vertices.intern(p_start);
        let v = vertices.intern(p_end);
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
    let dedup_tol = (tol * 5.0).max(snap_tol * 1.25);
    let unique_edges = deduplicate_edges(edges, dedup_tol);
    if unique_edges.is_empty() {
        return Ok(BezPath::new());
    }

    // Stage 4: Classify each unique undirected edge via adaptive left/right face probes.
    let arr_segs: Vec<Seg> = unique_edges.iter().map(|e| e.seg).collect();
    let (_, arr_tree) = build_seg_rtree(&arr_segs, tol * 4.0);
    let mono_a_index = WindingIndex::new(&mono_a);
    let mono_b_index = WindingIndex::new(&mono_b);

    let mut kept_half_edges: Vec<DirectedEdge> = Vec::new();
    for (idx, edge) in unique_edges.iter().enumerate() {
        let Some((p_left, p_right)) =
            compute_safe_side_probes(edge.seg, idx, &arr_segs, &arr_tree, tol)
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

    // Stage 5: Extract strictly closed non-crossing loops using exact wrapped angular ordering.
    let loops = extract_boundary_loops(&kept_half_edges, snap_tol)?;

    // Stage 6: Coalesce collinear lines and G1-continuous cubics within merge_tol_mm.
    let min_loop_area = (tol * tol).max(1e-24);
    let mut out = BezPath::new();
    for raw_loop in loops {
        let merged = merge_loop_segments(raw_loop, merge_tol);
        if merged.is_empty() {
            continue;
        }
        // Discard zero-area numerical sliver loops relative to `tol_mm`.
        if loop_signed_area(&merged).abs() < min_loop_area {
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
/// Translates each subpath independently to its own local centroid before applying
/// Green's theorem so widely separated subpaths (e.g. `(0, 0)` and `(1e9, 1e9)`)
/// do not suffer catastrophic cancellation.
pub fn path_area(path: &BezPath) -> GeomResult<f64> {
    check_finite_path(path, "path_area")?;
    let subpaths = split_bezpath_subpaths(path);
    let mut total = 0.0_f64;
    for sp in subpaths {
        let Some((centroid, _)) = combined_centroid_and_half_span(&sp, &sp) else {
            continue;
        };
        let mut centered = sp;
        if centroid.x != 0.0 || centroid.y != 0.0 {
            centered.apply_affine(Affine::translate(-centroid));
        }
        let segs = extract_closed_segments(&centered, 1e-12);
        let sp_area: f64 = segs.iter().map(Seg::signed_area).sum();
        total += sp_area;
    }
    Ok(total)
}

fn split_bezpath_subpaths(path: &BezPath) -> Vec<BezPath> {
    let mut out = Vec::new();
    let mut cur = BezPath::new();
    let mut has_any = false;
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => {
                if has_any {
                    out.push(std::mem::take(&mut cur));
                }
                cur.move_to(p);
                has_any = true;
            }
            PathEl::ClosePath => {
                if has_any {
                    cur.close_path();
                    out.push(std::mem::take(&mut cur));
                    has_any = false;
                }
            }
            other => {
                if has_any {
                    cur.push(other);
                }
            }
        }
    }
    if has_any {
        out.push(cur);
    }
    out
}

/// Compute the exact analytical winding number of a closed [`kurbo::BezPath`] at `p`.
pub fn winding_number(path: &BezPath, p: Point) -> GeomResult<i32> {
    check_finite_path(path, "winding_number path")?;
    check_finite_point(p, "winding_number point")?;
    let raw = extract_closed_segments(path, 1e-12);
    let mono = split_all_monotone(&raw, 1e-12);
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
    let segs_a = extract_closed_segments(a, 1e-12);
    let segs_b = extract_closed_segments(b, 1e-12);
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

    /// Signed curvature magnitude at parameter `t`.
    fn curvature_abs_at(self, t: f64) -> f64 {
        match self {
            Seg::Line(_) => 0.0,
            Seg::Cubic(c) => {
                let q = c.deriv();
                let d1 = q.eval(t).to_vec2();
                let d2 = q.deriv().eval(t).to_vec2();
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

fn extract_closed_segments(path: &BezPath, min_len: f64) -> Vec<Seg> {
    let mut out = Vec::new();
    let mut subpath_start: Option<Point> = None;
    let mut cur: Option<Point> = None;
    let mut subpath_start_idx = 0usize;

    let close_current = |out: &mut Vec<Seg>,
                         subpath_start: &mut Option<Point>,
                         cur: &mut Option<Point>,
                         subpath_start_idx: usize| {
        if let (Some(s), Some(c)) = (*subpath_start, *cur) {
            if out.len() > subpath_start_idx && s.distance(c) > min_len {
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
                    if c.distance(p) > min_len {
                        out.push(Seg::Line(Line::new(c, p)));
                    }
                    cur = Some(p);
                }
            }
            PathEl::QuadTo(p1, p2) => {
                if let Some(c) = cur {
                    let q = kurbo::QuadBez::new(c, p1, p2);
                    let cb = q.raise();
                    if cb.arclen(1e-6) > min_len {
                        out.push(Seg::Cubic(cb));
                    }
                    cur = Some(p2);
                }
            }
            PathEl::CurveTo(p1, p2, p3) => {
                if let Some(c) = cur {
                    let cb = CubicBez::new(c, p1, p2, p3);
                    if cb.arclen(1e-6) > min_len {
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

fn split_all_monotone(segs: &[Seg], min_len: f64) -> Vec<Seg> {
    let mut out = Vec::with_capacity(segs.len() * 2);
    for &seg in segs {
        match seg {
            Seg::Line(l) => {
                if l.p0.distance(l.p1) > min_len {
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
                    if sub.arclen(1e-6) > min_len {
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
    t0: f64,
    t1: f64,
    aabb: AABB<[f64; 2]>,
}

impl RTreeObject for SegEntry {
    type Envelope = AABB<[f64; 2]>;

    fn envelope(&self) -> Self::Envelope {
        self.aabb
    }
}

fn build_seg_rtree(segs: &[Seg], pad: f64) -> (Vec<SegEntry>, RTree<SegEntry>) {
    const CUBIC_SUBS: usize = 8;
    let mut entries: Vec<SegEntry> = Vec::with_capacity(segs.len() * 4);
    for (index, &s) in segs.iter().enumerate() {
        match s {
            Seg::Line(_) => {
                let bb = s.bbox();
                entries.push(SegEntry {
                    index,
                    t0: 0.0,
                    t1: 1.0,
                    aabb: AABB::from_corners([bb.x0 - pad, bb.y0 - pad], [bb.x1 + pad, bb.y1 + pad]),
                });
            }
            Seg::Cubic(c) => {
                for k in 0..CUBIC_SUBS {
                    let t0 = k as f64 / CUBIC_SUBS as f64;
                    let t1 = (k + 1) as f64 / CUBIC_SUBS as f64;
                    let bb = c.subsegment(t0..t1).bounding_box();
                    entries.push(SegEntry {
                        index,
                        t0,
                        t1,
                        aabb: AABB::from_corners(
                            [bb.x0 - pad, bb.y0 - pad],
                            [bb.x1 + pad, bb.y1 + pad],
                        ),
                    });
                }
            }
        }
    }
    let tree = RTree::bulk_load(entries.clone());
    (entries, tree)
}

// -----------------------------------------------------------------------------
// Analytical monotone winding number index
// -----------------------------------------------------------------------------

#[derive(Debug, Clone, Copy)]
struct WindingEntry {
    index: usize,
    aabb: AABB<[f64; 2]>,
}

impl RTreeObject for WindingEntry {
    type Envelope = AABB<[f64; 2]>;

    fn envelope(&self) -> Self::Envelope {
        self.aabb
    }
}

struct WindingIndex {
    segs: Vec<Seg>,
    ys: Vec<(f64, f64)>,
    tree: RTree<WindingEntry>,
    max_x: f64,
}

impl WindingIndex {
    fn new(mono_segs: &[Seg]) -> Self {
        let mut segs = Vec::with_capacity(mono_segs.len());
        let mut ys = Vec::with_capacity(mono_segs.len());
        let mut entries = Vec::with_capacity(mono_segs.len());
        let mut max_x = f64::NEG_INFINITY;
        for &s in mono_segs {
            let y0 = s.start().y;
            let y1 = s.end().y;
            // Pure horizontal segments never cross a horizontal ray.
            if (y1 - y0).abs() <= 1e-14 {
                continue;
            }
            match s {
                Seg::Line(_) => {
                    let ymin = y0.min(y1);
                    let ymax = y0.max(y1);
                    let bb = s.bbox();
                    let idx = segs.len();
                    max_x = max_x.max(bb.x1);
                    segs.push(s);
                    ys.push((ymin, ymax));
                    entries.push(WindingEntry {
                        index: idx,
                        aabb: AABB::from_corners([bb.x0, ymin], [bb.x1, ymax]),
                    });
                }
                Seg::Cubic(c) => {
                    // Partition strictly monotone cubics into 4 disjoint y-intervals for tight R-tree bounds.
                    for k in 0..4 {
                        let sub = c.subsegment((k as f64 * 0.25)..((k + 1) as f64 * 0.25));
                        let sy0 = sub.p0.y;
                        let sy1 = sub.p3.y;
                        if (sy1 - sy0).abs() <= 1e-14 {
                            continue;
                        }
                        let ymin = sy0.min(sy1);
                        let ymax = sy0.max(sy1);
                        let bb = sub.bounding_box();
                        let idx = segs.len();
                        max_x = max_x.max(bb.x1);
                        segs.push(Seg::Cubic(sub));
                        ys.push((ymin, ymax));
                        entries.push(WindingEntry {
                            index: idx,
                            aabb: AABB::from_corners([bb.x0, ymin], [bb.x1, ymax]),
                        });
                    }
                }
            }
        }
        Self {
            segs,
            ys,
            tree: RTree::bulk_load(entries),
            max_x,
        }
    }

    fn winding(&self, p: Point) -> i32 {
        if self.segs.is_empty() || p.x > self.max_x {
            return 0;
        }
        let query = AABB::from_corners([p.x - 1e-12, p.y], [self.max_x + 1.0, p.y]);
        let mut w = 0i32;
        for entry in self.tree.locate_in_envelope_intersecting(query) {
            let idx = entry.index;
            let (ymin, ymax) = self.ys[idx];
            // Half-open y-interval [ymin, ymax) prevents vertex double counting.
            if p.y < ymin || p.y >= ymax {
                continue;
            }
            let seg = self.segs[idx];
            let x_cross = match seg {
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

/// Solve `c.eval(t).y == target_y` on a strictly y-monotone cubic via safeguarded Newton-bisection.
fn solve_monotone_y(c: CubicBez, target_y: f64) -> f64 {
    let dy_total = c.p3.y - c.p0.y;
    let increasing = dy_total >= 0.0;
    let mut lo = 0.0_f64;
    let mut hi = 1.0_f64;
    let mut t = if dy_total.abs() > 1e-15 {
        ((target_y - c.p0.y) / dy_total).clamp(0.0, 1.0)
    } else {
        0.5
    };
    let dc = c.deriv();

    for _ in 0..48 {
        let f = c.eval(t).y - target_y;
        if f.abs() < 1e-13 || (hi - lo) < 1e-14 {
            return t;
        }
        if (f < 0.0) == increasing {
            lo = t;
        } else {
            hi = t;
        }
        let df = dc.eval(t).y;
        let newton_ok = df.abs() > 1e-15;
        if newton_ok {
            let cand = t - f / df;
            if cand > lo && cand < hi {
                t = cand;
                continue;
            }
        }
        t = 0.5 * (lo + hi);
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

/// Exact cubic–cubic intersection using fast fat-line rejection, coincident-overlap
/// detection, and bounded Sederberg–Nishita fat-line Bézier clipping with flatness
/// termination and exact Newton polishing.
fn intersect_cubic_cubic(c1: CubicBez, c2: CubicBez, tol: f64) -> Vec<(f64, f64)> {
    // Fast O(1) convex-hull fat-line rejection before any expensive `nearest()` calls
    // (eliminates O(N^2) blowup on concentric non-intersecting arcs).
    if fat_line_clip(c1, c2, tol * 3.0).is_none() || fat_line_clip(c2, c1, tol * 3.0).is_none() {
        return Vec::new();
    }

    // Step 1: Detect coincident or partially overlapping monotone cubics.
    if let Some(overlap_ends) = detect_cubic_overlap(c1, c2, tol) {
        return overlap_ends;
    }

    let mut out = Vec::new();

    // Step 2: Check endpoint-on-curve T-junctions directly.
    for &(t1, p) in &[(0.0, c1.p0), (1.0, c1.p3)] {
        let n = c2.nearest(p, 1e-10);
        if n.distance_sq.sqrt() <= tol * 2.5 {
            out.push((t1, n.t));
        }
    }
    for &(t2, p) in &[(0.0, c2.p0), (1.0, c2.p3)] {
        let n = c1.nearest(p, 1e-10);
        if n.distance_sq.sqrt() <= tol * 2.5 {
            out.push((n.t, t2));
        }
    }

    // Step 3: Bounded recursive fat-line clipping & de Casteljau subdivision.
    let mut budget: usize = 4096;
    clip_cubic_pair(
        c1,
        c2,
        c1,
        0.0,
        1.0,
        c2,
        0.0,
        1.0,
        false,
        tol,
        0,
        &mut budget,
        &mut out,
    );
    out
}

/// Exact upper bound on the deviation of a cubic Bézier curve from its chord `p0..p3`.
#[inline]
fn cubic_flatness(c: CubicBez) -> f64 {
    let chord = c.p3 - c.p0;
    let len = chord.hypot();
    if len < 1e-14 {
        return c.p0.distance(c.p1).max(c.p0.distance(c.p2));
    }
    let d1 = (c.p1 - c.p0).cross(chord).abs() / len;
    let d2 = (c.p2 - c.p0).cross(chord).abs() / len;
    // Also bound longitudinal overshoot outside the chord endpoints.
    let u1 = (c.p1 - c.p0).dot(chord) / (len * len);
    let u2 = (c.p2 - c.p0).dot(chord) / (len * len);
    let over1 = if u1 < 0.0 {
        -u1 * len
    } else if u1 > 1.0 {
        (u1 - 1.0) * len
    } else {
        0.0
    };
    let over2 = if u2 < 0.0 {
        -u2 * len
    } else if u2 > 1.0 {
        (u2 - 1.0) * len
    } else {
        0.0
    };
    0.75 * d1.max(d2).max(over1).max(over2)
}

/// Exact Euclidean distance between two straight line segments.
fn line_line_distance(a: Line, b: Line) -> f64 {
    let d1 = a.p1 - a.p0;
    let d2 = b.p1 - b.p0;
    let cross = d1.cross(d2);
    if cross.abs() > 1e-14 {
        let diff = b.p0 - a.p0;
        let t = diff.cross(d2) / cross;
        let u = diff.cross(d1) / cross;
        if (0.0..=1.0).contains(&t) && (0.0..=1.0).contains(&u) {
            return 0.0;
        }
    }
    let pt_seg = |p: Point, l: Line| -> f64 {
        let d = l.p1 - l.p0;
        let l2 = d.hypot2();
        let t = if l2 > 1e-18 {
            ((p - l.p0).dot(d) / l2).clamp(0.0, 1.0)
        } else {
            0.0
        };
        p.distance(l.eval(t))
    };
    pt_seg(a.p0, b)
        .min(pt_seg(a.p1, b))
        .min(pt_seg(b.p0, a))
        .min(pt_seg(b.p1, a))
}

fn detect_cubic_overlap(c1: CubicBez, c2: CubicBez, tol: f64) -> Option<Vec<(f64, f64)>> {
    let check_tol = tol * 3.0;
    let mut pairs: Vec<(f64, f64)> = Vec::new();

    for &(t1, p) in &[(0.0, c1.p0), (1.0, c1.p3)] {
        let n = c2.nearest(p, 1e-10);
        if n.distance_sq.sqrt() <= check_tol {
            pairs.push((t1, n.t));
        }
    }
    for &(t2, p) in &[(0.0, c2.p0), (1.0, c2.p3)] {
        let n = c1.nearest(p, 1e-10);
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
        let n = c2.nearest(p, 1e-10);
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
    budget: &mut usize,
    out: &mut Vec<(f64, f64)>,
) {
    if *budget == 0 {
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
    *budget -= 1;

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
        || depth >= 36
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

    // Flatness termination: when both sub-curves are flat within 0.25 * tol, solve
    // analytically as line segments and polish against the exact parent cubics.
    // This eliminates exponential bisection on tangent, osculating, and near-coincident arcs.
    if cubic_flatness(ca) <= tol * 0.25 && cubic_flatness(cb) <= tol * 0.25 {
        let la = Line::new(ca.p0, ca.p3);
        let lb = Line::new(cb.p0, cb.p3);
        if line_line_distance(la, lb) > tol * 2.5 {
            return;
        }
        let line_hits = intersect_line_line(la, lb, tol * 2.5);
        for (sa, sb) in &line_hits {
            let ta = ta0 + sa * (ta1 - ta0);
            let tb = tb0 + sb * (tb1 - tb0);
            let (t_orig, u_orig) = if swapped { (tb, ta) } else { (ta, tb) };
            if let Some((tr, ur)) = polish_cubic_intersection(orig_a, orig_b, t_orig, u_orig, tol) {
                out.push((tr, ur));
            }
        }
        // Also polish the chord midpoint once (catches quadratic tangency inside the flat box).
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

    // Attempt fat-line clipping in BOTH directions (cb against ca, and ca against cb).
    let clip_b = match fat_line_clip(ca, cb, tol * 0.5) {
        Some(range) => range,
        None => return,
    };
    let clip_a = match fat_line_clip(cb, ca, tol * 0.5) {
        Some(range) => range,
        None => return,
    };

    let span_b = clip_b.1 - clip_b.0;
    let span_a = clip_a.1 - clip_a.0;

    if span_b < 0.8 && span_b <= span_a {
        let new_tb0 = tb0 + clip_b.0 * (tb1 - tb0);
        let new_tb1 = tb0 + clip_b.1 * (tb1 - tb0);
        let sub_b = cb.subsegment(clip_b.0..clip_b.1);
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
            budget,
            out,
        );
        return;
    }
    if span_a < 0.8 {
        let new_ta0 = ta0 + clip_a.0 * (ta1 - ta0);
        let new_ta1 = ta0 + clip_a.1 * (ta1 - ta0);
        let sub_a = ca.subsegment(clip_a.0..clip_a.1);
        clip_cubic_pair(
            orig_a,
            orig_b,
            sub_a,
            new_ta0,
            new_ta1,
            cb,
            tb0,
            tb1,
            swapped,
            tol,
            depth + 1,
            budget,
            out,
        );
        return;
    }

    // Local sub-segment overlap detection when fat-line clipping stalls at depth >= 6.
    if depth >= 6 {
        if let Some(local_ov) = detect_cubic_overlap(ca, cb, tol) {
            for (sa, sb) in local_ov {
                let ta = ta0 + sa * (ta1 - ta0);
                let tb = tb0 + sb * (tb1 - tb0);
                let (t_orig, u_orig) = if swapped { (tb, ta) } else { (ta, tb) };
                if let Some((tr, ur)) =
                    polish_cubic_intersection(orig_a, orig_b, t_orig, u_orig, tol)
                {
                    out.push((tr, ur));
                }
            }
            return;
        }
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
            budget,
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
            budget,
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
            budget,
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
            budget,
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

/// Polish `(t, u)` for both transverse crossings (damped 2D Newton with exact Cramer's rule)
/// and tangent/singular contacts (alternating closest-point projection + 1D refinement).
fn polish_cubic_intersection(
    c1: CubicBez,
    c2: CubicBez,
    mut t: f64,
    mut u: f64,
    tol: f64,
) -> Option<(f64, f64)> {
    let dc1 = c1.deriv();
    let dc2 = c2.deriv();

    for _ in 0..16 {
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
        if scale > 1e-14 && det.abs() > 1e-12 * scale {
            // Solve [v1, -v2] [dt, du]^T = -r via Cramer's rule:
            //   det = -v1.x * v2.y + v1.y * v2.x
            //   dt  = (r.x * v2.y - r.y * v2.x) / det
            //   du  = (v1.y * r.x - v1.x * r.y) / det
            let dt = (r.x * v2.y - r.y * v2.x) / det;
            let du = (v1.y * r.x - v1.x * r.y) / det;
            let mut accepted = false;
            for &lambda in &[1.0, 0.5, 0.25, 0.125] {
                let nt = (t + lambda * dt).clamp(0.0, 1.0);
                let nu = (u + lambda * du).clamp(0.0, 1.0);
                if c1.eval(nt).distance(c2.eval(nu)) < dist {
                    t = nt;
                    u = nu;
                    accepted = true;
                    break;
                }
            }
            if accepted {
                continue;
            }
        }
        // Fallback for tangent/singular Jacobian: alternating exact projection.
        let n2 = c2.nearest(c1.eval(t), 1e-11);
        let n1 = c1.nearest(c2.eval(n2.t), 1e-11);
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
            cell_size: (tol * 4.0).max(1e-12),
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
    for &t in &[0.2, 0.4, 0.5, 0.6, 0.8] {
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
    tol: f64,
) -> Option<(Point, Point)> {
    let len = seg.arclen();
    let min_len = (tol * 1e-3).clamp(1e-15, 1e-10);
    if len < min_len {
        return None;
    }

    let mut fallback: Option<(Point, Point)> = None;
    for &cand_t in &[0.5, 0.25, 0.75, 0.15, 0.85, 0.35, 0.65] {
        let tan = seg.deriv(cand_t);
        let tan_len = tan.hypot();
        if tan_len < 1e-12 {
            continue;
        }
        let mid = seg.eval(cand_t);
        let n_left = Vec2::new(-tan.y / tan_len, tan.x / tan_len);

        // Limit step by segment length and local radius of curvature AT `cand_t`.
        let mut base_delta = (len * 0.15).min(0.05).max(tol * 0.25);
        let kappa = seg.curvature_abs_at(cand_t);
        if kappa > 1e-6 {
            base_delta = base_delta.min(0.25 / kappa);
        }

        let min_delta = (tol * 1e-4).min(1e-12);
        let left_opt =
            safe_probe_in_direction(mid, n_left, base_delta, min_delta, self_idx, all_segs, tree);
        let right_opt =
            safe_probe_in_direction(mid, -n_left, base_delta, min_delta, self_idx, all_segs, tree);
        if let (Some(pl), Some(pr)) = (left_opt, right_opt) {
            return Some((pl, pr));
        }
        if fallback.is_none() {
            let pl = left_opt.unwrap_or(mid + n_left * min_delta);
            let pr = right_opt.unwrap_or(mid - n_left * min_delta);
            fallback = Some((pl, pr));
        }
    }

    fallback
}

fn safe_probe_in_direction(
    mid: Point,
    dir: Vec2,
    init_delta: f64,
    min_delta: f64,
    self_idx: usize,
    all_segs: &[Seg],
    tree: &RTree<SegEntry>,
) -> Option<Point> {
    let mut delta = init_delta;
    for _ in 0..40 {
        let probe_end = mid + dir * delta;
        let probe_line = Line::new(mid, probe_end);
        let bb = Rect::from_points(mid, probe_end);
        let pad = (delta * 0.1).max(min_delta);
        let query = AABB::from_corners([bb.x0 - pad, bb.y0 - pad], [bb.x1 + pad, bb.y1 + pad]);
        let mut blocked = false;
        for entry in tree.locate_in_envelope_intersecting(query) {
            if entry.index == self_idx {
                continue;
            }
            let other = all_segs[entry.index].subsegment(entry.t0, entry.t1);
            let hits = intersect_segs(Seg::Line(probe_line), other, (delta * 1e-3).min(1e-7));
            if !hits.is_empty() || other.distance_to_point(probe_end) < delta * 0.1 {
                blocked = true;
                break;
            }
        }
        if !blocked {
            return Some(probe_end);
        }
        delta *= 0.5;
        if delta < min_delta {
            break;
        }
    }
    None
}

/// Walk kept directed half-edges into strictly closed non-crossing boundary loops.
///
/// At pinch vertices (out-degree > 1), arriving along `in_edge` and selecting
/// the first outgoing edge encountered sweeping **clockwise** from the incoming
/// backward tangent hugs the face interior on the left without crossing.
/// Uses exact wrapped CW-sweep comparison (zero `0/2π` branch-cut or sort-transitivity bugs).
fn extract_boundary_loops(edges: &[DirectedEdge], snap_tol: f64) -> GeomResult<Vec<Vec<Seg>>> {
    let mut outgoing: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
    for (idx, e) in edges.iter().enumerate() {
        outgoing.entry(e.u).or_default().push(idx);
    }

    let mut visited = vec![false; edges.len()];
    let mut closed_loops: Vec<Vec<Seg>> = Vec::new();
    let mut open_chains: Vec<Vec<Seg>> = Vec::new();

    for start_idx in 0..edges.len() {
        if visited[start_idx] {
            continue;
        }
        let mut loop_segs = Vec::new();
        let mut cur_idx = start_idx;
        let start_vertex = edges[start_idx].u;
        let mut closed = false;

        for _ in 0..=edges.len() {
            if visited[cur_idx] {
                break;
            }
            visited[cur_idx] = true;
            let cur = edges[cur_idx];
            loop_segs.push(cur.seg);

            if cur.v == start_vertex {
                closed = true;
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
            if closed {
                closed_loops.push(loop_segs);
            } else {
                open_chains.push(loop_segs);
            }
        }
    }

    // Attempt to stitch any tiny-gap open chains (within 4 * snap_tol) before rejecting.
    let stitch_tol = (snap_tol * 4.0).max(1e-6);
    while let Some(mut chain) = open_chains.pop() {
        loop {
            let tail = chain.last().unwrap().end();
            let head = chain[0].start();
            if tail.distance(head) <= stitch_tol {
                let last_seg = chain.pop().unwrap();
                chain.push(last_seg.snap_endpoints(last_seg.start(), head));
                closed_loops.push(chain);
                break;
            }
            // Look for another open chain whose start matches our tail within stitch_tol.
            let mut best_idx = None;
            let mut best_d = stitch_tol;
            for (idx, other) in open_chains.iter().enumerate() {
                let d = tail.distance(other[0].start());
                if d <= best_d {
                    best_d = d;
                    best_idx = Some(idx);
                }
            }
            if let Some(idx) = best_idx {
                let mut next_chain = open_chains.remove(idx);
                let mid = tail.midpoint(next_chain[0].start());
                let last_seg = chain.pop().unwrap();
                chain.push(last_seg.snap_endpoints(last_seg.start(), mid));
                next_chain[0] = next_chain[0].snap_endpoints(mid, next_chain[0].end());
                chain.extend(next_chain);
            } else {
                let gap = tail.distance(head);
                return Err(GeomError::DegenerateGeometry(format!(
                    "boolean boundary extraction produced unclosed chain (gap={gap:.6} mm)"
                )));
            }
        }
    }

    Ok(closed_loops)
}

#[inline]
fn normalized_angle(v: Vec2) -> f64 {
    let a = v.y.atan2(v.x);
    if a < 0.0 {
        a + std::f64::consts::TAU
    } else {
        a
    }
}

/// Compute a strictly well-ordered CW sweep key `(cw_angle, tangent_rank)` from
/// `back_seg` to candidate outgoing edge `cand`, completely free of `0/2π` wraparound
/// discontinuities and comparator non-transitivity.
fn cw_sweep_key(back_seg: Seg, cand: Seg) -> (f64, f64, f64) {
    let t_back = back_seg.start_tangent_dir();
    let t_cand = cand.start_tangent_dir();
    let ang_back = normalized_angle(t_back);
    let ang_cand = normalized_angle(t_cand);

    // Wrapped angular separation in [0, π] via exact dot/cross (immune to 0/2π branch cut).
    let sin_diff = t_back.cross(t_cand);
    let cos_diff = t_back.dot(t_cand);
    let ang_diff = sin_diff.atan2(cos_diff); // in (-π, π], positive = cand is CCW of back

    const TANGENT_ANG_TOL: f64 = 1e-5;
    if ang_diff.abs() <= TANGENT_ANG_TOL {
        // Tangent outgoing edge: tie-break by curvature (and small-arc perpendicular offset).
        // A curve with `k_cand < k_back` bends MORE CW than `back_seg`, so sweeping CW from
        // `back_seg` hits it immediately (angle ~0); `k_cand > k_back` bends more CCW (~TAU).
        let k_back = back_seg.start_curvature();
        let k_cand = cand.start_curvature();
        let dk = k_cand - k_back;

        // Secondary geometric probe at small shared arc-length along both curves.
        let probe = back_seg.arclen().min(cand.arclen()) * 0.05;
        let tb = (probe / back_seg.arclen().max(1e-12)).clamp(1e-4, 0.25);
        let tc = (probe / cand.arclen().max(1e-12)).clamp(1e-4, 0.25);
        let off_back = t_back.cross(back_seg.eval(tb) - back_seg.start());
        let off_cand = t_back.cross(cand.eval(tc) - cand.start());
        let doff = off_cand - off_back;

        let more_cw = if dk.abs() > 1e-6 {
            dk < 0.0
        } else {
            doff < 0.0
        };
        if more_cw {
            // Sweeping CW hits `cand` immediately; closer curvature (`dk` less negative) comes first.
            (0.0, -dk, -doff)
        } else {
            // Sweeping CW wraps almost a full turn around to hit `cand`.
            (std::f64::consts::TAU, -dk, -doff)
        }
    } else {
        // Non-tangent: exact CW sweep angle from `back_seg` to `cand` in (0, TAU).
        let cw_angle = (ang_back - ang_cand).rem_euclid(std::f64::consts::TAU);
        (cw_angle, 0.0, 0.0)
    }
}

fn pick_next_cw_edge(
    back_seg: Seg,
    candidates: &[usize],
    edges: &[DirectedEdge],
    visited: &[bool],
) -> Option<usize> {
    let mut best: Option<(usize, (f64, f64, f64))> = None;
    for &edge_id in candidates {
        if visited[edge_id] {
            continue;
        }
        let key = cw_sweep_key(back_seg, edges[edge_id].seg);
        let better = match best {
            None => true,
            Some((best_id, best_key)) => {
                key.0
                    .total_cmp(&best_key.0)
                    .then_with(|| key.1.total_cmp(&best_key.1))
                    .then_with(|| key.2.total_cmp(&best_key.2))
                    .then_with(|| edge_id.cmp(&best_id))
                    == Ordering::Less
            }
        };
        if better {
            best = Some((edge_id, key));
        }
    }
    best.map(|(id, _)| id)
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
    if segs.len() < 3 {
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
        if run.len() >= 3 {
            // Iteratively search for the minimum cubic count that fits within `merge_tol`
            // under bidirectional Hausdorff error.
            let mut best: Option<Vec<CubicBez>> = None;
            for target in (1..run.len()).rev() {
                if let Some(reduced) = try_refit_cubic_chain(&run, target, merge_tol) {
                    best = Some(reduced);
                } else {
                    break;
                }
            }
            if let Some(reduced) = best {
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

    // Build accurate per-cubic arc-length lookup tables so `sample_at(s)` inverts true
    // arc-length rather than falsely assuming `t == s / L`.
    const LUT_STEPS: usize = 32;
    let mut luts: Vec<[f64; LUT_STEPS + 1]> = Vec::with_capacity(chain.len());
    let mut lens: Vec<f64> = Vec::with_capacity(chain.len());
    let mut total_len = 0.0_f64;

    for &c in chain {
        let mut table = [0.0_f64; LUT_STEPS + 1];
        let mut prev = c.eval(0.0);
        let mut cum = 0.0_f64;
        for (step, slot) in table.iter_mut().enumerate().skip(1) {
            let p = c.eval(step as f64 / LUT_STEPS as f64);
            cum += prev.distance(p);
            *slot = cum;
            prev = p;
        }
        luts.push(table);
        lens.push(cum);
        total_len += cum;
    }
    if total_len < 1e-9 {
        return None;
    }

    let sample_at = |s: f64| -> (Point, Vec2) {
        let s = s.clamp(0.0, total_len);
        let mut acc = 0.0;
        for (idx, &l) in lens.iter().enumerate() {
            if s <= acc + l || idx + 1 == chain.len() {
                let target_local = (s - acc).clamp(0.0, l);
                let table = &luts[idx];
                let local_t = if l > 1e-12 {
                    let pos = table.partition_point(|&v| v < target_local);
                    if pos == 0 {
                        0.0
                    } else if pos >= LUT_STEPS {
                        1.0
                    } else {
                        let s0 = table[pos - 1];
                        let s1 = table[pos];
                        let frac = if s1 - s0 > 1e-15 {
                            (target_local - s0) / (s1 - s0)
                        } else {
                            0.0
                        };
                        ((pos - 1) as f64 + frac) / LUT_STEPS as f64
                    }
                } else {
                    0.0
                };
                let c = chain[idx];
                let p = c.eval(local_t);
                let d = c.deriv().eval(local_t).to_vec2();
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

        let mut pts: Vec<Point> = Vec::with_capacity(17);
        let mut us = Vec::with_capacity(17);
        let mut cum = 0.0_f64;
        for m in 0..=16 {
            let frac = m as f64 / 16.0;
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

    // Bidirectional error verification:
    // (1) Every original chain sample stays within `tol` of `fitted`.
    for orig in chain {
        for m in 1..8 {
            let p = orig.eval(m as f64 / 8.0);
            let best = fitted
                .iter()
                .map(|c| c.nearest(p, 1e-8).distance_sq.sqrt())
                .fold(f64::INFINITY, f64::min);
            if best > tol {
                return None;
            }
        }
    }
    // (2) Every fitted cubic sample stays within `tol` of `chain` (catches handle bulges).
    for cb in &fitted {
        for m in 1..16 {
            let p = cb.eval(m as f64 / 16.0);
            let best = chain
                .iter()
                .map(|orig| orig.nearest(p, 1e-8).distance_sq.sqrt())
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
