//! Expansion of live symbols (`Group.symbolRef`) and parametric repeats (`Group.repeat`) into a
//! plain V1 scene. Geometry, rendering and auditing all consume the expanded scene, so none of
//! them needs its own notion of an instance.
//!
//! The first instance of a repeated group keeps its children's IDs; every other node gets a
//! synthetic ID recorded in [`Expansion::owner`]. Expanded documents are derived data: they are
//! never validated or persisted (poses are unrounded and may be mirrored).

use std::collections::{BTreeMap, BTreeSet};

use crate::error::{Failure, FailureCode};
use crate::outline::{map, node_outline, ArcSampler};
use crate::schema::{
    BoxMm, FigSmithDocV1, GroupNode, Id, Pose, RepeatSpec, SceneNode, SymbolDef, MAX_DEPTH,
};
use crate::spatial::{affine_pose, pose_affine, Affine};

/// Upper bound on nodes in an expanded scene. Nested repeats and symbols multiply, so this is
/// what keeps a tiny document from exhausting memory.
pub const MAX_EXPANDED_NODES: usize = 20_000;

/// A scene without symbol references or repeats.
#[derive(Debug, Clone)]
pub struct Expansion {
    pub doc: FigSmithDocV1,
    /// Synthetic ID → page node it stands for: the source node of a repeated child, or the
    /// group that placed the symbol.
    pub owner: BTreeMap<Id, Id>,
    /// Synthetic IDs that are not copies of a page node: symbol content and instance holders.
    pub foreign: BTreeSet<Id>,
    /// Declared symbol box (local mm) by the group that holds the symbol's nodes.
    pub symbol_boxes: BTreeMap<Id, BoxMm>,
}

impl Expansion {
    /// Page node behind `id` (itself when `id` is not synthetic).
    pub fn owner_of<'a>(&'a self, id: &'a Id) -> &'a Id {
        self.owner.get(id).unwrap_or(id)
    }
}

/// True when any page node places a symbol or repeats itself.
pub fn has_instances(doc: &FigSmithDocV1) -> bool {
    doc.nodes.values().any(|n| {
        matches!(n, SceneNode::Group(g) if g.symbol_ref.is_some() || g.repeat.is_some())
    })
}

/// First symbol (by ID) whose content expands to more than [`MAX_EXPANDED_NODES`], if any.
/// `order` lists every definition after the ones it places, so each is counted once, without
/// expanding anything. Same accounting as the Web Studio validator.
pub(crate) fn oversized_symbol<'a>(order: &[&'a SymbolDef]) -> Option<&'a Id> {
    const OVER: usize = MAX_EXPANDED_NODES + 1;
    fn cost(def: &SymbolDef, nid: &Id, symbols: &BTreeMap<&Id, usize>) -> usize {
        let g = match def.nodes.get(nid) {
            Some(SceneNode::Group(g)) => g,
            Some(_) => return 1,
            None => return 0,
        };
        let placed = g.symbol_ref.as_ref().and_then(|s| symbols.get(s)).copied();
        let inner = g
            .children
            .iter()
            .fold(placed.unwrap_or(0), |n, c| (n + cost(def, c, symbols)).min(OVER));
        let copies = match &g.repeat {
            None => 1,
            Some(RepeatSpec::Grid { rows, cols, .. }) => *rows as usize * *cols as usize,
            Some(RepeatSpec::Radial { count, .. } | RepeatSpec::Path { count, .. }) => {
                *count as usize
            }
        };
        (1 + copies * inner).min(OVER)
    }
    let mut costs: BTreeMap<&Id, usize> = BTreeMap::new();
    for def in order {
        let n = def
            .root_ids
            .iter()
            .fold(0, |n, r| (n + cost(def, r, &costs)).min(OVER));
        costs.insert(&def.id, n);
    }
    costs.into_iter().find(|(_, n)| *n > MAX_EXPANDED_NODES).map(|(id, _)| id)
}

