//! Integration tests for the figsmith-bio parametric engine.

use std::f64::consts::{PI, TAU};
use std::time::Instant;

use figsmith_bio::color::{BioTheme, Colormap};
use figsmith_bio::connectors::{
    build_connector, build_labware, build_scale_bar, build_timeline, magnetic_snap,
    membrane_crossings, route, ArrowKind, ConnectorSpec, EventKind, LabwareKind, LabwareSpec,
    PtmKind, Routing, ScaleBarSpec, TimeUnit, TimelineEvent, TimelinePhase, TimelineSpec,
};
use figsmith_bio::membrane::{
    build_bilayer, snap_receptor, DockInterval, Leaflet, MembraneParams, MembraneSpec,
};
use figsmith_bio::microplate::{
    parse_sigcurve_json, parse_well_csv, render_plate, ControlKind, PlateData, PlateFormat,
    PlateRenderParams, WellValue, PLATE_HEIGHT_MM, PLATE_WIDTH_MM,
};
use figsmith_bio::nucleic::{
    build_bdna, build_gene_track, build_hairpin, parse_dot_bracket, DnaParams, FeatureKind,
    GeneFeature, GeneTrackSpec, RnaParams, Strand,
};
use figsmith_bio::spine::Spine;
use figsmith_bio::svg_emit::{emit_svg_document, Group, Node};
use figsmith_bio::{AnchorPort, BioGeometryError, BioPrimitive};
use kurbo::{CubicBez, Point};

fn theme() -> BioTheme {
    BioTheme::default()
}

/// Median wall time in ms of `n` runs of `f`.
fn median_ms<F: FnMut()>(n: usize, mut f: F) -> f64 {
    f(); // warm-up
    let mut v: Vec<f64> = (0..n)
        .map(|_| {
            let t = Instant::now();
            f();
            t.elapsed().as_secs_f64() * 1e3
        })
        .collect();
    v.sort_by(|a, b| a.total_cmp(b));
    v[n / 2]
}

/// Budget scaling: unoptimized debug builds are ~10-30x slower than release.
fn budget(ms: f64) -> f64 {
    if cfg!(debug_assertions) {
        ms * 25.0
    } else {
        ms
    }
}

fn assert_clean_svg(svg: &str) {
    assert!(
        !svg.contains("NaN") && !svg.contains("inf"),
        "non-finite number leaked"
    );
    assert!(!svg.contains("non-scaling-stroke"));
    assert!(
        !svg.contains("dominant-baseline"),
        "Illustrator ignores dominant-baseline"
    );
    for line in svg.lines() {
        let l = line.trim_start();
        if l.starts_with('<') && !l.starts_with("</") && !l.starts_with("<svg") {
            assert!(
                l.contains("data-bio-token=\""),
                "element without token: {l}"
            );
        }
    }
}

// ---------------------------------------------------------------- membrane

#[test]
fn small_vesicle_heads_never_overlap_ccw_and_cw() {
    let p = MembraneParams::default();
    for ccw in [true, false] {
        let sp = Spine::circle(Point::new(0.0, 0.0), 20.0, ccw).unwrap();
        let b = build_bilayer(&sp, &p, &[]).unwrap();
        let d = b.min_head_distance();
        assert!(
            d >= 2.0 * p.head_radius - 1e-9,
            "ccw={ccw}: heads overlap, min dist {d}"
        );
        // interior leaflet depends on orientation
        assert_eq!(
            b.interior,
            Some(if ccw { Leaflet::Left } else { Leaflet::Right })
        );
        let inner = b.leaflet_heads(b.interior.unwrap()).count();
        let outer = b.heads.len() - inner;
        assert!(inner < outer, "inner {inner} should be < outer {outer}");
    }
}

#[test]
fn vesicle_radius_sweep_is_overlap_free_and_leaflet_ratio_tracks_curvature() {
    let p = MembraneParams::default();
    for r in [12.0, 16.0, 24.0, 40.0, 80.0, 160.0] {
        let sp = Spine::circle(Point::new(5.0, -3.0), r, true).unwrap();
        let b = build_bilayer(&sp, &p, &[]).unwrap();
        println!(
            "SWEEP R={r}: lattice={:?} kept={} guard_removed={} min_dist={:.3}",
            b.lattice_counts,
            b.heads.len(),
            b.guard_removed,
            b.min_head_distance()
        );
        assert!(b.min_head_distance() >= 2.0 * p.head_radius - 1e-9, "R={r}");
        if r >= 16.0 {
            assert_eq!(
                b.guard_removed, 0,
                "R={r}: lattice alone must be collision-free"
            );
        }
        if r >= 24.0 {
            // offset circumferences: 2 pi (R -/+ h) / p0
            let expect_in = (TAU * (r - 8.0) / p.pitch()).floor() as i64;
            let expect_out = (TAU * (r + 8.0) / p.pitch()).floor() as i64;
            assert!(
                (b.lattice_counts.0 as i64 - expect_in).abs() <= 1,
                "R={r} inner {:?}",
                b.lattice_counts
            );
            assert!(
                (b.lattice_counts.1 as i64 - expect_out).abs() <= 1,
                "R={r} outer {:?}",
                b.lattice_counts
            );
        }
    }
}

#[test]
fn closed_loop_wraps_seamlessly() {
    let p = MembraneParams::default();
    let sp = Spine::circle(Point::new(0.0, 0.0), 60.0, true).unwrap();
    let b = build_bilayer(&sp, &p, &[]).unwrap();
    for leaf in [Leaflet::Left, Leaflet::Right] {
        let hs: Vec<_> = b.leaflet_heads(leaf).collect();
        let n = hs.len();
        let gaps: Vec<f64> = (0..n)
            .map(|i| (hs[(i + 1) % n].center - hs[i].center).hypot())
            .collect();
        let (mn, mx) = gaps
            .iter()
            .fold((f64::MAX, 0.0f64), |(a, c), &g| (a.min(g), c.max(g)));
        // seam gap (last -> first) equals interior gaps within 2%
        assert!((mx - mn) / mn < 0.02, "{leaf:?} gaps {mn}..{mx}");
    }
}

#[test]
fn tight_s_curve_and_cusp_stay_finite_and_overlap_free() {
    let p = MembraneParams::default();
    let sp = Spine::open(vec![
        CubicBez::new((0.0, 0.0), (40.0, -60.0), (60.0, 60.0), (100.0, 0.0)),
        CubicBez::new((100.0, 0.0), (110.0, -15.0), (90.0, -15.0), (100.0, 0.0)), // near-cusp loop
        CubicBez::new((100.0, 0.0), (100.0, 0.0), (160.0, 40.0), (200.0, 0.0)),   // p0 == p1
    ])
    .unwrap();
    let b = build_bilayer(&sp, &p, &[]).unwrap();
    assert!(b
        .heads
        .iter()
        .all(|h| h.center.x.is_finite() && h.center.y.is_finite()));
    assert!(b.min_head_distance() >= 2.0 * p.head_radius - 1e-9);
    let g = b.to_group(&theme());
    let svg = emit_svg_document(&g, -50.0, -80.0, 300.0, 160.0).unwrap();
    assert_clean_svg(&svg);
}

