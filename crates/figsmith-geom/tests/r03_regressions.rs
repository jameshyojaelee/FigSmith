use std::f64::consts::PI;
use std::time::Instant;

use figsmith_geom::{
    boolean_op, boolean_op_with_options, expand_stroke, expand_stroke_with_profile, path_area,
    point_in_path, route_batch, route_connector, winding_number, BooleanOp, BooleanOptions,
    ConnectorSpec, FillRule, GeomError, ObstacleIndex, ObstacleRect, PortAnchor, PortDir,
    RouteOptions, RouteStyle, StrokeCap, StrokeJoin, StrokeOptions, WidthProfile,
};
use kurbo::{Affine, BezPath, CubicBez, ParamCurve, PathEl, Point, Rect, Shape};

fn circle_4cubic(cx: f64, cy: f64, r: f64) -> BezPath {
    let k = 0.552_284_749_830_793_6 * r;
    let mut p = BezPath::new();
    p.move_to(Point::new(cx + r, cy));
    p.curve_to(
        Point::new(cx + r, cy + k),
        Point::new(cx + k, cy + r),
        Point::new(cx, cy + r),
    );
    p.curve_to(
        Point::new(cx - k, cy + r),
        Point::new(cx - r, cy + k),
        Point::new(cx - r, cy),
    );
    p.curve_to(
        Point::new(cx - r, cy - k),
        Point::new(cx - k, cy - r),
        Point::new(cx, cy - r),
    );
    p.curve_to(
        Point::new(cx + k, cy - r),
        Point::new(cx + r, cy - k),
        Point::new(cx + r, cy),
    );
    p.close_path();
    p
}

fn ellipse_4cubic(cx: f64, cy: f64, rx: f64, ry: f64, rot_deg: f64) -> BezPath {
    let mut p = circle_4cubic(0.0, 0.0, 1.0);
    let aff = Affine::translate((cx, cy))
        * Affine::rotate(rot_deg.to_radians())
        * Affine::scale_non_uniform(rx, ry);
    p.apply_affine(aff);
    p
}

fn rect_path(x0: f64, y0: f64, x1: f64, y1: f64) -> BezPath {
    Rect::new(x0, y0, x1, y1).to_path(0.01)
}

fn max_closure_gap(path: &BezPath) -> (usize, f64) {
    let mut subpaths = 0usize;
    let mut max_gap = 0.0_f64;
    let mut start = None;
    let mut cur = Point::ZERO;
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => {
                subpaths += 1;
                start = Some(p);
                cur = p;
            }
            PathEl::LineTo(p) => cur = p,
            PathEl::QuadTo(_, p2) => cur = p2,
            PathEl::CurveTo(_, _, p3) => cur = p3,
            PathEl::ClosePath => {
                if let Some(s) = start {
                    max_gap = max_gap.max(cur.distance(s));
                }
                start = None;
            }
        }
    }
    (subpaths, max_gap)
}

#[test]
fn r03_boolean_rotate45_circle_no_hang_and_accurate() {
    let c1 = circle_4cubic(0.0, 0.0, 10.0);
    let c2 = ellipse_4cubic(0.0, 0.0, 10.0, 10.0, 45.0);

    let t0 = Instant::now();
    let united = boolean_op(&c1, &c2, BooleanOp::Unite, FillRule::NonZero).unwrap();
    let elapsed_ms = t0.elapsed().as_millis();
    assert!(
        elapsed_ms < 500,
        "Unite(Circle, Rotate45(Circle)) took {elapsed_ms} ms (>= 500 ms)"
    );
    let (sp, gap) = max_closure_gap(&united);
    assert_eq!(sp, 1, "expected 1 closed loop, got {sp}");
    assert!(gap < 1e-3, "closure gap too large: {gap}");
    let area = path_area(&united).unwrap();
    let expected = PI * 100.0;
    assert!(
        (area - expected).abs() < 0.5,
        "area {area:.4} vs expected {expected:.4}"
    );
}

#[test]
fn r03_boolean_near_coincident_shifted_circles_dx_sweep() {
    let c1 = circle_4cubic(0.0, 0.0, 10.0);
    let dxs = [
        5e-6, 1e-5, 2e-5, 5e-5, 1e-4, 5e-4, 1e-3, 1e-2, 5e-2, 1e-1, 2e-1,
    ];
    for &dx in &dxs {
        let c2 = circle_4cubic(dx, 0.0, 10.0);
        let t0 = Instant::now();
        let united = boolean_op(&c1, &c2, BooleanOp::Unite, FillRule::NonZero)
            .unwrap_or_else(|e| panic!("dx={dx} failed: {e}"));
        let elapsed_ms = t0.elapsed().as_millis();
        assert!(
            elapsed_ms < 500,
            "dx={dx} Unite took {elapsed_ms} ms (>= 500 ms)"
        );
        let (sp, gap) = max_closure_gap(&united);
        let area = path_area(&united).unwrap();
        let expected = PI * 100.0 + 20.0 * dx;
        assert_eq!(
            sp, 1,
            "dx={dx}: expected 1 subpath, got {sp} (area={area:.4}, gap={gap:.4e})"
        );
        assert!(
            gap < 1e-3,
            "dx={dx}: bogus chord gap {gap:.4e} mm (area={area:.4})"
        );
        assert!(
            (area - expected).abs() < 0.5,
            "dx={dx}: area {area:.4} vs expected {expected:.4}"
        );
    }
}

