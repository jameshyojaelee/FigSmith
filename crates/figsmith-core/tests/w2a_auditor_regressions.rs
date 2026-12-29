//! Wave B Worker W2-A regression suite proving all fixes for `R02_auditor_math.md`
//! (`F-02..F-09`, `M-01..M-10`), `C2_forensics_svg_security.md` (`FATAL-1`, `FATAL-2`,
//! `MAJOR-2`, `MAJOR-3`), `R13_desktop_security_airgap.md` (`FATAL-2`), `R03_geom_math.md`
//! (`FATAL-12`), and `R04_protein_3d.md` (`MAJOR-09`).

use std::collections::BTreeMap;

use figsmith_core::auditor::{
    audit, apply_fixes, AuditInputs, CheckStatus, DuplicationScanner, GateStatus, GlyphCoverage,
    LinkedArt, LinkedArtInspector, Reason, Report, Rule, ScanFinding, SourceResolver, Target,
};
use figsmith_core::biosuite::{
    check_staleness, enforce_pixel_preview, pixel_sensitivity, MediaObservation, PrivacyPolicy,
    Sensitivity, SourceObservation,
};
use figsmith_core::color::{
    is_green, is_neutral_light_backdrop, is_red, simulated_delta_e, CvdMode,
};
use figsmith_core::commands::Session;
use figsmith_core::preflight::{
    evaluate_preflight_report, resolve_preflight_preset, PreflightOptions,
};
use figsmith_core::salience::VisualRole;
use figsmith_core::schema::{
    id, App, Baseline, BlendMode, BooleanOpKind, BoxMm, ConnectorKind, ConnectorNode, Corner,
    Credit, DataBoundPlotNode, DataPlotKind, DataPlotPoint, DataPlotSeries, Endpoint, Evidence,
    ExtraStroke, FigSmithDocV1, FillGradient, GradientStop, GroupNode, HashHex, HexColor, Id,
    IconNode, IconStyle, License, LinkedPanelNode, Media, MicroplateNode, Mime, Modality,
    NormRect, NormalizationTier, Paint, PaletteId, Panel, ParametricProteinNode, PathAnchor,
    Preset, RenderFormat, RenderSpec, Route, Run, ScaleBarNode, ScaleUnit, SceneNode, SceneTree,
    Selector, SelectorKind, ShapeKind, ShapeNode, Source, TextAlign, TextNode, VectorPathNode,
    Well, WellStatus, WidthStopSpec, ZoomSource,
};
use figsmith_core::sha256_hex;
use figsmith_core::spatial::{
    pose_affine, Affine, HeuristicTextMetrics, SceneGeometry, TextMetrics,
};
use figsmith_core::svg_inspect::inspect_linked_svg_with_glyphs;

// -------------------------------------------------------------------------------------------------
// Shared test helpers
// -------------------------------------------------------------------------------------------------

fn hh(seed: &str) -> HashHex {
    HashHex::new(sha256_hex(seed.as_bytes())).unwrap()
}

fn hx(s: &str) -> HexColor {
    HexColor::new(s).unwrap()
}

fn paint(s: &str) -> Paint {
    Paint::hex(&hx(s))
}

fn empty_doc(preset: Preset) -> FigSmithDocV1 {
    let mut d = FigSmithDocV1::new_empty(id("w2a"), "W2-A Regression", preset, 140.0);
    d.theme = PaletteId::OkabeIto.theme();
    d
}

fn add(d: &mut FigSmithDocV1, node: SceneNode) {
    let nid = node.id().clone();
    d.layers[0].roots.push(nid.clone());
    d.nodes.insert(nid, node);
}

fn mk_shape(
    name: &str,
    kind: ShapeKind,
    rect: [f64; 4],
    fill: Option<&str>,
    stroke: Option<&str>,
    stroke_pt: f64,
) -> ShapeNode {
    ShapeNode {
        id: id(name),
        name: name.into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        origin_mm: [rect[0], rect[1]],
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        kind,
        width_mm: rect[2],
        height_mm: rect[3],
        radius_mm: 0.0,
        corner_radius_mm: None,
        fill: fill.map(paint),
        stroke: stroke.map(paint),
        stroke_pt,
        stroke_dash: None,
        dash: None,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        fill_gradient: None,
        fill_pattern: None,
        extra_strokes: None,
        sides: None,
        inner_radius_ratio: None,
        visual_role: None,
        editorial_shader: None,
    }
}

fn mk_text(name: &str, origin: [f64; 2], font_pt: f64, ink: &str, text: &str) -> TextNode {
    TextNode {
        id: id(name),
        name: name.into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        origin_mm: origin,
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        runs: vec![Run {
            text: text.into(),
            bold: false,
            italic: false,
            baseline: Baseline::Normal,
            ink: paint(ink),
        }],
        font_pt,
        align: TextAlign::Left,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        font_family: None,
        box_width_mm: None,
        line_height: None,
        letter_spacing_em: None,
        path_id: None,
        path_offset: None,
        halo_hex: None,
        halo_pt: None,
        outlined: None,
        bio_typeset: None,
        species_mode: None,
        visual_role: None,
        editorial_shader: None,
    }
}

fn mk_group(name: &str, origin: [f64; 2], children: &[&str], panel: Option<Panel>) -> GroupNode {
    GroupNode {
        id: id(name),
        name: name.into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        origin_mm: origin,
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        children: children.iter().map(|c| id(c)).collect(),
        panel,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        clip_child_id: None,
        symbol_ref: None,
        repeat: None,
        boolean_op: None,
        visual_role: None,
        editorial_shader: None,
    }
}

fn mk_panel(
    name: &str,
    origin: [f64; 2],
    size: [f64; 2],
    px: [u32; 2],
    um_per_px: Option<f64>,
    modality: Modality,
    media_seed: &str,
) -> (SceneNode, Source) {
    let node = SceneNode::LinkedPanel(LinkedPanelNode {
        id: id(name),
        name: name.into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        origin_mm: origin,
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        source_id: id(name),
        width_mm: size[0],
        height_mm: size[1],
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        crop_rect: None,
        clip_shape: None,
        clip_radius_mm: None,
        zoom_source: None,
        visual_role: None,
        editorial_shader: None,
    });
    let src = Source {
        selector: Selector {
            app: App::Local,
            file: format!("media/{name}.png"),
            kind: SelectorKind::Image,
            key: id(name),
            artifact_id: None,
        },
        render: RenderSpec {
            preset: Preset::Nature2Col,
            width_mm: size[0],
            height_mm: size[1],
            dpi: 300,
            format: RenderFormat::Png,
        },
        history: vec![Evidence {
            source_sha256: hh(&format!("{name}-src")),
            raw_input_sha256s: vec![],
            repro_script_sha256: None,
            app_version: "1.0.0".into(),
            modality,
            audit: Some(vec![]),
            media: Media {
                mime: Mime::Png,
                sha256: hh(media_seed),
                bytes: 4096,
                native_px: Some(px),
                um_per_px,
                embedded_bar_verified: false,
            },
        }],
    };
    (node, src)
}

fn mk_data_plot(name: &str, font_size_pt: f64) -> DataBoundPlotNode {
    DataBoundPlotNode {
        id: id(name),
        name: name.into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        origin_mm: [10.0, 10.0],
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
        width_mm: 72.0,
        height_mm: 52.0,
        plot_kind: DataPlotKind::Scatter,
        title: Some("Sample Plot".into()),
        x_label: Some("Dose (nM)".into()),
        y_label: Some("Response".into()),
        show_individuals: Some(true),
        show_legend: Some(true),
        show_trend: None,
        x_range: None,
        y_range: None,
        series: vec![
            DataPlotSeries {
                id: "s1".into(),
                label: "Control".into(),
                color: "#0072B2".into(),
                shape: None,
                points: vec![DataPlotPoint {
                    x: 1.0,
                    y: 2.0,
                    size: None,
                    label: None,
                    highlight: None,
                    y_low: None,
                    y_high: None,
                }],
            },
            DataPlotSeries {
                id: "s2".into(),
                label: "Treated".into(),
                color: "#D55E00".into(),
                shape: None,
                points: vec![DataPlotPoint {
                    x: 2.0,
                    y: 5.0,
                    size: None,
                    label: None,
                    highlight: None,
                    y_low: None,
                    y_high: None,
                }],
            },
        ],
        reference_lines: None,
        source_file: None,
        source_sha256: None,
        font_size_pt: Some(font_size_pt),
    }
}

struct AsciiOnlyGlyphs;
impl GlyphCoverage for AsciiOnlyGlyphs {
    fn missing_glyphs(&self, text: &str, _bold: bool, _italic: bool) -> Vec<char> {
        text.chars()
            .filter(|c| !c.is_ascii() && !matches!(*c, '−' | 'µ' | '±' | '×' | '–' | '—'))
            .collect()
    }
}

struct ShapedStub;
impl TextMetrics for ShapedStub {
    fn text_box(&self, node: &TextNode) -> BoxMm {
        HeuristicTextMetrics::default().text_box(node)
    }
    fn is_shaped(&self) -> bool {
        true
    }
}

