//! Audit engine wiring: shaped text metrics, bundled glyph coverage, granted-workspace source
//! hashing, cache verification and linked-SVG inspection feed core `auditor::audit`.
//!
//! Also the document branch: core `Session` semantics (revision checks, validation before
//! commit, one undo step per change) plus credit-ledger seeding, which core edits cannot
//! express (credits enter only alongside the placement that references them).

use std::collections::BTreeMap;

use base64::Engine as _;
use figsmith_core::auditor::{
    self, AuditInputs, DuplicationScanner, EncodedOutput, LinkedArt, LinkedArtInspector, Report,
    ScanFinding, SourceResolver, Target,
};
use figsmith_core::biosuite::{MediaObservation, SourceObservation};
use figsmith_core::commands::{Changed, Session};
use figsmith_core::schema::{App, Credit, FigSmithDocV1, HashHex, HexColor, Id, Selector};
use figsmith_core::{sha256_hex, Failure, FailureCode};

use crate::fonts::{BundledGlyphs, ShapedMetrics};
use crate::workspace::{CacheRead, Workspace};

/// Granted-workspace source resolver (FIG-011). Local selectors hash the granted file; suite
/// selectors also hash the granted source file and report the recorded raw-input digests
/// (raw acquisition files are never read implicitly).
pub struct WorkspaceSources<'a> {
    pub ws: &'a Workspace,
    pub doc: &'a FigSmithDocV1,
}

impl SourceResolver for WorkspaceSources<'_> {
    fn source(&self, selector: &Selector) -> SourceObservation {
        match self.ws.read(&selector.file, "", figsmith_core::io::MAX_TOTAL_BYTES) {
            Ok(bytes) => {
                let raw_inputs = self
                    .doc
                    .provenance
                    .values()
                    .find(|s| &s.selector == selector)
                    .and_then(|s| s.current())
                    .map(|e| e.raw_input_sha256s.clone())
                    .unwrap_or_default();
                SourceObservation::Present {
                    sha256: HashHex::new(sha256_hex(&bytes)).expect("hex digest"),
                    raw_inputs: if selector.app == App::Local {
                        Vec::new()
                    } else {
                        raw_inputs
                    },
                }
            }
            Err(_) => SourceObservation::Missing,
        }
    }
    fn media(&self, sha256: &HashHex) -> MediaObservation {
        match self.ws.cache_get(sha256) {
            CacheRead::Ok(_) => MediaObservation::Verified,
            CacheRead::Missing => MediaObservation::Missing,
            CacheRead::Mismatch => MediaObservation::Mismatch,
        }
    }
}

/// Linked-SVG inspector (`P1-FS-4`): parses sanitized SVG XML via `roxmltree` (skipping XML
/// comments, handling single/double-quoted attributes + inline `style` + `<style>` CSS blocks,
/// tracking cumulative SVG `transform` scale factors, and extracting `<image>` rendered box
/// fractions + PNG/JPEG pixel dimensions).
pub struct CachedSvgInspector<'a> {
    pub ws: &'a Workspace,
}

fn parse_hex_color(raw: &str) -> Option<HexColor> {
    let s = raw.trim().trim_end_matches(';').trim();
    let hex = s.strip_prefix('#')?;
    let expanded = match hex.len() {
        3 if hex.bytes().all(|b| b.is_ascii_hexdigit()) => {
            let b = hex.as_bytes();
            format!(
                "#{}{}{}{}{}{}",
                b[0] as char,
                b[0] as char,
                b[1] as char,
                b[1] as char,
                b[2] as char,
                b[2] as char
            )
            .to_ascii_uppercase()
        }
        6 if hex.bytes().all(|b| b.is_ascii_hexdigit()) => format!("#{}", hex.to_ascii_uppercase()),
        _ => return None,
    };
    HexColor::new(expanded).ok()
}