#[test]
fn receptor_carving_removes_heads_inside_exclusion_only() {
    let p = MembraneParams::default();
    let sp = Spine::line(Point::new(0.0, 100.0), Point::new(400.0, 100.0)).unwrap();
    let full = build_bilayer(&sp, &p, &[]).unwrap();
    let dock = DockInterval {
        s_start: 180.0,
        s_end: 220.0,
    };
    let b = build_bilayer(&sp, &p, &[dock]).unwrap();
    let (ea, eb) = (180.0 - p.head_radius, 220.0 + p.head_radius);
    assert!(
        b.heads.iter().all(|h| h.s < ea || h.s > eb),
        "head inside exclusion"
    );
    let removed = full.heads.len() - b.heads.len();
    // both leaflets lose ~ (46 px / 6.48 px) heads each
    let expect = 2.0 * (eb - ea) / p.pitch();
    assert!(
        (removed as f64 - expect).abs() <= 3.0,
        "removed {removed}, expected ~{expect}"
    );
    assert!(b.heads.iter().any(|h| h.s < ea) && b.heads.iter().any(|h| h.s > eb));
    // core band split into two pieces around the receptor
    assert_eq!(b.core_pieces.len(), 2);
    let t = b.receptors[0];
    assert!((t.x - 200.0).abs() < 1e-6 && (t.y - 100.0).abs() < 1e-6 && t.angle_rad.abs() < 1e-9);
}

#[test]
fn receptor_dock_wraps_through_zero_on_vesicle() {
    let p = MembraneParams::default();
    let sp = Spine::circle(Point::new(0.0, 0.0), 80.0, true).unwrap();
    let l = sp.length();
    let dock = DockInterval {
        s_start: l - 12.0,
        s_end: 12.0,
    }; // wraps through s = 0
    let b = build_bilayer(&sp, &p, &[dock]).unwrap();
    let pad = 12.0 + p.head_radius;
    for h in &b.heads {
        let d = h.s.min(l - h.s);
        assert!(d > pad - 1e-6, "head at s={} inside wrapped gap", h.s);
    }
    let t = b.receptors[0];
    // midpoint is s = 0 -> point (80, 0), tangent +y (math CCW)
    assert!((t.x - 80.0).abs() < 1e-6 && t.y.abs() < 1e-6, "{t:?}");
    assert!(
        (t.angle_rad - PI / 2.0).abs() < 1e-3,
        "angle {}",
        t.angle_rad
    );
    assert_eq!(b.core_pieces.len(), 1);
}

#[test]
fn receptor_transform_is_tangent_aligned_on_curves() {
    let p = MembraneParams::default();
    let a = 30f64.to_radians();
    let sp = Spine::line(
        Point::new(0.0, 0.0),
        Point::new(200.0 * a.cos(), 200.0 * a.sin()),
    )
    .unwrap();
    let b = build_bilayer(&sp, &p, &[DockInterval::centered(100.0, 30.0)]).unwrap();
    assert!((b.receptors[0].angle_rad - a).abs() < 1e-9);
    let circ = Spine::circle(Point::new(0.0, 0.0), 50.0, true).unwrap();
    let q = circ.length() / 8.0; // 45 degrees around
    let t =
        figsmith_bio::membrane::receptor_transform(&circ, &DockInterval::centered(q, 20.0), 3.0);
    let expect = 45f64.to_radians() + PI / 2.0;
    assert!(
        (t.angle_rad - expect).abs() < 2e-3,
        "{} vs {}",
        t.angle_rad,
        expect
    );
    assert!(((t.x * t.x + t.y * t.y).sqrt() - 50.0).abs() < 0.05);
}

#[test]
fn receptor_snapping_respects_20px_radius() {
    let sp = Spine::line(Point::new(0.0, 0.0), Point::new(300.0, 0.0)).unwrap();
    let d = snap_receptor(&sp, Point::new(150.0, 15.0), 24.0, 20.0).unwrap();
    assert!((d.s_start - 138.0).abs() < 1e-3 && (d.s_end - 162.0).abs() < 1e-3);
    assert!(snap_receptor(&sp, Point::new(150.0, 25.0), 24.0, 20.0).is_none());
}

#[test]
fn membrane_primitive_emits_deterministic_tokenized_svg() {
    let spec = MembraneSpec {
        spine: Spine::circle(Point::new(100.0, 100.0), 70.0, true).unwrap(),
        params: MembraneParams {
            specular: true,
            unsaturated_fraction: 0.3,
            ..Default::default()
        },
        docks: vec![DockInterval::centered(50.0, 28.0)],
    };
    let g1 = spec.evaluate(&theme()).unwrap();
    let g2 = spec.evaluate(&theme()).unwrap();
    let s1 = emit_svg_document(&g1, 0.0, 0.0, 200.0, 200.0).unwrap();
    let s2 = emit_svg_document(&g2, 0.0, 0.0, 200.0, 200.0).unwrap();
    assert_eq!(s1, s2, "emission must be byte-identical");
    assert_clean_svg(&s1);
    assert!(
        g1.count_tokens("bio-membrane-head-left") > 0
            && g1.count_tokens("bio-membrane-head-right") > 0
    );
    assert_eq!(g1.count_tokens("bio-membrane-lumen"), 1);
    assert_eq!(g1.count_tokens("bio-membrane-dock"), 1);
    let ports = spec.anchor_ports().unwrap();
    assert!(ports.iter().any(|p| p.id == "receptor-0"));
}

// ---------------------------------------------------------------- B-DNA

fn peaks(params: &DnaParams, len: f64, strand: u8) -> Vec<f64> {
    let n = 20_000;
    let y = |s: f64| {
        let (y1, _, y2, _) = params.strand_offsets(s);
        if strand == 1 {
            y1
        } else {
            y2
        }
    };
    let ds = len / n as f64;
    (1..n)
        .map(|i| i as f64 * ds)
        .filter(|&s| y(s) > y(s - ds) && y(s) >= y(s + ds))
        .collect()
}

#[test]
fn bdna_130_degree_offset_gives_alternating_major_minor_grooves() {
    let p = DnaParams::default();
    let len = 4.0 * p.pitch;
    let p1 = peaks(&p, len, 1);
    let p2 = peaks(&p, len, 2);
    let mut all: Vec<(f64, u8)> = p1
        .iter()
        .map(|&s| (s, 1))
        .chain(p2.iter().map(|&s| (s, 2)))
        .collect();
    all.sort_by(|a, b| a.0.total_cmp(&b.0));
    let minor = 130.0 / 360.0 * p.pitch;
    let major = 230.0 / 360.0 * p.pitch;
    let mut n_minor = 0;
    let mut n_major = 0;
    for w in all.windows(2) {
        assert_ne!(w[0].1, w[1].1, "peaks must alternate strands");
        let gap = w[1].0 - w[0].0;
        if w[0].1 == 2 {
            assert!(
                (gap - minor).abs() < 0.05,
                "strand2->strand1 gap {gap} != minor {minor}"
            );
            n_minor += 1;
        } else {
            assert!(
                (gap - major).abs() < 0.05,
                "strand1->strand2 gap {gap} != major {major}"
            );
            n_major += 1;
        }
    }
    assert!(n_minor >= 3 && n_major >= 3);
    // discriminating control: a symmetric 180-degree ladder has equal P/2 gaps
    let sym = DnaParams {
        groove_offset: PI,
        ..DnaParams::default()
    };
    let mut sp: Vec<f64> = peaks(&sym, len, 1)
        .into_iter()
        .chain(peaks(&sym, len, 2))
        .collect();
    sp.sort_by(|a, b| a.total_cmp(b));
    for w in sp.windows(2) {
        assert!((w[1] - w[0] - sym.pitch / 2.0).abs() < 0.05);
    }
}

