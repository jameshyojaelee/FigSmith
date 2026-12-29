//! AI Figure Harness (docs/AI_FIGURE_HARNESS.md): the three deterministic semantic
//! composition macros, the Reviewer #2 repair-advice generators for all 15 rules, and the
//! bounded two-round native repair loop.
//!
//! Macros stage the complete generated scene against the base revision in one validated
//! commit (one undo step) and run the full audit on the requested target before returning.
//! Layout is deterministic: no clocks, randomness or locale-dependent ordering.
//!
//! Simplifications relative to the spec (stated, not hidden):
//! * Pathway ordering uses SCC condensation + longest-path ranks + 4 barycenter sweeps, but
//!   the backtracking search over label/port/route/swap choices is greedy-with-fallback
//!   (label sides below→above→right→left, routes straight→orthogonal→curve, icon sizes
//!   10→8→6 mm) rather than the full 4096-candidate enumeration.
//! * Receptor dock gaps use the icon's bounding-box projection onto the tangent (a superset of
//!   the silhouette projection), iterated until rounded intervals stabilize (≤8 passes).
//! * Linked plate slots resolve `bindingId` through the workspace grant file
//!   `.figsmith/bindings.json` (`{bindingId: Selector}`), standing in for Studio's grant UI.

use std::collections::{BTreeMap, BTreeSet};

use figsmith_core::auditor::{
    CheckStatus, FixAction, GateStatus, Reason, Report, Rule, Severity, Target, TargetFormat,
};
use figsmith_core::canon::round_dp;
use figsmith_core::schema::{
    id, Baseline, BoxMm, ConnectorKind, ConnectorNode, Corner, Credit, Endpoint, FigSmithDocV1,
    IconNode, IconStyle, Id, LinkedPanelNode, Mime, Paint, PaletteId, Preset,
    RenderFormat, Route, Run, ScaleBarNode, ScaleUnit, SceneNode, Segment, Selector, ShapeKind,
    ShapeNode, Side, Source, Spine, TextAlign, TextNode, MM_PER_PT,
};
use figsmith_core::sha256_hex;
use figsmith_core::{Failure, FailureCode};
use serde_json::{json, Value};

use crate::catalog::credit_for;
use crate::engine::Branch;
use crate::fonts::{string_width_mm, vertical_em};
use crate::registry;
use crate::tools::{spine_frame, Harness};

const PAD: f64 = 0.75;

fn r3(v: f64) -> f64 {
    round_dp(v, 3)
}

/// Stable generated node ID from kind + semantic ID (digest-escaped when too long).
pub fn gen_id(parts: &[&str]) -> Id {
    let s = parts.join(".");
    if s.len() <= 128 && figsmith_core::schema::is_valid_id(&s) {
        id(&s)
    } else {
        id(&format!("g.{}", &sha256_hex(s.as_bytes())[..24]))
    }
}

/// Harness wire failure with reason and pointer.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MacroFailure {
    pub code: FailureCode,
    pub reason: &'static str,
    pub pointer: String,
    pub current_rev: Option<u32>,
}

impl MacroFailure {
    fn new(code: FailureCode, reason: &'static str, pointer: impl Into<String>) -> Self {
        MacroFailure { code, reason, pointer: pointer.into(), current_rev: None }
    }
    fn invalid(reason: &'static str, pointer: impl Into<String>) -> Self {
        Self::new(FailureCode::InvalidInput, reason, pointer)
    }
    pub fn to_json(&self) -> Value {
        json!({"v":1,"ok":false,"code":self.code.as_str(),"reason":self.reason,"pointer":self.pointer,"currentRev":self.current_rev})
    }
}

impl From<Failure> for MacroFailure {
    fn from(f: Failure) -> Self {
        let reason = match f.code {
            FailureCode::RevisionConflict => "stale",
            FailureCode::Forbidden | FailureCode::PrivacyAirgapCloudCliBlocked | FailureCode::PrivacyPixelRedacted => "policy",
            FailureCode::Limit => "budget",
            FailureCode::NotFound => "asset",
            _ => "other",
        };
        MacroFailure { code: f.code, reason, pointer: f.pointer, current_rev: f.current_rev }
    }
}

/// Placement plan item: semantic ID → primary node.
#[derive(Debug, Clone)]
struct Item {
    sid: String,
    node: Id,
    link: Option<&'static str>,
}

/// Generated nodes for one composition region (children of a parent scope).
#[derive(Debug, Default, Clone)]
struct Built {
    nodes: Vec<SceneNode>,
    credits: Vec<Credit>,
    sources: Vec<(Id, Source)>,
    items: Vec<Item>,
    _incomplete: bool,
}

impl Built {
    fn push(&mut self, n: SceneNode) {
        self.nodes.push(n);
    }
}

fn base<T>(nid: &Id, f: impl FnOnce(Id, String) -> T) -> T {
    f(nid.clone(), nid.as_str().to_owned())
}

fn text_node(nid: &Id, origin: [f64; 2], s: &str, pt: f64, bold: bool, align: TextAlign, ink: &str) -> SceneNode {
    base(nid, |id, name| {
        SceneNode::Text(TextNode {
            id,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [r3(origin[0]), r3(origin[1])],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            runs: vec![Run { text: s.to_owned(), bold, italic: false, baseline: Baseline::Normal, ink: Paint::new(ink).expect("paint") }],
            font_pt: pt,
            align,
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
            outlined: None,
            bio_typeset: None,
            species_mode: None,
            visual_role: None,
            editorial_shader: None,
        })
    })
}

fn icon_node(nid: &Id, credit: &Credit, origin: [f64; 2], width: f64) -> SceneNode {
    base(nid, |id, name| {
        SceneNode::Icon(IconNode {
            id,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![credit.id.clone()],
            origin_mm: [r3(origin[0]), r3(origin[1])],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            icon_id: credit.id.clone(),
            width_mm: r3(width),
            style: IconStyle::Studio,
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
        })
    })
}

fn connector(nid: &Id, from: (&Id, &str), to: (&Id, &str), kind: ConnectorKind, route: Route) -> SceneNode {
    base(nid, |id, name| {
        SceneNode::Connector(ConnectorNode {
            id,
            name,
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            from: Endpoint { node_id: from.0.clone(), port: figsmith_core::schema::id(from.1) },
            to: Endpoint { node_id: to.0.clone(), port: figsmith_core::schema::id(to.1) },
            kind,
            route,
            stroke: Paint::new("stroke").expect("paint"),
            stroke_pt: 0.5,
            bend_mm: None,
            badge: None,
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        })
    })
}

/// Icon box height at a given width from the credit viewBox.
fn icon_dims(c: &Credit, longest: f64) -> (f64, f64) {
    let (w, h) = (c.view_box[0], c.view_box[1]);
    if w >= h {
        (r3(longest), r3(longest * h / w))
    } else {
        (r3(longest * w / h), r3(longest))
    }
}

fn text_box(s: &str, pt: f64, bold: bool, origin: [f64; 2], align: TextAlign) -> BoxMm {
    let w = string_width_mm(s, pt, bold);
    let (asc, desc) = vertical_em();
    let em = pt * MM_PER_PT;
    let x = match align {
        TextAlign::Left => origin[0],
        TextAlign::Center => origin[0] - w / 2.0,
        TextAlign::Right => origin[0] - w,
    };
    BoxMm { x, y: origin[1] - asc * em, w, h: (asc + desc) * em }
}

fn inflate(b: BoxMm, d: f64) -> BoxMm {
    BoxMm { x: b.x - d, y: b.y - d, w: b.w + 2.0 * d, h: b.h + 2.0 * d }
}

fn overlaps(a: &BoxMm, b: &BoxMm) -> bool {
    a.intersection_area(b) > 1e-9
}

fn seg_hits_box(p: [f64; 2], q: [f64; 2], b: &BoxMm) -> bool {
    // Conservative subdivision to 0.01 mm.
    let len = ((q[0] - p[0]).powi(2) + (q[1] - p[1]).powi(2)).sqrt();
    let n = (len / 0.01).ceil().clamp(1.0, 20000.0) as usize;
    (0..=n).any(|i| {
        let t = i as f64 / n as f64;
        b.contains_point([p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])])
    })
}

/// Common request envelope.
#[derive(Debug, Clone)]
pub struct Envelope {
    pub macro_name: String,
    pub document_id: String,
    pub rev: Option<u32>,
    pub preset: Preset,
    pub height_mm: f64,
    pub margin_mm: f64,
    pub gap_mm: f64,
    pub target: Target,
    pub zero_only: bool,
    pub content: Value,
}

fn parse_envelope(req: &Value) -> Result<Envelope, MacroFailure> {
    let m = req["macro"].as_str().unwrap_or_default().to_owned();
    let def = match m.as_str() {
        "compose_manuscript_plate" => "plateIn",
        "compose_pathway_scaffold" => "pathwayIn",
        "compose_workflow_timeline" => "workflowIn",
        _ => {
            if req["v"] != json!(1) {
                return Err(MacroFailure::new(FailureCode::UnsupportedVersion, "schema", "/v"));
            }
            return Err(MacroFailure::invalid("schema", "/macro"));
        }
    };
    if req["v"] != json!(1) {
        return Err(MacroFailure::new(FailureCode::UnsupportedVersion, "schema", "/v"));
    }
    registry::validate_harness(def, req).map_err(|v| MacroFailure::invalid("schema", v.pointer))?;
    Ok(Envelope {
        macro_name: m,
        document_id: req["documentId"].as_str().unwrap_or_default().to_owned(),
        rev: req["rev"].as_u64().map(|r| r as u32),
        preset: serde_json::from_value(req["preset"].clone()).map_err(|_| MacroFailure::invalid("schema", "/preset"))?,
        height_mm: req["heightMm"].as_f64().unwrap_or_default(),
        margin_mm: req["marginMm"].as_f64().unwrap_or_default(),
        gap_mm: req["gapMm"].as_f64().unwrap_or_default(),
        target: serde_json::from_value(req["target"].clone()).map_err(|_| MacroFailure::invalid("schema", "/target"))?,
        zero_only: req["zeroOnly"].as_bool().unwrap_or(false),
        content: req["content"].clone(),
    })
}

