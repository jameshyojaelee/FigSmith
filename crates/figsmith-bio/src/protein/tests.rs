//! Real structural biology unit, geometric invariant, and performance tests for
//! the pure-Rust PDB / mmCIF / AlphaFold 3D-to-2D molecular vector projector.

use std::collections::HashSet;
use std::f64::consts::TAU;
use std::fmt::Write as _;
use std::time::Instant;

use kurbo::{PathEl, Point};

use crate::color::{BioTheme, Oklab, Rgb};

use super::ribbon::{clip_convex_polys, v3_add, v3_cross, v3_dot, v3_normalize, v3_scale, v3_sub};
use super::*;

// ---------------------------------------------------------------------------
// Realistic Structural Biology Fixture Generators (Engh-Huber NeRF Geometry)
// ---------------------------------------------------------------------------

#[derive(Clone)]
struct BuiltResidue {
    res_name: &'static str,
    seq_num: i32,
    n: [f64; 3],
    ca: [f64; 3],
    c: [f64; 3],
    o: [f64; 3],
    cb: Option<[f64; 3]>,
    bfactor: f64,
}

/// Natural Extension Reference Frame (NeRF): place atom D given A, B, C, bond length `r`,
/// bond angle `theta_deg` (B-C-D), and dihedral `phi_deg` (A-B-C-D).
fn nerf_place(a: [f64; 3], b: [f64; 3], c: [f64; 3], r: f64, theta_deg: f64, phi_deg: f64) -> [f64; 3] {
    let bc = v3_normalize(v3_sub(c, b)).unwrap();
    let ab = v3_sub(b, a);
    let n = v3_normalize(v3_cross(ab, bc)).unwrap_or([0.0, 0.0, 1.0]);
    let m = v3_cross(n, bc);

    let theta = (180.0 - theta_deg).to_radians();
    let phi = phi_deg.to_radians();

    let d_bc = r * theta.cos();
    let d_m = r * theta.sin() * phi.cos();
    let d_n = r * theta.sin() * phi.sin();

    v3_add(
        c,
        v3_add(v3_scale(bc, d_bc), v3_add(v3_scale(m, d_m), v3_scale(n, d_n))),
    )
}

type BackboneTuple = ([f64; 3], [f64; 3], [f64; 3], [f64; 3], [f64; 3]);

/// Build a polypeptide segment with exact Engh & Huber backbone bond lengths/angles
/// from a slice of `(phi_deg, psi_deg)` torsion pairs.
fn build_nerf_chain(torsions: &[(f64, f64)]) -> Vec<BackboneTuple> {
    let mut out = Vec::with_capacity(torsions.len());
    // Seed residue 0
    let mut prev_c = [-1.329, 0.0, 0.0];
    let mut n0 = [0.0, 0.0, 0.0];
    let mut ca0 = [
        1.458 * (180.0 - 121.7f64).to_radians().cos(),
        1.458 * (180.0 - 121.7f64).to_radians().sin(),
        0.0,
    ];

    for (i, &(phi, psi)) in torsions.iter().enumerate() {
        let (n, ca) = if i == 0 {
            (n0, ca0)
        } else {
            let (pn, pca, pc, _, _) = out[i - 1];
            let n_new = nerf_place(pn, pca, pc, 1.329, 116.2, torsions[i - 1].1);
            let ca_new = nerf_place(pca, pc, n_new, 1.458, 121.7, 180.0);
            prev_c = pc;
            (n_new, ca_new)
        };
        let c = nerf_place(prev_c, n, ca, 1.525, 111.2, phi);
        // Carbonyl O sits trans to N_{i+1}, i.e. dihedral `psi + 180°` around CA-C
        let o = nerf_place(n, ca, c, 1.231, 120.8, psi + 180.0);
        // L-amino acid CB
        let cb = nerf_place(c, n, ca, 1.522, 110.5, -122.5);
        out.push((n, ca, c, o, cb));
        n0 = n;
        ca0 = ca;
    }
    out
}

/// Transform all 5 atoms of a residue tuple by a 3x3 rotation (columns) + translation.
fn xform_res(r: BackboneTuple, rot: [[f64; 3]; 3], trans: [f64; 3]) -> BackboneTuple {
    let apply = |p: [f64; 3]| -> [f64; 3] {
        [
            rot[0][0] * p[0] + rot[1][0] * p[1] + rot[2][0] * p[2] + trans[0],
            rot[0][1] * p[0] + rot[1][1] * p[1] + rot[2][1] * p[2] + trans[1],
            rot[0][2] * p[0] + rot[1][2] * p[1] + rot[2][2] * p[2] + trans[2],
        ]
    };
    (apply(r.0), apply(r.1), apply(r.2), apply(r.3), apply(r.4))
}

/// Construct a realistic 46-aa Crambin-like (`1CRN`) alpha/beta fold with genuine
/// Kabsch-Sander hydrogen bonds in BOTH its 2 alpha-helices (res 7-19, 23-30) and
/// its 2-strand antiparallel beta-sheet (res 1-5 paired with res 32-36), plus
/// C-terminal coil (res 37-46).
fn build_crambin_46_fold() -> Vec<BuiltResidue> {
    // 1CRN sequence (46 residues)
    const SEQ: [&str; 46] = [
        "THR", "THR", "CYS", "CYS", "PRO", "SER", "ILE", "VAL", "ALA", "ARG", "SER", "ASN",
        "PHE", "ASN", "VAL", "CYS", "ARG", "LEU", "PRO", "GLY", "THR", "PRO", "GLU", "ALA",
        "ILE", "CYS", "ALA", "THR", "TYR", "THR", "GLY", "CYS", "ILE", "ILE", "ILE", "PRO",
        "GLY", "ALA", "THR", "CYS", "PRO", "GLY", "ASP", "TYR", "ALA", "ASN",
    ];
    // Replace Pro at sheet/helix interior positions with Ala/Val in the geometry builder?
    // Keep realistic Crambin sequence; note PRO at 5, 19, 22, 36, 41 sit at strand/helix ends & turns!
    // Build strand beta1 (5 residues, ideal antiparallel beta torsion phi=-139, psi=+135).
    let beta1_raw = build_nerf_chain(&[(-139.0, 135.0); 5]);

    // Compute local orthonormal frame (u along strand, v along C=O of residue 1, w = u x v)
    let u = v3_normalize(v3_sub(beta1_raw[4].1, beta1_raw[0].1)).unwrap();
    let co1 = v3_sub(beta1_raw[1].3, beta1_raw[1].2);
    let v_raw = v3_sub(co1, v3_scale(u, v3_dot(co1, u)));
    let v = v3_normalize(v_raw).unwrap();
    let w = v3_cross(u, v);

    // Build antiparallel partner strand beta2 (res 32..=36) by rotating beta1 180° about w
    // around midpoint of residues 1..=3, then translating by `d_sheet * v` so O(1)..H(3) and
    // O(3)..H(1) sit at ideal ~1.95 Å antiparallel H-bond distance!
    let pivot = beta1_raw[2].1; // CA of middle residue
    let rot_180_w = |p: [f64; 3]| -> [f64; 3] {
        let rel = v3_sub(p, pivot);
        let ru = v3_dot(rel, u);
        let rv = v3_dot(rel, v);
        let rw = v3_dot(rel, w);
        // 180° around w flips (u, v) -> (-u, -v), keeps w
        v3_add(
            pivot,
            v3_add(v3_scale(u, -ru), v3_add(v3_scale(v, -rv), v3_scale(w, rw))),
        )
    };
    let shift_v = v3_scale(v, 4.75);
    let mut beta2_raw = Vec::with_capacity(5);
    for r in &beta1_raw {
        beta2_raw.push((
            v3_add(rot_180_w(r.0), shift_v),
            v3_add(rot_180_w(r.1), shift_v),
            v3_add(rot_180_w(r.2), shift_v),
            v3_add(rot_180_w(r.3), shift_v),
            v3_add(rot_180_w(r.4), shift_v),
        ));
    }
    // Check: beta2_raw[0] is near beta1_raw[4], and beta2_raw[4] is near beta1_raw[0],
    // so beta2 runs N->C antiparallel to beta1!

    // Build alpha1 (13 residues, res 7..=19) and alpha2 (8 residues, res 23..=30)
    let alpha1_raw = build_nerf_chain(&[(-57.0, -47.0); 13]);
    let alpha2_raw = build_nerf_chain(&[(-57.0, -47.0); 8]);

    // Position alpha1 packed above the beta-sheet along +w (+7.5 Å) running roughly parallel to -u
    let h1_axis = v3_normalize(v3_sub(alpha1_raw[12].1, alpha1_raw[0].1)).unwrap();
    let h1_y = v3_normalize(v3_cross([0.0, 0.0, 1.0], h1_axis)).unwrap_or([0.0, 1.0, 0.0]);
    let h1_z = v3_cross(h1_axis, h1_y);
    // Map (h1_axis, h1_y, h1_z) -> (-u, v, w)
    let map_frame = |p: [f64; 3],
                     src_o: [f64; 3],
                     sx: [f64; 3],
                     sy: [f64; 3],
                     sz: [f64; 3],
                     dst_o: [f64; 3],
                     dx: [f64; 3],
                     dy: [f64; 3],
                     dz: [f64; 3]| {
        let rel = v3_sub(p, src_o);
        let a = v3_dot(rel, sx);
        let b = v3_dot(rel, sy);
        let c = v3_dot(rel, sz);
        v3_add(
            dst_o,
            v3_add(v3_scale(dx, a), v3_add(v3_scale(dy, b), v3_scale(dz, c))),
        )
    };

    let h1_origin = v3_add(beta1_raw[4].1, v3_add(v3_scale(w, 6.2), v3_scale(v, 1.2)));
    let alpha1: Vec<_> = alpha1_raw
        .iter()
        .map(|r| {
            let m = |p| {
                map_frame(
                    p,
                    alpha1_raw[0].1,
                    h1_axis,
                    h1_y,
                    h1_z,
                    h1_origin,
                    v3_scale(u, -1.0),
                    v,
                    w,
                )
            };
            (m(r.0), m(r.1), m(r.2), m(r.3), m(r.4))
        })
        .collect();

    // Position alpha2 antiparallel to alpha1 (running +u), shifted along +v (+7.0 Å)
    let h2_axis = v3_normalize(v3_sub(alpha2_raw[7].1, alpha2_raw[0].1)).unwrap();
    let h2_y = v3_normalize(v3_cross([0.0, 0.0, 1.0], h2_axis)).unwrap_or([0.0, 1.0, 0.0]);
    let h2_z = v3_cross(h2_axis, h2_y);
    let h2_origin = v3_add(alpha1[12].1, v3_add(v3_scale(v, 7.2), v3_scale(w, 1.2)));
    let alpha2: Vec<_> = alpha2_raw
        .iter()
        .map(|r| {
            let m = |p| {
                map_frame(
                    p,
                    alpha2_raw[0].1,
                    h2_axis,
                    h2_y,
                    h2_z,
                    h2_origin,
                    u,
                    v3_scale(v, -1.0),
                    w,
                )
            };
            (m(r.0), m(r.1), m(r.2), m(r.3), m(r.4))
        })
        .collect();

    // Helper: synthesize short smooth linker residue(s) interpolating between end CA and start CA
    let make_linker = |p_from: [f64; 3], p_to: [f64; 3], count: usize| {
        let mut res = Vec::with_capacity(count);
        let dir = v3_normalize(v3_sub(p_to, p_from)).unwrap_or([1.0, 0.0, 0.0]);
        let perp = v3_normalize(v3_cross(dir, [0.0, 0.0, 1.0])).unwrap_or([0.0, 1.0, 0.0]);
        for k in 1..=count {
            let t = k as f64 / (count + 1) as f64;
            let ca = v3_add(
                v3_add(v3_scale(p_from, 1.0 - t), v3_scale(p_to, t)),
                v3_scale(perp, 1.1 * (t * std::f64::consts::PI).sin()),
            );
            let n = v3_sub(ca, v3_scale(dir, 1.2));
            let c = v3_add(ca, v3_scale(dir, 1.2));
            let o = v3_add(c, v3_scale(perp, 1.23));
            let cb = v3_sub(ca, v3_scale(perp, 1.52));
            res.push((n, ca, c, o, cb));
        }
        res
    };

    let loop1 = make_linker(beta1_raw[4].1, alpha1[0].1, 1); // res 6
    let loop2 = make_linker(alpha1[12].1, alpha2[0].1, 3); // res 20..=22
    let loop3 = make_linker(alpha2[7].1, beta2_raw[0].1, 1); // res 31

    // C-terminal coil (res 37..=46): smooth curved loop wrapping back toward beta1
    let mut tail_raw = build_nerf_chain(&[
        (-75.0, 145.0),
        (-95.0, 15.0),
        (-65.0, -30.0),
        (-110.0, 120.0),
        (-80.0, 160.0),
        (-70.0, 140.0),
        (-120.0, 110.0),
        (-85.0, 20.0),
        (-90.0, 150.0),
        (-100.0, 130.0),
    ]);
    let t_shift = v3_sub(
        v3_add(beta2_raw[4].1, v3_scale(u, -3.2)),
        tail_raw[0].1,
    );
    for r in &mut tail_raw {
        r.0 = v3_add(r.0, t_shift);
        r.1 = v3_add(r.1, t_shift);
        r.2 = v3_add(r.2, t_shift);
        r.3 = v3_add(r.3, t_shift);
        r.4 = v3_add(r.4, t_shift);
    }

    // Assemble all 46 residues: 5 + 1 + 13 + 3 + 8 + 1 + 5 + 10 = 46
    let mut raw_all = Vec::with_capacity(46);
    raw_all.extend_from_slice(&beta1_raw);
    raw_all.extend_from_slice(&loop1);
    raw_all.extend_from_slice(&alpha1);
    raw_all.extend_from_slice(&loop2);
    raw_all.extend_from_slice(&alpha2);
    raw_all.extend_from_slice(&loop3);
    raw_all.extend_from_slice(&beta2_raw);
    raw_all.extend_from_slice(&tail_raw);
    assert_eq!(raw_all.len(), 46);

    raw_all
        .into_iter()
        .enumerate()
        .map(|(idx, (n, ca, c, o, cb))| {
            let seq_num = (idx + 1) as i32;
            let res_name = SEQ[idx];
            // Realistic AlphaFold pLDDT profile spanning all 4 official confidence bands:
            //  * >= 90: core beta1 + alpha1 (res 1..=19)
            //  * 70..90: alpha2 + beta2 (res 23..=36)
            //  * 50..70: inter-helix loop (res 20..=22) and early tail (res 37..=41)
            //  * < 50: flexible C-terminal tail (res 42..=46)
            let bfactor = match seq_num {
                1..=19 => 94.5,
                20..=22 => 63.0,
                23..=36 => 82.0,
                37..=41 => 58.0,
                _ => 37.5,
            };
            BuiltResidue {
                res_name,
                seq_num,
                n,
                ca,
                c,
                o,
                cb: if res_name == "GLY" { None } else { Some(cb) },
                bfactor,
            }
        })
        .collect()
}

