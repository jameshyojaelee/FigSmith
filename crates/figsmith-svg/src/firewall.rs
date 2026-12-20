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
];

const STRIPPABLE_EDITOR_ELEMENTS: &[&str] = &[
    "metadata",
    "namedview",
    "pgf",
    "pgfref",
    "switch",
];

/// Strip CSS `/* ... */` comments, backslash escapes (simple hex/char), and ASCII whitespace/control
/// characters to defeat `j/**/avascript:` and `j\61vascript:` obfuscation.
fn strip_css_comments_and_ws(input: &str) -> String {
    let bytes = input.as_bytes();
    let mut out = String::with_capacity(input.len());
    let mut i = 0;
    while i < bytes.len() {
        if i + 1 < bytes.len() && bytes[i] == b'/' && bytes[i + 1] == b'*' {
            i += 2;
            while i + 1 < bytes.len() && !(bytes[i] == b'*' && bytes[i + 1] == b'/') {
                i += 1;
            }
            i = (i + 2).min(bytes.len());
            continue;
        }
        if bytes[i] == b'\\' && i + 1 < bytes.len() {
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
        let ch = bytes[i] as char;
        if !ch.is_ascii_whitespace() && !ch.is_ascii_control() {
            out.push(ch.to_ascii_lowercase());
        }
        i += 1;
    }
    out
}

/// Inspect EVERY `url(...)` invocation in a CSS/attribute value, ensuring all references are internal `#id`.
fn check_all_css_urls(compact: &str, attr_name: &str) -> Result<(), FirewallError> {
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

fn check_active_schemes(compact: &str, attr_name: &str) -> Result<(), FirewallError> {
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
        || compact.contains("data:text/xml")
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

fn check_attribute_safety(attr_name: &str, attr_val: &str) -> Result<(), FirewallError> {
    let name_l = attr_name.to_ascii_lowercase();
    if name_l.starts_with("on") && name_l.len() > 2 {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: attr_name.to_string(),
            detail: "inline event handler forbidden".to_string(),
        });
    }

    let compact = strip_css_comments_and_ws(attr_val);
    check_active_schemes(&compact, attr_name)?;
    check_all_css_urls(&compact, attr_name)?;

    // Block external href/xlink:href/src on non-xmlns attributes
    if (name_l == "href" || name_l == "src")
        && (compact.starts_with("http://")
            || compact.starts_with("https://")
            || compact.starts_with("file://")
            || compact.starts_with("ftp://")
            || compact.starts_with("//"))
    {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: attr_name.to_string(),
            detail: "external network/file href forbidden".to_string(),
        });
    }

    Ok(())
}

/// Inspect `<style>` element CSS text for `@import`, script URIs, and external `url(...)` leaks.
fn check_style_text_safety(css_text: &str) -> Result<(), FirewallError> {
    let compact = strip_css_comments_and_ws(css_text);
    check_active_schemes(&compact, "<style>")?;
    check_all_css_urls(&compact, "<style>")?;
    if compact.contains("@import") {
        return Err(FirewallError::UnsafeUriOrHandler {
            attr: "<style>".to_string(),
            detail: "CSS @import forbidden".to_string(),
        });
    }
    Ok(())
}

