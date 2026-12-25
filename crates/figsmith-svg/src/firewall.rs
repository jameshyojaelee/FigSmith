use base64::Engine as _;
use std::collections::{HashMap, HashSet};
use thiserror::Error;

const MAX_EMBEDDED_RASTER_BYTES: usize = 32 * 1024 * 1024; // 32 MiB
const MAX_EMBEDDED_RASTER_PIXELS: u64 = 64_000_000; // 64 MP

/// Security firewall limits per SVG_STYLE_CONTRACT.md & Ruling R-16.
#[derive(Debug, Clone)]
pub struct FirewallConfig {
    pub max_raw_bytes: usize,
    pub max_xml_depth: usize,
    pub max_elements: usize,
    pub max_use_depth: usize,
    pub max_use_expanded_nodes: usize,
    pub allow_embedded_raster: bool,
}

impl Default for FirewallConfig {
    fn default() -> Self {
        Self {
            max_raw_bytes: 2 * 1024 * 1024, // 2 MiB
            max_xml_depth: 64,
            max_elements: 8_000,
            max_use_depth: 4,
            max_use_expanded_nodes: 2_000,
            allow_embedded_raster: false,
        }
    }
}

#[derive(Debug, Error)]
pub enum FirewallError {
    #[error("raw SVG exceeds {limit} bytes (got {actual})")]
    RawSizeExceeded { limit: usize, actual: usize },
    #[error("XML DTD or ENTITY declaration is forbidden")]
    DtdDisallowed,
    #[error("XML parse failed: {0}")]
    XmlParse(String),
    #[error("root element must be <svg>")]
    InvalidRoot,
    #[error("XML nesting depth exceeded {0}")]
    DepthExceeded(usize),
    #[error("XML element count exceeded {0}")]
    NodeCountExceeded(usize),
    #[error("SVG <use> expansion bomb detected ({0})")]
    UseExpansionBomb(String),
    #[error("forbidden element <{0}>")]
    ForbiddenElement(String),
    #[error("unsafe event handler or URI on attribute '{attr}': {detail}")]
    UnsafeUriOrHandler { attr: String, detail: String },
    #[error("embedded raster <image> payload disallowed ({0})")]
    EmbeddedRasterDisallowed(String),
}

#[derive(Debug, Clone)]
pub struct SanitizedPrepass {
    pub clean_xml: String,
    pub raw_bytes: usize,
    pub stripped_bytes: usize,
    pub element_count: usize,
    pub max_depth: usize,
    pub expanded_use_nodes: usize,
}

const FORBIDDEN_ELEMENTS: &[&str] = &[
    "script",
    "foreignobject",
    "iframe",
    "object",
    "embed",
    "applet",
    "audio",
    "video",
    "animate",
    "animatemotion",
    "animatetransform",
    "animatecolor",
    "set",
    "handler",
    "switch",
];

const STRIPPABLE_EDITOR_ELEMENTS: &[&str] = &[
    "metadata",
    "namedview",
    "pgf",
    "pgfref",
];

fn is_xml_name_byte(b: u8) -> bool {
    b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-' | b'.')
}

/// Fail closed if a stripped metadata/editor block conceals any forbidden active element,
/// `<style>`, `<use>`, inline `on*=` event handler, or script URI scheme (`P0-FS-2`).
fn reject_forbidden_in_raw_block(block: &str) -> Result<(), FirewallError> {
    let bytes = block.as_bytes();
    let mut i = 0usize;
    while i < bytes.len() {
        if bytes[i] == b'<' {
            if bytes[i..].starts_with(b"<!--") {
                if let Some(end) = block[i + 4..].find("-->") {
                    i += 4 + end + 3;
                    continue;
                } else {
                    return Err(FirewallError::XmlParse(
                        "unclosed XML comment inside metadata block".to_string(),
                    ));
                }
            }
            if bytes[i..].starts_with(b"<![CDATA[") {
                if let Some(end) = block[i + 9..].find("]]>") {
                    let cdata = &block[i + 9..i + 9 + end];
                    let compact_cdata: String = cdata
                        .chars()
                        .filter(|c| !c.is_ascii_whitespace() && !c.is_ascii_control())
                        .map(|c| c.to_ascii_lowercase())
                        .collect();
                    if compact_cdata.contains("javascript:") || compact_cdata.contains("vbscript:") {
                        return Err(FirewallError::UnsafeUriOrHandler {
                            attr: "<metadata>".to_string(),
                            detail: "script URI scheme forbidden inside metadata CDATA".to_string(),
                        });
                    }
                    i += 9 + end + 3;
                    continue;
                } else {
                    return Err(FirewallError::XmlParse(
                        "unclosed CDATA section inside metadata block".to_string(),
                    ));
                }
            }

            // Parse `<` + optional `/` + optional `prefix:` + `localname`.
            let mut j = i + 1;
            if j < bytes.len() && bytes[j] == b'/' {
                j += 1;
            }
            let name_start = j;
            while j < bytes.len() && (is_xml_name_byte(bytes[j]) || bytes[j] == b':') {
                j += 1;
            }
            if j > name_start {
                let raw_qname = &block[name_start..j];
                let local = raw_qname
                    .rsplit_once(':')
                    .map(|(_, l)| l)
                    .unwrap_or(raw_qname)
                    .to_ascii_lowercase();
                if FORBIDDEN_ELEMENTS.contains(&local.as_str())
                    || local == "style"
                    || local == "use"
                {
                    return Err(FirewallError::ForbiddenElement(local));
                }

                // Scan attributes of opening tag up to unquoted `>`, rejecting `on*=` handlers.
                let mut k = j;
                let mut quote: Option<u8> = None;
                while k < bytes.len() {
                    let ch = bytes[k];
                    if let Some(q) = quote {
                        if ch == q {
                            quote = None;
                        }
                        k += 1;
                        continue;
                    }
                    if ch == b'"' || ch == b'\'' {
                        quote = Some(ch);
                        k += 1;
                        continue;
                    }
                    if ch == b'>' {
                        k += 1;
                        break;
                    }
                    if is_xml_name_byte(ch) {
                        let attr_start = k;
                        while k < bytes.len() && (is_xml_name_byte(bytes[k]) || bytes[k] == b':') {
                            k += 1;
                        }
                        let attr_qname = &block[attr_start..k];
                        let attr_local = attr_qname
                            .rsplit_once(':')
                            .map(|(_, l)| l)
                            .unwrap_or(attr_qname);
                        let mut eq_pos = k;
                        while eq_pos < bytes.len() && bytes[eq_pos].is_ascii_whitespace() {
                            eq_pos += 1;
                        }
                        if eq_pos < bytes.len()
                            && bytes[eq_pos] == b'='
                            && attr_local.len() > 2
                            && attr_local.as_bytes()[..2].eq_ignore_ascii_case(b"on")
                            && attr_local.as_bytes()[2].is_ascii_alphabetic()
                        {
                            return Err(FirewallError::UnsafeUriOrHandler {
                                attr: attr_qname.to_string(),
                                detail: "inline event handler forbidden inside metadata block"
                                    .to_string(),
                            });
                        }
                        continue;
                    }
                    k += 1;
                }
                if quote.is_some() {
                    return Err(FirewallError::XmlParse(
                        "unclosed attribute quote inside metadata block".to_string(),
                    ));
                }
                i = k;
                continue;
            }
        }
        i += 1;
    }

    let compact: String = block
        .chars()
        .filter(|c| !c.is_ascii_whitespace() && !c.is_ascii_control())
        .map(|c| c.to_ascii_lowercase())
        .collect();
    if compact.contains("javascript:")
        || compact.contains("vbscript:")
        || compact.contains("data:text/html")
        || compact.contains("data:image/svg+xml")
    {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: "<metadata>".to_string(),
            detail: "script or active URI scheme forbidden inside metadata block".to_string(),
        });
    }
    Ok(())
}

