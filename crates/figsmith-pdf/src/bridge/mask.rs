//! Mask rendering. Adapted from `krilla-svg 0.8.1` (Copyright (c) Laurenz Stampfl; MIT OR Apache-2.0).

use krilla::geom::Rect;
use krilla::mask::Mask;
use krilla::paint::FillRule;
use krilla::surface::Surface;

use super::util::{convert_mask_type, RectExt};
use super::{group, ProcessContext};

/// Returns how many items were pushed onto the surface (caller pops them).
#[must_use]
pub(crate) fn render(mask: &usvg::Mask, surface: &mut Surface, ctx: &mut ProcessContext) -> u16 {
    let mut sb = surface.stream_builder();
    let mut sub = sb.surface();
    let mut pop_count = 0;
    if let Some(sub_mask) = mask.mask() {
        pop_count += render(sub_mask, &mut sub, ctx);
    }
    let r = mask.rect().to_rect();
    if let Some(rect) = Rect::from_ltrb(r.left(), r.top(), r.right(), r.bottom()) {
        sub.push_clip_path(&rect.to_clip_path(), &FillRule::NonZero);
        pop_count += 1;
    }
    group::render(mask.root(), &mut sub, ctx);
    for _ in 0..pop_count {
        sub.pop();
    }
    sub.finish();
    let stream = sb.finish();
    surface.push_mask(Mask::new(stream, convert_mask_type(&mask.kind())));
    1
}
