//! Adobe Illustrator, Inkscape, Affinity Designer, and Artcraft lossless SVG interop.
//!
//! Adobe Illustrator interprets unitless SVG viewBox coordinates at **72 pt/in** (PostScript
//! points), whereas web browsers and modern Inkscape use **96 px/in** CSS pixels. Exporting an
//! SVG with `width="{W}mm" height="{H}mm"` and a `viewBox` sized in **exact 72-dpi PostScript
//! points** (`0 0 {W*72/25.4} {H*72/25.4}`), paired with an inner artboard scale transform,
//! ensures Adobe Illustrator opens the document at **100.00% exact physical millimeter
//! dimensions** (eliminating Illustrator's 96-to-72-DPI 1.333x shrink bug).
//!
//! Additional guarantees:
//! - Preserves clean top-level `<g id="Layer_..." data-name="...">` layer groups plus optional
//!   `inkscape:groupmode="layer"` / `inkscape:label="..."` attributes.
//! - Resolves CSS `var(--...)` custom properties, `<style>` class rules, and inline `style=""`
//!   declarations into explicit SVG presentation attributes so Illustrator never drops fills or
//!   strokes.
//! - Keeps live editable `<text>` elements with Illustrator-friendly font stacks
//!   (`Arimo, Arial, Helvetica, sans-serif`).
//! - Embeds optional `<metadata id="figsmith-roundtrip" data-format="figsmith.v1">` XML-escaped
//!   JSON for lossless FigSmith <-> Illustrator round-tripping.

use std::collections::{BTreeMap, BTreeSet};

use roxmltree::{Document, Node, NodeType};
use serde::{Deserialize, Serialize};

/// Adobe Illustrator internal coordinate resolution (72 PostScript points per inch).
pub const ILLUSTRATOR_DPI: f64 = 72.0;
/// Millimetres per inch.
pub const MM_PER_INCH: f64 = 25.4;
/// Exact conversion factor from millimetres to 72-dpi PostScript points (`72 / 25.4`).
pub const MM_TO_PT: f64 = ILLUSTRATOR_DPI / MM_PER_INCH;
/// Illustrator-friendly live editable font stack.
pub const ILLUSTRATOR_FONT_STACK: &str = "Arimo, Arial, Helvetica, sans-serif";
/// `<metadata>` element `id` carrying FigSmith round-trip JSON.
pub const ROUNDTRIP_METADATA_ID: &str = "figsmith-roundtrip";
/// `<metadata>` `data-format` value for round-trip payloads.
pub const ROUNDTRIP_DATA_FORMAT: &str = "figsmith.v1";

const MAX_TOKEN_DEPTH: usize = 16;
const MAX_XML_DEPTH: usize = 64;
const MAX_VAR_EXPAND_FLOOR_BYTES: usize = 8 * 1024 * 1024;
/// Physical artboard dimension ceiling in millimetres (`50 m`).
pub const MAX_ARTBOARD_MM: f64 = 50_000.0;
const INKSCAPE_NS: &str = "http://www.inkscape.org/namespaces/inkscape";
const XLINK_NS: &str = "http://www.w3.org/1999/xlink";
const XML_NS: &str = "http://www.w3.org/XML/1998/namespace";

/// Options controlling [`export_illustrator_svg`].
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct IllustratorSvgOptions {
    /// Physical artboard width in millimetres.
    pub width_mm: f64,
    /// Physical artboard height in millimetres.
    pub height_mm: f64,
    /// Document title emitted in `<title>`.
    pub title: String,
    /// Optional journal preset slug (e.g. `"nature-2col"`).
    pub journal_preset: Option<String>,
    /// Keep live editable `<text>` elements with Illustrator-compatible font stacks.
    pub preserve_editable_text: bool,
    /// Optional FigSmith JSON payload embedded inside
    /// `<metadata id="figsmith-roundtrip" data-format="figsmith.v1">`.
    pub embed_figsmith_roundtrip_json: Option<String>,
    /// Emit `inkscape:groupmode="layer"` and `inkscape:label="..."` on top-level layers
    /// alongside `id="Layer_..."` and `data-name="..."`.
    pub include_inkscape_layer_attrs: bool,
}

impl Default for IllustratorSvgOptions {
    fn default() -> Self {
        Self {
            width_mm: 183.0,
            height_mm: 120.0,
            title: "FigSmith Figure".to_string(),
            journal_preset: None,
            preserve_editable_text: true,
            embed_figsmith_roundtrip_json: None,
            include_inkscape_layer_attrs: true,
        }
    }
}

/// Convert millimetres to Adobe Illustrator PostScript points (`mm * 72 / 25.4`).
pub fn mm_to_illustrator_pt(mm: f64) -> f64 {
    mm * MM_TO_PT
}

/// Convert Adobe Illustrator PostScript points to millimetres (`pt * 25.4 / 72`).
pub fn illustrator_pt_to_mm(pt: f64) -> f64 {
    pt / MM_TO_PT
}

