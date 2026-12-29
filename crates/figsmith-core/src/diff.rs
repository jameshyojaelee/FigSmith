//! Deterministic Pure-Rust Document Visual Diff & Dependency-Closed Hunk Resolution.
//!
//! Mirrors Track B3's `ghostDiff.ts` exact topological and referential invariants
//! (connectors, groups, clip masks, symbols, attribution credits, scale bars, membrane docks,
//! zoom insets, text-on-path, and path repeats) so every resolved hunk subset produces a valid
//! [`FigSmithDocV1`].

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::canon::to_canonical_bytes;
use crate::error::Failure;
use crate::motion::{effective_stagger_s, Motion, MotionAction};
use crate::schema::{
    validate, App, Artboard, ArtboardSpec, BoxMm, Credit, FigSmithDocV1, Id, Layer, MotionHook,
    ParentRef, Point, Preset, RenderFormat, RepeatSpec, SceneNode, SceneTree, SelectorKind,
    Source, SymbolDef, Theme, STANDARD_PORTS,
};
use crate::spatial::{HeuristicTextMetrics, SceneGeometry};

/// Alias matching the V4 document diff API contract.
pub type FigSmithDoc = FigSmithDocV1;

pub const MODIFY_ARTBOARD_HUNK_ID: &str = "modify-artboard";
pub const MODIFY_PALETTE_HUNK_ID: &str = "modify-palette";
pub const MODIFY_MOTION_HUNK_ID: &str = "modify-motion";
pub const MODIFY_MOTION_HOOKS_HUNK_ID: &str = "modify-motion-hooks";
pub const MODIFY_LAYERS_HUNK_ID: &str = "modify-layers";
pub const MODIFY_METADATA_HUNK_ID: &str = "modify-metadata";

pub fn add_node_hunk_id(node_id: &str) -> String {
    format!("add-node:{node_id}")
}

pub fn remove_node_hunk_id(node_id: &str) -> String {
    format!("remove-node:{node_id}")
}

pub fn modify_node_hunk_id(node_id: &str) -> String {
    format!("modify-node:{node_id}")
}

pub fn modify_credit_hunk_id(credit_id: &str) -> String {
    format!("modify-credits:{credit_id}")
}

pub fn modify_symbol_hunk_id(symbol_id: &str) -> String {
    format!("modify-symbol:{symbol_id}")
}

pub fn modify_provenance_hunk_id(source_id: &str) -> String {
    format!("modify-provenance:{source_id}")
}

fn mm3(v: f64) -> f64 {
    (v * 1000.0).round() / 1000.0
}

fn canonical_eq<T: Serialize>(a: &T, b: &T) -> bool {
    let (Ok(va), Ok(vb)) = (serde_json::to_value(a), serde_json::to_value(b)) else {
        return false;
    };
    match (to_canonical_bytes(&va), to_canonical_bytes(&vb)) {
        (Ok(ba), Ok(bb)) => ba == bb,
        _ => false,
    }
}

fn box_center(b: Option<BoxMm>) -> Option<Point> {
    b.map(|bx| [mm3(bx.x + bx.w / 2.0), mm3(bx.y + bx.h / 2.0)])
}

/// Property-level change between base and proposed values.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PropertyDiff {
    pub property: String,
    pub before: Value,
    pub after: Value,
}

/// 2D displacement delta in millimeters.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct DisplacementMm {
    pub dx: f64,
    pub dy: f64,
}

/// Fine-grained change kind for symbol and credit hunks.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EntryChangeType {
    Add,
    Remove,
    Modify,
}

/// One typed atomic diff hunk between a base document and a proposed document.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all_fields = "camelCase")]
pub enum GhostHunk {
    AddNode {
        id: String,
        node_id: Id,
        node_type: String,
        label: String,
        proposed_node: Box<SceneNode>,
        parent_id: Option<Id>,
        layer_id: Id,
        proposed_bounds: Option<BoxMm>,
        depends_on: Vec<String>,
    },
    RemoveNode {
        id: String,
        node_id: Id,
        node_type: String,
        label: String,
        base_node: Box<SceneNode>,
        parent_id: Option<Id>,
        layer_id: Id,
        base_bounds: Option<BoxMm>,
        depends_on: Vec<String>,
    },
    ModifyNode {
        id: String,
        node_id: Id,
        node_type: String,
        label: String,
        base_node: Box<SceneNode>,
        proposed_node: Box<SceneNode>,
        base_bounds: Option<BoxMm>,
        proposed_bounds: Option<BoxMm>,
        displacement_mm: DisplacementMm,
        property_diffs: Vec<PropertyDiff>,
        reparented: bool,
        depends_on: Vec<String>,
    },
    ModifyArtboard {
        id: String,
        label: String,
        base_preset: Preset,
        proposed_preset: Preset,
        base_artboard: Artboard,
        proposed_artboard: Artboard,
        base_artboards: Option<Vec<ArtboardSpec>>,
        proposed_artboards: Option<Vec<ArtboardSpec>>,
        property_diffs: Vec<PropertyDiff>,
        depends_on: Vec<String>,
    },
    ModifyPalette {
        id: String,
        label: String,
        base_theme: Theme,
        proposed_theme: Theme,
        property_diffs: Vec<PropertyDiff>,
        depends_on: Vec<String>,
    },
    ModifyMotion {
        id: String,
        label: String,
        base_motion: Option<Motion>,
        proposed_motion: Option<Motion>,
        depends_on: Vec<String>,
    },
    ModifyCredits {
        id: String,
        credit_id: Id,
        change_type: EntryChangeType,
        label: String,
        base_credit: Option<Box<Credit>>,
        proposed_credit: Option<Box<Credit>>,
        depends_on: Vec<String>,
    },
    ModifySymbol {
        id: String,
        symbol_id: Id,
        change_type: EntryChangeType,
        label: String,
        base_symbol: Option<Box<SymbolDef>>,
        proposed_symbol: Option<Box<SymbolDef>>,
        depends_on: Vec<String>,
    },
    ModifyMetadata {
        id: String,
        label: String,
        base_title: String,
        proposed_title: String,
        base_caption_panel_refs: Option<Vec<String>>,
        proposed_caption_panel_refs: Option<Vec<String>>,
        property_diffs: Vec<PropertyDiff>,
        depends_on: Vec<String>,
    },
    ModifyMotionHooks {
        id: String,
        label: String,
        base_motion_hooks: Option<BTreeMap<Id, MotionHook>>,
        proposed_motion_hooks: Option<BTreeMap<Id, MotionHook>>,
        depends_on: Vec<String>,
    },
    ModifyLayers {
        id: String,
        label: String,
        base_layers: Vec<Layer>,
        proposed_layers: Vec<Layer>,
        property_diffs: Vec<PropertyDiff>,
        depends_on: Vec<String>,
    },
    ModifyProvenance {
        id: String,
        source_id: Id,
        label: String,
        base_source: Box<Source>,
        proposed_source: Box<Source>,
        property_diffs: Vec<PropertyDiff>,
        depends_on: Vec<String>,
    },
}

impl GhostHunk {
    pub fn id(&self) -> &str {
        match self {
            GhostHunk::AddNode { id, .. }
            | GhostHunk::RemoveNode { id, .. }
            | GhostHunk::ModifyNode { id, .. }
            | GhostHunk::ModifyArtboard { id, .. }
            | GhostHunk::ModifyPalette { id, .. }
            | GhostHunk::ModifyMotion { id, .. }
            | GhostHunk::ModifyCredits { id, .. }
            | GhostHunk::ModifySymbol { id, .. }
            | GhostHunk::ModifyMetadata { id, .. }
            | GhostHunk::ModifyMotionHooks { id, .. }
            | GhostHunk::ModifyLayers { id, .. }
            | GhostHunk::ModifyProvenance { id, .. } => id.as_str(),
        }
    }

    pub fn depends_on(&self) -> &[String] {
        match self {
            GhostHunk::AddNode { depends_on, .. }
            | GhostHunk::RemoveNode { depends_on, .. }
            | GhostHunk::ModifyNode { depends_on, .. }
            | GhostHunk::ModifyArtboard { depends_on, .. }
            | GhostHunk::ModifyPalette { depends_on, .. }
            | GhostHunk::ModifyMotion { depends_on, .. }
            | GhostHunk::ModifyCredits { depends_on, .. }
            | GhostHunk::ModifySymbol { depends_on, .. }
            | GhostHunk::ModifyMetadata { depends_on, .. }
            | GhostHunk::ModifyMotionHooks { depends_on, .. }
            | GhostHunk::ModifyLayers { depends_on, .. }
            | GhostHunk::ModifyProvenance { depends_on, .. } => depends_on.as_slice(),
        }
    }
}

/// Summary counts across all hunks in a [`GhostDiffReport`].
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct GhostDiffSummary {
    pub total_hunks: usize,
    pub added_nodes: usize,
    pub removed_nodes: usize,
    pub modified_nodes: usize,
    pub displaced_nodes: usize,
    pub artboard_changed: bool,
    pub palette_changed: bool,
    pub motion_changed: bool,
    pub credits_changed: usize,
    pub symbols_changed: usize,
}

/// Complete deterministic diff between two [`FigSmithDocV1`] documents.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct GhostDiffReport {
    pub base_document_id: Id,
    pub proposed_document_id: Id,
    pub hunks: Vec<GhostHunk>,
    pub hunk_by_id: BTreeMap<String, GhostHunk>,
    pub summary: GhostDiffSummary,
    pub base_doc: FigSmithDocV1,
    pub proposed_doc: FigSmithDocV1,
}

/// Result of dependency-closed hunk resolution.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct HunkResolutionResult {
    pub resolved_ids: Vec<String>,
    pub auto_included_ids: Vec<String>,
    pub auto_excluded_ids: Vec<String>,
    pub reasons: BTreeMap<String, String>,
}

/// Result of applying a dependency-closed hunk subset to `base_doc`.
#[derive(Debug, Clone, PartialEq)]
pub struct ApplyHunksResult {
    pub doc: FigSmithDocV1,
    pub applied_count: usize,
    pub resolution: HunkResolutionResult,
}

fn parent_group_of(tree: &SceneTree, node_id: &Id) -> Option<Id> {
    match tree.parent.get(node_id) {
        Some(ParentRef::Group(g)) => Some(g.clone()),
        _ => None,
    }
}

fn layer_of(doc: &FigSmithDocV1, tree: &SceneTree, node_id: &Id) -> Id {
    tree.layer_of
        .get(node_id)
        .cloned()
        .unwrap_or_else(|| doc.layers[0].id.clone())
}

fn diff_json_objects(
    before: &Value,
    after: &Value,
    ignore_keys: &[&str],
) -> Vec<PropertyDiff> {
    let mut diffs = Vec::new();
    let (Some(bo), Some(ao)) = (before.as_object(), after.as_object()) else {
        return diffs;
    };
    let mut keys: BTreeSet<&str> = BTreeSet::new();
    for k in bo.keys() {
        keys.insert(k.as_str());
    }
    for k in ao.keys() {
        keys.insert(k.as_str());
    }
    for k in keys {
        if ignore_keys.contains(&k) {
            continue;
        }
        let bv = bo.get(k).cloned().unwrap_or(Value::Null);
        let av = ao.get(k).cloned().unwrap_or(Value::Null);
        if !canonical_eq(&bv, &av) {
            diffs.push(PropertyDiff {
                property: k.to_owned(),
                before: bv,
                after: av,
            });
        }
    }
    diffs
}

fn shared_children_reordered(base_children: &[Id], proposed_children: &[Id]) -> bool {
    let prop_set: BTreeSet<&Id> = proposed_children.iter().collect();
    let base_set: BTreeSet<&Id> = base_children.iter().collect();
    let base_shared: Vec<&Id> = base_children
        .iter()
        .filter(|c| prop_set.contains(*c))
        .collect();
    let prop_shared: Vec<&Id> = proposed_children
        .iter()
        .filter(|c| base_set.contains(*c))
        .collect();
    base_shared != prop_shared
}

fn collect_node_direct_dependencies(
    node: &SceneNode,
    proposed_doc: &FigSmithDocV1,
    base_doc: &FigSmithDocV1,
    proposed_tree: &SceneTree,
) -> Vec<String> {
    let mut deps = BTreeSet::new();
    let add_node_dep = |deps: &mut BTreeSet<String>, target_id: &Id| {
        if !base_doc.nodes.contains_key(target_id) && proposed_doc.nodes.contains_key(target_id) {
            deps.insert(add_node_hunk_id(target_id.as_str()));
        }
    };
    let add_credit_dep = |deps: &mut BTreeSet<String>, credit_id: &Id| {
        if !base_doc.attribution.contains_key(credit_id)
            && proposed_doc.attribution.contains_key(credit_id)
        {
            deps.insert(modify_credit_hunk_id(credit_id.as_str()));
        }
    };
    let add_symbol_dep = |deps: &mut BTreeSet<String>, sym_id: &Id| {
        if base_doc.symbol(sym_id).is_none() && proposed_doc.symbol(sym_id).is_some() {
            deps.insert(modify_symbol_hunk_id(sym_id.as_str()));
        }
    };

    // Ancestor groups that are newly added
    let mut cur_parent = parent_group_of(proposed_tree, node.id());
    while let Some(anc) = cur_parent {
        add_node_dep(&mut deps, &anc);
        cur_parent = parent_group_of(proposed_tree, &anc);
    }

    for cid in node.credit_ids() {
        add_credit_dep(&mut deps, cid);
    }
    match node {
        SceneNode::Icon(ic) => {
            add_credit_dep(&mut deps, &ic.icon_id);
        }
        SceneNode::Connector(c) => {
            add_node_dep(&mut deps, &c.from.node_id);
            add_node_dep(&mut deps, &c.to.node_id);
        }
        SceneNode::ScaleBar(sb) => {
            add_node_dep(&mut deps, &sb.panel_id);
        }
        SceneNode::Membrane(m) => {
            for d in &m.docks {
                add_node_dep(&mut deps, &d.icon_id);
            }
        }
        SceneNode::LinkedPanel(lp) => {
            if let Some(zs) = &lp.zoom_source {
                add_node_dep(&mut deps, &zs.panel_id);
            }
        }
        SceneNode::Text(t) => {
            if let Some(pid) = &t.path_id {
                add_node_dep(&mut deps, pid);
            }
        }
        SceneNode::Group(g) => {
            if let Some(cid) = &g.clip_child_id {
                add_node_dep(&mut deps, cid);
            }
            if let Some(sym) = &g.symbol_ref {
                add_symbol_dep(&mut deps, sym);
            }
            if let Some(RepeatSpec::Path { path_id, .. }) = &g.repeat {
                add_node_dep(&mut deps, path_id);
            }
        }
        _ => {}
    }

    deps.remove(&add_node_hunk_id(node.id().as_str()));
    deps.into_iter().collect()
}

fn collect_symbol_direct_dependencies(
    sym: &SymbolDef,
    proposed_doc: &FigSmithDocV1,
    base_doc: &FigSmithDocV1,
) -> Vec<String> {
    let mut deps = BTreeSet::new();
    for n in sym.nodes.values() {
        for cid in n.credit_ids() {
            if !base_doc.attribution.contains_key(cid)
                && proposed_doc.attribution.contains_key(cid)
            {
                deps.insert(modify_credit_hunk_id(cid.as_str()));
            }
        }
        if let SceneNode::Icon(ic) = n {
            if !base_doc.attribution.contains_key(&ic.icon_id)
                && proposed_doc.attribution.contains_key(&ic.icon_id)
            {
                deps.insert(modify_credit_hunk_id(ic.icon_id.as_str()));
            }
        }
        if let SceneNode::Group(g) = n {
            if let Some(sym_ref) = &g.symbol_ref {
                if sym_ref != &sym.id
                    && base_doc.symbol(sym_ref).is_none()
                    && proposed_doc.symbol(sym_ref).is_some()
                {
                    deps.insert(modify_symbol_hunk_id(sym_ref.as_str()));
                }
            }
            if let Some(RepeatSpec::Path { path_id, .. }) = &g.repeat {
                if !sym.nodes.contains_key(path_id)
                    && !base_doc.nodes.contains_key(path_id)
                    && proposed_doc.nodes.contains_key(path_id)
                {
                    deps.insert(add_node_hunk_id(path_id.as_str()));
                }
            }
        }
        if let SceneNode::Text(t) = n {
            if let Some(path_id) = &t.path_id {
                if !sym.nodes.contains_key(path_id)
                    && !base_doc.nodes.contains_key(path_id)
                    && proposed_doc.nodes.contains_key(path_id)
                {
                    deps.insert(add_node_hunk_id(path_id.as_str()));
                }
            }
        }
    }
    deps.into_iter().collect()
}