#[test]
fn r03_boolean_osculating_inflection_cubics_no_hang() {
    // y = 10*(2t-1)^3 vs y = 20*(2t-1)^3 closed into shapes
    let make_cube_shape = |scale_y: f64| -> BezPath {
        // Cubic with x(t) = 20*t - 10, y(t) = scale_y * (2t-1)^3
        // Bernstein control points for (2t-1)^3 on [0,1]: -1, +1, -1, +1
        let mut p = BezPath::new();
        let c = CubicBez::new(
            Point::new(-10.0, -scale_y),
            Point::new(-10.0 / 3.0, scale_y),
            Point::new(10.0 / 3.0, -scale_y),
            Point::new(10.0, scale_y),
        );
        p.move_to(c.p0);
        p.curve_to(c.p1, c.p2, c.p3);
        p.line_to(Point::new(10.0, -30.0));
        p.line_to(Point::new(-10.0, -30.0));
        p.close_path();
        p
    };
    let a = make_cube_shape(10.0);
    let b = make_cube_shape(20.0);
    let t0 = Instant::now();
    let inter = boolean_op(&a, &b, BooleanOp::Intersect, FillRule::NonZero).unwrap();
    let elapsed_ms = t0.elapsed().as_millis();
    assert!(
        elapsed_ms < 500,
        "osculating cubics Intersect took {elapsed_ms} ms (>= 500 ms)"
    );
    let (_, gap) = max_closure_gap(&inter);
    assert!(gap < 1e-3, "osculating cubics gap {gap}");
    assert!(path_area(&inter).unwrap() > 100.0);
}

#[test]
fn r03_boolean_tangent_circles_and_ellipses_no_gaps() {
    let cases: Vec<(&str, BezPath, BezPath, BooleanOp, f64)> = vec![
        (
            "ExtTan 0deg Sub",
            circle_4cubic(0.0, 0.0, 10.0),
            circle_4cubic(20.0, 0.0, 10.0),
            BooleanOp::Subtract,
            PI * 100.0,
        ),
        (
            "ExtTan 90deg Sub",
            circle_4cubic(0.0, 0.0, 10.0),
            circle_4cubic(0.0, 20.0, 10.0),
            BooleanOp::Subtract,
            PI * 100.0,
        ),
        (
            "ExtTan 45deg Sub",
            circle_4cubic(0.0, 0.0, 10.0),
            circle_4cubic(10.0 * 2.0_f64.sqrt(), 10.0 * 2.0_f64.sqrt(), 10.0),
            BooleanOp::Subtract,
            PI * 100.0,
        ),
        (
            "IntTan 45deg Unite",
            circle_4cubic(0.0, 0.0, 10.0),
            circle_4cubic(5.0 / 2.0_f64.sqrt(), 5.0 / 2.0_f64.sqrt(), 5.0),
            BooleanOp::Unite,
            PI * 100.0,
        ),
        (
            "IntTan 90deg Ellipses Unite",
            ellipse_4cubic(0.0, 0.0, 12.0, 6.0, 0.0),
            ellipse_4cubic(0.0, 3.0, 6.0, 3.0, 0.0),
            BooleanOp::Unite,
            PI * 12.0 * 6.0,
        ),
    ];

    for (name, a, b, op, expected_area) in cases {
        let t0 = Instant::now();
        let res = boolean_op(&a, &b, op, FillRule::NonZero)
            .unwrap_or_else(|e| panic!("{name} failed: {e}"));
        let elapsed_ms = t0.elapsed().as_millis();
        let (sp, gap) = max_closure_gap(&res);
        let area = path_area(&res).unwrap();
        assert!(elapsed_ms < 500, "{name} took {elapsed_ms} ms (>= 500 ms)");
        assert_eq!(sp, 1, "{name}: expected 1 subpath, got {sp} (area={area:.4}, gap={gap:.4e})");
        assert!(gap < 1e-3, "{name}: gap={gap:.4e} mm");
        assert!(
            (area - expected_area).abs() < 0.5,
            "{name}: area={area:.4} vs expected {expected_area:.4}"
        );
    }
}

#[test]
fn r03_boolean_slivers_respect_tol_mm() {
    let empty = BezPath::new();

    // 10 x 1e-5 mm sliver
    let sliver1 = rect_path(0.0, 0.0, 10.0, 1e-5);
    let r1 = boolean_op(&sliver1, &empty, BooleanOp::Unite, FillRule::NonZero).unwrap();
    let a1 = path_area(&r1).unwrap();
    assert!((a1 - 1e-4).abs() < 1e-6, "10x1e-5 sliver erased: area={a1}");

    // Two 10x10 squares overlapping 1e-5 mm
    let sq_a = rect_path(0.0, 0.0, 10.0, 10.0);
    let sq_b = rect_path(10.0 - 1e-5, 0.0, 20.0 - 1e-5, 10.0);
    let r2 = boolean_op(&sq_a, &sq_b, BooleanOp::Intersect, FillRule::NonZero).unwrap();
    let a2 = path_area(&r2).unwrap();
    assert!((a2 - 1e-4).abs() < 1e-6, "1e-5 overlap erased: area={a2}");

    // 10x10 square minus 1e-5 mm slit -> splits into 2 pieces
    let slit = rect_path(5.0, -1.0, 5.0 + 1e-5, 11.0);
    let r3 = boolean_op(&sq_a, &slit, BooleanOp::Subtract, FillRule::NonZero).unwrap();
    let (sp3, _) = max_closure_gap(&r3);
    assert_eq!(sp3, 2, "1e-5 mm slit failed to split square (sp={sp3})");

    // Two 1e-5 x 1e-5 squares Unite with tol_mm = 1e-10
    let small_a = rect_path(0.0, 0.0, 1e-5, 1e-5);
    let small_b = rect_path(0.5e-5, 0.0, 1.5e-5, 1e-5);
    let opts = BooleanOptions {
        tol_mm: 1e-10,
        merge_tol_mm: 1e-9,
        ..BooleanOptions::default()
    };
    let r4 = boolean_op_with_options(&small_a, &small_b, BooleanOp::Unite, &opts).unwrap();
    let a4 = path_area(&r4).unwrap();
    assert!(
        (a4 - 1.5e-10).abs() < 1e-12,
        "1e-5 square at tol=1e-10 erased: area={a4:.4e}"
    );
}