/// Expand every instance, or `None` when the document has none.
pub fn expand(doc: &FigSmithDocV1) -> Result<Option<Expansion>, Failure> {
    if !has_instances(doc) {
        return Ok(None);
    }
    let mut x = Expander {
        doc,
        out: BTreeMap::new(),
        owner: BTreeMap::new(),
        foreign: BTreeSet::new(),
        symbol_boxes: BTreeMap::new(),
        seq: 0,
        depth: 0,
    };
    let page = Scope {
        nodes: &doc.nodes,
        parents: parents(&doc.nodes),
        symbol_owner: None,
        frames: vec![(None, Affine::IDENTITY)],
        symbols: Vec::new(),
    };
    for layer in &doc.layers {
        for r in &layer.roots {
            x.place(&page, r, &BTreeMap::new(), &Frame::ROOT)?;
        }
    }
    Ok(Some(Expansion {
        doc: FigSmithDocV1 {
            schema_version: doc.schema_version,
            document_id: doc.document_id.clone(),
            title: doc.title.clone(),
            journal_preset: doc.journal_preset,
            artboard: doc.artboard.clone(),
            theme: doc.theme.clone(),
            layers: doc.layers.clone(),
            nodes: x.out,
            attribution: doc.attribution.clone(),
            provenance: doc.provenance.clone(),
            caption_panel_refs: doc.caption_panel_refs.clone(),
            motion: None,
            artboards: None,
            symbols: None,
            motion_hooks: None,
        },
        owner: x.owner,
        foreign: x.foreign,
        symbol_boxes: x.symbol_boxes,
    }))
}

type Names = BTreeMap<Id, Id>;

fn parents(nodes: &BTreeMap<Id, SceneNode>) -> BTreeMap<&Id, &Id> {
    nodes
        .iter()
        .flat_map(|(k, n)| n.children().iter().map(move |c| (c, k)))
        .collect()
}

/// One node namespace (the page or a symbol) as seen from the instance being expanded.
#[derive(Clone)]
struct Scope<'a> {
    nodes: &'a BTreeMap<Id, SceneNode>,
    parents: BTreeMap<&'a Id, &'a Id>,
    /// Page group that placed this symbol; `None` on the page itself.
    symbol_owner: Option<Id>,
    /// Page transforms of the enclosing instances, innermost last: `(group, its world)`. The
    /// `None` entry is the namespace root.
    frames: Vec<(Option<Id>, Affine)>,
    /// Symbols currently being expanded (cycle guard).
    symbols: Vec<Id>,
}

impl Scope<'_> {
    /// Page transform of a node in this namespace, honoring the enclosing instances.
    fn world_of(&self, id: &Id) -> Option<Affine> {
        let local = |id: &Id| Some(pose_affine(&self.nodes.get(id)?.pose()?));
        let mut m = local(id)?;
        let mut cur = id;
        loop {
            let parent = self.parents.get(cur).copied();
            if let Some((_, w)) = self.frames.iter().rev().find(|(g, _)| g.as_ref() == parent) {
                return Some(w.then_local(&m));
            }
            cur = parent?;
            m = local(cur)?.then_local(&m);
        }
    }
}

/// Transform context of the node being placed.
#[derive(Clone, Copy)]
struct Frame {
    /// Page transform of the emitted scene.
    world: Affine,
    /// `world` with the flips of the enclosing groups. Only its linear part is meaningful: path
    /// repeats that keep the group's orientation read it, as in the Web Studio.
    flipped: Affine,
}

impl Frame {
    const ROOT: Frame = Frame {
        world: Affine::IDENTITY,
        flipped: Affine::IDENTITY,
    };
}

struct Expander<'a> {
    doc: &'a FigSmithDocV1,
    out: BTreeMap<Id, SceneNode>,
    owner: BTreeMap<Id, Id>,
    foreign: BTreeSet<Id>,
    symbol_boxes: BTreeMap<Id, BoxMm>,
    seq: usize,
    depth: usize,
}

impl<'a> Expander<'a> {
    fn mint(&mut self, owner: &Id) -> Id {
        let base: String = owner.as_str().chars().take(100).collect();
        loop {
            self.seq += 1;
            let id = Id::new(format!("{base}_x{}", self.seq)).expect("valid synthetic id");
            if !self.doc.nodes.contains_key(&id) {
                return id;
            }
        }
    }