/// Export a raw FigSmith SVG into an Adobe Illustrator-exact 72-dpi PostScript-pt SVG.
pub fn export_illustrator_svg(
    raw_svg: &str,
    opts: &IllustratorSvgOptions,
) -> Result<String, String> {
    if !(opts.width_mm.is_finite()
        && opts.height_mm.is_finite()
        && opts.width_mm > 0.0
        && opts.height_mm > 0.0
        && opts.width_mm <= MAX_ARTBOARD_MM
        && opts.height_mm <= MAX_ARTBOARD_MM)
    {
        return Err(format!(
            "invalid artboard dimensions: {} x {} mm (must be finite, > 0, and <= {} mm)",
            opts.width_mm, opts.height_mm, MAX_ARTBOARD_MM
        ));
    }
    let trimmed = raw_svg.trim();
    if trimmed.is_empty() {
        return Err("empty SVG input".to_string());
    }

    // 1. Resolve CSS custom properties (`var(--token, fallback)`) across the entire SVG text.
    let resolved_svg = flatten_css_vars(trimmed)?;

    // 2. Parse XML structure.
    let doc = Document::parse(&resolved_svg).map_err(|e| format!("SVG parse error: {e}"))?;
    let root = doc.root_element();
    if root.tag_name().name() != "svg" {
        return Err(format!(
            "expected root <svg> element, found <{}>",
            root.tag_name().name()
        ));
    }

    // 3. Collect CSS class / element rules from any `<style>` blocks inside the SVG.
    let style_rules = collect_style_rules(root);

    // 4. Compute source coordinate system and exact 72-dpi PostScript pt scaling.
    let (min_x, min_y, src_w, src_h) = detect_source_viewbox(root, opts.width_mm, opts.height_mm)?;
    let vb_w_pt = mm_to_illustrator_pt(opts.width_mm);
    let vb_h_pt = mm_to_illustrator_pt(opts.height_mm);
    let sx = vb_w_pt / src_w;
    let sy = vb_h_pt / src_h;
    if !(vb_w_pt.is_finite()
        && vb_h_pt.is_finite()
        && vb_w_pt > 0.0
        && vb_h_pt > 0.0
        && sx.is_finite()
        && sy.is_finite()
        && sx > 0.0
        && sy > 0.0)
    {
        return Err(format!(
            "invalid computed PostScript artboard dimensions: {} x {} pt",
            vb_w_pt, vb_h_pt
        ));
    }

    let mut out = String::with_capacity(resolved_svg.len() + 2048);
    out.push_str("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n");
    out.push_str("<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink=\"http://www.w3.org/1999/xlink\"");
    if opts.include_inkscape_layer_attrs {
        out.push_str(" xmlns:inkscape=\"http://www.inkscape.org/namespaces/inkscape\"");
    }
    out.push_str(&format!(
        " version=\"1.1\" id=\"FigSmith_Document\" width=\"{}mm\" height=\"{}mm\" viewBox=\"0 0 {} {}\" xml:space=\"preserve\">\n",
        fmt_num(opts.width_mm, 4),
        fmt_num(opts.height_mm, 4),
        fmt_num(vb_w_pt, 4),
        fmt_num(vb_h_pt, 4),
    ));

    if !opts.title.is_empty() {
        out.push_str(&format!("<title>{}</title>\n", xml_escape(&opts.title)));
    }
    if let Some(preset) = &opts.journal_preset {
        if !preset.is_empty() {
            out.push_str(&format!(
                "<desc>FigSmith Illustrator-exact 72-dpi SVG (preset: {})</desc>\n",
                xml_escape(preset)
            ));
        }
    }

    // 5. Optional FigSmith round-trip metadata payload.
    if let Some(json) = &opts.embed_figsmith_roundtrip_json {
        let preset_attr = match &opts.journal_preset {
            Some(p) if !p.is_empty() => {
                format!(" data-journal-preset=\"{}\"", xml_escape(p))
            }
            _ => String::new(),
        };
        out.push_str(&format!(
            "<metadata id=\"{ROUNDTRIP_METADATA_ID}\" data-format=\"{ROUNDTRIP_DATA_FORMAT}\"{preset_attr}>{}</metadata>\n",
            xml_escape(json)
        ));
    }

    // 6. Hoist `<defs>` cleanly (stripping `<style>` and blocked active children).
    let mut defs_buf = String::new();
    for child in root.children().filter(|n| n.is_element()) {
        if child.tag_name().name() == "defs" {
            for def_child in child.children().filter(|n| n.is_element()) {
                let tag = def_child.tag_name().name();
                if is_blocked_element_tag(tag) {
                    continue;
                }
                serialize_node(def_child, &style_rules, opts, &mut defs_buf, false, 2)?;
            }
        }
    }
    if !defs_buf.is_empty() {
        out.push_str("<defs>\n");
        out.push_str(&defs_buf);
        out.push_str("</defs>\n");
    }

    // 7. Build exact 72-dpi artboard transform wrapper.
    let artboard_transform = format_artboard_transform(sx, sy, min_x, min_y);
    out.push_str(&format!(
        "<g id=\"FigSmith_Artboard\" transform=\"{artboard_transform}\">\n"
    ));

    // 8. Emit top-level children, normalizing top-level `<g>` nodes into clean named layers.
    let drawable_children: Vec<Node<'_, '_>> = root
        .children()
        .filter(|n| {
            n.is_element()
                && !matches!(
                    n.tag_name().name(),
                    "defs" | "title" | "desc" | "metadata"
                )
                && !is_blocked_element_tag(n.tag_name().name())
        })
        .collect();

    let has_top_level_group = drawable_children
        .iter()
        .any(|n| n.tag_name().name() == "g");

    let mut used_layer_ids: BTreeSet<String> = BTreeSet::new();
    let mut layer_counter: usize = 0;

    if has_top_level_group {
        for child in drawable_children {
            if child.tag_name().name() == "g" {
                layer_counter += 1;
                serialize_top_level_layer(
                    child,
                    layer_counter,
                    &mut used_layer_ids,
                    &style_rules,
                    opts,
                    &mut out,
                    1,
                )?;
            } else {
                serialize_node(child, &style_rules, opts, &mut out, false, 1)?;
            }
        }
    } else if !drawable_children.is_empty() {
        // Wrap flat artwork into a single named Illustrator layer so the Layers panel is clean.
        out.push_str("<g id=\"Layer_1\" data-name=\"Layer 1\"");
        if opts.include_inkscape_layer_attrs {
            out.push_str(" inkscape:groupmode=\"layer\" inkscape:label=\"Layer 1\"");
        }
        out.push_str(">\n");
        for child in drawable_children {
            serialize_node(child, &style_rules, opts, &mut out, false, 1)?;
        }
        out.push_str("</g>\n");
    }

    out.push_str("</g>\n</svg>\n");
    Ok(out)
}

/// Extract the unescaped JSON payload from `<metadata id="figsmith-roundtrip" data-format="figsmith.v1">`.
pub fn extract_roundtrip_metadata(svg: &str) -> Option<String> {
    let doc = Document::parse(svg).ok()?;
    for node in doc.descendants() {
        if node.is_element()
            && node.tag_name().name() == "metadata"
            && node.attribute("id") == Some(ROUNDTRIP_METADATA_ID)
        {
            let mut text = String::new();
            for child in node.children() {
                if let Some(t) = child.text() {
                    text.push_str(t);
                }
            }
            let trimmed = text.trim();
            if !trimmed.is_empty() {
                return Some(trimmed.to_string());
            }
        }
    }
    None
}

fn format_artboard_transform(sx: f64, sy: f64, min_x: f64, min_y: f64) -> String {
    let scale_part = if (sx - sy).abs() < 1e-9 {
        format!("scale({})", fmt_num(sx, 6))
    } else {
        format!("scale({} {})", fmt_num(sx, 6), fmt_num(sy, 6))
    };
    if min_x.abs() < 1e-9 && min_y.abs() < 1e-9 {
        scale_part
    } else {
        format!(
            "{scale_part} translate({} {})",
            fmt_num(-min_x, 6),
            fmt_num(-min_y, 6)
        )
    }
}

