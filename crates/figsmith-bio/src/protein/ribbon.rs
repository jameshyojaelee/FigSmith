//! Quaternion 3D-to-2D molecular projection, carbonyl-locked Bishop parallel-transport
//! ribbon frames, Catmull-Rom subdivision, exact 2D ribbon crossing visibility splitting,
//! topological zero-Z-inversion painter's sorting, AlphaFold pLDDT / editorial palettes,
//! and residue-pinned `ResidueAnchorPort`s.

use std::cmp::Ordering;
use std::collections::{BinaryHeap, HashMap};
use std::f64::consts::PI;

use kurbo::{BezPath, Point};

use crate::color::{Colormap, Oklab, Rgb, NATURE_PASTEL, OKABE_ITO};
use crate::svg_emit::PathData;

use super::parser::{PolymerKind, Residue, SecondaryStructure, Structure};
use super::{
    CameraProjection, ProteinColorMode, ProteinError, ProteinRenderStyle, ProteinSpec,
    ProteinVectorShape, ResidueAnchorPort,
};

/// Official AlphaFold DB pLDDT 4-band colors.
pub const PLDDT_VERY_HIGH: Rgb = Rgb::new(0x00, 0x53, 0xD6); // >= 90: #0053D6
pub const PLDDT_CONFIDENT: Rgb = Rgb::new(0x65, 0xCB, 0xF3); // >= 70: #65CBF3
pub const PLDDT_LOW: Rgb = Rgb::new(0xFF, 0xDB, 0x13); // >= 50: #FFDB13
pub const PLDDT_VERY_LOW: Rgb = Rgb::new(0xFF, 0x7D, 0x45); // < 50:  #FF7D45

/// Soft warm-neutral canvas color for Oklab depth fogging.
pub const FOG_TARGET_RGB: Rgb = Rgb::new(0xF8, 0xFA, 0xFC);

/// Editorial charcoal ink for ribbon contours and Goodsell silhouettes.
pub const INK_DARK_RGB: Rgb = Rgb::new(0x1C, 0x24, 0x30);

// ---------------------------------------------------------------------------
// 3D Vector & Quaternion Math
// ---------------------------------------------------------------------------

#[inline]
pub(crate) fn v3_add(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}

