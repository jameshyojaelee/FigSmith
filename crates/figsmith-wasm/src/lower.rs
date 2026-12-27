//! Lower a validated `FigSmithDocV1` into the ordered world display list.
//!
//! Paint order follows §3: layers, roots and children back to front, depth first. Visibility
//! inherits by AND, opacity is an isolated push/pop, panel frames clip their children and the
//! badge paints last. Parametric biology goes through `figsmith-bio` using the §1 adapter
//! (k = 96/25.4 px/mm; evaluate in px, divide by k before world placement).

use figsmith_core::appearance::{
    bezpath_to_segs, crop_placement, panel_clip, rich_fill, segs_to_bezpath, zoom_marks, RichFill,
};
use figsmith_core::editorial_shaders::{
    ambient_contact_shadow, bridson_blue_noise_stipple, directional_rim_bevel,
};
use figsmith_core::figsmith_bio::membrane::{build_bilayer, DockInterval, MembraneParams};
use figsmith_core::figsmith_bio::microplate::PlateFormat;
use figsmith_core::figsmith_bio::nucleic::{build_bdna, DnaParams, RungPalette};
use figsmith_core::figsmith_bio::{BioTheme, Rgb, Spine as BioSpine};
use figsmith_core::outline::{compound_path_segs, node_outline, shape_segs, vector_path_segs};
use figsmith_core::schema::{
    cubic_point, Baseline, BlendMode, BoxMm, ConnectorKind, ExtraStroke, FigSmithDocV1,
    FillGradient, FillPattern, GroupNode, IconStyle, Id, LabwareKind, LinkedPanelNode,
    NormalizationTier, Paint, PathLineCap, PathLineJoin, Route, ScaleUnit, SceneNode, ShapeKind,
    ShapeNode, Spine, StrokeDash, StrokeMarker, TextAlign, TextNode, VectorPathNode, WellStatus,
    MM_PER_PT, PLATE_ASPECT,
};
use figsmith_core::spatial::{icon_height, scale_bar_local_box, Affine, SceneGeometry};
use figsmith_core::typeset::{explicit_lines, path_runs, LineRun};
use kurbo::{CubicBez, Point as KPoint};

use crate::bioflat::{self, Flat};
use crate::display::{Clip, DisplayList, Ink, Item, PathPrim, RunPrim, TextPrim, TextStyle};
use crate::geom::{self, Seg, P};
use crate::recolor::recolor_spec;

/// §1 membrane adapter pixel density.
pub const PX_PER_MM: f64 = 96.0 / 25.4;

struct Cx<'a> {
    doc: &'a FigSmithDocV1,
    geom: &'a SceneGeometry,
    items: Vec<Item>,
    /// Number of panel frames clipping the current node.
    frames: usize,
    /// Accumulated opacity of the open groups.
    opacity: f64,
    /// Zoom marks waiting for the panel frames to close, since they join separate panels.
    marks: Vec<Item>,
}

/// Lower `doc`; `geom` must be the geometry built from it (it carries expanded instances).
/// Items of an instance are tagged with the page node that produced them.
pub fn lower(doc: &FigSmithDocV1, geom: &SceneGeometry) -> DisplayList {
    if let Some(x) = &geom.expanded {
        let mut dl = lower_plain(&x.scene.doc, &x.geom);
        for id in dl.items.iter_mut().filter_map(Item::id_mut) {
            *id = x.scene.owner_of(id).clone();
        }
        return dl;
    }
    lower_plain(doc, geom)
}

fn lower_plain(doc: &FigSmithDocV1, geom: &SceneGeometry) -> DisplayList {
    let mut cx = Cx {
        doc,
        geom,
        items: Vec::new(),
        frames: 0,
        opacity: 1.0,
        marks: Vec::new(),
    };
    for layer in &doc.layers {
        if !layer.visible {
            continue;
        }
        for r in &layer.roots {
            cx.visit(r, 0);
        }
    }
    DisplayList {
        width_mm: doc.artboard.width_mm,
        height_mm: doc.artboard.height_mm,
        bleed_mm: if doc.artboard.bleed_mm.is_finite() && doc.artboard.bleed_mm > 0.0 {
            doc.artboard.bleed_mm
        } else {
            0.0
        },
        background: doc.artboard.background_hex.as_str().to_owned(),
        items: cx.items,
    }
}

fn hex(doc: &FigSmithDocV1, p: &figsmith_core::schema::Paint) -> String {
    doc.theme.resolve(p).as_str().to_owned()
}

fn to_kp(p: P) -> KPoint {
    KPoint::new(p[0] * PX_PER_MM, p[1] * PX_PER_MM)
}

/// Schema spine (mm) → bio spine (px).
fn bio_spine(s: &Spine) -> Option<BioSpine> {
    let mut segs = Vec::with_capacity(s.segments.len());
    let mut cur = s.start;
    for g in &s.segments {
        segs.push(CubicBez::new(to_kp(cur), to_kp(g.c1), to_kp(g.c2), to_kp(g.end)));
        cur = g.end;
    }
    if s.closed {
        BioSpine::closed(segs).ok()
    } else {
        BioSpine::open(segs).ok()
    }
}

fn rgb(h: &str) -> Rgb {
    Rgb::from_hex(h).unwrap_or(Rgb::new(0x23, 0x30, 0x44))
}

pub(crate) fn run_prim(r: LineRun, fill: String) -> RunPrim {
    RunPrim {
        text: r.text,
        bold: r.bold,
        italic: r.italic,
        baseline: r.baseline,
        fill,
    }
}

fn push(opacity: f64, clip: Option<Clip>, blend: Option<BlendMode>) -> Item {
    Item::Push {
        opacity,
        clip,
        blend,
    }
}