/// Recursively scan a strippable editor subtree (e.g. `<metadata>`, `<i:pgf>`, `<inkscape:*>`) so
/// forbidden active elements, `<style>`, `<use>`, or inline `on*` event handlers can never hide
/// inside skipped nodes (`P0-FS-2`).
fn scan_strippable_subtree_for_forbidden(root: roxmltree::Node<'_, '_>) -> Result<(), FirewallError> {
    let mut stack = vec![root];
    while let Some(node) = stack.pop() {
        let tag_l = node.tag_name().name().to_ascii_lowercase();
        if FORBIDDEN_ELEMENTS.contains(&tag_l.as_str()) || tag_l == "style" || tag_l == "use" {
            return Err(FirewallError::ForbiddenElement(tag_l));
        }
        for attr in node.attributes() {
            let name = attr.name();
            if name.len() > 2 && name.as_bytes()[..2].eq_ignore_ascii_case(b"on") {
                return Err(FirewallError::UnsafeUriOrHandler {
                    attr: name.to_string(),
                    detail: "inline event handler forbidden inside metadata subtree".to_string(),
                });
            }
            let compact = strip_css_comments_and_ws(attr.value(), name, false)?;
            check_active_schemes(&compact, name)?;
        }
        for child in node.children().filter(|c| c.is_element()) {
            stack.push(child);
        }
    }
    Ok(())
}

/// Strip CSS `/* ... */` comments, backslash escapes (simple hex/char), and ASCII whitespace/control
/// characters to defeat `j/**/avascript:` and `j\61vascript:` obfuscation.
///
/// Tracks single/double-quoted CSS strings so `"/*"` cannot desynchronize comment scanning,
/// resets string state on unescaped CSS newlines (`\n`/`\r`/`\f`, CSS Syntax Level 3 §4.3.5),
/// and fails closed on any unclosed `/*` comment or (when `strict_css` is set) unclosed quote
/// (`SEC-06`, `#53 #3`).
fn strip_css_comments_and_ws(
    input: &str,
    attr_name: &str,
    strict_css: bool,
) -> Result<String, FirewallError> {
    let bytes = input.as_bytes();
    let mut out = String::with_capacity(input.len());
    let mut i = 0;
    let mut quote: Option<u8> = None;
    while i < bytes.len() {
        let b = bytes[i];
        if quote.is_none() && i + 1 < bytes.len() && b == b'/' && bytes[i + 1] == b'*' {
            i += 2;
            let mut closed = false;
            while i + 1 < bytes.len() {
                if bytes[i] == b'*' && bytes[i + 1] == b'/' {
                    i += 2;
                    closed = true;
                    break;
                }
                i += 1;
            }
            if !closed {
                return Err(FirewallError::UnsafeUriOrHandler {
                    attr: attr_name.to_string(),
                    detail: "unclosed CSS comment forbidden".to_string(),
                });
            }
            continue;
        }
        if b == b'\\' && i + 1 < bytes.len() {
            // In CSS strings, `\<newline>` is a line continuation (discarded, stays inside string).
            if matches!(bytes[i + 1], b'\n' | b'\r' | b'\x0c') {
                if bytes[i + 1] == b'\r' && bytes.get(i + 2) == Some(&b'\n') {
                    i += 3;
                } else {
                    i += 2;
                }
                continue;
            }
            // Decode CSS hex escape `\XX ` (up to 6 hex digits + optional trailing space)
            let mut j = i + 1;
            let mut hex = String::new();
            while j < bytes.len() && hex.len() < 6 && (bytes[j] as char).is_ascii_hexdigit() {
                hex.push(bytes[j] as char);
                j += 1;
            }
            if !hex.is_empty() {
                if let Ok(cp) = u32::from_str_radix(&hex, 16) {
                    if let Some(decoded) = char::from_u32(cp) {
                        if !decoded.is_ascii_whitespace() && !decoded.is_ascii_control() {
                            out.push(decoded.to_ascii_lowercase());
                        }
                    }
                }
                if j < bytes.len() && (bytes[j] as char).is_ascii_whitespace() {
                    j += 1;
                }
                i = j;
                continue;
            } else {
                // Escaped single literal char (e.g. `\j` -> `j`)
                let ch = bytes[i + 1] as char;
                if !ch.is_ascii_whitespace() && !ch.is_ascii_control() {
                    out.push(ch.to_ascii_lowercase());
                }
                i += 2;
                continue;
            }
        }
        if let Some(q) = quote {
            if b == q {
                quote = None;
            } else if matches!(b, b'\n' | b'\r' | b'\x0c') {
                // CSS Syntax Level 3 §4.3.5: unescaped newline terminates a string token.
                if strict_css {
                    return Err(FirewallError::UnsafeUriOrHandler {
                        attr: attr_name.to_string(),
                        detail: "unescaped newline inside CSS string forbidden".to_string(),
                    });
                }
                quote = None;
            }
        } else if b == b'"' || b == b'\'' {
            quote = Some(b);
        }
        let ch = b as char;
        if !ch.is_ascii_whitespace() && !ch.is_ascii_control() {
            out.push(ch.to_ascii_lowercase());
        }
        i += 1;
    }
    if strict_css && quote.is_some() {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: attr_name.to_string(),
            detail: "unclosed CSS string literal forbidden".to_string(),
        });
    }
    Ok(out)
}

/// Inspect EVERY `url(...)` / `image-set(...)` invocation in a CSS/attribute value, ensuring all
/// references are internal `#id` (`#53 #3`).
fn check_all_css_urls(compact: &str, attr_name: &str) -> Result<(), FirewallError> {
    if !compact.as_bytes().contains(&b'(') {
        return Ok(());
    }
    if compact.contains("image-set(") || compact.contains("-webkit-image-set(") {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: attr_name.to_string(),
            detail: "CSS image-set() forbidden".to_string(),
        });
    }
    let mut cursor = compact;
    while let Some(pos) = cursor.find("url(") {
        let rest = &cursor[pos + 4..];
        let trimmed = rest.trim_start_matches(['\'', '"']);
        if !trimmed.starts_with('#') {
            return Err(FirewallError::UnsafeUriOrHandler {
                attr: attr_name.to_string(),
                detail: "external or non-fragment url() reference forbidden".to_string(),
            });
        }
        cursor = rest;
    }
    Ok(())
}

