//! Pure-Rust publication-grade scientific data-plot renderer for [`DataBoundPlotNode`].
//!
//! Produces deterministic, *Nature*/Tufte-styled vector geometry (white plot area, crisp left and
//! bottom axis spines, outward ticks, optional dashed reference lines, and all 7 `DataPlotKind`
//! variants) in local physical millimeters `[0, width_mm] × [0, height_mm]`.
//!
//! Shared by both the WASM display-list lowerer (`figsmith-wasm`) and the CLI SVG renderer
//! (`figsmith-cli`), guaranteeing identical vector geometry across interactive canvas, SVG, PDF,
//! and raster exports.

use std::collections::BTreeMap;
use std::fmt::Write as _;

use crate::outline::{ellipse, line, num, polyline, rect, svg_d, Seg, P};
use crate::schema::{
    DataBoundPlotNode, DataPlotKind, DataPlotPoint, DataPlotSeries, DataPlotShape, PathLineCap,
    PathLineJoin, TextAlign, MM_PER_PT,
};

const SPINE_COLOR: &str = "#1E293B";
const TICK_TEXT_COLOR: &str = "#334155";
const LABEL_TEXT_COLOR: &str = "#0F172A";
const REF_LINE_DEFAULT_COLOR: &str = "#64748B";
const REF_LABEL_COLOR: &str = "#475569";
const LEADER_COLOR: &str = "#94A3B8";
const FALLBACK_SERIES_COLOR: &str = "#0072B2";
const FONT_STACK: &str = "Arimo, 'STIX Two Math'";

/// One vector path primitive emitted by the pure-Rust plot engine (local mm coordinates).
#[derive(Debug, Clone, PartialEq)]
pub struct PlotPath {
    pub segs: Vec<Seg>,
    pub fill: Option<String>,
    pub fill_opacity: f64,
    pub stroke: Option<String>,
    pub stroke_opacity: f64,
    pub stroke_width_mm: f64,
    pub dash: Option<Vec<f64>>,
    pub line_cap: Option<PathLineCap>,
    pub line_join: Option<PathLineJoin>,
}

impl PlotPath {
    fn stroke_only(segs: Vec<Seg>, color: &str, width_mm: f64) -> Self {
        Self {
            segs,
            fill: None,
            fill_opacity: 1.0,
            stroke: Some(color.to_owned()),
            stroke_opacity: 1.0,
            stroke_width_mm: width_mm,
            dash: None,
            line_cap: Some(PathLineCap::Round),
            line_join: Some(PathLineJoin::Round),
        }
    }

    fn fill_only(segs: Vec<Seg>, color: &str, opacity: f64) -> Self {
        Self {
            segs,
            fill: Some(color.to_owned()),
            fill_opacity: opacity,
            stroke: None,
            stroke_opacity: 1.0,
            stroke_width_mm: 0.0,
            dash: None,
            line_cap: None,
            line_join: None,
        }
    }

    fn fill_stroke(
        segs: Vec<Seg>,
        fill: &str,
        fill_opacity: f64,
        stroke: &str,
        stroke_opacity: f64,
        stroke_width_mm: f64,
    ) -> Self {
        Self {
            segs,
            fill: Some(fill.to_owned()),
            fill_opacity,
            stroke: Some(stroke.to_owned()),
            stroke_opacity,
            stroke_width_mm,
            dash: None,
            line_cap: Some(PathLineCap::Round),
            line_join: Some(PathLineJoin::Round),
        }
    }
}

/// One positioned text label emitted by the pure-Rust plot engine (local mm coordinates).
#[derive(Debug, Clone, PartialEq)]
pub struct PlotText {
    pub text: String,
    pub x_mm: f64,
    pub y_mm: f64,
    pub font_pt: f64,
    pub bold: bool,
    pub align: TextAlign,
    pub fill: String,
    pub rotate_deg: f64,
}

/// Complete vector scene for a [`DataBoundPlotNode`] in local mm coordinates.
#[derive(Debug, Clone, PartialEq)]
pub struct PlotScene {
    pub paths: Vec<PlotPath>,
    pub texts: Vec<PlotText>,
    /// Inner data frame `[x, y, w, h]` in local mm.
    pub plot_rect: [f64; 4],
    pub x_domain: [f64; 2],
    pub y_domain: [f64; 2],
}

/// XML-escape text and attribute values safely, stripping illegal XML 1.0 C0 controls.
pub fn xml_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&apos;"),
            c if (c as u32) < 0x20 && c != '\t' && c != '\n' && c != '\r' => {}
            c => out.push(c),
        }
    }
    out
}

fn sanitize_hex(raw: &str, fallback: &str) -> String {
    let b = raw.as_bytes();
    if b.len() == 7 && b[0] == b'#' && b[1..].iter().all(|c| c.is_ascii_hexdigit()) {
        raw.to_ascii_uppercase()
    } else {
        fallback.to_owned()
    }
}

fn safe_f64(v: f64, fallback: f64) -> f64 {
    if v.is_finite() {
        v
    } else {
        fallback
    }
}

/// Deterministic pseudo-random offset in `[-1.0, 1.0]` for jittering individual observations.
fn deterministic_jitter(series_idx: usize, point_idx: usize) -> f64 {
    let mut x = ((series_idx as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15))
        ^ ((point_idx as u64).wrapping_add(1).wrapping_mul(0xBF58_476D_1CE4_E5B9));
    x ^= x >> 30;
    x = x.wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x ^= x >> 27;
    x = x.wrapping_mul(0x94D0_49BB_1331_11EB);
    x ^= x >> 31;
    let unit = (x >> 11) as f64 / ((1u64 << 53) as f64);
    unit * 2.0 - 1.0
}

fn format_tick(v: f64) -> String {
    if !v.is_finite() {
        return "0".to_owned();
    }
    let v = if v.abs() < f64::MIN_POSITIVE * 1e6 {
        0.0
    } else {
        v
    };
    if v == 0.0 {
        return "0".to_owned();
    }
    let abs = v.abs();
    let neg = v < 0.0;
    let body = if !(1e-3..1e5).contains(&abs) {
        let exp = abs.log10().floor() as i32;
        let mant = abs / 10f64.powi(exp);
        let mut ms = format!("{mant:.2}");
        if ms.contains('.') {
            while ms.ends_with('0') {
                ms.pop();
            }
            if ms.ends_with('.') {
                ms.pop();
            }
        }
        format!("{ms}e{exp}")
    } else if (abs - abs.round()).abs() < 1e-9 {
        format!("{:.0}", abs.round())
    } else {
        let mut s = if abs >= 100.0 {
            format!("{abs:.1}")
        } else if abs >= 1.0 {
            format!("{abs:.2}")
        } else {
            format!("{abs:.3}")
        };
        if s.contains('.') {
            while s.ends_with('0') {
                s.pop();
            }
            if s.ends_with('.') {
                s.pop();
            }
        }
        s
    };
    if body == "0" {
        "0".to_owned()
    } else if neg {
        format!("\u{2212}{body}")
    } else {
        body
    }
}

/// Generate clean 1-2-5 Wilkinson-style ticks inside `[lo, hi]`.
fn nice_ticks(lo: f64, hi: f64, target_count: usize) -> Vec<f64> {
    if !lo.is_finite() || !hi.is_finite() || hi <= lo {
        return vec![0.0];
    }
    let span = hi - lo;
    let rough_step = span / (target_count.max(2) as f64);
    if !rough_step.is_finite() || rough_step <= 0.0 {
        return vec![lo, hi];
    }
    let mag = 10f64.powf(rough_step.log10().floor());
    let norm = rough_step / mag;
    let nice_norm = if norm <= 1.5 {
        1.0
    } else if norm <= 3.0 {
        2.0
    } else if norm <= 7.0 {
        5.0
    } else {
        10.0
    };
    let step = nice_norm * mag;
    if !step.is_finite() || step <= 0.0 {
        return vec![lo, hi];
    }
    let start = (lo / step).ceil() * step;
    let mut ticks = Vec::with_capacity(12);
    let eps = step * 1e-6;
    let mut i = 0usize;
    while i < 24 {
        let t = start + (i as f64) * step;
        if t > hi + eps {
            break;
        }
        if t >= lo - eps {
            let clean = if t.abs() < eps { 0.0 } else { t };
            ticks.push(clean);
        }
        i += 1;
    }
    if ticks.is_empty() {
        ticks.push(lo);
        ticks.push(hi);
    }
    ticks
}

fn marker_segs(shape: DataPlotShape, cx: f64, cy: f64, r: f64) -> Vec<Seg> {
    let r = r.max(0.15);
    match shape {
        DataPlotShape::Circle => ellipse(cx, cy, r, r),
        DataPlotShape::Square => {
            let h = r * 0.88;
            rect(cx - h, cy - h, h * 2.0, h * 2.0)
        }
        DataPlotShape::Triangle => polyline(
            &[
                [cx, cy - r * 1.15],
                [cx + r * 1.0, cy + r * 0.82],
                [cx - r * 1.0, cy + r * 0.82],
            ],
            true,
        ),
        DataPlotShape::Diamond => polyline(
            &[
                [cx, cy - r * 1.12],
                [cx + r * 1.12, cy],
                [cx, cy + r * 1.12],
                [cx - r * 1.12, cy],
            ],
            true,
        ),
    }
}

struct Mapper {
    px: f64,
    py: f64,
    pw: f64,
    ph: f64,
    x_min: f64,
    x_max: f64,
    y_min: f64,
    y_max: f64,
}

impl Mapper {
    fn map_x(&self, x: f64) -> f64 {
        let span = self.x_max - self.x_min;
        if !span.is_finite() || span.abs() <= f64::MIN_POSITIVE {
            return self.px;
        }
        safe_f64(self.px + ((x - self.x_min) / span) * self.pw, self.px)
    }

    fn map_y(&self, y: f64) -> f64 {
        let span = self.y_max - self.y_min;
        if !span.is_finite() || span.abs() <= f64::MIN_POSITIVE {
            return self.py + self.ph;
        }
        safe_f64(
            self.py + self.ph - ((y - self.y_min) / span) * self.ph,
            self.py + self.ph,
        )
    }

    fn in_plot(&self, x: f64, y: f64) -> bool {
        let eps_x = (self.x_max - self.x_min).abs() * 1e-9;
        let eps_y = (self.y_max - self.y_min).abs() * 1e-9;
        x >= self.x_min - eps_x
            && x <= self.x_max + eps_x
            && y >= self.y_min - eps_y
            && y <= self.y_max + eps_y
    }
}

fn is_degenerate_span(lo: f64, hi: f64) -> bool {
    let span = (hi - lo).abs();
    let scale = lo.abs().max(hi.abs());
    !span.is_finite() || span <= scale * 1e-12 || span <= f64::MIN_POSITIVE * 1e6
}

fn compute_domains(node: &DataBoundPlotNode) -> ([f64; 2], [f64; 2]) {
    let mut x_lo = f64::INFINITY;
    let mut x_hi = f64::NEG_INFINITY;
    let mut y_lo = f64::INFINITY;
    let mut y_hi = f64::NEG_INFINITY;

    for s in &node.series {
        for p in &s.points {
            if !p.x.is_finite() || !p.y.is_finite() {
                continue;
            }
            x_lo = x_lo.min(p.x);
            x_hi = x_hi.max(p.x);
            y_lo = y_lo.min(p.y);
            y_hi = y_hi.max(p.y);
            if let Some(yl) = p.y_low.filter(|v| v.is_finite()) {
                y_lo = y_lo.min(yl);
                y_hi = y_hi.max(yl);
            }
            if let Some(yh) = p.y_high.filter(|v| v.is_finite()) {
                y_lo = y_lo.min(yh);
                y_hi = y_hi.max(yh);
            }
        }
    }

    // For BarPoints, include group mean ± sample SD in auto-domain so SD error bars are not clipped.
    if node.plot_kind == DataPlotKind::BarPoints {
        for (_, _, pts) in group_by_column(&node.series) {
            let n = pts.len();
            if n >= 2 {
                let mean = pts.iter().map(|(_, p)| p.y).sum::<f64>() / (n as f64);
                let var = pts
                    .iter()
                    .map(|(_, p)| (p.y - mean).powi(2))
                    .sum::<f64>()
                    / ((n - 1) as f64);
                let sd = var.sqrt();
                if sd.is_finite() {
                    y_lo = y_lo.min(mean - sd);
                    y_hi = y_hi.max(mean + sd);
                }
            }
        }
    }

    // Include reference lines in auto-domain so threshold lines (e.g. FDR=0.05) remain visible.
    if let Some(ref_lines) = &node.reference_lines {
        for rl in ref_lines {
            if !rl.value.is_finite() {
                continue;
            }
            match rl.axis.as_str() {
                "x" if x_lo.is_finite() => {
                    x_lo = x_lo.min(rl.value);
                    x_hi = x_hi.max(rl.value);
                }
                "y" if y_lo.is_finite() => {
                    y_lo = y_lo.min(rl.value);
                    y_hi = y_hi.max(rl.value);
                }
                _ => {}
            }
        }
    }

    let has_data = x_lo.is_finite() && x_hi.is_finite() && y_lo.is_finite() && y_hi.is_finite();
    if !has_data {
        x_lo = 0.0;
        x_hi = 1.0;
        y_lo = 0.0;
        y_hi = 1.0;
    }

    let x_domain = match node.x_range {
        Some([a, b]) if a.is_finite() && b.is_finite() && a < b => [a, b],
        _ => {
            if is_degenerate_span(x_lo, x_hi) {
                let pad = x_lo.abs().max(1.0);
                [x_lo - pad, x_hi + pad]
            } else {
                let pad_frac = match node.plot_kind {
                    DataPlotKind::BarPoints | DataPlotKind::ViolinBox => 0.14,
                    DataPlotKind::KaplanMeier => 0.03,
                    _ => 0.06,
                };
                let pad = (x_hi - x_lo) * pad_frac;
                let lo = if node.plot_kind == DataPlotKind::KaplanMeier && x_lo >= 0.0 {
                    0.0
                } else {
                    x_lo - pad
                };
                [lo, x_hi + pad]
            }
        }
    };

    let y_domain = match node.y_range {
        Some([a, b]) if a.is_finite() && b.is_finite() && a < b => [a, b],
        _ => match node.plot_kind {
            DataPlotKind::KaplanMeier => {
                if y_hi <= 1.05 && y_lo >= -0.05 {
                    [0.0, 1.02]
                } else if y_hi <= 105.0 && y_lo >= -5.0 {
                    [0.0, 102.0]
                } else {
                    let span = (y_hi - y_lo).max(y_hi.abs().max(1.0) * 1e-6);
                    [y_lo.min(0.0), y_hi + span * 0.06]
                }
            }
            DataPlotKind::BarPoints => {
                let lo = y_lo.min(0.0);
                let hi = y_hi.max(0.0);
                if is_degenerate_span(lo, hi) {
                    [0.0, 1.0]
                } else {
                    let span = hi - lo;
                    let out_lo = if lo < 0.0 { lo - span * 0.08 } else { 0.0 };
                    let out_hi = if hi > 0.0 { hi + span * 0.12 } else { 0.0 };
                    [out_lo, out_hi]
                }
            }
            _ => {
                if is_degenerate_span(y_lo, y_hi) {
                    let pad = y_lo.abs().max(1.0);
                    [y_lo - pad, y_hi + pad]
                } else {
                    let pad = (y_hi - y_lo) * 0.08;
                    let lo = if node.plot_kind == DataPlotKind::Volcano && y_lo >= 0.0 {
                        0.0
                    } else {
                        y_lo - pad
                    };
                    [lo, y_hi + pad]
                }
            }
        },
    };

    (x_domain, y_domain)
}

/// Liang–Barsky clip of segment `a -> b` against `x_bounds × y_bounds`.
fn clip_segment(
    a: P,
    b: P,
    x_bounds: [f64; 2],
    y_bounds: [f64; 2],
) -> Option<(P, P)> {
    let [x0, y0] = a;
    let [x1, y1] = b;
    let [xmin, xmax] = x_bounds;
    let [ymin, ymax] = y_bounds;
    let dx = x1 - x0;
    let dy = y1 - y0;
    let mut t0 = 0.0_f64;
    let mut t1 = 1.0_f64;
    let checks = [
        (-dx, x0 - xmin),
        (dx, xmax - x0),
        (-dy, y0 - ymin),
        (dy, ymax - y0),
    ];
    for (p, q) in checks {
        if p.abs() < 1e-15 {
            if q < 0.0 {
                return None;
            }
        } else {
            let r = q / p;
            if p < 0.0 {
                if r > t1 {
                    return None;
                }
                if r > t0 {
                    t0 = r;
                }
            } else {
                if r < t0 {
                    return None;
                }
                if r < t1 {
                    t1 = r;
                }
            }
        }
    }
    Some(([x0 + t0 * dx, y0 + t0 * dy], [x0 + t1 * dx, y0 + t1 * dy]))
}