/// Compute typed atomic hunks between `base_doc` and `proposed_doc`.
pub fn diff_documents(base_doc: &FigSmithDocV1, proposed_doc: &FigSmithDocV1) -> GhostDiffReport {
    let base_tree = SceneTree::build(base_doc).unwrap_or_default();
    let prop_tree = SceneTree::build(proposed_doc).unwrap_or_default();
    let metrics = HeuristicTextMetrics::default();
    let base_geom = SceneGeometry::build(base_doc, &base_tree, &metrics);
    let prop_geom = SceneGeometry::build(proposed_doc, &prop_tree, &metrics);

    let mut hunks = Vec::new();
    let mut all_node_ids = BTreeSet::new();
    for id in base_doc.nodes.keys() {
        all_node_ids.insert(id.clone());
    }
    for id in proposed_doc.nodes.keys() {
        all_node_ids.insert(id.clone());
    }

    let mut added_nodes = 0usize;
    let mut removed_nodes = 0usize;
    let mut modified_nodes = 0usize;
    let mut displaced_nodes = 0usize;

    for node_id in all_node_ids {
        let base_node = base_doc.nodes.get(&node_id);
        let prop_node = proposed_doc.nodes.get(&node_id);

        match (base_node, prop_node) {
            (None, Some(pn)) => {
                let parent_id = parent_group_of(&prop_tree, &node_id);
                let layer_id = layer_of(proposed_doc, &prop_tree, &node_id);
                let proposed_bounds = prop_geom.bounds.get(&node_id).copied();
                let display = if pn.name().is_empty() {
                    node_id.as_str()
                } else {
                    pn.name()
                };
                hunks.push(GhostHunk::AddNode {
                    id: add_node_hunk_id(node_id.as_str()),
                    node_id: node_id.clone(),
                    node_type: pn.type_name().to_owned(),
                    label: format!("Add {} \"{}\"", pn.type_name(), display),
                    proposed_node: Box::new(pn.clone()),
                    parent_id,
                    layer_id,
                    proposed_bounds,
                    depends_on: collect_node_direct_dependencies(
                        pn,
                        proposed_doc,
                        base_doc,
                        &prop_tree,
                    ),
                });
                added_nodes += 1;
            }
            (Some(bn), None) => {
                let parent_id = parent_group_of(&base_tree, &node_id);
                let layer_id = layer_of(base_doc, &base_tree, &node_id);
                let base_bounds = base_geom.bounds.get(&node_id).copied();
                let mut depends_on = Vec::new();
                if let SceneNode::Group(g) = bn {
                    for cid in &g.children {
                        if !proposed_doc.nodes.contains_key(cid) {
                            depends_on.push(remove_node_hunk_id(cid.as_str()));
                        }
                    }
                    depends_on.sort();
                }
                let display = if bn.name().is_empty() {
                    node_id.as_str()
                } else {
                    bn.name()
                };
                hunks.push(GhostHunk::RemoveNode {
                    id: remove_node_hunk_id(node_id.as_str()),
                    node_id: node_id.clone(),
                    node_type: bn.type_name().to_owned(),
                    label: format!("Remove {} \"{}\"", bn.type_name(), display),
                    base_node: Box::new(bn.clone()),
                    parent_id,
                    layer_id,
                    base_bounds,
                    depends_on,
                });
                removed_nodes += 1;
            }
            (Some(bn), Some(pn)) => {
                let base_parent = parent_group_of(&base_tree, &node_id);
                let prop_parent = parent_group_of(&prop_tree, &node_id);
                let base_layer = layer_of(base_doc, &base_tree, &node_id);
                let prop_layer = layer_of(proposed_doc, &prop_tree, &node_id);
                let reparented = base_parent != prop_parent || base_layer != prop_layer;

                let ignore_children =
                    matches!((bn, pn), (SceneNode::Group(_), SceneNode::Group(_)));
                let bv = serde_json::to_value(bn).unwrap_or(Value::Null);
                let pv = serde_json::to_value(pn).unwrap_or(Value::Null);
                let mut property_diffs = diff_json_objects(
                    &bv,
                    &pv,
                    if ignore_children { &["children"] } else { &[] },
                );
                if let (SceneNode::Group(bg), SceneNode::Group(pg)) = (bn, pn) {
                    if shared_children_reordered(&bg.children, &pg.children) {
                        property_diffs.push(PropertyDiff {
                            property: "children".to_owned(),
                            before: serde_json::to_value(&bg.children).unwrap_or(Value::Null),
                            after: serde_json::to_value(&pg.children).unwrap_or(Value::Null),
                        });
                    }
                }
                if reparented {
                    if base_parent != prop_parent {
                        property_diffs.push(PropertyDiff {
                            property: "parentId".to_owned(),
                            before: serde_json::to_value(&base_parent).unwrap_or(Value::Null),
                            after: serde_json::to_value(&prop_parent).unwrap_or(Value::Null),
                        });
                    }
                    if base_layer != prop_layer {
                        property_diffs.push(PropertyDiff {
                            property: "layerId".to_owned(),
                            before: serde_json::to_value(&base_layer).unwrap_or(Value::Null),
                            after: serde_json::to_value(&prop_layer).unwrap_or(Value::Null),
                        });
                    }
                }

                if !property_diffs.is_empty() {
                    let base_bounds = base_geom.bounds.get(&node_id).copied();
                    let proposed_bounds = prop_geom.bounds.get(&node_id).copied();
                    let (dx, dy) = match (box_center(base_bounds), box_center(proposed_bounds)) {
                        (Some(bc), Some(pc)) => (mm3(pc[0] - bc[0]), mm3(pc[1] - bc[1])),
                        _ => match (bn.pose(), pn.pose()) {
                            (Some(bp), Some(pp)) => (
                                mm3(pp.origin_mm[0] - bp.origin_mm[0]),
                                mm3(pp.origin_mm[1] - bp.origin_mm[1]),
                            ),
                            _ => (0.0, 0.0),
                        },
                    };
                    if dx.hypot(dy) > 1e-3 {
                        displaced_nodes += 1;
                    }
                    let display = if pn.name().is_empty() {
                        node_id.as_str()
                    } else {
                        pn.name()
                    };
                    hunks.push(GhostHunk::ModifyNode {
                        id: modify_node_hunk_id(node_id.as_str()),
                        node_id: node_id.clone(),
                        node_type: pn.type_name().to_owned(),
                        label: format!("Modify {} \"{}\"", pn.type_name(), display),
                        base_node: Box::new(bn.clone()),
                        proposed_node: Box::new(pn.clone()),
                        base_bounds,
                        proposed_bounds,
                        displacement_mm: DisplacementMm { dx, dy },
                        property_diffs,
                        reparented,
                        depends_on: collect_node_direct_dependencies(
                            pn,
                            proposed_doc,
                            base_doc,
                            &prop_tree,
                        ),
                    });
                    modified_nodes += 1;
                }
            }
            (None, None) => {}
        }
    }

    // Artboard / preset / secondary artboards
    let mut artboard_changed = false;
    let mut artboard_diffs = Vec::new();
    if base_doc.journal_preset != proposed_doc.journal_preset {
        artboard_diffs.push(PropertyDiff {
            property: "journalPreset".to_owned(),
            before: serde_json::to_value(base_doc.journal_preset).unwrap_or(Value::Null),
            after: serde_json::to_value(proposed_doc.journal_preset).unwrap_or(Value::Null),
        });
    }
    if !canonical_eq(&base_doc.artboard, &proposed_doc.artboard) {
        let bv = serde_json::to_value(&base_doc.artboard).unwrap_or(Value::Null);
        let pv = serde_json::to_value(&proposed_doc.artboard).unwrap_or(Value::Null);
        artboard_diffs.extend(diff_json_objects(&bv, &pv, &[]));
    }
    if !canonical_eq(&base_doc.artboards, &proposed_doc.artboards) {
        artboard_diffs.push(PropertyDiff {
            property: "artboards".to_owned(),
            before: serde_json::to_value(&base_doc.artboards).unwrap_or(Value::Null),
            after: serde_json::to_value(&proposed_doc.artboards).unwrap_or(Value::Null),
        });
    }
    if !artboard_diffs.is_empty() {
        artboard_changed = true;
        hunks.push(GhostHunk::ModifyArtboard {
            id: MODIFY_ARTBOARD_HUNK_ID.to_owned(),
            label: format!(
                "Modify artboard ({}, {}x{} mm)",
                proposed_doc.journal_preset.as_str(),
                proposed_doc.artboard.width_mm,
                proposed_doc.artboard.height_mm
            ),
            base_preset: base_doc.journal_preset,
            proposed_preset: proposed_doc.journal_preset,
            base_artboard: base_doc.artboard.clone(),
            proposed_artboard: proposed_doc.artboard.clone(),
            base_artboards: base_doc.artboards.clone(),
            proposed_artboards: proposed_doc.artboards.clone(),
            property_diffs: artboard_diffs,
            depends_on: Vec::new(),
        });
    }

    // Palette / theme
    let mut palette_changed = false;
    if !canonical_eq(&base_doc.theme, &proposed_doc.theme) {
        palette_changed = true;
        let bv = serde_json::to_value(&base_doc.theme).unwrap_or(Value::Null);
        let pv = serde_json::to_value(&proposed_doc.theme).unwrap_or(Value::Null);
        hunks.push(GhostHunk::ModifyPalette {
            id: MODIFY_PALETTE_HUNK_ID.to_owned(),
            label: format!(
                "Modify palette ({} -> {})",
                base_doc.theme.palette_id.as_str(),
                proposed_doc.theme.palette_id.as_str()
            ),
            base_theme: base_doc.theme.clone(),
            proposed_theme: proposed_doc.theme.clone(),
            property_diffs: diff_json_objects(&bv, &pv, &[]),
            depends_on: Vec::new(),
        });
    }

    // Motion
    let mut motion_changed = false;
    if !canonical_eq(&base_doc.motion, &proposed_doc.motion) {
        motion_changed = true;
        let label = match (&base_doc.motion, &proposed_doc.motion) {
            (Some(_), Some(pm)) => format!("Modify motion ({}s)", pm.duration_s),
            (None, Some(pm)) => format!("Add motion ({}s)", pm.duration_s),
            (_, None) => "Remove motion timeline".to_owned(),
        };
        hunks.push(GhostHunk::ModifyMotion {
            id: MODIFY_MOTION_HUNK_ID.to_owned(),
            label,
            base_motion: base_doc.motion.clone(),
            proposed_motion: proposed_doc.motion.clone(),
            depends_on: Vec::new(),
        });
    }

    // Symbols
    let mut all_symbol_ids = BTreeSet::new();
    if let Some(m) = &base_doc.symbols {
        for k in m.keys() {
            all_symbol_ids.insert(k.clone());
        }
    }
    if let Some(m) = &proposed_doc.symbols {
        for k in m.keys() {
            all_symbol_ids.insert(k.clone());
        }
    }
    let mut symbols_changed = 0usize;
    for sym_id in all_symbol_ids {
        let bs = base_doc.symbol(&sym_id);
        let ps = proposed_doc.symbol(&sym_id);
        let hid = modify_symbol_hunk_id(sym_id.as_str());
        match (bs, ps) {
            (None, Some(ps)) => {
                symbols_changed += 1;
                let label = format!(
                    "Add symbol \"{}\"",
                    if ps.name.is_empty() {
                        sym_id.as_str()
                    } else {
                        ps.name.as_str()
                    }
                );
                let deps = collect_symbol_direct_dependencies(ps, proposed_doc, base_doc);
                hunks.push(GhostHunk::ModifySymbol {
                    id: hid,
                    symbol_id: sym_id,
                    change_type: EntryChangeType::Add,
                    label,
                    base_symbol: None,
                    proposed_symbol: Some(Box::new(ps.clone())),
                    depends_on: deps,
                });
            }
            (Some(bs), None) => {
                symbols_changed += 1;
                let label = format!(
                    "Remove symbol \"{}\"",
                    if bs.name.is_empty() {
                        sym_id.as_str()
                    } else {
                        bs.name.as_str()
                    }
                );
                hunks.push(GhostHunk::ModifySymbol {
                    id: hid,
                    symbol_id: sym_id,
                    change_type: EntryChangeType::Remove,
                    label,
                    base_symbol: Some(Box::new(bs.clone())),
                    proposed_symbol: None,
                    depends_on: Vec::new(),
                });
            }
            (Some(bs), Some(ps)) if !canonical_eq(bs, ps) => {
                symbols_changed += 1;
                let label = format!(
                    "Modify symbol \"{}\"",
                    if ps.name.is_empty() {
                        sym_id.as_str()
                    } else {
                        ps.name.as_str()
                    }
                );
                let deps = collect_symbol_direct_dependencies(ps, proposed_doc, base_doc);
                hunks.push(GhostHunk::ModifySymbol {
                    id: hid,
                    symbol_id: sym_id,
                    change_type: EntryChangeType::Modify,
                    label,
                    base_symbol: Some(Box::new(bs.clone())),
                    proposed_symbol: Some(Box::new(ps.clone())),
                    depends_on: deps,
                });
            }
            _ => {}
        }
    }

    // Attribution credits
    let mut all_credit_ids = BTreeSet::new();
    for k in base_doc.attribution.keys() {
        all_credit_ids.insert(k.clone());
    }
    for k in proposed_doc.attribution.keys() {
        all_credit_ids.insert(k.clone());
    }
    let mut credits_changed = 0usize;
    for credit_id in all_credit_ids {
        let bc = base_doc.attribution.get(&credit_id);
        let pc = proposed_doc.attribution.get(&credit_id);
        let hid = modify_credit_hunk_id(credit_id.as_str());
        match (bc, pc) {
            (None, Some(pc)) => {
                credits_changed += 1;
                let label = format!(
                    "Add credit \"{}\"",
                    if pc.title.is_empty() {
                        credit_id.as_str()
                    } else {
                        pc.title.as_str()
                    }
                );
                hunks.push(GhostHunk::ModifyCredits {
                    id: hid,
                    credit_id,
                    change_type: EntryChangeType::Add,
                    label,
                    base_credit: None,
                    proposed_credit: Some(Box::new(pc.clone())),
                    depends_on: Vec::new(),
                });
            }
            (Some(bc), None) => {
                credits_changed += 1;
                let label = format!(
                    "Remove credit \"{}\"",
                    if bc.title.is_empty() {
                        credit_id.as_str()
                    } else {
                        bc.title.as_str()
                    }
                );
                hunks.push(GhostHunk::ModifyCredits {
                    id: hid,
                    credit_id,
                    change_type: EntryChangeType::Remove,
                    label,
                    base_credit: Some(Box::new(bc.clone())),
                    proposed_credit: None,
                    depends_on: Vec::new(),
                });
            }
            (Some(bc), Some(pc)) if !canonical_eq(bc, pc) => {
                credits_changed += 1;
                let label = format!(
                    "Modify credit \"{}\"",
                    if pc.title.is_empty() {
                        credit_id.as_str()
                    } else {
                        pc.title.as_str()
                    }
                );
                hunks.push(GhostHunk::ModifyCredits {
                    id: hid,
                    credit_id,
                    change_type: EntryChangeType::Modify,
                    label,
                    base_credit: Some(Box::new(bc.clone())),
                    proposed_credit: Some(Box::new(pc.clone())),
                    depends_on: Vec::new(),
                });
            }
            _ => {}
        }
    }

    // Title & caption metadata
    let mut meta_diffs = Vec::new();
    if base_doc.title != proposed_doc.title {
        meta_diffs.push(PropertyDiff {
            property: "title".to_owned(),
            before: Value::String(base_doc.title.clone()),
            after: Value::String(proposed_doc.title.clone()),
        });
    }
    if !canonical_eq(&base_doc.caption_panel_refs, &proposed_doc.caption_panel_refs) {
        meta_diffs.push(PropertyDiff {
            property: "captionPanelRefs".to_owned(),
            before: serde_json::to_value(&base_doc.caption_panel_refs).unwrap_or(Value::Null),
            after: serde_json::to_value(&proposed_doc.caption_panel_refs).unwrap_or(Value::Null),
        });
    }
    if !meta_diffs.is_empty() {
        hunks.push(GhostHunk::ModifyMetadata {
            id: MODIFY_METADATA_HUNK_ID.to_owned(),
            label: "Modify figure title / caption refs".to_owned(),
            base_title: base_doc.title.clone(),
            proposed_title: proposed_doc.title.clone(),
            base_caption_panel_refs: base_doc.caption_panel_refs.clone(),
            proposed_caption_panel_refs: proposed_doc.caption_panel_refs.clone(),
            property_diffs: meta_diffs,
            depends_on: Vec::new(),
        });
    }

    // Motion hooks (`doc.motion_hooks`)
    fn norm_hooks(h: &Option<BTreeMap<Id, MotionHook>>) -> Option<&BTreeMap<Id, MotionHook>> {
        h.as_ref().filter(|m| !m.is_empty())
    }
    if !canonical_eq(
        &norm_hooks(&base_doc.motion_hooks),
        &norm_hooks(&proposed_doc.motion_hooks),
    ) {
        let label = match (
            norm_hooks(&base_doc.motion_hooks),
            norm_hooks(&proposed_doc.motion_hooks),
        ) {
            (None, Some(m)) => format!("Add motion hooks ({})", m.len()),
            (Some(_), None) => "Remove motion hooks".to_owned(),
            (Some(_), Some(m)) => format!("Modify motion hooks ({})", m.len()),
            (None, None) => unreachable!(),
        };
        hunks.push(GhostHunk::ModifyMotionHooks {
            id: MODIFY_MOTION_HOOKS_HUNK_ID.to_owned(),
            label,
            base_motion_hooks: base_doc.motion_hooks.clone(),
            proposed_motion_hooks: proposed_doc.motion_hooks.clone(),
            depends_on: Vec::new(),
        });
    }

    // Layers (layer order/add/delete, rename/visibility/lock, root z-order changes)
    let mut layer_diffs = Vec::new();
    let base_layer_ids: Vec<&Id> = base_doc.layers.iter().map(|l| &l.id).collect();
    let prop_layer_ids: Vec<&Id> = proposed_doc.layers.iter().map(|l| &l.id).collect();
    if base_layer_ids != prop_layer_ids {
        layer_diffs.push(PropertyDiff {
            property: "layers".to_owned(),
            before: serde_json::to_value(&base_layer_ids).unwrap_or(Value::Null),
            after: serde_json::to_value(&prop_layer_ids).unwrap_or(Value::Null),
        });
    }
    let prop_layers_by_id: BTreeMap<&Id, &Layer> =
        proposed_doc.layers.iter().map(|l| (&l.id, l)).collect();
    for bl in &base_doc.layers {
        if let Some(pl) = prop_layers_by_id.get(&bl.id) {
            if bl.name != pl.name {
                layer_diffs.push(PropertyDiff {
                    property: format!("layers.{}.name", bl.id),
                    before: Value::String(bl.name.clone()),
                    after: Value::String(pl.name.clone()),
                });
            }
            if bl.visible != pl.visible {
                layer_diffs.push(PropertyDiff {
                    property: format!("layers.{}.visible", bl.id),
                    before: Value::Bool(bl.visible),
                    after: Value::Bool(pl.visible),
                });
            }
            if bl.locked != pl.locked {
                layer_diffs.push(PropertyDiff {
                    property: format!("layers.{}.locked", bl.id),
                    before: Value::Bool(bl.locked),
                    after: Value::Bool(pl.locked),
                });
            }
            let prop_root_set: BTreeSet<Id> = pl.roots.iter().cloned().collect();
            if shared_children_reordered(&bl.roots, &pl.roots)
                || merge_ordered_ids(&bl.roots, &pl.roots, &prop_root_set) != pl.roots
            {
                layer_diffs.push(PropertyDiff {
                    property: format!("layers.{}.roots", bl.id),
                    before: serde_json::to_value(&bl.roots).unwrap_or(Value::Null),
                    after: serde_json::to_value(&pl.roots).unwrap_or(Value::Null),
                });
            }
        }
    }
    if !layer_diffs.is_empty() {
        hunks.push(GhostHunk::ModifyLayers {
            id: MODIFY_LAYERS_HUNK_ID.to_owned(),
            label: format!("Modify layers ({} changes)", layer_diffs.len()),
            base_layers: base_doc.layers.clone(),
            proposed_layers: proposed_doc.layers.clone(),
            property_diffs: layer_diffs,
            depends_on: Vec::new(),
        });
    }

    // Provenance updates on existing source entries (e.g. um_per_px calibration or history refresh)
    for (sid, base_src) in &base_doc.provenance {
        if let Some(prop_src) = proposed_doc.provenance.get(sid) {
            if !canonical_eq(base_src, prop_src) {
                let bv = serde_json::to_value(base_src).unwrap_or(Value::Null);
                let pv = serde_json::to_value(prop_src).unwrap_or(Value::Null);
                hunks.push(GhostHunk::ModifyProvenance {
                    id: modify_provenance_hunk_id(sid.as_str()),
                    source_id: sid.clone(),
                    label: format!("Modify provenance \"{sid}\""),
                    base_source: Box::new(base_src.clone()),
                    proposed_source: Box::new(prop_src.clone()),
                    property_diffs: diff_json_objects(&bv, &pv, &[]),
                    depends_on: Vec::new(),
                });
            }
        }
    }

    let mut hunk_by_id = BTreeMap::new();
    for h in &hunks {
        hunk_by_id.insert(h.id().to_owned(), h.clone());
    }

    let summary = GhostDiffSummary {
        total_hunks: hunks.len(),
        added_nodes,
        removed_nodes,
        modified_nodes,
        displaced_nodes,
        artboard_changed,
        palette_changed,
        motion_changed,
        credits_changed,
        symbols_changed,
    };

    GhostDiffReport {
        base_document_id: base_doc.document_id.clone(),
        proposed_document_id: proposed_doc.document_id.clone(),
        hunks,
        hunk_by_id,
        summary,
        base_doc: base_doc.clone(),
        proposed_doc: proposed_doc.clone(),
    }
}