fn detect_source_viewbox(
    root: Node<'_, '_>,
    fallback_w_mm: f64,
    fallback_h_mm: f64,
) -> Result<(f64, f64, f64, f64), String> {
    if let Some(vb) = root.attribute("viewBox") {
        let nums: Vec<f64> = vb
            .split(|c: char| c.is_whitespace() || c == ',')
            .filter(|s| !s.is_empty())
            .map(|s| s.parse::<f64>())
            .collect::<Result<Vec<_>, _>>()
            .map_err(|_| format!("invalid viewBox attribute: {vb}"))?;
        if nums.len() == 4 && nums[2].is_finite() && nums[3].is_finite() && nums[2] > 0.0 && nums[3] > 0.0
        {
            return Ok((nums[0], nums[1], nums[2], nums[3]));
        }
        return Err(format!("invalid viewBox dimensions: {vb}"));
    }

    let w = root
        .attribute("width")
        .and_then(parse_svg_length_user_units)
        .unwrap_or(fallback_w_mm);
    let h = root
        .attribute("height")
        .and_then(parse_svg_length_user_units)
        .unwrap_or(fallback_h_mm);
    if w > 0.0 && h > 0.0 {
        Ok((0.0, 0.0, w, h))
    } else {
        Ok((0.0, 0.0, fallback_w_mm, fallback_h_mm))
    }
}

fn parse_svg_length_user_units(raw: &str) -> Option<f64> {
    let s = raw.trim();
    if s.is_empty() || s.ends_with('%') {
        return None;
    }
    let idx = s
        .find(|c: char| !(c.is_ascii_digit() || c == '.' || c == '-' || c == '+' || c == 'e' || c == 'E'))
        .unwrap_or(s.len());
    let val: f64 = s[..idx].parse().ok()?;
    if !val.is_finite() || val <= 0.0 {
        return None;
    }
    let unit = s[idx..].trim().to_ascii_lowercase();
    let px = match unit.as_str() {
        "" | "px" => val,
        "mm" => val * 96.0 / MM_PER_INCH,
        "cm" => val * 10.0 * 96.0 / MM_PER_INCH,
        "in" => val * 96.0,
        "pt" => val * 96.0 / 72.0,
        "pc" => val * 16.0,
        _ => val,
    };
    Some(px)
}

#[derive(Debug, Clone)]
struct CssRule {
    selector: String,
    declarations: Vec<(String, String)>,
}

fn collect_style_rules(root: Node<'_, '_>) -> Vec<CssRule> {
    let mut rules = Vec::new();
    for node in root.descendants() {
        if node.is_element() && node.tag_name().name() == "style" {
            let mut css = String::new();
            for child in node.children() {
                if let Some(t) = child.text() {
                    css.push_str(t);
                }
            }
            parse_css_rules(&css, &mut rules);
        }
    }
    rules
}

fn strip_css_comments(css: &str) -> String {
    let mut out = String::with_capacity(css.len());
    let mut rest = css;
    while let Some(start) = rest.find("/*") {
        out.push_str(&rest[..start]);
        let after = &rest[start + 2..];
        if let Some(end) = after.find("*/") {
            rest = &after[end + 2..];
        } else {
            return out;
        }
    }
    out.push_str(rest);
    out
}

fn parse_css_rules(raw_css: &str, out: &mut Vec<CssRule>) {
    let css = strip_css_comments(raw_css);
    let mut rest = css.as_str();
    while let Some(open) = rest.find('{') {
        let selectors_str = rest[..open].trim();
        let after_open = &rest[open + 1..];
        let Some(close) = after_open.find('}') else {
            break;
        };
        let body = after_open[..close].trim();
        rest = &after_open[close + 1..];

        if selectors_str.starts_with('@') {
            continue;
        }
        let decls = parse_style_declarations(body);
        if decls.is_empty() {
            continue;
        }
        for sel in selectors_str.split(',') {
            let sel = sel.trim();
            if !sel.is_empty() {
                out.push(CssRule {
                    selector: sel.to_string(),
                    declarations: decls.clone(),
                });
            }
        }
    }
}

fn parse_style_declarations(body: &str) -> Vec<(String, String)> {
    let mut decls = Vec::new();
    for part in body.split(';') {
        let trimmed = part.trim();
        if trimmed.is_empty() {
            continue;
        }
        if let Some(colon) = trimmed.find(':') {
            let prop = trimmed[..colon].trim().to_ascii_lowercase();
            let val = trimmed[colon + 1..]
                .trim()
                .trim_end_matches("!important")
                .trim()
                .to_string();
            if !prop.is_empty() && !prop.starts_with("--") && !val.is_empty() {
                decls.push((prop, val));
            }
        }
    }
    decls
}

fn selector_matches(selector: &str, tag: &str, id: Option<&str>, classes: &[&str]) -> Option<u32> {
    let s = selector.trim();
    if s == "*" {
        return Some(0);
    }
    if let Some(req_id) = s.strip_prefix('#') {
        return (id == Some(req_id)).then_some(100);
    }
    if let Some(rest) = s.strip_prefix('.') {
        let req_classes: Vec<&str> = rest.split('.').filter(|c| !c.is_empty()).collect();
        if !req_classes.is_empty() && req_classes.iter().all(|rc| classes.contains(rc)) {
            return Some(10 * req_classes.len() as u32);
        }
        return None;
    }
    if let Some(dot) = s.find('.') {
        let req_tag = &s[..dot];
        let req_classes: Vec<&str> = s[dot + 1..].split('.').filter(|c| !c.is_empty()).collect();
        if req_tag == tag
            && !req_classes.is_empty()
            && req_classes.iter().all(|rc| classes.contains(rc))
        {
            return Some(1 + 10 * req_classes.len() as u32);
        }
        return None;
    }
    if s == tag {
        return Some(1);
    }
    None
}

fn is_unsupported_illustrator_prop(prop: &str) -> bool {
    matches!(
        prop,
        "vector-effect"
            | "paint-order"
            | "mix-blend-mode"
            | "isolation"
            | "cursor"
            | "pointer-events"
            | "user-select"
            | "enable-background"
            | "shape-rendering"
            | "text-rendering"
    )
}