#[inline]
pub(crate) fn v3_sub(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

#[inline]
pub(crate) fn v3_scale(a: [f64; 3], s: f64) -> [f64; 3] {
    [a[0] * s, a[1] * s, a[2] * s]
}

#[inline]
pub(crate) fn v3_dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

#[inline]
pub(crate) fn v3_cross(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

#[inline]
pub(crate) fn v3_norm(a: [f64; 3]) -> f64 {
    v3_dot(a, a).sqrt()
}

#[inline]
pub(crate) fn v3_normalize(a: [f64; 3]) -> Option<[f64; 3]> {
    let n = v3_norm(a);
    if n > 1e-12 && n.is_finite() {
        Some([a[0] / n, a[1] / n, a[2] / n])
    } else {
        None
    }
}

/// Normalize Hamilton quaternion `[w, x, y, z]` using an overflow-safe scaled norm.
pub(crate) fn normalize_quat(q: [f64; 4]) -> Result<[f64; 4], ProteinError> {
    if !q.iter().all(|v| v.is_finite()) {
        return Err(ProteinError::InvalidCamera(
            "camera quaternion contains non-finite component".into(),
        ));
    }
    let max_abs = q.iter().fold(0.0_f64, |a, &b| a.max(b.abs()));
    if max_abs < 1e-12 {
        return Err(ProteinError::InvalidCamera(
            "camera quaternion has zero norm".into(),
        ));
    }
    let s = [q[0] / max_abs, q[1] / max_abs, q[2] / max_abs, q[3] / max_abs];
    let n = (s[0] * s[0] + s[1] * s[1] + s[2] * s[2] + s[3] * s[3]).sqrt();
    if !n.is_finite() || n < 1e-12 {
        return Err(ProteinError::InvalidCamera(
            "camera quaternion has zero norm".into(),
        ));
    }
    Ok([s[0] / n, s[1] / n, s[2] / n, s[3] / n])
}

/// Rotate 3D vector `v` by unit Hamilton quaternion `q = [w, x, y, z]`.
#[inline]
pub(crate) fn quat_rotate(q: [f64; 4], v: [f64; 3]) -> [f64; 3] {
    let u = [q[1], q[2], q[3]];
    let w = q[0];
    let t = v3_scale(v3_cross(u, v), 2.0);
    v3_add(v, v3_add(v3_scale(t, w), v3_cross(u, t)))
}

/// Minimal-rotation parallel transport of vector `vec` as unit tangent moves from `t0` to `t1`.
fn parallel_transport(vec: [f64; 3], t0: [f64; 3], t1: [f64; 3]) -> [f64; 3] {
    let axis = v3_cross(t0, t1);
    let sin_a = v3_norm(axis);
    let cos_a = v3_dot(t0, t1).clamp(-1.0, 1.0);
    if sin_a < 1e-10 {
        if cos_a < 0.0 {
            return v3_scale(vec, -1.0);
        }
        return vec;
    }
    let k = v3_scale(axis, 1.0 / sin_a);
    // Rodrigues rotation formula: v*cos + (k x v)*sin + k*(k.v)*(1 - cos)
    let term1 = v3_scale(vec, cos_a);
    let term2 = v3_scale(v3_cross(k, vec), sin_a);
    let term3 = v3_scale(k, v3_dot(k, vec) * (1.0 - cos_a));
    v3_add(term1, v3_add(term2, term3))
}

/// Construct an arbitrary unit vector orthogonal to unit vector `t`.
fn any_orthogonal(t: [f64; 3]) -> [f64; 3] {
    let ref_v = if t[0].abs() < 0.8 {
        [1.0, 0.0, 0.0]
    } else {
        [0.0, 1.0, 0.0]
    };
    v3_normalize(v3_cross(t, ref_v)).unwrap_or([0.0, 1.0, 0.0])
}

// ---------------------------------------------------------------------------
// Viewport Projection
// ---------------------------------------------------------------------------

/// Rotation-invariant viewport projector mapping centered 3D Angstroms to 2D mm.
#[derive(Debug, Clone, Copy)]
pub(crate) struct ViewportProjector {
    pub quat: [f64; 4],
    pub scale_mm: f64,
    pub cx_mm: f64,
    pub cy_mm: f64,
    pub persp_dist: Option<f64>,
}

impl ViewportProjector {
    pub fn new(
        camera: &CameraProjection,
        bounding_radius: f64,
        pad_angstrom: f64,
        viewport_w_mm: f64,
        viewport_h_mm: f64,
        margin_fraction: f64,
    ) -> Result<Self, ProteinError> {
        if !(viewport_w_mm.is_finite()
            && viewport_h_mm.is_finite()
            && viewport_w_mm > 0.0
            && viewport_h_mm > 0.0)
        {
            return Err(ProteinError::InvalidViewport {
                width_mm: viewport_w_mm,
                height_mm: viewport_h_mm,
            });
        }
        if !(camera.zoom.is_finite() && camera.zoom > 0.0) {
            return Err(ProteinError::InvalidCamera(
                "camera zoom must be finite and > 0".into(),
            ));
        }
        if !margin_fraction.is_finite() {
            return Err(ProteinError::NonFinite("margin_fraction".into()));
        }
        if !bounding_radius.is_finite() {
            return Err(ProteinError::NonFinite("bounding_radius".into()));
        }
        if !(camera.perspective.is_finite()
            && (0.0..=0.85).contains(&camera.perspective))
        {
            return Err(ProteinError::InvalidCamera(
                "camera perspective must be finite and in [0.0, 0.85]".into(),
            ));
        }
        let quat = normalize_quat(camera.quat)?;
        let zoom = camera.zoom.clamp(0.05, 20.0);
        let margin = margin_fraction.clamp(0.01, 0.40);
        let r_eff = (bounding_radius.max(1.0) + pad_angstrom).max(1.5);

        let (persp_dist, persp_bound) = if camera.perspective > 1e-6 {
            let d = r_eff / camera.perspective + 1.6 * r_eff;
            let bound = d / (d * d - r_eff * r_eff).max(0.25 * d * d).sqrt();
            (Some(d), bound)
        } else {
            (None, 1.0)
        };

        let avail_half = 0.5 * viewport_w_mm.min(viewport_h_mm) * (1.0 - 2.0 * margin);
        let scale_mm = (avail_half / (r_eff * persp_bound)) * zoom;
        if !(scale_mm.is_finite() && scale_mm > 0.0) {
            return Err(ProteinError::NonFinite("viewport scale_mm".into()));
        }

        Ok(Self {
            quat,
            scale_mm,
            cx_mm: 0.5 * viewport_w_mm,
            cy_mm: 0.5 * viewport_h_mm,
            persp_dist,
        })
    }

    #[inline]
    pub fn rotate(&self, p: [f64; 3]) -> [f64; 3] {
        quat_rotate(self.quat, p)
    }

    #[inline]
    pub fn perspective_factor(&self, z_cam: f64) -> f64 {
        match self.persp_dist {
            Some(d) => d / (d - z_cam).max(0.25 * d),
            None => 1.0,
        }
    }

    /// Project a centered 3D world point to `(x_mm, y_mm, z_cam, persp_scale)`.
    /// SVG Y runs downward, so camera `+Y` maps to `-y_mm`.
    #[inline]
    pub fn project(&self, p_world: [f64; 3]) -> (Point, f64, f64) {
        let cam = self.rotate(p_world);
        let pf = self.perspective_factor(cam[2]);
        let s = self.scale_mm * pf;
        let x = self.cx_mm + cam[0] * s;
        let y = self.cy_mm - cam[1] * s;
        (Point::new(x, y), cam[2], pf)
    }

    /// Project an already-rotated camera-space 3D point.
    #[inline]
    pub fn project_cam(&self, cam: [f64; 3]) -> (Point, f64) {
        let pf = self.perspective_factor(cam[2]);
        let s = self.scale_mm * pf;
        let x = self.cx_mm + cam[0] * s;
        let y = self.cy_mm - cam[1] * s;
        (Point::new(x, y), pf)
    }
}

// ---------------------------------------------------------------------------
// Coloring & Oklab Depth Fogging
// ---------------------------------------------------------------------------

/// Return official AlphaFold pLDDT 4-band color and band index `0..4`.
#[inline]
pub fn plddt_color_and_band(plddt: f64) -> (Rgb, usize) {
    if plddt >= 90.0 {
        (PLDDT_VERY_HIGH, 0)
    } else if plddt >= 70.0 {
        (PLDDT_CONFIDENT, 1)
    } else if plddt >= 50.0 {
        (PLDDT_LOW, 2)
    } else {
        (PLDDT_VERY_LOW, 3)
    }
}

/// Kyte-Doolittle hydropathy normalized to `[0, 1]` (`-4.5` -> `0.0`, `+4.5` -> `1.0`).
pub fn kyte_doolittle_unit(res_name: &str) -> f64 {
    let kd: f64 = match res_name {
        "ILE" => 4.5,
        "VAL" => 4.2,
        "LEU" => 3.8,
        "PHE" => 2.8,
        "CYS" => 2.5,
        "MET" => 1.9,
        "ALA" => 1.8,
        "GLY" => -0.4,
        "THR" => -0.7,
        "SER" => -0.8,
        "TRP" => -0.9,
        "TYR" => -1.3,
        "PRO" => -1.6,
        "HIS" => -3.2,
        "GLU" => -3.5,
        "GLN" => -3.5,
        "ASP" => -3.5,
        "ASN" => -3.5,
        "LYS" => -3.9,
        "ARG" => -4.5,
        _ => 0.0,
    };
    ((kd + 4.5) / 9.0).clamp(0.0, 1.0)
}

/// Resolve base sRGB color for a residue under `mode`.
pub fn residue_base_color(res: &Residue, mode: ProteinColorMode, cvd_safe: bool) -> Rgb {
    match mode {
        ProteinColorMode::AlphaFoldPlddt => plddt_color_and_band(res.b_factor).0,
        ProteinColorMode::SecondaryStructure => {
            if res.polymer_kind == PolymerKind::NucleicAcid {
                return if cvd_safe {
                    Rgb::new(0x00, 0x9E, 0x73)
                } else {
                    Rgb::new(0x2A, 0x9D, 0x8F)
                };
            }
            match res.ss {
                SecondaryStructure::AlphaHelix => {
                    if cvd_safe {
                        Rgb::new(0xD5, 0x5E, 0x00)
                    } else {
                        Rgb::new(0xC8, 0x5A, 0x53)
                    }
                }
                SecondaryStructure::Helix310 => {
                    if cvd_safe {
                        Rgb::new(0xE6, 0x9F, 0x00)
                    } else {
                        Rgb::new(0xD8, 0x84, 0x62)
                    }
                }
                SecondaryStructure::PiHelix => {
                    if cvd_safe {
                        Rgb::new(0xCC, 0x79, 0xA7)
                    } else {
                        Rgb::new(0xB6, 0x48, 0x5A)
                    }
                }
                SecondaryStructure::BetaStrand => {
                    if cvd_safe {
                        Rgb::new(0x00, 0x72, 0xB2)
                    } else {
                        Rgb::new(0x3B, 0x7E, 0xA1)
                    }
                }
                SecondaryStructure::Coil => {
                    if cvd_safe {
                        Rgb::new(0x8C, 0x96, 0xA0)
                    } else {
                        Rgb::new(0x98, 0xA3, 0xAF)
                    }
                }
            }
        }
        ProteinColorMode::Chain => {
            if cvd_safe {
                OKABE_ITO[res.chain_idx % 7]
            } else {
                NATURE_PASTEL[res.chain_idx % NATURE_PASTEL.len()]
            }
        }
        ProteinColorMode::Hydrophobicity => {
            if res.polymer_kind == PolymerKind::NucleicAcid {
                return if cvd_safe {
                    Rgb::new(0x00, 0x9E, 0x73)
                } else {
                    Rgb::new(0x2A, 0x9D, 0x8F)
                };
            }
            let t = kyte_doolittle_unit(res.res_name.as_str());
            if cvd_safe {
                Colormap::Viridis.sample(t)
            } else {
                Colormap::BlueWhiteRed.sample(t)
            }
        }
        ProteinColorMode::Monochrome => Rgb::new(0x5E, 0x71, 0x84),
    }
}

/// Soft Oklab depth fogging: blends `base` toward `FOG_TARGET_RGB` proportionally
/// to normalized depth `depth_t in [0, 1]` (0 = frontmost, 1 = backmost).
#[inline]
pub fn apply_depth_fog(base: Rgb, depth_t: f64, fog_strength: f64) -> Rgb {
    let f = (depth_t.clamp(0.0, 1.0) * fog_strength.clamp(0.0, 0.85)).clamp(0.0, 0.85);
    if f <= 1e-6 {
        return base;
    }
    Oklab::from_rgb(base)
        .lerp(Oklab::from_rgb(FOG_TARGET_RGB), f)
        .to_rgb()
}

// ---------------------------------------------------------------------------
// Catmull-Rom Backbone Spline & Bishop Parallel-Transport Frames
// ---------------------------------------------------------------------------

#[derive(Debug, Clone)]
struct BackboneSample {
    pos: [f64; 3],
    tangent: [f64; 3],
    normal: [f64; 3],
    binormal: [f64; 3],
    ss: SecondaryStructure,
    is_nucleic: bool,
    half_width: f64,
    residue_idx: usize,
    chain_id: String,
    residue_seq: i32,
    base_color: Rgb,
    /// True when this sample sits inside a beta-strand arrowhead.
    is_arrowhead: bool,
}

/// Spherical linear interpolation between two unit vectors along the direct `< 180°` arc
/// (does NOT sign-flip `b` when `dot(a, b) < 0`, which is essential for `100°/res` α-helices).
fn slerp_unit(a: [f64; 3], b: [f64; 3], t: f64) -> [f64; 3] {
    let dot = v3_dot(a, b).clamp(-1.0, 1.0);
    if dot > 0.9999 {
        return v3_normalize(v3_add(v3_scale(a, 1.0 - t), v3_scale(b, t))).unwrap_or(a);
    }
    if dot < -0.9999 {
        let ortho = any_orthogonal(a);
        let ang = t * PI;
        return v3_add(v3_scale(a, ang.cos()), v3_scale(ortho, ang.sin()));
    }
    let omega = dot.acos();
    let sin_o = omega.sin();
    let w0 = ((1.0 - t) * omega).sin() / sin_o;
    let w1 = (t * omega).sin() / sin_o;
    v3_normalize(v3_add(v3_scale(a, w0), v3_scale(b, w1))).unwrap_or(a)
}

/// Evaluate uniform Catmull-Rom spline position and derivative.
fn catmull_rom_eval(p0: [f64; 3], p1: [f64; 3], p2: [f64; 3], p3: [f64; 3], t: f64) -> ([f64; 3], [f64; 3]) {
    let t2 = t * t;
    let t3 = t2 * t;
    let mut pos = [0.0; 3];
    let mut deriv = [0.0; 3];
    for c in 0..3 {
        let a = 2.0 * p1[c];
        let b = -p0[c] + p2[c];
        let cc = 2.0 * p0[c] - 5.0 * p1[c] + 4.0 * p2[c] - p3[c];
        let d = -p0[c] + 3.0 * p1[c] - 3.0 * p2[c] + p3[c];
        pos[c] = 0.5 * (a + b * t + cc * t2 + d * t3);
        deriv[c] = 0.5 * (b + 2.0 * cc * t + 3.0 * d * t2);
    }
    (pos, deriv)
}

/// Detect whether a covalent chain break exists between two consecutive protein residues.
fn has_protein_chain_break(prev: &Residue, curr: &Residue) -> bool {
    // 1. Covalent peptide bond C(i) - N(i+1) > 2.5 Å when both atoms are present
    if let (Some(c_prev), Some(n_curr)) = (prev.c, curr.n) {
        if v3_norm(v3_sub(c_prev, n_curr)) > 2.5 {
            return true;
        }
    }
    // 2. CA - CA distance > 4.2 Å (trans ~3.8 Å, cis ~2.9 Å)
    if let (Some(ca_prev), Some(ca_curr)) = (prev.ca, curr.ca) {
        let d_ca = v3_norm(v3_sub(ca_curr, ca_prev));
        if d_ca > 4.2 {
            return true;
        }
        // 3. Non-consecutive sequence gap without verified covalent C-N bond
        if curr.seq_num > prev.seq_num + 1
            && (prev.c.is_none() || curr.n.is_none())
            && d_ca > 4.0
        {
            return true;
        }
    }
    false
}

/// Build smooth backbone frames for all protein and nucleic-acid chains, returning both
/// sampled backbone runs and a map from `residue_idx` to its post-smoothing centerline 3D point.
fn build_backbone_segments(
    structure: &Structure,
    spec: &ProteinSpec,
) -> (Vec<Vec<BackboneSample>>, HashMap<usize, [f64; 3]>) {
    let subdiv = spec.subdivisions.clamp(2, 16);
    let mut segments: Vec<Vec<BackboneSample>> = Vec::new();
    let mut smoothed_centers: HashMap<usize, [f64; 3]> = HashMap::with_capacity(structure.residues.len());

    for chain in &structure.chains {
        let mut run: Vec<usize> = Vec::new();
        let mut run_kind: Option<PolymerKind> = None;

        for ridx in chain.residue_range.clone() {
            let res = &structure.residues[ridx];
            let pos_opt = match res.polymer_kind {
                PolymerKind::Protein => res.ca,
                PolymerKind::NucleicAcid => res.nucleic_backbone_pos(),
            };
            let Some(pos) = pos_opt else {
                if run.len() >= 2 {
                    segments.push(sample_chain_run(
                        structure,
                        &run,
                        run_kind.unwrap_or(PolymerKind::Protein),
                        spec,
                        subdiv,
                        &mut smoothed_centers,
                    ));
                }
                run.clear();
                run_kind = None;
                continue;
            };

            let should_break = if let (Some(&prev_idx), Some(rk)) = (run.last(), run_kind) {
                if rk != res.polymer_kind {
                    true
                } else {
                    let prev = &structure.residues[prev_idx];
                    match rk {
                        PolymerKind::Protein => has_protein_chain_break(prev, res),
                        PolymerKind::NucleicAcid => {
                            let prev_pos = prev.nucleic_backbone_pos().unwrap();
                            v3_norm(v3_sub(pos, prev_pos)) > 8.5
                        }
                    }
                }
            } else {
                false
            };

            if should_break {
                if run.len() >= 2 {
                    segments.push(sample_chain_run(
                        structure,
                        &run,
                        run_kind.unwrap_or(PolymerKind::Protein),
                        spec,
                        subdiv,
                        &mut smoothed_centers,
                    ));
                }
                run.clear();
            }

            run_kind = Some(res.polymer_kind);
            run.push(ridx);
        }

        if run.len() >= 2 {
            segments.push(sample_chain_run(
                structure,
                &run,
                run_kind.unwrap_or(PolymerKind::Protein),
                spec,
                subdiv,
                &mut smoothed_centers,
            ));
        }
    }

    (segments, smoothed_centers)
}

#[inline]
fn base_half_width(res: &Residue, style: ProteinRenderStyle) -> f64 {
    if style == ProteinRenderStyle::BackboneTube {
        return if res.polymer_kind == PolymerKind::NucleicAcid {
            0.52
        } else {
            0.44
        };
    }
    if res.polymer_kind == PolymerKind::NucleicAcid {
        return 0.68;
    }
    match res.ss {
        SecondaryStructure::AlphaHelix => 1.12,
        SecondaryStructure::PiHelix => 1.18,
        SecondaryStructure::Helix310 => 0.94,
        SecondaryStructure::BetaStrand => 1.02,
        SecondaryStructure::Coil => 0.34,
    }
}

fn sample_chain_run(
    structure: &Structure,
    run: &[usize],
    polymer_kind: PolymerKind,
    spec: &ProteinSpec,
    subdiv: usize,
    smoothed_centers: &mut HashMap<usize, [f64; 3]>,
) -> Vec<BackboneSample> {
    let m = run.len();
    let is_nucleic = polymer_kind == PolymerKind::NucleicAcid;
    let raw_ca: Vec<[f64; 3]> = run
        .iter()
        .map(|&idx| {
            let r = &structure.residues[idx];
            if is_nucleic {
                r.nucleic_backbone_pos().unwrap()
            } else {
                r.ca.unwrap()
            }
        })
        .collect();

    // Gentle pleated-sheet smoothing for interior beta-strand residues so strands
    // look crisp and flat instead of sawtooth zigzags.
    let mut ctrl_ca = raw_ca.clone();
    if !is_nucleic {
        for i in 1..(m - 1) {
            if structure.residues[run[i]].ss == SecondaryStructure::BetaStrand
                && structure.residues[run[i - 1]].ss == SecondaryStructure::BetaStrand
                && structure.residues[run[i + 1]].ss == SecondaryStructure::BetaStrand
            {
                for c in 0..3 {
                    ctrl_ca[i][c] =
                        0.25 * raw_ca[i - 1][c] + 0.50 * raw_ca[i][c] + 0.25 * raw_ca[i + 1][c];
                }
            }
        }
    }

    // Record post-smoothing centerline coordinates so residue anchor pins sit directly
    // on the rendered ribbon centerline (fixes floating beta-strand pins).
    for (i, &ridx) in run.iter().enumerate() {
        smoothed_centers.insert(ridx, ctrl_ca[i]);
    }

    // Identify C-terminal residue of each contiguous BetaStrand run (for tapered arrowhead).
    let mut strand_end = vec![false; m];
    if !is_nucleic {
        for i in 0..m {
            if structure.residues[run[i]].ss == SecondaryStructure::BetaStrand {
                let next_is_strand =
                    i + 1 < m && structure.residues[run[i + 1]].ss == SecondaryStructure::BetaStrand;
                if !next_is_strand {
                    strand_end[i] = true;
                }
            }
        }
    }

    // Precompute per-residue unit tangents.
    let mut tangents: Vec<[f64; 3]> = Vec::with_capacity(m);
    for i in 0..m {
        let tang = if i == 0 {
            v3_sub(ctrl_ca[1], ctrl_ca[0])
        } else if i + 1 == m {
            v3_sub(ctrl_ca[m - 1], ctrl_ca[m - 2])
        } else {
            v3_sub(ctrl_ca[i + 1], ctrl_ca[i - 1])
        };
        tangents.push(v3_normalize(tang).unwrap_or([1.0, 0.0, 0.0]));
    }

    // Compute per-residue ribbon surface normal guides `G_i`:
    //  * Helices: strictly OUTWARD radial normal from local helix axis (NO sign flipping,
    //    preventing the 180° cos(100°) < 0 inversion!).
    //  * BetaStrands: true sheet surface normal `T x (C=O)` perpendicular to both strand tangent
    //    and in-plane carbonyl `C=O`, sign-aligned along the strand so alternating pleated `C=O`
    //    flips cancel cleanly, ensuring ribbon width `b_hat = T x n_hat` lies FLAT in the sheet plane!
    //  * NucleicAcid / Coil: smooth sign-aligned normal.
    let mut guides: Vec<[f64; 3]> = vec![[0.0, 1.0, 0.0]; m];

    // Pass 1: initial per-residue guide computation
    for i in 0..m {
        let res = &structure.residues[run[i]];
        let t_hat = tangents[i];

        if is_nucleic {
            let raw_guide = if let Some(c1p) = res.c1p {
                v3_cross(t_hat, v3_sub(c1p, raw_ca[i]))
            } else if i > 0 && i + 1 < m {
                v3_cross(
                    v3_sub(ctrl_ca[i], ctrl_ca[i - 1]),
                    v3_sub(ctrl_ca[i + 1], ctrl_ca[i]),
                )
            } else {
                any_orthogonal(t_hat)
            };
            let proj = v3_sub(raw_guide, v3_scale(t_hat, v3_dot(raw_guide, t_hat)));
            let mut g = v3_normalize(proj).unwrap_or_else(|| any_orthogonal(t_hat));
            if i > 0 && v3_dot(g, guides[i - 1]) < 0.0 {
                g = v3_scale(g, -1.0);
            }
            guides[i] = g;
            continue;
        }

        if res.ss.is_helix() {
            // Compute strictly outward radial normal for interior helix residues.
            let prev_in_helix = i > 0 && structure.residues[run[i - 1]].ss.is_helix();
            let next_in_helix = i + 1 < m && structure.residues[run[i + 1]].ss.is_helix();
            let raw_guide = if prev_in_helix && next_in_helix {
                // Outward radial vector from the local helix cylinder:
                // 2*CA[i] - CA[i-1] - CA[i+1] points strictly OUTWARD from the helix axis!
                v3_sub(
                    v3_scale(raw_ca[i], 2.0),
                    v3_add(raw_ca[i - 1], raw_ca[i + 1]),
                )
            } else if i > 0 && i + 1 < m {
                v3_sub(
                    v3_scale(raw_ca[i], 2.0),
                    v3_add(raw_ca[i - 1], raw_ca[i + 1]),
                )
            } else if let (Some(c_pos), Some(o_pos)) = (res.c, res.o) {
                v3_cross(t_hat, v3_sub(o_pos, c_pos))
            } else {
                any_orthogonal(t_hat)
            };
            let proj = v3_sub(raw_guide, v3_scale(t_hat, v3_dot(raw_guide, t_hat)));
            guides[i] = v3_normalize(proj).unwrap_or_else(|| any_orthogonal(t_hat));
        } else if res.ss == SecondaryStructure::BetaStrand {
            // In a beta-sheet, C=O lies IN the sheet plane along the ribbon WIDTH direction.
            // Therefore the ribbon SURFACE NORMAL is `T x (C=O)`, perpendicular to the sheet!
            let raw_guide = if let (Some(c_pos), Some(o_pos)) = (res.c, res.o) {
                v3_cross(t_hat, v3_sub(o_pos, c_pos))
            } else if i > 0 && i + 1 < m {
                v3_cross(
                    v3_sub(ctrl_ca[i], ctrl_ca[i - 1]),
                    v3_sub(ctrl_ca[i + 1], ctrl_ca[i]),
                )
            } else {
                any_orthogonal(t_hat)
            };
            let proj = v3_sub(raw_guide, v3_scale(t_hat, v3_dot(raw_guide, t_hat)));
            let mut g = v3_normalize(proj).unwrap_or_else(|| any_orthogonal(t_hat));
            // Sign-align along contiguous BetaStrand so alternating pleated C=O flips cancel cleanly.
            if i > 0
                && structure.residues[run[i - 1]].ss == SecondaryStructure::BetaStrand
                && v3_dot(g, guides[i - 1]) < 0.0
            {
                g = v3_scale(g, -1.0);
            }
            guides[i] = g;
        } else {
            let raw_guide = if let (Some(c_pos), Some(o_pos)) = (res.c, res.o) {
                v3_cross(t_hat, v3_sub(o_pos, c_pos))
            } else if i > 0 && i + 1 < m {
                v3_cross(
                    v3_sub(ctrl_ca[i], ctrl_ca[i - 1]),
                    v3_sub(ctrl_ca[i + 1], ctrl_ca[i]),
                )
            } else {
                any_orthogonal(t_hat)
            };
            let proj = v3_sub(raw_guide, v3_scale(t_hat, v3_dot(raw_guide, t_hat)));
            let mut g = v3_normalize(proj).unwrap_or_else(|| any_orthogonal(t_hat));
            if i > 0 && v3_dot(g, guides[i - 1]) < 0.0 {
                g = v3_scale(g, -1.0);
            }
            guides[i] = g;
        }
    }

    // Pass 2: refine helix endpoints from their interior cylinder center (so N/C-cap residues
    // of a helix never get skewed by neighboring coil CA positions), and smooth interior
    // beta-strand sheet normals to remove minor peptide-plane pleat rock.
    if !is_nucleic {
        let mut idx = 0usize;
        while idx < m {
            if structure.residues[run[idx]].ss.is_helix() {
                let h0 = idx;
                while idx + 1 < m && structure.residues[run[idx + 1]].ss.is_helix() {
                    idx += 1;
                }
                let h1 = idx;
                if h1 >= h0 + 2 {
                    let r_hel = if structure.residues[run[h0]].ss == SecondaryStructure::Helix310 {
                        1.9
                    } else {
                        2.3
                    };
                    // Exact local helix axis from two interior outward radials (g_a x g_b is
                    // strictly parallel to the cylinder axis with zero chord-tilt error!).
                    let axis0 = if h1 >= h0 + 3 {
                        v3_normalize(v3_cross(guides[h0 + 1], guides[h0 + 2]))
                    } else {
                        v3_normalize(v3_sub(raw_ca[h1], raw_ca[h0]))
                    };
                    let c_next = v3_sub(raw_ca[h0 + 1], v3_scale(guides[h0 + 1], r_hel));
                    let mut raw0 = v3_sub(raw_ca[h0], c_next);
                    if let Some(ax) = axis0 {
                        raw0 = v3_sub(raw0, v3_scale(ax, v3_dot(raw0, ax)));
                    }
                    let p0 = v3_sub(raw0, v3_scale(tangents[h0], v3_dot(raw0, tangents[h0])));
                    if let Some(g0) = v3_normalize(p0) {
                        guides[h0] = g0;
                    }
                    let axis1 = if h1 >= h0 + 3 {
                        v3_normalize(v3_cross(guides[h1 - 2], guides[h1 - 1]))
                    } else {
                        v3_normalize(v3_sub(raw_ca[h1], raw_ca[h0]))
                    };
                    let c_prev = v3_sub(raw_ca[h1 - 1], v3_scale(guides[h1 - 1], r_hel));
                    let mut raw1 = v3_sub(raw_ca[h1], c_prev);
                    if let Some(ax) = axis1 {
                        raw1 = v3_sub(raw1, v3_scale(ax, v3_dot(raw1, ax)));
                    }
                    let p1 = v3_sub(raw1, v3_scale(tangents[h1], v3_dot(raw1, tangents[h1])));
                    if let Some(g1) = v3_normalize(p1) {
                        guides[h1] = g1;
                    }
                }
            } else if structure.residues[run[idx]].ss == SecondaryStructure::BetaStrand {
                let s0 = idx;
                while idx + 1 < m
                    && structure.residues[run[idx + 1]].ss == SecondaryStructure::BetaStrand
                {
                    idx += 1;
                }
                let s1 = idx;
                if s1 >= s0 + 2 {
                    let orig = guides[s0..=s1].to_vec();
                    for k in (s0 + 1)..s1 {
                        let lo = k - s0;
                        let avg = v3_add(
                            v3_scale(orig[lo - 1], 0.25),
                            v3_add(v3_scale(orig[lo], 0.50), v3_scale(orig[lo + 1], 0.25)),
                        );
                        let proj = v3_sub(avg, v3_scale(tangents[k], v3_dot(avg, tangents[k])));
                        if let Some(g) = v3_normalize(proj) {
                            guides[k] = g;
                        }
                    }
                }
            }
            idx += 1;
        }
    }

    // Evaluate Catmull-Rom samples with exact cylindrical normals in helices,
    // sheet-locked normals in beta-strands, and Bishop parallel transport in coils.
    let total_samples = (m - 1) * subdiv + 1;
    let mut samples: Vec<BackboneSample> = Vec::with_capacity(total_samples);

    let mut cur_t = [1.0, 0.0, 0.0];
    let mut cur_n = [0.0, 1.0, 0.0];

    for seg in 0..(m - 1) {
        let p0 = ctrl_ca[seg.saturating_sub(1)];
        let p1 = ctrl_ca[seg];
        let p2 = ctrl_ca[seg + 1];
        let p3 = ctrl_ca[(seg + 2).min(m - 1)];

        let res1 = &structure.residues[run[seg]];
        let res2 = &structure.residues[run[seg + 1]];
        let g1 = guides[seg];
        let g2 = guides[seg + 1];

        let both_helix = !is_nucleic && res1.ss.is_helix() && res2.ss.is_helix();
        let both_strand = !is_nucleic
            && res1.ss == SecondaryStructure::BetaStrand
            && res2.ss == SecondaryStructure::BetaStrand;
        let w1 = base_half_width(res1, spec.style);
        let w2 = base_half_width(res2, spec.style);
        let is_arrow_seg = !is_nucleic
            && strand_end[seg + 1]
            && res1.ss == SecondaryStructure::BetaStrand;

        let steps = if seg + 1 == m - 1 { subdiv + 1 } else { subdiv };
        for s in 0..steps {
            let u = s as f64 / subdiv as f64;
            let (pos, deriv) = catmull_rom_eval(p0, p1, p2, p3, u);
            let t_hat = v3_normalize(deriv).unwrap_or(cur_t);

            let n_hat = if both_helix {
                // Exact outward radial normal slerped along the ~100° helical step —
                // zero 180° flips and zero Bishop torsion drift!
                let g_interp = slerp_unit(g1, g2, u);
                let g_proj = v3_sub(g_interp, v3_scale(t_hat, v3_dot(g_interp, t_hat)));
                v3_normalize(g_proj).unwrap_or_else(|| any_orthogonal(t_hat))
            } else if both_strand {
                // Exact sheet-plane normal: b_hat = t_hat x n_hat lies flat along ±(C=O) in sheet plane.
                let g_interp = slerp_unit(g1, g2, u);
                let g_proj = v3_sub(g_interp, v3_scale(t_hat, v3_dot(g_interp, t_hat)));
                v3_normalize(g_proj).unwrap_or_else(|| any_orthogonal(t_hat))
            } else if !is_nucleic && (res1.ss.is_helix() || res2.ss.is_helix()) {
                // Transition between helix and coil/strand: lock strictly onto the helix's
                // outward radial normal so helix cap samples never flip front/back shading!
                let hel_g = if res1.ss.is_helix() { g1 } else { g2 };
                let g_proj = v3_sub(hel_g, v3_scale(t_hat, v3_dot(hel_g, t_hat)));
                v3_normalize(g_proj).unwrap_or_else(|| any_orthogonal(t_hat))
            } else {
                // Coil / nucleic-acid / strand-coil transition: Bishop parallel transport
                let gb = if v3_dot(g1, g2) < 0.0 {
                    v3_scale(g2, -1.0)
                } else {
                    g2
                };
                let g_interp = v3_add(v3_scale(g1, 1.0 - u), v3_scale(gb, u));
                let g_proj = v3_sub(g_interp, v3_scale(t_hat, v3_dot(g_interp, t_hat)));
                let g_hat = v3_normalize(g_proj);

                if samples.is_empty() {
                    g_hat.unwrap_or_else(|| any_orthogonal(t_hat))
                } else {
                    let transported = parallel_transport(cur_n, cur_t, t_hat);
                    let mut n = v3_normalize(v3_sub(
                        transported,
                        v3_scale(t_hat, v3_dot(transported, t_hat)),
                    ))
                    .unwrap_or_else(|| any_orthogonal(t_hat));

                    if let Some(mut g) = g_hat {
                        if v3_dot(n, g) < 0.0 {
                            g = v3_scale(g, -1.0);
                        }
                        let blended = v3_add(v3_scale(n, 0.72), v3_scale(g, 0.28));
                        let b_proj = v3_sub(blended, v3_scale(t_hat, v3_dot(blended, t_hat)));
                        if let Some(nb) = v3_normalize(b_proj) {
                            n = nb;
                        }
                    }
                    n
                }
            };

            let b_hat =
                v3_normalize(v3_cross(t_hat, n_hat)).unwrap_or_else(|| any_orthogonal(t_hat));
            cur_t = t_hat;
            cur_n = n_hat;

            // Nearest residue ownership for SS, color, and anchor linkage
            let local_i = if u < 0.5 { seg } else { seg + 1 };
            let res_idx = run[local_i];
            let res = &structure.residues[res_idx];
            let base_color = residue_base_color(res, spec.color_mode, spec.cvd_safe);

            // Ribbon half-width in Angstroms (flat-shoulder arrowhead + smooth SS width taper)
            let (half_width, is_arrowhead) = match spec.style {
                ProteinRenderStyle::BackboneTube => (w1 * (1.0 - u) + w2 * u, false),
                _ => {
                    if is_arrow_seg {
                        // Crisp arrowhead peaking right at shoulder u=0.0 so even low subdivisions
                        // (e.g. subdiv=6) hit the full barb flare and taper cleanly to the tip.
                        let w = 1.85 * (1.0 - u).max(0.03);
                        (w, true)
                    } else {
                        (w1 * (1.0 - u) + w2 * u, false)
                    }
                }
            };

            samples.push(BackboneSample {
                pos,
                tangent: t_hat,
                normal: n_hat,
                binormal: b_hat,
                ss: res.ss,
                is_nucleic,
                half_width,
                residue_idx: res_idx,
                chain_id: res.chain_id.clone(),
                residue_seq: res.seq_num,
                base_color,
                is_arrowhead,
            });
        }
    }

    samples
}

// ---------------------------------------------------------------------------
// 2D Ribbon Quad Geometry, Exact Crossing Splitting & Topological Depth Sort
// ---------------------------------------------------------------------------

/// Perspective-correct 2-point depth interpolation: interpolates `1 / (d - z)` linearly
/// in screen space when `persp_dist = Some(d)`, or `z` linearly under orthographic projection.
#[inline]
fn interp_z_2(za: f64, zb: f64, t: f64, persp_dist: Option<f64>) -> f64 {
    match persp_dist {
        Some(d) => {
            let da = (d - za).max(0.25 * d);
            let db = (d - zb).max(0.25 * d);
            let inv = (1.0 - t) / da + t / db;
            if inv > 1e-12 && inv.is_finite() {
                d - 1.0 / inv
            } else {
                za + (zb - za) * t
            }
        }
        None => za + (zb - za) * t,
    }
}

/// Perspective-correct 3-point barycentric depth interpolation.
#[inline]
fn interp_z_3(
    za: f64,
    zb: f64,
    zc: f64,
    w1: f64,
    w2: f64,
    w3: f64,
    persp_dist: Option<f64>,
) -> f64 {
    match persp_dist {
        Some(d) => {
            let da = (d - za).max(0.25 * d);
            let db = (d - zb).max(0.25 * d);
            let dc = (d - zc).max(0.25 * d);
            let inv = w1 / da + w2 / db + w3 / dc;
            if inv > 1e-12 && inv.is_finite() {
                d - 1.0 / inv
            } else {
                w1 * za + w2 * zb + w3 * zc
            }
        }
        None => w1 * za + w2 * zb + w3 * zc,
    }
}

#[derive(Debug, Clone)]
struct RibbonQuad {
    /// 2D polygon vertices in mm: `[p0_l, p0_r, p1_r, p1_l]`.
    p0_l: Point,
    p0_r: Point,
    p1_r: Point,
    p1_l: Point,
    /// Camera-space Z depths at each corner (larger = closer to viewer).
    z0_l: f64,
    z0_r: f64,
    z1_r: f64,
    z1_l: f64,
    /// Chain-segment identity & monotonic sub-index for adjacency exclusion.
    seg_group: usize,
    u_start: f64,
    u_end: f64,
    /// Visual attributes.
    fill: Rgb,
    stroke: Rgb,
    stroke_width_mm: f64,
    token: &'static str,
    chain_id: String,
    residue_seq: i32,
    residue_idx: usize,
    /// Split recursion depth (prevents unbounded subdivision).
    split_depth: u8,
    /// Outer silhouette edge flags (never stroke internal subdivision seams!).
    draw_left_edge: bool,
    draw_right_edge: bool,
    draw_start_cap: bool,
    draw_end_cap: bool,
    /// Longitudinal bleed flags to prevent anti-aliasing hairline seams between filled quads.
    bleed_start: bool,
    bleed_end: bool,
}

impl RibbonQuad {
    #[inline]
    fn z_mean(&self) -> f64 {
        0.25 * (self.z0_l + self.z0_r + self.z1_r + self.z1_l)
    }

    #[inline]
    fn z_range(&self) -> (f64, f64) {
        let lo = self.z0_l.min(self.z0_r).min(self.z1_r).min(self.z1_l);
        let hi = self.z0_l.max(self.z0_r).max(self.z1_r).max(self.z1_l);
        (lo, hi)
    }

    #[inline]
    fn aabb(&self) -> (f64, f64, f64, f64) {
        let xs = [self.p0_l.x, self.p0_r.x, self.p1_r.x, self.p1_l.x];
        let ys = [self.p0_l.y, self.p0_r.y, self.p1_r.y, self.p1_l.y];
        (
            xs[0].min(xs[1]).min(xs[2]).min(xs[3]),
            ys[0].min(ys[1]).min(ys[2]).min(ys[3]),
            xs[0].max(xs[1]).max(xs[2]).max(xs[3]),
            ys[0].max(ys[1]).max(ys[2]).max(ys[3]),
        )
    }

    /// Return the 4 vertices oriented counter-clockwise in 2D (for convex polygon clipping).
    fn ccw_poly(&self) -> [Point; 4] {
        let pts = [self.p0_l, self.p0_r, self.p1_r, self.p1_l];
        if poly_signed_area(&pts) >= 0.0 {
            pts
        } else {
            [self.p0_l, self.p1_l, self.p1_r, self.p0_r]
        }
    }

    /// Exact perspective-aware Z depth at a 2D point `p` inside this quad.
    fn depth_at(&self, p: Point, persp_dist: Option<f64>) -> f64 {
        if let Some(z) = tri_interp_z(
            p,
            self.p0_l,
            self.p0_r,
            self.p1_r,
            self.z0_l,
            self.z0_r,
            self.z1_r,
            persp_dist,
        ) {
            return z;
        }
        if let Some(z) = tri_interp_z(
            p,
            self.p0_l,
            self.p1_r,
            self.p1_l,
            self.z0_l,
            self.z1_r,
            self.z1_l,
            persp_dist,
        ) {
            return z;
        }
        // Fallback: closest-parameter projection along centerline
        let c0 = Point::new(
            0.5 * (self.p0_l.x + self.p0_r.x),
            0.5 * (self.p0_l.y + self.p0_r.y),
        );
        let c1 = Point::new(
            0.5 * (self.p1_l.x + self.p1_r.x),
            0.5 * (self.p1_l.y + self.p1_r.y),
        );
        let dx = c1.x - c0.x;
        let dy = c1.y - c0.y;
        let len2 = dx * dx + dy * dy;
        let t = if len2 > 1e-12 {
            (((p.x - c0.x) * dx + (p.y - c0.y) * dy) / len2).clamp(0.0, 1.0)
        } else {
            0.5
        };
        let z0 = interp_z_2(self.z0_l, self.z0_r, 0.5, persp_dist);
        let z1 = interp_z_2(self.z1_l, self.z1_r, 0.5, persp_dist);
        interp_z_2(z0, z1, t, persp_dist)
    }

    /// Split this quad along centerline parameter `t in (0.10, 0.90)` into two sub-quads.
    fn split_u(&self, t: f64, persp_dist: Option<f64>) -> (RibbonQuad, RibbonQuad) {
        let t = t.clamp(0.10, 0.90);
        let lerp_p = |a: Point, b: Point| Point::new(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t);
        let pm_l = lerp_p(self.p0_l, self.p1_l);
        let pm_r = lerp_p(self.p0_r, self.p1_r);
        let zm_l = interp_z_2(self.z0_l, self.z1_l, t, persp_dist);
        let zm_r = interp_z_2(self.z0_r, self.z1_r, t, persp_dist);
        let u_mid = self.u_start + (self.u_end - self.u_start) * t;

        let mut q1 = self.clone();
        q1.p1_l = pm_l;
        q1.p1_r = pm_r;
        q1.z1_l = zm_l;
        q1.z1_r = zm_r;
        q1.u_end = u_mid;
        q1.draw_end_cap = false;
        q1.bleed_end = true;
        q1.split_depth = self.split_depth.saturating_add(1);

        let mut q2 = self.clone();
        q2.p0_l = pm_l;
        q2.p0_r = pm_r;
        q2.z0_l = zm_l;
        q2.z0_r = zm_r;
        q2.u_start = u_mid;
        q2.draw_start_cap = false;
        q2.bleed_start = true;
        q2.split_depth = self.split_depth.saturating_add(1);

        (q1, q2)
    }

    /// Split this quad across ribbon width parameter `s in (0.10, 0.90)` into left/right sub-strips.
    fn split_v(&self, s: f64, persp_dist: Option<f64>) -> (RibbonQuad, RibbonQuad) {
        let s = s.clamp(0.10, 0.90);
        let lerp_p = |a: Point, b: Point| Point::new(a.x + (b.x - a.x) * s, a.y + (b.y - a.y) * s);
        let p0_m = lerp_p(self.p0_l, self.p0_r);
        let p1_m = lerp_p(self.p1_l, self.p1_r);
        let z0_m = interp_z_2(self.z0_l, self.z0_r, s, persp_dist);
        let z1_m = interp_z_2(self.z1_l, self.z1_r, s, persp_dist);

        let mut q_left = self.clone();
        q_left.p0_r = p0_m;
        q_left.p1_r = p1_m;
        q_left.z0_r = z0_m;
        q_left.z1_r = z1_m;
        q_left.draw_right_edge = false;
        q_left.split_depth = self.split_depth.saturating_add(1);

        let mut q_right = self.clone();
        q_right.p0_l = p0_m;
        q_right.p1_l = p1_m;
        q_right.z0_l = z0_m;
        q_right.z1_l = z1_m;
        q_right.draw_left_edge = false;
        q_right.split_depth = self.split_depth.saturating_add(1);

        (q_left, q_right)
    }

    #[inline]
    fn z_span_u(&self) -> f64 {
        (0.5 * (self.z1_l + self.z1_r) - 0.5 * (self.z0_l + self.z0_r)).abs()
    }

    #[inline]
    fn z_span_v(&self) -> f64 {
        (0.5 * (self.z0_r + self.z1_r) - 0.5 * (self.z0_l + self.z1_l)).abs()
    }

    fn is_adjacent_to(&self, other: &RibbonQuad) -> bool {
        if self.seg_group != other.seg_group {
            return false;
        }
        let gap = (self.u_start - other.u_end)
            .max(other.u_start - self.u_end);
        gap < 1.05
    }

    /// Emit fill-only interior polygon (`stroke: None`, eliminating railroad-tie cross-seams!)
    /// followed by crisp outer longitudinal silhouette strokes (and end caps where applicable).
    fn emit_vector_shapes(
        &self,
        viewport_w_mm: f64,
        viewport_h_mm: f64,
        out: &mut Vec<ProteinVectorShape>,
    ) {
        let raw_pts = [self.p0_l, self.p0_r, self.p1_r, self.p1_l];
        let z_mean = self.z_mean();
        if !raw_pts.iter().all(|p| p.x.is_finite() && p.y.is_finite())
            || !z_mean.is_finite()
            || !self.stroke_width_mm.is_finite()
        {
            return;
        }

        // Apply tiny longitudinal bleed (+/-0.018 mm) on interior seams of quads so
        // adjacent stroke="none" fills never show anti-aliasing hairlines.
        let mut f0_l = self.p0_l;
        let mut f0_r = self.p0_r;
        let mut f1_r = self.p1_r;
        let mut f1_l = self.p1_l;
        let bleed: f64 = 0.018;
        let clamp_pt = |p: Point| {
            Point::new(
                p.x.clamp(0.0, viewport_w_mm),
                p.y.clamp(0.0, viewport_h_mm),
            )
        };
        if self.bleed_start {
            let dl = self.p0_l - self.p1_l;
            let len_l = dl.hypot();
            if len_l > 0.05 {
                let b = bleed.min(0.15 * len_l);
                f0_l = clamp_pt(self.p0_l + dl * (b / len_l));
            }
            let dr = self.p0_r - self.p1_r;
            let len_r = dr.hypot();
            if len_r > 0.05 {
                let b = bleed.min(0.15 * len_r);
                f0_r = clamp_pt(self.p0_r + dr * (b / len_r));
            }
        }
        if self.bleed_end {
            let dl = self.p1_l - self.p0_l;
            let len_l = dl.hypot();
            if len_l > 0.05 {
                let b = bleed.min(0.15 * len_l);
                f1_l = clamp_pt(self.p1_l + dl * (b / len_l));
            }
            let dr = self.p1_r - self.p0_r;
            let len_r = dr.hypot();
            if len_r > 0.05 {
                let b = bleed.min(0.15 * len_r);
                f1_r = clamp_pt(self.p1_r + dr * (b / len_r));
            }
        }

        // Deduplicate consecutive coinciding vertices (for triangles produced from concave splits)
        let bled_candidates = [f0_l, f0_r, f1_r, f1_l];
        let mut poly: Vec<Point> = Vec::with_capacity(4);
        let use_bled = is_strictly_convex_quad(&bled_candidates)
            && seg_intersect_params(f0_l, f0_r, f1_l, f1_r).is_none()
            && seg_intersect_params(f0_l, f1_l, f0_r, f1_r).is_none();
        let candidates = if use_bled { bled_candidates } else { raw_pts };
        for &p in &candidates {
            if poly.last().is_none_or(|&prev| prev.distance(p) > 1e-6) {
                poly.push(p);
            }
        }
        if poly.len() > 2 && poly.first().unwrap().distance(*poly.last().unwrap()) <= 1e-6 {
            poly.pop();
        }
        if poly.len() < 3 || poly_signed_area(&poly).abs() < 1e-9 {
            return;
        }

        let mut fill_path = BezPath::new();
        fill_path.move_to(poly[0]);
        for &p in &poly[1..] {
            fill_path.line_to(p);
        }
        fill_path.close_path();
        let svg_d = PathData::from_bez(&fill_path).to_svg_d();
        out.push(ProteinVectorShape {
            path: fill_path,
            svg_d,
            fill: Some(self.fill.to_hex()),
            fill_opacity: 1.0,
            stroke: None,
            stroke_width_mm: 0.0,
            z_depth: z_mean,
            token: self.token.to_string(),
            chain_id: Some(self.chain_id.clone()),
            residue_seq: Some(self.residue_seq),
        });

        // Emit outer longitudinal silhouette edges & end-caps only (no cross-seams!)
        if self.stroke_width_mm > 0.0 {
            let stroke_hex = self.stroke.to_hex();
            let mut emit_edge = |a: Point, b: Point| {
                if a.distance(b) > 1e-4 {
                    let mut p = BezPath::new();
                    p.move_to(a);
                    p.line_to(b);
                    let d = PathData::from_bez(&p).to_svg_d();
                    out.push(ProteinVectorShape {
                        path: p,
                        svg_d: d,
                        fill: None,
                        fill_opacity: 0.0,
                        stroke: Some(stroke_hex.clone()),
                        stroke_width_mm: self.stroke_width_mm,
                        z_depth: z_mean,
                        token: self.token.to_string(),
                        chain_id: Some(self.chain_id.clone()),
                        residue_seq: Some(self.residue_seq),
                    });
                }
            };
            if self.draw_left_edge {
                emit_edge(self.p0_l, self.p1_l);
            }
            if self.draw_right_edge {
                emit_edge(self.p0_r, self.p1_r);
            }
            if self.draw_start_cap {
                emit_edge(self.p0_l, self.p0_r);
            }
            if self.draw_end_cap {
                emit_edge(self.p1_l, self.p1_r);
            }
        }
    }
}

fn is_strictly_convex_quad(pts: &[Point; 4]) -> bool {
    let area = poly_signed_area(pts);
    if area.abs() < 1e-8 {
        return false;
    }
    let sgn = area.signum();
    for i in 0..4 {
        let a = pts[(i + 3) % 4];
        let b = pts[i];
        let c = pts[(i + 1) % 4];
        if cross2(a, b, c) * sgn < -1e-9 {
            return false;
        }
    }
    true
}

/// Resolve any bowtie (longitudinal crossing), transverse-edge crossing, or concave reflex
/// quad into strictly convex non-self-intersecting quads/triangles.
fn push_convex_ribbon_quads(
    mut q: RibbonQuad,
    persp_dist: Option<f64>,
    out: &mut Vec<RibbonQuad>,
) {
    // 1. Longitudinal crossing (bowtie twist): split cleanly at crossing parameter
    if q.split_depth < 3 {
        if let Some((t_cross, _)) = seg_intersect_params(q.p0_l, q.p1_l, q.p0_r, q.p1_r) {
            let (qa, qb) = q.split_u(t_cross, persp_dist);
            push_convex_ribbon_quads(qa, persp_dist, out);
            push_convex_ribbon_quads(qb, persp_dist, out);
            return;
        }
    }

    // 2. Transverse crossing (inner curve edge folded backward so (p0_l,p0_r) crosses (p1_l,p1_r)):
    //    clamp the folded inner edge to the exact intersection point, yielding a clean convex wedge.
    if let Some((s0, _s1)) = seg_intersect_params(q.p0_l, q.p0_r, q.p1_l, q.p1_r) {
        let px = Point::new(
            q.p0_l.x + (q.p0_r.x - q.p0_l.x) * s0,
            q.p0_l.y + (q.p0_r.y - q.p0_l.y) * s0,
        );
        let zx = interp_z_2(q.z0_l, q.z0_r, s0, persp_dist);
        if s0 < 0.5 {
            // Left edge folded
            q.p0_l = px;
            q.p1_l = px;
            q.z0_l = zx;
            q.z1_l = zx;
            q.draw_left_edge = false;
        } else {
            // Right edge folded
            q.p0_r = px;
            q.p1_r = px;
            q.z0_r = zx;
            q.z1_r = zx;
            q.draw_right_edge = false;
        }
    }

    let pts = [q.p0_l, q.p0_r, q.p1_r, q.p1_l];
    let zs = [q.z0_l, q.z0_r, q.z1_r, q.z1_l];
    let area = poly_signed_area(&pts);
    if area.abs() < 1e-8 {
        return;
    }

    // 3. Check strict convexity: all 4 vertex turns must agree in sign with `area`
    let sgn = if area > 0.0 { 1.0 } else { -1.0 };
    let mut reflex_idx: Option<usize> = None;
    for i in 0..4 {
        let a = pts[(i + 3) % 4];
        let b = pts[i];
        let c = pts[(i + 1) % 4];
        if cross2(a, b, c) * sgn < -1e-9 {
            reflex_idx = Some(i);
            break;
        }
    }

    let Some(r) = reflex_idx else {
        out.push(q);
        return;
    };

    // Split concave quad along the interior diagonal (r, r+2) into two strictly convex triangles!
    // Each edge index e in 0..4 corresponds to:
    //   0: (p0_l -> p0_r) [start_cap]
    //   1: (p0_r -> p1_r) [right_edge]
    //   2: (p1_r -> p1_l) [end_cap]
    //   3: (p1_l -> p0_l) [left_edge]
    let edge_flags = [q.draw_start_cap, q.draw_right_edge, q.draw_end_cap, q.draw_left_edge];
    let i0 = r;
    let i1 = (r + 1) % 4;
    let i2 = (r + 2) % 4;
    let i3 = (r + 3) % 4;

    // Triangle A: (i0, i1, i2) -> edges: (i0->i1) is edge_flags[i0], (i1->i2) is edge_flags[i1], diagonal (i2->i0) is unstroked
    let mut ta = q.clone();
    ta.p0_l = pts[i0];
    ta.p0_r = pts[i1];
    ta.p1_r = pts[i2];
    ta.p1_l = pts[i2];
    ta.z0_l = zs[i0];
    ta.z0_r = zs[i1];
    ta.z1_r = zs[i2];
    ta.z1_l = zs[i2];
    ta.draw_start_cap = edge_flags[i0];
    ta.draw_right_edge = edge_flags[i1];
    ta.draw_end_cap = false;
    ta.draw_left_edge = false;
    ta.bleed_start = false;
    ta.bleed_end = false;

    // Triangle B: (i0, i2, i3) -> diagonal (i0->i2) unstroked, (i2->i3) is edge_flags[i2], (i3->i0) is edge_flags[i3]
    let mut tb = q;
    tb.p0_l = pts[i0];
    tb.p0_r = pts[i2];
    tb.p1_r = pts[i3];
    tb.p1_l = pts[i3];
    tb.z0_l = zs[i0];
    tb.z0_r = zs[i2];
    tb.z1_r = zs[i3];
    tb.z1_l = zs[i3];
    tb.draw_start_cap = false;
    tb.draw_right_edge = edge_flags[i2];
    tb.draw_end_cap = false;
    tb.draw_left_edge = edge_flags[i3];
    tb.bleed_start = false;
    tb.bleed_end = false;

    if poly_signed_area(&[ta.p0_l, ta.p0_r, ta.p1_r]).abs() >= 1e-8 {
        out.push(ta);
    }
    if poly_signed_area(&[tb.p0_l, tb.p0_r, tb.p1_r]).abs() >= 1e-8 {
        out.push(tb);
    }
}

#[inline]
fn cross2(a: Point, b: Point, c: Point) -> f64 {
    (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)
}

fn poly_signed_area(pts: &[Point]) -> f64 {
    if pts.len() < 3 {
        return 0.0;
    }
    let mut sum = 0.0;
    for i in 0..pts.len() {
        let a = pts[i];
        let b = pts[(i + 1) % pts.len()];
        sum += a.x * b.y - b.x * a.y;
    }
    0.5 * sum
}

fn poly_centroid(pts: &[Point]) -> Point {
    let mut sx = 0.0;
    let mut sy = 0.0;
    let inv = 1.0 / pts.len().max(1) as f64;
    for p in pts {
        sx += p.x;
        sy += p.y;
    }
    Point::new(sx * inv, sy * inv)
}

#[allow(clippy::too_many_arguments)]
fn tri_interp_z(
    p: Point,
    a: Point,
    b: Point,
    c: Point,
    za: f64,
    zb: f64,
    zc: f64,
    persp_dist: Option<f64>,
) -> Option<f64> {
    let denom = (b.y - c.y) * (a.x - c.x) + (c.x - b.x) * (a.y - c.y);
    if denom.abs() < 1e-12 {
        return None;
    }
    let w1 = ((b.y - c.y) * (p.x - c.x) + (c.x - b.x) * (p.y - c.y)) / denom;
    let w2 = ((c.y - a.y) * (p.x - c.x) + (a.x - c.x) * (p.y - c.y)) / denom;
    let w3 = 1.0 - w1 - w2;
    if w1 >= -1e-4 && w2 >= -1e-4 && w3 >= -1e-4 {
        Some(interp_z_3(za, zb, zc, w1, w2, w3, persp_dist))
    } else {
        None
    }
}

/// Exact 2D segment-segment intersection parameter `(t, u)` in `(0, 1)^2`.
fn seg_intersect_params(a0: Point, a1: Point, b0: Point, b1: Point) -> Option<(f64, f64)> {
    let r = (a1.x - a0.x, a1.y - a0.y);
    let s = (b1.x - b0.x, b1.y - b0.y);
    let denom = r.0 * s.1 - r.1 * s.0;
    if denom.abs() < 1e-12 {
        return None;
    }
    let qp = (b0.x - a0.x, b0.y - a0.y);
    let t = (qp.0 * s.1 - qp.1 * s.0) / denom;
    let u = (qp.0 * r.1 - qp.1 * r.0) / denom;
    if t > 1e-5 && t < 1.0 - 1e-5 && u > 1e-5 && u < 1.0 - 1e-5 {
        Some((t, u))
    } else {
        None
    }
}

/// Sutherland-Hodgman clipping of convex polygon `subject` against CCW convex polygon `clip`.
pub(crate) fn clip_convex_polys(subject: &[Point], clip: &[Point]) -> Vec<Point> {
    let mut output = subject.to_vec();
    for i in 0..clip.len() {
        if output.is_empty() {
            break;
        }
        let cp1 = clip[i];
        let cp2 = clip[(i + 1) % clip.len()];
        let input = std::mem::take(&mut output);
        let mut s = *input.last().unwrap();
        for &e in &input {
            let e_in = cross2(cp1, cp2, e) >= -1e-9;
            let s_in = cross2(cp1, cp2, s) >= -1e-9;
            if e_in {
                if !s_in {
                    if let Some(inter) = line_intersect(s, e, cp1, cp2) {
                        output.push(inter);
                    }
                }
                output.push(e);
            } else if s_in {
                if let Some(inter) = line_intersect(s, e, cp1, cp2) {
                    output.push(inter);
                }
            }
            s = e;
        }
    }
    output
}

fn line_intersect(a: Point, b: Point, c: Point, d: Point) -> Option<Point> {
    let a1 = b.y - a.y;
    let b1 = a.x - b.x;
    let c1 = a1 * a.x + b1 * a.y;
    let a2 = d.y - c.y;
    let b2 = c.x - d.x;
    let c2 = a2 * c.x + b2 * c.y;
    let det = a1 * b2 - a2 * b1;
    if det.abs() < 1e-12 {
        return None;
    }
    Some(Point::new((b2 * c1 - b1 * c2) / det, (a1 * c2 - a2 * c1) / det))
}

#[inline]
fn aabb_overlap(a: (f64, f64, f64, f64), b: (f64, f64, f64, f64)) -> bool {
    a.0 <= b.2 && a.2 >= b.0 && a.1 <= b.3 && a.3 >= b.1
}

/// Maximum coordinate magnitude allowed in 2D/3D spatial hash grids.
const MAX_GRID_COORD: f64 = 1e7;

#[inline]
fn clamp_grid_idx(v: f64) -> i32 {
    v.floor()
        .clamp((i32::MIN + 2) as f64, (i32::MAX - 2) as f64) as i32
}

/// Find candidate overlapping pairs using a uniform 2D spatial grid whose cell size
/// adapts to quad extents so high zoom never explodes grid buckets.
fn find_aabb_overlap_pairs(aabbs: &[(f64, f64, f64, f64)], cell_size: f64) -> Vec<(usize, usize)> {
    let mut max_extent = 0.0_f64;
    for &(x0, y0, x1, y1) in aabbs {
        if x0.is_finite()
            && y0.is_finite()
            && x1.is_finite()
            && y1.is_finite()
            && x0.abs() <= MAX_GRID_COORD
            && y0.abs() <= MAX_GRID_COORD
            && x1.abs() <= MAX_GRID_COORD
            && y1.abs() <= MAX_GRID_COORD
        {
            max_extent = max_extent.max((x1 - x0).abs()).max((y1 - y0).abs());
        }
    }
    let cs = cell_size.max(max_extent * 0.25).max(0.5);
    let mut grid: HashMap<(i32, i32), Vec<usize>> = HashMap::with_capacity(aabbs.len() * 2);
    for (idx, &(x0, y0, x1, y1)) in aabbs.iter().enumerate() {
        if !(x0.is_finite()
            && y0.is_finite()
            && x1.is_finite()
            && y1.is_finite()
            && x0.abs() <= MAX_GRID_COORD
            && y0.abs() <= MAX_GRID_COORD
            && x1.abs() <= MAX_GRID_COORD
            && y1.abs() <= MAX_GRID_COORD)
        {
            continue;
        }
        let gx0 = clamp_grid_idx(x0 / cs);
        let gy0 = clamp_grid_idx(y0 / cs);
        let gx1 = clamp_grid_idx(x1 / cs).min(gx0.saturating_add(16));
        let gy1 = clamp_grid_idx(y1 / cs).min(gy0.saturating_add(16));
        for gx in gx0..=gx1 {
            for gy in gy0..=gy1 {
                grid.entry((gx, gy)).or_default().push(idx);
            }
        }
    }
    let mut pairs: Vec<(usize, usize)> = Vec::new();
    for bucket in grid.values() {
        let len = bucket.len();
        for a in 0..len {
            let i = bucket[a];
            for &j in &bucket[(a + 1)..len] {
                let (lo, hi) = if i < j { (i, j) } else { (j, i) };
                if aabb_overlap(aabbs[lo], aabbs[hi]) {
                    pairs.push((lo, hi));
                }
            }
        }
    }
    pairs.sort_unstable();
    pairs.dedup();
    pairs
}

/// Split crossing quads whose depth ordering changes across an overlap or disagrees
/// with `z_mean`, then topologically order all quads back-to-front with zero Z-inversions.
fn split_and_sort_quads(
    mut quads: Vec<RibbonQuad>,
    viewport_w: f64,
    viewport_h: f64,
    persp_dist: Option<f64>,
) -> (Vec<RibbonQuad>, usize) {
    #[derive(Clone, Copy)]
    enum SplitChoice {
        U(f64),
        V(f64),
    }

    let mut crossing_splits = 0usize;
    let max_quads = quads.len().saturating_mul(4).clamp(4_096, 120_000);
    let viewport_area = (viewport_w * viewport_h).max(1.0);
    let viewport_min = viewport_w.min(viewport_h).max(1.0);

    // Up to 8 biaxial (u along length, v across width) refinement passes to eliminate
    // depth-order ambiguities and width-tilt Z-inversions at 2D crossings, capped safely
    // to prevent exponential split blowup on huge cryo-EM stacks.
    for _pass in 0..8 {
        if quads.len() >= max_quads {
            break;
        }
        let cell_size = ((viewport_area / quads.len().max(1) as f64).sqrt() * 2.0)
            .clamp(0.5, (viewport_min / 6.0).max(1.0));
        let aabbs: Vec<(f64, f64, f64, f64)> = quads.iter().map(RibbonQuad::aabb).collect();
        let pairs = find_aabb_overlap_pairs(&aabbs, cell_size);
        let mut split_plan: HashMap<usize, SplitChoice> = HashMap::new();
        let remaining_budget = max_quads.saturating_sub(quads.len());

        for (i, j) in pairs {
            if split_plan.len() >= remaining_budget {
                break;
            }
            let qi = &quads[i];
            let qj = &quads[j];
            if qi.is_adjacent_to(qj) {
                continue;
            }
            let (zi_lo, zi_hi) = qi.z_range();
            let (zj_lo, zj_hi) = qj.z_range();
            // If Z intervals are strictly separated, no split needed!
            if zi_hi < zj_lo - 1e-4 || zj_hi < zi_lo - 1e-4 {
                continue;
            }

            let poly_i = qi.ccw_poly();
            let poly_j = qj.ccw_poly();
            let inter = clip_convex_polys(&poly_i, &poly_j);
            if poly_signed_area(&inter).abs() < 1e-5 {
                continue;
            }

            // Check whether z_i - z_j changes sign inside the overlap polygon, OR
            // disagrees with z_mean order.
            let mut min_dz = f64::INFINITY;
            let mut max_dz = f64::NEG_INFINITY;
            for &v in &inter {
                let dz = qi.depth_at(v, persp_dist) - qj.depth_at(v, persp_dist);
                min_dz = min_dz.min(dz);
                max_dz = max_dz.max(dz);
            }
            let c = poly_centroid(&inter);
            let dz_c = qi.depth_at(c, persp_dist) - qj.depth_at(c, persp_dist);
            let dz_mean = qi.z_mean() - qj.z_mean();

            let sign_flip = min_dz < -1e-3 && max_dz > 1e-3;
            let mean_disagrees =
                dz_c * dz_mean < -1e-5 || (dz_mean.abs() > 0.02 && dz_c * dz_mean <= 0.0);

            if sign_flip || mean_disagrees {
                let ci0 = Point::new(0.5 * (qi.p0_l.x + qi.p0_r.x), 0.5 * (qi.p0_l.y + qi.p0_r.y));
                let ci1 = Point::new(0.5 * (qi.p1_l.x + qi.p1_r.x), 0.5 * (qi.p1_l.y + qi.p1_r.y));
                let cj0 = Point::new(0.5 * (qj.p0_l.x + qj.p0_r.x), 0.5 * (qj.p0_l.y + qj.p0_r.y));
                let cj1 = Point::new(0.5 * (qj.p1_l.x + qj.p1_r.x), 0.5 * (qj.p1_l.y + qj.p1_r.y));
                let (ti, tj) = seg_intersect_params(ci0, ci1, cj0, cj1).unwrap_or((0.5, 0.5));

                if qi.split_depth < 8 && split_plan.len() < remaining_budget {
                    let choice = if qi.z_span_v() > qi.z_span_u() {
                        SplitChoice::V(0.5)
                    } else {
                        SplitChoice::U(ti)
                    };
                    split_plan.entry(i).or_insert(choice);
                }
                if qj.split_depth < 8 && split_plan.len() < remaining_budget {
                    let choice = if qj.z_span_v() > qj.z_span_u() {
                        SplitChoice::V(0.5)
                    } else {
                        SplitChoice::U(tj)
                    };
                    split_plan.entry(j).or_insert(choice);
                }
            }
        }

        if split_plan.is_empty() {
            break;
        }
        let mut next_quads = Vec::with_capacity(quads.len() + split_plan.len());
        for (idx, q) in quads.into_iter().enumerate() {
            if let Some(&choice) = split_plan.get(&idx) {
                let (a, b) = match choice {
                    SplitChoice::U(t) => q.split_u(t, persp_dist),
                    SplitChoice::V(s) => q.split_v(s, persp_dist),
                };
                next_quads.push(a);
                next_quads.push(b);
                crossing_splits += 1;
            } else {
                next_quads.push(q);
            }
        }
        quads = next_quads;
    }

    // Build exact overlap precedence DAG: edge `u -> v` means `u` is behind `v` at overlap.
    let n = quads.len();
    let cell_size = ((viewport_area / n.max(1) as f64).sqrt() * 2.0)
        .clamp(0.5, (viewport_min / 6.0).max(1.0));
    let aabbs: Vec<(f64, f64, f64, f64)> = quads.iter().map(RibbonQuad::aabb).collect();
    let pairs = find_aabb_overlap_pairs(&aabbs, cell_size);

    let mut adj: Vec<Vec<usize>> = vec![Vec::new(); n];
    let mut in_deg: Vec<usize> = vec![0; n];

    for (i, j) in pairs {
        let qi = &quads[i];
        let qj = &quads[j];
        if qi.is_adjacent_to(qj) {
            continue;
        }
        let poly_i = qi.ccw_poly();
        let poly_j = qj.ccw_poly();
        let inter = clip_convex_polys(&poly_i, &poly_j);
        if poly_signed_area(&inter).abs() < 1e-5 {
            continue;
        }
        let c = poly_centroid(&inter);
        let dz = qj.depth_at(c, persp_dist) - qi.depth_at(c, persp_dist);
        let eff_dz = if dz.abs() > 1e-5 {
            dz
        } else {
            qj.z_mean() - qi.z_mean()
        };
        if eff_dz > 0.0 {
            adj[i].push(j);
            in_deg[j] += 1;
        } else if eff_dz < 0.0 {
            adj[j].push(i);
            in_deg[i] += 1;
        }
    }

    // Deterministic Kahn's topological sort keyed by smallest z_mean first (back-to-front).
    #[derive(Copy, Clone, PartialEq)]
    struct HeapItem {
        z: f64,
        idx: usize,
    }
    impl Eq for HeapItem {}
    impl Ord for HeapItem {
        fn cmp(&self, other: &Self) -> Ordering {
            // Reverse for min-heap
            other
                .z
                .total_cmp(&self.z)
                .then_with(|| other.idx.cmp(&self.idx))
        }
    }
    impl PartialOrd for HeapItem {
        fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
            Some(self.cmp(other))
        }
    }

    let mut heap = BinaryHeap::with_capacity(n);
    for (idx, &deg) in in_deg.iter().enumerate() {
        if deg == 0 {
            heap.push(HeapItem {
                z: quads[idx].z_mean(),
                idx,
            });
        }
    }

    let mut emitted = vec![false; n];
    let mut order = Vec::with_capacity(n);

    while order.len() < n {
        if let Some(item) = heap.pop() {
            if emitted[item.idx] {
                continue;
            }
            emitted[item.idx] = true;
            order.push(item.idx);
            for &next in &adj[item.idx] {
                if !emitted[next] {
                    in_deg[next] = in_deg[next].saturating_sub(1);
                    if in_deg[next] == 0 {
                        heap.push(HeapItem {
                            z: quads[next].z_mean(),
                            idx: next,
                        });
                    }
                }
            }
        } else {
            // Cycle tie-breaker (rare degenerate 3-way interlock): pick deepest unemitted quad
            let mut best: Option<(f64, usize)> = None;
            for (idx, &is_done) in emitted.iter().enumerate() {
                if !is_done {
                    let z = quads[idx].z_mean();
                    if best.is_none_or(|(bz, bidx)| {
                        z.total_cmp(&bz)
                            .then_with(|| idx.cmp(&bidx))
                            == Ordering::Less
                    }) {
                        best = Some((z, idx));
                    }
                }
            }
            if let Some((_, idx)) = best {
                emitted[idx] = true;
                order.push(idx);
                for &next in &adj[idx] {
                    if !emitted[next] {
                        in_deg[next] = in_deg[next].saturating_sub(1);
                        if in_deg[next] == 0 {
                            heap.push(HeapItem {
                                z: quads[next].z_mean(),
                                idx: next,
                            });
                        }
                    }
                }
            } else {
                break;
            }
        }
    }

    let mut slots: Vec<Option<RibbonQuad>> = quads.into_iter().map(Some).collect();
    let sorted: Vec<RibbonQuad> = order
        .into_iter()
        .filter_map(|i| slots[i].take())
        .collect();

    (sorted, crossing_splits)
}

// ---------------------------------------------------------------------------
// Ribbon / BackboneTube / SurfaceDots Projectors
// ---------------------------------------------------------------------------

/// Output of ribbon/tube/surface projection before final assembly.
pub(crate) struct ProjectionOutput {
    pub shapes: Vec<ProteinVectorShape>,
    pub ports: Vec<ResidueAnchorPort>,
    pub crossing_splits: usize,
}

/// Project `CartoonRibbon` or `BackboneTube` style.
pub(crate) fn project_ribbon_or_tube(
    structure: &Structure,
    spec: &ProteinSpec,
    viewport_w_mm: f64,
    viewport_h_mm: f64,
) -> Result<ProjectionOutput, ProteinError> {
    let proj = ViewportProjector::new(
        &spec.camera,
        structure.bounding_radius,
        3.0,
        viewport_w_mm,
        viewport_h_mm,
        spec.margin_fraction,
    )?;

    let (segments, smoothed_centers) = build_backbone_segments(structure, spec);
    if segments.is_empty() {
        return Err(ProteinError::NoBackbone);
    }

    // Compute camera-space Z extents for Oklab depth fogging
    let mut z_min = f64::INFINITY;
    let mut z_max = f64::NEG_INFINITY;
    for seg in &segments {
        for s in seg {
            let z = proj.rotate(s.pos)[2];
            z_min = z_min.min(z);
            z_max = z_max.max(z);
        }
    }
    let z_span = (z_max - z_min).max(1e-3);
    if let Some(f) = spec.depth_fog {
        if !f.is_finite() {
            return Err(ProteinError::NonFinite("depth_fog".into()));
        }
    }
    let fog_strength = spec.depth_fog.unwrap_or(0.18).clamp(0.0, 0.85);
    let stroke_w = (0.14 * (proj.scale_mm / 1.5).clamp(0.6, 1.6)).clamp(0.08, 0.28);

    let mut quads: Vec<RibbonQuad> = Vec::new();
    let is_tube_style = spec.style == ProteinRenderStyle::BackboneTube;

    for (seg_group, seg) in segments.iter().enumerate() {
        // Precompute camera-space left/right ribbon edge points for every sample in this run
        struct SampleEdge {
            pl: Point,
            pr: Point,
            zl: f64,
            zr: f64,
            n_z: f64,
            lighting: f64,
        }
        let mut edges: Vec<SampleEdge> = Vec::with_capacity(seg.len());

        for s in seg {
            let cam_p = proj.rotate(s.pos);
            let cam_t = proj.rotate(s.tangent);
            let cam_n = proj.rotate(s.normal);
            let cam_b = proj.rotate(s.binormal);

            let use_screen_tube =
                is_tube_style || (!s.is_nucleic && s.ss == SecondaryStructure::Coil);
            let (p_left_3d, p_right_3d, n_z, lighting) = if use_screen_tube {
                // Camera-facing perpendicular so coils & backbone tubes never vanish edge-on
                let len2d = (cam_t[0] * cam_t[0] + cam_t[1] * cam_t[1]).sqrt();
                let side = if len2d > 1e-6 {
                    [-cam_t[1] / len2d, cam_t[0] / len2d, 0.0]
                } else {
                    [1.0, 0.0, 0.0]
                };
                let off = v3_scale(side, s.half_width);
                (v3_sub(cam_p, off), v3_add(cam_p, off), 1.0, 0.85)
            } else {
                // True 3D ribbon width along binormal `cam_b`, with sign-aligned minimum 2D
                // edge thickness so edge-on ribbon segments never pinch to zero width!
                let mut off = v3_scale(cam_b, s.half_width);
                let proj_w2d = (off[0] * off[0] + off[1] * off[1]).sqrt();
                let min_edge = 0.24 * s.half_width;
                if proj_w2d < min_edge {
                    let dir2d = if proj_w2d > 1e-4 {
                        [off[0] / proj_w2d, off[1] / proj_w2d, 0.0]
                    } else {
                        let len2d = (cam_t[0] * cam_t[0] + cam_t[1] * cam_t[1]).sqrt();
                        let mut side = if len2d > 1e-6 {
                            [-cam_t[1] / len2d, cam_t[0] / len2d, 0.0]
                        } else {
                            [1.0, 0.0, 0.0]
                        };
                        if side[0] * off[0] + side[1] * off[1] < 0.0 {
                            side = v3_scale(side, -1.0);
                        }
                        side
                    };
                    let boost = min_edge - proj_w2d;
                    off = v3_add(off, v3_scale(dir2d, boost));
                }
                // Soft key-light shading (light from upper-front-left)
                let light_dir = [0.25, 0.35, 0.90];
                let ndl = v3_dot(cam_n, light_dir).abs().clamp(0.0, 1.0);
                (v3_sub(cam_p, off), v3_add(cam_p, off), cam_n[2], ndl)
            };

            let (pl, _) = proj.project_cam(p_left_3d);
            let (pr, _) = proj.project_cam(p_right_3d);
            edges.push(SampleEdge {
                pl,
                pr,
                zl: p_left_3d[2],
                zr: p_right_3d[2],
                n_z,
                lighting,
            });
        }

        let last_k = seg.len().saturating_sub(2);
        for k in 0..(seg.len() - 1) {
            let s0 = &seg[k];
            let s1 = &seg[k + 1];
            let e0 = &edges[k];
            let e1 = &edges[k + 1];

            let z_mid = 0.25 * (e0.zl + e0.zr + e1.zl + e1.zr);
            let depth_t = ((z_max - z_mid) / z_span).clamp(0.0, 1.0);

            let front_face = if s0.ss.is_helix() && !s1.ss.is_helix() {
                e0.n_z >= 0.0
            } else if !s0.ss.is_helix() && s1.ss.is_helix() {
                e1.n_z >= 0.0
            } else {
                (e0.n_z + e1.n_z) >= 0.0
            };
            let light = 0.5 * (e0.lighting + e1.lighting);

            // Shade front vs back face (classic alpha-helix inner/outer shading!)
            let shaded = if is_tube_style {
                apply_depth_fog(s0.base_color, depth_t, fog_strength)
            } else if s0.is_nucleic {
                let dl = if fog_strength > 1e-6 {
                    (light - 0.55) * 0.08
                } else {
                    0.0
                };
                apply_depth_fog(s0.base_color.shade(dl), depth_t, fog_strength)
            } else if s0.ss.is_helix() {
                let dl = if front_face {
                    (light - 0.55) * 0.10
                } else {
                    -0.14
                };
                let lit = if fog_strength > 1e-6 || !front_face {
                    s0.base_color.shade(dl)
                } else {
                    s0.base_color
                };
                apply_depth_fog(lit, depth_t, fog_strength)
            } else if s0.ss == SecondaryStructure::BetaStrand {
                let dl = if fog_strength > 1e-6 {
                    (light - 0.55) * 0.08
                } else {
                    0.0
                };
                apply_depth_fog(s0.base_color.shade(dl), depth_t, fog_strength)
            } else {
                apply_depth_fog(s0.base_color, depth_t, fog_strength)
            };

            let stroke = apply_depth_fog(
                Oklab::from_rgb(shaded)
                    .lerp(Oklab::from_rgb(INK_DARK_RGB), 0.55)
                    .to_rgb(),
                depth_t,
                fog_strength * 0.7,
            );

            let token: &'static str = if s0.is_nucleic {
                if is_tube_style {
                    "protein.nucleic.backbone"
                } else {
                    "protein.nucleic.ribbon"
                }
            } else if is_tube_style {
                "protein.backbone.tube"
            } else if s0.is_arrowhead || s1.is_arrowhead {
                "protein.strand.arrowhead"
            } else {
                match s0.ss {
                    SecondaryStructure::AlphaHelix
                    | SecondaryStructure::Helix310
                    | SecondaryStructure::PiHelix => {
                        if front_face {
                            "protein.helix.front"
                        } else {
                            "protein.helix.back"
                        }
                    }
                    SecondaryStructure::BetaStrand => "protein.strand",
                    SecondaryStructure::Coil => "protein.coil",
                }
            };

            let base_quad = RibbonQuad {
                p0_l: e0.pl,
                p0_r: e0.pr,
                p1_r: e1.pr,
                p1_l: e1.pl,
                z0_l: e0.zl,
                z0_r: e0.zr,
                z1_r: e1.zr,
                z1_l: e1.zl,
                seg_group,
                u_start: k as f64,
                u_end: (k + 1) as f64,
                fill: shaded,
                stroke,
                stroke_width_mm: stroke_w,
                token,
                chain_id: s0.chain_id.clone(),
                residue_seq: s0.residue_seq,
                residue_idx: s0.residue_idx,
                split_depth: 0,
                draw_left_edge: true,
                draw_right_edge: true,
                draw_start_cap: k == 0,
                draw_end_cap: k == last_k,
                bleed_start: k > 0,
                bleed_end: k < last_k,
            };

            push_convex_ribbon_quads(base_quad, proj.persp_dist, &mut quads);
        }
    }

    // Emit crisp base-ladder stubs (C4'/P -> C1') for nucleic-acid chains in CartoonRibbon mode
    // so sgRNA/DNA complexes like 4OO8 render unmistakably as nucleic-acid ribbons with bases.
    if !is_tube_style {
        let mut base_seg_group = segments.len();
        for (ridx, res) in structure.residues.iter().enumerate() {
            if res.polymer_kind != PolymerKind::NucleicAcid {
                continue;
            }
            let (Some(bb), Some(c1p)) = (res.nucleic_backbone_pos(), res.c1p) else {
                continue;
            };
            let cam0 = proj.rotate(bb);
            let cam1 = proj.rotate(c1p);
            let d2d = [cam1[0] - cam0[0], cam1[1] - cam0[1]];
            let len2d = (d2d[0] * d2d[0] + d2d[1] * d2d[1]).sqrt();
            if len2d < 1e-4 {
                continue;
            }
            let half_w = 0.30;
            let side = [-d2d[1] / len2d * half_w, d2d[0] / len2d * half_w, 0.0];
            let p0_l3 = v3_sub(cam0, side);
            let p0_r3 = v3_add(cam0, side);
            let p1_l3 = v3_sub(cam1, side);
            let p1_r3 = v3_add(cam1, side);
            let (p0_l, _) = proj.project_cam(p0_l3);
            let (p0_r, _) = proj.project_cam(p0_r3);
            let (p1_l, _) = proj.project_cam(p1_l3);
            let (p1_r, _) = proj.project_cam(p1_r3);
            let z_mid = 0.5 * (cam0[2] + cam1[2]);
            let depth_t = ((z_max - z_mid) / z_span).clamp(0.0, 1.0);
            let base_col = residue_base_color(res, spec.color_mode, spec.cvd_safe).shade(0.08);
            let fill = apply_depth_fog(base_col, depth_t, fog_strength);
            let stroke = apply_depth_fog(
                Oklab::from_rgb(fill)
                    .lerp(Oklab::from_rgb(INK_DARK_RGB), 0.55)
                    .to_rgb(),
                depth_t,
                fog_strength * 0.7,
            );
            base_seg_group += 1;
            let q = RibbonQuad {
                p0_l,
                p0_r,
                p1_r,
                p1_l,
                z0_l: p0_l3[2],
                z0_r: p0_r3[2],
                z1_r: p1_r3[2],
                z1_l: p1_l3[2],
                seg_group: base_seg_group,
                u_start: 0.0,
                u_end: 1.0,
                fill,
                stroke,
                stroke_width_mm: stroke_w * 0.85,
                token: "protein.nucleic.base",
                chain_id: res.chain_id.clone(),
                residue_seq: res.seq_num,
                residue_idx: ridx,
                split_depth: 0,
                draw_left_edge: true,
                draw_right_edge: true,
                draw_start_cap: false,
                draw_end_cap: true,
                bleed_start: false,
                bleed_end: false,
            };
            push_convex_ribbon_quads(q, proj.persp_dist, &mut quads);
        }
    }

    // Cull quads completely outside the viewport (plus stroke margin) or with non-finite coordinates
    // before crossing detection so high zoom never bloats spatial hashing or topological sorting.
    let cull_pad = (stroke_w * 4.0).max(2.0);
    quads.retain(|q| {
        let (x0, y0, x1, y1) = q.aabb();
        x0.is_finite()
            && y0.is_finite()
            && x1.is_finite()
            && y1.is_finite()
            && x1 >= -cull_pad
            && x0 <= viewport_w_mm + cull_pad
            && y1 >= -cull_pad
            && y0 <= viewport_h_mm + cull_pad
    });

    let (sorted_quads, crossing_splits) =
        split_and_sort_quads(quads, viewport_w_mm, viewport_h_mm, proj.persp_dist);

    let ports = compute_anchor_ports_ribbon(
        structure,
        spec,
        &proj,
        &sorted_quads,
        &smoothed_centers,
    );
    let mut shapes: Vec<ProteinVectorShape> = Vec::with_capacity(sorted_quads.len() * 3);
    for q in &sorted_quads {
        q.emit_vector_shapes(viewport_w_mm, viewport_h_mm, &mut shapes);
    }

    Ok(ProjectionOutput {
        shapes,
        ports,
        crossing_splits,
    })
}