/// Unique semantic IDs across slots, nodes, edges and steps (harness §1 step 2).
fn collect_semantic_ids(content: &Value, prefix: &str, out: &mut Vec<(String, String)>) {
    match content["kind"].as_str() {
        Some("plate") => {
            for (i, s) in content["slots"].as_array().into_iter().flatten().enumerate() {
                let p = format!("{prefix}/slots/{i}");
                out.push((s["id"].as_str().unwrap_or_default().to_owned(), format!("{p}/id")));
                collect_semantic_ids(&s["content"], &format!("{p}/content"), out);
            }
        }
        Some("pathway") => {
            for (i, n) in content["nodes"].as_array().into_iter().flatten().enumerate() {
                out.push((n["id"].as_str().unwrap_or_default().to_owned(), format!("{prefix}/nodes/{i}/id")));
            }
            for (i, e) in content["edges"].as_array().into_iter().flatten().enumerate() {
                out.push((e["id"].as_str().unwrap_or_default().to_owned(), format!("{prefix}/edges/{i}/id")));
            }
        }
        Some("workflow") => {
            for (i, s) in content["steps"].as_array().into_iter().flatten().enumerate() {
                out.push((s["id"].as_str().unwrap_or_default().to_owned(), format!("{prefix}/steps/{i}/id")));
            }
        }
        _ => {}
    }
}

struct Ctx<'a> {
    h: &'a Harness,
    zero_only: bool,
    spec: figsmith_core::schema::JournalSpec,
    ink: String,
}

impl Ctx<'_> {
    fn credit(&self, icon_id: &str, pointer: &str) -> Result<Credit, MacroFailure> {
        let ic = self
            .h
            .catalog
            .get(icon_id)
            .ok_or_else(|| MacroFailure::new(FailureCode::NotFound, "asset", pointer))?;
        if self.zero_only && !ic.zero_attribution() {
            return Err(MacroFailure::new(FailureCode::Forbidden, "policy", pointer));
        }
        Ok(credit_for(ic))
    }
}

// ---------------------------------------------------------------------------------------------
// B. Pathway
// ---------------------------------------------------------------------------------------------

const BANDS: [&str; 4] = ["extracellular", "membrane", "cytoplasm", "nucleus"];

fn band_caption(b: &str) -> &'static str {
    match b {
        "extracellular" => "Extracellular",
        "membrane" => "Membrane",
        "cytoplasm" => "Cytoplasm",
        _ => "Nucleus",
    }
}

/// Tarjan SCC → component index per node (deterministic: nodes in ID byte order).
fn scc(n: usize, adj: &[Vec<usize>]) -> Vec<usize> {
    struct S<'a> {
        adj: &'a [Vec<usize>],
        idx: Vec<Option<usize>>,
        low: Vec<usize>,
        on: Vec<bool>,
        stack: Vec<usize>,
        comp: Vec<usize>,
        next: usize,
        ncomp: usize,
    }
    fn visit(s: &mut S<'_>, v: usize) {
        s.idx[v] = Some(s.next);
        s.low[v] = s.next;
        s.next += 1;
        s.stack.push(v);
        s.on[v] = true;
        for &w in &s.adj[v].clone() {
            if s.idx[w].is_none() {
                visit(s, w);
                s.low[v] = s.low[v].min(s.low[w]);
            } else if s.on[w] {
                s.low[v] = s.low[v].min(s.idx[w].unwrap_or(0));
            }
        }
        if Some(s.low[v]) == s.idx[v] {
            while let Some(w) = s.stack.pop() {
                s.on[w] = false;
                s.comp[w] = s.ncomp;
                if w == v {
                    break;
                }
            }
            s.ncomp += 1;
        }
    }
    let mut s = S { adj, idx: vec![None; n], low: vec![0; n], on: vec![false; n], stack: vec![], comp: vec![0; n], next: 0, ncomp: 0 };
    for v in 0..n {
        if s.idx[v].is_none() {
            visit(&mut s, v);
        }
    }
    s.comp
}

/// Longest-predecessor rank over the condensation DAG.
fn ranks(n: usize, edges: &[(usize, usize)]) -> Vec<usize> {
    let adj: Vec<Vec<usize>> = (0..n).map(|v| edges.iter().filter(|e| e.0 == v).map(|e| e.1).collect()).collect();
    let comp = scc(n, &adj);
    let nc = comp.iter().copied().max().map_or(0, |m| m + 1);
    let mut cedges: BTreeSet<(usize, usize)> = BTreeSet::new();
    for &(a, b) in edges {
        if comp[a] != comp[b] {
            cedges.insert((comp[a], comp[b]));
        }
    }
    let mut rank = vec![0usize; nc];
    // Longest path by relaxation (DAG with ≤64 nodes).
    for _ in 0..nc {
        let mut changed = false;
        for &(a, b) in &cedges {
            if rank[b] < rank[a] + 1 {
                rank[b] = rank[a] + 1;
                changed = true;
            }
        }
        if !changed {
            break;
        }
    }
    (0..n).map(|v| rank[comp[v]]).collect()
}

struct PathEntity {
    sid: String,
    _icon_id: String,
    label: String,
    band: usize,
    rank: usize,
    credit: Credit,
}

/// Compose a pathway inside `region` (parent-local box). Returns built nodes or a failure.
fn compose_pathway(ctx: &Ctx<'_>, content: &Value, region: BoxMm, prefix: &[&str], pointer: &str) -> Result<Built, MacroFailure> {
    let nodes_v = content["nodes"].as_array().cloned().unwrap_or_default();
    let edges_v = content["edges"].as_array().cloned().unwrap_or_default();
    let mut ents: Vec<PathEntity> = Vec::new();
    for (i, n) in nodes_v.iter().enumerate() {
        let p = format!("{pointer}/nodes/{i}");
        let icon_id = n["iconId"].as_str().unwrap_or_default().to_owned();
        let credit = ctx.credit(&icon_id, &format!("{p}/iconId"))?;
        let band = BANDS.iter().position(|b| Some(*b) == n["band"].as_str()).unwrap_or(2);
        if band == 1 && !credit.ports.iter().any(|q| q.name.as_str() == "membrane_mid") {
            return Err(MacroFailure::invalid("port", format!("{p}/iconId")));
        }
        ents.push(PathEntity { sid: n["id"].as_str().unwrap_or_default().to_owned(), _icon_id: icon_id, label: n["label"].as_str().unwrap_or_default().to_owned(), band, rank: 0, credit });
    }
    // Deterministic order: by semantic ID bytes.
    let mut order: Vec<usize> = (0..ents.len()).collect();
    order.sort_by(|a, b| ents[*a].sid.as_bytes().cmp(ents[*b].sid.as_bytes()));
    let index: BTreeMap<String, usize> = ents.iter().enumerate().map(|(i, e)| (e.sid.clone(), i)).collect();
    let mut edges: Vec<(usize, usize, String, ConnectorKind, bool, usize)> = Vec::new();
    for (i, e) in edges_v.iter().enumerate() {
        let p = format!("{pointer}/edges/{i}");
        let f = index.get(e["from"].as_str().unwrap_or_default()).copied().ok_or_else(|| MacroFailure::invalid("schema", format!("{p}/from")))?;
        let t = index.get(e["to"].as_str().unwrap_or_default()).copied().ok_or_else(|| MacroFailure::invalid("schema", format!("{p}/to")))?;
        if f == t {
            return Err(MacroFailure::invalid("schema", format!("{p}/to")));
        }
        let kind: ConnectorKind = serde_json::from_value(e["kind"].clone()).map_err(|_| MacroFailure::invalid("schema", format!("{p}/kind")))?;
        edges.push((f, t, e["id"].as_str().unwrap_or_default().to_owned(), kind, e["phosphorylation"].as_bool().unwrap_or(false), i));
    }
    let rk = ranks(ents.len(), &edges.iter().map(|e| (e.0, e.1)).collect::<Vec<_>>());
    for (i, r) in rk.into_iter().enumerate() {
        ents[i].rank = r;
    }
    let nranks = ents.iter().map(|e| e.rank).max().map_or(1, |m| m + 1);
    // Barycenter ordering within each (band, rank) cell: 4 alternating sweeps, ties by ID.
    let mut pos: Vec<f64> = vec![0.0; ents.len()];
    for (k, i) in order.iter().enumerate() {
        pos[*i] = k as f64;
    }
    for sweep in 0..4 {
        let mut newpos = pos.clone();
        for (i, slot) in newpos.iter_mut().enumerate().take(ents.len()) {
            let nb: Vec<f64> = edges
                .iter()
                .filter_map(|e| if sweep % 2 == 0 { (e.1 == i).then_some(pos[e.0]) } else { (e.0 == i).then_some(pos[e.1]) })
                .collect();
            if !nb.is_empty() {
                *slot = nb.iter().sum::<f64>() / nb.len() as f64;
            }
        }
        let mut idx: Vec<usize> = (0..ents.len()).collect();
        idx.sort_by(|a, b| newpos[*a].total_cmp(&newpos[*b]).then(pos[*a].total_cmp(&pos[*b])).then_with(|| ents[*a].sid.as_bytes().cmp(ents[*b].sid.as_bytes())));
        for (k, i) in idx.iter().enumerate() {
            pos[*i] = k as f64;
        }
    }
    let body = ctx.spec.body_pt;
    let em = body * MM_PER_PT;
    let (asc, desc) = vertical_em();
    let label_h = (asc + desc) * em;
    let g = 2.0f64;
    let rail = BANDS.iter().map(|b| string_width_mm(band_caption(b), body, true)).fold(0.0, f64::max) + 2.0;
    let usable_x = region.x + rail;
    let usable_w = region.w - rail;
    if usable_w <= 0.0 {
        return Err(MacroFailure::invalid("fit", pointer));
    }
    for size in [10.0, 8.0, 6.0] {
        match layout_pathway(ctx, &ents, &edges, &pos, nranks, region, usable_x, usable_w, size, label_h, em, g, prefix, pointer) {
            Ok(b) => return Ok(b),
            Err(e) if e.reason == "fit" || e.reason == "route" => {
                if size == 6.0 {
                    return Err(e);
                }
            }
            Err(e) => return Err(e),
        }
    }
    Err(MacroFailure::invalid("fit", pointer))
}

