//! Shared WASM-safe linked-SVG inspector (`FIG-001`, `FIG-002`, `FIG-003`, `FIG-004`, `FIG-008`)
//! used identically by `figsmith-cli` (`CachedSvgInspector`) and `figsmith-wasm` (`SessionLinkedArt`).
//!
//! Resolves root physical `width`/`height` (`mm`, `cm`, `in`, `pt`, `pc`, `q`, `px`) against
//! root `viewBox` user units (`pt_per_user_unit = min(w_pt / vb_w, h_pt / vb_h)`) so `mm`-viewBox
//! (`Pixelogy`) and `pt`-viewBox (`BondSmith`) SVGs measure exact true PostScript `pt` sizes,
//! parses scientific notation (`1e-1`, `2.5E+2pt`) without splitting on `'e'`, composes cumulative
//! 2x2 SVG `transform` matrices, and decodes embedded `data:image/{png,jpeg};base64,` dimensions.

use crate::auditor::{EmbeddedRasterBox, LinkedArt};
use crate::io;
use crate::schema::HexColor;
use figsmith_svg::roxmltree;

/// Strip `/* ... */` CSS block comments without breaking quoted strings.
fn strip_css_block_comments(css: &str) -> String {
    let bytes = css.as_bytes();
    let mut out = String::with_capacity(css.len());
    let mut i = 0usize;
    let mut quote: Option<u8> = None;
    while i < bytes.len() {
        let b = bytes[i];
        if let Some(q) = quote {
            if b == b'\\' && i + 1 < bytes.len() {
                out.push(b as char);
                out.push(bytes[i + 1] as char);
                i += 2;
                continue;
            }
            if b == q {
                quote = None;
            }
            out.push(b as char);
            i += 1;
            continue;
        }
        if b == b'"' || b == b'\'' {
            quote = Some(b);
            out.push(b as char);
            i += 1;
            continue;
        }
        if b == b'/' && i + 1 < bytes.len() && bytes[i + 1] == b'*' {
            i += 2;
            while i + 1 < bytes.len() && !(bytes[i] == b'*' && bytes[i + 1] == b'/') {
                i += 1;
            }
            if i + 1 < bytes.len() {
                i += 2;
            } else {
                break;
            }
            out.push(' ');
            continue;
        }
        out.push(b as char);
        i += 1;
    }
    out
}

/// Split an SVG/CSS numeric length token into `(positive_finite_f64, lowercase_unit_suffix)`
/// without mis-splitting scientific notation exponents (`1e-1`, `2.5E+2pt`) vs CSS units (`12em`, `7pt`).
pub fn split_svg_number_and_unit(raw: &str) -> Option<(f64, String)> {
    let v = raw
        .trim()
        .trim_end_matches(';')
        .trim()
        .split('!')
        .next()
        .unwrap_or("")
        .trim();
    if v.is_empty() {
        return None;
    }
    let bytes = v.as_bytes();
    let mut i = 0usize;
    if matches!(bytes.get(i), Some(b'+' | b'-')) {
        i += 1;
    }
    let mut saw_digit = false;
    while i < bytes.len() && bytes[i].is_ascii_digit() {
        saw_digit = true;
        i += 1;
    }
    if bytes.get(i) == Some(&b'.') {
        i += 1;
        while i < bytes.len() && bytes[i].is_ascii_digit() {
            saw_digit = true;
            i += 1;
        }
    }
    if !saw_digit {
        return None;
    }
    // Scientific exponent `e`/`E` ONLY when followed by `[+-]?[0-9]` (so `"12em"` keeps unit `"em"`).
    if matches!(bytes.get(i), Some(b'e' | b'E')) {
        let mut exp_idx = i + 1;
        if matches!(bytes.get(exp_idx), Some(b'+' | b'-')) {
            exp_idx += 1;
        }
        if bytes.get(exp_idx).is_some_and(u8::is_ascii_digit) {
            i = exp_idx + 1;
            while i < bytes.len() && bytes[i].is_ascii_digit() {
                i += 1;
            }
        }
    }
    let num = v[..i].parse::<f64>().ok()?;
    if !num.is_finite() || num <= 0.0 {
        return None;
    }
    let unit = v[i..].trim().to_ascii_lowercase();
    Some((num, unit))
}