/// Linear interpolation quantile on a sorted non-empty slice (`p` in `0..=1`).
fn quantile_sorted(sorted: &[f64], p: f64) -> f64 {
    if sorted.is_empty() {
        return 0.0;
    }
    if sorted.len() == 1 {
        return sorted[0];
    }
    let idx = p.clamp(0.0, 1.0) * ((sorted.len() - 1) as f64);
    let lo = idx.floor() as usize;
    let hi = idx.ceil() as usize;
    let frac = idx - (lo as f64);
    sorted[lo] * (1.0 - frac) + sorted[hi] * frac
}

/// Sutherland–Hodgman polygon clip against axis-aligned rectangle `x_bounds × y_bounds`.
fn clip_polygon_to_rect(mut poly: Vec<P>, x_bounds: [f64; 2], y_bounds: [f64; 2]) -> Vec<P> {
    if poly.len() < 3 {
        return Vec::new();
    }
    for (axis, edge, lower) in [
        (0, x_bounds[0], true),
        (0, x_bounds[1], false),
        (1, y_bounds[0], true),
        (1, y_bounds[1], false),
    ] {
        if poly.is_empty() {
            break;
        }
        let inside = |p: &P| {
            if lower {
                p[axis] >= edge
            } else {
                p[axis] <= edge
            }
        };
        if poly.iter().all(inside) {
            continue;
        }
        let mut prev = poly[poly.len() - 1];
        let mut clipped = Vec::with_capacity(poly.len() + 2);
        for point in poly {
            if inside(&prev) != inside(&point) {
                let denom = point[axis] - prev[axis];
                let t = if denom.abs() > 0.0 {
                    ((edge - prev[axis]) / denom).clamp(0.0, 1.0)
                } else {
                    0.0
                };
                let other = 1 - axis;
                let mut crossing = [edge; 2];
                crossing[other] = prev[other] + t * (point[other] - prev[other]);
                clipped.push(crossing);
            }
            if inside(&point) {
                clipped.push(point);
            }
            prev = point;
        }
        poly = clipped;
    }
    poly
}

/// Evaluate cubic Bézier at parameter `t in [0, 1]`.
fn eval_cubic(p0: P, c1: P, c2: P, p3: P, t: f64) -> P {
    let mt = 1.0 - t;
    let mt2 = mt * mt;
    let t2 = t * t;
    let a = mt2 * mt;
    let b = 3.0 * mt2 * t;
    let c = 3.0 * mt * t2;
    let d = t2 * t;
    [
        a * p0[0] + b * c1[0] + c * c2[0] + d * p3[0],
        a * p0[1] + b * c1[1] + c * c2[1] + d * p3[1],
    ]
}

/// Smooth monotone-clamped cubic Bézier spline through sorted points, clipped strictly to
/// `x_bounds × y_bounds` so curves never burst outside the plot frame.
fn clipped_smooth_curve_segs(
    pts: &[P],
    x_bounds: [f64; 2],
    y_bounds: [f64; 2],
) -> Vec<Vec<Seg>> {
    let raw = smooth_curve_segs(pts);
    if raw.is_empty() {
        return Vec::new();
    }
    let in_rect = |p: P| {
        p[0] >= x_bounds[0] - 1e-6
            && p[0] <= x_bounds[1] + 1e-6
            && p[1] >= y_bounds[0] - 1e-6
            && p[1] <= y_bounds[1] + 1e-6
    };

    let mut out: Vec<Vec<Seg>> = Vec::new();
    let mut cur: Vec<Seg> = Vec::new();
    let mut last_pt: Option<P> = None;
    let mut pen: P = pts[0];

    let push_clipped_line = |a: P,
                             b: P,
                             cur: &mut Vec<Seg>,
                             out: &mut Vec<Vec<Seg>>,
                             last_pt: &mut Option<P>| {
        if let Some((ca, cb)) = clip_segment(a, b, x_bounds, y_bounds) {
            let connected = last_pt
                .is_some_and(|lp| (lp[0] - ca[0]).hypot(lp[1] - ca[1]) <= 1e-4);
            if !connected {
                if cur.len() >= 2 {
                    out.push(std::mem::take(cur));
                } else {
                    cur.clear();
                }
                cur.push(Seg::M(ca));
            }
            cur.push(Seg::L(cb));
            *last_pt = Some(cb);
        } else if cur.len() >= 2 {
            out.push(std::mem::take(cur));
            *last_pt = None;
        } else {
            cur.clear();
            *last_pt = None;
        }
    };

    for seg in raw {
        match seg {
            Seg::M(p) => {
                pen = p;
            }
            Seg::L(p) => {
                push_clipped_line(pen, p, &mut cur, &mut out, &mut last_pt);
                pen = p;
            }
            Seg::C(c1, c2, p3) => {
                if in_rect(pen) && in_rect(c1) && in_rect(c2) && in_rect(p3) {
                    let connected = last_pt
                        .is_some_and(|lp| (lp[0] - pen[0]).hypot(lp[1] - pen[1]) <= 1e-4);
                    if !connected {
                        if cur.len() >= 2 {
                            out.push(std::mem::take(&mut cur));
                        } else {
                            cur.clear();
                        }
                        cur.push(Seg::M(pen));
                    }
                    cur.push(Seg::C(c1, c2, p3));
                    last_pt = Some(p3);
                } else {
                    const STEPS: usize = 24;
                    let mut prev = pen;
                    for s in 1..=STEPS {
                        let t = s as f64 / STEPS as f64;
                        let next = eval_cubic(pen, c1, c2, p3, t);
                        push_clipped_line(prev, next, &mut cur, &mut out, &mut last_pt);
                        prev = next;
                    }
                }
                pen = p3;
            }
            Seg::Z => {}
        }
    }
    if cur.len() >= 2 {
        out.push(cur);
    }
    out
}

/// Smooth monotone-clamped cubic Bézier spline through sorted points.
fn smooth_curve_segs(pts: &[P]) -> Vec<Seg> {
    if pts.is_empty() {
        return Vec::new();
    }
    if pts.len() == 1 {
        return vec![Seg::M(pts[0])];
    }
    if pts.len() == 2 {
        return vec![Seg::M(pts[0]), Seg::L(pts[1])];
    }
    let n = pts.len();
    let mut segs = Vec::with_capacity(n);
    segs.push(Seg::M(pts[0]));
    for i in 0..(n - 1) {
        let p0 = if i == 0 { pts[0] } else { pts[i - 1] };
        let p1 = pts[i];
        let p2 = pts[i + 1];
        let p3 = if i + 2 < n { pts[i + 2] } else { pts[n - 1] };
        let c1x = p1[0] + (p2[0] - p0[0]) / 6.0;
        let c1y = p1[1] + (p2[1] - p0[1]) / 6.0;
        let c2x = p2[0] - (p3[0] - p1[0]) / 6.0;
        let c2y = p2[1] - (p3[1] - p1[1]) / 6.0;
        // Clamp x monotonically between p1[0] and p2[0] so curves never loop backwards.
        let min_x = p1[0].min(p2[0]);
        let max_x = p1[0].max(p2[0]);
        let min_y = p1[1].min(p2[1]) - (p2[1] - p1[1]).abs() * 0.25;
        let max_y = p1[1].max(p2[1]) + (p2[1] - p1[1]).abs() * 0.25;
        segs.push(Seg::C(
            [c1x.clamp(min_x, max_x), c1y.clamp(min_y, max_y)],
            [c2x.clamp(min_x, max_x), c2y.clamp(min_y, max_y)],
            p2,
        ));
    }
    segs
}

type ColumnGroup<'a> = (usize, f64, Vec<(usize, &'a DataPlotPoint)>);

/// Group points by `(x_bin, series_idx)` using scale-relative clustering so picomolar or huge
/// coordinates never collapse or overflow integer quantization.
fn group_by_column<'a>(series: &'a [DataPlotSeries]) -> Vec<ColumnGroup<'a>> {
    let mut all_xs: Vec<f64> = Vec::new();
    for s in series {
        for p in &s.points {
            if p.x.is_finite() && p.y.is_finite() {
                all_xs.push(p.x);
            }
        }
    }
    if all_xs.is_empty() {
        return Vec::new();
    }
    all_xs.sort_by(|a, b| a.total_cmp(b));
    let x_lo = all_xs[0];
    let x_hi = all_xs[all_xs.len() - 1];
    let x_span = (x_hi - x_lo).abs();
    let x_scale = x_lo.abs().max(x_hi.abs());
    let tol = (x_span * 1e-6).max(x_scale * 1e-12).max(f64::MIN_POSITIVE * 1e6);

    let mut bin_centers: Vec<f64> = Vec::new();
    for x in all_xs {
        if let Some(&last) = bin_centers.last() {
            if (x - last).abs() <= tol {
                continue;
            }
        }
        bin_centers.push(x);
    }

    let find_bin = |x: f64| -> usize {
        let mut best_i = 0usize;
        let mut best_d = f64::INFINITY;
        for (i, &c) in bin_centers.iter().enumerate() {
            let d = (x - c).abs();
            if d < best_d {
                best_d = d;
                best_i = i;
            }
        }
        best_i
    };

    type ColumnMap<'a> = BTreeMap<(usize, usize), (f64, Vec<(usize, &'a DataPlotPoint)>)>;
    let mut map: ColumnMap<'a> = BTreeMap::new();
    for (s_idx, s) in series.iter().enumerate() {
        for (p_idx, p) in s.points.iter().enumerate() {
            if !p.x.is_finite() || !p.y.is_finite() {
                continue;
            }
            let b_idx = find_bin(p.x);
            let entry = map
                .entry((b_idx, s_idx))
                .or_insert_with(|| (bin_centers[b_idx], Vec::new()));
            entry.1.push((p_idx, p));
        }
    }
    map.into_iter()
        .map(|((_, s_idx), (x_val, pts))| (s_idx, x_val, pts))
        .collect()
}

struct DodgedColumn<'a> {
    series_idx: usize,
    cx_mm: f64,
    slot_w_mm: f64,
    dodged: bool,
    pts: &'a [(usize, &'a DataPlotPoint)],
}

/// Compute horizontally dodged sub-column centers & widths when multiple series share the same
/// categorical `x` bin; preserves single-series layout unchanged when `k == 1`.
fn layout_dodged_columns<'a>(
    groups: &'a [ColumnGroup<'a>],
    mapper: &Mapper,
) -> Vec<DodgedColumn<'a>> {
    if groups.is_empty() {
        return Vec::new();
    }
    let col_w = estimate_column_width_mm(groups, mapper);

    // Group indices by shared screen-space bin center (within 0.01 mm).
    let mut clusters: Vec<(f64, Vec<usize>)> = Vec::new();
    for (gi, (_, x_val, _)) in groups.iter().enumerate() {
        let cx = mapper.map_x(*x_val);
        if let Some(last) = clusters.last_mut() {
            if (cx - last.0).abs() <= 0.01 {
                last.1.push(gi);
                continue;
            }
        }
        clusters.push((cx, vec![gi]));
    }

    let mut min_gap = f64::INFINITY;
    for w in clusters.windows(2) {
        let g = (w[1].0 - w[0].0).abs();
        if g > 0.25 {
            min_gap = min_gap.min(g);
        }
    }

    let mut out = Vec::with_capacity(groups.len());
    for (center_x, idxs) in clusters {
        let k = idxs.len();
        if k == 1 {
            let (s_idx, _, ref pts) = groups[idxs[0]];
            out.push(DodgedColumn {
                series_idx: s_idx,
                cx_mm: center_x,
                slot_w_mm: col_w,
                dodged: false,
                pts: pts.as_slice(),
            });
        } else {
            let cluster_w = if min_gap.is_finite() {
                (min_gap * 0.80).clamp(2.4, (mapper.pw * 0.45).max(2.4))
            } else {
                (mapper.pw * 0.55).clamp(2.4, 24.0)
            };
            let slot_step = cluster_w / (k as f64);
            for (rank, &gi) in idxs.iter().enumerate() {
                let (s_idx, _, ref pts) = groups[gi];
                let offset = (rank as f64 - (k as f64 - 1.0) / 2.0) * slot_step;
                out.push(DodgedColumn {
                    series_idx: s_idx,
                    cx_mm: center_x + offset,
                    slot_w_mm: slot_step,
                    dodged: true,
                    pts: pts.as_slice(),
                });
            }
        }
    }
    out
}

fn estimate_column_width_mm(groups: &[ColumnGroup<'_>], mapper: &Mapper) -> f64 {
    let mut xs: Vec<f64> = groups.iter().map(|(_, x, _)| mapper.map_x(*x)).collect();
    xs.sort_by(|a, b| a.total_cmp(b));
    xs.dedup_by(|a, b| (*a - *b).abs() < 0.25);
    let mut min_gap = f64::INFINITY;
    for w in xs.windows(2) {
        let g = (w[1] - w[0]).abs();
        if g > 0.25 {
            min_gap = min_gap.min(g);
        }
    }
    let fallback = mapper.pw / ((xs.len().max(1) + 1) as f64);
    let raw = if min_gap.is_finite() {
        min_gap * 0.72
    } else {
        fallback * 0.65
    };
    raw.clamp(2.2, (mapper.pw * 0.28).clamp(2.2, 14.0))
}

/// Unkerned ASCII advances from assets/fonts/arimo/Arimo-{Regular,Bold}.ttf
/// (hmtx, 2048 units/em). Budget a full em for fallback glyphs.
fn text_width_em(text: &str, bold: bool) -> f64 {
    const REGULAR: [u16; 95] = [
        569, 569, 727, 1139, 1139, 1821, 1366, 391, 682, 682, 797, 1196, 569, 682, 569, 569, 1139,
        1139, 1139, 1139, 1139, 1139, 1139, 1139, 1139, 1139, 569, 569, 1196, 1196, 1196, 1139,
        2079, 1366, 1366, 1479, 1479, 1366, 1251, 1593, 1479, 569, 1024, 1366, 1139, 1706, 1479,
        1593, 1366, 1593, 1479, 1366, 1251, 1479, 1366, 1933, 1366, 1366, 1251, 569, 569, 569, 961,
        1139, 682, 1139, 1139, 1024, 1139, 1139, 569, 1139, 1139, 455, 455, 1024, 455, 1706, 1139,
        1139, 1139, 1139, 682, 1024, 569, 1139, 1024, 1479, 1024, 1024, 1024, 684, 532, 684, 1196,
    ];
    const BOLD: [u16; 95] = [
        569, 682, 971, 1139, 1139, 1821, 1479, 487, 682, 682, 797, 1196, 569, 682, 569, 569, 1139,
        1139, 1139, 1139, 1139, 1139, 1139, 1139, 1139, 1139, 682, 682, 1196, 1196, 1196, 1251,
        1997, 1479, 1479, 1479, 1479, 1366, 1251, 1593, 1479, 569, 1139, 1479, 1251, 1706, 1479,
        1593, 1366, 1593, 1479, 1366, 1251, 1479, 1366, 1933, 1366, 1366, 1251, 682, 569, 682,
        1196, 1139, 682, 1139, 1251, 1139, 1251, 1139, 682, 1251, 1251, 569, 569, 1139, 569, 1821,
        1251, 1251, 1251, 1251, 797, 1139, 682, 1251, 1139, 1593, 1139, 1139, 1024, 797, 573, 797,
        1196,
    ];
    let advances = if bold { &BOLD } else { &REGULAR };
    text.chars()
        .map(|c| match c {
            ' '..='~' => f64::from(advances[c as usize - 32]) / 2048.0,
            _ => 1.0,
        })
        .sum()
}

struct LegendItem<'a> {
    series: &'a DataPlotSeries,
    label: &'a str,
    width_em: f64,
    x: f64,
    row: usize,
}

fn layout_legend(
    node: &DataBoundPlotNode,
    pw: f64,
    mut pt: f64,
) -> (Vec<LegendItem<'_>>, usize, f64) {
    if !node.effective_show_legend() || node.series.is_empty() {
        return (Vec::new(), 0, pt);
    }
    let mut items: Vec<_> = node
        .series
        .iter()
        .map(|series| {
            let label = if series.label.trim().is_empty() {
                &series.id
            } else {
                &series.label
            };
            LegendItem {
                series,
                label,
                width_em: 1.25 + text_width_em(label, false),
                x: 0.0,
                row: 0,
            }
        })
        .collect();

    // Include the entire label in each fit test. Compact only oversized legends.
    loop {
        let em = pt * MM_PER_PT;
        let mut row = 0;
        let mut x = 0.0;
        for item in &mut items {
            let width = (item.width_em * em).min(pw);
            if x > 0.0 && x + width > pw {
                row += 1;
                x = 0.0;
            }
            item.row = row;
            item.x = x;
            x += width + 0.9 * em;
        }
        if row < 3 {
            return (items, row + 1, pt);
        }
        pt *= 0.95;
    }
}

