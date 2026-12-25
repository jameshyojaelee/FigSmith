//! Absolute path algebra and node outlines shared by geometry, both SVG lowerings and the §5
//! `Frame`: one definition of every primitive silhouette, arc-length sampling and path data.

use std::f64::consts::{FRAC_PI_2, PI};

use crate::schema::{
    cubic_point, BoxMm, FigSmithDocV1, PathAnchor, SceneNode, ShapeKind, ShapeNode, VectorPathNode,
};
use crate::spatial::Affine;

pub type P = [f64; 2];

/// One absolute path command (quadratics are promoted to cubics on intake).
#[derive(Debug, Clone, PartialEq)]
pub enum Seg {
    M(P),
    L(P),
    C(P, P, P),
    Z,
}

/// Circle-to-cubic constant.
pub const KAPPA: f64 = 0.552_284_749_830_793_4;

pub fn rect(x: f64, y: f64, w: f64, h: f64) -> Vec<Seg> {
    vec![
        Seg::M([x, y]),
        Seg::L([x + w, y]),
        Seg::L([x + w, y + h]),
        Seg::L([x, y + h]),
        Seg::Z,
    ]
}

pub fn rounded_rect(x: f64, y: f64, w: f64, h: f64, r: f64) -> Vec<Seg> {
    let r = r.min(w / 2.0).min(h / 2.0).max(0.0);
    if r <= 1e-9 {
        return rect(x, y, w, h);
    }
    let k = r * (1.0 - KAPPA);
    let (x1, y1) = (x + w, y + h);
    vec![
        Seg::M([x + r, y]),
        Seg::L([x1 - r, y]),
        Seg::C([x1 - k, y], [x1, y + k], [x1, y + r]),
        Seg::L([x1, y1 - r]),
        Seg::C([x1, y1 - k], [x1 - k, y1], [x1 - r, y1]),
        Seg::L([x + r, y1]),
        Seg::C([x + k, y1], [x, y1 - k], [x, y1 - r]),
        Seg::L([x, y + r]),
        Seg::C([x, y + k], [x + k, y], [x + r, y]),
        Seg::Z,
    ]
}

pub fn ellipse(cx: f64, cy: f64, rx: f64, ry: f64) -> Vec<Seg> {
    let (kx, ky) = (rx * KAPPA, ry * KAPPA);
    vec![
        Seg::M([cx + rx, cy]),
        Seg::C([cx + rx, cy + ky], [cx + kx, cy + ry], [cx, cy + ry]),
        Seg::C([cx - kx, cy + ry], [cx - rx, cy + ky], [cx - rx, cy]),
        Seg::C([cx - rx, cy - ky], [cx - kx, cy - ry], [cx, cy - ry]),
        Seg::C([cx + kx, cy - ry], [cx + rx, cy - ky], [cx + rx, cy]),
        Seg::Z,
    ]
}

pub fn polyline(pts: &[P], closed: bool) -> Vec<Seg> {
    let mut out = Vec::with_capacity(pts.len() + 1);
    for (i, p) in pts.iter().enumerate() {
        out.push(if i == 0 { Seg::M(*p) } else { Seg::L(*p) });
    }
    if closed && !out.is_empty() {
        out.push(Seg::Z);
    }
    out
}

pub fn line(a: P, b: P) -> Vec<Seg> {
    vec![Seg::M(a), Seg::L(b)]
}

/// Regular `sides`-gon inscribed in `[0, w] × [0, h]`, starting at the top apex.
pub fn polygon(sides: u32, w: f64, h: f64) -> Vec<Seg> {
    let n = sides.clamp(3, 64) as usize;
    let (cx, cy, rx, ry) = (w / 2.0, h / 2.0, w / 2.0, h / 2.0);
    let mut pts = Vec::with_capacity(n);
    for i in 0..n {
        let theta = -FRAC_PI_2 + (i as f64) * 2.0 * PI / (n as f64);
        pts.push([cx + rx * theta.cos(), cy + ry * theta.sin()]);
    }
    polyline(&pts, true)
}

