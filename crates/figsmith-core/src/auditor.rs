//! Reviewer #2 pre-submission auditor, `FIG-001`..`FIG-015` (§8).
//!
//! Deterministic, zero-network, zero-LLM. Engines core does not own (glyph coverage,
//! shaped text boxes, linked-SVG inspection, source-file hashing, the Pixelogy manuscript
//! scanner, encoded export bytes) are injected through [`AuditInputs`]; when an applicable
//! computation lacks its engine or evidence the rule reports `incomplete` with a reason,
//! never `complete`. A report always carries all 15 checks in rule order.

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::biosuite::{check_staleness, MediaObservation, SourceObservation};
use crate::canon::round_dp;
use crate::color::{
    ciede2000, contrast_ratio, hex_to_linear, is_green, is_red, linear_to_lab, oklab_lerp_hex,
    simulate_linear, within_rgb_tolerance, CvdMode,
};
use crate::commands::{Changed, Edit, Session};
use crate::error::{Failure, FailureCode};
use crate::instances::Expansion;
use crate::schema::{
    panel_letter, App, BlendMode, BoxMm, FigSmithDocV1, HashHex, HexColor, Id,
    LinkedPanelNode, Mime, Modality, NormRect, ParentRef, PatternKind, Preset, SceneNode, SceneTree,
    Selector, ShapeKind, TextNode, Theme,
};
use crate::spatial::{
    route_polyline, scale_bar_local_box, HeuristicTextMetrics, SceneGeometry, TextMetrics,
};

// ---------------------------------------------------------------------------------------------
// Report types (§8)
// ---------------------------------------------------------------------------------------------