/// Pre-strip harmless external-only W3C SVG `<!DOCTYPE svg ...>` headers (strictly rejecting ANY
/// `<!ENTITY`, `<!ELEMENT`, `<!ATTLIST`, or internal DTD subset `[...]`) and strip huge Adobe
/// Illustrator `<metadata>` / `<i:pgf>` bloat before `roxmltree` parses.
fn prestrip_safe_metadata(raw: &str, max_raw_bytes: usize) -> Result<String, FirewallError> {
    // Hard pre-strip cap to prevent OOM on gigantic hostile payloads before metadata stripping.
    let prestrip_cap = max_raw_bytes.saturating_mul(8).max(16 * 1024 * 1024);
    if raw.len() > prestrip_cap {
        return Err(FirewallError::RawSizeExceeded {
            limit: max_raw_bytes,
            actual: raw.len(),
        });
    }

    let upper = raw.to_ascii_uppercase();
    if upper.contains("<!ENTITY") || upper.contains("<!ELEMENT") || upper.contains("<!ATTLIST") {
        return Err(FirewallError::DtdDisallowed);
    }

    let mut out = raw.to_string();

    // Safely strip entity-free W3C SVG DOCTYPE headers (case-insensitive, zero internal subset `[`)
    loop {
        let out_u = out.to_ascii_uppercase();
        let Some(start) = out_u.find("<!DOCTYPE") else {
            break;
        };
        let Some(end_rel) = out[start..].find('>') else {
            return Err(FirewallError::DtdDisallowed);
        };
        let decl = &out[start..start + end_rel + 1];
        let decl_u = &out_u[start..start + end_rel + 1];
        if decl.contains('[') || !decl_u.starts_with("<!DOCTYPE SVG") {
            return Err(FirewallError::DtdDisallowed);
        }
        out.replace_range(start..start + end_rel + 1, "");
    }

    // Fast byte-safe removal of `<metadata ...>...</metadata>` and `<i:pgf ...>...</i:pgf>`
    for tag in ["metadata", "i:pgf", "i:pgfRef"] {
        let open_pat = format!("<{tag}");
        let close_pat = format!("</{tag}>");
        while let Some(start) = out.find(&open_pat) {
            let after = out.as_bytes().get(start + open_pat.len()).copied();
            if !matches!(
                after,
                Some(b'>') | Some(b' ') | Some(b'\t') | Some(b'\n') | Some(b'\r') | Some(b'/')
            ) {
                break;
            }
            if let Some(end_rel) = out[start..].find(&close_pat) {
                let end = start + end_rel + close_pat.len();
                out.replace_range(start..end, "");
            } else if let Some(self_close) = out[start..].find("/>") {
                out.replace_range(start..start + self_close + 2, "");
            } else {
                break;
            }
        }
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

/// Extract `#target` id from `<use href="#id" />` or `<use xlink:href="#id" />`.
fn extract_use_target<'a>(node: roxmltree::Node<'a, 'a>) -> Option<&'a str> {
    for attr in node.attributes() {
        let name = attr.name();
        if name == "href" || name.ends_with(":href") {
            let v = attr.value().trim();
            if let Some(id) = v.strip_prefix('#') {
                return Some(id);
            }
        }
    }
    None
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
        if let Some(target_id) = extract_use_target(node) {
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
            if let Some(target_id) = extract_use_target(node) {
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
            if ns.contains("inkscape")
                || ns.contains("sodipodi")
                || ns.contains("ns.adobe.com")
                || ns.contains("serif.com")
                || ns.contains("vecta.io")
            {
                continue;
            }
            if ns == "http://www.w3.org/1999/xlink" && name == "href" {
                w.write_attribute("xlink:href", attr.value());
                continue;
            }
            if ns == "http://www.w3.org/XML/1998/namespace" {
                w.write_attribute(&format!("xml:{name}"), attr.value());
                continue;
            }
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

    // Iterative DFS with depth tracking
    let mut stack: Vec<(roxmltree::Node<'_, '_>, usize)> = vec![(root, 1)];
    while let Some((node, depth)) = stack.pop() {
        if is_strippable_editor_node(node) {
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
        if tag_l == "image" && !cfg.allow_embedded_raster {
            let preview = node
                .attributes()
                .find(|a| a.name() == "href" || a.name().ends_with(":href"))
                .map(|a| a.value().chars().take(48).collect::<String>())
                .unwrap_or_else(|| "image".to_string());
            return Err(FirewallError::EmbeddedRasterDisallowed(preview));
        }
        if tag_l == "style" {
            for child in node.children().filter(|c| c.is_text()) {
                if let Some(css) = child.text() {
                    check_style_text_safety(css)?;
                }
            }
        }
        if tag_l == "use" {
            has_use = true;
        }
        if let Some(id) = node.attribute("id") {
            id_map.insert(id, node);
        }

        for attr in node.attributes() {
            check_attribute_safety(attr.name(), attr.value())?;
        }

        for child in node.children().filter(|c| c.is_element()) {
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