fn effective_nodes<'a>(
    base_doc: &'a FigSmithDocV1,
    proposed_doc: &'a FigSmithDocV1,
    accepted: &BTreeSet<String>,
) -> BTreeMap<Id, &'a SceneNode> {
    let mut effective = BTreeMap::new();
    for (id, node) in &base_doc.nodes {
        if accepted.contains(&remove_node_hunk_id(id.as_str())) {
            continue;
        }
        if accepted.contains(&modify_node_hunk_id(id.as_str())) {
            if let Some(pn) = proposed_doc.nodes.get(id) {
                effective.insert(id.clone(), pn);
                continue;
            }
        }
        effective.insert(id.clone(), node);
    }
    for (id, node) in &proposed_doc.nodes {
        if !base_doc.nodes.contains_key(id) && accepted.contains(&add_node_hunk_id(id.as_str())) {
            effective.insert(id.clone(), node);
        }
    }
    effective
}

fn effective_symbols<'a>(
    base_doc: &'a FigSmithDocV1,
    proposed_doc: &'a FigSmithDocV1,
    accepted: &BTreeSet<String>,
) -> BTreeMap<Id, &'a SymbolDef> {
    let mut effective = BTreeMap::new();
    if let Some(base_syms) = &base_doc.symbols {
        for (sid, sym) in base_syms {
            let hid = modify_symbol_hunk_id(sid.as_str());
            if accepted.contains(&hid) {
                if let Some(ps) = proposed_doc.symbol(sid) {
                    effective.insert(sid.clone(), ps);
                }
            } else {
                effective.insert(sid.clone(), sym);
            }
        }
    }
    if let Some(prop_syms) = &proposed_doc.symbols {
        for (sid, sym) in prop_syms {
            if base_doc.symbol(sid).is_none()
                && accepted.contains(&modify_symbol_hunk_id(sid.as_str()))
            {
                effective.insert(sid.clone(), sym);
            }
        }
    }
    effective
}

fn effective_attribution<'a>(
    base_doc: &'a FigSmithDocV1,
    proposed_doc: &'a FigSmithDocV1,
    accepted: &BTreeSet<String>,
) -> BTreeMap<Id, &'a Credit> {
    let mut effective = BTreeMap::new();
    for (cid, bc) in &base_doc.attribution {
        let hid = modify_credit_hunk_id(cid.as_str());
        if accepted.contains(&hid) {
            if let Some(pc) = proposed_doc.attribution.get(cid) {
                effective.insert(cid.clone(), pc);
            }
        } else {
            effective.insert(cid.clone(), bc);
        }
    }
    for (cid, pc) in &proposed_doc.attribution {
        if !base_doc.attribution.contains_key(cid)
            && accepted.contains(&modify_credit_hunk_id(cid.as_str()))
        {
            effective.insert(cid.clone(), pc);
        }
    }
    effective
}

fn effective_provenance<'a>(
    base_doc: &'a FigSmithDocV1,
    proposed_doc: &'a FigSmithDocV1,
    accepted: &BTreeSet<String>,
) -> BTreeMap<Id, &'a Source> {
    let mut effective = BTreeMap::new();
    for (sid, bs) in &base_doc.provenance {
        let prov_hid = modify_provenance_hunk_id(sid.as_str());
        if accepted.contains(&prov_hid) {
            if let Some(ps) = proposed_doc.provenance.get(sid) {
                effective.insert(sid.clone(), ps);
                continue;
            }
        }
        effective.insert(sid.clone(), bs);
    }
    for (sid, ps) in &proposed_doc.provenance {
        if !base_doc.provenance.contains_key(sid)
            && (accepted.contains(&add_node_hunk_id(sid.as_str()))
                || accepted.contains(&modify_node_hunk_id(sid.as_str())))
        {
            effective.insert(sid.clone(), ps);
        }
    }
    effective
}

/// Mirror of `schema::node_has_port` evaluated against an effective post-selection attribution map.
fn eff_node_has_port(eff_attr: &BTreeMap<Id, &Credit>, node: &SceneNode, port: &str) -> bool {
    if node.is_derived() {
        return false;
    }
    if STANDARD_PORTS.contains(&port) {
        return true;
    }
    if let SceneNode::Icon(ic) = node {
        if let Some(credit) = eff_attr.get(&ic.icon_id) {
            return credit.ports.iter().any(|p| p.name.as_str() == port);
        }
    }
    if let SceneNode::ParametricProtein(prot) = node {
        if let Some(pinned) = &prot.pinned_residues {
            if pinned.iter().any(|r| r == port) {
                return true;
            }
        }
        if let Ok(spec) = prot.to_protein_spec() {
            if let Ok(proj) =
                figsmith_bio::protein::project_protein(&spec, prot.width_mm, prot.height_mm)
            {
                if proj.ports.iter().any(|rp| rp.id == port || rp.query == port) {
                    return true;
                }
            }
        }
    }
    false
}

fn provenance_compatible(node: &SceneNode, src: Option<&Source>) -> bool {
    match node {
        SceneNode::LinkedPanel(_) => src.is_some_and(|s| s.selector.kind != SelectorKind::Plate),
        SceneNode::Microplate(mp) if mp.source_id.is_some() => src.is_some_and(|s| {
            s.selector.app == App::Sigcurve
                && s.selector.kind == SelectorKind::Plate
                && s.render.format == RenderFormat::Plate
        }),
        _ => true,
    }
}

fn effective_ancestors_of(
    node_id: &Id,
    base_tree: &SceneTree,
    prop_tree: &SceneTree,
    eff_nodes: &BTreeMap<Id, &SceneNode>,
    accepted: &BTreeSet<String>,
) -> Vec<Id> {
    let mut out = Vec::new();
    let mut seen = BTreeSet::new();
    seen.insert(node_id.clone());
    let mut cur = effective_scope_of(node_id, base_tree, prop_tree, eff_nodes, accepted);
    while let Some(c) = cur {
        if !seen.insert(c.clone()) {
            break;
        }
        out.push(c.clone());
        cur = effective_scope_of(&c, base_tree, prop_tree, eff_nodes, accepted);
    }
    out
}

/// Targets that `validate` requires to live in the exact same group/root scope as `node`.
fn same_scope_targets(node: &SceneNode) -> Vec<(&Id, &'static str)> {
    match node {
        SceneNode::Connector(c) => vec![
            (&c.from.node_id, "connector start endpoint"),
            (&c.to.node_id, "connector end endpoint"),
        ],
        SceneNode::ScaleBar(sb) => vec![(&sb.panel_id, "scale bar target panel")],
        SceneNode::Membrane(m) => m
            .docks
            .iter()
            .map(|d| (&d.icon_id, "membrane docked icon"))
            .collect(),
        _ => Vec::new(),
    }
}

/// Compute the effective parent group scope (`ParentRef::scope()`) a surviving node will occupy
/// under `accepted`. Mirrors `apply_selected_hunks`'s ancestor fallback.
fn effective_scope_of(
    node_id: &Id,
    base_tree: &SceneTree,
    prop_tree: &SceneTree,
    eff_nodes: &BTreeMap<Id, &SceneNode>,
    accepted: &BTreeSet<String>,
) -> Option<Id> {
    let use_prop = accepted.contains(&add_node_hunk_id(node_id.as_str()))
        || accepted.contains(&modify_node_hunk_id(node_id.as_str()));
    let tree = if use_prop { prop_tree } else { base_tree };
    let mut cur = parent_group_of(tree, node_id);
    let mut seen = BTreeSet::new();
    while let Some(c) = cur {
        if !seen.insert(c.clone()) {
            break;
        }
        if matches!(eff_nodes.get(&c), Some(SceneNode::Group(_))) {
            return Some(c);
        }
        cur = parent_group_of(tree, &c);
    }
    None
}

/// Prune deleted or unaccepted node references from `Motion` timelines before schema validation
/// (mirrors `ghostDiff.ts::sanitizeMotion` plus Rust `ScaleBar` action and stagger constraints).
fn sanitize_motion(
    motion: Option<Motion>,
    surviving_nodes: &BTreeMap<Id, SceneNode>,
) -> Option<Motion> {
    let mut m = motion?;
    let total_dur = m.duration_s;
    for beat in &mut m.beats {
        if let Some(sp) = &mut beat.spotlight {
            sp.node_ids.retain(|nid| surviving_nodes.contains_key(nid));
            if sp.node_ids.is_empty() {
                beat.spotlight = None;
            }
        }
    }
    let beat_ids: BTreeSet<Id> = m.beats.iter().map(|b| b.id.clone()).collect();
    m.tracks.retain_mut(|tr| {
        let Some(target) = surviving_nodes.get(&tr.node_id) else {
            return false;
        };
        tr.actions.retain_mut(|act| {
            let keep = match act {
                MotionAction::CaptionType { beat_id, .. } => beat_ids.contains(beat_id),
                MotionAction::DrawConnector { .. } => matches!(
                    target,
                    SceneNode::Connector(_) | SceneNode::Membrane(_) | SceneNode::Dna(_)
                ),
                MotionAction::ScalePop { .. }
                | MotionAction::SlideIn { .. }
                | MotionAction::MoveTo { .. } => !matches!(target, SceneNode::ScaleBar(_)),
                MotionAction::FadeOut { scale_end, .. } => {
                    if matches!(target, SceneNode::ScaleBar(_))
                        && scale_end.is_some_and(|v| (v - 1.0).abs() > 1e-6)
                    {
                        *scale_end = None;
                    }
                    true
                }
                _ => true,
            };
            if keep {
                if let SceneNode::Group(g) = target {
                    if g.children.len() >= 2 {
                        if let Some(st) = act.stagger_s() {
                            if st > 0.0
                                && act.start_s()
                                    + (g.children.len() - 1) as f64 * st
                                    + act.duration_s()
                                    > total_dur + 1e-6
                            {
                                let max_s = effective_stagger_s(
                                    act.start_s(),
                                    act.duration_s(),
                                    total_dur,
                                    g.children.len(),
                                    st,
                                );
                                // Floor to 6 dp so canonical dp6 validation and duration bound both hold.
                                let floored = (max_s * 1_000_000.0).floor() / 1_000_000.0;
                                act.set_stagger_s((floored > 0.0).then_some(floored));
                            }
                        }
                    }
                }
            }
            keep
        });
        !tr.actions.is_empty()
    });
    Some(m)
}