    fn insert(&mut self, at: &Id, node: SceneNode) -> Result<(), Failure> {
        if self.out.len() >= MAX_EXPANDED_NODES {
            return Err(Failure::new(FailureCode::Limit, format!("/nodes/{at}")));
        }
        self.out.insert(node.id().clone(), node);
        Ok(())
    }

    /// Emit `nid` and its subtree, renaming IDs through `names`. Returns the emitted ID.
    fn place(
        &mut self,
        sc: &Scope<'a>,
        nid: &Id,
        names: &Names,
        parent: &Frame,
    ) -> Result<Id, Failure> {
        if self.depth >= MAX_DEPTH {
            return Err(Failure::new(FailureCode::Limit, format!("/nodes/{nid}")));
        }
        self.depth += 1;
        let placed = self.place_node(sc, nid, names, parent);
        self.depth -= 1;
        placed
    }

    fn place_node(
        &mut self,
        sc: &Scope<'a>,
        nid: &Id,
        names: &Names,
        parent: &Frame,
    ) -> Result<Id, Failure> {
        let Some(src) = sc.nodes.get(nid) else {
            return Err(Failure::invalid(format!("/nodes/{nid}")));
        };
        let new_id = names.get(nid).unwrap_or(nid).clone();
        // The page node users see for anything minted here.
        let page_id = sc.symbol_owner.as_ref().unwrap_or(nid).clone();
        if new_id != *nid {
            self.owner.insert(new_id.clone(), page_id.clone());
            if sc.symbol_owner.is_some() {
                self.foreign.insert(new_id.clone());
            }
        }
        let mut node = src.clone();
        rename(&mut node, names);
        let SceneNode::Group(mut g) = node else {
            self.insert(&page_id, node)?;
            return Ok(new_id);
        };
        let mut frame = *parent;
        if let Some(p) = src.pose() {
            let own = pose_affine(&p);
            let mirror = Affine::flip_in_box(&ORIGIN_BOX, src.flip_x(), src.flip_y());
            frame.world = parent.world.then_local(&own);
            frame.flipped = parent.flipped.then_local(&own).then_local(&mirror);
        }
        if g.symbol_ref.is_none() && g.repeat.is_none() {
            self.insert(&page_id, SceneNode::Group(g))?;
            for c in src.children() {
                self.place(sc, c, names, &frame)?;
            }
            return Ok(new_id);
        }

        let symbol = match g.symbol_ref.take() {
            Some(s) if !sc.symbols.contains(&s) => self.doc.symbol(&s),
            _ => None,
        };
        let repeat = g.repeat.take();
        g.children.clear();
        g.clip_child_id = None;
        let SceneNode::Group(orig) = src else {
            unreachable!("matched as a group above")
        };
        match repeat {
            None => self.fill(sc, orig, symbol, names, &frame, &page_id, &mut g)?,
            Some(spec) => {
                for (k, inst) in self.transforms(sc, orig, &spec, &frame, parent).iter().enumerate() {
                    let mut item = GroupNode {
                        id: self.mint(&page_id),
                        ..blank_group(&g)
                    };
                    let pose = affine_pose(inst);
                    let mut holder = SceneNode::Group(item);
                    holder.set_pose(pose);
                    let SceneNode::Group(h) = holder else {
                        unreachable!("constructed as a group")
                    };
                    item = h;
                    self.owner.insert(item.id.clone(), page_id.clone());
                    self.foreign.insert(item.id.clone());
                    g.children.push(item.id.clone());
                    let fresh;
                    let item_names = if k == 0 {
                        names
                    } else {
                        fresh = self.fresh_names(sc, orig, names, &page_id);
                        &fresh
                    };
                    let world = frame.world.then_local(inst);
                    let item_frame = Frame {
                        world,
                        flipped: match spec {
                            // Path items are placed in page space, flips included.
                            RepeatSpec::Path { .. } => world,
                            _ => frame.flipped.then_local(inst),
                        },
                    };
                    self.fill(sc, orig, symbol, item_names, &item_frame, &page_id, &mut item)?;
                    self.insert(&page_id, SceneNode::Group(item))?;
                }
            }
        }
        self.insert(&page_id, SceneNode::Group(g))?;
        Ok(new_id)
    }