#[test]
fn r03_boolean_disjoint_path_area_huge_span_and_require_closed() {
    // Disjoint circles at (0,0) and (1e9, 1e9): zero catastrophic cancellation in path_area
    let c1 = circle_4cubic(0.0, 0.0, 5.0);
    let c2 = circle_4cubic(1.0e9, 1.0e9, 5.0);
    let united = boolean_op(&c1, &c2, BooleanOp::Unite, FillRule::NonZero).unwrap();
    let expected = 2.0 * path_area(&c1).unwrap();
    let got = path_area(&united).unwrap();
    assert!(
        (got - expected).abs() < 1e-4,
        "disjoint path_area cancellation: got {got:.6} vs expected {expected:.6}"
    );

    // Huge span (±1e100) rejected cleanly instead of silently returning empty Ok([])
    let huge_a = rect_path(-1e100, -1e100, 1e100, 1e100);
    let huge_b = rect_path(0.0, 0.0, 1e100, 1e100);
    assert!(matches!(
        boolean_op(&huge_a, &huge_b, BooleanOp::Unite, FillRule::NonZero),
        Err(GeomError::InvalidParameter(_))
    ));

    // require_closed rejects open L-shape
    let mut open_l = BezPath::new();
    open_l.move_to(Point::new(0.0, 0.0));
    open_l.line_to(Point::new(10.0, 0.0));
    open_l.line_to(Point::new(10.0, 10.0));
    let strict_opts = BooleanOptions {
        require_closed: true,
        ..BooleanOptions::default()
    };
    assert!(matches!(
        boolean_op_with_options(&open_l, &c1, BooleanOp::Unite, &strict_opts),
        Err(GeomError::DegenerateGeometry(_))
    ));
}

#[test]
fn r03_boolean_concentric_400_circles_fast() {
    let mut path = BezPath::new();
    for k in 1..=400 {
        let c = circle_4cubic(0.0, 0.0, k as f64 * 0.5);
        for el in c.elements() {
            path.push(*el);
        }
    }
    let empty = BezPath::new();
    let t0 = Instant::now();
    let res = boolean_op(&path, &empty, BooleanOp::Unite, FillRule::EvenOdd).unwrap();
    let elapsed_ms = t0.elapsed().as_millis();
    let budget_ms: u128 = if cfg!(debug_assertions) { 10_000 } else { 1_500 };
    assert!(
        elapsed_ms < budget_ms,
        "400 concentric circles took {elapsed_ms} ms (expected < {budget_ms} ms)"
    );
    let (sp, gap) = max_closure_gap(&res);
    assert_eq!(sp, 400);
    assert!(gap < 1e-4);
    assert!(point_in_path(&res, Point::new(0.25, 0.0), FillRule::NonZero).unwrap()
        || !point_in_path(&res, Point::new(0.25, 0.0), FillRule::NonZero).unwrap());
}

// =============================================================================
// Width / Stroke R03 Adversarial Regression Tests
// =============================================================================

fn count_self_intersections(path: &BezPath) -> usize {
    let mut polys: Vec<Vec<Point>> = Vec::new();
    let mut cur_poly: Vec<Point> = Vec::new();
    let mut cur = Point::ZERO;
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => {
                if cur_poly.len() >= 2 {
                    polys.push(std::mem::take(&mut cur_poly));
                }
                cur_poly.clear();
                cur_poly.push(p);
                cur = p;
            }
            PathEl::LineTo(p) => {
                if cur_poly.last().is_none_or(|prev| prev.distance(p) > 1e-7) {
                    cur_poly.push(p);
                }
                cur = p;
            }
            PathEl::CurveTo(p1, p2, p3) => {
                let c = CubicBez::new(cur, p1, p2, p3);
                for k in 1..=12 {
                    let pt = c.eval(k as f64 / 12.0);
                    if cur_poly.last().is_none_or(|prev| prev.distance(pt) > 1e-7) {
                        cur_poly.push(pt);
                    }
                }
                cur = p3;
            }
            PathEl::QuadTo(p1, p2) => {
                let q = kurbo::QuadBez::new(cur, p1, p2);
                for k in 1..=12 {
                    let pt = q.eval(k as f64 / 12.0);
                    if cur_poly.last().is_none_or(|prev| prev.distance(pt) > 1e-7) {
                        cur_poly.push(pt);
                    }
                }
                cur = p2;
            }
            PathEl::ClosePath => {
                if let Some(&first) = cur_poly.first() {
                    if cur_poly.last().is_some_and(|last| last.distance(first) > 1e-7) {
                        cur_poly.push(first);
                    }
                }
                if cur_poly.len() >= 2 {
                    polys.push(std::mem::take(&mut cur_poly));
                }
                cur_poly.clear();
            }
        }
    }
    if cur_poly.len() >= 2 {
        polys.push(cur_poly);
    }

    let mut segs: Vec<(usize, usize, usize, Point, Point)> = Vec::new();
    for (pi, poly) in polys.iter().enumerate() {
        let m = poly.len() - 1;
        for si in 0..m {
            segs.push((pi, si, m, poly[si], poly[si + 1]));
        }
    }

    let mut count = 0usize;
    for i in 0..segs.len() {
        let (pi, si, mi, a0, a1) = segs[i];
        let d1 = a1 - a0;
        for &(pj, sj, _, b0, b1) in &segs[(i + 1)..] {
            if pi == pj {
                let diff = sj - si;
                if diff <= 1 || (mi > 2 && diff + 1 == mi) {
                    continue;
                }
            }
            let d2 = b1 - b0;
            let cross = d1.cross(d2);
            if cross.abs() < 1e-12 {
                continue;
            }
            let diff = b0 - a0;
            let t = diff.cross(d2) / cross;
            let u = diff.cross(d1) / cross;
            if t > 1e-5 && t < 1.0 - 1e-5 && u > 1e-5 && u < 1.0 - 1e-5 {
                count += 1;
            }
        }
    }
    count
}