impl Cx<'_> {
    fn world(&self, nid: &Id) -> Affine {
        self.geom.world.get(nid).copied().unwrap_or(Affine::IDENTITY)
    }

    fn world_flipped(&self, nid: &Id, node: &SceneNode) -> Affine {
        let m = self.world(nid);
        if node.flip_x() || node.flip_y() {
            let b = self.geom.local.get(nid).copied().unwrap_or(BoxMm {
                x: 0.0,
                y: 0.0,
                w: 0.0,
                h: 0.0,
            });
            m.then_local(&Affine::flip_in_box(&b, node.flip_x(), node.flip_y()))
        } else {
            m
        }
    }

    fn path(&mut self, id: &Id, m: Affine, p: PathPrim) {
        if !p.segs.is_empty() {
            self.items.push(Item::Path { id: id.clone(), m, p });
        }
    }

    fn flats(&mut self, id: &Id, m: Affine, flats: Vec<Flat>) {
        for f in flats {
            match f {
                Flat::Path(fm, p) => self.path(id, m.then_local(&fm), p),
                Flat::Text(fm, t) => self.items.push(Item::Text {
                    id: id.clone(),
                    m: m.then_local(&fm),
                    t,
                }),
            }
        }
    }

    fn visit(&mut self, nid: &Id, depth: usize) {
        let Some(node) = self.doc.nodes.get(nid) else {
            return;
        };
        if !node.visible() || depth > 64 {
            return;
        }
        self.isolated(node, |cx| cx.content(nid, node, depth));
    }

    /// Paint `f` inside the node's own opacity and blend group, if it needs one.
    fn isolated(&mut self, node: &SceneNode, f: impl FnOnce(&mut Self)) {
        let (op, blend) = (node.opacity(), node.blend_mode());
        let iso = op < 1.0 || blend.is_some();
        if !iso {
            return f(self);
        }
        self.items.push(push(op, None, blend));
        let outer = self.opacity;
        self.opacity *= op;
        f(self);
        self.opacity = outer;
        self.items.push(Item::Pop);
    }

    fn content(&mut self, nid: &Id, node: &SceneNode, depth: usize) {
        match node {
            SceneNode::Group(g) => {
                let m = self.world(nid);
                if let Some(panel) = &g.panel {
                    let f = panel.frame;
                    let clip = vec![
                        m.apply([f.x, f.y]),
                        m.apply([f.x + f.w, f.y]),
                        m.apply([f.x + f.w, f.y + f.h]),
                        m.apply([f.x, f.y + f.h]),
                    ];
                    self.items.push(push(1.0, Some(Clip::Polygon(clip)), None));
                    self.frames += 1;
                }
                self.children(g, depth);
                if let Some(panel) = &g.panel {
                    self.items.push(Item::Pop);
                    self.frames -= 1;
                    if self.frames == 0 {
                        self.items.append(&mut self.marks);
                    }
                    let ink = self.doc.theme.stroke.as_str().to_owned();
                    self.items.push(Item::Text {
                        id: nid.clone(),
                        m,
                        t: TextPrim {
                            lines: vec![vec![RunPrim {
                                text: panel.letter.clone(),
                                bold: true,
                                italic: false,
                                baseline: Baseline::Normal,
                                fill: ink,
                            }]],
                            size: panel.label_pt * MM_PER_PT,
                            align: TextAlign::Left,
                            at: [
                                panel.frame.x + panel.offset_mm[0],
                                panel.frame.y + panel.offset_mm[1],
                            ],
                            style: TextStyle::default(),
                        },
                    });
                }
            }
            _ => self.leaf(nid, node),
        }
    }

    /// Children back to front. A clip child masks its siblings and paints only its strokes.
    /// When `g.boolean_op` is set and >= 2 closed vector paths/shapes exist, evaluates live curve
    /// booleans while preserving `clip_child_id` and non-path/open-path siblings (e.g. text).
    fn children(&mut self, g: &GroupNode, depth: usize) {
        if self.try_boolean_group(g, depth) {
            return;
        }
        let mask = g.clip_child_id.as_ref().and_then(|c| {
            let node = self.doc.nodes.get(c)?;
            Some((c, node, node_outline(node)?))
        });
        let Some((clip_id, clip_node, outline)) = mask else {
            for c in &g.children {
                self.visit(c, depth + 1);
            }
            return;
        };
        let clip = Clip::Path {
            segs: geom::map(&outline.segs, &self.world(clip_id)),
            evenodd: outline.evenodd,
        };
        self.items.push(push(1.0, Some(clip), None));
        for c in g.children.iter().filter(|c| *c != clip_id) {
            self.visit(c, depth + 1);
        }
        self.items.push(Item::Pop);
        if clip_node.visible() {
            let m = self.world_flipped(clip_id, clip_node);
            self.isolated(clip_node, |cx| match clip_node {
                SceneNode::Shape(n) => cx.shape(clip_id, m, n, false),
                SceneNode::VectorPath(n) => cx.vector_path(clip_id, m, n, false),
                _ => {}
            });
        }
    }

    /// Appearance stack: under-fill strokes, fill and main stroke, then the other strokes.
    fn stack(&mut self, nid: &Id, m: Affine, main: PathPrim, extra: &Option<Vec<ExtraStroke>>) {
        let strokes = |under: bool| -> Vec<PathPrim> {
            extra
                .iter()
                .flatten()
                .filter(|e| e.under_fill.unwrap_or(false) == under)
                .map(|e| PathPrim {
                    fill: None,
                    rich: None,
                    stroke: Some(Ink {
                        hex: hex(self.doc, &e.stroke),
                        alpha: e.opacity.unwrap_or(1.0),
                    }),
                    width: e.stroke_pt * MM_PER_PT,
                    dash: e.dash.clone().filter(|d| !d.is_empty()),
                    ..main.clone()
                })
                .collect()
        };
        let (under, over) = (strokes(true), strokes(false));
        for p in under {
            self.path(nid, m, p);
        }
        // A bare extra stroke leaves nothing to paint for the main element.
        if extra.is_none() || main.fill.is_some() || main.stroke.is_some() {
            self.path(nid, m, main);
        }
        for p in over {
            self.path(nid, m, p);
        }
    }

    fn emit_extra_strokes(
        &mut self,
        nid: &Id,
        m: Affine,
        base: &PathPrim,
        extra: &Option<Vec<ExtraStroke>>,
        under: bool,
    ) {
        for e in extra
            .iter()
            .flatten()
            .filter(|e| e.under_fill.unwrap_or(false) == under)
        {
            self.path(
                nid,
                m,
                PathPrim {
                    fill: None,
                    rich: None,
                    stroke: Some(Ink {
                        hex: hex(self.doc, &e.stroke),
                        alpha: e.opacity.unwrap_or(1.0),
                    }),
                    width: e.stroke_pt * MM_PER_PT,
                    dash: e.dash.clone().filter(|d| !d.is_empty()),
                    ..base.clone()
                },
            );
        }
    }

    fn emit_contact_shadow(&mut self, nid: &Id, m: Affine, node: &SceneNode, b: BoxMm, radius_mm: f64) {
        if node.shadow() || node.editorial_shader() == Some("ambient_contact") {
            let elev = (b.w.min(b.h) * 0.06).clamp(0.45, 1.8);
            let sh = ambient_contact_shadow(b, radius_mm, elev);
            for ring in sh.rings.iter().rev() {
                let mut prim = PathPrim::fill(ring.path.clone(), &ring.fill_hex);
                prim.fill = Some(Ink {
                    hex: ring.fill_hex.clone(),
                    alpha: ring.opacity,
                });
                self.path(nid, m, prim);
            }
        }
    }

    /// Emit pure-vector filter-free editorial shader AFTER node artwork (`rim_bevel` or `stipple`).
    /// Uses unified `135.0°` incident key-light angle matching `figsmith-cli/src/render.rs`.
    fn emit_shader_over(&mut self, nid: &Id, m: Affine, node: &SceneNode, b: BoxMm, radius_mm: f64) {
        match node.editorial_shader() {
            Some("rim_bevel") => {
                let bevel = directional_rim_bevel(b, radius_mm, 135.0);
                let clip = Clip::Path {
                    segs: geom::map(&bevel.clip_path, &m),
                    evenodd: false,
                };
                self.items.push(push(1.0, Some(clip), None));
                let mut hi = PathPrim::fill(bevel.highlight_crescent, &bevel.highlight_hex);
                hi.fill = Some(Ink {
                    hex: bevel.highlight_hex,
                    alpha: bevel.highlight_opacity,
                });
                hi.evenodd = true;
                self.path(nid, m, hi);
                let mut sh = PathPrim::fill(bevel.rim_shadow_crescent, &bevel.shadow_hex);
                sh.fill = Some(Ink {
                    hex: bevel.shadow_hex,
                    alpha: bevel.shadow_opacity,
                });
                sh.evenodd = true;
                self.path(nid, m, sh);
                self.items.push(Item::Pop);
            }
            Some("stipple") => {
                let min_dist = (b.w.min(b.h) * 0.08).clamp(0.45, 2.0);
                let mut field = bridson_blue_noise_stipple(b, min_dist, 0x05EE_D571);
                field.modulate_by_light(135.0, 0.08, 0.28);
                if !field.dots.is_empty() {
                    let mut segs = Vec::with_capacity(field.dots.len() * 6);
                    for dot in &field.dots {
                        segs.extend(geom::ellipse(
                            dot.x_mm,
                            dot.y_mm,
                            dot.radius_mm,
                            dot.radius_mm,
                        ));
                    }
                    let mut prim = PathPrim::fill(segs, "#2E3540");
                    prim.fill = Some(Ink {
                        hex: "#2E3540".to_owned(),
                        alpha: 0.22,
                    });
                    self.path(nid, m, prim);
                }
            }
            _ => {}
        }
    }

    fn try_boolean_group(&mut self, g: &GroupNode, depth: usize) -> bool {
        let Some(op) = g.boolean_op else {
            return false;
        };
        if g.children.len() < 2 {
            return false;
        }
        let clip_id = g.clip_child_id.as_ref();
        let mut operands: Vec<(&Id, kurbo::BezPath, &SceneNode, bool)> = Vec::new();
        let mut operand_ids: std::collections::HashSet<&Id> = std::collections::HashSet::new();
        for cid in &g.children {
            if Some(cid) == clip_id {
                continue;
            }
            let Some(child) = self.doc.nodes.get(cid) else {
                continue;
            };
            if !child.visible() {
                continue;
            }
            let Some(outline) = node_outline(child) else {
                continue;
            };
            if !outline.closed {
                continue;
            }
            // `node_outline(child)` already applied `flip_in_box`, so map by `self.world(cid)`.
            let w = self.world(cid);
            let page_segs = geom::map(&outline.segs, &w);
            operands.push((cid, segs_to_bezpath(&page_segs), child, outline.evenodd));
            operand_ids.insert(cid);
        }
        if operands.len() < 2 {
            return false;
        }
        let mut acc = operands[0].1.clone();
        let mut acc_rule = if operands[0].3 {
            figsmith_geom::FillRule::EvenOdd
        } else {
            figsmith_geom::FillRule::NonZero
        };
        for (_, bp, _, evenodd) in &operands[1..] {
            let opts = figsmith_geom::boolean::BooleanOptions {
                fill_rule_a: acc_rule,
                fill_rule_b: if *evenodd {
                    figsmith_geom::FillRule::EvenOdd
                } else {
                    figsmith_geom::FillRule::NonZero
                },
                ..figsmith_geom::boolean::BooleanOptions::default()
            };
            match figsmith_geom::boolean::boolean_op_with_options(&acc, bp, op.to_geom(), &opts) {
                Ok(next) => {
                    acc = next;
                    acc_rule = figsmith_geom::FillRule::NonZero;
                }
                Err(_) => return false,
            }
        }
        let segs = bezpath_to_segs(&acc);
        let first_op_id = operands[0].0;
        let bbox = self.geom.bounds.get(&g.id).copied().unwrap_or(BoxMm {
            x: 0.0,
            y: 0.0,
            w: 1.0,
            h: 1.0,
        });
        let (fill, rich, stroke, width) = match operands[0].2 {
            SceneNode::Shape(s) => {
                let (f, r) = self.fill(&s.fill, &s.fill_gradient, &s.fill_pattern, &bbox);
                let st = if s.stroke_pt > 0.0 {
                    s.stroke.as_ref().map(|p| Ink::solid(hex(self.doc, p)))
                } else {
                    None
                };
                (f, r, st, s.stroke_pt * MM_PER_PT)
            }
            SceneNode::VectorPath(vp) => {
                let (f, r) = self.fill(&vp.fill, &vp.fill_gradient, &vp.fill_pattern, &bbox);
                let st = if vp.stroke_pt > 0.0 {
                    vp.stroke.as_ref().map(|p| Ink::solid(hex(self.doc, p)))
                } else {
                    None
                };
                (f, r, st, vp.stroke_pt * MM_PER_PT)
            }
            _ => (None, None, None, 0.0),
        };
        let bool_prim = if segs.is_empty() {
            None
        } else {
            Some(PathPrim {
                segs,
                fill,
                rich,
                stroke,
                width,
                dash: None,
                evenodd: false,
                round: true,
                line_cap: None,
                line_join: None,
            })
        };

        let mask = clip_id.and_then(|c| {
            let node = self.doc.nodes.get(c)?;
            Some((c, node, node_outline(node)?))
        });
        if let Some((cid, _, ref outline)) = mask {
            let clip = Clip::Path {
                segs: geom::map(&outline.segs, &self.world(cid)),
                evenodd: outline.evenodd,
            };
            self.items.push(push(1.0, Some(clip), None));
        }

        let mut pending_bool = bool_prim;
        for cid in &g.children {
            if Some(cid) == clip_id {
                continue;
            }
            if cid == first_op_id {
                if let Some(prim) = pending_bool.take() {
                    self.path(&g.id, Affine::IDENTITY, prim);
                }
            } else if operand_ids.contains(cid) {
                continue;
            } else {
                self.visit(cid, depth + 1);
            }
        }

        if let Some((cid, clip_node, _)) = mask {
            self.items.push(Item::Pop);
            if clip_node.visible() {
                let m = self.world_flipped(cid, clip_node);
                self.isolated(clip_node, |cx| match clip_node {
                    SceneNode::Shape(n) => cx.shape(cid, m, n, false),
                    SceneNode::VectorPath(n) => cx.vector_path(cid, m, n, false),
                    _ => {}
                });
            }
        }
        true
    }

    fn shape(&mut self, nid: &Id, m: Affine, n: &ShapeNode, filled: bool) {
        let doc = self.doc;
        let (fill, rich) = match n.kind {
            ShapeKind::Line | ShapeKind::Bracket => (None, None),
            _ if !filled => (None, None),
            _ => self.fill(&n.fill, &n.fill_gradient, &n.fill_pattern, &BoxMm {
                x: 0.0,
                y: 0.0,
                w: n.width_mm,
                h: n.height_mm,
            }),
        };
        let sw = n.stroke_pt * MM_PER_PT;
        let dash = if let Some(d) = n.dash.as_ref().filter(|d| !d.is_empty()) {
            Some(d.clone())
        } else {
            match n.stroke_dash {
                Some(StrokeDash::Dashed) => Some(vec![3.0 * sw, 2.0 * sw]),
                Some(StrokeDash::Dotted) => Some(vec![1.0 * sw, 2.0 * sw]),
                Some(StrokeDash::Solid) | None => None,
            }
        };
        let main = PathPrim {
            segs: shape_segs(n),
            fill,
            rich,
            stroke: if n.stroke_pt > 0.0 {
                n.stroke.as_ref().map(|p| Ink::solid(hex(doc, p)))
            } else {
                None
            },
            width: sw,
            dash,
            evenodd: false,
            round: true,
            line_cap: None,
            line_join: None,
        };
        self.stack(nid, m, main, &n.extra_strokes);
    }

    /// Flat ink (an approximation when the fill is rich) and the rich fill, if any.
    fn fill(
        &self,
        flat: &Option<Paint>,
        gradient: &Option<FillGradient>,
        pattern: &Option<FillPattern>,
        b: &BoxMm,
    ) -> (Option<Ink>, Option<RichFill>) {
        match rich_fill(&self.doc.theme, gradient.as_ref(), pattern.as_ref(), b) {
            Some(r) => (Some(Ink::solid(r.flat_hex())), Some(r)),
            None => (flat.as_ref().map(|p| Ink::solid(hex(self.doc, p))), None),
        }
    }

    fn vector_path(&mut self, nid: &Id, m: Affine, n: &VectorPathNode, filled: bool) {
        if n.anchors.is_empty() {
            return;
        }
        let doc = self.doc;
        let segs = compound_path_segs(n);
        let sw = n.stroke_pt * MM_PER_PT;
        let stroke_hex = if n.stroke_pt > 0.0 {
            n.stroke.as_ref().map(|p| hex(doc, p))
        } else {
            None
        };
        let (fill, rich) = match n.local_bounds() {
            Some(b) if filled => self.fill(&n.fill, &n.fill_gradient, &n.fill_pattern, &b),
            _ => (None, None),
        };
        let dash = n.dash.as_ref().filter(|d| !d.is_empty()).cloned();
        let has_var_width = n.width_profile.as_ref().is_some_and(|w| !w.is_empty())
            || n.nib_angle_deg.is_some();
        if has_var_width {
            let extra_base = PathPrim {
                segs: segs.clone(),
                fill: None,
                rich: None,
                stroke: None,
                width: sw,
                dash: None,
                evenodd: n.is_evenodd(),
                round: true,
                line_cap: n.line_cap,
                line_join: n.line_join,
            };
            self.emit_extra_strokes(nid, m, &extra_base, &n.extra_strokes, true);
            if fill.is_some() {
                self.path(
                    nid,
                    m,
                    PathPrim {
                        segs: segs.clone(),
                        fill,
                        rich,
                        stroke: None,
                        width: 0.0,
                        dash: None,
                        evenodd: n.is_evenodd(),
                        round: true,
                        line_cap: n.line_cap,
                        line_join: n.line_join,
                    },
                );
            }
            if let Some(c) = &stroke_hex {
                let profile = match &n.width_profile {
                    Some(stops) if !stops.is_empty() => figsmith_geom::WidthProfile::new(
                        stops.iter().map(|s| s.to_geom()).collect(),
                    ),
                    _ => figsmith_geom::WidthProfile::uniform(sw),
                };
                let opts = figsmith_geom::StrokeOptions {
                    join: match n.line_join {
                        Some(PathLineJoin::Miter) => figsmith_geom::StrokeJoin::Miter,
                        Some(PathLineJoin::Bevel) => figsmith_geom::StrokeJoin::Bevel,
                        _ => figsmith_geom::StrokeJoin::Round,
                    },
                    cap: match n.line_cap {
                        Some(PathLineCap::Butt) => figsmith_geom::StrokeCap::Butt,
                        Some(PathLineCap::Square) => figsmith_geom::StrokeCap::Square,
                        _ => figsmith_geom::StrokeCap::Round,
                    },
                    nib_angle_deg: n.nib_angle_deg,
                    ..figsmith_geom::StrokeOptions::default()
                };
                let mut expanded_any = false;
                if let Ok(prof) = profile {
                    for (anchors, closed) in n.contours() {
                        let bp = segs_to_bezpath(&vector_path_segs(anchors, closed));
                        if let Ok(exp) =
                            figsmith_geom::width::expand_stroke_with_profile(&bp, &prof, &opts)
                        {
                            let esegs = bezpath_to_segs(&exp);
                            if !esegs.is_empty() {
                                self.path(nid, m, PathPrim::fill(esegs, c));
                                expanded_any = true;
                            }
                        }
                    }
                }
                if !expanded_any {
                    self.path(nid, m, PathPrim::stroke(segs, c, sw));
                }
            }
            self.emit_extra_strokes(nid, m, &extra_base, &n.extra_strokes, false);
        } else {
            let main = PathPrim {
                segs,
                fill,
                rich,
                stroke: stroke_hex.as_ref().map(|c| Ink::solid(c.clone())),
                width: sw,
                dash,
                evenodd: n.is_evenodd(),
                round: true,
                line_cap: n.line_cap,
                line_join: n.line_join,
            };
            self.stack(nid, m, main, &n.extra_strokes);
        }
        if filled && !n.closed && n.anchors.len() >= 2 {
            if let Some(color) = stroke_hex {
                let scale = geom::affine_scale(&m);
                let eff_sw = sw * scale;
                let marker_scale = (eff_sw * 3.2).max(1.2);
                if let Some(marker) = n.marker_start.filter(|mk| *mk != StrokeMarker::None)
                {
                    let a0 = &n.anchors[0];
                    let a1 = &n.anchors[1];
                    let tip = m.apply([a0.x, a0.y]);
                    let from_local = match (a0.out_x, a0.out_y) {
                        (Some(ox), Some(oy)) if (ox - a0.x).hypot(oy - a0.y) > 1e-4 => {
                            [ox, oy]
                        }
                        _ => match (a1.in_x, a1.in_y) {
                            (Some(ix), Some(iy))
                                if (ix - a0.x).hypot(iy - a0.y) > 1e-4 =>
                            {
                                [ix, iy]
                            }
                            _ => [a1.x, a1.y],
                        },
                    };
                    let from = m.apply(from_local);
                    self.stroke_marker(nid, marker, (from, tip), (marker_scale, eff_sw), &color);
                }
                if let Some(marker) = n.marker_end.filter(|mk| *mk != StrokeMarker::None) {
                    let last = &n.anchors[n.anchors.len() - 1];
                    let prev = &n.anchors[n.anchors.len() - 2];
                    let tip = m.apply([last.x, last.y]);
                    let from_local = match (last.in_x, last.in_y) {
                        (Some(ix), Some(iy))
                            if (ix - last.x).hypot(iy - last.y) > 1e-4 =>
                        {
                            [ix, iy]
                        }
                        _ => match (prev.out_x, prev.out_y) {
                            (Some(ox), Some(oy))
                                if (ox - last.x).hypot(oy - last.y) > 1e-4 =>
                            {
                                [ox, oy]
                            }
                            _ => [prev.x, prev.y],
                        },
                    };
                    let from = m.apply(from_local);
                    self.stroke_marker(nid, marker, (from, tip), (marker_scale, eff_sw), &color);
                }
            }
        }
    }

    fn linked_panel(&mut self, nid: &Id, m: Affine, n: &LinkedPanelNode) {
        let doc = self.doc;
        let media = doc
            .provenance
            .get(&n.source_id)
            .and_then(|s| s.current())
            .map(|e| (e.media.sha256.clone(), e.media.mime, e.media.native_px));
        let at = crop_placement(n.crop_rect.as_ref(), n.width_mm, n.height_mm);
        let clip = panel_clip(n).map(|segs| Clip::Path {
            segs: geom::map(&segs, &m),
            evenodd: false,
        });
        let clipped = clip.is_some();
        if clipped {
            self.items.push(push(1.0, clip, None));
        }
        self.items.push(Item::Image {
            id: nid.clone(),
            m: if n.crop_rect.is_some() {
                m.then_local(&Affine::translate(at.x, at.y))
            } else {
                m
            },
            w: at.w,
            h: at.h,
            media,
        });
        if clipped {
            self.items.push(Item::Pop);
        }
        let Some(zoom) = &n.zoom_source else { return };
        let Some(SceneNode::LinkedPanel(src)) = doc.nodes.get(&zoom.panel_id) else {
            return;
        };
        let marks = zoom_marks(zoom, src, &self.world(&zoom.panel_id), n, &m);
        let ink = zoom
            .stroke
            .as_ref()
            .map_or_else(|| doc.theme.stroke.as_str().to_owned(), |p| hex(doc, p));
        let width = zoom.stroke_pt.unwrap_or(0.75) * MM_PER_PT * m.mean_scale();
        let mut out: Vec<Item> = [marks.source_box, marks.border]
            .into_iter()
            .chain(marks.callouts.iter().map(|[a, b]| geom::line(*a, *b)))
            .map(|segs| Item::Path {
                id: nid.clone(),
                m: Affine::IDENTITY,
                p: PathPrim::stroke(segs, &ink, width),
            })
            .collect();
        if self.frames == 0 {
            self.items.append(&mut out);
            return;
        }
        if self.opacity < 1.0 {
            out.insert(0, push(self.opacity, None, None));
            out.push(Item::Pop);
        }
        self.marks.append(&mut out);
    }

    fn text(&mut self, nid: &Id, m: Affine, n: &TextNode) {
        let guide = self.geom.guide_path(self.doc, n);
        let lines = match (&guide, self.geom.text_lines.get(nid)) {
            // Text on a path is a single run of glyphs.
            (Some(_), _) => vec![path_runs(n)],
            (None, Some(l)) => l.clone(),
            (None, None) => explicit_lines(n),
        };
        // The guide lives in page space, so the text does too.
        let (m, k) = match guide {
            Some(_) => (Affine::IDENTITY, m.mean_scale()),
            None => (m, 1.0),
        };
        let lines = lines
            .into_iter()
            .map(|l| {
                l.into_iter()
                    .map(|r| {
                        let fill = hex(self.doc, &r.ink);
                        run_prim(r, fill)
                    })
                    .collect()
            })
            .collect();
        self.items.push(Item::Text {
            id: nid.clone(),
            m,
            t: TextPrim {
                lines,
                size: n.font_pt * MM_PER_PT * k,
                align: n.align,
                at: [0.0, 0.0],
                style: TextStyle {
                    family: n.font_family.clone(),
                    line_height: n.line_height_em(),
                    spacing: n.letter_spacing(),
                    halo: n.halo().map(|(hex, w)| (hex.to_owned(), w * k)),
                    path: guide.map(|g| (g, n.path_offset.unwrap_or(0.0))),
                    outlined: n.outlined.unwrap_or(false),
                },
            },
        });
    }

    fn leaf(&mut self, nid: &Id, node: &SceneNode) {
        let doc = self.doc;
        let m = self.world(nid);
        match node {
            SceneNode::Icon(n) => {
                let h = icon_height(doc, &n.icon_id, n.width_mm);
                let icon_local = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: n.width_mm,
                    h,
                };
                self.emit_contact_shadow(nid, m, node, icon_local, 1.0);
                let credit = doc.attribution.get(&n.icon_id);
                let digest = credit.map(|c| match n.style {
                    IconStyle::Studio => c.sha256_norm.clone(),
                    IconStyle::Original => c.sha256_verbatim.clone(),
                });
                let recolor = match credit {
                    Some(c)
                        if n.style == IconStyle::Studio
                            && c.normalization_tier != NormalizationTier::PreserveVerbatimSanitized =>
                    {
                        Some(recolor_spec(&doc.theme, &n.overrides))
                    }
                    _ => None,
                };
                self.items.push(Item::Icon {
                    id: nid.clone(),
                    m,
                    w: n.width_mm,
                    h,
                    digest,
                    recolor,
                });
                self.emit_shader_over(nid, m, node, icon_local, 1.0);
            }
            SceneNode::Membrane(n) => {
                let head = hex(doc, &n.head);
                let tail = hex(doc, &n.tail);
                if let Some(sp) = bio_spine(&n.spine) {
                    let k = PX_PER_MM;
                    let params = MembraneParams {
                        half_thickness: k * n.thickness_mm / 2.0,
                        head_radius: k * n.head_radius_mm,
                        pitch_factor: (n.spacing_mm / (2.0 * n.head_radius_mm)).max(1.0),
                        tail_sway: 0.28,
                        unsaturated_fraction: 0.0,
                        seed: 0x05EE_DB10,
                        lumen_fill: true,
                        core_band: true,
                        specular: false,
                        tails: true,
                    };
                    let len = sp.length();
                    let docks: Vec<DockInterval> = n
                        .docks
                        .iter()
                        .map(|d| DockInterval::centered(d.t * len, d.gap_mm * k))
                        .collect();
                    let theme = BioTheme {
                        fill_primary: rgb(&head),
                        fill_secondary: rgb(&head),
                        stroke: rgb(&tail),
                        ..BioTheme::default()
                    };
                    if let Ok(b) = build_bilayer(&sp, &params, &docks) {
                        let mut flats = Vec::new();
                        bioflat::flatten(&b.to_group(&theme), Affine::scale(1.0 / k), &mut flats);
                        self.flats(nid, m, flats);
                    }
                }
            }
            SceneNode::Dna(n) => {
                if let Some(sp) = bio_spine(&n.spine) {
                    let k = PX_PER_MM;
                    let amp = k * n.amplitude_mm;
                    let params = DnaParams {
                        amplitude: amp,
                        pitch: k * n.pitch_mm,
                        phase0: 0.0,
                        groove_offset: n.phase_deg.to_radians(),
                        ribbon_width: (0.35 * amp).min(4.2),
                        bp_per_turn: n.bp_per_turn,
                        sequence: None,
                        rung_palette: RungPalette::Harmonized,
                        halo: true,
                        rungs: n.rungs,
                    };
                    let theme = BioTheme {
                        fill_primary: rgb(&hex(doc, &n.strands[0])),
                        fill_secondary: rgb(&hex(doc, &n.strands[1])),
                        stroke: rgb(doc.theme.stroke.as_str()),
                        canvas: rgb(doc.artboard.background_hex.as_str()),
                        ..BioTheme::default()
                    };
                    if let Ok(h) = build_bdna(&sp, &params) {
                        let mut flats = Vec::new();
                        bioflat::flatten(&h.to_group(&theme), Affine::scale(1.0 / k), &mut flats);
                        self.flats(nid, m, flats);
                    }
                }
            }
            SceneNode::ParametricProtein(prot) => {
                let m = self.world_flipped(nid, node);
                let lb = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: prot.width_mm,
                    h: prot.height_mm,
                };
                self.emit_contact_shadow(nid, m, node, lb, 1.5);
                if let Ok(spec) = prot.to_protein_spec() {
                    if let Ok(proj) = figsmith_bio::protein::project_protein(
                        &spec,
                        prot.width_mm,
                        prot.height_mm,
                    ) {
                        for shape in &proj.paths {
                            let segs = bezpath_to_segs(&shape.path);
                            if segs.is_empty() {
                                continue;
                            }
                            let fill = shape.fill.as_ref().map(|hex| Ink {
                                hex: hex.clone(),
                                alpha: shape.fill_opacity,
                            });
                            let stroke = if shape.stroke_width_mm > 0.0 {
                                shape.stroke.as_ref().map(|hex| Ink::solid(hex.clone()))
                            } else {
                                None
                            };
                            self.path(
                                nid,
                                m,
                                PathPrim {
                                    segs,
                                    fill,
                                    rich: None,
                                    stroke,
                                    width: shape.stroke_width_mm,
                                    dash: None,
                                    evenodd: false,
                                    round: true,
                                    line_cap: Some(PathLineCap::Round),
                                    line_join: Some(PathLineJoin::Round),
                                },
                            );
                        }
                    }
                }
                self.emit_shader_over(nid, m, node, lb, 1.5);
            }
            SceneNode::DataPlot(plot) => {
                let m = self.world_flipped(nid, node);
                let lb = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: plot.width_mm,
                    h: plot.height_mm,
                };
                self.emit_contact_shadow(nid, m, node, lb, 1.0);
                let scene = figsmith_core::data_plot::build_plot_scene(plot);
                for p in scene.paths {
                    if p.segs.is_empty() {
                        continue;
                    }
                    let fill = p.fill.map(|hex| Ink {
                        hex,
                        alpha: p.fill_opacity.clamp(0.0, 1.0),
                    });
                    let stroke = if p.stroke_width_mm > 0.0 {
                        p.stroke.map(|hex| Ink {
                            hex,
                            alpha: p.stroke_opacity.clamp(0.0, 1.0),
                        })
                    } else {
                        None
                    };
                    self.path(
                        nid,
                        m,
                        PathPrim {
                            segs: p.segs,
                            fill,
                            rich: None,
                            stroke,
                            width: p.stroke_width_mm,
                            dash: p.dash,
                            evenodd: false,
                            round: false,
                            line_cap: p.line_cap,
                            line_join: p.line_join,
                        },
                    );
                }
                for t in scene.texts {
                    let (tm, at) = if t.rotate_deg.abs() > 1e-6 {
                        (
                            m.then_local(&Affine::translate(t.x_mm, t.y_mm))
                                .then_local(&Affine::rotate_deg(t.rotate_deg)),
                            [0.0, 0.0],
                        )
                    } else {
                        (m, [t.x_mm, t.y_mm])
                    };
                    self.items.push(Item::Text {
                        id: nid.clone(),
                        m: tm,
                        t: TextPrim {
                            lines: vec![vec![RunPrim {
                                text: t.text,
                                bold: t.bold,
                                italic: false,
                                baseline: Baseline::Normal,
                                fill: t.fill,
                            }]],
                            size: t.font_pt * MM_PER_PT,
                            align: t.align,
                            at,
                            style: TextStyle::default(),
                        },
                    });
                }
                self.emit_shader_over(nid, m, node, lb, 1.0);
            }
            SceneNode::Microplate(n) => self.plate(nid, m, n),
            SceneNode::Labware(n) => {
                let liquid = hex(doc, &n.liquid);
                let ink = doc.theme.stroke.as_str().to_owned();
                for p in labware(n.kind, n.width_mm, n.height_mm, n.fraction, &liquid, &ink) {
                    self.path(nid, m, p);
                }
            }
            SceneNode::Shape(n) => {
                let m = self.world_flipped(nid, node);
                let lb = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: n.width_mm,
                    h: n.height_mm,
                };
                let r = match n.kind {
                    ShapeKind::Ellipse => n.width_mm.min(n.height_mm) / 2.0,
                    _ => n.corner_radius_mm.unwrap_or(n.radius_mm),
                };
                self.emit_contact_shadow(nid, m, node, lb, r);
                self.shape(nid, m, n, true);
                self.emit_shader_over(nid, m, node, lb, r);
            }
            SceneNode::VectorPath(n) => {
                let m = self.world_flipped(nid, node);
                let lb_opt = n.local_bounds();
                if let Some(lb) = lb_opt {
                    self.emit_contact_shadow(nid, m, node, lb, 0.5);
                }
                self.vector_path(nid, m, n, true);
                if let Some(lb) = lb_opt {
                    self.emit_shader_over(nid, m, node, lb, 0.5);
                }
            }
            SceneNode::Text(n) => self.text(nid, m, n),
            SceneNode::LinkedPanel(n) => {
                let lp_local = BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: n.width_mm,
                    h: n.height_mm,
                };
                self.emit_contact_shadow(nid, m, node, lp_local, n.clip_radius_mm.unwrap_or(0.0));
                self.linked_panel(nid, m, n);
            }
            SceneNode::Connector(c) => self.connector(nid, c),
            SceneNode::ScaleBar(b) => {
                let Some(lb) = scale_bar_local_box(doc, b) else {
                    return;
                };
                let pm = self.world(&b.panel_id);
                let ink = hex(doc, &b.ink);
                let sw = b.stroke_pt * MM_PER_PT;
                let y = lb.y + sw / 2.0;
                let mut p = PathPrim::stroke(geom::line([lb.x, y], [lb.x + lb.w, y]), &ink, sw);
                p.round = false;
                self.path(nid, pm, p);
                let (value, suffix) = match b.unit {
                    ScaleUnit::Nm => (b.length_um * 1000.0, "nm"),
                    ScaleUnit::Um => (b.length_um, "\u{b5}m"),
                    ScaleUnit::Mm => (b.length_um / 1000.0, "mm"),
                };
                let size = b.font_pt * MM_PER_PT;
                self.items.push(Item::Text {
                    id: nid.clone(),
                    m: pm,
                    t: TextPrim {
                        lines: vec![vec![RunPrim {
                            text: format!("{} {suffix}", geom::num(value)),
                            bold: false,
                            italic: false,
                            baseline: Baseline::Normal,
                            fill: ink,
                        }]],
                        size,
                        align: TextAlign::Center,
                        at: [lb.x + lb.w / 2.0, lb.y + sw + 0.905 * size],
                        style: TextStyle::default(),
                    },
                });
            }
            SceneNode::Group(_) => {}
        }
    }

    fn plate(&mut self, nid: &Id, m: Affine, n: &figsmith_core::schema::MicroplateNode) {
        let doc = self.doc;
        let Some(fmt) = PlateFormat::from_well_count(n.format as usize) else {
            return;
        };
        let s = n.width_mm / 127.76;
        let h = n.width_mm / PLATE_ASPECT;
        let ink = doc.theme.stroke.as_str().to_owned();
        let sw = 0.35 * MM_PER_PT.max(s * 0.25);
        self.path(
            nid,
            m,
            PathPrim::fill_stroke(geom::rounded_rect(0.0, 0.0, n.width_mm, h, 3.0 * s), "#F8FAFC", &ink, sw),
        );
        let r = fmt.well_size_mm() * s / 2.0;
        let cols = fmt.cols();
        for (i, w) in n.wells.iter().enumerate() {
            let (row, col) = (i / cols, i % cols);
            let (cx, cy) = fmt.well_center_mm(row, col);
            let (cx, cy) = (cx * s, cy * s);
            let outline = if fmt.square_wells() {
                geom::rect(cx - r, cy - r, 2.0 * r, 2.0 * r)
            } else {
                geom::ellipse(cx, cy, r, r)
            };
            let fill = match w.status {
                WellStatus::Ok => Some(
                    w.fill
                        .as_ref()
                        .map(|p| hex(doc, p))
                        .unwrap_or_else(|| doc.theme.slots[0].as_str().to_owned()),
                ),
                WellStatus::Missing => None,
                WellStatus::Overflow | WellStatus::Undetermined => Some("#FFFFFF".to_owned()),
            };
            let wsw = (0.25 * MM_PER_PT).max(r * 0.08);
            self.path(
                nid,
                m,
                PathPrim {
                    segs: outline,
                    fill: fill.map(Ink::solid),
                    rich: None,
                    stroke: Some(Ink::solid(ink.clone())),
                    width: wsw,
                    dash: None,
                    evenodd: false,
                    round: true,
                    line_cap: None,
                    line_join: None,
                },
            );
            let d = r * 0.62;
            match w.status {
                WellStatus::Overflow => {
                    let mut segs = Vec::new();
                    for k in [-0.5, 0.0, 0.5] {
                        let o = k * r;
                        segs.extend(geom::line([cx - d + o, cy + d + o], [cx + d + o, cy - d + o]));
                    }
                    self.path(nid, m, PathPrim::stroke(segs, &ink, wsw));
                }
                WellStatus::Undetermined => {
                    let mut segs = geom::line([cx - d, cy - d], [cx + d, cy + d]);
                    segs.extend(geom::line([cx - d, cy + d], [cx + d, cy - d]));
                    self.path(nid, m, PathPrim::stroke(segs, &ink, wsw));
                }
                _ => {}
            }
        }
    }

    fn stroke_marker(
        &mut self,
        nid: &Id,
        marker: StrokeMarker,
        endpoints: (P, P),
        sizing: (f64, f64),
        color: &str,
    ) {
        let (from, tip) = endpoints;
        let (size_mm, stroke_mm) = sizing;
        let dir = unit([tip[0] - from[0], tip[1] - from[1]]);
        let nrm = [-dir[1], dir[0]];
        match marker {
            StrokeMarker::None => {}
            StrokeMarker::Arrow => {
                let len = size_mm * 1.4;
                let hw = size_mm * 0.45;
                let base = [tip[0] - dir[0] * len, tip[1] - dir[1] * len];
                let segs = geom::polyline(
                    &[
                        tip,
                        [base[0] + nrm[0] * hw, base[1] + nrm[1] * hw],
                        [base[0] - nrm[0] * hw, base[1] - nrm[1] * hw],
                    ],
                    true,
                );
                self.path(nid, Affine::IDENTITY, PathPrim::fill(segs, color));
            }
            StrokeMarker::Tbar => {
                let h = size_mm * 0.575;
                let segs = geom::line(
                    [tip[0] - nrm[0] * h, tip[1] - nrm[1] * h],
                    [tip[0] + nrm[0] * h, tip[1] + nrm[1] * h],
                );
                let sw = stroke_mm.max(0.75 * MM_PER_PT);
                self.path(nid, Affine::IDENTITY, PathPrim::stroke(segs, color, sw));
            }
            StrokeMarker::Circle => {
                let r = size_mm * 0.45;
                self.path(
                    nid,
                    Affine::IDENTITY,
                    PathPrim::fill(geom::ellipse(tip[0], tip[1], r, r), color),
                );
            }
            StrokeMarker::Diamond => {
                let len = size_mm * 1.3;
                let hw = size_mm * 0.4;
                let mid = [tip[0] - dir[0] * (len * 0.5), tip[1] - dir[1] * (len * 0.5)];
                let back = [tip[0] - dir[0] * len, tip[1] - dir[1] * len];
                let segs = geom::polyline(
                    &[
                        tip,
                        [mid[0] + nrm[0] * hw, mid[1] + nrm[1] * hw],
                        back,
                        [mid[0] - nrm[0] * hw, mid[1] - nrm[1] * hw],
                    ],
                    true,
                );
                self.path(nid, Affine::IDENTITY, PathPrim::fill(segs, color));
            }
        }
    }

    fn connector(&mut self, nid: &Id, c: &figsmith_core::schema::ConnectorNode) {
        let Some(route) = self.geom.routes.get(nid) else {
            return;
        };
        if route.len() < 2 {
            return;
        }
        // Stroke is nominal pt in the parent frame; routes are already world mm.
        let parent_scale = self
            .doc
            .nodes
            .values()
            .find_map(|n| match n {
                SceneNode::Group(g) if g.children.contains(nid) => {
                    Some(geom::affine_scale(&self.world(n.id())))
                }
                _ => None,
            })
            .unwrap_or(1.0);
        let sw = c.stroke_pt * MM_PER_PT * parent_scale;
        let ink = hex(self.doc, &c.stroke);
        let segs = if let Some(rp) = self.geom.route_paths.get(nid) {
            rp.clone()
        } else if c.route == Route::Curve && route.len() == 4 {
            vec![Seg::M(route[0]), Seg::C(route[1], route[2], route[3])]
        } else {
            geom::polyline(route, false)
        };
        let mut shaft = PathPrim::stroke(segs, &ink, sw);
        if c.kind == ConnectorKind::Transport {
            shaft.dash = Some(vec![3.0 * sw, 2.0 * sw]);
        }
        self.path(nid, Affine::IDENTITY, shaft);
        let n = route.len();
        let end_dir = unit([route[n - 1][0] - route[n - 2][0], route[n - 1][1] - route[n - 2][1]]);
        let start_dir = unit([route[0][0] - route[1][0], route[0][1] - route[1][1]]);
        let tip = (4.0 * sw).max(1.2);
        let mut heads = Vec::new();
        match c.kind {
            ConnectorKind::Activation | ConnectorKind::Transport => {
                heads.push(arrow(route[n - 1], end_dir, tip))
            }
            ConnectorKind::Bidirectional => {
                heads.push(arrow(route[n - 1], end_dir, tip));
                heads.push(arrow(route[0], start_dir, tip));
            }
            ConnectorKind::Inhibition => {
                let nrm = [-end_dir[1], end_dir[0]];
                let e = route[n - 1];
                let h = tip * 0.6;
                self.path(
                    nid,
                    Affine::IDENTITY,
                    PathPrim::stroke(
                        geom::line([e[0] - nrm[0] * h, e[1] - nrm[1] * h], [e[0] + nrm[0] * h, e[1] + nrm[1] * h]),
                        &ink,
                        sw * 1.5,
                    ),
                );
            }
            ConnectorKind::Catalysis => {
                let r = tip * 0.4;
                let e = route[n - 1];
                let cpt = [e[0] - end_dir[0] * r, e[1] - end_dir[1] * r];
                self.path(
                    nid,
                    Affine::IDENTITY,
                    PathPrim::fill_stroke(geom::ellipse(cpt[0], cpt[1], r, r), "#FFFFFF", &ink, sw),
                );
            }
            ConnectorKind::Binding => {}
            ConnectorKind::Stimulation => {
                self.path(
                    nid,
                    Affine::IDENTITY,
                    PathPrim::fill_stroke(arrow(route[n - 1], end_dir, tip), "#FFFFFF", &ink, sw),
                );
            }
            ConnectorKind::Modulation => {
                self.path(
                    nid,
                    Affine::IDENTITY,
                    PathPrim::fill_stroke(diamond(route[n - 1], end_dir, tip), "#FFFFFF", &ink, sw),
                );
            }
            ConnectorKind::NecessaryStimulation => {
                let nrm = [-end_dir[1], end_dir[0]];
                let e = route[n - 1];
                let bar_c = [e[0] - end_dir[0] * (tip * 1.35), e[1] - end_dir[1] * (tip * 1.35)];
                let h = tip * 0.55;
                self.path(
                    nid,
                    Affine::IDENTITY,
                    PathPrim::stroke(
                        geom::line(
                            [bar_c[0] - nrm[0] * h, bar_c[1] - nrm[1] * h],
                            [bar_c[0] + nrm[0] * h, bar_c[1] + nrm[1] * h],
                        ),
                        &ink,
                        sw * 1.3,
                    ),
                );
                self.path(
                    nid,
                    Affine::IDENTITY,
                    PathPrim::fill_stroke(arrow(e, end_dir, tip), "#FFFFFF", &ink, sw),
                );
            }
        }
        for h in heads {
            self.path(nid, Affine::IDENTITY, PathPrim::fill(h, &ink));
        }
        if let Some(badge) = c.badge.as_deref().map(str::trim).filter(|s| !s.is_empty()) {
            let mid = route_midpoint(c.route, route);
            let font_mm = 6.5 * MM_PER_PT * parent_scale;
            let text_w = badge.chars().count() as f64 * 0.6 * font_mm;
            let pw = text_w + 2.0 * parent_scale;
            let ph = font_mm * 1.45;
            self.path(
                nid,
                Affine::IDENTITY,
                PathPrim::fill_stroke(
                    geom::rounded_rect(mid[0] - pw / 2.0, mid[1] - ph / 2.0, pw, ph, ph / 2.0),
                    "#FFFFFF",
                    &ink,
                    sw * 0.8,
                ),
            );
            self.items.push(Item::Text {
                id: nid.clone(),
                m: Affine::IDENTITY,
                t: TextPrim {
                    lines: vec![vec![RunPrim {
                        text: badge.to_owned(),
                        bold: true,
                        italic: false,
                        baseline: Baseline::Normal,
                        fill: ink,
                    }]],
                    size: font_mm,
                    align: TextAlign::Center,
                    at: [mid[0], mid[1] + font_mm * 0.35],
                    style: TextStyle::default(),
                },
            });
        }
    }
}