    /// Put one copy of `orig`'s content (symbol nodes, then children) into `holder`.
    #[allow(clippy::too_many_arguments)]
    fn fill(
        &mut self,
        sc: &Scope<'a>,
        orig: &GroupNode,
        symbol: Option<&'a SymbolDef>,
        names: &Names,
        frame: &Frame,
        page_id: &Id,
        holder: &mut GroupNode,
    ) -> Result<(), Failure> {
        if let Some(def) = symbol {
            let mut symbols = sc.symbols.clone();
            symbols.push(def.id.clone());
            let inner = Scope {
                nodes: &def.nodes,
                parents: parents(&def.nodes),
                symbol_owner: Some(page_id.clone()),
                frames: vec![(None, frame.world)],
                symbols,
            };
            let mut inner_names = Names::new();
            for k in def.nodes.keys() {
                inner_names.insert(k.clone(), self.mint(page_id));
            }
            for r in &def.root_ids {
                let id = self.place(&inner, r, &inner_names, frame)?;
                holder.children.push(id);
            }
            self.symbol_boxes.insert(
                holder.id.clone(),
                BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: def.width_mm,
                    h: def.height_mm,
                },
            );
        }
        let mut inner = sc.clone();
        inner.frames.push((Some(orig.id.clone()), frame.world));
        let mut kids = Vec::with_capacity(orig.children.len());
        for c in &orig.children {
            kids.push(self.place(&inner, c, names, frame)?);
        }
        let clip = orig
            .clip_child_id
            .as_ref()
            .map(|c| names.get(c).unwrap_or(c).clone());
        if clip.is_some() && symbol.is_some() {
            // The mask applies to the children only, never to the symbol beside them.
            let masked = GroupNode {
                id: self.mint(page_id),
                children: kids,
                clip_child_id: clip,
                ..blank_group(holder)
            };
            self.owner.insert(masked.id.clone(), page_id.clone());
            self.foreign.insert(masked.id.clone());
            holder.children.push(masked.id.clone());
            self.insert(page_id, SceneNode::Group(masked))
        } else {
            holder.children.append(&mut kids);
            holder.clip_child_id = clip;
            Ok(())
        }
    }

    /// `names` extended with a synthetic ID for every descendant of `g`.
    fn fresh_names(&mut self, sc: &Scope<'a>, g: &GroupNode, names: &Names, page: &Id) -> Names {
        let mut out = names.clone();
        let mut todo: Vec<Id> = g.children.clone();
        while let Some(id) = todo.pop() {
            if let Some(n) = sc.nodes.get(&id) {
                todo.extend(n.children().iter().cloned());
            }
            let minted = self.mint(page);
            out.insert(id, minted);
        }
        out
    }

    /// Item transforms relative to the group (`frame` is the group's own, `parent` its parent's).
    fn transforms(
        &self,
        sc: &Scope<'a>,
        g: &GroupNode,
        spec: &RepeatSpec,
        frame: &Frame,
        parent: &Frame,
    ) -> Vec<Affine> {
        match spec {
            RepeatSpec::Radial {
                count,
                radius_mm,
                start_angle_deg,
                rotate_items,
            } => (0..*count)
                .map(|i| {
                    let deg = start_angle_deg.unwrap_or(0.0) + 360.0 * i as f64 / *count as f64;
                    let (s, c) = deg.to_radians().sin_cos();
                    let turn = if rotate_items.unwrap_or(true) { deg } else { 0.0 };
                    Affine::translate(c * radius_mm, s * radius_mm)
                        .then_local(&Affine::rotate_deg(turn))
                })
                .collect(),
            RepeatSpec::Grid {
                rows,
                cols,
                gap_x_mm,
                gap_y_mm,
            } => (0..*rows)
                .flat_map(|r| {
                    (0..*cols)
                        .map(move |c| Affine::translate(c as f64 * gap_x_mm, r as f64 * gap_y_mm))
                })
                .collect(),
            RepeatSpec::Path {
                path_id,
                count,
                align_tangent,
            } => {
                let target = match sc.nodes.get(path_id) {
                    Some(n) => sc.world_of(path_id).zip(node_outline(n)),
                    None => {
                        let page = Scope {
                            nodes: &self.doc.nodes,
                            parents: parents(&self.doc.nodes),
                            symbol_owner: None,
                            frames: vec![(None, Affine::IDENTITY)],
                            symbols: Vec::new(),
                        };
                        page.world_of(path_id)
                            .zip(self.doc.nodes.get(path_id).and_then(node_outline))
                    }
                };
                let (Some((m, o)), Some(inv)) = (target, frame.world.inverse()) else {
                    return vec![Affine::IDENTITY];
                };
                let path = ArcSampler::new(&map(&o.segs, &m));
                (0..*count)
                    .map(|i| {
                        let steps = if o.closed { *count } else { *count - 1 };
                        let t = i as f64 / steps.max(1) as f64;
                        let (at, deg) = path.at(t * path.length());
                        inv.then_local(&if align_tangent.unwrap_or(true) {
                            // The tangent already is a page angle, so only the size of the
                            // enclosing groups carries over, never their turn.
                            pose_affine(&Pose {
                                origin_mm: at,
                                rotation_deg: deg,
                                scale: g.scale * parent.world.mean_scale(),
                                scale_x: g.scale_x,
                                scale_y: g.scale_y,
                                skew_x_deg: g.skew_x_deg,
                                skew_y_deg: g.skew_y_deg,
                            })
                        } else {
                            // The group as placed on the page, moved to the sampled point.
                            Affine {
                                e: at[0],
                                f: at[1],
                                ..frame.flipped
                            }
                        })
                    })
                    .collect()
            }
        }
    }
}

