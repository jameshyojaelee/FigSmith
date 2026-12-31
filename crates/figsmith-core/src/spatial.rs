//! World geometry (§3 pose algebra), anchor ports, connector routes and the `rstar 0.14`
//! spatial index used for hit-testing, viewport culling, magnetic port snapping and smart
//! laser alignment guides.

use std::collections::BTreeMap;

use rstar::{RTree, RTreeObject, AABB};

use crate::instances::{expand, Expansion};
use crate::outline::{map, page_outline, ArcSampler, Seg};
use crate::schema::{
    cubic_point, BoxMm, Corner, FigSmithDocV1, Id, Point, Pose, Route, SceneNode, SceneTree, Spine,
    TextAlign, TextNode, MM_PER_PT, PLATE_ASPECT, STANDARD_PORTS,
};

use crate::typeset::{layout_lines, path_text, LineRun, PathTextLayout};

// ---------------------------------------------------------------------------------------------
// Affine algebra
// ---------------------------------------------------------------------------------------------

/// 2-D affine map `x' = a·x + c·y + e`, `y' = b·x + d·y + f` (y down, mm).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Affine {
    pub a: f64,
    pub b: f64,
    pub c: f64,
    pub d: f64,
    pub e: f64,
    pub f: f64,
}

impl Affine {
    pub const IDENTITY: Affine = Affine {
        a: 1.0,
        b: 0.0,
        c: 0.0,
        d: 1.0,
        e: 0.0,
        f: 0.0,
    };
    pub fn translate(x: f64, y: f64) -> Self {
        Affine {
            e: x,
            f: y,
            ..Self::IDENTITY
        }
    }
    /// Clockwise rotation in a y-down frame.
    pub fn rotate_deg(deg: f64) -> Self {
        let r = deg.to_radians();
        let (s, c) = r.sin_cos();
        Affine {
            a: c,
            b: s,
            c: -s,
            d: c,
            e: 0.0,
            f: 0.0,
        }
    }
    pub fn scale(s: f64) -> Self {
        Affine {
            a: s,
            d: s,
            ..Self::IDENTITY
        }
    }
    /// Mirror around the center of a local box (keeps the box invariant).
    pub fn flip_in_box(b: &BoxMm, flip_x: bool, flip_y: bool) -> Affine {
        Affine {
            a: if flip_x { -1.0 } else { 1.0 },
            d: if flip_y { -1.0 } else { 1.0 },
            e: if flip_x { 2.0 * b.x + b.w } else { 0.0 },
            f: if flip_y { 2.0 * b.y + b.h } else { 0.0 },
            ..Self::IDENTITY
        }
    }
    /// `self × o` (apply `o` first).
    pub fn then_local(&self, o: &Affine) -> Affine {
        Affine {
            a: self.a * o.a + self.c * o.b,
            b: self.b * o.a + self.d * o.b,
            c: self.a * o.c + self.c * o.d,
            d: self.b * o.c + self.d * o.d,
            e: self.a * o.e + self.c * o.f + self.e,
            f: self.b * o.e + self.d * o.f + self.f,
        }
    }
    pub fn apply(&self, p: Point) -> Point {
        [
            self.a * p[0] + self.c * p[1] + self.e,
            self.b * p[0] + self.d * p[1] + self.f,
        ]
    }
    pub fn apply_vector(&self, v: Point) -> Point {
        [self.a * v[0] + self.c * v[1], self.b * v[0] + self.d * v[1]]
    }
    pub fn inverse(&self) -> Option<Affine> {
        let det = self.a * self.d - self.b * self.c;
        if det.abs() < 1e-15 {
            return None;
        }
        let a = self.d / det;
        let b = -self.b / det;
        let c = -self.c / det;
        let d = self.a / det;
        Some(Affine {
            a,
            b,
            c,
            d,
            e: -(a * self.e + c * self.f),
            f: -(b * self.e + d * self.f),
        })
    }
    /// Mean magnification `sqrt(|det|)`, used for stroke widths and tile sizes.
    pub fn mean_scale(&self) -> f64 {
        (self.a * self.d - self.b * self.c).abs().sqrt()
    }
    /// Singular values `(sigma_min, sigma_max)` of the linear part, computed via the
    /// cancellation-free `hypot` + `|det|/sigma_max` factorization (immune to `s1^2 - 4*det^2`
    /// underflow/overflow across the full IEEE-754 exponent range, including reflections).
    pub fn singular_values(&self) -> (f64, f64) {
        let (a, b, c, d) = (self.a, self.b, self.c, self.d);
        let e = (a + d).hypot(b - c);
        let f = (a - d).hypot(b + c);
        let max = 0.5 * (e + f);
        if !max.is_finite() || max == 0.0 {
            return (0.0, if max.is_finite() { 0.0 } else { max });
        }
        // Divide by `max` before multiplying to prevent intermediate `a*d` overflow.
        let min = ((a / max) * d - (b / max) * c).abs().min(max);
        (min, max)
    }
    /// Map a local box to its world AABB.
    pub fn map_box(&self, b: &BoxMm) -> BoxMm {
        let pts = [
            self.apply([b.x, b.y]),
            self.apply([b.max_x(), b.y]),
            self.apply([b.x, b.max_y()]),
            self.apply([b.max_x(), b.max_y()]),
        ];
        aabb_of(&pts).unwrap_or(*b)
    }
}

/// `translate(origin) × rotate(clockwise) × skew(skewX, skewY) × scale(sx, sy)` (§3, Pro §5).
///
/// The shear is the single matrix `[1 tan(skewX); tan(skewY) 1]` (not two chained shears), which
/// is what the Web Studio paints. With no non-uniform fields this is exactly the V1 algebra.
pub fn pose_affine(p: &Pose) -> Affine {
    let base = Affine::translate(p.origin_mm[0], p.origin_mm[1])
        .then_local(&Affine::rotate_deg(p.rotation_deg));
    if p.is_uniform() {
        return base.then_local(&Affine::scale(p.scale));
    }
    let tan = |deg: Option<f64>| deg.unwrap_or(0.0).to_radians().tan();
    base.then_local(&Affine {
        b: tan(p.skew_y_deg),
        c: tan(p.skew_x_deg),
        ..Affine::IDENTITY
    })
    .then_local(&Affine {
        a: p.scale * p.scale_x.unwrap_or(1.0),
        d: p.scale * p.scale_y.unwrap_or(1.0),
        ..Affine::IDENTITY
    })
}

/// Exact inverse of [`pose_affine`] for any affine (`skewY` is always folded into the rotation).
/// Mirrored maps yield a negative `scaleY`; derived scenes use this, persisted poses never do.
pub fn affine_pose(m: &Affine) -> Pose {
    let sx = m.a.hypot(m.b);
    let (rotation, sx) = if sx > 0.0 { (m.b.atan2(m.a), sx) } else { (0.0, 0.0) };
    let (s, c) = rotation.sin_cos();
    // R⁻¹ × linear part is upper triangular: [sx, tan(skewX)·sy; 0, sy].
    let sy = c * m.d - s * m.c;
    let shear = c * m.c + s * m.d;
    let mut p = Pose::uniform([m.e, m.f], rotation.to_degrees(), 1.0);
    p.scale_x = Some(sx);
    p.scale_y = Some(sy);
    p.skew_x_deg = Some(if sy == 0.0 { 0.0 } else { (shear / sy).atan().to_degrees() });
    p
}

