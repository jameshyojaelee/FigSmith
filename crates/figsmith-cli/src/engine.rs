//! Audit engine wiring: shaped text metrics, bundled glyph coverage, granted-workspace source
//! hashing, cache verification and linked-SVG inspection feed core `auditor::audit`.
//!
//! Also the document branch: core `Session` semantics (revision checks, validation before
//! commit, one undo step per change) plus credit-ledger seeding, which core edits cannot
//! express (credits enter only alongside the placement that references them).

use std::collections::{BTreeMap, BTreeSet};
use std::io::Cursor;

use base64::Engine as _;
use figsmith_core::auditor::{
    self, AuditInputs, CheckStatus, DuplicationScanner, EncodedOutput, Finding, GateStatus,
    GlyphCoverage as _, LinkedArt, LinkedArtInspector, Metric, MetricUnit, Relation, Report, Rule,
    ScanFinding, Severity, SourceResolver, Target,
};
use figsmith_core::biosuite::{MediaObservation, OsiHandoffV2Envelope, SourceObservation};
use figsmith_core::commands::{Changed, Session};
use figsmith_core::schema::{
    App, Credit, FigSmithDocV1, HashHex, Id, LinkedPanelNode, Mime, SceneNode, SceneTree, Selector,
};
use figsmith_core::{sha256_hex, Failure, FailureCode};

use crate::fonts::{BundledGlyphs, ShapedMetrics};
use crate::workspace::{CacheRead, Workspace};

/// Granted-workspace source resolver (FIG-011). Local selectors hash the granted file; BioSuite
/// selectors hash the granted file and observe ONLY actual on-disk raw-input digests (sibling
/// `envelope.json` or `.raw-inputs.json`) — never echoing `doc.provenance` back (`R02-F-09`).
pub struct WorkspaceSources<'a> {
    pub ws: &'a Workspace,
    pub doc: &'a FigSmithDocV1,
}

impl WorkspaceSources<'_> {
    fn observed_raw_inputs(&self, selector: &Selector) -> Vec<HashHex> {
        let _ = self.doc;
        if selector.app == App::Local {
            return Vec::new();
        }
        // 1. If `selector.file` sits inside an `osi-handoff-v2` layout (`<dir>/payload/<name>`),
        // read the actual on-disk sibling `<dir>/envelope.json`.
        let rel = std::path::Path::new(
            selector
                .file
                .strip_prefix("vault://")
                .unwrap_or(&selector.file),
        );
        if let (Some(fname), Some(parent)) = (
            rel.file_name().and_then(|s| s.to_str()),
            rel.parent(),
        ) {
            if parent.file_name().and_then(|s| s.to_str()) == Some("payload") {
                if let Some(handoff_dir) = parent.parent() {
                    let env_rel = handoff_dir.join("envelope.json");
                    if let Some(env_str) = env_rel.to_str() {
                        if let Ok(env_bytes) = self.ws.read(
                            env_str,
                            "",
                            crate::biosuite_client::MAX_ENVELOPE_BYTES,
                        ) {
                            if let Ok(env) =
                                serde_json::from_slice::<OsiHandoffV2Envelope>(&env_bytes)
                            {
                                if env.file_name == fname {
                                    return env
                                        .provenance
                                        .raw_input_sha256s
                                        .iter()
                                        .filter_map(|h| HashHex::new(h.clone()).ok())
                                        .collect();
                                }
                            }
                        }
                    }
                }
            }
        }
        // 2. Optional sibling `<selector.file>.raw-inputs.json` sidecar on disk.
        let sidecar = format!("{}.raw-inputs.json", selector.file);
        if let Ok(bytes) = self.ws.read(&sidecar, "", 64 * 1024) {
            if let Ok(val) = serde_json::from_slice::<serde_json::Value>(&bytes) {
                let arr = val
                    .as_array()
                    .or_else(|| val.get("rawInputSha256s").and_then(|v| v.as_array()));
                if let Some(arr) = arr {
                    return arr
                        .iter()
                        .filter_map(|v| v.as_str())
                        .filter_map(|s| HashHex::new(s.to_owned()).ok())
                        .collect();
                }
            }
        }
        Vec::new()
    }
}

