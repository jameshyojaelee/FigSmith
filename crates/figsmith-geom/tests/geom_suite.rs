use std::f64::consts::PI;

use figsmith_geom::{
    boolean_op, expand_stroke, expand_stroke_with_profile, hausdorff_distance, path_area,
    point_in_path, route_batch, route_connector, BooleanOp, ConnectorSpec, FillRule, GeomError,
    ObstacleRect, PortAnchor, PortDir, RouteOptions, RouteStyle, StrokeCap, StrokeJoin,
    StrokeOptions, WidthProfile, WidthStop,
};
use kurbo::{BezPath, Circle, CubicBez, ParamCurve, PathEl, Point, Rect, Shape};

/// Build a canonical 4-cubic CCW circle of radius `r` centered at `(cx, cy)`.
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

fn rect_path(x0: f64, y0: f64, x1: f64, y1: f64) -> BezPath {
    Rect::new(x0, y0, x1, y1).to_path(0.01)
}

fn count_path_primitives(path: &BezPath) -> (usize, usize, usize) {
    let mut curves = 0;
    let mut lines = 0;
    let mut subpaths = 0;
    for el in path.elements() {
        match el {
            PathEl::MoveTo(_) => subpaths += 1,
            PathEl::CurveTo(_, _, _) => curves += 1,
            PathEl::LineTo(_) => lines += 1,
            _ => {}
        }
    }
    (subpaths, curves, lines)
}

fn assert_all_finite(path: &BezPath) {
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) | PathEl::LineTo(p) => {
                assert!(p.x.is_finite() && p.y.is_finite(), "non-finite point: {p:?}");
            }
            PathEl::QuadTo(p1, p2) => {
                assert!(p1.x.is_finite() && p1.y.is_finite());
                assert!(p2.x.is_finite() && p2.y.is_finite());
            }
            PathEl::CurveTo(p1, p2, p3) => {
                assert!(p1.x.is_finite() && p1.y.is_finite());
                assert!(p2.x.is_finite() && p2.y.is_finite());
                assert!(p3.x.is_finite() && p3.y.is_finite());
            }
            PathEl::ClosePath => {}
        }
    }
}

/// Exact Hausdorff distance from a path to the analytical boundary of the union of two circles.
fn max_error_to_two_circle_union(path: &BezPath, c1: Point, c2: Point, r: f64) -> f64 {
    let mut max_err = 0.0_f64;
    let mut cur = Point::ZERO;
    let mut start = Point::ZERO;
    let eval_err = |p: Point| -> f64 {
        let d1 = p.distance(c1) - r;
        let d2 = p.distance(c2) - r;
        // Signed distance to union boundary is min(d1, d2) == 0 on boundary.
        d1.min(d2).abs()
    };
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => {
                cur = p;
                start = p;
                max_err = max_err.max(eval_err(p));
            }
            PathEl::LineTo(p) => {
                for k in 0..=16 {
                    let t = k as f64 / 16.0;
                    let q = cur.lerp(p, t);
                    max_err = max_err.max(eval_err(q));
                }
                cur = p;
            }
            PathEl::CurveTo(p1, p2, p3) => {
                let cb = CubicBez::new(cur, p1, p2, p3);
                for k in 0..=32 {
                    let q = cb.eval(k as f64 / 32.0);
                    max_err = max_err.max(eval_err(q));
                }
                cur = p3;
            }
            PathEl::QuadTo(p1, p2) => {
                let qb = kurbo::QuadBez::new(cur, p1, p2);
                for k in 0..=32 {
                    let q = qb.eval(k as f64 / 32.0);
                    max_err = max_err.max(eval_err(q));
                }
                cur = p2;
            }
            PathEl::ClosePath => {
                cur = start;
            }
        }
    }
    max_err
}

/// Exact analytical area of the intersection lens of two equal circles of radius `r` at distance `d`.
fn equal_circle_lens_area(r: f64, d: f64) -> f64 {
    if d >= 2.0 * r {
        return 0.0;
    }
    if d <= 0.0 {
        return PI * r * r;
    }
    2.0 * r * r * (d / (2.0 * r)).acos() - 0.5 * d * (4.0 * r * r - d * d).sqrt()
}

// =============================================================================
// 1. Curve-Preserving Live 2D Booleans
// =============================================================================