/// AABB of a point set.
pub fn aabb_of(pts: &[Point]) -> Option<BoxMm> {
    let first = pts.first()?;
    let (mut x0, mut y0, mut x1, mut y1) = (first[0], first[1], first[0], first[1]);
    for p in pts {
        x0 = x0.min(p[0]);
        y0 = y0.min(p[1]);
        x1 = x1.max(p[0]);
        y1 = y1.max(p[1]);
    }
    Some(BoxMm {
        x: x0,
        y: y0,
        w: x1 - x0,
        h: y1 - y0,
    })
}

fn inflate(b: BoxMm, r: f64) -> BoxMm {
    BoxMm {
        x: b.x - r,
        y: b.y - r,
        w: b.w + 2.0 * r,
        h: b.h + 2.0 * r,
    }
}

/// Exact analytical world AABB of a path after applying affine transform `m` (solving cubic
/// derivative extrema `B'(t) = 0` per axis in world space rather than rotating a local AABB).
pub fn segs_world_bounds(segs: &[Seg], m: &Affine) -> Option<BoxMm> {
    if segs.is_empty() {
        return None;
    }
    let mapped = map(segs, m);
    let mut min_x = f64::INFINITY;
    let mut min_y = f64::INFINITY;
    let mut max_x = f64::NEG_INFINITY;
    let mut max_y = f64::NEG_INFINITY;
    let mut include = |p: Point| {
        if p[0].is_finite() && p[1].is_finite() {
            min_x = min_x.min(p[0]);
            min_y = min_y.min(p[1]);
            max_x = max_x.max(p[0]);
            max_y = max_y.max(p[1]);
        }
    };
    let mut cur = [0.0, 0.0];
    let mut start = [0.0, 0.0];
    let mut any = false;
    for s in &mapped {
        match *s {
            Seg::M(p) => {
                cur = p;
                start = p;
                include(p);
                any = true;
            }
            Seg::L(p) => {
                include(cur);
                include(p);
                cur = p;
                any = true;
            }
            Seg::C(c1, c2, p3) => {
                let p0 = cur;
                include(p0);
                include(p3);
                for axis in 0..2 {
                    let qa = -p0[axis] + 3.0 * c1[axis] - 3.0 * c2[axis] + p3[axis];
                    let qb = 2.0 * (p0[axis] - 2.0 * c1[axis] + c2[axis]);
                    let qc = c1[axis] - p0[axis];
                    let mut roots = [f64::NAN; 2];
                    let mut rcount = 0usize;
                    if qa.abs() < 1e-12 {
                        if qb.abs() > 1e-12 {
                            roots[0] = -qc / qb;
                            rcount = 1;
                        }
                    } else {
                        let disc = qb * qb - 4.0 * qa * qc;
                        if disc >= 0.0 {
                            let sq = disc.sqrt();
                            roots[0] = (-qb - sq) / (2.0 * qa);
                            roots[1] = (-qb + sq) / (2.0 * qa);
                            rcount = 2;
                        }
                    }
                    for &t in &roots[..rcount] {
                        if t > 0.0 && t < 1.0 {
                            include(cubic_point(p0, c1, c2, p3, t));
                        }
                    }
                }
                cur = p3;
                any = true;
            }
            Seg::Z => {
                cur = start;
            }
        }
    }
    if any && min_x.is_finite() && max_x.is_finite() && min_y.is_finite() && max_y.is_finite() {
        Some(BoxMm {
            x: min_x,
            y: min_y,
            w: (max_x - min_x).max(0.0),
            h: (max_y - min_y).max(0.0),
        })
    } else {
        None
    }
}

/// Convert a [`Spine`] into [`Seg`] commands for exact world-space cubic bounds.
fn spine_segs(s: &Spine) -> Vec<Seg> {
    let mut out = Vec::with_capacity(s.segments.len() + 2);
    out.push(Seg::M(s.start));
    for seg in &s.segments {
        out.push(Seg::C(seg.c1, seg.c2, seg.end));
    }
    if s.closed {
        out.push(Seg::Z);
    }
    out
}

/// Half-width world stroke bleed (mm) outside a node's centerline/outline geometry.
pub fn stroke_bleed_mm(node: &SceneNode, world: &Affine) -> f64 {
    let smax = world.singular_values().1;
    if !smax.is_finite() || smax <= 0.0 {
        return 0.0;
    }
    match node {
        SceneNode::Shape(s) => {
            let main = if s.stroke.is_some() && s.stroke_pt.is_finite() && s.stroke_pt > 0.0 {
                s.stroke_pt * MM_PER_PT * 0.5 * smax
            } else {
                0.0
            };
            let extra = s
                .extra_strokes
                .iter()
                .flatten()
                .filter(|e| e.stroke_pt.is_finite() && e.stroke_pt > 0.0)
                .map(|e| e.stroke_pt * MM_PER_PT * 0.5 * smax)
                .fold(0.0_f64, f64::max);
            main.max(extra)
        }
        SceneNode::VectorPath(vp) => {
            let main = if vp.stroke.is_some() && vp.stroke_pt.is_finite() && vp.stroke_pt > 0.0 {
                vp.stroke_pt * MM_PER_PT * 0.5 * smax
            } else {
                0.0
            };
            let extra = vp
                .extra_strokes
                .iter()
                .flatten()
                .filter(|e| e.stroke_pt.is_finite() && e.stroke_pt > 0.0)
                .map(|e| e.stroke_pt * MM_PER_PT * 0.5 * smax)
                .fold(0.0_f64, f64::max);
            let profile = if vp.stroke.is_some() {
                vp.width_profile
                    .iter()
                    .flatten()
                    .map(|w| w.left_mm.max(w.right_mm) * smax)
                    .filter(|v| v.is_finite() && *v > 0.0)
                    .fold(0.0_f64, f64::max)
            } else {
                0.0
            };
            main.max(extra).max(profile)
        }
        _ => 0.0,
    }
}

/// World bounding box of `nid` including outer stroke half-width bleed (`FIG-006` / preflight).
pub fn world_painted_bounds(
    doc: &FigSmithDocV1,
    geom: &SceneGeometry,
    nid: &Id,
) -> Option<BoxMm> {
    let b = geom.bounds.get(nid).copied()?;
    let node = doc.nodes.get(nid)?;
    let world = geom.world.get(nid).copied().unwrap_or(Affine::IDENTITY);
    let bleed = stroke_bleed_mm(node, &world);
    Some(if bleed > 0.0 { inflate(b, bleed) } else { b })
}

/// Exact world AABB of a single posed leaf node (transforming actual outline/spline geometry
/// for shapes, vector paths, membranes, and DNA instead of rotating an inflated local AABB).
fn leaf_world_bounds(node: &SceneNode, lb: &BoxMm, t: &Affine) -> BoxMm {
    match node {
        SceneNode::Shape(_) | SceneNode::VectorPath(_) => crate::outline::node_outline(node)
            .and_then(|o| segs_world_bounds(&o.segs, t))
            .unwrap_or_else(|| t.map_box(lb)),
        SceneNode::Membrane(n) => {
            let pad = (n.thickness_mm / 2.0) * t.singular_values().1;
            segs_world_bounds(&spine_segs(&n.spine), t)
                .map(|b| inflate(b, pad))
                .unwrap_or_else(|| t.map_box(lb))
        }
        SceneNode::Dna(n) => {
            let pad = n.amplitude_mm * t.singular_values().1;
            segs_world_bounds(&spine_segs(&n.spine), t)
                .map(|b| inflate(b, pad))
                .unwrap_or_else(|| t.map_box(lb))
        }
        _ => t.map_box(lb),
    }
}

