//! SBGN-style pathway connectors, experimental timelines, calibrated scale
//! bars, and parametric labware.
//!
//! Connector heads follow dossier 03 section 4.3.3: activation stealth head
//! (length 7, half-width 3.2), inhibition T-bar (width 9, 1.8 stroke, 2 px
//! clearance), catalysis hollow circle (r 3.6), PTM pill badge at `t = 0.5`
//! offset along the normal, dashed `4 3` indirect shafts with open chevrons,
//! dual-shaft reversible harpoons (gap 2.8), cleavage scissors, and
//! translocation double-ticks where the route crosses a membrane spine.

use kurbo::{CubicBez, ParamCurve, Point, Vec2};
use serde::{Deserialize, Serialize};

use crate::color::{BioTheme, Colormap, Rgb};
use crate::nucleic::nice_step;
use crate::spine::{Spine, KAPPA_CIRCLE};
use crate::svg_emit::{fmt_num, Group, Node, PathData, Style, TextNode, Transform};
use crate::{AnchorPort, BioGeometryError, BioPrimitive, BioPrimitiveKind, BioResult};

/// Post-translational modification badge.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PtmKind {
    Phospho,
    Acetyl,
    Ubiquitin,
    Methyl,
    Sumo,
}

impl PtmKind {
    pub fn label(self) -> &'static str {
        match self {
            PtmKind::Phospho => "P",
            PtmKind::Acetyl => "Ac",
            PtmKind::Ubiquitin => "Ub",
            PtmKind::Methyl => "Me",
            PtmKind::Sumo => "SUMO",
        }
    }
}

/// Biological semantics of a connector.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ArrowKind {
    Activation,
    Inhibition,
    Catalysis,
    Modification(PtmKind),
    Cleavage,
    Translocation,
    Indirect,
    Reversible,
    TranscriptionalActivation,
}

impl ArrowKind {
    pub fn token(self) -> &'static str {
        match self {
            ArrowKind::Activation => "activation",
            ArrowKind::Inhibition => "inhibition",
            ArrowKind::Catalysis => "catalysis",
            ArrowKind::Modification(_) => "modification",
            ArrowKind::Cleavage => "cleavage",
            ArrowKind::Translocation => "translocation",
            ArrowKind::Indirect => "indirect",
            ArrowKind::Reversible => "reversible",
            ArrowKind::TranscriptionalActivation => "transcription",
        }
    }
}

/// Route style.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Routing {
    /// Cubic whose end tangents follow the port normals.
    Cubic,
    /// Orthogonal elbow route with rounded corners of radius `r`.
    Orthogonal { corner_radius: f64 },
}

/// Connector between two anchor ports.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ConnectorSpec {
    pub from: AnchorPort,
    pub to: AnchorPort,
    pub kind: ArrowKind,
    pub routing: Routing,
    /// Override shaft width (defaults per SBGN table).
    pub stroke_width: Option<f64>,
    /// Route arc lengths at which to draw translocation double-ticks
    /// (see [`membrane_crossings`]).
    pub crossing_s: Vec<f64>,
}

impl ConnectorSpec {
    pub fn new(from: AnchorPort, to: AnchorPort, kind: ArrowKind) -> ConnectorSpec {
        let routing = if kind == ArrowKind::TranscriptionalActivation {
            Routing::Orthogonal { corner_radius: 4.0 }
        } else {
            Routing::Cubic
        };
        ConnectorSpec {
            from,
            to,
            kind,
            routing,
            stroke_width: None,
            crossing_s: Vec::new(),
        }
    }
}

/// Index of the closest port within `radius` of `p` (magnetic attachment).
pub fn magnetic_snap(p: Point, ports: &[AnchorPort], radius: f64) -> Option<usize> {
    let mut best: Option<(usize, f64)> = None;
    for (i, port) in ports.iter().enumerate() {
        let d = (Point::new(port.x, port.y) - p).hypot();
        if d <= radius && best.is_none_or(|(_, bd)| d < bd) {
            best = Some((i, d));
        }
    }
    best.map(|(i, _)| i)
}

fn line_cubic(a: Point, b: Point) -> CubicBez {
    CubicBez::new(a, a.lerp(b, 1.0 / 3.0), a.lerp(b, 2.0 / 3.0), b)
}

fn port_pt(p: &AnchorPort) -> Point {
    Point::new(p.x, p.y)
}

fn port_n(p: &AnchorPort) -> Vec2 {
    Vec2::new(p.nx, p.ny)
}