fn format_pdb_crambin(residues: &[BuiltResidue], include_ss_headers: bool) -> String {
    let mut s = String::with_capacity(32 * 1024);
    s.push_str("HEADER    PLANT PROTEIN                           30-APR-81   1CRN\n");
    if include_ss_headers {
        s.push_str("HELIX    1  H1 ILE A    7  PRO A   19  1                                  13\n");
        s.push_str("HELIX    2  H2 GLU A   23  THR A   30  1                                   8\n");
        s.push_str("SHEET    1   A 2 THR A   1  PRO A   5  0\n");
        s.push_str("SHEET    2   A 2 CYS A  32  PRO A  36 -1\n");
    }
    s.push_str("MODEL        1\n");
    let mut serial = 1usize;
    for r in residues {
        let atoms: [(&str, [f64; 3], &str); 4] = [
            (" N  ", r.n, "N"),
            (" CA ", r.ca, "C"),
            (" C  ", r.c, "C"),
            (" O  ", r.o, "O"),
        ];
        for (aname, p, elem) in atoms {
            let _ = writeln!(
                s,
                "ATOM  {:5} {:4} {:3} A{:4}    {:8.3}{:8.3}{:8.3}  1.00{:6.2}          {:>2}",
                serial, aname, r.res_name, r.seq_num, p[0], p[1], p[2], r.bfactor, elem
            );
            serial += 1;
        }
        if let Some(cb) = r.cb {
            // Emit altLoc A and B on residue 17 to exercise altLoc deduplication
            if r.seq_num == 17 {
                let _ = writeln!(
                    s,
                    "ATOM  {:5}  CB A{:3} A{:4}    {:8.3}{:8.3}{:8.3}  0.60{:6.2}           C",
                    serial, r.res_name, r.seq_num, cb[0], cb[1], cb[2], r.bfactor
                );
                serial += 1;
                let _ = writeln!(
                    s,
                    "ATOM  {:5}  CB B{:3} A{:4}    {:8.3}{:8.3}{:8.3}  0.40{:6.2}           C",
                    serial, r.res_name, r.seq_num, cb[0] + 0.5, cb[1] + 0.5, cb[2], r.bfactor
                );
                serial += 1;
            } else {
                let _ = writeln!(
                    s,
                    "ATOM  {:5}  CB  {:3} A{:4}    {:8.3}{:8.3}{:8.3}  1.00{:6.2}           C",
                    serial, r.res_name, r.seq_num, cb[0], cb[1], cb[2], r.bfactor
                );
                serial += 1;
            }
        }
    }
    // Add a HETATM cofactor ion (ZN)
    let _ = writeln!(
        s,
        "HETATM{:5} ZN    ZN A 101       2.000   2.000   2.000  1.00 95.00          ZN",
        serial
    );
    s.push_str("ENDMDL\n");
    // Second model should be ignored cleanly
    s.push_str("MODEL        2\n");
    s.push_str("ATOM      1  CA  ALA A   1      99.000  99.000  99.000  1.00 50.00           C\n");
    s.push_str("ENDMDL\nEND\n");
    s
}

fn format_mmcif(chains: &[(&str, &[BuiltResidue])], include_ss_headers: bool) -> String {
    let mut s = String::with_capacity(48 * 1024);
    s.push_str("data_AF_CRAMBIN\n#\n");
    if include_ss_headers {
        s.push_str("loop_\n");
        s.push_str("_struct_conf.conf_type_id\n");
        s.push_str("_struct_conf.beg_auth_asym_id\n");
        s.push_str("_struct_conf.beg_auth_seq_id\n");
        s.push_str("_struct_conf.end_auth_seq_id\n");
        for (cid, _) in chains {
            let _ = writeln!(s, "HELX_P {cid} 7 19");
            let _ = writeln!(s, "HELX_P {cid} 23 30");
        }
        s.push_str("#\nloop_\n");
        s.push_str("_struct_sheet_range.beg_auth_asym_id\n");
        s.push_str("_struct_sheet_range.beg_auth_seq_id\n");
        s.push_str("_struct_sheet_range.end_auth_seq_id\n");
        for (cid, _) in chains {
            let _ = writeln!(s, "{cid} 1 5");
            let _ = writeln!(s, "{cid} 32 36");
        }
        s.push_str("#\n");
    }
    s.push_str("loop_\n");
    s.push_str("_atom_site.group_PDB\n");
    s.push_str("_atom_site.id\n");
    s.push_str("_atom_site.type_symbol\n");
    s.push_str("_atom_site.label_atom_id\n");
    s.push_str("_atom_site.label_alt_id\n");
    s.push_str("_atom_site.label_comp_id\n");
    s.push_str("_atom_site.auth_asym_id\n");
    s.push_str("_atom_site.auth_seq_id\n");
    s.push_str("_atom_site.pdbx_PDB_ins_code\n");
    s.push_str("_atom_site.Cartn_x\n");
    s.push_str("_atom_site.Cartn_y\n");
    s.push_str("_atom_site.Cartn_z\n");
    s.push_str("_atom_site.B_iso_or_equiv\n");
    s.push_str("_atom_site.pdbx_PDB_model_num\n");

    let mut id = 1usize;
    for &(cid, residues) in chains {
        for r in residues {
            let atoms: [(&str, [f64; 3], &str); 4] = [
                ("N", r.n, "N"),
                ("CA", r.ca, "C"),
                ("C", r.c, "C"),
                ("O", r.o, "O"),
            ];
            for (aname, p, elem) in atoms {
                let _ = writeln!(
                    s,
                    "ATOM {id} {elem} {aname} . {} {cid} {} ? {:.3} {:.3} {:.3} {:.2} 1",
                    r.res_name, r.seq_num, p[0], p[1], p[2], r.bfactor
                );
                id += 1;
            }
            if let Some(cb) = r.cb {
                let _ = writeln!(
                    s,
                    "ATOM {id} C CB . {} {cid} {} ? {:.3} {:.3} {:.3} {:.2} 1",
                    r.res_name, r.seq_num, cb[0], cb[1], cb[2], r.bfactor
                );
                id += 1;
            }
        }
    }
    s.push_str("#\n");
    s
}

