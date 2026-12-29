//! The 38 grounded MCP tools (29 V1 static + 6 Motion Studio + 3 V4 scientific authoring)
//! over one native document owner.
//!
//! Every call: closed-schema validation against the published registry → typed decode →
//! privacy barrier (R-18) → real core/bio/export work → canonical `Success` or `ToolError`.
//! Mutations run on a private branch (`engine::Branch`) against the caller's base revision.

use std::collections::{BTreeMap, BTreeSet};
use std::path::PathBuf;

use figsmith_core::auditor::{generate_credits, Report, Target, TargetFormat};
use figsmith_core::biosuite::{
    check_staleness, enforce_pixel_preview, pixel_sensitivity, LinkState, PrivacyPolicy,
    SourceObservation,
};
use figsmith_core::canon::round_dp;
use figsmith_core::color::CvdMode;
use figsmith_core::commands::{AlignAction, Changed, Edit};
use figsmith_core::io::{self, Loaded, PortableBundle};
use figsmith_core::motion::{
    motion_preset_registry, validate_motion, Motion, MotionAction, MotionBackdrop, MotionBeat,
    MotionCitation, MotionPreset, NodeTrack,
};
use figsmith_core::pack::Hit;
use figsmith_core::schema::{
    id, journal_registry, App, BoxMm, ConnectorKind, ConnectorNode, Corner, DataBoundPlotNode,
    DataPlotKind, DataPlotRefLine, DataPlotSeries, Dock, Endpoint, Evidence, FigSmithDocV1,
    GroupNode, IconNode, IconStyle, Id, LabwareKind, LabwareNode, LinkedPanelNode, Media,
    MicroplateNode, Mime, Modality, Paint, PaletteId, Panel, ParametricDnaNode,
    ParametricMembraneNode, ParametricProteinNode, ParentRef, PathAnchor, PathLineCap,
    PathLineJoin, Preset, RenderFormat, RenderSpec, Route, Run, ScaleBarNode, ScaleUnit,
    SceneNode, SceneTree, Segment, Selector, SelectorKind, ShapeKind, ShapeNode, Side, Source,
    Spine, StrokeMarker, TextAlign, TextNode, VectorPathNode, Well, WidthStopSpec, MM_PER_PT,
};
use figsmith_core::spatial::{node_ports, SceneGeometry};
use figsmith_core::{Failure, FailureCode};
use serde::Deserialize;
use serde_json::{json, Value};

use crate::catalog::{credit_for, has_port, Catalog};
use crate::engine::{self, hash_of, Branch, WorkspaceSources};
use crate::fonts::ShapedMetrics;
use crate::registry;
use crate::render::{self, ExportKind, Overlay, RenderInputs};
use crate::workspace::{atomic_write, CacheRead, Workspace};

/// `ToolError = {v:1, error, report, suggestions}` (+ OSI v2 closed-schema unknown-argument metadata).
#[derive(Debug, Clone)]
pub struct ToolError {
    pub failure: Failure,
    pub report: Option<Box<Report>>,
    pub suggestions: Vec<Hit>,
    pub unknown_argument: Option<String>,
    pub did_you_mean: Vec<String>,
}

impl From<Failure> for ToolError {
    fn from(failure: Failure) -> Self {
        ToolError {
            failure,
            report: None,
            suggestions: Vec::new(),
            unknown_argument: None,
            did_you_mean: Vec::new(),
        }
    }
}

impl ToolError {
    pub fn to_json(&self) -> Value {
        let mut obj = json!({
            "v": 1,
            "executed": false,
            "error": self.failure,
            "report": self.report,
            "suggestions": self.suggestions,
        });
        if let Some(key) = &self.unknown_argument {
            obj["osiCode"] = json!("UNKNOWN_ARGUMENT");
            obj["unknownArgument"] = json!(key);
            obj["didYouMean"] = json!(self.did_you_mean);
            obj["did_you_mean"] = json!(self.did_you_mean);
        }
        obj
    }
}

/// Successful tool output: canonical JSON plus an optional PNG image block.
#[derive(Debug, Clone)]
pub struct ToolOk {
    pub json: Value,
    pub image_png: Option<Vec<u8>>,
}

pub type ToolResult = Result<ToolOk, ToolError>;

/// Unknown tool names are protocol errors, not domain failures.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnknownTool;

/// Canonical JSON text (sorted keys, no insignificant whitespace).
pub fn canonical_text(v: &Value) -> String {
    serde_json::to_string(v).unwrap_or_else(|_| "{}".into())
}

fn success(doc: Option<&FigSmithDocV1>, rev: Option<u32>, data: Value) -> ToolOk {
    ToolOk {
        json: json!({
            "v": 1,
            "documentId": doc.map(|d| d.document_id.as_str()),
            "rev": rev,
            "data": data,
        }),
        image_png: None,
    }
}

fn de<T: for<'de> Deserialize<'de>>(v: &Value) -> Result<T, Failure> {
    serde_json::from_value(v.clone()).map_err(|_| Failure::invalid(""))
}

fn not_found(p: impl Into<String>) -> Failure {
    Failure::new(FailureCode::NotFound, p)
}

fn r3(v: f64) -> f64 {
    round_dp(v, 3)
}

fn r6(v: f64) -> f64 {
    round_dp(v, 6)
}

/// Maximum number of concurrently cached documents in one MCP session (`R14-m6` LRU cap).
pub const MAX_OPEN_DOCS: usize = 32;
/// Maximum metadata activity log entries retained per session (`R14-m6`).
const MAX_ACTIVITY_ENTRIES: usize = 2048;

/// Shared harness state: one granted workspace, verified catalog, privacy policy, documents.
pub struct Harness {
    pub ws: Workspace,
    pub catalog: Catalog,
    pub policy: PrivacyPolicy,
    pub session_zero_only: bool,
    pub docs: BTreeMap<Id, Branch>,
    /// Least-recently-used ordering of open documents (most recent at the back).
    pub doc_lru: Vec<Id>,
    pub current: Option<Id>,
    pub latest_report: Option<Report>,
    /// Home directory for BioSuite peer discovery.
    pub home: Option<PathBuf>,
    pub proposal_seq: u32,
    /// Metadata-only activity log (tool name + outcome code), never payloads.
    pub activity: Vec<(String, String)>,
}

impl Harness {
    pub fn new(ws: Workspace, catalog: Catalog, policy: PrivacyPolicy) -> Harness {
        Harness {
            ws,
            catalog,
            policy,
            session_zero_only: false,
            docs: BTreeMap::new(),
            doc_lru: Vec::new(),
            current: None,
            latest_report: None,
            home: crate::catalog::home_dir(),
            proposal_seq: 0,
            activity: Vec::new(),
        }
    }

    /// Record `did` as most-recently-used and evict the oldest entry past `MAX_OPEN_DOCS` (`R14-m6`).
    pub fn touch_doc(&mut self, did: &Id) {
        self.doc_lru.retain(|x| x != did);
        self.doc_lru.push(did.clone());
        while self.docs.len() > MAX_OPEN_DOCS {
            // Prefer evicting the oldest document that is not `did` and not `current`.
            let victim_idx = self
                .doc_lru
                .iter()
                .position(|k| k != did && self.current.as_ref() != Some(k))
                .or_else(|| self.doc_lru.iter().position(|k| k != did));
            if let Some(idx) = victim_idx {
                let victim = self.doc_lru.remove(idx);
                self.docs.remove(&victim);
            } else {
                break;
            }
        }
    }

    pub fn insert_doc(&mut self, did: Id, branch: Branch) {
        self.docs.insert(did.clone(), branch);
        self.touch_doc(&did);
    }

    pub fn branch(&self, doc_id: &str) -> Result<&Branch, Failure> {
        self.docs.get(doc_id).ok_or_else(|| not_found("/documentId"))
    }

    fn branch_mut(&mut self, doc_id: &str) -> Result<&mut Branch, Failure> {
        self.docs.get_mut(doc_id).ok_or_else(|| not_found("/documentId"))
    }

    /// Dispatch one tool call.
    pub fn call(&mut self, name: &str, args: &Value) -> Result<ToolResult, UnknownTool> {
        if !registry::TOOLS.iter().any(|(n, _)| *n == name) {
            return Err(UnknownTool);
        }
        let res = match registry::validate_tool_input(name, args) {
            Err(v) => Err(ToolError {
                failure: Failure::invalid(v.pointer),
                report: None,
                suggestions: Vec::new(),
                unknown_argument: v.unknown_key,
                did_you_mean: v.did_you_mean,
            }),
            Ok(()) => self.dispatch(name, args),
        };
        let code = match &res {
            Ok(_) => "ok".to_owned(),
            Err(e) => e.failure.code.as_str().to_owned(),
        };
        if self.activity.len() >= MAX_ACTIVITY_ENTRIES {
            let drain_n = MAX_ACTIVITY_ENTRIES / 2;
            self.activity.drain(0..drain_n);
        }
        self.activity.push((name.to_owned(), code));
        if let Some(d) = args.get("documentId").and_then(Value::as_str) {
            if self.docs.contains_key(d) {
                let did = id(d);
                self.current = Some(did.clone());
                self.touch_doc(&did);
            }
        }
        Ok(res)
    }

    fn dispatch(&mut self, name: &str, a: &Value) -> ToolResult {
        match name {
            "search_icons" => self.search_icons(a),
            "list_journal_presets" => Ok(success(None, None, json!({ "items": journal_registry() }))),
            "create_journal_plate" => self.create_journal_plate(a),
            "open_document" => self.open_document(a),
            "get_scene_summary" => self.get_scene_summary(a),
            "save_document" => self.save_document(a),
            "place_icon" => self.place_icon(a),
            "draw_membrane" => self.draw_membrane(a),
            "dock_receptor" => self.dock_receptor(a),
            "draw_dna" => self.draw_dna(a),
            "create_microplate" => self.create_microplate(a),
            "draw_labware" => self.draw_labware(a),
            "draw_shape" => self.draw_shape(a),
            "add_text_label" => self.add_text_label(a),
            "connect_nodes" => self.connect_nodes(a),
            "add_scale_bar" => self.add_scale_bar(a),
            "link_biosuite_panel" => self.link_biosuite_panel(a),
            "refresh_linked_panels" => self.refresh_linked_panels(a),
            "update_node" => self.update_node(a),
            "delete_nodes" => self.delete_nodes(a),
            "align_distribute" => self.align_distribute(a),
            "apply_theme" => self.apply_theme(a),
            "run_reviewer_audit" => self.run_reviewer_audit(a),
            "apply_audit_fixes" => self.apply_audit_fixes(a),
            "render_preview_png" => self.render_preview(a, None),
            "simulate_cvd_preview" => {
                let mode = match a["mode"].as_str() {
                    Some("protanopia") => CvdMode::Protanopia,
                    Some("deuteranopia") => CvdMode::Deuteranopia,
                    Some("tritanopia") => CvdMode::Tritanopia,
                    _ => CvdMode::Grayscale,
                };
                self.render_preview(a, Some(mode))
            }
            "export_figure" => self.export_figure(a),
            "generate_attribution_credit" => self.generate_attribution_credit(a),
            "list_motion_presets" => {
                Ok(success(None, None, json!({ "items": motion_preset_registry() })))
            }
            "configure_motion" => self.configure_motion(a),
            "add_motion_beat" => self.add_motion_beat(a),
            "animate_nodes" => self.animate_nodes(a),
            "clear_motion" => self.clear_motion(a),
            "validate_motion" => self.validate_motion_tool(a),
            "preflight_report" => self.preflight_report(a),
            "add_data_plot" => self.add_data_plot(a),
            "add_protein" => self.add_protein(a),
            "add_vector_path" => self.add_vector_path(a),
            _ => Err(Failure::invalid("").into()),
        }
    }

    // -----------------------------------------------------------------------------------------
    // Shared helpers
    // -----------------------------------------------------------------------------------------

    fn doc_rev(a: &Value) -> Result<(String, u32), Failure> {
        let d = a["documentId"].as_str().ok_or_else(|| Failure::invalid("/documentId"))?;
        let r = a["rev"].as_u64().ok_or_else(|| Failure::invalid("/rev"))? as u32;
        Ok((d.to_owned(), r))
    }

    fn changed(&self, doc_id: &str, ch: Changed) -> ToolResult {
        let b = self.branch(doc_id)?;
        Ok(success(Some(&b.doc), Some(b.rev), json!({ "ids": ch.ids })))
    }

