//! Byte-for-byte `osi-core::svg_firewall::sanitize_svg` canonicalizer for `osi-handoff-v2`
//! (`osi.panel.svg/1` & `osi.panel.svg-raster/1`) cross-studio `cleanSha256` verification.
//!
//! Matches `OpenScienceInfra/crates/osi-core/src/svg_firewall.rs` 100% character-for-character:
//! - Explicit `<tag ...></tag>` start + end tags (never self-closing `<rect .../>`).
//! - Root `xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"`.
//! - `xlink:href` emitted first on `<use>` / `<image>`.
//! - `<style>` rules (`*`, `tag`, `.class`, `#id`) stably sorted by specificity (0..=3) and
//!   inlined into `style="..."` before inline declarations; `<style>`, `<metadata>`, `<title>`,
//!   `<desc>`, `<script>`, and SMIL animation tags omitted.
//! - `class`, `data-*`, `aria-*`, `on*`, and `-*` vendor attributes stripped as harmless;
//!   unsupported visual elements (`<switch>`, `<foreignObject>`, `<filter>`, `<mask>`, `<pattern>`,
//!   `<marker>`, `<symbol>`, `<textPath>`) and unknown attributes recorded in `dropped_visuals`
//!   so `checked_osi_svg_for_contract` refuses lossy sanitization fail-closed.
//! - Embedded `data:image/png;base64,` and `data:image/jpeg;base64,` validated & metadata-stripped
//!   (with CRC-32, APNG rejection, and pixel stream verification) and pixel dimensions recorded.

use crate::firewall::{sanitize_and_validate, validate_and_strip_png, FirewallConfig};
use roxmltree::{Document, Node, NodeId, ParsingOptions};
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::collections::{BTreeSet, HashMap};
use std::fmt::Write;
use thiserror::Error;

const SVG: &str = "http://www.w3.org/2000/svg";
const XLINK: &str = "http://www.w3.org/1999/xlink";
const XML: &str = "http://www.w3.org/XML/1998/namespace";
const MAX_DEPTH: usize = 128;
const MAX_USE_NODES: usize = 1_000_000;
const MAX_OSI_EMBEDDED_RASTER_BYTES: usize = 16 * 1024 * 1024;

#[derive(Debug, Clone, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct OsiSanitizedSvg {
    pub clean: String,
    pub raw_sha256: String,
    pub clean_sha256: String,
    pub dropped_visuals: Vec<String>,
    pub has_raster: bool,
    pub raster_dimensions: Vec<[u32; 2]>,
    pub stripped_bytes: usize,
    pub had_active_content: bool,
}

impl OsiSanitizedSvg {
    /// Primary embedded raster pixel dimensions (`[width_px, height_px]`), selecting the
    /// largest-area embedded raster when present.
    pub fn primary_raster_px(&self) -> Option<[u32; 2]> {
        self.raster_dimensions
            .iter()
            .copied()
            .max_by_key(|[w, h]| (*w as u64) * (*h as u64))
    }
}

#[derive(Debug, Error, Clone, PartialEq, Eq)]
pub enum OsiSvgError {
    #[error("Invalid or unsupported SVG")]
    InvalidSvg,
    #[error("SVG uses features the firewall cannot keep: {0}")]
    DroppedVisuals(String),
    #[error("SVG embeds pixels; use osi.panel.svg-raster/1")]
    RasterInPureVectorContract,
    #[error("SVG failed secondary security firewall: {0}")]
    SecurityFirewall(String),
}

fn sha256_hex_bytes(bytes: &[u8]) -> String {
    let digest = Sha256::digest(bytes);
    let mut out = String::with_capacity(64);
    for b in digest {
        let _ = write!(&mut out, "{b:02x}");
    }
    out
}

fn escape(text: &str) -> String {
    text.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
}

