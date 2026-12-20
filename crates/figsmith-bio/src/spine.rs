//! Arc-length parameterized cubic Bezier spines (open curves or closed loops).
//!
//! All kurbo usage for the procedural engines is funneled through this module:
//! `CubicBez::eval`, `deriv` (speed/curvature), and `ParamCurveNearest`.
//! Arc length is tabulated with 3-point Gauss-Legendre quadrature over
//! `KNOTS_PER_SEG` sub-intervals per cubic, giving sub-1e-4 px accuracy for
//! typical figure-scale curves.

use kurbo::{CubicBez, ParamCurve, ParamCurveDeriv, ParamCurveNearest, Point, Vec2};

use crate::{BioGeometryError, BioResult};

const KNOTS_PER_SEG: usize = 48;
/// Circle-to-cubic handle constant `4/3 * tan(pi/8)`.
pub const KAPPA_CIRCLE: f64 = 0.552_284_749_830_793_4;

/// Local differential frame of a spine at arc length `s`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct SpineFrame {
    pub s: f64,
    pub pos: Point,
    /// Unit tangent.
    pub tangent: Vec2,
    /// Unit left normal `(-T_y, T_x)`.
    pub normal: Vec2,
    /// Signed curvature; `> 0` when the curve turns toward `normal`.
    pub curvature: f64,
}

impl SpineFrame {
    /// Tangent angle in radians (`atan2(T_y, T_x)`).
    pub fn angle(&self) -> f64 {
        self.tangent.y.atan2(self.tangent.x)
    }
}

/// A chain of cubic Beziers with a precomputed arc-length table.
#[derive(Debug, Clone)]
pub struct Spine {
    segs: Vec<CubicBez>,
    closed: bool,
    /// Cumulative arc length at each knot; knot `i*K + j` is segment `i`, `t = j/K`.
    knots_s: Vec<f64>,
    length: f64,
}

fn gl3(c: &CubicBez, t0: f64, t1: f64) -> f64 {
    let d = c.deriv();
    let h = 0.5 * (t1 - t0);
    let m = 0.5 * (t1 + t0);
    let x = (3.0f64 / 5.0).sqrt();
    let f = |t: f64| d.eval(t).to_vec2().hypot();
    h * (5.0 / 9.0 * f(m - h * x) + 8.0 / 9.0 * f(m) + 5.0 / 9.0 * f(m + h * x))
}

fn finite_pt(p: Point) -> bool {
    p.x.is_finite() && p.y.is_finite()
}

impl Spine {
    fn build(segs: Vec<CubicBez>, closed: bool) -> BioResult<Spine> {
        if segs.is_empty() {
            return Err(BioGeometryError::DegenerateSpine("no segments".into()));
        }
        for c in &segs {
            for p in [c.p0, c.p1, c.p2, c.p3] {
                if !finite_pt(p) {
                    return Err(BioGeometryError::NonFinite("spine control point".into()));
                }
            }
        }
        let mut knots_s = Vec::with_capacity(segs.len() * KNOTS_PER_SEG + 1);
        let mut acc = 0.0;
        knots_s.push(0.0);
        for c in &segs {
            for j in 0..KNOTS_PER_SEG {
                let t0 = j as f64 / KNOTS_PER_SEG as f64;
                let t1 = (j + 1) as f64 / KNOTS_PER_SEG as f64;
                acc += gl3(c, t0, t1);
                knots_s.push(acc);
            }
        }
        if !(acc.is_finite() && acc > 1e-6) {
            return Err(BioGeometryError::DegenerateSpine(format!(
                "zero or non-finite length {acc}"
            )));
        }
        Ok(Spine {
            segs,
            closed,
            knots_s,
            length: acc,
        })
    }

    /// Open spine from a chain of cubics (end of each should meet the next start).
    pub fn open(segs: Vec<CubicBez>) -> BioResult<Spine> {
        Spine::build(segs, false)
    }