// ---------------------------------------------------------------------------------------------
// Text metrics
// ---------------------------------------------------------------------------------------------

/// Supplies local text boxes. Core does not bundle a shaper; `figsmith-export` provides the
/// harfrust/Arimo implementation. Box is relative to the first-baseline alignment anchor.
pub trait TextMetrics {
    fn text_box(&self, node: &TextNode) -> BoxMm;
    /// True when boxes come from real shaping (required for FIG-005 completeness).
    fn is_shaped(&self) -> bool;
    /// Advance (mm) of a single-line string at `font_pt`, excluding letter spacing. Drives word
    /// wrap and text on a path; the default is the [`HeuristicTextMetrics`] mean advance.
    fn advance_mm(&self, text: &str, font_pt: f64, _face: FaceQuery<'_>) -> f64 {
        text.chars().count() as f64 * MEAN_ADVANCE_EM * font_pt * MM_PER_PT
    }
}

/// Typeface requested for a run; engines fall back to Arimo for families they lack.
#[derive(Debug, Clone, Copy, Default)]
pub struct FaceQuery<'a> {
    pub family: Option<&'a str>,
    pub bold: bool,
    pub italic: bool,
}

const MEAN_ADVANCE_EM: f64 = 0.55;

/// Widen an area-text box to its declared `boxWidthMm`, keeping the alignment anchor at x = 0.
pub fn area_text_extent(node: &TextNode, content_width: f64) -> (f64, f64) {
    let w = node.box_width_mm.map_or(content_width, |b| b.max(content_width));
    let x = match node.align {
        TextAlign::Left => 0.0,
        TextAlign::Center => -w / 2.0,
        TextAlign::Right => -w,
    };
    (x, w)
}

/// Deterministic non-shaping estimate (fixed advance per scalar). Used for interactive
/// bounds before shaping is available; auditor rules never treat it as shaped evidence.
#[derive(Debug, Clone, Copy)]
pub struct HeuristicTextMetrics {
    pub advance_em: f64,
    pub ascent_em: f64,
    pub descent_em: f64,
}

impl Default for HeuristicTextMetrics {
    fn default() -> Self {
        // Arimo-like vertical metrics; 0.55 em mean advance.
        Self {
            advance_em: MEAN_ADVANCE_EM,
            ascent_em: 0.905,
            descent_em: 0.212,
        }
    }
}

/// Text lines (explicit LF breaks only) as scalar counts.
pub fn text_lines(node: &TextNode) -> Vec<usize> {
    let joined: String = node.runs.iter().map(|r| r.text.as_str()).collect();
    joined.split('\n').map(|l| l.chars().count()).collect()
}

fn wrapped_line_chars(node: &TextNode, metrics: &dyn TextMetrics) -> Vec<usize> {
    if node.box_width_mm.is_none() {
        return text_lines(node);
    }
    layout_lines(node, metrics)
        .iter()
        .map(|l| l.iter().map(|r| r.text.chars().count()).sum())
        .collect()
}

impl TextMetrics for HeuristicTextMetrics {
    fn text_box(&self, node: &TextNode) -> BoxMm {
        let em = node.font_pt * MM_PER_PT;
        let lines = wrapped_line_chars(node, self);
        let max_chars = lines.iter().copied().max().unwrap_or(0) as f64;
        let content = max_chars * (self.advance_em + node.letter_spacing()) * em;
        let n = lines.len().max(1) as f64;
        let top = -self.ascent_em * em;
        let h = self.ascent_em * em
            + (n - 1.0) * node.line_height_em() * em
            + self.descent_em * em;
        let (x, w) = area_text_extent(node, content);
        BoxMm { x, y: top, w, h }
    }
    fn is_shaped(&self) -> bool {
        false
    }
    fn advance_mm(&self, text: &str, font_pt: f64, _face: FaceQuery<'_>) -> f64 {
        text.chars().count() as f64 * self.advance_em * font_pt * MM_PER_PT
    }
}

// ---------------------------------------------------------------------------------------------
// Scene geometry
// ---------------------------------------------------------------------------------------------

/// Resolved world geometry for every node.
#[derive(Debug, Clone, Default)]
pub struct SceneGeometry {
    /// World transform of posed nodes (and parent transform for derived nodes).
    pub world: BTreeMap<Id, Affine>,
    /// Local (pre-pose) boxes of posed leaf nodes.
    pub local: BTreeMap<Id, BoxMm>,
    /// World AABB of every node whose geometry is resolvable.
    pub bounds: BTreeMap<Id, BoxMm>,
    /// Connector routes in world mm (polyline, or 4 Bézier points for `curve`).
    pub routes: BTreeMap<Id, Vec<Point>>,
    /// Exact vector paths for `AutoOrthogonal` / `AutoOrganic` connectors from `figsmith-geom`.
    pub route_paths: BTreeMap<Id, Vec<Seg>>,
    /// Wrapped lines of area text (`boxWidthMm`), so renderers without a shaper agree with it.
    pub text_lines: BTreeMap<Id, Vec<Vec<LineRun>>>,
    /// Glyph placement of text on a path.
    pub path_text: BTreeMap<Id, PathTextLayout>,
    /// Expanded scene when symbols or repeats are present. `bounds` and `routes` above already
    /// include every instance; `world` and `local` stay those of the authored nodes.
    pub expanded: Option<Box<ExpandedScene>>,
}

/// Symbols and repeats resolved to plain nodes, with their own geometry.
#[derive(Debug, Clone)]
pub struct ExpandedScene {
    pub scene: Expansion,
    pub tree: SceneTree,
    pub geom: SceneGeometry,
}

fn spine_box(s: &Spine) -> Option<BoxMm> {
    let mut pts = vec![s.start];
    for seg in &s.segments {
        pts.extend([seg.c1, seg.c2, seg.end]);
    }
    aabb_of(&pts)
}

/// Icon local box height from its credit viewBox aspect (square if unresolved).
pub fn icon_height(doc: &FigSmithDocV1, icon_id: &Id, width: f64) -> f64 {
    doc.attribution
        .get(icon_id)
        .map(|c| width * c.view_box[1] / c.view_box[0])
        .unwrap_or(width)
}

/// Local box of a posed leaf node (None for groups and derived nodes).
pub fn local_box(
    doc: &FigSmithDocV1,
    node: &SceneNode,
    metrics: &dyn TextMetrics,
) -> Option<BoxMm> {
    let b = |w: f64, h: f64| BoxMm {
        x: 0.0,
        y: 0.0,
        w,
        h,
    };
    match node {
        SceneNode::Icon(n) => Some(b(n.width_mm, icon_height(doc, &n.icon_id, n.width_mm))),
        SceneNode::Membrane(n) => spine_box(&n.spine).map(|x| inflate(x, n.thickness_mm / 2.0)),
        SceneNode::Dna(n) => spine_box(&n.spine).map(|x| inflate(x, n.amplitude_mm)),
        SceneNode::ParametricProtein(n) => Some(b(n.width_mm, n.height_mm)),
        SceneNode::DataPlot(n) => Some(b(n.width_mm, n.height_mm)),
        SceneNode::Microplate(n) => Some(b(n.width_mm, n.width_mm / PLATE_ASPECT)),
        SceneNode::Labware(n) => Some(b(n.width_mm, n.height_mm)),
        SceneNode::Text(n) => Some(metrics.text_box(n)),
        SceneNode::Shape(n) => Some(b(n.width_mm, n.height_mm)),
        SceneNode::VectorPath(n) => n.local_bounds(),
        SceneNode::LinkedPanel(n) => Some(b(n.width_mm, n.height_mm)),
        SceneNode::Group(_) | SceneNode::Connector(_) | SceneNode::ScaleBar(_) => None,
    }
}