fn categorical_columns(series: &[DataPlotSeries], groups: &[ColumnGroup<'_>]) -> bool {
    if groups.is_empty() || groups.len() != series.len() {
        return false;
    }
    let mut seen = vec![false; series.len()];
    groups.iter().all(|(idx, _, _)| {
        !series[*idx].label.trim().is_empty() && !std::mem::replace(&mut seen[*idx], true)
    }) && groups.windows(2).all(|pair| pair[0].1 < pair[1].1)
}

struct PendingLabel {
    text: String,
    anchor_x: f64,
    anchor_y: f64,
    priority: u8,
}

fn place_point_labels(
    pending: &mut [PendingLabel],
    mapper: &Mapper,
    annot_pt: f64,
    paths: &mut Vec<PlotPath>,
    texts: &mut Vec<PlotText>,
) {
    pending.sort_by(|a, b| {
        b.priority
            .cmp(&a.priority)
            .then_with(|| a.anchor_y.total_cmp(&b.anchor_y))
            .then_with(|| a.anchor_x.total_cmp(&b.anchor_x))
    });
    let font_mm = annot_pt * MM_PER_PT;
    // Include reference-line labels already in the scene. Coordinates are baselines.
    let bounds = |x: f64, y: f64, width: f64, align: TextAlign| {
        let left = match align {
            TextAlign::Left => x,
            TextAlign::Right => x - width,
            TextAlign::Center => x - width / 2.0,
        };
        [
            left - 0.35,
            y - font_mm,
            left + width + 0.35,
            y + 0.3 * font_mm,
        ]
    };
    let mut occupied: Vec<_> = texts
        .iter()
        .map(|t| {
            bounds(
                t.x_mm,
                t.y_mm,
                text_width_em(&t.text, t.bold) * font_mm,
                t.align,
            )
        })
        .collect();
    let y_min = mapper.py + font_mm;
    let y_max = mapper.py + mapper.ph - 0.3 * font_mm;
    if y_min > y_max {
        return;
    }
    let mut placed = 0;
    'labels: for (lbl_idx, lbl) in pending.iter().enumerate() {
        if placed >= 40 {
            break;
        }
        let bold = lbl.priority > 0;
        let width = text_width_em(&lbl.text, bold) * font_mm;
        let left_space = lbl.anchor_x - mapper.px;
        let prefer_left = if left_space > mapper.pw * 0.62 {
            true
        } else if left_space < mapper.pw * 0.38 {
            false
        } else {
            left_space + width + 1.75 > mapper.pw
        };
        if width + 0.7 > mapper.pw {
            continue;
        }
        let sides = if prefer_left {
            [TextAlign::Right, TextAlign::Left]
        } else {
            [TextAlign::Left, TextAlign::Right]
        };
        for align in [sides[0], sides[1], TextAlign::Center] {
            let tx = match align {
                TextAlign::Right => lbl.anchor_x - 1.4,
                TextAlign::Left => lbl.anchor_x + 1.4,
                TextAlign::Center => {
                    let margin = width / 2.0 + 0.35;
                    mapper.px + left_space.max(margin).min(mapper.pw - margin)
                }
            };
            for offset in [-0.5, 1.4, -2.0, 2.9, -3.5, 4.4, -5.0] {
                let ty = (lbl.anchor_y + offset * font_mm).clamp(y_min, y_max);
                let b = bounds(tx, ty, width, align);
                if b[0] < mapper.px || b[2] > mapper.px + mapper.pw {
                    break;
                }
                if align == TextAlign::Center
                    && b[1] < lbl.anchor_y + 1.3
                    && b[3] > lbl.anchor_y - 1.3
                {
                    continue;
                }
                if pending.iter().enumerate().any(|(oi, o)| {
                    if oi == lbl_idx {
                        return false;
                    }
                    let pad = if o.priority > 0 { 0.95 } else { 0.75 };
                    b[0] < o.anchor_x + pad
                        && o.anchor_x - pad < b[2]
                        && b[1] < o.anchor_y + pad
                        && o.anchor_y - pad < b[3]
                }) {
                    continue;
                }
                if occupied
                    .iter()
                    .any(|o| b[0] < o[2] && o[0] < b[2] && b[1] < o[3] && o[1] < b[3])
                {
                    continue;
                }
                occupied.push(b);
                let end = [
                    lbl.anchor_x.clamp(b[0], b[2]),
                    lbl.anchor_y.clamp(b[1], b[3]),
                ];
                if (end[0] - lbl.anchor_x).hypot(end[1] - lbl.anchor_y) > 2.2 {
                    paths.push(PlotPath::stroke_only(
                        line([lbl.anchor_x, lbl.anchor_y], end),
                        LEADER_COLOR,
                        0.3 * MM_PER_PT,
                    ));
                }
                texts.push(PlotText {
                    text: lbl.text.clone(),
                    x_mm: tx,
                    y_mm: ty,
                    font_pt: annot_pt,
                    bold,
                    align,
                    fill: LABEL_TEXT_COLOR.to_owned(),
                    rotate_deg: 0.0,
                });
                placed += 1;
                continue 'labels;
            }
        }
    }
}

/// Build the complete deterministic vector scene for a [`DataBoundPlotNode`].
pub fn build_plot_scene(node: &DataBoundPlotNode) -> PlotScene {
    build_plot_scene_with_clip_range(node).0
}

fn build_plot_scene_with_clip_range(node: &DataBoundPlotNode) -> (PlotScene, std::ops::Range<usize>) {
    let w = safe_f64(node.width_mm, 80.0).max(4.0);
    let h = safe_f64(node.height_mm, 60.0).max(4.0);

    let font_pt = safe_f64(node.effective_font_size_pt(), 7.5).clamp(4.0, 24.0);
    let font_mm = font_pt * MM_PER_PT;
    let title_pt = (font_pt * 1.1).min(24.0);
    let tick_pt = (font_pt * 0.88).max(font_pt.min(5.2));
    let tick_mm = tick_pt * MM_PER_PT;
    let annot_pt = (font_pt * 0.85).max(font_pt.min(5.2));
    let (x_domain, y_domain) = compute_domains(node);
    let groups = match node.plot_kind {
        DataPlotKind::BarPoints | DataPlotKind::ViolinBox => group_by_column(&node.series),
        _ => Vec::new(),
    };
    let categorical = categorical_columns(&node.series, &groups);
    let x_ticks: Vec<_> = if categorical {
        groups
            .iter()
            .filter(|(_, x, _)| (x_domain[0]..=x_domain[1]).contains(x))
            .map(|(idx, x, _)| (*x, node.series[*idx].label.clone()))
            .collect()
    } else {
        nice_ticks(x_domain[0], x_domain[1], if w >= 75.0 { 5 } else { 4 })
            .into_iter()
            .map(|x| (x, format_tick(x)))
            .collect()
    };
    let y_ticks = nice_ticks(y_domain[0], y_domain[1], if h >= 55.0 { 5 } else { 4 });

    let max_y_tick_chars = y_ticks
        .iter()
        .map(|v| format_tick(*v).chars().count())
        .max()
        .unwrap_or(2)
        .min(10);

    let has_title = node.title.as_deref().is_some_and(|s| !s.trim().is_empty());
    let has_x_label = node
        .x_label
        .as_deref()
        .is_some_and(|s| !s.trim().is_empty());
    let has_y_label = node
        .y_label
        .as_deref()
        .is_some_and(|s| !s.trim().is_empty());

    let tick_len = 1.1_f64.min(w * 0.03).min(h * 0.03).max(0.5);

    let raw_left = 1.6
        + tick_len
        + (max_y_tick_chars as f64) * tick_mm * 0.58
        + 1.0
        + if has_y_label {
            font_mm * 1.55 + 1.2
        } else {
            0.0
        };
    let px = raw_left.min(w * 0.42);
    let pw = w - px - 2.8_f64.min(w * 0.15);
    let (legend, legend_rows, legend_pt) = layout_legend(node, pw, (font_pt * 0.82).max(5.0));
    let legend_mm = legend_pt * MM_PER_PT;
    let title_height = if has_title {
        title_pt * MM_PER_PT * 1.55 + 1.0
    } else {
        0.0
    };
    let row_height = legend_mm * 1.4;
    let raw_top = 2.0 + title_height + legend_rows as f64 * row_height;
    let py = raw_top.min(h * 0.42);
    let header_scale = py / raw_top;

    let x_span = x_domain[1] - x_domain[0];
    let x_scale = if x_span.is_finite() && x_span.abs() > f64::MIN_POSITIVE {
        pw / x_span
    } else {
        0.0
    };
    let min_spacing = x_ticks
        .windows(2)
        .map(|pair| (pair[1].0 - pair[0].0) * x_scale)
        .fold(f64::INFINITY, f64::min);
    let widest = x_ticks
        .iter()
        .map(|(_, label)| text_width_em(label, false) * tick_mm)
        .fold(0.0, f64::max);
    let rotate = categorical && widest > 0.86 * min_spacing;
    let angle = 35.0_f64.to_radians();
    // Fit long category names on the outermost ticks before reserving their depth.
    let mut tick_scale = 1.0_f64;
    if categorical {
        for (x, label) in &x_ticks {
            let sx = px + (x - x_domain[0]) * x_scale;
            let width = text_width_em(label, false) * tick_mm;
            let fit = if rotate {
                (sx - 0.4) / (width * angle.cos() + tick_mm * angle.sin())
            } else {
                2.0 * (sx.min(w - sx) - 0.4) / width
            };
            tick_scale = tick_scale.min(fit);
        }
    }
    let tick_depth =
        (tick_mm * 1.45 + if rotate { widest * angle.sin() } else { 0.0 }) * tick_scale;
    let raw_bottom = 1.6
        + tick_len
        + tick_depth
        + if has_x_label {
            font_mm * 1.55 + 1.0
        } else {
            0.0
        };
    let bottom = raw_bottom.min(h * 0.75 - py);
    let ph = h - py - bottom;
    let bottom_scale = bottom / raw_bottom;
    tick_scale *= bottom_scale;
    let x_tick_len = tick_len * bottom_scale;

    let mapper = Mapper {
        px,
        py,
        pw,
        ph,
        x_min: x_domain[0],
        x_max: x_domain[1],
        y_min: y_domain[0],
        y_max: y_domain[1],
    };

    let mut paths: Vec<PlotPath> = Vec::new();
    let mut texts: Vec<PlotText> = Vec::new();

    // 1. Clean white plot area background (no heavy outer box).
    paths.push(PlotPath::fill_only(rect(0.0, 0.0, w, h), "#FFFFFF", 1.0));
    let clip_start = paths.len();

    // 2. Reference lines (drawn behind data markers).
    if let Some(ref_lines) = &node.reference_lines {
        for rl in ref_lines {
            if !rl.value.is_finite() {
                continue;
            }
            let color = rl
                .color
                .as_deref()
                .map(|c| sanitize_hex(c, REF_LINE_DEFAULT_COLOR))
                .unwrap_or_else(|| REF_LINE_DEFAULT_COLOR.to_owned());
            let dashed = rl.dashed.unwrap_or(true);
            let dash = if dashed { Some(vec![1.3, 1.0]) } else { None };
            match rl.axis.as_str() {
                "x" if rl.value >= x_domain[0] && rl.value <= x_domain[1] => {
                    let sx = mapper.map_x(rl.value);
                    let mut p = PlotPath::stroke_only(
                        line([sx, py], [sx, py + ph]),
                        &color,
                        0.45 * MM_PER_PT,
                    );
                    p.dash = dash;
                    p.stroke_opacity = 0.85;
                    paths.push(p);
                    if let Some(lbl) = rl.label.as_deref().filter(|s| !s.trim().is_empty()) {
                        let align = if sx > px + pw * 0.75 {
                            TextAlign::Right
                        } else {
                            TextAlign::Left
                        };
                        let lx = if align == TextAlign::Right {
                            sx - 0.8
                        } else {
                            sx + 0.8
                        };
                        texts.push(PlotText {
                            text: lbl.to_owned(),
                            x_mm: lx,
                            y_mm: py + annot_pt * MM_PER_PT * 1.15,
                            font_pt: annot_pt,
                            bold: false,
                            align,
                            fill: REF_LABEL_COLOR.to_owned(),
                            rotate_deg: 0.0,
                        });
                    }
                }
                "y" if rl.value >= y_domain[0] && rl.value <= y_domain[1] => {
                    let sy = mapper.map_y(rl.value);
                    let mut p = PlotPath::stroke_only(
                        line([px, sy], [px + pw, sy]),
                        &color,
                        0.45 * MM_PER_PT,
                    );
                    p.dash = dash;
                    p.stroke_opacity = 0.85;
                    paths.push(p);
                    if let Some(lbl) = rl.label.as_deref().filter(|s| !s.trim().is_empty()) {
                        texts.push(PlotText {
                            text: lbl.to_owned(),
                            x_mm: px + pw - 0.6,
                            y_mm: (sy - 0.8).max(py + annot_pt * MM_PER_PT),
                            font_pt: annot_pt,
                            bold: false,
                            align: TextAlign::Right,
                            fill: REF_LABEL_COLOR.to_owned(),
                            rotate_deg: 0.0,
                        });
                    }
                }
                _ => {}
            }
        }
    }

    // 3. Plot-kind-specific data rendering.
    let mut pending_labels: Vec<PendingLabel> = Vec::new();
    match node.plot_kind {
        DataPlotKind::Scatter => {
            render_scatter(node, &mapper, &mut paths, &mut pending_labels);
        }
        DataPlotKind::Volcano => {
            render_volcano(node, &mapper, &mut paths, &mut pending_labels);
        }
        DataPlotKind::DotPlot => {
            render_dot_plot(node, &mapper, &mut paths, &mut pending_labels);
        }
        DataPlotKind::ViolinBox => {
            render_violin_box(node, &groups, &mapper, &mut paths, &mut pending_labels);
        }
        DataPlotKind::KaplanMeier => {
            render_kaplan_meier(node, &mapper, &mut paths, &mut pending_labels);
        }
        DataPlotKind::DoseResponse => {
            render_dose_response(node, &mapper, &mut paths, &mut pending_labels);
        }
        DataPlotKind::BarPoints => {
            render_bar_points(node, &groups, &mapper, &mut paths, &mut pending_labels);
        }
    }

    // 4. Direct point/gene annotations (above markers, collision-avoided).
    place_point_labels(
        &mut pending_labels,
        &mapper,
        annot_pt,
        &mut paths,
        &mut texts,
    );
    let clip_end = paths.len();

    // 5. Crisp Nature/Tufte left + bottom axis spines (0.5 pt, #1E293B) and outward ticks.
    let spine_w = 0.5 * MM_PER_PT;
    let tick_w = 0.45 * MM_PER_PT;
    let mut left_spine = PlotPath::stroke_only(line([px, py], [px, py + ph]), SPINE_COLOR, spine_w);
    left_spine.line_cap = Some(PathLineCap::Square);
    paths.push(left_spine);

    let mut bottom_spine = PlotPath::stroke_only(
        line([px, py + ph], [px + pw, py + ph]),
        SPINE_COLOR,
        spine_w,
    );
    bottom_spine.line_cap = Some(PathLineCap::Square);
    paths.push(bottom_spine);

    for (xv, label) in x_ticks {
        let sx = mapper.map_x(xv);
        let mut t = PlotPath::stroke_only(
            line([sx, py + ph], [sx, py + ph + x_tick_len]),
            SPINE_COLOR,
            tick_w,
        );
        t.line_cap = Some(PathLineCap::Butt);
        paths.push(t);
        texts.push(PlotText {
            text: label,
            x_mm: sx,
            y_mm: py + ph + x_tick_len + tick_mm * tick_scale * 1.05,
            font_pt: tick_pt * tick_scale,
            bold: false,
            align: if rotate {
                TextAlign::Right
            } else {
                TextAlign::Center
            },
            fill: TICK_TEXT_COLOR.to_owned(),
            rotate_deg: if rotate { -35.0 } else { 0.0 },
        });
    }

    for &yv in &y_ticks {
        let sy = mapper.map_y(yv);
        let mut t =
            PlotPath::stroke_only(line([px - tick_len, sy], [px, sy]), SPINE_COLOR, tick_w);
        t.line_cap = Some(PathLineCap::Butt);
        paths.push(t);
        texts.push(PlotText {
            text: format_tick(yv),
            x_mm: px - tick_len - 0.8,
            y_mm: sy + tick_mm * 0.34,
            font_pt: tick_pt,
            bold: false,
            align: TextAlign::Right,
            fill: TICK_TEXT_COLOR.to_owned(),
            rotate_deg: 0.0,
        });
    }

    // 6. Axis labels & title.
    if let Some(xl) = node.x_label.as_deref().filter(|s| !s.trim().is_empty()) {
        texts.push(PlotText {
            text: xl.to_owned(),
            x_mm: px + pw / 2.0,
            y_mm: py + ph + (tick_len + tick_depth + font_mm * 1.15) * bottom_scale,
            font_pt: font_pt * bottom_scale,
            bold: false,
            align: TextAlign::Center,
            fill: LABEL_TEXT_COLOR.to_owned(),
            rotate_deg: 0.0,
        });
    }
    if let Some(yl) = node.y_label.as_deref().filter(|s| !s.trim().is_empty()) {
        texts.push(PlotText {
            text: yl.to_owned(),
            x_mm: (font_mm * 1.05 + 0.8).min(px - tick_len - 2.0).max(1.2),
            y_mm: py + ph / 2.0,
            font_pt,
            bold: false,
            align: TextAlign::Center,
            fill: LABEL_TEXT_COLOR.to_owned(),
            rotate_deg: -90.0,
        });
    }
    if let Some(title) = node.title.as_deref().filter(|s| !s.trim().is_empty()) {
        let base_title_pt = title_pt * header_scale;
        let est_w = text_width_em(title, true) * base_title_pt * MM_PER_PT;
        let max_title_w = (w - 3.2).max(8.0);
        let fitted_pt = if est_w > max_title_w && est_w > 0.0 {
            (base_title_pt * (max_title_w / est_w)).max(5.0)
        } else {
            base_title_pt
        };
        let lo = (max_title_w / 2.0 + 1.6).min(w / 2.0);
        let hi = (w - max_title_w / 2.0 - 1.6).max(lo);
        let cx = (px + pw / 2.0).clamp(lo, hi);
        texts.push(PlotText {
            text: title.to_owned(),
            x_mm: cx,
            y_mm: (title_pt * MM_PER_PT * 1.1 + 1.0) * header_scale,
            font_pt: fitted_pt,
            bold: true,
            align: TextAlign::Center,
            fill: LABEL_TEXT_COLOR.to_owned(),
            rotate_deg: 0.0,
        });
    }

    // 7. Draw the same rows reserved above, including every series.
    for item in legend {
        // Fit an individually oversized entry on its own row without truncation.
        let em = (legend_mm * header_scale).min(pw / item.width_em);
        let x = px + item.x;
        let y = (1.0 + title_height + item.row as f64 * row_height + legend_mm) * header_scale;
        let color = sanitize_hex(&item.series.color, FALLBACK_SERIES_COLOR);
        let shape = item.series.shape.unwrap_or(DataPlotShape::Circle);
        paths.push(PlotPath::fill_only(
            marker_segs(shape, x + 0.4 * em, y - 0.32 * em, 0.34 * em),
            &color,
            0.92,
        ));
        texts.push(PlotText {
            text: item.label.to_owned(),
            x_mm: x + 1.1 * em,
            y_mm: y,
            font_pt: em / MM_PER_PT,
            bold: false,
            align: TextAlign::Left,
            fill: LABEL_TEXT_COLOR.to_owned(),
            rotate_deg: 0.0,
        });
    }

    (
        PlotScene {
            paths,
            texts,
            plot_rect: [px, py, pw, ph],
            x_domain,
            y_domain,
        },
        clip_start..clip_end,
    )
}

