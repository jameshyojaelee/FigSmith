//! Resolved appearance shared by both SVG lowerings (WASM display list and CLI): gradient
//! vectors, pattern tiles, panel crop/clip geometry and zoom callouts.
//!
//! Conventions match the Web Studio (`apps/web/src/render/{displayList,exportFigure}.ts`):
//! * a linear gradient runs through the center of the local bounds and spans their projection
//!   onto the gradient direction; a radial radius is relative to the longer bounds side;
//! * pattern tiles are anchored to the page (they neither move nor rotate with the node) and
//!   scale with the node's mean magnification.

use std::fmt::Write as _;

use crate::outline::{ellipse, num, polyline, rounded_rect, Seg, P};
use crate::schema::{
    BoxMm, FillGradient, FillPattern, LinkedPanelNode, NormRect, PanelClipShape, PatternKind,
    Theme, ZoomSource, MM_PER_PT,
};
use crate::spatial::Affine;

/// Gradient stop with a resolved color.
#[derive(Debug, Clone, PartialEq)]
pub struct StopInk {
    pub offset: f64,
    pub hex: String,
    pub alpha: f64,
}

/// Non-flat fill in the node's local coordinates.
#[derive(Debug, Clone, PartialEq)]
pub enum RichFill {
    Linear {
        from: P,
        to: P,
        stops: Vec<StopInk>,
    },
    Radial {
        center: P,
        focal: P,
        r: f64,
        stops: Vec<StopInk>,
    },
    Pattern {
        kind: PatternKind,
        color: String,
        background: Option<String>,
        spacing: f64,
        stroke: f64,
    },
}

/// Resolve a node's rich fill; `fillPattern` wins over `fillGradient`, `None` means the flat
/// `fill` applies.
pub fn rich_fill(
    theme: &Theme,
    gradient: Option<&FillGradient>,
    pattern: Option<&FillPattern>,
    b: &BoxMm,
) -> Option<RichFill> {
    let hex = |p| theme.resolve(p).as_str().to_owned();
    if let Some(p) = pattern {
        return Some(RichFill::Pattern {
            kind: p.kind,
            color: hex(&p.color),
            background: p.background.as_ref().and_then(|x| x.as_ref()).map(hex),
            spacing: p.spacing_mm,
            stroke: p.stroke_pt.unwrap_or(0.5) * MM_PER_PT,
        });
    }
    let g = gradient?;
    let stops = g
        .stops()
        .iter()
        .map(|s| StopInk {
            offset: s.offset,
            hex: hex(&s.color),
            alpha: s.opacity.unwrap_or(1.0),
        })
        .collect();
    Some(match g {
        FillGradient::Linear { angle_deg, .. } => {
            let (dy, dx) = angle_deg.to_radians().sin_cos();
            let c = b.center();
            let half = (dx.abs() * b.w + dy.abs() * b.h) / 2.0;
            RichFill::Linear {
                from: [c[0] - dx * half, c[1] - dy * half],
                to: [c[0] + dx * half, c[1] + dy * half],
                stops,
            }
        }
        FillGradient::Radial {
            cx, cy, fx, fy, r, ..
        } => {
            let (cx, cy) = (cx.unwrap_or(0.5), cy.unwrap_or(0.5));
            let at = |x: f64, y: f64| [b.x + x * b.w, b.y + y * b.h];
            RichFill::Radial {
                center: at(cx, cy),
                focal: at(fx.unwrap_or(cx), fy.unwrap_or(cy)),
                r: r.unwrap_or(0.5) * b.w.max(b.h).max(1e-4),
                stops,
            }
        }
    })
}

fn stops_svg(out: &mut String, stops: &[StopInk]) {
    for s in stops {
        let _ = write!(
            out,
            "<stop offset=\"{}\" stop-color=\"{}\"",
            num(s.offset),
            s.hex
        );
        if s.alpha < 1.0 {
            let _ = write!(out, " stop-opacity=\"{}\"", num(s.alpha));
        }
        out.push_str("/>");
    }
}

