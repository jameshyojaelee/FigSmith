//! Variable-width and calligraphic stroke expansion on [`kurbo::BezPath`].
//!
//! Expands open or closed paths into smooth, closed cubic Bézier outlines:
//!
//! * [`WidthProfile`] interpolates arbitrary asymmetric left/right width stops
//!   using **Fritsch–Carlson monotone piecewise cubic Hermite interpolation**,
//!   guaranteeing $C^1$ smoothness with **zero overshoot and zero negative widths**.
//! * Supports [`StrokeJoin::{Round, Miter, Bevel}`], [`StrokeCap::{Round, Butt, Square}`],
//!   and optional calligraphic flat-nib projection (`nib_angle_deg`).
//! * Automatically clips tight-curvature swallowtail self-intersections and
//!   fits smooth cubic Bézier outlines within `tolerance_mm` (default `0.01 mm`).

use std::f64::consts::{FRAC_PI_2, PI, TAU};

use kurbo::{
    BezPath, CubicBez, Line, ParamCurve, ParamCurveArclen, ParamCurveDeriv, ParamCurveNearest,
    PathEl, Point, Vec2,
};
use serde::{Deserialize, Serialize};

use crate::boolean::{boolean_op_with_options, fit_single_cubic_ls, BooleanOp, BooleanOptions};
use crate::{check_finite_path, check_finite_scalar, GeomError, GeomResult};

/// Minimum aspect ratio (thickness / width) of a calligraphic flat nib.
const NIB_MIN_ASPECT: f64 = 0.08;

/// A single width sample along a normalized path parameter `t ∈ [0.0, 1.0]`.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct WidthStop {
    /// Normalized arc-length position along the subpath in `[0.0, 1.0]`.
    pub t: f64,
    /// Offset width to the left of the spine (mm, must be `>= 0.0`).
    pub left_mm: f64,
    /// Offset width to the right of the spine (mm, must be `>= 0.0`).
    pub right_mm: f64,
}

impl WidthStop {
    /// Create a symmetric width stop where both left and right equal `half_width_mm`.
    pub fn symmetric(t: f64, half_width_mm: f64) -> Self {
        Self {
            t,
            left_mm: half_width_mm,
            right_mm: half_width_mm,
        }
    }
}

/// Monotone-interpolated variable-width profile along a path (`t ∈ [0.0, 1.0]`).
///
/// Uses Fritsch–Carlson monotone cubic Hermite interpolation independently on
/// the left and right half-width channels so interpolated widths never overshoot
/// or dip below zero.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct WidthProfile {
    stops: Vec<WidthStop>,
    slopes_left: Vec<f64>,
    slopes_right: Vec<f64>,
}

impl WidthProfile {
    /// Construct a validated [`WidthProfile`] from one or more [`WidthStop`]s.
    pub fn new(mut stops: Vec<WidthStop>) -> GeomResult<Self> {
        if stops.is_empty() {
            return Err(GeomError::InvalidParameter(
                "WidthProfile requires at least one WidthStop".to_string(),
            ));
        }
        for (idx, s) in stops.iter().enumerate() {
            check_finite_scalar(s.t, &format!("WidthStop[{idx}].t"))?;
            check_finite_scalar(s.left_mm, &format!("WidthStop[{idx}].left_mm"))?;
            check_finite_scalar(s.right_mm, &format!("WidthStop[{idx}].right_mm"))?;
            if !(0.0..=1.0).contains(&s.t) {
                return Err(GeomError::InvalidParameter(format!(
                    "WidthStop[{idx}].t ({}) must lie in [0.0, 1.0]",
                    s.t
                )));
            }
            if s.left_mm < 0.0 || s.right_mm < 0.0 {
                return Err(GeomError::InvalidParameter(format!(
                    "WidthStop[{idx}] widths must be non-negative (left={}, right={})",
                    s.left_mm, s.right_mm
                )));
            }
        }

        stops.sort_by(|a, b| a.t.total_cmp(&b.t));

        // Coalesce stops with duplicate `t` (keeping the later stop).
        let mut deduped: Vec<WidthStop> = Vec::with_capacity(stops.len());
        for s in stops {
            if let Some(last) = deduped.last_mut() {
                if (s.t - last.t).abs() < 1e-12 {
                    *last = s;
                    continue;
                }
            }
            deduped.push(s);
        }

        let ts: Vec<f64> = deduped.iter().map(|s| s.t).collect();
        let ls: Vec<f64> = deduped.iter().map(|s| s.left_mm).collect();
        let rs: Vec<f64> = deduped.iter().map(|s| s.right_mm).collect();

        let slopes_left = fritsch_carlson_slopes(&ts, &ls);
        let slopes_right = fritsch_carlson_slopes(&ts, &rs);

        Ok(Self {
            stops: deduped,
            slopes_left,
            slopes_right,
        })
    }

    /// Construct a constant symmetric width profile with total stroke width `total_width_mm`.
    pub fn uniform(total_width_mm: f64) -> GeomResult<Self> {
        check_finite_scalar(total_width_mm, "total_width_mm")?;
        if total_width_mm < 0.0 {
            return Err(GeomError::InvalidParameter(
                "total_width_mm must be non-negative".to_string(),
            ));
        }
        let half = 0.5 * total_width_mm;
        Self::new(vec![
            WidthStop::symmetric(0.0, half),
            WidthStop::symmetric(1.0, half),
        ])
    }

    /// Construct a symmetric profile from `(t, half_width_mm)` pairs.
    pub fn symmetric(pairs: &[(f64, f64)]) -> GeomResult<Self> {
        let stops = pairs
            .iter()
            .map(|&(t, hw)| WidthStop::symmetric(t, hw))
            .collect();
        Self::new(stops)
    }

    /// Return the sorted stops backing this profile.
    pub fn stops(&self) -> &[WidthStop] {
        &self.stops
    }

    /// Evaluate `(left_mm, right_mm)` at normalized arc-length parameter `t ∈ [0.0, 1.0]`.
    pub fn eval(&self, t: f64) -> (f64, f64) {
        let n = self.stops.len();
        if n == 1 {
            return (self.stops[0].left_mm, self.stops[0].right_mm);
        }
        let t = t.clamp(0.0, 1.0);
        if t <= self.stops[0].t {
            return (self.stops[0].left_mm, self.stops[0].right_mm);
        }
        if t >= self.stops[n - 1].t {
            return (self.stops[n - 1].left_mm, self.stops[n - 1].right_mm);
        }

        // Binary search interval [k, k+1].
        let idx = self
            .stops
            .partition_point(|s| s.t <= t)
            .saturating_sub(1)
            .min(n - 2);
        let t0 = self.stops[idx].t;
        let t1 = self.stops[idx + 1].t;
        let h = t1 - t0;
        let s = if h > 1e-15 { (t - t0) / h } else { 0.0 };

        let left = eval_hermite(
            s,
            h,
            self.stops[idx].left_mm,
            self.stops[idx + 1].left_mm,
            self.slopes_left[idx],
            self.slopes_left[idx + 1],
        )
        .max(0.0);
        let right = eval_hermite(
            s,
            h,
            self.stops[idx].right_mm,
            self.stops[idx + 1].right_mm,
            self.slopes_right[idx],
            self.slopes_right[idx + 1],
        )
        .max(0.0);
        (left, right)
    }
}

/// Compute Fritsch–Carlson monotone cubic Hermite slopes.
fn fritsch_carlson_slopes(xs: &[f64], ys: &[f64]) -> Vec<f64> {
    let n = xs.len();
    if n <= 1 {
        return vec![0.0; n];
    }
    let mut hs = Vec::with_capacity(n - 1);
    let mut deltas = Vec::with_capacity(n - 1);
    for k in 0..(n - 1) {
        let h = xs[k + 1] - xs[k];
        hs.push(h);
        deltas.push(if h > 1e-15 {
            (ys[k + 1] - ys[k]) / h
        } else {
            0.0
        });
    }

    let mut ms = vec![0.0; n];
    ms[0] = deltas[0];
    ms[n - 1] = deltas[n - 2];

    for k in 1..(n - 1) {
        let d_prev = deltas[k - 1];
        let d_next = deltas[k];
        if d_prev * d_next <= 0.0 || d_prev.abs() < 1e-15 || d_next.abs() < 1e-15 {
            ms[k] = 0.0;
        } else {
            // Weighted harmonic mean (Fritsch–Butland) for non-uniform spacing.
            let w1 = 2.0 * hs[k] + hs[k - 1];
            let w2 = hs[k] + 2.0 * hs[k - 1];
            ms[k] = (w1 + w2) / (w1 / d_prev + w2 / d_next);
        }
    }

    // Enforce Fritsch–Carlson monotonicity disk α² + β² ≤ 9.
    for k in 0..(n - 1) {
        let dk = deltas[k];
        if dk.abs() < 1e-15 {
            ms[k] = 0.0;
            ms[k + 1] = 0.0;
            continue;
        }
        let mut alpha = ms[k] / dk;
        let mut beta = ms[k + 1] / dk;
        if alpha < 0.0 {
            alpha = 0.0;
            ms[k] = 0.0;
        }
        if beta < 0.0 {
            beta = 0.0;
            ms[k + 1] = 0.0;
        }
        let r2 = alpha * alpha + beta * beta;
        if r2 > 9.0 {
            let tau = 3.0 / r2.sqrt();
            ms[k] = tau * alpha * dk;
            ms[k + 1] = tau * beta * dk;
        }
    }

    ms
}