struct MapResolver {
    sources: BTreeMap<String, SourceObservation>,
    media: BTreeMap<String, MediaObservation>,
}
impl MapResolver {
    fn for_doc(doc: &FigSmithDocV1) -> Self {
        let mut sources = BTreeMap::new();
        let mut media = BTreeMap::new();
        for src in doc.provenance.values() {
            if let Some(ev) = src.current() {
                sources.insert(
                    src.selector.file.clone(),
                    SourceObservation::Present {
                        sha256: ev.source_sha256.clone(),
                        raw_inputs: ev.raw_input_sha256s.clone(),
                    },
                );
                media.insert(ev.media.sha256.as_str().to_owned(), MediaObservation::Verified);
            }
        }
        Self { sources, media }
    }
}
impl SourceResolver for MapResolver {
    fn source(&self, selector: &Selector) -> SourceObservation {
        self.sources
            .get(&selector.file)
            .cloned()
            .unwrap_or(SourceObservation::Missing)
    }
    fn media(&self, sha256: &HashHex) -> MediaObservation {
        self.media
            .get(sha256.as_str())
            .copied()
            .unwrap_or(MediaObservation::Missing)
    }
}

struct FixedScanner(Vec<ScanFinding>);
impl DuplicationScanner for FixedScanner {
    fn scan(&self, _panels: &[(Id, HashHex)]) -> Vec<ScanFinding> {
        self.0.clone()
    }
}

struct FixedArt(BTreeMap<String, LinkedArt>);
impl LinkedArtInspector for FixedArt {
    fn inspect(&self, media: &HashHex) -> Option<LinkedArt> {
        self.0.get(media.as_str()).cloned()
    }
}

fn full_audit(doc: &FigSmithDocV1) -> Report {
    let g = AsciiOnlyGlyphs;
    let m = ShapedStub;
    let r = MapResolver::for_doc(doc);
    let s = FixedScanner(vec![]);
    let inputs = AuditInputs {
        glyphs: Some(&g),
        text_metrics: Some(&m),
        sources: Some(&r),
        scanner: Some(&s),
        ..AuditInputs::default()
    };
    audit(doc, Target::svg(), &inputs).unwrap()
}

// =================================================================================================
// 1. color.rs (R02 F-08)
// =================================================================================================

#[test]
fn r02_f08_color_perceptual_red_green_and_tritanopia() {
    // Matplotlib Tab10 (#D62728, #2CA02C), ColorBrewer (#B2182B, #1B7837), and vivid #AA0000/#00CC00
    assert!(is_red(&hx("#D62728")));
    assert!(is_green(&hx("#2CA02C")));
    assert!(is_red(&hx("#B2182B")));
    assert!(is_green(&hx("#1B7837")));
    assert!(is_red(&hx("#AA0000")));
    assert!(is_green(&hx("#00CC00")));
    assert!(is_red(&hx("#FF0045")));
    assert!(is_green(&hx("#00FF45")));

    // Non-red/green safe accents must NOT false-positive.
    assert!(!is_red(&hx("#D55E00"))); // Okabe-Ito vermilion
    assert!(!is_green(&hx("#009E73"))); // Okabe-Ito bluish green
    assert!(!is_red(&hx("#C9265E"))); // Editorial magenta
    assert!(!is_red(&hx("#E06A65"))); // Muted coral
    assert!(!is_green(&hx("#5EB386"))); // Muted sage

    // High-lightness neutral backdrops vs translucent tints
    assert!(is_neutral_light_backdrop(&hx("#F8FAFC")));
    assert!(is_neutral_light_backdrop(&hx("#F1F5F9")));
    assert!(!is_neutral_light_backdrop(&hx("#FFE6E6")));
    assert!(!is_neutral_light_backdrop(&hx("#E6E6FF")));

    // Tritanopia collapse pair CX-25b must be caught by FIG-004!
    assert!(simulated_delta_e(&hx("#2060FF"), &hx("#209060"), CvdMode::Tritanopia) < 10.0);
    let mut d = empty_doc(Preset::Nature2Col);
    add(&mut d, SceneNode::Shape(mk_shape("a", ShapeKind::Rect, [10.0, 10.0, 20.0, 20.0], Some("#2060FF"), None, 0.0)));
    add(&mut d, SceneNode::Shape(mk_shape("b", ShapeKind::Rect, [40.0, 10.0, 20.0, 20.0], Some("#209060"), None, 0.0)));
    let r = full_audit(&d);
    assert!(
        r.warnings.iter().any(|f| f.rule == Rule::Fig004 && f.code.as_str() == "COLOR_PAIR"),
        "expected FIG-004 tritanopia warning on CX-25b, got E={:?} W={:?}",
        r.errors,
        r.warnings
    );
}

// =================================================================================================
// 2. spatial.rs & preflight.rs (R02 F-04, M-02, M-03; R03 FATAL-12)
// =================================================================================================

#[test]
fn r02_f04_svd_cancellation_and_preflight_chain_scale_parity() {
    // CX-01: scale=1000, scaleX=1000, scaleY=1e-6 -> a=1e6, d=1e-3 -> exact sigma_min = 1e-3!
    let mut p = figsmith_core::schema::Pose::uniform([10.0, 20.0], 0.0, 1000.0);
    p.scale_x = Some(1000.0);
    p.scale_y = Some(1e-6);
    let aff = pose_affine(&p);
    let (smin, smax) = aff.singular_values();
    assert!((smax - 1e6).abs() < 1e-6, "smax={smax}");
    assert!((smin - 1e-3).abs() < 1e-12, "catastrophic cancellation regression: smin={smin}");

    // Overflow-immune large scale check and zero-matrix guard
    let zero = Affine { a: 0.0, b: 0.0, c: 0.0, d: 0.0, e: 0.0, f: 0.0 };
    assert_eq!(zero.singular_values(), (0.0, 0.0));
    let refl = Affine { a: 1.0, b: 0.0, c: 0.0, d: -1.0, e: 0.0, f: 0.0 };
    assert!((refl.singular_values().0 - 1.0).abs() < 1e-12);

    // CX-03: Opposing anisotropic group (2.0, 0.5) * child (0.5, 2.0) = I -> 7.5 pt text passes BOTH audit & preflight!
    let mut d = empty_doc(Preset::Nature2Col);
    let mut txt = mk_text("t", [10.0, 20.0], 7.5, "#111827", "Opposing");
    txt.scale_x = Some(0.5);
    txt.scale_y = Some(2.0);
    d.nodes.insert(id("t"), SceneNode::Text(txt));
    let mut g = mk_group("g", [0.0, 0.0], &["t"], None);
    g.scale_x = Some(2.0);
    g.scale_y = Some(0.5);
    add(&mut d, SceneNode::Group(g));

    let rep = full_audit(&d);
    assert!(rep.codes(Rule::Fig001).is_empty(), "{:?}", rep.errors);

    let gl = AsciiOnlyGlyphs;
    let tm = ShapedStub;
    let inputs = AuditInputs {
        glyphs: Some(&gl),
        text_metrics: Some(&tm),
        ..AuditInputs::default()
    };
    let pf = evaluate_preflight_report(
        &d,
        resolve_preflight_preset("nature-2col").unwrap(),
        Target::svg(),
        &inputs,
        PreflightOptions::default(),
    );
    assert!(pf.typography.passed, "preflight must match audit chain_scale: {:?}", pf.typography);
    assert_eq!(pf.typography.observed_min_effective_pt, Some(7.5));
}