/// `points`-pointed star inscribed in `[0, w] × [0, h]`, alternating outer/inner radii.
pub fn star(points: u32, inner_ratio: f64, w: f64, h: f64) -> Vec<Seg> {
    let n = points.clamp(3, 64) as usize;
    let ratio = inner_ratio.clamp(0.05, 0.95);
    let (cx, cy, rx, ry) = (w / 2.0, h / 2.0, w / 2.0, h / 2.0);
    let total = n * 2;
    let mut pts = Vec::with_capacity(total);
    for i in 0..total {
        let theta = -FRAC_PI_2 + (i as f64) * PI / (n as f64);
        let scale = if i % 2 == 0 { 1.0 } else { ratio };
        pts.push([cx + rx * scale * theta.cos(), cy + ry * scale * theta.sin()]);
    }
    polyline(&pts, true)
}

/// Closed callout bubble with rounded box and bottom-left pointer tail in `[0, w] × [0, h]`.
pub fn callout(w: f64, h: f64, radius_mm: f64) -> Vec<Seg> {
    let w = w.max(4.0);
    let h = h.max(4.0);
    let tail_h = (h * 0.45).clamp(1.0, 5.0);
    let box_h = h - tail_h;
    let r = radius_mm.min(w.min(box_h) / 2.0).max(0.0);
    let tail_x0 = (w * 0.22).min(w - r - 2.0).max(r + 1.0);
    let tail_w = 4.0_f64.min(w - r - tail_x0 - 1.0).max(1.0);
    let tail_tip_x = (tail_x0 - tail_w * 0.25).max(r * 0.5);
    if r <= 1e-6 {
        return polyline(
            &[
                [0.0, 0.0],
                [w, 0.0],
                [w, box_h],
                [tail_x0 + tail_w, box_h],
                [tail_tip_x, h],
                [tail_x0, box_h],
                [0.0, box_h],
            ],
            true,
        );
    }
    let k = r * (1.0 - KAPPA);
    vec![
        Seg::M([r, 0.0]),
        Seg::L([w - r, 0.0]),
        Seg::C([w - k, 0.0], [w, k], [w, r]),
        Seg::L([w, box_h - r]),
        Seg::C([w, box_h - k], [w - k, box_h], [w - r, box_h]),
        Seg::L([tail_x0 + tail_w, box_h]),
        Seg::L([tail_tip_x, h]),
        Seg::L([tail_x0, box_h]),
        Seg::L([r, box_h]),
        Seg::C([k, box_h], [0.0, box_h - k], [0.0, box_h - r]),
        Seg::L([0.0, r]),
        Seg::C([0.0, k], [k, 0.0], [r, 0.0]),
        Seg::Z,
    ]
}

/// Open curly annotation bracket spanning `[0, w] × [0, h]` (ticks downward, peak at top center).
pub fn bracket_curly(w: f64, h: f64) -> Vec<Seg> {
    let w = w.max(1e-3);
    let h = h.max(1e-3);
    let mid_x = w / 2.0;
    let mid_y = h / 2.0;
    let shoulder = (w * 0.18).min(h * 0.8);
    vec![
        Seg::M([0.0, h]),
        Seg::C([0.0, mid_y], [0.0, mid_y], [shoulder, mid_y]),
        Seg::C([mid_x - shoulder, mid_y], [mid_x, mid_y], [mid_x, 0.0]),
        Seg::C([mid_x, mid_y], [mid_x + shoulder, mid_y], [w - shoulder, mid_y]),
        Seg::C([w, mid_y], [w, mid_y], [w, h]),
    ]
}

/// Convert editable cubic Bézier [`PathAnchor`] list into absolute [`Seg`] commands.
pub fn vector_path_segs(anchors: &[PathAnchor], closed: bool) -> Vec<Seg> {
    let n = anchors.len();
    if n == 0 {
        return Vec::new();
    }
    let mut segs = Vec::with_capacity(n + 1);
    segs.push(Seg::M([anchors[0].x, anchors[0].y]));
    let seg_count = if closed && n >= 2 { n } else { n.saturating_sub(1) };
    for i in 0..seg_count {
        let a = &anchors[i];
        let b = &anchors[(i + 1) % n];
        let c1 = [a.out_x.unwrap_or(a.x), a.out_y.unwrap_or(a.y)];
        let c2 = [b.in_x.unwrap_or(b.x), b.in_y.unwrap_or(b.y)];
        let straight = (c1[0] - a.x).hypot(c1[1] - a.y) <= 1e-7
            && (c2[0] - b.x).hypot(c2[1] - b.y) <= 1e-7;
        if straight {
            segs.push(Seg::L([b.x, b.y]));
        } else {
            segs.push(Seg::C(c1, c2, [b.x, b.y]));
        }
    }
    if closed && n >= 2 {
        segs.push(Seg::Z);
    }
    segs
}