#[test]
fn bdna_segments_have_constant_depth_order_and_one_crossing_each() {
    let p = DnaParams::default();
    let sp = Spine::open(vec![CubicBez::new(
        (0.0, 0.0),
        (120.0, -90.0),
        (240.0, 90.0),
        (360.0, 0.0),
    )])
    .unwrap();
    let h = build_bdna(&sp, &p).unwrap();
    let len = h.length;
    assert!(!h.segments.is_empty());
    for seg in h.segments.iter().filter(|s| s.strand == 1) {
        let mid = 0.5 * (seg.s0 + seg.s1);
        let (_, z1m, _, z2m) = p.strand_offsets(mid);
        let sign = (z1m - z2m).signum();
        assert_eq!(seg.front, sign > 0.0);
        for i in 1..20 {
            let s = seg.s0 + (seg.s1 - seg.s0) * i as f64 / 20.0;
            let (_, z1, _, z2) = p.strand_offsets(s);
            assert_eq!(
                (z1 - z2).signum(),
                sign,
                "depth order flips inside segment [{}, {}]",
                seg.s0,
                seg.s1
            );
        }
        let interior = seg.s0 > 1e-9 && seg.s1 < len - 1e-9;
        if interior {
            let n = h
                .crossings
                .iter()
                .filter(|&&c| c > seg.s0 && c < seg.s1)
                .count();
            assert_eq!(n, 1, "interior segment must contain exactly one crossing");
        }
    }
    // crossings really are y1 == y2
    for &c in &h.crossings {
        let (y1, _, y2, _) = p.strand_offsets(c);
        assert!((y1 - y2).abs() < 1e-9);
    }
}

#[test]
fn bdna_rungs_follow_sequence_complement_and_layer_order() {
    let p = DnaParams {
        sequence: Some("ATGC".into()),
        ..DnaParams::default()
    };
    let sp = Spine::line(Point::new(0.0, 0.0), Point::new(3.0 * 52.0 + 1.0, 0.0)).unwrap();
    let h = build_bdna(&sp, &p).unwrap();
    assert_eq!(h.rungs.len(), 32); // floor((157 - step/2) / step) + 1 with step = 52/10.5
    let pairs: Vec<(char, char)> = h.rungs.iter().take(4).map(|r| (r.base1, r.base2)).collect();
    assert_eq!(pairs, vec![('A', 'T'), ('T', 'A'), ('G', 'C'), ('C', 'G')]);
    let svg = h.to_group(&theme()).to_fragment().unwrap();
    let last_back = svg
        .rfind("strand1-back")
        .max(svg.rfind("strand2-back"))
        .unwrap();
    let first_rung = svg.find("bio-dna-rung").unwrap();
    let first_front = svg.find("-front\"").unwrap();
    assert!(
        last_back < first_rung && first_rung < first_front,
        "layering back < rungs < front"
    );
    assert_clean_svg(&format!("<svg>\n{svg}"));
}

// ---------------------------------------------------------------- RNA

#[test]
fn rna_hairpin_geometry_from_dot_bracket() {
    let rp = RnaParams::default();
    let h = build_hairpin("(((....)))", Some("GGCAUAAGCC"), &rp).unwrap();
    assert_eq!(h.pairs.len(), 3);
    // stem rungs are stem_width apart and stack at nt_pitch
    let (a, b) = h.pairs[0];
    assert!(((h.positions[b] - h.positions[a]).hypot() - rp.stem_width).abs() < 1e-9);
    let (a2, _) = h.pairs[1];
    assert!(((h.positions[a2] - h.positions[a]).hypot() - rp.nt_pitch).abs() < 1e-9);
    // loop bases and closing pair lie on the loop circle
    let (c, r) = h.loop_circle.unwrap();
    let expect_r = ((5.0 * rp.nt_pitch) / TAU).max(0.65 * rp.stem_width);
    assert!((r - expect_r).abs() < 1e-9);
    for (i, pos) in h.positions.iter().enumerate().take(8).skip(2) {
        assert!(
            ((*pos - c).hypot() - r).abs() < 1e-6,
            "nt {i} off loop circle"
        );
    }
    let g = h.to_group(&theme());
    assert_eq!(g.count_tokens("bio-rna-pair-3"), 3 * 3); // three G-C pairs x 3 dashes
    assert_eq!(g.count_tokens("bio-rna-pair-wobble"), 0);
    assert_eq!(h.ports().len(), 10);
}

#[test]
fn rna_bulges_supported_multibranch_and_unbalanced_rejected() {
    let rp = RnaParams::default();
    let h = build_hairpin("((.((...)).))", None, &rp).unwrap();
    assert_eq!(h.pairs.len(), 4);
    assert!(h
        .positions
        .iter()
        .all(|p| p.x.is_finite() && p.y.is_finite()));
    assert!(matches!(
        build_hairpin("((...))((...))", None, &rp),
        Err(BioGeometryError::UnsupportedTopology(_))
    ));
    assert!(matches!(
        build_hairpin("((...)", None, &rp),
        Err(BioGeometryError::Parse(_))
    ));
    assert!(matches!(
        parse_dot_bracket("((x))"),
        Err(BioGeometryError::Parse(_))
    ));
    assert!(build_hairpin("(((...)))", Some("GGG"), &rp).is_err());
}

#[test]
fn gene_track_renders_semantic_features() {
    let spec = GeneTrackSpec {
        total_bp: 5000,
        width_px: 400.0,
        x: 10.0,
        y: 40.0,
        track_height: 14.0,
        tick_every_bp: None,
        features: vec![
            GeneFeature {
                name: "pCMV".into(),
                start_bp: 100,
                end_bp: 700,
                kind: FeatureKind::Promoter,
                strand: Strand::Forward,
                color: None,
            },
            GeneFeature {
                name: "EGFP".into(),
                start_bp: 800,
                end_bp: 1520,
                kind: FeatureKind::Cds,
                strand: Strand::Forward,
                color: None,
            },
            GeneFeature {
                name: "AmpR".into(),
                start_bp: 2500,
                end_bp: 3360,
                kind: FeatureKind::Cds,
                strand: Strand::Reverse,
                color: None,
            },
            GeneFeature {
                name: "bGH pA".into(),
                start_bp: 1600,
                end_bp: 1800,
                kind: FeatureKind::Terminator,
                strand: Strand::None,
                color: None,
            },
            GeneFeature {
                name: "ori".into(),
                start_bp: 4000,
                end_bp: 4600,
                kind: FeatureKind::Origin,
                strand: Strand::None,
                color: None,
            },
        ],
    };
    let g = build_gene_track(&spec, &theme()).unwrap();
    assert_eq!(g.count_tokens("bio-gene-cds"), 4); // 2 groups + 2 arrows
    assert!(g.count_tokens("bio-gene-promoter") >= 2);
    assert_eq!(g.count_tokens("bio-gene-tick-label"), 6); // 0..5 kb, 1 kb step
}

// ---------------------------------------------------------------- microplates

