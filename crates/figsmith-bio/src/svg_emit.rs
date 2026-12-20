//! Deterministic, Illustrator-ready SVG emission.
//!
//! Invariants enforced here (and asserted by tests):
//! * every numeric attribute is finite (NaN/Inf rejects the whole document);
//! * numbers use fixed 3-decimal precision with trailing zeros trimmed and
//!   `-0` normalized to `0`, so identical inputs give byte-identical output;
//! * no `vector-effect="non-scaling-stroke"` (strokes scale like Illustrator);
//! * every semantic element carries a `data-bio-token` attribute;
//! * attribute order is fixed and no hash-map iteration touches output.

use std::fmt::Write as _;

use kurbo::{BezPath, PathEl, Point};

use crate::{BioGeometryError, BioResult};

/// Font stack for all generated labels (Ruling R-04: Arimo first).
pub const FONT_STACK: &str = "Arimo, Helvetica, Arial, sans-serif";

/// Format a number deterministically (3 decimals, trimmed, `-0` -> `0`).
pub fn fmt_num(v: f64) -> String {
    let r = (v * 1000.0).round() / 1000.0;
    if r == 0.0 {
        return "0".to_string();
    }
    let mut s = format!("{r:.3}");
    while s.ends_with('0') {
        s.pop();
    }
    if s.ends_with('.') {
        s.pop();
    }
    s
}

fn check(v: f64, ctx: &str) -> BioResult<()> {
    if v.is_finite() {
        Ok(())
    } else {
        Err(BioGeometryError::NonFinite(ctx.to_string()))
    }
}

/// Escape text for XML content and attribute values.
pub fn xml_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for ch in s.chars() {
        match ch {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&apos;"),
            c if (c as u32) < 0x20 && c != '\n' && c != '\t' => {}
            c => out.push(c),
        }
    }
    out
}

/// One SVG path command in absolute coordinates.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum PathCmd {
    M(Point),
    L(Point),
    Q(Point, Point),
    C(Point, Point, Point),
    Z,
}

/// Absolute-coordinate path data builder.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct PathData {
    pub cmds: Vec<PathCmd>,
}

impl PathData {
    pub fn new() -> Self {
        PathData { cmds: Vec::new() }
    }
    pub fn move_to(&mut self, p: Point) -> &mut Self {
        self.cmds.push(PathCmd::M(p));
        self
    }
    pub fn line_to(&mut self, p: Point) -> &mut Self {
        self.cmds.push(PathCmd::L(p));
        self
    }
    pub fn quad_to(&mut self, c: Point, p: Point) -> &mut Self {
        self.cmds.push(PathCmd::Q(c, p));
        self
    }
    pub fn cubic_to(&mut self, c1: Point, c2: Point, p: Point) -> &mut Self {
        self.cmds.push(PathCmd::C(c1, c2, p));
        self
    }
    pub fn close(&mut self) -> &mut Self {
        self.cmds.push(PathCmd::Z);
        self
    }
    pub fn is_empty(&self) -> bool {
        self.cmds.is_empty()
    }
    /// Append another path's commands.
    pub fn extend(&mut self, other: &PathData) {
        self.cmds.extend_from_slice(&other.cmds);
    }

    /// Straight polyline through `pts`.
    pub fn polyline(pts: &[Point], closed: bool) -> PathData {
        let mut d = PathData::new();
        for (i, p) in pts.iter().enumerate() {
            if i == 0 {
                d.move_to(*p);
            } else {
                d.line_to(*p);
            }
        }
        if closed && !pts.is_empty() {
            d.close();
        }
        d
    }

    /// Smooth C1 path through `pts` using centripetal-free uniform Catmull-Rom
    /// converted to cubic Beziers (tension 1/6). Closed paths wrap seamlessly.
    pub fn catmull_rom(pts: &[Point], closed: bool) -> PathData {
        let n = pts.len();
        let mut d = PathData::new();
        if n == 0 {
            return d;
        }
        d.move_to(pts[0]);
        if n == 1 {
            return d;
        }
        if n == 2 {
            d.line_to(pts[1]);
            if closed {
                d.close();
            }
            return d;
        }
        let get = |i: isize| -> Point {
            if closed {
                pts[i.rem_euclid(n as isize) as usize]
            } else {
                pts[i.clamp(0, n as isize - 1) as usize]
            }
        };
        let segs = if closed { n } else { n - 1 };
        for i in 0..segs as isize {
            let p0 = get(i - 1);
            let p1 = get(i);
            let p2 = get(i + 1);
            let p3 = get(i + 2);
            let c1 = p1 + (p2 - p0) / 6.0;
            let c2 = p2 - (p3 - p1) / 6.0;
            d.cubic_to(c1, c2, p2);
        }
        if closed {
            d.close();
        }
        d
    }

