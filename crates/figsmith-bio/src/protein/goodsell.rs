//! David Goodsell molecular-illustration engine.
//!
//! Renders space-filling atomic Van der Waals spheres as 2D vector disks with:
//! * front-to-back analytical visibility & complete-occlusion culling,
//! * back-to-front painter's depth emission,
//! * exact analytical circle-circle disk-occlusion contour arcs (separating bold
//!   editorial ink silhouettes / depth cliffs from subtle internal atomic creases),
//! * soft Oklab depth fogging toward the canvas (zero raster blurs!).

use std::collections::HashMap;
use std::f64::consts::{FRAC_PI_2, TAU};

use kurbo::{BezPath, Point};

use crate::color::{Oklab, Rgb};
use crate::svg_emit::PathData;

use super::parser::{Element, Structure};
use super::ribbon::{
    apply_depth_fog, circle_bezpath, compute_anchor_ports_simple, plddt_color_and_band,
    residue_base_color, ProjectionOutput, ViewportProjector, INK_DARK_RGB,
};
use super::{ProteinColorMode, ProteinError, ProteinSpec, ProteinVectorShape};

/// Depth jump threshold (Angstroms) separating a foreground overhang silhouette
/// from a closely neighboring same-surface atomic crease.
const DEPTH_CLIFF_ANGSTROM: f64 = 3.2;

#[derive(Debug, Clone)]
struct ProjectedDisk {
    center: Point,
    radius_mm: f64,
    z_cam: f64,
    /// Front-surface depth `z_cam + vdw_radius` for accurate small-vs-large sphere ordering.
    z_front: f64,
    base_color: Rgb,
    chain_id: Option<String>,
    residue_seq: Option<i32>,
    residue_idx: u32,
}

/// Subtract angular interval `(lo, hi)` (which may wrap outside `[0, TAU)`) from a sorted
/// list of disjoint visible angular intervals inside `[0, TAU)`.
fn subtract_arc(intervals: &mut Vec<(f64, f64)>, start: f64, end: f64) {
    if intervals.is_empty() || end <= start {
        return;
    }
    if end - start >= TAU - 1e-9 {
        intervals.clear();
        return;
    }
    let a = start.rem_euclid(TAU);
    let b = end.rem_euclid(TAU);
    if a < b {
        subtract_simple(intervals, a, b);
    } else {
        subtract_simple(intervals, a, TAU);
        subtract_simple(intervals, 0.0, b);
    }
}

fn subtract_simple(intervals: &mut Vec<(f64, f64)>, cut_lo: f64, cut_hi: f64) {
    if cut_hi <= cut_lo + 1e-9 {
        return;
    }
    let mut out = Vec::with_capacity(intervals.len() + 1);
    for &(lo, hi) in intervals.iter() {
        if hi <= cut_lo || lo >= cut_hi {
            out.push((lo, hi));
        } else {
            if lo < cut_lo - 1e-6 {
                out.push((lo, cut_lo));
            }
            if hi > cut_hi + 1e-6 {
                out.push((cut_hi, hi));
            }
        }
    }
    *intervals = out;
}

/// Complement of `sub` inside `parent` (both sorted disjoint intervals in `[0, TAU)`).
fn subtract_interval_list(parent: &[(f64, f64)], sub: &[(f64, f64)]) -> Vec<(f64, f64)> {
    let mut res = parent.to_vec();
    for &(lo, hi) in sub {
        subtract_simple(&mut res, lo, hi);
    }
    res
}

/// Append a circular arc from angle `a0` to `a1` (`a1 > a0`) onto `path` using exact
/// cubic Bezier segments of span <= pi/2.
fn append_arc_bezpath(path: &mut BezPath, c: Point, r: f64, a0: f64, a1: f64) {
    let total = a1 - a0;
    if total <= 1e-4 {
        return;
    }
    let n_segs = (total / FRAC_PI_2).ceil().max(1.0) as usize;
    let step = total / n_segs as f64;
    let kappa = (4.0 / 3.0) * (0.25 * step).tan();

    let p_start = Point::new(c.x + r * a0.cos(), c.y + r * a0.sin());
    path.move_to(p_start);

    for s in 0..n_segs {
        let t0 = a0 + s as f64 * step;
        let t1 = t0 + step;
        let (s0, c0) = t0.sin_cos();
        let (s1, c1) = t1.sin_cos();

        let p1 = Point::new(c.x + r * (c0 - kappa * s0), c.y + r * (s0 + kappa * c0));
        let p2 = Point::new(c.x + r * (c1 + kappa * s1), c.y + r * (s1 - kappa * c1));
        let p3 = Point::new(c.x + r * c1, c.y + r * s1);
        path.curve_to(p1, p2, p3);
    }
}