impl SourceResolver for WorkspaceSources<'_> {
    fn source(&self, selector: &Selector) -> SourceObservation {
        match self
            .ws
            .read(&selector.file, "", figsmith_core::io::MAX_TOTAL_BYTES)
        {
            Ok(bytes) => SourceObservation::Present {
                sha256: HashHex::new(sha256_hex(&bytes)).expect("hex digest"),
                raw_inputs: self.observed_raw_inputs(selector),
            },
            Err(_) => SourceObservation::Missing,
        }
    }
    fn media(&self, sha256: &HashHex) -> MediaObservation {
        match self.ws.media_get(self.doc, sha256) {
            CacheRead::Ok(_) => MediaObservation::Verified,
            CacheRead::Missing => MediaObservation::Missing,
            CacheRead::Mismatch => MediaObservation::Mismatch,
        }
    }
}

fn linked_svg_firewall_config() -> figsmith_core::figsmith_svg::firewall::FirewallConfig {
    figsmith_core::figsmith_svg::firewall::FirewallConfig {
        allow_embedded_raster: true,
        max_raw_bytes: figsmith_core::io::MAX_SCENE_OR_MEDIA_BYTES as usize,
        ..Default::default()
    }
}

fn inspect_linked_svg_bytes(bytes: &[u8]) -> Option<LinkedArt> {
    let s = std::str::from_utf8(bytes).ok()?;
    let clean = figsmith_core::figsmith_svg::firewall::sanitize_and_validate(
        s,
        &linked_svg_firewall_config(),
    )
    .ok()?;
    figsmith_core::svg_inspect::inspect_linked_svg_with_glyphs(&clean.clean_xml, |plain| {
        BundledGlyphs.missing_glyphs(plain, false, false).len()
    })
}

/// Linked-SVG inspector (`P1-FS-4`, `P0-SEAM-3`, `C2-MAJOR-6`): runs `figsmith_svg::firewall`
/// before delegating to `figsmith_core::svg_inspect` with bundled `Arimo` + `STIX Two Math`
/// glyph coverage so active/unsafe cached SVGs never pass inspection silently.
pub struct CachedSvgInspector<'a> {
    pub ws: &'a Workspace,
}

impl LinkedArtInspector for CachedSvgInspector<'_> {
    fn inspect(&self, media: &HashHex) -> Option<LinkedArt> {
        let CacheRead::Ok(bytes) = self.ws.cache_get(media) else {
            return None;
        };
        inspect_linked_svg_bytes(&bytes)
    }
}

struct DocSvgInspector<'a> {
    ws: &'a Workspace,
    doc: &'a FigSmithDocV1,
}

impl LinkedArtInspector for DocSvgInspector<'_> {
    fn inspect(&self, media: &HashHex) -> Option<LinkedArt> {
        let CacheRead::Ok(bytes) = self.ws.media_get(self.doc, media) else {
            return None;
        };
        inspect_linked_svg_bytes(&bytes)
    }
}

const FP_DIM: usize = 32;
const FP_LEN: usize = FP_DIM * FP_DIM;

#[derive(Debug, Clone)]
struct RasterFingerprint {
    raw: [f64; FP_LEN],
    dc: [f64; FP_LEN],
    dc_std: f64,
    lap: [f64; FP_LEN],
    lap_std: f64,
}

/// Local pure-Rust FIG-013 microscopy/blot duplication scanner:
/// - Exact SHA-256 match
/// - 32×32 per-channel variance-normalized fingerprint (`max(std_r, std_g, std_b, std_luma) >= 2.0`)
///   so sparse blue DAPI nuclear fields are never silently skipped (`C2-FATAL-2`, `R02-F-07`)
/// - 8-orientation dihedral D4 normalized cross-correlation (signed magnitude `|dot|` to catch
///   intensity inversions `255 - I`) gated by doubly-centered interaction + 2D Laplacian
///   high-frequency residuals so independent Western blots never collide (`C2-FATAL-1`).
pub struct WorkspaceDuplicationScanner<'a> {
    pub ws: &'a Workspace,
    pub doc: &'a FigSmithDocV1,
}