    /// Convert a kurbo path (arcs are not produced by kurbo `PathEl`).
    pub fn from_bez(path: &BezPath) -> PathData {
        let mut d = PathData::new();
        for el in path.elements() {
            match *el {
                PathEl::MoveTo(p) => {
                    d.move_to(p);
                }
                PathEl::LineTo(p) => {
                    d.line_to(p);
                }
                PathEl::QuadTo(c, p) => {
                    d.quad_to(c, p);
                }
                PathEl::CurveTo(c1, c2, p) => {
                    d.cubic_to(c1, c2, p);
                }
                PathEl::ClosePath => {
                    d.close();
                }
            }
        }
        d
    }

    /// All control/end points (for bounds and finiteness checks).
    pub fn points(&self) -> Vec<Point> {
        let mut v = Vec::new();
        for c in &self.cmds {
            match *c {
                PathCmd::M(p) | PathCmd::L(p) => v.push(p),
                PathCmd::Q(a, p) => {
                    v.push(a);
                    v.push(p);
                }
                PathCmd::C(a, b, p) => {
                    v.push(a);
                    v.push(b);
                    v.push(p);
                }
                PathCmd::Z => {}
            }
        }
        v
    }

    fn write(&self, out: &mut String) {
        let pt = |out: &mut String, p: Point| {
            out.push_str(&fmt_num(p.x));
            out.push(' ');
            out.push_str(&fmt_num(p.y));
        };
        for (i, c) in self.cmds.iter().enumerate() {
            if i > 0 {
                out.push(' ');
            }
            match *c {
                PathCmd::M(p) => {
                    out.push('M');
                    pt(out, p);
                }
                PathCmd::L(p) => {
                    out.push('L');
                    pt(out, p);
                }
                PathCmd::Q(a, p) => {
                    out.push('Q');
                    pt(out, a);
                    out.push(' ');
                    pt(out, p);
                }
                PathCmd::C(a, b, p) => {
                    out.push('C');
                    pt(out, a);
                    out.push(' ');
                    pt(out, b);
                    out.push(' ');
                    pt(out, p);
                }
                PathCmd::Z => out.push('Z'),
            }
        }
    }

    /// Serialized `d` attribute value.
    pub fn to_svg_d(&self) -> String {
        let mut s = String::new();
        self.write(&mut s);
        s
    }
}

/// Presentation attributes (emitted as attributes, never CSS, for Illustrator).
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Style {
    pub fill: Option<String>,
    pub fill_opacity: Option<f64>,
    pub stroke: Option<String>,
    pub stroke_width: Option<f64>,
    pub stroke_opacity: Option<f64>,
    pub opacity: Option<f64>,
    pub dash: Option<Vec<f64>>,
    pub linecap: Option<&'static str>,
    pub linejoin: Option<&'static str>,
    pub evenodd: bool,
}

impl Style {
    pub fn fill(c: &str) -> Style {
        Style {
            fill: Some(c.to_string()),
            ..Default::default()
        }
    }
    pub fn stroke(c: &str, w: f64) -> Style {
        Style {
            fill: Some("none".into()),
            stroke: Some(c.to_string()),
            stroke_width: Some(w),
            ..Default::default()
        }
    }
    pub fn fill_stroke(f: &str, s: &str, w: f64) -> Style {
        Style {
            fill: Some(f.to_string()),
            stroke: Some(s.to_string()),
            stroke_width: Some(w),
            ..Default::default()
        }
    }
    pub fn with_fill_opacity(mut self, o: f64) -> Style {
        self.fill_opacity = Some(o);
        self
    }
    pub fn with_opacity(mut self, o: f64) -> Style {
        self.opacity = Some(o);
        self
    }
    pub fn with_dash(mut self, d: &[f64]) -> Style {
        self.dash = Some(d.to_vec());
        self
    }
    pub fn round(mut self) -> Style {
        self.linecap = Some("round");
        self.linejoin = Some("round");
        self
    }
    pub fn with_evenodd(mut self) -> Style {
        self.evenodd = true;
        self
    }