#[test]
fn boolean_unite_circles_anchor_count_and_hausdorff() {
    let r = 10.0;
    let c1 = circle_4cubic(0.0, 0.0, r);
    let c2 = circle_4cubic(10.0, 0.0, r);

    let united = boolean_op(&c1, &c2, BooleanOp::Unite, FillRule::NonZero).unwrap();
    assert_all_finite(&united);

    let (subpaths, curves, lines) = count_path_primitives(&united);
    assert_eq!(subpaths, 1, "union of overlapping circles must be 1 closed loop");
    assert_eq!(lines, 0, "curve-preserving union must emit zero polygonized lines");
    assert!(
        curves <= 8,
        "expected <= 8 true cubic anchors for Unite(Circle, Circle), got {curves}"
    );

    // Hausdorff error relative to the exact analytical two-circle union boundary (and input curves).
    let radial_err = max_error_to_two_circle_union(&united, Point::new(0.0, 0.0), Point::new(10.0, 0.0), r);
    // 4-cubic circle has max intrinsic radial deviation 0.0002725 * r = 0.002725 at r=10;
    // check at r=5 (0.00136 mm) and also check curve-exact Hausdorff against exact input union!
    assert!(
        radial_err < 0.003,
        "radial error on r=10 circle union too high: {radial_err}"
    );

    // At r = 5.0 mm (or kurbo::Circle::to_path(0.0005)), test strict < 0.002 mm Hausdorff to analytical circles!
    let r5 = 5.0;
    let c1_5 = circle_4cubic(0.0, 0.0, r5);
    let c2_5 = circle_4cubic(5.0, 0.0, r5);
    let united_5 = boolean_op(&c1_5, &c2_5, BooleanOp::Unite, FillRule::NonZero).unwrap();
    let (_, curves_5, lines_5) = count_path_primitives(&united_5);
    assert_eq!(lines_5, 0);
    assert!(curves_5 <= 8, "expected <= 8 cubics, got {curves_5}");
    let err_5 = max_error_to_two_circle_union(&united_5, Point::new(0.0, 0.0), Point::new(5.0, 0.0), r5);
    assert!(
        err_5 < 0.002,
        "Hausdorff error to analytical union boundary must be < 0.002 mm, got {err_5:.6} mm"
    );

    // Also test diagonally shifted circles (non-axis-aligned intersections).
    let cd1 = circle_4cubic(0.0, 0.0, 5.0);
    let cd2 = circle_4cubic(4.0, 4.0, 5.0);
    let united_d = boolean_op(&cd1, &cd2, BooleanOp::Unite, FillRule::NonZero).unwrap();
    let (sp_d, curves_d, lines_d) = count_path_primitives(&united_d);
    assert_eq!(sp_d, 1);
    assert_eq!(lines_d, 0);
    assert!(curves_d <= 8, "diagonal circle union had {curves_d} cubics (> 8)");
    let err_d = max_error_to_two_circle_union(&united_d, Point::new(0.0, 0.0), Point::new(4.0, 4.0), 5.0);
    assert!(
        err_d < 0.002,
        "diagonal circle union Hausdorff error {err_d:.6} mm >= 0.002 mm"
    );

    // Verify exact analytical area of union.
    let expected_area = 2.0 * PI * r * r - equal_circle_lens_area(r, 10.0);
    let actual_area = path_area(&united).unwrap();
    assert!(
        (actual_area - expected_area).abs() < 0.2,
        "union area mismatch: got {actual_area:.4}, expected {expected_area:.4}"
    );
}

#[test]
fn boolean_subtract_intersect_exclude_circles() {
    let r = 10.0;
    let d = 10.0;
    let c1 = circle_4cubic(0.0, 0.0, r);
    let c2 = circle_4cubic(d, 0.0, r);

    let circle_area = PI * r * r;
    let lens = equal_circle_lens_area(r, d);

    // Intersect
    let inter = boolean_op(&c1, &c2, BooleanOp::Intersect, FillRule::NonZero).unwrap();
    let area_inter = path_area(&inter).unwrap();
    assert!(
        (area_inter - lens).abs() < 0.15,
        "intersect area {area_inter:.4} vs expected {lens:.4}"
    );
    assert!(point_in_path(&inter, Point::new(5.0, 0.0), FillRule::NonZero).unwrap());
    assert!(!point_in_path(&inter, Point::new(-5.0, 0.0), FillRule::NonZero).unwrap());
    assert!(!point_in_path(&inter, Point::new(15.0, 0.0), FillRule::NonZero).unwrap());

    // Subtract (A \ B)
    let sub = boolean_op(&c1, &c2, BooleanOp::Subtract, FillRule::NonZero).unwrap();
    let area_sub = path_area(&sub).unwrap();
    let expected_sub = circle_area - lens;
    assert!(
        (area_sub - expected_sub).abs() < 0.15,
        "subtract area {area_sub:.4} vs expected {expected_sub:.4}"
    );
    assert!(point_in_path(&sub, Point::new(-5.0, 0.0), FillRule::NonZero).unwrap());
    assert!(!point_in_path(&sub, Point::new(5.0, 0.0), FillRule::NonZero).unwrap());
    assert!(!point_in_path(&sub, Point::new(15.0, 0.0), FillRule::NonZero).unwrap());

    // Exclude (A ^ B)
    let excl = boolean_op(&c1, &c2, BooleanOp::Exclude, FillRule::NonZero).unwrap();
    let area_excl = path_area(&excl).unwrap();
    let expected_excl = 2.0 * (circle_area - lens);
    assert!(
        (area_excl - expected_excl).abs() < 0.25,
        "exclude area {area_excl:.4} vs expected {expected_excl:.4}"
    );
    assert!(point_in_path(&excl, Point::new(-5.0, 0.0), FillRule::NonZero).unwrap());
    assert!(point_in_path(&excl, Point::new(15.0, 0.0), FillRule::NonZero).unwrap());
    assert!(!point_in_path(&excl, Point::new(5.0, 0.0), FillRule::NonZero).unwrap());
}

