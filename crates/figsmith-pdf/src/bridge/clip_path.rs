//! Clip-path rendering: native PDF clip operators when the SVG clip path is simple, an alpha
//! soft mask otherwise. Adapted from `krilla-svg 0.8.1`
//! (Copyright (c) Laurenz Stampfl; MIT OR Apache-2.0).

use krilla::geom::{Path, PathBuilder};
use krilla::mask::{Mask, MaskType};
use krilla::paint::FillRule;
use krilla::surface::Surface;
use usvg::tiny_skia_path::{PathSegment, Transform};

use super::util::{convert_fill_rule, UsvgTransformExt};
use super::{group, ProcessContext};

/// Returns how many items were pushed onto the surface (caller pops them).
pub(crate) fn render(
    group: &usvg::Group,
    clip_path: &usvg::ClipPath,
    surface: &mut Surface,
    ctx: &mut ProcessContext,
) -> u16 {
    let simple = is_simple_clip_path(clip_path.root());
    let rules = collect_clip_rules(clip_path.root());
    let mut pop_count = 0;

    let all_nonzero = rules.iter().all(|f| *f == usvg::FillRule::NonZero);
    // Even-odd is only safe with a single shape (overlaps render differently in PDF).
    let single_evenodd = rules.iter().all(|f| *f == usvg::FillRule::EvenOdd) && rules.len() == 1;

    if simple && (all_nonzero || single_evenodd) {
        let rule = rules.first().copied().unwrap_or(usvg::FillRule::NonZero);
        for (clip, r) in create_clip_path(clip_path, rule) {
            surface.push_clip_path(&clip, &r);
            pop_count += 1;
        }
    } else {
        pop_count += render_complex(group, clip_path, surface, ctx);
    }
    pop_count
}

fn create_clip_path(clip_path: &usvg::ClipPath, rule: usvg::FillRule) -> Vec<(Path, FillRule)> {
    let mut clips = vec![];
    if let Some(inner) = clip_path.clip_path() {
        clips.extend(create_clip_path(inner, rule));
    }
    // Dummy move so that a clip path with only hidden children still clips everything.
    let mut pb = PathBuilder::new();
    pb.move_to(0.0, 0.0);
    let base = clip_path.transform();
    extend_segments_from_group(clip_path.root(), &base, &mut pb);
    let path = pb.finish().unwrap_or_else(|| {
        let mut b = PathBuilder::new();
        b.move_to(0.0, 0.0);
        b.line_to(0.0, 0.0);
        b.finish().expect("degenerate clip path")
    });
    clips.push((path, convert_fill_rule(&rule)));
    clips
}

fn extend_segments_from_group(group: &usvg::Group, transform: &Transform, pb: &mut PathBuilder) {
    for child in group.children() {
        match child {
            usvg::Node::Path(path) => {
                if !path.is_visible() {
                    continue;
                }
                for seg in path.data().segments() {
                    match seg {
                        PathSegment::MoveTo(mut p) => {
                            transform.map_point(&mut p);
                            pb.move_to(p.x, p.y);
                        }
                        PathSegment::LineTo(mut p) => {
                            transform.map_point(&mut p);
                            pb.line_to(p.x, p.y);
                        }
                        PathSegment::QuadTo(p1, p2) => {
                            let mut pts = [p1, p2];
                            transform.map_points(&mut pts);
                            pb.quad_to(pts[0].x, pts[0].y, pts[1].x, pts[1].y);
                        }
                        PathSegment::CubicTo(p1, p2, p3) => {
                            let mut pts = [p1, p2, p3];
                            transform.map_points(&mut pts);
                            pb.cubic_to(pts[0].x, pts[0].y, pts[1].x, pts[1].y, pts[2].x, pts[2].y);
                        }
                        PathSegment::Close => pb.close(),
                    }
                }
            }
            usvg::Node::Group(g) => {
                let t = transform.pre_concat(g.transform());
                extend_segments_from_group(g, &t, pb);
            }
            usvg::Node::Text(text) => {
                extend_segments_from_group(text.flattened(), transform, pb);
            }
            usvg::Node::Image(_) => {}
        }
    }
}

fn is_simple_clip_path(group: &usvg::Group) -> bool {
    group.children().iter().all(|n| match n {
        usvg::Node::Group(g) => g.clip_path().is_none() && is_simple_clip_path(g),
        _ => true,
    })
}

fn collect_clip_rules(group: &usvg::Group) -> Vec<usvg::FillRule> {
    let mut rules = vec![];
    for n in group.children() {
        match n {
            usvg::Node::Path(p) => {
                if let Some(f) = p.fill() {
                    rules.push(f.rule());
                }
            }
            usvg::Node::Text(t) => rules.extend(collect_clip_rules(t.flattened())),
            usvg::Node::Group(g) => rules.extend(collect_clip_rules(g)),
            usvg::Node::Image(_) => {}
        }
    }
    rules
}

fn render_complex(
    parent: &usvg::Group,
    clip_path: &usvg::ClipPath,
    surface: &mut Surface,
    ctx: &mut ProcessContext,
) -> u16 {
    let mut sb = surface.stream_builder();
    let mut sub = sb.surface();
    let mut pop_count = 0;
    if let Some(inner) = clip_path.clip_path() {
        pop_count += render(parent, inner, &mut sub, ctx);
    }
    sub.push_transform(&clip_path.transform().to_krilla());
    pop_count += 1;
    group::render(clip_path.root(), &mut sub, ctx);
    for _ in 0..pop_count {
        sub.pop();
    }
    sub.finish();
    let stream = sb.finish();
    surface.push_mask(Mask::new(stream, MaskType::Alpha));
    1
}
