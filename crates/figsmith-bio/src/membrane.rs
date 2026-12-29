//! Curvature-adaptive lipid bilayer / vesicle brush with receptor docking.
//!
//! Math (dossier 03 section 4.1):
//! * leaflet `sigma = +1` sits at `C(s) + h N(s)` (left normal side),
//!   `sigma = -1` at `C(s) - h N(s)`;
//! * offset metric `ds_sigma = max(1 - sigma*kappa*h_eff, 0.15) ds` is
//!   integrated independently per leaflet, so each leaflet gets its own head
//!   count `N_sigma = floor(S_sigma(L) / p0)` and the concave leaflet never
//!   packs tighter than `p0 = 2r * pitch_factor`;
//! * self-intersection guard: on the concave side `h_eff = min(h, 0.82/|kappa|)`
//!   (continuous, so tails shorten smoothly instead of flipping inside-out);
//! * a final Euclidean collision guard drops any head closer than `2r` to an
//!   already placed head (covers pinched necks the 1D metric cannot see);
//! * docked receptor spans `[s_start, s_end]` carve exclusion intervals
//!   `[s_start - r, s_end + r]` (wrapping on closed loops) and yield a
//!   tangent-aligned transform `(x, y, angle_rad)` at the span midpoint.

use std::collections::HashMap;

use kurbo::{Point, Vec2};
use serde::{Deserialize, Serialize};

use crate::color::BioTheme;
use crate::spine::{Spine, SpineFrame};
use crate::svg_emit::{fmt_num, Group, Node, PathData, Style};
use crate::{AnchorPort, BioGeometryError, BioPrimitive, BioPrimitiveKind, BioResult};

/// Bilayer brush parameters (pixel units).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MembraneParams {
    /// Spine-to-head-center distance `h`.
    pub half_thickness: f64,
    /// Phospholipid head radius `r`.
    pub head_radius: f64,
    /// Target pitch `p0 = 2 r * pitch_factor` (>= 1.0).
    pub pitch_factor: f64,
    /// Tail sway amplitude as a fraction of `r`.
    pub tail_sway: f64,
    /// Fraction of lipids drawn with a 30-degree cis-unsaturated kink.
    pub unsaturated_fraction: f64,
    /// Deterministic hash seed for tail phase / kinks.
    pub seed: u64,
    /// Fill the lumen / cytoplasm of closed loops.
    pub lumen_fill: bool,
    /// Draw the hydrophobic core band behind the tails.
    pub core_band: bool,
    /// Top-left specular dot on each head.
    pub specular: bool,
    /// Draw fatty-acid tails.
    pub tails: bool,
}

impl Default for MembraneParams {
    fn default() -> Self {
        MembraneParams {
            half_thickness: 8.0,
            head_radius: 3.0,
            pitch_factor: 1.08,
            tail_sway: 0.28,
            unsaturated_fraction: 0.0,
            seed: 0x05EE_DB10,
            lumen_fill: true,
            core_band: true,
            specular: false,
            tails: true,
        }
    }
}

impl MembraneParams {
    fn validate(&self) -> BioResult<()> {
        let ok = |v: f64| v.is_finite() && v > 0.0;
        if !ok(self.half_thickness) || !ok(self.head_radius) {
            return Err(BioGeometryError::InvalidParameter(
                "half_thickness and head_radius must be > 0".into(),
            ));
        }
        if !(self.pitch_factor.is_finite() && self.pitch_factor >= 1.0) {
            return Err(BioGeometryError::InvalidParameter(
                "pitch_factor must be >= 1".into(),
            ));
        }
        if !self.tail_sway.is_finite() || !self.unsaturated_fraction.is_finite() {
            return Err(BioGeometryError::InvalidParameter(
                "tail parameters must be finite".into(),
            ));
        }
        Ok(())
    }
    /// Target head pitch `p0`.
    pub fn pitch(&self) -> f64 {
        2.0 * self.head_radius * self.pitch_factor
    }
}

/// Which side of the spine a leaflet sits on.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Leaflet {
    /// `+h N(s)` (left of the spine direction).
    Left,
    /// `-h N(s)`.
    Right,
}