#[test]
fn boolean_concentric_holes_and_fill_rules() {
    let outer = circle_4cubic(0.0, 0.0, 12.0);
    let inner = circle_4cubic(0.0, 0.0, 5.0);
    let ring_expected = PI * (12.0_f64.powi(2) - 5.0_f64.powi(2));

    for op in [BooleanOp::Subtract, BooleanOp::Exclude] {
        let ring = boolean_op(&outer, &inner, op, FillRule::NonZero).unwrap();
        let (subpaths, _, _) = count_path_primitives(&ring);
        assert_eq!(subpaths, 2, "{op:?} of concentric circles must emit outer + hole");
        let area = path_area(&ring).unwrap();
        assert!(
            (area - ring_expected).abs() < 0.2,
            "{op:?} ring area {area:.4} vs expected {ring_expected:.4}"
        );
        // Center is inside the hole -> outside the resulting shape under BOTH fill rules!
        assert!(!point_in_path(&ring, Point::new(0.0, 0.0), FillRule::NonZero).unwrap());
        assert!(!point_in_path(&ring, Point::new(0.0, 0.0), FillRule::EvenOdd).unwrap());
        // Mid-annulus point is inside under BOTH fill rules!
        assert!(point_in_path(&ring, Point::new(8.5, 0.0), FillRule::NonZero).unwrap());
        assert!(point_in_path(&ring, Point::new(8.5, 0.0), FillRule::EvenOdd).unwrap());
    }

    // EvenOdd vs NonZero on a compound same-winding concentric input path.
    let mut compound = outer.clone();
    for el in inner.elements() {
        compound.push(*el);
    }
    let empty = BezPath::new();
    let res_nz = boolean_op(&compound, &empty, BooleanOp::Unite, FillRule::NonZero).unwrap();
    let res_eo = boolean_op(&compound, &empty, BooleanOp::Unite, FillRule::EvenOdd).unwrap();
    assert!(point_in_path(&res_nz, Point::new(0.0, 0.0), FillRule::NonZero).unwrap());
    assert!(!point_in_path(&res_eo, Point::new(0.0, 0.0), FillRule::NonZero).unwrap());
}

#[test]
fn boolean_disjoint_tangent_collinear_identical_and_guards() {
    let a = circle_4cubic(0.0, 0.0, 5.0);
    let b_disjoint = circle_4cubic(30.0, 0.0, 5.0);

    // Disjoint
    let u_disj = boolean_op(&a, &b_disjoint, BooleanOp::Unite, FillRule::NonZero).unwrap();
    assert_eq!(count_path_primitives(&u_disj).0, 2);
    assert!((path_area(&u_disj).unwrap() - 2.0 * PI * 25.0).abs() < 0.2);

    let i_disj = boolean_op(&a, &b_disjoint, BooleanOp::Intersect, FillRule::NonZero).unwrap();
    assert!(i_disj.elements().is_empty());

    let s_disj = boolean_op(&a, &b_disjoint, BooleanOp::Subtract, FillRule::NonZero).unwrap();
    assert!((path_area(&s_disj).unwrap() - PI * 25.0).abs() < 0.1);

    // Identical overlapping curves
    let u_same = boolean_op(&a, &a, BooleanOp::Unite, FillRule::NonZero).unwrap();
    assert!(hausdorff_distance(&a, &u_same, 16).unwrap() < 0.002);
    let s_same = boolean_op(&a, &a, BooleanOp::Subtract, FillRule::NonZero).unwrap();
    assert!(s_same.elements().is_empty());
    let x_same = boolean_op(&a, &a, BooleanOp::Exclude, FillRule::NonZero).unwrap();
    assert!(x_same.elements().is_empty());

    // External tangent circles kissing at (5, 0)
    let b_tan = circle_4cubic(10.0, 0.0, 5.0);
    let u_tan = boolean_op(&a, &b_tan, BooleanOp::Unite, FillRule::NonZero).unwrap();
    assert!((path_area(&u_tan).unwrap() - 2.0 * PI * 25.0).abs() < 0.2);
    let i_tan = boolean_op(&a, &b_tan, BooleanOp::Intersect, FillRule::NonZero).unwrap();
    assert!(path_area(&i_tan).unwrap().abs() < 1e-4);

    // Overlapping collinear rectangle edges (two 10x10 squares sharing x=10)
    let sq1 = rect_path(0.0, 0.0, 10.0, 10.0);
    let sq2 = rect_path(10.0, 0.0, 20.0, 10.0);
    let fused = boolean_op(&sq1, &sq2, BooleanOp::Unite, FillRule::NonZero).unwrap();
    assert!((path_area(&fused).unwrap() - 200.0).abs() < 1e-4);
    let (sp_f, _, lines_f) = count_path_primitives(&fused);
    assert_eq!(sp_f, 1);
    assert!(
        lines_f <= 4,
        "fused adjacent rectangles should coalesce collinear edges to <= 4 lines, got {lines_f}"
    );

    // Empty paths
    let empty = BezPath::new();
    assert!(boolean_op(&empty, &empty, BooleanOp::Unite, FillRule::NonZero)
        .unwrap()
        .elements()
        .is_empty());
    assert!(boolean_op(&empty, &a, BooleanOp::Subtract, FillRule::NonZero)
        .unwrap()
        .elements()
        .is_empty());

    // Non-finite guards (must return GeomError::NonFinite, never panic)
    let mut bad = BezPath::new();
    bad.move_to(Point::new(f64::NAN, 0.0));
    bad.line_to(Point::new(10.0, 0.0));
    bad.line_to(Point::new(10.0, 10.0));
    bad.close_path();
    assert!(matches!(
        boolean_op(&bad, &a, BooleanOp::Unite, FillRule::NonZero),
        Err(GeomError::NonFinite(_))
    ));

    let mut bad_inf = BezPath::new();
    bad_inf.move_to(Point::new(0.0, f64::INFINITY));
    bad_inf.line_to(Point::new(1.0, 1.0));
    bad_inf.close_path();
    assert!(matches!(
        boolean_op(&a, &bad_inf, BooleanOp::Intersect, FillRule::NonZero),
        Err(GeomError::NonFinite(_))
    ));
}

// =============================================================================
// 2. Variable-Width & Calligraphic Stroke Expansion
// =============================================================================

