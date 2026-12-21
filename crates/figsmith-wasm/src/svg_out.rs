//! Display list → standalone physical-size SVG (`width="Wmm"`, `viewBox="0 0 W H"`).
//!
//! Text stays live `<text>`/`<tspan>` (editable Type-42 text in PDF), icons and SVG media are
//! re-sanitized through the `figsmith-svg` firewall before inlining, PNG media is embedded as a
//! lossless `data:` URI. Nothing remote is ever referenced.

use std::fmt::Write as _;

use figsmith_core::figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
use figsmith_core::schema::{Baseline, HashHex, Mime, TextAlign};

use crate::display::{DisplayList, Ink, Item, PathPrim, TextPrim};
use crate::geom::{base64, esc, num, svg_d, svg_matrix};
use crate::recolor::{recolor_svg, RecolorSpec};

/// Byte lookup for content-addressed icons and media.
pub trait AssetSource {
    fn icon_svg(&self, digest: &HashHex) -> Option<&[u8]>;
    fn media(&self, digest: &HashHex) -> Option<&[u8]>;
}

/// Font stack written into every `<text>`: bundled Arimo, then STIX Two Math fallback.
pub const FONT_FAMILY: &str = "Arimo, 'STIX Two Math'";

/// Sanitize an SVG through the R-16 firewall and optionally recolor it.
pub fn prepare_svg(bytes: &[u8], recolor: Option<&RecolorSpec>) -> Option<String> {
    let text = std::str::from_utf8(bytes).ok()?;
    let clean = sanitize_and_validate(text, &FirewallConfig::default()).ok()?.clean_xml;
    Some(match recolor {
        Some(spec) => recolor_svg(&clean, spec),
        None => clean,
    })
}

/// Parse `name="value"` pairs of one start tag body.
fn attrs(body: &str) -> Vec<(String, String)> {
    let mut out = Vec::new();
    let mut rest = body;
    while let Some(eq) = rest.find('=') {
        let name = rest[..eq].trim().to_owned();
        let after = rest[eq + 1..].trim_start();
        let Some(q) = after.chars().next() else { break };
        if q != '"' && q != '\'' {
            break;
        }
        let Some(end) = after[1..].find(q) else { break };
        out.push((name, after[1..1 + end].to_owned()));
        rest = &after[end + 2..];
    }
    out
}

/// Re-root a sanitized SVG document so it fills the local box `(0,0,w,h)`.
pub fn nest_svg(svg: &str, w: f64, h: f64) -> Option<String> {
    let start = svg.find("<svg")?;
    let close = svg[start..].find('>')? + start;
    let self_closing = svg[..close].ends_with('/');
    let body_end = if self_closing { close - 1 } else { close };
    let a = attrs(&svg[start + 4..body_end]);
    let mut view_box = a.iter().find(|(k, _)| k == "viewBox").map(|(_, v)| v.clone());
    if view_box.is_none() {
        let dim = |k: &str| {
            a.iter()
                .find(|(n, _)| n == k)
                .and_then(|(_, v)| v.trim_end_matches("px").parse::<f64>().ok())
        };
        if let (Some(vw), Some(vh)) = (dim("width"), dim("height")) {
            view_box = Some(format!("0 0 {} {}", num(vw), num(vh)));
        }
    }
    let mut tag = format!(
        "<svg x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" preserveAspectRatio=\"none\"",
        num(w),
        num(h)
    );
    if let Some(vb) = view_box {
        let _ = write!(tag, " viewBox=\"{}\"", esc(&vb));
    }
    for (k, v) in &a {
        if matches!(
            k.as_str(),
            "x" | "y" | "width" | "height" | "viewBox" | "preserveAspectRatio"
        ) {
            continue;
        }
        let _ = write!(tag, " {}=\"{}\"", k, esc(v));
    }
    tag.push_str(if self_closing { "/>" } else { ">" });
    Some(format!("{tag}{}", &svg[close + 1..]))
}

fn ink_attrs(s: &mut String, name: &str, ink: &Option<Ink>) {
    match ink {
        None => {
            let _ = write!(s, " {name}=\"none\"");
        }
        Some(i) => {
            let _ = write!(s, " {name}=\"{}\"", i.hex);
            if i.alpha < 1.0 {
                let _ = write!(s, " {name}-opacity=\"{}\"", num(i.alpha));
            }
        }
    }
}

fn write_path(s: &mut String, m: &figsmith_core::spatial::Affine, p: &PathPrim) {
    let _ = write!(s, "<path transform=\"{}\" d=\"{}\"", svg_matrix(m), svg_d(&p.segs));
    ink_attrs(s, "fill", &p.fill);
    if p.evenodd {
        s.push_str(" fill-rule=\"evenodd\"");
    }
    ink_attrs(s, "stroke", &p.stroke);
    if p.stroke.is_some() {
        let _ = write!(s, " stroke-width=\"{}\"", num(p.width));
        let cap = match p.line_cap {
            Some(c) => Some(c.as_str()),
            None if p.round => Some("round"),
            None => None,
        };
        let join = match p.line_join {
            Some(j) => Some(j.as_str()),
            None if p.round => Some("round"),
            None => None,
        };
        if let Some(c) = cap {
            let _ = write!(s, " stroke-linecap=\"{c}\"");
        }
        if let Some(j) = join {
            let _ = write!(s, " stroke-linejoin=\"{j}\"");
        }
        if let Some(d) = &p.dash {
            let v: Vec<String> = d.iter().map(|x| num(*x)).collect();
            let _ = write!(s, " stroke-dasharray=\"{}\"", v.join(" "));
        }
    }
    s.push_str("/>\n");
}

