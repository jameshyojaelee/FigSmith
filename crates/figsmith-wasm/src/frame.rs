//! Display list → §5 `Frame` (Canvas2D layer): culled world-mm paths, isolated push/pop,
//! content-addressed sprite and 256 px raster tile keys, ports and text baselines.

use std::collections::{BTreeMap, BTreeSet};

use figsmith_core::canon::to_canonical_bytes;
use figsmith_core::schema::{cubic_point, BoxMm, FigSmithDocV1, HashHex, Id, Mime, SceneNode, MM_PER_PT};
use figsmith_core::sha256_hex;
use figsmith_core::spatial::{node_ports, Affine, SceneGeometry, SpatialIndex};
use serde_json::{json, Value};

use crate::display::{Clip, DisplayList, Item, PathPrim};
use crate::geom::{self, affine_rotation_deg, affine_scale, Seg};
use crate::recolor::RecolorSpec;
use crate::rpc::{BaselineOut, Camera, Draw, Frame, PortOut, WorldBox};

/// Tile edge in source pixels (§5.2).
pub const TILE_PX: u32 = 256;

/// What a sprite key decodes to.
#[derive(Debug, Clone, PartialEq)]
pub enum SpriteSrc {
    Icon {
        digest: HashHex,
        recolor: Option<RecolorSpec>,
    },
    Media {
        digest: HashHex,
    },
}

/// What a tile key decodes to.
#[derive(Debug, Clone, PartialEq)]
pub struct TileSrc {
    pub digest: HashHex,
    pub level: u32,
    pub x: u32,
    pub y: u32,
}

/// Keys advertised by frames of the current cache epoch (decode only advertised keys).
#[derive(Debug, Default, Clone)]
pub struct Registry {
    pub sprites: BTreeMap<String, SpriteSrc>,
    pub tiles: BTreeMap<String, TileSrc>,
}

/// Glyph outliner (present only when fonts are loaded).
pub trait Outliner {
    fn outline(&self, t: &crate::display::TextPrim) -> Vec<(Vec<Seg>, String)>;
}

pub fn content_key(parts: &Value) -> String {
    sha256_hex(&to_canonical_bytes(parts).unwrap_or_default())
}

fn palette_hash(r: &Option<RecolorSpec>) -> String {
    match r {
        Some(spec) => content_key(&serde_json::to_value(spec).unwrap_or(Value::Null)),
        None => content_key(&json!("original")),
    }
}

/// Next power of two of the longest on-screen backing edge, clamped to 64..1024.
pub fn lod_for(px: f64) -> u32 {
    let px = if px.is_finite() { px.max(1.0) } else { 1.0 };
    let mut l = 64u32;
    while (l as f64) < px && l < 1024 {
        l *= 2;
    }
    l
}

fn cmd(s: &Seg) -> Value {
    match s {
        Seg::M(p) => json!(["M", p[0], p[1]]),
        Seg::L(p) => json!(["L", p[0], p[1]]),
        Seg::C(a, b, c) => json!(["C", a[0], a[1], b[0], b[1], c[0], c[1]]),
        Seg::Z => json!(["Z"]),
    }
}

fn wbox(m: &Affine, w: f64, h: f64) -> WorldBox {
    let tl = m.apply([0.0, 0.0]);
    let s = affine_scale(m);
    WorldBox {
        x: tl[0],
        y: tl[1],
        w: w * s,
        h: h * s,
    }
}