fn is_svg_presentation_attr(prop: &str) -> bool {
    matches!(
        prop,
        "fill"
            | "fill-opacity"
            | "fill-rule"
            | "stroke"
            | "stroke-width"
            | "stroke-opacity"
            | "stroke-linecap"
            | "stroke-linejoin"
            | "stroke-miterlimit"
            | "stroke-dasharray"
            | "stroke-dashoffset"
            | "opacity"
            | "display"
            | "visibility"
            | "font-family"
            | "font-size"
            | "font-weight"
            | "font-style"
            | "text-anchor"
            | "dominant-baseline"
            | "letter-spacing"
            | "word-spacing"
            | "text-decoration"
            | "stop-color"
            | "stop-opacity"
            | "clip-path"
            | "clip-rule"
            | "mask"
            | "filter"
            | "marker-start"
            | "marker-mid"
            | "marker-end"
    )
}

fn sanitize_prop_value(prop: &str, val: &str) -> String {
    let trimmed = val.trim();
    if trimmed.eq_ignore_ascii_case("currentColor") {
        return "#1A1917".to_string();
    }
    if prop == "font-family" {
        return normalize_illustrator_font_family(trimmed);
    }
    trimmed.to_string()
}

fn normalize_illustrator_font_family(raw: &str) -> String {
    // A family chosen on a FigSmith text node stays first: Illustrator may have it installed.
    if let Some(chosen) = raw.strip_suffix(", Arimo, 'STIX Two Math'") {
        return format!("{chosen}, Arimo, 'STIX Two Math', Arial, Helvetica, sans-serif");
    }
    let lower = raw.to_ascii_lowercase();
    if lower.contains("stix") {
        "Arimo, 'STIX Two Math', Arial, Helvetica, sans-serif".to_string()
    } else {
        ILLUSTRATOR_FONT_STACK.to_string()
    }
}

fn sanitize_layer_id(raw_name: &str, used: &mut BTreeSet<String>) -> String {
    let stripped = raw_name
        .strip_prefix("Layer_")
        .or_else(|| raw_name.strip_prefix("layer_"))
        .unwrap_or(raw_name);
    let mut slug = String::with_capacity(stripped.len());
    for c in stripped.chars() {
        if c.is_ascii_alphanumeric() || c == '_' || c == '-' {
            slug.push(c);
        } else if !slug.ends_with('_') {
            slug.push('_');
        }
    }
    let slug = slug.trim_matches('_');
    let base = if slug.is_empty() {
        "Layer_1".to_string()
    } else {
        format!("Layer_{slug}")
    };
    if used.insert(base.clone()) {
        return base;
    }
    let mut idx = 2usize;
    loop {
        let candidate = format!("{base}_{idx}");
        if used.insert(candidate.clone()) {
            return candidate;
        }
        idx += 1;
    }
}

fn is_blocked_element_tag(tag: &str) -> bool {
    matches!(
        tag.to_ascii_lowercase().as_str(),
        "script"
            | "foreignobject"
            | "style"
            | "animate"
            | "animatetransform"
            | "animatemotion"
            | "animatecolor"
            | "set"
            | "handler"
            | "iframe"
            | "object"
            | "embed"
    )
}

fn is_safe_href_value(val: &str) -> bool {
    let trimmed = val.trim();
    if trimmed.is_empty() || trimmed.bytes().any(|b| b < 0x20 || b == 0x7f) {
        return false;
    }
    if trimmed.starts_with('#') {
        return true;
    }
    let lower = trimmed.to_ascii_lowercase();
    lower.starts_with("data:image/png;")
        || lower.starts_with("data:image/png,")
        || lower.starts_with("data:image/jpeg;")
        || lower.starts_with("data:image/jpeg,")
}

fn serialize_top_level_layer(
    node: Node<'_, '_>,
    index: usize,
    used_layer_ids: &mut BTreeSet<String>,
    style_rules: &[CssRule],
    opts: &IllustratorSvgOptions,
    out: &mut String,
    depth: usize,
) -> Result<(), String> {
    if depth > MAX_XML_DEPTH {
        return Err(format!("SVG XML nesting depth exceeded {MAX_XML_DEPTH}"));
    }
    let label = node
        .attribute("data-name")
        .or_else(|| node.attribute((INKSCAPE_NS, "label")))
        .or_else(|| node.attribute("id"))
        .map(|s| s.trim())
        .filter(|s| !s.is_empty())
        .map(|s| {
            s.strip_prefix("Layer_")
                .map(|r| r.replace('_', " "))
                .unwrap_or_else(|| s.to_string())
        })
        .unwrap_or_else(|| format!("Layer {index}"));

    let layer_id = sanitize_layer_id(&label, used_layer_ids);
    let resolved_attrs = build_resolved_attributes(node, style_rules, opts);

    out.push_str("<g");
    out.push_str(&format!(
        " id=\"{}\" data-name=\"{}\"",
        xml_escape(&layer_id),
        xml_escape(&label)
    ));
    if opts.include_inkscape_layer_attrs {
        out.push_str(&format!(
            " inkscape:groupmode=\"layer\" inkscape:label=\"{}\"",
            xml_escape(&label)
        ));
    }
    for (k, v) in resolved_attrs {
        if matches!(
            k.as_str(),
            "id" | "data-name" | "inkscape:groupmode" | "inkscape:label"
        ) {
            continue;
        }
        out.push_str(&format!(" {k}=\"{}\"", xml_escape(&v)));
    }
    out.push_str(">\n");
    for child in node.children() {
        serialize_node(child, style_rules, opts, out, false, depth + 1)?;
    }
    out.push_str("</g>\n");
    Ok(())
}