impl RichFill {
    /// `<defs>` content for this paint, referenced as `url(#id)` from inside the element that
    /// carries the local→page transform `m`.
    pub fn def_svg(&self, id: &str, m: &Affine) -> String {
        let mut o = String::new();
        match self {
            RichFill::Linear { from, to, stops } => {
                let _ = write!(
                    o,
                    "<linearGradient id=\"{id}\" gradientUnits=\"userSpaceOnUse\" x1=\"{}\" y1=\"{}\" x2=\"{}\" y2=\"{}\">",
                    num(from[0]), num(from[1]), num(to[0]), num(to[1])
                );
                stops_svg(&mut o, stops);
                o.push_str("</linearGradient>");
            }
            RichFill::Radial {
                center,
                focal,
                r,
                stops,
            } => {
                let _ = write!(
                    o,
                    "<radialGradient id=\"{id}\" gradientUnits=\"userSpaceOnUse\" cx=\"{}\" cy=\"{}\" r=\"{}\" fx=\"{}\" fy=\"{}\">",
                    num(center[0]), num(center[1]), num(r.max(1e-4)), num(focal[0]), num(focal[1])
                );
                stops_svg(&mut o, stops);
                o.push_str("</radialGradient>");
            }
            RichFill::Pattern {
                kind,
                color,
                background,
                spacing,
                stroke,
            } => {
                // Undo the node transform so the tile grid stays page-anchored and upright.
                let (k, inv) = match m.inverse() {
                    Some(inv) => (m.mean_scale(), inv),
                    None => (1.0, Affine::IDENTITY),
                };
                let s = (spacing * k).max(0.25);
                let sw = stroke * k;
                let _ = write!(
                    o,
                    "<pattern id=\"{id}\" patternUnits=\"userSpaceOnUse\" width=\"{0}\" height=\"{0}\" patternTransform=\"{1}\">",
                    num(s), svg_matrix(&inv)
                );
                if let Some(bg) = background {
                    let _ = write!(o, "<rect width=\"{0}\" height=\"{0}\" fill=\"{bg}\"/>", num(s));
                }
                let mut stroke_path = |d: String| {
                    let _ = write!(
                        o,
                        "<path d=\"{d}\" fill=\"none\" stroke=\"{color}\" stroke-width=\"{}\"/>",
                        num(sw)
                    );
                };
                let (q, h) = (s * 0.25, s * 0.5);
                // Diagonals carry two corner stubs so strokes join across tile edges.
                if matches!(kind, PatternKind::Hatch45 | PatternKind::Crosshatch) {
                    stroke_path(format!(
                        "M0 {s}L{s} 0M{mq} {q}L{q} {mq}M{e} {f}L{f} {e}",
                        s = num(s), q = num(q), mq = num(-q), e = num(s - q), f = num(s + q)
                    ));
                }
                if matches!(kind, PatternKind::Hatch135 | PatternKind::Crosshatch) {
                    stroke_path(format!(
                        "M0 0L{s} {s}M{e} {mq}L{f} {q}M{mq} {e}L{q} {f}",
                        s = num(s), q = num(q), mq = num(-q), e = num(s - q), f = num(s + q)
                    ));
                }
                match kind {
                    PatternKind::Horizontal => stroke_path(format!("M0 {0}L{1} {0}", num(h), num(s))),
                    PatternKind::Vertical => stroke_path(format!("M{0} 0L{0} {1}", num(h), num(s))),
                    PatternKind::Dots => {
                        let _ = write!(
                            o,
                            "<circle cx=\"{0}\" cy=\"{0}\" r=\"{1}\" fill=\"{color}\"/>",
                            num(h), num((sw * 0.75).max(s * 0.14))
                        );
                    }
                    _ => {}
                }
                o.push_str("</pattern>");
            }
        }
        o
    }

    /// Single-color approximation for consumers without paint servers (the §5 `Frame`).
    pub fn flat_hex(&self) -> String {
        match self {
            RichFill::Linear { stops, .. } | RichFill::Radial { stops, .. } => stops
                .get(stops.len() / 2)
                .map(|s| s.hex.clone())
                .unwrap_or_else(|| "#000000".into()),
            RichFill::Pattern {
                color, background, ..
            } => background.as_ref().unwrap_or(color).clone(),
        }
    }
}