/// Convert a root `<svg>` `width` or `height` attribute into physical PostScript points (`pt`).
/// Returns `None` for relative percentages (`%`) or unrecognized units.
fn parse_root_length_pt(raw: &str) -> Option<f64> {
    let (x, unit) = split_svg_number_and_unit(raw)?;
    let pt = match unit.as_str() {
        "" | "px" => x * 0.75,
        "pt" => x,
        "pc" => x * 12.0,
        "in" => x * 72.0,
        "mm" => x * (72.0 / 25.4),
        "cm" => x * (720.0 / 25.4),
        "q" => x * (18.0 / 25.4),
        _ => return None,
    };
    (pt.is_finite() && pt > 0.0).then_some(pt)
}

/// Convert an internal SVG length token into SVG user units (`1px = 1uu`, `1pt = 4/3 uu`, `1mm = 96/25.4 uu`).
/// Returns `None` for relative units (`%`, `em`, `ex`, `rem`) or invalid tokens.
fn parse_length_user_units(raw: &str) -> Option<f64> {
    let (x, unit) = split_svg_number_and_unit(raw)?;
    let uu = match unit.as_str() {
        "" | "px" => x,
        "pt" => x / 0.75,
        "pc" => x * 16.0,
        "in" => x * 96.0,
        "mm" => x * (96.0 / 25.4),
        "cm" => x * (960.0 / 25.4),
        "q" => x * (24.0 / 25.4),
        _ => return None,
    };
    (uu.is_finite() && uu > 0.0).then_some(uu)
}

fn parse_svg_color(raw: &str) -> Option<HexColor> {
    let s = raw
        .trim()
        .trim_end_matches(';')
        .trim()
        .split('!')
        .next()
        .unwrap_or("")
        .trim();
    if s.is_empty()
        || s.eq_ignore_ascii_case("none")
        || s.eq_ignore_ascii_case("transparent")
        || s.eq_ignore_ascii_case("currentcolor")
        || s.eq_ignore_ascii_case("inherit")
        || s.starts_with("url(")
        || s.starts_with("var(")
    {
        return None;
    }
    if let Some(hex) = s.strip_prefix('#') {
        match hex.len() {
            3 if hex.bytes().all(|b| b.is_ascii_hexdigit()) => {
                let b = hex.as_bytes();
                let expanded = format!(
                    "#{}{}{}{}{}{}",
                    b[0] as char,
                    b[0] as char,
                    b[1] as char,
                    b[1] as char,
                    b[2] as char,
                    b[2] as char
                )
                .to_ascii_uppercase();
                return HexColor::new(expanded).ok();
            }
            6 if hex.bytes().all(|b| b.is_ascii_hexdigit()) => {
                return HexColor::new(format!("#{}", hex.to_ascii_uppercase())).ok();
            }
            _ => {}
        }
    }
    // Also support `rgb(...)`, `rgba(...)`, `hsl(...)`, and named SVG colors via `csscolorparser`.
    let parsed = figsmith_svg::color_oklab::parse_css_rgb(s)?;
    HexColor::new(format!("#{:02X}{:02X}{:02X}", parsed.r, parsed.g, parsed.b)).ok()
}

fn parse_inline_style_props(style: &str) -> Vec<(String, String)> {
    let clean = strip_css_block_comments(style);
    let mut out = Vec::new();
    for decl in clean.split(';') {
        if let Some((k, v)) = decl.split_once(':') {
            let key = k.trim().to_ascii_lowercase();
            let val = v.trim().to_owned();
            if !key.is_empty() && !val.is_empty() {
                out.push((key, val));
            }
        }
    }
    out
}

struct StyleRule {
    selectors: Vec<String>,
    props: Vec<(String, String)>,
    matched_any: bool,
}

fn parse_css_rules(css: &str) -> Vec<StyleRule> {
    let clean = strip_css_block_comments(css);
    let mut rules = Vec::new();
    let mut rest = clean.as_str();
    while let Some(open) = rest.find('{') {
        let sel_part = rest[..open].trim();
        let after = &rest[open + 1..];
        let Some(close) = after.find('}') else {
            break;
        };
        let body = &after[..close];
        let props = parse_inline_style_props(body);
        if !props.is_empty() {
            let selectors: Vec<String> = sel_part
                .split(',')
                .map(|s| s.trim().to_owned())
                .filter(|s| !s.is_empty())
                .collect();
            if !selectors.is_empty() {
                rules.push(StyleRule {
                    selectors,
                    props,
                    matched_any: false,
                });
            }
        }
        rest = &after[close + 1..];
    }
    rules
}