#[test]
fn r02_m02_m03_dataplot_typography_plos_bounds_and_rotated_line_and_stroke_bleed() {
    // CX-24: DataPlot fontSizePt=8.5 on plos-pace (8.0 pt floor) renders legend at 6.97 pt -> BOTH audit & preflight catch!
    let mut d = empty_doc(Preset::PlosPace);
    d.artboard.width_mm = 132.1;
    add(&mut d, SceneNode::DataPlot(mk_data_plot("dp", 8.5)));
    let r = full_audit(&d);
    assert!(r.codes(Rule::Fig001).contains(&"SMALL_TYPE"), "{:?}", r.errors);
    let gl = AsciiOnlyGlyphs;
    let tm = ShapedStub;
    let pf = evaluate_preflight_report(
        &d,
        resolve_preflight_preset("plos-pace").unwrap(),
        Target::raster(figsmith_core::auditor::TargetFormat::Tiff, 300),
        &AuditInputs {
            glyphs: Some(&gl),
            text_metrics: Some(&tm),
            ..AuditInputs::default()
        },
        PreflightOptions::default(),
    );
    assert!(!pf.typography.passed, "preflight must catch DataPlot sub-8pt ticks/legend");
    assert!(pf.typography.observed_min_effective_pt.unwrap() < 8.0);

    // CX-23: plos-pace width 66.5 mm (< 66.8 mm) fails BOTH audit and preflight consistently!
    let mut d_plos = empty_doc(Preset::PlosPace);
    d_plos.artboard.width_mm = 66.5;
    let r_plos = full_audit(&d_plos);
    assert!(r_plos.codes(Rule::Fig006).contains(&"WIDTH"));
    let pf_plos = evaluate_preflight_report(
        &d_plos,
        resolve_preflight_preset("plos-pace").unwrap(),
        Target::raster(figsmith_core::auditor::TargetFormat::Tiff, 300),
        &AuditInputs::default(),
        PreflightOptions::default(),
    );
    assert!(!pf_plos.dimensions.width_within_bounds, "66.5 mm must fail plos-pace [66.8, 190.5]");

    // CX-12: Shape::Line w=40, h=40 at [10, 5], rot=-45 deg -> horizontal line at y=5 -> NO false OUTSIDE!
    let mut d_line = empty_doc(Preset::Nature2Col);
    let mut ln = mk_shape("ln", ShapeKind::Line, [10.0, 5.0, 40.0, 40.0], None, Some("#111827"), 1.0);
    ln.rotation_deg = -45.0;
    add(&mut d_line, SceneNode::Shape(ln));
    let r_line = full_audit(&d_line);
    assert!(
        !r_line.codes(Rule::Fig006).contains(&"OUTSIDE"),
        "CX-12 rotated horizontal line falsely flagged OUTSIDE: {:?}",
        r_line.errors
    );

    // CX-13: Shape::Rect at x=0.0 with 20 pt stroke bleeds 3.528 mm off page -> MUST trigger OUTSIDE!
    let mut d_bleed = empty_doc(Preset::Nature2Col);
    add(
        &mut d_bleed,
        SceneNode::Shape(mk_shape(
            "thick",
            ShapeKind::Rect,
            [0.0, 10.0, 20.0, 20.0],
            Some("#0072B2"),
            Some("#111827"),
            20.0,
        )),
    );
    let r_bleed = full_audit(&d_bleed);
    assert!(
        r_bleed.codes(Rule::Fig006).contains(&"OUTSIDE"),
        "CX-13 20pt stroke bleed missed: {:?}",
        r_bleed.errors
    );
}

