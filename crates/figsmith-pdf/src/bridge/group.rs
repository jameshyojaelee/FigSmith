//! Group rendering. Adapted from `krilla-svg 0.8.1` (Copyright (c) Laurenz Stampfl; MIT OR Apache-2.0).

use krilla::surface::Surface;
use usvg::{BlendMode, Node, Opacity};

use super::util::{convert_blend_mode, norm, UsvgTransformExt};
use super::{clip_path, filter, image, mask, path, text, ProcessContext};

pub(crate) fn render(group: &usvg::Group, surface: &mut Surface, ctx: &mut ProcessContext) {
    if !group.filters().is_empty() {
        // PDF has no SVG filters: rasterize this subtree (resvg) at `filter_scale`.
        filter::render(group, surface, ctx);
        return;
    }

    let mut pop_count = 0;
    surface.push_transform(&group.transform().to_krilla());
    pop_count += 1;

    if let Some(cp) = group.clip_path() {
        pop_count += clip_path::render(group, cp, surface, ctx);
    }
    if let Some(m) = group.mask() {
        pop_count += mask::render(m, surface, ctx);
    }

    surface.push_blend_mode(convert_blend_mode(&group.blend_mode()));
    surface.push_opacity(norm(group.opacity().get()));
    pop_count += 2;

    // Clip paths alone do not force isolation (avoids needless transparency groups).
    let should_isolate = group.isolate()
        || group.opacity() != Opacity::ONE
        || group.mask().is_some()
        || group.blend_mode() != BlendMode::Normal;
    if should_isolate {
        surface.push_isolated();
        pop_count += 1;
    }

    for child in group.children() {
        render_node(child, surface, ctx);
    }

    for _ in 0..pop_count {
        surface.pop();
    }
}

pub(crate) fn render_node(node: &Node, surface: &mut Surface, ctx: &mut ProcessContext) {
    match node {
        Node::Group(g) => render(g, surface, ctx),
        Node::Path(p) => path::render(p, surface, ctx),
        Node::Image(i) => {
            let _ = image::render(i, surface, ctx);
        }
        Node::Text(t) => text::render(t, surface, ctx),
    }
}