/// Project `SurfaceDots` style: Fibonacci-sphere solvent-accessible surface (SAS) dots.
pub(crate) fn project_surface_dots(
    structure: &Structure,
    spec: &ProteinSpec,
    viewport_w_mm: f64,
    viewport_h_mm: f64,
) -> Result<ProjectionOutput, ProteinError> {
    let probe_radius = 1.4;
    let proj = ViewportProjector::new(
        &spec.camera,
        structure.bounding_radius,
        probe_radius + 2.2,
        viewport_w_mm,
        viewport_h_mm,
        spec.margin_fraction,
    )?;

    // Filter atoms (heavy atoms; optional HETATM)
    let atoms: Vec<usize> = structure
        .atoms
        .iter()
        .enumerate()
        .filter(|(_, a)| {
            (spec.include_hetatm || !a.is_hetatm)
                && a.element != super::parser::Element::H
        })
        .map(|(i, _)| i)
        .collect();
    if atoms.is_empty() {
        return Err(ProteinError::NoAtoms);
    }

    // 3D spatial hash grid for fast buried-dot rejection (guarded against extreme coords)
    let cell = 4.2;
    let in_grid_range = |p: [f64; 3]| -> bool {
        p.iter().all(|v| v.is_finite() && v.abs() <= MAX_GRID_COORD)
    };
    let cell_of = |p: [f64; 3]| -> (i32, i32, i32) {
        (
            clamp_grid_idx(p[0] / cell),
            clamp_grid_idx(p[1] / cell),
            clamp_grid_idx(p[2] / cell),
        )
    };
    let mut grid: HashMap<(i32, i32, i32), Vec<usize>> = HashMap::with_capacity(atoms.len());
    for &idx in &atoms {
        let pos = structure.atoms[idx].pos;
        if in_grid_range(pos) {
            grid.entry(cell_of(pos)).or_default().push(idx);
        }
    }

    // Precompute golden-spiral unit sphere samples with higher SAS density (adaptive for huge complexes)
    let n_pts: usize = if atoms.len() <= 2_500 {
        64
    } else if atoms.len() <= 10_000 {
        42
    } else {
        28
    };
    let golden_angle = PI * (3.0 - 5.0f64.sqrt());
    let mut sphere_dirs = Vec::with_capacity(n_pts);
    for k in 0..n_pts {
        let y = 1.0 - (2.0 * (k as f64 + 0.5)) / n_pts as f64;
        let r = (1.0 - y * y).max(0.0).sqrt();
        let theta = golden_angle * k as f64;
        sphere_dirs.push([theta.cos() * r, y, theta.sin() * r]);
    }

    struct SurfaceDot {
        pt: Point,
        r_mm: f64,
        z_cam: f64,
        base_color: Rgb,
        chain_id: Option<String>,
        residue_seq: Option<i32>,
    }

    let mut dots: Vec<SurfaceDot> = Vec::with_capacity(atoms.len() * 12);
    let mut occluder_disks: Vec<(Point, f64, f64, u32)> = Vec::with_capacity(atoms.len());
    let mut z_min = f64::INFINITY;
    let mut z_max = f64::NEG_INFINITY;

    for &aidx in &atoms {
        let atom = &structure.atoms[aidx];
        let r_sas = atom.vdw_radius + probe_radius;

        // Collect real projected atom VdW disk for anchor visibility occlusion
        let (a_pt, a_z, a_pf) = proj.project(atom.pos);
        let a_r = (atom.vdw_radius * proj.scale_mm * a_pf).max(0.15);
        if a_pt.x.is_finite() && a_pt.y.is_finite() && a_z.is_finite() && a_r.is_finite() {
            occluder_disks.push((a_pt, a_r, a_z, atom.residue_idx));
        }

        let (base_color, chain_id, residue_seq) =
            if !atom.is_hetatm && (atom.residue_idx as usize) < structure.residues.len() {
                let res = &structure.residues[atom.residue_idx as usize];
                (
                    residue_base_color(res, spec.color_mode, spec.cvd_safe),
                    Some(res.chain_id.clone()),
                    Some(res.seq_num),
                )
            } else {
                (Rgb::new(0x7F, 0x8C, 0x99), None, None)
            };

        for &dir in &sphere_dirs {
            let p = [
                atom.pos[0] + dir[0] * r_sas,
                atom.pos[1] + dir[1] * r_sas,
                atom.pos[2] + dir[2] * r_sas,
            ];
            let mut buried = false;
            if in_grid_range(p) {
                let (gx, gy, gz) = cell_of(p);
                'nbr: for dx in -1..=1 {
                    for dy in -1..=1 {
                        for dz in -1..=1 {
                            if let Some(bucket) = grid.get(&(
                                gx.saturating_add(dx),
                                gy.saturating_add(dy),
                                gz.saturating_add(dz),
                            )) {
                                for &bidx in bucket {
                                    if bidx == aidx {
                                        continue;
                                    }
                                    let other = &structure.atoms[bidx];
                                    let r_other = other.vdw_radius + probe_radius;
                                    let ddx = p[0] - other.pos[0];
                                    let ddy = p[1] - other.pos[1];
                                    let ddz = p[2] - other.pos[2];
                                    if ddx * ddx + ddy * ddy + ddz * ddz < r_other * r_other {
                                        buried = true;
                                        break 'nbr;
                                    }
                                }
                            }
                        }
                    }
                }
            }
            if buried {
                continue;
            }
            let (pt, z_cam, pf) = proj.project(p);
            let r_mm = (0.24 * proj.scale_mm * pf).clamp(0.12, 0.70);
            if !(pt.x.is_finite() && pt.y.is_finite() && z_cam.is_finite() && r_mm.is_finite()) {
                continue;
            }
            if pt.x + r_mm < -1.0
                || pt.x - r_mm > viewport_w_mm + 1.0
                || pt.y + r_mm < -1.0
                || pt.y - r_mm > viewport_h_mm + 1.0
            {
                continue;
            }
            z_min = z_min.min(z_cam);
            z_max = z_max.max(z_cam);
            dots.push(SurfaceDot {
                pt,
                r_mm,
                z_cam,
                base_color,
                chain_id: chain_id.clone(),
                residue_seq,
            });
        }
    }

    dots.sort_by(|a, b| a.z_cam.total_cmp(&b.z_cam));
    let z_span = (z_max - z_min).max(1e-3);
    if let Some(f) = spec.depth_fog {
        if !f.is_finite() {
            return Err(ProteinError::NonFinite("depth_fog".into()));
        }
    }
    let fog_strength = spec.depth_fog.unwrap_or(0.30).clamp(0.0, 0.85);

    let shapes: Vec<ProteinVectorShape> = dots
        .iter()
        .map(|d| {
            let depth_t = ((z_max - d.z_cam) / z_span).clamp(0.0, 1.0);
            let col = apply_depth_fog(d.base_color, depth_t, fog_strength);
            let path = circle_bezpath(d.pt, d.r_mm);
            let svg_d = PathData::from_bez(&path).to_svg_d();
            ProteinVectorShape {
                path,
                svg_d,
                fill: Some(col.to_hex()),
                fill_opacity: 0.92,
                stroke: None,
                stroke_width_mm: 0.0,
                z_depth: d.z_cam,
                token: "protein.surface.dot".to_string(),
                chain_id: d.chain_id.clone(),
                residue_seq: d.residue_seq,
            }
        })
        .collect();

    let ports = compute_anchor_ports_simple(structure, spec, &proj, &occluder_disks);
    Ok(ProjectionOutput {
        shapes,
        ports,
        crossing_splits: 0,
    })
}