fn route_midpoint(route_kind: Route, pts: &[P]) -> P {
    if route_kind == Route::Curve && pts.len() == 4 {
        return cubic_point(pts[0], pts[1], pts[2], pts[3], 0.5);
    }
    let mut total = 0.0;
    for w in pts.windows(2) {
        total += ((w[1][0] - w[0][0]).powi(2) + (w[1][1] - w[0][1]).powi(2)).sqrt();
    }
    let half = total / 2.0;
    let mut acc = 0.0;
    for w in pts.windows(2) {
        let seg = ((w[1][0] - w[0][0]).powi(2) + (w[1][1] - w[0][1]).powi(2)).sqrt();
        if acc + seg >= half && seg > 1e-12 {
            let t = (half - acc) / seg;
            return [w[0][0] + t * (w[1][0] - w[0][0]), w[0][1] + t * (w[1][1] - w[0][1])];
        }
        acc += seg;
    }
    pts[pts.len() / 2]
}

fn diamond(tip: P, dir: P, len: f64) -> Vec<Seg> {
    let nrm = [-dir[1], dir[0]];
    let mid = [tip[0] - dir[0] * (len * 0.5), tip[1] - dir[1] * (len * 0.5)];
    let back = [tip[0] - dir[0] * len, tip[1] - dir[1] * len];
    let hw = len * 0.42;
    geom::polyline(
        &[
            tip,
            [mid[0] + nrm[0] * hw, mid[1] + nrm[1] * hw],
            back,
            [mid[0] - nrm[0] * hw, mid[1] - nrm[1] * hw],
        ],
        true,
    )
}

