//! Non-destructive Studio Harmonized icon recolor (Oklab tonal ramps via `figsmith-svg`).
//!
//! Mirrors `apps/web/src/color/recolor.ts`: only elements tagged with a known
//! `data-bio-token` are rewritten; untagged (protected) colors and the source bytes / digest
//! are never modified. Original Artist Style and `PreserveVerbatimSanitized` assets skip it.

use std::collections::BTreeMap;

use figsmith_core::figsmith_svg::color_oklab::{oklab_to_rgb, rgb_to_oklab, Oklab, Rgb8};
use figsmith_core::schema::{HexColor, PaintSlot, Theme};
use serde::{Deserialize, Serialize};

/// Resolved token → color map for one (theme, overrides) pair.
#[derive(Debug, Clone, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
pub struct RecolorSpec {
    pub primary: String,
    pub secondary: String,
    pub accent: String,
    pub highlight: String,
    pub slot: String,
    pub neutral: String,
    pub stroke: String,
}

fn hex_to_rgb8(h: &str) -> Rgb8 {
    let p = |i: usize| u8::from_str_radix(h.get(i..i + 2).unwrap_or("00"), 16).unwrap_or(0);
    Rgb8::new(p(1), p(3), p(5))
}

fn rgb8_to_hex(c: Rgb8) -> String {
    format!("#{:02X}{:02X}{:02X}", c.r, c.g, c.b)
}

/// Lightness shift in Oklab with chroma easing for lifts (same law as the TS engine).
pub fn oklab_shift(hex: &str, dl: f64) -> String {
    let lab = rgb_to_oklab(hex_to_rgb8(hex));
    let nl = (lab.l + dl).clamp(0.0, 1.0);
    let ease = if dl > 0.0 { 1.0 - dl.min(0.6) } else { 1.0 };
    rgb8_to_hex(oklab_to_rgb(Oklab {
        l: nl,
        a: lab.a * ease,
        b: lab.b * ease,
    }))
}

pub fn recolor_spec(theme: &Theme, overrides: &BTreeMap<PaintSlot, HexColor>) -> RecolorSpec {
    let slot = |i: usize, s: PaintSlot| -> String {
        overrides
            .get(&s)
            .map(|h| h.as_str().to_owned())
            .unwrap_or_else(|| theme.slots[i].as_str().to_owned())
    };
    let primary = slot(0, PaintSlot::Slot1);
    let stroke = overrides
        .get(&PaintSlot::Stroke)
        .map(|h| h.as_str().to_owned())
        .unwrap_or_else(|| theme.stroke.as_str().to_owned());
    RecolorSpec {
        secondary: oklab_shift(&primary, 0.12),
        accent: slot(2, PaintSlot::Slot3),
        highlight: oklab_shift(&primary, 0.24),
        slot: slot(1, PaintSlot::Slot2),
        neutral: oklab_shift(&stroke, if stroke == "#E2E8F0" { -0.35 } else { 0.62 }),
        primary,
        stroke,
    }
}

fn token_color<'a>(spec: &'a RecolorSpec, token: &str) -> Option<&'a str> {
    Some(match token {
        "--bio-fill-primary" => &spec.primary,
        "--bio-fill-secondary" => &spec.secondary,
        "--bio-fill-accent" => &spec.accent,
        "--bio-highlight" => &spec.highlight,
        "--bio-fill-slot" => &spec.slot,
        "--bio-neutral" => &spec.neutral,
        "--bio-stroke" => &spec.stroke,
        _ => return None,
    })
}

/// Replace the value of `attr="..."` (when present and not `none`) inside one start tag.
fn set_attr(tag: &str, attr: &str, value: &str) -> String {
    let needle = format!(" {attr}=\"");
    let Some(start) = tag.find(&needle) else {
        return tag.to_owned();
    };
    let vstart = start + needle.len();
    let Some(len) = tag[vstart..].find('"') else {
        return tag.to_owned();
    };
    if &tag[vstart..vstart + len] == "none" {
        return tag.to_owned();
    }
    format!("{}{}{}", &tag[..vstart], value, &tag[vstart + len..])
}

/// Rewrite fill/stroke on token-tagged elements; returns new text, input untouched.
pub fn recolor_svg(svg: &str, spec: &RecolorSpec) -> String {
    let mut out = String::with_capacity(svg.len());
    let mut rest = svg;
    while let Some(lt) = rest.find('<') {
        out.push_str(&rest[..lt]);
        let tail = &rest[lt..];
        let Some(gt) = tail.find('>') else {
            out.push_str(tail);
            return out;
        };
        let tag = &tail[..=gt];
        let mut rewritten = None;
        if let Some(p) = tag.find("data-bio-token=\"") {
            let v0 = p + "data-bio-token=\"".len();
            if let Some(vl) = tag[v0..].find('"') {
                if let Some(color) = token_color(spec, &tag[v0..v0 + vl]) {
                    let t = set_attr(tag, "fill", color);
                    rewritten = Some(set_attr(&t, "stroke", &spec.stroke));
                }
            }
        }
        out.push_str(rewritten.as_deref().unwrap_or(tag));
        rest = &tail[gt + 1..];
    }
    out.push_str(rest);
    out
}
