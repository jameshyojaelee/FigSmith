//! Wave B Worker W2-B comprehensive regression & verification suite covering:
//! - `data_plot.rs` (C1-F01..F03, C1-M02..M06, C5)
//! - `bio_typeset.rs` & `typeset.rs` (R05 F-01, F-02, M-01, M-02, m-01)
//! - `salience.rs` (R05 F-03, F-04, M-08)
//! - `editorial_shaders.rs` (R05 M-03, m-02)

use figsmith_core::auditor::{audit, AuditInputs, Rule, Target};
use figsmith_core::bio_typeset::{
    runs_to_unicode_string, sub_sup_metrics, BioTypesetLexer, NomenclatureOverrides, SpeciesMode,
};
use figsmith_core::color::{contrast_ratio, is_green, is_red, simulated_delta_e, CvdMode};
use figsmith_core::data_plot::{
    build_plot_scene, render_data_plot_standalone_svg, render_data_plot_svg,
};
use figsmith_core::editorial_shaders::{
    bridson_blue_noise_stipple_in_ellipse, bridson_blue_noise_stipple_in_polygon,
    directional_rim_bevel_ellipse, directional_rim_bevel_polygon, vector_zoom_frustum,
    DEFAULT_LIGHT_ANGLE_DEG, RIM_HIGHLIGHT_OPACITY,
};
use figsmith_core::outline::{ellipse, polyline, Seg};
use figsmith_core::salience::{
    hex_oklab_chroma, FocalSalienceSolver, SalienceElement, VisualRole, CVD_SAFE_FOCAL_ACCENTS,
    FOCAL_MIN_CHROMA, INVARIANT_CONTROL_HEX, MIN_FOCAL_CONTRAST_RATIO, MIN_FOCAL_CVD_DELTA_E,
    MIN_FOCAL_GRAYSCALE_DELTA_E,
};
use figsmith_core::schema::{
    id, Baseline, BoxMm, DataBoundPlotNode, DataPlotKind, DataPlotPoint, DataPlotSeries,
    DataPlotShape, FigSmithDocV1, HexColor, Paint, Preset, Run, SceneNode, ShapeKind, ShapeNode,
};
use figsmith_core::typeset::LineRun;

fn pt(x: f64, y: f64) -> DataPlotPoint {
    DataPlotPoint {
        x,
        y,
        size: None,
        label: None,
        highlight: None,
        y_low: None,
        y_high: None,
    }
}

