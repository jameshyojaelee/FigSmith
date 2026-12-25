//! Clean, Illustrator / Inkscape / Keynote-ready SVG export.
//!
//! Pipeline: (1) flatten CSS custom-property tokens (`var(--ink, #000)`) to literal values,
//! (2) parse with `usvg 0.51` (resolves `<style>` / classes / `use` / inheritance into explicit
//! presentation attributes; drops `<foreignObject>` and `vector-effect`), (3) re-serialize with
//! the usvg writer (editable `<text>` or outlined glyph paths), (4) wrap in a root with exact
//! physical `width="..mm" height="..mm" viewBox="0 0 w h"` (1 user unit = 1 mm, 3-decimal /
//! 1 µm precision) and a `<metadata>` RDF attribution ledger.

use std::collections::BTreeMap;

use figsmith_pdf::metadata::normalized_ledger;
use figsmith_pdf::PdfMetadata;

use crate::ExportError;

/// Options for [`clean_svg`].
#[derive(Debug, Clone)]
pub struct SvgExportOptions {
    pub width_mm: f64,
    pub height_mm: f64,
    /// Press bleed margin in millimetres (`>= 0.0`, default `0.0`).
    /// When `bleed_mm > 0.0`, the exported SVG uses `width="{width + 2*bleed}mm"
    /// height="{height + 2*bleed}mm" viewBox="{-bleed} {-bleed} {width + 2*bleed} {height + 2*bleed}"`
    /// plus `data-trim-box-mm="0 0 {width} {height}"` and `data-bleed-mm="{bleed}"` so bleed
    /// artwork is never clipped at trim.
    pub bleed_mm: f64,
    /// `true`: glyphs become `<path>` outlines (identical rendering without fonts installed).
    pub outline_text: bool,
    /// Title + attribution ledger for the `<metadata>` block.
    pub metadata: PdfMetadata,
}

impl Default for SvgExportOptions {
    fn default() -> Self {
        Self {
            width_mm: 89.0,
            height_mm: 60.0,
            bleed_mm: 0.0,
            outline_text: false,
            metadata: PdfMetadata::default(),
        }
    }
}

const MAX_TOKEN_DEPTH: usize = 16;
const MAX_VAR_EXPAND_FLOOR_BYTES: usize = 8 * 1024 * 1024;