/// Scale bar local box within its panel (needs calibrated PNG media with finite positive bounds, `P1-FS-2`).
pub fn scale_bar_local_box(
    doc: &FigSmithDocV1,
    bar: &crate::schema::ScaleBarNode,
) -> Option<BoxMm> {
    let SceneNode::LinkedPanel(panel) = doc.nodes.get(&bar.panel_id)? else {
        return None;
    };
    if !(panel.width_mm.is_finite()
        && panel.width_mm > 0.0
        && panel.height_mm.is_finite()
        && panel.height_mm > 0.0)
    {
        return None;
    }
    let media = &doc.provenance.get(&panel.source_id)?.current()?.media;
    let um_per_px = media.um_per_px?;
    let native = media.native_px?;
    // A crop magnifies the image: only the visible fraction of its pixels spans the panel.
    let visible = panel.crop_rect.map_or(1.0, |c| c.w);
    if !(um_per_px.is_finite()
        && um_per_px > 0.0
        && native[0] > 0
        && native[1] > 0
        && visible.is_finite()
        && visible > 0.0
        && bar.length_um.is_finite()
        && bar.length_um > 0.0
        && bar.stroke_pt.is_finite()
        && bar.stroke_pt >= 0.0
        && bar.font_pt.is_finite()
        && bar.font_pt >= 0.0
        && bar.inset_mm[0].is_finite()
        && bar.inset_mm[1].is_finite())
    {
        return None;
    }
    let denom = um_per_px * (native[0] as f64) * visible;
    if !(denom.is_finite() && denom > 0.0) {
        return None;
    }
    let w = (bar.length_um * panel.width_mm) / denom;
    let h = bar.stroke_pt * MM_PER_PT + bar.font_pt * MM_PER_PT * 1.2;
    if !(w.is_finite() && w > 0.0 && h.is_finite() && h > 0.0) {
        return None;
    }
    let [ix, iy] = bar.inset_mm;
    let (x, y) = match bar.corner {
        Corner::Tl => (ix, iy),
        Corner::Tr => (panel.width_mm - ix - w, iy),
        Corner::Bl => (ix, panel.height_mm - iy - h),
        Corner::Br => (panel.width_mm - ix - w, panel.height_mm - iy - h),
    };
    if !(x.is_finite() && y.is_finite()) {
        return None;
    }
    Some(BoxMm { x, y, w, h })
}

fn format_scale_bar_num(v: f64) -> String {
    let mut s = format!("{v:.3}");
    if s.contains('.') {
        while s.ends_with('0') {
            s.pop();
        }
        if s.ends_with('.') {
            s.pop();
        }
    }
    if s == "-0" {
        "0".to_owned()
    } else {
        s
    }
}

/// Visual local bounding box of a scale bar inside its panel, unioning the bar width from
/// [`scale_bar_local_box`] with the centered scale label text width (`FIG-009` overflow check).
pub fn scale_bar_visual_local_box(
    doc: &FigSmithDocV1,
    bar: &crate::schema::ScaleBarNode,
) -> Option<BoxMm> {
    let lb = scale_bar_local_box(doc, bar)?;
    let val = match bar.unit {
        crate::schema::ScaleUnit::Nm => bar.length_um * 1000.0,
        crate::schema::ScaleUnit::Um => bar.length_um,
        crate::schema::ScaleUnit::Mm => bar.length_um / 1000.0,
    };
    let label = format!("{} {}", format_scale_bar_num(val), bar.unit.as_str());
    let label_w = (label.chars().count() as f64) * MEAN_ADVANCE_EM * bar.font_pt * MM_PER_PT;
    let cx = lb.x + lb.w / 2.0;
    let x0 = lb.x.min(cx - label_w / 2.0);
    let x1 = lb.max_x().max(cx + label_w / 2.0);
    Some(BoxMm {
        x: x0,
        y: lb.y,
        w: (x1 - x0).max(0.0),
        h: lb.h,
    })
}

/// Batch-route same-scope `AutoOrthogonal` / `AutoOrganic` connectors via
/// [`figsmith_geom::routing::route_batch`] so multi-connector layouts get real parallel-bus
/// nudging and orthogonal crossing-jump bridge arcs.
pub fn route_scope_connectors(
    specs: &[figsmith_geom::ConnectorSpec],
    obstacles: &[figsmith_geom::ObstacleRect],
    options: &figsmith_geom::RouteOptions,
) -> figsmith_geom::GeomResult<Vec<figsmith_geom::RoutedConnector>> {
    figsmith_geom::routing::route_batch(specs, obstacles, options)
}

impl SceneGeometry {
    /// Resolve world transforms and bounds (paint order; groups union their children).
    pub fn build(
        doc: &FigSmithDocV1,
        tree: &SceneTree,
        metrics: &dyn TextMetrics,
    ) -> SceneGeometry {
        let mut g = Self::build_plain(doc, tree, metrics, &BTreeMap::new());
        // `validate` already proved the expansion possible; an unvalidated document that cannot
        // be expanded simply keeps its authored geometry.
        let Ok(Some(scene)) = expand(doc) else {
            return g;
        };
        let Ok(etree) = SceneTree::build(&scene.doc) else {
            return g;
        };
        let geom = Self::build_plain(&scene.doc, &etree, metrics, &scene.symbol_boxes);
        for nid in &tree.order {
            match geom.bounds.get(nid) {
                Some(b) => g.bounds.insert(nid.clone(), *b),
                None => g.bounds.remove(nid),
            };
            if let Some(r) = geom.routes.get(nid) {
                g.routes.insert(nid.clone(), r.clone());
            }
            if let Some(rp) = geom.route_paths.get(nid) {
                g.route_paths.insert(nid.clone(), rp.clone());
            }
        }
        g.expanded = Some(Box::new(ExpandedScene {
            scene,
            tree: etree,
            geom,
        }));
        g
    }

