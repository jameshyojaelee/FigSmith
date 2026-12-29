//! Deterministic transactional command dispatcher (§5 `Edit`, §7 mutation semantics) with
//! revision checks, full-document validation before commit, and an undo/redo stack.
//!
//! One successful mutation is one undo step. Runtime revision starts at 0 on open; each
//! changing commit (including undo and redo) increments it once; no-op writes leave it
//! unchanged; a stale base revision returns `REVISION_CONFLICT` with the current revision.

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::canon::{canonicalize_artboard_guide, canonicalize_path_anchor, round_dp};
use crate::error::{Failure, FailureCode};
use crate::schema::{
    validate, Artboard, ArtboardGuide, ArtboardSpec, FigSmithDocV1, Id, Layer, MotionHook,
    ParentRef, PathAnchor, Preset, RepeatSpec, SceneNode, SceneTree, Source, SymbolDef, Theme,
};
use crate::spatial::{HeuristicTextMetrics, SceneGeometry, TextMetrics};

/// §5 `Edit` union.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "camelCase", deny_unknown_fields)]
pub enum Edit {
    /// Stage a linked panel or bound microplate together with its source in one edit.
    Bind {
        node: SceneNode,
        source: Source,
    },
    Put {
        node: SceneNode,
    },
    Remove {
        #[serde(rename = "nodeId")]
        node_id: Id,
    },
    Layers {
        layers: Vec<Layer>,
    },
    Layout {
        preset: Preset,
        artboard: Artboard,
    },
    Theme {
        theme: Theme,
    },
    Title {
        title: String,
    },
    Caption {
        #[serde(deserialize_with = "crate::schema::nullable")]
        refs: Option<Vec<String>>,
    },
    Motion {
        #[serde(deserialize_with = "crate::schema::nullable")]
        motion: Option<crate::motion::Motion>,
    },
    Symbols {
        #[serde(default)]
        symbols: Option<BTreeMap<Id, SymbolDef>>,
    },
    Artboards {
        #[serde(default)]
        artboards: Option<Vec<ArtboardSpec>>,
    },
    MotionHooks {
        #[serde(default, rename = "motionHooks")]
        motion_hooks: Option<BTreeMap<Id, MotionHook>>,
    },
}

/// `Changed = {ids}`: affected node IDs incl. derived dependencies and deletions, sorted.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Changed {
    pub ids: Vec<Id>,
}

/// `align_distribute` actions (§7 #21).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum AlignAction {
    #[serde(rename = "left")]
    Left,
    #[serde(rename = "center-x")]
    CenterX,
    #[serde(rename = "right")]
    Right,
    #[serde(rename = "top")]
    Top,
    #[serde(rename = "center-y")]
    CenterY,
    #[serde(rename = "bottom")]
    Bottom,
    #[serde(rename = "distribute-h")]
    DistributeH,
    #[serde(rename = "distribute-v")]
    DistributeV,
}

/// One open document owned by the native/worker core.
#[derive(Debug, Clone)]
pub struct Session {
    doc: FigSmithDocV1,
    rev: u32,
    undo: Vec<FigSmithDocV1>,
    redo: Vec<FigSmithDocV1>,
    /// Maximum retained undo steps.
    pub history_limit: usize,
}

fn locked(n: &Id) -> Failure {
    Failure::new(FailureCode::Locked, format!("/nodes/{n}"))
}

impl Session {
    /// Open a validated document at revision 0.
    pub fn open(doc: FigSmithDocV1) -> Result<Session, Failure> {
        validate(&doc)?;
        Ok(Session {
            doc,
            rev: 0,
            undo: Vec::new(),
            redo: Vec::new(),
            history_limit: 512,
        })
    }

    pub fn document(&self) -> &FigSmithDocV1 {
        &self.doc
    }
    pub fn rev(&self) -> u32 {
        self.rev
    }
    pub fn can_undo(&self) -> bool {
        !self.undo.is_empty()
    }
    pub fn can_redo(&self) -> bool {
        !self.redo.is_empty()
    }

    fn check_rev(&self, base_rev: u32) -> Result<(), Failure> {
        if base_rev != self.rev {
            return Err(Failure::new(FailureCode::RevisionConflict, "").with_rev(self.rev));
        }
        Ok(())
    }