#[rustfmt::skip]
const ATTRIBUTES: &[&str] = &[
    "viewBox", "preserveAspectRatio", "width", "height", "x", "y", "dx", "dy", "x1", "y1", "x2",
    "y2", "cx", "cy", "r", "rx", "ry", "fx", "fy", "fr", "points", "d", "transform", "fill",
    "opacity", "stroke", "stroke-width", "stroke-opacity", "fill-opacity", "fill-rule",
    "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "stroke-dasharray",
    "stroke-dashoffset", "font-size", "font-family", "font-style", "font-weight", "font-stretch",
    "font-variant", "text-anchor", "dominant-baseline", "alignment-baseline", "baseline-shift",
    "letter-spacing", "word-spacing", "text-decoration", "textLength", "lengthAdjust", "rotate",
    "writing-mode", "offset", "stop-color", "stop-opacity", "gradientUnits", "gradientTransform",
    "spreadMethod", "clip-path", "clip-rule", "clipPathUnits", "color", "display", "visibility",
    "overflow", "paint-order", "vector-effect", "shape-rendering", "text-rendering",
    "image-rendering",
];

#[rustfmt::skip]
const CSS_ONLY: &[&str] = &[
    "font", "line-height", "white-space", "mix-blend-mode", "isolation", "font-variant-numeric",
    "font-feature-settings", "font-kerning", "text-transform", "background", "background-color",
];

#[rustfmt::skip]
const HARMLESS: &[&str] = &[
    "id", "class", "role", "version", "baseProfile", "lang", "tabindex", "focusable", "cursor",
    "pointer-events", "user-select", "transition", "enable-background", "zoomAndPan",
    "contentScriptType", "contentStyleType", "shape-inside", "stroke-dashadjust",
];

fn harmless(name: &str, value: &str) -> bool {
    HARMLESS.contains(&name)
        || ["on", "data-", "aria-", "-"]
            .iter()
            .any(|p| name.starts_with(p))
        || (matches!(name, "filter" | "mask" | "marker") || name.starts_with("marker-"))
            && value == "none"
}

#[rustfmt::skip]
const ELEMENTS: &[&str] = &[
    "svg", "g", "defs", "path", "rect", "line", "circle", "ellipse", "polygon", "polyline",
    "text", "tspan", "clipPath", "linearGradient", "radialGradient", "stop", "use", "image",
];

#[rustfmt::skip]
const NON_VISUAL: &[&str] = &[
    "script", "metadata", "title", "desc", "style", "animate", "animateTransform",
    "animateMotion", "animateColor", "set", "handler",
];

#[rustfmt::skip]
const UNSUPPORTED_ELEMENTS: &[&str] = &[
    "switch", "foreignObject", "filter", "mask", "pattern", "marker", "symbol", "textPath",
];

fn local_id(id: &str) -> bool {
    !id.is_empty()
        && id
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, '_' | '-' | '.'))
}

/// Exact match for `^url\(#([A-Za-z0-9_.-]+)\)( none)?$`.
fn is_paint_url_ref(value: &str) -> bool {
    let Some(rest) = value.strip_prefix("url(#") else {
        return false;
    };
    let (id_part, ok_suffix) = if let Some(id_only) = rest.strip_suffix(") none") {
        (id_only, true)
    } else if let Some(id_only) = rest.strip_suffix(')') {
        (id_only, true)
    } else {
        ("", false)
    };
    ok_suffix && local_id(id_part)
}

/// Exact match for `^(rgba?|hsla?)\([0-9 ,.%]+\)$` on already-lowercased `lower`.
fn is_css_color_fn(lower: &str) -> bool {
    let args = lower
        .strip_prefix("rgba(")
        .or_else(|| lower.strip_prefix("rgb("))
        .or_else(|| lower.strip_prefix("hsla("))
        .or_else(|| lower.strip_prefix("hsl("));
    let Some(rest) = args else {
        return false;
    };
    let Some(inner) = rest.strip_suffix(')') else {
        return false;
    };
    !inner.is_empty()
        && inner
            .bytes()
            .all(|b| b.is_ascii_digit() || matches!(b, b' ' | b',' | b'.' | b'%'))
}