/// Extract polygon vertices from a closed quad `BezPath`.
fn bezpath_vertices(path: &kurbo::BezPath) -> Vec<Point> {
    let mut pts = Vec::new();
    for el in path.elements() {
        match *el {
            PathEl::MoveTo(p) | PathEl::LineTo(p) => pts.push(p),
            PathEl::QuadTo(c, p) => {
                pts.push(c);
                pts.push(p);
            }
            PathEl::CurveTo(c1, c2, p) => {
                pts.push(c1);
                pts.push(c2);
                pts.push(p);
            }
            PathEl::ClosePath => {}
        }
    }
    pts
}

fn poly_area_abs(pts: &[Point]) -> f64 {
    if pts.len() < 3 {
        return 0.0;
    }
    let mut s = 0.0;
    for i in 0..pts.len() {
        let a = pts[i];
        let b = pts[(i + 1) % pts.len()];
        s += a.x * b.y - b.x * a.y;
    }
    0.5 * s.abs()
}

fn orient_ccw(mut pts: Vec<Point>) -> Vec<Point> {
    if pts.len() < 3 {
        return pts;
    }
    let mut s = 0.0;
    for i in 0..pts.len() {
        let a = pts[i];
        let b = pts[(i + 1) % pts.len()];
        s += a.x * b.y - b.x * a.y;
    }
    if s < 0.0 {
        pts.reverse();
    }
    pts
}