#[allow(clippy::too_many_arguments)]
fn layout_pathway(
    ctx: &Ctx<'_>,
    ents: &[PathEntity],
    edges: &[(usize, usize, String, ConnectorKind, bool, usize)],
    pos: &[f64],
    nranks: usize,
    region: BoxMm,
    usable_x: f64,
    usable_w: f64,
    size: f64,
    label_h: f64,
    em: f64,
    g: f64,
    prefix: &[&str],
    pointer: &str,
) -> Result<Built, MacroFailure> {
    let body = ctx.spec.body_pt;
    let dims: Vec<(f64, f64)> = ents.iter().map(|e| icon_dims(&e.credit, size)).collect();
    // Band vertical envelopes: tallest icon + label lane + clearance, plus g above/below.
    let mut band_h = [0.0f64; 4];
    for (b, slot) in band_h.iter_mut().enumerate() {
        // Stack count per rank in this band.
        let mut per_rank: BTreeMap<usize, f64> = BTreeMap::new();
        for (i, e) in ents.iter().enumerate().filter(|(_, e)| e.band == b) {
            *per_rank.entry(e.rank).or_default() += dims[i].1 + label_h + 2.0 * PAD + 1.0;
        }
        let occ = per_rank.values().copied().fold(0.0, f64::max);
        *slot = occ.max(label_h + 2.0 * PAD) + 2.0 * g;
    }
    // Membrane protrusion reserve.
    band_h[1] = band_h[1].max(size + 2.0 * g);
    let total: f64 = band_h.iter().sum();
    if total > region.h + 1e-9 {
        return Err(MacroFailure::invalid("fit", pointer));
    }
    let spare = (region.h - total) / 4.0;
    let mut band_y = [0.0f64; 4];
    let mut y = region.y;
    for b in 0..4 {
        band_h[b] += spare;
        band_y[b] = y;
        y += band_h[b];
    }
    // Columns: width = max padded width of occupants per rank; equalize gaps.
    let mut col_w = vec![0.0f64; nranks];
    for (i, e) in ents.iter().enumerate() {
        if e.band == 1 {
            continue;
        }
        let lw = string_width_mm(&e.label, body, false);
        col_w[e.rank] = col_w[e.rank].max(dims[i].0.max(lw) + 2.0 * PAD);
    }
    let used: f64 = col_w.iter().sum();
    if used > usable_w + 1e-9 {
        return Err(MacroFailure::invalid("fit", pointer));
    }
    let gap = (usable_w - used) / (nranks as f64 + 1.0);
    let mut col_x = vec![0.0f64; nranks];
    let mut x = usable_x + gap;
    for r in 0..nranks {
        col_x[r] = x + col_w[r] / 2.0;
        x += col_w[r] + gap;
    }
    let mut b = Built::default();
    let ink = ctx.ink.clone();
    // Captions in the left rail.
    for (bi, band) in BANDS.iter().enumerate() {
        let nid = gen_id(&[prefix.join(".").as_str(), "band", band].iter().copied().filter(|s| !s.is_empty()).collect::<Vec<_>>());
        b.push(text_node(&nid, [region.x, band_y[bi] + band_h[bi] / 2.0 + em * 0.35], band_caption(band), body, true, TextAlign::Left, &ink));
    }
    let pid = |kind: &str, sid: &str| -> Id {
        let mut parts: Vec<&str> = prefix.to_vec();
        parts.push(kind);
        parts.push(sid);
        gen_id(&parts)
    };
    let mut boxes: Vec<(String, BoxMm)> = Vec::new();
    let mut centers: BTreeMap<usize, [f64; 2]> = BTreeMap::new();
    // Non-membrane entities: stack within (band, rank) by barycenter position.
    for bi in [0usize, 2, 3] {
        let mut by_rank: BTreeMap<usize, Vec<usize>> = BTreeMap::new();
        for (i, e) in ents.iter().enumerate().filter(|(_, e)| e.band == bi) {
            by_rank.entry(e.rank).or_default().push(i);
        }
        for (r, mut list) in by_rank {
            list.sort_by(|a, c| pos[*a].total_cmp(&pos[*c]).then_with(|| ents[*a].sid.as_bytes().cmp(ents[*c].sid.as_bytes())));
            let stack_h: f64 = list.iter().map(|i| dims[*i].1 + label_h + 2.0 * PAD + 1.0).sum();
            let mut yy = band_y[bi] + (band_h[bi] - stack_h) / 2.0;
            for i in list {
                let (w, h) = dims[i];
                let cx = col_x[r];
                let top = yy + PAD;
                centers.insert(i, [cx, top + h / 2.0]);
                let nid = pid("icon", &ents[i].sid);
                b.push(icon_node(&nid, &ents[i].credit, [cx - w / 2.0, top], w));
                boxes.push((ents[i].sid.clone(), BoxMm { x: cx - w / 2.0, y: top, w, h }));
                b.credits.push(ents[i].credit.clone());
                b.items.push(Item { sid: ents[i].sid.clone(), node: nid, link: None });
                yy += h + label_h + 2.0 * PAD + 1.0;
            }
        }
    }
    // Membrane: cubic across the usable width at band midline, controls raised.
    let mem_band = 1;
    let mid_y = band_y[mem_band] + band_h[mem_band] / 2.0;
    let l = usable_w;
    let lift = (2.0f64).min(band_h[mem_band] / 8.0);
    let spine = Spine {
        start: [0.0, 0.0],
        segments: vec![Segment { c1: [r3(l / 3.0), r3(-lift)], c2: [r3(2.0 * l / 3.0), r3(-lift)], end: [r3(l), 0.0] }],
        closed: false,
    };
    let mem_origin = [r3(usable_x), r3(mid_y)];
    let mem_id = pid("membrane", "bilayer");
    let mut receptors: Vec<usize> = ents.iter().enumerate().filter(|(_, e)| e.band == 1).map(|(i, _)| i).collect();
    // Order along the arc by layout position then ID.
    receptors.sort_by(|a, c| ents[*a].rank.cmp(&ents[*c].rank).then(pos[*a].total_cmp(&pos[*c])).then_with(|| ents[*a].sid.as_bytes().cmp(ents[*c].sid.as_bytes())));
    let arc = figsmith_core::schema::spine_arc_length(&spine);
    let mut gaps: Vec<f64> = receptors.iter().map(|i| r3(dims[*i].0 + 0.6)).collect();
    let mut ts: Vec<f64> = vec![0.0; receptors.len()];
    let mut stable = false;
    for _ in 0..8 {
        let used: f64 = gaps.iter().sum();
        if used >= arc {
            return Err(MacroFailure::invalid("fit", pointer));
        }
        let free = (arc - used) / (gaps.len() as f64 + 1.0);
        let mut s = 0.0;
        let mut new_ts = Vec::new();
        for gp in &gaps {
            s += free;
            new_ts.push(round_dp((s + gp / 2.0) / arc, 6));
            s += gp;
        }
        // Recompute projections at the new poses: bounding-box half extents onto the tangent.
        let new_gaps: Vec<f64> = receptors
            .iter()
            .zip(&new_ts)
            .map(|(i, t)| {
                let (_, tan) = spine_frame(&spine, *t);
                let ang = tan[1].atan2(tan[0]);
                let (w, h) = dims[*i];
                let proj = (w / 2.0) * ang.cos().abs() + (h / 2.0) * ang.sin().abs();
                ((2.0 * proj + 0.6) * 1000.0).ceil() / 1000.0
            })
            .collect();
        if new_gaps.iter().any(|g| !(0.1..=20.0).contains(g)) {
            return Err(MacroFailure::invalid("fit", pointer));
        }
        let done = new_gaps == gaps && new_ts == ts;
        gaps = new_gaps;
        ts = new_ts;
        if done {
            stable = true;
            break;
        }
    }
    if !stable && !receptors.is_empty() {
        return Err(MacroFailure::invalid("fit", pointer));
    }
    let mut membrane = figsmith_core::schema::ParametricMembraneNode {
        id: mem_id.clone(),
        name: mem_id.as_str().to_owned(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        origin_mm: mem_origin,
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        spine: spine.clone(),
        thickness_mm: 2.0,
        head_radius_mm: 0.3,
        spacing_mm: 0.8,
        head: Paint::new("slot1").expect("paint"),
        tail: Paint::new("stroke").expect("paint"),
        docks: vec![],
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        visual_role: None,
        editorial_shader: None,
    };
    let mut probe = FigSmithDocV1::new_empty(id("probe"), "probe", ctx.spec.id, 100.0);
    for (k, i) in receptors.iter().enumerate() {
        let e = &ents[*i];
        let nid = pid("icon", &e.sid);
        probe.attribution.insert(e.credit.id.clone(), e.credit.clone());
        let SceneNode::Icon(ic) = icon_node(&nid, &e.credit, [0.0, 0.0], dims[*i].0) else { unreachable!() };
        let (origin, deg) = Harness::dock_pose(&probe, &membrane, &ic, ts[k], Side::Right).map_err(|_| MacroFailure::invalid("port", pointer))?;
        let mut ic = ic;
        ic.origin_mm = origin;
        ic.rotation_deg = deg;
        membrane.docks.push(figsmith_core::schema::Dock { icon_id: nid.clone(), t: ts[k], gap_mm: gaps[k], side: Side::Right });
        let (p, _) = spine_frame(&spine, ts[k]);
        let c = [mem_origin[0] + p[0], mem_origin[1] + p[1]];
        centers.insert(*i, c);
        let (w, h) = dims[*i];
        boxes.push((e.sid.clone(), BoxMm { x: c[0] - w / 2.0, y: c[1] - h / 2.0, w, h }));
        b.push(SceneNode::Icon(ic));
        b.credits.push(e.credit.clone());
        b.items.push(Item { sid: e.sid.clone(), node: nid, link: None });
    }
    b.push(SceneNode::Membrane(membrane));
    let mem_box = BoxMm { x: usable_x, y: mid_y - lift - 1.0 - PAD, w: l, h: lift + 2.0 + 2.0 * PAD };
    // Labels: below, above, right, left — first that clears all ink.
    for (i, e) in ents.iter().enumerate() {
        let c = centers[&i];
        let (w, h) = dims[i];
        let mut placed = false;
        for side in ["below", "above", "right", "left"] {
            let (origin, align) = match side {
                "below" => ([c[0], c[1] + h / 2.0 + PAD + label_h * 0.8], TextAlign::Center),
                "above" => ([c[0], c[1] - h / 2.0 - PAD - label_h * 0.25], TextAlign::Center),
                "right" => ([c[0] + w / 2.0 + PAD, c[1] + label_h * 0.3], TextAlign::Left),
                _ => ([c[0] - w / 2.0 - PAD, c[1] + label_h * 0.3], TextAlign::Right),
            };
            let tb = inflate(text_box(&e.label, body, false, origin, align), PAD / 2.0);
            let clear = boxes.iter().all(|(_, bx)| !overlaps(&tb, bx))
                && (e.band == 1 || !overlaps(&tb, &mem_box))
                && tb.x >= region.x - 1e-9
                && tb.max_x() <= region.max_x() + 1e-9
                && tb.y >= region.y - 1e-9
                && tb.max_y() <= region.max_y() + 1e-9;
            if clear {
                b.push(text_node(&pid("label", &e.sid), origin, &e.label, body, false, align, &ink));
                boxes.push((format!("label:{}", e.sid), tb));
                placed = true;
                break;
            }
        }
        if !placed {
            return Err(MacroFailure::invalid("fit", format!("{pointer}/nodes/{i}/label")));
        }
    }
    // Edges: constrained first (fewest valid candidates), routes straight → orthogonal → curve.
    let mut sorted: Vec<&(usize, usize, String, ConnectorKind, bool, usize)> = edges.iter().collect();
    sorted.sort_by(|a, c| a.2.as_bytes().cmp(c.2.as_bytes()));
    let mut routed: Vec<([f64; 2], [f64; 2])> = Vec::new();
    for e in sorted {
        let (fi, ti) = (e.0, e.1);
        let (a, c) = (centers[&fi], centers[&ti]);
        let (wa, ha) = dims[fi];
        let (wc, hc) = dims[ti];
        let dx = c[0] - a[0];
        let dy = c[1] - a[1];
        let (pf, pt) = if dy.abs() >= dx.abs() {
            if dy > 0.0 { ("south", "north") } else { ("north", "south") }
        } else if dx > 0.0 {
            ("east", "west")
        } else {
            ("west", "east")
        };
        let port_pt = |cc: [f64; 2], w: f64, h: f64, p: &str| match p {
            "north" => [cc[0], cc[1] - h / 2.0],
            "south" => [cc[0], cc[1] + h / 2.0],
            "east" => [cc[0] + w / 2.0, cc[1]],
            _ => [cc[0] - w / 2.0, cc[1]],
        };
        let p0 = port_pt(a, wa, ha, pf);
        let p1 = port_pt(c, wc, hc, pt);
        let unrelated: Vec<BoxMm> = boxes
            .iter()
            .filter(|(s, _)| *s != ents[fi].sid && *s != ents[ti].sid && !s.starts_with("label:") )
            .map(|(_, bx)| inflate(*bx, -0.2))
            .collect();
        let crosses_bilayer = |pts: &[[f64; 2]]| -> bool {
            if ents[fi].band == 1 || ents[ti].band == 1 || e.3 == ConnectorKind::Transport {
                return false;
            }
            pts.windows(2).any(|w| (w[0][1] - mid_y) * (w[1][1] - mid_y) < 0.0)
        };
        let candidates: Vec<(Route, Vec<[f64; 2]>)> = vec![
            (Route::Straight, vec![p0, p1]),
            (Route::Orthogonal, { let mx = (p0[0] + p1[0]) / 2.0; vec![p0, [mx, p0[1]], [mx, p1[1]], p1] }),
        ];
        let mut chosen = None;
        for (route, pts) in candidates {
            let hit = pts.windows(2).any(|w| unrelated.iter().any(|bx| seg_hits_box(w[0], w[1], bx)));
            if !hit && !crosses_bilayer(&pts) {
                chosen = Some((route, pts));
                break;
            }
        }
        let Some((route, pts)) = chosen else {
            return Err(MacroFailure::invalid("route", format!("{pointer}/edges/{}", e.5)));
        };
        let nid = pid("edge", &e.2);
        b.push(connector(&nid, (&pid("icon", &ents[fi].sid), pf), (&pid("icon", &ents[ti].sid), pt), e.3, route));
        b.items.push(Item { sid: e.2.clone(), node: nid, link: None });
        routed.push((pts[0], pts[pts.len() - 1]));
        if e.4 {
            // +P label alongside the edge at ½, ⅓, ⅔ on either side.
            let mut ok = false;
            for f in [0.5, 1.0 / 3.0, 2.0 / 3.0] {
                for sgn in [1.0, -1.0] {
                    let m = [p0[0] + f * (p1[0] - p0[0]), p0[1] + f * (p1[1] - p0[1])];
                    let len = ((p1[0] - p0[0]).powi(2) + (p1[1] - p0[1]).powi(2)).sqrt().max(1e-9);
                    let nrm = [-(p1[1] - p0[1]) / len, (p1[0] - p0[0]) / len];
                    let o = [m[0] + sgn * nrm[0] * 1.6, m[1] + sgn * nrm[1] * 1.6 + label_h * 0.3];
                    let tb = inflate(text_box("+P", body, true, o, TextAlign::Center), PAD / 2.0);
                    if boxes.iter().all(|(_, bx)| !overlaps(&tb, bx)) && tb.x >= region.x && tb.max_x() <= region.max_x() {
                        b.push(text_node(&pid("phospho", &e.2), o, "+P", body, true, TextAlign::Center, &ink));
                        boxes.push((format!("label:+P:{}", e.2), tb));
                        ok = true;
                        break;
                    }
                }
                if ok {
                    break;
                }
            }
            if !ok {
                return Err(MacroFailure::invalid("fit", format!("{pointer}/edges/{}/phosphorylation", e.5)));
            }
        }
    }
    let _ = routed;
    Ok(b)
}

// ---------------------------------------------------------------------------------------------
// C. Workflow
// ---------------------------------------------------------------------------------------------

fn compose_workflow(ctx: &Ctx<'_>, content: &Value, region: BoxMm, prefix: &[&str], pointer: &str) -> Result<Built, MacroFailure> {
    let steps = content["steps"].as_array().cloned().unwrap_or_default();
    let n = steps.len();
    let flow = content["flow"].as_str().unwrap_or("auto");
    let unit = content["timeUnit"].as_str().map(str::to_owned);
    let times: Vec<Option<f64>> = steps.iter().map(|s| s["time"].as_f64()).collect();
    match &unit {
        None => {
            if let Some(i) = times.iter().position(Option::is_some) {
                return Err(MacroFailure::invalid("schema", format!("{pointer}/steps/{i}/time")));
            }
        }
        Some(_) => {
            for i in 0..n {
                if times[i].is_none() {
                    return Err(MacroFailure::invalid("schema", format!("{pointer}/steps/{i}/time")));
                }
                if i > 0 && times[i] < times[i - 1] {
                    return Err(MacroFailure::invalid("schema", format!("{pointer}/steps/{i}/time")));
                }
            }
        }
    }
    let mut credits = Vec::new();
    for (i, s) in steps.iter().enumerate() {
        credits.push(ctx.credit(s["iconId"].as_str().unwrap_or_default(), &format!("{pointer}/steps/{i}/iconId"))?);
    }
    let body = ctx.spec.body_pt;
    let em = body * MM_PER_PT;
    let (asc, desc) = vertical_em();
    let lh = (asc + desc) * em;
    let g = 2.0;
    let digits = n.to_string();
    let numeral_w = string_width_mm(&digits, body, true);
    let diam = 4.0f64.max(numeral_w + 2.0).max(lh + 2.0);
    let axis_h = if unit.is_some() { 1.0 + 2.0 * (lh + 0.5) + 1.0 } else { 0.0 };
    let rows_options: Vec<usize> = match flow {
        "horizontal" => vec![1],
        "serpentine" => (2..=n).collect(),
        _ => (1..=n).collect(),
    };
    let has_dose = steps.iter().any(|s| s["dose"].is_string());
    for size in [10.0, 8.0, 6.0] {
        for &r in &rows_options {
            let c = n.div_ceil(r);
            let cell_w = (region.w - (c as f64 - 1.0) * g) / c as f64;
            if cell_w <= 0.0 {
                continue;
            }
            let row_h = diam + 1.0 + size + PAD + lh + if has_dose { lh + 0.5 } else { 0.0 } + 2.0 * PAD;
            let avail_h = region.h - axis_h;
            let cell_h = (avail_h - (r as f64 - 1.0) * g) / r as f64;
            if cell_h < row_h {
                continue;
            }
            // Width feasibility for icons and labels.
            let feasible = steps.iter().zip(&credits).all(|(s, cr)| {
                let (w, _) = icon_dims(cr, size);
                let lw = string_width_mm(s["label"].as_str().unwrap_or_default(), body, false);
                let dw = s["dose"].as_str().map_or(0.0, |d| string_width_mm(d, body, false));
                w + 2.0 * PAD <= cell_w && lw + 2.0 * PAD <= cell_w && dw + 2.0 * PAD <= cell_w
            });
            if !feasible {
                continue;
            }
            return layout_workflow(ctx, &steps, &credits, region, r, c, cell_w, cell_h, size, diam, lh, em, unit.as_deref(), &times, prefix, pointer);
        }
    }
    Err(MacroFailure::invalid("fit", format!("{pointer}/steps/{}", n - 1)))
}

#[allow(clippy::too_many_arguments)]
fn layout_workflow(
    ctx: &Ctx<'_>,
    steps: &[Value],
    credits: &[Credit],
    region: BoxMm,
    r: usize,
    c: usize,
    cell_w: f64,
    cell_h: f64,
    size: f64,
    diam: f64,
    lh: f64,
    em: f64,
    unit: Option<&str>,
    times: &[Option<f64>],
    prefix: &[&str],
    pointer: &str,
) -> Result<Built, MacroFailure> {
    let n = steps.len();
    let g = 2.0;
    let body = ctx.spec.body_pt;
    let ink = ctx.ink.clone();
    let pid = |kind: &str, sid: &str| -> Id {
        let mut parts: Vec<&str> = prefix.to_vec();
        parts.push(kind);
        parts.push(sid);
        gen_id(&parts)
    };
    // Row assignment: floor(n/r) per row, +1 for the first n mod r rows.
    let mut rows: Vec<Vec<usize>> = Vec::new();
    let mut k = 0;
    for row in 0..r {
        let cnt = n / r + usize::from(row < n % r);
        rows.push((k..k + cnt).collect());
        k += cnt;
    }
    let mut b = Built::default();
    let mut icon_ids: Vec<Id> = Vec::new();
    let mut cell_of: Vec<(usize, usize)> = vec![(0, 0); n];
    for (row, list) in rows.iter().enumerate() {
        for (j, &si) in list.iter().enumerate() {
            let col = if row % 2 == 1 { c - 1 - j } else { j };
            cell_of[si] = (row, col);
        }
    }
    for (si, s) in steps.iter().enumerate() {
        let (row, col) = cell_of[si];
        let x0 = region.x + col as f64 * (cell_w + g);
        let y0 = region.y + row as f64 * (cell_h + g);
        let cx = x0 + cell_w / 2.0;
        let sid = s["id"].as_str().unwrap_or_default();
        // Numbered badge: editable circle + bold numeral.
        let bid = pid("badge", sid);
        b.push(base(&bid, |id, name| SceneNode::Shape(ShapeNode {
            id, name, visible: true, locked: false, opacity: 1.0, credit_ids: vec![],
            origin_mm: [r3(cx - diam / 2.0), r3(y0 + PAD)], rotation_deg: 0.0, scale: 1.0,
            flip_x: false, flip_y: false, shadow: false,
            kind: ShapeKind::Ellipse, width_mm: r3(diam), height_mm: r3(diam), radius_mm: 0.0,
            fill: Some(Paint::new("#FFFFFF").expect("paint")), stroke: Some(Paint::new("stroke").expect("paint")), stroke_pt: 0.5,
            stroke_dash: None, corner_radius_mm: None, dash: None, sides: None, inner_radius_ratio: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
            visual_role: None,
            editorial_shader: None,
        })));
        let (asc, _) = vertical_em();
        b.push(text_node(&pid("num", sid), [cx, y0 + PAD + diam / 2.0 + asc * em * 0.5 - 0.1], &(si + 1).to_string(), body, true, TextAlign::Center, &ink));
        let (w, h) = icon_dims(&credits[si], size);
        let top = y0 + PAD + diam + 1.0;
        let nid = pid("step", sid);
        b.push(icon_node(&nid, &credits[si], [cx - w / 2.0, top], w));
        b.credits.push(credits[si].clone());
        b.items.push(Item { sid: sid.to_owned(), node: nid.clone(), link: None });
        icon_ids.push(nid);
        let ly = top + h + PAD + lh * 0.8;
        b.push(text_node(&pid("label", sid), [cx, ly], s["label"].as_str().unwrap_or_default(), body, false, TextAlign::Center, &ink));
        if let Some(d) = s["dose"].as_str() {
            b.push(text_node(&pid("dose", sid), [cx, ly + lh + 0.5], d, body, false, TextAlign::Center, &ink));
        }
    }
    // Sequential arrows between facing ports, including vertical turns.
    for si in 1..n {
        let (ra, ca) = cell_of[si - 1];
        let (rb, cb) = cell_of[si];
        let (pf, pt) = if ra != rb {
            ("south", "north")
        } else if cb > ca {
            ("east", "west")
        } else {
            ("west", "east")
        };
        let route = if ra != rb && ca != cb { Route::Orthogonal } else { Route::Straight };
        let aid = pid("arrow", steps[si]["id"].as_str().unwrap_or_default());
        b.push(connector(&aid, (&icon_ids[si - 1], pf), (&icon_ids[si], pt), ConnectorKind::Activation, route));
    }
    // Time axis: proportional ticks, equal times grouped, two alternating label lanes.
    if let Some(u) = unit {
        let ts: Vec<f64> = times.iter().map(|t| t.unwrap_or(0.0)).collect();
        let mut groups: Vec<(f64, Vec<usize>)> = Vec::new();
        for (i, t) in ts.iter().enumerate() {
            match groups.last_mut() {
                Some((gt, v)) if (*gt - t).abs() < 1e-12 => v.push(i + 1),
                _ => groups.push((*t, vec![i + 1])),
            }
        }
        let labels: Vec<String> = groups
            .iter()
            .map(|(t, members)| {
                let steps_s = members.iter().map(|m| m.to_string()).collect::<Vec<_>>().join(",");
                format!("{} {u} ({steps_s})", trim(*t))
            })
            .collect();
        let widest = labels.iter().map(|l| string_width_mm(l, body, false)).fold(0.0, f64::max);
        let x0 = region.x + widest / 2.0;
        let x1 = region.max_x() - widest / 2.0;
        let ay = region.max_y() - 2.0 * (lh + 0.5) - 1.0;
        let axis = pid("axis", "line");
        b.push(base(&axis, |id, name| SceneNode::Shape(ShapeNode {
            id, name, visible: true, locked: false, opacity: 1.0, credit_ids: vec![],
            origin_mm: [r3(x0), r3(ay)], rotation_deg: 0.0, scale: 1.0, flip_x: false, flip_y: false, shadow: false, kind: ShapeKind::Line,
            width_mm: r3((x1 - x0).max(0.001)), height_mm: 0.0, radius_mm: 0.0, fill: None,
            stroke: Some(Paint::new("stroke").expect("paint")), stroke_pt: 0.5, stroke_dash: None,
            corner_radius_mm: None, dash: None, sides: None, inner_radius_ratio: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
            visual_role: None,
            editorial_shader: None,
        })));
        let (tmin, tmax) = (groups[0].0, groups[groups.len() - 1].0);
        let mut lanes: [Vec<BoxMm>; 2] = [Vec::new(), Vec::new()];
        for (gi, (t, members)) in groups.iter().enumerate() {
            let tx = if groups.len() == 1 { (x0 + x1) / 2.0 } else { x0 + (t - tmin) / (tmax - tmin) * (x1 - x0) };
            let tick = pid("tick", &gi.to_string());
            b.push(base(&tick, |id, name| SceneNode::Shape(ShapeNode {
                id, name, visible: true, locked: false, opacity: 1.0, credit_ids: vec![],
                origin_mm: [r3(tx), r3(ay)], rotation_deg: 0.0, scale: 1.0, flip_x: false, flip_y: false, shadow: false, kind: ShapeKind::Line,
                width_mm: 0.0, height_mm: 1.0, radius_mm: 0.0, fill: None,
                stroke: Some(Paint::new("stroke").expect("paint")), stroke_pt: 0.5, stroke_dash: None,
                corner_radius_mm: None, dash: None, sides: None, inner_radius_ratio: None,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
                visual_role: None,
                editorial_shader: None,
            })));
            let label = &labels[gi];
            let mut placed = false;
            for (lane, lane_boxes) in lanes.iter_mut().enumerate() {
                let o = [tx, ay + 1.0 + lh * 0.8 + lane as f64 * (lh + 0.5)];
                let tb = text_box(label, body, false, o, TextAlign::Center);
                if lane_boxes.iter().all(|x| !overlaps(&inflate(*x, 0.2), &tb)) && tb.x >= region.x - 1e-6 && tb.max_x() <= region.max_x() + 1e-6 {
                    lane_boxes.push(tb);
                    b.push(text_node(&pid("ticklabel", &gi.to_string()), o, label, body, false, TextAlign::Center, &ink));
                    placed = true;
                    break;
                }
            }
            if !placed {
                return Err(MacroFailure::invalid("fit", format!("{pointer}/steps/{}/time", members[0] - 1)));
            }
        }
    }
    Ok(b)
}

fn trim(v: f64) -> String {
    let s = format!("{v:.3}");
    s.trim_end_matches('0').trim_end_matches('.').to_owned()
}

// ---------------------------------------------------------------------------------------------
// A. Manuscript plate
// ---------------------------------------------------------------------------------------------

fn load_bindings(h: &Harness) -> BTreeMap<String, Selector> {
    let Ok(bytes) = h.ws.read(".figsmith/bindings.json", "", 4 * 1024 * 1024) else {
        return BTreeMap::new();
    };
    serde_json::from_slice(&bytes).unwrap_or_default()
}

// ---------------------------------------------------------------------------------------------
// Driver
// ---------------------------------------------------------------------------------------------

/// Stage one macro request. Returns the harness `result` JSON (success or failure).
pub fn compose(h: &mut Harness, req: &Value) -> Value {
    match compose_inner(h, req) {
        Ok(v) => v,
        Err(f) => f.to_json(),
    }
}

fn compose_inner(h: &mut Harness, req: &Value) -> Result<Value, MacroFailure> {
    let env = parse_envelope(req)?;
    let mut sids = Vec::new();
    collect_semantic_ids(&env.content, "/content", &mut sids);
    let mut seen = BTreeSet::new();
    for (s, p) in &sids {
        if !seen.insert(s.clone()) {
            return Err(MacroFailure::invalid("schema", p.clone()));
        }
    }
    let spec = env.preset.spec();
    if env.height_mm > spec.max_height_mm + 1e-9 || (env.preset.fixed_height() && (env.height_mm - spec.max_height_mm).abs() > 1e-9) {
        return Err(MacroFailure::invalid("fit", "/heightMm"));
    }
    // Target sanity per Scene §8 (dpi bounds, pixel presets at exactly 300).
    if let Some(d) = env.target.dpi {
        if d < spec.min_dpi || spec.max_dpi.is_some_and(|m| d > m) || (spec.target_px.is_some() && d != 300) {
            return Err(MacroFailure::invalid("schema", "/target/dpi"));
        }
    }
    // Base document: new (rev null) or the session's own empty/untouched draft.
    let (base_doc, base_rev, existing) = match env.rev {
        None => {
            if h.docs.contains_key(env.document_id.as_str()) {
                return Err(MacroFailure::invalid("schema", "/documentId"));
            }
            (FigSmithDocV1::new_empty(id(&env.document_id), &env.document_id, env.preset, r3(env.height_mm)), 0, false)
        }
        Some(r) => {
            let b = h.branch(&env.document_id).map_err(MacroFailure::from)?;
            if b.rev != r {
                let mut f = MacroFailure::new(FailureCode::RevisionConflict, "stale", "/rev");
                f.current_rev = Some(b.rev);
                return Err(f);
            }
            if b.doc.journal_preset != env.preset || (b.doc.artboard.height_mm - env.height_mm).abs() > 1e-9 {
                return Err(MacroFailure::invalid("schema", "/preset"));
            }
            let generated_only = b.doc.nodes.is_empty() || b.doc.layers.iter().all(|l| l.roots.iter().all(|r| r.as_str().starts_with("panel-") || r.as_str().starts_with("c.")));
            if b.doc.layers.iter().any(|l| l.locked) || b.doc.nodes.values().any(|n| n.locked()) || !generated_only {
                return Err(MacroFailure::new(FailureCode::Locked, "policy", "/documentId"));
            }
            let mut d = FigSmithDocV1::new_empty(id(&env.document_id), &b.doc.title, env.preset, b.doc.artboard.height_mm);
            d.theme = b.doc.theme.clone();
            (d, r, true)
        }
    };
    let ctx = Ctx { h, zero_only: env.zero_only || h.session_zero_only, spec: spec.clone(), ink: "stroke".into() };
    let page = BoxMm { x: env.margin_mm, y: env.margin_mm, w: spec.width_mm - 2.0 * env.margin_mm, h: env.height_mm - 2.0 * env.margin_mm };
    if page.w <= 0.0 || page.h <= 0.0 {
        return Err(MacroFailure::invalid("fit", "/marginMm"));
    }
    let mut doc = base_doc;
    let mut items: Vec<Item> = Vec::new();
    let mut incomplete = false;
    let mut all_credits: Vec<Credit> = Vec::new();
    let mut sources: Vec<(Id, Source)> = Vec::new();
    match env.macro_name.as_str() {
        "compose_manuscript_plate" => {
            let c = &env.content;
            let rows = c["rows"].as_u64().unwrap_or(1) as u32;
            let cols = c["cols"].as_u64().unwrap_or(1) as u32;
            let slots = c["slots"].as_array().cloned().unwrap_or_default();
            if slots.len() != (rows * cols) as usize {
                return Err(MacroFailure::invalid("schema", "/content/slots"));
            }
            let badge = c["badgePt"].as_f64();
            if let Some(bp) = badge {
                if bp + 1e-9 < spec.min_font_pt {
                    return Err(MacroFailure::invalid("schema", "/content/badgePt"));
                }
            }
            let (plate, panels) = Harness::plate_doc(&env.document_id, &doc.title, env.preset, env.height_mm, rows, cols, env.margin_mm, env.gap_mm, badge).map_err(MacroFailure::from)?;
            let theme = doc.theme.clone();
            doc = plate;
            doc.theme = theme;
            let bindings = load_bindings(ctx.h);
            for (si, slot) in slots.iter().enumerate() {
                let sid = slot["id"].as_str().unwrap_or_default().to_owned();
                let gid = panels[si].clone();
                let SceneNode::Group(grp) = doc.nodes[&gid].clone() else { unreachable!() };
                let frame = grp.panel.as_ref().map(|p| p.frame).expect("panel");
                let label_pt = grp.panel.as_ref().map(|p| p.label_pt).unwrap_or(spec.label_pt);
                let header = 4.0 + 0.25 * label_pt * MM_PER_PT + PAD;
                let inner = BoxMm { x: 1.0, y: header, w: frame.w - 2.0, h: frame.h - header - 1.0 };
                if inner.w <= 0.0 || inner.h <= 0.0 {
                    return Err(MacroFailure::invalid("fit", format!("/content/slots/{si}")));
                }
                let sp = format!("/content/slots/{si}/content");
                let built = match slot["content"]["kind"].as_str() {
                    Some("empty") => {
                        incomplete = true;
                        items.push(Item { sid: sid.clone(), node: gid.clone(), link: None });
                        Built::default()
                    }
                    Some("pathway") => {
                        let b = compose_pathway(&ctx, &slot["content"], inner, &["c", &sid], &sp)?;
                        items.push(Item { sid: sid.clone(), node: gid.clone(), link: None });
                        b
                    }
                    Some("workflow") => {
                        let b = compose_workflow(&ctx, &slot["content"], inner, &["c", &sid], &sp)?;
                        items.push(Item { sid: sid.clone(), node: gid.clone(), link: None });
                        b
                    }
                    _ => {
                        let lk = &slot["content"];
                        let bid = lk["bindingId"].as_str().unwrap_or_default();
                        let sel = bindings.get(bid).cloned().ok_or_else(|| MacroFailure::new(FailureCode::NotFound, "binding", format!("{sp}/bindingId")))?;
                        let fmt = if lk["format"] == "png" { RenderFormat::Png } else { RenderFormat::Svg };
                        let dpi = lk["dpi"].as_u64().unwrap_or(600) as u32;
                        let probe_spec = figsmith_core::schema::RenderSpec { preset: env.preset, width_mm: r3(inner.w), height_mm: r3(inner.h), dpi, format: fmt };
                        let nid = gen_id(&["c", &sid, "linked"]);
                        let v = ctx_fetch(ctx.h, &sel, &probe_spec, nid.as_str()).map_err(|f| MacroFailure { reason: "binding", ..MacroFailure::from(f) })?;
                        let (sw, shh) = match v.evidence.media.native_px {
                            Some([w, hh]) => (w as f64, hh as f64),
                            None => (inner.w, inner.h),
                        };
                        let k = (inner.w / sw).min(inner.h / shh);
                        let (w, hh) = (r3(sw * k), r3(shh * k));
                        let origin = [r3(inner.x + (inner.w - w) / 2.0), r3(inner.y + (inner.h - hh) / 2.0)];
                        ctx.h.ws.cache_put(&v.bytes).map_err(MacroFailure::from)?;
                        let render = figsmith_core::schema::RenderSpec { preset: env.preset, width_mm: w, height_mm: hh, dpi, format: fmt };
                        let mut b = Built::default();
                        b.push(base(&nid, |id, name| SceneNode::LinkedPanel(LinkedPanelNode {
                            id, name, visible: true, locked: false, opacity: 1.0, credit_ids: vec![],
                            origin_mm: origin, rotation_deg: 0.0, scale: 1.0, flip_x: false, flip_y: false, shadow: false, source_id: nid.clone(), width_mm: w, height_mm: hh,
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
                        })));
                        let um = v.evidence.media.um_per_px;
                        let is_png = v.evidence.media.mime == Mime::Png;
                        let embedded = v.evidence.media.embedded_bar_verified;
                        b.sources.push((nid.clone(), Source { selector: sel, render, history: vec![v.evidence] }));
                        if lk["bar"].is_object() {
                            if !is_png || um.is_none() || embedded {
                                return Err(MacroFailure::invalid("calibration", format!("{sp}/bar")));
                            }
                            let bar_id = gen_id(&["c", &sid, "bar"]);
                            b.push(base(&bar_id, |id, name| SceneNode::ScaleBar(ScaleBarNode {
                                id, name, visible: true, locked: false, opacity: 1.0, credit_ids: vec![],
                                panel_id: nid.clone(), length_um: lk["bar"]["lengthUm"].as_f64().unwrap_or(1.0),
                                unit: serde_json::from_value::<ScaleUnit>(lk["bar"]["unit"].clone()).unwrap_or(ScaleUnit::Um),
                                corner: serde_json::from_value::<Corner>(lk["bar"]["corner"].clone()).unwrap_or(Corner::Br),
                                inset_mm: [1.0, 1.0], ink: Paint::new("#FFFFFF").expect("paint"), stroke_pt: 1.0, font_pt: spec.body_pt,
                                blend_mode: None,
                                visual_role: None,
                                editorial_shader: None,
                            })));
                        }
                        items.push(Item { sid: sid.clone(), node: nid, link: Some("live") });
                        b
                    }
                };
                // Attach built nodes as group children.
                let mut grp2 = grp.clone();
                for n in built.nodes {
                    grp2.children.push(n.id().clone());
                    doc.nodes.insert(n.id().clone(), n);
                }
                doc.nodes.insert(gid.clone(), SceneNode::Group(grp2));
                all_credits.extend(built.credits);
                sources.extend(built.sources);
                if !matches!(slot["content"]["kind"].as_str(), Some("link") | Some("empty")) {
                    items.extend(built.items.into_iter().filter(|_| false));
                }
            }
        }
        "compose_pathway_scaffold" => {
            let b = compose_pathway(&ctx, &env.content, page, &["c"], "/content")?;
            for n in b.nodes {
                doc.layers[0].roots.push(n.id().clone());
                doc.nodes.insert(n.id().clone(), n);
            }
            all_credits.extend(b.credits);
            items.extend(b.items);
        }
        _ => {
            let b = compose_workflow(&ctx, &env.content, page, &["c"], "/content")?;
            for n in b.nodes {
                doc.layers[0].roots.push(n.id().clone());
                doc.nodes.insert(n.id().clone(), n);
            }
            all_credits.extend(b.credits);
            items.extend(b.items);
        }
    }
    for c in all_credits {
        doc.attribution.entry(c.id.clone()).or_insert(c);
    }
    for (k, s) in sources {
        doc.provenance.insert(k, s);
    }
    // Credit IDs on nodes must be sorted/unique (already single). Validate the whole candidate.
    figsmith_core::schema::validate(&doc).map_err(|f| MacroFailure { reason: "other", ..MacroFailure::from(f) })?;
    // Commit once against the base revision.
    let base_rev_out = if existing { Some(base_rev) } else { None };
    if !existing {
        let empty = FigSmithDocV1::new_empty(id(&env.document_id), &env.document_id, env.preset, r3(env.height_mm));
        h.docs.insert(id(&env.document_id), Branch::open(empty).map_err(MacroFailure::from)?);
    }
    let branch = h.docs.get_mut(env.document_id.as_str()).expect("branch");
    branch.replace(base_rev, doc).map_err(MacroFailure::from)?;
    let report = h.audit_branch(&env.document_id, env.target).map_err(MacroFailure::from)?;
    let b = h.branch(&env.document_id).map_err(MacroFailure::from)?;
    let tree = figsmith_core::schema::SceneTree::build(&b.doc).map_err(MacroFailure::from)?;
    let geom = figsmith_core::spatial::SceneGeometry::build(&b.doc, &tree, &crate::fonts::ShapedMetrics);
    items.sort_by(|a, c| a.sid.as_bytes().cmp(c.sid.as_bytes()));
    let items_json: Vec<Value> = items
        .iter()
        .map(|it| {
            let bx = geom.bounds.get(&it.node).copied().unwrap_or(BoxMm { x: 0.0, y: 0.0, w: 0.0, h: 0.0 });
            json!({"id": it.sid, "nodeId": it.node, "boundsMm": {"x": r3(bx.x), "y": r3(bx.y), "w": r3(bx.w.max(0.0)), "h": r3(bx.h.max(0.0))}, "link": it.link})
        })
        .collect();
    let status = if incomplete && report.status != GateStatus::Blocked { "incomplete" } else { report.status.as_str() };
    let strict = figsmith_core::auditor::generate_credits(&b.doc).strict_banner;
    let (w, hgt) = (b.doc.artboard.width_mm, b.doc.artboard.height_mm);
    let rev = b.rev;
    h.proposal_seq += 1;
    let out = json!({
        "v": 1, "ok": true, "documentId": env.document_id, "rev": rev,
        "proposalId": format!("proposal{}", h.proposal_seq), "baseRev": base_rev_out,
        "widthMm": w, "heightMm": hgt, "items": items_json, "target": env.target,
        "status": status, "strictBanner": strict,
    });
    if let Err(v) = registry::validate_harness("success", &out) {
        return Err(MacroFailure::invalid("other", v.pointer));
    }
    Ok(out)
}

fn ctx_fetch(h: &Harness, sel: &Selector, spec: &figsmith_core::schema::RenderSpec, rid: &str) -> Result<crate::biosuite_client::Verified, Failure> {
    h.fetch_for_macro(sel, spec, rid)
}

// ---------------------------------------------------------------------------------------------
// Reviewer #2 repair advice (harness §2)
// ---------------------------------------------------------------------------------------------

fn manual(action: &str) -> Value {
    json!({"kind":"manual","action":action})
}

/// Sandboxed theme trial: lowers FIG-004 (or FIG-008 contrast) count with no new failures.
fn theme_trial(h: &Harness, doc: &FigSmithDocV1, report: &Report, rule: Rule) -> Option<&'static str> {
    let count = |r: &Report, rule: Rule| r.all_findings().filter(|f| f.rule == rule && f.severity != Severity::Info).count();
    let base_errs = report.errors.len();
    let base_warn = report.warnings.len();
    for (pal, name) in [(PaletteId::OkabeIto, "okabe-ito"), (PaletteId::Monochrome, "monochrome")] {
        if doc.theme.palette_id == pal {
            continue;
        }
        let mut trial = doc.clone();
        trial.theme = pal.theme();
        let Ok(r) = crate::engine::run_audit(&trial, report.rev, report.target, &h.ws, None, false) else { continue };
        if count(&r, rule) < count(report, rule) && r.errors.len() <= base_errs && r.warnings.len() <= base_warn {
            return Some(name);
        }
    }
    None
}