macro_rules! wire_enum {
    ($(#[$m:meta])* $name:ident { $($var:ident = $lit:literal),+ $(,)? }) => {
        $(#[$m])*
        #[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
        pub enum $name { $(#[serde(rename = $lit)] $var),+ }
        impl $name {
            pub fn as_str(self) -> &'static str { match self { $($name::$var => $lit),+ } }
        }
    };
}

wire_enum!(Rule {
    Fig001 = "FIG-001", Fig002 = "FIG-002", Fig003 = "FIG-003", Fig004 = "FIG-004",
    Fig005 = "FIG-005", Fig006 = "FIG-006", Fig007 = "FIG-007", Fig008 = "FIG-008",
    Fig009 = "FIG-009", Fig010 = "FIG-010", Fig011 = "FIG-011", Fig012 = "FIG-012",
    Fig013 = "FIG-013", Fig014 = "FIG-014", Fig015 = "FIG-015",
});
wire_enum!(Severity { Error = "error", Warning = "warning", Info = "info" });
wire_enum!(MetricUnit {
    Pt = "pt", Mm = "mm", Mm2 = "mm2", Dpi = "dpi", Ratio = "ratio", DeltaE = "deltaE",
    Bytes = "bytes", Count = "count", Px = "px",
});
wire_enum!(Relation { Lt = "lt", Gt = "gt", Ne = "ne", Observed = "observed" });
wire_enum!(FixAction { FontFloor = "font_floor", StrokeFloor = "stroke_floor", Resequence = "resequence", Isotropic = "isotropic" });
wire_enum!(CheckStatus { Complete = "complete", Incomplete = "incomplete", NotApplicable = "not_applicable" });
wire_enum!(Reason { Pending = "pending", MissingSource = "missing_source", MissingEngine = "missing_engine", Privacy = "privacy", Unsupported = "unsupported" });
wire_enum!(GateStatus { Blocked = "blocked", Incomplete = "incomplete", Review = "review", Pass = "pass" });
wire_enum!(TargetFormat { Svg = "svg", Pdf = "pdf", Png = "png", Tiff = "tiff" });

impl Rule {
    pub const ALL: [Rule; 15] = [
        Rule::Fig001,
        Rule::Fig002,
        Rule::Fig003,
        Rule::Fig004,
        Rule::Fig005,
        Rule::Fig006,
        Rule::Fig007,
        Rule::Fig008,
        Rule::Fig009,
        Rule::Fig010,
        Rule::Fig011,
        Rule::Fig012,
        Rule::Fig013,
        Rule::Fig014,
        Rule::Fig015,
    ];
    pub fn number(self) -> usize {
        Rule::ALL.iter().position(|r| *r == self).unwrap_or(0) + 1
    }
}

/// `Target = {format, dpi}`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Target {
    pub format: TargetFormat,
    #[serde(deserialize_with = "crate::schema::nullable")]
    pub dpi: Option<u32>,
}

impl Target {
    pub fn svg() -> Self {
        Target {
            format: TargetFormat::Svg,
            dpi: None,
        }
    }
    pub fn pdf() -> Self {
        Target {
            format: TargetFormat::Pdf,
            dpi: None,
        }
    }
    pub fn raster(format: TargetFormat, dpi: u32) -> Self {
        Target {
            format,
            dpi: Some(dpi),
        }
    }
    fn is_raster(&self) -> bool {
        matches!(self.format, TargetFormat::Png | TargetFormat::Tiff)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Metric {
    pub name: Id,
    pub value: f64,
    pub unit: MetricUnit,
    pub relation: Relation,
    #[serde(deserialize_with = "crate::schema::nullable")]
    pub limit: Option<f64>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Fix {
    pub id: Id,
    pub action: FixAction,
}

/// Concrete, actionable remediation hint for every `FIG-001..FIG-015` finding (Loop 5 upgrade).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RemediationHint {
    pub auto_fixable: bool,
    pub tool: Option<String>,
    pub parameter: Option<String>,
    pub suggested_value: Option<serde_json::Value>,
    pub hint: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Finding {
    pub rule: Rule,
    pub severity: Severity,
    pub code: Id,
    pub node_ids: Vec<Id>,
    #[serde(deserialize_with = "crate::schema::nullable")]
    pub bounds_mm: Option<BoxMm>,
    pub metrics: Vec<Metric>,
    #[serde(deserialize_with = "crate::schema::nullable")]
    pub fix: Option<Fix>,
    #[serde(default)]
    pub remediation: Option<RemediationHint>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Check {
    pub rule: Rule,
    pub status: CheckStatus,
    #[serde(deserialize_with = "crate::schema::nullable")]
    pub reason: Option<Reason>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Report {
    pub v: u8,
    pub document_id: Id,
    pub rev: u32,
    pub preset: Preset,
    pub target: Target,
    pub checks: Vec<Check>,
    pub errors: Vec<Finding>,
    pub warnings: Vec<Finding>,
    pub info: Vec<Finding>,
    #[serde(deserialize_with = "crate::schema::nullable")]
    pub score: Option<i64>,
    pub status: GateStatus,
}

static FALLBACK_CHECKS: [Check; 15] = [
    Check { rule: Rule::Fig001, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig002, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig003, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig004, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig005, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig006, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig007, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig008, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig009, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig010, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig011, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig012, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig013, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig014, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
    Check { rule: Rule::Fig015, status: CheckStatus::Incomplete, reason: Some(Reason::MissingEngine) },
];

impl Report {
    pub fn check(&self, r: Rule) -> &Check {
        let idx = r.number().saturating_sub(1);
        self.checks
            .get(idx)
            .filter(|c| c.rule == r)
            .or_else(|| self.checks.iter().find(|c| c.rule == r))
            .unwrap_or(&FALLBACK_CHECKS[idx])
    }
    pub fn all_findings(&self) -> impl Iterator<Item = &Finding> {
        self.errors.iter().chain(&self.warnings).chain(&self.info)
    }
    pub fn codes(&self, r: Rule) -> Vec<&str> {
        self.all_findings()
            .filter(|f| f.rule == r)
            .map(|f| f.code.as_str())
            .collect()
    }
    /// CLI exit code: 4 on blocking errors or incomplete checks, else 0.
    pub fn exit_code(&self) -> i32 {
        match self.status {
            GateStatus::Blocked | GateStatus::Incomplete => 4,
            _ => 0,
        }
    }
    /// Only pass, or review with explicit `allow_warnings`, may publish.
    pub fn may_publish(&self, allow_warnings: bool) -> bool {
        self.status == GateStatus::Pass || (self.status == GateStatus::Review && allow_warnings)
    }
}

// ---------------------------------------------------------------------------------------------
// Injected engines
// ---------------------------------------------------------------------------------------------

/// Glyph coverage after Arimo + STIX Two Math fallback (FIG-002).
pub trait GlyphCoverage {
    fn missing_glyphs(&self, text: &str, bold: bool, italic: bool) -> Vec<char>;
}

/// Rendered sub-box fraction (`0..=1` of the SVG viewport) and native pixel size for an
/// `<image>` inside an `osi.panel.svg-raster/1` linked SVG (`P1-FS-4`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct EmbeddedRasterBox {
    pub px: [u32; 2],
    pub frac_w: f64,
    pub frac_h: f64,
}

/// Text, color, stroke, and embedded-raster metadata found inside a linked SVG rendition
/// (`FIG-001`, `FIG-002`, `FIG-003`, `FIG-004`, `FIG-008`), at the rendition's native size.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct LinkedArt {
    pub min_font_pt: Option<f64>,
    pub families: Vec<String>,
    pub missing_glyphs: usize,
    pub colors: Vec<HexColor>,
    pub min_stroke_pt: Option<f64>,
    pub embedded_rasters: Vec<[u32; 2]>,
    pub embedded_raster_boxes: Vec<EmbeddedRasterBox>,
}

pub trait LinkedArtInspector {
    fn inspect(&self, media: &HashHex) -> Option<LinkedArt>;
}

/// Local, granted source-file hashing and cache verification (FIG-011).
pub trait SourceResolver {
    fn source(&self, selector: &Selector) -> SourceObservation;
    fn media(&self, sha256: &HashHex) -> MediaObservation;
}

/// FIG-013 finding from the full local manuscript scanner.
#[derive(Debug, Clone, PartialEq)]
pub struct ScanFinding {
    pub seam: bool,
    pub node_ids: Vec<Id>,
    pub score: f64,
}

/// Full Pixelogy-compatible scanner (exact, crop and dihedral duplication + seams).
pub trait DuplicationScanner {
    fn scan(&self, panels: &[(Id, HashHex)]) -> Vec<ScanFinding>;
    /// Whether this scanner also performs intra-panel splice/seam screening (FIG-013 scope honesty).
    fn supports_seam_detection(&self) -> bool {
        true
    }
    /// Number of panels that could not be read or decoded during screening (`P0-FS-3`).
    fn unverified_panels(&self, _panels: &[(Id, HashHex)]) -> usize {
        0
    }
}

/// Measured encoded output for FIG-014.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct EncodedOutput {
    pub bytes: u64,
    /// Actual DPI that succeeded (raster), for STEPPED_DOWN.
    pub dpi: Option<u32>,
    /// All format checks (lossless, no foreignObject/remote, editable text, credits) passed.
    pub format_ok: bool,
}

/// Everything the auditor may consult besides the document.
#[derive(Default)]
pub struct AuditInputs<'a> {
    pub rev: u32,
    /// Must report `is_shaped()` for FIG-005 / text OUTSIDE checks to be complete.
    pub text_metrics: Option<&'a dyn TextMetrics>,
    pub glyphs: Option<&'a dyn GlyphCoverage>,
    pub linked_art: Option<&'a dyn LinkedArtInspector>,
    pub sources: Option<&'a dyn SourceResolver>,
    pub scanner: Option<&'a dyn DuplicationScanner>,
    pub encoded: Option<EncodedOutput>,
    /// Document was opened from a portable bundle with intact snapshots.
    pub portable_snapshot: bool,
}

// ---------------------------------------------------------------------------------------------
// Engine
// ---------------------------------------------------------------------------------------------

const EPS: f64 = 1e-9;
fn lt(a: f64, b: f64) -> bool {
    a < b - EPS * b.abs().max(1.0)
}
fn gt(a: f64, b: f64) -> bool {
    a > b + EPS * b.abs().max(1.0)
}

struct Raw {
    rule: Rule,
    severity: Severity,
    code: &'static str,
    nodes: Vec<Id>,
    metrics: Vec<Metric>,
    fix: Option<FixAction>,
}

fn metric(
    name: &str,
    value: f64,
    unit: MetricUnit,
    relation: Relation,
    limit: Option<f64>,
) -> Metric {
    Metric {
        name: Id::new(name).expect("metric name"),
        value,
        unit,
        relation,
        limit,
    }
}

struct Ctx<'a> {
    /// Audited scene: the document, with symbols and repeats expanded.
    doc: &'a FigSmithDocV1,
    expansion: Option<&'a Expansion>,
    tree: SceneTree,
    geom: SceneGeometry,
    shaped: bool,
    inputs: &'a AuditInputs<'a>,
    target: Target,
    raw: Vec<Raw>,
    checks: BTreeMap<Rule, (CheckStatus, Option<Reason>)>,
    visible_set: BTreeSet<Id>,
}

impl<'a> Ctx<'a> {
    fn push(
        &mut self,
        rule: Rule,
        severity: Severity,
        code: &'static str,
        nodes: Vec<Id>,
        metrics: Vec<Metric>,
        fix: Option<FixAction>,
    ) {
        self.raw.push(Raw {
            rule,
            severity,
            code,
            nodes,
            metrics,
            fix,
        });
    }
    fn set(&mut self, rule: Rule, status: CheckStatus, reason: Option<Reason>) {
        self.checks.insert(rule, (status, reason));
    }
    fn incomplete(&mut self, rule: Rule, reason: Reason) {
        self.set(rule, CheckStatus::Incomplete, Some(reason));
    }
    fn visible(&self, nid: &Id) -> bool {
        self.visible_set.contains(nid)
    }
    fn editable(&self, nid: &Id) -> bool {
        !self.tree.effective_locked(self.doc, nid)
            && !self.expansion.is_some_and(|x| x.foreign.contains(nid))
    }
    /// Accumulated scale (product of the smallest pose magnifications up the chain).
    fn scale(&self, nid: &Id) -> f64 {
        chain_scale(self.doc, &self.tree, nid)
    }
    /// Page node to report for a node of the audited scene.
    fn page_id(&self, nid: &Id) -> Id {
        self.expansion.map_or(nid, |x| x.owner_of(nid)).clone()
    }
    /// Magnification along the node's own x and y axes.
    fn axis_scales(&self, nid: &Id) -> (f64, f64) {
        axis_scales(self.doc, &self.tree, &self.geom, nid)
    }
    /// True for a clip child, whose fill is never painted.
    fn is_mask(&self, nid: &Id) -> bool {
        match self.tree.parent.get(nid) {
            Some(ParentRef::Group(g)) => {
                matches!(&self.doc.nodes[g], SceneNode::Group(g) if g.clip_child_id.as_ref() == Some(nid))
            }
            _ => false,
        }
    }
    /// Page bounds of the clipping masks above a node, with the masking group.
    fn masks(&self, nid: &Id) -> Vec<(Id, BoxMm)> {
        let mut below = nid.clone();
        let mut out = Vec::new();
        for a in self.tree.ancestors(nid) {
            if let SceneNode::Group(g) = &self.doc.nodes[&a] {
                if let Some(c) = g.clip_child_id.as_ref().filter(|c| **c != below) {
                    if let Some(b) = self.geom.bounds.get(c) {
                        out.push((a.clone(), *b));
                    }
                }
            }
            below = a;
        }
        out
    }
    /// Page bounds after clipping masks; `None` when the node is masked out entirely.
    fn painted_bounds(&self, nid: &Id) -> Option<BoxMm> {
        let mut b = *self.geom.bounds.get(nid)?;
        for (_, m) in self.masks(nid) {
            b = clip_box(&b, &m)?;
        }
        Some(b)
    }
    /// True when this node and its ancestors use normal blend mode.
    fn normal_blend(&self, nid: &Id) -> bool {
        std::iter::once(nid.clone())
            .chain(self.tree.ancestors(nid))
            .all(|n| {
                self.doc.nodes[&n]
                    .blend_mode()
                    .is_none_or(|b| b == BlendMode::Normal)
            })
    }
    /// True when this node and its ancestors composite normally at full opacity.
    fn covers(&self, nid: &Id) -> bool {
        self.tree.effective_opacity(self.doc, nid) >= 1.0 && self.normal_blend(nid)
    }
    /// Page nodes a provenance record belongs to.
    fn source_nodes(&self, key: &Id) -> Vec<Id> {
        if self.doc.nodes.contains_key(key) {
            return vec![key.clone()];
        }
        self.doc
            .nodes
            .iter()
            .filter(|(_, n)| match n {
                SceneNode::LinkedPanel(p) => &p.source_id == key,
                SceneNode::Microplate(m) => m.source_id.as_ref() == Some(key),
                _ => false,
            })
            .map(|(k, _)| k.clone())
            .collect()
    }
    fn order(&self) -> Vec<Id> {
        self.tree.order.clone()
    }
    fn resolve(&self, p: &crate::schema::Paint) -> HexColor {
        self.doc.theme.resolve(p)
    }
    fn current_media(&self, nid: &Id) -> Option<&crate::schema::Evidence> {
        // Copies of a panel share the provenance record of the original.
        let key = match self.doc.nodes.get(nid) {
            Some(SceneNode::LinkedPanel(p)) => &p.source_id,
            _ => nid,
        };
        self.doc.provenance.get(key).and_then(|s| s.current())
    }
}

fn chain_scale(doc: &FigSmithDocV1, tree: &SceneTree, nid: &Id) -> f64 {
    let ancestors = tree.ancestors(nid);
    let all_uniform = std::iter::once(nid).chain(ancestors.iter()).all(|n| {
        doc.nodes
            .get(n)
            .and_then(|n| n.pose())
            .is_none_or(|p| p.is_uniform())
    });
    if all_uniform {
        let own = |n: &Id| {
            doc.nodes
                .get(n)
                .and_then(|n| n.pose())
                .map_or(1.0, |p| p.scale)
        };
        return ancestors.iter().fold(own(nid), |s, a| s * own(a));
    }
    let mut world = crate::spatial::Affine::IDENTITY;
    for a in ancestors.iter().rev() {
        if let Some(p) = doc.nodes.get(a).and_then(|n| n.pose()) {
            world = world.then_local(&crate::spatial::pose_affine(&p));
        }
    }
    if let Some(p) = doc.nodes.get(nid).and_then(|n| n.pose()) {
        world = world.then_local(&crate::spatial::pose_affine(&p));
    }
    world.singular_values().0
}

fn axis_scales(
    doc: &FigSmithDocV1,
    tree: &SceneTree,
    geom: &SceneGeometry,
    nid: &Id,
) -> (f64, f64) {
    let uniform = |n: &Id| {
        doc.nodes
            .get(n)
            .and_then(|n| n.pose())
            .is_none_or(|p| p.is_uniform())
    };
    match geom.world.get(nid) {
        Some(m) if !(uniform(nid) && tree.ancestors(nid).iter().all(uniform)) => {
            (m.a.hypot(m.b), m.c.hypot(m.d))
        }
        _ => {
            let s = chain_scale(doc, tree, nid);
            (s, s)
        }
    }
}

fn clip_box(a: &BoxMm, b: &BoxMm) -> Option<BoxMm> {
    let (x, y) = (a.x.max(b.x), a.y.max(b.y));
    let (w, h) = (a.max_x().min(b.max_x()) - x, a.max_y().min(b.max_y()) - y);
    (w > 0.0 && h > 0.0).then_some(BoxMm { x, y, w, h })
}

/// Visible fraction of the artwork along each axis.
fn crop_of(p: &LinkedPanelNode) -> (f64, f64) {
    p.crop_rect.map_or((1.0, 1.0), |c| (c.w, c.h))
}

/// What the fill of a closed shape actually paints.
#[derive(Default)]
struct PaintedFill {
    /// Color that identifies a category; gradients encode none.
    category: Option<HexColor>,
    /// Every color that may be visible.
    colors: Vec<HexColor>,
    /// Hides whatever lies below it.
    opaque: bool,
}

fn painted_fill(theme: &Theme, n: &SceneNode) -> PaintedFill {
    let (fill, gradient, pattern) = match n {
        SceneNode::Shape(s) if !matches!(s.kind, ShapeKind::Line | ShapeKind::Bracket) => {
            (&s.fill, &s.fill_gradient, &s.fill_pattern)
        }
        SceneNode::VectorPath(v) => (&v.fill, &v.fill_gradient, &v.fill_pattern),
        _ => return PaintedFill::default(),
    };
    if let Some(p) = pattern {
        let ink = theme.resolve(&p.color);
        let ground = p.background.iter().flatten().map(|b| theme.resolve(b));
        let colors: Vec<HexColor> = std::iter::once(ink.clone()).chain(ground).collect();
        PaintedFill {
            category: Some(ink),
            opaque: colors.len() > 1,
            colors,
        }
    } else if let Some(g) = gradient {
        let visible = |o: Option<f64>| o.unwrap_or(1.0) > 0.0;
        PaintedFill {
            category: None,
            colors: g
                .stops()
                .iter()
                .filter(|s| visible(s.opacity))
                .map(|s| theme.resolve(&s.color))
                .collect(),
            opaque: g.stops().iter().all(|s| s.opacity.unwrap_or(1.0) >= 1.0),
        }
    } else if let Some(f) = fill {
        let h = theme.resolve(f);
        PaintedFill {
            category: Some(h.clone()),
            colors: vec![h],
            opaque: true,
        }
    } else {
        PaintedFill::default()
    }
}

/// Run the full audit for an exact target.
pub fn audit(
    doc: &FigSmithDocV1,
    target: Target,
    inputs: &AuditInputs<'_>,
) -> Result<Report, Failure> {
    let tree = crate::schema::validate(doc)?;
    let heuristic = HeuristicTextMetrics::default();
    let (metrics, shaped): (&dyn TextMetrics, bool) = match inputs.text_metrics {
        Some(m) => (m, m.is_shaped()),
        None => (&heuristic, false),
    };
    let mut geom = SceneGeometry::build(doc, &tree, metrics);
    let expanded = geom.expanded.take();
    let (doc, tree, geom, expansion) = match &expanded {
        Some(x) => (
            &x.scene.doc,
            x.tree.clone(),
            x.geom.clone(),
            Some(&x.scene),
        ),
        None => (doc, tree, geom, None),
    };
    let visible_set: BTreeSet<Id> = tree
        .order
        .iter()
        .filter(|n| tree.effective_visible(doc, n))
        .cloned()
        .collect();
    let mut cx = Ctx {
        doc,
        expansion,
        tree,
        geom,
        shaped,
        inputs,
        target,
        raw: Vec::new(),
        checks: BTreeMap::new(),
        visible_set,
    };
    fig001(&mut cx);
    fig002(&mut cx);
    fig003(&mut cx);
    fig004(&mut cx);
    fig005(&mut cx);
    fig006(&mut cx);
    fig007(&mut cx);
    fig008(&mut cx);
    fig009(&mut cx);
    fig010(&mut cx);
    fig011(&mut cx);
    fig012(&mut cx);
    fig013(&mut cx);
    fig014(&mut cx);
    fig015(&mut cx);
    Ok(finish(cx))
}

fn finish(mut cx: Ctx<'_>) -> Report {
    // Instances report the page node users can select.
    if cx.expansion.is_some() {
        let mut raw = std::mem::take(&mut cx.raw);
        for r in &mut raw {
            for n in &mut r.nodes {
                *n = cx.page_id(n);
            }
        }
        cx.raw = raw;
    }
    // Merge: one finding per rule/code/unique sorted node set; keep worst metric per name.
    type MergeKey = (Rule, &'static str, Vec<String>);
    type MergeVal = (
        Severity,
        BTreeMap<String, Metric>,
        Option<FixAction>,
        Vec<Id>,
    );
    let mut merged: BTreeMap<MergeKey, MergeVal> = BTreeMap::new();
    for r in cx.raw {
        let mut nodes = r.nodes.clone();
        nodes.sort_by(|a, b| a.as_str().as_bytes().cmp(b.as_str().as_bytes()));
        nodes.dedup();
        let key = (
            r.rule,
            r.code,
            nodes
                .iter()
                .map(|n| n.as_str().to_owned())
                .collect::<Vec<_>>(),
        );
        let e = merged
            .entry(key)
            .or_insert((r.severity, BTreeMap::new(), r.fix, nodes));
        if r.severity < e.0 {
            e.0 = r.severity;
        }
        for m in r.metrics {
            let worse = match e.1.get(m.name.as_str()) {
                None => true,
                Some(old) => match m.relation {
                    Relation::Lt => m.value < old.value,
                    Relation::Gt => m.value > old.value,
                    _ => false,
                },
            };
            if worse {
                e.1.insert(m.name.as_str().to_owned(), m);
            }
        }
    }
    let mut errors = Vec::new();
    let mut warnings = Vec::new();
    let mut info = Vec::new();
    for ((rule, code, _), (sev, metrics, fix, nodes)) in merged {
        let bounds = nodes
            .iter()
            .filter_map(|n| cx.geom.bounds.get(n).copied())
            .reduce(|a, b| a.union(&b))
            .map(|b| BoxMm {
                x: round_dp(b.x, 3),
                y: round_dp(b.y, 3),
                w: round_dp(b.w, 3),
                h: round_dp(b.h, 3),
            });
        let f = Finding {
            rule,
            severity: sev,
            code: Id::new(code).expect("code"),
            node_ids: nodes,
            bounds_mm: bounds,
            metrics: metrics
                .into_values()
                .map(|mut m| {
                    m.value = round_dp(m.value, 6);
                    m.limit = m.limit.map(|l| round_dp(l, 6));
                    m
                })
                .collect(),
            fix: fix.map(|a| Fix {
                id: Id::new("pending").expect("id"),
                action: a,
            }),
            remediation: None,
        };
        match sev {
            Severity::Error => errors.push(f),
            Severity::Warning => warnings.push(f),
            Severity::Info => info.push(f),
        }
    }
    // BTreeMap order already sorts by rule, code, node tuple (byte order of ASCII IDs).
    let mut ordinal = 0usize;
    for f in errors
        .iter_mut()
        .chain(warnings.iter_mut())
        .chain(info.iter_mut())
    {
        ordinal += 1;
        if let Some(fix) = &mut f.fix {
            fix.id = Id::new(format!("fix-{:03}-{}", f.rule.number(), ordinal)).expect("fix id");
        }
        f.remediation = Some(remediation_hint_for_finding(
            cx.doc,
            &cx.tree,
            &cx.geom,
            cx.target,
            f,
        ));
    }
    let checks: Vec<Check> = Rule::ALL
        .iter()
        .map(|r| {
            let (status, reason) = cx
                .checks
                .get(r)
                .copied()
                .unwrap_or((CheckStatus::Complete, None));
            Check {
                rule: *r,
                status,
                reason: if status == CheckStatus::Incomplete {
                    reason.or(Some(Reason::Pending))
                } else {
                    None
                },
            }
        })
        .collect();
    let any_incomplete = checks.iter().any(|c| c.status == CheckStatus::Incomplete);
    let status = if !errors.is_empty() {
        GateStatus::Blocked
    } else if any_incomplete {
        GateStatus::Incomplete
    } else if !warnings.is_empty() {
        GateStatus::Review
    } else {
        GateStatus::Pass
    };
    let score = if any_incomplete {
        None
    } else {
        Some((100 - 10 * errors.len() as i64 - 2 * warnings.len() as i64).max(0))
    };
    Report {
        v: 1,
        document_id: cx.doc.document_id.clone(),
        rev: cx.inputs.rev,
        preset: cx.doc.journal_preset,
        target: cx.target,
        checks,
        errors,
        warnings,
        info,
        score,
        status,
    }
}

fn mark_applicable(cx: &mut Ctx<'_>, rule: Rule, applicable: bool) {
    if !applicable {
        cx.set(rule, CheckStatus::NotApplicable, None);
    } else if !cx.checks.contains_key(&rule) {
        cx.set(rule, CheckStatus::Complete, None);
    }
}

fn linked_svg_panels(cx: &Ctx<'_>) -> Vec<(Id, HashHex, f64)> {
    let mut out = Vec::new();
    for nid in cx.order() {
        if let SceneNode::LinkedPanel(p) = &cx.doc.nodes[&nid] {
            let Some(src) = cx.doc.provenance.get(&p.source_id) else {
                continue;
            };
            let Some(ev) = src.current() else { continue };
            if ev.media.mime == Mime::Svg && cx.visible(&nid) {
                let (cw, ch) = crop_of(p);
                let fit = (p.width_mm / (src.render.width_mm * cw))
                    .min(p.height_mm / (src.render.height_mm * ch));
                out.push((nid.clone(), ev.media.sha256.clone(), fit * cx.scale(&nid)));
            }
        }
    }
    out
}

fn type_check(cx: &mut Ctx<'_>, rule: Rule, nid: &Id, eff: f64, editable: bool) {
    let min = cx.doc.spec().min_font_pt;
    let fix = if editable && eff > 0.0 {
        Some(FixAction::FontFloor)
    } else {
        None
    };
    if lt(eff, min) {
        cx.push(
            rule,
            Severity::Error,
            "SMALL_TYPE",
            vec![nid.clone()],
            vec![metric(
                "effectivePt",
                eff,
                MetricUnit::Pt,
                Relation::Lt,
                Some(min),
            )],
            fix,
        );
    } else if lt(eff, min + 1.0) {
        cx.push(
            rule,
            Severity::Warning,
            "NEAR_FLOOR",
            vec![nid.clone()],
            vec![metric(
                "effectivePt",
                eff,
                MetricUnit::Pt,
                Relation::Lt,
                Some(min + 1.0),
            )],
            fix,
        );
    }
}

/// FIG-001 effective print type size.
fn fig001(cx: &mut Ctx<'_>) {
    let mut any = false;
    for nid in cx.order() {
        if !cx.visible(&nid) {
            continue;
        }
        let s = cx.scale(&nid);
        let editable = cx.editable(&nid);
        match &cx.doc.nodes[&nid] {
            SceneNode::Text(t) => {
                any = true;
                type_check(cx, Rule::Fig001, &nid, t.font_pt * s, editable);
            }
            SceneNode::Group(g) if g.panel.is_some() => {
                any = true;
                let pt = g.panel.as_ref().map(|p| p.label_pt).unwrap_or(0.0);
                type_check(cx, Rule::Fig001, &nid, pt * s, editable);
            }
            SceneNode::ScaleBar(b) => {
                any = true;
                let ps = cx.scale(&b.panel_id);
                type_check(cx, Rule::Fig001, &nid, b.font_pt * ps, editable);
            }
            SceneNode::DataPlot(dp) => {
                any = true;
                type_check(
                    cx,
                    Rule::Fig001,
                    &nid,
                    dp.effective_font_size_pt() * s,
                    editable,
                );
            }
            _ => {}
        }
    }
    let svgs = linked_svg_panels(cx);
    if !svgs.is_empty() {
        any = true;
        match cx.inputs.linked_art {
            None => cx.incomplete(Rule::Fig001, Reason::MissingEngine),
            Some(insp) => {
                for (nid, sha, k) in svgs {
                    match insp.inspect(&sha) {
                        Some(art) => {
                            if let Some(pt) = art.min_font_pt {
                                type_check(cx, Rule::Fig001, &nid, pt * k, false);
                            }
                        }
                        None => cx.incomplete(Rule::Fig001, Reason::MissingSource),
                    }
                }
            }
        }
    }
    mark_applicable(cx, Rule::Fig001, any);
}

const PORTABLE_FAMILIES: [&str; 8] = [
    "arimo",
    "arial",
    "helvetica",
    "liberation sans",
    "stix two math",
    "symbol",
    "times",
    "times new roman",
];

/// FIG-002 glyph coverage / portable families.
fn fig002(cx: &mut Ctx<'_>) {
    let texts: Vec<(Id, TextNode)> = cx
        .order()
        .into_iter()
        .filter(|n| cx.visible(n))
        .filter_map(|n| match &cx.doc.nodes[&n] {
            SceneNode::Text(t) => Some((n.clone(), t.clone())),
            _ => None,
        })
        .collect();
    let svgs = linked_svg_panels(cx);
    if texts.is_empty() && svgs.is_empty() {
        return mark_applicable(cx, Rule::Fig002, false);
    }
    for (nid, t) in &texts {
        let portable = |f: &str| PORTABLE_FAMILIES.contains(&f.trim().to_ascii_lowercase().as_str());
        if t.font_family.as_deref().is_some_and(|f| !portable(f)) {
            cx.push(
                Rule::Fig002,
                Severity::Warning,
                "FAMILY",
                vec![nid.clone()],
                vec![metric(
                    "nonportableFamilies",
                    1.0,
                    MetricUnit::Count,
                    Relation::Gt,
                    Some(0.0),
                )],
                None,
            );
        }
    }
    match cx.inputs.glyphs {
        None if !texts.is_empty() => cx.incomplete(Rule::Fig002, Reason::MissingEngine),
        None => {}
        Some(g) => {
            for (nid, t) in &texts {
                let missing: usize = t
                    .runs
                    .iter()
                    .map(|r| g.missing_glyphs(&r.text, r.bold, r.italic).len())
                    .sum();
                if missing > 0 {
                    cx.push(
                        Rule::Fig002,
                        Severity::Error,
                        "MISSING_GLYPH",
                        vec![nid.clone()],
                        vec![metric(
                            "missingGlyphs",
                            missing as f64,
                            MetricUnit::Count,
                            Relation::Gt,
                            Some(0.0),
                        )],
                        None,
                    );
                }
            }
        }
    }
    if !svgs.is_empty() {
        match cx.inputs.linked_art {
            None => cx.incomplete(Rule::Fig002, Reason::MissingEngine),
            Some(insp) => {
                for (nid, sha, _) in svgs {
                    let Some(art) = insp.inspect(&sha) else {
                        cx.incomplete(Rule::Fig002, Reason::MissingSource);
                        continue;
                    };
                    if art.missing_glyphs > 0 {
                        cx.push(
                            Rule::Fig002,
                            Severity::Error,
                            "MISSING_GLYPH",
                            vec![nid.clone()],
                            vec![metric(
                                "missingGlyphs",
                                art.missing_glyphs as f64,
                                MetricUnit::Count,
                                Relation::Gt,
                                Some(0.0),
                            )],
                            None,
                        );
                    }
                    let bad = art
                        .families
                        .iter()
                        .filter(|f| {
                            !PORTABLE_FAMILIES.contains(&f.trim().to_ascii_lowercase().as_str())
                        })
                        .count();
                    if bad > 0 {
                        cx.push(
                            Rule::Fig002,
                            Severity::Warning,
                            "FAMILY",
                            vec![nid.clone()],
                            vec![metric(
                                "nonportableFamilies",
                                bad as f64,
                                MetricUnit::Count,
                                Relation::Gt,
                                Some(0.0),
                            )],
                            None,
                        );
                    }
                }
            }
        }
    }
    mark_applicable(cx, Rule::Fig002, true);
}

/// Effective DPI of a raster panel along its image axes.
pub fn raster_dpi(px: [u32; 2], world_w_mm: f64, world_h_mm: f64) -> (f64, f64) {
    (
        px[0] as f64 * 25.4 / world_w_mm,
        px[1] as f64 * 25.4 / world_h_mm,
    )
}

fn check_raster_box_dpi_and_stretch(
    cx: &mut Ctx<'_>,
    nid: &Id,
    px: [u32; 2],
    world_w_mm: f64,
    world_h_mm: f64,
    modality: Modality,
    editable_isotropic: bool,
) {
    let spec = cx.doc.spec();
    let valid_inputs = px[0] > 0
        && px[1] > 0
        && world_w_mm.is_finite()
        && world_w_mm > 0.0
        && world_h_mm.is_finite()
        && world_h_mm > 0.0;
    if !valid_inputs {
        cx.push(
            Rule::Fig003,
            Severity::Error,
            "LOW_DPI",
            vec![nid.clone()],
            vec![metric(
                "dpi",
                0.0,
                MetricUnit::Dpi,
                Relation::Lt,
                Some(spec.min_dpi as f64),
            )],
            None,
        );
        return;
    }
    let (dx, dy) = raster_dpi(px, world_w_mm, world_h_mm);
    if !dx.is_finite() || !dy.is_finite() || dx <= 0.0 || dy <= 0.0 {
        cx.push(
            Rule::Fig003,
            Severity::Error,
            "LOW_DPI",
            vec![nid.clone()],
            vec![metric(
                "dpi",
                0.0,
                MetricUnit::Dpi,
                Relation::Lt,
                Some(spec.min_dpi as f64),
            )],
            None,
        );
        return;
    }
    let dmin = dx.min(dy);
    if lt(dmin, spec.min_dpi as f64) {
        cx.push(
            Rule::Fig003,
            Severity::Error,
            "LOW_DPI",
            vec![nid.clone()],
            vec![metric(
                "dpi",
                dmin,
                MetricUnit::Dpi,
                Relation::Lt,
                Some(spec.min_dpi as f64),
            )],
            None,
        );
    }
    let stretch = (dx / dy - 1.0).abs();
    if !stretch.is_finite() || gt(stretch, 0.02) {
        cx.push(
            Rule::Fig003,
            Severity::Error,
            "STRETCH",
            vec![nid.clone()],
            vec![metric(
                "stretch",
                if stretch.is_finite() { stretch } else { 1.0 },
                MetricUnit::Ratio,
                Relation::Gt,
                Some(0.02),
            )],
            if editable_isotropic {
                Some(FixAction::Isotropic)
            } else {
                None
            },
        );
    }
    if cx.doc.journal_preset == Preset::PlosPace && gt(dx.max(dy), 600.0) {
        cx.push(
            Rule::Fig003,
            Severity::Error,
            "PLOS_HIGH",
            vec![nid.clone()],
            vec![metric(
                "dpi",
                dx.max(dy),
                MetricUnit::Dpi,
                Relation::Gt,
                Some(600.0),
            )],
            None,
        );
    }
    if modality == Modality::Plot && lt(dmin, 600.0) {
        cx.push(
            Rule::Fig003,
            Severity::Warning,
            "LINE_DPI",
            vec![nid.clone()],
            vec![metric(
                "dpi",
                dmin,
                MetricUnit::Dpi,
                Relation::Lt,
                Some(600.0),
            )],
            None,
        );
    }
}

/// FIG-003 embedded raster DPI and aspect (`P1-FS-2`, `P1-FS-4`).
fn fig003(cx: &mut Ctx<'_>) {
    let mut any = false;
    for nid in cx.order() {
        let SceneNode::LinkedPanel(p) = &cx.doc.nodes[&nid] else {
            continue;
        };
        if !cx.visible(&nid) {
            continue;
        }
        let Some(ev) = cx.current_media(&nid).cloned() else {
            continue;
        };
        if ev.media.mime != Mime::Png {
            continue;
        }
        any = true;
        let Some(px) = ev.media.native_px else {
            cx.incomplete(Rule::Fig003, Reason::MissingSource);
            continue;
        };
        let (sx, sy) = cx.axis_scales(&nid);
        let (cw, ch) = crop_of(p);
        let valid_geom = sx.is_finite()
            && sx > 0.0
            && sy.is_finite()
            && sy > 0.0
            && cw.is_finite()
            && cw > 0.0
            && ch.is_finite()
            && ch > 0.0
            && p.width_mm.is_finite()
            && p.width_mm > 0.0
            && p.height_mm.is_finite()
            && p.height_mm > 0.0;
        let (world_w, world_h) = if valid_geom {
            (p.width_mm * sx / cw, p.height_mm * sy / ch)
        } else {
            (0.0, 0.0)
        };
        let editable = cx.editable(&nid);
        check_raster_box_dpi_and_stretch(cx, &nid, px, world_w, world_h, ev.modality, editable);
    }
    // Also audit embedded rasters inside `osi.panel.svg-raster/1` linked SVGs (e.g. FlowCyto density plots).
    // If linked SVGs exist and cannot be inspected, mark FIG-003 Incomplete (`P1-FS-4`).
    let linked_svgs = linked_svg_panels(cx);
    if !linked_svgs.is_empty() {
        match cx.inputs.linked_art {
            None => {
                any = true;
                cx.incomplete(Rule::Fig003, Reason::MissingEngine);
            }
            Some(insp) => {
                for (nid, sha, _) in linked_svgs {
                    let SceneNode::LinkedPanel(p) = &cx.doc.nodes[&nid] else {
                        continue;
                    };
                    let Some(art) = insp.inspect(&sha) else {
                        any = true;
                        cx.incomplete(Rule::Fig003, Reason::MissingSource);
                        continue;
                    };
                    if art.embedded_rasters.is_empty() && art.embedded_raster_boxes.is_empty() {
                        continue;
                    }
                    any = true;
                    let (sx, sy) = cx.axis_scales(&nid);
                    let (cw, ch) = crop_of(p);
                    let valid_geom = sx.is_finite()
                        && sx > 0.0
                        && sy.is_finite()
                        && sy > 0.0
                        && cw.is_finite()
                        && cw > 0.0
                        && ch.is_finite()
                        && ch > 0.0
                        && p.width_mm.is_finite()
                        && p.width_mm > 0.0
                        && p.height_mm.is_finite()
                        && p.height_mm > 0.0;
                    let modality = cx
                        .current_media(&nid)
                        .map(|e| e.modality)
                        .unwrap_or(Modality::Other);
                    let boxes: Vec<EmbeddedRasterBox> = if !art.embedded_raster_boxes.is_empty() {
                        art.embedded_raster_boxes
                    } else {
                        art.embedded_rasters
                            .into_iter()
                            .map(|px| EmbeddedRasterBox {
                                px,
                                frac_w: 1.0,
                                frac_h: 1.0,
                            })
                            .collect()
                    };
                    for eb in boxes {
                        let fw = if eb.frac_w.is_finite() && eb.frac_w > 0.0 {
                            eb.frac_w
                        } else {
                            0.0
                        };
                        let fh = if eb.frac_h.is_finite() && eb.frac_h > 0.0 {
                            eb.frac_h
                        } else {
                            0.0
                        };
                        let (world_w, world_h) = if valid_geom && fw > 0.0 && fh > 0.0 {
                            (p.width_mm * fw * sx / cw, p.height_mm * fh * sy / ch)
                        } else {
                            (0.0, 0.0)
                        };
                        check_raster_box_dpi_and_stretch(
                            cx, &nid, eb.px, world_w, world_h, modality, false,
                        );
                    }
                }
            }
        }
    }
    mark_applicable(cx, Rule::Fig003, any);
}

fn is_neutral_gray(h: &HexColor) -> bool {
    let [r, g, b] = h.rgb8();
    let max_c = r.max(g).max(b);
    let min_c = r.min(g).min(b);
    max_c.saturating_sub(min_c) <= 18
}

/// Structural border/divider/leader-line strokes use black, stone, or desaturated slate grays
/// (e.g. `#64748B`, `#94A3B8`, `#CBD5E1`, chroma `<= 45`), whereas categorical stroke series use
/// saturated hues (`P2-FS-6`).
fn is_achromatic_stroke(h: &HexColor) -> bool {
    let [r, g, b] = h.rgb8();
    let max_c = r.max(g).max(b);
    let min_c = r.min(g).min(b);
    max_c.saturating_sub(min_c) <= 45
}

fn lab(h: &HexColor, mode: Option<CvdMode>) -> [f64; 3] {
    let lin = hex_to_linear(h);
    linear_to_lab(match mode {
        Some(m) => simulate_linear(lin, m),
        None => lin,
    })
}

fn plate_grid(format: u32) -> (usize, usize) {
    match format {
        6 => (2, 3),
        12 => (3, 4),
        24 => (4, 6),
        48 => (6, 8),
        96 => (8, 12),
        _ => (16, 24),
    }
}

/// FIG-004 CVD-safe categorical colors and independent red/green adjacency
/// (Astra 6.3 binding semantic scope: shared categorical encodings + cross-panel legends,
/// isolated structural membrane/DNA encodings with internal DNA strand check, and verified
/// OKLab continuous microplate ramp exemption within ±1 RGB unit per channel).
fn fig004(cx: &mut Ctx<'_>) {
    use crate::schema::{MicroplateColorEncoding, WellStatus};

    let sev = if cx.doc.journal_preset.strict_color() {
        Severity::Error
    } else {
        Severity::Warning
    };

    // Encoding group key -> (color -> set of node IDs using it within that encoding).
    let mut encodings: BTreeMap<String, BTreeMap<HexColor, BTreeSet<Id>>> = BTreeMap::new();
    let mut record = |group_key: &str, hex: HexColor, nid: &Id| {
        encodings
            .entry(group_key.to_owned())
            .or_default()
            .entry(hex)
            .or_default()
            .insert(nid.clone());
    };

    // All visible colored nodes (for independent touching RED_GREEN checks) + global stroke RED_GREEN set.
    let mut all_fills: Vec<(Id, Vec<HexColor>)> = Vec::new();
    let mut stroke_rg_reds: BTreeSet<Id> = BTreeSet::new();
    let mut stroke_rg_greens: BTreeSet<Id> = BTreeSet::new();
    let mut plate_rg_nodes: Vec<Id> = Vec::new();
    let mut any_colored = false;

    for nid in cx.order() {
        if !cx.visible(&nid) {
            continue;
        }
        let theme = &cx.doc.theme;
        let mut node_fills: Vec<HexColor> = Vec::new();
        match &cx.doc.nodes[&nid] {
            n @ SceneNode::Shape(s) if !cx.is_mask(&nid) => {
                let f = painted_fill(theme, n);
                let stroke_only = f.colors.is_empty();
                if let Some(h) = f.category {
                    record("categorical", h, &nid);
                }
                node_fills.extend(f.colors);
                if s.stroke_pt > 0.0 {
                    let stroke_group = format!("stroke:shape:{:?}", s.kind);
                    for st in s
                        .stroke
                        .iter()
                        .chain(s.extra_strokes.iter().flatten().map(|e| &e.stroke))
                    {
                        let h = theme.resolve(st);
                        if is_red(&h) {
                            stroke_rg_reds.insert(nid.clone());
                        }
                        if is_green(&h) {
                            stroke_rg_greens.insert(nid.clone());
                        }
                        if stroke_only && !is_achromatic_stroke(&h) {
                            record(&stroke_group, h.clone(), &nid);
                        }
                        node_fills.push(h);
                    }
                }
            }
            n @ SceneNode::VectorPath(vp) if !cx.is_mask(&nid) => {
                let f = painted_fill(theme, n);
                let stroke_only = f.colors.is_empty();
                if let Some(h) = f.category {
                    record("categorical", h, &nid);
                }
                node_fills.extend(f.colors);
                if vp.stroke_pt > 0.0 {
                    for st in vp
                        .stroke
                        .iter()
                        .chain(vp.extra_strokes.iter().flatten().map(|e| &e.stroke))
                    {
                        let h = theme.resolve(st);
                        if is_red(&h) {
                            stroke_rg_reds.insert(nid.clone());
                        }
                        if is_green(&h) {
                            stroke_rg_greens.insert(nid.clone());
                        }
                        if stroke_only && !is_achromatic_stroke(&h) {
                            record("stroke:vector_path", h.clone(), &nid);
                        }
                        node_fills.push(h);
                    }
                }
            }
            SceneNode::Connector(c) if c.stroke_pt > 0.0 => {
                let h = theme.resolve(&c.stroke);
                if is_red(&h) {
                    stroke_rg_reds.insert(nid.clone());
                }
                if is_green(&h) {
                    stroke_rg_greens.insert(nid.clone());
                }
                if !is_achromatic_stroke(&h) {
                    let conn_group = format!("stroke:connector:{:?}", c.kind);
                    record(&conn_group, h.clone(), &nid);
                }
                node_fills.push(h);
            }
            SceneNode::Labware(l) => {
                let h = theme.resolve(&l.liquid);
                record("categorical", h.clone(), &nid);
                node_fills.push(h);
            }
            SceneNode::Membrane(m) => {
                // Structural membrane head belongs to its own single-color encoding:
                // exempt from cross-node COLOR_PAIR, still checked for touching RED_GREEN.
                let h = theme.resolve(&m.head);
                node_fills.push(h);
            }
            SceneNode::Dna(d) => {
                // Compare the two B-DNA strands internally in their own structural encoding.
                let dna_key = format!("dna:{nid}");
                for p in &d.strands {
                    let h = theme.resolve(p);
                    record(&dna_key, h.clone(), &nid);
                    node_fills.push(h);
                }
            }
            SceneNode::Microplate(m) => {
                let valid_ramp = if m.color_encoding == Some(MicroplateColorEncoding::Continuous) {
                    m.color_ramp.as_ref().and_then(|r| {
                        let mn = r.min.unwrap_or(0.0);
                        let mx = r.max.unwrap_or(1.0);
                        (mn.is_finite() && mx.is_finite() && mn < mx).then_some((r, mn, mx))
                    })
                } else {
                    None
                };

                let mut resolved_wells: Vec<Option<HexColor>> = Vec::with_capacity(m.wells.len());
                for w in &m.wells {
                    let resolved = match (&w.fill, w.status) {
                        (Some(f), _) => Some(theme.resolve(f)),
                        (None, WellStatus::Ok) => Some(theme.slots[0].clone()),
                        _ => None,
                    };
                    if let Some(h) = &resolved {
                        node_fills.push(h.clone());
                        let exempt_continuous = match (valid_ramp, w.status, w.value) {
                            (Some((ramp, mn, mx)), WellStatus::Ok, Some(v)) => {
                                let t = ((v - mn) / (mx - mn)).clamp(0.0, 1.0);
                                let expected = oklab_lerp_hex(&ramp.low, &ramp.high, t);
                                within_rgb_tolerance(h, &expected, 1)
                            }
                            _ => false,
                        };
                        if !exempt_continuous {
                            // Categorical well, discrete status class with explicit fill,
                            // or falsely declared continuous well deviating >1 RGB unit from ramp.
                            record("categorical", h.clone(), &nid);
                        }
                    }
                    resolved_wells.push(resolved);
                }

                // Independent 4-connected adjacent-well RED_GREEN check (even on continuous plates).
                let (rows, cols) = plate_grid(m.format);
                let mut hit = false;
                for r in 0..rows {
                    for c in 0..cols {
                        let k = r * cols + c;
                        let Some(Some(x)) = resolved_wells.get(k) else {
                            continue;
                        };
                        for nb in [
                            (c + 1 < cols).then(|| k + 1),
                            (r + 1 < rows).then(|| k + cols),
                        ]
                        .into_iter()
                        .flatten()
                        {
                            if let Some(Some(y)) = resolved_wells.get(nb) {
                                if (is_red(x) && is_green(y)) || (is_green(x) && is_red(y)) {
                                    hit = true;
                                }
                            }
                        }
                    }
                }
                if hit {
                    plate_rg_nodes.push(nid.clone());
                }
            }
            SceneNode::DataPlot(dp) => {
                let plot_key = format!("data_plot:{nid}");
                let white = HexColor::from_rgb8([255, 255, 255]);
                for s in &dp.series {
                    let Ok(h) = HexColor::new(s.color.to_ascii_uppercase()) else {
                        continue;
                    };
                    any_colored = true;
                    let cr = contrast_ratio(&h, &white);
                    if lt(cr, 1.5) {
                        cx.push(
                            Rule::Fig004,
                            sev,
                            "LOW_CONTRAST",
                            vec![nid.clone()],
                            vec![metric(
                                "contrast",
                                cr,
                                MetricUnit::Ratio,
                                Relation::Lt,
                                Some(1.5),
                            )],
                            None,
                        );
                    }
                    if !is_neutral_gray(&h) {
                        record(&plot_key, h.clone(), &nid);
                        node_fills.push(h);
                    }
                }
            }
            _ => {}
        }

        if !node_fills.is_empty() {
            any_colored = true;
            node_fills.sort();
            node_fills.dedup();
            all_fills.push((nid.clone(), node_fills));
        }
    }

    // Recursively audit colors inside linked SVG panels (`P0-FS-3`).
    // Never mark FIG-004 `not_applicable` when linked SVG panels are present; if a linked SVG
    // cannot be inspected, mark FIG-004 `incomplete`.
    let linked_svgs = linked_svg_panels(cx);
    if !linked_svgs.is_empty() {
        any_colored = true;
        match cx.inputs.linked_art {
            None => cx.incomplete(Rule::Fig004, Reason::MissingEngine),
            Some(insp) => {
                for (nid, sha, _) in linked_svgs {
                    let Some(art) = insp.inspect(&sha) else {
                        cx.incomplete(Rule::Fig004, Reason::MissingSource);
                        continue;
                    };
                    let mut panel_colors: Vec<HexColor> = art
                        .colors
                        .into_iter()
                        .filter(|h| !is_neutral_gray(h))
                        .collect();
                    panel_colors.sort();
                    panel_colors.dedup();
                    if !panel_colors.is_empty() {
                        let key = format!("linked:{nid}");
                        for h in &panel_colors {
                            record(&key, h.clone(), &nid);
                        }
                        all_fills.push((nid.clone(), panel_colors));
                    }
                }
            }
        }
    }

    if !any_colored {
        return mark_applicable(cx, Rule::Fig004, false);
    }

    let gray = cx.doc.journal_preset.monochrome_check();
    let mut emitted_rg_sets: BTreeSet<Vec<Id>> = BTreeSet::new();

    for users in encodings.values() {
        let colors: Vec<HexColor> = users.keys().cloned().collect();
        for i in 0..colors.len() {
            for j in (i + 1)..colors.len() {
                let (a, b) = (&colors[i], &colors[j]);
                let nodes: Vec<Id> = users[a].union(&users[b]).cloned().collect();

                // Paired-legend RED_GREEN inside the same categorical encoding.
                if ((is_red(a) && is_green(b)) || (is_green(a) && is_red(b)))
                    && emitted_rg_sets.insert(nodes.clone())
                {
                    cx.push(Rule::Fig004, sev, "RED_GREEN", nodes.clone(), vec![], None);
                }

                let mut worst: Option<(f64, f64)> = None;
                for mode in [CvdMode::Protanopia, CvdMode::Deuteranopia] {
                    let de = ciede2000(lab(a, Some(mode)), lab(b, Some(mode)));
                    if lt(de, 12.0) && worst.map(|w| de < w.0).unwrap_or(true) {
                        worst = Some((de, 12.0));
                    }
                }
                if gray {
                    let de = ciede2000(
                        lab(a, Some(CvdMode::Grayscale)),
                        lab(b, Some(CvdMode::Grayscale)),
                    );
                    if lt(de, 8.0) && worst.map(|w| de < w.0).unwrap_or(true) {
                        worst = Some((de, 8.0));
                    }
                }
                if let Some((de, limit)) = worst {
                    cx.push(
                        Rule::Fig004,
                        sev,
                        "COLOR_PAIR",
                        nodes,
                        vec![metric(
                            "deltaE",
                            de,
                            MetricUnit::DeltaE,
                            Relation::Lt,
                            Some(limit),
                        )],
                        None,
                    );
                }
            }
        }
    }

    // Independent RED_GREEN adjacency between touching/overlapping colored nodes.
    let rg_nodes: Vec<(&Id, bool, bool, BoxMm)> = all_fills
        .iter()
        .filter_map(|(n, f)| {
            let (r, g) = (f.iter().any(is_red), f.iter().any(is_green));
            if !(r || g) {
                return None;
            }
            cx.painted_bounds(n).map(|b| (n, r, g, b))
        })
        .collect();
    let mut rg_pairs = Vec::new();
    for i in 0..rg_nodes.len() {
        for j in (i + 1)..rg_nodes.len() {
            let (na, ra, ga, ba) = &rg_nodes[i];
            let (nb, rb, gb, bb) = &rg_nodes[j];
            if ((*ra && *gb) || (*ga && *rb)) && ba.touches(bb) {
                let mut pair = vec![(*na).clone(), (*nb).clone()];
                pair.sort();
                if emitted_rg_sets.insert(pair.clone()) {
                    rg_pairs.push(pair);
                }
            }
        }
    }
    for nodes in rg_pairs {
        cx.push(Rule::Fig004, sev, "RED_GREEN", nodes, vec![], None);
    }

    for nid in plate_rg_nodes {
        let single = vec![nid];
        if emitted_rg_sets.insert(single.clone()) {
            cx.push(Rule::Fig004, sev, "RED_GREEN", single, vec![], None);
        }
    }

    if !stroke_rg_reds.is_empty() && !stroke_rg_greens.is_empty() {
        let combined: Vec<Id> = stroke_rg_reds
            .union(&stroke_rg_greens)
            .cloned()
            .collect();
        if emitted_rg_sets.insert(combined.clone()) {
            cx.push(Rule::Fig004, sev, "RED_GREEN", combined, vec![], None);
        }
    }

    mark_applicable(cx, Rule::Fig004, true);
}

fn panel_frame_of(cx: &Ctx<'_>, nid: &Id) -> Option<(Id, BoxMm)> {
    for a in cx.tree.ancestors(nid) {
        if let SceneNode::Group(g) = &cx.doc.nodes[&a] {
            if let Some(p) = &g.panel {
                return Some((a.clone(), cx.geom.world[&a].map_box(&p.frame)));
            }
        }
    }
    None
}

/// FIG-005 text overlap, clipping and obscuring.
fn fig005(cx: &mut Ctx<'_>) {
    let order = cx.order();
    // Text on a path is tested glyph by glyph: its overall box covers mostly empty space.
    let texts: Vec<(usize, Id, BoxMm, Vec<BoxMm>)> = order
        .iter()
        .enumerate()
        .filter(|(_, n)| matches!(cx.doc.nodes[*n], SceneNode::Text(_)) && cx.visible(n))
        .filter_map(|(i, n)| {
            let b = cx.painted_bounds(n)?;
            let parts = match cx.geom.path_text.get(n) {
                Some(l) if !l.glyphs.is_empty() => l.glyphs.clone(),
                _ => vec![b],
            };
            Some((i, n.clone(), b, parts))
        })
        .collect();
    let plots: Vec<(Id, BoxMm)> = order
        .iter()
        .filter(|n| matches!(cx.doc.nodes[*n], SceneNode::DataPlot(_)) && cx.visible(n))
        .filter_map(|n| cx.painted_bounds(n).map(|b| (n.clone(), b)))
        .collect();
    let overlap = |a: &[BoxMm], b: &[BoxMm]| -> f64 {
        a.iter()
            .map(|x| b.iter().map(|y| x.intersection_area(y)).sum::<f64>())
            .sum()
    };
    let area = |a: &[BoxMm]| a.iter().map(|x| x.area()).sum::<f64>();
    if texts.is_empty() && plots.is_empty() {
        return mark_applicable(cx, Rule::Fig005, false);
    }
    if !plots.is_empty() {
        let a = &cx.doc.artboard;
        let page = BoxMm {
            x: -a.bleed_mm,
            y: -a.bleed_mm,
            w: a.width_mm + 2.0 * a.bleed_mm,
            h: a.height_mm + 2.0 * a.bleed_mm,
        };
        for (nid, b) in &plots {
            let page_over = (page.x - b.x)
                .max(b.max_x() - page.max_x())
                .max(page.y - b.y)
                .max(b.max_y() - page.max_y());
            if gt(page_over, 0.2) {
                cx.push(
                    Rule::Fig005,
                    Severity::Error,
                    "CLIP",
                    vec![nid.clone()],
                    vec![metric(
                        "overflow",
                        page_over,
                        MetricUnit::Mm,
                        Relation::Gt,
                        Some(0.2),
                    )],
                    None,
                );
            }
            if let Some((pid, frame)) = panel_frame_of(cx, nid) {
                let over = (frame.x - b.x)
                    .max(b.max_x() - frame.max_x())
                    .max(frame.y - b.y)
                    .max(b.max_y() - frame.max_y());
                if gt(over, 0.2) {
                    cx.push(
                        Rule::Fig005,
                        Severity::Error,
                        "CLIP",
                        vec![nid.clone(), pid],
                        vec![metric(
                            "overflow",
                            over,
                            MetricUnit::Mm,
                            Relation::Gt,
                            Some(0.2),
                        )],
                        None,
                    );
                }
            }
            if let SceneNode::DataPlot(dp) = &cx.doc.nodes[nid] {
                let bad_x = dp
                    .x_range
                    .is_some_and(|[lo, hi]| !lo.is_finite() || !hi.is_finite() || lo >= hi);
                let bad_y = dp
                    .y_range
                    .is_some_and(|[lo, hi]| !lo.is_finite() || !hi.is_finite() || lo >= hi);
                let bad_pts = dp.series.iter().any(|s| {
                    s.points
                        .iter()
                        .any(|p| !p.x.is_finite() || !p.y.is_finite())
                });
                if bad_x || bad_y || bad_pts {
                    cx.push(
                        Rule::Fig005,
                        Severity::Error,
                        "INVALID_BOUNDS",
                        vec![nid.clone()],
                        vec![],
                        None,
                    );
                }
            }
        }
    }
    if texts.is_empty() {
        return mark_applicable(cx, Rule::Fig005, true);
    }
    if !cx.shaped {
        cx.incomplete(Rule::Fig005, Reason::MissingEngine);
        return;
    }
    for i in 0..texts.len() {
        for j in (i + 1)..texts.len() {
            let (a, b) = (&texts[i].3, &texts[j].3);
            let inter = overlap(a, b);
            let union = area(a) + area(b) - inter;
            let iou = if union > 0.0 { inter / union } else { 0.0 };
            if gt(inter, 0.25) || gt(iou, 0.02) {
                cx.push(
                    Rule::Fig005,
                    Severity::Error,
                    "OVERLAP",
                    vec![texts[i].1.clone(), texts[j].1.clone()],
                    vec![
                        metric(
                            "intersection",
                            inter,
                            MetricUnit::Mm2,
                            Relation::Gt,
                            Some(0.25),
                        ),
                        metric("iou", iou, MetricUnit::Ratio, Relation::Gt, Some(0.02)),
                    ],
                    None,
                );
            }
        }
    }
    for (idx, nid, b, parts) in &texts {
        let whole = cx.geom.bounds[nid];
        let mut cut: Vec<(Vec<Id>, f64)> = cx
            .masks(nid)
            .into_iter()
            .map(|(g, m)| {
                let over = (m.x - whole.x)
                    .max(whole.max_x() - m.max_x())
                    .max(m.y - whole.y)
                    .max(whole.max_y() - m.max_y());
                (vec![nid.clone(), g], over)
            })
            .collect();
        if let Some(l) = cx.geom.path_text.get(nid) {
            cut.push((vec![nid.clone()], l.overflow));
        }
        for (nodes, over) in cut {
            if gt(over, 0.2) {
                cx.push(
                    Rule::Fig005,
                    Severity::Error,
                    "CLIP",
                    nodes,
                    vec![metric(
                        "overflow",
                        over,
                        MetricUnit::Mm,
                        Relation::Gt,
                        Some(0.2),
                    )],
                    None,
                );
            }
        }
        if let Some((pid, frame)) = panel_frame_of(cx, nid) {
            let over = (frame.x - b.x)
                .max(b.max_x() - frame.max_x())
                .max(frame.y - b.y)
                .max(b.max_y() - frame.max_y());
            if gt(over, 0.2) {
                cx.push(
                    Rule::Fig005,
                    Severity::Error,
                    "CLIP",
                    vec![nid.clone(), pid],
                    vec![metric(
                        "overflow",
                        over,
                        MetricUnit::Mm,
                        Relation::Gt,
                        Some(0.2),
                    )],
                    None,
                );
            }
        }
        for (k, other) in order.iter().enumerate().skip(idx + 1) {
            let n = &cx.doc.nodes[other];
            let closed = !matches!(n, SceneNode::VectorPath(vp) if !vp.closed);
            if !closed
                || !painted_fill(&cx.doc.theme, n).opaque
                || cx.is_mask(other)
                || !cx.visible(other)
                || !cx.covers(other)
            {
                continue;
            }
            let _ = k;
            if let Some(sb) = cx.painted_bounds(other) {
                let inter = overlap(&[sb], parts);
                if gt(inter, 0.25) {
                    cx.push(
                        Rule::Fig005,
                        Severity::Error,
                        "OBSCURED",
                        vec![nid.clone(), other.clone()],
                        vec![metric(
                            "covered",
                            inter,
                            MetricUnit::Mm2,
                            Relation::Gt,
                            Some(0.25),
                        )],
                        None,
                    );
                }
            }
        }
    }
    mark_applicable(cx, Rule::Fig005, true);
}

/// Permitted artboard width range `[min_mm, max_mm]` for presets that accept a continuous width
/// range (matching `figsmith-export::journals` and `preflight`), or `None` for fixed-width presets
/// (audited against `spec.width_mm ± 0.5 mm`).
fn permitted_width_range_mm(preset: Preset) -> Option<(f64, f64)> {
    match preset {
        Preset::PlosPace => Some((66.8, 190.5)),
        _ => None,
    }
}

/// FIG-006 artboard size, height and out-of-page geometry.
fn fig006(cx: &mut Ctx<'_>) {
    let spec = cx.doc.spec();
    let a = cx.doc.artboard.clone();
    if let Some((min_w, max_w)) = permitted_width_range_mm(cx.doc.journal_preset) {
        if lt(a.width_mm, min_w) {
            cx.push(
                Rule::Fig006,
                Severity::Error,
                "WIDTH",
                vec![],
                vec![metric(
                    "widthMm",
                    a.width_mm,
                    MetricUnit::Mm,
                    Relation::Lt,
                    Some(min_w),
                )],
                None,
            );
        } else if gt(a.width_mm, max_w) {
            cx.push(
                Rule::Fig006,
                Severity::Error,
                "WIDTH",
                vec![],
                vec![metric(
                    "widthMm",
                    a.width_mm,
                    MetricUnit::Mm,
                    Relation::Gt,
                    Some(max_w),
                )],
                None,
            );
        }
    } else {
        let dw = (a.width_mm - spec.width_mm).abs();
        if gt(dw, 0.5) {
            cx.push(
                Rule::Fig006,
                Severity::Error,
                "WIDTH",
                vec![],
                vec![metric(
                    "widthMm",
                    a.width_mm,
                    MetricUnit::Mm,
                    Relation::Ne,
                    Some(spec.width_mm),
                )],
                None,
            );
        }
    }
    if gt(a.height_mm, spec.max_height_mm) {
        cx.push(
            Rule::Fig006,
            Severity::Error,
            "HEIGHT",
            vec![],
            vec![metric(
                "heightMm",
                a.height_mm,
                MetricUnit::Mm,
                Relation::Gt,
                Some(spec.max_height_mm),
            )],
            None,
        );
    } else if cx.doc.journal_preset.fixed_height() && lt(a.height_mm, spec.max_height_mm) {
        cx.push(
            Rule::Fig006,
            Severity::Error,
            "HEIGHT",
            vec![],
            vec![metric(
                "heightMm",
                a.height_mm,
                MetricUnit::Mm,
                Relation::Ne,
                Some(spec.max_height_mm),
            )],
            None,
        );
    } else if gt(a.height_mm, spec.safe_height_mm) {
        cx.push(
            Rule::Fig006,
            Severity::Warning,
            "CAPTION_SPACE",
            vec![],
            vec![metric(
                "heightMm",
                a.height_mm,
                MetricUnit::Mm,
                Relation::Gt,
                Some(spec.safe_height_mm),
            )],
            None,
        );
    }
    let page = BoxMm {
        x: -a.bleed_mm,
        y: -a.bleed_mm,
        w: a.width_mm + 2.0 * a.bleed_mm,
        h: a.height_mm + 2.0 * a.bleed_mm,
    };
    let mut text_unshaped = false;
    for nid in cx.order() {
        if !cx.visible(&nid) {
            continue;
        }
        let n = &cx.doc.nodes[&nid];
        if let SceneNode::Group(g) = n {
            if g.panel.is_none() {
                continue;
            }
        }
        if matches!(n, SceneNode::Text(_)) && !cx.shaped {
            text_unshaped = true;
            continue;
        }
        let Some(b) = cx.painted_bounds(&nid) else {
            continue;
        };
        let over = (page.x - b.x)
            .max(b.max_x() - page.max_x())
            .max(page.y - b.y)
            .max(b.max_y() - page.max_y());
        if gt(over, 0.0) {
            cx.push(
                Rule::Fig006,
                Severity::Error,
                "OUTSIDE",
                vec![nid.clone()],
                vec![metric(
                    "overflow",
                    over,
                    MetricUnit::Mm,
                    Relation::Gt,
                    Some(0.0),
                )],
                None,
            );
        }
    }
    if text_unshaped {
        cx.incomplete(Rule::Fig006, Reason::MissingEngine);
    }
    mark_applicable(cx, Rule::Fig006, true);
}

/// Row-alignment tolerance (`0.25 mm`, matching `FIG-007 GRID`) so `FIG-007 LETTER` and
/// `FixAction::Resequence` never scramble aligned row labels (`P1-FS-3`).
pub const PANEL_ROW_TOLERANCE_MM: f64 = 0.25;

/// Canonical row-major panel reading order (clustering visual rows within [`PANEL_ROW_TOLERANCE_MM`],
/// sorting rows top-to-bottom and panels left-to-right within each row).
pub fn panel_reading_order(panels: &[(Id, BoxMm)]) -> Vec<Id> {
    if panels.is_empty() {
        return Vec::new();
    }
    let mut by_y: Vec<(Id, BoxMm)> = panels.to_vec();
    by_y.sort_by(|a, b| {
        a.1.y
            .total_cmp(&b.1.y)
            .then(a.1.x.total_cmp(&b.1.x))
            .then_with(|| a.0.as_str().as_bytes().cmp(b.0.as_str().as_bytes()))
    });

    let mut rows: Vec<(f64, Vec<(Id, BoxMm)>)> = Vec::new();
    for item in by_y {
        if let Some((anchor_y, members)) = rows.last_mut() {
            if (item.1.y - *anchor_y).abs() <= PANEL_ROW_TOLERANCE_MM + EPS {
                members.push(item);
                continue;
            }
        }
        rows.push((item.1.y, vec![item]));
    }

    let mut ordered = Vec::with_capacity(panels.len());
    for (_, mut members) in rows {
        members.sort_by(|a, b| {
            a.1.x
                .total_cmp(&b.1.x)
                .then(a.1.y.total_cmp(&b.1.y))
                .then_with(|| a.0.as_str().as_bytes().cmp(b.0.as_str().as_bytes()))
        });
        for (nid, _) in members {
            ordered.push(nid);
        }
    }
    ordered
}

/// FIG-007 panel letters, label size and grid jitter (`P1-FS-3`).
fn fig007(cx: &mut Ctx<'_>) {
    let spec = cx.doc.spec();
    let mut panels: Vec<(Id, BoxMm, String, f64)> = Vec::new();
    for nid in cx.order() {
        if let SceneNode::Group(g) = &cx.doc.nodes[&nid] {
            if let Some(p) = &g.panel {
                if cx.visible(&nid) {
                    let frame = cx.geom.world[&nid].map_box(&p.frame);
                    panels.push((
                        nid.clone(),
                        frame,
                        p.letter.clone(),
                        p.label_pt * cx.scale(&nid),
                    ));
                }
            }
        }
    }
    if panels.is_empty() {
        return mark_applicable(cx, Rule::Fig007, false);
    }
    let boxes: Vec<(Id, BoxMm)> = panels.iter().map(|p| (p.0.clone(), p.1)).collect();
    let reading_ids = panel_reading_order(&boxes);
    let rank_of: BTreeMap<&Id, usize> = reading_ids
        .iter()
        .enumerate()
        .map(|(i, id)| (id, i))
        .collect();
    panels.sort_by_key(|p| rank_of.get(&p.0).copied().unwrap_or(usize::MAX));
    let wrong: Vec<Id> = panels
        .iter()
        .enumerate()
        .filter(|(i, p)| p.2 != panel_letter(*i, spec.label_case))
        .map(|(_, p)| p.0.clone())
        .collect();
    if !wrong.is_empty() {
        // Copies share one letter, so resequencing cannot repair them.
        let editable = panels
            .iter()
            .all(|p| cx.editable(&p.0) && cx.page_id(&p.0) == p.0);
        let n = wrong.len() as f64;
        cx.push(
            Rule::Fig007,
            Severity::Error,
            "LETTER",
            wrong,
            vec![metric(
                "misplacedLetters",
                n,
                MetricUnit::Count,
                Relation::Gt,
                Some(0.0),
            )],
            if editable {
                Some(FixAction::Resequence)
            } else {
                None
            },
        );
    }
    for (nid, _, _, pt) in &panels {
        if (pt - spec.label_pt).abs() > EPS {
            cx.push(
                Rule::Fig007,
                Severity::Warning,
                "LABEL_SIZE",
                vec![nid.clone()],
                vec![metric(
                    "labelPt",
                    *pt,
                    MetricUnit::Pt,
                    Relation::Ne,
                    Some(spec.label_pt),
                )],
                None,
            );
        }
    }
    for i in 0..panels.len() {
        for j in (i + 1)..panels.len() {
            let (a, b) = (&panels[i].1, &panels[j].1);
            let same_row = a.y < b.max_y() && b.y < a.max_y();
            let same_col = a.x < b.max_x() && b.x < a.max_x();
            for (cond, d, name) in [
                (same_row, (a.y - b.y).abs(), "rowOffset"),
                (same_col, (a.x - b.x).abs(), "columnOffset"),
            ] {
                if cond && gt(d, 0.25) && lt(d, 3.5) {
                    cx.push(
                        Rule::Fig007,
                        Severity::Warning,
                        "GRID",
                        vec![panels[i].0.clone(), panels[j].0.clone()],
                        vec![metric(name, d, MetricUnit::Mm, Relation::Gt, Some(0.25))],
                        None,
                    );
                }
            }
        }
    }
    mark_applicable(cx, Rule::Fig007, true);
}

/// SVG Porter-Duff `source-over` compositing in sRGB channel space: `alpha * fg + (1 - alpha) * bg`.
fn source_over(fg: &HexColor, alpha: f64, bg: &HexColor) -> HexColor {
    let a = alpha.clamp(0.0, 1.0);
    let [fr, fg_c, fb] = fg.rgb8();
    let [br, bg_c, bb] = bg.rgb8();
    let blend = |f: u8, b: u8| -> u8 {
        (a * f as f64 + (1.0 - a) * b as f64)
            .round()
            .clamp(0.0, 255.0) as u8
    };
    HexColor::from_rgb8([blend(fr, br), blend(fg_c, bg_c), blend(fb, bb)])
}

/// True when any clipping mask above `nid` is not an exact axis-aligned sharp rectangle, meaning
/// AABB hit-testing cannot reliably determine whether `at` lies inside the clipped paint region.
fn has_nonrect_clip(cx: &Ctx<'_>, nid: &Id) -> bool {
    for (group_id, _) in cx.masks(nid) {
        let Some(SceneNode::Group(g)) = cx.doc.nodes.get(&group_id) else {
            return true;
        };
        let Some(clip_id) = g.clip_child_id.as_ref() else {
            continue;
        };
        let exact_rect = match cx.doc.nodes.get(clip_id) {
            Some(SceneNode::Shape(s))
                if s.kind == ShapeKind::Rect && s.radius_mm <= EPS =>
            {
                cx.geom
                    .world
                    .get(clip_id)
                    .is_some_and(|m| m.b.abs() <= EPS && m.c.abs() <= EPS)
            }
            _ => false,
        };
        if !exact_rect {
            return true;
        }
    }
    false
}

/// Effective background color(s) painted under `at` before paint index `upto`.
///
/// Alpha-composites translucent `BlendMode::Normal` solid fills over the known underlying artboard
/// or solid color from bottom to top using SVG Porter-Duff `source-over` compositing. Returns
/// `None` (incomplete) only when the effective background genuinely cannot be determined (rasters,
/// icons, microplates, labware, non-Normal blend modes, translucent gradients/patterns, or
/// non-rectangular clips).
fn background_at(cx: &Ctx<'_>, upto: usize, at: [f64; 2]) -> Option<Vec<HexColor>> {
    let mut bg: Option<Vec<HexColor>> = Some(vec![cx
        .doc
        .artboard
        .background_hex
        .effective_hex(cx.doc.theme.palette_id)]);
    for nid in &cx.tree.order[..upto] {
        if !cx.visible(nid) {
            continue;
        }
        let Some(b) = cx.painted_bounds(nid) else {
            continue;
        };
        if !b.contains_point(at) {
            continue;
        }
        let eff_opacity = cx.tree.effective_opacity(cx.doc, nid);
        if eff_opacity <= 0.0 {
            continue;
        }
        if has_nonrect_clip(cx, nid) {
            bg = None;
            continue;
        }
        match &cx.doc.nodes[nid] {
            SceneNode::VectorPath(vp) if !vp.closed => {}
            n @ (SceneNode::Shape(_) | SceneNode::VectorPath(_)) if !cx.is_mask(nid) => {
                let (fill, gradient, pattern) = match n {
                    SceneNode::Shape(s)
                        if !matches!(s.kind, ShapeKind::Line | ShapeKind::Bracket) =>
                    {
                        (&s.fill, &s.fill_gradient, &s.fill_pattern)
                    }
                    SceneNode::VectorPath(v) => (&v.fill, &v.fill_gradient, &v.fill_pattern),
                    _ => continue,
                };
                let f = painted_fill(&cx.doc.theme, n);
                if f.colors.is_empty() {
                    continue;
                }
                let is_solid = pattern.is_none() && gradient.is_none() && fill.is_some();
                if !cx.normal_blend(nid) {
                    bg = None;
                } else if !is_solid {
                    bg = (f.opaque && eff_opacity >= 1.0).then_some(f.colors);
                } else if eff_opacity >= 1.0 {
                    bg = Some(f.colors);
                } else {
                    let fg = &f.colors[0];
                    bg = match bg {
                        Some(under) if under.len() == 1 => {
                            Some(vec![source_over(fg, eff_opacity, &under[0])])
                        }
                        _ => None,
                    };
                }
            }
            SceneNode::DataPlot(_) => {
                bg = cx
                    .covers(nid)
                    .then_some(vec![HexColor::from_rgb8([255, 255, 255])]);
            }
            SceneNode::LinkedPanel(_)
            | SceneNode::Icon(_)
            | SceneNode::Microplate(_)
            | SceneNode::Labware(_) => {
                bg = None;
            }
            _ => {}
        }
    }
    bg
}

/// Additional appearance strokes in effective points: extra strokes, pattern lines, zoom marks.
fn secondary_strokes(cx: &Ctx<'_>, nid: &Id) -> Vec<f64> {
    let (extra, pattern) = match &cx.doc.nodes[nid] {
        SceneNode::Shape(s) => (&s.extra_strokes, &s.fill_pattern),
        SceneNode::VectorPath(v) => (&v.extra_strokes, &v.fill_pattern),
        SceneNode::LinkedPanel(p) => {
            let zoom = p.zoom_source.iter();
            return zoom
                .map(|z| z.stroke_pt.unwrap_or(0.75) * cx.scale(nid))
                .collect();
        }
        _ => return Vec::new(),
    };
    let lines = pattern
        .iter()
        .filter(|p| p.kind != PatternKind::Dots && !cx.is_mask(nid))
        .map(|p| p.stroke_pt.unwrap_or(0.5));
    extra
        .iter()
        .flatten()
        .map(|e| e.stroke_pt)
        .chain(lines)
        .map(|w| w * cx.scale(nid))
        .collect()
}

/// FIG-008 hairline strokes and text contrast.
fn fig008(cx: &mut Ctx<'_>) {
    let mut any = false;
    let order = cx.order();
    for (idx, nid) in order.iter().enumerate() {
        if !cx.visible(nid) {
            continue;
        }
        let editable = cx.editable(nid);
        let stroke = match &cx.doc.nodes[nid] {
            SceneNode::Shape(s) if s.stroke.is_some() && s.stroke_pt > 0.0 => {
                Some(s.stroke_pt * cx.scale(nid))
            }
            SceneNode::VectorPath(vp) if vp.stroke.is_some() && vp.stroke_pt > 0.0 => {
                Some(vp.stroke_pt * cx.scale(nid))
            }
            SceneNode::Connector(c) => {
                let s = match cx.tree.parent.get(nid) {
                    Some(crate::schema::ParentRef::Group(g)) => cx.scale(g),
                    _ => 1.0,
                };
                Some(c.stroke_pt * s)
            }
            SceneNode::ScaleBar(b) => Some(b.stroke_pt * cx.scale(&b.panel_id)),
            _ => None,
        };
        // `StrokeFloor` sets the main stroke only, so secondary strokes offer no fix.
        let widths = stroke
            .map(|w| (w, editable && w > 0.0))
            .into_iter()
            .chain(secondary_strokes(cx, nid).into_iter().map(|w| (w, false)));
        for (w, fixable) in widths.collect::<Vec<_>>() {
            any = true;
            let fix = fixable.then_some(FixAction::StrokeFloor);
            if lt(w, 0.25) {
                cx.push(
                    Rule::Fig008,
                    Severity::Error,
                    "HAIRLINE",
                    vec![nid.clone()],
                    vec![metric(
                        "strokePt",
                        w,
                        MetricUnit::Pt,
                        Relation::Lt,
                        Some(0.25),
                    )],
                    fix,
                );
            } else if lt(w, 0.5) {
                cx.push(
                    Rule::Fig008,
                    Severity::Warning,
                    "THIN",
                    vec![nid.clone()],
                    vec![metric(
                        "strokePt",
                        w,
                        MetricUnit::Pt,
                        Relation::Lt,
                        Some(0.5),
                    )],
                    fix,
                );
            }
        }
        if let SceneNode::Text(t) = &cx.doc.nodes[nid] {
            any = true;
            let at = match cx.geom.path_text.get(nid).and_then(|l| l.glyphs.first()) {
                Some(g) => g.center(),
                None => cx.geom.world[nid].apply([0.0, 0.0]),
            };
            // A halo is the glyphs' immediate surround whatever lies beneath.
            let ground = match &t.halo_hex {
                Some(h) => Some(vec![h.clone()]),
                None => background_at(cx, idx, at),
            };
            match ground {
                None => cx.incomplete(Rule::Fig008, Reason::Unsupported),
                Some(bg) => {
                    let worst = t
                        .runs
                        .iter()
                        .filter(|r| !r.text.trim().is_empty())
                        .flat_map(|r| {
                            let ink = cx.resolve(&r.ink);
                            bg.iter().map(move |b| contrast_ratio(&ink, b))
                        })
                        .fold(f64::INFINITY, f64::min);
                    if worst.is_finite() {
                        if lt(worst, 3.0) {
                            cx.push(
                                Rule::Fig008,
                                Severity::Error,
                                "CONTRAST",
                                vec![nid.clone()],
                                vec![metric(
                                    "contrast",
                                    worst,
                                    MetricUnit::Ratio,
                                    Relation::Lt,
                                    Some(3.0),
                                )],
                                None,
                            );
                        } else if lt(worst, 4.5) {
                            cx.push(
                                Rule::Fig008,
                                Severity::Warning,
                                "LOW_CONTRAST",
                                vec![nid.clone()],
                                vec![metric(
                                    "contrast",
                                    worst,
                                    MetricUnit::Ratio,
                                    Relation::Lt,
                                    Some(4.5),
                                )],
                                None,
                            );
                        }
                    }
                }
            }
        }
    }
    // Also inspect stroke widths inside linked SVG panels (`P1-FS-4`).
    let linked_svgs = linked_svg_panels(cx);
    if !linked_svgs.is_empty() {
        match cx.inputs.linked_art {
            None => {
                any = true;
                cx.incomplete(Rule::Fig008, Reason::MissingEngine);
            }
            Some(insp) => {
                for (nid, sha, k) in linked_svgs {
                    let Some(art) = insp.inspect(&sha) else {
                        any = true;
                        cx.incomplete(Rule::Fig008, Reason::MissingSource);
                        continue;
                    };
                    if let Some(sw) = art.min_stroke_pt {
                        any = true;
                        let eff = sw * k;
                        if !eff.is_finite() || lt(eff, 0.25) {
                            cx.push(
                                Rule::Fig008,
                                Severity::Error,
                                "HAIRLINE",
                                vec![nid.clone()],
                                vec![metric(
                                    "strokePt",
                                    if eff.is_finite() { eff } else { 0.0 },
                                    MetricUnit::Pt,
                                    Relation::Lt,
                                    Some(0.25),
                                )],
                                None,
                            );
                        } else if lt(eff, 0.5) {
                            cx.push(
                                Rule::Fig008,
                                Severity::Warning,
                                "THIN",
                                vec![nid.clone()],
                                vec![metric(
                                    "strokePt",
                                    eff,
                                    MetricUnit::Pt,
                                    Relation::Lt,
                                    Some(0.5),
                                )],
                                None,
                            );
                        }
                    }
                }
            }
        }
    }
    mark_applicable(cx, Rule::Fig008, any);
}

/// FIG-009 scale bars on microscopy panels (`P1-FS-2`).
fn fig009(cx: &mut Ctx<'_>) {
    let mut any = false;
    let order = cx.order();
    for nid in &order {
        if !cx.visible(nid) {
            continue;
        }
        match &cx.doc.nodes[nid] {
            SceneNode::LinkedPanel(p) => {
                let Some(ev) = cx.current_media(nid).cloned() else {
                    continue;
                };
                if !ev.modality.is_microscopy() {
                    continue;
                };
                any = true;
                let calibrated = matches!(ev.media.mime, Mime::Png | Mime::Svg)
                    && ev.media.um_per_px.is_some_and(|u| u.is_finite() && u > 0.0)
                    && ev.media.native_px.is_some_and(|px| px[0] > 0 && px[1] > 0);
                let has_bar = order.iter().any(|b| {
                    matches!(&cx.doc.nodes[b], SceneNode::ScaleBar(sb) if sb.panel_id == p.id)
                        && cx.visible(b)
                });
                // A crop can cut away or magnify a bar burned into the pixels.
                let embedded = ev.media.embedded_bar_verified && p.crop_rect.is_none();
                if !((has_bar && calibrated) || embedded) {
                    cx.push(
                        Rule::Fig009,
                        Severity::Error,
                        "NO_BAR",
                        vec![nid.clone()],
                        vec![],
                        None,
                    );
                }
            }
            SceneNode::ScaleBar(b) => {
                any = true;
                let SceneNode::LinkedPanel(panel) = &cx.doc.nodes[&b.panel_id] else {
                    continue;
                };
                match scale_bar_local_box(cx.doc, b) {
                    None => cx.push(
                        Rule::Fig009,
                        Severity::Error,
                        "BAD_BAR",
                        vec![nid.clone(), b.panel_id.clone()],
                        vec![],
                        None,
                    ),
                    Some(lb) => {
                        let over = (-lb.x)
                            .max(lb.max_x() - panel.width_mm)
                            .max(-lb.y)
                            .max(lb.max_y() - panel.height_mm);
                        if !over.is_finite() || gt(over, 0.0) {
                            cx.push(
                                Rule::Fig009,
                                Severity::Error,
                                "BAD_BAR",
                                vec![nid.clone(), b.panel_id.clone()],
                                vec![metric(
                                    "overflow",
                                    if over.is_finite() { over } else { 1.0 },
                                    MetricUnit::Mm,
                                    Relation::Gt,
                                    Some(0.0),
                                )],
                                None,
                            );
                        }
                    }
                }
            }
            _ => {}
        }
    }
    mark_applicable(cx, Rule::Fig009, any);
}

fn license_url_ok(c: &crate::schema::Credit) -> bool {
    use crate::schema::License;
    match c.spdx {
        License::CcBy4 => c.notice.contains("creativecommons.org/licenses/by/4.0"),
        License::CcBy3 => c.notice.contains("creativecommons.org/licenses/by/3.0"),
        _ => true,
    }
}

/// FIG-010 license gate and credit ledger (hidden placements included).
fn fig010(cx: &mut Ctx<'_>) {
    let icons: Vec<(Id, crate::schema::IconNode)> = cx
        .doc
        .nodes
        .iter()
        .filter_map(|(k, n)| {
            if let SceneNode::Icon(i) = n {
                Some((k.clone(), i.clone()))
            } else {
                None
            }
        })
        .collect();
    if icons.is_empty() && cx.doc.attribution.is_empty() {
        return mark_applicable(cx, Rule::Fig010, false);
    }
    for (nid, ic) in &icons {
        if !cx.doc.attribution.contains_key(&ic.icon_id) || !ic.credit_ids.contains(&ic.icon_id) {
            cx.push(
                Rule::Fig010,
                Severity::Error,
                "CREDIT",
                vec![nid.clone()],
                vec![],
                None,
            );
        }
    }
    for (cid, c) in &cx.doc.attribution.clone() {
        let users: Vec<Id> = cx
            .doc
            .nodes
            .iter()
            .filter(|(_, n)| n.credit_ids().contains(cid))
            .map(|(k, _)| k.clone())
            .collect();
        let eligibility_ok = c.zero_attribution_eligible == c.spdx.zero_attribution();
        let history_ok = c.modifications_history.iter().all(|h| !h.trim().is_empty());
        if !eligibility_ok || !license_url_ok(c) || !history_ok {
            cx.push(Rule::Fig010, Severity::Error, "CREDIT", users, vec![], None);
        }
    }
    if !cx.doc.attribution.is_empty() {
        let n = cx.doc.attribution.len() as f64;
        cx.push(
            Rule::Fig010,
            Severity::Info,
            "CREDITS_PRESENT",
            vec![],
            vec![metric(
                "credits",
                n,
                MetricUnit::Count,
                Relation::Observed,
                None,
            )],
            None,
        );
    }
    mark_applicable(cx, Rule::Fig010, true);
}

/// FIG-011 provenance staleness and media integrity.
fn fig011(cx: &mut Ctx<'_>) {
    if cx.doc.provenance.is_empty() {
        return mark_applicable(cx, Rule::Fig011, false);
    }
    let Some(res) = cx.inputs.sources else {
        cx.incomplete(Rule::Fig011, Reason::MissingSource);
        return;
    };
    for (k, src) in &cx.doc.provenance.clone() {
        let Some(ev) = src.current() else { continue };
        let media = res.media(&ev.media.sha256);
        let obs = res.source(&src.selector);
        let st = check_staleness(src, &obs, media);
        let node = cx.source_nodes(k);
        match media {
            MediaObservation::Mismatch => cx.push(
                Rule::Fig011,
                Severity::Error,
                "HASH_MISMATCH_TAMPERED",
                node.clone(),
                vec![],
                None,
            ),
            MediaObservation::Missing => cx.push(
                Rule::Fig011,
                Severity::Error,
                "MISSING_MEDIA",
                node.clone(),
                vec![],
                None,
            ),
            MediaObservation::Verified => {}
        }
        if st.source_missing {
            let sev = if media == MediaObservation::Verified && cx.inputs.portable_snapshot {
                Severity::Info
            } else {
                Severity::Warning
            };
            cx.push(
                Rule::Fig011,
                sev,
                "MISSING_SOURCE_FILE",
                node.clone(),
                vec![],
                None,
            );
        } else if st.source_changed || st.raw_changed {
            cx.push(
                Rule::Fig011,
                Severity::Warning,
                "SOURCE_MODIFIED_STALE",
                node,
                vec![],
                None,
            );
        }
    }
    mark_applicable(cx, Rule::Fig011, true);
}

/// FIG-012 upstream audit roll-up.
fn fig012(cx: &mut Ctx<'_>) {
    let mut any = false;
    for (k, src) in &cx.doc.provenance.clone() {
        let Some(ev) = src.current() else { continue };
        let node = cx.source_nodes(k);
        match &ev.audit {
            None if src.selector.app != App::Local => {
                any = true;
                cx.incomplete(Rule::Fig012, Reason::Unsupported);
            }
            None => {}
            Some(list) => {
                any = true;
                let errs = list
                    .iter()
                    .filter(|f| f.severity == crate::schema::UpstreamSeverity::Error)
                    .count();
                let warns = list.len() - errs;
                if errs > 0 {
                    cx.push(
                        Rule::Fig012,
                        Severity::Error,
                        "UPSTREAM_ERROR",
                        node.clone(),
                        vec![metric(
                            "upstreamFindings",
                            errs as f64,
                            MetricUnit::Count,
                            Relation::Gt,
                            Some(0.0),
                        )],
                        None,
                    );
                }
                if warns > 0 {
                    cx.push(
                        Rule::Fig012,
                        Severity::Warning,
                        "UPSTREAM_WARNING",
                        node,
                        vec![metric(
                            "upstreamFindings",
                            warns as f64,
                            MetricUnit::Count,
                            Relation::Gt,
                            Some(0.0),
                        )],
                        None,
                    );
                }
            }
        }
    }
    mark_applicable(cx, Rule::Fig012, any);
}

/// Placement identity: the page node that shows a panel and the panel's provenance key. Repeat
/// instances share it; two groups placing one symbol do not.
type Placement = (Id, Id);

fn placement(cx: &Ctx<'_>, nid: &Id) -> Option<Placement> {
    match cx.doc.nodes.get(nid)? {
        SceneNode::LinkedPanel(p) => Some((cx.page_id(nid), p.source_id.clone())),
        _ => None,
    }
}

fn same_rect(a: &NormRect, b: &NormRect) -> bool {
    [(a.x, b.x), (a.y, b.y), (a.w, b.w), (a.h, b.h)]
        .iter()
        .all(|(a, b)| (a - b).abs() <= 1e-6)
}

/// Region shown by a panel that declares itself a zoom inset of another one.
struct Inset {
    source: Placement,
    rect: NormRect,
    crop: NormRect,
}

/// `nid` as a legitimate inset: a strict crop of the very image its callout points at, on a
/// `zoomSource` chain that ends at a root panel. Cycles have no original, so they never qualify.
fn declared_inset(cx: &Ctx<'_>, nid: &Id) -> Option<Inset> {
    let panel = |n: &Id| match cx.doc.nodes.get(n) {
        Some(SceneNode::LinkedPanel(p)) => Some(p),
        _ => None,
    };
    let me = panel(nid)?;
    let zoom = me.zoom_source.as_ref()?;
    let crop = me.crop_rect.filter(|c| c.w < 1.0 - 1e-6 || c.h < 1.0 - 1e-6)?;
    let hash = |n: &Id| cx.current_media(n).map(|e| &e.media.sha256);
    if hash(nid)? != hash(&zoom.panel_id)? {
        return None;
    }
    // Showing exactly what the source shows is a copy, not a magnification.
    if panel(&zoom.panel_id)?.crop_rect.is_some_and(|c| same_rect(&c, &crop)) {
        return None;
    }
    let mut seen = BTreeSet::from([nid]);
    let mut next = Some(&zoom.panel_id);
    while let Some(n) = next {
        if !seen.insert(n) {
            return None;
        }
        next = panel(n)?.zoom_source.as_ref().map(|z| &z.panel_id);
    }
    Some(Inset {
        source: placement(cx, &zoom.panel_id)?,
        rect: zoom.rect_norm,
        crop,
    })
}

/// Sets of panels among `ids` (all showing one file) that duplicate each other. A declared inset
/// is represented by its source, so it only conflicts with insets of the same region.
fn duplicate_sets(cx: &Ctx<'_>, ids: &[Id]) -> Vec<BTreeSet<Id>> {
    let mut originals = BTreeSet::new();
    let mut regions: Vec<(BTreeSet<Id>, Vec<Inset>)> = Vec::new();
    for id in ids {
        let Some(inset) = declared_inset(cx, id) else {
            originals.insert(id.clone());
            continue;
        };
        let same = |o: &Inset| {
            same_rect(&o.crop, &inset.crop)
                || (o.source == inset.source && same_rect(&o.rect, &inset.rect))
        };
        let (hit, mut rest): (Vec<_>, Vec<_>) =
            regions.into_iter().partition(|(_, m)| m.iter().any(same));
        let mut merged = (BTreeSet::from([id.clone()]), vec![inset]);
        for (ids, members) in hit {
            merged.0.extend(ids);
            merged.1.extend(members);
        }
        rest.push(merged);
        regions = rest;
    }
    std::iter::once(originals)
        .chain(regions.into_iter().map(|(ids, _)| ids))
        .filter(|s| s.len() > 1)
        .collect()
}

/// FIG-013 duplication screening of raster panels.
fn fig013(cx: &mut Ctx<'_>) {
    // Every distinct placement is screened; only repeat instances of one placement collapse.
    let mut rasters: Vec<(Id, HashHex)> = Vec::new();
    let mut placements: BTreeSet<Placement> = BTreeSet::new();
    for k in cx.doc.nodes.keys() {
        let Some(at) = placement(cx, k) else { continue };
        let Some(media) = cx.current_media(k).map(|e| &e.media) else {
            continue;
        };
        if media.mime == Mime::Png && placements.insert(at) {
            rasters.push((k.clone(), media.sha256.clone()));
        }
    }
    let any = !rasters.is_empty();
    if !any {
        return mark_applicable(cx, Rule::Fig013, false);
    }
    let mut by_hash: BTreeMap<&HashHex, Vec<Id>> = BTreeMap::new();
    for (k, h) in &rasters {
        by_hash.entry(h).or_default().push(k.clone());
    }
    let duplicates: Vec<BTreeSet<Id>> = by_hash
        .values()
        .flat_map(|ids| duplicate_sets(cx, ids))
        .collect();
    for ids in &duplicates {
        cx.push(
            Rule::Fig013,
            Severity::Error,
            "DUPLICATE",
            ids.iter().cloned().collect(),
            vec![metric(
                "score",
                1.0,
                MetricUnit::Ratio,
                Relation::Observed,
                None,
            )],
            None,
        );
    }
    if let Some(src) = cx.inputs.sources {
        let missing_media = rasters
            .iter()
            .any(|(_, h)| src.media(h) != MediaObservation::Verified);
        if missing_media {
            cx.incomplete(Rule::Fig013, Reason::MissingSource);
        }
    }
    match cx.inputs.scanner {
        None => cx.incomplete(Rule::Fig013, Reason::MissingEngine),
        Some(sc) => {
            if sc.unverified_panels(&rasters) > 0 {
                cx.incomplete(Rule::Fig013, Reason::MissingSource);
            }
            if !sc.supports_seam_detection() {
                cx.push(
                    Rule::Fig013,
                    Severity::Info,
                    "SCOPE_CROSS_PANEL_ONLY",
                    vec![],
                    vec![metric(
                        "panelsScreened",
                        rasters.len() as f64,
                        MetricUnit::Count,
                        Relation::Observed,
                        None,
                    )],
                    None,
                );
            }
            let hash_of: BTreeMap<&Id, &HashHex> = rasters.iter().map(|(k, h)| (k, h)).collect();
            for f in sc.scan(&rasters) {
                // Scanners see bytes only: reuse of one file that the scene declares as a zoom
                // inset was cleared above. Seams and matches between files always stand.
                let ids: BTreeSet<&Id> = f.node_ids.iter().collect();
                let files: BTreeSet<_> = ids.iter().map(|n| hash_of.get(n)).collect();
                let one_file = ids.len() > 1 && files.len() == 1 && !files.contains(&None);
                if !f.seam
                    && one_file
                    && !duplicates.iter().any(|d| ids.iter().all(|n| d.contains(*n)))
                {
                    continue;
                }
                let code = if f.seam { "SEAM" } else { "DUPLICATE" };
                cx.push(
                    Rule::Fig013,
                    Severity::Error,
                    code,
                    f.node_ids,
                    vec![metric(
                        "score",
                        f.score,
                        MetricUnit::Ratio,
                        Relation::Observed,
                        None,
                    )],
                    None,
                );
            }
        }
    }
    mark_applicable(cx, Rule::Fig013, true);
}

/// FIG-014 target-format preflight and size budget.
fn fig014(cx: &mut Ctx<'_>) {
    let spec = cx.doc.spec();
    let t = cx.target;
    let mut format_ok = true;
    match (t.is_raster(), t.dpi) {
        (false, Some(_)) => format_ok = false,
        (true, None) => format_ok = false,
        (true, Some(d)) => {
            let max = spec.max_dpi.unwrap_or(2400);
            if d < spec.min_dpi || d > max {
                format_ok = false;
            }
            if let Some(px) = spec.target_px {
                let w = (cx.doc.artboard.width_mm * 300.0 / 25.4).round() as u32;
                let h = (cx.doc.artboard.height_mm * 300.0 / 25.4).round() as u32;
                if d != 300 || [w, h] != px {
                    format_ok = false;
                }
            }
            if cx.doc.journal_preset == Preset::PlosPace
                && (t.format != TargetFormat::Tiff
                    || ![300, 450, 600].contains(&d)
                    || cx.doc.artboard.background_hex != crate::schema::Background::White)
            {
                format_ok = false;
            }
        }
        (false, None) => {}
    }
    if cx.doc.artboard.width_mm <= 0.0 || cx.doc.artboard.height_mm <= 0.0 {
        format_ok = false;
    }
    if let Some(e) = cx.inputs.encoded {
        if !e.format_ok {
            format_ok = false;
        }
        if let Some(max) = spec.max_bytes {
            if e.bytes > max {
                cx.push(
                    Rule::Fig014,
                    Severity::Error,
                    "SIZE",
                    vec![],
                    vec![metric(
                        "bytes",
                        e.bytes as f64,
                        MetricUnit::Bytes,
                        Relation::Gt,
                        Some(max as f64),
                    )],
                    None,
                );
            }
        }
        if let (Some(req), Some(actual)) = (t.dpi, e.dpi) {
            if actual < req {
                cx.push(
                    Rule::Fig014,
                    Severity::Warning,
                    "STEPPED_DOWN",
                    vec![],
                    vec![
                        metric(
                            "bytes",
                            e.bytes as f64,
                            MetricUnit::Bytes,
                            Relation::Observed,
                            None,
                        ),
                        metric(
                            "dpi",
                            actual as f64,
                            MetricUnit::Dpi,
                            Relation::Observed,
                            None,
                        ),
                    ],
                    None,
                );
            }
        }
    } else if spec.max_bytes.is_some() && t.is_raster() {
        cx.incomplete(Rule::Fig014, Reason::MissingEngine);
    }
    if !format_ok {
        cx.push(
            Rule::Fig014,
            Severity::Error,
            "FORMAT",
            vec![],
            vec![],
            None,
        );
    }
    mark_applicable(cx, Rule::Fig014, true);
}

fn seg_intersect(p1: [f64; 2], p2: [f64; 2], p3: [f64; 2], p4: [f64; 2]) -> Option<[f64; 2]> {
    let d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0]);
    if d.abs() < 1e-12 {
        return None;
    }
    let ua = ((p4[0] - p3[0]) * (p1[1] - p3[1]) - (p4[1] - p3[1]) * (p1[0] - p3[0])) / d;
    let ub = ((p2[0] - p1[0]) * (p1[1] - p3[1]) - (p2[1] - p1[1]) * (p1[0] - p3[0])) / d;
    if (0.0..=1.0).contains(&ua) && (0.0..=1.0).contains(&ub) {
        Some([p1[0] + ua * (p2[0] - p1[0]), p1[1] + ua * (p2[1] - p1[1])])
    } else {
        None
    }
}

/// FIG-015 distortion, connector clutter and caption completeness (`P1-FS-2`, `P2-FS-2`).
fn fig015(cx: &mut Ctx<'_>) {
    let mut any = false;
    for nid in cx.order() {
        let SceneNode::LinkedPanel(p) = &cx.doc.nodes[&nid] else {
            continue;
        };
        let Some(src) = cx.doc.provenance.get(&p.source_id) else {
            continue;
        };
        let Some(ev) = src.current() else { continue };
        if ev.modality != Modality::Plot || !cx.visible(&nid) {
            continue;
        }
        any = true;
        let (nw, nh) = match ev.media.native_px {
            Some([w, h]) => (w as f64, h as f64),
            None => (src.render.width_mm, src.render.height_mm),
        };
        let (sx, sy) = cx.axis_scales(&nid);
        let (cw, ch) = crop_of(p);
        let valid_denom = nw.is_finite()
            && nw > 0.0
            && nh.is_finite()
            && nh > 0.0
            && cw.is_finite()
            && cw > 0.0
            && ch.is_finite()
            && ch > 0.0
            && sx.is_finite()
            && sx > 0.0
            && sy.is_finite()
            && sy > 0.0
            && p.width_mm.is_finite()
            && p.width_mm > 0.0
            && p.height_mm.is_finite()
            && p.height_mm > 0.0;
        if !valid_denom {
            cx.push(
                Rule::Fig015,
                Severity::Error,
                "DISTORTION",
                vec![nid.clone()],
                vec![metric(
                    "distortion",
                    1.0,
                    MetricUnit::Ratio,
                    Relation::Gt,
                    Some(0.03),
                )],
                None,
            );
            continue;
        }
        let ratio = (p.width_mm / (nw * cw)) / (p.height_mm / (nh * ch)) * (sx / sy);
        if !ratio.is_finite() {
            cx.push(
                Rule::Fig015,
                Severity::Error,
                "DISTORTION",
                vec![nid.clone()],
                vec![metric(
                    "distortion",
                    1.0,
                    MetricUnit::Ratio,
                    Relation::Gt,
                    Some(0.03),
                )],
                None,
            );
            continue;
        }
        let d = (ratio - 1.0).abs();
        if !d.is_finite() || gt(d, 0.03) {
            cx.push(
                Rule::Fig015,
                Severity::Warning,
                "DISTORTION",
                vec![nid.clone()],
                vec![metric(
                    "distortion",
                    if d.is_finite() { d } else { 1.0 },
                    MetricUnit::Ratio,
                    Relation::Gt,
                    Some(0.03),
                )],
                None,
            );
        }
    }
    // Connector crossings per panel scope / unframed page.
    let mut scopes: BTreeMap<Option<Id>, Vec<Id>> = BTreeMap::new();
    for nid in cx.order() {
        if matches!(cx.doc.nodes[&nid], SceneNode::Connector(_)) && cx.visible(&nid) {
            let scope = panel_frame_of(cx, &nid).map(|(p, _)| p);
            scopes.entry(scope).or_default().push(nid.clone());
        }
    }
    for conns in scopes.values() {
        any = true;
        let mut crossings = 0usize;
        for i in 0..conns.len() {
            for j in (i + 1)..conns.len() {
                let (SceneNode::Connector(ca), SceneNode::Connector(cb)) =
                    (&cx.doc.nodes[&conns[i]], &cx.doc.nodes[&conns[j]])
                else {
                    continue;
                };
                let (Some(ra), Some(rb)) =
                    (cx.geom.routes.get(&conns[i]), cx.geom.routes.get(&conns[j]))
                else {
                    continue;
                };
                let pa = route_polyline(ca.route, ra);
                let pb = route_polyline(cb.route, rb);
                let ends = [pa[0], pa[pa.len() - 1], pb[0], pb[pb.len() - 1]];
                for sa in pa.windows(2) {
                    for sb in pb.windows(2) {
                        if let Some(x) = seg_intersect(sa[0], sa[1], sb[0], sb[1]) {
                            let at_end = ends
                                .iter()
                                .any(|e| (e[0] - x[0]).abs() < 1e-6 && (e[1] - x[1]).abs() < 1e-6);
                            if !at_end {
                                crossings += 1;
                            }
                        }
                    }
                }
            }
        }
        if crossings > 4 {
            cx.push(
                Rule::Fig015,
                Severity::Warning,
                "CROSSINGS",
                conns.clone(),
                vec![metric(
                    "crossings",
                    crossings as f64,
                    MetricUnit::Count,
                    Relation::Gt,
                    Some(4.0),
                )],
                None,
            );
        }
    }
    if let Some(refs) = cx.doc.caption_panel_refs.clone() {
        any = true;
        // Include ONLY visible panels and preserve duplicate letter nodes instead of overwriting (`P2-FS-2`).
        let mut letters: BTreeMap<String, Vec<Id>> = BTreeMap::new();
        for (k, n) in &cx.doc.nodes {
            if !cx.visible(k) {
                continue;
            }
            if let SceneNode::Group(g) = n {
                if let Some(p) = &g.panel {
                    letters.entry(p.letter.clone()).or_default().push(k.clone());
                }
            }
        }
        let refset: BTreeSet<String> = refs.into_iter().collect();
        let missing_in_caption: Vec<Id> = letters
            .iter()
            .filter(|(l, _)| !refset.contains(*l))
            .flat_map(|(_, ids)| ids.iter().cloned())
            .collect();
        let dangling = refset.iter().filter(|r| !letters.contains_key(*r)).count();
        let duplicate_extra: usize = letters
            .values()
            .map(|ids| ids.len().saturating_sub(1))
            .sum();
        let diff = missing_in_caption.len() + dangling + duplicate_extra;
        if diff > 0 {
            let mut bad_nodes = missing_in_caption;
            for ids in letters.values().filter(|ids| ids.len() > 1) {
                for id in ids {
                    if !bad_nodes.contains(id) {
                        bad_nodes.push(id.clone());
                    }
                }
            }
            cx.push(
                Rule::Fig015,
                Severity::Warning,
                "CAPTION",
                bad_nodes,
                vec![metric(
                    "captionMismatches",
                    diff as f64,
                    MetricUnit::Count,
                    Relation::Gt,
                    Some(0.0),
                )],
                None,
            );
        }
    }
    mark_applicable(cx, Rule::Fig015, any);
}

// ---------------------------------------------------------------------------------------------
// Safe fixes (`apply_audit_fixes`)
// ---------------------------------------------------------------------------------------------

/// Apply listed safe fixes from a current report in finding order, then rerun all rules.
pub fn apply_fixes(
    session: &mut Session,
    report: &Report,
    fix_ids: &[Id],
    inputs: &AuditInputs<'_>,
) -> Result<(Changed, Report), Failure> {
    let doc = session.document().clone();
    if report.document_id != doc.document_id || report.rev != session.rev() {
        return Err(Failure::new(FailureCode::RevisionConflict, "").with_rev(session.rev()));
    }
    let spec = doc.spec();
    let tree = SceneTree::build(&doc)?;
    // Same magnifications the audit saw: authored IDs name the first instance once expanded.
    let geom = SceneGeometry::build(&doc, &tree, &HeuristicTextMetrics::default());
    let (sdoc, stree, sgeom) = match &geom.expanded {
        Some(x) => (&x.scene.doc, &x.tree, &x.geom),
        None => (&doc, &tree, &geom),
    };
    let scale = |nid: &Id| chain_scale(sdoc, stree, nid);
    let wanted: BTreeSet<&Id> = fix_ids.iter().collect();
    let mut nodes: BTreeMap<Id, SceneNode> = BTreeMap::new();
    let mut found = 0usize;
    for f in report.all_findings() {
        let Some(fix) = &f.fix else { continue };
        if !wanted.contains(&fix.id) {
            continue;
        }
        found += 1;
        match fix.action {
            FixAction::FontFloor => {
                for nid in &f.node_ids {
                    let Some(mut n) = nodes.get(nid).or_else(|| doc.nodes.get(nid)).cloned() else {
                        continue;
                    };
                    let safe_font_pt = |s: f64| -> Option<f64> {
                        if !(s.is_finite() && s > 0.0) {
                            return None;
                        }
                        let v =
                            round_dp(((spec.min_font_pt + 1.0) / s * 1000.0).ceil() / 1000.0, 3);
                        (v.is_finite() && v > 0.0).then_some(v)
                    };
                    match &mut n {
                        SceneNode::Text(t) => {
                            let Some(v) = safe_font_pt(scale(nid)) else {
                                return Err(Failure::invalid("/fixIds"));
                            };
                            t.font_pt = v;
                        }
                        SceneNode::Group(g) => {
                            if let Some(p) = &mut g.panel {
                                let Some(v) = safe_font_pt(scale(nid)) else {
                                    return Err(Failure::invalid("/fixIds"));
                                };
                                p.label_pt = v;
                            }
                        }
                        SceneNode::ScaleBar(b) => {
                            let Some(v) = safe_font_pt(scale(&b.panel_id)) else {
                                return Err(Failure::invalid("/fixIds"));
                            };
                            b.font_pt = v;
                        }
                        SceneNode::DataPlot(dp) => {
                            let Some(v) = safe_font_pt(scale(nid)) else {
                                return Err(Failure::invalid("/fixIds"));
                            };
                            dp.font_size_pt = Some(v);
                        }
                        _ => {}
                    }
                    nodes.insert(nid.clone(), n);
                }
            }
            FixAction::StrokeFloor => {
                for nid in &f.node_ids {
                    let Some(mut n) = nodes.get(nid).or_else(|| doc.nodes.get(nid)).cloned() else {
                        continue;
                    };
                    let parent_scale = match tree.parent.get(nid) {
                        Some(crate::schema::ParentRef::Group(g)) => scale(g),
                        _ => 1.0,
                    };
                    let safe_stroke_pt = |s: f64| -> Option<f64> {
                        if !(s.is_finite() && s > 0.0) {
                            return None;
                        }
                        let v = round_dp((0.5 / s * 1000.0).ceil() / 1000.0, 3);
                        (v.is_finite() && v > 0.0).then_some(v)
                    };
                    match &mut n {
                        SceneNode::Shape(s) => {
                            let Some(v) = safe_stroke_pt(scale(nid)) else {
                                return Err(Failure::invalid("/fixIds"));
                            };
                            s.stroke_pt = v;
                        }
                        SceneNode::VectorPath(vp) => {
                            let Some(v) = safe_stroke_pt(scale(nid)) else {
                                return Err(Failure::invalid("/fixIds"));
                            };
                            vp.stroke_pt = v;
                        }
                        SceneNode::Connector(c) => {
                            let Some(v) = safe_stroke_pt(parent_scale) else {
                                return Err(Failure::invalid("/fixIds"));
                            };
                            c.stroke_pt = v;
                        }
                        SceneNode::ScaleBar(b) => {
                            let Some(v) = safe_stroke_pt(scale(&b.panel_id)) else {
                                return Err(Failure::invalid("/fixIds"));
                            };
                            b.stroke_pt = v;
                        }
                        _ => {}
                    }
                    nodes.insert(nid.clone(), n);
                }
            }
            FixAction::Resequence => {
                let mut panels: Vec<(Id, BoxMm)> = Vec::new();
                for nid in &tree.order {
                    if let Some(SceneNode::Group(g)) = doc.nodes.get(nid) {
                        if let Some(p) = &g.panel {
                            if tree.effective_visible(&doc, nid) {
                                if let Some(tf) = geom.world.get(nid) {
                                    panels.push((nid.clone(), tf.map_box(&p.frame)));
                                }
                            }
                        }
                    }
                }
                let ordered_ids = panel_reading_order(&panels);
                for (i, nid) in ordered_ids.iter().enumerate() {
                    let Some(mut n) = nodes.get(nid).or_else(|| doc.nodes.get(nid)).cloned() else {
                        continue;
                    };
                    let s = scale(nid);
                    if !(s.is_finite() && s > 0.0) {
                        return Err(Failure::invalid("/fixIds"));
                    }
                    let next_label_pt = round_dp(spec.label_pt / s, 3);
                    if !(next_label_pt.is_finite() && next_label_pt > 0.0) {
                        return Err(Failure::invalid("/fixIds"));
                    }
                    if let SceneNode::Group(g) = &mut n {
                        if let Some(p) = &mut g.panel {
                            p.letter = panel_letter(i, spec.label_case);
                            p.label_pt = next_label_pt;
                        }
                    }
                    nodes.insert(nid.clone(), n);
                }
            }
            FixAction::Isotropic => {
                for nid in &f.node_ids {
                    let Some(mut n) = nodes.get(nid).or_else(|| doc.nodes.get(nid)).cloned() else {
                        continue;
                    };
                    if let SceneNode::LinkedPanel(p) = &mut n {
                        if let Some([w, h]) = doc
                            .provenance
                            .get(&p.source_id)
                            .and_then(|s| s.current())
                            .and_then(|e| e.media.native_px)
                        {
                            let (sx, sy) = axis_scales(sdoc, stree, sgeom, nid);
                            let (cw, ch) = crop_of(p);
                            if !(w > 0
                                && h > 0
                                && p.width_mm.is_finite()
                                && p.width_mm > 0.0
                                && cw.is_finite()
                                && cw > 0.0
                                && ch.is_finite()
                                && ch > 0.0
                                && sx.is_finite()
                                && sx > 0.0
                                && sy.is_finite()
                                && sy > 0.0)
                            {
                                return Err(Failure::invalid("/fixIds"));
                            }
                            let native = p.width_mm * (h as f64) / (w as f64);
                            let next_h = round_dp(native * (ch / cw) * (sx / sy), 3);
                            if !(next_h.is_finite() && next_h > 0.0) {
                                return Err(Failure::invalid("/fixIds"));
                            }
                            p.height_mm = next_h;
                        }
                    }
                    nodes.insert(nid.clone(), n);
                }
            }
        }
    }
    if found != wanted.len() {
        return Err(Failure::new(FailureCode::NotFound, "/fixIds"));
    }
    let edits: Vec<Edit> = nodes.into_values().map(|node| Edit::Put { node }).collect();
    let rev = session.rev();
    let changed = session.apply(rev, &edits)?;
    let rerun = AuditInputs {
        rev: session.rev(),
        ..clone_inputs(inputs)
    };
    let report = audit(session.document(), report.target, &rerun)?;
    Ok((changed, report))
}

fn clone_inputs<'a>(i: &AuditInputs<'a>) -> AuditInputs<'a> {
    AuditInputs {
        rev: i.rev,
        text_metrics: i.text_metrics,
        glyphs: i.glyphs,
        linked_art: i.linked_art,
        sources: i.sources,
        scanner: i.scanner,
        encoded: i.encoded,
        portable_snapshot: i.portable_snapshot,
    }
}

/// `generate_attribution_credit` (§4 / §7 #28).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Credits {
    pub ids: Vec<Id>,
    pub text: String,
    pub strict_banner: bool,
}