/// `matrix(...)` with six fractional digits.
pub fn svg_matrix(m: &Affine) -> String {
    let f = |v: f64| {
        let s = format!("{:.6}", if v.is_finite() { v } else { 0.0 });
        let s = s.trim_end_matches('0').trim_end_matches('.');
        if s == "-0" { "0".to_owned() } else { s.to_owned() }
    };
    format!(
        "matrix({} {} {} {} {} {})",
        f(m.a), f(m.b), f(m.c), f(m.d), f(m.e), f(m.f)
    )
}

/// Where the whole (uncropped) artwork goes so that `crop` exactly fills the box `(0,0,w,h)`.
pub fn crop_placement(crop: Option<&NormRect>, w: f64, h: f64) -> BoxMm {
    match crop {
        None => BoxMm {
            x: 0.0,
            y: 0.0,
            w,
            h,
        },
        Some(c) => {
            let (fw, fh) = (w / c.w, h / c.h);
            BoxMm {
                x: -c.x * fw,
                y: -c.y * fh,
                w: fw,
                h: fh,
            }
        }
    }
}

/// Visible outline of a linked panel in local mm (`circle` is centered, diameter = short side).
pub fn panel_outline(n: &LinkedPanelNode) -> Vec<Seg> {
    let (w, h) = (n.width_mm, n.height_mm);
    match n.clip_shape {
        Some(PanelClipShape::Circle) => {
            let r = w.min(h) / 2.0;
            ellipse(w / 2.0, h / 2.0, r, r)
        }
        Some(PanelClipShape::RoundedRect) => {
            rounded_rect(0.0, 0.0, w, h, n.clip_radius_mm.unwrap_or(0.0))
        }
        Some(PanelClipShape::Rect) | None => rounded_rect(0.0, 0.0, w, h, 0.0),
    }
}

/// Clip required to paint a linked panel; `None` keeps V1 output untouched.
pub fn panel_clip(n: &LinkedPanelNode) -> Option<Vec<Seg>> {
    (n.crop_rect.is_some() || n.clip_shape.is_some()).then(|| panel_outline(n))
}

/// Zoom loupe geometry in page mm.
#[derive(Debug, Clone, PartialEq)]
pub struct ZoomMarks {
    /// Region of interest on the source panel.
    pub source_box: Vec<Seg>,
    /// Zero or two connector lines from the source box to the inset's facing corners.
    pub callouts: Vec<[P; 2]>,
    /// Inset border.
    pub border: Vec<Seg>,
}

/// Marks linking `inset` (local→page `m`) to its source panel (`src`, `src_m`).
pub fn zoom_marks(
    zoom: &ZoomSource,
    src: &LinkedPanelNode,
    src_m: &Affine,
    inset: &LinkedPanelNode,
    m: &Affine,
) -> ZoomMarks {
    let r = zoom.rect_norm;
    let quad = |m: &Affine, b: BoxMm| {
        [
            m.apply([b.x, b.y]),
            m.apply([b.max_x(), b.y]),
            m.apply([b.max_x(), b.max_y()]),
            m.apply([b.x, b.max_y()]),
        ]
    };
    let s = quad(
        src_m,
        BoxMm {
            x: r.x * src.width_mm,
            y: r.y * src.height_mm,
            w: r.w * src.width_mm,
            h: r.h * src.height_mm,
        },
    );
    let d = quad(
        m,
        BoxMm {
            x: 0.0,
            y: 0.0,
            w: inset.width_mm,
            h: inset.height_mm,
        },
    );
    let mid = |q: &[P; 4]| [(q[0][0] + q[2][0]) / 2.0, (q[0][1] + q[2][1]) / 2.0];
    let (sc, dc) = (mid(&s), mid(&d));
    let (dx, dy) = (dc[0] - sc[0], dc[1] - sc[1]);
    // Corner indices: 0 top-left, 1 top-right, 2 bottom-right, 3 bottom-left.
    let pairs = if dx >= dy.abs() {
        [(1, 0), (2, 3)]
    } else if -dx >= dy.abs() {
        [(0, 1), (3, 2)]
    } else if dy >= 0.0 {
        [(3, 0), (2, 1)]
    } else {
        [(0, 3), (1, 2)]
    };
    ZoomMarks {
        source_box: polyline(&s, true),
        callouts: if zoom.show_callout_lines.unwrap_or(true) {
            pairs.iter().map(|(a, b)| [s[*a], d[*b]]).collect()
        } else {
            Vec::new()
        },
        border: crate::outline::map(&panel_outline(inset), m),
    }
}