/// Compute the routed centerline as an arc-length parameterized spine.
pub fn route(spec: &ConnectorSpec) -> BioResult<Spine> {
    let p0 = port_pt(&spec.from);
    let p1 = port_pt(&spec.to);
    for v in [
        p0.x,
        p0.y,
        p1.x,
        p1.y,
        spec.from.nx,
        spec.from.ny,
        spec.to.nx,
        spec.to.ny,
    ] {
        if !v.is_finite() {
            return Err(BioGeometryError::NonFinite("connector port".into()));
        }
    }
    let dist = (p1 - p0).hypot();
    if dist < 1e-6 {
        return Err(BioGeometryError::DegenerateSpine(
            "connector endpoints coincide".into(),
        ));
    }
    let (n0, n1) = (port_n(&spec.from), port_n(&spec.to));
    match spec.routing {
        Routing::Cubic => {
            let k = (0.4 * dist).clamp(12.0, 160.0);
            Spine::open(vec![CubicBez::new(p0, p0 + n0 * k, p1 + n1 * k, p1)])
        }
        Routing::Orthogonal { corner_radius } => {
            let stub = 10.0f64.min(dist / 3.0);
            let a = p0 + n0 * stub;
            let b = p1 + n1 * stub;
            let mut pts = vec![p0, a];
            if n0.x.abs() >= n0.y.abs() {
                let mx = 0.5 * (a.x + b.x);
                pts.push(Point::new(mx, a.y));
                pts.push(Point::new(mx, b.y));
            } else {
                let my = 0.5 * (a.y + b.y);
                pts.push(Point::new(a.x, my));
                pts.push(Point::new(b.x, my));
            }
            pts.push(b);
            pts.push(p1);
            // drop duplicates and collinear interior points
            let mut clean: Vec<Point> = Vec::new();
            for p in pts {
                if clean
                    .last()
                    .is_some_and(|q: &Point| (*q - p).hypot() < 1e-6)
                {
                    continue;
                }
                if clean.len() >= 2 {
                    let a = clean[clean.len() - 2];
                    let b = clean[clean.len() - 1];
                    if (b - a).cross(p - b).abs() < 1e-9 && (b - a).dot(p - b) > 0.0 {
                        clean.pop();
                    }
                }
                clean.push(p);
            }
            let r = if corner_radius.is_finite() {
                corner_radius.max(0.0)
            } else {
                0.0
            };
            let mut segs = Vec::new();
            let mut cur = clean[0];
            for i in 1..clean.len() {
                let v = clean[i];
                if i + 1 < clean.len() && r > 0.0 {
                    let u = clean[i - 1];
                    let w = clean[i + 1];
                    let (lu, lw) = ((u - v).hypot(), (w - v).hypot());
                    let re = r.min(lu / 2.0).min(lw / 2.0);
                    let s = v + (u - v) / lu * re;
                    let e = v + (w - v) / lw * re;
                    if (s - cur).hypot() > 1e-9 {
                        segs.push(line_cubic(cur, s));
                    }
                    segs.push(CubicBez::new(
                        s,
                        s + (v - s) * KAPPA_CIRCLE,
                        e + (v - e) * KAPPA_CIRCLE,
                        e,
                    ));
                    cur = e;
                } else {
                    if (v - cur).hypot() > 1e-9 {
                        segs.push(line_cubic(cur, v));
                    }
                    cur = v;
                }
            }
            Spine::open(segs)
        }
    }
}

/// Path data for the route between arc lengths `[s0, s1]` (exact cubic subsegments).
fn sub_path(sp: &Spine, s0: f64, s1: f64) -> PathData {
    let (sa, ta) = sp.param_at(s0);
    let (sb, tb) = sp.param_at(s1);
    let segs = sp.segments();
    let mut d = PathData::new();
    d.move_to(segs[sa].eval(ta));
    for (i, seg) in segs.iter().enumerate().take(sb + 1).skip(sa) {
        let t0 = if i == sa { ta } else { 0.0 };
        let t1 = if i == sb { tb } else { 1.0 };
        if t1 - t0 < 1e-12 {
            continue;
        }
        let c = seg.subsegment(t0..t1);
        d.cubic_to(c.p1, c.p2, c.p3);
    }
    d
}

/// Route arc lengths where the connector crosses a membrane spine.
pub fn membrane_crossings(route: &Spine, membrane: &Spine) -> Vec<f64> {
    let n = 128;
    let ra: Vec<Point> = (0..=n)
        .map(|i| route.point_at(route.length() * i as f64 / n as f64))
        .collect();
    let m = ((membrane.length() / 2.0).ceil() as usize).clamp(64, 4096);
    let mb: Vec<Point> = (0..=m)
        .map(|i| membrane.point_at(membrane.length() * i as f64 / m as f64))
        .collect();
    let mut out = Vec::new();
    for i in 0..n {
        let (a, b) = (ra[i], ra[i + 1]);
        for j in 0..m {
            let (c, d) = (mb[j], mb[j + 1]);
            let r = b - a;
            let s = d - c;
            let den = r.cross(s);
            if den.abs() < 1e-12 {
                continue;
            }
            let t = (c - a).cross(s) / den;
            let u = (c - a).cross(r) / den;
            if (0.0..1.0).contains(&t) && (0.0..=1.0).contains(&u) {
                let sv = route.length() * (i as f64 + t) / n as f64;
                out.push(sv);
            }
        }
    }
    // One route segment can intersect several folds in reverse membrane order.
    out.sort_by(f64::total_cmp);
    out.dedup_by(|a, b| (*a - *b).abs() < 1e-8);
    out
}

fn stealth(tip: Point, dir: Vec2, len: f64, hw: f64) -> PathData {
    let perp = Vec2::new(-dir.y, dir.x);
    PathData::polyline(
        &[
            tip,
            tip - dir * len + perp * hw,
            tip - dir * (0.72 * len),
            tip - dir * len - perp * hw,
        ],
        true,
    )
}

