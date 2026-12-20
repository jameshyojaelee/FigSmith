//! SVG filter fallback: PDF has no filter primitives, so a filtered group is rasterized with
//! `resvg 0.51` at `filter_scale` x its on-page size (capped at 5000 px per side) and embedded
//! as a lossless image. Adapted from `krilla-svg 0.8.1`
//! (Copyright (c) Laurenz Stampfl; MIT OR Apache-2.0).

use krilla::geom::Size;
use krilla::image::Image;
use krilla::surface::Surface;
use usvg::tiny_skia_path::Transform;

use super::util::KrillaTransformExt;
use super::ProcessContext;

pub(crate) fn render(
    group: &usvg::Group,
    surface: &mut Surface,
    ctx: &ProcessContext,
) -> Option<()> {
    let layer_bbox = group.layer_bounding_box()?.transform(group.transform())?;

    let raster_scale = {
        let actual_bbox = group
            .layer_bounding_box()?
            .transform(surface.cur_transform().to_usvg())?
            .transform(group.transform())?;
        let scale = (actual_bbox.width() / layer_bbox.width())
            .max(actual_bbox.height() / layer_bbox.height())
            * ctx.settings.filter_scale;
        const PIXEL_THRESHOLD: f32 = 5000.0;
        let max_scale =
            (PIXEL_THRESHOLD / layer_bbox.width()).min(PIXEL_THRESHOLD / layer_bbox.height());
        scale.min(max_scale)
    };

    let pixmap_size = Size::from_wh(
        layer_bbox.width() * raster_scale,
        layer_bbox.height() * raster_scale,
    )?;
    let width = pixmap_size.width().round().max(1.0) as u32;
    let height = pixmap_size.height().round().max(1.0) as u32;
    let mut pixmap = tiny_skia::Pixmap::new(width, height)?;

    let abs = group.abs_layer_bounding_box()?;
    let initial_transform = Transform::from_scale(raster_scale, raster_scale)
        .pre_concat(Transform::from_translate(-layer_bbox.x(), -layer_bbox.y()))
        // resvg::render_node translates by -abs_layer_bbox; undo that.
        .pre_concat(Transform::from_translate(abs.x(), abs.y()));

    resvg::render_node(
        &usvg::Node::Group(Box::new(group.clone())),
        initial_transform,
        &mut pixmap.as_mut(),
    )?;

    let rgba: Vec<u8> = pixmap
        .pixels()
        .iter()
        .flat_map(|p| {
            let c = p.demultiply();
            [c.red(), c.green(), c.blue(), c.alpha()]
        })
        .collect();
    let image = Image::from_rgba8(rgba, width, height);
    let size = Size::from_wh(layer_bbox.width(), layer_bbox.height())?;

    surface.push_transform(&krilla::geom::Transform::from_translate(
        layer_bbox.x(),
        layer_bbox.y(),
    ));
    surface.draw_image(image, size);
    surface.pop();
    Some(())
}