/// One LF-terminated `title | author | source_url | spdx | notice | changes` line per
/// nonzero-credit asset in ID order; all credit IDs listed; CC-BY-3.0 forces the banner
/// even when the placement is hidden.
pub fn generate_credits(doc: &FigSmithDocV1) -> Credits {
    let mut ids: Vec<Id> = doc.attribution.keys().cloned().collect();
    ids.sort_by(|a, b| a.as_str().as_bytes().cmp(b.as_str().as_bytes()));
    let mut text = String::new();
    for id in &ids {
        let c = &doc.attribution[id];
        if c.spdx.zero_attribution() {
            continue;
        }
        text.push_str(&format!(
            "{} | {} | {} | {} | {} | {}\n",
            c.title,
            c.author,
            c.source_url,
            c.spdx.as_str(),
            c.notice,
            c.modifications_history.join(" \u{2192} ")
        ));
    }
    let strict_banner = doc
        .attribution
        .values()
        .any(|c| c.spdx == crate::schema::License::CcBy3);
    Credits {
        ids,
        text,
        strict_banner,
    }
}

/// Compute a concrete, actionable remediation hint for any `FIG-001`..`FIG-015` finding.
pub fn remediation_hint_for_finding(
    doc: &FigSmithDocV1,
    tree: &SceneTree,
    geom: &SceneGeometry,
    target: Target,
    f: &Finding,
) -> RemediationHint {
    use serde_json::json;

    let spec = doc.spec();
    let code = f.code.as_str();
    let auto_fixable = f.fix.is_some();
    let fix_id = f.fix.as_ref().map(|x| x.id.as_str());
    let first_nid = f.node_ids.first();
    let metric_val = |name: &str| f.metrics.iter().find(|m| m.name.as_str() == name).map(|m| m.value);

    match f.rule {
        Rule::Fig001 => {
            let scale = first_nid
                .map(|nid| match doc.nodes.get(nid) {
                    Some(SceneNode::ScaleBar(b)) => chain_scale(doc, tree, &b.panel_id),
                    _ => chain_scale(doc, tree, nid),
                })
                .filter(|s| s.is_finite() && *s > 0.0)
                .unwrap_or(1.0);
            let target_pt = round_dp(((spec.min_font_pt + 1.0) / scale * 1000.0).ceil() / 1000.0, 3);
            let is_linked = first_nid.is_some_and(|n| matches!(doc.nodes.get(n), Some(SceneNode::LinkedPanel(_))));
            if let Some(fid) = fix_id {
                RemediationHint {
                    auto_fixable: true,
                    tool: Some("apply_audit_fixes".into()),
                    parameter: Some("fontPt".into()),
                    suggested_value: Some(json!(target_pt)),
                    hint: format!(
                        "Run apply_audit_fixes with fixIds=[\"{fid}\"] (or update_node fontPt={target_pt}) to meet the {:.1} pt preset floor (+1 pt margin).",
                        spec.min_font_pt
                    ),
                }
            } else if is_linked {
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("link_biosuite_panel".into()),
                    parameter: Some("fontFloorPt".into()),
                    suggested_value: Some(json!(spec.min_font_pt + 1.0)),
                    hint: format!(
                        "Re-export the linked SVG panel from its upstream studio at physical panel dimensions with fontFloorPt >= {:.1} pt.",
                        spec.min_font_pt + 1.0
                    ),
                }
            } else {
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("update_node".into()),
                    parameter: Some("fontPt".into()),
                    suggested_value: Some(json!(target_pt)),
                    hint: format!(
                        "Unlock the node and set fontPt >= {target_pt} pt so effective print type exceeds {:.1} pt.",
                        spec.min_font_pt
                    ),
                }
            }
        }
        Rule::Fig002 => {
            if code == "MISSING_GLYPH" {
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("update_node".into()),
                    parameter: Some("runs".into()),
                    suggested_value: Some(json!("STIX Two Math")),
                    hint: "Replace unsupported Unicode codepoints with characters covered by bundled Arimo or STIX Two Math (or re-export linked SVG with outlined glyphs).".into(),
                }
            } else {
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("update_node".into()),
                    parameter: Some("fontFamily".into()),
                    suggested_value: Some(json!("Arimo")),
                    hint: "Set fontFamily to a portable bundled family (\"Arimo\" for sans-serif labels or \"STIX Two Math\" for mathematical symbols).".into(),
                }
            }
        }
        Rule::Fig003 => match code {
            "STRETCH" => {
                let iso_h = first_nid.and_then(|nid| {
                    let SceneNode::LinkedPanel(p) = doc.nodes.get(nid)? else { return None };
                    let [w, h] = doc.provenance.get(&p.source_id)?.current()?.media.native_px?;
                    let (sx, sy) = axis_scales(doc, tree, geom, nid);
                    let (cw, ch) = crop_of(p);
                    if w > 0 && cw > 0.0 && sy > 0.0 {
                        let v = round_dp((p.width_mm * (h as f64) / (w as f64)) * (ch / cw) * (sx / sy), 3);
                        (v.is_finite() && v > 0.0).then_some(v)
                    } else {
                        None
                    }
                });
                RemediationHint {
                    auto_fixable,
                    tool: Some(if auto_fixable { "apply_audit_fixes" } else { "update_node" }.into()),
                    parameter: Some("heightMm".into()),
                    suggested_value: iso_h.map(|v| json!(v)),
                    hint: match (fix_id, iso_h) {
                        (Some(fid), Some(h)) => format!(
                            "Run apply_audit_fixes with fixIds=[\"{fid}\"] to restore isotropic panel heightMm={h} mm (<= 2% stretch)."
                        ),
                        (_, Some(h)) => format!("Set panel heightMm={h} mm to restore native pixel aspect ratio (<= 2% stretch)."),
                        _ => "Restore isotropic aspect ratio (<= 2% X/Y DPI mismatch) on the raster image.".into(),
                    },
                }
            }
            "PLOS_HIGH" => RemediationHint {
                auto_fixable: false,
                tool: Some("link_biosuite_panel".into()),
                parameter: Some("dpi".into()),
                suggested_value: Some(json!(600)),
                hint: "Downsample or re-link the raster panel at <= 600 DPI (PLOS PACE requires 300-600 DPI).".into(),
            },
            _ => {
                let req_dpi = if code == "LINE_DPI" { 600.0 } else { spec.min_dpi as f64 };
                let max_w_mm = first_nid.and_then(|nid| {
                    let SceneNode::LinkedPanel(p) = doc.nodes.get(nid)? else { return None };
                    let [w, _] = doc.provenance.get(&p.source_id)?.current()?.media.native_px?;
                    let (cw, _) = crop_of(p);
                    (w > 0 && req_dpi > 0.0).then(|| round_dp((w as f64) * cw * 25.4 / req_dpi, 3))
                });
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("link_biosuite_panel".into()),
                    parameter: Some("dpi".into()),
                    suggested_value: Some(json!(req_dpi as u32)),
                    hint: match max_w_mm {
                        Some(mw) => format!(
                            "Re-export raster source at >= {:.0} DPI (or Prefer SVG for plots), or shrink panel widthMm to <= {mw} mm.",
                            req_dpi
                        ),
                        None => format!(
                            "Re-export raster source at >= {:.0} DPI with positive finite panel dimensions.",
                            req_dpi
                        ),
                    },
                }
            }
        },
        Rule::Fig004 => RemediationHint {
            auto_fixable: false,
            tool: Some("apply_theme".into()),
            parameter: Some("paletteId".into()),
            suggested_value: Some(json!("okabe-ito")),
            hint: "Call apply_theme with paletteId=\"okabe-ito\" (or replace red/green categorical fills & strokes with Okabe-Ito blue #0072B2 / vermilion #D55E00 + distinct dash/marker patterns) so CVD deltaE >= 12.".into(),
        },
        Rule::Fig005 => {
            let clearance = metric_val("overflow")
                .map(|o| round_dp(o + 0.5, 3))
                .unwrap_or(1.5);
            RemediationHint {
                auto_fixable: false,
                tool: Some("update_node".into()),
                parameter: Some("originMm".into()),
                suggested_value: Some(json!({"minClearanceMm": clearance})),
                hint: match code {
                    "CLIP" => format!(
                        "Shift label originMm inward by >= {clearance} mm (or widen panel frame / boxWidthMm) so text clears clip boundaries by >= 0.2 mm."
                    ),
                    "OBSCURED" => "Move label above occluding shape in layer order, shift originMm clear of the shape, or set haloHex on the text label.".into(),
                    _ => "Separate overlapping text labels via update_node originMm or align_distribute so glyph intersection <= 0.25 mm^2.".into(),
                },
            }
        }
        Rule::Fig006 => match code {
            "WIDTH" => {
                let hint = match permitted_width_range_mm(doc.journal_preset) {
                    Some((min_w, max_w)) => format!(
                        "Set artboard widthMm within {min_w:.1}..={max_w:.1} mm (nominal {:.1} mm) to match the '{}' journal specification.",
                        spec.width_mm,
                        doc.journal_preset.as_str()
                    ),
                    None => format!(
                        "Set artboard widthMm to {:.1} mm to match the '{}' journal column specification.",
                        spec.width_mm,
                        doc.journal_preset.as_str()
                    ),
                };
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("create_journal_plate".into()),
                    parameter: Some("widthMm".into()),
                    suggested_value: Some(json!(spec.width_mm)),
                    hint,
                }
            }
            "HEIGHT" | "CAPTION_SPACE" => {
                let target_h = if code == "CAPTION_SPACE" {
                    spec.safe_height_mm
                } else {
                    spec.max_height_mm
                };
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("create_journal_plate".into()),
                    parameter: Some("heightMm".into()),
                    suggested_value: Some(json!(target_h)),
                    hint: format!(
                        "Reduce artboard heightMm to <= {:.1} mm to satisfy '{}' page & caption limits.",
                        target_h,
                        doc.journal_preset.as_str()
                    ),
                }
            }
            _ => {
                let shift = round_dp(metric_val("overflow").unwrap_or(0.5) + 0.5, 3);
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("update_node".into()),
                    parameter: Some("originMm".into()),
                    suggested_value: Some(json!({"inwardShiftMm": shift})),
                    hint: format!(
                        "Shift node originMm inward by >= {shift} mm (or scale down) so painted bounds stay inside the {:.1} x {:.1} mm artboard.",
                        doc.artboard.width_mm, doc.artboard.height_mm
                    ),
                }
            }
        },
        Rule::Fig007 => match code {
            "LETTER" => RemediationHint {
                auto_fixable,
                tool: Some(if auto_fixable { "apply_audit_fixes" } else { "update_node" }.into()),
                parameter: Some("panel.letter".into()),
                suggested_value: fix_id.map(|fid| json!([fid])),
                hint: match fix_id {
                    Some(fid) => format!(
                        "Run apply_audit_fixes with fixIds=[\"{fid}\"] to resequence panel letters in row-major reading order."
                    ),
                    None => "Unlock panel groups and assign sequential row-major panel letters matching the journal preset casing.".into(),
                },
            },
            "LABEL_SIZE" => RemediationHint {
                auto_fixable: false,
                tool: Some("update_node".into()),
                parameter: Some("panel.labelPt".into()),
                suggested_value: Some(json!(spec.label_pt)),
                hint: format!(
                    "Set panel badge labelPt to {:.1} pt (accounting for group scale) to match '{}'.",
                    spec.label_pt,
                    doc.journal_preset.as_str()
                ),
            },
            _ => {
                let align_act = if f.metrics.iter().any(|m| m.name.as_str() == "rowOffset") {
                    "align_top"
                } else {
                    "align_left"
                };
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("align_distribute".into()),
                    parameter: Some("action".into()),
                    suggested_value: Some(json!(align_act)),
                    hint: format!(
                        "Call align_distribute with action=\"{align_act}\" on {:?} so row/column offset is <= 0.25 mm.",
                        f.node_ids
                    ),
                }
            }
        },
        Rule::Fig008 => {
            if code == "CONTRAST" || code == "LOW_CONTRAST" {
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("update_node".into()),
                    parameter: Some("haloHex".into()),
                    suggested_value: Some(json!(doc.artboard.background_hex.hex().as_str())),
                    hint: format!(
                        "Darken/lighten text run ink or set haloHex=\"{}\" (haloPt >= 1.5) to achieve WCAG contrast >= 4.5:1.",
                        doc.artboard.background_hex.hex().as_str()
                    ),
                }
            } else {
                let scale = first_nid
                    .map(|nid| match doc.nodes.get(nid) {
                        Some(SceneNode::Connector(_)) => match tree.parent.get(nid) {
                            Some(ParentRef::Group(g)) => chain_scale(doc, tree, g),
                            _ => 1.0,
                        },
                        Some(SceneNode::ScaleBar(b)) => chain_scale(doc, tree, &b.panel_id),
                        _ => chain_scale(doc, tree, nid),
                    })
                    .filter(|s| s.is_finite() && *s > 0.0)
                    .unwrap_or(1.0);
                let target_sw = round_dp((0.5 / scale * 1000.0).ceil() / 1000.0, 3);
                RemediationHint {
                    auto_fixable,
                    tool: Some(if auto_fixable { "apply_audit_fixes" } else { "update_node" }.into()),
                    parameter: Some("strokePt".into()),
                    suggested_value: Some(json!(target_sw)),
                    hint: match fix_id {
                        Some(fid) => format!(
                            "Run apply_audit_fixes with fixIds=[\"{fid}\"] to raise strokePt to {target_sw} pt (>= 0.5 pt effective)."
                        ),
                        None => format!(
                            "Raise stroke width to >= {target_sw} pt (>= 0.5 pt effective print weight)."
                        ),
                    },
                }
            }
        }
        Rule::Fig009 => {
            let suggested_um = first_nid.and_then(|nid| {
                let panel_id = match doc.nodes.get(nid)? {
                    SceneNode::LinkedPanel(p) => &p.id,
                    SceneNode::ScaleBar(b) => &b.panel_id,
                    _ => return None,
                };
                let SceneNode::LinkedPanel(p) = doc.nodes.get(panel_id)? else { return None };
                let ev = doc.provenance.get(&p.source_id)?.current()?;
                let um_px = ev.media.um_per_px.filter(|u| u.is_finite() && *u > 0.0)?;
                let [px_w, _] = ev.media.native_px.filter(|px| px[0] > 0 && px[1] > 0)?;
                let vis = p.crop_rect.map_or(1.0, |c| c.w).max(1e-6);
                let fov_um = (px_w as f64) * vis * um_px;
                // Choose a clean 1-2-5 decade bar spanning ~20% of the field of view.
                let raw = (fov_um * 0.2).max(0.1);
                let exp = 10f64.powf(raw.log10().floor());
                let norm = raw / exp;
                let step = if norm < 1.5 { 1.0 } else if norm < 3.5 { 2.0 } else if norm < 7.5 { 5.0 } else { 10.0 };
                Some(round_dp(step * exp, 3))
            });
            RemediationHint {
                auto_fixable: false,
                tool: Some("add_scale_bar".into()),
                parameter: Some("lengthUm".into()),
                suggested_value: suggested_um.map(|v| json!(v)),
                hint: match (code, suggested_um) {
                    ("NO_BAR", Some(um)) => format!(
                        "Call add_scale_bar on panel {:?} with lengthUm={um} and positive insetMm.",
                        f.node_ids
                    ),
                    ("NO_BAR", None) => "Re-import microscopy PNG with positive finite calibration.umPerPx (osi-handoff-v2) and attach a scale bar via add_scale_bar.".into(),
                    (_, Some(um)) => format!(
                        "Reduce scale bar lengthUm to <= {um} um (or reduce insetMm) so the scale bar fits strictly inside the microscopy panel."
                    ),
                    _ => "Ensure microscopy media has finite positive umPerPx + nativePx and choose a positive lengthUm that fits inside the panel bounds.".into(),
                },
            }
        }
        Rule::Fig010 => {
            if code == "CREDITS_PRESENT" {
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("generate_attribution_credit".into()),
                    parameter: None,
                    suggested_value: None,
                    hint: "Call generate_attribution_credit and include the emitted attribution lines in the manuscript figure legend or Methods.".into(),
                }
            } else {
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("generate_attribution_credit".into()),
                    parameter: Some("attribution".into()),
                    suggested_value: None,
                    hint: "Ensure every placed icon references a valid attribution ledger entry with canonical Creative Commons license URL and non-empty modifications_history.".into(),
                }
            }
        }
        Rule::Fig011 => RemediationHint {
            auto_fixable: false,
            tool: Some("refresh_linked_panels".into()),
            parameter: Some("nodeIds".into()),
            suggested_value: Some(json!(f.node_ids)),
            hint: match code {
                "HASH_MISMATCH_TAMPERED" => "Quarantined media digest mismatch: re-pull or re-ingest the verified panel from its upstream studio via refresh_linked_panels or osi-handoff-v2.".into(),
                "MISSING_MEDIA" => format!(
                    "Cached rendition missing: call refresh_linked_panels with nodeIds={:?} or open from a portable .figsmithz archive.",
                    f.node_ids
                ),
                _ => format!(
                    "Upstream source changed or moved: call refresh_linked_panels with nodeIds={:?} to synchronize SHA-256 provenance.",
                    f.node_ids
                ),
            },
        },
        Rule::Fig012 => RemediationHint {
            auto_fixable: false,
            tool: Some("refresh_linked_panels".into()),
            parameter: Some("nodeIds".into()),
            suggested_value: Some(json!(f.node_ids)),
            hint: format!(
                "Resolve upstream scientific QC findings in the producer studio for {:?}, re-export, and call refresh_linked_panels.",
                f.node_ids
            ),
        },
        Rule::Fig013 => match code {
            "SCOPE_CROSS_PANEL_ONLY" => RemediationHint {
                auto_fixable: false,
                tool: None,
                parameter: None,
                suggested_value: None,
                hint: "Informational: cross-panel dihedral duplication screening completed; run Pixelogy forensic scan for intra-panel splice/seam checks if needed.".into(),
            },
            _ => RemediationHint {
                auto_fixable: false,
                tool: Some("delete_nodes".into()),
                parameter: Some("zoomSource".into()),
                suggested_value: Some(json!(f.node_ids)),
                hint: format!(
                    "Duplicate or spliced raster content across {:?}: replace with distinct biological replicate media, or declare zoomSource + strict cropRect if this panel is an intentional zoom inset.",
                    f.node_ids
                ),
            },
        },
        Rule::Fig014 => match code {
            "SIZE" => {
                let next_dpi = match target.dpi {
                    Some(d) if d > 450 => 450,
                    _ => 300,
                };
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("export_figure".into()),
                    parameter: Some("target.dpi".into()),
                    suggested_value: Some(json!(next_dpi)),
                    hint: format!(
                        "Reduce export target.dpi to {next_dpi} (or export vector PDF/SVG) to stay under the preset byte budget."
                    ),
                }
            }
            "STEPPED_DOWN" => RemediationHint {
                auto_fixable: false,
                tool: None,
                parameter: Some("target.dpi".into()),
                suggested_value: metric_val("dpi").map(|d| json!(d as u32)),
                hint: "Export automatically stepped down DPI to satisfy the venue file-size cap; verify small labels remain sharp at the stepped-down DPI.".into(),
            },
            _ => {
                let suggested_target = if doc.journal_preset == Preset::PlosPace {
                    json!({"format": "tiff", "dpi": 300})
                } else if target.is_raster() {
                    json!({"format": target.format, "dpi": spec.min_dpi.max(300)})
                } else {
                    json!({"format": target.format, "dpi": null})
                };
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("export_figure".into()),
                    parameter: Some("target".into()),
                    suggested_value: Some(suggested_target.clone()),
                    hint: format!(
                        "Use preset-compliant export target {} (for plos-pace, also ensure white artboard background and 300/450/600 DPI TIFF).",
                        suggested_target
                    ),
                }
            }
        },
        Rule::Fig015 => match code {
            "DISTORTION" => {
                let undistorted_h = first_nid.and_then(|nid| {
                    let SceneNode::LinkedPanel(p) = doc.nodes.get(nid)? else { return None };
                    let src = doc.provenance.get(&p.source_id)?;
                    let ev = src.current()?;
                    let (nw, nh) = match ev.media.native_px {
                        Some([w, h]) => (w as f64, h as f64),
                        None => (src.render.width_mm, src.render.height_mm),
                    };
                    let (sx, sy) = axis_scales(doc, tree, geom, nid);
                    let (cw, ch) = crop_of(p);
                    if nw > 0.0 && nh > 0.0 && cw > 0.0 && ch > 0.0 && sy > 0.0 {
                        let v = round_dp((p.width_mm * nh * ch * sx) / (nw * cw * sy), 3);
                        (v.is_finite() && v > 0.0).then_some(v)
                    } else {
                        None
                    }
                });
                RemediationHint {
                    auto_fixable: false,
                    tool: Some("update_node".into()),
                    parameter: Some("heightMm".into()),
                    suggested_value: undistorted_h.map(|v| json!(v)),
                    hint: match undistorted_h {
                        Some(h) => format!(
                            "Set plot panel heightMm={h} mm (or re-render upstream at exact panel dimensions) so aspect distortion <= 3%."
                        ),
                        None => "Restore positive finite aspect-locked widthMm/heightMm on the plot panel (distortion <= 3%).".into(),
                    },
                }
            }
            "CROSSINGS" => RemediationHint {
                auto_fixable: false,
                tool: Some("connect_nodes".into()),
                parameter: Some("route".into()),
                suggested_value: Some(json!("orthogonal")),
                hint: "Reorder pathway nodes along their signaling flow or switch connectors to route=\"orthogonal\" so per-panel edge crossings <= 4.".into(),
            },
            _ => {
                let mut visible_panels: Vec<(Id, BoxMm, String)> = Vec::new();
                for nid in &tree.order {
                    if !tree.effective_visible(doc, nid) {
                        continue;
                    }
                    if let Some(SceneNode::Group(g)) = doc.nodes.get(nid) {
                        if let Some(p) = &g.panel {
                            if let Some(tf) = geom.world.get(nid) {
                                visible_panels.push((nid.clone(), tf.map_box(&p.frame), p.letter.clone()));
                            }
                        }
                    }
                }
                let boxes: Vec<(Id, BoxMm)> = visible_panels.iter().map(|p| (p.0.clone(), p.1)).collect();
                let order_ids = panel_reading_order(&boxes);
                let expected_refs: Vec<String> = order_ids
                    .iter()
                    .filter_map(|id| visible_panels.iter().find(|p| &p.0 == id).map(|p| p.2.clone()))
                    .collect();
                RemediationHint {
                    auto_fixable: false,
                    tool: None,
                    parameter: Some("captionPanelRefs".into()),
                    suggested_value: Some(json!(expected_refs)),
                    hint: format!(
                        "Update captionPanelRefs to match visible unique panel letters {:?} 1:1.",
                        expected_refs
                    ),
                }
            }
        },
    }
}