impl WorkspaceDuplicationScanner<'_> {
    /// Decode PNG (alpha-composited over white) or JPEG bytes into sRGB triples.
    fn decode_rgb(bytes: &[u8]) -> Option<(usize, usize, Vec<[u8; 3]>)> {
        if let Ok(pm) = tiny_skia::Pixmap::decode_png(bytes) {
            let w = pm.width() as usize;
            let h = pm.height() as usize;
            if w == 0 || h == 0 {
                return None;
            }
            let data = pm.data();
            let mut rgb = Vec::with_capacity(w * h);
            for px in data.as_chunks::<4>().0 {
                // `tiny_skia::Pixmap` stores premultiplied RGBA; composite over white (`C2-MINOR-1`).
                let bg = 255u8.saturating_sub(px[3]);
                rgb.push([
                    px[0].saturating_add(bg),
                    px[1].saturating_add(bg),
                    px[2].saturating_add(bg),
                ]);
            }
            return Some((w, h, rgb));
        }
        let mut dec = zune_jpeg::JpegDecoder::new(Cursor::new(bytes));
        let pixels = dec.decode().ok()?;
        let info = dec.info()?;
        let w = usize::from(info.width);
        let h = usize::from(info.height);
        if w == 0 || h == 0 {
            return None;
        }
        let comps = usize::from(info.components);
        let mut rgb = Vec::with_capacity(w * h);
        match comps {
            3 => {
                for px in pixels.as_chunks::<3>().0 {
                    rgb.push([px[0], px[1], px[2]]);
                }
            }
            1 => {
                for &g in &pixels {
                    rgb.push([g, g, g]);
                }
            }
            4 => {
                for px in pixels.as_chunks::<4>().0 {
                    rgb.push([px[0], px[1], px[2]]);
                }
            }
            _ => return None,
        }
        (rgb.len() == w * h).then_some((w, h, rgb))
    }

    fn grid_std(grid: &[f64; FP_LEN]) -> f64 {
        let mean = grid.iter().sum::<f64>() / (FP_LEN as f64);
        let var = grid.iter().map(|v| (v - mean) * (v - mean)).sum::<f64>() / (FP_LEN as f64);
        var.sqrt()
    }

    fn normalize_zero_mean(grid: &[f64; FP_LEN]) -> ([f64; FP_LEN], f64) {
        let mean = grid.iter().sum::<f64>() / (FP_LEN as f64);
        let mut out = [0.0f64; FP_LEN];
        let mut sum_sq = 0.0f64;
        for (i, &v) in grid.iter().enumerate() {
            let d = v - mean;
            out[i] = d;
            sum_sq += d * d;
        }
        let std = (sum_sq / (FP_LEN as f64)).sqrt();
        if sum_sq > 1e-12 {
            let inv = 1.0 / sum_sq.sqrt();
            for v in &mut out {
                *v *= inv;
            }
        }
        (out, std)
    }

    /// Downsample decoded PNG/JPEG image into a 32×32 per-channel variance-normalized fingerprint
    /// with doubly-centered and 2D Laplacian high-frequency residuals.
    fn fingerprint(bytes: &[u8]) -> Option<RasterFingerprint> {
        let (w, h, rgb) = Self::decode_rgb(bytes)?;
        let mut r_grid = [0.0f64; FP_LEN];
        let mut g_grid = [0.0f64; FP_LEN];
        let mut b_grid = [0.0f64; FP_LEN];
        let mut l_grid = [0.0f64; FP_LEN];

        for gy in 0..FP_DIM {
            let y0 = gy * h / FP_DIM;
            let y1 = ((gy + 1) * h / FP_DIM).max(y0 + 1).min(h);
            for gx in 0..FP_DIM {
                let x0 = gx * w / FP_DIM;
                let x1 = ((gx + 1) * w / FP_DIM).max(x0 + 1).min(w);
                let mut sr = 0.0f64;
                let mut sg = 0.0f64;
                let mut sb = 0.0f64;
                let mut cnt = 0usize;
                for y in y0..y1 {
                    let row_off = y * w;
                    for x in x0..x1 {
                        let px = rgb[row_off + x];
                        sr += f64::from(px[0]);
                        sg += f64::from(px[1]);
                        sb += f64::from(px[2]);
                        cnt += 1;
                    }
                }
                let denom = cnt.max(1) as f64;
                let rm = sr / denom;
                let gm = sg / denom;
                let bm = sb / denom;
                let idx = gy * FP_DIM + gx;
                r_grid[idx] = rm;
                g_grid[idx] = gm;
                b_grid[idx] = bm;
                l_grid[idx] = 0.2126 * rm + 0.7152 * gm + 0.0722 * bm;
            }
        }

        let std_r = Self::grid_std(&r_grid);
        let std_g = Self::grid_std(&g_grid);
        let std_b = Self::grid_std(&b_grid);
        let std_l = Self::grid_std(&l_grid);
        let max_ch_std = std_r.max(std_g).max(std_b).max(std_l);
        if max_ch_std < 2.0 {
            return None;
        }

        // Use Rec.709 luminance when well-represented; otherwise fall back to the highest-variance
        // RGB channel so pure blue DAPI (`0.0722` luma weight) or red fluorophores are screened at
        // full SNR (`C2-FATAL-2`, `R02-F-07`).
        let chosen: &[f64; FP_LEN] = if std_l >= 0.5 * max_ch_std && std_l >= 2.0 {
            &l_grid
        } else if std_b >= std_r && std_b >= std_g {
            &b_grid
        } else if std_g >= std_r {
            &g_grid
        } else {
            &r_grid
        };

        let (raw, _raw_std) = Self::normalize_zero_mean(chosen);

        // Doubly-centered residual (D4-equivariant): subtracts 1D row and column marginal profiles,
        // removing shared horizontal loading-control bands and plot axes while preserving local
        // band variation and texture.
        let mut row_means = [0.0f64; FP_DIM];
        let mut col_means = [0.0f64; FP_DIM];
        let mut total = 0.0f64;
        for y in 0..FP_DIM {
            for x in 0..FP_DIM {
                let v = chosen[y * FP_DIM + x];
                row_means[y] += v;
                col_means[x] += v;
                total += v;
            }
        }
        let global_mean = total / (FP_LEN as f64);
        for m in &mut row_means {
            *m /= FP_DIM as f64;
        }
        for m in &mut col_means {
            *m /= FP_DIM as f64;
        }
        let mut dc_raw = [0.0f64; FP_LEN];
        for y in 0..FP_DIM {
            for x in 0..FP_DIM {
                dc_raw[y * FP_DIM + x] =
                    chosen[y * FP_DIM + x] - row_means[y] - col_means[x] + global_mean;
            }
        }
        let (dc, dc_std) = Self::normalize_zero_mean(&dc_raw);

        // 2D 4-neighbor Laplacian residual (D4-equivariant): captures sharp edges and gel/cell
        // texture so independent smooth Western blots cannot collide at high NCC (`C2-FATAL-1`).
        let mut lap_raw = [0.0f64; FP_LEN];
        for y in 0..FP_DIM {
            let ym = y.saturating_sub(1);
            let yp = (y + 1).min(FP_DIM - 1);
            for x in 0..FP_DIM {
                let xm = x.saturating_sub(1);
                let xp = (x + 1).min(FP_DIM - 1);
                let c = chosen[y * FP_DIM + x];
                lap_raw[y * FP_DIM + x] = 4.0 * c
                    - chosen[ym * FP_DIM + x]
                    - chosen[yp * FP_DIM + x]
                    - chosen[y * FP_DIM + xm]
                    - chosen[y * FP_DIM + xp];
            }
        }
        let (lap, lap_std) = Self::normalize_zero_mean(&lap_raw);

        Some(RasterFingerprint {
            raw,
            dc,
            dc_std,
            lap,
            lap_std,
        })
    }

    fn dot_d4(a: &[f64; FP_LEN], b: &[f64; FP_LEN], flip: bool, rot: usize) -> f64 {
        let last = FP_DIM - 1;
        let mut dot = 0.0f64;
        for y in 0..FP_DIM {
            for x in 0..FP_DIM {
                let sx = if flip { last - x } else { x };
                let sy = y;
                let (rx, ry) = match rot {
                    0 => (sx, sy),
                    1 => (last - sy, sx),
                    2 => (last - sx, last - sy),
                    _ => (sy, last - sx),
                };
                dot += a[y * FP_DIM + x] * b[ry * FP_DIM + rx];
            }
        }
        dot
    }

    /// Maximum D4 dihedral similarity gated by doubly-centered and Laplacian high-frequency
    /// agreement. Uses signed magnitude (`|dot|`) to detect inverted LUTs (`255 - I`) while
    /// requiring matching residual sign across `raw`, `dc`, and `lap`.
    fn max_dihedral_similarity(a: &RasterFingerprint, b: &RasterFingerprint) -> Option<f64> {
        let mut best: Option<f64> = None;
        for flip in [false, true] {
            for rot in 0..4usize {
                let s_raw = Self::dot_d4(&a.raw, &b.raw, flip, rot);
                let raw_abs = s_raw.abs();
                if raw_abs < 0.96 - 1e-9 {
                    continue;
                }
                let sign = if s_raw >= 0.0 { 1.0 } else { -1.0 };

                if a.dc_std >= 0.5 && b.dc_std >= 0.5 {
                    let s_dc = sign * Self::dot_d4(&a.dc, &b.dc, flip, rot);
                    if s_dc < 0.85 {
                        continue;
                    }
                } else if (a.dc_std >= 2.0) != (b.dc_std >= 2.0) {
                    continue;
                }

                if a.lap_std >= 0.5 && b.lap_std >= 0.5 {
                    let s_lap = sign * Self::dot_d4(&a.lap, &b.lap, flip, rot);
                    if s_lap < 0.88 {
                        continue;
                    }
                } else if (a.lap_std >= 2.0) != (b.lap_std >= 2.0) {
                    continue;
                }

                best = Some(best.map_or(raw_abs, |prev| prev.max(raw_abs)));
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
            .filter(|(_, hash)| match self.ws.media_get(self.doc, hash) {
                CacheRead::Ok(bytes) => Self::decode_rgb(&bytes).is_none(),
                _ => true,
            })
            .count()
    }

    fn scan(&self, panels: &[(Id, HashHex)]) -> Vec<ScanFinding> {
        let fps: Vec<Option<RasterFingerprint>> = panels
            .iter()
            .map(|(_, hash)| match self.ws.media_get(self.doc, hash) {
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
                    if let Some(score) = Self::max_dihedral_similarity(fa, fb) {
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

/// Extract embedded `data:image/*;base64,...` raster payloads from a sanitized SVG string (`C2-MAJOR-1`).
fn extract_svg_embedded_rasters(clean_svg: &str) -> Vec<(HashHex, Vec<u8>)> {
    let Ok(parsed) = roxmltree::Document::parse(clean_svg) else {
        return Vec::new();
    };
    let mut out = Vec::new();
    for node in parsed.descendants() {
        if !node.is_element() || node.tag_name().name() != "image" {
            continue;
        }
        let href = node
            .attribute("href")
            .or_else(|| {
                node.attributes()
                    .find(|a| a.name() == "href" && a.namespace() == Some("http://www.w3.org/1999/xlink"))
                    .map(|a| a.value())
            });
        let Some(uri) = href.map(str::trim) else {
            continue;
        };
        let lower_prefix: String = uri.chars().take(64).collect::<String>().to_ascii_lowercase();
        if !lower_prefix.starts_with("data:image/") {
            continue;
        }
        let Some(marker) = lower_prefix.find(";base64,") else {
            continue;
        };
        let b64_raw = &uri[marker + ";base64,".len()..];
        let compact: String = b64_raw.chars().filter(|c| !c.is_ascii_whitespace()).collect();
        if let Ok(decoded) = base64::engine::general_purpose::STANDARD.decode(compact.as_bytes()) {
            if let Ok(hash) = HashHex::new(sha256_hex(&decoded)) {
                out.push((hash, decoded));
            }
        }
    }
    out
}

fn is_visible_node(doc: &FigSmithDocV1, tree: &SceneTree, nid: &Id) -> bool {
    let Some(node) = doc.nodes.get(nid) else {
        return false;
    };
    if !node.visible() {
        return false;
    }
    for anc in tree.ancestors(nid) {
        if doc.nodes.get(&anc).is_some_and(|n| !n.visible()) {
            return false;
        }
    }
    let layer_id = tree.layer_of.get(nid);
    doc.layers
        .iter()
        .find(|l| Some(&l.id) == layer_id)
        .is_some_and(|l| l.visible)
}

fn is_exempt_same_source_pair(
    a_id: &Id,
    a_panel: &LinkedPanelNode,
    b_id: &Id,
    b_panel: &LinkedPanelNode,
) -> bool {
    if a_panel.source_id != b_panel.source_id {
        return false;
    }
    let valid_inset = |child: &LinkedPanelNode, parent_id: &Id| -> bool {
        let Some(z) = &child.zoom_source else {
            return false;
        };
        if &z.panel_id != parent_id {
            return false;
        }
        let crop_area = child
            .crop_rect
            .as_ref()
            .map_or(z.rect_norm.w * z.rect_norm.h, |c| c.w * c.h);
        crop_area < 0.95
    };
    if valid_inset(a_panel, b_id) || valid_inset(b_panel, a_id) {
        return true;
    }
    if let (Some(ca), Some(cb)) = (&a_panel.crop_rect, &b_panel.crop_rect) {
        let disjoint = ca.x + ca.w <= cb.x + 1e-6
            || cb.x + cb.w <= ca.x + 1e-6
            || ca.y + ca.h <= cb.y + 1e-6
            || cb.y + cb.h <= ca.y + 1e-6;
        if disjoint {
            return true;
        }
    }
    false
}

/// Augment core `auditor::audit` output with CLI-workspace security & forensic checks:
/// - `C2-MAJOR-6`: run `figsmith_svg::firewall` on every visible cached linked SVG and emit a
///   blocking `FIG-014 UNSAFE_LINKED_SVG` error when active content / remote refs are present.
/// - `C2-MAJOR-1`: extract embedded `data:image/*;base64,...` rasters from visible linked SVGs
///   (e.g. `osi.panel.svg-raster/1`) and screen them through `WorkspaceDuplicationScanner` against
///   both other SVG rasters and visible PNG panels.
fn augment_report_with_svg_security_and_embedded_rasters(
    doc: &FigSmithDocV1,
    ws: &Workspace,
    report: &mut Report,
) {
    let Ok(tree) = SceneTree::build(doc) else {
        return;
    };
    struct PanelRaster<'a> {
        node_id: Id,
        panel: &'a LinkedPanelNode,
        sha: HashHex,
        fp: Option<RasterFingerprint>,
        is_svg_raster: bool,
    }

    let fw_cfg = linked_svg_firewall_config();
    let mut unsafe_svgs: Vec<Id> = Vec::new();
    let mut rasters: Vec<PanelRaster<'_>> = Vec::new();
    let mut any_svg_raster = false;

    for (nid, node) in &doc.nodes {
        let SceneNode::LinkedPanel(panel) = node else {
            continue;
        };
        if !is_visible_node(doc, &tree, nid) {
            continue;
        }
        let Some(ev) = doc.provenance.get(&panel.source_id).and_then(|s| s.current()) else {
            continue;
        };
        match ev.media.mime {
            Mime::Svg => {
                let CacheRead::Ok(bytes) = ws.media_get(doc, &ev.media.sha256) else {
                    continue;
                };
                let sanitized = std::str::from_utf8(&bytes).ok().and_then(|s| {
                    figsmith_core::figsmith_svg::firewall::sanitize_and_validate(s, &fw_cfg).ok()
                });
                let Some(clean) = sanitized else {
                    unsafe_svgs.push(nid.clone());
                    continue;
                };
                for (r_sha, r_bytes) in extract_svg_embedded_rasters(&clean.clean_xml) {
                    any_svg_raster = true;
                    let fp = WorkspaceDuplicationScanner::fingerprint(&r_bytes);
                    rasters.push(PanelRaster {
                        node_id: nid.clone(),
                        panel,
                        sha: r_sha,
                        fp,
                        is_svg_raster: true,
                    });
                }
            }
            Mime::Png => {
                if let CacheRead::Ok(bytes) = ws.media_get(doc, &ev.media.sha256) {
                    let fp = WorkspaceDuplicationScanner::fingerprint(&bytes);
                    rasters.push(PanelRaster {
                        node_id: nid.clone(),
                        panel,
                        sha: ev.media.sha256.clone(),
                        fp,
                        is_svg_raster: false,
                    });
                }
            }
            Mime::Json => {}
        }
    }

    let mut mutated = false;
    for nid in unsafe_svgs {
        mutated = true;
        report.errors.push(Finding {
            rule: Rule::Fig014,
            severity: Severity::Error,
            code: Id::new("UNSAFE_LINKED_SVG").expect("finding code"),
            node_ids: vec![nid],
            bounds_mm: None,
            metrics: vec![],
            fix: None,
            remediation: None,
        });
        if let Some(c) = report.checks.iter_mut().find(|c| c.rule == Rule::Fig014) {
            if c.status == CheckStatus::NotApplicable {
                c.status = CheckStatus::Complete;
                c.reason = None;
            }
        }
    }

    if any_svg_raster {
        if let Some(c) = report.checks.iter_mut().find(|c| c.rule == Rule::Fig013) {
            if c.status == CheckStatus::NotApplicable {
                c.status = CheckStatus::Complete;
                c.reason = None;
                mutated = true;
            }
        }
        let mut reported_pairs: BTreeSet<(Id, Id)> = BTreeSet::new();
        for i in 0..rasters.len() {
            for j in (i + 1)..rasters.len() {
                if !rasters[i].is_svg_raster && !rasters[j].is_svg_raster {
                    continue;
                }
                if rasters[i].node_id == rasters[j].node_id {
                    continue;
                }
                if is_exempt_same_source_pair(
                    &rasters[i].node_id,
                    rasters[i].panel,
                    &rasters[j].node_id,
                    rasters[j].panel,
                ) {
                    continue;
                }
                let pair_key = if rasters[i].node_id <= rasters[j].node_id {
                    (rasters[i].node_id.clone(), rasters[j].node_id.clone())
                } else {
                    (rasters[j].node_id.clone(), rasters[i].node_id.clone())
                };
                if reported_pairs.contains(&pair_key) {
                    continue;
                }

                let matched = if rasters[i].sha == rasters[j].sha {
                    Some((1.0f64, true))
                } else if let (Some(fa), Some(fb)) = (&rasters[i].fp, &rasters[j].fp) {
                    WorkspaceDuplicationScanner::max_dihedral_similarity(fa, fb)
                        .map(|score| (score, score >= 0.9999))
                } else {
                    None
                };

                if let Some((score, hard_error)) = matched {
                    reported_pairs.insert(pair_key.clone());
                    mutated = true;
                    let severity = if hard_error {
                        Severity::Error
                    } else {
                        Severity::Warning
                    };
                    let finding = Finding {
                        rule: Rule::Fig013,
                        severity,
                        code: Id::new("DUPLICATE").expect("finding code"),
                        node_ids: vec![pair_key.0, pair_key.1],
                        bounds_mm: None,
                        metrics: vec![Metric {
                            name: Id::new("score").expect("metric name"),
                            value: score,
                            unit: MetricUnit::Ratio,
                            relation: Relation::Observed,
                            limit: None,
                        }],
                        fix: None,
                        remediation: None,
                    };
                    if hard_error {
                        report.errors.push(finding);
                    } else {
                        report.warnings.push(finding);
                    }
                }
            }
        }
    }

    if mutated {
        let any_incomplete = report
            .checks
            .iter()
            .any(|c| c.status == CheckStatus::Incomplete);
        report.status = if !report.errors.is_empty() {
            GateStatus::Blocked
        } else if any_incomplete {
            GateStatus::Incomplete
        } else if !report.warnings.is_empty() {
            GateStatus::Review
        } else {
            GateStatus::Pass
        };
        report.score = if any_incomplete {
            None
        } else {
            Some(
                (100 - 10 * report.errors.len() as i64 - 2 * report.warnings.len() as i64).max(0),
            )
        };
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
    let art = DocSvgInspector { ws, doc };
    let scanner = WorkspaceDuplicationScanner { ws, doc };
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
    let mut report = auditor::audit(doc, target, &inputs)?;
    augment_report_with_svg_security_and_embedded_rasters(doc, ws, &mut report);
    Ok(report)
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
    let art = DocSvgInspector { ws, doc };
    let scanner = WorkspaceDuplicationScanner { ws, doc };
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
    let art = DocSvgInspector { ws, doc: &doc };
    let scanner = WorkspaceDuplicationScanner { ws, doc: &doc };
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
    augment_report_with_svg_security_and_embedded_rasters(&branch.doc, ws, &mut rep);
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