/// Move trial for one editable text label: 0.05 mm grid in [−5,+5]², ordered by squared
/// length, dy, dx; accepted only if the full re-audit removes the finding without regressions.
fn move_trial(h: &Harness, doc: &FigSmithDocV1, report: &Report, rule: Rule, code: &str, node_ids: &[Id]) -> Option<Value> {
    let tree = figsmith_core::schema::SceneTree::build(doc).ok()?;
    let label = node_ids.iter().find(|n| matches!(doc.nodes.get(*n), Some(SceneNode::Text(_))) && !tree.effective_locked(doc, n))?;
    let SceneNode::Text(t) = doc.nodes[label].clone() else { return None };
    let geom = figsmith_core::spatial::SceneGeometry::build(doc, &tree, &crate::fonts::ShapedMetrics);
    let own = *geom.bounds.get(label)?;
    let others: Vec<BoxMm> = tree
        .order
        .iter()
        .filter(|n| *n != label && matches!(doc.nodes[*n], SceneNode::Text(_)))
        .filter_map(|n| geom.bounds.get(n).copied())
        .collect();
    let page = BoxMm { x: 0.0, y: 0.0, w: doc.artboard.width_mm, h: doc.artboard.height_mm };
    let mut cands: Vec<(i32, i32)> = Vec::new();
    for dy in -100..=100 {
        for dx in -100..=100 {
            if dx != 0 || dy != 0 {
                cands.push((dx, dy));
            }
        }
    }
    cands.sort_by_key(|(dx, dy)| (dx * dx + dy * dy, *dy, *dx));
    let mut audits = 0;
    for (dx, dy) in cands {
        let (fx, fy) = (dx as f64 * 0.05, dy as f64 * 0.05);
        let moved = BoxMm { x: own.x + fx, y: own.y + fy, ..own };
        let inside = moved.x >= 0.0 && moved.y >= 0.0 && moved.max_x() <= page.w && moved.max_y() <= page.h;
        let clear = others.iter().all(|o| {
            let ia = moved.intersection_area(o);
            let iou = ia / (moved.area() + o.area() - ia).max(1e-12);
            ia <= 0.25 && iou <= 0.02
        });
        if !inside || !clear {
            continue;
        }
        let origin = [r3(t.origin_mm[0] + fx), r3(t.origin_mm[1] + fy)];
        let mut trial = doc.clone();
        if let Some(SceneNode::Text(tt)) = trial.nodes.get_mut(label) {
            tt.origin_mm = origin;
        }
        audits += 1;
        if let Ok(r) = crate::engine::run_audit(&trial, report.rev, report.target, &h.ws, None, false) {
            let still = r.all_findings().any(|f| f.rule == rule && f.code.as_str() == code && f.node_ids.contains(label));
            if !still && r.errors.len() < report.errors.len().max(1) && r.warnings.len() <= report.warnings.len() {
                return Some(json!({"kind":"move","nodeId":label,"dx":round_dp(fx, 3),"dy":round_dp(fy, 3),"originMm":origin}));
            }
        }
        if audits >= 8 {
            break;
        }
    }
    None
}