/// Evaluate a connector into SVG.
pub fn build_connector(spec: &ConnectorSpec, theme: &BioTheme) -> BioResult<Group> {
    let sp = route(spec)?;
    let len = sp.length();
    let ink = theme.ink();
    let end = sp.frame_at(len);
    let dir = end.tangent;
    let perp = Vec2::new(-dir.y, dir.x);
    let tip = end.pos;
    let width = spec.stroke_width.unwrap_or(match spec.kind {
        ArrowKind::Catalysis | ArrowKind::Modification(_) => 1.5,
        _ => 1.6,
    });
    if !(width.is_finite() && width > 0.0) {
        return Err(BioGeometryError::InvalidParameter(
            "stroke_width must be > 0".into(),
        ));
    }
    let mut g = Group::new(&format!("bio-connector-{}", spec.kind.token()));
    g.attr("data-bio-kind", "sbgn-connector");
    g.attr("data-bio-from", spec.from.id.clone());
    g.attr("data-bio-to", spec.to.id.clone());
    let shaft_style = Style::stroke(&ink, width).round();
    let trim = |t: f64| (len - t).max(0.0);

    match spec.kind {
        ArrowKind::Activation
        | ArrowKind::Modification(_)
        | ArrowKind::Translocation
        | ArrowKind::Cleavage
        | ArrowKind::TranscriptionalActivation => {
            g.push(Node::path(
                sub_path(&sp, 0.0, trim(7.0 * 0.75)),
                shaft_style,
                "bio-connector-shaft",
            ));
            g.push(Node::path(
                stealth(tip, dir, 7.0, 3.2),
                Style::fill(&ink),
                "bio-connector-head-stealth",
            ));
        }
        ArrowKind::Inhibition => {
            let bar = tip - dir * 2.0;
            g.push(Node::path(
                sub_path(&sp, 0.0, trim(2.0)),
                shaft_style,
                "bio-connector-shaft",
            ));
            g.push(Node::line(
                bar + perp * 4.5,
                bar - perp * 4.5,
                Style::stroke(&ink, 1.8),
                "bio-connector-head-tbar",
            ));
        }
        ArrowKind::Catalysis => {
            g.push(Node::path(
                sub_path(&sp, 0.0, trim(7.2)),
                shaft_style,
                "bio-connector-shaft",
            ));
            g.push(Node::circle(
                tip - dir * 3.6,
                3.6,
                Style::fill_stroke(&theme.canvas_hex(), &ink, 1.5),
                "bio-connector-head-catalysis",
            ));
        }
        ArrowKind::Indirect => {
            g.push(Node::path(
                sub_path(&sp, 0.0, trim(0.5)),
                shaft_style.with_dash(&[4.0, 3.0]),
                "bio-connector-shaft-dashed",
            ));
            let chev = PathData::polyline(
                &[
                    tip - dir * 6.0 + perp * 3.2,
                    tip,
                    tip - dir * 6.0 - perp * 3.2,
                ],
                false,
            );
            g.push(Node::path(
                chev,
                Style::stroke(&ink, width).round(),
                "bio-connector-head-chevron",
            ));
        }
        ArrowKind::Reversible => {
            let n = 48;
            let off = 1.4;
            // In SVG's y-down space the left normal points screen-down for
            // left-to-right travel, so the forward shaft sits at -normal (top)
            // and the reverse shaft at +normal, giving the standard "⇌".
            for (sgn, tok) in [
                (-1.0, "bio-connector-shaft-forward"),
                (1.0, "bio-connector-shaft-reverse"),
            ] {
                let pts: Vec<Point> = (0..=n)
                    .map(|i| {
                        let f = sp.frame_at(len * i as f64 / n as f64);
                        f.pos + f.normal * (sgn * off)
                    })
                    .collect();
                g.push(Node::path(
                    PathData::catmull_rom(&pts, false),
                    Style::stroke(&ink, 1.2).round(),
                    tok,
                ));
            }
            let st = sp.frame_at(0.0);
            let fwd_tip = tip - end.normal * off;
            let rev_tip = st.pos + st.normal * off;
            g.push(Node::line(
                fwd_tip,
                fwd_tip - dir * 6.0 - end.normal * 3.0,
                Style::stroke(&ink, 1.2).round(),
                "bio-connector-head-harpoon",
            ));
            g.push(Node::line(
                rev_tip,
                rev_tip + st.tangent * 6.0 + st.normal * 3.0,
                Style::stroke(&ink, 1.2).round(),
                "bio-connector-head-harpoon",
            ));
        }
    }

    let mid = sp.frame_at(0.5 * len);
    match spec.kind {
        ArrowKind::Modification(ptm) => {
            // a modification *process* adds the group: "+P", "+Ub", ...
            let label = format!("+{}", ptm.label());
            let c = mid.pos + mid.normal * 9.0;
            let w = 6.0 + 4.2 * label.chars().count() as f64;
            let mut badge = Group::new("bio-connector-ptm-badge");
            badge.attr("data-bio-ptm", ptm.label());
            badge.push(Node::rect(
                c.x - w / 2.0,
                c.y - 4.5,
                w,
                9.0,
                4.5,
                Style::fill_stroke(&theme.highlight.to_hex(), &ink, 1.0),
                "bio-connector-ptm-pill",
            ));
            badge.text(
                TextNode::new(
                    c.x,
                    c.y,
                    label,
                    6.5,
                    &theme.text_hex(),
                    "bio-connector-ptm-label",
                )
                .bold(),
            );
            g.push_group(badge);
        }
        ArrowKind::Cleavage => {
            let ang = mid.angle().to_degrees();
            let mut sc = Group::new("bio-connector-scissors")
                .with_transform(Transform::translate_rotate(mid.pos.x, mid.pos.y, ang));
            let st = Style::stroke(&ink, 1.1).round();
            sc.push(Node::line(
                Point::new(-1.0, -3.2),
                Point::new(5.5, 2.6),
                st.clone(),
                "bio-connector-scissors-blade",
            ));
            sc.push(Node::line(
                Point::new(-1.0, 3.2),
                Point::new(5.5, -2.6),
                st.clone(),
                "bio-connector-scissors-blade",
            ));
            sc.push(Node::circle(
                Point::new(-2.8, -4.0),
                1.8,
                Style::fill_stroke(&theme.canvas_hex(), &ink, 1.0),
                "bio-connector-scissors-handle",
            ));
            sc.push(Node::circle(
                Point::new(-2.8, 4.0),
                1.8,
                Style::fill_stroke(&theme.canvas_hex(), &ink, 1.0),
                "bio-connector-scissors-handle",
            ));
            g.push_group(sc);
        }
        ArrowKind::Translocation => {
            for &s in &spec.crossing_s {
                let f = sp.frame_at(s);
                for k in [-1.25, 1.25] {
                    let c = f.pos + f.tangent * k;
                    g.push(Node::line(
                        c + f.normal * 3.5,
                        c - f.normal * 3.5,
                        Style::stroke(&ink, 1.0),
                        "bio-connector-crossing-tick",
                    ));
                }
            }
        }
        _ => {}
    }
    g.validate()?;
    Ok(g)
}