#[cfg(test)]
mod p1a_auditor_tests {
    use super::*;
    use crate::schema::{
        Baseline, FillGradient, GradientStop, GroupNode, Layer, Paint, PaletteId, Run,
        SchemaVersion, ShapeNode, TextAlign,
    };

    fn mk_id(s: &str) -> Id {
        Id::new(s).unwrap()
    }

    fn mk_doc(preset: Preset) -> FigSmithDocV1 {
        FigSmithDocV1 {
            schema_version: SchemaVersion::V1,
            document_id: mk_id("p1a-test"),
            title: "P1-A Test".into(),
            journal_preset: preset,
            artboard: preset.default_artboard(),
            artboards: None,
            theme: PaletteId::OkabeIto.theme(),
            layers: vec![Layer {
                id: mk_id("layer0"),
                name: "Main".into(),
                visible: true,
                locked: false,
                roots: vec![],
            }],
            nodes: BTreeMap::new(),
            attribution: BTreeMap::new(),
            provenance: BTreeMap::new(),
            caption_panel_refs: None,
            symbols: None,
            motion: None,
            motion_hooks: None,
        }
    }

    fn add_root(doc: &mut FigSmithDocV1, node: SceneNode) {
        let nid = node.id().clone();
        doc.layers[0].roots.push(nid.clone());
        doc.nodes.insert(nid, node);
    }