/// Reject external URI schemes (`http:`, `https:`, `file:`, `//`) and any `data:` URI inside
/// CSS `<style>` blocks or `style` attributes (`#53 #3`).
fn check_css_forbidden_schemes(compact: &str, attr_name: &str) -> Result<(), FirewallError> {
    if compact.contains("http:")
        || compact.contains("https:")
        || compact.contains("file:")
        || compact.contains("//")
        || compact.contains("data:")
    {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: attr_name.to_string(),
            detail: "external or data: URI forbidden in CSS".to_string(),
        });
    }
    Ok(())
}

fn check_active_schemes(compact: &str, attr_name: &str) -> Result<(), FirewallError> {
    if !compact.as_bytes().iter().any(|&b| b == b':' || b == b'(') {
        return Ok(());
    }
    if compact.contains("javascript:") || compact.contains("vbscript:") {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: attr_name.to_string(),
            detail: "script URI scheme forbidden".to_string(),
        });
    }

    if compact.contains("data:image/svg+xml")
        || compact.contains("data:text/html")
        || compact.contains("data:text/javascript")
        || compact.contains("data:application/javascript")
        || compact.contains("data:application/ecmascript")
        || compact.contains("data:application/xhtml+xml")
        || compact.contains("data:application/xml")
        || compact.contains("data:text/xml")
        || compact.contains("data:text/xsl")
    {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: attr_name.to_string(),
            detail: "nested active data URI forbidden".to_string(),
        });
    }

    if compact.contains("expression(") {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: attr_name.to_string(),
            detail: "CSS expression() forbidden".to_string(),
        });
    }

    Ok(())
}

/// Decode, verify pixel bounds + image integrity, and strip metadata chunks/markers from an
/// allowed embedded raster `data:image/png;base64,...` or `data:image/jpeg;base64,...` URI (`P0-FS-2`).
fn sanitize_embedded_raster_data_uri(raw_uri: &str) -> Result<String, FirewallError> {
    let trimmed = raw_uri.trim();
    let lower_prefix = trimmed
        .as_bytes()
        .iter()
        .take(24)
        .map(|b| b.to_ascii_lowercase())
        .collect::<Vec<u8>>();
    let (is_png, b64_part) = if lower_prefix.starts_with(b"data:image/png;base64,") {
        (true, &trimmed[22..])
    } else if lower_prefix.starts_with(b"data:image/jpeg;base64,") {
        (false, &trimmed[23..])
    } else {
        return Err(FirewallError::EmbeddedRasterDisallowed(
            "only data:image/png;base64, and data:image/jpeg;base64, are permitted".to_string(),
        ));
    };

    let clean_b64: Vec<u8> = b64_part
        .bytes()
        .filter(|b| !b.is_ascii_whitespace())
        .collect();
    if clean_b64.is_empty() || clean_b64.len() > (MAX_EMBEDDED_RASTER_BYTES / 3) * 4 + 4 {
        return Err(FirewallError::EmbeddedRasterDisallowed(
            "empty or oversized base64 embedded raster payload".to_string(),
        ));
    }
    let decoded = base64::engine::general_purpose::STANDARD
        .decode(&clean_b64)
        .map_err(|e| FirewallError::EmbeddedRasterDisallowed(format!("invalid base64: {e}")))?;
    if decoded.len() > MAX_EMBEDDED_RASTER_BYTES {
        return Err(FirewallError::EmbeddedRasterDisallowed(
            "decoded embedded raster exceeds 32 MiB".to_string(),
        ));
    }

    if is_png {
        let stripped = validate_and_strip_png(&decoded)?;
        Ok(format!(
            "data:image/png;base64,{}",
            base64::engine::general_purpose::STANDARD.encode(&stripped)
        ))
    } else {
        let stripped = validate_and_strip_jpeg(&decoded)?;
        Ok(format!(
            "data:image/jpeg;base64,{}",
            base64::engine::general_purpose::STANDARD.encode(&stripped)
        ))
    }
}

pub fn validate_and_strip_png(bytes: &[u8]) -> Result<Vec<u8>, FirewallError> {
    const PNG_SIG: [u8; 8] = [0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A];
    if bytes.len() < 33 || bytes[..8] != PNG_SIG {
        return Err(FirewallError::EmbeddedRasterDisallowed(
            "invalid PNG signature".to_string(),
        ));
    }
    let mut out = Vec::with_capacity(bytes.len());
    out.extend_from_slice(&PNG_SIG);

    let mut pos = 8usize;
    let mut saw_ihdr = false;
    let mut saw_idat = false;
    let mut saw_iend = false;

    while pos < bytes.len() {
        if saw_iend {
            return Err(FirewallError::EmbeddedRasterDisallowed(
                "trailing bytes after PNG IEND chunk".to_string(),
            ));
        }
        if pos + 12 > bytes.len() {
            return Err(FirewallError::EmbeddedRasterDisallowed(
                "truncated PNG chunk header".to_string(),
            ));
        }
        let len = u32::from_be_bytes([bytes[pos], bytes[pos + 1], bytes[pos + 2], bytes[pos + 3]])
            as usize;
        let ctype = [
            bytes[pos + 4],
            bytes[pos + 5],
            bytes[pos + 6],
            bytes[pos + 7],
        ];
        if !ctype.iter().all(|b| b.is_ascii_alphabetic()) {
            return Err(FirewallError::EmbeddedRasterDisallowed(
                "invalid PNG chunk type".to_string(),
            ));
        }
        if matches!(&ctype, b"acTL" | b"fcTL" | b"fdAT") {
            return Err(FirewallError::EmbeddedRasterDisallowed(
                "animated PNG (APNG) chunks are disallowed".to_string(),
            ));
        }
        let chunk_end = pos
            .checked_add(12)
            .and_then(|v| v.checked_add(len))
            .ok_or_else(|| {
                FirewallError::EmbeddedRasterDisallowed("PNG chunk length overflow".to_string())
            })?;
        if chunk_end > bytes.len() {
            return Err(FirewallError::EmbeddedRasterDisallowed(
                "truncated PNG chunk payload".to_string(),
            ));
        }
        let data = &bytes[pos + 8..pos + 8 + len];
        let expected_crc = u32::from_be_bytes([
            bytes[pos + 8 + len],
            bytes[pos + 9 + len],
            bytes[pos + 10 + len],
            bytes[pos + 11 + len],
        ]);
        let mut hasher = crc32fast::Hasher::new();
        hasher.update(&ctype);
        hasher.update(data);
        if hasher.finalize() != expected_crc {
            return Err(FirewallError::EmbeddedRasterDisallowed(
                "PNG chunk CRC32 mismatch".to_string(),
            ));
        }

        if !saw_ihdr {
            if &ctype != b"IHDR" || len != 13 {
                return Err(FirewallError::EmbeddedRasterDisallowed(
                    "PNG must start with 13-byte IHDR chunk".to_string(),
                ));
            }
            let w = u32::from_be_bytes([data[0], data[1], data[2], data[3]]);
            let h = u32::from_be_bytes([data[4], data[5], data[6], data[7]]);
            if w == 0 || h == 0 || (w as u64) * (h as u64) > MAX_EMBEDDED_RASTER_PIXELS {
                return Err(FirewallError::EmbeddedRasterDisallowed(format!(
                    "PNG dimensions {w}x{h} invalid or exceed {MAX_EMBEDDED_RASTER_PIXELS} pixels"
                )));
            }
            saw_ihdr = true;
        } else if &ctype == b"IHDR" {
            return Err(FirewallError::EmbeddedRasterDisallowed(
                "duplicate PNG IHDR chunk".to_string(),
            ));
        }

        if &ctype == b"IDAT" {
            saw_idat = true;
        }
        if &ctype == b"IEND" {
            if len != 0 {
                return Err(FirewallError::EmbeddedRasterDisallowed(
                    "non-empty PNG IEND chunk".to_string(),
                ));
            }
            saw_iend = true;
        }

        // Allowlist strictly essential pixel/color/DPI chunks; strip tEXt, zTXt, iTXt, eXIf, tIME, XMP, etc.
        let keep = matches!(
            &ctype,
            b"IHDR"
                | b"PLTE"
                | b"tRNS"
                | b"gAMA"
                | b"cHRM"
                | b"sRGB"
                | b"pHYs"
                | b"sBIT"
                | b"bKGD"
                | b"IDAT"
                | b"IEND"
        );
        if keep {
            out.extend_from_slice(&bytes[pos..chunk_end]);
        }
        pos = chunk_end;
    }

    if !saw_ihdr || !saw_idat || !saw_iend {
        return Err(FirewallError::EmbeddedRasterDisallowed(
            "incomplete PNG stream".to_string(),
        ));
    }

    // Full zlib/IDAT decode verification to block corrupted or malformed deflate payloads.
    if tiny_skia::Pixmap::decode_png(&out).is_err() {
        return Err(FirewallError::EmbeddedRasterDisallowed(
            "PNG pixel stream decode failed".to_string(),
        ));
    }

    Ok(out)
}