/// 4-cubic Bezier circle centered at `c` with radius `r`.
pub(crate) fn circle_bezpath(c: Point, r: f64) -> BezPath {
    const KAPPA: f64 = 0.552_284_749_830_793_6;
    let k = r * KAPPA;
    let mut p = BezPath::new();
    p.move_to(Point::new(c.x + r, c.y));
    p.curve_to(
        Point::new(c.x + r, c.y + k),
        Point::new(c.x + k, c.y + r),
        Point::new(c.x, c.y + r),
    );
    p.curve_to(
        Point::new(c.x - k, c.y + r),
        Point::new(c.x - r, c.y + k),
        Point::new(c.x - r, c.y),
    );
    p.curve_to(
        Point::new(c.x - r, c.y - k),
        Point::new(c.x - k, c.y - r),
        Point::new(c.x, c.y - r),
    );
    p.curve_to(
        Point::new(c.x + k, c.y - r),
        Point::new(c.x + r, c.y - k),
        Point::new(c.x + r, c.y),
    );
    p.close_path();
    p
}

// ---------------------------------------------------------------------------
// Residue-Pinned AnchorPort Resolution
// ---------------------------------------------------------------------------

#[derive(Debug, Clone)]
struct ParsedResidueQuery {
    chain_id: Option<String>,
    res_name: Option<String>,
    seq_num: i32,
    ins_code: Option<char>,
}