    fn build_plain(
        doc: &FigSmithDocV1,
        tree: &SceneTree,
        metrics: &dyn TextMetrics,
        symbol_boxes: &BTreeMap<Id, BoxMm>,
    ) -> SceneGeometry {
        let mut g = SceneGeometry::default();
        // Pass 1: transforms (parents precede children in paint order).
        for nid in &tree.order {
            let parent_t = match tree.parent.get(nid) {
                Some(crate::schema::ParentRef::Group(p)) => {
                    g.world.get(p).copied().unwrap_or(Affine::IDENTITY)
                }
                _ => Affine::IDENTITY,
            };
            let node = &doc.nodes[nid];
            let t = match node.pose() {
                Some(p) => parent_t.then_local(&pose_affine(&p)),
                None => parent_t,
            };
            g.world.insert(nid.clone(), t);
            if let Some(lb) = local_box(doc, node, metrics) {
                g.local.insert(nid.clone(), lb);
                g.bounds.insert(nid.clone(), leaf_world_bounds(node, &lb, &t));
            }
        }
        // Text layout; guide paths may follow the text in paint order, hence a separate pass.
        for nid in &tree.order {
            let SceneNode::Text(t) = &doc.nodes[nid] else {
                continue;
            };
            if t.box_width_mm.is_some() {
                g.text_lines.insert(nid.clone(), layout_lines(t, metrics));
            }
            if let Some(path) = g.guide_path(doc, t) {
                let layout = path_text(
                    t,
                    &ArcSampler::new(&path),
                    g.world[nid].mean_scale(),
                    metrics,
                );
                if let Some(b) = layout.glyphs.iter().copied().reduce(|a, b| a.union(&b)) {
                    g.bounds.insert(nid.clone(), b);
                }
                g.path_text.insert(nid.clone(), layout);
            }
        }
        // Pass 2: derived scale bars (need panel world transforms).
        for nid in &tree.order {
            if let SceneNode::ScaleBar(bar) = &doc.nodes[nid] {
                if let (Some(lb), Some(pt)) =
                    (scale_bar_local_box(doc, bar), g.world.get(&bar.panel_id))
                {
                    g.bounds.insert(nid.clone(), pt.map_box(&lb));
                }
            }
        }
        // Pass 3: groups bottom-up (reverse preorder visits children before parents).
        for nid in tree.order.iter().rev() {
            if let SceneNode::Group(grp) = &doc.nodes[nid] {
                let t = g.world[nid];
                let b = if let Some(panel) = &grp.panel {
                    Some(t.map_box(&panel.frame))
                } else {
                    grp.children
                        .iter()
                        .filter_map(|c| g.bounds.get(c).copied())
                        .chain(symbol_boxes.get(nid).map(|b| t.map_box(b)))
                        .reduce(|a, b| a.union(&b))
                };
                if let Some(b) = b {
                    g.bounds.insert(nid.clone(), b);
                }
            }
        }
        // Pass 4: connectors. Group same-scope AutoOrthogonal/AutoOrganic connectors and route
        // them together with `route_batch` so multi-connector layouts receive parallel-bus nudging
        // and crossing-jump bridge arcs while respecting non-endpoint (and boundary endpoint) boxes.
        struct PendingAutoConn {
            nid: Id,
            from_id: Id,
            to_id: Id,
            stroke_pt: f64,
            route: Route,
            bend_mm: Option<f64>,
            pa: Point,
            na: Point,
            pb: Point,
            nb: Point,
            spec: figsmith_geom::ConnectorSpec,
        }
        let mut auto_scopes: BTreeMap<Option<Id>, Vec<PendingAutoConn>> = BTreeMap::new();
        for nid in &tree.order {
            let SceneNode::Connector(c) = &doc.nodes[nid] else {
                continue;
            };
            let a = port_point(doc, &g, &c.from.node_id, c.from.port.as_str());
            let b = port_point(doc, &g, &c.to.node_id, c.to.port.as_str());
            let Some((pa, na)) = a else { continue };
            let Some((pb, nb)) = b else { continue };
            if matches!(c.route, Route::AutoOrthogonal | Route::AutoOrganic) {
                let style = match c.route {
                    Route::AutoOrthogonal => figsmith_geom::RouteStyle::AutoOrthogonal,
                    _ => figsmith_geom::RouteStyle::AutoOrganic,
                };
                let scope = tree.parent.get(nid).and_then(|p| p.scope()).cloned();
                auto_scopes.entry(scope).or_default().push(PendingAutoConn {
                    nid: nid.clone(),
                    from_id: c.from.node_id.clone(),
                    to_id: c.to.node_id.clone(),
                    stroke_pt: c.stroke_pt,
                    route: c.route,
                    bend_mm: c.bend_mm,
                    pa,
                    na,
                    pb,
                    nb,
                    spec: figsmith_geom::ConnectorSpec {
                        id: nid.as_str().to_owned(),
                        source: figsmith_geom::PortAnchor::new(
                            pa[0],
                            pa[1],
                            normal_to_port_dir(na),
                        ),
                        target: figsmith_geom::PortAnchor::new(
                            pb[0],
                            pb[1],
                            normal_to_port_dir(nb),
                        ),
                        style,
                    },
                });
            } else {
                let route = connector_route_with_bend(c.route, pa, na, pb, nb, c.bend_mm);
                if let Some(bx) = aabb_of(&route) {
                    g.bounds
                        .insert(nid.clone(), inflate(bx, c.stroke_pt * MM_PER_PT / 2.0));
                }
                g.routes.insert(nid.clone(), route);
            }
        }
        let route_opts = figsmith_geom::RouteOptions::default();
        for pending in auto_scopes.values() {
            let Some(rep_nid) = pending.first().map(|p| &p.nid) else {
                continue;
            };
            // Collect all visible non-derived sibling boxes in this scope.
            let scope_obstacles: Vec<(Id, figsmith_geom::ObstacleRect)> = tree
                .order
                .iter()
                .filter(|oid| {
                    tree.same_scope(oid, rep_nid)
                        && tree.effective_visible(doc, oid)
                        && doc
                            .nodes
                            .get(*oid)
                            .is_some_and(|n| !n.is_derived())
                })
                .filter_map(|oid| {
                    let bx = g.bounds.get(oid)?;
                    Some((
                        oid.clone(),
                        figsmith_geom::ObstacleRect::new(
                            oid.as_str(),
                            bx.x,
                            bx.y,
                            bx.max_x(),
                            bx.max_y(),
                            2.0,
                        ),
                    ))
                })
                .collect();

            // Exclude only boxes that strictly contain a connector endpoint in their interior
            // (e.g. interior protein residue pins / custom icon ports); boundary perimeter ports
            // on endpoint boxes and all non-endpoint sibling boxes stay as real obstacles.
            let batch_obstacles: Vec<figsmith_geom::ObstacleRect> = scope_obstacles
                .iter()
                .filter(|(_, obs)| {
                    !pending.iter().any(|c| {
                        obs.contains_interior_point(kurbo::Point::new(c.pa[0], c.pa[1]))
                            || obs.contains_interior_point(kurbo::Point::new(c.pb[0], c.pb[1]))
                    })
                })
                .map(|(_, obs)| obs.clone())
                .collect();
            let specs: Vec<figsmith_geom::ConnectorSpec> =
                pending.iter().map(|c| c.spec.clone()).collect();

            if let Ok(routed_batch) =
                route_scope_connectors(&specs, &batch_obstacles, &route_opts)
            {
                if routed_batch.len() == pending.len() {
                    for (c, routed) in pending.iter().zip(routed_batch) {
                        let segs = crate::appearance::bezpath_to_segs(&routed.path);
                        let pts: Vec<Point> = if !routed.waypoints.is_empty() {
                            routed.waypoints.iter().map(|p| [p.x, p.y]).collect()
                        } else {
                            seg_endpoints(&segs)
                        };
                        let bbox_pts = seg_endpoints(&segs);
                        if let Some(bx) = aabb_of(&bbox_pts).or_else(|| aabb_of(&pts)) {
                            g.bounds
                                .insert(c.nid.clone(), inflate(bx, c.stroke_pt * MM_PER_PT / 2.0));
                        }
                        g.route_paths.insert(c.nid.clone(), segs);
                        g.routes.insert(c.nid.clone(), pts);
                    }
                    continue;
                }
            }

            // Per-connector fallback when the combined batch fails (e.g., one connector unroutable).
            for c in pending {
                let per_obs: Vec<figsmith_geom::ObstacleRect> = scope_obstacles
                    .iter()
                    .filter(|(_, obs)| {
                        !obs.contains_interior_point(kurbo::Point::new(c.pa[0], c.pa[1]))
                            && !obs.contains_interior_point(kurbo::Point::new(c.pb[0], c.pb[1]))
                    })
                    .map(|(_, obs)| obs.clone())
                    .collect();
                let routed = figsmith_geom::routing::route_connector(
                    &c.spec.source,
                    &c.spec.target,
                    c.spec.style,
                    &per_obs,
                    &route_opts,
                )
                .or_else(|_| {
                    let non_end_obs: Vec<figsmith_geom::ObstacleRect> = scope_obstacles
                        .iter()
                        .filter(|(oid, _)| *oid != c.from_id && *oid != c.to_id)
                        .map(|(_, obs)| obs.clone())
                        .collect();
                    figsmith_geom::routing::route_connector(
                        &c.spec.source,
                        &c.spec.target,
                        c.spec.style,
                        &non_end_obs,
                        &route_opts,
                    )
                });
                if let Ok(routed) = routed {
                    let segs = crate::appearance::bezpath_to_segs(&routed.path);
                    let pts: Vec<Point> = if !routed.waypoints.is_empty() {
                        routed.waypoints.iter().map(|p| [p.x, p.y]).collect()
                    } else {
                        seg_endpoints(&segs)
                    };
                    let bbox_pts = seg_endpoints(&segs);
                    if let Some(bx) = aabb_of(&bbox_pts).or_else(|| aabb_of(&pts)) {
                        g.bounds
                            .insert(c.nid.clone(), inflate(bx, c.stroke_pt * MM_PER_PT / 2.0));
                    }
                    g.route_paths.insert(c.nid.clone(), segs);
                    g.routes.insert(c.nid.clone(), pts);
                } else {
                    let route =
                        connector_route_with_bend(c.route, c.pa, c.na, c.pb, c.nb, c.bend_mm);
                    if let Some(bx) = aabb_of(&route) {
                        g.bounds
                            .insert(c.nid.clone(), inflate(bx, c.stroke_pt * MM_PER_PT / 2.0));
                    }
                    g.routes.insert(c.nid.clone(), route);
                }
            }
        }
        g
    }