/// Two-sided 95% Student-t critical value. Small df use qt(0.975, 1:30).
/// Above 30, use the third-order Cornish-Fisher expansion at z = 1.95996398454.
fn t_critical_95(df: usize) -> f64 {
    const SMALL: [f64; 30] = [
        12.70620474,
        4.30265273,
        3.18244631,
        2.77644511,
        2.57058184,
        2.44691185,
        2.36462425,
        2.30600414,
        2.26215716,
        2.22813885,
        2.20098516,
        2.17881283,
        2.16036866,
        2.14478669,
        2.13144955,
        2.11990530,
        2.10981558,
        2.10092204,
        2.09302405,
        2.08596345,
        2.07961384,
        2.07387307,
        2.06865761,
        2.06389856,
        2.05953855,
        2.05552944,
        2.05183052,
        2.04840714,
        2.04522964,
        2.04227246,
    ];
    if df <= SMALL.len() {
        return SMALL[df - 1];
    }
    let d = df as f64;
    1.95996398454 + (2.3722712303 + (2.82249861574 + 2.55584967951 / d) / d) / d
}

/// Close the upper edge forward and lower edge backward. Clip each edge at
/// actual frame intersections so an off-screen dose cannot move the boundary.
fn draw_ribbon(
    samples: &[[f64; 3]],
    mapper: &Mapper,
    color: &str,
    opacity: f64,
    paths: &mut Vec<PlotPath>,
) {
    if samples.len() < 2 {
        return;
    }
    let raw_poly: Vec<P> = samples
        .iter()
        .map(|&[x, _, hi]| [x, hi])
        .chain(samples.iter().rev().map(|&[x, lo, _]| [x, lo]))
        .collect();
    let mut poly = clip_polygon_to_rect(
        raw_poly,
        [mapper.x_min, mapper.x_max],
        [mapper.y_min, mapper.y_max],
    );
    if poly.len() >= 3 {
        for [x, y] in &mut poly {
            *x = mapper.map_x(*x);
            *y = mapper.map_y(*y);
        }
        paths.push(PlotPath::fill_only(polyline(&poly, true), color, opacity));
    }
}

fn scatter_trend(series: &DataPlotSeries, mapper: &Mapper, paths: &mut Vec<PlotPath>) {
    let finite: Vec<_> = series
        .points
        .iter()
        .filter(|p| p.x.is_finite() && p.y.is_finite())
        .collect();
    if finite.len() < 2 {
        return;
    }
    let n = finite.len() as f64;

    // Overflow-safe mean computation via initial magnitude scaling.
    let x_abs_max = finite
        .iter()
        .map(|p| p.x.abs())
        .fold(0.0_f64, f64::max);
    let y_abs_max = finite
        .iter()
        .map(|p| p.y.abs())
        .fold(0.0_f64, f64::max);
    let mx = if x_abs_max > 0.0 {
        x_abs_max * (finite.iter().map(|p| p.x / x_abs_max).sum::<f64>() / n)
    } else {
        0.0
    };
    let my = if y_abs_max > 0.0 {
        y_abs_max * (finite.iter().map(|p| p.y / y_abs_max).sum::<f64>() / n)
    } else {
        0.0
    };
    if !mx.is_finite() || !my.is_finite() {
        return;
    }

    let mut dx_max = 0.0_f64;
    let mut dy_max = 0.0_f64;
    let mut x0 = f64::INFINITY;
    let mut x1 = f64::NEG_INFINITY;
    for p in &finite {
        dx_max = dx_max.max((p.x - mx).abs());
        dy_max = dy_max.max((p.y - my).abs());
        x0 = x0.min(p.x);
        x1 = x1.max(p.x);
    }
    x0 = x0.max(mapper.x_min);
    x1 = x1.min(mapper.x_max);
    if dx_max <= 0.0 || !dx_max.is_finite() || !dy_max.is_finite() || x0 >= x1 {
        return;
    }

    // Center & rescale to u in [-1, 1], v in [-1, 1] to prevent picomolar underflow and 1e160 overflow.
    let mut suu = 0.0_f64;
    let mut suv = 0.0_f64;
    for p in &finite {
        let u = (p.x - mx) / dx_max;
        let v = if dy_max > 0.0 { (p.y - my) / dy_max } else { 0.0 };
        suu += u * u;
        suv += u * v;
    }
    if suu <= 0.0 || !suu.is_finite() || !suv.is_finite() {
        return;
    }

    // Reject near-constant x (e.g. 2-ULP float drift) using scale-relative variance check.
    let x_ref = x_abs_max.max(mx.abs());
    if x_ref > 0.0 {
        let rel_spread = dx_max / x_ref;
        let rel_var = rel_spread * rel_spread * (suu / n);
        if rel_var < 1e-12 {
            return;
        }
    }

    let color = sanitize_hex(&series.color, FALLBACK_SERIES_COLOR);
    let slope_uv = suv / suu;
    let fit = |x: f64| {
        let u = (x - mx) / dx_max;
        my + dy_max * slope_uv * u
    };
    if finite.len() >= 3 {
        let df = finite.len() - 2;
        let rss_v: f64 = if dy_max > 0.0 {
            finite
                .iter()
                .map(|p| {
                    let u = (p.x - mx) / dx_max;
                    let v = (p.y - my) / dy_max;
                    (v - slope_uv * u).powi(2)
                })
                .sum()
        } else {
            0.0
        };
        let se_y = dy_max * (rss_v / df as f64).sqrt();
        let scale = t_critical_95(df) * se_y;
        if scale.is_finite() {
            // Pointwise confidence interval for the fitted mean using Student-t(n-2, 0.975).
            let samples: Vec<_> = (0..=64)
                .map(|i| {
                    let x = x0 + (x1 - x0) * (i as f64 / 64.0);
                    let u = (x - mx) / dx_max;
                    let half = scale * (1.0 / n + (u * u) / suu).sqrt();
                    let y_hat = fit(x);
                    [x, y_hat - half, y_hat + half]
                })
                .collect();
            draw_ribbon(&samples, mapper, &color, 0.16, paths);
        }
    }

    if let Some((a, b)) = clip_segment(
        [x0, fit(x0)],
        [x1, fit(x1)],
        [mapper.x_min, mapper.x_max],
        [mapper.y_min, mapper.y_max],
    ) {
        let mut trend = PlotPath::stroke_only(
            line(
                [mapper.map_x(a[0]), mapper.map_y(a[1])],
                [mapper.map_x(b[0]), mapper.map_y(b[1])],
            ),
            &color,
            0.85 * MM_PER_PT,
        );
        trend.stroke_opacity = 0.9;
        trend.line_cap = Some(PathLineCap::Butt);
        paths.push(trend);
    }
}

fn render_scatter(
    node: &DataBoundPlotNode,
    mapper: &Mapper,
    paths: &mut Vec<PlotPath>,
    labels: &mut Vec<PendingLabel>,
) {
    if node.effective_show_trend() {
        for series in &node.series {
            scatter_trend(series, mapper, paths);
        }
    }
    for s in &node.series {
        let color = sanitize_hex(&s.color, FALLBACK_SERIES_COLOR);
        let shape = s.shape.unwrap_or(DataPlotShape::Circle);
        for p in &s.points {
            if !p.x.is_finite() || !p.y.is_finite() || !mapper.in_plot(p.x, p.y) {
                continue;
            }
            let cx = mapper.map_x(p.x);
            let cy = mapper.map_y(p.y);
            let hi = p.highlight.unwrap_or(false);
            let r = if hi { 1.25 } else { 0.92 };
            paths.push(PlotPath::fill_stroke(
                marker_segs(shape, cx, cy, r),
                &color,
                if hi { 0.96 } else { 0.82 },
                "#FFFFFF",
                1.0,
                (if hi { 0.35 } else { 0.22 }) * MM_PER_PT,
            ));
            if let Some(lbl) = p.label.as_deref().filter(|s| !s.trim().is_empty()) {
                labels.push(PendingLabel {
                    text: lbl.to_owned(),
                    anchor_x: cx,
                    anchor_y: cy,
                    priority: if hi { 2 } else { 1 },
                });
            }
        }
    }
}

fn render_volcano(
    node: &DataBoundPlotNode,
    mapper: &Mapper,
    paths: &mut Vec<PlotPath>,
    labels: &mut Vec<PendingLabel>,
) {
    // Pass 1: non-highlighted background dots (muted).
    for s in &node.series {
        let color = sanitize_hex(&s.color, FALLBACK_SERIES_COLOR);
        let shape = s.shape.unwrap_or(DataPlotShape::Circle);
        for p in &s.points {
            if !p.x.is_finite()
                || !p.y.is_finite()
                || !mapper.in_plot(p.x, p.y)
                || p.highlight.unwrap_or(false)
            {
                continue;
            }
            let cx = mapper.map_x(p.x);
            let cy = mapper.map_y(p.y);
            paths.push(PlotPath::fill_only(
                marker_segs(shape, cx, cy, 0.72),
                &color,
                0.55,
            ));
            if let Some(lbl) = p.label.as_deref().filter(|s| !s.trim().is_empty()) {
                labels.push(PendingLabel {
                    text: lbl.to_owned(),
                    anchor_x: cx,
                    anchor_y: cy,
                    priority: 0,
                });
            }
        }
    }
    // Pass 2: highlighted vivid up/down hits drawn on top with crisp white ring.
    for s in &node.series {
        let color = sanitize_hex(&s.color, FALLBACK_SERIES_COLOR);
        let shape = s.shape.unwrap_or(DataPlotShape::Circle);
        for p in &s.points {
            if !p.x.is_finite()
                || !p.y.is_finite()
                || !mapper.in_plot(p.x, p.y)
                || !p.highlight.unwrap_or(false)
            {
                continue;
            }
            let cx = mapper.map_x(p.x);
            let cy = mapper.map_y(p.y);
            paths.push(PlotPath::fill_stroke(
                marker_segs(shape, cx, cy, 1.05),
                &color,
                0.94,
                "#FFFFFF",
                0.95,
                0.28 * MM_PER_PT,
            ));
            if let Some(lbl) = p.label.as_deref().filter(|s| !s.trim().is_empty()) {
                labels.push(PendingLabel {
                    text: lbl.to_owned(),
                    anchor_x: cx,
                    anchor_y: cy,
                    priority: 2,
                });
            }
        }
    }
}

fn render_dot_plot(
    node: &DataBoundPlotNode,
    mapper: &Mapper,
    paths: &mut Vec<PlotPath>,
    labels: &mut Vec<PendingLabel>,
) {
    let mut s_max = 0.0_f64;
    for s in &node.series {
        for p in &s.points {
            if let Some(sz) = p.size.filter(|v| v.is_finite() && *v > 0.0) {
                s_max = s_max.max(sz);
            }
        }
    }
    let r_max = (mapper.pw.min(mapper.ph) * 0.085).clamp(1.5, 2.8);
    let r_default = r_max * 0.55;

    for s in &node.series {
        let color = sanitize_hex(&s.color, FALLBACK_SERIES_COLOR);
        for p in &s.points {
            if !p.x.is_finite() || !p.y.is_finite() || !mapper.in_plot(p.x, p.y) {
                continue;
            }
            // Zero-origin area-proportional radius: area ∝ r² ∝ size (Tufte Lie Factor = 1.0).
            // size == 0.0 gracefully omits the zero-area dot.
            let r = match p.size {
                Some(sz) if !sz.is_finite() || sz <= 0.0 => continue,
                Some(sz) if s_max > 0.0 => r_max * (sz / s_max).clamp(0.0, 1.0).sqrt(),
                _ => r_default,
            };
            let cx = mapper.map_x(p.x);
            let cy = mapper.map_y(p.y);
            let hi = p.highlight.unwrap_or(false);
            paths.push(PlotPath::fill_stroke(
                ellipse(cx, cy, r, r),
                &color,
                0.88,
                if hi { LABEL_TEXT_COLOR } else { SPINE_COLOR },
                if hi { 0.95 } else { 0.45 },
                (if hi { 0.65 } else { 0.35 }) * MM_PER_PT,
            ));
            if let Some(lbl) = p.label.as_deref().filter(|s| !s.trim().is_empty()) {
                labels.push(PendingLabel {
                    text: lbl.to_owned(),
                    anchor_x: cx,
                    anchor_y: cy,
                    priority: if hi { 2 } else { 1 },
                });
            }
        }
    }
}