fn path_draws(out: &mut Vec<Draw>, id: &Id, m: &Affine, p: &PathPrim) {
    let path: Vec<Value> = geom::map(&p.segs, m).iter().map(cmd).collect();
    let stroke_pt = p.width * affine_scale(m) / MM_PER_PT;
    let fa = p.fill.as_ref().map(|i| i.alpha).unwrap_or(1.0);
    let sa = p.stroke.as_ref().map(|i| i.alpha).unwrap_or(1.0);
    let mut emit = |fill: Option<String>, stroke: Option<String>, alpha: f64| {
        if fill.is_none() && stroke.is_none() {
            return;
        }
        if alpha < 1.0 {
            out.push(Draw::Push {
                opacity: alpha,
                clip: None,
            });
        }
        out.push(Draw::Path {
            id: id.clone(),
            path: path.clone(),
            fill,
            stroke,
            stroke_pt,
        });
        if alpha < 1.0 {
            out.push(Draw::Pop);
        }
    };
    let fill = p.fill.as_ref().map(|i| i.hex.clone());
    let stroke = p.stroke.as_ref().map(|i| i.hex.clone());
    if (fa - sa).abs() < 1e-9 {
        emit(fill, stroke, fa);
    } else {
        emit(fill, None, fa);
        emit(None, stroke, sa);
    }
}

/// Clip outline as one polygon (contours are joined by zero-width bridges).
fn flatten(segs: &[Seg]) -> Vec<[f64; 2]> {
    const CHORDS: usize = 16;
    let mut out: Vec<[f64; 2]> = Vec::new();
    for s in segs {
        match s {
            Seg::M(p) | Seg::L(p) => out.push(*p),
            Seg::C(a, b, c) => {
                let p0 = out.last().copied().unwrap_or(*a);
                out.extend(
                    (1..=CHORDS).map(|i| cubic_point(p0, *a, *b, *c, i as f64 / CHORDS as f64)),
                );
            }
            Seg::Z => {}
        }
    }
    out
}

fn intersects(a: &WorldBox, b: &WorldBox) -> bool {
    a.x <= b.x + b.w && b.x <= a.x + a.w && a.y <= b.y + b.h && b.y <= a.y + a.h
}

pub struct FrameInputs<'a> {
    pub doc: &'a FigSmithDocV1,
    pub geom: &'a SceneGeometry,
    pub index: &'a SpatialIndex,
    pub camera: &'a Camera,
    pub outliner: Option<&'a dyn Outliner>,
}