    /// Page-space guide path of a text node flowing along `pathId`.
    pub fn guide_path(&self, doc: &FigSmithDocV1, t: &TextNode) -> Option<Vec<Seg>> {
        let pid = t.path_id.as_ref()?;
        let outline = page_outline(doc, pid)?;
        Some(map(&outline.segs, self.world.get(pid)?))
    }
}

/// Route points with optional V2 signed `bend_mm` override for `Route::Curve`.
/// When `bend_mm` is `None` (Auto), preserves exact V1 [`connector_route`] geometry.
/// When `Some(bend)` on `Route::Curve`, uses quadratic control `(A+B)/2 + 2·bend·unitNormal`
/// degree-elevated to cubic Bézier control points.
pub fn connector_route_with_bend(
    route: Route,
    a: Point,
    na: Point,
    b: Point,
    nb: Point,
    bend_mm: Option<f64>,
) -> Vec<Point> {
    if route == Route::Curve {
        if let Some(bend) = bend_mm {
            let dx = b[0] - a[0];
            let dy = b[1] - a[1];
            let len = (dx * dx + dy * dy).sqrt();
            if len > 1e-12 {
                let nx = -dy / len;
                let ny = dx / len;
                let q = [
                    (a[0] + b[0]) / 2.0 + 2.0 * bend * nx,
                    (a[1] + b[1]) / 2.0 + 2.0 * bend * ny,
                ];
                let c1 = [
                    a[0] + (2.0 / 3.0) * (q[0] - a[0]),
                    a[1] + (2.0 / 3.0) * (q[1] - a[1]),
                ];
                let c2 = [
                    b[0] + (2.0 / 3.0) * (q[0] - b[0]),
                    b[1] + (2.0 / 3.0) * (q[1] - b[1]),
                ];
                return vec![a, c1, c2, b];
            }
        }
    }
    connector_route(route, a, na, b, nb)
}

/// Route points: straight `[a,b]`; orthogonal midpoint-x dogleg; curve cubic controls on the
/// outward normals at one third of the endpoint distance (§3).
pub fn connector_route(route: Route, a: Point, na: Point, b: Point, nb: Point) -> Vec<Point> {
    match route {
        Route::Straight => vec![a, b],
        Route::Orthogonal | Route::AutoOrthogonal => {
            let mx = (a[0] + b[0]) / 2.0;
            vec![a, [mx, a[1]], [mx, b[1]], b]
        }
        Route::Curve | Route::AutoOrganic => {
            let d = ((b[0] - a[0]).powi(2) + (b[1] - a[1]).powi(2)).sqrt() / 3.0;
            vec![
                a,
                [a[0] + na[0] * d, a[1] + na[1] * d],
                [b[0] + nb[0] * d, b[1] + nb[1] * d],
                b,
            ]
        }
    }
}

fn normal_to_port_dir(n: Point) -> figsmith_geom::PortDir {
    let len = n[0].hypot(n[1]);
    if len < 1e-6 {
        return figsmith_geom::PortDir::Auto;
    }
    if n[0].abs() >= n[1].abs() {
        if n[0] >= 0.0 {
            figsmith_geom::PortDir::East
        } else {
            figsmith_geom::PortDir::West
        }
    } else if n[1] >= 0.0 {
        figsmith_geom::PortDir::South
    } else {
        figsmith_geom::PortDir::North
    }
}

fn seg_endpoints(segs: &[Seg]) -> Vec<Point> {
    let mut pts = Vec::new();
    for s in segs {
        match *s {
            Seg::M(p) | Seg::L(p) => pts.push(p),
            Seg::C(a, b, c) => {
                pts.push(a);
                pts.push(b);
                pts.push(c);
            }
            Seg::Z => {}
        }
    }
    pts
}

/// Flatten a route into a polyline (curves sampled at 16 steps).
pub fn route_polyline(route: Route, pts: &[Point]) -> Vec<Point> {
    if route == Route::Curve && pts.len() == 4 {
        (0..=16)
            .map(|i| cubic_point(pts[0], pts[1], pts[2], pts[3], i as f64 / 16.0))
            .collect()
    } else {
        pts.to_vec()
    }
}

/// Flatten exact [`Seg`] commands (e.g., `AutoOrganic` cubics or `AutoOrthogonal` crossing-jump
/// arcs in `SceneGeometry::route_paths`) into a polyline for crossing intersection queries.
pub fn flatten_segs(segs: &[Seg], cubic_steps: usize) -> Vec<Point> {
    let steps = cubic_steps.max(2);
    let mut pts = Vec::new();
    let mut cur = [0.0, 0.0];
    let mut start = [0.0, 0.0];
    for s in segs {
        match *s {
            Seg::M(p) => {
                cur = p;
                start = p;
                pts.push(p);
            }
            Seg::L(p) => {
                cur = p;
                pts.push(p);
            }
            Seg::C(c1, c2, p3) => {
                let p0 = cur;
                for i in 1..=steps {
                    pts.push(cubic_point(p0, c1, c2, p3, i as f64 / steps as f64));
                }
                cur = p3;
            }
            Seg::Z => {
                if (cur[0] - start[0]).hypot(cur[1] - start[1]) > 1e-9 {
                    pts.push(start);
                }
                cur = start;
            }
        }
    }
    pts
}