#[inline]
fn eval_hermite(s: f64, h: f64, y0: f64, y1: f64, m0: f64, m1: f64) -> f64 {
    let s2 = s * s;
    let s3 = s2 * s;
    let h00 = 2.0 * s3 - 3.0 * s2 + 1.0;
    let h10 = s3 - 2.0 * s2 + s;
    let h01 = -2.0 * s3 + 3.0 * s2;
    let h11 = s3 - s2;
    h00 * y0 + h10 * h * m0 + h01 * y1 + h11 * h * m1
}

/// Corner join style for stroke expansion.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum StrokeJoin {
    Round,
    Miter,
    Bevel,
}

/// End cap style for open strokes.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum StrokeCap {
    Round,
    Butt,
    Square,
}

/// Options governing stroke expansion.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct StrokeOptions {
    pub join: StrokeJoin,
    pub cap: StrokeCap,
    /// Miter ratio limit before falling back to bevel (default `4.0`).
    pub miter_limit: f64,
    /// Optional fixed calligraphic nib angle in degrees (measured clockwise from
    /// `+x` in FigSmith's y-down canvas coordinate frame).
    pub nib_angle_deg: Option<f64>,
    /// Maximum cubic outline fitting error in millimeters (default `0.01 mm`).
    pub tolerance_mm: f64,
}

impl Default for StrokeOptions {
    fn default() -> Self {
        Self {
            join: StrokeJoin::Round,
            cap: StrokeCap::Round,
            miter_limit: 4.0,
            nib_angle_deg: None,
            tolerance_mm: 0.01,
        }
    }
}

/// Expand a uniform-width stroke into a smooth closed cubic [`kurbo::BezPath`].
pub fn expand_stroke(
    path: &BezPath,
    width_mm: f64,
    options: &StrokeOptions,
) -> GeomResult<BezPath> {
    let profile = WidthProfile::uniform(width_mm)?;
    expand_stroke_with_profile(path, &profile, options)
}

/// Expand a variable-width (and optionally calligraphic) stroke into a smooth
/// closed cubic [`kurbo::BezPath`].
pub fn expand_stroke_with_profile(
    path: &BezPath,
    profile: &WidthProfile,
    options: &StrokeOptions,
) -> GeomResult<BezPath> {
    check_finite_path(path, "expand_stroke path")?;
    let miter_limit = check_finite_scalar(options.miter_limit, "miter_limit")?;
    let tol = check_finite_scalar(options.tolerance_mm, "tolerance_mm")?;
    if miter_limit < 1.0 {
        return Err(GeomError::InvalidParameter(
            "miter_limit must be >= 1.0".to_string(),
        ));
    }
    if tol <= 0.0 {
        return Err(GeomError::InvalidParameter(
            "tolerance_mm must be strictly positive".to_string(),
        ));
    }
    let nib_vec = if let Some(deg) = options.nib_angle_deg {
        check_finite_scalar(deg, "nib_angle_deg")?;
        let rad = deg.to_radians();
        Some(Vec2::new(rad.cos(), rad.sin()))
    } else {
        None
    };

    // Zero-width profiles emit an empty outline instead of degenerate zero-area contours.
    if profile
        .stops()
        .iter()
        .all(|s| s.left_mm == 0.0 && s.right_mm == 0.0)
    {
        return Ok(BezPath::new());
    }

    let subpaths = extract_subpaths(path);
    let mut result = BezPath::new();

    for sp in subpaths {
        if sp.segs.is_empty() {
            continue;
        }
        expand_subpath(&sp, profile, options, nib_vec, tol, &mut result);
    }

    Ok(result)
}

// -----------------------------------------------------------------------------
// Spine extraction & arc-length parameterization
// -----------------------------------------------------------------------------

#[derive(Debug, Clone, Copy)]
enum SpineSeg {
    Line(Line),
    Cubic(CubicBez),
}

impl SpineSeg {
    fn start(self) -> Point {
        match self {
            SpineSeg::Line(l) => l.p0,
            SpineSeg::Cubic(c) => c.p0,
        }
    }

    fn eval(self, t: f64) -> Point {
        match self {
            SpineSeg::Line(l) => l.eval(t),
            SpineSeg::Cubic(c) => c.eval(t),
        }
    }

    fn tangent_dir(self, t: f64) -> Vec2 {
        match self {
            SpineSeg::Line(l) => {
                let d = l.p1 - l.p0;
                let len = d.hypot();
                if len > 1e-15 {
                    d / len
                } else {
                    Vec2::new(1.0, 0.0)
                }
            }
            SpineSeg::Cubic(c) => {
                let d = c.deriv().eval(t).to_vec2();
                let len = d.hypot();
                if len > 1e-9 {
                    return d / len;
                }
                // Handle zero-derivative endpoint or cusp by probing slightly inward.
                let eps = 1e-4;
                let p_a = c.eval((t - eps).max(0.0));
                let p_b = c.eval((t + eps).min(1.0));
                let fallback = p_b - p_a;
                let flen = fallback.hypot();
                if flen > 1e-12 {
                    fallback / flen
                } else {
                    let chord = c.p3 - c.p0;
                    let clen = chord.hypot();
                    if clen > 1e-12 {
                        chord / clen
                    } else {
                        Vec2::new(1.0, 0.0)
                    }
                }
            }
        }
    }

    fn arclen(self) -> f64 {
        match self {
            SpineSeg::Line(l) => l.p0.distance(l.p1),
            SpineSeg::Cubic(c) => c.arclen(1e-6),
        }
    }
}

struct Subpath {
    segs: Vec<SpineSeg>,
    closed: bool,
}