/// Parse selectors like `"A:ARG175"`, `"A:175"`, `"A:175A"`, `"A:5MC-1"`, `"ARG175"`, `"175"`.
/// Parses from the right-hand numeric suffix so digit-containing residue names (`5MC`, `2MG`,
/// `4SU`) resolve accurately.
fn parse_residue_query(query: &str) -> Option<ParsedResidueQuery> {
    let trimmed = query.trim();
    if trimmed.is_empty() {
        return None;
    }
    let (chain_id, rest) = match trimmed.split_once(':') {
        Some((ch, r)) => (Some(ch.trim().to_string()), r.trim()),
        None => (None, trimmed),
    };
    if rest.is_empty() {
        return None;
    }

    let bytes = rest.as_bytes();
    let mut end = bytes.len();

    // Optional trailing single ASCII letter insertion code (only when preceded by a digit)
    let ins_code = if end >= 2
        && bytes[end - 1].is_ascii_alphabetic()
        && bytes[end - 2].is_ascii_digit()
    {
        end -= 1;
        Some((bytes[end] as char).to_ascii_uppercase())
    } else {
        None
    };

    // Scan backward over digits of sequence number
    let digits_end = end;
    while end > 0 && bytes[end - 1].is_ascii_digit() {
        end -= 1;
    }
    if end == digits_end {
        return None;
    }

    // Optional leading sign '-' or '+' on the sequence number
    let num_start = if end > 0 && (bytes[end - 1] == b'-' || bytes[end - 1] == b'+') {
        end - 1
    } else {
        end
    };

    let seq_num = rest[num_start..digits_end].parse::<i32>().ok()?;
    let prefix = rest[..num_start].trim();
    let res_name = if prefix.is_empty() {
        None
    } else {
        Some(prefix.to_ascii_uppercase())
    };

    Some(ParsedResidueQuery {
        chain_id,
        res_name,
        seq_num,
        ins_code,
    })
}