fn validate_and_strip_jpeg(bytes: &[u8]) -> Result<Vec<u8>, FirewallError> {
    if bytes.len() < 4 || bytes[0] != 0xFF || bytes[1] != 0xD8 {
        return Err(FirewallError::EmbeddedRasterDisallowed(
            "invalid JPEG SOI signature".to_string(),
        ));
    }
    let mut out = Vec::with_capacity(bytes.len());
    out.extend_from_slice(&[0xFF, 0xD8]);

    let mut pos = 2usize;
    let mut saw_sof = false;
    let mut saw_sos = false;
    let mut saw_eoi = false;

    while pos < bytes.len() {
        if bytes[pos] != 0xFF {
            return Err(FirewallError::EmbeddedRasterDisallowed(
                "corrupt JPEG marker alignment".to_string(),
            ));
        }
        while pos < bytes.len() && bytes[pos] == 0xFF {
            pos += 1;
        }
        if pos >= bytes.len() {
            return Err(FirewallError::EmbeddedRasterDisallowed(
                "truncated JPEG marker".to_string(),
            ));
        }
        let marker = bytes[pos];
        pos += 1;

        match marker {
            0x00 => {
                return Err(FirewallError::EmbeddedRasterDisallowed(
                    "unexpected stuffed 0xFF00 outside scan".to_string(),
                ));
            }
            0xD9 => {
                // EOI: write and stop (drops any trailing bytes appended after EOI).
                out.extend_from_slice(&[0xFF, 0xD9]);
                saw_eoi = true;
                break;
            }
            0x01 | 0xD0..=0xD7 => {
                out.extend_from_slice(&[0xFF, marker]);
            }
            _ => {
                if pos + 2 > bytes.len() {
                    return Err(FirewallError::EmbeddedRasterDisallowed(
                        "truncated JPEG segment length".to_string(),
                    ));
                }
                let seg_len = u16::from_be_bytes([bytes[pos], bytes[pos + 1]]) as usize;
                if seg_len < 2 || pos + seg_len > bytes.len() {
                    return Err(FirewallError::EmbeddedRasterDisallowed(
                        "invalid JPEG segment length".to_string(),
                    ));
                }
                let seg_data = &bytes[pos + 2..pos + seg_len];

                let is_sof = matches!(
                    marker,
                    0xC0..=0xC3 | 0xC5..=0xC7 | 0xC9..=0xCB | 0xCD..=0xCF
                );
                if is_sof {
                    if seg_data.len() < 6 {
                        return Err(FirewallError::EmbeddedRasterDisallowed(
                            "truncated JPEG SOF segment".to_string(),
                        ));
                    }
                    let h = u16::from_be_bytes([seg_data[1], seg_data[2]]) as u32;
                    let w = u16::from_be_bytes([seg_data[3], seg_data[4]]) as u32;
                    let comps = seg_data[5];
                    if w == 0
                        || h == 0
                        || !(1..=4).contains(&comps)
                        || (w as u64) * (h as u64) > MAX_EMBEDDED_RASTER_PIXELS
                    {
                        return Err(FirewallError::EmbeddedRasterDisallowed(format!(
                            "JPEG dimensions {w}x{h} (components={comps}) invalid or exceed {MAX_EMBEDDED_RASTER_PIXELS} pixels"
                        )));
                    }
                    saw_sof = true;
                }

                // Strip COM (0xFE) and APP1..APP15 (0xE1..=0xEF: EXIF, XMP, IPTC, Photoshop, ICC).
                let strip = marker == 0xFE || (0xE1..=0xEF).contains(&marker);
                if !strip {
                    out.extend_from_slice(&[0xFF, marker]);
                    out.extend_from_slice(&bytes[pos..pos + seg_len]);
                }
                pos += seg_len;

                if marker == 0xDA {
                    if !saw_sof {
                        return Err(FirewallError::EmbeddedRasterDisallowed(
                            "JPEG SOS encountered before SOF".to_string(),
                        ));
                    }
                    saw_sos = true;
                    // Copy entropy-coded scan stream until the next non-stuffed, non-RST marker.
                    let scan_start = pos;
                    while pos < bytes.len() {
                        if bytes[pos] == 0xFF {
                            let ff_pos = pos;
                            let mut k = pos + 1;
                            while k < bytes.len() && bytes[k] == 0xFF {
                                k += 1;
                            }
                            if k >= bytes.len() {
                                return Err(FirewallError::EmbeddedRasterDisallowed(
                                    "truncated JPEG entropy stream".to_string(),
                                ));
                            }
                            let m = bytes[k];
                            if m == 0x00 || (0xD0..=0xD7).contains(&m) {
                                pos = k + 1;
                                continue;
                            }
                            // Real marker begins at ff_pos.
                            out.extend_from_slice(&bytes[scan_start..ff_pos]);
                            pos = ff_pos;
                            break;
                        }
                        pos += 1;
                    }
                    if pos >= bytes.len() && !saw_eoi {
                        return Err(FirewallError::EmbeddedRasterDisallowed(
                            "unterminated JPEG scan (missing EOI)".to_string(),
                        ));
                    }
                }
            }
        }
    }

    if !saw_sof || !saw_sos || !saw_eoi {
        return Err(FirewallError::EmbeddedRasterDisallowed(
            "incomplete JPEG stream".to_string(),
        ));
    }

    // Verify full JPEG decode via pure-Rust zune-jpeg.
    let mut decoder = zune_jpeg::JpegDecoder::new(std::io::Cursor::new(&out));
    if decoder.decode().is_err() {
        return Err(FirewallError::EmbeddedRasterDisallowed(
            "JPEG entropy stream decode failed".to_string(),
        ));
    }

    Ok(out)
}