/// Convert a `kurbo::BezPath` into FigSmith's absolute cubic `Seg` list (promoting quadratics
/// to exact cubics without polygonization).
pub fn bezpath_to_segs(path: &kurbo::BezPath) -> Vec<Seg> {
    let mut out = Vec::new();
    let mut cur = [0.0, 0.0];
    let mut start = [0.0, 0.0];
    for el in path.elements() {
        match *el {
            kurbo::PathEl::MoveTo(p) => {
                cur = [p.x, p.y];
                start = cur;
                out.push(Seg::M(cur));
            }
            kurbo::PathEl::LineTo(p) => {
                cur = [p.x, p.y];
                out.push(Seg::L(cur));
            }
            kurbo::PathEl::QuadTo(q, p) => {
                let c1 = [
                    cur[0] + (2.0 / 3.0) * (q.x - cur[0]),
                    cur[1] + (2.0 / 3.0) * (q.y - cur[1]),
                ];
                let c2 = [
                    p.x + (2.0 / 3.0) * (q.x - p.x),
                    p.y + (2.0 / 3.0) * (q.y - p.y),
                ];
                cur = [p.x, p.y];
                out.push(Seg::C(c1, c2, cur));
            }
            kurbo::PathEl::CurveTo(p1, p2, p3) => {
                cur = [p3.x, p3.y];
                out.push(Seg::C([p1.x, p1.y], [p2.x, p2.y], cur));
            }
            kurbo::PathEl::ClosePath => {
                cur = start;
                out.push(Seg::Z);
            }
        }
    }
    out
}

/// Convert FigSmith's `Seg` list into a `kurbo::BezPath`.
pub fn segs_to_bezpath(segs: &[Seg]) -> kurbo::BezPath {
    let mut bp = kurbo::BezPath::new();
    for s in segs {
        match *s {
            Seg::M([x, y]) => bp.move_to((x, y)),
            Seg::L([x, y]) => bp.line_to((x, y)),
            Seg::C([x1, y1], [x2, y2], [x3, y3]) => bp.curve_to((x1, y1), (x2, y2), (x3, y3)),
            Seg::Z => bp.close_path(),
        }
    }
    bp
}

/// Emit pure-vector, filter-free V4 editorial shaders for a node (`(under_svg, over_svg)`).
///
/// Never emits `<filter>`, `<feGaussianBlur>`, or `<feDropShadow>`.
pub fn editorial_shader_svg(
    shader: Option<&str>,
    shadow: bool,
    bounds: BoxMm,
    radius_mm: f64,
    clip_id: &str,
) -> (Option<String>, Option<String>) {
    let under = if shadow || shader == Some("ambient_contact") {
        let elev = (bounds.w.min(bounds.h) * 0.06).clamp(0.45, 1.8);
        Some(crate::editorial_shaders::ambient_contact_shadow(bounds, radius_mm, elev).to_svg())
    } else {
        None
    };
    let over = match shader {
        Some("rim_bevel") => Some(
            crate::editorial_shaders::directional_rim_bevel(bounds, radius_mm, 135.0)
                .to_svg(clip_id),
        ),
        Some("stipple") => {
            let min_dist = (bounds.w.min(bounds.h) * 0.08).clamp(0.45, 2.0);
            let mut field =
                crate::editorial_shaders::bridson_blue_noise_stipple(bounds, min_dist, 0x05EE_D571);
            field.modulate_by_light(135.0, 0.08, 0.28);
            Some(field.to_svg("#2E3540", 0.22))
        }
        _ => None,
    };
    (under, over)
}