fn find_matching_residue(structure: &Structure, q: &ParsedResidueQuery) -> Option<usize> {
    let q_ic = q.ins_code.map(|c| c.to_ascii_uppercase());
    structure.residues.iter().position(|r| {
        if let Some(ref ch) = q.chain_id {
            if !r.chain_id.eq_ignore_ascii_case(ch) {
                return false;
            }
        }
        if r.seq_num != q.seq_num {
            return false;
        }
        if let Some(ref rn) = q.res_name {
            if !r.res_name.eq_str(rn) {
                return false;
            }
        }
        let r_ic = r.ins_code.map(|c| c.to_ascii_uppercase());
        if r_ic != q_ic {
            return false;
        }
        r.representative_pos().is_some()
    })
}

fn outward_normal_2d(cam: [f64; 3]) -> [f64; 2] {
    // SVG Y is inverted relative to camera +Y
    let nx = cam[0];
    let ny = -cam[1];
    let len = (nx * nx + ny * ny).sqrt();
    if len > 1e-6 {
        [nx / len, ny / len]
    } else {
        [1.0, 0.0]
    }
}

fn point_in_convex_quad(p: Point, quad: &[Point; 4]) -> bool {
    for i in 0..4 {
        if cross2(quad[i], quad[(i + 1) % 4], p) < -1e-6 {
            return false;
        }
    }
    true
}