#[test]
fn r03_fatal12_batch_routing_avoids_obstacles_and_nudges_parallel_bus() {
    let mut d = empty_doc(Preset::Nature2Col);
    // Source boxes on left, target boxes on right, obstacle box in the middle.
    add(&mut d, SceneNode::Shape(mk_shape("src1", ShapeKind::Rect, [10.0, 20.0, 16.0, 12.0], Some("#0072B2"), None, 0.0)));
    add(&mut d, SceneNode::Shape(mk_shape("src2", ShapeKind::Rect, [10.0, 45.0, 16.0, 12.0], Some("#0072B2"), None, 0.0)));
    add(&mut d, SceneNode::Shape(mk_shape("obs", ShapeKind::Rect, [55.0, 18.0, 20.0, 42.0], Some("#E69F00"), None, 0.0)));
    add(&mut d, SceneNode::Shape(mk_shape("dst1", ShapeKind::Rect, [105.0, 20.0, 16.0, 12.0], Some("#009E73"), None, 0.0)));
    add(&mut d, SceneNode::Shape(mk_shape("dst2", ShapeKind::Rect, [105.0, 45.0, 16.0, 12.0], Some("#009E73"), None, 0.0)));

    let mk_conn = |name: &str, f: &str, fp: &str, t: &str, tp: &str| {
        SceneNode::Connector(ConnectorNode {
            id: id(name),
            name: name.into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            from: Endpoint { node_id: id(f), port: id(fp) },
            to: Endpoint { node_id: id(t), port: id(tp) },
            kind: ConnectorKind::Activation,
            route: Route::AutoOrthogonal,
            stroke: paint("#111827"),
            stroke_pt: 1.0,
            bend_mm: None,
            badge: None,
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        })
    };
    add(&mut d, mk_conn("c1", "src1", "east", "dst1", "west"));
    add(&mut d, mk_conn("c2", "src2", "east", "dst2", "west"));
    // Away-facing connector exiting West of dst1 back to src1 East must NOT slice through dst1!
    add(&mut d, mk_conn("c3", "src1", "west", "dst1", "east"));

    let tree = SceneTree::build(&d).unwrap();
    let geom = SceneGeometry::build(&d, &tree, &HeuristicTextMetrics::default());
    assert!(geom.route_paths.contains_key("c1"));
    assert!(geom.route_paths.contains_key("c2"));
    assert!(geom.route_paths.contains_key("c3"));

    let seg_pierces_rect = |p0: [f64; 2], p1: [f64; 2], r: [f64; 4]| -> bool {
        let eps = 1e-4;
        let [x0, y0, x1, y1] = [r[0] + eps, r[1] + eps, r[2] - eps, r[3] - eps];
        let dx = p1[0] - p0[0];
        let dy = p1[1] - p0[1];
        let mut t0 = 0.0_f64;
        let mut t1 = 1.0_f64;
        for (p, q) in [
            (-dx, p0[0] - x0),
            (dx, x1 - p0[0]),
            (-dy, p0[1] - y0),
            (dy, y1 - p0[1]),
        ] {
            if p.abs() < 1e-12 {
                if q < 0.0 {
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
        t1 - t0 > 1e-4
    };
    let obs_rect = [55.0, 18.0, 75.0, 60.0];
    let src1_rect = [10.0, 20.0, 26.0, 32.0];
    let dst1_rect = [105.0, 20.0, 121.0, 32.0];
    for cid in ["c1", "c2", "c3"] {
        let wps = &geom.routes[cid];
        for seg in wps.windows(2) {
            assert!(
                !seg_pierces_rect(seg[0], seg[1], obs_rect),
                "{cid} pierced middle obstacle: {wps:?}"
            );
            assert!(
                !seg_pierces_rect(seg[0], seg[1], src1_rect),
                "{cid} pierced src1 box: {wps:?}"
            );
            assert!(
                !seg_pierces_rect(seg[0], seg[1], dst1_rect),
                "{cid} pierced dst1 box: {wps:?}"
            );
        }
    }
    // Batch nudging separates parallel horizontal segments sharing a corridor.
    assert_ne!(geom.routes["c1"], geom.routes["c2"]);
}

// =================================================================================================
// 3. auditor.rs FIG-008 (R02 F-02, F-03)
// =================================================================================================

#[test]
fn r02_f02_fig008_group_isolation_opacity_ellipse_glyph_grid_and_halo() {
    // CX-15a: #000000 text at opacity=0.05 on #FFFFFF renders #F2F2F2 (CR 1.12:1) -> CONTRAST error!
    let mut d_a = empty_doc(Preset::Nature2Col);
    let mut t_a = mk_text("t", [10.0, 20.0], 8.0, "#000000", "Faint");
    t_a.opacity = 0.05;
    add(&mut d_a, SceneNode::Text(t_a));
    assert!(full_audit(&d_a).codes(Rule::Fig008).contains(&"CONTRAST"));

    // Non-Normal blendMode on TextNode -> FIG-008 Incomplete(Unsupported)!
    let mut d_bm = empty_doc(Preset::Nature2Col);
    let mut t_bm = mk_text("t", [10.0, 20.0], 8.0, "#000000", "Screen");
    t_bm.blend_mode = Some(BlendMode::Screen);
    add(&mut d_bm, SceneNode::Text(t_bm));
    let r_bm = full_audit(&d_bm);
    assert_eq!(r_bm.check(Rule::Fig008).status, CheckStatus::Incomplete);
    assert_eq!(r_bm.check(Rule::Fig008).reason, Some(Reason::Unsupported));

    // CX-15b: #FFFFFF text at [11, 13] in empty AABB corner of #000000 Ellipse [10..50, 10..50] -> CONTRAST!
    let mut d_b = empty_doc(Preset::Nature2Col);
    add(&mut d_b, SceneNode::Shape(mk_shape("ell", ShapeKind::Ellipse, [10.0, 10.0, 40.0, 40.0], Some("#000000"), None, 0.0)));
    add(&mut d_b, SceneNode::Text(mk_text("t", [11.0, 13.0], 8.0, "#FFFFFF", "White")));
    assert!(
        full_audit(&d_b).codes(Rule::Fig008).contains(&"CONTRAST"),
        "CX-15b white text in empty corner of black ellipse must fail CONTRAST"
    );

    // CX-15c: #000000 text baseline at y=20.1 sits 0.1 mm below black rect [10..70, 10..20],
    // while glyph body spans y=[17.5..20.7] over black -> CONTRAST!
    let mut d_c = empty_doc(Preset::Nature2Col);
    add(&mut d_c, SceneNode::Shape(mk_shape("blk", ShapeKind::Rect, [10.0, 10.0, 60.0, 10.0], Some("#000000"), None, 0.0)));
    add(&mut d_c, SceneNode::Text(mk_text("t", [15.0, 20.1], 8.0, "#000000", "OverBlack")));
    assert!(
        full_audit(&d_c).codes(Rule::Fig008).contains(&"CONTRAST"),
        "CX-15c glyph-body grid sampling must catch black-on-black text"
    );

    // CX-15d: haloPt=0.001 cannot bypass contrast over black rect -> CONTRAST!
    let mut d_d = empty_doc(Preset::Nature2Col);
    add(&mut d_d, SceneNode::Shape(mk_shape("blk", ShapeKind::Rect, [5.0, 5.0, 60.0, 30.0], Some("#000000"), None, 0.0)));
    let mut t_d = mk_text("t", [10.0, 20.0], 8.0, "#000000", "TinyHalo");
    t_d.halo_hex = Some(hx("#FFFFFF"));
    t_d.halo_pt = Some(0.001);
    add(&mut d_d, SceneNode::Text(t_d));
    assert!(full_audit(&d_d).codes(Rule::Fig008).contains(&"CONTRAST"));

    // Effective haloPt=1.5 passes contrast cleanly.
    if let Some(SceneNode::Text(t)) = d_d.nodes.get_mut("t") {
        t.halo_pt = Some(1.5);
    }
    assert!(full_audit(&d_d).codes(Rule::Fig008).is_empty());

    // CX-15e: <g opacity="0.5"> containing black rect then coextensive white rect over #FFFFFF artboard
    // renders #FFFFFF (7.00:1 for #595959 text) -> ZERO false LOW_CONTRAST!
    let mut d_e = empty_doc(Preset::Nature2Col);
    d_e.nodes.insert(
        id("r_blk"),
        SceneNode::Shape(mk_shape("r_blk", ShapeKind::Rect, [5.0, 5.0, 60.0, 30.0], Some("#000000"), None, 0.0)),
    );
    d_e.nodes.insert(
        id("r_wht"),
        SceneNode::Shape(mk_shape("r_wht", ShapeKind::Rect, [5.0, 5.0, 60.0, 30.0], Some("#FFFFFF"), None, 0.0)),
    );
    let mut grp = mk_group("g_iso", [0.0, 0.0], &["r_blk", "r_wht"], None);
    grp.opacity = 0.5;
    add(&mut d_e, SceneNode::Group(grp));
    add(&mut d_e, SceneNode::Text(mk_text("t", [15.0, 20.0], 8.0, "#595959", "Readable")));
    let r_e = full_audit(&d_e);
    assert!(
        r_e.codes(Rule::Fig008).is_empty(),
        "CX-15e group isolation regression: {:?}",
        r_e.warnings
    );
}

#[test]
fn r02_f03_fig008_connector_scale_width_profile_boolean_op_and_microplate() {
    // CX-15f: Connector strokePt=0.1 inside group scale=5.0 renders 0.1 pt in page space -> HAIRLINE!
    let mut d = empty_doc(Preset::Nature2Col);
    d.nodes.insert(id("a"), SceneNode::Shape(mk_shape("a", ShapeKind::Rect, [2.0, 2.0, 4.0, 4.0], Some("#0072B2"), None, 0.0)));
    d.nodes.insert(id("b"), SceneNode::Shape(mk_shape("b", ShapeKind::Rect, [10.0, 2.0, 4.0, 4.0], Some("#D55E00"), None, 0.0)));
    d.nodes.insert(
        id("c1"),
        SceneNode::Connector(ConnectorNode {
            id: id("c1"),
            name: "c1".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            from: Endpoint { node_id: id("a"), port: id("east") },
            to: Endpoint { node_id: id("b"), port: id("west") },
            kind: ConnectorKind::Activation,
            route: Route::Straight,
            stroke: paint("#111827"),
            stroke_pt: 0.1,
            bend_mm: None,
            badge: None,
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    let mut g5 = mk_group("g5", [5.0, 5.0], &["a", "b", "c1"], None);
    g5.scale = 5.0;
    add(&mut d, SceneNode::Group(g5));
    assert!(full_audit(&d).codes(Rule::Fig008).contains(&"HAIRLINE"));

    // VectorPath width_profile with 0.01+0.01 mm = 0.0567 pt -> HAIRLINE!
    let mut d_vp = empty_doc(Preset::Nature2Col);
    add(
        &mut d_vp,
        SceneNode::VectorPath(VectorPathNode {
            id: id("vp"),
            name: "vp".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            anchors: vec![
                PathAnchor { x: 0.0, y: 0.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
                PathAnchor { x: 30.0, y: 0.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
            ],
            closed: false,
            fill: None,
            stroke: Some(paint("#111827")),
            stroke_pt: 1.0,
            dash: None,
            line_cap: None,
            line_join: None,
            marker_start: None,
            marker_end: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
            subpaths: None,
            fill_rule: None,
            width_profile: Some(vec![
                WidthStopSpec { t: 0.0, left_mm: 0.01, right_mm: 0.01 },
                WidthStopSpec { t: 1.0, left_mm: 0.5, right_mm: 0.5 },
            ]),
            nib_angle_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    assert!(full_audit(&d_vp).codes(Rule::Fig008).contains(&"HAIRLINE"));

    // Group.boolean_op lead strokePt=0.1 inside scale=5.0 -> renders 0.1 pt in page space -> HAIRLINE!
    let mut d_bool = empty_doc(Preset::Nature2Col);
    d_bool.nodes.insert(id("ba"), SceneNode::Shape(mk_shape("ba", ShapeKind::Rect, [0.0, 0.0, 10.0, 10.0], Some("#0072B2"), Some("#111827"), 0.1)));
    d_bool.nodes.insert(id("bb"), SceneNode::Shape(mk_shape("bb", ShapeKind::Rect, [5.0, 0.0, 10.0, 10.0], Some("#0072B2"), None, 0.0)));
    let mut bg = mk_group("bg", [10.0, 10.0], &["ba", "bb"], None);
    bg.scale = 5.0;
    bg.boolean_op = Some(BooleanOpKind::Unite);
    add(&mut d_bool, SceneNode::Group(bg));
    assert!(full_audit(&d_bool).codes(Rule::Fig008).contains(&"HAIRLINE"));

    // Shrunk Microplate (scale=0.5) -> well outline 0.125 pt -> HAIRLINE!
    let mut d_mp = empty_doc(Preset::Nature2Col);
    add(
        &mut d_mp,
        SceneNode::Microplate(MicroplateNode {
            id: id("mp"),
            name: "mp".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 10.0],
            rotation_deg: 0.0,
            scale: 0.5,
            flip_x: false,
            flip_y: false,
            shadow: false,
            format: 6,
            width_mm: 40.0,
            wells: (0..6)
                .map(|_| Well { value: Some(1.0), status: WellStatus::Ok, fill: None })
                .collect(),
            source_id: None,
            color_encoding: None,
            color_ramp: None,
            show_colorbar: None,
            units: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    assert!(full_audit(&d_mp).codes(Rule::Fig008).contains(&"HAIRLINE"));
}

// =================================================================================================
// 4. FIG-003 & FIG-015 Shear Bypass & Symmetry (R02 F-05, M-05)
// =================================================================================================

#[test]
fn r02_f05_m05_equal_norm_shear_and_symmetric_stretch() {
    // CX-06: skewX=78.463, scaleY=0.2 has unit column norms (1.0, 1.0) but sigma_max/sigma_min = 9.90!
    let mut d = empty_doc(Preset::Nature2Col);
    let (mut panel, src) = mk_panel("sh", [10.0, 10.0], [72.0, 72.0], [1000, 1000], None, Modality::Plot, "cx06");
    if let SceneNode::LinkedPanel(p) = &mut panel {
        p.skew_x_deg = Some(78.463);
        p.scale_y = Some(0.2);
    }
    add(&mut d, panel);
    d.provenance.insert(id("sh"), src);
    let r = full_audit(&d);
    assert!(r.codes(Rule::Fig003).contains(&"LOW_DPI"), "expected LOW_DPI (~250.7 < 300): {:?}", r.errors);
    assert!(r.codes(Rule::Fig003).contains(&"STRETCH"), "expected STRETCH: {:?}", r.errors);
    assert!(r.codes(Rule::Fig015).contains(&"DISTORTION"), "expected DISTORTION: {:?}", r.warnings);

    // CX-07a & CX-07b: Symmetric 2.03% stretch in EITHER X or Y triggers FIG-003 STRETCH!
    for (w, h) in [(61.218, 60.0), (60.0, 61.218)] {
        let mut ds = empty_doc(Preset::Nature2Col);
        let (p, s) = mk_panel("p", [10.0, 10.0], [w, h], [1000, 1000], None, Modality::Blot, "cx07");
        add(&mut ds, p);
        ds.provenance.insert(id("p"), s);
        assert!(
            full_audit(&ds).codes(Rule::Fig003).contains(&"STRETCH"),
            "symmetric stretch ({w}x{h}) must trigger STRETCH"
        );
    }
}

// =================================================================================================
// 5. FIG-005 Overlaps, 100% Clipping, and Occlusion (R02 F-06)
// =================================================================================================

#[test]
fn r02_f06_fig005_rotated_obb_100pct_clip_and_all_obscuring_nodes() {
    // CX-09: Parallel -45 deg rotated labels with clean gap -> ZERO false OVERLAP!
    let mut d_rot = empty_doc(Preset::Nature2Col);
    let mut t1 = mk_text("t1", [30.0, 60.0], 8.0, "#111827", "Treatment_Group_01");
    t1.rotation_deg = -45.0;
    let mut t2 = mk_text("t2", [38.0, 60.0], 8.0, "#111827", "Treatment_Group_02");
    t2.rotation_deg = -45.0;
    add(&mut d_rot, SceneNode::Text(t1));
    add(&mut d_rot, SceneNode::Text(t2));
    assert!(
        !full_audit(&d_rot).codes(Rule::Fig005).contains(&"OVERLAP"),
        "CX-09 parallel rotated labels must not falsely overlap"
    );

    // CX-10: 100%-clipped text node outside mask -> MUST fire CLIP!
    let mut d_clip = empty_doc(Preset::Nature2Col);
    d_clip.nodes.insert(id("m"), SceneNode::Shape(mk_shape("m", ShapeKind::Rect, [0.0, 0.0, 10.0, 10.0], Some("#FFFFFF"), None, 0.0)));
    d_clip.nodes.insert(id("t"), SceneNode::Text(mk_text("t", [50.0, 50.0], 8.0, "#111827", "Vanished")));
    let mut gc = mk_group("gc", [5.0, 5.0], &["m", "t"], None);
    gc.clip_child_id = Some(id("m"));
    add(&mut d_clip, SceneNode::Group(gc));
    assert!(
        full_audit(&d_clip).codes(Rule::Fig005).contains(&"CLIP"),
        "CX-10 100%-clipped text must fire CLIP"
    );

    // CX-11: opacity=0.99 black rect over text -> OBSCURED!
    let mut d_op = empty_doc(Preset::Nature2Col);
    add(&mut d_op, SceneNode::Text(mk_text("t", [15.0, 20.0], 8.0, "#111827", "Hidden")));
    let mut cover = mk_shape("cover", ShapeKind::Rect, [10.0, 14.0, 30.0, 10.0], Some("#000000"), None, 0.0);
    cover.opacity = 0.99;
    add(&mut d_op, SceneNode::Shape(cover));
    assert!(full_audit(&d_op).codes(Rule::Fig005).contains(&"OBSCURED"));

    // CX-27: DataPlot painted over text -> OBSCURED!
    let mut d_dp = empty_doc(Preset::Nature2Col);
    add(&mut d_dp, SceneNode::Text(mk_text("t", [20.0, 30.0], 8.0, "#111827", "UnderPlot")));
    add(&mut d_dp, SceneNode::DataPlot(mk_data_plot("dp", 8.0)));
    assert!(full_audit(&d_dp).codes(Rule::Fig005).contains(&"OBSCURED"));
}

// =================================================================================================
// 6. FIG-013 Forensics (R02 F-07 + C2 FATAL-1/2, MAJOR-2/3)
// =================================================================================================

#[test]
fn r02_f07_c2_fig013_zoom_spoof_inverted_blot_warning_downgrade_and_disjoint_crops() {
    // CX-18a / C2 MAJOR-2: cropRect.w = 0.999998 + zoomSource spoof -> blocked as Error DUPLICATE!
    let mut d_spoof = empty_doc(Preset::Nature2Col);
    let (pa, sa) = mk_panel("pa", [5.0, 5.0], [40.0, 30.0], [1200, 900], None, Modality::Blot, "same-blot");
    let (mut pb, sb) = mk_panel("pb", [55.0, 5.0], [40.0, 30.0], [1200, 900], None, Modality::Blot, "same-blot");
    if let SceneNode::LinkedPanel(p) = &mut pb {
        p.crop_rect = Some(NormRect { x: 0.0, y: 0.0, w: 0.999998, h: 1.0 });
        p.zoom_source = Some(ZoomSource {
            panel_id: id("pa"),
            rect_norm: NormRect { x: 0.0, y: 0.0, w: 0.05, h: 0.05 },
            show_callout_lines: Some(false),
            stroke: None,
            stroke_pt: None,
        });
    }
    add(&mut d_spoof, pa);
    add(&mut d_spoof, pb);
    d_spoof.provenance.insert(id("pa"), sa);
    d_spoof.provenance.insert(id("pb"), sb);
    let r_spoof = full_audit(&d_spoof);
    assert!(
        r_spoof.errors.iter().any(|f| f.rule == Rule::Fig013 && f.code.as_str() == "DUPLICATE"),
        "CX-18a zoomSource spoof must remain blocking Error DUPLICATE"
    );

    // C2 MAJOR-3 (Trap C): Disjoint plain cropRects of one raw blot scan -> NOT duplicates!
    let mut d_disj = empty_doc(Preset::Nature2Col);
    let (mut pl, sl) = mk_panel("left", [5.0, 5.0], [30.0, 30.0], [1200, 1200], None, Modality::Blot, "raw-blot");
    let (mut pr, sr) = mk_panel("right", [45.0, 5.0], [30.0, 30.0], [1200, 1200], None, Modality::Blot, "raw-blot");
    if let SceneNode::LinkedPanel(p) = &mut pl {
        p.crop_rect = Some(NormRect { x: 0.0, y: 0.0, w: 0.45, h: 1.0 });
    }
    if let SceneNode::LinkedPanel(p) = &mut pr {
        p.crop_rect = Some(NormRect { x: 0.55, y: 0.0, w: 0.45, h: 1.0 });
    }
    add(&mut d_disj, pl);
    add(&mut d_disj, pr);
    d_disj.provenance.insert(id("left"), sl);
    d_disj.provenance.insert(id("right"), sr);
    assert!(
        full_audit(&d_disj).codes(Rule::Fig013).is_empty(),
        "disjoint cropRects of one raw blot must not be flagged as DUPLICATE"
    );

    // C2 MAJOR-3 (Trap D): Hidden draft duplicate (`visible: false`) ignored!
    let mut d_hid = empty_doc(Preset::Nature2Col);
    let (p1, s1) = mk_panel("p1", [5.0, 5.0], [30.0, 30.0], [1200, 1200], None, Modality::Blot, "dup");
    let (mut p2, s2) = mk_panel("p2", [45.0, 5.0], [30.0, 30.0], [1200, 1200], None, Modality::Blot, "dup");
    p2.set_visible(false);
    add(&mut d_hid, p1);
    add(&mut d_hid, p2);
    d_hid.provenance.insert(id("p1"), s1);
    d_hid.provenance.insert(id("p2"), s2);
    assert!(full_audit(&d_hid).codes(Rule::Fig013).is_empty());

    // CX-18b (inverted blot NCC = -1.0 -> Error) vs C2 FATAL-1 (heuristic NCC = 0.985 on distinct sha256 -> Warning)!
    let mut d_two = empty_doc(Preset::Nature2Col);
    let (b1, sb1) = mk_panel("b1", [5.0, 5.0], [40.0, 30.0], [1200, 900], None, Modality::Blot, "blot-1");
    let (b2, sb2) = mk_panel("b2", [55.0, 5.0], [40.0, 30.0], [1200, 900], None, Modality::Blot, "blot-2");
    add(&mut d_two, b1);
    add(&mut d_two, b2);
    d_two.provenance.insert(id("b1"), sb1);
    d_two.provenance.insert(id("b2"), sb2);

    let g = AsciiOnlyGlyphs;
    let m = ShapedStub;
    let res = MapResolver::for_doc(&d_two);

    let inv_scanner = FixedScanner(vec![ScanFinding {
        seam: false,
        node_ids: vec![id("b1"), id("b2")],
        score: -1.0,
    }]);
    let r_inv = audit(
        &d_two,
        Target::svg(),
        &AuditInputs {
            glyphs: Some(&g),
            text_metrics: Some(&m),
            sources: Some(&res),
            scanner: Some(&inv_scanner),
            ..AuditInputs::default()
        },
    )
    .unwrap();
    assert!(
        r_inv.errors.iter().any(|f| f.rule == Rule::Fig013 && f.code.as_str() == "DUPLICATE"),
        "CX-18b exact inverted blot (NCC=-1.0) must trigger Error DUPLICATE"
    );

    let heur_scanner = FixedScanner(vec![ScanFinding {
        seam: false,
        node_ids: vec![id("b1"), id("b2")],
        score: 0.985,
    }]);
    let r_heur = audit(
        &d_two,
        Target::svg(),
        &AuditInputs {
            glyphs: Some(&g),
            text_metrics: Some(&m),
            sources: Some(&res),
            scanner: Some(&heur_scanner),
            ..AuditInputs::default()
        },
    )
    .unwrap();
    assert!(
        r_heur.warnings.iter().any(|f| f.rule == Rule::Fig013 && f.code.as_str() == "DUPLICATE"),
        "C2 FATAL-1 heuristic NCC match across distinct files must downgrade to Warning"
    );
    assert!(
        !r_heur.errors.iter().any(|f| f.rule == Rule::Fig013),
        "heuristic match must NOT hard-block export"
    );
    assert_eq!(r_heur.status, GateStatus::Review);
    assert!(r_heur.may_publish(true));
}

// =================================================================================================
// 7. FIG-004 Bypasses & Neutral Backdrop Exemption (R02 F-08)
// =================================================================================================

#[test]
fn r02_f08_fig004_extra_strokes_flat_gradient_translucent_filled_strokes_and_neutral_context() {
    // CX-29: extraStrokes with strokePt=0.0 must be audited!
    let mut d_ex = empty_doc(Preset::Nature2Col);
    let mut s1 = mk_shape("s1", ShapeKind::Rect, [10.0, 10.0, 20.0, 20.0], None, None, 0.0);
    s1.extra_strokes = Some(vec![ExtraStroke {
        stroke: paint("#FF0000"),
        stroke_pt: 2.0,
        dash: None,
        opacity: None,
        under_fill: None,
    }]);
    let mut s2 = mk_shape("s2", ShapeKind::Rect, [30.0, 10.0, 20.0, 20.0], None, None, 0.0);
    s2.extra_strokes = Some(vec![ExtraStroke {
        stroke: paint("#00FF00"),
        stroke_pt: 2.0,
        dash: None,
        opacity: None,
        under_fill: None,
    }]);
    add(&mut d_ex, SceneNode::Shape(s1));
    add(&mut d_ex, SceneNode::Shape(s2));
    assert!(full_audit(&d_ex).codes(Rule::Fig004).contains(&"RED_GREEN"));

    // CX-08b: Flat 2-stop gradient must not bypass RED_GREEN or COLOR_PAIR!
    let mut d_fg = empty_doc(Preset::Nature2Col);
    let mut g1 = mk_shape("g1", ShapeKind::Rect, [10.0, 10.0, 20.0, 20.0], None, None, 0.0);
    g1.fill_gradient = Some(FillGradient::Linear {
        angle_deg: 0.0,
        stops: vec![
            GradientStop { offset: 0.0, color: paint("#FF0000"), opacity: Some(1.0) },
            GradientStop { offset: 1.0, color: paint("#FF0000"), opacity: Some(1.0) },
        ],
    });
    let mut g2 = mk_shape("g2", ShapeKind::Rect, [60.0, 10.0, 20.0, 20.0], None, None, 0.0);
    g2.fill_gradient = Some(FillGradient::Linear {
        angle_deg: 0.0,
        stops: vec![
            GradientStop { offset: 0.0, color: paint("#00FF00"), opacity: Some(1.0) },
            GradientStop { offset: 1.0, color: paint("#00FF00"), opacity: Some(1.0) },
        ],
    });
    add(&mut d_fg, SceneNode::Shape(g1));
    add(&mut d_fg, SceneNode::Shape(g2));
    let r_fg = full_audit(&d_fg);
    assert!(r_fg.codes(Rule::Fig004).contains(&"RED_GREEN"));

    // Flat 2-stop Matplotlib red/green gradient (ΔE_CVD = 4.61 < 12) triggers BOTH RED_GREEN and COLOR_PAIR!
    let mut d_fg2 = empty_doc(Preset::Nature2Col);
    let mut g3 = mk_shape("g3", ShapeKind::Rect, [10.0, 10.0, 20.0, 20.0], None, None, 0.0);
    g3.fill_gradient = Some(FillGradient::Linear {
        angle_deg: 0.0,
        stops: vec![
            GradientStop { offset: 0.0, color: paint("#D62728"), opacity: Some(1.0) },
            GradientStop { offset: 1.0, color: paint("#D62728"), opacity: Some(1.0) },
        ],
    });
    let mut g4 = mk_shape("g4", ShapeKind::Rect, [60.0, 10.0, 20.0, 20.0], None, None, 0.0);
    g4.fill_gradient = Some(FillGradient::Linear {
        angle_deg: 0.0,
        stops: vec![
            GradientStop { offset: 0.0, color: paint("#2CA02C"), opacity: Some(1.0) },
            GradientStop { offset: 1.0, color: paint("#2CA02C"), opacity: Some(1.0) },
        ],
    });
    add(&mut d_fg2, SceneNode::Shape(g3));
    add(&mut d_fg2, SceneNode::Shape(g4));
    let r_fg2 = full_audit(&d_fg2);
    assert!(r_fg2.codes(Rule::Fig004).contains(&"RED_GREEN"));
    assert!(r_fg2.codes(Rule::Fig004).contains(&"COLOR_PAIR"));

    // CX-26a: Translucent fills composited over white (#FFE6E6 vs #E6E6FF) collapse under CVD -> COLOR_PAIR!
    let mut d_tr = empty_doc(Preset::Nature2Col);
    let mut a = mk_shape("a", ShapeKind::Rect, [10.0, 10.0, 20.0, 20.0], Some("#FF0000"), None, 0.0);
    a.opacity = 0.1;
    let mut b = mk_shape("b", ShapeKind::Rect, [40.0, 10.0, 20.0, 20.0], Some("#0000FF"), None, 0.0);
    b.opacity = 0.1;
    add(&mut d_tr, SceneNode::Shape(a));
    add(&mut d_tr, SceneNode::Shape(b));
    assert!(full_audit(&d_tr).codes(Rule::Fig004).contains(&"COLOR_PAIR"));

    // CX-26b: Filled white boxes with indistinguishable colored borders (#0072B2 vs #0074B4) -> COLOR_PAIR!
    let mut d_fs = empty_doc(Preset::Nature2Col);
    add(&mut d_fs, SceneNode::Shape(mk_shape("a", ShapeKind::Rect, [10.0, 10.0, 20.0, 20.0], Some("#FFFFFF"), Some("#0072B2"), 1.5)));
    add(&mut d_fs, SceneNode::Shape(mk_shape("b", ShapeKind::Rect, [40.0, 10.0, 20.0, 20.0], Some("#FFFFFF"), Some("#0074B4"), 1.5)));
    assert!(full_audit(&d_fs).codes(Rule::Fig004).contains(&"COLOR_PAIR"));

    // Neutral light backdrops (L* >= 92, C* <= 6) and VisualRole::Context exempt from COLOR_PAIR!
    let mut d_ctx = empty_doc(Preset::Nature2Col);
    let mut card1 = mk_shape("card1", ShapeKind::Rect, [10.0, 10.0, 40.0, 30.0], Some("#F8FAFC"), None, 0.0);
    let mut card2 = mk_shape("card2", ShapeKind::Rect, [60.0, 10.0, 40.0, 30.0], Some("#F1F5F9"), None, 0.0);
    let mut ctx_box = mk_shape("ctx", ShapeKind::Rect, [110.0, 10.0, 40.0, 30.0], Some("#E2E8F0"), None, 0.0);
    ctx_box.visual_role = Some(VisualRole::Context);
    card1.visual_role = Some(VisualRole::Context);
    card2.visual_role = None; // high-lightness neutral backdrop even without explicit VisualRole
    add(&mut d_ctx, SceneNode::Shape(card1));
    add(&mut d_ctx, SceneNode::Shape(card2));
    add(&mut d_ctx, SceneNode::Shape(ctx_box));
    assert!(
        !full_audit(&d_ctx).codes(Rule::Fig004).contains(&"COLOR_PAIR"),
        "neutral backdrop cards / VisualRole::Context must not trigger COLOR_PAIR"
    );
}

// =================================================================================================
// 8. FIG-011, FIG-001/002/007/009/010/015 & R04 MAJOR-09
// =================================================================================================

#[test]
fn r02_f09_m02_m04_m07_m08_m09_m10_and_r04_chirality() {
    // CX-02: 6.0 pt H₂O subscript renders at 4.2 pt (< 5.0 pt on Nature) -> FIG-001 SMALL_TYPE!
    let mut d_sub = empty_doc(Preset::Nature2Col);
    let mut h2o = mk_text("h2o", [10.0, 20.0], 6.0, "#111827", "H");
    h2o.runs = vec![
        Run { text: "H".into(), bold: false, italic: false, baseline: Baseline::Normal, ink: paint("#111827") },
        Run { text: "2".into(), bold: false, italic: false, baseline: Baseline::Sub, ink: paint("#111827") },
        Run { text: "O".into(), bold: false, italic: false, baseline: Baseline::Normal, ink: paint("#111827") },
    ];
    add(&mut d_sub, SceneNode::Text(h2o));
    assert!(full_audit(&d_sub).codes(Rule::Fig001).contains(&"SMALL_TYPE"));

    // CX-05: DataPlot with non-ASCII emoji/CJK + missing source_file -> FIG-002 MISSING_GLYPH & FIG-011 MISSING_SOURCE_FILE!
    let mut d_dp = empty_doc(Preset::Nature2Col);
    let mut dp = mk_data_plot("dp", 8.0);
    dp.title = Some("🧬 中文测试".into());
    dp.source_file = Some("sources/does_not_exist.csv".into());
    dp.source_sha256 = Some("f".repeat(64));
    add(&mut d_dp, SceneNode::DataPlot(dp));
    let r_dp = full_audit(&d_dp);
    assert!(r_dp.codes(Rule::Fig002).contains(&"MISSING_GLYPH"));
    assert!(r_dp.codes(Rule::Fig011).contains(&"MISSING_SOURCE_FILE"));

    // CX-17: App::Local source with rawInputSha256s and empty observed raw_inputs does NOT spuriously stale!
    let (_, mut loc_src) = mk_panel("loc", [10.0, 10.0], [40.0, 30.0], [1200, 900], None, Modality::Blot, "loc");
    loc_src.history[0].raw_input_sha256s = vec![hh("raw1")];
    let st = check_staleness(
        &loc_src,
        &SourceObservation::Present {
            sha256: loc_src.history[0].source_sha256.clone(),
            raw_inputs: vec![],
        },
        MediaObservation::Verified,
    );
    assert!(!st.raw_changed && !st.source_changed);

    // CX-14 / CX-30: scale=0.3, labelPt=26.667 -> 8.0001 pt passes LABEL_SIZE (tolerance 1e-3) after fix!
    // CX-31: 0.26 mm vertical jitter between side-by-side panels stays in reading order ("a" left, "b" right)!
    let mut d_p = empty_doc(Preset::Nature2Col);
    let mut g1 = mk_group(
        "p_left",
        [10.0, 10.26],
        &[],
        Some(Panel {
            frame: BoxMm { x: 0.0, y: 0.0, w: 60.0, h: 40.0 },
            letter: "a".into(),
            label_pt: 26.667,
            offset_mm: [1.0, 4.0],
        }),
    );
    g1.scale = 0.3;
    let g2 = mk_group(
        "p_right",
        [95.0, 10.0],
        &[],
        Some(Panel {
            frame: BoxMm { x: 0.0, y: 0.0, w: 60.0, h: 40.0 },
            letter: "b".into(),
            label_pt: 8.0,
            offset_mm: [1.0, 4.0],
        }),
    );
    add(&mut d_p, SceneNode::Group(g1));
    add(&mut d_p, SceneNode::Group(g2));
    // CX-21: duplicate captionPanelRefs ["a", "a", "b"] -> FIG-015 CAPTION warning!
    d_p.caption_panel_refs = Some(vec!["a".into(), "a".into(), "b".into()]);
    let r_p = full_audit(&d_p);
    assert!(!r_p.codes(Rule::Fig007).contains(&"LABEL_SIZE"), "CX-30 failed: {:?}", r_p.warnings);
    assert!(!r_p.codes(Rule::Fig007).contains(&"LETTER"), "CX-31 failed: {:?}", r_p.errors);
    assert!(r_p.codes(Rule::Fig007).contains(&"GRID"));
    assert!(r_p.codes(Rule::Fig015).contains(&"CAPTION"), "CX-21 duplicate caption refs missed");

    // CX-20: Diagonal connector crossing 3 orthogonal connectors at their bend corners = 3 crossings (<= 4)!
    let mut d_cr = empty_doc(Preset::Nature2Col);
    // Orthogonal connector k goes (20, 20+10k) -> (40+20k, 20+10k) -> (40+20k, 50+10k) -> (60+20k, 50+10k)
    // Wait: midpoint x of (20 -> 60+40k) puts the vertical leg at x = 40+20k!
    for k in 0..3 {
        let bx = 40.0 + 20.0 * k as f64;
        let by = 30.0 + 10.0 * k as f64;
        add(&mut d_cr, SceneNode::Shape(mk_shape(&format!("a{k}"), ShapeKind::Rect, [bx - 24.0, by - 2.0, 4.0, 4.0], Some("#0072B2"), None, 0.0)));
        add(&mut d_cr, SceneNode::Shape(mk_shape(&format!("b{k}"), ShapeKind::Rect, [bx + 20.0, by + 28.0, 4.0, 4.0], Some("#0072B2"), None, 0.0)));
        add(
            &mut d_cr,
            SceneNode::Connector(ConnectorNode {
                id: id(&format!("oc{k}")),
                name: format!("oc{k}"),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                from: Endpoint { node_id: id(&format!("a{k}")), port: id("east") },
                to: Endpoint { node_id: id(&format!("b{k}")), port: id("west") },
                kind: ConnectorKind::Activation,
                route: Route::Orthogonal,
                stroke: paint("#111827"),
                stroke_pt: 1.0,
                bend_mm: None,
                badge: None,
                blend_mode: None,
                visual_role: None,
                editorial_shader: None,
            }),
        );
    }
    // Straight diagonal passing right through all 3 bend corners (40,30), (60,40), (80,50)!
    add(&mut d_cr, SceneNode::Shape(mk_shape("ds", ShapeKind::Rect, [16.0, 18.0, 4.0, 4.0], Some("#D55E00"), None, 0.0)));
    add(&mut d_cr, SceneNode::Shape(mk_shape("de", ShapeKind::Rect, [100.0, 58.0, 4.0, 4.0], Some("#D55E00"), None, 0.0)));
    add(
        &mut d_cr,
        SceneNode::Connector(ConnectorNode {
            id: id("diag"),
            name: "diag".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            from: Endpoint { node_id: id("ds"), port: id("east") },
            to: Endpoint { node_id: id("de"), port: id("west") },
            kind: ConnectorKind::Activation,
            route: Route::Straight,
            stroke: paint("#111827"),
            stroke_pt: 1.0,
            bend_mm: None,
            badge: None,
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    assert!(
        !full_audit(&d_cr).codes(Rule::Fig015).contains(&"CROSSINGS"),
        "CX-20 bend-vertex double-counting regression"
    );

    // CX-22: opacity=0.0 ScaleBar does NOT satisfy FIG-009 NO_BAR!
    let mut d_sb = empty_doc(Preset::Nature2Col);
    let (fl, sfl) = mk_panel("fl", [10.0, 10.0], [40.0, 30.0], [1600, 1200], Some(0.25), Modality::Fluorescence, "fl");
    add(&mut d_sb, fl);
    d_sb.provenance.insert(id("fl"), sfl);
    add(
        &mut d_sb,
        SceneNode::ScaleBar(ScaleBarNode {
            id: id("sb"),
            name: "sb".into(),
            visible: true,
            locked: false,
            opacity: 0.0,
            credit_ids: vec![],
            panel_id: id("fl"),
            length_um: 50.0,
            unit: ScaleUnit::Um,
            corner: Corner::Br,
            inset_mm: [1.0, 1.0],
            ink: paint("#FFFFFF"),
            stroke_pt: 1.0,
            font_pt: 7.0,
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    assert!(full_audit(&d_sb).codes(Rule::Fig009).contains(&"NO_BAR"));

    // CX-16: Empty author/title/source_url/modifications_history or spoofed CC-BY URL triggers FIG-010 CREDIT!
    let mut d_cr10 = empty_doc(Preset::Nature2Col);
    add(
        &mut d_cr10,
        SceneNode::Icon(IconNode {
            id: id("ic"),
            name: "ic".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![id("ic_ref")],
            origin_mm: [10.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            icon_id: id("ic_ref"),
            width_mm: 15.0,
            style: IconStyle::Studio,
            overrides: BTreeMap::new(),
            tint_hex: None,
            tint_amount: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    d_cr10.attribution.insert(
        id("ic_ref"),
        Credit {
            id: id("ic_ref"),
            title: "".into(),
            source: "Bioicons".into(),
            source_url: "".into(),
            author: "".into(),
            spdx: License::CcBy4,
            zero_attribution_eligible: false,
            normalization_tier: NormalizationTier::HarmonizeFull,
            sha256_raw: hh("raw"),
            sha256_norm: hh("norm"),
            sha256_verbatim: hh("verb"),
            modifications_history: vec![],
            tags: vec![],
            view_box: [128.0, 128.0],
            ports: vec![],
            notice: "fake://creativecommons.org/licenses/by/4.0".into(),
        },
    );
    assert!(full_audit(&d_cr10).codes(Rule::Fig010).contains(&"CREDIT"));

    // R04 MAJOR-09: ParametricProteinNode flip_x mirror-inverts chirality -> FIG-015 CHIRALITY_INVERTED warning!
    let mut d_prot = empty_doc(Preset::Nature2Col);
    add(
        &mut d_prot,
        SceneNode::ParametricProtein(ParametricProteinNode {
            id: id("prot"),
            name: "1CRN".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: true,
            flip_y: false,
            shadow: false,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
            width_mm: 40.0,
            height_mm: 40.0,
            pdb_or_cif: "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00 85.00           C  \n".into(),
            format: Some("pdb".into()),
            render_style: Some("cartoon_ribbon".into()),
            color_mode: Some("secondary_structure".into()),
            camera_quat: Some([1.0, 0.0, 0.0, 0.0]),
            zoom: Some(1.0),
            pinned_residues: None,
        }),
    );
    let r_prot = full_audit(&d_prot);
    assert!(
        r_prot.warnings.iter().any(|f| f.rule == Rule::Fig015 && f.code.as_str() == "CHIRALITY_INVERTED"),
        "R04 MAJOR-09 mirror-flipped protein must warn CHIRALITY_INVERTED: {:?}",
        r_prot.warnings
    );
    // Double flip (flip_x && flip_y) is a 180 deg proper rotation (det = +1) -> chirality preserved!
    if let Some(SceneNode::ParametricProtein(p)) = d_prot.nodes.get_mut("prot") {
        p.flip_y = true;
    }
    assert!(!full_audit(&d_prot).codes(Rule::Fig015).contains(&"CHIRALITY_INVERTED"));
}

// =================================================================================================
// 9. svg_inspect.rs (R02 M-01 / CX-04)
// =================================================================================================

#[test]
fn r02_m01_svg_inspect_inherited_ctm_and_css_generic_fallbacks() {
    // CX-04: <g font-size="10pt" font-family="Arial, sans-serif" stroke-width="1pt">
    //          <g transform="scale(0.15)"><text>Tiny 1.5pt</text><line .../></g>
    //        </g>
    let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
        <g font-size="10pt" font-family="Arial, sans-serif" stroke-width="1pt" stroke="#111827">
            <g transform="scale(0.15)">
                <text x="10" y="20">Tiny 1.5pt text</text>
                <line x1="0" y1="0" x2="50" y2="0"/>
            </g>
        </g>
    </svg>"##;
    let art = inspect_linked_svg_with_glyphs(svg, |_| 0).expect("inspect svg");
    assert!((art.min_font_pt.unwrap() - 1.5).abs() < 1e-6, "got {:?}", art.min_font_pt);
    assert!((art.min_stroke_pt.unwrap() - 0.15).abs() < 1e-6, "got {:?}", art.min_stroke_pt);
    assert_eq!(art.families, vec!["Arial".to_owned()], "sans-serif must be ignored");

    // End-to-end audit on linked SVG panel triggers FIG-001 SMALL_TYPE & FIG-008 HAIRLINE, ZERO false FAMILY!
    let mut d = empty_doc(Preset::Nature2Col);
    let sha = hh("cx04-svg");
    add(
        &mut d,
        SceneNode::LinkedPanel(LinkedPanelNode {
            id: id("svgp"),
            name: "svgp".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            source_id: id("svgp"),
            width_mm: 50.0,
            height_mm: 50.0,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            crop_rect: None,
            clip_shape: None,
            clip_radius_mm: None,
            zoom_source: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    d.provenance.insert(
        id("svgp"),
        Source {
            selector: Selector {
                app: App::Local,
                file: "cx04.svg".into(),
                kind: SelectorKind::Plot,
                key: id("svgp"),
                artifact_id: None,
            },
            render: RenderSpec {
                preset: Preset::Nature2Col,
                width_mm: 50.0,
                height_mm: 50.0,
                dpi: 300,
                format: RenderFormat::Svg,
            },
            history: vec![Evidence {
                source_sha256: hh("cx04-src"),
                raw_input_sha256s: vec![],
                repro_script_sha256: None,
                app_version: "1.0.0".into(),
                modality: Modality::Plot,
                audit: Some(vec![]),
                media: Media {
                    mime: Mime::Svg,
                    sha256: sha.clone(),
                    bytes: svg.len() as u64,
                    native_px: None,
                    um_per_px: None,
                    embedded_bar_verified: false,
                },
            }],
        },
    );
    let mut map = BTreeMap::new();
    map.insert(sha.as_str().to_owned(), art);
    let insp = FixedArt(map);
    let g = AsciiOnlyGlyphs;
    let m = ShapedStub;
    let res = MapResolver::for_doc(&d);
    let sc = FixedScanner(vec![]);
    let r = audit(
        &d,
        Target::svg(),
        &AuditInputs {
            glyphs: Some(&g),
            text_metrics: Some(&m),
            linked_art: Some(&insp),
            sources: Some(&res),
            scanner: Some(&sc),
            ..AuditInputs::default()
        },
    )
    .unwrap();
    assert!(r.codes(Rule::Fig001).contains(&"SMALL_TYPE"));
    assert!(r.codes(Rule::Fig008).contains(&"HAIRLINE"));
    assert!(!r.codes(Rule::Fig002).contains(&"FAMILY"));

    // Relative em unit + shear matrix SVD test
    let rel_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
        <g font-size="10pt"><text font-size="0.3em" x="5" y="15">3pt</text></g>
    </svg>"##;
    let rel_art = inspect_linked_svg_with_glyphs(rel_svg, |_| 0).unwrap();
    assert!((rel_art.min_font_pt.unwrap() - 3.0).abs() < 1e-6);
}

// =================================================================================================
// 10. biosuite.rs (R13 FATAL-2)
// =================================================================================================

#[test]
fn r13_fatal2_pixel_sensitivity_redacts_data_plot_and_parametric_protein() {
    let policy = PrivacyPolicy::from_config(Some("metrics_only_redaction"));

    // Document with ONLY a DataBoundPlotNode -> MUST be pixel-sensitive and blocked!
    let mut d_plot = empty_doc(Preset::Nature2Col);
    add(&mut d_plot, SceneNode::DataPlot(mk_data_plot("dp_priv", 8.0)));
    let sens_plot = pixel_sensitivity(&d_plot);
    assert!(
        sens_plot.contains(&Sensitivity::BoundValues(id("dp_priv"))),
        "DataPlot must be reported as BoundValues sensitivity: {sens_plot:?}"
    );
    let err_plot = enforce_pixel_preview(&d_plot, policy).unwrap_err();
    assert_eq!(err_plot.code, figsmith_core::FailureCode::PrivacyPixelRedacted);

    // Document with ONLY a ParametricProteinNode -> MUST be pixel-sensitive and blocked!
    let mut d_prot = empty_doc(Preset::Nature2Col);
    add(
        &mut d_prot,
        SceneNode::ParametricProtein(ParametricProteinNode {
            id: id("prot_priv"),
            name: "Unpublished Drug Target".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 10.0],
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
            width_mm: 40.0,
            height_mm: 40.0,
            pdb_or_cif: "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00 85.00           C  \n".into(),
            format: Some("pdb".into()),
            render_style: Some("cartoon_ribbon".into()),
            color_mode: Some("secondary_structure".into()),
            camera_quat: Some([1.0, 0.0, 0.0, 0.0]),
            zoom: Some(1.0),
            pinned_residues: None,
        }),
    );
    let sens_prot = pixel_sensitivity(&d_prot);
    assert!(
        sens_prot.contains(&Sensitivity::BoundValues(id("prot_priv"))),
        "ParametricProtein must be reported as BoundValues sensitivity: {sens_prot:?}"
    );
    let err_prot = enforce_pixel_preview(&d_prot, policy).unwrap_err();
    assert_eq!(err_prot.code, figsmith_core::FailureCode::PrivacyPixelRedacted);

    // Pure-vector schematic (Shape only, no text/plot/protein/panel) still passes metrics_only_redaction.
    let mut d_vec = empty_doc(Preset::Nature2Col);
    add(&mut d_vec, SceneNode::Shape(mk_shape("s", ShapeKind::Rect, [10.0, 10.0, 20.0, 20.0], Some("#0072B2"), None, 0.0)));
    assert!(pixel_sensitivity(&d_vec).is_empty());
    assert!(enforce_pixel_preview(&d_vec, policy).is_ok());
}

#[test]
fn apply_fixes_connector_stroke_floor_uses_page_scale_one() {
    let mut d = empty_doc(Preset::Nature2Col);
    d.nodes.insert(id("a"), SceneNode::Shape(mk_shape("a", ShapeKind::Rect, [2.0, 2.0, 4.0, 4.0], Some("#0072B2"), None, 0.0)));
    d.nodes.insert(id("b"), SceneNode::Shape(mk_shape("b", ShapeKind::Rect, [10.0, 2.0, 4.0, 4.0], Some("#D55E00"), None, 0.0)));
    d.nodes.insert(
        id("c1"),
        SceneNode::Connector(ConnectorNode {
            id: id("c1"),
            name: "c1".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            from: Endpoint { node_id: id("a"), port: id("east") },
            to: Endpoint { node_id: id("b"), port: id("west") },
            kind: ConnectorKind::Activation,
            route: Route::Straight,
            stroke: paint("#111827"),
            stroke_pt: 0.1,
            bend_mm: None,
            badge: None,
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    let mut g = mk_group("g", [5.0, 5.0], &["a", "b", "c1"], None);
    g.scale = 0.2;
    add(&mut d, SceneNode::Group(g));

    let mut sess = Session::open(d).unwrap();
    let g_cov = AsciiOnlyGlyphs;
    let m = ShapedStub;
    let inputs = AuditInputs {
        glyphs: Some(&g_cov),
        text_metrics: Some(&m),
        ..AuditInputs::default()
    };
    let r1 = audit(sess.document(), Target::svg(), &inputs).unwrap();
    let fix = r1.errors.iter().find(|f| f.code.as_str() == "HAIRLINE").unwrap().fix.clone().unwrap();
    let (_, r2) = apply_fixes(&mut sess, &r1, &[fix.id], &inputs).unwrap();
    assert!(r2.codes(Rule::Fig008).is_empty());
    // Must fix to 0.5 pt (scale 1.0), NOT 2.5 pt (0.5 / 0.2)!
    if let SceneNode::Connector(c) = &sess.document().nodes["c1"] {
        assert!((c.stroke_pt - 0.5).abs() < 1e-6, "got stroke_pt={}", c.stroke_pt);
    } else {
        panic!("expected Connector");
    }
}