    /// Closed loop; a straight closing cubic is appended if the chain is not closed.
    pub fn closed(mut segs: Vec<CubicBez>) -> BioResult<Spine> {
        if let (Some(first), Some(last)) = (segs.first().copied(), segs.last().copied()) {
            if (last.p3 - first.p0).hypot() > 1e-6 {
                let a = last.p3;
                let b = first.p0;
                segs.push(CubicBez::new(
                    a,
                    a.lerp(b, 1.0 / 3.0),
                    a.lerp(b, 2.0 / 3.0),
                    b,
                ));
            }
        }
        Spine::build(segs, true)
    }

    /// Straight line spine.
    pub fn line(a: Point, b: Point) -> BioResult<Spine> {
        Spine::open(vec![CubicBez::new(
            a,
            a.lerp(b, 1.0 / 3.0),
            a.lerp(b, 2.0 / 3.0),
            b,
        )])
    }

    /// Circle of radius `r` as 4 cubic quarter-arcs. `ccw = true` runs with
    /// increasing math angle (in SVG's y-down space this appears clockwise).
    pub fn circle(center: Point, r: f64, ccw: bool) -> BioResult<Spine> {
        if !(r.is_finite() && r > 0.0) {
            return Err(BioGeometryError::InvalidParameter(
                "circle radius must be > 0".into(),
            ));
        }
        let mut segs = Vec::with_capacity(4);
        let sgn = if ccw { 1.0 } else { -1.0 };
        for q in 0..4 {
            let a0 = sgn * q as f64 * std::f64::consts::FRAC_PI_2;
            let a1 = sgn * (q + 1) as f64 * std::f64::consts::FRAC_PI_2;
            let p0 = center + Vec2::new(a0.cos(), a0.sin()) * r;
            let p3 = center + Vec2::new(a1.cos(), a1.sin()) * r;
            let t0 = Vec2::new(-a0.sin(), a0.cos()) * (sgn * r * KAPPA_CIRCLE);
            let t1 = Vec2::new(-a1.sin(), a1.cos()) * (sgn * r * KAPPA_CIRCLE);
            segs.push(CubicBez::new(p0, p0 + t0, p3 - t1, p3));
        }
        Spine::closed(segs)
    }

    /// Smooth spine through points (uniform Catmull-Rom -> cubic Bezier).
    pub fn through_points(pts: &[Point], closed: bool) -> BioResult<Spine> {
        let n = pts.len();
        if n < 2 {
            return Err(BioGeometryError::DegenerateSpine("need >= 2 points".into()));
        }
        let get = |i: isize| -> Point {
            if closed {
                pts[i.rem_euclid(n as isize) as usize]
            } else {
                pts[i.clamp(0, n as isize - 1) as usize]
            }
        };
        let count = if closed { n } else { n - 1 };
        let mut segs = Vec::with_capacity(count);
        for i in 0..count as isize {
            let (p0, p1, p2, p3) = (get(i - 1), get(i), get(i + 1), get(i + 2));
            segs.push(CubicBez::new(
                p1,
                p1 + (p2 - p0) / 6.0,
                p2 - (p3 - p1) / 6.0,
                p2,
            ));
        }
        if closed {
            Spine::build(segs, true)
        } else {
            Spine::open(segs)
        }
    }

    pub fn length(&self) -> f64 {
        self.length
    }
    pub fn is_closed(&self) -> bool {
        self.closed
    }
    pub fn segments(&self) -> &[CubicBez] {
        &self.segs
    }

    /// Normalize `s` into the valid domain (wrap for loops, clamp for open).
    pub fn wrap_s(&self, s: f64) -> f64 {
        if !s.is_finite() {
            return 0.0;
        }
        if self.closed {
            let w = s.rem_euclid(self.length);
            if w >= self.length {
                0.0
            } else {
                w
            }
        } else {
            s.clamp(0.0, self.length)
        }
    }