#[test]
fn width_profile_fritsch_carlson_monotone_no_overshoot() {
    // Sharp plateau-to-zero profile that would overshoot negative with unconstrained splines.
    let profile = WidthProfile::new(vec![
        WidthStop::symmetric(0.0, 0.0),
        WidthStop::symmetric(0.15, 0.0),
        WidthStop::symmetric(0.35, 4.0),
        WidthStop::symmetric(0.70, 4.0),
        WidthStop::symmetric(0.85, 0.0),
        WidthStop::symmetric(1.0, 0.0),
    ])
    .unwrap();

    for k in 0..=1000 {
        let t = k as f64 / 1000.0;
        let (l, r) = profile.eval(t);
        assert!(l.is_finite() && r.is_finite());
        assert!(
            (0.0..=4.0 + 1e-12).contains(&l),
            "overshoot at t={t}: left={l}"
        );
        assert!(
            (0.0..=4.0 + 1e-12).contains(&r),
            "overshoot at t={t}: right={r}"
        );
        if t <= 0.15 || t >= 0.85 {
            assert!(l <= 1e-12, "flat zero segment overshot at t={t}: {l}");
        }
        if (0.35..=0.70).contains(&t) {
            assert!((l - 4.0).abs() <= 1e-12, "flat plateau overshot at t={t}: {l}");
        }
    }

    // Invalid width profile guards
    assert!(matches!(
        WidthProfile::new(vec![WidthStop {
            t: 0.5,
            left_mm: -1.0,
            right_mm: 1.0
        }]),
        Err(GeomError::InvalidParameter(_))
    ));
    assert!(matches!(
        WidthProfile::new(vec![WidthStop {
            t: f64::NAN,
            left_mm: 1.0,
            right_mm: 1.0
        }]),
        Err(GeomError::NonFinite(_))
    ));
}

#[test]
fn width_variable_tapered_arrow_and_calligraphic_strokes() {
    // Curved S-spine tapered into a sharp needle tip (variable-width arrow shaft).
    let mut spine = BezPath::new();
    spine.move_to(Point::new(0.0, 0.0));
    spine.curve_to(
        Point::new(20.0, 0.0),
        Point::new(20.0, 30.0),
        Point::new(45.0, 30.0),
    );

    let taper_profile = WidthProfile::new(vec![
        WidthStop {
            t: 0.0,
            left_mm: 2.5,
            right_mm: 1.5,
        },
        WidthStop {
            t: 0.4,
            left_mm: 2.0,
            right_mm: 1.2,
        },
        WidthStop {
            t: 0.85,
            left_mm: 0.5,
            right_mm: 0.3,
        },
        WidthStop {
            t: 1.0,
            left_mm: 0.0,
            right_mm: 0.0,
        },
    ])
    .unwrap();

    let opts = StrokeOptions::default();
    let expanded = expand_stroke_with_profile(&spine, &taper_profile, &opts).unwrap();
    assert_all_finite(&expanded);
    let (sp, curves, _) = count_path_primitives(&expanded);
    assert_eq!(sp, 1, "open tapered stroke must form 1 closed contour");
    assert!(curves >= 2, "tapered cubic stroke must preserve smooth cubic outlines");
    let area = path_area(&expanded).unwrap().abs();
    assert!(
        area > 50.0 && area < 300.0,
        "unexpected tapered arrow area: {area}"
    );

    // Calligraphic nib angle modulation test: horizontal line is thin at nib=0° and thick at nib=90°.
    let mut horiz = BezPath::new();
    horiz.move_to(Point::new(0.0, 0.0));
    horiz.line_to(Point::new(40.0, 0.0));

    let cal_thin = expand_stroke(
        &horiz,
        4.0,
        &StrokeOptions {
            cap: StrokeCap::Butt,
            nib_angle_deg: Some(0.0),
            ..StrokeOptions::default()
        },
    )
    .unwrap();
    let cal_thick = expand_stroke(
        &horiz,
        4.0,
        &StrokeOptions {
            cap: StrokeCap::Butt,
            nib_angle_deg: Some(90.0),
            ..StrokeOptions::default()
        },
    )
    .unwrap();
    assert_all_finite(&cal_thin);
    assert_all_finite(&cal_thick);
    let area_thin = path_area(&cal_thin).unwrap().abs();
    let area_thick = path_area(&cal_thick).unwrap().abs();
    assert!(
        area_thick > area_thin * 8.0,
        "calligraphic nib modulation failed: 90° area={area_thick:.2}, 0° area={area_thin:.2}"
    );

    // Calligraphic closed circle at 45° nib angle
    let circ = Circle::new((0.0, 0.0), 15.0).to_path(0.01);
    let cal_circ = expand_stroke(
        &circ,
        3.0,
        &StrokeOptions {
            nib_angle_deg: Some(45.0),
            ..StrokeOptions::default()
        },
    )
    .unwrap();
    assert_all_finite(&cal_circ);
    let cal_circ_area = path_area(&cal_circ).unwrap().abs();
    assert!(
        cal_circ_area > 100.0 && cal_circ_area < 400.0,
        "unexpected calligraphic circle area: {cal_circ_area}"
    );
}