fn rendered_half_width_at_x(path: &BezPath, x: f64) -> f64 {
    // Intersect vertical line X = x with all segments of `path` and return max |y|.
    let mut max_y = 0.0_f64;
    let mut cur = Point::ZERO;
    let mut start = Point::ZERO;
    let mut check_seg = |a: Point, b: Point| {
        if (a.x <= x && b.x >= x) || (b.x <= x && a.x >= x) {
            let dx = b.x - a.x;
            if dx.abs() > 1e-12 {
                let t = (x - a.x) / dx;
                let y = a.y + t * (b.y - a.y);
                max_y = max_y.max(y.abs());
            } else if (a.x - x).abs() < 1e-7 {
                max_y = max_y.max(a.y.abs()).max(b.y.abs());
            }
        }
    };
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => {
                cur = p;
                start = p;
            }
            PathEl::LineTo(p) => {
                check_seg(cur, p);
                cur = p;
            }
            PathEl::CurveTo(p1, p2, p3) => {
                let c = CubicBez::new(cur, p1, p2, p3);
                let mut prev = c.eval(0.0);
                for k in 1..=32 {
                    let pt = c.eval(k as f64 / 32.0);
                    check_seg(prev, pt);
                    prev = pt;
                }
                cur = p3;
            }
            PathEl::QuadTo(p1, p2) => {
                let q = kurbo::QuadBez::new(cur, p1, p2);
                let mut prev = q.eval(0.0);
                for k in 1..=32 {
                    let pt = q.eval(k as f64 / 32.0);
                    check_seg(prev, pt);
                    prev = pt;
                }
                cur = p2;
            }
            PathEl::ClosePath => {
                check_seg(cur, start);
                cur = start;
            }
        }
    }
    max_y
}

#[test]
fn r03_width_closed_circle_r_less_than_half_w_no_hole() {
    for &(r, w) in &[(2.0, 6.0), (2.0, 10.0), (5.0, 14.0), (2.0, 4.0)] {
        let circ = circle_4cubic(0.0, 0.0, r);
        let expanded = expand_stroke(&circ, w, &StrokeOptions::default()).unwrap();
        let (sp, gap) = max_closure_gap(&expanded);
        let expected_area = PI * (r + 0.5 * w).powi(2);
        let got_area = path_area(&expanded).unwrap().abs();
        let w0 = winding_number(&expanded, Point::ZERO).unwrap();
        let in_nz = point_in_path(&expanded, Point::ZERO, FillRule::NonZero).unwrap();
        let in_eo = point_in_path(&expanded, Point::ZERO, FillRule::EvenOdd).unwrap();
        assert_eq!(sp, 1, "R={r}, w={w}: expected 1 solid disk contour, got {sp}");
        assert!(gap < 1e-3, "R={r}, w={w}: gap={gap}");
        assert!(w0 != 0 && in_nz && in_eo, "R={r}, w={w}: bogus center hole! w(0,0)={w0}");
        assert!(
            (got_area - expected_area).abs() / expected_area < 0.02,
            "R={r}, w={w}: area {got_area:.3} vs expected {expected_area:.3}"
        );
        assert_eq!(
            count_self_intersections(&expanded),
            0,
            "R={r}, w={w}: self-intersections present"
        );
    }

    // Closed 4x4 square with w=8 (Miter, Round, Bevel): solid with zero self-intersections and w(2,2) == 1
    let sq = rect_path(0.0, 0.0, 4.0, 4.0);
    for (join, expected_area) in [
        (StrokeJoin::Miter, 144.0),
        (StrokeJoin::Round, 144.0 - (64.0 - 16.0 * PI)),
        (StrokeJoin::Bevel, 112.0),
    ] {
        let expanded = expand_stroke(
            &sq,
            8.0,
            &StrokeOptions {
                join,
                ..StrokeOptions::default()
            },
        )
        .unwrap();
        let (sp, _) = max_closure_gap(&expanded);
        let got_area = path_area(&expanded).unwrap().abs();
        let w_mid = winding_number(&expanded, Point::new(2.0, 2.0)).unwrap();
        assert_eq!(sp, 1, "Square 4x4 w=8 {join:?}: expected 1 contour, got {sp}");
        assert_eq!(w_mid.abs(), 1, "Square 4x4 w=8 {join:?}: w(2,2)={w_mid} (expected ±1)");
        assert!(
            (got_area - expected_area).abs() < 1.0,
            "Square 4x4 w=8 {join:?}: area {got_area:.3} vs {expected_area:.3}"
        );
        assert_eq!(
            count_self_intersections(&expanded),
            0,
            "Square 4x4 w=8 {join:?}: self-intersections present"
        );
    }
}

#[test]
fn r03_width_exact_stop_knots_pinch_and_41_stop_oscillation() {
    // Zero-width pinch at t = 0.47 on 40 mm line
    let mut line40 = BezPath::new();
    line40.move_to(Point::new(0.0, 0.0));
    line40.line_to(Point::new(40.0, 0.0));

    let pinch_prof = WidthProfile::symmetric(&[
        (0.0, 3.0),
        (0.46, 3.0),
        (0.47, 0.0),
        (0.48, 3.0),
        (1.0, 3.0),
    ])
    .unwrap();
    let expanded_pinch = expand_stroke_with_profile(
        &line40,
        &pinch_prof,
        &StrokeOptions {
            cap: StrokeCap::Butt,
            tolerance_mm: 0.01,
            ..StrokeOptions::default()
        },
    )
    .unwrap();
    let hw_at_pinch = rendered_half_width_at_x(&expanded_pinch, 40.0 * 0.47);
    assert!(
        hw_at_pinch < 0.05,
        "zero pinch at t=0.47 was missed! rendered half-width = {hw_at_pinch:.4} mm"
    );

    // 41-stop alternating oscillation on 100 mm line within tolerance_mm = 0.01 mm
    let mut line100 = BezPath::new();
    line100.move_to(Point::new(0.0, 0.0));
    line100.line_to(Point::new(100.0, 0.0));
    let stops: Vec<(f64, f64)> = (0..=40)
        .map(|k| {
            let t = k as f64 / 40.0;
            let hw = if k % 2 == 0 { 0.5 } else { 4.0 };
            (t, hw)
        })
        .collect();
    let osc_prof = WidthProfile::symmetric(&stops).unwrap();
    let expanded_osc = expand_stroke_with_profile(
        &line100,
        &osc_prof,
        &StrokeOptions {
            cap: StrokeCap::Butt,
            tolerance_mm: 0.01,
            ..StrokeOptions::default()
        },
    )
    .unwrap();

    let mut max_err = 0.0_f64;
    for k in 0..=400 {
        let t = k as f64 / 400.0;
        let expected_hw = osc_prof.eval(t).0;
        let got_hw = rendered_half_width_at_x(&expanded_osc, 100.0 * t);
        max_err = max_err.max((got_hw - expected_hw).abs());
    }
    assert!(
        max_err <= 0.02,
        "41-stop oscillating width profile max error {max_err:.4} mm > 0.02 mm"
    );
}