fn build_resolved_attributes(
    node: Node<'_, '_>,
    style_rules: &[CssRule],
    opts: &IllustratorSvgOptions,
) -> BTreeMap<String, String> {
    let tag = node.tag_name().name();
    let id = node.attribute("id");
    let classes: Vec<&str> = node
        .attribute("class")
        .map(|c| c.split_whitespace().collect())
        .unwrap_or_default();

    let mut attrs: BTreeMap<String, String> = BTreeMap::new();

    // 1. Copy non-style, non-class attributes from the element.
    for attr in node.attributes() {
        let Some(name) = qualified_attr_name(attr.namespace(), attr.name()) else {
            // Drop unknown-namespace attributes instead of promoting e.g. `x:href` to `href`.
            continue;
        };
        let name_lower = name.to_ascii_lowercase();
        let local_lower = attr.name().to_ascii_lowercase();
        if name_lower == "class"
            || name_lower == "style"
            || is_unsupported_illustrator_prop(&name_lower)
        {
            continue;
        }
        if name_lower.starts_with("on") || local_lower.starts_with("on") {
            continue;
        }
        if (matches!(name_lower.as_str(), "href" | "xlink:href" | "src")
            || matches!(local_lower.as_str(), "href" | "src"))
            && !is_safe_href_value(attr.value())
        {
            continue;
        }
        attrs.insert(name.clone(), sanitize_prop_value(&name_lower, attr.value()));
    }

    // 2. Apply matching CSS rules from `<style>` ordered by specificity.
    let mut matched: Vec<(u32, usize, &CssRule)> = Vec::new();
    for (order, rule) in style_rules.iter().enumerate() {
        if let Some(spec) = selector_matches(&rule.selector, tag, id, &classes) {
            matched.push((spec, order, rule));
        }
    }
    matched.sort_by_key(|(spec, order, _)| (*spec, *order));
    for (_, _, rule) in matched {
        for (prop, val) in &rule.declarations {
            if is_unsupported_illustrator_prop(prop) || !is_svg_presentation_attr(prop) {
                continue;
            }
            attrs.insert(prop.clone(), sanitize_prop_value(prop, val));
        }
    }

    // 3. Apply inline `style="..."` declarations (highest precedence).
    if let Some(inline_style) = node.attribute("style") {
        for (prop, val) in parse_style_declarations(inline_style) {
            if is_unsupported_illustrator_prop(&prop) || !is_svg_presentation_attr(&prop) {
                continue;
            }
            attrs.insert(prop.clone(), sanitize_prop_value(&prop, &val));
        }
    }

    // 4. Guarantee Illustrator-friendly live editable text font stack on `<text>`.
    if opts.preserve_editable_text && tag == "text" {
        let font = attrs
            .get("font-family")
            .map(|f| normalize_illustrator_font_family(f))
            .unwrap_or_else(|| ILLUSTRATOR_FONT_STACK.to_string());
        attrs.insert("font-family".to_string(), font);
        attrs
            .entry("xml:space".to_string())
            .or_insert_with(|| "preserve".to_string());
    }

    attrs
}

fn qualified_attr_name(ns: Option<&str>, local: &str) -> Option<String> {
    match ns {
        None => Some(local.to_string()),
        Some(INKSCAPE_NS) => Some(format!("inkscape:{local}")),
        Some(XLINK_NS) => Some(format!("xlink:{local}")),
        Some(XML_NS) => Some(format!("xml:{local}")),
        Some(_) => None,
    }
}

/// Marks a live `<text>` whose stroke is a halo meant to sit behind the glyphs.
const HALO_ATTR: &str = "data-halo";

/// Which rendition of an element is being written. A haloed `<text>` is written twice.
#[derive(Clone, Copy, PartialEq)]
enum Rendition {
    Only,
    /// Lower copy: carries the halo stroke and keeps the IDs.
    Halo,
    /// Upper copy: glyph fills only. IDs in here would repeat those of the lower copy.
    Fill,
}

fn serialize_node(
    node: Node<'_, '_>,
    style_rules: &[CssRule],
    opts: &IllustratorSvgOptions,
    out: &mut String,
    in_text: bool,
    depth: usize,
) -> Result<(), String> {
    serialize_element(node, style_rules, opts, out, in_text, depth, Rendition::Only)
}

fn serialize_element(
    node: Node<'_, '_>,
    style_rules: &[CssRule],
    opts: &IllustratorSvgOptions,
    out: &mut String,
    in_text: bool,
    depth: usize,
    copy: Rendition,
) -> Result<(), String> {
    if depth > MAX_XML_DEPTH {
        return Err(format!("SVG XML nesting depth exceeded {MAX_XML_DEPTH}"));
    }
    match node.node_type() {
        NodeType::Text => {
            if let Some(t) = node.text() {
                if in_text {
                    out.push_str(&xml_escape(t));
                } else if !t.trim().is_empty() {
                    out.push_str(&xml_escape(t.trim()));
                }
            }
        }
        NodeType::Element => {
            let tag = node.tag_name().name();
            if is_blocked_element_tag(tag) {
                return Ok(());
            }
            // Illustrator ignores `paint-order` and would stroke a halo over its own glyphs, so
            // the halo goes into a separate copy underneath.
            let halo = tag == "text" && node.has_attribute(HALO_ATTR);
            let copy = if halo && copy == Rendition::Only {
                serialize_element(node, style_rules, opts, out, in_text, depth, Rendition::Halo)?;
                Rendition::Fill
            } else {
                copy
            };
            let mut attrs = build_resolved_attributes(node, style_rules, opts);
            if halo {
                attrs.remove(HALO_ATTR);
                if copy == Rendition::Fill {
                    attrs.retain(|k, _| !k.starts_with("stroke"));
                }
            }
            if copy == Rendition::Fill {
                attrs.remove("id");
            }
            let is_text_el = in_text || tag == "text" || tag == "tspan";
            out.push('<');
            out.push_str(tag);
            for (k, v) in attrs {
                out.push_str(&format!(" {k}=\"{}\"", xml_escape(&v)));
            }
            let has_children = node.children().any(|c| match c.node_type() {
                NodeType::Element => !is_blocked_element_tag(c.tag_name().name()),
                NodeType::Text => c
                    .text()
                    .map(|t| if is_text_el { !t.is_empty() } else { !t.trim().is_empty() })
                    .unwrap_or(false),
                _ => false,
            });
            if !has_children {
                out.push_str("/>");
                if !in_text {
                    out.push('\n');
                }
                return Ok(());
            }
            out.push('>');
            for child in node.children() {
                serialize_element(child, style_rules, opts, out, is_text_el, depth + 1, copy)?;
            }
            out.push_str("</");
            out.push_str(tag);
            out.push('>');
            if !in_text {
                out.push('\n');
            }
        }
        _ => {}
    }
    Ok(())
}