    fn mk_rect(
        id: &str,
        rect: [f64; 4],
        fill: Option<&str>,
        opacity: f64,
        blend_mode: Option<BlendMode>,
    ) -> ShapeNode {
        let [x, y, w, h] = rect;
        ShapeNode {
            id: mk_id(id),
            name: id.into(),
            visible: true,
            locked: false,
            opacity,
            credit_ids: vec![],
            origin_mm: [x, y],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            kind: ShapeKind::Rect,
            width_mm: w,
            height_mm: h,
            radius_mm: 0.0,
            corner_radius_mm: None,
            fill: fill.map(|hex| Paint::hex(&HexColor::new(hex).unwrap())),
            stroke: None,
            stroke_pt: 0.0,
            stroke_dash: None,
            dash: None,
            blend_mode,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
            sides: None,
            inner_radius_ratio: None,
            visual_role: None,
            editorial_shader: None,
        }
    }

    fn mk_text(id: &str, x: f64, y: f64, font_pt: f64, ink: &str) -> TextNode {
        TextNode {
            id: mk_id(id),
            name: id.into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [x, y],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            runs: vec![Run {
                text: "Label".into(),
                bold: false,
                italic: false,
                baseline: Baseline::Normal,
                ink: Paint::hex(&HexColor::new(ink).unwrap()),
            }],
            font_pt,
            align: TextAlign::Left,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            font_family: None,
            box_width_mm: None,
            line_height: None,
            letter_spacing_em: None,
            path_id: None,
            path_offset: None,
            halo_hex: None,
            halo_pt: None,
            bio_typeset: None,
            outlined: None,
            species_mode: None,
            visual_role: None,
            editorial_shader: None,
        }
    }