fn compute_anchor_ports_ribbon(
    structure: &Structure,
    spec: &ProteinSpec,
    proj: &ViewportProjector,
    sorted_quads: &[RibbonQuad],
    smoothed_centers: &HashMap<usize, [f64; 3]>,
) -> Vec<ResidueAnchorPort> {
    let mut ports = Vec::with_capacity(spec.anchor_queries.len());
    for raw_q in &spec.anchor_queries {
        let Some(parsed) = parse_residue_query(raw_q) else {
            continue;
        };
        let Some(ridx) = find_matching_residue(structure, &parsed) else {
            continue;
        };
        let res = &structure.residues[ridx];
        // Project post-smoothing ribbon centerline when available so beta-strand anchor pins
        // sit flush on the rendered ribbon instead of floating off the pleated C-alpha.
        let Some(pos) = smoothed_centers
            .get(&ridx)
            .copied()
            .or_else(|| res.representative_pos())
        else {
            continue;
        };
        let cam = proj.rotate(pos);
        let (pt, _) = proj.project_cam(cam);
        let z_depth = cam[2];

        // Check if any non-local ribbon quad covers `(pt.x, pt.y)` strictly in front of this residue
        let mut occluded = false;
        for q in sorted_quads {
            if q.residue_idx.abs_diff(ridx) <= 1 && q.chain_id == res.chain_id {
                continue;
            }
            let (x0, y0, x1, y1) = q.aabb();
            if pt.x < x0 || pt.x > x1 || pt.y < y0 || pt.y > y1 {
                continue;
            }
            let poly = q.ccw_poly();
            if point_in_convex_quad(pt, &poly) && q.depth_at(pt, proj.persp_dist) > z_depth + 0.5 {
                occluded = true;
                break;
            }
        }

        ports.push(ResidueAnchorPort {
            id: res.canonical_id(),
            query: raw_q.clone(),
            chain_id: res.chain_id.clone(),
            residue_name: res.res_name.as_str().to_string(),
            residue_seq: res.seq_num,
            insertion_code: res.ins_code,
            x_mm: pt.x,
            y_mm: pt.y,
            z_depth,
            occluded,
            normal_2d: outward_normal_2d(cam),
            b_factor: res.b_factor,
            secondary_structure: res.ss,
        });
    }
    ports
}