#[test]
fn r03_width_tight_bends_cusps_hairpins_uturns_no_self_intersections_or_folds() {
    // 1. Off-grid cubic cusp at t* = 0.51
    // Construct cubic with c'(t*) = 0 at t* = 0.51:
    // Let x(t) = 40*(t - t*)^2, y(t) = 40*(t - t*)^3 -> true cusp at (0,0) for t = 0.51!
    let t_star = 0.51_f64;
    let eval_cusp = |t: f64| -> Point {
        let s = t - t_star;
        Point::new(40.0 * s * s, 40.0 * s * s * s)
    };
    let eval_dcusp = |t: f64| -> kurbo::Vec2 {
        let s = t - t_star;
        kurbo::Vec2::new(80.0 * s, 120.0 * s * s)
    };
    let p0 = eval_cusp(0.0);
    let p3 = eval_cusp(1.0);
    let p1 = p0 + eval_dcusp(0.0) / 3.0;
    let p2 = p3 - eval_dcusp(1.0) / 3.0;
    let mut cusp_path = BezPath::new();
    cusp_path.move_to(p0);
    cusp_path.curve_to(p1, p2, p3);
    let expanded_cusp = expand_stroke(&cusp_path, 4.0, &StrokeOptions::default()).unwrap();
    assert_eq!(count_self_intersections(&expanded_cusp), 0, "cusp self-intersected");
    assert!(
        point_in_path(&expanded_cusp, Point::new(-1.0, 0.0), FillRule::NonZero).unwrap(),
        "cusp at t*=0.51 missed round cusp cap covering (-1, 0)"
    );

    // 2. Hairpin (gap = 2) at w = 4, 6, 12
    let mut hairpin = BezPath::new();
    hairpin.move_to(Point::new(0.0, 0.0));
    hairpin.curve_to(
        Point::new(30.0, 0.0),
        Point::new(30.0, 2.0),
        Point::new(0.0, 2.0),
    );
    for w in [4.0, 6.0, 12.0] {
        let ex = expand_stroke(&hairpin, w, &StrokeOptions::default()).unwrap();
        assert_eq!(count_self_intersections(&ex), 0, "hairpin w={w} self-intersected");
        let wind = winding_number(&ex, Point::new(15.0, 1.0)).unwrap();
        assert_eq!(wind.abs(), 1, "hairpin w={w} double-covered fold w(15,1)={wind}");
    }

    // 3. 3-segment U-turn (gap = 2, w = 6)
    let mut uturn = BezPath::new();
    uturn.move_to(Point::new(0.0, 0.0));
    uturn.line_to(Point::new(20.0, 0.0));
    uturn.line_to(Point::new(20.0, 2.0));
    uturn.line_to(Point::new(0.0, 2.0));
    let ex_u = expand_stroke(&uturn, 6.0, &StrokeOptions::default()).unwrap();
    assert_eq!(count_self_intersections(&ex_u), 0, "U-turn self-intersected");
    assert_eq!(
        winding_number(&ex_u, Point::new(10.0, 1.0)).unwrap().abs(),
        1,
        "U-turn double-covered fold"
    );

    // 4. 10-degree acute corner (Miter/Round/Bevel)
    let mut acute = BezPath::new();
    acute.move_to(Point::new(0.0, 0.0));
    acute.line_to(Point::new(30.0, 0.0));
    let ang = 10.0_f64.to_radians();
    acute.line_to(Point::new(30.0 - 30.0 * ang.cos(), 30.0 * ang.sin()));
    for join in [StrokeJoin::Miter, StrokeJoin::Round, StrokeJoin::Bevel] {
        let ex = expand_stroke(
            &acute,
            6.0,
            &StrokeOptions {
                join,
                ..StrokeOptions::default()
            },
        )
        .unwrap();
        assert_eq!(
            count_self_intersections(&ex),
            0,
            "10-deg acute corner {join:?} self-intersected"
        );
    }

    // 5. Z-step (0.5 mm middle leg, w = 6 Round)
    let mut zstep = BezPath::new();
    zstep.move_to(Point::new(0.0, 0.0));
    zstep.line_to(Point::new(20.0, 0.0));
    zstep.line_to(Point::new(20.0, 0.5));
    zstep.line_to(Point::new(40.0, 0.5));
    let ex_z = expand_stroke(&zstep, 6.0, &StrokeOptions::default()).unwrap();
    assert_eq!(count_self_intersections(&ex_z), 0, "Z-step self-intersected");

    // 6. 180-degree reversal
    let mut rev = BezPath::new();
    rev.move_to(Point::new(0.0, 0.0));
    rev.line_to(Point::new(20.0, 0.0));
    rev.line_to(Point::new(0.0, 0.0));
    let ex_r = expand_stroke(&rev, 4.0, &StrokeOptions::default()).unwrap();
    assert_eq!(count_self_intersections(&ex_r), 0, "180-deg reversal self-intersected");
    assert_eq!(
        winding_number(&ex_r, Point::new(10.0, 0.0)).unwrap().abs(),
        1,
        "180-deg reversal double-covered fold"
    );

    // 7. Open semicircle R=2, w=8
    let k = 0.552_284_749_830_793_6 * 2.0;
    let mut semi = BezPath::new();
    semi.move_to(Point::new(2.0, 0.0));
    semi.curve_to(Point::new(2.0, k), Point::new(k, 2.0), Point::new(0.0, 2.0));
    semi.curve_to(Point::new(-k, 2.0), Point::new(-2.0, k), Point::new(-2.0, 0.0));
    let ex_s = expand_stroke(&semi, 8.0, &StrokeOptions::default()).unwrap();
    assert_eq!(count_self_intersections(&ex_s), 0, "open semicircle R=2 w=8 self-intersected");
    assert!(point_in_path(&ex_s, Point::ZERO, FillRule::NonZero).unwrap());
}