fn render_violin_box(
    node: &DataBoundPlotNode,
    groups: &[ColumnGroup<'_>],
    mapper: &Mapper,
    paths: &mut Vec<PlotPath>,
    labels: &mut Vec<PendingLabel>,
) {
    let dodged = layout_dodged_columns(groups, mapper);
    let show_individuals = node.effective_show_individuals();
    let frame_x = [mapper.px, mapper.px + mapper.pw];
    let frame_y = [mapper.py, mapper.py + mapper.ph];

    for col in dodged {
        let s_idx = col.series_idx;
        let pts = col.pts;
        let s = &node.series[s_idx];
        let color = sanitize_hex(&s.color, FALLBACK_SERIES_COLOR);
        let shape = s.shape.unwrap_or(DataPlotShape::Circle);
        let cx = col.cx_mm;
        let col_w = col.slot_w_mm;

        let mut ys: Vec<f64> = pts.iter().map(|(_, p)| p.y).collect();
        ys.sort_by(|a, b| a.total_cmp(b));
        if ys.is_empty() {
            continue;
        }

        let n = ys.len();
        let q1 = quantile_sorted(&ys, 0.25);
        let med = quantile_sorted(&ys, 0.50);
        let q3 = quantile_sorted(&ys, 0.75);
        let iqr = (q3 - q1).max(0.0);
        let low_fence = q1 - 1.5 * iqr;
        let high_fence = q3 + 1.5 * iqr;
        let whisker_lo = ys.iter().copied().find(|&v| v >= low_fence).unwrap_or(ys[0]);
        let whisker_hi = ys
            .iter()
            .rev()
            .copied()
            .find(|&v| v <= high_fence)
            .unwrap_or(ys[n - 1]);

        // Robust Silverman Gaussian KDE violin envelope when n >= 3.
        if n >= 3 {
            let y_min_g = ys[0];
            let y_max_g = ys[n - 1];
            let span = (y_max_g - y_min_g).max(0.0);
            let mean = ys.iter().sum::<f64>() / (n as f64);
            let var = ys.iter().map(|v| (v - mean).powi(2)).sum::<f64>() / ((n - 1) as f64);
            let std = var.sqrt();
            // Silverman's rule of thumb: h = 0.9 * min(sd, IQR / 1.349) * n^(-1/5).
            let robust_scale = if iqr > 0.0 {
                std.min(iqr / 1.349)
            } else {
                std
            };
            let dom_span = (mapper.y_max - mapper.y_min).abs();
            let bw = if robust_scale > 0.0 {
                0.9 * robust_scale * (n as f64).powf(-0.2)
            } else if span > 0.0 {
                span * 0.1
            } else {
                dom_span * 0.02
            }
            .max(dom_span * 1e-4)
            .max(f64::MIN_POSITIVE * 1e6);

            // Build adaptive evaluation grid covering both the core [whisker_lo, whisker_hi]
            // and the full [y_min_g, y_max_g] range so tight clusters are resolved even with
            // far outliers, then evaluate strictly over visible range + margin.
            let mut eval_y: Vec<f64> = Vec::with_capacity(64);
            let core_lo = (whisker_lo - 2.0 * bw).max(y_min_g);
            let core_hi = (whisker_hi + 2.0 * bw).min(y_max_g);
            let core_span = (core_hi - core_lo).max(0.0);
            if core_span > 0.0 {
                let core_steps = 28usize;
                for i in 0..=core_steps {
                    eval_y.push(core_lo + core_span * (i as f64 / core_steps as f64));
                }
            }
            if span > 0.0 {
                let full_steps = 22usize;
                for i in 0..=full_steps {
                    eval_y.push(y_min_g + span * (i as f64 / full_steps as f64));
                }
            } else {
                eval_y.push(y_min_g - bw);
                eval_y.push(y_min_g);
                eval_y.push(y_min_g + bw);
            }
            eval_y.sort_by(|a, b| a.total_cmp(b));
            let dedup_tol = (bw * 1e-4).max(f64::MIN_POSITIVE * 1e6);
            eval_y.dedup_by(|a, b| (*a - *b).abs() <= dedup_tol);

            let mut dens = Vec::with_capacity(eval_y.len());
            let mut max_d = 0.0_f64;
            for &yv in &eval_y {
                let mut acc = 0.0;
                for &sample in &ys {
                    let z = (yv - sample) / bw;
                    acc += (-0.5 * z * z).exp();
                }
                max_d = max_d.max(acc);
                dens.push(acc);
            }
            if max_d > 1e-12 && eval_y.len() >= 2 {
                let half_v = if col.dodged { col_w * 0.44 } else { col_w * 0.46 };
                let mut raw_poly: Vec<P> = Vec::with_capacity(eval_y.len() * 2);
                for i in 0..eval_y.len() {
                    let dx = (dens[i] / max_d) * half_v;
                    raw_poly.push([cx + dx, mapper.map_y(eval_y[i])]);
                }
                for i in (0..eval_y.len()).rev() {
                    let dx = (dens[i] / max_d) * half_v;
                    raw_poly.push([cx - dx, mapper.map_y(eval_y[i])]);
                }
                // Clip violin polygon strictly to the plot frame so y never escapes.
                let clipped = clip_polygon_to_rect(raw_poly, frame_x, frame_y);
                if clipped.len() >= 3 {
                    paths.push(PlotPath::fill_stroke(
                        polyline(&clipped, true),
                        &color,
                        0.20,
                        &color,
                        0.55,
                        0.4 * MM_PER_PT,
                    ));
                }
            }
        }

        // Whiskers + caps (clipped to plot frame).
        let sy_wlo = mapper.map_y(whisker_lo);
        let sy_whi = mapper.map_y(whisker_hi);
        let sy_q1 = mapper.map_y(q1);
        let sy_q3 = mapper.map_y(q3);
        let sy_med = mapper.map_y(med);
        let box_half = col_w * 0.19;
        let cap_half = col_w * 0.11;

        if let Some((a, b)) = clip_segment([cx, sy_wlo], [cx, sy_q1], frame_x, frame_y) {
            paths.push(PlotPath::stroke_only(
                line(a, b),
                SPINE_COLOR,
                0.5 * MM_PER_PT,
            ));
        }
        if let Some((a, b)) = clip_segment([cx, sy_q3], [cx, sy_whi], frame_x, frame_y) {
            paths.push(PlotPath::stroke_only(
                line(a, b),
                SPINE_COLOR,
                0.5 * MM_PER_PT,
            ));
        }
        if sy_wlo >= frame_y[0] && sy_wlo <= frame_y[1] {
            paths.push(PlotPath::stroke_only(
                line([cx - cap_half, sy_wlo], [cx + cap_half, sy_wlo]),
                SPINE_COLOR,
                0.5 * MM_PER_PT,
            ));
        }
        if sy_whi >= frame_y[0] && sy_whi <= frame_y[1] {
            paths.push(PlotPath::stroke_only(
                line([cx - cap_half, sy_whi], [cx + cap_half, sy_whi]),
                SPINE_COLOR,
                0.5 * MM_PER_PT,
            ));
        }

        // IQR box (clipped vertically to plot frame).
        let box_top = sy_q3.min(sy_q1).max(frame_y[0]);
        let box_bot = sy_q3.max(sy_q1).min(frame_y[1]);
        if box_bot >= box_top {
            let box_h = (box_bot - box_top).max(0.4);
            paths.push(PlotPath::fill_stroke(
                rect(cx - box_half, box_top, box_half * 2.0, box_h),
                &color,
                0.42,
                SPINE_COLOR,
                0.9,
                0.5 * MM_PER_PT,
            ));
        }

        // Bold median bar (only when inside frame).
        if sy_med >= frame_y[0] && sy_med <= frame_y[1] {
            paths.push(PlotPath::stroke_only(
                line([cx - box_half, sy_med], [cx + box_half, sy_med]),
                LABEL_TEXT_COLOR,
                1.1 * MM_PER_PT,
            ));
        }

        // Overlaid jittered individual points, OR Tukey outlier fliers when show_individuals == false.
        if show_individuals {
            let jitter_half = col_w * 0.24;
            for &(p_idx, p) in pts {
                if !mapper.in_plot(p.x, p.y) {
                    continue;
                }
                let jx = (cx + deterministic_jitter(s_idx, p_idx) * jitter_half)
                    .clamp(frame_x[0], frame_x[1]);
                let jy = mapper.map_y(p.y);
                let hi = p.highlight.unwrap_or(false);
                paths.push(PlotPath::fill_stroke(
                    marker_segs(shape, jx, jy, if hi { 0.88 } else { 0.62 }),
                    &color,
                    0.88,
                    "#FFFFFF",
                    0.95,
                    0.25 * MM_PER_PT,
                ));
                if let Some(lbl) = p.label.as_deref().filter(|s| !s.trim().is_empty()) {
                    labels.push(PendingLabel {
                        text: lbl.to_owned(),
                        anchor_x: jx,
                        anchor_y: jy,
                        priority: if hi { 2 } else { 1 },
                    });
                }
            }
        } else {
            for &(_, p) in pts {
                if (p.y < low_fence || p.y > high_fence) && mapper.in_plot(p.x, p.y) {
                    let jy = mapper.map_y(p.y);
                    paths.push(PlotPath::fill_stroke(
                        marker_segs(DataPlotShape::Diamond, cx, jy, 0.72),
                        "#FFFFFF",
                        1.0,
                        &color,
                        0.95,
                        0.45 * MM_PER_PT,
                    ));
                    if let Some(lbl) = p.label.as_deref().filter(|s| !s.trim().is_empty()) {
                        labels.push(PendingLabel {
                            text: lbl.to_owned(),
                            anchor_x: cx,
                            anchor_y: jy,
                            priority: if p.highlight.unwrap_or(false) { 2 } else { 1 },
                        });
                    }
                }
            }
        }
    }
}

/// Emit a single right-continuous step CI ribbon polygon from contiguous `(x0, x1, lo, hi)`
/// intervals where upper and lower step boundaries align to the exact same time intervals.
fn flush_km_ci_run(
    run: &[[f64; 4]],
    mapper: &Mapper,
    color: &str,
    paths: &mut Vec<PlotPath>,
) {
    if run.is_empty() {
        return;
    }
    let mut poly: Vec<P> = Vec::with_capacity(run.len() * 4);
    // Forward along upper step edge: each interval [x0, x1] holds `hi`.
    for (i, &[x0, x1, _, hi]) in run.iter().enumerate() {
        let sx0 = mapper.map_x(x0);
        let sx1 = mapper.map_x(x1);
        let sy_hi = mapper.map_y(hi);
        if i == 0 {
            poly.push([sx0, sy_hi]);
        } else {
            // Vertical step at x0 from previous interval's hi to current interval's hi.
            poly.push([sx0, sy_hi]);
        }
        poly.push([sx1, sy_hi]);
    }
    // Backward along lower step edge: each interval [x0, x1] holds its OWN `lo` (no left shift!).
    for &[x0, x1, lo, _] in run.iter().rev() {
        let sx0 = mapper.map_x(x0);
        let sx1 = mapper.map_x(x1);
        let sy_lo = mapper.map_y(lo);
        poly.push([sx1, sy_lo]);
        poly.push([sx0, sy_lo]);
    }
    if poly.len() >= 3 {
        paths.push(PlotPath::fill_only(polyline(&poly, true), color, 0.16));
    }
}

fn render_kaplan_meier(
    node: &DataBoundPlotNode,
    mapper: &Mapper,
    paths: &mut Vec<PlotPath>,
    labels: &mut Vec<PendingLabel>,
) {
    let x_bounds = [mapper.x_min, mapper.x_max];
    let y_bounds = [mapper.y_min, mapper.y_max];

    for s in &node.series {
        let color = sanitize_hex(&s.color, FALLBACK_SERIES_COLOR);
        let mut pts: Vec<&DataPlotPoint> = s
            .points
            .iter()
            .filter(|p| p.x.is_finite() && p.y.is_finite())
            .collect();
        pts.sort_by(|a, b| a.x.total_cmp(&b.x));
        if pts.is_empty() {
            continue;
        }

        // 1. Right-continuous step CI band aligned to exact [x_i, x_{i+1}) intervals,
        //    clipped to [x_min, x_max] × [y_min, y_max], and broken cleanly at any event
        //    missing (y_low, y_high) so the survival curve never exits its own plotted CI.
        let mut ci_run: Vec<[f64; 4]> = Vec::new();
        for i in 0..pts.len().saturating_sub(1) {
            let p0 = pts[i];
            let p1 = pts[i + 1];
            let ci = match (p0.y_low, p0.y_high) {
                (Some(lo), Some(hi)) if lo.is_finite() && hi.is_finite() && lo <= hi => {
                    Some((lo, hi))
                }
                _ => None,
            };
            let Some((lo, hi)) = ci else {
                flush_km_ci_run(&ci_run, mapper, &color, paths);
                ci_run.clear();
                continue;
            };
            // Clip horizontal interval [p0.x, p1.x] to [x_min, x_max] without dragging post-horizon events.
            if p1.x <= mapper.x_min || p0.x >= mapper.x_max {
                continue;
            }
            let xa = p0.x.max(mapper.x_min);
            let xb = p1.x.min(mapper.x_max);
            if xb <= xa || hi < mapper.y_min || lo > mapper.y_max {
                flush_km_ci_run(&ci_run, mapper, &color, paths);
                ci_run.clear();
                continue;
            }
            let lo_c = lo.clamp(mapper.y_min, mapper.y_max);
            let hi_c = hi.clamp(mapper.y_min, mapper.y_max);
            if let Some(prev) = ci_run.last() {
                if (prev[1] - xa).abs() > (mapper.x_max - mapper.x_min).abs() * 1e-9 {
                    flush_km_ci_run(&ci_run, mapper, &color, paths);
                    ci_run.clear();
                }
            }
            ci_run.push([xa, xb, lo_c, hi_c]);
        }
        flush_km_ci_run(&ci_run, mapper, &color, paths);

        // 2. Right-continuous step survival curve clipped cleanly at [x_min, x_max]:
        //    post-horizon events (p.x > x_max) hold the last survival value at x <= x_max
        //    horizontally to x_max without fabricating a vertical mortality cliff!
        let mut raw_segs: Vec<(P, P)> = Vec::with_capacity(pts.len() * 2);
        for i in 0..pts.len().saturating_sub(1) {
            let p0 = pts[i];
            let p1 = pts[i + 1];
            // Horizontal hold at y = p0.y across [p0.x, p1.x].
            if p1.x >= mapper.x_min && p0.x <= mapper.x_max {
                let xa = p0.x.max(mapper.x_min);
                let xb = p1.x.min(mapper.x_max);
                if xb >= xa {
                    raw_segs.push(([xa, p0.y], [xb, p0.y]));
                }
            }
            // Vertical drop at p1.x ONLY when the event actually occurs inside [x_min, x_max].
            if p1.x >= mapper.x_min && p1.x <= mapper.x_max && (p1.y - p0.y).abs() > 0.0 {
                raw_segs.push(([p1.x, p0.y], [p1.x, p1.y]));
            }
        }
        // Single-point fallback when in frame.
        if pts.len() == 1 && mapper.in_plot(pts[0].x, pts[0].y) {
            let sx = mapper.map_x(pts[0].x);
            let sy = mapper.map_y(pts[0].y);
            let mut curve = PlotPath::stroke_only(
                vec![Seg::M([sx, sy]), Seg::L([sx, sy])],
                &color,
                0.95 * MM_PER_PT,
            );
            curve.line_join = Some(PathLineJoin::Miter);
            paths.push(curve);
        } else {
            let mut step_pts: Vec<P> = Vec::with_capacity(raw_segs.len() + 2);
            let flush_curve = |buf: &mut Vec<P>, paths: &mut Vec<PlotPath>| {
                if buf.len() >= 2 {
                    let mut curve = PlotPath::stroke_only(
                        polyline(buf, false),
                        &color,
                        0.95 * MM_PER_PT,
                    );
                    curve.line_join = Some(PathLineJoin::Miter);
                    paths.push(curve);
                }
                buf.clear();
            };
            for (a, b) in raw_segs {
                if let Some((ca, cb)) = clip_segment(a, b, x_bounds, y_bounds) {
                    let sa = [mapper.map_x(ca[0]), mapper.map_y(ca[1])];
                    let sb = [mapper.map_x(cb[0]), mapper.map_y(cb[1])];
                    if let Some(&last) = step_pts.last() {
                        if (last[0] - sa[0]).hypot(last[1] - sa[1]) > 1e-4 {
                            flush_curve(&mut step_pts, paths);
                            step_pts.push(sa);
                        }
                    } else {
                        step_pts.push(sa);
                    }
                    if (sa[0] - sb[0]).hypot(sa[1] - sb[1]) > 1e-6 || step_pts.len() == 1 {
                        step_pts.push(sb);
                    }
                } else {
                    flush_curve(&mut step_pts, paths);
                }
            }
            flush_curve(&mut step_pts, paths);
        }

        // 3. Censoring ticks on highlighted observations + direct annotations.
        for p in &pts {
            if !mapper.in_plot(p.x, p.y) {
                continue;
            }
            let cx = mapper.map_x(p.x);
            let cy = mapper.map_y(p.y);
            if p.highlight.unwrap_or(false) {
                paths.push(PlotPath::stroke_only(
                    line([cx, cy - 0.85], [cx, cy + 0.85]),
                    &color,
                    0.55 * MM_PER_PT,
                ));
            }
            if let Some(lbl) = p.label.as_deref().filter(|s| !s.trim().is_empty()) {
                labels.push(PendingLabel {
                    text: lbl.to_owned(),
                    anchor_x: cx,
                    anchor_y: cy,
                    priority: if p.highlight.unwrap_or(false) { 2 } else { 1 },
                });
            }
        }
    }
}

struct AggregatedDosePoint {
    x: f64,
    y: f64,
    y_low: Option<f64>,
    y_high: Option<f64>,
    highlight: bool,
    label: Option<String>,
}

fn aggregate_dose_replicates(pts: &[&DataPlotPoint]) -> Vec<AggregatedDosePoint> {
    if pts.is_empty() {
        return Vec::new();
    }
    let x_lo = pts[0].x;
    let x_hi = pts[pts.len() - 1].x;
    let x_span = (x_hi - x_lo).abs();
    let x_scale = x_lo.abs().max(x_hi.abs());
    let tol = (x_span * 1e-9).max(x_scale * 1e-12).max(f64::MIN_POSITIVE * 1e6);

    let mut out = Vec::new();
    let mut i = 0usize;
    while i < pts.len() {
        let mut j = i + 1;
        while j < pts.len() && (pts[j].x - pts[i].x).abs() <= tol {
            j += 1;
        }
        let group = &pts[i..j];
        if group.len() == 1 {
            let p = group[0];
            out.push(AggregatedDosePoint {
                x: p.x,
                y: p.y,
                y_low: p.y_low.filter(|v| v.is_finite()),
                y_high: p.y_high.filter(|v| v.is_finite()),
                highlight: p.highlight.unwrap_or(false),
                label: p
                    .label
                    .as_deref()
                    .filter(|s| !s.trim().is_empty())
                    .map(str::to_owned),
            });
        } else {
            let n = group.len() as f64;
            let mean_x = group.iter().map(|p| p.x).sum::<f64>() / n;
            let mean_y = group.iter().map(|p| p.y).sum::<f64>() / n;
            let var = group
                .iter()
                .map(|p| (p.y - mean_y).powi(2))
                .sum::<f64>()
                / (n - 1.0);
            let sd = var.sqrt();
            let (y_low, y_high) = if sd.is_finite() && sd > 0.0 {
                (Some(mean_y - sd), Some(mean_y + sd))
            } else {
                (None, None)
            };
            let highlight = group.iter().any(|p| p.highlight.unwrap_or(false));
            let label = group
                .iter()
                .find_map(|p| p.label.as_deref().filter(|s| !s.trim().is_empty()))
                .map(str::to_owned);
            out.push(AggregatedDosePoint {
                x: mean_x,
                y: mean_y,
                y_low,
                y_high,
                highlight,
                label,
            });
        }
        i = j;
    }
    out
}

fn render_dose_response(
    node: &DataBoundPlotNode,
    mapper: &Mapper,
    paths: &mut Vec<PlotPath>,
    labels: &mut Vec<PendingLabel>,
) {
    let frame_x = [mapper.px, mapper.px + mapper.pw];
    let frame_y = [mapper.py, mapper.py + mapper.ph];

    for s in &node.series {
        let color = sanitize_hex(&s.color, FALLBACK_SERIES_COLOR);
        let shape = s.shape.unwrap_or(DataPlotShape::Circle);
        let mut pts: Vec<&DataPlotPoint> = s
            .points
            .iter()
            .filter(|p| p.x.is_finite() && p.y.is_finite())
            .collect();
        pts.sort_by(|a, b| a.x.total_cmp(&b.x));
        if pts.is_empty() {
            continue;
        }

        // Aggregate replicate wells at identical doses into mean ± SD rather than vertical spikes.
        let agg = aggregate_dose_replicates(&pts);

        // A missing or one-sided interval breaks the ribbon at that dose.
        let mut intervals = Vec::new();
        for p in &agg {
            match (p.y_low, p.y_high) {
                (Some(lo), Some(hi)) if lo.is_finite() && hi.is_finite() && lo <= hi => {
                    intervals.push([p.x, lo, hi]);
                }
                _ => {
                    draw_ribbon(&intervals, mapper, &color, 0.15, paths);
                    intervals.clear();
                }
            }
        }
        draw_ribbon(&intervals, mapper, &color, 0.15, paths);

        // Smooth curve connecting aggregated doses, strictly clipped to plot_rect.
        let screen_pts: Vec<P> = agg
            .iter()
            .map(|p| [mapper.map_x(p.x), mapper.map_y(p.y)])
            .collect();
        if screen_pts.len() >= 2 {
            for segs in clipped_smooth_curve_segs(&screen_pts, frame_x, frame_y) {
                paths.push(PlotPath::stroke_only(segs, &color, 0.9 * MM_PER_PT));
            }
        }

        // Error bars + aggregated dose markers.
        for p in &agg {
            if !mapper.in_plot(p.x, p.y) {
                continue;
            }
            let cx = mapper.map_x(p.x);
            let cy = mapper.map_y(p.y);
            if p.y_low.is_some() || p.y_high.is_some() {
                let lo = p.y_low.unwrap_or(p.y);
                let hi = p.y_high.unwrap_or(p.y);
                let sy_lo = mapper.map_y(lo.clamp(mapper.y_min, mapper.y_max));
                let sy_hi = mapper.map_y(hi.clamp(mapper.y_min, mapper.y_max));
                let cap = 0.85_f64;
                paths.push(PlotPath::stroke_only(
                    line([cx, sy_lo], [cx, sy_hi]),
                    &color,
                    0.5 * MM_PER_PT,
                ));
                paths.push(PlotPath::stroke_only(
                    line([cx - cap, sy_lo], [cx + cap, sy_lo]),
                    &color,
                    0.5 * MM_PER_PT,
                ));
                paths.push(PlotPath::stroke_only(
                    line([cx - cap, sy_hi], [cx + cap, sy_hi]),
                    &color,
                    0.5 * MM_PER_PT,
                ));
            }
            let hi = p.highlight;
            paths.push(PlotPath::fill_stroke(
                marker_segs(shape, cx, cy, if hi { 1.2 } else { 0.92 }),
                &color,
                0.95,
                "#FFFFFF",
                1.0,
                0.32 * MM_PER_PT,
            ));
            if let Some(lbl) = p.label.as_deref() {
                labels.push(PendingLabel {
                    text: lbl.to_owned(),
                    anchor_x: cx,
                    anchor_y: cy,
                    priority: if hi { 2 } else { 1 },
                });
            }
        }
    }
}

fn render_bar_points(
    node: &DataBoundPlotNode,
    groups: &[ColumnGroup<'_>],
    mapper: &Mapper,
    paths: &mut Vec<PlotPath>,
    labels: &mut Vec<PendingLabel>,
) {
    let dodged = layout_dodged_columns(groups, mapper);
    let show_individuals = node.effective_show_individuals();
    let baseline_y = 0.0_f64.clamp(mapper.y_min, mapper.y_max);
    let sy_base = mapper.map_y(baseline_y);

    for col in dodged {
        let s_idx = col.series_idx;
        let pts = col.pts;
        let s = &node.series[s_idx];
        let color = sanitize_hex(&s.color, FALLBACK_SERIES_COLOR);
        let shape = s.shape.unwrap_or(DataPlotShape::Circle);
        let cx = col.cx_mm;
        let n = pts.len();
        if n == 0 {
            continue;
        }
        let mean_y = pts.iter().map(|(_, p)| p.y).sum::<f64>() / (n as f64);
        let sy_mean = mapper.map_y(mean_y.clamp(mapper.y_min, mapper.y_max));

        let bar_w = if col.dodged {
            (col.slot_w_mm * 0.80).max(0.8)
        } else {
            col.slot_w_mm * 0.62
        };
        let bar_top = sy_mean.min(sy_base);
        let bar_h = (sy_base - sy_mean).abs().max(0.2);

        // Subtle pale summary bar.
        paths.push(PlotPath::fill_stroke(
            rect(cx - bar_w / 2.0, bar_top, bar_w, bar_h),
            &color,
            0.28,
            &color,
            0.92,
            0.55 * MM_PER_PT,
        ));

        // Error bar (mean ± sample SD with n - 1 denominator for n >= 2, matching Web Studio
        // displayList.ts and standard biomedical captions; explicit y_low/y_high for n == 1).
        let err_bounds = if n >= 2 {
            let var = pts
                .iter()
                .map(|(_, p)| (p.y - mean_y).powi(2))
                .sum::<f64>()
                / ((n - 1) as f64);
            let sd = var.sqrt();
            (sd.is_finite() && sd > 0.0).then_some((mean_y - sd, mean_y + sd))
        } else {
            let p = pts[0].1;
            if p.y_low.is_some() || p.y_high.is_some() {
                let lo = p.y_low.filter(|v| v.is_finite()).unwrap_or(p.y);
                let hi = p.y_high.filter(|v| v.is_finite()).unwrap_or(p.y);
                Some((lo, hi))
            } else {
                None
            }
        };

        if let Some((elo, ehi)) = err_bounds {
            let sy_lo = mapper.map_y(elo.clamp(mapper.y_min, mapper.y_max));
            let sy_hi = mapper.map_y(ehi.clamp(mapper.y_min, mapper.y_max));
            let cap = (bar_w * 0.24).clamp(0.45, 2.2);
            paths.push(PlotPath::stroke_only(
                line([cx, sy_lo], [cx, sy_hi]),
                SPINE_COLOR,
                0.55 * MM_PER_PT,
            ));
            paths.push(PlotPath::stroke_only(
                line([cx - cap, sy_lo], [cx + cap, sy_lo]),
                SPINE_COLOR,
                0.55 * MM_PER_PT,
            ));
            paths.push(PlotPath::stroke_only(
                line([cx - cap, sy_hi], [cx + cap, sy_hi]),
                SPINE_COLOR,
                0.55 * MM_PER_PT,
            ));
        }

        // Overlaid deterministic jittered individual points bounded strictly inside each bar.
        if show_individuals {
            let jitter_half = (bar_w * 0.30).min((bar_w * 0.5 - 0.25).max(0.0));
            for &(p_idx, p) in pts {
                if !mapper.in_plot(p.x, p.y) {
                    continue;
                }
                let jx = cx + deterministic_jitter(s_idx, p_idx) * jitter_half;
                let jy = mapper.map_y(p.y);
                let hi = p.highlight.unwrap_or(false);
                paths.push(PlotPath::fill_stroke(
                    marker_segs(shape, jx, jy, if hi { 0.9 } else { 0.68 }),
                    &color,
                    0.92,
                    "#FFFFFF",
                    0.95,
                    0.25 * MM_PER_PT,
                ));
                if let Some(lbl) = p.label.as_deref().filter(|s| !s.trim().is_empty()) {
                    labels.push(PendingLabel {
                        text: lbl.to_owned(),
                        anchor_x: jx,
                        anchor_y: jy,
                        priority: if hi { 2 } else { 1 },
                    });
                }
            }
        }
    }
}

fn sanitize_clip_id(raw: &str) -> String {
    let mut out = String::from("plot-clip-");
    for c in raw.chars() {
        if c.is_ascii_alphanumeric() || c == '-' || c == '_' {
            out.push(c);
        } else {
            out.push('_');
        }
    }
    out
}

fn write_plot_path_svg(out: &mut String, p: &PlotPath) {
    if p.segs.is_empty() {
        return;
    }
    let d = svg_d(&p.segs);
    let _ = write!(out, "<path d=\"{d}\"");
    match &p.fill {
        Some(hex) => {
            let _ = write!(out, " fill=\"{hex}\"");
            if (p.fill_opacity - 1.0).abs() > 1e-3 {
                let _ = write!(
                    out,
                    " fill-opacity=\"{}\"",
                    num(p.fill_opacity.clamp(0.0, 1.0))
                );
            }
        }
        None => out.push_str(" fill=\"none\""),
    }
    match &p.stroke {
        Some(hex) if p.stroke_width_mm > 0.0 => {
            let _ = write!(
                out,
                " stroke=\"{hex}\" stroke-width=\"{}\"",
                num(p.stroke_width_mm)
            );
            if (p.stroke_opacity - 1.0).abs() > 1e-3 {
                let _ = write!(
                    out,
                    " stroke-opacity=\"{}\"",
                    num(p.stroke_opacity.clamp(0.0, 1.0))
                );
            }
            if let Some(cap) = p.line_cap {
                let _ = write!(out, " stroke-linecap=\"{}\"", cap.as_str());
            }
            if let Some(join) = p.line_join {
                let _ = write!(out, " stroke-linejoin=\"{}\"", join.as_str());
            }
            if let Some(dash) = &p.dash {
                let ds: Vec<String> = dash.iter().map(|v| num(*v)).collect();
                let _ = write!(out, " stroke-dasharray=\"{}\"", ds.join(" "));
            }
        }
        _ => out.push_str(" stroke=\"none\""),
    }
    out.push_str("/>");
}

/// Render a [`DataBoundPlotNode`] into an inner SVG fragment in local mm coordinates
/// `[0, width_mm] × [0, height_mm]`. Every string is XML-escaped and every coordinate is finite.
pub fn render_data_plot_svg(node: &DataBoundPlotNode) -> String {
    let (scene, clip_range) = build_plot_scene_with_clip_range(node);
    let mut out = String::with_capacity(scene.paths.len() * 96 + scene.texts.len() * 128 + 384);

    let [px, py, pw, ph] = scene.plot_rect;
    let clip_id = sanitize_clip_id(node.id.as_str());
    let _ = write!(
        out,
        "<defs><clipPath id=\"{clip_id}\"><rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\"/></clipPath></defs>",
        num(px),
        num(py),
        num(pw.max(0.0)),
        num(ph.max(0.0)),
    );

    for p in &scene.paths[..clip_range.start] {
        write_plot_path_svg(&mut out, p);
    }
    if clip_range.start < clip_range.end {
        let _ = write!(out, "<g clip-path=\"url(#{clip_id})\">");
        for p in &scene.paths[clip_range.clone()] {
            write_plot_path_svg(&mut out, p);
        }
        out.push_str("</g>");
    }
    for p in &scene.paths[clip_range.end..] {
        write_plot_path_svg(&mut out, p);
    }

    for t in &scene.texts {
        let anchor = match t.align {
            TextAlign::Left => "start",
            TextAlign::Center => "middle",
            TextAlign::Right => "end",
        };
        let size_mm = t.font_pt * MM_PER_PT;
        let _ = write!(
            out,
            "<text font-family=\"{}\" font-size=\"{}\" text-anchor=\"{anchor}\" fill=\"{}\"",
            xml_escape(FONT_STACK),
            num(size_mm),
            t.fill
        );
        if t.bold {
            out.push_str(" font-weight=\"bold\"");
        }
        if t.rotate_deg.abs() > 1e-6 {
            let _ = write!(
                out,
                " transform=\"translate({} {}) rotate({})\" x=\"0\" y=\"0\"",
                num(t.x_mm),
                num(t.y_mm),
                num(t.rotate_deg)
            );
        } else {
            let _ = write!(out, " x=\"{}\" y=\"{}\"", num(t.x_mm), num(t.y_mm));
        }
        let _ = write!(out, ">{}</text>", xml_escape(&t.text));
    }

    out
}

/// Render a [`DataBoundPlotNode`] as a standalone physical-mm `<svg>` document.
pub fn render_data_plot_standalone_svg(node: &DataBoundPlotNode) -> String {
    let w = safe_f64(node.width_mm, 80.0).max(4.0);
    let h = safe_f64(node.height_mm, 60.0).max(4.0);
    let inner = render_data_plot_svg(node);
    format!(
        "<svg xmlns=\"http://www.w3.org/2000/svg\" version=\"1.1\" width=\"{w}mm\" height=\"{h}mm\" viewBox=\"0 0 {w} {h}\">{inner}</svg>",
        w = num(w),
        h = num(h),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::auditor::{apply_fixes, audit, AuditInputs, GateStatus, Rule, Target};
    use crate::canon::{parse_strict, to_canonical_bytes};
    use crate::commands::Session;
    use crate::schema::{
        id, validate, DataBoundPlotNode, DataPlotKind, DataPlotPoint, DataPlotRefLine,
        DataPlotSeries, DataPlotShape, FigSmithDocV1, Preset, SceneNode, SceneTree,
        MAX_DATA_PLOT_POINTS,
    };
    use crate::spatial::{node_ports, HeuristicTextMetrics, SceneGeometry};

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

    fn base_plot(kind: DataPlotKind, series: Vec<DataPlotSeries>) -> DataBoundPlotNode {
        DataBoundPlotNode {
            id: id("plot_1"),
            name: "Data Plot".to_owned(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [8.0, 10.0],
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
            plot_kind: kind,
            title: Some("Sample Plot".to_owned()),
            x_label: Some("X axis".to_owned()),
            y_label: Some("Y axis".to_owned()),
            show_individuals: None,
            show_legend: None,
            show_trend: None,
            x_range: None,
            y_range: None,
            series,
            reference_lines: None,
            source_file: Some("results/summary.csv".to_owned()),
            source_sha256: Some(
                "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef".to_owned(),
            ),
            font_size_pt: Some(7.5),
        }
    }

    fn doc_with_plot(plot: DataBoundPlotNode) -> FigSmithDocV1 {
        let mut doc = FigSmithDocV1::new_empty(id("doc_plot"), "Plot Test", Preset::Nature1Col, 80.0);
        let nid = plot.id.clone();
        doc.layers[0].roots.push(nid.clone());
        doc.nodes.insert(nid, SceneNode::DataPlot(plot));
        doc
    }

    fn series(label: &str, points: Vec<DataPlotPoint>) -> DataPlotSeries {
        DataPlotSeries {
            id: label.into(),
            label: label.into(),
            color: "#0072B2".into(),
            shape: None,
            points,
        }
    }

    #[test]
    fn narrow_legend_wraps_whole_entries_above_frame() {
        let mut plot = base_plot(
            DataPlotKind::Scatter,
            (1..=6)
                .map(|i| series(&format!("Treatment arm {i}"), vec![pt(i as f64, 2.0)]))
                .collect(),
        );
        plot.width_mm = 80.0;
        let scene = build_plot_scene(&plot);
        let [px, py, pw, _] = scene.plot_rect;
        let entries: Vec<_> = scene
            .texts
            .iter()
            .filter(|t| t.text.starts_with("Treatment"))
            .collect();
        assert_eq!(entries.len(), plot.series.len());
        let mut rows = 0;
        let mut last_y = 0.0;
        let mut end = px;
        for (t, s) in entries.iter().zip(&plot.series) {
            assert_eq!(t.text, s.label);
            if t.y_mm > last_y {
                rows += 1;
                last_y = t.y_mm;
                end = px;
            }
            assert!(t.x_mm >= end && t.y_mm + 0.3 * t.font_pt * MM_PER_PT < py);
            end = t.x_mm + text_width_em(&t.text, false) * t.font_pt * MM_PER_PT;
            assert!(end <= px + pw);
        }
        assert!((2..=3).contains(&rows));
        plot.series.truncate(1);
        plot.series[0].label.clear();
        plot.series[0].id = "W".repeat(64);
        let single = build_plot_scene(&plot);
        assert!(single.plot_rect[1] < py);
        let fallback = single
            .texts
            .iter()
            .find(|t| t.text == plot.series[0].id)
            .unwrap();
        assert!(
            fallback.x_mm + text_width_em(&fallback.text, false) * fallback.font_pt * MM_PER_PT
                <= px + pw
        );
    }

    #[test]
    fn categorical_ticks_rotate_only_when_crowded_and_clear_the_axis_title() {
        let names = ["sgNTC", "sgTP53", "sgCDKN2A", "sgIFNGR1", "sgJAK1"];
        for kind in [DataPlotKind::BarPoints, DataPlotKind::ViolinBox] {
            let mut plot = base_plot(
                kind,
                names
                    .iter()
                    .enumerate()
                    .rev()
                    .map(|(i, name)| series(name, vec![pt(i as f64, 1.0), pt(i as f64, 2.0)]))
                    .collect(),
            );
            plot.show_legend = Some(false);
            let scene = build_plot_scene(&plot);
            let [px, py, _, ph] = scene.plot_rect;
            let ticks: Vec<_> = scene
                .texts
                .iter()
                .filter(|t| t.fill == TICK_TEXT_COLOR && t.x_mm >= px && t.y_mm > py + ph)
                .collect();
            assert_eq!(
                ticks.iter().map(|t| t.text.as_str()).collect::<Vec<_>>(),
                names
            );
            let axis = scene.texts.iter().find(|t| t.text == "X axis").unwrap();
            for t in ticks {
                assert_eq!((t.align, t.rotate_deg), (TextAlign::Right, -35.0));
                let descent = 0.3 + text_width_em(&t.text, false) * 35.0_f64.to_radians().sin();
                assert!(
                    t.y_mm + descent * t.font_pt * MM_PER_PT < axis.y_mm - axis.font_pt * MM_PER_PT
                );
            }
            plot.width_mm = 150.0;
            let wide = build_plot_scene(&plot);
            assert!(wide.plot_rect[3] > ph);
            assert_eq!(
                wide.texts
                    .iter()
                    .filter(|t| names.contains(&t.text.as_str()) && t.rotate_deg == 0.0)
                    .count(),
                5
            );
            plot.series[0].points[0].x = 3.0;
            assert!(!build_plot_scene(&plot)
                .texts
                .iter()
                .any(|t| names.contains(&t.text.as_str())));
        }
    }

    #[test]
    fn scatter_trend_and_pointwise_mean_interval_stop_at_observations() {
        let mut plot = base_plot(
            DataPlotKind::Scatter,
            vec![series(
                "group",
                vec![pt(4.0, 1.0), pt(2.0, 1.0), pt(3.0, 4.0)],
            )],
        );
        plot.show_trend = Some(true);
        plot.x_range = Some([0.0, 10.0]);
        plot.y_range = Some([-30.0, 34.0]);
        let scene = build_plot_scene(&plot);
        let [px, py, pw, ph] = scene.plot_rect;
        let left = px + 0.2 * pw;
        let right = px + 0.4 * pw;
        let mid = py + 0.5 * ph;
        let band = &scene.paths[1];
        assert_eq!(band.fill_opacity, 0.16);
        assert_eq!(band.segs.last(), Some(&Seg::Z));
        let mut upper_mid = f64::INFINITY;
        for seg in &band.segs {
            if let Seg::M([x, y]) | Seg::L([x, y]) = *seg {
                assert!((left..=right).contains(&x));
                assert!((py..=py + ph).contains(&y));
                if (x - px - 0.3 * pw).abs() < 1e-8 {
                    upper_mid = upper_mid.min(y);
                }
            }
        }
        // Mean = 2, residual sum of squares = 6, df = 1, leverage at x=3 is 1/3.
        assert!(((mid - upper_mid) * 64.0 / ph - 12.70620474 * 2.0_f64.sqrt()).abs() < 1e-6);
        assert_eq!(scene.paths[2].segs, line([left, mid], [right, mid]));
        assert_eq!(scene.paths[3].stroke.as_deref(), Some("#FFFFFF"));
        assert_eq!(scene.paths[3].stroke_width_mm, 0.22 * MM_PER_PT);
        assert!((t_critical_95(31) - 2.0395134464).abs() < 2e-6);

        plot.x_range = Some([2.5, 5.5]);
        plot.y_range = Some([0.0, 4.0]);
        let clipped = build_plot_scene(&plot);
        let [px, py, pw, ph] = clipped.plot_rect;
        let mid = py + ph / 2.0;
        assert_eq!(clipped.paths[2].segs, line([px, mid], [px + pw / 2.0, mid]));
        for seg in &clipped.paths[1].segs {
            if let Seg::M([x, y]) | Seg::L([x, y]) = *seg {
                assert!((px..=px + pw / 2.0).contains(&x));
                assert!((py..=py + ph).contains(&y));
            }
        }
        plot.series[0].points.pop();
        let pair = build_plot_scene(&plot);
        assert!(!pair.paths.iter().any(|p| p.fill_opacity == 0.16));
        assert_eq!(pair.paths[1].stroke_opacity, 0.9);
    }

    #[test]
    fn dose_ribbon_connects_sorted_intervals_and_breaks_at_missing_bounds() {
        let dose = |x: f64| DataPlotPoint {
            y_low: Some(x),
            y_high: Some(x + 2.0),
            ..pt(x, x + 1.0)
        };
        let mut plot = base_plot(
            DataPlotKind::DoseResponse,
            vec![series("dose", vec![dose(3.0), dose(1.0), dose(2.0)])],
        );
        plot.x_range = Some([1.5, 2.5]);
        plot.y_range = Some([0.0, 6.0]);
        let scene = build_plot_scene(&plot);
        let [px, py, pw, ph] = scene.plot_rect;
        let band = &scene.paths[1];
        assert_eq!(band.fill_opacity, 0.15);
        assert_eq!(band.segs.last(), Some(&Seg::Z));
        assert_eq!(band.segs.len(), 7);
        assert!(band
            .segs
            .iter()
            .any(|seg| matches!(seg, Seg::M([x,y]) | Seg::L([x,y])
            if (*x - px).abs() < 1e-8 && (*y - py - ph * 2.5 / 6.0).abs() < 1e-8)));
        assert!(band.segs.iter().any(|seg| matches!(seg, Seg::L([x,y])
            if (*x - px - pw).abs() < 1e-8 && (*y - py - ph * 3.5 / 6.0).abs() < 1e-8)));
        plot.series[0].points[2].y_high = None;
        assert!(!build_plot_scene(&plot)
            .paths
            .iter()
            .any(|p| p.fill_opacity == 0.15));
    }

    #[test]
    fn volcano_annotations_face_inward_without_overlapping_or_leaving_frame() {
        let hit = |x, label: &str| DataPlotPoint {
            label: Some(label.to_owned()),
            highlight: Some(true),
            ..pt(x, 10.0)
        };
        let mut plot = base_plot(
            DataPlotKind::Volcano,
            vec![series(
                "hits",
                vec![
                    hit(3.0, "LEFT"),
                    hit(7.0, "RIGHT"),
                    hit(7.0, "NEXT"),
                    hit(3.0, &"W".repeat(100)),
                ],
            )],
        );
        plot.x_range = Some([0.0, 10.0]);
        plot.y_range = Some([0.0, 10.0]);
        let scene = build_plot_scene(&plot);
        let [px, py, pw, ph] = scene.plot_rect;
        let labels: Vec<_> = scene
            .texts
            .iter()
            .filter(|t| t.bold && t.y_mm >= py)
            .collect();
        assert_eq!(labels.len(), 3);
        for t in &labels {
            let em = t.font_pt * MM_PER_PT;
            let width = text_width_em(&t.text, true) * em;
            let left = if t.text == "LEFT" {
                assert_eq!(t.align, TextAlign::Left);
                t.x_mm
            } else {
                assert_eq!(t.align, TextAlign::Right);
                t.x_mm - width
            };
            assert!(left >= px && left + width <= px + pw);
            assert!(t.y_mm - em >= py && t.y_mm + 0.3 * em <= py + ph);
        }
        assert!(labels[2].y_mm - labels[1].y_mm >= 1.3 * labels[1].font_pt * MM_PER_PT);
        assert!(scene
            .paths
            .iter()
            .any(|p| p.stroke.as_deref() == Some(LEADER_COLOR)));
    }

    #[test]
    fn renders_all_seven_plot_kinds_cleanly_without_nan_or_invalid_xml() {
        let cases: Vec<DataBoundPlotNode> = vec![
            // 1. Scatter with OLS trend line + highlighted annotation
            {
                let mut p = base_plot(
                    DataPlotKind::Scatter,
                    vec![
                        DataPlotSeries {
                            id: "ctrl".into(),
                            label: "Control".into(),
                            color: "#0072B2".into(),
                            shape: Some(DataPlotShape::Circle),
                            points: vec![
                                pt(1.0, 2.1),
                                pt(2.0, 3.9),
                                DataPlotPoint {
                                    x: 3.0,
                                    y: 6.2,
                                    label: Some("TP53".into()),
                                    highlight: Some(true),
                                    ..pt(3.0, 6.2)
                                },
                                pt(4.0, 8.0),
                            ],
                        },
                        DataPlotSeries {
                            id: "tx".into(),
                            label: "Treated".into(),
                            color: "#D55E00".into(),
                            shape: Some(DataPlotShape::Diamond),
                            points: vec![pt(1.0, 1.5), pt(2.0, 2.6), pt(3.0, 3.8), pt(4.0, 5.1)],
                        },
                    ],
                );
                p.show_trend = Some(true);
                p
            },
            // 2. Volcano with threshold reference lines + up/down hits + gene labels
            {
                let mut p = base_plot(
                    DataPlotKind::Volcano,
                    vec![
                        DataPlotSeries {
                            id: "ns".into(),
                            label: "NS".into(),
                            color: "#9E9E9E".into(),
                            shape: Some(DataPlotShape::Circle),
                            points: vec![pt(-0.3, 0.4), pt(0.2, 0.8), pt(0.5, 1.0)],
                        },
                        DataPlotSeries {
                            id: "up".into(),
                            label: "Up".into(),
                            color: "#D55E00".into(),
                            shape: Some(DataPlotShape::Circle),
                            points: vec![DataPlotPoint {
                                x: 2.4,
                                y: 5.8,
                                label: Some("CXCL10".into()),
                                highlight: Some(true),
                                ..pt(2.4, 5.8)
                            }],
                        },
                        DataPlotSeries {
                            id: "down".into(),
                            label: "Down".into(),
                            color: "#0072B2".into(),
                            shape: Some(DataPlotShape::Circle),
                            points: vec![DataPlotPoint {
                                x: -2.1,
                                y: 4.5,
                                label: Some("MYC".into()),
                                highlight: Some(true),
                                ..pt(-2.1, 4.5)
                            }],
                        },
                    ],
                );
                p.reference_lines = Some(vec![
                    DataPlotRefLine {
                        axis: "y".into(),
                        value: 1.301,
                        label: Some("FDR = 0.05".into()),
                        dashed: Some(true),
                        color: Some("#64748B".into()),
                    },
                    DataPlotRefLine {
                        axis: "x".into(),
                        value: -1.0,
                        label: None,
                        dashed: Some(true),
                        color: None,
                    },
                    DataPlotRefLine {
                        axis: "x".into(),
                        value: 1.0,
                        label: Some("|log2FC| = 1".into()),
                        dashed: Some(true),
                        color: None,
                    },
                ]);
                p
            },
            // 3. Dot plot with scaled point sizes
            base_plot(
                DataPlotKind::DotPlot,
                vec![DataPlotSeries {
                    id: "pathway".into(),
                    label: "Enrichment".into(),
                    color: "#0072B2".into(),
                    shape: None,
                    points: vec![
                        DataPlotPoint {
                            size: Some(12.0),
                            label: Some("IFN-g".into()),
                            ..pt(1.0, 2.5)
                        },
                        DataPlotPoint {
                            size: Some(48.0),
                            highlight: Some(true),
                            ..pt(2.0, 4.1)
                        },
                        DataPlotPoint {
                            size: Some(90.0),
                            ..pt(3.0, 5.9)
                        },
                    ],
                }],
            ),
            // 4. Violin + box plot with overlaid jittered individuals
            base_plot(
                DataPlotKind::ViolinBox,
                vec![
                    DataPlotSeries {
                        id: "veh".into(),
                        label: "Vehicle".into(),
                        color: "#0072B2".into(),
                        shape: Some(DataPlotShape::Circle),
                        points: vec![
                            pt(1.0, 10.2),
                            pt(1.0, 11.4),
                            pt(1.0, 12.0),
                            pt(1.0, 12.8),
                            pt(1.0, 14.1),
                        ],
                    },
                    DataPlotSeries {
                        id: "drug".into(),
                        label: "Drug".into(),
                        color: "#D55E00".into(),
                        shape: Some(DataPlotShape::Square),
                        points: vec![
                            pt(2.0, 16.5),
                            pt(2.0, 17.8),
                            pt(2.0, 18.2),
                            pt(2.0, 19.6),
                            pt(2.0, 21.0),
                        ],
                    },
                ],
            ),
            // 5. Kaplan-Meier step curves + shaded CI band + censoring tick
            base_plot(
                DataPlotKind::KaplanMeier,
                vec![
                    DataPlotSeries {
                        id: "arm_a".into(),
                        label: "Arm A".into(),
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
                                highlight: Some(true),
                                ..pt(6.0, 0.86)
                            },
                            DataPlotPoint {
                                y_low: Some(0.55),
                                y_high: Some(0.84),
                                ..pt(12.0, 0.72)
                            },
                        ],
                    },
                    DataPlotSeries {
                        id: "arm_b".into(),
                        label: "Arm B".into(),
                        color: "#D55E00".into(),
                        shape: None,
                        points: vec![
                            DataPlotPoint {
                                y_low: Some(1.0),
                                y_high: Some(1.0),
                                ..pt(0.0, 1.0)
                            },
                            DataPlotPoint {
                                y_low: Some(0.45),
                                y_high: Some(0.76),
                                ..pt(6.0, 0.61)
                            },
                            DataPlotPoint {
                                y_low: Some(0.24),
                                y_high: Some(0.56),
                                ..pt(12.0, 0.40)
                            },
                        ],
                    },
                ],
            ),
            // 6. Dose-response smooth curve + error bars + triangle markers
            base_plot(
                DataPlotKind::DoseResponse,
                vec![DataPlotSeries {
                    id: "ic50".into(),
                    label: "Compound X".into(),
                    color: "#0072B2".into(),
                    shape: Some(DataPlotShape::Triangle),
                    points: vec![
                        DataPlotPoint {
                            y_low: Some(95.0),
                            y_high: Some(103.0),
                            ..pt(-9.0, 99.0)
                        },
                        DataPlotPoint {
                            y_low: Some(82.0),
                            y_high: Some(92.0),
                            ..pt(-8.0, 87.0)
                        },
                        DataPlotPoint {
                            y_low: Some(44.0),
                            y_high: Some(56.0),
                            label: Some("IC50".into()),
                            highlight: Some(true),
                            ..pt(-7.0, 50.0)
                        },
                        DataPlotPoint {
                            y_low: Some(7.0),
                            y_high: Some(15.0),
                            ..pt(-6.0, 11.0)
                        },
                    ],
                }],
            ),
            // 7. Bar + individual points
            base_plot(
                DataPlotKind::BarPoints,
                vec![
                    DataPlotSeries {
                        id: "wt".into(),
                        label: "WT".into(),
                        color: "#0072B2".into(),
                        shape: Some(DataPlotShape::Circle),
                        points: vec![pt(1.0, 4.2), pt(1.0, 5.1), pt(1.0, 4.7), pt(1.0, 5.4)],
                    },
                    DataPlotSeries {
                        id: "ko".into(),
                        label: "KO".into(),
                        color: "#D55E00".into(),
                        shape: Some(DataPlotShape::Square),
                        points: vec![pt(2.0, 9.1), pt(2.0, 10.4), pt(2.0, 9.8), pt(2.0, 11.0)],
                    },
                ],
            ),
        ];

        for plot in cases {
            let doc = doc_with_plot(plot.clone());
            assert!(
                validate(&doc).is_ok(),
                "expected valid plot for {:?}",
                plot.plot_kind
            );

            let svg = render_data_plot_standalone_svg(&plot);
            assert!(svg.starts_with("<svg "));
            assert!(svg.ends_with("</svg>"));
            assert!(!svg.contains("NaN"), "NaN in SVG for {:?}", plot.plot_kind);
            assert!(!svg.contains("inf"), "inf in SVG for {:?}", plot.plot_kind);
            assert!(!svg.contains("Inf"), "Inf in SVG for {:?}", plot.plot_kind);

            // Determinism check: rendering twice yields byte-for-byte identical SVG.
            assert_eq!(svg, render_data_plot_standalone_svg(&plot));

            // Must parse cleanly through the strict figsmith-svg firewall!
            let checked = figsmith_svg::firewall::sanitize_and_validate(
                &svg,
                &figsmith_svg::firewall::FirewallConfig::default(),
            );
            assert!(
                checked.is_ok(),
                "SVG firewall rejected {:?}: {:?}",
                plot.plot_kind,
                checked.err()
            );

            // Kind-specific structural assertions:
            match plot.plot_kind {
                DataPlotKind::Volcano => {
                    assert!(svg.contains("stroke-dasharray="));
                    assert!(svg.contains("CXCL10"));
                    assert!(svg.contains("MYC"));
                }
                DataPlotKind::DoseResponse => {
                    assert!(svg.contains("C"), "expected cubic curve in dose_response");
                    assert!(svg.contains("IC50"));
                }
                DataPlotKind::KaplanMeier => {
                    assert!(svg.contains("fill-opacity=\"0.16\""), "expected CI band");
                }
                DataPlotKind::ViolinBox => {
                    assert!(svg.contains("fill-opacity=\"0.2\""), "expected KDE violin");
                    assert!(svg.contains("fill-opacity=\"0.42\""), "expected IQR box");
                }
                DataPlotKind::BarPoints => {
                    assert!(svg.contains("fill-opacity=\"0.28\""), "expected pale bar");
                }
                _ => {}
            }
        }
    }

    #[test]
    fn xml_escaping_neutralizes_special_characters_in_all_text_fields() {
        let mut plot = base_plot(
            DataPlotKind::Scatter,
            vec![DataPlotSeries {
                id: "s1".into(),
                label: "A < B & \"C\"".into(),
                color: "#0072B2".into(),
                shape: Some(DataPlotShape::Circle),
                points: vec![DataPlotPoint {
                    label: Some("<script>alert('x')</script>".into()),
                    highlight: Some(true),
                    ..pt(1.0, 2.0)
                }],
            }],
        );
        plot.title = Some("IL-6 & TNF-a < 0.05 \"sig\"".into());
        plot.x_label = Some("log2(A/B) > 1".into());
        plot.y_label = Some("-log10(p) & 'FDR'".into());
        plot.reference_lines = Some(vec![DataPlotRefLine {
            axis: "y".into(),
            value: 1.5,
            label: Some("p < 0.05 & q < 0.1".into()),
            dashed: Some(true),
            color: Some("#64748B".into()),
        }]);

        let svg = render_data_plot_standalone_svg(&plot);
        assert!(!svg.contains("<script>"));
        assert!(svg.contains("&lt;script&gt;alert(&apos;x&apos;)&lt;/script&gt;"));
        assert!(svg.contains("IL-6 &amp; TNF-a &lt; 0.05 &quot;sig&quot;"));
        assert!(svg.contains("A &lt; B &amp; &quot;C&quot;"));
        assert!(svg.contains("p &lt; 0.05 &amp; q &lt; 0.1"));
        assert!(figsmith_svg::firewall::sanitize_and_validate(
            &svg,
            &figsmith_svg::firewall::FirewallConfig::default()
        )
        .is_ok());
    }

    #[test]
    fn schema_validation_rejects_nan_invalid_bounds_bad_hex_and_oom_points() {
        let valid_series = vec![DataPlotSeries {
            id: "s1".into(),
            label: "Series 1".into(),
            color: "#0072B2".into(),
            shape: None,
            points: vec![pt(1.0, 2.0), pt(2.0, 3.0)],
        }];
        let base = base_plot(DataPlotKind::Scatter, valid_series);
        assert!(validate(&doc_with_plot(base.clone())).is_ok());

        // NaN x
        let mut nan_x = base.clone();
        nan_x.series[0].points[0].x = f64::NAN;
        assert!(validate(&doc_with_plot(nan_x)).is_err());

        // Inf yLow
        let mut inf_ylow = base.clone();
        inf_ylow.series[0].points[0].y_low = Some(f64::INFINITY);
        assert!(validate(&doc_with_plot(inf_ylow)).is_err());

        // Inverted yLow > yHigh
        let mut inv_err = base.clone();
        inv_err.series[0].points[0].y_low = Some(5.0);
        inv_err.series[0].points[0].y_high = Some(2.0);
        assert!(validate(&doc_with_plot(inv_err)).is_err());

        // Zero dot size is allowed (0% expressing cells); negative dot size must fail.
        let mut zero_size = base.clone();
        zero_size.series[0].points[0].size = Some(0.0);
        assert!(validate(&doc_with_plot(zero_size)).is_ok());
        let mut bad_size = base.clone();
        bad_size.series[0].points[0].size = Some(-1.0);
        assert!(validate(&doc_with_plot(bad_size)).is_err());

        // Non-positive plot width/height
        let mut bad_w = base.clone();
        bad_w.width_mm = 0.0;
        assert!(validate(&doc_with_plot(bad_w)).is_err());

        // Inverted xRange
        let mut bad_xr = base.clone();
        bad_xr.x_range = Some([10.0, 5.0]);
        assert!(validate(&doc_with_plot(bad_xr)).is_err());

        // Invalid hex color
        let mut bad_hex = base.clone();
        bad_hex.series[0].color = "not-a-color".into();
        assert!(validate(&doc_with_plot(bad_hex)).is_err());

        // Invalid reference line axis
        let mut bad_axis = base.clone();
        bad_axis.reference_lines = Some(vec![DataPlotRefLine {
            axis: "z".into(),
            value: 1.0,
            label: None,
            dashed: None,
            color: None,
        }]);
        assert!(validate(&doc_with_plot(bad_axis)).is_err());

        // OOM point cap: MAX_DATA_PLOT_POINTS + 1 must fail, exact cap must pass
        let mut oom = base.clone();
        oom.series[0].points = (0..=MAX_DATA_PLOT_POINTS)
            .map(|i| pt(i as f64, (i % 10) as f64))
            .collect();
        assert!(validate(&doc_with_plot(oom)).is_err());

        let mut at_cap = base.clone();
        at_cap.series[0].points = (0..MAX_DATA_PLOT_POINTS)
            .map(|i| pt(i as f64, (i % 10) as f64))
            .collect();
        assert!(validate(&doc_with_plot(at_cap)).is_ok());

        // Renderer itself must never emit NaN/Inf even if called directly on unvalidated data
        let mut unvalidated = base;
        unvalidated.width_mm = f64::NAN;
        unvalidated.series[0].points[0].x = f64::NAN;
        unvalidated.series[0].points[0].y = f64::INFINITY;
        let svg = render_data_plot_standalone_svg(&unvalidated);
        assert!(!svg.contains("NaN"));
        assert!(!svg.contains("Inf"));
    }

    #[test]
    fn canonical_json_round_trip_and_spatial_bounds_match_contract() {
        let plot = base_plot(
            DataPlotKind::Scatter,
            vec![DataPlotSeries {
                id: "s1".into(),
                label: "Group A".into(),
                color: "#0072B2".into(),
                shape: Some(DataPlotShape::Triangle),
                points: vec![pt(0.0, 1.0), pt(1.0, 2.5)],
            }],
        );
        let doc = doc_with_plot(plot);
        let val = serde_json::to_value(&doc).unwrap();
        let node_val = &val["nodes"]["plot_1"];
        assert_eq!(node_val["type"], "data_plot");
        assert_eq!(node_val["plotKind"], "scatter");
        assert_eq!(node_val["fontSizePt"], 7.5);
        assert!(node_val.get("showTrend").is_none());

        let bytes1 = to_canonical_bytes(&val).unwrap();
        let parsed_val = parse_strict(&bytes1).unwrap();
        let doc2: FigSmithDocV1 = serde_json::from_value(parsed_val).unwrap();
        assert_eq!(doc, doc2);
        let bytes2 = to_canonical_bytes(&serde_json::to_value(&doc2).unwrap()).unwrap();
        assert_eq!(bytes1, bytes2);

        let tree = SceneTree::build(&doc2).unwrap();
        let geom = SceneGeometry::build(&doc2, &tree, &HeuristicTextMetrics::default());
        let b = geom.bounds[&id("plot_1")];
        assert!((b.x - 8.0).abs() < 1e-6);
        assert!((b.y - 10.0).abs() < 1e-6);
        assert!((b.w - 72.0).abs() < 1e-6);
        assert!((b.h - 52.0).abs() < 1e-6);
        let ports = node_ports(&doc2, &geom, &id("plot_1"));
        assert_eq!(ports.len(), 4);
    }

    #[test]
    fn reviewer2_audits_data_plot_and_passes_100_of_100() {
        struct AllGlyphs;
        impl crate::auditor::GlyphCoverage for AllGlyphs {
            fn missing_glyphs(&self, _: &str, _: bool, _: bool) -> Vec<char> {
                vec![]
            }
        }
        let glyphs = AllGlyphs;
        let inputs = AuditInputs {
            glyphs: Some(&glyphs),
            ..AuditInputs::default()
        };

        let mut good_plot = base_plot(
            DataPlotKind::Volcano,
            vec![
                DataPlotSeries {
                    id: "ns".into(),
                    label: "NS".into(),
                    color: "#9E9E9E".into(),
                    shape: Some(DataPlotShape::Circle),
                    points: vec![pt(0.0, 0.5)],
                },
                DataPlotSeries {
                    id: "up".into(),
                    label: "Up".into(),
                    color: "#D55E00".into(),
                    shape: Some(DataPlotShape::Circle),
                    points: vec![pt(2.5, 4.0)],
                },
                DataPlotSeries {
                    id: "down".into(),
                    label: "Down".into(),
                    color: "#0072B2".into(),
                    shape: Some(DataPlotShape::Circle),
                    points: vec![pt(-2.5, 4.2)],
                },
            ],
        );
        good_plot.source_file = None;
        good_plot.source_sha256 = None;
        let good_doc = doc_with_plot(good_plot.clone());
        let report = audit(&good_doc, Target::svg(), &inputs).unwrap();
        assert_eq!(report.status, GateStatus::Pass, "report: {report:?}");
        assert_eq!(report.score, Some(100));
        assert!(report.errors.is_empty());
        assert!(report.warnings.is_empty());

        // FIG-001: small fontSizePt (< 5 pt on Nature) fails and auto-fixes cleanly
        let mut small_font = good_plot.clone();
        small_font.font_size_pt = Some(3.5);
        let small_doc = doc_with_plot(small_font);
        let r_font = audit(&small_doc, Target::svg(), &inputs).unwrap();
        assert!(r_font.codes(Rule::Fig001).contains(&"SMALL_TYPE"));
        let fix_id = r_font
            .errors
            .iter()
            .find(|f| f.rule == Rule::Fig001)
            .and_then(|f| f.fix.as_ref())
            .map(|fx| fx.id.clone())
            .expect("FontFloor fix offered");
        let mut sess = Session::open(small_doc).unwrap();
        let (_, r_fixed) = apply_fixes(&mut sess, &r_font, &[fix_id], &inputs).unwrap();
        assert_eq!(r_fixed.status, GateStatus::Pass);
        assert_eq!(r_fixed.score, Some(100));

        // FIG-004: Red + Green series fails CVD check
        let mut rg_plot = good_plot.clone();
        rg_plot.series[1].color = "#E01010".into();
        rg_plot.series[2].color = "#10C010".into();
        let r_rg = audit(&doc_with_plot(rg_plot), Target::svg(), &inputs).unwrap();
        assert!(r_rg.codes(Rule::Fig004).contains(&"RED_GREEN"));

        // FIG-004: Near-white series fails contrast check
        let mut low_c = good_plot.clone();
        low_c.series[1].color = "#FFFFF0".into();
        let r_lc = audit(&doc_with_plot(low_c), Target::svg(), &inputs).unwrap();
        assert!(r_lc.codes(Rule::Fig004).contains(&"LOW_CONTRAST"));

        // FIG-005 & FIG-006: Overflowing artboard margins fails
        let mut overflow = good_plot;
        overflow.origin_mm = [30.0, 10.0]; // 30 + 72 = 102 > 89 mm Nature1Col width
        let r_ov = audit(&doc_with_plot(overflow), Target::svg(), &inputs).unwrap();
        assert!(r_ov.codes(Rule::Fig005).contains(&"CLIP"));
        assert!(r_ov.codes(Rule::Fig006).contains(&"OUTSIDE"));
    }

    #[test]
    fn title_center_clamp_handles_1ulp_and_narrow_widths_without_panic() {
        // Reproducer discovered on elsevier-graphical-abstract: w = 30.731 gives
        // max_title_w/2 + 1.6 = 15.3655 > w - max_title_w/2 - 1.6 = 15.365499999999999 (1 ULP).
        for w in [30.731_f64, 10.0_f64] {
            let mut plot = base_plot(
                DataPlotKind::DoseResponse,
                vec![DataPlotSeries {
                    id: "s1".into(),
                    label: "Inhibitor".into(),
                    color: "#0072B2".into(),
                    shape: Some(DataPlotShape::Circle),
                    points: vec![pt(-2.0, 95.0), pt(0.0, 50.0), pt(2.0, 6.0)],
                }],
            );
            plot.width_mm = w;
            plot.height_mm = 28.0;
            plot.title = Some("Dose-Response".into());
            let scene = build_plot_scene(&plot);
            let title_text = scene
                .texts
                .iter()
                .find(|t| t.text == "Dose-Response")
                .expect("title must be rendered");
            assert!(
                title_text.x_mm.is_finite() && (title_text.x_mm - w / 2.0).abs() < 1e-6,
                "expected centered title for w={w}, got x_mm={}",
                title_text.x_mm
            );
            let svg = render_data_plot_standalone_svg(&plot);
            assert!(svg.contains("Dose-Response"));
            assert!(!svg.contains("NaN"));
        }
    }
}