/// One `<text>` with absolutely positioned line tspans (§8: "SVG uses physical mm and
/// positioned tspans").
pub fn text_element(t: &TextPrim) -> String {
    let anchor = match t.align {
        TextAlign::Left => "start",
        TextAlign::Center => "middle",
        TextAlign::Right => "end",
    };
    let mut s = format!(
        "<text font-family=\"{}\" font-size=\"{}\" text-anchor=\"{}\" xml:space=\"preserve\">",
        esc(FONT_FAMILY),
        num(t.size),
        anchor
    );
    for (i, line) in t.lines.iter().enumerate() {
        let y = t.at[1] + i as f64 * 1.2 * t.size;
        for (j, r) in line.iter().enumerate() {
            s.push_str("<tspan");
            if j == 0 {
                let _ = write!(s, " x=\"{}\" y=\"{}\"", num(t.at[0]), num(y));
            }
            if r.bold {
                s.push_str(" font-weight=\"bold\"");
            }
            if r.italic {
                s.push_str(" font-style=\"italic\"");
            }
            match r.baseline {
                Baseline::Normal => {}
                Baseline::Sub => {
                    let _ = write!(
                        s,
                        " font-size=\"{}\" baseline-shift=\"{}\"",
                        num(0.7 * t.size),
                        num(-0.2 * t.size)
                    );
                }
                Baseline::Super => {
                    let _ = write!(
                        s,
                        " font-size=\"{}\" baseline-shift=\"{}\"",
                        num(0.7 * t.size),
                        num(0.35 * t.size)
                    );
                }
            }
            let _ = write!(s, " fill=\"{}\">{}</tspan>", r.fill, esc(&r.text));
        }
    }
    s.push_str("</text>");
    s
}

fn placeholder(s: &mut String, m: &figsmith_core::spatial::Affine, w: f64, h: f64) {
    let _ = writeln!(
        s,
        "<rect transform=\"{}\" width=\"{}\" height=\"{}\" fill=\"#E2E8F0\" stroke=\"#94A3B8\" stroke-width=\"0.2\" stroke-dasharray=\"1 1\"/>",
        svg_matrix(m),
        num(w),
        num(h)
    );
}

/// Serialize a display list to a standalone SVG document.
pub fn to_svg(dl: &DisplayList, assets: &dyn AssetSource) -> String {
    let mut s = String::with_capacity(16 * 1024);
    let _ = writeln!(
        s,
        "<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink=\"http://www.w3.org/1999/xlink\" version=\"1.1\" width=\"{w}mm\" height=\"{h}mm\" viewBox=\"0 0 {w} {h}\">",
        w = num(dl.width_mm),
        h = num(dl.height_mm)
    );
    let _ = writeln!(
        s,
        "<rect x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" fill=\"{}\"/>",
        num(dl.width_mm),
        num(dl.height_mm),
        dl.background
    );
    let mut clip_n = 0usize;
    for it in &dl.items {
        match it {
            Item::Push { opacity, clip } => {
                if let Some(poly) = clip {
                    clip_n += 1;
                    let d = svg_d(&crate::geom::polyline(poly, true));
                    // World-space clip polygon defined just before its group.
                    let _ = write!(
                        s,
                        "<defs><clipPath id=\"fs-clip-{clip_n}\" clipPathUnits=\"userSpaceOnUse\"><path d=\"{d}\"/></clipPath></defs>\n<g clip-path=\"url(#fs-clip-{clip_n})\""
                    );
                } else {
                    s.push_str("<g");
                }
                if *opacity < 1.0 {
                    let _ = write!(s, " opacity=\"{}\"", num(*opacity));
                }
                s.push_str(">\n");
            }
            Item::Pop => s.push_str("</g>\n"),
            Item::Path { m, p, .. } => write_path(&mut s, m, p),
            Item::Text { m, t, .. } => {
                let _ = writeln!(s, "<g transform=\"{}\">{}</g>", svg_matrix(m), text_element(t));
            }
            Item::Icon {
                m,
                w,
                h,
                digest,
                recolor,
                ..
            } => {
                let nested = digest
                    .as_ref()
                    .and_then(|d| assets.icon_svg(d))
                    .and_then(|b| prepare_svg(b, recolor.as_ref()))
                    .and_then(|svg| nest_svg(&svg, *w, *h));
                match nested {
                    Some(n) => {
                        let _ = writeln!(s, "<g transform=\"{}\">{}</g>", svg_matrix(m), n);
                    }
                    None => placeholder(&mut s, m, *w, *h),
                }
            }
            Item::Image { m, w, h, media, .. } => {
                let bytes = media
                    .as_ref()
                    .and_then(|(d, mime, _)| assets.media(d).map(|b| (b, *mime)));
                match bytes {
                    Some((b, Mime::Png)) => {
                        let _ = writeln!(
                            s,
                            "<image transform=\"{}\" x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" preserveAspectRatio=\"none\" xlink:href=\"data:image/png;base64,{}\"/>",
                            svg_matrix(m),
                            num(*w),
                            num(*h),
                            base64(b)
                        );
                    }
                    Some((b, Mime::Svg)) => match prepare_svg(b, None).and_then(|x| nest_svg(&x, *w, *h)) {
                        Some(n) => {
                            let _ = writeln!(s, "<g transform=\"{}\">{}</g>", svg_matrix(m), n);
                        }
                        None => placeholder(&mut s, m, *w, *h),
                    },
                    _ => placeholder(&mut s, m, *w, *h),
                }
            }
        }
    }
    s.push_str("</svg>\n");
    s
}