    /// Apply a batch of edits atomically against `base_rev`.
    pub fn apply(&mut self, base_rev: u32, edits: &[Edit]) -> Result<Changed, Failure> {
        self.check_rev(base_rev)?;
        let tree = SceneTree::build(&self.doc)?;
        let mut cand = self.doc.clone();
        for (i, e) in edits.iter().enumerate() {
            apply_edit(&self.doc, &tree, &mut cand, e).map_err(|mut f| {
                if f.pointer.is_empty() {
                    f.pointer = format!("/edits/{i}");
                }
                f
            })?;
        }
        prune_ledger(&mut cand);
        let cand_tree = validate(&cand)?;
        if cand == self.doc {
            return Ok(Changed::default());
        }
        let changed = diff_changed(&self.doc, &cand, &cand_tree);
        self.undo.push(std::mem::replace(&mut self.doc, cand));
        if self.undo.len() > self.history_limit {
            self.undo.remove(0);
        }
        self.redo.clear();
        self.rev += 1;
        Ok(changed)
    }

    /// Undo the last committed step (increments the revision).
    pub fn undo(&mut self, base_rev: u32) -> Result<Changed, Failure> {
        self.check_rev(base_rev)?;
        let prev = self
            .undo
            .pop()
            .ok_or_else(|| Failure::new(FailureCode::NotFound, ""))?;
        let tree = SceneTree::build(&prev)?;
        let changed = diff_changed(&self.doc, &prev, &tree);
        self.redo.push(std::mem::replace(&mut self.doc, prev));
        self.rev += 1;
        Ok(changed)
    }

    /// Redo the last undone step (increments the revision).
    pub fn redo(&mut self, base_rev: u32) -> Result<Changed, Failure> {
        self.check_rev(base_rev)?;
        let next = self
            .redo
            .pop()
            .ok_or_else(|| Failure::new(FailureCode::NotFound, ""))?;
        let tree = SceneTree::build(&next)?;
        let changed = diff_changed(&self.doc, &next, &tree);
        self.undo.push(std::mem::replace(&mut self.doc, next));
        self.rev += 1;
        Ok(changed)
    }

    /// Insert a new node at the end of a layer's roots or a group's children.
    pub fn insert_node(
        &mut self,
        base_rev: u32,
        layer_id: &Id,
        parent_group: Option<&Id>,
        node: SceneNode,
        source: Option<Source>,
    ) -> Result<Changed, Failure> {
        let nid = node.id().clone();
        if self.doc.nodes.contains_key(&nid) {
            return Err(Failure::invalid(format!("/nodes/{nid}")));
        }
        let mut edits = vec![match source {
            Some(source) => Edit::Bind { node, source },
            None => Edit::Put { node },
        }];
        match parent_group {
            None => {
                let mut layers = self.doc.layers.clone();
                let layer = layers
                    .iter_mut()
                    .find(|l| &l.id == layer_id)
                    .ok_or_else(|| Failure::new(FailureCode::NotFound, "/layers"))?;
                if layer.locked {
                    return Err(Failure::new(FailureCode::Locked, "/layers"));
                }
                layer.roots.push(nid);
                edits.push(Edit::Layers { layers });
            }
            Some(g) => {
                let Some(SceneNode::Group(grp)) = self.doc.nodes.get(g) else {
                    return Err(Failure::new(FailureCode::NotFound, format!("/nodes/{g}")));
                };
                let mut grp = grp.clone();
                grp.children.push(nid);
                edits.push(Edit::Put {
                    node: SceneNode::Group(grp),
                });
            }
        }
        self.apply(base_rev, &edits)
    }