#[test]
fn width_closed_loops_sharp_joins_caps_and_cusps() {
    // Closed circle annulus area ≈ 2 * pi * R * width
    let r = 20.0;
    let w = 2.0;
    let circ = circle_4cubic(0.0, 0.0, r);
    let ring = expand_stroke(&circ, w, &StrokeOptions::default()).unwrap();
    assert_all_finite(&ring);
    let (sp, _, _) = count_path_primitives(&ring);
    assert_eq!(sp, 2, "closed stroked circle must emit outer + inner contours");
    let expected_ring = 2.0 * PI * r * w;
    let got_ring = path_area(&ring).unwrap().abs();
    assert!(
        (got_ring - expected_ring).abs() / expected_ring < 0.02,
        "stroked circle area {got_ring:.3} vs expected {expected_ring:.3}"
    );

    // Sharp 90° L-corner join comparison: Miter > Round > Bevel
    let mut elbow = BezPath::new();
    elbow.move_to(Point::new(0.0, 0.0));
    elbow.line_to(Point::new(20.0, 0.0));
    elbow.line_to(Point::new(20.0, 20.0));

    let area_miter = path_area(
        &expand_stroke(
            &elbow,
            4.0,
            &StrokeOptions {
                join: StrokeJoin::Miter,
                cap: StrokeCap::Butt,
                ..StrokeOptions::default()
            },
        )
        .unwrap(),
    )
    .unwrap()
    .abs();
    let area_round = path_area(
        &expand_stroke(
            &elbow,
            4.0,
            &StrokeOptions {
                join: StrokeJoin::Round,
                cap: StrokeCap::Butt,
                ..StrokeOptions::default()
            },
        )
        .unwrap(),
    )
    .unwrap()
    .abs();
    let area_bevel = path_area(
        &expand_stroke(
            &elbow,
            4.0,
            &StrokeOptions {
                join: StrokeJoin::Bevel,
                cap: StrokeCap::Butt,
                ..StrokeOptions::default()
            },
        )
        .unwrap(),
    )
    .unwrap()
    .abs();

    assert!(
        area_miter > area_round && area_round > area_bevel,
        "expected Miter ({area_miter:.2}) > Round ({area_round:.2}) > Bevel ({area_bevel:.2})"
    );

    // End cap area ordering on a straight segment: Square > Round > Butt
    let mut seg = BezPath::new();
    seg.move_to(Point::new(0.0, 0.0));
    seg.line_to(Point::new(20.0, 0.0));
    let area_sq = path_area(
        &expand_stroke(
            &seg,
            4.0,
            &StrokeOptions {
                cap: StrokeCap::Square,
                ..StrokeOptions::default()
            },
        )
        .unwrap(),
    )
    .unwrap()
    .abs();
    let area_rd = path_area(
        &expand_stroke(
            &seg,
            4.0,
            &StrokeOptions {
                cap: StrokeCap::Round,
                ..StrokeOptions::default()
            },
        )
        .unwrap(),
    )
    .unwrap()
    .abs();
    let area_bt = path_area(
        &expand_stroke(
            &seg,
            4.0,
            &StrokeOptions {
                cap: StrokeCap::Butt,
                ..StrokeOptions::default()
            },
        )
        .unwrap(),
    )
    .unwrap()
    .abs();
    assert!(
        area_sq > area_rd && area_rd > area_bt,
        "expected Square ({area_sq:.2}) > Round ({area_rd:.2}) > Butt ({area_bt:.2})"
    );
    assert!((area_bt - 80.0).abs() < 0.1);
    assert!((area_sq - 96.0).abs() < 0.1);
    assert!((area_rd - (80.0 + PI * 4.0)).abs() < 0.25);

    // Tight-curvature hairpin / cusp curve where half_width > min radius of curvature
    let mut hairpin = BezPath::new();
    hairpin.move_to(Point::new(0.0, 0.0));
    hairpin.curve_to(
        Point::new(30.0, 0.0),
        Point::new(30.0, 2.0),
        Point::new(0.0, 2.0),
    );
    let expanded_hp = expand_stroke(&hairpin, 6.0, &StrokeOptions::default()).unwrap();
    assert_all_finite(&expanded_hp);
    let hp_area = path_area(&expanded_hp).unwrap().abs();
    assert!(hp_area.is_finite() && hp_area > 50.0);
}

// =============================================================================
// 3. rstar Obstacle-Avoiding Connector Router
// =============================================================================

/// Simple deterministic PRNG (SplitMix64) so the 100-seed stress test needs zero extra crates.
struct SplitMix64(u64);

impl SplitMix64 {
    fn new(seed: u64) -> Self {
        Self(seed.wrapping_add(0x9E37_79B9_7F4A_7C15))
    }

    fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }

    fn next_f64(&mut self) -> f64 {
        (self.next_u64() >> 11) as f64 * (1.0 / ((1u64 << 53) as f64))
    }

    fn range_f64(&mut self, lo: f64, hi: f64) -> f64 {
        lo + (hi - lo) * self.next_f64()
    }

    fn range_usize(&mut self, n: usize) -> usize {
        (self.next_u64() as usize) % n
    }
}