/// Goodsell pastel tinting by element (subtle lightening of base residue/chain color
/// for carbon vs slightly darker/warmer accent for N/O/S, authentic to *Illustrate*).
fn goodsell_atom_color(
    structure: &Structure,
    atom_idx: usize,
    mode: ProteinColorMode,
    cvd_safe: bool,
) -> (Rgb, Option<String>, Option<i32>) {
    let atom = &structure.atoms[atom_idx];
    let (base, chain_id, residue_seq) =
        if !atom.is_hetatm && (atom.residue_idx as usize) < structure.residues.len() {
            let res = &structure.residues[atom.residue_idx as usize];
            (
                residue_base_color(res, mode, cvd_safe),
                Some(res.chain_id.clone()),
                Some(res.seq_num),
            )
        } else {
            let ligand_col = match mode {
                ProteinColorMode::Monochrome => Rgb::new(0x5E, 0x71, 0x84),
                ProteinColorMode::AlphaFoldPlddt => plddt_color_and_band(atom.b_factor).0,
                _ => match atom.element {
                    Element::O => Rgb::new(0xE0, 0x7A, 0x6A),
                    Element::N => Rgb::new(0x6D, 0x9C, 0xD1),
                    Element::P | Element::S => Rgb::new(0xE6, 0xB8, 0x5C),
                    Element::Metal => Rgb::new(0x9A, 0x8C, 0xC4),
                    _ => Rgb::new(0xD9, 0xB2, 0x6F),
                },
            };
            (ligand_col, None, None)
        };

    // Preserve exact official AlphaFold pLDDT colors when depth_fog == 0 / AlphaFoldPlddt mode
    if mode == ProteinColorMode::AlphaFoldPlddt {
        return (base, chain_id, residue_seq);
    }

    // Subtle Goodsell heteroatom lightness shift in Oklab (carbons slightly lighter, N/O slightly richer)
    let dl = match atom.element {
        Element::C => 0.06,
        Element::O => -0.05,
        Element::N => -0.03,
        Element::S | Element::P => 0.02,
        _ => 0.0,
    };
    (base.shade(dl), chain_id, residue_seq)
}