    /// Translate posed nodes by a world-space delta (rounded to 0.001 mm at commit).
    pub fn move_nodes(
        &mut self,
        base_rev: u32,
        ids: &[Id],
        delta: [f64; 2],
    ) -> Result<Changed, Failure> {
        let tree = SceneTree::build(&self.doc)?;
        let geom = SceneGeometry::build(&self.doc, &tree, &HeuristicTextMetrics::default());
        let mut edits = Vec::new();
        for nid in ids {
            let node = self
                .doc
                .nodes
                .get(nid)
                .ok_or_else(|| Failure::new(FailureCode::NotFound, format!("/nodes/{nid}")))?;
            let mut n = node.clone();
            let Some(mut p) = n.pose() else {
                return Err(Failure::invalid(format!("/nodes/{nid}")));
            };
            let d = world_delta_to_parent(&tree, &geom, nid, delta);
            p.origin_mm = [
                round_dp(p.origin_mm[0] + d[0], 3),
                round_dp(p.origin_mm[1] + d[1], 3),
            ];
            n.set_pose(p);
            edits.push(Edit::Put { node: n });
        }
        self.apply(base_rev, &edits)
    }

    /// Replace artboard ruler guides (canonicalizing each `pos_mm` to 0.001 mm).
    pub fn set_guides(
        &mut self,
        base_rev: u32,
        mut guides: Vec<ArtboardGuide>,
    ) -> Result<Changed, Failure> {
        for g in &mut guides {
            canonicalize_artboard_guide(g);
        }
        let mut artboard = self.doc.artboard.clone();
        artboard.guides = guides;
        self.apply(
            base_rev,
            &[Edit::Layout {
                preset: self.doc.journal_preset,
                artboard,
            }],
        )
    }

    /// Update a `VectorPath` node's anchors (and optionally `closed`), canonicalizing all coordinates to 0.001 mm.
    pub fn update_vector_path(
        &mut self,
        base_rev: u32,
        node_id: &Id,
        mut anchors: Vec<PathAnchor>,
        closed: Option<bool>,
    ) -> Result<Changed, Failure> {
        let Some(SceneNode::VectorPath(vp)) = self.doc.nodes.get(node_id) else {
            return Err(Failure::new(
                FailureCode::NotFound,
                format!("/nodes/{node_id}"),
            ));
        };
        for a in &mut anchors {
            canonicalize_path_anchor(a);
        }
        let mut next = vp.clone();
        next.anchors = anchors;
        if let Some(c) = closed {
            next.closed = c;
        }
        self.apply(
            base_rev,
            &[Edit::Put {
                node: SceneNode::VectorPath(next),
            }],
        )
    }

    /// `align_distribute` (§7 #21): unlocked pose siblings, ≥2 to align, ≥3 to distribute.
    pub fn align_distribute(
        &mut self,
        base_rev: u32,
        ids: &[Id],
        action: AlignAction,
    ) -> Result<Changed, Failure> {
        self.align_distribute_with(base_rev, ids, action, &HeuristicTextMetrics::default())
    }

