//! Text rendering: every positioned glyph from usvg's text layout (shaped by usvg with the
//! bundled fonts) is drawn with `Surface::draw_glyphs`, which embeds a subsetted
//! CIDFontType2 (TrueType outlines = the PDF form of Type 42) with a `/ToUnicode` CMap, so text
//! stays selectable, searchable and Illustrator-editable. With `embed_text = false` the same
//! glyphs are drawn as vector outlines instead.
//!
//! Adapted from `krilla-svg 0.8.1` (Copyright (c) Laurenz Stampfl; MIT OR Apache-2.0); font
//! lookup is ported from `fontdb::ID` + `make_shared_face_data` to the `usvg 0.51`
//! `Tree::font(FontKey)` API, which hands out the shared `Arc` font bytes with zero copies.

use std::collections::HashMap;

use krilla::color::rgb;
use krilla::geom::Point;
use krilla::num::NormalizedF32;
use krilla::paint::{Fill, Stroke};
use krilla::surface::Surface;
use krilla::text::{Font, GlyphId, KrillaGlyph, Tag};
use usvg::tiny_skia_path::Transform;
use usvg::{FontKey, PaintOrder};

use super::util::{convert_fill, convert_stroke, UsvgTransformExt};
use super::{path, ProcessContext};

pub(crate) fn render(text: &usvg::Text, surface: &mut Surface, ctx: &mut ProcessContext) {
    for span in text.layouted() {
        if !span.visible {
            continue;
        }
        if let Some(overline) = &span.overline {
            path::render(overline, surface, ctx);
        }
        if let Some(underline) = &span.underline {
            path::render(underline, surface, ctx);
        }

        for glyph in &span.positioned_glyphs {
            let Some(font) = ctx.fonts.retrieve(span, glyph.font) else {
                continue;
            };
            let upem = font.units_per_em();
            let font_size = span.font_size.get();

            // The glyph transform contains `font_size / upem`; krilla applies the font size
            // itself, so undo that scale and keep only the placement.
            let transform = glyph
                .transform()
                .pre_concat(Transform::from_scale(upem / font_size, upem / font_size));
            let Some(inverted) = transform.invert() else {
                continue;
            };

            // Paint servers must not follow each glyph's transform (see `convert_paint`).
            let fill = span
                .fill
                .as_ref()
                .map(|f| convert_fill(f, surface.stream_builder(), ctx, inverted));
            let stroke = span
                .stroke
                .as_ref()
                .map(|s| convert_stroke(s, surface.stream_builder(), ctx, inverted));

            let draw = |s: &mut Surface,
                        fill: Option<Fill>,
                        stroke: Option<Stroke>,
                        font: Font,
                        embed: bool| {
                s.set_fill(fill);
                s.set_stroke(stroke);
                s.draw_glyphs(
                    Point::from_xy(0.0, 0.0),
                    &[KrillaGlyph::new(
                        GlyphId::new(glyph.id.0),
                        0.0,
                        0.0,
                        0.0,
                        0.0,
                        0..glyph.text.len(),
                        None,
                    )],
                    font,
                    &glyph.text,
                    font_size,
                    !embed,
                );
            };

            let embed = ctx.settings.embed_text;
            surface.push_transform(&transform.to_krilla());
            if fill.is_none() && stroke.is_none() {
                // Invisible (but still selectable) glyph: zero-opacity fill.
                draw(
                    surface,
                    Some(Fill {
                        paint: rgb::Color::new(0, 0, 0).into(),
                        opacity: NormalizedF32::ZERO,
                        rule: Default::default(),
                    }),
                    None,
                    font,
                    embed,
                );
            } else if matches!(span.paint_order, PaintOrder::FillAndStroke)
                || fill.is_none()
                || stroke.is_none()
            {
                draw(surface, fill, stroke, font, embed);
            } else {
                // stroke-then-fill with both present: outline the stroke so the font is not
                // embedded twice, then draw the (selectable) fill.
                draw(surface, None, stroke, font.clone(), false);
                draw(surface, fill, None, font, embed);
            }
            surface.pop();
        }

        if let Some(line_through) = &span.line_through {
            path::render(line_through, surface, ctx);
        }
    }
}

type VariationKey = Vec<([u8; 4], u32)>;

/// Per-tree cache of krilla fonts keyed by usvg `FontKey` + variation coordinates.
pub(crate) struct Fonts<'a> {
    tree: &'a usvg::Tree,
    cache: HashMap<(FontKey, VariationKey), Option<Font>>,
}

impl<'a> Fonts<'a> {
    pub(crate) fn new(tree: &'a usvg::Tree) -> Self {
        Self {
            tree,
            cache: HashMap::new(),
        }
    }

    fn retrieve(&mut self, span: &usvg::layout::Span, key: FontKey) -> Option<Font> {
        let vkey: VariationKey = span
            .variations
            .iter()
            .map(|v| (v.tag, v.value.to_bits()))
            .collect();
        let tree = self.tree;
        self.cache
            .entry((key, vkey))
            .or_insert_with_key(|(key, vkey)| {
                let fd = tree.font(*key)?;
                let data: krilla::Data = fd.data.clone().into();
                if vkey.is_empty() {
                    Font::new(data, fd.index)
                } else {
                    let coords: Vec<(Tag, f32)> = vkey
                        .iter()
                        .map(|(t, bits)| (Tag::new(t), f32::from_bits(*bits)))
                        .collect();
                    Font::new_variable(data, fd.index, &coords)
                }
            })
            .clone()
    }
}
