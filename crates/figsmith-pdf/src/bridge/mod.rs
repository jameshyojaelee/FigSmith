//! `usvg 0.51` tree -> `krilla 0.8.2` surface conversion.
//!
//! Adapted from the design of `krilla-svg 0.8.1`
//! (Copyright (c) Laurenz Stampfl; `MIT OR Apache-2.0`; <https://github.com/LaurenzV/krilla>),
//! ported from the `usvg 0.47` `fontdb::ID` text API to the `usvg 0.51` `FontResolver` /
//! `FontKey` API so FigSmith can depend on a single `usvg 0.51` + `fontdb 0.24` stack
//! (`Ruling R-01`). Covered: groups (transform, opacity, blend, isolation), paths (fill,
//! stroke, caps, joins, dashes, paint order), solid / linear / radial / pattern paints,
//! simple + complex clip paths, luminance / alpha masks, raster (PNG/JPEG/GIF/WebP) and nested
//! SVG images, editable or outlined text, and rasterized filter fallbacks.

mod clip_path;
mod filter;
mod group;
mod image;
mod mask;
mod path;
mod text;
mod util;

use krilla::geom::{Rect, Size, Transform};
use krilla::paint::FillRule;
use krilla::surface::Surface;

use self::util::RectExt;

/// Settings for drawing a `usvg` tree onto a krilla surface.
#[derive(Copy, Clone, Debug)]
pub struct BridgeSettings {
    /// `true`: selectable embedded TrueType text. `false`: glyph outlines as paths.
    pub embed_text: bool,
    /// Supersampling factor for rasterized SVG filter effects.
    pub filter_scale: f32,
}

impl Default for BridgeSettings {
    fn default() -> Self {
        Self {
            embed_text: true,
            filter_scale: 4.0,
        }
    }
}

pub(crate) struct ProcessContext<'a> {
    pub(crate) fonts: text::Fonts<'a>,
    pub(crate) settings: BridgeSettings,
}

/// Draw `tree` onto `surface`, scaled to exactly `size` (in surface units, i.e. PDF points
/// for a page surface) and clipped to it. Fill / stroke state of the surface is restored.
pub fn draw_tree(surface: &mut Surface, tree: &usvg::Tree, size: Size, settings: BridgeSettings) {
    let old_fill = surface.get_fill().cloned();
    let old_stroke = surface.get_stroke().cloned();

    let transform = Transform::from_scale(
        size.width() / tree.size().width(),
        size.height() / tree.size().height(),
    );
    surface.push_transform(&transform);
    if let Some(rect) = Rect::from_xywh(0.0, 0.0, tree.size().width(), tree.size().height()) {
        surface.push_clip_path(&rect.to_clip_path(), &FillRule::NonZero);
        render_tree(tree, settings, surface);
        surface.pop();
    }
    surface.pop();

    surface.set_fill(old_fill);
    surface.set_stroke(old_stroke);
}

pub(crate) fn render_tree(tree: &usvg::Tree, settings: BridgeSettings, surface: &mut Surface) {
    let mut ctx = ProcessContext {
        fonts: text::Fonts::new(tree),
        settings,
    };
    group::render(tree.root(), surface, &mut ctx);
}