    pub fn align_distribute_with(
        &mut self,
        base_rev: u32,
        ids: &[Id],
        action: AlignAction,
        metrics: &dyn TextMetrics,
    ) -> Result<Changed, Failure> {
        self.check_rev(base_rev)?;
        let distribute = matches!(action, AlignAction::DistributeH | AlignAction::DistributeV);
        let unique: BTreeSet<&Id> = ids.iter().collect();
        if unique.len() != ids.len() || ids.len() < if distribute { 3 } else { 2 } {
            return Err(Failure::invalid("/nodeIds"));
        }
        let tree = SceneTree::build(&self.doc)?;
        let geom = SceneGeometry::build(&self.doc, &tree, metrics);
        let scope = tree.parent.get(&ids[0]).map(|p| p.scope().cloned());
        let mut items: Vec<(Id, crate::schema::BoxMm)> = Vec::new();
        for nid in ids {
            let node = self
                .doc
                .nodes
                .get(nid)
                .ok_or_else(|| Failure::new(FailureCode::NotFound, format!("/nodes/{nid}")))?;
            if node.pose().is_none() {
                return Err(Failure::invalid(format!("/nodes/{nid}")));
            }
            if tree.effective_locked(&self.doc, nid) {
                return Err(locked(nid));
            }
            if tree.parent.get(nid).map(|p| p.scope().cloned()) != scope {
                return Err(Failure::invalid(format!("/nodes/{nid}")));
            }
            let b = *geom
                .bounds
                .get(nid)
                .ok_or_else(|| Failure::invalid(format!("/nodes/{nid}")))?;
            items.push((nid.clone(), b));
        }
        let union = items
            .iter()
            .map(|(_, b)| *b)
            .reduce(|a, b| a.union(&b))
            .unwrap_or(items[0].1);
        let mut deltas: BTreeMap<Id, [f64; 2]> = BTreeMap::new();
        match action {
            AlignAction::Left => items.iter().for_each(|(i, b)| {
                deltas.insert(i.clone(), [union.x - b.x, 0.0]);
            }),
            AlignAction::CenterX => items.iter().for_each(|(i, b)| {
                deltas.insert(i.clone(), [union.center()[0] - b.center()[0], 0.0]);
            }),
            AlignAction::Right => items.iter().for_each(|(i, b)| {
                deltas.insert(i.clone(), [union.max_x() - b.max_x(), 0.0]);
            }),
            AlignAction::Top => items.iter().for_each(|(i, b)| {
                deltas.insert(i.clone(), [0.0, union.y - b.y]);
            }),
            AlignAction::CenterY => items.iter().for_each(|(i, b)| {
                deltas.insert(i.clone(), [0.0, union.center()[1] - b.center()[1]]);
            }),
            AlignAction::Bottom => items.iter().for_each(|(i, b)| {
                deltas.insert(i.clone(), [0.0, union.max_y() - b.max_y()]);
            }),
            AlignAction::DistributeH | AlignAction::DistributeV => {
                let h = action == AlignAction::DistributeH;
                let lead = |b: &crate::schema::BoxMm| if h { b.x } else { b.y };
                let size = |b: &crate::schema::BoxMm| if h { b.w } else { b.h };
                items.sort_by(|a, b| {
                    lead(&a.1)
                        .total_cmp(&lead(&b.1))
                        .then_with(|| a.0.cmp(&b.0))
                });
                let first = items[0].1;
                let last = items[items.len() - 1].1;
                let span = (lead(&last) + size(&last)) - lead(&first);
                let total: f64 = items.iter().map(|(_, b)| size(b)).sum();
                let gap = (span - total) / (items.len() - 1) as f64;
                if gap < 0.0 {
                    return Err(Failure::invalid("/nodeIds"));
                }
                let mut cursor = lead(&first) + size(&first) + gap;
                for (nid, b) in items.iter().skip(1).take(items.len() - 2) {
                    let d = cursor - lead(b);
                    deltas.insert(nid.clone(), if h { [d, 0.0] } else { [0.0, d] });
                    cursor += size(b) + gap;
                }
            }
        }
        let mut edits = Vec::new();
        for (nid, delta) in deltas {
            let mut n = self.doc.nodes[&nid].clone();
            let mut p = n.pose().expect("posed");
            let d = world_delta_to_parent(&tree, &geom, &nid, delta);
            p.origin_mm = [
                round_dp(p.origin_mm[0] + d[0], 3),
                round_dp(p.origin_mm[1] + d[1], 3),
            ];
            n.set_pose(p);
            edits.push(Edit::Put { node: n });
        }
        self.apply(base_rev, &edits)
    }

    /// Replace or clear the document's `motionHooks` map atomically.
    pub fn set_motion_hooks(
        &mut self,
        base_rev: u32,
        motion_hooks: Option<BTreeMap<Id, MotionHook>>,
    ) -> Result<Changed, Failure> {
        self.apply(base_rev, &[Edit::MotionHooks { motion_hooks }])
    }

    /// Upsert (`Some(hook)`) or remove (`None`) a single node's `MotionHook` atomically.
    pub fn set_motion_hook(
        &mut self,
        base_rev: u32,
        node_id: Id,
        hook: Option<MotionHook>,
    ) -> Result<Changed, Failure> {
        let mut hooks = self.doc.motion_hooks.clone().unwrap_or_default();
        match hook {
            Some(h) => {
                hooks.insert(node_id, h);
            }
            None => {
                hooks.remove(&node_id);
            }
        }
        let next = (!hooks.is_empty()).then_some(hooks);
        self.set_motion_hooks(base_rev, next)
    }