/// Dependency-closed hunk selection resolver.
///
/// Mirrors Track B3's monotone-forbid restart loop so every resolved hunk set satisfies all
/// connector, group, clip-mask, symbol, attribution-credit, scale-bar, dock, zoom-source, and
/// path-reference invariants checked by [`validate`].
pub fn resolve_hunk_selection<'a, I1, I2>(
    report: &GhostDiffReport,
    accepted_hunk_ids: I1,
    rejected_hunk_ids: I2,
) -> HunkResolutionResult
where
    I1: IntoIterator<Item = &'a str>,
    I2: IntoIterator<Item = &'a str>,
{
    let base_doc = &report.base_doc;
    let proposed_doc = &report.proposed_doc;
    let hunk_by_id = &report.hunk_by_id;
    let base_tree = SceneTree::build(base_doc).unwrap_or_default();
    let prop_tree = SceneTree::build(proposed_doc).unwrap_or_default();

    let mut initial_accepted = BTreeSet::new();
    for id in accepted_hunk_ids {
        if hunk_by_id.contains_key(id) {
            initial_accepted.insert(id.to_owned());
        }
    }

    let mut forbidden = BTreeSet::new();
    let mut exclude_reasons: BTreeMap<String, String> = BTreeMap::new();
    for id in rejected_hunk_ids {
        if hunk_by_id.contains_key(id) {
            forbidden.insert(id.to_owned());
            if initial_accepted.contains(id) {
                exclude_reasons.insert(id.to_owned(), format!("Explicitly rejected hunk \"{id}\""));
            }
        }
    }

    let hunk_order: BTreeMap<&str, usize> = report
        .hunks
        .iter()
        .enumerate()
        .map(|(i, h)| (h.id(), i))
        .collect();

    let max_passes = report.hunks.len() + 4;
    let mut final_accepted = BTreeSet::new();
    let mut final_auto_included = BTreeSet::new();
    let mut final_include_reasons: BTreeMap<String, String> = BTreeMap::new();

    struct PassCtx<'b> {
        hunk_by_id: &'b BTreeMap<String, GhostHunk>,
        forbidden: &'b mut BTreeSet<String>,
        exclude_reasons: &'b mut BTreeMap<String, String>,
        accepted: BTreeSet<String>,
        auto_included: BTreeSet<String>,
        include_reasons: BTreeMap<String, String>,
        grew: bool,
        restarted: bool,
    }

    impl PassCtx<'_> {
        fn forbid(&mut self, hid: &str, reason: String) {
            if self.forbidden.insert(hid.to_owned()) {
                self.exclude_reasons.insert(hid.to_owned(), reason);
                self.restarted = true;
            }
        }

        fn require_hunk(
            &mut self,
            dep_id: &str,
            owner_id: &str,
            include_reason: String,
            blocked_reason: String,
        ) -> bool {
            if !self.hunk_by_id.contains_key(dep_id) {
                return true;
            }
            if self.accepted.contains(dep_id) {
                return true;
            }
            if self.forbidden.contains(dep_id) {
                self.forbid(owner_id, blocked_reason);
                return false;
            }
            self.accepted.insert(dep_id.to_owned());
            self.auto_included.insert(dep_id.to_owned());
            self.include_reasons
                .entry(dep_id.to_owned())
                .or_insert(include_reason);
            self.grew = true;
            true
        }

        fn protect_node(&mut self, target_id: &Id, reason: String) {
            let rem_hid = remove_node_hunk_id(target_id.as_str());
            if self.accepted.contains(&rem_hid) {
                self.forbid(&rem_hid, reason);
            }
        }

        fn protect_symbol(&mut self, sym_id: &Id, reason: String) {
            let sym_hid = modify_symbol_hunk_id(sym_id.as_str());
            if matches!(
                self.hunk_by_id.get(&sym_hid),
                Some(GhostHunk::ModifySymbol {
                    change_type: EntryChangeType::Remove,
                    ..
                })
            ) && self.accepted.contains(&sym_hid)
            {
                self.forbid(&sym_hid, reason);
            }
        }

        fn protect_credit(&mut self, cred_id: &Id, reason: String) {
            let cred_hid = modify_credit_hunk_id(cred_id.as_str());
            if matches!(
                self.hunk_by_id.get(&cred_hid),
                Some(GhostHunk::ModifyCredits {
                    change_type: EntryChangeType::Remove,
                    ..
                })
            ) && self.accepted.contains(&cred_hid)
            {
                self.forbid(&cred_hid, reason);
            }
        }
    }

    for _pass in 0..max_passes {
        let seed_accepted: BTreeSet<String> = initial_accepted
            .iter()
            .filter(|id| !forbidden.contains(*id))
            .cloned()
            .collect();
        let mut ctx = PassCtx {
            hunk_by_id,
            forbidden: &mut forbidden,
            exclude_reasons: &mut exclude_reasons,
            accepted: seed_accepted,
            auto_included: BTreeSet::new(),
            include_reasons: BTreeMap::new(),
            grew: true,
            restarted: false,
        };

        // Phase 1: Forward closure
        while ctx.grew && !ctx.restarted {
            ctx.grew = false;
            let snapshot: Vec<String> = ctx.accepted.iter().cloned().collect();
            for hid in snapshot {
                if ctx.restarted {
                    break;
                }
                let Some(hunk) = hunk_by_id.get(&hid) else {
                    continue;
                };

                match hunk {
                    GhostHunk::AddNode {
                        proposed_node, ..
                    }
                    | GhostHunk::ModifyNode {
                        proposed_node, ..
                    } => {
                        let node = proposed_node.as_ref();
                        let is_add = matches!(hunk, GhostHunk::AddNode { .. });

                        // Newly added ancestor groups
                        let mut cur_anc = parent_group_of(&prop_tree, node.id());
                        while let Some(anc) = cur_anc {
                            let anc_hid = add_node_hunk_id(anc.as_str());
                            if hunk_by_id.contains_key(&anc_hid)
                                && !ctx.require_hunk(
                                    &anc_hid,
                                    &hid,
                                    format!(
                                        "Included ancestor group \"{}\" required by {} node \"{}\"",
                                        anc,
                                        if is_add { "added" } else { "reparented" },
                                        node.id()
                                    ),
                                    format!(
                                        "Excluded \"{}\" because newly added ancestor group \"{}\" was rejected",
                                        node.id(),
                                        anc
                                    ),
                                )
                            {
                                break;
                            }
                            cur_anc = parent_group_of(&prop_tree, &anc);
                        }
                        if ctx.restarted {
                            break;
                        }

                        // Required newly added target nodes
                        let mut node_targets: Vec<(&Id, &str)> = Vec::new();
                        match node {
                            SceneNode::Connector(c) => {
                                node_targets.push((&c.from.node_id, "connector start endpoint"));
                                node_targets.push((&c.to.node_id, "connector end endpoint"));
                            }
                            SceneNode::ScaleBar(sb) => {
                                node_targets.push((&sb.panel_id, "scale bar target panel"));
                            }
                            SceneNode::Membrane(m) => {
                                for d in &m.docks {
                                    node_targets.push((&d.icon_id, "membrane docked icon"));
                                }
                            }
                            SceneNode::LinkedPanel(lp) => {
                                if let Some(zs) = &lp.zoom_source {
                                    node_targets.push((&zs.panel_id, "zoom inset source panel"));
                                }
                            }
                            SceneNode::Text(t) => {
                                if let Some(pid) = &t.path_id {
                                    node_targets.push((pid, "text-on-path target"));
                                }
                            }
                            SceneNode::Group(g) => {
                                if let Some(cid) = &g.clip_child_id {
                                    node_targets.push((cid, "group clip mask child"));
                                }
                                if let Some(RepeatSpec::Path { path_id, .. }) = &g.repeat {
                                    node_targets.push((path_id, "path repeat target"));
                                }
                            }
                            _ => {}
                        }
                        for (target_id, role) in node_targets {
                            let target_add_hid = add_node_hunk_id(target_id.as_str());
                            if hunk_by_id.contains_key(&target_add_hid)
                                && !ctx.require_hunk(
                                    &target_add_hid,
                                    &hid,
                                    format!("Included \"{target_id}\" ({role} for \"{}\")", node.id()),
                                    format!(
                                        "Excluded \"{}\" because required {role} \"{target_id}\" was rejected",
                                        node.id()
                                    ),
                                )
                            {
                                break;
                            }
                        }
                        if ctx.restarted {
                            break;
                        }

                        // Couple same-scope reparenting hunks across Connector / ScaleBar / Membrane edges:
                        // (a) Outgoing: if `node` lives in `prop_scope`, any existing target that moved into
                        //     `prop_scope` in `proposed_doc` must have its `modify-node` hunk included.
                        let prop_scope = parent_group_of(&prop_tree, node.id());
                        for (target_id, role) in same_scope_targets(node) {
                            if base_doc.nodes.contains_key(target_id)
                                && proposed_doc.nodes.contains_key(target_id)
                                && parent_group_of(&base_tree, target_id) != prop_scope
                                && parent_group_of(&prop_tree, target_id) == prop_scope
                            {
                                let target_mod_hid = modify_node_hunk_id(target_id.as_str());
                                if hunk_by_id.contains_key(&target_mod_hid)
                                    && !ctx.require_hunk(
                                        &target_mod_hid,
                                        &hid,
                                        format!(
                                            "Included reparenting of {role} \"{target_id}\" to stay in same scope as \"{}\"",
                                            node.id()
                                        ),
                                        format!(
                                            "Excluded \"{}\" because reparenting of {role} \"{target_id}\" was rejected",
                                            node.id()
                                        ),
                                    )
                                {
                                    break;
                                }
                            }
                        }
                        if ctx.restarted {
                            break;
                        }

                        // (b) Incoming: if `ModifyNode` reparents `node` to a new group scope, couple any
                        //     base-doc Connector / ScaleBar / Membrane that shares a same-scope edge with `node`.
                        if !is_add && parent_group_of(&base_tree, node.id()) != prop_scope {
                            for (owner_id, base_owner) in &base_doc.nodes {
                                let matching_role = same_scope_targets(base_owner)
                                    .into_iter()
                                    .find(|(tid, _)| *tid == node.id())
                                    .map(|(_, role)| role);
                                let Some(role) = matching_role else {
                                    continue;
                                };
                                if proposed_doc.nodes.contains_key(owner_id) {
                                    let owner_mod_hid = modify_node_hunk_id(owner_id.as_str());
                                    if hunk_by_id.contains_key(&owner_mod_hid)
                                        && !ctx.require_hunk(
                                            &owner_mod_hid,
                                            &hid,
                                            format!(
                                                "Included update to \"{owner_id}\" to preserve same-scope {role} with \"{}\"",
                                                node.id()
                                            ),
                                            format!(
                                                "Excluded reparenting of \"{}\" because \"{owner_id}\" (same-scope {role}) was rejected",
                                                node.id()
                                            ),
                                        )
                                    {
                                        break;
                                    }
                                } else {
                                    let owner_rem_hid = remove_node_hunk_id(owner_id.as_str());
                                    if hunk_by_id.contains_key(&owner_rem_hid)
                                        && !ctx.require_hunk(
                                            &owner_rem_hid,
                                            &hid,
                                            format!(
                                                "Included removal of \"{owner_id}\" whose same-scope {role} \"{}\" was reparented",
                                                node.id()
                                            ),
                                            format!(
                                                "Excluded reparenting of \"{}\" because \"{owner_id}\" must remain in the same scope",
                                                node.id()
                                            ),
                                        )
                                    {
                                        break;
                                    }
                                }
                            }
                        }
                        if ctx.restarted {
                            break;
                        }

                        // Clip mask child reparented into this group
                        if let SceneNode::Group(g) = node {
                            if let Some(clip_id) = &g.clip_child_id {
                                let clip_mod_hid = modify_node_hunk_id(clip_id.as_str());
                                if hunk_by_id.contains_key(&clip_mod_hid)
                                    && parent_group_of(&prop_tree, clip_id).as_ref() == Some(&g.id)
                                    && parent_group_of(&base_tree, clip_id).as_ref() != Some(&g.id)
                                    && !ctx.require_hunk(
                                        &clip_mod_hid,
                                        &hid,
                                        format!(
                                            "Included reparenting of clip mask child \"{clip_id}\" into group \"{}\"",
                                            g.id
                                        ),
                                        format!(
                                            "Excluded \"{}\" because reparenting of clip mask child \"{clip_id}\" was rejected",
                                            g.id
                                        ),
                                    )
                                {
                                    break;
                                }
                            }
                            // Newly added symbol definition
                            if let Some(sym_ref) = &g.symbol_ref {
                                let sym_hid = modify_symbol_hunk_id(sym_ref.as_str());
                                if matches!(
                                    hunk_by_id.get(&sym_hid),
                                    Some(GhostHunk::ModifySymbol {
                                        change_type: EntryChangeType::Add,
                                        ..
                                    })
                                ) && !ctx.require_hunk(
                                    &sym_hid,
                                    &hid,
                                    format!(
                                        "Included symbol \"{sym_ref}\" referenced by group \"{}\"",
                                        g.id
                                    ),
                                    format!(
                                        "Excluded \"{}\" because required symbol \"{sym_ref}\" was rejected",
                                        g.id
                                    ),
                                ) {
                                    break;
                                }
                            }
                        }
                        if ctx.restarted {
                            break;
                        }

                        // Newly added credits (credit_ids + Icon.icon_id)
                        let mut needed_credits: BTreeSet<&Id> =
                            node.credit_ids().iter().collect();
                        if let SceneNode::Icon(ic) = node {
                            needed_credits.insert(&ic.icon_id);
                        }
                        for cid in needed_credits {
                            let cred_hid = modify_credit_hunk_id(cid.as_str());
                            if matches!(
                                hunk_by_id.get(&cred_hid),
                                Some(GhostHunk::ModifyCredits {
                                    change_type: EntryChangeType::Add,
                                    ..
                                })
                            ) && !ctx.require_hunk(
                                &cred_hid,
                                &hid,
                                format!(
                                    "Included attribution credit \"{cid}\" required by node \"{}\"",
                                    node.id()
                                ),
                                format!(
                                    "Excluded \"{}\" because required attribution credit \"{cid}\" was rejected",
                                    node.id()
                                ),
                            ) {
                                break;
                            }
                        }
                        if ctx.restarted {
                            break;
                        }

                        // (c) Connector endpoint port additions: if proposed connector targets a custom
                        //     port introduced by a modified node or credit, pull that hunk in.
                        if let SceneNode::Connector(c) = node {
                            let base_attr_map: BTreeMap<Id, &Credit> = base_doc
                                .attribution
                                .iter()
                                .map(|(k, v)| (k.clone(), v))
                                .collect();
                            for end in [&c.from, &c.to] {
                                if let Some(base_target) = base_doc.nodes.get(&end.node_id) {
                                    if !eff_node_has_port(
                                        &base_attr_map,
                                        base_target,
                                        end.port.as_str(),
                                    ) {
                                        let target_mod = modify_node_hunk_id(end.node_id.as_str());
                                        if hunk_by_id.contains_key(&target_mod)
                                            && !ctx.require_hunk(
                                                &target_mod,
                                                &hid,
                                                format!(
                                                    "Included update to \"{}\" providing port \"{}\" for connector \"{}\"",
                                                    end.node_id, end.port, c.id
                                                ),
                                                format!(
                                                    "Excluded connector \"{}\" because endpoint \"{}\" update for port \"{}\" was rejected",
                                                    c.id, end.node_id, end.port
                                                ),
                                            )
                                        {
                                            break;
                                        }
                                        if let Some(SceneNode::Icon(ic)) =
                                            proposed_doc.nodes.get(&end.node_id)
                                        {
                                            let cred_hid =
                                                modify_credit_hunk_id(ic.icon_id.as_str());
                                            if hunk_by_id.contains_key(&cred_hid)
                                                && !ctx.require_hunk(
                                                    &cred_hid,
                                                    &hid,
                                                    format!(
                                                        "Included credit \"{}\" providing port \"{}\" for connector \"{}\"",
                                                        ic.icon_id, end.port, c.id
                                                    ),
                                                    format!(
                                                        "Excluded connector \"{}\" because credit \"{}\" update for port \"{}\" was rejected",
                                                        c.id, ic.icon_id, end.port
                                                    ),
                                                )
                                            {
                                                break;
                                            }
                                        }
                                    }
                                }
                            }
                        }
                        if ctx.restarted {
                            break;
                        }

                        // (d) Panel group promotion/demotion exclusivity: `schema::validate` forbids
                        //     nested lettered panels; couple any ancestor/descendant panel clear or removal.
                        if let SceneNode::Group(pg) = node {
                            if pg.panel.is_some() {
                                let mut related_panel_groups: BTreeSet<Id> = BTreeSet::new();
                                for anc in base_tree
                                    .ancestors(&pg.id)
                                    .into_iter()
                                    .chain(prop_tree.ancestors(&pg.id))
                                {
                                    if anc != pg.id {
                                        related_panel_groups.insert(anc);
                                    }
                                }
                                for (oid, onode) in &base_doc.nodes {
                                    if oid == &pg.id {
                                        continue;
                                    }
                                    if matches!(onode, SceneNode::Group(og) if og.panel.is_some())
                                        && (base_tree.ancestors(oid).contains(&pg.id)
                                            || prop_tree.ancestors(oid).contains(&pg.id))
                                    {
                                        related_panel_groups.insert(oid.clone());
                                    }
                                }
                                for other_id in related_panel_groups {
                                    let had_panel = matches!(
                                        base_doc.nodes.get(&other_id),
                                        Some(SceneNode::Group(og)) if og.panel.is_some()
                                    );
                                    if !had_panel {
                                        continue;
                                    }
                                    let dep_hid = if proposed_doc.nodes.contains_key(&other_id) {
                                        modify_node_hunk_id(other_id.as_str())
                                    } else {
                                        remove_node_hunk_id(other_id.as_str())
                                    };
                                    if hunk_by_id.contains_key(&dep_hid)
                                        && !ctx.require_hunk(
                                            &dep_hid,
                                            &hid,
                                            format!(
                                                "Included panel update on \"{other_id}\" to avoid nested panel with \"{}\"",
                                                pg.id
                                            ),
                                            format!(
                                                "Excluded panel update on \"{}\" because nested panel \"{other_id}\" was rejected",
                                                pg.id
                                            ),
                                        )
                                    {
                                        break;
                                    }
                                }
                            }
                        }
                        if ctx.restarted {
                            break;
                        }

                        // (e) Port removal & same-ID variant replacement coupling on ModifyNode
                        if let GhostHunk::ModifyNode {
                            node_id,
                            base_node,
                            proposed_node,
                            ..
                        } = hunk
                        {
                            let prop_attr_map: BTreeMap<Id, &Credit> = proposed_doc
                                .attribution
                                .iter()
                                .map(|(k, v)| (k.clone(), v))
                                .collect();
                            let variant_changed =
                                base_node.type_name() != proposed_node.type_name();

                            for (oid, base_other) in &base_doc.nodes {
                                if oid == node_id {
                                    continue;
                                }
                                let needs_couple = match base_other {
                                    SceneNode::Connector(c) => {
                                        let bad_from = c.from.node_id == *node_id
                                            && !eff_node_has_port(
                                                &prop_attr_map,
                                                proposed_node,
                                                c.from.port.as_str(),
                                            );
                                        let bad_to = c.to.node_id == *node_id
                                            && !eff_node_has_port(
                                                &prop_attr_map,
                                                proposed_node,
                                                c.to.port.as_str(),
                                            );
                                        bad_from || bad_to
                                    }
                                    SceneNode::ScaleBar(sb) => {
                                        variant_changed
                                            && sb.panel_id == *node_id
                                            && !matches!(
                                                proposed_node.as_ref(),
                                                SceneNode::LinkedPanel(_)
                                            )
                                    }
                                    SceneNode::Membrane(m) => {
                                        variant_changed
                                            && m.docks.iter().any(|d| d.icon_id == *node_id)
                                            && !matches!(
                                                proposed_node.as_ref(),
                                                SceneNode::Icon(_)
                                                    | SceneNode::Group(_)
                                                    | SceneNode::Shape(_)
                                                    | SceneNode::VectorPath(_)
                                            )
                                    }
                                    SceneNode::Group(g) => {
                                        variant_changed
                                            && g.clip_child_id.as_ref() == Some(node_id)
                                            && !matches!(
                                                proposed_node.as_ref(),
                                                SceneNode::Shape(_) | SceneNode::VectorPath(_)
                                            )
                                    }
                                    _ => false,
                                };
                                if needs_couple {
                                    let dep_hid = if proposed_doc.nodes.contains_key(oid) {
                                        modify_node_hunk_id(oid.as_str())
                                    } else {
                                        remove_node_hunk_id(oid.as_str())
                                    };
                                    if hunk_by_id.contains_key(&dep_hid)
                                        && !ctx.require_hunk(
                                            &dep_hid,
                                            &hid,
                                            format!(
                                                "Included dependent update on \"{oid}\" after port/type change on \"{node_id}\""
                                            ),
                                            format!(
                                                "Excluded update on \"{node_id}\" because dependent \"{oid}\" update/removal was rejected"
                                            ),
                                        )
                                    {
                                        break;
                                    }
                                }
                            }
                            if ctx.restarted {
                                break;
                            }

                            // If a Group was replaced in-place by a non-Group variant, couple its children
                            if variant_changed {
                                if let SceneNode::Group(bg) = base_node.as_ref() {
                                    if !matches!(proposed_node.as_ref(), SceneNode::Group(_)) {
                                        for cid in &bg.children {
                                            let dep_hid = if proposed_doc.nodes.contains_key(cid) {
                                                modify_node_hunk_id(cid.as_str())
                                            } else {
                                                remove_node_hunk_id(cid.as_str())
                                            };
                                            if hunk_by_id.contains_key(&dep_hid)
                                                && !ctx.require_hunk(
                                                    &dep_hid,
                                                    &hid,
                                                    format!(
                                                        "Included child \"{cid}\" update after group \"{node_id}\" variant replacement"
                                                    ),
                                                    format!(
                                                        "Excluded variant replacement of \"{node_id}\" because child \"{cid}\" update was rejected"
                                                    ),
                                                )
                                            {
                                                break;
                                            }
                                        }
                                    }
                                }
                                // If LinkedPanel <-> Microplate switched, couple provenance update
                                let prov_hid = modify_provenance_hunk_id(node_id.as_str());
                                if hunk_by_id.contains_key(&prov_hid)
                                    && !provenance_compatible(
                                        proposed_node.as_ref(),
                                        base_doc.provenance.get(node_id),
                                    )
                                {
                                    let _ = ctx.require_hunk(
                                        &prov_hid,
                                        &hid,
                                        format!(
                                            "Included provenance update for \"{node_id}\" matching new node variant"
                                        ),
                                        format!(
                                            "Excluded variant replacement of \"{node_id}\" because provenance update was rejected"
                                        ),
                                    );
                                }
                            }
                        }
                    }
                    GhostHunk::ModifyCredits {
                        credit_id,
                        proposed_credit: Some(pc),
                        ..
                    } => {
                        let mut prop_attr_map: BTreeMap<Id, &Credit> = base_doc
                            .attribution
                            .iter()
                            .map(|(k, v)| (k.clone(), v))
                            .collect();
                        prop_attr_map.insert(credit_id.clone(), pc.as_ref());
                        for (cid, node) in &base_doc.nodes {
                            let SceneNode::Connector(c) = node else {
                                continue;
                            };
                            let mut broken = false;
                            for end in [&c.from, &c.to] {
                                if let Some(target @ SceneNode::Icon(ic)) =
                                    base_doc.nodes.get(&end.node_id)
                                {
                                    if &ic.icon_id == credit_id
                                        && !eff_node_has_port(
                                            &prop_attr_map,
                                            target,
                                            end.port.as_str(),
                                        )
                                    {
                                        broken = true;
                                    }
                                }
                            }
                            if broken {
                                let dep_hid = if proposed_doc.nodes.contains_key(cid) {
                                    modify_node_hunk_id(cid.as_str())
                                } else {
                                    remove_node_hunk_id(cid.as_str())
                                };
                                if hunk_by_id.contains_key(&dep_hid)
                                    && !ctx.require_hunk(
                                        &dep_hid,
                                        &hid,
                                        format!(
                                            "Included connector \"{cid}\" update because credit \"{credit_id}\" removed a referenced port"
                                        ),
                                        format!(
                                            "Excluded credit \"{credit_id}\" update because connector \"{cid}\" still uses a removed port"
                                        ),
                                    )
                                {
                                    break;
                                }
                            }
                        }
                    }
                    GhostHunk::ModifyProvenance {
                        source_id,
                        proposed_source,
                        ..
                    } => {
                        if let Some(base_owner) = base_doc.nodes.get(source_id) {
                            if !provenance_compatible(base_owner, Some(proposed_source.as_ref())) {
                                let node_mod = modify_node_hunk_id(source_id.as_str());
                                if hunk_by_id.contains_key(&node_mod) {
                                    let _ = ctx.require_hunk(
                                        &node_mod,
                                        &hid,
                                        format!(
                                            "Included node \"{source_id}\" update to match updated provenance kind"
                                        ),
                                        format!(
                                            "Excluded provenance \"{source_id}\" update because owning node update was rejected"
                                        ),
                                    );
                                }
                            }
                        }
                    }
                    GhostHunk::RemoveNode {
                        node_id, base_node, ..
                    } => {
                        if let SceneNode::Group(g) = base_node.as_ref() {
                            for cid in &g.children {
                                let child_rem_hid = remove_node_hunk_id(cid.as_str());
                                if hunk_by_id.contains_key(&child_rem_hid)
                                    && !ctx.require_hunk(
                                        &child_rem_hid,
                                        &hid,
                                        format!(
                                            "Included child removal \"{cid}\" with deleted group \"{node_id}\""
                                        ),
                                        format!(
                                            "Excluded removal of group \"{node_id}\" because child \"{cid}\" must be retained"
                                        ),
                                    )
                                {
                                    break;
                                }
                            }
                        }
                    }
                    GhostHunk::ModifySymbol {
                        proposed_symbol: Some(sym),
                        ..
                    } => {
                        for sn in sym.nodes.values() {
                            if let SceneNode::Group(g) = sn {
                                if let Some(sym_ref) = &g.symbol_ref {
                                    if sym_ref != &sym.id {
                                        let nested_hid = modify_symbol_hunk_id(sym_ref.as_str());
                                        if matches!(
                                            hunk_by_id.get(&nested_hid),
                                            Some(GhostHunk::ModifySymbol {
                                                change_type: EntryChangeType::Add,
                                                ..
                                            })
                                        ) && !ctx.require_hunk(
                                            &nested_hid,
                                            &hid,
                                            format!(
                                                "Included nested symbol \"{sym_ref}\" required by symbol \"{}\"",
                                                sym.id
                                            ),
                                            format!(
                                                "Excluded symbol \"{}\" because nested symbol \"{sym_ref}\" was rejected",
                                                sym.id
                                            ),
                                        ) {
                                            break;
                                        }
                                    }
                                }
                            }
                            let mut sym_credits: BTreeSet<&Id> = sn.credit_ids().iter().collect();
                            if let SceneNode::Icon(ic) = sn {
                                sym_credits.insert(&ic.icon_id);
                            }
                            for cid in sym_credits {
                                let cred_hid = modify_credit_hunk_id(cid.as_str());
                                if matches!(
                                    hunk_by_id.get(&cred_hid),
                                    Some(GhostHunk::ModifyCredits {
                                        change_type: EntryChangeType::Add,
                                        ..
                                    })
                                ) && !ctx.require_hunk(
                                    &cred_hid,
                                    &hid,
                                    format!(
                                        "Included attribution credit \"{cid}\" required by symbol \"{}\"",
                                        sym.id
                                    ),
                                    format!(
                                        "Excluded symbol \"{}\" because credit \"{cid}\" was rejected",
                                        sym.id
                                    ),
                                ) {
                                    break;
                                }
                            }
                            let ext_path_id = match sn {
                                SceneNode::Text(t) => t
                                    .path_id
                                    .as_ref()
                                    .filter(|pid| !sym.nodes.contains_key(*pid)),
                                SceneNode::Group(g) => match &g.repeat {
                                    Some(RepeatSpec::Path { path_id, .. })
                                        if !sym.nodes.contains_key(path_id) =>
                                    {
                                        Some(path_id)
                                    }
                                    _ => None,
                                },
                                _ => None,
                            };
                            if let Some(pid) = ext_path_id {
                                let path_add_hid = add_node_hunk_id(pid.as_str());
                                if hunk_by_id.contains_key(&path_add_hid)
                                    && !ctx.require_hunk(
                                        &path_add_hid,
                                        &hid,
                                        format!(
                                            "Included path \"{pid}\" referenced by symbol \"{}\"",
                                            sym.id
                                        ),
                                        format!(
                                            "Excluded symbol \"{}\" because referenced path \"{pid}\" was rejected",
                                            sym.id
                                        ),
                                    )
                                {
                                    break;
                                }
                            }
                        }
                    }
                    _ => {}
                }
            }
        }

        if ctx.restarted {
            continue;
        }

        // Phase 2: Survival integrity checks (forbid any removal or incompatible partial edit
        // that would violate schema::validate on the effective post-selection document)
        let eff_nodes = effective_nodes(base_doc, proposed_doc, &ctx.accepted);
        let eff_symbols = effective_symbols(base_doc, proposed_doc, &ctx.accepted);
        let eff_attr = effective_attribution(base_doc, proposed_doc, &ctx.accepted);
        let eff_prov = effective_provenance(base_doc, proposed_doc, &ctx.accepted);

        for n in eff_nodes.values() {
            match n {
                SceneNode::Connector(c) => {
                    ctx.protect_node(
                        &c.from.node_id,
                        format!(
                            "Retained endpoint \"{}\" because surviving connector \"{}\" references it",
                            c.from.node_id, c.id
                        ),
                    );
                    ctx.protect_node(
                        &c.to.node_id,
                        format!(
                            "Retained endpoint \"{}\" because surviving connector \"{}\" references it",
                            c.to.node_id, c.id
                        ),
                    );
                    for end in [&c.from, &c.to] {
                        if let Some(target) = eff_nodes.get(&end.node_id) {
                            if target.is_derived()
                                || end.node_id == c.id
                                || !eff_node_has_port(&eff_attr, target, end.port.as_str())
                            {
                                let reason = format!(
                                    "Excluded incompatible port/endpoint \"{}:{}\" referenced by connector \"{}\"",
                                    end.node_id, end.port, c.id
                                );
                                let c_add = add_node_hunk_id(c.id.as_str());
                                let c_mod = modify_node_hunk_id(c.id.as_str());
                                let t_mod = modify_node_hunk_id(end.node_id.as_str());
                                let icon_cred = match target {
                                    SceneNode::Icon(ic) => {
                                        Some(modify_credit_hunk_id(ic.icon_id.as_str()))
                                    }
                                    _ => None,
                                };
                                if ctx.accepted.contains(&c_add) {
                                    ctx.forbid(&c_add, reason);
                                } else if ctx.accepted.contains(&c_mod) {
                                    ctx.forbid(&c_mod, reason);
                                } else if ctx.accepted.contains(&t_mod) {
                                    ctx.forbid(&t_mod, reason);
                                } else if let Some(ch) = icon_cred {
                                    if ctx.accepted.contains(&ch) {
                                        ctx.forbid(&ch, reason);
                                    }
                                }
                            }
                        }
                    }
                }
                SceneNode::ScaleBar(sb) => {
                    ctx.protect_node(
                        &sb.panel_id,
                        format!(
                            "Retained panel \"{}\" because surviving scale_bar \"{}\" references it",
                            sb.panel_id, sb.id
                        ),
                    );
                    if let Some(target) = eff_nodes.get(&sb.panel_id) {
                        if !matches!(target, SceneNode::LinkedPanel(_)) {
                            let reason = format!(
                                "Excluded incompatible variant on \"{}\" because scale_bar \"{}\" requires a linked_panel",
                                sb.panel_id, sb.id
                            );
                            let sb_add = add_node_hunk_id(sb.id.as_str());
                            let sb_mod = modify_node_hunk_id(sb.id.as_str());
                            let t_mod = modify_node_hunk_id(sb.panel_id.as_str());
                            if ctx.accepted.contains(&sb_add) {
                                ctx.forbid(&sb_add, reason);
                            } else if ctx.accepted.contains(&sb_mod) {
                                ctx.forbid(&sb_mod, reason);
                            } else if ctx.accepted.contains(&t_mod) {
                                ctx.forbid(&t_mod, reason);
                            }
                        }
                    }
                }
                SceneNode::Membrane(m) => {
                    for d in &m.docks {
                        ctx.protect_node(
                            &d.icon_id,
                            format!(
                                "Retained docked icon \"{}\" because surviving membrane \"{}\" references it",
                                d.icon_id, m.id
                            ),
                        );
                        if let Some(target) = eff_nodes.get(&d.icon_id) {
                            if !matches!(
                                target,
                                SceneNode::Icon(_)
                                    | SceneNode::Group(_)
                                    | SceneNode::Shape(_)
                                    | SceneNode::VectorPath(_)
                            ) {
                                let reason = format!(
                                    "Excluded incompatible docked node variant \"{}\" on membrane \"{}\"",
                                    d.icon_id, m.id
                                );
                                let m_add = add_node_hunk_id(m.id.as_str());
                                let m_mod = modify_node_hunk_id(m.id.as_str());
                                let t_mod = modify_node_hunk_id(d.icon_id.as_str());
                                if ctx.accepted.contains(&m_add) {
                                    ctx.forbid(&m_add, reason);
                                } else if ctx.accepted.contains(&m_mod) {
                                    ctx.forbid(&m_mod, reason);
                                } else if ctx.accepted.contains(&t_mod) {
                                    ctx.forbid(&t_mod, reason);
                                }
                            }
                        }
                    }
                }
                SceneNode::LinkedPanel(lp) => {
                    if let Some(zs) = &lp.zoom_source {
                        ctx.protect_node(
                            &zs.panel_id,
                            format!(
                                "Retained source panel \"{}\" because surviving zoom inset \"{}\" references it",
                                zs.panel_id, lp.id
                            ),
                        );
                    }
                    if !provenance_compatible(n, eff_prov.get(&lp.id).copied()) {
                        let reason = format!(
                            "Excluded provenance/node mismatch on linked_panel \"{}\"",
                            lp.id
                        );
                        let p_mod = modify_provenance_hunk_id(lp.id.as_str());
                        let n_mod = modify_node_hunk_id(lp.id.as_str());
                        if ctx.accepted.contains(&p_mod) {
                            ctx.forbid(&p_mod, reason);
                        } else if ctx.accepted.contains(&n_mod) {
                            ctx.forbid(&n_mod, reason);
                        }
                    }
                }
                SceneNode::Microplate(mp) => {
                    if !provenance_compatible(n, eff_prov.get(&mp.id).copied()) {
                        let reason = format!(
                            "Excluded provenance/node mismatch on microplate \"{}\"",
                            mp.id
                        );
                        let p_mod = modify_provenance_hunk_id(mp.id.as_str());
                        let n_mod = modify_node_hunk_id(mp.id.as_str());
                        if ctx.accepted.contains(&p_mod) {
                            ctx.forbid(&p_mod, reason);
                        } else if ctx.accepted.contains(&n_mod) {
                            ctx.forbid(&n_mod, reason);
                        }
                    }
                }
                SceneNode::Text(t) => {
                    if let Some(pid) = &t.path_id {
                        ctx.protect_node(
                            pid,
                            format!(
                                "Retained path \"{pid}\" because surviving text-on-path \"{}\" references it",
                                t.id
                            ),
                        );
                    }
                }
                SceneNode::Group(g) => {
                    // Nested lettered panel exclusivity safety net
                    if g.panel.is_some() {
                        for anc in effective_ancestors_of(
                            &g.id,
                            &base_tree,
                            &prop_tree,
                            &eff_nodes,
                            &ctx.accepted,
                        ) {
                            if matches!(
                                eff_nodes.get(&anc),
                                Some(SceneNode::Group(ag)) if ag.panel.is_some()
                            ) {
                                let reason = format!(
                                    "Excluded nested panel conflict between group \"{}\" and ancestor \"{anc}\"",
                                    g.id
                                );
                                let g_add = add_node_hunk_id(g.id.as_str());
                                let g_mod = modify_node_hunk_id(g.id.as_str());
                                let a_add = add_node_hunk_id(anc.as_str());
                                let a_mod = modify_node_hunk_id(anc.as_str());
                                if ctx.accepted.contains(&g_add) {
                                    ctx.forbid(&g_add, reason);
                                } else if ctx.accepted.contains(&g_mod) {
                                    ctx.forbid(&g_mod, reason);
                                } else if ctx.accepted.contains(&a_add) {
                                    ctx.forbid(&a_add, reason);
                                } else if ctx.accepted.contains(&a_mod) {
                                    ctx.forbid(&a_mod, reason);
                                }
                                break;
                            }
                        }
                    }
                    if let Some(cid) = &g.clip_child_id {
                        ctx.protect_node(
                            cid,
                            format!(
                                "Retained clip mask child \"{cid}\" because surviving group \"{}\" clips to it",
                                g.id
                            ),
                        );
                        // Reparent-out protection: keep clip mask child inside its clipping group.
                        if eff_nodes.contains_key(cid)
                            && effective_scope_of(
                                cid,
                                &base_tree,
                                &prop_tree,
                                &eff_nodes,
                                &ctx.accepted,
                            )
                            .as_ref()
                                != Some(&g.id)
                        {
                            let cid_mod = modify_node_hunk_id(cid.as_str());
                            let g_add = add_node_hunk_id(g.id.as_str());
                            let g_mod = modify_node_hunk_id(g.id.as_str());
                            if ctx.accepted.contains(&cid_mod) {
                                ctx.forbid(
                                    &cid_mod,
                                    format!(
                                        "Retained clip mask child \"{cid}\" inside group \"{}\" because surviving group clips to it",
                                        g.id
                                    ),
                                );
                            } else if ctx.accepted.contains(&g_add) {
                                ctx.forbid(
                                    &g_add,
                                    format!(
                                        "Excluded group \"{}\" because clip mask child \"{cid}\" is not inside it",
                                        g.id
                                    ),
                                );
                            } else if ctx.accepted.contains(&g_mod) {
                                ctx.forbid(
                                    &g_mod,
                                    format!(
                                        "Excluded modification of group \"{}\" because clip mask child \"{cid}\" is not inside it",
                                        g.id
                                    ),
                                );
                            }
                        }
                    }
                    if let Some(sym_ref) = &g.symbol_ref {
                        ctx.protect_symbol(
                            sym_ref,
                            format!(
                                "Retained symbol \"{sym_ref}\" because surviving group \"{}\" references it",
                                g.id
                            ),
                        );
                    }
                    if let Some(RepeatSpec::Path { path_id, .. }) = &g.repeat {
                        ctx.protect_node(
                            path_id,
                            format!(
                                "Retained path \"{path_id}\" because surviving repeat group \"{}\" references it",
                                g.id
                            ),
                        );
                    }
                }
                _ => {}
            }

            // Safety net for same-scope invariants across Connector / ScaleBar / Membrane edges
            for (target_id, role) in same_scope_targets(n) {
                if eff_nodes.contains_key(target_id) {
                    let owner_scope = effective_scope_of(
                        n.id(),
                        &base_tree,
                        &prop_tree,
                        &eff_nodes,
                        &ctx.accepted,
                    );
                    let target_scope = effective_scope_of(
                        target_id,
                        &base_tree,
                        &prop_tree,
                        &eff_nodes,
                        &ctx.accepted,
                    );
                    if owner_scope != target_scope {
                        let owner_add = add_node_hunk_id(n.id().as_str());
                        let owner_mod = modify_node_hunk_id(n.id().as_str());
                        let target_mod = modify_node_hunk_id(target_id.as_str());
                        let reason = format!(
                            "Excluded scope mismatch between \"{}\" and {role} \"{target_id}\" (must remain in same group scope)",
                            n.id()
                        );
                        if ctx.accepted.contains(&owner_add) {
                            ctx.forbid(&owner_add, reason);
                        } else if ctx.accepted.contains(&owner_mod) {
                            ctx.forbid(&owner_mod, reason);
                        } else if ctx.accepted.contains(&target_mod) {
                            ctx.forbid(&target_mod, reason);
                        }
                    }
                }
            }

            let mut credits: BTreeSet<&Id> = n.credit_ids().iter().collect();
            if let SceneNode::Icon(ic) = n {
                credits.insert(&ic.icon_id);
            }
            for cid in credits {
                ctx.protect_credit(
                    cid,
                    format!(
                        "Retained attribution credit \"{cid}\" because surviving node \"{}\" references it",
                        n.id()
                    ),
                );
            }
        }

        for sym in eff_symbols.values() {
            for sn in sym.nodes.values() {
                if let SceneNode::Group(g) = sn {
                    if let Some(sym_ref) = &g.symbol_ref {
                        ctx.protect_symbol(
                            sym_ref,
                            format!(
                                "Retained symbol \"{sym_ref}\" because surviving symbol \"{}\" references it",
                                sym.id
                            ),
                        );
                    }
                    if let Some(RepeatSpec::Path { path_id, .. }) = &g.repeat {
                        if !sym.nodes.contains_key(path_id) {
                            ctx.protect_node(
                                path_id,
                                format!(
                                    "Retained path \"{path_id}\" because surviving symbol \"{}\" references it",
                                    sym.id
                                ),
                            );
                        }
                    }
                }
                if let SceneNode::Text(t) = sn {
                    if let Some(pid) = &t.path_id {
                        if !sym.nodes.contains_key(pid) {
                            ctx.protect_node(
                                pid,
                                format!(
                                    "Retained path \"{pid}\" because surviving symbol \"{}\" references it",
                                    sym.id
                                ),
                            );
                        }
                    }
                }
                let mut credits: BTreeSet<&Id> = sn.credit_ids().iter().collect();
                if let SceneNode::Icon(ic) = sn {
                    credits.insert(&ic.icon_id);
                }
                for cid in credits {
                    ctx.protect_credit(
                        cid,
                        format!(
                            "Retained attribution credit \"{cid}\" because surviving symbol \"{}\" references it",
                            sym.id
                        ),
                    );
                }
            }
        }

        if !ctx.restarted {
            final_accepted = ctx.accepted;
            final_auto_included = ctx.auto_included;
            final_include_reasons = ctx.include_reasons;
            break;
        }
    }

    let sort_by_order = |ids: Vec<String>| -> Vec<String> {
        let mut v = ids;
        v.sort_by_key(|id| hunk_order.get(id.as_str()).copied().unwrap_or(usize::MAX));
        v
    };

    let auto_excluded_ids = sort_by_order(
        initial_accepted
            .iter()
            .filter(|id| !final_accepted.contains(*id))
            .cloned()
            .collect(),
    );
    let auto_included_ids = sort_by_order(final_auto_included.into_iter().collect());
    let resolved_ids = sort_by_order(final_accepted.into_iter().collect());

    let mut reasons = BTreeMap::new();
    for id in &auto_included_ids {
        if let Some(r) = final_include_reasons.get(id) {
            reasons.insert(id.clone(), r.clone());
        }
    }
    for id in &auto_excluded_ids {
        if let Some(r) = exclude_reasons.get(id) {
            reasons.insert(id.clone(), r.clone());
        }
    }

    HunkResolutionResult {
        resolved_ids,
        auto_included_ids,
        auto_excluded_ids,
        reasons,
    }
}