    fn validate(&self) -> BioResult<()> {
        for v in [
            self.fill_opacity,
            self.stroke_width,
            self.stroke_opacity,
            self.opacity,
        ]
        .into_iter()
        .flatten()
        {
            check(v, "style")?;
        }
        if let Some(d) = &self.dash {
            for v in d {
                check(*v, "dash")?;
            }
        }
        Ok(())
    }

    fn write(&self, out: &mut String) {
        if let Some(f) = &self.fill {
            let _ = write!(out, " fill=\"{}\"", xml_escape(f));
        }
        if self.evenodd {
            out.push_str(" fill-rule=\"evenodd\"");
        }
        if let Some(o) = self.fill_opacity {
            let _ = write!(out, " fill-opacity=\"{}\"", fmt_num(o));
        }
        if let Some(s) = &self.stroke {
            let _ = write!(out, " stroke=\"{}\"", xml_escape(s));
        }
        if let Some(w) = self.stroke_width {
            let _ = write!(out, " stroke-width=\"{}\"", fmt_num(w));
        }
        if let Some(o) = self.stroke_opacity {
            let _ = write!(out, " stroke-opacity=\"{}\"", fmt_num(o));
        }
        if let Some(d) = &self.dash {
            let s: Vec<String> = d.iter().map(|v| fmt_num(*v)).collect();
            let _ = write!(out, " stroke-dasharray=\"{}\"", s.join(" "));
        }
        if let Some(c) = self.linecap {
            let _ = write!(out, " stroke-linecap=\"{c}\"");
        }
        if let Some(j) = self.linejoin {
            let _ = write!(out, " stroke-linejoin=\"{j}\"");
        }
        if let Some(o) = self.opacity {
            let _ = write!(out, " opacity=\"{}\"", fmt_num(o));
        }
    }
}

/// Horizontal text anchor.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TextAnchor {
    Start,
    Middle,
    End,
}

/// A single-line text label.
#[derive(Debug, Clone, PartialEq)]
pub struct TextNode {
    pub x: f64,
    pub y: f64,
    pub text: String,
    pub size: f64,
    pub anchor: TextAnchor,
    pub bold: bool,
    pub fill: String,
    pub rotate_deg: Option<f64>,
    /// Vertically center on `y`. Baked into the emitted `y` as `y + 0.35 * size`
    /// (approximate cap-height centering) because Illustrator / PowerPoint SVG
    /// import does not reliably honor `dominant-baseline`.
    pub central: bool,
    pub token: String,
}

impl TextNode {
    pub fn new(
        x: f64,
        y: f64,
        text: impl Into<String>,
        size: f64,
        fill: &str,
        token: &str,
    ) -> TextNode {
        TextNode {
            x,
            y,
            text: text.into(),
            size,
            anchor: TextAnchor::Middle,
            bold: false,
            fill: fill.to_string(),
            rotate_deg: None,
            central: true,
            token: token.to_string(),
        }
    }
    pub fn anchor(mut self, a: TextAnchor) -> TextNode {
        self.anchor = a;
        self
    }
    pub fn bold(mut self) -> TextNode {
        self.bold = true;
        self
    }
    pub fn rotated(mut self, deg: f64) -> TextNode {
        self.rotate_deg = Some(deg);
        self
    }
    pub fn baseline(mut self) -> TextNode {
        self.central = false;
        self
    }
}

/// Affine placement for a group: translate, then rotate (degrees), then uniform scale.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Transform {
    pub tx: f64,
    pub ty: f64,
    pub rotate_deg: f64,
    pub scale: f64,
}

impl Transform {
    pub fn translate(tx: f64, ty: f64) -> Transform {
        Transform {
            tx,
            ty,
            rotate_deg: 0.0,
            scale: 1.0,
        }
    }
    pub fn translate_rotate(tx: f64, ty: f64, rotate_deg: f64) -> Transform {
        Transform {
            tx,
            ty,
            rotate_deg,
            scale: 1.0,
        }
    }
    fn write(&self) -> String {
        let mut s = format!("translate({} {})", fmt_num(self.tx), fmt_num(self.ty));
        if fmt_num(self.rotate_deg) != "0" {
            let _ = write!(s, " rotate({})", fmt_num(self.rotate_deg));
        }
        if fmt_num(self.scale) != "1" {
            let _ = write!(s, " scale({})", fmt_num(self.scale));
        }
        s
    }
}

