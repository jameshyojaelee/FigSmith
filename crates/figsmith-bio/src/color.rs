//! Oklab color math, continuous/categorical colormaps, and the bio theme tokens.
//!
//! Palette provenance (copied, not recalled):
//! * Viridis 9-stop anchors: `SigCurve/packages/stat-core/src/scene/plots.ts`.
//! * Okabe-Ito and Nature Pastel slots: `figsmith-svg/src/color_oklab.rs`
//!   (Okabe-Ito extended with its canonical yellow `#F0E442` and black).

use serde::{Deserialize, Serialize};

/// 8-bit sRGB color.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct Rgb {
    pub r: u8,
    pub g: u8,
    pub b: u8,
}

impl Rgb {
    pub const fn new(r: u8, g: u8, b: u8) -> Rgb {
        Rgb { r, g, b }
    }
    /// Parse `#RRGGBB` (case-insensitive). Returns `None` on malformed input.
    pub fn from_hex(s: &str) -> Option<Rgb> {
        let h = s.strip_prefix('#')?;
        if h.len() != 6 || !h.is_ascii() {
            return None;
        }
        let p = |i: usize| u8::from_str_radix(&h[i..i + 2], 16).ok();
        Some(Rgb::new(p(0)?, p(2)?, p(4)?))
    }
    pub fn to_hex(self) -> String {
        format!("#{:02X}{:02X}{:02X}", self.r, self.g, self.b)
    }
    /// WCAG relative luminance in `[0, 1]`.
    pub fn luminance(self) -> f64 {
        0.2126 * srgb_to_linear(self.r)
            + 0.7152 * srgb_to_linear(self.g)
            + 0.0722 * srgb_to_linear(self.b)
    }
    /// Black or white, whichever contrasts better with this color.
    pub fn contrast_ink(self) -> &'static str {
        if self.luminance() > 0.36 {
            "#1A1A1A"
        } else {
            "#FFFFFF"
        }
    }
    /// Lighten (`dl > 0`) or darken (`dl < 0`) in Oklab L.
    pub fn shade(self, dl: f64) -> Rgb {
        let mut lab = Oklab::from_rgb(self);
        lab.l = (lab.l + dl).clamp(0.0, 1.0);
        lab.to_rgb()
    }
}

fn srgb_to_linear(c: u8) -> f64 {
    let x = c as f64 / 255.0;
    if x <= 0.04045 {
        x / 12.92
    } else {
        ((x + 0.055) / 1.055).powf(2.4)
    }
}

fn linear_to_srgb(x: f64) -> u8 {
    let x = if x.is_finite() {
        x.clamp(0.0, 1.0)
    } else {
        0.0
    };
    let y = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1.0 / 2.4) - 0.055
    };
    (y.clamp(0.0, 1.0) * 255.0).round() as u8
}

/// Oklab color (Ottosson 2020 reference matrices).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Oklab {
    pub l: f64,
    pub a: f64,
    pub b: f64,
}

impl Oklab {
    pub fn from_rgb(c: Rgb) -> Oklab {
        let r = srgb_to_linear(c.r);
        let g = srgb_to_linear(c.g);
        let b = srgb_to_linear(c.b);
        let l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b).cbrt();
        let m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b).cbrt();
        let s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b).cbrt();
        Oklab {
            l: 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            a: 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            b: 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
        }
    }
    pub fn to_rgb(self) -> Rgb {
        let l_ = self.l + 0.3963377774 * self.a + 0.2158037573 * self.b;
        let m_ = self.l - 0.1055613458 * self.a - 0.0638541728 * self.b;
        let s_ = self.l - 0.0894841775 * self.a - 1.2914855480 * self.b;
        let (l, m, s) = (l_ * l_ * l_, m_ * m_ * m_, s_ * s_ * s_);
        Rgb::new(
            linear_to_srgb(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s),
            linear_to_srgb(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
            linear_to_srgb(-0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s),
        )
    }
    pub fn lerp(self, o: Oklab, t: f64) -> Oklab {
        Oklab {
            l: self.l + (o.l - self.l) * t,
            a: self.a + (o.a - self.a) * t,
            b: self.b + (o.b - self.b) * t,
        }
    }
    pub fn distance(self, o: Oklab) -> f64 {
        ((self.l - o.l).powi(2) + (self.a - o.a).powi(2) + (self.b - o.b).powi(2)).sqrt()
    }
}

const VIRIDIS: [Rgb; 9] = [
    Rgb::new(0x44, 0x01, 0x54),
    Rgb::new(0x47, 0x2D, 0x7B),
    Rgb::new(0x3B, 0x52, 0x8B),
    Rgb::new(0x2C, 0x72, 0x8E),
    Rgb::new(0x21, 0x91, 0x8C),
    Rgb::new(0x28, 0xAE, 0x80),
    Rgb::new(0x5E, 0xC9, 0x62),
    Rgb::new(0xAD, 0xDC, 0x30),
    Rgb::new(0xFD, 0xE7, 0x25),
];

const BLUE_WHITE_RED: [Rgb; 3] = [
    Rgb::new(0x21, 0x66, 0xAC),
    Rgb::new(0xF7, 0xF7, 0xF7),
    Rgb::new(0xB2, 0x18, 0x2B),
];