impl BioPrimitive for ConnectorSpec {
    fn kind(&self) -> BioPrimitiveKind {
        BioPrimitiveKind::SbgnConnector
    }
    fn evaluate(&self, theme: &BioTheme) -> BioResult<Group> {
        build_connector(self, theme)
    }
    fn anchor_ports(&self) -> BioResult<Vec<AnchorPort>> {
        let sp = route(self)?;
        let f = sp.frame_at(0.5 * sp.length());
        Ok(vec![AnchorPort::new(
            "modifier", f.pos.x, f.pos.y, f.normal.x, f.normal.y,
        )])
    }
}

// ---------------------------------------------------------------------------
// Timelines
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TimeUnit {
    Hours,
    Days,
    Weeks,
}

impl TimeUnit {
    pub fn label(self, t: f64) -> String {
        match self {
            TimeUnit::Hours => format!("{} h", fmt_num(t)),
            TimeUnit::Days => format!("Day {}", fmt_num(t)),
            TimeUnit::Weeks => format!("Wk {}", fmt_num(t)),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EventKind {
    Dose,
    Sample,
    Milestone,
    Readout,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TimelineEvent {
    pub t: f64,
    pub label: String,
    pub kind: EventKind,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TimelinePhase {
    pub t0: f64,
    pub t1: f64,
    pub label: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TimelineSpec {
    pub x: f64,
    pub y: f64,
    pub length_px: f64,
    pub t_start: f64,
    pub t_end: f64,
    pub unit: TimeUnit,
    /// Major tick spacing (time units); `None` = 1-2-5 step with ~6 ticks.
    pub major_every: Option<f64>,
    /// Minor tick spacing; `None` = no minor ticks.
    pub minor_every: Option<f64>,
    pub events: Vec<TimelineEvent>,
    pub phases: Vec<TimelinePhase>,
}

/// Built timeline: SVG plus milestone ports (`event-<i>`).
#[derive(Debug, Clone)]
pub struct Timeline {
    pub group: Group,
    pub ports: Vec<AnchorPort>,
    /// Major tick times.
    pub major_ticks: Vec<f64>,
}

/// Lay out an experimental timeline (axis, ticks, dosing/sampling markers, phase bars).
pub fn build_timeline(spec: &TimelineSpec, theme: &BioTheme) -> BioResult<Timeline> {
    let span = spec.t_end - spec.t_start;
    for v in [spec.x, spec.y, spec.length_px, spec.t_start, spec.t_end] {
        if !v.is_finite() {
            return Err(BioGeometryError::NonFinite("timeline spec".into()));
        }
    }
    if span <= 0.0 || spec.length_px <= 0.0 {
        return Err(BioGeometryError::InvalidParameter(
            "timeline needs t_end > t_start and length_px > 0".into(),
        ));
    }
    let xt = |t: f64| spec.x + (t - spec.t_start) / span * spec.length_px;
    let y = spec.y;
    let ink = theme.ink();
    let txt = theme.text_hex();
    let mut g = Group::new("bio-timeline");
    g.attr("data-bio-kind", "timeline");
    let x_end = spec.x + spec.length_px;
    g.push(Node::line(
        Point::new(spec.x, y),
        Point::new(x_end + 4.0, y),
        Style::stroke(&ink, 1.6),
        "bio-timeline-axis",
    ));
    g.push(Node::path(
        stealth(Point::new(x_end + 10.0, y), Vec2::new(1.0, 0.0), 7.0, 3.2),
        Style::fill(&ink),
        "bio-timeline-axis-head",
    ));

    let tick_series = |step: f64| -> Vec<f64> {
        let mut v = Vec::new();
        if !(step.is_finite() && step > 0.0) {
            return v;
        }
        let mut k = (spec.t_start / step).ceil() as i64;
        while (k as f64) * step <= spec.t_end + 1e-9 * step && v.len() < 10_000 {
            v.push(k as f64 * step);
            k += 1;
        }
        v
    };
    if let Some(minor) = spec.minor_every {
        for t in tick_series(minor) {
            g.push(Node::line(
                Point::new(xt(t), y),
                Point::new(xt(t), y + 3.0),
                Style::stroke(&ink, 0.8),
                "bio-timeline-minor-tick",
            ));
        }
    }
    let major = spec.major_every.unwrap_or_else(|| nice_step(span / 6.0));
    let majors = tick_series(major);
    for &t in &majors {
        g.push(Node::line(
            Point::new(xt(t), y),
            Point::new(xt(t), y + 6.0),
            Style::stroke(&ink, 1.2),
            "bio-timeline-major-tick",
        ));
        g.text(TextNode::new(
            xt(t),
            y + 13.0,
            spec.unit.label(t),
            7.0,
            &txt,
            "bio-timeline-tick-label",
        ));
    }

    for (i, ph) in spec.phases.iter().enumerate() {
        if !(ph.t0.is_finite() && ph.t1.is_finite()) || ph.t1 < ph.t0 {
            return Err(BioGeometryError::InvalidParameter(format!(
                "phase '{}' has an invalid range",
                ph.label
            )));
        }
        let (x0, x1) = (xt(ph.t0.max(spec.t_start)), xt(ph.t1.min(spec.t_end)));
        let col = Colormap::NaturePastel.category(i).to_hex();
        let by = y + 20.0;
        g.push(Node::rect(
            x0,
            by,
            (x1 - x0).max(0.5),
            7.0,
            2.0,
            Style::fill(&col).with_fill_opacity(0.85),
            "bio-timeline-phase",
        ));
        g.text(TextNode::new(
            0.5 * (x0 + x1),
            by + 14.0,
            ph.label.clone(),
            7.0,
            &txt,
            "bio-timeline-phase-label",
        ));
    }

    let mut ports = Vec::new();
    for (i, ev) in spec.events.iter().enumerate() {
        if !ev.t.is_finite() {
            return Err(BioGeometryError::NonFinite("timeline event".into()));
        }
        let x = xt(ev.t);
        let top = match ev.kind {
            EventKind::Dose => {
                // downward dosing arrow (injection)
                let tip = Point::new(x, y - 2.0);
                g.push(Node::line(
                    Point::new(x, y - 16.0),
                    Point::new(x, y - 7.0),
                    Style::stroke(&theme.accent(), 1.6),
                    "bio-timeline-dose-shaft",
                ));
                g.push(Node::path(
                    stealth(tip, Vec2::new(0.0, 1.0), 6.0, 3.0),
                    Style::fill(&theme.accent()),
                    "bio-timeline-dose",
                ));
                y - 16.0
            }
            EventKind::Sample => {
                g.push(Node::circle(
                    Point::new(x, y),
                    3.2,
                    Style::fill_stroke(&theme.secondary(), &ink, 1.0),
                    "bio-timeline-sample",
                ));
                y - 3.2
            }
            EventKind::Milestone => {
                let d = PathData::polyline(
                    &[
                        Point::new(x, y - 5.0),
                        Point::new(x + 5.0, y),
                        Point::new(x, y + 5.0),
                        Point::new(x - 5.0, y),
                    ],
                    true,
                );
                g.push(Node::path(
                    d,
                    Style::fill_stroke(&theme.highlight.to_hex(), &ink, 1.0),
                    "bio-timeline-milestone",
                ));
                y - 5.0
            }
            EventKind::Readout => {
                g.push(Node::rect(
                    x - 3.5,
                    y - 3.5,
                    7.0,
                    7.0,
                    1.0,
                    Style::fill_stroke(&theme.primary(), &ink, 1.0),
                    "bio-timeline-readout",
                ));
                y - 3.5
            }
        };
        g.text(TextNode::new(
            x,
            top - 6.0,
            ev.label.clone(),
            7.0,
            &txt,
            "bio-timeline-event-label",
        ));
        ports.push(AnchorPort::new(format!("event-{i}"), x, top, 0.0, -1.0));
    }
    g.validate()?;
    Ok(Timeline {
        group: g,
        ports,
        major_ticks: majors,
    })
}

// ---------------------------------------------------------------------------
// Calibrated scale bars
// ---------------------------------------------------------------------------

/// Scale bar parameters. `um_per_px` is the physical pixel size from a
/// Pixelogy OME handoff (micrometres per image pixel at the panel's scale).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ScaleBarSpec {
    pub um_per_px: f64,
    /// Longest acceptable bar (px); the chosen bar is the largest 1-2-5 length that fits.
    pub max_length_px: f64,
    /// Left end of the bar.
    pub x: f64,
    pub y: f64,
    pub thickness_px: f64,
    /// Label font size in px (7 pt at 96 dpi = 9.333 px).
    pub font_px: f64,
    pub dark_background: bool,
}

impl Default for ScaleBarSpec {
    fn default() -> Self {
        ScaleBarSpec {
            um_per_px: 1.0,
            max_length_px: 120.0,
            x: 0.0,
            y: 0.0,
            thickness_px: 3.0,
            font_px: 7.0 * 96.0 / 72.0,
            dark_background: true,
        }
    }
}

/// Chosen calibrated bar.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ScaleBar {
    pub length_um: f64,
    pub length_px: f64,
    pub label: String,
    /// Pixelogy `ScaleBarSpec.physicalLength` in `unit`.
    pub physical_length: f64,
    pub unit: ScaleBarUnit,
}

/// Mirrors Pixelogy's `ScaleBarUnit` (`nm` / `um` / `mm`, label suffix `µ` = U+00B5).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ScaleBarUnit {
    Nm,
    Um,
    Mm,
}

impl ScaleBarUnit {
    pub fn display_suffix(self) -> &'static str {
        match self {
            ScaleBarUnit::Nm => "nm",
            ScaleBarUnit::Um => "\u{00B5}m",
            ScaleBarUnit::Mm => "mm",
        }
    }
    /// Unit Pixelogy-style labels use for a length in micrometres.
    pub fn for_um(um: f64) -> ScaleBarUnit {
        if um < 1.0 {
            ScaleBarUnit::Nm
        } else if um >= 1000.0 {
            ScaleBarUnit::Mm
        } else {
            ScaleBarUnit::Um
        }
    }
}

/// Human label for a physical length in micrometres (nm below 1 um, mm from 1000 um).
pub fn format_length_um(um: f64) -> String {
    if um < 1.0 {
        format!("{} nm", fmt_num(um * 1000.0))
    } else if um >= 1000.0 {
        format!("{} mm", fmt_num(um / 1000.0))
    } else {
        format!("{} \u{00B5}m", fmt_num(um))
    }
}

/// Largest `{1, 2, 5} x 10^k` micrometre length whose bar fits in `max_length_px`.
pub fn choose_scale_bar(um_per_px: f64, max_length_px: f64) -> BioResult<ScaleBar> {
    if !(um_per_px.is_finite()
        && um_per_px > 0.0
        && max_length_px.is_finite()
        && max_length_px > 0.0)
    {
        return Err(BioGeometryError::InvalidParameter(
            "um_per_px and max_length_px must be > 0".into(),
        ));
    }
    let max_um = um_per_px * max_length_px;
    let e = max_um.log10().floor();
    let mut best = None;
    for k in [e - 1.0, e] {
        for m in [1.0, 2.0, 5.0] {
            let cand = m * 10f64.powf(k);
            // snap away float noise (e.g. 0.30000000000000004)
            let cand = (cand * 1e9).round() / 1e9;
            if cand <= max_um * (1.0 + 1e-12) {
                best = Some(cand);
            }
        }
    }
    let um =
        best.ok_or_else(|| BioGeometryError::InvalidParameter("no scale bar length fits".into()))?;
    let unit = ScaleBarUnit::for_um(um);
    let physical_length = match unit {
        ScaleBarUnit::Nm => um * 1000.0,
        ScaleBarUnit::Um => um,
        ScaleBarUnit::Mm => um / 1000.0,
    };
    Ok(ScaleBar {
        length_um: um,
        length_px: um / um_per_px,
        label: format_length_um(um),
        physical_length,
        unit,
    })
}

/// Render a calibrated scale bar with high-contrast label.
pub fn build_scale_bar(spec: &ScaleBarSpec, theme: &BioTheme) -> BioResult<(ScaleBar, Group)> {
    let bar = choose_scale_bar(spec.um_per_px, spec.max_length_px)?;
    let _ = theme;
    let (fg, halo) = if spec.dark_background {
        ("#FFFFFF", "#000000")
    } else {
        ("#000000", "#FFFFFF")
    };
    let mut g = Group::new("bio-scale-bar");
    g.attr("data-bio-kind", "scale-bar");
    g.attr("data-bio-length-um", fmt_num(bar.length_um));
    let mut st = Style::fill(fg);
    st.stroke = Some(halo.to_string());
    st.stroke_width = Some(0.5);
    g.push(Node::rect(
        spec.x,
        spec.y,
        bar.length_px,
        spec.thickness_px,
        0.0,
        st,
        "bio-scale-bar-rect",
    ));
    g.text(
        TextNode::new(
            spec.x + bar.length_px / 2.0,
            spec.y - 3.0,
            bar.label.clone(),
            spec.font_px,
            fg,
            "bio-scale-bar-label",
        )
        .bold()
        .baseline(),
    );
    g.validate()?;
    Ok((bar, g))
}

// ---------------------------------------------------------------------------
// Labware
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LabwareKind {
    /// 1.5 mL microcentrifuge tube with snap cap.
    Microcentrifuge,
    Conical15,
    Conical50,
    Erlenmeyer,
    PipetteTip,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct LabwareSpec {
    pub kind: LabwareKind,
    /// Top-center of the vessel body.
    pub x: f64,
    pub y: f64,
    pub scale: f64,
    /// Liquid fill as a fraction of usable height `[0, 1]`.
    pub fill: f64,
    pub liquid: Option<Rgb>,
    /// Pellet size `[0, 1]` (tubes only).
    pub pellet: f64,
    pub cap_open: bool,
    pub graduations: bool,
}

impl LabwareSpec {
    pub fn new(kind: LabwareKind, fill: f64) -> LabwareSpec {
        LabwareSpec {
            kind,
            x: 0.0,
            y: 0.0,
            scale: 1.0,
            fill,
            liquid: None,
            pellet: 0.0,
            cap_open: false,
            graduations: true,
        }
    }
}

/// Inner half-width profile `(y, half_width)`, top to bottom, unit scale.
fn profile(kind: LabwareKind) -> Vec<(f64, f64)> {
    match kind {
        LabwareKind::Microcentrifuge => vec![(0.0, 12.0), (50.0, 11.0), (74.0, 4.0), (80.0, 2.0)],
        LabwareKind::Conical15 => vec![(0.0, 8.5), (125.0, 8.2), (146.0, 2.2), (150.0, 1.2)],
        LabwareKind::Conical50 => vec![(0.0, 15.0), (125.0, 14.6), (146.0, 4.0), (150.0, 2.5)],
        LabwareKind::Erlenmeyer => vec![(0.0, 8.0), (30.0, 8.0), (104.0, 40.0), (110.0, 38.0)],
        LabwareKind::PipetteTip => vec![(0.0, 7.0), (8.0, 6.0), (88.0, 1.0), (90.0, 0.7)],
    }
}

fn hw_at(prof: &[(f64, f64)], y: f64) -> f64 {
    for w in prof.windows(2) {
        let ((y0, h0), (y1, h1)) = (w[0], w[1]);
        if y >= y0 && y <= y1 {
            let f = if y1 - y0 > 1e-12 {
                (y - y0) / (y1 - y0)
            } else {
                0.0
            };
            return h0 + f * (h1 - h0);
        }
    }
    prof.last().map(|p| p.1).unwrap_or(0.0)
}

/// Draw a labware vessel with liquid fill level and meniscus.
pub fn build_labware(spec: &LabwareSpec, theme: &BioTheme) -> BioResult<Group> {
    for v in [spec.x, spec.y, spec.scale, spec.fill, spec.pellet] {
        if !v.is_finite() {
            return Err(BioGeometryError::NonFinite("labware spec".into()));
        }
    }
    if spec.scale <= 0.0 {
        return Err(BioGeometryError::InvalidParameter(
            "labware scale must be > 0".into(),
        ));
    }
    let prof = profile(spec.kind);
    let height = prof.last().unwrap().0;
    let ink = theme.ink();
    let tok = match spec.kind {
        LabwareKind::Microcentrifuge => "bio-labware-microtube",
        LabwareKind::Conical15 => "bio-labware-conical-15",
        LabwareKind::Conical50 => "bio-labware-conical-50",
        LabwareKind::Erlenmeyer => "bio-labware-erlenmeyer",
        LabwareKind::PipetteTip => "bio-labware-pipette-tip",
    };
    let mut g = Group::new(tok).with_transform(Transform {
        tx: spec.x,
        ty: spec.y,
        rotate_deg: 0.0,
        scale: spec.scale,
    });
    g.attr("data-bio-kind", "labware");
    g.attr("data-bio-fill", fmt_num(spec.fill.clamp(0.0, 1.0)));

    // liquid (under the glass outline)
    let fill = spec.fill.clamp(0.0, 1.0);
    let usable_top = 0.06 * height;
    if fill > 1e-6 {
        let yf = height - fill * (height - usable_top);
        let hwf = hw_at(&prof, yf);
        let mut pts = vec![Point::new(-hwf, yf)];
        for &(y, hw) in prof.iter().filter(|p| p.0 > yf) {
            pts.push(Point::new(-hw, y));
        }
        for &(y, hw) in prof.iter().rev().filter(|p| p.0 > yf) {
            pts.push(Point::new(hw, y));
        }
        pts.push(Point::new(hwf, yf));
        let mut d = PathData::polyline(&pts, false);
        // concave meniscus: center sits lower than the wall contact
        d.quad_to(
            Point::new(0.0, yf + 0.22 * hwf.min(10.0)),
            Point::new(-hwf, yf),
        );
        d.close();
        let liquid = spec.liquid.unwrap_or(theme.fill_secondary);
        g.push(Node::path(
            d,
            Style::fill(&liquid.to_hex()).with_fill_opacity(0.55),
            "bio-labware-liquid",
        ));
    }
    if spec.pellet > 1e-6
        && matches!(
            spec.kind,
            LabwareKind::Microcentrifuge | LabwareKind::Conical15 | LabwareKind::Conical50
        )
    {
        let ph = spec.pellet.clamp(0.0, 1.0) * 0.12 * height;
        let yb = height - ph;
        let hb = hw_at(&prof, yb);
        let mut d = PathData::new();
        d.move_to(Point::new(-hb, yb))
            .quad_to(Point::new(0.0, yb - 0.6 * ph), Point::new(hb, yb));
        // Follow all intermediate taper breakpoints along both walls so the pellet
        // never protrudes outside Conical15 / Conical50 / Microcentrifuge walls.
        for &(y, hw) in prof.iter().filter(|p| p.0 > yb) {
            d.line_to(Point::new(hw, y));
        }
        for &(y, hw) in prof.iter().rev().filter(|p| p.0 > yb) {
            d.line_to(Point::new(-hw, y));
        }
        d.close();
        g.push(Node::path(
            d,
            Style::fill(&theme.accent()).with_fill_opacity(0.9),
            "bio-labware-pellet",
        ));
    }

    // glass outline
    let mut pts: Vec<Point> = prof.iter().map(|&(y, hw)| Point::new(-hw, y)).collect();
    pts.extend(prof.iter().rev().map(|&(y, hw)| Point::new(hw, y)));
    g.push(Node::path(
        PathData::polyline(&pts, false),
        Style::stroke(&ink, 1.2).round(),
        "bio-labware-outline",
    ));
    g.push(Node::line(
        Point::new(-prof[0].1, 0.0),
        Point::new(prof[0].1, 0.0),
        Style::stroke(&ink, 1.2),
        "bio-labware-rim",
    ));

    if spec.graduations {
        for k in 1..=4 {
            let y = height - k as f64 * 0.18 * (height - usable_top);
            let hw = hw_at(&prof, y);
            g.push(Node::line(
                Point::new(-hw, y),
                Point::new(-hw + 4.0, y),
                Style::stroke(&ink, 0.6),
                "bio-labware-graduation",
            ));
        }
    }

    // caps
    match spec.kind {
        LabwareKind::Microcentrifuge => {
            let w = 2.0 * prof[0].1 + 4.0;
            let cap = Node::rect(
                -w / 2.0,
                -6.0,
                w,
                6.0,
                1.5,
                Style::fill_stroke(&theme.canvas_hex(), &ink, 1.2),
                "bio-labware-cap",
            );
            if spec.cap_open {
                // hinged at the left rim, swung up and out
                let mut lid = Group::new("bio-labware-cap-open")
                    .with_transform(Transform::translate_rotate(-w / 2.0, 0.0, -115.0));
                lid.push(Node::rect(
                    0.0,
                    -6.0,
                    w,
                    6.0,
                    1.5,
                    Style::fill_stroke(&theme.canvas_hex(), &ink, 1.2),
                    "bio-labware-cap",
                ));
                g.push_group(lid);
            } else {
                g.push(cap);
            }
        }
        LabwareKind::Conical15 | LabwareKind::Conical50 => {
            let w = 2.0 * prof[0].1 + 5.0;
            let (yy, h) = if spec.cap_open {
                (-26.0, 12.0)
            } else {
                (-12.0, 12.0)
            };
            g.push(Node::rect(
                -w / 2.0,
                yy,
                w,
                h,
                1.5,
                Style::fill_stroke(&theme.primary(), &ink, 1.2),
                "bio-labware-cap",
            ));
            for k in 1..4 {
                let x = -w / 2.0 + w * k as f64 / 4.0;
                g.push(Node::line(
                    Point::new(x, yy + 2.0),
                    Point::new(x, yy + h - 2.0),
                    Style::stroke(&ink, 0.6),
                    "bio-labware-cap-ridge",
                ));
            }
        }
        LabwareKind::Erlenmeyer => {
            g.push(Node::rect(
                -10.0,
                -3.0,
                20.0,
                3.0,
                1.0,
                Style::fill_stroke(&theme.canvas_hex(), &ink, 1.2),
                "bio-labware-lip",
            ));
        }
        LabwareKind::PipetteTip => {}
    }
    g.validate()?;
    Ok(g)
}

/// Local y of the liquid surface for a fill fraction (fill maps linearly onto usable height).
pub fn liquid_surface_y(kind: LabwareKind, fill: f64) -> f64 {
    let prof = profile(kind);
    let h = prof.last().unwrap().0;
    h - fill.clamp(0.0, 1.0) * (h - 0.06 * h)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn scale_bar_rounds_to_clean_ticks() {
        let b = choose_scale_bar(0.325, 200.0).unwrap(); // 65 um max
        assert_eq!(b.length_um, 50.0);
        assert!((b.length_px - 50.0 / 0.325).abs() < 1e-9);
        assert_eq!(b.label, "50 \u{00B5}m");
        assert_eq!(choose_scale_bar(10.0, 150.0).unwrap().label, "1 mm");
        assert_eq!(choose_scale_bar(0.002, 100.0).unwrap().label, "200 nm");
        assert!(choose_scale_bar(0.0, 10.0).is_err());
    }

    #[test]
    fn orthogonal_route_has_axis_aligned_legs() {
        let spec = ConnectorSpec {
            from: AnchorPort::new("a", 0.0, 0.0, 1.0, 0.0),
            to: AnchorPort::new("b", 100.0, 60.0, -1.0, 0.0),
            kind: ArrowKind::Activation,
            routing: Routing::Orthogonal { corner_radius: 6.0 },
            stroke_width: None,
            crossing_s: vec![],
        };
        let sp = route(&spec).unwrap();
        // ends exactly on the ports, leaving/entering horizontally
        assert!((sp.point_at(0.0) - Point::new(0.0, 0.0)).hypot() < 1e-9);
        assert!((sp.point_at(sp.length()) - Point::new(100.0, 60.0)).hypot() < 1e-6);
        assert!(sp.frame_at(0.0).tangent.x > 0.999);
        assert!(sp.frame_at(sp.length()).tangent.x > 0.999);
    }
}
