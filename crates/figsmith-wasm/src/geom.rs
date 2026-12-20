//! Minimal absolute path algebra shared by the SVG writer and the §5 `Frame` display list.

use figsmith_core::spatial::Affine;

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

/// Uniform scale factor of an affine (sqrt |det|), used to convert local stroke widths.
pub fn affine_scale(m: &Affine) -> f64 {
    (m.a * m.d - m.b * m.c).abs().sqrt()
}

/// Rotation of the affine's x axis in degrees (clockwise, y down).
pub fn affine_rotation_deg(m: &Affine) -> f64 {
    m.b.atan2(m.a).to_degrees()
}

/// Control-point AABB (a conservative bound of the path).
pub fn bbox(segs: &[Seg]) -> Option<[f64; 4]> {
    let mut b: Option<[f64; 4]> = None;
    let mut add = |p: &P| {
        b = Some(match b {
            None => [p[0], p[1], p[0], p[1]],
            Some([x0, y0, x1, y1]) => [x0.min(p[0]), y0.min(p[1]), x1.max(p[0]), y1.max(p[1])],
        });
    };
    for s in segs {
        match s {
            Seg::M(p) | Seg::L(p) => add(p),
            Seg::C(a, c, d) => {
                add(a);
                add(c);
                add(d);
            }
            Seg::Z => {}
        }
    }
    b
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

pub fn svg_matrix(m: &Affine) -> String {
    format!(
        "matrix({} {} {} {} {} {})",
        num6(m.a),
        num6(m.b),
        num6(m.c),
        num6(m.d),
        num6(m.e),
        num6(m.f)
    )
}

fn num6(v: f64) -> String {
    if !v.is_finite() {
        return "0".into();
    }
    let mut s = format!("{:.6}", v);
    while s.ends_with('0') {
        s.pop();
    }
    if s.ends_with('.') {
        s.pop();
    }
    if s == "-0" {
        s = "0".into();
    }
    s
}

/// XML text/attribute escape.
pub fn esc(s: &str) -> String {
    let mut o = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '&' => o.push_str("&amp;"),
            '<' => o.push_str("&lt;"),
            '>' => o.push_str("&gt;"),
            '"' => o.push_str("&quot;"),
            '\'' => o.push_str("&apos;"),
            c if (c as u32) < 0x20 && c != '\t' && c != '\n' && c != '\r' => {}
            c => o.push(c),
        }
    }
    o
}

/// Standard base64 (padded) for `data:` URIs; no external crate needed.
pub fn base64(bytes: &[u8]) -> String {
    const T: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity(bytes.len().div_ceil(3) * 4);
    for chunk in bytes.chunks(3) {
        let b = [
            chunk[0],
            *chunk.get(1).unwrap_or(&0),
            *chunk.get(2).unwrap_or(&0),
        ];
        let n = (b[0] as u32) << 16 | (b[1] as u32) << 8 | b[2] as u32;
        out.push(T[(n >> 18) as usize & 63] as char);
        out.push(T[(n >> 12) as usize & 63] as char);
        out.push(if chunk.len() > 1 {
            T[(n >> 6) as usize & 63] as char
        } else {
            '='
        });
        out.push(if chunk.len() > 2 {
            T[n as usize & 63] as char
        } else {
            '='
        });
    }
    out
}