/// A node in the emitted SVG tree.
#[derive(Debug, Clone, PartialEq)]
pub enum Node {
    Group(Group),
    Path {
        d: PathData,
        style: Style,
        token: String,
    },
    Circle {
        cx: f64,
        cy: f64,
        r: f64,
        style: Style,
        token: String,
    },
    Ellipse {
        cx: f64,
        cy: f64,
        rx: f64,
        ry: f64,
        style: Style,
        token: String,
    },
    Rect {
        x: f64,
        y: f64,
        w: f64,
        h: f64,
        rx: f64,
        style: Style,
        token: String,
    },
    Line {
        x1: f64,
        y1: f64,
        x2: f64,
        y2: f64,
        style: Style,
        token: String,
    },
    Text(TextNode),
}

impl Node {
    pub fn path(d: PathData, style: Style, token: &str) -> Node {
        Node::Path {
            d,
            style,
            token: token.to_string(),
        }
    }
    pub fn circle(c: Point, r: f64, style: Style, token: &str) -> Node {
        Node::Circle {
            cx: c.x,
            cy: c.y,
            r,
            style,
            token: token.to_string(),
        }
    }
    pub fn line(a: Point, b: Point, style: Style, token: &str) -> Node {
        Node::Line {
            x1: a.x,
            y1: a.y,
            x2: b.x,
            y2: b.y,
            style,
            token: token.to_string(),
        }
    }
    pub fn rect(x: f64, y: f64, w: f64, h: f64, rx: f64, style: Style, token: &str) -> Node {
        Node::Rect {
            x,
            y,
            w,
            h,
            rx,
            style,
            token: token.to_string(),
        }
    }

    /// Semantic token of this node.
    pub fn token(&self) -> &str {
        match self {
            Node::Group(g) => &g.token,
            Node::Path { token, .. }
            | Node::Circle { token, .. }
            | Node::Ellipse { token, .. }
            | Node::Rect { token, .. }
            | Node::Line { token, .. } => token,
            Node::Text(t) => &t.token,
        }
    }

    fn validate(&self) -> BioResult<()> {
        match self {
            Node::Group(g) => g.validate(),
            Node::Path { d, style, token } => {
                for p in d.points() {
                    check(p.x, token)?;
                    check(p.y, token)?;
                }
                style.validate()
            }
            Node::Circle {
                cx,
                cy,
                r,
                style,
                token,
            } => {
                for v in [cx, cy, r] {
                    check(*v, token)?;
                }
                style.validate()
            }
            Node::Ellipse {
                cx,
                cy,
                rx,
                ry,
                style,
                token,
            } => {
                for v in [cx, cy, rx, ry] {
                    check(*v, token)?;
                }
                style.validate()
            }
            Node::Rect {
                x,
                y,
                w,
                h,
                rx,
                style,
                token,
            } => {
                for v in [x, y, w, h, rx] {
                    check(*v, token)?;
                }
                style.validate()
            }
            Node::Line {
                x1,
                y1,
                x2,
                y2,
                style,
                token,
            } => {
                for v in [x1, y1, x2, y2] {
                    check(*v, token)?;
                }
                style.validate()
            }
            Node::Text(t) => {
                check(t.x, &t.token)?;
                check(t.y, &t.token)?;
                check(t.size, &t.token)?;
                if let Some(r) = t.rotate_deg {
                    check(r, &t.token)?;
                }
                Ok(())
            }
        }
    }

