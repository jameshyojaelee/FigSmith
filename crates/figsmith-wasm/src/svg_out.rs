//! Display list → standalone physical-size SVG (`width="Wmm"`, `viewBox="0 0 W H"`).
//!
//! Text stays live `<text>`/`<tspan>` (editable Type-42 text in PDF), icons and SVG media are
//! re-sanitized through the `figsmith-svg` firewall before inlining, PNG media is embedded as a
//! lossless `data:` URI. Nothing remote is ever referenced.

use std::fmt::Write as _;

use figsmith_core::bio_typeset::sub_sup_metrics;
use figsmith_core::figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
use figsmith_core::schema::{Baseline, FigSmithDocV1, HashHex, Mime, TextAlign, MM_PER_PT};

use crate::display::{Clip, DisplayList, Ink, Item, PathPrim, TextPrim};
use crate::geom::{base64, esc, num, svg_d, svg_matrix};
use crate::recolor::{recolor_svg, RecolorSpec};

/// Byte lookup for content-addressed icons and media.
pub trait AssetSource {
    fn icon_svg(&self, digest: &HashHex) -> Option<&[u8]>;
    fn media(&self, digest: &HashHex) -> Option<&[u8]>;
    /// Glyph outlines of an SVG `<text>` fragment, or `None` without fonts.
    fn outline_text(&self, _text: &str) -> Option<String> {
        None
    }
}

/// Font stack written into every `<text>`: bundled Arimo, then STIX Two Math fallback.
pub const FONT_FAMILY: &str = "Arimo, 'STIX Two Math'";

/// Sanitize a linked SVG panel (allowing firewall-sanitized embedded rasters for `osi.panel.svg-raster/1`).
pub fn prepare_media_svg(bytes: &[u8]) -> Option<String> {
    let text = std::str::from_utf8(bytes).ok()?;
    let cfg = FirewallConfig {
        allow_embedded_raster: true,
        max_raw_bytes: 48 * 1024 * 1024,
        ..FirewallConfig::default()
    };
    Some(sanitize_and_validate(text, &cfg).ok()?.clean_xml)
}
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

/// `url(#id)` references with `prefix` inserted; other URLs are kept. The quote may be a literal
/// or, inside an attribute, a character reference.
fn scope_urls(s: &str, prefix: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut rest = s;
    while let Some(at) = rest.find("url(") {
        let (head, tail) = rest.split_at(at + 4);
        out.push_str(head);
        let mut target = tail.trim_start();
        for quote in ["\"", "'", "&quot;", "&apos;", "&#34;", "&#39;"] {
            target = target.strip_prefix(quote).unwrap_or(target);
        }
        let target = target.trim_start();
        out.push_str(&tail[..tail.len() - target.len()]);
        rest = match target.strip_prefix('#') {
            Some(id) => {
                out.push('#');
                out.push_str(prefix);
                id
            }
            None => target,
        };
    }
    out.push_str(rest);
    out
}

/// Style sheet with every `#id` selector and `url(#id)` prefixed (comments are dropped). Hex
/// colors only occur in declarations, so they are never mistaken for selectors.
fn scope_css(css: &str, prefix: &str) -> String {
    let mut plain = String::with_capacity(css.len());
    let mut rest = css;
    while let Some((head, tail)) = rest.split_once("/*") {
        plain.push_str(head);
        rest = tail.split_once("*/").map_or("", |(_, t)| t);
    }
    plain.push_str(rest);
    // Rule preludes are the pieces that end in an opening brace.
    plain
        .split_inclusive(['{', '}', ';'])
        .map(|part| match part.ends_with('{') {
            true => part.replace('#', &format!("#{prefix}")),
            false => scope_urls(part, prefix),
        })
        .collect()
}