fn unit(v: P) -> P {
    let l = (v[0] * v[0] + v[1] * v[1]).sqrt();
    if l < 1e-12 {
        [1.0, 0.0]
    } else {
        [v[0] / l, v[1] / l]
    }
}

fn arrow(tip: P, dir: P, len: f64) -> Vec<Seg> {
    let nrm = [-dir[1], dir[0]];
    let base = [tip[0] - dir[0] * len, tip[1] - dir[1] * len];
    let hw = len * 0.45;
    geom::polyline(
        &[
            tip,
            [base[0] + nrm[0] * hw, base[1] + nrm[1] * hw],
            [base[0] - nrm[0] * hw, base[1] - nrm[1] * hw],
        ],
        true,
    )
}

/// Generic labware silhouettes in the local box `(0,0,w,h)` (§7 #12: generic only).
fn labware(kind: LabwareKind, w: f64, h: f64, fraction: f64, liquid: &str, ink: &str) -> Vec<PathPrim> {
    let sw = (0.5 * MM_PER_PT).max(w.min(h) * 0.02);
    let f = fraction.clamp(0.0, 1.0);
    // Inner half-width profile as (y fraction, half-width fraction), top to bottom.
    let profile: &[(f64, f64)] = match kind {
        LabwareKind::Tube => &[(0.0, 0.5), (0.62, 0.46), (0.94, 0.12), (1.0, 0.06)],
        LabwareKind::Flask => &[(0.0, 0.16), (0.28, 0.16), (0.92, 0.5), (1.0, 0.48)],
        LabwareKind::Beaker => &[(0.0, 0.5), (1.0, 0.46)],
        LabwareKind::Dish => &[(0.0, 0.5), (1.0, 0.5)],
        LabwareKind::Syringe => &[(0.0, 0.3), (0.86, 0.3), (0.9, 0.06), (1.0, 0.04)],
    };
    let hw = |yf: f64| -> f64 {
        for win in profile.windows(2) {
            let ((y0, a), (y1, b)) = (win[0], win[1]);
            if yf >= y0 && yf <= y1 {
                let t = if y1 > y0 { (yf - y0) / (y1 - y0) } else { 0.0 };
                return a + t * (b - a);
            }
        }
        profile.last().map(|p| p.1).unwrap_or(0.5)
    };
    let cx = w / 2.0;
    let outline = |y0: f64| -> Vec<P> {
        let mut ys: Vec<f64> = vec![y0];
        ys.extend(profile.iter().map(|p| p.0).filter(|y| *y > y0));
        let mut left: Vec<P> = ys.iter().map(|y| [cx - hw(*y) * w, y * h]).collect();
        let right: Vec<P> = ys.iter().rev().map(|y| [cx + hw(*y) * w, y * h]).collect();
        left.extend(right);
        left
    };
    let mut out = Vec::new();
    let (liquid_top, travel) = match kind {
        // Syringe: fraction is plunger travel; liquid fills the barrel below the plunger.
        LabwareKind::Syringe => (0.86 * f, true),
        LabwareKind::Dish => (1.0 - 0.8 * f, false),
        _ => ((1.0 - f).max(0.0), false),
    };
    if f > 0.0 {
        let mut fill = PathPrim::fill(geom::polyline(&outline(liquid_top), true), liquid);
        fill.fill = Some(Ink {
            hex: liquid.to_owned(),
            alpha: 0.85,
        });
        out.push(fill);
    }
    let body = outline(0.0);
    let mut glass = PathPrim::stroke(geom::polyline(&body, kind != LabwareKind::Beaker && kind != LabwareKind::Flask), ink, sw);
    glass.fill = None;
    out.push(glass);
    if travel {
        let y = liquid_top * h;
        let mut rod = geom::line([cx - 0.28 * w, y], [cx + 0.28 * w, y]);
        rod.extend(geom::line([cx, y], [cx, -0.12 * h]));
        rod.extend(geom::line([cx - 0.2 * w, -0.12 * h], [cx + 0.2 * w, -0.12 * h]));
        out.push(PathPrim::stroke(rod, ink, sw * 1.4));
    }
    out
}