/// Project a protein in David Goodsell molecular-illustration silhouette style.
pub(crate) fn project_goodsell(
    structure: &Structure,
    spec: &ProteinSpec,
    viewport_w_mm: f64,
    viewport_h_mm: f64,
) -> Result<ProjectionOutput, ProteinError> {
    let proj = ViewportProjector::new(
        &spec.camera,
        structure.bounding_radius,
        2.3,
        viewport_w_mm,
        viewport_h_mm,
        spec.margin_fraction,
    )?;

    let has_heavy = structure
        .atoms
        .iter()
        .any(|a| (spec.include_hetatm || !a.is_hetatm) && a.element != Element::H);

    let mut disks: Vec<ProjectedDisk> = Vec::with_capacity(structure.atoms.len());
    for (aidx, atom) in structure.atoms.iter().enumerate() {
        if !spec.include_hetatm && atom.is_hetatm {
            continue;
        }
        if has_heavy && atom.element == Element::H {
            continue;
        }
        let (center, z_cam, pf) = proj.project(atom.pos);
        let radius_mm = (atom.vdw_radius * proj.scale_mm * pf).max(0.15);
        let z_front = z_cam + atom.vdw_radius;
        if !(center.x.is_finite()
            && center.y.is_finite()
            && radius_mm.is_finite()
            && z_cam.is_finite()
            && z_front.is_finite()
            && center.x.abs() <= 1e7
            && center.y.abs() <= 1e7)
        {
            continue;
        }
        if center.x + radius_mm < -2.0
            || center.x - radius_mm > viewport_w_mm + 2.0
            || center.y + radius_mm < -2.0
            || center.y - radius_mm > viewport_h_mm + 2.0
        {
            continue;
        }
        let (base_color, chain_id, residue_seq) =
            goodsell_atom_color(structure, aidx, spec.color_mode, spec.cvd_safe);

        disks.push(ProjectedDisk {
            center,
            radius_mm,
            z_cam,
            z_front,
            base_color,
            chain_id,
            residue_seq,
            residue_idx: atom.residue_idx,
        });
    }

    if disks.is_empty() {
        return Err(ProteinError::NoAtoms);
    }

    // Sort front-to-back by sphere front surface `z_front = z_cam + vdw_radius`
    // for exact analytical visibility & occlusion without small-over-large radius artifacts.
    disks.sort_by(|a, b| {
        b.z_front
            .total_cmp(&a.z_front)
            .then_with(|| a.center.x.total_cmp(&b.center.x))
            .then_with(|| a.center.y.total_cmp(&b.center.y))
    });

    let z_max = disks.first().map(|d| d.z_front).unwrap_or(0.0);
    let z_min = disks.last().map(|d| d.z_front).unwrap_or(0.0);
    let z_span = (z_max - z_min).max(1e-3);

    let max_r = disks
        .iter()
        .map(|d| d.radius_mm)
        .fold(0.5f64, f64::max);
    let cell_size = (2.0 * max_r).max(0.5);
    let clamp_grid_idx = |v: f64| -> i32 {
        v.floor()
            .clamp((i32::MIN + 2) as f64, (i32::MAX - 2) as f64) as i32
    };

    // Build 2D spatial grid over all disks (indexed in front-to-back order)
    let mut grid: HashMap<(i32, i32), Vec<usize>> = HashMap::with_capacity(disks.len() * 2);
    for (idx, d) in disks.iter().enumerate() {
        let gx0 = clamp_grid_idx((d.center.x - d.radius_mm) / cell_size);
        let gy0 = clamp_grid_idx((d.center.y - d.radius_mm) / cell_size);
        let gx1 = clamp_grid_idx((d.center.x + d.radius_mm) / cell_size).min(gx0.saturating_add(8));
        let gy1 = clamp_grid_idx((d.center.y + d.radius_mm) / cell_size).min(gy0.saturating_add(8));
        for gx in gx0..=gx1 {
            for gy in gy0..=gy1 {
                grid.entry((gx, gy)).or_default().push(idx);
            }
        }
    }

    if let Some(f) = spec.depth_fog {
        if !f.is_finite() {
            return Err(ProteinError::NonFinite("depth_fog".into()));
        }
    }
    let fog_strength = spec.depth_fog.unwrap_or(0.34).clamp(0.0, 0.85);
    let silhouette_w = (0.34 * (proj.scale_mm / 1.8).clamp(0.65, 1.5)).clamp(0.18, 0.55);
    let crease_w = (0.14 * (proj.scale_mm / 1.8).clamp(0.65, 1.5)).clamp(0.08, 0.24);

    struct VisibleDiskOutput {
        z_cam: f64,
        fill_shape: ProteinVectorShape,
        crease_shape: Option<ProteinVectorShape>,
        silhouette_shape: Option<ProteinVectorShape>,
    }

    let mut visible_outputs: Vec<VisibleDiskOutput> = Vec::with_capacity(disks.len());
    let mut nbrs: Vec<usize> = Vec::with_capacity(32);

    // Front-to-back visibility and analytical disk-occlusion boundary computation
    for (i, di) in disks.iter().enumerate() {
        let gx0 = clamp_grid_idx((di.center.x - di.radius_mm) / cell_size);
        let gy0 = clamp_grid_idx((di.center.y - di.radius_mm) / cell_size);
        let gx1 = clamp_grid_idx((di.center.x + di.radius_mm) / cell_size).min(gx0.saturating_add(8));
        let gy1 = clamp_grid_idx((di.center.y + di.radius_mm) / cell_size).min(gy0.saturating_add(8));

        nbrs.clear();
        for gx in gx0..=gx1 {
            for gy in gy0..=gy1 {
                if let Some(bucket) = grid.get(&(gx, gy)) {
                    nbrs.extend_from_slice(bucket);
                }
            }
        }
        nbrs.sort_unstable();
        nbrs.dedup();

        // Start with full circle boundary `[0, TAU)`
        let mut visible_arcs: Vec<(f64, f64)> = vec![(0.0, TAU)];
        let mut fully_occluded = false;
        let mut front_occluders: Vec<usize> = Vec::with_capacity(12);

        // First subtract all disks in FRONT of `i` (`j < i`, since sorted front-to-back)
        for &j in &nbrs {
            if j >= i {
                continue;
            }
            let dj = &disks[j];
            let dx = dj.center.x - di.center.x;
            let dy = dj.center.y - di.center.y;
            let d = (dx * dx + dy * dy).sqrt();
            if d >= di.radius_mm + dj.radius_mm - 1e-6 {
                continue;
            }
            if d + di.radius_mm <= dj.radius_mm + 1e-6 {
                fully_occluded = true;
                break;
            }
            front_occluders.push(j);
            if d + dj.radius_mm <= di.radius_mm {
                continue;
            }
            let cos_da = ((d * d + di.radius_mm * di.radius_mm - dj.radius_mm * dj.radius_mm)
                / (2.0 * d * di.radius_mm))
                .clamp(-1.0, 1.0);
            let da = cos_da.acos();
            let base = dy.atan2(dx);
            subtract_arc(&mut visible_arcs, base - da, base + da);
        }

        // Conservative multi-disk buried-interior cull: when the entire perimeter is hidden
        // behind foreground disks, test 13 interior sample points; if all 13 are strictly
        // covered by foreground disks, cull this buried disk to avoid ~75% dead SVG bloat.
        if !fully_occluded && visible_arcs.is_empty() && !front_occluders.is_empty() {
            const DIAG: f64 = std::f64::consts::FRAC_1_SQRT_2;
            const PROBES: [(f64, f64); 13] = [
                (0.0, 0.0),
                (0.42, 0.0),
                (-0.42, 0.0),
                (0.0, 0.42),
                (0.0, -0.42),
                (0.78, 0.0),
                (-0.78, 0.0),
                (0.0, 0.78),
                (0.0, -0.78),
                (0.78 * DIAG, 0.78 * DIAG),
                (-0.78 * DIAG, 0.78 * DIAG),
                (0.78 * DIAG, -0.78 * DIAG),
                (-0.78 * DIAG, -0.78 * DIAG),
            ];
            let all_covered = PROBES.iter().all(|&(ox, oy)| {
                let px = di.center.x + ox * di.radius_mm;
                let py = di.center.y + oy * di.radius_mm;
                front_occluders.iter().any(|&j| {
                    let dj = &disks[j];
                    let dx = px - dj.center.x;
                    let dy = py - dj.center.y;
                    let r_eff = (dj.radius_mm - 1e-4).max(0.0);
                    dx * dx + dy * dy <= r_eff * r_eff
                })
            });
            if all_covered {
                fully_occluded = true;
            }
        }

        if fully_occluded {
            continue;
        }

        // Split visible boundary arcs into:
        //  * silhouette/depth-cliff arcs (outer contour or overhanging a deeper domain > 3.2 Å)
        //  * internal crease arcs (bordering a close-depth neighbor within 3.2 Å behind `i`)
        let mut silhouette_arcs = visible_arcs.clone();
        if !silhouette_arcs.is_empty() {
            for &j in &nbrs {
                if j <= i {
                    continue;
                }
                let dj = &disks[j];
                if di.z_cam - dj.z_cam >= DEPTH_CLIFF_ANGSTROM {
                    // Deep cliff behind `i` -> keep bold silhouette!
                    continue;
                }
                let dx = dj.center.x - di.center.x;
                let dy = dj.center.y - di.center.y;
                let d = (dx * dx + dy * dy).sqrt();
                if d >= di.radius_mm + dj.radius_mm - 1e-6 || d + dj.radius_mm <= di.radius_mm {
                    continue;
                }
                if d + di.radius_mm <= dj.radius_mm + 1e-6 {
                    silhouette_arcs.clear();
                    break;
                }
                let cos_da = ((d * d + di.radius_mm * di.radius_mm - dj.radius_mm * dj.radius_mm)
                    / (2.0 * d * di.radius_mm))
                    .clamp(-1.0, 1.0);
                let da = cos_da.acos();
                let base = dy.atan2(dx);
                subtract_arc(&mut silhouette_arcs, base - da, base + da);
                if silhouette_arcs.is_empty() {
                    break;
                }
            }
        }

        let crease_arcs = subtract_interval_list(&visible_arcs, &silhouette_arcs);

        // Oklab depth fogging (smoothly fades deeper atoms toward canvas)
        let depth_t = ((z_max - di.z_front) / z_span).clamp(0.0, 1.0);
        let fill_col = apply_depth_fog(di.base_color, depth_t, fog_strength);
        let ink_col = apply_depth_fog(INK_DARK_RGB, depth_t, fog_strength * 0.65);
        let crease_col = apply_depth_fog(
            Oklab::from_rgb(di.base_color)
                .lerp(Oklab::from_rgb(INK_DARK_RGB), 0.50)
                .to_rgb(),
            depth_t,
            fog_strength * 0.75,
        );

        let disk_path = circle_bezpath(di.center, di.radius_mm);
        let disk_svg_d = PathData::from_bez(&disk_path).to_svg_d();
        let fill_shape = ProteinVectorShape {
            path: disk_path,
            svg_d: disk_svg_d,
            fill: Some(fill_col.to_hex()),
            fill_opacity: 1.0,
            stroke: None,
            stroke_width_mm: 0.0,
            z_depth: di.z_front,
            token: "protein.goodsell.disk".to_string(),
            chain_id: di.chain_id.clone(),
            residue_seq: di.residue_seq,
        };

        let crease_shape = if !crease_arcs.is_empty() {
            let mut p = BezPath::new();
            for &(a0, a1) in &crease_arcs {
                append_arc_bezpath(&mut p, di.center, di.radius_mm, a0, a1);
            }
            let svg_d = PathData::from_bez(&p).to_svg_d();
            if svg_d.is_empty() {
                None
            } else {
                Some(ProteinVectorShape {
                    path: p,
                    svg_d,
                    fill: None,
                    fill_opacity: 0.0,
                    stroke: Some(crease_col.to_hex()),
                    stroke_width_mm: crease_w,
                    z_depth: di.z_front,
                    token: "protein.goodsell.crease".to_string(),
                    chain_id: di.chain_id.clone(),
                    residue_seq: di.residue_seq,
                })
            }
        } else {
            None
        };

        let silhouette_shape = if !silhouette_arcs.is_empty() {
            let mut p = BezPath::new();
            for &(a0, a1) in &silhouette_arcs {
                append_arc_bezpath(&mut p, di.center, di.radius_mm, a0, a1);
            }
            let svg_d = PathData::from_bez(&p).to_svg_d();
            if svg_d.is_empty() {
                None
            } else {
                Some(ProteinVectorShape {
                    path: p,
                    svg_d,
                    fill: None,
                    fill_opacity: 0.0,
                    stroke: Some(ink_col.to_hex()),
                    stroke_width_mm: silhouette_w,
                    z_depth: di.z_front,
                    token: "protein.goodsell.silhouette".to_string(),
                    chain_id: di.chain_id.clone(),
                    residue_seq: di.residue_seq,
                })
            }
        } else {
            None
        };

        visible_outputs.push(VisibleDiskOutput {
            z_cam: di.z_front,
            fill_shape,
            crease_shape,
            silhouette_shape,
        });
    }

    // Emit back-to-front (painter's order: deepest z_cam first, closest z_cam last)
    visible_outputs.reverse();
    let mut shapes = Vec::with_capacity(visible_outputs.len() * 2);
    for out in visible_outputs {
        let _ = out.z_cam;
        shapes.push(out.fill_shape);
        if let Some(c) = out.crease_shape {
            shapes.push(c);
        }
        if let Some(s) = out.silhouette_shape {
            shapes.push(s);
        }
    }

    let occluders: Vec<(Point, f64, f64, u32)> = disks
        .iter()
        .map(|d| (d.center, d.radius_mm, d.z_cam, d.residue_idx))
        .collect();
    let ports = compute_anchor_ports_simple(structure, spec, &proj, &occluders);

    Ok(ProjectionOutput {
        shapes,
        ports,
        crossing_splits: 0,
    })
}