fn normalize(v: Point) -> Point {
    let l = (v[0] * v[0] + v[1] * v[1]).sqrt();
    if l < 1e-12 {
        [0.0, 0.0]
    } else {
        [v[0] / l, v[1] / l]
    }
}

/// All anchor ports of a node: `(name, world point, outward unit normal)`.
pub fn node_ports(
    doc: &FigSmithDocV1,
    geom: &SceneGeometry,
    nid: &Id,
) -> Vec<(String, Point, Point)> {
    let Some(node) = doc.nodes.get(nid) else {
        return Vec::new();
    };
    if node.is_derived() {
        return Vec::new();
    }
    let t = geom.world.get(nid).copied().unwrap_or(Affine::IDENTITY);
    let (lb, tt) = match geom.local.get(nid) {
        Some(lb) => (*lb, t),
        None => match geom.bounds.get(nid) {
            // Groups: use their world AABB edges.
            Some(b) => (*b, Affine::IDENTITY),
            None => return Vec::new(),
        },
    };
    let c = lb.center();
    let local = [
        ([c[0], lb.y], [0.0, -1.0]),
        ([lb.max_x(), c[1]], [1.0, 0.0]),
        ([c[0], lb.max_y()], [0.0, 1.0]),
        ([lb.x, c[1]], [-1.0, 0.0]),
    ];
    let mut out: Vec<(String, Point, Point)> = STANDARD_PORTS
        .iter()
        .zip(local.iter())
        .map(|(name, (p, n))| {
            (
                (*name).to_owned(),
                tt.apply(*p),
                normalize(tt.apply_vector(*n)),
            )
        })
        .collect();
    if let SceneNode::Icon(ic) = node {
        if let Some(credit) = doc.attribution.get(&ic.icon_id) {
            let k = ic.width_mm / credit.view_box[0];
            for p in &credit.ports {
                let lp = [p.x * k, p.y * k];
                let n = normalize([lp[0] - c[0], lp[1] - c[1]]);
                out.push((
                    p.name.as_str().to_owned(),
                    t.apply(lp),
                    normalize(t.apply_vector(n)),
                ));
            }
        }
    }
    if let SceneNode::ParametricProtein(prot) = node {
        if prot.pinned_residues.as_ref().is_some_and(|v| !v.is_empty()) {
            if let Ok(spec) = prot.to_protein_spec() {
                if let Ok(proj) =
                    figsmith_bio::protein::project_protein(&spec, prot.width_mm, prot.height_mm)
                {
                    let tf = if node.flip_x() || node.flip_y() {
                        t.then_local(&Affine::flip_in_box(&lb, node.flip_x(), node.flip_y()))
                    } else {
                        t
                    };
                    for rp in &proj.ports {
                        let pt = tf.apply([rp.x_mm, rp.y_mm]);
                        let nrm = normalize(tf.apply_vector(rp.normal_2d));
                        out.push((rp.id.clone(), pt, nrm));
                        if rp.query != rp.id {
                            out.push((rp.query.clone(), pt, nrm));
                        }
                    }
                }
            }
        }
    }
    out
}

fn port_point(
    doc: &FigSmithDocV1,
    geom: &SceneGeometry,
    nid: &Id,
    port: &str,
) -> Option<(Point, Point)> {
    node_ports(doc, geom, nid)
        .into_iter()
        .find(|(n, _, _)| n == port)
        .map(|(_, p, n)| (p, n))
}

// ---------------------------------------------------------------------------------------------
// R-tree index
// ---------------------------------------------------------------------------------------------

/// Axis-aligned scene node entry stored in the `rstar 0.14` spatial index.
#[derive(Debug, Clone, PartialEq)]
pub struct SpatialBounds {
    pub node_id: String,
    pub min: [f64; 2],
    pub max: [f64; 2],
}

impl RTreeObject for SpatialBounds {
    type Envelope = AABB<[f64; 2]>;
    fn envelope(&self) -> Self::Envelope {
        AABB::from_corners(self.min, self.max)
    }
}

/// R-tree over effectively visible node bounds plus paint order.
#[derive(Debug, Clone)]
pub struct SpatialIndex {
    pub tree: RTree<SpatialBounds>,
    pub paint_index: BTreeMap<Id, usize>,
    pub geometry: SceneGeometry,
}

/// Magnetic snap target.
#[derive(Debug, Clone, PartialEq)]
pub struct PortHit {
    pub node_id: Id,
    pub port: String,
    pub at: Point,
    pub distance: f64,
}

/// Guide axis.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum GuideAxis {
    /// Vertical laser line at constant x.
    X,
    /// Horizontal laser line at constant y.
    Y,
}

/// One smart laser guide.
#[derive(Debug, Clone, PartialEq)]
pub struct Guide {
    pub axis: GuideAxis,
    /// Constant coordinate of the guide line.
    pub at: f64,
    /// Partner node (None for the artboard).
    pub partner: Option<Id>,
}

/// Snapped move suggestion.
#[derive(Debug, Clone, PartialEq)]
pub struct GuideSnap {
    pub dx: f64,
    pub dy: f64,
    pub guides: Vec<Guide>,
}

impl SpatialIndex {
    pub fn build(doc: &FigSmithDocV1, tree: &SceneTree, metrics: &dyn TextMetrics) -> SpatialIndex {
        let geometry = SceneGeometry::build(doc, tree, metrics);
        let mut items = Vec::new();
        let mut paint_index = BTreeMap::new();
        for (i, nid) in tree.order.iter().enumerate() {
            paint_index.insert(nid.clone(), i);
            if !tree.effective_visible(doc, nid) {
                continue;
            }
            if let Some(b) = geometry.bounds.get(nid) {
                items.push(SpatialBounds {
                    node_id: nid.as_str().to_owned(),
                    min: [b.x, b.y],
                    max: [b.max_x(), b.max_y()],
                });
            }
        }
        SpatialIndex {
            tree: RTree::bulk_load(items),
            paint_index,
            geometry,
        }
    }

    fn order_of(&self, s: &str) -> usize {
        self.paint_index.get(s).copied().unwrap_or(0)
    }

    /// Nodes whose bounds lie within `tolerance` of `at`, frontmost first.
    pub fn hit(&self, at: Point, tolerance: f64) -> Vec<Id> {
        let env = AABB::from_corners(
            [at[0] - tolerance, at[1] - tolerance],
            [at[0] + tolerance, at[1] + tolerance],
        );
        let mut hits: Vec<&SpatialBounds> = self
            .tree
            .locate_in_envelope_intersecting(env)
            .filter(|b| {
                let dx = (b.min[0] - at[0]).max(0.0).max(at[0] - b.max[0]);
                let dy = (b.min[1] - at[1]).max(0.0).max(at[1] - b.max[1]);
                dx * dx + dy * dy <= tolerance * tolerance
            })
            .collect();
        hits.sort_by(|a, b| {
            self.order_of(&b.node_id)
                .cmp(&self.order_of(&a.node_id))
                .then_with(|| a.node_id.cmp(&b.node_id))
        });
        hits.iter()
            .filter_map(|b| Id::new(b.node_id.clone()).ok())
            .collect()
    }