fn check_attribute_safety(
    tag_l: &str,
    attr_name: &str,
    attr_val: &str,
    allow_embedded_raster: bool,
) -> Result<Option<String>, FirewallError> {
    if attr_name.len() > 2 && attr_name.as_bytes()[..2].eq_ignore_ascii_case(b"on") {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: attr_name.to_string(),
            detail: "inline event handler forbidden".to_string(),
        });
    }

    let is_style_attr = attr_name.eq_ignore_ascii_case("style");
    let compact = strip_css_comments_and_ws(attr_val, attr_name, is_style_attr)?;
    check_active_schemes(&compact, attr_name)?;
    check_all_css_urls(&compact, attr_name)?;
    if is_style_attr {
        check_css_forbidden_schemes(&compact, attr_name)?;
    }

    // Strict allowlist on href / xlink:href / src attributes (SEC-08, #53 #9):
    // validate BOTH the raw trimmed attribute value (prevents `/*x*/#y` or `\23 /path` smuggling)
    // AND the CSS-normalized `compact` value.
    let is_href_or_src = attr_name.eq_ignore_ascii_case("href")
        || attr_name.eq_ignore_ascii_case("src")
        || (attr_name.len() >= 5
            && attr_name.as_bytes()[attr_name.len() - 5..].eq_ignore_ascii_case(b":href"));
    if is_href_or_src {
        let raw_trim = attr_val.trim();
        let raw_lower = raw_trim.to_ascii_lowercase();
        let raw_is_fragment = raw_trim.starts_with('#')
            && raw_trim.len() > 1
            && !raw_trim.chars().any(|c| c.is_ascii_whitespace() || c.is_ascii_control());
        let compact_is_fragment = compact.starts_with('#') && compact.len() > 1;
        let is_internal_fragment = raw_is_fragment && compact_is_fragment;

        let raw_is_allowed_raster = allow_embedded_raster
            && tag_l == "image"
            && (raw_lower.starts_with("data:image/png;base64,")
                || raw_lower.starts_with("data:image/jpeg;base64,"));
        let compact_is_allowed_raster = allow_embedded_raster
            && tag_l == "image"
            && (compact.starts_with("data:image/png;base64,")
                || compact.starts_with("data:image/jpeg;base64,"));
        let is_allowed_raster = raw_is_allowed_raster && compact_is_allowed_raster;

        if !is_internal_fragment && !is_allowed_raster {
            return Err(FirewallError::UnsafeUriOrHandler {
                attr: attr_name.to_string(),
                detail: "only internal #fragment references are allowed in href/src".to_string(),
            });
        }
        if is_allowed_raster {
            let clean_uri = sanitize_embedded_raster_data_uri(raw_trim)?;
            return Ok(Some(clean_uri));
        }
    }

    Ok(None)
}

/// Inspect `<style>` element CSS text for `@import`, script URIs, and external `url(...)` /
/// `image-set(...)` / URI scheme leaks (`#53 #3`).
fn check_style_text_safety(css_text: &str) -> Result<(), FirewallError> {
    let compact = strip_css_comments_and_ws(css_text, "<style>", true)?;
    check_active_schemes(&compact, "<style>")?;
    check_all_css_urls(&compact, "<style>")?;
    check_css_forbidden_schemes(&compact, "<style>")?;
    if compact.contains("@import") {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: "<style>".to_string(),
            detail: "CSS @import forbidden".to_string(),
        });
    }
    Ok(())
}

/// Scan from `tag_start` (`<`) to the closing `>` of an XML opening tag, respecting single and
/// double quotes so `>` inside an attribute value cannot terminate the opening tag early.
fn find_opening_tag_end(bytes: &[u8], tag_start: usize, open_pat: &str) -> Result<(usize, bool), FirewallError> {
    let mut k = tag_start;
    let mut quote: Option<u8> = None;
    while k < bytes.len() {
        let b = bytes[k];
        if let Some(q) = quote {
            if b == q {
                quote = None;
            }
            k += 1;
            continue;
        }
        if b == b'"' || b == b'\'' {
            quote = Some(b);
            k += 1;
            continue;
        }
        if b == b'>' {
            let is_self_close = k > tag_start && bytes[k - 1] == b'/';
            return Ok((k, is_self_close));
        }
        k += 1;
    }
    Err(FirewallError::XmlParse(format!(
        "unclosed {open_pat} opening tag"
    )))
}