    /// Link state for one binding (tier-3 offline semantics over the granted workspace).
    pub fn link_state(&self, doc: &FigSmithDocV1, source: &Source) -> LinkState {
        let sources = WorkspaceSources { ws: &self.ws, doc };
        use figsmith_core::auditor::SourceResolver;
        let obs = sources.source(&source.selector);
        let media = source
            .current()
            .map(|e| sources.media(&e.media.sha256))
            .unwrap_or(figsmith_core::biosuite::MediaObservation::Missing);
        check_staleness(source, &obs, media).link_state()
    }

    /// §7 Summary.
    pub fn summary(&self, doc_id: &str) -> Result<Value, Failure> {
        let b = self.branch(doc_id)?;
        let doc = &b.doc;
        let tree = SceneTree::build(doc)?;
        let geom = SceneGeometry::build(doc, &tree, &ShapedMetrics);
        let mut nodes = Vec::new();
        for nid in &tree.order {
            let n = &doc.nodes[nid];
            let bounds = geom.bounds.get(nid).copied().unwrap_or(BoxMm { x: 0.0, y: 0.0, w: 0.0, h: 0.0 });
            let link = match n {
                SceneNode::LinkedPanel(p) => doc.provenance.get(&p.source_id).map(|s| self.link_state(doc, s)),
                SceneNode::Microplate(m) => m
                    .source_id
                    .as_ref()
                    .and_then(|s| doc.provenance.get(s))
                    .map(|s| self.link_state(doc, s)),
                _ => None,
            };
            nodes.push(json!({
                "id": nid,
                "type": n.type_name(),
                "bounds": {"x": r3(bounds.x), "y": r3(bounds.y), "w": r3(bounds.w), "h": r3(bounds.h)},
                "link": link,
            }));
        }
        let redacted = self.policy.metrics_only || self.policy.airgapped;
        let layers: Vec<Value> = doc
            .layers
            .iter()
            .enumerate()
            .map(|(i, l)| {
                json!({
                    "id": l.id,
                    "name": if redacted { format!("layer-{}", i + 1) } else { l.name.clone() },
                    "visible": l.visible,
                    "locked": l.locked,
                })
            })
            .collect();
        let motion_summary = doc.motion.as_ref().map(|m| {
            json!({
                "preset": m.preset,
                "durationS": m.duration_s,
                "frameCount": m.frame_count(),
                "seamlessLoop": m.seamless_loop,
                "backdrop": m.backdrop,
                "beatCount": m.beats.len(),
                "trackCount": m.tracks.len(),
                "hasCitation": m.citation.is_some(),
            })
        });
        Ok(json!({
            "artboard": doc.artboard,
            "preset": doc.journal_preset,
            "privacy": self.policy.label(),
            "zeroOnly": self.session_zero_only,
            "layers": layers,
            "nodes": nodes,
            "motion": motion_summary,
        }))
    }

    fn base_node_fields(node_id: &str) -> (Id, String) {
        (id(node_id), node_id.to_owned())
    }

    /// Insert a new root (or, for connectors/bars, into the common parent's children).
    #[allow(clippy::too_many_arguments)]
    fn insert(
        &mut self,
        doc_id: &str,
        rev: u32,
        layer_id: &str,
        node: SceneNode,
        source: Option<Source>,
        credits: Vec<figsmith_core::schema::Credit>,
        parent: Option<Id>,
    ) -> ToolResult {
        let lid = id(layer_id);
        {
            let b = self.branch(doc_id)?;
            b.check_rev(rev)?;
            if b.doc.nodes.contains_key(node.id().as_str()) {
                return Err(Failure::invalid("/nodeId").into());
            }
            if !b.doc.layers.iter().any(|l| l.id == lid) {
                return Err(not_found("/layerId").into());
            }
        }
        let b = self.branch_mut(doc_id)?;
        let ch = if credits.is_empty() {
            b.commit(rev, &[], |s| s.insert_node(0, &lid, parent.as_ref(), node, source))?
        } else {
            b.commit_insert(rev, &lid, parent.as_ref(), node, source, &credits)?
        };
        self.changed(doc_id, ch)
    }

    fn icon_credit(&self, icon_id: &str) -> Result<figsmith_core::schema::Credit, ToolError> {
        let Some(ic) = self.catalog.get(icon_id) else {
            let suggestions = self.catalog.search(icon_id, self.session_zero_only, 5);
            return Err(ToolError {
                failure: not_found("/iconId"),
                report: None,
                suggestions,
                unknown_argument: None,
                did_you_mean: Vec::new(),
            });
        };
        if self.session_zero_only && !ic.zero_attribution() {
            return Err(Failure::new(FailureCode::Forbidden, "/iconId").into());
        }
        Ok(credit_for(ic))
    }

    // -----------------------------------------------------------------------------------------
    // 1–6 discovery and documents
    // -----------------------------------------------------------------------------------------

    fn search_icons(&mut self, a: &Value) -> ToolResult {
        let q = a["query"].as_str().ok_or_else(|| Failure::invalid("/query"))?;
        let zero = a["zeroOnly"].as_bool().ok_or_else(|| Failure::invalid("/zeroOnly"))?
            || self.session_zero_only;
        let limit = a["limit"].as_u64().ok_or_else(|| Failure::invalid("/limit"))? as usize;
        if self.catalog.is_empty() {
            return Err(Failure::new(FailureCode::Unavailable, "").into());
        }
        let items = self.catalog.search(q, zero, limit);
        Ok(success(None, None, json!({ "items": items })))
    }

    /// Plate grid boundaries (harness §A): each boundary rounded independently to 0.001 mm.
    pub fn grid(total: f64, margin: f64, gap: f64, n: u32) -> Result<Vec<(f64, f64)>, Failure> {
        let cell = (total - 2.0 * margin - (n as f64 - 1.0) * gap) / n as f64;
        if cell <= 0.0 {
            return Err(Failure::invalid("/marginMm"));
        }
        let out: Vec<(f64, f64)> = (0..n)
            .map(|j| {
                let left = margin + j as f64 * (cell + gap);
                (r3(left), r3(left + cell))
            })
            .collect();
        if out.iter().any(|(l, r)| r - l <= 0.0) {
            return Err(Failure::invalid("/marginMm"));
        }
        Ok(out)
    }

    /// Build a plate document (shared by `create_journal_plate` and the plate macro).
    #[allow(clippy::too_many_arguments)]
    pub fn plate_doc(
        doc_id: &str,
        title: &str,
        preset: Preset,
        height: f64,
        rows: u32,
        cols: u32,
        margin: f64,
        gap: f64,
        badge_pt: Option<f64>,
    ) -> Result<(FigSmithDocV1, Vec<Id>), Failure> {
        let spec = preset.spec();
        if height > spec.max_height_mm + 1e-9 {
            return Err(Failure::invalid("/heightMm"));
        }
        if preset.fixed_height() && (height - spec.max_height_mm).abs() > 1e-9 {
            return Err(Failure::invalid("/heightMm"));
        }
        let mut doc = FigSmithDocV1::new_empty(id(doc_id), title, preset, r3(height));
        let xs = Self::grid(spec.width_mm, margin, gap, cols)?;
        let ys = Self::grid(height, margin, gap, rows).map_err(|_| Failure::invalid("/heightMm"))?;
        let mut ids = Vec::new();
        let mut k = 0usize;
        for (y0, y1) in &ys {
            for (x0, x1) in &xs {
                k += 1;
                let gid = id(&format!("panel-{k}"));
                let label_pt = badge_pt.unwrap_or(spec.label_pt);
                doc.nodes.insert(
                    gid.clone(),
                    SceneNode::Group(GroupNode {
                        id: gid.clone(),
                        name: gid.as_str().to_owned(),
                        visible: true,
                        locked: false,
                        opacity: 1.0,
                        credit_ids: vec![],
                        origin_mm: [*x0, *y0],
                        rotation_deg: 0.0,
                        scale: 1.0,
                        flip_x: false,
                        flip_y: false,
                        shadow: false,
                        children: vec![],
                        panel: Some(Panel {
                            frame: BoxMm { x: 0.0, y: 0.0, w: r3(x1 - x0), h: r3(y1 - y0) },
                            letter: figsmith_core::schema::panel_letter(k - 1, spec.label_case),
                            label_pt,
                            offset_mm: [1.5, 4.0],
                        }),
                        blend_mode: None,
                        scale_x: None,
                        scale_y: None,
                        skew_x_deg: None,
                        skew_y_deg: None,
                        clip_child_id: None,
                        symbol_ref: None,
                        repeat: None,
                        boolean_op: None,
                        visual_role: None,
                        editorial_shader: None,
                    }),
                );
                doc.layers[0].roots.push(gid.clone());
                ids.push(gid);
            }
        }
        figsmith_core::schema::validate(&doc)?;
        Ok((doc, ids))
    }

    fn create_journal_plate(&mut self, a: &Value) -> ToolResult {
        let doc_id = a["documentId"].as_str().unwrap_or_default();
        if self.docs.contains_key(doc_id) {
            return Err(Failure::invalid("/documentId").into());
        }
        let preset: Preset = de(&a["preset"])?;
        let (doc, _) = Self::plate_doc(
            doc_id,
            a["title"].as_str().ok_or_else(|| Failure::invalid("/title"))?,
            preset,
            a["heightMm"].as_f64().ok_or_else(|| Failure::invalid("/heightMm"))?,
            a["rows"].as_u64().ok_or_else(|| Failure::invalid("/rows"))? as u32,
            a["cols"].as_u64().ok_or_else(|| Failure::invalid("/cols"))? as u32,
            a["marginMm"].as_f64().ok_or_else(|| Failure::invalid("/marginMm"))?,
            a["gapMm"].as_f64().ok_or_else(|| Failure::invalid("/gapMm"))?,
            None,
        )?;
        self.insert_doc(id(doc_id), Branch::open(doc)?);
        let s = self.summary(doc_id)?;
        let b = self.branch(doc_id)?;
        Ok(success(Some(&b.doc), Some(b.rev), s))
    }

    /// Open a document file (used by `open_document` and the CLI).
    pub fn open_file(&mut self, file: &str) -> Result<Id, Failure> {
        if let Some((k, _)) = self.docs.iter().find(|(_, b)| b.file.as_deref() == Some(file)) {
            let found = k.clone();
            self.touch_doc(&found);
            return Ok(found);
        }
        // Single-handle container magic-byte sniff + bounded read (zero TOCTOU, `#53 #10`).
        let bytes = self.ws.read_sniffed(file, "/file", 4, |prefix| {
            Ok(match io::sniff(prefix)? {
                io::FileKind::Plain => io::MAX_SCENE_OR_MEDIA_BYTES,
                io::FileKind::Portable => io::MAX_TOTAL_BYTES,
            })
        })?;
        let loaded = io::load_any(&bytes)?;
        let portable = matches!(loaded, Loaded::Portable(_));
        if let Loaded::Portable(p) = &loaded {
            for blob in p.assets.values() {
                self.ws.cache_put(blob)?;
            }
        }
        let doc = loaded.document().clone();
        let did = doc.document_id.clone();
        if self.docs.contains_key(&did) {
            return Err(Failure::invalid("/file"));
        }
        let mut b = Branch::open(doc)?;
        b.file = Some(file.to_owned());
        b.portable = portable;
        self.insert_doc(did.clone(), b);
        Ok(did)
    }

    fn open_document(&mut self, a: &Value) -> ToolResult {
        let did = self.open_file(a["file"].as_str().unwrap_or_default())?;
        let s = self.summary(did.as_str())?;
        let b = self.branch(did.as_str())?;
        Ok(success(Some(&b.doc), Some(b.rev), s))
    }

    fn get_scene_summary(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let s = self.summary(&d)?;
        let b = self.branch(&d)?;
        Ok(success(Some(&b.doc), Some(b.rev), s))
    }

    fn deny_sensitive_output(&self, doc: &FigSmithDocV1) -> Result<(), Failure> {
        if (self.policy.metrics_only || self.policy.airgapped) && !pixel_sensitivity(doc).is_empty()
        {
            return Err(Failure::new(FailureCode::Forbidden, ""));
        }
        Ok(())
    }