fn safe_value(name: &str, value: &str) -> bool {
    if value.contains(['\\', ':', ';', '@', '!', '<', '{', '}'])
        || value.chars().any(char::is_control)
        || value.contains("/*")
        || (value.contains('/') && name != "font")
        || !value.matches('"').count().is_multiple_of(2)
        || !value.matches('\'').count().is_multiple_of(2)
    {
        return false;
    }
    if is_paint_url_ref(value) {
        return matches!(name, "fill" | "stroke" | "clip-path");
    }
    let lower = value.to_ascii_lowercase();
    if lower.contains("url") || lower.contains("expression") {
        return false;
    }
    !value.contains(['(', ')'])
        || matches!(name, "transform" | "gradientTransform")
        || is_css_color_fn(&lower)
}

fn declarations(css: &str, dropped: &mut BTreeSet<String>) -> Vec<String> {
    let mut kept = Vec::new();
    for item in css.split(';').map(str::trim).filter(|s| !s.is_empty()) {
        let Some((name, value)) = item.split_once(':') else {
            dropped.insert("style".into());
            continue;
        };
        let name = name.trim().to_ascii_lowercase();
        let value = value.split_whitespace().collect::<Vec<_>>().join(" ");
        if (ATTRIBUTES.contains(&name.as_str()) || CSS_ONLY.contains(&name.as_str()))
            && safe_value(&name, &value)
        {
            kept.push(format!("{name}: {value}"));
        } else if !harmless(&name, &value) {
            dropped.insert("style".into());
        }
    }
    kept
}

struct Rule<'a> {
    selector: &'a str,
    css: Vec<String>,
}

impl Rule<'_> {
    /// 0 universal, 1 element, 2 class, 3 id.
    fn specificity(&self) -> usize {
        match self.selector.as_bytes()[0] {
            b'*' => 0,
            b'.' => 2,
            b'#' => 3,
            _ => 1,
        }
    }

    fn matches(&self, node: Node<'_, '_>) -> bool {
        match self.specificity() {
            0 => true,
            2 => node
                .attribute("class")
                .is_some_and(|c| c.split_ascii_whitespace().any(|c| c == &self.selector[1..])),
            3 => node.attribute("id") == Some(&self.selector[1..]),
            _ => node.tag_name().name() == self.selector,
        }
    }
}

/// Exact match for `^(\*|[.#]?[A-Za-z][A-Za-z0-9_-]*)$`.
fn is_simple_css_selector(sel: &str) -> bool {
    if sel == "*" {
        return true;
    }
    let rest = sel
        .strip_prefix('.')
        .or_else(|| sel.strip_prefix('#'))
        .unwrap_or(sel);
    let mut chars = rest.chars();
    let Some(first) = chars.next() else {
        return false;
    };
    first.is_ascii_alphabetic()
        && chars.all(|c| c.is_ascii_alphanumeric() || matches!(c, '_' | '-'))
}

/// Contiguous `\s*([^{}]+)\{([^{}]*)\}\s*` parser matching `osi-core::stylesheet` exactly.
fn stylesheet<'a>(css: &'a str, rules: &mut Vec<Rule<'a>>, dropped: &mut BTreeSet<String>) {
    let mut pos = 0usize;
    while pos < css.len() {
        let rest = &css[pos..];
        let ws_lead = rest.len() - rest.trim_start().len();
        let after_ws = &rest[ws_lead..];
        if after_ws.is_empty() {
            pos = css.len();
            break;
        }
        let Some(open_rel) = after_ws.find('{') else {
            break;
        };
        let sel_part = &after_ws[..open_rel];
        if sel_part.is_empty() || sel_part.contains('}') {
            break;
        }
        let after_open = &after_ws[open_rel + 1..];
        let Some(close_rel) = after_open.find('}') else {
            break;
        };
        let body_part = &after_open[..close_rel];
        if body_part.contains('{') {
            break;
        }
        let after_close = &after_open[close_rel + 1..];
        let ws_trail = after_close.len() - after_close.trim_start().len();

        let body = declarations(body_part, dropped);
        for selector in sel_part.split(',').map(str::trim) {
            if is_simple_css_selector(selector) {
                rules.push(Rule {
                    selector,
                    css: body.clone(),
                });
            } else {
                dropped.insert("style".into());
            }
        }
        pos += ws_lead + open_rel + 1 + close_rel + 1 + ws_trail;
    }
    if !css[pos..].trim().is_empty() {
        dropped.insert("style".into());
    }
}