    struct StubGlyphs;
    impl GlyphCoverage for StubGlyphs {
        fn missing_glyphs(&self, _: &str, _: bool, _: bool) -> Vec<char> {
            vec![]
        }
    }

    struct StubMetrics;
    impl TextMetrics for StubMetrics {
        fn text_box(&self, node: &TextNode) -> BoxMm {
            HeuristicTextMetrics::default().text_box(node)
        }
        fn is_shaped(&self) -> bool {
            true
        }
    }

    fn run_audit(doc: &FigSmithDocV1) -> Report {
        let g = StubGlyphs;
        let m = StubMetrics;
        let inputs = AuditInputs {
            glyphs: Some(&g),
            text_metrics: Some(&m),
            ..AuditInputs::default()
        };
        audit(doc, Target::svg(), &inputs).unwrap()
    }

    #[test]
    fn fig008_background_at_composites_translucent_normal_solid_overlays() {
        // 1. Light translucent blue tint (alpha=0.15) over white artboard with dark text:
        //    must complete cleanly (not Incomplete) and pass contrast.
        let mut d = mk_doc(Preset::Nature2Col);
        add_root(
            &mut d,
            SceneNode::Shape(mk_rect("tint", [5.0, 5.0, 60.0, 30.0], Some("#0072B2"), 0.15, None)),
        );
        add_root(&mut d, SceneNode::Text(mk_text("lbl", 10.0, 15.0, 8.0, "#111827")));
        let r = run_audit(&d);
        assert_eq!(r.check(Rule::Fig008).status, CheckStatus::Complete);
        assert!(r.score.is_some());
        assert!(r.codes(Rule::Fig008).is_empty(), "{:?}", r.codes(Rule::Fig008));

        // 2. Dark translucent overlay (alpha=0.85 of #000000 -> #262626 over white) with black text:
        //    must complete and detect real CONTRAST error!
        let mut d_dark = mk_doc(Preset::Nature2Col);
        add_root(
            &mut d_dark,
            SceneNode::Shape(mk_rect("scrim", [5.0, 5.0, 60.0, 30.0], Some("#000000"), 0.85, None)),
        );
        add_root(&mut d_dark, SceneNode::Text(mk_text("lbl", 10.0, 15.0, 8.0, "#000000")));
        let r_dark = run_audit(&d_dark);
        assert_eq!(r_dark.check(Rule::Fig008).status, CheckStatus::Complete);
        assert!(r_dark.codes(Rule::Fig008).contains(&"CONTRAST"));

        // 3. Stacked translucent normal overlays (0.5 black over 0.5 black over white -> 0.25 white = #404040)
        //    with black text -> contrast ~1.88 < 3.0 -> CONTRAST error, still Complete.
        let mut d_stack = mk_doc(Preset::Nature2Col);
        add_root(
            &mut d_stack,
            SceneNode::Shape(mk_rect("s1", [5.0, 5.0, 60.0, 30.0], Some("#000000"), 0.5, None)),
        );
        add_root(
            &mut d_stack,
            SceneNode::Shape(mk_rect("s2", [5.0, 5.0, 60.0, 30.0], Some("#000000"), 0.5, None)),
        );
        add_root(&mut d_stack, SceneNode::Text(mk_text("lbl", 10.0, 15.0, 8.0, "#000000")));
        let r_stack = run_audit(&d_stack);
        assert_eq!(r_stack.check(Rule::Fig008).status, CheckStatus::Complete);
        assert!(r_stack.codes(Rule::Fig008).contains(&"CONTRAST"));

        // 4. Non-Normal blend mode (Multiply) still marks FIG-008 Incomplete (Unsupported).
        let mut d_mul = mk_doc(Preset::Nature2Col);
        add_root(
            &mut d_mul,
            SceneNode::Shape(mk_rect(
                "mul",
                [5.0, 5.0, 60.0, 30.0],
                Some("#0072B2"),
                0.5,
                Some(BlendMode::Multiply),
            )),
        );
        add_root(&mut d_mul, SceneNode::Text(mk_text("lbl", 10.0, 15.0, 8.0, "#111827")));
        let r_mul = run_audit(&d_mul);
        assert_eq!(r_mul.check(Rule::Fig008).status, CheckStatus::Incomplete);
        assert_eq!(r_mul.check(Rule::Fig008).reason, Some(Reason::Unsupported));

        // 5. Translucent gradient fill still marks FIG-008 Incomplete (Unsupported).
        let mut d_grad = mk_doc(Preset::Nature2Col);
        let mut gs = mk_rect("grad", [5.0, 5.0, 60.0, 30.0], None, 0.5, None);
        gs.fill_gradient = Some(FillGradient::Linear {
            angle_deg: 0.0,
            stops: vec![
                GradientStop {
                    offset: 0.0,
                    color: Paint::hex(&HexColor::new("#0072B2").unwrap()),
                    opacity: Some(1.0),
                },
                GradientStop {
                    offset: 1.0,
                    color: Paint::hex(&HexColor::new("#FFFFFF").unwrap()),
                    opacity: Some(1.0),
                },
            ],
        });
        add_root(&mut d_grad, SceneNode::Shape(gs));
        add_root(&mut d_grad, SceneNode::Text(mk_text("lbl", 10.0, 15.0, 8.0, "#111827")));
        let r_grad = run_audit(&d_grad);
        assert_eq!(r_grad.check(Rule::Fig008).status, CheckStatus::Incomplete);
        assert_eq!(r_grad.check(Rule::Fig008).reason, Some(Reason::Unsupported));

        // 6. Non-rectangular (ellipse) clip on covering shape still marks FIG-008 Incomplete.
        let mut d_clip = mk_doc(Preset::Nature2Col);
        let mut mask_ellipse = mk_rect("mask_e", [5.0, 5.0, 60.0, 30.0], Some("#000000"), 1.0, None);
        mask_ellipse.kind = ShapeKind::Ellipse;
        let fill_rect = mk_rect("fill_r", [5.0, 5.0, 60.0, 30.0], Some("#0072B2"), 0.5, None);
        d_clip.nodes.insert(mk_id("mask_e"), SceneNode::Shape(mask_ellipse));
        d_clip.nodes.insert(mk_id("fill_r"), SceneNode::Shape(fill_rect));
        add_root(
            &mut d_clip,
            SceneNode::Group(GroupNode {
                id: mk_id("gclip"),
                name: "Clipped".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [0.0, 0.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                children: vec![mk_id("mask_e"), mk_id("fill_r")],
                panel: None,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                clip_child_id: Some(mk_id("mask_e")),
                symbol_ref: None,
                repeat: None,
                boolean_op: None,
                visual_role: None,
                editorial_shader: None,
            }),
        );
        add_root(&mut d_clip, SceneNode::Text(mk_text("lbl", 10.0, 15.0, 8.0, "#111827")));
        let r_clip = run_audit(&d_clip);
        assert_eq!(r_clip.check(Rule::Fig008).status, CheckStatus::Incomplete);
        assert_eq!(r_clip.check(Rule::Fig008).reason, Some(Reason::Unsupported));
    }

    #[test]
    fn fig006_plos_pace_honors_permitted_width_range() {
        for w in [66.8, 83.0, 132.1, 180.0, 190.5] {
            let mut d = mk_doc(Preset::PlosPace);
            d.artboard.width_mm = w;
            d.artboard.height_mm = 120.0;
            let r = run_audit(&d);
            assert!(
                !r.codes(Rule::Fig006).contains(&"WIDTH"),
                "PLOS width {w} mm should be permitted, got {:?}",
                r.errors
            );
        }
        // Below lower bound (66.8 mm) -> WIDTH error with Relation::Lt.
        let mut d_lo = mk_doc(Preset::PlosPace);
        d_lo.artboard.width_mm = 65.0;
        let r_lo = run_audit(&d_lo);
        let f_lo = r_lo.errors.iter().find(|f| f.code.as_str() == "WIDTH").unwrap();
        assert_eq!(f_lo.metrics[0].relation, Relation::Lt);
        assert_eq!(f_lo.metrics[0].limit, Some(66.8));

        // Above upper bound (190.5 mm) -> WIDTH error with Relation::Gt.
        let mut d_hi = mk_doc(Preset::PlosPace);
        d_hi.artboard.width_mm = 192.0;
        let r_hi = run_audit(&d_hi);
        let f_hi = r_hi.errors.iter().find(|f| f.code.as_str() == "WIDTH").unwrap();
        assert_eq!(f_hi.metrics[0].relation, Relation::Gt);
        assert_eq!(f_hi.metrics[0].limit, Some(190.5));
    }

    #[test]
    fn chain_scale_composes_opposing_anisotropic_transforms_accurately() {
        // Parent scales (2.0, 0.5), child scales (0.5, 2.0) -> composed linear matrix is I (min sv = 1.0),
        // NOT 0.5 * 0.5 = 0.25!
        let mut d = mk_doc(Preset::Nature2Col);
        let mut txt = mk_text("t", 10.0, 10.0, 7.0, "#111827");
        txt.scale_x = Some(0.5);
        txt.scale_y = Some(2.0);
        d.nodes.insert(mk_id("t"), SceneNode::Text(txt));
        add_root(
            &mut d,
            SceneNode::Group(GroupNode {
                id: mk_id("g"),
                name: "Aniso".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [0.0, 0.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                children: vec![mk_id("t")],
                panel: None,
                blend_mode: None,
                scale_x: Some(2.0),
                scale_y: Some(0.5),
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
        let tree = SceneTree::build(&d).unwrap();
        let cs = chain_scale(&d, &tree, &mk_id("t"));
        assert!((cs - 1.0).abs() < 1e-9, "expected composed min sv = 1.0, got {cs}");
        // Effective font size is 7.0 pt (>= 6.0 pt Nature safe floor), so FIG-001 must be clean.
        let r = run_audit(&d);
        assert!(r.codes(Rule::Fig001).is_empty(), "{:?}", r.errors);

        // Rotated 90 deg parent (2.0, 0.5) + child (2.0, 0.5) also cancels to 1.0.
        if let Some(SceneNode::Group(g)) = d.nodes.get_mut("g") {
            g.rotation_deg = 90.0;
            g.origin_mm = [50.0, 50.0];
        }
        if let Some(SceneNode::Text(t)) = d.nodes.get_mut("t") {
            t.scale_x = Some(2.0);
            t.scale_y = Some(0.5);
            t.rotation_deg = 90.0;
        }
        let tree2 = SceneTree::build(&d).unwrap();
        let cs2 = chain_scale(&d, &tree2, &mk_id("t"));
        assert!((cs2 - 1.0).abs() < 1e-9, "expected rotated cancelling sv = 1.0, got {cs2}");

        // Aligned anisotropy (2.0, 0.5) * (2.0, 0.5) -> diag(4.0, 0.25) -> min sv = 0.25.
        if let Some(SceneNode::Group(g)) = d.nodes.get_mut("g") {
            g.rotation_deg = 0.0;
        }
        if let Some(SceneNode::Text(t)) = d.nodes.get_mut("t") {
            t.rotation_deg = 0.0;
        }
        let tree3 = SceneTree::build(&d).unwrap();
        let cs3 = chain_scale(&d, &tree3, &mk_id("t"));
        assert!((cs3 - 0.25).abs() < 1e-9, "expected aligned min sv = 0.25, got {cs3}");
    }
}