pub fn build_frame(dl: &DisplayList, fi: &FrameInputs<'_>, reg: &mut Registry) -> Frame {
    let cam = fi.camera;
    let view = BoxMm {
        x: cam.world.x,
        y: cam.world.y,
        w: cam.world.w,
        h: cam.world.h,
    };
    let visible: BTreeSet<Id> = fi.index.cull(&view).into_iter().collect();
    let k = cam.backing_px_per_mm();
    let mut draw = Vec::new();
    for it in &dl.items {
        if let Some(id) = it.id() {
            if !visible.contains(id) {
                continue;
            }
        }
        match it {
            Item::Push { opacity, clip, .. } => draw.push(Draw::Push {
                opacity: *opacity,
                clip: clip.as_ref().map(|c| match c {
                    Clip::Polygon(p) => p.clone(),
                    Clip::Path { segs, .. } => flatten(segs),
                }),
            }),
            Item::Pop => draw.push(Draw::Pop),
            Item::MotionStart { .. } | Item::MotionEnd => {}
            Item::Path { id, m, p } => path_draws(&mut draw, id, m, p),
            Item::Text { id, m, t } => {
                if let Some(o) = fi.outliner {
                    let glyphs = o.outline(t);
                    if let Some((hex, w)) = &t.style.halo {
                        for (segs, _) in &glyphs {
                            path_draws(&mut draw, id, m, &PathPrim::stroke(segs.clone(), hex, *w));
                        }
                    }
                    for (segs, hex) in glyphs {
                        path_draws(&mut draw, id, m, &PathPrim::fill(segs, &hex));
                    }
                }
            }
            Item::Icon {
                id,
                m,
                w,
                h,
                digest,
                recolor,
            } => match digest {
                Some(d) => {
                    let bx = wbox(m, *w, *h);
                    let lod = lod_for(bx.w.max(bx.h) * k);
                    let key = content_key(&json!([d.as_str(), palette_hash(recolor), lod]));
                    reg.sprites.insert(
                        key.clone(),
                        SpriteSrc::Icon {
                            digest: d.clone(),
                            recolor: recolor.clone(),
                        },
                    );
                    draw.push(Draw::Sprite {
                        id: id.clone(),
                        key,
                        bx,
                        rotation_deg: affine_rotation_deg(m),
                        lod,
                    });
                }
                None => path_draws(&mut draw, id, m, &placeholder(*w, *h)),
            },
            Item::Image { id, m, w, h, media } => match media {
                Some((d, Mime::Png, Some([nw, nh]))) if *nw > 0 && *nh > 0 => {
                    let on_screen = w.max(*h) * affine_scale(m) * k;
                    let native = (*nw).max(*nh) as f64;
                    let mut level = 0u32;
                    while level < 16 && native / f64::from(1u32 << (level + 1)) >= on_screen {
                        level += 1;
                    }
                    let lw = nw.div_ceil(1 << level).max(1);
                    let lh = nh.div_ceil(1 << level).max(1);
                    let rot = affine_rotation_deg(m);
                    for ty in 0..lh.div_ceil(TILE_PX) {
                        for tx in 0..lw.div_ceil(TILE_PX) {
                            let x0 = (tx * TILE_PX) as f64 / lw as f64 * w;
                            let y0 = (ty * TILE_PX) as f64 / lh as f64 * h;
                            let x1 = (((tx + 1) * TILE_PX).min(lw)) as f64 / lw as f64 * w;
                            let y1 = (((ty + 1) * TILE_PX).min(lh)) as f64 / lh as f64 * h;
                            let tm = m.then_local(&Affine::translate(x0, y0));
                            let bx = wbox(&tm, x1 - x0, y1 - y0);
                            let aabb = tm.map_box(&BoxMm {
                                x: 0.0,
                                y: 0.0,
                                w: x1 - x0,
                                h: y1 - y0,
                            });
                            let ab = WorldBox {
                                x: aabb.x,
                                y: aabb.y,
                                w: aabb.w,
                                h: aabb.h,
                            };
                            if !intersects(&ab, &cam.world) {
                                continue;
                            }
                            let key = content_key(&json!([d.as_str(), level, tx, ty]));
                            reg.tiles.insert(
                                key.clone(),
                                TileSrc {
                                    digest: d.clone(),
                                    level,
                                    x: tx,
                                    y: ty,
                                },
                            );
                            draw.push(Draw::Tile {
                                id: id.clone(),
                                key,
                                bx,
                                rotation_deg: rot,
                                level,
                                x: tx,
                                y: ty,
                            });
                        }
                    }
                }
                Some((d, Mime::Svg, _)) => {
                    let bx = wbox(m, *w, *h);
                    let lod = lod_for(bx.w.max(bx.h) * k);
                    let key = content_key(&json!([d.as_str(), palette_hash(&None), lod]));
                    reg.sprites
                        .insert(key.clone(), SpriteSrc::Media { digest: d.clone() });
                    draw.push(Draw::Sprite {
                        id: id.clone(),
                        key,
                        bx,
                        rotation_deg: affine_rotation_deg(m),
                        lod,
                    });
                }
                _ => path_draws(&mut draw, id, m, &placeholder(*w, *h)),
            },
        }
    }
    let mut ports = Vec::new();
    let mut baselines = Vec::new();
    for nid in &visible {
        let Some(node) = fi.doc.nodes.get(nid) else {
            continue;
        };
        if let SceneNode::Text(_) = node {
            if let Some(m) = fi.geom.world.get(nid) {
                baselines.push(BaselineOut {
                    id: nid.clone(),
                    at: m.apply([0.0, 0.0]),
                });
            }
        }
        for (name, point, _) in node_ports(fi.doc, fi.geom, nid) {
            ports.push(PortOut {
                id: nid.clone(),
                name,
                point,
            });
        }
    }
    Frame {
        draw,
        ports,
        baselines,
    }
}

fn placeholder(w: f64, h: f64) -> PathPrim {
    let mut p = PathPrim::fill_stroke(geom::rect(0.0, 0.0, w, h), "#E2E8F0", "#94A3B8", 0.2);
    p.round = false;
    p
}