/// Collect `--name: value` declarations anywhere in `<style>` or `style=""` attributes.
fn collect_declared_tokens(svg: &str) -> BTreeMap<String, String> {
    let mut out = BTreeMap::new();
    let bytes = svg.as_bytes();
    let mut i = 0;
    while let Some(rel) = svg[i..].find("--") {
        let start = i + rel;
        i = start + 2;
        let prev = svg[..start].chars().rev().find(|c| !c.is_whitespace());
        if !matches!(prev, Some('{') | Some(';') | Some('"') | Some('\'')) {
            continue;
        }
        let name_end = svg[start + 2..]
            .find(|c: char| !(c.is_ascii_alphanumeric() || c == '-' || c == '_'))
            .map(|e| start + 2 + e)
            .unwrap_or(svg.len());
        let rest = &svg[name_end..];
        let Some(colon) = rest.find(|c: char| !c.is_whitespace()) else {
            continue;
        };
        if bytes.get(name_end + colon) != Some(&b':') {
            continue;
        }
        let val_start = name_end + colon + 1;
        let val_end = svg[val_start..]
            .find([';', '}', '"', '\''])
            .map(|e| val_start + e)
            .unwrap_or(svg.len());
        let name = svg[start + 2..name_end].to_string();
        let value = svg[val_start..val_end].trim().to_string();
        if !name.is_empty() && !value.is_empty() {
            out.entry(name).or_insert(value);
        }
        i = val_end;
    }
    out
}

fn has_forbidden_css_var_char(v: &str) -> bool {
    v.chars()
        .any(|c| matches!(c, '<' | '>' | '"' | '\'' | '\0' | '\r' | '\n'))
}

/// Replace all `var(--token)` / `var(--token, fallback)` references with literal values.
fn flatten_css_vars(svg: &str) -> Result<String, String> {
    let mut tokens = collect_declared_tokens(svg);
    // Provide FigSmith Editorial Terracotta & Warm Stone defaults so stray tokens never fail
    // silently or render black in Illustrator.
    for (k, v) in [
        ("well", "#F8F6F1"),
        ("panel", "#FFFFFF"),
        ("lift", "#EFECE5"),
        ("text", "#1A1917"),
        ("sub", "#4B4843"),
        ("muted", "#706B63"),
        ("accent", "#C85A3A"),
        ("secondary-accent", "#3E6B8E"),
        ("green", "#2D7A5F"),
        ("ink", "#1A1917"),
        ("stroke", "#1A1917"),
    ] {
        tokens.entry(k.to_string()).or_insert_with(|| v.to_string());
    }

    for (name, val) in &tokens {
        if has_forbidden_css_var_char(val) {
            return Err(format!(
                "CSS custom property '--{name}' contains forbidden XML delimiter (<, >, quote, newline, or NUL)"
            ));
        }
    }

    let max_expanded_len = svg
        .len()
        .saturating_mul(4)
        .max(MAX_VAR_EXPAND_FLOOR_BYTES);
    let mut s = svg.to_string();
    for _ in 0..MAX_TOKEN_DEPTH {
        if !s.contains("var(") {
            return Ok(s);
        }
        s = replace_vars_once(&s, &tokens, max_expanded_len)?;
    }
    Err("CSS var() token cycle or nesting depth exceeded 16".to_string())
}

fn push_checked(out: &mut String, piece: &str, max_len: usize) -> Result<(), String> {
    if out.len().saturating_add(piece.len()) > max_len {
        return Err(format!(
            "CSS var() expansion exceeded maximum size budget of {max_len} bytes"
        ));
    }
    out.push_str(piece);
    Ok(())
}

fn replace_vars_once(
    s: &str,
    tokens: &BTreeMap<String, String>,
    max_len: usize,
) -> Result<String, String> {
    let mut out = String::with_capacity(s.len().min(max_len));
    let mut rest = s;
    while let Some(pos) = rest.find("var(") {
        push_checked(&mut out, &rest[..pos], max_len)?;
        let after = &rest[pos + 4..];
        let mut depth = 1usize;
        let mut end = None;
        for (i, c) in after.char_indices() {
            match c {
                '(' => depth += 1,
                ')' => {
                    depth -= 1;
                    if depth == 0 {
                        end = Some(i);
                        break;
                    }
                }
                _ => {}
            }
        }
        let end = end.ok_or_else(|| "unterminated var(...) expression".to_string())?;
        let inner = &after[..end];
        let (name, fallback) = match inner.find(',') {
            Some(c) => (inner[..c].trim(), Some(inner[c + 1..].trim())),
            None => (inner.trim(), None),
        };
        let key = name.trim_start_matches("--");
        match (tokens.get(key), fallback) {
            (Some(v), _) => {
                if has_forbidden_css_var_char(v) {
                    return Err(format!(
                        "CSS custom property '--{key}' contains forbidden XML delimiter"
                    ));
                }
                push_checked(&mut out, v, max_len)?;
            }
            (None, Some(f)) => {
                if has_forbidden_css_var_char(f) {
                    return Err(format!(
                        "CSS var() fallback for '{name}' contains forbidden XML delimiter"
                    ));
                }
                push_checked(&mut out, f, max_len)?;
            }
            (None, None) => return Err(format!("unresolved CSS custom property: {name}")),
        }
        rest = &after[end + 1..];
    }
    push_checked(&mut out, rest, max_len)?;
    Ok(out)
}

fn fmt_num(v: f64, decimals: usize) -> String {
    let s = format!("{v:.decimals$}");
    if s.contains('.') {
        let trimmed = s.trim_end_matches('0').trim_end_matches('.');
        if trimmed == "-0" || trimmed.is_empty() {
            "0".to_string()
        } else {
            trimmed.to_string()
        }
    } else {
        s
    }
}