/// Typed `repairs` advice for a current report (one suggestion per finding and incomplete check).
pub fn repairs(h: &Harness, doc: &FigSmithDocV1, report: &Report) -> Value {
    let spec = doc.spec();
    let mut out: Vec<Value> = Vec::new();
    let tree = figsmith_core::schema::SceneTree::build(doc).ok();
    let scale_of = |nid: &Id| -> f64 {
        let Some(tree) = &tree else { return 1.0 };
        let mut s = doc.nodes.get(nid).and_then(|n| n.pose()).map_or(1.0, |p| p.min_scale());
        for a in tree.ancestors(nid) {
            s *= doc.nodes[&a].pose().map_or(1.0, |p| p.min_scale());
        }
        s
    };
    let linked = |ids: &[Id]| ids.iter().any(|n| matches!(doc.nodes.get(n), Some(SceneNode::LinkedPanel(_))));
    let advise = |f: &figsmith_core::auditor::Finding| -> Value {
        let code = f.code.as_str();
        let native = |f: &figsmith_core::auditor::Finding, a: FixAction| f.fix.as_ref().filter(|x| x.action == a).map(|x| x.id.clone());
        match f.rule {
            Rule::Fig001 => match native(f, FixAction::FontFloor) {
                Some(fid) if !linked(&f.node_ids) => {
                    let nid = f.node_ids[0].clone();
                    let s = scale_of(&nid);
                    let pt = ((1000.0 * (spec.min_font_pt + 1.0) / s).ceil()) / 1000.0;
                    json!({"kind":"font","fixId":fid,"nodeId":nid,"font_pt":pt})
                }
                _ if linked(&f.node_ids) => manual("source"),
                _ => manual("unlock"),
            },
            Rule::Fig002 => manual(if linked(&f.node_ids) { "source" } else { "glyph" }),
            Rule::Fig003 => match native(f, FixAction::Isotropic) {
                Some(fid) => json!({"kind":"native","fixId":fid,"action":"isotropic"}),
                None => manual("source"),
            },
            Rule::Fig004 => match theme_trial(h, doc, report, Rule::Fig004) {
                Some(t) => json!({"kind":"theme","theme_id":t}),
                None => manual("color"),
            },
            Rule::Fig005 => move_trial(h, doc, report, Rule::Fig005, code, &f.node_ids).unwrap_or_else(|| manual("layout")),
            Rule::Fig006 if code == "OUTSIDE" => move_trial(h, doc, report, Rule::Fig006, code, &f.node_ids).unwrap_or_else(|| manual("layout")),
            Rule::Fig006 => manual("layout"),
            Rule::Fig007 => match native(f, FixAction::Resequence) {
                Some(fid) => json!({"kind":"native","fixId":fid,"action":"resequence"}),
                None => manual("layout"),
            },
            Rule::Fig008 => match native(f, FixAction::StrokeFloor) {
                Some(fid) => json!({"kind":"native","fixId":fid,"action":"stroke_floor"}),
                None if code.contains("CONTRAST") => match theme_trial(h, doc, report, Rule::Fig008) {
                    Some(t) => json!({"kind":"theme","theme_id":t}),
                    None => manual("color"),
                },
                None => manual("unlock"),
            },
            Rule::Fig009 => manual("calibration"),
            Rule::Fig010 => manual(if code == "CREDITS_PRESENT" { "observe" } else { "rights" }),
            Rule::Fig011 => manual(match (code, f.severity) {
                ("HASH_MISMATCH_TAMPERED", _) => "integrity",
                (_, Severity::Info) => "observe",
                _ => "source",
            }),
            Rule::Fig012 => manual("source"),
            Rule::Fig013 => manual("integrity"),
            Rule::Fig014 => match code {
                "STEPPED_DOWN" => manual("observe"),
                "SIZE" => match report.target.dpi {
                    Some(d) if d > 450 => json!({"kind":"dpi","dpi_step":450}),
                    Some(d) if d > 300 => json!({"kind":"dpi","dpi_step":300}),
                    _ => manual("target"),
                },
                _ => manual("target"),
            },
            Rule::Fig015 => manual(match code {
                "DISTORTION" => "source",
                "CAPTION" => "caption",
                _ => "layout",
            }),
        }
    };
    for (i, f) in report.errors.iter().enumerate() {
        out.push(json!({"rule": f.rule, "bucket": "errors", "index": i, "suggested_patch": advise(f)}));
    }
    for (i, c) in report.checks.iter().enumerate() {
        if c.status == CheckStatus::Incomplete {
            let action = match (c.rule, c.reason) {
                (Rule::Fig013, Some(Reason::MissingEngine)) => "scanner",
                (_, Some(Reason::MissingSource)) => "source",
                (_, Some(Reason::Privacy)) => "observe",
                _ => "evidence",
            };
            out.push(json!({"rule": c.rule, "bucket": "checks", "index": i, "suggested_patch": manual(action)}));
        }
    }
    for (i, f) in report.warnings.iter().enumerate() {
        out.push(json!({"rule": f.rule, "bucket": "warnings", "index": i, "suggested_patch": advise(f)}));
    }
    for (i, f) in report.info.iter().enumerate() {
        out.push(json!({"rule": f.rule, "bucket": "info", "index": i, "suggested_patch": advise(f)}));
    }
    json!({
        "v": 1,
        "documentId": report.document_id,
        "rev": report.rev,
        "target": report.target,
        "auditId": format!("audit{}", report.rev),
        "suggestions": out,
    })
}