    /// `delete_nodes` (§7 #20): reject dependents unless `cascade`; cascade removes
    /// descendants and dependent bars/connectors and detaches surviving dock partners.
    pub fn delete_nodes(
        &mut self,
        base_rev: u32,
        ids: &[Id],
        cascade: bool,
    ) -> Result<Changed, Failure> {
        self.check_rev(base_rev)?;
        let tree = SceneTree::build(&self.doc)?;
        let mut doomed: BTreeSet<Id> = BTreeSet::new();
        for nid in ids {
            if !self.doc.nodes.contains_key(nid) {
                return Err(Failure::new(FailureCode::NotFound, format!("/nodes/{nid}")));
            }
            doomed.insert(nid.clone());
        }
        // Closure over descendants and dependents.
        loop {
            let before = doomed.len();
            for (nid, n) in &self.doc.nodes {
                if doomed.contains(nid) {
                    continue;
                }
                let depends = match n {
                    SceneNode::Connector(c) => {
                        doomed.contains(&c.from.node_id) || doomed.contains(&c.to.node_id)
                    }
                    SceneNode::ScaleBar(b) => doomed.contains(&b.panel_id),
                    _ => tree.ancestors(nid).iter().any(|a| doomed.contains(a)),
                };
                if depends {
                    if !cascade {
                        return Err(Failure::invalid(format!("/nodes/{nid}")));
                    }
                    doomed.insert(nid.clone());
                }
            }
            if doomed.len() == before {
                break;
            }
        }
        let mut edits: Vec<Edit> = doomed
            .iter()
            .map(|n| Edit::Remove { node_id: n.clone() })
            .collect();
        // Detach surviving dock partners.
        for (nid, n) in &self.doc.nodes {
            if doomed.contains(nid) {
                continue;
            }
            if let SceneNode::Membrane(m) = n {
                if m.docks.iter().any(|d| doomed.contains(&d.icon_id)) {
                    let mut m = m.clone();
                    m.docks.retain(|d| !doomed.contains(&d.icon_id));
                    edits.push(Edit::Put {
                        node: SceneNode::Membrane(m),
                    });
                }
            }
        }
        // Check or prune motion timeline references to doomed nodes.
        if let Some(motion) = &self.doc.motion {
            if doomed.iter().any(|nid| motion.references_node(nid)) {
                if !cascade {
                    return Err(Failure::invalid("/motion"));
                }
                edits.push(Edit::Motion {
                    motion: Some(motion.without_nodes(&doomed)),
                });
            }
        }
        self.apply(base_rev, &edits)
    }
}

fn world_delta_to_parent(
    tree: &SceneTree,
    geom: &SceneGeometry,
    nid: &Id,
    delta: [f64; 2],
) -> [f64; 2] {
    match tree.parent.get(nid) {
        Some(ParentRef::Group(g)) => geom
            .world
            .get(g)
            .and_then(|t| t.inverse())
            .map(|inv| inv.apply_vector(delta))
            .unwrap_or(delta),
        _ => delta,
    }
}

fn subtree_has_lock(doc: &FigSmithDocV1, nid: &Id) -> bool {
    let Some(n) = doc.nodes.get(nid) else {
        return false;
    };
    n.locked() || n.children().iter().any(|c| subtree_has_lock(doc, c))
}