    fn write(&self, out: &mut String, depth: usize) {
        let indent = "  ".repeat(depth);
        let tok = |out: &mut String, t: &str| {
            if !t.is_empty() {
                let _ = write!(out, " data-bio-token=\"{}\"", xml_escape(t));
            }
        };
        match self {
            Node::Group(g) => g.write(out, depth),
            Node::Path { d, style, token } => {
                if d.is_empty() {
                    return;
                }
                out.push_str(&indent);
                out.push_str("<path");
                tok(out, token);
                out.push_str(" d=\"");
                d.write(out);
                out.push('"');
                style.write(out);
                out.push_str("/>\n");
            }
            Node::Circle {
                cx,
                cy,
                r,
                style,
                token,
            } => {
                out.push_str(&indent);
                out.push_str("<circle");
                tok(out, token);
                let _ = write!(
                    out,
                    " cx=\"{}\" cy=\"{}\" r=\"{}\"",
                    fmt_num(*cx),
                    fmt_num(*cy),
                    fmt_num(*r)
                );
                style.write(out);
                out.push_str("/>\n");
            }
            Node::Ellipse {
                cx,
                cy,
                rx,
                ry,
                style,
                token,
            } => {
                out.push_str(&indent);
                out.push_str("<ellipse");
                tok(out, token);
                let _ = write!(
                    out,
                    " cx=\"{}\" cy=\"{}\" rx=\"{}\" ry=\"{}\"",
                    fmt_num(*cx),
                    fmt_num(*cy),
                    fmt_num(*rx),
                    fmt_num(*ry)
                );
                style.write(out);
                out.push_str("/>\n");
            }
            Node::Rect {
                x,
                y,
                w,
                h,
                rx,
                style,
                token,
            } => {
                out.push_str(&indent);
                out.push_str("<rect");
                tok(out, token);
                let _ = write!(
                    out,
                    " x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\"",
                    fmt_num(*x),
                    fmt_num(*y),
                    fmt_num(w.max(0.0)),
                    fmt_num(h.max(0.0))
                );
                if fmt_num(*rx) != "0" {
                    let _ = write!(out, " rx=\"{}\"", fmt_num(*rx));
                }
                style.write(out);
                out.push_str("/>\n");
            }
            Node::Line {
                x1,
                y1,
                x2,
                y2,
                style,
                token,
            } => {
                out.push_str(&indent);
                out.push_str("<line");
                tok(out, token);
                let _ = write!(
                    out,
                    " x1=\"{}\" y1=\"{}\" x2=\"{}\" y2=\"{}\"",
                    fmt_num(*x1),
                    fmt_num(*y1),
                    fmt_num(*x2),
                    fmt_num(*y2)
                );
                style.write(out);
                out.push_str("/>\n");
            }
            Node::Text(t) => {
                out.push_str(&indent);
                out.push_str("<text");
                tok(out, &t.token);
                let y_emit = if t.central { t.y + 0.35 * t.size } else { t.y };
                let _ = write!(out, " x=\"{}\" y=\"{}\"", fmt_num(t.x), fmt_num(y_emit));
                let anchor = match t.anchor {
                    TextAnchor::Start => "start",
                    TextAnchor::Middle => "middle",
                    TextAnchor::End => "end",
                };
                let _ = write!(
                    out,
                    " font-family=\"{}\" font-size=\"{}\" text-anchor=\"{}\"",
                    FONT_STACK,
                    fmt_num(t.size),
                    anchor
                );
                if t.bold {
                    out.push_str(" font-weight=\"700\"");
                }
                let _ = write!(out, " fill=\"{}\"", xml_escape(&t.fill));
                if let Some(r) = t.rotate_deg {
                    let _ = write!(
                        out,
                        " transform=\"rotate({} {} {})\"",
                        fmt_num(r),
                        fmt_num(t.x),
                        fmt_num(t.y)
                    );
                }
                let _ = writeln!(out, ">{}</text>", xml_escape(&t.text));
            }
        }
    }
}

/// A `<g>` element with a semantic token and optional placement transform.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Group {
    pub token: String,
    pub transform: Option<Transform>,
    /// Extra attributes, emitted in insertion order (e.g. `data-bio-*` metadata).
    pub attrs: Vec<(String, String)>,
    pub children: Vec<Node>,
}

impl Group {
    pub fn new(token: &str) -> Group {
        Group {
            token: token.to_string(),
            ..Default::default()
        }
    }
    pub fn with_transform(mut self, t: Transform) -> Group {
        self.transform = Some(t);
        self
    }
    pub fn attr(&mut self, k: &str, v: impl Into<String>) -> &mut Self {
        self.attrs.push((k.to_string(), v.into()));
        self
    }
    pub fn push(&mut self, n: Node) -> &mut Self {
        self.children.push(n);
        self
    }
    pub fn push_group(&mut self, g: Group) -> &mut Self {
        self.children.push(Node::Group(g));
        self
    }
    pub fn text(&mut self, t: TextNode) -> &mut Self {
        self.children.push(Node::Text(t));
        self
    }