impl Leaflet {
    pub fn sign(self) -> f64 {
        match self {
            Leaflet::Left => 1.0,
            Leaflet::Right => -1.0,
        }
    }
    fn token(self) -> &'static str {
        match self {
            Leaflet::Left => "left",
            Leaflet::Right => "right",
        }
    }
}

/// A receptor docked along the spine over `[s_start, s_end]` (spine arc length).
/// On closed loops `s_end < s_start` means the span wraps through `s = 0`.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct DockInterval {
    pub s_start: f64,
    pub s_end: f64,
}

impl DockInterval {
    /// Span of width `w` centered at `s_center`.
    pub fn centered(s_center: f64, width: f64) -> DockInterval {
        DockInterval {
            s_start: s_center - 0.5 * width,
            s_end: s_center + 0.5 * width,
        }
    }
}

/// Exact tangent-aligned placement of a docked receptor icon.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct ReceptorTransform {
    pub x: f64,
    pub y: f64,
    /// Spine tangent angle `atan2(T_y, T_x)`; rotate the icon's horizontal axis onto it.
    pub angle_rad: f64,
    pub s_center: f64,
    /// Lipid exclusion interval (padded by the head radius), spine arc length.
    pub exclusion_start: f64,
    pub exclusion_end: f64,
}

/// One phospholipid head.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct LipidHead {
    pub leaflet: Leaflet,
    /// Spine arc length the head is attached to.
    pub s: f64,
    pub center: Point,
    /// Effective half-thickness at `s` (after the cusp guard).
    pub h_eff: f64,
    pub tangent: Vec2,
    /// Unit vector pointing from the core out through the head.
    pub outward: Vec2,
}

/// Evaluated bilayer geometry (deterministic for identical inputs).
#[derive(Debug, Clone)]
pub struct Bilayer {
    pub params: MembraneParams,
    pub closed: bool,
    pub spine_length: f64,
    pub heads: Vec<LipidHead>,
    /// One tail path per leaflet (all tails of the leaflet as subpaths).
    pub tails: Vec<(Leaflet, PathData)>,
    pub receptors: Vec<ReceptorTransform>,
    /// Core-band polygons, split around docked receptors.
    pub core_pieces: Vec<PathData>,
    pub lumen: Option<PathData>,
    /// Leaflet facing the interior of a closed loop.
    pub interior: Option<Leaflet>,
    /// Lattice head counts before exclusion carving: `(left, right)`.
    pub lattice_counts: (usize, usize),
    /// Lipids omitted due to collisions or insufficient room for tails.
    pub guard_removed: usize,
}

fn splitmix(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9E37_79B9_7F4A_7C15);
    let mut z = x;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

fn unit_hash(seed: u64, a: u64, b: u64) -> f64 {
    (splitmix(seed ^ splitmix(a.wrapping_mul(0x1000_0000_01B3) ^ b)) >> 11) as f64
        / (1u64 << 53) as f64
}

/// Concave-side cusp guard: `h_eff = min(h, 0.82/|kappa|)` where the leaflet is on the inside of the bend.
fn h_eff(h: f64, sigma: f64, kappa: f64) -> f64 {
    let k = sigma * kappa;
    if k > 1e-12 {
        h.min(0.82 / k)
    } else {
        h
    }
}

fn tail_length(h: f64, r: f64) -> f64 {
    0.88 * h - 0.85 * r
}

/// Merged exclusion intervals in spine coordinates.
#[derive(Debug, Clone)]
struct Exclusions {
    closed: bool,
    length: f64,
    /// For closed loops: starts in `[0, L)`, ends may exceed `L`.
    spans: Vec<(f64, f64)>,
}