    /// Serialize a portable bundle with icons, assets and previews.
    pub fn portable_bytes(&self, doc: &FigSmithDocV1) -> Result<Vec<u8>, Failure> {
        let (icon_digests, asset_digests) = io::required_digests(doc);
        let mut icons = BTreeMap::new();
        for c in doc.attribution.values() {
            if let Some(ic) = self.catalog.get(c.id.as_str()) {
                let h = hash_of(&ic.svg);
                icons.insert(h, ic.svg.clone());
            }
        }
        if icon_digests.iter().any(|h| !icons.contains_key(h)) {
            // The verified pack carries the normalized rendition only; every recorded digest
            // must be present or the bundle cannot reopen offline.
            for c in doc.attribution.values() {
                if let Some(ic) = self.catalog.get(c.id.as_str()) {
                    for h in [&c.sha256_norm, &c.sha256_verbatim, &c.sha256_raw] {
                        if h.as_str() == hash_of(&ic.svg).as_str() {
                            icons.insert(h.clone(), ic.svg.clone());
                        }
                    }
                }
            }
        }
        let missing: Vec<_> = icon_digests.iter().filter(|h| !icons.contains_key(*h)).collect();
        if !missing.is_empty() {
            return Err(Failure::new(FailureCode::Unavailable, "/attribution"));
        }
        let mut assets = BTreeMap::new();
        for h in asset_digests {
            match self.ws.media_get(doc, &h) {
                CacheRead::Ok(b) => {
                    assets.insert(h, b);
                }
                CacheRead::Missing => return Err(Failure::new(FailureCode::Unavailable, "/provenance")),
                CacheRead::Mismatch => return Err(Failure::new(FailureCode::HashMismatch, "/provenance")),
            }
        }
        let low = render::lower(doc, &self.render_inputs(Overlay::None, None))?;
        let (thumb, _) = render::preview_png(doc, &low.svg, 512, None)?;
        let pdf = render::encode(doc, &low.svg, ExportKind::Pdf, None, false)?;
        io::write_portable(&PortableBundle {
            document: doc.clone(),
            icons,
            assets,
            thumbnail_png: thumb,
            preview_pdf: pdf.bytes,
        })
    }

    fn render_inputs<'a>(&'a self, overlay: Overlay, report: Option<&'a Report>) -> RenderInputs<'a> {
        RenderInputs {
            catalog: Some(&self.catalog),
            workspace: Some(&self.ws),
            overlay,
            report,
        }
    }

    fn save_document(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let file = a["file"].as_str().unwrap_or_default().to_owned();
        let portable = a["portable"].as_bool().unwrap_or(false);
        let b = self.branch(&d)?;
        b.check_rev(rev)?;
        let ok_ext = if portable { file.ends_with(".figsmithz") } else { file.ends_with(".figsmith") };
        if !ok_ext {
            return Err(Failure::invalid("/file").into());
        }
        self.deny_sensitive_output(&b.doc)?;
        let path = self.ws.resolve(&file, "/file")?;
        if path.exists() && b.file.as_deref() != Some(file.as_str()) {
            return Err(Failure::new(FailureCode::Forbidden, "/file").into());
        }
        let bytes = if portable { self.portable_bytes(&b.doc)? } else { io::encode_plain(&b.doc)? };
        atomic_write(&path, &bytes).map_err(|_| Failure::new(FailureCode::Io, "/file"))?;
        let receipt = json!({"sha256": hash_of(&bytes), "bytes": bytes.len()});
        let b = self.branch_mut(&d)?;
        b.file = Some(file);
        let b = self.branch(&d)?;
        Ok(success(Some(&b.doc), Some(b.rev), receipt))
    }

    // -----------------------------------------------------------------------------------------
    // 7–17 placement
    // -----------------------------------------------------------------------------------------

    fn place_icon(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let icon_id = a["iconId"].as_str().unwrap_or_default();
        let credit = self.icon_credit(icon_id)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let node = SceneNode::Icon(IconNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![credit.id.clone()],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            icon_id: credit.id.clone(),
            width_mm: a["widthMm"].as_f64().unwrap_or(10.0),
            style: de::<IconStyle>(&a["style"])?,
            overrides: BTreeMap::new(),
            tint_hex: None,
            tint_amount: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![credit], None)
    }

    fn spine_of(a: &Value) -> Result<Spine, Failure> {
        de(&a["spine"]).map_err(|_| Failure::invalid("/spine"))
    }

    fn draw_membrane(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let node = SceneNode::Membrane(ParametricMembraneNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            spine: Self::spine_of(a)?,
            thickness_mm: a["thicknessMm"].as_f64().unwrap_or_default(),
            head_radius_mm: a["headRadiusMm"].as_f64().unwrap_or_default(),
            spacing_mm: a["spacingMm"].as_f64().unwrap_or_default(),
            head: de(&a["head"])?,
            tail: de(&a["tail"])?,
            docks: vec![],
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![], None)
    }

    /// Pose that aligns an icon's `membrane_mid` to arc length `t·L` and its extracellular
    /// direction to the chosen membrane normal (left = [−dy,dx]); in the membrane's parent frame.
    pub fn dock_pose(
        doc: &FigSmithDocV1,
        membrane: &ParametricMembraneNode,
        icon: &IconNode,
        t: f64,
        side: Side,
    ) -> Result<([f64; 2], f64), Failure> {
        let credit = doc.attribution.get(&icon.icon_id).ok_or_else(|| Failure::invalid("/iconId"))?;
        let port = |n: &str| credit.ports.iter().find(|p| p.name.as_str() == n).map(|p| [p.x, p.y]);
        let mid = port("membrane_mid").ok_or_else(|| Failure::invalid("/iconId"))?;
        let k = icon.width_mm / credit.view_box[0];
        let ky = figsmith_core::spatial::icon_height(doc, &icon.icon_id, icon.width_mm) / credit.view_box[1];
        let mid_local = [mid[0] * k, mid[1] * ky];
        // Extracellular direction in icon-local coordinates (default: up).
        let ext_dir = match port("extracellular") {
            Some(e) => {
                let v = [e[0] * k - mid_local[0], e[1] * ky - mid_local[1]];
                // Use the dominant vertical component of the extracellular port offset.
                if v[1].abs() > 1e-9 { [0.0, v[1].signum()] } else { [0.0, -1.0] }
            }
            None => [0.0, -1.0],
        };
        let (p, tangent) = spine_frame(&membrane.spine, t);
        let normal_left = [-tangent[1], tangent[0]];
        let n = match side {
            Side::Left => normal_left,
            Side::Right => [-normal_left[0], -normal_left[1]],
        };
        // Rotation θ maps ext_dir onto n (clockwise degrees, y down).
        let a0 = ext_dir[1].atan2(ext_dir[0]);
        let a1 = n[1].atan2(n[0]);
        let wrap_r3_deg = |mut x: f64| -> f64 {
            while x >= 180.0 {
                x -= 360.0;
            }
            while x < -180.0 {
                x += 360.0;
            }
            let mut rounded = r3(x);
            if rounded >= 180.0 {
                rounded -= 360.0;
            }
            if rounded == 0.0 {
                rounded = 0.0;
            }
            rounded
        };
        let deg = wrap_r3_deg((a1 - a0).to_degrees());
        let (s, c) = deg.to_radians().sin_cos();
        // Membrane local → parent via membrane pose.
        let ms = membrane.scale;
        let (msn, mcs) = membrane.rotation_deg.to_radians().sin_cos();
        let pm = [
            membrane.origin_mm[0] + ms * (mcs * p[0] - msn * p[1]),
            membrane.origin_mm[1] + ms * (msn * p[0] + mcs * p[1]),
        ];
        let sc = icon.scale;
        let rot_mid = [sc * (c * mid_local[0] - s * mid_local[1]), sc * (s * mid_local[0] + c * mid_local[1])];
        let total = wrap_r3_deg(deg + membrane.rotation_deg);
        if (membrane.rotation_deg).abs() > 0.0 {
            let (s2, c2) = total.to_radians().sin_cos();
            let rm = [sc * (c2 * mid_local[0] - s2 * mid_local[1]), sc * (s2 * mid_local[0] + c2 * mid_local[1])];
            return Ok(([r3(pm[0] - rm[0]), r3(pm[1] - rm[1])], total));
        }
        Ok(([r3(pm[0] - rot_mid[0]), r3(pm[1] - rot_mid[1])], deg))
    }

    fn dock_receptor(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let mem_id = a["membraneId"].as_str().unwrap_or_default();
        let icon_id = a["iconId"].as_str().unwrap_or_default();
        let t = r6(a["t"].as_f64().unwrap_or_default());
        let gap = r3(a["gapMm"].as_f64().unwrap_or_default());
        let side: Side = de(&a["side"])?;
        let b = self.branch(&d)?;
        b.check_rev(rev)?;
        let doc = b.doc.clone();
        let Some(SceneNode::Membrane(m)) = doc.nodes.get(mem_id).cloned() else {
            return Err(not_found("/membraneId").into());
        };
        let Some(SceneNode::Icon(ic)) = doc.nodes.get(icon_id).cloned() else {
            return Err(not_found("/iconId").into());
        };
        let has_mid = doc
            .attribution
            .get(&ic.icon_id)
            .is_some_and(|c| c.ports.iter().any(|p| p.name.as_str() == "membrane_mid"));
        if !has_mid {
            return Err(Failure::invalid("/iconId").into());
        }
        if doc.nodes.values().any(|n| matches!(n, SceneNode::Membrane(x) if x.docks.iter().any(|k| k.icon_id.as_str() == icon_id))) {
            return Err(Failure::invalid("/iconId").into());
        }
        let (origin, deg) = Self::dock_pose(&doc, &m, &ic, t, side)?;
        let mut m2 = m.clone();
        m2.docks.push(Dock { icon_id: ic.id.clone(), t, gap_mm: gap, side });
        m2.docks.sort_by(|x, y| x.t.total_cmp(&y.t).then_with(|| x.icon_id.as_str().as_bytes().cmp(y.icon_id.as_str().as_bytes())));
        let mut ic2 = ic.clone();
        ic2.origin_mm = origin;
        ic2.rotation_deg = deg;
        let edits = vec![Edit::Put { node: SceneNode::Membrane(m2) }, Edit::Put { node: SceneNode::Icon(ic2) }];
        let b = self.branch_mut(&d)?;
        let ch = b.commit(rev, &[], |s| s.apply(0, &edits))?;
        self.changed(&d, ch)
    }

    fn draw_dna(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let strands: [Paint; 2] = de(&a["strands"])?;
        let node = SceneNode::Dna(ParametricDnaNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            spine: Self::spine_of(a)?,
            pitch_mm: a["pitchMm"].as_f64().unwrap_or_default(),
            amplitude_mm: a["amplitudeMm"].as_f64().unwrap_or_default(),
            phase_deg: 130.0,
            bp_per_turn: 10.5,
            rungs: a["rungs"].as_bool().unwrap_or(true),
            strands,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![], None)
    }

    fn render_spec(&self, doc: &FigSmithDocV1, w: f64, h: f64, dpi: u32, format: RenderFormat) -> RenderSpec {
        RenderSpec { preset: doc.journal_preset, width_mm: r3(w), height_mm: r3(h), dpi, format }
    }