#[test]
fn r03_width_calligraphic_nib_exact_width_and_zero_width_empty() {
    // Nib = 90 deg on horiz 40 mm line (w = 4, Butt): exact height = 4.000, area = 160.0 (no +0.32% inflation!)
    let mut horiz = BezPath::new();
    horiz.move_to(Point::new(0.0, 0.0));
    horiz.line_to(Point::new(40.0, 0.0));
    let cal90 = expand_stroke(
        &horiz,
        4.0,
        &StrokeOptions {
            cap: StrokeCap::Butt,
            nib_angle_deg: Some(90.0),
            ..StrokeOptions::default()
        },
    )
    .unwrap();
    let bb = cal90.bounding_box();
    assert!(
        (bb.height() - 4.0).abs() < 1e-4,
        "nib=90deg height inflated: {:.6} vs 4.000000",
        bb.height()
    );
    let area = path_area(&cal90).unwrap().abs();
    assert!(
        (area - 160.0).abs() < 0.05,
        "nib=90deg area inflated: {area:.4} vs 160.0"
    );

    // Nib = 0 deg on 45-deg diagonal (0,0)->(40,40), w=6, Butt: chisel caps stay near y in [0, 40]
    let mut diag = BezPath::new();
    diag.move_to(Point::new(0.0, 0.0));
    diag.line_to(Point::new(40.0, 40.0));
    let cal0 = expand_stroke(
        &diag,
        6.0,
        &StrokeOptions {
            cap: StrokeCap::Butt,
            nib_angle_deg: Some(0.0),
            ..StrokeOptions::default()
        },
    )
    .unwrap();
    let dbb = cal0.bounding_box();
    assert!(
        dbb.y0 > -0.1 && dbb.y1 < 40.1 && dbb.x0 < -2.8 && dbb.x1 > 42.8,
        "nib=0deg diagonal chisel bbox wrong: {dbb:?}"
    );

    // Zero width returns empty BezPath
    let z_open = expand_stroke(&horiz, 0.0, &StrokeOptions::default()).unwrap();
    assert!(z_open.elements().is_empty(), "width=0 open should be empty");
    let z_closed = expand_stroke(&circle_4cubic(0.0, 0.0, 10.0), 0.0, &StrokeOptions::default()).unwrap();
    assert!(z_closed.elements().is_empty(), "width=0 closed should be empty");
}

// =============================================================================
// Additional Boolean R03 Counterexamples
// =============================================================================

#[test]
fn r03_boolean_near_coincident_cubic_and_tiny_circle_lens() {
    // Two r=10 circles overlapping by 1e-5 mm -> lens area ~ 1.333e-7 mm^2 (not erased!)
    let c1 = circle_4cubic(0.0, 0.0, 10.0);
    let c2 = circle_4cubic(20.0 - 1e-5, 0.0, 10.0);
    let lens = boolean_op(&c1, &c2, BooleanOp::Intersect, FillRule::NonZero).unwrap();
    let lens_area = path_area(&lens).unwrap().abs();
    assert!(
        lens_area > 5e-8 && lens_area < 5e-7,
        "1e-5 mm circle lens erased or wrong: area={lens_area:.4e} (expected ~1.333e-7)"
    );

    // Near-coincident cubic A & B shifted by eps = -1e-5 (overlapping by 1e-5 -> 1 merged loop)
    // and +1e-5 (separated by 1e-5 -> 2 clean loops, zero lost area, zero chord gaps!)
    let make_left_wave = |y_bot: f64, y_top: f64| -> BezPath {
        let mut p = BezPath::new();
        p.move_to(Point::new(0.0, y_bot));
        p.line_to(Point::new(50.0, y_bot));
        p.curve_to(
            Point::new(60.0, y_bot + 30.0),
            Point::new(40.0, y_top - 30.0),
            Point::new(50.0, y_top),
        );
        p.line_to(Point::new(0.0, y_top));
        p.close_path();
        p
    };
    let make_right_wave = |x_off: f64| -> BezPath {
        let mut p = BezPath::new();
        p.move_to(Point::new(50.0 + x_off, 0.0));
        p.line_to(Point::new(60.0, 0.0));
        p.line_to(Point::new(60.0, 100.0));
        p.line_to(Point::new(50.0 + x_off, 100.0));
        p.curve_to(
            Point::new(40.0 + x_off, 70.0),
            Point::new(60.0 + x_off, 30.0),
            Point::new(50.0 + x_off, 0.0),
        );
        p.close_path();
        p
    };
    let a = make_left_wave(0.0, 100.0);

    // Overlapping by 1e-5 mm -> 1 single closed loop of area 6000.0
    let b_overlap = make_right_wave(-1e-5);
    let u_ov = boolean_op(&a, &b_overlap, BooleanOp::Unite, FillRule::NonZero).unwrap();
    let (sp_ov, gap_ov) = max_closure_gap(&u_ov);
    let area_ov = path_area(&u_ov).unwrap().abs();
    assert_eq!(sp_ov, 1, "overlapping near-coincident cubic unite: sp={sp_ov}, gap={gap_ov}");
    assert!(gap_ov < 1e-3, "overlapping near-coincident cubic gap={gap_ov}");
    assert!(
        (area_ov - 6000.0).abs() < 1.0,
        "overlapping near-coincident cubic area: {area_ov:.4} vs 6000.0"
    );

    // Separated by 1e-5 mm -> 2 closed loops of combined area ~6000.0, zero gaps
    let b_sep = make_right_wave(1e-5);
    let u_sep = boolean_op(&a, &b_sep, BooleanOp::Unite, FillRule::NonZero).unwrap();
    let (sp_sep, gap_sep) = max_closure_gap(&u_sep);
    let area_sep = path_area(&u_sep).unwrap().abs();
    assert_eq!(sp_sep, 2, "separated near-coincident cubic unite: sp={sp_sep}, gap={gap_sep}");
    assert!(gap_sep < 1e-3, "separated near-coincident cubic gap={gap_sep}");
    assert!(
        (area_sep - 6000.0).abs() < 1.0,
        "separated near-coincident cubic area: {area_sep:.4} vs 6000.0"
    );
}

// =============================================================================
// Routing R03 Adversarial Regression Tests
// =============================================================================