fn apply_edit(
    base: &FigSmithDocV1,
    tree: &SceneTree,
    cand: &mut FigSmithDocV1,
    e: &Edit,
) -> Result<(), Failure> {
    match e {
        Edit::Put { node } | Edit::Bind { node, .. } => {
            let nid = node.id().clone();
            if let Edit::Bind { source, .. } = e {
                if !matches!(node, SceneNode::LinkedPanel(_) | SceneNode::Microplate(_)) {
                    return Err(Failure::invalid("/node/type"));
                }
                cand.provenance.insert(nid.clone(), source.clone());
            }
            if let Some(old) = base.nodes.get(&nid) {
                if tree.effective_locked(base, &nid) {
                    // Only the unlock itself is permitted on a locked node.
                    let mut probe = old.clone();
                    probe.set_locked(node.locked());
                    if &probe != node
                        || !old.locked()
                        || tree.ancestors(&nid).iter().any(|a| base.nodes[a].locked())
                    {
                        return Err(locked(&nid));
                    }
                }
                // Indirect movement of locked descendants.
                if (old.pose() != node.pose()
                    || old.flip_x() != node.flip_x()
                    || old.flip_y() != node.flip_y()
                    || repeat_of(old) != repeat_of(node))
                    && old.children().iter().any(|c| subtree_has_lock(base, c))
                {
                    return Err(locked(&nid));
                }
                if old.type_name() != node.type_name() {
                    return Err(Failure::invalid(format!("/nodes/{nid}/type")));
                }
            }
            cand.nodes.insert(nid, node.clone());
        }
        Edit::Remove { node_id } => {
            if !cand.nodes.contains_key(node_id) {
                return Err(Failure::new(
                    FailureCode::NotFound,
                    format!("/nodes/{node_id}"),
                ));
            }
            if base.nodes.contains_key(node_id) && tree.effective_locked(base, node_id) {
                return Err(locked(node_id));
            }
            cand.nodes.remove(node_id);
            let in_symbol = |d: &SymbolDef| d.nodes.contains_key(node_id);
            if !cand.symbols.iter().flatten().any(|(_, d)| in_symbol(d)) {
                cand.provenance.remove(node_id);
            }
            for (k, n) in &mut cand.nodes {
                if detach(n, node_id) && base.nodes.contains_key(k) && tree.effective_locked(base, k)
                {
                    return Err(locked(k));
                }
            }
            for d in cand.symbols.iter_mut().flat_map(|m| m.values_mut()) {
                // A symbol node with the same ID shadows the page node inside that symbol.
                if !d.nodes.contains_key(node_id) {
                    d.nodes.values_mut().for_each(|n| {
                        detach(n, node_id);
                    });
                }
            }
            for l in &mut cand.layers {
                l.roots.retain(|r| r != node_id);
            }
            for n in cand.nodes.values_mut() {
                if let SceneNode::Group(g) = n {
                    g.children.retain(|c| c != node_id);
                }
            }
            if let Some(motion) = &cand.motion {
                if motion.references_node(node_id) {
                    let mut single = BTreeSet::new();
                    single.insert(node_id.clone());
                    cand.motion = Some(motion.without_nodes(&single));
                }
            }
            if let Some(hooks) = &mut cand.motion_hooks {
                hooks.remove(node_id);
                if hooks.is_empty() {
                    cand.motion_hooks = None;
                }
            }
        }
        Edit::Layers { layers } => {
            for l in &base.layers {
                if l.locked {
                    if let Some(new) = layers.iter().find(|x| x.id == l.id) {
                        let mut probe = new.clone();
                        probe.locked = true;
                        if &probe != l {
                            return Err(Failure::new(FailureCode::Locked, "/layers"));
                        }
                    }
                }
            }
            cand.layers = layers.clone();
        }
        Edit::Layout { preset, artboard } => {
            cand.journal_preset = *preset;
            cand.artboard = artboard.clone();
        }
        Edit::Theme { theme } => cand.theme = theme.clone(),
        Edit::Title { title } => cand.title = title.clone(),
        Edit::Caption { refs } => cand.caption_panel_refs = refs.clone(),
        Edit::Motion { motion } => cand.motion = motion.clone(),
        Edit::Symbols { symbols } => {
            let old_sym_nodes: BTreeSet<Id> = cand
                .symbols
                .iter()
                .flat_map(|m| m.values())
                .flat_map(|d| d.nodes.keys().cloned())
                .collect();
            cand.symbols = symbols.clone().filter(|m| !m.is_empty());
            // Prune provenance entries exclusively owned by nodes removed with deleted/edited symbols.
            let still_owned: BTreeSet<Id> = cand.all_nodes().map(|(k, _)| k.clone()).collect();
            for old_id in old_sym_nodes {
                if !still_owned.contains(&old_id) {
                    cand.provenance.remove(&old_id);
                }
            }
        }
        Edit::Artboards { artboards } => {
            cand.artboards = artboards.clone().filter(|v| !v.is_empty());
        }
        Edit::MotionHooks { motion_hooks } => {
            cand.motion_hooks = motion_hooks.clone().filter(|m| !m.is_empty());
        }
    }
    Ok(())
}