    /// Resolve a binding into verified evidence + bytes: local/Vault PNG & sanitized SVG
    /// (`P0-FS-5`, `P0-FS-2`), or tier-1 authenticated BioSuite capability pull.
    fn fetch_rendition(&self, selector: &Selector, render: &RenderSpec, request_id: &str) -> Result<crate::biosuite_client::Verified, Failure> {
        let is_local_or_vault = selector.app == App::Local || selector.file.starts_with("vault://");
        if is_local_or_vault {
            if !figsmith_core::schema::selector_kind_allowed(&selector.app, selector.kind) {
                return Err(Failure::invalid("/selector/kind"));
            }
            match render.format {
                RenderFormat::Png => {
                    let bytes = self.ws.read(&selector.file, "/selector/file", io::MAX_SCENE_OR_MEDIA_BYTES)?;
                    let (w, h) = io::png_dimensions(&bytes).ok_or_else(|| Failure::invalid("/selector/file"))?;
                    if w as u64 * h as u64 > io::MAX_IMAGE_PIXELS {
                        return Err(Failure::new(FailureCode::Limit, "/selector/file"));
                    }
                    let sha = hash_of(&bytes);
                    return Ok(crate::biosuite_client::Verified {
                        raw_sha256: sha.as_str().to_owned(),
                        clean_sha256: sha.as_str().to_owned(),
                        evidence: Evidence {
                            source_sha256: sha.clone(),
                            raw_input_sha256s: vec![],
                            repro_script_sha256: None,
                            app_version: format!("figsmith-cli {}", crate::CLI_VERSION),
                            modality: Modality::Other,
                            audit: None,
                            media: Media {
                                mime: Mime::Png,
                                sha256: sha,
                                bytes: bytes.len() as u64,
                                native_px: Some([w, h]),
                                um_per_px: None,
                                embedded_bar_verified: false,
                            },
                        },
                        bytes,
                    });
                }
                RenderFormat::Svg => {
                    let raw_bytes = self.ws.read(&selector.file, "/selector/file", io::MAX_SVG_BYTES)?;
                    let raw_sha = hash_of(&raw_bytes);
                    let text = std::str::from_utf8(&raw_bytes)
                        .map_err(|_| Failure::invalid("/selector/file"))?;
                    let cfg = figsmith_core::figsmith_svg::firewall::FirewallConfig {
                        allow_embedded_raster: true,
                        ..Default::default()
                    };
                    let prepass = figsmith_core::figsmith_svg::firewall::sanitize_and_validate(text, &cfg)
                        .map_err(|_| Failure::new(FailureCode::Forbidden, "/selector/file"))?;
                    let clean_bytes = prepass.clean_xml.into_bytes();
                    let clean_sha = hash_of(&clean_bytes);
                    return Ok(crate::biosuite_client::Verified {
                        raw_sha256: raw_sha.as_str().to_owned(),
                        clean_sha256: clean_sha.as_str().to_owned(),
                        evidence: Evidence {
                            source_sha256: raw_sha,
                            raw_input_sha256s: vec![],
                            repro_script_sha256: None,
                            app_version: format!("figsmith-cli {}", crate::CLI_VERSION),
                            modality: Modality::Plot,
                            audit: None,
                            media: Media {
                                mime: Mime::Svg,
                                sha256: clean_sha,
                                bytes: clean_bytes.len() as u64,
                                native_px: None,
                                um_per_px: None,
                                embedded_bar_verified: false,
                            },
                        },
                        bytes: clean_bytes,
                    });
                }
                RenderFormat::Plate => {
                    return Err(Failure::invalid("/selector/kind"));
                }
            }
        }
        if !figsmith_core::schema::selector_kind_allowed(&selector.app, selector.kind) {
            return Err(Failure::invalid("/selector/kind"));
        }
        let home = self.home.clone().ok_or_else(|| Failure::new(FailureCode::Unavailable, ""))?;
        figsmith_core::biosuite::enforce_egress(self.policy, "http://127.0.0.1:1/")?;
        crate::biosuite_client::pull(&home, selector, render, request_id)
    }

    /// Same tiers as `link_biosuite_panel`, for the plate macro's linked slots.
    pub fn fetch_for_macro(&self, selector: &Selector, render: &RenderSpec, request_id: &str) -> Result<crate::biosuite_client::Verified, Failure> {
        self.fetch_rendition(selector, render, request_id)
    }

