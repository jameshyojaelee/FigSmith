use figsmith_bio::{
    connectors::membrane_crossings,
    membrane::{build_bilayer, DockInterval, MembraneParams},
    nucleic::{build_bdna, DnaParams},
    spine::Spine,
    svg_emit::PathCmd,
};
use kurbo::{CubicBez, Point};
use std::f64::consts::TAU;

#[test]
fn right_handed_bdna_with_asymmetric_grooves_and_antiparallel_bases() {
    let p = DnaParams {
        sequence: Some("ATGC".into()),
        ..Default::default()
    };
    // Recover the angular gap from the two rendered offset/depth coordinates.
    let (_, _, y, z) = p.strand_offsets(0.);
    let minor = (y / p.amplitude).atan2(z);
    let ratio = (TAU - minor) / minor;
    assert!((1.6..2.).contains(&ratio) && (ratio - 230. / 130.).abs() < 1e-10);
    for end in [Point::new(156., 0.), Point::new(0., -156.)] {
        let sp = Spine::line(Point::ZERO, end).unwrap();
        let dna = build_bdna(&sp, &p).unwrap();
        assert_eq!(
            dna.rungs
                .iter()
                .take(4)
                .map(|r| r.base2)
                .collect::<String>(),
            "TACG"
        );
        for w in dna.rungs.windows(2) {
            assert!((w[1].s - w[0].s - p.pitch / 10.5).abs() < 1e-9);
        }
        assert_eq!(dna.crossings.len(), 6);
        for (i, &s) in dna.crossings.iter().enumerate() {
            let front = dna
                .segments
                .iter()
                .find(|seg| seg.front && seg.s0 < s && s < seg.s1)
                .unwrap();
            assert_eq!(front.strand, 1 + (i % 2) as u8);
            let point = |u| {
                let f = sp.frame_at(u);
                let (a, _, b, _) = p.strand_offsets(u);
                f.pos + f.normal * if front.strand == 1 { a } else { b }
            };
            let d = point(s + 0.1) - point(s - 0.1);
            assert!(d.x > 0. && if end.x > 0. { d.y > 0. } else { d.y < 0. });
        }
    }
}

#[test]
fn necks_and_vesicles_keep_two_inward_tails_per_head() {
    let p = MembraneParams {
        unsaturated_fraction: 1.,
        ..Default::default()
    };
    for sp in [
        Spine::line(Point::ZERO, Point::new(180., 0.)).unwrap(),
        Spine::open(vec![CubicBez::new(
            (0., 0.),
            (60., -20.),
            (120., 20.),
            (180., 0.),
        )])
        .unwrap(),
        Spine::open(vec![
            CubicBez::new((0., 0.), (100., 0.), (15., 90.), (60., 90.)),
            CubicBez::new((60., 90.), (105., 90.), (20., 0.), (120., 0.)),
        ])
        .unwrap(),
        Spine::circle(Point::ZERO, 8., true).unwrap(),
        Spine::circle(Point::ZERO, 48., false).unwrap(),
    ] {
        let b = build_bilayer(&sp, &p, &[]).unwrap();
        assert!(b.min_head_distance() >= 2. * p.head_radius - 1e-9);
        for (leaf, path) in &b.tails {
            let mut it = path.cmds.iter();
            for h in b.leaflet_heads(*leaf) {
                let f = sp.frame_at(h.s);
                let k = f.curvature * leaf.sign();
                let expected = if k > 0. {
                    p.half_thickness.min(0.82 / k)
                } else {
                    p.half_thickness
                };
                assert!((expected - h.h_eff).abs() < 1e-8);
                let (
                    Some(PathCmd::M(a)),
                    Some(PathCmd::C(c, d, e)),
                    Some(PathCmd::M(u)),
                    Some(PathCmd::L(v)),
                    Some(PathCmd::L(w)),
                ) = (it.next(), it.next(), it.next(), it.next(), it.next())
                else {
                    panic!("incomplete lipid")
                };
                for pts in [&[*a, *c, *d, *e][..], &[*u, *v, *w][..]] {
                    for pair in pts.windows(2) {
                        assert!((pair[1] - pair[0]).dot(h.outward) < 0.);
                    }
                    assert!((*pts.last().unwrap() - f.pos).dot(h.outward) > 0.);
                }
                assert!((*w - *v).dot(h.tangent) > 0.);
            }
            assert!(it.next().is_none());
        }
    }
}

#[test]
fn wrapped_dock_subsumes_multiple_disjoint_intervals() {
    let sp = Spine::circle(Point::ZERO, 50., true).unwrap();
    let docks = [
        DockInterval::centered(10., 4.),
        DockInterval::centered(30., 4.),
        DockInterval::centered(0., 100.),
    ];
    let b = build_bilayer(&sp, &Default::default(), &docks).unwrap();
    assert_eq!(b.core_pieces.len(), 1);
    assert!(b.heads.iter().all(|h| h.s.min(sp.length() - h.s) > 53.));
}

#[test]
fn close_membrane_crossings_are_distinct_and_in_route_order() {
    let route = Spine::line(Point::ZERO, Point::new(1000., 0.)).unwrap();
    let membrane = Spine::circle(Point::new(502., 0.), 0.4, true).unwrap();
    let hits = membrane_crossings(&route, &membrane);
    assert_eq!(hits.len(), 2);
    assert!((hits[0] - 501.6).abs() < 1e-6 && (hits[1] - 502.4).abs() < 1e-6);
}

#[test]
fn no_orphan_heads_when_tails_cannot_fit() {
    let sp = Spine::line(Point::ZERO, Point::new(100., 0.)).unwrap();
    let p = MembraneParams {
        half_thickness: 3.2,
        ..Default::default()
    };
    let b = build_bilayer(&sp, &p, &[]).unwrap();
    assert!(b.heads.is_empty());
    assert_eq!(b.guard_removed, b.lattice_counts.0 + b.lattice_counts.1);
}

#[test]
fn all_plate_grids_fit_centered_without_well_overlap() {
    use figsmith_bio::microplate::{PlateFormat, PLATE_HEIGHT_MM, PLATE_WIDTH_MM};
    for (p, n) in PlateFormat::ALL.into_iter().zip([6, 12, 24, 48, 96, 384]) {
        assert_eq!(p.well_count(), n);
        let (x, y) = p.well_center_mm(0, 0);
        let (u, v) = p.well_center_mm(p.rows() - 1, p.cols() - 1);
        assert!((x + u - PLATE_WIDTH_MM).abs() < 1e-9 && (y + v - PLATE_HEIGHT_MM).abs() < 1e-9);
        assert!(x.min(y) * 2. >= p.well_size_mm() && p.pitch_mm() > p.well_size_mm());
    }
}
