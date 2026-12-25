//! Flatten `figsmith-bio` SVG node groups into display-list primitives.

use figsmith_core::figsmith_bio::svg_emit::{Group, Node, PathCmd, PathData, Style, TextAnchor};
use figsmith_core::schema::{Baseline, TextAlign};
use figsmith_core::spatial::Affine;

use crate::display::{Ink, PathPrim, RunPrim, TextPrim, TextStyle};
use crate::geom::{self, Seg, P};

/// A primitive in the bio group's own coordinate system.
#[derive(Debug, Clone, PartialEq)]
pub enum Flat {
    Path(Affine, PathPrim),
    Text(Affine, TextPrim),
}

fn pt(p: kurbo::Point) -> P {
    [p.x, p.y]
}

pub fn path_data(d: &PathData) -> Vec<Seg> {
    let mut out = Vec::with_capacity(d.cmds.len());
    let mut cur: P = [0.0, 0.0];
    let mut start: P = [0.0, 0.0];
    for c in &d.cmds {
        match *c {
            PathCmd::M(p) => {
                cur = pt(p);
                start = cur;
                out.push(Seg::M(cur));
            }
            PathCmd::L(p) => {
                cur = pt(p);
                out.push(Seg::L(cur));
            }
            PathCmd::Q(q, p) => {
                let (q, p) = (pt(q), pt(p));
                let c1 = [cur[0] + 2.0 / 3.0 * (q[0] - cur[0]), cur[1] + 2.0 / 3.0 * (q[1] - cur[1])];
                let c2 = [p[0] + 2.0 / 3.0 * (q[0] - p[0]), p[1] + 2.0 / 3.0 * (q[1] - p[1])];
                out.push(Seg::C(c1, c2, p));
                cur = p;
            }
            PathCmd::C(a, b, p) => {
                cur = pt(p);
                out.push(Seg::C(pt(a), pt(b), cur));
            }
            PathCmd::Z => {
                cur = start;
                out.push(Seg::Z);
            }
        }
    }
    out
}

fn ink(c: &Option<String>, op: Option<f64>, base: f64, default: Option<&str>) -> Option<Ink> {
    let hex = match c.as_deref() {
        Some("none") => return None,
        Some(h) => h.to_owned(),
        None => default?.to_owned(),
    };
    let hex = normalize_hex(&hex)?;
    Some(Ink {
        hex,
        alpha: (base * op.unwrap_or(1.0)).clamp(0.0, 1.0),
    })
}

/// `#rgb`/`#rrggbb` (any case) → `#RRGGBB`; anything else (url(), var()) is dropped.
pub fn normalize_hex(s: &str) -> Option<String> {
    let h = s.trim().strip_prefix('#')?;
    let full = match h.len() {
        3 => h.chars().flat_map(|c| [c, c]).collect::<String>(),
        6 => h.to_owned(),
        _ => return None,
    };
    if !full.chars().all(|c| c.is_ascii_hexdigit()) {
        return None;
    }
    Some(format!("#{}", full.to_ascii_uppercase()))
}

fn prim(segs: Vec<Seg>, s: &Style) -> PathPrim {
    let base = s.opacity.unwrap_or(1.0);
    PathPrim {
        segs,
        // SVG default fill is black when unspecified.
        fill: ink(&s.fill, s.fill_opacity, base, Some("#000000")),
        rich: None,
        stroke: ink(&s.stroke, s.stroke_opacity, base, None),
        width: s.stroke_width.unwrap_or(1.0),
        dash: s.dash.clone(),
        evenodd: s.evenodd,
        round: s.linecap == Some("round") || s.linejoin == Some("round"),
        line_cap: None,
        line_join: None,
    }
}

fn group_affine(g: &Group) -> Affine {
    match g.transform {
        Some(t) => Affine::translate(t.tx, t.ty)
            .then_local(&Affine::rotate_deg(t.rotate_deg))
            .then_local(&Affine::scale(t.scale)),
        None => Affine::IDENTITY,
    }
}