const ORIGIN_BOX: BoxMm = BoxMm {
    x: 0.0,
    y: 0.0,
    w: 0.0,
    h: 0.0,
};

/// An always-visible, unposed, unpanelled group carrying `like`'s name.
fn blank_group(like: &GroupNode) -> GroupNode {
    GroupNode {
        id: like.id.clone(),
        name: like.name.clone(),
        visible: true,
        locked: like.locked,
        opacity: 1.0,
        credit_ids: Vec::new(),
        origin_mm: [0.0, 0.0],
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        children: Vec::new(),
        panel: None,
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
    }
}

/// Rewrite a node's own ID and every intra-namespace reference.
fn rename(node: &mut SceneNode, names: &Names) {
    let fix = |id: &mut Id| {
        if let Some(n) = names.get(id) {
            *id = n.clone();
        }
    };
    match node {
        SceneNode::Icon(n) => fix(&mut n.id),
        SceneNode::Membrane(n) => {
            fix(&mut n.id);
            n.docks.iter_mut().for_each(|d| fix(&mut d.icon_id));
        }
        SceneNode::Dna(n) => fix(&mut n.id),
        SceneNode::ParametricProtein(n) => fix(&mut n.id),
        SceneNode::DataPlot(n) => fix(&mut n.id),
        SceneNode::Microplate(n) => fix(&mut n.id),
        SceneNode::Labware(n) => fix(&mut n.id),
        SceneNode::Connector(n) => {
            fix(&mut n.id);
            fix(&mut n.from.node_id);
            fix(&mut n.to.node_id);
        }
        SceneNode::Text(n) => {
            fix(&mut n.id);
            n.path_id.iter_mut().for_each(fix);
        }
        SceneNode::Shape(n) => fix(&mut n.id),
        SceneNode::VectorPath(n) => fix(&mut n.id),
        // `sourceId` keeps naming the provenance record of the original panel.
        SceneNode::LinkedPanel(n) => {
            fix(&mut n.id);
            n.zoom_source.iter_mut().for_each(|z| fix(&mut z.panel_id));
        }
        SceneNode::Group(n) => {
            fix(&mut n.id);
            n.children.iter_mut().for_each(&fix);
            n.clip_child_id.iter_mut().for_each(fix);
        }
        SceneNode::ScaleBar(n) => {
            fix(&mut n.id);
            fix(&mut n.panel_id);
        }
    }
}
