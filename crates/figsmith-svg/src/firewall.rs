use std::collections::{HashMap, HashSet};
use thiserror::Error;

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

/// Fail closed if a stripped metadata/editor block conceals any forbidden active element or
/// script URI scheme (`P0-FS-2`).
fn reject_forbidden_in_raw_block(block: &str) -> Result<(), FirewallError> {
    let lower = block.to_ascii_lowercase();
    for tag in FORBIDDEN_ELEMENTS {
        let pat = format!("<{tag}");
        let mut cursor = lower.as_str();
        while let Some(pos) = cursor.find(&pat) {
            let after = cursor.as_bytes().get(pos + pat.len()).copied();
            if matches!(
                after,
                None | Some(b'>')
                    | Some(b'/')
                    | Some(b' ')
                    | Some(b'\t')
                    | Some(b'\n')
                    | Some(b'\r')
            ) {
                return Err(FirewallError::ForbiddenElement((*tag).to_string()));
            }
            cursor = &cursor[pos + pat.len()..];
        }
    }
    if lower.contains("javascript:") || lower.contains("vbscript:") {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: "<metadata>".to_string(),
            detail: "script URI scheme forbidden inside metadata block".to_string(),
        });
    }
    Ok(())
}

/// Recursively scan a strippable editor subtree (e.g. `<metadata>`, `<i:pgf>`) so forbidden
/// active elements or inline `on*` event handlers can never hide inside skipped nodes (`P0-FS-2`).
fn scan_strippable_subtree_for_forbidden(root: roxmltree::Node<'_, '_>) -> Result<(), FirewallError> {
    let mut stack = vec![root];
    while let Some(node) = stack.pop() {
        let tag_l = node.tag_name().name().to_ascii_lowercase();
        if FORBIDDEN_ELEMENTS.contains(&tag_l.as_str()) {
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

fn check_attribute_safety(
    tag_l: &str,
    attr_name: &str,
    attr_val: &str,
    allow_embedded_raster: bool,
) -> Result<(), FirewallError> {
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
    }

    Ok(())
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

/// Single-pass O(N) pre-strip of harmless external-only W3C SVG `<!DOCTYPE svg ...>` header
/// (at most one DOCTYPE; strictly rejecting ANY `<!ENTITY`, `<!ELEMENT`, `<!ATTLIST`, or internal
/// DTD subset `[...]`) and huge Adobe Illustrator `<metadata>` / `<i:pgf>` / `<i:pgfRef>` bloat
/// before `roxmltree` parses (SEC-12).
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

            // Single-pass removal of `<metadata>`, `<i:pgf>`, `<i:pgfRef>`.
            if matches!(next_b, Some(b'm' | b'i')) {
                let mut stripped_tag = false;
                for (open_pat, close_pat) in [
                    ("<metadata", "</metadata>"),
                    ("<i:pgfRef", "</i:pgfRef>"),
                    ("<i:pgf", "</i:pgf>"),
                ] {
                    if raw[i..].starts_with(open_pat) {
                        let after = bytes.get(i + open_pat.len()).copied();
                        if matches!(
                            after,
                            Some(b'>')
                                | Some(b' ')
                                | Some(b'\t')
                                | Some(b'\n')
                                | Some(b'\r')
                                | Some(b'/')
                        ) {
                            // Determine whether this tag is self-closing before scanning for close_pat.
                            let Some(gt_rel) = bytes[i..].iter().position(|&b| b == b'>') else {
                                return Err(FirewallError::XmlParse(format!(
                                    "unclosed {open_pat} opening tag"
                                )));
                            };
                            let is_self_close = gt_rel > 0 && bytes[i + gt_rel - 1] == b'/';
                            if is_self_close {
                                i += gt_rel + 1;
                                stripped_tag = true;
                                break;
                            }
                            let Some(close_rel) = raw[i + gt_rel + 1..].find(close_pat) else {
                                return Err(FirewallError::XmlParse(format!(
                                    "unclosed {open_pat} metadata block"
                                )));
                            };
                            let block_end = i + gt_rel + 1 + close_rel + close_pat.len();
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

/// Emit clean, namespace-normalized SVG XML (`<ns0:svg>` → `<svg>`) with editor bloat stripped.
fn serialize_sanitized_tree(doc: &roxmltree::Document<'_>) -> String {
    let mut w = xmlwriter::XmlWriter::new(xmlwriter::Options {
        indent: xmlwriter::Indent::None,
        ..Default::default()
    });
    let root = doc.root_element();
    write_node_recursive(root, true, &mut w);
    w.end_document()
}

fn write_node_recursive(
    node: roxmltree::Node<'_, '_>,
    is_root: bool,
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
                w.write_attribute("xlink:href", attr.value());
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
        w.write_attribute(name, attr.value());
    }

    for child in node.children() {
        if child.is_element() {
            write_node_recursive(child, false, w);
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
            check_attribute_safety(&tag_l, attr.name(), attr.value(), cfg.allow_embedded_raster)?;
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

    let clean_xml = serialize_sanitized_tree(&doc);
    let stripped_bytes = raw_bytes.saturating_sub(clean_xml.len());

    Ok(SanitizedPrepass {
        clean_xml,
        raw_bytes,
        stripped_bytes,
        element_count,
        max_depth,
        expanded_use_nodes,
    })
}