    /// Reject any NaN/Inf anywhere in the subtree.
    pub fn validate(&self) -> BioResult<()> {
        if let Some(t) = &self.transform {
            for v in [t.tx, t.ty, t.rotate_deg, t.scale] {
                check(v, &self.token)?;
            }
        }
        for c in &self.children {
            c.validate()?;
        }
        Ok(())
    }

    /// Depth-first visit of every node (groups included).
    pub fn walk<'a>(&'a self, f: &mut dyn FnMut(&'a Node)) {
        for c in &self.children {
            f(c);
            if let Node::Group(g) = c {
                g.walk(f);
            }
        }
    }

    /// Count nodes whose token starts with `prefix` (including nested groups).
    pub fn count_tokens(&self, prefix: &str) -> usize {
        let mut n = 0;
        self.walk(&mut |node| {
            if node.token().starts_with(prefix) {
                n += 1;
            }
        });
        n
    }

    fn write(&self, out: &mut String, depth: usize) {
        let indent = "  ".repeat(depth);
        out.push_str(&indent);
        out.push_str("<g");
        if !self.token.is_empty() {
            let _ = write!(out, " data-bio-token=\"{}\"", xml_escape(&self.token));
        }
        for (k, v) in &self.attrs {
            let _ = write!(out, " {}=\"{}\"", xml_escape(k), xml_escape(v));
        }
        if let Some(t) = &self.transform {
            let _ = write!(out, " transform=\"{}\"", t.write());
        }
        if self.children.is_empty() {
            out.push_str("/>\n");
            return;
        }
        out.push_str(">\n");
        for c in &self.children {
            c.write(out, depth + 1);
        }
        out.push_str(&indent);
        out.push_str("</g>\n");
    }

    /// Serialize this group as an SVG fragment (no `<svg>` wrapper).
    pub fn to_fragment(&self) -> BioResult<String> {
        self.validate()?;
        let mut s = String::new();
        self.write(&mut s, 0);
        Ok(s)
    }
}

/// Emit a standalone SVG document with `viewBox = "min_x min_y width height"`.
pub fn emit_svg_document(
    root: &Group,
    min_x: f64,
    min_y: f64,
    width: f64,
    height: f64,
) -> BioResult<String> {
    for v in [min_x, min_y, width, height] {
        check(v, "viewBox")?;
    }
    if width <= 0.0 || height <= 0.0 {
        return Err(BioGeometryError::InvalidParameter(
            "viewBox width/height must be > 0".into(),
        ));
    }
    root.validate()?;
    let mut s = String::with_capacity(4096);
    let _ = writeln!(
        s,
        "<svg xmlns=\"http://www.w3.org/2000/svg\" version=\"1.1\" width=\"{}\" height=\"{}\" viewBox=\"{} {} {} {}\">",
        fmt_num(width),
        fmt_num(height),
        fmt_num(min_x),
        fmt_num(min_y),
        fmt_num(width),
        fmt_num(height)
    );
    root.write(&mut s, 1);
    s.push_str("</svg>\n");
    Ok(s)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn number_format_is_canonical() {
        assert_eq!(fmt_num(-0.0), "0");
        assert_eq!(fmt_num(-0.0001), "0");
        assert_eq!(fmt_num(1.5), "1.5");
        assert_eq!(fmt_num(2.0), "2");
        assert_eq!(fmt_num(1.23456), "1.235");
        assert_eq!(fmt_num(-12.1), "-12.1");
    }

    #[test]
    fn nan_is_rejected() {
        let mut g = Group::new("t");
        g.push(Node::circle(
            Point::new(f64::NAN, 0.0),
            1.0,
            Style::fill("#000"),
            "bad",
        ));
        assert!(matches!(
            g.to_fragment(),
            Err(BioGeometryError::NonFinite(_))
        ));
    }

    #[test]
    fn text_is_escaped() {
        let mut g = Group::new("t");
        g.text(TextNode::new(0.0, 0.0, "<A&B>", 7.0, "#000", "lbl"));
        let s = g.to_fragment().unwrap();
        assert!(s.contains("&lt;A&amp;B&gt;"));
    }
}