fn selector_matches_node(selector: &str, node: roxmltree::Node<'_, '_>, tag_l: &str) -> bool {
    // Match the rightmost compound token (supports `*`, `tag`, `.class`, `#id`, `tag.class`,
    // `tag#id`, and descendant chains like `g .lbl`).
    let token = selector
        .split(|c: char| c.is_ascii_whitespace() || matches!(c, '>' | '+' | '~'))
        .rfind(|s| !s.is_empty())
        .unwrap_or("");
    if token.is_empty() || token == "*" {
        return !token.is_empty();
    }
    let token = token.split(':').next().unwrap_or(token);
    if token.is_empty() || token.contains('[') {
        return false;
    }
    // Split compound selector into optional leading tag + `.class` / `#id` parts.
    let mut parts = Vec::new();
    let mut cur_start = 0usize;
    let bytes = token.as_bytes();
    for (idx, &b) in bytes.iter().enumerate() {
        if idx > 0 && (b == b'.' || b == b'#') {
            parts.push(&token[cur_start..idx]);
            cur_start = idx;
        }
    }
    parts.push(&token[cur_start..]);

    for part in parts {
        if let Some(cls) = part.strip_prefix('.') {
            let has_cls = node
                .attribute("class")
                .is_some_and(|c| c.split_ascii_whitespace().any(|w| w == cls));
            if !has_cls {
                return false;
            }
        } else if let Some(id_want) = part.strip_prefix('#') {
            if node.attribute("id") != Some(id_want) {
                return false;
            }
        } else if part != "*" && !tag_l.eq_ignore_ascii_case(part) {
            return false;
        }
    }
    true
}

/// Extract `(sx, sy)` magnification factors from an SVG `transform` attribute (`scale`, `matrix`,
/// `rotate`, `translate`, `skewX`, `skewY`), composing left-to-right into a 2x2 linear matrix.
fn parse_svg_transform_scales(raw: &str) -> (f64, f64) {
    let (mut a, mut b, mut c, mut d) = (1.0_f64, 0.0_f64, 0.0_f64, 1.0_f64);
    let mut mul = |na: f64, nb: f64, nc: f64, nd: f64| {
        let ra = a * na + c * nb;
        let rb = b * na + d * nb;
        let rc = a * nc + c * nd;
        let rd = b * nc + d * nd;
        a = ra;
        b = rb;
        c = rc;
        d = rd;
    };
    let mut rest = raw;
    while let Some(open) = rest.find('(') {
        let fname = rest[..open].trim().to_ascii_lowercase();
        let fname = fname
            .rsplit(|ch: char| !(ch.is_ascii_alphanumeric() || ch == '_'))
            .next()
            .unwrap_or("");
        let after = &rest[open + 1..];
        let Some(close) = after.find(')') else {
            break;
        };
        let nums: Vec<f64> = after[..close]
            .split(|ch: char| ch == ',' || ch.is_ascii_whitespace())
            .filter(|s| !s.is_empty())
            .filter_map(|s| s.parse::<f64>().ok())
            .collect();
        match fname {
            "scale" => {
                if let Some(&sx) = nums.first() {
                    let sy = nums.get(1).copied().unwrap_or(sx);
                    mul(sx, 0.0, 0.0, sy);
                }
            }
            "matrix" if nums.len() >= 4 => {
                mul(nums[0], nums[1], nums[2], nums[3]);
            }
            "rotate" => {
                if let Some(&deg) = nums.first() {
                    let rad = deg.to_radians();
                    let (s, co) = rad.sin_cos();
                    mul(co, s, -s, co);
                }
            }
            "skewx" => {
                if let Some(&deg) = nums.first() {
                    mul(1.0, 0.0, deg.to_radians().tan(), 1.0);
                }
            }
            "skewy" => {
                if let Some(&deg) = nums.first() {
                    mul(1.0, deg.to_radians().tan(), 0.0, 1.0);
                }
            }
            _ => {}
        }
        rest = &after[close + 1..];
    }
    let sx = (a * a + b * b).sqrt();
    let sy = (c * c + d * d).sqrt();
    (
        if sx.is_finite() && sx > 0.0 { sx } else { 1.0 },
        if sy.is_finite() && sy > 0.0 { sy } else { 1.0 },
    )
}