/// Single-pass O(N) pre-strip of harmless external-only W3C SVG `<!DOCTYPE svg ...>` header
/// (at most one DOCTYPE; strictly rejecting ANY `<!ENTITY`, `<!ELEMENT`, `<!ATTLIST`, or internal
/// DTD subset `[...]`) and huge Adobe Illustrator `<metadata>` / `<i:pgf>` / `<i:pgfRef>` bloat
/// before `roxmltree` parses (SEC-12, `P0-FS-2`).
fn prestrip_safe_metadata(raw: &str, max_raw_bytes: usize) -> Result<String, FirewallError> {
    // Hard pre-strip cap to prevent OOM on gigantic hostile payloads before metadata stripping.
    let prestrip_cap = max_raw_bytes.saturating_mul(8).max(16 * 1024 * 1024);
    if raw.len() > prestrip_cap {
        return Err(FirewallError::RawSizeExceeded {
            limit: max_raw_bytes,
            actual: raw.len(),
        });
    }

    let bytes = raw.as_bytes();
    let mut out = String::with_capacity(raw.len());
    let mut i = 0usize;
    let mut doctype_count = 0usize;

    let starts_ascii_ci = |pos: usize, pat: &[u8]| -> bool {
        pos + pat.len() <= bytes.len()
            && bytes[pos..pos + pat.len()]
                .iter()
                .zip(pat.iter())
                .all(|(a, b)| a.to_ascii_uppercase() == *b)
    };

    while i < bytes.len() {
        if bytes[i] == b'<' {
            let next_b = bytes.get(i + 1).copied();
            if next_b == Some(b'!') {
                // Skip XML comments verbatim so commented-out `<metadata>` can NEVER start
                // stripping and erasing subsequent `<style>` / `<use>` elements (`P0-FS-2`).
                if bytes[i..].starts_with(b"<!--") {
                    let Some(end_rel) = raw[i + 4..].find("-->") else {
                        return Err(FirewallError::XmlParse("unclosed XML comment".to_string()));
                    };
                    let end = i + 4 + end_rel + 3;
                    out.push_str(&raw[i..end]);
                    i = end;
                    continue;
                }
                if bytes[i..].starts_with(b"<![CDATA[") {
                    let Some(end_rel) = raw[i + 9..].find("]]>") else {
                        return Err(FirewallError::XmlParse("unclosed CDATA section".to_string()));
                    };
                    let end = i + 9 + end_rel + 3;
                    out.push_str(&raw[i..end]);
                    i = end;
                    continue;
                }

                // Reject DTD declaration primitives anywhere in raw stream.
                if starts_ascii_ci(i, b"<!ENTITY")
                    || starts_ascii_ci(i, b"<!ELEMENT")
                    || starts_ascii_ci(i, b"<!ATTLIST")
                {
                    return Err(FirewallError::DtdDisallowed);
                }

                // Allow at most one entity-free `<!DOCTYPE svg ...>` header without `[`.
                if starts_ascii_ci(i, b"<!DOCTYPE") {
                    doctype_count += 1;
                    if doctype_count > 1 {
                        return Err(FirewallError::DtdDisallowed);
                    }
                    let Some(end_rel) = raw[i..].find('>') else {
                        return Err(FirewallError::DtdDisallowed);
                    };
                    let decl = &raw[i..i + end_rel + 1];
                    if decl.contains('[') || !starts_ascii_ci(i, b"<!DOCTYPE SVG") {
                        return Err(FirewallError::DtdDisallowed);
                    }
                    i += end_rel + 1;
                    continue;
                }
            }

            // Case-insensitive single-pass removal of `<metadata>`, `<i:pgf>`, `<i:pgfRef>`.
            if matches!(next_b.map(|b| b.to_ascii_lowercase()), Some(b'm' | b'i')) {
                let mut stripped_tag = false;
                for (open_upper, close_upper, label) in [
                    (b"<METADATA".as_slice(), b"</METADATA>".as_slice(), "<metadata"),
                    (b"<I:PGFREF".as_slice(), b"</I:PGFREF>".as_slice(), "<i:pgfRef"),
                    (b"<I:PGF".as_slice(), b"</I:PGF>".as_slice(), "<i:pgf"),
                ] {
                    if starts_ascii_ci(i, open_upper) {
                        let after = bytes.get(i + open_upper.len()).copied();
                        if matches!(
                            after,
                            Some(b'>')
                                | Some(b' ')
                                | Some(b'\t')
                                | Some(b'\n')
                                | Some(b'\r')
                                | Some(b'/')
                        ) {
                            let (gt_abs, is_self_close) = find_opening_tag_end(bytes, i, label)?;
                            if is_self_close {
                                reject_forbidden_in_raw_block(&raw[i..=gt_abs])?;
                                i = gt_abs + 1;
                                stripped_tag = true;
                                break;
                            }
                            // Scan for matching close tag while skipping comments/CDATA and
                            // rejecting nested opening tags of the same metadata element.
                            let mut scan = gt_abs + 1;
                            let mut close_end: Option<usize> = None;
                            while scan < bytes.len() {
                                if bytes[scan] == b'<' {
                                    if bytes[scan..].starts_with(b"<!--") {
                                        let Some(c_end) = raw[scan + 4..].find("-->") else {
                                            return Err(FirewallError::XmlParse(
                                                "unclosed XML comment inside metadata".to_string(),
                                            ));
                                        };
                                        scan += 4 + c_end + 3;
                                        continue;
                                    }
                                    if bytes[scan..].starts_with(b"<![CDATA[") {
                                        let Some(c_end) = raw[scan + 9..].find("]]>") else {
                                            return Err(FirewallError::XmlParse(
                                                "unclosed CDATA inside metadata".to_string(),
                                            ));
                                        };
                                        scan += 9 + c_end + 3;
                                        continue;
                                    }
                                    if starts_ascii_ci(scan, close_upper) {
                                        close_end = Some(scan + close_upper.len());
                                        break;
                                    }
                                    if starts_ascii_ci(scan, open_upper) {
                                        let nested_after =
                                            bytes.get(scan + open_upper.len()).copied();
                                        if matches!(
                                            nested_after,
                                            Some(b'>')
                                                | Some(b' ')
                                                | Some(b'\t')
                                                | Some(b'\n')
                                                | Some(b'\r')
                                                | Some(b'/')
                                        ) {
                                            return Err(FirewallError::XmlParse(format!(
                                                "nested {label}> block forbidden"
                                            )));
                                        }
                                    }
                                }
                                scan += 1;
                            }
                            let Some(block_end) = close_end else {
                                return Err(FirewallError::XmlParse(format!(
                                    "unclosed {label} metadata block"
                                )));
                            };
                            reject_forbidden_in_raw_block(&raw[i..block_end])?;
                            i = block_end;
                            stripped_tag = true;
                            break;
                        }
                    }
                }
                if stripped_tag {
                    continue;
                }
            }
        }

        // Copy through next '<' (or end of string) in one bulk slice copy on ASCII '<' byte
        // boundaries so multi-byte UTF-8 chars (e.g. BOM `\u{FEFF}`) never panic (`#53 #4`).
        let next_lt = bytes[i + 1..]
            .iter()
            .position(|&b| b == b'<')
            .map(|rel| i + 1 + rel)
            .unwrap_or(bytes.len());
        out.push_str(&raw[i..next_lt]);
        i = next_lt;
    }

    Ok(out)
}

fn is_strippable_editor_node(node: roxmltree::Node<'_, '_>) -> bool {
    let local = node.tag_name().name().to_ascii_lowercase();
    if STRIPPABLE_EDITOR_ELEMENTS.contains(&local.as_str()) {
        return true;
    }
    if let Some(ns) = node.tag_name().namespace() {
        if ns.contains("inkscape")
            || ns.contains("sodipodi")
            || ns.contains("ns.adobe.com")
            || ns.contains("purl.org/dc")
            || ns.contains("creativecommons.org/ns")
            || ns.contains("w3.org/1999/02/22-rdf-syntax-ns")
        {
            return true;
        }
    }
    false
}

