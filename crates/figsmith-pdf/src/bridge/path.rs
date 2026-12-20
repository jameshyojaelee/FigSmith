//! Path rendering. Adapted from `krilla-svg 0.8.1` (Copyright (c) Laurenz Stampfl; MIT OR Apache-2.0).

use krilla::surface::Surface;
use usvg::{Fill, PaintOrder, Stroke};

use super::util::{convert_fill, convert_stroke, path_to_krilla};
use super::ProcessContext;

pub(crate) fn render(path: &usvg::Path, surface: &mut Surface, ctx: &mut ProcessContext) {
    if !path.is_visible() {
        return;
    }
    match path.paint_order() {
        PaintOrder::FillAndStroke => draw_path(path, path.fill(), path.stroke(), surface, ctx),
        PaintOrder::StrokeAndFill => {
            draw_path(path, None, path.stroke(), surface, ctx);
            draw_path(path, path.fill(), None, surface, ctx);
        }
    }
}

pub(crate) fn draw_path(
    path: &usvg::Path,
    fill: Option<&Fill>,
    stroke: Option<&Stroke>,
    surface: &mut Surface,
    ctx: &mut ProcessContext,
) {
    let identity = usvg::Transform::identity();
    let fill = fill.map(|f| convert_fill(f, surface.stream_builder(), ctx, identity));
    let stroke = stroke.map(|s| convert_stroke(s, surface.stream_builder(), ctx, identity));
    // krilla fills with black when both are None, so skip entirely.
    if fill.is_none() && stroke.is_none() {
        return;
    }
    let Some(kpath) = path_to_krilla(path.data()) else {
        return;
    };
    surface.set_fill(fill);
    surface.set_stroke(stroke);
    surface.draw_path(&kpath);
}