fn parse_length_user_units(raw: &str) -> Option<f64> {
    let v = raw.trim().trim_end_matches(';').trim();
    if v.is_empty() || v.ends_with('%') {
        return None;
    }
    let (num, unit) = v
        .find(|c: char| c.is_ascii_alphabetic())
        .map(|i| (&v[..i], v[i..].trim()))
        .unwrap_or((v, "px"));
    let x = num.trim().parse::<f64>().ok()?;
    if !x.is_finite() || x <= 0.0 {
        return None;
    }
    Some(match unit {
        "pt" => x / 0.75,
        "mm" => x * 96.0 / 25.4,
        "cm" => x * 960.0 / 25.4,
        "in" => x * 96.0,
        _ => x,
    })
}

fn parse_length_pt(raw: &str) -> Option<f64> {
    parse_length_user_units(raw).map(|px| px * 0.75)
}

fn parse_inline_style_props(style: &str) -> Vec<(String, String)> {
    let mut out = Vec::new();
    for decl in style.split(';') {
        if let Some((k, v)) = decl.split_once(':') {
            let key = k.trim().to_ascii_lowercase();
            let val = v.trim().to_string();
            if !key.is_empty() && !val.is_empty() {
                out.push((key, val));
            }
        }
    }
    out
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
            .filter(|v| v.is_finite())
            .collect();
        match fname {
            "scale" if !nums.is_empty() => {
                let sx = nums[0];
                let sy = nums.get(1).copied().unwrap_or(sx);
                mul(sx, 0.0, 0.0, sy);
            }
            "matrix" if nums.len() >= 4 => {
                mul(nums[0], nums[1], nums[2], nums[3]);
            }
            "rotate" if !nums.is_empty() => {
                let rad = nums[0].to_radians();
                let (sin, cos) = rad.sin_cos();
                mul(cos, sin, -sin, cos);
            }
            "skewx" if !nums.is_empty() => {
                mul(1.0, 0.0, nums[0].to_radians().tan(), 1.0);
            }
            "skewy" if !nums.is_empty() => {
                mul(1.0, nums[0].to_radians().tan(), 0.0, 1.0);
            }
            _ => {}
        }
        rest = &after[close + 1..];
    }
    let sx = a.hypot(b);
    let sy = c.hypot(d);
    (
        if sx.is_finite() && sx > 0.0 { sx } else { 1.0 },
        if sy.is_finite() && sy > 0.0 { sy } else { 1.0 },
    )
}

fn parse_root_viewport_user_units(root: roxmltree::Node<'_, '_>) -> (f64, f64) {
    if let Some(vb) = root.attribute("viewBox") {
        let nums: Vec<f64> = vb
            .split(|ch: char| ch == ',' || ch.is_ascii_whitespace())
            .filter(|s| !s.is_empty())
            .filter_map(|s| s.parse::<f64>().ok())
            .collect();
        if nums.len() == 4 && nums[2].is_finite() && nums[2] > 0.0 && nums[3].is_finite() && nums[3] > 0.0 {
            return (nums[2], nums[3]);
        }
    }
    let w = root
        .attribute("width")
        .and_then(parse_length_user_units)
        .unwrap_or(100.0);
    let h = root
        .attribute("height")
        .and_then(parse_length_user_units)
        .unwrap_or(100.0);
    (w.max(1e-6), h.max(1e-6))
}

fn decode_data_uri_raster_dimensions(uri: &str) -> Option<[u32; 2]> {
    let trimmed = uri.trim();
    let lower_head: String = trimmed.chars().take(24).map(|c| c.to_ascii_lowercase()).collect();
    if lower_head.starts_with("data:image/png;base64,") {
        let b64 = &trimmed[22..];
        let prefix: String = b64
            .chars()
            .filter(|c| !c.is_ascii_whitespace())
            .take(48)
            .collect();
        let aligned = (prefix.len() / 4) * 4;
        if aligned >= 32 {
            let head = base64::engine::general_purpose::STANDARD
                .decode(&prefix[..aligned])
                .ok()?;
            let (w, h) = figsmith_core::io::png_dimensions(&head)?;
            if w > 0 && h > 0 {
                return Some([w, h]);
            }
        }
    } else if lower_head.starts_with("data:image/jpeg;base64,") {
        let b64: String = trimmed[23..]
            .chars()
            .filter(|c| !c.is_ascii_whitespace())
            .collect();
        let bytes = base64::engine::general_purpose::STANDARD.decode(&b64).ok()?;
        let mut dec = zune_jpeg::JpegDecoder::new(std::io::Cursor::new(&bytes));
        dec.decode_headers().ok()?;
        let (w, h) = dec.dimensions()?;
        let w = u32::try_from(w).ok()?;
        let h = u32::try_from(h).ok()?;
        if w > 0 && h > 0 {
            return Some([w, h]);
        }
    }
    None
}