    fn create_microplate(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let format = a["format"].as_u64().ok_or_else(|| Failure::invalid("/format"))? as u32;
        let width = a["widthMm"].as_f64().ok_or_else(|| Failure::invalid("/widthMm"))?;
        let wells: Vec<Well> = de(&a["wells"])?;
        let binding: Option<Selector> = de(&a["binding"])?;
        let doc = self.branch(&d)?.doc.clone();
        let (wells, source) = match binding {
            None => {
                if wells.len() as u32 != format {
                    return Err(Failure::invalid("/wells").into());
                }
                (wells, None)
            }
            Some(sel) => {
                if !wells.is_empty() || sel.app != App::Sigcurve || sel.kind != SelectorKind::Plate {
                    return Err(Failure::invalid("/binding").into());
                }
                let spec = self.render_spec(&doc, width, width / figsmith_core::schema::PLATE_ASPECT, 300, RenderFormat::Plate);
                let v = self.fetch_rendition(&sel, &spec, nid.as_str())?;
                let plate: Value = serde_json::from_slice(&v.bytes).map_err(|_| Failure::invalid("/binding"))?;
                if plate["format"].as_u64() != Some(format as u64) {
                    return Err(Failure::invalid("/format").into());
                }
                let wells: Vec<Well> = de(&plate["wells"])?;
                self.ws.cache_put(&v.bytes)?;
                (wells, Some(Source { selector: sel, render: spec, history: vec![v.evidence] }))
            }
        };
        let node = SceneNode::Microplate(MicroplateNode {
            id: nid.clone(),
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            format,
            width_mm: width,
            wells,
            source_id: source.as_ref().map(|_| nid.clone()),
            color_encoding: None,
            color_ramp: None,
            show_colorbar: None,
            units: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, source, vec![], None)
    }

    fn draw_labware(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let node = SceneNode::Labware(LabwareNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            kind: de::<LabwareKind>(&a["kind"])?,
            width_mm: a["widthMm"].as_f64().unwrap_or_default(),
            height_mm: a["heightMm"].as_f64().unwrap_or_default(),
            fraction: a["fraction"].as_f64().unwrap_or_default(),
            liquid: de(&a["liquid"])?,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![], None)
    }

    fn draw_shape(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let node = SceneNode::Shape(ShapeNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: a.get("shadow").and_then(Value::as_bool).unwrap_or(false),
            kind: de::<ShapeKind>(&a["kind"])?,
            width_mm: a["widthMm"].as_f64().unwrap_or_default(),
            height_mm: a["heightMm"].as_f64().unwrap_or_default(),
            radius_mm: a["radiusMm"].as_f64().unwrap_or_default(),
            fill: de(&a["fill"])?,
            stroke: de(&a["stroke"])?,
            stroke_pt: a["strokePt"].as_f64().unwrap_or_default(),
            stroke_dash: a
                .get("strokeDash")
                .filter(|v| !v.is_null())
                .map(de)
                .transpose()?,
            corner_radius_mm: a.get("cornerRadiusMm").and_then(Value::as_f64),
            dash: a
                .get("dash")
                .filter(|v| !v.is_null())
                .map(de)
                .transpose()?,
            sides: a
                .get("sides")
                .and_then(Value::as_u64)
                .and_then(|v| u32::try_from(v).ok()),
            inner_radius_ratio: a.get("innerRadiusRatio").and_then(Value::as_f64),
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
            visual_role: None,
            editorial_shader: a
                .get("editorialShader")
                .and_then(Value::as_str)
                .map(str::to_owned),
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![], None)
    }

    fn add_text_label(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let node = SceneNode::Text(TextNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            runs: de::<Vec<Run>>(&a["runs"])?,
            font_pt: a["fontPt"].as_f64().unwrap_or_default(),
            align: de::<TextAlign>(&a["align"])?,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            font_family: a.get("fontFamily").and_then(Value::as_str).map(str::to_owned),
            box_width_mm: a.get("boxWidthMm").and_then(Value::as_f64),
            line_height: None,
            letter_spacing_em: None,
            path_id: None,
            path_offset: None,
            halo_hex: a
                .get("haloHex")
                .and_then(Value::as_str)
                .map(|s| figsmith_core::schema::HexColor::new(s.to_ascii_uppercase()))
                .transpose()
                .map_err(|_| Failure::invalid("/haloHex"))?,
            halo_pt: a.get("haloPt").and_then(Value::as_f64),
            outlined: None,
            bio_typeset: a.get("bioTypeset").and_then(Value::as_bool),
            species_mode: a.get("speciesMode").and_then(Value::as_str).map(str::to_owned),
            visual_role: None,
            editorial_shader: None,
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![], None)
    }

    /// Common parent group of two siblings (None when both are layer roots).
    fn common_parent(doc: &FigSmithDocV1, a: &Id, b: &Id) -> Result<Option<Id>, Failure> {
        let tree = SceneTree::build(doc)?;
        let pa = tree.parent.get(a).ok_or_else(|| not_found("/from/nodeId"))?;
        let pb = tree.parent.get(b).ok_or_else(|| not_found("/to/nodeId"))?;
        if pa.scope() != pb.scope() {
            return Err(Failure::invalid("/to/nodeId"));
        }
        Ok(match pa {
            ParentRef::Group(g) => Some(g.clone()),
            ParentRef::Layer(_) => None,
        })
    }

    fn connect_nodes(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let from: Endpoint = de(&a["from"])?;
        let to: Endpoint = de(&a["to"])?;
        if from.node_id == to.node_id {
            return Err(Failure::invalid("/to/nodeId").into());
        }
        let doc = self.branch(&d)?.doc.clone();
        for (e, p) in [(&from, "/from"), (&to, "/to")] {
            let n = doc.nodes.get(&e.node_id).ok_or_else(|| not_found(format!("{p}/nodeId")))?;
            if n.is_derived() {
                return Err(Failure::invalid(format!("{p}/nodeId")).into());
            }
            if !figsmith_core::schema::node_has_port(&doc, n, e.port.as_str()) {
                return Err(Failure::invalid(format!("{p}/port")).into());
            }
        }
        let parent = Self::common_parent(&doc, &from.node_id, &to.node_id)?;
        let node = SceneNode::Connector(ConnectorNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            from,
            to,
            kind: de::<ConnectorKind>(&a["kind"])?,
            route: de::<Route>(&a["route"])?,
            stroke: de(&a["stroke"])?,
            stroke_pt: a["strokePt"].as_f64().unwrap_or(0.5),
            bend_mm: a.get("bendMm").and_then(Value::as_f64),
            badge: a.get("badge").and_then(Value::as_str).map(str::to_owned),
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![], parent)
    }

    fn add_scale_bar(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let panel_id = id(a["panelId"].as_str().unwrap_or_default());
        let doc = self.branch(&d)?.doc.clone();
        let Some(SceneNode::LinkedPanel(p)) = doc.nodes.get(&panel_id) else {
            return Err(not_found("/panelId").into());
        };
        let media = doc
            .provenance
            .get(&p.source_id)
            .and_then(|s| s.current())
            .map(|e| e.media.clone())
            .ok_or_else(|| Failure::invalid("/panelId"))?;
        if !matches!(media.mime, Mime::Png | Mime::Svg)
            || media.um_per_px.is_none()
            || media.native_px.is_none()
        {
            return Err(Failure::invalid("/panelId").into());
        }
        if media.embedded_bar_verified {
            return Err(Failure::invalid("/panelId").into());
        }
        let inset: [f64; 2] = de(&a["insetMm"])?;
        if inset[0] < 0.0 || inset[1] < 0.0 {
            return Err(Failure::invalid("/insetMm").into());
        }
        let bar = ScaleBarNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            panel_id: panel_id.clone(),
            length_um: a["lengthUm"].as_f64().unwrap_or_default(),
            unit: de::<ScaleUnit>(&a["unit"])?,
            corner: de::<Corner>(&a["corner"])?,
            inset_mm: inset,
            ink: de(&a["ink"])?,
            stroke_pt: a["strokePt"].as_f64().unwrap_or(0.5),
            font_pt: a["fontPt"].as_f64().unwrap_or(7.0),
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        };
        // Room check: the bar box must fit inside the panel.
        let mut probe = doc.clone();
        probe.nodes.insert(bar.id.clone(), SceneNode::ScaleBar(bar.clone()));
        let bx = figsmith_core::spatial::scale_bar_local_box(&probe, &bar).ok_or_else(|| Failure::invalid("/panelId"))?;
        if bx.x < 0.0 || bx.y < 0.0 || bx.max_x() > p.width_mm + 1e-9 || bx.max_y() > p.height_mm + 1e-9 {
            return Err(Failure::new(FailureCode::Limit, "/lengthUm").into());
        }
        let tree = SceneTree::build(&doc)?;
        let parent = match tree.parent.get(&panel_id) {
            Some(ParentRef::Group(g)) => Some(g.clone()),
            _ => None,
        };
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), SceneNode::ScaleBar(bar), None, vec![], parent)
    }

    fn link_biosuite_panel(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let selector: Selector = de(&a["selector"])?;
        let format = match a["format"].as_str() {
            Some("png") => RenderFormat::Png,
            _ => RenderFormat::Svg,
        };
        let (w, h) = (a["widthMm"].as_f64().unwrap_or_default(), a["heightMm"].as_f64().unwrap_or_default());
        let doc = self.branch(&d)?.doc.clone();
        self.branch(&d)?.check_rev(rev)?;
        if self.policy.airgapped && selector.app != App::Local {
            figsmith_core::biosuite::enforce_egress(self.policy, "http://127.0.0.1:47841/")?;
        }
        let dpi = a["dpi"].as_u64().ok_or_else(|| Failure::invalid("/dpi"))? as u32;
        let spec = self.render_spec(&doc, w, h, dpi, format);
        let v = self.fetch_rendition(&selector, &spec, nid.as_str())?;
        let want = if format == RenderFormat::Png { Mime::Png } else { Mime::Svg };
        if v.evidence.media.mime != want {
            return Err(Failure::invalid("/format").into());
        }
        self.ws.cache_put(&v.bytes)?;
        let source = Source { selector, render: spec, history: vec![v.evidence] };
        let node = SceneNode::LinkedPanel(LinkedPanelNode {
            id: nid.clone(),
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            source_id: nid,
            width_mm: w,
            height_mm: h,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            crop_rect: None,
            clip_shape: None,
            clip_radius_mm: None,
            zoom_source: None,
            visual_role: None,
            editorial_shader: None,
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, Some(source), vec![], None)
    }

    fn refresh_linked_panels(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let b = self.branch(&d)?;
        b.check_rev(rev)?;
        let doc = b.doc.clone();
        let wanted: Option<BTreeSet<String>> = a["nodeIds"].as_array().map(|v| v.iter().filter_map(|x| x.as_str().map(str::to_owned)).collect());
        let mut bound: Vec<Id> = doc
            .nodes
            .iter()
            .filter(|(_, n)| matches!(n, SceneNode::LinkedPanel(_)) || matches!(n, SceneNode::Microplate(m) if m.source_id.is_some()))
            .map(|(k, _)| k.clone())
            .collect();
        if let Some(w) = &wanted {
            for x in w {
                if !bound.iter().any(|b| b.as_str() == x) {
                    return Err(not_found("/nodeIds").into());
                }
            }
            bound.retain(|b| w.contains(b.as_str()));
        }
        bound.sort_by(|x, y| x.as_str().as_bytes().cmp(y.as_str().as_bytes()));
        let mut edits: Vec<Edit> = Vec::new();
        let mut items = Vec::new();
        for nid in &bound {
            let node = doc.nodes[nid].clone();
            let src_id = match &node {
                SceneNode::LinkedPanel(p) => p.source_id.clone(),
                SceneNode::Microplate(m) => m.source_id.clone().expect("bound"),
                _ => continue,
            };
            let Some(source) = doc.provenance.get(&src_id).cloned() else { continue };
            let before = source.current().map(|e| e.source_sha256.as_str().to_owned()).unwrap_or_default();
            let fetched = self.fetch_rendition(&source.selector, &source.render, nid.as_str());
            match fetched {
                Ok(v) => {
                    let after = v.evidence.source_sha256.as_str().to_owned();
                    let changed = source.current() != Some(&v.evidence);
                    if changed {
                        self.ws.cache_put(&v.bytes)?;
                        let mut s2 = source.clone();
                        s2.history.push(v.evidence.clone());
                        let mut n2 = node.clone();
                        if let SceneNode::Microplate(m) = &mut n2 {
                            let plate: Value = serde_json::from_slice(&v.bytes).map_err(|_| Failure::invalid(""))?;
                            m.wells = de(&plate["wells"])?;
                        }
                        edits.push(Edit::Bind { node: n2, source: s2 });
                    }
                    let state = LinkState::Live;
                    items.push(json!({"nodeId": nid, "state": state, "before": before, "after": after}));
                }
                Err(f) if matches!(f.code, FailureCode::Unavailable | FailureCode::NotFound) => {
                    // Availability failure → verified cache (tier 3).
                    let state = self.link_state(&doc, &source);
                    let sources = WorkspaceSources { ws: &self.ws, doc: &doc };
                    use figsmith_core::auditor::SourceResolver;
                    let after = match sources.source(&source.selector) {
                        SourceObservation::Present { sha256, .. } => sha256.as_str().to_owned(),
                        SourceObservation::Missing => before.clone(),
                    };
                    items.push(json!({"nodeId": nid, "state": state, "before": before, "after": after}));
                }
                Err(f) => {
                    // Integrity or policy failures stop; nothing is committed.
                    return Err(f.into());
                }
            }
        }
        if !edits.is_empty() {
            let b = self.branch_mut(&d)?;
            b.commit(rev, &[], |s| s.apply(0, &edits))?;
        }
        let b = self.branch(&d)?;
        Ok(success(Some(&b.doc), Some(b.rev), json!({ "items": items })))
    }

    // -----------------------------------------------------------------------------------------
    // 19–22 edits
    // -----------------------------------------------------------------------------------------

    fn update_node(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let nid = a["nodeId"].as_str().unwrap_or_default();
        let doc = self.branch(&d)?.doc.clone();
        let mut node = doc.nodes.get(nid).cloned().ok_or_else(|| not_found("/nodeId"))?;
        let change = a["change"].as_object().ok_or_else(|| Failure::invalid("/change"))?;
        let (key, val) = change.iter().next().ok_or_else(|| Failure::invalid("/change"))?;
        let docked = doc.nodes.values().any(|n| matches!(n, SceneNode::Membrane(m) if m.docks.iter().any(|k| k.icon_id.as_str() == nid)));
        let bad = || Failure::invalid(format!("/change/{key}"));
        match key.as_str() {
            "originMm" | "rotationDeg" | "scale" => {
                if docked {
                    return Err(Failure::new(FailureCode::Locked, "/change").into());
                }
                let mut p = node.pose().ok_or_else(bad)?;
                match key.as_str() {
                    "originMm" => p.origin_mm = de(val)?,
                    "rotationDeg" => p.rotation_deg = val.as_f64().ok_or_else(bad)?,
                    _ => p.scale = val.as_f64().ok_or_else(bad)?,
                }
                node.set_pose(p);
            }
            "opacity" => node.set_opacity(val.as_f64().ok_or_else(bad)?),
            "visible" => node.set_visible(val.as_bool().ok_or_else(bad)?),
            "runs" => match &mut node {
                SceneNode::Text(t) => t.runs = de(val)?,
                _ => return Err(bad().into()),
            },
            "fontPt" => match &mut node {
                SceneNode::Text(t) => t.font_pt = val.as_f64().ok_or_else(bad)?,
                SceneNode::ScaleBar(s) => s.font_pt = val.as_f64().ok_or_else(bad)?,
                _ => return Err(bad().into()),
            },
            "flipX" => {
                let flag = val.as_bool().ok_or_else(bad)?;
                match &mut node {
                    SceneNode::Group(x) => x.flip_x = flag,
                    SceneNode::Icon(x) => x.flip_x = flag,
                    SceneNode::Membrane(x) => x.flip_x = flag,
                    SceneNode::Dna(x) => x.flip_x = flag,
                    SceneNode::ParametricProtein(x) => x.flip_x = flag,
                    SceneNode::DataPlot(x) => x.flip_x = flag,
                    SceneNode::Microplate(x) => x.flip_x = flag,
                    SceneNode::Labware(x) => x.flip_x = flag,
                    SceneNode::Text(x) => x.flip_x = flag,
                    SceneNode::Shape(x) => x.flip_x = flag,
                    SceneNode::VectorPath(x) => x.flip_x = flag,
                    SceneNode::LinkedPanel(x) => x.flip_x = flag,
                    _ => return Err(bad().into()),
                }
            }
            "flipY" => {
                let flag = val.as_bool().ok_or_else(bad)?;
                match &mut node {
                    SceneNode::Group(x) => x.flip_y = flag,
                    SceneNode::Icon(x) => x.flip_y = flag,
                    SceneNode::Membrane(x) => x.flip_y = flag,
                    SceneNode::Dna(x) => x.flip_y = flag,
                    SceneNode::ParametricProtein(x) => x.flip_y = flag,
                    SceneNode::DataPlot(x) => x.flip_y = flag,
                    SceneNode::Microplate(x) => x.flip_y = flag,
                    SceneNode::Labware(x) => x.flip_y = flag,
                    SceneNode::Text(x) => x.flip_y = flag,
                    SceneNode::Shape(x) => x.flip_y = flag,
                    SceneNode::VectorPath(x) => x.flip_y = flag,
                    SceneNode::LinkedPanel(x) => x.flip_y = flag,
                    _ => return Err(bad().into()),
                }
            }
            "shadow" => {
                let flag = val.as_bool().ok_or_else(bad)?;
                match &mut node {
                    SceneNode::Group(x) => x.shadow = flag,
                    SceneNode::Icon(x) => x.shadow = flag,
                    SceneNode::Membrane(x) => x.shadow = flag,
                    SceneNode::Dna(x) => x.shadow = flag,
                    SceneNode::ParametricProtein(x) => x.shadow = flag,
                    SceneNode::DataPlot(x) => x.shadow = flag,
                    SceneNode::Microplate(x) => x.shadow = flag,
                    SceneNode::Labware(x) => x.shadow = flag,
                    SceneNode::Text(x) => x.shadow = flag,
                    SceneNode::Shape(x) => x.shadow = flag,
                    SceneNode::VectorPath(x) => x.shadow = flag,
                    SceneNode::LinkedPanel(x) => x.shadow = flag,
                    _ => return Err(bad().into()),
                }
            }
            "editorialShader" => {
                let shader = if val.is_null() {
                    None
                } else {
                    Some(val.as_str().ok_or_else(bad)?.to_owned())
                };
                match &mut node {
                    SceneNode::Group(x) => x.editorial_shader = shader,
                    SceneNode::Icon(x) => x.editorial_shader = shader,
                    SceneNode::Membrane(x) => x.editorial_shader = shader,
                    SceneNode::Dna(x) => x.editorial_shader = shader,
                    SceneNode::ParametricProtein(x) => x.editorial_shader = shader,
                    SceneNode::DataPlot(x) => x.editorial_shader = shader,
                    SceneNode::Microplate(x) => x.editorial_shader = shader,
                    SceneNode::Labware(x) => x.editorial_shader = shader,
                    SceneNode::Text(x) => x.editorial_shader = shader,
                    SceneNode::Shape(x) => x.editorial_shader = shader,
                    SceneNode::VectorPath(x) => x.editorial_shader = shader,
                    SceneNode::LinkedPanel(x) => x.editorial_shader = shader,
                    SceneNode::Connector(x) => x.editorial_shader = shader,
                    SceneNode::ScaleBar(x) => x.editorial_shader = shader,
                }
            }
            "bioTypeset" => match &mut node {
                SceneNode::Text(t) => t.bio_typeset = Some(val.as_bool().ok_or_else(bad)?),
                _ => return Err(bad().into()),
            },
            "speciesMode" => match &mut node {
                SceneNode::Text(t) => t.species_mode = Some(val.as_str().ok_or_else(bad)?.to_owned()),
                _ => return Err(bad().into()),
            },
            "badge" => match &mut node {
                SceneNode::Connector(c) => {
                    c.badge = if val.is_null() {
                        None
                    } else {
                        Some(val.as_str().ok_or_else(bad)?.to_owned())
                    };
                }
                _ => return Err(bad().into()),
            },
            "title" => match &mut node {
                SceneNode::DataPlot(dp) => {
                    dp.title = if val.is_null() {
                        None
                    } else {
                        Some(val.as_str().ok_or_else(bad)?.to_owned())
                    };
                }
                _ => return Err(bad().into()),
            },
            "xLabel" => match &mut node {
                SceneNode::DataPlot(dp) => {
                    dp.x_label = if val.is_null() {
                        None
                    } else {
                        Some(val.as_str().ok_or_else(bad)?.to_owned())
                    };
                }
                _ => return Err(bad().into()),
            },
            "yLabel" => match &mut node {
                SceneNode::DataPlot(dp) => {
                    dp.y_label = if val.is_null() {
                        None
                    } else {
                        Some(val.as_str().ok_or_else(bad)?.to_owned())
                    };
                }
                _ => return Err(bad().into()),
            },
            "fontSizePt" => match &mut node {
                SceneNode::DataPlot(dp) => dp.font_size_pt = Some(val.as_f64().ok_or_else(bad)?),
                _ => return Err(bad().into()),
            },
            "renderStyle" => match &mut node {
                SceneNode::ParametricProtein(pp) => {
                    pp.render_style = Some(val.as_str().ok_or_else(bad)?.to_owned());
                }
                _ => return Err(bad().into()),
            },
            "colorMode" => match &mut node {
                SceneNode::ParametricProtein(pp) => {
                    pp.color_mode = Some(val.as_str().ok_or_else(bad)?.to_owned());
                }
                _ => return Err(bad().into()),
            },
            _ => return Err(bad().into()),
        }
        let edits = vec![Edit::Put { node }];
        let b = self.branch_mut(&d)?;
        let ch = b.commit(rev, &[], |s| s.apply(0, &edits))?;
        self.changed(&d, ch)
    }

    fn ids(a: &Value, key: &str) -> Vec<Id> {
        a[key].as_array().into_iter().flatten().filter_map(|v| v.as_str()).map(id).collect()
    }

    fn delete_nodes(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let ids = Self::ids(a, "nodeIds");
        let cascade = a["cascade"].as_bool().unwrap_or(false);
        let b = self.branch_mut(&d)?;
        let ch = b.commit(rev, &[], |s| s.delete_nodes(0, &ids, cascade))?;
        self.changed(&d, ch)
    }

    fn align_distribute(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let ids = Self::ids(a, "nodeIds");
        let action: AlignAction = de(&a["action"])?;
        let b = self.branch_mut(&d)?;
        let ch = b.commit(rev, &[], |s| s.align_distribute_with(0, &ids, action, &ShapedMetrics))?;
        self.changed(&d, ch)
    }

    fn apply_theme(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let palette: PaletteId = de(&a["paletteId"])?;
        let edits = vec![Edit::Theme { theme: palette.theme() }];
        let b = self.branch_mut(&d)?;
        let ch = b.commit(rev, &[], |s| s.apply(0, &edits))?;
        self.changed(&d, ch)
    }

    // -----------------------------------------------------------------------------------------
    // 23–28 audit, previews, export, credits
    // -----------------------------------------------------------------------------------------

    fn target_of(a: &Value) -> Result<Target, Failure> {
        de(&a["target"]).map_err(|_| Failure::invalid("/target"))
    }

    /// Encode the exact target to measure FIG-014 (bytes, actual DPI, format checks).
    pub fn measure(&self, doc: &FigSmithDocV1, target: Target) -> Result<render::Encoded, Failure> {
        let low = render::lower(doc, &self.render_inputs(Overlay::None, None))?;
        let plos = doc.journal_preset == Preset::PlosPace && target.format == TargetFormat::Tiff;
        render::encode(doc, &low.svg, ExportKind::from_target(target, plos), target.dpi, false)
    }

    /// Preset-aware `measure` mapping `eval_doc.journal_preset` to the target journal family
    /// (ensuring PLOS PACE TIFF encoding + 10 MB cap even when overriding a non-PLOS document).
    pub fn measure_for_preset(
        &self,
        doc: &FigSmithDocV1,
        target: Target,
        preset_spec: &figsmith_core::preflight::JournalColumnPresetSpec,
    ) -> Result<render::Encoded, Failure> {
        let mut eval_doc = doc.clone();
        eval_doc.journal_preset = figsmith_core::preflight::mapped_v1_preset_for_journal(
            preset_spec,
            doc.journal_preset,
        );
        self.measure(&eval_doc, target)
    }

    /// Full audit with a real encode of the exact target (when encodable).
    pub fn audit_branch(&mut self, d: &str, target: Target) -> Result<Report, Failure> {
        let b = self.branch(d)?;
        let doc = b.doc.clone();
        let encoded = self.measure(&doc, target).ok().map(|e| e.output());
        let b = self.branch(d)?;
        let report = engine::run_audit(&doc, b.rev, target, &self.ws, encoded, b.portable)?;
        let b = self.branch_mut(d)?;
        b.last_report = Some(report.clone());
        self.latest_report = Some(report.clone());
        Ok(report)
    }

    fn run_reviewer_audit(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let target = Self::target_of(a)?;
        let report = self.audit_branch(&d, target)?;
        let b = self.branch(&d)?;
        Ok(success(Some(&b.doc), Some(b.rev), serde_json::to_value(&report).unwrap_or_default()))
    }

    fn apply_audit_fixes(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let target = Self::target_of(a)?;
        let fix_ids = Self::ids(a, "fixIds");
        let b = self.branch(&d)?;
        b.check_rev(rev)?;
        let report = b
            .last_report
            .clone()
            .filter(|r| r.target == target && r.rev == rev)
            .ok_or_else(|| Failure::new(FailureCode::RevisionConflict, "/target").with_rev(rev))?;
        let doc = b.doc.clone();
        let encoded = self.measure(&doc, target).ok().map(|e| e.output());
        let ws = self.ws.clone();
        let b = self.branch_mut(&d)?;
        let (changed, mut rep) = engine::apply_fixes(b, &report, &fix_ids, &ws, encoded)?;
        // Re-measure the fixed snapshot so FIG-014 reflects the new bytes.
        let report2 = self.audit_branch(&d, target).unwrap_or_else(|_| {
            rep.rev = self.docs[d.as_str()].rev;
            rep.clone()
        });
        let b = self.branch(&d)?;
        Ok(success(Some(&b.doc), Some(b.rev), json!({"changed": changed, "report": report2})))
    }

    fn render_preview(&mut self, a: &Value, cvd: Option<CvdMode>) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let b = self.branch(&d)?;
        b.check_rev(rev)?;
        // R-18: gate before any decode, cache lookup or renderer invocation.
        enforce_pixel_preview(&b.doc, self.policy)?;
        let overlay = match a["overlay"].as_str() {
            Some("bounds") => Overlay::Bounds,
            Some("grid") => Overlay::Grid,
            Some("audit_highlights") => Overlay::AuditHighlights,
            _ => Overlay::None,
        };
        let report = if overlay == Overlay::AuditHighlights {
            Some(b.last_report.clone().filter(|r| r.rev == b.rev).ok_or_else(|| Failure::new(FailureCode::RevisionConflict, "/overlay").with_rev(b.rev))?)
        } else {
            None
        };
        let doc = b.doc.clone();
        let low = render::lower(&doc, &self.render_inputs(overlay, report.as_ref()))?;
        if !low.quarantined.is_empty() {
            return Err(Failure::new(FailureCode::HashMismatch, "").into());
        }
        let max_dim = a["maxDim"].as_u64().ok_or_else(|| Failure::invalid("/maxDim"))? as u32;
        let (png, px) = render::preview_png(&doc, &low.svg, max_dim, cvd)?;
        let mut ok = success(Some(&doc), Some(self.branch(&d)?.rev), json!({"sha256": hash_of(&png), "bytes": png.len(), "mime": "image/png", "px": px}));
        ok.image_png = Some(png);
        Ok(ok)
    }

    fn export_figure(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let target = Self::target_of(a)?;
        let allow = a["allowWarnings"].as_bool().unwrap_or(false);
        let overwrite = a.get("overwrite").and_then(Value::as_bool).unwrap_or(false);
        let file = a["file"].as_str().unwrap_or_default().to_owned();
        let b = self.branch(&d)?;
        b.check_rev(rev)?;
        let doc = b.doc.clone();
        self.deny_sensitive_output(&doc)?;
        let lower_file = file.to_ascii_lowercase();
        let ext_ok = match target.format {
            TargetFormat::Svg => lower_file.ends_with(".svg"),
            TargetFormat::Pdf => lower_file.ends_with(".pdf"),
            TargetFormat::Png => lower_file.ends_with(".png"),
            TargetFormat::Tiff => lower_file.ends_with(".tif") || lower_file.ends_with(".tiff"),
        };
        if !ext_ok {
            return Err(Failure::invalid("/file").into());
        }
        let path = self.ws.resolve(&file, "/file")?;
        let credits = generate_credits(&doc);
        let sidecar = std::path::PathBuf::from(format!("{}.ATTRIBUTION.md", path.display()));
        // Never overwrite pre-existing workspace files unless caller explicitly opts in (`R14-M1`).
        if !overwrite && (path.exists() || (!credits.text.is_empty() && sidecar.exists())) {
            return Err(Failure::new(FailureCode::Forbidden, "/file").into());
        }
        let low = render::lower(&doc, &self.render_inputs(Overlay::None, None))?;
        if !low.quarantined.is_empty() {
            return Err(Failure::new(FailureCode::HashMismatch, "").into());
        }
        if !low.unavailable.is_empty() {
            return Err(Failure::new(FailureCode::Unavailable, format!("/nodes/{}", low.unavailable[0])).into());
        }
        let plos = doc.journal_preset == Preset::PlosPace && target.format == TargetFormat::Tiff;
        let enc = render::encode(&doc, &low.svg, ExportKind::from_target(target, plos), target.dpi, false)?;
        let report = engine::run_audit(&doc, rev, target, &self.ws, Some(enc.output()), self.branch(&d)?.portable)?;
        self.latest_report = Some(report.clone());
        if !report.may_publish(allow) {
            return Err(ToolError {
                failure: Failure::new(FailureCode::AuditBlocked, ""),
                report: Some(Box::new(report)),
                suggestions: vec![],
                unknown_argument: None,
                did_you_mean: Vec::new(),
            });
        }
        if !credits.text.is_empty() {
            let md = attribution_markdown(&doc, &credits);
            atomic_write(&sidecar, md.as_bytes()).map_err(|_| Failure::new(FailureCode::Io, "/file"))?;
        }
        atomic_write(&path, &enc.bytes).map_err(|_| Failure::new(FailureCode::Io, "/file"))?;
        let actual = Target { format: target.format, dpi: enc.dpi };
        let b = self.branch(&d)?;
        Ok(success(
            Some(&doc),
            Some(b.rev),
            json!({"sha256": hash_of(&enc.bytes), "bytes": enc.bytes.len(), "target": actual, "report": report, "credits": credits}),
        ))
    }

    fn generate_attribution_credit(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let b = self.branch(&d)?;
        b.check_rev(rev)?;
        let credits = generate_credits(&b.doc);
        Ok(success(Some(&b.doc), Some(b.rev), serde_json::to_value(credits).unwrap_or_default()))
    }

    // -----------------------------------------------------------------------------------------
    // 29–34 FigSmith Motion Studio tools
    // -----------------------------------------------------------------------------------------

    fn round_motion_action(act: &mut MotionAction) {
        match act {
            MotionAction::Reveal { start_s, duration_s, .. }
            | MotionAction::DrawConnector { start_s, duration_s, .. }
            | MotionAction::StyleToggle { start_s, duration_s, .. }
            | MotionAction::CaptionType { start_s, duration_s, .. } => {
                *start_s = r6(*start_s);
                *duration_s = r6(*duration_s);
            }
            MotionAction::FadeIn { start_s, duration_s, stagger_s, .. }
            | MotionAction::ClipReveal { start_s, duration_s, stagger_s, .. } => {
                *start_s = r6(*start_s);
                *duration_s = r6(*duration_s);
                *stagger_s = stagger_s.map(r6);
            }
            MotionAction::FadeOut {
                start_s,
                duration_s,
                to_opacity,
                scale_end,
                stagger_s,
                ..
            } => {
                *start_s = r6(*start_s);
                *duration_s = r6(*duration_s);
                *to_opacity = to_opacity.map(r6);
                *scale_end = scale_end.map(r6);
                *stagger_s = stagger_s.map(r6);
            }
            MotionAction::MoveTo {
                start_s,
                duration_s,
                dx_mm,
                dy_mm,
                from_dx_mm,
                from_dy_mm,
                arc_mm,
                stagger_s,
                ..
            } => {
                *start_s = r6(*start_s);
                *duration_s = r6(*duration_s);
                *dx_mm = r3(*dx_mm);
                *dy_mm = r3(*dy_mm);
                *from_dx_mm = from_dx_mm.map(r3);
                *from_dy_mm = from_dy_mm.map(r3);
                *arc_mm = arc_mm.map(r3);
                *stagger_s = stagger_s.map(r6);
            }
            MotionAction::ScalePop { start_s, duration_s, from_scale, stagger_s, .. } => {
                *start_s = r6(*start_s);
                *duration_s = r6(*duration_s);
                *from_scale = r6(*from_scale);
                *stagger_s = stagger_s.map(r6);
            }
            MotionAction::SlideIn { start_s, duration_s, offset_mm, .. } => {
                *start_s = r6(*start_s);
                *duration_s = r6(*duration_s);
                offset_mm[0] = r3(offset_mm[0]);
                offset_mm[1] = r3(offset_mm[1]);
            }
            MotionAction::PulseHighlight { start_s, duration_s, strength, stagger_s, .. } => {
                *start_s = r6(*start_s);
                *duration_s = r6(*duration_s);
                *strength = r6(*strength);
                *stagger_s = stagger_s.map(r6);
            }
            MotionAction::FocusSpotlight { start_s, duration_s, dim_opacity, .. } => {
                *start_s = r6(*start_s);
                *duration_s = r6(*duration_s);
                *dim_opacity = r6(*dim_opacity);
            }
            MotionAction::CameraMove { start_s, duration_s, camera, .. } => {
                *start_s = r6(*start_s);
                *duration_s = r6(*duration_s);
                camera[0] = r3(camera[0]);
                camera[1] = r3(camera[1]);
                camera[2] = r6(camera[2]);
            }
        }
    }

    fn round_motion_beat(beat: &mut MotionBeat) {
        beat.start_s = r6(beat.start_s);
        beat.end_s = r6(beat.end_s);
        if let Some(cam) = &mut beat.camera {
            cam[0] = r3(cam[0]);
            cam[1] = r3(cam[1]);
            cam[2] = r6(cam[2]);
        }
        if let Some(sp) = &mut beat.spotlight {
            sp.dim_opacity = r6(sp.dim_opacity);
        }
    }

    fn configure_motion(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let preset: MotionPreset = de(&a["preset"]).map_err(|_| Failure::invalid("/preset"))?;
        let duration_s = r6(a["durationS"].as_f64().ok_or_else(|| Failure::invalid("/durationS"))?);
        let seamless_loop = a["seamlessLoop"].as_bool().ok_or_else(|| Failure::invalid("/seamlessLoop"))?;
        let backdrop: MotionBackdrop = de(&a["backdrop"]).map_err(|_| Failure::invalid("/backdrop"))?;
        let citation: Option<MotionCitation> = if a["citation"].is_null() {
            None
        } else {
            Some(de(&a["citation"]).map_err(|_| Failure::invalid("/citation"))?)
        };

        let existing = {
            let b = self.branch(&d)?;
            b.check_rev(rev)?;
            b.doc.motion.clone()
        };
        let next = match existing {
            Some(mut m) => {
                m.preset = preset;
                m.duration_s = duration_s;
                m.seamless_loop = seamless_loop;
                m.backdrop = backdrop;
                m.citation = citation;
                m
            }
            None => Motion {
                version: 1,
                preset,
                duration_s,
                seamless_loop,
                backdrop,
                citation,
                beats: Vec::new(),
                tracks: Vec::new(),
            },
        };
        let frame_count = next.frame_count();
        let edits = vec![Edit::Motion { motion: Some(next) }];
        let b = self.branch_mut(&d)?;
        b.commit(rev, &[], |s| s.apply(0, &edits))?;
        let b = self.branch(&d)?;
        Ok(success(
            Some(&b.doc),
            Some(b.rev),
            json!({
                "durationS": duration_s,
                "frameCount": frame_count,
                "preset": preset,
            }),
        ))
    }

    fn add_motion_beat(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let mut beat: MotionBeat = de(&a["beat"]).map_err(|_| Failure::invalid("/beat"))?;
        Self::round_motion_beat(&mut beat);

        let mut motion = {
            let b = self.branch(&d)?;
            b.check_rev(rev)?;
            b.doc
                .motion
                .clone()
                .ok_or_else(|| not_found("/motion"))?
        };
        let beat_id = beat.id.clone();
        if let Some(slot) = motion.beats.iter_mut().find(|x| x.id == beat.id) {
            *slot = beat;
        } else {
            motion.beats.push(beat);
        }
        motion.beats.sort_by(|x, y| {
            x.start_s
                .total_cmp(&y.start_s)
                .then_with(|| x.id.as_str().as_bytes().cmp(y.id.as_str().as_bytes()))
        });
        for pair in motion.beats.windows(2) {
            if pair[0].end_s > pair[1].start_s + 1e-6 {
                return Err(Failure::invalid("/beat/startS").into());
            }
        }
        let beat_count = motion.beats.len();
        let edits = vec![Edit::Motion { motion: Some(motion) }];
        let b = self.branch_mut(&d)?;
        b.commit(rev, &[], |s| s.apply(0, &edits))?;
        let b = self.branch(&d)?;
        Ok(success(
            Some(&b.doc),
            Some(b.rev),
            json!({
                "beatId": beat_id,
                "beatCount": beat_count,
            }),
        ))
    }

    /// Atomically set complete declarative motion tracks for one or more existing scene nodes.
    /// Supports single-node tracks (`{ nodeId, actions }`) and staggered multi-node batches
    /// (`{ targets: [...], staggerS?, actions }` plus optional top-level `staggerS`) across all
    /// kinetic actions (`move_to`, `fade_out`, `clip_reveal`, `scale_pop`, `fade_in`, `pulse_highlight`, etc.).
    fn animate_nodes(&mut self, a: &Value) -> ToolResult {
        #[derive(Deserialize)]
        #[serde(rename_all = "camelCase", deny_unknown_fields)]
        struct IncomingTrack {
            node_id: Option<Id>,
            targets: Option<Vec<Id>>,
            stagger_s: Option<f64>,
            actions: Vec<MotionAction>,
        }

        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let top_stagger_s = a.get("staggerS").and_then(Value::as_f64);
        let raw_tracks: Vec<IncomingTrack> =
            de(&a["tracks"]).map_err(|_| Failure::invalid("/tracks"))?;

        let mut expanded: Vec<NodeTrack> = Vec::with_capacity(raw_tracks.len());
        let mut seen = BTreeSet::new();
        let mut action_count = 0usize;

        for (i, item) in raw_tracks.into_iter().enumerate() {
            let (node_ids, track_stagger, is_multi) = match (item.node_id, item.targets) {
                (Some(nid), None) => (vec![nid], item.stagger_s, false),
                (None, Some(tgts)) if !tgts.is_empty() => (tgts, item.stagger_s, true),
                _ => return Err(Failure::invalid(format!("/tracks/{i}/nodeId")).into()),
            };
            for (k, nid) in node_ids.into_iter().enumerate() {
                if !seen.insert(nid.clone()) {
                    return Err(Failure::invalid(format!("/tracks/{i}/nodeId")).into());
                }
                let mut acts = item.actions.clone();
                for act in &mut acts {
                    let step = if is_multi {
                        act.stagger_s().or(track_stagger).or(top_stagger_s).unwrap_or(0.0)
                    } else {
                        top_stagger_s.unwrap_or(0.0)
                    };
                    let idx_for_shift = if is_multi { k } else { i };
                    if step > 0.0 && idx_for_shift > 0 {
                        act.set_start_s(r6(act.start_s() + (idx_for_shift as f64) * step));
                    }
                    if is_multi {
                        act.clear_stagger_s();
                    }
                    Self::round_motion_action(act);
                }
                acts.sort_by(|x, y| {
                    x.start_s()
                        .total_cmp(&y.start_s())
                        .then_with(|| x.kind_name().cmp(y.kind_name()))
                });
                action_count += acts.len();
                expanded.push(NodeTrack { node_id: nid, actions: acts });
            }
        }

        let mut motion = {
            let b = self.branch(&d)?;
            b.check_rev(rev)?;
            b.doc
                .motion
                .clone()
                .ok_or_else(|| not_found("/motion"))?
        };
        for tr in expanded {
            if let Some(slot) = motion.tracks.iter_mut().find(|x| x.node_id == tr.node_id) {
                *slot = tr;
            } else {
                motion.tracks.push(tr);
            }
        }
        motion
            .tracks
            .sort_by(|x, y| x.node_id.as_str().as_bytes().cmp(y.node_id.as_str().as_bytes()));

        let edits = vec![Edit::Motion { motion: Some(motion) }];
        let b = self.branch_mut(&d)?;
        b.commit(rev, &[], |s| s.apply(0, &edits))?;
        let b = self.branch(&d)?;
        let mut node_ids: Vec<Id> = seen.into_iter().collect();
        node_ids.sort_by(|x, y| x.as_str().as_bytes().cmp(y.as_str().as_bytes()));
        Ok(success(
            Some(&b.doc),
            Some(b.rev),
            json!({
                "nodeIds": node_ids,
                "actionCount": action_count,
            }),
        ))
    }

    fn clear_motion(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let scope = a["scope"].as_str().unwrap_or_default();
        let node_ids: Option<Vec<Id>> = if a["nodeIds"].is_null() {
            None
        } else {
            Some(Self::ids(a, "nodeIds"))
        };

        let existing = {
            let b = self.branch(&d)?;
            b.check_rev(rev)?;
            b.doc.motion.clone()
        };

        let (removed_beats, removed_tracks, next_motion) = match scope {
            "all" => {
                if node_ids.is_some() {
                    return Err(Failure::invalid("/nodeIds").into());
                }
                match existing {
                    Some(m) => (m.beats.len(), m.tracks.len(), None),
                    None => (0, 0, None),
                }
            }
            "tracks" => match existing {
                None => (0, 0, None),
                Some(mut m) => {
                    let before = m.tracks.len();
                    match node_ids {
                        None => m.tracks.clear(),
                        Some(ids) => {
                            let set: BTreeSet<Id> = ids.into_iter().collect();
                            m.tracks.retain(|t| !set.contains(&t.node_id));
                        }
                    }
                    let removed = before - m.tracks.len();
                    (0, removed, Some(m))
                }
            },
            _ => return Err(Failure::invalid("/scope").into()),
        };

        let edits = vec![Edit::Motion { motion: next_motion }];
        let b = self.branch_mut(&d)?;
        b.commit(rev, &[], |s| s.apply(0, &edits))?;
        let b = self.branch(&d)?;
        Ok(success(
            Some(&b.doc),
            Some(b.rev),
            json!({
                "removedBeats": removed_beats,
                "removedTracks": removed_tracks,
            }),
        ))
    }

    fn validate_motion_tool(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let b = self.branch(&d)?;
        b.check_rev(rev)?;
        let report = validate_motion(&b.doc);
        Ok(success(
            Some(&b.doc),
            Some(b.rev),
            serde_json::to_value(report).unwrap_or_default(),
        ))
    }

    fn preflight_report(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        self.branch(&d)?.check_rev(rev)?;
        let preset_override = match a.get("preset") {
            None | Some(Value::Null) => None,
            Some(v) => Some(v.as_str().ok_or_else(|| Failure::invalid("/preset"))?),
        };
        let doc = self.branch(&d)?.doc.clone();
        let portable = self.branch(&d)?.portable;
        let effective_slug = preset_override.unwrap_or_else(|| doc.journal_preset.as_str());
        let preset_spec = figsmith_core::preflight::resolve_preflight_preset(effective_slug)
            .ok_or_else(|| Failure::invalid("/preset"))?;
        let default_target = if preset_spec.journal == "PLOS" {
            Target::raster(TargetFormat::Tiff, 300)
        } else {
            Target::pdf()
        };
        let target: Target = match a.get("target") {
            None | Some(Value::Null) => default_target,
            Some(v) => de(v).map_err(|_| Failure::invalid("/target"))?,
        };
        let require_handoff_v2 = match a.get("requireHandoffV2") {
            None => false,
            Some(v) => v
                .as_bool()
                .ok_or_else(|| Failure::invalid("/requireHandoffV2"))?,
        };
        let out_file = match a.get("outFile") {
            None | Some(Value::Null) => None,
            Some(v) => Some(v.as_str().ok_or_else(|| Failure::invalid("/outFile"))?),
        };
        let overwrite = a.get("overwrite").and_then(Value::as_bool).unwrap_or(false);
        // Validate non-overwrite upfront before running report/render (`R14-M1`).
        let out_path = if let Some(rel_out) = out_file {
            if !rel_out.to_ascii_lowercase().ends_with(".json") {
                return Err(Failure::invalid("/outFile").into());
            }
            self.deny_sensitive_output(&doc)?;
            let path = self.ws.resolve(rel_out, "/outFile")?;
            if !overwrite && path.exists() {
                return Err(Failure::new(FailureCode::Forbidden, "/outFile").into());
            }
            Some((rel_out, path))
        } else {
            None
        };

        let encoded = self
            .measure_for_preset(&doc, target, &preset_spec)
            .ok()
            .map(|e| e.output());
        let redact_sensitive = self.policy.metrics_only || self.policy.airgapped;
        let report = engine::run_preflight_report(
            &doc,
            rev,
            preset_override,
            target,
            figsmith_core::preflight::PreflightOptions {
                require_handoff_v2,
                redact_sensitive,
            },
            &self.ws,
            encoded,
            portable,
        )?;

        let mut payload = serde_json::to_value(&report).unwrap_or_default();
        if let Some((rel_out, path)) = out_path {
            let pretty = serde_json::to_vec_pretty(&report)
                .map_err(|_| Failure::new(FailureCode::Io, "/outFile"))?;
            atomic_write(&path, &pretty)
                .map_err(|_| Failure::new(FailureCode::Io, "/outFile"))?;
            if let Some(obj) = payload.as_object_mut() {
                obj.insert(
                    "exportedReceipt".to_owned(),
                    json!({
                        "file": rel_out,
                        "bytes": pretty.len(),
                        "sha256": hash_of(&pretty),
                    }),
                );
            }
        }
        let b = self.branch(&d)?;
        Ok(success(Some(&b.doc), Some(b.rev), payload))
    }

    // -----------------------------------------------------------------------------------------
    // 36–38 V4 Scientific Authoring Tools (`R14-M3`, `C4-FATAL-08`)
    // -----------------------------------------------------------------------------------------

    fn add_data_plot(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let node = SceneNode::DataPlot(DataBoundPlotNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: a
                .get("editorialShader")
                .and_then(Value::as_str)
                .map(str::to_owned),
            width_mm: a["widthMm"].as_f64().unwrap_or_default(),
            height_mm: a["heightMm"].as_f64().unwrap_or_default(),
            plot_kind: de::<DataPlotKind>(&a["plotKind"])?,
            title: a.get("title").and_then(Value::as_str).map(str::to_owned),
            x_label: a.get("xLabel").and_then(Value::as_str).map(str::to_owned),
            y_label: a.get("yLabel").and_then(Value::as_str).map(str::to_owned),
            show_individuals: a.get("showIndividuals").and_then(Value::as_bool),
            show_legend: a.get("showLegend").and_then(Value::as_bool),
            show_trend: a.get("showTrend").and_then(Value::as_bool),
            x_range: a
                .get("xRange")
                .filter(|v| !v.is_null())
                .map(de)
                .transpose()?,
            y_range: a
                .get("yRange")
                .filter(|v| !v.is_null())
                .map(de)
                .transpose()?,
            series: de::<Vec<DataPlotSeries>>(&a["series"])?,
            reference_lines: a
                .get("referenceLines")
                .filter(|v| !v.is_null())
                .map(de::<Vec<DataPlotRefLine>>)
                .transpose()?,
            source_file: None,
            source_sha256: None,
            font_size_pt: a.get("fontSizePt").and_then(Value::as_f64),
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![], None)
    }

    fn add_protein(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let node = SceneNode::ParametricProtein(ParametricProteinNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: a
                .get("editorialShader")
                .and_then(Value::as_str)
                .map(str::to_owned),
            width_mm: a["widthMm"].as_f64().unwrap_or_default(),
            height_mm: a["heightMm"].as_f64().unwrap_or_default(),
            pdb_or_cif: a["pdbOrCif"].as_str().unwrap_or_default().to_owned(),
            format: a.get("format").and_then(Value::as_str).map(str::to_owned),
            render_style: a.get("renderStyle").and_then(Value::as_str).map(str::to_owned),
            color_mode: a.get("colorMode").and_then(Value::as_str).map(str::to_owned),
            camera_quat: a
                .get("cameraQuat")
                .filter(|v| !v.is_null())
                .map(de)
                .transpose()?,
            zoom: a.get("zoom").and_then(Value::as_f64),
            pinned_residues: a
                .get("pinnedResidues")
                .filter(|v| !v.is_null())
                .map(de)
                .transpose()?,
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![], None)
    }

    fn add_vector_path(&mut self, a: &Value) -> ToolResult {
        let (d, rev) = Self::doc_rev(a)?;
        let (nid, name) = Self::base_node_fields(a["nodeId"].as_str().unwrap_or_default());
        let node = SceneNode::VectorPath(VectorPathNode {
            id: nid,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: de(&a["originMm"])?,
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: a
                .get("editorialShader")
                .and_then(Value::as_str)
                .map(str::to_owned),
            anchors: de::<Vec<PathAnchor>>(&a["anchors"])?,
            closed: a["closed"].as_bool().unwrap_or(false),
            fill: de(&a["fill"])?,
            stroke: de(&a["stroke"])?,
            stroke_pt: a["strokePt"].as_f64().unwrap_or_default(),
            dash: a
                .get("dash")
                .filter(|v| !v.is_null())
                .map(de)
                .transpose()?,
            line_cap: a
                .get("lineCap")
                .filter(|v| !v.is_null())
                .map(de::<PathLineCap>)
                .transpose()?,
            line_join: a
                .get("lineJoin")
                .filter(|v| !v.is_null())
                .map(de::<PathLineJoin>)
                .transpose()?,
            marker_start: a
                .get("markerStart")
                .filter(|v| !v.is_null())
                .map(de::<StrokeMarker>)
                .transpose()?,
            marker_end: a
                .get("markerEnd")
                .filter(|v| !v.is_null())
                .map(de::<StrokeMarker>)
                .transpose()?,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
            subpaths: None,
            fill_rule: None,
            width_profile: a
                .get("widthProfile")
                .filter(|v| !v.is_null())
                .map(de::<Vec<WidthStopSpec>>)
                .transpose()?,
            nib_angle_deg: a.get("nibAngleDeg").and_then(Value::as_f64),
        });
        self.insert(&d, rev, a["layerId"].as_str().unwrap_or_default(), node, None, vec![], None)
    }
}