fn repeat_of(n: &SceneNode) -> Option<&RepeatSpec> {
    match n {
        SceneNode::Group(g) => g.repeat.as_ref(),
        _ => None,
    }
}

/// Drop optional references to a removed node (clip mask, guide path, zoom source).
fn detach(n: &mut SceneNode, gone: &Id) -> bool {
    match n {
        SceneNode::Group(g) => {
            let clip = g.clip_child_id.as_ref() == Some(gone);
            let path = matches!(&g.repeat, Some(RepeatSpec::Path { path_id, .. }) if path_id == gone);
            if clip {
                g.clip_child_id = None;
            }
            if path {
                g.repeat = None;
            }
            clip || path
        }
        SceneNode::Text(t) if t.path_id.as_ref() == Some(gone) => {
            t.path_id = None;
            t.path_offset = None;
            true
        }
        SceneNode::LinkedPanel(l)
            if l.zoom_source.as_ref().is_some_and(|z| &z.panel_id == gone) =>
        {
            l.zoom_source = None;
            true
        }
        _ => false,
    }
}

/// Page nodes whose painted result depends on another page node.
fn guide_dependency(n: &SceneNode) -> Option<&Id> {
    match n {
        SceneNode::Text(t) => t.path_id.as_ref(),
        SceneNode::LinkedPanel(l) => l.zoom_source.as_ref().map(|z| &z.panel_id),
        SceneNode::Group(g) => match &g.repeat {
            Some(RepeatSpec::Path { path_id, .. }) => Some(path_id),
            _ => None,
        },
        _ => None,
    }
}

/// Remove ledger entries no longer referenced (undo retains history via snapshots).
fn prune_ledger(doc: &mut FigSmithDocV1) {
    let referenced: BTreeSet<Id> = doc
        .all_nodes()
        .flat_map(|(_, n)| n.credit_ids().iter().cloned())
        .collect();
    doc.attribution.retain(|k, _| referenced.contains(k));
}

fn diff_changed(old: &FigSmithDocV1, new: &FigSmithDocV1, new_tree: &SceneTree) -> Changed {
    let mut ids: BTreeSet<Id> = BTreeSet::new();
    for (k, n) in &new.nodes {
        if old.nodes.get(k) != Some(n) || old.provenance.get(k) != new.provenance.get(k) {
            ids.insert(k.clone());
        }
    }
    for k in old.nodes.keys() {
        if !new.nodes.contains_key(k) {
            ids.insert(k.clone());
        }
    }
    if old.theme != new.theme {
        ids.extend(new.nodes.keys().cloned());
    }
    if old.symbols != new.symbols {
        // Symbols nest, so any definition change may repaint every placement.
        ids.extend(
            new.nodes
                .iter()
                .filter(|(_, n)| matches!(n, SceneNode::Group(g) if g.symbol_ref.is_some()))
                .map(|(k, _)| k.clone()),
        );
    }
    if old.motion_hooks != new.motion_hooks {
        for k in new.nodes.keys() {
            let old_h = old.motion_hooks.as_ref().and_then(|m| m.get(k));
            let new_h = new.motion_hooks.as_ref().and_then(|m| m.get(k));
            if old_h != new_h {
                ids.insert(k.clone());
            }
        }
    }
    // Derived dependencies: descendants of changed groups, connectors and bars, to a fixpoint.
    loop {
        let before = ids.len();
        for (k, n) in &new.nodes {
            if ids.contains(k) {
                continue;
            }
            let dep = match n {
                SceneNode::Connector(c) => {
                    ids.contains(&c.from.node_id) || ids.contains(&c.to.node_id)
                }
                SceneNode::ScaleBar(b) => ids.contains(&b.panel_id),
                _ => {
                    guide_dependency(n).is_some_and(|d| ids.contains(d))
                        || new_tree.ancestors(k).iter().any(|a| ids.contains(a))
                }
            };
            if dep {
                ids.insert(k.clone());
            }
        }
        if ids.len() == before {
            break;
        }
    }
    let mut v: Vec<Id> = ids.into_iter().collect();
    v.sort_by(|a, b| a.as_str().as_bytes().cmp(b.as_str().as_bytes()));
    Changed { ids: v }
}