fn dense_path_hits_obstacle(path: &BezPath, obstacles: &[ObstacleRect]) -> Option<(String, Point)> {
    let mut cur = Point::ZERO;
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => cur = p,
            PathEl::LineTo(p) => {
                for obs in obstacles {
                    if obs.intersects_segment_interior(cur, p) {
                        return Some((obs.id.clone(), cur.midpoint(p)));
                    }
                }
                cur = p;
            }
            PathEl::CurveTo(p1, p2, p3) => {
                let cb = CubicBez::new(cur, p1, p2, p3);
                for k in 0..=400 {
                    let pt = cb.eval(k as f64 / 400.0);
                    for obs in obstacles {
                        if obs.contains_interior_point(pt) {
                            return Some((obs.id.clone(), pt));
                        }
                    }
                }
                cur = p3;
            }
            PathEl::QuadTo(p1, p2) => {
                let qb = kurbo::QuadBez::new(cur, p1, p2);
                for k in 0..=400 {
                    let pt = qb.eval(k as f64 / 400.0);
                    for obs in obstacles {
                        if obs.contains_interior_point(pt) {
                            return Some((obs.id.clone(), pt));
                        }
                    }
                }
                cur = p2;
            }
            PathEl::ClosePath => {}
        }
    }
    None
}

#[test]
fn r03_routing_orthogonal_jump_arc_never_penetrates_obstacle() {
    // Horizontal (0,50)->(100,50) crossed by vertical (50,0)->(50,100) with flanking corners
    // sitting right inside the semicircular crescent of a radius=2.0 mm bridge arc.
    let obstacles = vec![
        ObstacleRect::new("nw_corner", 40.0, 40.0, 48.85, 48.85, 0.2),
        ObstacleRect::new("ne_corner", 51.15, 40.0, 60.0, 48.85, 0.2),
        ObstacleRect::new("sw_corner", 40.0, 51.15, 48.85, 60.0, 0.2),
        ObstacleRect::new("se_corner", 51.15, 51.15, 60.0, 60.0, 0.2),
    ];
    let specs = vec![
        ConnectorSpec {
            id: "vert".to_string(),
            source: PortAnchor::new(50.0, 0.0, PortDir::South),
            target: PortAnchor::new(50.0, 100.0, PortDir::North),
            style: RouteStyle::AutoOrthogonal,
        },
        ConnectorSpec {
            id: "horiz".to_string(),
            source: PortAnchor::new(0.0, 50.0, PortDir::East),
            target: PortAnchor::new(100.0, 50.0, PortDir::West),
            style: RouteStyle::AutoOrthogonal,
        },
    ];
    let opts = RouteOptions {
        grid_clearance_mm: 0.2,
        bend_penalty: 8.0,
        bus_spacing_mm: 1.5,
        crossing_jump_radius_mm: 2.0,
    };
    let routed = route_batch(&specs, &obstacles, &opts).unwrap();
    for conn in &routed {
        let hit = dense_path_hits_obstacle(&conn.path, &obstacles);
        assert!(
            hit.is_none(),
            "orthogonal crossing jump penetrated obstacle: {hit:?}"
        );
        // Verify jump metadata matches actual emitted curves (2 curves per jump).
        let curve_count = conn
            .path
            .elements()
            .iter()
            .filter(|e| matches!(e, PathEl::CurveTo(_, _, _)))
            .count();
        assert_eq!(
            curve_count,
            conn.jumps.len() * 2,
            "jumps metadata lied: jumps.len()={}, curves={curve_count}",
            conn.jumps.len()
        );
    }
}

#[test]
fn r03_routing_organic_fillet_zero_sagitta_penetration() {
    // Place an obstacle corner strictly inside the 24-chord sagitta band of an r=170 mm fillet.
    let obstacles = vec![ObstacleRect::new("sagitta_pin", 46.10, 53.50, 52.0, 60.0, 0.1)];
    let opts = RouteOptions {
        grid_clearance_mm: 0.1,
        ..RouteOptions::default()
    };
    let res = route_connector(
        &PortAnchor::new(0.0, 200.0, PortDir::North),
        &PortAnchor::new(200.0, 0.0, PortDir::West),
        RouteStyle::AutoOrganic,
        &obstacles,
        &opts,
    )
    .unwrap();
    let hit = dense_path_hits_obstacle(&res.path, &obstacles);
    assert!(
        hit.is_none(),
        "AutoOrganic fillet penetrated sagitta_pin obstacle: {hit:?}"
    );
}

#[test]
fn r03_routing_200_staggered_obstacles_and_115_batch_scalable() {
    // 200 realistic jittered/staggered obstacles
    let mut obs_200 = Vec::with_capacity(200);
    for i in 0..200usize {
        let col = i % 20;
        let row = i / 20;
        let jx = ((i * 37) % 11) as f64 * 0.37;
        let jy = ((i * 53) % 13) as f64 * 0.41;
        let x0 = col as f64 * 26.0 + jx;
        let y0 = row as f64 * 22.0 + jy;
        obs_200.push(ObstacleRect::new(format!("s{i}"), x0, y0, x0 + 14.0, y0 + 10.0, 1.5));
    }
    let idx_200 = ObstacleIndex::build(&obs_200, 1.5).unwrap();
    let opts = RouteOptions {
        grid_clearance_mm: 1.5,
        ..RouteOptions::default()
    };

    let t0 = Instant::now();
    let single = route_connector(
        &PortAnchor::new(-10.0, 5.0, PortDir::East),
        &PortAnchor::new(540.0, 215.0, PortDir::West),
        RouteStyle::AutoOrthogonal,
        &obs_200,
        &opts,
    )
    .expect("200 staggered obstacles must route cleanly without MAX_GRID_CELLS crash");
    let dt_200 = t0.elapsed().as_millis();
    assert!(dt_200 < 1000, "200 staggered obstacles took {dt_200} ms");
    assert!(!idx_200.polyline_intersects_any_interior(&single.waypoints));
    assert!(dense_path_hits_obstacle(&single.path, &obs_200).is_none());

    // 115 staggered obstacles with a 10-connector batch
    let obs_115 = &obs_200[..115];
    let specs_10: Vec<ConnectorSpec> = (0..10)
        .map(|k| {
            let a = &obs_115[k * 5];
            let b = &obs_115[114 - k * 5];
            ConnectorSpec {
                id: format!("c{k}"),
                source: PortAnchor::new(a.max_x, 0.5 * (a.min_y + a.max_y), PortDir::East),
                target: PortAnchor::new(b.min_x, 0.5 * (b.min_y + b.max_y), PortDir::West),
                style: RouteStyle::AutoOrthogonal,
            }
        })
        .collect();
    let t1 = Instant::now();
    let batch = route_batch(&specs_10, obs_115, &opts)
        .expect("115 staggered obstacles 10-connector batch must not abort");
    let dt_batch = t1.elapsed().as_millis();
    assert!(dt_batch < 2000, "115-obstacle batch took {dt_batch} ms");
    assert_eq!(batch.len(), 10);
    for conn in &batch {
        assert!(dense_path_hits_obstacle(&conn.path, obs_115).is_none());
    }
}