fn xml_escape(s: &str) -> String {
    let mut o = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '&' => o.push_str("&amp;"),
            '<' => o.push_str("&lt;"),
            '>' => o.push_str("&gt;"),
            '"' => o.push_str("&quot;"),
            '\'' => o.push_str("&apos;"),
            '\u{0000}'..='\u{0008}'
            | '\u{000B}'
            | '\u{000C}'
            | '\u{000E}'..='\u{001F}'
            | '\u{FFFE}'
            | '\u{FFFF}' => {}
            c => o.push(c),
        }
    }
    o
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_figsmith_svg() -> String {
        r##"<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="183mm" height="120mm" viewBox="0 0 183 120">
  <style>
    :root { --membrane-fill: #3E6B8E; }
    .panel-box { fill: var(--membrane-fill); stroke: var(--accent, #C85A3A); stroke-width: 0.5; vector-effect: non-scaling-stroke; }
  </style>
  <defs>
    <linearGradient id="g1" x1="0" y1="0" x2="10" y2="10"><stop offset="0%" stop-color="#DE7454"/></linearGradient>
  </defs>
  <g id="main" data-name="Main Layer">
    <rect class="panel-box" x="10" y="12" width="40" height="25" style="opacity: 0.9;"/>
    <text x="14" y="24" font-family="Inter, sans-serif" font-size="3.5" fill="var(--ink)">Figure 1A: α-Synuclein</text>
  </g>
  <g id="annotations" data-name="Annotations">
    <path d="M10 40 L50 40" stroke="#1A1917" stroke-width="0.4"/>
  </g>
</svg>"##
            .to_string()
    }

    #[test]
    fn exact_72_dpi_postscript_pt_coordinate_math() {
        let opts = IllustratorSvgOptions {
            width_mm: 183.0,
            height_mm: 120.0,
            title: "Nature 2-col Figure".to_string(),
            journal_preset: Some("nature-2col".to_string()),
            preserve_editable_text: true,
            embed_figsmith_roundtrip_json: None,
            include_inkscape_layer_attrs: true,
        };
        let out = export_illustrator_svg(&sample_figsmith_svg(), &opts).expect("export succeeds");
        let doc = Document::parse(&out).expect("valid output XML");
        let root = doc.root_element();

        assert_eq!(root.attribute("width"), Some("183mm"));
        assert_eq!(root.attribute("height"), Some("120mm"));

        let vb: Vec<f64> = root
            .attribute("viewBox")
            .expect("viewBox present")
            .split_whitespace()
            .map(|n| n.parse::<f64>().unwrap())
            .collect();
        assert_eq!(vb.len(), 4);
        let expected_w_pt = 183.0 * 72.0 / 25.4;
        let expected_h_pt = 120.0 * 72.0 / 25.4;
        assert!((vb[2] - expected_w_pt).abs() < 1e-3);
        assert!((vb[3] - expected_h_pt).abs() < 1e-3);

        // Verify physical mm recovered from Illustrator 72-dpi viewBox matches within 0.001 mm
        assert!((illustrator_pt_to_mm(vb[2]) - 183.0).abs() < 0.001);
        assert!((illustrator_pt_to_mm(vb[3]) - 120.0).abs() < 0.001);

        // Verify inner FigSmith_Artboard scale wrapper converts 1 mm -> 72/25.4 pt
        let artboard = doc
            .descendants()
            .find(|n| n.attribute("id") == Some("FigSmith_Artboard"))
            .expect("FigSmith_Artboard wrapper exists");
        let tf = artboard
            .attribute("transform")
            .expect("transform on FigSmith_Artboard");
        assert!(
            tf.starts_with("scale(2.834646)"),
            "expected exact 72/25.4 scale factor, got: {tf}"
        );
    }

    #[test]
    fn preserves_named_layers_and_inkscape_attributes() {
        let opts = IllustratorSvgOptions {
            width_mm: 183.0,
            height_mm: 120.0,
            title: "Layers Test".to_string(),
            journal_preset: None,
            preserve_editable_text: true,
            embed_figsmith_roundtrip_json: None,
            include_inkscape_layer_attrs: true,
        };
        let out = export_illustrator_svg(&sample_figsmith_svg(), &opts).expect("export succeeds");
        let doc = Document::parse(&out).expect("valid XML");

        let main_layer = doc
            .descendants()
            .find(|n| n.attribute("id") == Some("Layer_Main_Layer"))
            .expect("Layer_Main_Layer exists");
        assert_eq!(main_layer.attribute("data-name"), Some("Main Layer"));
        assert_eq!(main_layer.attribute((INKSCAPE_NS, "groupmode")), Some("layer"));
        assert_eq!(
            main_layer.attribute((INKSCAPE_NS, "label")),
            Some("Main Layer")
        );

        let ann_layer = doc
            .descendants()
            .find(|n| n.attribute("id") == Some("Layer_Annotations"))
            .expect("Layer_Annotations exists");
        assert_eq!(ann_layer.attribute("data-name"), Some("Annotations"));

        // When include_inkscape_layer_attrs = false, Inkscape namespace & attributes are omitted
        let opts_no_ink = IllustratorSvgOptions {
            include_inkscape_layer_attrs: false,
            ..opts
        };
        let out_no_ink =
            export_illustrator_svg(&sample_figsmith_svg(), &opts_no_ink).expect("export succeeds");
        assert!(!out_no_ink.contains("inkscape:groupmode"));
        assert!(out_no_ink.contains("id=\"Layer_Main_Layer\""));
        assert!(out_no_ink.contains("data-name=\"Main Layer\""));
    }

    #[test]
    fn preserves_editable_text_and_flattens_css_tokens_and_classes() {
        let opts = IllustratorSvgOptions::default();
        let out = export_illustrator_svg(&sample_figsmith_svg(), &opts).expect("export succeeds");

        // No raw CSS variables, <style> tags, class attributes, or vector-effect hazards survive
        assert!(!out.contains("var("));
        assert!(!out.contains("<style"));
        assert!(!out.contains("class="));
        assert!(!out.contains("vector-effect"));

        let doc = Document::parse(&out).expect("valid XML");
        let rect = doc
            .descendants()
            .find(|n| n.tag_name().name() == "rect")
            .expect("rect preserved");
        assert_eq!(rect.attribute("fill"), Some("#3E6B8E"));
        assert_eq!(rect.attribute("stroke"), Some("#C85A3A"));
        assert_eq!(rect.attribute("stroke-width"), Some("0.5"));
        assert_eq!(rect.attribute("opacity"), Some("0.9"));

        let text = doc
            .descendants()
            .find(|n| n.tag_name().name() == "text")
            .expect("live editable text preserved");
        assert_eq!(text.attribute("font-family"), Some(ILLUSTRATOR_FONT_STACK));
        assert_eq!(text.attribute("fill"), Some("#1A1917"));
        assert_eq!(text.text(), Some("Figure 1A: α-Synuclein"));
    }

    #[test]
    fn embeds_and_extracts_figsmith_roundtrip_metadata() {
        let payload = r#"{"format":"figsmith.v1","journalPreset":"nature-2col","credits":[{"id":"c1","author":"Jane & Bob <lab>"}]}"#;
        let opts = IllustratorSvgOptions {
            width_mm: 89.0,
            height_mm: 60.0,
            title: "Roundtrip Figure".to_string(),
            journal_preset: Some("nature-1col".to_string()),
            preserve_editable_text: true,
            embed_figsmith_roundtrip_json: Some(payload.to_string()),
            include_inkscape_layer_attrs: true,
        };
        let out = export_illustrator_svg(&sample_figsmith_svg(), &opts).expect("export succeeds");
        assert!(out.contains("id=\"figsmith-roundtrip\""));
        assert!(out.contains("data-format=\"figsmith.v1\""));
        assert!(out.contains("&amp;"));
        assert!(out.contains("&lt;lab&gt;"));

        let recovered = extract_roundtrip_metadata(&out).expect("metadata recovered");
        assert_eq!(recovered, payload);
    }

    #[test]
    fn rejects_invalid_dimensions_and_empty_svg() {
        let bad = IllustratorSvgOptions {
            width_mm: 0.0,
            height_mm: 100.0,
            ..Default::default()
        };
        assert!(export_illustrator_svg(&sample_figsmith_svg(), &bad).is_err());
        assert!(export_illustrator_svg("   ", &IllustratorSvgOptions::default()).is_err());

        let huge = IllustratorSvgOptions {
            width_mm: 1e300,
            height_mm: 100.0,
            ..Default::default()
        };
        assert!(export_illustrator_svg(&sample_figsmith_svg(), &huge).is_err());
        let above_ceiling = IllustratorSvgOptions {
            width_mm: MAX_ARTBOARD_MM + 1.0,
            height_mm: 100.0,
            ..Default::default()
        };
        assert!(export_illustrator_svg(&sample_figsmith_svg(), &above_ceiling).is_err());
    }

    #[test]
    fn strips_active_elements_case_insensitive_handlers_unsafe_hrefs_and_unknown_ns() {
        let hostile = r##"<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:x="http://evil.example/x" viewBox="0 0 100 100">
            <g id="Layer_1" OnLoad="alert(1)" ONCLICK="alert(2)">
                <rect width="10" height="10" x:href="javascript:alert(3)"/>
                <a href="javascript:alert(4)" xlink:href="https://evil.example/leak" src="data:text/html,&lt;script&gt;alert(5)&lt;/script&gt;">
                    <circle cx="5" cy="5" r="3"/>
                </a>
                <image href="data:image/png;base64,iVBORw0KGgo=" width="5" height="5"/>
                <use href="#ok-ref"/>
                <animate attributeName="x" to="50"/>
                <animateTransform attributeName="transform" type="rotate" from="0" to="360"/>
                <animateMotion path="M0 0 L10 10"/>
                <set attributeName="fill" to="red"/>
                <handler>alert(6)</handler>
                <iframe src="https://evil.example"/>
                <object data="https://evil.example"/>
                <embed src="https://evil.example"/>
            </g>
        </svg>"##;
        let out = export_illustrator_svg(hostile, &IllustratorSvgOptions::default())
            .expect("sanitized export succeeds");
        for forbidden in [
            "OnLoad",
            "ONCLICK",
            "javascript:",
            "https://evil.example",
            "data:text/html",
            "<animate",
            "<animateTransform",
            "<animateMotion",
            "<set",
            "<handler",
            "<iframe",
            "<object",
            "<embed",
        ] {
            assert!(
                !out.contains(forbidden),
                "forbidden payload '{forbidden}' survived in output:\n{out}"
            );
        }
        assert!(out.contains("data:image/png;base64,iVBORw0KGgo="));
        assert!(out.contains("href=\"#ok-ref\""));
    }

    #[test]
    fn blocks_css_var_expansion_bomb_xml_injection_control_chars_and_deep_nesting() {
        // Exponential var() expansion bomb (4^15 > 8 MiB)
        let mut bomb = String::from(r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><style>:root {"#);
        bomb.push_str("--v0: #111111; ");
        for i in 1..=15 {
            let p = i - 1;
            bomb.push_str(&format!(
                "--v{i}: var(--v{p}) var(--v{p}) var(--v{p}) var(--v{p}); "
            ));
        }
        bomb.push_str(r#"}</style><rect fill="var(--v15)" width="10" height="10"/></svg>"#);
        let err = export_illustrator_svg(&bomb, &IllustratorSvgOptions::default()).unwrap_err();
        assert!(err.contains("budget") || err.contains("depth"), "got {err}");

        // Angle-bracket XML injection in CSS var token value
        let inject = r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><style>:root { --x: #000"/></g><script>alert(1)</script><g a="; }</style><rect fill="var(--x)" width="10" height="10"/></svg>"#;
        assert!(export_illustrator_svg(inject, &IllustratorSvgOptions::default()).is_err());

        // Illegal XML 1.0 control chars stripped in title/roundtrip metadata
        let opts_ctrl = IllustratorSvgOptions {
            title: "Fig\u{0000}1\u{0007}\u{000B}\u{000C}\u{001F}\u{FFFE}\u{FFFF}OK".to_string(),
            ..Default::default()
        };
        let out = export_illustrator_svg(&sample_figsmith_svg(), &opts_ctrl).unwrap();
        assert!(out.contains("<title>Fig1OK</title>"));
        Document::parse(&out).expect("cleaned output must be valid XML 1.0");

        // Deep XML nesting (> 64) rejected cleanly without stack overflow
        let mut deep = String::from(r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">"#);
        for _ in 0..70 {
            deep.push_str("<g>");
        }
        deep.push_str(r#"<rect width="1" height="1"/>"#);
        for _ in 0..70 {
            deep.push_str("</g>");
        }
        deep.push_str("</svg>");
        let deep_err = export_illustrator_svg(&deep, &IllustratorSvgOptions::default()).unwrap_err();
        assert!(deep_err.contains("depth"), "got {deep_err}");
    }

    #[test]
    fn halo_split_keeps_every_id_unique() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><g id="layer-a"><text id="t" x="1" y="5" stroke="#FF0000" stroke-width="1" fill="#000000" data-halo="true"><tspan id="s">A</tspan></text></g></svg>"##;
        let opts = IllustratorSvgOptions {
            width_mm: 10.0,
            height_mm: 10.0,
            ..Default::default()
        };
        let out = export_illustrator_svg(svg, &opts).unwrap();
        assert_eq!(out.matches("<text ").count(), 2, "{out}");
        for id in [" id=\"t\"", " id=\"s\""] {
            assert_eq!(out.matches(id).count(), 1, "{id} in {out}");
        }
        // The halo copy comes first and is the one that keeps the ID.
        let (halo, fill) = (out.find("<text ").unwrap(), out.rfind("<text ").unwrap());
        assert!(out[halo..fill].contains("stroke=\"#FF0000\"") && out[halo..fill].contains(" id=\"t\""));
        assert!(!out[fill..].contains("stroke") && !out.contains("data-halo"));
    }
}