    /// Visible nodes intersecting the viewport, in paint order (back to front).
    pub fn cull(&self, viewport: &BoxMm) -> Vec<Id> {
        let env = AABB::from_corners(
            [viewport.x, viewport.y],
            [viewport.max_x(), viewport.max_y()],
        );
        let mut ids: Vec<&SpatialBounds> = self.tree.locate_in_envelope_intersecting(env).collect();
        ids.sort_by_key(|b| self.order_of(&b.node_id));
        ids.iter()
            .filter_map(|b| Id::new(b.node_id.clone()).ok())
            .collect()
    }

    /// Nearest anchor port within `radius` mm (ties: node ID, then port name).
    pub fn snap_port(
        &self,
        doc: &FigSmithDocV1,
        at: Point,
        radius: f64,
        exclude: &[Id],
    ) -> Option<PortHit> {
        let env = AABB::from_corners(
            [at[0] - radius, at[1] - radius],
            [at[0] + radius, at[1] + radius],
        );
        let mut best: Option<PortHit> = None;
        let mut cands: Vec<&SpatialBounds> =
            self.tree.locate_in_envelope_intersecting(env).collect();
        cands.sort_by(|a, b| a.node_id.cmp(&b.node_id));
        for c in cands {
            let Ok(nid) = Id::new(c.node_id.clone()) else {
                continue;
            };
            if exclude.contains(&nid) {
                continue;
            }
            for (name, p, _) in node_ports(doc, &self.geometry, &nid) {
                let d = ((p[0] - at[0]).powi(2) + (p[1] - at[1]).powi(2)).sqrt();
                if d > radius {
                    continue;
                }
                let better = match &best {
                    None => true,
                    Some(b) => d < b.distance - 1e-12,
                };
                if better {
                    best = Some(PortHit {
                        node_id: nid.clone(),
                        port: name,
                        at: p,
                        distance: d,
                    });
                }
            }
        }
        best
    }

    /// Smart laser guides: snap the moving box's left/center/right and top/middle/bottom to
    /// other visible boxes and the artboard within `threshold` mm.
    pub fn guides(
        &self,
        doc: &FigSmithDocV1,
        moving: &BoxMm,
        exclude: &[Id],
        threshold: f64,
    ) -> GuideSnap {
        let art = BoxMm {
            x: 0.0,
            y: 0.0,
            w: doc.artboard.width_mm,
            h: doc.artboard.height_mm,
        };
        let mut partners: Vec<(Option<Id>, BoxMm)> = vec![(None, art)];
        let mut all: Vec<&SpatialBounds> = self.tree.iter().collect();
        all.sort_by(|a, b| a.node_id.cmp(&b.node_id));
        for b in all {
            let Ok(nid) = Id::new(b.node_id.clone()) else {
                continue;
            };
            if exclude.contains(&nid) {
                continue;
            }
            partners.push((
                Some(nid),
                BoxMm {
                    x: b.min[0],
                    y: b.min[1],
                    w: b.max[0] - b.min[0],
                    h: b.max[1] - b.min[1],
                },
            ));
        }
        let lines = |b: &BoxMm, axis: GuideAxis| match axis {
            GuideAxis::X => [b.x, b.x + b.w / 2.0, b.max_x()],
            GuideAxis::Y => [b.y, b.y + b.h / 2.0, b.max_y()],
        };
        let mut snap = GuideSnap {
            dx: 0.0,
            dy: 0.0,
            guides: Vec::new(),
        };
        for axis in [GuideAxis::X, GuideAxis::Y] {
            let mine = lines(moving, axis);
            let mut best: Option<(f64, f64, Option<Id>)> = None;
            for (pid, pb) in &partners {
                for target in lines(pb, axis) {
                    for m in mine {
                        let delta = target - m;
                        if delta.abs() <= threshold
                            && best
                                .as_ref()
                                .map(|b| delta.abs() < b.0.abs() - 1e-12)
                                .unwrap_or(true)
                        {
                            best = Some((delta, target, pid.clone()));
                        }
                    }
                }
            }
            if let Some((delta, at, partner)) = best {
                match axis {
                    GuideAxis::X => snap.dx = delta,
                    GuideAxis::Y => snap.dy = delta,
                }
                snap.guides.push(Guide { axis, at, partner });
            }
        }
        snap
    }
}

#[cfg(test)]
mod protein_flip_regression_tests {
    use super::*;
    use crate::schema::{id, ParametricProteinNode, Preset};

    #[test]
    fn flipped_parametric_protein_ports_mirror_across_local_box() {
        let mut pdb = String::new();
        for i in 0..8 {
            let x = (i as f64) * 3.5;
            let y = if i % 2 == 0 { 0.0 } else { 1.5 };
            pdb.push_str(&format!(
                "ATOM  {:5}  CA  ALA A{:4}    {:8.3}{:8.3}{:8.3}  1.00 85.00           C  \n",
                i + 1,
                i + 1,
                x,
                y,
                0.0
            ));
        }

        let make_doc = |flip_x: bool| {
            let mut doc = FigSmithDocV1::new_empty(id("pf"), "Flip", Preset::Nature1Col, 80.0);
            doc.nodes.insert(
                id("prot"),
                SceneNode::ParametricProtein(ParametricProteinNode {
                    id: id("prot"),
                    name: "P".into(),
                    visible: true,
                    locked: false,
                    opacity: 1.0,
                    credit_ids: vec![],
                    origin_mm: [10.0, 15.0],
                    rotation_deg: 0.0,
                    scale: 1.0,
                    flip_x,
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
                    pdb_or_cif: pdb.clone(),
                    format: Some("pdb".into()),
                    render_style: Some("cartoon_ribbon".into()),
                    color_mode: Some("secondary_structure".into()),
                    camera_quat: Some([1.0, 0.0, 0.0, 0.0]),
                    zoom: Some(1.0),
                    pinned_residues: Some(vec!["A:ALA1".into()]),
                }),
            );
            doc.layers[0].roots.push(id("prot"));
            doc
        };

        let doc_unflipped = make_doc(false);
        let tree_u = SceneTree::build(&doc_unflipped).unwrap();
        let geom_u = SceneGeometry::build(&doc_unflipped, &tree_u, &HeuristicTextMetrics::default());
        let ports_u = node_ports(&doc_unflipped, &geom_u, &id("prot"));
        let (_, pt_u, nrm_u) = ports_u.iter().find(|(n, _, _)| n == "A:ALA1").unwrap();

        let doc_flipped = make_doc(true);
        let tree_f = SceneTree::build(&doc_flipped).unwrap();
        let geom_f = SceneGeometry::build(&doc_flipped, &tree_f, &HeuristicTextMetrics::default());
        let ports_f = node_ports(&doc_flipped, &geom_f, &id("prot"));
        let (_, pt_f, nrm_f) = ports_f.iter().find(|(n, _, _)| n == "A:ALA1").unwrap();

        // Mirror around box center x = origin_x (10) + width/2 (20) = 30.0
        let expected_x = 2.0 * 30.0 - pt_u[0];
        assert!(
            (pt_f[0] - expected_x).abs() < 1e-6,
            "flipped port x={} did not mirror unflipped x={} around 30.0 (expected {expected_x})",
            pt_f[0],
            pt_u[0]
        );
        assert!((pt_f[1] - pt_u[1]).abs() < 1e-6);
        assert!((nrm_f[0] + nrm_u[0]).abs() < 1e-6);
        assert!((nrm_f[1] - nrm_u[1]).abs() < 1e-6);
    }
}
