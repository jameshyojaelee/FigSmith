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

/// Linked-SVG inspector: smallest declared font size (pt at native size, px→pt at 96 dpi),
/// declared families, and glyphs the bundled faces cannot render.
pub struct CachedSvgInspector<'a> {
    pub ws: &'a Workspace,
}

fn attr_values<'s>(s: &'s str, name: &str) -> Vec<&'s str> {
    let pat = format!("{name}=\"");
    let mut out = Vec::new();
    let mut rest = s;
    while let Some(i) = rest.find(&pat) {
        let after = &rest[i + pat.len()..];
        if let Some(j) = after.find('"') {
            out.push(&after[..j]);
            rest = &after[j..];
        } else {
            break;
        }
    }
    out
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

fn parse_length_pt(raw: &str) -> Option<f64> {
    let v = raw.trim().trim_end_matches(';').trim();
    let (num, unit) = v
        .find(|c: char| c.is_ascii_alphabetic())
        .map(|i| (&v[..i], &v[i..]))
        .unwrap_or((v, "px"));
    let x = num.trim().parse::<f64>().ok()?;
    if !x.is_finite() || x <= 0.0 {
        return None;
    }
    Some(match unit {
        "pt" => x,
        "mm" => x * 72.0 / 25.4,
        _ => x * 0.75,
    })
}

fn css_prop_values<'s>(s: &'s str, prop: &str) -> Vec<&'s str> {
    let pat = format!("{prop}:");
    let lower = s.to_ascii_lowercase();
    let mut out = Vec::new();
    let mut cursor = 0usize;
    while let Some(rel) = lower[cursor..].find(&pat) {
        let start = cursor + rel + pat.len();
        let rest = &s[start..];
        let end = rest
            .find([';', '}', '"', '\''])
            .unwrap_or(rest.len());
        out.push(&rest[..end]);
        cursor = start + end;
    }
    out
}

fn extract_embedded_png_dimensions(svg: &str) -> Vec<[u32; 2]> {
    let mut out = Vec::new();
    let marker = "data:image/png;base64,";
    let lower = svg.to_ascii_lowercase();
    let mut cursor = 0usize;
    while let Some(rel) = lower[cursor..].find(marker) {
        let start = cursor + rel + marker.len();
        let rest = &svg[start..];
        let end = rest.find(['"', '\'', ')']).unwrap_or(rest.len());
        let b64 = &rest[..end];
        // PNG signature + IHDR is 24 bytes -> 32 base64 chars (round up to 44 chars for safety).
        let prefix: String = b64
            .chars()
            .filter(|c| !c.is_ascii_whitespace())
            .take(44)
            .collect();
        let aligned = (prefix.len() / 4) * 4;
        if aligned >= 32 {
            if let Ok(head) = base64::engine::general_purpose::STANDARD.decode(&prefix[..aligned]) {
                if let Some((w, h)) = figsmith_core::io::png_dimensions(&head) {
                    out.push([w, h]);
                }
            }
        }
        cursor = start + end;
    }
    out
}

impl LinkedArtInspector for CachedSvgInspector<'_> {
    fn inspect(&self, media: &HashHex) -> Option<LinkedArt> {
        let CacheRead::Ok(bytes) = self.ws.cache_get(media) else {
            return None;
        };
        let s = String::from_utf8_lossy(&bytes);
        let mut min: Option<f64> = None;
        for v in attr_values(&s, "font-size")
            .into_iter()
            .chain(css_prop_values(&s, "font-size"))
        {
            if let Some(pt) = parse_length_pt(v) {
                min = Some(min.map_or(pt, |m: f64| m.min(pt)));
            }
        }
        let mut min_stroke: Option<f64> = None;
        for v in attr_values(&s, "stroke-width")
            .into_iter()
            .chain(css_prop_values(&s, "stroke-width"))
        {
            if let Some(pt) = parse_length_pt(v) {
                min_stroke = Some(min_stroke.map_or(pt, |m: f64| m.min(pt)));
            }
        }
        let mut colors: Vec<HexColor> = Vec::new();
        for attr in ["fill", "stroke"] {
            for v in attr_values(&s, attr)
                .into_iter()
                .chain(css_prop_values(&s, attr))
            {
                if let Some(hex) = parse_hex_color(v) {
                    colors.push(hex);
                }
            }
        }
        colors.sort();
        colors.dedup();
        let embedded_rasters = extract_embedded_png_dimensions(&s);
        let mut families: Vec<String> = attr_values(&s, "font-family")
            .into_iter()
            .chain(css_prop_values(&s, "font-family"))
            .flat_map(|f| f.split(','))
            .map(|f| f.trim().trim_matches('\'').trim_matches('"').to_owned())
            .filter(|f| !f.is_empty())
            .collect();
        families.sort();
        families.dedup();
        let mut missing = 0usize;
        let mut rest: &str = &s;
        while let Some(i) = rest.find("<text") {
            let after = &rest[i..];
            let Some(gt) = after.find('>') else { break };
            let Some(end) = after.find("</text>") else { break };
            if gt < end {
                let inner = &after[gt + 1..end];
                let plain: String = {
                    let mut o = String::new();
                    let mut tag = false;
                    for c in inner.chars() {
                        match c {
                            '<' => tag = true,
                            '>' => tag = false,
                            _ if !tag => o.push(c),
                            _ => {}
                        }
                    }
                    o
                };
                use figsmith_core::auditor::GlyphCoverage;
                missing += BundledGlyphs.missing_glyphs(&plain, false, false).len();
            }
            rest = &after[end + 7..];
        }
        Some(LinkedArt {
            min_font_pt: min,
            families,
            missing_glyphs: missing,
            colors,
            min_stroke_pt: min_stroke,
            embedded_rasters,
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