/// `<file>.ATTRIBUTION.md` body: header, CC-BY-3.0 banner when required, ledger lines.
pub fn attribution_markdown(doc: &FigSmithDocV1, credits: &figsmith_core::auditor::Credits) -> String {
    let mut s = format!("# Attribution for \"{}\"\n\n", doc.title);
    if credits.strict_banner {
        s.push_str("> **CC BY 3.0 assets present.** Attribution below is mandatory and must accompany every copy of this figure.\n\n");
    }
    s.push_str("title | author | source_url | spdx | notice | changes\n");
    s.push_str("--- | --- | --- | --- | --- | ---\n");
    s.push_str(&credits.text);
    s
}

/// Arc-length point and unit tangent on a core spine at fraction `t` (local coordinates).
pub fn spine_frame(s: &Spine, t: f64) -> ([f64; 2], [f64; 2]) {
    use figsmith_core::schema::cubic_point;
    const N: usize = 64;
    let mut samples: Vec<([f64; 2], f64)> = vec![(s.start, 0.0)];
    let mut cur = s.start;
    let mut acc = 0.0;
    for seg in &s.segments {
        let p0 = cur;
        let mut prev = p0;
        for i in 1..=N {
            let q = cubic_point(p0, seg.c1, seg.c2, seg.end, i as f64 / N as f64);
            acc += ((q[0] - prev[0]).powi(2) + (q[1] - prev[1]).powi(2)).sqrt();
            samples.push((q, acc));
            prev = q;
        }
        cur = seg.end;
    }
    let target = t.clamp(0.0, 1.0) * acc;
    let i = samples.iter().position(|(_, d)| *d >= target).unwrap_or(samples.len() - 1).max(1);
    let (a, da) = samples[i - 1];
    let (b, db) = samples[i];
    let f = if db > da { (target - da) / (db - da) } else { 0.0 };
    let p = [a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])];
    let l = ((b[0] - a[0]).powi(2) + (b[1] - a[1]).powi(2)).sqrt().max(1e-12);
    (p, [(b[0] - a[0]) / l, (b[1] - a[1]) / l])
}