impl Exclusions {
    fn new(spine: &Spine, raw: &[(f64, f64)]) -> Exclusions {
        let length = spine.length();
        let closed = spine.is_closed();
        let mut spans: Vec<(f64, f64)> = Vec::new();
        for &(a, b) in raw {
            if !(a.is_finite() && b.is_finite()) || b < a {
                continue;
            }
            if closed {
                if b - a >= length {
                    spans = vec![(0.0, length)];
                    break;
                }
                let a2 = a.rem_euclid(length);
                spans.push((a2, a2 + (b - a)));
            } else {
                let (a2, b2) = (a.max(0.0), b.min(length));
                if b2 > a2 {
                    spans.push((a2, b2));
                }
            }
        }
        spans.sort_by(|x, y| x.0.total_cmp(&y.0));
        let mut merged: Vec<(f64, f64)> = Vec::new();
        for s in spans {
            match merged.last_mut() {
                Some(last) if s.0 <= last.1 => last.1 = last.1.max(s.1),
                _ => merged.push(s),
            }
        }
        while closed && merged.len() > 1 {
            // wrap-around merge: last span running past L into the first one
            let first = merged[0];
            let last = *merged.last().unwrap();
            if last.1 < first.0 + length {
                break;
            }
            merged.remove(0);
            let l = merged.last_mut().unwrap();
            l.1 = l.1.max(first.1 + length);
        }
        Exclusions {
            closed,
            length,
            spans: merged,
        }
    }

    fn contains(&self, s: f64) -> bool {
        self.spans.iter().any(|&(a, b)| {
            if self.closed {
                if b - a >= self.length {
                    return true;
                }
                (s - a).rem_euclid(self.length) <= b - a
            } else {
                s >= a && s <= b
            }
        })
    }

    /// Complement ranges `(start, end)` in unwrapped arc length.
    fn kept_ranges(&self) -> Vec<(f64, f64)> {
        if self.spans.is_empty() {
            return vec![(0.0, self.length)];
        }
        let mut out = Vec::new();
        if self.closed {
            let n = self.spans.len();
            for i in 0..n {
                let end = self.spans[i].1;
                let next = if i + 1 < n {
                    self.spans[i + 1].0
                } else {
                    self.spans[0].0 + self.length
                };
                if next - end > 1e-6 {
                    out.push((end, next));
                }
            }
        } else {
            let mut cur = 0.0;
            for &(a, b) in &self.spans {
                if a - cur > 1e-6 {
                    out.push((cur, a));
                }
                cur = cur.max(b);
            }
            if self.length - cur > 1e-6 {
                out.push((cur, self.length));
            }
        }
        out
    }
}

/// Snap a receptor dragged to point `p` onto the spine if within `max_dist`.
/// Returns the docked span of width `width` centered at the projection.
pub fn snap_receptor(spine: &Spine, p: Point, width: f64, max_dist: f64) -> Option<DockInterval> {
    if !(width.is_finite() && width > 0.0) {
        return None;
    }
    let (s, d) = spine.nearest(p);
    if d <= max_dist {
        Some(DockInterval::centered(s, width))
    } else {
        None
    }
}

/// Tangent-aligned transform for a docked span (pads exclusion by head radius `r`).
pub fn receptor_transform(spine: &Spine, dock: &DockInterval, r: f64) -> ReceptorTransform {
    let mut end = dock.s_end;
    if spine.is_closed() && end < dock.s_start {
        end += spine.length();
    }
    let mid = 0.5 * (dock.s_start + end);
    let f = spine.frame_at(mid);
    ReceptorTransform {
        x: f.pos.x,
        y: f.pos.y,
        angle_rad: f.angle(),
        s_center: spine.wrap_s(mid),
        exclusion_start: dock.s_start - r,
        exclusion_end: end + r,
    }
}

struct LeafletTable {
    s: Vec<f64>,
    cum: Vec<f64>,
}

impl LeafletTable {
    fn inverse(&self, u: f64) -> f64 {
        let idx = self.cum.partition_point(|&v| v < u);
        if idx == 0 {
            return self.s[0];
        }
        if idx >= self.cum.len() {
            return *self.s.last().unwrap();
        }
        let (c0, c1) = (self.cum[idx - 1], self.cum[idx]);
        let f = if c1 - c0 > 1e-15 {
            (u - c0) / (c1 - c0)
        } else {
            0.0
        };
        self.s[idx - 1] + f * (self.s[idx] - self.s[idx - 1])
    }
}

