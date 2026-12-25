//! Path helpers local to the WASM display list; the shared algebra lives in `figsmith_core::outline`.

pub use figsmith_core::outline::{
    bracket_curly, callout, ellipse, line, map, num, polygon, polyline, rect, rounded_rect, star,
    svg_d, vector_path_segs, Seg, KAPPA, P,
};
use figsmith_core::spatial::Affine;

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