/// Prefix every ID of a sanitized SVG document and every internal reference to one: `url(#…)`,
/// `href`/`xlink:href`, ARIA ID lists and `<style>` rules. Text content is never touched.
fn scope_ids(svg: &str, prefix: &str) -> String {
    let mut out = String::with_capacity(svg.len() + 64);
    let mut rest = svg;
    let mut in_style = false;
    while let Some(lt) = rest.find('<') {
        let (text, tag) = rest.split_at(lt);
        out.push_str(&if in_style { scope_css(text, prefix) } else { text.to_owned() });
        in_style = false;
        // Declarations, comments and CDATA pass through; attributes may contain a raw `>`.
        let special = [("<!--", "-->"), ("<![CDATA[", "]]>"), ("<?", "?>"), ("</", ">"), ("<!", ">")];
        if let Some((_, close)) = special.iter().find(|(open, _)| tag.starts_with(open)) {
            let end = tag.find(close).map_or(tag.len(), |e| e + close.len());
            out.push_str(&tag[..end]);
            rest = &tag[end..];
            continue;
        }
        let name_end = tag[1..]
            .find(|c: char| c.is_whitespace() || c == '>' || c == '/')
            .map_or(tag.len(), |e| e + 1);
        let is_style = &tag[1..name_end] == "style";
        out.push_str(&tag[..name_end]);
        rest = &tag[name_end..];
        loop {
            let Some(at) = rest.find(['>', '"', '\'']) else {
                out.push_str(rest);
                return out;
            };
            let quote = rest.as_bytes()[at] as char;
            if quote == '>' {
                in_style = is_style && !rest[..at].ends_with('/');
                out.push_str(&rest[..=at]);
                rest = &rest[at + 1..];
                break;
            }
            let name = rest[..at].trim_end().trim_end_matches('=').trim();
            out.push_str(&rest[..=at]);
            let after = &rest[at + 1..];
            let end = after.find(quote).unwrap_or(after.len());
            let value = &after[..end];
            match name {
                "id" => {
                    out.push_str(prefix);
                    out.push_str(value);
                }
                "href" | "xlink:href" if value.trim_start().starts_with('#') => {
                    out.push('#');
                    out.push_str(prefix);
                    out.push_str(&value.trim_start()[1..]);
                }
                "aria-labelledby" | "aria-describedby" => {
                    let ids: Vec<String> =
                        value.split_whitespace().map(|i| format!("{prefix}{i}")).collect();
                    out.push_str(&ids.join(" "));
                }
                _ => out.push_str(&scope_urls(value, prefix)),
            }
            rest = &after[end..];
            if let Some(tail) = rest.strip_prefix(quote) {
                out.push(quote);
                rest = tail;
            }
        }
    }
    out.push_str(rest);
    out
}

/// Find the byte offset of the closing `>` of an XML start tag, ignoring `>` inside quoted
/// attribute values (`"..."` or `'...'`).
fn find_tag_close(s: &str) -> Option<usize> {
    let bytes = s.as_bytes();
    let mut i = 0;
    let mut quote: Option<u8> = None;
    while i < bytes.len() {
        let b = bytes[i];
        match quote {
            Some(q) if b == q => quote = None,
            Some(_) => {}
            None if b == b'"' || b == b'\'' => quote = Some(b),
            None if b == b'>' => return Some(i),
            None => {}
        }
        i += 1;
    }
    None
}