/// Evaluate a bilayer along `spine` with receptor `docks` carved out.
pub fn build_bilayer(
    spine: &Spine,
    params: &MembraneParams,
    docks: &[DockInterval],
) -> BioResult<Bilayer> {
    params.validate()?;
    let length = spine.length();
    let h = params.half_thickness;
    let r = params.head_radius;
    let p0 = params.pitch();

    // 1. sampled frames (>= 256 per spine, ~1 per px, capped)
    let m = ((length / 1.0).ceil() as usize).clamp(256, 8192);
    let frames: Vec<SpineFrame> = (0..=m)
        .map(|i| spine.frame_at(length * i as f64 / m as f64))
        .collect();
    let ds = length / m as f64;

    // 2. independent leaflet arc-length integrals
    let mut tables = Vec::with_capacity(2);
    for leaflet in [Leaflet::Left, Leaflet::Right] {
        let sigma = leaflet.sign();
        let mut cum = Vec::with_capacity(m + 1);
        let mut s = Vec::with_capacity(m + 1);
        let mut acc = 0.0;
        let w =
            |f: &SpineFrame| (1.0 - sigma * f.curvature * h_eff(h, sigma, f.curvature)).max(0.15);
        for i in 0..=m {
            if i > 0 {
                acc += 0.5 * (w(&frames[i - 1]) + w(&frames[i])) * ds;
            }
            cum.push(acc);
            s.push(frames[i].s.min(length));
        }
        // keep s strictly unwrapped (frame_at wraps the closing knot of loops to 0)
        if let Some(last) = s.last_mut() {
            *last = length;
        }
        tables.push((leaflet, LeafletTable { s, cum }));
    }

    // 3. exclusions + receptor transforms
    let receptors: Vec<ReceptorTransform> = docks
        .iter()
        .map(|d| receptor_transform(spine, d, r))
        .collect();
    let raw: Vec<(f64, f64)> = receptors
        .iter()
        .map(|t| (t.exclusion_start, t.exclusion_end))
        .collect();
    let excl = Exclusions::new(spine, &raw);

    // 4. head lattice
    let mut heads: Vec<LipidHead> = Vec::new();
    let mut counts = [0usize; 2];
    let mut guard_removed = 0usize;
    let cell = 2.0 * r;
    let mut grid: HashMap<(i64, i64), Vec<usize>> = HashMap::new();
    // Precompute physical receptor bounding boxes `(center, tangent, normal, half_width)`
    // so concave-leaflet heads cannot penetrate docked transmembrane receptors on tight curves.
    let receptor_boxes: Vec<(Point, Vec2, Vec2, f64)> = receptors
        .iter()
        .map(|rt| {
            let t = Vec2::new(rt.angle_rad.cos(), rt.angle_rad.sin());
            let n = Vec2::new(-t.y, t.x);
            let half_w = (0.5 * (rt.exclusion_end - rt.exclusion_start) - r).max(0.0);
            (Point::new(rt.x, rt.y), t, n, half_w)
        })
        .collect();
    for (li, (leaflet, table)) in tables.iter().enumerate() {
        let total = *table.cum.last().unwrap();
        let n = (total / p0).floor() as usize;
        counts[li] = n;
        let sigma = leaflet.sign();
        for k in 0..n {
            let u = (k as f64 + 0.5) * total / n as f64;
            let s = table.inverse(u);
            if excl.contains(spine.wrap_s(s)) {
                continue;
            }
            let f = spine.frame_at(s);
            let he = h_eff(h, sigma, f.curvature);
            // Omit the whole lipid when the concave offset cannot fit its tails.
            if params.tails && tail_length(he, r) < 0.5 {
                guard_removed += 1;
                continue;
            }
            let outward = f.normal * sigma;
            let center = f.pos + outward * he;
            // Geometric receptor-box clearance guard (prevents concave-leaflet penetration)
            let hits_receptor = receptor_boxes.iter().any(|&(rc, rt, rn, half_w)| {
                let d = center - rc;
                let along = d.dot(rt).abs();
                let across = d.dot(rn).abs();
                along < half_w + r - 1e-6 && across < h + 2.0 * r
            });
            if hits_receptor {
                continue;
            }
            // Euclidean collision guard (deterministic: lookup only, insertion order fixed)
            let gx = (center.x / cell).floor() as i64;
            let gy = (center.y / cell).floor() as i64;
            let mut clash = false;
            'outer: for dx in -1..=1 {
                for dy in -1..=1 {
                    if let Some(list) = grid.get(&(gx + dx, gy + dy)) {
                        for &j in list {
                            if (heads[j].center - center).hypot() < 2.0 * r - 1e-9 {
                                clash = true;
                                break 'outer;
                            }
                        }
                    }
                }
            }
            if clash {
                guard_removed += 1;
                continue;
            }
            grid.entry((gx, gy)).or_default().push(heads.len());
            heads.push(LipidHead {
                leaflet: *leaflet,
                s: f.s,
                center,
                h_eff: he,
                tangent: f.tangent,
                outward,
            });
        }
    }

    // 5. tails
    let mut tails = Vec::new();
    if params.tails {
        for leaflet in [Leaflet::Left, Leaflet::Right] {
            let mut d = PathData::new();
            for (idx, hd) in heads
                .iter()
                .enumerate()
                .filter(|(_, hd)| hd.leaflet == leaflet)
            {
                let len = tail_length(hd.h_eff, r);
                let inward = -hd.outward;
                for (ti, side) in [-1.0f64, 1.0].into_iter().enumerate() {
                    let a = hd.center + hd.tangent * (side * 0.38 * r) + inward * (0.85 * r);
                    let e = a + inward * len;
                    let phase =
                        unit_hash(params.seed, idx as u64, ti as u64) * std::f64::consts::TAU;
                    let sway = params.tail_sway * r * phase.sin();
                    let kink = ti == 1
                        && unit_hash(params.seed ^ 0xC15, idx as u64, 7)
                            < params.unsaturated_fraction;
                    d.move_to(a);
                    if kink {
                        // cis double bond: straight half, then rotate the remainder by 30 deg outward
                        let mid = a.lerp(e, 0.5);
                        let rest = e - mid;
                        let ang = 30f64.to_radians() * side * leaflet.sign();
                        let rot = Vec2::new(
                            rest.x * ang.cos() - rest.y * ang.sin(),
                            rest.x * ang.sin() + rest.y * ang.cos(),
                        );
                        d.line_to(mid);
                        d.line_to(mid + rot);
                    } else {
                        let c1 = a.lerp(e, 1.0 / 3.0) + hd.tangent * sway;
                        let c2 = a.lerp(e, 2.0 / 3.0) - hd.tangent * sway;
                        d.cubic_to(c1, c2, e);
                    }
                }
            }
            tails.push((leaflet, d));
        }
    }

    // 6. core band pieces (between head-center offsets) split around receptors
    let offset_pt = |s: f64, sigma: f64, extra: f64| -> Point {
        let f = spine.frame_at(s);
        f.pos + f.normal * (sigma * (h_eff(h, sigma, f.curvature) + extra))
    };
    let mut core_pieces = Vec::new();
    if params.core_band {
        let ranges = excl.kept_ranges();
        let whole_loop = spine.is_closed() && excl.spans.is_empty();
        if whole_loop {
            let n = ((length / 3.0).ceil() as usize).max(24);
            let left: Vec<Point> = (0..n)
                .map(|i| offset_pt(length * i as f64 / n as f64, 1.0, 0.0))
                .collect();
            let right: Vec<Point> = (0..n)
                .map(|i| offset_pt(length * i as f64 / n as f64, -1.0, 0.0))
                .collect();
            let mut d = PathData::catmull_rom(&left, true);
            d.extend(&PathData::catmull_rom(&right, true));
            core_pieces.push(d);
        } else {
            for (a, b) in ranges {
                let n = (((b - a) / 3.0).ceil() as usize).max(2);
                let ss: Vec<f64> = (0..=n).map(|i| a + (b - a) * i as f64 / n as f64).collect();
                let mut pts: Vec<Point> = ss.iter().map(|&s| offset_pt(s, 1.0, 0.0)).collect();
                pts.extend(ss.iter().rev().map(|&s| offset_pt(s, -1.0, 0.0)));
                core_pieces.push(PathData::polyline(&pts, true));
            }
        }
    }

    // 7. lumen of closed loops (inside the interior heads' inner edge),
    //    guarded against curvature inversion on tight vesicles where R <= h + r.
    let (interior, lumen) = if spine.is_closed() {
        let leaf = if spine.signed_area() > 0.0 {
            Leaflet::Left
        } else {
            Leaflet::Right
        };
        let lum = if params.lumen_fill {
            let n = ((length / 3.0).ceil() as usize).max(24);
            let sigma = leaf.sign();
            let mut has_positive_clearance = false;
            let mut pts: Vec<Point> = Vec::with_capacity(n);
            for i in 0..n {
                let s = length * i as f64 / n as f64;
                let f = spine.frame_at(s);
                let k = sigma * f.curvature;
                let he = h_eff(h, sigma, f.curvature);
                let raw_off = he + r;
                if k <= 1e-12 || raw_off < 1.0 / k - 1e-6 {
                    has_positive_clearance = true;
                }
                // Clamp strictly below 1/k so the lumen contour never crosses the center of curvature
                let clamped_off = if k > 1e-12 {
                    raw_off.min(0.92 / k)
                } else {
                    raw_off
                };
                pts.push(f.pos + f.normal * (sigma * clamped_off));
            }
            // Also verify the lumen polygon did not invert orientation relative to the spine
            let mut lum_area = 0.0;
            for i in 0..pts.len() {
                let a = pts[i];
                let b = pts[(i + 1) % pts.len()];
                lum_area += a.x * b.y - b.x * a.y;
            }
            let same_winding = lum_area * spine.signed_area() > 1e-4;
            if has_positive_clearance && same_winding {
                Some(PathData::catmull_rom(&pts, true))
            } else {
                None
            }
        } else {
            None
        };
        (Some(leaf), lum)
    } else {
        (None, None)
    };

    Ok(Bilayer {
        params: params.clone(),
        closed: spine.is_closed(),
        spine_length: length,
        heads,
        tails,
        receptors,
        core_pieces,
        lumen,
        interior,
        lattice_counts: (counts[0], counts[1]),
        guard_removed,
    })
}