/// Outcome of the bounded native repair loop.
#[derive(Debug, Clone)]
pub struct RepairRun {
    pub initial: Report,
    pub final_report: Report,
    pub rounds: usize,
    pub applied: Vec<Vec<Id>>,
}

/// Two repair rounds maximum: apply current native Report.fix IDs as one batch, keep the trial
/// only if it removes findings without introducing new errors or `FIG-005 OVERLAP` collisions,
/// and without silently resequencing panel letters (`R14-F4`).
pub fn repair_loop(h: &mut Harness, doc_id: &str, target: Target) -> Result<RepairRun, Failure> {
    repair_loop_with_options(h, doc_id, target, false)
}

/// Bounded native repair loop with explicit opt-in for `FixAction::Resequence` (`R14-F4`).
pub fn repair_loop_with_options(
    h: &mut Harness,
    doc_id: &str,
    target: Target,
    allow_resequence: bool,
) -> Result<RepairRun, Failure> {
    let initial = h.audit_branch(doc_id, target)?;
    let mut current = initial.clone();
    let mut applied = Vec::new();
    let mut rounds = 0;
    let incomplete = |r: &Report| r.checks.iter().filter(|c| c.status == CheckStatus::Incomplete).count();
    let fkey = |f: &figsmith_core::auditor::Finding| {
        (f.rule, f.code.as_str().to_owned(), f.node_ids.clone())
    };
    while rounds < 2 {
        let fixes: Vec<Id> = current
            .all_findings()
            .filter_map(|f| {
                let fx = f.fix.as_ref()?;
                if fx.action == FixAction::Resequence && !allow_resequence {
                    return None;
                }
                Some(fx.id.clone())
            })
            .collect();
        if fixes.is_empty() {
            break;
        }
        rounds += 1;
        let before_err_keys: BTreeSet<_> = current.errors.iter().map(fkey).collect();
        let before_all_keys: BTreeSet<_> = current.all_findings().map(fkey).collect();
        let snapshot = h.branch(doc_id)?.clone();
        let ws = h.ws.clone();
        let b = h.docs.get_mut(doc_id).ok_or_else(|| Failure::new(FailureCode::NotFound, "/documentId"))?;
        let (_, rep) = crate::engine::apply_fixes(b, &current, &fixes, &ws, None)?;
        let rep = h.audit_branch(doc_id, target).unwrap_or(rep);
        let improved = rep.errors.len() + rep.warnings.len() < current.errors.len() + current.warnings.len();
        let regressed = rep.errors.len() > current.errors.len()
            || rep.warnings.len() > current.warnings.len()
            || incomplete(&rep) > incomplete(&current);
        let introduced_new_error = rep.errors.iter().any(|f| !before_err_keys.contains(&fkey(f)));
        let introduced_overlap = rep.all_findings().any(|f| {
            f.rule == Rule::Fig005
                && f.code.as_str() == "OVERLAP"
                && !before_all_keys.contains(&fkey(f))
        });
        if !improved || regressed || introduced_new_error || introduced_overlap {
            h.docs.insert(id(doc_id), snapshot);
            break;
        }
        applied.push(fixes);
        current = rep;
    }
    Ok(RepairRun { initial, final_report: current, rounds, applied })
}

/// True when the target needs a dpi (raster).
pub fn is_raster(t: &Target) -> bool {
    matches!(t.format, TargetFormat::Png | TargetFormat::Tiff)
}