struct Writer<'a, 'i> {
    out: String,
    dropped: BTreeSet<String>,
    rules: Vec<Rule<'a>>,
    ids: HashMap<&'a str, Node<'a, 'i>>,
    duplicate_ids: BTreeSet<&'a str>,
    use_cost: HashMap<NodeId, usize>,
    use_nodes: usize,
    has_raster: bool,
    raster_dimensions: Vec<[u32; 2]>,
    stripped_bytes: usize,
}

fn expansion(target: Node<'_, '_>) -> usize {
    let mut count = 0;
    for node in target.descendants().filter(Node::is_element) {
        if node.tag_name().name() == "use" {
            return 0;
        }
        count += 1;
    }
    count
}

fn decode_base64_std(input: &str) -> Option<Vec<u8>> {
    let bytes = input.as_bytes();
    if bytes.is_empty() || !bytes.len().is_multiple_of(4) {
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
    let mut out = Vec::with_capacity((bytes.len() / 4) * 3);
    for (idx, chunk) in bytes.as_chunks::<4>().0.iter().enumerate() {
        let is_last = idx + 1 == bytes.len() / 4;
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

fn encode_base64_std(bytes: &[u8]) -> String {
    const TABLE: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity(bytes.len().div_ceil(3) * 4);
    for chunk in bytes.chunks(3) {
        let b0 = chunk[0];
        let b1 = chunk.get(1).copied().unwrap_or(0);
        let b2 = chunk.get(2).copied().unwrap_or(0);
        out.push(TABLE[(b0 >> 2) as usize] as char);
        out.push(TABLE[(((b0 & 0x03) << 4) | (b1 >> 4)) as usize] as char);
        if chunk.len() > 1 {
            out.push(TABLE[(((b1 & 0x0f) << 2) | (b2 >> 6)) as usize] as char);
        } else {
            out.push('=');
        }
        if chunk.len() > 2 {
            out.push(TABLE[(b2 & 0x3f) as usize] as char);
        } else {
            out.push('=');
        }
    }
    out
}

fn sanitize_png_bytes(bytes: &[u8]) -> Option<(Vec<u8>, [u32; 2])> {
    if bytes.len() > MAX_OSI_EMBEDDED_RASTER_BYTES || bytes.len() < 33 {
        return None;
    }
    let stripped = validate_and_strip_png(bytes).ok()?;
    let w = u32::from_be_bytes([stripped[16], stripped[17], stripped[18], stripped[19]]);
    let h = u32::from_be_bytes([stripped[20], stripped[21], stripped[22], stripped[23]]);
    let bit_depth = stripped[24] as u64;
    let color_type = stripped[25];
    let spp: u64 = match (color_type, bit_depth) {
        (0, 1 | 2 | 4 | 8 | 16) => 1,
        (2, 8 | 16) => 3,
        (3, 1 | 2 | 4 | 8) => 1,
        (4, 8 | 16) => 2,
        (6, 8 | 16) => 4,
        _ => return None,
    };
    if w == 0 || h == 0 {
        return None;
    }
    // Bound decoded scanline buffer bytes (including 1 filter byte per row) to <= 32 MiB,
    // matching osi-core and FlowCyto (blocks 16-bit RGBA decompression bombs).
    let bits_per_row = (w as u64).checked_mul(spp)?.checked_mul(bit_depth)?;
    let row_bytes = bits_per_row.div_ceil(8).checked_add(1)?;
    let decoded_bytes = row_bytes.checked_mul(h as u64)?;
    if decoded_bytes > 32 * 1024 * 1024 {
        return None;
    }
    Some((stripped, [w, h]))
}

fn sanitize_jpeg_bytes(bytes: &[u8]) -> Option<(Vec<u8>, [u32; 2])> {
    if bytes.len() > MAX_OSI_EMBEDDED_RASTER_BYTES
        || bytes.len() < 4
        || !bytes.starts_with(b"\xff\xd8")
    {
        return None;
    }
    let mut out = Vec::with_capacity(bytes.len());
    out.extend_from_slice(b"\xff\xd8");
    let mut pos = 2usize;
    let mut saw_sof = false;
    let mut saw_sos = false;
    let mut dims = [0u32, 0u32];

    while pos < bytes.len() {
        if bytes[pos] != 0xff {
            return None;
        }
        while pos < bytes.len() && bytes[pos] == 0xff {
            pos += 1;
        }
        if pos >= bytes.len() {
            return None;
        }
        let marker = bytes[pos];
        pos += 1;
        if marker == 0x00 || marker == 0xd8 {
            return None;
        }
        if marker == 0xd9 {
            if !saw_sof || !saw_sos || pos != bytes.len() || dims[0] == 0 || dims[1] == 0 {
                return None;
            }
            out.extend_from_slice(b"\xff\xd9");
            return Some((out, dims));
        }
        if matches!(marker, 0xd0..=0xd7 | 0x01) {
            out.push(0xff);
            out.push(marker);
            continue;
        }
        if pos + 2 > bytes.len() {
            return None;
        }
        let seg_len = u16::from_be_bytes([bytes[pos], bytes[pos + 1]]) as usize;
        if seg_len < 2 || pos + seg_len > bytes.len() {
            return None;
        }
        let seg_data = &bytes[pos + 2..pos + seg_len];
        if matches!(
            marker,
            0xc0..=0xc3 | 0xc5..=0xc7 | 0xc9..=0xcb | 0xcd..=0xcf
        ) {
            if seg_data.len() < 5 {
                return None;
            }
            let h = u16::from_be_bytes([seg_data[1], seg_data[2]]) as u32;
            let w = u16::from_be_bytes([seg_data[3], seg_data[4]]) as u32;
            if w == 0 || h == 0 || (w as u64) * (h as u64) > 32_000_000 {
                return None;
            }
            dims = [w, h];
            saw_sof = true;
        }

        match marker {
            0xfe | 0xe1..=0xef => {
                pos += seg_len;
            }
            0xe0 => {
                if seg_data.len() >= 14 && &seg_data[0..5] == b"JFIF\0" {
                    out.extend_from_slice(b"\xff\xe0\x00\x10");
                    out.extend_from_slice(&seg_data[0..12]);
                    out.extend_from_slice(b"\x00\x00");
                }
                pos += seg_len;
            }
            0xda => {
                saw_sos = true;
                out.push(0xff);
                out.push(marker);
                out.extend_from_slice(&bytes[pos..pos + seg_len]);
                pos += seg_len;
                let scan_start = pos;
                while pos < bytes.len() {
                    if bytes[pos] != 0xff {
                        pos += 1;
                        continue;
                    }
                    let ff_pos = pos;
                    let mut look = pos + 1;
                    while look < bytes.len() && bytes[look] == 0xff {
                        look += 1;
                    }
                    if look >= bytes.len() {
                        return None;
                    }
                    let next_marker = bytes[look];
                    if next_marker == 0x00 || matches!(next_marker, 0xd0..=0xd7) {
                        pos = look + 1;
                    } else {
                        pos = ff_pos;
                        break;
                    }
                }
                out.extend_from_slice(&bytes[scan_start..pos]);
            }
            _ => {
                out.push(0xff);
                out.push(marker);
                out.extend_from_slice(&bytes[pos..pos + seg_len]);
                pos += seg_len;
            }
        }
    }
    None
}

fn embedded_raster(uri: &str) -> Option<(String, [u32; 2])> {
    let compact: String = uri.split_ascii_whitespace().collect();
    if let Some(b64) = compact.strip_prefix("data:image/png;base64,") {
        let raw = decode_base64_std(b64)?;
        let (stripped, px) = sanitize_png_bytes(&raw)?;
        return Some((
            format!("data:image/png;base64,{}", encode_base64_std(&stripped)),
            px,
        ));
    }
    if let Some(b64) = compact.strip_prefix("data:image/jpeg;base64,") {
        let raw = decode_base64_std(b64)?;
        let (stripped, px) = sanitize_jpeg_bytes(&raw)?;
        return Some((
            format!("data:image/jpeg;base64,{}", encode_base64_std(&stripped)),
            px,
        ));
    }
    None
}

impl<'a, 'i> Writer<'a, 'i> {
    fn href(&mut self, node: Node<'a, 'i>, name: &str) -> Result<Option<String>, OsiSvgError> {
        let href = node
            .attribute("href")
            .or_else(|| node.attribute((XLINK, "href")))
            .unwrap_or_default();
        if name == "image" {
            return match embedded_raster(href) {
                Some((clean_uri, px)) => {
                    self.has_raster = true;
                    self.raster_dimensions.push(px);
                    Ok(Some(clean_uri))
                }
                None => Ok(None),
            };
        }
        let Some(target) = href.strip_prefix('#').filter(|id| local_id(id)) else {
            return Ok(None);
        };
        if self.duplicate_ids.contains(target) {
            return Ok(None);
        }
        let Some(&found) = self.ids.get(target) else {
            return Ok(None);
        };
        if found == node {
            return Ok(None);
        }
        let cost = *self
            .use_cost
            .entry(found.id())
            .or_insert_with(|| expansion(found));
        self.use_nodes += cost;
        if self.use_nodes > MAX_USE_NODES {
            return Err(OsiSvgError::InvalidSvg);
        }
        Ok((cost > 0).then(|| href.to_owned()))
    }

    fn emit(&mut self, node: Node<'a, 'i>, depth: usize) -> Result<(), OsiSvgError> {
        if depth > MAX_DEPTH {
            return Err(OsiSvgError::InvalidSvg);
        }
        let tag = node.tag_name();
        if tag.namespace().is_some_and(|ns| ns != SVG) {
            self.stripped_bytes += node.range().len();
            return Ok(());
        }
        let in_text = node
            .parent()
            .is_some_and(|p| matches!(p.tag_name().name(), "text" | "tspan"));
        let name = match tag.name() {
            "a" if in_text => "tspan",
            "a" => "g",
            name if ELEMENTS.contains(&name) => name,
            name => {
                if UNSUPPORTED_ELEMENTS.contains(&name) {
                    self.dropped.insert(name.into());
                } else if !NON_VISUAL.contains(&name) {
                    self.dropped.insert("unknown-element".into());
                }
                if name != "style" {
                    self.stripped_bytes += node.range().len();
                }
                return Ok(());
            }
        };
        let mut href = None;
        if matches!(name, "use" | "image") {
            href = self.href(node, name)?;
            if href.is_none() {
                self.dropped.insert(name.into());
                return Ok(());
            }
        }
        write!(self.out, "<{name}").unwrap();
        if depth == 0 {
            write!(self.out, " xmlns=\"{SVG}\" xmlns:xlink=\"{XLINK}\"").unwrap();
        }
        if let Some(href) = href {
            write!(self.out, " xlink:href=\"{href}\"").unwrap();
        }
        let orig_tag = tag.name();
        let mut inline = "";
        for a in node.attributes() {
            let (key, value) = (a.name(), a.value());
            if a.namespace() == Some(XML) && key == "space" && value == "preserve" {
                self.out.push_str(" xml:space=\"preserve\"");
            }
            if a.namespace().is_some() {
                if a.namespace() == Some(XLINK)
                    && key == "href"
                    && !matches!(orig_tag, "use" | "image" | "a")
                {
                    self.dropped.insert("attribute".into());
                }
                continue;
            }
            if key == "style" {
                inline = value;
            } else if (key == "id" && local_id(value))
                || (ATTRIBUTES.contains(&key) && safe_value(key, value))
            {
                write!(self.out, " {key}=\"{}\"", escape(value)).unwrap();
            } else if !(key == "href" && matches!(orig_tag, "use" | "image" | "a"))
                && !harmless(key, value)
            {
                self.dropped.insert("attribute".into());
            }
        }
        let mut css: Vec<String> = self
            .rules
            .iter()
            .filter(|rule| rule.matches(node))
            .flat_map(|rule| rule.css.iter().cloned())
            .collect();
        css.extend(declarations(inline, &mut self.dropped));
        if !css.is_empty() {
            write!(self.out, " style=\"{}\"", escape(&css.join("; "))).unwrap();
        }
        self.out.push('>');
        for child in node.children() {
            if child.is_element() {
                self.emit(child, depth + 1)?;
            } else if child.is_text() && matches!(name, "text" | "tspan") {
                self.out.push_str(&escape(child.text().unwrap_or_default()));
            }
        }
        write!(self.out, "</{name}>").unwrap();
        Ok(())
    }
}

fn collect_kept_elements<'a, 'i>(
    node: Node<'a, 'i>,
    depth: usize,
    writer: &mut Writer<'a, 'i>,
) -> Result<(), OsiSvgError> {
    if depth > MAX_DEPTH {
        return Err(OsiSvgError::InvalidSvg);
    }
    let tag = node.tag_name();
    if tag.namespace().is_some_and(|ns| ns != SVG) {
        return Ok(());
    }
    let name = tag.name();
    if name == "style" {
        for text in node.children().filter_map(|n| n.text()) {
            stylesheet(text, &mut writer.rules, &mut writer.dropped);
        }
        return Ok(());
    }
    if name != "a" && !ELEMENTS.contains(&name) {
        return Ok(());
    }
    if let Some(id) = node.attribute("id").filter(|v| local_id(v)) {
        if writer.ids.contains_key(id) {
            writer.duplicate_ids.insert(id);
        } else {
            writer.ids.insert(id, node);
        }
    }
    for child in node.children().filter(Node::is_element) {
        collect_kept_elements(child, depth + 1, writer)?;
    }
    Ok(())
}

fn has_active_content_in_doc(doc: &Document<'_>) -> bool {
    const ACTIVE_TAGS: &[&str] = &[
        "script",
        "handler",
        "animate",
        "animatemotion",
        "animatetransform",
        "animatecolor",
        "set",
        "mpath",
        "iframe",
        "object",
        "embed",
        "applet",
        "frame",
        "frameset",
        "form",
        "input",
        "button",
        "select",
        "textarea",
        "audio",
        "video",
        "canvas",
        "base",
        "meta",
        "link",
    ];
    for node in doc.descendants().filter(Node::is_element) {
        let tag_lower = node.tag_name().name().to_ascii_lowercase();
        if ACTIVE_TAGS.contains(&tag_lower.as_str()) {
            return true;
        }
        if tag_lower == "style" {
            for txt in node.children().filter_map(|c| c.text()) {
                let compact: String = txt
                    .chars()
                    .filter(|c| !c.is_ascii_whitespace() && !c.is_ascii_control())
                    .map(|c| c.to_ascii_lowercase())
                    .collect();
                if compact.contains("javascript:")
                    || compact.contains("vbscript:")
                    || compact.contains("data:text/html")
                    || compact.contains("expression(")
                {
                    return true;
                }
            }
        }
        for attr in node.attributes() {
            let key_lower = attr.name().to_ascii_lowercase();
            if key_lower.starts_with("on")
                || (attr.namespace() == Some(XML) && key_lower == "base")
                || key_lower == "xml:base"
            {
                return true;
            }
            let val_compact: String = attr
                .value()
                .chars()
                .filter(|c| !c.is_ascii_whitespace() && !c.is_ascii_control())
                .map(|c| c.to_ascii_lowercase())
                .collect();
            if val_compact.contains("javascript:")
                || val_compact.contains("vbscript:")
                || val_compact.contains("data:text/html")
            {
                return true;
            }
        }
    }
    false
}

fn has_disallowed_doctype(svg: &str) -> bool {
    let bytes = svg.as_bytes();
    let mut i = 0usize;
    let mut seen = 0usize;
    while i + 9 <= bytes.len() {
        if bytes[i] == b'<'
            && bytes[i + 1] == b'!'
            && bytes[i + 2..i + 9].eq_ignore_ascii_case(b"DOCTYPE")
        {
            seen += 1;
            if seen > 1 {
                return true;
            }
            let Some(rel_end) = bytes[i..].iter().position(|&b| b == b'>') else {
                return true;
            };
            let decl = &svg[i..i + rel_end + 1];
            // Reject internal DTD subsets (`[`), entities, or non-SVG DOCTYPEs.
            if decl.contains('[')
                || decl.len() < 13
                || !decl.as_bytes()[..13].eq_ignore_ascii_case(b"<!DOCTYPE svg")
            {
                return true;
            }
            i += rel_end + 1;
            continue;
        }
        i += 1;
    }
    false
}

/// Canonicalize `bytes` with `osi-core::svg_firewall::sanitize_svg`'s exact XML emitter.
pub fn sanitize_osi_svg(bytes: impl AsRef<[u8]>) -> Result<OsiSanitizedSvg, OsiSvgError> {
    let bytes = bytes.as_ref();
    let svg = std::str::from_utf8(bytes).map_err(|_| OsiSvgError::InvalidSvg)?;
    let options = ParsingOptions {
        allow_dtd: !svg.contains("<!ENTITY"),
        nodes_limit: 500_000,
        ..Default::default()
    };
    let doc = Document::parse_with_options(svg, options).map_err(|_| OsiSvgError::InvalidSvg)?;
    let root = doc.root_element();
    if root.tag_name().name() != "svg" || root.tag_name().namespace().is_some_and(|ns| ns != SVG) {
        return Err(OsiSvgError::InvalidSvg);
    }
    let had_active_content = has_active_content_in_doc(&doc)
        || doc.descendants().any(|n| n.is_pi())
        || has_disallowed_doctype(svg);
    let mut writer = Writer {
        out: String::with_capacity(svg.len()),
        dropped: BTreeSet::new(),
        rules: Vec::new(),
        ids: HashMap::new(),
        duplicate_ids: BTreeSet::new(),
        use_cost: HashMap::new(),
        use_nodes: 0,
        has_raster: false,
        raster_dimensions: Vec::new(),
        stripped_bytes: 0,
    };
    collect_kept_elements(root, 0, &mut writer)?;
    writer.rules.sort_by_key(Rule::specificity);
    writer.emit(root, 0)?;
    let clean = writer.out;
    let stripped_bytes = writer
        .stripped_bytes
        .max(bytes.len().saturating_sub(clean.len()));
    Ok(OsiSanitizedSvg {
        raw_sha256: sha256_hex_bytes(bytes),
        clean_sha256: sha256_hex_bytes(clean.as_bytes()),
        clean,
        dropped_visuals: writer.dropped.into_iter().collect(),
        has_raster: writer.has_raster,
        raster_dimensions: writer.raster_dimensions,
        stripped_bytes,
        had_active_content,
    })
}

/// Validate and canonicalize an `osi-handoff-v2` SVG payload (`osi.panel.svg/1` or
/// `osi.panel.svg-raster/1`), refusing active `<script>`/`on*=`/SMIL/script-URI content,
/// refusing lossy `dropped_visuals`, refusing embedded rasters in `osi.panel.svg/1`, and running
/// `figsmith_svg::firewall::sanitize_and_validate` as a secondary defense-in-depth security check
/// while preserving exact `osi-core` `clean` XML & `clean_sha256`.
pub fn checked_osi_svg_for_contract(
    raw_bytes: &[u8],
    payload_contract: &str,
) -> Result<OsiSanitizedSvg, OsiSvgError> {
    let clean = sanitize_osi_svg(raw_bytes)?;
    if clean.had_active_content {
        return Err(OsiSvgError::SecurityFirewall(
            "active script, event handler, SMIL animation, or script URI forbidden".to_owned(),
        ));
    }
    if !clean.dropped_visuals.is_empty() {
        return Err(OsiSvgError::DroppedVisuals(
            clean.dropped_visuals.join(", "),
        ));
    }
    if clean.has_raster && payload_contract == "osi.panel.svg/1" {
        return Err(OsiSvgError::RasterInPureVectorContract);
    }
    let default_fw = FirewallConfig::default();
    let fw_cfg = FirewallConfig {
        max_raw_bytes: 48 * 1024 * 1024,
        max_xml_depth: MAX_DEPTH,
        max_elements: 250_000,
        max_use_depth: default_fw.max_use_depth,
        max_use_expanded_nodes: default_fw.max_use_expanded_nodes,
        allow_embedded_raster: payload_contract != "osi.panel.svg/1",
    };
    sanitize_and_validate(&clean.clean, &fw_cfg)
        .map_err(|e| OsiSvgError::SecurityFirewall(e.to_string()))?;
    Ok(clean)
}