impl Bilayer {
    /// Heads of one leaflet.
    pub fn leaflet_heads(&self, leaflet: Leaflet) -> impl Iterator<Item = &LipidHead> {
        self.heads.iter().filter(move |h| h.leaflet == leaflet)
    }

    /// Minimum Euclidean distance between any two heads (all leaflets).
    pub fn min_head_distance(&self) -> f64 {
        let mut best = f64::INFINITY;
        for i in 0..self.heads.len() {
            for j in i + 1..self.heads.len() {
                best = best.min((self.heads[i].center - self.heads[j].center).hypot());
            }
        }
        best
    }

    /// Render into an SVG group (bottom-to-top: lumen, core, tails, heads).
    pub fn to_group(&self, theme: &BioTheme) -> Group {
        let mut g = Group::new("bio-membrane");
        g.attr("data-bio-kind", "lipid-bilayer");
        g.attr("data-bio-heads", self.heads.len().to_string());
        g.attr("data-bio-receptors", self.receptors.len().to_string());
        if let Some(l) = &self.lumen {
            g.push(Node::path(
                l.clone(),
                Style::fill(&theme.secondary()).with_fill_opacity(0.12),
                "bio-membrane-lumen",
            ));
        }
        for piece in &self.core_pieces {
            let mut st = Style::fill(&theme.primary()).with_fill_opacity(0.18);
            st.evenodd = true;
            g.push(Node::path(piece.clone(), st, "bio-membrane-core"));
        }
        for (leaflet, d) in &self.tails {
            let tok = format!("bio-membrane-tails-{}", leaflet.token());
            g.push(Node::path(
                d.clone(),
                Style::stroke(&theme.ink(), 0.9).round().with_opacity(0.85),
                &tok,
            ));
        }
        let r = self.params.head_radius;
        let mut heads = Group::new("bio-membrane-heads");
        for hd in &self.heads {
            let tok = format!("bio-membrane-head-{}", hd.leaflet.token());
            heads.push(Node::circle(
                hd.center,
                r,
                Style::fill_stroke(&theme.primary(), &theme.ink(), 1.2),
                &tok,
            ));
            if self.params.specular {
                heads.push(Node::circle(
                    hd.center + Vec2::new(-0.35 * r, -0.35 * r),
                    0.35 * r,
                    Style::fill("#FFFFFF").with_fill_opacity(0.65),
                    "bio-membrane-head-specular",
                ));
            }
        }
        g.push_group(heads);
        for (i, rt) in self.receptors.iter().enumerate() {
            // invisible dock marker carrying the exact transform for the host editor
            let mut m = Group::new("bio-membrane-dock");
            m.attr("data-bio-dock-index", i.to_string());
            m.attr("data-bio-dock-x", fmt_num(rt.x));
            m.attr("data-bio-dock-y", fmt_num(rt.y));
            m.attr("data-bio-dock-angle-rad", format!("{:.6}", rt.angle_rad));
            g.push_group(m);
        }
        g
    }
}