/// World port positions for a node (for macros/tests).
pub fn ports_of(doc: &FigSmithDocV1, nid: &Id) -> Vec<(String, [f64; 2], [f64; 2])> {
    let Ok(tree) = SceneTree::build(doc) else { return vec![] };
    let geom = SceneGeometry::build(doc, &tree, &ShapedMetrics);
    node_ports(doc, &geom, nid)
}

/// Default membrane construction constants used by the pathway macro.
pub const MACRO_MEMBRANE: (f64, f64, f64) = (2.0, 0.3, 0.8);

/// Effective type size after scale, in pt.
pub fn mm_to_pt(mm: f64) -> f64 {
    mm / MM_PER_PT
}

/// True if the catalog icon exposes `membrane_mid`.
pub fn dockable(catalog: &Catalog, icon_id: &str) -> bool {
    catalog.get(icon_id).is_some_and(|i| has_port(i, "membrane_mid"))
}

/// Segment helper for straight spines.
pub fn straight_spine(a: [f64; 2], b: [f64; 2]) -> Spine {
    let c1 = [a[0] + (b[0] - a[0]) / 3.0, a[1] + (b[1] - a[1]) / 3.0];
    let c2 = [a[0] + 2.0 * (b[0] - a[0]) / 3.0, a[1] + 2.0 * (b[1] - a[1]) / 3.0];
    Spine { start: a, segments: vec![Segment { c1: [r3(c1[0]), r3(c1[1])], c2: [r3(c2[0]), r3(c2[1])], end: b }], closed: false }
}