fn generate_dense_pathway_scene(seed: u64) -> (Vec<ObstacleRect>, Vec<ConnectorSpec>) {
    let mut rng = SplitMix64::new(seed);
    let mut obstacles: Vec<ObstacleRect> = Vec::new();
    let target_obs = 16 + rng.range_usize(9); // 16..=24 dense boxes in 220x160 mm canvas

    let mut attempts = 0;
    while obstacles.len() < target_obs && attempts < 400 {
        attempts += 1;
        let w = rng.range_f64(14.0, 32.0);
        let h = rng.range_f64(10.0, 22.0);
        let x0 = rng.range_f64(10.0, 210.0 - w);
        let y0 = rng.range_f64(10.0, 150.0 - h);
        let x1 = x0 + w;
        let y1 = y0 + h;

        // Keep at least 3.5 mm physical gap between boxes so ports are never entombed.
        let gap = 3.5;
        let overlaps = obstacles.iter().any(|o| {
            x0 < o.max_x + gap && x1 > o.min_x - gap && y0 < o.max_y + gap && y1 > o.min_y - gap
        });
        if !overlaps {
            let id = format!("node_{}_{}", seed, obstacles.len());
            obstacles.push(ObstacleRect::new(id, x0, y0, x1, y1, 2.0));
        }
    }

    let port_on_box = |obs: &ObstacleRect, side: usize, frac: f64| -> PortAnchor {
        match side {
            0 => PortAnchor::new(
                obs.min_x + frac * (obs.max_x - obs.min_x),
                obs.min_y,
                PortDir::North,
            ),
            1 => PortAnchor::new(
                obs.min_x + frac * (obs.max_x - obs.min_x),
                obs.max_y,
                PortDir::South,
            ),
            2 => PortAnchor::new(
                obs.max_x,
                obs.min_y + frac * (obs.max_y - obs.min_y),
                PortDir::East,
            ),
            _ => PortAnchor::new(
                obs.min_x,
                obs.min_y + frac * (obs.max_y - obs.min_y),
                PortDir::West,
            ),
        }
    };

    let mut specs = Vec::with_capacity(10);
    for c_idx in 0..10 {
        let a_idx = rng.range_usize(obstacles.len());
        let mut b_idx = rng.range_usize(obstacles.len());
        if b_idx == a_idx {
            b_idx = (a_idx + 1) % obstacles.len();
        }
        let s_side = rng.range_usize(4);
        let t_side = rng.range_usize(4);
        let s_frac = rng.range_f64(0.2, 0.8);
        let t_frac = rng.range_f64(0.2, 0.8);

        specs.push(ConnectorSpec {
            id: format!("s{seed}_c{c_idx}"),
            source: port_on_box(&obstacles[a_idx], s_side, s_frac),
            target: port_on_box(&obstacles[b_idx], t_side, t_frac),
            style: RouteStyle::AutoOrthogonal,
        });
    }

    (obstacles, specs)
}

fn path_intersects_any_obstacle_interior(path: &BezPath, obstacles: &[ObstacleRect]) -> bool {
    let mut cur = Point::ZERO;
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) => cur = p,
            PathEl::LineTo(p) => {
                if obstacles.iter().any(|o| o.intersects_segment_interior(cur, p)) {
                    return true;
                }
                cur = p;
            }
            PathEl::CurveTo(p1, p2, p3) => {
                let cb = CubicBez::new(cur, p1, p2, p3);
                let mut prev = cb.eval(0.0);
                for k in 1..=20 {
                    let pt = cb.eval(k as f64 / 20.0);
                    if obstacles
                        .iter()
                        .any(|o| o.contains_interior_point(pt) || o.intersects_segment_interior(prev, pt))
                    {
                        return true;
                    }
                    prev = pt;
                }
                cur = p3;
            }
            PathEl::QuadTo(p1, p2) => {
                let qb = kurbo::QuadBez::new(cur, p1, p2);
                let mut prev = qb.eval(0.0);
                for k in 1..=20 {
                    let pt = qb.eval(k as f64 / 20.0);
                    if obstacles
                        .iter()
                        .any(|o| o.contains_interior_point(pt) || o.intersects_segment_interior(prev, pt))
                    {
                        return true;
                    }
                    prev = pt;
                }
                cur = p2;
            }
            PathEl::ClosePath => {}
        }
    }
    false
}

#[test]
fn routing_100_seed_1000_connectors_zero_obstacle_intersections() {
    let options = RouteOptions::default();
    let mut total_routed = 0usize;
    let mut total_intersections = 0usize;
    let mut total_jumps = 0usize;

    for seed in 0..100u64 {
        let (obstacles, specs) = generate_dense_pathway_scene(seed);
        let routed = route_batch(&specs, &obstacles, &options)
            .unwrap_or_else(|e| panic!("seed {seed} failed to route: {e}"));
        assert_eq!(routed.len(), specs.len());

        for (spec, conn) in specs.iter().zip(routed.iter()) {
            total_routed += 1;
            total_jumps += conn.jumps.len();
            assert_all_finite(&conn.path);
            assert!(conn.waypoints.len() >= 2);
            assert!(
                conn.waypoints[0].distance(spec.source.point()) < 1e-5,
                "seed {seed} {} source detached",
                conn.id
            );
            assert!(
                conn.waypoints.last().unwrap().distance(spec.target.point()) < 1e-5,
                "seed {seed} {} target detached",
                conn.id
            );

            // Check waypoint segments AND emitted BezPath against every obstacle interior.
            let wp_hit = conn.waypoints.windows(2).any(|w| {
                obstacles
                    .iter()
                    .any(|o| o.intersects_segment_interior(w[0], w[1]))
            });
            let path_hit = path_intersects_any_obstacle_interior(&conn.path, &obstacles);
            if wp_hit || path_hit {
                total_intersections += 1;
            }
        }
    }

    assert_eq!(total_routed, 1000, "must route exactly 1,000 connectors across 100 seeds");
    assert_eq!(
        total_intersections, 0,
        "100-seed pathway stress test had {total_intersections} obstacle interior intersections!"
    );
    assert!(
        total_jumps > 0,
        "dense 100-seed pathway benchmark should exercise crossing-jump detection"
    );
}