#[test]
fn plate_96_and_384_well_geometry_is_slas_exact() {
    let f96 = PlateFormat::W96;
    let (x, y) = f96.a1_offset_mm();
    assert!((x - 14.38).abs() < 1e-9 && (y - 11.24).abs() < 1e-9);
    let (hx, hy) = f96.well_center_mm(7, 11);
    assert!((hx - (14.38 + 99.0)).abs() < 1e-9 && (hy - (11.24 + 63.0)).abs() < 1e-9);
    let f384 = PlateFormat::W384;
    let (x, y) = f384.a1_offset_mm();
    assert!((x - 12.13).abs() < 1e-9 && (y - 8.99).abs() < 1e-9);
    assert_eq!((f384.rows(), f384.cols(), f384.well_count()), (16, 24, 384));
    for f in PlateFormat::ALL {
        let (x0, y0) = f.well_center_mm(0, 0);
        let (x1, y1) = f.well_center_mm(f.rows() - 1, f.cols() - 1);
        let r = f.well_size_mm() / 2.0;
        assert!(
            x0 - r > 0.0 && y0 - r > 0.0 && x1 + r < PLATE_WIDTH_MM && y1 + r < PLATE_HEIGHT_MM,
            "{f:?}"
        );
        assert!(f.well_size_mm() < f.pitch_mm(), "{f:?} wells overlap");
        let (cx, cy) = (0.5 * (x0 + x1), 0.5 * (y0 + y1));
        assert!(
            (cx - PLATE_WIDTH_MM / 2.0).abs() < 1e-9 && (cy - PLATE_HEIGHT_MM / 2.0).abs() < 1e-9
        );
    }
    let r = render_plate(
        &PlateData {
            format: Some(f384),
            ..Default::default()
        },
        &PlateRenderParams::default(),
        &theme(),
    )
    .unwrap();
    assert_eq!(r.group.count_tokens("bio-plate-well-empty"), 384);
    assert_eq!(r.group.count_tokens("bio-plate-row-label"), 16);
    assert_eq!(r.group.count_tokens("bio-plate-col-label"), 24);
    let svg = r.group.to_fragment().unwrap();
    assert!(svg.contains(">P</text>") && svg.contains(">24</text>"));
}

const SIGCURVE_JSON: &str = r#"{
  "format": "biotek_gen5",
  "metadata": {"Software Version": "3.14"},
  "reads": [{
    "name": "Read 1:450",
    "wavelength": "450",
    "rowLabels": ["A", "C"],
    "colLabels": ["1", "2", "12"],
    "matrix": [[0.1, 0.5, null], [1.0, null, 2.5]],
    "overflowWells": [{"readName": "Read 1:450", "well": "A12", "rowLabel": "A", "colLabel": "12", "rawToken": "OVRFLW"}]
  }],
  "tables": [{"kind": "grouped", "ignored": true}],
  "overflowWells": [{"readName": "Read 1:450", "well": "A12", "rowLabel": "A", "colLabel": "12", "rawToken": "OVRFLW"}],
  "warnings": []
}"#;

