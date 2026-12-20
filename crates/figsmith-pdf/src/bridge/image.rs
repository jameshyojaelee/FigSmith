//! Image rendering. Raster images are embedded losslessly where the source is lossless
//! (PNG -> `/FlateDecode`); JPEG sources are passed through as-is (never re-encoded).
//! Nested SVG images are converted as vectors. Adapted from `krilla-svg 0.8.1`
//! (Copyright (c) Laurenz Stampfl; MIT OR Apache-2.0).

use krilla::geom::{Rect, Size};
use krilla::image::Image;
use krilla::paint::FillRule;
use krilla::surface::Surface;
use usvg::ImageKind;

use super::util::RectExt;
use super::{group, text, ProcessContext};

pub(crate) fn render(
    image: &usvg::Image,
    surface: &mut Surface,
    ctx: &mut ProcessContext,
) -> Option<()> {
    if !image.is_visible() {
        return Some(());
    }
    let size = Size::from_wh(image.size().width(), image.size().height())?;
    match image.kind() {
        ImageKind::JPEG(d) => {
            surface.draw_image(Image::from_jpeg(d.clone().into(), false).ok()?, size)
        }
        ImageKind::PNG(d) => {
            surface.draw_image(Image::from_png(d.clone().into(), false).ok()?, size)
        }
        ImageKind::GIF(d) => {
            surface.draw_image(Image::from_gif(d.clone().into(), false).ok()?, size)
        }
        ImageKind::WEBP(d) => {
            surface.draw_image(Image::from_webp(d.clone().into(), false).ok()?, size)
        }
        ImageKind::SVG(t) => {
            let clip =
                Rect::from_xywh(0.0, 0.0, t.size().width(), t.size().height())?.to_clip_path();
            surface.push_clip_path(&clip, &FillRule::NonZero);
            // A nested tree owns its own font table, so it gets its own font cache.
            let mut sub_ctx = ProcessContext {
                fonts: text::Fonts::new(t),
                settings: ctx.settings,
            };
            group::render(t.root(), surface, &mut sub_ctx);
            surface.pop();
        }
    }
    Some(())
}