/// Okabe-Ito colorblind-safe categorical palette (8 slots).
pub const OKABE_ITO: [Rgb; 8] = [
    Rgb::new(0x00, 0x72, 0xB2),
    Rgb::new(0xE6, 0x9F, 0x00),
    Rgb::new(0x00, 0x9E, 0x73),
    Rgb::new(0xCC, 0x79, 0xA7),
    Rgb::new(0x56, 0xB4, 0xE9),
    Rgb::new(0xD5, 0x5E, 0x00),
    Rgb::new(0xF0, 0xE4, 0x42),
    Rgb::new(0x00, 0x00, 0x00),
];

/// Nature Pastel categorical palette (shared with `figsmith-svg`).
pub const NATURE_PASTEL: [Rgb; 6] = [
    Rgb::new(0x6B, 0xA3, 0xBE),
    Rgb::new(0xE5, 0x8E, 0x73),
    Rgb::new(0x88, 0xB9, 0x92),
    Rgb::new(0x9A, 0x8C, 0xC4),
    Rgb::new(0xE6, 0xC2, 0x7A),
    Rgb::new(0xD4, 0x8C, 0xA4),
];

/// Continuous (Oklab-interpolated) or categorical colormap.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Colormap {
    Viridis,
    BlueWhiteRed,
    OkabeIto,
    NaturePastel,
}

impl Colormap {
    pub fn is_categorical(self) -> bool {
        matches!(self, Colormap::OkabeIto | Colormap::NaturePastel)
    }

    fn stops(self) -> &'static [Rgb] {
        match self {
            Colormap::Viridis => &VIRIDIS,
            Colormap::BlueWhiteRed => &BLUE_WHITE_RED,
            Colormap::OkabeIto => &OKABE_ITO,
            Colormap::NaturePastel => &NATURE_PASTEL,
        }
    }

    /// Sample a continuous map at `t in [0,1]` with Oklab interpolation between
    /// stops (categorical maps return the nearest slot).
    pub fn sample(self, t: f64) -> Rgb {
        let stops = self.stops();
        let t = if t.is_finite() {
            t.clamp(0.0, 1.0)
        } else {
            0.0
        };
        if self.is_categorical() {
            let i = ((t * (stops.len() - 1) as f64).round() as usize).min(stops.len() - 1);
            return stops[i];
        }
        let x = t * (stops.len() - 1) as f64;
        let i = (x.floor() as usize).min(stops.len() - 2);
        let f = x - i as f64;
        Oklab::from_rgb(stops[i])
            .lerp(Oklab::from_rgb(stops[i + 1]), f)
            .to_rgb()
    }

    /// Categorical slot `i` (wraps).
    pub fn category(self, i: usize) -> Rgb {
        let stops = self.stops();
        stops[i % stops.len()]
    }
}

/// Semantic bio theme tokens (`--bio-*`), resolved to hex.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BioTheme {
    pub fill_primary: Rgb,
    pub fill_secondary: Rgb,
    pub fill_accent: Rgb,
    pub stroke: Rgb,
    pub highlight: Rgb,
    pub canvas: Rgb,
    pub text: Rgb,
    pub warning: Rgb,
}

impl Default for BioTheme {
    fn default() -> Self {
        BioTheme {
            fill_primary: NATURE_PASTEL[0],
            fill_secondary: NATURE_PASTEL[1],
            fill_accent: NATURE_PASTEL[3],
            stroke: Rgb::new(0x23, 0x30, 0x44),
            highlight: NATURE_PASTEL[4],
            canvas: Rgb::new(0xFF, 0xFF, 0xFF),
            text: Rgb::new(0x1A, 0x1A, 0x1A),
            warning: Rgb::new(0xD5, 0x5E, 0x00),
        }
    }
}

impl BioTheme {
    /// Okabe-Ito CVD-safe variant.
    pub fn okabe_ito() -> BioTheme {
        BioTheme {
            fill_primary: OKABE_ITO[4],
            fill_secondary: OKABE_ITO[1],
            fill_accent: OKABE_ITO[3],
            highlight: OKABE_ITO[6],
            ..BioTheme::default()
        }
    }
    pub fn primary(&self) -> String {
        self.fill_primary.to_hex()
    }
    pub fn primary_d1(&self) -> String {
        self.fill_primary.shade(-0.12).to_hex()
    }
    pub fn secondary(&self) -> String {
        self.fill_secondary.to_hex()
    }
    pub fn secondary_d1(&self) -> String {
        self.fill_secondary.shade(-0.12).to_hex()
    }
    pub fn accent(&self) -> String {
        self.fill_accent.to_hex()
    }
    pub fn ink(&self) -> String {
        self.stroke.to_hex()
    }
    pub fn canvas_hex(&self) -> String {
        self.canvas.to_hex()
    }
    pub fn text_hex(&self) -> String {
        self.text.to_hex()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn oklab_roundtrip_and_endpoints() {
        for c in VIRIDIS.iter().chain(OKABE_ITO.iter()) {
            assert_eq!(Oklab::from_rgb(*c).to_rgb(), *c);
        }
        assert_eq!(Colormap::Viridis.sample(0.0), VIRIDIS[0]);
        assert_eq!(Colormap::Viridis.sample(1.0), VIRIDIS[8]);
        assert_eq!(Colormap::Viridis.sample(f64::NAN), VIRIDIS[0]);
    }

    #[test]
    fn viridis_lightness_is_monotonic() {
        let mut last = -1.0;
        for i in 0..=64 {
            let l = Oklab::from_rgb(Colormap::Viridis.sample(i as f64 / 64.0)).l;
            assert!(l >= last - 1e-3, "Oklab L not monotonic at {i}");
            last = l;
        }
    }
}