    /// Map arc length to `(segment index, t)`.
    pub fn param_at(&self, s: f64) -> (usize, f64) {
        let s = self.wrap_s(s);
        let ks = &self.knots_s;
        // first knot index with knots_s[idx] >= s
        let idx = ks.partition_point(|&v| v < s);
        let (i0, i1) = if idx == 0 {
            (0, 1)
        } else {
            (idx - 1, idx.min(ks.len() - 1))
        };
        let span = ks[i1] - ks[i0];
        let f = if span > 1e-15 {
            ((s - ks[i0]) / span).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let g = (i0 as f64 + f) / KNOTS_PER_SEG as f64;
        let seg = (g.floor() as usize).min(self.segs.len() - 1);
        let mut t = (g - seg as f64).clamp(0.0, 1.0);
        // Newton refinement of the linear guess (speed varies inside a knot interval)
        // the solution is bracketed by knots i0 and i1, i.e. local t in [lo, hi]
        let j_local = (i0 as isize - (seg * KNOTS_PER_SEG) as isize).max(0) as f64;
        let lo = (j_local / KNOTS_PER_SEG as f64).min(1.0);
        let hi = ((j_local + 1.0) / KNOTS_PER_SEG as f64).min(1.0);
        let d1 = self.segs[seg].deriv();
        for _ in 0..3 {
            let err = self.s_of(seg, t) - s;
            if err.abs() < 1e-9 {
                break;
            }
            let speed = d1.eval(t).to_vec2().hypot();
            if speed < 1e-9 {
                break;
            }
            t = (t - err / speed).clamp(lo, hi);
        }
        (seg, t.clamp(0.0, 1.0))
    }

    /// Arc length at `(segment, t)`.
    pub fn s_of(&self, seg: usize, t: f64) -> f64 {
        let seg = seg.min(self.segs.len() - 1);
        let t = t.clamp(0.0, 1.0);
        let x = t * KNOTS_PER_SEG as f64;
        let j = (x.floor() as usize).min(KNOTS_PER_SEG - 1);
        let base = seg * KNOTS_PER_SEG + j;
        let t0 = j as f64 / KNOTS_PER_SEG as f64;
        self.knots_s[base] + gl3(&self.segs[seg], t0, t)
    }

    /// Position only.
    pub fn point_at(&self, s: f64) -> Point {
        let (seg, t) = self.param_at(s);
        self.segs[seg].eval(t)
    }

    /// Full differential frame at arc length `s` (robust at cusps / p0 == p1).
    pub fn frame_at(&self, s: f64) -> SpineFrame {
        let s = self.wrap_s(s);
        let (seg, t) = self.param_at(s);
        let c = &self.segs[seg];
        let pos = c.eval(t);
        let d1 = c.deriv();
        let d2 = d1.deriv();
        let mut v = d1.eval(t).to_vec2();
        let mut a = d2.eval(t).to_vec2();
        let scale = (c.p3 - c.p0)
            .hypot()
            .max((c.p1 - c.p0).hypot())
            .max((c.p2 - c.p1).hypot())
            .max(1.0);
        if v.hypot() < 1e-9 * scale {
            // Degenerate derivative (coincident control points): nudge inward.
            let tt = if t < 0.5 {
                (t + 1e-3).min(1.0)
            } else {
                (t - 1e-3).max(0.0)
            };
            v = d1.eval(tt).to_vec2();
            a = d2.eval(tt).to_vec2();
            if v.hypot() < 1e-12 * scale {
                let fwd = c.eval((t + 1e-3).min(1.0)) - c.eval((t - 1e-3).max(0.0));
                v = if fwd.hypot() > 1e-12 {
                    fwd
                } else {
                    c.p3 - c.p0
                };
                a = Vec2::ZERO;
            }
        }
        let speed = v.hypot();
        let tangent = if speed > 1e-12 && speed.is_finite() {
            v / speed
        } else {
            Vec2::new(1.0, 0.0)
        };
        let curvature = if speed > 1e-9 {
            let k = (v.x * a.y - v.y * a.x) / (speed * speed * speed);
            if k.is_finite() {
                k
            } else {
                0.0
            }
        } else {
            0.0
        };
        SpineFrame {
            s,
            pos,
            tangent,
            normal: Vec2::new(-tangent.y, tangent.x),
            curvature,
        }
    }

    /// Closest point on the spine: `(s, distance)`.
    pub fn nearest(&self, p: Point) -> (f64, f64) {
        let mut best = (0usize, 0.0f64, f64::INFINITY);
        for (i, c) in self.segs.iter().enumerate() {
            let n = c.nearest(p, 1e-6);
            if n.distance_sq < best.2 {
                best = (i, n.t, n.distance_sq);
            }
        }
        (self.s_of(best.0, best.1), best.2.max(0.0).sqrt())
    }

    /// `n` evenly spaced (in arc length) points; closed loops exclude the duplicate end.
    pub fn sample_uniform(&self, n: usize) -> Vec<SpineFrame> {
        let n = n.max(2);
        let denom = if self.closed {
            n as f64
        } else {
            (n - 1) as f64
        };
        (0..n)
            .map(|i| self.frame_at(self.length * i as f64 / denom))
            .collect()
    }

    /// Shoelace signed area of the (closed) spine polygon; `> 0` means the
    /// left normal points into the interior.
    pub fn signed_area(&self) -> f64 {
        let pts = self.sample_uniform(256);
        let mut a = 0.0;
        for i in 0..pts.len() {
            let p = pts[i].pos;
            let q = pts[(i + 1) % pts.len()].pos;
            a += p.x * q.y - q.x * p.y;
        }
        0.5 * a
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn circle_length_and_curvature() {
        let sp = Spine::circle(Point::new(0.0, 0.0), 50.0, true).unwrap();
        let expect = 2.0 * std::f64::consts::PI * 50.0;
        assert!(
            (sp.length() - expect).abs() / expect < 5e-4,
            "len {}",
            sp.length()
        );
        for i in 0..32 {
            let f = sp.frame_at(sp.length() * i as f64 / 32.0);
            assert!(
                (f.curvature - 1.0 / 50.0).abs() < 0.002,
                "k={}",
                f.curvature
            );
            // left normal points to center for a CCW (math) circle
            assert!(f.normal.dot(Point::ZERO - f.pos) > 0.0);
        }
        assert!(sp.signed_area() > 0.0);
        let cw = Spine::circle(Point::new(0.0, 0.0), 50.0, false).unwrap();
        assert!(cw.signed_area() < 0.0);
        assert!(cw.frame_at(10.0).curvature < 0.0);
    }

    #[test]
    fn arc_length_table_matches_kurbo_arclen() {
        use kurbo::ParamCurveArclen;
        let segs = vec![
            CubicBez::new((0.0, 0.0), (60.0, -80.0), (140.0, 80.0), (200.0, 0.0)),
            CubicBez::new((200.0, 0.0), (200.0, 0.0), (260.0, 90.0), (320.0, -10.0)),
        ];
        let kurbo_len: f64 = segs.iter().map(|c| c.arclen(1e-7)).sum();
        let sp = Spine::open(segs).unwrap();
        assert!(
            (sp.length() - kurbo_len).abs() < 1e-4,
            "{} vs kurbo {}",
            sp.length(),
            kurbo_len
        );
    }

    #[test]
    fn arc_length_roundtrip_and_nearest() {
        let sp = Spine::open(vec![CubicBez::new(
            (0.0, 0.0),
            (60.0, -80.0),
            (140.0, 80.0),
            (200.0, 0.0),
        )])
        .unwrap();
        for i in 0..=20 {
            let s = sp.length() * i as f64 / 20.0;
            let (seg, t) = sp.param_at(s);
            assert!((sp.s_of(seg, t) - s).abs() < 1e-3);
            let p = sp.point_at(s);
            let (s2, d) = sp.nearest(p);
            assert!(d < 1e-3 && (s2 - s).abs() < 0.05, "s={s} s2={s2} d={d}");
        }
    }

    #[test]
    fn degenerate_control_points_give_finite_frames() {
        let sp = Spine::open(vec![CubicBez::new(
            (0.0, 0.0),
            (0.0, 0.0),
            (50.0, 50.0),
            (100.0, 0.0),
        )])
        .unwrap();
        for i in 0..=10 {
            let f = sp.frame_at(sp.length() * i as f64 / 10.0);
            assert!(f.tangent.x.is_finite() && f.tangent.y.is_finite() && f.curvature.is_finite());
            assert!((f.tangent.hypot() - 1.0).abs() < 1e-9);
        }
        assert!(Spine::open(vec![CubicBez::new(
            (1.0, 1.0),
            (1.0, 1.0),
            (1.0, 1.0),
            (1.0, 1.0)
        )])
        .is_err());
    }
}
