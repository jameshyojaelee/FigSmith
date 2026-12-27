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

use std::f64::consts::FRAC_PI_2;

use kurbo::{
    BezPath, CubicBez, Line, ParamCurve, ParamCurveArclen, ParamCurveDeriv, ParamCurveNearest,
    PathEl, Point, Vec2,
};
use serde::{Deserialize, Serialize};

use crate::boolean::fit_single_cubic_ls;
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
    /// Optional fixed calligraphic nib angle in degrees.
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

fn extract_subpaths(path: &BezPath) -> Vec<Subpath> {
    let mut subpaths = Vec::new();
    let mut cur_segs: Vec<SpineSeg> = Vec::new();
    let mut start_pt: Option<Point> = None;
    let mut cur_pt: Option<Point> = None;

    let push_cubic_split_cusps = |segs: &mut Vec<SpineSeg>, c: CubicBez| {
        // Split at near-cusps where |c'(t)| reaches a minimum near 0.
        let dc = c.deriv();
        let mut split_ts: Vec<f64> = Vec::new();
        let samples = 32usize;
        let mut prev_speed = dc.eval(0.0).to_vec2().hypot();
        let mut prev_t = 0.0;
        let mut min_t = None;
        let mut min_speed = f64::INFINITY;
        for k in 1..samples {
            let t = k as f64 / samples as f64;
            let spd = dc.eval(t).to_vec2().hypot();
            if spd < 1e-3 && spd < min_speed {
                min_speed = spd;
                min_t = Some(t);
            } else if let Some(mt) = min_t {
                if spd > prev_speed * 2.0 {
                    split_ts.push(mt);
                    min_t = None;
                    min_speed = f64::INFINITY;
                }
            }
            prev_speed = spd;
            prev_t = t;
        }
        let _ = prev_t;
        if let Some(mt) = min_t {
            split_ts.push(mt);
        }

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
}

fn eval_effective_widths(
    profile: &WidthProfile,
    t_global: f64,
    n_left: Vec2,
    nib_vec: Option<Vec2>,
) -> (f64, f64) {
    let (wl, wr) = profile.eval(t_global);
    if let Some(nib) = nib_vec {
        let proj = nib.dot(n_left);
        let factor = (proj * proj + NIB_MIN_ASPECT * NIB_MIN_ASPECT).sqrt();
        (wl * factor, wr * factor)
    } else {
        (wl, wr)
    }
}

fn sample_segment_sides(
    seg: SpineSeg,
    s_start: f64,
    seg_len: f64,
    total_len: f64,
    profile: &WidthProfile,
    nib_vec: Option<Vec2>,
    tol: f64,
) -> (SampledSide, SampledSide) {
    // Choose sample density proportional to curvature, profile complexity, and length.
    let base_n = match seg {
        SpineSeg::Line(_) => {
            if profile.stops().len() <= 2 && nib_vec.is_none() {
                8
            } else {
                24
            }
        }
        SpineSeg::Cubic(_) => {
            let density = ((seg_len / (tol * 20.0).max(0.05)).ceil() as usize).clamp(16, 72);
            density.max(24)
        }
    };

    // Build accurate local arc-length table for cubics so `t_global` is uniform in arc length.
    let mut local_cum = Vec::with_capacity(base_n + 1);
    let mut spine_pts = Vec::with_capacity(base_n + 1);
    local_cum.push(0.0_f64);
    let p0 = seg.eval(0.0);
    spine_pts.push(p0);
    let mut prev = p0;
    for k in 1..=base_n {
        let u = k as f64 / base_n as f64;
        let p = seg.eval(u);
        let step = prev.distance(p);
        local_cum.push(*local_cum.last().unwrap() + step);
        spine_pts.push(p);
        prev = p;
    }
    let approx_len = (*local_cum.last().unwrap()).max(1e-12);

    let mut left_pts = Vec::with_capacity(base_n + 1);
    let mut right_pts = Vec::with_capacity(base_n + 1);

    for k in 0..=base_n {
        let u = k as f64 / base_n as f64;
        let p = spine_pts[k];
        let tan = seg.tangent_dir(u);
        let n_left = Vec2::new(-tan.y, tan.x);
        let local_s = (local_cum[k] / approx_len) * seg_len;
        let t_global = ((s_start + local_s) / total_len).clamp(0.0, 1.0);
        let (wl, wr) = eval_effective_widths(profile, t_global, n_left, nib_vec);
        left_pts.push(p + n_left * wl);
        right_pts.push(p - n_left * wr);
    }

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
        },
        SampledSide {
            pts: right_clean,
            start_tan: r_start_tan,
            end_tan: r_end_tan,
        },
    )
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
            let lookahead = (i + 24).min(pts.len() - 1);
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

    // Trim inner-side corner overlaps before fitting curves.
    let join_count = if sp.closed { m } else { m.saturating_sub(1) };
    let mut left_joins: Vec<Vec<OutSeg>> = vec![Vec::new(); join_count];
    let mut right_joins: Vec<Vec<OutSeg>> = vec![Vec::new(); join_count];

    for j in 0..join_count {
        let next = (j + 1) % m;
        let corner_pt = sp.segs[next].start();
        let t_in = sp.segs[j].tangent_dir(1.0);
        let t_out = sp.segs[next].tangent_dir(0.0);
        let cross = t_in.cross(t_out);
        let dot = t_in.dot(t_out);

        if cross.abs() < 1e-5 && dot > 0.999 {
            // Smooth G1 continuation: connect directly if endpoints differ slightly.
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
            // Turning left: right side is outer, left side is inner.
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
            let trimmed = trim_inner_corner_pair(&mut left_sides, j, next);
            if !trimmed {
                let l_end = *left_sides[j].pts.last().unwrap();
                let l_start = left_sides[next].pts[0];
                if l_end.distance(l_start) > 1e-7 {
                    left_joins[j].push(OutSeg::Line(Line::new(l_end, l_start)));
                }
            }
        } else {
            // Turning right: left side is outer, right side is inner.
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
        // Emit two oppositely-wound closed contours (outer left CCW + inner right CW).
        emit_closed_chain(&left_chain, out);
        let right_rev: Vec<OutSeg> = right_chain.iter().rev().map(OutSeg::reversed).collect();
        emit_closed_chain(&right_rev, out);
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

        emit_closed_chain(&contour, out);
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
    let prev_look = prev.len().saturating_sub(1).min(8);
    let next_look = (next.len() - 1).min(8);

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
    let mut sweep = a1 - a0;
    if ccw {
        while sweep <= 0.0 {
            sweep += std::f64::consts::TAU;
        }
    } else {
        while sweep >= 0.0 {
            sweep -= std::f64::consts::TAU;
        }
    }
    if sweep.abs() < 1e-5 {
        return vec![OutSeg::Line(Line::new(p_from, p_to))];
    }

    let pieces = (sweep.abs() / FRAC_PI_2).ceil().max(1.0) as usize;
    let step = sweep / pieces as f64;
    let k = (4.0 / 3.0) * (step.abs() * 0.25).tan();

    let mut out = Vec::with_capacity(pieces);
    for idx in 0..pieces {
        let f0 = idx as f64 / pieces as f64;
        let f1 = (idx + 1) as f64 / pieces as f64;
        let th0 = a0 + idx as f64 * step;
        let th1 = a0 + (idx + 1) as f64 * step;
        let rad0 = r0 + f0 * (r1 - r0);
        let rad1 = r0 + f1 * (r1 - r0);

        let q0 = if idx == 0 {
            p_from
        } else {
            center + Vec2::new(th0.cos(), th0.sin()) * rad0
        };
        let q3 = if idx + 1 == pieces {
            p_to
        } else {
            center + Vec2::new(th1.cos(), th1.sin()) * rad1
        };

        let sign = step.signum();
        let t0 = Vec2::new(-th0.sin(), th0.cos()) * sign;
        let t1 = Vec2::new(-th1.sin(), th1.cos()) * sign;

        let q1 = q0 + t0 * (rad0 * k);
        let q2 = q3 - t1 * (rad1 * k);
        out.push(OutSeg::Cubic(CubicBez::new(q0, q1, q2, q3)));
    }
    out
}

/// Schneider's least-squares cubic Bézier fitter preserving exact endpoints and tangents.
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
    fit_recursive(pts, t_start, t_end, tol, 0, out);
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

        if depth < 12 && n >= 4 {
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
    if depth < 12 && n >= 4 {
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