/// Flatten a bio group (paint order preserved) with an outer transform.
pub fn flatten(g: &Group, outer: Affine, out: &mut Vec<Flat>) {
    let m = outer.then_local(&group_affine(g));
    for n in &g.children {
        match n {
            Node::Group(c) => flatten(c, m, out),
            Node::Path { d, style, .. } => out.push(Flat::Path(m, prim(path_data(d), style))),
            Node::Circle { cx, cy, r, style, .. } => {
                out.push(Flat::Path(m, prim(geom::ellipse(*cx, *cy, *r, *r), style)))
            }
            Node::Ellipse {
                cx, cy, rx, ry, style, ..
            } => out.push(Flat::Path(m, prim(geom::ellipse(*cx, *cy, *rx, *ry), style))),
            Node::Rect {
                x, y, w, h, rx, style, ..
            } => out.push(Flat::Path(m, prim(geom::rounded_rect(*x, *y, *w, *h, *rx), style))),
            Node::Line {
                x1, y1, x2, y2, style, ..
            } => {
                let mut p = prim(geom::line([*x1, *y1], [*x2, *y2]), style);
                p.fill = None;
                out.push(Flat::Path(m, p));
            }
            Node::Text(t) => {
                let y = if t.central { t.y + 0.35 * t.size } else { t.y };
                let tm = match t.rotate_deg {
                    Some(r) => m
                        .then_local(&Affine::translate(t.x, y))
                        .then_local(&Affine::rotate_deg(r)),
                    None => m.then_local(&Affine::translate(t.x, y)),
                };
                let fill = normalize_hex(&t.fill).unwrap_or_else(|| "#1A1A1A".into());
                out.push(Flat::Text(
                    tm,
                    TextPrim {
                        lines: vec![vec![RunPrim {
                            text: t.text.clone(),
                            bold: t.bold,
                            italic: false,
                            baseline: Baseline::Normal,
                            fill,
                        }]],
                        size: t.size,
                        align: match t.anchor {
                            TextAnchor::Start => TextAlign::Left,
                            TextAnchor::Middle => TextAlign::Center,
                            TextAnchor::End => TextAlign::Right,
                        },
                        at: [0.0, 0.0],
                        style: TextStyle::default(),
                    },
                ));
            }
        }
    }
}

/// Conservative world bounds of flattened primitives (stroke padded; text estimated).
pub fn bounds(flat: &[Flat]) -> Option<[f64; 4]> {
    let mut acc: Option<[f64; 4]> = None;
    let mut add = |b: [f64; 4]| {
        acc = Some(match acc {
            None => b,
            Some(a) => [a[0].min(b[0]), a[1].min(b[1]), a[2].max(b[2]), a[3].max(b[3])],
        });
    };
    for f in flat {
        match f {
            Flat::Path(m, p) => {
                if let Some(b) = geom::bbox(&geom::map(&p.segs, m)) {
                    let pad = if p.stroke.is_some() {
                        p.width * geom::affine_scale(m) / 2.0
                    } else {
                        0.0
                    };
                    add([b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad]);
                }
            }
            Flat::Text(m, t) => {
                let chars = t
                    .lines
                    .iter()
                    .map(|l| l.iter().map(|r| r.text.chars().count()).sum::<usize>())
                    .max()
                    .unwrap_or(0) as f64;
                let w = chars * 0.55 * t.size;
                let x0 = match t.align {
                    TextAlign::Left => 0.0,
                    TextAlign::Center => -w / 2.0,
                    TextAlign::Right => -w,
                };
                let pts = [
                    m.apply([x0, -0.905 * t.size]),
                    m.apply([x0 + w, 0.212 * t.size]),
                ];
                add([
                    pts[0][0].min(pts[1][0]),
                    pts[0][1].min(pts[1][1]),
                    pts[0][0].max(pts[1][0]),
                    pts[0][1].max(pts[1][1]),
                ]);
            }
        }
    }
    acc
}