fn make_plot(kind: DataPlotKind, series: Vec<DataPlotSeries>) -> DataBoundPlotNode {
    DataBoundPlotNode {
        id: id("w2b_plot"),
        name: "W2B Test Plot".to_owned(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        origin_mm: [5.0, 5.0],
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        visual_role: None,
        editorial_shader: None,
        width_mm: 80.0,
        height_mm: 56.0,
        plot_kind: kind,
        title: None,
        x_label: Some("X".to_owned()),
        y_label: Some("Y".to_owned()),
        show_individuals: None,
        show_legend: Some(false),
        show_trend: None,
        x_range: None,
        y_range: None,
        series,
        reference_lines: None,
        source_file: None,
        source_sha256: None,
        font_size_pt: Some(7.5),
    }
}

fn seg_points(segs: &[Seg]) -> Vec<[f64; 2]> {
    let mut out = Vec::new();
    for s in segs {
        match *s {
            Seg::M(p) | Seg::L(p) => out.push(p),
            Seg::C(c1, c2, p) => {
                out.push(c1);
                out.push(c2);
                out.push(p);
            }
            Seg::Z => {}
        }
    }
    out
}

fn has_run(runs: &[Run], text: &str, italic: bool, baseline: Baseline) -> bool {
    runs.iter()
        .any(|r| r.text == text && r.italic == italic && r.baseline == baseline)
}

#[test]
fn bar_points_plots_sample_sd_and_dodges_multi_series() {
    // 1. C1-F01 / C5: n=9 sample SD (mean = 16.0, sd = sqrt(114/8) = 3.7749172, sem = 1.2583057).
    let ys = [10.0, 12.0, 14.0, 15.0, 16.0, 17.0, 18.0, 20.0, 22.0];
    let mut plot = make_plot(
        DataPlotKind::BarPoints,
        vec![DataPlotSeries {
            id: "grp".into(),
            label: "Group".into(),
            color: "#0072B2".into(),
            shape: Some(DataPlotShape::Circle),
            points: ys.iter().map(|&y| pt(1.0, y)).collect(),
        }],
    );
    plot.y_range = Some([0.0, 25.0]);
    let scene = build_plot_scene(&plot);
    let [_px, py, _pw, ph] = scene.plot_rect;
    let expected_sd = (114.0_f64 / 8.0).sqrt();
    let expected_err_h_mm = (2.0 * expected_sd / 25.0) * ph;

    // Error-bar vertical stem is a stroke-only vertical line in SPINE_COLOR (#1E293B) inside plot_rect.
    let err_stem = scene
        .paths
        .iter()
        .find(|p| {
            p.fill.is_none()
                && p.stroke.as_deref() == Some("#1E293B")
                && p.segs.len() == 2
                && match (&p.segs[0], &p.segs[1]) {
                    (Seg::M(a), Seg::L(b)) => {
                        (a[0] - b[0]).abs() < 1e-6 && a[1] > py && a[1] < py + ph && (a[1] - b[1]).abs() > 1.0
                    }
                    _ => false,
                }
        })
        .expect("expected vertical SD error bar stem");
    let (Seg::M(a), Seg::L(b)) = (&err_stem.segs[0], &err_stem.segs[1]) else {
        unreachable!();
    };
    let actual_h_mm = (a[1] - b[1]).abs();
    assert!(
        (actual_h_mm - expected_err_h_mm).abs() < 1e-4,
        "bar_points must plot mean ± SD ({expected_err_h_mm:.4} mm), got {actual_h_mm:.4} mm"
    );

    // 2. C1-F03: Two series (WT, KO) sharing x = 1.0 and 2.0 must dodge horizontally side-by-side.
    let multi = make_plot(
        DataPlotKind::BarPoints,
        vec![
            DataPlotSeries {
                id: "wt".into(),
                label: "WT".into(),
                color: "#0072B2".into(),
                shape: Some(DataPlotShape::Circle),
                points: vec![pt(1.0, 5.0), pt(1.0, 6.0), pt(2.0, 8.0), pt(2.0, 9.0)],
            },
            DataPlotSeries {
                id: "ko".into(),
                label: "KO".into(),
                color: "#D55E00".into(),
                shape: Some(DataPlotShape::Square),
                points: vec![pt(1.0, 9.0), pt(1.0, 10.0), pt(2.0, 12.0), pt(2.0, 13.0)],
            },
        ],
    );
    let mscene = build_plot_scene(&multi);
    let bars: Vec<(f64, f64, &str)> = mscene
        .paths
        .iter()
        .filter(|p| (p.fill_opacity - 0.28).abs() < 1e-6)
        .map(|p| {
            let pts = seg_points(&p.segs);
            let min_x = pts.iter().map(|q| q[0]).fold(f64::INFINITY, f64::min);
            let max_x = pts.iter().map(|q| q[0]).fold(f64::NEG_INFINITY, f64::max);
            (min_x, max_x, p.fill.as_deref().unwrap_or(""))
        })
        .collect();
    assert_eq!(bars.len(), 4, "expected 4 dodged bars");
    // Pair 0 (x=1 WT vs KO) and Pair 1 (x=2 WT vs KO) must NOT overlap horizontally.
    assert!(
        bars[0].1 < bars[1].0,
        "WT and KO bars at x=1 must dodge without overlap: {:?} vs {:?}",
        bars[0],
        bars[1]
    );
    assert!(
        bars[2].1 < bars[3].0,
        "WT and KO bars at x=2 must dodge without overlap: {:?} vs {:?}",
        bars[2],
        bars[3]
    );
}

#[test]
fn kaplan_meier_clips_post_horizon_without_cliff_and_aligns_ci_steps() {
    // 1. C1-F02: post-horizon death at t=40 (S=0.10) with xRange=[0, 24] must hold S=0.50 to t=24
    //    (ZERO vertical cliff at t=24), and missing CI at t=12 must break CI ribbon cleanly.
    let mut plot = make_plot(
        DataPlotKind::KaplanMeier,
        vec![DataPlotSeries {
            id: "arm".into(),
            label: "Arm".into(),
            color: "#0072B2".into(),
            shape: None,
            points: vec![
                DataPlotPoint {
                    y_low: Some(1.0),
                    y_high: Some(1.0),
                    ..pt(0.0, 1.0)
                },
                DataPlotPoint {
                    y_low: Some(0.75),
                    y_high: Some(0.93),
                    ..pt(6.0, 0.85)
                },
                pt(12.0, 0.50), // missing CI!
                DataPlotPoint {
                    y_low: Some(0.30),
                    y_high: Some(0.70),
                    ..pt(18.0, 0.50)
                },
                DataPlotPoint {
                    y_low: Some(0.02),
                    y_high: Some(0.25),
                    ..pt(40.0, 0.10)
                },
            ],
        }],
    );
    plot.x_range = Some([0.0, 24.0]);
    plot.y_range = Some([0.0, 1.0]);
    let scene = build_plot_scene(&plot);
    let [px, py, pw, ph] = scene.plot_rect;
    let map_x = |x: f64| px + (x / 24.0) * pw;
    let map_y = |y: f64| py + ph - y * ph;

    // Curve path: stroke in #0072B2, fill = None.
    let curve = scene
        .paths
        .iter()
        .find(|p| p.fill.is_none() && p.stroke.as_deref() == Some("#0072B2"))
        .expect("KM step curve");
    let cpts = seg_points(&curve.segs);
    // Lowest survival in [0, 24] is 0.50 => maximum screen y must equal map_y(0.50), NOT map_y(0.10)!
    let max_screen_y = cpts.iter().map(|q| q[1]).fold(f64::NEG_INFINITY, f64::max);
    assert!(
        (max_screen_y - map_y(0.50)).abs() < 1e-4,
        "post-horizon event at t=40 fabricated cliff: max_screen_y={max_screen_y:.3}, expected map_y(0.50)={:.3}",
        map_y(0.50)
    );
    let last_pt = *cpts.last().unwrap();
    assert!(
        (last_pt[0] - map_x(24.0)).abs() < 1e-4 && (last_pt[1] - map_y(0.50)).abs() < 1e-4,
        "curve must hold S=0.50 horizontally to x_max=24, got {last_pt:?}"
    );

    // CI bands (fill_opacity = 0.16): must split into TWO separate bands ([0..12] and [18..24]),
    // leaving [12, 18] completely unshaded so S=0.50 never sits outside a carried-over [0.75, 0.93] band!
    let ci_bands: Vec<&[Seg]> = scene
        .paths
        .iter()
        .filter(|p| (p.fill_opacity - 0.16).abs() < 1e-6)
        .map(|p| p.segs.as_slice())
        .collect();
    assert_eq!(
        ci_bands.len(),
        2,
        "missing CI at t=12 must split CI ribbon into 2 disjoint bands ([0,12] & [18,24]), got {}",
        ci_bands.len()
    );
    let band1_max_x = seg_points(ci_bands[0])
        .iter()
        .map(|q| q[0])
        .fold(f64::NEG_INFINITY, f64::max);
    let band2_min_x = seg_points(ci_bands[1])
        .iter()
        .map(|q| q[0])
        .fold(f64::INFINITY, f64::min);
    assert!((band1_max_x - map_x(12.0)).abs() < 1e-4);
    assert!((band2_min_x - map_x(18.0)).abs() < 1e-4);

    // 2. C5: Right-continuous lower-CI alignment (no left shift!).
    let mut aligned = make_plot(
        DataPlotKind::KaplanMeier,
        vec![DataPlotSeries {
            id: "a".into(),
            label: "A".into(),
            color: "#0072B2".into(),
            shape: None,
            points: vec![
                DataPlotPoint {
                    y_low: Some(1.0),
                    y_high: Some(1.0),
                    ..pt(0.0, 1.0)
                },
                DataPlotPoint {
                    y_low: Some(0.75),
                    y_high: Some(0.95),
                    ..pt(6.0, 0.86)
                },
                DataPlotPoint {
                    y_low: Some(0.55),
                    y_high: Some(0.84),
                    ..pt(12.0, 0.72)
                },
            ],
        }],
    );
    aligned.x_range = Some([0.0, 12.0]);
    aligned.y_range = Some([0.0, 1.0]);
    let ascene = build_plot_scene(&aligned);
    let [_apx, apy, _apw, aph] = ascene.plot_rect;
    let amap_y = |y: f64| apy + aph - y * aph;
    let band = ascene
        .paths
        .iter()
        .find(|p| (p.fill_opacity - 0.16).abs() < 1e-6)
        .expect("CI band");
    let bpts = seg_points(&band.segs);
    // On [0, 6] CI is [1.0, 1.0]; on [6, 12] CI is [0.75, 0.95].
    // Neither interval should drop to 0.55 (which belongs to t >= 12)!
    let max_band_y = bpts.iter().map(|q| q[1]).fold(f64::NEG_INFINITY, f64::max);
    assert!(
        (max_band_y - amap_y(0.75)).abs() < 1e-4,
        "lower CI must hold 0.75 across [6, 12] without shifting 0.55 left; got screen_y={max_band_y:.3}, expected {:.3}",
        amap_y(0.75)
    );
}

#[test]
fn dose_response_aggregates_replicates_and_clips_to_plot_frame() {
    // 1. Replicate doses at identical x aggregate to mean ± SD without vertical zigzag spikes.
    let rep_plot = make_plot(
        DataPlotKind::DoseResponse,
        vec![DataPlotSeries {
            id: "drug".into(),
            label: "Drug".into(),
            color: "#0072B2".into(),
            shape: Some(DataPlotShape::Circle),
            points: vec![
                pt(-9.0, 96.0),
                pt(-9.0, 100.0),
                pt(-9.0, 104.0),
                pt(-8.0, 78.0),
                pt(-8.0, 82.0),
                pt(-8.0, 86.0),
                pt(-7.0, 46.0),
                pt(-7.0, 50.0),
                pt(-7.0, 54.0),
                pt(-6.0, 6.0),
                pt(-6.0, 10.0),
                pt(-6.0, 14.0),
            ],
        }],
    );
    let rscene = build_plot_scene(&rep_plot);
    // 4 distinct doses => exactly 4 aggregated markers (fill_opacity = 0.95).
    let marker_count = rscene
        .paths
        .iter()
        .filter(|p| (p.fill_opacity - 0.95).abs() < 1e-6 && p.fill.as_deref() == Some("#0072B2"))
        .count();
    assert_eq!(marker_count, 4, "triplicates across 4 doses must aggregate to 4 dose points");

    // 2. C1-M02: Unclipped Bézier must never burst below X-axis spine when yRange zooms in.
    let mut overshoot = make_plot(
        DataPlotKind::DoseResponse,
        vec![DataPlotSeries {
            id: "ic50".into(),
            label: "IC50".into(),
            color: "#D55E00".into(),
            shape: Some(DataPlotShape::Circle),
            points: vec![
                pt(-9.0, 100.0),
                pt(-8.0, 92.0),
                pt(-7.0, 50.0),
                pt(-6.0, 0.0),
            ],
        }],
    );
    overshoot.y_range = Some([20.0, 105.0]);
    let oscene = build_plot_scene(&overshoot);
    let [px, py, pw, ph] = oscene.plot_rect;
    for p in &oscene.paths {
        if p.stroke.as_deref() == Some("#D55E00") && p.fill.is_none() {
            for q in seg_points(&p.segs) {
                assert!(
                    q[0] >= px - 1e-4
                        && q[0] <= px + pw + 1e-4
                        && q[1] >= py - 1e-4
                        && q[1] <= py + ph + 1e-4,
                    "dose_response curve escaped plot_rect [{px:.2}..{:.2}, {py:.2}..{:.2}] at {q:?}",
                    px + pw,
                    py + ph
                );
            }
        }
    }
    let svg = render_data_plot_svg(&overshoot);
    assert!(svg.contains("<clipPath id=\"plot-clip-"), "SVG must emit plot clipPath");
}

#[test]
fn dot_plot_scales_area_from_zero_and_handles_size_zero() {
    let plot = make_plot(
        DataPlotKind::DotPlot,
        vec![DataPlotSeries {
            id: "expr".into(),
            label: "Expr".into(),
            color: "#0072B2".into(),
            shape: None,
            points: vec![
                DataPlotPoint {
                    size: Some(0.0),
                    ..pt(1.0, 1.0)
                },
                DataPlotPoint {
                    size: Some(48.0),
                    ..pt(2.0, 1.0)
                },
                DataPlotPoint {
                    size: Some(50.0),
                    ..pt(3.0, 1.0)
                },
            ],
        }],
    );
    let scene = build_plot_scene(&plot);
    let dots: Vec<f64> = scene
        .paths
        .iter()
        .filter(|p| (p.fill_opacity - 0.88).abs() < 1e-6)
        .map(|p| {
            let pts = seg_points(&p.segs);
            let min_x = pts.iter().map(|q| q[0]).fold(f64::INFINITY, f64::min);
            let max_x = pts.iter().map(|q| q[0]).fold(f64::NEG_INFINITY, f64::max);
            (max_x - min_x) / 2.0
        })
        .collect();
    // size == 0.0 is omitted cleanly; remaining 2 dots have area ratio == 50 / 48 (Lie Factor = 1.0).
    assert_eq!(dots.len(), 2, "size=0.0 must be omitted cleanly");
    let area_ratio = (dots[1] / dots[0]).powi(2);
    let expected = 50.0 / 48.0;
    assert!(
        (area_ratio - expected).abs() < 1e-4,
        "dot_plot area ratio must match 50/48={expected:.6}, got {area_ratio:.6}"
    );
}

#[test]
fn violin_box_uses_robust_silverman_draws_outliers_and_clips_to_frame() {
    // C1-M04: 7 tight points around 10.1 + 1 extreme outlier at 95.0.
    let ys = [10.0, 10.1, 10.2, 10.0, 10.1, 10.15, 10.05, 95.0];
    let mut zoomed = make_plot(
        DataPlotKind::ViolinBox,
        vec![DataPlotSeries {
            id: "g".into(),
            label: "G".into(),
            color: "#0072B2".into(),
            shape: Some(DataPlotShape::Circle),
            points: ys.iter().map(|&y| pt(1.0, y)).collect(),
        }],
    );
    zoomed.y_range = Some([0.0, 30.0]);
    zoomed.show_individuals = Some(false);
    let zscene = build_plot_scene(&zoomed);
    let [px, py, pw, ph] = zscene.plot_rect;
    let violin = zscene
        .paths
        .iter()
        .find(|p| (p.fill_opacity - 0.20).abs() < 1e-6)
        .expect("violin polygon");
    for q in seg_points(&violin.segs) {
        assert!(
            q[0] >= px - 1e-4
                && q[0] <= px + pw + 1e-4
                && q[1] >= py - 1e-4
                && q[1] <= py + ph + 1e-4,
            "violin polygon escaped plot_rect at {q:?}"
        );
    }

    // Full range with show_individuals = false must render Tukey outlier flier for y = 95.0
    // AND keep violin width sharp around 10.1 rather than smeared across y = 50.
    let mut full = zoomed;
    full.y_range = Some([0.0, 100.0]);
    let fscene = build_plot_scene(&full);
    let fliers: Vec<_> = fscene
        .paths
        .iter()
        .filter(|p| p.fill.as_deref() == Some("#FFFFFF") && p.stroke.as_deref() == Some("#0072B2"))
        .collect();
    assert_eq!(
        fliers.len(),
        1,
        "Tukey outlier flier at y=95 must be drawn when show_individuals=false"
    );

    // Check violin width at y=50 (empty desert between cluster 10.1 and outlier 95.0) is near 0.
    let fviolin = fscene
        .paths
        .iter()
        .find(|p| (p.fill_opacity - 0.20).abs() < 1e-6)
        .expect("full violin");
    let [_, fpy, _, fph] = fscene.plot_rect;
    let y50_screen = fpy + fph - 0.5 * fph;
    let vpts = seg_points(&fviolin.segs);
    let center_x = vpts.iter().map(|q| q[0]).sum::<f64>() / vpts.len() as f64;
    let max_half_w = vpts
        .iter()
        .map(|q| (q[0] - center_x).abs())
        .fold(0.0_f64, f64::max);
    let near_50_half_w = vpts
        .iter()
        .filter(|q| (q[1] - y50_screen).abs() < 3.0)
        .map(|q| (q[0] - center_x).abs())
        .fold(0.0_f64, f64::max);
    assert!(
        near_50_half_w < max_half_w * 0.05,
        "robust Silverman KDE must collapse to ~0 at y=50 (got {near_50_half_w:.4} vs peak {max_half_w:.4})"
    );
}

#[test]
fn scatter_ols_handles_picomolar_overflow_and_near_constant_x() {
    // 1. Picomolar coordinates (1e-13..9e-13 M): must NOT collapse to 0 mm spread and must emit OLS.
    let mut pico = make_plot(
        DataPlotKind::Scatter,
        vec![DataPlotSeries {
            id: "pm".into(),
            label: "pM".into(),
            color: "#0072B2".into(),
            shape: Some(DataPlotShape::Circle),
            points: vec![pt(1e-13, 1.0), pt(5e-13, 2.5), pt(9e-13, 4.0)],
        }],
    );
    pico.show_trend = Some(true);
    let pscene = build_plot_scene(&pico);
    let trend = pscene
        .paths
        .iter()
        .find(|p| (p.stroke_opacity - 0.9).abs() < 1e-6 && p.fill.is_none())
        .expect("picomolar OLS trend must be emitted");
    let tpts = seg_points(&trend.segs);
    assert!(
        (tpts[1][0] - tpts[0][0]).abs() > 20.0,
        "picomolar X spread must span plot width, got {:.4} mm",
        (tpts[1][0] - tpts[0][0]).abs()
    );

    // 2. Huge coordinates (1e160): must NOT overflow f64 to inf.
    let mut huge = make_plot(
        DataPlotKind::Scatter,
        vec![DataPlotSeries {
            id: "big".into(),
            label: "Big".into(),
            color: "#0072B2".into(),
            shape: Some(DataPlotShape::Circle),
            points: vec![pt(1e160, 1.0), pt(2e160, 2.0), pt(3e160, 3.0)],
        }],
    );
    huge.show_trend = Some(true);
    let hscene = build_plot_scene(&huge);
    assert!(
        hscene
            .paths
            .iter()
            .any(|p| (p.stroke_opacity - 0.9).abs() < 1e-6 && p.fill.is_none()),
        "1e160 OLS trend must not overflow"
    );
    let hsvg = render_data_plot_standalone_svg(&huge);
    assert!(!hsvg.contains("NaN") && !hsvg.contains("Inf"));

    // 3. Near-constant 2-ULP float drift: must cleanly SKIP OLS instead of exploding vertically.
    let mut near_const = make_plot(
        DataPlotKind::Scatter,
        vec![DataPlotSeries {
            id: "nc".into(),
            label: "NC".into(),
            color: "#0072B2".into(),
            shape: Some(DataPlotShape::Circle),
            points: vec![pt(1.0, 1.0), pt(1.0, 2.0), pt(1.0 + 4.44e-16, 10.0)],
        }],
    );
    near_const.show_trend = Some(true);
    let ncscene = build_plot_scene(&near_const);
    assert!(
        !ncscene
            .paths
            .iter()
            .any(|p| (p.stroke_opacity - 0.9).abs() < 1e-6 && p.fill.is_none()),
        "near-constant 2-ULP x must cleanly skip OLS"
    );
}

#[test]
fn bio_typeset_fixes_variants_acronyms_model_organisms_and_typeset_metrics() {
    let auto = BioTypesetLexer::default();

    // F-02: Protein missense/nonsense/indel variants NEVER italicized.
    for s in [
        "BRAF V600E mutation",
        "KRAS G12D mutation",
        "EGFR L858R mutant",
        "TP53 R175H mutation",
        "EGFR T790M and C797S mutation",
        "NRAS Q61R mutation",
        "PIK3CA H1047R mutation",
        "BRAF V600Efs*12 and EGFR E746_A750del mutation",
    ] {
        let runs = auto.typeset(s);
        for variant in [
            "V600E",
            "G12D",
            "L858R",
            "R175H",
            "T790M",
            "C797S",
            "Q61R",
            "H1047R",
            "V600Efs*12",
            "E746_A750del",
        ] {
            if s.contains(variant) {
                assert!(
                    !runs.iter().any(|r| r.italic && r.text.contains(variant)),
                    "protein variant {variant} must stay upright in '{s}': {runs:?}"
                );
            }
        }
    }
    let braf = auto.typeset("BRAF V600E mutation");
    assert!(has_run(&braf, "BRAF", true, Baseline::Normal));
    assert!(!braf.iter().any(|r| r.italic && r.text.contains("V600E")));

    // F-02: Clinical & assay acronyms NEVER italicized.
    for phrase in [
        "PDAC expression",
        "GBM mutation",
        "AML gene",
        "HCC transcript",
        "FFPE mRNA",
        "DEG expression",
        "DEGs transcript",
        "ICU gene panel",
        "NSCLC mutation",
        "TNBC expression",
        "mTORC1 and mTORC2 gene",
        "PINK1 and PARP expression",
        "Cas9 and sgRNA knockout",
        "cGAS and STING expression",
        "PRC2 and SWI and SNF complex",
    ] {
        let runs = auto.typeset(phrase);
        assert!(
            runs.iter().all(|r| !r.italic),
            "clinical/assay acronym must stay upright in '{phrase}': {runs:?}"
        );
    }

    // F-02: Model organisms (ZFIN, FlyBase, WormBase, SGD, general E. coli).
    let zfin = auto.typeset("tp53 and sox9a gene (Danio rerio)");
    assert!(has_run(&zfin, "tp53", true, Baseline::Normal), "{zfin:?}");
    assert!(has_run(&zfin, "sox9a", true, Baseline::Normal), "{zfin:?}");
    assert!(has_run(&zfin, "Danio rerio", true, Baseline::Normal), "{zfin:?}");

    let fly = auto.typeset("dpp and Notch mutant (Drosophila melanogaster)");
    assert!(has_run(&fly, "dpp", true, Baseline::Normal), "{fly:?}");
    assert!(has_run(&fly, "Notch", true, Baseline::Normal), "{fly:?}");

    let worm = auto.typeset("unc-54, daf-2, let-7, and lin-12 mRNA (C. elegans)");
    for g in ["unc-54", "daf-2", "let-7", "lin-12"] {
        assert!(has_run(&worm, g, true, Baseline::Normal), "missing {g}: {worm:?}");
    }
    let worm_prot = BioTypesetLexer::new(SpeciesMode::WormbaseCelegans).typeset("UNC-54 protein");
    assert!(worm_prot.iter().all(|r| !r.italic), "{worm_prot:?}");

    let yeast = auto.typeset("RAD51 gene vs rad51Δ mutant and Rad51p protein (S. cerevisiae)");
    assert!(has_run(&yeast, "RAD51", true, Baseline::Normal), "{yeast:?}");
    assert!(has_run(&yeast, "rad51Δ", true, Baseline::Normal), "{yeast:?}");
    assert!(!yeast.iter().any(|r| r.italic && r.text.contains("Rad51p")), "{yeast:?}");

    let ecoli = auto.typeset("dnaK, ompF, and groEL gene (E. coli)");
    for g in ["dnaK", "ompF", "groEL"] {
        assert!(has_run(&ecoli, g, true, Baseline::Normal), "missing {g}: {ecoli:?}");
    }
    let adjp = auto.typeset("adjP < 0.05");
    assert!(!adjp.iter().any(|r| r.italic && r.text.contains("adjP")), "{adjp:?}");

    // M-01 / M-02: Single-letter SI false positives intact.
    for intact in [
        "16s rRNA",
        "40K",
        "Subunit 1A",
        "Stage 3d",
        "Group 2g",
        "Fig. 1d",
    ] {
        let runs = auto.typeset(intact);
        assert_eq!(runs_to_unicode_string(&runs), intact, "must stay intact: {intact}");
    }

    // M-01: Comma-separated gene list extended window.
    let list_runs = auto.typeset("Expression of TP53, BRCA1, SOX9, and PTEN");
    for g in ["TP53", "BRCA1", "SOX9", "PTEN"] {
        assert!(
            has_run(&list_runs, g, true, Baseline::Normal),
            "gene list must italicize {g}: {list_runs:?}"
        );
    }

    // M-01: Extended HGNC symbols & slash pairs.
    for (text, gene) in [
        ("C9orf72 mutation", "C9orf72"),
        ("MT-ND1 expression", "MT-ND1"),
        ("HLA-A expression", "HLA-A"),
        ("NKX2-1 mRNA", "NKX2-1"),
    ] {
        let runs = auto.typeset(text);
        assert!(has_run(&runs, gene, true, Baseline::Normal), "{text}: {runs:?}");
    }
    let slash = auto.typeset("TP53/RB1 deletion");
    assert!(has_run(&slash, "TP53", true, Baseline::Normal), "{slash:?}");
    assert!(has_run(&slash, "RB1", true, Baseline::Normal), "{slash:?}");

    // M-01: Isotopes, CD8+, m6A, O2•-, caret exponents, post-2003 upright restriction enzymes.
    assert_eq!(runs_to_unicode_string(&auto.typeset("13C")), "¹³C");
    assert_eq!(runs_to_unicode_string(&auto.typeset("15N")), "¹⁵N");
    assert_eq!(runs_to_unicode_string(&auto.typeset("32P")), "³²P");
    assert_eq!(runs_to_unicode_string(&auto.typeset("CD8+")), "CD8⁺");
    assert_eq!(runs_to_unicode_string(&auto.typeset("m6A")), "m⁶A");
    assert_eq!(runs_to_unicode_string(&auto.typeset("O2•-")), "O₂•⁻");
    assert_eq!(runs_to_unicode_string(&auto.typeset("10^6")), "10⁶");
    assert_eq!(runs_to_unicode_string(&auto.typeset("cm^2")), "cm²");
    assert!(auto.typeset("HindIII and EcoRI").iter().all(|r| !r.italic));

    // m-01: Multiline TOML array & clean allele Unicode rendering.
    let toml = r#"
[nomenclature]
default_species = "zebrafish"
italic_genes = [
    "FOO1",
    "BAR2",
]
"#;
    let cfg = NomenclatureOverrides::from_toml_str(toml).expect("multiline TOML must parse");
    assert_eq!(cfg.default_species, Some(SpeciesMode::ZebrafishZfin));
    assert_eq!(cfg.italic_genes, vec!["FOO1", "BAR2"]);

    assert_eq!(runs_to_unicode_string(&auto.typeset("ApcMin/+")), "Apc^Min/+");
    assert_eq!(runs_to_unicode_string(&auto.typeset("KrasG12D/+")), "Kras^G12D/+");

    // F-01: typeset.rs LineRun metrics align with bio_typeset::sub_sup_metrics.
    let stroke = Paint::new("stroke").unwrap();
    let sub_run = LineRun {
        text: "50".into(),
        bold: false,
        italic: false,
        baseline: Baseline::Sub,
        ink: stroke.clone(),
    };
    let sup_run = LineRun {
        text: "2+".into(),
        bold: false,
        italic: false,
        baseline: Baseline::Super,
        ink: stroke,
    };
    let m_sub = sub_sup_metrics(Baseline::Sub, 8.0);
    let m_sup = sub_sup_metrics(Baseline::Super, 8.0);
    assert!((sub_run.size_factor() - m_sub.scale).abs() < 1e-12);
    assert!((sub_run.baseline_shift_em() - m_sub.baseline_shift_em).abs() < 1e-12);
    assert!((sup_run.size_factor() - m_sup.scale).abs() < 1e-12);
    assert!((sup_run.baseline_shift_em() - m_sup.baseline_shift_em).abs() < 1e-12);
}

#[test]
fn salience_passes_fig004_has_negative_entropy_delta_and_clears_soup() {
    let white = HexColor::new("#FFFFFF").unwrap();
    let ctrl = HexColor::new(INVARIANT_CONTROL_HEX).unwrap();
    let accents: Vec<HexColor> = CVD_SAFE_FOCAL_ACCENTS
        .iter()
        .map(|s| HexColor::new(*s).unwrap())
        .collect();

    // F-03: Every curated focal accent & pair (including against #9E9E9E) passes CVD, Grayscale, and WCAG.
    for a in &accents {
        assert!(hex_oklab_chroma(a) >= FOCAL_MIN_CHROMA);
        assert!(
            contrast_ratio(a, &white) >= MIN_FOCAL_CONTRAST_RATIO,
            "accent {a} WCAG contrast on white must be >= 3.0"
        );
    }
    let mut all_checked = accents.clone();
    all_checked.push(ctrl.clone());
    for i in 0..all_checked.len() {
        for j in (i + 1)..all_checked.len() {
            let (a, b) = (&all_checked[i], &all_checked[j]);
            assert!(!(is_red(a) && is_green(b)) && !(is_green(a) && is_red(b)));
            for mode in [CvdMode::Protanopia, CvdMode::Deuteranopia, CvdMode::Tritanopia] {
                let de = simulated_delta_e(a, b, mode);
                assert!(de >= MIN_FOCAL_CVD_DELTA_E, "{a} vs {b} {mode:?} ΔE={de:.2} < 12");
            }
            let de_g = simulated_delta_e(a, b, CvdMode::Grayscale);
            assert!(
                de_g >= MIN_FOCAL_GRAYSCALE_DELTA_E,
                "{a} vs {b} Grayscale ΔE={de_g:.2} < 8"
            );
        }
    }

    // F-03: #FF0000 + #00EE00 focal pair must NOT be preserved verbatim; must pass FIG-004!
    let solver = FocalSalienceSolver::default();
    let rg_elements = vec![
        SalienceElement::new(
            "ctx",
            VisualRole::Context,
            BoxMm { x: 0.0, y: 0.0, w: 60.0, h: 40.0 },
            HexColor::new("#CCCCCC").unwrap(),
        ),
        SalienceElement::new(
            "red_foc",
            VisualRole::Focal,
            BoxMm { x: 10.0, y: 10.0, w: 10.0, h: 10.0 },
            HexColor::new("#FF0000").unwrap(),
        ),
        SalienceElement::new(
            "green_foc",
            VisualRole::Focal,
            BoxMm { x: 30.0, y: 10.0, w: 10.0, h: 10.0 },
            HexColor::new("#00EE00").unwrap(),
        ),
    ];
    let rg_plan = solver.spotlight_mechanism(&rg_elements, &[], 2400.0);
    let f1 = &rg_plan.elements[1].recolored_fill;
    let f2 = &rg_plan.elements[2].recolored_fill;
    assert!(
        !(is_red(f1) && is_green(f2)) && !(is_green(f1) && is_red(f2)),
        "Spotlight must reject red/green clash, got {f1} and {f2}"
    );

    // Live FIG-004 audit on Nature1Col and NihR01 (grayscale) using the Spotlight-assigned focals.
    for preset in [Preset::Nature1Col, Preset::NihR01] {
        let mut doc = FigSmithDocV1::new_empty(id("doc_sal"), "Salience FIG-004", preset, 50.0);
        for (idx, fill) in [f1, f2].into_iter().enumerate() {
            let nid = id(&format!("s{idx}"));
            doc.layers[0].roots.push(nid.clone());
            doc.nodes.insert(
                nid.clone(),
                SceneNode::Shape(ShapeNode {
                    id: nid,
                    name: format!("Focal {idx}"),
                    visible: true,
                    locked: false,
                    opacity: 1.0,
                    credit_ids: vec![],
                    origin_mm: [10.0 + idx as f64 * 25.0, 10.0],
                    rotation_deg: 0.0,
                    scale: 1.0,
                    flip_x: false,
                    flip_y: false,
                    shadow: false,
                    blend_mode: None,
                    scale_x: None,
                    scale_y: None,
                    skew_x_deg: None,
                    skew_y_deg: None,
                    visual_role: Some(VisualRole::Focal),
                    editorial_shader: None,
                    kind: ShapeKind::Rect,
                    width_mm: 15.0,
                    height_mm: 15.0,
                    radius_mm: 0.0,
                    fill: Some(Paint::new(fill.as_str()).unwrap()),
                    stroke: None,
                    stroke_pt: 0.0,
                    stroke_dash: None,
                    corner_radius_mm: None,
                    dash: None,
                    sides: None,
                    inner_radius_ratio: None,
                    fill_gradient: None,
                    fill_pattern: None,
                    extra_strokes: None,
                }),
            );
        }
        let report = audit(&doc, Target::svg(), &AuditInputs::default()).unwrap();
        assert!(
            report.codes(Rule::Fig004).is_empty(),
            "Spotlight focals ({f1}, {f2}) failed FIG-004 on {preset:?}: {:?}",
            report.errors
        );
    }

    // F-04: Vivid focal accent must outrank muted slate #475569 on white canvas.
    let cmp_elems = vec![
        SalienceElement::new(
            "slate",
            VisualRole::Support,
            BoxMm { x: 0.0, y: 0.0, w: 10.0, h: 10.0 },
            HexColor::new("#475569").unwrap(),
        ),
        SalienceElement::new(
            "magenta",
            VisualRole::Focal,
            BoxMm { x: 20.0, y: 0.0, w: 10.0, h: 10.0 },
            HexColor::new("#9E1B52").unwrap(),
        ),
    ];
    let cmp_rep = solver.analyze(&cmp_elems, 400.0);
    assert!(
        cmp_rep.element_scores[1].pop_score > cmp_rep.element_scores[0].pop_score,
        "vivid focal must beat muted slate #475569 ({:.3} vs {:.3})",
        cmp_rep.element_scores[1].pop_score,
        cmp_rep.element_scores[0].pop_score
    );

    // F-04: 80/15/5 scene must achieve negative entropy_delta after Spotlight.
    let scene_80_15_5 = vec![
        SalienceElement::new("tissue", VisualRole::Context, BoxMm { x: 0.0, y: 0.0, w: 80.0, h: 20.0 }, HexColor::new("#E84A5F").unwrap()),
        SalienceElement::new("membrane", VisualRole::Context, BoxMm { x: 0.0, y: 20.0, w: 80.0, h: 10.0 }, HexColor::new("#2A9D8F").unwrap()),
        SalienceElement::new("receptor", VisualRole::Support, BoxMm { x: 0.0, y: 30.0, w: 22.5, h: 20.0 }, HexColor::new("#E76F51").unwrap()),
        SalienceElement::new("ctrl", VisualRole::Control, BoxMm { x: 22.5, y: 30.0, w: 10.0, h: 10.0 }, HexColor::new("#667788").unwrap()),
        SalienceElement::new("focal", VisualRole::Focal, BoxMm { x: 35.0, y: 30.0, w: 15.0, h: 10.0 }, HexColor::new("#8E9AAF").unwrap()),
    ];
    let plan = solver.spotlight_mechanism(&scene_80_15_5, &[], 3000.0);
    assert!(
        plan.entropy_delta < 0.0,
        "Spotlight must reduce salience entropy on 80/15/5 scene, got delta={:.4} ({:.4} -> {:.4})",
        plan.entropy_delta,
        plan.before.salience_entropy,
        plan.after.salience_entropy
    );

    // F-04: Compliant 2-context (2400 mm² each) + 1-focal (100 mm²) scene clears is_clip_art_soup.
    let two_ctx = vec![
        SalienceElement::new("c1", VisualRole::Context, BoxMm { x: 0.0, y: 0.0, w: 60.0, h: 40.0 }, HexColor::new("#E84A5F").unwrap()),
        SalienceElement::new("c2", VisualRole::Context, BoxMm { x: 60.0, y: 0.0, w: 60.0, h: 40.0 }, HexColor::new("#2A9D8F").unwrap()),
        SalienceElement::new("f1", VisualRole::Focal, BoxMm { x: 20.0, y: 20.0, w: 10.0, h: 10.0 }, HexColor::new("#0072B2").unwrap()),
    ];
    let two_plan = solver.spotlight_mechanism(&two_ctx, &[], 4900.0);
    assert!(
        !two_plan.after.is_clip_art_soup,
        "compliant 2-context + 1-focal scene must clear is_clip_art_soup: {:?}",
        two_plan.after
    );

    // M-08: Stroke contributes to salience pop & chroma when fill matches canvas white.
    let mut stroked = SalienceElement::new(
        "wire",
        VisualRole::Focal,
        BoxMm { x: 0.0, y: 0.0, w: 10.0, h: 10.0 },
        white.clone(),
    );
    stroked.stroke = Some(HexColor::new("#9E1B52").unwrap());
    stroked.stroke_width_pt = 2.0;
    let srep = solver.analyze(&[stroked], 200.0);
    assert!(srep.element_scores[0].pop_score > 0.5);
    assert!(srep.element_scores[0].chroma > 0.0);
}

#[test]
fn editorial_shaders_clip_stipple_preserve_bevel_contrast_and_guard_frustum() {
    assert!((DEFAULT_LIGHT_ANGLE_DEG - 45.0).abs() < 1e-12);

    // M-03: 0 dots spill outside a 20x20 mm circle, and to_svg_clipped emits <clipPath>.
    let circle_box = BoxMm { x: 0.0, y: 0.0, w: 20.0, h: 20.0 };
    let field = bridson_blue_noise_stipple_in_ellipse(circle_box, 1.0, 0x05EE_D571);
    assert!(!field.dots.is_empty());
    for d in &field.dots {
        let dist = (d.x_mm - 10.0).hypot(d.y_mm - 10.0);
        assert!(
            dist + d.radius_mm <= 10.0 + 1e-9,
            "stipple dot spilled outside circle: dist={dist:.4}, r={:.4}",
            d.radius_mm
        );
    }
    let clip_segs = ellipse(10.0, 10.0, 10.0, 10.0);
    let svg = field.to_svg_clipped("circ_clip", &clip_segs, "#2E3540", 0.22);
    assert!(svg.contains("<clipPath id=\"circ_clip\">"));
    assert!(svg.contains("clip-path=\"url(#circ_clip)\""));
    assert!(!svg.to_ascii_lowercase().contains("<filter"));

    // Polygon stipple clipping.
    let tri = [[0.0, 20.0], [20.0, 20.0], [10.0, 0.0]];
    let poly_field = bridson_blue_noise_stipple_in_polygon(&tri, 1.2, 42);
    assert!(!poly_field.dots.is_empty());
    let poly_svg = poly_field.to_svg_clipped("tri_clip", &polyline(&tri, true), "#2E3540", 0.22);
    assert!(poly_svg.contains("<clipPath id=\"tri_clip\">"));

    // M-03: Oval rim bevel uses exact ellipse geometry (no straight capsule Seg::L edges) and
    // clamps highlight opacity so white text on #0072B2 stays >= 4.5:1 WCAG contrast!
    let oval_box = BoxMm { x: 0.0, y: 0.0, w: 40.0, h: 20.0 };
    let bevel = directional_rim_bevel_ellipse(oval_box, DEFAULT_LIGHT_ANGLE_DEG);
    assert!(
        !bevel.clip_path.iter().any(|s| matches!(s, Seg::L(_))),
        "oval rim bevel must use exact ellipse curves, not capsule straight sides"
    );
    let poly_bevel = directional_rim_bevel_polygon(&tri, DEFAULT_LIGHT_ANGLE_DEG);
    assert_eq!(poly_bevel.clip_path.iter().filter(|s| matches!(s, Seg::Z)).count(), 1);

    // Composite #FFFFFF @ RIM_HIGHLIGHT_OPACITY over #0072B2 and check white text contrast >= 4.5:1.
    let alpha = RIM_HIGHLIGHT_OPACITY;
    let [r, g, b] = HexColor::new("#0072B2").unwrap().rgb8();
    let blend = |ch: u8| ((alpha * 255.0 + (1.0 - alpha) * ch as f64).round().clamp(0.0, 255.0)) as u8;
    let lit_bg = HexColor::from_rgb8([blend(r), blend(g), blend(b)]);
    let cr = contrast_ratio(&HexColor::new("#FFFFFF").unwrap(), &lit_bg);
    assert!(
        cr >= 4.5,
        "white text on rim-beveled #0072B2 ({lit_bg}, alpha={alpha}) must preserve WCAG >= 4.5:1, got {cr:.2}"
    );

    // m-02: Concentric boxes in vector_zoom_frustum never emit zero-length linearGradient axis.
    let inner = BoxMm { x: 15.0, y: 15.0, w: 10.0, h: 10.0 };
    let outer = BoxMm { x: 0.0, y: 0.0, w: 40.0, h: 40.0 };
    let fr = vector_zoom_frustum(inner, outer);
    let axis_len = (fr.gradient_axis[1][0] - fr.gradient_axis[0][0])
        .hypot(fr.gradient_axis[1][1] - fr.gradient_axis[0][1]);
    assert!(
        axis_len > 1.0,
        "concentric vector_zoom_frustum must guard zero-length gradient axis, got {axis_len}"
    );
}