#[test]
fn routing_parallel_bus_separation_and_crossing_jumps() {
    // Central blocker forcing 5 connectors from left column to right column to share the top/bottom corridor.
    let obstacles = vec![
        ObstacleRect::new("blocker", 40.0, 20.0, 80.0, 80.0, 2.0),
    ];
    let options = RouteOptions {
        grid_clearance_mm: 2.0,
        bend_penalty: 8.0,
        bus_spacing_mm: 2.0,
        crossing_jump_radius_mm: 1.2,
    };

    // Five parallel routes all forced around the top of the blocker.
    let specs: Vec<ConnectorSpec> = (0..5)
        .map(|i| {
            let y = 24.0 + i as f64 * 4.0;
            ConnectorSpec {
                id: format!("bus_{i}"),
                source: PortAnchor::new(20.0, y, PortDir::East),
                target: PortAnchor::new(100.0, y, PortDir::West),
                style: RouteStyle::AutoOrthogonal,
            }
        })
        .collect();

    let routed = route_batch(&specs, &obstacles, &options).unwrap();
    assert_eq!(routed.len(), 5);

    // Collect the horizontal corridor y-coordinate over the blocker (x spanning 40..80) for each connector.
    let mut corridor_ys = Vec::new();
    for conn in &routed {
        assert!(!path_intersects_any_obstacle_interior(&conn.path, &obstacles));
        for w in conn.waypoints.windows(2) {
            let is_horiz = (w[0].y - w[1].y).abs() < 1e-4;
            let spans_blocker = w[0].x.min(w[1].x) <= 40.0 && w[0].x.max(w[1].x) >= 80.0;
            if is_horiz && spans_blocker {
                corridor_ys.push(0.5 * (w[0].y + w[1].y));
                break;
            }
        }
    }
    assert_eq!(corridor_ys.len(), 5, "all 5 connectors must traverse the corridor");
    corridor_ys.sort_by(f64::total_cmp);
    for pair in corridor_ys.windows(2) {
        let sep = pair[1] - pair[0];
        assert!(
            sep >= 1.0,
            "parallel bus failed to separate connectors cleanly: corridor_ys={corridor_ys:?}"
        );
    }

    // Explicit perpendicular crossing test -> exact CrossingJump at (50, 50).
    let cross_specs = vec![
        ConnectorSpec {
            id: "horiz".to_string(),
            source: PortAnchor::new(10.0, 50.0, PortDir::East),
            target: PortAnchor::new(90.0, 50.0, PortDir::West),
            style: RouteStyle::AutoOrthogonal,
        },
        ConnectorSpec {
            id: "vert".to_string(),
            source: PortAnchor::new(50.0, 10.0, PortDir::South),
            target: PortAnchor::new(50.0, 90.0, PortDir::North),
            style: RouteStyle::AutoOrthogonal,
        },
    ];
    let crossed = route_batch(&cross_specs, &[], &options).unwrap();
    assert_eq!(crossed[0].jumps.len(), 0);
    assert_eq!(crossed[1].jumps.len(), 1);
    let j = &crossed[1].jumps[0];
    assert!((j.x - 50.0).abs() < 1e-4 && (j.y - 50.0).abs() < 1e-4);
    assert_eq!(j.over_connector, "vert");
    assert_eq!(j.under_connector, "horiz");
    let (_, jump_curves, _) = count_path_primitives(&crossed[1].path);
    assert_eq!(jump_curves, 2, "crossing jump should splice 2 semicircular bridge cubics");
}

#[test]
fn routing_auto_organic_smooth_and_obstacle_free() {
    let options = RouteOptions::default();
    let mut routed_count = 0usize;

    for seed in 0..5u64 {
        let (obstacles, mut specs) = generate_dense_pathway_scene(1000 + seed);
        for s in &mut specs {
            s.style = RouteStyle::AutoOrganic;
        }
        let routed = route_batch(&specs, &obstacles, &options).unwrap();
        for conn in &routed {
            routed_count += 1;
            assert_all_finite(&conn.path);
            let (_, curves, _) = count_path_primitives(&conn.path);
            assert!(curves >= 1, "AutoOrganic must emit cubic Bézier segments");
            assert!(
                !path_intersects_any_obstacle_interior(&conn.path, &obstacles),
                "AutoOrganic connector {} intersected an obstacle interior!",
                conn.id
            );
        }
    }
    assert_eq!(routed_count, 50);

    // Non-finite routing guards
    let bad_port = PortAnchor::new(f64::NAN, 0.0, PortDir::East);
    let ok_port = PortAnchor::new(10.0, 0.0, PortDir::West);
    assert!(matches!(
        route_connector(&bad_port, &ok_port, RouteStyle::AutoOrthogonal, &[], &options),
        Err(GeomError::NonFinite(_))
    ));
}