/// Extract `#target` id from `<use href="#id" />` or `<use xlink:href="#id" />`, rejecting
/// dual `href` + `xlink:href` precedence ambiguity or non-fragment targets (SEC-07).
fn extract_use_target<'a>(node: roxmltree::Node<'a, 'a>) -> Result<Option<&'a str>, FirewallError> {
    let mut found: Option<&'a str> = None;
    for attr in node.attributes() {
        let name = attr.name();
        if name == "href" || name.ends_with(":href") {
            if found.is_some() {
                return Err(FirewallError::UnsafeUriOrHandler {
                    attr: name.to_string(),
                    detail: "ambiguous duplicate href and xlink:href on <use> forbidden"
                        .to_string(),
                });
            }
            let v = attr.value().trim();
            let Some(id) = v.strip_prefix('#').filter(|s| !s.is_empty()) else {
                return Err(FirewallError::UnsafeUriOrHandler {
                    attr: name.to_string(),
                    detail: "<use> href must be an internal #fragment".to_string(),
                });
            };
            found = Some(id);
        }
    }
    Ok(found)
}

/// Count the total nodes produced by expanding a `<use>` target subtree (recursively expanding
/// nested `<use>` elements while enforcing cycle, depth, and cumulative expansion limits).
fn count_use_target_expansion<'a>(
    node: roxmltree::Node<'a, 'a>,
    id_map: &HashMap<&'a str, roxmltree::Node<'a, 'a>>,
    visiting: &mut HashSet<&'a str>,
    use_depth: usize,
    cfg: &FirewallConfig,
    memo: &mut HashMap<(roxmltree::NodeId, usize), usize>,
) -> Result<usize, FirewallError> {
    if use_depth > cfg.max_use_depth {
        return Err(FirewallError::UseExpansionBomb(format!(
            "<use> nesting depth exceeded {}",
            cfg.max_use_depth
        )));
    }
    if let Some(&cached) = memo.get(&(node.id(), use_depth)) {
        return Ok(cached);
    }

    let mut total: usize = 1;
    if node.tag_name().name().eq_ignore_ascii_case("use") {
        if let Some(target_id) = extract_use_target(node)? {
            if !visiting.insert(target_id) {
                return Err(FirewallError::UseExpansionBomb(format!(
                    "cyclic <use> reference on #{target_id}"
                )));
            }
            if let Some(&target_node) = id_map.get(target_id) {
                let sub = count_use_target_expansion(
                    target_node,
                    id_map,
                    visiting,
                    use_depth + 1,
                    cfg,
                    memo,
                )?;
                total = total.saturating_add(sub);
                if total > cfg.max_use_expanded_nodes {
                    return Err(FirewallError::UseExpansionBomb(format!(
                        "transitive <use> expansion exceeded {} nodes",
                        cfg.max_use_expanded_nodes
                    )));
                }
            }
            visiting.remove(target_id);
        }
    }

    for child in node.children().filter(|c| c.is_element()) {
        if is_strippable_editor_node(child) {
            continue;
        }
        let sub = count_use_target_expansion(child, id_map, visiting, use_depth, cfg, memo)?;
        total = total.saturating_add(sub);
        if total > cfg.max_use_expanded_nodes {
            return Err(FirewallError::UseExpansionBomb(format!(
                "transitive <use> expansion exceeded {} nodes",
                cfg.max_use_expanded_nodes
            )));
        }
    }

    memo.insert((node.id(), use_depth), total);
    Ok(total)
}

/// Measure total nodes expanded by `<use>` elements separately from regular DOM elements so
/// benign 2,001–8,000-path BioArt/SciDraw SVGs with harmless `<use>` references pass while
/// exponential, cyclic, or wide `<use>` bombs are still rejected in <1 ms.
fn count_document_use_expansion<'a>(
    root: roxmltree::Node<'a, 'a>,
    id_map: &HashMap<&'a str, roxmltree::Node<'a, 'a>>,
    cfg: &FirewallConfig,
) -> Result<usize, FirewallError> {
    let mut visiting = HashSet::new();
    let mut memo = HashMap::new();
    let mut total_use_expanded: usize = 0;

    // Iterative walk over all non-strippable elements, tracking whether we are inside <defs>.
    let mut stack: Vec<(roxmltree::Node<'a, 'a>, bool)> = vec![(root, false)];
    while let Some((node, in_defs)) = stack.pop() {
        if is_strippable_editor_node(node) {
            continue;
        }
        let tag_l = node.tag_name().name().to_ascii_lowercase();
        let next_in_defs = in_defs || tag_l == "defs";

        if tag_l == "use" {
            if let Some(target_id) = extract_use_target(node)? {
                if !visiting.insert(target_id) {
                    return Err(FirewallError::UseExpansionBomb(format!(
                        "cyclic <use> reference on #{target_id}"
                    )));
                }
                if let Some(&target_node) = id_map.get(target_id) {
                    let expanded = count_use_target_expansion(
                        target_node,
                        id_map,
                        &mut visiting,
                        1,
                        cfg,
                        &mut memo,
                    )?;
                    // Only accumulate active (non-<defs>) instantiations into the document budget,
                    // while still verifying every <defs> <use> for cycles and depth bombs.
                    if !in_defs {
                        total_use_expanded = total_use_expanded.saturating_add(expanded);
                        if total_use_expanded > cfg.max_use_expanded_nodes {
                            return Err(FirewallError::UseExpansionBomb(format!(
                                "transitive <use> expansion exceeded {} nodes",
                                cfg.max_use_expanded_nodes
                            )));
                        }
                    }
                }
                visiting.remove(target_id);
            }
            continue;
        }

        for child in node.children().filter(|c| c.is_element()) {
            stack.push((child, next_in_defs));
        }
    }

    Ok(total_use_expanded)
}

/// Emit clean, namespace-normalized SVG XML (`<ns0:svg>` → `<svg>`) with editor bloat and
/// embedded raster metadata chunks stripped.
fn serialize_sanitized_tree(
    doc: &roxmltree::Document<'_>,
    rewritten_attrs: &HashMap<(roxmltree::NodeId, String), String>,
) -> String {
    let mut w = xmlwriter::XmlWriter::new(xmlwriter::Options {
        indent: xmlwriter::Indent::None,
        ..Default::default()
    });
    let root = doc.root_element();
    write_node_recursive(root, true, rewritten_attrs, &mut w);
    w.end_document()
}