fn decode_base64_clean(input: &str) -> Option<Vec<u8>> {
    let clean: Vec<u8> = input
        .bytes()
        .filter(|b| !b.is_ascii_whitespace())
        .collect();
    if clean.is_empty() || !clean.len().is_multiple_of(4) || clean.len() > 64 * 1024 * 1024 {
        return None;
    }
    let val = |b: u8| -> Option<u8> {
        match b {
            b'A'..=b'Z' => Some(b - b'A'),
            b'a'..=b'z' => Some(b - b'a' + 26),
            b'0'..=b'9' => Some(b - b'0' + 52),
            b'+' => Some(62),
            b'/' => Some(63),
            _ => None,
        }
    };
    let mut out = Vec::with_capacity((clean.len() / 4) * 3);
    for (idx, chunk) in clean.as_chunks::<4>().0.iter().enumerate() {
        let is_last = idx + 1 == clean.len() / 4;
        let a = val(chunk[0])?;
        let b = val(chunk[1])?;
        out.push((a << 2) | (b >> 4));
        if chunk[2] == b'=' {
            if !is_last || chunk[3] != b'=' {
                return None;
            }
            break;
        }
        let c = val(chunk[2])?;
        out.push((b << 4) | (c >> 2));
        if chunk[3] == b'=' {
            if !is_last {
                return None;
            }
            break;
        }
        let d = val(chunk[3])?;
        out.push((c << 6) | d);
    }
    Some(out)
}

fn jpeg_sof_dimensions(raw: &[u8]) -> Option<[u32; 2]> {
    if raw.len() < 4 || raw[0] != 0xFF || raw[1] != 0xD8 {
        return None;
    }
    let mut pos = 2usize;
    while pos + 1 < raw.len() {
        if raw[pos] != 0xFF {
            return None;
        }
        while pos < raw.len() && raw[pos] == 0xFF {
            pos += 1;
        }
        if pos >= raw.len() {
            return None;
        }
        let marker = raw[pos];
        pos += 1;
        if marker == 0xD9 || marker == 0xDA {
            break;
        }
        if matches!(marker, 0xD0..=0xD7 | 0x01) {
            continue;
        }
        if pos + 2 > raw.len() {
            return None;
        }
        let seg_len = u16::from_be_bytes([raw[pos], raw[pos + 1]]) as usize;
        if seg_len < 2 || pos + seg_len > raw.len() {
            return None;
        }
        if matches!(
            marker,
            0xC0..=0xC3 | 0xC5..=0xC7 | 0xC9..=0xCB | 0xCD..=0xCF
        ) && seg_len >= 7
        {
            let h = u16::from_be_bytes([raw[pos + 3], raw[pos + 4]]) as u32;
            let w = u16::from_be_bytes([raw[pos + 5], raw[pos + 6]]) as u32;
            if w > 0 && h > 0 {
                return Some([w, h]);
            }
        }
        pos += seg_len;
    }
    None
}

fn decode_data_uri_raster_dimensions(uri: &str) -> Option<[u32; 2]> {
    let trimmed = uri.trim();
    let lower_prefix: String = trimmed.chars().take(28).collect::<String>().to_ascii_lowercase();
    if lower_prefix.starts_with("data:image/png;base64,") {
        let raw = decode_base64_clean(&trimmed[22..])?;
        let (w, h) = io::png_dimensions(&raw)?;
        return (w > 0 && h > 0).then_some([w, h]);
    }
    if lower_prefix.starts_with("data:image/jpeg;base64,") {
        let raw = decode_base64_clean(&trimmed[23..])?;
        return jpeg_sof_dimensions(&raw);
    }
    if lower_prefix.starts_with("data:image/jpg;base64,") {
        let raw = decode_base64_clean(&trimmed[22..])?;
        return jpeg_sof_dimensions(&raw);
    }
    None
}

