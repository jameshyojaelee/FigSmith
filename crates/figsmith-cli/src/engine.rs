//! Audit engine wiring: shaped text metrics, bundled glyph coverage, granted-workspace source
//! hashing, cache verification and linked-SVG inspection feed core `auditor::audit`.
//!
//! Also the document branch: core `Session` semantics (revision checks, validation before
//! commit, one undo step per change) plus credit-ledger seeding, which core edits cannot
//! express (credits enter only alongside the placement that references them).

use std::collections::BTreeMap;

use figsmith_core::auditor::{
    self, AuditInputs, DuplicationScanner, EncodedOutput, GlyphCoverage as _, LinkedArt,
    LinkedArtInspector, Report, ScanFinding, SourceResolver, Target,
};
use figsmith_core::biosuite::{MediaObservation, SourceObservation};
use figsmith_core::commands::{Changed, Session};
use figsmith_core::schema::{App, Credit, FigSmithDocV1, HashHex, Id, Selector};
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

/// Linked-SVG inspector (`P1-FS-4`, `P0-SEAM-3`): delegates to `figsmith_core::svg_inspect`
/// (shared with `figsmith-wasm`) with bundled `Arimo` + `STIX Two Math` glyph coverage.
pub struct CachedSvgInspector<'a> {
    pub ws: &'a Workspace,
}

impl LinkedArtInspector for CachedSvgInspector<'_> {
    fn inspect(&self, media: &HashHex) -> Option<LinkedArt> {
        let CacheRead::Ok(bytes) = self.ws.cache_get(media) else {
            return None;
        };
        let s = std::str::from_utf8(&bytes).ok()?;
        figsmith_core::svg_inspect::inspect_linked_svg_with_glyphs(s, |plain| {
            BundledGlyphs.missing_glyphs(plain, false, false).len()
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