/// Live parametric membrane primitive.
#[derive(Debug, Clone)]
pub struct MembraneSpec {
    pub spine: Spine,
    pub params: MembraneParams,
    pub docks: Vec<DockInterval>,
}

impl BioPrimitive for MembraneSpec {
    fn kind(&self) -> BioPrimitiveKind {
        BioPrimitiveKind::LipidBilayer
    }
    fn evaluate(&self, theme: &BioTheme) -> BioResult<Group> {
        let g = build_bilayer(&self.spine, &self.params, &self.docks)?.to_group(theme);
        g.validate()?;
        Ok(g)
    }
    fn anchor_ports(&self) -> BioResult<Vec<AnchorPort>> {
        let l = self.spine.length();
        let h = self.params.half_thickness + self.params.head_radius;
        let mut ports = Vec::new();
        if self.spine.is_closed() {
            let outer = if self.spine.signed_area() > 0.0 {
                -1.0
            } else {
                1.0
            };
            for (i, frac) in [0.0, 0.25, 0.5, 0.75].iter().enumerate() {
                let f = self.spine.frame_at(l * frac);
                let n = f.normal * outer;
                let p = f.pos + n * h;
                ports.push(AnchorPort::new(format!("surface-{i}"), p.x, p.y, n.x, n.y));
            }
        } else {
            for (id, s, sgn) in [("start", 0.0, -1.0), ("end", l, 1.0)] {
                let f = self.spine.frame_at(s);
                ports.push(AnchorPort::new(
                    id,
                    f.pos.x,
                    f.pos.y,
                    f.tangent.x * sgn,
                    f.tangent.y * sgn,
                ));
            }
        }
        let receptor_outer = if self.spine.is_closed() {
            if self.spine.signed_area() > 0.0 {
                -1.0
            } else {
                1.0
            }
        } else {
            1.0
        };
        for (i, d) in self.docks.iter().enumerate() {
            let t = receptor_transform(&self.spine, d, self.params.head_radius);
            ports.push(AnchorPort::new(
                format!("receptor-{i}"),
                t.x,
                t.y,
                -t.angle_rad.sin() * receptor_outer,
                t.angle_rad.cos() * receptor_outer,
            ));
        }
        Ok(ports)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn straight_membrane_has_equal_leaflets() {
        let sp = Spine::line(Point::new(0.0, 0.0), Point::new(300.0, 0.0)).unwrap();
        let b = build_bilayer(&sp, &MembraneParams::default(), &[]).unwrap();
        assert_eq!(b.lattice_counts.0, b.lattice_counts.1);
        assert_eq!(b.lattice_counts.0, (300.0 / 6.48f64).floor() as usize);
        assert_eq!(b.guard_removed, 0);
    }

    #[test]
    fn exclusion_wraps_on_closed_loops() {
        let sp = Spine::circle(Point::new(0.0, 0.0), 60.0, true).unwrap();
        let l = sp.length();
        let ex = Exclusions::new(&sp, &[(l - 5.0, l + 5.0)]);
        assert!(ex.contains(0.0) && ex.contains(l - 1.0) && ex.contains(4.0));
        assert!(!ex.contains(10.0) && !ex.contains(l - 10.0));
        let kept = ex.kept_ranges();
        assert_eq!(kept.len(), 1);
        assert!((kept[0].1 - kept[0].0 - (l - 10.0)).abs() < 1e-6);
    }
}