fn parse_viewbox_wh(raw: &str) -> Option<(f64, f64)> {
    let nums: Vec<f64> = raw
        .split(|c: char| c == ',' || c.is_ascii_whitespace())
        .filter(|s| !s.is_empty())
        .filter_map(|s| s.parse::<f64>().ok())
        .collect();
    if nums.len() == 4
        && nums.iter().all(|v| v.is_finite())
        && nums[2] > 0.0
        && nums[3] > 0.0
    {
        Some((nums[2], nums[3]))
    } else {
        None
    }
}

/// Inspect a linked SVG document and extract effective typography (`min_font_pt`), font families,
/// missing glyph count, categorical/fill/stroke colors, minimum stroke width (`min_stroke_pt`),
/// and embedded raster dimensions + bounding-box fractions (`FIG-001`..`FIG-008`).
pub fn inspect_linked_svg_with_glyphs<F>(svg_text: &str, mut missing_glyph_counter: F) -> Option<LinkedArt>
where
    F: FnMut(&str) -> usize,
{
    let opts = roxmltree::ParsingOptions {
        allow_dtd: !svg_text.contains("<!ENTITY"),
        nodes_limit: 500_000,
        ..Default::default()
    };
    let doc = roxmltree::Document::parse_with_options(svg_text, opts).ok()?;
    let root = doc.root_element();
    if !root.tag_name().name().eq_ignore_ascii_case("svg") {
        return None;
    }

    let vb_wh = root.attribute("viewBox").and_then(parse_viewbox_wh);
    let root_w_pt = root.attribute("width").and_then(parse_root_length_pt);
    let root_h_pt = root.attribute("height").and_then(parse_root_length_pt);

    // Compute user-unit -> physical PostScript point factor (`pt_per_uu`):
    // - When `viewBox` AND physical root `width`/`height` are present, 1 user unit equals
    //   `min(root_w_pt / vb_w, root_h_pt / vb_h)` (e.g., `2.83465` for `mm` viewBox, `1.0` for `pt`
    //   viewBox, `0.75` for `px` viewBox).
    // - Otherwise defaults to CSS `px` (`1 uu = 0.75 pt`).
    let pt_per_uu = match vb_wh {
        Some((vw, vh)) => match (root_w_pt.map(|w| w / vw), root_h_pt.map(|h| h / vh)) {
            (Some(sx), Some(sy)) => sx.min(sy),
            (Some(sx), None) => sx,
            (None, Some(sy)) => sy,
            (None, None) => 0.75,
        },
        None => 0.75,
    };
    let pt_per_uu = if pt_per_uu.is_finite() && pt_per_uu > 0.0 {
        pt_per_uu
    } else {
        0.75
    };

    // Coordinate-space dimensions of the root viewport in user units (for `<image>` `frac_w`/`frac_h`).
    let (root_uu_w, root_uu_h) = match vb_wh {
        Some((vw, vh)) => (vw, vh),
        None => (
            root.attribute("width")
                .and_then(parse_length_user_units)
                .unwrap_or(100.0),
            root.attribute("height")
                .and_then(parse_length_user_units)
                .unwrap_or(100.0),
        ),
    };

    let mut min_font: Option<f64> = None;
    let mut min_stroke: Option<f64> = None;
    let mut colors: Vec<HexColor> = Vec::new();
    let mut families: Vec<String> = Vec::new();
    let mut missing_glyphs = 0usize;
    let mut embedded_rasters: Vec<[u32; 2]> = Vec::new();
    let mut embedded_raster_boxes: Vec<EmbeddedRasterBox> = Vec::new();

    let mut record_prop = |k: &str, val: &str, ctm_min: f64| match k {
        "font-size" => {
            if let Some(uu) = parse_length_user_units(val) {
                let eff = uu * pt_per_uu * ctm_min;
                if eff.is_finite() && eff > 0.0 {
                    min_font = Some(min_font.map_or(eff, |m| m.min(eff)));
                }
            }
        }
        "stroke-width" => {
            if let Some(uu) = parse_length_user_units(val) {
                let eff = uu * pt_per_uu * ctm_min;
                if eff.is_finite() && eff > 0.0 {
                    min_stroke = Some(min_stroke.map_or(eff, |m| m.min(eff)));
                }
            }
        }
        "fill" | "stroke" => {
            if let Some(hex) = parse_svg_color(val) {
                colors.push(hex);
            }
        }
        "font-family" => {
            for f in val.split(',') {
                let clean = f.trim().trim_matches('\'').trim_matches('"').trim();
                if !clean.is_empty() {
                    families.push(clean.to_owned());
                }
            }
        }
        _ => {}
    };

    // Collect `<style>` rules before DFS so matching rules are evaluated with each element's
    // cumulative CTM scale (`ctm_min`).
    let mut style_rules: Vec<StyleRule> = Vec::new();
    for node in doc.descendants().filter(|n| n.is_element()) {
        if node.tag_name().name().eq_ignore_ascii_case("style") {
            let mut css_raw = String::new();
            for t in node.children().filter(|c| c.is_text()) {
                if let Some(txt) = t.text() {
                    css_raw.push_str(txt);
                }
            }
            style_rules.extend(parse_css_rules(&css_raw));
        }
    }

    // DFS with cumulative CTM scale `(sx, sy)` across SVG groups and elements.
    let mut stack: Vec<(roxmltree::Node<'_, '_>, f64, f64, bool)> = vec![(root, 1.0, 1.0, false)];
    while let Some((node, parent_sx, parent_sy, in_defs)) = stack.pop() {
        let tag_l = node.tag_name().name().to_ascii_lowercase();
        let (own_sx, own_sy) = node
            .attribute("transform")
            .map(parse_svg_transform_scales)
            .unwrap_or((1.0, 1.0));
        let sx = parent_sx * own_sx;
        let sy = parent_sy * own_sy;
        let ctm_min = sx.min(sy);
        let next_in_defs = in_defs
            || matches!(
                tag_l.as_str(),
                "defs" | "clippath" | "mask" | "metadata" | "title" | "desc"
            );

        if tag_l == "style" {
            continue;
        }

        if !next_in_defs {
            for rule in &mut style_rules {
                if rule
                    .selectors
                    .iter()
                    .any(|sel| selector_matches_node(sel, node, &tag_l))
                {
                    rule.matched_any = true;
                    for (k, v) in &rule.props {
                        record_prop(k, v, ctm_min);
                    }
                }
            }

            for attr in node.attributes() {
                let name_l = attr.name().to_ascii_lowercase();
                if name_l == "style" {
                    for (k, v) in parse_inline_style_props(attr.value()) {
                        record_prop(&k, &v, ctm_min);
                    }
                } else {
                    record_prop(&name_l, attr.value(), ctm_min);
                }
            }

            if tag_l == "text" {
                let mut plain = String::new();
                for desc in node.descendants().filter(|d| d.is_text()) {
                    if let Some(t) = desc.text() {
                        plain.push_str(t);
                    }
                }
                missing_glyphs += missing_glyph_counter(&plain);
            }

            if tag_l == "image" {
                let href = node.attribute("href").or_else(|| {
                    node.attributes()
                        .find(|a| a.name().eq_ignore_ascii_case("href"))
                        .map(|a| a.value())
                });
                if let Some(uri) = href {
                    if let Some(px) = decode_data_uri_raster_dimensions(uri) {
                        let img_w = node
                            .attribute("width")
                            .and_then(parse_length_user_units)
                            .unwrap_or(root_uu_w);
                        let img_h = node
                            .attribute("height")
                            .and_then(parse_length_user_units)
                            .unwrap_or(root_uu_h);
                        let frac_w = ((img_w * sx) / root_uu_w).clamp(1e-6, 100.0);
                        let frac_h = ((img_h * sy) / root_uu_h).clamp(1e-6, 100.0);
                        embedded_rasters.push(px);
                        embedded_raster_boxes.push(EmbeddedRasterBox {
                            px,
                            frac_w,
                            frac_h,
                        });
                    }
                }
            }
        }

        let children: Vec<_> = node.children().filter(|c| c.is_element()).collect();
        for child in children.into_iter().rev() {
            stack.push((child, sx, sy, next_in_defs));
        }
    }

    // Conservatively inspect any complex/unmatched `<style>` rules at `ctm_min = 1.0`.
    for rule in &style_rules {
        if !rule.matched_any {
            for (k, v) in &rule.props {
                record_prop(k, v, 1.0);
            }
        }
    }

    colors.sort();
    colors.dedup();
    families.sort();
    families.dedup();

    Some(LinkedArt {
        min_font_pt: min_font,
        families,
        missing_glyphs,
        colors,
        min_stroke_pt: min_stroke,
        embedded_rasters,
        embedded_raster_boxes,
    })
}