fn assert_all_shapes_finite_and_in_viewport(
    proj: &ProjectedProtein,
    w: f64,
    h: f64,
    label: &str,
) {
    assert!(!proj.paths.is_empty(), "{label}: no shapes emitted");
    for (idx, sh) in proj.paths.iter().enumerate() {
        assert!(sh.z_depth.is_finite(), "{label} shape {idx}: non-finite z_depth");
        assert!(sh.stroke_width_mm.is_finite(), "{label} shape {idx}: non-finite stroke_width");
        assert!(!sh.svg_d.is_empty(), "{label} shape {idx}: empty svg_d");
        assert!(
            !sh.svg_d.contains("NaN") && !sh.svg_d.contains("inf"),
            "{label} shape {idx}: non-finite svg_d"
        );
        for p in bezpath_vertices(&sh.path) {
            assert!(
                p.x.is_finite() && p.y.is_finite(),
                "{label} shape {idx}: non-finite vertex {p:?}"
            );
            assert!(
                p.x >= 0.0 && p.x <= w && p.y >= 0.0 && p.y <= h,
                "{label} shape {idx}: vertex ({:.3}, {:.3}) outside viewport [0..{w}, 0..{h}]",
                p.x,
                p.y
            );
        }
    }
    for port in &proj.ports {
        assert!(
            port.x_mm.is_finite()
                && port.y_mm.is_finite()
                && port.z_depth.is_finite()
                && port.normal_2d[0].is_finite()
                && port.normal_2d[1].is_finite(),
            "{label} port {}: non-finite fields",
            port.id
        );
        assert!(
            port.x_mm >= 0.0 && port.x_mm <= w && port.y_mm >= 0.0 && port.y_mm <= h,
            "{label} port {}: ({:.3}, {:.3}) outside viewport",
            port.id,
            port.x_mm,
            port.y_mm
        );
        let nlen = (port.normal_2d[0].powi(2) + port.normal_2d[1].powi(2)).sqrt();
        assert!(
            (nlen - 1.0).abs() < 1e-6,
            "{label} port {}: normal_2d not unit length ({nlen})",
            port.id
        );
    }
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

#[test]
fn dssp_detects_helices_and_strands_on_headerless_alphafold_mmcif() {
    let fold = build_crambin_46_fold();
    let af_cif = format_mmcif(&[("A", &fold)], false);

    let spec = ProteinSpec::new(af_cif)
        .with_style(ProteinRenderStyle::CartoonRibbon)
        .with_color_mode(ProteinColorMode::AlphaFoldPlddt)
        .with_depth_fog(0.0)
        .with_anchors(["A:ARG17", "A:17", "A:33"]);

    let projected = project_protein(&spec, 120.0, 90.0).expect("AlphaFold mmCIF projection failed");

    assert_eq!(projected.stats.format, StructureFormat::MmCif);
    assert!(projected.stats.dssp_computed, "DSSP should run automatically on headerless AlphaFold mmCIF");
    assert_eq!(projected.stats.residue_count, 46);
    assert_eq!(projected.stats.chain_count, 1);

    // Must accurately detect alpha-helices (alpha1 res 7-19 + alpha2 res 23-30) AND
    // antiparallel beta-strands (beta1 res 1-5 + beta2 res 32-36)!
    assert!(
        projected.stats.helix_residues >= 14,
        "expected >= 14 DSSP helix residues, got {}",
        projected.stats.helix_residues
    );
    assert!(
        projected.stats.strand_residues >= 6,
        "expected >= 6 DSSP beta-strand residues, got {}",
        projected.stats.strand_residues
    );
    assert!(
        projected.stats.coil_residues >= 8,
        "expected >= 8 coil residues, got {}",
        projected.stats.coil_residues
    );

    // Verify all 4 AlphaFold pLDDT confidence bands are populated and exact official hexes emitted
    assert!(projected.stats.plddt_band_counts.iter().all(|&c| c > 0));
    let fills: HashSet<&str> = projected
        .paths
        .iter()
        .filter_map(|p| p.fill.as_deref())
        .collect();
    // With depth_fog = 0.0, coils and front-lit beta/helix faces emit the exact 4 AlphaFold hexes
    assert!(fills.contains("#0053D6"), "missing >=90 pLDDT #0053D6 in {fills:?}");
    assert!(fills.contains("#65CBF3"), "missing >=70 pLDDT #65CBF3 in {fills:?}");
    assert!(fills.contains("#FFDB13"), "missing >=50 pLDDT #FFDB13 in {fills:?}");
    assert!(fills.contains("#FF7D45"), "missing <50 pLDDT #FF7D45 in {fills:?}");

    // Verify residue anchor queries matched
    assert_eq!(projected.ports.len(), 3);
    assert_eq!(projected.ports[0].id, "A:ARG17");
    assert_eq!(projected.ports[1].id, "A:ARG17");
    assert_eq!(projected.ports[2].residue_seq, 33);
    assert_eq!(projected.ports[2].secondary_structure, SecondaryStructure::BetaStrand);
    assert_all_shapes_finite_and_in_viewport(&projected, 120.0, 90.0, "alphafold_mmcif");
}

#[test]
fn dssp_detects_parallel_beta_sheet_and_310_helix() {
    // 1. Parallel beta-sheet (two 6-residue strands shifted +4.85 Å along carbonyl vector)
    let s1 = build_nerf_chain(&[(-119.0, 113.0); 6]);
    let u = v3_normalize(v3_sub(s1[5].1, s1[0].1)).unwrap();
    let co1 = v3_sub(s1[1].3, s1[1].2);
    let v = v3_normalize(v3_sub(co1, v3_scale(u, v3_dot(co1, u)))).unwrap();
    let shift = v3_add(v3_scale(v, 4.80), v3_scale(u, 0.35));
    let s2: Vec<_> = s1
        .iter()
        .map(|r| {
            (
                v3_add(r.0, shift),
                v3_add(r.1, shift),
                v3_add(r.2, shift),
                v3_add(r.3, shift),
                v3_add(r.4, shift),
            )
        })
        .collect();

    let to_built = |raw: &[BackboneTuple]| -> Vec<BuiltResidue> {
        raw.iter()
            .enumerate()
            .map(|(i, &(n, ca, c, o, cb))| BuiltResidue {
                res_name: "VAL",
                seq_num: (i + 1) as i32,
                n,
                ca,
                c,
                o,
                cb: Some(cb),
                bfactor: 90.0,
            })
            .collect()
    };
    let b1 = to_built(&s1);
    let b2 = to_built(&s2);
    let cif = format_mmcif(&[("A", &b1), ("B", &b2)], false);
    let mut structure = parse_structure(&cif, Some(StructureFormat::MmCif)).unwrap();
    assign_dssp(&mut structure);
    let strand_count = structure
        .residues
        .iter()
        .filter(|r| r.ss == SecondaryStructure::BetaStrand)
        .count();
    assert!(
        strand_count >= 6,
        "expected parallel beta-sheet detection >= 6 residues, got {strand_count}"
    );

    // 2. 3_10 helix (ideal phi = -49°, psi = -26°)
    let h310 = build_nerf_chain(&[(-49.0, -26.0); 8]);
    let b310 = to_built(&h310);
    let cif310 = format_mmcif(&[("A", &b310)], false);
    let mut s310 = parse_structure(&cif310, Some(StructureFormat::MmCif)).unwrap();
    assign_dssp(&mut s310);
    let h310_count = s310
        .residues
        .iter()
        .filter(|r| r.ss == SecondaryStructure::Helix310)
        .count();
    assert!(
        h310_count >= 4,
        "expected 3_10 helix detection >= 4 residues, got {h310_count}"
    );
}

#[test]
fn crambin_pdb_zero_z_inversions_and_360_anchor_continuity() {
    let fold = build_crambin_46_fold();
    let pdb = format_pdb_crambin(&fold, true);

    let w = 140.0;
    let h = 100.0;
    let axis = [0.25, 0.92, 0.29];

    let mut anchor_positions: Vec<Point> = Vec::with_capacity(13);
    let mut total_crossings_tested = 0usize;

    for step in 0..=12 {
        let angle = (step as f64 / 12.0) * TAU;
        let cam = CameraProjection::from_axis_angle(axis, angle).with_perspective(0.25);
        let spec = ProteinSpec::new(pdb.clone())
            .with_style(ProteinRenderStyle::CartoonRibbon)
            .with_color_mode(ProteinColorMode::SecondaryStructure)
            .with_camera(cam)
            .with_anchors(["A:17", "A:ARG17", "A:33"]);

        let proj = project_protein(&spec, w, h).expect("1CRN PDB projection failed");
        assert_eq!(proj.stats.format, StructureFormat::Pdb);
        assert!(!proj.stats.dssp_computed, "header HELIX/SHEET should be honored");
        assert_eq!(proj.stats.residue_count, 46);
        assert_all_shapes_finite_and_in_viewport(&proj, w, h, &format!("1crn_step_{step}"));

        // Verify both front & back helix shading + beta arrowheads exist
        assert!(proj.paths.iter().any(|p| p.token == "protein.strand.arrowhead"));
        assert!(proj.paths.iter().any(|p| p.token == "protein.helix.front"));

        // Independent Z-inversion audit across ALL overlapping non-adjacent ribbon shapes
        let polys: Vec<Vec<Point>> = proj
            .paths
            .iter()
            .map(|sh| orient_ccw(bezpath_vertices(&sh.path)))
            .collect();

        let mut z_inversions = 0usize;
        let mut first_inv = String::new();
        for i in 0..proj.paths.len() {
            let si = &proj.paths[i];
            let pi = &polys[i];
            for j in (i + 1)..proj.paths.len() {
                let sj = &proj.paths[j];
                // Skip same/adjacent residues on same chain
                if si.chain_id == sj.chain_id {
                    if let (Some(ri), Some(rj)) = (si.residue_seq, sj.residue_seq) {
                        if ri.abs_diff(rj) <= 1 {
                            continue;
                        }
                    }
                }
                let inter = clip_convex_polys(pi, &polys[j]);
                if poly_area_abs(&inter) > 1e-3 {
                    total_crossings_tested += 1;
                    // Earlier-painted shape `i` MUST NOT sit strictly in front of later-painted `j`
                    if si.z_depth > sj.z_depth + 0.05 {
                        if first_inv.is_empty() {
                            first_inv = format!(
                                "pair ({i}, {j}) res ({:?}, {:?}) tok ({}, {}) z ({:.3} vs {:.3}) area={:.4}",
                                si.residue_seq, sj.residue_seq, si.token, sj.token, si.z_depth, sj.z_depth, poly_area_abs(&inter)
                            );
                        }
                        z_inversions += 1;
                    }
                }
            }
        }
        assert_eq!(
            z_inversions, 0,
            "detected {z_inversions} Z-inversions at camera step {step} ({:.0} deg): {first_inv}",
            angle.to_degrees()
        );

        // Track A:17 anchor position for 360° continuity check
        assert_eq!(proj.ports.len(), 3);
        let p17 = Point::new(proj.ports[0].x_mm, proj.ports[0].y_mm);
        assert!((p17.x - proj.ports[1].x_mm).abs() < 1e-9);
        assert!((p17.y - proj.ports[1].y_mm).abs() < 1e-9);
        anchor_positions.push(p17);
    }

    assert!(
        total_crossings_tested > 0,
        "test structure should exhibit real 2D ribbon overlaps across 12 orientations"
    );

    // Exact 360° closure & smooth step continuity for A:17
    let p_start = anchor_positions[0];
    let p_end = *anchor_positions.last().unwrap();
    let closure_err = p_start.distance(p_end);
    assert!(
        closure_err < 1e-6,
        "A:17 360° anchor failed periodic closure: err = {closure_err} mm"
    );
    let max_step = anchor_positions
        .windows(2)
        .map(|win| win[0].distance(win[1]))
        .fold(0.0f64, f64::max);
    assert!(
        max_step < 25.0,
        "A:17 anchor step jumped discontinuously ({max_step} mm)"
    );
}

#[test]
fn multichain_dimer_mmcif_and_all_render_styles() {
    let chain_a = build_crambin_46_fold();
    // Create Chain B rotated 180° around Y and shifted +18 Å along X
    let rot_y_180 = [[-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, -1.0]];
    let chain_b: Vec<BuiltResidue> = chain_a
        .iter()
        .map(|r| {
            let dummy_cb = r.cb.unwrap_or(r.ca);
            let (n, ca, c, o, cb) = xform_res((r.n, r.ca, r.c, r.o, dummy_cb), rot_y_180, [18.0, 2.0, 3.0]);
            BuiltResidue {
                res_name: r.res_name,
                seq_num: r.seq_num,
                n,
                ca,
                c,
                o,
                cb: r.cb.map(|_| cb),
                bfactor: r.bfactor,
            }
        })
        .collect();

    let dimer_cif = format_mmcif(&[("A", &chain_a), ("B", &chain_b)], true);

    for style in [
        ProteinRenderStyle::CartoonRibbon,
        ProteinRenderStyle::GoodsellSilhouette,
        ProteinRenderStyle::BackboneTube,
        ProteinRenderStyle::SurfaceDots,
    ] {
        let spec = ProteinSpec::new(dimer_cif.clone())
            .with_style(style)
            .with_color_mode(ProteinColorMode::Chain)
            .with_cvd_safe(true)
            .with_camera(CameraProjection::from_euler_xyz(0.4, 0.7, 0.2))
            .with_anchors(["A:17", "B:17"]);

        let proj = project_protein(&spec, 160.0, 120.0).expect("dimer projection failed");
        assert_eq!(proj.stats.chain_count, 2);
        assert_eq!(proj.stats.residue_count, 92);
        assert_eq!(proj.ports.len(), 2);
        assert_eq!(proj.ports[0].chain_id, "A");
        assert_eq!(proj.ports[1].chain_id, "B");
        assert_all_shapes_finite_and_in_viewport(&proj, 160.0, 120.0, &format!("dimer_{style:?}"));

        // Verify deterministic SVG document emission with zero raster blurs
        let svg = proj
            .to_svg_document(160.0, 120.0, &BioTheme::default())
            .expect("SVG emission failed");
        assert!(svg.starts_with("<svg "));
        assert!(!svg.contains("feGaussianBlur"), "no raster blurs allowed");
    }
}

#[test]
fn goodsell_silhouette_depth_ordering_occlusion_and_oklab_fogging() {
    let fold = build_crambin_46_fold();
    let pdb = format_pdb_crambin(&fold, true);

    let spec = ProteinSpec::new(pdb)
        .with_style(ProteinRenderStyle::GoodsellSilhouette)
        .with_color_mode(ProteinColorMode::Monochrome)
        .with_include_hetatm(true)
        .with_depth_fog(0.42)
        .with_camera(CameraProjection::from_axis_angle([0.0, 1.0, 0.0], 0.65))
        .with_anchors(["A:17", "A:1"]);

    let proj = project_protein(&spec, 120.0, 120.0).expect("Goodsell projection failed");
    assert_all_shapes_finite_and_in_viewport(&proj, 120.0, 120.0, "goodsell");

    // 1. Back-to-front monotonic Z ordering
    for win in proj.paths.windows(2) {
        assert!(
            win[0].z_depth <= win[1].z_depth + 1e-9,
            "Goodsell shapes not monotonically depth-sorted: {} > {}",
            win[0].z_depth,
            win[1].z_depth
        );
    }

    // 2. Contains disks, analytical silhouette contours, and internal atomic creases
    let disks: Vec<&ProteinVectorShape> = proj
        .paths
        .iter()
        .filter(|s| s.token == "protein.goodsell.disk")
        .collect();
    let silhouettes: Vec<&ProteinVectorShape> = proj
        .paths
        .iter()
        .filter(|s| s.token == "protein.goodsell.silhouette")
        .collect();
    let creases: Vec<&ProteinVectorShape> = proj
        .paths
        .iter()
        .filter(|s| s.token == "protein.goodsell.crease")
        .collect();
    assert!(!disks.is_empty(), "Goodsell must emit atomic disks");
    assert!(!silhouettes.is_empty(), "Goodsell must emit dark ink silhouette arcs");
    assert!(!creases.is_empty(), "Goodsell must emit subtle internal atomic creases");

    // 3. Oklab depth fogging: deepest disk must be lighter (closer to white fog) than frontmost disk
    let back_disk = disks.first().unwrap();
    let front_disk = disks.last().unwrap();
    let l_back = Oklab::from_rgb(Rgb::from_hex(back_disk.fill.as_deref().unwrap()).unwrap()).l;
    let l_front = Oklab::from_rgb(Rgb::from_hex(front_disk.fill.as_deref().unwrap()).unwrap()).l;
    assert!(
        l_back > l_front + 0.04,
        "Oklab depth fogging should lighten backmost atoms vs frontmost (L_back={l_back:.3}, L_front={l_front:.3})"
    );

    // 4. Silhouettes must be bolder than internal creases
    assert!(silhouettes[0].stroke_width_mm > creases[0].stroke_width_mm);

    // 5. Zero raster blurs in emitted SVG
    let svg = proj
        .to_svg_document(120.0, 120.0, &BioTheme::default())
        .unwrap();
    assert!(!svg.contains("feGaussianBlur"));
    assert!(!svg.contains("filter="));
}

#[test]
fn parser_rejects_malformed_empty_truncated_and_nan_cleanly() {
    assert_eq!(
        project_protein(&ProteinSpec::new(""), 100.0, 100.0),
        Err(ProteinError::EmptyInput)
    );
    assert_eq!(
        project_protein(&ProteinSpec::new("   \n\t  "), 100.0, 100.0),
        Err(ProteinError::EmptyInput)
    );
    // Truncated ATOM line must error cleanly without panicking
    let trunc = "ATOM      1  CA  ALA A   1      10.0";
    assert!(matches!(
        project_protein(&ProteinSpec::new(trunc), 100.0, 100.0),
        Err(ProteinError::MalformedRecord(_))
    ));
    // NaN coordinate must error cleanly
    let nan_pdb = "ATOM      1  CA  ALA A   1         NaN   1.000   2.000  1.00 50.00           C\n";
    assert!(matches!(
        project_protein(&ProteinSpec::new(nan_pdb), 100.0, 100.0),
        Err(ProteinError::NonFinite(_))
    ));
    // Invalid viewport & zero quaternion
    let fold = build_crambin_46_fold();
    let pdb = format_pdb_crambin(&fold, true);
    assert!(matches!(
        project_protein(&ProteinSpec::new(pdb.clone()), 0.0, 100.0),
        Err(ProteinError::InvalidViewport { .. })
    ));
    let bad_cam = CameraProjection {
        quat: [0.0, 0.0, 0.0, 0.0],
        zoom: 1.0,
        perspective: 0.0,
    };
    assert!(matches!(
        project_protein(&ProteinSpec::new(pdb).with_camera(bad_cam), 100.0, 100.0),
        Err(ProteinError::InvalidCamera(_))
    ));
}

#[test]
fn performance_projection_under_20ms_budget() {
    let fold = build_crambin_46_fold();
    let af_cif = format_mmcif(&[("A", &fold)], false);

    let spec_ribbon = ProteinSpec::new(af_cif.clone())
        .with_style(ProteinRenderStyle::CartoonRibbon)
        .with_color_mode(ProteinColorMode::AlphaFoldPlddt)
        .with_camera(CameraProjection::from_axis_angle([0.3, 0.8, 0.5], 1.1))
        .with_anchors(["A:17", "A:33"]);

    let spec_goodsell = ProteinSpec::new(af_cif)
        .with_style(ProteinRenderStyle::GoodsellSilhouette)
        .with_color_mode(ProteinColorMode::SecondaryStructure)
        .with_camera(CameraProjection::from_axis_angle([0.3, 0.8, 0.5], 1.1))
        .with_anchors(["A:17"]);

    // Warmup
    let _ = project_protein(&spec_ribbon, 120.0, 90.0).unwrap();
    let _ = project_protein(&spec_goodsell, 120.0, 90.0).unwrap();

    let iters = 10usize;
    let t0 = Instant::now();
    for _ in 0..iters {
        let _ = project_protein(&spec_ribbon, 120.0, 90.0).unwrap();
    }
    let ribbon_ms = t0.elapsed().as_secs_f64() * 1000.0 / iters as f64;

    let t1 = Instant::now();
    for _ in 0..iters {
        let _ = project_protein(&spec_goodsell, 120.0, 90.0).unwrap();
    }
    let goodsell_ms = t1.elapsed().as_secs_f64() * 1000.0 / iters as f64;

    eprintln!(
        "[protein perf] 46-aa headerless AlphaFold mmCIF (DSSP + project): ribbon={ribbon_ms:.2} ms, goodsell={goodsell_ms:.2} ms"
    );

    // Release mode strictly < 20 ms; even debug builds stay comfortably fast (< 250 ms).
    let budget_ms = if cfg!(debug_assertions) { 250.0 } else { 20.0 };
    assert!(
        ribbon_ms < budget_ms,
        "CartoonRibbon projection took {ribbon_ms:.2} ms (budget < {budget_ms} ms)"
    );
    assert!(
        goodsell_ms < budget_ms,
        "GoodsellSilhouette projection took {goodsell_ms:.2} ms (budget < {budget_ms} ms)"
    );
}

#[test]
fn p0_1_utf8_multibyte_pdb_and_mmcif_no_panic() {
    use super::parser::{Element, SmallName};

    // SmallName must always truncate on valid UTF-8 char boundaries
    for raw in ["αβγδ", "Cα12345", "🔥AB", "12345é", "  αβ  ", "se123456"] {
        let sn = SmallName::from_trimmed(raw);
        let s = sn.as_str();
        assert!(s.len() <= 6, "SmallName exceeded 6 bytes: {s:?}");
        assert!(std::str::from_utf8(s.as_bytes()).is_ok());
    }
    assert_eq!(SmallName::from_trimmed("12345é").as_str(), "12345");
    assert_eq!(SmallName::from_trimmed("αβγδ").as_str(), "αβγ");

    // Element::infer_from_atom_name must never panic on multibyte UTF-8 strings
    for name in ["αC", "🔥", "βN", "éO", "α", "🔥X", "SE", "FE", " CA "] {
        let _ = Element::infer_from_atom_name(name, true);
        let _ = Element::infer_from_atom_name(name, false);
    }
    assert_eq!(Element::infer_from_atom_name("SE", false), Element::Se);
    assert_eq!(Element::infer_from_atom_name("FE1", true), Element::Metal);

    // mmCIF containing multibyte UTF-8 atom & residue names must parse without panicking
    let utf8_cif = "\
data_utf8_test
loop_
_atom_site.group_PDB
_atom_site.label_atom_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_seq_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
_atom_site.B_iso_or_equiv
_atom_site.type_symbol
HETATM αC 🔥R A 1 0.0 0.0 0.0 50.0 ?
HETATM 🔥X β12345 A 2 2.0 0.0 0.0 50.0 ?
ATOM CA ALA A 3 4.0 0.0 0.0 90.0 C
";
    let parsed = parse_structure(utf8_cif, Some(StructureFormat::MmCif))
        .expect("multibyte UTF-8 mmCIF must parse without panic");
    assert_eq!(parsed.atoms.len(), 3);
}

#[test]
fn p0_2_p0_3_p0_5_extreme_coords_nan_margin_zoom_clamp_and_1e200_quat() {
    // 1. 1e160 coordinates (symmetric outliers around a valid 4-residue backbone so centroid ~0)
    // must compute finite bounding_radius (scaled hypot) and never panic in DSSP or spatial grids
    let big_cif = "\
data_big_coords
loop_
_atom_site.group_PDB
_atom_site.label_atom_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_seq_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
_atom_site.B_iso_or_equiv
_atom_site.type_symbol
ATOM N ALA A 1 -1.0 0.0 0.0 80.0 N
ATOM CA ALA A 1 0.0 0.0 0.0 80.0 C
ATOM C ALA A 1 1.5 0.0 0.0 80.0 C
ATOM O ALA A 1 2.0 1.0 0.0 80.0 O
ATOM N ALA A 2 2.5 0.0 0.0 80.0 N
ATOM CA ALA A 2 3.8 0.2 0.0 80.0 C
ATOM C ALA A 2 5.2 0.0 0.0 80.0 C
ATOM O ALA A 2 5.7 1.0 0.0 80.0 O
ATOM N ALA A 3 6.2 0.0 0.0 80.0 N
ATOM CA ALA A 3 7.6 0.0 0.4 80.0 C
ATOM C ALA A 3 9.0 0.0 0.0 80.0 C
ATOM O ALA A 3 9.5 1.0 0.0 80.0 O
ATOM N ALA A 4 10.0 0.0 0.0 80.0 N
ATOM CA ALA A 4 11.4 0.3 0.0 80.0 C
ATOM C ALA A 4 12.8 0.0 0.0 80.0 C
ATOM O ALA A 4 13.3 1.0 0.0 80.0 O
ATOM CA ALA B 1 1.0e160 0.0 0.0 80.0 C
ATOM CA ALA B 2 -1.0e160 0.0 0.0 80.0 C
";
    let mut big_struct =
        parse_structure(big_cif, Some(StructureFormat::MmCif)).expect("1e160 coords parse");
    assert!(
        big_struct.bounding_radius.is_finite() && big_struct.bounding_radius >= 1.0e159,
        "expected finite ~1e160 bounding_radius, got {}",
        big_struct.bounding_radius
    );
    assign_dssp(&mut big_struct);

    for style in [
        ProteinRenderStyle::CartoonRibbon,
        ProteinRenderStyle::GoodsellSilhouette,
        ProteinRenderStyle::SurfaceDots,
    ] {
        let spec = ProteinSpec::new(big_cif).with_style(style);
        let proj = project_protein(&spec, 80.0, 80.0)
            .unwrap_or_else(|e| panic!("style {style:?} failed on 1e160 coords: {e}"));
        for sh in &proj.paths {
            assert!(!sh.svg_d.contains("NaN"), "emitted NaN in svg_d: {}", sh.svg_d);
            assert!(!sh.svg_d.contains("inf"), "emitted inf in svg_d: {}", sh.svg_d);
        }
    }

    // 2. NaN margin_fraction and NaN depth_fog must return Err(NonFinite), never MNaN NaN
    let fold = build_crambin_46_fold();
    let pdb = format_pdb_crambin(&fold, true);

    let mut nan_margin = ProteinSpec::new(pdb.clone());
    nan_margin.margin_fraction = f64::NAN;
    assert!(
        matches!(
            project_protein(&nan_margin, 80.0, 80.0),
            Err(ProteinError::NonFinite(_))
        ),
        "NaN margin_fraction must fail with ProteinError::NonFinite"
    );

    let nan_fog = ProteinSpec::new(pdb.clone()).with_depth_fog(f64::NAN);
    assert!(
        matches!(
            project_protein(&nan_fog, 80.0, 80.0),
            Err(ProteinError::NonFinite(_))
        ),
        "NaN depth_fog must fail with ProteinError::NonFinite"
    );

    // 3. zoom = 100.0 must clamp identically to zoom = 20.0 without HashMap explosion
    let spec_z100 = ProteinSpec::new(pdb.clone())
        .with_camera(CameraProjection::identity().with_zoom(100.0))
        .with_anchors(["A:17"]);
    let spec_z20 = ProteinSpec::new(pdb.clone())
        .with_camera(CameraProjection::identity().with_zoom(20.0))
        .with_anchors(["A:17"]);
    let proj_z100 = project_protein(&spec_z100, 80.0, 80.0).expect("zoom=100 clamped");
    let proj_z20 = project_protein(&spec_z20, 80.0, 80.0).expect("zoom=20");
    assert_eq!(proj_z100.paths.len(), proj_z20.paths.len());
    assert!((proj_z100.ports[0].x_mm - proj_z20.ports[0].x_mm).abs() < 1e-9);
    assert!((proj_z100.ports[0].y_mm - proj_z20.ports[0].y_mm).abs() < 1e-9);

    // 4. 1e200 quaternion must normalize cleanly via scaled norm (identical to identity)
    let spec_qbig = ProteinSpec::new(pdb.clone())
        .with_camera(CameraProjection {
            quat: [1.0e200, 0.0, 0.0, 0.0],
            zoom: 1.0,
            perspective: 0.0,
        })
        .with_anchors(["A:17"]);
    let spec_qid = ProteinSpec::new(pdb).with_anchors(["A:17"]);
    let proj_qbig = project_protein(&spec_qbig, 80.0, 80.0).expect("1e200 quat projection");
    let proj_qid = project_protein(&spec_qid, 80.0, 80.0).expect("identity quat projection");
    assert!((proj_qbig.ports[0].x_mm - proj_qid.ports[0].x_mm).abs() < 1e-9);
    assert!((proj_qbig.ports[0].y_mm - proj_qid.ports[0].y_mm).abs() < 1e-9);
}

#[test]
fn p0_3_header_ss_cap_and_fast_apply() {
    use super::parser::{HeaderSsSpan, MAX_HEADER_SS};

    // 1. Exceeding MAX_HEADER_SS must return LimitExceeded
    let mut pdb_overflow = String::with_capacity((MAX_HEADER_SS + 2) * 44);
    for _ in 0..=MAX_HEADER_SS {
        pdb_overflow.push_str("HELIX    1   1 ALA A    1  ALA A   10  1\n");
    }
    pdb_overflow.push_str(
        "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00 80.00           C  \n",
    );
    let err = parse_structure(&pdb_overflow, Some(StructureFormat::Pdb)).unwrap_err();
    assert_eq!(
        err,
        ProteinError::LimitExceeded {
            kind: "header_ss",
            limit: MAX_HEADER_SS,
        }
    );

    // 2. Overlapping spans: fast O((H+R) log R) apply_header_ss preserves AlphaHelix precedence
    let fold = build_crambin_46_fold();
    let pdb = format_pdb_crambin(&fold, false);
    let mut s = parse_structure(&pdb, Some(StructureFormat::Pdb)).unwrap();
    s.header_ss.clear();
    // 10,000 overlapping BetaStrand spans + 1 AlphaHelix span on 5..=10
    for _ in 0..10_000 {
        s.header_ss.push(HeaderSsSpan {
            chain_id: "A".into(),
            start_seq: 1,
            start_ins_code: None,
            end_seq: 46,
            end_ins_code: None,
            ss: SecondaryStructure::BetaStrand,
        });
    }
    s.header_ss.push(HeaderSsSpan {
        chain_id: "A".into(),
        start_seq: 5,
        start_ins_code: None,
        end_seq: 10,
        end_ins_code: None,
        ss: SecondaryStructure::AlphaHelix,
    });
    assert!(s.apply_header_ss());
    for res in &s.residues {
        if (5..=10).contains(&res.seq_num) {
            assert_eq!(res.ss, SecondaryStructure::AlphaHelix);
        } else {
            assert_eq!(res.ss, SecondaryStructure::BetaStrand);
        }
    }
}

// ---------------------------------------------------------------------------
// Protein Structure & Ribbon Projection Regression Tests
// ---------------------------------------------------------------------------

/// Compute transverse width of a quad shape (minimum of opposite edge pairs).
fn quad_ribbon_width_mm(sh: &ProteinVectorShape) -> Option<f64> {
    sh.fill.as_ref()?;
    let pts = bezpath_vertices(&sh.path);
    if pts.len() < 4 {
        return None;
    }
    let w0 = pts[0].distance(pts[1]);
    let w1 = pts[2].distance(pts[3]);
    Some(0.5 * (w0 + w1))
}

fn poly_is_convex_and_simple(pts: &[Point]) -> (bool, bool) {
    if pts.len() < 3 {
        return (true, false);
    }
    let n = pts.len();
    let mut area = 0.0;
    for i in 0..n {
        let a = pts[i];
        let b = pts[(i + 1) % n];
        area += a.x * b.y - b.x * a.y;
    }
    if area.abs() < 1e-8 {
        return (true, false);
    }
    let sgn = area.signum();
    let mut convex = true;
    for i in 0..n {
        let a = pts[(i + n - 1) % n];
        let b = pts[i];
        let c = pts[(i + 1) % n];
        let cr = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
        if cr * sgn < -1e-5 {
            convex = false;
            break;
        }
    }
    let mut transverse_cross = false;
    if n == 4 {
        let (a0, a1, b0, b1) = (pts[0], pts[1], pts[3], pts[2]);
        let r = (a1.x - a0.x, a1.y - a0.y);
        let s = (b1.x - b0.x, b1.y - b0.y);
        let denom = r.0 * s.1 - r.1 * s.0;
        if denom.abs() > 1e-12 {
            let qp = (b0.x - a0.x, b0.y - a0.y);
            let t = (qp.0 * s.1 - qp.1 * s.0) / denom;
            let u = (qp.0 * r.1 - qp.1 * r.0) / denom;
            if t > 1e-4 && t < 1.0 - 1e-4 && u > 1e-4 && u < 1.0 - 1e-4 {
                transverse_cross = true;
            }
        }
    }
    (convex, transverse_cross)
}

#[test]
fn fatal01_beta_strand_lies_flat_in_sheet_plane_not_edge_on() {
    // Build a planar antiparallel beta-sheet strictly in the XY plane (sheet normal = +Z,
    // strand along +X, carbonyl C=O alternating along +/-Y).
    let mut pdb = String::from("SHEET    1   A 1 VAL A   1  VAL A   8  0\n");
    let mut serial = 1usize;
    for i in 0..8 {
        let x = i as f64 * 3.35;
        let pleat_z = if i % 2 == 0 { 0.35 } else { -0.35 };
        let co_sign = if i % 2 == 0 { 1.0 } else { -1.0 };
        let n = [x - 1.15, -0.25 * co_sign, pleat_z];
        let ca = [x, 0.0, pleat_z];
        let c = [x + 1.15, 0.25 * co_sign, pleat_z];
        let o = [x + 1.15, 0.25 * co_sign + 1.23 * co_sign, pleat_z];
        for (aname, p, el) in [(" N  ", n, "N"), (" CA ", ca, "C"), (" C  ", c, "C"), (" O  ", o, "O")] {
            let _ = writeln!(
                pdb,
                "ATOM  {:5} {:4} VAL A{:4}    {:8.3}{:8.3}{:8.3}  1.00 90.00          {:>2}",
                serial, aname, i + 1, p[0], p[1], p[2], el
            );
            serial += 1;
        }
    }

    // Face-on camera (looking down +Z at the XY sheet plane)
    let spec_face = ProteinSpec::new(pdb.clone())
        .with_style(ProteinRenderStyle::CartoonRibbon)
        .with_camera(CameraProjection::identity());
    let proj_face = project_protein(&spec_face, 120.0, 120.0).unwrap();
    let face_widths: Vec<f64> = proj_face
        .paths
        .iter()
        .filter(|s| s.token == "protein.strand" && s.fill.is_some())
        .filter_map(quad_ribbon_width_mm)
        .collect();
    assert!(!face_widths.is_empty());
    let mean_face = face_widths.iter().sum::<f64>() / face_widths.len() as f64;

    // Edge-on camera (rotated 90 deg around X, looking into the sheet edge along +Y)
    let spec_edge = ProteinSpec::new(pdb)
        .with_style(ProteinRenderStyle::CartoonRibbon)
        .with_camera(CameraProjection::from_axis_angle([1.0, 0.0, 0.0], std::f64::consts::FRAC_PI_2));
    let proj_edge = project_protein(&spec_edge, 120.0, 120.0).unwrap();
    let edge_widths: Vec<f64> = proj_edge
        .paths
        .iter()
        .filter(|s| s.token == "protein.strand" && s.fill.is_some())
        .filter_map(quad_ribbon_width_mm)
        .collect();
    assert!(!edge_widths.is_empty());
    let mean_edge = edge_widths.iter().sum::<f64>() / edge_widths.len() as f64;

    assert!(
        mean_face > 2.5 * mean_edge,
        "beta-strand MUST be wide face-on and thin edge-on (mean_face={mean_face:.3} mm, mean_edge={mean_edge:.3} mm)"
    );
    // Edge-on min width must never pinch to zero (FATAL-03 pinch guard)
    let min_edge = edge_widths.iter().copied().fold(f64::INFINITY, f64::min);
    assert!(
        min_edge > 0.15 * mean_face,
        "edge-on beta-strand pinched too thin: min_edge={min_edge:.4} vs mean_face={mean_face:.4}"
    );
}

#[test]
fn fatal02_alpha_helix_front_back_shading_and_no_radial_flip() {
    // Ideal 20-residue right-handed alpha-helix oriented strictly along +Y using the
    // true cylinder centerline (4-residue mean at both ends cancels radial phase offset).
    let raw = build_nerf_chain(&[(-57.0, -47.0); 20]);
    let mean4 = |start: usize| -> [f64; 3] {
        let mut m = [0.0; 3];
        for r in &raw[start..start + 4] {
            for c in 0..3 {
                m[c] += r.1[c] * 0.25;
            }
        }
        m
    };
    let c_start = mean4(0);
    let c_end = mean4(16);
    let axis = v3_normalize(v3_sub(c_end, c_start)).unwrap();
    let x_u = v3_normalize(v3_cross([0.0, 0.0, 1.0], axis)).unwrap_or([1.0, 0.0, 0.0]);
    let z_u = v3_cross(x_u, axis);
    let origin = c_start;
    let map = |p: [f64; 3]| -> [f64; 3] {
        let rel = v3_sub(p, origin);
        [v3_dot(rel, x_u), v3_dot(rel, axis), v3_dot(rel, z_u)]
    };
    let built: Vec<BuiltResidue> = raw
        .iter()
        .enumerate()
        .map(|(i, &(n, ca, c, o, cb))| BuiltResidue {
            res_name: "ALA",
            seq_num: (i + 1) as i32,
            n: map(n),
            ca: map(ca),
            c: map(c),
            o: map(o),
            cb: Some(map(cb)),
            bfactor: 95.0,
        })
        .collect();

    let cif = format_mmcif(&[("A", &built)], false);
    let spec = ProteinSpec::new(cif)
        .with_style(ProteinRenderStyle::CartoonRibbon)
        .with_camera(CameraProjection::identity());
    let proj = project_protein(&spec, 120.0, 120.0).unwrap();

    // Every front-turn fill quad (z_depth > +0.8 Å) should be protein.helix.front,
    // and every back-turn fill quad (z_depth < -0.8 Å) should be protein.helix.back.
    let mut front_ok = 0usize;
    let mut front_tot = 0usize;
    let mut back_ok = 0usize;
    let mut back_tot = 0usize;
    let mut bad_front = Vec::new();
    let mut bad_back = Vec::new();
    for sh in &proj.paths {
        if sh.fill.is_none() {
            continue;
        }
        if sh.token == "protein.helix.front" || sh.token == "protein.helix.back" {
            if sh.z_depth > 0.8 {
                front_tot += 1;
                if sh.token == "protein.helix.front" {
                    front_ok += 1;
                } else {
                    bad_front.push((sh.residue_seq, sh.z_depth));
                }
            } else if sh.z_depth < -0.8 {
                back_tot += 1;
                if sh.token == "protein.helix.back" {
                    back_ok += 1;
                } else {
                    bad_back.push((sh.residue_seq, sh.z_depth));
                }
            }
        }
    }
    assert!(front_tot >= 15 && back_tot >= 15, "expected ample front ({front_tot}) and back ({back_tot}) helix quads");
    assert_eq!(
        front_ok, front_tot,
        "alpha-helix front turns mislabeled: {front_ok}/{front_tot}, bad={bad_front:?}"
    );
    assert_eq!(
        back_ok, back_tot,
        "alpha-helix back turns mislabeled: {back_ok}/{back_tot}, bad={bad_back:?}"
    );
}

#[test]
fn fatal03_no_railroad_tie_cross_seams_or_concave_quads() {
    let fold = build_crambin_46_fold();
    let pdb = format_pdb_crambin(&fold, true);
    let spec = ProteinSpec::new(pdb)
        .with_style(ProteinRenderStyle::CartoonRibbon)
        .with_camera(CameraProjection::from_euler_xyz(0.5, 0.9, 0.3));
    let proj = project_protein(&spec, 120.0, 90.0).unwrap();

    let mut fill_count = 0usize;
    let mut edge_count = 0usize;
    let mut concave = 0usize;
    let mut trans_cross = 0usize;

    for sh in &proj.paths {
        if sh.fill.is_some() {
            fill_count += 1;
            assert!(
                sh.stroke.is_none(),
                "ribbon fill shape must have stroke=None to prevent railroad-tie cross-seams"
            );
            let pts = bezpath_vertices(&sh.path);
            let (is_conv, has_tcross) = poly_is_convex_and_simple(&pts);
            if !is_conv {
                concave += 1;
            }
            if has_tcross {
                trans_cross += 1;
            }
        } else {
            edge_count += 1;
            assert!(sh.stroke.is_some());
            assert_eq!(
                bezpath_vertices(&sh.path).len(),
                2,
                "silhouette stroke must be a 2-point outer edge segment"
            );
        }
    }
    assert!(fill_count > 100 && edge_count > 100);
    assert_eq!(concave, 0, "detected {concave} concave ribbon polygons");
    assert_eq!(trans_cross, 0, "detected {trans_cross} transverse-crossing quads");
}

#[test]
fn fatal04_hetatm_mse_preserves_helix_continuity_and_anchors() {
    let raw = build_nerf_chain(&[(-57.0, -47.0); 12]);
    let mut pdb = String::new();
    let mut serial = 1usize;
    for (i, &(n, ca, c, o, cb)) in raw.iter().enumerate() {
        let seq = (i + 1) as i32;
        let is_mse = seq == 6;
        let rec = if is_mse { "HETATM" } else { "ATOM  " };
        let rname = if is_mse { "MSE" } else { "ALA" };
        for (aname, p, el) in [
            (" N  ", n, "N"),
            (" CA ", ca, "C"),
            (" C  ", c, "C"),
            (" O  ", o, "O"),
            (" CB ", cb, "C"),
        ] {
            let _ = writeln!(
                pdb,
                "{rec}{:5} {:4} {:3} A{:4}    {:8.3}{:8.3}{:8.3}  1.00 92.00          {:>2}",
                serial, aname, rname, seq, p[0], p[1], p[2], el
            );
            serial += 1;
        }
    }

    let s = parse_structure(&pdb, Some(StructureFormat::Pdb)).unwrap();
    assert_eq!(s.residues.len(), 12, "HETATM MSE must be promoted inline");
    assert!(s.residues[5].is_modified);
    assert_eq!(s.residues[5].res_name.as_str(), "MSE");

    let spec = ProteinSpec::new(pdb).with_anchors(["A:6", "A:MSE6"]);
    let proj = project_protein(&spec, 100.0, 100.0).unwrap();
    assert!(
        proj.stats.helix_residues >= 8,
        "HETATM MSE must not shatter DSSP alpha-helix (got {} helix residues)",
        proj.stats.helix_residues
    );
    assert_eq!(proj.ports.len(), 2, "both A:6 and A:MSE6 anchors must resolve");
    assert_eq!(proj.ports[0].id, "A:MSE6");
}

#[test]
fn fatal05_fatal06_mmcif_helix_class_quoted_tokenizer_missing_auth_and_multiblock() {
    // 1. Quoted string starting with '_' right before loop_ _atom_site must NOT swallow loop_!
    // 2. auth_atom_id = ? and auth_comp_id = ? must fall back to label_atom_id/label_comp_id!
    // 3. _struct_conf.pdbx_PDB_helix_class = 5 -> Helix310, 3 -> PiHelix, 1 -> AlphaHelix!
    // 4. Second data_ block must NOT merge into first entry!
    let cif = "\
data_entry1
loop_
_citation.id
_citation.title
primary '_broken_tag_value'
loop_
_struct_conf.conf_type_id
_struct_conf.pdbx_PDB_helix_class
_struct_conf.beg_auth_asym_id
_struct_conf.beg_auth_seq_id
_struct_conf.end_auth_seq_id
HELX_P 5 A 1 3
HELX_P 3 A 4 6
loop_
_atom_site.group_PDB
_atom_site.label_atom_id
_atom_site.auth_atom_id
_atom_site.label_comp_id
_atom_site.auth_comp_id
_atom_site.label_asym_id
_atom_site.auth_asym_id
_atom_site.label_seq_id
_atom_site.auth_seq_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
_atom_site.type_symbol
ATOM CA ? ALA ? A A 1 1 0.0 0.0 0.0 C
ATOM CA ? ALA ? A A 2 2 3.8 0.0 0.0 C
ATOM CA ? ALA ? A A 3 3 7.6 0.0 0.0 C
ATOM CA ? ALA ? A A 4 4 11.4 0.0 0.0 C
ATOM CA ? ALA ? A A 5 5 15.2 0.0 0.0 C
ATOM CA ? ALA ? A A 6 6 19.0 0.0 0.0 C
data_entry2
loop_
_atom_site.group_PDB
_atom_site.label_atom_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_seq_id
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
_atom_site.type_symbol
ATOM CA GLY B 1 50.0 0.0 0.0 C
";
    let mut s = parse_structure(cif, Some(StructureFormat::MmCif)).unwrap();
    assert_eq!(s.chains.len(), 1, "second data_ block must not merge");
    assert_eq!(s.residues.len(), 6);
    assert_eq!(s.residues[0].res_name.as_str(), "ALA");
    assert!(s.residues[0].ca.is_some());
    assert!(s.apply_header_ss());
    assert_eq!(s.residues[0].ss, SecondaryStructure::Helix310);
    assert_eq!(s.residues[2].ss, SecondaryStructure::Helix310);
    assert_eq!(s.residues[3].ss, SecondaryStructure::PiHelix);
    assert_eq!(s.residues[5].ss, SecondaryStructure::PiHelix);
}

#[test]
fn major04_major05_icodes_altloc_occupancy_and_blank_chain_ter() {
    // 1. Insertion codes in HELIX & anchor resolution + digit-prefixed residue name 5MC-1
    let pdb_ic = "\
HELIX    1  H1 ALA A   99  ALA A  100  1                                   2
ATOM      1  CA  ALA A  99       0.000   0.000   0.000  1.00 80.00           C
ATOM      2  CA  GLY A 100A      3.800   0.000   0.000  1.00 80.00           C
ATOM      3  CA  ALA A 100       7.600   0.000   0.000  1.00 80.00           C
ATOM      4  CA  VAL A 100B     11.400   0.000   0.000  1.00 80.00           C
ATOM      5  CA  5MC A  -1      15.200   0.000   0.000  1.00 80.00           C
";
    let mut s = parse_structure(pdb_ic, Some(StructureFormat::Pdb)).unwrap();
    assert!(s.apply_header_ss());
    assert_eq!(s.residues[0].ss, SecondaryStructure::AlphaHelix); // 99
    assert_eq!(s.residues[1].ss, SecondaryStructure::Coil); // 100A must NOT inherit 99..100
    assert_eq!(s.residues[2].ss, SecondaryStructure::AlphaHelix); // 100
    assert_eq!(s.residues[3].ss, SecondaryStructure::Coil); // 100B must NOT inherit

    let proj = project_protein(
        &ProteinSpec::new(pdb_ic).with_anchors(["A:100", "A:100a", "A:5MC-1"]),
        100.0,
        100.0,
    )
    .unwrap();
    assert_eq!(proj.ports.len(), 3);
    assert_eq!(proj.ports[0].id, "A:ALA100");
    assert_eq!(proj.ports[1].id, "A:GLY100A");
    assert_eq!(proj.ports[2].id, "A:5MC-1");

    // 2. AltLoc occupancy: B (0.80) beats A (0.20), B-only SER 2 kept, HETATM altLocs deduped
    let pdb_alt = "\
ATOM      1  CA AALA A   1       1.000   0.000   0.000  0.20 80.00           C
ATOM      2  CA BALA A   1       2.000   0.000   0.000  0.80 80.00           C
ATOM      3  CA BSER A   2       5.800   0.000   0.000  1.00 80.00           C
HETATM    4  O  ALIG A 101      10.000   0.000   0.000  0.30 50.00           O
HETATM    5  O  BLIG A 101      11.000   0.000   0.000  0.70 50.00           O
";
    let s_alt = parse_structure(pdb_alt, Some(StructureFormat::Pdb)).unwrap();
    assert_eq!(s_alt.residues.len(), 2, "B-only SER 2 must be preserved");
    assert_eq!(s_alt.atoms.len(), 3, "both ATOM and HETATM altLocs must deduplicate");
    // Residue 1 CA (x=2.0) vs Residue 2 CA (x=5.8) -> dx = 3.8 (if A at x=1.0 won, dx would be 4.8)
    let dx = (s_alt.residues[1].ca.unwrap()[0] - s_alt.residues[0].ca.unwrap()[0]).abs();
    assert!((dx - 3.8).abs() < 1e-6, "higher-occupancy B (0.80) must win over A (0.20), dx={dx}");

    // 3. Blank-chain TER separates distinct chains cleanly
    let pdb_ter = "\
ATOM      1  N   ALA     1       0.000   0.000   0.000  1.00 80.00           N
ATOM      2  CA  ALA     1       1.450   0.000   0.000  1.00 80.00           C
TER
ATOM      3  CA  GLY     1      50.000   0.000   0.000  1.00 80.00           C
ATOM      4  C   GLY     1      51.500   0.000   0.000  1.00 80.00           C
";
    let s_ter = parse_structure(pdb_ter, Some(StructureFormat::Pdb)).unwrap();
    assert_eq!(s_ter.chains.len(), 2, "blank-chain TER must split into 2 chains");
    assert_eq!(s_ter.residues.len(), 2);
    assert!(s_ter.residues[0].c.is_none(), "no chimeric C from chain 2");
}

#[test]
fn major02_dssp_preserves_terminal_and_break_adjacent_antiparallel_bridge() {
    // 5+5 antiparallel sheet with A:5 removed (simulating missing loop right after A:4)
    let b1 = build_nerf_chain(&[(-139.0, 135.0); 5]);
    let u = v3_normalize(v3_sub(b1[4].1, b1[0].1)).unwrap();
    let co1 = v3_sub(b1[1].3, b1[1].2);
    let v = v3_normalize(v3_sub(co1, v3_scale(u, v3_dot(co1, u)))).unwrap();
    let w = v3_cross(u, v);
    let pivot = b1[2].1;
    let rot_180_w = |p: [f64; 3]| -> [f64; 3] {
        let rel = v3_sub(p, pivot);
        v3_add(
            pivot,
            v3_add(
                v3_scale(u, -v3_dot(rel, u)),
                v3_add(v3_scale(v, -v3_dot(rel, v)), v3_scale(w, v3_dot(rel, w))),
            ),
        )
    };
    let shift_v = v3_scale(v, 4.75);
    let b2: Vec<_> = b1
        .iter()
        .map(|r| {
            (
                v3_add(rot_180_w(r.0), shift_v),
                v3_add(rot_180_w(r.1), shift_v),
                v3_add(rot_180_w(r.2), shift_v),
                v3_add(rot_180_w(r.3), shift_v),
                v3_add(rot_180_w(r.4), shift_v),
            )
        })
        .collect();

    let to_built = |slice: &[BackboneTuple]| -> Vec<BuiltResidue> {
        slice
            .iter()
            .enumerate()
            .map(|(i, &(n, ca, c, o, cb))| BuiltResidue {
                res_name: "VAL",
                seq_num: (i + 1) as i32,
                n,
                ca,
                c,
                o,
                cb: Some(cb),
                bfactor: 90.0,
            })
            .collect()
    };
    // Truncate chain A to 4 residues (removing A:5) while keeping all 5 of chain B
    let ba = to_built(&b1[..4]);
    let bb = to_built(&b2);
    let cif = format_mmcif(&[("A", &ba), ("B", &bb)], false);
    let mut s = parse_structure(&cif, Some(StructureFormat::MmCif)).unwrap();
    assign_dssp(&mut s);

    // Terminal residue A:4 (index 3) and partner B:2 (index 5) must stay BetaStrand!
    assert_eq!(
        s.residues[3].ss,
        SecondaryStructure::BetaStrand,
        "terminal antiparallel bridge residue A:4 must remain BetaStrand"
    );
    assert_eq!(
        s.residues[5].ss,
        SecondaryStructure::BetaStrand,
        "partner antiparallel bridge residue B:2 must remain BetaStrand"
    );
}

#[test]
fn real_rcsb_1crn_4oo8_6vxx_structural_biology_invariants() {
    use std::path::PathBuf;

    let Some(ext_dir) = std::env::var_os("FIGSMITH_EXTERNAL_PDB_DIR").map(PathBuf::from) else {
        return;
    };
    if !ext_dir.exists() {
        return;
    }

    // ---- 1. 1CRN: zero concave/transverse quads, beta-strand anchor pin alignment, SurfaceDots occlusion ----
    let crn_pdb_path = ext_dir.join("1CRN.pdb");
    if crn_pdb_path.exists() {
        let crn_pdb = std::fs::read_to_string(&crn_pdb_path).unwrap();
        let spec = ProteinSpec::new(crn_pdb.clone())
            .with_style(ProteinRenderStyle::CartoonRibbon)
            .with_anchors(["A:THR2", "A:CYS3", "A:ILE34"]);
        let proj = project_protein(&spec, 80.0, 80.0).unwrap();

        let mut concave = 0usize;
        let mut trans_cross = 0usize;
        for sh in &proj.paths {
            if sh.fill.is_some() {
                assert!(sh.stroke.is_none(), "1CRN ribbon fill must not stroke cross-seams");
                let (c, t) = poly_is_convex_and_simple(&bezpath_vertices(&sh.path));
                if !c {
                    concave += 1;
                }
                if t {
                    trans_cross += 1;
                }
            }
        }
        assert_eq!(concave, 0, "1CRN must have 0 concave ribbon polygons");
        assert_eq!(trans_cross, 0, "1CRN must have 0 transverse-crossing quads");

        // Beta-strand anchor pins must sit flush on the rendered strand ribbon (not 1.3-1.6 mm off!)
        for port in &proj.ports {
            let p = Point::new(port.x_mm, port.y_mm);
            let mut min_dist = f64::INFINITY;
            for sh in &proj.paths {
                if sh.fill.is_some() && sh.residue_seq == Some(port.residue_seq) {
                    let verts = bezpath_vertices(&sh.path);
                    let cx = verts.iter().map(|v| v.x).sum::<f64>() / verts.len() as f64;
                    let cy = verts.iter().map(|v| v.y).sum::<f64>() / verts.len() as f64;
                    min_dist = min_dist.min(p.distance(Point::new(cx, cy)));
                }
            }
            assert!(
                min_dist < 1.2,
                "1CRN beta-strand pin {} floated {min_dist:.3} mm off ribbon",
                port.id
            );
        }

        // SurfaceDots must compute real occlusion (matching Goodsell on buried/back anchors)
        let test_anchors = ["A:1", "A:7", "A:14", "A:20", "A:28", "A:34", "A:42"];
        let sd = project_protein(
            &ProteinSpec::new(crn_pdb.clone())
                .with_style(ProteinRenderStyle::SurfaceDots)
                .with_anchors(test_anchors),
            80.0,
            80.0,
        )
        .unwrap();
        let occ_count = sd.ports.iter().filter(|p| p.occluded).count();
        assert!(
            occ_count >= 2,
            "1CRN SurfaceDots must detect occluded interior/rear anchors (got {occ_count}/7)"
        );
    }

    // ---- 2. 4OO8: nucleic acid chains render, PDB==mmCIF 3_10 parity, DSSP 0 invalid 3_10 stubs, Goodsell culling ----
    let oo8_pdb_path = ext_dir.join("4OO8.pdb");
    let oo8_cif_path = ext_dir.join("4OO8.cif");
    if oo8_pdb_path.exists() && oo8_cif_path.exists() {
        let oo8_pdb = std::fs::read_to_string(&oo8_pdb_path).unwrap();
        let oo8_cif = std::fs::read_to_string(&oo8_cif_path).unwrap();

        let mut sp = parse_structure(&oo8_pdb, Some(StructureFormat::Pdb)).unwrap();
        let mut sc = parse_structure(&oo8_cif, Some(StructureFormat::MmCif)).unwrap();
        assert!(sp.apply_header_ss());
        assert!(sc.apply_header_ss());

        let na_count = sp
            .residues
            .iter()
            .filter(|r| r.polymer_kind == PolymerKind::NucleicAcid)
            .count();
        assert_eq!(na_count, 238, "4OO8 must classify all 238 sgRNA/DNA nucleotides");

        let p_310 = sp
            .residues
            .iter()
            .filter(|r| r.ss == SecondaryStructure::Helix310)
            .count();
        let c_310 = sc
            .residues
            .iter()
            .filter(|r| r.ss == SecondaryStructure::Helix310)
            .count();
        assert_eq!(p_310, 75);
        assert_eq!(c_310, 75, "4OO8 mmCIF must match PDB 3_10 helix count (75)");

        // Nucleic-acid ribbons & anchors for chains B, C, E, F
        let proj = project_protein(
            &ProteinSpec::new(oo8_pdb.clone())
                .with_style(ProteinRenderStyle::CartoonRibbon)
                .with_anchors(["A:ARG1335", "B:10", "C:5"]),
            160.0,
            120.0,
        )
        .unwrap();
        assert_eq!(proj.ports.len(), 3, "4OO8 protein + sgRNA + DNA anchors must all resolve");
        let na_chains_rendered: HashSet<&str> = proj
            .paths
            .iter()
            .filter(|s| s.token == "protein.nucleic.ribbon" && s.fill.is_some())
            .filter_map(|s| s.chain_id.as_deref())
            .collect();
        for ch in ["B", "C", "E", "F"] {
            assert!(
                na_chains_rendered.contains(ch),
                "4OO8 nucleic acid chain {ch} must render (got {na_chains_rendered:?})"
            );
        }

        // DSSP on 4OO8: zero biologically invalid < 3-residue Helix310 stubs
        assign_dssp(&mut sp);
        let mut run = 0usize;
        let mut prev_ch = usize::MAX;
        for r in &sp.residues {
            if r.ss == SecondaryStructure::Helix310 && r.chain_idx == prev_ch {
                run += 1;
            } else {
                assert!(run == 0 || run >= 3, "4OO8 DSSP produced invalid {run}-res 3_10 stub");
                run = usize::from(r.ss == SecondaryStructure::Helix310);
                prev_ch = r.chain_idx;
            }
        }
        assert!(run == 0 || run >= 3);

        // Goodsell buried-disk culling cuts > 60% of dead buried disks on 4OO8
        let gs = project_protein(
            &ProteinSpec::new(oo8_pdb).with_style(ProteinRenderStyle::GoodsellSilhouette),
            160.0,
            120.0,
        )
        .unwrap();
        let disk_count = gs
            .paths
            .iter()
            .filter(|s| s.token == "protein.goodsell.disk")
            .count();
        assert!(
            disk_count < 9_500,
            "4OO8 Goodsell buried-disk culling should cut emitted disks sharply (got {disk_count})"
        );
    }

    // ---- 3. 6VXX: PDB==mmCIF 3_10 parity, missing RBM loop break (444->447), wide beta-bulge DSSP ----
    let vxx_pdb_path = ext_dir.join("6VXX.pdb");
    let vxx_cif_path = ext_dir.join("6VXX.cif");
    if vxx_pdb_path.exists() && vxx_cif_path.exists() {
        let vxx_pdb = std::fs::read_to_string(&vxx_pdb_path).unwrap();
        let vxx_cif = std::fs::read_to_string(&vxx_cif_path).unwrap();

        let mut sp = parse_structure(&vxx_pdb, Some(StructureFormat::Pdb)).unwrap();
        let mut sc = parse_structure(&vxx_cif, Some(StructureFormat::MmCif)).unwrap();
        assert!(sp.apply_header_ss());
        assert!(sc.apply_header_ss());

        let p_310 = sp
            .residues
            .iter()
            .filter(|r| r.ss == SecondaryStructure::Helix310)
            .count();
        let c_310 = sc
            .residues
            .iter()
            .filter(|r| r.ss == SecondaryStructure::Helix310)
            .count();
        assert_eq!(p_310, 66);
        assert_eq!(c_310, 66, "6VXX mmCIF must match PDB 3_10 helix count (66)");

        // DSSP wide beta-bulge recovery: must match header beta-strands closely (>= 960/966)
        let header_strands = sp
            .residues
            .iter()
            .filter(|r| r.ss == SecondaryStructure::BetaStrand)
            .count();
        assign_dssp(&mut sp);
        let dssp_strands = sp
            .residues
            .iter()
            .filter(|r| r.ss == SecondaryStructure::BetaStrand)
            .count();
        assert!(
            dssp_strands >= header_strands.saturating_sub(10),
            "6VXX DSSP wide beta-bulges should recover >= {} strands (got {dssp_strands}/{header_strands})",
            header_strands.saturating_sub(10)
        );

        // Missing RBM loop break (LYS444 -> GLY447 has C-N = 4.11 Å): verify no quad spans 444->447!
        let proj = project_protein(
            &ProteinSpec::new(vxx_pdb).with_style(ProteinRenderStyle::CartoonRibbon),
            160.0,
            160.0,
        )
        .unwrap();
        // Check chain A: end-cap must exist on residue 444 (segment broke before 447)
        let cap_on_444 = proj
            .paths
            .iter()
            .any(|s| s.fill.is_none() && s.chain_id.as_deref() == Some("A") && s.residue_seq == Some(444));
        assert!(cap_on_444, "6VXX chain A must break cleanly at LYS444 before missing VAL445-GLY446 loop");
    }
}