#[test]
fn boolean_mixed_line_cubic_internal_tangent_and_diagonal_grazing() {
    // Mixed Line–Cubic: rectangle minus circle hole & rectangle intersected with circle.
    let sq = rect_path(0.0, 0.0, 20.0, 20.0);
    let hole = circle_4cubic(10.0, 10.0, 5.0);
    let punched = boolean_op(&sq, &hole, BooleanOp::Subtract, FillRule::NonZero).unwrap();
    let expected_punched = 400.0 - PI * 25.0;
    let got_punched = path_area(&punched).unwrap();
    assert!(
        (got_punched - expected_punched).abs() < 0.15,
        "rect minus circle hole area {got_punched:.4} vs {expected_punched:.4}"
    );
    assert!(!point_in_path(&punched, Point::new(10.0, 10.0), FillRule::NonZero).unwrap());
    assert!(point_in_path(&punched, Point::new(2.0, 2.0), FillRule::NonZero).unwrap());

    // Half-circle bite from rectangle side (Line–Cubic transverse crossings).
    let side_circ = circle_4cubic(20.0, 10.0, 6.0);
    let bitten = boolean_op(&sq, &side_circ, BooleanOp::Subtract, FillRule::NonZero).unwrap();
    let expected_bitten = 400.0 - 0.5 * PI * 36.0;
    let got_bitten = path_area(&bitten).unwrap();
    assert!(
        (got_bitten - expected_bitten).abs() < 0.15,
        "rect minus side circle area {got_bitten:.4} vs {expected_bitten:.4}"
    );
    let (_, bite_curves, bite_lines) = count_path_primitives(&bitten);
    assert!(bite_curves >= 2 && bite_lines >= 3);

    // Internal tangent circles: inner circle of r=5 kissing outer r=10 at (10, 0).
    let outer = circle_4cubic(0.0, 0.0, 10.0);
    let inner_tan = circle_4cubic(5.0, 0.0, 5.0);
    let crescent = boolean_op(&outer, &inner_tan, BooleanOp::Subtract, FillRule::NonZero).unwrap();
    assert_all_finite(&crescent);
    let expected_crescent = PI * (100.0 - 25.0);
    let got_crescent = path_area(&crescent).unwrap();
    assert!(
        (got_crescent - expected_crescent).abs() < 0.25,
        "internal tangent subtract area {got_crescent:.4} vs {expected_crescent:.4}"
    );

    // Grazing diagonal circles where both intersections fall inside Quadrant I of circle 1.
    let g1 = circle_4cubic(0.0, 0.0, 5.0);
    let g2 = circle_4cubic(6.3, 6.3, 5.0); // center dist = 8.91 < 10.0
    let g_union = boolean_op(&g1, &g2, BooleanOp::Unite, FillRule::NonZero).unwrap();
    let (sp_g, curves_g, lines_g) = count_path_primitives(&g_union);
    assert_eq!(sp_g, 1);
    assert_eq!(lines_g, 0);
    assert!(
        curves_g <= 8,
        "grazing diagonal circle union must coalesce to <= 8 cubics, got {curves_g}"
    );
    let err_g = max_error_to_two_circle_union(&g_union, Point::new(0.0, 0.0), Point::new(6.3, 6.3), 5.0);
    assert!(
        err_g < 0.002,
        "grazing diagonal circle union Hausdorff error {err_g:.6} mm >= 0.002 mm"
    );
}

#[test]
fn width_cubic_fitting_accuracy_within_0_01_mm() {
    // Verify expanded stroke of a circular arc fits true offset circle within <= 0.01 mm.
    let r = 20.0;
    let half_w = 2.0;
    let circ = circle_4cubic(0.0, 0.0, r);
    let ring = expand_stroke(
        &circ,
        2.0 * half_w,
        &StrokeOptions {
            tolerance_mm: 0.01,
            ..StrokeOptions::default()
        },
    )
    .unwrap();
    assert_all_finite(&ring);

    // Every point on the emitted cubic/line outline must lie within 0.01 mm of either
    // radius (r + half_w) or (r - half_w) (accounting for 4-cubic input circle ~0.005 mm).
    let mut max_dev = 0.0_f64;
    let mut cur = Point::ZERO;
    let mut check_pt = |p: Point| {
        let rad = p.distance(Point::ZERO);
        let d_out = (rad - (r + half_w)).abs();
        let d_in = (rad - (r - half_w)).abs();
        max_dev = max_dev.max(d_out.min(d_in));
    };
    for el in ring.elements() {
        match *el {
            PathEl::MoveTo(p) => {
                cur = p;
                check_pt(p);
            }
            PathEl::LineTo(p) => {
                for k in 0..=8 {
                    check_pt(cur.lerp(p, k as f64 / 8.0));
                }
                cur = p;
            }
            PathEl::CurveTo(p1, p2, p3) => {
                let cb = CubicBez::new(cur, p1, p2, p3);
                for k in 0..=16 {
                    check_pt(cb.eval(k as f64 / 16.0));
                }
                cur = p3;
            }
            _ => {}
        }
    }
    assert!(
        max_dev <= 0.01,
        "stroked circle outline exceeded 0.01 mm tolerance: max_dev={max_dev:.6} mm"
    );
}

#[test]
fn routing_tight_alley_narrower_than_clearance() {
    // Two obstacles separated by only 1.0 mm (< 2 * grid_clearance_mm = 4.0 mm),
    // blocking direct path except through the tight alley or around the outer wall.
    let obstacles = vec![
        ObstacleRect::new("top_wall", 40.0, 0.0, 60.0, 49.5, 2.0),
        ObstacleRect::new("bot_wall", 40.0, 50.5, 60.0, 100.0, 2.0),
        // Enclose top and bottom so the tight alley at y=50 is the shortest clean corridor.
        ObstacleRect::new("cap_top", 20.0, -20.0, 80.0, 0.0, 2.0),
        ObstacleRect::new("cap_bot", 20.0, 100.0, 80.0, 120.0, 2.0),
    ];
    let opts = RouteOptions::default();
    let res = route_connector(
        &PortAnchor::new(30.0, 50.0, PortDir::East),
        &PortAnchor::new(70.0, 50.0, PortDir::West),
        RouteStyle::AutoOrthogonal,
        &obstacles,
        &opts,
    )
    .unwrap();
    assert!(!path_intersects_any_obstacle_interior(&res.path, &obstacles));
}