#[cfg(test)]
mod kinetic_motion_mcp_tests {
    use super::*;
    use figsmith_core::biosuite::PrivacyPolicy;
    use figsmith_core::motion::{ClipRevealDirection, MotionAction};

    #[test]
    fn animate_nodes_supports_kinetic_primitives_and_staggered_targets() {
        let td = tempfile::tempdir().unwrap();
        let ws = Workspace::new(td.path().to_path_buf());
        let mut h = Harness::new(ws, Catalog::discover(&[]), PrivacyPolicy::from_config(None));

        let created = h
            .call(
                "create_journal_plate",
                &json!({
                    "documentId": "kin",
                    "title": "Kinetic Signaling",
                    "preset": "nature-2col",
                    "heightMm": 100.0,
                    "rows": 1,
                    "cols": 3,
                    "marginMm": 4.0,
                    "gapMm": 4.0
                }),
            )
            .unwrap()
            .unwrap();
        let mut rev = created.json["rev"].as_u64().unwrap() as u32;

        let cfg = h
            .call(
                "configure_motion",
                &json!({
                    "documentId": "kin",
                    "rev": rev,
                    "preset": "tweet-16x9",
                    "durationS": 12.0,
                    "seamlessLoop": false,
                    "backdrop": "paper",
                    "citation": null
                }),
            )
            .unwrap()
            .unwrap();
        rev = cfg.json["rev"].as_u64().unwrap() as u32;

        let anim = h
            .call(
                "animate_nodes",
                &json!({
                    "documentId": "kin",
                    "rev": rev,
                    "tracks": [
                        {
                            "targets": ["panel-1", "panel-2", "panel-3"],
                            "actions": [
                                {
                                    "kind": "clip_reveal",
                                    "startS": 0.5,
                                    "durationS": 1.0,
                                    "easing": "ease_out",
                                    "direction": "bottom_to_top",
                                    "staggerS": 0.2
                                },
                                {
                                    "kind": "move_to",
                                    "startS": 3.0,
                                    "durationS": 1.5,
                                    "easing": "ease_in_out",
                                    "dxMm": 12.5,
                                    "dyMm": 24.0,
                                    "fromDxMm": -2.0,
                                    "fromDyMm": 0.0,
                                    "arcMm": 6.5,
                                    "holdEnd": true,
                                    "staggerS": 0.15
                                },
                                {
                                    "kind": "fade_out",
                                    "startS": 7.0,
                                    "durationS": 0.8,
                                    "easing": "ease_out",
                                    "toOpacity": 0.25,
                                    "scaleEnd": 0.92,
                                    "holdEnd": true,
                                    "staggerS": 0.1
                                }
                            ]
                        }
                    ]
                }),
            )
            .unwrap()
            .expect("animate_nodes with targets + kinetic primitives should succeed");
        rev = anim.json["rev"].as_u64().unwrap() as u32;
        assert_eq!(anim.json["data"]["actionCount"], json!(9));

        let doc = &h.branch("kin").unwrap().doc;
        let tracks = &doc.motion.as_ref().unwrap().tracks;
        assert_eq!(tracks.len(), 3);
        // Verify staggered startS expansion across panel-1, panel-2, panel-3
        assert!((tracks[0].actions[0].start_s() - 0.5).abs() < 1e-6);
        assert!((tracks[1].actions[0].start_s() - 0.7).abs() < 1e-6);
        assert!((tracks[2].actions[0].start_s() - 0.9).abs() < 1e-6);
        assert!(matches!(
            tracks[0].actions[0],
            MotionAction::ClipReveal { direction: Some(ClipRevealDirection::BottomToTop), stagger_s: None, .. }
        ));
        assert!((tracks[1].actions[1].start_s() - 3.15).abs() < 1e-6);
        assert!((tracks[2].actions[2].start_s() - 7.2).abs() < 1e-6);

        let val = h
            .call("validate_motion", &json!({"documentId": "kin", "rev": rev}))
            .unwrap()
            .unwrap();
        assert_eq!(val.json["data"]["valid"], json!(true));
    }
}