fn solve_quadratic_unit(a: f64, b: f64, c: f64) -> Vec<f64> {
    let mut out = Vec::new();
    if a.abs() < 1e-14 {
        if b.abs() > 1e-14 {
            let r = -c / b;
            if r > 1e-6 && r < 1.0 - 1e-6 {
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
    if r1 > 1e-6 && r1 < 1.0 - 1e-6 {
        out.push(r1);
    }
    if r2 > 1e-6 && r2 < 1.0 - 1e-6 && (r2 - r1).abs() > 1e-12 {
        out.push(r2);
    }
    out
}

/// Find all exact real roots of `a*t^3 + b*t^2 + c*t + d == 0` in `(0, 1)`.
fn solve_cubic_unit(a: f64, b: f64, c: f64, d: f64) -> Vec<f64> {
    if a.abs() < 1e-14 {
        return solve_quadratic_unit(b, c, d);
    }
    let eval = |t: f64| ((a * t + b) * t + c) * t + d;
    let mut breaks = vec![0.0_f64];
    breaks.extend(solve_quadratic_unit(3.0 * a, 2.0 * b, c));
    breaks.push(1.0);
    breaks.sort_by(f64::total_cmp);

    let mut roots = Vec::new();
    for w in breaks.windows(2) {
        let (mut lo, mut hi) = (w[0], w[1]);
        let ylo = eval(lo);
        let yhi = eval(hi);
        if ylo.abs() < 1e-13 && lo > 1e-6 && lo < 1.0 - 1e-6 {
            roots.push(lo);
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
            if r > 1e-6 && r < 1.0 - 1e-6 {
                roots.push(r);
            }
        }
    }
    roots
}

fn find_cubic_cusp_splits(c: CubicBez) -> Vec<f64> {
    // Derivative c'(t) = a*t^2 + b*t + c0 (quadratic in t).
    let d0 = (c.p1 - c.p0) * 3.0;
    let d1 = (c.p2 - c.p1) * 3.0;
    let d2 = (c.p3 - c.p2) * 3.0;
    let a = d0 - d1 * 2.0 + d2;
    let b = (d1 - d0) * 2.0;
    let c0 = d0;

    let mut candidates: Vec<f64> = Vec::new();
    // Exact roots of x'(t) = 0 and y'(t) = 0.
    candidates.extend(solve_quadratic_unit(a.x, b.x, c0.x));
    candidates.extend(solve_quadratic_unit(a.y, b.y, c0.y));
    // Exact critical points of |c'(t)|^2 -> roots of c'(t) . c''(t) = 0 (cubic).
    // c''(t) = 2*a*t + b.
    let ca = 2.0 * a.dot(a);
    let cb = 3.0 * a.dot(b);
    let cc = b.dot(b) + 2.0 * a.dot(c0);
    let cd = b.dot(c0);
    candidates.extend(solve_cubic_unit(ca, cb, cc, cd));

    candidates.sort_by(f64::total_cmp);
    let dc = c.deriv();
    let scale = c.arclen(1e-5).max(1.0);
    let mut split_ts: Vec<f64> = Vec::new();

    for t in candidates {
        if split_ts.last().is_some_and(|&prev| (t - prev).abs() < 1e-4) {
            continue;
        }
        let spd = dc.eval(t).to_vec2().hypot();
        let is_low_speed = spd < 1e-3 * scale;
        let is_sharp_turn = if spd < 0.05 * scale {
            let eps = 1e-3_f64.min(t * 0.5).min((1.0 - t) * 0.5);
            let t_before = dc.eval(t - eps).to_vec2();
            let t_after = dc.eval(t + eps).to_vec2();
            let lb = t_before.hypot();
            let la = t_after.hypot();
            lb > 1e-12 && la > 1e-12 && (t_before / lb).dot(t_after / la) < 0.0
        } else {
            false
        };
        if is_low_speed || is_sharp_turn {
            split_ts.push(t);
        }
    }
    split_ts
}

fn extract_subpaths(path: &BezPath) -> Vec<Subpath> {
    let mut subpaths = Vec::new();
    let mut cur_segs: Vec<SpineSeg> = Vec::new();
    let mut start_pt: Option<Point> = None;
    let mut cur_pt: Option<Point> = None;

    let push_cubic_split_cusps = |segs: &mut Vec<SpineSeg>, c: CubicBez| {
        let split_ts = find_cubic_cusp_splits(c);
        if split_ts.is_empty() {
            if c.arclen(1e-6) > 1e-9 {
                segs.push(SpineSeg::Cubic(c));
            }
        } else {
            let mut cuts = Vec::with_capacity(split_ts.len() + 2);
            cuts.push(0.0);
            for t in split_ts {
                if t > *cuts.last().unwrap() + 1e-4 && t < 1.0 - 1e-4 {
                    cuts.push(t);
                }
            }
            cuts.push(1.0);
            for w in cuts.windows(2) {
                let sub = c.subsegment(w[0]..w[1]);
                if sub.arclen(1e-6) > 1e-9 {
                    segs.push(SpineSeg::Cubic(sub));
                }
            }
        }
    };

    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => {
                if !cur_segs.is_empty() {
                    subpaths.push(Subpath {
                        segs: std::mem::take(&mut cur_segs),
                        closed: false,
                    });
                }
                start_pt = Some(p);
                cur_pt = Some(p);
            }
            PathEl::LineTo(p) => {
                if let Some(c) = cur_pt {
                    if c.distance(p) > 1e-9 {
                        cur_segs.push(SpineSeg::Line(Line::new(c, p)));
                    }
                    cur_pt = Some(p);
                }
            }
            PathEl::QuadTo(p1, p2) => {
                if let Some(c) = cur_pt {
                    let cb = kurbo::QuadBez::new(c, p1, p2).raise();
                    push_cubic_split_cusps(&mut cur_segs, cb);
                    cur_pt = Some(p2);
                }
            }
            PathEl::CurveTo(p1, p2, p3) => {
                if let Some(c) = cur_pt {
                    let cb = CubicBez::new(c, p1, p2, p3);
                    push_cubic_split_cusps(&mut cur_segs, cb);
                    cur_pt = Some(p3);
                }
            }
            PathEl::ClosePath => {
                if let (Some(s), Some(c)) = (start_pt, cur_pt) {
                    if c.distance(s) > 1e-9 {
                        cur_segs.push(SpineSeg::Line(Line::new(c, s)));
                    }
                }
                if !cur_segs.is_empty() {
                    subpaths.push(Subpath {
                        segs: std::mem::take(&mut cur_segs),
                        closed: true,
                    });
                }
                start_pt = None;
                cur_pt = None;
            }
        }
    }
    if !cur_segs.is_empty() {
        subpaths.push(Subpath {
            segs: cur_segs,
            closed: false,
        });
    }
    subpaths
}

// -----------------------------------------------------------------------------
// Offset generation, self-intersection trimming, joins, caps & cubic fitting
// -----------------------------------------------------------------------------

#[derive(Debug, Clone)]
enum OutSeg {
    Line(Line),
    Cubic(CubicBez),
}

impl OutSeg {
    fn start(&self) -> Point {
        match *self {
            OutSeg::Line(l) => l.p0,
            OutSeg::Cubic(c) => c.p0,
        }
    }

    fn end(&self) -> Point {
        match *self {
            OutSeg::Line(l) => l.p1,
            OutSeg::Cubic(c) => c.p3,
        }
    }

    fn reversed(&self) -> OutSeg {
        match *self {
            OutSeg::Line(l) => OutSeg::Line(Line::new(l.p1, l.p0)),
            OutSeg::Cubic(c) => OutSeg::Cubic(CubicBez::new(c.p3, c.p2, c.p1, c.p0)),
        }
    }
}

struct SampledSide {
    pts: Vec<Point>,
    start_tan: Vec2,
    end_tan: Vec2,
    /// True if any step moved opposite the spine tangent (curvature radius < half-width).
    any_inverted: bool,
    /// True if every non-degenerate step moved opposite the spine tangent (or collapsed to 0).
    all_inverted_or_collapsed: bool,
}

/// Evaluate the left and right offset vectors from spine point `P(s)` for
/// unit left normal `n_left` and optional calligraphic nib axis `nib_vec`.
///
/// For a calligraphic elliptical nib with semi-major axis `w` along `u = nib_vec`
/// and semi-minor axis `a * w` along `u_perp` (`a = NIB_MIN_ASPECT`), the exact
/// Minkowski contact offset vector is:
///   `d(n, w) = w * ((n·u) u + a^2 (n·u_perp) u_perp) / sqrt((n·u)^2 + a^2 (n·u_perp)^2)`
/// which has exact peak width `w` when `n || u` (zero artificial inflation) and
/// produces chisel-angled end caps aligned with the nib.
fn eval_offset_vectors(
    profile: &WidthProfile,
    t_global: f64,
    n_left: Vec2,
    nib_vec: Option<Vec2>,
) -> (Vec2, Vec2, f64, f64) {
    let (wl, wr) = profile.eval(t_global);
    if let Some(u) = nib_vec {
        let u_perp = Vec2::new(-u.y, u.x);
        let nu = n_left.dot(u);
        let np = n_left.dot(u_perp);
        let a2 = NIB_MIN_ASPECT * NIB_MIN_ASPECT;
        let denom = (nu * nu + a2 * np * np).sqrt().max(1e-12);
        let contact = (u * nu + u_perp * (a2 * np)) / denom;
        (contact * wl, -contact * wr, wl * denom, wr * denom)
    } else {
        (n_left * wl, -n_left * wr, wl, wr)
    }
}

/// Arc-length lookup table for a single `SpineSeg` enabling exact `u <-> s` mapping.
struct SegArcLut {
    cum: Vec<f64>,
    approx_len: f64,
}

impl SegArcLut {
    fn build(seg: SpineSeg) -> Self {
        let steps = match seg {
            SpineSeg::Line(_) => 1usize,
            SpineSeg::Cubic(_) => 64usize,
        };
        let mut cum = Vec::with_capacity(steps + 1);
        cum.push(0.0);
        let mut prev = seg.eval(0.0);
        for k in 1..=steps {
            let p = seg.eval(k as f64 / steps as f64);
            cum.push(*cum.last().unwrap() + prev.distance(p));
            prev = p;
        }
        let approx_len = (*cum.last().unwrap()).max(1e-12);
        Self { cum, approx_len }
    }

    fn u_to_frac(&self, u: f64) -> f64 {
        let u = u.clamp(0.0, 1.0);
        let steps = self.cum.len() - 1;
        if steps == 1 {
            return u;
        }
        let scaled = u * steps as f64;
        let idx = (scaled.floor() as usize).min(steps - 1);
        let frac = scaled - idx as f64;
        let s = self.cum[idx] + frac * (self.cum[idx + 1] - self.cum[idx]);
        (s / self.approx_len).clamp(0.0, 1.0)
    }

    fn frac_to_u(&self, frac: f64) -> f64 {
        let frac = frac.clamp(0.0, 1.0);
        let steps = self.cum.len() - 1;
        if steps == 1 {
            return frac;
        }
        let target = frac * self.approx_len;
        let pos = self.cum.partition_point(|&v| v < target);
        if pos == 0 {
            0.0
        } else if pos >= steps {
            1.0
        } else {
            let s0 = self.cum[pos - 1];
            let s1 = self.cum[pos];
            let alpha = if s1 - s0 > 1e-15 {
                (target - s0) / (s1 - s0)
            } else {
                0.0
            };
            ((pos - 1) as f64 + alpha) / steps as f64
        }
    }
}

#[derive(Debug, Clone, Copy)]
struct SideSample {
    u: f64,
    spine_tan: Vec2,
    left: Point,
    right: Point,
    wl: f64,
    wr: f64,
}

#[allow(clippy::too_many_arguments)]
fn sample_segment_sides(
    seg: SpineSeg,
    s_start: f64,
    seg_len: f64,
    total_len: f64,
    profile: &WidthProfile,
    nib_vec: Option<Vec2>,
    tol: f64,
) -> (SampledSide, SampledSide) {
    let lut = SegArcLut::build(seg);
    let eval_at = |u: f64| -> SideSample {
        let p = seg.eval(u);
        let tan = seg.tangent_dir(u);
        let n_left = Vec2::new(-tan.y, tan.x);
        let local_s = lut.u_to_frac(u) * seg_len;
        let t_global = ((s_start + local_s) / total_len).clamp(0.0, 1.0);
        let (dl, dr, wl, wr) = eval_offset_vectors(profile, t_global, n_left, nib_vec);
        SideSample {
            u,
            spine_tan: tan,
            left: p + dl,
            right: p + dr,
            wl,
            wr,
        }
    };

    // Seed base grid + EVERY WidthStop.t knot falling inside this segment (and midpoints between stops).
    let base_n = match seg {
        SpineSeg::Line(_) => {
            if profile.stops().len() <= 2 && nib_vec.is_none() {
                8
            } else {
                16
            }
        }
        SpineSeg::Cubic(_) => ((seg_len / (tol * 15.0).max(0.05)).ceil() as usize).clamp(16, 256),
    };

    let mut init_us: Vec<f64> = Vec::with_capacity(base_n + profile.stops().len() * 2 + 4);
    for k in 0..=base_n {
        init_us.push(k as f64 / base_n as f64);
    }

    let mut knot_us: Vec<f64> = Vec::new();
    for stop in profile.stops() {
        let s_stop = stop.t * total_len;
        if s_stop >= s_start - 1e-12 && s_stop <= s_start + seg_len + 1e-12 {
            let frac = if seg_len > 1e-12 {
                ((s_stop - s_start) / seg_len).clamp(0.0, 1.0)
            } else {
                0.0
            };
            let u = lut.frac_to_u(frac);
            init_us.push(u);
            knot_us.push(u);
        }
    }
    knot_us.sort_by(f64::total_cmp);
    for w in knot_us.windows(2) {
        if w[1] - w[0] > 1e-9 {
            init_us.push(0.5 * (w[0] + w[1]));
        }
    }

    init_us.sort_by(f64::total_cmp);
    let mut us_dedup: Vec<f64> = Vec::with_capacity(init_us.len());
    for u in init_us {
        if us_dedup.last().is_none_or(|&prev| (u - prev).abs() > 1e-9) {
            us_dedup.push(u);
        }
    }
    if us_dedup.last().is_none_or(|&v| v < 1.0) {
        us_dedup.push(1.0);
    }

    // Adaptive midpoint subdivision so curved offsets & high-frequency width stops stay
    // strictly within `0.25 * tol` without any hardcoded 24/72 sample cap.
    let err_thresh = (tol * 0.25).max(1e-5);
    let mut samples: Vec<SideSample> = Vec::with_capacity(us_dedup.len() * 2);
    let first = eval_at(us_dedup[0]);
    samples.push(first);

    const MAX_SAMPLES_PER_SEG: usize = 4096;
    let mut prev_s = first;
    for &u_next in &us_dedup[1..] {
        let next_s = eval_at(u_next);
        subdivide_side_interval(
            prev_s,
            next_s,
            &eval_at,
            err_thresh,
            0,
            MAX_SAMPLES_PER_SEG,
            &mut samples,
        );
        prev_s = next_s;
    }

    // Analyze inversion relative to spine tangent before local trimming.
    let mut left_any_inv = false;
    let mut left_non_inv_steps = 0usize;
    let mut right_any_inv = false;
    let mut right_non_inv_steps = 0usize;

    for w in samples.windows(2) {
        let mid_tan = w[0].spine_tan + w[1].spine_tan;
        let mid_tan = if mid_tan.hypot() > 1e-12 {
            mid_tan.normalize()
        } else {
            w[0].spine_tan
        };
        let dl = w[1].left - w[0].left;
        if dl.hypot() > 1e-7 {
            if dl.dot(mid_tan) < -1e-7 * dl.hypot() {
                left_any_inv = true;
            } else {
                left_non_inv_steps += 1;
            }
        }
        let dr = w[1].right - w[0].right;
        if dr.hypot() > 1e-7 {
            if dr.dot(mid_tan) < -1e-7 * dr.hypot() {
                right_any_inv = true;
            } else {
                right_non_inv_steps += 1;
            }
        }
    }

    let left_pts: Vec<Point> = samples.iter().map(|s| s.left).collect();
    let right_pts: Vec<Point> = samples.iter().map(|s| s.right).collect();

    let left_clean = remove_local_self_intersections(left_pts);
    let right_clean = remove_local_self_intersections(right_pts);

    let l_start_tan = endpoint_tangent(&left_clean, true, seg.tangent_dir(0.0));
    let l_end_tan = endpoint_tangent(&left_clean, false, seg.tangent_dir(1.0));
    let r_start_tan = endpoint_tangent(&right_clean, true, seg.tangent_dir(0.0));
    let r_end_tan = endpoint_tangent(&right_clean, false, seg.tangent_dir(1.0));

    (
        SampledSide {
            pts: left_clean,
            start_tan: l_start_tan,
            end_tan: l_end_tan,
            any_inverted: left_any_inv,
            all_inverted_or_collapsed: left_non_inv_steps == 0,
        },
        SampledSide {
            pts: right_clean,
            start_tan: r_start_tan,
            end_tan: r_end_tan,
            any_inverted: right_any_inv,
            all_inverted_or_collapsed: right_non_inv_steps == 0,
        },
    )
}

#[allow(clippy::too_many_arguments)]
fn subdivide_side_interval<F: Fn(f64) -> SideSample>(
    a: SideSample,
    b: SideSample,
    eval_at: &F,
    err_thresh: f64,
    depth: usize,
    max_samples: usize,
    out: &mut Vec<SideSample>,
) {
    if depth < 10 && out.len() < max_samples && (b.u - a.u) > 1e-6 {
        let um = 0.5 * (a.u + b.u);
        let m = eval_at(um);
        let d_left = point_to_chord_dist(m.left, a.left, b.left);
        let d_right = point_to_chord_dist(m.right, a.right, b.right);
        let d_wl = (m.wl - 0.5 * (a.wl + b.wl)).abs();
        let d_wr = (m.wr - 0.5 * (a.wr + b.wr)).abs();
        let tan_turn = a.spine_tan.dot(b.spine_tan);
        if d_left > err_thresh
            || d_right > err_thresh
            || d_wl > err_thresh
            || d_wr > err_thresh
            || tan_turn < 0.96
        {
            subdivide_side_interval(a, m, eval_at, err_thresh, depth + 1, max_samples, out);
            subdivide_side_interval(m, b, eval_at, err_thresh, depth + 1, max_samples, out);
            return;
        }
    }
    out.push(b);
}

#[inline]
fn point_to_chord_dist(p: Point, a: Point, b: Point) -> f64 {
    let d = b - a;
    let l2 = d.hypot2();
    if l2 < 1e-18 {
        return p.distance(a);
    }
    let t = ((p - a).dot(d) / l2).clamp(0.0, 1.0);
    p.distance(a + d * t)
}

fn endpoint_tangent(pts: &[Point], at_start: bool, fallback: Vec2) -> Vec2 {
    if pts.len() < 2 {
        return fallback;
    }
    if at_start {
        for p in &pts[1..] {
            let d = *p - pts[0];
            if d.hypot() > 1e-8 {
                return d.normalize();
            }
        }
    } else {
        let last = *pts.last().unwrap();
        for p in pts[..pts.len() - 1].iter().rev() {
            let d = last - *p;
            if d.hypot() > 1e-8 {
                return d.normalize();
            }
        }
    }
    fallback
}

/// Remove local swallowtail self-intersections caused by tight inner curvature.
fn remove_local_self_intersections(mut pts: Vec<Point>) -> Vec<Point> {
    if pts.len() < 4 {
        return pts;
    }
    for _pass in 0..8 {
        let mut trimmed = false;
        let mut i = 0;
        while i + 3 < pts.len() {
            let a0 = pts[i];
            let a1 = pts[i + 1];
            let lookahead = if pts.len() <= 256 {
                pts.len() - 1
            } else {
                (i + 128).min(pts.len() - 1)
            };
            let mut hit: Option<(usize, Point)> = None;
            for j in (i + 2)..lookahead {
                if let Some(q) = seg_strict_intersect(a0, a1, pts[j], pts[j + 1]) {
                    hit = Some((j, q));
                }
            }
            if let Some((j, q)) = hit {
                let mut rebuilt = Vec::with_capacity(pts.len() - (j - i - 1));
                rebuilt.extend_from_slice(&pts[..=i]);
                rebuilt.push(q);
                rebuilt.extend_from_slice(&pts[(j + 1)..]);
                pts = rebuilt;
                trimmed = true;
            } else {
                i += 1;
            }
        }
        if !trimmed {
            break;
        }
    }
    // Remove consecutive duplicate points.
    let mut dedup: Vec<Point> = Vec::with_capacity(pts.len());
    for p in pts {
        if dedup.last().is_none_or(|prev| prev.distance(p) > 1e-9) {
            dedup.push(p);
        }
    }
    dedup
}

fn seg_strict_intersect(a0: Point, a1: Point, b0: Point, b1: Point) -> Option<Point> {
    let d1 = a1 - a0;
    let d2 = b1 - b0;
    let cross = d1.cross(d2);
    if cross.abs() < 1e-12 {
        return None;
    }
    let diff = b0 - a0;
    let t = diff.cross(d2) / cross;
    let u = diff.cross(d1) / cross;
    if t > 1e-6 && t < 1.0 - 1e-6 && u > 1e-6 && u < 1.0 - 1e-6 {
        Some(a0 + d1 * t)
    } else {
        None
    }
}

fn outseg_signed_area(seg: &OutSeg) -> f64 {
    match *seg {
        OutSeg::Line(l) => 0.5 * (l.p0.x * l.p1.y - l.p1.x * l.p0.y),
        OutSeg::Cubic(c) => {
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

fn spine_signed_area(segs: &[SpineSeg]) -> f64 {
    segs.iter()
        .map(|s| match *s {
            SpineSeg::Line(l) => outseg_signed_area(&OutSeg::Line(l)),
            SpineSeg::Cubic(c) => outseg_signed_area(&OutSeg::Cubic(c)),
        })
        .sum()
}

fn chain_signed_area(chain: &[OutSeg]) -> f64 {
    if chain.is_empty() {
        return 0.0;
    }
    let mut sum = 0.0;
    let mut cur = chain[0].start();
    let origin = cur;
    for seg in chain {
        if cur.distance(seg.start()) > 1e-9 {
            sum += 0.5 * (cur.x * seg.start().y - seg.start().x * cur.y);
        }
        sum += outseg_signed_area(seg);
        cur = seg.end();
    }
    if cur.distance(origin) > 1e-9 {
        sum += 0.5 * (cur.x * origin.y - origin.x * cur.y);
    }
    sum
}

/// Sample chains into dense polylines and test whether any non-adjacent edges cross.
fn chains_have_self_or_cross_intersections(chains: &[&[OutSeg]]) -> bool {
    let mut poly_segs: Vec<(usize, usize, Point, Point)> = Vec::new();
    for (ci, chain) in chains.iter().enumerate() {
        let mut pts: Vec<Point> = Vec::new();
        for seg in *chain {
            if pts.last().is_none_or(|p| p.distance(seg.start()) > 1e-7) {
                pts.push(seg.start());
            }
            match *seg {
                OutSeg::Line(l) => {
                    if pts.last().is_none_or(|p| p.distance(l.p1) > 1e-7) {
                        pts.push(l.p1);
                    }
                }
                OutSeg::Cubic(c) => {
                    for k in 1..=8 {
                        let p = c.eval(k as f64 / 8.0);
                        if pts.last().is_none_or(|prev| prev.distance(p) > 1e-7) {
                            pts.push(p);
                        }
                    }
                }
            }
        }
        if pts.len() < 2 {
            continue;
        }
        // Close loop if endpoints differ.
        if pts.first().unwrap().distance(*pts.last().unwrap()) > 1e-7 {
            pts.push(pts[0]);
        }
        let m = pts.len() - 1;
        for idx in 0..m {
            poly_segs.push((ci, idx, pts[idx], pts[idx + 1]));
        }
    }

    let total = poly_segs.len();
    if total < 2 {
        return false;
    }
    // Count segments per chain for cyclic adjacency skip.
    let mut chain_counts = vec![0usize; chains.len()];
    for &(ci, _, _, _) in &poly_segs {
        chain_counts[ci] += 1;
    }

    for i in 0..total {
        let (ci, idx_i, a0, a1) = poly_segs[i];
        let ax0 = a0.x.min(a1.x);
        let ax1 = a0.x.max(a1.x);
        let ay0 = a0.y.min(a1.y);
        let ay1 = a0.y.max(a1.y);
        for &(cj, idx_j, b0, b1) in &poly_segs[(i + 1)..] {
            if ci == cj {
                let n = chain_counts[ci];
                let diff = idx_j - idx_i;
                if diff <= 1 || (n > 2 && diff + 1 == n) {
                    continue;
                }
            }
            let bx0 = b0.x.min(b1.x);
            let bx1 = b0.x.max(b1.x);
            let by0 = b0.y.min(b1.y);
            let by1 = b0.y.max(b1.y);
            if ax1 < bx0 || bx1 < ax0 || ay1 < by0 || by1 < ay0 {
                continue;
            }
            if seg_strict_intersect(a0, a1, b0, b1).is_some() {
                return true;
            }
        }
    }
    false
}

/// Test whether any sample on `inner` lies strictly inside the stroke band of a non-adjacent
/// spine segment (detects closed-loop opposite-wall collapse such as `4x4` square with `w=8`).
fn inner_violates_spine_clearance(
    inner: &[OutSeg],
    sp: &Subpath,
    min_half_w: f64,
    tol: f64,
) -> bool {
    if min_half_w <= tol * 2.0 {
        return false;
    }
    let thresh = (min_half_w - tol * 2.0).max(0.0);
    for seg in inner {
        for &t in &[0.25, 0.5, 0.75] {
            let p = match *seg {
                OutSeg::Line(l) => l.eval(t),
                OutSeg::Cubic(c) => c.eval(t),
            };
            let mut min_d = f64::INFINITY;
            for sp_seg in &sp.segs {
                let d = match *sp_seg {
                    SpineSeg::Line(l) => point_to_chord_dist(p, l.p0, l.p1),
                    SpineSeg::Cubic(c) => c.nearest(p, 1e-6).distance_sq.sqrt(),
                };
                if d < min_d {
                    min_d = d;
                }
            }
            if min_d < thresh * 0.85 {
                return true;
            }
        }
    }
    false
}

/// Robust planar-union stroke expansion fallback for tight-curvature bends,
/// collapsed closed holes (`R < w/2`), cusps, hairpins, acute corners, and
/// 180° reversals.
///
/// Builds simple non-inverted per-segment ribbons + corner outer join wedges +
/// open end caps, then unites them with our curve-preserving 2D boolean kernel
/// so the output is strictly simple (zero self-intersections, zero `w = -2` folds,
/// and zero bogus inner holes).
#[allow(clippy::too_many_arguments)]
fn expand_subpath_via_planar_union(
    sp: &Subpath,
    lens: &[f64],
    total_len: f64,
    profile: &WidthProfile,
    options: &StrokeOptions,
    nib_vec: Option<Vec2>,
    tol: f64,
    out: &mut BezPath,
) {
    let m = sp.segs.len();
    let bool_opts = BooleanOptions {
        tol_mm: (tol * 1e-3).clamp(1e-7, 1e-5),
        merge_tol_mm: (tol * 0.5).clamp(1e-4, 5e-3),
        ..BooleanOptions::default()
    };

    let mut pieces: Vec<BezPath> = Vec::with_capacity(m * 3 + 4);

    // Helper: emit a single SpineSeg (subdividing tight-curvature cubics whose
    // offset inverts so no piece contains a canceling swallowtail loop).
    let mut push_segment_pieces =
        |seg: SpineSeg, seg_s_start: f64, seg_len: f64| {
            let (ls, rs) =
                sample_segment_sides(seg, seg_s_start, seg_len, total_len, profile, nib_vec, tol);

            // If this is a tight cubic with inverted offset, split into 4 sub-arcs
            // (each turning <= 45-60 deg) so every sub-ribbon is simple & positive-winding.
            let sub_segs: Vec<(SpineSeg, f64, f64)> = match seg {
                SpineSeg::Cubic(c) if ls.any_inverted || rs.any_inverted => {
                    let lut = SegArcLut::build(seg);
                    let k_splits = 4usize;
                    let mut v = Vec::with_capacity(k_splits);
                    for k in 0..k_splits {
                        let u0 = k as f64 / k_splits as f64;
                        let u1 = (k + 1) as f64 / k_splits as f64;
                        let sub_c = c.subsegment(u0..u1);
                        let sub_s0 = seg_s_start + lut.u_to_frac(u0) * seg_len;
                        let sub_s1 = seg_s_start + lut.u_to_frac(u1) * seg_len;
                        let sub_len = (sub_s1 - sub_s0).max(1e-9);
                        v.push((SpineSeg::Cubic(sub_c), sub_s0, sub_len));
                    }
                    v
                }
                _ => vec![(seg, seg_s_start, seg_len)],
            };

            let empty = BezPath::new();
            for (sub_seg, sub_s0, sub_len) in sub_segs {
                let (sls, srs) = if sub_len == seg_len {
                    (
                        SampledSide {
                            pts: ls.pts.clone(),
                            start_tan: ls.start_tan,
                            end_tan: ls.end_tan,
                            any_inverted: ls.any_inverted,
                            all_inverted_or_collapsed: ls.all_inverted_or_collapsed,
                        },
                        SampledSide {
                            pts: rs.pts.clone(),
                            start_tan: rs.start_tan,
                            end_tan: rs.end_tan,
                            any_inverted: rs.any_inverted,
                            all_inverted_or_collapsed: rs.all_inverted_or_collapsed,
                        },
                    )
                } else {
                    sample_segment_sides(sub_seg, sub_s0, sub_len, total_len, profile, nib_vec, tol)
                };

                let mut l_chain = Vec::new();
                let mut r_chain = Vec::new();
                fit_polyline_to_outsegs(&sls.pts, sls.start_tan, sls.end_tan, tol, &mut l_chain);
                fit_polyline_to_outsegs(&srs.pts, srs.start_tan, srs.end_tan, tol, &mut r_chain);

                let mut ribbon: Vec<OutSeg> = Vec::with_capacity(l_chain.len() + r_chain.len() + 2);
                ribbon.extend(l_chain);
                let l_end = *sls.pts.last().unwrap();
                let r_end = *srs.pts.last().unwrap();
                if l_end.distance(r_end) > 1e-7 {
                    ribbon.push(OutSeg::Line(Line::new(l_end, r_end)));
                }
                for s in r_chain.iter().rev() {
                    ribbon.push(s.reversed());
                }
                let r_start = srs.pts[0];
                let l_start = sls.pts[0];
                if r_start.distance(l_start) > 1e-7 {
                    ribbon.push(OutSeg::Line(Line::new(r_start, l_start)));
                }

                let mut bp = BezPath::new();
                emit_closed_chain(&ribbon, &mut bp);
                if chains_have_self_or_cross_intersections(&[&ribbon]) {
                    if let Ok(cleaned) =
                        boolean_op_with_options(&bp, &empty, BooleanOp::Unite, &bool_opts)
                    {
                        if !cleaned.elements().is_empty() {
                            pieces.push(cleaned);
                        }
                    }
                } else if chain_signed_area(&ribbon).abs() > 1e-10 {
                    pieces.push(bp);
                }
            }
        };

    // Sample un-trimmed endpoint geometry for every segment so joins & caps use exact offsets.
    let mut seg_left_ends: Vec<(Point, Point, Vec2, Vec2)> = Vec::with_capacity(m);
    let mut seg_right_ends: Vec<(Point, Point, Vec2, Vec2)> = Vec::with_capacity(m);
    let mut acc = 0.0;
    for (i, &seg) in sp.segs.iter().enumerate() {
        let (ls, rs) = sample_segment_sides(seg, acc, lens[i], total_len, profile, nib_vec, tol);
        seg_left_ends.push((
            ls.pts[0],
            *ls.pts.last().unwrap(),
            ls.start_tan,
            ls.end_tan,
        ));
        seg_right_ends.push((
            rs.pts[0],
            *rs.pts.last().unwrap(),
            rs.start_tan,
            rs.end_tan,
        ));
        push_segment_pieces(seg, acc, lens[i]);
        acc += lens[i];
    }

    // Add outer join wedges for every corner.
    let join_count = if sp.closed { m } else { m.saturating_sub(1) };
    for j in 0..join_count {
        let next = (j + 1) % m;
        let corner_pt = sp.segs[next].start();
        let t_in = sp.segs[j].tangent_dir(1.0);
        let t_out = sp.segs[next].tangent_dir(0.0);
        let cross = t_in.cross(t_out);
        let dot = t_in.dot(t_out);
        if cross.abs() < 1e-5 && dot > 0.999 {
            continue;
        }
        let (p_from, p_to, join_segs) = if cross > 0.0 {
            let p_from = seg_right_ends[j].1;
            let p_to = seg_right_ends[next].0;
            let js = build_outer_join(
                corner_pt,
                p_from,
                p_to,
                seg_right_ends[j].3,
                seg_right_ends[next].2,
                true,
                options,
            );
            (p_from, p_to, js)
        } else {
            let p_from = seg_left_ends[j].1;
            let p_to = seg_left_ends[next].0;
            let js = build_outer_join(
                corner_pt,
                p_from,
                p_to,
                seg_left_ends[j].3,
                seg_left_ends[next].2,
                false,
                options,
            );
            (p_from, p_to, js)
        };
        if join_segs.is_empty() {
            continue;
        }
        let mut wedge: Vec<OutSeg> = Vec::with_capacity(join_segs.len() + 2);
        if corner_pt.distance(p_from) > 1e-7 {
            wedge.push(OutSeg::Line(Line::new(corner_pt, p_from)));
        }
        wedge.extend(join_segs);
        if p_to.distance(corner_pt) > 1e-7 {
            wedge.push(OutSeg::Line(Line::new(p_to, corner_pt)));
        }
        if chain_signed_area(&wedge).abs() > 1e-10 {
            let mut bp = BezPath::new();
            emit_closed_chain(&wedge, &mut bp);
            pieces.push(bp);
        }
    }

    // Add start/end cap pieces for open subpaths.
    if !sp.closed {
        let l_end = seg_left_ends[m - 1].1;
        let r_end = seg_right_ends[m - 1].1;
        let end_tan = sp.segs[m - 1].tangent_dir(1.0);
        let end_cap = build_cap(l_end, r_end, end_tan, options.cap);
        if end_cap.len() >= 2 || (end_cap.len() == 1 && !matches!(options.cap, StrokeCap::Butt)) {
            let mut cap_loop = end_cap;
            if r_end.distance(l_end) > 1e-7 {
                cap_loop.push(OutSeg::Line(Line::new(r_end, l_end)));
            }
            if chain_signed_area(&cap_loop).abs() > 1e-10 {
                let mut bp = BezPath::new();
                emit_closed_chain(&cap_loop, &mut bp);
                pieces.push(bp);
            }
        }

        let r_start = seg_right_ends[0].0;
        let l_start = seg_left_ends[0].0;
        let start_back_tan = -sp.segs[0].tangent_dir(0.0);
        let start_cap = build_cap(r_start, l_start, start_back_tan, options.cap);
        if start_cap.len() >= 2 || (start_cap.len() == 1 && !matches!(options.cap, StrokeCap::Butt))
        {
            let mut cap_loop = start_cap;
            if l_start.distance(r_start) > 1e-7 {
                cap_loop.push(OutSeg::Line(Line::new(l_start, r_start)));
            }
            if chain_signed_area(&cap_loop).abs() > 1e-10 {
                let mut bp = BezPath::new();
                emit_closed_chain(&cap_loop, &mut bp);
                pieces.push(bp);
            }
        }
    }

    if pieces.is_empty() {
        return;
    }
    let mut acc_path = pieces.remove(0);
    if pieces.is_empty() {
        let empty = BezPath::new();
        if let Ok(cleaned) = boolean_op_with_options(&acc_path, &empty, BooleanOp::Unite, &bool_opts)
        {
            acc_path = cleaned;
        }
    } else {
        for piece in pieces {
            if let Ok(united) =
                boolean_op_with_options(&acc_path, &piece, BooleanOp::Unite, &bool_opts)
            {
                if !united.elements().is_empty() {
                    acc_path = united;
                }
            }
        }
    }

    for el in acc_path.elements() {
        out.push(*el);
    }
}

fn expand_subpath(
    sp: &Subpath,
    profile: &WidthProfile,
    options: &StrokeOptions,
    nib_vec: Option<Vec2>,
    tol: f64,
    out: &mut BezPath,
) {
    let m = sp.segs.len();
    let lens: Vec<f64> = sp.segs.iter().map(|s| s.arclen()).collect();
    let total_len: f64 = lens.iter().sum();
    if total_len < 1e-9 {
        return;
    }

    let mut left_sides = Vec::with_capacity(m);
    let mut right_sides = Vec::with_capacity(m);
    let mut acc = 0.0;
    for (i, &seg) in sp.segs.iter().enumerate() {
        let (ls, rs) = sample_segment_sides(seg, acc, lens[i], total_len, profile, nib_vec, tol);
        left_sides.push(ls);
        right_sides.push(rs);
        acc += lens[i];
    }

    let any_left_inv = left_sides.iter().any(|s| s.any_inverted);
    let any_right_inv = right_sides.iter().any(|s| s.any_inverted);
    let all_left_inv = left_sides.iter().all(|s| s.all_inverted_or_collapsed);
    let all_right_inv = right_sides.iter().all(|s| s.all_inverted_or_collapsed);

    // Pre-compute outer joins BEFORE inner-corner trimming mutates adjacent side endpoints.
    let join_count = if sp.closed { m } else { m.saturating_sub(1) };
    let mut left_joins: Vec<Vec<OutSeg>> = vec![Vec::new(); join_count];
    let mut right_joins: Vec<Vec<OutSeg>> = vec![Vec::new(); join_count];
    let mut inner_trim_tasks: Vec<(bool, usize, usize)> = Vec::new();
    let mut has_sharp_reversal = false;

    for j in 0..join_count {
        let next = (j + 1) % m;
        let corner_pt = sp.segs[next].start();
        let t_in = sp.segs[j].tangent_dir(1.0);
        let t_out = sp.segs[next].tangent_dir(0.0);
        let cross = t_in.cross(t_out);
        let dot = t_in.dot(t_out);

        if dot < -0.5 {
            has_sharp_reversal = true;
        }

        if cross.abs() < 1e-5 && dot > 0.999 {
            let l_end = *left_sides[j].pts.last().unwrap();
            let l_start = left_sides[next].pts[0];
            if l_end.distance(l_start) > 1e-7 {
                left_joins[j].push(OutSeg::Line(Line::new(l_end, l_start)));
            }
            let r_end = *right_sides[j].pts.last().unwrap();
            let r_start = right_sides[next].pts[0];
            if r_end.distance(r_start) > 1e-7 {
                right_joins[j].push(OutSeg::Line(Line::new(r_end, r_start)));
            }
            continue;
        }

        if cross > 0.0 {
            let r_end = *right_sides[j].pts.last().unwrap();
            let r_start = right_sides[next].pts[0];
            right_joins[j] = build_outer_join(
                corner_pt,
                r_end,
                r_start,
                right_sides[j].end_tan,
                right_sides[next].start_tan,
                true,
                options,
            );
            inner_trim_tasks.push((true, j, next));
        } else {
            let l_end = *left_sides[j].pts.last().unwrap();
            let l_start = left_sides[next].pts[0];
            left_joins[j] = build_outer_join(
                corner_pt,
                l_end,
                l_start,
                left_sides[j].end_tan,
                left_sides[next].start_tan,
                false,
                options,
            );
            inner_trim_tasks.push((false, j, next));
        }
    }

    for (trim_left, j, next) in inner_trim_tasks {
        if trim_left {
            let trimmed = trim_inner_corner_pair(&mut left_sides, j, next);
            if !trimmed {
                let l_end = *left_sides[j].pts.last().unwrap();
                let l_start = left_sides[next].pts[0];
                if l_end.distance(l_start) > 1e-7 {
                    left_joins[j].push(OutSeg::Line(Line::new(l_end, l_start)));
                }
            }
        } else {
            let trimmed = trim_inner_corner_pair(&mut right_sides, j, next);
            if !trimmed {
                let r_end = *right_sides[j].pts.last().unwrap();
                let r_start = right_sides[next].pts[0];
                if r_end.distance(r_start) > 1e-7 {
                    right_joins[j].push(OutSeg::Line(Line::new(r_end, r_start)));
                }
            }
        }
    }

    // Fit smooth cubic curves to each side segment and assemble full left/right chains.
    let mut left_chain: Vec<OutSeg> = Vec::new();
    let mut right_chain: Vec<OutSeg> = Vec::new();

    for i in 0..m {
        fit_polyline_to_outsegs(
            &left_sides[i].pts,
            left_sides[i].start_tan,
            left_sides[i].end_tan,
            tol,
            &mut left_chain,
        );
        if i < left_joins.len() {
            left_chain.extend(left_joins[i].iter().cloned());
        }

        fit_polyline_to_outsegs(
            &right_sides[i].pts,
            right_sides[i].start_tan,
            right_sides[i].end_tan,
            tol,
            &mut right_chain,
        );
        if i < right_joins.len() {
            right_chain.extend(right_joins[i].iter().cloned());
        }
    }

    if sp.closed {
        let sp_area = spine_signed_area(&sp.segs);
        let l_area = chain_signed_area(&left_chain);
        let r_area = chain_signed_area(&right_chain);
        let (outer_chain, inner_chain, outer_area, inner_area, outer_inv, inner_inv, all_inner_inv) =
            if sp_area >= 0.0 {
                (
                    &right_chain,
                    &left_chain,
                    r_area,
                    l_area,
                    any_right_inv,
                    any_left_inv,
                    all_left_inv,
                )
            } else {
                (
                    &left_chain,
                    &right_chain,
                    l_area,
                    r_area,
                    any_left_inv,
                    any_right_inv,
                    all_right_inv,
                )
            };

        let min_half_w = profile
            .stops()
            .iter()
            .map(|s| s.left_mm.min(s.right_mm))
            .fold(f64::INFINITY, f64::min)
            * if nib_vec.is_some() {
                NIB_MIN_ASPECT
            } else {
                1.0
            };

        let fast_annulus_ok = sp_area.abs() > 1e-8
            && !outer_inv
            && !inner_inv
            && !has_sharp_reversal
            && inner_area * sp_area > 1e-8
            && outer_area * sp_area > 1e-8
            && outer_area.abs() > inner_area.abs()
            && !chains_have_self_or_cross_intersections(&[outer_chain, inner_chain])
            && !inner_violates_spine_clearance(inner_chain, sp, min_half_w, tol);

        if fast_annulus_ok {
            // Emit outer contour CCW and inner hole CW so both NonZero and EvenOdd agree.
            if outer_area >= 0.0 {
                emit_closed_chain(outer_chain, out);
                let inner_cw: Vec<OutSeg> = inner_chain.iter().rev().map(OutSeg::reversed).collect();
                emit_closed_chain(&inner_cw, out);
            } else {
                let outer_ccw: Vec<OutSeg> =
                    outer_chain.iter().rev().map(OutSeg::reversed).collect();
                emit_closed_chain(&outer_ccw, out);
                emit_closed_chain(inner_chain, out);
            }
            return;
        }

        // Pure collapsed hole (e.g., closed circle with R <= w/2): entire inner offset is
        // inverted or collapsed to zero while the outer contour is strictly simple.
        let collapsed_solid_ok = sp_area.abs() > 1e-8
            && !outer_inv
            && (all_inner_inv || inner_area.abs() < 1e-8)
            && !chains_have_self_or_cross_intersections(&[outer_chain]);
        if collapsed_solid_ok {
            if outer_area >= 0.0 {
                emit_closed_chain(outer_chain, out);
            } else {
                let outer_ccw: Vec<OutSeg> =
                    outer_chain.iter().rev().map(OutSeg::reversed).collect();
                emit_closed_chain(&outer_ccw, out);
            }
            return;
        }

        // Complex self-intersecting / partially collapsed closed stroke (e.g. Square 4x4 w=8):
        expand_subpath_via_planar_union(sp, &lens, total_len, profile, options, nib_vec, tol, out);
    } else {
        // Open path: left forward -> end cap -> right reversed -> start cap.
        let mut contour: Vec<OutSeg> = Vec::with_capacity(left_chain.len() + right_chain.len() + 8);
        contour.extend(left_chain);

        let l_end = *left_sides[m - 1].pts.last().unwrap();
        let r_end = *right_sides[m - 1].pts.last().unwrap();
        let end_tan = sp.segs[m - 1].tangent_dir(1.0);
        contour.extend(build_cap(l_end, r_end, end_tan, options.cap));

        for seg in right_chain.iter().rev() {
            contour.push(seg.reversed());
        }

        let r_start = right_sides[0].pts[0];
        let l_start = left_sides[0].pts[0];
        let start_back_tan = -sp.segs[0].tangent_dir(0.0);
        contour.extend(build_cap(r_start, l_start, start_back_tan, options.cap));

        let open_clean = !any_left_inv
            && !any_right_inv
            && !has_sharp_reversal
            && !chains_have_self_or_cross_intersections(&[&contour]);
        if open_clean {
            emit_closed_chain(&contour, out);
        } else {
            expand_subpath_via_planar_union(
                sp, &lens, total_len, profile, options, nib_vec, tol, out,
            );
        }
    }
}

fn trim_inner_corner_pair(sides: &mut [SampledSide], j: usize, next: usize) -> bool {
    if j == next {
        return false;
    }
    if j < next {
        let (left, right) = sides.split_at_mut(next);
        trim_inner_corner(&mut left[j].pts, &mut right[0].pts)
    } else {
        let (left, right) = sides.split_at_mut(j);
        trim_inner_corner(&mut right[0].pts, &mut left[next].pts)
    }
}

/// If the tail of `prev` crosses the head of `next` on the inner side of a
/// corner, trim both polylines cleanly at their intersection point.
fn trim_inner_corner(prev: &mut Vec<Point>, next: &mut Vec<Point>) -> bool {
    if prev.len() < 2 || next.len() < 2 {
        return false;
    }
    let prev_look = prev.len().saturating_sub(1).min(64);
    let next_look = (next.len() - 1).min(64);

    for i_off in 0..prev_look {
        let i = prev.len() - 2 - i_off;
        for j in 0..next_look {
            if let Some(q) = seg_strict_intersect(prev[i], prev[i + 1], next[j], next[j + 1]) {
                prev.truncate(i + 1);
                prev.push(q);
                let tail: Vec<Point> = std::iter::once(q)
                    .chain(next[(j + 1)..].iter().copied())
                    .collect();
                *next = tail;
                return true;
            }
        }
    }
    false
}

fn build_outer_join(
    center: Point,
    p_from: Point,
    p_to: Point,
    t_in: Vec2,
    t_out: Vec2,
    ccw_arc: bool,
    options: &StrokeOptions,
) -> Vec<OutSeg> {
    if p_from.distance(p_to) < 1e-7 {
        return Vec::new();
    }
    match options.join {
        StrokeJoin::Bevel => vec![OutSeg::Line(Line::new(p_from, p_to))],
        StrokeJoin::Miter => {
            // Intersect ray (p_from, +t_in) with ray (p_to, -t_out).
            let cross = t_in.cross(-t_out);
            if cross.abs() > 1e-9 {
                let diff = p_to - p_from;
                let s1 = diff.cross(-t_out) / cross;
                let s2 = diff.cross(t_in) / cross;
                if s1 >= 0.0 && s2 >= 0.0 {
                    let apex = p_from + t_in * s1;
                    let r = 0.5 * (p_from.distance(center) + p_to.distance(center));
                    if r > 1e-9 && apex.distance(center) <= options.miter_limit * r {
                        return vec![
                            OutSeg::Line(Line::new(p_from, apex)),
                            OutSeg::Line(Line::new(apex, p_to)),
                        ];
                    }
                }
            }
            vec![OutSeg::Line(Line::new(p_from, p_to))]
        }
        StrokeJoin::Round => build_circular_arc(center, p_from, p_to, ccw_arc),
    }
}

fn build_cap(p_from: Point, p_to: Point, out_dir: Vec2, cap: StrokeCap) -> Vec<OutSeg> {
    let d = p_from.distance(p_to);
    if d < 1e-7 {
        return Vec::new();
    }
    let dir = if out_dir.hypot() > 1e-12 {
        out_dir.normalize()
    } else {
        Vec2::new(1.0, 0.0)
    };
    match cap {
        StrokeCap::Butt => vec![OutSeg::Line(Line::new(p_from, p_to))],
        StrokeCap::Square => {
            let ext = 0.5 * d;
            let a = p_from + dir * ext;
            let b = p_to + dir * ext;
            vec![
                OutSeg::Line(Line::new(p_from, a)),
                OutSeg::Line(Line::new(a, b)),
                OutSeg::Line(Line::new(b, p_to)),
            ]
        }
        StrokeCap::Round => {
            let mid = p_from.midpoint(p_to);
            let r = 0.5 * d;
            let apex = mid + dir * r;
            // Two exact 90° cubic Bézier arcs forming a semicircle through `apex`.
            let k = (4.0 / 3.0) * (std::f64::consts::FRAC_PI_4 * 0.5).tan();
            let v_from = (p_from - mid).normalize();
            let v_to = (p_to - mid).normalize();
            let c1 = CubicBez::new(p_from, p_from + dir * (r * k), apex + v_from * (r * k), apex);
            let c2 = CubicBez::new(apex, apex + v_to * (r * k), p_to + dir * (r * k), p_to);
            vec![OutSeg::Cubic(c1), OutSeg::Cubic(c2)]
        }
    }
}

/// Emit 1 or 2 cubic Bézier arc pieces around `center` from `p_from` to `p_to`.
///
/// Guards against near-collinear sign flips wrapping into full 360° loops and
/// uses exact Archimedean-spiral tangent vectors when `r0 != r1`.
fn build_circular_arc(center: Point, p_from: Point, p_to: Point, ccw: bool) -> Vec<OutSeg> {
    let v0 = p_from - center;
    let v1 = p_to - center;
    let r0 = v0.hypot();
    let r1 = v1.hypot();
    if r0 < 1e-9 || r1 < 1e-9 {
        return vec![OutSeg::Line(Line::new(p_from, p_to))];
    }
    let a0 = v0.y.atan2(v0.x);
    let a1 = v1.y.atan2(v1.x);
    let sweep = if ccw {
        let raw = (a1 - a0).rem_euclid(TAU);
        if raw < 1e-5 || raw > PI + 0.15 {
            return vec![OutSeg::Line(Line::new(p_from, p_to))];
        }
        raw
    } else {
        let raw = (a0 - a1).rem_euclid(TAU);
        if raw < 1e-5 || raw > PI + 0.15 {
            return vec![OutSeg::Line(Line::new(p_from, p_to))];
        }
        -raw
    };

    let pieces = (sweep.abs() / FRAC_PI_2).ceil().max(1.0) as usize;
    let step = sweep / pieces as f64;
    let k = (4.0 / 3.0) * (step.abs() * 0.25).tan();
    let is_spiral = (r1 - r0).abs() > 1e-6 * r0.max(r1);
    let dr_dth = (r1 - r0) / sweep;

    let mut out = Vec::with_capacity(pieces);
    for idx in 0..pieces {
        let f0 = idx as f64 / pieces as f64;
        let f1 = (idx + 1) as f64 / pieces as f64;
        let th0 = a0 + idx as f64 * step;
        let th1 = a0 + (idx + 1) as f64 * step;
        let rad0 = r0 + f0 * (r1 - r0);
        let rad1 = r0 + f1 * (r1 - r0);

        let e_r0 = Vec2::new(th0.cos(), th0.sin());
        let e_r1 = Vec2::new(th1.cos(), th1.sin());
        let e_t0 = Vec2::new(-th0.sin(), th0.cos());
        let e_t1 = Vec2::new(-th1.sin(), th1.cos());

        let q0 = if idx == 0 {
            p_from
        } else {
            center + e_r0 * rad0
        };
        let q3 = if idx + 1 == pieces {
            p_to
        } else {
            center + e_r1 * rad1
        };

        let (q1, q2) = if is_spiral {
            // Exact Archimedean spiral derivative dP/dth = r'(th)*e_r + r(th)*e_theta.
            let d0 = e_r0 * dr_dth + e_t0 * rad0;
            let d1 = e_r1 * dr_dth + e_t1 * rad1;
            (q0 + d0 * (step / 3.0), q3 - d1 * (step / 3.0))
        } else {
            let sign = step.signum();
            (q0 + e_t0 * (sign * rad0 * k), q3 - e_t1 * (sign * rad1 * k))
        };
        out.push(OutSeg::Cubic(CubicBez::new(q0, q1, q2, q3)));
    }
    out
}

/// Schneider's least-squares cubic Bézier fitter preserving exact endpoints,
/// tangents, and sharp width-stop kinks (e.g. zero-width pinches).
fn fit_polyline_to_outsegs(
    pts: &[Point],
    t_start: Vec2,
    t_end: Vec2,
    tol: f64,
    out: &mut Vec<OutSeg>,
) {
    if pts.len() < 2 {
        return;
    }
    // Split at sharp corners (e.g. zero-width pinch knots) so cubic fitting never rounds them off.
    let mut corner_indices: Vec<usize> = vec![0];
    for i in 1..(pts.len() - 1) {
        let v_prev = pts[i] - pts[i - 1];
        let v_next = pts[i + 1] - pts[i];
        let lp = v_prev.hypot();
        let ln = v_next.hypot();
        if lp > 1e-9 && ln > 1e-9 {
            let dot = (v_prev / lp).dot(v_next / ln);
            if dot < 0.985 {
                corner_indices.push(i);
            }
        }
    }
    corner_indices.push(pts.len() - 1);

    for (ci, w) in corner_indices.windows(2).enumerate() {
        let sub = &pts[w[0]..=w[1]];
        let sub_t_start = if ci == 0 {
            t_start
        } else {
            endpoint_tangent(sub, true, t_start)
        };
        let sub_t_end = if ci + 1 == corner_indices.len() - 1 {
            t_end
        } else {
            endpoint_tangent(sub, false, t_end)
        };
        fit_recursive(sub, sub_t_start, sub_t_end, tol, 0, out);
    }
}

fn fit_recursive(
    pts: &[Point],
    t_start: Vec2,
    t_end: Vec2,
    tol: f64,
    depth: usize,
    out: &mut Vec<OutSeg>,
) {
    let n = pts.len();
    if n < 2 {
        return;
    }
    let p0 = pts[0];
    let p3 = pts[n - 1];
    if n == 2 {
        if p0.distance(p3) > 1e-9 {
            out.push(OutSeg::Line(Line::new(p0, p3)));
        }
        return;
    }

    // Check straight-line approximation first.
    let chord = p3 - p0;
    let chord_len = chord.hypot();
    if chord_len > 1e-9 {
        let mut max_line_err = 0.0_f64;
        for &p in &pts[1..(n - 1)] {
            let proj = (p - p0).dot(chord) / (chord_len * chord_len);
            let clamped = proj.clamp(0.0, 1.0);
            let d = p.distance(p0 + chord * clamped);
            if d > max_line_err {
                max_line_err = d;
            }
        }
        if max_line_err <= tol * 0.5 {
            out.push(OutSeg::Line(Line::new(p0, p3)));
            return;
        }
    }

    // Chord-length parameterization.
    let mut us = Vec::with_capacity(n);
    us.push(0.0);
    let mut total = 0.0;
    for w in pts.windows(2) {
        total += w[0].distance(w[1]);
        us.push(total);
    }
    if total < 1e-10 {
        return;
    }
    for u in &mut us {
        *u /= total;
    }

    if let Some(mut cb) = fit_single_cubic_ls(p0, p3, t_start, t_end, pts, &us) {
        let (mut max_err, mut split_idx) = max_cubic_fit_error(cb, pts);
        if max_err <= tol {
            out.push(OutSeg::Cubic(cb));
            return;
        }
        // Up to 2 re-parameterization iterations when close to tolerance.
        if max_err <= tol * 4.0 {
            for _ in 0..2 {
                for (k, &p) in pts.iter().enumerate() {
                    if k > 0 && k + 1 < n {
                        us[k] = cb.nearest(p, 1e-7).t;
                    }
                }
                if let Some(refined) = fit_single_cubic_ls(p0, p3, t_start, t_end, pts, &us) {
                    let (err2, split2) = max_cubic_fit_error(refined, pts);
                    if err2 < max_err {
                        cb = refined;
                        max_err = err2;
                        split_idx = split2;
                    }
                    if max_err <= tol {
                        out.push(OutSeg::Cubic(cb));
                        return;
                    }
                }
            }
        }

        if depth < 16 && n >= 4 {
            let split = split_idx.clamp(1, n - 2);
            let mid_v = pts[split + 1] - pts[split - 1];
            let mid_tan = if mid_v.hypot() > 1e-12 {
                mid_v.normalize()
            } else {
                t_start
            };
            fit_recursive(&pts[..=split], t_start, mid_tan, tol, depth + 1, out);
            fit_recursive(&pts[split..], mid_tan, t_end, tol, depth + 1, out);
            return;
        }
    }

    // Fallback when curve is degenerate or max depth reached: split or emit short lines.
    if depth < 16 && n >= 4 {
        let split = n / 2;
        let mid_v = pts[split + 1] - pts[split - 1];
        let mid_tan = if mid_v.hypot() > 1e-12 {
            mid_v.normalize()
        } else {
            t_start
        };
        fit_recursive(&pts[..=split], t_start, mid_tan, tol, depth + 1, out);
        fit_recursive(&pts[split..], mid_tan, t_end, tol, depth + 1, out);
    } else {
        for w in pts.windows(2) {
            if w[0].distance(w[1]) > 1e-9 {
                out.push(OutSeg::Line(Line::new(w[0], w[1])));
            }
        }
    }
}

fn max_cubic_fit_error(cb: CubicBez, pts: &[Point]) -> (f64, usize) {
    let mut worst = 0.0_f64;
    let mut worst_idx = pts.len() / 2;
    for (idx, &p) in pts.iter().enumerate() {
        let d = cb.nearest(p, 1e-7).distance_sq.sqrt();
        if d > worst {
            worst = d;
            worst_idx = idx;
        }
    }
    (worst, worst_idx)
}

fn emit_closed_chain(chain: &[OutSeg], out: &mut BezPath) {
    if chain.is_empty() {
        return;
    }
    out.move_to(chain[0].start());
    let mut cur = chain[0].start();
    for seg in chain {
        if cur.distance(seg.start()) > 1e-6 {
            out.line_to(seg.start());
        }
        match *seg {
            OutSeg::Line(l) => out.line_to(l.p1),
            OutSeg::Cubic(c) => out.curve_to(c.p1, c.p2, c.p3),
        }
        cur = seg.end();
    }
    out.close_path();
}