/// Anchor port computation against projected atomic disks `(center, radius, z, residue_idx)`.
pub(crate) fn compute_anchor_ports_simple(
    structure: &Structure,
    spec: &ProteinSpec,
    proj: &ViewportProjector,
    occluder_disks: &[(Point, f64, f64, u32)],
) -> Vec<ResidueAnchorPort> {
    let mut ports = Vec::with_capacity(spec.anchor_queries.len());
    for raw_q in &spec.anchor_queries {
        let Some(parsed) = parse_residue_query(raw_q) else {
            continue;
        };
        let Some(ridx) = find_matching_residue(structure, &parsed) else {
            continue;
        };
        let res = &structure.residues[ridx];
        let Some(pos) = res.representative_pos() else {
            continue;
        };
        let cam = proj.rotate(pos);
        let (pt, _) = proj.project_cam(cam);
        let z_depth = cam[2];

        let mut occluded = false;
        for &(c, r, z, d_ridx) in occluder_disks {
            if (d_ridx as usize) == ridx {
                continue;
            }
            if z > z_depth + 0.5 {
                let dx = pt.x - c.x;
                let dy = pt.y - c.y;
                if dx * dx + dy * dy <= r * r {
                    occluded = true;
                    break;
                }
            }
        }

        ports.push(ResidueAnchorPort {
            id: res.canonical_id(),
            query: raw_q.clone(),
            chain_id: res.chain_id.clone(),
            residue_name: res.res_name.as_str().to_string(),
            residue_seq: res.seq_num,
            insertion_code: res.ins_code,
            x_mm: pt.x,
            y_mm: pt.y,
            z_depth,
            occluded,
            normal_2d: outward_normal_2d(cam),
            b_factor: res.b_factor,
            secondary_structure: res.ss,
        });
    }
    ports
}