/// Map every point of a path through an affine transform.
pub fn map(segs: &[Seg], m: &Affine) -> Vec<Seg> {
    segs.iter()
        .map(|s| match s {
            Seg::M(p) => Seg::M(m.apply(*p)),
            Seg::L(p) => Seg::L(m.apply(*p)),
            Seg::C(a, b, c) => Seg::C(m.apply(*a), m.apply(*b), m.apply(*c)),
            Seg::Z => Seg::Z,
        })
        .collect()
}

/// Compact deterministic decimal (≤4 fractional digits, no exponent, no negative zero).
pub fn num(v: f64) -> String {
    if !v.is_finite() {
        return "0".into();
    }
    let mut s = format!("{:.4}", v);
    if s.contains('.') {
        while s.ends_with('0') {
            s.pop();
        }
        if s.ends_with('.') {
            s.pop();
        }
    }
    if s == "-0" {
        s = "0".into();
    }
    s
}

pub fn svg_d(segs: &[Seg]) -> String {
    let mut s = String::with_capacity(segs.len() * 16);
    for seg in segs {
        if !s.is_empty() {
            s.push(' ');
        }
        match seg {
            Seg::M(p) => s.push_str(&format!("M{} {}", num(p[0]), num(p[1]))),
            Seg::L(p) => s.push_str(&format!("L{} {}", num(p[0]), num(p[1]))),
            Seg::C(a, b, c) => s.push_str(&format!(
                "C{} {} {} {} {} {}",
                num(a[0]),
                num(a[1]),
                num(b[0]),
                num(b[1]),
                num(c[0]),
                num(c[1])
            )),
            Seg::Z => s.push('Z'),
        }
    }
    s
}

/// Outline of a primitive shape in its local box `(0,0,w,h)`.
pub fn shape_segs(n: &ShapeNode) -> Vec<Seg> {
    let (w, h) = (n.width_mm, n.height_mm);
    let corner_r = n.corner_radius_mm.unwrap_or(n.radius_mm);
    match n.kind {
        ShapeKind::Rect => rounded_rect(0.0, 0.0, w, h, corner_r),
        ShapeKind::Ellipse => ellipse(w / 2.0, h / 2.0, w / 2.0, h / 2.0),
        ShapeKind::Line => line([0.0, 0.0], [w, h]),
        ShapeKind::Polygon => polygon(n.sides.unwrap_or(6), w, h),
        ShapeKind::Star => star(
            n.sides.unwrap_or(5),
            n.inner_radius_ratio.unwrap_or(0.45),
            w,
            h,
        ),
        ShapeKind::Callout => callout(w, h, if corner_r > 0.0 { corner_r } else { 2.5 }),
        ShapeKind::Bracket => bracket_curly(w, h),
    }
}

/// All contours of a (possibly compound) vector path.
pub fn compound_path_segs(n: &VectorPathNode) -> Vec<Seg> {
    n.contours()
        .flat_map(|(anchors, closed)| vector_path_segs(anchors, closed))
        .collect()
}

/// Local outline, "is closed" and "even-odd" of a node usable as a clip or guide path.
pub struct Outline {
    pub segs: Vec<Seg>,
    pub closed: bool,
    pub evenodd: bool,
}