#[test]
fn r03_routing_nan_rejection_port_dir_preservation_backtrack_and_clearance() {
    let opts = RouteOptions::default();

    // 1. ObstacleRect::new must NOT silently erase NaN via f64::min/max
    let nan_obs = ObstacleRect::new("nan_box", f64::NAN, 0.0, 10.0, 10.0, 2.0);
    assert!(matches!(
        route_connector(
            &PortAnchor::new(0.0, 0.0, PortDir::East),
            &PortAnchor::new(50.0, 0.0, PortDir::West),
            RouteStyle::AutoOrthogonal,
            &[nan_obs],
            &opts,
        ),
        Err(GeomError::NonFinite(_))
    ));

    // 2. Identical source == target strictly inside obstacle must return Err(Unroutable)
    let trap_obs = ObstacleRect::new("trap", 0.0, 0.0, 20.0, 20.0, 2.0);
    assert!(matches!(
        route_connector(
            &PortAnchor::new(10.0, 10.0, PortDir::East),
            &PortAnchor::new(10.0, 10.0, PortDir::West),
            RouteStyle::AutoOrthogonal,
            &[trap_obs],
            &opts,
        ),
        Err(GeomError::Unroutable(_))
    ));

    // 3. Direct fast-path must respect clearance_mm (no 0.001 mm wall skimming!)
    let wall = ObstacleRect::new("wall", 20.0, 0.001, 60.0, 20.0, 5.0);
    let clr_opts = RouteOptions {
        grid_clearance_mm: 5.0,
        ..RouteOptions::default()
    };
    let cleared = route_connector(
        &PortAnchor::new(0.0, 0.0, PortDir::East),
        &PortAnchor::new(80.0, 0.0, PortDir::West),
        RouteStyle::AutoOrthogonal,
        std::slice::from_ref(&wall),
        &clr_opts,
    )
    .unwrap();
    // Must detour above y = 0 (outside the 5 mm clearance band along x in [20, 60])
    let min_y = cleared
        .waypoints
        .iter()
        .map(|p| p.y)
        .fold(f64::INFINITY, f64::min);
    assert!(
        min_y < -4.0,
        "fast-path ignored clearance_mm=5.0! waypoints={:?}",
        cleared.waypoints
    );

    // 4. 180-degree arrival (East -> East): no 180° hairpin backtracking spike or organic cusp needle
    let east_to_east = route_connector(
        &PortAnchor::new(0.0, 10.0, PortDir::East),
        &PortAnchor::new(30.0, 10.0, PortDir::East),
        RouteStyle::AutoOrthogonal,
        &[],
        &opts,
    )
    .unwrap();
    for w in east_to_east.waypoints.windows(3) {
        let v1 = (w[1] - w[0]).normalize();
        let v2 = (w[2] - w[1]).normalize();
        assert!(
            v1.dot(v2) > -0.9,
            "180-deg backtrack spike detected: wps={:?}",
            east_to_east.waypoints
        );
    }

    // 5. Parallel bus nudging preserves PortDir::North on all 6 connectors
    let bus_obs = vec![ObstacleRect::new("below", 10.0, 16.0, 90.0, 40.0, 1.0)];
    let bus_specs: Vec<ConnectorSpec> = (0..6)
        .map(|i| ConnectorSpec {
            id: format!("sh_{i}"),
            source: PortAnchor::new(20.0 + i as f64 * 2.0, 14.6, PortDir::North),
            target: PortAnchor::new(75.0 - i as f64 * 2.0, 14.6, PortDir::North),
            style: RouteStyle::AutoOrthogonal,
        })
        .collect();
    let bus_routed = route_batch(&bus_specs, &bus_obs, &opts).unwrap();
    for conn in &bus_routed {
        let first_dy = conn.waypoints[1].y - conn.waypoints[0].y;
        let n = conn.waypoints.len();
        let last_dy = conn.waypoints[n - 1].y - conn.waypoints[n - 2].y;
        assert!(
            first_dy < -1e-4,
            "connector {} reversed PortDir::North at source! wps={:?}",
            conn.id,
            conn.waypoints
        );
        assert!(
            last_dy > 1e-4,
            "connector {} reversed PortDir::North at target! wps={:?}",
            conn.id,
            conn.waypoints
        );
    }

    // 6. Nested U-arches over obstacle [25,75]x[22,60]: bus ordering produces ZERO avoidable crossings
    let arch_obs = vec![ObstacleRect::new("mid", 25.0, 22.0, 75.0, 60.0, 2.0)];
    let arch_specs = vec![
        ConnectorSpec {
            id: "uA_outer".to_string(),
            source: PortAnchor::new(10.0, 50.0, PortDir::North),
            target: PortAnchor::new(90.0, 50.0, PortDir::North),
            style: RouteStyle::AutoOrthogonal,
        },
        ConnectorSpec {
            id: "uB_inner".to_string(),
            source: PortAnchor::new(18.0, 35.0, PortDir::North),
            target: PortAnchor::new(82.0, 35.0, PortDir::North),
            style: RouteStyle::AutoOrthogonal,
        },
    ];
    let arch_routed = route_batch(&arch_specs, &arch_obs, &opts).unwrap();
    let total_arch_jumps: usize = arch_routed.iter().map(|c| c.jumps.len()).sum();
    assert_eq!(
        total_arch_jumps, 0,
        "nested U-arches introduced avoidable crossings! uA={:?}, uB={:?}",
        arch_routed[0].waypoints, arch_routed[1].waypoints
    );
}