/// Re-root a sanitized SVG document so it fills the local box `(0,0,w,h)` while preserving
/// isotropic aspect ratio (`preserveAspectRatio="xMidYMid meet"`). `prefix` must be unique per
/// instance: it keeps the document's IDs apart from every other one on the page.
pub fn nest_svg(svg: &str, w: f64, h: f64, prefix: &str) -> Option<String> {
    let svg = &scope_ids(svg, prefix);
    let start = svg.find("<svg")?;
    let close = find_tag_close(&svg[start..])? + start;
    let self_closing = svg[..close].trim_end().ends_with('/');
    let body_end = if self_closing {
        svg[..close].trim_end().len() - 1
    } else {
        close
    };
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
        "<svg x=\"0\" y=\"0\" width=\"{}\" height=\"{}\" preserveAspectRatio=\"xMidYMid meet\"",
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

/// Preserve authored `motion_hooks` (`data-motion-key`, `data-motion-role`, optional
/// `data-origin`, and `pathLength="1"` for `"flow"` / `"reveal"` roles) in clean SVG after
/// `usvg` normalization strips custom `data-*` attributes.
///
/// Uses quote-aware, depth-tracked XML scanning (never naive `find("</g>")`) and prefers
/// stroked `<path>` elements over fill-only shapes when attaching `pathLength="1"`.
pub fn inject_motion_hooks(svg: &str, doc: &FigSmithDocV1) -> String {
    let Some(hooks) = &doc.motion_hooks else {
        return svg.to_owned();
    };
    if hooks.is_empty() {
        return svg.to_owned();
    }
    let mut out = svg.to_owned();
    for (nid, hook) in hooks {
        let needle = format!("id=\"{}\"", esc(nid.as_str()));
        let Some((tag_start, tag_end, id_end)) = find_element_with_attr(&out, &needle) else {
            continue;
        };
        let mut extra = String::new();
        let existing_tag = &out[tag_start..tag_end];
        if !existing_tag.contains("data-motion-key=") {
            let _ = write!(extra, " data-motion-key=\"{}\"", esc(&hook.key));
        }
        if !existing_tag.contains("data-motion-role=") {
            let _ = write!(extra, " data-motion-role=\"{}\"", esc(&hook.role));
        }
        if let Some([ox, oy]) = hook.origin_mm {
            if !existing_tag.contains("data-origin=") {
                let _ = write!(extra, " data-origin=\"{},{}\"", num(ox), num(oy));
            }
        }
        let mut shift = 0usize;
        if !extra.is_empty() {
            out.insert_str(id_end, &extra);
            shift = extra.len();
        }
        let new_tag_end = tag_end + shift;

        if matches!(hook.role.as_str(), "flow" | "reveal") {
            let tag_slice = &out[tag_start..new_tag_end];
            let is_path_self = tag_slice.starts_with("<path")
                && tag_slice
                    .as_bytes()
                    .get(5)
                    .is_some_and(|b| b.is_ascii_whitespace() || *b == b'/' || *b == b'>');
            if is_path_self {
                if !tag_slice.contains("pathLength=") {
                    out.insert_str(id_end + shift, " pathLength=\"1\"");
                }
            } else if !tag_slice.trim_end().ends_with("/>") {
                // Depth-track from after this start tag to its matching closing tag.
                if let Some(subtree_end) = find_matching_close(&out, new_tag_end + 1) {
                    if let Some(insert_pos) =
                        find_target_path_in_subtree(&out, new_tag_end + 1, subtree_end)
                    {
                        out.insert_str(insert_pos, " pathLength=\"1\"");
                    }
                }
            }
        }
    }
    out
}

/// Locate the element start tag containing `attr_needle` (outside text content & comments).
/// Returns `(tag_start, tag_close_gt, attr_needle_end)`.
fn find_element_with_attr(svg: &str, attr_needle: &str) -> Option<(usize, usize, usize)> {
    let mut pos = 0usize;
    while pos < svg.len() {
        let rel_lt = svg[pos..].find('<')?;
        let tag_start = pos + rel_lt;
        let tail = &svg[tag_start..];
        if tail.starts_with("<!--") {
            pos = tail.find("-->").map_or(svg.len(), |e| tag_start + e + 3);
            continue;
        }
        if tail.starts_with("<![CDATA[") {
            pos = tail.find("]]>").map_or(svg.len(), |e| tag_start + e + 3);
            continue;
        }
        if tail.starts_with("<?") {
            pos = tail.find("?>").map_or(svg.len(), |e| tag_start + e + 2);
            continue;
        }
        let close_rel = find_tag_close(tail)?;
        let tag_end = tag_start + close_rel;
        if !tail.starts_with("</") && !tail.starts_with("<!") {
            if let Some(rel_attr) = find_attr_in_tag(&svg[tag_start..tag_end], attr_needle) {
                return Some((tag_start, tag_end, tag_start + rel_attr + attr_needle.len()));
            }
        }
        pos = tag_end + 1;
    }
    None
}

/// Match `attr_needle` (e.g. `id="foo"`) as a standalone attribute name/value inside one start tag.
fn find_attr_in_tag(tag: &str, attr_needle: &str) -> Option<usize> {
    let mut search = 0usize;
    while let Some(rel) = tag[search..].find(attr_needle) {
        let idx = search + rel;
        let prev_ok = idx > 0 && tag.as_bytes()[idx - 1].is_ascii_whitespace();
        let next_idx = idx + attr_needle.len();
        let next_ok = next_idx == tag.len()
            || tag.as_bytes()[next_idx].is_ascii_whitespace()
            || tag.as_bytes()[next_idx] == b'/';
        if prev_ok && next_ok {
            return Some(idx);
        }
        search = idx + 1;
    }
    None
}

/// Find the byte offset of the matching closing tag for an open container whose body begins at `start`.
fn find_matching_close(svg: &str, start: usize) -> Option<usize> {
    let mut depth = 1usize;
    let mut pos = start;
    while pos < svg.len() {
        let rel_lt = svg[pos..].find('<')?;
        let tag_start = pos + rel_lt;
        let tail = &svg[tag_start..];
        if tail.starts_with("<!--") {
            pos = tail.find("-->").map_or(svg.len(), |e| tag_start + e + 3);
            continue;
        }
        if tail.starts_with("<![CDATA[") {
            pos = tail.find("]]>").map_or(svg.len(), |e| tag_start + e + 3);
            continue;
        }
        if tail.starts_with("<?") || tail.starts_with("<!") {
            let close_rel = find_tag_close(tail)?;
            pos = tag_start + close_rel + 1;
            continue;
        }
        let close_rel = find_tag_close(tail)?;
        let tag_end = tag_start + close_rel;
        if tail.starts_with("</") {
            depth -= 1;
            if depth == 0 {
                return Some(tag_start);
            }
        } else if !svg[tag_start..tag_end].trim_end().ends_with('/') {
            depth += 1;
        }
        pos = tag_end + 1;
    }
    None
}

/// Find the insertion position right after `<path` for `pathLength="1"` inside `[start..end]`,
/// preferring stroked `<path>` elements (`stroke` present and `!= "none"`) over fill-only shapes.
fn find_target_path_in_subtree(svg: &str, start: usize, end: usize) -> Option<usize> {
    let mut first_unstroked: Option<usize> = None;
    let mut pos = start;
    while pos < end {
        let Some(rel_lt) = svg[pos..end].find('<') else {
            break;
        };
        let tag_start = pos + rel_lt;
        let tail = &svg[tag_start..end];
        if tail.starts_with("<!--") {
            pos = tail.find("-->").map_or(end, |e| tag_start + e + 3);
            continue;
        }
        if tail.starts_with("<![CDATA[") {
            pos = tail.find("]]>").map_or(end, |e| tag_start + e + 3);
            continue;
        }
        let Some(close_rel) = find_tag_close(tail) else {
            break;
        };
        let tag_end = tag_start + close_rel;
        if tail.starts_with("<path")
            && tail
                .as_bytes()
                .get(5)
                .is_some_and(|b| b.is_ascii_whitespace())
        {
            let tag_str = &svg[tag_start..tag_end];
            if !tag_str.contains("pathLength=") {
                let parsed = attrs(&tag_str[5..]);
                let has_stroke = parsed
                    .iter()
                    .find(|(k, _)| k == "stroke")
                    .is_some_and(|(_, v)| !v.trim().eq_ignore_ascii_case("none"));
                if has_stroke {
                    return Some(tag_start + 5);
                }
                if first_unstroked.is_none() {
                    first_unstroked = Some(tag_start + 5);
                }
            }
        }
        pos = tag_end + 1;
    }
    first_unstroked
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

fn write_path(
    s: &mut String,
    m: &figsmith_core::spatial::Affine,
    p: &PathPrim,
    paint_n: &mut usize,
    flow_path_length: bool,
) {
    let paint = p.rich.as_ref().map(|r| {
        *paint_n += 1;
        let id = format!("fs-paint-{paint_n}");
        let _ = writeln!(s, "<defs>{}</defs>", r.def_svg(&id, m));
        id
    });
    let _ = write!(s, "<path transform=\"{}\" d=\"{}\"", svg_matrix(m), svg_d(&p.segs));
    if flow_path_length && p.stroke.is_some() {
        s.push_str(" pathLength=\"1\"");
    }
    match paint {
        Some(id) => {
            let _ = write!(s, " fill=\"url(#{id})\"");
        }
        None => ink_attrs(s, "fill", &p.fill),
    }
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

/// `font-family` stack: the requested family ahead of the bundled pair.
fn font_stack(family: Option<&str>) -> String {
    match family {
        Some(f) if f != "Arimo" => format!("'{f}', {FONT_FAMILY}"),
        _ => FONT_FAMILY.to_owned(),
    }
}

/// One `<text>` with absolutely positioned line tspans (§8: "SVG uses physical mm and
/// positioned tspans"), or a `<textPath>` along a guide defined as `path_id`.
pub fn text_element(t: &TextPrim, path_id: &str) -> String {
    let anchor = match t.align {
        TextAlign::Left => "start",
        TextAlign::Center => "middle",
        TextAlign::Right => "end",
    };
    let style = &t.style;
    let mut s = String::new();
    if let Some((segs, _)) = &style.path {
        let _ = write!(
            s,
            "<defs><path id=\"{path_id}\" d=\"{}\"/></defs>",
            svg_d(segs)
        );
    }
    let _ = write!(
        s,
        "<text font-family=\"{}\" font-size=\"{}\" text-anchor=\"{}\"",
        esc(&font_stack(style.family.as_deref())),
        num(t.size),
        anchor
    );
    if style.spacing != 0.0 {
        let _ = write!(s, " letter-spacing=\"{}\"", num(style.spacing * t.size));
    }
    if let Some((hex, w)) = &style.halo {
        // `data-halo` lets writers for hosts without `paint-order` split the element.
        let _ = write!(
            s,
            " stroke=\"{hex}\" stroke-width=\"{}\" stroke-linejoin=\"round\" paint-order=\"stroke fill\" data-halo=\"true\"",
            num(*w)
        );
    }
    s.push_str(" xml:space=\"preserve\">");
    if let Some((_, offset)) = &style.path {
        let _ = write!(
            s,
            "<textPath href=\"#{path_id}\" startOffset=\"{}%\">",
            num(offset * 100.0)
        );
    }
    for (i, line) in t.lines.iter().enumerate() {
        let y = t.at[1] + i as f64 * style.line_height * t.size;
        let mut positioned = false;
        let mut cur_shift = 0.0_f64;
        for r in line {
            if r.text.is_empty() {
                continue;
            }
            s.push_str("<tspan");
            if !positioned && style.path.is_none() {
                let _ = write!(s, " x=\"{}\" y=\"{}\"", num(t.at[0]), num(y));
                positioned = true;
            }
            if r.bold {
                s.push_str(" font-weight=\"bold\"");
            }
            if r.italic {
                s.push_str(" font-style=\"italic\"");
            }
            let shift_mm = if r.baseline != Baseline::Normal {
                let metrics = sub_sup_metrics(r.baseline, t.size / MM_PER_PT);
                let sub_size_mm = metrics.font_size_pt * MM_PER_PT;
                let _ = write!(s, " font-size=\"{}\"", num(sub_size_mm));
                let ls_total = style.spacing + metrics.letter_spacing_em;
                if ls_total.abs() > 1e-9 {
                    let _ = write!(s, " letter-spacing=\"{}\"", num(ls_total * sub_size_mm));
                }
                metrics.baseline_shift_mm
            } else {
                0.0
            };
            if style.path.is_some() {
                if shift_mm.abs() > 1e-6 {
                    let _ = write!(s, " baseline-shift=\"{}\"", num(-shift_mm));
                }
            } else {
                let dy = shift_mm - cur_shift;
                cur_shift = shift_mm;
                if dy.abs() > 1e-6 {
                    let _ = write!(s, " dy=\"{}\"", num(dy));
                }
            }
            let _ = write!(s, " fill=\"{}\">{}</tspan>", r.fill, esc(&r.text));
        }
    }
    if style.path.is_some() {
        s.push_str("</textPath>");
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
    let b = if dl.bleed_mm.is_finite() && dl.bleed_mm > 0.0 {
        dl.bleed_mm
    } else {
        0.0
    };
    if b > 0.0 {
        let total_w = dl.width_mm + 2.0 * b;
        let total_h = dl.height_mm + 2.0 * b;
        let _ = writeln!(
            s,
            "<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink=\"http://www.w3.org/1999/xlink\" version=\"1.1\" width=\"{tw}mm\" height=\"{th}mm\" viewBox=\"{bx} {by} {tw} {th}\">",
            tw = num(total_w),
            th = num(total_h),
            bx = num(-b),
            by = num(-b),
        );
        let _ = writeln!(
            s,
            "<rect x=\"{}\" y=\"{}\" width=\"{}\" height=\"{}\" fill=\"{}\"/>",
            num(-b),
            num(-b),
            num(total_w),
            num(total_h),
            dl.background
        );
    } else {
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
    }
    let mut clip_n = 0usize;
    let mut paint_n = 0usize;
    let mut path_n = 0usize;
    let mut motion_flow_stack: Vec<bool> = Vec::new();
    // Instances of embedded SVG, icons and media alike.
    let mut nest_n = 0usize;
    let mut nest = |svg: String, w: f64, h: f64| {
        nest_n += 1;
        nest_svg(&svg, w, h, &format!("fs-i{nest_n}-"))
    };
    for it in &dl.items {
        match it {
            Item::Push {
                opacity,
                clip,
                blend,
            } => {
                if let Some(clip) = clip {
                    clip_n += 1;
                    let (d, rule) = match clip {
                        Clip::Polygon(poly) => (svg_d(&crate::geom::polyline(poly, true)), ""),
                        Clip::Path { segs, evenodd } => (
                            svg_d(segs),
                            if *evenodd { " clip-rule=\"evenodd\"" } else { "" },
                        ),
                    };
                    // World-space clip region defined just before its group.
                    let _ = write!(
                        s,
                        "<defs><clipPath id=\"fs-clip-{clip_n}\" clipPathUnits=\"userSpaceOnUse\"><path d=\"{d}\"{rule}/></clipPath></defs>\n<g clip-path=\"url(#fs-clip-{clip_n})\""
                    );
                } else {
                    s.push_str("<g");
                }
                if *opacity < 1.0 {
                    let _ = write!(s, " opacity=\"{}\"", num(*opacity));
                }
                if let Some(b) = blend {
                    let _ = write!(s, " style=\"mix-blend-mode:{}\"", b.as_str());
                }
                s.push_str(">\n");
            }
            Item::Pop => s.push_str("</g>\n"),
            Item::MotionStart { id, hook } => {
                let _ = write!(
                    s,
                    "<g id=\"{}\" data-motion-key=\"{}\" data-motion-role=\"{}\"",
                    esc(id.as_str()),
                    esc(&hook.key),
                    esc(&hook.role)
                );
                if let Some([ox, oy]) = hook.origin_mm {
                    let _ = write!(s, " data-origin=\"{},{}\"", num(ox), num(oy));
                }
                s.push_str(">\n");
                motion_flow_stack.push(matches!(hook.role.as_str(), "flow" | "reveal"));
            }
            Item::MotionEnd => {
                motion_flow_stack.pop();
                s.push_str("</g>\n");
            }
            Item::Path { m, p, .. } => {
                let in_flow = motion_flow_stack.iter().any(|&v| v);
                write_path(&mut s, m, p, &mut paint_n, in_flow);
            }
            Item::Text { m, t, .. } => {
                if t.style.path.is_some() {
                    path_n += 1;
                }
                let live = text_element(t, &format!("fs-textpath-{path_n}"));
                let markup = match t.style.outlined {
                    true => assets.outline_text(&live).unwrap_or(live),
                    false => live,
                };
                let _ = writeln!(s, "<g transform=\"{}\">{markup}</g>", svg_matrix(m));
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
                    .and_then(|svg| nest(svg, *w, *h));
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
                    Some((b, Mime::Svg)) => match prepare_media_svg(b).and_then(|x| nest(x, *w, *h)) {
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

#[cfg(test)]
mod tests {
    use super::*;
    use figsmith_core::schema::id;
    use figsmith_core::sha256_hex;
    use figsmith_core::spatial::Affine;

    const ICON: &str = r##"<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" id="root" viewBox="0 0 10 10"><style>#a, rect#b { fill: #abcdef; stroke: url(#a) }</style><defs><linearGradient id="a"><stop offset="0" stop-color="#ff0000"/></linearGradient><clipPath id="fs-clip-1"><rect id="b" width="10" height="10"/></clipPath></defs><g clip-path="url('#fs-clip-1')"><use xlink:href="#b" style="fill:url(#a)"/><text>id="a" url(#a)</text></g></svg>"##;

    struct One(HashHex);
    impl AssetSource for One {
        fn icon_svg(&self, d: &HashHex) -> Option<&[u8]> {
            (*d == self.0).then_some(ICON.as_bytes())
        }
        fn media(&self, d: &HashHex) -> Option<&[u8]> {
            self.icon_svg(d)
        }
    }

    #[test]
    fn scoping_rewrites_ids_and_references_but_not_colors_or_text() {
        let s = scope_ids(ICON, "p-");
        for want in [
            r#"id="p-root""#,
            "#p-a, rect#p-b { fill: #abcdef; stroke: url(#p-a) }",
            r#"<linearGradient id="p-a">"#,
            r##"stop-color="#ff0000""##,
            r#"clip-path="url('#p-fs-clip-1')""#,
            r##"xlink:href="#p-b" style="fill:url(#p-a)""##,
            r#"<text>id="a" url(#a)</text>"#,
        ] {
            assert!(s.contains(want), "{want} missing in {s}");
        }
        assert_eq!(scope_ids(&s, ""), s, "an empty prefix is the identity");
        assert_eq!(scope_urls("url(&quot;#x&quot;) url( '#y' ) url(data:a#b)", "p-"),
            "url(&quot;#p-x&quot;) url( '#p-y' ) url(data:a#b)");
        assert_eq!(scope_css("/* #x{ */#a/* ; */{fill:#abc}@media print{#a{r:1}}", "p-"),
            "#p-a{fill:#abc}@media print{#p-a{r:1}}");
        // Unterminated markup is copied, never looped over or indexed out of range.
        for bad in ["<", "<svg", "<svg id=\"a", "<!-- x", "a<b c='", "<style>#a{", "<style>/* x"] {
            scope_ids(bad, "p-");
        }
    }

    #[test]
    fn style_rules_survive_the_sanitizer_escaping() {
        let raw = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><style>#a &gt; #b { fill: url("#c") } #a &amp; #b { r: 1 }</style><g id="a"><rect id="b" width="1" height="1"/></g><linearGradient id="c"/></svg>"##;
        let clean = prepare_svg(raw.as_bytes(), None).unwrap();
        let nested = nest_svg(&clean, 10.0, 10.0, "p-").unwrap();
        let css = nested.replace("&gt;", ">").replace("&quot;", "\"").replace("&amp;", "&");
        assert!(css.contains("#p-a & #p-b {"), "{nested}");
        assert!(css.contains("#p-a > #p-b { fill: url(\"#p-c\") }"), "{nested}");
    }

    #[test]
    fn nested_documents_never_share_ids_with_each_other_or_the_page() {
        let digest = HashHex::new(sha256_hex(ICON.as_bytes())).unwrap();
        let icon = || Item::Icon {
            id: id("i"),
            m: Affine::IDENTITY,
            w: 10.0,
            h: 10.0,
            digest: Some(digest.clone()),
            recolor: None,
        };
        let square = crate::geom::rect(0.0, 0.0, 10.0, 10.0);
        let dl = DisplayList {
            width_mm: 50.0,
            height_mm: 50.0,
            bleed_mm: 0.0,
            background: "#FFFFFF".into(),
            motion_hooks: std::collections::BTreeMap::new(),
            items: vec![
                Item::Push {
                    opacity: 1.0,
                    clip: Some(Clip::Path { segs: square, evenodd: false }),
                    blend: None,
                },
                icon(),
                icon(),
                Item::Image {
                    id: id("m"),
                    m: Affine::IDENTITY,
                    w: 10.0,
                    h: 10.0,
                    media: Some((digest.clone(), Mime::Svg, None)),
                },
                Item::Pop,
            ],
        };
        let svg = to_svg(&dl, &One(digest.clone()));
        assert_eq!(svg.matches("<svg x=").count(), 3, "{svg}");
        // `<text>` content is escaped, so every match is an attribute.
        let ids: Vec<&str> = svg.split(" id=\"").skip(1).filter_map(|s| s.split('"').next()).collect();
        let unique: std::collections::BTreeSet<&&str> = ids.iter().collect();
        assert_eq!(ids.len(), 3 * 4 + 1);
        assert_eq!(unique.len(), ids.len(), "{ids:?}");
        for n in 1..=3 {
            assert!(svg.contains(&format!("url('#fs-i{n}-fs-clip-1')")), "{svg}");
        }
    }

    #[test]
    fn haloed_text_is_marked_for_writers_without_paint_order() {
        let text = |halo: Option<(String, f64)>| TextPrim {
            lines: Vec::new(),
            size: 4.0,
            align: TextAlign::Left,
            at: [0.0, 0.0],
            style: crate::display::TextStyle {
                halo,
                ..Default::default()
            },
        };
        assert!(text_element(&text(Some(("#FFFFFF".into(), 1.0))), "p").contains(" data-halo=\"true\""));
        assert!(!text_element(&text(None), "p").contains("data-halo"));
    }
}