#[test]
fn sigcurve_plate_import_result_binds_by_label() {
    let reads = parse_sigcurve_json(SIGCURVE_JSON).unwrap();
    assert_eq!(reads.len(), 1);
    assert_eq!(reads[0].overflow_wells.len(), 1);
    let data = PlateData::from_plate_read(&reads[0]).unwrap();
    assert_eq!(data.resolved_format(), PlateFormat::W96);
    // sparse rows: second matrix row is "C" (index 2), not "B"
    assert_eq!(data.wells[&(2, 0)].value, WellValue::Number(1.0));
    assert_eq!(data.wells[&(2, 11)].value, WellValue::Number(2.5));
    assert!(!data.wells.contains_key(&(1, 0)));
    assert_eq!(data.wells[&(0, 11)].value, WellValue::Overflow);
    assert_eq!(data.wells[&(0, 2 - 1)].value, WellValue::Number(0.5));
    let r = render_plate(&data, &PlateRenderParams::default(), &theme()).unwrap();
    assert_eq!(r.group.count_tokens("bio-plate-well-overflow"), 1);
    assert!(r.group.count_tokens("bio-plate-overflow-hatch") >= 5);
    assert_eq!(r.group.count_tokens("bio-plate-well-value"), 4);
    let svg = r.group.to_fragment().unwrap();
    // min (0.1) -> first viridis stop, max (2.5) -> last
    assert!(svg.contains("fill=\"#440154\"") && svg.contains("fill=\"#FDE725\""));
    // bare ParsedPlateRead and array forms
    let bare = r#"{"name":"r","rowLabels":["A"],"colLabels":["1"],"matrix":[[3]]}"#;
    assert_eq!(
        parse_sigcurve_json(bare).unwrap()[0].matrix[0][0],
        Some(3.0)
    );
    assert_eq!(
        parse_sigcurve_json(&format!("[{bare},{bare}]"))
            .unwrap()
            .len(),
        2
    );
    assert!(parse_sigcurve_json(r#"{"foo": 1}"#).is_err());
}

#[test]
fn well_csv_and_matrix_csv_parse_states_and_controls() {
    let csv = "Well,Value,Condition\nA01,0.25,Drug 10 nM\nA2,OVRFLW,Drug 10 nM\nB1,Undetermined,KO\nB2,,NTC\nH12,1.75,Vehicle\n";
    let d = parse_well_csv(csv).unwrap();
    assert_eq!(d.wells[&(0, 0)].value, WellValue::Number(0.25));
    assert_eq!(d.wells[&(0, 1)].value, WellValue::Overflow);
    assert_eq!(d.wells[&(1, 0)].value, WellValue::Undetermined);
    assert_eq!(d.wells[&(1, 1)].control, Some(ControlKind::Ntc));
    assert_eq!(d.resolved_format(), PlateFormat::W96);
    let r = render_plate(&d, &PlateRenderParams::default(), &theme()).unwrap();
    assert_eq!(r.group.count_tokens("bio-plate-undetermined-x"), 2);
    assert_eq!(r.group.count_tokens("bio-plate-control-ring"), 1);

    let tsv = "\t1\t2\t3\nA\t1,5\t2\t****\nB\t\t4\t5\n";
    let m = parse_well_csv(tsv).unwrap();
    assert_eq!(m.wells[&(0, 0)].value, WellValue::Number(1.5)); // comma decimal in TSV
    assert_eq!(m.wells[&(0, 2)].value, WellValue::Overflow);
    assert_eq!(m.wells[&(1, 0)].value, WellValue::Empty);
    assert_eq!(m.resolved_format(), PlateFormat::W6);
    assert!(parse_well_csv("Well,Value\nZ9,1\n").is_err());
}

#[test]
fn categorical_plate_uses_okabe_ito_and_legend_chips() {
    let csv = "Well,Condition\nA1,Vehicle\nA2,Drug\nA3,KO\nB1,Vehicle\n";
    let d = parse_well_csv(csv).unwrap();
    assert_eq!(d.categories(), vec!["Vehicle", "Drug", "KO"]);
    let r = render_plate(&d, &PlateRenderParams::default(), &theme()).unwrap();
    assert_eq!(r.group.count_tokens("bio-plate-legend-chip"), 3);
    let svg = r.group.to_fragment().unwrap();
    assert!(svg.contains(&Colormap::OkabeIto.category(0).to_hex()));
    // explicit format too small for the data is rejected, not silently clipped
    let mut wells = d.wells.clone();
    wells.insert(
        (7, 11),
        figsmith_bio::microplate::WellDatum {
            value: WellValue::Number(1.0),
            control: None,
        },
    );
    let err = render_plate(
        &PlateData {
            format: Some(PlateFormat::W6),
            wells,
            name: String::new(),
        },
        &PlateRenderParams::default(),
        &theme(),
    );
    assert!(matches!(err, Err(BioGeometryError::InvalidParameter(_))));
}

// ---------------------------------------------------------------- connectors

fn port(id: &str, x: f64, y: f64, nx: f64, ny: f64) -> AnchorPort {
    AnchorPort::new(id, x, y, nx, ny)
}

#[test]
fn sbgn_markers_have_exact_semantic_heads() {
    let a = port("a", 0.0, 0.0, 1.0, 0.0);
    let b = port("b", 120.0, 40.0, -1.0, 0.0);
    let cases: Vec<(ArrowKind, &str)> = vec![
        (ArrowKind::Activation, "bio-connector-head-stealth"),
        (ArrowKind::Inhibition, "bio-connector-head-tbar"),
        (ArrowKind::Catalysis, "bio-connector-head-catalysis"),
        (
            ArrowKind::Modification(PtmKind::Phospho),
            "bio-connector-ptm-pill",
        ),
        (ArrowKind::Cleavage, "bio-connector-scissors-blade"),
        (ArrowKind::Translocation, "bio-connector-head-stealth"),
        (ArrowKind::Indirect, "bio-connector-head-chevron"),
        (ArrowKind::Reversible, "bio-connector-head-harpoon"),
        (
            ArrowKind::TranscriptionalActivation,
            "bio-connector-head-stealth",
        ),
    ];
    for (k, tok) in cases {
        let g = build_connector(&ConnectorSpec::new(a.clone(), b.clone(), k), &theme()).unwrap();
        assert!(g.count_tokens(tok) >= 1, "{k:?} missing {tok}");
        let svg = g.to_fragment().unwrap();
        assert_clean_svg(&format!("<svg>\n{svg}"));
        if k == ArrowKind::Indirect {
            assert!(svg.contains("stroke-dasharray=\"4 3\""));
        }
        if let ArrowKind::Modification(_) = k {
            assert!(svg.contains(">+P</text>") && svg.contains("data-bio-ptm=\"P\""));
        }
    }
}

#[test]
fn inhibition_tbar_is_perpendicular_with_2px_clearance() {
    let spec = ConnectorSpec::new(
        port("a", 0.0, 0.0, 1.0, 0.0),
        port("b", 100.0, 0.0, -1.0, 0.0),
        ArrowKind::Inhibition,
    );
    let g = build_connector(&spec, &theme()).unwrap();
    let mut bar = None;
    g.walk(&mut |n| {
        if let Node::Line {
            x1,
            y1,
            x2,
            y2,
            token,
            ..
        } = n
        {
            if token == "bio-connector-head-tbar" {
                bar = Some((*x1, *y1, *x2, *y2));
            }
        }
    });
    let (x1, y1, x2, y2) = bar.unwrap();
    assert!(
        (x1 - 98.0).abs() < 1e-6 && (x2 - 98.0).abs() < 1e-6,
        "bar 2 px before target"
    );
    assert!(((y1 - y2).abs() - 9.0).abs() < 1e-6, "bar width 9");
}

#[test]
fn cubic_routes_follow_port_normals_and_snap_magnetically() {
    let spec = ConnectorSpec::new(
        port("a", 0.0, 0.0, 0.0, 1.0),
        port("b", 80.0, 80.0, 0.0, -1.0),
        ArrowKind::Activation,
    );
    let sp = route(&spec).unwrap();
    let f0 = sp.frame_at(0.0);
    let f1 = sp.frame_at(sp.length());
    assert!(f0.tangent.y > 0.999, "leaves along source normal");
    assert!(f1.tangent.y > 0.999, "enters against target normal");
    let ports = vec![
        port("p0", 0.0, 0.0, 1.0, 0.0),
        port("p1", 30.0, 0.0, 1.0, 0.0),
        port("p2", 33.0, 4.0, 1.0, 0.0),
    ];
    assert_eq!(magnetic_snap(Point::new(31.0, 1.0), &ports, 8.0), Some(1));
    assert_eq!(magnetic_snap(Point::new(100.0, 100.0), &ports, 8.0), None);
}

#[test]
fn translocation_marks_membrane_crossing() {
    let membrane = Spine::line(Point::new(-50.0, 50.0), Point::new(250.0, 50.0)).unwrap();
    let mut spec = ConnectorSpec::new(
        port("out", 100.0, 0.0, 0.0, 1.0),
        port("in", 100.0, 120.0, 0.0, -1.0),
        ArrowKind::Translocation,
    );
    let sp = route(&spec).unwrap();
    let xs = membrane_crossings(&sp, &membrane);
    assert_eq!(xs.len(), 1);
    let p = sp.point_at(xs[0]);
    assert!(
        (p.y - 50.0).abs() < 0.5,
        "crossing at membrane y, got {p:?}"
    );
    spec.crossing_s = xs;
    let g = build_connector(&spec, &theme()).unwrap();
    assert_eq!(g.count_tokens("bio-connector-crossing-tick"), 2);
    let ortho = ConnectorSpec {
        routing: Routing::Orthogonal { corner_radius: 6.0 },
        ..spec
    };
    assert!(build_connector(&ortho, &theme()).is_ok());
}

#[test]
fn timeline_ticks_events_and_ports() {
    let spec = TimelineSpec {
        x: 20.0,
        y: 60.0,
        length_px: 400.0,
        t_start: 0.0,
        t_end: 28.0,
        unit: TimeUnit::Days,
        major_every: Some(7.0),
        minor_every: Some(1.0),
        events: vec![
            TimelineEvent {
                t: 0.0,
                label: "Tumor implant".into(),
                kind: EventKind::Milestone,
            },
            TimelineEvent {
                t: 7.0,
                label: "Dose 1".into(),
                kind: EventKind::Dose,
            },
            TimelineEvent {
                t: 14.0,
                label: "Dose 2".into(),
                kind: EventKind::Dose,
            },
            TimelineEvent {
                t: 21.0,
                label: "Bleed".into(),
                kind: EventKind::Sample,
            },
            TimelineEvent {
                t: 28.0,
                label: "Harvest".into(),
                kind: EventKind::Readout,
            },
        ],
        phases: vec![TimelinePhase {
            t0: 7.0,
            t1: 21.0,
            label: "Treatment".into(),
        }],
    };
    let tl = build_timeline(&spec, &theme()).unwrap();
    assert_eq!(tl.major_ticks, vec![0.0, 7.0, 14.0, 21.0, 28.0]);
    assert_eq!(tl.group.count_tokens("bio-timeline-minor-tick"), 29);
    assert_eq!(tl.group.count_tokens("bio-timeline-dose"), 4); // 2 heads + 2 shafts
    assert_eq!(tl.ports.len(), 5);
    assert!((tl.ports[1].x - (20.0 + 400.0 * 7.0 / 28.0)).abs() < 1e-9);
    assert!(tl.group.to_fragment().unwrap().contains(">Day 14</text>"));
    assert!(build_timeline(&TimelineSpec { t_end: 0.0, ..spec }, &theme()).is_err());
}

#[test]
fn calibrated_scale_bar_matches_pixel_size() {
    let spec = ScaleBarSpec {
        um_per_px: 0.1625,
        max_length_px: 200.0,
        ..Default::default()
    };
    let (bar, g) = build_scale_bar(&spec, &theme()).unwrap();
    assert_eq!(bar.length_um, 20.0); // 200 px * 0.1625 = 32.5 um -> 20 um
    assert_eq!(
        (bar.physical_length, bar.unit),
        (20.0, figsmith_bio::connectors::ScaleBarUnit::Um)
    );
    assert!((bar.length_px - 20.0 / 0.1625).abs() < 1e-9);
    assert!(bar.length_px <= spec.max_length_px);
    let svg = g.to_fragment().unwrap();
    assert!(svg.contains("20 \u{00B5}m") && svg.contains("fill=\"#FFFFFF\""));
}

#[test]
fn labware_fill_levels_and_kinds() {
    for kind in [
        LabwareKind::Microcentrifuge,
        LabwareKind::Conical15,
        LabwareKind::Conical50,
        LabwareKind::Erlenmeyer,
        LabwareKind::PipetteTip,
    ] {
        let empty = build_labware(&LabwareSpec::new(kind, 0.0), &theme()).unwrap();
        assert_eq!(empty.count_tokens("bio-labware-liquid"), 0, "{kind:?}");
        let half = build_labware(
            &LabwareSpec {
                pellet: 0.5,
                cap_open: true,
                ..LabwareSpec::new(kind, 0.5)
            },
            &theme(),
        )
        .unwrap();
        assert_eq!(half.count_tokens("bio-labware-liquid"), 1, "{kind:?}");
        assert_clean_svg(&format!("<svg>\n{}", half.to_fragment().unwrap()));
    }
    let y_lo = figsmith_bio::connectors::liquid_surface_y(LabwareKind::Conical50, 0.25);
    let y_hi = figsmith_bio::connectors::liquid_surface_y(LabwareKind::Conical50, 0.75);
    assert!(y_hi < y_lo, "fuller tube has a higher (smaller y) surface");
}

// ---------------------------------------------------------------- emitter + perf

#[test]
fn full_scene_document_is_clean_and_byte_deterministic() {
    let build = || {
        let mut root = Group::new("bio-scene");
        let sp = Spine::circle(Point::new(150.0, 150.0), 90.0, false).unwrap();
        root.push_group(
            build_bilayer(
                &sp,
                &MembraneParams::default(),
                &[DockInterval::centered(40.0, 30.0)],
            )
            .unwrap()
            .to_group(&theme()),
        );
        let dna_sp = Spine::open(vec![CubicBez::new(
            (20.0, 320.0),
            (120.0, 260.0),
            (220.0, 380.0),
            (320.0, 320.0),
        )])
        .unwrap();
        root.push_group(
            build_bdna(&dna_sp, &DnaParams::default())
                .unwrap()
                .to_group(&theme()),
        );
        root.push_group(
            build_connector(
                &ConnectorSpec::new(
                    port("a", 10.0, 10.0, 1.0, 0.0),
                    port("b", 60.0, 90.0, 0.0, -1.0),
                    ArrowKind::Catalysis,
                ),
                &theme(),
            )
            .unwrap(),
        );
        emit_svg_document(&root, 0.0, 0.0, 400.0, 400.0).unwrap()
    };
    let a = build();
    let b = build();
    assert_eq!(a, b);
    assert_clean_svg(&a);
    assert!(a.starts_with("<svg xmlns=\"http://www.w3.org/2000/svg\""));
}

#[test]
fn nan_inputs_are_rejected_not_emitted() {
    assert!(Spine::line(Point::new(f64::NAN, 0.0), Point::new(1.0, 1.0)).is_err());
    let bad = MembraneParams {
        head_radius: f64::INFINITY,
        ..Default::default()
    };
    let sp = Spine::line(Point::new(0.0, 0.0), Point::new(10.0, 0.0)).unwrap();
    assert!(build_bilayer(&sp, &bad, &[]).is_err());
    assert!(build_bdna(
        &sp,
        &DnaParams {
            pitch: 0.0,
            ..Default::default()
        }
    )
    .is_err());
    let c = ConnectorSpec::new(
        port("a", 0.0, 0.0, 1.0, 0.0),
        port("b", 0.0, 0.0, 1.0, 0.0),
        ArrowKind::Activation,
    );
    assert!(build_connector(&c, &theme()).is_err());
}

#[test]
fn performance_budgets() {
    let t = theme();
    let vesicle = Spine::circle(Point::new(0.0, 0.0), 120.0, true).unwrap();
    let mp = MembraneParams::default();
    let docks = [DockInterval::centered(100.0, 30.0)];
    let membrane_ms = median_ms(15, || {
        let b = build_bilayer(&vesicle, &mp, &docks).unwrap();
        std::hint::black_box(b.to_group(&t));
    });
    let dna_sp = Spine::open(vec![CubicBez::new(
        (0.0, 0.0),
        (100.0, -80.0),
        (200.0, 80.0),
        (300.0, 0.0),
    )])
    .unwrap();
    let dna_ms = median_ms(15, || {
        std::hint::black_box(
            build_bdna(&dna_sp, &DnaParams::default())
                .unwrap()
                .to_group(&t),
        );
    });
    let plate = PlateData {
        format: Some(PlateFormat::W384),
        ..Default::default()
    };
    let plate_ms = median_ms(15, || {
        std::hint::black_box(render_plate(&plate, &PlateRenderParams::default(), &t).unwrap());
    });
    let conn = ConnectorSpec::new(
        port("a", 0.0, 0.0, 1.0, 0.0),
        port("b", 200.0, 90.0, -1.0, 0.0),
        ArrowKind::Modification(PtmKind::Phospho),
    );
    let conn_ms = median_ms(15, || {
        std::hint::black_box(build_connector(&conn, &t).unwrap());
    });
    println!(
        "PERF median ms ({}): membrane(R=120 vesicle + dock)={membrane_ms:.4} bdna(~330px)={dna_ms:.4} plate384={plate_ms:.4} connector={conn_ms:.4}",
        if cfg!(debug_assertions) { "debug" } else { "release" }
    );
    assert!(membrane_ms < budget(1.0), "membrane {membrane_ms} ms");
    assert!(dna_ms < budget(2.0), "dna {dna_ms} ms");
    assert!(plate_ms < budget(2.0), "plate {plate_ms} ms");
    assert!(conn_ms < budget(2.0), "connector {conn_ms} ms");
}

#[test]
fn reversible_arrow_reads_as_forward_top_reverse_bottom() {
    // left-to-right in SVG y-down space: forward harpoon on the upper shaft
    let spec = ConnectorSpec::new(
        port("a", 0.0, 50.0, 1.0, 0.0),
        port("b", 120.0, 50.0, -1.0, 0.0),
        ArrowKind::Reversible,
    );
    let g = build_connector(&spec, &theme()).unwrap();
    let mut harpoons = Vec::new();
    g.walk(&mut |n| {
        if let Node::Line {
            x1,
            y1,
            x2,
            y2,
            token,
            ..
        } = n
        {
            if token == "bio-connector-head-harpoon" {
                harpoons.push((*x1, *y1, *x2, *y2));
            }
        }
    });
    assert_eq!(harpoons.len(), 2);
    let (fx, fy, _, fby) = harpoons[0]; // forward tip at the target end
    let (rx, ry, _, rby) = harpoons[1]; // reverse tip at the source end
    assert!(fx > 119.0 && rx < 1.0);
    assert!(
        fy < ry,
        "forward shaft must sit above the reverse shaft (⇌)"
    );
    assert!(fby < fy && rby > ry, "barbs point outward");
}

#[test]
fn ssrna_strands_lay_out_at_nucleotide_pitch() {
    let rp = RnaParams {
        origin_x: 10.0,
        origin_y: 20.0,
        ..Default::default()
    };
    let lin = build_hairpin("........", Some("AUGGCUAA"), &rp).unwrap();
    assert!(lin.loop_circle.is_none() && lin.pairs.is_empty());
    for w in lin.positions.windows(2) {
        assert!(((w[1] - w[0]).hypot() - rp.nt_pitch).abs() < 1e-9);
    }
    let sp = Spine::open(vec![CubicBez::new(
        (0.0, 0.0),
        (40.0, -40.0),
        (80.0, 40.0),
        (120.0, 0.0),
    )])
    .unwrap();
    let ss = figsmith_bio::nucleic::build_ssrna_along(&sp, "AUGGCUAAGCUA", &rp).unwrap();
    assert_eq!(ss.positions.len(), 12);
    for (i, p) in ss.positions.iter().enumerate() {
        assert!(p.x.is_finite() && p.y.is_finite());
        assert!(
            (sp.nearest(*p).0 - i as f64 * rp.nt_pitch).abs() < 1e-3,
            "nt {i} not at arc length i*pitch"
        );
    }
    assert_eq!(ss.ports().len(), 12);
    let svg = ss.to_group(&theme()).to_fragment().unwrap();
    assert_clean_svg(&format!("<svg>\n{svg}"));
    assert!(figsmith_bio::nucleic::build_ssrna_along(&sp, &"A".repeat(200), &rp).is_err());
}

// ---------------------------------------------------------------- Bio engine nomenclature & color regressions

/// Minimal exact sRGB -> linear -> CIE Lab + CIEDE2000 + Viénot CVD/Grayscale check.
fn srgb_to_lab(r: u8, g: u8, b: u8) -> (f64, f64, f64) {
    let lin = |u: u8| {
        let s = u as f64 / 255.0;
        if s <= 0.04045 {
            s / 12.92
        } else {
            ((s + 0.055) / 1.055).powf(2.4)
        }
    };
    let (rl, gl, bl) = (lin(r), lin(g), lin(b));
    let x = (0.4124564 * rl + 0.3575761 * gl + 0.1804375 * bl) / 0.95047;
    let y = (0.2126729 * rl + 0.7151522 * gl + 0.0721750 * bl) / 1.00000;
    let z = (0.0193339 * rl + 0.1191920 * gl + 0.9503041 * bl) / 1.08883;
    let f = |t: f64| {
        if t > 0.008856 {
            t.cbrt()
        } else {
            7.787 * t + 16.0 / 116.0
        }
    };
    let (fx, fy, fz) = (f(x), f(y), f(z));
    (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))
}

fn ciede2000(c1: (u8, u8, u8), c2: (u8, u8, u8)) -> f64 {
    let (l1, a1, b1) = srgb_to_lab(c1.0, c1.1, c1.2);
    let (l2, a2, b2) = srgb_to_lab(c2.0, c2.1, c2.2);
    let c1p_raw = (a1 * a1 + b1 * b1).sqrt();
    let c2p_raw = (a2 * a2 + b2 * b2).sqrt();
    let c_bar = 0.5 * (c1p_raw + c2p_raw);
    let c_bar7 = c_bar.powi(7);
    let g = 0.5 * (1.0 - (c_bar7 / (c_bar7 + 25.0_f64.powi(7))).sqrt());
    let a1p = (1.0 + g) * a1;
    let a2p = (1.0 + g) * a2;
    let c1p = (a1p * a1p + b1 * b1).sqrt();
    let c2p = (a2p * a2p + b2 * b2).sqrt();
    let hp = |b: f64, ap: f64| {
        if b == 0.0 && ap == 0.0 {
            0.0
        } else {
            b.atan2(ap).to_degrees().rem_euclid(360.0)
        }
    };
    let h1p = hp(b1, a1p);
    let h2p = hp(b2, a2p);
    let dlp = l2 - l1;
    let dcp = c2p - c1p;
    let dhp = if c1p * c2p == 0.0 {
        0.0
    } else if (h2p - h1p).abs() <= 180.0 {
        h2p - h1p
    } else if h2p - h1p > 180.0 {
        h2p - h1p - 360.0
    } else {
        h2p - h1p + 360.0
    };
    let d_big_hp = 2.0 * (c1p * c2p).sqrt() * (0.5 * dhp).to_radians().sin();
    let l_bar_p = 0.5 * (l1 + l2);
    let c_bar_p = 0.5 * (c1p + c2p);
    let h_bar_p = if c1p * c2p == 0.0 {
        h1p + h2p
    } else if (h1p - h2p).abs() <= 180.0 {
        0.5 * (h1p + h2p)
    } else if h1p + h2p < 360.0 {
        0.5 * (h1p + h2p + 360.0)
    } else {
        0.5 * (h1p + h2p - 360.0)
    };
    let t = 1.0 - 0.17 * (h_bar_p - 30.0).to_radians().cos()
        + 0.24 * (2.0 * h_bar_p).to_radians().cos()
        + 0.32 * (3.0 * h_bar_p + 6.0).to_radians().cos()
        - 0.20 * (4.0 * h_bar_p - 63.0).to_radians().cos();
    let d_theta = 30.0 * (-((h_bar_p - 275.0) / 25.0).powi(2)).exp();
    let c_bar_p7 = c_bar_p.powi(7);
    let rc = 2.0 * (c_bar_p7 / (c_bar_p7 + 25.0_f64.powi(7))).sqrt();
    let sl = 1.0 + (0.015 * (l_bar_p - 50.0).powi(2)) / (20.0 + (l_bar_p - 50.0).powi(2)).sqrt();
    let sc = 1.0 + 0.045 * c_bar_p;
    let sh = 1.0 + 0.015 * c_bar_p * t;
    let rt = -(2.0 * d_theta).to_radians().sin() * rc;
    ((dlp / sl).powi(2) + (dcp / sc).powi(2) + (d_big_hp / sh).powi(2) + rt * (dcp / sc) * (d_big_hp / sh))
        .sqrt()
}

fn sim_deutan(c: (u8, u8, u8)) -> (u8, u8, u8) {
    let lin = |u: u8| {
        let s = u as f64 / 255.0;
        if s <= 0.04045 { s / 12.92 } else { ((s + 0.055) / 1.055).powf(2.4) }
    };
    let unlin = |x: f64| {
        let y = x.clamp(0.0, 1.0);
        let s = if y <= 0.0031308 { 12.92 * y } else { 1.055 * y.powf(1.0 / 2.4) - 0.055 };
        (s * 255.0).round().clamp(0.0, 255.0) as u8
    };
    let (r, g, b) = (lin(c.0), lin(c.1), lin(c.2));
    // Viénot 1999 Deuteranopia linear RGB matrix
    let dr = 0.29275 * r + 0.70725 * g;
    let dg = 0.29275 * r + 0.70725 * g;
    let db = -0.02234 * r + 0.02234 * g + b;
    (unlin(dr), unlin(dg), unlin(db))
}

fn sim_gray(c: (u8, u8, u8)) -> (u8, u8, u8) {
    let lin = |u: u8| {
        let s = u as f64 / 255.0;
        if s <= 0.04045 { s / 12.92 } else { ((s + 0.055) / 1.055).powf(2.4) }
    };
    let y = 0.2126729 * lin(c.0) + 0.7151522 * lin(c.1) + 0.0721750 * lin(c.2);
    let s = if y <= 0.0031308 { 12.92 * y } else { 1.055 * y.powf(1.0 / 2.4) - 0.055 };
    let v = (s * 255.0).round().clamp(0.0, 255.0) as u8;
    (v, v, v)
}

#[test]
fn r05_m04_dna_cvd_safe_nucleotide_palette_polarity_and_no_stub_rungs() {
    let p = DnaParams {
        sequence: Some("ATGC".into()),
        ..DnaParams::default()
    };
    let sp = Spine::line(Point::new(0.0, 0.0), Point::new(4.0 * p.pitch, 0.0)).unwrap();
    let h = build_bdna(&sp, &p).unwrap();
    let g = h.to_group(&theme());
    let svg = g.to_fragment().unwrap();

    // 1. Polarity labels 5′ and 3′ emitted by default
    assert!(svg.contains("5\u{2032}"), "B-DNA must render 5' polarity indicators");
    assert!(svg.contains("3\u{2032}"), "B-DNA must render 3' polarity indicators");
    assert_eq!(g.count_tokens("bio-dna-polarity-5p"), 2);
    assert_eq!(g.count_tokens("bio-dna-polarity-3p"), 2);

    // 2. Every emitted SVG rung half-line must have non-degenerate length >= 0.6 * ribbon_width
    //    (so full rung >= 1.2 * ribbon_width) and cross across y=0 (no same-side rungs!).
    let mut rung_colors = std::collections::HashMap::<char, (u8, u8, u8)>::new();
    let mut rung_halves = 0usize;
    g.walk(&mut |n| {
        if let Node::Line { x1, y1, x2, y2, style, token } = n {
            if let Some(ch_str) = token.strip_prefix("bio-dna-rung-") {
                rung_halves += 1;
                let half_len = ((x2 - x1).powi(2) + (y2 - y1).powi(2)).sqrt();
                assert!(
                    half_len >= 0.6 * p.ribbon_width - 1e-6,
                    "degenerate crossing stub rung emitted: half_len={half_len:.3}"
                );
                if let (Some(ch), Some(hex)) = (ch_str.chars().next(), style.stroke.as_deref()) {
                    let rgb = figsmith_bio::color::Rgb::from_hex(hex).unwrap();
                    rung_colors.insert(ch, (rgb.r, rgb.g, rgb.b));
                }
            }
        }
    });
    assert!(rung_halves >= 20, "expected plenty of clean non-degenerate rungs");
    let ca = rung_colors[&'A'];
    let ct = rung_colors[&'T'];
    let cg = rung_colors[&'G'];
    let cc = rung_colors[&'C'];
    assert!(
        ciede2000(sim_deutan(ca), sim_deutan(ct)) >= 12.0,
        "A-T Deuteranopia ΔE must be >= 12"
    );
    assert!(
        ciede2000(sim_gray(ca), sim_gray(ct)) >= 12.0,
        "A-T Grayscale ΔE must be >= 12"
    );
    assert!(
        ciede2000(sim_deutan(cg), sim_deutan(cc)) >= 12.0,
        "G-C Deuteranopia ΔE must be >= 12"
    );
    assert!(
        ciede2000(sim_gray(cg), sim_gray(cc)) >= 12.0,
        "G-C Grayscale ΔE must be >= 12"
    );
}

#[test]
fn r05_m05_membrane_tight_lumen_guard_geometric_dock_and_outward_receptor_normal() {
    let p = MembraneParams::default(); // h = 8, r = 3

    // 1. Tight vesicle R = 10 <= h + r = 11 must NOT invert lumen through origin!
    let tight = Spine::circle(Point::new(0.0, 0.0), 10.0, true).unwrap();
    let b_tight = build_bilayer(&tight, &p, &[]).unwrap();
    assert!(
        b_tight.lumen.is_none(),
        "tight vesicle R=10 (<= h+r=11) must omit lumen instead of inverting through origin"
    );

    // 2. Curved vesicle R = 25 with docked receptor width = 16: zero concave-leaflet head penetration!
    let sp25 = Spine::circle(Point::new(0.0, 0.0), 25.0, true).unwrap();
    let dock = DockInterval::centered(0.0, 16.0);
    let b25 = build_bilayer(&sp25, &p, &[dock]).unwrap();
    for hd in &b25.heads {
        // Receptor at (25, 0) with tangent +Y, half_width = 8.0; with head radius 3.0,
        // any head with |x - 25| < h + 2r = 14 must have |y| >= 8.0 + 3.0 = 11.0!
        if (hd.center.x - 25.0).abs() < p.half_thickness + 2.0 * p.head_radius {
            assert!(
                hd.center.y.abs() >= 8.0 + p.head_radius - 1e-5,
                "concave-leaflet head at ({:.2}, {:.2}) penetrated docked receptor!",
                hd.center.x,
                hd.center.y
            );
        }
    }

    // 3. CCW closed vesicle receptor-0 anchor port normal must point strictly OUTWARD!
    let spec = MembraneSpec {
        spine: sp25,
        params: p,
        docks: vec![dock],
    };
    let ports = spec.anchor_ports().unwrap();
    let rec = ports.iter().find(|pt| pt.id == "receptor-0").unwrap();
    // At (25, 0) on circle centered at (0, 0), outward unit normal is (+1, 0)
    let dot = rec.x * rec.nx + rec.y * rec.ny;
    assert!(
        dot > 20.0,
        "CCW vesicle receptor-0 normal ({:.3}, {:.3}) at ({:.1}, {:.1}) must point outward!",
        rec.nx,
        rec.ny,
        rec.x,
        rec.y
    );
}

#[test]
fn r05_m07_m03_conical_pellet_inside_taper_and_microplate_ovrflw_control_no_collision() {
    // 1. Conical50 & Conical15 pellets must follow taper walls (never protrude at y=146)
    for (kind, max_hw_146) in [(LabwareKind::Conical50, 4.0), (LabwareKind::Conical15, 2.2)] {
        let g = build_labware(
            &LabwareSpec {
                pellet: 1.0,
                ..LabwareSpec::new(kind, 0.5)
            },
            &theme(),
        )
        .unwrap();
        let mut checked_146 = false;
        g.walk(&mut |n| {
            if let Node::Path { d, token, .. } = n {
                if token == "bio-labware-pellet" {
                    for cmd in &d.cmds {
                        if let figsmith_bio::svg_emit::PathCmd::L(pt) = cmd {
                            if (pt.y - 146.0).abs() < 1e-6 {
                                checked_146 = true;
                                assert!(
                                    pt.x.abs() <= max_hw_146 + 1e-6,
                                    "{kind:?} pellet protruded at y=146: |x|={} > {max_hw_146}",
                                    pt.x.abs()
                                );
                            }
                        }
                    }
                }
            }
        });
        assert!(checked_146, "{kind:?} pellet path must include taper breakpoint at y=146");
    }

    // 2. Microplate well with BOTH Overflow AND Positive control must offset OVRFLW vs '+'
    let mut wells = std::collections::BTreeMap::new();
    wells.insert(
        (0, 0),
        figsmith_bio::microplate::WellDatum {
            value: WellValue::Overflow,
            control: Some(ControlKind::Positive),
        },
    );
    let plate = PlateData {
        format: Some(PlateFormat::W24),
        wells,
        name: "ovrflw_ctrl".into(),
    };
    let rendered = render_plate(&plate, &PlateRenderParams::default(), &theme()).unwrap();
    let mut y_ovr = None;
    let mut y_ctl = None;
    rendered.group.walk(&mut |n| {
        if let Node::Text(t) = n {
            if t.token == "bio-plate-overflow-label" {
                y_ovr = Some(t.y);
            } else if t.token == "bio-plate-control-label" {
                y_ctl = Some(t.y);
            }
        }
    });
    let (yo, yc) = (y_ovr.expect("OVRFLW label"), y_ctl.expect("control label"));
    assert!(
        (yo - yc).abs() > 2.0,
        "OVRFLW (y={yo:.2}) and control badge (y={yc:.2}) collided!"
    );
}