fn write_node_recursive(
    node: roxmltree::Node<'_, '_>,
    is_root: bool,
    rewritten_attrs: &HashMap<(roxmltree::NodeId, String), String>,
    w: &mut xmlwriter::XmlWriter,
) {
    if is_strippable_editor_node(node) {
        return;
    }

    let tag = node.tag_name().name();
    w.start_element(tag);

    if is_root {
        w.write_attribute("xmlns", "http://www.w3.org/2000/svg");
        w.write_attribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
    }

    for attr in node.attributes() {
        let name = attr.name();
        if let Some(ns) = attr.namespace() {
            if ns == "http://www.w3.org/1999/xlink" && name == "href" {
                let val = rewritten_attrs
                    .get(&(node.id(), "xlink:href".to_string()))
                    .map(String::as_str)
                    .unwrap_or_else(|| attr.value());
                w.write_attribute("xlink:href", val);
                continue;
            }
            if ns == "http://www.w3.org/XML/1998/namespace" {
                w.write_attribute(&format!("xml:{name}"), attr.value());
                continue;
            }
            // Drop all editor and unrecognized XML namespaces so custom prefixes (e.g. `x:id`)
            // can NEVER be promoted to unprefixed SVG attributes (`#53 #2`).
            continue;
        }
        if name == "xmlns" || name.starts_with("xmlns:") {
            continue;
        }
        let val = rewritten_attrs
            .get(&(node.id(), name.to_string()))
            .map(String::as_str)
            .unwrap_or_else(|| attr.value());
        w.write_attribute(name, val);
    }

    for child in node.children() {
        if child.is_element() {
            write_node_recursive(child, false, rewritten_attrs, w);
        } else if child.is_text() {
            if let Some(t) = child.text() {
                if !t.trim().is_empty() || tag == "text" || tag == "tspan" || tag == "style" {
                    w.write_text(t);
                }
            }
        }
    }

    w.end_element();
}

/// Run the full Fail-Closed Security Firewall BEFORE `usvg` touches any bytes.
pub fn sanitize_and_validate(
    raw_svg: &str,
    cfg: &FirewallConfig,
) -> Result<SanitizedPrepass, FirewallError> {
    let raw_bytes = raw_svg.len();
    let pre = prestrip_safe_metadata(raw_svg, cfg.max_raw_bytes)?;
    if pre.len() > cfg.max_raw_bytes {
        return Err(FirewallError::RawSizeExceeded {
            limit: cfg.max_raw_bytes,
            actual: pre.len(),
        });
    }

    let parse_opts = roxmltree::ParsingOptions {
        allow_dtd: false,
        ..Default::default()
    };
    let doc = roxmltree::Document::parse_with_options(&pre, parse_opts)
        .map_err(|e| FirewallError::XmlParse(e.to_string()))?;

    let root = doc.root_element();
    if !root.tag_name().name().eq_ignore_ascii_case("svg") {
        return Err(FirewallError::InvalidRoot);
    }

    let mut element_count: usize = 0;
    let mut max_depth: usize = 0;
    let mut id_map: HashMap<&str, roxmltree::Node<'_, '_>> = HashMap::new();
    let mut rewritten_attrs: HashMap<(roxmltree::NodeId, String), String> = HashMap::new();
    let mut has_use = false;

    // Iterative DFS with depth tracking (reuse one child buffer for zero per-node heap allocs).
    let mut stack: Vec<(roxmltree::Node<'_, '_>, usize)> = vec![(root, 1)];
    let mut child_buf: Vec<roxmltree::Node<'_, '_>> = Vec::with_capacity(16);
    while let Some((node, depth)) = stack.pop() {
        if is_strippable_editor_node(node) {
            scan_strippable_subtree_for_forbidden(node)?;
            continue;
        }
        if depth > cfg.max_xml_depth {
            return Err(FirewallError::DepthExceeded(cfg.max_xml_depth));
        }
        max_depth = max_depth.max(depth);
        element_count += 1;
        if element_count > cfg.max_elements {
            return Err(FirewallError::NodeCountExceeded(cfg.max_elements));
        }

        let tag_l = node.tag_name().name().to_ascii_lowercase();
        if FORBIDDEN_ELEMENTS.contains(&tag_l.as_str()) {
            return Err(FirewallError::ForbiddenElement(tag_l));
        }
        if (tag_l == "image" || tag_l == "feimage") && !cfg.allow_embedded_raster {
            let has_non_fragment_href = node
                .attributes()
                .filter(|a| a.name() == "href" || a.name().ends_with(":href"))
                .any(|a| !a.value().trim().starts_with('#'));
            if tag_l == "image" || has_non_fragment_href {
                let preview = node
                    .attributes()
                    .find(|a| a.name() == "href" || a.name().ends_with(":href"))
                    .map(|a| a.value().chars().take(48).collect::<String>())
                    .unwrap_or_else(|| tag_l.clone());
                return Err(FirewallError::EmbeddedRasterDisallowed(preview));
            }
        }
        if tag_l == "style" {
            // Reject any element child inside `<style>` and validate the concatenated text of
            // all text children so XML comments (`ur<!-- -->l(...)`) cannot split tokens (`#53 #1`).
            if let Some(el) = node.children().find(|c| c.is_element()) {
                return Err(FirewallError::ForbiddenElement(
                    el.tag_name().name().to_ascii_lowercase(),
                ));
            }
            let mut combined_css = String::new();
            for child in node.children().filter(|c| c.is_text()) {
                if let Some(css) = child.text() {
                    combined_css.push_str(css);
                }
            }
            if !combined_css.is_empty() {
                check_style_text_safety(&combined_css)?;
            }
        }
        if tag_l == "use" {
            let _ = extract_use_target(node)?;
            has_use = true;
        }
        if let Some(id) = node.attribute("id") {
            if id_map.insert(id, node).is_some() {
                return Err(FirewallError::XmlParse(format!(
                    "duplicate id attribute '{id}' forbidden"
                )));
            }
        }

        for attr in node.attributes() {
            let attr_key = if attr.namespace() == Some("http://www.w3.org/1999/xlink")
                && attr.name() == "href"
            {
                "xlink:href"
            } else {
                attr.name()
            };
            if let Some(clean_val) =
                check_attribute_safety(&tag_l, attr_key, attr.value(), cfg.allow_embedded_raster)?
            {
                rewritten_attrs.insert((node.id(), attr_key.to_string()), clean_val);
            }
        }

        // Push children in reverse document order so stack pop visits true pre-order (`#53 #2`).
        child_buf.clear();
        child_buf.extend(node.children().filter(|c| c.is_element()));
        for child in child_buf.drain(..).rev() {
            stack.push((child, depth + 1));
        }
    }

    // Run transitive <use> Billion-Laughs DAG expansion check (R-16), decoupled from base DOM count
    let expanded_use_nodes = if has_use {
        let expanded = count_document_use_expansion(root, &id_map, cfg)?;
        if element_count.saturating_add(expanded) > cfg.max_elements {
            return Err(FirewallError::NodeCountExceeded(cfg.max_elements));
        }
        expanded
    } else {
        0
    };

    let clean_xml = serialize_sanitized_tree(&doc, &rewritten_attrs);
    let stripped_bytes = raw_bytes
        .saturating_sub(clean_xml.len())
        .max(raw_bytes.saturating_sub(pre.len()));

    Ok(SanitizedPrepass {
        clean_xml,
        raw_bytes,
        stripped_bytes,
        element_count,
        max_depth,
        expanded_use_nodes,
    })
}