fn strip_css_block_comments(css: &str) -> String {
    let mut out = String::with_capacity(css.len());
    let bytes = css.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        if i + 1 < bytes.len() && bytes[i] == b'/' && bytes[i + 1] == b'*' {
            if let Some(end) = css[i + 2..].find("*/") {
                i += 2 + end + 2;
                continue;
            } else {
                break;
            }
        }
        let next = css[i..].chars().next().unwrap();
        out.push(next);
        i += next.len_utf8();
    }
    out
}

impl LinkedArtInspector for CachedSvgInspector<'_> {
    fn inspect(&self, media: &HashHex) -> Option<LinkedArt> {
        let CacheRead::Ok(bytes) = self.ws.cache_get(media) else {
            return None;
        };
        let s = std::str::from_utf8(&bytes).ok()?;
        let doc = roxmltree::Document::parse_with_options(
            s,
            roxmltree::ParsingOptions {
                allow_dtd: false,
                ..Default::default()
            },
        )
        .ok()?;
        let root = doc.root_element();
        let (root_w, root_h) = parse_root_viewport_user_units(root);

        let mut min_font: Option<f64> = None;
        let mut min_stroke: Option<f64> = None;
        let mut colors: Vec<HexColor> = Vec::new();
        let mut families: Vec<String> = Vec::new();
        let mut missing_glyphs = 0usize;
        let mut embedded_rasters: Vec<[u32; 2]> = Vec::new();
        let mut embedded_raster_boxes: Vec<figsmith_core::auditor::EmbeddedRasterBox> = Vec::new();

        let mut record_prop = |key: &str, val: &str, ctm_min: f64| {
            match key {
                "font-size" => {
                    if let Some(pt) = parse_length_pt(val) {
                        let eff = pt * ctm_min;
                        if eff.is_finite() && eff > 0.0 {
                            min_font = Some(min_font.map_or(eff, |m| m.min(eff)));
                        }
                    }
                }
                "stroke-width" => {
                    if let Some(pt) = parse_length_pt(val) {
                        let eff = pt * ctm_min;
                        if eff.is_finite() && eff > 0.0 {
                            min_stroke = Some(min_stroke.map_or(eff, |m| m.min(eff)));
                        }
                    }
                }
                "fill" | "stroke" => {
                    if let Some(hex) = parse_hex_color(val) {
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
            }
        };

        // DFS with cumulative CTM scale `(sx, sy)` across SVG groups and elements.
        let mut stack: Vec<(roxmltree::Node<'_, '_>, f64, f64, bool)> =
            vec![(root, 1.0, 1.0, false)];
        while let Some((node, parent_sx, parent_sy, in_defs)) = stack.pop() {
            let tag_l = node.tag_name().name().to_ascii_lowercase();
            let (own_sx, own_sy) = node
                .attribute("transform")
                .map(parse_svg_transform_scales)
                .unwrap_or((1.0, 1.0));
            let sx = parent_sx * own_sx;
            let sy = parent_sy * own_sy;
            let ctm_min = sx.min(sy);
            let next_in_defs = in_defs || matches!(tag_l.as_str(), "defs" | "clippath" | "mask");

            if tag_l == "style" {
                let mut css_raw = String::new();
                for t in node.children().filter(|c| c.is_text()) {
                    if let Some(txt) = t.text() {
                        css_raw.push_str(txt);
                    }
                }
                let css = strip_css_block_comments(&css_raw);
                for block in css.split('{').skip(1) {
                    let body = block.split('}').next().unwrap_or("");
                    for (k, v) in parse_inline_style_props(body) {
                        record_prop(&k, &v, 1.0);
                    }
                }
                continue;
            }

            if !next_in_defs {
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
                    use figsmith_core::auditor::GlyphCoverage;
                    missing_glyphs += BundledGlyphs.missing_glyphs(&plain, false, false).len();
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
                                .unwrap_or(root_w);
                            let img_h = node
                                .attribute("height")
                                .and_then(parse_length_user_units)
                                .unwrap_or(root_h);
                            let frac_w = ((img_w * sx) / root_w).clamp(1e-6, 100.0);
                            let frac_h = ((img_h * sy) / root_h).clamp(1e-6, 100.0);
                            embedded_rasters.push(px);
                            embedded_raster_boxes.push(figsmith_core::auditor::EmbeddedRasterBox {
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
}

/// Local pure-Rust FIG-013 microscopy/blot duplication scanner (exact SHA-256 + 8-orientation
/// dihedral D4 normalized cross-correlation over 16x16 luminance fingerprints).
pub struct WorkspaceDuplicationScanner<'a> {
    pub ws: &'a Workspace,
}

impl WorkspaceDuplicationScanner<'_> {
    /// Downsample decoded PNG pixmap into a 16x16 zero-mean unit-norm luminance grid.
    /// Returns `None` if bytes are not a valid PNG or have near-zero variance (solid color).
    fn fingerprint(bytes: &[u8]) -> Option<[f64; 256]> {
        let pm = tiny_skia::Pixmap::decode_png(bytes).ok()?;
        let w = pm.width() as usize;
        let h = pm.height() as usize;
        if w == 0 || h == 0 {
            return None;
        }
        let data = pm.data();
        let mut grid = [0.0f64; 256];
        for gy in 0..16usize {
            let y0 = gy * h / 16;
            let y1 = ((gy + 1) * h / 16).max(y0 + 1).min(h);
            for gx in 0..16usize {
                let x0 = gx * w / 16;
                let x1 = ((gx + 1) * w / 16).max(x0 + 1).min(w);
                let mut sum = 0.0f64;
                let mut cnt = 0usize;
                for y in y0..y1 {
                    for x in x0..x1 {
                        let idx = (y * w + x) * 4;
                        let lum = 0.2126 * f64::from(data[idx])
                            + 0.7152 * f64::from(data[idx + 1])
                            + 0.0722 * f64::from(data[idx + 2]);
                        sum += lum;
                        cnt += 1;
                    }
                }
                grid[gy * 16 + gx] = sum / (cnt.max(1) as f64);
            }
        }
        let mean = grid.iter().sum::<f64>() / 256.0;
        let mut var = 0.0f64;
        for v in &mut grid {
            *v -= mean;
            var += *v * *v;
        }
        let std = (var / 256.0).sqrt();
        if std < 2.0 {
            return None;
        }
        let inv_norm = 1.0 / var.sqrt();
        for v in &mut grid {
            *v *= inv_norm;
        }
        Some(grid)
    }

    /// Maximum normalized cross-correlation over all 8 dihedral D4 symmetries.
    fn max_dihedral_ncc(a: &[f64; 256], b: &[f64; 256]) -> f64 {
        let mut best = -1.0f64;
        for flip in [false, true] {
            for rot in 0..4usize {
                let mut dot = 0.0f64;
                for y in 0..16usize {
                    for x in 0..16usize {
                        let (mut sx, sy) = (x, y);
                        if flip {
                            sx = 15 - sx;
                        }
                        let (rx, ry) = match rot {
                            0 => (sx, sy),
                            1 => (15 - sy, sx),
                            2 => (15 - sx, 15 - sy),
                            _ => (sy, 15 - sx),
                        };
                        dot += a[y * 16 + x] * b[ry * 16 + rx];
                    }
                }
                if dot > best {
                    best = dot;
                }
            }
        }
        best
    }
}

impl DuplicationScanner for WorkspaceDuplicationScanner<'_> {
    fn supports_seam_detection(&self) -> bool {
        false
    }

    fn unverified_panels(&self, panels: &[(Id, HashHex)]) -> usize {
        panels
            .iter()
            .filter(|(_, hash)| match self.ws.cache_get(hash) {
                CacheRead::Ok(bytes) => tiny_skia::Pixmap::decode_png(&bytes).is_err(),
                _ => true,
            })
            .count()
    }

    fn scan(&self, panels: &[(Id, HashHex)]) -> Vec<ScanFinding> {
        let fps: Vec<Option<[f64; 256]>> = panels
            .iter()
            .map(|(_, hash)| match self.ws.cache_get(hash) {
                CacheRead::Ok(bytes) => Self::fingerprint(&bytes),
                _ => None,
            })
            .collect();

        let mut findings = Vec::new();
        for i in 0..panels.len() {
            for j in (i + 1)..panels.len() {
                if panels[i].1 == panels[j].1 {
                    findings.push(ScanFinding {
                        seam: false,
                        node_ids: vec![panels[i].0.clone(), panels[j].0.clone()],
                        score: 1.0,
                    });
                    continue;
                }
                if let (Some(fa), Some(fb)) = (&fps[i], &fps[j]) {
                    let score = Self::max_dihedral_ncc(fa, fb);
                    if score >= 0.96 {
                        findings.push(ScanFinding {
                            seam: false,
                            node_ids: vec![panels[i].0.clone(), panels[j].0.clone()],
                            score,
                        });
                    }
                }
            }
        }
        findings
    }
}

/// Run the full Reviewer #2 audit with every available local engine.
pub fn run_audit(
    doc: &FigSmithDocV1,
    rev: u32,
    target: Target,
    ws: &Workspace,
    encoded: Option<EncodedOutput>,
    portable_snapshot: bool,
) -> Result<Report, Failure> {
    let sources = WorkspaceSources { ws, doc };
    let art = CachedSvgInspector { ws };
    let scanner = WorkspaceDuplicationScanner { ws };
    let inputs = AuditInputs {
        rev,
        text_metrics: Some(&ShapedMetrics),
        glyphs: Some(&BundledGlyphs),
        linked_art: Some(&art),
        sources: Some(&sources),
        scanner: Some(&scanner),
        encoded,
        portable_snapshot,
    };
    auditor::audit(doc, target, &inputs)
}

/// Evaluate a structured `osi.preflight/1` journal preflight report with full native font shaping,
/// glyph coverage, linked-SVG inspection, and workspace provenance verification.
#[allow(clippy::too_many_arguments)]
pub fn run_preflight_report(
    doc: &FigSmithDocV1,
    rev: u32,
    preset_override: Option<&str>,
    target: Target,
    opts: figsmith_core::preflight::PreflightOptions,
    ws: &Workspace,
    encoded: Option<EncodedOutput>,
    portable_snapshot: bool,
) -> Result<figsmith_core::preflight::OsiPreflightReportV1, Failure> {
    let preset_slug = preset_override.unwrap_or_else(|| doc.journal_preset.as_str());
    let preset_spec = figsmith_core::preflight::resolve_preflight_preset(preset_slug)
        .ok_or_else(|| Failure::invalid("/preset"))?;
    let measured_encoded = encoded.or_else(|| {
        let mut eval_doc = doc.clone();
        eval_doc.journal_preset = figsmith_core::preflight::mapped_v1_preset_for_journal(
            &preset_spec,
            doc.journal_preset,
        );
        let render_in = crate::render::RenderInputs {
            catalog: None,
            workspace: Some(ws),
            overlay: crate::render::Overlay::None,
            report: None,
        };
        let low = crate::render::lower(&eval_doc, &render_in).ok()?;
        let plos = preset_spec.journal == "PLOS"
            && target.format == figsmith_core::auditor::TargetFormat::Tiff;
        crate::render::encode(
            &eval_doc,
            &low.svg,
            crate::render::ExportKind::from_target(target, plos),
            target.dpi,
            false,
        )
        .ok()
        .map(|e| e.output())
    });
    let sources = WorkspaceSources { ws, doc };
    let art = CachedSvgInspector { ws };
    let scanner = WorkspaceDuplicationScanner { ws };
    let inputs = AuditInputs {
        rev,
        text_metrics: Some(&ShapedMetrics),
        glyphs: Some(&BundledGlyphs),
        linked_art: Some(&art),
        sources: Some(&sources),
        scanner: Some(&scanner),
        encoded: measured_encoded,
        portable_snapshot,
    };
    Ok(figsmith_core::preflight::evaluate_preflight_report(
        doc,
        preset_spec,
        target,
        &inputs,
        opts,
    ))
}

/// Apply native Report.fix IDs through core `apply_fixes`, rerunning all rules.
pub fn apply_fixes(
    branch: &mut Branch,
    report: &Report,
    fix_ids: &[Id],
    ws: &Workspace,
    encoded: Option<EncodedOutput>,
) -> Result<(Changed, Report), Failure> {
    if report.document_id != branch.doc.document_id || report.rev != branch.rev {
        return Err(Failure::new(FailureCode::RevisionConflict, "").with_rev(branch.rev));
    }
    let doc = branch.doc.clone();
    let sources = WorkspaceSources { ws, doc: &doc };
    let art = CachedSvgInspector { ws };
    let scanner = WorkspaceDuplicationScanner { ws };
    let inputs = AuditInputs {
        rev: 0,
        text_metrics: Some(&ShapedMetrics),
        glyphs: Some(&BundledGlyphs),
        linked_art: Some(&art),
        sources: Some(&sources),
        scanner: Some(&scanner),
        encoded,
        portable_snapshot: branch.portable,
    };
    let mut session = Session::open(doc.clone())?;
    let mut r0 = report.clone();
    r0.rev = 0;
    let (changed, mut rep) = auditor::apply_fixes(&mut session, &r0, fix_ids, &inputs)?;
    if session.rev() > 0 {
        branch.push(session.document().clone());
    }
    rep.rev = branch.rev;
    Ok((changed, rep))
}

/// One document owned by this process: a private branch with revision + undo history.
#[derive(Debug, Clone)]
pub struct Branch {
    pub doc: FigSmithDocV1,
    pub rev: u32,
    pub undo: Vec<FigSmithDocV1>,
    /// Workspace-relative file the document was opened from / last saved to.
    pub file: Option<String>,
    /// Opened from a portable bundle with intact snapshots.
    pub portable: bool,
    pub last_report: Option<Report>,
}

impl Branch {
    pub fn open(doc: FigSmithDocV1) -> Result<Branch, Failure> {
        figsmith_core::schema::validate(&doc)?;
        Ok(Branch {
            doc,
            rev: 0,
            undo: Vec::new(),
            file: None,
            portable: false,
            last_report: None,
        })
    }

    pub fn check_rev(&self, rev: u32) -> Result<(), Failure> {
        if rev != self.rev {
            return Err(Failure::new(FailureCode::RevisionConflict, "").with_rev(self.rev));
        }
        Ok(())
    }

    fn push(&mut self, next: FigSmithDocV1) {
        let prev = std::mem::replace(&mut self.doc, next);
        self.undo.push(prev);
        if self.undo.len() > 512 {
            self.undo.remove(0);
        }
        self.rev += 1;
        self.last_report = None;
    }

    /// Insert a node (+ optional source + new credits) atomically against `base_rev`, validating
    /// the complete post-insert document (so new credits and their referencing node validate together).
    pub fn commit_insert(
        &mut self,
        base_rev: u32,
        layer_id: &Id,
        parent_group: Option<&Id>,
        node: figsmith_core::schema::SceneNode,
        source: Option<figsmith_core::schema::Source>,
        credits: &[Credit],
    ) -> Result<Changed, Failure> {
        self.check_rev(base_rev)?;
        let nid = node.id().clone();
        let mut next = self.doc.clone();
        for c in credits {
            match next.attribution.get(&c.id) {
                Some(existing) if existing != c => {
                    let same_immutable = existing.spdx == c.spdx
                        && existing.sha256_norm == c.sha256_norm
                        && existing.title == c.title;
                    if !same_immutable {
                        return Err(Failure::invalid(format!("/attribution/{}", c.id)));
                    }
                }
                Some(_) => {}
                None => {
                    next.attribution.insert(c.id.clone(), c.clone());
                }
            }
        }
        if next.nodes.contains_key(&nid) {
            return Err(Failure::invalid(format!("/nodes/{nid}")));
        }
        if let Some(src) = source {
            next.provenance.insert(nid.clone(), src);
        }
        next.nodes.insert(nid.clone(), node);
        match parent_group {
            None => {
                let layer = next
                    .layers
                    .iter_mut()
                    .find(|l| &l.id == layer_id)
                    .ok_or_else(|| Failure::new(FailureCode::NotFound, "/layers"))?;
                if layer.locked {
                    return Err(Failure::new(FailureCode::Locked, "/layers"));
                }
                layer.roots.push(nid.clone());
            }
            Some(gid) => {
                let Some(figsmith_core::schema::SceneNode::Group(grp)) = next.nodes.get_mut(gid)
                else {
                    return Err(Failure::new(FailureCode::NotFound, format!("/nodes/{gid}")));
                };
                if grp.locked {
                    return Err(Failure::new(FailureCode::Locked, format!("/nodes/{gid}")));
                }
                grp.children.push(nid.clone());
            }
        }
        figsmith_core::schema::validate(&next)?;
        self.push(next);
        Ok(Changed { ids: vec![nid] })
    }

    /// Run one atomic mutation against `base_rev` on a scratch core session seeded with any
    /// new credits. Commits once (one undo step) or leaves the branch untouched.
    pub fn commit<F>(&mut self, base_rev: u32, credits: &[Credit], f: F) -> Result<Changed, Failure>
    where
        F: FnOnce(&mut Session) -> Result<Changed, Failure>,
    {
        self.check_rev(base_rev)?;
        let mut seeded = self.doc.clone();
        for c in credits {
            match seeded.attribution.get(&c.id) {
                Some(existing) if existing != c => {
                    // Immutable metadata conflict (§4): reject.
                    let same_immutable = existing.spdx == c.spdx
                        && existing.sha256_norm == c.sha256_norm
                        && existing.title == c.title;
                    if !same_immutable {
                        return Err(Failure::invalid(format!("/attribution/{}", c.id)));
                    }
                }
                Some(_) => {}
                None => {
                    seeded.attribution.insert(c.id.clone(), c.clone());
                }
            }
        }
        let mut session = Session::open(seeded)?;
        let changed = f(&mut session)?;
        if session.rev() == 0 || session.document() == &self.doc {
            return Ok(Changed::default());
        }
        self.push(session.document().clone());
        Ok(changed)
    }

    /// Replace the whole document in one step (macro staging), validating first.
    pub fn replace(&mut self, base_rev: u32, next: FigSmithDocV1) -> Result<(), Failure> {
        self.check_rev(base_rev)?;
        figsmith_core::schema::validate(&next)?;
        if next != self.doc {
            self.push(next);
        }
        Ok(())
    }
}

/// Lowercase hex digest helper as a typed hash.
pub fn hash_of(bytes: &[u8]) -> HashHex {
    HashHex::new(sha256_hex(bytes)).expect("hex digest")
}

/// Map of credit IDs → credits for the given catalog icon IDs.
pub fn credits_map(credits: Vec<Credit>) -> BTreeMap<Id, Credit> {
    credits.into_iter().map(|c| (c.id.clone(), c)).collect()
}