/// Local outline (flip already applied) of a `Shape` or `VectorPath`; `None` for other nodes.
pub fn node_outline(node: &SceneNode) -> Option<Outline> {
    let (segs, closed, evenodd, b) = match node {
        SceneNode::Shape(n) => (
            shape_segs(n),
            !matches!(n.kind, ShapeKind::Line | ShapeKind::Bracket),
            false,
            BoxMm {
                x: 0.0,
                y: 0.0,
                w: n.width_mm,
                h: n.height_mm,
            },
        ),
        SceneNode::VectorPath(n) => (
            compound_path_segs(n),
            n.closed,
            n.is_evenodd(),
            n.local_bounds()?,
        ),
        _ => return None,
    };
    let segs = if node.flip_x() || node.flip_y() {
        map(&segs, &Affine::flip_in_box(&b, node.flip_x(), node.flip_y()))
    } else {
        segs
    };
    Some(Outline {
        segs,
        closed,
        evenodd,
    })
}

/// Look a guide path up in the page.
pub fn page_outline(doc: &FigSmithDocV1, id: &crate::schema::Id) -> Option<Outline> {
    node_outline(doc.nodes.get(id)?)
}

/// Chords per cubic when measuring arc length (same as the Web Studio).
const CHORDS: usize = 32;

/// Arc-length parameterization of a path. Moves between contours have no length and are never
/// interpolated, exactly like the Web Studio sampler, so repeats land on identical points.
#[derive(Debug, Clone, Default)]
pub struct ArcSampler {
    pts: Vec<P>,
    cum: Vec<f64>,
    /// `is_jump[i]`: the pen was lifted between points `i - 1` and `i`.
    is_jump: Vec<bool>,
}

impl ArcSampler {
    pub fn new(segs: &[Seg]) -> ArcSampler {
        let mut pts: Vec<P> = Vec::new();
        let mut is_jump: Vec<bool> = Vec::new();
        let (mut cur, mut start) = ([0.0, 0.0], [0.0, 0.0]);
        for s in segs {
            match s {
                Seg::M(p) => {
                    cur = *p;
                    start = cur;
                    is_jump.push(!pts.is_empty());
                    pts.push(cur);
                }
                Seg::L(p) => {
                    cur = *p;
                    pts.push(cur);
                }
                Seg::C(a, b, c) => {
                    pts.extend(
                        (1..=CHORDS).map(|i| cubic_point(cur, *a, *b, *c, i as f64 / CHORDS as f64)),
                    );
                    cur = *c;
                }
                Seg::Z => {
                    if (start[0] - cur[0]).hypot(start[1] - cur[1]) > 1e-6 {
                        pts.push(start);
                        cur = start;
                    }
                }
            }
            is_jump.resize(pts.len(), false);
        }
        let mut cum = Vec::with_capacity(pts.len());
        let mut total = 0.0;
        for (i, p) in pts.iter().enumerate() {
            if i > 0 && !is_jump[i] {
                total += (p[0] - pts[i - 1][0]).hypot(p[1] - pts[i - 1][1]);
            }
            cum.push(total);
        }
        ArcSampler { pts, cum, is_jump }
    }

    pub fn length(&self) -> f64 {
        self.cum.last().copied().unwrap_or(0.0)
    }

    /// True when the pen draws a chord of nonzero length from point `i - 1` to point `i`.
    fn draws(&self, i: usize) -> bool {
        !self.is_jump[i] && self.cum[i] - self.cum[i - 1] > 1e-12
    }

    /// Point and tangent angle (degrees, clockwise) at a clamped arc distance.
    pub fn at(&self, dist: f64) -> (P, f64) {
        let Some(first) = self.pts.first() else {
            return ([0.0, 0.0], 0.0);
        };
        if self.pts.len() < 2 || self.length() <= 1e-9 {
            return (*first, 0.0);
        }
        let d = dist.clamp(0.0, self.length());
        let hi = self.cum.partition_point(|c| *c < d).clamp(1, self.pts.len() - 1);
        // On a move or a zero-length chord, use the next drawn chord, else the previous one.
        let hi = (hi..self.pts.len())
            .chain((1..hi).rev())
            .find(|i| self.draws(*i))
            .unwrap_or(hi);
        let (a, b) = (self.pts[hi - 1], self.pts[hi]);
        let seg = self.cum[hi] - self.cum[hi - 1];
        let f = if seg > 0.0 {
            ((d - self.cum[hi - 1]) / seg).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let (dx, dy) = (b[0] - a[0], b[1] - a[1]);
        ([a[0] + dx * f, a[1] + dy * f], dy.atan2(dx).to_degrees())
    }
}