/// Collect `--name: value` custom-property declarations found anywhere in the document text
/// (`<style>` blocks and `style=""` attributes).
pub fn collect_declared_tokens(svg: &str) -> BTreeMap<String, String> {
    let mut out = BTreeMap::new();
    let bytes = svg.as_bytes();
    let mut i = 0;
    while let Some(rel) = svg[i..].find("--") {
        let start = i + rel;
        i = start + 2;
        // must be at a declaration boundary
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

fn has_forbidden_css_token_char(v: &str) -> bool {
    v.chars()
        .any(|c| matches!(c, '<' | '>' | '"' | '\'' | '\0' | '\r' | '\n'))
}

/// Replace every `var(--name)` / `var(--name, fallback)` with its literal value. Caller tokens
/// override document declarations. Unresolvable tokens without a fallback are an error (never
/// silently dropped colours).
pub fn flatten_css_tokens(
    svg: &str,
    tokens: &BTreeMap<String, String>,
) -> Result<String, ExportError> {
    let mut all = collect_declared_tokens(svg);
    for (k, v) in tokens {
        all.insert(k.trim_start_matches("--").to_string(), v.clone());
    }
    for (k, v) in &all {
        if has_forbidden_css_token_char(v) {
            return Err(ExportError::Svg(format!(
                "CSS custom property '--{k}' contains forbidden XML delimiter (<, >, quote, newline, or NUL)"
            )));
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
        s = replace_vars_once(&s, &all, max_expanded_len)?;
    }
    Err(ExportError::UnresolvedToken(
        "token reference cycle or nesting > 16".into(),
    ))
}

fn push_checked(out: &mut String, piece: &str, max_len: usize) -> Result<(), ExportError> {
    if out.len().saturating_add(piece.len()) > max_len {
        return Err(ExportError::Svg(format!(
            "CSS var() expansion exceeded maximum size budget of {max_len} bytes"
        )));
    }
    out.push_str(piece);
    Ok(())
}

fn replace_vars_once(
    s: &str,
    tokens: &BTreeMap<String, String>,
    max_len: usize,
) -> Result<String, ExportError> {
    let mut out = String::with_capacity(s.len().min(max_len));
    let mut rest = s;
    while let Some(pos) = rest.find("var(") {
        push_checked(&mut out, &rest[..pos], max_len)?;
        let after = &rest[pos + 4..];
        // find matching ')'
        let mut depth = 1;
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
        let end = end.ok_or_else(|| ExportError::UnresolvedToken("unterminated var(".into()))?;
        let inner = &after[..end];
        let (name, fallback) = match inner.find(',') {
            Some(c) => (inner[..c].trim(), Some(inner[c + 1..].trim())),
            None => (inner.trim(), None),
        };
        let key = name.trim_start_matches("--");
        match (tokens.get(key), fallback) {
            (Some(v), _) => {
                if has_forbidden_css_token_char(v) {
                    return Err(ExportError::Svg(format!(
                        "CSS custom property '--{key}' contains forbidden XML delimiter"
                    )));
                }
                push_checked(&mut out, v, max_len)?;
            }
            (None, Some(f)) => {
                if has_forbidden_css_token_char(f) {
                    return Err(ExportError::Svg(format!(
                        "CSS var() fallback for '{name}' contains forbidden XML delimiter"
                    )));
                }
                push_checked(&mut out, f, max_len)?;
            }
            (None, None) => return Err(ExportError::UnresolvedToken(name.to_string())),
        }
        rest = &after[end + 1..];
    }
    push_checked(&mut out, rest, max_len)?;
    Ok(out)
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

/// The `<metadata>` RDF block (Dublin Core + Creative Commons + SPDX license URIs).
pub fn metadata_block(md: &PdfMetadata) -> String {
    let mut s = String::new();
    s.push_str("<metadata id=\"figsmith-metadata\">\n");
    s.push_str("<rdf:RDF xmlns:rdf=\"http://www.w3.org/1999/02/22-rdf-syntax-ns#\" xmlns:dc=\"http://purl.org/dc/elements/1.1/\" xmlns:cc=\"http://creativecommons.org/ns#\">\n");
    s.push_str("<cc:Work rdf:about=\"\">\n<dc:format>image/svg+xml</dc:format>\n");
    if let Some(t) = &md.title {
        s.push_str(&format!("<dc:title>{}</dc:title>\n", xml_escape(t)));
    }
    s.push_str(&format!(
        "<dc:creator><cc:Agent><dc:title>{}</dc:title></cc:Agent></dc:creator>\n",
        xml_escape(&md.creator)
    ));
    if let Some(p) = &md.journal_preset {
        s.push_str(&format!(
            "<dc:subject>journal-preset:{}</dc:subject>\n",
            xml_escape(p)
        ));
    }
    let ledger = md.ledger_text();
    if !ledger.is_empty() {
        s.push_str(&format!("<dc:rights>{}</dc:rights>\n", xml_escape(&ledger)));
    }
    s.push_str("</cc:Work>\n");
    for e in normalized_ledger(&md.attribution) {
        s.push_str(&format!(
            "<cc:Work rdf:about=\"{}\">\n",
            xml_escape(&e.asset_id)
        ));
        s.push_str(&format!("<dc:title>{}</dc:title>\n", xml_escape(&e.title)));
        s.push_str(&format!(
            "<dc:creator><cc:Agent><dc:title>{}</dc:title></cc:Agent></dc:creator>\n",
            xml_escape(&e.author)
        ));
        s.push_str(&format!(
            "<cc:license rdf:resource=\"https://spdx.org/licenses/{}.html\"/>\n",
            xml_escape(&e.license_spdx)
        ));
        if let Some(u) = &e.source_url {
            s.push_str(&format!("<dc:source>{}</dc:source>\n", xml_escape(u)));
        }
        for m in &e.modifications {
            s.push_str(&format!(
                "<dc:description>modified: {}</dc:description>\n",
                xml_escape(m)
            ));
        }
        s.push_str("</cc:Work>\n");
    }
    s.push_str("</rdf:RDF>\n</metadata>\n");
    s
}

fn fmt3(v: f64) -> String {
    format!("{v:.3}")
}

/// Serialize a parsed tree as clean SVG at exact physical size.
pub fn clean_svg_from_tree(
    tree: &usvg::Tree,
    opts: &SvgExportOptions,
) -> Result<String, ExportError> {
    let (w, h, b) = (opts.width_mm, opts.height_mm, opts.bleed_mm);
    if !(w.is_finite() && h.is_finite() && b.is_finite() && w > 0.0 && h > 0.0 && b >= 0.0) {
        return Err(ExportError::InvalidSize(format!("{w} x {h} mm (bleed {b} mm)")));
    }
    let total_w = w + 2.0 * b;
    let total_h = h + 2.0 * b;
    let wopt = usvg::WriteOptions {
        preserve_text: !opts.outline_text,
        ..usvg::WriteOptions::default()
    };
    let raw = tree.to_string(&wopt);
    let doc = roxmltree::Document::parse(&raw).map_err(|e| ExportError::Svg(e.to_string()))?;
    let root = doc.root_element();
    let inner = match (root.first_child(), root.last_child()) {
        (Some(a), Some(b)) => &raw[a.range().start..b.range().end],
        _ => "",
    };
    if inner.contains("<foreignObject") {
        return Err(ExportError::Svg("foreignObject survived lowering".into()));
    }

    let sx = total_w / tree.size().width() as f64;
    let sy = total_h / tree.size().height() as f64;
    let mut out = String::with_capacity(raw.len() + 2048);
    out.push_str("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n");
    if b > 0.0 {
        out.push_str(&format!(
            "<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink=\"http://www.w3.org/1999/xlink\" version=\"1.1\" width=\"{}mm\" height=\"{}mm\" viewBox=\"{} {} {} {}\" data-trim-box-mm=\"0 0 {} {}\" data-bleed-mm=\"{}\">\n",
            fmt3(total_w),
            fmt3(total_h),
            fmt3(-b),
            fmt3(-b),
            fmt3(total_w),
            fmt3(total_h),
            fmt3(w),
            fmt3(h),
            fmt3(b)
        ));
    } else {
        out.push_str(&format!(
            "<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink=\"http://www.w3.org/1999/xlink\" version=\"1.1\" width=\"{}mm\" height=\"{}mm\" viewBox=\"0 0 {} {}\">\n",
            fmt3(w),
            fmt3(h),
            fmt3(w),
            fmt3(h)
        ));
    }
    if let Some(t) = &opts.metadata.title {
        out.push_str(&format!("<title>{}</title>\n", xml_escape(t)));
    }
    out.push_str(&metadata_block(&opts.metadata));
    if b > 0.0 {
        out.push_str(&format!(
            "<g id=\"figsmith-artwork\" transform=\"matrix({} 0 0 {} {} {})\">\n",
            format_args!("{sx:.8}"),
            format_args!("{sy:.8}"),
            fmt3(-b),
            fmt3(-b)
        ));
    } else {
        out.push_str(&format!(
            "<g id=\"figsmith-artwork\" transform=\"matrix({} 0 0 {} 0 0)\">\n",
            format_args!("{sx:.8}"),
            format_args!("{sy:.8}")
        ));
    }
    out.push_str(inner.trim());
    out.push_str("\n</g>\n</svg>\n");
    Ok(out)
}

/// Path coordinate; a non-finite one must not leak `NaN` or `inf` into markup.
fn fmt4(v: f32) -> String {
    if v.is_finite() {
        format!("{v:.4}")
    } else {
        "0".into()
    }
}

/// Replace an SVG `<text>` fragment (plus any `<defs>` it needs) by glyph outlines in the same
/// coordinates. Strokes become separate paths beneath the fills, so no `paint-order` is needed.
pub fn outline_text_markup(fonts: &figsmith_pdf::FontBundle, text: &str) -> Option<String> {
    fn hex(p: &usvg::Paint) -> Option<String> {
        match p {
            usvg::Paint::Color(c) => Some(format!("#{:02X}{:02X}{:02X}", c.red, c.green, c.blue)),
            _ => None,
        }
    }
    use fmt4 as num;
    fn walk(g: &usvg::Group, strokes: &mut String, fills: &mut String) {
        use std::fmt::Write as _;
        use usvg::tiny_skia_path::PathSegment as S;
        for n in g.children() {
            match n {
                usvg::Node::Group(c) => walk(c, strokes, fills),
                usvg::Node::Text(t) => walk(t.flattened(), strokes, fills),
                usvg::Node::Path(p) => {
                    let Some(data) = p.data().clone().transform(p.abs_transform()) else {
                        continue;
                    };
                    let mut d = String::new();
                    for s in data.segments() {
                        let _ = match s {
                            S::MoveTo(a) => write!(d, "M{} {}", num(a.x), num(a.y)),
                            S::LineTo(a) => write!(d, "L{} {}", num(a.x), num(a.y)),
                            S::QuadTo(a, b) => {
                                write!(d, "Q{} {} {} {}", num(a.x), num(a.y), num(b.x), num(b.y))
                            }
                            S::CubicTo(a, b, c) => write!(
                                d,
                                "C{} {} {} {} {} {}",
                                num(a.x), num(a.y), num(b.x), num(b.y), num(c.x), num(c.y)
                            ),
                            S::Close => write!(d, "Z"),
                        };
                    }
                    if let Some((s, h)) = p.stroke().and_then(|s| Some((s, hex(s.paint())?))) {
                        let _ = write!(
                            strokes,
                            "<path d=\"{d}\" fill=\"none\" stroke=\"{h}\" stroke-width=\"{}\" stroke-linejoin=\"round\"/>",
                            num(s.width().get())
                        );
                    }
                    if let Some(h) = p.fill().and_then(|f| hex(f.paint())) {
                        let _ = write!(fills, "<path d=\"{d}\" fill=\"{h}\"/>");
                    }
                }
                usvg::Node::Image(_) => {}
            }
        }
    }
    let svg = format!(
        "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"1\" height=\"1\" viewBox=\"0 0 1 1\">{text}</svg>"
    );
    let tree = fonts.parse_svg(&svg).ok()?;
    let (mut strokes, mut fills) = (String::new(), String::new());
    walk(tree.root(), &mut strokes, &mut fills);
    (!fills.is_empty()).then_some(strokes + &fills)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn flatten_css_tokens_blocks_exponential_expansion_bomb_and_angle_brackets() {
        let mut bomb = String::from(r#"<svg xmlns="http://www.w3.org/2000/svg"><style>:root {"#);
        bomb.push_str("--a0: #111111; ");
        for i in 1..=15 {
            let p = i - 1;
            bomb.push_str(&format!(
                "--a{i}: var(--a{p}) var(--a{p}) var(--a{p}) var(--a{p}); "
            ));
        }
        bomb.push_str(r#"}</style><rect fill="var(--a15)"/></svg>"#);
        let err = flatten_css_tokens(&bomb, &BTreeMap::new()).unwrap_err();
        assert!(matches!(err, ExportError::Svg(_) | ExportError::UnresolvedToken(_)));

        let mut bad_tokens = BTreeMap::new();
        bad_tokens.insert("ink".to_string(), "<script>alert(1)</script>".to_string());
        let inject_err = flatten_css_tokens(r#"<svg><rect fill="var(--ink)"/></svg>"#, &bad_tokens)
            .unwrap_err();
        assert!(matches!(inject_err, ExportError::Svg(_)));

        let fallback_err = flatten_css_tokens(
            r#"<svg><rect fill="var(--missing, <script>)"/></svg>"#,
            &BTreeMap::new(),
        )
        .unwrap_err();
        assert!(matches!(fallback_err, ExportError::Svg(_)));
    }

    #[test]
    fn outline_coordinates_are_always_finite_numbers() {
        for v in [f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
            assert_eq!(fmt4(v), "0");
        }
        assert_eq!(fmt4(-1.25), "-1.2500");
    }
}