fn merge_ordered_ids(
    primary: &[Id],
    secondary: &[Id],
    allowed: &BTreeSet<Id>,
) -> Vec<Id> {
    let mut out = Vec::new();
    let mut placed = BTreeSet::new();
    for id in primary.iter().chain(secondary.iter()) {
        if allowed.contains(id) && placed.insert(id.clone()) {
            out.push(id.clone());
        }
    }
    for id in allowed {
        if placed.insert(id.clone()) {
            out.push(id.clone());
        }
    }
    out
}

/// Apply a dependency-closed selection of hunks from `proposed_doc` onto `base_doc` and validate
/// the resulting document against the full schema contract.
pub fn apply_selected_hunks<'a, I1, I2>(
    base_doc: &FigSmithDocV1,
    proposed_doc: &FigSmithDocV1,
    accepted_hunk_ids: I1,
    rejected_hunk_ids: I2,
) -> Result<ApplyHunksResult, Failure>
where
    I1: IntoIterator<Item = &'a str>,
    I2: IntoIterator<Item = &'a str>,
{
    let report = diff_documents(base_doc, proposed_doc);
    let resolution = resolve_hunk_selection(&report, accepted_hunk_ids, rejected_hunk_ids);
    let resolved_set: BTreeSet<&str> = resolution.resolved_ids.iter().map(String::as_str).collect();

    if resolved_set.is_empty() {
        let doc = base_doc.clone();
        validate(&doc)?;
        return Ok(ApplyHunksResult {
            doc,
            applied_count: 0,
            resolution,
        });
    }

    let base_tree = SceneTree::build(base_doc).unwrap_or_default();
    let prop_tree = SceneTree::build(proposed_doc).unwrap_or_default();

    // 1. Surviving nodes
    let mut surviving_nodes: BTreeMap<Id, SceneNode> = BTreeMap::new();
    for (id, bn) in &base_doc.nodes {
        if resolved_set.contains(remove_node_hunk_id(id.as_str()).as_str()) {
            continue;
        }
        if resolved_set.contains(modify_node_hunk_id(id.as_str()).as_str()) {
            if let Some(pn) = proposed_doc.nodes.get(id) {
                surviving_nodes.insert(id.clone(), pn.clone());
                continue;
            }
        }
        surviving_nodes.insert(id.clone(), bn.clone());
    }
    for (id, pn) in &proposed_doc.nodes {
        if !base_doc.nodes.contains_key(id)
            && resolved_set.contains(add_node_hunk_id(id.as_str()).as_str())
        {
            surviving_nodes.insert(id.clone(), pn.clone());
        }
    }

    // 2. Surviving symbols
    let mut next_symbols: BTreeMap<Id, SymbolDef> = BTreeMap::new();
    if let Some(base_syms) = &base_doc.symbols {
        for (sid, bs) in base_syms {
            let hid = modify_symbol_hunk_id(sid.as_str());
            if resolved_set.contains(hid.as_str()) {
                if let Some(ps) = proposed_doc.symbol(sid) {
                    next_symbols.insert(sid.clone(), ps.clone());
                }
            } else {
                next_symbols.insert(sid.clone(), bs.clone());
            }
        }
    }
    if let Some(prop_syms) = &proposed_doc.symbols {
        for (sid, ps) in prop_syms {
            if base_doc.symbol(sid).is_none()
                && resolved_set.contains(modify_symbol_hunk_id(sid.as_str()).as_str())
            {
                next_symbols.insert(sid.clone(), ps.clone());
            }
        }
    }
    let target_symbols = (!next_symbols.is_empty()).then_some(next_symbols);

    // 3. Assign each surviving node to a unique valid parent group or layer root
    let default_layer_id = base_doc.layers[0].id.clone();
    let mut desired_parent: BTreeMap<Id, Option<Id>> = BTreeMap::new();
    let mut desired_layer: BTreeMap<Id, Id> = BTreeMap::new();

    let find_ancestor = |start: Option<Id>, tree: &SceneTree| -> Option<Id> {
        let mut cur = start;
        let mut seen = BTreeSet::new();
        while let Some(c) = cur {
            if !seen.insert(c.clone()) {
                break;
            }
            if matches!(surviving_nodes.get(&c), Some(SceneNode::Group(_))) {
                return Some(c);
            }
            cur = parent_group_of(tree, &c);
        }
        None
    };

    for id in surviving_nodes.keys() {
        let use_prop = resolved_set.contains(add_node_hunk_id(id.as_str()).as_str())
            || resolved_set.contains(modify_node_hunk_id(id.as_str()).as_str());
        let tree = if use_prop { &prop_tree } else { &base_tree };
        let parent = find_ancestor(parent_group_of(tree, id), tree);
        let lid = tree
            .layer_of
            .get(id)
            .or_else(|| base_tree.layer_of.get(id))
            .or_else(|| prop_tree.layer_of.get(id))
            .cloned()
            .unwrap_or_else(|| default_layer_id.clone());
        desired_parent.insert(id.clone(), parent);
        desired_layer.insert(id.clone(), lid);
    }

    // Break accidental parent cycles
    let node_ids_list: Vec<Id> = surviving_nodes.keys().cloned().collect();
    for id in &node_ids_list {
        let mut visited = BTreeSet::new();
        visited.insert(id.clone());
        let mut cur = desired_parent.get(id).cloned().flatten();
        while let Some(p) = cur {
            if !visited.insert(p.clone()) {
                desired_parent.insert(id.clone(), None);
                break;
            }
            cur = desired_parent.get(&p).cloned().flatten();
        }
    }

    let mut children_by_group: BTreeMap<Id, BTreeSet<Id>> = BTreeMap::new();
    for (id, n) in &surviving_nodes {
        if matches!(n, SceneNode::Group(_)) {
            children_by_group.insert(id.clone(), BTreeSet::new());
        }
    }
    let mut roots_by_layer: BTreeMap<Id, BTreeSet<Id>> = BTreeMap::new();
    for (id, parent) in &desired_parent {
        if let Some(p) = parent {
            if let Some(bucket) = children_by_group.get_mut(p) {
                bucket.insert(id.clone());
                continue;
            }
        }
        let lid = desired_layer
            .get(id)
            .cloned()
            .unwrap_or_else(|| default_layer_id.clone());
        roots_by_layer.entry(lid).or_default().insert(id.clone());
    }

    // Rebuild group children and prune soft refs defensively
    let surviving_types: BTreeMap<Id, &'static str> = surviving_nodes
        .iter()
        .map(|(k, v)| (k.clone(), v.type_name()))
        .collect();
    for (id, n) in &mut surviving_nodes {
        match n {
            SceneNode::Group(g) => {
                let allowed = children_by_group.get(id).cloned().unwrap_or_default();
                let base_children = match base_doc.nodes.get(id) {
                    Some(SceneNode::Group(bg)) => bg.children.as_slice(),
                    _ => &[],
                };
                let prop_children = match proposed_doc.nodes.get(id) {
                    Some(SceneNode::Group(pg)) => pg.children.as_slice(),
                    _ => &[],
                };
                let prefer_prop = resolved_set.contains(add_node_hunk_id(id.as_str()).as_str())
                    || resolved_set.contains(modify_node_hunk_id(id.as_str()).as_str());
                g.children = if prefer_prop {
                    merge_ordered_ids(prop_children, base_children, &allowed)
                } else {
                    merge_ordered_ids(base_children, prop_children, &allowed)
                };
                if let Some(cid) = &g.clip_child_id {
                    let valid = g.children.contains(cid)
                        && matches!(
                            surviving_types.get(cid).copied(),
                            Some("shape" | "vector_path")
                        );
                    if !valid {
                        g.clip_child_id = None;
                    }
                }
                if let Some(sym_ref) = &g.symbol_ref {
                    if !target_symbols
                        .as_ref()
                        .is_some_and(|m| m.contains_key(sym_ref))
                    {
                        g.symbol_ref = None;
                    }
                }
                if let Some(RepeatSpec::Path { path_id, .. }) = &g.repeat {
                    if !matches!(
                        surviving_types.get(path_id).copied(),
                        Some("shape" | "vector_path")
                    ) {
                        g.repeat = None;
                    }
                }
            }
            SceneNode::Text(t) => {
                if let Some(pid) = &t.path_id {
                    if !matches!(
                        surviving_types.get(pid).copied(),
                        Some("shape" | "vector_path")
                    ) {
                        t.path_id = None;
                        t.path_offset = None;
                    }
                }
            }
            SceneNode::LinkedPanel(lp) => {
                if let Some(zs) = &lp.zoom_source {
                    if surviving_types.get(&zs.panel_id).copied() != Some("linked_panel") {
                        lp.zoom_source = None;
                    }
                }
            }
            _ => {}
        }
    }

    // Rebuild layers
    let apply_layers = resolved_set.contains(MODIFY_LAYERS_HUNK_ID);
    let base_layer_map: BTreeMap<&Id, &Layer> =
        base_doc.layers.iter().map(|l| (&l.id, l)).collect();
    let prop_layer_map: BTreeMap<&Id, &Layer> =
        proposed_doc.layers.iter().map(|l| (&l.id, l)).collect();
    let mut layer_meta: BTreeMap<Id, &Layer> = BTreeMap::new();
    let mut layer_order: Vec<Id> = Vec::new();
    if apply_layers {
        for l in &proposed_doc.layers {
            layer_meta.insert(l.id.clone(), l);
            layer_order.push(l.id.clone());
        }
        // Reassign any surviving root nodes whose base layer was deleted in `proposed_doc`
        // onto the primary surviving proposed layer so no surviving root is orphaned.
        let fallback_lid = proposed_doc.layers[0].id.clone();
        let orphan_layer_ids: Vec<Id> = roots_by_layer
            .keys()
            .filter(|lid| !layer_meta.contains_key(*lid))
            .cloned()
            .collect();
        for old_lid in orphan_layer_ids {
            if let Some(roots) = roots_by_layer.remove(&old_lid) {
                roots_by_layer
                    .entry(fallback_lid.clone())
                    .or_default()
                    .extend(roots);
            }
        }
    } else {
        for l in &base_doc.layers {
            layer_meta.insert(l.id.clone(), l);
            layer_order.push(l.id.clone());
        }
        for l in &proposed_doc.layers {
            if !layer_meta.contains_key(&l.id)
                && roots_by_layer.get(&l.id).is_some_and(|s| !s.is_empty())
            {
                layer_meta.insert(l.id.clone(), l);
                layer_order.push(l.id.clone());
            }
        }
    }
    let target_layers: Vec<Layer> = layer_order
        .into_iter()
        .map(|lid| {
            let meta = layer_meta[&lid];
            let allowed = roots_by_layer.get(&lid).cloned().unwrap_or_default();
            let base_roots = base_layer_map
                .get(&lid)
                .map(|l| l.roots.as_slice())
                .unwrap_or(&[]);
            let prop_roots = prop_layer_map
                .get(&lid)
                .map(|l| l.roots.as_slice())
                .unwrap_or(&[]);
            let roots = if apply_layers {
                merge_ordered_ids(prop_roots, base_roots, &allowed)
            } else {
                merge_ordered_ids(base_roots, prop_roots, &allowed)
            };
            Layer {
                id: meta.id.clone(),
                name: meta.name.clone(),
                visible: meta.visible,
                locked: meta.locked,
                roots,
            }
        })
        .collect();

    // 4. Surviving attribution ledger (only credits referenced by surviving nodes/symbols)
    let mut referenced_credits: BTreeSet<Id> = BTreeSet::new();
    for n in surviving_nodes.values() {
        for cid in n.credit_ids() {
            referenced_credits.insert(cid.clone());
        }
    }
    if let Some(syms) = &target_symbols {
        for s in syms.values() {
            for n in s.nodes.values() {
                for cid in n.credit_ids() {
                    referenced_credits.insert(cid.clone());
                }
            }
        }
    }
    let mut target_attribution = BTreeMap::new();
    for cid in referenced_credits {
        let hid = modify_credit_hunk_id(cid.as_str());
        let credit = if resolved_set.contains(hid.as_str()) {
            proposed_doc
                .attribution
                .get(&cid)
                .or_else(|| base_doc.attribution.get(&cid))
        } else {
            base_doc
                .attribution
                .get(&cid)
                .or_else(|| proposed_doc.attribution.get(&cid))
        };
        if let Some(c) = credit {
            target_attribution.insert(cid, c.clone());
        }
    }

    // 5. Surviving provenance ledger (top-level nodes AND nodes inside surviving symbols)
    let mut target_provenance = BTreeMap::new();
    let resolve_source = |sid: &Id, owner_prefer_prop: bool| -> Option<&Source> {
        let prov_hid = modify_provenance_hunk_id(sid.as_str());
        let prefer_prop = if report.hunk_by_id.contains_key(&prov_hid) {
            resolved_set.contains(prov_hid.as_str())
        } else {
            owner_prefer_prop
        };
        if prefer_prop {
            proposed_doc
                .provenance
                .get(sid)
                .or_else(|| base_doc.provenance.get(sid))
        } else {
            base_doc
                .provenance
                .get(sid)
                .or_else(|| proposed_doc.provenance.get(sid))
        }
    };
    for (nid, n) in &surviving_nodes {
        let src_id = match n {
            SceneNode::LinkedPanel(lp) => Some(&lp.source_id),
            SceneNode::Microplate(mp) => mp.source_id.as_ref(),
            _ => None,
        };
        if let Some(sid) = src_id {
            let owner_prefer_prop = resolved_set.contains(add_node_hunk_id(nid.as_str()).as_str())
                || resolved_set.contains(modify_node_hunk_id(nid.as_str()).as_str());
            if let Some(s) = resolve_source(sid, owner_prefer_prop) {
                target_provenance.insert(sid.clone(), s.clone());
            }
        }
    }
    if let Some(syms) = &target_symbols {
        for (sym_id, sym) in syms {
            let owner_prefer_prop =
                resolved_set.contains(modify_symbol_hunk_id(sym_id.as_str()).as_str());
            for n in sym.nodes.values() {
                let src_id = match n {
                    SceneNode::LinkedPanel(lp) => Some(&lp.source_id),
                    SceneNode::Microplate(mp) => mp.source_id.as_ref(),
                    _ => None,
                };
                if let Some(sid) = src_id {
                    if let Some(s) = resolve_source(sid, owner_prefer_prop) {
                        target_provenance.insert(sid.clone(), s.clone());
                    }
                }
            }
        }
    }

    let mut doc = base_doc.clone();
    doc.nodes = surviving_nodes;
    doc.layers = target_layers;
    doc.symbols = target_symbols;
    doc.attribution = target_attribution;
    doc.provenance = target_provenance;

    if resolved_set.contains(MODIFY_ARTBOARD_HUNK_ID) {
        doc.journal_preset = proposed_doc.journal_preset;
        doc.artboard = proposed_doc.artboard.clone();
        doc.artboards = proposed_doc.artboards.clone();
    }
    if resolved_set.contains(MODIFY_PALETTE_HUNK_ID) {
        doc.theme = proposed_doc.theme.clone();
    }
    if resolved_set.contains(MODIFY_MOTION_HUNK_ID) {
        doc.motion = proposed_doc.motion.clone();
    }
    if resolved_set.contains(MODIFY_MOTION_HOOKS_HUNK_ID) {
        doc.motion_hooks = proposed_doc.motion_hooks.clone();
    }
    if resolved_set.contains(MODIFY_METADATA_HUNK_ID) {
        doc.title = proposed_doc.title.clone();
        doc.caption_panel_refs = proposed_doc.caption_panel_refs.clone();
    }
    // Prune deleted/unaccepted node references from motion beats, tracks, and hooks before validation.
    doc.motion = sanitize_motion(doc.motion, &doc.nodes);
    if let Some(hooks) = &mut doc.motion_hooks {
        hooks.retain(|nid, _| doc.nodes.contains_key(nid));
        if hooks.is_empty() {
            doc.motion_hooks = None;
        }
    }

    validate(&doc)?;

    Ok(ApplyHunksResult {
        doc,
        applied_count: resolution.resolved_ids.len(),
        resolution,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::schema::{
        id, ConnectorKind, ConnectorNode, Credit, Endpoint, GroupNode, HashHex, IconNode,
        IconStyle, License, NormalizationTier, Paint, PaletteId, Route, ShapeKind, ShapeNode,
    };

    fn dummy_hash() -> HashHex {
        HashHex::new("0".repeat(64)).unwrap()
    }

    fn dummy_credit(cid: &str) -> Credit {
        Credit {
            id: id(cid),
            title: format!("Icon {cid}"),
            source: "FigSmith".into(),
            source_url: "https://example.org".into(),
            author: "Tester".into(),
            spdx: License::Cc0,
            zero_attribution_eligible: true,
            normalization_tier: NormalizationTier::HarmonizeFull,
            sha256_raw: dummy_hash(),
            sha256_norm: dummy_hash(),
            sha256_verbatim: dummy_hash(),
            modifications_history: Vec::new(),
            tags: Vec::new(),
            view_box: [128.0, 128.0],
            ports: Vec::new(),
            notice: String::new(),
        }
    }

    fn rect_node(nid: &str, x: f64, y: f64) -> SceneNode {
        SceneNode::Shape(ShapeNode {
            id: id(nid),
            name: nid.to_owned(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: Vec::new(),
            origin_mm: [x, y],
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
            editorial_shader: None,
            kind: ShapeKind::Rect,
            width_mm: 20.0,
            height_mm: 12.0,
            radius_mm: 0.0,
            fill: Some(Paint::new("slot1").unwrap()),
            stroke: Some(Paint::new("stroke").unwrap()),
            stroke_pt: 0.75,
            stroke_dash: None,
            corner_radius_mm: None,
            dash: None,
            sides: None,
            inner_radius_ratio: None,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
        })
    }

    fn connector_node(nid: &str, from: &str, to: &str) -> SceneNode {
        SceneNode::Connector(ConnectorNode {
            id: id(nid),
            name: nid.to_owned(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: Vec::new(),
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
            from: Endpoint {
                node_id: id(from),
                port: id("east"),
            },
            to: Endpoint {
                node_id: id(to),
                port: id("west"),
            },
            kind: ConnectorKind::Activation,
            route: Route::AutoOrthogonal,
            stroke: Paint::new("stroke").unwrap(),
            stroke_pt: 0.75,
            bend_mm: None,
            badge: None,
        })
    }

    fn group_node(nid: &str, children: Vec<Id>) -> SceneNode {
        SceneNode::Group(GroupNode {
            id: id(nid),
            name: nid.to_owned(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: Vec::new(),
            origin_mm: [0.0, 0.0],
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
            editorial_shader: None,
            children,
            panel: None,
            clip_child_id: None,
            symbol_ref: None,
            repeat: None,
            boolean_op: None,
        })
    }

    #[test]
    fn identical_documents_produce_zero_hunks() {
        let mut doc = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        doc.nodes.insert(id("a"), rect_node("a", 10.0, 10.0));
        doc.layers[0].roots.push(id("a"));
        let report = diff_documents(&doc, &doc);
        assert_eq!(report.summary.total_hunks, 0);
        assert!(report.hunks.is_empty());
    }

    #[test]
    fn connector_dependency_closure_includes_new_endpoints_and_blocks_on_reject() {
        let base = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        let mut prop = base.clone();
        prop.nodes.insert(id("a"), rect_node("a", 10.0, 10.0));
        prop.nodes.insert(id("b"), rect_node("b", 50.0, 10.0));
        prop.nodes.insert(id("c1"), connector_node("c1", "a", "b"));
        prop.layers[0].roots = vec![id("a"), id("b"), id("c1")];

        let report = diff_documents(&base, &prop);
        assert_eq!(report.summary.added_nodes, 3);

        // Accepting only connector auto-includes both endpoints
        let res = resolve_hunk_selection(&report, ["add-node:c1"], []);
        assert!(res.resolved_ids.contains(&"add-node:c1".to_owned()));
        assert!(res.auto_included_ids.contains(&"add-node:a".to_owned()));
        assert!(res.auto_included_ids.contains(&"add-node:b".to_owned()));

        // Applying subset validates cleanly
        let applied = apply_selected_hunks(&base, &prop, ["add-node:c1"], []).unwrap();
        assert_eq!(applied.doc.nodes.len(), 3);

        // Rejecting endpoint `b` auto-excludes connector `c1` and avoids orphaned `a`
        let res_rej = resolve_hunk_selection(&report, ["add-node:c1"], ["add-node:b"]);
        assert!(res_rej.resolved_ids.is_empty());
        assert!(res_rej.auto_excluded_ids.contains(&"add-node:c1".to_owned()));
    }

    #[test]
    fn surviving_connector_forbids_removing_endpoint() {
        let mut base = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        base.nodes.insert(id("a"), rect_node("a", 10.0, 10.0));
        base.nodes.insert(id("b"), rect_node("b", 50.0, 10.0));
        base.nodes.insert(id("c1"), connector_node("c1", "a", "b"));
        base.layers[0].roots = vec![id("a"), id("b"), id("c1")];

        let prop = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        let report = diff_documents(&base, &prop);

        // Trying to remove `a` while keeping `c1` must forbid `remove-node:a`
        let res = resolve_hunk_selection(&report, ["remove-node:a"], []);
        assert!(res.resolved_ids.is_empty());
        assert!(res.auto_excluded_ids.contains(&"remove-node:a".to_owned()));

        // Removing both `c1` and `a` succeeds and validates cleanly
        let applied =
            apply_selected_hunks(&base, &prop, ["remove-node:c1", "remove-node:a"], []).unwrap();
        assert!(applied.doc.nodes.contains_key(&id("b")));
        assert!(!applied.doc.nodes.contains_key(&id("a")));
    }

    #[test]
    fn group_removal_pulls_children_and_credit_closure_protects_icon() {
        let mut base = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        base.nodes.insert(id("r1"), rect_node("r1", 5.0, 5.0));
        base.nodes
            .insert(id("g1"), group_node("g1", vec![id("r1")]));
        base.layers[0].roots = vec![id("g1")];

        let mut prop = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        prop.attribution.insert(id("ic1"), dummy_credit("ic1"));
        prop.nodes.insert(
            id("icon1"),
            SceneNode::Icon(IconNode {
                id: id("icon1"),
                name: "Cell".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![id("ic1")],
                origin_mm: [20.0, 20.0],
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
                editorial_shader: None,
                icon_id: id("ic1"),
                width_mm: 15.0,
                style: IconStyle::Studio,
                overrides: BTreeMap::new(),
                tint_hex: None,
                tint_amount: None,
            }),
        );
        prop.layers[0].roots = vec![id("icon1")];
        prop.theme = PaletteId::OkabeIto.theme();

        let report = diff_documents(&base, &prop);
        // Accepting icon1 must auto-include credit ic1; removing g1 must pull remove-node:r1
        let res = resolve_hunk_selection(&report, ["add-node:icon1", "remove-node:g1"], []);
        assert!(res.auto_included_ids.contains(&"modify-credits:ic1".to_owned()));
        assert!(res.auto_included_ids.contains(&"remove-node:r1".to_owned()));

        let applied =
            apply_selected_hunks(&base, &prop, ["add-node:icon1", "remove-node:g1"], []).unwrap();
        assert!(applied.doc.nodes.contains_key(&id("icon1")));
        assert!(applied.doc.attribution.contains_key(&id("ic1")));
        assert!(!applied.doc.nodes.contains_key(&id("g1")));
        assert!(!applied.doc.nodes.contains_key(&id("r1")));
    }

    #[test]
    fn symbol_and_clip_mask_closure_validate_cleanly() {
        let base = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        let mut prop = base.clone();

        let mut sym_nodes = BTreeMap::new();
        sym_nodes.insert(id("sr1"), rect_node("sr1", 0.0, 0.0));
        let mut syms = BTreeMap::new();
        syms.insert(
            id("sym1"),
            SymbolDef {
                id: id("sym1"),
                name: "Unit".into(),
                width_mm: 20.0,
                height_mm: 12.0,
                nodes: sym_nodes,
                root_ids: vec![id("sr1")],
            },
        );
        prop.symbols = Some(syms);

        prop.nodes.insert(id("mask"), rect_node("mask", 0.0, 0.0));
        prop.nodes.insert(id("body"), rect_node("body", 5.0, 5.0));
        let mut grp = match group_node("gclip", vec![id("mask"), id("body")]) {
            SceneNode::Group(g) => g,
            _ => unreachable!(),
        };
        grp.clip_child_id = Some(id("mask"));
        grp.symbol_ref = Some(id("sym1"));
        prop.nodes.insert(id("gclip"), SceneNode::Group(grp));
        prop.layers[0].roots = vec![id("gclip")];

        let report = diff_documents(&base, &prop);
        let res = resolve_hunk_selection(&report, ["add-node:gclip"], []);
        assert!(res.auto_included_ids.contains(&"add-node:mask".to_owned()));
        assert!(res.auto_included_ids.contains(&"modify-symbol:sym1".to_owned()));

        let applied = apply_selected_hunks(&base, &prop, ["add-node:gclip"], []).unwrap();
        assert!(applied.doc.nodes.contains_key(&id("gclip")));
        assert!(applied.doc.nodes.contains_key(&id("mask")));
        assert!(applied.doc.symbol(&id("sym1")).is_some());
    }

    #[test]
    fn sanitize_motion_prunes_deleted_and_unaccepted_nodes_before_validate() {
        use crate::motion::{
            MotionBackdrop, MotionBeat, MotionEasing, MotionPreset, MotionSpotlight, NodeTrack,
        };

        let mut base = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        base.nodes.insert(id("a"), rect_node("a", 10.0, 10.0));
        base.nodes.insert(id("b"), rect_node("b", 40.0, 10.0));
        base.layers[0].roots = vec![id("a"), id("b")];
        base.motion = Some(Motion {
            version: 1,
            preset: MotionPreset::Tweet16x9,
            duration_s: 10.0,
            seamless_loop: false,
            backdrop: MotionBackdrop::Paper,
            citation: None,
            beats: vec![MotionBeat {
                id: id("b1"),
                title: "Step 1".into(),
                caption: "Show nodes".into(),
                start_s: 0.0,
                end_s: 5.0,
                camera: None,
                spotlight: Some(MotionSpotlight {
                    node_ids: vec![id("a"), id("b")],
                    dim_opacity: 0.3,
                }),
            }],
            tracks: vec![
                NodeTrack {
                    node_id: id("a"),
                    actions: vec![MotionAction::Reveal {
                        start_s: 0.0,
                        duration_s: 1.0,
                        easing: MotionEasing::EaseOut,
                    }],
                },
                NodeTrack {
                    node_id: id("b"),
                    actions: vec![MotionAction::FadeIn {
                        start_s: 1.0,
                        duration_s: 1.0,
                        easing: MotionEasing::EaseOut,
                        stagger_s: None,
                    }],
                },
            ],
        });

        let mut prop = base.clone();
        prop.nodes.remove(&id("b"));
        prop.layers[0].roots = vec![id("a")];
        // Also test accepting modify-motion while rejecting a newly added node `c` referenced in motion
        prop.nodes.insert(id("c"), rect_node("c", 60.0, 10.0));
        prop.layers[0].roots.push(id("c"));
        prop.motion.as_mut().unwrap().tracks.push(NodeTrack {
            node_id: id("c"),
            actions: vec![MotionAction::Reveal {
                start_s: 2.0,
                duration_s: 1.0,
                easing: MotionEasing::Linear,
            }],
        });

        // Case 1: Remove `b` without accepting `modify-motion` -> base motion pruned cleanly.
        let applied1 = apply_selected_hunks(&base, &prop, ["remove-node:b"], []).unwrap();
        let m1 = applied1.doc.motion.as_ref().unwrap();
        assert_eq!(m1.tracks.len(), 1);
        assert_eq!(m1.tracks[0].node_id, id("a"));
        assert_eq!(
            m1.beats[0].spotlight.as_ref().unwrap().node_ids,
            vec![id("a")]
        );

        // Case 2: Accept `modify-motion` while rejecting `add-node:c` -> track for `c` pruned cleanly.
        let applied2 = apply_selected_hunks(
            &base,
            &prop,
            [MODIFY_MOTION_HUNK_ID, "remove-node:b"],
            ["add-node:c"],
        )
        .unwrap();
        let m2 = applied2.doc.motion.as_ref().unwrap();
        assert!(m2.tracks.iter().all(|t| t.node_id != id("c")));
        assert!(m2.tracks.iter().all(|t| t.node_id != id("b")));
    }

    #[test]
    fn symbol_provenance_retained_for_linked_panel_inside_symbol() {
        use crate::schema::{
            App, Evidence, LinkedPanelNode, Media, Mime, Modality, RenderFormat, RenderSpec,
            Selector, SelectorKind, Source,
        };

        let base = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        let mut prop = base.clone();

        let src_id = id("lp_in_sym");
        prop.provenance.insert(
            src_id.clone(),
            Source {
                selector: Selector {
                    app: App::Local,
                    file: "plot.svg".into(),
                    kind: SelectorKind::Plot,
                    key: id("root"),
                    artifact_id: None,
                },
                render: RenderSpec {
                    preset: Preset::Nature1Col,
                    width_mm: 30.0,
                    height_mm: 20.0,
                    dpi: 300,
                    format: RenderFormat::Svg,
                },
                history: vec![Evidence {
                    source_sha256: dummy_hash(),
                    raw_input_sha256s: Vec::new(),
                    repro_script_sha256: None,
                    app_version: "0.3.2".into(),
                    modality: Modality::Plot,
                    audit: None,
                    media: Media {
                        mime: Mime::Svg,
                        sha256: dummy_hash(),
                        bytes: 1024,
                        native_px: None,
                        um_per_px: None,
                        embedded_bar_verified: false,
                    },
                }],
            },
        );
        let lp = SceneNode::LinkedPanel(LinkedPanelNode {
            id: id("lp_in_sym"),
            name: "Panel".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: Vec::new(),
            origin_mm: [0.0, 0.0],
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
            editorial_shader: None,
            source_id: src_id.clone(),
            width_mm: 30.0,
            height_mm: 20.0,
            crop_rect: None,
            clip_shape: None,
            clip_radius_mm: None,
            zoom_source: None,
        });
        let mut sym_nodes = BTreeMap::new();
        sym_nodes.insert(id("lp_in_sym"), lp);
        let mut syms = BTreeMap::new();
        syms.insert(
            id("sym_lp"),
            SymbolDef {
                id: id("sym_lp"),
                name: "PlotSym".into(),
                width_mm: 30.0,
                height_mm: 20.0,
                nodes: sym_nodes,
                root_ids: vec![id("lp_in_sym")],
            },
        );
        prop.symbols = Some(syms);

        let applied = apply_selected_hunks(&base, &prop, ["modify-symbol:sym_lp"], []).unwrap();
        assert!(applied.doc.symbol(&id("sym_lp")).is_some());
        assert!(applied.doc.provenance.contains_key(&src_id));
    }

    #[test]
    fn clip_child_survival_and_reparent_out_protection() {
        let mut base = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        base.nodes.insert(id("mask"), rect_node("mask", 0.0, 0.0));
        base.nodes.insert(id("body"), rect_node("body", 5.0, 5.0));
        let mut grp = match group_node("gclip", vec![id("mask"), id("body")]) {
            SceneNode::Group(g) => g,
            _ => unreachable!(),
        };
        grp.clip_child_id = Some(id("mask"));
        base.nodes.insert(id("gclip"), SceneNode::Group(grp));
        base.layers[0].roots = vec![id("gclip")];

        // Proposed doc clears clip_child_id and reparents `mask` to root.
        let mut prop_reparent = base.clone();
        if let Some(SceneNode::Group(g)) = prop_reparent.nodes.get_mut(&id("gclip")) {
            g.clip_child_id = None;
            g.children = vec![id("body")];
        }
        prop_reparent.layers[0].roots = vec![id("gclip"), id("mask")];

        // Accepting ONLY `modify-node:mask` (reparenting mask out while gclip still clips to mask)
        // must forbid `modify-node:mask` so mask stays protected inside `gclip`.
        let report_rep = diff_documents(&base, &prop_reparent);
        let res_rep = resolve_hunk_selection(&report_rep, ["modify-node:mask"], []);
        assert!(res_rep.auto_excluded_ids.contains(&"modify-node:mask".to_owned()));
        let applied_rep = apply_selected_hunks(&base, &prop_reparent, ["modify-node:mask"], []).unwrap();
        assert_eq!(
            match applied_rep.doc.nodes.get(&id("gclip")) {
                Some(SceneNode::Group(g)) => g.clip_child_id.as_ref(),
                _ => None,
            },
            Some(&id("mask"))
        );

        // Proposed doc deletes `mask` and clears `clip_child_id`: removing ONLY `mask` must be forbidden.
        let mut prop_del = base.clone();
        if let Some(SceneNode::Group(g)) = prop_del.nodes.get_mut(&id("gclip")) {
            g.clip_child_id = None;
            g.children = vec![id("body")];
        }
        prop_del.nodes.remove(&id("mask"));
        let report_del = diff_documents(&base, &prop_del);
        let res_del = resolve_hunk_selection(&report_del, ["remove-node:mask"], []);
        assert!(res_del.auto_excluded_ids.contains(&"remove-node:mask".to_owned()));
    }

    #[test]
    fn same_scope_reparenting_couples_connector_and_endpoints() {
        let mut base = FigSmithDocV1::new_empty(id("d1"), "Title", Preset::Nature1Col, 80.0);
        base.nodes.insert(id("a"), rect_node("a", 10.0, 10.0));
        base.nodes.insert(id("b"), rect_node("b", 50.0, 10.0));
        base.nodes.insert(id("c1"), connector_node("c1", "a", "b"));
        base.layers[0].roots = vec![id("a"), id("b"), id("c1")];

        // Proposed doc wraps a, b, and c1 inside a new group `g1`.
        let mut prop = base.clone();
        prop.nodes.insert(
            id("g1"),
            group_node("g1", vec![id("a"), id("b"), id("c1")]),
        );
        prop.layers[0].roots = vec![id("g1")];

        let report = diff_documents(&base, &prop);

        // Accepting ONLY `modify-node:a` must pull in `add-node:g1`, `modify-node:c1`, and `modify-node:b`.
        let res = resolve_hunk_selection(&report, ["modify-node:a"], []);
        assert!(res.resolved_ids.contains(&"modify-node:a".to_owned()));
        assert!(res.auto_included_ids.contains(&"add-node:g1".to_owned()));
        assert!(res.auto_included_ids.contains(&"modify-node:c1".to_owned()));
        assert!(res.auto_included_ids.contains(&"modify-node:b".to_owned()));

        let applied = apply_selected_hunks(&base, &prop, ["modify-node:a"], []).unwrap();
        let tree = SceneTree::build(&applied.doc).unwrap();
        assert!(tree.same_scope(&id("a"), &id("c1")));
        assert!(tree.same_scope(&id("b"), &id("c1")));

        // Rejecting `modify-node:b` while accepting `modify-node:a` must auto-exclude `modify-node:a`
        // so no invalid cross-scope connector is ever produced.
        let res_rej = resolve_hunk_selection(&report, ["modify-node:a"], ["modify-node:b"]);
        assert!(res_rej.resolved_ids.is_empty());
        assert!(res_rej.auto_excluded_ids.contains(&"modify-node:a".to_owned()));
    }
}
